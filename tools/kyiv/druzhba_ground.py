"""Shape the hillside between Khreshchatyk 23 and 29 in the released tiles. Run once, from the project root:

python tools/kyiv/druzhba_ground.py

The elevation grid has a point every 20 to 30 m, so the drive, the stairs, the forecourt and the square below were one
smooth slope that buried the walls. The same goes for the lane behind number 27. This gives each its own level, from landmarks/druzhba.py. Everything drawn on the
ground moves along with it, and the two houses on the lane that landmarks/khreshchatyk_yards.py models are dropped. Run khreshchatyk.py before it if the center tile was rebuilt, and grade_roads.py after it.
"""

import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent / "landmarks"), str(Path(__file__).parent / "environment")]
import druzhba as d
from environment.generate_parking import quant_yaw
from environment.generate_street_props import P_LAMP_HIST, P_LAMP_KHRESHCHATYK, P_LAMP_RES, P_SIGN_CROSS, P_ZEBRA
from environment.generate_vegetation import SPECIES_IDS, seed_for
from environment.grade_roads import heights
from exclude import keep_mask, visual
from khreshchatyk import (
    ENV, VEHICLE_NAMES, WORLD, binary, parts, rewrite, save_plants, save_props, strip_plants, totals, write_kprk)
from verify import decode

WEST, EAST, BACK, FRONT = -118, 160, -8, 92  # of the whole site
ASPHALT, PAVEMENT, LAWN = 0.28, 0.43, 0.08  # ribbons over the terrain; ROAD and YARD in druzhba.py are the asphalt
RIM = 33.2, 39.5, 41.6  # upper kerb of the drive, lower kerb, parapet
DRIVE = -45, d.ARCH
PLAZA = sh.Polygon([(-117.2, 40.7), (-47.6, 34.9), (-46, 30.8), (-48.7, 27.3), (-50.5, 25), (-79.2, 12.4), (-103.6, 7.2)])


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------ Plan

box = sh.box
yard_29 = sh.union_all([box(d.ARCH, 33.2, 160, 44.6), box(160, 34.8, 163.7, 44.6), box(163.7, 34.8, 209, 50.4)])
site = box(WEST, BACK, EAST, FRONT).union(box(EAST, 33, 208, 52))
sector = lambda r, a, b: sh.Polygon([d.around(r, t) for t in np.linspace(a, b, 61)] + [(d.AXIS, d.HUB)])
around = sector(d.OUTER, -79, 79).difference(sh.Point(d.AXIS, d.HUB).buffer(d.WALL, quad_segs=32))
climb = sh.union_all([box(d.AXIS - h, a, d.AXIS + h, b) for h, a, b in
                      ((d.NARROW[2], d.NARROW[0], d.WIDE[0]), (d.WIDE[2], d.WIDE[0], RIM[0]))])
around = around.difference(climb)
yard = sh.union_all([sh.Point(d.AXIS, d.HUB).buffer(d.WALL, quad_segs=32), box(-12, 0, 70, 9.5)]).intersection(box(-12, 0, 70, 40)).difference(around)
podium_23 = box(-72.1, 43.9, -5.3, 70.6)
podium_27 = box(68.0, 44.6, 112, 69.0)
bank = box(-5.3, d.PARAPET, 68.0, d.LANDING[0])
lower = box(-5.3, d.LANDING[0], 68.0, 200)
descent = box(d.AXIS - d.HALF, d.PARAPET, d.AXIS + d.HALF, d.LANDING[1])
# Along the lane behind number 27.
(g0, g1, g2, _), (s0, s1, s2, _), (l1, l2), (k1, k2, _), (h0, h1, h2, _) = d.GARAGE, d.STATION, d.LEDGE, d.DECK, d.HUT
houses = sh.union_all([box(g0, 9.7, k1, k2), box(g0, k2, g1, g2), box(s0, k2, s1, s2), box(s1, k2, l1, h2), box(h0, 22, h1, h2)])
ledge = box(s0, h2, l1, l2).difference(houses)
apron = box(g0, g2, g1, RIM[0])
verge = box(l1, h2, d.GARDEN[0], RIM[0])
garden = box(d.GARDEN[0], 29.4, d.GARDEN[1], RIM[0])
police = box(d.POLICE[0], 23.3, d.ARCH, RIM[0])  # the far edge lies inside the house
yard_27 = box(112, d.PARAPET, d.ARCH, 58.3)
# Through the arch of 27-A to the edge of the paving on Khreshchatyk; the sides lie inside the house.
passage = sh.Polygon([(147, 57), (d.ARCH, 57), (d.ARCH, 67.148), (150, 67.18), (149, 67.2), (147, 67.266)])
lane = sh.union_all([box(s0, l2, l1, RIM[0]), box(68, RIM[0], d.ARCH, d.PARAPET), box(68, d.PARAPET, 112, 44.6)])
REPLACED = [box(104, -49.5, 128.5, 10.2), box(142, 16.2, 160.5, 35.2)]  # 27-B and the police house
flights = box(d.FEET[0], *d.LANDING[:1], d.FEET[1], d.LANDING[1]).difference(descent)
ZONES = {}
taken = sh.Polygon()
for name, shape in dict(climb=climb, around=around, yard=yard, descent=descent, flights=flights, under_23=podium_23, under_27=podium_27,
                        houses=houses, ledge=ledge, apron=apron, verge=verge, garden=garden, police=police, passage=passage, yard_27=yard_27, lane=lane,
                        beyond=box(d.ARCH, BACK, 208, 58.3),
                        bank=bank, lower=lower, front=box(WEST, 56, EAST, FRONT), plaza=PLAZA, drive=box(WEST, RIM[0], EAST, 56),
                        hill=box(WEST, BACK, EAST, RIM[0])).items():
    ZONES[name] = shape.intersection(site).difference(taken)
    taken = taken.union(shape)
NAMES = list(ZONES)


def level(name, u, w, old, old_drive):
    """Terrain height of a zone at plan points; old is the elevation before, old_drive that of the drive's center line."""
    per = lambda f, *q: np.array([f(*p) for p in zip(*q)])
    road = per(d.lane, u) - ASPHALT
    drive = old_drive + (road - old_drive) * ramp(u, -95, -48)
    if name == "climb":
        return per(d.climb, w) - 0.5
    if name == "around":
        return per(d.spiral, np.degrees(np.arctan2(u - d.AXIS, w - d.HUB))) - 0.5
    if name == "yard":
        return np.full(len(u), d.YARD - ASPHALT)
    if name == "descent":
        return per(d.descent, w) - 0.6
    if name == "flights":
        return per(d.flight, u) - 0.6
    if name == "bank":
        return per(d.bank, u, w)
    if name == "under_27":
        return np.minimum(old, 66.3)
    if name == "houses":
        return np.minimum(old, road - 0.4)
    if name == "ledge":
        return per(d.ledge, u) - PAVEMENT
    if name == "apron":
        return d.GARAGE[3] - PAVEMENT + (road - d.GARAGE[3] + PAVEMENT) * np.clip((w - g2) / (l2 - g2), 0, 1)
    if name == "verge":
        return d.HUT[3] - 0.2 + (road - d.HUT[3] + 0.2) * np.clip((w - h2) / (RIM[0] - h2), 0, 1)
    if name == "garden":
        return per(d.garden, w) - 0.5
    if name == "police":
        return road + (d.POLICE[1] - ASPHALT - road) * ramp(-w, -RIM[0], -28)
    if name == "yard_27":
        return per(d.yard_27, u, w) - ASPHALT
    if name == "passage":
        near = per(d.yard_27, u, w) - ASPHALT
        return near + (old + d.SQUARE_LIFT - ASPHALT - near) * ramp(w, 57, 67.1)  # flush with the paving
    if name == "lane":
        return road
    square = per(d.square, u)
    if name in ("lower", "front", "under_23"):
        square = old + (square - old) * ramp(u, -80, -56) * ramp(-u, -74, -67) * ramp(-w, -FRONT, -78)
        return square
    if name == "plaza":
        return old + np.maximum(0, 76.2 + (38 - w) * 0.05 - old) * ramp(u, -116, -100) * ramp(-u, 47, 56)
    if name == "drive":
        # West of number 23 the drive falls to the yard beside it without a wall.
        fall = old + (per(d.square, u) - old) * ramp(u, -80, -56)
        return np.where((u < -72.1) & (w > d.PARAPET), drive + (fall - drive) * np.clip((w - d.PARAPET) / 14, 0, 1), drive)
    top = old + (d.YARD - ASPHALT - old) * ramp(u, -24, -12) * ramp(-u, -86, -70) * ramp(w, BACK, 0)
    reach = 6 + 17.7 * ramp(u, -35, -12)
    hill = drive + (top - drive) * np.clip((RIM[0] - w) / reach, 0, 1)
    if name == "beyond":
        # Leaves the gate at the level of the lane and the yard, then returns to the ground of number 29.
        near = np.where(w > d.PARAPET, per(d.yard_27, u, w) - ASPHALT, hill)
        return near + (old - near) * ramp(u, d.ARCH, d.ARCH + 12)
    # The lawn meets the landing of the garden steps and falls away around it.
    away = np.hypot(np.maximum(0, np.maximum(d.GARDEN[0] - u, u - d.GARDEN[1])), np.maximum(0, 29.4 - w))
    return np.maximum(hill, hill + (per(d.garden, w) - LAWN - hill) * np.clip(1 - away / 5, 0, 1))


plan = lambda q: np.column_stack(d.plan(q[:, 0], q[:, 1]))
world = lambda shape: sh.transform(shape, plan)
SITE = world(site)
REPLACED = [world(shape) for shape in REPLACED]
terrain = next(v[f] for n, v, f in decode(WORLD / "kyiv_center_visual.glb") if n == "Kyiv_Terrain")
terrain = terrain[sh.intersects(sh.polygons(terrain[:, :, [0, 2]]), SITE.buffer(5))]


def shaped(names, points):
    """Old and new terrain at plan points, each in the zone given by its index."""
    old = heights(terrain, plan(points))
    line = heights(terrain, plan(np.column_stack((points[:, 0], np.full(len(points), 38.0)))))
    u, w = points.T
    new = old.copy()
    for i in np.unique(names):
        k = names == i
        new[k] = level(NAMES[i], u[k], w[k], old[k], line[k])
    edge = ramp(u, WEST, -102) * ramp(-u, -EAST, -d.ARCH)
    # Behind the forecourt the site ends inside the house, elsewhere it fades out.
    edge *= np.where((u > -11.8) & (u < 68.4), 1, ramp(w, BACK, 0))
    return old, old + (new - old) * edge


GRID = [box(x, y, x + 2, y + 2) for x in np.arange(WEST, 208, 2) for y in np.arange(BACK, FRONT, 2)]
CELLS, OWNER = [], []
for i, zone in enumerate(ZONES.values()):
    for cell in GRID:
        for part in parts(cell.intersection(zone)):
            if part.area > 1e-4:
                CELLS.append(part)
                OWNER.append(i)
INNER = site.buffer(-0.02)  # a narrow overlap hides the seam
TREE, OWNER = sh.STRtree(CELLS), np.array(OWNER)


def pieces(shape):
    """Triangles of a plan shape, cut along the grid and the zones, with the zone of each."""
    tri, zone = [], []
    for i in TREE.query(shape, predicate="intersects"):
        for part in parts(shape.intersection(CELLS[i])):
            if part.area > 1e-4:
                for t in sh.get_parts(sh.constrained_delaunay_triangles(part)):
                    tri.append(np.array(t.exterior.coords)[:3])
                    zone.append(OWNER[i])
    return np.array(tri).reshape(-1, 3, 2), np.array(zone, int)


def face_up(flat, y):
    """World triangles from plan corners and heights, counterclockwise from above."""
    q = plan(flat.reshape(-1, 2))
    t = np.column_stack((q[:, 0], y, q[:, 1])).reshape(-1, 3, 3)
    down = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 1] < 0
    t[down] = t[down][:, ::-1]
    return t


def cover(shape, lift):
    flat, zone = pieces(shape)
    return face_up(flat, shaped(np.repeat(zone, 3), flat.reshape(-1, 2))[1] + lift)


def reshape(points, faces, colors, drop=None, add=None, paint=(0, 0, 0)):
    """Move ground triangles of the site to the new levels. drop is a plan area to clear, add are new triangles."""
    tri = points[faces]
    tint = None if colors is None else colors[faces]
    shade = lambda n, c: np.repeat(np.asarray(c, np.uint8).reshape(1, 1, 3), n, 0).repeat(3, 1)
    touched = np.flatnonzero(sh.intersects(sh.convex_hull(sh.multipoints(tri[:, :, [0, 2]])), SITE))
    out, tints = [np.delete(tri, touched, 0)], [] if tint is None else [np.delete(tint, touched, 0)]
    for i in touched:
        t = tri[i]
        n = np.cross(t[1] - t[0], t[2] - t[0])
        flat = np.column_stack(d.local(t[:, 0], t[:, 2]))
        if abs(n[1]) < 0.2 * np.linalg.norm(n) or np.linalg.norm(n) < 1e-9:
            # Kerb faces and the like: shift the corners.
            if drop is not None and sh.contains_xy(drop, *flat.mean(0)):
                continue
            zone = OWNER[TREE.query_nearest(sh.points(np.clip(flat, (WEST, BACK), (EAST, FRONT))), all_matches=False)[1]]
            old, new = shaped(zone, flat)
            inside = sh.intersects_xy(site, *flat.T)
            moved = t.copy()
            moved[:, 1] += np.where(inside, new - old, 0)
            result = moved[None]
        else:
            whole = sh.Polygon(flat)
            plane = lambda q: t[0, 1] - (q - t[0, [0, 2]]) @ n[[0, 2]] / n[1]
            shape = whole if drop is None else whole.difference(drop)
            flats, zone = pieces(shape)
            q = flats.reshape(-1, 2)
            old, new = shaped(np.repeat(zone, 3), q) if len(q) else (0, 0)
            result = face_up(flats, plane(plan(q)) + new - old) if len(q) else np.empty((0, 3, 3))
            beyond = [np.array(s.exterior.coords)[:3] for part in parts(shape.difference(INNER))
                      for s in sh.get_parts(sh.constrained_delaunay_triangles(part))]
            if beyond:
                beyond = np.array(beyond)
                result = np.concatenate([result, face_up(beyond, plane(plan(beyond.reshape(-1, 2))))])
        out.append(result)
        if tint is not None:
            tints.append(shade(len(result), tint[i, 0]))
    for extra in add or []:
        out.append(extra)
        if tint is not None:
            tints.append(shade(len(extra), paint))
    flat = np.round(np.concatenate(out).reshape(-1, 3), 4)
    if tint is not None:
        flat = np.column_stack((flat, np.concatenate(tints).reshape(-1, 3)))
    unique, ids = np.unique(flat, axis=0, return_inverse=True)
    ids = ids.reshape(-1, 3)
    ids = ids[(ids[:, 0] != ids[:, 1]) & (ids[:, 1] != ids[:, 2]) & (ids[:, 0] != ids[:, 2])]
    return unique[:, :3], ids, None if tint is None else unique[:, 3:].astype(np.uint8)


# ------------------------------------------------------------ Furniture


def furnish(stairs):
    """Lamps on the pedestals of the model, level parked cars, trees on the lawns."""
    def put(rows, grid, ox, oz, record):
        rows[int((record[2] - oz) // 210) * grid + int((record[0] - ox) // 210)].append(record)

    def seat(u, w):
        p = np.array([[float(u), float(w)]])
        return shaped(OWNER[TREE.query_nearest(sh.points(p), all_matches=False)[1]], p)[1][0]

    def carry(cells):
        """Everything that stands on the site keeps its height over the ground."""
        for rows in cells:
            for i, r in enumerate(rows):
                if sh.contains_xy(SITE, r[0], r[2]):
                    p = np.array([d.local(r[0], r[2])])
                    old, new = shaped(OWNER[TREE.query_nearest(sh.points(p), all_matches=False)[1]], p)
                    rows[i] = (r[0], r[1] + new[0] - old[0], *r[2:])

    area = world(sh.union_all([box(-12, 0, 68, 56), box(68, 9, d.ARCH, 58)]))
    drive = world(sh.union_all([box(-45, RIM[0], 68, RIM[1]), box(-56, 28, -45, 36)]))  # and the slope at the yard of number 8
    cells, grid, ox, oz = binary("props", "<fffBBBB", "center")
    counts = {}
    for i, rows in enumerate(cells):
        kept = [r for r in rows if not (r[3] in (P_LAMP_HIST, P_SIGN_CROSS, P_ZEBRA) and sh.contains_xy(area, r[0], r[2]))]
        for r in rows:
            counts[r[3]] = counts.get(r[3], 0) - (r not in kept)
        cells[i] = kept
    carry(cells)
    top = [d.around(d.OUTER + 0.35, a) for a in (-80, 80)]
    x, z = d.plan(84.6, 32)
    put(cells, grid, ox, oz, (x, seat(84.6, 32), z, P_LAMP_RES, 64, 127, 128))
    counts[P_LAMP_RES] = counts.get(P_LAMP_RES, 0) + 1
    for u, w in [(u, d.PARAPET - 0.1) for u in d.LAMPS] + top + [(d.FEET[0] - 1.5, 50.5), (d.FEET[1] + 1.5, 50.5)]:
        x, z = d.plan(u, w)
        put(cells, grid, ox, oz, (x, seat(u, w), z, P_LAMP_KHRESHCHATYK, 64, 127, 128))
        counts[P_LAMP_KHRESHCHATYK] = counts.get(P_LAMP_KHRESHCHATYK, 0) + 1
    save_props("center", cells, ox, oz, {k: n for k, n in counts.items() if n})

    cells, grid, ox, oz = binary("parked", "<fffHbbBBBB", "center")
    cells = [[r for r in rows if not (sh.contains_xy(area, r[0], r[2]) or sh.contains_xy(drive, r[0], r[2]))] for rows in cells]
    # Nose to the house in the forecourt, along the upper kerb on the drive. Renderer: forward is (-sin yaw, -cos yaw).
    (x0, z0), (x1, z1) = d.plan(0, 1), d.plan(0, 0)
    north = d.plan(0, 0)[0] - d.plan(1, 0)[0], d.plan(0, 0)[1] - d.plan(1, 0)[1]
    nose, along = math.atan2(-(x1 - x0), -(z1 - z0)), math.atan2(-north[0], -north[1])
    new = [(u, 5.4, nose, k) for u, k in ((3.5, 1), (6.4, 3), (12.6, 4), (15.6, 0), (37.5, 3), (40.6, 1), (47, 2), (50.1, 4), (60.5, 5))]
    new += [(u, 34.5, along, k) for u, k in ((47, 4), (54, 1), (3, 0), (-14, 3), (-22, 1), (-29, 2))]
    new += [(u, 49, nose + math.pi, k) for u, k in ((114, 3), (117, 0), (120, 4))] + [(u, 47.6, nose, k) for u, k in ((167, 1), (170, 3), (172.8, 2))]
    for u, w, yaw, kind in new:
        x, z = d.plan(u, w)
        sd = seed_for(x, z, 5)
        put(cells, grid, ox, oz, (x, seat(u, w) + ASPHALT, z, quant_yaw(yaw), 0, 0, kind, sd % 16, 0, 0))
    entry = next(t for t in json.loads((ENV / "parked_manifest.json").read_text())["tiles"] if t["id"] == "center")
    before = [r for rows in binary("parked", "<fffHbbBBBB", "center")[0] for r in rows]
    after = [r for rows in cells for r in rows]
    curbs = entry["curbCount"] + len(after) - len(before)
    size, total = write_kprk(ENV / "parked_center.bin", ox, oz, cells, entry["lotCount"], curbs)
    kinds = {n: sum(r[6] == i for r in after) - sum(r[6] == i for r in before) for i, n in enumerate(VEHICLE_NAMES)}
    totals("parked_manifest.json", "center", [("bytes", "totalBytes", size), ("vehicleCount", "totalVehicles", total),
                                              ("curbCount", "totalCurbVehicles", curbs)], kinds)

    layers, counts, grid, ox, oz = strip_plants("center", world(sh.union_all([stairs, yard, box(-12, RIM[0], 68, 62), box(68, 9.7, d.ARCH, 58)])))
    for layer in layers:
        carry(layer)
    name = {n: i for i, n in enumerate(SPECIES_IDS)}
    trees = [(4, 24, "chestnut", 0.8), (-6, 20, "linden", 0.9), (12, 29.5, "maple", 0.6), (-16, 26, "chestnut", 0.85), (8, 14.5, "poplar", 0.95),
             (47.5, 22, "chestnut", 0.9), (55, 27.5, "linden", 0.75), (42.5, 29.5, "chestnut", 0.6), (63, 19, "maple", 0.85), (50, 14.5, "poplar", 1.0),
             (70, 26, "chestnut", 0.8), (1, 46, "maple", 0.55), (14, 45.5, "linden", 0.5), (44, 45.5, "maple", 0.5), (53, 46, "linden", 0.55),
             (74.5, 29, "maple", 0.55), (78, 24, "maple", 0.6), (83, 27.5, "linden", 0.75), (82, 17, "chestnut", 0.8), (113.6, 43.9, "poplar", 1.1),
             (139, 29, "locust", 0.85), (140.5, 21.5, "chestnut", 0.7), (122, 21, "maple", 0.45)]
    for u, w, species, scale in trees:
        x, z = d.plan(u, w)
        sd = seed_for(x, z, 23)
        put(layers[0], grid, ox, oz, (x, seat(u, w) - 0.1, z, sd & 65535, round(scale * 65535 / 4), name[species], (sd >> 16) % 5, (sd >> 20) & 255, sd >> 24))
        counts[species] += 1
    for u, w in [(10.5, 21), (9, 20), (12.5, 23.5), (16, 27.5), (18.5, 29), (39, 27), (41, 24.5), (46, 18), (58, 24), (0, 29), (-3, 26),
                 (7, 45), (10, 44.2), (17, 44.2), (40, 44.2), (48, 44.4), (58, 45), (3, 49), (-2, 47), (62, 47),
                 (71, 30), (77, 20), (84, 21), (125.2, 28.8), (130.6, 28.9), (138.3, 24.5), (141.5, 31.5)]:
        x, z = d.plan(u, w)
        sd = seed_for(x, z, 49)
        put(layers[1], grid, ox, oz, (x, seat(u, w) + LAWN - 0.04, z, sd % 3, sd & 255, 110 + sd % 60, (sd >> 16) & 255))
    save_plants("center", layers, ox, oz, counts)



if __name__ == "__main__":
    at = np.array([[d.AXIS, 12.0]])
    if abs(heights(terrain, plan(at))[0] - (d.YARD - ASPHALT)) < 0.05:
        sys.exit("The hillside already has its levels. Restore the center and khreshchatyk files first.")
    stairs = sh.union_all([climb, around, descent, flights])
    # The mapped ribbon meets the drive at an angle behind number 23.
    asphalt = sh.union_all([box(DRIVE[0], RIM[0], DRIVE[1], RIM[1]), yard, police, yard_27, passage, yard_29, box(139, RIM[1], d.ARCH, d.PARAPET), box(s0, l2, l1, RIM[0]), sh.Polygon([(-78, 40), (-47, 35.6), (-45, RIM[0]), (-45, RIM[1]), (-78, 42.4)])])
    footway = sh.union_all([box(DRIVE[0], RIM[1], 139, d.PARAPET), box(68, d.PARAPET, 112, 44.6), ledge, apron, sh.Polygon([(-78, 42.4), (-45, RIM[1]), (-45, d.PARAPET), (-78, 43.6)])])
    core = sh.union_all([box(DRIVE[0], RIM[0], 68, 62), box(68, 9.7, d.ARCH, 57.3), passage, yard_29, box(-12, 0, 70, RIM[0]), asphalt, footway, box(-78, 38, -45, 43.8)])
    lawn = sh.union_all([box(-30, 9.5, g0, RIM[0]).difference(sh.union_all([yard, stairs])), verge,
                         box(l1, 9.7, d.POLICE[0], RIM[0]).difference(sh.union_all([houses, garden])),
                         box(-5.3, d.PARAPET, 67.7, d.LANDING[0]).difference(stairs)])
    collider = next(v[f] for n, v, f in decode(WORLD / "kyiv_khreshchatyk_collider.glb"))
    near = collider[sh.intersects(sh.polygons(collider[:, :, [0, 2]]), world(box(-8, 50, 72, 80)))]
    laid = sh.transform(sh.union_all(sh.polygons(near[:, :, [0, 2]]).tolist(), grid_size=1e-3), lambda q: np.column_stack(d.local(q[:, 0], q[:, 1])))
    paving = box(-5.3, d.LANDING[0], 67.7, 74).difference(sh.union_all([laid, stairs, podium_27]))
    new = {"Kyiv_roads_service": cover(asphalt, ASPHALT), "Kyiv_paths_footway": cover(footway, PAVEMENT), "Kyiv_vegetation": cover(lawn, LAWN)}
    setts = cover(paving, d.SQUARE_LIFT)

    def center(name, p, f, colors):
        if name == "buildings":
            return p, f[keep_mask(p[f], REPLACED, True)], colors
        if name in ("wall", "roof", "Kyiv_water"):
            return None
        if name in ("Kyiv_Terrain", "terrain"):
            return reshape(p, f, None)
        extra = [new[name]] if name in new else list(new.values()) if name == "ground_surfaces" else None
        if extra is None and not sh.intersects(sh.multipoints(p[:, [0, 2]]), SITE):
            return None
        return reshape(p, f, None, core, extra)

    def street(name, p, f, colors):
        extra = [setts] if name in ("landmark_paving", "khreshchatyk_terrain") else None
        return reshape(p, f, colors, None, extra, tuple(bytes.fromhex("938a83")))

    furnish(stairs)
    path = WORLD / "kyiv_center_visual.glb"
    visual(path, path, REPLACED, False)
    for file, change in (("center", center), ("khreshchatyk", street)):
        for kind in ("visual", "collider"):
            rewrite(WORLD / f"kyiv_{file}_{kind}.glb", change, 21)
            print(file, kind)
