"""Survey the Velyka Vasylkivska corridor from Dilova south to Metro Palats Ukraina.

Run from the project root:
    uv run --with shapely --with pyproj --with DracoPy --with scipy --with numpy \\
        python3 tools/kyiv/palats_ukraina.py [/tmp/palats_ukraina_osm.json] [--plan]

Reads an Overpass JSON export (default: /tmp/palats_ukraina_osm.json), writes
tools/kyiv/landmarks/palats_ukraina_plan.json with the outline, street fronts,
party walls, holes, and mapped shops of every building (ways and multipolygon
relations) in the corridor not already in olimpiiska_plan.json.

--plan writes palats_ukraina_plan.json only, leaving public/world/ untouched.
Outlines, street and shop names are © OpenStreetMap contributors (ODbL).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
from pyproj import Transformer
import shapely as sh
from shapely.ops import linemerge, polygonize

sys.path.insert(0, str(Path(__file__).parent / "landmarks"))

WORLD = Path("public/world")
HERE = Path(__file__).parent
PLAN = HERE / "landmarks/palats_ukraina_plan.json"
OLIMPIISKA_PLAN = HERE / "landmarks/olimpiiska_plan.json"
DEFAULT_OSM = Path("/tmp/palats_ukraina_osm.json")

TILES = ("grid_0_1",)
STREETS = (
    "primary",
    "secondary",
    "tertiary",
    "residential",
    "unclassified",
    "pedestrian",
    "living_street",
)
STADIUM = 1641145
TRADES = (
    "restaurant",
    "cafe",
    "bar",
    "pub",
    "fast_food",
    "bank",
    "pharmacy",
    "post_office",
    "dentist",
    "clinic",
    "ice_cream",
)
BURIED = ("underground", "bridge", "roof", "garage", "garages")

# Spherical transverse Mercator matching extract.py / Blosm (x east, y up, z south).
_TRANSFORMER = Transformer.from_crs(
    "EPSG:4326",
    "+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273",
    always_xy=True,
)

# Piecewise-linear Velyka Vasylkivska centerline from south edge of Olimpiiska
# (z ≈ 1580) to just past Metro Palats Ukraina (z ≈ 2860).
VV_CENTERLINE = [
    (-633.4, 1560.0),
    (-633.7, 1650.0),
    (-632.5, 1750.0),
    (-631.2, 1850.0),
    (-610.0, 1950.0),
    (-581.4, 2050.0),
    (-529.6, 2150.0),
    (-489.7, 2250.0),
    (-440.3, 2350.0),
    (-411.6, 2450.0),
    (-319.7, 2650.0),
    (-283.8, 2750.0),
    (-241.6, 2860.0),
]

# Corridor polygon: ~185m on both sides of Velyka Vasylkivska, clipped to z in [1560, 2860].
AREA = sh.LineString(VV_CENTERLINE).buffer(185.0, cap_style="flat", join_style="round").intersection(
    sh.box(-1000.0, 1560.0, 100.0, 2860.0)
)


def proj(lon: float, lat: float) -> tuple[float, float]:
    x, north = _TRANSFORMER.transform(lon, lat)
    return (x, -north)


def _parse_levels(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _way_coords(way_id: int, ways_by_id: dict[int, dict], nodes: dict[int, tuple[float, float]]) -> list[tuple[float, float]] | None:
    way = ways_by_id.get(way_id)
    if not way:
        return None
    pts = [nodes[nid] for nid in way.get("nodes", []) if nid in nodes]
    return pts if len(pts) >= 2 else None


def _rings_from_way_ids(way_ids: list[int], ways_by_id: dict[int, dict], nodes: dict[int, tuple[float, float]]) -> list[sh.Polygon]:
    lines = []
    polys = []
    for wid in way_ids:
        pts = _way_coords(wid, ways_by_id, nodes)
        if not pts:
            continue
        if len(pts) >= 4 and pts[0] == pts[-1]:
            poly = sh.Polygon(pts)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if poly.area > 0:
                polys.append(poly)
        else:
            lines.append(sh.LineString(pts))
    if lines:
        merged = linemerge(lines)
        for poly in polygonize(merged):
            if not poly.is_valid:
                poly = poly.buffer(0)
            if poly.area > 0:
                polys.append(poly)
    return polys


def _relation_polygon(rel: dict, ways_by_id: dict[int, dict], nodes: dict[int, tuple[float, float]]) -> sh.geometry.base.BaseGeometry | None:
    outer_ids = [m["ref"] for m in rel.get("members", []) if m.get("type") == "way" and m.get("role", "outer") in ("outer", "")]
    inner_ids = [m["ref"] for m in rel.get("members", []) if m.get("type") == "way" and m.get("role") == "inner"]
    outers = _rings_from_way_ids(outer_ids, ways_by_id, nodes)
    if not outers:
        return None
    geom = sh.union_all(outers)
    inners = _rings_from_way_ids(inner_ids, ways_by_id, nodes)
    if inners:
        holes = sh.union_all(inners)
        geom = geom.difference(holes)
    if not geom.is_valid:
        geom = geom.buffer(0)
    return geom if not geom.is_empty else None


def read_overpass(path: Path):
    """Parse an Overpass JSON export into projected buildings, roads, and shops."""
    data = json.loads(path.read_text(encoding="utf-8"))
    els = data.get("elements", [])
    nodes: dict[int, tuple[float, float]] = {}
    ways_by_id: dict[int, dict] = {}
    rels: list[dict] = []
    shops: list[tuple[sh.Point, str]] = []

    for e in els:
        etype = e.get("type")
        if etype == "node":
            nodes[e["id"]] = proj(e["lon"], e["lat"])
        elif etype == "way":
            ways_by_id[e["id"]] = e
        elif etype == "relation":
            rels.append(e)

    # Extract shops / amenities from nodes
    for e in els:
        if e.get("type") != "node":
            continue
        t = e.get("tags", {})
        if "name" in t and ("shop" in t or t.get("amenity") in TRADES):
            name = t.get("name:uk", t["name"])
            if len(name) < 21 and not (set(name) & set(",#№")):
                shops.append((sh.Point(nodes[e["id"]]), name))

    buildings: dict[int, tuple[sh.geometry.base.BaseGeometry, dict[str, str], str]] = {}
    roads: list[tuple[sh.LineString, str]] = []

    for wid, w in ways_by_id.items():
        t = w.get("tags", {})
        if "building" in t and t["building"] not in BURIED and t.get("location") != "underground":
            pts = [nodes[nid] for nid in w.get("nodes", []) if nid in nodes]
            if len(pts) >= 4 and pts[0] == pts[-1]:
                poly = sh.Polygon(pts)
                if not poly.is_valid:
                    poly = poly.buffer(0)
                if not poly.is_empty and poly.area > 0:
                    buildings[wid] = (poly, dict(t), "way")
        elif t.get("highway") in STREETS and "name" in t and "tunnel" not in t:
            pts = [nodes[nid] for nid in w.get("nodes", []) if nid in nodes]
            if len(pts) >= 2:
                roads.append((sh.LineString(pts), t["name"]))

    for r in rels:
        t = r.get("tags", {})
        if "building" in t and t["building"] not in BURIED and t.get("location") != "underground":
            geom = _relation_polygon(r, ways_by_id, nodes)
            if geom is not None and geom.area > 0:
                buildings[r["id"]] = (geom, dict(t), "relation")

    return buildings, roads, shops


def outward(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Unit normal out of a ring whose edges run left to right from outside (see kit.Frame)."""
    d = (b - a) / np.linalg.norm(b - a)
    return np.array([-d[1], d[0]])


def look(a: np.ndarray, b: np.ndarray, own: int, solids: list, tree: sh.STRtree, lines: sh.STRtree, names: list[str]):
    """What a wall faces: a street name, True for a party wall, or None for a yard."""
    n, votes = outward(a, b), []
    for t in (0.2, 0.5, 0.8):
        p = a + (b - a) * t
        if any(solids[i].distance(sh.Point(p + n * 0.5)) < 0.15 for i in tree.query(sh.Point(p).buffer(1)) if i != own):
            votes.append(True)
            continue
        ray = sh.LineString([p + n * 0.6, p + n * 34])
        wall = min([solids[i].distance(sh.Point(p)) for i in tree.query(ray, predicate="intersects") if i != own], default=99)
        street = lines.query(ray, predicate="intersects")
        near = min(street, key=lambda i: lines.geometries[i].distance(sh.Point(p)), default=None)
        votes.append(names[near] if near is not None and lines.geometries[near].distance(sh.Point(p)) < wall else None)
    best = max(set(votes), key=votes.count)
    return best if votes.count(best) > 1 else None


def trade(ring: list[np.ndarray], sides: list, shape: sh.geometry.base.BaseGeometry, shops: list[tuple[sh.Point, str]]):
    """Named shops of every street front as (position 0..1, name), left to right."""
    walls = [sh.LineString(e) for e, s in zip(zip(ring, ring[1:] + ring[:1]), sides) if isinstance(s, str)]
    found: list[dict[str, float]] = [{} for _ in walls]
    for point, name in shops:
        if walls and shape.distance(point) < 3:
            k = min(range(len(walls)), key=lambda i: walls[i].distance(point))
            if walls[k].distance(point) < 14:
                found[k].setdefault(name, round(walls[k].project(point, normalized=True), 3))
    return [sorted((u, name) for name, u in q.items()) for q in found]


def survey(buildings, roads, shops):
    ol_plan = json.loads(OLIMPIISKA_PLAN.read_text(encoding="utf-8")) if OLIMPIISKA_PLAN.exists() else {}
    taken = {int(k) for k in ol_plan} | {STADIUM}
    done_polys = [sh.Polygon(v["ring"]).buffer(-0.5) for v in ol_plan.values() if len(v.get("ring", [])) >= 3]
    done = sh.union_all(done_polys) if done_polys else sh.Polygon()

    entries = list(buildings.items())
    solids = [g for _, (g, _, _) in entries]
    tree = sh.STRtree(solids)
    lines = sh.STRtree([g for g, _ in roads])
    names = [n for _, n in roads]

    plan: dict[str, dict] = {}
    for own, (osm_id, (shape, tags, osm_type)) in enumerate(entries):
        middle = shape.representative_point()
        if osm_id in taken or not AREA.contains(middle) or shape.area < 22:
            continue
        if not done.is_empty and shape.intersection(done).area > shape.area * 0.4:
            continue
        # An outline drawn inside a larger one is a part of that building unless it rises higher (e.g. tower on a podium).
        own_levels = _parse_levels(tags.get("building:levels"))
        covered = False
        for i in tree.query(shape):
            if i == own or solids[i].area <= shape.area or not solids[i].buffer(0.3).covers(shape):
                continue
            other_levels = _parse_levels(entries[i][1][1].get("building:levels"))
            if own_levels is not None and other_levels is not None and own_levels > other_levels:
                continue
            covered = True
            break
        if covered:
            continue
        parts = [g for g in sh.get_parts(shape) if isinstance(g, sh.Polygon)]
        if not parts:
            continue
        body = max(parts, key=lambda g: g.area)
        coords = list(body.exterior.simplify(0.25).coords[:-1])
        if len(coords) < 3:
            continue
        ring = [np.array(c, dtype=float) for c in coords]
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) > 0:
            ring = ring[::-1]  # same winding as kit.oriented
        sides = [
            look(a, b, own, solids, tree, lines, names) if np.linalg.norm(b - a) > 2.5 else None
            for a, b in zip(ring, ring[1:] + ring[:1])
        ]
        holes = [
            np.round(h.coords[:-1], 2).tolist()
            for h in body.interiors
            if sh.Polygon(h).area > 40
        ]
        entry: dict = dict(
            ring=np.round(ring, 2).tolist(),
            sides=sides,
            holes=holes,
        )
        if osm_type == "relation":
            entry["osm_type"] = "relation"
        trades = trade(ring, sides, shape, shops)
        if any(trades):
            entry["shops"] = trades
        for key, tag in (
            ("street", "addr:street"),
            ("number", "addr:housenumber"),
            ("levels", "building:levels"),
            ("height", "height"),
            ("name", "name"),
            ("kind", "building"),
        ):
            if tag in tags:
                entry[key] = tags[tag]
        plan[str(osm_id)] = entry
    return plan


def clear(tile: str, shapes: list):
    """Drop generic building shells inside the given outlines from one tile.

    Preserves terrain, park, water, and road nodes; only strips replaced building triangles.
    """
    from exclude import keep_mask, visual
    from exclude_landmarks import decode_draco_prim, load_glb, write_glb_preserving_nodes

    vis_path = WORLD / f"kyiv_{tile}_visual.glb"
    visual(vis_path, vis_path, shapes, False)

    col_path = WORLD / f"kyiv_{tile}_collider.glb"
    doc, payload = load_glb(col_path)
    node = next(n for n in doc["nodes"] if n["name"] == "buildings")
    mesh, _ = decode_draco_prim(doc, payload, doc["meshes"][node["mesh"]]["primitives"][0])
    points, faces = mesh.points.astype(float), mesh.faces
    triangles = points[faces]
    keep = keep_mask(triangles, shapes, True)
    print(tile, "collider triangles removed", int((~keep).sum()), "of", len(keep))
    if keep.all():
        return
    used, ids = np.unique(faces[keep], return_inverse=True)
    write_glb_preserving_nodes(
        col_path,
        {"buildings": (points[used], ids.reshape(-1, 3))},
        False,
        None,
        doc,
        payload,
        {"buildings"},
    )


def main():
    args = [a for a in sys.argv[1:] if a != "--plan"]
    osm_path = Path(args[0]) if args else DEFAULT_OSM
    plan_only = "--plan" in sys.argv

    buildings, roads, shops = read_overpass(osm_path)
    plan = survey(buildings, roads, shops)
    PLAN.write_text(
        "{\n"
        + ",\n".join(
            f'"{k}":{json.dumps(v, ensure_ascii=False, separators=(",", ":"))}'
            for k, v in sorted(plan.items(), key=lambda q: int(q[0]))
        )
        + "\n}\n",
        encoding="utf-8",
    )
    rels = sum(1 for v in plan.values() if v.get("osm_type") == "relation")
    fronts = sum(1 for v in plan.values() if any(isinstance(s, str) for s in v["sides"]))
    print(f"buildings {len(plan)} (relations: {rels}), with a street front {fronts}")

    if not plan_only:
        outlines = [buildings[int(k)][0].buffer(0.8) for k in plan if int(k) in buildings]
        for tile in TILES:
            clear(tile, sh.get_parts(sh.union_all(outlines)).tolist())


if __name__ == "__main__":
    main()
