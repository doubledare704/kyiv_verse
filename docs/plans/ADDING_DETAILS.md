Here's a standalone prompt for another model, designed specifically for the current Kyiv game architecture. I've included district-specific vegetation, realistic Ukrainian street infrastructure, moving traffic, public transport, seasonal appearance and performance requirements.

---

# Task 6 — Improve vegetation, street furniture and traffic across Kyiv

## 1. Project context

You are working on an existing browser-based, open-world web-swinging game set in Kyiv, Ukraine.

**Project directory**

```text
/Users/oleksiiovdiienko/web_projects/kyiv_verse
```

**Blender source directory**

```text
/Users/oleksiiovdiienko/Desktop/kyiv_map/
```

**Existing Blender scene**

```text
~/Desktop/kyiv_map/kyiv_center.blend
```

### Technology stack

- Blender on macOS
- Blosm
- OpenStreetMap
- Three.js
- TypeScript
- Vite
- Rapier 3D physics
- Draco-compressed GLB assets
- Custom GLSL painterly rendering
- Apple M4 Pro development machine

Before making changes, read:

```text
AGENTS.md
PORTING.md
tools/kyiv/README.md
tools/kyiv/architecture.py
tools/kyiv/build.py
tools/kyiv/extract.py
tools/kyiv/center.py
tools/kyiv/glb.py
src/render/materialBinder.ts
src/shaders/wash.vert
src/shaders/wash.frag
public/world/manifest.json
public/world/coverage.json
```

Inspect the current implementations of world streaming, asset loading, rendering, physics, camera, player movement and day/night switching.

Check for any changes made since this prompt was prepared. Preserve existing work.

---

# 2. Current project state

The project already contains:

- Approximately 825 km² of Kyiv administrative territory.
- 248 generated terrain squares plus the original Blosm center.
- More than 180,000 generated building polygons and building parts.
- Real terrain elevation.
- OpenStreetMap building footprints.
- Additional Microsoft building footprints.
- Twelve procedural architectural styles.
- District-dependent building appearances.
- Procedural windows, balconies and façade details.
- Nighttime building illumination.
- Separate visual and collision geometry.
- Dynamic district streaming.
- Web-swinging, wall-running and rooftop movement.
- Custom painterly rendering with ink outlines and stylized shading.

The existing city performs at approximately 60 FPS on the development machine.

However, the environment still feels empty and static.

Streets lack sufficient greenery, traffic, lighting infrastructure, public transport and recognizable urban details.

## Primary objective

Transform Kyiv into a believable, living city that feels recognizable both from street level and while swinging hundreds of meters above the ground.

Preserve the existing architectural rendering style and performance.

Implement four connected systems:

1. Vegetation and natural environments.
2. Street furniture and urban infrastructure.
3. Moving traffic and public transportation.
4. Environmental animation and day/night behavior.

Cover the entire existing Kyiv map.

---

# 3. Reference research and geographic accuracy

Before generating assets, research real Kyiv streets and landscapes.

Use photographs and geographic data from:

- OpenStreetMap.
- Wikimedia Commons.
- Kyiv municipal open-data sources where available.
- Appropriately licensed street-level photography.
- Publicly available urban planning documents.
- Openly licensed transport datasets.
- Official public transport information.
- Appropriate aerial and vegetation datasets.

Search in Ukrainian and English.

Research the visual character of:

- Хрещатик.
- Майдан Незалежності.
- Поділ.
- Печерськ.
- Оболонь.
- Позняки.
- Осокорки.
- Троєщина.
- Голосіїв.
- Лісовий масив.
- Русанівка.
- Дарниця.
- Борщагівка.
- Солом'янка.
- Святошин.
- Дніпровські схили.
- Труханів острів.
- Гідропарк.

Create:

```text
docs/kyiv-environment-references.md
```

Document:

- Reference URLs.
- Data sources.
- Licensing.
- District-specific visual characteristics.
- Vegetation characteristics.
- Street infrastructure.
- Vehicle and transport references.
- Which information is geographically verified.
- Which information is procedurally inferred.

Use photographs as visual references for original assets.

Do not extract proprietary game assets or Google Maps photogrammetry.

Do not introduce runtime dependencies on external map services.

All geographic processing should happen offline.

---

# 4. Vegetation system

## 4.1. Realistic Kyiv vegetation

Kyiv should feel like a green European capital.

Vegetation must become a major component of the city's visual identity.

Create a reusable library of stylized, optimized tree and vegetation models in Blender.

### Required tree species

| Species | Ukrainian name | Typical appearance |
|---|---|---|
| Horse chestnut | Каштан | Broad rounded crown, recognizable leaves |
| Linden | Липа | Dense rounded urban canopy |
| Maple | Клен | Irregular spreading crown |
| Poplar | Тополя | Tall narrow silhouette |
| Birch | Береза | White bark, delicate foliage |
| Oak | Дуб | Large mature spreading canopy |
| Scots pine | Сосна | Tall trunk, irregular elevated crown |
| Spruce | Ялина | Dense conical silhouette |
| Willow | Верба | Drooping branches near water |
| Black locust | Робінія / акація | Light irregular foliage |

Verify local distribution using reference sources.

Create several variations for each major species.

Suggested minimum:

- Three mature variations.
- Two younger variations.
- Multiple crown shapes.
- Multiple trunk shapes.
- Controlled color variations.

Avoid identical rows of cloned trees.

### Additional vegetation

Create:

- Decorative shrubs.
- Hedges.
- Flower beds.
- Grass clusters.
- Tall grass.
- Riverbank reeds.
- Small bushes.
- Forest undergrowth.
- Fallen branches.
- Occasional tree stumps.
- Ground-level leaf clusters.

Use deterministic variation so vegetation stays in the same location when a tile reloads.

---

## 4.2. Kyiv-specific vegetation placement

Use actual OSM vegetation data whenever available.

Inspect and extract relevant tags:

```text
natural=tree
natural=tree_row
natural=wood
natural=scrub
natural=grassland
natural=wetland
natural=heath

landuse=forest
landuse=grass
landuse=meadow
landuse=orchard

leisure=park
leisure=garden
leisure=nature_reserve

barrier=hedge

genus=*
species=*
leaf_type=*
leaf_cycle=*
height=*
diameter_crown=*
```

Where data is incomplete, generate vegetation based on:

- District.
- Land use.
- Terrain slope.
- Proximity to roads.
- Proximity to buildings.
- Proximity to water.
- Forest boundaries.
- Residential density.
- Sidewalk dimensions.
- Available open space.

Preserve explicitly mapped trees wherever possible.

Do not place trees:

- Inside buildings.
- Inside roads.
- On railway tracks.
- In open water.
- Across entrances.
- Inside pedestrian crossings.
- Through bridges.
- On rooftops unless explicitly appropriate.
- In the middle of active parking spaces.
- On steep artificial retaining walls.

Use spatial indexing and exclusion polygons.

Snap tree trunks to actual terrain elevations.

---

## 4.3. District-specific natural environments

Each area should have a recognizable vegetation profile, subject to reference verification.

### Khreshchatyk and Maidan

- Iconic chestnut trees.
- Organized roadside planting.
- Large mature crowns.
- Decorative planting.
- Maintained flower beds.
- Urban tree pits.
- Short, controlled grass.

Research the current planting layout.

### Mariinsky Park and Pechersk

- Mature deciduous trees.
- Dense park vegetation.
- Sloping wooded terrain.
- Decorative landscaping.
- Formal park pathways.
- Historic park furniture.

### Dnipro slopes

- Dense layered vegetation.
- Irregular crowns.
- Mixed deciduous woodland.
- Natural-looking tree spacing.
- Shrubs and undergrowth.
- Visible transitions between terrain and canopy.

### Holosiivskyi National Nature Park

- Dense woodland.
- Mature oak and mixed forest.
- Natural forest clearings.
- Understory vegetation.
- Irregular forest edges.
- Appropriate trail clearances.

### Obolon

- Riverfront landscaping.
- Promenade trees.
- Open recreational lawns.
- Residential courtyard greenery.
- Riverside willows.
- Maintained hedges and landscaped paths.

### Pozniaky and Osokorky

- Younger residential trees.
- Landscaping around apartment complexes.
- Open grass areas.
- Lakeside vegetation.
- Reeds and wetland plants where appropriate.

### Troieshchyna and other residential estates

- Tall poplars.
- Mature apartment courtyard trees.
- Informal landscaping.
- Broad green road medians.
- Small playground greenery.

### Lisovyi and eastern forest areas

- Pine-dominated forest where supported by data.
- Tall straight trunks.
- Sandy ground variation.
- Woodland clearings.
- Mixed forest edges.

### Trukhaniv Island and Hydropark

- Natural riverbank vegetation.
- Willow trees.
- Reeds.
- Sandy beaches.
- Dense wooded sections.
- Open recreational spaces.

The objective is for players to recognize different districts from their vegetation and urban layout alone.

---

# 5. Vegetation rendering and optimization

Do not export hundreds of thousands of separate Blender tree objects into the existing city GLBs.

Implement a reusable vegetation library with GPU instancing.

Suggested architecture:

```text
public/environment/vegetation/
├── chestnut/
├── linden/
├── maple/
├── poplar/
├── birch/
├── oak/
├── pine/
├── spruce/
├── willow/
├── shrubs/
├── grass/
└── flowers/
```

Store per-tile vegetation placement separately.

Each instance may contain:

```text
position
rotation
scale
species
variation
colorVariation
windPhase
```

Prefer compact binary instance data where appropriate.

### Suggested level-of-detail system

| Distance | Representation |
|---|---|
| 0–35 m | Detailed trunk, major branches and foliage |
| 35–120 m | Simplified tree geometry |
| 120–350 m | Low-poly canopy and trunk |
| 350–900 m | Clustered canopy or optimized impostors |
| Beyond 900 m | Distant forest representation |

Adjust these ranges based on measurements.

### Suggested tree geometry budgets

| LOD | Triangles per tree |
|---|---:|
| LOD0 | 800–2,500 |
| LOD1 | 250–700 |
| LOD2 | 50–150 |
| LOD3 | 4–30 |

These are initial targets.

Dense forests require additional optimization.

Implement:

- `THREE.InstancedMesh` or equivalent batching.
- Spatially partitioned instance groups.
- Frustum culling.
- Distance-based density.
- Shared materials.
- Shared foliage textures.
- Stable LOD transitions.
- Efficient disposal during streaming.
- Appropriate shadow limits.
- Forest canopy clustering.

Avoid excessive transparent foliage overdraw.

Prefer stylized opaque foliage clusters or optimized alpha-tested foliage.

Do not create a separate draw call for every tree.

---

# 6. Street furniture and urban infrastructure

Create a reusable library of original Kyiv-specific urban props.

Model these in Blender where custom geometry is needed.

Use real reference photographs to establish the correct proportions, colors and design.

## 6.1. Street lighting

Create several types of street lamps.

### Historic center

- Decorative metal lamp posts.
- Ornamental bases.
- Historic lantern-style fixtures.
- Park lighting.
- Architectural plaza lighting.

### Major roads

- Tall single-arm lamps.
- Double-arm median lamps.
- Modern LED fixtures.
- Straight and curved poles.
- Lighting near intersections.

### Residential areas

- Simpler metal lamp posts.
- Older concrete utility poles.
- Courtyard lighting.
- Pedestrian pathway lamps.

### Parks and embankments

- Decorative park lanterns.
- Short pedestrian lights.
- Promenade lighting.
- Low-level bollard lighting.

Place actual mapped lamps first.

Use:

```text
highway=street_lamp
lit=yes
lamp_type=*
light:method=*
```

Where individual lamp positions are missing, infer placement using road classification, sidewalk geometry and street width.

Use plausible spacing with controlled variation.

Avoid placing poles in traffic lanes or through tree trunks.

---

## 6.2. Traffic infrastructure

Create:

- Traffic lights.
- Pedestrian traffic lights.
- Countdown displays where appropriate.
- Road signs.
- Direction signs.
- Speed limit signs.
- Pedestrian crossing signs.
- One-way signs.
- Priority road signs.
- No-entry signs.
- Parking signs.
- Lane direction signs.
- Roadside guardrails.
- Concrete barriers.
- Bollards.
- Pedestrian safety fences.
- Traffic islands.
- Curbs.
- Raised pedestrian crossings.
- Zebra crossings.
- Stop lines.
- Lane markings.
- Direction arrows.
- Bus lane markings.
- Bicycle lane markings.

Use Ukrainian road infrastructure references.

Avoid importing American-style traffic signs or road markings.

Use actual OSM data where available:

```text
highway=traffic_signals
highway=crossing
crossing=*
traffic_sign=*
traffic_signals=*
motor_vehicle=*
oneway=*
lanes=*
turn:lanes=*
maxspeed=*
barrier=*
kerb=*
sidewalk=*
cycleway=*
```

Road markings must align with visible road surfaces and traffic lanes.

Avoid Z-fighting.

---

## 6.3. Public transport infrastructure

Create recognizable Kyiv transport assets.

### Bus and trolleybus stops

- Glass shelters.
- Older metal shelters.
- Benches.
- Route information boards.
- Stop signs.
- Advertising panels with fictional artwork.
- Accessible boarding areas.
- Bus bays where appropriate.

### Tram infrastructure

- Tracks.
- Raised or embedded rails.
- Dedicated tram corridors.
- Platforms.
- Tram stops.
- Overhead wire supports.
- Contact wires.
- Turning loops where represented by source data.

### Trolleybus infrastructure

- Overhead contact wires.
- Support poles.
- Cable supports.
- Direction changes at intersections.
- Simplified junction wiring.

### Metro entrances

Research and create recognizable Kyiv Metro entrance types:

- Underground pedestrian passage entrances.
- Exterior staircases.
- Railings.
- Canopies.
- Entrance pavilions.
- Recognizable metro identification signs.

Prioritize locations near:

- Maidan Nezalezhnosti.
- Khreshchatyk.
- Teatralna.
- Palats Sportu.
- Ploshcha Ukrainskykh Heroiv.
- Arsenalna.
- Kontraktova Ploshcha.
- Poshtova Ploshcha.
- Olimpiiska.
- Obolon.
- Pozniaky.

Use verified coordinates and appropriate entrance types.

Do not build complete underground metro interiors during this phase.

---

## 6.4. Everyday urban objects

Create and distribute:

- Park benches.
- Public rubbish bins.
- Recycling containers.
- Residential dumpsters.
- Bicycle racks.
- Parked bicycles.
- Bollards.
- Fire hydrants where locally appropriate.
- Utility cabinets.
- Electrical boxes.
- Manhole covers.
- Drainage grates.
- Public information boards.
- Street kiosks.
- Small coffee stands.
- Outdoor café tables.
- Café umbrellas.
- Planters.
- Newspaper stands where appropriate.
- Advertising billboards.
- Building entrance stairs.
- Residential fences.
- Low courtyard walls.
- Garage structures.
- Playground equipment.
- Outdoor exercise equipment.
- Football and basketball courts.

Create several variations of commonly repeated props.

Include subtle imperfections:

- Slight paint variation.
- Weathering.
- Faded surfaces.
- Minor alignment variation.
- Different construction periods.
- Different material finishes.

Avoid excessive clutter.

---

# 7. Improve street surfaces and pedestrian areas

The existing city must support believable street-level movement.

Inspect the current road-generation implementation.

Improve:

- Asphalt road geometry.
- Lane separation.
- Sidewalks.
- Curbs.
- Road medians.
- Parking areas.
- Pedestrian squares.
- Crosswalks.
- Bicycle lanes.
- Driveways.
- Public transport lanes.
- Residential access roads.
- Park paths.

Use shared procedural materials for:

- Asphalt.
- Concrete.
- Cobblestones.
- Granite paving.
- Brick paving.
- Painted markings.
- Gravel.
- Dirt paths.
- Sand.
- Grass.

### District-specific street materials

Examples to investigate:

- Historic paving in Podil.
- Large paving slabs around Maidan.
- Broad asphalt avenues in residential districts.
- Decorative embankment paving in Obolon.
- Woodland trails in Holosiiv.
- Commercial and residential courtyard paving.

Use real-world width and surface metadata when available.

### Important elevation requirements

Roads must follow the terrain without:

- Floating sections.
- Underground sections.
- Excessive clipping.
- Abrupt elevation changes.
- Intersections with buildings.
- Visible gaps between tiles.

Handle roads with:

```text
bridge=yes
tunnel=yes
layer=*
embankment=yes
cutting=yes
```

Do not simply project elevated bridges onto terrain or water.

Inspect the current implementation's limitations before enabling vehicle movement across such structures.

Generate appropriate elevated road surfaces and simplified colliders where routing requires them.

---

# 8. Moving traffic system

## 8.1. Overall objective

Implement believable road traffic throughout Kyiv.

The city should feel inhabited when the player:

- Stands on a rooftop.
- Swings along Khreshchatyk.
- Runs through a residential district.
- Crosses a bridge.
- Looks down from a skyscraper.
- Travels along a major avenue.
- Explores at night.

Traffic is an environmental simulation.

Prioritize visual credibility and smooth performance.

A full microscopic transport simulator is unnecessary.

---

## 8.2. Vehicle asset library

Create original, optimized vehicle models inspired by common Ukrainian and European vehicle categories.

### Passenger vehicles

- Compact hatchbacks.
- Sedans.
- Station wagons.
- Crossovers.
- SUVs.
- Electric vehicles.
- Older compact cars.
- Older box-shaped sedans.
- Premium sedans.
- Taxis.

### Commercial vehicles

- Small delivery vans.
- Large delivery vans.
- Pickup trucks.
- Box trucks.
- Refrigerated trucks.
- Construction trucks.
- Garbage trucks.
- Utility vehicles.

### Public transport

- Standard city buses.
- Articulated city buses.
- Trolleybuses.
- Articulated trolleybuses.
- Yellow minibuses and marshrutkas.
- Older Kyiv-style trams.
- Modern low-floor trams.

### Additional vehicles

- Motorcycles.
- Scooters.
- Bicycles.
- Occasional emergency vehicles.

Use generic original vehicle designs with believable proportions.

Do not copy protected vehicle models from commercial games.

Use fictional license plates and fictional advertising.

### Recommended vehicle complexity

| Vehicle | LOD0 | LOD1 | LOD2 |
|---|---:|---:|---:|
| Passenger car | 1,500–4,000 | 400–1,000 | 60–200 |
| Van | 2,000–4,500 | 500–1,200 | 80–250 |
| Bus | 3,000–7,000 | 800–2,000 | 150–400 |
| Tram | 4,000–10,000 | 1,200–3,000 | 200–600 |

Adjust after profiling.

Vehicle models should include:

- Recognizable body silhouettes.
- Wheels.
- Windows.
- Headlights.
- Brake lights.
- Turn indicators.
- Bumpers.
- Side mirrors for close-detail models.
- Simplified interiors where visible.
- Appropriate door geometry for public transport.

Use shared materials and per-instance colors.

---

# 9. Traffic network generation

Generate a routable road network offline using OpenStreetMap data.

Do not move vehicles along arbitrary straight lines between random geographic points.

Extract and process:

```text
highway=*
oneway=*
lanes=*
lanes:forward=*
lanes:backward=*
turn:lanes=*
junction=*
maxspeed=*
access=*
motor_vehicle=*
service=*
bridge=*
tunnel=*
layer=*
surface=*
busway=*
public_transport=*
railway=tram
route=bus
route=trolleybus
route=tram
```

Preserve OSM node and way connectivity where useful.

Generate:

- Directed road graph.
- Lane centerlines.
- Intersection connectors.
- Road widths.
- Stop lines.
- Turning paths.
- Roundabout connectivity.
- Junction priorities.
- Traffic signal groups.
- Speed limits.
- Bus and tram routes.
- Tile-boundary connections.

Respect right-hand traffic.

Correctly handle:

- One-way streets.
- Divided roads.
- Multi-lane avenues.
- Roundabouts.
- Multi-level interchanges.
- Bridges.
- Tunnels.
- Service roads.
- Tram corridors.
- Pedestrian-only areas.

Cars must remain on appropriate road surfaces.

Avoid:

- Driving through buildings.
- Driving across parks.
- Driving on sidewalks.
- Crossing the Dnipro without a bridge.
- Driving in opposing lanes.
- Abrupt teleportation.
- Impossible turns.
- Vehicles stacking inside each other.
- Vehicles spawning directly in front of the player.

Use smooth lane-following curves.

Generate compact road graph data per tile with stable identifiers across tile boundaries.

---

# 10. Traffic behavior

Implement lightweight deterministic vehicle agents.

Suggested agent state:

```ts
interface TrafficAgent {
  id: number
  vehicleType: number
  laneId: number
  distanceAlongLane: number
  speed: number
  desiredSpeed: number
  acceleration: number
  routeIndex: number
  colorVariant: number
  state: TrafficState
}
```

Adapt to the existing project architecture.

### Required behavior

- Smooth acceleration.
- Smooth braking.
- Speed-limit awareness.
- Following distance.
- Basic collision avoidance.
- Stopping at red lights.
- Waiting behind stopped vehicles.
- Turning at intersections.
- Following roundabout direction.
- Basic congestion.
- Appropriate vehicle spacing.
- Brake light activation.
- Turn indicator activation.
- Realistic steering orientation.
- Wheel rotation.
- Stable movement on hills.

Use a lightweight car-following model.

Avoid expensive all-pairs vehicle checks.

Use:

- Lane-based vehicle ordering.
- Spatial indexing.
- Neighbor lookup.
- Fixed-frequency simulation.
- Interpolated rendering.
- Object pools.
- Reusable typed arrays where beneficial.

Traffic must remain stable during temporary frame drops.

Traffic signals and vehicle behavior should use the same simulation clock.

Avoid deadlocks at intersections.

Implement recovery for vehicles that become permanently stuck.

---

## 10.1. Traffic density by location

Use road classes and district characteristics to influence density.

### Khreshchatyk and city center

- Moderate to heavy traffic where motor vehicles are permitted.
- Taxis.
- Passenger vehicles.
- Delivery vans.
- Public transport.
- Congestion around major intersections.

### Major avenues

- Higher traffic density.
- Multiple lanes.
- Commercial vehicles.
- Buses.
- More continuous movement.

### Residential streets

- Reduced speeds.
- Lower moving traffic density.
- More parked cars.
- Occasional delivery vehicles.
- Residential access traffic.

### Industrial areas

- Trucks.
- Vans.
- Commercial traffic.
- Lower pedestrian-oriented decoration.

### Parks and pedestrian zones

- No ordinary through traffic.
- Appropriate restricted access.
- Occasional service vehicles only where justified.

### Bridges

- Continuous directional traffic.
- Appropriate lane speeds.
- Stable movement between banks.
- Accurate elevation and alignment.

Use verified road restrictions where available.

---

# 11. Parked vehicles

Parked vehicles are important for convincing street-level environments.

Generate parked cars using:

```text
amenity=parking
amenity=parking_space
parking=*
parking:lane=*
parking:left=*
parking:right=*
parking:both=*
```

Supplement incomplete data using suitable roadside and courtyard areas.

Support:

- Parallel parking.
- Perpendicular parking.
- Angled parking.
- Residential parking lots.
- Shopping center parking.
- Apartment courtyard parking.
- Underground parking entrances.

Use deterministic placement with controlled variation.

Ensure parked vehicles:

- Rest on the road surface.
- Follow terrain orientation.
- Avoid intersecting buildings.
- Avoid blocking entrances.
- Avoid crossing pedestrian paths.
- Avoid overlapping moving traffic lanes.
- Avoid other parked vehicles.

Use instanced rendering.

Distant parked cars should require minimal processing.

---

# 12. Public transportation simulation

Create recognizable moving Kyiv public transportation.

Use open route information if available.

Prioritize routes visible from common gameplay areas.

### Buses

- Follow appropriate routes.
- Stop at bus stops.
- Decelerate before arriving.
- Remain stopped briefly.
- Accelerate smoothly.
- Display route numbers.
- Activate interior lighting at night.

### Trolleybuses

- Follow verified trolleybus corridors.
- Include roof-mounted current collectors.
- Align visually with overhead infrastructure.
- Use simplified contact-wire behavior.

### Trams

- Follow mapped tram tracks.
- Remain aligned with rail geometry.
- Stop at appropriate platforms.
- Navigate curves smoothly.
- Support articulated vehicle segments where practical.
- Include illuminated route displays.

### Marshrutkas

- Use recognizable yellow minibus styling.
- Follow suitable routes.
- Stop at appropriate locations.
- Remain visually distinguishable from standard buses.

Do not claim exact live schedules.

Static route data and believable simulated schedules are sufficient.

Do not require a runtime public transport API.

---

# 13. Environmental animation

## 13.1. Wind

Implement lightweight GPU-driven vegetation movement.

Support:

- Gentle canopy movement.
- Leaf movement.
- Grass movement.
- Shrub movement.
- Small branch movement.
- Slight variation between trees.
- Coherent gusts across neighboring vegetation.

Use:

- World position.
- Shared time uniforms.
- Per-instance wind phase.
- Vertex height.
- Vertex stiffness.
- Directional wind parameters.

Keep trunks grounded.

Avoid moving trees as rigid objects.

Avoid CPU updates for individual leaves.

### Desired visual behavior

- Subtle motion during ordinary gameplay.
- Stronger movement during occasional gusts.
- Visible movement when standing still.
- Stable appearance during high-speed swinging.
- Reduced animation complexity at distance.

---

## 13.2. Seasonal appearance

Prepare the vegetation system to support seasonal variation through palettes, shader uniforms and reusable assets.

Implement at least a configurable season setting.

Prioritize summer as the default fully polished appearance.

### Spring

- Fresh light-green leaves.
- Flowering chestnuts where seasonally appropriate.
- Bright grass.
- Flower beds.

### Summer

- Dense green foliage.
- Deep park greenery.
- Warm sunlight.
- Strong tree shadows.

### Autumn

- Yellow chestnut leaves.
- Orange and red maples.
- Golden birches.
- Brown leaf litter.
- Reduced crown density where appropriate.

### Winter

- Leafless deciduous trees.
- Evergreen forests.
- Muted vegetation.
- Disabled summer flower beds.

Snow accumulation and full weather simulation can remain a later phase.

Keep the implementation extensible without multiplying asset memory unnecessarily.

---

# 14. Day and night integration

The existing game already supports day/night switching.

Integrate all new environment systems with it.

### Daytime

- Natural vegetation colors.
- Subtle canopy shadows.
- Visible road markings.
- Appropriate vehicle reflections.
- Unlit street lamps.
- Normal vehicle behavior.

### Nighttime

- Illuminated street lamps.
- Warm light around historic streets.
- Cooler modern road lighting.
- Illuminated bus shelters.
- Traffic signals.
- Vehicle headlights.
- Brake lights.
- Turn indicators.
- Bus interiors.
- Tram interiors.
- Route displays.
- Selective kiosk lighting.

### Performance requirements

Do not create thousands of individual Three.js point lights.

Prefer:

- Emissive materials.
- Shared lighting shaders.
- Instanced light sprites.
- Ground-projected light pools.
- Lightweight headlight cones.
- Distance-based lighting.
- A small pool of nearby dynamic lights where necessary.

Avoid excessive bloom.

Street lighting should improve nighttime navigation and reinforce the painterly appearance.

---

# 15. Gameplay and collision integration

This is a web-swinging game. Environment assets must support enjoyable movement.

Inspect:

```text
src/physics/
src/player/
src/camera/
src/world/
```

### Trees

- Use simplified trunk colliders for nearby significant trees.
- Avoid individual leaf and branch colliders.
- Keep canopies visually permeable where appropriate.
- Prevent the camera from becoming trapped inside foliage.
- Consider fading obstructing foliage near the player.
- Allow suitable mature trees to become optional web anchors if compatible with the existing swing mechanics.

### Street furniture

Use simplified collision geometry for:

- Large poles.
- Bus shelters.
- Kiosks.
- Significant barriers.
- Large planters.
- Major urban structures.

Avoid frustrating collisions with:

- Small signs.
- Grass.
- Flowers.
- Tiny bins.
- Decorative details.
- Thin overhead wires.
- Small branches.

### Moving vehicles

Implement lightweight collision behavior for nearby moving vehicles.

Use Rapier kinematic bodies or an equally appropriate integration through the existing physics layer.

Support:

- Player landing on nearby vehicle roofs where feasible.
- Stable movement with vehicle surfaces.
- Camera collision handling.
- Reasonable collision response.
- No invisible vehicle colliders after despawning.
- No traffic-induced player launches caused by unstable physics.

Avoid simulating every vehicle as a full dynamic rigid body.

Faraway vehicles should remain visual traffic agents.

### Architecture boundaries

Preserve the project's existing rules:

- `player/` must remain engine-agnostic.
- `render/` must not modify physics state.
- `world/` owns world asset lifecycle.
- `physics/` owns collision integration.
- No gameplay raycasts against visual building meshes.
- Existing player physics must remain fixed at 60 Hz.
- Traffic simulation may use an independent lower-frequency fixed step with interpolation.

---

# 16. Streaming and performance architecture

The entire city must remain playable.

Implement environment streaming around the player's current position and movement direction.

### Suggested simulation ranges

| Distance from player | Environment behavior |
|---|---|
| 0–60 m | Detailed props, close traffic, active collision |
| 60–150 m | Full vegetation, moving traffic, simplified props |
| 150–350 m | Reduced vegetation detail, simplified moving traffic |
| 350–800 m | Tree canopies, distant traffic, major infrastructure |
| 800–1,500 m | Forest masses and prominent environmental silhouettes |
| Beyond 1,500 m | Minimal environmental representation |

These are initial ranges. Tune them after profiling.

### Suggested traffic levels

| Distance | Simulation |
|---|---|
| 0–100 m | Detailed vehicle behavior and nearby collision |
| 100–300 m | Lane following and intersection behavior |
| 300–600 m | Simplified traffic movement |
| Beyond 600 m | Optional low-cost visual approximation |

Use separate environment cells within the existing large geographic tiles if necessary.

Consider cell sizes around 64–256 meters after measuring culling and streaming behavior.

### Mandatory optimization principles

- GPU instancing.
- Shared geometry.
- Shared materials.
- Object pooling.
- Compact instance buffers.
- Spatial partitioning.
- Frustum culling.
- Distance-based detail.
- Deterministic procedural generation.
- Asynchronous asset loading.
- Incremental instance creation.
- Controlled upload budgets.
- Asset disposal.
- No per-frame generation of entire districts.
- No unnecessary per-frame allocations.
- No permanent CPU simulation of every vehicle in Kyiv.

Prevent sudden environment appearance when moving at swinging speed.

Use movement-direction prefetching and appropriate unload hysteresis.

Ensure there are no visible vegetation or road seams at tile boundaries.

---

# 17. Suggested file organization

Adapt to the actual project architecture.

```text
tools/kyiv/
├── environment/
│   ├── extract_environment.py
│   ├── generate_vegetation.py
│   ├── generate_street_props.py
│   ├── generate_parking.py
│   ├── generate_road_graph.py
│   ├── generate_transport.py
│   └── verify_environment.py
└── blender/
    ├── generate_trees.py
    ├── generate_props.py
    ├── generate_vehicles.py
    └── export_environment.py

src/
├── world/
│   ├── environment/
│   │   ├── EnvironmentStreamer.ts
│   │   ├── VegetationLoader.ts
│   │   ├── StreetPropLoader.ts
│   │   └── EnvironmentTypes.ts
│   └── traffic/
│       ├── RoadGraph.ts
│       ├── TrafficSimulation.ts
│       ├── TrafficSignals.ts
│       ├── VehiclePool.ts
│       └── PublicTransport.ts
├── render/
│   ├── VegetationRenderer.ts
│   ├── StreetPropRenderer.ts
│   ├── TrafficRenderer.ts
│   └── EnvironmentLighting.ts
├── physics/
│   ├── EnvironmentColliders.ts
│   └── VehicleColliders.ts
└── shaders/
    ├── vegetation.vert
    ├── vegetation.frag
    ├── vehicle.vert
    └── vehicle.frag

public/
├── environment/
│   ├── vegetation/
│   ├── vehicles/
│   ├── street_props/
│   ├── materials/
│   └── textures/
└── world/
    ├── environment/
    ├── traffic/
    └── manifest.json
```

Keep editable Blender source files outside `public/`.

```text
~/Desktop/kyiv_map/
├── kyiv_center.blend
├── kyiv_landmarks.blend
├── kyiv_vegetation.blend
├── kyiv_street_furniture.blend
└── kyiv_vehicles.blend
```

Do not overwrite existing Blender files.

Preserve landmark assets and any ongoing landmark-modeling work.

---

# 18. Artistic direction

All new assets must integrate with the established painterly, comic-book-inspired rendering.

### Vegetation

- Strong readable silhouettes.
- Layered foliage shapes.
- Controlled color variation.
- Painterly highlights.
- Stylized canopy shadows.
- Subtle edge definition.
- Natural irregularity.

### Vehicles

- Recognizable proportions.
- Slightly simplified surfaces.
- Stylized glass.
- Clear color separation.
- Painted metallic highlights.
- Readable headlights.
- Appropriate ink outlines.

### Street furniture

- Real-world proportions.
- District-appropriate colors.
- Hand-painted material variation.
- Subtle wear.
- Readable shapes at swinging speed.

### Overall visual targets

The environment should feel:

- Ukrainian.
- Recognizably Kyiv.
- Green and inhabited.
- Architecturally believable.
- Visually cohesive.
- Dynamic.
- Optimized for high-speed traversal.

Avoid excessive visual noise, generic North American urban assets and highly saturated random colors.

Buildings and major landmarks should remain visually dominant during swinging.

---

# 19. Browser testing and performance profiling

Measure performance before and after implementation.

Use the existing browser profiling infrastructure:

```text
tools/kyiv/profile.cjs
```

Extend it where necessary.

The previous known baseline was:

| Metric | Previous baseline |
|---|---:|
| FPS | 60 |
| p95 frame time | 16.8 ms |
| Frames exceeding 50 ms | 0 |
| Peak JavaScript heap | 139.3 MB |
| Retained JavaScript heap | 12.7 MB |
| Retained backing storage | 106.7 MB |

Re-measure the current baseline before making changes.

Use the same hardware, browser, viewport, device pixel ratio and graphical settings for comparisons.

## Required test scenarios

### Route A — Khreshchatyk

- Swing from Bessarabska Square toward Maidan.
- Fly beneath tree canopies.
- Pass moving traffic.
- Approach traffic lights.
- Land on a sidewalk.
- Return to rooftop height.

Verify chestnut trees, street furniture and traffic behavior.

### Route B — Podil

- Travel through Kontraktova Square.
- Follow a tram corridor.
- Enter narrow historic streets.
- Pass parked vehicles.
- Move between buildings and trees.

Verify tram alignment and historic street atmosphere.

### Route C — Obolon

- Travel along the embankment.
- Pass waterfront vegetation.
- Enter residential areas.
- Traverse courtyard parking.
- Fly above nearby parks.

Verify vegetation diversity and residential detailing.

### Route D — Holosiiv

- Enter dense forest.
- Move above the canopy.
- Descend to ground level.
- Travel along paths.
- Return to dense urban streets.

Stress-test vegetation performance and foliage overdraw.

### Route E — Left Bank

- Travel through Pozniaky or Troieshchyna.
- Cross major avenues.
- Observe multiple traffic lanes.
- Enter apartment courtyards.
- Pass buses and trolleybuses.

### Route F — Dnipro crossing

- Cross a correctly modeled bridge.
- Observe bridge traffic.
- Confirm vehicle elevation.
- Verify continuity between district tiles.
- Inspect water and riverbank vegetation.

### Route G — Nighttime

Repeat the busiest route at night.

Verify:

- Street lights.
- Traffic lights.
- Vehicle headlights.
- Brake lights.
- Bus lighting.
- Tram lighting.
- Frame-time stability.

### Route H — Streaming endurance

Travel between multiple districts for at least 10–15 minutes.

Repeatedly load and unload environment cells.

Check:

- Memory growth.
- Resource leaks.
- Duplicate vehicles.
- Duplicate vegetation.
- Stuck traffic agents.
- Missing collision geometry.
- Frame-time spikes.
- Object-pool exhaustion.
- Resource disposal.

---

# 20. Performance requirements

Measure and report:

- Average FPS.
- Minimum FPS.
- 1% low FPS.
- p95 frame time.
- p99 frame time.
- Frames over 33 ms.
- Frames over 50 ms.
- Long tasks.
- JavaScript heap.
- Retained heap after garbage collection.
- ArrayBuffer and backing storage.
- GPU resource counts.
- Estimated GPU memory where reliable.
- Draw calls.
- Visible triangles.
- Visible vegetation instances.
- Active traffic agents.
- Active vehicle colliders.
- Environment loading time.
- Tile-boundary transition time.

### Target performance on Apple M4 Pro

| Metric | Target |
|---|---:|
| Average FPS | Approximately 60 |
| 1% low FPS | At least 50 |
| p95 frame time | Under 20 ms |
| p99 frame time | Under 30 ms |
| Visible streaming freezes | Zero |
| Sustained memory growth | Zero |
| Traffic-induced physics failures | Zero |
| Missing environment at tile boundaries | Zero |

Treat these as measurable optimization targets.

Report any missed targets honestly and investigate the causes.

Implement configurable quality presets where useful.

```text
Low
Medium
High
Ultra
```

Allow presets to control:

- Vegetation density.
- Tree LOD distance.
- Grass density.
- Traffic density.
- Parked vehicle density.
- Street prop density.
- Shadow distance.
- Nighttime lighting.
- Environmental animation detail.

Default to a balanced configuration suitable for the development machine.

---

# 21. Automated verification

Create tests for:

- Deterministic environment placement.
- Building exclusion.
- Road exclusion.
- Water exclusion.
- Tree elevation correctness.
- Duplicate vegetation prevention.
- Stable feature IDs.
- Road graph connectivity.
- One-way road compliance.
- Lane orientation.
- Intersection connectivity.
- Traffic signal transitions.
- Vehicle following behavior.
- Traffic boundary transfers.
- Traffic deadlock recovery.
- Object pool reuse.
- Environment unloading.
- Collider disposal.
- Public transport route continuity.
- Season switching.

Run:

```bash
npm run typecheck
npm run build
node --test tools/kyiv/stream.test.mjs
```

Run any additional existing project tests.

Verify that no `.blend` source file has entered `public/` or the production build.

Maintain strict TypeScript.

Do not use `any` to bypass type checking.

---

# 22. Visual verification

Capture actual screenshots from Blender and the running Three.js game.

Save them under:

```text
docs/environment/
```

Required screenshots:

1. Khreshchatyk chestnut-lined street.
2. Maidan street furniture.
3. Podil historic street.
4. Tram near Kontraktova Square where the mapped route permits.
5. Modern bus and bus stop.
6. Trolleybus beneath overhead wires.
7. Obolon waterfront vegetation.
8. Holosiiv forest at ground level.
9. Forest canopy from rooftop height.
10. Left Bank residential courtyard.
11. Apartment parking area.
12. Major avenue with moving traffic.
13. Road intersection with traffic signals.
14. Dnipro bridge traffic.
15. Nighttime traffic.
16. Illuminated street lamps.
17. Summer vegetation.
18. Autumn vegetation.
19. High-altitude city panorama.
20. High-speed swinging through a populated district.

Where possible, capture matched before-and-after screenshots from identical camera positions.

Inspect every screenshot for:

- Floating trees.
- Trees growing through buildings.
- Cars inside buildings.
- Misaligned wheels.
- Incorrect road elevations.
- Missing terrain.
- Repetitive asset patterns.
- Excessive vegetation density.
- Empty streets.
- Visible LOD transitions.
- Inconsistent artistic style.
- Lighting problems.
- Z-fighting.

Fix significant issues before completion.

---

# 23. Execution plan

This is a substantial task. Complete it in independently verifiable phases.

## Phase 1 — Inspection, references and baseline

- Read the repository documentation.
- Inspect existing map generation.
- Inspect available OSM data.
- Inspect terrain and road geometry.
- Establish geographic coordinate conventions.
- Measure current performance.
- Capture baseline screenshots.
- Prepare environment generation architecture.

## Phase 2 — Vegetation

- Create tree models in Blender.
- Create shrubs and ground vegetation.
- Extract vegetation data.
- Implement district-specific placement.
- Implement instancing.
- Implement vegetation LOD.
- Implement wind.
- Generate vegetation across all Kyiv tiles.
- Test dense forests and urban areas.
- Profile performance.

## Phase 3 — Street furniture

- Create reusable urban prop library.
- Improve sidewalks and road surfaces.
- Generate street lighting.
- Generate traffic infrastructure.
- Add bus stops.
- Add benches, bins and small urban details.
- Add selected metro entrances.
- Implement appropriate collision.
- Test multiple districts.

## Phase 4 — Parked vehicles

- Create vehicle model library.
- Generate parking locations.
- Implement instanced parked vehicles.
- Verify density and placement.
- Profile performance.

## Phase 5 — Moving traffic

- Generate routable road graph.
- Implement lanes and intersection connectors.
- Implement traffic simulation.
- Add traffic lights.
- Implement vehicle animation.
- Add nearby vehicle collision.
- Test citywide streaming.
- Resolve traffic deadlocks and visual problems.

## Phase 6 — Public transport

- Add bus routes.
- Add trolleybus infrastructure and routes.
- Add tram tracks and vehicles.
- Add articulated vehicles where appropriate.
- Implement stop behavior.
- Add route displays.

## Phase 7 — Environmental polish

- Integrate nighttime lighting.
- Add seasonal appearance.
- Improve wind and foliage movement.
- Tune district-specific palettes.
- Improve environmental density.
- Optimize LOD transitions.
- Add quality settings.

## Phase 8 — Final verification

- Run browser gameplay routes.
- Run endurance testing.
- Compare before-and-after performance.
- Fix regressions.
- Capture final screenshots.
- Update technical documentation.
- Produce final reports.

---

# 24. Session continuity and guardrails

This project may require multiple agent sessions.

Create a persistent progress document:

```text
docs/environment/IMPLEMENTATION_PROGRESS.md
```

Update it after each completed phase.

Include:

- Completed tasks.
- Modified files.
- Generated assets.
- Blender source locations.
- Data sources.
- Reproduction commands.
- Current performance measurements.
- Known issues.
- Pending tasks.
- Exact next implementation step.

Do not spend the entire session researching and planning.

Begin implementation after inspecting the existing architecture.

If the session is approaching its usage limit, save completed work and prepare a precise continuation prompt.

Additional rules:

- Preserve all existing user work.
- Do not overwrite original Blender source files.
- Do not remove existing districts.
- Do not replace the existing city with a procedural substitute.
- Do not introduce runtime external network dependencies.
- Do not purchase assets or paid services.
- Do not change core swinging physics without a demonstrated integration requirement.
- Do not create a separate demonstration application instead of integrating into the existing game.
- Do not claim successful testing without executing the relevant tests.
- Do not commit or push changes unless explicitly requested.

---

# 25. Final deliverables

Provide:

1. Editable Blender vegetation library.
2. Editable Blender street furniture library.
3. Editable Blender vehicle library.
4. Reproducible environment generation scripts.
5. Optimized environment GLB assets.
6. Vegetation placement across all Kyiv tiles.
7. Street furniture placement across all Kyiv tiles.
8. Parking and vehicle placement data.
9. Connected traffic road graph.
10. Working moving traffic simulation.
11. Public transportation simulation.
12. Day/night environmental integration.
13. Seasonal vegetation configuration.
14. Collision integration.
15. Quality presets.
16. Automated tests.
17. Before-and-after browser screenshots.
18. Performance comparison report.
19. Environment asset inventory.
20. Documentation of geographic accuracy and approximations.

Report actual generated quantities, including:

| Category | Generated count |
|---|---:|
| Trees | |
| Shrubs | |
| Street lamps | |
| Traffic signals | |
| Road signs | |
| Benches | |
| Bus stops | |
| Tram stops | |
| Parked vehicles | |
| Road graph segments | |
| Traffic intersections | |
| Public transport routes | |
| Active simulated vehicles | |
| Total environment asset size | |

Do not invent values.

**The ultimate goal is to make Kyiv feel alive. A player standing on a rooftop should see trees moving in the wind, cars flowing through intersections, buses pulling into stops, trams following their tracks and street lights illuminating the city after sunset. When the player descends to street level, the environment should remain believable, detailed and distinctly Ukrainian.**

---

## My recommendation for execution

I'd actually divide this prompt between three consecutive model sessions to maximize quality and avoid exhausting the usage limit halfway through.

| Session | Scope | Priority |
|---|---|---|
| **6A** | Vegetation, forests, grass, wind and seasonal palettes | Highest |
| **6B** | Roads, sidewalks, street furniture, lighting and parked cars | High |
| **6C** | Moving traffic, intersections, buses, trolleybuses and trams | High |

Give each model the complete prompt for architectural context, followed by a specific instruction such as:

> Execute phases 1–2 of this specification now. Concentrate on creating exceptional vegetation across the entire Kyiv map. Complete implementation, Blender asset creation, browser verification, performance profiling and documentation before proceeding to street furniture or traffic. Prepare a continuation document for the next session.

**I would start with vegetation.** It will likely deliver the largest immediate visual improvement across the entire map, particularly around the Dnipro slopes, Holosiiv, Khreshchatyk and residential courtyards. It will also establish the GPU instancing and environmental streaming infrastructure that the subsequent street furniture and traffic systems can reuse.