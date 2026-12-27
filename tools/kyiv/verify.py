"""Verify exported terrain seams and coverage using decoded GLBs, not source grids."""

from collections import Counter
import json
from pathlib import Path
import struct
import sys

import DracoPy
import numpy as np
import shapely as sh

from architecture import STYLES
from build import boundary, SIZE, HALF, CENTER, JOIN_EDGE


def decode(path):
    raw = path.read_bytes()
    magic, version, length, size, tag = struct.unpack_from("<4sIII4s", raw)
    assert (magic, version, length, tag) == (b"glTF", 2, len(raw), b"JSON")
    doc = json.loads(raw[20 : 20 + size])
    prototypes = set()
    for node in doc["nodes"]:
        instances = node.get("extensions", {}).get("EXT_mesh_gpu_instancing")
        if instances:
            transforms = {}
            for key, width in [("TRANSLATION", 3), ("ROTATION", 4)]:
                accessor = doc["accessors"][instances["attributes"][key]]
                view = doc["bufferViews"][accessor["bufferView"]]
                assert (
                    accessor["componentType"] == 5126
                    and accessor["type"] == f"VEC{width}"
                )
                assert view["byteLength"] == 4 * width * accessor["count"]
                transforms[key] = np.frombuffer(
                    raw,
                    dtype="<f4",
                    offset=28 + size + view["byteOffset"],
                    count=width * accessor["count"],
                ).reshape(-1, width)
                assert np.isfinite(transforms[key]).all(), path
            assert len(transforms["TRANSLATION"]) == len(transforms["ROTATION"]) > 0, (
                path
            )
            assert np.allclose(np.linalg.norm(transforms["ROTATION"], axis=1), 1), path
            if node["mesh"] in prototypes:
                continue
            prototypes.add(node["mesh"])
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            ext = prim["extensions"]["KHR_draco_mesh_compression"]
            view = doc["bufferViews"][ext["bufferView"]]
            start = 28 + size + view.get("byteOffset", 0)
            mesh = DracoPy.decode(raw[start : start + view["byteLength"]])
            assert mesh.faces.size == doc["accessors"][prim["indices"]]["count"]
            assert (
                len(mesh.points)
                == doc["accessors"][prim["attributes"]["POSITION"]]["count"]
            )
            assert np.isfinite(mesh.points).all() and mesh.faces.max() < len(
                mesh.points
            )
            if node["name"] in ("wall", "roof"):
                attrs = ext["attributes"]
                colors = mesh.get_attribute_by_unique_id(attrs["COLOR_0"])["data"]
                assert colors.shape == (len(mesh.points), 3) and colors.max() <= 255, (
                    path
                )
                assert doc["accessors"][prim["attributes"]["COLOR_0"]]["normalized"]
                if node["name"] == "wall":
                    data = mesh.get_attribute_by_unique_id(attrs["_FACADE"])["data"]
                    assert data.shape == (len(mesh.points), 4), path
                    assert 1 <= data[:, 2].min() <= data[:, 2].max() <= 120, path
                    assert data[:, 3].max() < 256 * len(STYLES), path
                    assert not np.ptp(data[mesh.faces, 2:], axis=1).any(), path
            yield node["name"], mesh.points.astype(float), mesh.faces


def verify(folder, relation):
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    counts = Counter()
    squares = []
    edges = {}
    for chunk in manifest["chunks"]:
        if chunk["id"].startswith("streets_"):
            for key in ("visualUrl", "colliderUrl"):
                if key == "colliderUrl" and chunk[key] is None:
                    continue
                assert list(decode(folder / Path(chunk[key]).name))
            continue
        if chunk["id"] == "center":
            names = {
                name for name, _, _ in decode(folder / Path(chunk["visualUrl"]).name)
            }
            assert {"wall", "roof"} <= names
            continue
        if chunk["id"].startswith("landmark_"):
            for level in [chunk["visualUrl"], *(d["url"] for d in chunk["details"])]:
                assert list(decode(folder / level.removeprefix("/world/")))
            continue
        _, i, j = chunk["id"].split("_")
        x, z = int(i) * SIZE, int(j) * SIZE
        squares.append(sh.box(x - HALF, z - HALF, x + HALF, z + HALF))
        buildings = {}
        for key in ["visualUrl", "colliderUrl"]:
            buildings[key] = set()
            file = folder / Path(chunk[key]).name
            area = 0.0
            join = []
            for name, points, faces in decode(file):
                counts[key] += len(faces)
                if name in ("roof", "wall", "buildings"):
                    buildings[key].update(map(tuple, points))
                if name not in ("terrain", "park", "water"):
                    continue
                a, b, c = points[faces].transpose(1, 0, 2)
                areas = np.cross(b - a, c - a)[:, 1] / 2
                assert areas.min() > 0, (file, name, areas.min())
                area += areas.sum()
                if x == z == 0:
                    join.extend(sh.polygons(points[faces][:, :, [0, 2]]))
                if key == "colliderUrl":
                    for px, y, pz in points:
                        if min(abs(abs(px - x) - HALF), abs(abs(pz - z) - HALF)) < 0.01:
                            xy = (round(px), round(pz))
                            assert abs(edges.setdefault(xy, y) - y) < 0.01, (file, xy)
            if x == z == 0:
                assert sh.union_all(join).covers(CENTER.exterior), file
            expected = SIZE**2 - (sh.Polygon(JOIN_EDGE).area if x == z == 0 else 0)
            assert abs(area - expected) < 30, (file, area, expected)
        assert buildings["visualUrl"] == buildings["colliderUrl"], chunk["id"]
    city = boundary(relation)
    assert sh.union_all(squares).covers(city)
    assert len(squares) == len(set(squares))
    print(
        len(squares),
        "squares, uncovered area 0 m², triangles outside Blosm:",
        dict(counts),
    )


if __name__ == "__main__":
    verify(*sys.argv[1:])
