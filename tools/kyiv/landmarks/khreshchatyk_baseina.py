"""Baseina Street, odd side: the far edge of Bessarabska Square down to the houses facing Gulliver."""

import math

from khreshchatyk_kit import (BLACK, BROWN, CREAM, LIT, RED, WHITE, pilasters, plan)
from khreshchatyk_south import (aprons, at, backs, balusters, chimneys, corbels, facade, hood, keystones, ledge,
                                pane, pipes, quad, quoins, seg, street, tidy, words)
from khreshchatyk_tolstoho import chunk, pairs
from khreshchatyk_vasylkivska import (ASH, BASALT, CHALK, board, conditioners, cut, deck, gable, portal, roof_frame, storeys)
from kit import GLASS, PALETTE, Frame, cells, edges, ground, offset
from maidan import METAL, ROOF, SPRUCE, STEEL, TILE, YELLOW, balcony, slope_roof

PAINT = dict(palace="d6c78f", blush="c4a998", ice="b4c8d2", mist="bfc9bb", frost="c3c5c4", lime="d5d1c6", panel="d8d8d2",
             malachite="6d8478", yolk="d8a24a", oxblood="6e3c36", dove="b1aeaa", buff="c6b896", slate="a3aeb4",
             lilac="b5a8a6", apricot="c4853f", navy="33508c", umber="8d7253")
PALETTE.update({f"landmark_paint_bs_{k}": v for k, v in PAINT.items()})
PALACE, BLUSH, ICE, MIST, FROST, LIME, PANEL, MALACHITE, YOLK, OXBLOOD, DOVE, BUFF, SLATE, LILAC, APRICOT, NAVY, UMBER = (
    f"landmark_paint_bs_{k}" for k in PAINT)


# ------------------------------------------------------------------ helpers


def rhythm(length, groups, wide=1.5):
    """Split a front into (u0, u1, window centers): a count of windows, or 0 for a risalit with one wide axis."""
    unit, u, out = length / sum(g or wide for g in groups), 0.0, []
    for g in groups:
        w = (g or wide) * unit
        out.append((u, u + w, [u + unit * (i + 0.5) for i in range(g)] or [u + w / 2]))
        u += w
    return out


def eaves(p, f, top, trim, out=0.75, step=0.6):
    ledge(p, f, 0, f.length, top - 0.1, 0.7, out, trim)
    corbels(p, f, 0.2, f.length - 0.2, top - 0.5, step, 0.2, 0.42, out * 0.55, trim)


def courses(p, f, ys, trim, height=0.3, out=0.24):
    for v in ys:
        ledge(p, f, 0, f.length, v - height / 2, height, out, trim)


def glazed(p, f, c, width, y, height, skin, frame=BROWN, out=1.0):
    """Balcony closed with glass: solid front below, sashes on three sides."""
    a, b = c - width / 2, c + width / 2
    if p.lod == 2:
        p.box(f, a, b, y, y + height, 0, out, skin, "b")
        return
    p.box(f, a, b, y - 0.16, y + 0.95, 0, out, skin, "b")
    p.box(f, a, b, y + height - 0.22, y + height, 0, out, skin, "b")
    q = Frame(f.plan(a, out - 0.05), f.plan(b, out - 0.05))
    n = max(2, round(width / 0.85))
    pane(p, q, 0, width, y + 0.95, y + height - 0.22, 0, n)
    pane(p, Frame(f.plan(a + 0.03), f.plan(a + 0.03, out)), 0, out, y + 0.95, y + height - 0.22, 0)
    pane(p, Frame(f.plan(b - 0.03, out), f.plan(b - 0.03)), 0, out, y + 0.95, y + height - 0.22, 0)
    if p.lod == 0:
        for i in range(n + 1):
            u = min(max(width * i / n, 0.05), width - 0.05)
            p.box(q, u - 0.05, u + 0.05, y + 0.95, y + height - 0.22, -0.02, 0.05, frame, "btu")
        p.box(q, 0, width, y + 1.95, y + 2.02, 0, 0.05, frame, "blr")


def arc_crest(p, f, c, half, y, base, rise, wall, trim, depth=0.6, w=0.12):
    """Parapet block under a round pediment."""
    p.box(f, c - half, c + half, y, y + base, w - depth, w, wall, "u", trim)
    if p.lod < 2:
        arc = [(c - half * 1.05 * math.cos(math.pi * i / 8), y + base + rise * math.sin(math.pi * i / 8)) for i in range(9)]
        gable(p, f, y + base, arc, depth, wall, trim, w)
        hood(p, f, c - half * 0.8, c + half * 0.8, y + base, rise * 0.72, trim, 0.25, w + 0.14, n=8)


def column_of(p, f, centers, width, y, pitch, n, skin, frame=BROWN, out=0.9, height=2.65):
    for c in centers:
        for k in range(n):
            glazed(p, f, c, width, y + pitch * k + 0.1, height, skin, frame, out)


def stripes(p, f, centers, width, y0, y1, pitch, mat):
    """Vertical colored bands with a small window per floor."""
    if p.lod == 2:
        return
    for c in centers:
        p.box(f, c - width / 2, c + width / 2, y0, y1, 0, 0.06, mat, "b")
        for k in range(round((y1 - y0) / pitch)):
            pane(p, f, c - width / 2 + 0.08, c + width / 2 - 0.08, y0 + pitch * k + 0.95, y0 + pitch * k + 2.3, 0.09)


def shops(L, names, **common):
    """Even row of shop bays; every other one has a door."""
    n = len(names)
    return [(L * i / n, L * (i + 1) / n, "shop", dict(sign=s, door=i % 2 == 0, **common)) for i, s in enumerate(names)]


# ------------------------------------------------ Bessarabska Square 5, 7, 9


SQUARE = ((43101637, 61.9, 4, 9), (43101636, 61.9, 3, 7), (43101644, 63.6, 3, 6))


def square_house(p, way, D, floors, n):
    ring = tidy(plan(way))
    front = max(edges(ring), key=lambda e: Frame(*e).w[1])
    walls = [front] + ([seg(ring, -212.7, 237.5)] if way == 43101637 else [])
    y, pitch = D + 4.5, 3.45
    top = y + floors * pitch
    for e in walls:
        f = Frame(*e)
        L = f.length
        m = n if e == front else 4
        cols = cells(0.7, L - 0.7, m, 1.3)
        facade(p, f, 0, L, storeys(y, pitch, floors, cols, 0.8, 1.95, ["ledge"] + ["flat"] * (floors - 1)), LILAC, WHITE, WHITE)
        step = (L - 1.4) / m
        pilasters(p, f, [0.4, *[0.7 + step * i for i in range(2, m, 2)], L - 0.4], 0.5, y, top - 0.2, 0.16, WHITE)
        courses(p, f, (y - 0.1, y + pitch), WHITE)
        eaves(p, f, top, WHITE, 0.7)
        names = {43101637: ["КАВА", None, "КНИГИ", "ОПТИКА", None], 43101636: ["ПЕКАРНЯ", None, "СУВЕНІРИ", None],
                 43101644: [None, "ХІМЧИСТКА", None]}[way] if e == front else [None, "АПТЕКА"]
        street(p, f, y - 0.25, ASH, shops(L, names, fascia=OXBLOOD, ink=WHITE))
        for i in range(1, m, 3):
            balcony(p, f, sum(cols[i]) / 2, 2.4, y + pitch + 0.1, BLACK, WHITE, 0.9)
        conditioners(p, f, [(cols[i][1] + 0.3, y + pitch * k + 0.5) for i, k in ((0, 1), (2, 0), (m - 2, 2))])
        pipes(p, f, (0.12, L - 0.12), y, top)
    f = Frame(*front)
    backs(p, ring, walls, top + 0.6, LILAC, y + 1, pitch, height=1.8)
    slope_roof(p, ring, top + 0.6, 4.2, 2.6, TILE)
    chimneys(p, f, [(5, 4), (f.length - 6, 5)], top + 2.4, LILAC)
    if p.lod < 2:
        for u in cells(3, f.length - 3, max(2, n // 3), 1.4):
            p.box(f, *u, top + 0.7, top + 2.2, -2.6, -0.8, WHITE, "ub", TILE)
            pane(p, f, u[0] + 0.2, u[1] - 0.2, top + 1.0, top + 2.0, -0.77)


# ------------------------------------------------------------- Baseina 1/2


def ring_1():
    return cut(tidy(plan(32036744), 0.5), -176.4, 301.6, 3.8)


def house_1(p):
    """Palais Royal hotel: pale yellow stucco under horseshoe arches, turning the square with a balconied tower."""
    ring, D = ring_1(), 60.6
    south, north, nose = seg(ring, -170, 337), seg(ring, -150, 298.6), seg(ring, -174.5, 303.4)
    y = [D + v for v in (4.7, 8.5, 12.4, 17.0)]
    top = y[3]
    for e, groups in ((south, (3, 0, 3, 3, 0, 3, 2)), (north, (3, 0, 3, 4))):
        f = Frame(*e)
        L = f.length
        for i, (u0, u1, mids) in enumerate(rhythm(L, groups)):
            rose, c = len(mids) == 1, (u0 + u1) / 2
            low, high = at(mids, 1.7 if rose else 1.25), at(mids, 1.9 if rose else 1.25)
            head = y[2] + (3.5 if rose else 2.75)
            facade(p, f, u0, u1, [(y[0], y[1], low, y[0] + 0.85, y[0] + 2.8, "flat"),
                                  (y[1], y[2], low, y[1] + 0.8, y[1] + 2.95, "ledge"),
                                  (y[2], top, high, y[2] + 0.65, head, "arch" if rose else None)], PALACE, CREAM, CREAM)
            aprons(p, f, low, y[1] + 0.1, y[1] + 0.6, CREAM)
            if p.lod == 0:
                for a, b in high:
                    # Blind horseshoe over each top window, carried by paired colonnettes.
                    hood(p, f, a - 0.12, b + 0.12, head - (0.95 if rose else -0.1), (b - a) / 2 + 0.12, CREAM, 0.42, 0.26, n=10)
                    if not rose:
                        hood(p, f, a + 0.2, b - 0.2, head + 0.12, (b - a) / 2 - 0.25, CREAM, 0.14, 0.12, n=6)
                    for u in (a - 0.36, a - 0.14, b + 0.14, b + 0.36):
                        p.box(f, u - 0.08, u + 0.08, y[2] + 0.55, y[2] + 2.35, 0, 0.2, CREAM, "bu")
                    for u in (a - 0.25, b + 0.25):
                        p.box(f, u - 0.27, u + 0.27, y[2] + 2.35, y[2] + 2.62, 0, 0.3, CREAM, "b")
            if rose:
                quoins(p, f, u0 + 0.1, u0 + 0.75, y[0], y[2], CREAM, 0.6, 0.16)
                quoins(p, f, u1 - 0.75, u1 - 0.1, y[0], y[2], CREAM, 0.6, 0.16)
                pilasters(p, f, (u0 + 0.42, u1 - 0.42), 0.5, y[2] + 0.2, top - 0.1, 0.3, CREAM)
                arc_crest(p, f, c, (u1 - u0) / 2 - 0.2, top + 0.55, 0.7, 1.5, PALACE, CREAM, w=0.35)
                balcony(p, f, c, 2.9, y[1] + 0.1, BLACK, CREAM, 1.05)
            elif i % 2 == 0:
                balcony(p, f, mids[len(mids) // 2], 2.7, y[2] + 0.1, BLACK, CREAM, 1.0)
                balcony(p, f, mids[len(mids) // 2 - 1], 2.5, y[1] + 0.1, BLACK, CREAM, 0.95)
            if p.lod < 2:
                p.box(f, u0 - 0.17, u0 + 0.17, y[0] + 0.1, y[2] - 0.2, 0, 0.14, CREAM, "b") if u0 else None
        courses(p, f, (y[0] - 0.1, y[1] - 0.05, y[2] - 0.05), CREAM)
        corbels(p, f, 0.2, L - 0.2, y[2] - 0.55, 0.42, 0.2, 0.32, 0.16, CREAM)
        corbels(p, f, 0.2, L - 0.2, y[1] - 0.5, 0.42, 0.2, 0.28, 0.14, CREAM)
        eaves(p, f, top, CREAM, 0.85, 0.45)
        pipes(p, f, (0.16, L * 0.42, L - 0.14), y[0], top)
        conditioners(p, f, [(L * t, y[k] + 0.5) for t, k in ((0.13, 1), (0.31, 0), (0.47, 1), (0.72, 0), (0.88, 1))])
        # Shops while the pavement leaves room for them; the uphill end of the lane is a blank plinth.
        n = 14 if e == south else 9
        bays = []
        for i in range(n):
            a, b = L * i / n, L * (i + 1) / n
            room = y[0] - 0.4 - max(ground(*f.plan(a, 0.4)), ground(*f.plan(b, 0.4)))
            gate = e == south and i == 11
            if gate:
                continue
            kind = "wall" if room < 2.7 else "door" if (i == 4 and e == north) or (e == south and i == 7) else "shop"
            bays.append((a, b, kind, {} if kind == "wall" else dict(width=1.9, height=3.0, leaf=BROWN, frame=CREAM)
                         if kind == "door" else dict(fascia=None, pier=0.55, door=i % 3 == 0)))
        street(p, f, y[0] - 0.25, PALACE, bays)
        if e == south:
            portal(p, f, L * 11 / n, L * 12 / n, y[0] - 0.25, 1.5, 2.4, PALACE, CREAM, leaf=BLACK, width=0.35)
            board(p, f, 0.3, 25, y[0] - 1.05, y[0] - 0.2, RED, "УКРАЇНСЬКІ СТРАВИ", 0.5, WHITE, out=0.3)
            board(p, f, 28.4, 40, y[0] - 1.0, y[0] - 0.25, BLACK, "ВИНОТЕКА", 0.42, WHITE)
            board(p, f, 55.5, 63.8, y[0] - 1.0, y[0] - 0.25, BLACK, "ПЕКАРНЯ", 0.42, LIT)
        else:
            board(p, f, L - 17, L - 0.3, y[0] - 1.05, y[0] - 0.2, RED, "УКРАЇНСЬКІ СТРАВИ", 0.5, WHITE, out=0.3)
    # Corner: three-sided bay with a door, two balconies and blind niches beside it, under a carved helmet.
    f = Frame(*nose)
    L, c = f.length, f.length / 2
    facade(p, f, 0, L, [(y[0], y[1], [], 0, 0, None), (y[1], y[2], [], 0, 0, None), (y[2], top + 0.7, [], 0, 0, None)], PALACE)
    rim = [f.plan(c + u, w) for u, w in ((-1.75, 0), (-1.15, 0.95), (1.15, 0.95), (1.75, 0))]
    crown = top + 1.7
    p.prism(rim, y[0], crown, PALACE, closed=False)
    p.cap(rim, y[0], CREAM, False)
    p.cap(rim, crown, CREAM)
    g = Frame(rim[1], rim[2])
    for k in range(3):
        a, b = (0.5, 1.8)
        pane(p, g, a, b, y[k] + 0.35, y[k] + 2.9, 0.03)
        hood(p, g, a - 0.1, b + 0.1, y[k] + 2.95, 0.6, CREAM, 0.25, 0.16)
        balcony(p, g, 1.15, 2.6, y[k] + 0.12, BLACK, CREAM, 0.9)
        if p.lod < 2:
            p.sweep(rim, y[k] - 0.25, [(0, 0), (0.18, 0.1), (0.18, 0.35), (0, 0.4)], CREAM, False)
        if p.lod == 0:
            for l, r in ((0.12, 0.72), (L - 0.72, L - 0.12)):
                quad(p, f, l, r, y[k] + 0.7, y[k] + 2.5, CREAM, 0.02)
                hood(p, f, l, r, y[k] + 2.5, 0.35, CREAM, 0.14, 0.12)
    if p.lod < 2:
        p.sweep(rim, crown - 0.4, [(0, 0), (0.35, 0.25), (0.35, 0.5), (0, 0.6)], CREAM, False)
        arc_crest(p, g, 1.15, 1.3, crown + 0.15, 0.5, 1.1, PALACE, CREAM, 0.5, 0.05)
        p.lathe(*f.plan(c, 0.2), [(1.35, crown + 0.1), (1.2, crown + 1.1), (0.55, crown + 1.9), (0.3, crown + 2.2), (0.6, crown + 2.7),
                                  (0.5, crown + 3.2), (0, crown + 3.5)], 10 if p.lod == 0 else 6, CREAM)
    street(p, f, y[0] - 0.25, PALACE, [(0, L, "door", dict(width=1.7, height=3.0, leaf=BROWN, frame=CREAM))])
    if p.lod < 2:
        board(p, f, 0.05, L - 0.05, y[0] - 1.05, y[0] - 0.2, RED, out=0.9)
        n = 14
        for r, w, mat in ((1.05, 1.0, RED), (0.9, 1.03, WHITE), (0.82, 1.06, RED)):
            p.face([f(c + r * math.cos(2 * math.pi * i / n), y[0] - 0.55 + r * math.sin(2 * math.pi * i / n), w) for i in range(n)], mat)
        words(p, "ПУЗАТА", f, c, y[0] - 0.45, 0.24, WHITE, 1.09)
        words(p, "ХАТА", f, c, y[0] - 0.95, 0.24, WHITE, 1.09)
    backs(p, ring, (south, north, nose), top + 0.6, PALACE, D + 5.6, 3.9, [(-127, 357.9), (-160, 365)], height=1.9)
    slope_roof(p, ring, top + 0.6, 4.0, 1.9, METAL)
    chimneys(p, Frame(*south), [(9, 5), (24, 5), (41, 5), (57, 5)], top + 1.7, PALACE)


# --------------------------------------------------------------- 3, 5-А, 5-Б


def ring_3():
    return tidy(plan(233152901))


def house_3(p):
    """Six storeys of buff stucco between pale blue pilasters, three stacks of balconies closed at the bottom."""
    ring, D = ring_3(), 62.1
    front = seg(ring, -163, 376)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.5, 3.35
    top = y + 5 * pitch
    stacks = [(4.0, 3.5), (L / 2, 4.6), (L - 4.0, 3.5)]
    cols = sorted(at([1.1, 7.45, L - 7.45, L - 1.1], 1.0) + pairs([4.0, L - 4.0], 1.8, 1.15) + pairs([L / 2], 2.2, 1.3))
    facade(p, f, 0, L, storeys(y, pitch, 5, cols, 0.75, 1.95, ["flat", "flat", "flat", "ledge", "flat"]), BLUSH, ICE, ICE)
    pilasters(p, f, [0.3, 6.35, 8.6, L - 8.6, L - 6.35, L - 0.3], 0.6, y, top - 0.15, 0.24, ICE)
    for c, w in stacks:
        for k in range(5):
            if k < 2:
                glazed(p, f, c, w, y + pitch * k + 0.1, 2.75, BROWN, BLACK, 1.0)
            else:
                balcony(p, f, c, w, y + pitch * k + 0.1, BLACK, ICE, 0.95)
    keystones(p, f, cols, y + 4 * pitch + 2.75, ICE)
    courses(p, f, (y - 0.1, y + 4 * pitch), ICE)
    eaves(p, f, top, ICE, 0.8)
    a, b = L / 2 - 2.9, L / 2 + 2.9
    p.box(f, a, b, top + 0.6, top + 1.7, -0.5, 0.15, BLUSH, "u", ICE)
    balusters(p, f, a + 0.3, b - 0.3, top + 1.7, 0.8, ICE, 0.1, 0.5, 2.6)
    for u in (0.8, 7.4, L - 7.4, L - 0.8):
        p.box(f, u - 0.5, u + 0.5, top + 0.6, top + 1.5, -0.5, 0.1, ICE, "u")
    if p.lod < 2:
        # Yellow mansard room behind the crest.
        p.box(f, a + 0.6, b - 0.6, top + 0.8, top + 3.2, -5.5, -1.6, CREAM, "u")
        for l, r in cells(a + 0.8, b - 0.8, 3, 0.9):
            pane(p, f, l, r, top + 1.9, top + 3.0, -1.57)
        p.box(f, a + 0.3, b - 0.3, top + 3.2, top + 3.4, -5.8, -1.3, TILE)
    street(p, f, y - 0.2, BASALT, [(0, 5.6, "shop", dict(fascia=BLACK, pier=0.6)), (5.6, 8.8, "door", dict(width=1.8, height=2.9)),
                                   (8.8, 15.4, "shop", dict(fascia=BROWN, door=True, pier=0.5)),
                                   (15.4, L, "shop", dict(sign="iService", fascia=BLACK, ink=WHITE, door=True, pier=0.6))])
    words(p, "PRIVATE APARTMENT SERVICE", f, 12.1, y - 0.75, 0.3, CREAM, 0.2)
    if p.lod < 2:
        p.box(f, L - 1.6, L - 0.9, y + 0.4, y + 6.8, 0.25, 0.4, LILAC, "b")
    conditioners(p, f, [(7.45, y + pitch * k + 0.4) for k in (1, 3)] + [(L - 7.45, y + pitch * k + 0.4) for k in (0, 2, 4)])
    backs(p, ring, (front,), top + 0.6, BLUSH, y + 0.9, pitch, [(-159, 363.7), (-154, 385.6)], height=1.7)
    deck(p, ring, top + 0.6, TILE, None, 1.6, 3.5)
    pipes(p, f, (0.75, L - 0.75), y, top)


def ring_5a():
    return tidy(plan(233152903))


def house_5a(p):
    """Golda Meir's house: pale green brick, round-headed top windows, dark glazed balconies."""
    ring, D = ring_5a(), 62.3
    front = seg(ring, -158.3, 401)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.6, 3.55
    top = y + 4 * pitch
    parts = rhythm(L, (2, 3, 2, 3, 2), 1.5)
    for i, (u0, u1, mids) in enumerate(parts):
        cols = at(mids, 1.2)
        facade(p, f, u0, u1, storeys(y, pitch, 4, cols, 0.75, 2.1, ["ledge", "pediment", "ledge", "arch"]), MIST, WHITE, WHITE)
        aprons(p, f, cols, y + 0.12, y + 0.6, WHITE)
        c = (u0 + u1) / 2
        if i % 2:
            for k in range(3):
                if (i, k) != (3, 2):
                    glazed(p, f, c, u1 - u0 - 1.0, y + pitch * k + 0.1, 2.75, [BROWN, BASALT, BROWN][k], BLACK if i == 1 else WHITE, 1.0)
            balcony(p, f, c, u1 - u0 - 1.0, y + pitch * (3 if i == 1 else 2) + 0.1, BLACK, WHITE, 1.0)
        elif i != 2:
            arc_crest(p, f, c, 1.9, top + 0.6, 0.6, 1.2, MIST, WHITE)
        else:
            for k in (1, 2):
                balcony(p, f, c, 3.4, y + pitch * k + 0.1, BLACK, WHITE, 0.95)
            p.box(f, u0 + 0.2, u1 - 0.2, top + 0.6, top + 1.6, -0.5, 0.12, MIST, "u", WHITE)
    for u in [q[0] for q in parts[1:]] + [0.35, L - 0.35]:
        quoins(p, f, u - 0.3, u + 0.3, y, top - 0.5, WHITE, 0.55, 0.12)
    courses(p, f, (y - 0.1, y + pitch, y + 3 * pitch), WHITE)
    eaves(p, f, top, WHITE, 0.75, 0.5)
    street(p, f, y - 0.2, MIST, [
        (0, 7.4, "shop", dict(sign="COCCINELLE", fascia=BLACK, ink=WHITE, size=0.4, door=True, awning=BLACK)),
        (7.4, 13.6, "shop", dict(sign="ВИШИВАНКА", fascia=RED, ink=WHITE, size=0.42, door=True)),
        (13.6, 17.4, "door", dict(width=1.9, height=3.2, leaf=BROWN)),
        (17.4, 23.0, "shop", dict(sign="LE SILLA", fascia=BLACK, ink=WHITE, size=0.4, door=True)),
        (23.0, L, "shop", dict(fascia=None, pier=0.9))])
    if p.lod == 0:
        # Bronze oval by the entrance.
        g = max(ground(*f.plan(13.9, 0.4)), ground(*f.plan(13.2, 0.4)))
        u, n = 13.95, 14
        for r, w, mat in ((1.0, 0.1, "landmark_bronze"), (0.86, 0.13, BROWN)):
            p.face([f(u + 0.42 * r * math.cos(2 * math.pi * i / n), g + 2.2 + 0.68 * r * math.sin(2 * math.pi * i / n), w)
                    for i in range(n)], mat)
        p.lathe(*f.plan(u, 0.1), [(0.05, g + 1.85), (0.24, g + 2.0), (0.1, g + 2.2), (0.17, g + 2.4), (0.12, g + 2.58), (0, g + 2.62)], 8,
                "landmark_bronze")
    words(p, "ГОЛДА МЕЇР", f, 13.95, D + 1.15, 0.1, CREAM, 0.12)
    conditioners(p, f, [(parts[0][2][1] + 0.95, y + pitch + 0.5), (parts[2][2][0] - 0.95, y + 0.5), (parts[4][2][0] - 0.95, y + 2 * pitch + 0.5)])
    backs(p, ring, (front,), top + 0.6, MIST, y + 0.9, pitch, [(-152, 385.3), (-147, 413.4)], height=1.8)
    deck(p, ring, top + 0.6, METAL, None, 1.7, 3.6)
    chimneys(p, f, [(4, 5), (14, 6), (24, 5)], top + 1.6, MIST)
    pipes(p, f, (0.12, L - 0.12), y, top)


def ring_5b():
    return tidy(plan(233152904))


def house_5b(p):
    """Pale grey tenement: arcaded centre under a pediment and a taller end bay with a bare fire wall."""
    ring, D = ring_5b(), 61.6
    front = seg(ring, -153, 430)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.9, 3.45
    top = y + 4 * pitch
    left, mid, right, end = (0, 9.2), (9.2, 19.0), (19.0, 25.8), (25.8, L)
    for i, (u0, u1) in enumerate((left, mid, right, end)):
        n = (3, 4, 2, 1)[i]
        cols = cells(u0 + 0.3, u1 - 0.3, n, 1.2 if i < 3 else 1.5)
        hats = ["ledge", "pediment", "flat", "arch" if i in (1, 3) else "flat"]
        facade(p, f, u0, u1, storeys(y, pitch, 4, cols, 0.7, 2.15, hats), FROST, WHITE, WHITE)
        aprons(p, f, cols, y + pitch + 0.1, y + pitch + 0.55, WHITE)
        for u in (u0 + 0.28, u1 - 0.28):
            quoins(p, f, u - 0.26, u + 0.26, y, y + 3 * pitch - 0.2, WHITE, 0.52, 0.12)
        if i == 1 and p.lod == 0:
            for u in [cols[0][0] - 0.35, *((a[1] + b[0]) / 2 for a, b in zip(cols, cols[1:])), cols[-1][1] + 0.35]:
                p.lathe(*f.plan(u, 0.2), [(0.2, y + 3 * pitch + 0.3), (0.15, y + 3 * pitch + 0.5), (0.13, top - 1.0), (0.24, top - 0.7)], 6, WHITE)
    courses(p, f, (y - 0.1, y + pitch, y + 3 * pitch), WHITE)
    eaves(p, f, top, WHITE, 0.75, 0.5)
    m = sum(mid) / 2
    p.box(f, *mid, top + 0.6, top + 1.9, -0.5, 0.15, FROST, "u", WHITE)
    if p.lod < 2:
        gable(p, f, top + 1.9, [(mid[0] - 0.2, top + 1.9), (m, top + 3.6), (mid[1] + 0.2, top + 1.9)], 0.6, FROST, WHITE, 0.25)
        for u in cells(mid[0] + 0.5, mid[1] - 0.5, 5, 0.9):
            p.box(f, *u, top + 0.85, top + 1.6, 0.15, 0.22, WHITE, "b")
    # End bay rises one attic storey; its party wall towards number 7 stays bare.
    p.box(f, *end, top + 0.6, top + 3.4, -3.8, 0.1, FROST, "u", ROOF)
    bow_c = sum(end) / 2
    pane(p, f, bow_c - 0.6, bow_c + 0.6, top + 1.1, top + 2.5, 0.13)
    hood(p, f, bow_c - 0.65, bow_c + 0.65, top + 2.5, 0.6, WHITE, 0.25, 0.3)
    arc_crest(p, f, bow_c, 1.9, top + 3.4, 0.2, 0.9, FROST, WHITE)
    for k in (0, 1, 2):
        balcony(p, f, sum(left) / 2, 3.0, y + pitch * k + 0.1, BLACK, WHITE, 1.0)
    for k in (0, 1):
        balcony(p, f, bow_c, 2.6, y + pitch * k + 0.1, BLACK, WHITE, 0.95)
    c = sum(right) / 2
    balcony(p, f, c, 3.6, y + 0.1, BLACK, WHITE, 1.0)
    glazed(p, f, c, 3.6, y + pitch + 0.1, 2.8, WHITE, WHITE, 1.0)
    glazed(p, f, c, 3.6, y + 2 * pitch + 0.1, 2.8, MALACHITE, WHITE, 1.0)
    street(p, f, y - 0.2, FROST, [
        (0, 5.6, "shop", dict(sign="КАВ'ЯРНЯ", fascia=SPRUCE, awning=SPRUCE, ink=WHITE, door=True)),
        (5.6, 11.8, "shop", dict(sign="УКРБІЗНЕСБАНК", fascia=ASH, ink=SPRUCE, size=0.36, door=True)),
        (11.8, 15.2, "door", dict(width=1.8, height=3.1, leaf=BROWN)),
        (15.2, 21.6, "shop", dict(sign="УКРАЇНСЬКИЙ КАМІН", fascia=BLACK, ink=WHITE, size=0.3, door=True)),
        (21.6, 25.8, "shop", dict(fascia=None, pier=0.6))])
    portal(p, f, 25.8, L, y - 0.2, 1.45, 2.6, FROST, WHITE, leaf=BLACK, width=0.35)
    conditioners(p, f, [(3.3, y + pitch * k + 0.5) for k in (0, 2)] + [(11.7, y + pitch + 0.5), (16.6, y + 0.5), (19.6, y + 3 * pitch + 0.5)])
    backs(p, ring, (front,), top + 0.6, FROST, y + 0.9, pitch, [(-147, 413.4), (-142, 443)], height=1.8)
    deck(p, ring, top + 0.6, METAL, None, 1.7, 3.6)
    chimneys(p, f, [(5, 4), (14, 6), (22, 5)], top + 1.6, CHALK)
    pipes(p, f, (0.12, L - 0.12), y, top)


# --------------------------------------------------------------------- 7, 9


def ring_7():
    return tidy(plan(233152906))


def house_7(p):
    """Plain whitewashed block hidden to the second floor by a street-long banner."""
    ring, D = ring_7(), 59.6
    front = seg(ring, -148, 456)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.3, 3.4
    top = y + 3 * pitch
    cols = cells(0.6, L - 0.6, 8, 1.15)
    facade(p, f, 0, L, storeys(y, pitch, 3, cols, 0.8, 1.9, [None, "flat", "flat"]), LIME, WHITE, WHITE)
    courses(p, f, (y - 0.1, y + pitch, y + 2 * pitch), WHITE, 0.2, 0.14)
    eaves(p, f, top, LIME, 0.6, 0.9)
    for i, k in ((1, 1), (1, 2), (6, 1), (6, 2)):
        balcony(p, f, sum(cols[i]) / 2, 3.0, y + pitch * k + 0.1, BLACK if k == 2 else BROWN, LIME, 1.0)
    street(p, f, y - 0.2, LIME, [(0, 3.0, "door", dict(width=1.6, leaf=BROWN)), (3.0, 11.5, "wall"), (11.5, 20.0, "wall"),
                                 (20.0, L, "shop", dict(fascia=None, pier=0.6, door=True))])
    if p.lod < 2:
        g = ground(*f.plan(4, 1))
        board(p, f, 3.2, 19.8, g + 0.9, g + 6.2, BLACK, None, w=0.1, out=0.35)
        p.box(f, 3.2, 19.8, g + 0.9, g + 1.4, 0.45, 0.48, RED, "b")
        words(p, "МІСТО", f, 8.2, g + 3.8, 1.25, WHITE, 0.5)
        words(p, "В РУСІ", f, 14.6, g + 2.2, 1.25, YELLOW, 0.5)
        for u in (4.5, 9, 14, 18.5):
            p.beam(f(u, g + 6.2, 0.4), f(u, g + 6.6, 1.5), 0.08, STEEL)
            p.box(f, u - 0.3, u + 0.3, g + 6.5, g + 6.65, 1.3, 1.6, BLACK)
    conditioners(p, f, [(cols[i][1] + 0.35, y + pitch * k + 0.5) for i, k in ((2, 1), (4, 2), (3, 1), (5, 2))])
    backs(p, ring, (front,), top + 0.6, LIME, y + 0.8, pitch, [(-142, 443), (-137.8, 465.7)], height=1.7)
    deck(p, ring, top + 0.6, TILE, None, 1.9, 4.0)
    chimneys(p, f, [(4, 5), (12, 6), (19, 5)], top + 1.8, CHALK)
    pipes(p, f, (0.12, L - 0.12), y, top)


def ring_9():
    return tidy(plan(233152907))


def house_9(p):
    """Two ornate white storeys over shops, balustrade and a rooftop billboard."""
    ring, D = ring_9(), 58.6
    front = seg(ring, -144.3, 475)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.2, 3.95
    top = y + 2 * pitch
    parts = rhythm(L, (2, 2, 2, 2))
    for i, (u0, u1, mids) in enumerate(parts):
        cols = at(mids, 1.05)
        facade(p, f, u0, u1, [(y, y + pitch, cols, y + 0.7, y + 2.85, "pediment"),
                              (y + pitch, top, cols, y + pitch + 0.75, y + pitch + 2.8, "ledge")], CHALK, WHITE, WHITE)
        aprons(p, f, cols, y + 0.1, y + 0.55, WHITE)
        if i in (0, 2):
            balcony(p, f, (u0 + u1) / 2, 3.2, y + pitch + 0.1, BLACK, WHITE, 0.95)
    pilasters(p, f, [0.3, *[q[0] for q in parts[1:]], L - 0.3], 0.5, y, y + pitch - 0.2, 0.2, WHITE)
    pilasters(p, f, [0.3, *[q[0] for q in parts[1:]], L - 0.3], 0.5, y + pitch + 0.15, top - 0.1, 0.2, WHITE)
    courses(p, f, (y - 0.1, y + pitch), WHITE)
    eaves(p, f, top, WHITE, 0.75, 0.5)
    balusters(p, f, 0.1, L - 0.1, top + 0.6, 0.9, WHITE, 0.1, 0.5, 4)
    arc_crest(p, f, L / 2, 1.6, top + 0.6, 1.1, 0.9, CHALK, WHITE)
    street(p, f, y - 0.2, BASALT, [
        (0, 4.1, "shop", dict(sign="BRAVO", fascia=BLACK, ink=WHITE, door=True)),
        (4.1, 8.1, "shop", dict(sign="ШКІРА", fascia=RED, ink=WHITE, door=True, awning=BROWN)),
        (8.1, 12.1, "shop", dict(sign="ДЖЕЙН", fascia=OXBLOOD, ink=WHITE, door=True)),
        (12.1, L, "shop", dict(sign="ВЗУТТЯ", fascia=BLACK, ink=WHITE, door=True))])
    if p.lod < 2:
        roof_frame(p, f, 1.4, 14.2, top + 1.6, 1.7, -2.2, STEEL)
        p.box(f, 1.2, 14.4, top + 3.2, top + 7.0, -2.3, -2.0, RED)
        quad(p, f, 1.45, 14.15, top + 3.45, top + 6.75, WHITE, -1.98)
        words(p, "ГОТУЄМО СНІДАНОК", f, 7.8, top + 5.4, 0.72, BLACK, -1.95)
        words(p, "ЗА 3 ХВИЛИНИ", f, 7.8, top + 4.1, 0.72, RED, -1.95)
    backs(p, ring, (front,), top + 0.6, CHALK, y + 0.8, pitch, [(-137.8, 465.7), (-133, 481.2)], height=1.8)
    deck(p, ring, top + 0.6, TILE, None, 1.5, 3.0)
    pipes(p, f, (0.65, L - 0.65), y, top)


# ------------------------------------------------------------- 11, 13, 15


def ring_11():
    return tidy(plan(48522456))


def house_11(p):
    """White panel slab at the bend: green window strips between columns of loggias."""
    ring, D = ring_11(), 57.0
    west, front, north, end = seg(ring, -142, 487), seg(ring, -132, 503), seg(ring, -136, 481.9), seg(ring, -117.6, 509)
    y, pitch, n = D + 4.4, 2.88, 8
    top = y + n * pitch
    for e, plain in ((west, [1.3]), (front, [7.1, 20.9]), (north, [3.6, 9.0]), (end, [4.0, 10.0])):
        f = Frame(*e)
        facade(p, f, 0, f.length, storeys(y, pitch, n, at(plain, 1.15), 0.85, 1.45, None), PANEL, None, ASH)
        if p.lod == 0:
            for k in range(1, n):
                p.box(f, 0, f.length, y + pitch * k - 0.03, y + pitch * k + 0.03, 0, 0.03, ASH, "blr")
        p.box(f, 0, f.length, top - 0.1, top + 0.7, 0, 0.12, PANEL, "b")
    f = Frame(*west)
    stripes(p, f, (4.0, 6.6), 0.95, y, top - 0.5, pitch, MALACHITE)
    street(p, f, y, BASALT, [(0, f.length, "shop", dict(fascia=None, pier=0.4))])
    board(p, f, 0, f.length, y - 1.05, y + 0.1, NAVY, "BANK", 0.6, WHITE, out=0.4)
    f = Frame(*front)
    L = f.length
    stripes(p, f, (9.7, 12.2, 15.8, 18.3), 0.95, y, top - 0.5, pitch, MALACHITE)
    for c, w in ((3.0, 4.8), (25.4, 5.6)):
        for k in range(n):
            if (k * 3 + round(c)) % 7 in (1, 4):
                p.box(f, c - w / 2, c + w / 2, y + pitch * k - 0.06, y + pitch * k + 1.05, 0, 0.8, PANEL, "b")
                quad(p, f, c - w / 2, c + w / 2, y + pitch * k + 1.05, y + pitch * (k + 1) - 0.1, BASALT, 0.03)
            else:
                glazed(p, f, c, w, y + pitch * k + 0.1, 2.75, PANEL, WHITE if k % 3 else BROWN, 0.8)
    street(p, f, y, BASALT, [(0, 9.5, "shop", dict(fascia=None, pier=0.4, door=True)), (9.5, 15, "shop", dict(fascia=None, pier=0.4)),
                             (15, 18.4, "door", dict(width=1.7, leaf=BLACK, frame=ASH)), (18.4, L, "shop", dict(fascia=BLACK, pier=0.5, door=True))])
    board(p, f, 0, 15, y - 1.05, y + 0.1, NAVY, "MARFIN BANK", 0.62, WHITE, out=0.4)
    for e in (north, end):
        street(p, Frame(*e), y, PANEL, [(0, Frame(*e).length, "wall")])
    conditioners(p, f, [(u + 0.95, y + pitch * k + 0.5) for u, k in ((7.1, 1), (20.9, 2), (7.1, 4), (20.9, 5), (7.1, 6), (20.9, 0))])
    backs(p, ring, (west, front, north, end), top, PANEL, y + 0.9, pitch, height=1.5)
    p.cap(ring, top + 0.7, ROOF)
    if p.lod < 2:
        p.box(f, 9, 19, top + 0.7, top + 3.0, -9.5, -5, PANEL, "u", ROOF)
        for u in (5, 22):
            p.beam(f(u, top + 0.7, -6), f(u, top + 5, -6), 0.08, STEEL)


def ring_13():
    return tidy(plan(48522453))


def house_13(p):
    """Long cream front of the 1890s with shallow risalits; glazed balconies climb its first axis."""
    ring, D = ring_13(), 54.9
    front = seg(ring, -109, 527)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.6, 3.95
    top = y + 3 * pitch
    parts = rhythm(L, (2, 3, 0, 4, 0, 3), 1.6)
    for i, (u0, u1, mids) in enumerate(parts):
        rise = len(mids) == 1
        cols = at(mids, 1.75 if rise else 1.15)
        facade(p, f, u0, u1, [(y, y + pitch, cols, y + 0.75, y + 2.85, "ledge"),
                              (y + pitch, y + 2 * pitch, cols, y + pitch + 0.75, y + pitch + 2.9, "pediment"),
                              (y + 2 * pitch, top, cols, y + 2 * pitch + 0.75, y + 2 * pitch + 3.0, "arch")], LIME, WHITE, WHITE)
        aprons(p, f, cols, y + pitch + 0.1, y + pitch + 0.58, WHITE)
        c = (u0 + u1) / 2
        if rise:
            pilasters(p, f, (u0 + 0.35, u1 - 0.35), 0.5, y, top - 0.15, 0.28, WHITE)
            arc_crest(p, f, c, (u1 - u0) / 2 - 0.1, top + 0.55, 0.7, 1.3, LIME, WHITE, w=0.3)
            for k in (1, 2):
                balcony(p, f, c, 2.8, y + pitch * k + 0.1, BLACK, WHITE, 1.0)
        elif i:
            balcony(p, f, mids[len(mids) // 2], 2.6, y + pitch + 0.1, BLACK, WHITE, 0.95)
        else:
            column_of(p, f, [c], 4.0, y, pitch, 3, WHITE, WHITE, 1.1, 3.0)
    keystones(p, f, [q for part in parts for q in at(part[2], 1.15)], y + 2 * pitch + 2.95, WHITE)
    pilasters(p, f, [0.25, *[q[0] for q in parts[1:]], L - 0.25], 0.42, y + pitch + 0.2, top - 0.15, 0.16, WHITE)
    courses(p, f, (y - 0.1, y + pitch, y + 2 * pitch), WHITE)
    eaves(p, f, top, WHITE, 0.75, 0.5)
    for u0, u1 in [(q[0] + 0.4, q[1] - 0.4) for q in parts if len(q[2]) > 2]:
        balusters(p, f, u0, u1, top + 0.6, 0.8, WHITE, 0.05, 0.55, 3.4)
    street(p, f, y - 0.2, CHALK, shops(L, ["ОПТИКА", None, "MINELLI", None, "КВІТИ", None, "АРТ-ГАЛЕРЕЯ"], fascia=BLACK, ink=WHITE, size=0.38))
    conditioners(p, f, [(parts[i][2][0] - 0.95, y + pitch * k + 0.5) for i, k in ((1, 0), (3, 1), (3, 0), (5, 2))])
    backs(p, ring, (front,), top + 0.6, LIME, y + 0.8, pitch, [(-117.6, 509), (-91.3, 536)], height=1.9)
    slope_roof(p, ring, top + 0.6, 4.4, 2.0, METAL)
    chimneys(p, f, [(6, 5), (16, 6), (27, 5), (34, 6)], top + 1.8, CHALK)
    pipes(p, f, (0.12, L / 2, L - 0.12), y, top)


def ring_15():
    return tidy(plan(48522454))


def atlas(p, f, u, y, mat):
    """Half figure bearing the bay above: scroll, torso, bent arm, bowed head."""
    if p.lod:
        return
    x, z = f.plan(u, 0.42)
    p.lathe(x, z, [(0.05, y), (0.28, y + 0.25), (0.22, y + 0.5), (0.27, y + 0.75), (0.34, y + 1.05), (0.12, y + 1.22), (0.18, y + 1.4),
                   (0.14, y + 1.58), (0, y + 1.62)], 8, mat)
    for s in (-1, 1):
        p.beam(f(u + s * 0.3, y + 1.05, 0.42), f(u + s * 0.5, y + 1.35, 0.55), 0.15, mat)
        p.beam(f(u + s * 0.5, y + 1.35, 0.55), f(u + s * 0.16, y + 1.72, 0.5), 0.14, mat)
    p.box(f, u - 0.3, u + 0.3, y - 0.35, y + 0.1, 0, 0.4, mat, "b")
    p.box(f, u - 0.35, u + 0.35, y + 1.62, y + 1.85, 0, 0.8, mat, "b")


def house_15(p):
    """Ochre tenement with three oriels carried by atlantes, each closed by a round crest."""
    ring, D = ring_15(), 53.9
    front = seg(ring, -85, 551)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.6, 3.95
    top = y + 3 * pitch
    half, out = 2.1, 0.95
    spots = [2.7, L / 2, L - 2.7]
    stops = [0, *[v for c in spots for v in (c - half, c + half)], L]
    hats = ("ledge", "ledge", "arch")
    for i, (u0, u1) in enumerate(zip(stops, stops[1:])):
        if i % 2 == 0:
            if u1 - u0 < 2:
                quad(p, f, u0, u1, y, top, YOLK)
                continue
            cols = cells(u0 + 0.2, u1 - 0.2, 3, 1.15)
            facade(p, f, u0, u1, storeys(y, pitch, 3, cols, 0.7, 2.25, hats), YOLK, CREAM, CREAM)
            aprons(p, f, cols, y + pitch + 0.08, y + pitch + 0.55, CREAM)
            c = (u0 + u1) / 2
            for a, b in zip(cols, cols[1:]):
                m = (a[1] + b[0]) / 2
                pilasters(p, f, [m], 0.45, y + 0.1, y + pitch - 0.3, 0.12, CREAM)
                pilasters(p, f, [m], 0.45, y + pitch + 0.2, top - 0.1, 0.14, CREAM)
            for k in (1, 2):
                if i == 4 and k == 1:
                    glazed(p, f, c, 5.4, y + pitch + 0.1, 3.0, WHITE, WHITE, 1.15)
                else:
                    balcony(p, f, c, 4.6, y + pitch * k + 0.1, BLACK, CREAM, 1.1)
            balusters(p, f, u0 + 0.2, u1 - 0.2, top + 0.6, 0.75, CREAM, 0.05, 0.55, 3.4)
        else:
            c, centre = (u0 + u1) / 2, i == 3
            cols = at([c], 1.4) if centre else pairs([c], 1.7, 0.95)
            facade(p, f, u0, u1, storeys(y, pitch, 1, cols, 0.7, 2.25, "flat"), YOLK, CREAM, CREAM)
            lo, hi = y + pitch, top + 0.6
            g = Frame(f.plan(u0, out), f.plan(u1, out))
            M = g.length
            local = [(a - u0, b - u0) for a, b in cols]
            facade(p, g, 0, M, [(lo, lo + pitch, local, lo + 0.75, lo + 3.0, "ledge"),
                                (lo + pitch, hi, local, lo + pitch + 0.7, lo + pitch + 3.05, "arch")], YOLK, CREAM, CREAM)
            p.box(g, 0, M, lo, hi, -out, 0, YOLK, "bftu")
            p.box(g, 0, M, lo, lo + 0.02, -out, 0, YOLK, "bft")
            for u in (0.3, M - 0.3) if not centre else (0.3, 0.95, M - 0.95, M - 0.3):
                pilasters(p, g, [u], 0.42, lo + 0.15, lo + pitch - 0.2, 0.14, CREAM)
                pilasters(p, g, [u], 0.42, lo + pitch + 0.15, hi - 0.2, 0.14, CREAM)
            ledge(p, g, 0, M, lo - 0.05, 0.3, 0.12, CREAM)
            ledge(p, g, 0, M, lo + pitch - 0.1, 0.25, 0.14, CREAM)
            ledge(p, g, 0, M, hi - 0.15, 0.5, 0.35, CREAM)
            for u in (u0 + 0.35, u1 - 0.35):
                atlas(p, f, u, lo - 1.87, CREAM)
            arc_crest(p, g, M / 2, M / 2 - 0.05, hi + 0.35, 0.75, 1.35, YOLK, CREAM, 1.2, 0.1)
            quoins(p, f, u0, u0 + 0.5, y, lo - 0.2, CREAM, 0.6, 0.14)
            quoins(p, f, u1 - 0.5, u1, y, lo - 0.2, CREAM, 0.6, 0.14)
    courses(p, f, (y - 0.1,), CREAM)
    for u0, u1 in zip(stops[::2], stops[1::2]):
        ledge(p, f, u0, u1, y + pitch - 0.12, 0.28, 0.24, CREAM)
        ledge(p, f, u0, u1, top - 0.1, 0.7, 0.7, CREAM)
        corbels(p, f, u0, u1, top - 0.5, 0.5, 0.2, 0.42, 0.4, CREAM) if u1 - u0 > 2 else None
    street(p, f, y - 0.25, CREAM, [
        (0, 5.2, "shop", dict(sign="АПТЕКА", fascia=RED, ink=WHITE, door=True)),
        (5.2, 12.6, "shop", dict(sign="БУТІК", fascia=BLACK, ink=WHITE, door=True, awning=SPRUCE)),
        (17.0, 24.4, "shop", dict(sign="LUSH", fascia=BLACK, ink=YELLOW, size=0.5, door=True)),
        (24.4, L, "shop", dict(sign="ПИВНА №1", fascia=OXBLOOD, ink=LIT, size=0.42, door=True))])
    portal(p, f, 12.6, 17.0, y - 0.25, 1.35, 2.5, CREAM, CREAM, leaf=BLACK, width=0.35)
    board(p, f, 18.4, 23.2, y + 0.15, y + 0.95, NAVY, "НОТАРІУС", 0.48, WHITE, out=0.25)
    backs(p, ring, (front,), top + 0.6, YOLK, y + 0.8, pitch, [(-91.3, 536), (-69.6, 556)], height=1.9)
    slope_roof(p, ring, top + 0.6, 4.4, 2.0, METAL)
    chimneys(p, f, [(8, 5), (20, 5)], top + 1.8, CREAM)
    pipes(p, f, (0.12, L - 0.12), y, top)


# ------------------------------------------------------------- 17, 19, 21


def ring_17():
    return tidy(plan(48522452))


def house_17(p):
    """Stalin-era block: grey walls on dark red granite, giant portico, black eaves and a setback attic."""
    ring, D = ring_17(), 54.4
    front, side = seg(ring, -61, 573), seg(ring, -69.6, 556)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.7, 3.25
    main, top = y + 6 * pitch, y + 7 * pitch + 0.6
    m = L / 2
    cols = at([1.8, 4.7, 7.6, 10.5, m - 3.1, m, m + 3.1, L - 10.5, L - 7.6, L - 4.7, L - 1.8], 1.35)
    facade(p, f, 0, L, storeys(y, pitch, 1, cols, 0.75, 1.9, None), OXBLOOD, None, OXBLOOD)
    facade(p, f, 0, L, storeys(y + pitch, pitch, 5, cols, 0.75, 1.9, [None, None, "flat", None, None]), DOVE, OXBLOOD, OXBLOOD)
    if p.lod == 0:
        # Rusticated granite courses between the openings of the red storey.
        stops = [0, *[v for a, b in cols for v in (a - 0.12, b + 0.12)], L]
        for a, b in zip(stops[::2], stops[1::2]):
            quoins(p, f, a, b, y, y + pitch, OXBLOOD, 0.54, 0.12)
    ledge(p, f, 0, L, y + pitch - 0.15, 0.4, 0.3, OXBLOOD)
    ledge(p, f, 0, L, y + 5 * pitch - 0.1, 0.4, 0.28, OXBLOOD)
    # Four giant pilasters with a broken pediment; the gap holds a small aedicule.
    lo, hi = y + pitch + 0.25, y + 5 * pitch - 0.3
    pilasters(p, f, [m - 4.7, m - 1.55, m + 1.55, m + 4.7], 0.95, lo, hi, 0.55, OXBLOOD)
    ledge(p, f, m - 5.6, m + 5.6, hi, 0.9, 0.85, OXBLOOD)
    if p.lod < 2:
        for s in (-1, 1):
            line = [(m - 5.5, hi + 0.9), (m - 1.5, hi + 2.4)] if s < 0 else [(m + 1.5, hi + 2.4), (m + 5.5, hi + 0.9)]
            gable(p, f, hi + 0.9, line, 0.7, OXBLOOD, OXBLOOD, 0.7)
        gable(p, f, hi + 0.9, [(m - 1.1, hi + 2.9), (m, hi + 3.7), (m + 1.1, hi + 2.9)], 0.35, OXBLOOD, OXBLOOD, 0.35)
        pane(p, f, m - 0.6, m + 0.6, hi + 1.15, hi + 2.6, 0.38)
    for k in range(1, 5):
        balcony(p, f, m, 2.4, y + pitch * k + 0.1, BLACK, OXBLOOD, 1.0)
    for i in (1, 9):
        for k in range(1, 6):
            balcony(p, f, sum(cols[i]) / 2, 2.7, y + pitch * k + 0.1, BLACK, OXBLOOD, 1.05)
    glazed(p, f, sum(cols[1]) / 2, 2.8, y + 4 * pitch + 0.1, 2.7, BASALT, BLACK, 1.1)
    for i in (3, 7):
        balcony(p, f, sum(cols[i]) / 2, 2.4, y + 5 * pitch + 0.1, BLACK, OXBLOOD, 1.0)
    for e in (front, side):
        g = Frame(*e)
        ledge(p, g, 0, g.length, main - 0.35, 0.45, 0.5, OXBLOOD)
        corbels(p, g, 0.2, g.length - 0.2, main + 0.1, 0.75, 0.3, 0.45, 0.95, BLACK)
        p.box(g, -0.6, g.length + 0.6, main + 0.55, main + 0.9, 0, 1.25, BLACK, "b")
    # Attic storey behind the eaves.
    attic = offset(ring, -0.8)
    g = Frame(*seg(attic, -61, 573))
    A = g.length
    rows = at([u * A / L for u in (1.8, 4.7, 7.6, 10.5, m - 3.1, m + 3.1, L - 10.5, L - 7.6, L - 4.7, L - 1.8)], 1.2)
    facade(p, g, 0, A, [(main + 0.6, top, rows, main + 1.5, main + 3.1, "flat")], DOVE, OXBLOOD, OXBLOOD)
    for a, b in edges(attic):
        if (a, b) != (g.p, seg(attic, -61, 573)[1]):
            p.wall(a, b, main - 0.5, top, DOVE)
    p.box(g, 0, A, top - 0.1, top + 0.35, 0, 0.4, OXBLOOD, "b")
    arc_crest(p, g, A / 2, 2.0, main + 0.9, 2.2, 1.9, DOVE, OXBLOOD, 0.7, 0.35)
    quad(p, f, 0, L, main, main + 0.62, DOVE)
    p.cap(ring, main + 0.6, ROOF)
    p.cap(attic, top, ROOF)
    if p.lod < 2:
        for u in (3, 9, A - 9, A - 3):
            p.box(g, u - 0.8, u + 0.8, top, top + 1.5, -5.2, -4.2, OXBLOOD, "u")
        for u in cells(1, A - 1, 9, 0.06):
            p.box(g, *u, top + 0.3, top + 1.3, -0.35, -0.29, BLACK, "u")
        p.box(g, 0.5, A - 0.5, top + 1.25, top + 1.32, -0.35, -0.29, BLACK)
    base = [(0, 4.7, "shop", dict(fascia=None, door=True)), (4.7, 9.3, "shop", dict(fascia=None)), (9.3, 13.9, "shop", dict(fascia=None, door=True)),
            (20.1, 24.7, "shop", dict(fascia=None, door=True)), (24.7, 29.3, "shop", dict(fascia=None)), (29.3, L, "shop", dict(fascia=None, door=True))]
    street(p, f, y, OXBLOOD, base)
    portal(p, f, 13.9, 20.1, y, 1.7, 2.7, OXBLOOD, BASALT, leaf=BROWN, width=0.4)
    board(p, f, 0.2, 13.7, y - 1.05, y - 0.1, NAVY, "ІНТЕРТЕЛЕКОМ", 0.55, WHITE, out=0.3)
    board(p, f, 20.3, L - 0.2, y - 1.05, y - 0.1, NAVY, "Domino's Pizza", 0.62, WHITE, out=0.3)
    if p.lod < 2:
        s = ground(*f.plan(m, 0.5)) + 3.0
        n = 8
        arc = [(m + 1.9 * math.cos(math.pi * (1 - i / n)), s + 1.7 * math.sin(math.pi * i / n)) for i in range(n + 1)]
        for q, r in zip(arc, arc[1:]):
            p.face([f(*q, 1.3), f(*r, 1.3), f(*r, 0.05), f(*q, 0.05)], MALACHITE)
            p.face([f(*r, 1.28), f(*q, 1.28), f(*q, 0.05), f(*r, 0.05)], MALACHITE)
        p.face([f(*q, 1.32) for q in arc[::-1]], MALACHITE)
        words(p, "АПТЕКА", f, m, s + 0.35, 0.42, WHITE, 1.36)
    conditioners(p, f, [(cols[i][1] + 0.35, y + pitch * k + 0.45) for i, k in ((0, 1), (2, 3), (3, 2), (7, 1), (8, 4), (10, 2), (2, 5), (8, 2))])
    backs(p, ring, (front, side), main, DOVE, y + 0.75, pitch, [(-44.5, 579)], height=1.7)
    g = Frame(*side)
    quad(p, g, 0, g.length, ground(*g.plan(1, 0.4)) - 2, main, DOVE)
    pipes(p, f, (0.15, 12.1, L - 12.1, L - 0.15), y, main)


def ring_19():
    return tidy(plan(48522458))


def house_19(p):
    """Late Soviet panel slab with ribbons of loggias glazed by their owners."""
    ring, D = ring_19(), 55.7
    front, end = seg(ring, -36, 595.5), seg(ring, -19, 602.5)
    f = Frame(*front)
    L, y, pitch, n = f.length, D + 4.4, 2.88, 8
    top = y + n * pitch
    cols = at([1.2, 8.2, 16.0, 18.6, 26.3, L - 1.1], 1.25)
    facade(p, f, 0, L, storeys(y, pitch, n, cols, 0.85, 1.5, None), BUFF, None, ASH)
    skins = (BUFF, CHALK, BUFF, SLATE, BUFF, ASH, BUFF)
    for i, (c, w) in enumerate(((4.7, 5.2), (12.1, 6.0), (22.4, 6.0), (29.8, 5.4))):
        for k in range(n):
            glazed(p, f, c, w, y + pitch * k + 0.1, 2.76, skins[(i * 3 + k * 2) % 7], (WHITE, BROWN, WHITE)[(i + k) % 3], 0.95)
    g = Frame(*end)
    facade(p, g, 0, g.length, storeys(y, pitch, n, at([3.6, 9.2], 1.2), 0.85, 1.5, None), BUFF, None, ASH)
    if p.lod == 0:
        for h in (f, g):
            for k in range(1, n):
                p.box(h, 0, h.length, y + pitch * k - 0.03, y + pitch * k + 0.03, 0, 0.03, ASH, "blr")
    for e in edges(ring):
        h = Frame(*e)
        p.box(h, 0, h.length, top, top + 0.9, -0.3, 0.1, BUFF, "u")
    street(p, f, y, ASH, [(0, 8.6, "shop", dict(sign="РАМЗЕС", fascia=BLACK, ink=YELLOW, size=0.55, door=True)),
                          (8.6, 15.4, "shop", dict(sign="ЕЛЕКТРОНІКА", fascia=BROWN, ink=WHITE, door=True)),
                          (15.4, 19.2, "door", dict(width=1.8)), (19.2, 26.8, "shop", dict(sign="РЕСТОРАН", fascia=BLACK, ink=LIT, door=True)),
                          (26.8, L, "shop", dict(sign="БАНК", fascia=SPRUCE, ink=WHITE, door=True))])
    street(p, g, y, BUFF, [(0, g.length, "wall")])
    p.box(f, 0, L, y - 0.1, y + 0.08, 0, 1.5, ASH, "b")
    if p.lod < 2:
        words(p, "ГОТЕЛЬ", f, L - 9, top + 0.15, 0.6, RED, 0.16)
        for u in (7, 25):
            p.box(f, u - 2, u + 2, top, top + 2.8, -9, -5, BUFF, "u", ROOF)
    backs(p, ring, (front, end), top, BUFF, y + 0.9, pitch, [(-44.5, 579)], height=1.5)
    p.cap(ring, top + 0.02, ROOF)


def ring_21():
    return tidy(plan(48522455))


def house_21(p):
    """Low grey-blue brick house on a maroon base."""
    ring, D = ring_21(), 56.6
    front, end = seg(ring, -15.5, 614), seg(ring, -3.3, 616.5)
    y, pitch = D + 4.0, 3.9
    top = y + 2 * pitch
    for e, n in ((front, 7), (end, 4)):
        f = Frame(*e)
        L = f.length
        cols = cells(0.7, L - 0.7, n, 1.25)
        facade(p, f, 0, L, storeys(y, pitch, 2, cols, 0.75, 2.2, ["ledge", "flat"]), SLATE, CHALK, CHALK)
        quoins(p, f, 0, 0.6, y, top - 0.4, CHALK, 0.55, 0.12)
        quoins(p, f, L - 0.6, L, y, top - 0.4, CHALK, 0.55, 0.12)
        courses(p, f, (y - 0.05, y + pitch), CHALK)
        eaves(p, f, top, CHALK, 0.65, 0.55)
        if p.lod == 0:
            for k in range(1, 13):
                p.box(f, 0.6, L - 0.6, y + 0.6 * k, y + 0.6 * k + 0.05, 0, 0.03, CHALK, "blr") if not any(
                    lo - 0.3 < 0.6 * k < hi + 0.6 for lo, hi in ((0.75, 2.95), (4.65, 6.85))) else None
        conditioners(p, f, [(cols[1][1] + 0.35, y + 0.5), (cols[-2][1] + 0.35, y + pitch + 0.5)])
        pipes(p, f, (0.1, L - 0.1), y, top)
    f = Frame(*front)
    L = f.length
    for u, k in ((L * 0.21, 1), (L * 0.21, 0), (L * 0.79, 1)):
        balcony(p, f, u, 2.6, y + pitch * k + 0.1, BLACK, CHALK, 0.95)
    street(p, f, y - 0.2, OXBLOOD, [(0, 6, "shop", dict(sign="ФОТО", fascia=NAVY, ink=WHITE, door=True)), (6, 9, "door", dict(width=1.6, leaf=ASH, frame=OXBLOOD)),
                                    (9, 15, "shop", dict(fascia=None, pier=0.9)), (15, L, "shop", dict(sign="КАФЕ", fascia=OXBLOOD, ink=LIT, door=True))])
    street(p, Frame(*end), y - 0.2, OXBLOOD, [(0, Frame(*end).length, "wall")])
    backs(p, ring, (front, end), top + 0.6, SLATE, y + 0.8, pitch, [(-19, 602.5)], height=1.9)
    slope_roof(p, ring, top + 0.6, 4.4, 1.9, METAL)
    chimneys(p, f, [(5, 5), (15, 5)], top + 1.7, SLATE)


def ring_23():
    return tidy(plan(45782792), 0.8)


def house_23(p):
    """Brown brick corner house under a hipped roof, closing the street at Mechnykova."""
    ring, D = ring_23(), 57.0
    front, corner, end = seg(ring, 9, 636.5), seg(ring, 39.5, 636.4), seg(ring, -3.3, 616.5)
    y, pitch, n = D + 4.0, 3.1, 4
    top = y + n * pitch
    for e, m in ((front, 13), (corner, 12), (end, 3)):
        f = Frame(*e)
        L = f.length
        cols = cells(0.8, L - 0.8, m, 1.3)
        # Mechnykova climbs past the first storey, so its upper half starts one floor higher.
        rise = L * 7 / 12 if e == corner else L
        facade(p, f, 0, rise, storeys(y, pitch, n, [c for c in cols if c[1] < rise], 0.8, 1.65, None), UMBER, CREAM, BUFF)
        if rise < L:
            quad(p, f, rise, L, ground(*f.plan(rise, 0.4)) - 1, y + pitch, UMBER)
            facade(p, f, rise, L, storeys(y + pitch, pitch, n - 1, [c for c in cols if c[0] > rise], 0.8, 1.65, None), UMBER, CREAM, BUFF)
        quoins(p, f, 0, 0.6, y, top - 0.4, BUFF, 0.5, 0.1)
        quoins(p, f, L - 0.6, L, y, top - 0.4, BUFF, 0.5, 0.1)
        eaves(p, f, top, CREAM, 0.7, 0.8)
        for i in range(1, m - 1, 3):
            for k in range(1, n):
                balcony(p, f, sum(cols[i]) / 2, 2.6, y + pitch * k + 0.1, BLACK, CREAM, 0.95)
        if e == front:
            glazed(p, f, sum(cols[4]) / 2, 2.7, y + pitch * 2 + 0.1, 2.6, WHITE, WHITE, 1.05)
        conditioners(p, f, [(cols[i][1] + 0.4, y + pitch * k + 0.45) for i, k in ((0, 1), (2, 2), (m - 1, 3))])
        pipes(p, f, (0.12, L - 0.12), y, top)
    f, g, h = Frame(*front), Frame(*corner), Frame(*end)
    street(p, f, y - 0.2, BASALT, shops(f.length, ["ПРОДУКТИ", None, "ПЕРУКАРНЯ", "АПТЕКА", None, "КВІТИ"], fascia=OXBLOOD, ink=WHITE))
    street(p, g, y - 0.2, BASALT, [(0, 7, "shop", dict(sign="КАВА", fascia=BLACK, ink=LIT, door=True)), (7, g.length * 7 / 12, "wall")])
    street(p, h, y - 0.2, BASALT, [(0, h.length, "wall")])
    courses(p, f, (y - 0.05,), CREAM)
    backs(p, ring, (front, corner, end), top + 0.6, UMBER, y + pitch + 0.8, pitch, height=1.65)
    slope_roof(p, ring, top + 0.6, 4.6, 2.8, METAL)
    chimneys(p, f, [(9, 5), (22, 5), (36, 5)], top + 2.4, UMBER)


# ------------------------------------------------------- Kropyvnytskoho 10


def tower_ring():
    return tidy(plan(153774224), 0.5)


def tower(p):
    """Seventeen-storey apartment house on the hill: orange brick bays around a glass stair, stepping down."""
    ring, D = tower_ring(), 72.0
    full = D + 46.0
    low = min(ground(*q) for q in ring) - 1
    for e in edges(ring):
        f = Frame(*e)
        L = f.length
        n = max(1, round(L / 3.4))
        cols = cells(0.4, L - 0.4, n, 1.5) if L > 3.5 else []
        quad(p, f, 0, L, low, D, BASALT)
        facade(p, f, 0, L, storeys(D, 3.06, 15, cols, 0.8, 1.6, None), APRICOT)
        if L > 14 and p.lod < 2:
            # Rounded bay stacks, closed with glass on alternate floors.
            for c in cells(1.5, L - 1.5, max(1, round(L / 11)), 0.0):
                u = c[0] + 2.2
                p.box(f, u - 1.7, u + 1.7, D + 3.06, full - 3, 0, 1.0, APRICOT, "b")
                g = Frame(f.plan(u - 1.7, 1.0), f.plan(u + 1.7, 1.0))
                for k in range(1, 14):
                    pane(p, g, 0.15, 3.25, D + 3.06 * k + 1.0, D + 3.06 * k + 2.6, 0.02, 3)
                if p.lod == 0:
                    for k in range(1, 15):
                        p.box(g, -0.1, 3.5, D + 3.06 * k - 0.1, D + 3.06 * k + 0.1, -1.0, 0.12, CREAM, "b")
        p.box(f, 0, L, full - 0.2, full + 0.9, -0.3, 0.15, APRICOT, "u", CREAM)
    p.cap(ring, full, ROOF)
    # Glass stair and the stepped crown.
    f = Frame(*seg(ring, -56, 469))
    L = f.length
    g = Frame(f.plan(L * 0.42, 0.7), f.plan(L * 0.42 + 4.6, 0.7))
    p.box(g, 0, 4.6, D, full + 6.5, -0.8, 0, STEEL, "bf")
    quad(p, g, 0, 4.6, D, full + 6.5, "landmark_glass_green", style=GLASS, floors=17, uv=[(0, 0), (3, 0), (3, 17), (0, 17)])
    for u0, u1, h in ((L * 0.2, L * 0.75, 4.2), (L * 0.32, L * 0.65, 8.4)):
        p.box(f, u0, u1, full, full + h, -10.5, -0.6, APRICOT, "u", ROOF)
        if p.lod < 2:
            for c in cells(u0, u1, max(2, round((u1 - u0) / 3)), 1.4):
                pane(p, f, *c, full + h - 2.8, full + h - 1.0, -0.57)
    if p.lod < 2:
        c = f.plan(L * 0.48, -5)
        p.beam((c[0], full + 8, c[1]), (c[0], full + 18, c[1]), 0.35, RED)


# --------------------------------------------------------------- chunks


def kh_square_houses(p):
    for row in SQUARE:
        square_house(p, *row)


MODELS = {
    "kh_baseina_square": chunk("kh_baseina_square", 71, (house_1, kh_square_houses), (
        (ring_1, 77.9), (lambda: tidy(plan(43101637)), 80.8), (lambda: tidy(plan(43101636)), 77.4), (lambda: tidy(plan(43101644)), 79.1))),
    "kh_baseina_upper": chunk("kh_baseina_upper", 73, (house_3, house_5a, house_5b), ((ring_3, 84.0), (ring_5a, 81.7), (ring_5b, 80.9))),
    "kh_baseina_bend": chunk("kh_baseina_bend", 75, (house_7, house_9, house_11), ((ring_7, 74.7), (ring_9, 71.3), (ring_11, 85.1))),
    "kh_baseina_middle": chunk("kh_baseina_middle", 77, (house_13, house_15), ((ring_13, 72.0), (ring_15, 71.0))),
    "kh_baseina_lower": chunk("kh_baseina_lower", 79, (house_17, house_19, house_21, house_23), (
        (ring_17, 82.4), (ring_19, 84.0), (ring_21, 69.0), (ring_23, 74.0))),
    "kh_kropyvnytskoho": chunk("kh_kropyvnytskoho", 81, (tower,), ((tower_ring, 118.9),)),
}
