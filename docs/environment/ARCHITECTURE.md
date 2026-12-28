# Kyiv Environment Architecture (Phases 2–8)

This document locks down the technical contracts for vegetation, street furniture, parked vehicles, moving traffic, public transport, wind/seasonal animation, day/night lighting, and collision integration across the full ~825 km² Kyiv map.

---

## 1. Coordinate & Elevation Contracts

- **Projection:** exact same spherical transverse Mercator as `tools/kyiv/extract.py`:
  ```text
  +proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273
  ```
- **Game axes:** `x` = east (metres), `y` = up (metres above `DATUM = 91 m` HGT), `z` = `-north` (south, metres).
- **World tile grid:** 248 square `2100 × 2100 m` tiles (`grid_i_j`, `HALF = 1050`) plus the original Blosm `center` tile (`id = "center"`).
- **Terrain elevation snapping:**
  - Inside `CENTER`: exact barycentric height on `public/world/kyiv_center_visual.glb` (`Kyiv_Terrain` mesh, identical to `tools/kyiv/landmarks/kit.py:ground()`).
  - Outside `CENTER`: exact diagonal-split bilinear interpolation matching `tools/kyiv/build.py:streets()` (`STEP = 30 m`, `N = 70`).
  - Tree trunks apply a small root sink (`-0.15 m`, slightly deeper on slopes) so trunks never float across diagonal splits or steep Dnipro slopes.
- **Exclusion zones:**
  - Building footprints: OSM + Microsoft footprints (`kyiv-all.jsonl`) + Blosm center buildings.
  - Modeled landmarks: bounding polygons from `public/world/manifest.json` (`landmark_*`) and `tools/kyiv/landmarks/footprints.json` (including Maidan paved square & fountains).
  - Bridges: corridors from `tools/kyiv/landmarks/survey.json`.
  - Roads, railways, trams, parking lots, and open water (with reeds permitted only along shallow shoreline fringes).

---

## 2. Spatial Partitioning (`210 × 210 m` Cells)

Each `2100 × 2100 m` world tile is subdivided into an exact `10 × 10` grid of **`210 × 210 m` environment cells**:
- Exact integer divisor of `2100 m` tile bounds (zero seam overlap/gaps).
- Exact integer multiple of the `30 m` DEM grid (`7 × 7` DEM quads per cell).
- Ideal frustum-culling & LOD-batching granularity for GPU instancing (`InstancedMesh`).
- Every feature is assigned once by its `(x, z)` coordinate using `floor((coord + HALF) / 2100)` for tile and `floor(local / 210)` for cell, preventing duplicates across tile boundaries.

---

## 3. Binary Asset Formats

### 3.1 Vegetation Library (`public/environment/vegetation/`)
- Editable Blender source: `~/Desktop/kyiv_map/kyiv_vegetation.blend` (never inside `public/`).
- Draco-compressed GLBs exported per `(species, variant, lod)`:
  - `chestnut`, `linden`, `maple`, `poplar`, `birch`, `oak`, `pine`, `spruce`, `willow`, `locust`
  - 5 variations per species (`0..2` mature, `3..4` young)
  - 4 LODs per variation (`lod0`: 800–2500 tris, `lod1`: 250–700 tris, `lod2`: 50–150 tris, `lod3`: 4–30 tris)
  - Additional props: `shrubs/`, `grass/`, `flowers/`
- Catalog index: `public/environment/vegetation/catalog.json` listing URLs, species index (`0..9`), evergreen flag, triangle counts, base height/radius, and trunk collider radius.

### 3.2 Per-Tile Vegetation Binary (`public/world/environment/veg_<tileId>.bin`)
Compact little-endian binary format (`KVEG` v1):

```text
Header (32 bytes):
  uint32 magic        = 0x4745564B  ("KVEG")
  uint16 version      = 1
  uint16 cellGrid     = 10          (10x10 cells per 2100m tile)
  int32  originX      = tile min X (game metres)
  int32  originZ      = tile min Z (game metres)
  uint32 treeCount    = total tree instances in tile
  uint32 groundCount  = total shrub/grass/flower/undergrowth instances in tile
  uint32 clusterCount = total distant forest canopy cluster records
  uint32 reserved     = 0

Cell Directory (100 entries × 24 bytes = 2400 bytes):
  uint32 treeOffset
  uint32 treeCount
  uint32 groundOffset
  uint32 groundCount
  uint32 clusterOffset
  uint32 clusterCount

Tree Record (20 bytes, tightly packed):
  float32 x, y, z      (world metres, snapped to visual terrain)
  uint16  yawQ         (0..65535 -> 0..2*PI)
  uint16  scaleQ       (0..65535 -> 0.0..4.0)
  uint8   species      (0..9)
  uint8   variant      (0..4)
  uint8   colorVar     (0..255 -> -0.5..+0.5 subtle tint/hue shift)
  uint8   windPhase    (0..255 -> 0..2*PI)

Ground Vegetation Record (16 bytes):
  float32 x, y, z
  uint8   kind         (asset index in catalog.ground)
  uint8   yawQ8        (0..255 -> 0..2*PI)
  uint8   scaleQ8      (0..255 -> 0.25..2.5)
  uint8   colorVar     (0..255 -> tint/wind phase)

Distant Forest Cluster Record (16 bytes):
  float32 x, y, z      (center of canopy cluster)
  uint8   radiusQ      (0..255 -> 2..60 m)
  uint8   heightQ      (0..255 -> 2..40 m)
  uint8   dominantType (0=deciduous, 1=conifer, 2=mixed, 3=willow)
  uint8   colorVar     (0..255)
```

Tile manifest: `public/world/environment/manifest.json` lists available tile IDs, bounds, byte sizes, counts, and species totals.

---

## 4. Runtime Streaming, Rendering & Shader Architecture

### 4.1 Module Boundaries (`AGENTS.md` compliant)
- `src/world/environment/`: owns manifest/library/tile loading & streaming lifecycle (`EnvironmentTypes.ts`, `VegetationLoader.ts`, `EnvironmentStreamer.ts`).
- `src/render/VegetationRenderer.ts`: read-only consumer of resident cells; manages shared `THREE.InstancedMesh` pools per `(species, variant, lod)` and per ground asset, cell frustum culling, distance-based LOD transitions, quality-preset density scaling, zero per-frame allocations.
- `src/shaders/vegetation.{vert,frag}`: standard `THREE.ShaderMaterial` (WebGL2 shim matching `wash.{vert,frag}`) reusing `PainterlyPipeline.sharedUniforms`:
  - `_veg` (`vec2`): `x = windBendWeight [0..1]` (0 at trunk root, 1 at crown tip), `y = leafFlutterWeight [0..1]` (0 = bark, 1 = foliage).
  - `aInstMeta` (`vec4`): `x = windPhase`, `y = colorVar`, `z = speciesIndex` (−1 for ground and −2 for winter-hidden ground), `w = isEvergreen + 2 * woodland`.
  - GPU wind gusts sampled from world XZ + `time * wind`, attenuated from 160 to 420 m.
  - Seasonal uniforms (`uSeason`: `[spring, summer, autumn, winter]`) driving foliage palettes & winter deciduous leaf shrinkage without multiplying geometry memory.
  - Near-camera screen-door dither fade within `1.6 m` of camera so swinging through canopies stays clear.
  - Shares `strokeSheet`, `weave`, `sun`, `night`, `paint`, `tone`, `grade`, `mist`, `lantern`/`flare`, `air()`, and `halftone()` style parity with `wash.frag`.
- `src/physics/EnvironmentColliders.ts`: manages static Rapier cylinder colliders (tagged `'prop'`, anchor weight `0.45`) ONLY for mature tree trunks within `0–60 m` of the player (unload hysteresis `> 75 m`). Zero colliders for leaves, branches, shrubs, grass, or flowers.
- `src/player/`: remains 100% untouched (no `three` or Rapier imports).

### 4.2 Quality Presets (`Low | Medium | High | Ultra`)
| Preset | Tree mesh switches (m) | Tree taper (m) | Ground reach (m) | Ground fraction | Cluster reach (m) | Wind detail |
|---|---:|---:|---:|---:|---:|---:|
| Low | 100 / 200 / 360 | 650–950 | 80 | 0.35 | 1400 | 0.5 |
| Medium | 150 / 280 / 460 | 850–1250 | 125 | 0.65 | 1700 | 0.85 |
| High (default) | 200 / 360 / 560 | 960–1500 | 175 | 1.0 | 2100 | 1.0 |
| Ultra | 240 / 420 / 660 | 1150–1800 | 220 | 1.0 | 2600 | 1.0 |

Distances are horizontal. Mesh switches vary by tree seed and previous LOD. One byte per resident tree holds its last selection. Changing quality clears this history. Ground plants taper over the last 24% of their range. Forest clusters scale in from 75% to 100% of the third switch distance and scale out over the last 15% of their reach. Vegetation loads 100 m beyond the cluster reach, unloads 700 m beyond that load radius and retains velocity prefetch. See [EnvironmentTypes.ts](../../src/world/environment/EnvironmentTypes.ts) for the preset definitions.

---

## 5. Forward Compatibility (Phases 3–6)

- **Phase 3 (Street Furniture):** reuses `EnvironmentStreamer` tile/cell grid (`props_<tileId>.bin` under `public/world/environment/`) and `EnvironmentColliders` for poles/shelters/kiosks.
- **Phase 4 (Parked Vehicles):** reuses cell-level `InstancedMesh` pooling (`parked_<tileId>.bin`).
- **Phases 5–6 (Traffic & Public Transport):** adds `public/world/traffic/` road graph per tile + `TrafficSimulation` on a separate fixed step + kinematic vehicle colliders in `src/physics/VehicleColliders.ts` + `src/shaders/vehicle.{vert,frag}`.
