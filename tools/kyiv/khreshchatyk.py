"""Rebuild the ground of Khreshchatyk, European Square to Bessarabska, of Velyka Vasylkivska down to the
Ploshcha Ukrainskykh Heroiv metro station (Lva Tolstoho Square) and of Baseina down to Gulliver. Run from the project root:

python tools/kyiv/khreshchatyk.py KYIV.osm [plan.json]

Clears the generic shells, road ribbons, kerbs, paint, lamps and trees along the street from the released
center files, then writes one carriageway with lane paint, granite kerbs, paved footways and lawns, and
replants lamps, benches and chestnuts beside them. The released files can be baked again.
Outlines, lanes and lawns are © OpenStreetMap contributors (ODbL). Paving patterns and planting are
interpretations of street photographs. The optional plan.json receives all outlines for inspection.
"""

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import struct
import sys

import DracoPy
import numpy as np
import osmium as osm
import shapely as sh
from shapely import ops as shapely_ops
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent / "landmarks"))
from environment.generate_parking import VEHICLE_NAMES, write_kprk
from environment.generate_street_props import (
    P_BENCH, P_BUS_GLASS, P_BUS_METAL, P_LAMP_KHRESHCHATYK, P_TRAFFIC_LIGHT, P_TRASH, P_ZEBRA, PROP_NAMES, write_kprp)
from environment.generate_vegetation import SPECIES_IDS, seed_for, write_kveg
from exclude import SHAPES, keep_mask, replaced
from extract import factory, projected
from glb import DRACO, write
from street_models import Model
from streets import Surface
from verify import decode

WORLD = Path("public/world")
ENV = WORLD / "environment"
PLAN = Path(__file__).parent / "landmarks/khreshchatyk_plan.json"  # read by khreshchatyk_street.py
TILES = ("grid_0_0", "center")  # their areas overlap; everything new goes into the last one
STREETS = ("вулиця Хрещатик", "Велика Васильківська вулиця", "Басейна вулиця")
SQUARES = ("Європейська площа", "Бессарабська площа", "майдан Незалежності", "Бессарабський проїзд", "площа Українських Героїв",
           "вулиця Гетьмана Павла Скоропадського", "вулиця Шота Руставелі", "Еспланадна вулиця")
# Khreshchatyk with European Square, Velyka Vasylkivska with the square at the metro, Baseina with its medians.
EXTENT = sh.union_all([sh.box(-420, -905, 240, 318), sh.box(-700, 300, -300, 690), sh.box(-300, 300, 40, 745)])
FLAG_WIDE = 1 << 4  # KRGD lane flag, FLAG_WIDE_ROADWAY in RoadGraph.ts
LANE = 3.15  # matches the marking spacing in streets.py
ROAD, KERB, FLAT = 0.30, 0.46, 0.17  # surface heights over the terrain: carriageway, kerb top, far footway
MEDIANS = sh.box(-180, 480, 28, 745)  # Baseina keeps its green strips between the carriageways, however narrow
UNPAINTED = sh.Point(-178, 470).buffer(23)  # lanes of four directions cross here without markings
ROUNDS = ("1354917764", "661142091")  # flag circle on European Square, skylight on Bessarabska
# Souvenir kiosks stand along the odd side in street photographs; these spots are approximate.
KIOSKS = [(98, -782), (-172, -330), (-222, -180), (-240, -70), (-262, 60), (-288, 180), (-392, 508), (-590, 684), (-627, 600), (-164, 395)]
LAMP_ISLAND = (-621.5, 632.0)  # light_column in khreshchatyk_tolstoho.py
ZEBRAS = [(-212.83, -300.13), (-201.3, -297.67), (-277.71, 9.73), (-263.88, 12.58), (-279.69, 241.11), (-275.36, 236.95),
          (-225.66, 248.99), (-355.54, 306.37), (-347.58, 321.53), (-336.99, 323.85), (-192.4, 311.33), (-169.68, 538.87), (-109.79, 597.59),
          (-113.23, 615.11), (-84.3, 579.36), (-78.39, 573.1)]
# Mapped signal nodes stand on the lanes. Each pole moves to the kerb; RoadGraph.ts MOVED_POLES holds the same pairs.
SIGNALS = {
    (171.84, -841.80): (166.19, -846.73),
    (193.40, -822.05): (196.91, -828.95),
    (148.33, -796.08): (152.63, -792.00),
    (-206.14, -329.09): (-213.38, -331.07),
    (-203.48, -287.36): (-196.14, -285.83),
    (-274.80, 50.43): (-268.02, 47.23),
    (-280.44, 22.57): (-289.99, 30.90),
    (-296.22, 234.59): (-298.12, 238.78),
    (-306.60, 257.64): (-307.31, 250.15),
    (-326.04, 283.94): (-318.83, 286.00),
    (-332.49, 263.40): (-339.77, 261.59),
    (-275.95, 241.83): (-274.62, 235.80),
    (-338.29, 329.44): (-332.62, 330.67),
    (-374.24, 448.24): (-381.34, 446.15),
    (-339.23, 457.81): (-338.99, 453.56),
    (-364.88, 464.91): (-370.62, 468.04),
    (-379.30, 492.40): (-375.93, 497.12),
    (-579.87, 621.48): (-580.47, 615.04),
    (-587.57, 636.55): (-583.71, 642.86),
    (-596.24, 624.66): (-601.86, 627.93),
    (-642.68, 671.15): (-647.24, 668.08),
    (-190.11, 329.69): (-196.00, 330.44),
    (-199.41, 471.32): (-201.22, 478.91),
    (-159.26, 488.89): (-156.85, 487.68),
    (-163.74, 490.96): (-155.30, 490.60),
    (-165.65, 519.38): (-172.57, 521.99),
    (-176.08, 543.65): (-181.20, 539.94),
    (-71.48, 579.35): (-69.40, 577.10),
    (-77.89, 585.01): (-81.70, 588.10),
    (-89.69, 598.89): (-87.00, 602.80),
    (-113.76, 592.47): (-120.87, 597.99),
}


# ---------------------------------------------------------------- Plan


def read(path):
    roads, lawns, buildings, lamps, steps, tunnels = [], [], [], [], [], []
    for o in osm.FileProcessor(path).with_locations().with_areas():
        t = o.tags
        if o.is_area() and ("building" in t or t.get("landuse") in ("grass", "flowerbed")):
            shape = projected(factory.create_multipolygon(o))
            (buildings if "building" in t else lawns).append((shape, o.orig_id()))
        elif o.is_node() and t.get("highway") == "street_lamp":
            lamps.append(projected(factory.create_point(o)))
        elif o.is_way() and t.get("highway") == "steps" and len(o.nodes) > 1:
            steps.append(projected(factory.create_linestring(o)))
        elif o.is_way() and t.get("highway") == "footway" and t.get("tunnel") == "yes" and len(o.nodes) > 1:
            tunnels.append(projected(factory.create_linestring(o)))
        elif o.is_way() and "highway" in t and "tunnel" not in t and len(o.nodes) > 1:
            if t["highway"] in ("primary", "secondary", "tertiary", "residential", "service"):
                line = projected(factory.create_linestring(o))
                lanes = int(t["lanes"]) if t.get("lanes", "").isdigit() else 0
                roads.append((line, t.get("name", ""), t["highway"], lanes))
    return roads, lawns, buildings, lamps, steps, sh.union_all(tunnels)


def turn(q):
    """Positive when a plan triangle winds downwards in the Y-up world."""
    (ax, ay), (bx, by) = q[1] - q[0], q[2] - q[0]
    return ax * by - ay * bx


def beside(line, carriage, built):
    """Stair moved towards the kerb and narrowed until people can pass between it and the house: (line, half width)."""
    half, wall, gap, passage = 1.95, 0.35, 0.6, 2.2
    a, b = (np.array(c) for c in line.coords)
    n = np.array([a[1] - b[1], b[0] - a[0]]) / line.length

    def reach(side, shape):
        rays = [sh.LineString([p, p + side * 14]).intersection(shape) for p in (a, (a + b) / 2, b)]
        return min(math.dist(p, sh.get_coordinates(sh.shortest_line(sh.Point(p), r))[1]) if not r.is_empty else 99
                   for p, r in zip((a, (a + b) / 2, b), rays))

    n = min(n, -n, key=lambda way: (reach(way, carriage), -reach(way, built)))
    kerb, house = reach(n, carriage), reach(-n, built)
    if house > half + wall + passage:
        return line, half
    if kerb > 14:
        return line, max(1.0, house - wall - passage)
    half = min(half, (kerb + house - gap - 2 * wall - passage) / 2)
    move = n * (kerb - gap - wall - half)
    return sh.LineString([a + move, b + move]), half


def parts(shape):
    return [p for p in sh.get_parts(shape) if p.geom_type == "Polygon"]


def layout(path):
    roads, grass, buildings, posts, steps, tunnels = read(path)
    clipped = lambda r: [p for p in sh.get_parts(r.intersection(EXTENT)) if p.geom_type == "LineString" and p.length > 0]
    lines = [(p, n) for r, name, _, n in roads if name in STREETS for p in clipped(r)]
    street = sh.union_all([r for r, _ in lines])
    medians = sh.union_all([g for g, _ in grass if g.intersects(MEDIANS)]).intersection(MEDIANS)
    zone = sh.union_all([sh.line_merge(street).buffer(47, cap_style="flat"), sh.box(95, -900, 235, -740), sh.box(-345, 225, -190, 315),
                         sh.box(-690, 580, -560, 690), sh.box(-215, 230, -125, 305), sh.box(-330, 440, -140, 520),
                         sh.box(-345, 300, -190, 365), medians.buffer(1.6)])
    zone = zone.intersection(EXTENT)
    carriage = sh.union_all([r.buffer(n * LANE / 2 + 0.35) for r, n in lines])
    for r, name, kind, n in roads:
        if name in SQUARES and kind in ("primary", "secondary"):
            carriage = carriage.union(r.buffer(max(2, n) * LANE / 2 + 0.6))
    # The two directions meet in the middle, there is no median. Islands of the squares stay open.
    carriage = carriage.buffer(2.6).buffer(-2.6)
    carriage = sh.union_all([sh.Polygon(p.exterior, [h for h in p.interiors if sh.Polygon(h).area > 60]) for p in parts(carriage)])
    carriage = carriage.difference(medians.difference(street.buffer(1.7)))
    built = sh.union_all([b for b, _ in buildings if b.intersects(zone)])
    # Driveways cross on the footway itself, only named side streets interrupt it.
    side = sh.union_all([r.buffer(max(n, 2) * 1.65) for r, name, kind, n in roads
                         if kind != "service" and name not in STREETS + SQUARES and r.intersects(zone)])
    maidan = sh.union_all([sh.Polygon(rings[0]) for rings in SHAPES["paving"].values()]).buffer(0.4)
    carriage = carriage.intersection(zone).difference(built.buffer(0.3))
    free = zone.difference(sh.union_all([carriage, built, maidan]))
    lawns = sh.union_all([g for g, _ in grass if g.intersects(zone)]).intersection(free.difference(side)).buffer(-0.15)
    foot = free.difference(side.difference(carriage.buffer(0.1))).difference(lawns)
    foot = foot.buffer(-0.7).buffer(0.7).intersection(foot)
    foot = sh.union_all([p for p in parts(foot) if p.area > 25 and p.distance(carriage) < 22])
    lawns = lawns.union(free.difference(sh.union_all([side, foot])).intersection(medians.buffer(4)).buffer(-0.1))
    lawns = sh.union_all([p for p in parts(lawns) if p.area > 6 and (p.distance(foot) < 2 or p.intersects(medians))])
    axes = [p for line, name, kind, _ in roads if name in STREETS + SQUARES and kind != "service" for p in clipped(line)]
    # Underpass stairs, bottom end first.
    stairs = []
    for line in steps:
        ends = [sh.Point(line.coords[0]), sh.Point(line.coords[-1])]
        ends.sort(key=tunnels.distance)
        if 4 < line.length < 22 and tunnels.distance(ends[0]) < 0.3 and maidan.distance(line) > 1 and all(foot.union(lawns).buffer(1).covers(e) for e in ends):
            stairs.append(beside(sh.LineString(ends), carriage, built))
    stairs = [s for s in stairs if s[1] > 0.9]
    # Stone hemispheres keep cars off the footway corners at the side streets.
    corners = foot.buffer(-0.55).boundary.intersection(side.buffer(1.2)).intersection(carriage.buffer(9)).difference(carriage.buffer(0.8))
    bollards = [run.interpolate(s) for run in sh.get_parts(sh.line_merge(corners)) for s in np.arange(0.3, run.length, 1.7)]
    return lines, axes, carriage, foot, lawns, stairs, bollards, [p for p in posts if p.distance(street) < 48]


# ---------------------------------------------------------------- Ground surfaces


class Ground:
    """Terrain triangles as a cutting grid, so paving follows the visible slope exactly."""

    def __init__(self, triangles):
        self.surface = Surface(triangles)
        self.tree = self.surface.index

    def height(self, p):
        return self.surface.height(p)

    def lay(self, model, shape, lift, color):
        """Cover a plan shape. lift is metres over the terrain, a number or a function of (x, z)."""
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
                    model.vertices += [(x, a[1] + float(np.dot((x - a[0], z - a[2]), slope)) + lift_at(x, z), z) for x, z in q]
                    model.colors += [tuple(bytes.fromhex(color))] * 3
                    model.faces.append((base, base + 1, base + 2))

    def curb(self, model, line, width, top, bottom, color):
        """Raised edging centered on a line."""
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
            model.solid([(x, h + bottom, z) for (x, z), h in ring], [(x, h + top, z) for (x, z), h in ring], color)


def surfaces(ground, lines, carriage, foot, lawns):
    m = defaultdict(Model)
    solid = Model()
    paving = m["landmark_paving"]
    sett = carriage.intersection(sh.box(100, -905, 240, -745))  # European Square is cobbled
    ground.lay(m["landmark_asphalt"], carriage.difference(sett), ROAD, "4a484e")
    ground.lay(m["landmark_ballast"], sett, ROAD, "6d6664")
    edge = carriage.boundary

    def lift(x, z):
        d = edge.distance(sh.Point(x, z))
        return KERB + (FLAT - KERB) * min(1.0, max(0.0, (d - 2.4) / 11))

    # Bands run parallel to the kerb: light setts, a dark course, then fields of pinkish pavers.
    stops = [(0, 0.34, "a79c92"), (0.34, 2.1, "aaa49b"), (2.1, 2.4, "6b5a55"), (2.4, 5.2, "938a83"), (5.2, 5.55, "7a6660"),
             (5.55, 9.0, "938a83"), (9.0, 9.35, "7a6660"), (9.35, 13.4, "8d857f"), (13.4, 13.75, "7a6660"),
             (13.75, 20, "938a83"), (20, 20.35, "7a6660"), (20.35, 34, "8d857f"), (34, 60, "938a83")]
    # Cross courses tie the bands into panels, as on the real footway.
    ribs = sh.Polygon()
    for line, _ in lines:
        for s in np.arange(3, line.length, 5.6):
            p, q = [np.array(line.interpolate(s + d).coords[0]) for d in (-0.1, 0.1)]
            d = (q - p) / max(1e-6, np.linalg.norm(q - p))
            n = np.array([-d[1], d[0]])
            rib = sh.LineString([p - n * 46, p + n * 46]).buffer(0.15, cap_style="flat")
            ribs = ribs.union(rib.difference(ribs.buffer(1.2)))
    ribs = ribs.intersection(foot).difference(carriage.buffer(2.4))
    ground.lay(paving, ribs, lift, "7a6660")
    inside = carriage
    for a, b, color in stops:
        outside = carriage.buffer(b, quad_segs=4)
        band = foot.intersection(outside).difference(inside).difference(ribs)
        ground.lay(m["landmark_granite"] if a == 0 else paving, band, lift, color)
        inside = outside
    # Kerb face, lawn beds and their low granite edging.
    for line in sh.get_parts(sh.line_merge(carriage.boundary.intersection(foot.buffer(0.3)))):
        if line.length > 1:
            ground.curb(m["landmark_granite"], line, 0.16, KERB + 0.01, ROAD - 0.4, "b3a89d")
    for bed in parts(lawns):
        rise = lift(*bed.representative_point().coords[0]) + 0.1
        ground.lay(m["landmark_lawn"], bed, rise, "58793f")
        for ring in [bed.exterior, *bed.interiors]:
            ground.curb(m["landmark_granite"], sh.LineString(ring.coords), 0.2, rise + 0.09, -0.3, "a2988e")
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

    def mark(points, width=None):
        shape = sh.LineString(points).buffer(width / 2, cap_style="flat") if width else sh.Polygon(points)
        if inner.covers(shape) and not shape.intersects(gaps):
            ground.lay(model, shape, ROAD + 0.04, white)

    def station(line, s):
        a, b = [np.array(line.interpolate(min(max(s + e, 0), line.length)).coords[0]) for e in (-0.5, 0.5)]
        d = (b - a) / max(1e-6, np.linalg.norm(b - a))
        return (a + b) / 2, d, np.array([-d[1], d[0]])

    gaps = [UNPAINTED]
    for line, s in crossings:
        p, d, n = station(line, s)
        gaps.append(sh.LineString([p - n * 7.5, p + n * 7.5]).buffer(3.4, cap_style="flat"))
    gaps = sh.union_all(gaps)
    others = [line for line, _ in lines]
    for line, lanes in lines:
        for s in np.arange(4, line.length - 3, 8):
            p, d, n = station(line, s)
            for k in range(1, lanes):
                q = p + n * (k - lanes / 2) * LANE
                mark([q - d * 1.6, q + d * 1.6], 0.14)
        middle = None
        for s in np.linspace(0, line.length, max(2, round(line.length / 4) + 1)):
            p, d, n = station(line, s)
            before, middle = middle, None
            for o in others:
                along = o.project(sh.Point(p))
                if o is line or not 0 < along < o.length or not 9 <= o.distance(sh.Point(p)) < 17:
                    continue
                q, e, _ = station(o, along)
                # Each pair of opposite carriageways gets its double line once, from the southbound side.
                if d @ e < -0.8 and d[1] >= 0:
                    middle = (p + q) / 2, n
                    break
            if before and middle and math.dist(before[0], middle[0]) < 6:
                for w in (-0.17, 0.17):
                    mark([before[0] + before[1] * w, middle[0] + middle[1] * w], 0.13)
        for s in np.arange(60, line.length - 14, 95):
            p, d, n = station(line, s)
            for k in range(lanes):
                q = p + n * (k + 0.5 - lanes / 2) * LANE
                mark([q - d * 2.2, q + d * 0.8], 0.16)
                mark([q + d * 2.3, q + d * 0.7 + n * 0.42, q + d * 0.7 - n * 0.42])
    for line, s in crossings:
        p, d, n = station(line, s)
        for k in np.arange(-6, 6.2, 1.0):
            shape = sh.LineString([p + n * k - d * 1.9, p + n * k + d * 1.9]).buffer(0.25, cap_style="flat")
            if inner.covers(shape):
                ground.lay(model, shape, ROAD + 0.042, white)


# ---------------------------------------------------------------- Released files


def rewrite(path, change, bits=16):
    """Edit Draco primitives of a GLB: change(node name, points, faces, colors) returns the same or None to keep."""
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
        blob = DracoPy.encode(np.ascontiguousarray(points, np.float32), np.ascontiguousarray(faces, np.uint32),
                              quantization_bits=bits, normal_quantization_bits=8, compression_level=7, **extra)
        back = DracoPy.decode(blob)
        kinds = {a["attribute_type"]: a["unique_id"] for a in back.attributes}
        ext["attributes"] = {k: kinds[{"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}[k]] for k in names}
        for key, index in prim["attributes"].items():
            doc["accessors"][index]["count"] = len(back.points)
            if key == "POSITION":
                doc["accessors"][index].update(min=back.points.min(0).tolist(), max=back.points.max(0).tolist())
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
    path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(head) + len(binary), len(head), b"JSON") + head
                     + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def cut(points, faces, area):
    """Remove a plan area from a ground overlay, splitting the triangles on its edge."""
    tri = points[faces]
    plans = sh.polygons(tri[:, :, [0, 2]])
    touched = sh.intersects(plans, area.buffer(-0.04))  # an earlier bake left its edges exactly on the outline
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


def clear(paved, footprints):
    """Drop what the modeled street replaces from the center visual, collider and street detail files."""
    sh.prepare(paved)
    visual = {n: v[f] for n, v, f in decode(WORLD / "kyiv_center_visual.glb") if n in ("wall", "roof")}
    everything = np.concatenate([visual["wall"], visual["roof"]])
    keep = keep_mask(everything, footprints, True)
    split = dict(wall=keep[: len(visual["wall"])], roof=keep[len(visual["wall"]) :])
    print("shell triangles removed", int((~keep).sum()))
    if not keep.all():
        from exclude import visual as strip

        strip(WORLD / "kyiv_center_visual.glb", WORLD / "kyiv_center_visual.glb", footprints, False)
    overlay = lambda name, p, f, _: None if name in ("wall", "roof", "Kyiv_Terrain", "Kyiv_water") else cut(p, f, paved)
    rewrite(WORLD / "kyiv_center_visual.glb", overlay)
    gone = cKDTree(everything[~keep].reshape(-1, 3)) if not keep.all() else None
    meshes = {n: (v, f) for n, v, f in decode(WORLD / "kyiv_center_collider.glb")}
    v, f = meshes["ground_surfaces"]
    meshes["ground_surfaces"] = (cut(v, f, paved) or (v, f))[:2]
    v, f = meshes["buildings"]
    t = v[f]
    stay = keep_mask(t, footprints)
    middle = t.mean(1)
    if gone is not None:
        # The two files split the same wall along different diagonals, so compare corners.
        stay &= (gone.query(t.reshape(-1, 3))[0].reshape(-1, 3) > 0.1).any(1)
    for shape in footprints:
        whole = sh.contains_xy(shape, t[:, :, 0], t[:, :, 2]).all(1)
        stay &= ~(whole & sh.contains_xy(shape.buffer(-1.4), middle[:, 0], middle[:, 2]))
    print("collider triangles removed", int((~stay).sum()))
    used, ids = np.unique(f[stay], return_inverse=True)
    meshes["buildings"] = v[used], ids.reshape(-1, 3)
    write(WORLD / "kyiv_center_collider.glb", meshes, False)

    def details(name, p, f, colors):
        if name not in ("street_paint", "street_paving"):
            return None
        m = p[f].mean(1)
        stay = ~sh.contains_xy(paved, m[:, 0], m[:, 2])
        used, ids = np.unique(f[stay], return_inverse=True)
        return None if stay.all() else (p[used], ids.reshape(-1, 3), colors[used])

    rewrite(WORLD / "kyiv_streets_center_visual.glb", details)


def binary(name, entry, tile):
    """Cells of a KPRP or KPRK file as lists of records."""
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


def strip_props(cells, around, ground, foot, lift, shelters):
    counts = defaultdict(int)
    for i, rows in enumerate(cells):
        kept = []
        for r in rows:
            x, y, z, kind = r[:4]
            if kind == P_TRAFFIC_LIGHT:
                x, z = SIGNALS.get((round(x, 2), round(z, 2)), (x, z))
                if sh.contains_xy(foot, x, z):
                    y = ground.height((x, z)) + lift(x, z)
                kept.append((x, y, z, *r[3:]))
            elif not sh.contains_xy(around, x, z):
                kept.append(r)
            else:
                if kind in (P_BUS_GLASS, P_BUS_METAL):
                    shelters.append((x, z, kind))
                counts[kind] -= 1
        cells[i] = kept
    return counts


def save_props(tile, cells, ox, oz, counts):
    size, total, lamps = write_kprp(ENV / f"props_{tile}.bin", ox, oz, cells)
    totals("props_manifest.json", tile, [("bytes", "totalBytes", size), ("propCount", "totalProps", total),
                                          ("lampCount", "totalLamps", lamps)], {PROP_NAMES[k]: n for k, n in counts.items()})


def furniture(ground, carriage, foot, lawns, keep_out, lift, posts):
    around = sh.union_all([carriage, foot, lawns])
    sh.prepare(around)
    shelters = []
    for tile in TILES:
        cells, grid, ox, oz = binary("props", "<fffBBBB", tile)
        counts = strip_props(cells, around, ground, foot, lift, shelters)
        if tile != TILES[-1]:
            save_props(tile, cells, ox, oz, counts)

    foot = foot.difference(keep_out)

    def put(x, z, kind, toward, scale=127, tint=128):
        h = ground.height((x, z))
        yaw = math.atan2(toward[0], toward[1]) % math.tau
        cells[int((z - oz) // 210) * grid + int((x - ox) // 210)].append(
            (x, h + lift(x, z), z, kind, round(yaw * 255 / math.tau), scale, tint))
        counts[kind] += 1

    taken = []
    clear_of = lambda p, r: all(math.dist(p, q) > r for q in taken)
    solid_foot = foot.buffer(-0.6)
    sh.prepare(solid_foot)
    outer = [sh.LineString(l.coords) for p in parts(carriage) for l in [p.exterior]]
    for x, z, kind in shelters:
        line = min(outer, key=lambda l: l.distance(sh.Point(x, z)))
        base = np.array(line.interpolate(line.project(sh.Point(x, z))).coords[0])
        out = np.array([x, z]) - base
        out *= (-1 if sh.contains_xy(carriage, x, z) else 1) / np.linalg.norm(out)
        spot = base + 2.6 * out
        if sh.contains_xy(solid_foot, *spot) and clear_of(spot, 9):
            put(*spot, kind, -out)
            taken.append(tuple(spot))
    lamps, benches = [], []

    def lamp(q, toward, gap):
        if sh.contains_xy(foot, *q) and clear_of(q, gap) and all(math.dist(q, l) > gap for l in lamps):
            put(*q, P_LAMP_KHRESHCHATYK, toward)
            lamps.append(tuple(q))
            taken.append(tuple(q))

    # Mapped lamps first, those drawn on the road step back to its kerb, then the gaps are filled.
    for post in posts:
        q = np.array(post.coords[0])
        if carriage.buffer(1.1).contains(post):
            line = min(outer, key=lambda l: l.distance(post))
            p = np.array(line.interpolate(line.project(post)).coords[0])
            out = (q - p) * (-1 if carriage.contains(post) else 1)
            q = p + out / max(1e-6, np.linalg.norm(out)) * 1.15
        lamp(q, (1, 0), 8)
    for line in outer:
        for s in np.arange(5, line.length, 6):
            p = np.array(line.interpolate(s).coords[0])
            a, b = [np.array(line.interpolate(s + e).coords[0]) for e in (-0.4, 0.4)]
            d = (b - a) / max(1e-6, np.linalg.norm(b - a))
            n = np.array([-d[1], d[0]])
            n = n if carriage.distance(sh.Point(p + n)) > 0.5 else -n
            lamp(p + n * 1.15, -n, 27)
    for bed in parts(lawns):
        if bed.area < 40:
            continue
        ring = bed.exterior
        for s in np.arange(6, ring.length, 13):
            p = np.array(ring.interpolate(s).coords[0])
            a, b = [np.array(ring.interpolate(s + e).coords[0]) for e in (-1, 1)]
            d = (b - a) / max(1e-6, np.linalg.norm(b - a))
            n = np.array([-d[1], d[0]])
            n = -n if sh.contains_xy(bed, *(p + n)) else n
            q = p + n * 0.75
            if sh.contains_xy(foot, *q) and np.linalg.norm(b - a) > 1.9 and clear_of(q, 6) and carriage.distance(sh.Point(q)) > 4:
                put(*q, P_BENCH, n)
                benches.append(tuple(q))
                taken.append(tuple(q))
                if len(benches) % 3 == 0 and sh.contains_xy(foot, *(q + d * 1.7)):
                    put(*(q + d * 1.7), P_TRASH, n)
    save_props(tile, cells, ox, oz, counts)
    print("lamps", len(lamps), "benches", len(benches), "shelters", len(shelters))
    return lamps, benches


def stands(carriage, foot, busy):
    """Light boxes along the kerb and kiosks further in, each as x, z and the plan direction it faces."""
    busy = sh.MultiPoint(busy)
    boxes, kiosks = [], []
    outer = [sh.LineString(p.exterior.coords) for p in parts(carriage)]
    clearing = foot.buffer(-2.6).difference(busy.buffer(3.6))
    for line in outer:
        last = -99
        for s in np.arange(20, line.length, 2):
            p = np.array(line.interpolate(s).coords[0])
            q = np.array(line.interpolate(s + 0.5).coords[0])
            n = np.array([p[1] - q[1], q[0] - p[0]]) / 0.5
            n = n if carriage.distance(sh.Point(p + n)) > 0.5 else -n
            spot = sh.Point(p + n * 1.3)
            if s - last > 85 and foot.contains(spot) and busy.distance(spot) > 2.5:
                boxes.append((*spot.coords[0], q[0] - p[0], q[1] - p[1]))
                last = s
    for x, z in KIOSKS:
        near = shapely_ops.nearest_points(clearing.difference(carriage.buffer(7)), sh.Point(x, z))[0]
        base = shapely_ops.nearest_points(carriage, near)[0]
        kiosks.append((near.x, near.y, base.x - near.x, base.y - near.y))
    return boxes, kiosks


def strip_plants(tile, around):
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
    layers = [[[r for r in rows if not sh.contains_xy(around, r[0], r[2])] for rows in layer] for layer in layers]
    counts = Counter(SPECIES_IDS[r[5]] for rows in layers[0] for r in rows)
    counts.subtract(before)
    return layers, counts, grid, ox, oz


def save_plants(tile, layers, ox, oz, counts):
    size, nt, ng, nc = write_kveg(ENV / f"veg_{tile}.bin", ox, oz, *layers)
    totals("manifest.json", tile, [("bytes", "totalBytes", size), ("treeCount", "totalTrees", nt), ("groundCount", "totalGround", ng),
                                    ("clusterCount", "totalClusters", nc)], counts)


def plant(ground, lines, carriage, foot, lawns, keep_out, lift, lamps):
    around = sh.union_all([carriage, foot, lawns])
    sh.prepare(around)
    for tile in TILES:
        layers, counts, grid, ox, oz = strip_plants(tile, around)
        if tile != TILES[-1]:
            save_plants(tile, layers, ox, oz, counts)
    trees, cover, _ = layers
    foot, lawns = foot.difference(keep_out), lawns.difference(keep_out)
    spots, grates = [], []

    def tree(x, z, species, scale):
        gap = 13 if sh.contains_xy(MEDIANS, x, z) else 5.5  # the medians of Baseina are open lawn with single trees
        if any(math.dist((x, z), q) < gap for q in spots) or any(math.dist((x, z), q) < 3.2 for q in lamps):
            return False
        sd = seed_for(x, z, 23)
        trees[int((z - oz) // 210) * grid + int((x - ox) // 210)].append(
            (x, ground.height((x, z)) + lift(x, z) - 0.05, z, sd & 65535, round(scale * (0.9 + 0.2 * (sd % 97) / 97) * 65535 / 4), species,
             (sd >> 16) % 5, (sd >> 20) & 255, sd >> 24))
        counts[SPECIES_IDS[species]] += 1
        spots.append((x, z))
        return True

    inner = lawns.buffer(-0.8)
    for line, _ in lines:
        for s in np.arange(2, line.length, 8.2):
            p, q = [np.array(line.interpolate(s + e).coords[0]) for e in (-0.5, 0.5)]
            d = (q - p) / max(1e-6, np.linalg.norm(q - p))
            for n in (np.array([-d[1], d[0]]), np.array([d[1], -d[0]])):
                strip = sh.LineString([p + n * 6, p + n * 40]).intersection(inner)
                for run in sh.get_parts(strip):
                    if run.geom_type != "LineString" or run.length < 0.6:
                        continue
                    many = 1 if run.length < 8 else 2 if run.length < 17 else 3
                    for k in range(many):
                        tree(*run.interpolate((k + 0.5) / many, normalized=True).coords[0], 0 if (int(s) // 8) % 6 else 1, 0.86)
    # Young street trees in iron grates along the kerb wherever the footway has no lawn.
    wide = foot.buffer(-1.0)
    for p in parts(carriage):
        ring = p.exterior
        for s in np.arange(11, ring.length, 13.5):
            a = np.array(ring.interpolate(s).coords[0])
            b = np.array(ring.interpolate(s + 0.5).coords[0])
            d = (b - a) / 0.5
            for n in (np.array([-d[1], d[0]]), np.array([d[1], -d[0]])):
                q = a + n * 2.3
                if (sh.contains_xy(wide, *q) and sh.contains_xy(wide, *(a + n * 7)) and lawns.distance(sh.Point(q)) > 4
                        and not carriage.intersects(sh.Point(q)) and q[1] > -735 and not 235 < q[1] < 330 and tree(*q, 0, 0.52)):
                    grates.append(tuple(q))
    beds = lawns.buffer(-0.5)
    for i in range(int(beds.area / 9)):
        rng = np.random.default_rng(i + 700)
        x0, z0, x1, z1 = beds.bounds
        x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
        for _ in range(300):
            if sh.contains_xy(beds, x, z):
                break
            x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
        else:
            continue
        sd = seed_for(x, z, 49)
        cover[int((z - oz) // 210) * grid + int((x - ox) // 210)].append(
            (x, ground.height((x, z)) + lift(x, z) + 0.06, z, (0, 1, 2, 9, 10, 11, 12)[sd % 7], sd & 255, 70 + sd % 60, (sd >> 16) & 255))
    save_plants(tile, layers, ox, oz, counts)
    print("trees", len(spots), "of them in grates", len(grates))
    return spots, grates


def parked(blocked):
    for tile in TILES:
        cells, _, ox, oz = binary("parked", "<fffHbbBBBB", tile)
        keep = [[r for r in rows if not sh.contains_xy(blocked, r[0], r[2])] for rows in cells]
        gone = Counter(VEHICLE_NAMES[r[6]] for rows in cells for r in rows)
        gone.subtract(Counter(VEHICLE_NAMES[r[6]] for rows in keep for r in rows))
        print("parked cars removed", tile, gone.total())
        entry = next(t for t in json.loads((ENV / "parked_manifest.json").read_text())["tiles"] if t["id"] == tile)
        # shortcut: records do not say lot or kerb, so all count as kerb parking; matters only for these statistics.
        lots, curbs = entry["lotCount"], entry["curbCount"] - gone.total()
        size, total = write_kprk(ENV / f"parked_{tile}.bin", ox, oz, keep, lots, curbs)
        totals("parked_manifest.json", tile, [("bytes", "totalBytes", size), ("vehicleCount", "totalVehicles", total),
                                               ("curbCount", "totalCurbVehicles", curbs)], {k: -n for k, n in gone.items()})


def widen(axes):
    """Flag the traffic lanes of the street, so that pedestrians keep to the new footway behind its kerb."""
    street = sh.union_all([line.buffer(2.6, cap_style="flat") for line in axes])
    for tile in TILES:
        path = WORLD / f"traffic/road_{tile}.bin"
        raw = bytearray(path.read_bytes())
        count = 0
        for at in range(32, 32 + 28 * struct.unpack_from("<I", raw, 16)[0], 28):
            if raw[at + 16] <= 2 and sh.contains_xy(street, *struct.unpack_from("<ff", raw, at + 20)):
                raw[at + 18] |= FLAG_WIDE
                count += 1
        path.write_bytes(raw)
        print("lanes flagged", tile, count)


def bake(kind, models):
    layers, colors = {}, {}
    for name, m in models.items():
        layers[name] = np.array(m.vertices, float), np.array(m.faces)
        colors[name] = np.array(m.colors, np.uint8), None
    write(WORLD / f"kyiv_khreshchatyk_{kind}.glb", layers, kind == "visual", colors if kind == "visual" else None)
    return np.concatenate([v for v, _ in layers.values()])


def register(points):
    path = WORLD / "manifest.json"
    doc = json.loads(path.read_text())
    low, high = np.floor(points.min(0)), np.ceil(points.max(0))
    box = lambda p: dict(zip("xyz", map(int, p)))
    entry = dict(id="khreshchatyk", name="Khreshchatyk", visualUrl="/world/kyiv_khreshchatyk_visual.glb",
                 colliderUrl="/world/kyiv_khreshchatyk_collider.glb", bounds=dict(min=box(low), max=box(high)), surfaceTag="prop")
    doc["chunks"] = [c for c in doc["chunks"] if c["id"] != entry["id"]]
    doc["chunks"].insert(1, entry)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    lines, axes, carriage, foot, lawns, stairs, bollards, posts = layout(sys.argv[1])
    print("areas", *(round(g.area) for g in (carriage, foot, lawns)))
    terrain = next(v[f] for n, v, f in decode(WORLD / "kyiv_center_visual.glb") if n == "Kyiv_Terrain")
    ground = Ground(terrain)
    models, solid, lift = surfaces(ground, lines, carriage, foot, lawns)
    paint(ground, models["landmark_paint_line"], lines, axes, carriage)
    points = bake("visual", models)
    bake("collider", {"khreshchatyk_terrain": solid})
    register(points)
    covered = sh.union_all([carriage, foot, lawns], grid_size=1e-3).buffer(0.05)  # unsnapped, the buffer crosses itself
    clear(covered, replaced(["khreshchatyk"]))
    keep_out = sh.union_all([sh.Polygon(rings[0]).buffer(1.5) for way, rings in SHAPES["khreshchatyk"].items() if way in ROUNDS] + [line.buffer(half + 1.4, cap_style="square") for line, half in stairs] + [sh.Point(LAMP_ISLAND).buffer(5.4)])
    lamps, benches = furniture(ground, carriage, foot, lawns, keep_out, lift, posts)
    trees, grates = plant(ground, lines, carriage, foot, lawns, keep_out, lift, lamps)
    parked(covered)
    widen(axes)
    print({name: len(m.faces) for name, m in models.items()}, "collider", len(solid.faces))
    listed = lambda rows: np.round(rows, 2).tolist()
    boxes, kiosks = stands(carriage, foot.difference(keep_out), [*lamps, *benches, *trees])
    PLAN.write_text(json.dumps(dict(boxes=listed(boxes), kiosks=listed(kiosks), bollards=listed([b.coords[0] for b in bollards]), grates=listed(grates), lamps=listed(lamps), stairs=[[*listed(l.coords), round(half, 2)] for l, half in stairs])) + "\n")
    if len(sys.argv) > 2:
        dump = lambda g: [[np.round(r.coords, 2).tolist() for r in [p.exterior, *p.interiors]] for p in parts(g)]
        Path(sys.argv[2]).write_text(json.dumps(dict(
            carriage=dump(carriage), foot=dump(foot), lawns=dump(lawns), lamps=np.round(lamps, 2).tolist(),
            benches=np.round(benches, 2).tolist(), trees=np.round(trees, 2).tolist(), grates=np.round(grates, 2).tolist())))
