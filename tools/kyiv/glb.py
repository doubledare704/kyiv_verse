"""Local GLB writer for indexed, position-only Draco primitives."""

import json
import struct
import DracoPy
import numpy as np

COLORS = {
    "terrain": [0.41, 0.39, 0.33],
    "water": [0.065, 0.24, 0.35],
    "park": [0.15, 0.32, 0.13],
    "road": [0.16, 0.16, 0.17],
    "wall": [0.62, 0.47, 0.32],
    "roof": [0.28, 0.25, 0.25],
}
DRACO = "KHR_draco_mesh_compression"


def write(path, layers, visual):
    binary = bytearray()
    g = dict(
        asset={
            "version": "2.0",
            "copyright": "© OpenStreetMap contributors, ODbL 1.0 · Microsoft Global ML Building Footprints, CDLA Permissive 2.0",
        },
        scene=0,
        scenes=[{"nodes": []}],
        nodes=[],
        meshes=[],
        accessors=[],
        bufferViews=[],
        extensionsUsed=[DRACO],
        extensionsRequired=[DRACO],
    )
    if visual:
        g["materials"] = []
    for name, (vertices, faces) in layers.items():
        if not len(faces):
            continue
        # Round before subtracting layer-specific origins to avoid differing
        # float32 ties at the wall/roof seam.
        vertices = np.ascontiguousarray(np.rint(vertices * 512) / 512, dtype=np.float32)
        faces = np.ascontiguousarray(faces, dtype=np.uint32)
        a, b, c = vertices[faces].transpose(1, 0, 2)
        faces = faces[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-5]
        if not len(faces):
            continue
        # A common binary step keeps shared coordinates identical across
        # separately compressed material layers, colliders and tile boundaries.
        origin = np.floor(vertices.min(0)).astype(float)
        span = (2**21 - 1) / 512
        assert np.max(vertices - origin) <= span, (path, name)
        blob = DracoPy.encode(
            vertices,
            faces,
            quantization_bits=21,
            compression_level=5,
            quantization_origin=origin,
            quantization_range=span,
        )
        decoded = DracoPy.decode(blob)
        # Draco can collapse near-coincident edges during quantization.
        assert (
            0 < len(decoded.faces) <= len(faces) and np.isfinite(decoded.points).all()
        )
        assert len(faces) - len(decoded.faces) <= max(5, len(faces) * 0.001), (
            path,
            name,
        )
        i = len(g["nodes"])
        g["nodes"].append(dict(name=name, mesh=i))
        g["scenes"][0]["nodes"].append(i)
        g["bufferViews"].append(
            dict(buffer=0, byteOffset=len(binary), byteLength=len(blob))
        )
        binary.extend(blob)
        binary.extend(bytes(-len(binary) % 4))
        g["accessors"].extend(
            [
                dict(
                    type="VEC3",
                    componentType=5126,
                    count=len(decoded.points),
                    min=decoded.points.min(0).tolist(),
                    max=decoded.points.max(0).tolist(),
                ),
                dict(type="SCALAR", componentType=5125, count=decoded.faces.size),
            ]
        )
        prim = dict(
            attributes={"POSITION": 2 * i},
            indices=2 * i + 1,
            extensions={DRACO: dict(bufferView=i, attributes={"POSITION": 0})},
        )
        if visual:
            prim["material"] = i
            g["materials"].append(
                dict(
                    name=name,
                    pbrMetallicRoughness=dict(
                        baseColorFactor=[*COLORS[name], 1], metallicFactor=0
                    ),
                )
            )
        g["meshes"].append(dict(primitives=[prim]))
    g["buffers"] = [dict(byteLength=len(binary))]
    data = json.dumps(g, separators=(",", ":")).encode()
    data += b" " * (-len(data) % 4)
    path.write_bytes(
        struct.pack(
            "<4sIII4s", b"glTF", 2, 28 + len(data) + len(binary), len(data), b"JSON"
        )
        + data
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )
