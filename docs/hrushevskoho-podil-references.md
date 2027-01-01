# Hrushevskoho #28/2 → Volodymyrskyi Descent → Poshtova Square → Sahaidachnoho #4 References

This document records the street-level photo analysis and resulting baked 3D world chunks for the corridor from **вулиця Михайла Грушевського, 28/2** (`50.44558, 30.53842`, world `x=951, z=-64`) through European Square, Volodymyrskyi Descent, and Poshtova Square to **вулиця Петра Сагайдачного, 4** (`50.45972, 30.52443`, world `x=-40, z=-1639`).

Geometry, footprints, street centerlines, retaining walls, fences, stairs, and metro entrances are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL 1.0), fetched once via Overpass into `/tmp/hrushevskoho_podil_osm.json` (26,681 elements).

## Baked Chunks

| Chunk | Module | Description |
|---|---|---|
| `hrushevskoho_podil` | `tools/kyiv/hrushevskoho_podil_street.py` | Rebuilt carriageways (smooth dark grey asphalt on upper Hrushevskoho & Poshtova/Sahaidachnoho; dark grey granite cobblestone `sett` on lower Hrushevskoho & Volodymyrskyi Descent), raised granite kerbs, patterned sidewalks (Konstytutsii Square warm pinkish-terracotta/grey pavers, Volodymyrskyi Descent asphalt sidewalks, Poshtova Square light grey granite plaza), lane markings, zebra crossings, lawns, tree pits. Excludes existing `khreshchatyk` extent at European Square. |
| `hp_props` | `tools/kyiv/landmarks/hrushevskoho_podil_props.py` | Low rough-hewn dark-grey rubble granite retaining walls with flat coping slabs along Volodymyrskyi Descent; white rusticated piers + black wrought-iron park fencing with gilded medallions along Mariinskyi/Konstytutsii/Library; silver circular pedestrian guardrails (Dynamo #3, Library #1) and black wrought-iron guardrail (Hotel Riviera); fluted, metal, and terracotta bollards; square granite tree-pit borders; Poshtova metro entrance `М` signs. |
| `hp_hrush_upper` | `hrushevskoho_podil_quarter.py`, `hrushevskoho_podil_sights.py`, `hrushevskoho_podil_blocks.py` | Upper Hrushevskoho (`z >= -420`): #28/2 Arsenalets (mint-sage brick, charcoal plinth), #26/1 Hotel Kyiv (20F concrete grid slab + podium + `ГОТЕЛЬ КИЇВ`), #22 Halperin Mansion (turquoise-teal stucco + zinc dome), #5 Verkhovna Rada (ivory neoclassical + ribbed glass dome), Mariinskyi Palace (turquoise-aqua stucco + cream trim), #12/2 Cabinet of Ministers (dark granite plinth + pale colossal colonnade). |
| `hp_hrush_lower` | `hrushevskoho_podil_quarter.py`, `hrushevskoho_podil_sights.py` | Lower Hrushevskoho (`-860 <= z < -420`): #8/16 grey mansard corner, #6 National Art Museum of Ukraine (grey-taupe Doric temple portico, grand stone steps, seated lions), #4 cream-beige tile facade, #3 Dynamo Stadium colonnade (white Doric columns + royal blue entablature), #1 National Parliamentary Library (golden-ochre stucco + cream pilasters + dark green roof). |
| `hp_volodymyrskyi` | `hrushevskoho_podil_quarter.py` | Volodymyrskyi Descent (`-1410 <= z < -860`): historic corridor buildings flanking the steep cobblestone descent while preserving `landmark_glass` overhead. |
| `hp_poshtova_sahaidachnoho` | `hrushevskoho_podil_quarter.py`, `hrushevskoho_podil_sights.py`, `hrushevskoho_podil_nativity.py` | Poshtova Square & Sahaidachnoho (`z < -1410`): Church of the Nativity of Christ (detailed model, see below), Hotel Riviera (#15, peach stucco + dark reddish-brown granite arcade), Poshtova station (#2), Sahaidachnoho #4 (terracotta/coral-red stucco, dark maroon plinth, cream window surrounds, dark red hipped roof), #6, #11, #1. |

## Cross-Tile Infrastructure Updates

- `tools/kyiv/landmarks/kit.py`: added `"grid_0_-1"` to `ground(x, z)` so landmarks north of `z = -1050` resolve terrain height.
- `tools/kyiv/environment/grade_roads.py`: added `"hrushevskoho_podil"` to `STREETS` and `"grid_0_-1"` to the rebuilt-street grading list.
- `tools/kyiv/landmarks/generate.py`: registered `hrushevskoho_podil_quarter` and `hrushevskoho_podil_props`.

## Analyzed Wikimedia Commons Photographs

All photographs were downloaded locally to scratch storage for visual inspection only and are not redistributed in this repository.

### Segment 1 — Upper Hrushevskoho (`#28/2` → Cabinet of Ministers `#12/2`)
- `File:Київ Грушевського Михайла вул. 28.jpg` — Сарапулов, CC BY-SA 4.0 — GPS `50.445261, 30.539153`, `2016-04-19 18:24:02`, inferred heading S/SW at #28/2 corner
- `File:Ул.Грушевского - panoramio.jpg` — anchishkyn, CC BY 3.0 — GPS `50.446085, 30.538956`, `2009-08-12`, inferred heading SW at #28/2 upper balconies
- `File:Hotel "Kyiv" - Гостиница "Киев" - panoramio.jpg` — kuchin ster, CC BY 3.0 — GPS `50.446396, 30.537980`, `2007-07-17`, inferred heading S/SW at Hotel Kyiv #26/1
- `File:Київ Грушевського Михайла вул. 22.jpg` — Сарапулов, CC BY-SA 4.0 — GPS `50.446575, 30.536964`, `2016-04-19 18:30:24`, inferred heading SW at Halperin Mansion #22
- `File:ВРУ та готель Київ.jpg` — Волтарс, CC BY-SA 4.0 — GPS `50.447222, 30.536667`, `2025-08-24 13:26:27`, inferred heading SE across Rada toward Hotel Kyiv
- `File:Будівля Верховної Ради України.jpg` — Волтарс, CC BY-SA 4.0 — GPS `50.447222, 30.536667`, `2012-12-11 13:30:52`, inferred heading NW/W at Verkhovna Rada
- `File:Маріїнський палац, вулиця Грушевського.jpg` — Billchik, CC BY-SA 4.0 — GPS `50.448056, 30.537778`, `2016-09-11 10:47:13`, inferred heading NE at Mariinskyi Palace & fence
- `File:Cabinet of Ministers - Кабинет министров - panoramio.jpg` — kuchin ster, CC BY 3.0 — GPS `50.447811, 30.534943`, `2007-07-17`, inferred heading W/NW at CabMin #12/2
- `File:Київ Грушевського Михайла вул. 12.jpg` — Сарапулов, CC BY-SA 4.0 — GPS `50.447894, 30.533650`, `2016-04-19 19:19:25`, distant view from park side
- `File:Грушевського, 8-16.JPG` — Олекса-Київ, Public domain — Feb 2010, inferred heading SW at #8–16 cobblestone transition

### Segment 2 — Lower Hrushevskoho (Cabinet of Ministers `#12/2` → European Square)
- `File:Кабмін фото 2018-1.jpg` — Ольжич Мушинський, CC BY-SA 4.0 — GPS `50.447778, 30.533333`, `2018-07-02 18:07:09`, heading SW at CabMin curve
- `File:Mykhaila Hrushevskoho street in Kyiv.jpg` — Dimant, CC BY-SA 3.0 — `2011-12-03`, asphalt carriageway & park fence
- `File:Kyiv - Hrushevskoho str 4.jpg` — Віктор Полянко, CC BY-SA 4.0 — `2019-08-18 17:29:19`, heading SW at #4 on dark granite sett
- `File:National Art Museum of Ukraine 20190505.jpg` — Suicasmo, CC BY-SA 4.0 — `2019-05-05 19:19:09`, heading SW at NAMU #6 portico, steps & lions
- `File:2018 - Національний художній музей України.jpg` — Moahim, CC BY-SA 4.0 — GPS `50.449167, 30.530556`, `2016-10-23 17:33:22`, wide twilight view of NAMU
- `File:Kyiv Lobanovsky Dynamo Stadium Entrance 2.jpg` — Валерий Дед, CC BY 3.0 — GPS `50.450667, 30.529086`, heading NE at Dynamo colonnade & asphalt-to-sett seam
- `File:3 Mykhaila Hrushevskoho Street, Kiev . - Pechersk 28 09 13 136.jpg` — Wadco2, CC BY-SA 3.0 — `2013-09-28 13:14:22`, heading NE at #3 pavilion
- `File:Національна бібліотека України імені Ярослава Мудрого.jpg` — SvitlanaVyslinska (WMUA), CC BY-SA 4.0 — `2026-06-15 08:48:11`, heading NE at Library #1
- `File:Kiev, Hrushevskoho str., 1.JPG` — Xsandriel, CC BY-SA 3.0 — `2012-03-10 14:08:08`, heading N/NE across sett carriageway at Library #1

### Segment 3 — Volodymyrskyi Descent (European Square → Poshtova Square)
- `File:Kyiv - Volodymyrskyi uzviz.jpg` — Віктор Полянко, CC BY-SA 4.0 — GPS `50.455278, 30.528611`, `2025-06-29 14:25:06`, elevated heading E/NE toward Magdeburg stairs
- `File:2019-07-13 Volodymyrskyi Descent, Kyiv, Ukraine.jpg` — Maksym Kozlenko, CC BY-SA 4.0 — GPS `50.455250, 30.527547`, `2019-07-13 15:49:27`, elevated heading S uphill
- `File:Спускаючись Володимирським Узвозом.jpg` — Sergij Pylypenko, CC BY-SA 4.0 — GPS `50.454471, 30.527690`, `2013-10-13 13:21:07`, heading N/NW on W sidewalk
- `File:Volodymyrskyi Descent.jpg` — Sergiy Klymenko, CC BY-SA 3.0 — GPS `50.455575, 30.527711`, pre-2019 heading S uphill
- `File:Сходи до колони Магдебурзького права, Володимирський узвіз.JPG` — Nick Grapsy, CC BY-SA 4.0 — GPS `50.455278, 30.528611`, `2014-09-10 16:38:19`, Magdeburg stairs
- `File:Нестандартний знак «аварійно небезпечна ділянка», 2022-10-26, 161307C.jpg` — Base, CC BY-SA 4.0 — GPS `50.453967, 30.527785`, `2022-10-26 16:13:08`, suspended curve warning sign
- `File:Фільтр в урочищі «Палестина» Київ Володимирський узвіз, 1.JPG` — Prymasal, CC BY-SA 4.0 — GPS `50.454678, 30.527204`, `2014-03-29 13:24:37`, heading W/SW at Filter in Palestyna
- `File:Kyiv - Filarmonia with bus.jpg` — Віктор Полянко, CC BY-SA 4.0 — GPS `50.453333, 30.528056`, `2025-06-29 14:34:14`, heading E at National Philharmonic

### Segment 4 — Poshtova Square → Petra Sahaidachnoho #4
- `File:P81030-113718 (44908772444).jpg` — Sasha India, CC BY 2.0 — GPS `50.459176, 30.524492`, `2018-10-30 11:37`, heading NW from Hotel Riviera
- `File:P81030-113722 (31761233628).jpg` — Sasha India, CC BY 2.0 — GPS `50.459279, 30.524557`, `2018-10-30 11:37`, heading NW toward #4 corner
- `File:Kiev - Nativity of Christ Church.jpg` — Paweł 'pbm' Szubert, CC BY-SA 3.0 — GPS `50.459241, 30.524895`, `2013-05-23 11:41:36`, straight-on front elevation
- `File:Фунікулер, нижній вхід.jpg` — Maksimryabenko, CC BY-SA 4.0 — GPS `50.458766, 30.524318`, `2016-09-09 13:44:32`, heading SW/W at Funicular lower station
- `File:Нижняя станция киевского фуникулёра.jpg` — Васин Алексей, CC BY-SA 4.0 — GPS `50.459192, 30.524762`, `2012-04-29 17:53:33`, heading W/SW at Funicular lower station
- `File:Сагайдачного, 4. Квітень 16.jpg` — Константинъ, CC BY-SA 4.0 — GPS `50.459685, 30.524394`, `2016-04-22 18:57:05`, heading N/NE at Sahaidachnoho #4
- `File:Podol 25 09 13 007.jpg` — Wadco2, CC BY-SA 3.0 — GPS `50.459685, 30.524393`, `2013-09-25 15:06:50`, wider corner view of Sahaidachnoho #4
- `File:Podil, Kiev, Ukraine, 04070 - panoramio (228).jpg` — Maksym Kozlenko, CC BY-SA 3.0 — GPS `50.459197, 30.524600`, `2013-01-13`, heading NW across Poshtova Sq

### Church of the Nativity of Christ (`hrushevskoho_podil_nativity.py`)
Plan and heights: OpenStreetMap way `107086055` and its `building:part` ways (© OpenStreetMap contributors, ODbL).
Facades, dome (eight round windows), bell tower, apse and fence:

- `File:2013-01-13 Nativity of Christ Church, Kiev.jpg` — Maksym Kozlenko, CC BY-SA 4.0 — GPS `50.458900, 30.524900`, `2013-01-13`, road (south-west) side
- `File:2013. Kiev 050.jpg` — Andrey Butko, CC BY-SA 3.0 — `2013-10-27`, west front and bell tower
- `File:Kiev 029.jpg`, `File:Kiev 037.jpg` — Andrey Butko, CC BY-SA 3.0 — `2010-01-04`, apse and side
- `File:Київ Поштова площа.jpg` — Prymasal, CC BY-SA 4.0 — GPS `50.459302, 30.525820`, `2015-06-05`, dome colour in summer
- `File:Nativity of Christ Church, Kiev (29189220137).jpg` — Andrew Milligan sumo, CC BY 2.0 — `2018-04-28`, portico close-up
- `File:План церкви Різдва Христового архітектор Меленський.jpg` — AnatolyPm, CC BY-SA 4.0 — Melensky's plan and side elevation

## Known Approximations

- The terrain falls about 2 m across the church site, so its river side stands on a taller granite base than in reality; the floor is level with the Sahaidachnoho pavement.
- The church's interior, iconography and the lettering on the Shevchenko plaque are not modelled.

- Volodymyrskyi Descent and Sahaidachnoho down to Poshtova Square are level from side to side, on a grade averaged along the centreline; the surrounding hillside is cut and filled to meet them, and the descent's pavements are about 3.5 m wide.
- Buildings between major landmarks without dedicated close-up photos use corridor-appropriate historic Kyiv stucco palette defaults.
- Retaining walls, park fences, and bollards follow OSM `barrier=*` geometry supplemented by photo-observed runs along Volodymyrskyi Descent, Dynamo #3, Library #1, Hotel Riviera, and Sahaidachnoho #4.
- Materials use flat painterly `landmark_paint_hp_*` slots bound by `src/render/materialBinder.ts` (no 4K PBR image textures).
