# Kyiv environment references

Coordinates are WGS84. Heights are metres above the local ground. Game position `(x, z)` is metres east (`x`) and south (`z = -north`) of the map origin using spherical Transverse Mercator (`+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273`).
"Inferred" means derived from photographic proportions, botanical/urban planning profiles, or chosen for shader/procedural generation in the game, not field-measured on site.

---

## 1. Data sources & licensing summary

| Source | Scope in `kyiv_verse` | License / Terms | Notes |
|---|---|---|---|
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | Street networks, transit stops, tram tracks, parks, landuse, plaza paving outlines, metro entrances | **ODbL 1.0** | Snapshot through 2026-12-26; requires attribution |
| [Microsoft Global ML Building Footprints](https://github.com/microsoft/GlobalMLBuildingFootprints) | Supplementary building polygons where OSM coverage is sparse | **CDLA-Permissive-2.0** | ML-derived from satellite imagery |
| [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) (Mapzen/Tilezen) | Bare-earth elevation tiles for Kyiv hills, Dnipro slopes, islands, and Left Bank terraces | Open Data (multi-source USGS 3DEP, SRTM, GMTED2010, ETOPO1) | Requires source attribution |
| [Wikimedia Commons](https://commons.wikimedia.org/) | Visual proportion, façade, paving, transit, and foliage reference photographs | **CC BY / CC BY-SA / CC0 / GFDL / Public Domain** | Viewed for reference only; per-file licenses listed below |
| [Kyiv Open Data Portal](https://data.kyivcity.gov.ua/), [Kyivpastrans](https://kpt.kyiv.ua/), [Kyiv Metro](https://metro.kyiv.ua/) | Public transit routes, rolling stock specs, municipal infrastructure, green-zone registries | Municipal open data (CC BY / public municipal information) | Used for static offline reference tables |
| Ukrainian Road & Construction Standards | **DSTU 4100:2021** (road signs), **DSTU 2587:2021** (road markings), **DBN V.2.3-18:2007** (tram/trolleybus lines) | National technical standards | Official normative specs for signage, striping, and catenary height |

**Project asset guardrails:**
- **No proprietary game assets** are imported or redistributed.
- **No Google Maps photogrammetry, Street View imagery, or proprietary map tiles** are extracted or bundled.
- **No runtime external network dependencies**: all spatial data, palettes, and fleet/foliage profiles are baked into local build assets.

---

## 2. Kyiv areas (18 named districts & landmarks)

Each profile summarizes verified urban/landscape character alongside inferred procedural surface/vegetation targets.

### 1. Хрещатик (Khreshchatyk)
- **Visual character:** Central ceremonial boulevard (1.2 km between European Square and Bessarabska Square), rebuilt after WWII in monumental Stalinist neoclassical style (7–10 storeys, warm ceramic cladding, rusticated ground-floor arcades, symmetrical cornices). Wide multi-lane carriageway flanked by broad pedestrian promenades.
- **Vegetation profile:** Formal linear street avenues dominated by horse chestnut (*Aesculus hippocastanum*)—historically iconic along the median and sidewalks—paired with small-leaved linden (*Tilia cordata*) and Norway maple (*Acer platanoides*).
- **Street infrastructure:** Ornamental twin-arm cast-iron/dark-steel pedestrian & roadway poles, high-density transit stops, underground pedestrian underpasses, trolleybus catenary at intersections.
- **Paving & surfaces:** Multi-lane asphalt carriageway with white DSTU 2587 markings; broad sidewalks paved in grey/rose granite slabs and patterned FEM concrete pavers; granite kerbs.

### 2. Майдан Незалежності (Maidan Nezalezhnosti)
- **Visual character:** Kyiv's civic plaza bisected by Khreshchatyk, framed by the Independence Monument (61 m), Trade Unions Building, Main Post Office, Conservatory, Hotel Ukraine (66 m tower on the hillside terrace), and Globus glazed terrace/domes.
- **Vegetation profile:** Curated ornamental lawns, formal clipped shrubs, chestnut/linden edge plantings along Instytutska slope and Khreshchatyk frontage; open central hardscape.
- **Street infrastructure:** Dense pedestrian lantern clusters (3–5 m warm light), monumental stairs/balustrades, fountains, flags, and underground passage entrances to two metro lines.
- **Paving & surfaces:** Large-format grey and dark granite slabs (verified on plaza terraces), stepped granite retaining walls, asphalt roadway through Khreshchatyk axis.

### 3. Поділ (Podil)
- **Visual character:** Historic "Lower City" on a flat Dnipro floodplain terrace beneath Starokyivska Hill and Andriivskyi Uzviz. Low-to-mid-rise 2–5 storey 19th-century merchant townhouses (pastel plaster, pitched metal roofs), Kontraktova Square, Kyiv-Mohyla Academy, and river port edge at Poshtova Square.
- **Vegetation profile:** Mature courtyard and square canopies (linden, chestnut, maple, black locust on the steep hills bordering Andriivskyi Uzviz and Zamkova Hora), moderate street tree density on narrow blocks.
- **Street infrastructure:** Historic-style pedestrian/street lanterns (4–6 m, warm 3000K LED), ground-level tram tracks on Spaska/Kyrylivska/Vozdvyzhenska approaches, pedestrianized Sahaidachnoho St.
- **Paving & surfaces:** Signature granite cobblestones/setts (Andriivskyi Uzviz, older side streets, tram-track beds), granite-slab plazas at Kontraktova/Poshtova, older worn asphalt on arterial Val streets (Verkhnii/Nyzhnii Val).

### 4. Печерськ (Pechersk, incl. Mariinsky Park)
- **Visual character:** High right-bank plateau and rolling ridges combining government landmarks (Verkhovna Rada, Mariinskyi Palace), historic Kyiv Pechersk Lavra domes, brick pre-revolutionary mansions, Stalinist blocks, and contemporary glass towers (Parus 149.6 m, Gulliver 160.1 m on the lower valley edge).
- **Vegetation profile:** Dense deciduous parkland in Mariinsky Park (8–10 ha English landscape style with mature oak, linden, maple, chestnut, birch) transitioning to shaded boulevard trees along Hrushevskoho and Mazepy streets.
- **Street infrastructure:** Classical dark-green/black park lanterns in Mariinsky Park (3.5–4.5 m, 3000K), 9–12 m arterial street masts along Lesi Ukrainky Blvd and Hrushevskoho, trolleybus catenary.
- **Paving & surfaces:** Granite-curbed asphalt avenues, FEM pavers and red/grey stone walks in Mariinsky Park, stepped retaining walls and observation terraces.

### 5. Оболонь (Obolon, incl. embankment & Natalka Park)
- **Visual character:** 1970s–1980s hydraulic-fill residential massif of geometric "honeycomb" microdistricts (9–16 storey white/grey panel buildings, semicircular towers) paired with newer 2000s–2020s riverside brick/glass towers along Volodymyra Ivasiuka Ave (formerly Heroiv Stalinhrada).
- **Vegetation profile:** Open sandy-meadow riverfront with curated park clusters in **Natalka Park** and Obolon Embankment (willow, birch, maple, linden, ornamental spruce, poplars along bays and lakes), plus mature courtyard trees inside older microdistricts.
- **Street infrastructure:** Modern 4–5 m pedestrian park lamps along Natalka Park & the embankment, 10–12 m avenue masts on Obolonskyi Ave, wide trolleybus/bus corridors, bike lanes.
- **Paving & surfaces:** Multi-tone patterned FEM pavers and promenade concrete along Obolon Embankment and Natalka Park; wide asphalt avenues with central grass/tram or metro medians; concrete/riprap river revetments.

### 6. Позняки (Pozniaky)
- **Visual character:** High-density Left Bank residential district built on hydraulic-filled sandy plains (late 1980s–2020s). Dominated by 16–26+ storey panel and monolithic concrete high-rises in muted beige, white, terracotta, and glass, bisected by the wide 8–10 lane Mykoly Bazhana Ave and Petra Hryhorenka Ave.
- **Vegetation profile:** Relatively sparse, younger urban street canopy compared to Right Bank districts; young maples, lindens, birches, poplars, and locusts along avenues, plus reeds/willows bordering remnant Pozniaky ponds/lakes.
- **Street infrastructure:** Tall 10–12 m neutral-white (4000K) LED avenue masts, multi-level highway interchanges, surface tram tracks along Hryhorenka/Akhmatovoi approaches, large underground metro passes.
- **Paving & surfaces:** Broad asphalt multi-lane avenues, extensive grey concrete FEM sidewalk/plaza tiling around malls and transit hubs, sandy verges on undeveloped lots.

### 7. Осокорки (Osokorky)
- **Visual character:** Southern Left Bank massif splitting sharply between ultra-dense 20–30 storey modern residential towers north of Bazhana/Revutskoho and low-rise cottage/dacha grid streets interspersed with floodplain lakes (Martyshiv, Tiagle, Nebrezh) toward the south ("Ecopark Osokorky" wetlands).
- **Vegetation profile:** Sparse young ornamental plantings in the high-rise zone; dense natural wetland reeds, white willows, black poplars, birches, and scattered Scots pines on sandy southern lake margins.
- **Street infrastructure:** 10–12 m LED avenue poles on major arterials; minimal uncurbed utility poles and overhead wires in the southern dacha grid.
- **Paving & surfaces:** Asphalt + concrete FEM around high-rise complexes; narrow worn asphalt, crushed gravel, and packed sand tracks in the southern cottage/lake sector.

### 8. Троєщина (Troieshchyna / Vyhurivshchyna-Troieshchyna)
- **Visual character:** Kyiv's largest Left Bank sleeping district (1980s–1990s), characterized by vast superblocks of 9–16–22 storey panel housing (including signature pastel/ochre/blue supergraphic end-walls), wide linear avenues (Chervonoi Kalyny / Maiakovskoho, Honore de Balzaca), and a dedicated tram/BRT corridor on the western edge.
- **Vegetation profile:** Moderate mature courtyard groves (poplar, maple, birch, linden, locust) planted in the 1980s–1990s, open grassy windbreaks, and pine/birch edges toward the northern Desenka floodplain.
- **Street infrastructure:** Tall 10–12 m avenue lighting masts, extensive trolleybus overhead lines, segregated fast-tram right-of-way along Balzaca St with footbridges and station shelters.
- **Paving & surfaces:** Wide asphalt boulevards, weathered concrete sidewalk slabs and newer FEM strips, ballasted tram tracks.

### 9. Голосіїв (Holosiiv, incl. Holosiivskyi National Nature Park)
- **Visual character:** Southern Right Bank district blending Stalinist/Soviet mid-rise quarters along Holosiivskyi Ave and VDNH (Expocenter) with Kyiv's largest urban forest—**Holosiivskyi National Nature Park**—featuring deep ravines, cascading ponds (Orikhuvatka), and steep wooded hills.
- **Vegetation profile:** Authentic Forest-Steppe / Polissia transition forest: dominant **hornbeam-oak (*Quercus robur*)** stands (with 300–500-year veteran oaks), Norway maple, linden, birch, Scots pine (*Pinus sylvestris*) in sandy northern/western sectors, and lakeside willows.
- **Street infrastructure:** 9–12 m street masts along Holosiivskyi Ave (trolleybus corridor); minimal low park lamps near main park entrances and unlit forest trails deeper inside.
- **Paving & surfaces:** Asphalt arterial avenue, compacted dirt, leaf-litter, and crushed-gravel trails across Holosiivskyi forest; stone/FEM walks around park ponds and VDNH esplanade.

### 10. Лісовий масив (Lisovyi massif)
- **Visual character:** 1960s–1970s Left Bank microdistrict (5–9–16 storey brick and panel blocks) built directly into and alongside the ancient Dnipro pine terraces (Darnytsia Forestry). Quiet, green interior courtyards bordered by tall forest walls on the north and east.
- **Vegetation profile:** Signature **Scots pine (*Pinus sylvestris*)** groves integrated into courtyards and Park Kyoto, mixed with birch (*Betula pendula*), oak, maple, and black locust on sandy soils.
- **Street infrastructure:** 8–10 m street masts on Lisovyi Ave / Bratyslavska St, 4–5 m courtyard poles, tram line on Bratyslavska/Kurchatova edge, trolleybus loops.
- **Paving & surfaces:** Aged asphalt streets and courtyard drives, concrete curbstone sidewalks with sandy pine-needle verges, compacted forest footpaths.

### 11. Русанівка (Rusanivka)
- **Visual character:** "Kyiv's Venice"—a 1960s planned modernist residential island encircled by the Rusanivskyi Canal and Dnipro Strait, featuring uniform 9–16 storey white-brick/panel slabs set in spacious landscaped lawns with pedestrian bridges and waterfront promenades.
- **Vegetation profile:** Lush mature 60-year-old canopy: **weeping/white willows (*Salix*)** leaning over the canal banks, poplars, lindens, maples, birches, and chestnuts shading internal walkways.
- **Street infrastructure:** Warm pedestrian park lanterns along Rusanivska Embankment and canal paths, low bridges with metal railings, peripheral bus/trolleybus stops along Entuziastiv St.
- **Paving & surfaces:** FEM-paved waterfront promenade and canal-side walkways, concrete embankment walls, quiet two-lane asphalt ring street.

### 12. Дарниця (Darnytsia)
- **Visual character:** Historic Left Bank industrial, rail, and residential hub spanning low-rise pastel post-war **Sotsmisto** blocks (2–5 storeys with courtyard arches), industrial brick yards, major rail/metro interchanges, and dense new 25-storey infill towers near Kharkivske Hwy and Pozniaky border.
- **Vegetation profile:** Mature linden, maple, poplar, and chestnut alleys in Sotsmisto; sparse street trees in rail/industrial zones; pine patches bordering the eastern forest belt.
- **Street infrastructure:** Heavy tram and trolleybus overhead catenary networks (Darnytsia tram depot, Darnytsia Square), multi-lane road signage, steel railway overpasses.
- **Paving & surfaces:** Worn asphalt arterials, grooved tram rails embedded in concrete panels/cobbles at junctions, grey concrete sidewalks, industrial gravel yards.

### 13. Борщагівка (Borshchahivka)
- **Visual character:** 1960s–1980s western Right Bank residential massif of 5–9–16 storey panel and brick housing, anchored by the **Borshchahivka Light Rail (Shvydkisnyi Tramvai)** spine along Lesia Kurbasa / Hnata Yury avenues.
- **Vegetation profile:** Established Soviet courtyard greenery—tall black/pyramidal poplars, maples, lindens, birches, chestnuts, and black locusts along gullies.
- **Street infrastructure:** Segregated fenced light-rail corridor with modern glass/steel transit stations, overhead tram catenary, 10–12 m arterial lighting poles, footbridges.
- **Paving & surfaces:** Asphalt avenues, concrete-slab and FEM pedestrian areas around tram stops, ballasted high-speed tramway bed.

### 14. Солом'янка (Solomianka)
- **Visual character:** Steeply undulating southwestern inner district centered around Kyiv-Pasazhyrskyi railway station, Protasiv Yar ravine, Solomianskyi Landscape Park, aviation/university campuses (KPI/NAU), Stalinist brick blocks, and modern hillside high-rises.
- **Vegetation profile:** Ravine and park woodlands (maple, oak, linden, birch, black locust on steep clay slopes) paired with dense chestnut and linden street alleys.
- **Street infrastructure:** Trolleybus networks climbing steep grades (Povitroflotskyi / Povitrianykh Syl Ave), railway catenary & bridges, 9–10 m street masts.
- **Paving & surfaces:** Asphalt streets on varied grades, concrete retaining walls and stairways on slopes, dirt/gravel park trails in Protasiv Yar and Solomianskyi Park.

### 15. Святошин (Sviatoshyn)
- **Visual character:** Western gateway district mixing early 20th-century wooden/brick dacha remnants, Soviet 5–9 storey housing along Beresteiskyi (Peremohy) Ave, industrial aviation plants (Antonov), and the edge of the vast **Sviatoshyn–Bilychi pine forest**.
- **Vegetation profile:** High conifer share—**Scots pine (*Pinus sylvestris*)** and Norway spruce (*Picea abies*) stands on the western/northern edges, plus oak, birch, chestnut, and maple in residential parks.
- **Street infrastructure:** Major highway lighting (12 m masts) along Beresteiskyi Ave, railway/metro underpasses, trolleybus lines, suburban bus terminals.
- **Paving & surfaces:** Wide highway asphalt, concrete sidewalks, pine-needle sandy forest tracks on the western edge.

### 16. Дніпровські схили (Dnipro slopes)
- **Visual character:** Dramatic 60–90 m steep green escarpment stretching along the Right Bank from Podil (Volodymyrska Hirka) through Khreshchatyi Park, Mariinsky Park, Park Slavy, and Pechersk Lavra to Vydubychi. Crowned by monuments, church domes, and observation decks overlooking the river.
- **Vegetation profile:** Continuous dense deciduous slope woodland—hornbeam, **maple (*Acer platanoides*)**, **linden (*Tilia cordata*)**, **oak (*Quercus robur*)**, **black locust (*Robinia pseudoacacia*)** stabilizing steep loess slopes, and ornamental chestnuts along upper promenades.
- **Street infrastructure:** Winding hillside walkways, pedestrian footbridges (Park Bridge / Klitschko glass-steel bridge), funicular track on Volodymyrska Hirka, low park lanterns (3000K).
- **Paving & surfaces:** Stone/concrete retaining walls and steep staircases, paved promenade paths (FEM / asphalt), natural dirt footpaths on steep wooded gullies.

### 17. Труханів острів (Trukhaniv Island)
- **Visual character:** ~4.5 km² flat, undeveloped green recreational island in the Dnipro opposite Podil, accessed via the Pedestrian Bridge (Pishokhidnyi Mist) and Pivnichnyi Bridge. Features open sandy beaches, rowing canals, sports bases, and quiet woodland.
- **Vegetation profile:** Natural Dnipro floodplain ecosystem—**white willow (*Salix alba*)**, **black poplar (*Populus nigra*)**, **oak (*Quercus robur*)**, **silver birch (*Betula pendula*)**, localized Scots pine plantations on higher sandy dunes, plus open floodplain meadows and riverfront reeds.
- **Street infrastructure:** Minimal low park/bike-path lamps along the main central road (Trukhanivska St) and near the Pedestrian Bridge; unlit dirt trails elsewhere; zero regular car traffic.
- **Paving & surfaces:** Single central asphalt/paved cycle-pedestrian spine, packed sand and sandy-loam forest trails, natural river-sand beaches.

### 18. Гідропарк (Hydropark)
- **Visual character:** ~365 ha recreational park spanning Venetsiiskyi and Dolobetskyi islands between the Right and Left banks, bisected by the Metro Bridge and `Hidropark` open-air metro station. Known for open-air Soviet gym ("Kachalka"), summer beaches, boat piers, and overgrown park alleys.
- **Vegetation profile:** Floodplain riparian groves of **white/weeping willow (*Salix*)**, **black poplar (*Populus nigra*)**, **silver birch (*Betula pendula*)**, **maple**, and **oak**, interspersed with sandy clearings and riverbank reeds.
- **Street infrastructure:** Mid-height Soviet/modern park poles along main paved alleys, metro viaduct overhead, seasonal wooden kiosks and beach changing cabins.
- **Paving & surfaces:** Weathered asphalt and concrete-slab main park paths, extensive sandy beaches and packed-sand footpaths, concrete boat-pier aprons.

---

## 3. Kyiv tree species (10 required profiles)

Mature heights and crown diameters reflect verified botanical ranges adapted for urban/park Kyiv conditions. Seasonal sRGB hex palettes are **inferred** shader/material targets representing spring fresh growth, Kyiv summer canopy, autumn senescence, and winter bare/evergreen state.

| # | Ukrainian / English | Scientific name | Silhouette, bark & crown | Typical Kyiv height (m) | Typical Kyiv crown Ø (m) | District distribution | Spring hex | Summer hex | Autumn hex | Winter hex |
|---|---|---|---|---:|---:|---|---|---|---|---|
| 1 | **Каштан** / Horse chestnut | *Aesculus hippocastanum* | Broad dome-shaped crown, heavy tiered boughs, dark grey-brown fissured/scaly bark, erect white flower panicles in May | 18–26 m (max 30 m) | 12–18 m | Iconic symbol of Kyiv; Khreshchatyk, Pechersk, Podil, Solomianka, older boulevards | `#6B9E48` | `#3E6B2C` | `#B8862D` | `#4E433B` (bare) |
| 2 | **Липа** / Small-leaved linden | *Tilia cordata* | Dense rounded-oval crown, straight dark grey longitudinally grooved trunk, heart-shaped leaves; top Kyiv street tree | 18–26 m (max 30 m) | 10–15 m | Ubiquitous street & park tree citywide (Khreshchatyk, Pechersk, Podil, Rusanivka, courtyards) | `#7AB04F` | `#477634` | `#D4B43B` | `#534B44` (bare) |
| 3 | **Клен** / Norway maple | *Acer platanoides* | Broad symmetrical rounded crown, dark grey-brown finely furrowed bark, palmate 5-lobed leaves; co-dominant urban species | 18–26 m (max 30 m) | 12–18 m | Dominant citywide street/park/slope species (Dnipro slopes, Holosiiv, Borshchahivka, Left Bank yards) | `#7EB343` | `#426E2E` | `#DC7A26` | `#4B453F` (bare) |
| 4 | **Тополя** / Black & Lombardy poplar | *Populus nigra* / *P. nigra* var. *italica* | *P. nigra*: tall irregular spreading crown; *italica*: narrow columnar spire; deeply furrowed grey-black bark | 20–30 m (max 35 m) | 4–6 m (columnar) / 12–18 m (spread) | Floodplains (Trukhaniv, Hydropark, Rusanivka, Osokorky) & Soviet windbreaks (Troieshchyna, Borshchahivka) | `#83B456` | `#4C7A38` | `#D6B846` | `#56504A` (bare) |
| 5 | **Береза** / Silver birch | *Betula pendula* | Graceful open weeping crown, unmistakable chalk-white peeling bark with dark diamond fissures at base | 15–22 m (max 25 m) | 7–11 m | Parks, sandy terraces, islands & residential lawns (Obolon, Lisovyi, Trukhaniv, Troieshchyna, Holosiiv) | `#88BF5A` | `#578742` | `#E3C542` | `#D8D4CC` (white bark) |
| 6 | **Дуб** / Pedunculate oak | *Quercus robur* | Massive gnarled wide-spreading crown, stout horizontal limbs, thick deeply fissured dark grey-brown bark | 22–32 m (max 40 m) | 16–24 m | Native climax forest (Holosiivskyi Park, Dnipro slopes, Mariinsky Park, Trukhaniv Island, Sviatoshyn) | `#7A9F45` | `#395F28` | `#9E6E2B` | `#453B33` (bare/marcescent) |
| 7 | **Сосна** / Scots pine | *Pinus sylvestris* | Tall straight branch-free lower trunk topped by flat/irregular umbrella crown; orange-russet flaky upper bark | 20–30 m (max 35 m) | 6–11 m | Sandy terraces & forest belts (Lisovyi massif, Sviatoshyn, Darnytsia edges, northern Holosiiv, Trukhaniv dunes) | `#3D6B3C` | `#2E5730` | `#2D522E` | `#294A2A` (evergreen) |
| 8 | **Ялина** / Norway spruce | *Picea abies* | Tall narrow pyramidal/conical silhouette down to lower skirt, drooping branchlets, reddish-brown scaly bark | 22–35 m | 6–10 m | Cultivated accents in civic parks & conifer belts (Mariinsky, Maidan/Khreshchatyk edges, Natalka Park, Sviatoshyn) | `#2F5E38` | `#234B2C` | `#22472B` | `#1E4026` (evergreen) |
| 9 | **Верба** / White & weeping willow | *Salix alba* / *S. babylonica* | Sweeping weeping or broad multi-stemmed crown, arching flexible yellow-olive twigs, rough fissured grey-brown trunk | 12–22 m | 10–18 m | Strictly riparian/waterfront (Rusanivka canals, Obolon bays, Trukhaniv Island, Hydropark, Osokorky lakes, Holosiiv ponds) | `#8BC26A` | `#5E8E49` | `#CBB64B` | `#69644B` (yellow twigs) |
| 10 | **Робінія (акація)** / Black locust | *Robinia pseudoacacia* | Airy, open irregular crown, deeply furrowed rope-like dark brown bark, thorny twigs, fragrant white racemes in late May | 14–22 m | 8–14 m | Drought/slope stabilizer & courtyards (Dnipro slopes, Solomianka ravines, Podil hills, Left Bank dry yards) | `#82B55E` | `#4E7D3B` | `#C7B44A` | `#4B4239` (bare) |

### District → Species Weight Matrix (inferred procedural placement weights)

Weights are normalized to sum to **`1.00`** per area so procedural scatterers can sample directly. Shrub/reed notes indicate non-tree understory layers.

| District / Area | Каштан | Липа | Клен | Тополя | Береза | Дуб | Сосна | Ялина | Верба | Робінія | Shrub / Reed / Understory Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Хрещатик** | 0.40 | 0.30 | 0.15 | 0.02 | 0.02 | 0.03 | 0.00 | 0.05 | 0.00 | 0.03 | Clipped boxwood/privet hedges, flowerbeds |
| **Майдан Незалежності** | 0.35 | 0.25 | 0.15 | 0.00 | 0.05 | 0.05 | 0.00 | 0.12 | 0.00 | 0.03 | Ornamental juniper, manicured lawns, spiraea |
| **Поділ** | 0.25 | 0.28 | 0.20 | 0.05 | 0.05 | 0.04 | 0.00 | 0.02 | 0.01 | 0.10 | Slope brush (elder, hawthorn) on Zamkova Hora edge |
| **Печерськ** | 0.22 | 0.26 | 0.22 | 0.03 | 0.06 | 0.10 | 0.01 | 0.06 | 0.00 | 0.04 | Park lilacs, mock-orange, trimmed hedges in Mariinsky |
| **Оболонь** | 0.08 | 0.16 | 0.16 | 0.14 | 0.15 | 0.03 | 0.04 | 0.04 | 0.14 | 0.06 | Coastal sedge/reeds along bays, Natalka ornamental shrubs |
| **Позняки** | 0.08 | 0.18 | 0.22 | 0.14 | 0.14 | 0.02 | 0.03 | 0.03 | 0.06 | 0.10 | Young courtyard dogwood/barberry; lake-edge reeds |
| **Осокорки** | 0.04 | 0.10 | 0.14 | 0.18 | 0.16 | 0.03 | 0.08 | 0.02 | 0.17 | 0.08 | Dense *Phragmites* reedbeds and wet sedge around lakes |
| **Троєщина** | 0.10 | 0.18 | 0.22 | 0.18 | 0.14 | 0.02 | 0.04 | 0.02 | 0.02 | 0.08 | Windbreak thickets, courtyard lilac & viburnum |
| **Голосіїв** | 0.06 | 0.14 | 0.20 | 0.03 | 0.10 | 0.26 | 0.12 | 0.03 | 0.04 | 0.02 | Hornbeam (*Carpinus*) understory, hazel, ferns, pond reeds |
| **Лісовий масив** | 0.05 | 0.10 | 0.12 | 0.05 | 0.16 | 0.08 | 0.36 | 0.04 | 0.00 | 0.04 | Pine-needle duff, dry meadow grass, ornamental sakura (Kyoto Park) |
| **Русанівка** | 0.12 | 0.20 | 0.16 | 0.16 | 0.10 | 0.02 | 0.00 | 0.02 | 0.18 | 0.04 | Canal-bank reeds/iris, manicured lawn strips |
| **Дарниця** | 0.14 | 0.20 | 0.20 | 0.14 | 0.10 | 0.04 | 0.08 | 0.02 | 0.01 | 0.07 | Courtyard lilacs, dry ruderal shrubs near rail yards |
| **Борщагівка** | 0.14 | 0.20 | 0.22 | 0.16 | 0.10 | 0.04 | 0.02 | 0.02 | 0.02 | 0.08 | Courtyards & tramway grass strips, hawthorn |
| **Солом'янка** | 0.18 | 0.22 | 0.22 | 0.06 | 0.08 | 0.09 | 0.01 | 0.03 | 0.01 | 0.10 | Steep ravine brush (elder, wild plum, dogrose) |
| **Святошин** | 0.10 | 0.14 | 0.16 | 0.06 | 0.14 | 0.10 | 0.20 | 0.05 | 0.01 | 0.04 | Forest-edge bramble, hazel, pine needles |
| **Дніпровські схили** | 0.10 | 0.20 | 0.24 | 0.03 | 0.06 | 0.18 | 0.01 | 0.02 | 0.01 | 0.15 | Dense hornbeam/elder/hawthorn slope thicket |
| **Труханів острів** | 0.01 | 0.04 | 0.08 | 0.22 | 0.16 | 0.14 | 0.10 | 0.00 | 0.22 | 0.03 | Floodplain sedge meadows, willow scrub, riverbank reeds |
| **Гідропарк** | 0.02 | 0.06 | 0.10 | 0.22 | 0.14 | 0.10 | 0.06 | 0.00 | 0.26 | 0.04 | Riparian willow scrub, reeds, sandy meadow grass |

---

## 4. Street infrastructure & surface materials

### Street lighting (Kyivmisksvitlo LED modernization)

| Zone / Road class | Pole height | Luminaire & color | Color temperature | Approximate spacing (inferred) |
|---|---|---|---|---|
| **Historic center (Khreshchatyk, Podil, Pechersk core)** | 4–6 m (pedestrian/side streets) or 8–10 m twin-arm ornate poles (Khreshchatyk) | Dark cast-iron / anthracite ornamental lanterns or architectural LED heads | **3000K** (warm white) | 20–28 m |
| **Major avenues & bridges (Bazhana, Beresteiskyi, Obolonskyi)** | 9–12 m galvanized/grey steel tapered masts | Cantilevered high-output road LED heads (single/twin bracket) | **4000K** (neutral white; legacy Na-vapor ~2200K mostly replaced) | 30–40 m |
| **Residential microdistricts & courtyards** | 4–6 m (paths) / 7–9 m (local streets) | Grey steel poles, compact LED cobra/post-top heads | **3000K–4000K** | 25–35 m |
| **Parks & embankments (Mariinsky, Natalka, Rusanivka)** | 3.5–4.5 m pedestrian posts | Classical globe/bell park lanterns (Mariinsky) or sleek modern black bollards/post-tops (Natalka) | **3000K** (warm white) | 18–25 m |

### Ukrainian road signs & markings (DSTU 4100:2021 & DSTU 2587:2021)

Key visual contrasts vs. North American (US MUTCD) standards so Kyiv streets read unmistakably Ukrainian:

| Element | Ukraine (**DSTU 4100:2021 / 2587:2021**, Vienna Convention) | US (MUTCD) contrast |
|---|---|---|
| **Hazard warning signs** | **Upward equilateral triangle**, white background, thick **red border**, black pictogram (yellow background for temporary roadwork) | Yellow diamond with black border |
| **Prohibitory / speed signs** | **White circle with red border** (e.g., `50` urban speed limit); blue circle = mandatory direction | Rectangular white vertical signs |
| **Pedestrian crossing sign** | **Blue square** (`5.38.1` / `5.38.2`) with white triangle and black walking figure (sometimes with fluorescent yellow-green backing frame) | Yellow/fluorescent-green diamond |
| **Directional / street signs** | Blue (intercity/arterial) or white (urban) rectangles; DSTU 4100:2021 mandates **Title Case** Cyrillic text (not ALL CAPS) + updated arrow chevrons | Green highway panels |
| **Opposing-traffic centerlines** | **White** permanent paint/thermoplastic (`1.1` single solid, `1.3` double solid for 4+ lanes, `1.5` dashed) | **Yellow** centerlines |
| **Yellow road markings** | Reserved for **temporary roadwork** (`DSTU 2587:2021`), **transit stops** (`1.17` zigzag/box), **no-stopping curbs** (`1.4`/`1.10`), and **junction grid boxes** (`1.10.3`) | Used on all permanent two-way centerlines |
| **Crosswalks ("Zebra")** | **White** stripes (`1.14.1`, 0.4–0.5 m wide); high-risk crossings (`1.14.2`) use alternating **white + red** stripes | Parallel bars or continental white stripes |

### District paving & surface materials

| Surface material | Primary districts | Visual & shader cues (inferred) |
|---|---|---|
| **Granite cobblestones / setts (*brukivka*)** | Podil (Andriivskyi Uzviz, side streets), Volodymyrskyi Descent, Hrushevskoho slope, tram beds | Dark cool-grey granite blocks (`#5A5E63`–`#72757A`), high micro-specular sheen when damp, uneven joint rhythm |
| **Large granite slabs** | Maidan Nezalezhnosti, Khreshchatyk, Poshtova & Kontraktova plazas, Mariinsky terraces | Large grey/pink-grey dressed stone tiles (`#858380`–`#9B8F8A`) with clean grid seams |
| **Concrete FEM pavers (*Fikurni Elementy Moshchennia*)** | Obolon Embankment / Natalka Park, Rusanivka, Pozniaky, Troieshchyna, modern sidewalks | Small interlocking "Old City" / brick-pattern grey, ochre, and terracotta concrete blocks (`#7D7C78`, `#9A7B64`) |
| **Asphalt avenues & streets** | Citywide carriageways, especially wide multi-lane Left Bank & Obolon avenues | Charcoal-to-weathered-grey tarmac (`#3B3E42`–`#53575C`), bright white DSTU 2587 markings |
| **Compacted dirt, sand & gravel trails** | Holosiivskyi National Park, Trukhaniv Island, Hydropark, Osokorky lake tracks, Dnipro slope paths | Warm sandy beige (`#B9A789`) on islands/Left Bank; dark loamy brown (`#5B4D3E`) under Holosiiv canopy |

### Public transit infrastructure

- **Bus & trolleybus stops:** Modern modular Kyivpastrans shelters feature dark anthracite steel frames, tempered glass windscreens, flat cantilevered roofs, bench, digital/printed timetable boards, and yellow/blue route flags (sign `5.45.1` / `5.46.1`) with yellow `1.17` curb marking and tactile warning tiles on newer platforms.
- **Tram infrastructure:** Broad **1524 mm** gauge (standard across Kyiv); open-ballast wood/concrete sleepers on Light Rail (Borshchahivka, Troieshchyna) and Darnytsia corridors vs. grooved rails embedded in concrete slabs or granite setts in Podil/urban streets. Single overhead contact wire suspended at **5.2–5.8 m** above rail head (`DBN V.2.3-18:2007`).
- **Trolleybus overhead catenary:** Twin-wire DC system (positive + negative parallel wires ~0.5–0.6 m apart) suspended at **~5.8 m** (minimum **5.2 m** under bridges per `DBN V.2.3-18:2007`) via transverse span wires attached to streetlamp masts or building eye-bolts, with visible insulated switches/frogs at junctions.

### 11 priority Kyiv Metro entrances

Game coordinates `(x, z)` are computed directly from the listed WGS84 coordinates using `tmerc R=6378137 lat_0=50.44499969482422 lon_0=30.524999618530273` (`z = -north`).

| Station | Line | Verified WGS84 | Game `(x, z)` | Entrance typology & key exits |
|---|---|---|---|---|
| **Maidan Nezalezhnosti** | M2 (Blue) | `50.45000 N, 30.52444 E` | `(-40, -557)` | **Underground pedestrian passage** (no standalone ground pavilion); integrated into the multi-branch Maidan underpass system & Globus concourse; transfers to Khreshchatyk |
| **Khreshchatyk** | M1 (Red) | `50.44722 N, 30.52278 E` | `(-157, -247)` | **Integrated ground lobbies + underground passages**; main arched lobby embedded in Khreshchatyk St 19-A (coordinates shown), plus remote escalator lobbies on Horodetskoho St & Instytutska St (near `50.4485 N, 30.5233 E`) |
| **Teatralna** | M1 (Red) | `50.44528 N, 30.51806 E` | `(-492, -31)` | **Underground pedestrian passage** at Bohdana Khmelnytskoho & Yevhena Chykalenka (Pushkinska) intersection; underground transfer to Zoloti Vorota |
| **Palats Sportu** | M3 (Green) | `50.43806 N, 30.52083 E` | `(-296, 773)` | **Underground pedestrian passage** emerging onto Sportyvna Square (Gulliver), Esplanadna St, and Rohnidynska St; transfers to Ploshcha Ukrainskykh Heroiv |
| **Ploshcha Ukrainskykh Heroiv** *(fmr. Pl. Lva Tolstoho)* | M2 (Blue) | `50.43944 N, 30.51667 E` | `(-591, 618)` | **Integrated building lobby + underground passage**; exit embedded in the Metro Engineering Building opening onto Velyka Vasylkivska, Chykalenka & Skoropadskoho streets |
| **Arsenalna** | M1 (Red) | `50.44444 N, 30.54556 E` | `(1457, 62)` | **Standalone ground pavilion** (round neoclassical rotunda with glazed portico on Arsenalna Square / Ivana Mazepy St); world's deepest station (~105.5 m) |
| **Kontraktova Ploshcha** | M2 (Blue) | `50.46528 N, 30.51667 E` | `(-590, -2257)` | **Underground pedestrian passages** (two exits: south to Kontraktova Square / Spaska St / Kyiv-Mohyla Academy; north to Verkhnii & Nyzhnii Val) |
| **Poshtova Ploshcha** | M2 (Blue) | `50.45917 N, 30.52500 E` | `(0, -1577)` | **Underground pedestrian passage** beneath Poshtova Square serving River Port, Naberezhne Hwy, Funicular lower station, and Volodymyrskyi Descent |
| **Olimpiiska** | M2 (Blue) | `50.43194 N, 30.51639 E` | `(-611, 1453)` | **Underground pedestrian passage** under Velyka Vasylkivska St serving Troitska Square & NSC Olimpiiskyi |
| **Obolon** | M2 (Blue) | `50.50139 N, 30.49806 E` | `(-1908, -6278)` | **Underground pedestrian passages** beneath Obolonskyi Ave (intersecting Levka Lukianenka / Marshala Malynovskoho St) |
| **Pozniaky** | M3 (Green) | `50.39806 N, 30.63333 E` | `(7687, 5220)` | **Underground pedestrian passages** integrated into the Bazhana Ave & Petra Hryhorenka Ave interchange |

*(Note: Station coordinates come from Wikipedia/OSM station center points; individual staircase portals sit within ~20–90 m along the adjoining intersections.)*

---

## 5. Vehicles & public transport fleet references

### Passenger & commercial categories (Kyiv streets)
- **Passenger cars:** Predominantly European-market C/D-segment hatchbacks, sedans, and compact/mid-size crossovers (~4.2–4.8 m × 1.8 m × 1.45–1.65 m), avoiding US-scale full-size pickup trucks in dense urban traffic. White, silver, black, and dark grey dominate; ride-share/taxi fleets add yellow/white/wrapped liveries.
- **Commercial vans & delivery trucks:** European high-roof vans (Mercedes Sprinter, VW Crafter, Renault Master class: ~5.9–6.9 m × 2.0 m × 2.6 m) and cab-over medium delivery trucks (~6–8 m).

### Municipal & private transit fleet

| Mode | Model | Length (m) | Width (m) | Height (m) | Livery & visual notes |
|---|---|---:|---:|---:|---|
| **City Bus (solo)** | **MAZ-203** (and **Electron A185** / **Bogdan A701** / **MAN Lion's City A21**) | ~12.00 | 2.55 | ~2.92–3.05 | Kyivpastrans standard **saturated yellow** (`#F2B705`, legacy/core) or newer municipal **yellow/white/blue** & factory white (donated MAN A39 double-deckers run in Berlin/Kyiv yellow `#F0C419`) |
| **City Bus (articulated)** | **MAZ-215** (and **MAN A23**) | 18.50 | 2.55 | ~3.15–3.35 | Articulated "accordion" bellows; white or Kyivpastrans yellow base with route LED matrix |
| **Trolleybus (solo)** | **Bogdan T701.10 / T701.17** | 11.96 | 2.55 | ~3.75–3.80 | Twin roof-mounted current-collector poles; white-green early batch or Kyivpastrans **yellow** / white-blue municipal livery |
| **Trolleybus (articulated)** | **Bogdan T901.10 / T901.17** | 18.70 | 2.55 | ~3.60–3.80 | Articulated low-floor body; white with green/blue/yellow Kyivpastrans municipal striping |
| **Tram (high-floor classic)** | **Tatra T3** / **T3UA-3 "Kashtan"** | 14.00 | 2.50 | ~3.06 (body) | Rounded Czech profile with roof pantograph; classic **crimson-red & cream-yellow** (`#B22222` / `#F2DF9F`) or modernized blue-white/cyan Kyivpastrans paint |
| **Tram (low-floor 3-section)** | **Pesa Fokstrot (71-414K)** | 26.26 | 2.50 | ~3.20–3.30 | Sleek angular Polish body (Borshchahivka Light Rail & Left Bank); **dark navy/charcoal & white/yellow** or red/white livery |
| **Tram (low-floor 5-section)** | **Electron T5B64** | 30.20 | 2.50 | 3.20 | Five-section Lviv-built body (Borshchahivka Light Rail); **yellow, dark grey/blue & white** (`#EAB308` / `#2B303A`) |
| **Marshrutka (minibus)** | **Bogdan A092** / **Ataman A092H6** | 7.43 / 8.22 | 2.30–2.39 / 2.32 | 2.74–2.85 / 2.70 | Ubiquitous private route minibuses; iconic **bright marshrutka yellow** (`#E6A817`) or beige/white (Ataman A092H6) with destination cards in the windshield |

*(Hex color values above are inferred sRGB material targets matched to typical fleet photographs.)*

---

## 6. Geographically verified vs. procedurally inferred

| Aspect | Geographically verified (data / standards) | Procedurally inferred (game / shader choices) |
|---|---|---|
| **Street network, plazas & tram lines** | OSM (`ODbL 1.0`) road classes, plaza footprints, tram/metro alignments | Curb heights, crosswalk widths where untagged, driveway breaks |
| **Terrain & Dnipro slopes** | AWS Terrain Tiles elevation, Dnipro island/canal shapes | Micro-berms, stair riser counts on slopes, shoreline sand-to-grass blend |
| **11 Metro station positions** | WGS84 coordinates & entrance typology from Wikipedia/OSM/Kyiv Metro | Exact stair-portal orientations, canopy trim, underground passage interiors |
| **18 District visual profiles** | Historical architecture eras, park boundaries, canal/island layouts | Façade color palettes per era, window grid rhythms, courtyard prop density |
| **10 Tree species biology** | Scientific names, Kyiv presence (Kyivzelenbud/Holosiivskyi Park), mature height/crown ranges | Normalized `District × Species` weight matrix, seasonal sRGB hex palettes, trunk/canopy LODs |
| **Street lighting** | Kyivmisksvitlo LED shift (3000K historic/park vs 4000K arterial; 4–6 m vs 9–12 m poles) | Exact pole spacing (18–40 m), luminaire mesh silhouettes, night emissive intensity |
| **Road signs & markings** | DSTU 4100:2021 (triangle warnings, Title Case Cyrillic, 5.38 crosswalks) & DSTU 2587:2021 (white centerlines 1.1/1.3, yellow temp/1.17/1.10.3) | Sign placement frequency, asphalt wear/roughness variation |
| **Transit fleet & catenary** | Vehicle L × W × H specs (Tatra T3, Pesa 71-414K, Electron T5B64, Bogdan T701/T901/A092, Ataman A092H6, MAZ-203/215), 1524 mm gauge, 5.2–5.8 m wire height (`DBN V.2.3-18:2007`) | Vehicle spawn ratios per district, sRGB livery hexes, simplified roof pantographs/poles |

---

## 7. Sources & Wikimedia Commons references

### Standards, open data & official transit references
- OpenStreetMap copyright & ODbL 1.0: https://www.openstreetmap.org/copyright
- Microsoft Global ML Building Footprints (CDLA-Permissive-2.0): https://github.com/microsoft/GlobalMLBuildingFootprints
- AWS Registry of Open Data — Terrain Tiles (Mapzen/Tilezen): https://registry.opendata.aws/terrain-tiles/
- Kyiv City Open Data Portal: https://data.kyivcity.gov.ua/
- Kyivpastrans municipal operator: https://kpt.kyiv.ua/
- Kyiv Metro municipal operator: https://metro.kyiv.ua/
- Holosiivskyi National Nature Park: https://nppg.gov.ua/
- DSTU 4100:2021 & DSTU 2587:2021 summaries (UkrDorNDI / Road Traffic): https://dorndi.org.ua/
- DBN V.2.3-18:2007 (Tram and trolleybus lines — contact wire clearances): https://e-construction.gov.ua/

### Wikimedia Commons reference files consulted
- [Khreshchatyk.jpg](https://commons.wikimedia.org/wiki/File:Khreshchatyk.jpg), Kyiv City Council, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0)
- [Khreshchatyk street -Хрещатик -Kyiv -Kiev.jpg](https://commons.wikimedia.org/wiki/File:Khreshchatyk_street_-%D0%A5%D1%80%D0%B5%D1%89%D0%B0%D1%82%D0%B8%D0%BA_-Kyiv_-Kiev.jpg), [CC BY 2.0](https://creativecommons.org/licenses/by/2.0)
- [Andriivskyi Descent, Kyiv.jpg](https://commons.wikimedia.org/wiki/File:Andriivskyi_Descent,_Kyiv.jpg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0)
- [Mariinsky Palace, Kyiv, October 2018 01.jpg](https://commons.wikimedia.org/wiki/File:Mariinsky_Palace,_Kyiv,_October_2018_01.jpg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0)
- [Obolon-metro-2008.jpg](https://commons.wikimedia.org/wiki/File:Obolon-metro-2008.jpg), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0)
- [Kyiv Obolon Arena 8.jpg](https://commons.wikimedia.org/wiki/File:Kyiv_Obolon_Arena_8.jpg), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0)
- [Pesa Fokstrot 799 in Kyiv (left).jpg](https://commons.wikimedia.org/wiki/File:Pesa_Fokstrot_799_in_Kyiv_(left).jpg), Kyiv City State Administration, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0)
- [Pesa Fokstrot 798 in Kyiv.jpg](https://commons.wikimedia.org/wiki/File:Pesa_Fokstrot_798_in_Kyiv.jpg), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0)
- [MAZ-203 Peremohy avenue Kyiv 20190702.jpg](https://commons.wikimedia.org/wiki/File:MAZ-203_Peremohy_avenue_Kyiv_20190702.jpg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0)
- [Tatra T3SU in Kiev, Ukraine.jpg](https://commons.wikimedia.org/wiki/File:Tatra_T3SU_in_Kiev,_Ukraine.jpg) (see [Category:Tatra T3](https://commons.wikimedia.org/wiki/Category:Tatra_T3))
- [Tatra T3SUCS Bratyslavska street Kyiv 20190710.jpg](https://commons.wikimedia.org/wiki/File:Tatra_T3SUCS_Bratyslavska_street_Kyiv_20190710.jpg)
- [Tram in Kyiv on Kontraktova Square in 2003.jpg](https://commons.wikimedia.org/wiki/File:Tram_in_Kyiv_on_Kontraktova_Square_in_2003.jpg)
- Category archives consulted for districts & transit: [Category:Khreshchatyk](https://commons.wikimedia.org/wiki/Category:Khreshchatyk), [Category:Podil](https://commons.wikimedia.org/wiki/Category:Podil), [Category:Trukhaniv Island](https://commons.wikimedia.org/wiki/Category:Trukhaniv_Island), [Category:PESA Foxtrot in Kiev](https://commons.wikimedia.org/wiki/Category:PESA_Foxtrot_in_Kiev), [Category:Trolleybuses in Kyiv](https://commons.wikimedia.org/wiki/Category:Trolleybuses_in_Kyiv), [Category:MAZ-203](https://commons.wikimedia.org/wiki/Category:MAZ-203), [Category:Bogdan A092](https://commons.wikimedia.org/wiki/Category:Bogdan_A092)

### Street surface overlay

The additional street meshes use the offline Ukraine OpenStreetMap extract and the current district GLBs. The bake skips ways tagged as bridges, tunnels, indoor, underground or on a nonzero layer. It samples the released road triangles for lane paint and the ground triangles for paving. Lane spacing (3.15 m), sidewalk widths, curb heights and path colors are approximations. Crossing ways reserve gaps for the existing zebra crossing props.

Blue parking signs are inferred along mapped parking polygons with a nearby parked vehicle inside the polygon. Positions are checked against building, road, water and path geometry, mapped trees and entrances, and the project's KPRP and KPRK placements. These signs do not indicate verified parking rules. Tile edges, unmapped paths, procedural tree positions and steep slopes can still cause gaps or overlaps.
