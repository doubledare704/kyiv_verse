"""Remove generic extruded OSM building shells replaced by custom Kyiv landmarks.

Usage:
    python exclude_landmarks.py [--dry-run] [WORLD_DIR]

Reads and updates only the overlapping base tiles in WORLD_DIR (default: public/world):
  - kyiv_center_{visual,collider}.glb       (St. Sophia, Golden Gate)
  - kyiv_grid_0_-1_{visual,collider}.glb    (St. Michael's, St. Andrew's, Podil Ferris Wheel)
  - kyiv_grid_1_1_{visual,collider}.glb     (Kyiv-Pechersk Lavra, Motherland Monument)
  - kyiv_grid_0_1_{visual,collider}.glb     (NSC Olimpiyskiy Stadium)
  - kyiv_grid_-2_-1_{visual,collider}.glb   (Kyiv TV Tower)

Terrain, roads, parks, water, and neighboring city blocks are preserved untouched.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import sys

import DracoPy
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import shapely as sh

sys.path.insert(0, str(Path(__file__).parents[1]))
from glb import DRACO, write as write_glb

# Surgical XZ exclusion footprints for the 9 custom landmarks.
# Each entry maps landmark id -> list of shapely Polygons defining the replaced
# building/belltower/base footprint (never neighboring city blocks).
EXCLUSION_ZONES: dict[str, list[sh.Polygon]] = {
    "landmark_lavra": [
        # Dormition Cathedral & adjacent monastery shells inside the Lavra chunk.
        sh.box(2262, 1112, 2362, 1198),
        # Great Lavra Belltower (OSM extruded shell sits west of cathedral box).
        sh.box(2214, 1120, 2248, 1154),
    ],
    "landmark_st_sophia": [
        # St. Sophia's Cathedral complex.
        sh.box(-796, -917, -722, -842),
        # St. Sophia Belltower (east of cathedral) + overlapping south-wing block.
        sh.box(-704, -891, -674, -860),
        sh.box(-728, -850, -688, -806),
    ],
    "landmark_st_michaels": [
        # St. Michael's Golden-Domed Cathedral.
        sh.box(-208, -1217, -120, -1150),
        # St. Michael's Belltower (west of cathedral facing Mykhailivska Sq).
        sh.box(-235, -1195, -210, -1170),
    ],
    "landmark_st_andrews": [
        # St. Andrew's Church and its raised terrace base.
        sh.box(-529, -1583, -474, -1528),
    ],
    "landmark_golden_gate": [
        # Golden Gate timber pavilion, gate church, and attached ramparts.
        sh.box(-843, -446, -808, -410),
    ],
    "landmark_motherland": [
        # Motherland Monument statue, conical pedestal, and outer circular museum base ring.
        sh.Point(2700, 2056).buffer(70, quad_segs=32),
    ],
    "landmark_olimpiyskiy": [
        # NSC Olimpiyskiy main stadium bowl and roof/apron corners.
        sh.box(-346, 1134, -102, 1453),
    ],
    "landmark_kyiv_tv_tower": [
        # OSM TV tower shaft, decks, and 4 sweeping lattice base legs
        # (centered ~31 m west of custom landmark bounds center).
        sh.Point(-5068, -2917).buffer(36, quad_segs=32),
    ],
    "landmark_podil_ferris_wheel": [
        # No generic OSM building shells overlap the wheel currently, kept for completeness.
        sh.box(-536, -2196, -497, -2166),
    ],
}

# Which base tiles overlap which landmarks (matches public/world/manifest.json).
TILE_LANDMARKS: dict[str, list[str]] = {
    "center": ["landmark_st_sophia", "landmark_golden_gate"],
    "grid_0_-1": ["landmark_st_michaels", "landmark_st_andrews", "landmark_podil_ferris_wheel"],
    "grid_1_1": ["landmark_lavra", "landmark_motherland"],
    "grid_0_1": ["landmark_olimpiyskiy"],
    "grid_-2_-1": ["landmark_kyiv_tv_tower"],
}

# Per-landmark exclusion mode:
#   "centroid" drops a connected shell when its XZ centroid lies inside the zone
#   (and for large multi-part shells also checks overlap > 60%).
#   "strict" requires the shell's XZ centroid AND >50% of its vertices inside.
# Both prevent clipping neighboring city blocks whose edge grazes a zone.
STRICT_LANDMARKS = {"landmark_olimpiyskiy"}


def shell_groups(triangles: np.ndarray) -> list[np.ndarray]:
    """Group triangles into connected shells (welding split sharp normals)."""
    if len(triangles) == 0:
        return []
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


def load_glb(path: Path) -> tuple[dict, bytes]:
    raw = path.read_bytes()
    if raw[:4] != b"glTF":
        raise ValueError(f"Not a GLB file: {path}")
    json_size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + json_size])
    payload = raw[28 + json_size :]
    return doc, payload


def keep_mask_for_tile(
    triangles: np.ndarray, landmark_ids: list[str]
) -> tuple[np.ndarray, dict[str, tuple[int, int]]]:
    """Return boolean keep mask per triangle and (shells, tris) removed per landmark."""
    keep = np.ones(len(triangles), dtype=bool)
    removed: dict[str, tuple[int, int]] = {lm: (0, 0) for lm in landmark_ids}
    if len(triangles) == 0:
        return keep, removed

    zones: list[tuple[str, sh.Polygon, bool]] = []
    for lm_id in landmark_ids:
        strict = lm_id in STRICT_LANDMARKS
        for poly in EXCLUSION_ZONES[lm_id]:
            sh.prepare(poly)
            zones.append((lm_id, poly, strict))

    for ids in shell_groups(triangles):
        pts = triangles[ids].reshape(-1, 3)
        px = pts[:, 0]
        pz = pts[:, 2]
        # Bounding-box center avoids weighting bias toward dense curved faces.
        cx = 0.5 * (px.min() + px.max())
        cz = 0.5 * (pz.min() + pz.max())
        for lm_id, poly, strict in zones:
            if not sh.contains_xy(poly, cx, cz):
                continue
            if strict:
                inside_frac = sh.contains_xy(poly, px, pz).mean()
                if inside_frac < 0.5:
                    continue
            keep[ids] = False
            sc, tc = removed[lm_id]
            removed[lm_id] = (sc + 1, tc + len(ids))
            break
    return keep, removed


def append_untouched_nodes(
    target_doc: dict,
    binary: bytearray,
    source_doc: dict,
    source_payload: bytes,
    skip_names: set[str],
    visual: bool,
) -> None:
    """Copy raw Draco bufferViews/accessors/materials of untouched nodes verbatim."""
    for node in source_doc["nodes"]:
        if node["name"] in skip_names:
            continue
        node_copy = dict(node)
        mesh = json.loads(json.dumps(source_doc["meshes"][node["mesh"]]))
        node_copy["mesh"] = len(target_doc["meshes"])
        target_doc["scenes"][0]["nodes"].append(len(target_doc["nodes"]))
        target_doc["nodes"].append(node_copy)
        target_doc["meshes"].append(mesh)
        for prim in mesh["primitives"]:
            ext = prim["extensions"][DRACO]
            view = source_doc["bufferViews"][ext["bufferView"]]
            start = view.get("byteOffset", 0)
            ext["bufferView"] = len(target_doc["bufferViews"])
            target_doc["bufferViews"].append(dict(view, byteOffset=len(binary)))
            binary.extend(source_payload[start : start + view["byteLength"]])
            binary.extend(bytes(-len(binary) % 4))
            for key, acc_idx in list(prim["attributes"].items()):
                prim["attributes"][key] = len(target_doc["accessors"])
                target_doc["accessors"].append(dict(source_doc["accessors"][acc_idx]))
            target_doc["accessors"].append(dict(source_doc["accessors"][prim["indices"]]))
            prim["indices"] = len(target_doc["accessors"]) - 1
            if visual and "material" in prim:
                material = source_doc["materials"][prim["material"]]
                if material not in target_doc["materials"]:
                    target_doc["materials"].append(material)
                prim["material"] = target_doc["materials"].index(material)


def write_glb_preserving_nodes(
    path: Path,
    layers: dict[str, tuple[np.ndarray, np.ndarray]],
    visual: bool,
    attributes: dict[str, tuple[np.ndarray, np.ndarray | None]] | None,
    source_doc: dict,
    source_payload: bytes,
    skip_names: set[str],
) -> None:
    """Write updated building layers with glb.write's exact Draco contract, preserving other nodes."""
    # First write only the updated layers to a temporary bytes buffer via write_glb,
    # then append untouched raw Draco nodes without re-encoding them.
    tmp_path = path.with_suffix(".tmp.glb")
    try:
        write_glb(tmp_path, layers, visual, attributes)
        g, base_binary = load_glb(tmp_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    binary = bytearray(base_binary)
    append_untouched_nodes(g, binary, source_doc, source_payload, skip_names, visual)
    g["buffers"] = [dict(byteLength=len(binary))]
    data = json.dumps(g, separators=(",", ":")).encode()
    data += b" " * (-len(data) % 4)
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(data) + len(binary), len(data), b"JSON")
        + data
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )


def decode_draco_prim(doc: dict, payload: bytes, prim: dict):
    ext = prim["extensions"][DRACO]
    view = doc["bufferViews"][ext["bufferView"]]
    start = view.get("byteOffset", 0)
    return DracoPy.decode(payload[start : start + view["byteLength"]]), ext


def process_visual(
    path: Path, landmark_ids: list[str], dry_run: bool
) -> tuple[np.ndarray, int, int, dict[str, tuple[int, int]]]:
    doc, payload = load_glb(path)
    parts = []
    for node in doc["nodes"]:
        if node["name"] not in ("wall", "roof"):
            continue
        prim = doc["meshes"][node["mesh"]]["primitives"][0]
        mesh, ext = decode_draco_prim(doc, payload, prim)
        get_attr = lambda key: mesh.get_attribute_by_unique_id(ext["attributes"][key])["data"]
        facade = get_attr("_FACADE") if "_FACADE" in ext["attributes"] else None
        parts.append((node["name"], mesh.points.astype(float), mesh.faces, get_attr("COLOR_0"), facade))

    everything = np.vstack([pts[faces] for _, pts, faces, _, _ in parts])
    keep, per_lm = keep_mask_for_tile(everything, landmark_ids)
    removed_tris = everything[~keep]
    old_size = path.stat().st_size

    if not dry_run and len(removed_tris) > 0:
        layers = {}
        attributes = {}
        at = 0
        for name, pts, faces, colors, facade in parts:
            chosen = faces[keep[at : at + len(faces)]]
            at += len(faces)
            if len(chosen) == 0:
                layers[name] = (np.zeros((0, 3), np.float32), np.zeros((0, 3), np.uint32))
                attributes[name] = (np.zeros((0, 3), np.uint8), None)
                continue
            used, ids = np.unique(chosen, return_inverse=True)
            layers[name] = (pts[used], ids.reshape(-1, 3))
            attributes[name] = (colors[used], None if facade is None else facade[used])
        write_glb_preserving_nodes(
            path, layers, True, attributes, doc, payload, {"wall", "roof"}
        )

    new_size = path.stat().st_size if not dry_run else old_size
    return removed_tris, old_size, new_size, per_lm


def process_collider_center(
    path: Path, landmark_ids: list[str], removed_visual: np.ndarray, dry_run: bool
) -> tuple[int, int, int, int]:
    """Center collider uses uncompressed POSITION/INDICES buffers."""
    doc, payload = load_glb(path)
    node = next(n for n in doc["nodes"] if n["name"] == "Kyiv_buildings")
    prim = doc["meshes"][node["mesh"]]["primitives"][0]
    pos_acc = doc["accessors"][prim["attributes"]["POSITION"]]
    idx_acc = doc["accessors"][prim["indices"]]

    def read_acc(acc: dict, dtype: str, width: int) -> np.ndarray:
        bv = doc["bufferViews"][acc["bufferView"]]
        start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        return np.frombuffer(payload, dtype, acc["count"] * width, start)

    points = read_acc(pos_acc, "<f4", 3).reshape(-1, 3)
    idx_dtype = {5123: "<u2", 5125: "<u4"}[idx_acc["componentType"]]
    faces = read_acc(idx_acc, idx_dtype, 1).reshape(-1, 3)
    triangles = points[faces].astype(float)
    keep, _ = keep_mask_for_tile(triangles, landmark_ids)
    if len(removed_visual) > 0:
        keep &= cKDTree(removed_visual.mean(1)).query(triangles.mean(1))[0] > 0.1

    removed_count = int((~keep).sum())
    old_size = path.stat().st_size
    if not dry_run and removed_count > 0:
        chosen = faces[keep].ravel().astype(idx_dtype)
        bv = doc["bufferViews"][idx_acc["bufferView"]]
        start = bv.get("byteOffset", 0) + idx_acc.get("byteOffset", 0)
        binary = bytearray(payload)
        binary[start : start + chosen.nbytes] = chosen.tobytes()
        idx_acc["count"] = len(chosen)
        data = json.dumps(doc, separators=(",", ":")).encode()
        data += b" " * (-len(data) % 4)
        path.write_bytes(
            struct.pack("<4sIII4s", b"glTF", 2, 28 + len(data) + len(binary), len(data), b"JSON")
            + data
            + struct.pack("<I4s", len(binary), b"BIN\0")
            + binary
        )
    new_size = path.stat().st_size if not dry_run else old_size
    return removed_count, len(faces), old_size, new_size


def process_collider_grid(
    path: Path, landmark_ids: list[str], removed_visual: np.ndarray, dry_run: bool
) -> tuple[int, int, int, int]:
    """Grid colliders use Draco-compressed `buildings` and `terrain` nodes."""
    doc, payload = load_glb(path)
    node = next(n for n in doc["nodes"] if n["name"] == "buildings")
    prim = doc["meshes"][node["mesh"]]["primitives"][0]
    mesh, _ = decode_draco_prim(doc, payload, prim)
    points = mesh.points.astype(float)
    faces = mesh.faces
    triangles = points[faces]
    keep, _ = keep_mask_for_tile(triangles, landmark_ids)
    if len(removed_visual) > 0:
        keep &= cKDTree(removed_visual.mean(1)).query(triangles.mean(1))[0] > 0.1

    removed_count = int((~keep).sum())
    old_size = path.stat().st_size
    if not dry_run and removed_count > 0:
        chosen = faces[keep]
        used, ids = np.unique(chosen, return_inverse=True)
        layers = {"buildings": (points[used], ids.reshape(-1, 3))}
        write_glb_preserving_nodes(path, layers, False, None, doc, payload, {"buildings"})
    new_size = path.stat().st_size if not dry_run else old_size
    return removed_count, len(faces), old_size, new_size


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Report counts without writing GLBs")
    parser.add_argument("world_dir", nargs="?", default="public/world", type=Path)
    args = parser.parse_args()

    mode = "DRY RUN" if args.dry_run else "APPLY"
    print(f"=== Landmark OSM shell exclusion ({mode}) in {args.world_dir} ===")
    for tile, lm_ids in TILE_LANDMARKS.items():
        vis_path = args.world_dir / f"kyiv_{tile}_visual.glb"
        col_path = args.world_dir / f"kyiv_{tile}_collider.glb"
        removed_vis, vis_old, vis_new, per_lm = process_visual(vis_path, lm_ids, args.dry_run)
        if tile == "center":
            col_rm, col_tot, col_old, col_new = process_collider_center(
                col_path, lm_ids, removed_vis, args.dry_run
            )
        else:
            col_rm, col_tot, col_old, col_new = process_collider_grid(
                col_path, lm_ids, removed_vis, args.dry_run
            )
        print(f"\n[{tile}] visual: -{len(removed_vis)} tris ({vis_old} -> {vis_new} B), collider: -{col_rm}/{col_tot} tris ({col_old} -> {col_new} B)")
        for lm_id, (sc, tc) in per_lm.items():
            print(f"  - {lm_id}: {sc} shells, {tc} visual tris removed")


if __name__ == "__main__":
    main()
