# Landmark report, 2026-12-27

Sources and accuracy notes: [kyiv-landmarks-references.md](../kyiv-landmarks-references.md).

## Progress by phase

1. **References.** Footprints extracted from OSM, heights cross-checked, photos and licences listed.
2. **Gulliver and Parus.** Three levels and a collider each, generic versions removed, checked in game by day and night.
3. **Maidan.** Hotel, monument, Trade Unions, post office, conservatory, eight northern blocks and the square.
4. **Integration.** Landmarks are normal manifest chunks. The farthest level is the chunk mesh; closer levels load on approach and are released later.
5. **Tests.** Results below.

## Performance

MacBook Pro (M4 Pro), Chrome (headless), 1512 × 982 at 2x, Vite dev server, same scripted path in both builds.
A: Palats Sportu, Gulliver, Parus, rooftop, street. B: Bessarabska, Khreshchatyk, Maidan, hotel. D: route B at night.

Capped at 60 Hz:

| Route | Avg FPS | Min FPS | 1% low | p95 / p99 ms | >33 / >50 ms | Draws median / max | k triangles median / max | Peak heap MB | LOD changes |
|---|---|---|---|---|---|---|---|---|---|
| A before | 60 | 59.5 | 59.5 | 16.8 / 16.8 | 0 / 0 | 57 / 72 | 339.4 / 461.3 | 101.8 | 0 |
| A after | 60 | 59.5 | 59.5 | 16.8 / 16.8 | 0 / 0 | 68 / 136 | 335.3 / 481.3 | 109.2 | 2 |
| B before | 60 | 59.5 | 59.5 | 16.8 / 16.8 | 0 / 0 | 55 / 60 | 286.6 / 406.5 | 102.6 | 0 |
| B after | 60 | 59.5 | 59.5 | 16.8 / 16.8 | 0 / 0 | 109 / 124 | 315.6 / 483.1 | 135.3 | 19 |
| D before | 60 | 59.5 | 59.5 | 16.8 / 16.8 | 0 / 0 | 55 / 60 | 286.6 / 406.5 | 94.5 | 0 |
| D after | 60 | 29.9 | 55 | 16.7 / 16.8 | 0 / 0 | 109 / 124 | 315.6 / 483.1 | 148.4 | 19 |

One single frame in route D took two refreshes (33.4 ms) in the final run and none did in an earlier run.

Frame cap removed:

| Route | Avg FPS | Min FPS | 1% low | p95 / p99 ms | >33 / >50 ms | Draws median / max | k triangles median / max | Peak heap MB | LOD changes |
|---|---|---|---|---|---|---|---|---|---|
| A before | 180.4 | 82 | 87.3 | 7.3 / 11.1 | 0 / 0 | 57 / 72 | 319.9 / 461.3 | 117.7 | 0 |
| A after | 180.3 | 59.9 | 82.4 | 9.9 / 11.3 | 0 / 0 | 68 / 136 | 327.9 / 481.3 | 132.5 | 2 |
| B before | 185.7 | 84.7 | 93.2 | 6.2 / 10.5 | 0 / 0 | 55 / 62 | 286.6 / 447.7 | 105.6 | 0 |
| B after | 183.1 | 59.9 | 88.3 | 6.4 / 10.7 | 0 / 0 | 109 / 124 | 315.6 / 526.6 | 138.7 | 19 |
| D before | 180.2 | 84 | 90.7 | 6.3 / 10.8 | 0 / 0 | 55 / 62 | 286.6 / 447.7 | 99.5 | 0 |
| D after | 178 | 64.1 | 88.9 | 6.6 / 10.9 | 0 / 0 | 109 / 124 | 315.6 / 526.6 | 157.3 | 19 |

Average speed is unchanged. The slowest single frames are slower than before, most likely while a detail level uploads, but stay under 17 ms.
"Before" is commit fd33972, run earlier in the same session. Each row is one run, so small differences are noise.

Route C, leaving the district and returning 4 times, after forced garbage collection:

| | JS heap MB | Backing store MB | Geometries | Textures | Programs | Geometry buffers MB |
|---|---|---|---|---|---|---|
| Before | 11.8 | 78.9 | 47 | 10 | 7 | 51.1 |
| After | 13.3 | 98.7 | 175 | 10 | 7 | 70.7 |

Counts are identical after every cycle, so nothing accumulates. Geometry MB is the size of the buffers handed to the GPU, an estimate; actual GPU memory was not measured.
Landmark files took 3 ms at the median and 36 ms at most from the local server. Network loading will be slower.
Startup to first frame: 402 ms before, 409 ms after.

The original tile-crossing test (`profile.cjs`) also passes: 10 of 10 crossings, 59.6–60 FPS, no frame over 50 ms.

## Collision

`landing.cjs` drops the real player controller on 49 points over each landmark: 441 of 441 landed on the collider surface below.
Swing and wall approaches from eight directions gave web attachments on all sides of Gulliver, Parus, Trade Unions, post office and column, on seven sides of the hotel and four of the conservatory, and wall-running on several. These were scripted inputs, not a human playtest.

## Triangles and file sizes

| Landmark | LOD0 | LOD1 | LOD2 | Collider | Files kB (LOD0 / 1 / 2 / collider) |
|---|---|---|---|---|---|
| gulliver | 20,662 | 3,402 | 794 | 356 | 176.1 / 54.9 / 21.2 / 5.7 |
| parus | 9,233 | 2,333 | 388 | 251 | 100.6 / 41.5 / 14.8 / 4.3 |
| hotel ukraine | 53,378 | 7,487 | 258 | 92 | 308.5 / 94.9 / 10.6 / 2.2 |
| independence monument | 9,350 | 2,908 | 769 | 168 | 65.8 / 30.2 / 13.0 / 3.2 |
| trade unions | 12,198 | 3,386 | 334 | 76 | 110.7 / 53.3 / 14.5 / 1.9 |
| post office | 32,014 | 6,946 | 666 | 256 | 250.2 / 92.4 / 16.2 / 4.5 |
| conservatory | 17,159 | 3,261 | 522 | 48 | 104.6 / 41.0 / 9.7 / 1.5 |
| surrounding buildings | 47,079 | 12,687 | 1,427 | 385 | 373.7 / 149.2 / 26.7 / 6.3 |
| maidan square | 24,319 | 5,785 | 1,356 | 1,983 | 195.4 / 71.6 / 27.3 / 29.6 |

Total 2.5 MB for all levels. Gulliver, Parus and Trade Unions stay below the suggested LOD0 budgets because windows are drawn in the shader. The hotel (balconies) is about 7% above its budget and the post office slightly above.

## Known approximations

- Colliders are plain volumes: Parus balconies, the hotel loggias and the conservatory colonnade are solid, up to about 9 m in front of the glass at Parus. Fins, masts, parapet posts, signs and the statue have no collision.
- The base map's collision terrain and visible terrain split their grid squares differently, so feet can sit slightly above or below paving. This was there before.
- The Globus terrace edge stands above the terrain behind it.
- Fountain basins are level where the real ones step down.
- Night floodlighting is a surface effect, so it does not light the ground, and the square reads darker than in photos.
- Khreshchatyk was added later, see [khreshchatyk-references.md](../khreshchatyk-references.md).
- Two hidden duplicate faces remain where northern blocks touch.

## Images

In game: [Gulliver street](gulliver-street.jpg), [Gulliver roof](gulliver-rooftop.jpg), [Gulliver night](gulliver-night.jpg), [Parus street](parus-street.jpg), [Parus silhouette](parus-silhouette.jpg), [both towers](gulliver-parus.jpg), [Maidan aerial](maidan-aerial.jpg), [Maidan street](maidan-street.jpg), [Maidan night](maidan-night.jpg), [hotel](hotel-ukraine.jpg), [Trade Unions](trade-unions.jpg), [monument](independence-monument.jpg), [Khreshchatyk](khreshchatyk-approach.jpg), [night skyline](night-skyline.jpg), [distant towers](distant-skyline.jpg), [distant Maidan](distant-maidan.jpg).

Blender: [Gulliver](blender-gulliver.jpg), [Parus](blender-parus.jpg), [Maidan](blender-maidan.jpg).

Beside photos: [towers](compare-towers.jpg), [Parus](compare-parus.jpg), [hotel](compare-hotel.jpg), [monument](compare-monument.jpg), [post office](compare-post-office.jpg), [Trade Unions](compare-trade-unions.jpg), [conservatory](compare-conservatory.jpg), [night](compare-night.jpg).
