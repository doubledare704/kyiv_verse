"""Shared helpers & photo-derived color palette for the Hrushevskoho -> Sahaidachnoho corridor.

All new palette entries use the `landmark_paint_hp_` prefix so `src/render/materialBinder.ts`
auto-binds and merges them seamlessly.
"""

from __future__ import annotations

import json
from pathlib import Path

from kit import PALETTE, Part, edges, elevation, ground, oriented
from khreshchatyk_kit import BLACK, BROWN, GLASS_PANE, LIT, RED, WHITE
from maidan import GRANITE, METAL, ROOF, STEEL, TILE, slope_roof

PLAN_PATH = Path(__file__).with_name("hrushevskoho_podil_buildings_plan.json")
PLAN = json.loads(PLAN_PATH.read_text(encoding="utf-8")) if PLAN_PATH.exists() else {}

# Exact sRGB colors extracted from the 4 Wikimedia Commons photo reports
PAINT = dict(
    # Segment 1: Upper Hrushevskoho
    mint_sage="9ec2b8",        # #28/2 Arsenalets painted brick
    charcoal_plinth="2e3033",  # #28/2 & CabMin dark rusticated granite plinth
    hotel_concrete="8d9192",   # #26/1 Hotel Kyiv slab concrete
    hotel_podium="a5a7a6",     # #26/1 podium light grey stone
    halperin_teal="549492",    # #22 Halperin Mansion turquoise-teal
    halperin_cream="c9bda6",   # #22 sculpted trim
    zinc_dome="a8b0b5",        # #22 scalloped silver-grey metal roof
    rada_ivory="e2e1dc",       # #5 Verkhovna Rada limestone-stucco
    mariinskyi_aqua="5db3a5",  # Mariinskyi Palace turquoise-aqua
    mariinskyi_cream="d5c18a", # Mariinskyi Palace pilasters & trim
    # Segment 2: Lower Hrushevskoho
    cabmin_white="d9dbde",     # #12/2 Cabinet of Ministers upper stucco
    cabmin_col="b8babd",       # #12/2 engaged colossal rusticated columns
    cabmin_cap="4a3e35",       # #12/2 dark bronze-brown Corinthian capitals
    namu_taupe="524e49",       # #6 NAMU severe grey-taupe granite/concrete
    namu_lion="8f8e88",        # #6 seated pale-grey lions
    hrush4_cream="cfc5b0",     # #4 pale cream/beige tile facade
    hrush4_frieze="7e4e3d",    # #4 terracotta frieze medallions
    dynamo_white="ecece7",     # #3 Dynamo colonnade white Doric columns
    dynamo_blue="16579c",      # #3 Dynamo royal blue entablature frieze
    library_ochre="d5b883",    # #1 Parliamentary Library golden-ochre stucco
    library_cream="e2d7c3",    # #1 cream pilasters & balustraded parapet
    library_roof="4e615c",     # #1 muted green/blue-grey metal hipped roof
    # Segment 3 & 4: Volodymyrskyi Descent, Poshtova Square & Sahaidachnoho #4
    filter_mint="8ebfb4",      # Filter in Palestyna mint-green/aqua stucco
    nativity_gold="e2b435",    # Nativity Church warm yellow-ochre stucco
    nativity_white="ededea",   # Nativity Church white Doric columns
    nativity_shade="b58a2c",   # Nativity Church rustication shadow lines
    nativity_dome="56675f",    # Nativity Church dark grey-green metal domes
    nativity_glass="2f3b42",   # Nativity Church window panes
    nativity_door="43302a",    # Nativity Church dark timber doors
    nativity_bronze="3d352e",  # Nativity Church drainpipes, fence & plaque
    dome_gold="d4ae45",        # Gilded spire & cross
    funicular_cream="d8cebc",  # Funicular lower station arch
    funicular_granite="5a322e",# Funicular dark red-brown granite plinth
    riviera_granite="4c3732",  # Hotel Riviera dark reddish-brown ground arcade
    riviera_peach="d4a47c",    # Hotel Riviera warm peach-apricot stucco
    sahaid_coral="c86455",     # Sahaidachnoho #4 terracotta/coral-red stucco
    sahaid_maroon="4a2c2a",    # Sahaidachnoho #4 dark maroon plinth
    sahaid_cream="e0ce8c",     # Sahaidachnoho #4 cream-yellow window surrounds
    sahaid_roof="6e322f",      # Sahaidachnoho #4 dark red metal hipped roof
    # Podil & corridor neighbors
    ochre_podil="c5a474",
    pink_podil="c28882",
    euam_blue="a8c8d4",        # Volodymyrskyi Descent 4в behind Philharmonic turn-off
    # Philharmonic yard buildings (behind right turn)
    small_hall_blue="8ab8c2",   # Small Hall pale aqua/powder-blue stucco
    small_hall_door="5fa2b3",   # Small Hall turquoise-blue paneled doors
    small_hall_frame="6f2c25",  # Small Hall deep reddish-brown wooden frames
    small_hall_plinth="52565a", # Small Hall rough-hewn dark grey granite plinth
    annex_grey="aeb5bc",        # Connector annex cool light blue-grey stucco
    annex_garage="3f4042",      # Connector annex dark charcoal-grey garage base
    euam_white="ecebe6",        # 4в villa crisp off-white neoclassical walls
    euam_roof="52555a",         # 4в dark grey hipped metal roof
    fence_brown="3b2b24",       # 4в tall dark-brown metal security fence
    grey_stucco="9ea5ab",
    warm_cream="e4e0d6",
    dark_mansard="3a3634",
)
PALETTE.update({f"landmark_paint_hp_{k}": v for k, v in PAINT.items()})
C = {k: f"landmark_paint_hp_{k}" for k in PAINT}
C.update(
    tin=METAL,
    roof=ROOF,
    tile=TILE,
    steel=STEEL,
    granite=GRANITE,
    black=BLACK,
    brown=BROWN,
    red=RED,
    lit=LIT,
    white=WHITE,
    glass_blue="landmark_glass_blue",
    glass_green="landmark_glass_green",
    glass_dark="landmark_glass_dark",
    glass_pane=GLASS_PANE,
)


def ring_of(way) -> list[tuple[float, float]]:
    return oriented([tuple(p) for p in PLAN[str(way)]["ring"]])


def base_level(ring) -> float:
    return min(ground(x, z) for x, z in ring)


def base_y(ring) -> float:
    return base_level(ring) - 1.5


def roofline(way, spec=None) -> float:
    spec = spec or {}
    rec = PLAN[str(way)]
    ring = ring_of(way)
    floors = spec.get("floors") or rec.get("levels") or 4
    h = floors * (spec.get("storey") or 3.35) + spec.get("extra", 0.6)
    return base_level(ring) + h


def box_building(p: Part, ring, top_y: float, wall_mat: str, trim_mat: str, roof_mat: str, plinth_mat: str | None = None, floors: int = 4, gable: bool = False):
    """Simple, steep-slope-safe extruded building volume with plinth, cornice, and window rhythm."""
    from khreshchatyk_south import hull, facade
    from kit import Frame, MASONRY

    y0 = base_y(ring)
    top = top_y
    if p.lod == 2:
        hull(p, ring, top)
        p.face([(x, top, z) for x, z in ring], roof_mat)
        return

    # Extrude solid body
    p.face([(x, top, z) for x, z in ring], roof_mat)
    plinth_h = min(base_level(ring) + 3.6, top - 1.5)
    for a, b in edges(ring):
        f = Frame(a, b, 0)
        n = f.length
        if n < 0.8:
            continue
        p.face([f(0, y0, 0), f(n, y0, 0), f(n, top, 0), f(0, top, 0)], wall_mat, style=MASONRY)
        if plinth_mat:
            p.face([f(0, y0, 0.04), f(n, y0, 0.04), f(n, plinth_h, 0.04), f(0, plinth_h, 0.04)], plinth_mat)
        # Cornice band
        p.box(f, -0.08, n + 0.08, top - 0.35, top + 0.12, -0.08, 0.24, trim_mat, "")
        # Belt course above ground floor
        if top - plinth_h > 3.5:
            p.box(f, -0.04, n + 0.04, plinth_h - 0.12, plinth_h + 0.14, -0.04, 0.14, trim_mat, "")
        # Windows (LOD 0 and LOD 1)
        if n >= 3.2 and top - plinth_h >= 2.8:
            bays = max(1, round(n / 3.4))
            step = n / bays
            fl_count = max(1, min(int(floors) - 1, round((top - plinth_h - 0.6) / 3.2)))
            fh = (top - plinth_h - 0.6) / max(1, fl_count)
            for fl in range(fl_count):
                wy0 = plinth_h + 0.65 + fl * fh
                wy1 = wy0 + min(1.85, fh * 0.62)
                for i in range(bays):
                    u0 = i * step + step * 0.24
                    u1 = (i + 1) * step - step * 0.24
                    p.face([f(u0, wy0, 0.03), f(u1, wy0, 0.03), f(u1, wy1, 0.03), f(u0, wy1, 0.03)], C["glass_dark"])
                    if p.lod == 0:
                        p.box(f, u0 - 0.10, u1 + 0.10, wy0 - 0.12, wy0, 0.0, 0.10, trim_mat, "")
                        p.box(f, u0 - 0.10, u1 + 0.10, wy1, wy1 + 0.10, 0.0, 0.08, trim_mat, "")

    if gable and len(ring) >= 4:
        slope_roof(p, ring, top, 2.2)
