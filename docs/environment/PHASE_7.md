# Phase 7 — Environmental polish

Keep summer daylight as the default. Retain the existing world assets, collision
geometry and gameplay tuning. Use the [original plan](../plans/ADDING_DETAILS.md)
and [camera bookmarks](../../tools/kyiv/environment/baseline_cameras.json).

## 7.1 — Seasonal vegetation and lighting transitions (implemented)

- Blend seasons on V, including interrupted changes. Keep summer material
  colors intact. Match park surfaces to the canopy without recoloring roads.
- Separate ground cover from chestnuts. Preserve hedge volume, retire flower
  beds for winter and keep conifers green. Anchor wind at the roots.
- Blend N across the sky, surface lighting, pools and vehicle beams. Check
  stationary lamps as well as moving views. Preserve immediate QA overrides.
- Check the four seasonal endpoints, interrupted transitions and shader
  compilation in Chrome. Run typecheck, build and the Node suite.

## 7.2 — District and street lighting (implemented)

Compare Khreshchatyk, Podil, Obolon, Holosiiv and the Left Bank in matched
day and night views. Tune warmth using the lamp catalog and local context.
Check emissive shelters, kiosks, interiors and road markings. Inspect canopy
shade and ground contact on slopes before adjusting materials or placements.
Keep the six local lights and instanced pools within their current budgets.

## 7.3 — Density and distance transitions (implemented)

Inspect forest cluster overlap, ground cover density and tree silhouette
changes on slow walks and fast swings at each quality level. Measure pool
saturation before raising caps. Compare the seven scripted routes with
[6D](phase6d/metrics.json) on the same hardware and settings. Record any
regressions, fixes and remaining issues in the progress log.

Phase 8 owns the full camera matrix, Holosiiv reframing, cross-district
endurance run and final report. Transit geometry refinements stay separate.
