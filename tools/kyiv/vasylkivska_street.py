"""Rebuild the ground of Velyka Vasylkivska south of Olimpiiska:
from Fizkultury / Olimpiiska (z ~ 1430) past Palats Ukraina and Metro Palats Ukraina (z ~ 2780),
including the Palats Ukraina ceremonial front plaza and the Toronto-Kyiv plaza.

Run from the project root:
    python tools/kyiv/vasylkivska_street.py [--osm /tmp/palats_ukraina_osm.json] [--dry-run]

Reuses the cached Overpass JSON (no network requests). Reads terrain, park and water triangles from
public/world/kyiv_grid_0_1_visual.glb. With --dry-run, computes all geometry and prints stats
without writing anything to public/world/.
"""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import struct
import sys

import DracoPy
import numpy as np
import shapely as sh
from shapely import ops as shapely_ops
from pyproj import Proj

sys.path.insert(0, str(Path(__file__).parent / "landmarks"))
from environment.generate_parking import VEHICLE_NAMES, write_kprk
from environment.generate_street_props import (
    P_BENCH, P_BUS_GLASS, P_BUS_METAL, P_LAMP_KHRESHCHATYK, P_TRAFFIC_LIGHT, P_TRASH, PROP_NAMES, write_kprp,
)
from environment.generate_vegetation import SPECIES_IDS, seed_for, write_kveg
from glb import DRACO, write
from street_models import Model


def decode(path):
    """Minimal Draco GLB mesh decoder returning (node_name, points, faces)."""
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            ext = prim["extensions"][DRACO]
            view = doc["bufferViews"][ext["bufferView"]]
            start = 28 + size + view.get("byteOffset", 0)
            mesh = DracoPy.decode(raw[start : start + view["byteLength"]])
            yield node.get("name", ""), mesh.points.astype(float), mesh.faces


class Surface:
    """Planar triangle index for terrain height lookup."""

    def __init__(self, triangles):
        a, b, c = triangles.transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        keep = np.abs(normal[:, 1]) > 0.0001
        self.index = sh.STRtree(sh.polygons(triangles[keep][:, :, [0, 2]]))
        self.origin = a[keep]
        self.slope = -normal[keep][:, [0, 2]] / normal[keep, 1, None]

    def height(self, point):
        hits = self.index.query(sh.Point(point), predicate="intersects")
        if not len(hits):
            return None
        a = self.origin[hits]
        return float(
            np.max(a[:, 1] + np.sum((point - a[:, [0, 2]]) * self.slope[hits], axis=1))
        )

WORLD = Path("public/world")
ENV = WORLD / "environment"
TILE = "grid_0_1"
DEFAULT_OSM = Path("/tmp/palats_ukraina_osm.json")
PLAN = Path(__file__).parent / "landmarks/vasylkivska_plan.json"  # read by vasylkivska_props.py

# Same spherical transverse Mercator and float32 origin as extract.py / kit.py.
PROJECT = Proj("+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273")

STREET_NAME = "Велика Васильківська вулиця"
SIDE_STREETS = (
    "вулиця Фізкультури",
    "Ділова вулиця",
    "вулиця Івана Федорова",
    "Лабораторна вулиця",
    "вулиця Євгена Коновальця",
    "Предславинська вулиця",
)

Z_NORTH = 1430.0
Z_SOUTH = 2780.0
Z_COBBLES_END = 1665.0  # granite cobblestone north of Dilova -> asphalt south of Dilova

FLAG_WIDE = 1 << 4  # KRGD lane flag, FLAG_WIDE_ROADWAY in RoadGraph.ts
LANE = 3.15
ROAD, KERB, FLAT = 0.30, 0.46, 0.17

# Extent covering Velyka Vasylkivska from Fizkultury (z=1430) to Metro Palats Ukraina (z=2780),
# widened around Palats Ukraina ceremonial front plaza and Toronto-Kyiv plaza.
EXTENT = sh.union_all([
    sh.box(-735, Z_NORTH, -565, 1960),
    sh.box(-710, 1950, -520, 2150),
    sh.box(-630, 2140, -340, 2490),
    sh.box(-460, 2430, -210, 2665),
    sh.box(-400, 2650, -210, Z_SOUTH),
])

# Key plazas to force into paved footway space.
PALATS_PLAZA_BOX = sh.box(-390, 2450, -260, 2620)
TORONTO_PLAZA_BOX = sh.box(-665, 2005, -575, 2075)

# Zebra crossing anchors (Fizkultury, Dilova, Ivan Fedorov, Laboratorna, Konovaltsia, Palats Ukraina).
ZEBRAS = [
    (-633.2, 1475.4),  # Fizkultury south
    (-633.2, 1448.5),  # Fizkultury north
    (-633.7, 1659.8),  # Dilova north
    (-633.3, 1695.5),  # Dilova south
    (-631.8, 1869.3),  # Ivan Fedorov north
    (-627.4, 1894.1),  # Ivan Fedorov south
    (-499.6, 2218.4),  # Laboratorna
    (-508.6, 2195.7),  # Laboratorna north
    (-411.6, 2432.6),  # Konovaltsia north
    (-422.3, 2443.4),  # Konovaltsia south
    (-303.5, 2661.7),  # Palats Ukraina south crossing
    (-334.5, 2662.3),  # Palats Ukraina west crossing
]

# Kiosks matching the reference street photographs:
# (x, z, kind, facing_dx, facing_dz)
KIOSK_SPECS = [
    (-646.0, 1500.0, "pressa", 1.0, 0.0),      # yellow ПРЕССА near #76
    (-647.5, 1776.0, "flowers", 1.0, 0.0),     # white/blue КВІТИ ЦІЛОДОБОВО near #90 south
    (-647.5, 1785.0, "yellow_mini", 1.0, 0.0), # small yellow-top kiosk next to flowers
    (-644.0, 1836.0, "espresso", 1.0, 0.0),    # ПРОДУКТИ ХАРЧУВАННЯ / Espresso near #94
]

# Ivan Fedorov corner silver metal pedestrian guardrails: list of ((x0, z0), (x1, z1)).
GUARDRAIL_CORNERS = [
    ((-641.5, 1866.0), (-641.5, 1878.0)),
    ((-642.0, 1893.0), (-642.0, 1906.0)),
    ((-620.0, 1868.0), (-620.0, 1880.0)),
    ((-619.5, 1894.0), (-619.5, 1906.0)),
]

# Metro Palats Ukraina underpass stair way IDs in OSM.
METRO_STAIR_IDS = {
    130669997, 130669998, 130670000, 130670001,
    158268787, 158268788, 158268789, 158268792,
}


def world_xy(lon, lat):
    x, north = PROJECT(lon, lat)
    return float(x), float(-north)


def turn(q):
    """Positive when a plan triangle winds downwards in the Y-up world."""
    (ax, ay), (bx, by) = q[1] - q[0], q[2] - q[0]
    return ax * by - ay * bx


def parts(shape):
    return [p for p in sh.get_parts(shape) if p.geom_type == "Polygon"]


def read_osm(path):
    """Load roads, lawns, buildings, lamps, steps and tunnels from the cached Overpass JSON."""
    doc = json.loads(Path(path).read_text())
    nodes = {}
    lamps = []
    for e in doc.get("elements", []):
        if e["type"] == "node":
            p = world_xy(e["lon"], e["lat"])
            nodes[e["id"]] = p
            if e.get("tags", {}).get("highway") == "street_lamp":
                lamps.append(sh.Point(p))

    roads, lawns, buildings, steps, tunnels = [], [], [], [], []
    for e in doc.get("elements", []):
        if e["type"] != "way":
            continue
        t = e.get("tags", {})
        pts = [nodes[n] for n in e.get("nodes", []) if n in nodes]
        if len(pts) < 2:
            continue
        closed = len(pts) >= 4 and pts[0] == pts[-1]
        if closed and ("building" in t or t.get("landuse") in ("grass", "flowerbed")):
            poly = sh.Polygon(pts)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if not poly.is_empty:
                (buildings if "building" in t else lawns).append((poly, e["id"]))
        elif t.get("highway") == "steps":
            steps.append((sh.LineString(pts), e["id"]))
        elif t.get("highway") == "footway" and t.get("tunnel") == "yes":
            tunnels.append(sh.LineString(pts))
        elif "highway" in t and "tunnel" not in t:
            if t["highway"] in ("primary", "secondary", "tertiary", "residential", "service"):
                lanes = int(t["lanes"]) if t.get("lanes", "").isdigit() else 0
                roads.append((sh.LineString(pts), t.get("name", ""), t["highway"], lanes))
    return roads, lawns, buildings, lamps, steps, sh.union_all(tunnels) if tunnels else sh.LineString()


def beside(line, carriage, built):
    """Stair shifted slightly off the carriageway if needed: (line, half width)."""
    half, wall, gap, passage = 1.95, 0.35, 0.5, 2.0
    a, b = np.array(line.coords[0]), np.array(line.coords[-1])
    length = max(1e-6, math.dist(a, b))
    n = np.array([a[1] - b[1], b[0] - a[0]]) / length

    def reach(side, shape):
        if shape.is_empty:
            return 99.0
        rays = [sh.LineString([p, p + side * 14]).intersection(shape) for p in (a, (a + b) / 2, b)]
        return min(
            math.dist(p, sh.get_coordinates(sh.shortest_line(sh.Point(p), r))[1]) if not r.is_empty else 99.0
            for p, r in zip((a, (a + b) / 2, b), rays)
        )

    n = min(n, -n, key=lambda way: (reach(way, carriage), -reach(way, built)))
    kerb, house = reach(n, carriage), reach(-n, built)
    if house > half + wall + passage:
        return sh.LineString([a, b]), half
    if kerb > 14:
        return sh.LineString([a, b]), max(1.1, house - wall - passage)
    half = min(half, max(1.1, (kerb + house - gap - 2 * wall - passage) / 2))
    move = n * (kerb - gap - wall - half)
    return sh.LineString([a + move, b + move]), half


def layout(osm_path):
    roads, grass, buildings, posts, steps, tunnels = read_osm(osm_path)

    def clipped(r):
        return [p for p in sh.get_parts(r.intersection(EXTENT)) if p.geom_type == "LineString" and p.length > 0.5]

    lines = [(p, n if n > 0 else 5) for r, name, _, n in roads if name == STREET_NAME for p in clipped(r)]
    if not lines:
        raise RuntimeError(f"No ways found for {STREET_NAME} in {osm_path}")
    street = sh.union_all([r for r, _ in lines])

    # Zone covers carriageway + generous sidewalks + Palats Ukraina and Toronto-Kyiv plazas.
    zone = sh.union_all([
        sh.line_merge(street).buffer(26, cap_style="flat"),
        PALATS_PLAZA_BOX,
        TORONTO_PLAZA_BOX,
    ]).intersection(EXTENT)

    # Carriageway from Velyka Vasylkivska + side-street intersection stubs.
    carriage = sh.union_all([r.buffer(n * LANE / 2 + 0.35, cap_style="flat") for r, n in lines])
    side_stubs = []
    for r, name, kind, n in roads:
        if name in SIDE_STREETS and kind in ("primary", "secondary", "tertiary", "residential"):
            stub = r.intersection(zone)
            for p in sh.get_parts(stub):
                if p.geom_type == "LineString" and p.length > 0.5:
                    side_stubs.append(p.buffer(max(2, n) * LANE / 2 + 0.4, cap_style="flat"))
    if side_stubs:
        carriage = carriage.union(sh.union_all(side_stubs))

    carriage = carriage.buffer(1.8).buffer(-1.8)
    carriage = sh.union_all([
        sh.Polygon(p.exterior, [h for h in p.interiors if sh.Polygon(h).area > 60])
        for p in parts(carriage)
    ])

    built = sh.union_all([b for b, _ in buildings if b.intersects(zone)])
    carriage = carriage.intersection(zone).difference(built.buffer(0.3))

    side = sh.union_all([
        r.buffer(max(n, 2) * 1.65)
        for r, name, kind, n in roads
        if kind != "service" and name != STREET_NAME and name not in SIDE_STREETS and r.intersects(zone)
    ]) if any(kind != "service" and name != STREET_NAME and name not in SIDE_STREETS and r.intersects(zone) for r, name, kind, n in roads) else sh.Polygon()

    free = zone.difference(sh.union_all([carriage, built]))
    lawns = sh.union_all([g for g, _ in grass if g.intersects(zone)]).intersection(free.difference(side)).buffer(-0.15)
    foot = free.difference(side.difference(carriage.buffer(0.1))).difference(lawns)
    foot = foot.buffer(-0.55).buffer(0.55).intersection(foot)
    foot = sh.union_all([p for p in parts(foot) if p.area > 20 and p.distance(carriage) < 42])

    # Explicitly keep Palats Ukraina front plaza and Toronto-Kyiv plaza paved even if recessed from curb.
    palats_plaza = PALATS_PLAZA_BOX.difference(sh.union_all([carriage, built, lawns]))
    toronto_plaza = TORONTO_PLAZA_BOX.difference(sh.union_all([carriage, built, lawns]))
    foot = sh.union_all([foot, palats_plaza, toronto_plaza])

    lawns = sh.union_all([p for p in parts(lawns) if p.area > 6 and p.distance(foot) < 3])

    axes = [p for r, name, kind, _ in roads if (name == STREET_NAME or name in SIDE_STREETS) and kind != "service" for p in clipped(r)]

    # Underpass stairs for Metro Palats Ukraina & Konovaltsia underpass.
    stairs = []
    for line, way_id in steps:
        if way_id not in METRO_STAIR_IDS:
            if tunnels.is_empty or not (4 < line.length < 22 and tunnels.distance(line) < 0.5):
                continue
        if not EXTENT.intersects(line):
            continue
        ends = [sh.Point(line.coords[0]), sh.Point(line.coords[-1])]
        if not tunnels.is_empty:
            ends.sort(key=tunnels.distance)
        adj_line, half = beside(sh.LineString(ends), carriage, built)
        if half > 0.9:
            stairs.append((adj_line, half, way_id))

    # Square grassy tree pits along the curb (like reference photo #90).
    tree_pits = []
    pit_polys = []
    outer = [sh.LineString(p.exterior.coords) for p in parts(carriage)]
    for line in outer:
        for s in np.arange(14, line.length - 8, 13.5):
            a = np.array(line.interpolate(s).coords[0])
            b = np.array(line.interpolate(min(line.length, s + 0.5)).coords[0])
            if math.dist(a, b) < 0.1:
                continue
            d = (b - a) / math.dist(a, b)
            for n in (np.array([-d[1], d[0]]), np.array([d[1], -d[0]])):
                q = a + n * 2.15
                pt = sh.Point(q)
                if (
                    carriage.distance(pt) > 1.2
                    and sh.contains_xy(foot.buffer(-0.9), *q)
                    and lawns.distance(pt) > 3.5
                    and not PALATS_PLAZA_BOX.contains(pt)
                    and not TORONTO_PLAZA_BOX.contains(pt)
                    and all(math.dist(q, (px, pz)) > 8.5 for px, pz, _, _ in tree_pits)
                    and all(pt.distance(st[0]) > 4.5 for st in stairs)
                ):
                    pit_box = sh.Polygon([
                        q + d * 0.85 + n * 0.85,
                        q - d * 0.85 + n * 0.85,
                        q - d * 0.85 - n * 0.85,
                        q + d * 0.85 - n * 0.85,
                    ])
                    if foot.contains(pit_box):
                        tree_pits.append((float(q[0]), float(q[1]), float(d[0]), float(d[1])))
                        pit_polys.append(pit_box)

    if pit_polys:
        lawns = sh.union_all([lawns, *pit_polys])

    # Stone bollards along Toronto-Kyiv plaza front & side street corners.
    plaza_bollards = []
    tor_edge = TORONTO_PLAZA_BOX.boundary.intersection(carriage.buffer(7.5))
    for run in sh.get_parts(sh.line_merge(tor_edge)):
        if run.geom_type == "LineString" and run.length > 2:
            for s in np.arange(1.0, run.length - 0.5, 2.2):
                p = run.interpolate(s)
                if foot.buffer(-0.3).contains(p) and carriage.distance(p) > 0.7:
                    plaza_bollards.append((float(p.x), float(p.y)))
    # Ensure a crisp row across the Toronto-Kyiv plaza entrance (reference photo ab88388f).
    for t in np.linspace(0.0, 1.0, 7):
        bx = -620.0 + t * 2.5
        bz = 2022.0 + t * 22.0
        pt = sh.Point(bx, bz)
        if not carriage.contains(pt) and not built.contains(pt):
            plaza_bollards.append((float(bx), float(bz)))

    corner_bollards = []
    if not side.is_empty:
        corners = foot.buffer(-0.55).boundary.intersection(side.buffer(1.2)).intersection(carriage.buffer(9)).difference(carriage.buffer(0.8))
        for run in sh.get_parts(sh.line_merge(corners)):
            if run.geom_type == "LineString":
                for s in np.arange(0.3, run.length, 1.8):
                    p = run.interpolate(s)
                    corner_bollards.append((float(p.x), float(p.y)))

    nearby_posts = [p for p in posts if p.distance(street) < 36]
    return (
        lines, axes, carriage, foot, lawns, stairs,
        corner_bollards, plaza_bollards, tree_pits, nearby_posts,
    )


# ---------------------------------------------------------------- Ground surfaces


class Ground:
    """Terrain triangles from kyiv_grid_0_1_visual.glb as a cutting grid."""

    def __init__(self, triangles):
        self.surface = Surface(triangles)
        self.tree = self.surface.index

    def height(self, p):
        return self.surface.height(p)

    def lay(self, model, shape, lift, color):
        if shape.is_empty:
            return
        lift_at = lift if callable(lift) else lambda x, z: lift
        for i in self.tree.query(shape, predicate="intersects"):
            piece = shape.intersection(self.tree.geometries[i])
            a, slope = self.surface.origin[i], self.surface.slope[i]
            for part in parts(piece):
                if part.area < 0.002:
                    continue
                for t in sh.get_parts(sh.constrained_delaunay_triangles(part)):
                    q = np.array(t.exterior.coords)[:3]
                    if turn(q) > 0:
                        q = q[::-1]
                    base = len(model.vertices)
                    model.vertices += [
                        (x, a[1] + float(np.dot((x - a[0], z - a[2]), slope)) + lift_at(x, z), z)
                        for x, z in q
                    ]
                    model.colors += [tuple(bytes.fromhex(color))] * 3
                    model.faces.append((base, base + 1, base + 2))

    def curb(self, model, line, width, top, bottom, color):
        pts = np.array(sh.segmentize(line, 2.2).coords)
        for a, b in zip(pts, pts[1:]):
            d = b - a
            length = np.linalg.norm(d)
            if length < 0.05:
                continue
            n = np.array([-d[1], d[0]]) / length * width / 2
            ha, hb = self.height(a), self.height(b)
            if ha is None or hb is None:
                continue
            ring = [(a - n, ha), (b - n, hb), (b + n, hb), (a + n, ha)]
            model.solid(
                [(x, h + bottom, z) for (x, z), h in ring],
                [(x, h + top, z) for (x, z), h in ring],
                color,
            )


def load_grid_0_1_terrain():
    """Read terrain, park and water triangles from kyiv_grid_0_1_visual.glb."""
    tris = []
    for name, v, f in decode(WORLD / f"kyiv_{TILE}_visual.glb"):
        if name in ("terrain", "park", "water"):
            tris.append(v[f])
    if not tris:
        raise RuntimeError(f"No terrain/park/water meshes found in kyiv_{TILE}_visual.glb")
    return np.concatenate(tris)


def surfaces(ground, lines, carriage, foot, lawns):
    m = defaultdict(Model)
    solid = Model()
    paving = m["landmark_paving"]

    # Cobblestone north of Dilova (z < 1665) transitioning cleanly to dark asphalt south (z >= 1665).
    cobble_zone = sh.box(-900, Z_NORTH - 20, -400, Z_COBBLES_END)
    sett = carriage.intersection(cobble_zone)
    asphalt = carriage.difference(sett)
    ground.lay(m["landmark_ballast"], sett, ROAD, "6d6664")
    ground.lay(m["landmark_asphalt"], asphalt, ROAD, "4a484e")

    edge = carriage.boundary

    def lift(x, z):
        d = edge.distance(sh.Point(x, z))
        return KERB + (FLAT - KERB) * min(1.0, max(0.0, (d - 2.4) / 11.0))

    # Patterned sidewalks: light granite edge, neutral paver bands, subtle dark cross courses.
    stops = [
        (0, 0.34, "a79c92"),
        (0.34, 2.1, "aaa49b"),
        (2.1, 2.4, "6b5a55"),
        (2.4, 5.2, "938a83"),
        (5.2, 5.55, "7a6660"),
        (5.55, 9.0, "938a83"),
        (9.0, 9.35, "7a6660"),
        (9.35, 16.0, "8d857f"),
        (16.0, 60.0, "938a83"),
    ]
    ribs = sh.Polygon()
    for line, _ in lines:
        for s in np.arange(3, line.length, 6.0):
            p, q = [np.array(line.interpolate(s + e).coords[0]) for e in (-0.1, 0.1)]
            d = (q - p) / max(1e-6, np.linalg.norm(q - p))
            n = np.array([-d[1], d[0]])
            rib = sh.LineString([p - n * 38, p + n * 38]).buffer(0.15, cap_style="flat")
            ribs = ribs.union(rib.difference(ribs.buffer(1.2)))
    ribs = ribs.intersection(foot).difference(carriage.buffer(2.4))
    ground.lay(paving, ribs, lift, "7a6660")

    inside = carriage
    for a, b, color in stops:
        outside = carriage.buffer(b, quad_segs=4)
        band = foot.intersection(outside).difference(inside).difference(ribs)
        ground.lay(m["landmark_granite"] if a == 0 else paving, band, lift, color)
        inside = outside

    # Palats Ukraina ceremonial plaza and Toronto-Kyiv plaza lighter stone paving.
    plazas = sh.union_all([PALATS_PLAZA_BOX, TORONTO_PLAZA_BOX]).intersection(foot)
    if not plazas.is_empty:
        ground.lay(paving, plazas, lift, "b5aca2")

    # Raised granite kerbs along the street edge.
    for line in sh.get_parts(sh.line_merge(carriage.boundary.intersection(foot.buffer(0.3)))):
        if line.geom_type == "LineString" and line.length > 1.0:
            ground.curb(m["landmark_granite"], line, 0.16, KERB + 0.01, ROAD - 0.4, "b3a89d")

    # Grassy lawns & square sidewalk tree pits with low granite edging.
    for bed in parts(lawns):
        rise = lift(*bed.representative_point().coords[0]) + 0.08
        ground.lay(m["landmark_lawn"], bed, rise, "58793f")
        for ring in [bed.exterior, *bed.interiors]:
            ground.curb(m["landmark_granite"], sh.LineString(ring.coords), 0.16, rise + 0.07, -0.3, "a2988e")
        ground.lay(solid, bed, rise, "ffffff")

    ground.lay(solid, carriage, ROAD, "ffffff")
    for a, b in ((0, 2.4), (2.4, 13.4), (13.4, 60)):
        ground.lay(solid, foot.intersection(carriage.buffer(b)).difference(carriage.buffer(a) if a else carriage), lift, "ffffff")
    return m, solid, lift


def paint(ground, model, lines, axes, carriage):
    white = "e9e4d6"
    crossings = []
    for x, z in ZEBRAS:
        line = min(axes, key=lambda o: o.distance(sh.Point(x, z)))
        crossings.append((line, line.project(sh.Point(x, z))))
    inner = carriage.buffer(-0.4)

    def station(line, s):
        a, b = [np.array(line.interpolate(min(max(s + e, 0), line.length)).coords[0]) for e in (-0.5, 0.5)]
        d = (b - a) / max(1e-6, np.linalg.norm(b - a))
        return (a + b) / 2, d, np.array([-d[1], d[0]])

    gaps = []
    for line, s in crossings:
        p, d, n = station(line, s)
        gaps.append(sh.LineString([p - n * 8.5, p + n * 8.5]).buffer(3.2, cap_style="flat"))
    gaps = sh.union_all(gaps) if gaps else sh.Polygon()

    def mark(points, width=None):
        shape = sh.LineString(points).buffer(width / 2, cap_style="flat") if width else sh.Polygon(points)
        if inner.covers(shape) and (gaps.is_empty or not shape.intersects(gaps)):
            ground.lay(model, shape, ROAD + 0.04, white)

    for line, lanes in lines:
        # Dashed lane dividers
        for s in np.arange(4, line.length - 3, 8):
            p, d, n = station(line, s)
            for k in range(1, lanes):
                q = p + n * (k - lanes / 2) * LANE
                mark([q - d * 1.6, q + d * 1.6], 0.14)
        # Double centerline
        for s in np.arange(4, line.length - 4, 6):
            p, d, n = station(line, s)
            for w in (-0.17, 0.17):
                mark([p - d * 2.8 + n * w, p + d * 2.8 + n * w], 0.12)
        # Directional arrows
        for s in np.arange(40, line.length - 16, 85):
            p, d, n = station(line, s)
            for k in range(lanes):
                q = p + n * (k + 0.5 - lanes / 2) * LANE
                mark([q - d * 2.2, q + d * 0.8], 0.16)
                mark([q + d * 2.3, q + d * 0.7 + n * 0.42, q + d * 0.7 - n * 0.42])

    # Crisp zebra crossings
    for line, s in crossings:
        p, d, n = station(line, s)
        for k in np.arange(-7.0, 7.2, 1.0):
            shape = sh.LineString([p + n * k - d * 1.9, p + n * k + d * 1.9]).buffer(0.25, cap_style="flat")
            if inner.covers(shape):
                ground.lay(model, shape, ROAD + 0.042, white)


# ---------------------------------------------------------------- Released files


def rewrite(path, change, bits=16):
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc, payload = json.loads(raw[20 : 20 + size]), raw[28 + size :]
    fresh = {}
    done = set()
    shown = doc["scenes"][0]["nodes"]
    for index, node in enumerate(doc["nodes"]):
        if index not in shown or node["mesh"] in done:
            continue
        done.add(node["mesh"])
        prim = doc["meshes"][node["mesh"]]["primitives"][0]
        ext = prim["extensions"][DRACO]
        view = doc["bufferViews"][ext["bufferView"]]
        start = view.get("byteOffset", 0)
        mesh = DracoPy.decode(payload[start : start + view["byteLength"]])
        names = ext["attributes"]
        get = lambda key: mesh.get_attribute_by_unique_id(names[key])["data"] if key in names else None
        points = mesh.points.astype(float)
        result = change(node["name"], points, mesh.faces, get("COLOR_0"))
        if result is None:
            continue
        points, faces, colors = result
        if not len(faces):
            shown.remove(index)
            continue
        extra = {}
        if "NORMAL" in names:
            normal = np.zeros_like(points)
            t = points[faces]
            flat = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            for k in range(3):
                np.add.at(normal, faces[:, k], flat)
            extra["normals"] = np.ascontiguousarray(normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-9)[:, None])
        if colors is not None:
            extra["colors"] = np.ascontiguousarray(colors, np.uint8)
        blob = DracoPy.encode(
            np.ascontiguousarray(points, np.float32),
            np.ascontiguousarray(faces, np.uint32),
            quantization_bits=bits,
            normal_quantization_bits=8,
            compression_level=7,
            **extra,
        )
        back = DracoPy.decode(blob)
        kinds = {a["attribute_type"]: a["unique_id"] for a in back.attributes}
        ext["attributes"] = {k: kinds[{"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}[k]] for k in names}
        for key, acc_idx in prim["attributes"].items():
            doc["accessors"][acc_idx]["count"] = len(back.points)
            if key == "POSITION":
                doc["accessors"][acc_idx].update(min=back.points.min(0).tolist(), max=back.points.max(0).tolist())
        doc["accessors"][prim["indices"]].update(count=int(back.faces.size), componentType=5125)
        fresh[ext["bufferView"]] = blob
    binary = bytearray()
    for i, view in enumerate(doc["bufferViews"]):
        start = view.get("byteOffset", 0)
        data = fresh.get(i, payload[start : start + view["byteLength"]])
        view.update(byteOffset=len(binary), byteLength=len(data))
        binary += data + bytes(-len(data) % 4)
    doc["buffers"] = [dict(byteLength=len(binary))]
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(head) + len(binary), len(head), b"JSON")
        + head
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )


def cut(points, faces, area):
    tri = points[faces]
    plans = sh.polygons(tri[:, :, [0, 2]])
    touched = sh.intersects(plans, area.buffer(-0.04))
    if not touched.any():
        return None
    out = [tri[~touched]]
    for t, plan in zip(tri[touched], plans[touched]):
        normal = np.cross(t[1] - t[0], t[2] - t[0])
        if abs(normal[1]) < 1e-6 or area.covers(plan):
            continue
        for piece in parts(plan.difference(area)):
            if piece.area < 0.02:
                continue
            for q in sh.get_parts(sh.constrained_delaunay_triangles(piece)):
                c = np.array(q.exterior.coords)[:3]
                if (turn(c) > 0) == (normal[1] > 0):
                    c = c[::-1]
                y = t[0, 1] - ((c - t[0, [0, 2]]) @ normal[[0, 2]]) / normal[1]
                out.append(np.stack([c[:, 0], y, c[:, 1]], 1)[None])
    kept = np.concatenate(out)
    if not len(kept):
        return points, faces[:0], None
    flat, ids = np.unique(np.round(kept.reshape(-1, 3), 4), axis=0, return_inverse=True)
    return flat, ids.reshape(-1, 3), None


def clear_overlays(paved):
    """Cut replaced road overlay from kyiv_grid_0_1_visual.glb and street_paint/street_paving from kyiv_streets_grid_0_1_visual.glb."""
    sh.prepare(paved)
    rewrite(WORLD / f"kyiv_{TILE}_visual.glb", lambda name, p, f, _: cut(p, f, paved) if name == "road" else None)

    def details(name, p, f, colors):
        if name not in ("street_paint", "street_paving"):
            return None
        m = p[f].mean(1)
        stay = ~sh.contains_xy(paved, m[:, 0], m[:, 2])
        if stay.all():
            return None
        used, ids = np.unique(f[stay], return_inverse=True)
        return p[used], ids.reshape(-1, 3), colors[used] if colors is not None else None

    rewrite(WORLD / f"kyiv_streets_{TILE}_visual.glb", details)


def binary(name, entry, tile):
    raw = (ENV / f"{name}_{tile}.bin").read_bytes()
    grid, ox, oz = struct.unpack_from("<Hii", raw, 6)
    start = 32 + 8 * grid * grid
    rows = list(struct.iter_unpack(entry, raw[start:]))
    return [rows[a : a + n] for a, n in struct.iter_unpack("<II", raw[32:start])], grid, ox, oz


def totals(file, tile, changes, counts):
    path = ENV / file
    doc = json.loads(path.read_text())
    entry = next(t for t in doc["tiles"] if t["id"] == tile)
    for key, total, value in changes:
        doc[total] += value - entry[key]
        entry[key] = value
    kinds = doc["speciesCounts" if "speciesCounts" in doc else "kindCounts"]
    for key, delta in counts.items():
        kinds[key] = kinds.get(key, 0) + delta
    path.write_text(json.dumps(doc, indent=2) + "\n")


def furniture(ground, carriage, foot, lawns, keep_out, lift, posts, dry_run=False):
    around = sh.union_all([carriage, foot, lawns])
    sh.prepare(around)
    cells, grid, ox, oz = binary("props", "<fffBBBB", TILE)
    counts = defaultdict(int)
    shelters = []
    for i, rows in enumerate(cells):
        kept = []
        for r in rows:
            x, y, z, kind = r[:4]
            if kind == P_TRAFFIC_LIGHT:
                if sh.contains_xy(foot, x, z):
                    h = ground.height((x, z))
                    if h is not None:
                        y = h + lift(x, z)
                kept.append((x, y, z, *r[3:]))
            elif not sh.contains_xy(around, x, z):
                kept.append(r)
            else:
                if kind in (P_BUS_GLASS, P_BUS_METAL):
                    shelters.append((x, z, kind))
                counts[kind] -= 1
        cells[i] = kept

    foot_clear = foot.difference(keep_out)

    def put(x, z, kind, toward, scale=127, tint=128):
        h = ground.height((x, z))
        if h is None:
            return False
        cx, cz = int((x - ox) // 210), int((z - oz) // 210)
        if not (0 <= cx < grid and 0 <= cz < grid):
            return False
        yaw = math.atan2(toward[0], toward[1]) % math.tau
        cells[cz * grid + cx].append((x, h + lift(x, z), z, kind, round(yaw * 255 / math.tau), scale, tint))
        counts[kind] += 1
        return True

    taken = []
    clear_of = lambda p, r: all(math.dist(p, q) > r for q in taken)
    outer = [sh.LineString(p.exterior.coords) for p in parts(carriage)]
    lamps, benches = [], []

    def lamp(q, toward, gap):
        if sh.contains_xy(foot_clear, *q) and clear_of(q, gap) and all(math.dist(q, l) > gap for l in lamps):
            if put(*q, P_LAMP_KHRESHCHATYK, toward):
                lamps.append((float(q[0]), float(q[1])))
                taken.append((float(q[0]), float(q[1])))

    for post in posts:
        q = np.array(post.coords[0])
        if carriage.buffer(1.1).contains(post):
            line = min(outer, key=lambda l: l.distance(post))
            p = np.array(line.interpolate(line.project(post)).coords[0])
            out = (q - p) * (-1 if carriage.contains(post) else 1)
            q = p + out / max(1e-6, np.linalg.norm(out)) * 1.15
        lamp(q, (1, 0), 8)

    for line in outer:
        for s in np.arange(6, line.length, 6):
            p = np.array(line.interpolate(s).coords[0])
            a, b = [np.array(line.interpolate(min(line.length, max(0, s + e))).coords[0]) for e in (-0.4, 0.4)]
            d = (b - a) / max(1e-6, np.linalg.norm(b - a))
            n = np.array([-d[1], d[0]])
            n = n if carriage.distance(sh.Point(p + n)) > 0.5 else -n
            lamp(p + n * 1.15, -n, 28)

    for bed in parts(lawns):
        if bed.area < 40:
            continue
        ring = bed.exterior
        for s in np.arange(6, ring.length, 14):
            p = np.array(ring.interpolate(s).coords[0])
            a, b = [np.array(ring.interpolate((s + e) % ring.length).coords[0]) for e in (-1, 1)]
            d = (b - a) / max(1e-6, np.linalg.norm(b - a))
            n = np.array([-d[1], d[0]])
            n = -n if sh.contains_xy(bed, *(p + n)) else n
            q = p + n * 0.75
            if sh.contains_xy(foot_clear, *q) and clear_of(q, 6) and carriage.distance(sh.Point(q)) > 4:
                if put(*q, P_BENCH, n):
                    benches.append((float(q[0]), float(q[1])))
                    taken.append((float(q[0]), float(q[1])))
                    if len(benches) % 3 == 0 and sh.contains_xy(foot_clear, *(q + d * 1.7)):
                        put(*(q + d * 1.7), P_TRASH, n)

    if not dry_run:
        size, total, lamps_count = write_kprp(ENV / f"props_{TILE}.bin", ox, oz, cells)
        totals(
            "props_manifest.json", TILE,
            [("bytes", "totalBytes", size), ("propCount", "totalProps", total), ("lampCount", "totalLamps", lamps_count)],
            {PROP_NAMES[k]: n for k, n in counts.items()},
        )
    print("lamps", len(lamps), "benches", len(benches), "shelters_removed", len(shelters))
    return lamps, benches


def plant(ground, lines, carriage, foot, lawns, keep_out, lift, lamps, tree_pits, dry_run=False):
    around = sh.union_all([carriage, foot, lawns])
    sh.prepare(around)
    path = ENV / f"veg_{TILE}.bin"
    raw = path.read_bytes()
    _, _, grid, ox, oz, nt, ng, nc, _ = struct.unpack_from("<IHHiiIIII", raw)
    directory = list(struct.iter_unpack("<IIIIII", raw[32 : 32 + 24 * grid**2]))
    at = 32 + 24 * grid**2
    layers = []
    for fmt, count, key in (("<fffHHBBBB", nt, 0), ("<fffBBBB", ng, 2), ("<fffBBBB", nc, 4)):
        end = at + struct.calcsize(fmt) * count
        rows = list(struct.iter_unpack(fmt, raw[at:end]))
        at = end
        layers.append([rows[c[key] : c[key] + c[key + 1]] for c in directory])
    before = Counter(SPECIES_IDS[r[5]] for rows in layers[0] for r in rows)
    layers = [[[r for r in rows if not sh.contains_xy(around, r[0], r[2])] for rows in layer] for layer in layers]
    counts = Counter(SPECIES_IDS[r[5]] for rows in layers[0] for r in rows)
    counts.subtract(before)

    trees, cover, _ = layers
    spots = []

    def tree(x, z, species, scale, min_gap=5.5):
        if any(math.dist((x, z), q) < min_gap for q in spots) or any(math.dist((x, z), q) < 3.0 for q in lamps):
            return False
        h = ground.height((x, z))
        if h is None:
            return False
        cx, cz = int((x - ox) // 210), int((z - oz) // 210)
        if not (0 <= cx < grid and 0 <= cz < grid):
            return False
        sd = seed_for(x, z, 23)
        trees[cz * grid + cx].append((
            x, h + lift(x, z) - 0.05, z, sd & 65535,
            round(scale * (0.9 + 0.2 * (sd % 97) / 97) * 65535 / 4),
            species, (sd >> 16) % 5, (sd >> 20) & 255, sd >> 24,
        ))
        counts[SPECIES_IDS[species]] += 1
        spots.append((float(x), float(z)))
        return True

    # Place one young street tree in the center of each square grassy tree pit.
    pit_trees = []
    for x, z, _, _ in tree_pits:
        if tree(x, z, 0, 0.56, min_gap=4.5):
            pit_trees.append((x, z))

    # Larger trees in larger OSM lawns outside keep_out.
    inner = lawns.difference(keep_out).buffer(-0.8)
    for line, _ in lines:
        for s in np.arange(4, line.length, 10.0):
            p, q = [np.array(line.interpolate(min(line.length, max(0, s + e))).coords[0]) for e in (-0.5, 0.5)]
            d = (q - p) / max(1e-6, np.linalg.norm(q - p))
            for n in (np.array([-d[1], d[0]]), np.array([d[1], -d[0]])):
                strip = sh.LineString([p + n * 6, p + n * 40]).intersection(inner)
                for run in sh.get_parts(strip):
                    if run.geom_type == "LineString" and run.length > 1.2:
                        tree(*run.interpolate(0.5, normalized=True).coords[0], 0 if (int(s) // 10) % 5 else 1, 0.85)

    beds = lawns.difference(keep_out).buffer(-0.5)
    if not beds.is_empty:
        x0, z0, x1, z1 = beds.bounds
        rng = np.random.default_rng(770)
        for _ in range(int(beds.area / 10)):
            x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
            if not sh.contains_xy(beds, x, z):
                continue
            h = ground.height((x, z))
            if h is None:
                continue
            cx, cz = int((x - ox) // 210), int((z - oz) // 210)
            if 0 <= cx < grid and 0 <= cz < grid:
                sd = seed_for(x, z, 49)
                cover[cz * grid + cx].append(
                    (x, h + lift(x, z) + 0.06, z, (0, 1, 2, 9, 10, 11, 12)[sd % 7], sd & 255, 70 + sd % 60, (sd >> 16) & 255)
                )

    if not dry_run:
        size, nt, ng, nc = write_kveg(path, ox, oz, *layers)
        totals(
            "manifest.json", TILE,
            [("bytes", "totalBytes", size), ("treeCount", "totalTrees", nt), ("groundCount", "totalGround", ng), ("clusterCount", "totalClusters", nc)],
            counts,
        )
    print("trees", len(spots), "in_tree_pits", len(pit_trees))
    return spots


def parked(blocked):
    cells, _, ox, oz = binary("parked", "<fffHbbBBBB", TILE)
    keep = [[r for r in rows if not sh.contains_xy(blocked, r[0], r[2])] for rows in cells]
    gone = Counter(VEHICLE_NAMES[r[6]] for rows in cells for r in rows)
    gone.subtract(Counter(VEHICLE_NAMES[r[6]] for rows in keep for r in rows))
    print("parked cars removed", TILE, gone.total())
    entry = next(t for t in json.loads((ENV / "parked_manifest.json").read_text())["tiles"] if t["id"] == TILE)
    lots, curbs = entry["lotCount"], max(0, entry["curbCount"] - gone.total())
    size, total = write_kprk(ENV / f"parked_{TILE}.bin", ox, oz, keep, lots, curbs)
    totals(
        "parked_manifest.json", TILE,
        [("bytes", "totalBytes", size), ("vehicleCount", "totalVehicles", total), ("curbCount", "totalCurbVehicles", curbs)],
        {k: -n for k, n in gone.items()},
    )


def widen(axes, dry_run=False):
    street = sh.union_all([line.buffer(2.6, cap_style="flat") for line in axes])
    path = WORLD / f"traffic/road_{TILE}.bin"
    raw = bytearray(path.read_bytes())
    count = 0
    for at in range(32, 32 + 28 * struct.unpack_from("<I", raw, 16)[0], 28):
        if raw[at + 16] <= 2 and sh.contains_xy(street, *struct.unpack_from("<ff", raw, at + 20)):
            raw[at + 18] |= FLAG_WIDE
            count += 1
    if not dry_run:
        path.write_bytes(raw)
    print("lanes flagged", TILE, count)


def light_boxes(carriage, foot, busy):
    busy_mp = sh.MultiPoint(busy) if busy else sh.MultiPoint()
    boxes = []
    outer = [sh.LineString(p.exterior.coords) for p in parts(carriage)]
    for line in outer:
        last = -99.0
        for s in np.arange(20, line.length - 4, 2):
            p = np.array(line.interpolate(s).coords[0])
            q = np.array(line.interpolate(min(line.length, s + 0.5)).coords[0])
            if math.dist(p, q) < 0.1:
                continue
            n = np.array([p[1] - q[1], q[0] - p[0]]) / math.dist(p, q)
            n = n if carriage.distance(sh.Point(p + n)) > 0.5 else -n
            spot = sh.Point(p + n * 1.35)
            if s - last > 90 and foot.contains(spot) and (busy_mp.is_empty or busy_mp.distance(spot) > 2.5):
                boxes.append((float(spot.x), float(spot.y), float(q[0] - p[0]), float(q[1] - p[1])))
                last = s
    return boxes


def bake(kind, models):
    layers, colors = {}, {}
    for name, m in models.items():
        if not len(m.faces):
            continue
        layers[name] = np.array(m.vertices, float), np.array(m.faces)
        colors[name] = np.array(m.colors, np.uint8), None
    write(WORLD / f"kyiv_vasylkivska_south_{kind}.glb", layers, kind == "visual", colors if kind == "visual" else None)
    return np.concatenate([v for v, _ in layers.values()])


def register(points):
    path = WORLD / "manifest.json"
    doc = json.loads(path.read_text())
    low, high = np.floor(points.min(0)), np.ceil(points.max(0))
    box = lambda p: dict(zip("xyz", map(int, p)))
    entry = dict(
        id="vasylkivska_south",
        name="Velyka Vasylkivska South",
        visualUrl="/world/kyiv_vasylkivska_south_visual.glb",
        colliderUrl="/world/kyiv_vasylkivska_south_collider.glb",
        bounds=dict(min=box(low), max=box(high)),
        surfaceTag="prop",
    )
    doc["chunks"] = [c for c in doc["chunks"] if c["id"] != entry["id"]]
    doc["chunks"].insert(1, entry)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--osm", type=Path, default=DEFAULT_OSM, help="Path to cached Overpass JSON")
    parser.add_argument("--dry-run", action="store_true", help="Compute geometry and print counts without writing public/world/")
    args = parser.parse_args()

    (
        lines, axes, carriage, foot, lawns, stairs,
        corner_bollards, plaza_bollards, tree_pits, posts,
    ) = layout(args.osm)
    print(f"areas m^2: carriage={round(carriage.area)} foot={round(foot.area)} lawns={round(lawns.area)}")
    print(f"features: street_ways={len(lines)} axes={len(axes)} stairs={len(stairs)} tree_pits={len(tree_pits)} plaza_bollards={len(plaza_bollards)} corner_bollards={len(corner_bollards)}")

    terrain = load_grid_0_1_terrain()
    ground = Ground(terrain)
    models, solid, lift = surfaces(ground, lines, carriage, foot, lawns)
    paint(ground, models["landmark_paint_line"], lines, axes, carriage)

    print("mesh triangles:", {name: len(m.faces) for name, m in models.items()}, "collider:", len(solid.faces))

    keep_out = sh.union_all([
        *[l.buffer(half + 1.4, cap_style="square") for l, half, _ in stairs],
        *[sh.Point(x, z).buffer(4.2) for x, z, _, _, _ in KIOSK_SPECS],
    ])
    lamps, benches = furniture(ground, carriage, foot, lawns, keep_out, lift, posts, dry_run=args.dry_run)
    trees = plant(ground, lines, carriage, foot, lawns, keep_out, lift, lamps, tree_pits, dry_run=args.dry_run)
    boxes = light_boxes(carriage, foot.difference(keep_out), [*lamps, *benches, *trees])
    widen(axes, dry_run=args.dry_run)

    listed = lambda rows: np.round(rows, 2).tolist() if rows else []
    plan_data = dict(
        boxes=listed(boxes),
        kiosks=[[x, z, dx, dz, kind] for x, z, kind, dx, dz in KIOSK_SPECS],
        bollards=listed(corner_bollards),
        plaza_bollards=listed(plaza_bollards),
        tree_pits=listed(tree_pits),
        lamps=listed(lamps),
        stairs=[[*listed(l.coords), round(half, 2), int(way_id)] for l, half, way_id in stairs],
        guardrails=[[list(a), list(b)] for a, b in GUARDRAIL_CORNERS],
    )
    PLAN.write_text(json.dumps(plan_data, indent=2) + "\n")
    print(f"plan written: {PLAN} (boxes={len(boxes)}, kiosks={len(KIOSK_SPECS)}, stairs={len(stairs)}, guardrails={len(GUARDRAIL_CORNERS)})")

    if args.dry_run:
        print("DRY RUN: no files written to public/world/")
        return

    points = bake("visual", models)
    bake("collider", {"vasylkivska_south_terrain": solid})
    register(points)
    covered = sh.union_all([carriage, foot, lawns], grid_size=1e-3).buffer(0.05)
    clear_overlays(covered)
    parked(covered)
    print("BAKE COMPLETE: public/world/kyiv_vasylkivska_south_{visual,collider}.glb")


if __name__ == "__main__":
    main()
