"""Generate deterministic Kyiv parked vehicle binary files (KPRK v1) across all 249 tiles.

Reads:
  - ~/Desktop/kyiv_map/osm_cache/kyiv_env.jsonl (parking polygons, roads, water, rails)
  - ~/Desktop/kyiv_map/osm_cache/kyiv-all.jsonl (OSM + Microsoft building footprints)
  - ~/Desktop/kyiv_map/osm_cache/kyiv_props.jsonl (crossings, transit stops for clearance)
  - ~/Desktop/kyiv_map/blosm_cache/terrain/N50E030.hgt.gz
  - public/world/kyiv_center_visual.glb & public/world/manifest.json & survey.json

Writes:
  - public/world/environment/parked_<tileId>.bin (compact KPRK v1 binary per tile)
  - public/world/environment/parked_manifest.json
"""

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import struct
import sys
import zlib

import shapely as sh
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).parent))
from generate_vegetation import (
    CACHE,
    CELL_GRID,
    CELL_SIZE,
    CENTER_VISUAL,
    HALF,
    HGT,
    OUT_DIR,
    SIZE,
    SURVEY_JSON,
    WORLD_MANIFEST,
    TerrainSampler,
    road_half_width,
)

KPRK_MAGIC = 0x4B52504B  # "KPRK"
KPRK_VERSION = 1

VEHICLE_NAMES = [
    "hatchback",
    "sedan",
    "wagon",
    "crossover",
    "suv",
    "compact_old",
    "sedan_old",
    "taxi",
    "van_small",
    "van_large",
]

# Weights summing to 1.0 (matches catalog.json)
VEHICLE_WEIGHTS = [0.20, 0.21, 0.10, 0.16, 0.08, 0.06, 0.05, 0.04, 0.06, 0.04]
CUM_WEIGHTS = []
_acc = 0.0
for _w in VEHICLE_WEIGHTS:
    _acc += _w
    CUM_WEIGHTS.append(_acc)

# Typical vehicle dimensions (length, width) for terrain pitch/roll sampling
VEHICLE_DIMS = [
    (4.15, 1.78),
    (4.65, 1.82),
    (4.72, 1.82),
    (4.48, 1.85),
    (4.88, 1.96),
    (4.10, 1.68),
    (4.45, 1.72),
    (4.55, 1.80),
    (4.40, 1.84),
    (5.75, 2.02),
]

CURB_ROADS = {
    "residential",
    "unclassified",
    "living_street",
    "service",
    "tertiary",
    "secondary",
}

MAX_TILT_RAD = 0.35


def pick_kind(rng: random.Random, allow_large_van: bool = True) -> int:
    u = rng.random()
    for idx, cw in enumerate(CUM_WEIGHTS):
        if u <= cw:
            if idx == 9 and not allow_large_van:
                return 8
            return idx
    return 0


def quant_yaw(yaw_rad: float) -> int:
    u = (yaw_rad % math.tau) / math.tau
    return max(0, min(65535, int(round(u * 65535.0))))


def quant_tilt(angle_rad: float) -> int:
    clamped = max(-MAX_TILT_RAD, min(MAX_TILT_RAD, angle_rad))
    return max(-127, min(127, int(round((clamped / MAX_TILT_RAD) * 127.0))))


def terrain_pose(terrain: TerrainSampler, x: float, z: float, yaw: float, kind: int):
    L, W = VEHICLE_DIMS[kind]
    hl = L * 0.42
    hw = W * 0.42
    # In game Y-up coords with glTF forward = -Z, rotating by yaw around +Y:
    # forward = (-sin(yaw), -cos(yaw)), right = (cos(yaw), -sin(yaw))
    fx = -math.sin(yaw)
    fz = -math.cos(yaw)
    rx = math.cos(yaw)
    rz = -math.sin(yaw)

    yc = terrain.height(x, z)
    yf = terrain.height(x + fx * hl, z + fz * hl)
    yb = terrain.height(x - fx * hl, z - fz * hl)
    yr = terrain.height(x + rx * hw, z + rz * hw)
    yl = terrain.height(x - rx * hw, z - rz * hw)

    # Positive pitch tilts nose (-Z) up around +X; positive roll tilts right (+X) down around +Z
    pitch = math.atan2(yf - yb, 2.0 * hl)
    roll = math.atan2(yl - yr, 2.0 * hw)
    # Seat tires gently so wheels never hover on convex crests
    y = min(yc, (yf + yb + yr + yl) * 0.25 + 0.02) - 0.02
    return y, pitch, roll


def seed_for(x: float, z: float, salt: int = 0) -> int:
    return zlib.crc32(f"{x:.2f},{z:.2f},{salt}".encode()) & 0xFFFFFFFF


class SpatialHash2D:
    """Fast 4 m spatial grid preventing overlapping parked vehicles."""

    def __init__(self, cell: float = 4.0):
        self.cell = cell
        self.inv = 1.0 / cell
        self.buckets: dict[tuple[int, int], list[tuple[float, float, float]]] = defaultdict(list)

    def can_place(self, x: float, z: float, radius: float) -> bool:
        bx = int(math.floor(x * self.inv))
        bz = int(math.floor(z * self.inv))
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for px, pz, pr in self.buckets.get((bx + dx, bz + dz), ()):
                    min_d = radius + pr
                    ddx = x - px
                    ddz = z - pz
                    if ddx * ddx + ddz * ddz < min_d * min_d:
                        return False
        return True

    def add(self, x: float, z: float, radius: float):
        bx = int(math.floor(x * self.inv))
        bz = int(math.floor(z * self.inv))
        self.buckets[(bx, bz)].append((x, z, radius))


def write_kprk(path: Path, origin_x: int, origin_z: int, cells_vehicles, lot_count: int, curb_count: int):
    cell_count = CELL_GRID * CELL_GRID
    all_records = []
    directory = bytearray()

    for ci in range(cell_count):
        off = len(all_records)
        lst = cells_vehicles[ci]
        all_records.extend(lst)
        directory.extend(struct.pack("<II", off, len(lst)))

    buf = bytearray()
    buf.extend(
        struct.pack(
            "<IHHiiIIII",
            KPRK_MAGIC,
            KPRK_VERSION,
            CELL_GRID,
            int(origin_x),
            int(origin_z),
            len(all_records),
            lot_count,
            curb_count,
            0,
        )
    )
    buf.extend(directory)
    for rec in all_records:
        buf.extend(struct.pack("<fffHbbBBBB", *rec))

    path.write_bytes(buf)
    return len(buf), len(all_records)


def tile_for_point(x: float, z: float, tile_boxes: dict):
    c = tile_boxes.get("center")
    if c and c[0] <= x <= c[2] and c[1] <= z <= c[3]:
        return "center"
    i = math.floor((x + HALF) / SIZE)
    j = math.floor((z + HALF) / SIZE)
    tid = f"grid_{i}_{j}"
    return tid if tid in tile_boxes else None


def cell_index_for(x: float, z: float, ox: float, oz: float) -> int:
    cx = max(0, min(CELL_GRID - 1, int((x - ox) / CELL_SIZE)))
    cz = max(0, min(CELL_GRID - 1, int((z - oz) / CELL_SIZE)))
    return cz * CELL_GRID + cx


def main():
    env_jsonl = CACHE / "kyiv_env.jsonl"
    all_jsonl = CACHE / "kyiv-all.jsonl"
    props_jsonl = CACHE / "kyiv_props.jsonl"

    print("Loading terrain sampler...", flush=True)
    terrain = TerrainSampler(HGT, CENTER_VISUAL)

    manifest = json.loads(WORLD_MANIFEST.read_text())
    tile_boxes = {}
    for c in manifest["chunks"]:
        if c["id"] == "center":
            tile_boxes["center"] = (-HALF, -HALF, HALF, HALF)
        elif c["id"].startswith("grid_"):
            _, si, sj = c["id"].split("_")
            i, j = int(si), int(sj)
            ox = i * SIZE - HALF
            oz = j * SIZE - HALF
            tile_boxes[c["id"]] = (ox, oz, ox + SIZE, oz + SIZE)

    print(f"Loaded {len(tile_boxes)} world tiles.", flush=True)

    # Collect exclusions (buildings, landmarks, bridges, water, crossings, transit stops)
    excl_polys = []
    # Modeled landmarks (skip bridges, handled via survey.json polyline buffers)
    for c in manifest["chunks"]:
        if c["id"].startswith("landmark_") and c.get("surfaceTag") != "bridge":
            b = c["bounds"]
            excl_polys.append(
                sh.box(
                    b["min"]["x"] - 3.0,
                    b["min"]["z"] - 3.0,
                    b["max"]["x"] + 3.0,
                    b["max"]["z"] + 3.0,
                )
            )

    if SURVEY_JSON.exists():
        sdoc = json.loads(SURVEY_JSON.read_text())
        for info in sdoc.values():
            if not isinstance(info, dict):
                continue
            for coords in (info.get("lines") or {}).values():
                if isinstance(coords, list) and len(coords) >= 2:
                    excl_polys.append(sh.LineString(coords).buffer(22.0))

    print("Reading buildings...", flush=True)
    with all_jsonl.open() as fh:
        for line in fh:
            row = json.loads(line)
            wkb = row[-1] if isinstance(row, list) and len(row) >= 2 else None
            if not isinstance(wkb, str):
                continue
            try:
                g = sh.from_wkb(wkb)
                if not g.is_empty:
                    excl_polys.append(g.buffer(1.2))
            except Exception:
                continue

    print("Reading crossings & transit stops...", flush=True)
    clearance_pts = []
    if props_jsonl.exists():
        with props_jsonl.open() as fh:
            for line in fh:
                kind, x, z, _tags = json.loads(line)
                if kind == "crossing":
                    clearance_pts.append((float(x), float(z), 10.0))
                elif kind == "transit_stop":
                    clearance_pts.append((float(x), float(z), 12.0))

    print("Reading parking polygons, water, rails & roads...", flush=True)
    parking_polys = []
    roads_by_tile: dict[str, list] = defaultdict(list)

    with env_jsonl.open() as fh:
        for line in fh:
            kind, tags, wkb = json.loads(line)
            if kind == "water":
                try:
                    g = sh.from_wkb(wkb)
                    if not g.is_empty:
                        excl_polys.append(g.buffer(2.0))
                except Exception:
                    continue
            elif kind == "rail":
                try:
                    g = sh.from_wkb(wkb)
                    if not g.is_empty:
                        excl_polys.append(g.buffer(4.5))
                except Exception:
                    continue
            elif kind == "parking":
                pt = tags.get("parking", "")
                if pt in ("underground", "multi-storey", "sheds", "garage_boxes"):
                    continue
                try:
                    g = sh.from_wkb(wkb)
                    if g.is_empty or g.area < 28.0:
                        continue
                    parking_polys.append(g)
                except Exception:
                    continue
            elif kind == "road":
                hw = tags.get("highway", "")
                if hw not in CURB_ROADS:
                    continue
                if tags.get("bridge") == "yes":
                    continue
                try:
                    g = sh.from_wkb(wkb)
                    if g.is_empty or g.length < 18.0:
                        continue
                    # Assign to tile of midpoint for fast local lookup
                    mid = g.interpolate(0.5, normalized=True)
                    tid = tile_for_point(mid.x, mid.y, tile_boxes)
                    if tid:
                        roads_by_tile[tid].append((hw, tags, g))
                except Exception:
                    continue

    print(
        f"Indexing {len(excl_polys)} exclusion shapes, {len(clearance_pts)} crossing/stop clearances, "
        f"{len(parking_polys)} parking polygons...",
        flush=True,
    )
    excl_tree = STRtree(excl_polys)
    clear_geoms = [sh.Point(cx, cz) for cx, cz, _ in clearance_pts]
    clear_radii = [r for _, _, r in clearance_pts]
    clear_tree = STRtree(clear_geoms) if clear_geoms else None

    def is_blocked(x: float, z: float, check_clearances: bool = True) -> bool:
        pt = sh.Point(x, z)
        hits = excl_tree.query(pt, predicate="intersects")
        if len(hits) > 0:
            return True
        if check_clearances and clear_tree is not None:
            buf = pt.buffer(12.0)
            for idx in clear_tree.query(buf):
                cx, cz, cr = clearance_pts[idx]
                if (x - cx) ** 2 + (z - cz) ** 2 < cr * cr:
                    return True
        return False

    tile_cells: dict[str, list[list[tuple]]] = {
        tid: [[] for _ in range(CELL_GRID * CELL_GRID)] for tid in tile_boxes
    }
    tile_hash: dict[str, SpatialHash2D] = {tid: SpatialHash2D(4.5) for tid in tile_boxes}
    tile_lot_counts: Counter[str] = Counter()
    tile_curb_counts: Counter[str] = Counter()
    kind_counts: Counter[str] = Counter()

    # 1. Surface parking lots (perpendicular stalls in double-loaded bays)
    print("Placing parking lot vehicles...", flush=True)
    lot_placed = 0
    for poly in parking_polys:
        rep = poly.representative_point()
        tid = tile_for_point(rep.x, rep.y, tile_boxes)
        if not tid:
            continue
        rng = random.Random(seed_for(rep.x, rep.y, 401))
        area = poly.area
        # Cap giant polygons (airports/depots) for performance and visual sanity
        if area > 40000:
            continue
        # Shrink slightly to stay clear of curbs/walls
        inner = poly.buffer(-1.8)
        if inner.is_empty:
            continue

        mrr = poly.minimum_rotated_rectangle
        if mrr.geom_type != "Polygon":
            continue
        coords = list(mrr.exterior.coords)
        if len(coords) < 4:
            continue
        p0, p1, p2 = coords[0], coords[1], coords[2]
        e0x, e0z = p1[0] - p0[0], p1[1] - p0[1]
        e1x, e1z = p2[0] - p1[0], p2[1] - p1[1]
        len0 = math.hypot(e0x, e0z)
        len1 = math.hypot(e1x, e1z)
        if len0 < 5.0 or len1 < 4.5:
            continue
        # Align stall rows along the longer edge
        if len0 >= len1:
            ux, uz = e0x / len0, e0z / len0
            vx, vz = e1x / len1, e1z / len1
            row_len, depth_len = len0, len1
        else:
            ux, uz = e1x / len1, e1z / len1
            vx, vz = e0x / len0, e0z / len0
            row_len, depth_len = len1, len0

        # Ensure right-handed frame
        stall_w = 2.75
        # Alternating rows separated by driving aisle (5.6 m)
        row_offsets = []
        v = 2.8
        pair = 0
        while v < depth_len - 2.2:
            row_offsets.append(v)
            pair += 1
            v += 5.4 if pair % 2 == 1 else 10.6
        if not row_offsets:
            row_offsets.append(depth_len * 0.5)

        occupancy = rng.uniform(0.55, 0.75)
        ox, oz, _, _ = tile_boxes[tid]
        shash = tile_hash[tid]
        cells = tile_cells[tid]

        # Car nose faces perpendicular to row axis (+v or -v)
        base_yaw = math.atan2(-vx, -vz)
        for ri, vo in enumerate(row_offsets):
            u = 1.6
            while u < row_len - 1.4:
                if rng.random() <= occupancy:
                    px = p0[0] + ux * u + vx * vo + rng.uniform(-0.12, 0.12)
                    pz = p0[1] + uz * u + vz * vo + rng.uniform(-0.12, 0.12)
                    if inner.contains(sh.Point(px, pz)) and not is_blocked(px, pz):
                        if shash.can_place(px, pz, 2.35):
                            yaw = base_yaw + (math.pi if (ri % 2 == 1 and rng.random() < 0.75) else 0.0)
                            if rng.random() < 0.35:
                                yaw += math.pi
                            yaw += rng.uniform(-0.04, 0.04)
                            kind = pick_kind(rng, allow_large_van=False)
                            color_idx = 15 if kind == 7 else rng.randint(0, 14)
                            flags = 1 if rng.random() < 0.03 else 0
                            py, pitch, roll = terrain_pose(terrain, px, pz, yaw, kind)
                            t_id = tile_for_point(px, pz, tile_boxes)
                            if t_id == tid:
                                ci = cell_index_for(px, pz, ox, oz)
                                cells[ci].append((
                                    px, py, pz,
                                    quant_yaw(yaw), quant_tilt(pitch), quant_tilt(roll),
                                    kind, color_idx, flags, 0,
                                ))
                                shash.add(px, pz, 2.35)
                                tile_lot_counts[tid] += 1
                                kind_counts[VEHICLE_NAMES[kind]] += 1
                                lot_placed += 1
                u += stall_w

    print(f"Placed {lot_placed} parking lot vehicles.", flush=True)

    # 2. Curbside parallel parking along suitable urban roads
    print("Placing curbside parallel parked vehicles...", flush=True)
    curb_placed = 0
    for tid, roads in roads_by_tile.items():
        ox, oz, _, _ = tile_boxes[tid]
        shash = tile_hash[tid]
        cells = tile_cells[tid]
        is_center = tid == "center"

        for hw, tags, geom in roads:
            half_w = road_half_width(tags)
            if half_w < 2.6:
                continue
            # Curb offset keeps parked car outside center lane
            offset_dist = max(1.9, half_w - 1.15)
            occ = (
                0.42 if hw in ("residential", "living_street") and is_center else
                0.34 if hw in ("residential", "living_street") else
                0.28 if hw in ("unclassified", "service") else
                0.22
            )
            step = 7.4 if hw in ("residential", "living_street") else 9.8
            sides = (-1.0, 1.0) if half_w >= 4.0 else (1.0,)

            length = geom.length
            s = 8.0
            while s < length - 8.0:
                rng = random.Random(seed_for(geom.interpolate(s).x, geom.interpolate(s).y, 409))
                for side in sides:
                    if rng.random() > occ:
                        continue
                    p = geom.interpolate(s + rng.uniform(-0.8, 0.8))
                    p2 = geom.interpolate(min(length, s + 2.0))
                    tx = p2.x - p.x
                    tz = p2.y - p.y
                    tlen = math.hypot(tx, tz)
                    if tlen < 0.01:
                        continue
                    tx /= tlen
                    tz /= tlen
                    # Perpendicular right vector
                    nx, nz = -tz, tx
                    px = p.x + nx * side * offset_dist
                    pz = p.y + nz * side * offset_dist
                    if not (ox <= px <= ox + SIZE and oz <= pz <= oz + SIZE):
                        continue
                    if is_blocked(px, pz):
                        continue
                    if not shash.can_place(px, pz, 2.55):
                        continue

                    # Parallel to road direction, right-hand facing
                    dir_sign = 1.0 if side > 0 else -1.0
                    yaw = math.atan2(-tx * dir_sign, -tz * dir_sign) + rng.uniform(-0.03, 0.03)
                    kind = pick_kind(rng, allow_large_van=(hw in ("tertiary", "secondary", "unclassified")))
                    color_idx = 15 if kind == 7 else rng.randint(0, 14)
                    flags = 1 if rng.random() < 0.03 else 0
                    py, pitch, roll = terrain_pose(terrain, px, pz, yaw, kind)
                    ci = cell_index_for(px, pz, ox, oz)
                    cells[ci].append((
                        px, py, pz,
                        quant_yaw(yaw), quant_tilt(pitch), quant_tilt(roll),
                        kind, color_idx, flags, 0,
                    ))
                    shash.add(px, pz, 2.55)
                    tile_curb_counts[tid] += 1
                    kind_counts[VEHICLE_NAMES[kind]] += 1
                    curb_placed += 1
                s += step

    print(f"Placed {curb_placed} curbside parked vehicles.", flush=True)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_tiles = []
    total_vehicles = 0
    total_lots = 0
    total_curbs = 0
    total_bytes = 0

    for tid in sorted(tile_boxes.keys()):
        ox, oz, mx, mz = tile_boxes[tid]
        out_path = OUT_DIR / f"parked_{tid}.bin"
        lc = tile_lot_counts[tid]
        cc = tile_curb_counts[tid]
        nbytes, vcount = write_kprk(out_path, ox, oz, tile_cells[tid], lc, cc)
        total_vehicles += vcount
        total_lots += lc
        total_curbs += cc
        total_bytes += nbytes
        manifest_tiles.append({
            "id": tid,
            "minX": ox,
            "minZ": oz,
            "maxX": mx,
            "maxZ": mz,
            "url": f"/world/environment/parked_{tid}.bin",
            "bytes": nbytes,
            "vehicleCount": vcount,
            "lotCount": lc,
            "curbCount": cc,
        })

    parked_manifest = {
        "version": KPRK_VERSION,
        "tileSize": SIZE,
        "cellGrid": CELL_GRID,
        "cellSize": CELL_SIZE,
        "totalVehicles": total_vehicles,
        "totalLotVehicles": total_lots,
        "totalCurbVehicles": total_curbs,
        "totalBytes": total_bytes,
        "kindCounts": dict(sorted(kind_counts.items(), key=lambda kv: -kv[1])),
        "tiles": manifest_tiles,
    }
    (OUT_DIR / "parked_manifest.json").write_text(json.dumps(parked_manifest, indent=2) + "\n")

    print(
        f"Wrote {len(manifest_tiles)} parked_*.bin tiles: {total_vehicles:,} vehicles "
        f"({total_lots:,} lot, {total_curbs:,} curb), {total_bytes / (1024 * 1024):.2f} MB",
        flush=True,
    )
    for k, v in parked_manifest["kindCounts"].items():
        print(f"  {k:14s}: {v:,}", flush=True)


if __name__ == "__main__":
    main()
