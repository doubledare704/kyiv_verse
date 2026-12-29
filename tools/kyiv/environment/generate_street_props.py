"""Generate deterministic Kyiv street furniture binary files (KPRP v1) across all 249 tiles.

Reads:
  - ~/Desktop/kyiv_map/osm_cache/kyiv_props.jsonl (from extract_props.py)
  - ~/Desktop/kyiv_map/osm_cache/kyiv_env.jsonl (roads, parks, water, rails, districts)
  - ~/Desktop/kyiv_map/osm_cache/kyiv-all.jsonl (OSM + Microsoft building footprints)
  - ~/Desktop/kyiv_map/blosm_cache/terrain/N50E030.hgt.gz
  - public/world/kyiv_center_visual.glb & public/world/manifest.json & survey.json

Writes:
  - public/world/environment/props_<tileId>.bin (compact KPRP v1 binary per tile)
  - public/world/environment/props_manifest.json
"""

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import struct
import sys
import zlib

import shapely as sh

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

KPRP_MAGIC = 0x5052504B  # "KPRP"
KPRP_VERSION = 1

# Kind indices matching tools/kyiv/blender/generate_props.py PROP_SPECS order
P_LAMP_HIST = 0
P_LAMP_AVE1 = 1
P_LAMP_AVE2 = 2
P_LAMP_PARK = 3
P_LAMP_RES = 4
P_TRAFFIC_LIGHT = 5
P_SIGN_CROSS = 6
P_SIGN_PRIO = 7
P_SIGN_SPEED = 8
P_SIGN_ONEWAY = 9
P_BOLLARD = 10
P_GUARDRAIL = 11
P_ZEBRA = 12
P_BUS_GLASS = 13
P_BUS_METAL = 14
P_METRO = 15
P_BENCH = 16
P_TRASH = 17
P_RECYCLE = 18
P_BIKE = 19
P_KIOSK = 20
P_PLANTER = 21
P_UTILITY = 22
P_CAFE = 23
P_PLAYGROUND = 24

PROP_NAMES = [
    "lamp_historic", "lamp_avenue_single", "lamp_avenue_double", "lamp_park", "lamp_residential",
    "traffic_light", "sign_crossing", "sign_priority", "sign_speed", "sign_oneway",
    "bollard", "guardrail", "zebra_crossing", "bus_stop_glass", "bus_stop_metal",
    "metro_pavilion", "bench_park", "trash_bin", "recycling_bin", "bike_rack",
    "kiosk", "planter", "utility_box", "cafe_umbrella", "playground",
    "lamp_khreshchatyk",  # placed by tools/kyiv/khreshchatyk.py
]
P_LAMP_KHRESHCHATYK = 25
LAMP_KINDS = {P_LAMP_HIST, P_LAMP_AVE1, P_LAMP_AVE2, P_LAMP_PARK, P_LAMP_RES, P_LAMP_KHRESHCHATYK}

# Priority Kyiv Metro station coords from docs/kyiv-environment-references.md (game x, z)
PRIORITY_METRO_STATIONS = [
    (-210, -560), (-205, -390), (-212, -25), (-115, 675), (-165, 550),
    (520, -25), (-550, -2140), (30, -1620), (-230, 1280), (-820, -6100), (7700, 5280),
]


def seed_for(x: float, z: float, salt: int = 0) -> int:
    return zlib.crc32(f"{x:.2f},{z:.2f},{salt}".encode()) & 0xFFFFFFFF


def yaw_to_q8(yaw_rad: float) -> int:
    u = (yaw_rad % math.tau) / math.tau
    return max(0, min(255, int(round(u * 255.0))))


def write_kprp(path: Path, origin_x: int, origin_z: int, cells_props):
    cell_count = CELL_GRID * CELL_GRID
    props_all = []
    lamps_total = 0
    directory = bytearray()

    for ci in range(cell_count):
        off = len(props_all)
        lst = cells_props[ci]
        props_all.extend(lst)
        for rec in lst:
            if rec[3] in LAMP_KINDS:
                lamps_total += 1
        directory.extend(struct.pack("<II", off, len(lst)))

    buf = bytearray()
    buf.extend(struct.pack(
        "<IHHiiIIII",
        KPRP_MAGIC, KPRP_VERSION, CELL_GRID,
        int(origin_x), int(origin_z),
        len(props_all), lamps_total, 0, 0,
    ))
    buf.extend(directory)
    for rec in props_all:
        buf.extend(struct.pack("<fffBBBB", *rec))

    path.write_bytes(buf)
    return len(buf), len(props_all), lamps_total


def main():
    props_jsonl = CACHE / "kyiv_props.jsonl"
    env_jsonl = CACHE / "kyiv_env.jsonl"
    all_jsonl = CACHE / "kyiv-all.jsonl"
    if not props_jsonl.exists():
        print(f"Missing {props_jsonl}; run extract_props.py first.", file=sys.stderr)
        sys.exit(1)

    print("Loading terrain sampler...", flush=True)
    terrain = TerrainSampler(HGT, CENTER_VISUAL)

    manifest = json.loads(WORLD_MANIFEST.read_text())
    tile_boxes = {}
    for c in manifest["chunks"]:
        if c["id"] == "center":
            tile_boxes["center"] = (-HALF, -HALF, HALF, HALF)
        elif c["id"].startswith("grid_"):
            parts = c["id"].split("_")
            ti, tj = int(parts[1]), int(parts[2])
            ox, oz = ti * SIZE - HALF, tj * SIZE - HALF
            tile_boxes[c["id"]] = (ox, oz, ox + SIZE, oz + SIZE)

    # Landmark exclusions (non-bridge AABBs + bridge polylines)
    landmark_excl = []
    for c in manifest["chunks"]:
        if c["id"].startswith("landmark_") and c.get("surfaceTag") != "bridge":
            b = c["bounds"]
            landmark_excl.append(sh.box(b["min"]["x"] - 1.5, b["min"]["z"] - 1.5, b["max"]["x"] + 1.5, b["max"]["z"] + 1.5))
    if SURVEY_JSON.exists():
        sdoc = json.loads(SURVEY_JSON.read_text())
        for info in sdoc.values():
            if not isinstance(info, dict):
                continue
            for coords in (info.get("lines") or {}).values():
                if isinstance(coords, list) and len(coords) >= 2:
                    landmark_excl.append(sh.LineString(coords).buffer(20))

    print("Loading OSM street props...", flush=True)
    props_by_tile = defaultdict(list)
    with props_jsonl.open() as f:
        for line in f:
            kind, x, z, tags = json.loads(line)
            ti = int((x + HALF) // SIZE)
            tj = int((z + HALF) // SIZE)
            tid = "center" if (ti == 0 and tj == 0) else f"grid_{ti}_{tj}"
            if tid in tile_boxes:
                props_by_tile[tid].append((kind, x, z, tags))

    # Inject priority metro stations if missing
    for mx, mz in PRIORITY_METRO_STATIONS:
        ti = int((mx + HALF) // SIZE)
        tj = int((mz + HALF) // SIZE)
        tid = "center" if (ti == 0 and tj == 0) else f"grid_{ti}_{tj}"
        if tid in tile_boxes:
            props_by_tile[tid].append(("subway_entrance", float(mx), float(mz), {"priority": "1"}))

    print("Loading roads, parks, water, rails, districts...", flush=True)
    districts_name, districts_poly = [], []
    parks, waters, roads, rails = [], [], [], []
    with env_jsonl.open() as f:
        for line in f:
            kind, tags, hex_wkb = json.loads(line)
            geom = sh.from_wkb(hex_wkb)
            if kind == "district":
                nm = tags.get("name", "")
                if nm.endswith(" район"):
                    districts_name.append(nm.split()[0])
                    districts_poly.append(geom)
            elif kind in ("veg_park", "veg_garden", "veg_nature_reserve"):
                parks.append(geom)
            elif kind == "water":
                waters.append(geom)
            elif kind == "road":
                roads.append((geom, road_half_width(tags), tags.get("highway", ""), tags.get("name", "")))
            elif kind == "rail":
                rails.append(geom)

    print("Loading buildings for exclusion...", flush=True)
    buildings = []
    with all_jsonl.open() as f:
        for line in f:
            if not line.startswith('["building"'):
                continue
            _, _, hex_wkb = json.loads(line)
            buildings.append(sh.from_wkb(hex_wkb))

    d_idx = sh.STRtree(districts_poly) if districts_poly else None
    bld_idx = sh.STRtree(buildings)
    water_idx = sh.STRtree(waters)
    road_idx = sh.STRtree([r[0] for r in roads])
    rail_idx = sh.STRtree(rails)
    park_idx = sh.STRtree(parks)
    lm_idx = sh.STRtree(landmark_excl)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("props_*.bin"):
        old.unlink()

    kind_totals = Counter()
    manifest_tiles = []
    grand_props = 0
    grand_lamps = 0
    grand_bytes = 0

    for idx_t, (tid, (ox, oz, mx, mz)) in enumerate(sorted(tile_boxes.items())):
        if idx_t % 25 == 0:
            print(f"Generating props tile {idx_t + 1}/{len(tile_boxes)}: {tid}", flush=True)

        tile_box = sh.box(ox, oz, mx, mz)
        excl_blds = [buildings[i].buffer(0.6) for i in bld_idx.query(tile_box)]
        excl_waters = [waters[i] for i in water_idx.query(tile_box)]
        excl_rails = [rails[i].buffer(2.2) for i in rail_idx.query(tile_box)]
        excl_lms = [landmark_excl[i] for i in lm_idx.query(tile_box)]
        excl_all = excl_blds + excl_waters + excl_rails + excl_lms
        local_excl_idx = sh.STRtree(excl_all) if excl_all else None

        local_roads = [roads[i] for i in road_idx.query(tile_box)]
        local_road_geoms = [r[0] for r in local_roads]
        local_road_idx = sh.STRtree(local_road_geoms) if local_road_geoms else None

        local_parks = [parks[i] for i in park_idx.query(tile_box)]
        local_park_idx = sh.STRtree(local_parks) if local_parks else None

        dname = ""
        if d_idx is not None:
            hits = d_idx.query(sh.Point(ox + HALF, oz + HALF), predicate="within")
            if len(hits):
                dname = districts_name[int(hits[0])]
        dn = dname.lower()
        is_historic = ("печер" in dn) or ("поділ" in dn) or ("шевченк" in dn)

        def is_blocked(x: float, z: float) -> bool:
            if local_excl_idx is None:
                return False
            return len(local_excl_idx.query(sh.Point(x, z), predicate="intersects")) > 0

        def in_park(x: float, z: float) -> bool:
            if local_park_idx is None:
                return False
            return len(local_park_idx.query(sh.Point(x, z), predicate="intersects")) > 0

        def nearest_road_info(x: float, z: float):
            """Return (yaw_facing_road, hw_class, half_width, dist_to_centerline) or None."""
            if local_road_idx is None:
                return None
            pt = sh.Point(x, z)
            ni = local_road_idx.nearest(pt)
            geom, hw, hw_class, _ = local_roads[int(ni)]
            dist = geom.distance(pt)
            if dist > 45.0:
                return None
            s = geom.project(pt)
            p_on = geom.interpolate(s)
            dx = p_on.x - x
            dz = p_on.y - z
            # Game forward is -Z, rotated by yaw around Y: forward = (-sin(yaw), -cos(yaw))
            yaw = math.atan2(-dx, -dz) if math.hypot(dx, dz) > 0.2 else 0.0
            return (yaw, hw_class, hw, dist)

        # Deduplication spatial hashes per category
        occ_lamp: set[tuple[int, int]] = set()
        occ_metro: set[tuple[int, int]] = set()
        occ_stop: set[tuple[int, int]] = set()
        occ_cross: set[tuple[int, int]] = set()
        occ_sig: set[tuple[int, int]] = set()
        occ_small: set[tuple[int, int]] = set()

        cells_props = [[] for _ in range(CELL_GRID * CELL_GRID)]

        def cell_of(x: float, z: float) -> int:
            cx = max(0, min(CELL_GRID - 1, int((x - ox) // CELL_SIZE)))
            cz = max(0, min(CELL_GRID - 1, int((z - oz) // CELL_SIZE)))
            return cz * CELL_GRID + cx

        def add_prop(x: float, z: float, kind: int, yaw: float, scale: float = 1.0, on_road: bool = False):
            if not (ox <= x < mx and oz <= z < mz):
                return False
            if is_blocked(x, z):
                return False
            # Road ribbons are lifted +0.20 m above terrain in build.py
            y = terrain.height(x, z) + (0.20 if on_road else 0.0)
            sd = seed_for(x, z, kind + 71)
            sc_q = max(0, min(255, int(round(((scale - 0.6) / 0.8) * 255))))
            cv = sd & 0xFF
            cells_props[cell_of(x, z)].append((x, y, z, kind, yaw_to_q8(yaw), sc_q, cv))
            kind_totals[PROP_NAMES[kind]] += 1
            return True

        def free(occ: set, x: float, z: float, cell_m: float) -> bool:
            key = (int(x // cell_m), int(z // cell_m))
            if key in occ:
                return False
            occ.add(key)
            return True

        # 1. Place mapped OSM street props
        for pkind, x, z, tags in props_by_tile.get(tid, ()):
            if pkind == "street_lamp":
                if not free(occ_lamp, x, z, 18.0):
                    continue
                ri = nearest_road_info(x, z)
                yaw = ri[0] if ri else 0.0
                hw_cls = ri[1] if ri else "residential"
                if in_park(x, z):
                    kind = P_LAMP_PARK
                elif (-380 <= x <= 220 and -720 <= z <= 420) or (is_historic and hw_cls in ("pedestrian", "living_street", "tertiary", "secondary")):
                    kind = P_LAMP_HIST
                elif hw_cls in ("trunk", "primary"):
                    kind = P_LAMP_AVE2 if (ri and ri[3] < 2.2) else P_LAMP_AVE1
                elif hw_cls == "secondary":
                    kind = P_LAMP_AVE1
                else:
                    kind = P_LAMP_RES
                add_prop(x, z, kind, yaw, 1.0)

            elif pkind == "traffic_signals":
                if not free(occ_sig, x, z, 12.0):
                    continue
                ri = nearest_road_info(x, z)
                add_prop(x, z, P_TRAFFIC_LIGHT, ri[0] if ri else 0.0, 1.0)

            elif pkind == "crossing":
                if not free(occ_cross, x, z, 12.0):
                    continue
                ri = nearest_road_info(x, z)
                yaw = ri[0] if ri else 0.0
                add_prop(x, z, P_ZEBRA, yaw, 1.0, on_road=True)
                # Offset crossing sign to curb side
                hw = ri[2] if ri else 4.0
                sx = x + math.sin(yaw) * (hw + 1.2)
                sz = z + math.cos(yaw) * (hw + 1.2)
                add_prop(sx, sz, P_SIGN_CROSS, yaw + math.pi * 0.5, 1.0)

            elif pkind == "traffic_sign":
                if not free(occ_sig, x, z, 12.0):
                    continue
                ri = nearest_road_info(x, z)
                yaw = ri[0] if ri else 0.0
                sd = seed_for(x, z, 3) % 3
                kind = (P_SIGN_PRIO, P_SIGN_SPEED, P_SIGN_ONEWAY)[sd]
                add_prop(x, z, kind, yaw, 1.0)

            elif pkind == "transit_stop":
                if not free(occ_stop, x, z, 18.0):
                    continue
                ri = nearest_road_info(x, z)
                yaw = ri[0] if ri else 0.0
                is_modern = is_historic or ("оболон" in dn) or ("дарниц" in dn) or tags.get("shelter") == "yes"
                kind = P_BUS_GLASS if (is_modern or (seed_for(x, z, 4) % 10 < 6)) else P_BUS_METAL
                add_prop(x, z, kind, yaw, 1.0)

            elif pkind == "subway_entrance":
                if not free(occ_metro, x, z, 20.0):
                    continue
                ri = nearest_road_info(x, z)
                add_prop(x, z, P_METRO, ri[0] if ri else 0.0, 1.0)

            elif pkind == "bench":
                if not free(occ_small, x, z, 5.0):
                    continue
                ri = nearest_road_info(x, z)
                add_prop(x, z, P_BENCH, (ri[0] if ri else 0.0), 1.0)

            elif pkind == "waste_basket":
                if not free(occ_small, x, z, 6.0):
                    continue
                add_prop(x, z, P_TRASH, 0.0, 1.0)

            elif pkind == "recycling":
                if not free(occ_small, x, z, 10.0):
                    continue
                ri = nearest_road_info(x, z)
                add_prop(x, z, P_RECYCLE, ri[0] if ri else 0.0, 1.0)

            elif pkind == "bicycle_parking":
                if not free(occ_small, x, z, 10.0):
                    continue
                ri = nearest_road_info(x, z)
                add_prop(x, z, P_BIKE, ri[0] if ri else 0.0, 1.0)

            elif pkind == "kiosk":
                if not free(occ_stop, x, z, 12.0):
                    continue
                ri = nearest_road_info(x, z)
                add_prop(x, z, P_KIOSK, ri[0] if ri else 0.0, 1.0)

            elif pkind == "cafe":
                if not free(occ_small, x, z, 8.0):
                    continue
                add_prop(x, z, P_CAFE, (seed_for(x, z, 9) % 100) * 0.0628, 1.0)

            elif pkind == "playground":
                if not free(occ_stop, x, z, 18.0):
                    continue
                add_prop(x, z, P_PLAYGROUND, (seed_for(x, z, 10) % 100) * 0.0628, 1.0)

        # 2. Supplement unmapped major avenues with street lamps & occasional urban accents
        for geom, hw, hw_cls, rname in local_roads:
            if hw_cls not in ("trunk", "primary", "secondary"):
                continue
            length = geom.length
            if length < 45:
                continue
            spacing = 36.0
            n_steps = min(28, int(length // spacing))
            for k in range(n_steps):
                dist_along = (k + 0.5) * spacing
                if dist_along >= length:
                    break
                pt = geom.interpolate(dist_along)
                p2 = geom.interpolate(min(length, dist_along + 2.0))
                tx, tz = p2.x - pt.x, p2.y - pt.y
                tlen = math.hypot(tx, tz)
                if tlen < 0.1:
                    continue
                nx, nz = -tz / tlen, tx / tlen
                side = 1.0 if (k % 2 == 0) else -1.0
                px, pz = pt.x + nx * side * (hw + 1.8), pt.y + nz * side * (hw + 1.8)
                yaw = math.atan2(nx * side, nz * side)
                # Only supplement if no mapped lamp already sits nearby
                if free(occ_lamp, px, pz, 28.0):
                    kind = P_LAMP_HIST if ("хрещатик" in rname.lower() or (-380 <= px <= 220 and -720 <= pz <= 420)) else (
                        P_LAMP_AVE1 if hw_cls in ("trunk", "primary", "secondary") else P_LAMP_RES
                    )
                    add_prop(px, pz, kind, yaw, 1.0)
                    # Occasional planter / bollard / utility box along central avenues
                    sd = seed_for(px, pz, 44) % 100
                    if sd < 10 and is_historic:
                        add_prop(px - nx * side * 0.6, pz - nz * side * 0.6, P_PLANTER, yaw, 1.0)
                    elif sd < 14 and is_historic:
                        add_prop(px + tx / tlen * 2.2, pz + tz / tlen * 2.2, P_BOLLARD, yaw, 1.0)
                    elif sd == 99:
                        add_prop(px + nx * side * 0.9, pz + nz * side * 0.9, P_UTILITY, yaw, 1.0)

        out_file = OUT_DIR / f"props_{tid}.bin"
        nbytes, np_cnt, nl_cnt = write_kprp(out_file, ox, oz, cells_props)
        grand_props += np_cnt
        grand_lamps += nl_cnt
        grand_bytes += nbytes
        manifest_tiles.append({
            "id": tid,
            "minX": ox,
            "minZ": oz,
            "maxX": mx,
            "maxZ": mz,
            "url": f"/world/environment/props_{tid}.bin",
            "bytes": nbytes,
            "propCount": np_cnt,
            "lampCount": nl_cnt,
        })

    pm = {
        "version": KPRP_VERSION,
        "tileSize": SIZE,
        "cellGrid": CELL_GRID,
        "cellSize": CELL_SIZE,
        "totalProps": grand_props,
        "totalLamps": grand_lamps,
        "totalBytes": grand_bytes,
        "kindCounts": dict(kind_totals.most_common()),
        "tiles": manifest_tiles,
    }
    (OUT_DIR / "props_manifest.json").write_text(json.dumps(pm, indent=2) + "\n")
    print(f"DONE: {len(manifest_tiles)} tiles, props={grand_props:,}, lamps={grand_lamps:,}, totalMB={grand_bytes / 1e6:.2f}", flush=True)
    print("Top kinds:", kind_totals.most_common(12), flush=True)


if __name__ == "__main__":
    main()
