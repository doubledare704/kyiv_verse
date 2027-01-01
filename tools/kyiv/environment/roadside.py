"""Keep street furniture and poles beside the carriageway. grade_roads.py runs this last, or from the project root:

python tools/kyiv/environment/roadside.py

move() takes street lamps, signs, traffic lights, and then shelters, benches, bins and the like off the asphalt, to the
nearest spot with room for their whole footprint. OpenStreetMap maps a traffic
light as a point of the road and the game finds its lanes by that point, so movedSignals.csv keeps it for every moved light.

stand() sets the poles of the trolleybus wires. Every 28 m of a route the nearest free spot beside the carriageway gets a
pole with an arm over the wires. Where the street is too wide for an arm, two poles hold a cable across it. Junctions
without a free spot get none. public/world/traffic/trolley_poles.bin holds six floats per pole: its foot, and the far end
of its arm or cable. Both can be repeated.
"""

from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
import math
import struct

import numpy as np
import shapely as sh

from bridge_decks import asphalt
from grade_roads import CAR, CENTER, HALF, LANE, ROUTE, SIZE, STREETS, WORLD, decode, heights, slices, surface, tile

TOP = 5.25  # arm above the route, WIRE_HEIGHT in TransitCorridors.ts plus half an arm
SPACING, APART = 28.0, 20.0  # metres between supports of one route, and between poles of different routes
SHIFTS = (0, 4, -4, 8, -8, 12, -12)  # metres along the route to get past a driveway, tree or parked car
OFFSETS = np.arange(2.5, 20.1, 0.5)
ARM = 10.0
OVERHANG = 12.0  # metres that the roads of a tile run past its edge
LIFT = 2.0  # largest step between the carriageway and the foot


RADII = np.r_[np.arange(0.5, 6, 0.5), np.arange(6, 21, 1.0)]  # metres from the old place of a lamp, sign or light
TURNS = np.arange(16) * math.tau / 16
SIGNAL, ZEBRA = 5, 12  # kinds in generate_street_props.py
HALVES = np.full((26, 2), 0.2)  # half width and depth of every kind, as modeled by generate_props.py
HALVES[13:25] = [(2.6, 0.95), (2.35, 0.9), (3, 2.15), (0.95, 0.3), (0.25, 0.25), (0.8, 0.35), (0.7, 0.35), (1.9, 1.5),
                 (0.7, 0.7), (0.5, 0.3), (1.4, 1.4), (3.2, 0.85)]
MARGIN = 0.2  # metres between a footprint and the kerb
CROSS = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
GRID = tuple((a, b) for a in (-1, -0.5, 0, 0.5, 1) for b in (-1, 0, 1))
GROUPS = ((range(10), CROSS), ((10, *range(13, 25)), GRID))  # posts first, each with the spots of its footprint to test
FACING = (1, 2, 4, 13, 14, 15, 16, 18, 19, 20, 21, 22)  # kinds that look at the road
SIGNALS = WORLD.parents[1] / "src/world/traffic/movedSignals.csv"
PROP = np.dtype([("at", "<f4", 3), ("kind", "u1"), ("yaw", "u1"), ("rest", "u1", 2)])


@lru_cache(12)
def layers(key):
    """Carriageway and building triangles of a tile."""
    roads, walls = [], []
    for kind, out in (("visual", roads), ("collider", walls)):
        path = WORLD / f"kyiv_{key}_{kind}.glb"
        for name, v, f in decode(path) if path.exists() else ():
            if name == "buildings" or name.startswith(("road", "Kyiv_roads_")) and "pedestrian" not in name:
                out.append(v[f])
    if key in ("center", "grid_0_0", "grid_0_1"):
        roads += [v[f] for name in STREETS for node, v, f in decode(WORLD / f"kyiv_{name}_visual.glb")
                  if node in ("landmark_asphalt", "landmark_ballast")]
    return [np.concatenate(q) if q else np.empty((0, 3, 3)) for q in (roads, walls)]


def taken(job):
    """Which points lie on a carriageway, and the top of the buildings there."""
    key, points = job
    low, high = points.min(0), points.max(0)
    near_by = [t[((t[:, :, [0, 2]].max(1) >= low) & (t[:, :, [0, 2]].min(1) <= high)).all(1)] for t in layers(key)]
    return [heights(t, points) if len(t) else np.full(len(points), np.nan) for t in near_by]


def homes(points):
    """The tile that draws the ground at every point."""
    i, j = np.floor((points.T + HALF) / SIZE).astype(int)
    return np.where(sh.contains_xy(CENTER, *points.T), "center", [f"grid_{a}_{b}" for a, b in zip(i, j)])


def around(points):
    """Like taken, with the ribbons that reach over from the next tiles, and the ground."""
    home = homes(points)
    out = np.full((3, len(points)), np.nan)
    edges = [homes(points + (a, b)) for a in (-OVERHANG, 0, OVERHANG) for b in (-OVERHANG, 0, OVERHANG)]
    for key in np.unique(edges):
        here = np.flatnonzero(np.any([e == key for e in edges], axis=0))
        out[:2, here] = np.fmax(out[:2, here], taken((key, points[here])))
        here = np.flatnonzero(home == key)
        if len(here):
            out[2, here] = np.fmax(*tile((key, points[here])))
    return out


def model(path):
    """Triangles of a landmark collider, which is not compressed."""
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])

    def read(index, kind):
        a = doc["accessors"][index]
        start = 28 + size + doc["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(raw, kind, a["count"] * (3 if a["type"] == "VEC3" else 1), start)

    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            faces = read(prim["indices"], "<u4" if doc["accessors"][prim["indices"]]["componentType"] == 5125 else "<u2")
            yield read(prim["attributes"]["POSITION"], "<f4").reshape(-1, 3).astype(float)[faces.reshape(-1, 3)]


def records(pattern, start, dtype):
    for path in sorted(WORLD.glob(pattern)):
        raw = path.read_bytes()
        yield raw, np.frombuffer(raw, dtype, struct.unpack_from("<I", raw, 16)[0], start(raw))


def footprint(at, yaw, half, spots):
    """World (x, z) of spots given in halves of the footprint, (n, spots, 2). yaw in 1/255 turns."""
    turn = np.asarray(yaw)[:, None] * math.tau / 255
    x, z = np.moveaxis(np.asarray(half)[:, None, :] * np.array(spots, float), -1, 0)
    return np.asarray(at)[:, None, :] + np.stack([x * np.cos(turn) + z * np.sin(turn), z * np.cos(turn) - x * np.sin(turn)], -1)


def outlines(at, yaw, half):
    return sh.polygons(footprint(at, yaw, half, ((-1, -1), (1, -1), (1, 1), (-1, 1))))


def cells(size):
    return lambda raw: 32 + size * struct.unpack_from("<H", raw, 6)[0] ** 2


def obstacles():
    """Lanes, the middles of parked cars, and the outlines of props and trees."""
    lanes = [sh.LineString(q[:, [0, 2]]) for raw, t in records("traffic/road_*.bin", lambda _: 32, LANE)
             for q in slices(t, raw, 32 + t.nbytes) if len(q) > 1]
    mode, lines = routes()
    lanes += [sh.LineString(lines[k][:, [0, 2]]) for k in np.flatnonzero(mode > 1)]
    cars = [t["at"][:, [0, 2]] for _, t in records("environment/parked_*.bin", cells(8), CAR)]
    props = np.concatenate([t for _, t in records("environment/props_*.bin", cells(8), PROP)])
    props = props[props["kind"] != ZEBRA]
    spot = np.dtype([("at", "<f4", 3), ("rest", "u1", 8)])
    trees = np.concatenate([t["at"][:, [0, 2]] for _, t in records("environment/veg_*.bin", cells(24), spot)]).astype(float)
    shapes = np.concatenate([outlines(props["at"][:, [0, 2]].astype(float), props["yaw"], HALVES[props["kind"]]),
                             sh.buffer(sh.points(trees), 0.2, quad_segs=1)])
    return np.array(lanes), np.concatenate(cars).astype(float), shapes


def near(shapes, points, distance):
    out = np.zeros(len(points), bool)
    out[sh.STRtree(shapes).query(sh.points(points), predicate="dwithin", distance=distance)[0]] = True
    return out


def approaches():
    """End and heading of every lane that stops at a traffic light, as in RoadGraph.ts."""
    for raw, table in records("traffic/road_*.bin", lambda _: 32, LANE):
        for row, q in zip(table, slices(table, raw, 32 + table.nbytes)):
            if row["flags"] & 1 and len(q) > 1:
                yield *q[-1, [0, 2]], *(q[-1, [0, 2]] - q[-2, [0, 2]])


def spots(at, heading):
    """Offsets to try, the best first: to the right of the traffic for a light, else the nearest."""
    ring = np.stack([np.outer(RADII, np.cos(TURNS)), np.outer(RADII, np.sin(TURNS))], -1).reshape(-1, 2)
    if heading is None:
        return ring
    ahead = np.array(heading) / math.hypot(*heading)
    right = np.array([-ahead[1], ahead[0]])
    side, back = (v.ravel() for v in np.meshgrid(np.arange(1, 16, 0.5), np.arange(-3, 16, 1.0)))
    order = np.argsort(side + 0.7 * np.abs(back), kind="stable")
    return np.concatenate([(right * side[:, None] - ahead * back[:, None])[order], ring])


def clear(job):
    """New place of every object of a tile that stands on the asphalt, or None."""
    props, headings, tests, lanes, cars, things, decks, models = job
    at, half = props["at"].astype(float), HALVES[props["kind"]]
    if not len(at):
        return {}
    # A whole lamp post, but an eave of a shelter may hang over the kerb.
    inner = footprint(at[:, [0, 2]], props["yaw"], np.where(half > 0.2, half - MARGIN, 0), tests)
    on = (~np.isnan(around(inner.reshape(-1, 2))[0])).reshape(inner.shape[:2]).any(1)
    on = np.flatnonzero(on | near(lanes, at[:, [0, 2]], 1.0))
    out, used = {}, []
    for most in (96, None):  # most objects find a spot close by
        on = [k for k in on if out.get(k) is None]
        if not on:
            break
        tries = [at[k, [0, 2]] + spots(at[k], headings[k])[:most] for k in on]
        points, owner = np.concatenate(tries), np.repeat(on, [len(q) for q in tries])
        yaw = props["yaw"][owner].astype(float)
        if len(lanes):
            # Seen from its new place, an object looks at the lane beside it, or else at where it stood.
            turn = np.isin(props["kind"][owner], FACING)
            road = np.asarray(lanes)[sh.STRtree(lanes).nearest(sh.points(points))]
            here = sh.points(points)
            toward = sh.get_coordinates(sh.line_interpolate_point(road, sh.line_locate_point(road, here)))
            toward = np.where(sh.distance(road, here)[:, None] > 15, at[owner][:, [0, 2]], toward)
            gaze = np.arctan2(*(points - toward).T) % math.tau * 255 / math.tau
            yaw[turn] = np.round(gaze[turn])
        size = half[owner] + MARGIN
        shape = outlines(points, yaw, size)
        bad = np.zeros(len(points), bool)
        for others, gap in ((lanes, 1.1), (sh.points(cars), 1.4), (things, 0.5)):
            a, b = sh.STRtree(others).query(shape, predicate="dwithin", distance=gap)
            if others is things:  # its own old place is free
                own = sh.distance(sh.centroid(things)[b], sh.points(at[owner[a]][:, [0, 2]])) < 0.01
                a = a[~own]
            bad[a] = True
        rest = np.flatnonzero(~bad)
        tested = footprint(points[rest], yaw[rest], size[rest], tests).reshape(-1, 2)
        road, wall, level = around(tested)
        if len(decks):
            road = np.fmax(road, heights(decks, tested))
        if len(models):
            wall = np.fmax(wall, heights(models, tested))
        road, wall, level = (v.reshape(len(rest), len(tests)) for v in (road, wall, level))
        old = at[owner[rest], 1]
        middle = level[:, tests.index((0, 0))]
        good = np.isnan(road).all(1) & ~(wall > old[:, None] + 1).any(1) & (np.abs(middle - old) < LIFT)
        ground = np.full(len(points), np.nan)
        ground[rest[good]] = middle[good]
        start = 0
        for k, q in zip(on, tries):
            reach = half[k].max()
            pick = next((i for i in start + np.flatnonzero(~np.isnan(ground[start : start + len(q)]))
                         if all(math.dist(points[i], u) > max(1.5, reach + w + 0.3) for u, w in used)), None)
            out[k] = None
            if pick is not None:
                used.append((points[pick], reach))
                out[k] = *points[pick].round(2), ground[pick], int(yaw[pick]) % 256
            start += len(q)
    return out


def move():
    files = sorted((WORLD / "environment").glob("props_*.bin"))
    raws = [bytearray(f.read_bytes()) for f in files]
    tables = [np.frombuffer(r, PROP, struct.unpack_from("<I", r, 16)[0], cells(8)(r)) for r in raws]
    decks, models = built()
    stops = np.array(list(approaches()))
    stop_yaw = np.arctan2(stops[:, 2], stops[:, 3])
    origins = {}
    if SIGNALS.exists():
        rows = np.loadtxt(SIGNALS, delimiter=",", skiprows=1, ndmin=2)
        origins = {(round(x, 2), round(z, 2)): (a, b) for x, z, a, b in rows}

    def heading(prop):
        x, z = prop["at"][[0, 2]].astype(float)
        d2 = (stops[:, 0] - x) ** 2 + (stops[:, 1] - z) ** 2
        cost = np.where(d2 < 26, d2 - 2 * np.cos(stop_yaw - prop["yaw"] * math.tau / 255), np.inf)
        return tuple(stops[cost.argmin(), 2:]) if cost.min() < np.inf else None

    for kinds, tests in GROUPS:
        lanes, cars, things = obstacles()
        sets = lanes, cars, things, decks, models
        trees = [sh.STRtree(q) for q in (lanes, sh.points(cars), things, sh.box(*corners(decks)), sh.box(*corners(models)))]
        picks = [np.flatnonzero(np.isin(t["kind"], kinds)) for t in tables]
        jobs = []
        for table, pick in zip(tables, picks):
            props = table[pick]
            at = props["at"][:, [0, 2]].astype(float)
            box = sh.box(*at.min(0) - 25, *at.max(0) + 25) if len(at) else sh.Point()
            headings = [heading(p) if p["kind"] == SIGNAL else None for p in props]
            jobs.append((props, headings, tests, *(q[t.query(box)] for q, t in zip(sets, trees))))
        moved, stuck = 0, 0
        with ProcessPoolExecutor(8) as pool:
            for file, raw, table, pick, places in zip(files, raws, tables, picks, pool.map(clear, jobs)):
                for k, place in places.items():
                    if place is None:
                        stuck += 1
                        continue
                    row, (x, z, y, yaw) = pick[k], place
                    if table["kind"][row] == SIGNAL:
                        old = tuple(round(float(v), 2) for v in table["at"][row, [0, 2]])
                        origins[round(float(x), 2), round(float(z), 2)] = origins.pop(old, old)
                    table["at"][row], table["yaw"][row] = (x, y, z), yaw
                    moved += 1
                if places:
                    file.write_bytes(raw)
        print("posts" if tests is CROSS else "furniture", "moved off the road", moved, "without a free spot", stuck)
    lights = {tuple(round(float(v), 2) for v in p) for t in tables for p in t["at"][t["kind"] == SIGNAL][:, [0, 2]]}
    rows = sorted((*k, *v) for k, v in origins.items() if k in lights)
    SIGNALS.write_text("x,z,mapped_x,mapped_z\n" + "".join(",".join(f"{v:.2f}" for v in r) + "\n" for r in rows))


def corners(triangles):
    flat = triangles[:, :, [0, 2]]
    return *flat.min(1).T, *flat.max(1).T


def built():
    """Asphalt of the landmark models and bridges, and the colliders of the landmark buildings."""
    chunks = json.loads((WORLD / "manifest.json").read_text())["chunks"]
    path = lambda url: WORLD.parent / url.lstrip("/")
    decks = np.concatenate([t for c in chunks for u in [c["visualUrl"], *(d["url"] for d in c.get("details", [])[:1])]
                            if "grid_" not in u for t in asphalt(path(u))])
    models = np.concatenate([t for c in chunks if "landmarks/" in (c["colliderUrl"] or "") and c["surfaceTag"] == "building"
                             for t in model(path(c["colliderUrl"]))])
    return decks, models


def routes():
    raw = (WORLD / "traffic/transit_routes.bin").read_bytes()
    table = np.frombuffer(raw, ROUTE, struct.unpack_from("<I", raw, 8)[0], 32)
    return table["mode"], slices(table, raw, 32 + table.nbytes)


def supports(lines):
    """Point and direction of the route for every support and every shift along it, (n, shifts, 5)."""
    out = []
    for q in lines:
        d = np.r_[0, np.hypot(*np.diff(q[:, [0, 2]], axis=0).T).cumsum()]
        at = np.arange(0, d[-1], SPACING)[:, None] + SHIFTS
        place = lambda s: np.stack([np.interp(s, d, q[:, k]) for k in range(3)], -1)
        way = (place(at + 1) - place(at - 1))[..., [0, 2]]
        out.append(np.concatenate([place(at), way / np.maximum(np.hypot(*np.moveaxis(way, -1, 0)), 1e-6)[..., None]], -1))
    return np.concatenate(out)


def free(line, side, blocks):
    """Foot of a pole at every offset to one side of the route points, NaN where it can not stand."""
    lanes, cars, things, decks, models = blocks
    right = np.stack([-line[..., 4], line[..., 3]], -1) * side
    feet = line[..., None, [0, 2]] + OFFSETS[:, None] * right[..., None, :]
    points = feet.reshape(-1, 2)
    names, inverse = np.unique(homes(points), return_inverse=True)
    road, wall = np.full((2, len(points)), np.nan)
    with ProcessPoolExecutor(8) as pool:
        for k, found in enumerate(pool.map(taken, [(name, points[inverse == k]) for k, name in enumerate(names)])):
            road[inverse == k], wall[inverse == k] = found
    ground = np.fmax(*surface(points))
    paved = ~np.isnan(road) | ~np.isnan(heights(decks, points))
    paved = paved.reshape(feet.shape[:-1])
    paved[..., 1:] |= paved[..., :-1].copy()  # half a metre to the kerb on both sides
    paved[..., :-1] |= paved[..., 1:].copy()
    built = np.fmax(wall, heights(models, points)) > ground + 1
    bad = built | near(lanes, points, 1.5) | near(sh.points(cars), points, 1.8) | near(things, points, 0.7)
    ok = ~(paved | bad.reshape(paved.shape)) & (np.abs(ground.reshape(paved.shape) - line[..., 1, None]) < LIFT)
    first = ok.argmax(-1)
    foot = np.take_along_axis(feet, first[..., None, None], -2)[..., 0, :]
    y = np.take_along_axis(ground.reshape(paved.shape), first[..., None], -1)[..., 0]
    return np.where(ok.any(-1), OFFSETS[first], np.inf), np.stack([foot[..., 0], y, foot[..., 1]], -1)


def stand():
    mode, lines = routes()
    line = supports([lines[k] for k in np.flatnonzero(mode == 2)])
    line = line[np.sort(np.unique(line[:, 0, [0, 2]].round(), axis=0, return_index=True)[1])]
    lanes, cars, things = obstacles()
    decks, models = built()
    blocks = lanes, cars, things, decks, models
    (right, foot), (left, across) = ((np.full(line.shape[:2], np.inf), np.full((*line.shape[:2], 3), np.nan)) for _ in range(2))
    right[:, :1], foot[:, :1] = free(line[:, :1], 1, blocks)
    rest = np.flatnonzero(right[:, 0] > ARM)
    right[rest], foot[rest] = free(line[rest], 1, blocks)
    wide = np.flatnonzero(right.min(1) > ARM)
    left[wide], across[wide] = free(line[wide], -1, blocks)
    poles, grid, count = [], {}, {"arm": 0, "cable": 0, "none": 0}

    def crowded(p):
        i, j = int(p[0] // APART), int(p[2] // APART)
        return any(np.hypot(q[0] - p[0], q[2] - p[2]) < APART
                   for a in range(i - 1, i + 2) for b in range(j - 1, j + 2) for q in grid.get((a, b), ()))

    def add(foot, tip):
        poles.append([*foot, *tip])
        grid.setdefault((int(foot[0] // APART), int(foot[2] // APART)), []).append(foot)

    for k, spots in enumerate(line):
        arms = np.flatnonzero(right[k] <= ARM)
        pairs = np.flatnonzero(np.isfinite(right[k] + left[k]))
        if len(arms):
            s = arms[0]
            if crowded(foot[k, s]):
                continue
            x, y, z, tx, tz = spots[s]
            add(foot[k, s], (x + tz * 0.65, y + TOP, z - tx * 0.65))
            count["arm"] += 1
        elif len(pairs):
            s = pairs[0]
            if crowded(foot[k, s]) or crowded(across[k, s]):
                continue
            top = spots[s, 1] + TOP
            add(foot[k, s], (across[k, s, 0], top, across[k, s, 2]))
            add(across[k, s], (across[k, s, 0], top, across[k, s, 2]))
            count["cable"] += 1
        else:
            count["none"] += 1
    (WORLD / "traffic/trolley_poles.bin").write_bytes(np.array(poles, "<f4").tobytes())
    print("trolley poles", len(poles), count)


if __name__ == "__main__":
    move()
    stand()
