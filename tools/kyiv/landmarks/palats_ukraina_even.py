"""Right (even / west) side of Velyka Vasylkivska, #82 through #120, plus immediate corner/yard neighbors."""

import math

from khreshchatyk_baseina import glazed
from khreshchatyk_kit import BLACK, BROWN, GLASS_PANE, WHITE, pilasters
from khreshchatyk_south import corbels, hood, hull, ledge, pane, quad
from khreshchatyk_vasylkivska import board, gable, portal, storeys
from kit import MASONRY, PALETTE, Frame, cells, dist, edges, ground, offset
from maidan import GRANITE, METAL, ROOF, STEEL, TILE, balcony, slope_roof
from palats_ukraina_kit import (
    C,
    PLAN,
    creeper,
    dress,
    fronts_of,
    lid,
    oriels,
    pavement,
    railed,
    resolve,
    ring_of,
    roofline,
    sides_of,
    stacks,
    strips,
    yard_wall,
    front,
)

# Photo-matched corridor colours (auto-bound by materialBinder.ts via landmark_paint_ prefix).
EVEN_PAINT = dict(
    mint_tenement="90b9a3",
    sage_ornate="8cb393",
    brown_stalin="b5865a",
    cream_gap="d4c39e",
    slab_cream="c8c2ac",
    mansion_ochre="e0be6d",
    toronto_glass="435461",
    toronto_dark="5c5a55",
    poly_cream="c7c0ad",
    mint106="94cab7",
    pink106="cf9e95",
    balc_cream="d6d2c5",
    balc_brown="6e543e",
    fascia_blue="254f94",
    alfa_red="b8322a",
    holiday_green="2d8a4b",
    sage110="9bb59c",
    nadra_green="6a994e",
    nadra_base="5b615d",
    cream108="d8c8ae",
    slab112="d8d3c4",
    mustard112="d69f45",
    royal_blue="2a4fa3",
    aptech_yellow="e2ba3a",
)
PALETTE.update({f"landmark_paint_pu_{k}": v for k, v in EVEN_PAINT.items()})
C.update({k: f"landmark_paint_pu_{k}" for k in EVEN_PAINT})


def _edge_frame(way, idx):
    ring = ring_of(way)
    return Frame(ring[idx], ring[(idx + 1) % len(ring)])


def _front_frame(way, street_substr, min_len=0.0):
    """Find a street-front Frame matching street_substr (falls back to longest front)."""
    hits = [
        Frame(*e)
        for e, s in zip(edges(ring_of(way)), sides_of(way))
        if isinstance(s, str) and street_substr in s and dist(*e) >= min_len
    ]
    if hits:
        return max(hits, key=lambda f: f.length)
    return Frame(*max(fronts_of(way), key=lambda e: dist(*e)))


def _tri_gable(p, f, c, half_w, y0, rise, wall_mat, roof_mat, w=0.0):
    gable(p, f, y0, [(c - half_w, 0.0), (c, rise), (c + half_w, 0.0)], 2.2, wall_mat, roof_mat, w)


def _simple_front_wall(p, f, y0, y1, wall_mat, trim_mat=None):
    """Closed wall quad from y0 to y1 on frame f with optional top cornice."""
    quad(p, f, 0, f.length, y0, y1, wall_mat, style=MASONRY, floors=max(1, round((y1 - y0) / 3.2)))
    if trim_mat is not None:
        ledge(p, f, 0, f.length, y1 - 0.15, 0.35, 0.38, trim_mat)


# ------------------------------------------------------------------ #82, #84/20, #86, #88 (Mint & Sage Tenements)


def _rounded_corner_84(p, frames, o):
    """Rounded corner bay/balcony at Dilova/Velyka Vasylkivska corner of #84/20."""
    if p.lod == 2:
        return
    f = _front_frame(45776489, "Васильківська")
    # South-east corner is at u=0 of the VV front (e1: Dilova corner -> north).
    x, z = f.plan(0.2, 0.2)
    n = 10 if p.lod == 0 else 6
    base = o["base"] + o["low_height"]
    for j in range(o["floors"] - 1):
        y = base + o["pitch"] * j + 0.15
        p.lathe(x, z, [(1.35, y), (1.35, y + 0.22)], n, C["white"])
        p.lathe(x, z, [(1.28, y + 0.22), (1.28, y + 1.08)], n, C["mint_tenement"] if j == 1 else C["black"], False)


def _corner_86_accent(p, frames, o):
    """Ornate chamfered corner pilasters & pediment crest on #86 (Dilova / VV)."""
    if p.lod == 2:
        return
    f = _front_frame(45776510, "Васильківська")
    top = o["eaves"]
    u = f.length - 0.9
    p.box(f, u - 0.9, f.length + 0.2, o["base"] + o["low_height"], top + 1.4, -0.2, 0.35, C["sage_ornate"], "bu", C["white"])
    ledge(p, f, u - 1.1, f.length + 0.35, top + 0.2, 0.45, 0.45, C["white"])
    ledge(p, f, u - 1.0, f.length + 0.25, top + 1.25, 0.3, 0.32, C["white"])


def _stairwell_88(p, frames, o):
    """Tall central stairwell window framed by white pilasters, balustrade & attic crest on #88."""
    f = _front_frame(152183338, "Васильківська")
    c = f.length * 0.45
    y0 = o["base"] + o["low_height"] + 0.1
    y1 = o["eaves"] - 0.5
    if p.lod < 2:
        p.box(f, c - 1.85, c - 1.35, y0, y1 + 0.3, 0, 0.28, C["white"], "bu")
        p.box(f, c + 1.35, c + 1.85, y0, y1 + 0.3, 0, 0.28, C["white"], "bu")
        p.box(f, c - 1.9, c + 1.9, y0 - 0.1, y0 + 0.9, 0, 0.32, C["white"], "bu")
        pane(p, f, c - 1.15, c + 1.15, y0 + 1.0, y1 - 0.2, 0.12)
        if p.lod == 0:
            for k in range(5):
                bx = c - 1.1 + k * 0.55
                p.box(f, bx - 0.1, bx + 0.1, y0 + 0.05, y0 + 0.85, 0.28, 0.38, C["mintwhite"], "bu")
    # Attic block crest crowning the stairwell bay.
    p.box(f, c - 2.3, c + 2.3, o["eaves"], o["eaves"] + 1.6, -0.35, 0.35, C["sage_ornate"], "bu", C["white"])
    ledge(p, f, c - 2.45, c + 2.45, o["eaves"] + 1.45, 0.32, 0.42, C["white"])


# ------------------------------------------------------------------ #90 (Warm Brown Brick Stalinka + Archway Wing)


def _build_90(p):
    """#90: 5F warm brown/taupe brick Stalinka, blue БІБЛІОТЕКА, arched loggias, 4F arched-gateway wing north."""
    way = 152183341
    o = resolve(
        way,
        dict(
            style="stalin",
            floors=5,
            wall="brown_stalin",
            trim="cream_gap",
            low="brown_stalin",
            low_height=4.4,
            pitch=3.45,
            window=(1.45, 1.85, 0.85),
            step=3.8,
            decor="courses corbels",
            cornice=0.75,
            roof="tin",
            rise=1.2,
            ground=["w"],
            signs=[],
        ),
    )
    p.seed = way % 251
    for e, side in zip(edges(ring_of(way)), sides_of(way)):
        if isinstance(side, str):
            front(p, way, e, o, 0, iter(()))
        else:
            yard_wall(p, e, side, o)
    lid(p, way, o)

    f = _front_frame(way, "Васильківська")
    base, top = o["base"], o["eaves"]
    # Ground-floor arched library doorway + blue БІБЛІОТЕКА sign.
    c = f.length * 0.48
    board(p, f, c - 3.6, c + 3.6, base + 3.65, base + 4.45, C["fascia_blue"], "БІБЛІОТЕКА", 0.72, C["white"], 0.25)
    if p.lod < 2:
        # Staggered iron balconies + 1 signature dark-brown glazed balcony on 3F.
        for at_, floors in ((0.24, (3,)), (0.42, (2, 3)), (0.64, (1, 2, 3)), (0.78, (1, 2))):
            for fl in floors:
                balcony(p, f, f.length * at_, 2.4, base + o["low_height"] + o["pitch"] * (fl - 1) + 0.12, BLACK, C["cream_gap"], 0.95)
        glazed(p, f, f.length * 0.42, 2.8, base + o["low_height"] + o["pitch"] * 1 + 0.12, 2.55, C["balc_brown"], BROWN, 1.05)

        # South-corner stacked arched loggias + vertical red НОТАРІУС sign.
        ls = 1.6
        for fl in range(4):
            y = base + o["low_height"] + o["pitch"] * fl
            p.box(f, 0.15, 2.95, y, y + 0.25, 0.0, 0.22, C["cream_gap"], "bu")
            pane(p, f, 0.55, 2.55, y + 0.25, y + o["pitch"] - 0.55, 0.06)
            p.box(f, 0.15, 0.55, y, y + o["pitch"], 0.0, 0.22, C["brown_stalin"], "bu")
            p.box(f, 2.55, 2.95, y, y + o["pitch"], 0.0, 0.22, C["brown_stalin"], "bu")
        board(p, f, -0.35, 0.4, base + 4.8, base + 8.6, C["alfa_red"], "НОТАРІУС", 0.36, C["white"], 0.65)

    # 4F light-beige arched-gateway wing connecting #90 north to #88 (spanning ~7m gap between z=1755.6 and e3 north).
    # Place cleanly flush with #90 north edge (u = f.length - 6.0 .. f.length + 0.2), set slightly back.
    w_start, w_end = f.length - 5.8, f.length + 0.15
    wy_top = base + 4.4 + 3.45 * 3
    p.box(f, w_start, w_end, base + 5.8, wy_top, -3.6, 0.15, C["cream_gap"], "bu", C["cream_gap"])
    p.box(f, w_start, w_start + 1.1, base - 0.5, base + 5.8, -3.6, 0.15, C["cream_gap"], "bu")
    p.box(f, w_end - 1.1, w_end, base - 0.5, base + 5.8, -3.6, 0.15, C["cream_gap"], "bu")
    if p.lod < 2:
        ledge(p, f, w_start - 0.1, w_end + 0.1, wy_top - 0.15, 0.35, 0.35, C["cream_gap"])
        portal(p, f, w_start + 0.9, w_end - 0.9, base + 6.0, 1.9, 3.0, C["cream_gap"], C["white"])
        for u in (w_start + 1.6, w_end - 1.6):
            for fl in (0, 1):
                y = base + 6.8 + fl * 3.3
                pane(p, f, u - 0.7, u + 0.7, y, y + 1.95, 0.18)
        balcony(p, f, (w_start + w_end) / 2, 4.4, base + 6.65, BLACK, C["cream_gap"], 0.75)
        balcony(p, f, (w_start + w_end) / 2, 4.4, base + 9.95, BLACK, C["cream_gap"], 0.75)


# ------------------------------------------------------------------ #94 (16F Cream-Tiled Soviet Slab + Black-Glass Annex)


def _build_94(p):
    """#94: 16F cream-tiled Soviet high-rise slab, full-width horizontal ribbon loggias, dark colonnade, 3F black-glass annex."""
    way = 45776520
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    low_h, pitch, floors = 5.2, 2.9, 16
    top = base + low_h + pitch * (floors - 1)

    f_vv = _front_frame(way, "Васильківська")
    f_if = _front_frame(way, "Івана Федорова")
    f_north = _edge_frame(way, 3)  # north blank gable facing #92

    # Main 16F cream-tiled prism core.
    p.prism(ring, base - 2.0, top, C["slab_cream"], cap=ROOF)
    p.cap(ring, top + 0.15, ROOF)

    # Tall dark ground colonnade along Velyka Vasylkivska.
    p.box(f_vv, 0, f_vv.length, base - 1.0, base + low_h, -0.1, 0.35, C["toronto_dark"], "bu")
    if p.lod < 2:
        n_cols = max(4, round(f_vv.length / 4.2))
        for i in range(n_cols + 1):
            u = 0.6 + (f_vv.length - 1.2) * i / n_cols
            p.box(f_vv, u - 0.32, u + 0.32, base - 0.5, base + low_h, 0.35, 1.35, C["toronto_dark"], "bu")
        for i in range(n_cols):
            u0 = 0.6 + (f_vv.length - 1.2) * i / n_cols + 0.4
            u1 = 0.6 + (f_vv.length - 1.2) * (i + 1) / n_cols - 0.4
            pane(p, f_vv, u0, u1, base + 0.25, base + low_h - 0.5, 0.38)

    # Full-width horizontal ribbon loggias/balconies on the 15 upper floors of VV front.
    for j in range(floors - 1):
        y = base + low_h + j * pitch
        if p.lod == 2:
            if j % 2 == 0:
                p.box(f_vv, 0.4, f_vv.length - 0.4, y, y + 1.15, 0.0, 0.95, C["balc_cream"], "bu")
                quad(p, f_vv, 0.4, f_vv.length - 0.4, y + 1.15, y + pitch, C["glass_dark"], 0.12)
            continue
        p.box(f_vv, 0.35, f_vv.length - 0.35, y, y + 0.24, 0.0, 1.1, C["slab_cream"], "bu")
        band_mat = C["balc_cream"] if j % 3 == 0 else C["ash"] if j % 3 == 1 else C["balc_brown"]
        p.box(f_vv, 0.4, f_vv.length - 0.4, y + 0.24, y + 1.18, 0.88, 1.1, band_mat, "bu")
        pane(p, f_vv, 0.5, f_vv.length - 0.5, y + 1.18, y + pitch - 0.22, 0.85)
        if p.lod == 0:
            for k in range(1, 9):
                u = f_vv.length * k / 9.0
                p.box(f_vv, u - 0.08, u + 0.08, y + 0.24, y + pitch, 0.82, 1.12, C["white"], "bu")

    # Blank cream-tiled north gable with thin vertical stairwell slot window.
    if p.lod < 2:
        c = f_north.length * 0.42
        pane(p, f_north, c - 0.65, c + 0.65, base + low_h + 0.5, top - 1.2, 0.08)
        p.box(f_north, c - 0.85, c - 0.65, base + low_h + 0.5, top - 1.2, 0.0, 0.18, C["ash"], "bu")
        p.box(f_north, c + 0.65, c + 0.85, base + low_h + 0.5, top - 1.2, 0.0, 0.18, C["ash"], "bu")

    # Roof penthouse / lift overrun.
    p.box(f_vv, f_vv.length * 0.3, f_vv.length * 0.7, top, top + 3.2, -10.0, -3.0, C["slab_cream"], "bu", ROOF)

    # 3F black-glass corner annex at Ivan Fedorov St. (e1).
    annex_h = base + 10.6
    p.box(f_if, 0.0, f_if.length + 0.2, base - 1.0, annex_h, 0.0, 5.2, C["black"], "bu", C["toronto_dark"])
    if p.lod < 2:
        g_ann = Frame(f_if.plan(0.0, 5.2), f_if.plan(f_if.length + 0.2, 5.2))
        quad(p, g_ann, 0.2, g_ann.length - 0.2, base + 0.2, annex_h - 0.3, C["glass_dark"], 0.06, style=MASONRY, floors=3)
        ledge(p, g_ann, 0.0, g_ann.length, annex_h - 0.15, 0.3, 0.35, C["toronto_dark"])


# ------------------------------------------------------------------ #96 (2F Ochre Neoclassical Mansion + 6F Rear + Fence)


def _build_96(p):
    """#96: 2F warm ochre-yellow & white neoclassical mansion with pediments, 6F rear wing with arched dormers, brick+iron fence."""
    way = 45765242
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    f_vv = _front_frame(way, "Васильківська")

    # 2F front mansion volume (~9.8m eaves) + 6F rear wing rising behind.
    front_h = base + 9.8
    rear_h = base + 20.4
    p.prism(ring, base - 2.0, front_h, C["mansion_ochre"], cap=METAL)
    # 6F rear wing shifted west inside the lot footprint.
    p.box(f_vv, 2.5, f_vv.length - 2.0, front_h - 0.5, rear_h, -34.0, -14.0, C["mansion_ochre"], "bu", C["white"])
    slope_roof(p, [f_vv.plan(2.5, -14.0), f_vv.plan(f_vv.length - 2.0, -14.0), f_vv.plan(f_vv.length - 2.0, -34.0), f_vv.plan(2.5, -34.0)],
               rear_h + 0.2, 2.8, 2.4, METAL)
    if p.lod < 2:
        for u in (6.0, 12.0, 18.0):
            if u < f_vv.length - 3.5:
                p.box(f_vv, u - 1.2, u + 1.2, rear_h + 0.2, rear_h + 2.2, -16.2, -13.6, C["white"], "bu", METAL)
                pane(p, f_vv, u - 0.7, u + 0.7, rear_h + 0.5, rear_h + 1.85, -13.55)

    # Neoclassical front facade on VV: white pilasters, arched ground windows, triangular pediments.
    ledge(p, f_vv, 0, f_vv.length, base + 4.8, 0.28, 0.3, C["white"])
    ledge(p, f_vv, 0, f_vv.length, front_h - 0.2, 0.45, 0.5, C["white"])
    if p.lod < 2:
        n_bays = max(4, round(f_vv.length / 3.4))
        for i in range(n_bays + 1):
            u = f_vv.length * i / n_bays
            p.box(f_vv, max(0, u - 0.28), min(f_vv.length, u + 0.28), base, front_h, 0.0, 0.22, C["white"], "bu")
        for i in range(n_bays):
            c = f_vv.length * (i + 0.5) / n_bays
            # Arched ground window
            pane(p, f_vv, c - 0.75, c + 0.75, base + 0.9, base + 3.6, 0.06)
            hood(p, f_vv, c - 0.85, c + 0.85, base + 3.55, 0.75, C["white"])
            # Upper window
            pane(p, f_vv, c - 0.75, c + 0.75, base + 5.7, base + 8.3, 0.06)
            hood(p, f_vv, c - 0.85, c + 0.85, base + 8.3, 0.55 if i % 2 == 0 else 0.18, C["white"], flat=(i % 2 != 0))
        # Twin triangular neoclassical pediments crowning the mansion roof.
        for c in (f_vv.length * 0.25, f_vv.length * 0.75):
            _tri_gable(p, f_vv, c, 4.4, front_h + 0.1, 1.9, C["mansion_ochre"], C["white"], 0.35)

    # Yellow-brick & black wrought-iron street fence along VV front.
    if p.lod < 2:
        fz = 2.6
        g_fence = Frame(f_vv.plan(0.0, fz), f_vv.plan(f_vv.length, fz))
        p.box(g_fence, 0, g_fence.length, base - 0.3, base + 0.85, -0.22, 0.22, C["cream_gap"], "bu")
        p.box(g_fence, 0, g_fence.length, base + 0.85, base + 2.05, -0.05, 0.05, C["black"], "bu")
        n_piers = max(3, round(g_fence.length / 4.2))
        for i in range(n_piers + 1):
            u = g_fence.length * i / n_piers
            p.box(g_fence, u - 0.32, u + 0.32, base - 0.3, base + 2.35, -0.32, 0.32, C["cream_gap"], "bu", C["stone"])


# ------------------------------------------------------------------ #98 (13F Butter-Yellow Art Nouveau Podium + Classical Tower)


def _build_98(p):
    """#98: 3F butter-yellow Art Nouveau podium (white reliefs, teal frames, central arched stairwell) + 10F classical-pilastered tower."""
    way = 45765243
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    podium_h = base + 12.8
    tower_h = base + 42.5
    attic_h = base + 48.2

    f_vv = _front_frame(way, "Васильківська")
    f_sh = _front_frame(way, "Бориса Шахліна")

    # 3F full-footprint butter-yellow podium.
    p.prism(ring, base - 2.0, podium_h, C["butter_yellow"], cap=C["teal"])
    # Dark plinth along both street fronts.
    for f in (f_vv, f_sh):
        p.box(f, 0, f.length, base - 1.0, base + 1.05, 0.0, 0.18, C["toronto_dark"], "bu")
        ledge(p, f, 0, f.length, base + 4.2, 0.25, 0.28, C["white"])
        ledge(p, f, 0, f.length, podium_h - 0.25, 0.42, 0.45, C["teal"])

    if p.lod < 2:
        # Podium windows with teal frames + white relief surrounds + iron balconies on VV front.
        for f in (f_vv, f_sh):
            n = max(4, round(f.length / 3.4))
            for i in range(n):
                c = f.length * (i + 0.5) / n
                if f is f_vv and abs(c - f.length * 0.5) < 2.2:
                    continue
                for y0, y1 in ((base + 1.1, base + 3.8), (base + 5.0, base + 7.7), (base + 8.9, base + 11.6)):
                    pane(p, f, c - 0.85, c + 0.85, y0, y1, 0.06, mat=C["teal"])
                    p.box(f, c - 0.95, c + 0.95, y1, y1 + 0.28, 0.0, 0.18, C["white"], "bu")
            for i in (1, n - 2):
                c = f.length * (i + 0.5) / n
                balcony(p, f, c, 2.8, base + 4.95, BLACK, C["white"], 0.85)
                balcony(p, f, c, 2.8, base + 8.85, BLACK, C["white"], 0.85)
        # Tall central arched stairwell window on VV front.
        c = f_vv.length * 0.5
        pane(p, f_vv, c - 1.35, c + 1.35, base + 1.2, podium_h - 1.2, 0.08, mat=C["teal"])
        p.box(f_vv, c - 1.85, c - 1.4, base + 0.8, podium_h + 0.9, 0.0, 0.3, C["white"], "bu")
        p.box(f_vv, c + 1.4, c + 1.85, base + 0.8, podium_h + 0.9, 0.0, 0.3, C["white"], "bu")
        # Ornate north corner crest facing Shakhlina.
        p.box(f_vv, f_vv.length - 3.6, f_vv.length + 0.2, podium_h - 0.3, podium_h + 2.4, -0.3, 0.38, C["butter_yellow"], "bu", C["teal"])
        ledge(p, f_vv, f_vv.length - 3.7, f_vv.length + 0.3, podium_h + 2.2, 0.25, 0.38, C["white"])

    # 10F setback butter-yellow classical-pilastered tower + 2F attic crown.
    t_ring = offset(ring, -2.0)
    p.prism(t_ring, podium_h - 0.5, tower_h, C["butter_yellow"], cap=C["white"])
    p.prism(offset(t_ring, -0.4), tower_h, attic_h, C["butter_yellow"], cap=ROOF)
    if p.lod < 2:
        for e in edges(t_ring)[:2]:
            pass
        # Draw curved/projecting teal glass curtain bays on the two street faces of the tower.
        for f_src in (f_vv, f_sh):
            tf = Frame(f_src.plan(2.0, -2.0), f_src.plan(f_src.length - 2.0, -2.0))
            if tf.length < 8:
                continue
            ledge(p, tf, 0, tf.length, tower_h - 0.35, 0.55, 0.55, C["white"])
            ledge(p, tf, 0, tf.length, attic_h - 0.3, 0.4, 0.42, C["white"])
            n_bays = 3 if tf.length > 20 else 2
            for i in range(n_bays):
                c = tf.length * (i + 0.5) / n_bays
                bw = min(4.2, tf.length / n_bays * 0.58)
                p.box(tf, c - bw / 2, c + bw / 2, podium_h + 0.6, tower_h - 0.8, 0.0, 0.65, C["toronto_glass"], "bu")
                quad(p, tf, c - bw / 2 + 0.1, c + bw / 2 - 0.1, podium_h + 0.8, tower_h - 1.0, C["glass_green"], 0.68, style=MASONRY, floors=9)
                # Flanking classical pilasters
                p.box(tf, c - bw / 2 - 0.75, c - bw / 2, podium_h, attic_h, 0.0, 0.5, C["white"], "bu")
                p.box(tf, c + bw / 2, c + bw / 2 + 0.75, podium_h, attic_h, 0.0, 0.5, C["white"], "bu")
                # Attic paired narrow windows
                pane(p, tf, c - bw * 0.36, c - bw * 0.06, tower_h + 1.1, attic_h - 1.2, 0.08, mat=C["toronto_dark"])
                pane(p, tf, c + bw * 0.06, c + bw * 0.36, tower_h + 1.1, attic_h - 1.2, 0.08, mat=C["toronto_dark"])


# ------------------------------------------------------------------ #100 Holiday Inn Kyiv (20F) & Toronto-Kyiv Complex


def _build_holiday_inn(p):
    """Holiday Inn Kyiv (w223998994): 20F grey-taupe stone & glass hotel tower with green Holiday Inn sign."""
    way = 223998994
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    top = base + 66.0
    p.prism(ring, base - 2.0, top, C["toronto_stone"], cap=ROOF)
    f_sh = _front_frame(way, "Бориса Шахліна")
    f_east = _edge_frame(way, 0)  # east face facing Velyka Vasylkivska / #98 plaza
    if p.lod < 2:
        for f in (f_sh, f_east):
            n_bays = max(3, round(f.length / 4.4))
            for i in range(n_bays):
                u0 = f.length * i / n_bays + 0.45
                u1 = f.length * (i + 1) / n_bays - 0.45
                quad(p, f, u0, u1, base + 12.0, top - 3.5, C["toronto_glass"], 0.08, style=MASONRY, floors=15)
        ledge(p, f_sh, 0, f_sh.length, top - 0.3, 0.45, 0.5, C["toronto_dark"])
        ledge(p, f_east, 0, f_east.length, top - 0.3, 0.45, 0.5, C["toronto_dark"])
    # Stepped mechanical crown & green Holiday Inn logo facing east toward VV.
    p.box(f_sh, f_sh.length * 0.18, f_sh.length * 0.82, top, top + 4.5, -13.0, -3.0, C["toronto_stone"], "bu", ROOF)
    board(p, f_east, f_east.length * 0.12, f_east.length * 0.88, top - 8.2, top - 4.2, C["holiday_green"], "Holiday Inn", 1.15, C["white"], 0.25)


def _toronto_buttress_wing(p, f, base, h):
    """South street wing of Toronto-Kyiv: projecting angled vertical stone buttress fins + dark blue-grey glass + twin Gothic gables."""
    quad(p, f, 0.2, f.length - 0.2, base + 4.8, h - 0.8, C["toronto_glass"], 0.06, style=MASONRY, floors=7)
    n_fins = max(3, round(f.length / 4.2))
    for i in range(n_fins + 1):
        u = f.length * i / n_fins
        p.box(f, max(0, u - 0.45), min(f.length, u + 0.45), base, h + 1.1, 0.0, 1.35, C["toronto_stone"], "bu", C["toronto_dark"])
        if p.lod < 2:
            # Angled Gothic fin chamfer step near the crown.
            p.box(f, max(0, u - 0.32), min(f.length, u + 0.32), h - 4.5, h + 0.5, 0.9, 1.85, C["toronto_stone"], "bu", C["toronto_dark"])
    ledge(p, f, 0, f.length, h - 0.2, 0.45, 0.45, C["toronto_dark"])


def _build_toronto_kyiv(p):
    """#100 Toronto-Kyiv (r2193349): neo-Gothic/postmodern grey-taupe stone complex, twin gables, skybridge, grand plaza stairs."""
    way = 2193349
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    wing_h = base + 30.5
    p.prism(ring, base - 2.0, wing_h, C["toronto_stone"], cap=ROOF)

    # Key edges from surveyed multipolygon:
    f_vv = _edge_frame(way, 9)       # 15.4m VV street front (south wing)
    f_plaza_s = _edge_frame(way, 10) # 41.2m north face of south wing overlooking plaza
    f_plaza_w = _edge_frame(way, 11) # 35.1m back east wall across plaza
    f_ant = _edge_frame(way, 1)      # 39.3m Antonovycha front

    # Red Альфа-Банк ground-floor retail band on VV front.
    board(p, f_vv, 0.6, f_vv.length - 0.6, base + 3.6, base + 4.75, C["alfa_red"], "Альфа-Банк", 0.72, C["white"], 0.35)
    pane(p, f_vv, 0.8, f_vv.length - 0.8, base + 0.2, base + 3.5, 0.12)

    if p.lod < 2:
        _toronto_buttress_wing(p, f_vv, base, wing_h)
        _toronto_buttress_wing(p, f_plaza_s, base, wing_h)
        _toronto_buttress_wing(p, f_ant, base, wing_h)
        # Twin Gothic-inspired pitched gable crowns over the VV south wing.
        for c in (f_vv.length * 0.28, f_vv.length * 0.72):
            _tri_gable(p, f_vv, c, 3.3, wing_h + 0.1, 4.4, C["toronto_stone"], C["toronto_dark"], 0.4)
        # Secondary stepped gable along the plaza flank.
        for c in (f_plaza_s.length * 0.22, f_plaza_s.length * 0.55):
            _tri_gable(p, f_plaza_s, c, 4.2, wing_h + 0.1, 3.6, C["toronto_stone"], C["toronto_dark"], 0.35)

    # Dramatic 4F glazed+stone overhead skybridge spanning across the open plaza (north from e10 toward #98 rear).
    bridge_y0, bridge_y1 = base + 14.5, base + 27.5
    p.box(f_plaza_s, 14.0, 27.5, bridge_y0, bridge_y1, 0.0, 22.0, C["toronto_stone"], "bu", C["toronto_dark"])
    if p.lod < 2:
        g_br = Frame(f_plaza_s.plan(27.5, 0.0), f_plaza_s.plan(27.5, 22.0))
        quad(p, g_br, 1.0, g_br.length - 1.0, bridge_y0 + 1.2, bridge_y1 - 2.0, C["toronto_glass"], 0.08, style=MASONRY, floors=3)
        ledge(p, g_br, 0, g_br.length, bridge_y1 - 0.3, 0.45, 0.45, C["toronto_dark"])

    # Wide grand stone plaza stairs ascending west toward the rear courtyard.
    if p.lod < 2:
        n_steps = 8
        for s in range(n_steps):
            sy = base + (s + 1) * 0.42
            depth = 12.0 - s * 1.15
            p.box(f_plaza_w, 10.0, 22.0, base - 0.2, sy, 0.0, depth, C["stone"], "bu")

    # Fill courtyard hole perimeter rim cleanly so it reads as a finished inner atrium.
    for hole in PLAN[str(way)].get("holes", []):
        if len(hole) > 2:
            p.prism([tuple(q) for q in hole], base - 1.0, base + 1.5, C["stone"], cap=C["toronto_dark"])


# ------------------------------------------------------------------ #102 (9F Dusty-Pink Sawtooth Balcony Slab)


def _build_102(p):
    """#102: 9F dusty-pink/terracotta-peach Soviet slab, 8 repeating sawtooth glazed balcony stacks, retail strip."""
    way = 45765239
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    low_h, pitch, floors = 4.5, 2.95, 9
    top = base + low_h + pitch * (floors - 1)
    p.prism(ring, base - 2.0, top, C["dusty_pink"], cap=ROOF)

    f_vv = _front_frame(way, "Васильківська")
    f_lab = _front_frame(way, "Лабораторна")

    # Ground-floor retail strip along Velyka Vasylkivska.
    shops = [
        (0.02, 0.19, C["white"], "ОДЯГ ДЛЯ ВЕЛИКИХ", C["black"]),
        (0.20, 0.36, C["toronto_dark"], "BQ Concept", C["white"]),
        (0.37, 0.56, C["black"], "adidas", C["white"]),
        (0.57, 0.78, C["balc_brown"], "FightWear", C["white"]),
        (0.79, 0.98, C["white"], "ПОШТА / ТЕЛЕГРАФ", C["fascia_blue"]),
    ]
    for s0, s1, mat, txt, ink in shops:
        board(p, f_vv, f_vv.length * s0, f_vv.length * s1, base + 3.45, base + 4.45, mat, txt, 0.62, ink, 0.25)
        if p.lod < 2:
            pane(p, f_vv, f_vv.length * s0 + 0.5, f_vv.length * s1 - 0.5, base + 0.25, base + 3.35, 0.1)

    # 8 repeating protruding sawtooth/canted glazed balcony columns on upper 8 storeys.
    skins = ("balc_cream", "balc_brown", "white", "ash")
    n_cols = 8
    for i in range(n_cols):
        c = f_vv.length * (i + 0.5) / n_cols
        w = 6.2
        if p.lod == 2:
            p.box(f_vv, c - w / 2, c + w / 2, base + low_h, top - 0.4, 0.0, 1.35, C[skins[i % len(skins)]], "bu")
            continue
        for j in range(floors - 1):
            y = base + low_h + j * pitch + 0.08
            skin = C[skins[(i + j) % len(skins)]]
            glazed(p, f_vv, c, w, y, 2.45, skin, WHITE if (i + j) % 2 == 0 else BROWN, 1.25)
        # Adjacent recessed window column beside each balcony stack.
        if p.lod == 0:
            wu = c + w / 2 + 2.4
            if wu < f_vv.length - 2.0:
                for j in range(floors - 1):
                    y = base + low_h + j * pitch + 0.75
                    pane(p, f_vv, wu - 0.8, wu + 0.8, y, y + 1.5, 0.08)

    ledge(p, f_vv, 0, f_vv.length, top - 0.2, 0.3, 0.35, C["dusty_pink"])
    ledge(p, f_lab, 0, f_lab.length, top - 0.2, 0.3, 0.35, C["dusty_pink"])


# ------------------------------------------------------------------ #104 (5F Cream-Grey Stalinka Polyclinic + 4 Granite Columns)


def _build_104(p):
    """#104: 5F cream-grey ceramic-tiled Stalinka polyclinic, projecting 5-bay north portico with 4 round red-granite columns."""
    way = 45765245
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    top = base + 19.6
    p.prism(ring, base - 2.0, top, C["poly_cream"], cap=ROOF)

    f_vv = _front_frame(way, "Васильківська")
    f_lab = _front_frame(way, "Лабораторна")

    # Red-brown granite plinth along both street faces.
    for f in (f_vv, f_lab):
        p.box(f, 0, f.length, base - 1.0, base + 1.4, 0.0, 0.22, C["red_granite"], "bu")
        ledge(p, f, 0, f.length, top - 0.3, 0.45, 0.5, C["poly_cream"])

    # Projecting 5-bay north portico facing VV (north end: u = f_vv.length - 17.5 .. f_vv.length - 0.5).
    pu0, pu1 = f_vv.length - 17.5, f_vv.length - 0.5
    port_out = 1.45
    p.box(f_vv, pu0, pu1, base + 5.2, top + 0.65, 0.0, port_out, C["poly_cream"], "bu", C["stone"])
    ledge(p, f_vv, pu0 - 0.15, pu1 + 0.15, top + 0.5, 0.42, port_out + 0.35, C["poly_cream"])
    # Upper 4 floors x 5 bays of windows on the projecting portico face itself.
    if p.lod < 2:
        for i in range(5):
            u = pu0 + 0.8 + (pu1 - pu0 - 1.6) * (i + 0.5) / 5.0
            for fl in range(4):
                y = base + 6.1 + fl * 3.2
                pane(p, f_vv, u - 0.8, u + 0.8, y, y + 1.95, port_out + 0.05, mat=C["brown"])
    # 4 heavy round red-brown granite columns standing clearly proud of the wall under the canopy.
    n_seg = 12 if p.lod == 0 else 8 if p.lod == 1 else 6
    col_w = 1.85
    for i in range(4):
        u = pu0 + 2.1 + (pu1 - pu0 - 4.2) * i / 3.0
        cx, cz = f_vv.plan(u, col_w)
        p.lathe(cx, cz, [(0.46, base - 0.3), (0.42, base + 0.6), (0.37, base + 4.75), (0.50, base + 5.05)], n_seg, C["red_granite"])
    p.box(f_vv, pu0 - 0.25, pu1 + 0.25, base + 4.95, base + 5.55, 0.0, 2.45, C["red_granite"], "bu")

    # Blue ПОЛІКЛІНІКА fascia mounted cleanly on the projecting canopy front; АПТЕЧНИЙ ПУНКТ between doors.
    board(p, f_vv, pu0 + 1.4, pu1 - 1.4, base + 4.95, base + 5.65, C["fascia_blue"], "ПОЛІКЛІНІКА", 0.56, C["white"], 2.48)
    board(p, f_vv, pu0 + 0.6, pu0 + 5.6, base + 3.05, base + 3.85, C["fascia_blue"], "АПТЕЧНИЙ ПУНКТ", 0.36, C["white"], 0.14)
    if p.lod < 2:
        for i in range(3):
            u = pu0 + 4.1 + i * 4.4
            pane(p, f_vv, u - 1.25, u + 1.25, base + 0.15, base + 3.85, 0.08, mat=C["brown"])
        # Long 14-bay wing windows south of the portico (ground + 4 upper floors).
        for i in range(14):
            u = 1.6 + (pu0 - 2.2) * (i + 0.5) / 14.0
            pane(p, f_vv, u - 0.85, u + 0.85, base + 1.5, base + 4.1, 0.06, mat=C["brown"])
            for fl in range(4):
                y = base + 5.9 + fl * 3.25
                pane(p, f_vv, u - 0.8, u + 0.8, y, y + 1.95, 0.06, mat=C["brown"])
        # Ground-floor АПТЕКА & ОПТИКА signs.
        board(p, f_vv, 20.0, 26.5, base + 3.6, base + 4.4, C["holiday_green"], "АПТЕКА", 0.55, C["white"], 0.22)
        board(p, f_vv, 6.0, 11.5, base + 3.6, base + 4.4, C["fascia_blue"], "ОПТИКА", 0.52, C["white"], 0.22)

        # Complete Laboratorna St. north facade (72m): 16 bays x 5 floors + subtle pilasters & stringcourse.
        n_lab = 16
        ledge(p, f_lab, 0, f_lab.length, base + 4.85, 0.25, 0.25, C["stone"])
        for i in range(n_lab):
            u = 2.0 + (f_lab.length - 4.0) * (i + 0.5) / n_lab
            pane(p, f_lab, u - 0.85, u + 0.85, base + 1.55, base + 4.05, 0.06, mat=C["brown"])
            for fl in range(4):
                y = base + 5.9 + fl * 3.25
                pane(p, f_lab, u - 0.8, u + 0.8, y, y + 1.95, 0.06, mat=C["brown"])
            if i in (0, 4, 11, 15):
                p.box(f_lab, u - 1.35, u - 1.0, base + 4.9, top - 0.35, 0.0, 0.22, C["stone"], "bu")


# ------------------------------------------------------------------ #106 (Mint/Pink Art Nouveau) & #108 (Cream Historic)


def _ornate_106(p, frames, o):
    """Dusty-pink recessed window panels, arched top pediments, and СТОМАТОЛОГІЯ sign on #106."""
    f = _front_frame(45765236, "Васильківська")
    board(p, f, f.length * 0.58, f.length * 0.94, o["base"] + 3.2, o["base"] + 4.15, C["fascia_blue"], "СТОМАТОЛОГІЯ", 0.52, C["white"], 0.25)
    if p.lod < 2:
        n = max(4, round(f.length / 3.4))
        y_top = o["eaves"] - 3.6
        for i in range(n):
            c = f.length * (i + 0.5) / n
            p.box(f, c - 0.95, c + 0.95, y_top - 0.5, y_top + 0.1, 0.0, 0.16, C["pink106"], "bu")
            hood(p, f, c - 0.9, c + 0.9, o["eaves"] - 0.65, 0.72, C["pink106"])
        # Central attic crest
        p.box(f, f.length * 0.38, f.length * 0.62, o["eaves"], o["eaves"] + 1.5, -0.3, 0.35, C["mint106"], "bu", C["white"])
        ledge(p, f, f.length * 0.36, f.length * 0.64, o["eaves"] + 1.35, 0.3, 0.4, C["white"])


# ------------------------------------------------------------------ #108 (Kurdoner U-Shaped Tenement), #110 (Sage Historic), #112 (Cream & Mustard Slab)


def _build_108(p):
    """#108 (45765246): U-shaped kurdoner 5F warm cream-beige historic tenement.

    Right wing (F2, 11.1m VV): brown-tiled ground floor + green awning, 3 bays, 2F iron / 3F white / 4F dark-wood glazed balconies.
    Recessed court wing (F1, 16.6m VV): ground entrance (ЕКСАР), flanking canted oriel bays.
    Left wing (F0, 14.7m VV): dark charcoal rusticated ground + rectangular driveway passage south, 2F/3F iron / 4F dark-wood glazed balconies.
    """
    way = 45765246
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    low_h, pitch, floors = 4.3, 3.65, 5
    top = base + low_h + pitch * (floors - 1)
    p.prism(ring, base - 2.0, top, C["cream108"], cap=METAL)

    f_left = _edge_frame(way, 4)   # F0: 14.7m VV left (south) wing
    f_mid = _edge_frame(way, 6)    # F1: 16.6m VV recessed center wing
    f_right = _edge_frame(way, 8)  # F2: 11.1m VV right (north) wing

    # Right wing: brown-tiled ground floor + green awning + 3 bays + balconies.
    p.box(f_right, 0, f_right.length, base - 1.0, base + low_h, 0.0, 0.18, C["brown"], "bu")
    p.box(f_right, 0.1, f_right.length - 0.1, base + 3.45, base + 4.1, 0.0, 0.95, C["green"], "bu")
    ledge(p, f_right, 0, f_right.length, top - 0.25, 0.4, 0.45, C["white"])
    if p.lod < 2:
        for i in range(3):
            c = f_right.length * (i + 0.5) / 3.0
            for fl in range(4):
                y = base + low_h + fl * pitch + 0.75
                pane(p, f_right, c - 0.78, c + 0.78, y, y + 2.05, 0.06)
                p.box(f_right, c - 0.92, c + 0.92, y + 2.05, y + 2.3, 0.0, 0.14, C["white"], "bu")
        rc = f_right.length * 0.5
        balcony(p, f_right, rc, 2.8, base + low_h + 0.1, BLACK, C["white"], 0.95)
        glazed(p, f_right, rc, 2.9, base + low_h + pitch + 0.1, 2.55, C["white"], WHITE, 1.0)
        glazed(p, f_right, rc, 2.9, base + low_h + pitch * 2 + 0.1, 2.55, C["balc_brown"], BROWN, 1.0)

    # Recessed central wing: ЕКСАР sign + twin canted oriel bays.
    p.box(f_mid, 0, f_mid.length, base - 1.0, base + low_h, 0.0, 0.16, C["toronto_dark"], "bu")
    board(p, f_mid, f_mid.length * 0.54, f_mid.length * 0.84, base + 3.2, base + 4.05, C["white"], "ЕКСАР", 0.52, C["black"], 0.2)
    ledge(p, f_mid, 0, f_mid.length, top - 0.25, 0.38, 0.42, C["white"])
    if p.lod < 2:
        for at_ in (0.30, 0.70):
            c = f_mid.length * at_
            p.box(f_mid, c - 1.45, c + 1.45, base + low_h + 0.2, top - 0.6, 0.0, 0.95, C["cream108"], "bu", C["white"])
            for fl in range(4):
                y = base + low_h + fl * pitch + 0.8
                pane(p, f_mid, c - 0.85, c + 0.85, y, y + 2.0, 0.98)

    # Left wing: dark charcoal rusticated ground + rectangular courtyard driveway south + 3 bays + balconies.
    p.box(f_left, 0, f_left.length, base - 1.0, base + low_h, 0.0, 0.2, C["toronto_dark"], "bu")
    # Driveway passage opening at south end (near #110, u = f_left.length - 4.2 .. f_left.length - 0.4).
    p.box(f_left, f_left.length - 4.2, f_left.length - 0.4, base + 0.1, base + 3.7, -0.1, 0.24, C["black"], "bu")
    ledge(p, f_left, 0, f_left.length, top - 0.25, 0.4, 0.45, C["white"])
    if p.lod < 2:
        for i in range(2):
            u = 2.6 + i * 3.8
            pane(p, f_left, u - 0.95, u + 0.95, base + 1.1, base + 3.5, 0.24, mat=C["white"])
        for i in range(3):
            c = f_left.length * (i + 0.5) / 3.0
            for fl in range(4):
                y = base + low_h + fl * pitch + 0.75
                pane(p, f_left, c - 0.78, c + 0.78, y, y + 2.05, 0.06)
                p.box(f_left, c - 0.92, c + 0.92, y + 2.05, y + 2.3, 0.0, 0.14, C["white"], "bu")
        lc = f_left.length * 0.5
        balcony(p, f_left, lc, 2.9, base + low_h + 0.1, BLACK, C["white"], 0.95)
        balcony(p, f_left, lc, 2.9, base + low_h + pitch + 0.1, BLACK, C["white"], 0.95)
        glazed(p, f_left, lc, 2.9, base + low_h + pitch * 2 + 0.1, 2.55, C["balc_brown"], BROWN, 1.0)


def _build_110(p):
    """#110 (46529959): 4F pale sage/mint-green ornate historic tenement, white pilasters, dark-wood glazed balconies, Надра Банк."""
    way = 46529959
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    low_h, pitch, floors = 4.4, 3.85, 4
    top = base + low_h + pitch * (floors - 1)
    p.prism(ring, base - 2.0, top, C["sage110"], cap=METAL)

    f = _front_frame(way, "Васильківська")
    p.box(f, 0, f.length, base - 1.0, base + low_h, 0.0, 0.22, C["nadra_base"], "bu")
    board(p, f, f.length * 0.06, f.length * 0.76, base + 3.4, base + 4.3, C["nadra_green"], "Надра Банк", 0.58, C["white"], 0.26)
    ledge(p, f, 0, f.length, top - 0.25, 0.45, 0.5, C["white"])
    ledge(p, f, 0, f.length, base + low_h + 0.05, 0.28, 0.28, C["white"])

    if p.lod < 2:
        n_bays = 5
        for i in range(n_bays + 1):
            u = f.length * i / n_bays
            p.box(f, max(0, u - 0.26), min(f.length, u + 0.26), base + low_h, top, 0.0, 0.2, C["white"], "bu")
        for i in range(n_bays):
            c = f.length * (i + 0.5) / n_bays
            for fl in range(3):
                y = base + low_h + fl * pitch + 0.8
                pane(p, f, c - 0.78, c + 0.78, y, y + 2.15, 0.06)
                if fl == 2:
                    hood(p, f, c - 0.9, c + 0.9, y + 2.1, 0.65, C["white"])
                else:
                    p.box(f, c - 0.9, c + 0.9, y + 2.15, y + 2.38, 0.0, 0.16, C["white"], "bu")
        # 2 floors of dark wooden glazed balconies in center-right bay.
        bc = f.length * 0.36
        glazed(p, f, bc, 3.6, base + low_h + 0.15, 2.7, C["balc_brown"], BROWN, 1.1)
        glazed(p, f, bc, 3.6, base + low_h + pitch + 0.15, 2.7, C["balc_brown"], BROWN, 1.1)
        # Shopfront windows under Надра Банк
        for i in range(3):
            u = f.length * (0.18 + i * 0.22)
            pane(p, f, u - 1.35, u + 1.35, base + 0.25, base + 3.2, 0.26)


def _build_112(p):
    """#112 (45765238): 9F off-white/cream ceramic-tiled Soviet slab, mustard-yellow balcony bands, АПТЕКА & ФІРМОВИЙ МАГАЗИН."""
    way = 45765238
    ring = ring_of(way)
    base = pavement(fronts_of(way))
    low_h, pitch, floors = 4.6, 2.95, 9
    top = base + low_h + pitch * (floors - 1)
    p.prism(ring, base - 2.0, top, C["slab112"], cap=ROOF)

    f_vv = _front_frame(way, "Васильківська")
    f_vl = _front_frame(way, "Володимиро-Либідська")

    # Ground-floor retail strip with round cream columns under the royal-blue sign.
    board(p, f_vv, f_vv.length * 0.02, f_vv.length * 0.44, base + 3.55, base + 4.55, C["royal_blue"], "ФІРМОВИЙ МАГАЗИН", 0.62, C["white"], 1.35)
    board(p, f_vv, f_vv.length * 0.46, f_vv.length * 0.68, base + 3.55, base + 4.45, C["toronto_dark"], "БАНК", 0.52, C["white"], 0.25)
    board(p, f_vv, f_vv.length * 0.70, f_vv.length * 0.96, base + 3.45, base + 4.55, C["aptech_yellow"], "АПТЕКА НИЗЬКИХ ЦІН", 0.52, C["royal_blue"], 0.28)
    n_seg = 10 if p.lod == 0 else 6
    for i in range(4):
        u = f_vv.length * (0.05 + i * 0.12)
        cx, cz = f_vv.plan(u, 1.05)
        p.lathe(cx, cz, [(0.34, base - 0.3), (0.32, base + 3.55)], n_seg, C["slab112"])
    if p.lod < 2:
        pane(p, f_vv, 1.2, f_vv.length - 1.2, base + 0.2, base + 3.4, 0.1)

    # Repeating mustard-yellow balcony parapets & horizontal bands + glazed stacks (white/brown enclosures).
    n_cols = 5
    for i in range(n_cols):
        c = f_vv.length * (i + 0.5) / n_cols
        w = 6.6
        if p.lod == 2:
            p.box(f_vv, c - w / 2, c + w / 2, base + low_h, top - 0.4, 0.0, 1.15, C["mustard112"], "bu")
            continue
        for j in range(floors - 1):
            y = base + low_h + j * pitch + 0.08
            if (i + j) % 3 == 0:
                p.box(f_vv, c - w / 2, c + w / 2, y, y + 1.08, 0.0, 1.1, C["mustard112"], "bu")
            else:
                glazed(p, f_vv, c, w, y, 2.45, C["mustard112"] if j % 2 == 0 else C["balc_brown"], WHITE, 1.12)
        if p.lod == 0:
            wu = c + w / 2 + 2.4
            if wu < f_vv.length - 1.8:
                for j in range(floors - 1):
                    y = base + low_h + j * pitch + 0.72
                    pane(p, f_vv, wu - 0.8, wu + 0.8, y, y + 1.5, 0.08)

    ledge(p, f_vv, 0, f_vv.length, top - 0.2, 0.3, 0.35, C["mustard112"])
    ledge(p, f_vl, 0, f_vl.length, top - 0.2, 0.3, 0.35, C["mustard112"])


# ------------------------------------------------------------------ MODELED Table


MODELED = {
    45776502: dress(
        45776502,
        stacks([(0.18, 3.0, 1, 2), (0.58, 2.8, 0, 1), (0.84, 3.1, 1, 2)], ("balc_brown", "white", "balc_brown"), 1.05),
        style="tenement",
        floors=4,
        wall="mint_tenement",
        trim="white",
        low="black",
        decor="courses pilasters corbels",
        ground=["ssds"],
        signs=["LB DESSOUS", "НОТАРІУС"],
        fascia="black",
        roof="tin",
    ),
    45776489: dress(
        45776489,
        _rounded_corner_84,
        stacks([(0.30, 3.0, 0, 3), (0.50, 3.0, 0, 3), (0.70, 3.0, 0, 3)], ("balc_brown", "white", "ash"), 1.05, k=1),
        railed([(0.14, 2.4, (1, 2)), (0.86, 2.4, (1, 2))], k=1),
        creeper(45776489),
        style="stalin",
        floors=5,
        wall="mint_tenement",
        trim="white",
        low="black",
        decor="courses pilasters corbels",
        per={0: dict(groups=(4, 0, 4, 0, 4)), 1: dict(groups=(3, 0, 5, 0, 3))},
        ground=["sss", "sds"],
        signs=["by VILLA GROSS", "НОТАРІУС"],
        fascia="black",
        roof="tin",
    ),
    45776510: dress(
        45776510,
        _corner_86_accent,
        stacks([(0.32, 2.8, 1, 2)], ("white", "balc_brown"), 0.95),
        railed([(0.66, 2.8, (1, 2))], k=0),
        style="tenement",
        floors=4,
        wall="sage_ornate",
        trim="white",
        low="toronto_dark",
        decor="courses pilasters corbels",
        crests=[(0.5, 2.2, "arc")],
        ground=["sss", "ss"],
        signs=["YAMAHA"],
        fascia="toronto_dark",
        roof="tin",
    ),
    152183338: dress(
        152183338,
        _stairwell_88,
        stacks([(0.66, 2.8, 1, 2)], ("balc_brown",), 0.95),
        railed([(0.14, 2.5, (1, 2))], k=0),
        style="tenement",
        floors=4,
        wall="sage_ornate",
        trim="white",
        low="toronto_dark",
        decor="courses pilasters corbels",
        ground=["sdss"],
        signs=["СУШИ-БАР ЕВРАЗИЯ", "ПАБ ФОРЕСТ"],
        fascia="black",
        roof="tin",
    ),
    152183341: (_build_90, lambda p: hull(p, ring_of(152183341), pavement(fronts_of(152183341)) + 18.8)),
    45776520: (_build_94, lambda p: hull(p, ring_of(45776520), pavement(fronts_of(45776520)) + 49.0)),
    45765242: (_build_96, lambda p: hull(p, ring_of(45765242), pavement(fronts_of(45765242)) + 20.6)),
    45765243: (_build_98, lambda p: hull(p, ring_of(45765243), pavement(fronts_of(45765243)) + 48.2)),
    223998994: (_build_holiday_inn, lambda p: hull(p, ring_of(223998994), pavement(fronts_of(223998994)) + 66.5)),
    2193349: (_build_toronto_kyiv, lambda p: hull(p, ring_of(2193349), pavement(fronts_of(2193349)) + 30.8)),
    45765239: (_build_102, lambda p: hull(p, ring_of(45765239), pavement(fronts_of(45765239)) + 28.5)),
    45765245: (_build_104, lambda p: hull(p, ring_of(45765245), pavement(fronts_of(45765245)) + 19.8)),
    45765236: dress(
        45765236,
        _ornate_106,
        stacks([(0.24, 2.9, 1, 3), (0.76, 2.9, 1, 3)], ("white", "balc_brown"), 1.05),
        style="tenement",
        floors=6,
        wall="mint106",
        trim="white",
        low="ash",
        decor="courses pilasters corbels",
        ground=["sds"],
        signs=["СТОМАТОЛОГІЯ"],
        fascia="ash",
        roof="tin",
    ),
    45765246: (_build_108, lambda p: hull(p, ring_of(45765246), pavement(fronts_of(45765246)) + 19.2)),
    46529959: (_build_110, lambda p: hull(p, ring_of(46529959), pavement(fronts_of(46529959)) + 16.5)),
    45765238: (_build_112, lambda p: hull(p, ring_of(45765238), pavement(fronts_of(45765238)) + 28.6)),
}


# ------------------------------------------------------------------ HOUSES Table (#92, #114–#120, Immediate Corner/Yard Neighbors)

HOUSES = {
    # Velyka Vasylkivska even side (unphotographed / rear / web-researched)
    152183343: dict(style="soviet", floors=8, wall="cream", trim="white", roof="flat"),  # #92 rear cream residential
    31614136: dict(style="stalin", floors=7, wall="slab_cream", trim="white", low="stone", roof="tin"),  # #114 1961 late Stalinka
    702349370: dict(style="shed", floors=1, wall="toronto_dark", trim="white"),  # #114-Б APOLLO
    282885307: dict(style="stalin", floors=7, wall="cream", trim="white", low="stone", roof="tin"),  # #116 1965 late Stalinka
    31614143: dict(style="stalin", floors=7, wall="sand", trim="white", low="stone", roof="tin"),  # #118
    31614145: dict(style="stalin", floors=7, wall="cream", trim="white", low="stone", roof="tin"),  # #120

    # Immediate corner / cross-street / yard neighbors
    45775298: dict(style="tenement", floors=4, wall="cream", trim="white", roof="tin"),  # Antonovycha 59
    45775300: dict(style="yard", floors=3, wall="buffbrick", trim="white"),  # Dilova 22
    45775299: dict(style="soviet", floors=10, wall="panel", trim="white", roof="flat"),  # Dilova 24
    96696889: dict(style="tenement", floors=4, wall="rose", trim="white", roof="tin"),  # Dilova 9-A
    96696877: dict(style="tenement", floors=4, wall="cream", trim="white", roof="tin"),  # Dilova 11
    96696868: dict(style="tenement", floors=4, wall="butter", trim="white", roof="tin"),  # Dilova 13
    114190404: dict(style="office", floors=7, wall="stone", trim="white", roof="flat"),  # Ivan Fedorov 12
    114190357: dict(style="stalin", floors=5, wall="cream", trim="white", roof="tin"),  # Ivan Fedorov 10
    152190241: dict(style="shed", floors=1, wall="buffbrick", trim="white"),  # Ivan Fedorov 10 Кувшин
    45765244: dict(style="office", floors=4, wall="stone", trim="white", roof="flat"),  # Antonovycha 75
    69991949: dict(style="tower", floors=16, wall="sand", trim="white", roof="flat"),  # Antonovycha 91/14
    46043822: dict(style="tower", floors=16, wall="pearl", trim="white", roof="flat"),  # Laboratorna 14
    46041248: dict(style="soviet", floors=10, wall="panel", trim="white", roof="flat"),  # Laboratorna 15
    313943345: dict(style="yard", floors=3, wall="stone", trim="white"),  # #104Б
    46041446: dict(style="yard", floors=2, wall="white", trim="gold_anodized", roof="copper"),  # Church on Laboratorna 15-A
    46043819: dict(style="stalin", floors=6, wall="cream", trim="white", roof="tin"),  # Antonovycha 93
    46043823: dict(style="soviet", floors=9, wall="panel", trim="white", roof="flat"),  # Volodymyro-Lybidska 16
    456214684: dict(style="tower", floors=20, wall="limestone_bright", trim="toronto_dark", roof="flat"),  # Antonovycha 109 ЖК Володимирський
    31614138: dict(style="stalin", floors=7, wall="cream", trim="white", roof="tin"),  # Nimetska 2
    456214685: dict(style="shed", floors=1, wall="brown", trim="white"),  # Nimetska 2 Kilikia
    31614139: dict(style="yard", floors=3, wall="buffbrick", trim="white"),  # Nimetska 3
    495728792: dict(style="soviet", floors=7, wall="panel", trim="white", roof="flat"),  # Nimetska 5
    456214674: dict(style="shed", floors=1, wall="toronto_dark", trim="white"),  # Шоти
    456214675: dict(style="shed", floors=1, wall="butter", trim="white"),  # Бджілка
}
