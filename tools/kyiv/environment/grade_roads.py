"""Seat the road ribbons, traffic, parked cars, trees and street props on the released ground. Run from the project root, last:

python tools/kyiv/environment/grade_roads.py

The generators sample raw elevations at points up to 45 m apart, while the tiles draw flat 30 m triangles, leveled river
banks and road ribbons. Vehicles interpolate between those points, so they float over every dip and over bridges that are
not modeled. This reads the surfaces back from the released files, adds points where the grade bends and keeps the
decks of the modeled bridges with their approaches. Ribbons that miss the drawn terrain, around the center tile and on
leveled banks, are laid on it first, together with their markings. Trees and props have the same raw elevations and are
moved up or down in place, then roadside.py clears the carriageways of posts. It can be repeated.
"""

from concurrent.futures import ProcessPoolExecutor
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np
import shapely as sh

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[1])]
from bridge_decks import align_bridge_decks, asphalt
from build import CENTER, HALF, SIZE
from verify import decode

WORLD = Path(__file__).resolve().parents[3] / "public/world"
LANE = np.dtype([("start", "<u4"), ("end", "<u4"), ("first", "<u4"), ("count", "<u2"), ("length", "<u2"), ("kind", "u1"),
                 ("speed", "u1"), ("flags", "u1"), ("index", "u1"), ("mid", "<f4", 2)])
ROUTE = np.dtype([("first", "<u4"), ("count", "<u2"), ("stops", "<u2", 2), ("number", "<u2"), ("mode", "u1"), ("pad", "u1", 3),
                  ("length", "<f4"), ("box", "<f4", 4)])
CAR = np.dtype([("at", "<f4", 3), ("yaw", "<u2"), ("pitch", "i1"), ("roll", "i1"), ("kind", "u1"), ("rest", "u1", 3)])
STREET_MODES = (0, 1, 2, 3)  # trams keep their own track grade
STREETS = ("khreshchatyk", "vasylkivska_south", "hrushevskoho_podil")  # rebuilt carriageways that replace those of the tiles
RIDE = 0.03  # wheels above the asphalt
STEP, BEND = 3.0, 0.04  # metres between samples, and the largest error left between two points
LONGEST_APPROACH = 60.0  # metres that a lane may run above the street behind the end of a deck


def heights(triangles, points):
    """Highest surface at every (x, z), NaN beside it."""
    out = np.full(len(points), -np.inf)
    a, b, c = triangles.transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    flat = np.abs(n[:, 1]) > 1e-4
    a, n = a[flat], n[flat]
    p, t = sh.STRtree(sh.polygons(triangles[flat][:, :, [0, 2]])).query(sh.points(points), predicate="intersects")
    np.maximum.at(out, p, a[t, 1] - ((points[p] - a[t][:, [0, 2]]) * n[t][:, [0, 2]]).sum(1) / n[t, 1])
    return np.where(np.isinf(out), np.nan, out)


def tile(job):
    key, points = job
    path = WORLD / f"kyiv_{key}_visual.glb"
    if not path.exists():
        return np.full((2, len(points)), np.nan)
    layers = [(name, v[f]) for name, v, f in decode(path)]
    ground = [t for name, t in layers if name.startswith(("Kyiv_Terrain", "terrain", "park", "water"))]
    roads = [t for name, t in layers if name.startswith(("road", "Kyiv_roads_"))]
    if key in ("center", "grid_0_0", "grid_0_1", "grid_0_-1"):
        roads += [v[f] for name in STREETS for node, v, f in decode(WORLD / f"kyiv_{name}_collider.glb") if "terrain" in node]
    return np.array([heights(np.concatenate(q), points) if q else np.full(len(points), np.nan) for q in (ground, roads)])


def surface(points):
    """Terrain and road heights under every (x, z)."""
    i, j = (np.floor((points.T + HALF) / SIZE)).astype(int)
    keys = np.where(sh.contains_xy(CENTER, *points.T), "center", [f"grid_{a}_{b}" for a, b in zip(i, j)])
    names, inverse = np.unique(keys, return_inverse=True)
    order = [np.flatnonzero(inverse == k) for k in range(len(names))]
    out = np.full((2, len(points)), np.nan)
    with ProcessPoolExecutor(8) as pool:
        for ids, found in zip(order, pool.map(tile, [(k, points[q]) for k, q in zip(names, order)])):
            out[:, ids] = found
    return out


def drape():
    """Lay the ribbons of the grid tiles on the terrain below them, and the markings on the ribbons."""
    from khreshchatyk import rewrite

    paths = sorted(WORLD.glob("kyiv_grid_*_visual.glb"))
    with ProcessPoolExecutor(8) as pool:
        ribbons = {p: q for p, q in zip(paths, pool.map(ribbon, paths, chunksize=8)) if q is not None}
    ground = surface(np.concatenate([v[:, [0, 2]] for v, _ in ribbons.values()]))[0]
    for (path, (points, faces)), below in zip(ribbons.items(), np.split(ground, np.cumsum([len(v) for v, _ in ribbons.values()])[:-1])):
        low = np.where(np.isnan(below), points[:, 1], below + 0.2)
        if (np.abs(low - points[:, 1]) > 0.25).sum() < 0.002 * len(points):
            continue  # single corners past the tile edge
        points[:, 1] = low

        def seat(name, p, f, colors):
            if name == "road":
                return points, faces, None
            if name == "street_paint":
                y = heights(points[faces], p[:, [0, 2]])
                return np.column_stack((p[:, 0], np.where(np.isnan(y), p[:, 1], y + 0.035), p[:, 2])), f, colors

        rewrite(path, seat, 21)
        details = path.with_name(path.name.replace("kyiv_", "kyiv_streets_"))
        if details.exists():
            rewrite(details, seat, 21)
        print("ribbons laid", path.stem)


def ribbon(path):
    return next(((v, f) for name, v, f in decode(path) if name == "road"), None)


def densify(line):
    """Samples every few metres along a polyline, and which of them are its own points."""
    parts, own = [], []
    for a, b in zip(line, line[1:]):
        n = max(1, math.ceil(math.dist(a, b) / STEP))
        parts.append(a + (b - a) * (np.arange(n) / n)[:, None])
        own.extend([True] + [False] * (n - 1))
    return np.vstack([*parts, line[-1:]]), np.array(own + [True])


def base_grade(old, ground, road):
    """The road, or the ground lifted like the rest of the road where a lane leaves the ribbon."""
    lift = road - ground
    y = np.where(np.isnan(road), ground + (np.nanmedian(lift) if (~np.isnan(lift)).any() else 0), road) + RIDE
    known = ~np.isnan(y)
    if not known.any():
        return old
    # Beyond the drawn map a line keeps its height, so both ends of a loop still meet.
    at = np.arange(len(y))
    return old + np.interp(at, at[known], (y - old)[known], left=0, right=0)


def deck_samples(old, own, deck, reach):
    """Deck heights on the spans that the line really crosses on top, not on those it passes under."""
    out = np.full(len(deck), np.nan)
    over = ~np.isnan(deck)
    edges = np.flatnonzero(np.diff(np.r_[False, over, False]))
    for a, b in edges.reshape(-1, 2):
        if (own[a:b] & (np.abs(old[a:b] - deck[a:b]) < reach)).any():
            out[a:b] = deck[a:b]
    return out


def thin(line, own):
    """Drop added samples that lie on the grade between their neighbours."""
    keep = own.copy()
    stack = list(zip(np.flatnonzero(own)[:-1], np.flatnonzero(own)[1:]))
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        t = np.arange(1, b - a) / (b - a)
        error = np.abs(line[a + 1 : b, 1] - line[a, 1] - (line[b, 1] - line[a, 1]) * t)
        k = int(error.argmax())
        if error[k] > BEND:
            keep[a + 1 + k] = True
            stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return line[keep]


def grade(lines, ends, decks):
    """New (x, y, z) polylines, and which line ends had to leave a deck. ends holds the joint ids of every line, or None."""
    dense = [densify(q) for q in lines]
    points = np.concatenate([q for q, _ in dense])
    ground, road = surface(points[:, [0, 2]])
    deck = heights(decks, points[:, [0, 2]])
    cuts = np.cumsum([len(q) for q, _ in dense])[:-1]
    base, spans, joints = [], [], {}
    for (q, own), g, r, d, pair in zip(dense, *(np.split(v, cuts) for v in (ground, road, deck)), ends):
        base.append(base_grade(q[:, 1], g, r))
        spans.append(deck_samples(q[:, 1], own, d, 0.3 if pair else 1))  # a bus route can end on an abutment
        for joint, y in zip(pair or (), (spans[-1][0], spans[-1][-1])):
            if not np.isnan(y):
                joints[joint] = y
    out = [np.column_stack((q[:, 0], y, q[:, 2])) for (q, _), y in zip(dense, base)]
    # An approach can run over several lanes, so its height is handed on from joint to joint.
    todo = [k for k, (span, pair) in enumerate(zip(spans, ends)) if not np.isnan(span).all() or joints.keys() & set(pair or ())]
    for _ in range(12):
        reached = {}
        for k in todo:
            span = [None if np.isnan(v) else v for v in spans[k]]
            if ends[k]:
                span[0], span[-1] = (joints.get(j, v) for j, v in zip(ends[k], (span[0], span[-1])))
            route = list(zip(out[k][:, 0].tolist(), base[k].tolist(), out[k][:, 2].tolist()))
            align_bridge_decks(route, span, allow_isolated=True)
            out[k][:, 1] = np.where(np.isnan(spans[k]), np.maximum([y for _, y, _ in route], base[k]), spans[k] + 0.05)
            for joint, at in zip(ends[k] or (), (0, -1)):
                if joint not in joints and out[k][at, 1] > base[k][at] + 0.1:
                    reached[joint] = max(reached.get(joint, -math.inf), out[k][at, 1] - 0.05)
        if not reached:
            break
        joints.update(reached)
        todo = [k for k, pair in enumerate(ends) if pair and joints.keys() & set(pair)]
    # The model of a bridge can lack a ramp. Its lane then stays on the street below and no longer meets the deck.
    cuts = []
    for k, (q, low, span) in enumerate(zip(out, base, spans)):
        if ends[k] and STEP * ((q[:, 1] - low > 2) & np.isnan(span)).sum() > LONGEST_APPROACH:
            cuts.append((k, "start" if q[0, 1] - low[0] > q[-1, 1] - low[-1] else "end"))
            q[:, 1] = low
    return [thin(q, own) for q, (_, own) in zip(out, dense)], cuts


def pack(records, lines):
    records["count"] = [len(q) for q in lines]
    records["first"] = np.cumsum([0, *records["count"][:-1]])
    return records.tobytes() + np.concatenate(lines).astype("<f4").tobytes()


def slices(records, raw, start):
    points = np.frombuffer(raw, "<f4", offset=start, count=3 * int(records["count"].sum())).reshape(-1, 3).astype(float)
    return [points[r["first"] : r["first"] + r["count"]] for r in records]


def drive(decks):
    path = WORLD / "traffic/manifest.json"
    doc = json.loads(path.read_text())
    files = [WORLD / f"traffic/road_{t['id']}.bin" for t in doc["tiles"]]
    raws = [f.read_bytes() for f in files]
    tables = [np.frombuffer(raw, LANE, struct.unpack_from("<I", raw, 16)[0], 32).copy() for raw in raws]
    lines = [q for raw, t in zip(raws, tables) for q in slices(t, raw, 32 + t.nbytes)]
    graded, cuts = grade(lines, [(int(r["start"]), int(r["end"])) for t in tables for r in t], decks)
    records = [(t, i) for t in tables for i in range(len(t))]
    for k, side in cuts:
        table, i = records[k]
        table[side][i] = ~table[side][i]
        print("ramp without a model cut from its deck at", graded[k][0 if side == "start" else -1].round())
    graded = iter(graded)
    for entry, file, raw, table in zip(doc["tiles"], files, raws, tables):
        head = bytearray(raw[:32])
        body = b""
        if len(table):
            body = pack(table, [next(graded) for _ in table])
        count = int(table["count"].sum())
        struct.pack_into("<I", head, 20, count)
        file.write_bytes(head + body)
        entry.update(pointCount=count, bytes=32 + len(body))
    doc.update(totalPoints=sum(t["pointCount"] for t in doc["tiles"]), totalBytes=sum(t["bytes"] for t in doc["tiles"]))
    path.write_text(json.dumps(doc, indent=2) + "\n")
    print("lane points", sum(map(len, lines)), "to", doc["totalPoints"])


def ride(decks):
    path = WORLD / "traffic/transit_routes.bin"
    raw = path.read_bytes()
    count, points, stops = struct.unpack_from("<III", raw, 8)
    table = np.frombuffer(raw, ROUTE, count, 32).copy()
    lines = slices(table, raw, 32 + table.nbytes)
    buses = np.flatnonzero(np.isin(table["mode"], STREET_MODES))
    for k, line in zip(buses, grade([lines[k] for k in buses], [None] * len(buses), decks)[0]):
        lines[k] = line
    head = bytearray(raw[:32])
    struct.pack_into("<I", head, 12, sum(map(len, lines)))
    path.write_bytes(head + pack(table, lines) + raw[len(raw) - 4 * stops :])
    path = WORLD / "traffic/transit_manifest.json"
    doc = json.loads(path.read_text())
    doc.update(pointCount=sum(map(len, lines)), bytes=(WORLD / "traffic/transit_routes.bin").stat().st_size)
    path.write_text(json.dumps(doc, indent=2) + "\n")
    print("transit points", points, "to", doc["pointCount"])


def park():
    from generate_parking import MAX_TILT_RAD, VEHICLE_DIMS

    files = sorted((WORLD / "environment").glob("parked_*.bin"))
    raws = [bytearray(f.read_bytes()) for f in files]
    tables = []
    for raw in raws:
        cells, count = struct.unpack_from("<H", raw, 6)[0] ** 2, struct.unpack_from("<I", raw, 16)[0]
        tables.append(np.frombuffer(raw, CAR, count, 32 + 8 * cells))
    cars = np.concatenate(tables)
    yaw = cars["yaw"] / 65535 * math.tau
    length, width = np.array(VEHICLE_DIMS)[cars["kind"]].T * 0.42
    ahead, right = np.column_stack((-np.sin(yaw), -np.cos(yaw))), np.column_stack((np.cos(yaw), -np.sin(yaw)))
    at = cars["at"][:, [0, 2]].astype(float)
    spots = [at, at + ahead * length[:, None], at - ahead * length[:, None], at + right * width[:, None], at - right * width[:, None]]
    ground, road = surface(np.concatenate(spots))
    # Same pose as generate_parking.terrain_pose, on the drawn surface.
    y, front, back, off, near = np.fmax(ground, road).reshape(5, -1)
    seat = np.minimum(y, (front + back + off + near) / 4 + 0.02) - 0.02
    known = ~np.isnan(seat)
    tilt = lambda rise, run: np.clip(np.round(np.arctan2(rise, 2 * run) / MAX_TILT_RAD * 127), -127, 127)
    moved = known & (np.abs(cars["at"][:, 1] - seat) > 0.05)
    cars["at"][moved, 1] = seat[moved]
    cars["pitch"][moved], cars["roll"][moved] = tilt(front - back, length)[moved], tilt(near - off, width)[moved]
    start = 0
    for file, raw, table in zip(files, raws, tables):
        table[:] = cars[start : start + len(table)]
        start += len(table)
        file.write_bytes(raw)
    print("parked cars moved", int(moved.sum()), "of", len(cars))


def plant():
    from generate_street_props import P_ZEBRA

    # Record sizes behind the cell directory, and how deep the generators sink each layer: trees, ground cover, forest clusters.
    layouts = {"props": (8, [(16, 0.0)]), "veg": (24, [(20, 0.16), (16, 0.04), (16, 0.5)])}
    files, raws, tables, sinks, zebras = [], [], [], [], []
    for prefix, (cell, layers) in layouts.items():
        for file in sorted((WORLD / "environment").glob(f"{prefix}_*.bin")):
            raw = bytearray(file.read_bytes())
            files.append(file)
            raws.append(raw)
            start = 32 + cell * struct.unpack_from("<H", raw, 6)[0] ** 2
            for (size, sink), count in zip(layers, struct.unpack_from("<III", raw, 16)):
                table = np.frombuffer(raw, [("at", "<f4", 3), ("kind", "u1"), ("rest", "u1", size - 13)], count, start)
                tables.append(table["at"])
                sinks.append(np.full(count, sink))
                zebras.append((table["kind"] == P_ZEBRA) & (prefix == "props"))
                start += size * count
    at = np.concatenate(tables).astype(float)
    zebra = np.concatenate(zebras)
    ground, road = surface(at[:, [0, 2]])
    # StreetPropRenderer expects crossings 0.2 m above the terrain, where the ribbons of the grid tiles lie.
    y = np.where(zebra, ground + 0.2, np.fmax(ground, road)) - np.concatenate(sinks)
    # The center was sampled from its drawn terrain, and its rebuilt streets have kerbs and beds that are not read here.
    center = sh.contains_xy(CENTER, at[:, 0], at[:, 2])
    moved = np.abs(y - at[:, 1]) > np.where(center, 0.25, 0.05)
    at[moved, 1] = y[moved]
    for table, new in zip(tables, np.split(at[:, 1], np.cumsum([len(t) for t in tables])[:-1])):
        table[:, 1] = new
    for file, raw in zip(files, raws):
        file.write_bytes(raw)
    print("trees and props moved", int(moved.sum()), "of", len(at))


if __name__ == "__main__":
    chunks = json.loads((WORLD / "manifest.json").read_text())["chunks"]
    decks = np.concatenate([t for c in chunks if c.get("surfaceTag") == "bridge"
                            for t in asphalt(WORLD.parent / c["details"][0]["url"].lstrip("/"))])
    drape()
    drive(decks)
    ride(decks)
    park()
    plant()
    import roadside

    roadside.move()
    roadside.stand()
