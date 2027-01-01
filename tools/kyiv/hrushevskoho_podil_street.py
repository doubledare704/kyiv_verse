"""Rebuild the ground of the corridor from вул. Михайла Грушевського, 28/2
through European Square (joining cleanly without overlapping khreshchatyk),
Volodymyrskyi Descent, and Poshtova Square to вул. Петра Сагайдачного, 4.

Run from the project root:
    uv run --with shapely --with pyproj --with DracoPy --with scipy --with numpy \\
        python3 tools/kyiv/hrushevskoho_podil_street.py [--osm /tmp/hrushevskoho_podil_osm.json] [--dry-run | --carve]

--carve only fits the released hillside to the road that is already baked. A full run does that last.
Restore public/world before a full run, and after it rebuild the props model and reseat the traffic:

    blender -b --factory-startup -P tools/kyiv/landmarks/generate.py -- hp_props
    uv run --with-requirements tools/kyiv/requirements.txt python3 tools/kyiv/environment/grade_roads.py

Reuses the cached Overpass JSON (no network requests). Reads terrain, park and water
triangles from center, grid_0_0 and grid_0_-1 visual GLBs.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import struct
import sys

import DracoPy
import numpy as np
from pyproj import Proj
import shapely as sh

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "landmarks"))
from environment.generate_parking import VEHICLE_NAMES, write_kprk
from environment.generate_street_props import (
    P_BENCH,
    P_BUS_GLASS,
    P_BUS_METAL,
    P_LAMP_KHRESHCHATYK,
    P_TRAFFIC_LIGHT,
    P_TRASH,
    PROP_NAMES,
    write_kprp,
)
from environment.generate_vegetation import SPECIES_IDS, seed_for, write_kveg
from glb import DRACO, write
from street_models import Model

WORLD = Path("public/world")
ENV = WORLD / "environment"
TILES = ("center", "grid_0_0", "grid_0_-1")
DEFAULT_OSM = Path("/tmp/hrushevskoho_podil_osm.json")
PLAN = Path(__file__).parent / "landmarks/hrushevskoho_podil_plan.json"

# Same spherical transverse Mercator as extract.py / kit.py (x east, y up, z south).
PROJECT = Proj("+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273")

MAIN_STREETS = (
    "вулиця Михайла Грушевського",
    "Володимирський узвіз",
    "вулиця Петра Сагайдачного",
)
SIDE_STREETS = (
    "Музейний провулок",
    "Кріпосний провулок",
    "вулиця Івана Мазепи",
    "Боричів узвіз",
    "Боричів Тік",
    "вулиця Ігорівська",
    "Набережно-Хрещатицька вулиця",
    "Набережне шосе",
    "Паркова дорога",
    "Петрівська алея",
)

# Existing khreshchatyk street chunk extent (must not overlap to prevent Z-fighting).
KHRESHCHATYK_EXTENT = sh.union_all([
    sh.box(-420, -905, 240, 318),
    sh.box(-700, 300, -300, 690),
    sh.box(-300, 300, 40, 745),
])

FLAG_WIDE = 1 << 4
LANE = 3.15
ROAD, KERB, FLAT = 0.30, 0.46, 0.17

# The descent, and Sahaidachnoho down to Poshtova Square, lie across a hillside: there the road is level from
# side to side, on a grade averaged along the centreline.
LEVEL_SOUTH, LEVEL_NORTH = -1580.0, -895.0
PROFILE_STEP, PROFILE_HALF = 5.0, 9  # metres between grade samples, and how many are averaged to each side

# The earthworks that fit the hillside to that road.
CUT = sh.box(-200.0, LEVEL_SOUTH, 500.0, -905.0)  # stops short of the khreshchatyk chunk
BANK, BANK_SLOPE = 10.0, 1.0  # width of the earthworks beside the paving, and their rise or fall per metre
CLEAR, CELL = ROAD, 2.0  # ground stays this far under the paving, more than any kerb step; tessellation

# The hill climbs straight off this pavement; a wider ribbon drapes up it like a paved wall.
VOL_HILL, PAVEMENT = sh.box(0.0, -1505.0, 290.0, -975.0), 3.5  # down to the Poshtova plaza

# Corridor centerline zones from Hrushevskoho #28/2 (x=969, z=-63) to Sahaidachnoho #4 (x=-43, z=-1642).
RAW_EXTENT = sh.union_all([
    # Upper & lower Hrushevskoho (#28/2 -> European Square)
    sh.Polygon([(1060, 120), (1060, -190), (880, -380), (650, -560), (420, -820), (210, -830), (210, -650), (450, -400), (820, -20), (960, 140)]),
    # Konstytutsii Square / Verkhovna Rada & Mariinskyi Palace forecourt
    sh.box(740, -360, 960, -140),
    # Volodymyrskyi Descent (European Sq -> Poshtova Sq)
    sh.box(95, -1430, 290, -860),
    # Poshtova Square & Sahaidachnoho #1-#6
    sh.box(-125, -1720, 180, -1385),
])
EXTENT = RAW_EXTENT.difference(KHRESHCHATYK_EXTENT)

# Photo-verified plaza areas
KONSTYTUTSII_PLAZA = sh.box(755, -330, 935, -185)
POSHTOVA_PLAZA = sh.box(-35, -1625, 115, -1505)
FUNICULAR_PLAZA = sh.box(-95, -1575, -15, -1505)

# Photo-verified zebra crossings (world x, z)
ZEBRAS = [
    (935.0, -50.0),     # Hrushevskoho #28/2 / Arsenalets
    (835.0, -160.0),    # Hrushevskoho / Verkhovna Rada
    (610.0, -350.0),    # Cabinet of Ministers
    (460.0, -520.0),    # NAMU #6 / Dynamo #3
    (315.0, -700.0),    # Library #1
    (160.0, -960.0),    # Upper Volodymyrskyi Descent
    (20.0, -1520.0),    # Poshtova Square south
    (-30.0, -1610.0),   # Sahaidachnoho #4 corner
]

# Borychiv Uzviz's slip road crosses the pavement here; OSM tags it primary_link, which read_osm skips.
NO_LAMP = (13.2, -1621.6)

# Guardrail specifications matching street photos: (start, end, style)
GUARDRAIL_SPECS = [
    # Dynamo Stadium colonnade front (silver circular/ring guardrail)
    ((420.0, -590.0), (455.0, -630.0), "silver"),
    ((390.0, -565.0), (415.0, -590.0), "silver"),
    # Parliamentary Library #1 sidewalk guardrail (silver)
    ((280.0, -702.0), (312.0, -738.0), "silver"),
    # Hotel Riviera sidewalk edge (black wrought-iron guardrail)
    ((-42.0, -1535.0), (-72.0, -1565.0), "black"),
    ((-72.0, -1565.0), (-98.0, -1590.0), "black"),
]


# Philharmonic north-corner entry stub only (keep Volodymyrskyi Descent straight past z = -975)
PHILHARMONIC_TURN_IDS = {643747141}
PHILHARMONIC_STUB_BOX = sh.box(190, -985, 245, -945)
# Exact OSM stepped stone retaining walls behind the east (right) sidewalk past the Philharmonic corner
VOLODYMYRSKYI_EAST_WALL_IDS = {912756707, 1171598845}


def world_xy(lon: float, lat: float) -> tuple[float, float]:
    x, north = PROJECT(lon, lat)
    return float(x), float(-north)


def decode(path: Path):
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
    def __init__(self, triangles: np.ndarray):
        a, b, c = triangles.transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        keep = np.abs(normal[:, 1]) > 0.0001
        self.index = sh.STRtree(sh.polygons(triangles[keep][:, :, [0, 2]]))
        self.origin = a[keep]
        self.slope = -normal[keep][:, [0, 2]] / normal[keep, 1, None]

    def height(self, point) -> float | None:
        hits = self.index.query(sh.Point(point), predicate="intersects")
        if not len(hits):
            return None
        a = self.origin[hits]
        return float(np.max(a[:, 1] + np.sum((point - a[:, [0, 2]]) * self.slope[hits], axis=1)))

    def heights(self, points: np.ndarray) -> np.ndarray:
        """height() for many (x, z) at once, NaN beside the surface."""
        p, t = self.index.query(sh.points(points), predicate="intersects")
        a = self.origin[t]
        out = np.full(len(points), -np.inf)
        np.maximum.at(out, p, a[:, 1] + ((points[p] - a[:, [0, 2]]) * self.slope[t]).sum(1))
        return np.where(np.isinf(out), np.nan, out)


def turn(q):
    (ax, ay), (bx, by) = q[1] - q[0], q[2] - q[0]
    return ax * by - ay * bx


def parts(shape):
    return [p for p in sh.get_parts(shape) if p.geom_type == "Polygon"]


def linestrings(shape):
    return [p for p in sh.get_parts(shape) if p.geom_type == "LineString" and p.length > 0.8]


def _color(code: str):
    return np.array([int(code[i : i + 2], 16) for i in (0, 2, 4)], np.uint8)


class Ground(Surface):
    def __init__(self, triangles: np.ndarray, level_axis: sh.LineString | None = None):
        super().__init__(triangles)
        self.flat_index = sh.STRtree(sh.polygons(triangles[:, :, [0, 2]]))
        self.triangles = triangles
        self.level_axis = level_axis
        if level_axis is not None:
            self.stations = np.arange(0.0, level_axis.length + PROFILE_STEP, PROFILE_STEP)
            raw = self.heights(sh.get_coordinates(sh.line_interpolate_point(level_axis, self.stations)))
            known = ~np.isnan(raw)
            raw = np.interp(self.stations, self.stations[known], raw[known])
            window = np.ones(2 * PROFILE_HALF + 1) / (2 * PROFILE_HALF + 1)
            self.profile = np.convolve(np.pad(raw, PROFILE_HALF, "edge"), window, "valid")

    def _raw_height(self, point) -> float | None:
        return super().height(point)

    def _level_offset(self, x: float, z: float, raw_y: float) -> float:
        if self.level_axis is None or not (LEVEL_SOUTH <= z <= LEVEL_NORTH):
            return raw_y
        pt = sh.Point(x, z)
        d = float(self.level_axis.distance(pt))
        if d >= 18.0:
            return raw_y
        wt_cross = 1.0 if d <= 12.0 else max(0.0, (18.0 - d) / 6.0)
        # Smoothly blend longitudinally over 20m at both ends so there is zero step
        wt_top = min(1.0, max(0.0, (LEVEL_NORTH - z) / 20.0))
        wt_bot = min(1.0, max(0.0, (z - LEVEL_SOUTH) / 20.0))
        wt = wt_cross * wt_top * wt_bot
        if wt <= 0.0:
            return raw_y
        h_center = float(np.interp(self.level_axis.project(pt), self.stations, self.profile))
        return raw_y * (1.0 - wt) + h_center * wt

    def height(self, point) -> float | None:
        raw = self._raw_height(point)
        if raw is None:
            return None
        return self._level_offset(float(point[0]), float(point[1]), raw)

    def drape(self, piece: sh.Polygon):
        hits = self.flat_index.query(piece, predicate="intersects")
        out = []
        for t in self.triangles[hits]:
            cut_poly = piece.intersection(sh.Polygon(t[:, [0, 2]]))
            for part in parts(cut_poly):
                if part.area < 0.005:
                    continue
                normal = np.cross(t[1] - t[0], t[2] - t[0])
                if abs(normal[1]) < 1e-6:
                    continue
                for q in sh.get_parts(sh.constrained_delaunay_triangles(part)):
                    c = np.array(q.exterior.coords)[:3]
                    if turn(c) > 0:
                        c = c[::-1]
                    y = t[0, 1] - ((c - t[0, [0, 2]]) @ normal[[0, 2]]) / normal[1]
                    y = np.array([self._level_offset(float(c[i, 0]), float(c[i, 1]), float(y[i])) for i in range(3)])
                    out.append((c, y))
        return out

    def lay(self, model: Model, shape, lift, color: str):
        if shape.is_empty:
            return
        rgb = tuple(bytes.fromhex(color))
        for piece in parts(shape):
            for c, y in self.drape(piece):
                if callable(lift):
                    h = y + np.array([lift(x, z) for x, z in c])
                else:
                    h = y + lift
                base = len(model.vertices)
                model.vertices += [(float(c[i, 0]), float(h[i]), float(c[i, 1])) for i in range(3)]
                model.colors += [rgb] * 3
                model.faces.append((base, base + 1, base + 2))

    def curb(self, model: Model, line: sh.LineString, width: float, top: float, bottom: float, color: str):
        seg = sh.segmentize(line, 4.0)
        coords = np.array(seg.coords)
        for a, b in zip(coords[:-1], coords[1:]):
            d = b - a
            length = float(np.linalg.norm(d))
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


def load_terrain() -> np.ndarray:
    tris = []
    for tile in TILES:
        path = WORLD / f"kyiv_{tile}_visual.glb"
        if not path.exists():
            continue
        names = ("Kyiv_Terrain",) if tile == "center" else ("terrain", "park", "water")
        for name, v, f in decode(path):
            if name.startswith(names):
                tris.append(v[f])
    if not tris:
        raise RuntimeError("No terrain meshes found in center/grid_0_0/grid_0_-1")
    return np.concatenate(tris)


def read_osm(path: Path):
    doc = json.loads(path.read_text())
    nodes = {}
    lamps = []
    subway_entries = []
    for e in doc.get("elements", []):
        if e["type"] == "node":
            p = world_xy(e["lon"], e["lat"])
            nodes[e["id"]] = p
            t = e.get("tags", {})
            if t.get("highway") == "street_lamp":
                lamps.append(sh.Point(p))
            elif t.get("railway") == "subway_entrance":
                subway_entries.append((p, t.get("name", "")))

    roads, lawns, buildings, steps, retaining, fences = [], [], [], [], [], []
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
        elif t.get("barrier") == "retaining_wall":
            retaining.append((sh.LineString(pts), e["id"]))
        elif t.get("barrier") in ("fence", "wall"):
            fences.append(sh.LineString(pts))
        elif "highway" in t and "tunnel" not in t:
            if t["highway"] in ("primary", "secondary", "tertiary", "residential", "living_street", "service", "pedestrian"):
                lanes = int(t["lanes"]) if t.get("lanes", "").isdigit() else 0
                roads.append((sh.LineString(pts), t.get("name", ""), t["highway"], lanes, e["id"]))
    return roads, lawns, buildings, lamps, steps, retaining, fences, subway_entries


def layout(osm_path: Path):
    roads, grass, buildings, posts, steps, retaining_ways, fence_ways, subway_entries = read_osm(osm_path)

    def clipped(r):
        return [p for p in sh.get_parts(r.intersection(EXTENT)) if p.geom_type == "LineString" and p.length > 0.5]

    lines = [
        (p, n if n > 0 else 4)
        for r, name, kind, n, _ in roads
        if name in MAIN_STREETS and kind != "pedestrian"
        for p in clipped(r)
    ]
    if not lines:
        raise RuntimeError(f"No main street ways found in {osm_path}")
    street = sh.union_all([r for r, _ in lines])

    zone = sh.union_all([
        sh.line_merge(street).buffer(24, cap_style="flat"),
        KONSTYTUTSII_PLAZA,
        POSHTOVA_PLAZA,
        FUNICULAR_PLAZA,
    ]).intersection(EXTENT)

    carriage = sh.union_all([r.buffer(n * LANE / 2 + 0.35, cap_style="flat") for r, n in lines])
    side_stubs = []
    for r, name, kind, n, way_id in roads:
        if way_id in PHILHARMONIC_TURN_IDS:
            for p in sh.get_parts(r.intersection(PHILHARMONIC_STUB_BOX).intersection(zone)):
                if p.geom_type == "LineString" and p.length > 0.5:
                    side_stubs.append(p.buffer(3.2, cap_style="round"))
        elif name in SIDE_STREETS and kind in ("primary", "secondary", "tertiary", "residential"):
            for p in sh.get_parts(r.intersection(zone)):
                if p.geom_type == "LineString" and p.length > 0.5:
                    side_stubs.append(p.buffer(max(2, n) * LANE / 2 + 0.35, cap_style="flat"))
    if side_stubs:
        carriage = carriage.union(sh.union_all(side_stubs))

    carriage = carriage.buffer(1.6).buffer(-1.6)
    carriage = sh.union_all([
        sh.Polygon(p.exterior, [h for h in p.interiors if sh.Polygon(h).area > 50])
        for p in parts(carriage)
    ])

    built = sh.union_all([b for b, _ in buildings if b.intersects(zone)])
    carriage = carriage.intersection(zone).difference(built.buffer(0.8))

    other_roads = [
        r.buffer(max(n, 2) * 1.55)
        for r, name, kind, n, way_id in roads
        if kind not in ("service", "pedestrian", "living_street") and way_id not in PHILHARMONIC_TURN_IDS and name not in MAIN_STREETS and name not in SIDE_STREETS and r.intersects(zone)
    ]
    side = sh.union_all(other_roads) if other_roads else sh.Polygon()

    free = zone.difference(sh.union_all([carriage, built]))
    lawns = sh.union_all([g for g, _ in grass if g.intersects(zone)]).intersection(free.difference(side)).buffer(-0.15)
    foot = free.difference(side.difference(carriage.buffer(0.1))).difference(lawns)
    foot = foot.buffer(-0.45).buffer(0.45).intersection(foot)
    foot = sh.union_all([p for p in parts(foot) if p.area > 18 and p.distance(carriage) < 42])

    for plaza in (KONSTYTUTSII_PLAZA, POSHTOVA_PLAZA, FUNICULAR_PLAZA):
        patch = plaza.intersection(EXTENT).difference(sh.union_all([carriage, built, lawns]))
        if not patch.is_empty:
            foot = foot.union(patch)

    foot = foot.difference(VOL_HILL.difference(carriage.buffer(PAVEMENT)))
    lawns = lawns.difference(VOL_HILL)  # the hillside is grass already, and edged beds on it float
    lawns = sh.union_all([p for p in parts(lawns) if p.area > 8 and p.distance(foot) < 4])
    axes = [p for r, name, kind, _, _ in roads if (name in MAIN_STREETS or name in SIDE_STREETS) and kind not in ("service", "pedestrian") for p in clipped(r)]

    # Filter OSM retaining walls: keep ONLY the east-side stepped stone soil-retaining walls
    # behind the pedestrian sidewalk after the Philharmonic corner (left/west side stays open grass).
    no_wall_zone = sh.union_all([
        carriage.buffer(8.0),
        sh.box(95, -1430, 290, -860),
        sh.box(150, -980, 280, -850),
    ])
    retaining_lines = []
    for w, way_id in retaining_ways:
        if way_id in VOLODYMYRSKYI_EAST_WALL_IDS:
            clipped_wall = w.intersection(EXTENT.difference(carriage.buffer(1.8)))
            for p in linestrings(clipped_wall):
                if p.length > 4.0:
                    retaining_lines.append(p)
        elif w.intersects(EXTENT):
            clipped_wall = w.intersection(EXTENT).difference(no_wall_zone)
            for p in linestrings(clipped_wall):
                if p.length > 4.0:
                    retaining_lines.append(p)

    phil_front = sh.box(180, -960, 260, -880)
    fence_lines = []
    for w in fence_ways:
        if w.intersects(EXTENT) and (w.intersects(KONSTYTUTSII_PLAZA.buffer(30)) or w.intersects(sh.box(250, -760, 350, -680))):
            clipped_fence = w.intersection(EXTENT).difference(phil_front)
            for p in linestrings(clipped_fence):
                if p.length > 4.0:
                    fence_lines.append(p)

    # Stairs (Magdeburg Law Monument + Funicular steps)
    stair_specs = []
    for s, wid in steps:
        if s.intersects(EXTENT) and 3.0 < s.length < 60.0:
            stair_specs.append((list(s.coords), 1.8, int(wid)))

    # Subway entrance stubs at Poshtova Square
    metro_entries = []
    for (x, z), name in subway_entries:
        if EXTENT.contains(sh.Point(x, z)):
            metro_entries.append((round(x, 2), round(z, 2), name))

    # Tree pits on flatter sidewalk aprons (Hrushevskoho upper & Sahaidachnoho/Poshtova)
    tree_pits = []
    pit_polys = []
    flat_zones = sh.union_all([
        sh.box(740, -340, 1040, 100),   # upper Hrushevskoho
        sh.box(-100, -1690, 90, -1490), # Poshtova / Sahaidachnoho
    ])
    for poly in parts(carriage):
        line = sh.LineString(poly.exterior.coords)
        for s in np.arange(16, line.length - 10, 18.0):
            a = np.array(line.interpolate(s).coords[0])
            b = np.array(line.interpolate(min(line.length, s + 0.5)).coords[0])
            if math.dist(a, b) < 0.1:
                continue
            d = (b - a) / math.dist(a, b)
            for n in (np.array([-d[1], d[0]]), np.array([d[1], -d[0]])):
                c = a + n * 1.45
                pt = sh.Point(c)
                if not flat_zones.contains(pt):
                    continue
                if foot.contains(pt.buffer(0.95)) and all(pt.distance(p) > 6.0 for p in pit_polys):
                    tree_pits.append((float(c[0]), float(c[1]), float(n[0]), float(n[1])))
                    pit_polys.append(pt)

    # Bollards: fluted grey-blue near #28/2, metal along Volodymyrskyi Descent east side, terracotta at Sahaidachnoho #4
    bollards = []
    for x, z, style in [
        *[(938 + i * 2.6, -54 - i * 2.2, "fluted") for i in range(6)],
        *[(164 + i * 1.8, -1100 - i * 5.0, "metal") for i in range(10)],
        *[(146 + i * 1.4, -1160 - i * 5.0, "metal") for i in range(10)],
        *[(-33 - i * 2.4, -1626 - i * 1.9, "terracotta") for i in range(6)],
    ]:
        bollards.append([round(x, 2), round(z, 2), style])

    vol_lines = [r for r, name, kind, _, _ in roads if name == "Володимирський узвіз" and kind != "pedestrian"]
    vol_axis = sh.line_merge(sh.union_all(vol_lines)) if vol_lines else None
    # The same road carries on as Sahaidachnoho, and stays level down to Poshtova Square.
    on = sh.box(-100.0, LEVEL_SOUTH - 20, 250.0, -1390.0)
    lower = [r.intersection(on) for r, name, kind, _, _ in roads if name == "вулиця Петра Сагайдачного" and kind != "pedestrian" and r.intersects(on)]
    level_axis = sh.line_merge(sh.union_all([*vol_lines, *lower])) if vol_lines else None
    assert level_axis is None or level_axis.geom_type == "LineString", "the leveled road is not one line"
    return (
        lines, axes, carriage, foot, lawns, posts,
        retaining_lines, fence_lines, stair_specs, metro_entries, tree_pits, bollards, vol_axis, level_axis,
    )


def surfaces(ground: Ground, lines, carriage, foot, lawns, vol_axis=None):
    m = defaultdict(Model)
    solid = Model()
    paving = m["landmark_paving"]

    # Photo-verified surface transitions:
    # - Upper Hrushevskoho (east of CabMin x >= 550): smooth dark grey asphalt
    # - Lower Hrushevskoho (x < 550) & full Volodymyrskyi Descent: dark black granite sett cobblestone
    # - Poshtova Square & Sahaidachnoho: smooth dark grey asphalt
    cobble_parts = [sh.box(200, -910, 550, -340)]
    if vol_axis is not None:
        cobble_parts.append(vol_axis.buffer(4 * LANE / 2 + 0.8, cap_style="flat"))
    cobble_zone = sh.union_all(cobble_parts)
    sett = carriage.intersection(cobble_zone)
    asphalt = carriage.difference(sett)
    ground.lay(m["landmark_ballast"], sett, ROAD, "34363a")
    ground.lay(m["landmark_asphalt"], asphalt, ROAD, "4c4e51")

    edge = carriage.boundary

    def lift(x, z):
        d = edge.distance(sh.Point(x, z))
        return KERB + (FLAT - KERB) * min(1.0, max(0.0, (d - 2.2) / 10.0))

    # Sidewalks: smooth grey asphalt on Volodymyrskyi Descent, dark grey pavers on Poshtova/Sahaidachnoho,
    # warm grey & pinkish-terracotta banded pavers on Konstytutsii Square / upper Hrushevskoho
    vol_zone = sh.box(90, -1410, 290, -860)
    vol_foot = foot.intersection(vol_zone)
    ground.lay(m["landmark_asphalt"], vol_foot, lift, "5a5b5d")

    other_foot = foot.difference(vol_zone)
    inside = carriage
    for a, b, color in (
        (0, 0.34, "a59c94"),
        (0.34, 2.2, "8e8a86"),
        (2.2, 5.4, "857f7c"),
        (5.4, 9.0, "938b85"),
        (9.0, 60.0, "888484"),
    ):
        outside = carriage.buffer(b, quad_segs=4)
        band = other_foot.intersection(outside).difference(inside)
        ground.lay(m["landmark_granite"] if a == 0 else paving, band, lift, color)
        inside = outside

    # Konstytutsii Square warm pinkish-terracotta & grey plaza wash
    konst = KONSTYTUTSII_PLAZA.intersection(foot)
    if not konst.is_empty:
        ground.lay(paving, konst, lift, "9c7c76")

    # Poshtova Square light grey granite plaza around Nativity Church
    posht = POSHTOVA_PLAZA.intersection(foot)
    if not posht.is_empty:
        ground.lay(paving, posht, lift, "9d9a96")

    # Raised granite kerbs along carriageway edge (exclude chunk seams so no transverse curb crosses the road)
    seam_mask = sh.union_all([
        KHRESHCHATYK_EXTENT.boundary.buffer(2.0),
        EXTENT.boundary.buffer(1.5),
    ])
    kerb_edges = carriage.boundary.intersection(foot.buffer(0.3)).difference(seam_mask)
    for line in linestrings(sh.line_merge(kerb_edges)):
        ground.curb(m["landmark_granite"], line, 0.16, KERB + 0.01, ROAD - 0.4, "a8a19a")

    # Downhill outer skirt along the leveled Volodymyrskyi Descent sidewalk so it meets the slope solidly
    vol_outer = foot.intersection(sh.box(90, -1410, 240, -895)).boundary.difference(carriage.buffer(1.0)).difference(seam_mask)
    for line in linestrings(sh.line_merge(vol_outer)):
        ground.curb(m["landmark_granite"], line, 0.24, FLAT + 0.02, -2.5, "6b6a67")

    # Lawns with low granite edging
    for bed in parts(lawns):
        rise = lift(*bed.representative_point().coords[0]) + 0.08
        ground.lay(m["landmark_lawn"], bed, rise, "567a3e")
        for ring in [bed.exterior, *bed.interiors]:
            ground.curb(m["landmark_granite"], sh.LineString(ring.coords), 0.16, rise + 0.07, -0.3, "9a938b")
        ground.lay(solid, bed, rise, "ffffff")

    ground.lay(solid, carriage, ROAD, "ffffff")
    for a, b in ((0, 2.2), (2.2, 12.2), (12.2, 60)):
        ground.lay(solid, foot.intersection(carriage.buffer(b)).difference(carriage.buffer(a) if a else carriage), lift, "ffffff")
    return m, solid, lift


def paint(ground: Ground, model: Model, lines, axes, carriage):
    white = "e9e4d6"
    crossings = []
    for x, z in ZEBRAS:
        pt = sh.Point(x, z)
        line = min(axes, key=lambda o: o.distance(pt))
        if line.distance(pt) < 28:
            crossings.append((line, line.project(pt)))
    inner = carriage.buffer(-0.4)

    def station(line, s):
        a, b = [np.array(line.interpolate(min(max(s + e, 0), line.length)).coords[0]) for e in (-0.5, 0.5)]
        d = (b - a) / max(1e-6, np.linalg.norm(b - a))
        return (a + b) / 2, d, np.array([-d[1], d[0]])

    gaps = []
    for line, s in crossings:
        p, d, n = station(line, s)
        gaps.append(sh.LineString([p - n * 8.5, p + n * 8.5]).buffer(3.0, cap_style="flat"))
    gaps = sh.union_all(gaps) if gaps else sh.Polygon()

    def mark(points, width=None):
        shape = sh.LineString(points).buffer(width / 2, cap_style="flat") if width else sh.Polygon(points)
        if inner.covers(shape) and (gaps.is_empty or not shape.intersects(gaps)):
            ground.lay(model, shape, ROAD + 0.04, white)

    for line, lanes in lines:
        for s in np.arange(4, line.length - 3, 8):
            p, d, n = station(line, s)
            for k in range(1, lanes):
                q = p + n * (k - lanes / 2) * LANE
                mark([q - d * 1.6, q + d * 1.6], 0.14)
        for s in np.arange(4, line.length - 4, 6):
            p, d, n = station(line, s)
            for w in (-0.17, 0.17):
                mark([p - d * 2.8 + n * w, p + d * 2.8 + n * w], 0.12)

    for line, s in crossings:
        p, d, n = station(line, s)
        for k in np.arange(-6.0, 6.2, 1.0):
            shape = sh.LineString([p + n * k - d * 1.8, p + n * k + d * 1.8]).buffer(0.24, cap_style="flat")
            if inner.covers(shape):
                ground.lay(model, shape, ROAD + 0.042, white)


def rewrite(path: Path, change, bits=16):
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
    paved_wide = paved.buffer(1.2)
    sh.prepare(paved)
    sh.prepare(paved_wide)
    for tile in TILES:
        vis = WORLD / f"kyiv_{tile}_visual.glb"
        if vis.exists():
            if tile == "center":
                keep = ("wall", "roof", "Kyiv_Terrain", "Kyiv_water")
                rewrite(vis, lambda name, p, f, _: None if name in keep else cut(p, f, paved))
            else:
                rewrite(vis, lambda name, p, f, _: cut(p, f, paved) if name == "road" else None)
        st = WORLD / f"kyiv_streets_{tile}_visual.glb"
        if st.exists():
            def details(name, p, f, colors):
                if name not in ("street_paint", "street_paving"):
                    return None
                m = p[f].mean(1)
                stay = ~sh.contains_xy(paved_wide, m[:, 0], m[:, 2])
                if stay.all():
                    return None
                used, ids = np.unique(f[stay], return_inverse=True)
                return p[used], ids.reshape(-1, 3), colors[used] if colors is not None else None
            rewrite(st, details)


def binary(name: str, entry: str, tile: str):
    raw = (ENV / f"{name}_{tile}.bin").read_bytes()
    grid, ox, oz = struct.unpack_from("<Hii", raw, 6)
    start = 32 + 8 * grid * grid
    rows = list(struct.iter_unpack(entry, raw[start:]))
    return [rows[a : a + n] for a, n in struct.iter_unpack("<II", raw[32:start])], grid, ox, oz


def totals(file: str, tile: str, changes, counts):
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


def update_props_tile(tile: str, ground: Ground, carriage, foot, lawns, lift, posts, outer):
    around = sh.union_all([carriage, foot, lawns])
    sh.prepare(around)
    hill = VOL_HILL.intersection(carriage.buffer(24))  # the pavement used to reach this far
    cells, grid, ox, oz = binary("props", "<fffBBBB", tile)
    counts = defaultdict(int)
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
            elif not sh.contains_xy(around, x, z) and not (
                kind in (P_LAMP_KHRESHCHATYK, P_BENCH, P_TRASH) and sh.contains_xy(hill, x, z)
            ):
                kept.append(r)
            else:
                counts[kind] -= 1
        cells[i] = kept

    def put(x, z, kind, toward, scale=127, tint=128):
        if tile == "grid_0_0" and -966 <= x <= 962 and -1036 <= z <= 1072:
            return False
        if not (ox <= x < ox + grid * 210 and oz <= z < oz + grid * 210):
            return False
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
    lamps = []
    clear_of = lambda p, r: all(math.dist(p, q) > r for q in taken)

    def lamp(q, toward, gap):
        if sh.contains_xy(foot, *q) and math.dist(q, NO_LAMP) > 2 and clear_of(q, gap) and all(math.dist(q, l) > gap for l in lamps):
            if put(*q, P_LAMP_KHRESHCHATYK, toward):
                lamps.append((float(q[0]), float(q[1])))
                taken.append((float(q[0]), float(q[1])))

    for post in posts:
        if not EXTENT.contains(post):
            continue
        q = np.array(post.coords[0])
        if carriage.buffer(1.1).contains(post):
            line = min(outer, key=lambda l: l.distance(post))
            p = np.array(line.interpolate(line.project(post)).coords[0])
            out = (q - p) * (-1 if carriage.contains(post) else 1)
            q = p + out / max(1e-6, np.linalg.norm(out)) * 1.15
        lamp(q, (1, 0), 10)

    for line in outer:
        for s in np.arange(8, line.length, 26):
            p = np.array(line.interpolate(s).coords[0])
            a, b = [np.array(line.interpolate(min(line.length, max(0, s + e))).coords[0]) for e in (-0.4, 0.4)]
            d = (b - a) / max(1e-6, np.linalg.norm(b - a))
            n = np.array([-d[1], d[0]])
            n = n if carriage.distance(sh.Point(p + n)) > 0.5 else -n
            lamp(p + n * 1.15, -n, 24)

    benches = 0
    for bed in parts(lawns):
        if bed.area < 45:
            continue
        ring = bed.exterior
        for s in np.arange(8, ring.length, 18):
            p = np.array(ring.interpolate(s).coords[0])
            a, b = [np.array(ring.interpolate((s + e) % ring.length).coords[0]) for e in (-1, 1)]
            d = (b - a) / max(1e-6, np.linalg.norm(b - a))
            n = np.array([-d[1], d[0]])
            n = -n if sh.contains_xy(bed, *(p + n)) else n
            q = p + n * 0.75
            if sh.contains_xy(foot, *q) and clear_of(q, 6) and carriage.distance(sh.Point(q)) > 4:
                if put(*q, P_BENCH, n):
                    benches += 1
                    taken.append((float(q[0]), float(q[1])))
                    if benches % 3 == 0 and sh.contains_xy(foot, *(q + d * 1.7)):
                        put(*(q + d * 1.7), P_TRASH, n)

    size, total, lamps_count = write_kprp(ENV / f"props_{tile}.bin", ox, oz, cells)
    totals(
        "props_manifest.json", tile,
        [("bytes", "totalBytes", size), ("propCount", "totalProps", total), ("lampCount", "totalLamps", lamps_count)],
        {PROP_NAMES[k]: n for k, n in counts.items()},
    )
    print(f"props {tile}: lamps={len(lamps)} benches={benches}")


def update_veg_tile(tile: str, ground: Ground, carriage, foot, lawns, lift, tree_pits):
    around = sh.union_all([carriage, foot, lawns])
    sh.prepare(around)
    path = ENV / f"veg_{tile}.bin"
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
    # Keep trees on deep park lawns; only clear inside carriageway & paved footways
    paved = sh.union_all([carriage, foot])
    sh.prepare(paved)
    layers = [[[r for r in rows if not sh.contains_xy(paved, r[0], r[2])] for rows in layer] for layer in layers]
    counts = Counter(SPECIES_IDS[r[5]] for rows in layers[0] for r in rows)
    counts.subtract(before)

    trees = layers[0]
    placed = 0
    for x, z, _, _ in tree_pits:
        if tile == "grid_0_0" and -966 <= x <= 962 and -1036 <= z <= 1072:
            continue
        if not (ox <= x < ox + grid * 210 and oz <= z < oz + grid * 210):
            continue
        h = ground.height((x, z))
        if h is None:
            continue
        cx, cz = int((x - ox) // 210), int((z - oz) // 210)
        if not (0 <= cx < grid and 0 <= cz < grid):
            continue
        sd = seed_for(x, z, 31)
        species = 0 if sd % 3 else 1  # chestnuts & lindens
        trees[cz * grid + cx].append((
            x, h + lift(x, z) - 0.05, z, sd & 65535,
            round(0.58 * (0.9 + 0.2 * (sd % 97) / 97) * 65535 / 4),
            species, (sd >> 16) % 5, (sd >> 20) & 255, sd >> 24,
        ))
        counts[SPECIES_IDS[species]] += 1
        placed += 1

    size, nt, ng, nc = write_kveg(path, ox, oz, *layers)
    totals(
        "manifest.json", tile,
        [("bytes", "totalBytes", size), ("treeCount", "totalTrees", nt), ("groundCount", "totalGround", ng), ("clusterCount", "totalClusters", nc)],
        counts,
    )
    print(f"veg {tile}: pit_trees={placed}")


def update_parked(blocked):
    sh.prepare(blocked)
    for tile in TILES:
        cells, _, ox, oz = binary("parked", "<fffHbbBBBB", tile)
        keep = [[r for r in rows if not sh.contains_xy(blocked, r[0], r[2])] for rows in cells]
        gone = Counter(VEHICLE_NAMES[r[6]] for rows in cells for r in rows)
        gone.subtract(Counter(VEHICLE_NAMES[r[6]] for rows in keep for r in rows))
        if gone.total() == 0:
            continue
        entry = next(t for t in json.loads((ENV / "parked_manifest.json").read_text())["tiles"] if t["id"] == tile)
        lots, curbs = entry["lotCount"], max(0, entry["curbCount"] - gone.total())
        size, total = write_kprk(ENV / f"parked_{tile}.bin", ox, oz, keep, lots, curbs)
        totals(
            "parked_manifest.json", tile,
            [("bytes", "totalBytes", size), ("vehicleCount", "totalVehicles", total), ("curbCount", "totalCurbVehicles", curbs)],
            {k: -n for k, n in gone.items()},
        )
        print(f"parked {tile}: removed={gone.total()}")


def widen(axes):
    street = sh.union_all([line.buffer(2.6, cap_style="flat") for line in axes])
    for tile in TILES:
        path = WORLD / f"traffic/road_{tile}.bin"
        raw = bytearray(path.read_bytes())
        count = 0
        for at in range(32, 32 + 28 * struct.unpack_from("<I", raw, 16)[0], 28):
            if raw[at + 16] <= 2 and sh.contains_xy(street, *struct.unpack_from("<ff", raw, at + 20)):
                raw[at + 18] |= FLAG_WIDE
                count += 1
        if count:
            path.write_bytes(raw)
        print(f"lanes flagged {tile}: {count}")


def slices(t):
    """A vertical face cut short enough to follow the ground."""
    edge = t[[1, 2, 0]] - t
    length = np.hypot(edge[:, 0], edge[:, 2])
    k = int(length.argmax())
    if length[k] <= CELL:
        return [t]
    a, b, c = t[[k, (k + 1) % 3, (k + 2) % 3]]
    middle = (a + b) / 2
    return slices(np.array([a, middle, c])) + slices(np.array([middle, b, c]))


def carve():
    """Fit the released hillside to the leveled road: a cutting uphill of the paving, an embankment downhill.
    Reads the baked collider rather than the OSM layout, so it also runs on its own. It leaves a fitted hillside
    alone: to refit, restore public/world first."""
    ribbons = np.concatenate([v[f] for _, v, f in decode(WORLD / "kyiv_hrushevskoho_podil_collider.glb")])
    paved = Surface(ribbons[sh.intersects(sh.polygons(ribbons[:, :, [0, 2]]), CUT)])
    plans = paved.index.geometries
    paving = sh.union_all(plans, grid_size=1e-3)
    zone = paving.buffer(BANK, quad_segs=4).intersection(CUT)
    sh.prepare(zone)
    x0, z0, x1, z1 = zone.bounds
    # Cells break on a grid and on every edge of the paving, so each lies under one flat piece of it.
    rules = [sh.LineString([(x, z0), (x, z1)]) for x in np.arange(x0, x1, CELL)]
    rules += [sh.LineString([(x0, z), (x1, z)]) for z in np.arange(z0, z1, CELL)]
    edges = sh.union_all([*sh.boundary(plans), *rules, zone.boundary], grid_size=1e-3)
    cells = sh.get_parts(sh.polygonize(sh.get_parts(edges)))
    cells = cells[sh.contains(zone, sh.point_on_surface(cells))]
    grid = sh.STRtree(cells)
    old = Surface(load_terrain())

    def drop(q):
        """How far the ground at plan points goes down (up if negative), the paving height beside them and the distance to it."""
        points = sh.points(q)
        (i, t), d = paved.index.query_nearest(points, return_distance=True)
        near = sh.get_coordinates(sh.shortest_line(points[i], plans[t]))[1::2]
        a = paved.origin[t]
        level = np.full(len(q), -np.inf)
        np.maximum.at(level, i, a[:, 1] + ((near - a[:, [0, 2]]) * paved.slope[t]).sum(1))
        away = np.zeros(len(q))
        away[i] = d
        raw = old.heights(q)
        down = np.nan_to_num(raw - np.clip(raw, level - CLEAR - away * BANK_SLOPE, level - CLEAR + away * BANK_SLOPE))
        # Beside the paving the earthworks fade out towards both ends of the leveled stretch.
        _, south, _, north = CUT.bounds
        down[away > 0] *= np.clip(np.minimum(north - q[:, 1], q[:, 1] - south) / 20, 0, 1)[away > 0]
        down[(away >= BANK) | ~sh.contains_xy(CUT, q[:, 0], q[:, 1])] = 0
        return down, level, away

    inside = np.stack(np.meshgrid(np.arange(x0, x1, 2.0), np.arange(z0, z1, 2.0)), -1).reshape(-1, 2) + 0.37
    inside = inside[sh.contains_xy(paving, inside[:, 0], inside[:, 1])]
    if np.percentile(np.abs(drop(inside)[0]), 95) < 0.1:
        print("hillside already fitted")
        return

    def reshape(name, p, f, colors):
        if name in ("wall", "roof", "buildings", "water", "Kyiv_water"):
            return None
        tri = p[f]
        hulls = sh.convex_hull(sh.multipoints(tri[:, :, [0, 2]]))
        touched = np.flatnonzero(sh.intersects(hulls, zone))
        fresh = []
        for i in touched:
            t = tri[i]
            n = np.cross(t[1] - t[0], t[2] - t[0])
            if abs(n[1]) <= 0.2 * np.linalg.norm(n):  # kerbs and the skirts of the tile edges
                fresh.append(np.array(slices(t)))
                continue
            whole = sh.Polygon(t[:, [0, 2]])
            shapes = [whole.intersection(cells[k]) for k in grid.query(whole, predicate="intersects")]
            flats = []
            for shape in [*shapes, whole.difference(zone)]:
                for part in parts(shape):
                    if part.area > 1e-4:
                        for q in sh.get_parts(sh.constrained_delaunay_triangles(part)):
                            c = np.array(q.exterior.coords)[:3]
                            flats.append(c[::-1] if (turn(c) > 0) == (n[1] > 0) else c)
            if not flats:
                fresh.append(t[None].copy())
                continue
            c = np.array(flats)
            y = t[0, 1] - ((c - t[0, [0, 2]]) @ n[[0, 2]]) / n[1]
            fresh.append(np.stack((c[..., 0], y, c[..., 1]), -1))
        if not fresh:
            return None
        down = drop(np.concatenate(fresh).reshape(-1, 3)[:, [0, 2]])[0].reshape(-1, 3)
        stay = np.ones(len(tri), bool)
        out, owners, at = [], [], 0
        for i, piece in zip(touched, fresh):
            d = down[at : at + len(piece)]
            at += len(piece)
            if np.abs(d).max() > 0.02:
                piece[:, :, 1] -= d
                stay[i] = False
                out.append(piece)
                owners += [i] * len(piece)
        if not out:
            return None
        corners = np.round(np.concatenate([tri[stay], *out]).reshape(-1, 3), 4)
        if colors is not None:
            tints = colors[f[:, 0]]
            corners = np.column_stack((corners, np.repeat(np.concatenate([tints[stay], tints[owners]]), 3, 0)))
        unique, ids = np.unique(corners, axis=0, return_inverse=True)
        ids = ids.reshape(-1, 3)
        ids = ids[(ids[:, 0] != ids[:, 1]) & (ids[:, 1] != ids[:, 2]) & (ids[:, 0] != ids[:, 2])]
        return unique[:, :3], ids, None if colors is None else unique[:, 3:].astype(np.uint8)

    for tile in TILES:
        for stem in ("", "streets_"):
            for kind in ("visual", "collider"):
                path = WORLD / f"kyiv_{stem}{tile}_{kind}.glb"
                if path.exists():
                    rewrite(path, reshape)

    # Trees, ground cover, props and parked cars move with the ground: header size and record sizes per file.
    for prefix, header, sizes in (("props", 8, (16,)), ("veg", 24, (20, 16, 16)), ("parked", 8, (20,))):
        for tile in TILES:
            path = ENV / f"{prefix}_{tile}.bin"
            raw = bytearray(path.read_bytes())
            start = 32 + header * struct.unpack_from("<H", raw, 6)[0] ** 2
            for size, count in zip(sizes, struct.unpack_from("<III", raw, 16)):
                at = np.frombuffer(raw, [("at", "<f4", 3), ("rest", "u1", size - 12)], count, start)["at"]
                start += size * count
                down, level, away = drop(at[:, [0, 2]].astype(float))
                # Lamps and benches on the paving already stand on the leveled height.
                new = at[:, 1] - down
                if prefix == "props":
                    new = np.where(away == 0, np.minimum(at[:, 1], level), new)
                moved = np.abs(down) > 0.02
                at[moved, 1] = new[moved]
            path.write_bytes(raw)

    rows, cols = np.mgrid[x0:x1:1.0, z0:z1:1.0]
    q = np.column_stack((rows.ravel(), cols.ravel())) + 0.37
    left = Surface(load_terrain()).heights(q) - paved.heights(q)
    assert not (left > 0.05).any(), f"terrain still covers {(left > 0.05).sum()} m2 of paving, up to {np.nanmax(left):.2f} m"
    print("hillside fitted")


def bake(kind: str, models: dict[str, Model]):
    layers, colors = {}, {}
    for name, m in models.items():
        if not len(m.faces):
            continue
        layers[name] = np.array(m.vertices, float), np.array(m.faces)
        colors[name] = np.array(m.colors, np.uint8), None
    write(WORLD / f"kyiv_hrushevskoho_podil_{kind}.glb", layers, kind == "visual", colors if kind == "visual" else None)
    return np.concatenate([v for v, _ in layers.values()])


def register(points: np.ndarray):
    path = WORLD / "manifest.json"
    doc = json.loads(path.read_text())
    low, high = np.floor(points.min(0)), np.ceil(points.max(0))
    box = lambda p: dict(zip("xyz", map(int, p)))
    entry = dict(
        id="hrushevskoho_podil",
        name="Hrushevskoho to Sahaidachnoho",
        visualUrl="/world/kyiv_hrushevskoho_podil_visual.glb",
        colliderUrl="/world/kyiv_hrushevskoho_podil_collider.glb",
        bounds=dict(min=box(low), max=box(high)),
        surfaceTag="prop",
    )
    doc["chunks"] = [c for c in doc["chunks"] if c["id"] != entry["id"]]
    doc["chunks"].insert(1, entry)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--osm", type=Path, default=DEFAULT_OSM)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--carve", action="store_true")
    args = parser.parse_args()
    if args.carve:
        carve()
        return

    (
        lines, axes, carriage, foot, lawns, posts,
        retaining_lines, fence_lines, stair_specs, metro_entries, tree_pits, bollards, vol_axis, level_axis,
    ) = layout(args.osm)
    print(f"areas m^2: carriage={round(carriage.area)} foot={round(foot.area)} lawns={round(lawns.area)}")
    print(f"features: ways={len(lines)} retaining={len(retaining_lines)} fences={len(fence_lines)} stairs={len(stair_specs)} metro={len(metro_entries)} tree_pits={len(tree_pits)} bollards={len(bollards)}")

    terrain = load_terrain()
    ground = Ground(terrain, level_axis=level_axis)
    models, solid, lift = surfaces(ground, lines, carriage, foot, lawns, vol_axis=vol_axis)
    paint(ground, models["landmark_paint_line"], lines, axes, carriage)
    print("mesh triangles:", {name: len(m.faces) for name, m in models.items()}, "collider:", len(solid.faces))

    listed = lambda rows: np.round(rows, 2).tolist() if rows else []
    plan_data = dict(
        retaining_walls=[listed(l.coords) for l in retaining_lines],
        park_fences=[listed(l.coords) for l in fence_lines],
        stairs=[[listed(coords), half, wid] for coords, half, wid in stair_specs],
        metro_entries=[[x, z, name] for x, z, name in metro_entries],
        bollards=bollards,
        tree_pits=listed(tree_pits),
        guardrails=[[list(a), list(b), style] for a, b, style in GUARDRAIL_SPECS],
    )
    PLAN.write_text(json.dumps(plan_data, indent=2, ensure_ascii=False) + "\n")
    print(f"plan written: {PLAN}")

    if args.dry_run:
        print("DRY RUN: no files written to public/world/")
        return

    points = bake("visual", models)
    bake("collider", {"hrushevskoho_podil_terrain": solid})
    register(points)
    covered = sh.union_all([carriage, foot, lawns], grid_size=1e-3).buffer(0.05)
    clear_overlays(covered)
    outer = [sh.LineString(p.exterior.coords) for p in parts(carriage)]
    for tile in TILES:
        update_props_tile(tile, ground, carriage, foot, lawns, lift, posts, outer)
        update_veg_tile(tile, ground, carriage, foot, lawns, lift, tree_pits)
    update_parked(covered)
    widen(axes)
    carve()
    print("BAKE COMPLETE: public/world/kyiv_hrushevskoho_podil_{visual,collider}.glb")


if __name__ == "__main__":
    main()
