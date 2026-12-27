# Stage 2: model the bridges you researched

BR = /private/tmp/claude-501/s/319895016636/scratchpad/br, REPO = /Users/oleksiiovdiienko/web_projects/kyiv_verse,
KIT = REPO/tools/kyiv/landmarks.

Read first: KIT/bridge_kit.py (all of it), class Part in KIT/kit.py (face, box, lathe, beam, prism, text, arch, body)
and BR/example/bridges_sample.py (a short working module; copy its structure).

You own exactly one new file, KIT/bridges_<group>.py (name given in the message). Edit no other file in REPO, run no git
commands, start no agents, install nothing. kit.py, bridge_kit.py and bridge_render.py are shared: if one has a bug or lacks
something, work around it in your own file and tell me in the final message.

## Module contract
- `AXES = {"name": Axis(...)}` and `MODELS = {"name": (build, build_collider)}`; build(lod) returns a Part, build_collider() a Part.
  Write the MODELS entries exactly as `"name": (` so the renderer can find them. Bridge names as in KIT/survey.json.
- Axis lines come from mapped ways in survey.json (use `way`, `middle`). u runs west to east, w to the right of travel
  (south when heading east). `f(u, y, w)` is relative to the deck, `f.flat(u, y, w)` absolute. The river surface is about -1.
  Deck ends must land on the terrain: deck height = `f.ground(u) + 0.3` there. Pier feet start 3 to 4 m below `f.ground(u, w)`.
- Bridge-specific paint: `PALETTE.update(landmark_paint_<bridge>="hex")`, at most two per bridge; otherwise use existing PALETTE names.
  `landmark_emissive*` glows at night. The name decides the material, so keep to one name per real material.
- Write compact, readable code like the sample and towers.py: named constants with real metres, small functions per element
  (pylon, stays, girder, piers), a docstring with the source of the main dimensions, no dead code, no per-bridge copy of kit functions.
  Share helpers between your bridges.

## Levels
- LOD0 (nearer than 150 m): everything that is recognisable at walking distance: girder ribs and bracing, bearings, hangers,
  railing, curbs, lamps, lane marks, tracks (rails and sleepers as simple strips), catenary masts, stairs, pylon doors and ladders,
  gantries, expansion joints. Aim for 25-60 thousand triangles, hard limit 80 thousand.
- LOD1 (to 520 m): silhouette plus main members, up to about 12 thousand.
- LOD2 (farther): skyline shape, all pylons, arches, piers and enough stays or truss diagonals to read, up to about 2 thousand.
  Thin members must be thicker here (0.4 to 0.8 m) or they flicker.
- Collider: up to about 2 thousand triangles. Closed simple volumes for everything a player can stand on, hit or swing from:
  deck (with real top height at the walking surface, including raised footways within 5 cm), parapets only if solid,
  piers, pylons, arch ribs, top chords, main cables of the suspension bridge. No railings, lamps, stays or hangers.
- Never leave coplanar overlapping faces: lift paving 2 to 3 cm above what it covers. Faces are one-sided: check windings.

## Look at it
KYIV_WORLD=BR/world /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P KIT/bridge_render.py -- \
  NAME LOD shots.json OUTFOLDER [--bare] [--backs] [--final]
See its docstring for the shots format (camera by game position, or by [u, y, w] on the axis). Four shots take about 5 s.
It prints triangle counts. Use the full absolute paths. Write shots, output and logs in BR/render/<bridge>/ only and
send Blender's log to a file, then grep it for MODEL, SHOT, Error, Traceback.
- `--backs` must show no red anywhere, from above, below and both sides, for every level and for the collider (LOD -1).
- Recreate the camera of at least three reference photos per bridge (side elevation, three-quarter or aerial, on deck or below),
  put photo and render next to each other in one image, LOOK at it with Read, list the differences, fix them, repeat.
  Do at least three rounds per bridge. Proportions and silhouette first, then details, then colour.
- Look closely at joints: pier to girder, stay to pylon, deck end to ground, arch foot to pier. Nothing may float or stick out.
- Save the final comparisons as BR/render/<bridge>/compare_<view>.jpg (photo left, render right, same height, no text) and the
  shots as BR/render/<bridge>/shots.json with four good views named hero, side, deck, under and one named night ("night": true).

Machine use: run one Blender at a time. Do not use --final (slow) more than once per bridge.

Final message under 300 words: per bridge triangles (LOD0/1/2/collider), what matches, what you simplified or guessed,
known defects, kit problems. Say plainly what you did not check.
