"""Extract Kyiv public transport corridors (trams, buses, trolleybuses, marshrutkas)
into compact KTRN v1 binary format (public/world/traffic/transit_routes.bin).

Reads:
  - ~/Desktop/kyiv_map/osm_cache/kyiv-ukraine.osm.pbf (via C++ osmium FileProcessor)
  - ~/Desktop/kyiv_map/osm_cache/kyiv_props.jsonl (cached transit_stop points)
  - ~/Desktop/kyiv_map/blosm_cache/terrain/N50E030.hgt.gz
  - public/world/kyiv_center_visual.glb & tools/kyiv/landmarks/survey.json
  - public/world/manifest.json & landmark bridge LOD0 carriageways

Writes:
  - public/world/traffic/transit_routes.bin (KTRN v1)
  - public/world/traffic/transit_manifest.json
"""

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import struct
import sys

import osmium as osm
from pyproj import Proj
import shapely as sh

sys.path.insert(0, str(Path(__file__).parent))
from bridge_decks import BridgeDeckSampler, align_bridge_decks
from generate_vegetation import (
    CACHE,
    CENTER_VISUAL,
    HGT,
    SURVEY_JSON,
    WORLD_MANIFEST,
    TerrainSampler,
)

REPO = Path(__file__).resolve().parents[3]
PBF_PATH = CACHE / "kyiv-ukraine.osm.pbf"
PROPS_JSONL = CACHE / "kyiv_props.jsonl"
OUT_DIR = REPO / "public/world/traffic"

KTRN_MAGIC = 0x4E52544B  # "KTRN" little-endian
KTRN_VERSION = 1

MODE_BUS = 0
MODE_BUS_ARTIC = 1
MODE_TROLLEY = 2
MODE_MARSHRUTKA = 3
MODE_TRAM_CLASSIC = 4
MODE_TRAM_MODERN = 5

MODE_NAMES = [
    "bus_city",
    "bus_articulated",
    "trolleybus",
    "marshrutka",
    "tram_classic",
    "tram_modern",
]

MIN_LON, MAX_LON = 30.20, 30.86
MIN_LAT, MAX_LAT = 50.18, 50.62

PROJECT = Proj(
    "+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273"
)


def world_xz(lon: float, lat: float) -> tuple[float, float]:
    x, north = PROJECT(lon, lat)
    return float(x), float(-north)


def parse_route_num(ref: str | None, fallback: int) -> int:
    if not ref:
        return fallback
    m = re.search(r"(\d+)", ref)
    return min(65535, int(m.group(1))) if m else fallback


def simplify_and_subdivide(pts: list[tuple[float, float]], tol: float = 1.2, max_seg: float = 50.0):
    if len(pts) <= 2:
        out = list(pts)
    else:
        out = [pts[0]]
        for i in range(1, len(pts) - 1):
            px, pz = out[-1]
            ax, az = pts[i]
            nx, nz = pts[i + 1]
            dx, dz = nx - px, nz - pz
            seg_len = math.hypot(dx, dz)
            if seg_len < 1e-4:
                continue
            dist = abs((ax - px) * dz - (az - pz) * dx) / seg_len
            if dist >= tol or math.hypot(ax - px, az - pz) >= max_seg * 0.85:
                out.append((ax, az))
        out.append(pts[-1])

    final = [out[0]]
    for i in range(1, len(out)):
        x0, z0 = out[i - 1]
        x1, z1 = out[i]
        d = math.hypot(x1 - x0, z1 - z0)
        if d > max_seg:
            n = int(math.ceil(d / max_seg))
            for k in range(1, n):
                t = k / n
                final.append((x0 + (x1 - x0) * t, z0 + (z1 - z0) * t))
        final.append((x1, z1))
    return final


def stitch_ways(ways: list[list[tuple[float, float]]], max_gap: float = 18.0) -> list[list[tuple[float, float]]]:
    """Greedily stitch adjacent polylines into longer continuous transit corridors."""
    remaining = [list(w) for w in ways if len(w) >= 2]
    chains: list[list[tuple[float, float]]] = []
    gap_sq = max_gap * max_gap

    while remaining:
        chain = remaining.pop()
        changed = True
        while changed:
            changed = False
            cx, cz = chain[-1]
            best_i = -1
            best_d = gap_sq
            best_rev = False
            for i, w in enumerate(remaining):
                d0 = (w[0][0] - cx) ** 2 + (w[0][1] - cz) ** 2
                if d0 < best_d:
                    best_d = d0
                    best_i = i
                    best_rev = False
                d1 = (w[-1][0] - cx) ** 2 + (w[-1][1] - cz) ** 2
                if d1 < best_d:
                    best_d = d1
                    best_i = i
                    best_rev = True
            if best_i >= 0:
                w = remaining.pop(best_i)
                if best_rev:
                    w.reverse()
                chain.extend(w[1:] if best_d < 4.0 else w)
                changed = True
                continue
        chains.append(chain)
    return chains


def align_electric_routes(routes, points, bridges):
    """Interpolate the released street surfaces offline, retaining bridge decks."""
    sys.path.insert(0, str(REPO / "tools/kyiv"))
    from streets import CENTER, HALF, SIZE, surfaces

    world = REPO / "public/world"
    by_tile = defaultdict(list)
    for start, count, _, _, _, mode, *_ in routes:
        if mode not in (MODE_TROLLEY, MODE_TRAM_CLASSIC, MODE_TRAM_MODERN):
            continue
        for i in range(start, start + count):
            x, y, z = points[i]
            point = sh.Point(x, z)
            key = f"grid_{math.floor((x + HALF) / SIZE)}_{math.floor((z + HALF) / SIZE)}"
            if CENTER.covers(point):
                key = "center"
            by_tile[key].append((i, mode))

    for key, indices in by_tile.items():
        if not (world / f"kyiv_{key}_visual.glb").exists():
            continue
        ground, roads, _, _ = surfaces(world, key)
        for i, mode in indices:
            x, y, z = points[i]
            road = roads.height((x, z))
            base = road if road is not None else ground.height((x, z))
            if base is None:
                continue
            if bridges is not None and bridges.contains(sh.Point(x, z)):
                base = max(base, y)
            points[i] = (x, base + (0.02 if mode == MODE_TROLLEY else 0.105), z)


def project_tram_stops(line, tree, half_length):
    """Use the closest track stop in each cluster, never a nearby bus shelter."""
    candidates = []
    for idx in tree.query(line, predicate="dwithin", distance=8.0):
        point = tree.geometries[idx]
        d = line.project(point)
        # At termini align the leading end of the tram with the stop node.
        centre = max(half_length, min(d, line.length - half_length))
        candidates.append((line.distance(point), float(centre)))
    chosen = []
    for _, d in sorted(candidates):
        if all(abs(d - other) >= 60 for other in chosen):
            chosen.append(d)
    return sorted(chosen)


def main():
    if not PBF_PATH.exists():
        print(f"Missing {PBF_PATH}", file=sys.stderr)
        sys.exit(1)

    print("Loading terrain sampler & bridge corridors...", flush=True)
    terrain = TerrainSampler(HGT, CENTER_VISUAL)
    decks = BridgeDeckSampler(WORLD_MANIFEST, SURVEY_JSON)

    # 1. Load cached transit stop positions
    stops: list[tuple[float, float]] = []
    tram_stops = []
    if PROPS_JSONL.exists():
        with PROPS_JSONL.open() as fh:
            for line in fh:
                kind, x, z, tags = json.loads(line)
                if kind == "transit_stop":
                    stops.append((float(x), float(z)))
                    if tags.get("railway") == "tram_stop":
                        tram_stops.append(sh.Point(x, z))
    stop_tree = sh.STRtree([sh.Point(sx, sz) for sx, sz in stops]) if stops else None
    tram_tree = sh.STRtree(tram_stops)
    print(f"Loaded {len(stops):,} cached transit stops.", flush=True)

    # 2. Pass 1: extract route relation way memberships (bus, trolleybus, tram)
    print("Scanning OSM transit relations...", flush=True)
    way_modes: dict[int, tuple[int, int]] = {}  # way_id -> (mode_int, route_num)
    rel_fp = (
        osm.FileProcessor(str(PBF_PATH))
        .with_filter(osm.filter.EntityFilter(osm.osm.RELATION))
        .with_filter(osm.filter.KeyFilter("route"))
    )
    rel_counts: Counter[str] = Counter()
    for obj in rel_fp:
        rt = obj.tags.get("route")
        if rt not in ("bus", "trolleybus", "tram"):
            continue
        ref = obj.tags.get("ref")
        rnum = parse_route_num(ref, 1)
        rel_counts[rt] += 1
        for m in obj.members:
            if m.type == "w" and m.role in ("", "forward", "backward"):
                # Prioritize tram > trolleybus > bus
                if rt == "tram":
                    way_modes[m.ref] = (MODE_TRAM_MODERN if rnum in (1, 3, 28, 33) else MODE_TRAM_CLASSIC, rnum)
                elif rt == "trolleybus" and m.ref not in way_modes:
                    way_modes[m.ref] = (MODE_TROLLEY, rnum)
                elif rt == "bus" and m.ref not in way_modes:
                    if rnum % 3 == 0:
                        way_modes[m.ref] = (MODE_MARSHRUTKA, rnum)
                    elif rnum % 5 == 0:
                        way_modes[m.ref] = (MODE_BUS_ARTIC, rnum)
                    else:
                        way_modes[m.ref] = (MODE_BUS, rnum)
    print(f"Relations found: {dict(rel_counts)}, tagged ways: {len(way_modes):,}", flush=True)

    # 3. Pass 2: collect coordinates for railway=tram, tagged transit ways, and major arterial fallbacks
    print("Collecting transit way geometries...", flush=True)
    by_group: dict[tuple[int, int], list[list[tuple[float, float]]]] = defaultdict(list)
    way_fp = (
        osm.FileProcessor(str(PBF_PATH))
        .with_locations("sparse_mem_array")
        .with_filter(osm.filter.EntityFilter(osm.osm.WAY))
        .with_filter(osm.filter.KeyFilter("railway", "highway"))
    )
    for obj in way_fp:
        if len(obj.nodes) < 2:
            continue
        tags = obj.tags
        is_tram = tags.get("railway") == "tram"
        assigned = way_modes.get(obj.id)
        if not is_tram and not assigned:
            continue
        if tags.get("tunnel") == "yes":
            continue

        pts: list[tuple[float, float]] = []
        in_bbox = False
        valid = True
        for n in obj.nodes:
            if not n.location.valid():
                valid = False
                break
            lon, lat = n.location.lon, n.location.lat
            if MIN_LON <= lon <= MAX_LON and MIN_LAT <= lat <= MAX_LAT:
                in_bbox = True
            pts.append(world_xz(lon, lat))
        if not valid or not in_bbox:
            continue

        if is_tram:
            mode, rnum = (assigned if assigned and assigned[0] in (MODE_TRAM_CLASSIC, MODE_TRAM_MODERN) else (MODE_TRAM_CLASSIC, 18))
            by_group[(mode, rnum)].append(pts)
        elif assigned:
            by_group[assigned].append(pts)

    # 4. Stitch into continuous corridors, elevate, snap stops, pack KTRN v1
    print("Stitching corridors and snapping stops...", flush=True)
    routes_meta = []
    all_points: list[tuple[float, float, float]] = []
    all_stops: list[float] = []
    mode_counts: Counter[str] = Counter()

    for (mode, rnum), ways in sorted(by_group.items()):
        chains = stitch_ways(ways, max_gap=20.0)
        min_len = 120.0 if mode in (MODE_TRAM_CLASSIC, MODE_TRAM_MODERN) else 320.0
        # Keep top few longest continuous chains per route/mode group
        scored = []
        for ch in chains:
            simp = simplify_and_subdivide(ch, tol=1.2, max_seg=50.0)
            if len(simp) < 2:
                continue
            length = sum(
                math.hypot(simp[i][0] - simp[i - 1][0], simp[i][1] - simp[i - 1][1])
                for i in range(1, len(simp))
            )
            if length >= min_len:
                scored.append((length, simp))
        scored.sort(key=lambda kv: -kv[0])

        for length, simp in scored[:6]:
            tram = mode in (MODE_TRAM_CLASSIC, MODE_TRAM_MODERN)
            if tram or mode == MODE_TROLLEY:
                # Keep bends and stop projections intact while following grade changes.
                simp = list(sh.segmentize(sh.LineString(simp), 6.0).coords)
            # Elevate points (bridge deck fallback >= 9.5 m over water)
            pts_3d: list[tuple[float, float, float]] = []
            for px, pz in simp:
                ty = terrain.height(px, pz)
                if decks.in_bridge_corridor(px, pz):
                    py = max(ty, 9.5) + 0.08
                else:
                    py = ty + 0.05
                pts_3d.append((px, py, pz))

            # Bounding box
            xs = [p[0] for p in pts_3d]
            zs = [p[2] for p in pts_3d]
            minx, maxx = min(xs), max(xs)
            minz, maxz = min(zs), max(zs)

            # Snap nearby transit stops along polyline with >= 140 m spacing
            route_stops: list[float] = []
            if tram:
                route_stops = project_tram_stops(
                    sh.LineString(simp), tram_tree, 7 if mode == MODE_TRAM_CLASSIC else 12
                )
            elif stop_tree is not None:
                line = sh.LineString([(p[0], p[2]) for p in pts_3d])
                candidates = stop_tree.query(line.buffer(22.0))
                dists = []
                for idx in candidates:
                    pt = sh.Point(stops[idx][0], stops[idx][1])
                    if line.distance(pt) <= 22.0:
                        d = float(line.project(pt))
                        if 40.0 <= d <= length - 40.0:
                            dists.append(d)
                dists.sort()
                for d in dists:
                    if not route_stops or d - route_stops[-1] >= 140.0:
                        route_stops.append(d)

            # Ensure long routes without OSM stop tags still stop periodically
            if not tram and not route_stops and length >= 450.0:
                d = 260.0
                while d < length - 120.0:
                    route_stops.append(d)
                    d += 340.0

            pt_off = len(all_points)
            all_points.extend(pts_3d)
            stop_off = len(all_stops)
            all_stops.extend(route_stops)

            routes_meta.append((
                pt_off,
                len(pts_3d),
                stop_off,
                len(route_stops),
                min(65535, rnum),
                mode,
                0,
                0,
                float(length),
                float(minx),
                float(minz),
                float(maxx),
                float(maxz),
            ))
            mode_counts[MODE_NAMES[mode]] += 1

    align_electric_routes(routes_meta, all_points, decks.corridor_union)
    for start, count, _, _, _, mode, *_ in routes_meta:
        if mode not in (MODE_TRAM_CLASSIC, MODE_TRAM_MODERN):
            route = all_points[start:start + count]
            align_bridge_decks(route, [decks.deck_height(x, z) for x, _, z in route], terrain=terrain)
            all_points[start:start + count] = route
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    buf = bytearray()
    buf.extend(
        struct.pack(
            "<IHHIIIIII",
            KTRN_MAGIC,
            KTRN_VERSION,
            0,
            len(routes_meta),
            len(all_points),
            len(all_stops),
            0,
            0,
            0,
        )
    )
    for rec in routes_meta:
        buf.extend(struct.pack("<IHHHHBBHfffff", *rec))
    for px, py, pz in all_points:
        buf.extend(struct.pack("<fff", px, py, pz))
    for sd in all_stops:
        buf.extend(struct.pack("<f", sd))

    bin_path = OUT_DIR / "transit_routes.bin"
    bin_path.write_bytes(buf)

    manifest = {
        "version": KTRN_VERSION,
        "url": "/world/traffic/transit_routes.bin",
        "bytes": len(buf),
        "routeCount": len(routes_meta),
        "pointCount": len(all_points),
        "stopCount": len(all_stops),
        "modeCounts": dict(sorted(mode_counts.items())),
    }
    (OUT_DIR / "transit_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    print(
        f"Wrote {bin_path}: {len(routes_meta):,} routes, {len(all_points):,} points, "
        f"{len(all_stops):,} stops, {len(buf) / (1024 * 1024):.2f} MB",
        flush=True,
    )
    for k, v in manifest["modeCounts"].items():
        print(f"  {k:18s}: {v:,}", flush=True)


if __name__ == "__main__":
    main()
