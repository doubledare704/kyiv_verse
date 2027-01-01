"""Khreshchatyk between Prorizna and Khmelnytskoho streets: banks, City Hall, TSUM, metro, houses 21-25."""

import math

import druzhba as hill
from kit import MASONRY, PALETTE, WINDOW, GLASS, Frame, Part, cells, dentils, dist, edges, elevation, ground, \
    lerp, offset, oriented, railing
from khreshchatyk_kit import (AWNING_GREEN, BLACK, CERAMIC, CREAM, GLASS_PANE, LIT, pilasters, plan, shopfront,
                              solid)
from maidan import balcony, cornice, flag, lowest, slope_roof

PALETTE.update(landmark_paint_kh_granite="846a5e", landmark_paint_kh_basalt="6a5d58", landmark_paint_kh_tsum="8c6351",
               landmark_paint_kh_oak="a8743a", landmark_paint_kh_brick="86503f", landmark_paint_kh_portal="ab9a90")
GRANITE, BASALT, TSUM_STONE, OAK, BRICK, PORTAL = (
    f"landmark_paint_kh_{n}" for n in ("granite", "basalt", "tsum", "oak", "brick", "portal"))
TRIM, DARK = CREAM, "landmark_granite"
FLOODLIT = "landmark_stone_warm"
ROOF, METAL, TINT = "landmark_roof", "landmark_metal", "landmark_glass_dark"
YELLOW, SOLID = "landmark_signage", "landmark_concrete"


# ------------------------------------------------------------ Shared pieces

def quad(p, f, u0, u1, y0, y1, mat, w=0.0, **kw):
    p.face([f(u0, y0, w), f(u1, y0, w), f(u1, y1, w), f(u0, y1, w)], mat, **kw)


def pane(p, f, u0, u1, y0, y1, w, nu=1, nv=1, mat=GLASS_PANE, style=WINDOW):
    e = 0.004
    quad(p, f, u0, u1, y0, y1, mat, w, style=style, floors=nv,
         uv=[(e, e), (nu - e, e), (nu - e, nv - e), (e, nv - e)])


def rect(f, u0, u1, w0, w1):
    return oriented([f.plan(u0, w0), f.plan(u1, w0), f.plan(u1, w1), f.plan(u0, w1)])


def grade(f, u0, u1, w=1.2):
    """Highest terrain along the foot of a bay, so that no door sinks."""
    return max(ground(*f.plan(u, w)) for u in (u0, (u0 + u1) / 2, u1))


def deep(f, u0, u1, w0=-1.0, w1=1.0):
    return min(ground(*f.plan(u, w)) for u in (u0, (u0 + u1) / 2, u1) for w in (w0, w1)) - 1


def far(p, a, b, y0, y1, mat, bay, floors):
    n = max(1, round(dist(a, b) / bay))
    p.wall(a, b, y0, y1, mat, MASONRY, (0, n), (0, floors), floors)


def eaves(p, line, y, out, height, mat, step=1.3, size=0.5, closed=False):
    """Stalinist crown: moulded cornice carried by a row of brackets."""
    cornice(p, line, y, out, height, mat, closed)
    dentils(p, line, y - size * 0.75, step, size, out * 0.62, mat, closed)


def yard(p, *args, **kw):
    """Courtyard elevation whose windows stay flush at every level."""
    lod, p.lod = p.lod, max(p.lod, 1)
    elevation(p, *args, **kw)
    p.lod = lod


def balustrade(p, line, y, mat, height=1.0, step=0.5, closed=False):
    if p.lod == 2:
        return
    for a, b in edges(line, closed):
        f = Frame(a, b)
        L = f.length
        if p.lod:
            p.box(f, 0, L, y, y + height, -0.3, 0, mat, "ulr")
            continue
        p.box(f, 0, L, y, y + 0.14, -0.32, 0, mat, "ulr")
        p.box(f, 0, L, y + height - 0.16, y + height, -0.34, 0.03, mat, "lr")
        n = max(1, round(L / 5))
        for i in range(n + 1):
            u = min(max(L * i / n, 0.22), L - 0.22)
            p.box(f, u - 0.22, u + 0.22, y, y + height + 0.06, -0.36, 0.05, mat, "u")
        for u, v in cells(0, L, max(1, round(L / step)), 0.2):
            p.box(f, u, v, y + 0.14, y + height - 0.16, -0.26, -0.06, mat, "tu")


def archivolt(p, f, c, spring, r, width, out, mat, w=0.0, n=10, legs=0.0):
    """Raised ring around an arch, with optional legs down to its foot."""
    if p.lod == 2 or p.lod == 1 and r < 1.7:
        return
    n = n if p.lod == 0 else 5
    at = lambda k, rad: (c - rad * math.cos(math.pi * k / n), spring + rad * math.sin(math.pi * k / n))
    for k in range(n):
        a, b, d, e = at(k, r), at(k + 1, r), at(k + 1, r + width), at(k, r + width)
        p.face([f(*a, w + out), f(*b, w + out), f(*d, w + out), f(*e, w + out)], mat)
        if p.lod == 0:
            p.face([f(*e, w + out), f(*d, w + out), f(*d, w), f(*e, w)], mat)
            p.face([f(*a, w), f(*b, w), f(*b, w + out), f(*a, w + out)], mat)
    if legs:
        for u in (c - r - width, c + r):
            p.box(f, u, u + width, spring - legs, spring, w, w + out, mat, "btu")


def disc(p, f, u, y, r, w, mat, n=12):
    ring = [(u + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    p.face([f(*q, w) for q in ring], mat)
    for a, b in edges(ring):
        p.face([f(*b, w), f(*a, w), f(*a, 0), f(*b, 0)], mat)


def ashlar(p, f, u0, u1, y0, y1, mat, step=0.72, seed=0, w=0.0):
    """Rock-faced granite: courses that stand out by different amounts."""
    if p.lod or u1 - u0 < 0.25:
        return
    n = max(1, round((y1 - y0) / step))
    h = (y1 - y0) / n
    for k in range(n):
        out = 0.07 + 0.05 * ((k * 5 + seed * 3) % 4)
        inset = 0.0 if (k + seed) % 2 else min(0.14, (u1 - u0) * 0.1)
        p.box(f, u0 + inset, u1 - inset, y0 + h * k + 0.05, y0 + h * (k + 1) - 0.03, w, w + out, mat, "bu")


def conditioner(p, f, u, y):
    if p.lod == 0:
        p.box(f, u, u + 0.8, y - 0.62, y - 0.06, 0, 0.34, METAL, "b")


def trellis(p, pts, y):
    """Iron frame above the shops that carries the street illumination."""
    if p.lod:
        return
    for a, b in edges(pts, False):
        f = Frame(a, b)
        for w, h in ((1.35, 0.35), (0.7, 0.1)):
            p.box(f, 0, f.length, y + h, y + h + 0.07, w, w + 0.07, OAK, "lr")
        p.beam(f(0.05, y, 0.1), f(0.05, y + 0.38, 1.4), 0.08, OAK, 3)


def oak_door(p, f, c, half, y0, y1, w, mat=OAK):
    """Panelled double door with small panes."""
    quad(p, f, c - half, c + half, y0, y1, mat, w)
    if p.lod:
        return
    n = max(2, round((y1 - y0) / 0.75))
    for i in range(4):
        u = c - half + half * 2 * (i + 0.5) / 4
        for k in range(1, n):
            y = y0 + (y1 - y0) * (k + 0.5) / n
            p.box(f, u - half * 0.16, u + half * 0.16, y - 0.2, y + 0.2, w, w + 0.03, BLACK, "blrtu")
    p.box(f, c - 0.04, c + 0.04, y0, y1, w, w + 0.07, mat, "btu")


def roof_huts(p, f, spots, y, mat=TRIM):
    """Lift houses, vents and aerials."""
    if p.lod == 2:
        return
    for u, w, a, h in spots:
        p.box(f, u - a, u + a, y, y + h, w - 1.6, w + 1.6, mat, "u", ROOF)
        if p.lod == 0:
            x, z = f.plan(u + a + 0.8, w)
            p.beam((x, y, z), (x, y + h + 3.2, z), 0.07, METAL, 3)
            for k in (0.6, 1.1):
                p.beam(f(u + a + 0.2, y + h + 3.2 - k, w), f(u + a + 1.4, y + h + 3.2 - k, w), 0.05, METAL, 3)


def resample(line, n, m0=0.0, m1=0.0):
    """n equal bays along a bent front, between two plain margins."""
    run = [0.0]
    for a, b in edges(line, False):
        run.append(run[-1] + dist(a, b))
    def at(s):
        for (a, b), s0, s1 in zip(edges(line, False), run, run[1:]):
            if s <= s1 + 1e-6:
                return lerp(a, b, (s - s0) / (s1 - s0))
        return line[-1]
    inner = [at(m0 + (run[-1] - m0 - m1) * i / n) for i in range(n + 1)]
    return ([line[0]] if m0 else []) + inner + ([line[-1]] if m1 else [])


def giant(p, pts, B, E, first, pitch, height, count, base, wall, width=2.0, arch=2.7, shops=(), doors=(), tall=(),
          skip=(), mezz=True, far_step=3, crown=3.1, base_rows=(), pilaster=0.95, cap=1.5):
    """Postwar ministry front: rock-faced arcade below B, giant pilasters up to E."""
    n = len(pts) - 1
    rows = [(B + first + pitch * i, B + first + pitch * i + height) for i in range(count)]
    if p.lod == 2:
        for i in range(0, n, far_step):
            a, b = pts[i], pts[min(i + far_step, n)]
            far(p, a, b, lowest(a, b), B, base, 4.7, 2)
            far(p, a, b, B, E, wall, 4.7, count)
        return
    for i in range(n):
        f = Frame(pts[i], pts[i + 1])
        L, c = f.length, f.length / 2
        low, g = deep(f, 0, L), grade(f, 0, L)
        plain = L < 3.2
        if i in skip:
            pass
        elif plain:
            quad(p, f, 0, L, low, B, base)
            ashlar(p, f, 0, L, g, B - 0.4, base, seed=i)
        else:
            top = B - crown
            door = i in doors
            foot = g + (0.06 if door else 0.55)
            r = arch / 2
            spring = top - 0.45 - r
            if spring > foot + 0.5:
                p.arch(f, 0, L, low, top, c - r, c + r, spring, base, 0.5, base, None if door else GLASS_PANE, 10, foot)
                if door:
                    quad(p, f, c - r, c + r, foot, spring + r, BLACK, -0.5)
                    oak_door(p, f, c, r - 0.05, foot, spring, -0.42)
                archivolt(p, f, c, spring, r, 0.55, 0.16, base)
                for u0, u1 in ((0, c - r - 0.6), (c + r + 0.6, L)):
                    ashlar(p, f, u0, u1, g, top, base, seed=i * 2 + (u0 > 0))
            else:
                p.openings(f, 0, L, low, top, [(c - r, c + r)], [(foot, top - 0.4)], base, 0.5, reveal=base)
            if base_rows:
                wide = [(c - 0.85, c + 0.85)]
                p.openings(f, 0, L, top, B, wide, base_rows, base, 0.4, reveal=base, sill=base)
                for y0, y1 in zip([top] + [r1 + 0.2 for _, r1 in base_rows], [r0 - 0.2 for r0, _ in base_rows] + [B - 0.4]):
                    ashlar(p, f, 0, L, y0, y1, base, seed=i)
                for y0, y1 in base_rows:
                    for u0, u1 in ((0, c - 1.05), (c + 1.05, L)):
                        ashlar(p, f, u0, u1, y0 - 0.2, y1 + 0.2, base, seed=i + 1)
            elif mezz:
                half = min(1.3, arch / 2)
                p.openings(f, 0, L, top, B, [(c - half, c - 0.22), (c + 0.22, c + half)], [(B - 2.45, B - 0.75)], base,
                           0.35, reveal=base)
            else:
                quad(p, f, 0, L, top, B, base)
            if p.lod == 0:
                for k, (at, sign, mat, ink) in enumerate(shops):
                    if at == i:
                        p.box(f, c - r - 0.2, c + r + 0.2, spring - 0.1, spring + 0.85, 0, 0.3, mat, "b")
                        size = min(0.5, 2.6 * r / len(sign))
                        p.text(sign, f, c, spring + 0.38 - size / 2, size, ink, 0.06, 0.34)
        # Upper floors.
        if plain:
            quad(p, f, 0, L, B, E, wall)
            continue
        cols = [(c - width / 2, c + width / 2)]
        if i in tall:
            cut = rows[-2][0] - 0.6
            p.openings(f, 0, L, B, cut, cols, rows[:-2], wall, 0.32, reveal=wall, sill=TRIM)
            r = width / 2 + 0.1
            p.arch(f, 0, L, cut, E, c - r, c + r, rows[-1][1] - r + 0.2, wall, 0.5, wall, GLASS_PANE, 10, rows[-2][0])
            archivolt(p, f, c, rows[-1][1] - r + 0.2, r, 0.25, 0.12, TRIM, legs=height)
        else:
            p.openings(f, 0, L, B, E, cols, rows, wall, 0.32, reveal=wall, sill=TRIM)
            if p.lod == 0:
                for k in range(1, count):
                    if pitch - height > 1.5:
                        p.box(f, c - width / 2, c + width / 2, rows[k][0] - 0.95, rows[k][0] - 0.3, 0, 0.07, TRIM, "bu")
                    if (i * 7 + k * 5) % 6 == 0:
                        conditioner(p, f, c - 0.9 + (i % 3) * 0.5, rows[k][0] - 0.12)
    for i, q in enumerate(pts):
        seg = min(max(i, 0), n - 1)
        f = Frame(pts[seg], pts[seg + 1])
        u = 0 if i < n else f.length
        u = min(max(u, pilaster / 2), f.length - pilaster / 2) if i in (0, n) else u
        p.box(f, u - pilaster / 2, u + pilaster / 2, B + 0.5, E - 0.35, 0, 0.36, wall, "bu")
        if p.lod == 0:
            for h, o in ((cap, 0.08), (cap * 0.6, 0.18), (0.42, 0.3)):
                p.box(f, u - pilaster / 2 - o, u + pilaster / 2 + o, E - 0.35 - h, E - 0.35, 0, 0.36 + o, TRIM, "b")
            p.box(f, u - pilaster / 2 - 0.1, u + pilaster / 2 + 0.1, B + 0.5, B + 1.1, 0, 0.48, wall, "bu")
    p.sweep(pts, B - 0.35, [(0, 0), (0.45, 0.15), (0.45, 0.5), (0, 0.65)], base, closed=False)


def gateway(p, f, depth, belt, eave, wall, u0=0.0, gate=True):
    """Recessed link with a carriage arch below and a small colonnade above."""
    L = f.length
    c, r = (u0 + L) / 2, 2.8
    low = deep(f, 0, L, -depth, 1)
    spring = min(belt - 1.4 - r, grade(f, c - r, c + r) + 7.6)
    g = Frame(f.plan(L, -depth), f.plan(0, -depth))
    p.arch(f, 0, L, low, belt, c - r, c + r, spring, wall, depth, wall, None, 14)
    p.arch(g, 0, L, low, belt, L - c - r, L - c + r, spring, wall, 0, wall, None, 14)
    for a, b in ((0, c - r), (c + r, L)):
        p.box(f, a, b, low, spring, 0, 0.16, GRANITE, "bu")
        ashlar(p, f, a, b, grade(f, a, b), spring - 0.3, GRANITE, seed=int(a), w=0.16)
    archivolt(p, f, c, spring, r, 1.0, 0.3, GRANITE, n=14)
    rows = [(belt + 1.0, belt + 2.6), (belt + 4.4, belt + 6.4), (belt + 7.6, belt + 9.6)]
    rows = [q for q in rows if q[1] < eave - 0.8]
    for h in (f, g):
        if p.lod == 2:
            far(p, h.plan(0), h.plan(L), belt, eave, wall, 3.4, len(rows))
        else:
            p.openings(h, 0, L, belt, eave, cells(0.8, L - 0.8, 3, 1.7), rows, wall, 0.5, reveal=wall)
    if p.lod < 2:
        for i in range(4):
            u = 0.8 + (L - 1.6) * i / 3
            if p.lod == 0:
                p.lathe(*f.plan(u, 0.1), [(0.62, belt + 3.6), (0.5, belt + 4.0), (0.44, eave - 1.2), (0.62, eave - 0.5),
                                          (0.7, eave)], 8, wall)
            else:
                p.box(f, u - 0.45, u + 0.45, belt + 3.6, eave, 0, 0.4, wall, "bu")
        p.box(f, 0, L, belt + 3.0, belt + 3.6, 0, 0.7, TRIM, "blr")
        p.box(f, 0, L, belt - 0.1, belt + 0.4, 0, 0.35, TRIM, "blr")
    eaves(p, [f.plan(0), f.plan(L)], eave, 0.9, 1.0, wall)
    p.cap(rect(f, 0, L, -depth, 0), eave + 1.0, ROOF)
    quad(p, g, 0, L, eave, eave + 1.0, wall)
    if gate and p.lod == 0:
        # The iron leaves stand open against the reveals.
        y = grade(f, c - r, c + r, -1.0) + 0.1
        for side in (-1, 1):
            u = c + side * (r - 0.12)
            for h in (0.15, 1.1, 3.0):
                p.beam(f(u, y + h, -0.5), f(u, y + h, -3.1), 0.09, METAL)
            for i in range(9):
                w = -0.5 - 2.6 * i / 8
                p.beam(f(u, y, w), f(u, y + 3.5, w), 0.06, METAL, 3)
                p.beam(f(u, y + 3.5, w), f(u, y + 3.9, w), 0.12, YELLOW, 3)


def gateway_collider(p, f, depth, eave, spring):
    L = f.length
    c, r = L / 2, 2.8
    low = deep(f, 0, L, -depth, 1)
    for a, b in ((0, c - r), (c + r, L)):
        p.prism(rect(f, a, b, -depth, 0), low, spring + 1.5, SOLID)
    ring = rect(f, 0, L, -depth, 0)
    p.prism(ring, spring + 1.5, eave, SOLID, SOLID, SOLID)


# ------------------------------------------------------------ 24 and 28/2

BANK_B, BANK_E = 77.2, 92.9
BEND = (-219.0, -358.2)
CORNER_28 = (-226.7, -327.3)
SPLIT = lerp(CORNER_28, BEND, 18.0 / dist(CORNER_28, BEND))
FRONT_24 = [SPLIT, BEND, (-214.5, -369.5), (-207.2, -391.6), (-203.3, -401.4), (-199.5, -410.7), (-196.3, -419.3),
            (-191.1, -431.4), (-183.1, -447.4), (-170.9, -471.8)]
REAR_24 = [(-185.4, -479.1), (-186.7, -479.7), (-196.8, -459.4), (-198.4, -460.3), (-201.8, -453.6), (-194.6, -450.1),
           (-201.2, -436.4), (-207.6, -422.0), (-218.5, -395.3), (-226.1, -397.8), (-235.5, -363.7), (-232.5, -362.7),
           (-234.4, -354.5)]
PORTICO = Frame((-239.8, -330.5), CORNER_28)


def house_24(p):
    pts = resample(FRONT_24, 29)
    signs = ((1, "ШАТО", "landmark_paint_kh_oak", LIT), (3, "РАТАТУЙ", OAK, LIT), (4, "КУЛІНАРНА КРАМНИЦЯ", OAK, BLACK),
             (8, "КОФЕ ТАЙМ", BLACK, LIT), (13, "АПТЕКА", BLACK, LIT), (17, "КНИГИ", BLACK, LIT), (22, "КАВА", BLACK, LIT))
    giant(p, pts, BANK_B, BANK_E, 0.75, 3.12, 1.95, 5, GRANITE, CERAMIC, 2.05, 2.9, signs, (5, 11, 19, 26),
          tall=(12, 13, 14, 15, 16), cap=1.9)
    trellis(p, pts, BANK_B + 0.4)
    eaves(p, pts, BANK_E, 1.15, 1.25, CERAMIC)
    for a, b in edges(REAR_24, False):
        if dist(a, (-185.4, -479.1)) > 1:
            yard(p, a, b, lowest(a, b), BANK_E + 1.25, CERAMIC, 4.2, 1.6, 71.5, 3.15, 1.9, reveal=CERAMIC)
    p.cap(oriented(pts + REAR_24 + [(-222.0, -350.0)]), BANK_E + 1.24, ROOF)
    if p.lod < 2:
        railing(p, offset(pts[::3], 0.7, False), BANK_E + 1.25, 0.8, 3)
    f = Frame(pts[4], pts[16])
    roof_huts(p, f, [(4, -8, 2.2, 2.4), (24, -9, 3, 2.8), (47, -8, 2, 2.2)], BANK_E + 1.2, CERAMIC)
    f = Frame(pts[18], pts[28])
    roof_huts(p, f, [(8, -7, 2.4, 2.6), (30, -7, 2, 2.2)], BANK_E + 1.2, CERAMIC)


def house_28(p):
    """Plain ceramic corner block with a portico towards Prorizna."""
    top = BANK_E - 0.35
    sides = [((-239.8, -330.5), CORNER_28, 5), (CORNER_28, SPLIT, 5)]
    rows = [(BANK_B + 0.75 + 3.12 * i, BANK_B + 2.6 + 3.12 * i) for i in range(5)]
    for k, (a, b, n) in enumerate(sides):
        f = Frame(a, b)
        L = f.length
        if p.lod == 2:
            far(p, a, b, lowest(a, b), BANK_B, CERAMIC, L / n, 3)
            far(p, a, b, BANK_B, top, CERAMIC, L / n, 5)
            continue
        cols = cells(0.4, L - 0.4, n, 1.45)
        g = 66.0
        p.openings(f, 0, L, g + 4.4, BANK_B, cols, [(71.0, 72.7), (74.3, 76.2)], CERAMIC, 0.32, reveal=CERAMIC, sill=TRIM)
        p.openings(f, 0, L, BANK_B, top, cols, rows, CERAMIC, 0.32, reveal=CERAMIC, sill=TRIM)
        if p.lod == 0:
            for i, (u0, _) in enumerate(cols):
                for j in range(5):
                    if (i * 5 + j * 3 + k) % 4 == 0:
                        conditioner(p, f, u0 + 1.0, rows[j][0] - 0.1)
        bay = L / n
        shops = {1: [("SMS", "landmark_paint_red", None), (None, None, None), ("КВІТИ", "landmark_paint_red", 1),
                     (None, None, None), ("КАВА", "landmark_paint_red", None)]}.get(k, [(None, None, None)] * n)
        for i, (sign, mat, door) in enumerate(shops):
            u0, u1 = bay * i, bay * (i + 1)
            low, y = deep(f, u0, u1), grade(f, u0, u1)
            quad(p, f, u0, u1, low, y, CERAMIC)
            shopfront(p, f, u0, u1, y, g + 4.4, CERAMIC, sign, LIT, mat, door=bool(door), pier=0.75)
    # West wing and courtyard walls.
    ring = plan(36864982)
    for a, b in edges(ring):
        f = Frame(a, b)
        if a[0] < -231 and b[0] < -231 or f.w[0] < -0.5:
            elevation(p, a, b, lowest(a, b), top + 1.2, CERAMIC, 3.4, 1.5, 70.4, 3.3, 1.9, reveal=CERAMIC)
    line = [(-239.8, -330.5), CORNER_28, SPLIT]
    if p.lod < 2:
        p.sweep(line, BANK_B - 0.3, [(0, 0), (0.28, 0.1), (0.28, 0.4), (0, 0.5)], TRIM, closed=False)
    eaves(p, line, top, 0.95, 1.2, CERAMIC, 1.1, 0.42)
    p.cap(oriented([(-251.7, -340.4), (-238.2, -337.1), *line, (-219.6, -356.0), (-232.5, -362.7), (-234.4, -354.5),
                    (-247.5, -357.7)]), top + 1.19, ROOF)
    f = Frame(CORNER_28, SPLIT)
    roof_huts(p, f, [(9, -8, 2.2, 2.2)], top + 1.2, CERAMIC)
    if p.lod == 0:
        # Empty frame of the roof advertisement.
        for u in range(2, 16, 2):
            p.beam(f(u, top + 1.2, -0.6), f(u, top + 4.2, -0.6), 0.09, OAK, 3)
            p.beam(f(u, top + 1.2, -2.2), f(u, top + 3.6, -0.6), 0.07, OAK, 3)
        for h in (1.8, 3.0, 4.2):
            p.beam(f(2, top + h, -0.6), f(14, top + h, -0.6), 0.09, OAK, 3)
    portico_28(p)


def portico_28(p):
    f = PORTICO
    u0, u1, out, top = 0.3, 9.4, 3.4, BANK_B - 0.9
    low = deep(f, u0, u1, 0, out)
    ring = rect(f, u0, u1, 0, out)
    if p.lod == 2:
        p.prism(ring, top - 2.2, top + 1.6, CERAMIC, TRIM, CERAMIC)
        for u in (u0, u1 - 1.3):
            p.box(f, u, u + 1.3, low, top - 2.2, 0, out, CERAMIC, "btu")
        return
    # Each flank is an open arch; two columns carry the front.
    left, right = Frame(f.plan(u0), f.plan(u0, out)), Frame(f.plan(u1, out), f.plan(u1))
    spring = top - 3.4
    for h in (left, right):
        p.arch(h, 0, out, low, top, 0.65, out - 0.65, spring, CERAMIC, 0.9, CERAMIC, None, 10)
        archivolt(p, h, out / 2, spring, out / 2 - 0.65, 0.22, 0.1, TRIM)
    for a in (u0, u1 - 0.9):
        inner = Frame(f.plan(a + 0.9, out), f.plan(a + 0.9)) if a == u0 else Frame(f.plan(a), f.plan(a, out))
        p.arch(inner, 0, out, low, top, 0.65, out - 0.65, spring, CERAMIC, 0, CERAMIC, None, 10)
        quad(p, Frame(f.plan(a, out), f.plan(a + 0.9, out)), 0, 0.9, low, top, CERAMIC)
    p.box(f, u0, u1, top - 1.1, top, out - 0.9, out, CERAMIC, "tlr")
    for u in (u0 + 3.1, u1 - 3.1):
        x, z = f.plan(u, out - 0.55)
        y = ground(x, z)
        p.lathe(x, z, [(0.62, low), (0.62, y + 0.6), (0.5, y + 0.8), (0.44, top - 2.1), (0.66, top - 1.5),
                       (0.7, top - 1.1)], 10 if p.lod == 0 else 6, CERAMIC)
    p.prism(ring, top, top + 0.7, CERAMIC, TRIM, CERAMIC)
    edge = [f.plan(u0), f.plan(u0, out), f.plan(u1, out), f.plan(u1)]
    cornice(p, edge, top + 0.4, 0.4, 0.4, TRIM, False)
    balustrade(p, edge, top + 0.8, TRIM)
    c = (u0 + u1) / 2
    y = grade(f, c - 1.4, c + 1.4)
    p.box(f, c - 1.9, c + 1.9, y, y + 4.6, 0, 0.3, TRIM, "bu")
    oak_door(p, f, c, 1.3, y + 0.1, y + 3.9, 0.32)


# ------------------------------------------------------------ 30/1

Y30 = 64.3


def bank_30(p):
    A, C, D = (-241.4, -262.0), (-234.8, -291.9), (-262.5, -298.1)
    ring = [A, C, D, (-263.2, -294.8), (-265.1, -286.6), (-254.8, -284.3), (-258.9, -265.9)]
    E = Y30 + 21.2
    for a, b in edges(ring):
        f = Frame(a, b)
        L = f.length
        if a not in (A, C):
            if b == A:
                p.wall(a, b, lowest(a, b), E + 0.9, CREAM)
            else:
                yard(p, a, b, lowest(a, b), E + 0.9, CREAM, 4.0, 1.8, Y30 + 6, 4.1, 2.4, reveal=CREAM)
            continue
        street = a == A
        if p.lod == 2:
            far(p, a, b, lowest(a, b), Y30 + 5.4, GRANITE if not street else CREAM, 5.6, 1)
            far(p, a, b, Y30 + 5.4, E, CREAM, 2.8, 4)
            continue
        m, n = 1.4, 5
        bay = (L - 2 * m) / n
        for i in range(n):
            u0, u1 = m + bay * i, m + bay * (i + 1)
            c = (u0 + u1) / 2
            left, right = (0 if i == 0 else u0), (L if i == n - 1 else u1)
            y, low = grade(f, u0, u1), deep(f, u0, u1)
            quad(p, f, left, right, low, y, GRANITE)
            head = Y30 + 5.4
            if left < u0:
                quad(p, f, left, u0, y, head, CREAM)
            if right > u1:
                quad(p, f, u1, right, y, head, CREAM)
            if street:
                sign = {2: "NIKE", 3: "SALE"}.get(i)
                shopfront(p, f, u0, u1, y, head, CREAM, sign, LIT, BLACK, door=i == 2, pier=1.15)
                for a0, a1 in ((u0, u0 + 1.1), (u1 - 1.1, u1)):
                    ashlar(p, f, a0, a1, y - 0.3, y + 1.5, GRANITE, 0.6, i)
            else:
                p.openings(f, u0, u1, y, head, [(c - 1.5, c + 1.5)], [(y + 1.4, head - 0.9)], CREAM, 0.35, reveal=CREAM)
                ashlar(p, f, u0, u1, y - 0.3, y + 1.2, GRANITE, 0.6, i)
            half = 1.62
            rows = [(Y30 + 6.0, Y30 + 8.7), (Y30 + 9.7, Y30 + 12.3), (Y30 + 13.7, Y30 + 16.3)]
            p.openings(f, left, right, head, Y30 + 17.0, [(c - half, c + half)], rows, CREAM, 0.35, reveal=CREAM)
            p.arch(f, left, right, Y30 + 17.0, E, c - half, c + half, Y30 + 18.6, CREAM, 0.35, CREAM, GLASS_PANE, 12,
                   Y30 + 17.4)
            archivolt(p, f, c, Y30 + 18.6, half, 0.38, 0.14, CERAMIC, n=12, legs=13.0)
            if p.lod == 0:
                for e in (-0.55, 0.55):
                    p.box(f, c + e - 0.1, c + e + 0.1, head + 0.5, Y30 + 19.9, -0.34, -0.12, CERAMIC, "btu")
                for y0, y1 in ((Y30 + 8.8, Y30 + 9.6), (Y30 + 16.4, Y30 + 17.3)):
                    for e in (-1.08, 0, 1.08):
                        p.box(f, c + e - 0.42, c + e + 0.42, y0 + 0.08, y1 - 0.08, 0, 0.08, CERAMIC, "b")
                for j, (y0, _) in enumerate(rows):
                    if (i + j) % 2 == 0:
                        conditioner(p, f, c - 0.4, y0 - 0.05)
                if i:
                    disc(p, f, u0, Y30 + 19.8, 0.52, 0.14, CERAMIC)
                    disc(p, f, u0, Y30 + 19.8, 0.24, 0.26, CREAM, 8)
        # Carved belts, their relief reduced to a row of blocks.
        for y0, y1 in ((head - 0.35, head + 0.25), (Y30 + 12.6, Y30 + 13.4)):
            p.box(f, m, L - m, y0, y1, 0, 0.2, CERAMIC, "blr")
            if p.lod == 0:
                for u, v in cells(m, L - m, round(L / 0.9), 0.5):
                    p.box(f, u, v, y0 + 0.14, y1 - 0.14, 0.2, 0.28, CREAM, "b")
    line = [A, C, D]
    eaves(p, line, E, 0.65, 0.9, CREAM, 0.7, 0.28)
    p.cap(oriented(ring), E + 0.89, ROOF)
    balustrade(p, offset(line, 0.2, False), E + 0.9, CERAMIC, 1.25, 0.42)
    if p.lod == 2:
        p.sweep(line, E + 0.9, [(0, 0), (0, 1.2)], CERAMIC, False)
    trellis(p, [A, C], Y30 + 5.7)
    f, side = Frame(A, C), Frame(C, D)
    # Ribbed round turrets on the corners.
    for x, z in (f.plan(0.75, 0.15), f.plan(f.length - 0.5, 0.0)):
        low = ground(x, z) - 1
        n = (12, 7, 5)[p.lod]
        p.lathe(x, z, [(1.05, low), (1.05, Y30 + 1.6)], n, GRANITE)
        shaft = [(0.92, Y30 + 1.6), (0.92, E - 0.3)]
        if p.lod == 0:
            shaft = [q for k in range(24) for q in ((0.98, Y30 + 1.6 + k * 0.8), (0.88, Y30 + 2.3 + k * 0.8))] + [(0.92, E - 0.3)]
        p.lathe(x, z, shaft + [(1.35, E + 0.6), (1.35, E + 0.9), (0.95, E + 1.0), (0.95, E + 2.7), (1.1, E + 2.75),
                               (1.1, E + 3.0), (0, E + 3.1)], n, CREAM)
    if p.lod == 0:
        # The festive starburst that stands on the Prorizna corner.
        o = f(f.length - 0.5, E + 5.6, 0)
        p.beam((o[0], E + 3, o[2]), o, 0.1, METAL, 3)
        for i in range(14):
            t, s = i * 2.4, -0.9 + 1.85 * i / 13
            h = math.sqrt(1 - s * s)
            p.beam(o, (o[0] + 2.2 * h * math.cos(t), o[1] + 2.2 * s, o[2] + 2.2 * h * math.sin(t)), 0.04, METAL, 3)
    # Attic with a relief over the Prorizna side.
    if p.lod < 2:
        p.box(side, 11.4, 17.6, E + 0.9, E + 3.6, -1.6, 0.1, CREAM, "u")
        p.box(side, 12.8, 16.2, E + 3.6, E + 5.4, -1.6, 0.1, CREAM, "u")
        if p.lod == 0:
            disc(p, side, 14.5, E + 3.0, 1.3, 0.35, CERAMIC, 14)
    roof_huts(p, f, [(9, -8, 1.6, 1.8), (22, -10, 2, 2.0)], E + 0.9, CREAM)


# ------------------------------------------------------------ 32

Y32 = 64.6


def bank_32(p):
    A, B = (-246.2, -236.9), (-241.4, -262.0)
    ring = [A, B, (-258.9, -265.9), (-259.3, -263.8), (-264.4, -240.9)]
    E = Y32 + 19.4
    f = Frame(A, B)
    L = f.length
    for a, b in edges(ring):
        if a != A:
            plain = a == B or b == A
            if plain:
                p.wall(a, b, lowest(a, b), E + 1.5, BASALT)
            else:
                yard(p, a, b, lowest(a, b), E + 1.5, BASALT, 4.4, 1.7, Y32 + 6, 4.3, 2.4, reveal=BASALT)
    if p.lod == 2:
        far(p, A, B, lowest(A, B), Y32 + 5.4, BASALT, 5, 1)
        far(p, A, B, Y32 + 5.4, E, BASALT, 5, 3)
    else:
        centers = (3.9, 8.6, 13.0, 17.4, 22.2)
        cuts = [0, 6.2, 10.8, 15.2, 19.8, L]
        for i, (c, u0, u1) in enumerate(zip(centers, cuts, cuts[1:])):
            low, y = deep(f, u0, u1), grade(f, u0, u1)
            r = 1.35
            # Basket arches: gate, shop window, carved doorway, two shop windows.
            foot = y + (0.05 if i in (0, 2) else 0.5)
            p.arch(f, u0, u1, low, Y32 + 5.4, c - r, c + r, Y32 + 3.1, BASALT, 0.6, BASALT,
                   GLASS_PANE if i in (1, 3, 4) else BLACK, 10, foot)
            archivolt(p, f, c, Y32 + 3.1, r, 0.34, 0.14, BASALT)
            if i == 2:
                oak_door(p, f, c, 1.3, foot, Y32 + 3.1, -0.5)
            elif i == 0 and p.lod == 0:
                for k in range(9):
                    u = c - r + 0.1 + (2 * r - 0.2) * k / 8
                    p.box(f, u - 0.03, u + 0.03, foot, Y32 + 3.4, -0.45, -0.39, METAL, "btu")
            p.openings(f, u0, u1, Y32 + 5.4, Y32 + 10.2, [(c - 0.98, c + 0.98)], [(Y32 + 6.1, Y32 + 9.1)], BASALT, 0.4,
                       reveal=BASALT, sill=BASALT)
            p.arch(f, u0, u1, Y32 + 10.2, Y32 + 14.8, c - 0.98, c + 0.98, Y32 + 12.4, BASALT, 0.4, BASALT, GLASS_PANE, 10,
                   Y32 + 10.6)
            archivolt(p, f, c, Y32 + 12.4, 0.98, 0.4, 0.12, BASALT)
            p.openings(f, u0, u1, Y32 + 14.8, E, [(c - 0.75, c + 0.75)], [(Y32 + 15.2, Y32 + 17.4)], BASALT, 0.35,
                       reveal=BASALT, sill=BASALT)
            if p.lod == 0:
                for a0, a1 in ((u0, c - 1.45), (c + 1.45, u1)):
                    ashlar(p, f, a0, a1, Y32 + 5.8, Y32 + 17.6, BASALT, 0.82, i)
                ashlar(p, f, u0, c - 1.75, y, Y32 + 5.0, BASALT, 1.2, i)
                ashlar(p, f, c + 1.75, u1, y, Y32 + 5.0, BASALT, 1.2, i + 1)
                p.box(f, c - 0.7, c + 0.7, Y32 + 9.35, Y32 + 10.2, 0, 0.16, BASALT, "b")
                p.box(f, c - 0.3, c + 0.3, Y32 + 4.3, Y32 + 5.4, 0, 0.42, BASALT, "b")
        if p.lod == 0:
            # Carved trophies between the windows, urn-topped at the third floor.
            for u in cuts[1:-1]:
                p.box(f, u - 0.42, u + 0.42, Y32 + 6.6, Y32 + 14.2, 0.1, 0.36, BASALT, "b")
                for k in range(7):
                    p.box(f, u - 0.28, u + 0.28, Y32 + 7.0 + k, Y32 + 7.6 + k, 0.36, 0.5, BASALT, "b")
                p.box(f, u - 0.6, u + 0.6, Y32 + 14.5, Y32 + 14.9, 0.1, 0.6, BASALT, "b")
                p.lathe(*f.plan(u, 0.3), [(0.2, Y32 + 14.9), (0.45, Y32 + 15.6), (0.4, Y32 + 16.1), (0, Y32 + 16.5)], 6, BASALT)
        p.box(f, 0, L, Y32 + 5.3, Y32 + 5.7, 0, 0.3, BASALT, "blr")
        p.box(f, 0, L, Y32 + 17.8, Y32 + 18.0, 0, 0.2, BASALT, "blr")
    eaves(p, [A, B], E, 1.15, 1.5, BASALT, 0.9, 0.36)
    p.cap(oriented(ring), E + 1.49, ROOF)
    y = E + 1.5
    balustrade(p, [f.plan(2.0, 0.3), f.plan(10.2, 0.3)], y, BASALT, 1.2, 0.45)
    balustrade(p, [f.plan(15.8, 0.3), f.plan(L - 2.0, 0.3)], y, BASALT, 1.2, 0.45)
    if p.lod == 2:
        p.box(f, 1, L - 1, y, y + 1.2, -0.3, 0.3, BASALT, "u")
        return
    for u in (1.3, L - 1.3):
        q = [f.plan(u - 0.6, -0.8), f.plan(u + 0.6, -0.8), f.plan(u + 0.6, 0.4), f.plan(u - 0.6, 0.4)]
        q = oriented(q)
        p.prism(q, y, y + 1.4, BASALT, BASALT)
        p.sweep(offset(q, -0.12), y + 1.4, [(0, 0), (-0.18, 1.9), (-0.44, 2.2)], BASALT)
    c = 13.0
    crest = [(c - 2.7, 0), (c + 2.7, 0), (c + 2.5, 0.9), (c + 1.5, 1.4), (c + 0.9, 2.3), (c, 2.7), (c - 0.9, 2.3),
             (c - 1.5, 1.4), (c - 2.5, 0.9)]
    p.face([f(u, y + h, 0.35) for u, h in crest], BASALT)
    p.face([f(u, y + h, -0.25) for u, h in crest[::-1]], BASALT)
    for (u0, h0), (u1, h1) in zip(crest[1:], crest[2:] + crest[:1]):
        p.face([f(u0, y + h0, 0.35), f(u0, y + h0, -0.25), f(u1, y + h1, -0.25), f(u1, y + h1, 0.35)], BASALT)
    if p.lod == 0:
        disc(p, f, c, y + 1.35, 0.85, 0.6, BASALT, 12)
        for e in (-1, 1):
            p.lathe(*f.plan(c + e * 1.7, 0.45), [(0.3, y), (0.42, y + 0.5), (0.24, y + 1.0), (0.26, y + 1.3), (0, y + 1.55)],
                    6, BASALT)
    roof_huts(p, f, [(6, -8, 1.2, 1.7), (18, -9, 1.8, 1.9)], y, BASALT)


# ------------------------------------------------------------ 34 and its archway to City Hall

B34, E34 = 74.9, 94.9
LINK34 = Frame((-285.76, -187.46), (-282.8, -200.8))
LINK34_DEPTH = 6.85


def house_34(p):
    S0, S1, N1 = (-282.8, -200.8), (-255.5, -194.8), (-246.2, -236.9)
    west = LINK34.plan(LINK34.length, -LINK34_DEPTH)
    rest = [N1, (-264.4, -240.9), (-269.9, -216.1), (-286.4, -219.8), west, S0]
    east = resample([S1, N1], 7, 1.5, 1.5)
    south = resample([S0, S1], 5, 0.6, 1.5)
    signs = ((2, "АПТЕКА", BLACK, LIT), (5, "ПОДАРУНКИ", BLACK, LIT))
    kw = dict(first=0.95, pitch=3.75, height=2.35, count=5, base=GRANITE, wall=CERAMIC, width=2.6, arch=2.4,
              crown=3.3, pilaster=1.5, cap=1.7, far_step=9)
    giant(p, east, B34, E34, shops=signs, doors=(3,), **kw)
    giant(p, south, B34, E34, doors=(3,), **kw)
    trellis(p, east, B34 + 0.35)
    trellis(p, south, B34 + 0.35)
    for a, b in edges(rest, False):
        if a == N1:
            p.wall(a, b, lowest(a, b), E34 + 1.6, CERAMIC)
        else:
            yard(p, a, b, lowest(a, b), E34 + 1.6, CERAMIC, 4.2, 1.7, B34 - 6, 3.75, 2.1, reveal=CERAMIC)
    eaves(p, [S0, S1, N1], E34, 1.4, 1.6, CERAMIC, 1.25, 0.6)
    p.cap(oriented([S0, S1] + rest[:-1]), E34 + 1.59, ROOF)
    f = Frame(S1, N1)
    if p.lod == 0:
        # Oval shield on the corner towards the archway.
        g = Frame(S0, S1)
        disc(p, g, g.length - 0.8, B34 + 11.6, 0.75, 0.55, TRIM)
    roof_huts(p, f, [(9, -8, 2.4, 2.4), (32, -9, 2.4, 2.4)], E34 + 1.6, CERAMIC)


def kh_banks(lod):
    p = Part(f"kh_banks_lod{lod}", lod, 31)
    house_24(p)
    house_28(p)
    bank_30(p)
    bank_32(p)
    house_34(p)
    return p


def kh_banks_collider():
    p = Part("kh_banks_collider", 2)
    solid(p, oriented(FRONT_24 + REAR_24[1:]), BANK_E + 1.2)
    solid(p, plan(36864982), BANK_E + 0.8)
    f = PORTICO
    top = BANK_B - 0.9
    low = deep(f, 0.3, 9.4, 0, 3.4)
    for u in (0.3, 8.5):
        p.box(f, u, u + 0.9, low, top, 0, 3.4, SOLID, "tu")
    p.prism(rect(f, 0.3, 9.4, 0, 3.4), top - 1.1, top + 1.6, SOLID, SOLID, SOLID)
    solid(p, [(-241.4, -262.0), (-234.8, -291.9), (-262.5, -298.1), (-265.1, -286.6), (-254.8, -284.3), (-258.9, -265.9)],
          Y30 + 23.3)
    solid(p, [(-246.2, -236.9), (-241.4, -262.0), (-258.9, -265.9), (-264.4, -240.9)], Y32 + 22.1)
    west = LINK34.plan(LINK34.length, -LINK34_DEPTH)
    solid(p, [(-282.8, -200.8), (-255.5, -194.8), (-246.2, -236.9), (-264.4, -240.9), (-269.9, -216.1), (-286.4, -219.8),
              west], E34 + 1.6)
    return p


# ------------------------------------------------------------ 36, City Hall

Y36, B36, E36 = 59.6, 75.0, 101.0
S36, N36 = (-292.0, -97.8), (-272.8, -184.6)
REAR_36 = [N36, (-292.35, -189.0), (-295.2, -176.2), (-294.0, -175.9), (-302.7, -136.6), (-307.6, -114.1),
           (-311.2, -102.1), S36]
LINK38 = Frame((-306.6, -85.5), (-303.3, -100.3))
LINK38_DEPTH = 8.0


def city_hall(p):
    f = Frame(S36, N36)
    L = f.length
    side, mid, m = 4.72, 6.2, 2.05
    us = [0, m] + [m + side * i for i in range(1, 8)]
    us += [us[-1] + mid * i for i in range(1, 4)]
    us += [us[-1] + side * i for i in range(1, 8)] + [L]
    pts = [f.plan(u) for u in us]
    rows = [(65.0, 66.9), (71.2, 73.2)]
    kw = dict(first=0.85, pitch=3.62, height=2.05, count=7, base=GRANITE, wall=CREAM, width=1.9, arch=1.9, cap=2.6)
    if p.lod == 2:
        giant(p, [S36, N36], B36, E36, far_step=1, **kw)
    else:
        giant(p, pts, B36, E36, skip=(8, 9, 10), crown=11.2, base_rows=[(66.6, 68.6), (71.2, 73.2)], **kw)
        portal(p, f, us[8:12])
    trellis(p, pts, B36 + 0.35)
    if p.lod == 0:
        # Tall framed windows of the council chamber.
        for a, b in zip(us[8:11], us[9:12]):
            c = (a + b) / 2
            y0, y1 = B36 + 0.85 + 3.62 * 1, B36 + 0.85 + 3.62 * 2 + 2.05
            pane(p, f, c - 1.15, c + 1.15, y0, y1, 0.14, 1, 2)
            for u in (c - 1.55, c + 1.15):
                p.box(f, u, u + 0.4, y0 - 0.3, y1 + 0.3, 0, 0.34, TRIM, "b")
            p.box(f, c - 1.75, c + 1.75, y1 + 0.3, y1 + 0.6, 0, 0.5, TRIM, "b")
            archivolt(p, f, c, y1 + 0.6, 0.0, 1.5, 0.3, TRIM, n=8)
            p.box(f, c - 1.7, c + 1.7, y0 - 0.5, y0 - 0.25, 0, 0.5, TRIM, "b")
    ends = [N36, S36]
    for a, b in edges(REAR_36, False):
        flank = a in ends or b in ends
        yard(p, a, b, lowest(a, b), E36 + 2.4, CREAM, 4.2, 1.7, Y36 + 5.4, 3.62, 2.0, reveal=CREAM)
        if flank and p.lod < 2:
            g = Frame(a, b)
            p.box(g, 0, g.length, lowest(a, b), B36, 0, 0.12, GRANITE, "bu")
            for i, (u, v) in enumerate(cells(0, g.length, 3, 1.7)):
                for y0, y1 in rows:
                    pane(p, g, u, v, y0, y1, 0.16)
            p.box(g, 0, g.length, B36 - 0.3, B36 + 0.2, 0, 0.5, GRANITE, "b")
    ring = oriented([S36] + REAR_36[:-1])
    eaves(p, [(-303.6, -100.4), S36, N36, (-284.4, -187.2)], E36, 1.9, 2.4, CREAM, 1.45, 0.75)
    p.cap(ring, E36 + 2.39, ROOF)
    roof_huts(p, f, [(26, -9, 3.0, 2.2), (45, -9, 4.0, 1.6), (63, -9, 3.0, 2.2)], E36 + 2.4, CREAM)
    if p.lod < 2:
        for u in (us[6], us[13]):
            x, z = f.plan(u, 5.0)
            y = ground(x, z)
            p.box(f, u - 0.8, u + 0.8, y - 0.5, y + 1.1, 4.2, 5.8, GRANITE, "u")
            p.lathe(x, z, [(0.16, y + 1.1), (0.08, y + 15), (0, y + 15.2)], 6, METAL)
            flag(p, x, z, y + 12.2, 2.4, f)
    rear = plan(1025935667)
    for a, b in edges(rear):
        if Frame(a, b).w[0] < 0.5:
            yard(p, a, b, lowest(a, b), Y36 + 14, CREAM, 4.4, 1.8, Y36 + 2, 3.6, 2.1, reveal=CREAM)
    p.cap(rear, Y36 + 14, ROOF)
    # The end block of 36 also carries the archway to 34.
    gateway(p, LINK34, LINK34_DEPTH, B36 + 0.2, 87.6, CREAM)
    gateway(p, LINK38, LINK38_DEPTH, 72.8, 84.6, CREAM)


def portal(p, f, us):
    """Three deep arches of pale granite with oak doors."""
    top, spring, r = B36 - 0.35, B36 - 4.2, 1.75
    u0, u1 = us[0], us[-1]
    quad(p, f, u0, u1, top, B36, GRANITE)
    for i, (a, b) in enumerate(zip(us, us[1:])):
        c = (a + b) / 2
        low, y = deep(f, a, b), grade(f, a, b, 1.6)
        p.arch(f, a, b, low, top, c - r, c + r, spring, GRANITE, 1.3, GRANITE, None, 12, y, w=0.5)
        quad(p, f, c - r, c + r, y, spring + r, GRANITE, -0.8)
        archivolt(p, f, c, spring, r, 0.5, 0.18, GRANITE, w=0.5, n=12)
        oak_door(p, f, c, 1.3, y + 0.1, y + 4.4, -0.7)
        w = -0.7
        n = 10 if p.lod == 0 else 5
        ring = [(c - 1.1, y + 5.6), (c + 1.1, y + 5.6)] + [(c + 1.1 * math.cos(math.pi * k / n), spring + 0.2
                                                            + 1.1 * math.sin(math.pi * k / n)) for k in range(n + 1)]
        p.face([f(*q, w) for q in ring], GLASS_PANE)
        if p.lod == 0:
            for h in range(5):
                p.box(f, c - 1.1, c + 1.1, y + 6.0 + h * 1.1, y + 6.08 + h * 1.1, w, w + 0.06, METAL, "blr")
            for e in (-0.37, 0.37):
                p.box(f, c + e - 0.04, c + e + 0.04, y + 5.6, spring + 1.1, w, w + 0.06, METAL, "btu")
    for i, u in enumerate(us):
        y, low = grade(f, u - 0.8, u + 0.8, 1.6), deep(f, u - 1, u + 1)
        half = 1.18
        p.box(f, u - half, u + half, low, spring, 0.5, 0.75, PORTAL, "bu")
        p.box(f, u - half - 0.15, u + half + 0.15, low, y + 0.9, 0.5, 1.0, GRANITE, "bu")
        p.box(f, u - half - 0.1, u + half + 0.1, spring - 0.4, spring, 0.5, 0.95, PORTAL, "b")
        if p.lod == 0 and i in (1, 2):
            p.box(f, u - 0.6, u + 0.6, y + 2.0, y + 4.0, 0.75, 0.82, BLACK, "b")
            p.text("КИЇВСЬКА", f, u, y + 3.2, 0.16, YELLOW, 0.02, 0.84)
            p.text("МІСЬКА РАДА", f, u, y + 2.85, 0.13, YELLOW, 0.02, 0.84)
    for u, flip in ((u0, 1), (u1, -1)):
        x = [f(u, B36, 0), f(u, deep(f, u, u), 0), f(u, deep(f, u, u), 0.5), f(u, B36, 0.5)]
        p.face(x if flip > 0 else x[::-1], GRANITE)
    p.face([f(u0, top, 0.5), f(u1, top, 0.5), f(u1, top, 0), f(u0, top, 0)], GRANITE)


# ------------------------------------------------------------ 38, TSUM

Y38 = 60.0
C38, D38 = (-309.8, -5.5), (-295.2, -14.5)
W38, N38 = (-345.8, -15.0), (-281.6, -80.3)
E38 = Y38 + 23.6


def tsum_front(p, f, n, m0, m1, doors=()):
    """Piers of red granite with projecting glazed bays and a pale attic."""
    L = f.length
    low = deep(f, 0, L)
    canopy, floor = Y38 + 5.7, 4.3
    top = E38 + 6.0
    if p.lod == 2:
        a, b = f.plan(0), f.plan(L)
        far(p, a, b, low, canopy + 0.5, TSUM_STONE, L / n, 1)
        far(p, a, b, canopy + 0.5, E38, TSUM_STONE, L / n / 1.0, 4)
        far(p, a, b, E38, top, CREAM, L / n, 2)
        return
    quad(p, f, 0, L, canopy, E38, TSUM_STONE)
    for u0, u1 in ((0, m0), (L - m1, L)):
        if u1 - u0 > 0.05:
            quad(p, f, u0, u1, low, canopy, TSUM_STONE)
    bay = (L - m0 - m1) / n
    for i in range(n):
        u0, u1 = m0 + bay * i, m0 + bay * (i + 1)
        c = (u0 + u1) / 2
        y = grade(f, u0, u1)
        quad(p, f, u0, u1, low, y, TSUM_STONE)
        door = i in doors
        shopfront(p, f, u0, u1, y, canopy, TSUM_STONE, None, LIT, None, door=door, pier=0.75, depth=0.5)
        if door:
            oak_door(p, f, c, 1.6, y + 0.1, y + 3.4, -0.25)
        half = bay / 2 - 1.05
        for k in range(4):
            y0 = canopy + 0.75 + floor * k
            y1 = y0 + 3.45
            if p.lod:
                pane(p, f, c - half, c + half, y0, y1, 0.05, 2, 1)
                continue
            p.box(f, c - half, c + half, y0, y1, 0, 0.42, BLACK, "bf")
            pane(p, f, c - half, c + half, y0, y1, 0.42, 2, 1)
            p.box(f, c - half - 0.06, c + half + 0.06, y1 + 0.05, y1 + 0.8, 0, 0.5, TSUM_STONE, "b")
            for u, v in cells(c - half, c + half, 9, 0.16):
                p.box(f, u, v, y1 + 0.16, y1 + 0.7, 0.5, 0.56, TSUM_STONE, "btu")
        for e in (-1, 1):
            u = c + e * (bay / 2 - 0.42)
            p.box(f, u - 0.3, u + 0.3, canopy + 0.4, E38 - 0.2, 0, 0.34, TSUM_STONE, "bu")
            if p.lod == 0:
                p.box(f, u - 0.4, u + 0.4, E38 - 0.7, E38 - 0.2, 0, 0.46, TSUM_STONE, "b")
                p.box(f, u - 0.36, u + 0.36, y - 0.3, canopy, 0, 0.3, TSUM_STONE, "bu")
        # Attic: one small pair of windows per bay.
        p.openings(f, u0, u1, E38 + 0.8, E38 + 4.4, [(c - 1.25, c - 0.25), (c + 0.25, c + 1.25)],
                   [(E38 + 2.0, E38 + 3.2)], CREAM, 0.25, reveal=CREAM)
    for u0, u1 in ((0, m0), (L - m1, L)):
        if u1 - u0 > 0.05:
            quad(p, f, u0, u1, E38 + 0.8, E38 + 4.4, CREAM)
    p.box(f, 0, L, canopy - 0.15, canopy + 0.35, 0, 1.5, TSUM_STONE, "b")
    p.box(f, 0, L, E38 - 0.1, E38 + 0.8, 0, 0.95, TSUM_STONE, "b")
    p.box(f, 0, L, E38 + 4.4, E38 + 4.7, 0, 0.3, CREAM, "b")
    p.box(f, 0, L, E38 + 4.7, top, -1.0, 0.0, CREAM, "bu")
    if p.lod == 0:
        p.box(f, 0, L, E38 + 1.35, E38 + 1.6, 0, 0.12, CREAM, "blr")
        p.box(f, 0, L, E38 + 3.6, E38 + 3.8, 0, 0.12, CREAM, "blr")
        p.box(f, 0, L, canopy - 0.32, canopy - 0.15, 1.1, 1.45, LIT, "tblr")


def tsum_tower(p):
    """Corner tower: stepped piers, one tall window and a gabled crown."""
    f = Frame(C38, D38)
    L, c = f.length, f.length / 2
    low = deep(f, 0, L)
    top = Y38 + 30.6
    if p.lod == 2:
        quad(p, f, 0, L, low, top, TSUM_STONE)
        pane(p, f, c - 2.3, c + 2.3, Y38 + 6.5, Y38 + 27.5, 0.06, 1, 6)
    else:
        rows = [(Y38 + 6.8 + 3.55 * i, Y38 + 9.6 + 3.55 * i) for i in range(6)]
        y = grade(f, 1, L - 1)
        p.openings(f, 0, L, y + 5.0, top, [(1.55, 1.95), (3.9, 4.3), (c - 2.3, c + 2.3), (L - 4.3, L - 3.9),
                                           (L - 1.95, L - 1.55)], rows, TSUM_STONE, 0.5, reveal=TSUM_STONE)
        for u0, u1 in ((0, 3.4), (L - 3.4, L)):
            quad(p, f, u0, u1, low, y + 5.0, TSUM_STONE)
        quad(p, f, 3.4, L - 3.4, low, y + 0.1, TSUM_STONE)
        quad(p, f, 3.4, L - 3.4, y + 0.1, y + 5.0, TSUM_STONE, -0.3)
        n = 4
        for i in range(n):
            u = 3.4 + (L - 6.8) * (i + 0.5) / n
            oak_door(p, f, u, 1.05, y + 0.1, y + 3.7, -0.22)
            if p.lod == 0:
                pane(p, f, u - 1.05, u + 1.05, y + 3.9, y + 4.7, -0.24, 3, 1)
        for j, (u0, u1, out) in enumerate(((0.05, 1.3, 0.9), (2.2, 3.6, 0.65), (4.5, 5.6, 0.35))):
            for a, b in ((u0, u1), (L - u1, L - u0)):
                h = top + (1.2 if j == 1 else 0.2) - j * 0.2
                p.box(f, a, b, low if j < 2 else y + 5.5, h, 0, out, TSUM_STONE, "bu")
                if p.lod == 0:
                    # Studded edges.
                    p.box(f, a - 0.08, a + 0.06, y + 5.6, h - 0.6, out - 0.2, out + 0.06, TSUM_STONE, "btu")
                    p.box(f, b - 0.06, b + 0.08, y + 5.6, h - 0.6, out - 0.2, out + 0.06, TSUM_STONE, "btu")
        if p.lod == 0:
            for k, (y0, y1) in enumerate(rows):
                for e in (-1.15, 0, 1.15):
                    p.box(f, c + e - 0.07, c + e + 0.07, y0, y1, -0.5, -0.38, TSUM_STONE, "btu")
                p.box(f, c - 2.3, c + 2.3, y1 + 0.08, y1 + 0.62, 0, 0.12, TSUM_STONE, "b")
                p.box(f, c - 2.3, c + 2.3, (y0 + y1) / 2 - 0.05, (y0 + y1) / 2 + 0.05, -0.5, -0.38, TSUM_STONE, "blr")
        p.box(f, 3.0, L - 3.0, y + 4.9, y + 5.5, 0, 1.9, TSUM_STONE, "b")
    base = Y38 + 5.9
    p.text("ЦУМ", f, c, base + 0.2, 2.5, LIT, 0.5, 1.6)
    # Crown: two setbacks and a low gable.
    deck = E38 + 5.0
    p.prism(rect(f, 0, L, -9, 0), deck, top, TSUM_STONE, ROOF)
    a0, a1, y0, y1 = 3.4, L - 3.4, top, top + 4.2
    p.box(f, a0, a1, y0, y1, -8, -0.3, TSUM_STONE, "u")
    g0, g1, y2, y3 = 4.6, L - 4.6, y1 + 2.4, y1 + 3.9
    front = [(g0, y1), (g1, y1), (g1, y2), (c, y3), (g0, y2)]
    p.face([f(u, y, -0.5) for u, y in front], TSUM_STONE)
    p.face([f(u, y, -7) for u, y in front[::-1]], TSUM_STONE)
    for (u, y), (v, z) in zip(front[1:], front[2:] + front[:1]):
        p.face([f(u, y, -0.5), f(u, y, -7), f(v, z, -7), f(v, z, -0.5)], TSUM_STONE)
    if p.lod < 2:
        for u, y in ((0.7, top + 0.2), (2.9, top + 1.2), (a0 + 0.4, y1), (g0 + 0.3, y2)):
            for v in (u, L - u):
                p.box(f, v - 0.5, v + 0.5, y, y + 0.35, -0.9, 0.4, TSUM_STONE, "u")
                p.lathe(*f.plan(v, -0.25), [(0.28, y + 0.35), (0.28, y + 1.5), (0.34, y + 1.6), (0, y + 1.7)],
                        8 if p.lod == 0 else 5, METAL)
    if p.lod == 0:
        for e in (-0.9, -0.3, 0.3, 0.9):
            p.box(f, c + e - 0.12, c + e + 0.12, y0 + 0.8, y0 + 2.6, -0.3, -0.26, BLACK, "btulr")
        for e in (-0.8, 0, 0.8):
            p.box(f, c + e - 0.16, c + e + 0.16, y1 + 0.2, y3 - 0.5 - abs(e) * 0.5, -0.5, -0.2, TSUM_STONE, "bu")
        for u in (a0 + 1.2, L - a0 - 1.2):
            p.box(f, u - 0.3, u + 0.3, y1 - 1.4, y1 - 0.8, -0.3, -0.26, BLACK, "btulr")


def tsum(p):
    ring = [W38, C38, D38, N38, (-314.5, -87.1), (-314.1, -89.1), (-356.6, -97.9), (-360.9, -77.0), (-334.5, -71.5),
            (-345.2, -32.5), (-349.4, -17.1), (-345.5, -16.1)]
    tsum_front(p, Frame(W38, C38), 6, 0.8, 0.0, doors=(2,))
    tsum_front(p, Frame(D38, N38), 10, 0.0, 1.4, doors=(6,))
    tsum_tower(p)
    top = E38 + 6.0
    for a, b in edges(ring[3:] + ring[:1], False):
        yard(p, a, b, lowest(a, b), top, CREAM, 5.4, 2.4, Y38 + 6.4, 4.3, 2.6, reveal=CREAM)
    p.cap(ring, top - 0.02, ROOF)
    # Glazed restaurant storey behind the attic, and the atrium roof.
    upper = offset([(-333.0, -11.6), (-311.0, -9.0), (-297.0, -18.0), (-285.6, -74.0), (-330.0, -70.0)], -1.2)
    upper = oriented(upper)
    p.prism(upper, top, top + 3.1, TINT, ROOF, width=3.2, floors=1, style=GLASS)
    p.sweep(upper, top + 3.1, [(0, 0), (0.7, 0.05), (0.7, 0.35), (0, 0.4)], METAL)
    p.cap(upper, top + 3.5, ROOF)
    n = (14, 8, 6)[p.lod]
    p.lathe(-311, -42, [(9, top + 3.5), (7.6, top + 5.0), (4.4, top + 6.3), (0, top + 6.9)], n, TINT, smooth=False)


def kh_city_hall(lod):
    p = Part(f"kh_city_hall_lod{lod}", lod, 37)
    city_hall(p)
    tsum(p)
    return p


def kh_city_hall_collider():
    p = Part("kh_city_hall_collider", 2)
    solid(p, oriented([S36] + REAR_36[:-1]), E36 + 2.4)
    solid(p, plan(1025935667), Y36 + 14)
    gateway_collider(p, LINK34, LINK34_DEPTH, 88.6, gate_spring(LINK34, B36 + 0.2))
    gateway_collider(p, LINK38, LINK38_DEPTH, 85.6, gate_spring(LINK38, 72.8))
    top = E38 + 6.0
    solid(p, [W38, C38, D38, N38, (-314.5, -87.1), (-314.1, -89.1), (-356.6, -97.9), (-360.9, -77.0), (-334.5, -71.5),
              (-349.4, -17.1)], top)
    f = Frame(C38, D38)
    p.prism(rect(f, 3.4, f.length - 3.4, -8, -0.3), top - 1, Y38 + 34.8, SOLID, SOLID)
    p.prism(rect(f, 4.6, f.length - 4.6, -7, -0.5), Y38 + 34.8, Y38 + 38, SOLID, SOLID)
    return p


def gate_spring(f, belt):
    c, r = f.length / 2, 2.8
    return min(belt - 1.4 - r, grade(f, c - r, c + r) + 7.6)


# ------------------------------------------------------------ 19-A, metro

Y19 = 64.2
F19 = Frame((-147.2, -271.9), (-159.5, -217.0))


def metro_house(p):
    f = F19
    L = f.length
    ring = plan(372694)
    top, soffit = Y19 + 20.4, Y19 + 18.4
    for a, b in edges(ring):
        g = Frame(a, b)
        if g.w[0] < -0.5 and a[0] < -140:
            continue
        elevation(p, a, b, lowest(a, b), top, CERAMIC, 4.6, 2.6, Y19 + 5.6, 3.9, 2.0, reveal=CERAMIC)
    p.cap(ring, top - 0.02, ROOF)
    w0, w1 = 4.7, L - 5.7
    low = deep(f, 0, L)
    if p.lod == 2:
        for u0, u1 in ((0, w0), (w1, L)):
            quad(p, f, u0, u1, low, top, CERAMIC)
        quad(p, f, w0, w1, low, Y19 + 5.4, BLACK, 0.4)
        pane(p, f, w0, w1, Y19 + 5.4, Y19 + 14.0, 0.4, 16, 2, TINT, GLASS)
        pane(p, f, w0, w1, Y19 + 14.0, soffit, -1.0, 8, 1)
        p.box(f, w0 - 0.6, w1 + 1, soffit + 0.6, top + 0.3, -2, 1.4, CERAMIC, "")
        return
    # Ceramic end pylons with adverts.
    for u0, u1 in ((0, w0), (w1, L)):
        p.box(f, u0, u1, low, top, -0.6, 0.0, CERAMIC, "bu")
    p.box(f, w0, w0 + 3.1, Y19 + 14.0, top, -3.2, -0.02, CERAMIC, "bu")
    p.box(f, w1 - 2.4, w1, Y19 + 14.0, top, -3.2, -0.02, CERAMIC, "bu")
    # Two glazed storeys project between them.
    y5, y14 = Y19 + 5.4, Y19 + 13.9
    p.box(f, w0, w1, y5, y14, -0.6, 0.55, BLACK, "bfu")
    pane(p, f, w0 + 0.15, w1 - 0.15, y5 + 0.9, y14 - 0.15, 0.56, 24, 2, TINT, GLASS)
    quad(p, f, w0, w1, y5, y5 + 0.9, BLACK, 0.55)
    p.face([f(w0, y5, -3.0), f(w1, y5, -3.0), f(w1, y5, 0.55), f(w0, y5, 0.55)], BLACK)
    if p.lod == 0:
        for i in range(25):
            u = w0 + (w1 - w0) * i / 24
            p.box(f, u - 0.05, u + 0.05, y5 + 0.9, y14, 0.55, 0.68, BLACK, "btu")
        for y in (y5 + 4.4, y14 - 0.25):
            p.box(f, w0, w1, y, y + 0.35, 0.55, 0.72, BLACK, "blr")
        p.box(f, w0 - 0.1, w1 + 0.1, y14, y14 + 0.25, -3.2, 0.95, TRIM, "b")
    # Recessed loggia storey under the sloping canopy.
    a, b = w0 + 3.1, w1 - 2.4
    p.face([f(w0, y14, 0.55), f(w1, y14, 0.55), f(w1, y14, -3.2), f(w0, y14, -3.2)], TRIM)
    pane(p, f, a, b, y14, soffit - 0.5, -3.0, 16, 1)
    quad(p, f, a, b, soffit - 0.5, soffit + 0.4, BRICK, -2.96)
    if p.lod == 0:
        for u, v in cells(a, b, 72, 0.22):
            p.box(f, u, v, soffit - 0.3, soffit + 0.2, -2.96, -2.9, TRIM, "btulr")
        for u, v in cells(a, b, 7, 0.4):
            p.box(f, u, v, y14, soffit, -3.0, -2.5, BLACK, "btu")
    u0, u1 = w0 - 0.5, w1 + 1.2
    p.face([f(u0, soffit + 0.4, -3.0), f(u1, soffit + 0.4, -3.0), f(u1, top - 0.5, 1.7), f(u0, top - 0.5, 1.7)], CERAMIC)
    p.box(f, u0, u1, top - 0.5, top + 0.12, -3.0, 1.7, CERAMIC, "ub")
    for u, flip in ((u0, 1), (u1, -1)):
        x = [f(u, soffit + 0.4, -3.0), f(u, top - 0.5, 1.7), f(u, top - 0.5, -3.0)]
        p.face(x if flip > 0 else x[::-1], CERAMIC)
    # Recessed street level: shops, columns and the station doors in the middle.
    names = [("McDonald's", AWNING_GREEN), ("McDonald's", AWNING_GREEN), ("ROZETKA", AWNING_GREEN), ("МЕТРО ХРЕЩАТИК", BLACK),
             ("ROZETKA", AWNING_GREEN), ("ПОДАРУНКИ", BLACK), ("ХРЕЩАТИК ПЛАЗА", BLACK)]
    g = Frame(f.plan(w0, -3.0), f.plan(w1, -3.0))
    n = len(names)
    bay = g.length / n
    for i, (name, mat) in enumerate(names):
        a, b = bay * i, bay * (i + 1)
        y = max(grade(g, a, b, 0.4), grade(g, a, b, 2.8))
        quad(p, g, a, b, low, y, CERAMIC)
        shopfront(p, g, a, b, y, y5, CERAMIC, None, LIT, mat, door=i in (0, 2, 4), pier=0.4)
        if i == 3 and p.lod == 0:
            c = (a + b) / 2
            for e in (-2.1, -0.7, 0.7, 2.1):
                p.box(g, c + e - 0.55, c + e + 0.55, y + 0.05, y + 2.4, -0.3, -0.18, METAL, "bu")
                p.box(g, c + e - 0.42, c + e + 0.42, y + 0.9, y + 2.2, -0.18, -0.16, BLACK, "btulr")
        u = w0 + (a + b) / 2
        p.box(f, u - 2.6, u + 2.6, y5 + 0.05, y5 + 0.85, 0.55, 0.75, mat, "b")
        if p.lod == 0:
            p.text(name, f, u, y5 + 0.26, 0.42, LIT if i != 3 else YELLOW, 0.06, 0.8)
    if p.lod == 0:
        for i in range(n + 1):
            x, z = f.plan(min(max(w0 + bay * i, w0 + 0.5), w1 - 0.5), -0.4)
            y = ground(x, z)
            p.lathe(x, z, [(0.42, y - 0.5), (0.38, y + 0.2), (0.36, y5)], 9, BRICK)
    for u, flip in ((w0, 1), (w1, -1)):
        x = [f(u, low, 0), f(u, low, -3.0), f(u, y5, -3.0), f(u, y5, 0)]
        p.face(x if flip > 0 else x[::-1], CERAMIC)
    if p.lod < 2:
        p.box(f, 1.1, 3.4, Y19 + 6.6, Y19 + 16.6, 0, 0.3, AWNING_GREEN, "b")
        p.text("M", f, 2.25, Y19 + 14.9, 1.4, YELLOW, 0.1, 0.36)
        c = (w0 + w1) / 2 - 1.0
        p.text("М", f, c, y14 + 0.6, 2.2, LIT, 0.3, 0.2)
        p.text("EY", f, c + 6.5, y14 + 0.6, 1.9, LIT, 0.2, 0.2)
        p.face([f(c + 8.6, y14 + 0.6, 0.3), f(c + 13.0, y14 + 1.4, 0.3), f(c + 13.0, y14 + 2.3, 0.3)], YELLOW)
    roof_huts(p, f, [(16, -12, 3, 2.4), (38, -16, 4, 2.0)], top, CERAMIC)
    if p.lod == 0:
        railing(p, [f.plan(1, -1), f.plan(L - 1, -1)], top + 0.1, 0.9, 3)


# ------------------------------------------------------------ 21, the arch to Luteranska

Y21, B21, E21 = 66.4, 73.0, 93.4
F21 = Frame((-177.8, -198.2), (-205.5, -68.8))
D21 = 14.9
# Plan of the triple arch along the front.
ARCH_U = 48.3
SMALL = ((37.0, 42.0), (54.6, 59.6))


def apartments(p, f, u0, u1, pattern, y0, y1, rows, wall, loggia=BRICK, deep_by=1.1, w=0.0):
    """Housing front, one letter per bay: W window, B balcony, L loggia, A arched window, G glazed stair."""
    bay = (u1 - u0) / len(pattern)
    f = Frame(f.plan(u0, w), f.plan(u1, w))
    for i, kind in enumerate(pattern):
        a, b = bay * i, bay * (i + 1)
        c = (a + b) / 2
        if kind == "L":
            half = bay / 2 - 0.32
            # From afar a loggia reads as a dark window on its coloured back wall.
            tall = [(r0 - 0.62, r1 + 0.42) for r0, r1 in rows] if p.lod == 0 else [(r0 + 0.25, r1) for r0, r1 in rows]
            p.openings(f, a, b, y0, y1, [(c - half, c + half)], tall, loggia if p.lod else wall, deep_by, reveal=loggia)
            if p.lod == 0:
                for r0, _ in tall:
                    p.box(f, c - half, c + half, r0, r0 + 0.95, -0.12, 0.02, wall, "ulr")
                for u in (a, b):
                    p.box(f, u - 0.24, u + 0.24, y0 + 0.2, y1 - 0.3, 0, 0.26, wall, "bu")
                    p.box(f, u - 0.36, u + 0.36, y1 - 1.1, y1 - 0.3, 0, 0.4, TRIM, "b")
            continue
        half = 0.72 if kind != "G" else bay / 2 - 0.5
        if kind == "G":
            tall = [(r0 - 0.5, r1 + 0.4) for r0, r1 in rows]
            p.openings(f, a, b, y0, y1, [(c - half, c + half)], tall, wall, 0.25, reveal=wall)
            continue
        if kind == "B":
            p.openings(f, a, b, y0, y1, [(c - half, c + half)], [(r0 - 0.62, r1) for r0, r1 in rows], wall, 0.3,
                       reveal=wall)
            for r0, _ in rows:
                balcony(p, f, c, 2.3, r0 - 0.62, BLACK, TRIM, 0.95)
        else:
            p.openings(f, a, b, y0, y1, [(c - half, c + half)], rows, wall, 0.3, reveal=wall, sill=TRIM)
            if p.lod == 0:
                for k, (r0, _) in enumerate(rows):
                    if (i * 5 + k * 3) % 7 == 0:
                        conditioner(p, f, c + 0.75, r0 + 0.5)


def incline(f, u0, u1, w0, w1):
    """Heights at both ends of a straight flight that clears the slope and the footpath laid on it."""
    at = lambda t, u: ground(*f.plan(u, w0 + (w1 - w0) * t))
    us = [u0 + (u1 - u0) * k / 4 for k in range(5)]
    y0, y1 = (max(at(t, u) for u in us) for t in (0, 1))
    lift = max(at(t / 8, u) - y0 - (y1 - y0) * t / 8 for t in range(9) for u in us)
    return y0 + lift + 0.28, y1 + lift + 0.28


def stairs(p, f, u0, u1, w0, w1, mat, rise=0.17):
    """Granite treads laid over the slope; closest level only."""
    if p.lod:
        return
    y0, y1 = incline(f, u0, u1, w0, w1)
    n = max(2, round((y1 - y0) / rise))
    for i in range(n):
        a, b = (w0 + (w1 - w0) * (i + k) / n for k in (0, 1))
        y = y0 + (y1 - y0) * (i + 0.5) / n
        p.box(f, u0, u1, y - 0.9, y, b, a, mat, "bu")


def ramp(p, f, u0, u1, w0, w1):
    y0, y1 = incline(f, u0, u1, w0, w1)
    p.face([f(u0, y0, w0), f(u1, y0, w0), f(u1, y1, w1), f(u0, y1, w1)], SOLID)


def arcade_21(p):
    """Two-storey open loggia at the northern end."""
    E, W, S = (-152.2, -198.9), (-164.7, -201.6), (-166.0, -195.6)
    ring = [E, W, S, (-153.5, -192.9)]
    top = 84.6
    for a, b in ((E, W), (W, S), ((-153.5, -192.9), E)):
        f = Frame(a, b)
        n = 2 if f.length > 8 else 1
        bay = f.length / n
        low, y = deep(f, 0, f.length), grade(f, 0, f.length)
        if p.lod == 2:
            far(p, a, b, low, 71.6, DARK, 6, 1)
            far(p, a, b, 71.6, top, CERAMIC, 6, 2)
            continue
        for i in range(n):
            u0, u1 = bay * i, bay * (i + 1)
            c, r = (u0 + u1) / 2, bay / 2 - 1.05
            shopfront(p, f, u0, u1, y, 71.6, DARK, "PROMOD" if n == 2 and i else None, LIT, BLACK, door=bool(i), pier=0.8)
            quad(p, f, u0, u1, low, y, DARK)
            p.arch(f, u0, u1, 71.6, 77.7, c - r, c + r, 77.0 - r, CERAMIC, 0.9, CERAMIC, None, 12, 71.7)
            p.arch(f, u0, u1, 77.7, top, c - r, c + r, 83.4 - r, CERAMIC, 0.9, CERAMIC, None, 12, 78.4)
            for s in (77.0 - r, 83.4 - r):
                archivolt(p, f, c, s, r, 0.25, 0.1, TRIM, n=12)
            if p.lod == 0:
                for h in (72.7, 79.4):
                    p.box(f, c - r, c + r, h, h + 0.08, -0.5, -0.42, BLACK, "lr")
                    for u, v in cells(c - r, c + r, 10, 0.05):
                        p.box(f, u, v, h - 1.0, h, -0.5, -0.45, BLACK, "tub")
        p.box(f, 0, f.length, 77.5, 77.9, 0, 0.25, TRIM, "b")
    if p.lod < 2:
        inner = offset(oriented(ring), -0.9)
        for y in (71.7, 78.4):
            p.cap(inner, y, TRIM)
        for y in (77.6, 84.0):
            p.cap(inner, y, CERAMIC, up=False)
        for a, b in edges(inner):
            p.wall(b, a, 71.7, 71.72 + 0.6, CERAMIC)
    p.cap(oriented(ring), top, ROOF)
    p.sweep(oriented(ring), top - 0.1, [(0, 0), (0.35, 0.1), (0.35, 0.4), (0, 0.45)], METAL)


def triple_arch(p):
    f, D = F21, D21
    u0, u1 = SMALL[0][1], SMALL[1][0]
    c, out = ARCH_U, 0.7
    low = deep(f, SMALL[0][0], SMALL[1][1], -D, 1)
    back = Frame(f.plan(100, -D), f.plan(0, -D))
    flip = lambda u: 100 - u
    # Central vault right through the block.
    r, spring, belt = 4.0, Y21 + 9.2, 80.8
    p.arch(f, u0, u1, low, belt, c - r, c + r, spring, CERAMIC, D + out, CREAM, None, 18, w=out)
    p.arch(back, flip(u1), flip(u0), low, belt, flip(c) - r, flip(c) + r, spring, BRICK, 0, CREAM, None, 18)
    archivolt(p, f, c, spring, r, 0.85, 0.25, DARK, w=out, n=18)
    archivolt(p, back, flip(c), spring, r, 0.85, 0.25, TRIM, n=18)
    for a, b in ((u0, c - r), (c + r, u1)):
        p.box(f, a, b, low, spring, out, out + 0.3, DARK, "bu")
        ashlar(p, f, a, b, grade(f, a, b), spring - 0.5, DARK, 0.8, int(a), out + 0.3)
        p.box(f, a - 0.1, b + 0.1, spring - 0.4, spring + 0.1, out, out + 0.6, DARK, "b")
        p.box(back, flip(b), flip(a), low, spring, 0, 0.3, TRIM, "bu")
    if p.lod == 0:
        # Coffer ribs under the vault.
        n = 12
        for k in range(1, n):
            t = math.pi * k / n
            x, y = c - (r - 0.06) * math.cos(t), spring + (r - 0.06) * math.sin(t)
            p.beam(f(x, y, out - 0.8), f(x, y, -D + 0.6), 0.22, CERAMIC)
        for k in range(8):
            w = out - 1.2 - k * 1.9
            for a in range(10):
                q = [(c - (r - 0.07) * math.cos(math.pi * (a + e) / 10), spring + (r - 0.07) * math.sin(math.pi * (a + e) / 10))
                     for e in (0, 1)]
                p.beam(f(*q[0], w), f(*q[1], w), 0.2, CERAMIC, 3)
    # Side arches.
    for a, b in SMALL:
        m, s = (a + b) / 2, 1.8
        q = Y21 + 6.6
        p.arch(f, a, b, low, 76.4, m - s, m + s, q, CERAMIC, D, CREAM, None, 12)
        p.arch(back, flip(b), flip(a), low, 76.4, flip(m) - s, flip(m) + s, q, BRICK, 0, CREAM, None, 12)
        archivolt(p, f, m, q, s, 0.55, 0.2, DARK, n=12)
        archivolt(p, back, flip(m), q, s, 0.55, 0.2, TRIM, n=12)
        for x, y in ((a, m - s), (m + s, b)):
            p.box(f, x, y, low, q, 0, 0.2, DARK, "bu")
            ashlar(p, f, x, y, grade(f, x, y), q - 0.3, DARK, 0.8, int(x), 0.2)
        rows = [(B21 + 3.4 * k + 0.85, B21 + 3.4 * k + 2.65) for k in range(1, 6)]
        if p.lod == 2:
            far(p, f.plan(a), f.plan(b), 76.4, E21, CERAMIC, 2.5, 5)
        else:
            p.openings(f, a, b, 76.4, E21, [(m - 1.35, m - 0.25), (m + 0.25, m + 1.35)], rows, CERAMIC, 0.3,
                       reveal=CERAMIC, sill=TRIM)
    yard(p, back.plan(flip(SMALL[1][1])), back.plan(flip(SMALL[1][0])), 76.4, E21 + 1.5, BRICK, 2.6, 1.2, B21 + 4.2, 3.4,
              1.9, reveal=BRICK)
    yard(p, back.plan(flip(SMALL[0][1])), back.plan(flip(SMALL[0][0])), 76.4, E21 + 1.5, BRICK, 2.6, 1.2, B21 + 4.2, 3.4,
              1.9, reveal=BRICK)
    yard(p, back.plan(flip(u1)), back.plan(flip(u0)), belt, E21 + 1.5, BRICK, 3.2, 1.3, B21 + 10.9, 3.4, 1.9, reveal=BRICK)
    # Cheeks of the projecting middle.
    for u, side in ((u0, 1), (u1, -1)):
        x = [f(u, low, 0), f(u, low, out), f(u, E21, out), f(u, E21, 0)]
        p.face(x[::-1] if side < 0 else x, CERAMIC)
    g = Frame(f.plan(u0, out), f.plan(u1, out))
    L = g.length
    m = L / 2
    if p.lod == 2:
        far(p, g.plan(0), g.plan(L), belt, E21, CERAMIC, 3.2, 3)
    else:
        # Double-height loggias, then a small colonnade under the cornice.
        quad(p, g, 0, L, belt, 83.6, CERAMIC)
        for i, e in enumerate((-2.35, 2.35)):
            a, b = (0, m) if i == 0 else (m, L)
            p.arch(g, a, b, 83.6, 89.9, m + e - 1.95, m + e + 1.95, 87.2, CERAMIC, 1.0, BRICK, None, 14, 83.7)
            quad(p, g, m + e - 1.95, m + e + 1.95, 83.7, 89.15, BRICK, -0.95)
            archivolt(p, g, m + e, 87.2, 1.95, 0.35, 0.16, TRIM, n=14)
            pane(p, g, m + e - 0.7, m + e + 0.7, 84.0, 86.0, -0.9)
            pane(p, g, m + e - 0.7, m + e + 0.7, 86.8, 88.4, -0.9)
        cols = cells(m - 5.0, m + 5.0, 4, 1.9)
        p.openings(g, 0, L, 89.9, E21, cols, [(90.3, 92.9)], CERAMIC, 0.9, reveal=BRICK)
        balustrade(p, [g.plan(m - 5.0, 0.55), g.plan(m + 5.0, 0.55)], 83.6, TRIM)
        p.box(g, 0, L, 82.9, 83.6, 0, 0.6, TRIM, "b")
        p.box(g, 0, L, 89.8, 90.1, 0, 0.3, TRIM, "b")
        for u in (0.75, L - 0.75):
            for y0, y1 in ((80.0, 82.9), (83.7, 89.8)):
                p.box(g, u - 0.65, u + 0.65, y0, y1, 0, 0.3, CERAMIC, "b")
                p.box(g, u - 0.8, u + 0.8, y1 - 0.8, y1, 0, 0.5, TRIM, "b")
        if p.lod == 0:
            for u in [(cols[i][1] + cols[i + 1][0]) / 2 for i in range(3)] + [cols[0][0] - 0.3, cols[3][1] + 0.3]:
                p.lathe(*g.plan(u, 0.1), [(0.26, 90.1), (0.2, 90.4), (0.18, 92.5), (0.34, 93.0)], 8, TRIM)
    eaves(p, [g.plan(0), g.plan(L)], E21, 1.0, 1.5, CERAMIC, 0.9, 0.42)
    y = E21 + 1.5
    quad(p, g, 0, L, E21, y, CERAMIC)
    crest = [(m - 5.4, 0), (m + 5.4, 0), (m + 1.2, 1.9), (m + 1.1, 3.0), (m, 3.9), (m - 1.1, 3.0), (m - 1.2, 1.9)]
    p.face([g(u, y + h, 0.2) for u, h in crest], CERAMIC)
    p.face([g(u, y + h, -0.8) for u, h in crest[::-1]], CERAMIC)
    for (a, h0), (b, h1) in zip(crest[1:], crest[2:] + crest[:1]):
        p.face([g(a, y + h0, 0.2), g(a, y + h0, -0.8), g(b, y + h1, -0.8), g(b, y + h1, 0.2)], TRIM)
    if p.lod < 2:
        for u in (0.7, L - 0.7):
            p.lathe(*g.plan(u, -0.3), [(0.55, y), (0.45, y + 0.5), (0.4, y + 1.3), (0.65, y + 1.7), (0.62, y + 2.1), (0, y + 2.3)],
                    8 if p.lod == 0 else 5, TRIM)
    stairs(p, f, c - r, c + r, -1.0, -D, DARK)
    for a, b in SMALL:
        stairs(p, f, a + 0.7, b - 0.7, -1.0, -D, DARK)


def house_21(p):
    f = F21
    L = f.length
    n0, n1 = SMALL[0][0], SMALL[1][1]
    rear = [(-189.3, -65.3), (-182.8, -64.0), (-180.3, -75.8), (-188.5, -77.5)]
    rows = [(B21 + 3.4 * k + 0.85, B21 + 3.4 * k + 2.65) for k in range(6)]
    wings = ((0, n0, "WBWLLLWWBW", 70.0, (3.0, 30.0)), (n1, L, "WBWWLLLWWBWWBWLLLWBW", 72.4, (66.0, 129.0)))
    names = iter([("МОБІЛОЧКА", BRICK), ("ПЕРЛИНА", AWNING_GREEN), (None, DARK), ("ЦІТА", AWNING_GREEN), (None, BLACK),
                  ("VAPE HOUSE", BLACK), ("САЛОН ВЗУТТЯ", BLACK), (None, BLACK), ("SAVAGE", BLACK), (None, BLACK), ("adidas", BLACK),
                  ("adidas", BLACK), (None, BLACK), ("ДРУГА СВІЖІСТЬ", AWNING_GREEN), (None, BLACK), ("ІНТЕРТОП", BLACK), (None, BLACK)])
    for u0, u1, pattern, roof, (s0, s1) in wings:
        a, b = f.plan(u0), f.plan(u1)
        low = deep(f, u0, u1)
        if p.lod == 2:
            far(p, a, b, low, B21, DARK, 5, 1)
            far(p, a, b, B21, E21, CERAMIC, 3.6, 6)
            p.box(f, s0, s1, low, roof, 0, 1.7, DARK, "bu")
            continue
        n = round((u1 - u0) / 5.2)
        g = Frame(a, b)
        for i in range(n):
            x0, x1 = (u1 - u0) * i / n, (u1 - u0) * (i + 1) / n
            c = (x0 + x1) / 2
            y = grade(g, x0, x1)
            hidden = s0 < u0 + x0 and u0 + x1 < s1
            if hidden:
                quad(p, g, x0, x1, low, B21, DARK)
            else:
                p.openings(g, x0, x1, low, B21, [(c - 0.6, c + 0.6)], [(y + 0.1, y + 2.5), (B21 - 2.2, B21 - 0.9)], DARK, 0.3,
                           reveal=DARK)
                ashlar(p, g, x0, c - 0.8, y, B21 - 0.3, DARK, 0.85, i)
                ashlar(p, g, c + 0.8, x1, y, B21 - 0.3, DARK, 0.85, i + 1)
        apartments(p, f, u0, u1, pattern, B21, E21, rows, CERAMIC, CERAMIC)
        # One-storey shops with a terrace balustrade on top.
        h = Frame(f.plan(s0, 1.7), f.plan(s1, 1.7))
        k = round(h.length / 5.6)
        for i in range(k):
            x0, x1 = h.length * i / k, h.length * (i + 1) / k
            y = grade(h, x0, x1)
            quad(p, h, x0, x1, low, y, DARK)
            name, mat = next(names, (None, BLACK))
            shopfront(p, h, x0, x1, y, roof, DARK, name, LIT, mat, awning=None, door=i % 3 == 1, pier=0.6)
        p.cap(rect(f, s0, s1, 0, 1.7), roof, TRIM)
        for u, side in ((s0, 1), (s1, -1)):
            x = [f(u, low, 0), f(u, low, 1.7), f(u, roof, 1.7), f(u, roof, 0)]
            p.face(x if side > 0 else x[::-1], DARK)
        p.box(h, 0, h.length, roof - 0.12, roof + 0.18, 0, 0.3, TRIM, "b")
        balustrade(p, [f.plan(s0, 0.1), f.plan(s0, 1.7), f.plan(s1, 1.7), f.plan(s1, 0.1)], roof + 0.15, TRIM, 0.95, 0.9)
        if p.lod == 0:
            for y in (B21 - 0.1, B21 + 3.4 * 4 + 0.2):
                p.box(g, 0, g.length, y, y + 0.35, 0, 0.24, TRIM, "blr")
    triple_arch(p)
    # Ends, rear wall in brick, and the wing behind the arcade.
    S1, N0 = f.plan(L), f.plan(0)
    top = E21 + 1.5
    wing = [(-165.9, -182.9), (-156.1, -180.8), (-153.4, -192.9), (-166.0, -195.6)]
    p.wall(S1, rear[0], lowest(S1, rear[0]), B21, DARK)
    elevation(p, S1, rear[0], B21, top, CERAMIC, 3.6, 1.45, B21 + 0.85, 3.4, 1.8, reveal=CERAMIC)
    for a, b in edges([rear[0], rear[1], rear[2], rear[3], f.plan(n1, -D21)], False):
        yard(p, a, b, lowest(a, b), top, BRICK, 4.0, 1.5, B21 + 0.85, 3.4, 1.9, reveal=BRICK)
    chain = [f.plan(n0, -D21), wing[0], wing[1], wing[2]]
    for a, b in edges(chain, False):
        yard(p, a, b, lowest(a, b), top, BRICK, 4.0, 1.5, B21 + 0.85, 3.4, 1.9, reveal=BRICK)
    for a, b in ((wing[2], wing[3]), (wing[3], N0)):
        p.wall(a, b, lowest(a, b), B21, DARK)
        elevation(p, a, b, B21, top, CERAMIC, 3.7, 1.45, B21 + 0.85, 3.4, 1.8, reveal=CERAMIC)
    arcade_21(p)
    eaves(p, [wing[2], wing[3], N0, f.plan(SMALL[0][1])], E21, 1.05, 1.5, CERAMIC, 1.0, 0.45)
    eaves(p, [f.plan(SMALL[1][0]), S1, rear[0]], E21, 1.05, 1.5, CERAMIC, 1.0, 0.45)
    # Low red metal roofs.
    ring = oriented([N0, S1, *rear, wing[0], wing[1], wing[2], wing[3]])
    p.cap(ring, top - 0.02, ROOF)
    for u0, u1 in ((0.5, n0 + 4), (n1 - 4, L - 0.5)):
        hip = rect(f, u0, u1, -D21 + 0.5, -0.4)
        slope_roof(p, hip, top - 0.01, 6.2, 2.7, BRICK)
    if p.lod == 0:
        for u in range(6, 130, 9):
            if abs(u - ARCH_U) > 10:
                p.box(f, u, u + 0.9, top + 1, top + 4.2, -8, -7.2, BRICK, "u")


# ------------------------------------------------------------ 23

Y23, T23 = 64.2, 75.0
F23 = Frame((-213.6, -38.4), (-222.8, 4.3))
D23 = 27.5
# Tower inside the podium: u range, w range, corner cut.
U23, W23, CUT23 = (4.6, 38.8), (-22.6, -3.4), 3.6


def tower_ring_23():
    (u0, u1), (w0, w1), k = U23, W23, CUT23
    line = [(u0, w0 + k), (u0, w1 - k), (u0 + k, w1), (u1 - k, w1), (u1, w1 - k), (u1, w0 + k), (u1 - k, w0), (u0 + k, w0)]
    return [F23.plan(*q) for q in line]


def oriel(p, f, wall, y0, floors, pitch, out=1.35):
    """Carved bay window stack with a balcony on top."""
    L = f.length
    a, b = 0.35, L - 0.35
    line = [f.plan(*q) for q in ((a, 0), (a + 0.9, out), (b - 0.9, out), (b, 0))]
    top = y0 + floors * pitch
    for i, (q, r) in enumerate(edges(line, False)):
        g = Frame(q, r)
        n = 2 if i == 1 else 1
        if p.lod == 2:
            far(p, q, r, y0, top, wall, 1.4, floors)
            continue
        rows = [(y0 + 1.15 + pitch * k, y0 + 2.85 + pitch * k) for k in range(floors)]
        p.openings(g, 0, g.length, y0, top, cells(0.1, g.length - 0.1, n, 0.82), rows, wall, 0.18, reveal=wall)
    ring = [(x, z) for x, z in line]
    p.cap(ring, top, TRIM)
    p.cap(ring, y0, wall, up=False)
    if p.lod < 2:
        for k in range(floors + 1):
            p.sweep(line, y0 + pitch * k - 0.12, [(0, 0), (0.2, 0.08), (0.2, 0.3), (0, 0.42)], TRIM, closed=False)
        balustrade(p, line, top + 0.1, TRIM, 0.95, 0.6)
    if p.lod == 0:
        g = Frame(line[1], line[2])
        for k in range(floors):
            for u, v in cells(0.1, g.length - 0.1, 3, 0.5):
                p.box(g, u, v, y0 + 0.4 + pitch * k, y0 + 0.95 + pitch * k, 0, 0.1, TRIM, "b")


def podium_23(p):
    f = F23
    L = f.length
    main = plan(114571672)
    annex = plan(147323153)
    NW, SW = f.plan(0), f.plan(L)
    low = deep(f, 0, L)
    belt, head = Y23 + 4.9, T23 - 1.7
    if p.lod == 2:
        far(p, NW, SW, low, T23 + 0.9, GRANITE, 7, 2)
    else:
        end = 5.8
        for u0, u1 in ((0, end), (L - end, L)):
            c, y = (u0 + u1) / 2, grade(f, u0, u1)
            p.arch(f, u0, u1, low, head, c - 1.4, c + 1.4, Y23 + 6.6, GRANITE, 0.4, GRANITE, None, 10, y + 0.5)
            quad(p, f, c - 1.4, c + 1.4, y + 0.5, Y23 + 8.0, GRANITE, -0.38)
            pane(p, f, c - 1.1, c + 1.1, y + 0.8, y + 3.6, -0.3, 2, 1)
            for a, b in ((u0, c - 1.6), (c + 1.6, u1)):
                ashlar(p, f, a, b, y, head, GRANITE, 0.8, int(a))
        n = 3
        pier = 1.5
        span = (L - 2 * end) / n
        for i in range(n):
            u0, u1 = end + span * i, end + span * (i + 1)
            y = grade(f, u0, u1)
            quad(p, f, u0, u1, low, y, GRANITE)
            a, b = u0 + pier / 2, u1 - pier / 2
            for x0, x1 in ((u0, a), (b, u1)):
                quad(p, f, x0, x1, y, head, GRANITE)
                ashlar(p, f, x0, x1, y, head, GRANITE, 0.8, i, 0.0)
            thirds = [a + 0.3 + (b - a - 0.6) * k / 3 for k in range(4)]
            cols = [(q + 0.22, r - 0.22) for q, r in zip(thirds, thirds[1:])]
            p.openings(f, a, b, y, head, cols, [(y + 0.12, belt - 1.0), (belt + 0.35, head - 0.45)], GRANITE, 0.45,
                       pane=GLASS_PANE, reveal=GRANITE)
            p.box(f, a, b, belt - 0.85, belt - 0.05, 0, 0.18, GRANITE, "b")
            p.text("ZARA", f, (a + b) / 2, belt - 0.68, 0.5, LIT, 0.08, 0.24)
            if p.lod == 0:
                for q, r in cols:
                    if i == 1:
                        # Cast-iron grilles of the middle entrance.
                        for u, v in cells(q, r, 6, 0.07):
                            p.box(f, u, v, y + 0.15, belt - 1.0, -0.3, -0.24, BLACK, "btu")
                        for h in (0.9, 1.9, 2.8):
                            p.box(f, q, r, y + h, y + h + 0.1, -0.3, -0.22, BLACK, "blr")
                    p.box(f, (q + r) / 2 - 0.05, (q + r) / 2 + 0.05, belt + 0.35, head - 0.45, -0.45, -0.34, BLACK, "btu")
                for u in thirds[1:3]:
                    p.lathe(*f.plan(u, 0.05), [(0.24, belt + 0.1), (0.17, belt + 0.4), (0.15, head - 0.6), (0.27, head - 0.2)],
                            7, GRANITE)
        quad(p, f, 0, L, head, T23 + 0.02, GRANITE)
    for a, b in edges(main):
        g = Frame(a, b)
        if g.w[0] < -0.5:
            continue
        back = g.w[0] > 0.5
        if back or p.lod == 2:
            far(p, a, b, lowest(a, b), T23 + 0.02, GRANITE, 5, 2)
            continue
        north = g.w[1] < 0
        if north and b[0] > -199 and a[0] > -201:
            continue
        # Side walls: arched shop windows below, square ones above.
        gl, n = g.length, max(2, round(g.length / 3.4))
        bay = gl / n
        for i in range(n):
            u0, u1, c = bay * i, bay * (i + 1), bay * (i + 0.5)
            y = grade(g, u0, u1)
            lo = deep(g, u0, u1)
            if y + 1.4 < Y23 + 3.0:
                p.arch(g, u0, u1, lo, belt, c - 0.85, c + 0.85, Y23 + 3.2, GRANITE, 0.4, GRANITE, GLASS_PANE, 8, y + 0.4)
                archivolt(p, g, c, Y23 + 3.2, 0.85, 0.3, 0.12, GRANITE)
                for x0, x1 in ((u0, c - 1.15), (c + 1.15, u1)):
                    ashlar(p, g, x0, x1, y, belt - 0.2, GRANITE, 0.75, i)
            else:
                quad(p, g, u0, u1, lo, belt, GRANITE)
                ashlar(p, g, u0, u1, y, belt - 0.2, GRANITE, 0.75, i)
            if y < belt + 1:
                p.openings(g, u0, u1, belt, T23 + 0.02, [(c - 0.8, c + 0.8)], [(belt + 0.7, head - 0.6)], GRANITE, 0.35,
                           reveal=GRANITE)
            else:
                quad(p, g, u0, u1, belt, T23 + 0.02, GRANITE)
    for a, b in edges(annex):
        g = Frame(a, b)
        if g.w[1] > 0.5:
            continue
        lo = lowest(a, b)
        p.wall(a, b, lo, T23 - 1.2, GRANITE)
        if g.w[0] < 0.5 and p.lod == 0:
            for i, (u, v) in enumerate(cells(0, g.length, max(1, round(g.length / 5)), 4.9)):
                ashlar(p, g, u, v, grade(g, u, v), T23 - 1.6, GRANITE, 0.9, i)
        balustrade(p, [a, b], T23 - 1.2, GRANITE, 1.0, 0.7)
    p.cap(annex, T23 - 1.2, ROOF)
    p.cap(main, T23, TRIM)
    if p.lod < 2:
        p.sweep(main, belt - 0.1, [(0, 0), (0.22, 0.05), (0.22, 0.3), (0, 0.35)], GRANITE)
        p.sweep(main, head, [(0, 0), (0.2, 0.3), (0.55, 0.9), (0.55, 1.5), (0, 1.7)], GRANITE)
        dentils(p, [NW, SW], head + 0.1, 0.7, 0.3, 0.5, GRANITE, False)
        balustrade(p, main, T23, GRANITE, 1.1, 1.0, True)
        for x, z in (f.plan(0.5, -0.5), f.plan(L - 0.5, -0.5)):
            y = ground(x, z)
            n = 12 if p.lod == 0 else 7
            body = [(1.6, y - 1), (1.6, y + 0.9), (1.45, y + 1.1)]
            if p.lod == 0:
                k = round((head - y - 1.2) / 0.8)
                h = (head - y - 1.2) / k
                for i in range(k):
                    body += [(1.5, y + 1.2 + h * i), (1.5, y + 1.05 + h * (i + 1)), (1.34, y + 1.1 + h * (i + 1))]
            p.lathe(x, z, body + [(1.35, head), (1.8, head + 0.9), (1.8, head + 1.4), (1.25, T23 + 0.1), (1.25, T23 + 1.5),
                                  (1.4, T23 + 1.6), (1.4, T23 + 1.9), (0, T23 + 2.2)], n, GRANITE, smooth=False)


def tower_23(p):
    ring = tower_ring_23()
    f = F23
    y0, mid, top = T23, T23 + 17.6, T23 + 28.2
    pitch = 3.5
    low_rows = [(y0 + 0.9 + pitch * k, y0 + 2.7 + pitch * k) for k in range(5)]
    high_rows = [(mid + 0.95 + pitch * k, mid + 2.75 + pitch * k) for k in range(3)]
    for i, (a, b) in enumerate(edges(ring)):
        g = Frame(a, b)
        L = g.length
        cut = L < 7
        if p.lod == 2:
            far(p, a, b, y0, mid, CERAMIC, 3.6, 5)
            far(p, a, b, mid, top, CERAMIC, 3.6, 3)
        elif cut:
            c = L / 2
            p.openings(g, 0, L, y0, mid, [(c - 0.75, c + 0.75)], low_rows[:1] + low_rows[4:], CERAMIC, 0.3, reveal=CERAMIC)
            p.openings(g, 0, L, mid, top, [(c - 0.8, c + 0.8)], high_rows, CERAMIC, 0.3, reveal=CERAMIC, sill=TRIM)
        else:
            front = L > 20
            low, high = ("BWBWBWB", "WLWLWLW") if front else ("BGB", "WGW")
            # The fifth floor has round-headed windows.
            apartments(p, g, 0, L, low, y0, mid - 3.5, low_rows[:4], CERAMIC)
            apartments(p, g, 0, L, high, mid, top, high_rows, CERAMIC)
            n = len(low)
            for k in range(n):
                u0, u1 = L * k / n, L * (k + 1) / n
                c = (u0 + u1) / 2
                s = 0.8 if low[k] != "G" else 1.6
                p.arch(g, u0, u1, mid - 3.5, mid, c - s, c + s, mid - 0.9 - s, CERAMIC, 0.3, CERAMIC, GLASS_PANE, 8, mid - 3.3)
                archivolt(p, g, c, mid - 0.9 - s, s, 0.2, 0.1, TRIM, n=8)
                if low[k] == "B":
                    balcony(p, g, c, 2.4, mid - 3.35, BLACK, TRIM, 1.0)
            if p.lod < 2:
                n = len(high)
                pilasters(p, g, [min(max(L * k / n, 0.45), L - 0.45) for k in range(n + 1)], 0.62, mid + 0.5, top - 0.5, 0.24, CERAMIC)
        if cut:
            oriel(p, g, CERAMIC, y0 + 3.4, 3, pitch)
    if p.lod < 2:
        for y in (y0 + 3.2, mid - 0.2):
            p.sweep(ring, y, [(0, 0), (0.3, 0.1), (0.3, 0.35), (0, 0.45)], TRIM)
    eaves(p, ring, top, 1.0, 1.5, CERAMIC, 0.85, 0.42, True)
    p.cap(ring, top + 1.49, ROOF)
    balustrade(p, offset(ring, 0.35), top + 1.5, TRIM, 1.2, 1.2, True)
    inner = offset(ring, -5.2)
    p.prism(inner, top + 1.5, top + 3.4, BLACK, ROOF)
    p.sweep(inner, top + 3.4, [(0, 0), (0.6, 0.1), (0.6, 0.3), (0, 0.4)], BLACK)
    p.cap(inner, top + 3.8, ROOF)
    if p.lod == 0:
        railing(p, inner, top + 3.8, 0.9, 3, closed=True)
        x, z = f.plan(35.6, -7)
        p.beam((x, top + 1.5, z), (x, top + 6.5, z), 0.1, METAL, 3)


def house_23(p):
    podium_23(p)
    tower_23(p)


# ------------------------------------------------------------ 25, the house with the star

Y25 = 82.2
F25 = Frame((-154.8, 24.5), (-167.0, 79.5))
# Wings and tower as measured on the front line: u range, w of the front, eave above Y25.
D25 = 17.6
TOWER = (7.2, 49.1)
AXIS25 = (TOWER[0] + TOWER[1]) / 2
EAVE = Y25 + 46.4
FLOOR = 3.3


def block_25(p, u0, u1, w0, w1, top, parts, out=0.8, high=1.0):
    """Plain walls, cornice and roof of one volume; parts lists the sides drawn elsewhere."""
    f = F25
    ring = rect(f, u0, u1, w0, w1)
    for a, b in edges(ring):
        g = Frame(a, b)
        front = g.w[0] * f.w[0] + g.w[1] * f.w[1] > 0.9
        if front and "f" in parts:
            continue
        yard(p, a, b, lowest(a, b), top, FLOODLIT, 3.9, 1.5, Y25 + 0.9, FLOOR, 1.8, reveal=FLOODLIT)
    eaves(p, ring, top, out, high, FLOODLIT, 1.0, 0.45, True)
    p.cap(ring, top + high - 0.01, ROOF)
    return ring


def rows_25(k0, k1, base=0.95, height=1.8):
    return [(Y25 + FLOOR * k + base, Y25 + FLOOR * k + base + height) for k in range(k0, k1)]


def tower_25(p):
    f = F25
    u0, u1 = TOWER
    front = 1.3
    ring = rect(f, u0, u1, -D25, front)
    g = Frame(f.plan(u0, front), f.plan(u1, front))
    L, c = g.length, g.length / 2
    low = deep(f, u0, u1, -1, 3)
    c0, c1 = c - 9.6, c + 9.6
    block_25(p, u0, u1, -D25, front, EAVE, "f", 1.0, 1.4)
    if p.lod == 2:
        far(p, g.plan(0), g.plan(L), low, EAVE, FLOODLIT, 3.8, 14)
        p.wall(g.plan(c - 5.6, 0.5), g.plan(c + 5.6, 0.5), Y25 + FLOOR * 3 + 0.4, EAVE - 1.2, BRICK, MASONRY, (0, 3), (0, 10), 10)
    else:
        for a, b, pattern in ((0, c0, "WBW"), (c1, L, "WBW")):
            y0 = Y25 + 0.3
            quad(p, g, a, b, low, y0, GRANITE)
            split = Y25 + FLOOR * 9
            apartments(p, g, a, b, pattern, y0, split, rows_25(0, 9), FLOODLIT)
            apartments(p, g, a, b, "WWW", split, EAVE, rows_25(9, 14), FLOODLIT)
            p.box(g, a, b, split - 0.1, split + 0.3, 0, 0.3, TRIM, "b")
        risalit_25(p, g, c, c0, c1, low)
    balustrade(p, offset(ring, 0.5), EAVE + 1.4, TRIM, 1.15, 0.9, True)
    gable_25(p, g, c)
    lantern_25(p)


def risalit_25(p, g, c, c0, c1, low):
    """Middle of the tower: entrance block, stair glazing and three red loggia stacks."""
    h = Frame(g.plan(c0, 0.6), g.plan(c1, 0.6))
    L = h.length
    y3, y9 = Y25 + FLOOR * 3, Y25 + FLOOR * 9.05
    cut = y3 + 0.25
    # Entrance block, a little further forward and wider.
    e = Frame(g.plan(c0 - 2.2, 1.7), g.plan(c1 + 2.2, 1.7))
    EL, em = e.length, e.length / 2
    top = y3 - 0.1
    y = grade(e, em - 3, em + 3)
    p.arch(e, em - 2.6, em + 2.6, low, Y25 + 6.1, em - 1.9, em + 1.9, Y25 + 3.0, FLOODLIT, 0.9, FLOODLIT, GLASS_PANE, 14, y + 0.1)
    archivolt(p, e, em, Y25 + 3.0, 1.9, 0.5, 0.25, TRIM, n=14, legs=2.6)
    oak_door(p, e, em, 1.5, y + 0.1, y + 2.6, -0.8, BRICK)
    for a, b in ((0, em - 2.6), (em + 2.6, EL)):
        p.openings(e, a, b, low, Y25 + 6.1, cells(a + 0.3, b - 0.3, 3, 1.4), [(Y25 + 0.9, Y25 + 2.9), (Y25 + 4.0, Y25 + 5.6)], FLOODLIT, 0.3,
                   reveal=FLOODLIT, sill=TRIM)
    p.openings(e, 0, EL, Y25 + 6.1, top, cells(0.6, EL - 0.6, 7, 1.4), [(Y25 + 7.3, Y25 + 9.2)], FLOODLIT, 0.3, reveal=FLOODLIT, sill=TRIM)
    p.cap(rect(e, 0, EL, -1.7, 0), top, TRIM)
    for u, side in ((0, 1), (EL, -1)):
        x = [e(u, low, -1.7), e(u, low, 0), e(u, top, 0), e(u, top, -1.7)]
        p.face(x if side > 0 else x[::-1], FLOODLIT)
    p.box(e, -0.15, EL + 0.15, top - 0.45, top + 0.1, 0, 0.35, TRIM, "b")
    p.box(e, 0, EL, Y25 + 6.0, Y25 + 6.3, 0, 0.18, TRIM, "blr")
    for a, name in ((em - 7.2, "КІНОТЕАТР"), (em + 7.2, "ДРУЖБА")):
        p.box(e, a - 3.6, a + 3.6, Y25 + 3.05, Y25 + 3.95, 0, 0.2, BLACK, "b")
        p.text(name, e, a, Y25 + 3.26, 0.52, YELLOW, 0.08, 0.26)
    # Shaft: strip, three loggias, strip.
    strip = 2.5
    lo = (L - 2 * strip - 1.6) / 3
    us = [0.8, 0.8 + strip] + [0.8 + strip + lo * k for k in range(1, 4)] + [L - 0.8]
    quad(p, h, 0, 0.8, cut, EAVE, FLOODLIT)
    quad(p, h, L - 0.8, L, cut, EAVE, FLOODLIT)
    quad(p, h, 0.8, L - 0.8, top, cut, FLOODLIT)
    low_rows, high_rows = rows_25(3, 8), rows_25(9, 13)
    for a, b in ((us[0], us[1]), (us[4], us[5])):
        x = (a + b) / 2
        # Tall stair windows, round-headed on every other landing.
        for k in range(3, 9):
            yk = Y25 + FLOOR * k
            p.arch(h, a, b, max(yk, cut), yk + FLOOR if k < 8 else y9, x - 0.85, x + 0.85, yk + 2.05, FLOODLIT, 0.3, FLOODLIT, GLASS_PANE, 8, yk + 0.6)
        p.openings(h, a, b, y9, EAVE, [(x - 0.8, x + 0.8)], [(y9 + 1.2, y9 + 6.4), (y9 + 11.4, y9 + 13.7)], FLOODLIT, 0.3, reveal=FLOODLIT)
        if p.lod == 0:
            disc(p, h, x, y9 + 9.0, 0.6, 0.16, TRIM)
    for i in range(3):
        a, b = us[1 + i], us[2 + i]
        x, half = (a + b) / 2, lo / 2 - 0.42
        back = BRICK if p.lod else FLOODLIT
        sill, lintel = (0.62, 0.45) if p.lod == 0 else (-0.3, 0)
        p.openings(h, a, b, cut, Y25 + FLOOR * 8, [(x - half, x + half)], [(max(r0 - sill, cut + 0.1), r1 + lintel) for r0, r1 in low_rows], back,
                   1.3, reveal=BRICK)
        s = Y25 + FLOOR * 8
        p.arch(h, a, b, s, y9, x - half, x + half, y9 - 0.75 - half, FLOODLIT, 1.3, BRICK, GLASS_PANE, 10, s + 0.35)
        archivolt(p, h, x, y9 - 0.75 - half, half, 0.3, 0.16, TRIM, n=10)
        p.openings(h, a, b, y9, EAVE, [(x - half, x + half)], [(r0 - sill, r1 + lintel) for r0, r1 in high_rows] + [(EAVE - 3.4, EAVE - 0.7)], back, 1.3,
                   reveal=BRICK)
        if p.lod == 0:
            for r0, _ in low_rows[1:] + high_rows + [(s + 0.97, 0)]:
                p.box(h, x - half, x + half, r0 - 0.62, r0 + 0.3, -0.16, -0.02, FLOODLIT, "ulr")
    for u in us[1:5]:
        p.box(h, u - 0.3, u + 0.3, cut + 0.4, y9 - 2.6, 0, 0.26, FLOODLIT, "bu")
        p.box(h, u - 0.3, u + 0.3, y9 + 0.4, EAVE - 0.4, 0, 0.26, FLOODLIT, "bu")
        if p.lod == 0:
            for t in (y9 - 2.5, EAVE - 0.4, EAVE - 3.7):
                p.box(h, u - 0.46, u + 0.46, t - 0.75, t, 0, 0.44, TRIM, "b")
    for y0, o in ((y9 - 0.3, 0.32), (EAVE - 3.75, 0.2), (cut - 0.2, 0.25)):
        p.box(h, 0, L, y0, y0 + 0.4, 0, o, TRIM, "b")
    for u, side in ((0, 1), (L, -1)):
        x = [h(u, cut - 1, -0.6), h(u, cut - 1, 0), h(u, EAVE, 0), h(u, EAVE, -0.6)]
        p.face(x if side > 0 else x[::-1], FLOODLIT)
    eaves(p, [h.plan(0), h.plan(L)], EAVE, 1.0, 1.4, FLOODLIT, 1.0, 0.45)


def gable_25(p, g, c):
    """Segmental pediment with an oculus."""
    y, half, rise = EAVE + 1.4, 9.3, 6.4
    R = (half * half + rise * rise) / (2 * rise)
    span = math.asin(half / R) if rise < half else math.pi / 2
    n = (24, 12, 6)[p.lod]
    arc = lambda rad: [(c + rad * math.sin(-span + 2 * span * i / n), y + rise - R + rad * math.cos(-span + 2 * span * i / n)) for i in range(n + 1)]
    w0, w1 = -3.4, 0.55
    p.box(g, c - half - 0.9, c + half + 0.9, y - 0.2, y + 0.9, w0, w1 + 0.1, FLOODLIT, "u")
    inner, outer = arc(R - 0.9), arc(R)
    p.face([g(*q, w1 - 0.35) for q in inner][::-1], FLOODLIT)
    p.face([g(*q, w0) for q in outer], FLOODLIT)
    for (a, b), (d, e) in zip(edges(inner, False), edges(outer, False)):
        p.face([g(*a, w1 + 0.3), g(*b, w1 + 0.3), g(*e, w1 + 0.3), g(*d, w1 + 0.3)], TRIM)
        p.face([g(*d, w1 + 0.3), g(*e, w1 + 0.3), g(*e, w0), g(*d, w0)], TRIM)
        if p.lod < 2:
            p.face([g(*a, w1 - 0.35), g(*b, w1 - 0.35), g(*b, w1 + 0.3), g(*a, w1 + 0.3)], TRIM)
    if p.lod == 2:
        return
    face = Frame(g.plan(0, w1 - 0.35), g.plan(g.length, w1 - 0.35))
    disc(p, face, c, y + 2.9, 1.65, 0.3, TRIM, 16)
    disc(p, face, c, y + 2.9, 1.2, 0.36, BRICK, 16)
    if p.lod == 0:
        for e in (-0.5, 0, 0.5):
            p.box(face, c + e - 0.05, c + e + 0.05, y + 1.85, y + 3.95, 0.36, 0.42, TRIM, "btu")
            p.box(face, c - 1.05, c + 1.05, y + 2.9 + e - 0.05, y + 2.9 + e + 0.05, 0.36, 0.42, TRIM, "blr")
        # Wheat and banner relief reduced to fanned blocks.
        for side in (-1, 1):
            for k in range(6):
                u, v = c + side * (2.5 + 0.85 * k), y + 1.0
                h = 3.6 - 0.5 * k
                p.beam(face(u - side * 0.5, v, 0.05), face(u + side * 0.25, v + h, 0.05), 0.42, TRIM)
            p.lathe(*face.plan(c + side * 3.3, 0.0), [(0.0, y + 1.1), (0.5, y + 1.8), (0.55, y + 2.4), (0.0, y + 3.1)], 7, TRIM)


def lantern_25(p):
    """Arcaded belvedere, drum, spire and star."""
    f = F25
    cx, cz = f.plan(AXIS25, -8.6)
    half = 5.6
    ring = rect(f, AXIS25 - half, AXIS25 + half, -8.6 - half, -8.6 + half)
    y0, y1, y2 = EAVE + 1.3, EAVE + 8.0, EAVE + 14.2
    y3 = y2 + 3.0
    p.prism(ring, y0, y1, FLOODLIT)
    for a, b in edges(ring):
        g = Frame(a, b)
        L = g.length
        if p.lod == 2:
            far(p, a, b, y1, y2, FLOODLIT, 2.6, 1)
        else:
            quad(p, g, 0, 1.0, y1, y2, FLOODLIT)
            quad(p, g, L - 1.0, L, y1, y2, FLOODLIT)
            bay = (L - 2.0) / 4
            for i in range(4):
                u0 = 1.0 + bay * i
                m, s = u0 + bay / 2, bay / 2 - 0.3
                p.arch(g, u0, u0 + bay, y1, y2, m - s, m + s, y2 - 0.6 - s, FLOODLIT, 0.7, FLOODLIT, None, 10, y1 + 0.5)
                archivolt(p, g, m, y2 - 0.6 - s, s, 0.18, 0.12, TRIM, n=10)
            for u in (0.55, L - 0.55):
                p.box(g, u - 0.6, u + 0.6, y0, y3 + 0.6, 0, 0.35, FLOODLIT, "bu")
            p.box(g, 0, L, y2, y2 + 0.4, 0, 0.4, TRIM, "b")
            p.box(g, 0, L, y1 - 0.3, y1 + 0.15, 0, 0.3, TRIM, "b")
            if p.lod == 0:
                for u, v in cells(1.4, L - 1.4, 7, 0.95):
                    disc(p, g, (u + v) / 2, y2 + 1.6, 0.42, 0.16, TRIM, 8)
                for u, v in cells(1.2, L - 1.2, 11, 0.45):
                    p.box(g, u, v, y3 + 0.5, y3 + 1.35, -0.3, 0.12, TRIM, "u")
        p.wall(a, b, y2, y3, FLOODLIT)
    p.prism(offset(ring, -0.8), y1 + 0.3, y2, BRICK)
    p.sweep(ring, y3, [(0, 0), (0.5, 0.2), (0.5, 0.5), (0, 0.55)], TRIM)
    p.cap(ring, y3 + 0.5, ROOF)
    n = (8, 6, 4)[p.lod]
    for x, z in offset(ring, -0.55):
        p.lathe(x, z, [(0.85, y3 + 0.5), (0.85, y3 + 1.9), (0.5, y3 + 2.2), (0.6, y3 + 2.9), (0.35, y3 + 3.3), (0.5, y3 + 3.9), (0, y3 + 4.5)], n, TRIM)
    n = (16, 10, 6)[p.lod]
    p.lathe(cx, cz, [(3.3, y3 + 0.5), (3.3, y3 + 2.4), (3.7, y3 + 2.7), (3.7, y3 + 3.0), (2.2, y3 + 3.3), (2.0, y3 + 4.8), (1.2, y3 + 5.4),
                     (1.0, y3 + 6.6)], n, TRIM, smooth=False)
    if p.lod == 0:
        for i in range(16):
            t = 2 * math.pi * i / 16
            x, z = cx + 3.4 * math.cos(t), cz + 3.4 * math.sin(t)
            p.beam((x, y3 + 3.0, z), (x, y3 + 3.8, z), 0.3, TRIM)
    top = Y25 + 80.6
    p.lathe(cx, cz, [(0.62, y3 + 6.6), (0.5, y3 + 8.5), (0.7, y3 + 8.7), (0.4, y3 + 9.0), (0.22, y3 + 14), (0.12, top - 1.2), (0, top)],
            (8, 5, 4)[p.lod], METAL)
    star_25(p, cx, cz, top + 1.0)


def star_25(p, x, z, y, r=1.9):
    """Five-pointed star, slightly larger than life so that it reads from the street."""
    u, w = F25.u, F25.w
    at = lambda a, b, d: (x + u[0] * a + w[0] * d, y + b, z + u[1] * a + w[1] * d)
    rim = [(q * math.sin(math.pi * i / 5), q * math.cos(math.pi * i / 5)) for i, q in enumerate([r, r * 0.4] * 5)]
    for a, b in edges(rim):
        p.face([at(0, 0, 0.35), at(*b, 0), at(*a, 0)], METAL)
        p.face([at(0, 0, -0.35), at(*a, 0), at(*b, 0)], METAL)


def wing_25(p, u0, u1, w1, top):
    """Side pavilion: pale pilasters over red loggias."""
    f = F25
    ring = block_25(p, u0, u1, -D25, w1, top, "f", 0.9, 1.1)
    g = Frame(f.plan(u0, w1), f.plan(u1, w1))
    L = g.length
    low = deep(g, 0, L)
    if p.lod == 2:
        far(p, g.plan(0), g.plan(L), low, top, FLOODLIT, 3.0, 10)
        p.wall(g.plan(2.0, 0.1), g.plan(L - 2.0, 0.1), Y25 + FLOOR * 6 + 0.4, top - 0.8, BRICK, MASONRY, (0, 3), (0, 4), 4)
    else:
        quad(p, g, 0, L, low, Y25 + 0.3, GRANITE)
        split, arch = Y25 + FLOOR * 6, Y25 + FLOOR * 5
        apartments(p, g, 0, L, "WLLW", Y25 + 0.3, arch, rows_25(0, 5), FLOODLIT)
        bay = L / 3
        for i in range(3):
            c = bay * (i + 0.5)
            p.arch(g, bay * i, bay * (i + 1), arch, split, c - 0.95, c + 0.95, split - 0.6 - 0.95, FLOODLIT, 0.6, BRICK, GLASS_PANE, 10, arch + 0.5)
            archivolt(p, g, c, split - 1.55, 0.95, 0.25, 0.14, TRIM)
        p.box(g, 0, L, split - 0.1, split + 0.35, 0, 0.35, TRIM, "b")
        for a, b in ((0, 1.6), (L - 1.6, L)):
            quad(p, g, a, b, split, top, FLOODLIT)
        n = 3
        for i in range(n):
            a, b = 1.6 + (L - 3.2) * i / n, 1.6 + (L - 3.2) * (i + 1) / n
            c = (a + b) / 2
            p.openings(g, a, b, split, top, [(c - 0.75, c + 0.75)], [(r0 - 0.4, r1) for r0, r1 in rows_25(6, 10)], BRICK, 0.35, reveal=BRICK)
        pilasters(p, g, [1.2 + (L - 2.4) * i / n for i in range(n + 1)], 0.7, split + 0.4, top - 0.3, 0.45, FLOODLIT)
    balustrade(p, offset(ring, 0.4), top + 1.1, BLACK if p.lod == 0 else TRIM, 0.9, 1.1, True)


def link_25(p, u0, u1, top):
    f = F25
    ring = rect(f, u0, u1, -D25, 0)
    g = Frame(f.plan(u0), f.plan(u1))
    if p.lod == 2:
        far(p, g.plan(0), g.plan(g.length), deep(g, 0, g.length), top, FLOODLIT, 3.3, 9)
    else:
        quad(p, g, 0, g.length, deep(g, 0, g.length), Y25 + 0.3, GRANITE)
        apartments(p, g, 0, g.length, "WW", Y25 + 0.3, top, rows_25(0, 9), FLOODLIT)
    r = Frame(f.plan(u1, -D25), f.plan(u0, -D25))
    yard(p, r.plan(0), r.plan(r.length), lowest(r.plan(0), r.plan(r.length)), top, FLOODLIT, 3.3, 1.5, Y25 + 0.9, FLOOR, 1.8, reveal=FLOODLIT)
    eaves(p, [f.plan(u0), f.plan(u1)], top, 0.5, 0.8, FLOODLIT, 0.9, 0.35)
    quad(p, r, 0, r.length, top, top + 0.8, FLOODLIT)
    p.cap(ring, top + 0.79, ROOF)


def house_25(p):
    a, b = TOWER
    L = F25.length
    wing_25(p, -11.7, 0.0, 2.5, Y25 + 33.6)
    wing_25(p, L, L + 11.8, 3.4, Y25 + 33.6)
    link_25(p, 0.0, a, Y25 + 29.9)
    link_25(p, b, L, Y25 + 29.9)
    tower_25(p)


# ------------------------------------------------------------ Hillside below 25, levels in druzhba.py


def steps(p, at, n, y0, y1, mat, bends=1):
    """Treads from the foot up; at(t) is the left and right end of a tread. The furthest level and the collider are ramps."""
    flat = p.lod < 2
    n = bends if not flat else max(3, n // 3) if p.lod else n
    for i in range(n):
        (a, b), (d, c) = at(i / n), at((i + 1) / n)
        lo, hi = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
        if flat:
            p.face([(a[0], lo, a[1]), (b[0], lo, b[1]), (b[0], hi, b[1]), (a[0], hi, a[1])], mat)
        near = hi if flat else lo
        p.face([(a[0], near, a[1]), (b[0], near, b[1]), (c[0], hi, c[1]), (d[0], hi, d[1])], mat)


def cheek(p, line, tops, lows, thick, mat, rail=False, cope=None):
    """Wall along a plan line with its own height at every point, and a steel handrail."""
    left, right = offset(line, thick / 2, False), offset(line, -thick / 2, False)
    for i in range(len(line) - 1):
        for a, b, k, j in ((left[i], left[i + 1], i, i + 1), (right[i + 1], right[i], i + 1, i)):
            p.face([(a[0], lows[k], a[1]), (b[0], lows[j], b[1]), (b[0], tops[j], b[1]), (a[0], tops[k], a[1])], mat)
        a, b, c, d = left[i], left[i + 1], right[i + 1], right[i]
        p.face([(a[0], tops[i], a[1]), (b[0], tops[i + 1], b[1]), (c[0], tops[i + 1], c[1]), (d[0], tops[i], d[1])], cope or mat)
    for a, b, k in ((right[0], left[0], 0), (left[-1], right[-1], -1)):
        p.face([(a[0], lows[k], a[1]), (b[0], lows[k], b[1]), (b[0], tops[k], b[1]), (a[0], tops[k], a[1])], mat)
    if rail and p.lod == 0:
        bar = [(x, y + 0.55, z) for (x, z), y in zip(line, tops)]
        for a, b in zip(bar, bar[1:]):
            p.beam(a, b, 0.07, METAL, 5)
        for (x, y, z) in bar[:: max(1, len(bar) // 4)]:
            p.beam((x, y - 0.6, z), (x, y, z), 0.05, METAL)


def pedestal(p, u, w, y, half, high, low):
    f = F25
    p.box(f, u - half, u + half, low, y + high, w - half, w + half, GRANITE, "u")
    if p.lod == 0:
        for h, k in ((0.0, 0.1), (high - 0.16, 0.08)):
            p.box(f, u - half - k, u + half + k, y + h, y + h + 0.2, w - half - k, w + half + k, GRANITE)


def lamp_foot(p, u, w, y, half=0.68, high=1.3, low=None):
    """The lamp itself is a street prop."""
    pedestal(p, u, w, y, half, high, y - 1.5 if low is None else low)
    if p.lod < 2:
        p.lathe(*F25.plan(u, w), [(0.5, y + high), (0.52, y + high + 0.2), (0.36, y + high + 0.5), (0.3, y + high + 0.9), (0, y + high + 0.92)], 10, BLACK)


def terrace_25(p):
    """Drive behind the podiums of 23 and 27, the stairs down to the square and up around the curved wall to the cinema."""
    f, c, h = F25, hill.AXIS, hill.HALF
    flat = {0: 12, 1: 6, 2: 4}[p.lod]
    below = lambda u, w: ground(*f.plan(u, w)) - 1
    near, far_off = hill.LANDING
    # Footway to landing, landing, two flights along the wall.
    top = hill.PARAPET - 0.05  # under the edge of the footway
    steps(p, lambda t: (f.plan(c - h, near + (top - near) * t), f.plan(c + h, near + (top - near) * t)), 22, hill.LAND, hill.KERB, PORTAL)
    p.cap(rect(f, c - h, c + h, near, far_off), hill.LAND, PORTAL)
    for side in (-1, 1):
        u0, u1 = c + side * h, hill.FEET[side > 0]
        y1 = hill.flight(u1)
        ends = lambda t: [f.plan(u1 + (u0 - u1) * t, w) for w in ((far_off, near) if side > 0 else (near, far_off))]
        steps(p, ends, round((hill.LAND - y1) / hill.RISE), y1, hill.LAND, PORTAL)
        for w, rise in ((near, 0.7), (far_off, 0.9)):
            us = [u0 + (u1 - u0) * k / flat for k in range(flat + 1)]
            cheek(p, [f.plan(u, w) for u in us], [hill.flight(u) + rise for u in us], [below(u, far_off + 1) for u in us], 0.45, GRANITE, True, PORTAL)
        ws = [hill.PARAPET + 0.6, near]
        cheek(p, [f.plan(u0, w) for w in ws], [hill.descent(w) + 0.7 for w in ws], [hill.LAND - 2] * 2, 0.45, GRANITE, True, PORTAL)
    g = Frame(f.plan(c - h, far_off), f.plan(c + h, far_off))
    L = g.length
    low = deep(g, 0, L, 0.5, 2)
    if p.lod == 2:
        quad(p, g, 0, L, low, hill.LAND, GRANITE)
    else:
        bay = L / 3
        for i in range(3):
            m = bay * (i + 0.5)
            y = grade(g, m - 1.2, m + 1.2) + hill.SQUARE_LIFT
            spring = y + 2.3
            p.arch(g, bay * i, bay * (i + 1), low, hill.LAND, m - 1.05, m + 1.05, spring, GRANITE, 0.7, GRANITE, BLACK, 10, y)
            archivolt(p, g, m, spring, 1.05, 0.45, 0.2, GRANITE)
            for a, b in ((bay * i, m - 1.55), (m + 1.55, bay * (i + 1))):
                ashlar(p, g, a, b, y - 0.3, hill.LAND - 0.4, GRANITE, 0.75, i)
    cheek(p, [g.plan(-0.2, -0.22), g.plan(L + 0.2, -0.22)], [hill.LAND + 1.0] * 2, [hill.LAND - 0.3] * 2, 0.45, GRANITE, False, PORTAL)
    # Drive: kerbs, and a parapet with lamps, urns and iron scrolls over a retaining wall.
    for a, b, w, y in ((-45, 62, 39.5, hill.KERB), (-30, c - 6.1, 33.2, hill.ROAD + 0.2), (c + 6.1, 62, 33.2, hill.ROAD + 0.2),
                       (-12, c - 16.6, 9.6, hill.YARD + 0.12), (c + 16.6, 70, 9.6, hill.YARD + 0.12)):
        p.box(f, a, b, y - 0.5, y + 0.01, w - 0.15, w + 0.15, PORTAL, "u")
    w, y = hill.PARAPET, hill.KERB
    for a, b in ((-5.3, c - h - 0.5), (c + h + 0.5, 68)):
        n = round((b - a) / 4)
        us = [a + (b - a) * k / n for k in range(n + 1)]
        cheek(p, [f.plan(u, w) for u in us], [y + 0.42] * (n + 1), [below(u, w + 0.6) for u in us], 0.5, GRANITE, False, PORTAL)
    stops = [(u, True) for u in hill.LAMPS] + [(66.2, False)]
    for (a, lit), (b, _) in zip(stops, stops[1:]):
        n = 1 if a < c < b else round((b - a) / 3.3)
        for k in range(n):
            u, v = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
            if k:
                pedestal(p, u, w, y, 0.45, 1.05, y - 1.2)
                if p.lod < 2:
                    at = y + 1.05
                    p.lathe(*f.plan(u, w), [(0.3, at), (0.3, at + 0.1), (0.13, at + 0.25), (0.16, at + 0.4), (0.42, at + 0.6), (0.4, at + 1.0), (0.56, at + 1.25),
                                            (0.5, at + 1.25), (0, at + 1.1)], 12 if p.lod == 0 else 6, BLACK)
            if n > 1 and p.lod < 2:
                p.box(f, u, v, y + 0.95, y + 1.02, w - 0.05, w + 0.05, BLACK, "lr")
            if n > 1 and p.lod == 0:
                for l, r in cells(u + 0.5, v - 0.5, 5, 0.44):
                    ring = [f((l + r) / 2 + 0.22 * math.cos(math.pi * q / 4), y + 0.69 + 0.24 * math.sin(math.pi * q / 4), w) for q in range(8)]
                    for q in range(8):
                        p.beam(ring[q], ring[(q + 1) % 8], 0.05, BLACK, 3)
        if lit:
            lamp_foot(p, a, w, y)
    pedestal(p, 66.2, w, y, 0.45, 1.05, y - 1.2)
    # Straight flights up, with walls that step in at the landing.
    for (w0, w1, half), n, y0, y1 in ((hill.WIDE, 13, hill.ROAD, hill.MIDDLE), (hill.NARROW, hill.STEPS - 13, hill.MIDDLE, hill.SPLIT)):
        steps(p, lambda t: (f.plan(c + half, w1 + (w0 - w1) * t), f.plan(c - half, w1 + (w0 - w1) * t))[::-1], n, y0, y1, PORTAL)
    p.cap(rect(f, c - hill.WIDE[2], c + hill.WIDE[2], hill.NARROW[1], hill.WIDE[0]), hill.MIDDLE, PORTAL)
    for side in (-1, 1):
        line = [(hill.NARROW[2], 22.6), (hill.NARROW[2], 26.5), (hill.WIDE[2], 28.2), (hill.WIDE[2], 33.1)]
        cheek(p, [f.plan(c + side * (u + 0.2), v) for u, v in line], [hill.climb(v) + 0.7 for _, v in line],
              [below(c + side * (u + 1), v) for u, v in line], 0.5, GRANITE, True, PORTAL)
        # Around the wall: flight, landing, flight.
        arc = lambda r, a: f.plan(*hill.around(r, side * a))
        r0, r1 = hill.WALL, hill.OUTER
        level = hill.SPLIT
        for a, b, n in hill.ARC:
            sides = (r1, r0) if side > 0 else (r0, r1)
            steps(p, lambda t: [arc(r, a + (b - a) * t) for r in sides][::-1], n, level, level + n * hill.RISE, PORTAL, 4)
            level += n * hill.RISE
        for a, b in ((0, hill.ARC[0][0]), (hill.ARC[0][1], hill.ARC[1][0])):
            m = 2 if p.lod else 4
            for k in range(m):
                q = [arc(r, a + (b - a) * (k + j) / m) for r, j in ((r0, 0), (r1, 0), (r1, 1), (r0, 1))]
                p.cap(oriented(q), hill.spiral((a + b) / 2), PORTAL)
        angles = [15 + 64 * k / flat for k in range(flat + 1)]
        outer = [arc(r1 + 0.2, a) for a in angles]
        tops = [hill.spiral(a) + 0.7 for a in angles]
        cheek(p, outer, tops, [ground(*arc(r1 + 1.2, a)) - 1 for a in angles], 0.5, GRANITE, True, PORTAL)
        u, v = hill.around(r1 + 0.35, side * 80)
        lamp_foot(p, u, v, hill.YARD, low=hill.YARD - 2.5)
    n = {0: 24, 1: 12, 2: 8}[p.lod]
    ring = [f.plan(*hill.around(hill.WALL - 0.25, 79 - 158 * k / n)) for k in range(n + 1)]
    cheek(p, ring, [hill.YARD + 0.45] * (n + 1), [hill.SPLIT - 1] * (n + 1), 0.5, GRANITE, False, PORTAL)
    if p.lod == 0:
        for i, (a, b) in enumerate(edges(ring, False)):
            g = Frame(b, a)
            ashlar(p, g, 0, g.length, hill.SPLIT, hill.YARD + 0.05, GRANITE, 0.42, i, 0.12)
    # Yard of number 8, held above the drive.
    line = [(-48.7, 27.3), (-46, 30.8), (-47.6, 34.9), (-62, 36.1), (-76, 37.3), (-90, 38.4), (-104, 39.6)]
    around = [[ground(*f.plan(u + a, v + b)) for a, b in ((-1.2, 0), (1.2, 0), (0, -1.2), (0, 1.2))] for u, v in line]
    cheek(p, [f.plan(*q) for q in line], [max(ys) + 0.5 for ys in around], [min(ys) - 1 for ys in around], 0.5, GRANITE, False, PORTAL)
    # The parapet wall turns to the corner of either podium.
    for u, v in ((-5.2, 44.0), (67.9, 44.8)):
        cheek(p, [f.plan(u, hill.PARAPET), f.plan(u, v)], [hill.KERB + 0.42] * 2, [58] * 2, 0.5, GRANITE, False, PORTAL)


def kh_metro_side(lod):
    p = Part(f"kh_metro_side_lod{lod}", lod, 43)
    metro_house(p)
    house_21(p)
    house_23(p)
    house_25(p)
    terrace_25(p)
    return p


def kh_metro_side_collider():
    p = Part("kh_metro_side_collider", 2)
    f = F19
    L = f.length
    # The street level is recessed, so the storeys above are a separate box.
    solid(p, [f.plan(0, -3.0), f.plan(L, -3.0), (-138.6, -212.4), (-136.5, -221.8), (-83.6, -209.9), (-73.4, -255.4)], Y19 + 20.4)
    p.prism(rect(f, 4.7, L - 5.7, -3.0, 0.55), Y19 + 5.4, Y19 + 13.9, SOLID, SOLID, SOLID)
    for u0, u1 in ((0, 4.7), (L - 5.7, L)):
        p.prism(rect(f, u0, u1, -3.0, 0), 62, Y19 + 20.4, SOLID, SOLID)
    p.prism(rect(f, 4.2, L - 4.5, -3.0, 1.7), Y19 + 19.0, Y19 + 20.4, SOLID, SOLID, SOLID)
    f, D, top = F21, D21, E21 + 1.5
    L, c = f.length, ARCH_U
    piers = [0, SMALL[0][0] + 0.7, SMALL[0][1] - 0.7, c - 4.0, c + 4.0, SMALL[1][0] + 0.7, SMALL[1][1] - 0.7, L]
    for a, b in zip(piers[::2], piers[1::2]):
        p.prism(rect(f, a, b, -D, 0.3 if b - a < 5 else 0), 62, 75, SOLID)
    for a, b in SMALL:
        p.prism(rect(f, a, b, -D, 0), 74.4, 80, SOLID, None, SOLID)
    p.prism(rect(f, 0, SMALL[0][0], -D, 0), 75, 80, SOLID)
    p.prism(rect(f, SMALL[1][1], L, -D, 0), 75, 80, SOLID)
    for a, b in ((SMALL[0][1], c - 4.0), (c + 4.0, SMALL[1][0])):
        p.prism(rect(f, a, b, -D, 0), 75, 80, SOLID)
    p.prism(rect(f, 0, L, -D, 0), 79.6, top, SOLID, SOLID, SOLID)
    ramp(p, f, c - 4.0, c + 4.0, -1.0, -D)
    for a, b in SMALL:
        ramp(p, f, a + 0.7, b - 0.7, -1.0, -D)
    for u0, u1, y in ((3.0, 30.0, 70.0), (66.0, 129.0, 72.4)):
        p.prism(rect(f, u0, u1, 0, 1.7), 62, y, SOLID, SOLID)
    solid(p, [(-205.5, -68.8), (-189.3, -65.3), (-182.8, -64.0), (-180.3, -75.8), (-203.0, -80.6)], top)
    solid(p, [(-165.9, -182.9), (-156.1, -180.8), (-153.4, -192.9), (-166.0, -195.6)], top)
    solid(p, [(-152.2, -198.9), (-164.7, -201.6), (-166.0, -195.6), (-153.4, -192.9)], 84.6)
    solid(p, plan(114571672), T23)
    solid(p, plan(147323153), T23 - 1.2)
    ring = tower_ring_23()
    p.prism(ring, T23 - 1, T23 + 29.7, SOLID, SOLID)
    p.prism(offset(ring, -5.2), T23 + 29.7, T23 + 32, SOLID, SOLID)
    f = F25
    L = f.length
    for u0, u1, w1, y in ((-11.7, 0, 2.5, 34.7), (L, L + 11.8, 3.4, 34.7), (0, TOWER[0], 0, 30.7), (TOWER[1], L, 0, 30.7),
                          (*TOWER, 1.3, 47.8)):
        solid(p, rect(f, u0, u1, -D25, w1), Y25 + y)
    p.prism(rect(f, AXIS25 - 11.8, AXIS25 + 11.8, 1.3, 3.0), 78, Y25 + 9.8, SOLID, SOLID)
    p.prism(rect(f, AXIS25 - 7.5, AXIS25 + 7.5, -2.1, 1.6), EAVE + 1.4, EAVE + 5.8, SOLID, SOLID)
    p.prism(rect(f, AXIS25 - 5.6, AXIS25 + 5.6, -14.2, -3.0), EAVE + 1.4, EAVE + 17.7, SOLID, SOLID)
    p.lathe(*f.plan(AXIS25, -8.6), [(3.3, EAVE + 17.7), (2.0, EAVE + 22), (0.4, EAVE + 26), (0, Y25 + 81)], 5, SOLID)
    terrace_25(p)
    return p


MODELS = {
    "kh_banks": (kh_banks, kh_banks_collider),
    "kh_city_hall": (kh_city_hall, kh_city_hall_collider),
    "kh_metro_side": (kh_metro_side, kh_metro_side_collider),
}
