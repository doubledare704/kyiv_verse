# Kyiv Environment Implementation Progress (Task 6)

Last updated: 2026-12-27 (rebased on `main` @ `84f3dc8` — 13 detailed Kyiv bridges)

## Completed Phases

### Phase 1 — Inspection, References & Baseline ✅
- **Durable OSM & Terrain Cache:** Copied all offline source datasets to `~/Desktop/kyiv_map/osm_cache/` (`kyiv-ukraine.osm.pbf`, `kyiv-boundary.osm`, `kyiv-all.jsonl`, `kv-arch-osm.jsonl`, `kyiv-ms-12030321*.gz`). Blosm terrain (`N50E030.hgt.gz`) and OSM (`kyiv.osm`) remain intact under `~/Desktop/kyiv_map/blosm_cache/`.
- **Tooling & Dependencies:** Added `playwright` as a `devDependency` in `package.json`; created Python 3.12.12 virtualenv at `~/Desktop/kyiv_map/.venv` with all `tools/kyiv/requirements.txt` packages; verified Blender 5.3.1 CLI.
- **OSM & Terrain Audit:** Created `tools/kyiv/environment/audit_osm.py` (C++ `KeyFilter`, 33 s runtime) and generated `docs/environment/osm-audit.json`.
  - Trees (`natural=tree`): `11,429` (`genus` 7.6%, `species` 9.9%, `leaf_type` 39.1%, `height` 1.0%, `diameter_crown` 0.0%)
  - Road ways: `150,193` (`surface` 48.4%, `oneway` 8.4%, `maxspeed` 8.0%, `lanes` 6.8%, `bridge=yes` 1,004, `tunnel=yes` 1,474)
  - Street lamps (`highway=street_lamp`): `141,326`
  - Traffic signals: `1,543` | Crossings: `11,166` | Bus stops: `3,172` | Tram stops: `338` | Tram ways: `816`
  - Subway entrances: `270` | Benches: `11,693` | Waste baskets: `4,621` | Parking polygons: `5,291`
  - Transit route relations: Kyiv-tagged `bus=158`, `trolleybus=71`, `tram=36`
  - Center terrain delta vs HGT bilinear: `p95 = 0.0044 m` (4.4 mm)
  - Exclusions cataloged: `9` modeled landmarks (`landmark_*`) + `14` bridges from `tools/kyiv/landmarks/survey.json`
- **Reference Documentation:** Authored `docs/kyiv-environment-references.md` covering all 18 Kyiv districts/areas, 10 tree species with seasonal palettes & normalized 18×10 district weight matrix, DSTU 4100:2021 & 2587:2021 road standards, 11 priority Kyiv Metro entrances (WGS84 + game coords), transit fleet references, URLs/licenses, and verified-vs-inferred table.
- **Architecture Spec:** Authored `docs/environment/ARCHITECTURE.md` (`210 × 210 m` cell grid, `KVEG` v1 binary format, shader/streaming/physics contracts, quality presets).
- **Baseline Profiling & Screenshots:** Captured `docs/environment/baseline/` (`routes_capped.json`, `routes_uncapped.json`, `metrics.json`, and 20 baseline screenshots `01_*.jpg` … `20_*.jpg`).

### Phase 2 — Kyiv Vegetation System ✅
- **Editable Blender Library:** `~/Desktop/kyiv_map/kyiv_vegetation.blend` (`1.7 MB`, outside `public/`). Generated via `tools/kyiv/blender/generate_trees.py`. Contact sheet: `docs/environment/blender/vegetation_sheet.jpg`.
- **Exported Draco GLB Library:** `public/environment/vegetation/` (**1.6 MB** total, `catalog.json` + 215 GLBs: 10 species × 5 variations × 4 LODs + shrubs/hedges/undergrowth/reeds/grass/flowers/stump/fallen branch). Verified `COLOR_0` and `_VEG` Draco attributes preserved.
  - Upgraded smooth-shaded meshes with coherent lobe displacement, crown-interior AO, root buttress flares, 2-level forked branching, pine dual-bark/lower stubs, scalloped spruce whorls, and hanging willow fronds.
  - Actual triangle ranges: LOD0 `948–2,372` (avg **`1,832`**), LOD1 `411–727` (avg **`636`**), LOD2 `83–107` (avg `99`), LOD3 `20–24` (avg `20`).
  - Default `high` quality LOD activation distances: **`200 / 360 / 560 / 960 m`** (max tree distance `1,500 m`).
- **Offline OSM Extraction:** `tools/kyiv/environment/extract_environment.py` → `~/Desktop/kyiv_map/osm_cache/kyiv_env.jsonl` (all 10 Kyiv `admin_level=10` districts, `11,835` trees, `2,177` tree rows, `256` hedges, `7,374` forests/woods, `1,444` parks/gardens/reserves/orchards, `13,734` grass/meadow/scrub/heath, `3,717` water polygons, `82,840` roads, `3,521` rail ways, `8,835` parking polygons).
- **Citywide Placement & Verification:** `tools/kyiv/environment/generate_vegetation.py` + `verify_environment.py` generated and verified **all 249 tiles** (`PASS: All KVEG binary files valid.`, 56 s runtime):

| Category | Generated count |
|---|---:|
| Trees (total) | **846,257** |
| — Maple (`maple`) | 128,088 |
| — Linden (`linden`) | 122,554 |
| — Poplar (`poplar`) | 106,262 |
| — Scots pine (`pine`) | 102,649 |
| — Birch (`birch`) | 90,793 |
| — Horse chestnut (`chestnut`) | 83,318 |
| — Oak (`oak`) | 80,656 |
| — Black locust (`locust`) | 51,106 |
| — Willow (`willow`) | 48,906 |
| — Spruce (`spruce`) | 31,925 |
| Ground vegetation (shrubs, hedges, reeds, undergrowth, grass, flowers, stumps, fallen branches) | **436,957** |
| Distant forest canopy clusters | **67,265** |
| Per-tile binary size (`public/world/environment/`) | **25.60 MB** |
| Draco GLB library size (`public/environment/vegetation/`) | **1.6 MB** |

- **Runtime Implementation:**
  - `src/world/environment/EnvironmentTypes.ts` — strict types, quality presets (`low | medium | high | ultra`), season order (`spring | summer | autumn | winter`).
  - `src/world/environment/VegetationLoader.ts` — Draco GLB library loader & pure `KVEG` v1 binary SoA parser.
  - `src/world/environment/EnvironmentStreamer.ts` — distance + velocity-prefetch tile streamer with hysteresis & clean disposal.
  - `src/shaders/vegetation.vert` & `src/shaders/vegetation.frag` — GPU wind sway/flutter (grounded trunks, distance-attenuated), seasonal palettes (spring chestnut blossoms, autumn gold/orange/birch, winter deciduous leaf drop), evergreen preservation, painterly weave/stroke shading, aerial haze, local lantern pool response, near-camera canopy fade (`< 1.6 m`).
  - `src/render/VegetationRenderer.ts` — `InstancedMesh` pooling (collapsed LOD2=2 / LOD3=1 variants), elevation-accurate cell frustum culling, quality density scaling, zero per-frame heap allocations.
  - `src/physics/contracts.ts`, `src/physics/RapierWorld.ts`, `src/physics/EnvironmentColliders.ts` — static Rapier cylinder trunk colliders (`0–60 m`, unload `> 75 m`, tagged `'prop'`). Zero changes to `src/player/`.
  - `src/main.ts` — async environment initialization, `V` season cycle, `G` quality cycle, full disposal in `beforeunload`.
- **Automated Verification:**
  - `npm run typecheck`: PASS
  - `npm run build`: PASS (44 modules, zero `.blend` files in `public/` or `dist/`)
  - `node --test tools/kyiv/stream.test.mjs tools/kyiv/detail.test.mjs tools/kyiv/environment.test.mjs`: **9/9 PASS**
  - `~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/verify_environment.py`: **PASS**

---

## Performance Comparison (Apple M4 Pro, Chrome, 1512×982 @ 2x, Capped 60 Hz)

| Route | Baseline FPS / p95 ms | Post-Rebase Phase 2 FPS / p95 ms | Draws (before → after) | kTris (before → after) | Visible Trees / Clusters | Trunk Colliders |
|---|---:|---:|---:|---:|---:|---:|
| A_Khreshchatyk | 60 / 16.7 | **60 / 16.7** | 115 → 188 | 315.6 → 711.0 | 1,514 / 124 | 0 |
| B_Podil | 60 / 16.7 | **60 / 16.7** | 95 → 180 | 248.7 → 389.9 | 1,716 / 173 | 2 |
| C_Obolon | 60 / 16.8 | **60 / 16.8** | 38 → 158 | 142.5 → 384.5 | 1,169 / 122 | 0 |
| D_Holosiiv | 60 / 16.7 | **60 / 16.8** | 43 → 144 | 184.8 → 666.8 | 1,329 / 68 | 11 |
| E_LeftBank | 60 / 16.8 | **60 / 16.8** | 44 → 113 | 216.0 → 322.8 | 444 / 84 | 0 |
| F_DniproBridge | 60 / 16.7 | **60 / 16.8** | 44 → 117 | 187.7 → 323.4 | 1,005 / 86 | 6 |
| G_Nighttime | 60 / 16.7 | **60 / 16.8** | 115 → 188 | 315.6 → 711.0 | 1,514 / 124 | 0 |

All 7 routes achieved **0 frames > 33 ms** and **0 frames > 50 ms** (`59.5` min / 1% low on every route). `routes.cjs` capped also held **60 FPS** (`59.5` 1% low, `16.7–16.8 ms` p95/p99, `0` frames > 33/50 ms).

### Memory After 4× Multi-District Streaming Cycles (Post-GC)
| Metric | Baseline | Post-Rebase Phase 2 |
|---|---:|---:|
| JS heap (MB) | 13.1–13.3 | 15.5–15.6 (flat across all 4 cycles) |
| Backing storage (MB) | 113.6 | 146.3 (flat across all 4 cycles) |
| Geometries | 139 | 284–302 |
| Textures | 10 | 10 |
| Shader programs | 7 | 8 |
| Geometry buffers (MB) | 85.7 | 94.7 |

---

## Reproduction Commands

```bash
# Blender vegetation library + contact sheet
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/kyiv/blender/generate_trees.py

# Offline OSM extraction + citywide vegetation generation + verification
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/extract_environment.py
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/generate_vegetation.py
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/verify_environment.py

# Checks & tests
npm run typecheck
npm run build
node --test tools/kyiv/stream.test.mjs tools/kyiv/detail.test.mjs tools/kyiv/environment.test.mjs

# Browser profiling & screenshots (with Vite dev server running)
BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_profile.cjs capped docs/environment/phase2/metrics.json
BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_screenshots.cjs docs/environment/phase2
```

---

## Known Issues & Caveats
- Baseline camera `08_holosiiv_forest_ground.jpg` and `09_holosiiv_canopy_rooftop.jpg` are slightly obstructed / low-contrast against the distant grid terrain in Holosiiv where building density is sparse; revisit camera placement during Phase 3/8 verification.
- Road surfaces, street furniture, parked vehicles, moving traffic, and public transport are not yet implemented (Phases 3–6).
- Maidan Square lamps/fountains come from the existing hand-modeled `landmark_maidan_square` chunk and remain cleanly preserved.

## Next Step (Phase 3 — Street Furniture)
1. Create `tools/kyiv/blender/generate_props.py` exporting reusable Kyiv street furniture GLBs (`public/environment/street_props/`) and `~/Desktop/kyiv_map/kyiv_street_furniture.blend` (historic & modern LED lamps using the `141,326` mapped OSM `highway=street_lamp` points, Ukrainian DSTU 4100 traffic lights & road signs, bus/trolleybus stops, benches, bins, kiosks, and selected Metro entrances).
2. Extend `EnvironmentStreamer` and `EnvironmentColliders` to load `props_<tileId>.bin` on the existing `210 × 210 m` cell grid.
