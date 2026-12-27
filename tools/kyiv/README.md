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
The terrain includes water surfaces. The road ribbons are decorative. Bridges,
tunnels, individual trees and precise roofs outside the original center are not modeled.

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
python tools/kyiv/verify.py staging boundary.osm
cp staging/*.glb staging/coverage.json staging/manifest.json public/world/
node --test tools/kyiv/stream.test.mjs
npm run typecheck
npm run build
```

Verification decodes each grid mesh, tests terrain triangle orientation and area,
compares shared boundary elevations and checks the square union against the city
polygon. The original center uses the known Blosm 95 × 67 sample footprint.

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
