"""Generate offline routable Kyiv road graph (KRGD v1) across all 249 tiles.

Reads:
  - ~/Desktop/kyiv_map/osm_cache/kyiv-ukraine.osm.pbf (via C++ osmium FileProcessor)
  - ~/Desktop/kyiv_map/blosm_cache/terrain/N50E030.hgt.gz
  - public/world/kyiv_center_visual.glb & public/world/manifest.json
  - tools/kyiv/landmarks/survey.json (bridge deck corridors)
  - public/world/landmark_*_collider.glb (optional exact bridge deck height sampling)

Writes:
  - public/world/traffic/road_<tileId>.bin (compact KRGD v1 binary per tile)
  - public/world/traffic/manifest.json
"""

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import struct
import sys
import zlib

import numpy as np
import osmium as osm
from pyproj import Proj
import shapely as sh

sys.path.insert(0, str(Path(__file__).parent))
from generate_vegetation import (
    CACHE,
    CENTER_VISUAL,
    HALF,
    HGT,
    SIZE,
    SURVEY_JSON,
    WORLD_MANIFEST,
    TerrainSampler,
)

REPO = Path(__file__).resolve().parents[3]

KRGD_MAGIC = 0x4447524B  # "KRGD" little-endian
KRGD_VERSION = 1

PBF_PATH = CACHE / "kyiv-ukraine.osm.pbf"
OUT_DIR = REPO / "public/world/traffic"

MIN_LON, MAX_LON = 30.20, 30.86
MIN_LAT, MAX_LAT = 50.18, 50.62

PROJECT = Proj(
    "+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273"
)

ROAD_CLASSES = {
    "motorway": (0, 80),
    "motorway_link": (0, 60),
    "trunk": (1, 70),
    "trunk_link": (1, 50),
    "primary": (1, 60),
    "primary_link": (1, 45),
    "secondary": (2, 55),
    "secondary_link": (2, 40),
    "tertiary": (3, 50),
    "tertiary_link": (3, 35),
    "residential": (4, 35),
    "unclassified": (4, 35),
    "living_street": (5, 20),
}

FLAG_SIGNAL_END = 1 << 0
FLAG_PHASE_EW = 1 << 1
FLAG_BRIDGE = 1 << 2
FLAG_ROUNDABOUT = 1 << 3


def world_xz(lon: float, lat: float) -> tuple[float, float]:
    x, north = PROJECT(lon, lat)
    return float(x), float(-north)


def parse_maxspeed(val: str | None, default_kmh: int) -> int:
    if not val:
        return default_kmh
    m = re.match(r"^\s*(\d+)", val)
    if not m:
        return default_kmh
    spd = int(m.group(1))
    if "mph" in val.lower():
        spd = int(round(spd * 1.60934))
    return max(15, min(110, spd))


def parse_lanes(val: str | None) -> int:
    if not val:
        return 0
    m = re.match(r"^\s*(\d+)", val)
    return int(m.group(1)) if m else 0


def node_hash(osm_nid: int, lane_parity: int) -> int:
    return zlib.crc32(f"{osm_nid}:{lane_parity}".encode()) & 0xFFFFFFFF


def tile_for_point(x: float, z: float, tile_boxes: dict) -> str | None:
    c = tile_boxes.get("center")
    if c and c[0] <= x <= c[2] and c[1] <= z <= c[3]:
        return "center"
    i = math.floor((x + HALF) / SIZE)
    j = math.floor((z + HALF) / SIZE)
    tid = f"grid_{i}_{j}"
    return tid if tid in tile_boxes else None


def simplify_and_subdivide(pts: list[tuple[float, float]], tol: float = 0.8, max_seg: float = 45.0) -> list[tuple[float, float]]:
    if len(pts) <= 2:
        out = list(pts)
    else:
        # Lightweight iterative simplification keeping endpoints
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

    # Subdivide segments longer than max_seg so terrain/bridge elevation stays accurate
    final_pts = [out[0]]
    for i in range(1, len(out)):
        x0, z0 = out[i - 1]
        x1, z1 = out[i]
        d = math.hypot(x1 - x0, z1 - z0)
        if d > max_seg:
            n = int(math.ceil(d / max_seg))
            for k in range(1, n):
                t = k / n
                final_pts.append((x0 + (x1 - x0) * t, z0 + (z1 - z0) * t))
        final_pts.append((x1, z1))
    return final_pts


def offset_polyline(pts: list[tuple[float, float]], right_offset: float) -> list[tuple[float, float]]:
    if abs(right_offset) < 1e-4 or len(pts) < 2:
        return pts
    out = []
    n = len(pts)
    for i in range(n):
        if i == 0:
            tx, tz = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == n - 1:
            tx, tz = pts[n - 1][0] - pts[n - 2][0], pts[n - 1][1] - pts[n - 2][1]
        else:
            tx, tz = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        tlen = math.hypot(tx, tz)
        if tlen < 1e-5:
            out.append(pts[i])
            continue
        tx /= tlen
        tz /= tlen
        # Right-hand vector in Y-up (forward=(tx,0,tz), right = forward x up = (-tz, 0, tx))
        rx, rz = -tz, tx
        out.append((pts[i][0] + rx * right_offset, pts[i][1] + rz * right_offset))
    return out


class BridgeDeckSampler:
    """Samples exact deck height from bridge collider GLBs when available, with abutment fallback."""

    def __init__(self, manifest_chunks: list[dict], survey_path: Path):
        self.boxes: list[tuple[float, float, float, float, object]] = []
        self.corridors = []
        if survey_path.exists():
            sdoc = json.loads(survey_path.read_text())
            for info in sdoc.values():
                if not isinstance(info, dict):
                    continue
                for coords in (info.get("lines") or {}).values():
                    if isinstance(coords, list) and len(coords) >= 2:
                        self.corridors.append(sh.LineString(coords).buffer(24.0))
        self.corridor_union = sh.union_all(self.corridors) if self.corridors else None

        try:
            import trimesh
        except ImportError:
            return

        for c in manifest_chunks:
            if not c["id"].startswith("landmark_") or c.get("surfaceTag") != "bridge":
                continue
            col_url = c.get("colliderUrl")
            if not col_url:
                continue
            p = REPO / "public" / col_url.lstrip("/")
            if not p.exists():
                continue
            try:
                scene = trimesh.load(str(p), force="mesh")
                if scene is None or len(scene.vertices) == 0:
                    continue
                b = c["bounds"]
                self.boxes.append((
                    b["min"]["x"] - 4.0,
                    b["min"]["z"] - 4.0,
                    b["max"]["x"] + 4.0,
                    b["max"]["z"] + 4.0,
                    scene,
                ))
            except Exception:
                continue

    def in_bridge_corridor(self, x: float, z: float) -> bool:
        if self.corridor_union is None:
            return False
        return bool(self.corridor_union.contains(sh.Point(x, z)))

    def deck_height(self, x: float, z: float, min_y: float) -> float | None:
        for minx, minz, maxx, maxz, mesh in self.boxes:
            if minx <= x <= maxx and minz <= z <= maxz:
                try:
                    locs, _ri, _ti = mesh.ray.intersects_location(
                        ray_origins=np.array([[x, 180.0, z]], dtype=np.float64),
                        ray_directions=np.array([[0.0, -1.0, 0.0]], dtype=np.float64),
                        multiple_hits=True,
                    )
                    if len(locs) > 0:
                        # Choose highest hit within plausible deck height (< 48 m above datum)
                        valid = [float(loc[1]) for loc in locs if min_y <= loc[1] <= 48.0]
                        if valid:
                            return max(valid)
                except Exception:
                    continue
        return None


def main():
    if not PBF_PATH.exists():
        print(f"Missing {PBF_PATH}", file=sys.stderr)
        sys.exit(1)

    print("Loading terrain & bridge samplers...", flush=True)
    terrain = TerrainSampler(HGT, CENTER_VISUAL)
    manifest = json.loads(WORLD_MANIFEST.read_text())
    bridge_sampler = BridgeDeckSampler(manifest["chunks"], SURVEY_JSON)
    print(f"Loaded {len(bridge_sampler.boxes)} bridge collider meshes.", flush=True)

    tile_boxes = {}
    for c in manifest["chunks"]:
        if c["id"] == "center":
            tile_boxes["center"] = (-HALF, -HALF, HALF, HALF)
        elif c["id"].startswith("grid_"):
            _, si, sj = c["id"].split("_")
            i, j = int(si), int(sj)
            ox, oz = i * SIZE - HALF, j * SIZE - HALF
            tile_boxes[c["id"]] = (ox, oz, ox + SIZE, oz + SIZE)

    print("Reading Kyiv drivable roads & traffic signals from PBF...", flush=True)
    signal_nodes: set[int] = set()
    raw_ways: list[tuple[list[int], list[tuple[float, float]], int, int, int, bool, bool, bool, int]] = []
    # (nids, pts, road_class, speed_kmh, oneway_mode, is_bridge, is_roundabout, has_lanes_hint, lane_count)
    node_degree: Counter[int] = Counter()

    fp = (
        osm.FileProcessor(str(PBF_PATH))
        .with_locations("sparse_mem_array")
        .with_filter(osm.filter.EntityFilter(osm.osm.NODE | osm.osm.WAY))
        .with_filter(osm.filter.KeyFilter("highway"))
    )

    for obj in fp:
        tags = obj.tags
        hw = tags.get("highway")
        if obj.is_node():
            if hw == "traffic_signals" and obj.location.valid():
                lon, lat = obj.location.lon, obj.location.lat
                if MIN_LON <= lon <= MAX_LON and MIN_LAT <= lat <= MAX_LAT:
                    signal_nodes.add(obj.id)
            continue

        if not obj.is_way() or hw not in ROAD_CLASSES:
            continue
        if tags.get("tunnel") == "yes" or tags.get("area") == "yes":
            continue
        if tags.get("access") in ("no", "private") or tags.get("motor_vehicle") in ("no", "private"):
            continue
        if len(obj.nodes) < 2:
            continue

        nids: list[int] = []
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
            nids.append(n.ref)
            pts.append(world_xz(lon, lat))
        if not valid or not in_bbox:
            continue

        rc, def_spd = ROAD_CLASSES[hw]
        spd = parse_maxspeed(tags.get("maxspeed"), def_spd)
        is_roundabout = tags.get("junction") == "roundabout"
        oneway_tag = tags.get("oneway", "")
        if is_roundabout or oneway_tag in ("yes", "1", "true"):
            ow = 1
        elif oneway_tag == "-1":
            ow = -1
        else:
            ow = 0
        is_bridge = tags.get("bridge") == "yes"
        lane_count = parse_lanes(tags.get("lanes"))
        raw_ways.append((nids, pts, rc, spd, ow, is_bridge, is_roundabout, lane_count >= 2, lane_count))
        for nid in nids:
            node_degree[nid] += 1

    print(f"Extracted {len(raw_ways):,} drivable ways, {len(signal_nodes):,} signal nodes.", flush=True)

    # Split ways at junctions and signalized nodes into directed lanes
    tile_lanes: dict[str, list[tuple]] = {tid: [] for tid in tile_boxes}
    tile_points: dict[str, list[tuple[float, float, float]]] = {tid: [] for tid in tile_boxes}
    tile_signals: dict[str, int] = defaultdict(int)
    bridge_lane_count = 0
    signal_lane_count = 0
    class_counts: Counter[int] = Counter()

    def emit_lane(
        start_nid: int,
        end_nid: int,
        pts_2d: list[tuple[float, float]],
        rc: int,
        spd: int,
        is_bridge: bool,
        is_roundabout: bool,
        lane_idx: int,
        right_offset: float,
    ):
        nonlocal bridge_lane_count, signal_lane_count
        if len(pts_2d) < 2:
            return
        simp = simplify_and_subdivide(pts_2d, tol=0.8, max_seg=45.0)
        off_pts = offset_polyline(simp, right_offset)
        # Compute 2D length
        length = 0.0
        for i in range(1, len(off_pts)):
            length += math.hypot(off_pts[i][0] - off_pts[i - 1][0], off_pts[i][1] - off_pts[i - 1][1])
        # A short incoming link can be the only approach to a mapped signal.
        # Keep it for stop-line control, but never spawn traffic on these links.
        if length < (1.0 if end_nid in signal_nodes else 6.0):
            return

        mid_idx = len(off_pts) // 2
        mx, mz = off_pts[mid_idx]
        tid = tile_for_point(mx, mz, tile_boxes)
        if not tid:
            return

        # Elevate points (exact bridge deck raycast or smooth abutment interpolation on bridges)
        pts_3d: list[tuple[float, float, float]] = []
        any_bridge = is_bridge or bridge_sampler.in_bridge_corridor(mx, mz)
        if any_bridge:
            y0 = terrain.height(off_pts[0][0], off_pts[0][1])
            y1 = terrain.height(off_pts[-1][0], off_pts[-1][1])
            deck_y_start = bridge_sampler.deck_height(off_pts[0][0], off_pts[0][1], max(y0, 4.0))
            deck_y_end = bridge_sampler.deck_height(off_pts[-1][0], off_pts[-1][1], max(y1, 4.0))
            base0 = deck_y_start if deck_y_start is not None else max(y0, 9.5)
            base1 = deck_y_end if deck_y_end is not None else max(y1, 9.5)
            n = len(off_pts)
            for k, (px, pz) in enumerate(off_pts):
                ty = terrain.height(px, pz)
                dy = bridge_sampler.deck_height(px, pz, max(ty, 4.0))
                if dy is not None:
                    py = dy + 0.05
                else:
                    t = k / max(1, n - 1)
                    py = max(ty, base0 * (1.0 - t) + base1 * t) + 0.05
                pts_3d.append((px, py, pz))
        else:
            for px, pz in off_pts:
                pts_3d.append((px, terrain.height(px, pz) + 0.03, pz))

        # Bearing for NS vs EW traffic signal phase group
        dx = off_pts[-1][0] - off_pts[0][0]
        dz = off_pts[-1][1] - off_pts[0][1]
        phase_ew = abs(dx) > abs(dz)

        flags = 0
        if end_nid in signal_nodes:
            flags |= FLAG_SIGNAL_END
            signal_lane_count += 1
            tile_signals[tid] += 1
        if phase_ew:
            flags |= FLAG_PHASE_EW
        if any_bridge:
            flags |= FLAG_BRIDGE
            bridge_lane_count += 1
        if is_roundabout:
            flags |= FLAG_ROUNDABOUT

        s_hash = node_hash(start_nid, lane_idx)
        e_hash = node_hash(end_nid, lane_idx)
        pt_off = len(tile_points[tid])
        tile_points[tid].extend(pts_3d)
        tile_lanes[tid].append((
            s_hash,
            e_hash,
            pt_off,
            len(pts_3d),
            min(65535, int(round(length * 10.0))),
            rc,
            spd,
            flags,
            lane_idx,
            float(mx),
            float(mz),
        ))
        class_counts[rc] += 1

    print("Building directed lanes...", flush=True)
    for nids, pts, rc, spd, ow, is_bridge, is_roundabout, has_multi, lane_count in raw_ways:
        # Find split indices where node degree >= 2 or node is signalized
        splits = [0]
        for i in range(1, len(nids) - 1):
            nid = nids[i]
            if node_degree[nid] >= 2 or nid in signal_nodes:
                splits.append(i)
        splits.append(len(nids) - 1)

        for si in range(len(splits) - 1):
            a, b = splits[si], splits[si + 1]
            if b <= a:
                continue
            seg_nids = nids[a : b + 1]
            seg_pts = pts[a : b + 1]
            s_nid, e_nid = seg_nids[0], seg_nids[-1]

            if ow == 1:
                if has_multi and rc <= 2 and lane_count >= 2:
                    emit_lane(s_nid, e_nid, seg_pts, rc, spd, is_bridge, is_roundabout, 0, -1.6)
                    emit_lane(s_nid, e_nid, seg_pts, rc, spd, is_bridge, is_roundabout, 1, 1.65)
                else:
                    emit_lane(s_nid, e_nid, seg_pts, rc, spd, is_bridge, is_roundabout, 0, 0.0)
            elif ow == -1:
                rev_pts = list(reversed(seg_pts))
                if has_multi and rc <= 2 and lane_count >= 2:
                    emit_lane(e_nid, s_nid, rev_pts, rc, spd, is_bridge, is_roundabout, 0, -1.6)
                    emit_lane(e_nid, s_nid, rev_pts, rc, spd, is_bridge, is_roundabout, 1, 1.65)
                else:
                    emit_lane(e_nid, s_nid, rev_pts, rc, spd, is_bridge, is_roundabout, 0, 0.0)
            else:
                rev_pts = list(reversed(seg_pts))
                if rc <= 2 and lane_count >= 4:
                    emit_lane(s_nid, e_nid, seg_pts, rc, spd, is_bridge, is_roundabout, 0, 1.75)
                    emit_lane(s_nid, e_nid, seg_pts, rc, spd, is_bridge, is_roundabout, 1, 5.0)
                    emit_lane(e_nid, s_nid, rev_pts, rc, spd, is_bridge, is_roundabout, 0, 1.75)
                    emit_lane(e_nid, s_nid, rev_pts, rc, spd, is_bridge, is_roundabout, 1, 5.0)
                else:
                    emit_lane(s_nid, e_nid, seg_pts, rc, spd, is_bridge, is_roundabout, 0, 1.75)
                    emit_lane(e_nid, s_nid, rev_pts, rc, spd, is_bridge, is_roundabout, 0, 1.75)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_tiles = []
    total_lanes = 0
    total_points = 0
    total_signals = 0
    total_bytes = 0

    for tid in sorted(tile_boxes.keys()):
        ox, oz, mx, mz = tile_boxes[tid]
        lanes = tile_lanes[tid]
        points = tile_points[tid]
        sig_c = tile_signals[tid]

        buf = bytearray()
        buf.extend(
            struct.pack(
                "<IHHiiIIII",
                KRGD_MAGIC,
                KRGD_VERSION,
                0,
                int(ox),
                int(oz),
                len(lanes),
                len(points),
                sig_c,
                0,
            )
        )
        for lane in lanes:
            buf.extend(struct.pack("<IIIHHBBBBff", *lane))
        for px, py, pz in points:
            buf.extend(struct.pack("<fff", px, py, pz))

        out_path = OUT_DIR / f"road_{tid}.bin"
        out_path.write_bytes(buf)
        nbytes = len(buf)
        total_lanes += len(lanes)
        total_points += len(points)
        total_signals += sig_c
        total_bytes += nbytes
        manifest_tiles.append({
            "id": tid,
            "minX": ox,
            "minZ": oz,
            "maxX": mx,
            "maxZ": mz,
            "url": f"/world/traffic/road_{tid}.bin",
            "bytes": nbytes,
            "laneCount": len(lanes),
            "pointCount": len(points),
            "signalCount": sig_c,
        })

    road_manifest = {
        "version": KRGD_VERSION,
        "tileSize": SIZE,
        "totalLanes": total_lanes,
        "totalPoints": total_points,
        "totalSignals": total_signals,
        "totalBridgeLanes": bridge_lane_count,
        "totalBytes": total_bytes,
        "classCounts": {str(k): v for k, v in sorted(class_counts.items())},
        "tiles": manifest_tiles,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(road_manifest, indent=2) + "\n")

    print(
        f"Wrote {len(manifest_tiles)} road_*.bin tiles: {total_lanes:,} directed lanes, "
        f"{total_points:,} points, {signal_lane_count:,} signalized lanes, "
        f"{bridge_lane_count:,} bridge lanes, {total_bytes / (1024 * 1024):.2f} MB",
        flush=True,
    )


if __name__ == "__main__":
    main()
