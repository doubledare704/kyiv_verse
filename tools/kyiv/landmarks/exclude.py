"""Remove generic center buildings that custom landmarks replace.

python exclude.py SOURCE_FOLDER TARGET_FOLDER [groups...]
Reads and writes kyiv_center_visual.glb and kyiv_center_collider.glb. A connected
shell is removed only when its whole plan lies inside one replaced footprint, or
for the walls and roof that stand inside it when neighbors touch at a corner.
Mapped paths, lawns and pools under the modeled square's paving go too; terrain stays.
"""

import json
from pathlib import Path
import struct
import sys

import DracoPy
import numpy as np
import shapely as sh
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parents[1]))
from center import groups
from footprints import REPLACED
from glb import DRACO, write

SHAPES = json.loads((Path(__file__).parent / "footprints.json").read_text())


def replaced(names):
    shapes = []
    for name in names:
        margin = 1.6 if name == "maidan_square" else 0.8
        plans = [sh.Polygon(rings[0]) for rings in SHAPES[name].values()]
        if name == "maidan_square":
            # Its generic dome roofs ignore the notches in the mapped outlines.
            plans = [p.convex_hull for p in plans]
        # Neighboring parts can share one roof, so judge touching outlines together.
        shapes += sh.get_parts(sh.union_all([p.buffer(margin) for p in plans])).tolist()
    return shapes


def keep_mask(triangles, shapes, welded=False):
    """True for triangles of shells that no replaced footprint fully contains.

    Buildings that touch at a corner form one shell. With welded, the part of such a shell
    that stands inside a replaced footprint goes too.
    """
    keep = np.ones(len(triangles), bool)
    for ids in groups(triangles):
        plan = triangles[ids].reshape(-1, 3)[:, [0, 2]]
        if any(sh.contains_xy(s, plan[:, 0], plan[:, 1]).all() for s in shapes):
            keep[ids] = False
        elif welded:
            middle = triangles[ids].mean(1)
            for s in shapes:
                if sh.contains_xy(s.buffer(-1.4), middle[:, 0], middle[:, 2]).any():
                    keep[ids[sh.contains_xy(s, plan[:, 0], plan[:, 1]).reshape(-1, 3).all(1)]] = False
    return keep


def load(path):
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    return json.loads(raw[20 : 20 + size]), raw[28 + size :]


def clear_paving(doc, payload):
    """Drop flat background overlays that the modeled square replaces."""
    paving = sh.union_all([sh.Polygon(rings[0]).buffer(0.5) for rings in SHAPES["paving"].values()])
    payload = bytearray(payload)
    gone = 0
    for node in doc["nodes"]:
        if node["name"] in ("wall", "roof", "Kyiv_Terrain"):
            continue
        prim = doc["meshes"][node["mesh"]]["primitives"][0]
        ext = prim["extensions"][DRACO]
        view = doc["bufferViews"][ext["bufferView"]]
        start = view.get("byteOffset", 0)
        mesh = DracoPy.decode(bytes(payload[start : start + view["byteLength"]]))
        points = mesh.points.astype(np.float32)
        middle = points[mesh.faces].mean(1)
        under = sh.contains_xy(paving, middle[:, 0], middle[:, 2])
        if not under.any():
            continue
        gone += int(under.sum())
        used, ids = np.unique(mesh.faces[~under], return_inverse=True)
        normals = np.ascontiguousarray(mesh.normals[used], np.float64)
        points = np.ascontiguousarray(points[used])
        faces = ids.reshape(-1, 3).astype(np.uint32)
        blob = DracoPy.encode(points, faces, quantization_bits=14, normals=normals, normal_quantization_bits=8,
                               compression_level=7)
        decoded = DracoPy.decode(blob)
        # Draco attribute types: 0 position, 1 normal.
        kinds = {a["attribute_type"]: a["unique_id"] for a in decoded.attributes}
        ext["attributes"] = dict(POSITION=kinds[0], NORMAL=kinds[1])
        ext["bufferView"] = len(doc["bufferViews"])
        doc["bufferViews"].append(dict(buffer=0, byteOffset=len(payload), byteLength=len(blob)))
        payload.extend(blob)
        doc["accessors"][prim["attributes"]["POSITION"]].update(
            count=len(decoded.points), min=decoded.points.min(0).tolist(), max=decoded.points.max(0).tolist())
        doc["accessors"][prim["attributes"]["NORMAL"]]["count"] = len(decoded.points)
        doc["accessors"][prim["indices"]].update(count=int(decoded.faces.size), componentType=5125)
    print("background triangles removed", gone)
    return bytes(payload)


def visual(source, target, shapes, square):
    doc, payload = load(source)
    parts = []
    for node in doc["nodes"]:
        if node["name"] not in ("wall", "roof"):
            continue
        prim = doc["meshes"][node["mesh"]]["primitives"][0]
        ext = prim["extensions"][DRACO]
        view = doc["bufferViews"][ext["bufferView"]]
        start = view.get("byteOffset", 0)
        mesh = DracoPy.decode(payload[start : start + view["byteLength"]])
        get = lambda key: mesh.get_attribute_by_unique_id(ext["attributes"][key])["data"]
        facade = get("_FACADE") if "_FACADE" in ext["attributes"] else None
        parts.append((node["name"], mesh.points.astype(float), mesh.faces, get("COLOR_0"), facade))
    # Judge walls and roofs of one building together.
    everything = np.vstack([points[faces] for _, points, faces, _, _ in parts])
    keep = keep_mask(everything, shapes, True)
    layers, attributes, at = {}, {}, 0
    for name, points, faces, colors, facade in parts:
        chosen = faces[keep[at : at + len(faces)]]
        at += len(faces)
        used, ids = np.unique(chosen, return_inverse=True)
        layers[name] = points[used], ids.reshape(-1, 3)
        attributes[name] = colors[used], None if facade is None else facade[used]
    if square:
        payload = clear_paving(doc, payload)
    background = [n for n in doc["nodes"] if n["name"] not in ("wall", "roof")]
    write(target, layers, True, attributes, (dict(doc, nodes=background), payload))
    print("visual triangles removed", int((~keep).sum()), "of", len(keep))
    return everything[~keep]


def collider(source, target, shapes, removed):
    doc, payload = load(source)
    node = next(n for n in doc["nodes"] if n["name"] == "Kyiv_buildings")
    prim = doc["meshes"][node["mesh"]]["primitives"][0]
    position, index = doc["accessors"][prim["attributes"]["POSITION"]], doc["accessors"][prim["indices"]]

    def read(acc, dtype, width):
        start = doc["bufferViews"][acc["bufferView"]].get("byteOffset", 0) + acc.get("byteOffset", 0)
        return np.frombuffer(payload, dtype, acc["count"] * width, start)

    points = read(position, "<f4", 3).reshape(-1, 3)
    faces = read(index, {5123: "<u2", 5125: "<u4"}[index["componentType"]], 1).reshape(-1, 3)
    triangles = points[faces].astype(float)
    keep = keep_mask(triangles, shapes)
    # The collider welds some neighbors into one shell. There, drop the walls that the visual
    # mesh dropped and every face that lies over the interior of a replaced footprint.
    middle = triangles.mean(1)
    keep &= cKDTree(removed.mean(1)).query(middle)[0] > 0.1
    inside = np.zeros(len(faces), bool)
    for shape in shapes:
        whole = sh.contains_xy(shape, triangles[:, :, 0], triangles[:, :, 2]).all(1)
        inside |= whole & sh.contains_xy(shape.buffer(-1.4), middle[:, 0], middle[:, 2])
    keep &= ~inside
    chosen = faces[keep].ravel()
    # Same buffer layout: shorten the index list in place, leaving terrain bytes untouched.
    start = doc["bufferViews"][index["bufferView"]].get("byteOffset", 0) + index.get("byteOffset", 0)
    binary = bytearray(payload)
    binary[start : start + chosen.nbytes] = chosen.tobytes()
    index["count"] = len(chosen)
    data = json.dumps(doc, separators=(",", ":")).encode()
    data += b" " * (-len(data) % 4)
    target.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(data) + len(binary), len(data), b"JSON")
        + data + struct.pack("<I4s", len(binary), b"BIN\0") + binary
    )
    print("collider triangles removed", int((~keep).sum()), "of", len(keep))


def run(source, target, *names):
    names = names or tuple(REPLACED)
    shapes = replaced(names)
    source, target = Path(source), Path(target)
    removed = visual(source / "kyiv_center_visual.glb", target / "kyiv_center_visual.glb", shapes, "maidan_square" in names)
    collider(source / "kyiv_center_collider.glb", target / "kyiv_center_collider.glb", shapes, removed)


if __name__ == "__main__":
    run(*sys.argv[1:])
