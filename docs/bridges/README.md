# Kyiv bridges, 2026-12-27

Thirteen bridges modeled in Blender from mapped outlines and photographs, then exported to the game as landmark chunks.

![All thirteen bridges](overview.jpg)

The images are Cycles renders of the closest detail level in the game's own terrain. The editable scene is saved outside the repository as `kyiv_bridges.blend`.

![Bridges in the game](game.jpg)

## Models

Triangles by detail level, then the collider. LOD0 loads within 150 m of the bridge and LOD1 within 520 m.

| Bridge | Built | What is modeled | LOD0 | LOD1 | LOD2 | Collider | Images | Sources |
|---|---|---|---|---|---|---|---|---|
| Parkovyi | 1957 | Pedestrian suspension bridge, 180 m main span | 49,684 | 4,128 | 1,576 | 1,916 | [renders](parkovyi.jpg), [photo beside render](compare-parkovyi.jpg) | [notes](research/parkovyi.md) |
| Glass | 2019 | Pedestrian and cycle bridge over Volodymyrskyi Descent | 32,292 | 5,422 | 1,000 | 876 | [renders](glass.jpg), [photo beside render](compare-glass.jpg) | [notes](research/glass.md) |
| Venetian | 1966 | Concrete arch to Hydropark | 18,310 | 2,746 | 1,174 | 1,538 | [renders](venetian.jpg), [photo beside render](compare-venetian.jpg) | [notes](research/venetian.md) |
| Metro | 1965 | Two-level concrete arches with the metro on top, Dnipro station portal and statues | 74,497 | 11,301 | 2,457 | 1,632 | [renders](metro.jpg), [photo beside render](compare-metro.jpg) | [notes](research/metro.md) |
| Rusanivka Metro | 1965 | Beam bridge, road beside two metro tracks | 28,704 | 1,868 | 758 | 582 | [renders](rusanivka_metro.jpg), [photo beside render](compare-rusanivka_metro.jpg) | [notes](research/rusanivka_metro.md) |
| Paton | 1953 | Welded steel girders, 1.54 km, pavilions and columns at the ends | 71,510 | 10,470 | 2,218 | 1,376 | [renders](paton.jpg), [photo beside render](compare-paton.jpg) | [notes](research/paton.md) |
| Pivnichnyi | 1976 | Cable-stayed, one A-shaped pylon | 36,578 | 4,881 | 1,168 | 2,326 | [renders](pivnichnyi.jpg), [photo beside render](compare-pivnichnyi.jpg) | [notes](research/pivnichnyi.md) |
| Pivdennyi | 1990 | Cable-stayed, H-shaped pylon, road with a covered metro line | 67,335 | 9,714 | 2,091 | 3,603 | [renders](pivdennyi.jpg), [photo beside render](compare-pivdennyi.jpg) | [notes](research/pivdennyi.md) |
| Havanskyi | 2007, 2010 | Two parallel haunched girder decks | 32,748 | 3,976 | 812 | 1,400 | [renders](havanskyi.jpg), [photo beside render](compare-havanskyi.jpg) | [notes](research/havanskyi.md) |
| Darnytskyi | 2010 | Road and rail, three steel tied arches | 62,884 | 7,462 | 1,480 | 1,772 | [renders](darnytskyi.jpg), [photo beside render](compare-darnytskyi.jpg) | [notes](research/darnytskyi.md) |
| Darnytsia railway | 1951 | Three steel trusses between concrete arches | 53,086 | 8,256 | 2,008 | 2,044 | [renders](darnytsia_rail.jpg), [photo beside render](compare-darnytsia_rail.jpg) | [notes](research/darnytsia_rail.md) |
| Podilskyi | opened 2023–2025 | 344 m steel arch, two levels, approaches to both banks | 47,322 | 11,382 | 2,112 | 2,428 | [renders](podilskyi.jpg), [photo beside render](compare-podilskyi.jpg) | [notes](research/podilskyi.md) |
| Rybalskyi railway | 1929, rebuilt 1945 | Row of steel trusses, 1.43 km | 38,712 | 12,258 | 2,072 | 1,628 | [renders](rybalskyi_rail.jpg), [photo beside render](compare-rybalskyi_rail.jpg) | [notes](research/rybalskyi_rail.md) |

All bridge files together are 5.3 MB. Each bridge loads as the player approaches.

## Accuracy

- Plans follow [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL 1.0). Span lengths come from the sources listed in the notes where one was found.
- Most heights, pier sizes and railing details are estimates from photographs, with an expected error of about 1 to 2 m. They are not survey data.
- Least certain: Podilskyi heights (the photo fits disagree; the deck is set 28 m and the arch crown 75 m above water) and its approach pier spacing, the Pivdennyi stay count, and the west metro portal of Pivdennyi.
- The game terrain has a sample every 30 m, so some deck ends are lower or longer than the real ones. The piers of the Glass bridge are about 17 m high; the real ones are 22 and 32 m.
- The last eastern pier of the Metro bridge and the Parkovyi west landing are partly inside the terrain.
- Simplified: masonry textures, murals, coats of arms, masts and guard rails. Night colors of the light shows are not modeled.
- The old Rybalskyi footbridge is left out because it has been partly dismantled since 2020. [Notes](research/rybalskyi_foot.md) are kept.

## Changes to the map around the bridges

- The river is level from the northernmost to the southernmost bridge. Before, it followed radar samples and climbed its banks by 10 m or more in places.
- 3,801 triangles of flat road that lay on the water under the bridges are gone.
- Eight generic boxes that stood in for pylons, bridge decks and Dnipro metro station are gone.
- Ground that covered parts of the decks is cut lower in eight places.

## Tests

Landing (`landing.cjs`): the real player controller landed on all 637 deck and pylon points tried, 49 per bridge, and on all points of the earlier landmarks.

Swinging: from 603 starts beside the decks with the web button held, 599 attached to the bridge. This was a one-off script and is not in the repository.

Frame rate: MacBook Pro (M4 Pro), Chrome (headless), 1512 × 982 at 2x, Vite dev server, same scripted path in both builds. "Before" is commit 9bf9eeb. One run each, so small differences are noise.
E: Parkovyi, Metro, Paton, Darnytskyi. F: Pivnichnyi, Rybalskyi railway, Podilskyi, Havanskyi. Pivdennyi is on neither route.

| Route | Avg FPS at 60 Hz | Avg FPS uncapped | 1% low uncapped | p99 ms uncapped | Frames >33 ms | Draws median / max | k triangles median / max |
|---|---|---|---|---|---|---|---|
| E before | 60 | 193 | 93.9 | 10.1 | 0 | 39 / 71 | 174.6 / 407.9 |
| E after | 60 | 186 | 87.7 | 10.7 | 0 | 63 / 89 | 221.2 / 443.9 |
| F before | 60 | 184.1 | 87.2 | 10.7 | 0 | 60 / 90 | 326.1 / 389.6 |
| F after | 60 | 177.7 | 82.6 | 11.1 | 0 | 84 / 114 | 364.7 / 463.4 |

Without the frame cap the bridges cost about 4% of the average frame rate on these routes. Other computers and phones were not tested.

The tile-crossing test (`profile.cjs`) passes with 10 of 10 crossings at 60 FPS. `verify.py`, the unit tests, `npm run typecheck` and `npm run build` pass.

## Photo credits

The comparison images combine a cropped or resized photograph with a render. Each is available under the licence of its photograph.

| Image | Photograph | Author | Licence |
|---|---|---|---|
| compare-parkovyi.jpg | [Bridge to Trukhanov island.jpg](https://commons.wikimedia.org/wiki/File:Bridge_to_Trukhanov_island.jpg) | AlexanderVovck | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| compare-glass.jpg | [Киев, 2020 год, 38.jpg](https://commons.wikimedia.org/wiki/File:%D0%9A%D0%B8%D0%B5%D0%B2,_2020_%D0%B3%D0%BE%D0%B4,_38.jpg) | Mitte27 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| compare-venetian.jpg | [Венеційський міст.jpg](https://commons.wikimedia.org/wiki/File:%D0%92%D0%B5%D0%BD%D0%B5%D1%86%D1%96%D0%B9%D1%81%D1%8C%D0%BA%D0%B8%D0%B9_%D0%BC%D1%96%D1%81%D1%82.jpg) | Qypchak | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| compare-metro.jpg | [3 Міст Метро.jpg](https://commons.wikimedia.org/wiki/File:3_%D0%9C%D1%96%D1%81%D1%82_%D0%9C%D0%B5%D1%82%D1%80%D0%BE.jpg) | Волтарс | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| compare-rusanivka_metro.jpg | [Метро - panoramio (2).jpg](https://commons.wikimedia.org/wiki/File:%D0%9C%D0%B5%D1%82%D1%80%D0%BE_-_panoramio_%282%29.jpg) | Maksym Kozlenko | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) |
| compare-paton.jpg | [Kyiv - Paton bridge bottom view.jpg](https://commons.wikimedia.org/wiki/File:Kyiv_-_Paton_bridge_bottom_view.jpg) | Віктор Полянко | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| compare-pivnichnyi.jpg | [Moscow Bridge.jpg](https://commons.wikimedia.org/wiki/File:Moscow_Bridge.jpg) | Imass ua | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| compare-pivdennyi.jpg | [Південний міст у Києві.JPG](https://commons.wikimedia.org/wiki/File:%D0%9F%D1%96%D0%B2%D0%B4%D0%B5%D0%BD%D0%BD%D0%B8%D0%B9_%D0%BC%D1%96%D1%81%D1%82_%D1%83_%D0%9A%D0%B8%D1%94%D0%B2%D1%96.JPG) | Artemka | Public domain |
| compare-havanskyi.jpg | [Київ. Гаванський міст зранку.jpg](https://commons.wikimedia.org/wiki/File:%D0%9A%D0%B8%D1%97%D0%B2._%D0%93%D0%B0%D0%B2%D0%B0%D0%BD%D1%81%D1%8C%D0%BA%D0%B8%D0%B9_%D0%BC%D1%96%D1%81%D1%82_%D0%B7%D1%80%D0%B0%D0%BD%D0%BA%D1%83.jpg) | Ольжич Мушинський | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| compare-darnytskyi.jpg | [2019-07-22 Darnytsia Bridge, Kyiv.jpg](https://commons.wikimedia.org/wiki/File:2019-07-22_Darnytsia_Bridge,_Kyiv.jpg) | Maksym Kozlenko | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| compare-darnytsia_rail.jpg | [Дарницький міст.jpg](https://commons.wikimedia.org/wiki/File:%D0%94%D0%B0%D1%80%D0%BD%D0%B8%D1%86%D1%8C%D0%BA%D0%B8%D0%B9_%D0%BC%D1%96%D1%81%D1%82.jpg) | Leonid Andronov | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0) |
| compare-podilskyi.jpg | [Арково-підвісний міст через Дніпро.jpg](https://commons.wikimedia.org/wiki/File:%D0%90%D1%80%D0%BA%D0%BE%D0%B2%D0%BE-%D0%BF%D1%96%D0%B4%D0%B2%D1%96%D1%81%D0%BD%D0%B8%D0%B9_%D0%BC%D1%96%D1%81%D1%82_%D1%87%D0%B5%D1%80%D0%B5%D0%B7_%D0%94%D0%BD%D1%96%D0%BF%D1%80%D0%BE.jpg) | Заварзін | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| compare-rybalskyi_rail.jpg | [Петровский железнодорожный мост Киев.jpg](https://commons.wikimedia.org/wiki/File:%D0%9F%D0%B5%D1%82%D1%80%D0%BE%D0%B2%D1%81%D0%BA%D0%B8%D0%B9_%D0%B6%D0%B5%D0%BB%D0%B5%D0%B7%D0%BD%D0%BE%D0%B4%D0%BE%D1%80%D0%BE%D0%B6%D0%BD%D1%8B%D0%B9_%D0%BC%D0%BE%D1%81%D1%82_%D0%9A%D0%B8%D0%B5%D0%B2.jpg) | Апатинаити | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) |

The research notes list every other photograph that was studied. Those are not included in the repository.
