# Phase 8 — Kyiv environment verification

Tested on Apple M4 Pro with Chrome 159.0.8154.113, Playwright and the Vite development server. The starting revision was `fb534f3`, including the Phase 6D traffic follow-up. Browser probes modify the served entry module in memory. They add no production hooks.

## Camera review

[Ground view](screenshots/08_holosiiv_forest_ground_summer_day.jpg) now uses the open slope at (−945, 6825), 1.5 m above terrain. [Canopy view](screenshots/09_holosiiv_canopy_rooftop_summer_day.jpg) looks down from (−1365, 124, 7245). The capture tool now fails if it cannot find terrain for a relative elevation. All 20 default views passed a fresh capture with that safeguard. Original [baseline images](../baseline/) remain unchanged.

Each sheet shows five bookmarks. Read across for spring, summer, autumn and winter, with day above night. All 160 images were captured at 1512 × 982. The day image was brighter in all 80 pairs. The [screenshots folder](screenshots/) preserves the 20 defaults and all seasonal variants of 08 at original resolution. Camera 14 still looks across the river. The supplemental [Metro Bridge deck](screenshots/14b_metro_bridge_deck_summer_day.jpg) uses (2680, 41, 300), yaw −1.18 and pitch 0.19.

| Cameras | Contact sheet |
| --- | --- |
| 01–05 | [Centre and Podil](screenshots/matrix_01-05.jpg) |
| 06–10 | [Obolon, Holosiiv and Left Bank](screenshots/matrix_06-10.jpg) |
| 11–15 | [Parking, avenues, signals and river](screenshots/matrix_11-15.jpg) |
| 16–20 | [Night lighting, park and panorama](screenshots/matrix_16-20.jpg) |

## Gameplay and bridge elevations

The [keyboard harness](../../../tools/kyiv/environment/swing.cjs) launches from a raycast surface at each bookmark. It holds Shift, W, Space and E, then releases jump and swing. It records physics snapshots, web events, peak tension, speed and horizontal displacement for about 125 fixed ticks per launch. The game controls the player between launch and release. Some bridge launches begin on the game's solid water surface. Each bridge anchor must project within 10 cm of the named Rapier collider. These are separate swing checks. The continuous route below uses scripted positions.

All [18 final swings](gameplay/swings.json) passed. [Central Kyiv](gameplay/centre.jpg), [Podil](gameplay/podil.jpg), [Obolon](gameplay/obolon.jpg), [Left Bank](gameplay/leftbank.jpg) and [Holosiiv](gameplay/holosiiv.jpg) each spent 88 ticks attached. The 13 bridge tests spent 66–88 ticks attached. Each run registered tension and one release, with 56.7–82.0 m net horizontal travel. Every bridge anchor was within 1 mm of its intended collider.

The [Darnytsia rail view before repair](gameplay/darnytsia_rail_before.jpg) exposed cars at approximately 9.55 m beneath the adjoining road deck near 19 m. The old road generator silently skipped unavailable mesh queries. Transit also used a fixed minimum height over water. The [shared offline sampler](../../../tools/kyiv/environment/bridge_decks.py) now interpolates only the asphalt triangles of the released detailed bridges. It avoids overhead structures and uses the existing Draco decoder. No visual mesh enters runtime physics.

Mapped bridge ways share endpoint heights with connecting lanes. Road transit requires adjacent samples to reduce false matches at underpasses. Tram tracks keep their separately computed grades. A single gap between confirmed spans uses distance-weighted interpolation. Approaches use a 10% slope until meeting the existing grade, subject to a terrain floor. These inferred heights cannot resolve every unmapped ramp or stacked interchange.

The fix changes **998 road heights** across 90 lanes in ten tiles and **427 transit heights** across 12 routes. Lane tables, route records, horizontal coordinates, stop distances and file sizes are unchanged. The [repeat swing](gameplay/darnytsia_rail.jpg) and [view from the road deck](screenshots/14c_darnytskyi_traffic_summer_day.jpg) show the result from both sides.

## Frame timing

The original runs use two different route sets. Both profiles use a 1512 × 982 viewport at device scale 2 and scripted movement at 60 m/s. Frame times come from Chrome animation callbacks. GPU timings and physical display refresh may differ.

### Uncapped landmark routes

[Original](../baseline/routes_uncapped.json) · [Before the upload fix](before_upload_fix.json) · [Final](routes_uncapped.json)

| Route | FPS, original → final | Change | 1% low FPS | p95 ms | Median draws | Median k triangles |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 175.5 → 165.9 | −5.5% | 80.8 → 73.6 | 10.6 → 11.2 | 68 → 219 | 327.9 → 1009.5 |
| B, hotel day | 178.3 → 169.3 | −5.0% | 86.3 → 76.8 | 10.2 → 10.8 | 109 → 236 | 315.6 → 854.7 |
| D, hotel night | 172.9 → 152.7 | −11.7% | 83.9 → 63.4 | 10.5 → 12.0 | 109 → 245 | 315.6 → 852.7 |

The first uncapped run recorded 12 intervals above 33.4 ms, four above 50 ms. In a separate diagnostic on A, all five gaps over 33.4 ms coincided with 1.1–2.7 MB of WebGL buffer updates. Counting bytes passed to `bufferSubData` showed 361 KB/frame on average. Reusing the vegetation upload ranges for props and parked cars reduced this to 158 KB/frame in the repeat diagnostic. The final implementation also limits rails, wires, supports and platforms to the populated portion of each instance buffer. Pool capacities and draw distances are unchanged.

The final three routes had zero intervals over 33.4 ms, matching the original. Average and 1% low FPS remain below the historical values, especially at night. The added city layers draw roughly 2.7–3.1 times the triangles. The upload change addresses stalls. Individual runs do not isolate the cost of each layer or establish a speedup in average FPS.

### Capped environment routes

[Original](../baseline/metrics.json) · [Final](metrics.json)

Both sets measured 60 FPS on every route with zero intervals above 33.4 ms. The frame cap limits the conclusions about headroom. Route letters here refer to districts and differ from those in the landmark test.

| Environment | p95 ms, original → final | Median draws | Median k triangles |
| --- | ---: | ---: | ---: |
| Khreshchatyk | 16.7 → 16.7 | 115 → 246 | 315.6 → 903.2 |
| Podil | 16.7 → 16.7 | 95 → 228 | 248.7 → 554.6 |
| Obolon | 16.8 → 16.8 | 38 → 201 | 142.5 → 574.1 |
| Holosiiv | 16.7 → 16.8 | 43 → 171 | 184.8 → 798.8 |
| Left Bank | 16.8 → 16.8 | 44 → 169 | 216.0 → 608.9 |
| Dnipro bridge | 16.7 → 16.8 | 44 → 136 | 187.7 → 390.6 |
| Nighttime | 16.7 → 16.7 | 115 → 249 | 315.6 → 895.9 |

Four repeated unload/return cycles with garbage collection measured 18.8–18.9 MB of JS heap and 167.4 MB of backing storage, compared with the original 13.1–13.3 MB and 113.6 MB. Scene geometry arrays held at 106.1 MB versus 85.7 MB originally. Three.js reported 370–388 geometries, 12 textures and 16 programs. Counts reflect renderer resource registration, not GPU bytes. The current memory footprint is higher and tracks the [Phase 6D follow-up](../phase6d/followup.json). These samples cannot rule out slow leaks or predict other devices.

## Continuous streaming

The [final endurance run](endurance.json) covered 72.807 km in 680.006 seconds, with two consecutive laps from Maidan through Podil, Obolon, Pivnichnyi Bridge, the Left Bank, Paton Bridge, Holosiiv and Khreshchatyk. The [harness](../../../tools/kyiv/env_endurance.cjs) holds a continuous path at about 107 m/s without resetting the page, pausing for loading or forcing garbage collection during the laps.

- Chrome recorded **40,802 frames at 60 FPS**, p95 16.7 ms, p99 16.8 ms and zero intervals above 33.4 ms. No browser errors or failed loads were reported.
- 105 distinct world chunks became resident. The world queue was empty at all 16 checkpoints. Both returns to Maidan recorded 27 resident chunks, ten vegetation tiles, 529 geometries and ten textures.
- Peak reported heap was 241.1 MB on lap one and 243.7 MB on lap two. Post-GC measurements before and after the run went from 17.2 to 15.4 MB of JS heap and from 168.8 to 174.6 MB of backing storage. Scene geometry arrays increased from 107.5 to 113.1 MB. The cold start and return have different resident sets. Use the repeated returns and the separate four-cycle measurements for stability. The cold-start delta cannot establish a leak rate.

## Reproduction

Start `npm run dev` in the repository root. Set `BASE_URL` if the server is on another port. Use installed Chrome and the project Python environment with `tools/kyiv/requirements.txt`. Run the performance commands sequentially.

```sh
node tools/kyiv/env_screenshots.cjs /tmp/kyiv-seasons '' seasons
node tools/kyiv/environment/contact_sheets.cjs /tmp/kyiv-seasons /tmp/kyiv-sheets
node tools/kyiv/env_screenshots.cjs /tmp/kyiv-bridges '' bridges
node tools/kyiv/environment/swing.cjs /tmp/kyiv-swings
node tools/kyiv/env_profile.cjs endurance /tmp/kyiv-endurance.json
node tools/kyiv/env_profile.cjs capped /tmp/kyiv-districts.json
node tools/kyiv/routes.cjs uncapped /tmp/kyiv-landmarks.json
npm run typecheck
npm run build
node --test tools/kyiv/*.test.mjs
python -m unittest discover -s tools/kyiv -p 'test_*.py'
for check in tools/kyiv/environment/verify_*.py; do python "$check" || exit 1; done
```

To rebuild the traffic tiles from the local Kyiv cache and released meshes, run `python tools/kyiv/environment/generate_road_graph.py` and `python tools/kyiv/environment/generate_transport.py`. These commands overwrite generated traffic assets.
