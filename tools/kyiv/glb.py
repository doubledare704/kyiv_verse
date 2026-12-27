"""Local GLB writer for indexed, Draco primitives."""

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


def write(path, layers, visual, attributes=None, background=None, instances=None):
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
        extra = {}
        if attributes and name in attributes:
            colors, facade = attributes[name]
            extra["colors"] = np.ascontiguousarray(colors, dtype=np.uint8)
            if facade is not None:
                extra["generic_attributes"] = {
                    1: np.ascontiguousarray(facade, dtype=np.uint16)
                }
        blob = DracoPy.encode(
            vertices,
            faces,
            quantization_bits=21,
            compression_level=5,
            quantization_origin=origin,
            quantization_range=span,
            **extra,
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
        offset = len(g["accessors"])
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
            attributes={"POSITION": offset},
            indices=offset + 1,
            extensions={DRACO: dict(bufferView=i, attributes={})},
        )
        for attr in decoded.attributes:
            semantic = {0: "POSITION", 2: "COLOR_0", 4: "_FACADE"}[
                attr["attribute_type"]
            ]
            prim["extensions"][DRACO]["attributes"][semantic] = attr["unique_id"]
            if semantic == "POSITION":
                continue
            prim["attributes"][semantic] = len(g["accessors"])
            g["accessors"].append(
                dict(
                    type="VEC3" if semantic == "COLOR_0" else "VEC4",
                    componentType=5121 if semantic == "COLOR_0" else 5123,
                    normalized=semantic == "COLOR_0",
                    count=len(decoded.points),
                )
            )
        if visual:
            prim["material"] = i
            g["materials"].append(
                dict(
                    name=name,
                    pbrMetallicRoughness=dict(
                        baseColorFactor=[1, 1, 1, 1] if extra else [*COLORS[name], 1],
                        metallicFactor=0,
                    ),
                )
            )
        g["meshes"].append(dict(primitives=[prim]))
    if instances:
        add_instances(g, binary, instances)
    if background:
        append_background(g, binary, *background)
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


def append_background(g, binary, source, payload):
    """Keep Blender terrain, roads and parks as their original compressed streams."""
    for node in source["nodes"]:
        if node["name"] == "Kyiv_buildings":
            continue
        mesh = source["meshes"][node["mesh"]]
        node["mesh"] = len(g["meshes"])
        g["scenes"][0]["nodes"].append(len(g["nodes"]))
        g["nodes"].append(node)
        g["meshes"].append(mesh)
        for prim in mesh["primitives"]:
            ext = prim["extensions"][DRACO]
            view = source["bufferViews"][ext["bufferView"]]
            start = view.get("byteOffset", 0)
            ext["bufferView"] = len(g["bufferViews"])
            g["bufferViews"].append(dict(view, byteOffset=len(binary)))
            binary.extend(payload[start : start + view["byteLength"]])
            binary.extend(bytes(-len(binary) % 4))
            for key, index in prim["attributes"].items():
                prim["attributes"][key] = len(g["accessors"])
                g["accessors"].append(source["accessors"][index])
            g["accessors"].append(source["accessors"][prim["indices"]])
            prim["indices"] = len(g["accessors"]) - 1
            material = source["materials"][prim["material"]]
            if material not in g["materials"]:
                g["materials"].append(material)
            prim["material"] = g["materials"].index(material)


def add_instances(g, binary, instances):
    """Group transforms by spatial cell while sharing each Draco prototype."""
    extension = "EXT_mesh_gpu_instancing"
    g["extensionsUsed"].append(extension)
    g["extensionsRequired"].append(extension)
    for node in list(g["nodes"]):
        name = node["name"]
        if name not in instances:
            continue
        for i, transforms in enumerate(instances[name].values()):
            target = node
            if i:
                target = dict(name=f"{name}_{i}", mesh=node["mesh"])
                g["scenes"][0]["nodes"].append(len(g["nodes"]))
                g["nodes"].append(target)
            attrs = {}
            target["extensions"] = {extension: dict(attributes=attrs)}
            for key, values in zip(("TRANSLATION", "ROTATION"), zip(*transforms)):
                data = np.asarray(values, dtype="<f4")
                attrs[key] = len(g["accessors"])
                g["accessors"].append(
                    dict(
                        type=f"VEC{data.shape[1]}",
                        componentType=5126,
                        count=len(data),
                        bufferView=len(g["bufferViews"]),
                    )
                )
                g["bufferViews"].append(
                    dict(
                        buffer=0,
                        byteOffset=len(binary),
                        byteLength=data.nbytes,
                    )
                )
                binary.extend(data.tobytes())
