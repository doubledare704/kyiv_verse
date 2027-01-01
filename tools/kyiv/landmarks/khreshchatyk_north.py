"""Khreshchatyk, north end: European Square, the even side 4-16, Ukoopspilka, the Passage quarter."""

from math import cos, pi, sin

from khreshchatyk_kit import (AWNING, AWNING_GREEN, BLACK, BRASS, CERAMIC, CREAM, GLASS_PANE, GREY, LIT,
                              SAND, WHITE, band, pilasters, plan, shopfront, solid, surrounds)
from kit import (GLASS, MASONRY, PALETTE, WINDOW, Frame, Part, cells, circle, dentils, dist, edges, elevation, ground,
                 railing)
from maidan import balcony, cornice, lowest, parapet, slope_roof

PALETTE.update(landmark_paint_lemon="dcc588", landmark_paint_rose="a2776a", landmark_paint_umber="745f57",
               landmark_paint_porphyry="7d5b50", landmark_paint_tile="d8c4a2",
               landmark_paint_phil_wall="e7e3d8", landmark_paint_phil_trim="f2f0ea",
               landmark_paint_phil_frame="7c342b", landmark_paint_phil_plinth="9ea2a6")
LEMON, ROSE, UMBER, PORPHYRY, FAIENCE = (
    f"landmark_paint_{n}" for n in ("lemon", "rose", "umber", "porphyry", "tile"))
PHIL_WALL, PHIL_TRIM, PHIL_FRAME, PHIL_PLINTH = (
    f"landmark_paint_phil_{n}" for n in ("wall", "trim", "frame", "plinth"))
ROOF, TILE = "landmark_roof", "landmark_roof_tile"
STEEL, GRANITE = "landmark_metal_dark", "landmark_granite"
SOOT, STONE, HEDGE = "landmark_concrete_dark", "landmark_stone_light", "landmark_spruce"


# ------------------------------------------------------------------ helpers

class Block(Part):
    """Part whose small lettering is flat close up and dropped farther away."""

    def text(self, value, frame, u, y, height, mat, depth=0.25, w=0.3, align="CENTER"):
        if self.lod and height < 0.6 or self.lod == 2:
            return
        lod, self.lod = self.lod, 1 if height < 1.2 else self.lod
        super().text(value, frame, u, y, height, mat, depth, w + depth / 2, align)
        self.lod = lod


def tiles(p, f, u0, u1, y0, y1, holes, wide=0.62, tall=0.46):
    """Checkerboard of paler ceramic tiles between openings (u0, u1, y0, y1), closest level only."""
    if p.lod:
        return
    n, m = max(1, round((u1 - u0) / wide)), max(1, round((y1 - y0) / tall))
    du, dy = (u1 - u0) / n, (y1 - y0) / m
    for j in range(m):
        c, d = y0 + dy * j + 0.03, y0 + dy * (j + 1) - 0.03
        for i in range(j % 2, n, 2):
            a, b = u0 + du * i + 0.03, u0 + du * (i + 1) - 0.03
            if not any(a < h[1] and b > h[0] and c < h[3] and d > h[2] for h in holes):
                quad(p, f, a, b, c, d, 0.05, FAIENCE)


def grid(cols, rows, pad=0.1):
    return [(a - pad, b + pad, c - pad, d + pad) for a, b in cols for c, d in rows]


def rect(f, u0, u1, w0, w1):
    """Oriented ring in facade coordinates; edges run front, right, back, left."""
    return [f.plan(u0, w1), f.plan(u1, w1), f.plan(u1, w0), f.plan(u0, w0)]


def quad(p, f, u0, u1, y0, y1, w, mat, **kw):
    p.face([f(u0, y0, w), f(u1, y0, w), f(u1, y1, w), f(u0, y1, w)], mat, **kw)


def extrude(p, f, points, w0, w1, mat, side=None):
    """Plate from (u, y) points listed counterclockwise as seen from outside."""
    p.face([f(u, y, w1) for u, y in points], mat)
    p.face([f(u, y, w0) for u, y in points[::-1]], mat)
    for (u0, y0), (u1, y1) in edges(points):
        p.face([f(u0, y0, w0), f(u1, y1, w0), f(u1, y1, w1), f(u0, y0, w1)], side or mat)


def disc(p, f, u, y, r, w0, w1, mat, n=16):
    n = n if p.lod == 0 else 8
    extrude(p, f, [(u + r * cos(2 * pi * i / n), y + r * sin(2 * pi * i / n)) for i in range(n)], w0, w1, mat)


def archivolt(p, f, c, y, r0, r1, out, mat, n=12):
    """Raised half ring over a round-headed opening."""
    n = n if p.lod == 0 else 6
    at = lambda r, i: (c + r * cos(pi * i / n), y + r * sin(pi * i / n))
    for i in range(n):
        a, b, c1, d = at(r0, i), at(r1, i), at(r1, i + 1), at(r0, i + 1)
        p.face([f(*q, out) for q in (a, b, c1, d)], mat)
        p.face([f(*b, 0), f(*c1, 0), f(*c1, out), f(*b, out)], mat)
        p.face([f(*d, 0), f(*a, 0), f(*a, out), f(*d, out)], mat)


def arches(p, f, u0, u1, y0, y1, cols, base, spring, wall, depth=0.35, pane=GLASS_PANE, trim=None):
    """Row of round-headed windows; one masonry quad far away."""
    if p.lod == 2:
        quad(p, f, u0, u1, y0, y1, 0, wall, style=MASONRY, uv=[(0, 0), (len(cols), 0), (len(cols), 1), (0, 1)])
        return
    cuts = [u0, *((a[1] + b[0]) / 2 for a, b in zip(cols, cols[1:])), u1]
    for (a, b), l, r in zip(cols, cuts, cuts[1:]):
        p.arch(f, l, r, y0, y1, a, b, spring, wall, 0 if p.lod else depth, wall, pane, 10, base)
        if trim and p.lod == 0:
            c, h = (a + b) / 2, (b - a) / 2
            archivolt(p, f, c, spring, h, h + 0.22, 0.12, trim, 10)
            for u in (a - 0.22, b):
                p.box(f, u, u + 0.22, base, spring, 0, 0.12, trim, "bt")


def rear(p, ring, top, wall, first, skip=(), party=(), pitch=3.5, bay=3.7, width=1.5, height=1.9):
    """Courtyard sides: flat windows at every level, blank party walls."""
    lod, p.lod = p.lod, max(p.lod, 1)
    for i, (a, b) in enumerate(edges(ring)):
        if i in skip:
            continue
        low = lowest(a, b)
        if i in party:
            p.wall(a, b, low, top, wall)
            continue
        y = first
        while y < low + 2.4:
            y += pitch
        elevation(p, a, b, low, top, wall, bay, width, y, pitch, height, reveal=wall)
    p.lod = lod


def shops(p, f, u0, u1, y1, wall, bays, **kw):
    """Shopfronts that follow the pavement. A bay is (sign, fascia, awning, door)."""
    n = len(bays)
    for i, (sign, fascia, awning, door) in enumerate(bays):
        l, r = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        a, b = f.plan(l), f.plan(r)
        y0 = min(ground(*f.plan(l, 0.5)), ground(*f.plan(r, 0.5)))
        p.wall(a, b, lowest(a, b), y0, wall)
        shopfront(p, f, l, r, y0, y1, wall, sign, LIT, fascia, awning, door, **kw)


def step_out(p, f, u0, u1, out, y0, y1, wall):
    """Side and top faces of a shallow projection; returns the frame of its front."""
    p.box(f, u0, u1, y0, y1, 0, out, wall, "fbu")
    return Frame(f.plan(u0, out), f.plan(u1, out))


def oriel(p, f, u, width, out, y0, y1, rows, mat, foot=1.2, splay=None):
    """Faceted bay window on a tapering foot."""
    s = splay or out
    line = [(u - width / 2, 0), (u - width / 2 + s, out), (u + width / 2 - s, out), (u + width / 2, 0)]
    ring = [f.plan(*q) for q in line]
    for a, b in edges(ring, False):
        g = Frame(a, b)
        n = max(1, round(g.length / 1.7))
        p.openings(g, 0, g.length, y0, y1, cells(0, g.length, n, min(1.3, g.length / n * 0.66)), rows, mat, 0.15,
                   reveal=mat)
        if p.lod < 2:
            p.box(g, 0, g.length, y1, y1 + 0.35, -0.1, 0.18, mat, "b")
    p.cap(ring, y1 + 0.3 if p.lod < 2 else y1, mat)
    tip = f(u, y0 - foot, 0)
    for a, b in edges(ring, False):
        p.face([tip, (b[0], y0, b[1]), (a[0], y0, a[1])], mat)


def finial(p, x, z, y, h, r, mat):
    if p.lod == 2:
        return
    p.lathe(x, z, [(r, y), (r * 1.15, y + h * 0.3), (r * 0.5, y + h * 0.42), (r * 0.75, y + h * 0.6), (0, y + h)],
            6 if p.lod == 0 else 4, mat, False)


def gable(p, f, u0, u1, y, h0, h1, depth, mat):
    """Low pediment: shoulders at y + h0, peak at y + h1."""
    extrude(p, f, [(u0, y), (u1, y), (u1, y + h0), ((u0 + u1) / 2, y + h1), (u0, y + h0)], -depth, 0, mat)
    if p.lod < 2:
        m = (u0 + u1) / 2
        for l, r, yl, yr in ((u0 - 0.3, m, h0, h1), (m, u1 + 0.3, h1, h0)):
            extrude(p, f, [(l, y + yl), (r, y + yr), (r, y + yr + 0.4), (l, y + yl + 0.4)], -depth, 0.5, mat)


def letters_down(p, f, value, u, y, size, mat, w=0.3):
    for i, c in enumerate(value):
        if c != " ":
            p.text(c, f, u, y - i * size * 1.45, size, mat, 0.08, w)


def simple(ring, slack=0.7):
    """Drop collinear survey points."""
    out = list(ring)
    i = 0
    while i < len(out) and len(out) > 4:
        a, b, c = out[i - 1], out[i], out[(i + 1) % len(out)]
        f = Frame(a, c)
        if abs((b[0] - a[0]) * f.w[0] + (b[1] - a[1]) * f.w[1]) < slack:
            out.pop(i)
        else:
            i += 1
    return out


def roof_boxes(p, f, spots, y, mat, w=-8.0):
    if p.lod < 2:
        for u, size, h in spots:
            p.box(f, u, u + size, y, y + h, w - 2.2, w, mat, "u")


# --------------------------------------------------------- Ukrainian House

HF, HT = 76.8, 100.4
HW, HS, HE, HN = (85.8, -911.84), (128.01, -874.11), (165.45, -915.97), (123.3, -953.65)
HC = (125.6, -913.8)


def house_terrace(p):
    """Granite terrace, its stair to the square and the planted tiers beside it."""
    f = Frame(HS, HE)
    ring = rect(f, -4.5, 61, -61, 8)
    p.prism(ring, lowest(*ring) - 1, HF, PORPHYRY, GREY)
    foot = min(ground(*f.plan(u, 17)) for u in (14, 28, 42))
    n = {0: round((HF - foot) / 0.16), 1: 6, 2: 1}[p.lod]
    rise, run = (HF - foot) / n, 9.5 / n
    if p.lod == 2:
        p.face([f(14, foot, 17.5), f(42, foot, 17.5), f(42, HF, 8), f(14, HF, 8)], PORPHYRY)
    for i in range(n if p.lod < 2 else 0):
        y, w = HF - rise * (i + 1), 8 + run * i
        quad(p, f, 14, 42, y, y + rise, w, PORPHYRY)
        p.face([f(14, y, w + run), f(42, y, w + run), f(42, y, w), f(14, y, w)], PORPHYRY)
    for u0, u1 in ((-4.5, 14), (42, 61)):
        for w0, w1, y in ((8, 12.5, HF - 0.9), (12.5, 17.5, HF - 2.6)):
            p.box(f, u0, u1, 68, y, w0, w1, PORPHYRY, "bu", PORPHYRY)
            if p.lod < 2:
                p.box(f, u0 + 0.5, u1 - 0.5, y, y + 0.7, w0 + 0.4, w1 - 0.5, HEDGE, "u")


def ukrainian_house(p):
    lod, fine = p.lod, p.lod == 0
    house_terrace(p)
    main = [HW, HS, HE, HN]
    sill = HF + 7.6
    for a, b in edges([Frame(*e).plan(u, -2.4) for e, u in zip(edges(main), (2.4,) * 4)]):
        p.wall(a, b, lowest(a, b), sill, GLASS_PANE, GLASS, (0, 18), (0, 2), 2)
    p.cap(main, sill, WHITE, up=False)
    p.cap(main, HT, ROOF)
    for a, b in edges(main):
        f = Frame(a, b)
        back = a == HN
        step = f.length / 9
        for i in range(10):
            u = min(max(step * i, 0.6), f.length - 0.6)
            if back and 14.5 < u < 43.5:
                continue
            p.box(f, u - 0.6, u + 0.6, 71, HT + 1.0, -2.4, 0, WHITE, "bu" if lod < 2 else "btu")
        quad(p, f, 0, f.length, sill, HT + 0.3, -1.6, GREY if lod < 2 else WHITE)
        for i in range(9):
            c = step * (i + 0.5)
            if back and 13 < c < 45 or lod == 2:
                continue
            if i in (0, 8):
                # Bronze stair window beside every corner.
                p.box(f, c - 0.7, c + 0.7, sill + 1.2, HT - 1.6, -1.6, -0.6, GLASS_PANE, "b")
                if fine:
                    for k in range(8):
                        y = sill + 1.2 + k * 1.75
                        p.box(f, c - 0.75, c + 0.75, y, y + 0.2, -0.6, -0.45, BRASS, "b")
                    for u in (c - 0.75, c - 0.06, c + 0.63):
                        p.box(f, u, u + 0.12, sill + 1.2, HT - 1.6, -0.6, -0.42, BRASS, "b")
                continue
            p.box(f, c - 1.75, c + 1.75, sill - 0.9, HT + 0.5, -1.6, -0.95, WHITE, "b")
            if fine:
                for k in range(4):
                    u = c - 1.5 + k * 0.85
                    p.box(f, u, u + 0.42, sill - 0.9, HT + 0.5, -0.95, -0.7, WHITE, "bt")
        if fine and not back:
            for i in range(28):
                u = 2.6 + (f.length - 5.2) * i / 27
                p.box(f, u - 0.05, u + 0.05, HF, sill, -2.4, -2.25, BRASS, "btu")
            p.box(f, 2.4, f.length - 2.4, HF + 3.0, HF + 3.2, -2.4, -2.2, BRASS, "blr")
    # Glazed upper lobby towards the hill, standing on the raised terrace.
    b = Frame(HN, HW)
    deck = 80.3
    p.box(b, 15.7, 42.6, 74, HT + 1.4, -2, 7.9, WHITE, "bu", ROOF)
    quad(p, b, 17, 41.3, deck, HT - 2.2, 7.95, GLASS_PANE, style=GLASS, uv=[(0, 0), (20, 0), (20, 6), (0, 6)], floors=6)
    p.box(b, 15.7, 42.6, HT - 2.2, HT + 1.4, 7.9, 9.1, WHITE, "b")
    for i in range(10 if lod < 2 else 0):
        u = 16.2 + 25.9 * i / 9
        p.box(b, u - 0.4, u + 0.4, deck, HT - 2.2, 7.9, 9.1, WHITE, "btu")
    p.box(b, 14.5, 43.8, HT, HT + 3.6, -9, 1, WHITE, "u", ROOF)
    for way, y in ((186773487, deck), (186773489, 78.4)):
        ring = simple(plan(way))
        p.prism(ring, lowest(*ring), y, PORPHYRY, GREY)
    railing(p, plan(186773487)[7:11], deck, 1.0, 3, STEEL)
    # Drum with a crown of fins around the atrium skylight.
    n = [40, 40, 12][lod]
    p.lathe(*HC, [(16.4, HT), (16.4, HT + 8.1)], n, [BRASS, GLASS_PANE, GREY][lod], False)
    p.lathe(*HC, [(16.4, HT + 7.9), (17.9, HT + 7.9), (17.9, HT + 9.0), (16.9, HT + 9.0)], n, WHITE, False)
    p.lathe(*HC, [(16.9, HT + 8.9), (0, HT + 10)], n, ROOF, False)
    for i in range(40 if lod < 2 else 0):
        t = 2 * pi * i / 40
        q = Frame(HC, (HC[0] - sin(t), HC[1] + cos(t)))
        p.box(q, -0.42, 0.42, HT, HT + 9.6, 16.4, 18.2, WHITE, "bu")
        if fine:
            s = Frame(HC, (HC[0] - sin(t + pi / 40), HC[1] + cos(t + pi / 40)))
            p.box(s, -0.75, 0.75, HT + 0.8, HT + 7.4, 16.3, 16.5, GLASS_PANE, "b")
    if lod < 2:
        front = Frame(HS, HE)
        for u in (47, 50.5):
            x, z = front.plan(u, 6)
            p.beam((x, HF, z), (x, HF + 14, z), 0.16, STEEL)


def house_collider(p):
    m = GREY
    f = Frame(HS, HE)
    ring = rect(f, -4.5, 61, -61, 8)
    p.prism(ring, 68, HF, m, m)
    foot = min(ground(*f.plan(u, 17)) for u in (14, 28, 42)) - 0.3
    p.face([f(14, foot, 18), f(42, foot, 18), f(42, HF, 8), f(14, HF, 8)], m)
    for u0, u1 in ((-4.5, 14), (42, 61)):
        for w0, w1, y in ((8, 12.5, HF - 0.9), (12.5, 17.5, HF - 2.6)):
            p.box(f, u0, u1, 66, y, w0, w1, m, "bu")
    p.prism([HW, HS, HE, HN], 70, HT, m, m)
    b = Frame(HN, HW)
    p.box(b, 15.7, 42.6, 74, HT + 1.4, -2, 9.1, m, "bu")
    p.box(b, 14.5, 43.8, HT, HT + 3.6, -9, 1, m, "u")
    for way, y in ((186773487, 80.3), (186773489, 78.4)):
        solid(p, simple(plan(way)), y)
    p.prism(circle(*HC, 17.9, 10), HT, HT + 9.3, m, m)


# ------------------------------------------------------------- Philharmonic

PD = 69.6
P_C0, P_C1 = 9.4, 32.7


def phil_frame():
    ring = plan(46974596)
    return Frame(ring[0], ring[1])


def phil_tower(p, f, u, w):
    """Round corner pavilion with a balcony ring, oculi and a small dome."""
    x, z = f.plan(u, w)
    n = [20, 12, 8][p.lod]
    r = 3.0
    p.lathe(x, z, [(r, lowest((x, z))), (r, PD + 11.4)], n, PHIL_WALL)
    if p.lod < 2:
        p.lathe(x, z, [(r, PD + 5.0), (r + 0.95, PD + 5.8), (r + 0.95, PD + 6.0), (r, PD + 6.0)], n, PHIL_TRIM, False)
        p.lathe(x, z, [(r + 0.12, lowest((x, z))), (r + 0.12, PD + 1.1), (r, PD + 1.1)], n, PHIL_PLINTH, False)
    p.lathe(x, z, [(r, PD + 10.6), (r + 0.5, PD + 11.2), (r + 0.5, PD + 11.6), (2.6, PD + 11.6)], n, PHIL_TRIM, False)
    p.lathe(x, z, [(2.6, PD + 11.6), (2.6, PD + 13.3), (2.9, PD + 13.5), (2.9, PD + 13.7)], n, PHIL_WALL, False)
    p.lathe(x, z, [(2.9, PD + 13.7), (2.5, PD + 14.6), (1.6, PD + 15.6), (0.5, PD + 16.1), (0.4, PD + 16.8),
                   (0, PD + 17)], n, ROOF)
    p.beam((x, PD + 16.6, z), (x, PD + 21.5, z), 0.14, STEEL)
    if p.lod:
        return
    ring = [(x + (r + 0.85) * cos(2 * pi * i / 24), z + (r + 0.85) * sin(2 * pi * i / 24)) for i in range(24)]
    for a, b in edges(ring):
        for h in (0.15, 1.0):
            p.beam((a[0], PD + 6 + h, a[1]), (b[0], PD + 6 + h, b[1]), 0.07, STEEL)
        p.beam((a[0], PD + 6, a[1]), (a[0], PD + 7, a[1]), 0.06, STEEL)
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        p.beam((m[0], PD + 6, m[1]), (m[0], PD + 7, m[1]), 0.05, STEEL)
    for i in range(8):
        g = Frame((x, z), (x + cos(2 * pi * i / 8 + 0.15), z + sin(2 * pi * i / 8 + 0.15)))
        for base, spring in ((1.7, 3.4), (6.3, 9.0)):
            k = [(-0.62, base), (0.62, base)] + [(0.62 * cos(pi * j / 6), spring + 0.62 * sin(pi * j / 6)) for j in range(7)]
            p.face([g(a, PD + b, r + 0.02) for a, b in k], GLASS_PANE, WINDOW,
                   [(0.5 + a * 0.79, (b - base) / (spring + 0.64 - base)) for a, b in k])
            q = Frame(g.plan(-3, r - 0.06), g.plan(3, r - 0.06))
            archivolt(p, q, 3, PD + spring, 0.58, 0.74, 0.14, PHIL_FRAME, 6)
            for a in (2.28, 3.58):
                p.box(q, a, a + 0.14, PD + base, PD + spring, 0, 0.14, PHIL_FRAME, "bt")
            p.box(q, 2.95, 3.05, PD + base, PD + spring + 0.58, 0.04, 0.12, PHIL_FRAME, "btu")
            p.box(q, 2.38, 3.62, PD + base + (spring - base) * 0.62, PD + base + (spring - base) * 0.62 + 0.1, 0.04, 0.12, PHIL_FRAME, "blr")
        disc(p, Frame(g.plan(-3, 2.55), g.plan(3, 2.55)), 3, PD + 12.5, 0.42, 0, 0.1, PHIL_FRAME, 10)


def philharmonic(p):
    lod, fine = p.lod, p.lod == 0
    f = phil_frame()
    L, C = f.length, P_C1 - P_C0
    hall = rect(f, P_C0, P_C1, -31.4, 0.5)
    g = Frame(hall[0], hall[1])
    low = lowest(*hall)
    cols, wide = cells(0, C, 5, 2.0), cells(0, C, 5, 2.2)
    arches(p, g, 0, C, low, PD + 5.6, cols, PD + 1.5, PD + 3.5, PHIL_WALL, trim=PHIL_FRAME)
    p.openings(g, 0, C, PD + 5.6, PD + 10.2, wide, [(PD + 6.5, PD + 9.7)], PHIL_WALL, 0.35, reveal=PHIL_FRAME)
    surrounds(p, g, wide, [(PD + 6.5, PD + 9.7)], PHIL_TRIM)
    arches(p, g, 0, C, PD + 10.2, PD + 15.4, cols, PD + 11.0, PD + 12.6, PHIL_WALL, trim=PHIL_FRAME)
    pilasters(p, g, [0.45, *(C * i / 5 for i in range(1, 5)), C - 0.45], 0.8, PD + 5.9, PD + 14.6, 0.22, PHIL_TRIM)
    if lod < 2:
        p.box(g, 0, C, low, PD + 1.1, 0, 0.15, PHIL_PLINTH, "b")
        band(p, hall[0], hall[1], PD + 5.4, 0.5, 0.3, PHIL_TRIM)
        p.box(g, C / 2 - 2.1, C / 2 + 2.1, PD + 13.95, PD + 15.4, 0, 0.3, PHIL_TRIM, "b")
        p.text("НАЦІОНАЛЬНА", g, C / 2, PD + 14.8, 0.28, BLACK, 0.05, 0.33)
        p.text("ФІЛАРМОНІЯ", g, C / 2, PD + 14.2, 0.44, BLACK, 0.05, 0.33)
    cornice(p, hall, PD + 15.4, 0.9, 1.1, PHIL_TRIM)
    dentils(p, hall, PD + 14.95, 0.8, 0.4, 0.6, PHIL_TRIM)
    p.cap(hall, PD + 16.5, ROOF)
    slope_roof(p, hall, PD + 16.5, 7, 3.6, ROOF)
    if lod < 2:
        for i in range(6):
            u = min(max(C * i / 5, 0.6), C - 0.6)
            p.box(g, u - 0.5, u + 0.5, PD + 16.5, PD + 18.0, -0.8, 0.2, PHIL_TRIM, "u")
            finial(p, *g.plan(u, -0.3), PD + 18.0, 0.7, 0.35, PHIL_TRIM)
        c, y = C / 2, PD + 16.5
        crest = [(c - 2.6, y), (c + 2.6, y), (c + 2.6, y + 1.3), (c + 1.8, y + 1.7), (c + 1.7, y + 2.6), (c + 0.9, y + 3.2),
                 (c - 0.9, y + 3.2), (c - 1.7, y + 2.6), (c - 1.8, y + 1.7), (c - 2.6, y + 1.3)]
        extrude(p, g, crest, -0.7, 0.35, PHIL_TRIM)
        disc(p, g, c, y + 1.8, 0.75, 0.35, 0.5, PHIL_WALL)
        railing(p, [g.plan(0.8, 0), g.plan(C - 0.8, 0)], PD + 16.5, 1.0, 0.8, STEEL)
    # Porch balcony on iron posts above the carved door.
    c = C / 2
    if lod < 2:
        p.box(g, c - 4.6, c + 4.6, PD + 5.55, PD + 5.8, 0, 2.6, STEEL, "b")
        p.box(g, c - 0.98, c + 0.98, PD - 0.3, PD + 3.5, -0.33, -0.2, PHIL_FRAME, "b")
    if fine:
        railing(p, [g.plan(c - 4.6, 0), g.plan(c - 4.6, 2.5), g.plan(c + 4.6, 2.5), g.plan(c + 4.6, 0)], PD + 5.8, 1.1, 0.45, STEEL)
        for u in (c - 4.3, c - 1.6, c + 1.6, c + 4.3):
            x, z = g.plan(u, 2.35)
            p.beam((x, ground(x, z) - 0.2, z), (x, PD + 5.6, z), 0.16, STEEL, 6)
        p.text("ФІЛАРМОНІЯ", g, c, PD + 5.0, 0.4, LIT, 0.08, 2.62)
        for rows, cs in (((PD + 6.5, PD + 9.7), wide), ((PD + 1.5, PD + 4.4), cols)):
            for a, b in cs:
                m, h = (a + b) / 2, rows[0] + (rows[1] - rows[0]) * 0.66
                p.box(g, m - 0.06, m + 0.06, *rows, -0.33, -0.24, PHIL_FRAME, "btu")
                p.box(g, a, b, h, h + 0.12, -0.33, -0.24, PHIL_FRAME, "blr")
    # Two storey wings around the hall.
    for left in (True, False):
        u0, u1 = (0, P_C0) if left else (P_C1, L)
        ring = rect(f, u0, u1, -31.4, -0.8)
        outer = 3 if left else 1
        for i, (a, b) in enumerate(edges(ring)):
            h = Frame(a, b)
            yl = lowest(a, b)
            if i == 0:
                cs = [(6.4, 7.7)] if left else [(h.length - 7.7, h.length - 6.4)]
            elif i == outer:
                cs = [c for c in cells(0, h.length, 8, 1.4) if (c[0] > 4.5 if not left else c[1] < h.length - 4.5)]
            elif i == 2:
                cs = cells(0, h.length, 2, 1.4)
            else:
                continue
            arches(p, h, 0, h.length, yl, PD + 5.5, cs, PD + 1.7, PD + 3.4, PHIL_WALL, trim=PHIL_FRAME)
            arches(p, h, 0, h.length, PD + 5.5, PD + 10.6, cs, PD + 6.4, PD + 8.5, PHIL_WALL, trim=PHIL_FRAME)
            band(p, a, b, PD + 5.4, 0.4, 0.2, PHIL_TRIM)
            if lod < 2:
                p.box(h, 0, h.length, yl, PD + 1.1, 0, 0.12, PHIL_PLINTH, "b")
        cornice(p, ring, PD + 10.6, 0.6, 0.9, PHIL_TRIM)
        dentils(p, ring, PD + 10.2, 0.8, 0.35, 0.45, PHIL_TRIM)
        p.cap(ring, PD + 11.5, ROOF)
        phil_tower(p, f, 2.5 if left else L - 2.5, -2.0)
    for i in (1, 2, 3):
        a, b = hall[i], hall[(i + 1) % 4]
        h = Frame(a, b)
        p.wall(a, b, lowest(a, b), PD + 11.5, PHIL_WALL)
        arches(p, h, 0, h.length, PD + 11.5, PD + 15.4, cells(0, h.length, 6, 1.7), PD + 12.1, PD + 13.4, PHIL_WALL, trim=PHIL_FRAME)


def philharmonic_collider(p):
    f = phil_frame()
    solid(p, rect(f, 0, f.length, -31.4, -0.8), PD + 11.5)
    hall = rect(f, P_C0, P_C1, -31.4, 0.5)
    solid(p, hall, PD + 16.5)
    slope_roof(p, hall, PD + 16.5, 7, 3.6, GREY)
    for u in (2.5, f.length - 2.5):
        p.prism(circle(*f.plan(u, -2), 3.1, 8), 66, PD + 15, GREY, GREY)


# ------------------------------------------------------------- Hotel Dnipro

ND = 72.6
N_WING, N_TOP = ND + 30.4, ND + 41.2


def dnipro_parts():
    r = plan(62805181)
    f = Frame(r[15], r[16])
    return f, rect(f, 0, f.length, -15.3, 0), [r[17], r[18], r[0], r[1], r[2], r[3]], [r[5], r[6], r[10], r[11], r[13], r[14]]


def hotel_grid(p, a, b, floors, top):
    """Wide windows between thin ribs, a balustrade strip under each."""
    f = Frame(a, b)
    n = round(f.length / 3.03)
    rows = [(ND + 7.9 + 3.15 * k, ND + 10.2 + 3.15 * k) for k in range(floors)]
    cols = cells(0, f.length, n, 2.35)
    p.openings(f, 0, f.length, ND + 7.0, top, cols, rows, STONE, 0.3, reveal=STONE)
    if p.lod == 2:
        return
    for i in range(n + 1):
        u = min(max(f.length * i / n, 0.22), f.length - 0.22)
        p.box(f, u - 0.2, u + 0.2, ND + 7.0, rows[-1][1] + 0.3, 0, 0.28, STONE, "bu")
    for k in range(0, floors + 1, 1 if p.lod == 0 else 2):
        y = ND + 7.1 + 3.15 * k
        if y < rows[-1][1] + 0.4:
            p.box(f, 0, f.length, y, y + 0.28, 0, 0.42 if k % 2 == 0 else 0.3, STONE, "b")
    if p.lod == 0:
        for k in range(floors):
            for i, (l, r) in enumerate(cols):
                y = rows[k][0]
                p.box(f, l - 0.1, r + 0.1, y + 0.62, y + 0.7, 0.2, 0.28, STEEL, "b")
                p.box(f, l - 0.1, r + 0.1, y - 0.1, y + 0.6, 0.22, 0.25, ROOF, "btulr")
                if (i * 5 + k * 3) % 11 == 0:
                    p.box(f, l + 0.5, l + 1.3, y - 0.75, y - 0.15, 0.3, 0.6, WHITE, "b")


def hotel_dnipro(p):
    lod, fine = p.lod, p.lod == 0
    f, tower, west, east = dnipro_parts()
    L = f.length
    hotel_grid(p, tower[0], tower[1], 10, N_TOP)
    rear(p, tower, N_TOP, STONE, ND + 7.9, skip=(0,), pitch=3.15, bay=4.2, width=2.2)
    if lod < 2:
        p.text("РЕСТОРАН", f, 10.5, ND + 39.5, 0.75, STEEL, 0.12, 0.1)
        p.text("PANORAMA", f, L / 2, ND + 39.3, 1.3, STEEL, 0.12, 0.1)
        p.text("RESTAURANT", f, L - 10.5, ND + 39.5, 0.75, STEEL, 0.12, 0.1)
        p.sweep(tower, N_TOP - 0.3, [(0, 0), (0.4, 0.1), (0.4, 0.4), (0, 0.5)], STONE)
    p.cap(tower, N_TOP + (0.15 if lod < 2 else 0), ROOF)
    # Restaurant set back under a flat canopy.
    core = rect(f, 1.5, L - 1.5, -13.8, -1.6)
    for a, b in edges(core):
        n = round(dist(a, b) / 1.5)
        p.wall(a, b, N_TOP, N_TOP + 3.3, GLASS_PANE, GLASS, (0, n), (0, 1), 1)
    p.prism(rect(f, -0.7, L + 0.7, -16, 0.7), N_TOP + 3.3, N_TOP + 4.1, STONE, ROOF, STONE)
    for a, b in edges(rect(f, 0.3, L - 0.3, -15, -0.3)) if lod < 2 else ():
        h = Frame(a, b)
        n = round(h.length / 3.03)
        for i in range(n):
            u = h.length * i / n
            p.box(h, u, u + 0.45, N_TOP, N_TOP + 3.3, -0.45, 0, STONE, "tu")
    if fine:
        railing(p, rect(f, 0.15, L - 0.15, -15.1, -0.15), N_TOP, 1.0, 1.5, STEEL, True)
    y = N_TOP + 4.1
    p.box(f, L / 2 - 8, L / 2 + 8, y + 1.0, y + 4.6, -5.4, -5.0, BLACK, "")
    p.text("ДНІПРО", f, L / 2, y + 1.7, 2.1, LIT, 0.15, -4.9) if lod < 2 else None
    for u in (L / 2 - 6, L / 2, L / 2 + 6) if lod < 2 else ():
        p.beam(f(u, y, -5.2), f(u, y + 1.1, -5.2), 0.2, STEEL)
        p.beam(f(u, y, -8), f(u, y + 4, -5.4), 0.14, STEEL)
    roof_boxes(p, f, ((6, 5, 2.4), (37, 6, 2.6)), y, STONE)
    # Glazed lobby across the whole centre.
    a, b = tower[0], tower[1]
    low = lowest(a, b)
    p.wall(a, b, low, ND + 7.0, GLASS_PANE, GLASS, (0, 32), (0, 3), 3)
    if lod < 2:
        p.box(f, 1, L - 1, ND + 4.1, ND + 4.7, 0, 2.6, STEEL, "b")
        p.text("ГОТЕЛЬ ДНІПРО", f, L / 2, ND + 4.85, 0.7, LIT, 0.1, 2.4)
    if fine:
        for i in range(33):
            u = 0.1 + (L - 0.2) * i / 32
            p.box(f, u - 0.06, u + 0.06, low, ND + 7.0, 0, 0.16, STEEL, "btu")
        for i in range(9):
            x, z = f.plan(2 + (L - 4) * i / 8, 2.3)
            p.lathe(x, z, [(0.14, ground(x, z) - 0.2), (0.14, ND + 4.1)], 6, STEEL)
        for u in (L / 2 - 3, L / 2 + 0.4):
            p.box(f, u, u + 2.6, low, ground(*f.plan(u, 0.5)) + 2.7, 0.1, 0.3, BLACK, "bu")
    bays = {(1, 0): [("CAFE DNIPRO", BLACK, None, True), (None, None, None, False), (None, None, None, False)],
            (1, 1): [("АПТЕКА", BLACK, None, True), (None, None, None, False), ("КВИТКИ", BLACK, None, False), (None, None, None, False)],
            (2, 4): [("КАСИ", BLACK, None, True), (None, None, None, False), (None, None, None, False)],
            (2, 3): [(None, None, None, False), ("СУВЕНІРИ", BLACK, None, True), (None, None, None, False),
                     (None, None, None, False), ("БАНК", BLACK, None, True)]}
    for k, ring in ((1, west), (2, east)):
        shown = [i for q, i in bays if q == k]
        for i in shown:
            a, b = ring[i], ring[i + 1]
            hotel_grid(p, a, b, 7, N_WING)
            shops(p, Frame(a, b), 0, dist(a, b), ND + 7.0, STEEL, bays[k, i], pier=0.5)
        rear(p, ring, N_WING + 0.9, STONE, ND + 7.9, skip=(*shown, 5), pitch=3.15, bay=3.4, width=1.9, party=(2,) if k == 2 else ())
        cornice(p, ring, N_WING, 0.9, 0.9, STONE)
        dentils(p, ring[:-1] if k == 1 else ring, N_WING - 0.45, 1.0, 0.4, 0.6, STONE, False)
        p.cap(ring, N_WING + 0.92, ROOF)
    annex = plan(1026191361)
    rear(p, annex, ND + 9, STONE, ND + 5.5, skip=(2,))
    p.cap(annex, ND + 9, ROOF)


def dnipro_collider(p):
    f, tower, west, east = dnipro_parts()
    solid(p, tower, N_TOP)
    m = GREY
    p.prism(rect(f, 1.5, f.length - 1.5, -13.8, -1.6), N_TOP, N_TOP + 3.3, m)
    p.prism(rect(f, -0.7, f.length + 0.7, -16, 0.7), N_TOP + 3.3, N_TOP + 4.1, m, m, m)
    solid(p, west, N_WING + 0.9)
    solid(p, east, N_WING + 0.9)
    solid(p, plan(1026191361), ND + 9)


def kh_european_square(lod):
    p = Block(f"kh_european_square_lod{lod}", lod, 21)
    ukrainian_house(p)
    philharmonic(p)
    hotel_dnipro(p)
    return p


def kh_european_square_collider():
    p = Part("kh_european_square_collider", 2)
    house_collider(p)
    philharmonic_collider(p)
    dnipro_collider(p)
    return p


# ------------------------------------------------------- Khreshchatyk 4-16

def figures(p, f, u0, u1, y, h, w, mat, n):
    """Crowd of leaning bodies standing in for a sculpted relief."""
    if p.lod:
        return
    for i in range(n):
        u = u0 + (u1 - u0) * (i + 0.5) / n
        lean = 0.22 * h * sin(i * 2.4)
        tall = h * (0.8 + 0.2 * cos(i * 1.9))
        p.beam(f(u, y, w), f(u + lean, y + tall * 0.75, w + 0.08), h * 0.2, mat, 5)
        p.beam(f(u + lean, y + tall * 0.6, w + 0.1), f(u + lean * 2 + h * 0.3, y + tall * 0.55, w + 0.05), h * 0.1, mat, 3)
        disc(p, f, u + lean * 1.15, y + tall * 0.88, h * 0.11, w, w + 0.2, mat, 6)


def urn(p, f, u, y, h, mat):
    if p.lod == 0:
        x, z = f.plan(u, 0.12)
        p.lathe(x, z, [(0.1, y), (0.16, y + h * 0.1), (0.36, y + h * 0.5), (0.4, y + h * 0.7), (0.2, y + h * 0.8),
                       (0.08, y + h)], 8, mat)


def coolers(p, f, cols, rows, step):
    """Condenser boxes under some of the windows, as on every old front here."""
    if p.lod == 0:
        for i, (a, b) in enumerate(cols):
            for j, (c, _) in enumerate(rows):
                if (i * 7 + j * 5) % step == 1:
                    p.box(f, b - 0.75, b + 0.1, c - 0.75, c - 0.15, 0.02, 0.38, WHITE, "b")


def number_4(p):
    """1980s offices: a slab with faceted bays at the street, a lower wing behind a granite portico."""
    r = plan(512140077)
    a, b = Frame(r[3], r[9]), Frame(r[10], r[15])
    D, lod = 72.0, p.lod
    tall, low = D + 35.5, D + 28.2
    pitch = 2.95
    rows = lambda y0, top: [(y, y + 1.55) for y in (y0 + pitch * k for k in range(14)) if y + 2.4 < top]
    front, deep = rect(a, 0, a.length, -7, 0), rect(a, 0, a.length, -21.4, -7)
    for ring, top, skip in ((front, D + 32.4, (2,)), (deep, tall, ())):
        for i, (q, s) in enumerate(edges(ring)):
            f = Frame(q, s)
            if i in skip:
                continue
            y0 = D + 32.4 if ring is deep and i == 0 else D + 7.0 if i < 2 else lowest(q, s)
            n = {0: 3, 1: 2 if ring is front else 4, 2: 2, 3: 2}[i]
            p.openings(f, 0, f.length, y0, top, cells(0, f.length, n, 1.5), rows(D + 8.2 if y0 < D + 8 else y0 + 0.9, top),
                       GREY, 0.25, reveal=GREY)
        parapet(p, ring, top, 1.0, GREY) if lod < 2 else None
        p.cap(ring, top, ROOF)
    levels = [(y + 0.05, y + 1.65) for y in (D + 8.2 + pitch * k for k in range(8))]
    oriel(p, a, a.length / 2, 3.8, 1.5, D + 7.6, D + 31.0, levels, GREY, 0.8)
    e = Frame(deep[1], deep[2])
    oriel(p, e, 7.2, 3.6, 1.3, D + 7.6, D + 33.2, [*levels, (D + 31.85, D + 33.0)], GREY, 0.8)
    oriel(p, Frame(front[1], front[2]), 3.5, 3.2, 1.2, D + 7.6, D + 30.4, levels[:-1], GREY, 0.8)
    if lod < 2:
        for i in range(8):
            for ring, k in ((front, 0), (front, 1), (deep, 1)):
                band(p, ring[k], ring[k + 1], D + 7.35 + pitch * i, 0.22, 0.08, GREY)
    # Lower wing with projecting stair bays and a stepped attic.
    wing = rect(b, -9.7, b.length, -11.4, 0)
    f = Frame(b.plan(0), b.plan(b.length))
    p.openings(f, 0, f.length, D + 7, low, cells(0, f.length, 7, 1.6), rows(D + 8.2, low), GREY, 0.25, reveal=GREY)
    rear(p, wing, low, GREY, D + 5.2, skip=(0, 1), pitch=pitch)
    side = Frame(wing[1], wing[2])
    p.openings(side, 0, side.length, D + 7, low, cells(0, side.length, 3, 1.7), rows(D + 8.2, low), GREY,
               0.25, reveal=GREY)
    p.wall(wing[0], b.plan(0), D + 20, low, GREY)
    p.cap(wing, low, ROOF)
    for u in (4.8, 14.3):
        oriel(p, b, u, 3.6, 1.3, D + 7.6, low - 2.2, levels[:-1], GREY, 0.8)
    if lod < 2:
        parapet(p, rect(b, -0.3, b.length, -11.4, 0), low, 0.9, GREY)
        p.box(b, 13, b.length - 0.6, low, low + 2.6, -9, -3, GREY, "u", ROOF)
        p.box(a, 2, 7.5, tall, tall + 3, -19, -11, GREY, "u", ROOF)
    # Polished granite base and the portico across the yard.
    shops(p, a, 0, a.length, D + 7.0, GRANITE, [(None, None, None, True), (None, None, None, False)], pier=0.8)
    for q, s in ((front[1], deep[2]), wing[1:3]):
        shops(p, Frame(q, s), 0, dist(q, s), D + 7.0, GRANITE,
              [(None, None, None, k == 2) for k in range(round(dist(q, s) / 4))], pier=0.9)
    deck = rect(a, a.length, a.length + 22.2, -21.4, -10)
    p.prism(deck, D + 5.6, D + 7.3, GRANITE, ROOF, GRANITE)
    g = Frame(b.plan(0, 5), b.plan(b.length, 5))
    lowline = lowest(g.plan(0), g.plan(g.length))
    p.wall(g.plan(0), g.plan(g.length), lowline, D + 5.6, GLASS_PANE, GLASS, (0, 12), (0, 2), 2)
    for u in range(7):
        x = 0.6 + (g.length - 1.2) * u / 6
        p.box(g, x - 0.45, x + 0.45, lowline - 1, D + 5.6, 5.2, 6.2, GRANITE, "tu")
        if lod == 0:
            p.box(g, x - 0.1, x + 0.1, lowline, D + 5.6, 0, 0.15, BLACK, "btu")
    shops(p, Frame(deck[1], deck[2]), 0, dist(deck[1], deck[2]), D + 5.6, GRANITE,
          [("КАВА", BLACK, None, True), (None, None, None, False), (None, None, None, False)], pier=0.6)


def number_6(p):
    """1911-13 bank house: pale stone, side bays, sculpted pediment."""
    r = plan(260794542)
    f = Frame(r[3], r[4])
    D, L, lod = 73.0, f.length, p.lod
    base, top = D + 8.5, D + 28.4
    low = [(D + 9.4, D + 12.0), (D + 13.4, D + 16.0), (D + 17.4, D + 20.0)]
    high = [(D + 21.5, D + 23.6), (D + 25.0, D + 27.1)]
    zones = ((0, 4.5, 0.55), (4.5, 13.3, 0), (13.3, 22.6, 0.55), (22.6, 31.4, 0), (31.4, L, 0.55))
    shops(p, f, 0, L, D + 4.5, GRANITE, [
        ("24H", BLACK, None, True), ("МАГІЯ", BLACK, None, False), (None, BLACK, AWNING, False),
        ("РЕСТОРАН", BLACK, None, True), ("ОЩАДБАНК", BLACK, None, False), (None, BLACK, AWNING, True),
        ("ZEFIR", BLACK, None, False), (None, BLACK, None, True)], pier=0.45)
    for k, (u0, u1, out) in enumerate(zones):
        g = step_out(p, f, u0, u1, out, D + 4.5, top + (3.2 if k in (0, 4) else 0), CREAM) if out else Frame(f.plan(u0), f.plan(u1))
        w = u1 - u0
        if k in (1, 3):
            trio = [c for l, q in cells(0, w, 2, 3.5) for c in ((l, l + 1.05), (l + 1.22, l + 2.28), (l + 2.45, l + 3.5))]
            p.openings(g, 0, w, D + 4.5, base, cells(0, w, 2, 3.3), [(D + 5.2, D + 7.8)], GRANITE, 0.3, reveal=GRANITE)
            p.openings(g, 0, w, base, top, trio, low + high, CREAM, 0.35, reveal=CREAM)
            pilasters(p, g, (w / 2,), 0.6, base, top - 0.6, 0.25, CREAM)
            coolers(p, g, trio, low + high, 13)
            if lod < 2:
                for y in (D + 12.35, D + 16.35, D + 23.95):
                    for l, q in cells(0, w, 2, 3.5):
                        p.box(g, l, q, y, y + 0.7, 0, 0.12, CREAM, "b")
            if lod == 0:
                n = 7
                for i in range(n):
                    p.box(g, w * i / n, w * i / n + 0.35, top + 0.8, top + 2.0, -0.4, 0.1, CREAM, "u")
                railing(p, [g.plan(0, -0.1), g.plan(w, -0.1)], top + 0.8, 1.0, 0.7, BLACK)
        elif k == 2:
            three = cells(0.5, w - 0.5, 3, 2.1)
            p.openings(g, 0, w, D + 4.5, base, three, [(D + 5.2, D + 7.8)], GRANITE, 0.3, reveal=GRANITE)
            p.openings(g, 0, w, base, top, three, low + high, CREAM, 0.4, reveal=CREAM)
            pilasters(p, g, (0.45, w / 2 - 1.38, w / 2 + 1.38, w - 0.45), 0.55, base, top, 0.35, CREAM)
            gable(p, g, 0, w, top, 3.4, 5.0, 1.0, CREAM)
            if lod < 2:
                extrude(p, g, [(1.0, top + 0.9), (w - 1.0, top + 0.9), (w - 1.0, top + 3.2), (w / 2, top + 4.3), (1.0, top + 3.2)],
                        0, 0.06, GREY)
            figures(p, g, 1.4, w - 1.6, top + 1.0, 2.3, 0.15, CREAM, 9)
            balcony(p, g, w / 2, 7.6, D + 17.2, BLACK, CREAM, 1.3)
            balcony(p, g, w / 2, 7.8, D + 9.2, BLACK, CREAM, 1.0)
            for a, b in three:
                balcony(p, g, (a + b) / 2, 2.3, D + 24.8, CREAM, CREAM, 0.8)
            if lod == 0:
                for a, b in three:
                    for u in (a + 0.1, b - 0.4):
                        p.box(g, u, u + 0.3, D + 23.8, D + 24.65, 0, 0.6, CREAM, "bt")
        else:
            pair = cells(0.3, w - 0.3, 2, 1.1)
            p.openings(g, 0, w, D + 4.5, base, cells(0, w, 1, 2.2), [(D + 5.2, D + 7.8)], GRANITE, 0.3, reveal=GRANITE)
            p.openings(g, 0, w, base, top + 3.2, pair, high, CREAM, 0.35, reveal=CREAM)
            oriel(p, g, w / 2, 3.5, 0.9, D + 9.0, D + 20.6, low, CREAM, 1.0)
            if lod < 2:
                p.box(g, -0.1, w + 0.1, top + 2.6, top + 3.3, -0.8, 0.45, CREAM, "")
                p.box(g, 0.7, w - 0.7, top + 0.4, top + 2.3, 0, 0.12, GREY, "b")
            figures(p, g, 0.9, w - 1.1, top + 0.5, 1.5, 0.16, CREAM, 3)
            if lod == 0:
                balcony(p, g, w / 2, 3.2, D + 21.1, CREAM, CREAM, 1.0)
                for u in (1.0, 1.9, 2.8):
                    p.box(g, u, u + 0.4, D + 24.0, D + 24.7, 0, 0.35, CREAM, "b")
    band(p, f.plan(0), f.plan(L), base - 0.35, 0.5, 0.7, CREAM)
    band(p, f.plan(0), f.plan(L), D + 20.6, 0.45, 0.75, CREAM)
    line = [f.plan(0), f.plan(L)]
    cornice(p, line, top - 0.3, 0.8, 1.1, CREAM, False)
    dentils(p, line, top - 0.65, 0.9, 0.4, 0.55, CREAM, False)
    rear(p, r, top + 0.8, CREAM, D + 4, skip=(3,), party=(2, 4, 5), pitch=3.95, height=2.2)
    p.cap(r, top + 0.8, ROOF)
    for k in (0, 4):
        u0, u1, _ = zones[k]
        p.box(f, u0, u1, top + 0.8, top + 3.2, -4, 0, CREAM, "uf", ROOF)
    roof_boxes(p, f, ((8, 3, 2.2), (25, 4, 1.8)), top + 0.8, CREAM)


def number_8(p):
    """Terracotta bank: arcaded grey base, three giant orders, urns under a stepped attic."""
    r = plan(260794543)
    f = Frame(r[1], r[3])
    D, L, lod = 73.0, f.length, p.lod
    cols = cells(0.5, L - 0.5, 5, 1.6)
    mid = [(a + b) / 2 for a, b in cols]
    shop = cells(0.5, L - 0.5, 5, 2.5)
    # Gateway, three bank windows, corner door.
    shops(p, f, 0, L, D + 4.5, UMBER, [(None, None, None, True), ("YULTEX", None, None, False), ("БАНК", None, None, False),
                                       ("ЮНЕКС", None, None, True), ("АЛЬФА-БАНК", BLACK, None, True)], pier=0.75)
    arches(p, f, 0, L, D + 4.5, D + 9.0, shop, D + 5.3, D + 7.0, UMBER, 0.45)
    if lod == 0:
        for m in mid:
            # Rounded shades in the arched windows.
            arc = [(m - 1.2 * cos(pi * i / 6), 1.1 * sin(pi * i / 6)) for i in range(7)]
            for (ua, ha), (ub, hb) in zip(arc, arc[1:]):
                p.face([f(ua, D + 6.9, 0.8 * ha), f(ub, D + 6.9, 0.8 * hb), f(ub, D + 7.0 + hb, -0.1), f(ua, D + 7.0 + ha, -0.1)], BLACK)
    rows = [(D + 10.2, D + 12.7), (D + 14.0, D + 16.4), (D + 17.7, D + 20.0)]
    attic = [(D + 22.7, D + 24.6)]
    p.openings(f, 0, L, D + 9.0, D + 26.4, cols, rows + attic, ROSE, 0.35, reveal=ROSE)
    surrounds(p, f, cols, rows[:1], ROSE, "pediment")
    surrounds(p, f, cols, rows[1:], ROSE)
    band(p, f.plan(0), f.plan(L), D + 8.7, 0.6, 0.45, UMBER)
    for m in ((mid[i] + mid[i + 1]) / 2 for i in range(4)):
        if lod < 2:
            p.box(f, m - 0.55, m + 0.55, D + 9.3, D + 20.9, 0, 0.35, ROSE, "b")
        if lod == 0:
            p.box(f, m - 0.7, m + 0.7, D + 9.3, D + 10.2, 0, 0.5, ROSE, "b")
            for k in range(3):
                p.box(f, m - 0.58 - 0.1 * k, m + 0.58 + 0.1 * k, D + 19.4 + 0.45 * k, D + 19.75 + 0.45 * k, 0, 0.42 + 0.1 * k, UMBER, "b")
            for k in (-0.35, 0.05):
                p.box(f, m + k, m + k + 0.3, D + 10.2, D + 19.4, 0.35, 0.41, ROSE, "btu")
        if lod < 2:
            p.box(f, m - 0.45, m + 0.45, D + 22.5, D + 24.7, 0, 0.05, UMBER, "b")
        urn(p, f, m, D + 22.6, 1.8, UMBER)
    if lod < 2:
        a, b = mid[0] + 1.2, mid[4] - 1.2
        p.box(f, a, b, D + 20.9, D + 21.5, 0, 0.45, ROSE, "b")
        p.box(f, a - 0.2, b + 0.2, D + 21.5, D + 22.0, 0, 1.0, UMBER, "b")
        dentils(p, [f.plan(a, 0), f.plan(b, 0)], D + 21.05, 0.7, 0.35, 0.7, ROSE, False)
        for i in (0, 4):
            balcony(p, f, mid[i], 2.6, D + 9.6, UMBER, UMBER, 0.6)
        if lod == 0:
            coolers(p, f, cols, rows[1:] + attic, 9)
            p.text("БАНК «ХРЕЩАТИК»", f, L / 2, D + 9.4, 0.62, LIT, 0.1, 0.56)
    front = [f.plan(0), f.plan(L)]
    cornice(p, front, D + 25.9, 0.6, 0.7, ROSE, False)
    dentils(p, front, D + 25.6, 0.5, 0.25, 0.35, UMBER, False)
    p.box(f, 0, L, D + 26.4, D + 27.3, -0.6, 0, ROSE, "u")
    p.box(f, 3.6, L - 3.6, D + 27.3, D + 28.5, -0.6, 0.1, ROSE, "u")
    rear(p, r, D + 26.4, ROSE, D + 3.5, skip=(1, 2), party=(0, 3, 4), pitch=3.8)
    p.cap(r, D + 26.4, ROOF)
    roof_boxes(p, f, ((5, 2, 1.8), (14, 3, 2.0)), D + 26.4, UMBER)


def number_10(p):
    """Volga-Kama bank: dark stone temple front with a broken pediment."""
    r = plan(260794534)
    f = Frame(r[1], r[2])
    D, L, lod = 72.0, f.length, p.lod
    mid = [2.55, 6.75, L / 2, L - 6.75, L - 2.55]
    cols = [(m - 0.8, m + 0.8) for m in mid]
    top = D + 26.4
    y0 = lowest(r[1], r[2])
    # Rusticated arcade: carriage gate, shop, door, cash office.
    doors = [(m - 1.35, m + 1.35) for m in (2.55, 7.4, L - 7.4, L - 2.55)]
    arches(p, f, 0, L, y0, D + 5.0, doors, ground(*f.plan(L / 2, 1)) - 0.1 if lod < 2 else y0, D + 2.7, SOOT, 0.6)
    if lod < 2:
        p.box(f, doors[0][0], doors[0][1], y0 + 1, D + 2.7, -0.55, -0.35, AWNING, "b")
        p.box(f, L / 2 - 0.9, L / 2 + 0.9, y0 + 1, D + 2.4, 0, 0.12, UMBER, "bu")
        p.box(f, L / 2 - 1.3, L / 2 + 1.3, D + 2.9, D + 3.1, 0, 1.2, BLACK, "b")
    if lod == 0:
        p.text("H", f, 4.97, D + 3.9, 0.7, LIT, 0.1, 0.25)
        for m in (2.55, 7.4, L - 7.4, L - 2.55):
            for i in range(9):
                t = pi * (i + 0.5) / 9
                q = [(m + 1.4 * cos(t + e), D + 2.7 + 1.4 * sin(t + e)) for e in (-0.13, 0.13)]
                o = [(m + 2.2 * cos(t + e), D + 2.7 + 2.2 * sin(t + e)) for e in (-0.13, 0.13)]
                extrude(p, f, [q[0], o[0], o[1], q[1]], 0, 0.16 if i != 4 else 0.3, SOOT)
    rows = [(D + 5.9, D + 8.2), (D + 9.9, D + 12.3), (D + 13.9, D + 16.2), (D + 17.9, D + 20.0), (D + 23.1, D + 25.0)]
    p.openings(f, 0, L, D + 5.0, top, cols, rows, SOOT, 0.35, reveal=SOOT, sill=SOOT if lod == 0 else None)
    coolers(p, f, cols, rows, 4)
    front = [f.plan(0), f.plan(L)]
    if lod == 0:
        cuts = [0, *(e for c in cols for e in (c[0] - 0.15, c[1] + 0.15)), L]
        for y in (5.3, 6.1, 6.9, 7.7, 8.5):
            for a, b in zip(cuts[::2], cuts[1::2]):
                for u, v in ((a + 0.05, (a + b) / 2 - 0.04), ((a + b) / 2 + 0.04, b)):
                    p.box(f, u, v, D + y, D + y + 0.68, 0, 0.09, SOOT, "b")
    band(p, *front, D + 9.2, 0.35, 0.35, SOOT)
    # Stone box bays carrying balconies over the outer windows.
    for m in (mid[0], mid[4]):
        if lod == 2:
            continue
        for u in (m - 1.5, m + 0.95):
            p.box(f, u, u + 0.55, D + 9.6, D + 12.9, 0, 0.8, SOOT, "bu")
        p.box(f, m - 1.7, m + 1.7, D + 12.9, D + 13.5, 0, 1.0, SOOT, "b")
        p.box(f, m - 1.6, m + 1.6, D + 9.1, D + 9.6, 0, 0.95, SOOT, "b")
        for u in (m - 1.4, m + 1.0) if lod == 0 else ():
            p.box(f, u, u + 0.4, D + 8.3, D + 9.1, 0, 0.6, SOOT, "b")
        balcony(p, f, m, 3.2, D + 13.5, SOOT, SOOT, 0.9)
    # Four giant pilasters over the middle windows, reliefs between floors.
    a, b = mid[1] - 1.9, mid[3] + 1.9
    if lod < 2:
        for i, u in enumerate((a + 0.45, (mid[1] + mid[2]) / 2, (mid[2] + mid[3]) / 2, b - 0.45)):
            p.box(f, u - 0.5, u + 0.5, D + 9.6, D + 20.8, 0, 0.4, SOOT, "b")
            if lod == 0:
                p.box(f, u - 0.65, u + 0.65, D + 9.6, D + 10.6, 0, 0.55, SOOT, "b")
                for k in range(3):
                    p.box(f, u - 0.52 - 0.09 * k, u + 0.52 + 0.09 * k, D + 19.4 + 0.45 * k, D + 19.75 + 0.45 * k, 0, 0.5 + 0.1 * k, SOOT, "b")
                for k in (-0.32, -0.04, 0.24):
                    p.box(f, u + k, u + k + 0.12, D + 10.6, D + 19.3, 0.4, 0.46, SOOT, "btu")
        p.box(f, a, b, D + 20.8, D + 22.0, 0, 0.35, SOOT, "b")
        p.box(f, a - 0.25, b + 0.25, D + 22.0, D + 22.5, 0, 1.0, SOOT, "b")
        for i in range(12 if lod == 0 else 0):
            u = a + (b - a) * (i + 0.5) / 12
            disc(p, f, u, D + 21.4, 0.36, 0.35, 0.5, SOOT, 10)
        for m in mid[1:4]:
            p.box(f, m - 1.05, m + 1.05, D + 16.6, D + 17.6, 0, 0.08, GREY, "b")
            figures(p, f, m - 1.0, m + 0.8, D + 16.65, 0.95, 0.12, SOOT, 5)
            disc(p, f, m, D + 13.1, 0.42, 0, 0.22, SOOT, 10)
    band(p, f.plan(0), f.plan(a - 0.3), D + 22.1, 0.35, 0.4, SOOT)
    band(p, f.plan(b + 0.3), f.plan(L), D + 22.1, 0.35, 0.4, SOOT)
    for l, q in ((0, 4.6), (L - 4.6, L)):
        line = [f.plan(l), f.plan(q)]
        cornice(p, line, top, 1.0, 0.8, SOOT, False)
        dentils(p, line, top - 0.35, 1.0, 0.4, 0.8, SOOT, False)
    gable(p, f, 4.6, L - 4.6, top - 0.02, 1.5, 3.6, 1.0, SOOT)
    if lod < 2:
        for u, s in ((L / 2, 0.95), (L / 2 - 1.75, 0.6), (L / 2 + 1.75, 0.6)):
            disc(p, f, u, top + 0.9, s, 0, 0.18, SOOT)
            disc(p, f, u, top + 0.9, s * 0.6, 0.18, 0.3, SOOT, 10)
        for i in range(9 if lod == 0 else 0):
            u = 5.4 + (L - 10.8) * i / 8
            h = 1.0 + 2.1 * (1 - abs(u - L / 2) / (L / 2 - 4.6))
            p.box(f, u - 0.2, u + 0.2, top + h - 0.05, top + h + 0.55, 0, 0.45, SOOT, "b")
    rear(p, r, top + 0.6, SOOT, D + 3, skip=(1,), party=(0, 2), pitch=4)
    p.cap(r, top + 0.6, ROOF)
    roof_boxes(p, f, ((6, 2, 1.6), (13, 2, 1.6)), top + 0.6, SOOT)


def number_12(p):
    """Grey tenement with a white two storey crown added on top."""
    r = plan(260794538)
    f = Frame(r[2], r[3])
    D, L, lod = 69.3, f.length, p.lod
    cols = cells(0.7, L - 0.7, 11, 1.25)
    shops(p, f, 0, L, D + 4.9, GREY, [
        ("PRIME CAFE", BLACK, None, True), (None, None, None, False), ("ШОКОЛАД", BLACK, None, False),
        (None, None, None, True), ("ANDYBAR", BLACK, AWNING, True), (None, None, None, False),
        ("НЕГОРЧИТ", BLACK, None, True), ("ІНБЛУ", BLACK, None, False)], pier=0.45)
    top = D + 20.6
    arches(p, f, 0, L, D + 4.9, D + 8.6, cols, D + 5.7, D + 7.3, GREY, trim=GREY)
    rows = [(D + 9.6, D + 11.7), (D + 13.8, D + 15.9), (D + 17.2, D + 19.2)]
    p.openings(f, 0, L, D + 8.6, top, cols, rows, GREY, 0.3, reveal=GREY, sill=GREY if lod == 0 else None)
    surrounds(p, f, cols, rows[2:], GREY)
    surrounds(p, f, cols, rows[1:2], GREY, "pediment", skip=[(i, 0) for i in range(11) if i not in (0, 5, 10)])
    coolers(p, f, cols, rows, 3)
    bay = (L - 1.4) / 11
    pilasters(p, f, [0.7 + bay * i for i in (1, 2, 4, 5, 6, 7, 9, 10)], 0.5, D + 5.2, D + 12.2, 0.18, GREY)
    front = [f.plan(0), f.plan(L)]
    band(p, *front, D + 8.3, 0.3, 0.2, GREY)
    band(p, *front, D + 12.3, 0.55, 0.45, GREY)
    if lod == 0:
        # Iron and glass canopy rods over the shops.
        p.box(f, 0.6, L - 0.6, D + 4.95, D + 5.03, 0, 1.4, BLACK, "b")
        for i in range(12):
            u = 0.8 + (L - 1.6) * i / 11
            p.beam(f(u, D + 5.0, 1.35), f(u, D + 6.6, 0.05), 0.06, BLACK, 3)
    cornice(p, front, top, 1.0, 0.9, GREY, False)
    dentils(p, front, top - 0.4, 0.8, 0.4, 0.75, GREY, False)
    # Recessed terrace floor, then the white attic with a segmental gable.
    y = top + 0.9
    back = Frame(f.plan(0, -1.8), f.plan(L, -1.8))
    p.openings(back, 0, L, y, y + 3.0, cells(0.5, L - 0.5, 14, 1.7), [(y + 0.8, y + 2.6)], WHITE, 0.1, reveal=WHITE)
    if lod < 2:
        p.cap(rect(f, 0, L, -1.8, 0), y, ROOF)
        for u in (0.5, 2.6, L / 2 - 6, L / 2 - 2.2, L / 2 + 2.2, L / 2 + 6, L - 2.6, L - 0.5):
            p.box(f, u - 0.35, u + 0.35, y, y + 2.7, -1.0, -0.2, WHITE, "tu")
        p.box(f, 0.2, L - 0.2, y + 0.9, y + 0.98, -0.6, -0.5, BLACK)
    p.box(f, L / 2 - 5.8, L / 2 + 5.8, y, y + 2.7, -1.7, -0.5, WHITE, "bt")
    if lod < 2:
        for a, b in cells(L / 2 - 5.6, L / 2 + 5.6, 3, 2.9):
            p.box(f, a, b, y + 0.6, y + 2.4, -0.5, -0.44, GLASS_PANE, "b")
    y += 2.7
    p.box(f, 0, L, y, y + 0.7, -2, 0.35, WHITE, "")
    small = [c for m in (6.1, L - 6.1) for c in cells(m - 3.4, m + 3.4, 4, 1.0)]
    p.openings(f, 0, L, y + 0.7, y + 3.4, small, [(y + 1.2, y + 2.7)], WHITE, 0.2, reveal=WHITE)
    p.box(f, 0, L, y + 3.4, y + 3.9, -0.6, 0.35, WHITE, "u")
    c = L / 2
    n = 12 if lod == 0 else 6
    hood = lambda q, h: [(c - q * cos(pi * i / n), y + 1.0 + h * sin(pi * i / n)) for i in range(n + 1)]
    extrude(p, f, [(c - 5.0, y + 0.7), (c + 5.0, y + 0.7), *hood(5.0, 5.4)[::-1]], -0.7, 0.45, WHITE)
    if lod < 2:
        glass = [(c - 2.6, y + 0.9), (c + 2.6, y + 0.9), *hood(2.6, 2.4)[::-1][1:-1]]
        extrude(p, f, glass, 0.4, 0.5, GLASS_PANE)
        archivolt(p, f, c, y + 0.9, 4.2, 5.2, 0.75, WHITE, 14)
        for u in (1.9, L - 1.9):
            extrude(p, f, [(u - 1.8, y + 3.4), (u + 1.8, y + 3.4), (u + 1.5, y + 4.5), (u, y + 5.0), (u - 1.5, y + 4.5)], -0.6, 0.3, WHITE)
            disc(p, f, u, y + 2.4, 0.95, 0, 0.12, WHITE, 14)
            disc(p, f, u, y + 2.4, 0.7, 0.12, 0.16, GLASS_PANE, 14)
        p.text("САЛКОМ", f, c, y + 4.0, 0.75, LIT, 0.1, 0.55)
        p.beam(f(c, y + 6, -1), f(c, y + 11, -1), 0.12, BLACK)
    rear(p, r, y + 0.7, GREY, D + 4, skip=(2,), party=(0, 1, 3), pitch=3.6)
    p.cap(r, y + 0.7, ROOF)
    p.box(f, 0, L, y + 0.7, y + 3.9, -9, -0.6, WHITE, "uf", ROOF)


def number_14(p):
    """Hotel Khreshchatyk: tiled slab with five strips of boxed balconies under gilded clocks."""
    r = plan(260794539)
    f = Frame(r[3], r[4])
    D, L, lod = 66.4, f.length, p.lod
    base, top = D + 7.4, D + 31.0
    mids = [4.6 + 8.35 * i for i in range(5)]
    half = 2.1
    cuts = [0, *(e for m in mids for e in (m - half, m + half)), L]
    for a, b in zip(cuts[::2], cuts[1::2]):
        quad(p, f, a, b, base, top, 0, WHITE)
    head = top - 5.6
    for m in mids:
        a, b = m - half, m + half
        quad(p, f, a, b, top - 1.7, top, 0, WHITE)
        g = Frame(f.plan(a, -0.55), f.plan(b, -0.55)) if lod < 2 else Frame(f.plan(a), f.plan(b))
        rows = [(base + 1.35 + 2.42 * k, base + 2.35 + 2.42 * k) for k in range(7)]
        p.openings(g, 0, 2 * half, base, top - 1.7, [(0.55, 1.75), (2.45, 3.65)], rows, UMBER, 0.12, reveal=BLACK)
        if lod == 2:
            continue
        for u, s in ((a, 1), (b, -1)):
            x = [f(u, base, 0), f(u, base, -0.55), f(u, top - 1.7, -0.55), f(u, top - 1.7, 0)]
            p.face(x if s > 0 else x[::-1], WHITE)
        for k in range(8):
            y = base + 0.2 + 2.42 * k
            for u in (0.4, 2.3):
                if k < 7:
                    p.box(g, u, u + 1.5, y, y + 1.05, 0, 0.75, GREY if (k + (u > 1)) % 2 else CREAM, "b")
        # Stepped terracotta hood with the clock face.
        c, y = half, head + 1.0
        extrude(p, g, [(0.05, y - 1.0), (2 * half - 0.05, y - 1.0), (2 * half - 0.05, y + 1.5), (c + 1.4, y + 1.5), (c + 1.4, y + 2.3), (c - 1.4, y + 2.3),
                       (c - 1.4, y + 1.5), (0.05, y + 1.5)], 0, 0.3, UMBER)
        disc(p, g, c, y + 0.45, 1.0, 0.3, 0.4, LIT, 18)
        disc(p, g, c, y + 0.45, 0.78, 0.4, 0.46, WHITE, 18)
        if lod == 0:
            for i in range(12):
                t = 2 * pi * i / 12
                p.beam(g(c + 0.35 * cos(t), y + 0.45 + 0.35 * sin(t), 0.48), g(c + 0.7 * cos(t), y + 0.45 + 0.7 * sin(t), 0.48), 0.07, LIT, 3)
            p.box(g, c - 1.35, c + 1.35, y + 1.75, y + 1.9, 0.3, 0.42, LIT, "b")
            p.box(g, c - 0.09, c + 0.09, base, head, 0, 0.3, WHITE, "btu")
    if lod == 0:
        for m0, m1 in zip([0, *(m + half for m in mids)], [*(m - half for m in mids), L]):
            for i in range(1, 11):
                y = base + 2.1 * i
                p.box(f, m0, m1, y, y + 0.05, 0, 0.03, GREY, "blr")
    band(p, f.plan(0), f.plan(L), top - 0.5, 0.5, 0.12, WHITE)
    # Double height smoked glass base with one sign per tenant.
    low = lowest(r[3], r[4])
    p.wall(f.plan(0, -0.6), f.plan(L, -0.6), low, base, BLACK if lod == 2 else GLASS_PANE, GLASS, (0, 26), (0, 3), 3)
    p.face([f(0, base, -0.6), f(L, base, -0.6), f(L, base, 0), f(0, base, 0)], BLACK)
    if lod < 2:
        for i in range(6):
            u = min(max(L * i / 5, 0.5), L - 0.5)
            p.box(f, u - 0.5, u + 0.5, low, base, -0.6, 0, GRANITE, "btu")
        for u0, u1, mat, value, ink in ((0.2, 11.2, BLACK, "KHRESCHATYK HOTEL", LIT), (12, 20.8, AWNING, "АЛЬФА-БАНК", WHITE),
                                        (29.2, L - 0.1, WHITE, "OTRADA", UMBER)):
            p.box(f, u0, u1, base - 1.5, base, 0, 0.35, mat, "b")
            p.text(value, f, (u0 + u1) / 2, base - 1.1, 0.85 if len(value) < 12 else 0.6, ink, 0.08, 0.4)
        p.box(f, 3, 9, D + 3.7, D + 4.0, -0.5, 3.0, BLACK, "b")
    if lod == 0:
        for i in range(27):
            u = 0.1 + (L - 0.2) * i / 26
            p.box(f, u - 0.05, u + 0.05, low, base - 1.5, -0.6, -0.48, BLACK, "btu")
        for u in (5.2, 15.5, 25.0, 36.0):
            y = ground(*f.plan(u, 0.6))
            p.box(f, u - 1, u + 1, y - 0.5, y + 2.5, -0.6, -0.35, BLACK, "bu")
            p.box(f, u - 0.85, u + 0.85, y + 0.1, y + 2.35, -0.35, -0.32, GLASS_PANE, "b")
    rear(p, r, top, WHITE, D + 6, skip=(3,), party=(0, 1, 2), pitch=2.42 * 1.25)
    p.cap(r, top, ROOF)
    p.box(f, 3, L - 5, top, top + 2.2, -14, -5, SOOT, "u", ROOF)


def number_16(p):
    """Concrete frame beside the Trade Unions: thin piers, deep roof slab, glazed stair tower."""
    r = plan(27830543)
    f = Frame(r[1], r[2])
    D, L, lod = 65.4, f.length, p.lod
    top, stair = 94.4, 19.2
    base = D + 7.2
    inner = Frame(f.plan(0, -1.1), f.plan(stair, -1.1)) if lod < 2 else Frame(f.plan(0), f.plan(stair))
    rows = [(base + 1.0 + 3.6 * k, base + 3.0 + 3.6 * k) for k in range(6)]
    p.openings(inner, 0, stair, base, top, cells(0, stair, 10, 1.45), rows, CERAMIC, 0.15, reveal=CERAMIC)
    low = lowest(r[1], r[2])
    p.wall(f.plan(0, -2.4), f.plan(L, -2.4), low, base, GLASS_PANE, GLASS, (0, 14), (0, 3), 3)
    p.face([f(0, base, -2.4), f(L, base, -2.4), f(L, base, 0), f(0, base, 0)], CERAMIC)
    for i in range(6):
        u = min(max(stair * i / 5, 0.4), stair - 0.4)
        p.box(f, u - 0.38, u + 0.38, low, top, -2.4 if lod < 2 else 0, 0.1, CERAMIC, "bt")
    if lod < 2:
        p.box(f, 0.03, L, base, base + 0.9, -1.1, 0.25, UMBER, "b")
        for i in range(10):
            u = stair * (i + 0.5) / 10
            p.box(f, u - 0.1, u + 0.1, base + 0.9, top, -1.1, -0.25, CERAMIC, "btu") if i % 2 == 0 else None
        for k in range(6 if lod == 0 else 0):
            p.box(f, 0, stair, rows[k][1] + 0.35, rows[k][1] + 0.6, -1.1, -0.3, CERAMIC, "b")
    p.box(f, stair, L, base + 0.9, top, -4, 0.35, GLASS_PANE, "u")
    if lod < 2:
        for k in range(9):
            y = base + 0.87 + (top - base - 1.2) * k / 8
            p.box(f, stair - 0.05, L + 0.05 if k % 2 else L, y, y + 0.3, 0, 0.5, BLACK, "b")
        for u in (stair, (stair + L) / 2 - 0.1, L - 0.2):
            p.box(f, u, u + 0.2, base + 0.9, top, 0.3, 0.48, BLACK, "btu")
    p.box(f, 0, L, top, top + 2.7, -12, 2.1, CERAMIC, "", ROOF)
    for i in range(18 if lod == 0 else 0):
        u = L * (i + 0.5) / 18
        p.box(f, u - 0.2, u + 0.2, top - 0.6, top, 0, 1.9, CERAMIC, "bt")
    p.wall(f.plan(L), f.plan(L, -2.4), low, base, CERAMIC)
    rear(p, r, top, CERAMIC, D + 5, skip=(1,), party=(0, 2, 3, 4, 5), pitch=3.6)
    p.cap(r, top, ROOF)


# ------------------------------------------------------------ Ukoopspilka 7/11

def ukoopspilka(p):
    """Tiled seven storey range whose Maidan end carries a six column portico."""
    r = plan(32663684)
    D, lod = 71.9, p.lod
    street = Frame(r[28], r[0])
    head = Frame(r[0], r[6])
    top = D + 26.9
    pitch, floors = 3.55, [D + 13.1 + 3.55 * k for k in range(4)]
    rows = [(D + 9.4, D + 11.6), *((y, y + 2.15) for y in floors)]

    def tiled(f, u0, u1, n, y0, rs, width=2.0):
        cols = cells(u0, u1, n, width)
        p.openings(f, u0, u1, y0, top, cols, rs, CERAMIC, 0.3, reveal=CERAMIC, sill=CERAMIC if lod == 0 else None)
        if lod == 0:
            coolers(p, f, cols, rs, 6)
        for y in (D + 8.6, *(floors[k] - 0.75 for k in range(4))):
            if y > y0 and lod < 2:
                p.box(f, u0, u1, y, y + 0.28, 0, 0.16, CERAMIC, "b")

    # Khreshchatyk side: two levels of dark framed glazing, buried by the rising pavement.
    L = street.length
    signs = [("ФРЕШ ЛАЙН", BLACK, None, True), (None, BLACK, None, False), ("УКРАЇНСЬКА КУХНЯ", BLACK, None, True),
             (None, BLACK, AWNING, False), ("ЄВРОПЕЙСЬКА", BLACK, None, False), ("КАВА ХАУЗ", BLACK, AWNING, True),
             (None, BLACK, None, False), ("ОЩАДБАНК", BLACK, None, True), (None, BLACK, None, False),
             ("АПТЕКА", BLACK, None, True), (None, BLACK, None, False), ("СУВЕНІРИ", BLACK, None, True),
             (None, BLACK, None, False), ("ОБМІН ВАЛЮТ", BLACK, None, True)]
    signs = signs[::-1]
    shops(p, street, 0, L, D + 8.6, GRANITE, signs, pier=0.4)
    if lod < 2:
        p.box(street, 25, L, D + 4.1, D + 4.9, -0.3, 0.12, BLACK, "b")
    tiled(street, 0, L, 20, D + 8.6, rows)
    # End wall towards the Maidan behind the portico.
    H = head.length
    y0 = lowest(r[0], r[6])
    cols = cells(0, H, 7, 2.0)
    tiled(head, 0, H, 7, D + 8.6, rows)
    p.openings(head, 0, H, y0, D + 8.6, cols, [(D + 2.6, D + 4.3) if lod == 2 else (D + 2.2, D + 4.2), (D + 5.6, D + 7.9)], CERAMIC, 0.3,
               reveal=GRANITE)
    c0, c1 = 6.2, 27.8
    P0, P1 = D + 11.2, D + 13.0
    out = 5.2
    port = rect(head, c0, c1, 0, out)
    p.prism(port, P0, P1, WHITE, ROOF, WHITE)
    if lod < 2:
        cornice(p, port, P1 - 0.45, 0.6, 0.6, WHITE)
        g = Frame(port[0], port[1])
        p.text("УКООПСПІЛКА", g, g.length / 2, P0 + 0.45, 0.75, UMBER, 0.12, 0.1)
        # Balustrade with turned posts.
        for a, b in edges(port[3:] + port[:3], False):
            q = Frame(a, b)
            p.box(q, 0, q.length, P1 + 0.95, P1 + 1.15, -0.4, 0, WHITE)
            n = round(q.length / 0.4) if lod == 0 else 0
            for i in range(n):
                p.box(q, q.length * i / n, q.length * i / n + 0.16, P1 + 0.1, P1 + 0.95, -0.3, -0.12, WHITE, "tu")
        # Mezzanine gallery inside the columns.
        p.box(head, c0 + 0.6, c1 - 0.6, D + 5.0, D + 5.35, 0, 3.6, WHITE, "b")
        railing(p, [head.plan(c0 + 0.6, 0), head.plan(c0 + 0.6, 3.5), head.plan(c1 - 0.6, 3.5), head.plan(c1 - 0.6, 0)],
                D + 5.35, 1.1, 0.5, BLACK)
        y = ground(*head.plan(H / 2, 1))
        p.box(head, H / 2 - 1.8, H / 2 + 1.8, y0, y + 3.6, 0, 0.35, GRANITE, "b")
        p.box(head, H / 2 - 1.3, H / 2 + 1.3, y0, y + 3.1, 0.35, 0.42, GLASS_PANE, "b")
    for i in range(6):
        u = c0 + 0.8 + (c1 - c0 - 1.6) * i / 5
        x, z = head.plan(u, out - 0.8)
        g = ground(x, z) - 0.5
        n = [12, 8, 4][lod]
        p.lathe(x, z, [(0.95, g), (0.95, g + 0.9), (0.72, g + 0.95), (0.66, P0 - 1.6)], n, GRANITE, lod < 2)
        p.lathe(x, z, [(0.66, P0 - 1.6), (0.8, P0 - 1.2), (0.78, P0 - 0.8), (1.05, P0 - 0.15), (1.05, P0)], n, WHITE, False, 0.14 if lod == 0 else 0)
    if lod < 2:
        p.box(head, 1.0, 2.0, D + 7.0, top - 1.2, 0.05, 0.4, BLACK, "b")
        if lod == 0:
            letters_down(p, head, "БАНК КРЕДИТ ДНІПРО", 1.5, top - 2.6, 0.62, LIT, 0.45)
    # Yard side keeps its broken outline.
    yard = r[6:29]
    lodkeep, p.lod = p.lod, max(p.lod, 1)
    for a, b in edges(yard, False):
        if dist(a, b) < 6 or lodkeep == 2:
            p.wall(a, b, lowest(a, b), top + 0.9, CERAMIC)
        else:
            elevation(p, a, b, lowest(a, b), top + 0.9, CERAMIC, 4.1, 2.0, D + 9.4, pitch, 2.15, reveal=CERAMIC)
    p.lod = lodkeep
    outline = [r[0], *r[6:29]]
    cornice(p, [r[28], r[0], r[6], r[7]], top, 0.9, 0.9, CERAMIC, False)
    dentils(p, [r[28], r[0], r[6], r[7]], top - 0.35, 0.9, 0.35, 0.5, CERAMIC, False)
    p.cap(outline, top + 0.9 if lod < 2 else top + 0.9, ROOF)
    # Hipped zinc roof over the range and the Maidan head.
    long = rect(street, 0.6, L - 0.4, -13.2, -0.4)
    slope_roof(p, long, top + 0.9, 5.4, 4.6, ROOF)
    slope_roof(p, rect(head, 0.4, H - 0.4, -16, -0.4), top + 0.9, 6.5, 5.2, ROOF)
    if lod < 2:
        # Empty frame of the former roof advert.
        for i in range(5):
            u = 9 + 4 * i
            p.beam(head(u, top + 4, -5), head(u, top + 10, -5), 0.16, BLACK)
            p.beam(head(u, top + 4, -9), head(u, top + 9.6, -5), 0.12, BLACK, 3)
        for y in (6.5, 8.2, 9.9):
            p.beam(head(9, top + y, -5), head(25, top + y, -5), 0.13, BLACK)


def kh_upper(lod):
    p = Block(f"kh_upper_lod{lod}", lod, 31)
    for part in (number_4, number_6, number_8, number_10, number_12, number_14, number_16, ukoopspilka):
        part(p)
    return p


def kh_upper_collider():
    p = Part("kh_upper_collider", 2)
    m = GREY
    r = plan(512140077)
    a, b = Frame(r[3], r[9]), Frame(r[10], r[15])
    solid(p, rect(a, 0, a.length, -21.4, 0), 107.5)
    solid(p, rect(b, -9.7, b.length, -11.4, 0), 100.2)
    deck = rect(a, a.length, a.length + 22.2, -21.4, -10)
    p.prism(deck, 77.6, 79.3, m, m, m)
    solid(p, rect(b, 0, b.length, 0, 5), 77.6)
    for way, top in ((260794542, 102.2), (260794543, 99.4), (260794534, 99.0), (260794538, 95.0), (260794539, 97.4),
                     (27830543, 94.4)):
        solid(p, simple(plan(way)), top)
    r = plan(260794542)
    p.box(Frame(r[3], r[4]), 13.3, 22.6, 101.8, 105.6, -1, 0.5, m, "u")
    r = plan(260794534)
    p.box(Frame(r[1], r[2]), 4.6, 16.6, 98, 101, -1, 0.4, m, "u")
    r = plan(260794538)
    f = Frame(r[2], r[3])
    p.box(f, 0, f.length, 95, 97.4, -9, 0, m, "u")
    r = plan(27830543)
    f = Frame(r[1], r[2])
    p.box(f, 0, f.length, 94.4, 97.1, -12, 2.1, m)
    r = plan(32663684)
    street, head = Frame(r[28], r[0]), Frame(r[0], r[6])
    top = 99.7
    solid(p, rect(street, 0, street.length, -14.4, 0), top)
    solid(p, rect(head, 0, head.length, -17, 0), top)
    slope_roof(p, rect(street, 0.6, street.length - 0.4, -13.2, -0.4), top, 5.4, 4.6, m)
    p.prism(rect(head, 6.2, 27.8, 0, 5.2), 83.1, 84.9, m, m, m)
    for i in range(6):
        u = 7.0 + 20 * i / 5
        p.box(head, u - 0.8, u + 0.8, 69, 83.1, 3.6, 5.2, m, "tu")
    return p


# ------------------------------------------------------------- Khreshchatyk 13

def tiled_front(p, f, u0, u1, n, D, base, mid, top, low_rows, high_rows, bays, crest=3, lit=True):
    """Post-war residential front: granite shops, tiled floors, bracketed gallery, carved upper order.

    base, mid and top are absolute heights of the shop cornice, the gallery and the eaves.
    """
    lod = p.lod
    a, b = f.plan(u0), f.plan(u1)
    line = [a, b]
    cols = cells(u0, u1, n, 1.45)
    shops(p, f, u0, u1, base - 0.7, PORPHYRY, bays, pier=0.55)
    p.wall(a, b, base - 0.7, base, PORPHYRY)
    p.openings(f, u0, u1, base, mid, cols, low_rows, CERAMIC, 0.3, reveal=CERAMIC)
    tiles(p, f, u0, u1, base + 0.2, mid - 0.8, grid(cols, low_rows), 0.8, 0.58)
    arched, rest = high_rows[0], high_rows[1:]
    split = arched[1] + 0.5
    arches(p, f, u0, u1, mid, split, cols, arched[0], arched[1] - 0.72, CERAMIC, trim=SAND)
    p.openings(f, u0, u1, split, top, cols, rest, CERAMIC, 0.3, reveal=CERAMIC)
    surrounds(p, f, cols, rest, SAND)
    if lod == 2:
        p.box(f, u0, u1, mid - 0.2, mid + 0.3, 0, 0.9, SAND, "b")
        return
    if lod == 0:
        for i, (l, r) in enumerate(cols):
            for j, (c, _) in enumerate(low_rows):
                if i % 3 == 1 and j != 1 or i % 3 == 0 and j == 1:
                    balcony(p, f, (l + r) / 2, 2.5, c - 0.25, BLACK, CERAMIC, 0.95)
    band(p, a, b, base - 0.35, 0.5, 0.4, PORPHYRY)
    # Continuous gallery on brackets.
    p.box(f, u0, u1, mid - 0.25, mid + 0.05, 0, 1.15, SAND, "b")
    p.box(f, u0, u1, mid - 0.75, mid - 0.25, 0, 0.4, SAND, "b")
    dentils(p, line, mid - 0.7, 0.85, 0.36, 1.0, SAND, False)
    railing(p, [f.plan(u0, 1.05), f.plan(u1, 1.05)], mid + 0.05, 1.05, 0.55, BLACK)
    # Carved round shafts between the windows, each ending in a finial above the eaves.
    for i in range(n + 1):
        u = min(max(u0 + (u1 - u0) * i / n, u0 + 0.4), u1 - 0.4)
        x, z = f.plan(u, 0.12)
        if lod:
            p.box(f, u - 0.35, u + 0.35, mid, top, 0, 0.45, SAND, "bu")
            finial(p, x, z, top + 0.7, 1.9, 0.36, SAND)
            continue
        p.lathe(x, z, [(0.42, mid), (0.42, mid + 0.8), (0.34, mid + 0.9), (0.4, (mid + top) / 2), (0.34, top - 1.2),
                       (0.56, top - 0.6), (0.56, top)], 8, SAND)
        finial(p, x, z, top + 0.7, 1.9, 0.36, SAND)
    cornice(p, line, top - 0.2, 0.6, 0.9, SAND, False)
    dentils(p, line, top - 0.5, 0.6, 0.28, 0.4, SAND, False)
    w = (u1 - u0) / n
    for i in range(crest // 2, n, crest):
        c, y = u0 + w * (i + 0.5), top + 0.7
        extrude(p, f, [(c - 1.7, y), (c + 1.7, y), (c + 1.35, y + 0.8), (c + 0.75, y + 1.1), (c + 0.5, y + 1.9), (c, y + 2.4),
                       (c - 0.5, y + 1.9), (c - 0.75, y + 1.1), (c - 1.35, y + 0.8)], -0.4, 0.15, SAND, TILE)
        disc(p, f, c, y + 0.95, 0.42, 0.15, 0.25, CERAMIC, 10)


def steep_roof(p, ring, y, inset, rise):
    slope_roof(p, ring, y, inset, rise, TILE)


S13 = [("КНИГИ", BLACK, None, True), (None, BLACK, None, False), ("BIG MAG", BLACK, None, True), ("ГАСТРОНОМ", BLACK, None, False),
       (None, BLACK, AWNING_GREEN, False), ("АПТЕКА", BLACK, None, True), (None, BLACK, None, False),
       ("ПУЗАТА ХАТА", BLACK, None, True), (None, BLACK, AWNING_GREEN, False), ("КАВА", BLACK, None, True),
       (None, BLACK, None, False), ("ВЗУТТЯ", BLACK, None, True), (None, BLACK, None, False), ("TEXNO", BLACK, None, True)]


def frame_13():
    r = plan(47172525)
    return Frame(r[4], r[0])


def number_13(p):
    """Residential block with the spired corner tower on the Maidan."""
    f = frame_13()
    D, L, lod = 70.0, f.length, p.lod
    T = 19.0
    base, mid, top = D + 7.0, D + 17.4, D + 24.4
    low_rows = [(base + 0.8 + 3.35 * k, base + 2.7 + 3.35 * k) for k in range(3)]
    high = [(mid + 0.35, mid + 2.75), (mid + 4.0, mid + 5.9)]
    tiled_front(p, f, T, L, 15, D, base, mid, top, low_rows, high, S13)
    wing = rect(f, T, L, -14.2, 0)
    end = Frame(wing[1], wing[2])
    tiled_front(p, end, 0, end.length, 3, D, base, mid, top, low_rows, high,
                [("НОТАРІУС", BLACK, None, True), (None, None, None, False), (None, None, None, False)])
    rear(p, wing, top + (0.7 if lod < 2 else 0), CERAMIC, D + 4.5, skip=(0, 1, 3), pitch=3.35)
    p.cap(wing, top + (0.7 if lod < 2 else 0), ROOF)
    steep_roof(p, rect(f, T, L - 0.8, -13.4, -0.8), top + (0.7 if lod < 2 else 0), 4.0, 3.0)
    # Tower block, one storey taller, gabled to all four sides.
    ring = rect(f, -0.5, T, -14.8, 0.6)
    eave, peak = D + 28.4, D + 32.6
    a3 = [(mid + 0.4, mid + 2.8), (mid + 4.2, mid + 6.2), (mid + 7.6, mid + 9.7)]
    for i, (a, b) in enumerate(edges(ring)):
        g = Frame(a, b)
        G = g.length
        low = lowest(a, b)
        n = 4 if G > 17 else 3
        cols = cells(1.4, G - 1.4, n, 1.4)
        if i == 2:
            rear(p, [a, b], eave, CERAMIC, D + 4.5, skip=(1,), pitch=3.35)
        elif i == 1:
            p.wall(a, b, low, eave, CERAMIC)
        else:
            # Granite arcade of three tall arches.
            doors = [(c - 1.75, c + 1.75) for c in (G / 2 + k * (G - 2.4) / 3 for k in (-1, 0, 1))]
            y = max(low + 0.6, min(ground(*g.plan(1, 0.5)), ground(*g.plan(G - 1, 0.5))))
            arches(p, g, 0, G, low, base, doors, y + 0.05, D + 4.4, PORPHYRY, 0.6)
            if lod < 2:
                for k, (l, q) in enumerate(doors):
                    archivolt(p, g, (l + q) / 2, D + 4.4, 1.75, 2.3, 0.22, PORPHYRY, 12)
                    p.box(g, l, q, D + 3.6, D + 4.35, -0.58, -0.35, BLACK, "b")
                    p.text(("ФОЛЬКМАРТ", "СУВЕНІРИ", "ПОДАРУНКИ")[k], g, (l + q) / 2, D + 3.8, 0.34, LIT, 0.06, -0.3)
                band(p, a, b, base - 0.35, 0.55, 0.45, PORPHYRY)
            p.openings(g, 0, G, base, mid, cols, low_rows, CERAMIC, 0.3, reveal=CERAMIC)
            tiles(p, g, 0, G, base + 0.2, mid - 0.8, grid(cols, low_rows), 0.8, 0.58)
            arches(p, g, 0, G, mid, mid + 3.4, cols, a3[0][0], a3[0][1] - 0.7, CERAMIC, trim=SAND)
            p.openings(g, 0, G, mid + 3.4, mid + 6.8, cols, a3[1:2], CERAMIC, 0.3, reveal=CERAMIC)
            arches(p, g, 0, G, mid + 6.8, eave, cols, a3[2][0], a3[2][1] - 0.7, CERAMIC, trim=SAND)
            surrounds(p, g, cols, a3[1:2], SAND)
            if lod == 0:
                for j, (l, q) in enumerate(cols):
                    if j in (1, n - 2):
                        for c, _ in [*low_rows[:3], a3[1], a3[2]]:
                            balcony(p, g, (l + q) / 2, 2.6, c - 0.25, BLACK, CERAMIC, 1.0)
            if lod < 2:
                for u in (0.55, *((x[1] + y1[0]) / 2 for x, y1 in zip(cols, cols[1:])), G - 0.55):
                    p.box(g, u - 0.5, u + 0.5, mid + 0.05, eave - 0.5, 0, 0.35, SAND, "bu")
                    p.box(g, u - 0.65, u + 0.65, eave - 1.3, eave - 0.5, 0, 0.55, SAND, "b")
        if i != 1:
            if lod < 2:
                p.box(g, 0, G, mid - 0.25, mid + 0.05, 0, 1.2, SAND, "b")
                p.box(g, 0, G, mid - 0.75, mid - 0.25, 0, 0.4, SAND, "b")
                dentils(p, [a, b], mid - 0.7, 0.85, 0.36, 1.0, SAND, False)
                railing(p, [g.plan(0, 1.1), g.plan(G, 1.1)], mid + 0.05, 1.05, 0.55, BLACK)
            else:
                p.box(g, 0, G, mid - 0.2, mid + 0.3, 0, 0.9, SAND, "b")
        # Gable wall, raking cornice and its share of the cross roof.
        c, s = g(G / 2, peak), f(9.25, peak, -7.1)
        p.face([g(0, eave), g(G, eave), c], CERAMIC)
        p.face([g(0, eave), c, s], TILE)
        p.face([c, g(G, eave), s], TILE)
        if lod < 2:
            for l, q, yl, yr in ((-0.5, G / 2, eave, peak), (G / 2, G + 0.5, peak, eave)):
                extrude(p, g, [(l, yl - 0.35), (q, yr - 0.35), (q, yr + 0.4), (l, yl + 0.4)], -0.6, 0.75, SAND)
            for k in range(9 if lod == 0 else 0):
                u = G * (k + 0.5) / 9
                h = eave + (peak - eave) * (1 - abs(2 * u / G - 1)) - 0.75
                p.box(g, u - 0.17, u + 0.17, h, h + 0.45, 0, 0.6, SAND, "bt")
        # Corner obelisks.
        if lod < 2:
            x, z = g.plan(0.35, -0.35)
            p.box(g, -0.25, 0.95, eave - 0.4, eave + 1.3, -0.95, 0.25, SAND, "u")
            finial(p, x, z, eave + 1.3, 2.4, 0.5, SAND)
    # Round base, open lantern and the lattice spire.
    x, z = f.plan(9.25, -7.1)
    n = [24, 14, 8][lod]
    y = D + 34.6
    p.lathe(x, z, [(4.3, D + 29.2), (4.3, y - 0.7), (4.9, y - 0.3), (4.9, y), (2.4, y)], n, CERAMIC, False)
    if lod == 0:
        ring8 = [(x + 4.7 * cos(2 * pi * i / 16), z + 4.7 * sin(2 * pi * i / 16)) for i in range(16)]
        for a, b in edges(ring8):
            for h in (0.15, 1.0):
                p.beam((a[0], y + h, a[1]), (b[0], y + h, b[1]), 0.1, SAND)
            p.beam((a[0], y, a[1]), (a[0], y + 1.1, a[1]), 0.26, SAND)
    p.lathe(x, z, [(1.75, y), (1.75, y + 7.2)], 8, BLACK, False)
    p.lathe(x, z, [(2.75, y), (2.75, y + 0.9), (2.5, y + 0.9)], 8, CERAMIC, False)
    for i in range(8):
        t = 2 * pi * (i + 0.5) / 8
        q = Frame((x, z), (x - sin(t), z + cos(t)))
        w = 0.42 if lod < 2 else 0.75
        p.box(q, -w, w, y, y + 7.2, 1.7, 2.65, CERAMIC, "btu")
        if lod < 2:
            e = Frame((x, z), (x - sin(t + pi / 8), z + cos(t + pi / 8)))
            p.box(e, -0.65, 0.65, y + 4.6, y + 5.0, 1.8, 2.35, SAND, "b")
            finial(p, *q.plan(0, 2.3), y + 8.0, 1.5, 0.36, SAND)
    p.lathe(x, z, [(2.3, y + 6.4), (2.95, y + 7.2), (2.95, y + 7.9), (0, y + 8.3)], 8, SAND, False)
    p.lathe(x, z, [(1.5, y + 8.2), (0.85, y + 10.2), (0.55, y + 12.4), (0.85, y + 13.0), (0.35, y + 13.6), (0.12, y + 15), (0, y + 19.5)],
            6 if lod < 2 else 3, TILE, False)
    if lod == 0:
        for i in range(6):
            t = 2 * pi * i / 6
            p.beam((x + 1.5 * cos(t), y + 8.2, z + 1.5 * sin(t)), (x + 0.75 * cos(t), y + 11.6, z + 0.75 * sin(t)), 0.16, BLACK, 3)


def number_17(p):
    """Twin of the long wing of 13, eight storeys with carved shafts on every front."""
    r = plan(114572693)
    f = Frame(r[8], r[0])
    D, L, lod = 67.6, f.length, p.lod
    base, mid, top = D + 7.6, D + 21.4, D + 28.2
    low_rows = [(base + 0.8 + 3.4 * k, base + 2.7 + 3.4 * k) for k in range(4)]
    high = [(mid + 0.35, mid + 2.75), (mid + 4.0, mid + 5.9)]
    tiled_front(p, f, 0, L, 9, D, base, mid, top, low_rows, high, [
        ("ПУЗАТА ХАТА", BLACK, None, True), (None, BLACK, None, False), ("COLIN'S", BLACK, None, True),
        (None, BLACK, None, False), ("ZARINA", BLACK, None, True), (None, BLACK, AWNING_GREEN, False),
        ("COFFEE", BLACK, None, True), ("24/7", BLACK, None, True)], 2)
    ends = ((r[7], r[8], 3, [("ВИННИЙ БУТІК", BLACK, None, True), (None, None, None, False), (None, None, None, False)]),
            (r[0], r[2], 3, [("КАВА", BLACK, AWNING_GREEN, True), (None, None, None, False), (None, None, None, False)]),
            (r[3], r[4], 3, [(None, None, None, False), ("КВІТИ", BLACK, None, True), (None, None, None, False)]))
    for a, b, n, bays in ends:
        g = Frame(a, b)
        tiled_front(p, g, 0, g.length, n, D, base, mid, top, low_rows, high, bays)
    ring = [r[8], r[0], r[2], r[3], r[4], r[5], r[6], r[7]]
    lift = 0.7 if lod < 2 else 0
    rear(p, ring, top + lift, CERAMIC, D + 5, skip=(0, 1, 3, 7), pitch=3.4)
    p.cap(ring, top + lift, ROOF)
    steep_roof(p, rect(f, 0.8, L - 0.8, -10.5, -0.8), top + lift, 3.2, 2.6)


# --------------------------------------------------------- Khreshchatyk 15, the Passage

AD, AT = 71.0, 94.4
A0, A1, AR = 22.0, 35.5, 3.75
AY = AD + 9.0


def passage_parts():
    """Front frame and the outlines of both wings, open street between them."""
    n, s = plan(114573038), plan(114572891)
    f = Frame(n[16], s[0])
    north = [f.plan(A0), f.plan(A0, -5.2), n[3], *n[4:16], f.plan(0)]
    south = [s[0], *s[1:21], s[22], f.plan(A1, -5.2), f.plan(A1)]
    return f, north, south


def passage_wall(p, a, b, first):
    """Stone street front inside the Passage: arched shops, four or five floors, flat pilasters."""
    f = Frame(a, b)
    L, lod = f.length, p.lod
    n = max(1, round(L / 4.0))
    ya, yb = ground(*f.plan(0.3, 0.5)), ground(*f.plan(L - 0.3, 0.5))
    rows = [(y, y + 2.0) for y in (AT - 3.4 - 3.45 * k for k in range(6)) if y > max(ya, yb) + 5.4][::-1]
    base = rows[0][0] - 0.8
    cols = cells(0, L, n, 1.35)
    names = ("GUCCI", "LOUIS VUITTON", None, "ПРОДУКТИ", None, "CAFFE", None, "ОПТИКА", "SALATEIRA", None, "ГОДИННИКИ", None)
    low = lowest(a, b)
    if lod == 2:
        p.openings(f, 0, L, low, AT, cols, rows, SOOT)
        return
    bay = L / n
    if lod:
        g = min(ya, yb)
        p.openings(f, 0, L, low, base, cells(0, L, n, 2.7), [(g + 0.1, base - 0.6)], SOOT)
    for i in range(0 if lod else n):
        u0, u1 = bay * i, bay * (i + 1)
        c = (u0 + u1) / 2
        g = min(ground(*f.plan(u0, 0.5)), ground(*f.plan(u1, 0.5)))
        half = min(1.45, bay / 2 - 0.35)
        spring = min(g + 3.2, base - half - 0.4)
        p.arch(f, u0, u1, low, base, c - half, c + half, spring, SOOT, 0.4, SOOT, GLASS_PANE, 8, g + 0.1)
        name = names[(first + i) % len(names)]
        p.box(f, c - half, c + half, spring - 0.55, spring, -0.38, -0.2, BLACK, "b")
        if name:
            p.text(name, f, c, spring - 0.42, 0.3 if len(name) < 11 else 0.22, LIT, 0.05, -0.18)
        if (first + i) % 5 == 3:
            y = spring - 0.5
            p.face([f(c - half, y - 0.5, 1.3), f(c + half, y - 0.5, 1.3), f(c + half, y, 0), f(c - half, y, 0)], AWNING_GREEN)
            p.face([f(c + half, y - 0.52, 1.3), f(c - half, y - 0.52, 1.3), f(c - half, y - 0.02, 0), f(c + half, y - 0.02, 0)], AWNING_GREEN)
    p.openings(f, 0, L, base, AT, cols, rows, SOOT, 0.3, reveal=SOOT)
    surrounds(p, f, cols, rows[1:2], SOOT, "ledge")
    band(p, a, b, base - 0.1, 0.4, 0.35, SOOT)
    pilasters(p, f, [bay * i for i in range(2, n, 2)], 0.55, base + 0.3, AT - 1.0, 0.25, SOOT)
    if lod == 0:
        for i, (l, r) in enumerate(cols):
            if (first + i) % 4 == 2:
                for k in (1, 2):
                    if k < len(rows):
                        balcony(p, f, (l + r) / 2, 2.4, rows[k][0] - 0.2, BLACK, SOOT, 0.8)
            if (first + i) % 7 == 0:
                p.box(f, r - 0.7, r + 0.1, rows[0][0] + 0.1, rows[0][0] + 0.65, 0.02, 0.35, CERAMIC, "b")
    cornice(p, [a, b], AT, 0.8, 0.9, SOOT, False)
    dentils(p, [a, b], AT - 0.4, 1.5, 0.45, 0.6, SOOT, False)
    # Attic gables break the long eaves line.
    for i in range(3, n - 1, 6):
        c = bay * i
        extrude(p, f, [(c - 2.4, AT + 0.9), (c + 2.4, AT + 0.9), (c + 2.4, AT + 2.4), (c + 1.4, AT + 2.9), (c + 0.9, AT + 3.7), (c - 0.9, AT + 3.7),
                       (c - 1.4, AT + 2.9), (c - 2.4, AT + 2.4)], -0.8, 0.2, SOOT)


def rosettes(p, f, c, w):
    """Painted star panels on the soffit of the arch."""
    if p.lod == 2:
        return
    at = lambda t, d: f(c + (AR - 0.05) * cos(t), AY + (AR - 0.05) * sin(t), d)
    for i in range(16 if p.lod == 0 else 8):
        n = 16 if p.lod == 0 else 8
        t0, t1 = pi * i / n, pi * (i + 1) / n
        for d0, d1, mat in ((w - 1.75, w + 1.75, AWNING), (w - 2.05, w - 1.75, SAND), (w + 1.75, w + 2.05, SAND)):
            # Seen from below, along the vault.
            p.face([at(t0, d1), at(t0, d0), at(t1, d0), at(t1, d1)], mat)
    if p.lod:
        return
    dot = lambda t, d: f(c + (AR - 0.12) * cos(t), AY + (AR - 0.12) * sin(t), d)
    for i in range(5):
        t = pi * (i + 0.5) / 5
        rim = [(cos(2 * pi * k / 16), sin(2 * pi * k / 16)) for k in range(16)]
        wide = [(t + 1.1 * a / AR, w + 1.55 * b) for a, b in rim]
        slim = [(t + 0.94 * a / AR, w + 1.36 * b) for a, b in rim]
        for (o, q), (r, s) in zip(edges(wide), edges(slim)):
            p.face([dot(*o), dot(*r), dot(*s), dot(*q)], SAND)
        for k in range(6):
            e = 2 * pi * k / 6
            tip = (t + 0.92 * cos(e) / AR, w + 1.32 * sin(e))
            l, r = ((t + 0.3 * cos(e + s) / AR, w + 0.42 * sin(e + s)) for s in (-0.6, 0.6))
            p.face([dot(t, w), dot(*r), dot(*tip), dot(*l)], SAND)


def arch_side(p, f, u0, u1, front):
    """One face of the block over the Passage arch."""
    lod = p.lod
    c = (u0 + u1) / 2
    low = lowest(f.plan(u0), f.plan(u1))
    wall = CERAMIC if front else SOOT
    stone = PORPHYRY
    top = AD + 20.2
    p.arch(f, u0, u1, low, AD + 14.6, c - AR, c + AR, AY, wall, 5.2 if front else 0, stone, None, 20)
    archivolt(p, f, c, AY, AR, AR + 1.25, 0.35, stone, 20)
    # Rusticated piers, half round buttresses with stepped caps.
    for l, r, m in ((u0, c - AR, c - AR - 1.3), (c + AR, u1, c + AR + 1.3)):
        p.box(f, l, r, low, AD + 7.4, 0, 0.18, stone, "bu")
        x, z = f.plan(m, 0.15)
        n = [14, 8, 6][lod]
        if front:
            p.lathe(x, z, [(1.25, low), (1.25, AY - 2.2), (1.45, AY - 2.0), (1.45, AY - 1.5), (1.2, AY - 1.4), (1.35, AY - 1.0),
                           (1.35, AY - 0.6), (0.9, AY - 0.1), (0, AY + 0.15)], n, stone, False)
        p.box(f, max(l, m - 1.35), min(r, m + 1.35), AY - 0.9, AY, 0, 0.5, stone, "b")
        if lod == 0:
            for k in range(14):
                y = low + 0.2 + 0.62 * k
                if y > AD + 6.8:
                    break
                off = 0.55 if k % 2 else 0
                u = l + 0.08 + off
                while u < r - 0.3:
                    e = min(u + 1.0, r - 0.05)
                    p.box(f, u, e, y, y + 0.52, 0.18, 0.27 + 0.05 * ((k * 3 + round(u * 2)) % 3), stone, "bulr")
                    u = e + 0.1
    if front:
        rim = AR + 1.3
        tiles(p, f, u0, u1, AD + 7.5, AD + 14.5, [
            (c - (rim ** 2 - max(0, y - AY) ** 2) ** 0.5, c + (rim ** 2 - max(0, y - AY) ** 2) ** 0.5, y - 0.3, y + 0.3)
            for y in (AD + 7.5 + 0.3 * k for k in range(24)) if y - AY < rim] + [(c + e - 1, c + e + 1, AD + 12.3, AD + 14.3) for e in (-4.9, 4.9)])
    # Glazed gallery with stubby columns, tiled crenels on the eaves.
    cols = cells(u0 + 0.5, u1 - 0.5, 5, 1.9)
    p.openings(f, u0, u1, AD + 14.6, top, cols, [(AD + 16.2, AD + 18.5)], wall, 0.45, reveal=wall)
    if lod < 2:
        for y, h, o in ((AD + 15.5, 0.4, 0.35), (AD + 18.9, 0.3, 0.3)):
            p.box(f, u0, u1, y, y + h, 0, o, wall, "b")
        for i in range(6):
            u = u0 + 0.5 + (u1 - u0 - 1) * i / 5
            p.box(f, u - 0.18, u + 0.18, AD + 15.9, AD + 18.9, 0, 0.2, SAND if front else wall, "bu")
        for u in (c - 4.9, c + 4.9):
            disc(p, f, u, AD + 13.3, 0.85, 0, 0.2, stone)
            disc(p, f, u, AD + 13.3, 0.62, 0.2, 0.26, SAND if front else stone)
            disc(p, f, u, AD + 13.3, 0.25, 0.26, 0.42, stone, 8)
    cornice(p, [f.plan(u0), f.plan(u1)], top, 0.7, 0.7, SAND if front else SOOT, False)
    for i in range(20 if lod == 0 else 0):
        u = u0 + (u1 - u0) * (i + 0.5) / 20
        p.box(f, u - 0.2, u + 0.2, top + 0.7, top + 1.15, 0.05, 0.6, TILE, "u")


def passage_front(p, f, u0, u1, near):
    """Six storey tiled wing beside the arch; near is the edge that touches it."""
    lod = p.lod
    w = u1 - u0
    a, b = f.plan(u0), f.plan(u1)
    low = lowest(a, b)
    base = AD + 7.4
    rows = [(AD + 8.9 + 3.5 * k, AD + 10.7 + 3.5 * k) for k in range(4)]
    s = (lambda u: u0 + u) if near == "l" else (lambda u: u1 - u)
    mids = sorted(s(u) for u in (3.3, w / 2 + 0.6, w - 3.0))
    cols = [(m - 0.65, m + 0.65) for m in mids]
    doors = [(m - 1.0, m + 1.0) for m in mids]
    p.openings(f, u0, u1, low, base, doors, [(AD + 1.6, AD + 3.9)] if lod == 2 else [(max(ground(*f.plan(m, 0.5)) for m in mids) + 0.4, AD + 3.9), (AD + 5.2, AD + 6.8)],
               PORPHYRY, 0.45, reveal=PORPHYRY)
    p.openings(f, u0, u1, base, AT, cols, rows, CERAMIC, 0.3, reveal=CERAMIC, sill=CERAMIC if lod == 0 else None)
    tiles(p, f, u0, u1, base + 0.3, AT - 0.8, grid(cols, rows))
    if lod < 2:
        p.box(f, u0, u1, base - 0.2, base + 0.25, 0, 0.35, PORPHYRY, "b")
        m = mids[1]
        oriel(p, f, m, 3.6, 1.25, rows[2][0] - 0.5, rows[2][1] + 0.5, [(rows[2][0], rows[2][1] + 0.2)], SAND, 1.0)
        balcony(p, f, m, 3.2, rows[2][1] + 0.85, BLACK, SAND, 1.2)
        balcony(p, f, m, 2.4, rows[1][0] - 0.2, BLACK, SAND, 0.9)
    if lod == 0:
        # Rough hewn courses around the ground floor openings.
        cuts = [u0, *(e for d in doors for e in (d[0] - 0.1, d[1] + 0.1)), u1]
        for l, r in zip(cuts[::2], cuts[1::2]):
            for k in range(14):
                y = low + 0.3 + 0.62 * k
                if y > base - 0.8:
                    break
                u = l + 0.05 + (0.6 if k % 2 else 0)
                while u < r - 0.3:
                    e = min(u + 1.15, r - 0.04)
                    p.box(f, u, e, y, y + 0.52, 0, 0.1 + 0.05 * ((k * 3 + round(u * 2)) % 3), PORPHYRY, "bulr")
                    u = e + 0.1
        # Glazed tile relief: every other tile stands proud.
        cuts = [u0, *(e for c in cols for e in (c[0] - 0.2, c[1] + 0.2)), u1]
        sign, m = (("АПТЕКА", mids[2]) if near == "r" else ("VODAFONE", mids[0]))
        p.box(f, m - 1.5, m + 1.5, AD + 4.2, AD + 5.0, 0.25, 0.4, AWNING, "b")
        p.text(sign, f, m, AD + 4.4, 0.42, LIT, 0.08, 0.45)


def arcade(p, a, b, top, n, D):
    """Free standing gallery with open arches between two buildings."""
    lod = p.lod
    thick = 1.7
    f = Frame(a, b)
    L = f.length
    g = Frame(f.plan(L, -thick), f.plan(0, -thick))
    bay = L / n
    half = bay / 2 - 0.65
    spring = min(D + 5.2, top - half - 1.0)
    low = lowest(a, b)
    if lod == 2:
        for i in range(n + 1):
            p.box(f, max(0, bay * i - 0.65), min(L, bay * i + 0.65), low, spring, -thick, 0, PORPHYRY, "tu")
        p.box(f, 0, L, spring + half * 0.7, top + 0.35, -thick, 0, CERAMIC, "", ROOF)
        return
    for h, depth in ((f, thick), (g, 0)):
        for i in range(n):
            c = bay * (i + 0.5)
            p.arch(h, bay * i, bay * (i + 1), low, top, c - half, c + half, spring, CERAMIC, depth, SAND, None, 10)
            archivolt(p, h, c, spring, half, half + 0.3, 0.12, SAND, 10)
        for i in range(n + 1):
            l, r = max(0, bay * i - 0.65), min(L, bay * i + 0.65)
            p.box(h, l, r, low, spring - 0.45, 0, 0.12, PORPHYRY, "bu")
            p.box(h, l, r, spring - 0.45, spring, 0, 0.25, PORPHYRY, "b")
    # Pier flanks below the arch springing.
    for i in range(n):
        c = bay * (i + 0.5)
        p.box(f, c - half - 0.02, c - half + 0.04, low, spring - 0.2, -thick - 0.1, 0.1, PORPHYRY, "lu")
        p.box(f, c + half - 0.04, c + half + 0.02, low, spring - 0.2, -thick - 0.1, 0.1, PORPHYRY, "ru")
    p.prism(rect(f, 0, L, -thick - 0.25, 0.25), top, top + 0.35, SAND, ROOF, SAND)


def arcades():
    f, _, _ = passage_parts()
    n13, n17 = plan(47172525), plan(114572693)
    project = lambda q: (q[0] - f.p[0]) * f.u[0] + (q[1] - f.p[1]) * f.u[1]
    return ((f.plan(project(n17[7])), n17[7], 2), (n13[1], f.plan(max(1.8, project(n13[1]))), 4))


def number_15(p):
    lod = p.lod
    f, north, south = passage_parts()
    passage_front(p, f, 0, A0, "r")
    passage_front(p, f, A1, f.length, "l")
    arch_side(p, f, A0, A1, True)
    back = Frame(f.plan(A1, -5.2), f.plan(A0, -5.2))
    arch_side(p, back, 0, A1 - A0, False)
    rosettes(p, f, (A0 + A1) / 2, -2.6)
    p.cap(rect(f, A0, A1, -5.2, 0), AD + 20.9, ROOF)
    # The wings meet the arch block one storey higher.
    for a, b in ((north[0], north[1]), (south[-2], south[-1])):
        p.wall(a, b, AD + 20, AT, CERAMIC)
    n = len(north)
    p.wall(north[1], north[2], lowest(north[1]), AT + 0.9, SOOT)
    p.wall(south[-3], south[-2], lowest(south[-3]), AT + 0.9, SOOT)
    for k, i in enumerate(range(2, 7)):
        passage_wall(p, north[i], north[i + 1], k * 5)
    m = len(south)
    for k, i in enumerate(range(m - 4, m - 9, -1)):
        passage_wall(p, south[i], south[i + 1], 3 + k * 4)
    eave = AT + (0.9 if lod < 2 else 0)
    rear(p, north, eave, CERAMIC, AD + 5.4, skip=(0, 1, 2, 3, 4, 5, 6, n - 1), pitch=3.45, bay=4.6)
    rear(p, south, eave, CERAMIC, AD + 5.4, skip=range(m - 8, m), pitch=3.45, bay=4.6)
    for ring in (north, south):
        p.cap(ring, eave + 0.02, ROOF)
    # Deep bracketed eaves over the two fronts.
    for line in ([north[-2], north[-1], north[0], north[1]], [south[-2], south[-1], south[0], south[1]]):
        cornice(p, line, AT - 0.1, 1.3, 1.0, SAND, False)
        dentils(p, line, AT - 0.75, 0.75, 0.42, 1.0, SAND, False)
    for a, b, k in arcades():
        arcade(p, a, b, AD + (9.3 if k == 2 else 10.2), k, min(ground(*a), ground(*b)) + 0.6)
    if lod < 2:
        roof_boxes(p, Frame(north[3], north[4]), ((2, 1.8, 2.0), (19, 1.8, 2.0)), eave, SOOT)


def kh_passage(lod):
    p = Block(f"kh_passage_lod{lod}", lod, 43)
    number_13(p)
    number_15(p)
    number_17(p)
    return p


def kh_passage_collider():
    p = Part("kh_passage_collider", 2)
    m = SOOT
    f = frame_13()
    D = 70.0
    solid(p, rect(f, 0, f.length, -14.2, 0), D + 25.1)
    p.prism(rect(f, -0.5, 19, -14.8, 0.6), D + 22, D + 28.4, m)
    p.sweep(rect(f, -0.5, 19, -14.8, 0.6), D + 28.4, [(0, 0), (-4.5, 3.2)], m)
    x, z = f.plan(9.25, -7.1)
    p.prism(circle(x, z, 4.6, 8), D + 30, D + 34.6, m, m)
    p.prism(circle(x, z, 2.7, 6), D + 34.6, D + 42.5, m, m)
    r = plan(114572693)
    solid(p, [r[8], r[0], r[2], r[3], r[4], r[5], r[6], r[7]], 67.6 + 28.9)
    f, north, south = passage_parts()
    solid(p, simple(north), AT + 0.9)
    solid(p, simple(south), AT + 0.9)
    c = (A0 + A1) / 2
    low = lowest(f.plan(A0), f.plan(A1))
    for u0, u1 in ((A0, c - AR), (c + AR, A1)):
        p.box(f, u0, u1, low, AD + 20.9, -5.2, 0, m, "u")
    # Stepped underside follows the vault closely enough for a swinging player.
    for u0, u1, y in ((c - AR, c - AR * 0.7, AY + AR * 0.55), (c - AR * 0.7, c + AR * 0.7, AY + AR * 0.88),
                      (c + AR * 0.7, c + AR, AY + AR * 0.55)):
        p.box(f, u0, u1, y, AD + 20.9, -5.2, 0, m, "")
    for a, b, n in arcades():
        g = Frame(a, b)
        bay = g.length / n
        top = AD + (9.3 if n == 2 else 10.2)
        low = lowest(a, b)
        for i in range(n + 1):
            p.box(g, max(0, bay * i - 0.65), min(g.length, bay * i + 0.65), low, top, -1.7, 0, m, "u")
        spring = min(min(ground(*a), ground(*b)) + 5.8, top - bay / 2 - 0.35)
        p.box(g, 0, g.length, spring + bay * 0.3, top + 0.35, -1.7, 0, m)
    return p


MODELS = {
    "kh_european_square": (kh_european_square, kh_european_square_collider),
    "kh_upper": (kh_upper, kh_upper_collider),
    "kh_passage": (kh_passage, kh_passage_collider),
}
