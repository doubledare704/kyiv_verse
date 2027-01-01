"""Survey the corridor buildings from вул. Михайла Грушевського, 28/2
to вул. Петра Сагайдачного, 4 (excluding buildings already in footprints.json).

Run from the project root:
    uv run --with shapely --with pyproj --with DracoPy --with scipy --with numpy \\
        python3 tools/kyiv/hrushevskoho_podil.py [/tmp/hrushevskoho_podil_osm.json] [--plan]

Writes tools/kyiv/landmarks/hrushevskoho_podil_buildings_plan.json and clears
replaced generic shells from center, grid_0_0, and grid_0_-1.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
from pyproj import Transformer
import shapely as sh
from shapely.ops import linemerge, polygonize

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "landmarks"))

WORLD = Path("public/world")
HERE = Path(__file__).parent
PLAN = HERE / "landmarks/hrushevskoho_podil_buildings_plan.json"
FOOTPRINTS = HERE / "landmarks/footprints.json"
DEFAULT_OSM = Path("/tmp/hrushevskoho_podil_osm.json")

TILES = ("center", "grid_0_0", "grid_0_-1", "grid_1_0")
STREETS = (
    "primary",
    "secondary",
    "tertiary",
    "residential",
    "unclassified",
    "pedestrian",
    "living_street",
)
BURIED = ("underground", "bridge", "roof", "garage", "garages")

_TRANSFORMER = Transformer.from_crs(
    "EPSG:4326",
    "+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273",
    always_xy=True,
)

# Corridor polyline from Hrushevskoho #28/2 through European Sq, Volodymyrskyi Descent, Poshtova Sq, Sahaidachnoho #4
CORRIDOR = [
    (1010.0, -30.0),
    (951.0, -64.0),
    (850.0, -245.0),
    (652.0, -312.0),
    (482.0, -601.0),
    (250.0, -760.0),
    (184.0, -840.0),
    (160.0, -1100.0),
    (120.0, -1380.0),
    (20.0, -1560.0),
    (-43.0, -1642.0),
]

AREA = sh.LineString(CORRIDOR).buffer(95.0, cap_style="round", join_style="round").union(
    sh.box(740, -360, 960, -140)  # include Rada & Mariinskyi Palace
)

# Always include these hero OSM way/relation IDs even if slightly offset from the centerline
HERO_IDS = {
    32554587,   # Hrushevskoho 28/2 Arsenalets
    32554567,   # Hotel Kyiv 26/1
    32554516,   # Halperin Mansion 22
    32554490,   # Rada corpus 2 (18/2)
    2530104,    # Verkhovna Rada (rel)
    15053407,   # Mariinskyi Palace (rel)
    963009179,  # Cabinet of Ministers 12/2
    62805158,   # Hrushevskoho 8/16
    62805191,   # National Art Museum 6
    171607051,  # Dynamo Stadium colonnade 3
    46974595,   # National Parliamentary Library 1
    107086055,  # Church of the Nativity of Christ
    112474666,  # Hotel Riviera 15
    160328994,  # Sahaidachnoho 4
    45588167,   # Sahaidachnoho 6
    45588159,   # Poshtova station 2
}


def proj(lon: float, lat: float) -> tuple[float, float]:
    x, north = _TRANSFORMER.transform(lon, lat)
    return (x, -north)


def _parse_levels(val: str | None) -> float | None:
    if not val:
        return None
    try:
        return float(val)
    except ValueError:
        return None


def _rings_from_way_ids(way_ids, ways_by_id, nodes):
    lines = []
    polys = []
    for wid in way_ids:
        w = ways_by_id.get(wid)
        if not w:
            continue
        pts = [nodes[n] for n in w.get("nodes", []) if n in nodes]
        if len(pts) < 2:
            continue
        if len(pts) >= 4 and pts[0] == pts[-1]:
            p = sh.Polygon(pts)
            if not p.is_valid:
                p = p.buffer(0)
            if not p.is_empty and p.area > 1.0:
                polys.append(p)
        else:
            lines.append(sh.LineString(pts))
    if lines:
        merged = linemerge(lines)
        for p in polygonize(merged):
            if p.area > 1.0:
                polys.append(p)
    return polys


def existing_ids() -> set[int]:
    if not FOOTPRINTS.exists():
        return set()
    doc = json.loads(FOOTPRINTS.read_text())
    out = set()
    for group in doc.values():
        if isinstance(group, dict):
            for k in group:
                if str(k).isdigit():
                    out.add(int(k))
    return out


def main():
    args = [a for a in sys.argv[1:] if a != "--plan"]
    plan_only = "--plan" in sys.argv[1:]
    osm_path = Path(args[0]) if args else DEFAULT_OSM

    doc = json.loads(osm_path.read_text())
    nodes = {}
    ways_by_id = {}
    rels = []
    streets = []

    for e in doc.get("elements", []):
        if e["type"] == "node":
            nodes[e["id"]] = proj(e["lon"], e["lat"])
        elif e["type"] == "way":
            ways_by_id[e["id"]] = e
        elif e["type"] == "relation":
            rels.append(e)

    for w in ways_by_id.values():
        t = w.get("tags", {})
        if t.get("highway") in STREETS:
            pts = [nodes[n] for n in w.get("nodes", []) if n in nodes]
            if len(pts) >= 2:
                streets.append(sh.LineString(pts))
    street_union = sh.union_all(streets) if streets else sh.GeometryCollection()

    excluded = existing_ids()
    candidates = []

    for wid, w in ways_by_id.items():
        if wid in excluded:
            continue
        t = w.get("tags", {})
        b = t.get("building")
        if not b or b in BURIED:
            continue
        pts = [nodes[n] for n in w.get("nodes", []) if n in nodes]
        if len(pts) < 4 or pts[0] != pts[-1]:
            continue
        poly = sh.Polygon(pts)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty or poly.geom_type != "Polygon" or poly.area < 25:
            continue
        if wid not in HERO_IDS and not AREA.intersects(poly):
            continue
        candidates.append((wid, poly, t))

    for r in rels:
        rid = r["id"]
        if rid in excluded:
            continue
        t = r.get("tags", {})
        b = t.get("building")
        if not b or b in BURIED:
            continue
        outers = [m["ref"] for m in r.get("members", []) if m.get("type") == "way" and m.get("role") in ("outer", "")]
        polys = _rings_from_way_ids(outers, ways_by_id, nodes)
        if not polys:
            continue
        poly = max(polys, key=lambda p: p.area)
        if poly.area < 25:
            continue
        if rid not in HERO_IDS and not AREA.intersects(poly):
            continue
        candidates.append((rid, poly, t))

    # Build plan matching palats_ukraina_plan.json format
    all_polys = [(wid, p) for wid, p, _ in candidates]
    plan = {}
    for wid, poly, t in candidates:
        poly = sh.orient_polygons(poly)
        ring = [[round(x, 2), round(z, 2)] for x, z in list(poly.exterior.coords)[:-1]]
        if len(ring) < 3:
            continue
        n = len(ring)
        sides = []
        fronts = []
        for i in range(n):
            a = ring[i]
            b = ring[(i + 1) % n]
            mid = sh.Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            edge_line = sh.LineString([a, b])
            is_party = any(oid != wid and op.distance(edge_line) < 0.8 for oid, op in all_polys)
            if is_party:
                continue
            sides.append(i)
            if not street_union.is_empty and street_union.distance(mid) < 28.0:
                fronts.append(i)
        if not fronts:
            fronts = sides[:2]
        plan[str(wid)] = dict(
            ring=ring,
            holes=[],
            sides=sides,
            fronts=fronts,
            levels=_parse_levels(t.get("building:levels")),
            roof_levels=_parse_levels(t.get("roof:levels")),
            use=t.get("building", "yes"),
            street=t.get("addr:street", ""),
            number=t.get("addr:housenumber", ""),
            name=t.get("name", ""),
            shops=[],
        )

    PLAN.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {len(plan)} buildings to {PLAN}")

    if plan_only:
        return

    # Clear overlapping generic building shells from center, grid_0_0, and grid_0_-1
    from exclude import keep_mask, visual
    from exclude_landmarks import decode_draco_prim, load_glb, write_glb_preserving_nodes

    shapes = [p.buffer(0.8) for _, p, _ in candidates]
    merged_shapes = sh.get_parts(sh.union_all(shapes)).tolist()
    for tile in TILES:
        vis_path = WORLD / f"kyiv_{tile}_visual.glb"
        if vis_path.exists():
            is_center = tile == "center"
            visual(vis_path, vis_path, merged_shapes, is_center)
            print(f"Cleared visual building shells from {vis_path}")

        col_path = WORLD / f"kyiv_{tile}_collider.glb"
        if col_path.exists():
            doc, payload = load_glb(col_path)
            b_nodes = [n for n in doc["nodes"] if n.get("name") in ("buildings", "Kyiv_buildings", "buildings_collider") or n.get("name", "").startswith(("wall", "roof", "Kyiv_buildings"))]
            if not b_nodes:
                print(f"No building collider nodes found in {col_path}")
                continue
            for node in b_nodes:
                name = node["name"]
                mesh, _ = decode_draco_prim(doc, payload, doc["meshes"][node["mesh"]]["primitives"][0])
                points, faces = mesh.points.astype(float), mesh.faces
                keep = keep_mask(points[faces], merged_shapes, True)
                print(f"{tile} {name} collider removed {int((~keep).sum())} of {len(keep)}")
                if keep.all():
                    continue
                used, ids = np.unique(faces[keep], return_inverse=True)
                write_glb_preserving_nodes(
                    col_path,
                    {name: (points[used], ids.reshape(-1, 3))},
                    False,
                    None,
                    doc,
                    payload,
                    {name},
                )
                doc, payload = load_glb(col_path)


if __name__ == "__main__":
    main()
