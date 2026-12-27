"""Repaint the original Blosm export without replacing its modeled silhouettes."""

from pathlib import Path
import json
import struct
import sys

import DracoPy
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import shapely as sh

from architecture import Architecture, wall_data
from build import CENTER, Mesh
from glb import DRACO, write


def groups(triangles):
    # The Blender export splits vertices at sharp normals. Weld only for finding
    # connected facades, leaving the original triangle corners intact for rendering.
    _, ids = np.unique(
        np.rint(triangles.reshape(-1, 3) * 100), axis=0, return_inverse=True
    )
    faces = ids.reshape(-1, 3)
    graph = coo_matrix(
        (np.ones(ids.size), (faces.ravel(), np.roll(faces, 1, axis=1).ravel()))
    )
    _, components = connected_components(graph, directed=False)
    labels = components[faces[:, 0]]
    order = labels.argsort()
    return np.split(order, np.flatnonzero(np.diff(labels[order])) + 1)


def coordinates(tris, width):
    # Most Blosm walls are pairs of triangles with two distinct plan coordinates.
    # Project onto the horizontal tangent so oblique streets keep regular bays.
    normal = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    tangent = normal[:, [2, 0]] * [1, -1]
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1e-8)
    u = np.einsum("ijk,ik->ij", tris[:, :, [0, 2]], tangent)
    u -= u.min(axis=1, keepdims=True)
    span = u.max(axis=1, keepdims=True)
    bays = np.where(span < 1.3, 0, np.maximum(1, np.rint(span / width)))
    return (u * bays / np.maximum(span, 0.001)).ravel()


def repaint(source, features, target):
    raw = Path(source).read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])
    payload = raw[28 + size :]
    node = next(n for n in doc["nodes"] if n["name"] == "Kyiv_buildings")
    architecture = Architecture(features)
    outlines = []
    tags = []
    region = CENTER.buffer(100)
    sh.prepare(region)
    for line in Path(features).open():
        if not line.startswith('["building"'):
            continue
        _, info, wkb = json.loads(line)
        geom = sh.from_wkb(wkb)
        if region.intersects(geom):
            outlines.append(geom)
            tags.append(info)
    index = sh.STRtree(outlines)
    layers = {"wall": Mesh(), "roof": Mesh()}
    for prim in doc["meshes"][node["mesh"]]["primitives"]:
        slot = doc["materials"][prim["material"]]["name"]
        view = doc["bufferViews"][prim["extensions"][DRACO]["bufferView"]]
        start = view.get("byteOffset", 0)
        mesh = DracoPy.decode(payload[start : start + view["byteLength"]])
        triangles = mesh.points[mesh.faces].astype(float)
        for group in groups(triangles):
            tris = triangles[group]
            normal = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
            area = np.linalg.norm(normal, axis=1)
            vertical = np.abs(normal[:, 1]) < 0.25 * area
            face = area.argmax()
            sample = tris[face].mean(axis=0) - normal[face] * 0.15 / max(
                area[face], 0.001
            )
            nearest = index.nearest(sh.Point(sample[0], sample[2]))
            point = outlines[nearest].representative_point()
            low, high = tris[:, :, 1].min(), tris[:, :, 1].max()
            design = architecture.design(point, tags[nearest], high - low, slot)
            for name, mask in [("wall", vertical), ("roof", ~vertical)]:
                if not mask.any():
                    continue
                selected = tris[mask]
                vertices = selected.reshape(-1, 3)
                layer = layers[name]
                layer.add(vertices, np.arange(len(vertices)).reshape(-1, 3))
                color = design[0 if name == "wall" else 1]
                layer.colors.append(np.broadcast_to(color, (len(vertices), 3)))
                if name == "wall":
                    u = coordinates(selected, design[2])
                    layer.facades.append(
                        wall_data(u, vertices[:, 1], low, high, design)
                    )
    print(architecture.styles, architecture.mapped)
    write(
        Path(target),
        {k: v.arrays() for k, v in layers.items()},
        True,
        {k: v.attributes() for k, v in layers.items()},
        (doc, payload),
    )


if __name__ == "__main__":
    repaint(*sys.argv[1:])
