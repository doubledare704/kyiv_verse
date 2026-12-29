"""Rebuild Kyiv Center collider to match visual ground surfaces and seat curb skirts.

1. Rebuilds public/world/kyiv_center_collider.glb from:
   - exact visual Terrain.001 mesh from public/world/kyiv_center_visual.glb
   - upward-facing ground triangles (|ny| > 0.2) from visual road/path/area meshes
     (kyiv.osm_roads_*, kyiv.osm_paths_*, kyiv.osm_areas_*)
   - existing kyiv.osm_buildings.001 collider mesh preserved verbatim
2. Lowers bottom curb vertices in public/world/kyiv_streets_center_visual.glb
   (street_paving Draco primitive) by 0.32 m so curbs seat cleanly into sloped terrain.
3. Verifies visual-vs-collider ground height agreement at Zoloti Vorota.
"""

import json
import struct
import sys
from pathlib import Path

import DracoPy
import numpy as np
import shapely as sh

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools/kyiv"))
from glb import write as write_glb

WORLD = REPO / "public/world"
CENTER_VISUAL = WORLD / "kyiv_center_visual.glb"
CENTER_COLLIDER = WORLD / "kyiv_center_collider.glb"
CENTER_STREETS = WORLD / "kyiv_streets_center_visual.glb"

GROUND_PREFIXES = (
    "kyiv.osm_roads_",
    "kyiv.osm_paths_",
    "kyiv.osm_areas_",
)


def decode_glb(path: Path):
    raw = path.read_bytes()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + jlen])
    blob = raw[20 + jlen + 8 :]
    out = {}
    for mi, mesh in enumerate(gltf.get("meshes", [])):
        name = mesh.get("name") or f"mesh_{mi}"
        parts = []
        for prim in mesh["primitives"]:
            ext = prim.get("extensions", {}).get("KHR_draco_mesh_compression")
            if ext:
                bv = gltf["bufferViews"][ext["bufferView"]]
                o = bv.get("byteOffset", 0)
                dm = DracoPy.decode(blob[o : o + bv["byteLength"]])
                v = np.asarray(dm.points, dtype=np.float64).reshape(-1, 3)
                f = np.asarray(dm.faces, dtype=np.int32).reshape(-1, 3)
            else:
                pa = gltf["accessors"][prim["attributes"]["POSITION"]]
                pbv = gltf["bufferViews"][pa["bufferView"]]
                po = pbv.get("byteOffset", 0) + pa.get("byteOffset", 0)
                v = (
                    np.frombuffer(blob, dtype="<f4", count=pa["count"] * 3, offset=po)
                    .reshape(-1, 3)
                    .astype(np.float64)
                )
                ia = gltf["accessors"][prim["indices"]]
                ibv = gltf["bufferViews"][ia["bufferView"]]
                io = ibv.get("byteOffset", 0) + ia.get("byteOffset", 0)
                dt = "<u4" if ia["componentType"] == 5125 else "<u2"
                f = (
                    np.frombuffer(blob, dtype=dt, count=ia["count"], offset=io)
                    .reshape(-1, 3)
                    .astype(np.int32)
                )
            parts.append((v, f))
        out[name] = parts
    return gltf, blob, out


def merge_parts(parts):
    vs = []
    fs = []
    off = 0
    for v, f in parts:
        if len(f) == 0:
            continue
        vs.append(v)
        fs.append(f + off)
        off += len(v)
    if not vs:
        return np.empty((0, 3), dtype=np.float64), np.empty((0, 3), dtype=np.int32)
    return np.vstack(vs), np.vstack(fs)


def compact_mesh(verts: np.ndarray, faces: np.ndarray):
    used, inv = np.unique(faces.ravel(), return_inverse=True)
    return verts[used], inv.reshape(-1, 3).astype(np.int32)


def rebuild_center_collider():
    _, _, vis_meshes = decode_glb(CENTER_VISUAL)
    _, _, col_meshes = decode_glb(CENTER_COLLIDER)

    if "Terrain.001" not in vis_meshes:
        raise RuntimeError("Missing Terrain.001 in kyiv_center_visual.glb")
    if "kyiv.osm_buildings.001" not in col_meshes:
        raise RuntimeError("Missing kyiv.osm_buildings.001 in kyiv_center_collider.glb")

    terrain_v, terrain_f = merge_parts(vis_meshes["Terrain.001"])
    buildings_v, buildings_f = merge_parts(col_meshes["kyiv.osm_buildings.001"])

    ground_parts = []
    for name, parts in sorted(vis_meshes.items()):
        if not name.startswith(GROUND_PREFIXES):
            continue
        v, f = merge_parts(parts)
        if len(f) == 0:
            continue
        tris = v[f]
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        nl = np.linalg.norm(n, axis=1)
        keep = (nl > 1e-6) & (np.abs(n[:, 1]) / np.maximum(1e-6, nl) > 0.2)
        if keep.any():
            gv, gf = compact_mesh(v, f[keep])
            ground_parts.append((gv, gf))

    ground_v, ground_f = merge_parts(ground_parts)
    print(
        f"Rebuilding {CENTER_COLLIDER.name}: "
        f"terrain={len(terrain_f):,} tris, "
        f"ground_surfaces={len(ground_f):,} tris, "
        f"buildings={len(buildings_f):,} tris",
        flush=True,
    )

    write_glb(
        CENTER_COLLIDER,
        {
            "terrain": (terrain_v, terrain_f),
            "ground_surfaces": (ground_v, ground_f),
            "buildings": (buildings_v, buildings_f),
        },
        False,
    )


def _decode_draco_colors(dm, vcount: int):
    # DracoPy exposes colors as (N, 3) or (N, 4) uint8 when encoded.
    colors = getattr(dm, "colors", None)
    if colors is None or len(colors) == 0:
        return None
    arr = np.asarray(colors, dtype=np.uint8)
    if arr.ndim == 1:
        channels = len(arr) // vcount
        arr = arr.reshape(vcount, channels)
    return arr[:, :3]


def ground_center_curbs():
    raw = CENTER_STREETS.read_bytes()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + jlen])
    blob = bytearray(raw[20 + jlen + 8 :])

    mats = gltf.get("materials", [])
    target = None
    for mi, mesh in enumerate(gltf.get("meshes", [])):
        for pi, prim in enumerate(mesh.get("primitives", [])):
            mat_idx = prim.get("material")
            mat_name = mats[mat_idx].get("name", "") if mat_idx is not None else ""
            if mat_name == "street_paving":
                target = (mi, pi, prim)
                break
        if target is not None:
            break

    if target is None:
        raise RuntimeError("No street_paving primitive found in kyiv_streets_center_visual.glb")

    _, _, prim = target
    ext = prim.get("extensions", {}).get("KHR_draco_mesh_compression")
    if not ext:
        raise RuntimeError("street_paving primitive is not Draco-compressed")

    bv_idx = ext["bufferView"]
    bv = gltf["bufferViews"][bv_idx]
    o = bv.get("byteOffset", 0)
    length = bv["byteLength"]
    dm = DracoPy.decode(bytes(blob[o : o + length]))
    verts = np.asarray(dm.points, dtype=np.float64).reshape(-1, 3).copy()
    faces = np.asarray(dm.faces, dtype=np.int32).reshape(-1, 3).copy()
    colors = _decode_draco_colors(dm, len(verts))

    # Build vertex adjacency via connected faces to identify bottom curb vertices.
    # Each curb box solid has bottom vertices at h - 0.025 and top vertices at h + 0.19
    # (~0.215 m vertical step). Lower any vertex that is strictly lower than its connected
    # solid's top by > 0.10 m.
    adj = np.full(len(verts), -np.inf, dtype=np.float64)
    # Two passes propagate max Y across each curb quad prism (diameter <= 3).
    y = verts[:, 1]
    max_y = y.copy()
    for _ in range(3):
        f_max = np.maximum(np.maximum(max_y[faces[:, 0]], max_y[faces[:, 1]]), max_y[faces[:, 2]])
        np.maximum.at(max_y, faces[:, 0], f_max)
        np.maximum.at(max_y, faces[:, 1], f_max)
        np.maximum.at(max_y, faces[:, 2], f_max)

    bottom_mask = (max_y - y) > 0.10
    lowered_count = int(bottom_mask.sum())
    verts[bottom_mask, 1] -= 0.32

    enc_kwargs = dict(quantization_bits=16, compression_level=6)
    if colors is not None:
        encoded = DracoPy.encode(verts, faces=faces, colors=colors, **enc_kwargs)
    else:
        encoded = DracoPy.encode(verts, faces=faces, **enc_kwargs)

    # Append new encoded bufferView at 4-byte boundary and update accessor bounds.
    while len(blob) % 4 != 0:
        blob.append(0)
    new_offset = len(blob)
    blob.extend(encoded)
    new_len = len(encoded)

    gltf["bufferViews"][bv_idx] = {
        "buffer": 0,
        "byteOffset": new_offset,
        "byteLength": new_len,
    }
    pos_acc = gltf["accessors"][prim["attributes"]["POSITION"]]
    # Draco can split shared vertices while re-encoding disconnected kerbs.
    decoded = DracoPy.decode(encoded)
    for accessor in prim["attributes"].values():
        gltf["accessors"][accessor]["count"] = len(decoded.points)
    gltf["accessors"][prim["indices"]]["count"] = decoded.faces.size
    pos_acc["min"] = decoded.points.min(axis=0).tolist()
    pos_acc["max"] = decoded.points.max(axis=0).tolist()
    gltf["buffers"][0]["byteLength"] = len(blob)

    # Re-pack GLB with 4-byte JSON padding.
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "
    while len(blob) % 4 != 0:
        blob.append(0)
    total_len = 12 + 8 + len(json_bytes) + 8 + len(blob)
    out = bytearray()
    out.extend(struct.pack("<III", 0x46546C67, 2, total_len))
    out.extend(struct.pack("<II", len(json_bytes), 0x4E4F534A))
    out.extend(json_bytes)
    out.extend(struct.pack("<II", len(blob), 0x004E4942))
    out.extend(blob)
    CENTER_STREETS.write_bytes(out)

    print(
        f"Grounded {CENTER_STREETS.name}: lowered {lowered_count:,}/{len(verts):,} "
        f"curb bottom vertices by 0.32 m ({len(encoded):,} bytes Draco)",
        flush=True,
    )


def verify_zoloti_vorota():
    _, _, vis_meshes = decode_glb(CENTER_VISUAL)
    _, _, col_meshes = decode_glb(CENTER_COLLIDER)

    def build_ground_tree(mesh_map, names):
        parts = [merge_parts(mesh_map[n]) for n in names if n in mesh_map]
        v, f = merge_parts(parts)
        tris = v[f]
        cx = tris[:, :, 0].mean(axis=1)
        cz = tris[:, :, 2].mean(axis=1)
        m = (cx + 780) ** 2 + (cz + 360) ** 2 < 100**2
        sub = tris[m]
        a, b, c = sub[:, 0], sub[:, 1], sub[:, 2]
        n = np.cross(b - a, c - a)
        keep = np.abs(n[:, 1]) > 0.2
        sub, a, n = sub[keep], a[keep], n[keep]
        slope = -n[:, [0, 2]] / n[:, 1, None]
        return sh.STRtree(sh.polygons(sub[:, :, [0, 2]])), a, slope

    vis_names = ["Terrain.001"] + [n for n in vis_meshes if n.startswith(GROUND_PREFIXES)]
    col_names = list(col_meshes.keys())
    vtree, va, vslope = build_ground_tree(vis_meshes, vis_names)
    ctree, ca, cslope = build_ground_tree(col_meshes, col_names)

    def max_y(tree, a, slope, x, z):
        idxs = tree.query(sh.Point(x, z), predicate="intersects")
        if not len(idxs):
            return None
        ys = a[idxs, 1] + np.sum((np.array([x, z]) - a[idxs][:, [0, 2]]) * slope[idxs], axis=1)
        return float(ys.max())

    pts = [
        ("Volodymyrska road", -762.0, -355.0),
        ("W sidewalk", -768.0, -355.0),
        ("E sidewalk", -756.0, -355.0),
        ("ZV Park", -780.0, -340.0),
    ]
    print("\nZoloti Vorota ground height check (visual vs collider):")
    for label, x, z in pts:
        vy = max_y(vtree, va, vslope, x, z)
        cy = max_y(ctree, ca, cslope, x, z)
        diff = abs(vy - cy) if (vy is not None and cy is not None) else float("nan")
        print(f"  {label:20s}: visual={vy:.3f}m, collider={cy:.3f}m, |diff|={diff:.4f}m")
        assert diff <= 0.02, f"Ground mismatch at {label}: {diff:.4f}m > 0.02m"
    print("PASS: All Zoloti Vorota ground checks <= 0.02 m")


if __name__ == "__main__":
    rebuild_center_collider()
    ground_center_curbs()
    verify_zoloti_vorota()
