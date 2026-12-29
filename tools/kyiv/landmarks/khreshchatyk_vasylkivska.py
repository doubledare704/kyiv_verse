"""Velyka Vasylkivska, even side: Shevchenka Boulevard to the Little Passage."""

import math
import random

from khreshchatyk_kit import (BLACK, BROWN, CERAMIC, CREAM, GLASS_PANE, LIT, PINK, RED, WHITE, pilasters, plan)
from khreshchatyk_south import (aprons, at, backs, balusters, bow, chimneys, corbels, facade, hood, hull, keystones,
                                ledge, pane, pipes, quad, quoins, rocks, seg, street, tidy, tunnel, words)
from kit import PALETTE, Frame, Part, cells, dist, edges, ground, lerp, offset, oriented
from maidan import BLUE, GRANITE, METAL, ROOF, SPRUCE, TILE, YELLOW, balcony, column, lowest, parapet, slope_roof

# Read from photographs and slightly greyed, as the sunset light warms everything.
PAINT = dict(terra="b0683f", umber="a4865c", ash="9d9a92", mint="7fb39a", moss="5c8f77", amber="d2994a", lemon="d6bf82",
             basalt="6b6864", honey="c5965d", chalk="d6d0c4", hazel="a17a57")
PALETTE.update({f"landmark_paint_vv_{k}": v for k, v in PAINT.items()})
TERRA, UMBER, ASH, MINT, MOSS, AMBER, LEMON, BASALT, HONEY, CHALK, HAZEL = (f"landmark_paint_vv_{k}" for k in PAINT)


# ------------------------------------------------------------------ helpers


def storeys(y, pitch, n, cols, sill=0.9, height=1.8, crown="flat"):
    """Equal floors for `facade`; crown may differ per floor."""
    crowns = [crown] * n if crown is None or isinstance(crown, str) else crown
    return [(y + pitch * k, y + pitch * (k + 1), cols, y + pitch * k + sill, y + pitch * k + sill + height, crowns[k])
            for k in range(n)]


def cut(ring, x, z, before, after=None):
    """Chamfer the corner nearest to a plan point."""
    i = min(range(len(ring)), key=lambda k: dist(ring[k], (x, z)))
    a, p, b = ring[i - 1], ring[i], ring[(i + 1) % len(ring)]
    after = after or before
    return ring[:i] + [lerp(p, a, before / dist(p, a)), lerp(p, b, after / dist(p, b))] + ring[i + 1:]


def conditioners(p, f, spots):
    """Outdoor units hung under windows at (u, y)."""
    if p.lod == 0:
        for u, y in spots:
            p.box(f, u - 0.42, u + 0.42, y - 0.3, y + 0.3, 0.06, 0.4, CHALK, "b")
            p.box(f, u - 0.32, u + 0.12, y - 0.22, y + 0.22, 0.4, 0.42, BASALT, "b")


def gable(p, f, y0, line, depth, mat, roof=ROOF, w=0.0):
    """Wall slab over the eaves; line lists its (u, y) top from left to right."""
    (a, ya), (b, yb) = line[0], line[-1]
    ring = [(a, y0), (b, y0), *[q for q in line[::-1] if q[1] > y0 + 0.01]]
    p.face([f(*q, w) for q in ring], mat)
    p.face([f(*q, w - depth) for q in ring[::-1]], mat)
    for q, s in zip(line, line[1:]):
        p.face([f(*q, w), f(*s, w), f(*s, w - depth), f(*q, w - depth)], roof)
    if ya > y0:
        p.face([f(a, y0, w - depth), f(a, y0, w), f(a, ya, w), f(a, ya, w - depth)], mat)
    if yb > y0:
        p.face([f(b, y0, w), f(b, y0, w - depth), f(b, yb, w - depth), f(b, yb, w)], mat)


def portal(p, f, u0, u1, top, half, spring, wall, trim=None, rise=None, glass=GLASS_PANE, sill=0.0, width=0.5, leaf=None,
           mullions=2, out=0.16):
    """Ground floor bay with an arched opening; spring is measured from the pavement."""
    y0 = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4))) + 0.05
    rise = half if rise is None else rise
    c, spring = (u0 + u1) / 2, min(y0 + spring, top - rise - 0.25)
    quad(p, f, u0, u1, lowest(f.plan(u0), f.plan(u1)), y0, GRANITE)
    bow(p, f, u0, u1, y0, top, c - half, c + half, y0 + sill, spring, rise, wall, 0.45, glass, rise < half * 0.7, mullions + 1)
    if p.lod:
        return
    if leaf:
        quad(p, f, c - half, c + half, y0, spring, leaf, -0.42)
        for s in (-1, 1):
            p.box(f, c + s * half / 2 - half * 0.33, c + s * half / 2 + half * 0.33, y0 + 0.3, spring - 0.25, -0.42, -0.36, leaf, "b")
        p.box(f, c - 0.03, c + 0.03, y0, spring, -0.42, -0.37, BLACK, "btu")
    else:
        for i in range(1, mullions + 1):
            u = c - half + 2 * half * i / (mullions + 1)
            p.box(f, u - 0.05, u + 0.05, y0 + sill, spring, -0.45, -0.36, BROWN, "btu")
    p.box(f, c - half, c + half, spring - 0.06, spring + 0.06, -0.45, -0.34, BROWN, "blr")
    if trim:
        hood(p, f, c - half, c + half, spring, rise, trim, width, out, rise < half * 0.7, 10)
        for s in (-1, 1):
            a, b = sorted((c + s * half, c + s * (half + width)))
            p.box(f, a, b, y0, spring, 0, out, trim, "bu")


def ivy(p, f, patches, seed=3):
    """Climbing leaves over (u0, u1, y0, y1, count) patches."""
    if p.lod == 2:
        return
    rnd = random.Random(seed)
    for u0, u1, y0, y1, n in patches:
        for _ in range(n if p.lod == 0 else n // 6):
            u, y = rnd.triangular(u0, u1), rnd.uniform(y0, y1)
            r, t, w = rnd.uniform(0.25, 0.5) * (1.8 if p.lod else 1), rnd.uniform(0, 2), rnd.uniform(0.05, 0.22)
            p.face([f(u + r * math.cos(t + k * math.pi / 2), y + r * math.sin(t + k * math.pi / 2), w + 0.12 * (k % 2))
                    for k in range(4)], SPRUCE)


def roof_frame(p, f, u0, u1, y, height, w, mat=ROOF):
    """Bare steel lattice that carried roof lettering."""
    if p.lod < 2:
        n = max(2, round((u1 - u0) / 1.6))
        for i in range(n + 1):
            u = u0 + (u1 - u0) * i / n
            p.beam(f(u, y, w), f(u, y + height, w), 0.09, mat)
        for k in range(1, 4 if p.lod == 0 else 2):
            p.beam(f(u0, y + height * k / 3, w), f(u1, y + height * k / 3, w), 0.08, mat)


def board(p, f, u0, u1, y0, y1, mat, value=None, size=0.45, ink=LIT, w=0.0, out=0.16):
    """Flat sign panel with lettering."""
    if p.lod < 2:
        p.box(f, u0, u1, y0, y1, w, w + out, mat, "b")
    if value:
        words(p, value, f, (u0 + u1) / 2, (y0 + y1) / 2 - size * 0.42, size, ink, w + out + 0.02)


def deck(p, ring, y, roof=ROOF, wall=None, rise=0.9, inset=3.0):
    """Roof behind the cornice: a low hipped sheet, or a flat deck with a parapet."""
    if wall:
        p.cap(ring, y, roof)
        if p.lod < 2:
            parapet(p, ring, y, rise, wall)
    else:
        slope_roof(p, ring, y, inset, rise, roof)


# ------------------------------------------------------------- 2 to 10


def ring_2():
    return tidy(plan(43100998))


def house_2(p):
    """Eight rows of ceramic over a granite arcade, terracotta frieze under the cornice."""
    ring, D = ring_2(), 64.7
    y, pitch = D + 5.0, 3.3
    band = y + 6 * pitch
    top = band + 3.5
    fronts = [seg(ring, -364, 336), seg(ring, -369, 317.4)]
    for k, e in enumerate(fronts):
        f = Frame(*e)
        L = f.length
        n = [11, 6][k]
        cols = cells(0.7, L - 0.7, n, 1.45)
        facade(p, f, 0, L, storeys(y, pitch, 6, cols, 0.95, 1.75, ["ledge", "flat", None, None, "flat", None]), CERAMIC, CREAM)
        facade(p, f, 0, L, [(band, top, cols, band + 0.95, top - 0.8, "flat")], TERRA, CREAM, CREAM)
        mids = [0.5, *[(a[1] + b[0]) / 2 for a, b in zip(cols, cols[1:])], L - 0.5]
        if p.lod < 2:
            for u in mids:
                p.box(f, u - 0.32, u + 0.32, band + 0.75, top - 0.6, 0, 0.1, CREAM, "b")
        quoins(p, f, 0, 0.55, y, band, CREAM, 0.7)
        quoins(p, f, L - 0.55, L, y, band, CREAM, 0.7)
        ledge(p, f, 0, L, y - 0.45, 0.45, 0.35, ASH)
        ledge(p, f, 0, L, band - 0.2, 0.45, 0.35, CREAM)
        ledge(p, f, 0, L, top - 0.3, 0.8, 0.95, CREAM)
        corbels(p, f, 0.2, L - 0.2, top - 0.75, 0.62, 0.28, 0.45, 0.6, CREAM)
        for i, j in ([(1, 1), (1, 3), (5, 2), (5, 4), (9, 1), (9, 3)] if k == 0 else [(1, 2), (1, 4), (4, 2), (4, 4)]):
            balcony(p, f, sum(cols[i]) / 2, 2.3, y + pitch * j + 0.1, BLACK, CREAM, 0.95)
        for i in (range(1, n, 3)):
            balcony(p, f, sum(cols[i]) / 2, 2.6, band + 0.15, BLACK, CREAM, 0.8)
        conditioners(p, f, [(cols[i][0] - 0.2, y + pitch * j + 0.55) for i, j in ((2, 0), (3, 3), (0, 2), (n - 1, 4), (4, 1))])
        signs = [["ВЗУТТЯ", None, "СУВЕНІРИ", None, "КАВ'ЯРНЯ", "МОБІЛОЧКА"], ["АПТЕКА", None, "КНИГИ"]][k]
        m = len(signs)
        street(p, f, y - 0.4, BASALT, [
            (L * i / m, L * (i + 1) / m, "shop", dict(sign=s, size=0.42, door=i % 2 == 0, fascia=[BLACK, ASH, RED][i % 3]))
            for i, s in enumerate(signs)])
        for i in range(m + 1):
            u = min(max(L * i / m, 0.3), L - 0.3)
            x, z = f.plan(u, 0.32)
            column(p, x, z, ground(x, z) - 0.3, y - 0.45, 0.32, ASH, n=8)
    backs(p, ring, fronts, top + 0.5, CERAMIC, D + 6, pitch, [(-374, 350.7)], height=1.8)
    deck(p, ring, top + 0.5, ROOF, CERAMIC, 0.7)
    f = Frame(*fronts[1])
    roof_frame(p, f, 2, f.length - 2, top + 0.5, 3.0, -1.6)


def ring_4():
    return tidy(plan(43101000))


def house_4(p):
    """Three historic storeys in buff brick with white stucco trim and a shop half painted dark."""
    ring, D = ring_4(), 64.9
    front = seg(ring, -370, 363)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.5, 4.05
    top = y + 2 * pitch + 0.7
    left, mid, right = at([1.6, 3.7, 5.8, 7.9], 1.15), at([10.2, 11.6], 1.0), at([14.0, 16.2, 18.4, 20.6], 1.15)
    cols = left + mid + right
    facade(p, f, 0, L, [(y, y + pitch, cols, y + 0.9, y + 3.0, "pediment"),
                        (y + pitch, top, cols, y + pitch + 0.8, y + pitch + 2.75, "ledge")], HONEY, WHITE, WHITE)
    aprons(p, f, cols, y + 0.2, y + 0.75, WHITE)
    keystones(p, f, cols, y + pitch + 2.85, WHITE)
    pilasters(p, f, [0.4, 9.1, 12.75, L - 0.4], 0.55, y, top - 0.2, 0.18, WHITE)
    for v, h, o in ((y - 0.3, 0.35, 0.28), (y + pitch - 0.1, 0.35, 0.25), (top - 0.1, 0.75, 0.75)):
        ledge(p, f, 0, L, v, h, o, WHITE)
    corbels(p, f, 0.2, L - 0.2, top - 0.5, 0.55, 0.2, 0.42, 0.42, WHITE)
    # Attic walls over the ends and the pair in the middle, open balusters between.
    for u0, u1, h in ((0, 2.2, 1.1), (9.0, 12.9, 1.8), (L - 2.2, L, 1.1)):
        p.box(f, u0, u1, top + 0.65, top + 0.65 + h, -0.5, 0.12, HONEY, "u", WHITE)
    balusters(p, f, 2.2, 9.0, top + 0.65, 0.85, WHITE, 0.05, 0.5, 3.4)
    balusters(p, f, 12.9, L - 2.2, top + 0.65, 0.85, WHITE, 0.05, 0.5, 3.4)
    if p.lod < 2:
        gable(p, f, top + 2.45, [(9.0, top + 2.45), (10.95, top + 3.4), (12.9, top + 2.45)], 0.5, WHITE, WHITE, 0.12)
    street(p, f, y - 0.25, BASALT, [
        (0, 5.0, "shop", dict(mat=HONEY, sign="КОФЕ ТАЙМ", size=0.5, fascia=RED, awning=RED, ink=WHITE)),
        (5.0, 9.2, "shop", dict(mat=HONEY, awning=RED, fascia=RED, door=True)),
        (9.2, 12.8, "door", dict(width=2.0, height=3.4, leaf=BROWN)),
        (12.8, 17.6, "shop", dict(fascia=None, pier=0.9)), (17.6, L, "shop", dict(fascia=None, pier=0.9, door=True))])
    backs(p, ring, (front,), top + 0.6, HONEY, D + 5.2, pitch, [(-379, 372.7), (-375, 350.5)], height=1.9)
    deck(p, ring, top + 0.6, METAL, None, 1.8, 4.0)
    chimneys(p, f, [(4, 4), (11, 5), (18, 4)], top + 2.2, HONEY)
    pipes(p, f, (0.12, L - 0.12), y, top)


def ring_6():
    return tidy(plan(43100999))


def house_6(p):
    """Writers' house: yellow brick over cyclopean granite arches, timber oriels, black bracketed eaves."""
    ring, D = ring_6(), 64.7
    front = seg(ring, -376, 395)
    f = Frame(*front)
    L, y, pitch = f.length, D + 5.6, 3.3
    top = y + 5 * pitch
    bays = [3.6, 15.6, 27.7, 39.7]
    plain = [b + d for b in bays[:3] for d in (3.4, 6.0, 8.6)]
    cols = sorted(at(plain, 1.45) + at([b + s for b in bays for s in (-0.85, 0.85)], 1.3))
    facade(p, f, 0, L, storeys(y, pitch, 5, cols, 0.85, 1.75, None), UMBER, None, BASALT)
    for b in bays:
        # Oriel through the fourth and fifth floors on stepped brackets, with an open deck above.
        lo, hi = y + 2 * pitch + 0.15, y + 4 * pitch
        half = 1.75
        if p.lod < 2:
            plank = [(-half, 0), (-half + 0.45, 1.05), (half - 0.45, 1.05), (half, 0)]
            rim = [f.plan(b + u, w) for u, w in plank]
            p.prism(rim, lo, hi, BROWN, closed=False)
            for v in (lo, hi):
                p.cap(rim, v, BROWN, v == hi)
            for (a, c) in edges(rim, False):
                g = Frame(a, c)
                n = 3 if g.length > 2 else 1
                for j in range(2):
                    v = lo + pitch * j
                    for l, r in cells(0.08, g.length - 0.08, n, (g.length - 0.16) / n - 0.16):
                        pane(p, g, l, r, v + 0.95, v + 2.75, 0.03)
                        if p.lod == 0:
                            p.box(g, l, r, v + 0.15, v + 0.75, 0, 0.05, UMBER, "b")
            if p.lod == 0:
                p.sweep(rim, lo - 0.55, [(-0.55, 0), (0.0, 0.4), (0.12, 0.45), (0.12, 0.62)], BROWN, False)
                p.sweep(rim, lo + pitch - 0.12, [(0, 0), (0.12, 0.05), (0.12, 0.2), (0, 0.25)], BROWN, False)
                for s in (-1.2, 1.2):
                    p.box(f, b + s - 0.1, b + s + 0.1, lo - 1.0, lo - 0.1, 0, 0.7, BROWN, "bt")
        else:
            p.box(f, b - half, b + half, lo, hi, 0, 1.0, BROWN, "b")
        balcony(p, f, b, 3.6, hi + 0.18, BLACK, BROWN, 1.15)
        balcony(p, f, b, 4.0, y + pitch + 0.1, BLACK, BROWN, 1.1)
        if p.lod == 0:
            for i in range(7):
                p.box(f, b - 1.85 + 0.6 * i, b - 1.73 + 0.6 * i, y + pitch - 0.38, y + pitch - 0.06, 0, 0.95, BROWN, "bt")
            p.box(f, b - 1.9, b + 1.9, top - 0.75, top - 0.55, 0, 1.2, BROWN, "b")
    # Eaves: deep black soffit on paired brackets.
    ledge(p, f, 0, L, top - 0.1, 0.3, 0.35, BROWN)
    corbels(p, f, 0.15, L - 0.15, top + 0.2, 0.55, 0.22, 0.5, 1.0, BROWN)
    p.box(f, 0, L, top + 0.7, top + 1.0, 0, 1.45, BROWN, "b")
    if p.lod == 0:
        p.box(f, 0, L, top + 1.0, top + 1.5, 1.2, 1.4, BLACK, "u")
    quad(p, f, 0, L, top, top + 0.75, BROWN)
    # Ground floor: portal bays with rough voussoirs between rock-faced piers.
    lift = y - 0.0
    arches = [(6.4, 13.2), (13.2, 20.0), (20.0, 26.8), (26.8, 33.6), (33.6, 40.2)]
    for i, (a, b) in enumerate(arches):
        portal(p, f, a, b, lift, 2.05, 2.7, UMBER, BASALT, sill=0.0 if i in (1, 4) else 0.35, width=0.8, out=0.3, mullions=3)
        for u0, u1 in ((a, (a + b) / 2 - 2.85), ((a + b) / 2 + 2.85, b)):
            g = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4)))
            quad(p, f, u0, u1, g + 0.05, g + 2.9, BASALT, 0.02) if p.lod < 2 else None
            rocks(p, f, u0, u1, g, g + 2.9, BASALT, 0.72, 1.0)
    for a, b, w in ((0, 6.4, 3.6), (40.2, L, 1.6)):
        g = max(ground(*f.plan(a, 0.4)), ground(*f.plan(b, 0.4))) + 0.05
        c = (a + b) / 2
        quad(p, f, a, b, lowest(f.plan(a), f.plan(b)), g, GRANITE)
        p.openings(f, a, b, g, lift, [(c - w / 2, c + w / 2)], [(g + 0.02, g + 3.2)], BASALT, 0.7, BLACK, RED)
        for u0, u1 in ((a, c - w / 2), (c + w / 2, b)):
            rocks(p, f, u0, u1, g, g + 3.2, BASALT, 0.72, 1.0)
        rocks(p, f, max(a, c - w / 2 - 0.5), min(b, c + w / 2 + 0.5), g + 3.2, g + 4.3, BASALT, 1.1, 0.5, (0.2, 0.34))
        if p.lod == 0 and w > 2:
            for i in range(9):
                u = c - w / 2 + w * i / 8
                p.box(f, u - 0.03, u + 0.03, g, g + 3.0, -0.5, -0.44, METAL, "btu")
    words(p, "книгарня", f, 14.6, y - 0.15, 0.62, METAL, 0.22)
    words(p, "письменників", f, 27.2, y - 0.15, 0.62, METAL, 0.22)
    if p.lod < 2:
        n = 12
        g = Frame(f.plan(30.3, 0.2), f.plan(30.3, 1.4))
        for s in (1, -1):
            star = [g(0.75 + s * 0.72 * k * math.cos(math.pi * i / n), D + 4.4 + 0.72 * k * math.sin(math.pi * i / n), 0.03 * s)
                    for i in range(2 * n) for k in [1 if i % 2 else 0.78]]
            p.face(star if s > 0 else star, BLUE)
        words(p, "СЯЙВО", g, 0.75, D + 4.45, 0.26, WHITE, 0.05)
        words(p, "КНИГИ", g, 0.75, D + 4.1, 0.26, WHITE, 0.05)
    conditioners(p, f, [(u + 1.15, y + pitch * k + 0.5) for u, k in zip(plain * 2, (0, 1, 3, 2, 0, 4, 1, 2, 0, 3, 4, 1))])
    backs(p, ring, (front,), top + 1.0, UMBER, D + 6.4, pitch, [(-387, 415), (-379, 372.8)], height=1.8)
    slope_roof(p, ring, top + 1.0, 4.5, 2.4, TILE)
    pipes(p, f, (0.15, 21.7, L - 0.15), D + 1, top)
    if p.lod == 0:
        for u in range(4, 42, 5):
            p.box(f, u, u + 1.1, top + 1.5, top + 2.6, -2.8, -1.4, METAL, "bu")


def ring_8():
    return tidy(plan(43101001))


def house_8(p):
    """Water resources agency: grey stucco, stone balustrades, five arched windows and corner pinnacles."""
    ring, D = ring_8(), 63.9
    front = seg(ring, -383, 427.6)
    f = Frame(*front)
    L, y, pitch = f.length, D + 7.9, 3.6
    axes = [3.1 + 4.12 * i for i in range(5)]
    cols, small = at(axes, 1.6), at(axes, 1.35)
    top = y + 4 * pitch
    facade(p, f, 0, L, [(D + 4.5, y, cols, D + 5.2, D + 7.0, None), *storeys(y, pitch, 2, cols, 0.6, 2.2, [None, None]),
                        (y + 2 * pitch, y + 3 * pitch, cols, y + 2 * pitch + 0.3, y + 3 * pitch - 0.45, "arch"),
                        (y + 3 * pitch, top, small, y + 3 * pitch + 1.0, top - 0.9, None)], ASH, ASH, ASH)
    if p.lod == 0:
        n = 6
        for i in range(n):
            v = D + 4.5 + (y - D - 4.5) * i / n
            p.box(f, 0, L, v + 0.02, v + 0.06, 0, 0.05, BASALT, "blr")
    ledge(p, f, 0, L, D + 4.3, 0.3, 0.22, ASH)
    ledge(p, f, 0, L, y - 0.25, 0.3, 0.25, ASH)
    ledge(p, f, 0, L, y + 3 * pitch - 0.05, 0.25, 0.2, ASH)
    ledge(p, f, 0, L, top - 0.1, 0.7, 0.85, ASH)
    corbels(p, f, 0.2, L - 0.2, top - 0.45, 0.6, 0.22, 0.4, 0.45, ASH)
    quoins(p, f, 0, 0.9, y, top - 0.3, ASH, 0.7, 0.1)
    quoins(p, f, L - 0.9, L, y, top - 0.3, ASH, 0.7, 0.1)
    # Long third-floor balcony and five small ones under the arches.
    a, b = axes[0] - 1.6, axes[-1] + 1.6
    p.box(f, a, b, y + 0.02, y + 0.26, 0, 1.15, ASH, "b")
    balusters(p, f, a, b, y + 0.26, 0.95, ASH, 1.15, 0.42, 4.1)
    for u in axes:
        v = y + 2 * pitch - 0.05
        if p.lod < 2:
            p.box(f, u - 1.2, u + 1.2, v, v + 0.2, 0, 0.95, ASH, "b")
            balusters(p, f, u - 1.2, u + 1.2, v + 0.2, 0.85, ASH, 0.95, 0.4, 2.4)
        if p.lod == 0:
            for s in (-0.8, 0.8):
                p.box(f, u + s - 0.13, u + s + 0.13, v - 0.7, v, 0, 0.6, ASH, "bt")
            for s in (-1.3, 1.3):
                p.box(f, u + s - 0.13, u + s + 0.13, y - 0.6, y + 0.02, 0, 0.8, ASH, "bt")
    balusters(p, f, 1.0, L - 1.0, top + 0.6, 0.95, ASH, 0.0, 0.5, 4.1)
    for u in (0.5, L - 0.5):
        p.box(f, u - 0.45, u + 0.45, top + 0.6, top + 1.9, -0.8, 0.1, ASH, "u")
        if p.lod < 2:
            p.lathe(*f.plan(u, -0.35), [(0.36, top + 1.9), (0.42, top + 2.1), (0.2, top + 2.4), (0.26, top + 2.8), (0.05, top + 4.2),
                                        (0, top + 4.3)], 6, ASH)
    street(p, f, D + 4.4, ASH, [
        (0, 5.1, "shop", dict(fascia=None, pier=1.0)), (5.1, 9.3, "door", dict(width=2.0, height=3.3, leaf=BROWN, frame=ASH)),
        (9.3, 13.4, "shop", dict(fascia=None, pier=0.8)), (13.4, L, "shop", dict(sign="PEOPLEnet", fascia=BLUE, ink=WHITE, size=0.6, door=True))])
    if p.lod == 0:
        for u0, u1 in ((0.05, 0.95), (8.6, 10.0), (12.7, 13.7), (L - 0.35, L - 0.02)):
            g = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4)))
            quoins(p, f, u0, u1, g + 0.4, D + 4.2, ASH, 0.62, 0.12)
    backs(p, ring, (front,), top + 0.6, ASH, D + 5.2, pitch, [(-394, 436.7), (-389, 414.6)], height=1.9)
    slope_roof(p, ring, top + 0.6, 5.0, 2.6, METAL)
    pipes(p, f, (0.14, L - 0.14), D + 1, top)


def ring_10():
    return cut(tidy(plan(43100994)), -394.7, 476.4, 2.1)


def house_10(p):
    """Faler house: mint stucco around the bend, corner bay under a silver lantern."""
    ring, D = ring_10(), 63.0
    long, short, nose = seg(ring, -389.5, 456), seg(ring, -403, 485), seg(ring, -394.9, 476.0)
    y, pitch = D + 4.6, 4.0
    top = y + 2 * pitch + 0.3

    def front(e, groups, arched):
        f = Frame(*e)
        L = f.length
        cols, stops, u = [], [0.0], 0.0
        unit = L / sum(1.35 if g == 0 else g for g in groups)
        for g in groups:
            if g == 0:
                cols.append(("arch", u + unit * 0.675))
                u += unit * 1.35
            else:
                cols += [("sash", u + unit * (i + 0.5)) for i in range(g)]
                u += unit * g
            stops.append(u)
        sash, bows = at([c for k, c in cols if k == "sash"], 1.15), at([c for k, c in cols if k == "arch"], 1.7)
        for u0, u1, g in zip(stops, stops[1:], groups):
            some = bows if g == 0 else sash
            facade(p, f, u0, u1, [(y, y + pitch, some, y + 0.8, y + 2.95, "pediment" if g == 0 else "ledge"),
                                  (y + pitch, top, some, y + pitch + 0.75, y + pitch + (3.1 if g == 0 else 2.7), "arch" if g == 0 else "flat")],
                   MINT, WHITE, WHITE)
            c = (u0 + u1) / 2
            if g == 0:
                pilasters(p, f, (u0 + 0.35, u1 - 0.35), 0.5, y, top - 0.15, 0.22, WHITE)
                p.box(f, u0, u1, top + 0.6, top + 1.6, -0.5, 0.2, MINT, "u", WHITE)
                if p.lod < 2:
                    gable(p, f, top + 1.6, [(u0 - 0.25, top + 1.6), (c, top + 2.9), (u1 + 0.25, top + 1.6)], 0.6, WHITE, WHITE, 0.3)
                    p.lathe(*f.plan(c, 0.32), [(0.02, top + 1.7), (0.33, top + 2.05), (0.02, top + 2.4)], 8, MINT)
            elif g == 3:
                balcony(p, f, c, unit * 3 - 0.3, y + pitch + 0.1, BLACK, WHITE, 1.05)
                p.box(f, u0 + 0.3, u1 - 0.3, top + 0.6, top + 1.25, -0.4, 0.1, WHITE, "u")
        aprons(p, f, sash, y + 0.15, y + 0.65, WHITE)
        pilasters(p, f, [0.25, *stops[1:-1], L - 0.25], 0.4, y + 0.1, y + pitch - 0.2, 0.16, WHITE)
        pilasters(p, f, [0.25, *stops[1:-1], L - 0.25], 0.4, y + pitch + 0.2, top - 0.1, 0.16, WHITE)
        for v, h, o in ((y - 0.3, 0.35, 0.3), (y + pitch - 0.12, 0.3, 0.22), (top - 0.1, 0.7, 0.7)):
            ledge(p, f, 0, L, v, h, o, WHITE)
        corbels(p, f, 0.2, L - 0.2, top - 0.45, 0.6, 0.2, 0.38, 0.4, WHITE)
        return f, L

    f, L = front(long, [2, 3, 2, 0, 2, 3, 2], True)
    shop = lambda **k: dict(mat=MOSS, fascia=None, pier=0.55, **k)
    n = 9
    names = {1: "FIDOBANK", 4: "КАВА", 6: "ОПТИКА", 8: "КВІТИ"}
    street(p, f, y - 0.25, MOSS, [
        (L * i / n, L * (i + 1) / n, "door" if i == 3 else "shop", dict(leaf=BROWN, width=2.0, height=3.3) if i == 3 else
         shop(door=i % 3 == 1, sign=names.get(i), ink=WHITE, size=0.4)) for i in range(n)])
    f, L = front(short, [2, 3, 2, 0], True)
    n = 5
    street(p, f, y - 0.25, MOSS, [(L * i / n, L * (i + 1) / n, "shop", shop(door=i == 2, sign="FIDOBANK" if i == 3 else None, ink=WHITE, size=0.4))
                                  for i in range(n)])
    # Corner bay with a stone balcony, attic and lantern.
    f = Frame(*nose)
    L, c = f.length, f.length / 2
    street(p, f, y - 0.25, MOSS, [(0, L, "door", dict(width=1.7, height=3.2, leaf=BROWN))])
    facade(p, f, 0, L, [(y, y + pitch, at([c], 1.7), y + 0.3, y + 3.0, "pediment"),
                        (y + pitch, top, at([c], 1.7), y + pitch + 0.5, y + pitch + 3.2, "arch")], MINT, WHITE)
    pilasters(p, f, (0.3, L - 0.3), 0.5, y, top - 0.1, 0.22, WHITE)
    if p.lod < 2:
        p.box(f, -0.2, L + 0.2, y - 0.2, y + 0.1, 0, 1.2, WHITE, "b")
        balusters(p, f, -0.2, L + 0.2, y + 0.1, 0.9, WHITE, 1.2, 0.4, 2)
    ledge(p, f, -0.4, L + 0.4, top - 0.1, 0.7, 0.75, WHITE)
    p.box(f, -0.5, L + 0.5, top + 0.6, top + 2.6, -3.2, 0.15, MINT, "u", WHITE)
    if p.lod < 2:
        gable(p, f, top + 2.6, [(-0.7, top + 2.6), (c, top + 4.0), (L + 0.7, top + 2.6)], 3.2, WHITE, WHITE, 0.3)
    x, z = f.plan(c, -1.5)
    t, m = top + 3.2, [12, 8, 6][p.lod]
    p.lathe(x, z, [(1.55, t), (1.55, t + 0.5), (1.3, t + 0.6), (1.3, t + 2.5), (1.65, t + 2.6), (1.65, t + 2.85)], m, MINT, False)
    p.lathe(x, z, [(1.65, t + 2.85), (1.45, t + 3.5), (0.95, t + 4.1), (0.45, t + 4.4), (0.4, t + 4.9), (0.5, t + 5.0), (0.12, t + 5.5), (0, t + 6.6)],
            m, METAL)
    if p.lod < 2:
        for k in range(4):
            g = Frame(*(lambda a, d: ((x + math.cos(a) * 1.32 - math.sin(a) * d, z + math.sin(a) * 1.32 + math.cos(a) * d),
                                      (x + math.cos(a) * 1.32 + math.sin(a) * d, z + math.sin(a) * 1.32 - math.cos(a) * d)))(
                math.atan2(f.w[1], f.w[0]) + k * math.pi / 2, 0.5))
            ring8 = [g(0.5 + 0.42 * math.cos(math.pi * i / 4), t + 1.6 + 0.6 * math.sin(math.pi * i / 4), 0.12) for i in range(8)]
            p.face(ring8, GLASS_PANE)
    backs(p, ring, (long, short, nose), top + 0.6, MINT, D + 5.4, pitch, [(-394, 436.7), (-417, 485)], height=2.0)
    deck(p, ring, top + 0.6, METAL, None, 1.4, 3.0)
    f = Frame(*long)
    chimneys(p, f, [(8, 5), (22, 6), (33, 5)], top + 1.8, MINT)
    pipes(p, f, (0.12, 21.5, f.length - 0.12), y, top)


# ------------------------------------------------------------ 12-А to 18


def ring_12a():
    return tidy(plan(43100996))


def house_12a(p):
    """Eight storeys of cream ceramic with two framed arches and a glazed loggia under the eaves."""
    ring, D = ring_12a(), 63.9
    front, side = seg(ring, -421.6, 501), seg(ring, -438.5, 500)
    f = Frame(*front)
    L, y, pitch = f.length, D + 5.0, 3.25
    axes = [2.0, 5.9, 9.7, 13.25, 16.8, 20.6, 24.5]
    cols = sorted(at([axes[i] for i in (0, 2, 3, 4, 6)], 1.45) + at([axes[1] - 0.8, axes[1] + 0.8, axes[5] - 0.8, axes[5] + 0.8], 1.05))
    top = y + 6 * pitch
    facade(p, f, 0, L, storeys(y, pitch, 6, cols, 0.85, 1.75, [None, "flat", None, None, None, None]), CERAMIC, CREAM, CREAM)
    for u in (axes[1], axes[5]):
        lo = y + 3 * pitch
        hood(p, f, u - 1.75, u + 1.75, lo + pitch + 1.4, 1.75, CREAM, 0.42, 0.22, n=12)
        for s in (-1.96, 1.96):
            p.box(f, u + s - 0.21, u + s + 0.21, lo, lo + pitch + 1.4, 0, 0.22, CREAM, "bu") if p.lod < 2 else None
        balcony(p, f, u, 5.0, lo + 0.08, BLACK, CREAM, 1.1)
        balcony(p, f, u, 2.0, lo + pitch + 0.08, BLACK, CREAM, 0.9)
    for i, k, w in ((3, 5, 2.4), (0, 2, 2.6), (2, 2, 2.6), (4, 2, 2.6), (6, 2, 2.6), (3, 1, 4.2)):
        balcony(p, f, axes[i], w, y + pitch * k + 0.08, BLACK, CREAM, 1.0)
    # Loggia storey: paired lights between short piers.
    loft = top + 3.1
    pairs = cells(0.4, L - 0.4, 8, 2.35)
    facade(p, f, 0, L, [(top, loft, [q for a, b in pairs for q in ((a, (a + b) / 2 - 0.06), ((a + b) / 2 + 0.06, b))], top + 0.75, loft - 0.35, None)],
           CERAMIC, CREAM, None, 0.45)
    ledge(p, f, 0, L, top - 0.12, 0.3, 0.3, CREAM)
    ledge(p, f, 0, L, y + 2 * pitch - 0.15, 0.25, 0.2, CREAM)
    for e in (front, side):
        g = Frame(*e)
        corbels(p, g, 0.2, g.length - 0.2, loft + 0.05, 0.62, 0.26, 0.55, 1.0, BASALT)
        if p.lod < 2:
            p.box(g, 0, g.length, loft + 0.6, loft + 1.0, 0, 1.3, CREAM, "b")
        quad(p, g, 0, g.length, loft, loft + 0.65, CREAM)
    # Galleries in granite frames either side of the arched door.
    street(p, f, y - 0.3, CERAMIC, [(0, 1.2, "wall"), (9.6, 11.2, "wall"), (15.3, 16.9, "wall"), (L - 1.2, L, "wall")])
    for a, b, names in ((1.2, 9.6, ("ХУДОЖНЯ ГАЛЕРЕЯ", "ART GALLERY")), (16.9, L - 1.2, ("ART GALLERY", "ХУДОЖНЯ ГАЛЕРЕЯ"))):
        m = (a + b) / 2
        street(p, f, y - 0.3, BROWN, [(a, m, "shop", dict(fascia=RED, sign=names[0], size=0.3, ink=WHITE)),
                                      (m, b, "shop", dict(fascia=RED, sign=names[1], size=0.3, ink=WHITE))])
        g = max(ground(*f.plan(a, 0.4)), ground(*f.plan(b, 0.4)))
        if p.lod == 0:
            for u in (a + 0.18, m, b - 0.18):
                p.box(f, u - 0.18, u + 0.18, g, y - 0.55, 0, 0.18, BROWN, "bu")
            p.box(f, a - 0.1, b + 0.1, y - 0.55, y - 0.2, 0, 0.3, BROWN, "b")
    portal(p, f, 11.2, 15.3, y - 0.3, 1.15, 2.6, CERAMIC, BROWN, leaf=BROWN, width=0.4)
    board(p, f, 12.45, 14.05, y - 2.6, y - 2.1, RED, "АРТ ГАЛЕРЕЯ", 0.2, WHITE, -0.4, 0.08)
    quad(p, f, 0, L, y - 0.3, y, CERAMIC)
    ledge(p, f, 0, L, y - 0.15, 0.3, 0.25, CREAM)
    conditioners(p, f, [(axes[i] + 1.25, y + pitch * k + 0.45) for i, k in ((0, 0), (2, 0), (3, 0), (4, 1), (6, 3), (0, 4), (2, 3), (4, 4))])
    board(p, f, 0.9, 3.2, y + 0.9, y + 2.5, WHITE, "НОТАРІУС", 0.3, BLUE)
    backs(p, ring, (front,), loft + 1.0, CERAMIC, D + 6, pitch, [(-417, 485)], height=1.8)
    deck(p, ring, loft + 1.0, TILE, None, 2.0, 4.0)
    pipes(p, f, (0.14, L - 0.14), y, loft)


def ring_12():
    """Widened from the 15 m mapped front to the 18 m seen in photographs, up to the flank of 12-А."""
    a, b, c, d = (-448.6, 517.3), (-433.8, 506.5), (-459.2, 476.0), (-471.4, 484.8)
    back = lerp((-444.5, 491.7), (-432.4, 508.5), 0.0)
    return oriented([a, b, back, c, d])


def house_12(p):
    """Semadeni house: orange stucco, white hooded windows, a column of balconies on the left."""
    ring, D = ring_12(), 64.3
    front = seg(ring, -441, 511.8)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.3, 3.75
    top = y + 4 * pitch
    left = at([1.25, 2.95], 1.05)
    axes = [5.6 + 2.72 * i for i in range(5)]
    cols = left + at(axes, 1.15)
    facade(p, f, 0, L, storeys(y, pitch, 4, cols, 0.75, 2.05, ["pediment", "pediment", "ledge", "flat"]), AMBER, WHITE, WHITE)
    aprons(p, f, at(axes, 1.15), y + pitch + 0.05, y + pitch + 0.62, WHITE)
    keystones(p, f, cols, y + 2.85, WHITE)
    quoins(p, f, 0, 0.45, y, top, WHITE, 0.62)
    quoins(p, f, 3.85, 4.5, y, top, WHITE, 0.62)
    quoins(p, f, L - 0.55, L, y, top, WHITE, 0.62)
    v = y + 2 * pitch
    ledge(p, f, 0, L, v - 0.1, 0.22, 0.3, WHITE)
    corbels(p, f, 0.5, L - 0.5, v - 0.42, 0.42, 0.18, 0.32, 0.18, WHITE)
    ledge(p, f, 0, L, y + 3 * pitch - 0.1, 0.18, 0.14, WHITE)
    ledge(p, f, 0, L, y - 0.3, 0.3, 0.25, WHITE)
    ledge(p, f, 0, L, top - 0.2, 0.8, 0.7, WHITE)
    corbels(p, f, 0.2, L - 0.2, top - 0.6, 0.5, 0.2, 0.42, 0.42, WHITE)
    for k in range(4):
        balcony(p, f, 2.1, 3.9, y + pitch * k + 0.1, BLACK, WHITE, 1.05)
    for i, k in ((2, 0), (1, 3), (3, 3)):
        balcony(p, f, axes[i], 2.3, y + pitch * k + 0.1, WHITE if k == 0 else BLACK, WHITE, 0.95)
    street(p, f, y - 0.25, BASALT, [
        (0, 7.6, "shop", dict(sign="BON·TON", size=0.55, door=True)), (7.6, 11.0, "door", dict(leaf=BROWN, frame=BASALT, width=1.5)),
        (11.0, L, "shop", dict(sign="RICCO", mat=RED, fascia=RED, size=0.6, door=True))])
    backs(p, ring, (front,), top + 0.6, AMBER, D + 5.1, pitch, [(-454, 509), (-439, 499)], height=1.9)
    deck(p, ring, top + 0.6, METAL, None, 1.2, 3.0)
    chimneys(p, f, [(4, 4), (13, 5)], top + 1.8, AMBER)
    pipes(p, f, (4.62, L - 0.12), y, top)


def ring_14():
    return tidy(plan(398375719))


def gate_14():
    ring = ring_14()
    front, rear = seg(ring, -474, 535), seg(ring, -485, 519)
    f, g = Frame(*front), Frame(*rear)
    (x, z), c = f.plan(f.length / 2), 2.1
    v = (x - g.p[0]) * g.u[0] + (z - g.p[1]) * g.u[1]
    return front, (f.length / 2 - c, f.length / 2 + c), rear, (v - c, v + c), 71.4


def house_14(p):
    """Modernist apartments: lemon stucco on a two-storey basalt base, roughcast gables and stair strips."""
    ring, gate, D = ring_14(), gate_14(), 65.3
    front = gate[0]
    f = Frame(*front)
    L, y, pitch = f.length, D + 8.2, 3.35
    c, top = L / 2, y + 4 * pitch + 0.6
    # Mirror-symmetric: gabled end, stair strip, plain wing, narrow centre over the passage.
    wing, strip, mid = 16.4, 20.6, c - 3.0
    base = y - 0.2

    def flip(items, side):
        return items if side == 0 else [(L - b, L - a) for a, b in items][::-1]

    for side in (0, 1):
        ends = flip(at([2.2, 5.5, 8.8, 12.4], 1.5) if side else at([2.4, 5.6, 9.2, 12.6], 1.5), side)
        a, b = flip([(0, wing)], side)[0]
        rows = storeys(y, pitch, 4, ends, 0.7, 1.95, None)
        facade(p, f, a, b, rows, LEMON, LEMON, LEMON)
        s0, s1 = flip([(wing, strip)], side)[0]
        stair = at([(s0 + s1) / 2], 1.5)
        facade(p, f, s0, s1, [(l, h, stair, m + 0.2, n + 0.2, "flat") for l, h, _, m, n, _ in rows], BASALT, LEMON)
        m0, m1 = flip([(strip, mid)], side)[0]
        inner = cells(m0 + 0.2, m1 - 0.2, 3, 1.4)
        facade(p, f, m0, m1, storeys(y, pitch, 4, inner, 0.7, 1.95, None), LEMON, LEMON, LEMON)
        for u0, u1, mat in ((a, b, BASALT), (s0, s1, BASALT), (m0, m1, LEMON)):
            quad(p, f, u0, u1, y + 4 * pitch, top, mat)
        # Pentagon gable, shoulders level with the eaves.
        g = (a + b) / 2
        gable(p, f, top, [(a, top + 0.5), (g - 2.2, top + 3.6), (g - 1.6, top + 3.9), (g + 1.6, top + 3.9), (g + 2.2, top + 3.6), (b, top + 0.5)], 1.0, BASALT)
        t = [(s0, top + 0.5), (s0 + 0.9, top + 2.6), (s0 + 1.6, top + 2.9), (s1 - 0.5, top + 2.9), (s1, top + 0.3)]
        gable(p, f, top, t if side == 0 else [(L - u, v) for u, v in [(wing, top + 0.5), (wing + 0.9, top + 2.6), (wing + 1.6, top + 2.9), (strip - 0.5, top + 2.9), (strip, top + 0.3)]][::-1],
              1.0, BASALT)
        if p.lod < 2:
            for u, w in cells(g - 3.6, g + 3.6, 7, 0.45):
                pane(p, f, u, w, top + 0.7, top + 1.5)
            pane(p, f, g - 0.4, g + 0.4, top + 2.2, top + 3.2)
            for u, w in cells((s0 + s1) / 2 - 1, (s0 + s1) / 2 + 1, 2, 0.4):
                pane(p, f, u, w, top + 1.0, top + 1.8)
            ledge(p, f, m0, m1, top - 0.15, 0.55, 0.3, LEMON)
        if p.lod == 0:
            for u, w in cells(m0 + 0.3, m1 - 0.3, 14, 0.12):
                quad(p, f, u, w, top - 0.75, top - 0.3, BASALT, 0.02)
        pick = ((1, 1, 0, 4.6), (2, 2, 2, 2.6), (3, 3, 3, 2.4), (0, 0, 1, 2.4)) if side == 0 else ((1, 2, 0, 5.0), (0, 0, 1, 2.4), (2, 2, 2, 2.6), (1, 1, 3, 2.6))
        for i, j, k, w in pick:
            balcony(p, f, (ends[i][0] + ends[j][1]) / 2, w, y + pitch * k + 0.1, BLACK, LEMON, 1.05)
        balcony(p, f, (s0 + s1) / 2, 2.3, y + pitch * (1 + side) + 0.1, BLACK, LEMON, 0.95)
        balcony(p, f, (inner[0][0] + inner[1][1]) / 2, 4.6, y + 0.1, BLACK, LEMON, 1.05)
        balcony(p, f, sum(inner[2]) / 2, 2.4, y + pitch * 2 + 0.1, BLACK, LEMON, 0.95)
        balcony(p, f, sum(inner[0]) / 2, 2.4, y + pitch * 3 + 0.1, BLACK, LEMON, 0.95)
        conditioners(p, f, [(ends[1][1] + 0.6, y + pitch + 0.5), (ends[2][1] + 0.6, y + 0.45), (inner[1][1] + 0.5, y + pitch * 2 + 0.5)])
        # Base: shop level, ribbon of mezzanine loggias, granite piers in front.
        names = [["MY-DRESS", None, "АПТЕКА", "MAX&Co", "MAX&Co"], ["MAX&Co", None, "WINE BAR", "ART CLUB", None]][side]
        shops = [(0.0, 5.4), (5.4, 10.8), (10.8, wing), (strip, (strip + c - 4) / 2 ), ((strip + c - 4) / 2, c - 4.0)]
        for (l, r), name in zip(shops, names):
            u0, u1 = flip([(l, r)], side)[0]
            street(p, f, D + 4.3, BASALT, [(u0, u1, "shop", dict(sign=name, size=0.4, pier=0.55, door=l < 1 or l > 25))])
            p.openings(f, u0, u1, D + 4.3, base, [(u0 + 0.55, u1 - 0.55)], [(D + 5.3, D + 7.1)], BASALT, 0.5, GLASS_PANE, BASALT)
            if p.lod == 0:
                for i in range(1, 4):
                    u = u0 + 0.55 + (u1 - u0 - 1.1) * i / 4
                    p.box(f, u - 0.05, u + 0.05, D + 5.3, D + 7.1, -0.5, -0.4, BROWN, "btu")
                p.box(f, u0 + 0.55, u1 - 0.55, D + 7.1, D + 7.7, 0, 0.1, CHALK, "b")
                g0 = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4)))
                for a0, a1 in ((u0, u0 + 0.5), (u1 - 0.5, u1)):
                    rocks(p, f, a0 + 0.02, a1 - 0.02, g0 + 0.3, base - 0.1, BASALT, 0.6, 0.6, (0.08, 0.18))
        portal(p, f, s0, s1, D + 4.6, 0.95, 2.2, BASALT, CHALK, leaf=BROWN, width=0.35)
        p.openings(f, s0, s1, D + 4.6, base, at([(s0 + s1) / 2], 1.8), [(D + 5.3, D + 7.2)], BASALT, 0.4, GLASS_PANE, BASALT)
        quad(p, f, a, b, base, y, LEMON), quad(p, f, s0, s1, base, y, LEMON), quad(p, f, m0, m1, base, y, LEMON)
        u0, u1 = flip([(c - 4.0, mid)], side)[0]
        street(p, f, base, BASALT, [(u0, u1, "wall")])
    # Centre: rusticated arch, stone balcony on lions, a glazed gable.
    y0 = lowest(f.plan(mid), f.plan(L - mid))
    arch = D + 4.0
    bow(p, f, mid, L - mid, y0, base, c - 2.1, c + 2.1, y0, arch, gate[4] - arch, BASALT, 0.6, None)
    hood(p, f, c - 2.1, c + 2.1, arch, gate[4] - arch, CHALK, 0.55, 0.22, n=12)
    quad(p, f, mid, L - mid, base, y, LEMON)
    axis = at([c - 1.35, c + 1.35], 1.3)
    facade(p, f, mid, L - mid, storeys(y, pitch, 4, axis, 0.5, 2.1, None), LEMON, LEMON, LEMON)
    quad(p, f, mid, L - mid, y + 4 * pitch, top, LEMON)
    p.box(f, c - 2.9, c + 2.9, y - 0.35, y + 0.05, 0, 1.3, CHALK, "b")
    balusters(p, f, c - 2.9, c + 2.9, y + 0.05, 1.0, CHALK, 1.3, 0.45, 2.9)
    if p.lod == 0:
        for s in (-2.4, 2.4):
            p.box(f, c + s - 0.3, c + s + 0.3, y - 1.4, y - 0.35, 0, 0.9, CHALK, "b")
            p.box(f, c + s - 0.22, c + s + 0.22, y - 1.9, y - 1.4, 0, 0.5, CHALK, "b")
    gable(p, f, top, [(mid, top + 0.4), (c - 0.5, top + 3.0), (c + 0.5, top + 3.0), (L - mid, top + 0.4)], 1.0, BASALT)
    if p.lod < 2:
        p.face([f(c - 1.5, top - 1.0, 0.04), f(c + 1.5, top - 1.0, 0.04), f(c + 0.8, top + 1.3, 0.04), f(c - 0.8, top + 1.3, 0.04)], GLASS_PANE)
    ledge(p, f, 0, mid, base - 0.1, 0.3, 0.2, LEMON)
    ledge(p, f, L - mid, L, base - 0.1, 0.3, 0.2, LEMON)
    tunnel(p, gate, BASALT)
    ivy(p, f, [(23, 28, D + 4.4, D + 7.2, 90), (L - 28, L - 24, D + 4.6, D + 7.2, 70), (mid - 1.2, mid + 0.6, D + 3, D + 7.6, 60)])
    backs(p, ring, (front,), top, LEMON, D + 5.5, pitch, [(-454, 509), (-505, 545.5)], gate, 1.9)
    p.cap(ring, top, ROOF)
    slope_roof(p, offset(ring, -1.2), top, 4.5, 2.6, ROOF)
    pipes(p, f, (wing - 0.15, strip + 0.15, L - strip - 0.15, L - wing + 0.15), y, top)


def ring_16():
    return tidy(plan(45593456))


def house_16(p):
    """Patterned ochre ceramic in a dark frame, iron balconies, ivy over pink arcades."""
    ring, D = ring_16(), 66.6
    front = seg(ring, -508, 560)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.9, 3.35
    axes = [2.0 + 3.8 * i for i in range(6)]
    cols = at(axes, 1.75)
    top = y + 5 * pitch
    facade(p, f, 0, L, storeys(y, pitch, 5, cols, 0.75, 1.95, None), HONEY)
    if p.lod < 2:
        for u in axes:
            for k in range(5):
                # Dark spandrel below each window, dark string at every floor.
                quad(p, f, u - 0.88, u + 0.88, y + pitch * k + 0.02, y + pitch * k + 0.75, BASALT, 0.03)
        for k in range(1, 5):
            p.box(f, 0, L, y + pitch * k - 0.14, y + pitch * k + 0.04, 0, 0.09, BASALT, "b")
        for u in [0.12, *[(a + b) / 2 + s for a, b in zip(axes, axes[1:]) for s in (-1.0, 1.0)], L - 0.12]:
            p.box(f, u - 0.08, u + 0.08, y, top, 0, 0.07, BASALT, "btu")
    for k, some in enumerate(((0, 3), (0, 2, 3, 5), (0, 1, 2, 3, 4, 5), (0, 2, 3, 5), (0, 2, 3))):
        for i in some:
            balcony(p, f, axes[i], 2.5, y + pitch * k + 0.1, BLACK, BASALT, 1.0)
    if p.lod == 0:
        p.box(f, axes[5] - 1.25, axes[5] + 1.25, y + 4 * pitch + 0.1, y + 4 * pitch + 2.5, 0, 1.0, BROWN, "b")
        pane(p, f, axes[5] - 1.1, axes[5] + 1.1, y + 4 * pitch + 1.1, y + 4 * pitch + 2.3, 1.03, 3)
        for u in axes[2:4]:
            p.box(f, u - 1.3, u + 1.3, top - 0.5, top - 0.42, 0, 1.2, BASALT, "b")
    ledge(p, f, 0, L, top - 0.1, 0.45, 0.35, BASALT)
    corbels(p, f, 0.15, L - 0.15, top + 0.3, 0.75, 0.36, 0.55, 0.85, BASALT)
    p.box(f, 0, L, top + 0.85, top + 1.2, 0, 1.15, BASALT, "b")
    quad(p, f, 0, L, top, top + 0.9, BASALT)
    # Arcade: white archivolts on pink stucco.
    cuts = [0, 5.6, 9.2, 12.6, 16.0, 19.5, L]
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        portal(p, f, a, b, y - 0.35, 1.9 if i == 0 else 1.25, 2.2 if i == 0 else 2.6, PINK, CHALK,
               leaf=BROWN if i in (1, 3) else None, width=0.42, sill=0.0 if i in (1, 3, 5) else 0.4)
    quad(p, f, 0, L, y - 0.35, y, HONEY)
    ledge(p, f, 0, L, y - 0.3, 0.3, 0.25, CHALK)
    board(p, f, 0.9, 4.7, D + 2.45, D + 3.05, BROWN, "УНЦІЯ", 0.42, YELLOW, 0.17, 0.08)
    board(p, f, 16.4, 19.1, D + 2.5, D + 3.0, BLACK, "ОСНОВА", 0.3, WHITE, 0.17, 0.08)
    ivy(p, f, [(4.5, 7.5, D + 1.0, D + 8.5, 170), (7, 11.5, D + 5.0, D + 11.5, 240), (12, 14.5, D + 5, D + 9.5, 120), (0.3, 1.8, D + 5, D + 9, 70)], 16)
    conditioners(p, f, [(axes[i] + 1.3, y + pitch * k + 0.5) for i, k in ((1, 2), (3, 1), (4, 0), (0, 3), (2, 4))])
    backs(p, ring, (front,), top, HONEY, D + 5.7, pitch, [(-503, 547), (-522, 561)], height=1.9)
    p.cap(ring, top + 1.2, ROOF)
    # Roof terrace behind a rail.
    inner = offset(ring, -2.4)
    p.prism(inner, top + 1.2, top + 3.9, BASALT, ROOF)
    g = Frame(inner[ring.index(front[0])], inner[ring.index(front[1])])
    if p.lod < 2:
        pane(p, g, 1, g.length - 1, top + 1.6, top + 3.4, 0.04, 9)
    if p.lod == 0:
        for u in range(0, 23, 2):
            p.beam(f(u + 0.4, top + 1.2, -0.3), f(u + 0.4, top + 2.2, -0.3), 0.05, BLACK)
        for h in (1.7, 2.2):
            p.beam(f(0.3, top + h, -0.3), f(L - 0.3, top + h, -0.3), 0.06, BLACK)
    pipes(p, f, (0.3, L - 0.3), y, top)


def ring_18():
    ring = cut(tidy(plan(35481427)), -530.2, 574.4, 2.1, 2.6)
    return cut(ring, -523.6, 571.2, 2.6, 2.1)


def house_18(p):
    """The Little Passage: twin white towers with battlements facing each other across an open alley."""
    ring, D = ring_18(), 67.1
    y, pitch = D + 4.4, 3.45
    top = y + 5 * pitch
    towers = [(seg(ring, -533.8, 576.9), seg(ring, -530.9, 573.6)), (seg(ring, -519.8, 568.5), seg(ring, -523.9, 570.0))]
    alley = [seg(ring, -545.5, 553.1), seg(ring, -540, 548.6)]
    rear = seg(ring, -556.3, 532.1)
    for k, (flat, nose) in enumerate(towers):
        f = Frame(*flat)
        L, c = f.length, f.length / 2
        facade(p, f, 0, L, [(y, y + pitch, at([c], 2.7), y + 0.5, y + 2.75, None),
                            *storeys(y + pitch, pitch, 3, at([c], 1.35), 0.8, 2.0, "flat"),
                            (y + 4 * pitch, top, at([c], 1.35), y + 4 * pitch + 0.7, top - 0.5, "arch")], CHALK, CHALK, CHALK)
        if p.lod == 0:
            for u in (c - 0.45, c + 0.35):
                p.box(f, u, u + 0.1, y + 0.5, y + 2.75, -0.28, -0.18, CHALK, "btu")
        hood(p, f, c - 1.4, c + 1.4, y + 2.75, 0.5, CHALK, 0.3, 0.12, True)
        name, back = (("AirStep", BLUE), ("GELMETTI", BLACK))[k]
        street(p, f, y - 0.3, PINK, [(0, L, "shop", dict(sign=name, fascia=back, ink=WHITE, size=0.5, door=True, awning=RED if k else None))])
        balcony(p, f, c, 2.8, y + 4 * pitch + 0.1, BLACK, CHALK, 1.05)
        g = Frame(*nose)
        M, m = g.length, g.length / 2
        facade(p, g, 0, M, [*storeys(y, pitch, 4, at([m], 1.25), 0.4, 2.3, "flat"),
                            (y + 4 * pitch, top, at([m], 1.25), y + 4 * pitch + 0.7, top - 0.5, "arch")], CHALK, CHALK, CHALK)
        for j in range(1, 4):
            balcony(p, g, m, 2.6, y + pitch * j + 0.1, BLACK, CHALK, 1.0)
        street(p, g, y - 0.3, PINK, [(0, M, "shop", dict(fascia=back, door=True))])
        for h, l in ((f, L), (g, M)):
            quad(p, h, 0, l, y - 0.3, y, CHALK)
            ledge(p, h, 0, l, y - 0.25, 0.3, 0.2, CHALK)
            ledge(p, h, 0, l, y + pitch - 0.1, 0.2, 0.12, CHALK)
            corbels(p, h, 0.1, l - 0.1, top - 0.1, 0.6, 0.26, 0.55, 0.35, CHALK)
            ledge(p, h, 0, l, top + 0.4, 0.4, 0.4, CHALK)
            if p.lod < 2:
                p.box(h, 0, l, top + 0.8, top + 1.3, -0.35, 0.2, CHALK, "u")
                for a, b in cells(0, l, max(2, round(l / 1.1)), 0.6):
                    p.box(h, a, b, top + 1.3, top + 1.75, -0.35, 0.2, CHALK, "u")
        conditioners(p, g, [(0.5, y + 0.6)])
    for k, e in enumerate(alley):
        f = Frame(*e)
        L = f.length
        n = round(L / 3.5)
        cols = cells(0.6, L - 0.6, n, 1.3)
        facade(p, f, 0, L, storeys(y, pitch, 5, cols, 0.8, 1.9, None), CHALK, None, CHALK)
        ledge(p, f, 0, L, top - 0.1, 0.5, 0.5, CHALK)
        for i in range(1, n, 3):
            for j in range(1 + (i % 2), 5):
                balcony(p, f, sum(cols[i]) / 2, 2.6, y + pitch * j + 0.1, BLACK, CHALK, 1.0)
        conditioners(p, f, [(cols[i][1] + 0.6, y + pitch * (i % 4) + 0.5) for i in range(0, n, 2)])
        m = 9
        names = {0: "САЛОН КРАСИ", 2: "BACKSTAGE", 4: "ГАЛЕРЕЯ", 6: "АНТИКВАРІАТ"} if k == 0 else {1: "ОПТИКА", 3: "ЧАЙ", 6: "АТЕЛЬЄ", 8: "АДІО"}
        street(p, f, y - 0.3, BROWN, [(L * i / m, L * (i + 1) / m, "shop", dict(sign=names.get(i), size=0.4, ink=WHITE, door=i % 3 == 0, fascia=[BLACK, BROWN][i % 2]))
                                      for i in range(m)])
        quad(p, f, 0, L, y - 0.3, y, CHALK)
    # Rear wall: tall glazed stair in an arched frame.
    f = Frame(*rear)
    L, c = f.length, f.length / 2
    street(p, f, y - 0.3, BROWN, [(0, L, "shop", dict(sign="ПАСАЖ", door=True, size=0.5))])
    quad(p, f, 0, L, y - 0.3, y, CHALK)
    bow(p, f, 0, L, y, top + 1.6, c - 0.95, c + 0.95, y + 0.3, top - 0.6, 0.95, CHALK, 0.3, GLASS_PANE)
    if p.lod < 2:
        for s in (-2.35, 2.35):
            for j in range(5):
                pane(p, f, c + s - 0.6, c + s + 0.6, y + pitch * j + 0.8, y + pitch * j + 2.7)
        for s in (-1.35, 1.35):
            p.box(f, c + s - 0.25, c + s + 0.25, y, top + 1.6, 0, 0.3, CHALK, "bu")
    if p.lod == 0:
        for j in range(8):
            p.box(f, c - 0.95, c + 0.95, y + 1.6 + 2.0 * j, y + 1.9 + 2.0 * j, -0.3, -0.2, METAL, "blr")
    p.box(f, c - 1.7, c + 1.7, top + 1.6, top + 2.8, -1.2, 0.3, CHALK, "u")
    # Gateway of coloured ribbons between the towers, clear of heads and cars.
    a, b = Frame(*towers[0][1]).plan(1.7), Frame(*towers[1][1]).plan(1.7)
    g = Frame(a, b)
    if p.lod < 2:
        n = 14 if p.lod == 0 else 6
        for lift, amp, phase, mat, w in ((4.0, 0.45, 0.0, YELLOW, 0.12), (4.55, 0.5, 0.9, BLUE, 0.0), (5.0, 0.45, 1.9, RED, -0.12)):
            wave = [(g.length * i / n, D + lift + amp * math.sin(phase + 2 * math.pi * i / n)) for i in range(n + 1)]
            for (u, v), (s, t) in zip(wave, wave[1:]):
                p.face([g(u, v, w), g(s, t, w), g(s, t + 0.55, w), g(u, v + 0.55, w)], mat)
                p.face([g(s, t, w - 0.08), g(u, v, w - 0.08), g(u, v + 0.55, w - 0.08), g(s, t + 0.55, w - 0.08)], mat)
        c = g.length / 2
        p.box(g, c - 1.9, c + 1.9, D + 5.75, D + 6.7, -0.12, 0.12, WHITE)
        words(p, "BACKSTAGE", g, c, D + 6.0, 0.55, BLACK, 0.14)
        words(p, "МАЛИЙ ПАСАЖ", g, c, D + 4.15, 0.4, BLACK, 0.2)
    done = [e for pair in towers for e in pair] + alley + [rear]
    backs(p, ring, done, top, CHALK, D + 5.2, pitch, [(-526, 574), (-536, 542)], height=1.9)
    p.cap(ring, top + 0.8, ROOF)
    for e in edges(ring):
        if e not in done or e in alley or e == rear:
            quad(p, Frame(*e), 0, dist(*e), top, top + 0.8, CHALK)


# --------------------------------------------------------------- chunks


def kh_vasylkivska_north(lod):
    p = Part(f"kh_vasylkivska_north_lod{lod}", lod, 51)
    for house in (house_2, house_4, house_6, house_8, house_10):
        house(p)
    return p


def kh_vasylkivska_north_collider():
    p = Part("kh_vasylkivska_north_collider", 2)
    for ring, top in ((ring_2(), 93.7), (ring_4(), 79.6), (ring_6(), 88), (ring_8(), 86.8), (ring_10(), 76.6)):
        hull(p, ring, top)
    p.prism(square(Frame(*seg(ring_10(), -394.9, 476.0)), 1.5, 1.6), 76.6, 82.5, "landmark_concrete", "landmark_concrete")
    return p


def square(f, depth, half):
    c = f.length / 2
    return oriented([f.plan(c - half, -depth - half), f.plan(c + half, -depth - half), f.plan(c + half, -depth + half),
                     f.plan(c - half, -depth + half)])


def kh_vasylkivska_passage(lod):
    p = Part(f"kh_vasylkivska_passage_lod{lod}", lod, 53)
    for house in (house_12a, house_12, house_14, house_16, house_18):
        house(p)
    return p


def kh_vasylkivska_passage_collider():
    p = Part("kh_vasylkivska_passage_collider", 2)
    hull(p, ring_12a(), 92.5)
    hull(p, ring_12(), 84.2)
    hull(p, ring_14(), 87.5, gate_14())
    hull(p, ring_16(), 89.5)
    hull(p, ring_18(), 89.5)
    return p


MODELS = {
    "kh_vasylkivska_north": (kh_vasylkivska_north, kh_vasylkivska_north_collider),
    "kh_vasylkivska_passage": (kh_vasylkivska_passage, kh_vasylkivska_passage_collider),
}
