# Kyiv tile build

The game loads the original Blosm center first. Grid coordinates are east and south
in multiples of 2,100 metres. Tile (0, 0) fills the border around the original
terrain. Each square intersecting [Kyiv's administrative boundary](https://www.openstreetmap.org/relation/421866)
is included in full. The outer squares intentionally extend past the city limits.
A building crossing a square edge is assigned once by a point inside its footprint.
The streaming bounds also include protruding geometry.

The game requests up to two pairs concurrently within 2,400 m of a tile's bounds,
unloads beyond 3,100 m and retains spawn for resets. Generated pairs use Draco
compression for both files. The collider contains terrain and building surfaces.
The terrain includes water surfaces. The road ribbons are decorative. Thirteen bridges are
modeled by hand (see Bridges). Smaller bridges and overpasses, tunnels, individual trees and
precise roofs outside the original center are not modeled.

## Data and accuracy

- © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0.
  [Geofabrik Ukraine](https://download.geofabrik.de/europe/ukraine.html) snapshot through
  2026-12-26. The generated OSM-derived map database is available under ODbL 1.0.
- [Microsoft Global ML Building Footprints](https://github.com/microsoft/GlobalMLBuildingFootprints),
  2026-11-12, [CDLA Permissive 2.0](../../public/world/CDLA-Permissive-2.0.txt).
  These imagery detections can include outdated or incorrectly identified buildings.
  The four source files have no height or confidence values. Additional polygons
  must lie inside the city, outside the Blosm center and clear of mapped buildings,
  roads and water. Size and shape filters reduce false positives.
- [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/), Skadi N50E030,
  using the same HGT as Blosm. Elevations are relative to the center minimum
  (91 m). The grid samples this surface every 30 m. Water and park colors
  use the same grid resolution.

The coverage report counts extruded polygons including building parts, not unique
addresses. The original center is counted separately. The insideBoundary counts
use one interior point per generated polygon. Height priority is explicit height,
then levels at 3.1 m per floor plus tagged roof, then median of at least three
nearby samples with the same building tag and similar area, then a type/size
estimate. The neighbor metric combines distance in metres with 300 times the
log footprint area ratio. An explicit tag is not necessarily a survey measurement.
Slopes can require a taller shell on the downhill side.

## Building appearance

Keep the original Blender export outside public. The center conversion reads
Blosm material names and matches building shells to nearby OSM footprints.
For the grid, the generator uses mapped wall and roof colors when available.
Most buildings lack those tags. Construction material, age, use, height and
district guide the choice among twelve styles. A seed from projected coordinates
keeps the variation stable across reloads. The style and district counts in
coverage.json cover the grid only, including the outer fringe.

Wall and roof meshes carry linear color in COLOR_0. Walls also carry a uint16
_FACADE vector with horizontal bay position and vertical floor position in
128ths (vertical offset 8192), floor count and style × 256 + variation.
The wash shader draws openings, trim, balconies and night lighting using these
coordinates. Fine details fade with distance. They have no collision geometry.
These are interpretations of local architecture. Exact facade layouts require
additional references.

See [Podil](../../docs/kv-podil.png), [Pechersk](../../docs/kv-pechersk.png),
[Darnytsia](../../docs/kv-darnytsia.png) and [Obolon at night](../../docs/kv-obolon-night.png).

## Offline reproduction

Use Python 3.12 and the packages in requirements.txt. Run from the repository root
with the existing center files in public/world. Use a scratch folder outside public.
Download the Ukraine PBF, relation 421866/full from the OSM API, N50E030.hgt.gz
from the Blosm cache, and the four Ukraine quadkeys 120303210 through 120303213
from the Microsoft dataset index. The latest source URLs change over time.

```sh
python tools/kyiv/extract.py ukraine.osm.pbf osm.jsonl
python tools/kyiv/supplement.py osm.jsonl boundary.osm extra.jsonl kyiv-ms-*.gz
cat osm.jsonl extra.jsonl > all.jsonl
python tools/kyiv/build.py all.jsonl boundary.osm N50E030.hgt.gz staging
python tools/kyiv/center.py ~/Desktop/kyiv_map/kyiv_center_visual.glb all.jsonl staging/kyiv_center_visual.glb
python tools/kyiv/verify.py staging boundary.osm
cp staging/*.glb staging/coverage.json staging/manifest.json public/world/
node --test tools/kyiv/stream.test.mjs
npm run typecheck
npm run build
```

Verification checks decoded colors and per-triangle facade metadata in the
center and grid. It also tests grid terrain triangle orientation and area,
compares shared boundary elevations and checks the square union against the city
polygon. The original center uses the known Blosm 95 × 67 sample footprint.

## Landmarks

Hand-modeled landmarks replace generic shells inside the center chunk. `exclude.py` must read
center files that still contain every generic building, so keep its input outside public/world.

```sh
python tools/kyiv/landmarks/footprints.py kyiv.osm tools/kyiv/landmarks/footprints.json
python tools/kyiv/landmarks/exclude.py ORIGINAL_CENTER_FOLDER staging
cp staging/kyiv_center_*.glb public/world/
blender -b --factory-startup -P tools/kyiv/landmarks/generate.py -- --blend ~/Desktop/kyiv_map/kyiv_landmarks.blend
```

The last step writes public/world/landmarks and the manifest entries. The unmodified center
files are those produced by center.py, also in git at fd33972. Results are in
[docs/landmarks](../../docs/landmarks/README.md).

## Khreshchatyk, Velyka Vasylkivska and Baseina

```sh
python tools/kyiv/khreshchatyk.py kyiv.osm
blender -b --factory-startup -P tools/kyiv/landmarks/generate.py -- khreshchatyk
```

The first step lays the carriageway, kerbs, paving and lawns, clears the generic shells, lamps and trees they
replace from the center files, places furniture, trees and parked cars, and writes
`landmarks/khreshchatyk_plan.json`. The second builds the 29 `kh_*` landmark chunks from that plan. Both can be
repeated. Run the first again after regenerating the center tile, road graph, props, vegetation or parking.
Sources and approximations are in [khreshchatyk-references.md](../../docs/khreshchatyk-references.md).

### Hillside at number 25

```sh
python tools/kyiv/druzhba_ground.py
blender -b --factory-startup -P tools/kyiv/landmarks/generate.py -- kh_metro_side kh_lower_odd kh_yard_27
python tools/kyiv/environment/grade_roads.py
```

The elevation grid is too coarse for the drive, the stairs and the forecourt between numbers 23 and 27, and for the lane
from there behind number 27 to the arch of 27-A. The first step gives the released center and khreshchatyk files the
levels in `landmarks/druzhba.py`, which the model reads too, and moves what stands there. It also drops the generic
shells of 27-B and the police house, which `landmarks/khreshchatyk_yards.py` models together with the walls, fences and
small houses on the lane. Run it once after `khreshchatyk.py`; it stops if the levels are already in place. To change a
level, restore those files, edit `druzhba.py` and repeat all three. Plan positions come from OpenStreetMap, levels from
street photographs and step counts, so they are estimates.

## Palats Sportu and Olimpiiska

```sh
python tools/kyiv/olimpiiska.py kyiv.osm south.osm
blender -b --factory-startup -P tools/kyiv/landmarks/generate.py -- olimpiiska
```

The first step writes `landmarks/olimpiiska_plan.json` with the outline, street fronts, party walls and named shops
of 374 buildings, and clears their generic shells from the center, grid_0_0 and grid_0_1 files. `--plan` writes the
outlines only. `south.osm` is an Overpass export of 50.4270,30.5110,50.4378,30.5300 (buildings, streets and shops),
since the center extract ends at Saksahanskoho. The second step builds the 27 `ol_*` landmark chunks. Both can be
repeated. Run the first again after regenerating one of the three tiles.

Every building goes through `house()` in `landmarks/olimpiiska_kit.py`. To change one, edit its entry in the `HOUSES`
table of an `olimpiiska_*.py` file, or add one keyed by its OpenStreetMap way. Buildings without an entry get a style
from their use and storeys. Sights with their own geometry are listed in `MODELED`.
Sources and approximations are in [olimpiiska-references.md](../../docs/olimpiiska-references.md).

## Klovska to Pecherska

```sh
blender -b --factory-startup -P tools/kyiv/landmarks/generate.py -- --blend /tmp/pechersk.blend pechersk
```

The five collections in `PECHERSK` add street elevations to 27 existing buildings. Edit
`landmarks/pechersk.py` and regenerate to ship changes. The saved Blender scene includes the surrounding
districts for alignment. Manual edits to that file do not flow back into the generator.

`pechersk_plan.json` keys are ways from © OpenStreetMap contributors, ODbL. Each record contains the
address number, storey count and surveyed wall runs. Each run follows a top edge of the released wall mesh
from left to right when viewed from the street, in world X/Z metres, followed by roof height and ground
heights sampled at equal intervals including both ends. Recheck these against decoded wall and terrain
triangles if replacing the center or grid tiles. Existing district meshes supply the building volumes and
collisions. Only roof additions have new colliders. Shop signs, window counts, balconies and roof profiles
are interpretations. The references span different years and do not establish current tenants.

- [Pechersk walking tour, 10:50](https://www.youtube.com/watch?v=Zbn2_OJ9Uj4&t=650s) and
  [Lesi Ukrainky 17](https://domik.ua/poleznoe/photoalbum/kiev-lesi-ukrainki-bul-17-3414.html)
  informed the light apartment slabs, yellow balcony panels and long shop fascias.
- [Mechnykova towers](https://news.telegraf.com.ua/ukraina/2025-09-23/5921418-odin-z-budinkiv-bliznyukiv-na-mechnikova-khochut-vryatuvati-shcho-pro-nogo-vidomo-foto-karta),
  [10/2](https://kyivbuildings.com/mechnikova-vul-10-2/) and
  [Pervomaiskoho](https://kyivbuildings.com/pervomayskogo-leonida-vul/) informed the dormers,
  buff brick, iron rails, window sills and mixed enclosed balconies.
- [Jack House](https://jackhouse.com.ua/news/adres) and [7A](https://kyivbuildings.com/ukrayinki-lesi-bulv-7-a/)
  informed the contrast between stepped dark glazing and warm masonry with light floor bands.

## Pecherska to Zvirynetska

```sh
blender -b --factory-startup -P tools/kyiv/landmarks/generate.py -- --blend /tmp/zvirynetska.blend zvirynetska
```

The five chunks in `landmarks/zvirynetska.py` cover 27 mapped structures along Lesi Ukrainky,
Marii Pryimachenko and Mykoly Mikhnovskoho boulevards. The plan follows the same wall and ground
sample format as the Klovska pass. Each chunk uses the district collision shell plus simplified
rooftop colliders. The shop displays, signs and individual balcony alterations are illustrative.

[Number 21](https://kyivbuildings.com/ukrayinki-lesi-bulv-21/) and
[the boulevard photo index](https://kyivbuildings.com/ukrayinki-lesi-bulv/?page=2)
show the white projecting balcony stacks on the brick towers, the rounded base near 23,
the low masonry at 30 and longer balcony runs around 36. The
[Mikhnovskoho photo index under the former street name](https://kyivbuildings.com/druzhbi-narodiv-bulv/)
informed the mixed enclosed and open balconies near the station.

## Heights of traffic, trees and props

```sh
python tools/kyiv/environment/grade_roads.py
```

Cars, buses and trolleybuses follow baked (x, y, z) polylines, they do not feel the ground. Run this last, after any change
to the tiles, the road graph, the transit routes, parking, vegetation or street props. It reads the drawn terrain and road
ribbons back, lays ribbons that miss the terrain on it, adds lane points where the grade bends, keeps the decks of the
modeled bridges with their approaches and seats the parked cars, trees and street props. Last, `roadside.py`
moves lamps, signs, traffic lights, shelters, benches and the like off the asphalt and stands the trolleybus poles beside it, clear of lanes, buildings,
trees and parked cars. It can also run on its own. A bridge that is not modeled has no
deck, so its lanes run on the ribbon along the ground. A long ramp that a bridge model lacks is laid on the street and cut
from the deck, so cars leave traffic at the end of that deck. It can be repeated. Pedestrians take the height of the footway
from the colliders while they walk.

## Pedestrian clearance

`environment/generate_road_graph.py` writes `curbDistanceDm` alongside each traffic tile in
`public/world/traffic/manifest.json`. This is one base64-encoded byte array per tile, in KRGD lane order.
Each byte measures decimetres from the lane to the nearer road edge using the mapped road width and
lane offset. Regenerate the manifest with the graph whenever lane ordering changes. The simulation
also respects wider handcrafted streets, excludes the paths connecting turning lanes and rechecks
walkers when tiles load. These are permanent roadway exclusions, independent of traffic signal phase.

## Bridges

Hand-modeled bridges are landmark chunks with `surfaceTag: "bridge"`. `survey.py` collects their mapped
outlines, ways and nearby terrain from an Overpass JSON export. `bridge_tiles.py` levels the river near
them, removes the flat road ribbons and the generic boxes that stood in for pylons, cuts ground that
would cover a deck and lowers bank walls to the new ground. It must read the tiles as `build.py` writes them, also in git at fd33972,
because leveling twice would shift the banks again.

```sh
python tools/kyiv/landmarks/survey.py overpass.json N50E030.hgt.gz tools/kyiv/landmarks/survey.json
python tools/kyiv/landmarks/bridge_tiles.py ORIGINAL_WORLD staging
cp staging/kyiv_grid_*.glb public/world/
blender -b --factory-startup -P tools/kyiv/landmarks/generate.py -- --blend ~/Desktop/kyiv_map/kyiv_bridges.blend bridges
```

`bridge_tiles.py` also levels survey.json, so run `survey.py` again before repeating it. Preview a bridge with
`blender -b --factory-startup -P tools/kyiv/landmarks/bridge_render.py -- NAME LOD SHOTS.json OUT [--final]`;
LOD -1 shows the collider and `--backs` paints reversed faces red. Results are in
[docs/bridges](../../docs/bridges/README.md).

## Browser profiling

Run `npm run dev`, then `node tools/kyiv/profile.cjs` with Playwright available to
Node and Chrome installed. Set `BASE_URL` for a different local Vite port. The
probe instruments the dev entry in memory. It adds no hooks to the shipped game.
It stages ten short swings at four checkpoints, loads the approach first, then
starts 20 m before each boundary with Shift, W, Space and E held. It checks
building meshes, downward rays and web attachment on the far side. It measures
requestAnimationFrame intervals during each crossing, excluding setup, and
collects heap statistics after forced garbage collection between runs.
The JS and backing-store columns exclude GPU memory and browser process overhead.

The tile writer pre-rounds positions to 1/512 m before Draco encoding and extends
the grid around the center roughly 25 mm under the existing Blosm terrain.
Verification checks that both decoded surfaces cover that perimeter and that
building vertex sets match across visual and collider layers.

`node tools/kyiv/routes.cjs [capped|uncapped] [out.json]` flies fixed routes past the landmarks and
then streams the district out and in; a third argument such as `EF` flies only the bridge routes.
`node tools/kyiv/landing.cjs` checks landing on every landmark and bridge.

## Golden Gate and Zoloti Vorota

Run `python tools/kyiv/golden_gate.py` from the project root after regenerating the
center terrain, vegetation or street props. It reads the released center triangles,
writes the square and fountain collider, and updates the center KVEG and KPRP files
and vegetation totals. Repeating the same bake preserves existing plantings.
Start from freshly generated environment tiles when changing the planting plan
or relocating signs. Keep the separate `golden_gate_square` prop entry in
`public/world/manifest.json` when assembling the world. The station façades in
`src/render/GoldenGateMetro.ts` attach to this chunk. The monument is exported
separately with the Blender command in `landmarks/sacred.py` and
`--export --golden-gate`.

The local OSM snapshot provides the gate footprint (way 27830130), fountain
(1033341123), passage (23909966), crossings and station exits. The pole at the
Volodymyrska intersection uses the original junction coordinates for signal timing.
Both station entrances open the metro menu. Arrivals use the square entrance.
The raised portcullis leaves a playable passage. The façade bays, fountain profile,
greenery and paving are artistic approximations. Reference material includes the
[Kyiv city guide](https://guide.kyivcity.gov.ua/places/zolotovoritskyy-skver),
[Encyclopedia of Modern Ukraine](https://esu.com.ua/article-16975),
[main entrance photograph](https://delo.ua/uk/transport/stanciyu-kiyivskogo-metro-zoloti-vorota-bude-zakrito-22-kvitnya-396167/)
and [Volodymyrska entrance photograph](https://tvoemisto.tv/news/na_stantsiyah_metro_zoloti_vorota_ta_osokorky_vidkryyut_drugyy_vyhid_173111.html).

### Street-facing architecture around the square

`src/render/GoldenGateFrontages.ts` places architectural details on the released
center wall edges. Each edge runs left to right from the viewer's position on
the pavement. Endpoints include the street elevation, and roof heights use the
same world datum. Recheck both after replacing the center GLBs. The existing
building shells provide collision and the distant view. The detailed layer uses
a shared instanced mesh, a window and lettering atlas drawn by
`GoldenGateWindows.ts`, and a separate Sirotkin House roof mesh. Its nominal
visibility range is 380 m from the square with 12% hysteresis.

Street photographs used for visual reference include the following.

- [Zolotovoritskyi Passage storefronts](https://commons.wikimedia.org/wiki/File:Золотоворотский_проезд_Киев_2012_01.jpg) and [paving](https://commons.wikimedia.org/wiki/File:Zolotovoritskyi_Driveway.jpg)
- [1 Lysenka](https://commons.wikimedia.org/wiki/Category:1_Lysenka_Street,_Kyiv), [2 Lysenka](https://commons.wikimedia.org/wiki/Category:2_Lysenka_Street,_Kyiv) and [4 Lysenka](https://commons.wikimedia.org/wiki/Category:4_Lysenka_Street,_Kyiv)
- [4 Yaroslaviv Val](https://commons.wikimedia.org/wiki/Category:4_Yaroslaviv_Val_Street) and [6 Yaroslaviv Val](https://commons.wikimedia.org/wiki/File:6_Yaroslaviv_Val_street,_Kyiv.jpg)
- [Sirotkin House](https://commons.wikimedia.org/wiki/Category:39/24_Volodymyrska_Street,_Kyiv), [40/2 Volodymyrska](https://commons.wikimedia.org/wiki/Category:40/2_Volodymyrska_Street,_Kyiv), [41/27](https://commons.wikimedia.org/wiki/Category:41/27_Volodymyrska_Street,_Kyiv), [41](https://commons.wikimedia.org/wiki/Category:41_Volodymyrska_Street,_Kyiv) and [42](https://commons.wikimedia.org/wiki/Category:42_Volodymyrska_Street,_Kyiv)

Business names and approximate positions follow the local OSM snapshot. Images
span several years. Exact tenancies, thresholds, decoration, signs, awnings
and indoor displays are interpreted. No photographs are shipped with the game.
With Vite running, use `node tools/kyiv/golden_gate_views.cjs /tmp/golden-gate`
to check that the detail layer loads, hides at distance and returns, and to
capture the day and night views.
