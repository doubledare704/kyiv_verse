"""Maidan Nezalezhnosti: hotel, monument, post office, trade unions, conservatory, square."""

import math

from kit import (GLASS, MASONRY, PLAIN, WINDOW, FOOTPRINTS, Frame, Part, body, cells, circle, dentils, dist,
                 drape, edges, elevation, footprint, ground, lerp, offset, oriented, planter, railing, sheet,
                 smooth_line)

LIGHT, WARM, SHADE = "landmark_stone_light", "landmark_stone_warm", "landmark_stone_shade"
PLASTER, CONCRETE, GRANITE = "landmark_plaster", "landmark_concrete", "landmark_granite"
LOGGIA = "landmark_loggia"
GLAZE, DARK, WINDOWS = "landmark_glass_green", "landmark_glass_dark", "landmark_window"
METAL, STEEL, ROOF, TILE = "landmark_metal", "landmark_metal_dark", "landmark_roof", "landmark_roof_tile"
GOLD, BRONZE = "landmark_gold", "landmark_bronze"
YELLOW, BLUE, LAMP = "landmark_signage", "landmark_signage_blue", "landmark_emissive"
PAVING, LAWN, WATER = "landmark_paving", "landmark_lawn", "landmark_water"
SPRUCE = "landmark_spruce"


def lowest(*points):
    return min(ground(*p) for p in points) - 1


def balcony(part, frame, u, width, y, mat=STEEL, slab=CONCRETE, out=0.9):
    """Slab with an iron front, closest detail level only."""
    if part.lod:
        return
    part.box(frame, u - width / 2, u + width / 2, y - 0.16, y, 0, out, slab, "b")
    for h in (0.95, 0.12):
        part.box(frame, u - width / 2, u + width / 2, y + h, y + h + 0.07, out - 0.08, out, mat, "bu")
    for i in range(max(3, round(width / 0.5)) + 1):
        x = u - width / 2 + (width - 0.05) * i / max(3, round(width / 0.5))
        part.box(frame, x, x + 0.05, y, y + 0.98, out - 0.06, out, mat, "btu")
    for x in (u - width / 2, u + width / 2):
        part.box(frame, x - 0.03, x + 0.03, y + 0.4, y + 1.0, 0, out, mat, "bf")


def cornice(part, ring, y, out, height, mat, closed=True):
    """Projecting moulded eaves whose top sits height above y."""
    profile = [(0, 0), (out * 0.45, height * 0.35), (out, height * 0.55), (out, height), (0, height)]
    part.sweep(ring, y, profile if part.lod < 2 else [(0, 0), (out, height * 0.6), (out, height), (0, height)],
               mat, closed)


def parapet(part, ring, y, height, mat, thick=0.4):
    part.prism(ring, y, y + height, mat)
    part.prism(offset(ring, -thick)[::-1], y, y + height, mat)
    for (a, b), (c, d) in zip(edges(ring), edges(offset(ring, -thick))):
        part.face([(a[0], y + height, a[1]), (b[0], y + height, b[1]),
                   (d[0], y + height, d[1]), (c[0], y + height, c[1])], mat)


def slope_roof(part, ring, y, inset, rise, mat, top=None):
    part.sweep(ring, y, [(0, 0), (-inset, rise)], mat)
    part.cap(offset(ring, -inset), y + rise, top or mat)


def square_ring(cx, cz, half, direction):
    """Oriented square with sides parallel to a plan direction."""
    ux, uz = direction
    return oriented([(cx + half * (a * ux - b * uz), cz + half * (a * uz + b * ux))
                     for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def column(part, x, z, y0, y1, r, mat, capital=None, n=10):
    """Classical column with base and flared capital."""
    n = [n, 6, 4][part.lod]
    cap = min(1.2, (y1 - y0) * 0.12)
    if part.lod == 0:
        part.lathe(x, z, [(r * 1.4, y0), (r * 1.4, y0 + 0.25), (r * 1.1, y0 + 0.4), (r, y0 + 0.55),
                          (r * 0.88, y1 - cap)], n, mat)
        part.lathe(x, z, [(r * 0.9, y1 - cap), (r * 1.05, y1 - cap * 0.8), (r * 1.0, y1 - cap * 0.6),
                          (r * 1.55, y1 - 0.05), (r * 1.55, y1)], n, capital or mat)
    else:
        part.lathe(x, z, [(r, y0), (r * 0.9, y1 - cap)], n, mat)
        part.lathe(x, z, [(r * 0.9, y1 - cap), (r * 1.4, y1)], n, capital or mat)


# ------------------------------------------------------------ Hotel Ukraine

HY = 83.7
# Facade coordinates of the front, seen from the monument: u right, w towards it.
HOTEL = Frame((164.4, -434.3), (123.3, -384.8))


def hotel_ring(u0, u1, w0, w1):
    return oriented([HOTEL.plan(u0, w0), HOTEL.plan(u1, w0), HOTEL.plan(u1, w1), HOTEL.plan(u0, w1)])


HOTEL_WINGS = ((0, 11.8), (52.5, 64.3))


def hotel_ukraine(lod):
    p = Part(f"hotel_ukraine_lod{lod}", lod, 11)
    fine = lod == 0
    f = HOTEL
    wing_top, tower_top = HY + 51, HY + 58.5
    pitch = 3.18
    first = HY + 4.0
    tower = hotel_ring(14.3, 50.1, -31.7, -10.8)
    for a, b in edges(tower):
        elevation(p, a, b, lowest(a, b), tower_top, WARM, 3.25, 1.45, first, pitch, 1.9, sill=LIGHT if fine else None)
    front = Frame(*max(edges(tower), key=lambda e: Frame(*e).w[0] * f.w[0] + Frame(*e).w[1] * f.w[1]))
    for i, (l, r) in enumerate(cells(0, front.length, 11, 1.45)):
        if i % 2:
            for k in range(2, 17):
                balcony(p, front, (l + r) / 2, 2.3, first + pitch * k - 0.1)
    # Shoulders tying the tower to the wings.
    for u0, u1 in ((11.8, 14.3), (50.1, 52.5)):
        for w, flip in ((-10.8, False), (-31.7, True)):
            a, b = f.plan(u0, w), f.plan(u1, w)
            a, b = (b, a) if flip else (a, b)
            elevation(p, a, b, lowest(a, b), wing_top, WARM, 2.4, 1.1, first, pitch, 1.9)
        p.cap(hotel_ring(u0, u1, -31.7, -10.8), wing_top, ROOF)
    for u0, u1 in HOTEL_WINGS:
        ring = hotel_ring(u0, u1, -42.1, 0)
        for a, b in edges(ring):
            g = Frame(a, b)
            if g.length < 20:
                # Narrow ends: one tall stack of wide balcony windows between solid piers.
                rows = [(first + pitch * k, first + pitch * k + 2.2) for k in range(14)]
                p.openings(g, 0, g.length, lowest(a, b), wing_top, [(3.7, 5.7), (6.1, 8.1)], rows, WARM, 0.45)
                for k in range(14):
                    balcony(p, g, 5.9, 5.0, first + pitch * k - 0.1)
                if lod < 2:
                    for u in (0.7, 8.9):
                        p.box(g, u, u + 2.2, HY + 6, HY + 46.5, 0, 0.28, WARM, "bu")
                    for u in (3.0, 8.35):
                        p.box(g, u, u + 0.45, HY + 3, HY + 48, 0, 0.5, SHADE, "bu")
            else:
                elevation(p, a, b, lowest(a, b), wing_top, WARM, 3.5, 1.4, first, pitch, 1.9,
                          sill=LIGHT if fine else None)
                for i, (l, r) in enumerate(cells(0, g.length, 12, 1.4)):
                    if i in (1, 10):
                        for k in range(1, 14):
                            balcony(p, g, (l + r) / 2, 2.1, first + pitch * k - 0.1)
        cornice(p, ring, wing_top - 1.6, 1.0, 1.6, LIGHT)
        dentils(p, ring, wing_top - 1.9, 1.3, 0.5, 0.55, WARM)
        parapet(p, ring, wing_top, 1.1, WARM) if lod < 2 else None
        p.cap(ring, wing_top, ROOF)
        if lod < 2:
            p.sweep(ring, HY + 29.2, [(0, 0), (0.45, 0.15), (0.45, 0.6), (0, 0.7)], PLASTER)
            p.sweep(ring, HY + 46.8, [(0, 0), (0.3, 0.1), (0.3, 0.4), (0, 0.5)], PLASTER)
            mid = Frame(f.plan(u0, -0.4), f.plan(u1, -0.4))
            p.text("ГОТЕЛЬ" if u0 == 0 else "HOTEL", mid, 5.9, wing_top + 1.7, 2.5, BLUE, 0.3, 0)
            if fine:
                for i in range(6):
                    p.box(mid, 1 + 2 * i, 1.08 + 2 * i, wing_top + 1.0, wing_top + 1.8, -0.1, 0, STEEL, "u")
                for i in range(4):
                    p.box(mid, 3, 8, wing_top, wing_top + 2.2, -12 - 7 * i, -8 - 7 * i, CONCRETE, "u", ROOF)
    # Attic cornice, open colonnaded belvedere and its broad flat canopy.
    cornice(p, tower, tower_top - 1.8, 1.0, 1.8, LIGHT)
    dentils(p, tower, tower_top - 2.1, 1.3, 0.5, 0.55, WARM)
    p.cap(tower, tower_top, ROOF)
    if lod < 2:
        for y in (29.2, 46.8):
            p.sweep(tower, HY + y, [(0, 0), (0.45, 0.15), (0.45, 0.6), (0, 0.7)], PLASTER)
    deck = tower_top
    core = offset(tower, -3.2)
    # Unlit glazing keeps the sign readable at night.
    p.prism(core, deck, deck + 6.6, DARK)
    posts = offset(tower, -0.7)
    for a, b in edges(posts):
        n = max(2, round(dist(a, b) / (3.6 if lod < 2 else 9)))
        for i in range(n):
            x, z = lerp(a, b, i / n)
            p.prism(square_ring(x, z, 0.4, front.u), deck, deck + 6.6, LIGHT)
    roof = offset(tower, 1.3)
    p.prism(roof, deck + 6.6, deck + 7.5, STEEL, ROOF, STEEL)
    if lod < 2:
        sign = Frame(front.plan(0, -0.6), front.plan(front.length, -0.6))
        p.text("УКРАЇНА", sign, 17, deck + 2.0, 3.6, BLUE, 0.4, 1.0)
        for mat, y in ((BLUE, 1.2), (YELLOW, 0.75)):
            wave = [(17 + 1.1 * i, deck + y + 0.35 * math.sin(i * 0.75), 1.1) for i in range(10)]
            for a, b in zip(wave, wave[1:]):
                p.beam(sign(*a), sign(*b), 0.42, mat)
        railing(p, offset(tower, -0.35), deck, 1.1, 2.5, closed=True)
        x, z = front.plan(17.9, -6)
        p.beam((x, deck + 7.5, z), (x, deck + 13.5, z), 0.14, METAL)
        flag(p, x, z, deck + 11.6, 2.8, front)
    if fine:
        for i in range(4):
            p.box(front, 5 + 7 * i, 9 + 7 * i, deck + 7.5, deck + 9.2, -15, -9, METAL, "u")
        # Condenser boxes scattered below windows.
        for i, (l, r) in enumerate(cells(0, front.length, 11, 1.45)):
            for k in range(1, 16):
                if (i * 7 + k * 5) % 6 == 0 and not i % 2:
                    p.box(front, l, l + 0.9, first + pitch * k - 0.8, first + pitch * k - 0.2, 0, 0.35, METAL, "b")
    # Glazed lobby spanning between the wings, with a landable roof terrace.
    hall = [f.plan(11.8, -0.6), f.plan(52.5, -0.6)]
    low = lowest(*hall)
    p.wall(*hall, low, HY + 6.4, DARK, GLASS, (0, 26), (0, 3), 3)
    p.wall(*hall, HY + 6.4, HY + 8.2, LIGHT)
    p.cap(hotel_ring(11.8, 52.5, -10.8, -0.6), HY + 7.6, PAVING)
    g = Frame(*hall)
    p.box(g, 0, g.length, HY + 7.6, HY + 8.2, -0.5, -0.02, LIGHT, "u")
    p.box(g, 13.5, 27.5, HY + 3.7, HY + 4.3, 0, 4.6, METAL)
    if lod < 2:
        p.box(g, 14, 27, HY + 3.4, HY + 3.7, 0.2, 4.3, LAMP, "bt")
        for u in (14.5, 26.5):
            x, z = g.plan(u, 4)
            p.lathe(x, z, [(0.2, ground(x, z) - 0.5), (0.2, HY + 3.7)], 8 if fine else 4, METAL)
    if fine:
        for i in range(27):
            u = g.length * i / 26
            p.box(g, u - 0.05, u + 0.05, HY - 1, HY + 6.4, 0, 0.14, STEEL, "btu")
        for i in range(4):
            x, z = g.plan(16 + 3 * i, 0.1)
            p.box(g, 16 + 3 * i, 17.8 + 3 * i, HY, HY + 2.6, 0.02, 0.2, "landmark_screen", "b")
        for i in range(6):
            y = HY - 0.4 - 0.16 * i
            p.box(g, 11 - i * 0.4, 30 + i * 0.4, y - 0.16, y, 0, 5 + i * 0.4, GRANITE, "bu")
    return p


def hotel_collider():
    p = Part("hotel_ukraine_collider", 2)
    m = CONCRETE
    p.prism(hotel_ring(14.3, 50.1, -31.7, -10.8), HY - 3, HY + 58.5, m, m)
    for u0, u1 in HOTEL_WINGS:
        p.prism(hotel_ring(u0, u1, -42.1, 0), HY - 3, HY + 51, m, m)
    for u0, u1 in ((11.8, 14.3), (50.1, 52.5)):
        p.prism(hotel_ring(u0, u1, -31.7, -10.8), HY - 3, HY + 51, m, m)
    p.prism(hotel_ring(17.5, 46.9, -28.5, -14), HY + 58.5, HY + 65.1, m)
    p.prism(hotel_ring(13, 51.4, -33, -9.5), HY + 65.1, HY + 66, m, m, m)
    p.prism(hotel_ring(11.8, 52.5, -10.8, -0.6), HY - 3, HY + 7.6, m, m)
    g = Frame(HOTEL.plan(11.8, -0.6), HOTEL.plan(52.5, -0.6))
    p.box(g, 13.5, 27.5, HY + 3.7, HY + 4.3, 0, 4.6, m)
    return p


def flag(part, x, z, y, height, frame, length=None):
    """Waving blue and yellow flag hung from (x, z)."""
    length = length or height * 1.5
    n = 6 if part.lod == 0 else 2
    for low, high, mat in ((0.5, 1, BLUE), (0, 0.5, YELLOW)):
        for i in range(n):
            pts = []
            for t, v in ((i, low), (i + 1, low), (i + 1, high), (i, high)):
                s = t / n
                bend = math.sin(s * 5.5) * length * 0.07
                px = x + frame.u[0] * length * s + frame.w[0] * bend
                pz = z + frame.u[1] * length * s + frame.w[1] * bend
                pts.append((px, y + height * v - s * height * 0.12, pz))
            part.face(pts, mat)
            part.face(pts[::-1], mat)


# ---------------------------------------------------- Independence Monument

MY = 70.6
MX, MZ = 27.4, -506.7
SIDE = (-5.01 / 7.93, 6.15 / 7.93)


def monument(lod):
    p = Part(f"independence_monument_lod{lod}", lod, 5)
    fine = lod == 0
    M = MY
    sq = lambda half: square_ring(MX, MZ, half, SIDE)
    # Round granite stylobate stepping down towards the lower square.
    n = [48, 24, 12][lod]
    steps = [(12.2 + 0.5 * i, M - 0.3 * (i + 1)) for i in range(8)] if fine else [(14.0, M - 1.2), (15.7, M - 2.4)]
    last, top = 0, M
    for r, y in steps:
        p.lathe(MX, MZ, [(r, y), (r, top)], n, GRANITE, False)
        p.lathe(MX, MZ, [(r, top), (last, top)] if last else [(r, top), (0, top)], n, PAVING, False)
        last, top = r, y
    p.lathe(MX, MZ, [(last + 0.5, M - 6), (last + 0.5, top)], n, GRANITE, False)
    p.lathe(MX, MZ, [(last + 0.5, top), (last, top)], n, PAVING, False)
    for i in range(4 if lod < 2 else 1):
        half = 7.2 - 0.4 * i
        p.prism(sq(half), M + 0.3 * i if lod < 2 else M, M + 0.3 * (i + 1) if lod < 2 else M + 1.2, GRANITE,
                GRANITE)
    b = M + 1.2
    # Four arches between corner piers; paired gilded columns stand in front.
    core = sq(4.3)
    p.cap(core, b + 9.8, LIGHT)
    for a, c in edges(core):
        f = Frame(a, c)
        p.arch(f, 0, f.length, b, b + 9.8, 2.7, 5.9, b + 5.6, LIGHT, 1.2, LIGHT, DARK, 10)
        if lod == 2:
            for u in (1.2, 7.4):
                p.box(f, u - 1.1, u + 1.1, b, b + 9.8, 0, 1.3, LIGHT, "b")
            continue
        for u in (0.55, 2.0, 6.6, 8.05):
            x, z = f.plan(u, 1.0)
            p.prism(square_ring(x, z, 0.6, SIDE), b, b + 1.5, GRANITE, GRANITE)
            column(p, x, z, b + 1.5, b + 8.4, 0.46, LIGHT, GOLD, 12)
        for u0, u1 in ((-0.3, 2.8), (5.8, 8.9)):
            p.box(f, u0, u1, b + 8.4, b + 9.4, 0, 1.7, LIGHT, "b")
            p.box(f, u0 - 0.2, u1 + 0.2, b + 9.4, b + 9.9, 0, 2.0, LIGHT, "b")
            # Scrolls sweeping up from the outer columns.
            s = 1 if u0 < 0 else -1
            o = u0 if s > 0 else u1
            curve = [(0.2, 9.9, 0.9), (0.3, 11.0, 0.7), (0.8, 11.8, 0.2), (1.6, 12.3, -0.6), (2.3, 13.1, -1.3), (2.8, 14.2, -1.9)]
            pts = [(o + s * q, b + h, w) for q, h, w in curve]
            for i, (q0, q1) in enumerate(zip(pts, pts[1:])):
                p.beam(f(*q0), f(*q1), 1.0 - 0.1 * i, LIGHT, 6 if fine else 4)
            x, z = f.plan(o + s * 0.8, 0.9)
            p.lathe(x, z, [(0.42, b + 9.9), (0.3, b + 10.6), (0.16, b + 11.2), (0.36, b + 11.7), (0.3, b + 12.1),
                           (0, b + 12.7)], 8 if fine else 5, GOLD)
        # Broken segmental pediment over the arch with a gilded cartouche.
        c0, r0 = f.length / 2, 2.55
        k = 10 if fine else 5
        hood = [(c0 - r0 * math.cos(math.pi * i / k), b + 9.4 + r0 * 1.05 * math.sin(math.pi * i / k), 1.0)
                for i in range(k + 1)]
        for q0, q1 in zip(hood, hood[1:]):
            p.beam(f(*q0), f(*q1), 0.75, LIGHT)
        p.face([f(u, y, 0.75) for u, y, _ in hood[::-1]], LIGHT)
        rays = 12 if fine else 6
        star = [(c0 + (1.35 if i % 2 else 0.8) * math.cos(math.pi * i / rays),
                 b + 10.7 + (1.05 if i % 2 else 0.65) * math.sin(math.pi * i / rays), 1.15) for i in range(2 * rays)]
        p.face([f(*q) for q in star], GOLD)
        p.lathe(*f.plan(c0, 1.2), [(0, b + 10.1), (0.45, b + 10.5), (0.45, b + 11), (0, b + 11.4)], 6, GOLD)
        if fine:
            for u in (1.3, 7.3):
                p.box(f, u - 0.5, u + 0.5, b + 8.6, b + 9.2, 1.7, 1.78, GOLD, "b")
            p.box(f, c0 - 0.35, c0 + 0.35, b + 7.1, b + 8.4, 0, 0.5, GOLD, "b")
            for y in (2.2, 4.4):
                p.box(f, 2.75, 5.85, b + y, b + y + 0.14, -1.15, -1.0, GOLD, "b")
    # Bell-shaped attic below the shaft.
    rings = [(4.3, b + 9.8), (4.4, b + 10.5), (3.3, b + 11.4), (2.6, b + 12.8), (2.15, b + 14.2), (2.3, b + 14.7)]
    if lod == 2:
        rings = rings[::2] + rings[-1:]
    for (h0, y0), (h1, y1) in zip(rings, rings[1:]):
        for (a, c), (d, e) in zip(edges(sq(h0)), edges(sq(h1))):
            p.face([(a[0], y0, a[1]), (c[0], y0, c[1]), (e[0], y1, e[1]), (d[0], y1, d[1])], LIGHT)
    p.cap(sq(2.3), b + 14.7, LIGHT)
    n = [28, 12, 6][lod]
    p.lathe(MX, MZ, [(2.05, b + 14.7), (2.2, b + 15.3), (1.75, b + 16.0), (1.95, b + 16.9), (1.5, b + 17.6)], n, GOLD)
    if fine:
        for i in range(12):
            t = 2 * math.pi * i / 12
            x, z = MX + 2.05 * math.cos(t), MZ + 2.05 * math.sin(t)
            p.lathe(x, z, [(0, b + 15.2), (0.24, b + 15.6), (0.18, b + 16.6), (0, b + 17.3)], 5, GOLD)
    shaft = [(1.45, b + 17.5), (1.42, b + 28), (1.34, b + 38), (1.24, M + 48.8)]
    p.lathe(MX, MZ, shaft, n + (n % 2), LIGHT, flute=0.055 if fine else 0)
    # Composite capital: bell, two rows of leaves, abacus.
    p.lathe(MX, MZ, [(1.24, M + 48.6), (1.5, M + 48.8), (1.25, M + 49.2), (1.35, M + 50.6), (1.9, M + 52.3)], n, GOLD)
    for k, (y, h, r, out) in enumerate(((49.1, 1.5, 1.35, 0.75), (50.3, 1.9, 1.45, 1.15))[: 2 if lod < 2 else 0]):
        for i in range(8 if fine else 4):
            t = 2 * math.pi * (i + k / 2) / (8 if fine else 4)
            q = Frame((MX, MZ), (MX - math.sin(t), MZ + math.cos(t)))
            w = 0.5 if fine else 0.8
            pts = [(-w, M + y, r), (w, M + y, r), (w * 0.9, M + y + h * 0.75, r + out * 0.35), (0, M + y + h, r + out),
                   (-w * 0.9, M + y + h * 0.75, r + out * 0.35)]
            sheet(p, q, pts, GOLD, 0.14)
    p.prism(sq(1.95), M + 52.2, M + 52.9, GOLD, GOLD, GOLD)
    p.lathe(MX, MZ, [(1.35, M + 52.9), (1.3, M + 53.4), (0.9, M + 53.9), (0, M + 54.1)], max(6, n // 2), GOLD)
    # Berehynia facing Khreshchatyk, holding a guelder rose branch overhead.
    s = Frame((MX, MZ), (MX + SIDE[0], MZ + SIDE[1]))
    k = [16, 8, 5][lod]
    Y = M + 53.9
    body(p, s, [(0, Y, 0, 0.95, 0.85), (0, Y + 0.5, 0, 1.1, 0.95), (0.05, Y + 1.8, 0, 0.82, 0.65),
                (0, Y + 2.9, 0, 0.6, 0.45), (0, Y + 3.5, 0, 0.66, 0.48), (0, Y + 4.1, 0, 0.62, 0.4),
                (0, Y + 4.45, 0, 0.2, 0.2), (0, Y + 4.7, 0, 0.17, 0.17)], k, BRONZE)
    body(p, s, [(0, Y + 4.6, 0.05, 0.16, 0.16), (0, Y + 4.85, 0.05, 0.36, 0.36), (0, Y + 5.15, 0.05, 0.36, 0.36),
                (0, Y + 5.45, 0.05, 0.12, 0.12)], max(6, k // 2), BRONZE)
    for e in (-1, 1):
        arm = [(e * 0.5, Y + 4.05, 0), (e * 1.15, Y + 4.9, 0.1), (e * 1.35, Y + 6.1, 0.15)]
        for q0, q1 in zip(arm, arm[1:]):
            p.beam(s(*q0), s(*q1), 0.32, BRONZE, 6 if fine else 3)
        cape = [(e * 0.45, Y + 4.2, -0.15), (e * 1.2, Y + 5.0, -0.1), (e * 1.4, Y + 6.0, 0), (e * 2.0, Y + 4.7, -0.3),
                (e * 1.6, Y + 4.3, -0.35), (e * 1.85, Y + 3.2, -0.45), (e * 1.3, Y + 3.2, -0.4), (e * 1.25, Y + 2.0, -0.45),
                (e * 0.6, Y + 2.6, -0.3)]
        sheet(p, s, cape[::-1] if e > 0 else cape, BRONZE, 0.14)
        if fine:
            hem = [cape[2], cape[3], cape[5], cape[7]]
            for q0, q1 in zip(hem, hem[1:]):
                p.beam(s(*q0), s(*q1), 0.12, GOLD)
    m = 12 if fine else 4
    branch = [(-1.7 + 3.4 * i / m, Y + 6.2 + 0.75 * math.sin(math.pi * i / m), 0.15) for i in range(m + 1)]
    for i, (q0, q1) in enumerate(zip(branch, branch[1:])):
        p.beam(s(*q0), s(*q1), 0.14, GOLD)
        if fine:
            u, y, w = q1
            sheet(p, s, [(u - 0.1, y, w + 0.1), (u + 0.14, y - 0.05, w + 0.12), (u + 0.22, y + 0.42, w), (u, y + 0.5, w)],
                  GOLD, 0.08)
    if fine:
        body(p, s, [(0, Y + 5.2, 0.05, 0.4, 0.4), (0, Y + 5.38, 0.05, 0.44, 0.44), (0, Y + 5.5, 0.05, 0.2, 0.2)], 10, GOLD)
        for y in (0.45, 2.85, 3.95):
            r = 1.13 if y < 1 else 0.64
            body(p, s, [(0, Y + y, 0, r, r * 0.86), (0, Y + y + 0.14, 0, r, r * 0.86)], 16, GOLD)
        for i in range(9):
            t = 2 * math.pi * i / 9
            p.beam(s(0.62 * math.cos(t), Y + 2.9, 0.5 * math.sin(t)), s(1.08 * math.cos(t), Y + 0.5, 0.95 * math.sin(t)),
                   0.1, BRONZE)
    return p


def monument_collider():
    p = Part("independence_monument_collider", 2)
    m = CONCRETE
    M = MY
    # A ramp stands in for the steps so the walking controller never snags.
    p.lathe(MX, MZ, [(16.6, M - 6), (16.4, M - 2.4), (12.2, M), (0, M)], 20, m, False)
    p.prism(square_ring(MX, MZ, 7.2, SIDE), M, M + 1.2, m, m)
    p.prism(square_ring(MX, MZ, 5.9, SIDE), M + 1.2, M + 11, m, m)
    p.prism(square_ring(MX, MZ, 3.0, SIDE), M + 11, M + 15.9, m, m)
    p.prism(circle(MX, MZ, 1.45, 8), M + 15.9, M + 52.2, m)
    p.prism(square_ring(MX, MZ, 1.95, SIDE), M + 52.2, M + 52.9, m, m, m)
    p.prism(square_ring(MX, MZ, 0.8, SIDE), M + 52.9, M + 59.3, m, m)
    return p


# ------------------------------------------------------------ Trade Unions

TY = 66.0
T_CORNER = (-38.7, -631.0)
T_WEST, T_EAST = (-117.2, -699.6), (-6.4, -668.0)


def trade_ring():
    return oriented([T_WEST, T_CORNER, T_EAST, (-20.4, -680.2), (-40.3, -657.5), (-104.7, -713.8)])


def oriel(p, f, u, width, out, y0, floors, pitch):
    """Faceted stack of bay windows."""
    plan = [(u - width / 2, 0), (u - width / 2 + out, out), (u + width / 2 - out, out), (u + width / 2, 0)]
    line = [f.plan(*q) for q in plan]
    for a, b in edges(line, False):
        n = max(1, round(dist(a, b) / 1.5))
        for k in range(floors):
            y = y0 + k * pitch
            p.wall(a, b, y, y + 1.0, SHADE)
            p.wall(a, b, y + 1.0, y + pitch, WINDOWS, WINDOW, (0, n), (k, k + 1), floors)
    for y in (y0, y0 + floors * pitch):
        p.face([(x, y, z) for x, z in (line if y > y0 else line[::-1])], LIGHT)
    if p.lod == 0:
        for k in range(floors + 1):
            p.sweep(line, y0 + k * pitch - 0.1, [(0, 0), (0.15, 0), (0.15, 0.2), (0, 0.2)], LIGHT, closed=False)


def trade_unions(lod):
    p = Part(f"trade_unions_lod{lod}", lod, 23)
    fine = lod == 0
    ring = trade_ring()
    eave = TY + 29
    for a, b in edges(ring):
        f = Frame(a, b)
        low = lowest(a, b)
        street = T_CORNER in (a, b)
        if not street:
            elevation(p, a, b, low, eave, CONCRETE, 5.0, 2.8, TY + 5.6, 3.5, 2.0)
            continue
        L = f.length
        solid = 17.0
        # The corner reads as a solid mass with one glazed oriel stack per street.
        c0, c1 = (L - solid, L) if b == T_CORNER else (0, solid)
        g0, g1 = (1.5, c0) if b == T_CORNER else (c1, L - 1.5)
        n = max(1, round((g1 - g0) / 5.1))
        rows = [(TY + 9.0 + 3.35 * i, TY + 11.3 + 3.35 * i) for i in range(6)]
        back = Frame(f.plan(g0, -0.9), f.plan(g1, -0.9)) if lod < 2 else Frame(f.plan(g0), f.plan(g1))
        cols = [c for l, r in cells(0, g1 - g0, n, 4.1) for c in ((l, l + 1.85), (r - 1.85, r))]
        p.openings(back, 0, g1 - g0, TY + 7.6, eave, cols, rows, LIGHT, 0.25, reveal=LIGHT)
        # Two storey glazed ground floor behind thin columns.
        shop = Frame(f.plan(g0, -1.4), f.plan(g1, -1.4)) if lod < 2 else back
        p.wall(shop.plan(0), shop.plan(g1 - g0), low, TY + 7.6, DARK, GLASS, (0, 3 * n), (0, 3), 3)
        for u0, u1 in ((0, g0), (c0, c1), (g1, L)):
            if u1 - u0 > 0.01:
                p.wall(f.plan(u0), f.plan(u1), low, eave, LIGHT)
        if lod < 2:
            p.box(f, g0, g1, TY + 7.0, TY + 7.9, -1.4, 0.5, LIGHT, "")
            for u, flip in ((g0, 1), (g1, -1)):
                x = [f(u, low, 0), f(u, low, -1.4), f(u, eave, -1.4), f(u, eave, 0)]
                p.face(x if flip > 0 else x[::-1], LIGHT)
            for i in range(n + 1):
                u = g0 + (g1 - g0) * i / n
                u = min(max(u, g0 + 0.4), g1 - 0.4)
                p.box(f, u - 0.38, u + 0.38, TY + 7.9, eave, -0.9, 0.45, LIGHT, "b")
                p.box(f, u - 0.45, u + 0.45, low, TY + 7.0, -1.4, 0.1, LIGHT, "btu")
            if fine:
                for i in range(n):
                    u = g0 + (g1 - g0) * (i + 0.5) / n
                    p.box(f, u - 0.16, u + 0.16, TY + 7.9, eave, -0.9, -0.35, LIGHT, "b")
                for k in range(6):
                    p.box(back, 0, g1 - g0, TY + 8.55 + 3.35 * k, TY + 8.75 + 3.35 * k, 0, 0.3, LIGHT, "b")
                for i in range(n):
                    u = g0 + (g1 - g0) * (i + 0.5) / n
                    if i % 3 == 1:
                        p.box(f, u - 1.7, u + 1.7, TY + 3.2, TY + 3.5, -1.3, 1.6, METAL)
        mid = (c0 + c1) / 2
        oriel(p, f, mid, 7.2, 1.3, TY + 8, 6, 3.45)
        if lod < 2:
            p.box(f, mid - 4.2, mid + 4.2, TY + 6.6, TY + 7.8, 0, 1.7, LIGHT, "b")
            p.wall(f.plan(mid - 3.4, 0.05), f.plan(mid + 3.4, 0.05), TY - 1, TY + 5.6, DARK, GLASS, (0, 5), (0, 2), 2)
            for u in (c0 + 0.5, c1 - 2.6):
                p.box(f, u, u + 2.1, TY + 8, eave - 1, 0, 0.3, LIGHT, "bu")
    # Deep bracketed cornice and recessed attic.
    cornice(p, ring, eave, 1.9, 2.0, LIGHT)
    dentils(p, ring, eave + 0.05, 1.5, 0.75, 1.5, LIGHT)
    p.cap(ring, eave + 2.0, ROOF)
    attic = offset(ring, -2.4)
    p.prism(attic, eave + 2.0, eave + 4.4, LIGHT, ROOF, width=2.4, floors=1, style=MASONRY)
    if lod < 2:
        railing(p, offset(ring, 0.9), eave + 2.0, 1.0, 3, closed=True)
    if fine:
        run = Frame(*max(edges(attic), key=lambda e: dist(*e)))
        for i in range(9):
            p.box(run, 8 + 9 * i, 12 + 9 * i, eave + 4.4, eave + 6.0, -7, -3, METAL, "u")
        for u in (15, 40, 63):
            x, z = run.plan(u, -9)
            p.beam((x, eave + 4.4, z), (x, eave + 12, z), 0.18, METAL)
    # Clock tower: tapering shaft that flares into a four sided LED clock.
    cx, cz = -40.0, -652.2
    d = Frame(T_WEST, T_CORNER).u
    sq = lambda half: square_ring(cx, cz, half, d)
    y = eave + 4.4
    shaft = [(4.3, y), (4.3, y + 1.6), (3.3, y + 2.6), (3.3, y + 9.4), (4.4, y + 11.2)]
    for (h0, y0), (h1, y1) in zip(shaft, shaft[1:]):
        for (a, b), (c, e) in zip(edges(sq(h0)), edges(sq(h1))):
            p.face([(a[0], y0, a[1]), (b[0], y0, b[1]), (e[0], y1, e[1]), (c[0], y1, c[1])], LIGHT)
    for a, b in edges(sq(3.3)):
        f = Frame(a, b)
        if lod < 2:
            p.box(f, 1.7, 4.9, y + 2.8, y + 9.2, 0, 0.12, DARK, "bu")
            for u in (0.2, 5.2):
                p.box(f, u, u + 1.2, y + 2.6, y + 9.4, 0, 0.3, LIGHT, "bu")
    box = sq(4.4)
    p.prism(box, y + 11.2, y + 13.1, YELLOW)
    p.prism(box, y + 13.1, y + 15.0, BLUE)
    cornice(p, box, y + 15.0, 0.4, 0.7, LIGHT)
    p.cap(box, y + 15.7, ROOF)
    p.prism(sq(3.0), y + 15.7, y + 16.9, LIGHT, ROOF)
    for a, b in edges(box):
        f = Frame(a, b)
        if lod < 2:
            p.box(f, 1.7, 7.1, y + 11.7, y + 14.5, 0, 0.15, "landmark_screen", "b")
            p.text("12:00", f, 4.4, y + 12.4, 1.45, LAMP, 0.1, 0.2)
    p.beam((cx, y + 16.9, cz), (cx, y + 23.5, cz), 0.2, METAL)
    flag(p, cx, cz, y + 21.0, 2.4, Frame(T_WEST, T_CORNER))
    if fine:
        railing(p, offset(box, 0.2), y + 15.7, 0.9, 2, closed=True)
    return p


def trade_unions_collider():
    p = Part("trade_unions_collider", 2)
    m = CONCRETE
    ring = trade_ring()
    p.prism(ring, 60, TY + 29, m)
    p.sweep(ring, TY + 29, [(0, 0), (1.9, 1.1), (1.9, 2.0)], m)
    p.cap(offset(ring, 1.9), TY + 31, m)
    p.prism(offset(ring, -2.4), TY + 31, TY + 33.4, m, m)
    d = Frame(T_WEST, T_CORNER).u
    y = TY + 33.4
    p.prism(square_ring(-40, -652.2, 3.6, d), y, y + 11.2, m)
    p.prism(square_ring(-40, -652.2, 4.4, d), y + 11.2, y + 15.7, m, m, m)
    return p


# -------------------------------------------------------- Main Post Office

QY = 66.5
P_TOP = QY + 26.4
MAIN = [(-209.3, -596.9), (-144.0, -535.5), (-166.5, -507.4), (-172.3, -500.1), (-185.4, -479.1), (-171.5, -472.1),
        (-167.3, -477.5), (-154.7, -496.9), (-131.1, -526.5), (-121.1, -539.0), (-138.0, -554.0), (-200.6, -606.4)]
PORCH = [(-122.4, -540.1), (-117.5, -545.6), (-133.1, -559.5), (-138.0, -554.0)]
P_CORNER = [(-227.8, -610.7), (-214.3, -598.5), (-209.3, -596.9), (-200.6, -606.4), (-197.4, -610.0), (-212.3, -623.2)]
P_ROOF = [(-224.3, -610.4), (-212.9, -600.6), (-201.4, -610.3), (-212.4, -619.6)]
P_WING = [(-266.0, -577.7), (-254.9, -564.4), (-214.3, -598.5), (-227.8, -610.7)]


def post_front(p, a, b, balconies):
    """Seven storeys: rusticated shops, paired windows between giant pilasters, frieze."""
    f = Frame(a, b)
    lod = p.lod
    low = lowest(a, b)
    n = max(1, round(f.length / 5.4))
    shops = cells(0, f.length, n, 3.5)
    p.openings(f, 0, f.length, low, QY + 6.4, shops, [(QY + 0.7, QY + 5.0)], SHADE, 0.6, pane=WINDOWS)
    pairs = [c for l, r in cells(0, f.length, n, 3.4) for c in ((l, l + 1.45), (r - 1.45, r))]
    rows = [(QY + 7.6 + 3.45 * i, QY + 9.7 + 3.45 * i) for i in range(5)]
    p.openings(f, 0, f.length, QY + 6.4, P_TOP - 1.4, pairs, rows, WARM, 0.35, sill=LIGHT if lod == 0 else None)
    p.wall(a, b, P_TOP - 1.4, P_TOP, WARM)
    if lod == 2:
        return
    bay = f.length / n
    for i in range(n + 1):
        u = min(max(bay * i, 0.45), f.length - 0.45)
        p.box(f, u - 0.42, u + 0.42, QY + 6.9, P_TOP - 2.2, 0, 0.38, LIGHT, "b")
        if lod == 0:
            p.box(f, u - 0.55, u + 0.55, P_TOP - 2.9, P_TOP - 2.2, 0, 0.55, LIGHT, "bu")
    if lod == 0:
        for i in range(n):
            u = bay * (i + 0.5)
            # Awnings, spandrel panels and the bracketed piano nobile balconies.
            p.face([f(u - 1.9, QY + 4.3, 1.5), f(u + 1.9, QY + 4.3, 1.5), f(u + 1.9, QY + 5.1, 0), f(u - 1.9, QY + 5.1, 0)],
                   STEEL)
            for k in range(1, 5):
                p.box(f, u - 1.6, u + 1.6, QY + 6.75 + 3.45 * k, QY + 7.35 + 3.45 * k, 0, 0.1, LIGHT, "bu")
            if balconies and i % 2:
                for k in (1, 3):
                    balcony(p, f, u, 3.8, QY + 7.5 + 3.45 * k, slab=LIGHT)
            p.box(f, u - 0.35, u + 0.35, QY + 5.0, QY + 5.9, 0, 0.25, LIGHT, "bu")


def post_office(lod):
    p = Part(f"post_office_lod{lod}", lod, 41)
    fine = lod == 0
    main = oriented(MAIN)
    for a, b in edges(main):
        mid = lerp(a, b, 0.5)
        porch_wall = {a, b} == {(-121.1, -539.0), (-138.0, -554.0)}
        inner = (a in MAIN[:5] and b in MAIN[:5])
        if porch_wall:
            f = Frame(a, b)
            rows = [(QY + 1.2 + 4.1 * i, QY + 4.4 + 4.1 * i) for i in range(6)]
            p.openings(f, 0, f.length, lowest(a, b), P_TOP, cells(0.8, f.length - 0.8, 3, 3.2), rows, WARM, 0.35)
        elif {a, b} == {MAIN[0], MAIN[-1]}:
            continue  # shared with the corner tower
        elif inner:
            elevation(p, a, b, lowest(a, b), P_TOP, CONCRETE, 4.0, 1.7, QY + 4, 3.45, 2.1)
        else:
            post_front(p, a, b, mid[1] < -545)
    cornice(p, main, P_TOP, 1.4, 1.5, LIGHT)
    dentils(p, main, P_TOP - 0.5, 1.1, 0.45, 0.7, LIGHT)
    p.sweep(main, QY + 6.2, [(0, 0), (0.6, 0.15), (0.6, 0.5), (0, 0.7)], LIGHT) if lod < 2 else None
    p.cap(main, P_TOP + 1.5, METAL)
    slope_roof(p, offset(main, -1.0), P_TOP + 1.5, 4.2, 2.6, METAL)
    if lod < 2:
        railing(p, offset(main, 0.9), P_TOP + 1.5, 1.0, 3, closed=True)
    if fine:
        ridge = Frame((-138.0, -554.0), (-200.6, -606.4))
        for i in range(7):
            p.box(ridge, 8 + 10 * i, 10 + 10 * i, P_TOP + 1.5, P_TOP + 5.4, -9.4, -7.6, SHADE, "u", ROOF)
    # Corner portico: three arches, two storey loggia, cartouche.
    porch = oriented(PORCH)
    P1, P2, P3 = QY + 14.6, QY + 24.4, QY + 28.2
    front = None
    for a, b in edges(porch):
        f = Frame(a, b)
        if f.length > 15 and f.w[1] < -0.5:
            front = f
        elif f.length > 15:
            continue
        n = 3 if f is front else 1
        low = lowest(a, b)
        bay = f.length / n
        for i in range(n):
            c = bay * (i + 0.5)
            half = 2.45
            p.arch(f, bay * i, bay * (i + 1), low, P1, c - half, c + half, QY + 9.2, LIGHT, 1.7, LIGHT, None, 14)
        # Loggia pillars above the arcade, then the entablature.
        for i in range(n + 1):
            u = min(max(bay * i, 0.85), f.length - 0.85)
            p.box(f, u - 0.85, u + 0.85, P1 + 0.7, P2, -1.7, 0, LIGHT, "tu")
            if lod < 2:
                p.box(f, u - 1.05, u + 1.05, P2 - 1.3, P2 - 0.3, 0, 0.25, LIGHT, "b")
        p.box(f, 0, f.length, P1, P1 + 0.7, -1.7, 0.25, LIGHT)
        p.box(f, 0, f.length, P2, P3, -1.7, 0.0, LIGHT, "t")
        if fine:
            for i in range(n):
                c = bay * (i + 0.5)
                line = [f.plan(bay * i + 1.7, -0.3), f.plan(bay * (i + 1) - 1.7, -0.3)]
                railing(p, line, P1 + 0.7, 1.1, 0.7, STEEL)
                k = 12
                arc = [(c - 2.75 * math.cos(math.pi * j / k), QY + 9.2 + 2.75 * math.sin(math.pi * j / k), 0.0)
                       for j in range(k + 1)]
                for q0, q1 in zip(arc, arc[1:]):
                    p.beam(f(*q0), f(*q1), 0.42, SHADE)
                for y in range(1, 9):
                    for u in (bay * i + 0.05, bay * (i + 1) - bay / 2 + 2.6):
                        p.box(f, u, u + bay / 2 - 2.65, QY + y, QY + y + 0.12, 0, 0.1, SHADE, "bu")
    back = oriented(PORCH)
    p.face([(x, P1 - 0.6, z) for x, z in back[::-1]], SHADE)
    p.cap(back, P1 + 0.7, PAVING)
    p.face([(x, P2, z) for x, z in back[::-1]], SHADE)
    cornice(p, porch, P3, 1.3, 1.4, LIGHT)
    dentils(p, porch, P3 - 0.4, 1.1, 0.45, 0.7, LIGHT)
    p.cap(porch, P3 + 1.4, ROOF)
    parapet(p, porch, P3 + 1.4, 1.0, LIGHT) if lod < 2 else None
    c = front.length / 2
    crest = [(c - 4.2, 0), (c + 4.2, 0), (c + 4.0, 1.5), (c + 2.9, 2.0), (c + 2.5, 3.6), (c + 1.4, 4.7), (c, 5.1),
             (c - 1.4, 4.7), (c - 2.5, 3.6), (c - 2.9, 2.0), (c - 4.0, 1.5)]
    y = P3 + 1.4
    p.face([front(u, y + h, 0.1) for u, h in crest], LIGHT)
    p.face([front(u, y + h, -1.1) for u, h in crest[::-1]], LIGHT)
    for (u0, h0), (u1, h1) in zip(crest[1:], crest[2:] + crest[:1]):
        p.face([front(u0, y + h0, 0.1), front(u0, y + h0, -1.1), front(u1, y + h1, -1.1), front(u1, y + h1, 0.1)], LIGHT)
    if lod < 2:
        shield = [(c + 1.5 * math.cos(t) * (1 if math.sin(t) > 0 else 0.85), y + 2.5 + 1.8 * math.sin(t), 0.3)
                  for t in (2 * math.pi * i / 14 for i in range(14))]
        sheet(p, front, shield, SHADE, 0.3)
        p.text("УКРПОШТА", front, c, P1 - 1.7, 0.95, YELLOW, 0.15, 0.1)
    if fine:
        for e in (-1, 1):
            for r in (0.8, 0.5):
                p.lathe(*front.plan(c + e * 3.3, 0.1), [(0, y + 1.5 - r), (r * 0.7, y + 1.5 - r / 2), (r * 0.7, y + 1.5 + r / 2),
                                                       (0, y + 1.5 + r)], 8, LIGHT)
    # Tiled corner pavilion towards Hrinchenka street and its rear wing.
    corner = oriented(P_CORNER)
    top = QY + 31
    outer = {(-227.8, -610.7), (-212.3, -623.2), (-197.4, -610.0), (-200.6, -606.4)}
    for a, b in edges(corner):
        if a in outer and b in outer and dist(a, b) > 8:
            post_front(p, a, b, True)
            f = Frame(a, b)
            p.openings(f, 0, f.length, P_TOP, top, cells(0, f.length, max(2, round(f.length / 3.6)), 1.8),
                       [(P_TOP + 1.2, P_TOP + 3.4)], WARM, 0.5)
        else:
            elevation(p, a, b, lowest(a, b), top, WARM, 4.0, 1.6, QY + 4, 3.45, 2.1)
    cornice(p, corner, top, 1.2, 1.2, LIGHT)
    dentils(p, corner, top - 0.4, 1.1, 0.45, 0.6, LIGHT)
    p.cap(offset(corner, 1.2), top + 1.2, METAL)
    slope_roof(p, oriented(P_ROOF), top + 1.2, 5.6, 5.2, TILE)
    wing = oriented(P_WING)
    for a, b in edges(wing):
        if {a, b} == {(-227.8, -610.7), (-214.3, -598.5)}:
            continue
        if {a, b} == {(-266.0, -577.7), (-227.8, -610.7)}:
            post_front(p, a, b, False)
        else:
            elevation(p, a, b, lowest(a, b), P_TOP, CONCRETE, 4.2, 1.7, QY + 6, 3.45, 2.1)
    cornice(p, wing, P_TOP, 1.0, 1.0, LIGHT)
    p.cap(wing, P_TOP + 1.0, METAL)
    annex = footprint("post_office", 1032688849)
    for a, b in edges(annex):
        if dist(a, (-144.0, -535.5)) < 0.5 or dist(b, (-144.0, -535.5)) < 0.5:
            continue
        elevation(p, a, b, lowest(a, b), QY + 14, CONCRETE, 4.2, 1.7, QY + 4, 3.45, 2.0)
    p.cap(annex, QY + 14, ROOF)
    return p


def post_office_collider():
    p = Part("post_office_collider", 2)
    m = CONCRETE
    main = oriented(MAIN)
    p.prism(main, 62, P_TOP + 1.5, m, m)
    slope_roof(p, offset(main, -1.0), P_TOP + 1.5, 4.2, 2.6, m)
    porch = oriented(PORCH)
    P1, P2, P3 = QY + 14.6, QY + 24.4, QY + 28.2
    for a, b in edges(porch):
        f = Frame(a, b)
        n = 3 if f.length > 15 else 1
        if n == 3 and f.w[1] > -0.5:
            continue
        bay = f.length / n
        for i in range(n + 1):
            u = min(max(bay * i, 0.95), f.length - 0.95)
            p.box(f, u - 0.95, u + 0.95, 62, P2, -1.7, 0, m, "tu")
        p.box(f, 0, f.length, QY + 10.8, P1, -1.7, 0, m, "t")
    p.prism(porch, P1 - 0.6, P1 + 0.7, m, m, m)
    p.prism(porch, P2, P3 + 1.4, m, m, m)
    p.prism(oriented(P_CORNER), 62, QY + 32.2, m, m)
    slope_roof(p, oriented(P_ROOF), QY + 32.2, 5.6, 5.2, m)
    p.prism(oriented(P_WING), 62, P_TOP + 1.0, m, m)
    p.prism(footprint("post_office", 1032688849), 62, QY + 14, m, m)
    return p


# ------------------------------------------------------------ Conservatory

CY = 69.0
C_FRONT = [(-39.3, -445.7), (-1.9, -423.0), (17.2, -454.4), (-20.1, -477.1)]
C_REAR = [(-1.9, -423.0), (-4.0, -419.5), (57.1, -382.3), (74.7, -411.2), (72.9, -415.7), (57.6, -431.8),
          (45.5, -412.0), (28.0, -422.7), (40.0, -442.5), (17.2, -454.4)]


def conservatory(lod):
    p = Part(f"conservatory_lod{lod}", lod, 53)
    fine = lod == 0
    ring = oriented(C_FRONT)
    base, order, top = CY + 7.4, CY + 16.8, CY + 19.4
    for a, b in edges(ring):
        f = Frame(a, b)
        low = lowest(a, b)
        # Only the two fronts facing the square carry the giant order.
        if f.w[1] > 0:
            elevation(p, a, b, low, top, LIGHT, 4.2, 1.7, CY + 2, 4.0, 2.3)
            continue
        L, end = f.length, 0.7
        n = round((L - 2 * end) / 3.5)
        if lod == 2:
            p.wall(a, b, low, base, LIGHT, MASONRY, (0, n), (0, 1), 1)
        else:
            m = n // 2
            for i in range(m):
                u0, u1 = L * i / m, L * (i + 1) / m
                c = (u0 + u1) / 2
                p.arch(f, u0, u1, low, base, c - 1.6, c + 1.6, CY + 3.9, LIGHT, 0.9, LIGHT, WINDOWS, 12, base=max(low, CY - 0.4))
        depth = 2.6 if lod < 2 else 1.2
        # The loggias of both fronts meet behind the corner column.
        meets = [any(corner in e and Frame(*e).w[1] <= 0 for e in edges(ring) if e != (a, b)) for corner in (a, b)]
        u0, u1 = (depth if meets[0] else end), L - (depth if meets[1] else end)
        g = Frame(f.plan(u0, -depth), f.plan(u1, -depth))
        p.openings(g, 0, g.length, base, order, cells(0, g.length, n, 1.7),
                   [(base + 0.6, base + 3.6), (base + 5.2, base + 7.6)], LOGGIA, 0.35)
        o0, o1 = (0 if meets[0] else end), L - (0 if meets[1] else end)
        p.face([f(o0, base, 0), f(o1, base, 0), f(u1, base, -depth), f(u0, base, -depth)], PAVING)
        p.face([f(u0, order, -depth), f(u1, order, -depth), f(o1, order, 0), f(o0, order, 0)], LIGHT)
        if not meets[0]:
            p.face([f(end, base, 0), f(end, base, -depth), f(end, order, -depth), f(end, order, 0)], LIGHT)
            p.wall(f.plan(0), f.plan(end), base, order, LIGHT)
        if not meets[1]:
            p.face([f(L - end, order, 0), f(L - end, order, -depth), f(L - end, base, -depth), f(L - end, base, 0)], LIGHT)
            p.wall(f.plan(L - end), f.plan(L), base, order, LIGHT)
        for i in range(n + 1):
            # Both fronts share one corner column.
            if i == n and meets[1]:
                continue
            x, z = f.plan(end + (L - 2 * end) * i / n, -0.7)
            column(p, x, z, base, order, 0.62, LIGHT, n=14)
        if fine:
            line = [f.plan(end, -0.25), f.plan(L - end, -0.25)]
            railing(p, line, base, 1.0, 0.9, CONCRETE)
        p.wall(a, b, order, top, LIGHT)
        if lod < 2:
            p.sweep([a, b], order + 0.7, [(0, 0), (0.25, 0), (0.25, 0.25), (0, 0.3)], LIGHT, closed=False)
    if lod < 2:
        p.sweep(ring, base - 0.5, [(0, 0), (0.45, 0.1), (0.45, 0.45), (0, 0.55)], LIGHT)
    cornice(p, ring, top - 0.2, 1.3, 1.2, LIGHT)
    dentils(p, ring, top - 0.6, 0.95, 0.4, 0.6, LIGHT)
    roof = top + 1.0
    p.cap(ring, roof, ROOF)
    if lod < 2:
        # Attic balustrade between solid piers.
        for a, b in edges(offset(ring, -0.2)):
            f = Frame(a, b)
            n = max(1, round(f.length / 5))
            p.box(f, 0, f.length, roof + 1.25, roof + 1.5, -0.45, 0, LIGHT)
            for i in range(n + 1):
                u = min(max(f.length * i / n, 0.45), f.length - 0.45)
                p.box(f, u - 0.45, u + 0.45, roof, roof + 1.6, -0.5, 0.05, LIGHT, "u")
            if fine:
                m = round(f.length / 0.75)
                for i in range(m):
                    x, z = f.plan(f.length * (i + 0.5) / m, -0.22)
                    p.lathe(x, z, [(0.12, roof), (0.2, roof + 0.45), (0.1, roof + 1.25)], 5, LIGHT)
    slope_roof(p, offset(ring, -3), roof, 7, 2.4, METAL)
    # Plainer rear range around the courtyard.
    rear = oriented(C_REAR)
    for a, b in edges(rear):
        if {a, b} == {C_REAR[0], C_REAR[-1]}:
            continue
        elevation(p, a, b, lowest(a, b), CY + 15, LIGHT, 3.6, 1.6, CY + 4.4, 3.9, 2.3)
    cornice(p, rear, CY + 15.0, 0.7, 0.8, LIGHT)
    p.cap(rear, CY + 15.8, METAL)
    return p


def conservatory_collider():
    p = Part("conservatory_collider", 2)
    m = CONCRETE
    p.prism(oriented(C_FRONT), 62, CY + 20.4, m, m)
    slope_roof(p, offset(oriented(C_FRONT), -3), CY + 20.4, 7, 2.4, m)
    p.prism(oriented(C_REAR), 62, CY + 15.8, m, m)
    return p


# --------------------------------------------- Northern semicircle of Maidan

# way: street datum, height, street sides that get the arcaded crown pavilion
NORTH = {
    36889095: (71.5, 23.0), 36889094: (72.5, 20.0), 114586730: (73.0, 23.5), 38922497: (71.5, 24.0),
    30643032: (68.5, 22.0), 36917678: (69.0, 24.5), 36917680: (71.0, 22.0), 36917679: (70.0, 18.0),
}
# Pavilions on the corners towards the square: way of the host, plan, extra height.
CROWNS = {
    36889095: [(-233.7, -639.9), (-239.6, -656.1), (-251.6, -651.8), (-246.6, -637.8), (-243.5, -632.0)],
    114586730: [(-236.9, -696.3), (-248.3, -700.8), (-253.4, -688.0), (-240.8, -678.9)],
    38922497: [(-232.6, -713.2), (-246.9, -718.9), (-243.4, -726.2), (-229.6, -717.3)],
    30643032: [(-205.2, -739.3), (-197.9, -724.4), (-191.8, -727.1), (-199.1, -742.2)],
    36917678: [(-141.4, -711.9), (-156.6, -722.3), (-149.6, -733.1), (-134.1, -722.5)],
}


def postwar(p, ring, y0, height, front, shared=()):
    """Khreshchatyk style block: arched ground floor, bay stacks, quoins and cornice."""
    top = y0 + height
    for a, b in edges(ring):
        if (a, b) in shared:
            continue
        f = Frame(a, b)
        low = lowest(a, b)
        if f.length < 5 or not front(f):
            elevation(p, a, b, low, top, PLASTER, 4.0, 1.6, y0 + 5.8, 3.3, 2.0)
            continue
        n = max(1, round(f.length / 4.6))
        bay = f.length / n
        if p.lod == 2:
            p.wall(a, b, low, y0 + 5.0, SHADE, MASONRY, (0, n), (0, 1), 1)
        else:
            for i in range(n):
                c = bay * (i + 0.5)
                p.arch(f, bay * i, bay * (i + 1), low, y0 + 5.0, c - 1.35, c + 1.35, y0 + 2.9, SHADE, 0.6, SHADE, WINDOWS, 8,
                       base=max(low, y0 + 0.2))
        rows = [(y0 + 6.0 + 3.25 * i, y0 + 8.0 + 3.25 * i) for i in range(int((height - 7.2) / 3.25))]
        p.openings(f, 0, f.length, y0 + 5.0, top, cells(0, f.length, n, 1.75), rows, WARM, 0.3,
                   sill=LIGHT if p.lod == 0 else None)
        if p.lod == 2:
            continue
        for u in (0.5, f.length - 0.5):
            p.box(f, u - 0.5, u + 0.5, y0 + 5.0, top - 1, 0, 0.25, LIGHT, "bu")
        if p.lod == 0:
            for i in range(n):
                c = bay * (i + 0.5)
                for k in range(len(rows)):
                    if (i + k) % 2 == 0 and n > 1:
                        balcony(p, f, c, 2.6, rows[k][0] - 0.1, slab=LIGHT)
                    p.box(f, c - 1.15, c + 1.15, rows[k][1] + 0.1, rows[k][1] + 0.35, 0, 0.22, LIGHT, "bu")
    if p.lod < 2:
        p.sweep(ring, y0 + 4.9, [(0, 0), (0.4, 0.1), (0.4, 0.45), (0, 0.6)], LIGHT)
    cornice(p, ring, top, 1.0, 1.1, LIGHT)
    dentils(p, ring, top - 0.4, 1.0, 0.4, 0.5, LIGHT)
    p.cap(ring, top + 1.1, ROOF)


def surrounding_buildings(lod):
    p = Part(f"surrounding_buildings_lod{lod}", lod, 67)
    square = (-150.0, -660.0)
    faces_square = lambda f: ((square[0] - f.plan(f.length / 2)[0]) * f.w[0]
                              + (square[1] - f.plan(f.length / 2)[1]) * f.w[1]) > 12
    for way, (y0, height) in NORTH.items():
        postwar(p, footprint("maidan_north", way), y0, height, faces_square)
        if way not in CROWNS:
            continue
        # Open arcaded loggia storey that gives these corners their silhouette.
        crown = offset(oriented(CROWNS[way]), -0.5)
        y = y0 + height + 1.1
        p.prism(crown, y, y + 3.4, WARM, width=3.4, floors=1, style=MASONRY)
        for a, b in edges(crown):
            f = Frame(a, b)
            n = max(1, round(f.length / 3.2))
            bay = f.length / n
            for i in range(n):
                c = bay * (i + 0.5)
                if lod == 2:
                    p.wall(f.plan(bay * i), f.plan(bay * (i + 1)), y + 3.4, y + 8.2, WARM, MASONRY)
                else:
                    p.arch(f, bay * i, bay * (i + 1), y + 3.4, y + 8.2, c - 0.95, c + 0.95, y + 6.2, WARM, 1.2, WARM,
                           "landmark_screen", 8, base=y + 4.2)
        cornice(p, crown, y + 8.2, 0.9, 1.0, LIGHT)
        dentils(p, crown, y + 7.8, 0.9, 0.4, 0.45, LIGHT)
        p.cap(crown, y + 9.2, ROOF)
        if lod < 2:
            for x, z in offset(crown, -0.5):
                p.lathe(x, z, [(0.5, y + 9.2), (0.5, y + 10.2), (0.25, y + 10.6), (0.45, y + 11.2), (0, y + 12)],
                        6 if lod == 0 else 4, LIGHT)
        if way == 30643032 and lod < 2:
            f = Frame(*max(edges(crown), key=lambda e: Frame(*e).w[1]))
            p.text("КОЗАЦЬКИЙ", f, f.length / 2, y + 9.25, 1.1, YELLOW, 0.2, 0.2)
    return p


def surrounding_collider():
    p = Part("surrounding_buildings_collider", 2)
    m = CONCRETE
    for way, (y0, height) in NORTH.items():
        p.prism(footprint("maidan_north", way), 62, y0 + height + 1.1, m, m)
        if way in CROWNS:
            y = y0 + height + 1.1
            p.prism(offset(oriented(CROWNS[way]), -0.5), y, y + 9.2, m, m)
    return p


# ------------------------------------------------------------ Public space

ARC = (30.3, -504.1)
ARC_IN, ARC_OUT, ARC_DECK = 37.4, 49.3, 45.6
ARC_LOW, ARC_TOP = 72.9, 80.2
DOME = (78.0, -464.3)
GATE = Frame((-152.7, -661.04), (-144.06, -668.98))


def on_arc(radius, t):
    angle = math.radians(-7.5 + 93.8 * t)
    return ARC[0] + radius * math.cos(angle), ARC[1] + radius * math.sin(angle)


def globus(p):
    """Curved shopping arcade: a sloping glass wall under a landable terrace."""
    n = [24, 12, 6][p.lod]
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        a, b = on_arc(ARC_IN, t0), on_arc(ARC_IN, t1)
        c, d = on_arc(ARC_DECK, t0), on_arc(ARC_DECK, t1)
        e, g = on_arc(ARC_OUT, t0), on_arc(ARC_OUT, t1)
        p.wall(a, b, lowest(a, b), ARC_LOW, GRANITE)
        k = 64 / n
        p.face([(a[0], ARC_LOW, a[1]), (b[0], ARC_LOW, b[1]), (d[0], ARC_TOP, d[1]), (c[0], ARC_TOP, c[1])], GLAZE, GLASS,
               [(i * k, 0), ((i + 1) * k, 0), ((i + 1) * k, 5), (i * k, 5)], 5)
        p.face([(c[0], ARC_TOP, c[1]), (d[0], ARC_TOP, d[1]), (g[0], ARC_TOP, g[1]), (e[0], ARC_TOP, e[1])], PAVING)
        p.wall(g, e, lowest(e, g), ARC_TOP, SHADE)
        if p.lod < 2:
            p.beam((a[0], ARC_LOW + 0.1, a[1]), (c[0], ARC_TOP + 0.1, c[1]), 0.28, METAL)
            p.beam((c[0], ARC_TOP, c[1]), (d[0], ARC_TOP, d[1]), 0.4, METAL)
    for t, flip in ((0, 1), (1, -1)):
        a, c, e = on_arc(ARC_IN, t), on_arc(ARC_DECK, t), on_arc(ARC_OUT, t)
        low = lowest(a, e)
        ring = [(a[0], low, a[1]), (e[0], low, e[1]), (e[0], ARC_TOP, e[1]), (c[0], ARC_TOP, c[1]), (a[0], ARC_LOW, a[1])]
        p.face(ring if flip > 0 else ring[::-1], SHADE)
    if p.lod == 0:
        railing(p, [on_arc(ARC_OUT - 0.3, i / 24) for i in range(25)], ARC_TOP, 1.1, 2.6)
        railing(p, [on_arc(ARC_DECK + 0.4, i / 24) for i in range(25)], ARC_TOP, 1.1, 2.6)
        for i in range(24):
            for h in (0.33, 0.66):
                r = ARC_IN + (ARC_DECK - ARC_IN) * h
                y = ARC_LOW + (ARC_TOP - ARC_LOW) * h + 0.06
                a, b = on_arc(r, i / 24), on_arc(r, (i + 1) / 24)
                p.beam((a[0], y, a[1]), (b[0], y, b[1]), 0.12, METAL)
    if p.lod < 2:
        a, b = on_arc(ARC_IN - 0.2, 0.74), on_arc(ARC_IN - 0.2, 0.86)
        p.text("GLOBUS", Frame(a, b), dist(a, b) / 2, ARC_LOW + 1.2, 1.6, BLUE, 0.3, 0)


def glass_dome(p, x, z, r, y, rise, ribs):
    """Faceted glass cap on a stone ring."""
    n = [ribs, max(8, ribs // 2), 8][p.lod]
    m = [5, 3, 2][p.lod]
    p.lathe(x, z, [(r + 0.7, y - 5), (r + 0.7, y), (r, y + 0.05)], n, CONCRETE, False)
    arc = [(r * math.cos(math.pi / 2 * i / m), y + rise * math.sin(math.pi / 2 * i / m)) for i in range(m + 1)]
    arc[-1] = (0, y + rise)
    p.lathe(x, z, arc, n, GLAZE, False)
    if p.lod == 0:
        for i in range(n):
            a = 2 * math.pi * i / n
            at = lambda q: (x + (q[0] + 0.05) * math.cos(a), q[1] + 0.05, z - (q[0] + 0.05) * math.sin(a))
            for q0, q1 in zip(arc[:-1], arc[1:-1]):
                p.beam(at(q0), at(q1), 0.12, METAL, 3)
        for q in arc[1:-1]:
            for i in range(n):
                a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
                p.beam((x + q[0] * math.cos(a), q[1] + 0.05, z - q[0] * math.sin(a)),
                       (x + q[0] * math.cos(b), q[1] + 0.05, z - q[0] * math.sin(b)), 0.1, METAL, 3)


def lyadski_gate(p):
    """Reconstructed city gate with the archangel Michael on top."""
    f = GATE
    L, depth = f.length, 5.5
    y = min(ground(*f.plan(u, w)) for u in (0, L) for w in (0, -depth)) - 0.2
    base = 64.6
    back = Frame(f.plan(L, -depth), f.plan(0, -depth))
    for g, d in ((f, depth), (back, 0.0)):
        p.arch(g, 0, L, y, base + 7.2, L / 2 - 2.2, L / 2 + 2.2, base + 3.4, TILE, d, PLASTER, None, 14, base=y)
        if p.lod < 2:
            # Plastered archivolt and corner strips over the brick.
            k = 14 if p.lod == 0 else 7
            arc = [(L / 2 - 2.6 * math.cos(math.pi * i / k), base + 3.4 + 2.6 * math.sin(math.pi * i / k), 0.05)
                   for i in range(k + 1)]
            for a, b in zip([(L / 2 - 2.6, y, 0.05), *arc], [*arc, (L / 2 + 2.6, y, 0.05)]):
                p.beam(g(*a), g(*b), 0.75, PLASTER)
            for u in (0, L - 0.7):
                p.box(g, u, u + 0.7, y, base + 7.2, 0, 0.15, PLASTER, "bu")
        # Baroque gable.
        s = [(0.3, 0), (0.6, 1.1), (1.6, 1.4), (2.3, 2.2), (3.2, 2.5), (3.7, 3.5), (4.6, 3.8)]
        shape = [(u, base + 7.9 + h, -0.9) for u, h in s] + [(L - u, base + 7.9 + h, -0.9) for u, h in s[::-1]]
        p.face([g(*q) for q in shape[::-1]], PLASTER)
        for a, b in zip(shape, shape[1:]):
            p.face([g(a[0], a[1], -0.9), g(b[0], b[1], -0.9), g(b[0], b[1], -depth / 2), g(a[0], a[1], -depth / 2)], LIGHT)
    for u, flip in ((0, 1), (L, -1)):
        side = [f(u, y, 0), f(u, y, -depth), f(u, base + 7.2, -depth), f(u, base + 7.2, 0)]
        p.face(side[::-1] if flip > 0 else side, TILE)
    ring = oriented([f.plan(0, 0), f.plan(L, 0), f.plan(L, -depth), f.plan(0, -depth)])
    cornice(p, ring, base + 7.0, 0.5, 0.9, LIGHT)
    p.cap(ring, base + 7.9, ROOF)
    if p.lod == 2:
        return
    fine = p.lod == 0
    c = Frame(f.plan(L / 2, -depth / 2), f.plan(L / 2 + 1, -depth / 2))
    Y = base + 11.7
    p.lathe(*c.plan(0), [(1.2, Y), (1.1, Y + 0.5), (0.7, Y + 0.7), (0, Y + 0.8)], 12 if fine else 6, STEEL)
    k = 12 if fine else 5
    body(p, c, [(-0.25, Y + 0.6, 0, 0.2, 0.25), (-0.22, Y + 1.7, 0, 0.3, 0.3), (0, Y + 2.2, 0, 0.6, 0.42), (0, Y + 2.9, 0, 0.42, 0.34),
                (0, Y + 3.7, 0, 0.55, 0.38), (0, Y + 4.05, 0, 0.17, 0.17)], k, STEEL)
    p.beam(c(0.3, Y + 0.7, 0.1), c(0.22, Y + 2.2, 0), 0.4, STEEL, 6)
    body(p, c, [(0, Y + 4.0, 0, 0.15, 0.15), (0, Y + 4.25, 0, 0.3, 0.3), (0, Y + 4.55, 0, 0.26, 0.26), (0, Y + 4.7, 0, 0.1, 0.1)], k, GOLD)
    for e in (-1, 1):
        wing = [(e * 0.2, Y + 3.7, -0.3), (e * 0.9, Y + 4.9, -0.4), (e * 1.9, Y + 6.2, -0.5), (e * 2.0, Y + 5.0, -0.5),
                (e * 1.75, Y + 3.9, -0.45), (e * 1.3, Y + 3.0, -0.4), (e * 0.7, Y + 2.4, -0.35)]
        sheet(p, c, wing[::-1] if e > 0 else wing, GOLD, 0.1)
    p.beam(c(0.55, Y + 3.5, 0.1), c(1.0, Y + 2.8, 0.7), 0.22, STEEL)
    p.beam(c(1.0, Y + 2.6, 0.7), c(1.15, Y + 4.8, 0.9), 0.1, GOLD)
    q = c.plan(-0.75, 0.35)
    shield = [(-0.75 + 0.55 * math.cos(math.pi * i / 6), Y + 2.9 + 0.7 * math.sin(math.pi * i / 6), 0.45) for i in range(12)]
    sheet(p, c, shield, GOLD, 0.08)
    for u in (0.6, L - 0.6):
        x, z = f.plan(u, -depth / 2)
        p.lathe(x, z, [(0.35, base + 7.9), (0.35, base + 9), (0.1, base + 9.3), (0.1, base + 9.9), (0.35, base + 10.2), (0, base + 10.6)],
                8 if fine else 4, GOLD)


def lamp(p, x, z, globes=5):
    y = ground(x, z)
    if p.lod == 2:
        return
    if p.lod == 1:
        p.beam((x, y, z), (x, y + 4.6, z), 0.2, STEEL, 3)
        p.lathe(x, z, [(0, y + 4.4), (0.55, y + 4.9), (0, y + 5.4)], 4, LAMP)
        return
    p.lathe(x, z, [(0.34, y - 0.3), (0.34, y + 0.5), (0.16, y + 0.9), (0.09, y + 4.4), (0, y + 4.6)], 6, STEEL)
    for i in range(globes):
        a = 2 * math.pi * i / max(1, globes - 1)
        r, h = (0, 5.1) if i == globes - 1 else (0.75, 4.4)
        gx, gz = x + r * math.cos(a), z + r * math.sin(a)
        if r:
            p.beam((x, y + 3.9, z), (gx, y + h - 0.2, gz), 0.06, STEEL, 3)
        p.lathe(gx, gz, [(0, y + h - 0.27), (0.24, y + h - 0.12), (0.24, y + h + 0.12), (0, y + h + 0.27)], 6, LAMP)


def spruce(p, x, z, h):
    if p.lod == 2:
        return
    y = ground(x, z)
    r = h * 0.24
    if p.lod == 1:
        p.lathe(x, z, [(r, y + h * 0.1), (0, y + h)], 5, SPRUCE, False)
        return
    p.lathe(x, z, [(h * 0.025, y - 0.3), (h * 0.025, y + h * 0.2)], 5, STEEL)
    for i in range(4):
        base, tip = y + h * (0.1 + 0.2 * i), y + h * (0.46 + 0.18 * i)
        k = r * (1 - 0.22 * i)
        p.lathe(x, z, [(k * 0.35, base + h * 0.03), (k, base), (0, tip)], 7, SPRUCE, False)


def along(a, b, step):
    n = max(1, round(dist(a, b) / step))
    return [lerp(a, b, (i + 0.5) / n) for i in range(n)]


def inside(point, ring):
    x, z = point
    return sum((a[1] > z) != (b[1] > z) and x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0]
               for a, b in edges(list(ring))) % 2 == 1


def rings(group):
    return [[oriented([tuple(q) for q in ring]) for ring in way] for way in FOOTPRINTS[group].values()]


def center(ring):
    return sum(q[0] for q in ring) / len(ring), sum(q[1] for q in ring) / len(ring)


def span(ring):
    return max(dist(a, b) for a in ring for b in ring)


def lawns():
    """Holes in the mapped paving that are planted beds, not fountains or buildings."""
    taken = [center(way[0]) for way in rings("fountains")] + [(27, -506), (-167, -666), (-147, -663), (-85, -596), (-51, -475)]
    for way in rings("paving"):
        for hole in way[1:]:
            c = center(hole)
            if span(hole) > 13 and all(dist(c, t) > 6 or span(hole) > 40 for t in taken):
                yield hole


def founders(p, x, z, y):
    """Founders of Kyiv: three siblings and Lybid on a boat."""
    f = Frame((x, z), (x + 0.6, z + 0.8))
    k = 10 if p.lod == 0 else 5
    p.lathe(x, z, [(2.6, y - 3), (2.2, y + 0.9), (0, y + 0.9)], k, GRANITE, False)
    body(p, f, [(0, y + 0.9, 0, 2.2, 0.5), (0, y + 1.5, 0, 3.4, 0.9), (0, y + 1.9, 0, 3.7, 0.95)], k, BRONZE)
    for u, h in ((-2.0, 2.0), (-0.6, 2.4), (0.7, 2.3), (2.3, 2.2)):
        body(p, f, [(u, y + 1.8, 0, 0.42, 0.36), (u, y + 1.8 + h * 0.5, 0, 0.3, 0.26), (u, y + 1.8 + h * 0.8, 0, 0.42, 0.28),
                    (u, y + 1.8 + h * 0.86, 0, 0.12, 0.12), (u, y + 1.8 + h, 0, 0.2, 0.2), (u, y + 2 + h, 0, 0.08, 0.08)], k, BRONZE)
    for e in (-1, 1):
        p.beam(f(2.5, y + 3.7, e * 0.2), f(3.1, y + 4.6, e * 1.1), 0.16, BRONZE, 4)
    p.beam(f(-1.5, y + 1.8, 0.4), f(-1.4, y + 5.2, 0.4), 0.1, BRONZE, 4)


def bridge_line():
    ring = [tuple(q) for q in FOOTPRINTS["bridge"]["1458912162"][0]]
    return lerp(ring[0], ring[2], 0.5), lerp(ring[3], ring[5], 0.5)


BRIDGE_Y = 83.6


def bridge(p, solid=False):
    """White steel footbridge from the hotel terrace drum to the slope across the street."""
    a, b = bridge_line()
    f = Frame(a, b)
    L = f.length
    y = BRIDGE_Y
    p.box(f, -3, L + 1.5, y - 0.5, y, -1.6, 1.6, PAVING if not solid else CONCRETE, "")
    p.box(f, L - 1, L + 5, ground(*b) - 2, y, -2.4, 2.4, SHADE, "u")
    x, z = 102.6, -495.0
    p.lathe(x, z, [(5.4, ground(x, z) - 2), (5.4, y), (0, y)], [24, 12, 8][p.lod], SHADE, False)
    if solid:
        return
    p.lathe(x, z, [(2.6, y), (0, y + 8.5)], [16, 8, 6][p.lod], GLAZE, False)
    if p.lod == 2:
        return
    n = 18 if p.lod == 0 else 8
    for w in (-1.5, 1.5):
        low = [(L * i / n, y - 0.6 - 3.6 * (2 * i / n - 1) ** 2, w) for i in range(n + 1)]
        for i, (q0, q1) in enumerate(zip(low, low[1:])):
            p.beam(f(*q0), f(*q1), 0.32, LIGHT)
            p.beam(f(q1[0], y - 0.5, w), f(*q1), 0.14, LIGHT)
            if p.lod == 0:
                p.beam(f(q0[0], y - 0.5, w), f(*q1), 0.1, LIGHT)
        p.box(f, -3, L + 1.5, y - 0.7, y - 0.4, w - 0.12, w + 0.12, LIGHT, "t")
        railing(p, [f.plan(-1, w), f.plan(L + 1, w)], y, 1.15, 2, LIGHT)
    if p.lod == 0:
        railing(p, circle(x, z, 5.1, 16)[2:], y, 1.1, 2)


def cafe(p, solid=False):
    """Low stone cafe pavilion and round stair at the northern end of the arc."""
    shell = footprint("maidan_square", 402895409)
    for a, b in edges(shell):
        low = lowest(a, b)
        p.wall(a, b, low, 80.6, SHADE)
        f = Frame(a, b)
        if f.length > 8 and p.lod < 2 and not solid:
            p.box(f, 1, f.length - 1, 76.8, 79.4, 0, 0.12, DARK, "b")
            p.box(f, 0.6, f.length - 0.6, 79.4, 80.3, 0, 0.5, LAWN, "b")
    p.cap(shell, 80.6, PAVING)


def maidan_square(lod):
    p = Part(f"maidan_square_lod{lod}", lod, 3)
    fine = lod == 0
    lift = [0.1, 0.14, 0.4][lod]
    for way in rings("paving"):
        if lod == 2:
            drape(p, way[0], lift, PAVING)
        else:
            planter(p, way[0], lift, GRANITE, PAVING)
    beds = list(lawns())
    for bed in beds:
        if lod == 2:
            drape(p, bed, 0.75, LAWN)
        else:
            planter(p, bed, 0.55, GRANITE, LAWN)
    for way in rings("fountains"):
        ring = way[0]
        if lod == 2:
            continue
        y = max(ground(*q) for q in ring) + 0.55
        for a, b in edges(ring):
            p.wall(a, b, lowest(a, b), y, GRANITE)
        rim = offset(ring, -0.45)
        for (a, b), (c, d) in zip(edges(ring), edges(rim)):
            p.face([(a[0], y, a[1]), (b[0], y, b[1]), (d[0], y, d[1]), (c[0], y, c[1])], GRANITE)
            p.wall(d, c, y - 0.25, y, GRANITE)
        p.cap(rim, y - 0.2, WATER)
        if fine:
            c = center(ring)
            p.lathe(*c, [(0.5, y - 0.2), (0.16, y + 1.2), (0.1, y + 2.4), (0, y + 3)], 7, LIGHT)
    globus(p)
    cafe(p)
    bridge(p)
    glass_dome(p, *DOME, 9.6, 75.4, 5.2, 28)
    glass_dome(p, -167.3, -666.6, 13.2, 68.0, 7.6, 32)
    glass_dome(p, -85.3, -596.0, 2.5, 66.2, 1.6, 12)
    # Long curved skylight in its oval bed.
    sky = footprint("maidan_square", 667916665)
    f = Frame(*max(edges(sky), key=lambda e: dist(*e)))
    width = 7.3
    y = max(ground(*q) for q in sky) + 0.8
    n = [8, 4, 2][lod]
    arc = [(0.0 - width * i / n, y + 1.7 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    m = 20 if fine else 4
    for (w0, y0), (w1, y1) in zip(arc, arc[1:]):
        p.face([f(0, y0, w0), f(f.length, y0, w0), f(f.length, y1, w1), f(0, y1, w1)], GLAZE)
        if fine:
            for i in range(m + 1):
                u = f.length * i / m
                p.beam(f(u, y0 + 0.04, w0), f(u, y1 + 0.04, w1), 0.12, METAL, 3)
    for a, b in edges(sky):
        p.wall(a, b, lowest(a, b), y, CONCRETE)
    for u, flip in ((0, 1), (f.length, -1)):
        end = [f(u, h, w) for w, h in arc]
        p.face(end if flip > 0 else end[::-1], GLAZE)
    # Glass pavilion next to the hotel drive.
    small = footprint("maidan_square", 171501735)
    p.prism(small, lowest(*small), 76.5, GLAZE, width=1.6, floors=1, style=GLASS)
    p.sweep(small, 76.5, [(0.4, 0), (-3.4, 2.2)], GLAZE)
    p.cap(offset(small, -3.3), 78.6, METAL)
    lyadski_gate(p)
    # Globe column marking distances from Kyiv.
    x, z = -111.0, -569.0
    y = ground(x, z)
    k = [16, 8, 5][lod]
    p.lathe(x, z, [(1.5, y - 1), (1.5, y + 0.8), (1.0, y + 1.0), (1.0, y + 2.2), (0, y + 2.2)], k, GRANITE, False)
    column(p, x, z, y + 2.2, y + 9.0, 0.5, LIGHT, n=14)
    ball = [(1.35 * math.cos(t), y + 10.5 + 1.35 * math.sin(t)) for t in (math.pi * (i / 8 - 0.5) for i in range(9))]
    p.lathe(x, z, [(0, y + 9.15), *ball[1:-1], (0, y + 11.85)], k, "landmark_glass_blue")
    if fine:
        p.lathe(x, z, [(1.36, y + 10.4), (1.42, y + 10.5), (1.36, y + 10.6)], 16, GOLD)
        for i in range(5):
            t = 2 * math.pi * i / 5
            p.lathe(x + 1.2 * math.cos(t), z + 1.2 * math.sin(t), [(0.2, y + 10.9), (0.55, y + 11.2), (0.1, y + 11.4)], 5, GOLD)
    # National flag beside the monument.
    x, z = 20.0, -549.0
    y = ground(x, z)
    p.lathe(x, z, [(0.28, y - 0.5), (0.12, y + 32), (0, y + 32.2)], 8 if fine else 4, LIGHT)
    flag(p, x, z, y + 27.4, 4.4, Frame((0, 0), (0.75, 0.66)), 7)
    founders(p, 4.0, -554.4, 65.8) if lod < 2 else None
    # Lamps follow the promenade edges, spruces screen the post office and conservatory.
    for a, b, step in (((-100, -497), (-37, -572), 13), ((-20, -580), (62, -537), 14), ((-14, -474), (12, -466), 13),
                       ((-88, -561), (-158, -621), 14), ((-72, -603), (-134, -657), 14), ((-3, -530), (2, -485), 15)):
        for x, z in along(a, b, step):
            lamp(p, x, z)
    trees = along((-127, -583), (-166, -617), 5.6) + along((-122, -590), (-152, -615), 7)
    trees += along((-98, -479), (-60, -459), 6) + along((-88, -500), (-60, -512), 7)
    for i, (x, z) in enumerate(trees):
        if any(inside((x, z), bed) for bed in beds):
            spruce(p, x + 0.6 * math.sin(i * 2.4), z + 0.6 * math.cos(i * 1.7), 6.5 + 2.5 * ((i * 7) % 5) / 4)
    if fine:
        for a, b, step in (((-84, -508), (-44, -556), 9), ((-90, -575), (-142, -619), 11)):
            f = Frame(a, b)
            for u in range(3, int(f.length) - 3, step):
                y = ground(*f.plan(u + 1, 0)) + 0.1
                p.box(f, u, u + 2.2, y + 0.42, y + 0.52, -0.25, 0.25, TILE)
                for v in (0.2, 1.8):
                    p.box(f, u + v, u + v + 0.2, y, y + 0.42, -0.22, 0.22, GRANITE, "tu")
    return p


def maidan_square_collider():
    p = Part("maidan_square_collider", 2)
    m = CONCRETE
    for way in rings("paving"):
        planter(p, way[0], 0.1, m, m, 40)
    for bed in lawns():
        planter(p, bed, 0.55, m, m, 12)
    globus(p)
    cafe(p, True)
    bridge(p, True)
    for x, z, r, y, h in ((*DOME, 9.6, 75.4, 5.2), (-167.3, -666.6, 13.2, 68.0, 7.6), (-85.3, -596.0, 2.5, 66.2, 1.6)):
        p.lathe(x, z, [(r + 0.6, y - 5), (r + 0.6, y), (r * 0.72, y + h * 0.7), (0, y + h)], 14, m, False)
    sky = footprint("maidan_square", 667916665)
    y = max(ground(*q) for q in sky) + 0.8
    p.prism(sky, 60, y, m)
    p.sweep(sky, y, [(0, 0), (-3, 1.6)], m)
    p.cap(offset(sky, -3), y + 1.6, m)
    p.prism(footprint("maidan_square", 171501735), 70, 77.4, m, m)
    L = GATE.length
    for u0, u1 in ((0, L / 2 - 2.2), (L / 2 + 2.2, L)):
        p.box(GATE, u0, u1, 62, 72.5, -5.5, 0, m, "u")
    p.box(GATE, L / 2 - 2.2, L / 2 + 2.2, 69.6, 72.5, -5.5, 0, m, "lr")
    p.box(GATE, 2, L - 2, 72.5, 75.8, -4.4, -1.1, m, "u")
    x, z = -111.0, -569.0
    p.prism(circle(x, z, 0.9, 6), 62, ground(x, z) + 11.6, m, m)
    p.prism(circle(4.0, -554.4, 2.4, 8), 62, 70.0, m, m)
    return p


MODELS = {
    "hotel_ukraine": (hotel_ukraine, hotel_collider),
    "independence_monument": (monument, monument_collider),
    "trade_unions": (trade_unions, trade_unions_collider),
    "post_office": (post_office, post_office_collider),
    "conservatory": (conservatory, conservatory_collider),
    "surrounding_buildings": (surrounding_buildings, surrounding_collider),
    "maidan_square": (maidan_square, maidan_square_collider),
}
