# Palats Ukraina and Velyka Vasylkivska corridor references

The corridor runs south along Velyka Vasylkivska from Olimpiiska (#74–#80, updated in `ol_vasylkivska_even_6`) through Dilova, Ivan Fedorov, Laboratorna, and Yevhena Konovaltsia to Metro Palats Ukraina and #120: **181 newly surveyed buildings** (including 2 multipolygon relations) in `palats_ukraina_plan.json`, plus 5 upgraded buildings on the south edge of `olimpiiska_plan.json`.

Outlines, street names, house numbers, levels, and mapped shop names come from [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL 1.0), fetched once via Overpass into `/tmp/palats_ukraina_osm.json` (9,817 elements; bbox `50.4185,30.5115,50.4328,30.5255`).
Facades were modeled from user-supplied street-level reference photographs (viewed locally for modeling only, not redistributed) and published architectural facts for landmark buildings.

## Baked Chunks

### Buildings

| Chunk | Side / Band | Module | Highlights |
|---|---|---|---|
| `ol_vasylkivska_even_6` | West (even), #74–#80 | `olimpiiska_south.py` | Upgraded #74 (`220891260`), #76 (`45776488`, Mafia), #76-А (`633421221`, Trallebus pub), #78 (`45775303`, neoclassical school), #80 (`45776495`, 9F ribbon slab) |
| `pu_even_1` | West (even), north of Dilova | `palats_ukraina_even.py` | #82 (`45776502`, mint tenement, LB Dessous), #84/20 (`45776489`, mint Stalinka corner, rounded bay, ivy, Villa Gross) |
| `pu_even_2` | West (even), Dilova → Ivan Fedorov | `palats_ukraina_even.py` | #86 (`45776510`, Yamaha), #88 (`152183338`, Eurasia / Forest Pub), #90 (`152183341`, brick Stalinka, БІБЛІОТЕКА, archway), #92 (`152183343`), #94 (`45776520`, 16F cream slab + black-glass annex) |
| `pu_even_3` | West (even), Ivan Fedorov → Laboratorna | `palats_ukraina_even.py` | #96 (`45765242`, ochre neoclassical mansion), #98 (`45765243`, 13F butter-yellow Art Nouveau + tower), #100 Toronto-Kyiv (`r2193349`) & Holiday Inn (`223998994`), #102 (`45765239`, dusty-pink sawtooth balcony slab) |
| `pu_even_4` | West (even), Laboratorna → Konovaltsia | `palats_ukraina_even.py` | #104 (`45765245`, 4-column red-granite Polyclinic), #106 (`45765236`, pastel mint/pink Art Nouveau), #108 (`45765246`), #110–#112 & neighbors |
| `pu_even_5` | West (even), south of Konovaltsia | `palats_ukraina_even.py` | #114 (`31614136`), #114-Б APOLLO (`702349370`), #116 (`282885307`), #118–#120, ЖК Володимирський (`456214684`), Nimetska neighbors |
| `pu_odd_1` | East (odd), north of Dilova | `palats_ukraina_odd.py` | #63 (`143946834`, 3F Renaissance historicism), #65 (`45776503`), Dilova corners |
| `pu_odd_2` | East (odd), Dilova → Ivan Fedorov | `palats_ukraina_odd.py` | #67/7 (`45776515`), #69 (`45776500`), #71-Б (`45776493`), #71 (`45776519`) |
| `pu_odd_3` | East (odd), Ivan Fedorov → Laboratorna | `palats_ukraina_odd.py`, `palats_ukraina_sights.py` | **KNLU #73** (`58169220`), **Clergy House / Music School №10 #75** (`321126390`), **St. Nicholas Cathedral #77** (`52572573`), **Capital BC #77-A** (`99058353`), #79, #81, #85-87 |
| `pu_odd_4` | East (odd), Laboratorna → Konovaltsia | `palats_ukraina_odd.py` | #89 (`185947816`, Smirnov Neo-Renaissance tenement), #91, #93, #95, #97, #101 |
| `pu_odd_5` | East (odd), south of Konovaltsia | `palats_ukraina_sights.py`, `palats_ukraina_odd.py` | **Palats «Ukraina» #103** (`30919864`) and side-street neighbors |

### Street Surface & Props

| Chunk | Module | Description |
|---|---|---|
| `vasylkivska_south` | `tools/kyiv/vasylkivska_street.py` | Velyka Vasylkivska carriageway (granite cobblestone north of Dilova transitioning to dark asphalt south of Dilova), raised granite kerbs, patterned sidewalks, square grassy tree pits, lane markings, zebra crossings, Palats Ukraina ceremonial plaza, Toronto-Kyiv plaza. Replaces overlapping `grid_0_1` road/street overlay and re-seats lamps/benches/trees/parked cars/traffic lanes. |
| `vv_props_north` | `tools/kyiv/landmarks/vasylkivska_props.py` | `ПРЕССА` kiosk (#76), `КВІТИ ЦІЛОДОБОВО` + yellow mini kiosk (#90 south), `ПРОДУКТИ · ESPRESSO` (#94), tree-pit borders, kerb light boxes, silver pedestrian guardrail at Ivan Fedorov corner |
| `vv_props_mid` | `tools/kyiv/landmarks/vasylkivska_props.py` | Toronto-Kyiv plaza beveled granite bollards, corner bollards, tree-pit borders, light boxes |
| `vv_props_south` | `tools/kyiv/landmarks/vasylkivska_props.py` | Metro Palats Ukraina underpass stair entrances with granite parapets, handrails, and lit blue `М` signs |

## Major Sights

- **St. Nicholas Roman Catholic Cathedral (`52572573`, #77)** — Vladyslav Horodetsky, 1899–1909 Neo-Gothic cathedral with twin ~58 m openwork Gothic spire towers facing Velyka Vasylkivska, three recessed pointed portals with triangular wimperg gables, central rose window, side buttresses, lancet windows, steep pitched slate roof, and crossing *signaturka* spire.
- **National Palace of Arts «Ukraina» (`30919864`, #103)** — 1965–1970 Soviet modernist trapezoidal concert hall (~28 m) with dark polished granite plinth, wide ceremonial front stairs, recessed blue-glass lobby behind a white-marble colonnade portico, overhanging bright limestone upper volume with vertical golden-anodized aluminum fins, rear fly-tower, and extruded `ПАЛАЦ «УКРАЇНА»` signage.
- **Toronto-Kyiv / Holiday Inn (`r2193349`, `223998994`, #100)** — Grey-taupe stone neo-Gothic/postmodern complex with projecting angled buttress fins, twin gable crowns, overhead 4F skybridge spanning the open plaza, grand stone stairs, and 20F Holiday Inn tower.
- **Kyiv National Linguistic University (`58169220`, #73)** — 10-storey modernist academic slab with horizontal window ribbons and `КНЛУ` entrance canopy.
- **Capital Business Center (`99058353`, #77-A)** — 9-storey modern green-glass and light-stone office building.

## Sources

1. **OpenStreetMap contributors (ODbL 1.0)** — building footprints, multipolygon relations (`r2193349`, `r19920467`), highway centerlines, crossings, footways, steps, plazas, grass/flowerbeds, levels, addresses, and shop/amenity names via Overpass API.
2. **User-supplied street-level reference photographs** (local review only, not redistributed):
   - Olimpiiska even side: #74, #76, #76-А, #78, #80
   - Dilova & mid corridor: #82, #84/20, Dilova intersection, #86, #88, #90, #94, Ivan Fedorov corner guardrail
   - Landmark zone: #96, #98, #100 Toronto-Kyiv & Holiday Inn
   - South corridor: #102, #104 Polyclinic, #106, #108
3. **Architectural references** — published descriptions of Horodetsky's St. Nicholas Cathedral (Kyiv) and the National Palace of Arts «Ukraina» (1965–1970).

## Known Approximations

- Buildings south of #108 (#110–#120) and yard/side-street neighbors without close-up reference photos use style defaults derived from mapped building use, storeys, and era.
- Colliders are simplified solid volumes up to the roofline (plus main tower shafts for St. Nicholas Cathedral and fly-tower for Palats Ukraina) without small ornament, spires, or recessed balconies.
- Ground-floor shop signs reflect mapped OSM names or observed reference facades; exact horizontal placement along each front is approximate.
- Material colors use flat painterly `landmark_paint_pu_*` and `landmark_paint_ol_*` palette slots bound by `src/render/materialBinder.ts` (no 4K PBR image textures).
- Only `grid_0_1` road/street overlays inside the Velyka Vasylkivska corridor were replaced; surrounding tiles remain untouched.

## Wikimedia Commons Photographs

Openly licensed reference photographs viewed locally during Phase 2 refinement (not redistributed in this repository):

- **#65** — [File:Kyiv, Chervonoarmiyska str. 65.JPG](https://commons.wikimedia.org/wiki/File:Kyiv,_Chervonoarmiyska_str._65.JPG), Xsandriel, CC BY-SA 3.0 (2012-09-01 14:35:38)
- **#67-7** — [File:Будинок житловий Київ Велика Васильківська вул., 67.JPG](https://commons.wikimedia.org/wiki/File:%D0%91%D1%83%D0%B4%D0%B8%D0%BD%D0%BE%D0%BA_%D0%B6%D0%B8%D1%82%D0%BB%D0%BE%D0%B2%D0%B8%D0%B9_%D0%9A%D0%B8%D1%97%D0%B2_%D0%92%D0%B5%D0%BB%D0%B8%D0%BA%D0%B0_%D0%92%D0%B0%D1%81%D0%B8%D0%BB%D1%8C%D0%BA%D1%96%D0%B2%D1%81%D1%8C%D0%BA%D0%B0_%D0%B2%D1%83%D0%BB.,_67.JPG), Prymasal, CC BY-SA 4.0 (2015-06-01 18:54:46)
- **#73** — [File:KNLU.jpg](https://commons.wikimedia.org/wiki/File:KNLU.jpg), DanielLee555, CC BY-SA 4.0 (2015-12-01)
- **#73_2** — [File:1-й корпус Киевского инъяза.jpg](https://commons.wikimedia.org/wiki/File:1-%D0%B9_%D0%BA%D0%BE%D1%80%D0%BF%D1%83%D1%81_%D0%9A%D0%B8%D0%B5%D0%B2%D1%81%D0%BA%D0%BE%D0%B3%D0%BE_%D0%B8%D0%BD%D1%8A%D1%8F%D0%B7%D0%B0.jpg), Artemka, CC BY-SA 4.0 (2011-12-24 14:25:01)
- **#75** — [File:Будинок причту Київ Велика Васильківська вул., 75.JPG](https://commons.wikimedia.org/wiki/File:%D0%91%D1%83%D0%B4%D0%B8%D0%BD%D0%BE%D0%BA_%D0%BF%D1%80%D0%B8%D1%87%D1%82%D1%83_%D0%9A%D0%B8%D1%97%D0%B2_%D0%92%D0%B5%D0%BB%D0%B8%D0%BA%D0%B0_%D0%92%D0%B0%D1%81%D0%B8%D0%BB%D1%8C%D0%BA%D1%96%D0%B2%D1%81%D1%8C%D0%BA%D0%B0_%D0%B2%D1%83%D0%BB.,_75.JPG), Prymasal, CC BY-SA 4.0 (2015-06-03 17:01:04)
- **#77** — [File:Kiev-StNicholasRomanCatholicCathedral.jpg](https://commons.wikimedia.org/wiki/File:Kiev-StNicholasRomanCatholicCathedral.jpg), Vincent de Groot - http://www.videgro.net, CC BY-SA 4.0 (2009-11-15)
- **#77_2** — [File:Close up of St. Nicholas Cathedral, Kiev (Kyiv), Ukraine.jpg](https://commons.wikimedia.org/wiki/File:Close_up_of_St._Nicholas_Cathedral,_Kiev_(Kyiv),_Ukraine.jpg), GalaChevaillier, CC BY-SA 4.0 (2017-09-21 13:46:10)
- **#77-a** — [File:Велика Васильківська вул., 77а!.jpg](https://commons.wikimedia.org/wiki/File:%D0%92%D0%B5%D0%BB%D0%B8%D0%BA%D0%B0_%D0%92%D0%B0%D1%81%D0%B8%D0%BB%D1%8C%D0%BA%D1%96%D0%B2%D1%81%D1%8C%D0%BA%D0%B0_%D0%B2%D1%83%D0%BB.,_77%D0%B0!.jpg), AndriiDydiuk, CC BY-SA 4.0 (2016-02-09 11:26:23)
- **#79** — [File:Kyiv, Chervonoarmiyska str. 79.JPG](https://commons.wikimedia.org/wiki/File:Kyiv,_Chervonoarmiyska_str._79.JPG), Xsandriel, CC BY-SA 3.0 (2012-09-01 14:27:51)
- **#81** — [File:Kyiv, Chervonoarmiyska str. 81.JPG](https://commons.wikimedia.org/wiki/File:Kyiv,_Chervonoarmiyska_str._81.JPG), Xsandriel, CC BY-SA 3.0 (2012-09-01 14:27:12)
- **#89** — [File:Kyiv, Chervonoarmiyska str. 89.JPG](https://commons.wikimedia.org/wiki/File:Kyiv,_Chervonoarmiyska_str._89.JPG), Xsandriel, CC BY-SA 3.0 (2012-09-01 14:18:44)
- **#91** — [File:Kyiv, Chervonoarmiyska str. 91.JPG](https://commons.wikimedia.org/wiki/File:Kyiv,_Chervonoarmiyska_str._91.JPG), Xsandriel, CC BY-SA 3.0 (2012-09-01 14:18:17)
- **#95** — [File:Kyiv, Chervonoarmiyska str. 95.JPG](https://commons.wikimedia.org/wiki/File:Kyiv,_Chervonoarmiyska_str._95.JPG), Xsandriel, CC BY-SA 3.0 (2012-09-01 14:17:36)
- **#97** — [File:Kyiv, Chervonoarmiyska str. 97.JPG](https://commons.wikimedia.org/wiki/File:Kyiv,_Chervonoarmiyska_str._97.JPG), Xsandriel, CC BY-SA 3.0 (2012-09-01 14:17:09)
- **#100** — [File:Готель "Holiday Inn Kyiv".jpg](https://commons.wikimedia.org/wiki/File:%D0%93%D0%BE%D1%82%D0%B5%D0%BB%D1%8C_%22Holiday_Inn_Kyiv%22.jpg), Holiday Inn Kyiv, CC BY-SA 4.0 (2021-03-26)
- **#103** — [File:Київ, Велика Васильківська вул. 103, Національний палац «Україна».jpg](https://commons.wikimedia.org/wiki/File:%D0%9A%D0%B8%D1%97%D0%B2,_%D0%92%D0%B5%D0%BB%D0%B8%D0%BA%D0%B0_%D0%92%D0%B0%D1%81%D0%B8%D0%BB%D1%8C%D0%BA%D1%96%D0%B2%D1%81%D1%8C%D0%BA%D0%B0_%D0%B2%D1%83%D0%BB._103,_%D0%9D%D0%B0%D1%86%D1%96%D0%BE%D0%BD%D0%B0%D0%BB%D1%8C%D0%BD%D0%B8%D0%B9_%D0%BF%D0%B0%D0%BB%D0%B0%D1%86_%C2%AB%D0%A3%D0%BA%D1%80%D0%B0%D1%97%D0%BD%D0%B0%C2%BB.jpg), Prymasal, CC BY-SA 4.0 (2015-06-01 19:14:07)
- **#103_2** — [File:1. Національний палац «Україна»; Київ.JPG](https://commons.wikimedia.org/wiki/File:1._%D0%9D%D0%B0%D1%86%D1%96%D0%BE%D0%BD%D0%B0%D0%BB%D1%8C%D0%BD%D0%B8%D0%B9_%D0%BF%D0%B0%D0%BB%D0%B0%D1%86_%C2%AB%D0%A3%D0%BA%D1%80%D0%B0%D1%97%D0%BD%D0%B0%C2%BB;_%D0%9A%D0%B8%D1%97%D0%B2.JPG), Folkerman, CC BY-SA 4.0 (2014-10-14 14:13:13)
