# Kyiv Environment Implementation Progress (Task 6)

Last updated 2026-12-28 on `main` (`6fa87bc`); all Task 6 phases (1–8, including 6B and 6D) are merged.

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

### Phase 3 — Street Furniture & Urban Infrastructure ✅
- **Editable Blender Library:** `~/Desktop/kyiv_map/kyiv_street_furniture.blend` (`120 KB`, outside `public/`). Generated via `tools/kyiv/blender/generate_props.py`. Contact sheet: `docs/environment/blender/props_sheet.jpg`.
- **Exported Draco GLB Library:** `public/environment/street_props/` (**112 KB** total, `catalog.json` + 25 Draco GLBs with verified `COLOR_0` and `_PROP` attributes).
- **Offline OSM Extraction:** `tools/kyiv/environment/extract_props.py` → `~/Desktop/kyiv_map/osm_cache/kyiv_props.jsonl` (`street_lamp`: 141,583, `crossing`: 12,652, `bench`: 12,103, `waste_basket`: 4,728, `transit_stop`: 4,368, `cafe`: 2,344, `traffic_signals`: 1,648, `playground`: 1,648, `bicycle_parking`: 777, `recycling`: 620, `subway_entrance`: 270, `kiosk`: 215, `traffic_sign`: 78).
- **Citywide Placement & Verification:** `tools/kyiv/environment/generate_street_props.py` + `verify_props.py` generated and verified **all 249 tiles** (**188,505** props total, **144,739** street lamps, **3.22 MB** `public/world/environment/props_*.bin` + `props_manifest.json`):

| Prop kind | Count | Prop kind | Count |
|---|---:|---|---:|
| `lamp_residential` | 97,886 | `playground` | 1,503 |
| `lamp_avenue_single` | 32,012 | `traffic_light` | 1,476 |
| `zebra_crossing` | 10,411 | `bike_rack` | 659 |
| `sign_crossing` | 10,302 | `recycling_bin` | 490 |
| `bench_park` | 10,202 | `planter` | 403 |
| `lamp_park` | 9,057 | `cafe_umbrella` | 322 |
| `lamp_historic` | 5,604 | `bus_stop_metal` | 317 |
| `trash_bin` | 4,287 | `lamp_avenue_double` | 180 |
| `bus_stop_glass` | 2,691 | `metro_pavilion` | 175 |
| `bollard` | 170 | `utility_box` | 167 |
| `kiosk` | 142 | `sign_oneway` | 20 |
| `sign_priority` | 19 | `sign_speed` | 10 |

- **Runtime Implementation:**
  - `src/world/environment/EnvironmentTypes.ts` — added `KPRP_MAGIC`, `KPRP_VERSION`, prop catalog/manifest/cell/parsed types, `propDensity`, `propDistScale`.
  - `src/world/environment/StreetPropLoader.ts` — `parsePropsBinary`, `fetchPropManifest`, `fetchPropTile`, `PropLibraryLoader`.
  - `src/world/environment/PropStreamer.ts` — distance streamer (`loadRadius = 1500`, `unloadRadius = 2100`).
  - `src/shaders/streetProp.vert` & `src/shaders/streetProp.frag` — standard `ShaderMaterial`, linear→sRGB, painterly weave layers, aerial haze, night emissive glow.
  - `src/render/StreetPropRenderer.ts` — 25 `InstancedMesh` pools, cell frustum culling, quality distance/density scaling, zero per-frame allocations.
  - `src/render/EnvironmentLighting.ts` — 1-draw-call additive ground light pools under lamps within 190 m + feeds top-6 closest lamps into `wash.frag`'s `lantern`/`flare` uniforms at night (zero Three.js `PointLight`s).
  - `src/physics/EnvironmentColliders.ts` — extended with `setPropCatalog`, `addPropTile`, `removePropTile`; collides only large props (`colliderRadius > 0`) within `0–55 m` (hysteresis `> 70 m`, cap `120`).
  - `src/main.ts` — wired prop library, renderer, lighting, streamer, colliders, quality toggle, and `beforeunload` disposal.
  - `tools/kyiv/env_profile.cjs`, `tools/kyiv/env_screenshots.cjs`, `tools/kyiv/environment.test.mjs` — updated probes and added `KPRP`, `PropStreamer`, and large-prop-only collider unit tests.
- **Automated Verification:**
  - `npm run typecheck`: PASS
  - `npm run build`: PASS (50 modules, 620 ms, zero `.blend` files in `public/` or `dist/`)
  - `node --test tools/kyiv/stream.test.mjs tools/kyiv/detail.test.mjs tools/kyiv/environment.test.mjs`: **10/10 PASS**
  - `profile.cjs`: **10/10 crossings at 60 FPS**, `16.7–16.8 ms` p95, `16.8 ms` maxMs, **0 > 50 ms**
  - `routes.cjs capped docs/environment/phase3/routes_capped.json`: **60 FPS**, `59.5` 1% low, `16.7–16.8 ms` p95/p99, **0 > 33/50 ms**, flat `16.2–16.3 MB` JS / `136.1 MB` buffers / `337` geometries.
- **Visual Verification:** Captured 9 screenshots in `docs/environment/phase3/` (`01`, `02`, `03`, `04`, `05`, `07`, `13`, `15`, `16`). Fixed `16_nighttime_street_lamps` camera in `tools/kyiv/environment/baseline_cameras.json` (previously spawned underground at `x=-40, z=-560`; aligned to Maidan viewpoint `x=-60, agl=9, z=-560`) and re-captured cleanly.

### Phase 4 — Parked Vehicles ✅
> Superseded: the box-car library below was replaced by `tools/kyiv/blender/import_vehicles.py` (six downloaded models), and parked and moving car counts were halved.

- **Editable Blender Library:** `~/Desktop/kyiv_map/kyiv_vehicles.blend` (`136 KB`, outside `public/`). Generated via `tools/kyiv/blender/generate_vehicles.py`. Contact sheet: `docs/environment/blender/vehicles_sheet.jpg`.
- **Exported Draco GLB Library:** `public/environment/vehicles/` (**128 KB** total, `catalog.json` + 20 Draco GLBs across 10 European/Ukrainian vehicle types × 2 LODs with verified `COLOR_0` and `_VEH` attributes).
- **Citywide Placement & Verification:** `tools/kyiv/environment/generate_parking.py` + `verify_parking.py` generated and verified **all 249 tiles** (**337,891** parked vehicles: **87,914** surface parking lot + **249,977** curbside parallel, **6.64 MB** `public/world/environment/parked_*.bin` + `parked_manifest.json`):

| Vehicle type | Count | Vehicle type | Count |
|---|---:|---|---:|
| `sedan` | 71,358 | `suv` | 27,121 |
| `hatchback` | 67,235 | `compact_old` | 20,271 |
| `crossover` | 54,612 | `sedan_old` | 16,677 |
| `wagon` | 33,675 | `taxi` | 13,358 |
| `van_small` | 32,743 | `van_large` | 841 |

- **Runtime Implementation:**
  - `src/world/environment/EnvironmentTypes.ts` — added `KPRK_MAGIC`, `KPRK_VERSION`, vehicle quality preset fields (`vehicleLod0Dist`, `vehicleMaxDist`, `vehicleDensity`), and parked vehicle types.
  - `src/world/environment/ParkedVehicleLoader.ts` — `parseParkedBinary`, `fetchParkedManifest`, `fetchParkedTile`, `VehicleLibraryLoader`.
  - `src/world/environment/ParkedVehicleStreamer.ts` — velocity-prefetch distance streamer (`loadRadius = 1100`, `unloadRadius = 1600`, `maxPending = 2`).
  - `src/shaders/vehicle.vert` & `src/shaders/vehicle.frag` — per-instance Kyiv paint palette (16 colors), stylized glass Fresnel, painterly weave/stroke breakup, top-6 `lantern`/`flare` night pool lighting, night parking marker/taillight/taxi-sign glow, aerial haze.
  - `src/render/ParkedVehicleRenderer.ts` — 20 `InstancedMesh` pools (10 types × 2 LODs), cell frustum culling, distance LOD switching, quality density scaling, Euler `YXZ` terrain pitch/roll orientation, zero per-frame allocations.
  - `src/physics/contracts.ts`, `src/physics/RapierWorld.ts`, `src/physics/EnvironmentColliders.ts` — added `registerStaticCuboidCollider` (oriented Y-axis cuboid, tagged `'prop'`) and parked-vehicle collider lifecycle (`0–45 m`, hysteresis `> 60 m`, cap `60`). Zero changes to `src/player/`.
  - `src/main.ts` — wired vehicle library, renderer, streamer, collider hooks, `KeyG` quality toggle, and `beforeunload` disposal.
  - `tools/kyiv/env_profile.cjs`, `tools/kyiv/env_screenshots.cjs`, `tools/kyiv/environment.test.mjs` — added `parkedStreamer`/`visVehicles` probes and `KPRK` binary + streamer + cuboid collider unit test.
- **Automated Verification:**
  - `npm run typecheck`: PASS
  - `npm run build`: PASS (55 modules, 451 ms, zero `.blend` files in `public/` or `dist/`)
  - `node --test tools/kyiv/stream.test.mjs tools/kyiv/detail.test.mjs tools/kyiv/environment.test.mjs`: **11/11 PASS**
  - `routes.cjs capped docs/environment/phase4/routes_capped.json`: **60 FPS**, `59.5` 1% low, `16.7–16.8 ms` p95/p99, **0 > 33/50 ms**, flat `16.7 MB` JS / `139 MB` buffers / `357` geometries.
  - `profile.cjs`: **10/10 crossings at 60 FPS**, `16.7–16.8 ms` p95, `16.8 ms` maxMs, **0 > 50 ms**.
- **Visual Verification:** Inspected all 7 screenshots in `docs/environment/phase4/` (`01`, `03`, `05`, `10`, `11`, `12`, `15`). Cars align cleanly to curbs and parking lots with realistic Kyiv paint colors, terrain pitch/roll seating, zero clipping/floating, and `0` vehicles placed on Dnipro Bridge.

### Phase 5 — Moving Traffic ✅
- **Offline Routable Road Graph:** `tools/kyiv/environment/generate_road_graph.py` + `verify_road_graph.py` extracted **27,598** drivable ways and **1,648** `highway=traffic_signals` nodes from `kyiv-ukraine.osm.pbf` into **249 verified `KRGD` v1 tiles** (`public/world/traffic/road_*.bin` + `manifest.json`, **4.87 MB**):
  - **52,074** directed right-hand traffic lanes
  - **303,145** simplified/subdivided polyline points
  - **4,194** signalized lane ends
  - **667** bridge lanes (elevated via abutment fallback >= `9.5 m` over water so cars never submerge)
- **Runtime Implementation:**
  - `src/world/environment/EnvironmentTypes.ts` — added `KRGD_MAGIC`, `KRGD_VERSION`, `trafficMaxVehicles`, `trafficMaxDist` to quality presets (`low`: 90/360, `medium`: 150/460, `high`: 220/560, `ultra`: 260/680).
  - `src/world/traffic/RoadGraph.ts` — `parseRoadGraphBinary`, `fetchTrafficManifest`, `fetchRoadGraphTile`, `RoadGraph` (cross-tile adjacency via `startHash`/`endHash`), zero-alloc `sampleLanePose`, and `TrafficStreamer` (`900 m` load / `1400 m` unload).
  - `src/world/traffic/TrafficSignals.ts` — deterministic 48 s intersection cycle (`20 s` green, `3 s` yellow, `1 s` all-red per NS/EW phase) offset by `endHash`.
  - `src/world/traffic/TrafficSimulation.ts` — independent 20 Hz fixed-step car-following simulation (`MAX_AGENTS = 260`, pre-allocated pool, per-lane leader lookup, signal stopping, straight-continuation lane handoff, 35 s deadlock recovery, zero per-frame allocations).
  - `src/shaders/vehicle.frag` — extended `aInstMeta.a` (`<= 1.2` parked, `1.5..2.5` moving normal, `>= 2.5` moving braking with bright red brake lights day & night).
  - `src/render/TrafficRenderer.ts` — reuses Phase 4's `VehicleGeometrySet` (20 `InstancedMesh` pools, cap 64) + 1-draw-call additive ground headlight beam pool at night within `180 m` (zero `SpotLight`/`PointLight`s).
  - `src/physics/contracts.ts`, `src/physics/RapierWorld.ts`, `src/physics/VehicleColliders.ts` — added `registerKinematicCuboidCollider` and kinematic cuboid colliders for moving vehicles within `0–55 m` (hysteresis `> 70 m`, cap `24`). Zero changes to `src/player/`.
  - `src/main.ts` — wired `RoadGraph`, `TrafficStreamer`, `TrafficSimulation`, `TrafficRenderer`, `VehicleColliders`, `KeyG` quality toggle, and `beforeunload` disposal.
  - `tools/kyiv/env_profile.cjs`, `tools/kyiv/env_screenshots.cjs`, `tools/kyiv/environment.test.mjs` — added `trafficStreamer`/`visTraffic` probes and `KRGD`/signals/simulation/kinematic-collider unit test.
- **Automated Verification:**
  - `npm run typecheck`: PASS
  - `npm run build`: PASS (60 modules, 452 ms, zero `.blend` files in `public/` or `dist/`)
  - `node --test tools/kyiv/stream.test.mjs tools/kyiv/detail.test.mjs tools/kyiv/environment.test.mjs`: **12/12 PASS**
  - `routes.cjs capped docs/environment/phase5/routes_capped.json`: **60 FPS**, `59.5` 1% low, `16.7–16.8 ms` p95/p99, **0 > 33/50 ms**, flat `17.4–17.6 MB` JS / `140 MB` buffers / `377` geometries.
  - `profile.cjs`: **10/10 crossings at 60 FPS**, `16.7–16.8 ms` p95, `16.8 ms` maxMs, **0 > 50 ms**.
- **Visual Verification:** Inspected all 7 screenshots in `docs/environment/phase5/` (`01`, `05`, `12`, `13`, `14`, `15`, `20`). Moving traffic follows lanes cleanly, crosses bridge elevation cleanly (no submerged cars), and integrates with nighttime lighting.

### Phase 6 — Public Transport ✅
- **Editable Blender Library:** `~/Desktop/kyiv_map/kyiv_transit.blend` (`132 KB`, outside `public/`). Generated via `tools/kyiv/blender/generate_transit.py`. Contact sheet: `docs/environment/blender/transit_sheet.jpg`.
- **Exported Draco GLB Fleet:** `public/environment/transit/` (**80 KB** total, `catalog.json` + 12 Draco GLBs across 6 iconic Kyiv vehicles × 2 LODs, verified `COLOR_0` and `_VEH` attributes):
  - `bus_city` (MAZ-203 yellow solo bus, 3 doors, roof AC)
  - `bus_articulated` (MAZ-215 articulated accordion bus)
  - `trolleybus` (Bogdan T701 white/blue/yellow w/ twin slanted roof collector poles)
  - `marshrutka` (Bogdan A092 bright yellow minibus)
  - `tram_classic` (Tatra T3 crimson & cream w/ roof pantograph)
  - `tram_modern` (Pesa Fokstrot 71-414K 3-section charcoal & yellow w/ pantograph)
- **Offline Kyiv Transit Routes:** `tools/kyiv/environment/generate_transport.py` + `verify_transport.py` extracted **596** real Kyiv transit routes (**32,307** points, **2,272** snapped stops) from `kyiv-ukraine.osm.pbf` into `public/world/traffic/transit_routes.bin` (`KTRN` v1, **0.40 MB**):
  - `bus_city`: 207 · `marshrutka`: 145 · `trolleybus`: 133 · `tram_classic`: 53 · `bus_articulated`: 52 · `tram_modern`: 6
- **Runtime Implementation:**
  - `src/world/environment/EnvironmentTypes.ts` — added `KTRN_MAGIC`, `KTRN_VERSION`, `transitMaxVehicles`, `TransitCatalogEntry`, `TransitCatalog`.
  - `src/shaders/vehicle.frag` — added `part > 5.5` warm night-illuminated passenger cabin windows & amber route LED matrix glow.
  - `src/world/traffic/PublicTransport.ts` — `parseTransitBinary`, `fetchTransitRoutes`, `TransitLibraryLoader`, and `PublicTransportSimulation` (20 Hz fixed-step, `MAX_AGENTS = 80`, stop deceleration, `6 s` dwell, turnaround, zero per-frame allocations).
  - `src/render/PublicTransportRenderer.ts` — 12 `InstancedMesh` pools (6 types × 2 LODs, cap 24) + 1-draw-call additive night headlight beam pool within `220 m` (zero lights).
  - `src/physics/VehicleColliders.ts` — extended with `setTransitCatalog` and `updateTransit` activating kinematic cuboid colliders for moving transit within `0–60 m` (hysteresis `> 75 m`, cap `8`). Zero changes to `src/player/`.
  - `src/main.ts` — wired transit library, sim, renderer, collider hooks, `KeyG` quality toggle, and `beforeunload` disposal.
  - `tools/kyiv/env_profile.cjs`, `tools/kyiv/env_screenshots.cjs`, `tools/kyiv/environment.test.mjs` — added `visTransit` probe and `KTRN`/dwell/kinematic-collider test.
- **Automated Verification:**
  - `npm run typecheck`: PASS
  - `npm run build`: PASS (62 modules, zero `.blend` files in `public/` or `dist/`)
  - `node --test tools/kyiv/stream.test.mjs tools/kyiv/detail.test.mjs tools/kyiv/environment.test.mjs`: **13/13 PASS**
  - `routes.cjs capped docs/environment/phase6/routes_capped.json`: **60 FPS**, `59.5` 1% low, `16.7–16.8 ms` p95/p99, **0 > 33/50 ms**, flat `17.6–17.8 MB` JS / `141.8 MB` buffers / `384` geometries.
  - `profile.cjs`: **10/10 crossings at 60 FPS**, `16.7–16.8 ms` p95, `16.8 ms` maxMs, **0 > 50 ms**.
- **Visual Verification:** Inspected all 6 screenshots in `docs/environment/phase6/` (`04`, `05`, `06`, `13`, `15`, `20`). Clean alignment, zero floating/clipping, zero regressions.

---

## Performance Comparison (Apple M4 Pro, Chrome, 1512×982 @ 2x, Capped 60 Hz)

| Route | Baseline | P4 | P5 | P6 FPS / p95 ms | Draws (base → P5 → P6) | kTris (base → P5 → P6) | Props / Parked / Traffic / Transit | Cols |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A_Khreshchatyk | 60 / 16.7 | 60 / 16.7 | 60 / 16.7 | **60 / 16.7** | 115 → 236 → 240 | 315.6 → 815.0 → 817.8 | 268 / 114 / 73 / 2 | 3 |
| B_Podil | 60 / 16.7 | 60 / 16.8 | 60 / 16.7 | **60 / 16.8** | 95 → 221 → 226 | 248.7 → 478.4 → 479.2 | 258 / 57 / 100 / 3 | 14 |
| C_Obolon | 60 / 16.8 | 60 / 16.7 | 60 / 16.8 | **60 / 16.8** | 38 → 197 → 198 | 142.5 → 525.7 → 526.7 | 345 / 348 / 217 / 2 | 13 |
| D_Holosiiv | 60 / 16.7 | 60 / 16.7 | 60 / 16.7 | **60 / 16.8** | 43 → 167 → 166 | 184.8 → 675.9 → 675.8 | 49 / 21 / 7 / 0 | 14 |
| E_LeftBank | 60 / 16.8 | 60 / 16.7 | 60 / 16.7 | **60 / 16.7** | 44 → 157 → 159 | 216.0 → 509.8 → 510.5 | 233 / 625 / 191 / 5 | 54 |
| F_DniproBridge | 60 / 16.7 | 60 / 16.7 | 60 / 16.7 | **60 / 16.7** | 44 → 131 → 133 | 187.7 → 346.9 → 346.8 | 118 / 0 / 78 / 1 | 7 |
| G_Nighttime | 60 / 16.7 | 60 / 16.8 | 60 / 16.7 | **60 / 16.8** | 115 → 236 → 239 | 315.6 → 807.1 → 809.2 | 268 / 114 / 81 / 2 | 4 |

All 7 routes achieved **0 frames > 33 ms** and **0 frames > 50 ms** (`59.5` min / 1% low on every route).

### Memory After 4× Multi-District Streaming Cycles (Post-GC)
| Metric | Baseline | Phase 2 | Phase 3 | Phase 4 | Phase 5 | Phase 6 |
|---|---:|---:|---:|---:|---:|---:|
| JS heap (MB) | 13.1–13.3 | 15.5–15.6 | 16.3 | 16.7 | 17.5 | 17.8 (flat) |
| Backing storage (MB) | 113.6 | 146.3 | 150.1 | 153.0 | 154.0 | 155.8 (flat) |
| Geometries | 139 | 284–302 | 307–311 | 327–331 | 347 | 354–359 |
| Textures | 10 | 10 | 10 | 10 | 10 | 10 |
| Shader programs | 7 | 8 | 10 | 11 | 11 | 11 |
| Geometry buffers (MB) | 85.7 | 94.7 | 95.5 | 96.4 | 97.0 | 97.5 |

---

## Reproduction Commands

```bash
# Blender vegetation library + contact sheet
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/kyiv/blender/generate_trees.py

# Offline OSM extraction + citywide vegetation generation + verification
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/extract_environment.py
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/generate_vegetation.py
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/verify_environment.py

# Blender street furniture library + contact sheet
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/kyiv/blender/generate_props.py

# Offline OSM prop extraction + citywide generation + verification
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/extract_props.py
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/generate_street_props.py
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/verify_props.py

# Vehicle library from the Sketchfab downloads in ~/Desktop/kyiv_map/cars + contact sheet
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/kyiv/blender/import_vehicles.py -- --preview docs/environment/blender/vehicles_sheet.jpg

# Walking pedestrians from the Sketchfab downloads in ~/Desktop/kyiv_map/pedestrians + gait check
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/kyiv/blender/import_pedestrians.py
node --test tools/kyiv/pedestrians_walk.test.mjs

# Citywide parked vehicle generation + verification
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/generate_parking.py
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/verify_parking.py

# Citywide routable road graph generation + verification
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/generate_road_graph.py
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/verify_road_graph.py

# Blender public transport fleet + contact sheet
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/kyiv/blender/generate_transit.py

# Kyiv public transport route extraction + verification
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/generate_transport.py
~/Desktop/kyiv_map/.venv/bin/python tools/kyiv/environment/verify_transport.py

# Checks & tests
npm run typecheck
npm run build
node --test tools/kyiv/stream.test.mjs tools/kyiv/detail.test.mjs tools/kyiv/environment.test.mjs

# Browser profiling & screenshots (with Vite dev server running)
BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_profile.cjs capped docs/environment/phase6/metrics.json
BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_screenshots.cjs docs/environment/phase6
```

---

## Known Issues & Caveats
- Phase 8 resolved the Holosiiv camera obstructions in bookmarks 08 and 09. The original baseline remains available for comparison.
- Maidan Square lamps/fountains come from the existing hand-modeled `landmark_maidan_square` chunk and remain cleanly preserved.

## Full-map acceptance work (Phase 8)

See the [final verification report](phase8/README.md) for gameplay, camera, streaming and performance results.

## Integrated 6B street surfaces

The citywide surface layer adds 249 visual-only chunks (17,279,980 bytes) to the existing 271 world entries. The original environment streamers remain responsible for vegetation, street furniture, crossing stripes, lighting, parking, traffic, transit and their colliders. The new meshes supply 324,916 lane dashes, 4,504 instanced parking signs, approximately 1,079 km of sidewalk, 934 km of curbs, 149 km of cycleways and 4,207 km of paths and tracks. See [per-tile counts](streets.json) and [placement assumptions](../kyiv-environment-references.md#street-surface-overlay).

The additional GLBs use a 720 m load radius and a 1,050 m unload radius. The center retains its Blosm footways with differentiated materials. Street chunks declare a null collider URL. Other chunk types still require a collider file. The [editable street kit](kyiv_streets.blend) includes the earlier standalone prototypes. Only the parking sign is placed from that kit in the integrated build.

### Reproduce after updating base tiles, props or parked vehicles

Use the Python dependencies in tools/kyiv/requirements.txt. Run from the repository root and use a fresh staging directory. Preserve any local changes to the manifest before replacing it.

```sh
python tools/kyiv/extract_streets.py ~/Desktop/kyiv_map/osm_cache/kyiv-ukraine.osm.pbf /tmp/kv-street-data
python tools/kyiv/streets.py /tmp/kv-street-data /tmp/kv-staging
cp /tmp/kv-staging/kyiv_streets_*.glb /tmp/kv-staging/manifest.json public/world/
cp /tmp/kv-staging/streets.json docs/environment/
python tools/kyiv/verify.py public/world ~/Desktop/kyiv_map/osm_cache/kyiv-boundary.osm
python tools/kyiv/test_streets.py
node --test tools/kyiv/*.test.mjs
npm run typecheck
npm run build
```

Rebuild the editable library separately with `blender -b --factory-startup -P tools/kyiv/street_models.py -- /tmp/kyiv_streets.blend`. The GLB generator uses the Python prototypes directly. Manual Blender edits do not propagate automatically.

## 6D — Traffic signals, vehicle animation and transit corridors

Base `b478ac0` includes PR #5 and all 249 street layers. The work keeps the existing tile streamers, car and transit pools, 20 Hz simulation clocks and player physics. All route and road data stays local.

### Signals and queues

- The [pole audit](phase6d/signals.csv) traces all 72 previously unmatched poles and three false matches to OSM nodes. Of the original 72, 35 were on cycleways, 18 on service roads, two on construction ways and eight had no eligible public approach. The other nine lost their incoming links to the old 6 m lane cutoff. Keeping signal approaches down to 1 m restored those nine and added 92 directed lanes across the city. All previous lane records were retained. KRGD now has 52,166 lanes and 4,286 signalized ends.
- `RoadGraph` matches the generator's endpoint offset radii within 2 cm and uses facing to rank candidates. The stricter check rejected two additional cycleway signals and one service-road signal. With all 249 tiles resident, **1,410 of 1,476** poles bind. An offline comparison against the PBF confirmed the original node identity for every bound pole. The remaining 66 stay dark, as do poles awaiting streamed data. Graph changes refresh bindings with the camera stationary.
- `laneSignal` supplies the same fixed-step time, intersection identity and KRGD phase flag to the controller and the visible lenses. KRGD v1 includes lane parity in its CRC32 routing key. For signals only, the lane 1 key is converted to the corresponding lane 0 key. Pedestrian green follows the other group's green. This is an inferred crossing phase. A single mapped pole cannot represent every approach.
- Cars reserve their intended continuation within 35 m and blink for turns. The shader rolls tires and rims using interpolated travel and the vehicle generator's wheel dimensions. The simulation limits travel to the stop line and accounts for leaders across lane transitions, including same-tick merges. Recovery still removes agents after 35 seconds below 0.35 m/s.
- At unsignalized nodes, lane leaders compete before integration. The rule considers commitment, roundabout circulation, road class, time to arrival and waiting time. Blocked exits yield. The winner clears up to 6 m, shortened for closely spaced yield lines. Red on a short signal link holds cars upstream. One winner per node is conservative and can delay compatible movements. This does not model legal priority for every junction or vehicle body overlap.
- Three minutes per district at the ultra cap recorded 810, 688 and 104 connected signal transitions in central Kyiv, Podil and the Left Bank respectively, all without a red crossing. One central vehicle reached the 35 s timeout. The earlier pass recorded 2,074 transitions in total versus 1,602 now. These counts include changed routes and a larger graph. Slot reuse on unrelated roads is excluded.

### Transport and visual checks

- Rebuild with the road graph and transport generator commands above. The transport generator interpolates released road and ground surfaces at intervals up to 6 m along 59 tram and 133 trolleybus corridors. KTRN v1 contains 596 routes, 87,603 points and 2,287 stops in 1,081,800 bytes.
- Tram routes use only cached `railway=tram_stop` points within 8 m, favoring the closest in each 60 m cluster. Terminal stops leave half a vehicle length on the track. There are 368 tram stop projections and 366 distinct [boarding platforms](phase6d/platform.jpg). Platforms follow the local grade, avoid adjacent rails and trim around streamed metro entrances and shelters. Dimensions and boarding sides are inferred. Existing shelters were already excluded from the rail corridor and were left in place.
- The [Kontraktova rails](phase6d/track.jpg), platforms and [trolleybus wires](phase6d/wire.jpg) use three distance-culled instanced pools. The [collector tips](phase6d/collector.jpg) follow each wire segment 4.4 m behind the vehicle, including on bends and reverse journeys. The close-ups use controlled placement on routes 16 and 5. At endpoints the contact position clamps to the wire. Rigid pole length, supports, wire sag and exact rail contact on every grade are outside this approximation.
- The route panel renders the numeric KTRN reference. Stops use planar distance, matching offline projection, and vehicles dwell for six seconds at the projected centre in either direction. Inferred stops on other modes, numeric fallback IDs, simplified turnarounds and fixed vehicle bodies remain. This does not establish door-to-platform alignment or live service accuracy.
- Chrome close-ups with controlled inputs show [red](phase6d/lens1.jpg), [amber](phase6d/lens2.jpg), [green](phase6d/lens3.jpg), [route 18](phase6d/bus.jpg), and the car [before](phase6d/still.jpg) and [during a flash](phase6d/car.jpg). A stationary camera probe sampled one bound signal over 48 seconds and observed 20 green, 3 amber and 25 red samples. The diagnostic close-ups bypass post-processing. The corridor images use the in-game pipeline.

### Verification

The [final capped Chrome profile](phase6d/metrics.json) recorded 60 FPS on all seven environment routes, 16.7 ms p95 and no frames over 33.4 ms. Four post-GC streaming cycles held at 18.5 MB JS heap and 166.4–166.5 MB backing storage. These scripted paths measure this machine at the frame cap. Uncapped headroom and extended free-play endurance remain unmeasured.

Typecheck, production build, 28 Node tests, seven Python tests, and the KRGD and KTRN verifiers passed. Vite reported its large-chunk warning. To repeat the browser run, start Vite locally and run `BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_profile.cjs capped /tmp/kyiv-6d.json`. Use `node --test tools/kyiv/*.test.mjs` for the complete Node suite and `python -m unittest discover -s tools/kyiv -p 'test_*.py'` with the Kyiv dependencies for the Python tests.

## Phase 7 — Environmental polish (implemented)

See the [Phase 7 plan](PHASE_7.md). The first pass covers seasonal vegetation and lighting transitions.

- In `src/main.ts`, V blends from the current season mix over 1.5 seconds, and N fades between daylight and night over 1.2 seconds. `SeasonBlend`, `VegetationRenderer` and the shared wash uniforms keep foliage and park surfaces in sync. Immediate overrides remain available to capture tools.
- The vegetation shaders separate ground cover from chestnuts, preserve winter hedge volume, shrink winter-hidden flowers before removing them, and anchor directional gusts near the roots. The material binder excludes parking names from the park substring match.
- `PainterlyPipeline` supplies the same night amount to traffic and transit beams as to the world. `EnvironmentLighting` refreshes stationary lamp strength during fades. Foliage now responds to light direction and limits the combined brightness of overlapping pools.
- [Camera 17 captures](phase7/) cover Mariinsky Park in all four seasons by day and night. The first night pass exposed a saturated yellow crown. The [revised autumn view](phase7/17_summer_vegetation_autumn_night.jpg) retains shading. The park still has broad open stretches to inspect against placement data in 7.3. No world assets, Blender files or physics changed.

Typecheck, production build and 30 Node tests passed. Vite still warns about bundle size. Chrome passed the interrupted V/N check and captured eight views without console errors. With Vite running, reproduce using the following commands.

```sh
npm run typecheck
npm run build
node --test tools/kyiv/*.test.mjs
BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_screenshots.cjs docs/environment/phase7 17_summer seasons
```

### 7.2 — District and street lighting

[StreetLighting.ts](../../src/render/StreetLighting.ts) blends catalog warmth with soft geographic zones. Khreshchatyk and Podil lean amber, Holosiiv has a gentler warm bias, and the Obolon waterfront and eastern avenues lean cool. These approximate zones express visual preferences. They do not represent measured temperatures or district boundaries. Bulbs, instanced pools and local surface lighting use the same warmth input.

- Single-arm pools and nearby lights follow the fixture's scaled, rotated arm. Twin arms still share a central light. The wash compresses overlapping contributions. The street prop shader lights shelters and benches, varies kiosk opening by stable instance seed, and lifts zebra stripes at night. Lane dashes use a small night glow.
- The vehicle shader now reads the packed inverse squared radius consistently with the wash. The previous clamp effectively restricted street lamp response to one metre. Transit cabin glass has a softer warm response.
- [StreetGrade.ts](../../src/world/environment/StreetGrade.ts) samples shallow terrain via the physics interface when nearby instance buffers rebuild. Crossings and light pools tilt to the grade, fading to flat at 90 m and 70 m respectively. The existing offline street surface interpolator found a median 0.100 m gap between the road and 287 matched crossing origins in the center tile. The center correction is applied before the stripe model's own clearance. It restored the missing stripes on the kiosk slope. This is an approximation on uneven roads, bridges and where a prop blocks the terrain query.
- The [street bookmarks](../../tools/kyiv/environment/district_cameras.json) use explicit elevations near released fixtures. The original Holosiiv bookmark 08 landed below ground during inspection. The new Holosiiv view checks a residential edge. Phase 8 reframed both original forest views.
- Chrome captured seven paired views with six local lights and 21–116 pools per night view, within the 320-instance budget. The table links the actual game pipeline captures. Moving agents can vary across captures.

| View | Day | Night |
| --- | --- | --- |
| Chestnut avenue | [Day](phase7/districts/01_khreshchatyk_summer_day.jpg) | [Night](phase7/districts/01_khreshchatyk_summer_night.jpg) |
| Historic street | [Day](phase7/districts/03_podil_summer_day.jpg) | [Night](phase7/districts/03_podil_summer_night.jpg) |
| Bessarabska shelter | [Day](phase7/districts/05_shelter_summer_day.jpg) | [Night](phase7/districts/05_shelter_summer_night.jpg) |
| Waterfront | [Day](phase7/districts/07_obolon_summer_day.jpg) | [Night](phase7/districts/07_obolon_summer_night.jpg) |
| Holosiiv residential edge | [Day](phase7/districts/08_holosiiv_summer_day.jpg) | [Night](phase7/districts/08_holosiiv_summer_night.jpg) |
| Pozniaky crossing | [Day](phase7/districts/10_leftbank_summer_day.jpg) | [Night](phase7/districts/10_leftbank_summer_night.jpg) |
| Central kiosk | [Day](phase7/districts/21_kiosk_summer_day.jpg) | [Night](phase7/districts/21_kiosk_summer_night.jpg) |
| Bus 62 cabin | [Day](phase7/districts/bus_day.jpg) | [Night](phase7/districts/bus_night.jpg) |

The extra bus pair used a temporary camera beside a paused live agent to check cabin glass. It shows the distant vehicle model. Vehicle geometry, wheel contact and rigid bodies on hills remain outside the lighting pass.

**Verification.** Typecheck, production build, 33 Node tests and seven Python tests passed. Vite still warns about large chunks. The [capped Chrome profile](phase7/districts/metrics.json) held 60 FPS across seven routes, with p95 at 16.7–16.8 ms versus 16.7 ms in 6D and no frames over 33.4 ms. Four post-GC cycles measured 18.5–18.6 MB JS heap and 166.4–166.5 MB backing storage. These scripted routes do not establish uncapped headroom or extended gameplay stability.

With Vite running, reproduce the seven street pairs and profile from the project root.

```sh
BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_screenshots.cjs docs/environment/phase7/districts '' districts
BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_profile.cjs capped docs/environment/phase7/districts/metrics.json
```

### 7.3 — Density and distance transitions

The [baseline](phase7/vegetation/before.jsonl) and [updated measurements](phase7/vegetation/after.jsonl) cover six matching cameras on Low, Medium, High and Ultra. Each utilization figure is the busiest individual pool of that type divided by its capacity. In the baseline, tree pools peaked at 13.27%, ground plants at 0.68% and canopy clusters at 13.00%. After tuning they peaked at 13.28%, 2.24% and 14.00%. No pool cap changed.

[VegetationLod.ts](../../src/render/VegetationLod.ts) fits simplified meshes to each source variant's height and span. Seeded thresholds stagger switches. A narrow hysteresis band keeps the previous mesh during small camera reversals. The final mesh shrinks into the distant canopy. Individual clusters now grow in and taper out by distance instead of switching with a whole 210 m cell. The renderer refreshes on vertical motion and pitch changes, reuses instance buffers and updates only the active prefix after initial upload. [Runtime settings](ARCHITECTURE.md) now describe the actual presets.

Cells with at least three canopy clusters and 30 trees receive broader crowns and a deterministic selection of low plants around existing trunks. This is a woodland heuristic. It can also pick up densely planted waterfront cells. No additional colliders, map binaries or Blender assets are needed. The ground layer extends farther and fades near the edge. The park shader uses the existing brush atlas for broad color variation.

| High preset | Ground instances before | After | Canopy clusters before | After |
| --- | ---: | ---: | ---: | ---: |
| [Mariinsky Park](phase7/vegetation/park_high.jpg) | 34 | 49 | 119 | 126 |
| [Holosiiv trail](phase7/vegetation/forest_high.jpg) | 41 | 130 | 103 | 113 |
| Holosiiv canopy [before](phase7/vegetation/canopy_before.jpg) and [after](phase7/vegetation/canopy_high.jpg) | 51 | 149 | 212 | 231 |
| [Eastern forest](phase7/vegetation/pines_high.jpg) | 44 | 188 | 320 | 341 |
| [Obolon](phase7/vegetation/obolon_high.jpg) | 49 | 177 | 80 | 82 |
| [Maidan](phase7/vegetation/centre_high.jpg) | 0 | 0 | 77 | 82 |

These are submitted instances, including partially tapered geometry. Maidan has no mapped ground-cover records within 200 m of this bookmark. The landmark planting stays intact. Stable sampling can reduce a local count, as at Mariinsky on Low (6 to 4) and Medium (12 to 10). The tree meshes still change discretely, so small silhouette changes remain possible.

The [keyboard checks](phase7/vegetation/motion.jsonl) exercised a [Holosiiv walk](phase7/vegetation/walk_high.jpg) of about 13 m and a [swing across the tile boundary](phase7/vegetation/swing_high.jpg) of about 40 m on each preset. All four swings attached and crossed z = 1050. These short runs do not measure endurance.

With Vite running, reproduce the captures and the capped profile using the following commands. The screenshot tool prints one JSON record per view. The repository keeps representative frames.

```sh
export BASE_URL=http://127.0.0.1:5173/
node tools/kyiv/env_screenshots.cjs /tmp/kyiv-vegetation '' vegetation > /tmp/kyiv-vegetation.jsonl
node tools/kyiv/env_screenshots.cjs /tmp/kyiv-motion '' motion > /tmp/kyiv-motion.jsonl
node tools/kyiv/env_profile.cjs capped /tmp/kyiv-73.json
```

**Verification.** The [7.3 capped Chrome run](phase7/vegetation/metrics.json) matched the 60 FPS cap on every route with no frames over 33.4 ms. Across the seven routes, p95 ranged from 16.7 to 16.8 ms as in [7.2](phase7/districts/metrics.json). [6D](phase6d/metrics.json) measured 16.7 ms on each. Four post-GC cycles measured 18.6 MB JS heap and 166.6–166.7 MB backing storage, about 0.2 MB above 7.2 for backing storage. The expanded range can retain more tiles, including 12 versus 8 at the Holosiiv route endpoint. The cap limits conclusions about GPU headroom.

Typecheck, production build, 38 Node tests, seven Python tests and the interrupted season/night check with eight Mariinsky captures passed. Vite continues to warn about chunk size.

**Phase 8 follow-up.** See [final verification](phase8/README.md).

## Phase 6D follow-up after Phase 7

Based on merged Phase 7 at `8f0f85f`. This section supersedes the Phase 6D timing, recovery and transit descriptions above. KRGD, KTRN, GLBs, player movement, Phase 7 lighting and vegetation remain unchanged. The game uses the local [pole audit](phase6d/signals.csv) bundled by Vite. No runtime data service is required.

### Signals and intersection queues

- The full-city regression checks all 1,476 pole coordinates against the audit and the 249 released tiles. **1,410** bind to public approaches. The 37 cycleway, 19 service and eight missing-incoming-lane poles flash caution amber without displaying a walk indication. This is a visual fallback without observed Kyiv timing. Two construction poles stay off. While graph tiles are absent, ordinary poles remain dark and rebind on the next graph revision. A stationary-camera test covers both loading and unloading.
- The 60 s cycle gives each road axis 20 s green, 3 s yellow and 1 s all-red. Both axes stay red for 8 s of exclusive walk and 4 s of clearance. The timing and crossing assignment are inferred. KRGD has no pedestrian controller programs or protected turn arrows.
- Unsignalized through movements with nearly parallel or opposite headings and separate exits can share a junction. Roundabout circulation, commitment, road class, turn direction, arrival time and waiting time influence priority. Green admits through and right movements together, while left turns yield. All movements check exit room. These rules approximate conflicts using headings and lane identity. They do not resolve swept vehicle footprints or encode every legal priority.
- New cars cannot spawn ahead of a stationary queue on the same lane. After 10 s a blocked driver looks for a clear non-return exit. Recovery can recycle an immobilized agent or one member of a closed chain of blocked cars after 35 s. Signalized members must have waited at least 65 s. Waiting for a light alone cannot expire a car.

Three simulated minutes per district with the ultra cap gave the following results. Crossings count connected lane transitions at signalized ends. Wait measures consecutive time below 0.35 m/s.

| District | Signal crossings | Red or walk violations | Longest wait |
| --- | ---: | ---: | ---: |
| Central Kyiv | 728 | 0 | 53.0 s |
| Podil | 574 | 0 | 37.1 s |
| Left Bank | 102 | 0 | 42.0 s |

The 1,404 total is 12.4% below the original 1,602 with the shorter cycle. The first follow-up trial serialized green movements and reached 151.7 s of waiting on the Left Bank. The regression now requires a wait below one full cycle and at least 80 crossings in each of these specific fixtures.

Extending those same runs to ten minutes per district produced 2,174, 1,804 and 267 crossings respectively, again with no red or walk violations. Peak waits rose to 98.1, 37.1 and 98.5 s. Queues can span more than one cycle under sustained load. The longer regression checks for stalls lasting two cycles. These figures come from deterministic simulation fixtures.

### Transit and corridor geometry

- Fifteen routes share an endpoint with compatible entry and exit headings. Vehicles continue through these seams, with wrapped interpolation for track samples and collector contact. Other routes brake to a six-second layover. Trams hold their physical orientation and exchange headlights and tail lights. Road vehicles make a timed in-place half turn where the data lacks a return loop. This fallback cannot establish a drivable turning radius. Stops and service schedules outside the mapped data remain approximate.
- The [articulated bus](phase6d/articulated.jpg) and three-section modern tram sample separate route tangents at their GLB bellows in both LODs. The existing kinematic collision body stays rigid. Tight bends can still give a visible mismatch between the body and collider.
- The tram centre and deck use the same chord between bogie samples. Near wheels sample the paired rails independently. A shaded [centre doorway](phase6d/boarding.jpg) indicates boarding only on the side of a fitted platform with sufficient width at the doorway. This is a visual cue, without moving panels or a passenger interior. Before streamed shelter and metro clearance, **367 of 368** tram stop projections have a usable deck. On KTRN route index 580 at 1,527.85 m both sides fail the track clearance check. Streamed obstacles can shorten or suppress additional decks.
- [Reverse trolleybus contact](phase6d/reverse.jpg) uses the same offset polyline and sampled parabolic sag as the wires. Cantilever supports follow route vertices at approximately 28–34 m spacing, with shorter terminal spans. Sag peaks at 14 cm. Each collector searches up to 8 m of wire behind its roof attachment for the modeled rod length. Endpoints, tight bends and terminal rotation can limit reach. Supports have inferred roadside offsets and no surveyed foundations, obstacle clearance or collision. Overlapping route lines can still duplicate infrastructure.
- The three diagnostic Chrome views isolate the transit group without post-processing, using controlled placement on released route indices 242, 590 and 381 respectively. The normal game pipeline was exercised separately in the seven-route profile.

### Verification

Typecheck, production build, 47 Node tests, seven Python tests and both road and transit binary verifiers passed. Vite retains its large-chunk warning. Repeat the commands from the original Phase 6D section using the current dev server URL and `docs/environment/phase6d/followup.json` for the profile output.

The [final capped Chrome run](phase6d/followup.json) matched [Phase 7.3](phase7/vegetation/metrics.json) at 60 FPS on all seven routes, 16.7–16.8 ms p95 and no frames over 33.4 ms. Median draw calls rose by one in Holosiiv and on the Dnipro bridge and were unchanged elsewhere. Four post-GC cycles held at 18.8 MB JS heap and 167.3–167.4 MB backing storage, up about 0.2 MB and 0.7 MB respectively. The frame cap leaves GPU headroom unmeasured. The ten-minute simulation checks do not establish extended browser gameplay stability.

## Phase 8 — Final verification

[Final report and reproduction commands](phase8/README.md) · [Screenshots](phase8/screenshots/) · [Swing results](phase8/gameplay/swings.json)

- [x] Reframed Holosiiv 08 and 09 and removed the silent fallback for missing terrain.
- [x] Captured 20 bookmarks in four seasons, each by day and night. All 80 day/night brightness checks passed.
- [x] Verified 18 keyboard-driven swings across central Kyiv, Podil, Obolon, the Left Bank, Holosiiv and 13 bridges.
- [x] Completed [11 minutes 20 seconds of uninterrupted streaming](phase8/endurance.json) across 105 chunks on a scripted flight. Both laps held 60 FPS with no intervals over 33.4 ms.
- [x] Fixed traffic below bridge decks and reduced instance uploads. The [first uncapped run](phase8/before_upload_fix.json) had 12 intervals above 33.4 ms. The [final run](phase8/routes_uncapped.json) had none.
- [x] Compared both original route sets. [Seven capped routes](phase8/metrics.json) held 60 FPS. Uncapped averages were 152.7–169.3 FPS, 5.0–11.7% below the original. Four post-GC cycles held at 18.8–18.9 MB JS heap and 167.4 MB backing storage. The original environment used less memory.
- [x] Refreshed screenshots and documentation. Typecheck, build, 47 Node tests, 15 Python tests and five binary verifiers passed. Vite still reports a large bundle.

These checks cover local desktop Chrome. The gameplay runs were individual launches. Continuous player-controlled travel, mobile devices and longer-term memory behavior remain unverified.

## Final Environment Asset Inventory

Consolidated Section 25 deliverable summary across all merged Task 6 phases (1–8, including 6B street surfaces and 6D traffic/transit refinements).

| Category | Generated count | Notes |
|---|---:|---|
| Trees | 846,257 | Plus 67,265 distant forest canopy clusters |
| Shrubs / ground vegetation | 436,957 | Shrubs, hedges, reeds, undergrowth, grass, flowers, stumps, fallen branches |
| Street lamps | 144,739 | Across residential, avenue, park, and historic fixtures |
| Traffic signals | 1,476 | Poles (1,410 bound to public approaches, 64 amber fallback, 2 dark construction) |
| Road signs | 14,855 | 10,351 street-prop signs + 4,504 6B parking signs |
| Benches | 10,202 | `bench_park` |
| Bus stops | 3,008 | 2,691 glass + 317 metal shelters |
| Tram stops | 368 | Projected stops (366 distinct boarding platforms; 2,287 total snapped transit stops in KTRN) |
| Parked vehicles | 337,891 | 87,914 surface lots + 249,977 curbside |
| Road graph segments | 52,166 | Directed lanes (303,329 points, 667 bridge lanes) |
| Signalized lane ends (KRGD) | 4,286 | In `public/world/traffic/manifest.json` |
| Public transport routes | 596 | 207 city bus, 145 marshrutka, 133 trolleybus, 53 classic tram, 52 articulated bus, 6 modern tram |
| Active simulated vehicles (caps) | Low 120 / Medium 200 / High 290 / Ultra 340 | Traffic + transit: 90+30, 150+50, 220+70, 260+80 |
| Total environment asset size | 58.20 MB | 61,030,430 bytes (1.44 MB GLB libraries in `public/environment/`, 34.32 MB in `public/world/environment/`, 5.97 MB in `public/world/traffic/`, 16.48 MB in `public/world/kyiv_streets_*.glb`) |
