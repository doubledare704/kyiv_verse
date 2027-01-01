"""Landmark sights along Velyka Vasylkivska / Palats Ukraina corridor:
- St. Nicholas Roman Catholic Cathedral (52572573, #77) & Clergy House / Music School #10 (321126390, #75)
- National Palace of Arts 'Ukraina' (30919864, #103)
- Kyiv National Linguistic University (58169220, #73)
- Capital Business Center (99058353, #77-A)
"""

import math

from khreshchatyk_kit import BLACK, pilasters, solid
from khreshchatyk_south import corbels, facade, hull, ledge, pane, quad, words
from khreshchatyk_vasylkivska import gable
from kit import GLASS, MASONRY, PALETTE, Frame, cells, dist, edges, ground, lerp, oriented
from maidan import GRANITE, METAL, ROOF, STEEL, lowest, slope_roof
from palats_ukraina_kit import C, fronts_of, pavement, ring_of

SIGHT_PAINT = dict(
    gothic_roof="3f4649",
    gothic_trim="cfc3ad",
    gothic_glass="2b323d",
    clergy_brick="dcd8cd",
    clergy_red="b24e3f",
    palace_plinth="434042",
    palace_marble="e6e2d8",
    palace_glass="2b4358",
    knlu_spandrel="c8c3b6",
    knlu_accent="3f5773",
    capital_stone="b5ad9c",
    capital_plinth="825b4d",
    capital_trim="c8c2b2",
)
PALETTE.update({f"landmark_paint_pu_{k}": v for k, v in SIGHT_PAINT.items()})
C.update({k: f"landmark_paint_pu_{k}" for k in SIGHT_PAINT})


def glaze(p, f, u0, u1, y0, y1, w, bays, floors, mat=None):
    quad(
        p,
        f,
        u0,
        u1,
        y0,
        y1,
        mat or C["glass_dark"],
        w,
        style=GLASS,
        floors=floors,
        uv=[(0, 0), (bays, 0), (bays, floors), (0, floors)],
    )


def windows(p, f, u0, u1, y0, y1, mat, floors, pitch=3.2, w=0.0):
    n = max(1, round((u1 - u0) / pitch))
    quad(
        p,
        f,
        u0,
        u1,
        y0,
        y1,
        mat,
        w,
        style=MASONRY,
        floors=floors,
        uv=[(0, 0), (n, 0), (n, floors), (0, floors)],
    )


def rect(f, u0, u1, w0, w1):
    return oriented([f.plan(u, w) for u, w in ((u0, w0), (u1, w0), (u1, w1), (u0, w1))])


def pointed_arch_window(p, f, c, half, y0, y_spring, apex, mat_glass, mat_trim, w=0.0):
    """Recessed pointed Gothic lancet window with optional stone frame surround."""
    n = 6 if p.lod == 0 else 3
    left_arc = [(c - half + (half * (i / n)), y_spring + (apex - y_spring) * math.sin(math.pi * 0.5 * i / n)) for i in range(n + 1)]
    right_arc = [(c + half - (half * (i / n)), y_spring + (apex - y_spring) * math.sin(math.pi * 0.5 * i / n)) for i in range(n - 1, -1, -1)]
    arch_pts = left_arc + right_arc
    poly = [(c - half, y0), *arch_pts, (c + half, y0)]
    p.face([f(u, y, w + 0.04) for u, y in poly], mat_glass)
    if p.lod < 2:
        t = 0.24
        for s in (-1, 1):
            a, b = sorted((c + s * half, c + s * (half + t)))
            p.box(f, a, b, y0 - 0.1, y_spring, w, w + 0.22, mat_trim, "bu")
        p.box(f, c - half - t, c + half + t, y0 - 0.24, y0, w, w + 0.24, mat_trim, "b")
        for q, r in zip(arch_pts, arch_pts[1:]):
            p.beam(f(*q, w + 0.16), f(*r, w + 0.16), 0.18, mat_trim, 4 if p.lod == 0 else 3)
        if p.lod == 0 and half > 0.7:
            p.box(f, c - 0.05, c + 0.05, y0, apex - 0.2, w + 0.06, w + 0.14, mat_trim, "btu")


def gothic_portal(p, f, c, half, y0, y_spring, apex, gable_h, wall, trim, glass, w=0.0):
    """Deeply recessed pointed Gothic portal crowned by a steep triangular wimperg gable."""
    if p.lod < 2:
        recess_w = w - 0.35
        for s in (-1, 1):
            a, b = sorted((c + s * (half + 0.45), c + s * (half + 0.85)))
            p.box(f, a, b, y0, y_spring + 0.6, w, w + 0.55, trim, "bu")
        p.box(f, c - half - 0.45, c + half + 0.45, y0, y_spring, w - 0.35, w + 0.1, wall, "")
        gable(
            p,
            f,
            y_spring - 0.2,
            [(c - half - 0.55, y_spring - 0.2), (c, apex + gable_h), (c + half + 0.55, y_spring - 0.2)],
            0.52,
            trim,
            trim,
            w + 0.52,
        )
        pointed_arch_window(p, f, c, half, y0, y_spring, apex, glass, trim, w=recess_w + 0.05)
        if p.lod == 0:
            p.box(f, c - 0.06, c + 0.06, y0, y_spring - 0.4, recess_w, recess_w + 0.14, trim, "b")
            # Pinnacle finials flanking the portal gable
            for s in (-1, 1):
                px, pz = f.plan(c + s * (half + 0.65), w + 0.32)
                p.lathe(px, pz, [(0.26, y_spring + 0.6), (0.2, y_spring + 2.2), (0.0, y_spring + 3.8)], 4, trim)
            fx, fz = f.plan(c, w + 0.32)
            p.lathe(fx, fz, [(0.16, apex + gable_h - 0.1), (0.0, apex + gable_h + 1.4)], 4, trim)
    else:
        pointed_arch_window(p, f, c, half, y0, y_spring, apex, glass, trim, w=w)


def rose_window(p, f, c, y, radius, mat_glass, mat_trim, w=0.0):
    """Large circular Gothic rose window with stone ring and radial tracery."""
    n = 18 if p.lod == 0 else 10 if p.lod == 1 else 8
    ring_pts = [(c + radius * math.cos(2 * math.pi * i / n), y + radius * math.sin(2 * math.pi * i / n)) for i in range(n)]
    p.face([f(u, v, w + 0.06) for u, v in ring_pts], mat_glass)
    if p.lod < 2:
        for i in range(n):
            a, b = ring_pts[i], ring_pts[(i + 1) % n]
            p.beam(f(*a, w + 0.2), f(*b, w + 0.2), 0.28, mat_trim, 4 if p.lod == 0 else 3)
        spokes = 12 if p.lod == 0 else 6
        for i in range(spokes):
            ang = 2 * math.pi * i / spokes
            p.beam(
                f(c, y, w + 0.14),
                f(c + (radius - 0.1) * math.cos(ang), y + (radius - 0.1) * math.sin(ang), w + 0.14),
                0.12,
                mat_trim,
                3,
            )
        inner_r = radius * 0.38
        inner_pts = [(c + inner_r * math.cos(2 * math.pi * i / n), y + inner_r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        for i in range(n):
            p.beam(f(*inner_pts[i], w + 0.16), f(*inner_pts[(i + 1) % n], w + 0.16), 0.12, mat_trim, 3)


def gothic_tower(p, f, c, base, size, stone, trim, weathered, glass, roof_mat):
    """Openwork Neo-Gothic spire tower rising ~58m above the cathedral pavement."""
    half = size / 2
    shaft_top = base + 30.0
    belfry_top = base + 39.0
    spire_top = base + 58.0
    # Lower square shaft set astride the west facade
    p.box(f, c - half, c + half, base - 1.5, shaft_top, -size + 1.0, 1.0, stone, "u", weathered)
    # Corner buttresses on the lower shaft
    if p.lod < 2:
        for su in (-1, 1):
            for sw in (-1, 1):
                bu0, bu1 = sorted((c + su * (half - 0.2), c + su * (half + 0.65)))
                bw0, bw1 = sorted(((-size + 1.0 if sw < 0 else 1.0) - sw * 0.2, (-size + 1.0 if sw < 0 else 1.0) + sw * 0.65))
                p.box(f, bu0, bu1, base - 1.5, shaft_top - 4.0, bw0, bw1, weathered, "u", trim)
                # Corner pinnacle turret at shaft top
                px, pz = f.plan(c + su * half, -size / 2 + 1.0 + sw * half)
                p.lathe(
                    px,
                    pz,
                    [(0.62, shaft_top - 0.2), (0.62, shaft_top + 2.8), (0.5, shaft_top + 3.0), (0.0, shaft_top + 6.4)],
                    6 if p.lod == 0 else 4,
                    trim,
                )
    # Horizontal string courses on the square shaft (not at belfry_top, where the tower is octagonal)
    for yy in (base + 11.0, base + 20.5, shaft_top - 0.4):
        ledge(p, f, c - half - 0.2, c + half + 0.2, yy, 0.45, 0.45, trim)
    # Lancet windows on front shaft
    front_f = Frame(f.plan(c - half, 1.0), f.plan(c + half, 1.0))
    pointed_arch_window(p, front_f, half, 0.72, base + 12.2, base + 17.5, base + 19.2, glass, trim)
    pointed_arch_window(p, front_f, half, 0.85, base + 21.8, base + 26.8, base + 28.6, glass, trim)
    # Octagonal belfry / lantern stage
    tx, tz = f.plan(c, -size / 2 + 1.0)
    n_oct = 8
    r_belfry = half * 0.84
    p.lathe(
        tx,
        tz,
        [(r_belfry, shaft_top), (r_belfry, belfry_top - 0.4), (r_belfry + 0.28, belfry_top), (r_belfry - 0.1, belfry_top + 0.1)],
        n_oct,
        stone,
        False,
    )
    if p.lod < 2:
        for i in range(4 if p.lod == 1 else 8):
            ang = 2 * math.pi * i / (4 if p.lod == 1 else 8)
            qx = tx + (r_belfry + 0.04) * math.cos(ang)
            qz = tz + (r_belfry + 0.04) * math.sin(ang)
            # Tangent frame facing radially outward
            g = Frame((qx - 0.55 * math.sin(ang), qz + 0.55 * math.cos(ang)), (qx + 0.55 * math.sin(ang), qz - 0.55 * math.cos(ang)))
            pointed_arch_window(p, g, 0.55, 0.42, shaft_top + 1.2, belfry_top - 2.6, belfry_top - 1.1, glass, trim)
    # Tall tapering openwork Gothic spire + stone cross finial
    spire_n = 8
    p.lathe(
        tx,
        tz,
        [
            (r_belfry * 0.92, belfry_top),
            (r_belfry * 0.68, belfry_top + 5.5),
            (r_belfry * 0.42, belfry_top + 11.2),
            (r_belfry * 0.18, belfry_top + 16.0),
            (0.0, spire_top),
        ],
        spire_n,
        stone if p.lod == 0 else roof_mat,
    )
    # Metal cross finial at the tip
    p.beam((tx, spire_top - 0.3, tz), (tx, spire_top + 2.4, tz), 0.11, BLACK, 4)
    p.beam((tx - 0.65, spire_top + 1.5, tz), (tx + 0.65, spire_top + 1.5, tz), 0.09, BLACK, 4)


# ---------------------------------------------------- St. Nicholas Roman Catholic Cathedral, V. Vasylkivska 77

CATHEDRAL = 52572573


def cathedral(p):
    """Horodetsky's 1899-1909 Neo-Gothic cathedral with twin ~58m openwork spires."""
    ring = ring_of(CATHEDRAL)
    es = edges(ring)
    west = Frame(*es[0])  # e0 faces Velyka Vasylkivska (25.2m wide)
    base = pavement([es[0]])
    stone = C["gothic_stone"]
    weathered = C["gothic_weathered"]
    trim = C["gothic_trim"]
    glass = C["gothic_glass"]
    roof_mat = C["gothic_roof"]
    eaves = base + 19.0

    # Ceremonial granite entrance steps along the west front
    if p.lod < 2:
        for i in range(4):
            y_lo = lowest(west.plan(0, 1.0 + i * 0.6), west.plan(west.length, 1.0 + i * 0.6))
            p.box(west, 1.0, west.length - 1.0, y_lo, base + 0.05 + (3 - i) * 0.24, 1.0, 1.45 + i * 0.55, GRANITE, "u")

    # Main nave, transepts & apse walls around the full 16-vertex OSM footprint
    for i, (a, b) in enumerate(es):
        f = Frame(a, b)
        L = f.length
        y_lo = lowest(a, b)
        quad(p, f, 0, L, y_lo, base + 2.2, weathered)
        quad(p, f, 0, L, base + 2.2, eaves, stone)
        ledge(p, f, 0, L, base + 2.1, 0.35, 0.28, trim)
        ledge(p, f, 0, L, eaves - 0.35, 0.55, 0.5, trim)
        if i == 0:
            continue
        # Side buttresses & tall pointed lancet windows
        if L >= 6.0:
            n_bays = max(1, round(L / 4.4))
            for j in range(n_bays + 1):
                u = min(max(L * j / n_bays, 0.4), L - 0.4)
                if p.lod < 2:
                    p.box(f, u - 0.45, u + 0.45, y_lo, eaves - 0.6, 0, 1.15, weathered, "bu", trim)
                    if p.lod == 0:
                        px, pz = f.plan(u, 0.6)
                        p.lathe(px, pz, [(0.32, eaves - 0.6), (0.28, eaves + 1.4), (0.0, eaves + 3.2)], 4, trim)
            for j in range(n_bays):
                c = L * (j + 0.5) / n_bays
                pointed_arch_window(p, f, c, min(1.05, L / n_bays * 0.28), base + 4.4, base + 12.6, base + 15.2, glass, trim)
        elif L >= 3.5:
            pointed_arch_window(p, f, L / 2, 0.72, base + 4.6, base + 11.8, base + 14.0, glass, trim)

    # Steep pitched Gothic roof over the full footprint
    slope_roof(p, ring, eaves, 5.2, 8.6, roof_mat, roof_mat)

    # West facade central bay gable, 3 portals, and large rose window
    L = west.length
    mid = L / 2
    front_face = Frame(west.plan(0, 0.35), west.plan(L, 0.35))
    p.box(west, 6.2, L - 6.2, base - 1.0, eaves + 1.2, -0.5, 0.35, stone, "bu", trim)
    # Steep central Gothic gable between twin towers
    gable(
        p,
        front_face,
        eaves + 0.6,
        [(6.2, eaves + 0.6), (mid, eaves + 13.8), (L - 6.2, eaves + 0.6)],
        1.2,
        stone,
        trim,
        0.0,
    )
    gx, gz = front_face.plan(mid, -0.3)
    p.lathe(gx, gz, [(0.28, eaves + 13.5), (0.12, eaves + 15.8), (0.0, eaves + 17.0)], 4, trim)
    p.beam((gx, eaves + 16.5, gz), (gx, eaves + 18.6, gz), 0.1, BLACK, 4)
    p.beam((gx - 0.55, eaves + 17.8, gz), (gx + 0.55, eaves + 17.8, gz), 0.08, BLACK, 4)

    # Large central rose window under the gable
    rose_window(p, front_face, mid, base + 16.8, 3.3, glass, trim, w=0.04)

    # Three recessed pointed-arch portals with steep triangular wimperg gables
    gothic_portal(p, front_face, mid, 2.0, base + 0.9, base + 5.6, base + 8.6, 5.0, stone, trim, glass, w=0.05)
    gothic_portal(p, front_face, 3.6, 1.35, base + 0.9, base + 4.4, base + 6.4, 3.6, stone, trim, glass, w=0.7)
    gothic_portal(p, front_face, L - 3.6, 1.35, base + 0.9, base + 4.4, base + 6.4, 3.6, stone, trim, glass, w=0.7)

    # Twin ~58m openwork Gothic spire towers flanking the west facade
    gothic_tower(p, west, 3.6, base, 6.8, stone, trim, weathered, glass, roof_mat)
    gothic_tower(p, west, L - 3.6, base, 6.8, stone, trim, weathered, glass, roof_mat)

    # Central crossing signaturka spire over the nave-transept intersection
    cx, cz = west.plan(mid, -28.0)
    sig_y = eaves + 7.2
    p.lathe(cx, cz, [(1.65, sig_y - 1.5), (1.65, sig_y + 4.8), (1.85, sig_y + 5.1), (1.3, sig_y + 5.2)], 8, roof_mat, False)
    p.lathe(cx, cz, [(1.35, sig_y + 5.2), (0.65, sig_y + 10.5), (0.0, sig_y + 16.0)], 8, roof_mat)
    p.beam((cx, sig_y + 15.8, cz), (cx, sig_y + 17.8, cz), 0.08, BLACK, 4)


def cathedral_collider(p):
    ring = ring_of(CATHEDRAL)
    es = edges(ring)
    west = Frame(*es[0])
    base = pavement([es[0]])
    solid(p, ring, base + 20.5)
    for c in (3.6, west.length - 3.6):
        solid(p, rect(west, c - 3.4, c + 3.4, -5.8, 1.0), base + 42.0)


# ---------------------------------------------------- Adjacent Clergy House / Music School #10 (#75)

CLERGY_HOUSE = 321126390


def clergy_house(p):
    """3-storey Neo-Gothic brick companion house beside St. Nicholas Cathedral (cream brick, red arch trims, white turrets)."""
    ring = ring_of(CLERGY_HOUSE)
    es = edges(ring)
    base = pavement([es[0]])
    brick = C["clergy_brick"]
    red_trim = C["clergy_red"]
    base_stone = C["gothic_trim"]
    glass = C["gothic_glass"]
    eaves = base + 12.6
    for a, b in es:
        f = Frame(a, b)
        L = f.length
        quad(p, f, 0, L, lowest(a, b), base + 4.0, base_stone)
        quad(p, f, 0, L, base + 4.0, eaves, brick)
        ledge(p, f, 0, L, base + 3.9, 0.35, 0.28, base_stone)
        ledge(p, f, 0, L, eaves - 0.3, 0.45, 0.45, base_stone)
        if L > 6.0:
            n = max(1, round(L / 3.4))
            for i in range(n):
                c = L * (i + 0.5) / n
                pointed_arch_window(p, f, c, 0.65, base + 4.8, base + 7.0, base + 7.8, glass, red_trim)
                pointed_arch_window(p, f, c, 0.65, base + 8.6, base + 10.6, base + 11.4, glass, red_trim)
            if p.lod < 2:
                for u in (0.4, L - 0.4):
                    p.box(f, u - 0.35, u + 0.35, base + 4.0, eaves - 0.2, 0, 0.45, base_stone, "bu", base_stone)
                    tx, tz = f.plan(u, 0.15)
                    p.lathe(tx, tz, [(0.36, eaves - 0.1), (0.36, eaves + 2.3), (0.46, eaves + 2.5), (0.42, eaves + 2.8), (0.0, eaves + 2.8)], 6 if p.lod == 0 else 4, base_stone)
    slope_roof(p, ring, eaves, 3.6, 3.2, C["gothic_roof"], C["gothic_roof"])


# ---------------------------------------------------- National Palace of Arts 'Ukraina', V. Vasylkivska 103

PALATS = 30919864


def palats_ukraina(p):
    """Iconic 1965-1970 Soviet modernist trapezoidal concert hall (~28m tall)."""
    ring = ring_of(PALATS)
    es = edges(ring)
    # Main west/northwest frontage facing Velyka Vasylkivska (edges e2..e9)
    front_edges = es[2:10]
    base = pavement(front_edges)
    plinth = C["palace_plinth"]
    marble = C["palace_marble"]
    limestone = C["limestone_bright"]
    gold = C["gold_anodized"]
    glass = C["palace_glass"]

    plinth_top = base + 1.6
    portico_top = base + 8.6
    box_top = base + 26.8

    # Dark polished granite plinth following the full footprint
    for a, b in es:
        f = Frame(a, b)
        quad(p, f, 0, f.length, lowest(a, b), plinth_top, plinth)

    # Wide ceremonial front granite stairs along the primary west edges facing Velyka Vasylkivska
    for i in (7, 8, 9):
        f = Frame(*es[i])
        if f.length > 10.0 and p.lod < 2:
            for step in range(4):
                out = 1.2 + step * 0.9
                h = plinth_top - step * 0.38
                p.box(f, 0.4, f.length - 0.4, lowest(f.plan(0, out), f.plan(f.length, out)), h, 0.0, out, plinth, "u")

    # Ground-floor recessed glass curtain wall + white-marble colonnade portico
    for i, (a, b) in enumerate(es):
        f = Frame(a, b)
        L = f.length
        is_front = 2 <= i <= 9
        is_side = i in (20, 22, 23, 24)
        is_back = i == 21
        if is_front:
            # Recessed dark/blue glass lobby wall behind white-marble columns
            glaze(p, f, 0, L, plinth_top, portico_top, -2.0, max(1, round(L / 2.2)), 2, glass)
            n_cols = max(1, round(L / 4.2))
            if p.lod < 2:
                for j in range(n_cols + 1):
                    u = min(max(L * j / n_cols, 0.35), L - 0.35)
                    p.box(f, u - 0.36, u + 0.36, plinth_top, portico_top, -0.35, 0.35, marble, "btu")
            # Bright limestone upper auditorium box overhanging the portico
            quad(p, f, 0, L, portico_top, box_top, limestone, 0.4)
            p.box(f, 0, L, portico_top - 0.5, portico_top + 0.3, -2.2, 0.65, limestone, "b")
            # Golden-anodized vertical aluminum fins across the upper facade
            if p.lod < 2 and L >= 4.0:
                fin_step = 1.8 if p.lod == 0 else 3.6
                n_fins = max(1, int(L / fin_step))
                for j in range(n_fins + 1):
                    u = L * j / n_fins
                    p.box(f, u - 0.08, u + 0.08, portico_top + 1.2, box_top - 1.4, 0.4, 0.72, gold, "btu")
            # Crisp upper dark-metal/gold coping
            p.box(f, 0, L, box_top - 0.8, box_top + 0.6, -0.4, 0.75, gold if p.lod == 0 else limestone, "b")
        elif is_side:
            # Expansive side limestone panels with tall vertical glazed slits
            quad(p, f, 0, L, plinth_top, portico_top, marble)
            quad(p, f, 0, L, portico_top, box_top, limestone)
            if L > 20.0:
                glaze(p, f, 2.0, L * 0.45, plinth_top + 0.4, portico_top - 0.4, 0.06, max(2, round(L * 0.2)), 2, glass)
                if p.lod < 2:
                    n_fins = max(2, round(L / 4.2))
                    for j in range(n_fins + 1):
                        u = min(max(L * j / n_fins, 0.3), L - 0.3)
                        p.box(f, u - 0.12, u + 0.12, portico_top + 1.0, box_top - 1.2, 0.0, 0.38, gold, "btu")
            p.box(f, 0, L, box_top - 0.6, box_top + 0.5, -0.4, 0.45, marble, "b")
        elif is_back:
            # Predslavyska rear elevation
            windows(p, f, 0, L, plinth_top, box_top, limestone, 6, pitch=4.0)
            p.box(f, 0, L, box_top - 0.6, box_top + 0.5, -0.4, 0.4, marble, "b")
        else:
            # Rounded southwest corner transition edges (e10..e19) and short north jogs
            glaze(p, f, 0, L, plinth_top, portico_top, -0.6, max(1, round(L / 2.2)), 2, glass)
            quad(p, f, 0, L, portico_top, box_top, limestone, 0.2)
            p.box(f, 0, L, box_top - 0.6, box_top + 0.5, -0.2, 0.45, marble, "b")

    # Flat auditorium roof
    p.cap(ring, box_top + 0.2, ROOF)

    # Raised rear stage fly-tower near Predslavyska
    back_f = Frame(*es[21])
    p.box(back_f, 4.0, back_f.length - 4.0, box_top + 0.1, box_top + 7.2, -26.0, -3.0, limestone, "u", ROOF)
    if p.lod < 2:
        ledge(p, back_f, 3.8, back_f.length - 3.8, box_top + 6.9, 0.5, 0.45, marble)

    # Extruded golden signage over a dark granite/bronze backing strip facing Velyka Vasylkivska
    sign_f = Frame(*es[8])
    c_sign = sign_f.length * 0.5
    p.box(sign_f, c_sign - 8.2, c_sign + 8.2, portico_top + 1.4, portico_top + 4.4, 0.4, 0.85, plinth, "b")
    words(p, "ПАЛАЦ «УКРАЇНА»", sign_f, c_sign, portico_top + 2.2, 1.45, gold, 0.96)


def palats_ukraina_collider(p):
    ring = ring_of(PALATS)
    es = edges(ring)
    base = pavement(es[2:10])
    solid(p, ring, base + 27.2)
    back_f = Frame(*es[21])
    solid(p, rect(back_f, 4.0, back_f.length - 4.0, -26.0, -3.0), base + 34.4)


# ---------------------------------------------------- Kyiv National Linguistic University (#73)

KNLU = 58169220


def knlu(p):
    """10-storey modernist academic slab with horizontal window ribbons & entrance canopy."""
    ring = ring_of(KNLU)
    es = edges(ring)
    base = pavement(fronts_of(KNLU) or es[8:10])
    top = base + 35.0
    spandrel = C["knlu_spandrel"]
    accent = C["knlu_accent"]
    glass = C["glass_blue"]
    floors = 10
    low_h = 4.6
    pitch = (35.0 - low_h) / (floors - 1)

    for i, (a, b) in enumerate(es):
        f = Frame(a, b)
        L = f.length
        quad(p, f, 0, L, lowest(a, b), base + 1.1, GRANITE)
        glaze(p, f, 0, L, base + 1.1, base + low_h, -0.35, max(1, round(L / 2.8)), 1, C["glass_dark"])
        # Alternating light-stone spandrel bands and continuous horizontal glass ribbons
        if p.lod:
            windows(p, f, 0, L, base + low_h, top, spandrel, floors - 1, pitch=3.0)
        else:
            for k in range(floors - 1):
                y0 = base + low_h + k * pitch
                quad(p, f, 0, L, y0, y0 + 1.35, spandrel)
                glaze(p, f, 0, L, y0 + 1.35, y0 + pitch - 0.1, -0.1, max(1, round(L / 2.4)), 1, glass)
                quad(p, f, 0, L, y0 + pitch - 0.1, y0 + pitch, spandrel)
        if p.lod < 2 and L > 12.0:
            n_piers = max(2, round(L / 9.0))
            for j in range(n_piers + 1):
                u = min(max(L * j / n_piers, 0.35), L - 0.35)
                p.box(f, u - 0.32, u + 0.32, base + 1.1, top, 0.0, 0.32, C["pearl"], "btu")
        p.box(f, 0, L, top - 0.5, top + 0.9, -0.4, 0.35, accent, "b")

        # Projecting entrance canopy along the main Velyka Vasylkivska / Ivan Fedorov frontage
        if i == 10 and L > 20.0:
            c = L * 0.5
            p.box(f, c - 6.0, c + 6.0, base + 4.3, base + 4.9, 0.0, 3.6, accent, "b")
            if p.lod < 2:
                for su in (-5.2, 5.2):
                    p.box(f, c + su - 0.25, c + su + 0.25, lowest(f.plan(c + su, 3.2)), base + 4.3, 2.9, 3.4, STEEL, "btu")
            words(p, "КНЛУ", f, c, base + 4.45, 0.72, C["white"], 3.66)

    p.cap(ring, top + 0.2, ROOF)


# ---------------------------------------------------- Capital Business Center (#77-A)

CAPITAL_BC = 99058353


def capital_bc(p):
    """9-storey neoclassical-postmodern office building south of St. Nicholas Cathedral with rounded rotunda crown."""
    ring = ring_of(CAPITAL_BC)
    es = edges(ring)
    base = pavement(fronts_of(CAPITAL_BC) or [es[1]])
    top = base + 30.0
    stone = C["capital_stone"]
    trim = C["capital_trim"]
    plinth = C["capital_plinth"]
    glass = C["glass_blue"]
    floors = 8
    low_h = 6.2

    for i, (a, b) in enumerate(es):
        f = Frame(a, b)
        L = f.length
        quad(p, f, 0, L, lowest(a, b), base + low_h, plinth)
        ledge(p, f, 0, L, base + low_h - 0.1, 0.6, 0.45, trim)
        glaze(p, f, 1.0, L - 1.0, base + 0.4, base + low_h - 1.0, -0.25, max(1, round(L / 3.0)), 1, C["glass_dark"])
        glaze(p, f, 0, L, base + low_h, top - 1.2, -0.15, max(1, round(L / 2.6)), floors - 2, glass)
        if p.lod < 2:
            n_fins = max(2, round(L / 4.2))
            for j in range(n_fins + 1):
                u = min(max(L * j / n_fins, 0.4), L - 0.4)
                p.box(f, u - 0.42, u + 0.42, base + low_h, top, -0.2, 0.42, stone, "btu")
            for k in range(0, floors, 2):
                y = base + low_h + (top - 1.2 - base - low_h) * (k / max(1, floors - 1))
                p.box(f, 0, L, y - 0.18, y + 0.24, -0.2, 0.34, trim, "blr")
        p.box(f, 0, L, top - 1.2, top + 0.8, -0.4, 0.55, trim, "b")
        if i == 1 and p.lod < 2:
            words(p, "КАПІТАЛ", f, L * 0.5, base + low_h - 1.3, 0.85, C["white"], 0.48)

    p.cap(ring, top + 0.3, ROOF)
    # Iconic rounded rotunda drum crown rising over the front corner
    f = Frame(*es[1])
    cx, cz = f.plan(f.length * 0.5, -8.5)
    n_rot = 16 if p.lod == 0 else 10
    p.lathe(cx, cz, [(7.2, top + 0.2), (7.2, top + 6.4), (7.6, top + 6.7), (7.6, top + 7.2), (6.6, top + 7.3), (0.0, top + 7.3)], n_rot, stone)


def capital_bc_collider(p):
    ring = ring_of(CAPITAL_BC)
    base = pavement(fronts_of(CAPITAL_BC) or [edges(ring)[1]])
    solid(p, ring, base + 33.8)


MODELED = {
    CATHEDRAL: (cathedral, cathedral_collider),
    CLERGY_HOUSE: (clergy_house, lambda p: hull(p, ring_of(CLERGY_HOUSE), pavement(edges(ring_of(CLERGY_HOUSE))[:1]) + 15.0)),
    PALATS: (palats_ukraina, palats_ukraina_collider),
    KNLU: (knlu, lambda p: hull(p, ring_of(KNLU), pavement(fronts_of(KNLU) or edges(ring_of(KNLU))[8:10]) + 35.8)),
    CAPITAL_BC: (capital_bc, capital_bc_collider),
}
