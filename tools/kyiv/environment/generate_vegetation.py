"""Generate deterministic Kyiv vegetation binary files (KVEG v1) across all 249 tiles.

Reads:
  - ~/Desktop/kyiv_map/osm_cache/kyiv_env.jsonl (from extract_environment.py)
  - ~/Desktop/kyiv_map/osm_cache/kyiv-all.jsonl (OSM + Microsoft building footprints)
  - ~/Desktop/kyiv_map/blosm_cache/terrain/N50E030.hgt.gz
  - public/world/kyiv_center_visual.glb (exact terrain heights inside CENTER)
  - public/world/manifest.json & tools/kyiv/landmarks/survey.json (exclusion zones)

Writes:
  - public/world/environment/veg_<tileId>.bin (compact KVEG v1 binary per tile)
  - public/world/environment/manifest.json
"""

from collections import Counter, defaultdict
import gzip
import json
import math
from pathlib import Path
import struct
import sys
import zlib

import DracoPy
import numpy as np
from pyproj import Proj
from scipy.ndimage import map_coordinates
import shapely as sh

PROJECT = Proj(
    "+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273"
)
SIZE = 2100
HALF = 1050
STEP = 30
N = SIZE // STEP
CELL_GRID = 10
CELL_SIZE = SIZE // CELL_GRID  # 210 m
DATUM = 91
KVEG_MAGIC = 0x4745564B
KVEG_VERSION = 1

COLS = np.arange(1843, 1938)
ROWS = np.arange(1965, 2032)

CACHE = Path.home() / "Desktop/kyiv_map/osm_cache"
HGT = Path.home() / "Desktop/kyiv_map/blosm_cache/terrain/N50E030.hgt.gz"
CENTER_VISUAL = Path("public/world/kyiv_center_visual.glb")
WORLD_MANIFEST = Path("public/world/manifest.json")
SURVEY_JSON = Path("tools/kyiv/landmarks/survey.json")
OUT_DIR = Path("public/world/environment")

SPECIES_IDS = [
    "chestnut", "linden", "maple", "poplar", "birch",
    "oak", "pine", "spruce", "willow", "locust",
]
SPECIES_INDEX = {name: i for i, name in enumerate(SPECIES_IDS)}

# Ground asset indices matching tools/kyiv/blender/generate_trees.py catalog order
# 0..2 shrub, 3..4 hedge, 5..6 undergrowth, 7..8 reeds, 9..10 grass, 11..12 flowers, 13 stump, 14 fallen_branch
G_SHRUB = (0, 1, 2)
G_HEDGE = (3, 4)
G_UNDER = (5, 6)
G_REEDS = (7, 8)
G_GRASS = (9, 10)
G_FLOWER = (11, 12)
G_STUMP = 13
G_BRANCH = 14

# District → species weight profiles (aligned with docs/kyiv-environment-references.md)
DISTRICT_PROFILES: dict[str, list[float]] = {
    #            ches  lind  mapl  popl  birc  oak   pine  spru  will  locu
    "khresh":  [0.52, 0.22, 0.12, 0.02, 0.02, 0.02, 0.00, 0.04, 0.00, 0.04],
    "pechersk":[0.26, 0.24, 0.18, 0.04, 0.06, 0.10, 0.02, 0.04, 0.02, 0.04],
    "podil":   [0.24, 0.24, 0.18, 0.08, 0.06, 0.04, 0.00, 0.02, 0.04, 0.10],
    "obolon":  [0.14, 0.20, 0.16, 0.12, 0.08, 0.04, 0.04, 0.04, 0.12, 0.06],
    "holosiiv":[0.08, 0.16, 0.18, 0.02, 0.08, 0.30, 0.06, 0.04, 0.02, 0.06],
    "lisovyi": [0.02, 0.04, 0.06, 0.04, 0.16, 0.08, 0.48, 0.08, 0.00, 0.04],
    "darnyts": [0.08, 0.12, 0.16, 0.18, 0.12, 0.04, 0.14, 0.04, 0.04, 0.08],
    "desnian": [0.06, 0.12, 0.14, 0.26, 0.14, 0.04, 0.10, 0.02, 0.04, 0.08],
    "dniprov": [0.10, 0.14, 0.14, 0.20, 0.10, 0.04, 0.06, 0.02, 0.14, 0.06],
    "sviato":  [0.10, 0.14, 0.16, 0.12, 0.12, 0.10, 0.16, 0.04, 0.02, 0.04],
    "solom":   [0.16, 0.20, 0.18, 0.14, 0.10, 0.08, 0.04, 0.04, 0.00, 0.06],
    "shevch":  [0.24, 0.22, 0.18, 0.10, 0.08, 0.06, 0.02, 0.04, 0.00, 0.06],
    "waterfront":[0.04, 0.08, 0.08, 0.12, 0.10, 0.04, 0.02, 0.00, 0.48, 0.04],
    "default": [0.14, 0.18, 0.18, 0.12, 0.10, 0.08, 0.08, 0.03, 0.03, 0.06],
}


def world(lon, lat):
    x, north = PROJECT(lon, lat)
    return x, -north


def inner_center_poly():
    col = np.concatenate([COLS[:-1], np.full(66, COLS[-1]), COLS[:0:-1], np.full(66, COLS[0])])
    row = np.concatenate([np.full(94, ROWS[0]), ROWS[:-1], np.full(94, ROWS[-1]), ROWS[:0:-1]])
    return sh.Polygon(np.column_stack(world(30 + col / 3600, 51 - row / 3600)))


CENTER_POLY = inner_center_poly()


class TerrainSampler:
    """Fast unified terrain height sampler matching both center GLB and grid tiles."""

    def __init__(self, hgt_path: Path, center_glb: Path):
        self.dem = np.frombuffer(gzip.open(hgt_path).read(), ">i2").reshape(3601, 3601).astype(float) - DATUM
        # Load center GLB terrain mesh triangles for exact barycentric height inside CENTER
        raw = center_glb.read_bytes()
        jlen = struct.unpack_from("<I", raw, 12)[0]
        doc = json.loads(raw[20 : 20 + jlen])
        payload = raw[28 + jlen :]
        node = next(n for n in doc["nodes"] if n["name"].startswith("Kyiv_Terrain"))
        prim = doc["meshes"][node["mesh"]]["primitives"][0]
        bv = doc["bufferViews"][prim["extensions"]["KHR_draco_mesh_compression"]["bufferView"]]
        start = bv.get("byteOffset", 0)
        mesh = DracoPy.decode(payload[start : start + bv["byteLength"]])
        tri = mesh.points.astype(float)[mesh.faces]
        self.a = tri[:, 0]
        self.e1 = tri[:, 1] - tri[:, 0]
        self.e2 = tri[:, 2] - tri[:, 0]
        self.det = self.e1[:, 0] * self.e2[:, 2] - self.e1[:, 2] * self.e2[:, 0]
        valid = np.abs(self.det) > 1e-6
        self.a = self.a[valid]
        self.e1 = self.e1[valid]
        self.e2 = self.e2[valid]
        self.det = self.det[valid]
        self.min_x = np.minimum(self.a[:, 0], np.minimum(self.a[:, 0] + self.e1[:, 0], self.a[:, 0] + self.e2[:, 0]))
        self.max_x = np.maximum(self.a[:, 0], np.maximum(self.a[:, 0] + self.e1[:, 0], self.a[:, 0] + self.e2[:, 0]))
        self.min_z = np.minimum(self.a[:, 2], np.minimum(self.a[:, 2] + self.e1[:, 2], self.a[:, 2] + self.e2[:, 2]))
        self.max_z = np.maximum(self.a[:, 2], np.maximum(self.a[:, 2] + self.e1[:, 2], self.a[:, 2] + self.e2[:, 2]))

    def height(self, x: float, z: float) -> float:
        # Try center triangles inside center bounds
        if -930 <= x <= 930 and -1025 <= z <= 1025:
            cand = np.flatnonzero(
                (self.min_x <= x) & (x <= self.max_x) & (self.min_z <= z) & (z <= self.max_z)
            )
            if len(cand):
                dx = x - self.a[cand, 0]
                dz = z - self.a[cand, 2]
                det = self.det[cand]
                s = (dx * self.e2[cand, 2] - dz * self.e2[cand, 0]) / det
                t = (self.e1[cand, 0] * dz - self.e1[cand, 2] * dx) / det
                hit = np.flatnonzero((s >= -1e-5) & (t >= -1e-5) & (s + t <= 1 + 1e-5))
                if len(hit):
                    i = cand[hit[0]]
                    return float(self.a[i, 1] + s[hit[0]] * self.e1[i, 1] + t[hit[0]] * self.e2[i, 1])
        lon, lat = PROJECT(x, -z, inverse=True)
        return float(map_coordinates(self.dem, [[(51 - lat) * 3600], [(lon - 30) * 3600]], order=1, mode="nearest")[0])

    def slope(self, x: float, z: float) -> float:
        h = self.height(x, z)
        dx = abs(self.height(x + 4.0, z) - h) / 4.0
        dz = abs(self.height(x, z + 4.0) - h) / 4.0
        return math.hypot(dx, dz)


def seed_for(x: float, z: float, salt: int = 0) -> int:
    return zlib.crc32(f"{x:.2f},{z:.2f},{salt}".encode()) & 0xFFFFFFFF


def pick_weighted(weights: list[float], u: float) -> int:
    acc = 0.0
    for i, w in enumerate(weights):
        acc += w
        if u <= acc:
            return i
    return len(weights) - 1


def species_from_tags(tags: dict, fallback_weights: list[float], u: float) -> int:
    genus = tags.get("genus", "").lower()
    sp = tags.get("species", "").lower()
    lt = tags.get("leaf_type", "").lower()
    text = f"{genus} {sp}"
    if "aesculus" in text or "chestnut" in text or "castanea" in text:
        return SPECIES_INDEX["chestnut"]
    if "tilia" in text or "linden" in text or "lime" in text:
        return SPECIES_INDEX["linden"]
    if "acer" in text or "maple" in text or "sycamore" in text:
        return SPECIES_INDEX["maple"]
    if "populus" in text or "poplar" in text or "cottonwood" in text:
        return SPECIES_INDEX["poplar"]
    if "betula" in text or "birch" in text:
        return SPECIES_INDEX["birch"]
    if "quercus" in text or "oak" in text:
        return SPECIES_INDEX["oak"]
    if "pinus" in text or "pine" in text:
        return SPECIES_INDEX["pine"]
    if "picea" in text or "spruce" in text:
        return SPECIES_INDEX["spruce"]
    if "salix" in text or "willow" in text:
        return SPECIES_INDEX["willow"]
    if "robinia" in text or "acacia" in text or "locust" in text:
        return SPECIES_INDEX["locust"]
    if lt == "needleleaved":
        return SPECIES_INDEX["pine"] if u < 0.65 else SPECIES_INDEX["spruce"]
    return pick_weighted(fallback_weights, u)


def profile_key(district_name: str, x: float, z: float, near_water: bool) -> str:
    if near_water:
        return "waterfront"
    if -350 <= x <= 120 and -680 <= z <= 380:
        return "khresh"
    dn = district_name.lower()
    if "печер" in dn:
        return "pechersk"
    if "поділ" in dn or "подоль" in dn:
        return "podil"
    if "оболон" in dn:
        return "obolon"
    if "голосі" in dn:
        return "holosiiv"
    if "деснян" in dn:
        return "lisovyi" if x > 6200 and z > -4200 else "desnian"
    if "дарниц" in dn:
        return "lisovyi" if x > 8200 and z < -1000 else "darnyts"
    if "дніпров" in dn:
        return "lisovyi" if x > 7400 and z < -1400 else "dniprov"
    if "святош" in dn:
        return "sviato"
    if "солом" in dn:
        return "solom"
    if "шевченк" in dn:
        return "shevch"
    # Fallback geographic heuristic for outskirts / eastern pine belt
    if x > 7000 and z < -1500:
        return "lisovyi"
    if z > 4500 and -3500 < x < 1500:
        return "holosiiv"
    return "default"


def road_half_width(tags: dict) -> float:
    hw = tags.get("highway", "residential")
    w = tags.get("width")
    if w:
        try:
            return min(16.0, float(str(w).split()[0].replace("m", "")) * 0.5)
        except ValueError:
            pass
    lanes = tags.get("lanes")
    if lanes:
        try:
            return min(16.0, float(str(lanes).split(";")[0]) * 1.75)
        except ValueError:
            pass
    defaults = {
        "motorway": 12.0, "trunk": 10.0, "primary": 8.0, "secondary": 6.5,
        "tertiary": 5.5, "residential": 4.0, "unclassified": 4.0,
        "living_street": 3.0, "pedestrian": 3.5, "service": 2.8,
    }
    return defaults.get(hw, 4.0)


def write_kveg(path: Path, origin_x: int, origin_z: int, cells_trees, cells_ground, cells_clusters):
    cell_count = CELL_GRID * CELL_GRID
    header_size = 32
    dir_size = cell_count * 24

    trees_all = []
    ground_all = []
    clusters_all = []
    directory = bytearray()

    for ci in range(cell_count):
        t_off = len(trees_all)
        t_list = cells_trees[ci]
        trees_all.extend(t_list)

        g_off = len(ground_all)
        g_list = cells_ground[ci]
        ground_all.extend(g_list)

        c_off = len(clusters_all)
        c_list = cells_clusters[ci]
        clusters_all.extend(c_list)

        directory.extend(struct.pack("<IIIIII", t_off, len(t_list), g_off, len(g_list), c_off, len(c_list)))

    buf = bytearray()
    buf.extend(struct.pack(
        "<IHHiiIIII",
        KVEG_MAGIC, KVEG_VERSION, CELL_GRID,
        int(origin_x), int(origin_z),
        len(trees_all), len(ground_all), len(clusters_all), 0,
    ))
    buf.extend(directory)

    for rec in trees_all:
        buf.extend(struct.pack("<fffHHBBBB", *rec))
    for rec in ground_all:
        buf.extend(struct.pack("<fffBBBB", *rec))
    for rec in clusters_all:
        buf.extend(struct.pack("<fffBBBB", *rec))

    path.write_bytes(buf)
    return len(buf), len(trees_all), len(ground_all), len(clusters_all)


def main():
    env_jsonl = CACHE / "kyiv_env.jsonl"
    all_jsonl = CACHE / "kyiv-all.jsonl"
    if not env_jsonl.exists():
        print(f"Missing {env_jsonl}; run extract_environment.py first.", file=sys.stderr)
        sys.exit(1)

    print("Loading terrain sampler...", flush=True)
    terrain = TerrainSampler(HGT, CENTER_VISUAL)

    manifest = json.loads(WORLD_MANIFEST.read_text())
    tile_entries = [c for c in manifest["chunks"] if c["id"] == "center" or c["id"].startswith("grid_")]
    # Canonical tile boxes keyed by id
    tile_boxes = {}
    for c in tile_entries:
        b = c["bounds"]
        if c["id"] == "center":
            tile_boxes["center"] = (-HALF, -HALF, HALF, HALF)
        else:
            parts = c["id"].split("_")
            ti, tj = int(parts[1]), int(parts[2])
            ox, oz = ti * SIZE - HALF, tj * SIZE - HALF
            tile_boxes[c["id"]] = (ox, oz, ox + SIZE, oz + SIZE)

    # Landmark exclusions (expanded slightly; Maidan square stays cleanly open).
    # Skip AABB exclusion for diagonal bridges so riverbanks/islands keep their trees;
    # bridges are excluded tightly along their survey.json deck polylines below.
    landmark_excl = []
    for c in manifest["chunks"]:
        if c["id"].startswith("landmark_") and c.get("surfaceTag") != "bridge":
            b = c["bounds"]
            landmark_excl.append(sh.box(b["min"]["x"] - 2, b["min"]["z"] - 2, b["max"]["x"] + 2, b["max"]["z"] + 2))
    # Bridge corridor exclusions from survey.json (buffered 22 m along actual deck polylines)
    if SURVEY_JSON.exists():
        sdoc = json.loads(SURVEY_JSON.read_text())
        for bname, info in sdoc.items():
            if not isinstance(info, dict):
                continue
            lines = info.get("lines") or {}
            added_line = False
            for coords in lines.values():
                if isinstance(coords, list) and len(coords) >= 2:
                    landmark_excl.append(sh.LineString(coords).buffer(22))
                    added_line = True
            if not added_line and "origin" in info:
                ox, oz = info["origin"]
                landmark_excl.append(sh.Point(ox, oz).buffer(24))

    print("Reading extracted OSM environment features...", flush=True)
    districts_name, districts_poly = [], []
    osm_trees = []
    tree_rows = []
    hedges = []
    forests = []      # dense woods/forests
    parks = []        # parks, gardens, orchards, nature reserves
    grass_areas = []  # grass, meadow, grassland, scrub, heath
    wetlands = []
    waters = []
    roads = []        # (geom, half_w, hw_class, name)
    rails = []
    parkings = []

    with env_jsonl.open() as f:
        for line in f:
            kind, tags, hex_wkb = json.loads(line)
            geom = sh.from_wkb(hex_wkb)
            if kind == "district":
                nm = tags.get("name", "")
                if nm.endswith(" район"):
                    districts_name.append(nm.split()[0])
                    districts_poly.append(geom)
            elif kind == "tree":
                osm_trees.append((geom.x, geom.y, tags))
            elif kind == "tree_row":
                tree_rows.append((geom, tags))
            elif kind == "hedge":
                hedges.append(geom)
            elif kind in ("veg_wood", "veg_forest"):
                forests.append((geom, tags))
            elif kind in ("veg_park", "veg_garden", "veg_nature_reserve", "veg_orchard"):
                parks.append((geom, tags))
            elif kind in ("veg_grass", "veg_meadow", "veg_grassland", "veg_scrub", "veg_heath"):
                grass_areas.append((geom, tags))
            elif kind == "veg_wetland":
                wetlands.append(geom)
            elif kind == "water":
                waters.append(geom)
            elif kind == "road":
                roads.append((geom, road_half_width(tags), tags.get("highway", ""), tags.get("name", "")))
            elif kind == "rail":
                rails.append(geom)
            elif kind == "parking":
                parkings.append(geom)

    print("Loading buildings for exclusion...", flush=True)
    buildings = []
    with all_jsonl.open() as f:
        for line in f:
            if not line.startswith('["building"'):
                continue
            _, _, hex_wkb = json.loads(line)
            buildings.append(sh.from_wkb(hex_wkb))

    print(
        f"Features: trees={len(osm_trees)} rows={len(tree_rows)} hedges={len(hedges)} "
        f"forests={len(forests)} parks={len(parks)} grass={len(grass_areas)} "
        f"water={len(waters)} roads={len(roads)} rails={len(rails)} bld={len(buildings)}",
        flush=True,
    )

    # Spatial indices
    d_idx = sh.STRtree(districts_poly) if districts_poly else None
    bld_idx = sh.STRtree(buildings)
    water_idx = sh.STRtree(waters)
    road_geoms = [r[0] for r in roads]
    road_idx = sh.STRtree(road_geoms)
    rail_idx = sh.STRtree(rails)
    park_idx = sh.STRtree(parkings)
    lm_idx = sh.STRtree(landmark_excl)
    forest_geoms = [x[0] for x in forests]
    forest_idx = sh.STRtree(forest_geoms)
    park_area_geoms = [x[0] for x in parks]
    park_area_idx = sh.STRtree(park_area_geoms)
    grass_geoms = [x[0] for x in grass_areas]
    grass_idx = sh.STRtree(grass_geoms)
    wet_idx = sh.STRtree(wetlands)

    # Pre-bucket OSM trees & rows by tile
    trees_by_tile = defaultdict(list)
    for x, z, tags in osm_trees:
        ti = int((x + HALF) // SIZE)
        tj = int((z + HALF) // SIZE)
        tid = "center" if (ti == 0 and tj == 0) else f"grid_{ti}_{tj}"
        if tid in tile_boxes:
            trees_by_tile[tid].append((x, z, tags))

    rows_by_tile = defaultdict(list)
    for line, tags in tree_rows:
        pt = line.representative_point()
        ti = int((pt.x + HALF) // SIZE)
        tj = int((pt.y + HALF) // SIZE)
        tid = "center" if (ti == 0 and tj == 0) else f"grid_{ti}_{tj}"
        if tid in tile_boxes:
            rows_by_tile[tid].append((line, tags))

    hedges_by_tile = defaultdict(list)
    for line in hedges:
        pt = line.representative_point()
        ti = int((pt.x + HALF) // SIZE)
        tj = int((pt.y + HALF) // SIZE)
        tid = "center" if (ti == 0 and tj == 0) else f"grid_{ti}_{tj}"
        if tid in tile_boxes:
            hedges_by_tile[tid].append(line)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Remove old generated bins cleanly
    for old in OUT_DIR.glob("veg_*.bin"):
        old.unlink()

    species_totals = Counter()
    manifest_tiles = []
    grand_trees = 0
    grand_ground = 0
    grand_clusters = 0
    grand_bytes = 0

    for idx_t, (tid, (ox, oz, mx, mz)) in enumerate(sorted(tile_boxes.items())):
        if idx_t % 25 == 0:
            print(f"Generating tile {idx_t + 1}/{len(tile_boxes)}: {tid}", flush=True)

        tile_box = sh.box(ox, oz, mx, mz)

        # Pre-buffer tile-local exclusions ONCE per tile for fast STRtree intersection checks.
        excl_blds = [buildings[i].buffer(1.2) for i in bld_idx.query(tile_box)]
        excl_roads = [roads[i][0].buffer(roads[i][1] + 0.8) for i in road_idx.query(tile_box)]
        excl_rails = [rails[i].buffer(3.2) for i in rail_idx.query(tile_box)]
        excl_parks = [parkings[i] for i in park_idx.query(tile_box)]
        excl_lms = [landmark_excl[i] for i in lm_idx.query(tile_box)]
        local_waters = [waters[i] for i in water_idx.query(tile_box)]
        excl_all = excl_blds + excl_roads + excl_rails + excl_parks + excl_lms + local_waters
        local_excl_idx = sh.STRtree(excl_all) if excl_all else None

        local_water_buf = [w.buffer(32.0) for w in local_waters]
        local_water_buf_idx = sh.STRtree(local_water_buf) if local_water_buf else None

        local_roads = [roads[i] for i in road_idx.query(tile_box)]

        local_forests = [forests[i] for i in forest_idx.query(tile_box)]
        local_f_idx = sh.STRtree([f[0] for f in local_forests]) if local_forests else None

        local_park_areas = [parks[i] for i in park_area_idx.query(tile_box)]
        local_pa_idx = sh.STRtree([p[0] for p in local_park_areas]) if local_park_areas else None

        local_grass = [grass_areas[i] for i in grass_idx.query(tile_box)]
        local_g_idx = sh.STRtree([g[0] for g in local_grass]) if local_grass else None

        local_wet = [wetlands[i] for i in wet_idx.query(tile_box)]
        local_w_idx = sh.STRtree(local_wet) if local_wet else None

        # District name at tile center
        dname = ""
        if d_idx is not None:
            dhits = d_idx.query(sh.Point(ox + HALF, oz + HALF), predicate="within")
            if len(dhits):
                dname = districts_name[int(dhits[0])]

        def is_blocked(x: float, z: float, margin_bld: float = 1.2, margin_road: float = 0.8) -> bool:
            if local_excl_idx is None:
                return False
            return len(local_excl_idx.query(sh.Point(x, z), predicate="intersects")) > 0

        def near_water(x: float, z: float, dist: float = 32.0) -> bool:
            if local_water_buf_idx is None:
                return False
            return len(local_water_buf_idx.query(sh.Point(x, z), predicate="intersects")) > 0

        # Spatial occupancy hash (cell = 6m) to prevent overlapping trees
        occ: set[tuple[int, int]] = set()
        cells_trees = [[] for _ in range(CELL_GRID * CELL_GRID)]
        cells_ground = [[] for _ in range(CELL_GRID * CELL_GRID)]
        cells_clusters = [[] for _ in range(CELL_GRID * CELL_GRID)]

        def cell_of(x: float, z: float) -> int:
            cx = max(0, min(CELL_GRID - 1, int((x - ox) // CELL_SIZE)))
            cz = max(0, min(CELL_GRID - 1, int((z - oz) // CELL_SIZE)))
            return cz * CELL_GRID + cx

        def try_add_tree(x: float, z: float, sp: int, scale: float, min_gap_cells: int = 1, allow_slope: bool = False):
            if not (ox <= x < mx and oz <= z < mz):
                return False
            gx, gz = int(x // 6), int(z // 6)
            for dx in range(-min_gap_cells, min_gap_cells + 1):
                for dz in range(-min_gap_cells, min_gap_cells + 1):
                    if (gx + dx, gz + dz) in occ:
                        return False
            if not allow_slope and terrain.slope(x, z) > 0.72:
                return False
            occ.add((gx, gz))
            y = terrain.height(x, z) - 0.16
            sd = seed_for(x, z, 11)
            yaw_q = sd & 0xFFFF
            # Slight variation around requested scale
            sc = max(0.45, min(2.4, scale))
            scale_q = int(round((sc / 4.0) * 65535))
            variant = (sd >> 16) % 5
            color_var = (sd >> 20) & 0xFF
            wind_phase = (sd >> 24) & 0xFF
            ci = cell_of(x, z)
            cells_trees[ci].append((x, y, z, yaw_q, scale_q, sp, variant, color_var, wind_phase))
            species_totals[SPECIES_IDS[sp]] += 1
            return True

        def add_ground(x: float, z: float, kind: int, scale: float):
            if not (ox <= x < mx and oz <= z < mz):
                return
            y = terrain.height(x, z) - 0.04
            sd = seed_for(x, z, 29 + kind)
            yaw_q = sd & 0xFF
            sc_q = max(0, min(255, int(round(((scale - 0.25) / 2.25) * 255))))
            cv = (sd >> 8) & 0xFF
            cells_ground[cell_of(x, z)].append((x, y, z, kind, yaw_q, sc_q, cv))

        # 1. Explicitly mapped OSM trees
        for x, z, tags in trees_by_tile.get(tid, ()):
            if is_blocked(x, z, margin_bld=0.8, margin_road=0.3):
                continue
            sd = seed_for(x, z, 1)
            nw = near_water(x, z, 28.0)
            weights = DISTRICT_PROFILES[profile_key(dname, x, z, nw)]
            sp = species_from_tags(tags, weights, (sd % 10000) / 10000.0)
            sc = 0.85 + ((sd >> 12) % 35) / 100.0
            try_add_tree(x, z, sp, sc, min_gap_cells=0, allow_slope=True)

        # 2. Explicitly mapped OSM tree_rows
        for line, tags in rows_by_tile.get(tid, ()):
            length = line.length
            step = 11.0
            n_pts = max(2, int(length // step))
            for k in range(n_pts):
                pt = line.interpolate((k + 0.5) * (length / n_pts))
                x, z = pt.x, pt.y
                if is_blocked(x, z, margin_bld=1.0, margin_road=0.5):
                    continue
                sd = seed_for(x, z, 2)
                weights = DISTRICT_PROFILES[profile_key(dname, x, z, False)]
                sp = species_from_tags(tags, weights, (sd % 10000) / 10000.0)
                try_add_tree(x, z, sp, 0.90 + ((sd >> 8) % 28) / 100.0, min_gap_cells=1)

        # 3. Explicitly mapped OSM hedges
        for line in hedges_by_tile.get(tid, ()):
            length = line.length
            step = 3.2
            n_pts = max(1, min(60, int(length // step)))
            for k in range(n_pts):
                pt = line.interpolate((k + 0.5) * (length / n_pts))
                if not is_blocked(pt.x, pt.y, margin_bld=0.6, margin_road=0.4):
                    add_ground(pt.x, pt.y, G_HEDGE[k % 2], 1.0)

        # 4. Street-side avenue trees (including Khreshchatyk chestnuts & major roads)
        for geom, hw, hw_class, rname in local_roads:
            if hw_class not in ("primary", "secondary", "tertiary", "trunk", "residential"):
                continue
            length = geom.length
            if length < 35:
                continue
            is_khresh = "хрещатик" in rname.lower()
            spacing = 14.0 if is_khresh else (22.0 if hw_class in ("primary", "secondary") else 32.0)
            # Sample deterministically
            n_steps = min(40, int(length // spacing))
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
                for side in (-1.0, 1.0):
                    sd = seed_for(pt.x, pt.y, 7 if side > 0 else 8)
                    # Skip some spots naturally for varied urban streetscapes
                    if not is_khresh and (sd % 100) < (45 if hw_class == "residential" else 30):
                        continue
                    off = hw + 3.2 + ((sd >> 8) % 12) * 0.1
                    px, pz = pt.x + nx * side * off, pt.y + nz * side * off
                    if is_blocked(px, pz, margin_bld=1.6, margin_road=1.1):
                        continue
                    if is_khresh:
                        sp = SPECIES_INDEX["chestnut"]
                    else:
                        weights = DISTRICT_PROFILES[profile_key(dname, px, pz, near_water(px, pz, 28.0))]
                        sp = pick_weighted(weights, (sd % 10000) / 10000.0)
                    sc = 0.92 + ((sd >> 12) % 30) / 100.0
                    try_add_tree(px, pz, sp, sc, min_gap_cells=1)

        # 5. Cell-by-cell procedural fill for forests, parks, lawns, riverbanks & wetlands
        for cz in range(CELL_GRID):
            for cx in range(CELL_GRID):
                ci = cz * CELL_GRID + cx
                c_minx = ox + cx * CELL_SIZE
                c_minz = oz + cz * CELL_SIZE
                c_box = sh.box(c_minx, c_minz, c_minx + CELL_SIZE, c_minz + CELL_SIZE)
                mid_x, mid_z = c_minx + CELL_SIZE * 0.5, c_minz + CELL_SIZE * 0.5

                in_forest = local_f_idx is not None and len(local_f_idx.query(c_box, predicate="intersects")) > 0
                in_park = local_pa_idx is not None and len(local_pa_idx.query(c_box, predicate="intersects")) > 0
                in_grass = local_g_idx is not None and len(local_g_idx.query(c_box, predicate="intersects")) > 0
                in_wet = local_w_idx is not None and len(local_w_idx.query(c_box, predicate="intersects")) > 0

                if not (in_forest or in_park or in_grass or in_wet):
                    continue

                # Sample candidate points inside this 210x210m cell
                # Forests are capped to keep runtime instance counts fast (~60-85 trees/cell + canopy clusters for far range!)
                samples = 95 if in_forest else (48 if in_park else 22)
                cell_seed = seed_for(mid_x, mid_z, 99)
                cell_tree_added = 0
                dominant_conifer = 0
                dominant_decid = 0
                dominant_willow = 0

                for s in range(samples):
                    sd = seed_for(mid_x + s * 13.7, mid_z - s * 7.3, cell_seed & 0xFFFF)
                    u = ((sd) & 0xFFFF) / 65536.0
                    v = ((sd >> 16) & 0xFFFF) / 65536.0
                    px = c_minx + u * CELL_SIZE
                    pz = c_minz + v * CELL_SIZE
                    pt = sh.Point(px, pz)

                    is_f = in_forest and len(local_f_idx.query(pt, predicate="within")) > 0
                    is_p = in_park and len(local_pa_idx.query(pt, predicate="within")) > 0
                    is_g = in_grass and len(local_g_idx.query(pt, predicate="within")) > 0
                    is_w = in_wet and len(local_w_idx.query(pt, predicate="within")) > 0
                    if not (is_f or is_p or is_g or is_w):
                        continue
                    if is_blocked(px, pz, margin_bld=1.5, margin_road=1.0):
                        continue

                    nw = near_water(px, pz, 35.0)
                    pk = profile_key(dname, px, pz, nw)
                    weights = DISTRICT_PROFILES[pk]

                    if is_w or (nw and (sd % 100) < 35):
                        add_ground(px, pz, G_REEDS[s % 2], 0.85 + (sd % 60) / 100.0)
                        if nw and (sd % 100) < 28:
                            sp = SPECIES_INDEX["willow"]
                            if try_add_tree(px, pz, sp, 0.85 + (sd % 40) / 100.0, min_gap_cells=1):
                                cell_tree_added += 1
                                dominant_willow += 1
                        continue

                    if is_f or is_p:
                        sp = pick_weighted(weights, ((sd >> 5) % 10000) / 10000.0)
                        sc = (0.85 + ((sd >> 10) % 55) / 100.0) if is_f else (0.82 + ((sd >> 10) % 45) / 100.0)
                        if try_add_tree(px, pz, sp, sc, min_gap_cells=1):
                            cell_tree_added += 1
                            if sp in (6, 7):
                                dominant_conifer += 1
                            elif sp == 8:
                                dominant_willow += 1
                            else:
                                dominant_decid += 1
                        # Scatter undergrowth / shrubs / stumps / fallen branches / flowers
                        r_pick = (sd >> 18) % 100
                        if is_f:
                            if r_pick < 24:
                                add_ground(px + 2.5, pz - 1.5, G_UNDER[s % 2], 0.8 + (sd % 50) / 100.0)
                            elif r_pick < 36:
                                add_ground(px - 2.0, pz + 2.0, G_GRASS[1], 0.9 + (sd % 40) / 100.0)
                            elif r_pick < 39:
                                add_ground(px + 1.5, pz + 2.5, G_STUMP if s % 2 == 0 else G_BRANCH, 1.0)
                        else:
                            if r_pick < 20:
                                add_ground(px + 2.2, pz - 1.8, G_SHRUB[s % 3], 0.8 + (sd % 45) / 100.0)
                            elif r_pick < 34:
                                add_ground(px - 1.8, pz + 2.0, G_GRASS[s % 2], 0.8 + (sd % 35) / 100.0)
                            elif r_pick < 42 and pk in ("khresh", "pechersk", "obolon", "podil"):
                                add_ground(px + 1.4, pz + 1.8, G_FLOWER[s % 2], 1.0 + (sd % 25) / 100.0)
                    elif is_g:
                        if (sd % 100) < 22:
                            sp = pick_weighted(weights, ((sd >> 5) % 10000) / 10000.0)
                            try_add_tree(px, pz, sp, 0.72 + (sd % 45) / 100.0, min_gap_cells=2)
                        elif (sd % 100) < 62:
                            add_ground(px, pz, G_GRASS[s % 2], 0.8 + (sd % 40) / 100.0)
                        elif (sd % 100) < 74:
                            add_ground(px, pz, G_SHRUB[s % 3], 0.75 + (sd % 40) / 100.0)

                # Build distant forest canopy clusters for dense wooded cells (350m..2100m views)
                if in_forest or cell_tree_added >= 10:
                    dom_type = 1 if dominant_conifer > dominant_decid else (3 if dominant_willow > dominant_decid else 0)
                    n_clusters = 5 if in_forest else 2
                    for k in range(n_clusters):
                        sd = seed_for(mid_x + k * 41.0, mid_z - k * 29.0, 505)
                        cx_p = c_minx + 30 + ((sd & 0xFF) / 255.0) * (CELL_SIZE - 60)
                        cz_p = c_minz + 30 + (((sd >> 8) & 0xFF) / 255.0) * (CELL_SIZE - 60)
                        if is_blocked(cx_p, cz_p, margin_bld=2.0, margin_road=2.0):
                            continue
                        cy_p = terrain.height(cx_p, cz_p) - 0.5
                        rad = 22.0 + ((sd >> 16) % 24)
                        ht = 10.0 + ((sd >> 20) % 11)
                        rad_q = max(0, min(255, int(round(((rad - 2.0) / 58.0) * 255))))
                        ht_q = max(0, min(255, int(round(((ht - 2.0) / 38.0) * 255))))
                        cv = (sd >> 24) & 0xFF
                        cells_clusters[ci].append((cx_p, cy_p, cz_p, rad_q, ht_q, dom_type, cv))

        out_file = OUT_DIR / f"veg_{tid}.bin"
        nbytes, nt, ng, nc = write_kveg(out_file, ox, oz, cells_trees, cells_ground, cells_clusters)
        grand_trees += nt
        grand_ground += ng
        grand_clusters += nc
        grand_bytes += nbytes
        manifest_tiles.append({
            "id": tid,
            "minX": ox,
            "minZ": oz,
            "maxX": mx,
            "maxZ": mz,
            "url": f"/world/environment/veg_{tid}.bin",
            "bytes": nbytes,
            "treeCount": nt,
            "groundCount": ng,
            "clusterCount": nc,
        })

    env_manifest = {
        "version": KVEG_VERSION,
        "tileSize": SIZE,
        "cellGrid": CELL_GRID,
        "cellSize": CELL_SIZE,
        "totalTrees": grand_trees,
        "totalGround": grand_ground,
        "totalClusters": grand_clusters,
        "totalBytes": grand_bytes,
        "speciesCounts": dict(species_totals.most_common()),
        "tiles": manifest_tiles,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(env_manifest, indent=2) + "\n")
    print(
        f"DONE: {len(manifest_tiles)} tiles, trees={grand_trees}, ground={grand_ground}, "
        f"clusters={grand_clusters}, totalMB={grand_bytes / 1e6:.2f}",
        flush=True,
    )
    print("Species:", dict(species_totals.most_common()), flush=True)


if __name__ == "__main__":
    main()
