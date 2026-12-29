"""Velyka Vasylkivska, odd side from Rohnidynska Street, and the frontage of the former Lva Tolstoho Square."""

import math

from khreshchatyk_kit import (BLACK, BRICK, BROWN, CREAM, GLASS_PANE, LIT, RED, WHITE, pilasters, plan, shopfront)
from khreshchatyk_south import (aprons, at, backs, balusters, bow, chimneys, corbels, facade, hood, hull, keystones,
                                ledge, pane, pipes, quad, quoins, rocks, seg, street, tidy, words)
from khreshchatyk_vasylkivska import (ASH, BASALT, CHALK, HAZEL, LEMON, board, conditioners, cut, deck, gable, portal,
                                      roof_frame, storeys)
from kit import PALETTE, Frame, Part, cells, circle, edges, ground, lerp, offset
from maidan import BLUE, GRANITE, METAL, ROOF, SPRUCE, TILE, YELLOW, balcony, column, lowest, slope_roof

PAINT = dict(shell="d3c3b0", rose="b98d82", plum="8a625a", stone="c0ab8c", coral="c98f72", straw="dcc78e", porphyry="a56f57",
             crimson="8c3634", tuff="aca08e")
PALETTE.update({f"landmark_paint_tl_{k}": v for k, v in PAINT.items()})
SHELL, ROSE, PLUM, STONE, CORAL, STRAW, PORPHYRY, CRIMSON, TUFF = (f"landmark_paint_tl_{k}" for k in PAINT)
DOME = "landmark_bronze"


def stepped(p, f, top, floor, wall, bays):
    """Shops kept at one floor level above a falling pavement, with cellar windows below."""
    for u0, u1, options in bays:
        g = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4))) + 0.05
        if g > floor - 0.6:
            street(p, f, top, wall, [(u0, u1, "shop", options)])
            continue
        o = {k: v for k, v in options.items() if k not in ("sign", "size", "ink", "door")}
        quad(p, f, u0, u1, lowest(f.plan(u0), f.plan(u1)), g, GRANITE)
        quad(p, f, u0, u1, g, floor, wall)
        if floor - g > 1.7:
            for a, b in cells(u0 + 0.4, u1 - 0.4, 2, 1.3):
                pane(p, f, a, b, max(g + 0.35, floor - 2.1), floor - 0.5)
        shopfront(p, f, u0, u1, floor, top, wall, **o)
        if options.get("sign"):
            words(p, options["sign"], f, (u0 + u1) / 2, top - 0.72, options.get("size", 0.42), options.get("ink", LIT))


def pairs(centers, gap, width):
    return sorted(q for c in centers for q in at((c - gap / 2, c + gap / 2), width))


# ------------------------------------------------------------- 13 to 21


def ring_13():
    return tidy(plan(114514746))


def house_13(p):
    """Rohnidynska corner: pale stucco crowded with white mouldings over a dark red shop floor."""
    ring, D = ring_13(), 65.3
    front, side = seg(ring, -383, 512), seg(ring, -391, 540)
    y, pitch = D + 4.4, 3.95
    top = y + 4 * pitch
    for k, e in enumerate((front, side)):
        f = Frame(*e)
        L = f.length
        n = [18, 15][k]
        cols = cells(0.6, L - 0.6, n, 1.15)
        facade(p, f, 0, L, storeys(y, pitch, 4, cols, 0.75, 2.15, ["ledge", "pediment", "ledge", "flat"]), SHELL, WHITE, WHITE)
        aprons(p, f, cols, y + pitch + 0.08, y + pitch + 0.6, WHITE)
        step = (L - 1.2) / n
        pilasters(p, f, [0.35, *[0.6 + step * i for i in range(3, n, 3)], L - 0.35], 0.42, y, top - 0.2, 0.16, WHITE)
        for v, h, o in ((y - 0.25, 0.3, 0.28), (y + pitch - 0.1, 0.22, 0.16), (y + 2 * pitch - 0.1, 0.3, 0.22),
                        (y + 3 * pitch - 0.1, 0.22, 0.16), (top - 0.1, 0.75, 0.8)):
            ledge(p, f, 0, L, v, h, o, WHITE)
        corbels(p, f, 0.2, L - 0.2, top - 0.5, 0.5, 0.2, 0.42, 0.42, WHITE)
        quad(p, f, 0, L, y - 0.25, y, SHELL)
        for u in (L * 0.3, L * 0.7):
            p.box(f, u - 1.9, u + 1.9, top + 0.65, top + 1.5, -0.5, 0.15, SHELL, "u", WHITE)
            if p.lod < 2:
                arc = [(u + 1.3 * math.cos(math.pi * i / 6), top + 1.5 + 1.2 * math.sin(math.pi * i / 6)) for i in range(7)][::-1]
                gable(p, f, top + 1.5, arc, 0.5, WHITE, WHITE, 0.05)
        for i, j in ((2, 0), (7, 2), (11, 1), (13, 3), (4, 3)):
            conditioners(p, f, [(cols[i][1] + 0.35, y + pitch * j + 0.5)])
        pipes(p, f, (0.14, L - 0.14), y, top)
    f = Frame(*front)
    L = f.length
    names = ["АПТЕКА", None, "ПЕРУКАРНЯ", "B.STYLE", None, "КАНЦТОВАРИ", None, "КАФЕ"]
    stepped(p, f, y - 0.25, D, CRIMSON, [(L * i / 8, L * (i + 1) / 8, dict(sign=s, fascia=RED if s else None, ink=WHITE, door=i % 2 == 1))
                                         for i, s in enumerate(names)])
    f = Frame(*side)
    M = f.length
    stepped(p, f, y - 0.25, D - 0.2, CRIMSON, [(M * i / 7, M * (i + 1) / 7, dict(fascia=None, door=i in (1, 4))) for i in range(7)])
    # Glazed terrace with a green scalloped hood by the corner.
    if p.lod < 2:
        g = max(ground(*f.plan(1.5, 1)), ground(*f.plan(13, 1)))
        q = Frame(f.plan(1.2, 2.6), f.plan(13.2, 2.6))
        p.box(f, 1.2, 13.2, lowest(f.plan(1.2, 2), f.plan(13.2, 2)), g + 0.7, 0, 2.6, CRIMSON, "b")
        for a, b in cells(0.1, 11.9, 6, 1.75):
            pane(p, q, a, b, g + 0.75, g + 2.8, 0.0, 2)
            pane(p, Frame(f.plan(13.2, 2.6), f.plan(13.2, 0)), 0.1, 2.5, g + 0.75, g + 2.8, 0.0, 2)
            pane(p, Frame(f.plan(1.2, 0), f.plan(1.2, 2.6)), 0.1, 2.5, g + 0.75, g + 2.8, 0.0, 2)
        for u in [12 * i / 6 for i in range(7)]:
            p.box(q, min(u, 11.9), min(u, 11.9) + 0.1, g + 0.7, g + 2.9, -0.1, 0.05, BROWN, "u")
        p.box(f, 0.9, 13.5, g + 2.85, g + 3.6, 0, 3.0, SPRUCE, "b")
    f = Frame(*front)
    roof_frame(p, f, L * 0.42, L * 0.78, top + 0.6, 3.4, -1.2)
    words(p, "SONY", f, L * 0.6, top + 2.1, 2.3, BLUE, -1.0)
    backs(p, ring, (front, side), top, SHELL, D + 5.2, pitch, [(-355, 511)], height=2.0)
    p.cap(ring, top + 0.6, ROOF)
    chimneys(p, f, [(6, 5), (20, 6), (34, 6)], top + 1.2, SHELL)


def ring_15():
    return cut(tidy(plan(45593459)), -428.3, 546.5, 3.0)


def house_15(p):
    """Tarasova house: rose stucco in banded frames, caryatids, scalloped parapet and a mansard corner tower."""
    ring, D = ring_15(), 65.0
    front, side, nose = seg(ring, -447, 560), seg(ring, -418, 561), seg(ring, -428.3, 547.5)
    y = [D + 4.6, D + 8.9, D + 12.7, D + 16.5, D + 19.7]
    top = y[4]
    floors = lambda cols, small: [(y[0], y[1], cols, y[0] + 0.6, y[1] - 0.6, "arch"), (y[1], y[2], cols, y[1] + 0.7, y[1] + 2.8, "ledge"),
                                  (y[2], y[3], cols, y[2] + 0.7, y[2] + 2.8, "flat"), (y[3], y[4], small, y[3] + 0.8, y[4] - 0.45, "arch")]

    def run(e, bays):
        """bays: (width share, windows, balcony storeys, framed)."""
        f = Frame(*e)
        L = f.length
        unit, u = L / sum(b[0] for b in bays), 0.0
        for share, n, decks, framed in bays:
            v = u + share * unit
            c = (u + v) / 2
            wide = at([c + 1.75 * (i - (n - 1) / 2) for i in range(n)], 1.2)
            slim = at([c + 1.35 * (i - n / 2 + (0 if n > 1 else 0.0)) for i in range(n + 1)], 0.95) if n > 1 else pairs([c], 1.2, 0.85)
            facade(p, f, u, v, floors(wide, slim), PLUM if framed else ROSE, ROSE if framed else SHELL, SHELL)
            for j in decks:
                balcony(p, f, c, 1.75 * n + 0.9, y[j] + 0.1, BLACK, PLUM, 1.0)
            if framed:
                for s in (u + 0.4, v - 0.4):
                    quoins(p, f, s - 0.35, s + 0.35, y[0], y[3], ROSE, 0.7, 0.12)
            elif p.lod == 0 and n > 1:
                for a, b in zip(wide, wide[1:]):
                    s = (a[1] + b[0]) / 2
                    x, z = f.plan(s, 0.16)
                    p.lathe(x, z, [(0.1, y[0] + 0.6), (0.13, y[0] + 1.4), (0.2, y[0] + 1.6), (0.14, y[0] + 1.95), (0.19, y[0] + 2.35),
                                   (0.07, y[0] + 2.5), (0.12, y[0] + 2.65), (0.03, y[0] + 2.85)], 6, CHALK)
            # Scalloped parapet, one swag per bay.
            if p.lod < 2:
                p.box(f, u, v, top + 0.6, top + 1.1, -0.4, 0.1, ROSE, "u", PLUM)
                for a, b in cells(u, v, max(1, round((v - u) / 2.2)), 1.7):
                    m = (a + b) / 2
                    gable(p, f, top + 1.1, [(m - 0.85 * math.cos(math.pi * i / 5), top + 1.1 + 0.55 * math.sin(math.pi * i / 5)) for i in range(6)],
                          0.4, PLUM, PLUM, 0.05)
                p.box(f, u - 0.0, u + 0.4, top + 0.6, top + 2.0, -0.4, 0.2, PLUM, "u")
            u = v
        for v, h, o in ((y[0] - 0.3, 0.35, 0.3), (y[1] - 0.15, 0.25, 0.2), (y[3] - 0.2, 0.35, 0.3), (top - 0.1, 0.7, 0.65)):
            ledge(p, f, 0, L, v, h, o, PLUM)
        ledge(p, f, 0, L, y[2] - 0.1, 0.18, 0.12, ROSE)
        corbels(p, f, 0.2, L - 0.2, top - 0.45, 0.55, 0.2, 0.4, 0.4, SHELL)
        quad(p, f, 0, L, y[0] - 0.3, y[0], PLUM)
        return f, L

    f, L = run(front, [(4.6, 2, (1, 2), True), (4.4, 2, (), False), (3.4, 1, (1, 2), True), (4.4, 2, (), False), (3.8, 1, (0, 1, 2), True),
                       (4.4, 2, (), False), (3.4, 1, (1, 2), True), (4.4, 2, (), False), (5.0, 2, (1, 2), True)])
    n = 11
    signs = {1: "TARAS", 3: "BEAUTY", 8: "САЛОН", 10: "ЮВЕЛІР"}
    for i in range(n):
        a, b = L * i / n, L * (i + 1) / n
        portal(p, f, a, b, y[0] - 0.3, 1.25, 2.55, PLUM, ROSE, rise=0.7, leaf=BROWN if i == 5 else None, sill=0 if i in (3, 8, 10) else 0.45, width=0.3)
        if i in signs:
            words(p, signs[i], f, (a + b) / 2, y[0] - 0.95, 0.32, LIT)
    # Winged figure on a pedestal over the middle bay.
    c = L * (4.6 + 4.4 + 3.4 + 4.4 + 1.9) / 37.8
    if p.lod < 2:
        p.box(f, c - 1.3, c + 1.3, top + 0.6, top + 2.2, -0.6, 0.25, PLUM, "u")
        p.lathe(*f.plan(c, -0.1), [(0.45, top + 2.2), (0.35, top + 2.6), (0.42, top + 3.2), (0.16, top + 3.6), (0.24, top + 3.85), (0, top + 4.15)], 8, DOME)
        for s in (-1, 1):
            wing = [f(c + s * 0.2, top + 2.8, -0.1), f(c + s * 1.9, top + 3.0, -0.2), f(c + s * 1.5, top + 4.0, -0.2), f(c + s * 0.3, top + 3.4, -0.1)]
            p.face(wing, DOME), p.face(wing[::-1], DOME)
    g, M = run(side, [(4.4, 2, (1,), True), (5.8, 3, (), False), (3.2, 1, (0, 1, 2), True), (5.8, 3, (), False), (4.4, 2, (1, 2), True)])
    street(p, g, y[0] - 0.3, PLUM, [(M * i / 6, M * (i + 1) / 6, "shop", dict(fascia=None, door=i in (1, 4))) for i in range(6)])
    if p.lod < 2:
        # Steel and glass canopy over the restaurant entrance on the side street.
        q = max(ground(*g.plan(4, 2)), ground(*g.plan(24, 2))) + 3.3
        for sgn in (1, -1):
            sheet = [g(3, q, 3.2), g(26, q, 3.2), g(26, q + 0.8, 0.05), g(3, q + 0.8, 0.05)]
            p.face(sheet if sgn > 0 else sheet[::-1], GLASS_PANE)
        for i in range(8 if p.lod == 0 else 0):
            u = 3 + 23 * i / 7
            p.beam(g(u, q + 0.05, 3.2), g(u, q + 0.85, 0.05), 0.1, METAL)
            if i % 2 == 0:
                x, z = g.plan(u, 3.1)
                p.beam((x, ground(x, z) - 0.2, z), (x, q, z), 0.1, METAL)
        p.box(g, 2.9, 26.1, q - 0.15, q + 0.02, 3.1, 3.25, METAL)
    # Chamfered corner tower: one more storey, bracketed cornice, glazed mansard.
    h = Frame(*nose)
    N, m = h.length, h.length / 2
    street(p, h, y[0] - 0.3, PLUM, [(0, N, "door", dict(width=1.8, height=3.2, leaf=BROWN, frame=ROSE))])
    quad(p, h, 0, N, y[0] - 0.3, y[0], PLUM)
    facade(p, h, 0, N, floors(at([m], 1.5), pairs([m], 1.3, 0.9)), ROSE, SHELL, SHELL)
    for j in (1, 2):
        balcony(p, h, m, 3.0, y[j] + 0.1, BLACK, PLUM, 1.1)
    for v, k, o in ((y[0] - 0.3, 0.35, 0.3), (y[1] - 0.15, 0.25, 0.2), (y[3] - 0.2, 0.35, 0.3), (top - 0.1, 0.7, 0.65)):
        ledge(p, h, 0, N, v, k, o, PLUM)
    a, b = Frame(*front).plan(4.6), Frame(*side).plan(Frame(*side).length - 4.6)
    q0, q1 = Frame(*front).plan(4.6, -5.4), Frame(*side).plan(Frame(*side).length - 4.6, -5.4)
    tower = [b, nose[0], nose[1], a, lerp(q0, q1, 0.5)]
    crown = top + 3.6
    for e in edges(tower):
        r = Frame(*e)
        k = max(1, round(r.length / 2.3))
        facade(p, r, 0, r.length, [(top + 0.6, crown, cells(0.2, r.length - 0.2, k, 1.0), top + 1.3, crown - 0.6, "arch")], ROSE, SHELL)
        ledge(p, r, -0.3, r.length + 0.3, crown - 0.1, 0.6, 0.6, PLUM)
    slope_roof(p, tower, crown + 0.5, 1.5, 2.9, DOME)
    cap = offset(tower, -1.5)
    x, z = (sum(q[i] for q in cap) / 5 for i in (0, 1))
    p.lathe(x, z, [(1.5, crown + 3.4), (1.2, crown + 3.9), (0.4, crown + 4.2), (0.12, crown + 4.6), (0.05, crown + 7.2), (0, crown + 7.3)], 8, DOME)
    if p.lod < 2:
        for e in (nose, (nose[1], a), (b, nose[0])):
            r = Frame(*e)
            o = [r(r.length / 2 + 0.75 * math.cos(math.pi * i / 4), crown + 1.7 + 0.75 * math.sin(math.pi * i / 4), -0.45 - 0.0 * i) for i in range(8)]
            p.face(o, GLASS_PANE)
            p.box(r, r.length / 2 - 1.1, r.length / 2 + 1.1, crown + 0.5, crown + 2.9, -1.6, -0.5, SHELL, "u")
    backs(p, ring, (front, side, nose), top + 0.6, ROSE, D + 5.4, 3.8, [(-458, 578)], height=2.0)
    deck(p, ring, top + 0.6, ROOF, None, 1.4, 3.0)


def ring_17():
    return tidy(plan(45593458))


def house_17(p):
    """Four storeys, five paired bays: lemon panels in white rustication, segmental attic in the middle."""
    ring, D = ring_17(), 65.2
    front = seg(ring, -472, 578)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.4, 3.95
    top = y + 3 * pitch
    cuts = [0, 4.7, 9.1, 13.8, 18.2, L]
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        cols = pairs([(a + b) / 2], 1.75, 1.15)
        crown = "arch" if i % 2 == 0 else "flat"
        facade(p, f, a, b, storeys(y, pitch, 3, cols, 0.75, 2.15, ["flat", "ledge", crown]), LEMON if i % 2 == 0 else CHALK, WHITE, WHITE)
        aprons(p, f, cols, y + pitch + 0.08, y + pitch + 0.62, WHITE)
        aprons(p, f, cols, y + 2 * pitch + 0.08, y + 2 * pitch + 0.62, WHITE)
        for u in (a + 0.32, b - 0.32):
            quoins(p, f, u - 0.3, u + 0.3, y, top - 0.2, WHITE, 0.55, 0.14)
        if i in (0, 4):
            for k in (1, 2):
                balcony(p, f, (a + b) / 2, 3.9, y + pitch * k + 0.1, BLACK, WHITE, 1.1)
            p.box(f, a, b, top + 0.6, top + 1.7, -0.5, 0.1, LEMON, "u", WHITE)
            p.box(f, a + 0.9, b - 0.9, top + 1.7, top + 2.2, -0.5, 0.1, WHITE, "u")
    c = L / 2
    p.box(f, c - 2.35, c + 2.35, top + 0.6, top + 2.1, -0.5, 0.12, LEMON, "u", WHITE)
    if p.lod < 2:
        gable(p, f, top + 2.1, [(c - 1.9 * math.cos(math.pi * i / 8), top + 2.1 + 0.95 * math.sin(math.pi * i / 8)) for i in range(9)], 0.5, WHITE, METAL, 0.12)
        for a, b in cells(c - 1.6, c + 1.6, 4, 0.4):
            pane(p, f, a, b, top + 1.0, top + 1.75, 0.15)
    for v, h, o in ((y - 0.25, 0.3, 0.25), (y + pitch - 0.1, 0.25, 0.18), (y + 2 * pitch - 0.1, 0.25, 0.18), (top - 0.1, 0.7, 0.65)):
        ledge(p, f, 0, L, v, h, o, WHITE)
    corbels(p, f, 0.2, L - 0.2, top - 0.45, 0.5, 0.2, 0.38, 0.4, WHITE)
    board(p, f, 0.6, 4.1, y + pitch + 0.2, y + pitch + 1.1, RED, "НОТАРІУС", 0.5, WHITE, 1.12, 0.06)
    street(p, f, y - 0.25, STONE, [
        (0, 4.7, "shop", dict(sign="iCare", fascia=BLACK, ink=WHITE, door=True)), (4.7, 9.1, "shop", dict(sign="СВІТ ОПТИКИ", fascia=ASH, size=0.4)),
        (9.1, 12.0, "shop", dict(fascia=BLACK)), (12.0, 14.4, "door", dict(leaf=BROWN, width=1.6)),
        (14.4, 18.2, "door", dict(leaf=BROWN, width=2.9, height=3.3, frame=STONE)),
        (18.2, L, "shop", dict(sign="АПТЕКА", fascia=RED, ink=WHITE, size=0.55, door=True))])
    quad(p, f, 0, L, y - 0.25, y, LEMON)
    backs(p, ring, (front,), top + 0.6, LEMON, D + 5.2, pitch, [(-458, 578), (-477, 591.5)], height=2.0)
    deck(p, ring, top + 0.6, METAL, None, 1.8, 4.0)
    if p.lod < 2:
        for u in (6.9, 16.0):
            p.box(f, u - 0.8, u + 0.8, top + 0.6, top + 2.0, -2.6, -0.7, METAL, "u")
            pane(p, f, u - 0.55, u + 0.55, top + 0.9, top + 1.8, -0.66)
    pipes(p, f, (4.7, 18.2), y, top)


def ring_19():
    return tidy(plan(43100997))


PORCH = (13.2, 28.7, 4.2)


def cinema(p):
    """Cinema "Kyiv", 1952: two-storey Ionic loggia under a carved pediment between rusticated pylons."""
    ring, D = ring_19(), 65.3
    front = seg(ring, -498, 598)
    f = Frame(*front)
    L = f.length
    u0, u1, deep = PORCH
    b0, b1 = 7.4, L - 6.9
    wing, eave = D + 10.6, D + 13.2
    c = (u0 + u1) / 2
    apex = eave + 5.6

    def joints(a, b, y0, y1, w=0.0):
        if p.lod == 0:
            for i in range(1, round((y1 - y0) / 0.62)):
                v = y0 + 0.62 * i
                p.box(f, a, b, v, v + 0.05, w, w + 0.045, TUFF, "blr")

    # Side wings, a storey and a half with an iron balustrade.
    for a, b in ((0, b0), (b1, L)):
        axes = cells(a + 0.8, b - 0.8, 3, 1.0)
        facade(p, f, a, b, [(D + 4.2, D + 8.0, pairs([(a + b) / 2], 1.35, 1.1), D + 4.9, D + 6.7, "pediment"),
                            (D + 8.0, wing, axes, D + 8.4, D + 9.7, None)], STONE, STONE, STONE)
        joints(a, b, D + 4.2, wing)
        ledge(p, f, a, b, wing - 0.1, 0.45, 0.45, STONE)
        if p.lod == 0:
            for x in range(int(a * 2) + 1, int(b * 2)):
                p.box(f, x / 2, x / 2 + 0.05, wing + 0.35, wing + 1.35, 0.1, 0.15, BLACK, "btu")
        if p.lod < 2:
            p.box(f, a, b, wing + 1.35, wing + 1.45, 0.05, 0.2, BLACK)
    street(p, f, D + 4.2, STONE, [(0, b0, "shop", dict(sign="КАСИ", fascia=BROWN, door=True)),
                                  (b1, L, "shop", dict(mat=BLACK, fascia=BLACK, sign="apelsin", size=0.7, ink=YELLOW, door=True))])
    if p.lod < 2:
        disc = [f((b1 + L) / 2 + 0.75 * math.cos(math.pi * i / 6), D + 5.6 + 0.75 * math.sin(math.pi * i / 6), 0.3) for i in range(12)]
        p.face(disc, YELLOW)
        words(p, "a", f, (b1 + L) / 2, D + 5.35, 0.7, BLACK, 0.34)
    # Pylons and entablature stand half a metre proud of the wings.
    w = 0.5
    base = lowest(f.plan(b0), f.plan(b1))
    for a, b in ((b0, u0), (u1, b1)):
        quad(p, f, a, b, base, eave, STONE, w)
        joints(a, b, D + 1.4, eave - 1.6, w)
        p.box(f, a, b, base, D + 1.2, w, w + 0.12, GRANITE, "bu")
        side = "ЧЕРВОНИЙ ЗАЛ" if a == b0 else "СИНІЙ ЗАЛ"
        m = (a + b) / 2
        board(p, f, m - 1.7, m + 1.7, D + 4.9, D + 5.6, RED if a == b0 else BLUE, side, 0.3, WHITE, w)
        board(p, f, m - 1.3, m + 1.3, D + 1.8, D + 4.8, WHITE, None, w=w)
        if p.lod < 2:
            quad(p, f, m - 1.15, m + 1.15, D + 1.95, D + 4.65, "landmark_screen", w + 0.18)
    for a, s in ((b0, 1), (b1, -1)):
        ring_side = [f(a, base, 0), f(a, base, w), f(a, eave, w), f(a, eave, 0)]
        p.face(ring_side if s > 0 else ring_side[::-1], STONE)
        flank = [f(a, wing, -8), f(a, wing, 0), f(a, eave, 0), f(a, eave, -8)]
        p.face(flank if s > 0 else flank[::-1], STONE)
    beam = eave - 2.0
    quad(p, f, u0, u1, beam, eave, STONE, w)
    words(p, "КІНОТЕАТР „КИЇВ“", f, c, eave - 1.45, 0.95, BROWN, w + 0.05)
    # Loggia: floor, coffered ceiling, three arched doors under tall bronze windows.
    floor = max(ground(*f.plan(u, 0.6)) for u in (u0, c, u1)) + 0.12
    p.face([f(u0, floor, w), f(u1, floor, w), f(u1, floor, -deep), f(u0, floor, -deep)], GRANITE)
    quad(p, f, u0, u1, base, floor, GRANITE, w)
    p.face([f(u0, beam, -deep), f(u1, beam, -deep), f(u1, beam, w), f(u0, beam, w)], STONE)
    for a, s in ((u0, 1), (u1, -1)):
        jamb = [f(a, floor, w), f(a, floor, -deep), f(a, beam, -deep), f(a, beam, w)]
        p.face(jamb if s > 0 else jamb[::-1], STONE)
    back = Frame(f.plan(u0, -deep), f.plan(u1, -deep))
    W = back.length
    for i in range(3):
        a, b = W * i / 3, W * (i + 1) / 3
        m = (a + b) / 2
        bow(p, back, a, b, floor, D + 4.6, m - 1.1, m + 1.1, floor, D + 2.5, 1.1, STONE, 0.4, GLASS_PANE, panes=2)
        p.openings(back, a, b, D + 4.6, beam, [(m - 1.6, m + 1.6)], [(D + 5.0, beam - 0.5)], STONE, 0.35, GLASS_PANE, BROWN)
        if p.lod == 0:
            hood(p, back, m - 1.1, m + 1.1, D + 2.5, 1.1, BROWN, 0.2, 0.12)
            for k in range(1, 4):
                p.box(back, m - 1.6 + 0.8 * k - 0.05, m - 1.6 + 0.8 * k + 0.05, D + 5.0, beam - 0.5, -0.35, -0.22, BROWN, "btu")
            for v in (D + 6.4, D + 8.2):
                p.box(back, m - 1.6, m + 1.6, v, v + 0.1, -0.35, -0.22, BROWN, "blr")
            p.box(back, m - 0.04, m + 0.04, floor, D + 2.5, -0.4, -0.3, BROWN, "btu")
    if p.lod < 2:
        for i in range(3):
            pane(p, back, W * (i + 0.5) / 3 - 0.8, W * (i + 0.5) / 3 + 0.8, beam - 0.45, beam - 0.25, 0.4, 1, LIT)
    # Square Ionic piers: two free, two against the pylons.
    for i, u in enumerate((u0 + 0.55, u0 + 5.3, u1 - 5.3, u1 - 0.55)):
        r = 0.62
        p.box(f, u - r, u + r, floor, beam, w - 1.35, w - 0.05, STONE, "tu")
        if p.lod < 2:
            p.box(f, u - r - 0.15, u + r + 0.15, floor, floor + 0.5, w - 1.5, w + 0.08, STONE, "u")
            p.box(f, u - r - 0.3, u + r + 0.3, beam - 0.35, beam, w - 1.6, w + 0.12, STONE)
        if p.lod == 0:
            for s in (-1, 1):
                x = u + s * (r + 0.12)
                p.face([f(x + 0.34 * math.cos(math.pi * k / 5), beam - 0.62 + 0.34 * math.sin(math.pi * k / 5), w + 0.1) for k in range(10)], TUFF)
                p.box(f, x - 0.25, x + 0.25, beam - 0.9, beam - 0.35, w - 1.4, w + 0.06, STONE)
    # Pediment with a raised star and scrolls.
    ledge(p, Frame(f.plan(0, w), f.plan(L, w)), b0 - 0.5, b1 + 0.5, eave - 0.1, 0.5, 0.7, STONE)
    gable(p, f, eave + 0.4, [(b0 - 0.4, eave + 0.4), (c, apex), (b1 + 0.4, eave + 0.4)], 1.2, TUFF, METAL, w)
    if p.lod < 2:
        for s in (-1, 1):
            lo, hi = (c + s * (b1 - b0) / 2 + s * 0.6, eave + 0.35), (c, apex + 0.1)
            strip = [f(*lo, w + 0.7), f(*hi, w + 0.7), f(hi[0], hi[1] + 0.55, w + 0.7), f(lo[0], lo[1] + 0.55, w + 0.7)]
            lid = [f(lo[0], lo[1] + 0.55, w + 0.7), f(hi[0], hi[1] + 0.55, w + 0.7), f(hi[0], hi[1] + 0.55, w - 1.2), f(lo[0], lo[1] + 0.55, w - 1.2)]
            under = [f(*hi, w + 0.7), f(*lo, w + 0.7), f(*lo, w), f(*hi, w)]
            for face, mat in ((strip, STONE), (lid, METAL), (under, STONE)):
                p.face(face if s < 0 else face[::-1], mat)
    if p.lod == 0:
        star = [f(c + r * math.sin(math.pi * i / 5), eave + 2.6 + r * math.cos(math.pi * i / 5), w + 0.12) for i in range(10) for r in [1.0 if i % 2 == 0 else 0.42]]
        p.face(star[::-1], STONE)
        for s in (-1, 1):
            for k, (d, r, h) in enumerate(((1.8, 0.62, 1.9), (3.3, 0.7, 1.55), (4.9, 0.6, 1.25), (6.4, 0.5, 1.0), (7.9, 0.38, 0.8), (9.3, 0.26, 0.62))):
                ring8 = [(c + s * d + r * math.cos(t), eave + 0.45 + h + r * math.sin(t)) for t in [math.pi * i / 5 for i in range(10)]]
                inner = [(c + s * d + 0.45 * r * math.cos(t), eave + 0.45 + h + 0.45 * r * math.sin(t)) for t in [math.pi * i / 5 for i in range(10)]]
                for i in range(10):
                    j = (i + 1) % 10
                    p.face([f(*ring8[i], w + 0.1), f(*ring8[j], w + 0.1), f(*inner[j], w + 0.1), f(*inner[i], w + 0.1)], STONE)
    # Roof: the pitched hall behind the pediment.
    hall = Frame(f.plan(b0, -0.7), f.plan(b1, -0.7))
    H, back_w = hall.length, -34.0
    mid = H / 2
    for s in (-1, 1):
        lo = 0 if s < 0 else H
        slope = [hall(lo, eave + 0.3, 0), hall(mid, apex - 0.4, 0), hall(mid, apex - 0.4, back_w), hall(lo, eave + 0.3, back_w)]
        p.face(slope if s < 0 else slope[::-1], METAL)
        flank = [hall(lo, wing, back_w), hall(lo, wing, 0), hall(lo, eave + 0.3, 0), hall(lo, eave + 0.3, back_w)]
        p.face(flank if s < 0 else flank[::-1], STONE)
    p.face([hall(H, wing, back_w), hall(0, wing, back_w), hall(0, eave + 0.3, back_w), hall(mid, apex - 0.4, back_w), hall(H, eave + 0.3, back_w)], STONE)
    backs(p, ring, (front,), wing, STONE, D + 4.5, 4.5, [(-462, 607), (-497, 634)], height=2.0)
    p.cap(ring, wing, ROOF)


def ring_21():
    return tidy(plan(45593454))


def house_21(p):
    """White stucco with arched floors and a yellow central risalit under a ribbed zinc dome."""
    ring, D = ring_21(), 64.1
    front = seg(ring, -523, 616)
    f = Frame(*front)
    L, c = f.length, f.length / 2
    y = [D + 4.4, D + 8.1, D + 12.1, D + 15.8]
    top = y[3]
    outer, inner = [2.45, L - 2.45], [6.5, L - 6.5]
    cols = pairs(outer, 1.8, 1.15) + pairs(inner, 1.8, 1.05)
    cols.sort()
    lo, hi = c - 2.1, c + 2.1
    for u0, u1 in ((0, lo), (hi, L)):
        facade(p, f, u0, u1, [(y[0], y[1], cols, y[0] + 0.7, y[0] + 2.85, "flat"), (y[1], y[2], cols, y[1] + 0.7, y[2] - 0.7, "arch"),
                              (y[2], y[3], cols, y[2] + 0.7, y[3] - 0.75, "arch")], CHALK, WHITE, WHITE)
    centre = at([c], 1.9)
    facade(p, f, lo, hi, [(y[0], y[1], centre, y[0] + 0.5, y[1] - 0.7, "flat"), (y[1], y[2], at([c], 2.2), y[1] + 0.6, y[2] - 0.35, "arch"),
                          (y[2], y[3] + 1.0, at([c], 1.4), y[2] + 0.8, y[3] - 0.2, "arch")], LEMON, WHITE, WHITE)
    if p.lod == 0:
        for j, h in ((0, 2.5), (1, 2.6), (2, 1.9)):
            for u in (-0.42, 0.42):
                p.box(f, c + u - 0.05, c + u + 0.05, y[j] + 0.6, y[j] + 0.6 + h, -0.28, -0.15, CRIMSON, "btu")
            for v in (0.75, 1.5):
                p.box(f, c - 0.75, c + 0.75, y[j] + 0.6 + v, y[j] + 0.68 + v, -0.28, -0.15, CRIMSON, "blr")
    posts = [0.3, 4.55, lo - 0.25, hi + 0.25, L - 4.55, L - 0.3]
    for j in range(3):
        pilasters(p, f, [*posts, 6.5, L - 6.5], 0.42, y[j] + 0.35, y[j + 1] - 0.25, 0.2, WHITE)
        aprons(p, f, cols, y[j] + 0.1, y[j] + 0.55, WHITE)
        ledge(p, f, 0, L, y[j] - 0.2, 0.3, 0.26, WHITE)
        for u in outer:
            balcony(p, f, u, 4.0, y[j] + 0.12, BLACK, WHITE, 1.1)
    keystones(p, f, cols, y[2] - 0.62, WHITE)
    for u0, u1 in ((0, lo), (hi, L)):
        ledge(p, f, u0, u1, top - 0.1, 0.7, 0.65, WHITE)
        corbels(p, f, u0 + 0.1, u1 - 0.1, top - 0.45, 0.5, 0.2, 0.38, 0.4, WHITE)
    crown = top + 1.0
    p.box(f, lo - 0.1, hi + 0.1, crown, crown + 0.5, -3.6, 0.5, WHITE, "u")
    p.box(f, lo, hi, top, crown, -3.5, -0.02, LEMON, "ut")
    gable(p, f, crown + 0.5, [(lo - 0.1, crown + 0.5), (c, crown + 1.5), (hi + 0.1, crown + 0.5)], 0.6, WHITE, METAL, 0.45)
    x, z = f.plan(c, -1.8)
    n, t = [12, 8, 6][p.lod], crown + 0.5
    p.lathe(x, z, [(1.95, t), (1.95, t + 0.7), (1.85, t + 1.4), (1.4, t + 2.1), (0.7, t + 2.5), (0.45, t + 2.6), (0.45, t + 3.2), (0.6, t + 3.3),
                   (0.15, t + 3.8), (0, t + 4.7)], n, METAL)
    portal(p, f, lo, hi, y[0] - 0.2, 1.0, 2.5, CHALK, WHITE, leaf=BROWN, width=0.3)
    street(p, f, y[0] - 0.2, BROWN, [
        (0, 4.4, "shop", dict(fascia=BLACK, door=True)), (4.4, lo, "shop", dict(fascia=BLACK, sign="РЕСТОРАН", size=0.42)),
        (hi, L - 4.6, "shop", dict(fascia=BLACK, sign="WOG CAFE", size=0.5, ink=YELLOW, door=True)), (L - 4.6, L, "shop", dict(fascia=BLACK, sign="БАРБЕРШОП", size=0.36))])
    quad(p, f, 0, lo, y[0] - 0.2, y[0], CHALK), quad(p, f, hi, L, y[0] - 0.2, y[0], CHALK), quad(p, f, lo, hi, y[0] - 0.2, y[0], CHALK)
    backs(p, ring, (front,), top + 0.6, CHALK, D + 5.1, 3.9, [(-509, 618), (-526, 631)], height=2.0)
    deck(p, ring, top + 0.6, METAL, None, 1.6, 4.0)


# ------------------------------------------------------------- 23 and 25


def ring_23():
    return tidy(plan(45592385))


def house_23(p):
    """Long terracotta apartment row: balcony bays with arched pairs alternate with medallion bays."""
    ring, D = ring_23(), 64.1
    front = seg(ring, -558, 643)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.5, 3.75
    top, n = y + 3 * pitch, 15
    unit = L / n
    pick = [i for i in range(n) if i % 2 == 0]
    for i in range(n):
        a, b = unit * i, unit * (i + 1)
        c = (a + b) / 2
        proud = i in pick
        cols = pairs([c], 1.62, 1.08)
        facade(p, f, a, b, storeys(y, pitch, 3, cols, 0.7, 2.1, ["flat", "flat", "arch" if proud else "flat"]), CORAL, SHELL, SHELL)
        if proud:
            for k in ((1, 2) if i % 4 else (0, 1, 2)):
                balcony(p, f, c, 3.4, y + pitch * k + 0.1, BLACK, SHELL, 1.05)
        elif p.lod == 0:
            p.lathe(*f.plan(c, 0.03), [(0.02, y + 2 * pitch - 0.42), (0.45, y + 2 * pitch), (0.02, y + 2 * pitch + 0.42)], 8, SHELL)
            balusters(p, f, c - 1.5, c + 1.5, y + 0.05, 0.6, SHELL, 0.12, 0.35, 3.0)
    edges_u = [0.3, *[unit * i + s for i in range(1, n) for s in (-0.28, 0.28)], L - 0.3]
    pilasters(p, f, edges_u, 0.36, y + 0.1, top - 0.1, 0.16, SHELL)
    for v, h, o in ((y - 0.25, 0.3, 0.28), (y + pitch - 0.12, 0.2, 0.12), (top - 0.1, 0.6, 0.75)):
        ledge(p, f, 0, L, v, h, o, SHELL)
    corbels(p, f, 0.2, L - 0.2, top - 0.4, 0.9, 0.2, 0.32, 0.45, SHELL)
    quad(p, f, 0, L, y - 0.25, y, CORAL)
    yellow = dict(fascia=YELLOW, mat=STONE)
    names = [dict(sign="КАВА", door=True), dict(fascia=BLACK, sign="ДЗЕРКАЛО"), yellow, dict(yellow, sign="PIRAEUS BANK", ink=BLACK, door=True), yellow,
             dict(yellow, sign="PIRAEUS BANK", ink=BLACK), dict(yellow, door=True), dict(fascia=BROWN, sign="РІШЕЛЬЄ", door=True), dict(fascia=BLACK, sign="СЕЙФ"),
             dict(fascia=RED, sign="ЦИТРУС", ink=WHITE, size=0.6, door=True), dict(fascia=RED), dict(fascia=RED, sign="ЦИТРУС", ink=WHITE, size=0.6),
             dict(fascia=BLUE, sign="ОПТИКА", ink=WHITE, door=True), dict(sign="КВІТИ"), dict(fascia=BLACK, sign="ВИНО", door=True)]
    street(p, f, y - 0.25, STONE, [(unit * i, unit * (i + 1), "shop", o) for i, o in enumerate(names)])
    conditioners(p, f, [(unit * i + 0.75, y + pitch * k + 0.5) for i, k in ((1, 1), (3, 2), (5, 0), (7, 2), (9, 1), (11, 0), (13, 2))])
    backs(p, ring, (front,), top + 0.5, BRICK, D + 5.2, pitch, [(-579.6, 671), (-526, 631)], height=2.0)
    slope_roof(p, ring, top + 0.5, 4.5, 2.4, TILE)
    for a, b in ((0.18, 0.36), (0.42, 0.6)):
        roof_frame(p, f, L * a, L * b, top + 1.6, 4.0, -3.0, METAL)
    chimneys(p, f, [(3, 4), (L * 0.39, 5), (L * 0.66, 5), (L - 3, 4)], top + 2.4, BRICK)
    pipes(p, f, [unit * i for i in (3, 7, 11)], y, top)


def ring_25():
    return tidy(plan(45592387))


def house_25(p):
    """Crescent in three facets: two floors of engaged columns, stone balconies and a stepped attic."""
    ring, D = ring_25(), 65.0
    fronts = [seg(ring, -592, 669), seg(ring, -603.7, 681.6), seg(ring, -611.7, 696.6)]
    y = [D + 4.6, D + 8.5, D + 12.3, D + 15.8, D + 19.0]
    top = y[4]
    for k, e in enumerate(fronts):
        f = Frame(*e)
        L = f.length
        n = 5
        s0, s1 = (0.5, L - 0.5) if k != 1 else (1.3, L - 1.3)
        cols, small = cells(s0, s1, n, 1.55), cells(s0, s1, n, 1.2)
        facade(p, f, 0, L, [(y[0], y[1], cols, y[0] + 0.25, y[0] + 2.9, None), (y[1], y[2], cols, y[1] + 0.35, y[2] - 0.55, "arch"),
                            (y[2], y[3], small, y[2] + 0.75, y[2] + 2.75, "ledge"), (y[3], y[4], small, y[3] + 0.75, y[3] + 2.3, "flat")], CREAM, CHALK, CHALK)
        mids = [s0 + 0.05, *[(a[1] + b[0]) / 2 for a, b in zip(cols, cols[1:])], s1 - 0.05]
        for u in mids:
            x, z = f.plan(u, 0.28)
            column(p, x, z, y[0] + 0.15, y[2] - 0.5, 0.34, CHALK, n=8)
        for i, (a, b) in enumerate(cols):
            u = (a + b) / 2
            if p.lod < 2:
                p.box(f, a - 0.15, b + 0.15, y[1] - 0.1, y[1] + 0.12, 0, 0.8, CHALK, "b")
                balusters(p, f, a - 0.15, b + 0.15, y[1] + 0.12, 0.85, CHALK, 0.8, 0.36, 2.2)
            if (i + k) % 2 == 1:
                for v in (y[2], y[3]) if i != 2 else (y[3],):
                    if p.lod < 2:
                        p.box(f, u - 1.1, u + 1.1, v + 0.05, v + 0.25, 0, 0.85, CHALK, "b")
                        balusters(p, f, u - 1.1, u + 1.1, v + 0.25, 0.8, CHALK, 0.85, 0.36, 2.2)
        # Iron gallery all along the shop floor.
        p.box(f, -0.1, L + 0.1, y[0] - 0.3, y[0] - 0.05, 0, 1.35, CHALK, "b")
        balcony(p, f, L / 2, L, y[0] - 0.05, BLACK, CHALK, 1.35)
        ledge(p, f, -0.1, L + 0.1, y[2] - 0.5, 0.6, 0.55, CHALK)
        ledge(p, f, -0.2, L + 0.2, top - 0.1, 0.8, 0.9, CHALK)
        corbels(p, f, 0.2, L - 0.2, top - 0.35, 0.8, 0.2, 0.28, 0.5, CHALK)
        for u in (0.35, L - 0.35):
            quoins(p, f, u - 0.35, u + 0.35, y[2] + 0.2, top - 0.2, CHALK, 0.6, 0.1)
        names = [["LADY", None, "КАВ'ЯРНЯ", None], ["first", None, "Max Mara", None], ["MaxMara", None, "ТЕХНІКА", None]][k]
        bays = [(L * i / 4, L * (i + 1) / 4, "shop", dict(sign=s, fascia=BLACK if s else None, ink=WHITE, door=i % 2 == 0, size=0.5)) for i, s in enumerate(names)]
        if k == 2:
            bays[3] = (*bays[3][:2], "door", dict(leaf=BLACK, width=3.2, height=3.4, frame=STONE))
        street(p, f, y[0] - 0.3, STONE, bays)
        quad(p, f, 0, L, y[0] - 0.3, y[0], CREAM)
        for u in (5.4,) if k else (L - 5.0,):
            pipes(p, f, (u,), y[2], top)
        p.box(f, 0, L, top + 0.7, top + 1.4, -0.5, 0, CREAM, "u")
    f = Frame(*fronts[1])
    L = f.length
    p.box(f, 0.4, L - 0.4, top + 1.4, top + 2.8, -4.0, -0.05, CREAM, "u")
    p.box(f, 3.4, L - 3.4, top + 2.8, top + 4.4, -4.0, -0.2, CREAM, "u")
    for k, (a, b) in ((0, (0.3, 4.2)), (2, (12.8, 17.2))):
        p.box(Frame(*fronts[k]), a, b, top + 1.4, top + 2.5, -3.0, -0.05, CREAM, "u")
    backs(p, ring, fronts, top, CREAM, D + 5.4, 3.7, [(-579.6, 671), (-605, 705)], height=2.0)
    p.cap(ring, top + 0.7, ROOF)


# ------------------------------------------------ the square: 20, 22, 45/2


def ring_20():
    return tidy(plan(30997914))


def house_20(p):
    """Tawny brick over rock-faced arches; stone-balustered balconies below, iron ones above."""
    ring, D = ring_20(), 67.1
    front = seg(ring, -544.5, 584.7)
    f = Frame(*front)
    L, y, pitch = f.length, D + 5.2, 3.45
    axes = [1.7 + 3.15 * i for i in range(7)]
    cols = at(axes, 1.45)
    top = y + 5 * pitch
    facade(p, f, 0, L, storeys(y, pitch, 5, cols, 0.8, 1.85, None), HAZEL, None, CHALK)
    for i in (1, 3, 5):
        v = y + pitch
        if p.lod < 2:
            p.box(f, axes[i] - 1.5, axes[i] + 1.5, v - 0.1, v + 0.15, 0, 1.1, CHALK, "b")
            balusters(p, f, axes[i] - 1.5, axes[i] + 1.5, v + 0.15, 0.95, CHALK, 1.1, 0.4, 3.0)
        if p.lod == 0:
            for s in (-1.1, 1.1):
                p.box(f, axes[i] + s - 0.16, axes[i] + s + 0.16, v - 1.0, v - 0.1, 0, 0.8, CHALK, "bt")
        for k in (2, 3, 4):
            balcony(p, f, axes[i], 2.4, y + pitch * k + 0.1, BLACK, CHALK, 0.95)
    ledge(p, f, 0, L, y + 4 * pitch - 0.1, 0.25, 0.2, CHALK)
    ledge(p, f, 0, L, top - 0.1, 0.35, 0.3, CHALK)
    corbels(p, f, 0.2, L - 0.2, top + 0.25, 0.62, 0.26, 0.55, 0.95, CHALK)
    p.box(f, 0, L, top + 0.8, top + 1.15, 0, 1.25, CHALK, "b")
    quad(p, f, 0, L, top, top + 0.85, CHALK)
    cuts = [0, 5.6, 11.2, 16.7, L]
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        portal(p, f, a, b, y, 1.75, 2.4, BASALT, BASALT, leaf=BROWN if i == 1 else None, width=0.75, out=0.32, sill=0 if i in (1, 2) else 0.35)
        m = (a + b) / 2
        for u0, u1 in ((a, m - 2.55), (m + 2.55, b)):
            g = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4)))
            rocks(p, f, u0 + 0.01, u1 - 0.01, g, y - 0.2, BASALT, 0.72, 1.0)
    ledge(p, f, 0, L, y - 0.15, 0.3, 0.3, CHALK)
    if p.lod < 2:
        g = Frame(f.plan(0.9, 0.15), f.plan(0.9, 1.05))
        for q, s in ((g, 1), (Frame(f.plan(0.86, 1.05), f.plan(0.86, 0.15)), -1)):
            quad(p, q, 0, 0.9, D + 6.0, D + 12.6, RED)
            for i, letter in enumerate("McDonald's"):
                words(p, letter, q, 0.45, D + 11.9 - 0.62 * i, 0.5, WHITE, 0.03)
    board(p, f, 11.9, 16.0, y - 1.05, y - 0.35, RED, "КАФЕ", 0.45, WHITE, 0.33, 0.1)
    conditioners(p, f, [(axes[i] + 1.2, y + pitch * k + 0.5) for i, k in ((0, 0), (2, 1), (4, 3), (6, 2), (0, 3), (4, 0))])
    backs(p, ring, (front,), top + 1.1, HAZEL, D + 6, pitch, [(-541, 570.6), (-559, 583.8)], height=1.8)
    slope_roof(p, ring, top + 1.1, 4.0, 2.0, ROOF)
    pipes(p, f, (0.14, L - 0.14), D + 1.5, top)


def ring_22():
    return tidy(plan(30997895))


def house_22(p):
    """Travertine block of the 1980s: overhanging panels with slot windows above a dark recessed arcade."""
    ring, D = ring_22(), 65.4
    fronts = [seg(ring, -593.6, 602.5), seg(ring, -582.3, 604.4), seg(ring, -573, 602.4), seg(ring, -559.8, 596)]
    lip, top = D + 5.2, D + 17.6
    for k, e in enumerate(fronts):
        f = Frame(*e)
        L = f.length
        w = 0.55
        # Panel tiers: joints read as thin shadows, slots run the full height.
        slots = {0: cells(1.0, L - 1.0, 5, 1.0), 1: [], 2: cells(1.0, L - 1.0, 4, 0.9), 3: cells(0.8, L - 0.8, 4, 0.9)}[k]
        p.openings(f, 0, L, lip, top, slots, [(lip + 1.4, top - 2.3)], CREAM, 0.35, GLASS_PANE, CREAM) if slots else quad(p, f, 0, L, lip, top, CREAM)
        for a, b in slots:
            hood(p, f, a - 0.6, b + 0.6, top - 2.0, 0.75, CHALK, 0.3, 0.28, True)
            if p.lod < 2:
                for s in (a - 0.42, b + 0.06):
                    p.box(f, s, s + 0.36, lip + 0.9, top - 2.0, 0, 0.4, CHALK, "b")
        if k == 0 and p.lod < 2:
            for i, ((a, b), (c, d)) in enumerate(zip(slots, slots[1:])):
                quad(p, f, b + 0.5, c - 0.5, lip + 1.6, top - 2.6, (BLACK, SPRUCE)[i % 2], 0.06)
                words(p, "RinDi", f, (b + c) / 2, lip + 2.0, 0.42, WHITE, 0.09)
        if p.lod == 0:
            for v in range(1, 9):
                q = lip + 1.35 * v
                for a, b in zip([0, *[s[1] + 0.45 for s in slots]], [*[s[0] - 0.45 for s in slots], L]):
                    p.box(f, a, b, q, q + 0.05, 0, 0.035, TUFF, "blr")
        p.box(f, -0.2, L + 0.2, lip - 0.35, lip + 0.35, 0, w, CREAM, "b")
        ledge(p, f, -0.1, L + 0.1, top - 0.1, 0.5, 0.45, CREAM)
        n = max(1, round(L / 4.8))
        names = {0: ["RinDi", None, "КАВА", None], 1: [None], 2: ["McDonald's", None, None], 3: ["LEVI'S", None, "ВЗУТТЯ"]}[k]
        street(p, f, lip - 0.3, BROWN, [(L * i / n, L * (i + 1) / n, "shop", dict(sign=names[i % len(names)], fascia=BROWN, door=i % 2 == 0, size=0.45, pier=0.6))
                                        for i in range(n)])
        for i in range(n + 1):
            u = min(max(L * i / n, 0.5), L - 0.5)
            g0 = ground(*f.plan(u, 0.4)) - 0.2
            if p.lod < 2:
                p.face([f(u - 0.45, g0, 0.5), f(u + 0.45, g0, 0.5), f(u + 0.28, lip - 0.35, 0.3), f(u - 0.28, lip - 0.35, 0.3)], PLUM)
                for s in (-1, 1):
                    side = [f(u + s * 0.45, g0, 0.5), f(u + s * 0.45, g0, 0), f(u + s * 0.28, lip - 0.35, 0), f(u + s * 0.28, lip - 0.35, 0.3)]
                    p.face(side if s > 0 else side[::-1], PLUM)
    inner = offset(ring, -2.6)
    p.cap(ring, top + 0.4, ROOF)
    p.prism(inner, top + 0.4, top + 3.2, CREAM, ROOF)
    f = Frame(*fronts[0])
    if p.lod < 2:
        p.box(f, 7.4, 17.4, top + 3.6, top + 6.8, -3.0, -2.7, WHITE)
        p.face([f(8.4, top + 4.0, -2.66), f(16.4, top + 4.0, -2.66), f(17.0, top + 6.4, -2.66), f(12.4, top + 5.9, -2.66), f(7.8, top + 6.4, -2.66)], RED)
        words(p, "LEVI'S", f, 12.4, top + 4.4, 1.35, WHITE, -2.6)
        for u in (8.4, 12.4, 16.4):
            p.beam(f(u, top + 3.0, -2.95), f(u, top + 3.7, -2.95), 0.16, METAL)
    backs(p, ring, fronts, top, CREAM, D + 6, 3.6, [(-562, 580), (-600.5, 592.5)], height=1.8)


def ring_45():
    return tidy(plan(30998074))


def house_45(p):
    """Straw-yellow stucco with ogee gable, crimson mansard and a bell-capped oriel turret on the corner."""
    ring, D = ring_45(), 69.0
    front, side = seg(ring, -615, 597.5), seg(ring, -621.5, 567)
    y, pitch = D + 3.9, 3.7
    top = y + 4 * pitch
    for k, e in enumerate((front, side)):
        f = Frame(*e)
        L = f.length
        u0, u1 = (2.6, L) if k == 0 else (0, L - 2.6)
        n = [9, 18][k]
        cols = cells(u0 + 0.4, u1 - 0.4, n, 1.2)
        facade(p, f, 0, L, storeys(y, pitch, 4, cols, 0.6, 2.35, ["arch", "ledge", "arch", "flat"]), STRAW, WHITE, WHITE)
        step = (u1 - u0 - 0.8) / n
        pilasters(p, f, [u0 + 0.4 + step * i for i in range(0, n + 1, 3)], 0.4, y, top - 0.2, 0.18, WHITE)
        aprons(p, f, cols, y + pitch + 0.02, y + pitch + 0.45, WHITE)
        aprons(p, f, cols, y + 3 * pitch + 0.02, y + 3 * pitch + 0.45, WHITE)
        for v, h, o in ((y - 0.25, 0.3, 0.25), (y + 2 * pitch - 0.1, 0.3, 0.25), (top - 0.1, 0.7, 0.75)):
            ledge(p, f, u0 if k == 0 else 0, u1, v, h, o, WHITE)
        corbels(p, f, u0 + 0.2, u1 - 0.2, top - 0.5, 0.55, 0.22, 0.42, 0.45, WHITE)
        quad(p, f, 0, L, y - 0.25, y, STRAW)
        for i in range(1, n, 3):
            for j in (1, 2) if (i // 3) % 2 == 0 else (0, 3):
                balcony(p, f, sum(cols[i]) / 2, 3.0, y + pitch * j + 0.1, BLACK, WHITE, 1.0)
        # Mansard with paired dormers.
        for a, b in cells(u0 + 1.0, u1 - 1.0, max(2, n // 3), 1.7):
            if p.lod < 2 and not (k == 0 and abs((a + b) / 2 - 13.6) < 3):
                p.box(f, a, b, top + 0.6, top + 2.7, -2.6, -0.45, CRIMSON, "u")
                pane(p, f, a + 0.2, b - 0.2, top + 1.0, top + 2.4, -0.42, 2)
        m = [6, 12][k]
        names = ["ОЩАДБАНК", None, "АПТЕКА", None, "БУЛОЧНА", None]
        stepped(p, f, y - 0.25, D + 0.1, STRAW, [(L * i / m, L * (i + 1) / m, dict(sign=names[(i + k) % 6], door=i % 2 == 0, fascia=(SPRUCE, BLACK, RED)[i % 3], ink=WHITE))
                                                 for i in range(m)])
    # Ogee gable over the front.
    f = Frame(*front)
    c = 13.6
    p.box(f, c - 2.4, c + 2.4, top + 0.6, top + 3.2, -1.4, 0.15, STRAW, "u", CRIMSON)
    if p.lod < 2:
        bell = [(-2.4, 0), (-2.0, 0.3), (-1.4, 1.1), (-0.8, 2.6), (-0.9, 3.0), (0.9, 3.0), (0.8, 2.6), (1.4, 1.1), (2.0, 0.3), (2.4, 0)]
        gable(p, f, top + 3.2, [(c + u, top + 3.2 + v) for u, v in bell], 1.4, CRIMSON, CRIMSON, 0.1)
        pane(p, f, c - 0.9, c + 0.9, top + 1.0, top + 2.7, 0.19, 2)
    # Corner turret, corbelled out of the second floor.
    x, z = f.plan(1.1, -1.1)
    n, r = [14, 8, 6][p.lod], 2.35
    p.lathe(x, z, [(1.3, y + 0.1), (r - 0.3, y + 1.0), (r, y + 1.3), (r, top + 2.1), (r + 0.4, top + 2.3), (r + 0.4, top + 2.7)], n, STRAW, False)
    p.lathe(x, z, [(r + 0.4, top + 2.7), (r + 0.1, top + 3.4), (r - 0.5, top + 4.6), (1.2, top + 6.2), (0.85, top + 7.4), (1.05, top + 7.7), (0.9, top + 8.6),
                   (0.3, top + 9.4), (0.06, top + 9.8), (0, top + 11.4)], n, CRIMSON)
    if p.lod < 2:
        out = math.atan2(f.w[1] - f.u[1], f.w[0] - f.u[0])
        for j in range(4):
            for i in (-1, 0, 1):
                t = out + i * 0.85
                g = Frame(*[(x + r * math.cos(t) - s * math.sin(t), z + r * math.sin(t) + s * math.cos(t)) for s in (0.45, -0.45)])
                v = y + 1.6 + 3.75 * j
                p.box(g, -0.2, 1.1, v - 0.25, v + 2.45, -0.25, 0.04, WHITE, "b")
                pane(p, g, 0.02, 0.88, v, v + 2.2, 0.07)
    backs(p, ring, (front, side), top + 0.6, STRAW, D + 5, pitch, [(-600.8, 593.7), (-608, 542)], height=2.0)
    slope_roof(p, ring, top + 0.6, 1.5, 3.0, CRIMSON, ROOF)
    chimneys(p, f, [(8, 4), (19, 4)], top + 3.6, BRICK)


# ----------------------------------------- the square: 42/4, 1 and 24


def ring_42():
    return tidy(plan(148314198))


def house_42(p):
    """Bank of red-brown granite: window bands above a dark colonnade, round clock corner with a green crown."""
    ring, D = ring_42(), 72.2
    fronts = [seg(ring, -682.5, 582.3), seg(ring, -659, 579), seg(ring, -643.3, 555.7)]
    y, pitch = D + 4.6, 3.45
    top = y + 4 * pitch
    for k, e in enumerate(fronts):
        f = Frame(*e)
        L = f.length
        n = round(L / 2.3)
        cols = cells(0.6, L - 0.6, n, 1.55)
        facade(p, f, 0, L, storeys(y, pitch, 4, cols, 0.85, 1.75, None), PORPHYRY, None, PORPHYRY)
        for j in range(4):
            ledge(p, f, 0, L, y + pitch * j + 0.45, 0.2, 0.2, CORAL)
            if p.lod == 0:
                p.box(f, 0, L, y + pitch * j + 2.7, y + pitch * j + 2.85, 0, 0.12, CORAL, "blr")
        ledge(p, f, -0.2, L + 0.2, top - 0.1, 0.6, 0.8, CORAL)
        p.box(f, 0, L, top + 0.5, top + 1.5, -1.2, -0.3, SPRUCE, "u")
        ledge(p, f, -0.1, L + 0.1, y - 0.4, 0.5, 0.5, PORPHYRY)
        m = max(3, round(L / 5))
        names = [["НОТАРІУС", None, "АПТЕКА", None, None], ["CRÉDIT AGRICOLE", None, None, "БАНК", None], [None, "ПОШТА", None, "КАНЦЕЛЯРІЯ", None, None, None]][k]
        stepped(p, f, y - 0.3, D + (0.3 if k == 0 else -0.6), BROWN, [(L * i / m, L * (i + 1) / m, dict(sign=names[i % len(names)], fascia=BROWN, door=i % 2 == 0, size=0.3 if k == 1 else 0.38, ink=WHITE))
                                                                       for i in range(m)])
        quad(p, f, 0, L, y - 0.3, y, PORPHYRY)
        for i in range(1, m):
            x, z = f.plan(L * i / m, 0.42)
            column(p, x, z, ground(x, z) - 0.3, y - 0.4, 0.3, PORPHYRY, n=8)
    # Drum over the corner beside number 45.
    f = Frame(*fronts[1])
    x, z = f.plan(f.length - 3.2, -3.4)
    r, n = 5.0, [20, 12, 8][p.lod]
    y1 = top + 8.2
    p.lathe(x, z, [(r, y), (r, y1), (r + 0.4, y1 + 0.1), (r + 0.4, y1 + 0.7)], n, PORPHYRY, False)
    p.lathe(x, z, [(r + 0.4, y1 + 0.7), (r - 0.4, y1 + 1.5), (0, y1 + 2.0)], n, SPRUCE, False)
    if p.lod < 2:
        for i in range(12):
            t = 2 * math.pi * i / 12
            g = Frame(*[(x + (r + 0.02) * math.cos(t) - s * math.sin(t), z + (r + 0.02) * math.sin(t) + s * math.cos(t)) for s in (0.75, -0.75)])
            for v, h in ((top + 1.6, 2.0), (top + 4.9, 2.5)):
                pane(p, g, 0.1, 1.4, v, v + h, 0.08, 2)
        for v in (top + 1.1, top + 4.3):
            p.lathe(x, z, [(r + 0.02, v), (r + 0.25, v + 0.05), (r + 0.25, v + 0.3), (r + 0.02, v + 0.35)], n, CORAL, False)
        clock = [f(f.length * 0.42 + 1.05 * math.cos(math.pi * i / 8), y + 2.4 * pitch + 1.05 * math.sin(math.pi * i / 8), 0.32) for i in range(16)]
        p.face(clock, WHITE)
        p.box(f, f.length * 0.42 - 0.05, f.length * 0.42 + 0.05, y + 2.4 * pitch, y + 2.4 * pitch + 0.8, 0.3, 0.38, BLACK, "b")
        p.box(f, f.length * 0.42, f.length * 0.42 + 0.55, y + 2.4 * pitch - 0.05, y + 2.4 * pitch + 0.05, 0.3, 0.38, BLACK, "b")
    words(p, "CRÉDIT AGRICOLE", f, f.length * 0.42, top + 1.9, 1.3, "landmark_emissive_green", 0.1)
    backs(p, ring, fronts, top, PORPHYRY, D + 5.4, pitch, [(-690.5, 560)], height=1.8)
    p.cap(ring, top + 0.5, ROOF)


def ring_1():
    return tidy(plan(45593440))


def house_1(p):
    """Skoropadskoho 1: quiet four-storey front; proportions from the map, trim inferred."""
    ring, D = ring_1(), 73.6
    front = seg(ring, -682.5, 615.4)
    f = Frame(*front)
    L, y, pitch = f.length, D + 4.3, 3.8
    cols = cells(0.5, L - 0.5, 9, 1.2)
    top = y + 3 * pitch
    facade(p, f, 0, L, storeys(y, pitch, 3, cols, 0.7, 2.1, ["ledge", "flat", "flat"]), CREAM, CHALK, CHALK)
    pilasters(p, f, [0.35, L / 3, 2 * L / 3, L - 0.35], 0.5, y, top - 0.2, 0.18, CHALK)
    for v, h, o in ((y - 0.25, 0.3, 0.25), (top - 0.1, 0.65, 0.65)):
        ledge(p, f, 0, L, v, h, o, CHALK)
    for i, j in ((1, 1), (4, 1), (7, 1), (4, 2)):
        balcony(p, f, sum(cols[i]) / 2, 2.6, y + pitch * j + 0.1, BLACK, CHALK, 1.0)
    street(p, f, y - 0.25, STONE, [(L * i / 5, L * (i + 1) / 5, "door" if i == 2 else "shop", dict(leaf=BROWN) if i == 2 else dict(door=i % 2 == 0, sign=[None, "КНИГИ", None, "ПЕКАРНЯ", None][i]))
                                   for i in range(5)])
    quad(p, f, 0, L, y - 0.25, y, CREAM)
    backs(p, ring, (front,), top + 0.5, CREAM, D + 5, pitch, [(-672.8, 625.6), (-695.6, 620)], height=1.9)
    deck(p, ring, top + 0.5, METAL, None, 1.6, 4.0)


def ring_24():
    return tidy(plan(45593444))


def house_24(p):
    """Postwar apartments in grey-beige brick; raised centre with three red niches, round balconies on the corner."""
    ring, D = ring_24(), 72.4
    wing, main, bend, north = seg(ring, -651.7, 669), seg(ring, -657, 641), seg(ring, -662, 622.4), seg(ring, -667, 619.5)
    y, pitch = D + 5.0, 3.35
    top = y + 5 * pitch + 0.3
    crown = y + 7 * pitch + 0.6

    def ground_floor(f, a, b, signs):
        n = max(1, round((b - a) / 5.2))
        for i in range(n):
            u0, u1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            if i % 2 == 1:
                portal(p, f, u0, u1, y - 0.2, 1.5, 2.5, BASALT, BASALT, width=0.7, out=0.26, leaf=BROWN if i % 4 == 1 else None, sill=0)
            else:
                street(p, f, y - 0.2, BASALT, [(u0, u1, "shop", dict(sign=signs[(i // 2) % len(signs)], ink=WHITE, door=i % 4 == 0, size=0.42))])
            g = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4)))
            for s in (u0, u1 - 0.34):
                rocks(p, f, s + 0.02, s + 0.32, g, y - 0.4, BASALT, 0.7, 0.4, (0.08, 0.2))
        quad(p, f, a, b, y - 0.2, y, TUFF)
        ledge(p, f, a, b, y - 0.15, 0.3, 0.3, CHALK)

    def deck_at(f, u, v, width, stone):
        if not stone:
            return balcony(p, f, u, width, v + 0.1, BLACK, CHALK, 0.95)
        if p.lod < 2:
            p.box(f, u - width / 2, u + width / 2, v - 0.05, v + 0.15, 0, 0.95, CHALK, "b")
            balusters(p, f, u - width / 2, u + width / 2, v + 0.15, 0.85, CHALK, 0.95, 0.36, width)

    f, g = Frame(*wing), Frame(*main)
    axes = [1.5 + 2.75 * i for i in range(8)]
    cols = at([u for u in axes if u < f.length - 0.8], 1.4)
    facade(p, f, 0, f.length, storeys(y, pitch, 5, cols, 0.8, 1.8, None), TUFF, None, CHALK)
    quad(p, f, 0, f.length, y + 5 * pitch, top, TUFF)
    for i in (1, 3, 5, 7):
        if i < len(cols):
            for j in range(4):
                deck_at(f, sum(cols[i]) / 2, y + pitch * j, 2.6, j < 3 and i != 3)
    ground_floor(f, 0, f.length, ["PLATINUM BANK", "АПТЕКА"])
    # Raised centre: 20.9 m, two storeys above the eaves.
    t0, t1, L = 0.0, 20.9, g.length
    mid = (t0 + t1) / 2
    outer = [2.3, 5.4, t1 - 5.4, t1 - 2.3]
    three = [mid - 2.9, mid, mid + 2.9]
    facade(p, g, t0, t1, storeys(y, pitch, 4, at([*outer[:2], *three, *outer[2:]], 1.4), 0.8, 1.8, None), TUFF, None, CHALK)
    for a, b, some in ((t0, mid - 4.4, outer[:2]), (mid + 4.4, t1, outer[2:])):
        facade(p, g, a, b, storeys(y + 4 * pitch, pitch, 3, at(some, 1.4), 0.8, 1.8, None), TUFF, None, CHALK)
    facade(p, g, mid - 4.4, mid + 4.4, storeys(y + 4 * pitch, pitch, 3, at(three, 1.3), 0.8, 1.8, None), CRIMSON, None, CHALK)
    if p.lod < 2:
        for u in (mid - 4.4, mid - 1.45, mid + 1.45, mid + 4.4):
            p.box(g, u - 0.35, u + 0.35, y + 4 * pitch, y + 7 * pitch - 0.7, 0, 0.35, TUFF, "u")
        p.box(g, mid - 4.75, mid + 4.75, y + 7 * pitch - 0.7, y + 7 * pitch, 0, 0.35, TUFF, "b")
        for u in three:
            hood(p, g, u - 1.05, u + 1.05, y + 7 * pitch - 1.35, 0.6, TUFF, 0.12, 0.35, True)
    quad(p, g, t0, t1, y + 7 * pitch, crown, TUFF)
    for u in (outer[0] + 0.0, mid - 2.9, mid + 2.9, outer[3]):
        for j in range(4):
            deck_at(g, u, y + pitch * j, 2.6, j < 3)
    for u in three:
        balcony(p, g, u, 1.9, y + 4 * pitch + 0.1, BLACK, CHALK, 0.9)
        balcony(p, g, u, 1.9, y + 5 * pitch + 0.1, BLACK, CHALK, 0.9)
    ground_floor(g, t0, t1, ["PLATINUM BANK", "КНИГАРНЯ"])
    # Block behind the raised front.
    back = -14.6
    p.box(g, t0, t1, top, crown, back, -0.02, TUFF, "uf", ROOF)
    eaves = [g.plan(t0, back), g.plan(t0), g.plan(t1), g.plan(t1, back)]
    for e in edges(eaves, False):
        h = Frame(*e)
        ledge(p, h, -0.3, h.length + 0.3, crown - 0.1, 0.6, 0.8, CHALK)
        corbels(p, h, 0.2, h.length - 0.2, crown - 0.4, 0.6, 0.24, 0.32, 0.5, CHALK)
    if p.lod < 2:
        p.box(g, mid - 4.2, mid + 4.2, crown + 1.0, crown + 2.5, -0.5, -0.3, CREAM)
        words(p, "КІЕВСКІЙ ТЕЛЕГРАФЪ", g, mid, crown + 1.5, 0.54, BLACK, -0.26)
        for u in (mid - 3.8, mid, mid + 3.8):
            p.beam(g(u, crown + 0.3, -0.4), g(u, crown + 1.1, -0.4), 0.12, METAL)
    # North wing and the rounded corner.
    right = at([t1 + 1.6 + 2.75 * i for i in range(5)], 1.4)
    right = [q for q in right if q[1] < L - 0.3]
    facade(p, g, t1, L, storeys(y, pitch, 5, right, 0.8, 1.8, None), TUFF, None, CHALK)
    quad(p, g, t1, L, y + 5 * pitch, top, TUFF)
    for i in (0, 2, 4):
        if i < len(right):
            for j in range(4):
                deck_at(g, sum(right[i]) / 2, y + pitch * j, 2.6, j < 3)
    ground_floor(g, t1, L, ["ОПТИКА", "КАВА"])
    for e in (bend, north):
        h = Frame(*e)
        m = max(1, round(h.length / 2.8))
        facade(p, h, 0, h.length, storeys(y, pitch, 5, cells(0.2, h.length - 0.2, m, 1.4), 0.8, 1.8, None), TUFF, None, CHALK)
        quad(p, h, 0, h.length, y + 5 * pitch, top, TUFF)
        ground_floor(h, 0, h.length, ["ЦИГАРКИ"])
        ledge(p, h, -0.1, h.length + 0.1, top - 0.1, 0.65, 0.8, CHALK)
    ledge(p, f, 0, f.length, top - 0.1, 0.65, 0.8, CHALK)
    ledge(p, g, t1, L, top - 0.1, 0.65, 0.8, CHALK)
    corbels(p, f, 0.2, f.length - 0.2, top - 0.45, 0.6, 0.24, 0.35, 0.5, CHALK)
    corbels(p, g, t1 + 0.2, L - 0.2, top - 0.45, 0.6, 0.24, 0.35, 0.5, CHALK)
    h = Frame(*bend)
    if p.lod < 2:
        for j in range(1, 5):
            v = y + pitch * j
            arc = [h.plan(h.length / 2 - 1.9 * math.cos(math.pi * i / 8), 1.35 * math.sin(math.pi * i / 8)) for i in range(9)]
            p.cap(arc[::-1], v + 0.15, CHALK), p.cap(arc[::-1], v - 0.05, CHALK, False)
            p.prism(arc, v - 0.05, v + 0.15, CHALK, closed=False)
            for q in (0.6, 1.0):
                p.prism([lerp(s, h.plan(h.length / 2, 0), 0.03) for s in arc], v + q, v + q + 0.07, BLACK, closed=False) if p.lod == 0 else None
            for s in arc if p.lod == 0 else ():
                p.beam((s[0], v + 0.15, s[1]), (s[0], v + 1.05, s[1]), 0.05, BLACK)
    conditioners(p, f, [(cols[i][1] + 0.35, y + pitch * k + 0.45) for i, k in ((0, 1), (2, 3), (4, 0), (6, 2))])
    conditioners(p, g, [(u, y + pitch * k + 0.45) for u, k in ((3.8, 1), (9.0, 2), (15.0, 0), (22.8, 3), (28.4, 1))])
    backs(p, ring, (wing, main, bend, north), top, TUFF, D + 5.8, pitch, [(-672.8, 625.6), (-657, 680)], height=1.8)
    p.cap(ring, top + 0.5, ROOF)
    balusters(p, f, 0.3, f.length - 0.3, top + 0.5, 0.8, CHALK, 0.1, 0.6, 3.4)
    balusters(p, g, t1 + 0.6, L - 0.3, top + 0.5, 0.8, CHALK, 0.1, 0.6, 3.4)


LAMP = (-621.5, 632.0)  # LAMP_ISLAND in ../khreshchatyk.py


def light_column(p):
    """Steel lamp cluster on the traffic island: eight tubes, two tiers of lamp discs, a globe on top."""
    x, z = LAMP
    g = ground(x, z)
    n = [16, 10, 6][p.lod]
    low = min(ground(x + 4 * math.cos(t), z + 4 * math.sin(t)) for t in range(6)) - 0.5
    p.lathe(x, z, [(4.6, low), (4.6, g + 0.55), (4.2, g + 0.8), (3.4, g + 0.8)], n, PORPHYRY, False)
    p.lathe(x, z, [(3.4, g + 0.8), (2.0, g + 1.15), (0, g + 1.25)], n, SPRUCE)
    spots = 8 if p.lod < 2 else 4
    for i in range(spots):
        t = 2 * math.pi * i / spots
        a, h = (x + 1.25 * math.cos(t), z + 1.25 * math.sin(t)), 16.5 + 1.5 * (i % 3)
        p.beam((a[0], g + 0.6, a[1]), (a[0], g + h, a[1]), 0.34, METAL, 8 if p.lod == 0 else 4)
        for v in (9.4, 13.8) if p.lod < 2 else ():
            for s in (-0.22, 0.22):
                q = (x + 3.1 * math.cos(t + s), z + 3.1 * math.sin(t + s))
                p.beam((a[0], g + v - 0.4, a[1]), (q[0], g + v, q[1]), 0.12, METAL, 4)
                p.lathe(*q, [(0.0, g + v - 0.16), (0.42, g + v - 0.12), (0.5, g + v + 0.1), (0.0, g + v + 0.28)], 8 if p.lod == 0 else 5, METAL)
                p.lathe(*q, [(0.0, g + v - 0.2), (0.34, g + v - 0.17)][::-1], 8, LIT) if p.lod == 0 else None
    for v in (5.2, 9.0, 13.4, 16.2):
        p.lathe(x, z, [(1.4, g + v), (1.5, g + v + 0.06), (1.5, g + v + 0.2), (1.4, g + v + 0.26)], n, METAL, False)
    p.lathe(x, z, [(0.05, g + 17.6), (0.9, g + 18.0), (1.25, g + 18.85), (0.9, g + 19.7), (0, g + 20.1)], n, WHITE)
    # Low iron fence around the flower bed.
    if p.lod == 0:
        m = 36
        rim = [(x + 7.3 * math.cos(2 * math.pi * i / m), z + 7.3 * math.sin(2 * math.pi * i / m)) for i in range(m)]
        for a, b in edges(rim):
            ya, yb = ground(*a), ground(*b)
            p.beam((a[0], ya - 0.1, a[1]), (a[0], ya + 0.75, a[1]), 0.06, WHITE)
            for h in (0.3, 0.7):
                p.beam((a[0], ya + h, a[1]), (b[0], yb + h, b[1]), 0.05, WHITE)


# --------------------------------------------------------------- chunks


def chunk(name, seed, houses, shells, extra=None):
    """Visual and collider builders of one group of houses."""
    def visual(lod):
        p = Part(f"{name}_lod{lod}", lod, seed)
        for house in houses:
            house(p)
        return p

    def collider():
        p = Part(f"{name}_collider", 2)
        for ring, top in shells:
            hull(p, ring(), top)
        if extra:
            extra(p)
        return p

    return visual, collider


def cinema_shell(p):
    """Walls with the loggia left open, hall roof on top."""
    m, ring = "landmark_concrete", ring_19()
    front = seg(ring, -498, 598)
    f = Frame(*front)
    u0, u1, deep = PORCH
    i = ring.index(front[0])
    notched = ring[:i + 1] + [f.plan(u0), f.plan(u0, -deep), f.plan(u1, -deep), f.plan(u1)] + ring[i + 1:]
    p.prism(notched, lowest(*ring), 75.9, m)
    p.cap(ring, 75.9, m)
    p.cap([f.plan(u0, -deep), f.plan(u1, -deep), f.plan(u1), f.plan(u0)], 75.4, m, False)
    floor = max(ground(*f.plan(u, 0.6)) for u in (u0, (u0 + u1) / 2, u1)) + 0.12
    p.cap([f.plan(u0, -deep), f.plan(u1, -deep), f.plan(u1, 0.5), f.plan(u0, 0.5)][::-1], floor, m)
    for u in (u0 + 5.3, u1 - 5.3):
        p.box(f, u - 0.62, u + 0.62, floor - 1, 75.9, -0.85, 0.45, m, "tu")
    b0, b1 = 7.4, f.length - 6.9
    h = Frame(f.plan(b0), f.plan(b1))
    H = h.length
    for s, lo in ((1, 0), (-1, H)):
        slope = [h(lo, 75.9, 0), h(H / 2, 83.9, 0), h(H / 2, 83.9, -34), h(lo, 75.9, -34)]
        p.face(slope if s > 0 else slope[::-1], m)
    p.face([h(0, 75.9, 0), h(H, 75.9, 0), h(H / 2, 83.9, 0)], m)
    p.face([h(H, 75.9, -34), h(0, 75.9, -34), h(H / 2, 83.9, -34)], m)


def square_shell(p):
    m = "landmark_concrete"
    f = Frame(*seg(ring_24(), -657, 641))
    p.box(f, 0, 20.9, 94, 101.5, -14.6, 0, m, "u")
    x, z = LAMP
    g = ground(x, z)
    p.prism(circle(x, z, 4.6, 10), g - 2, g + 0.8, m, m)
    p.prism(circle(x, z, 1.5, 8), g, g + 18, m, m)


def drum_shell(p):
    f = Frame(*seg(ring_42(), -659, 579))
    p.prism(circle(*f.plan(f.length - 3.2, -3.4), 5.0, 10), 90, 100, "landmark_concrete", "landmark_concrete")


MODELS = {
    "kh_vasylkivska_cinema": chunk("kh_vasylkivska_cinema", 57, (house_13, house_15, house_17, cinema, house_21),
                                   ((ring_13, 86.1), (ring_15, 85.6), (ring_17, 82.0), (ring_21, 80.8)), cinema_shell),
    "kh_vasylkivska_crescent": chunk("kh_vasylkivska_crescent", 59, (house_23, house_25), ((ring_23, 80.4), (ring_25, 85.2))),
    "kh_tolstoho_north": chunk("kh_tolstoho_north", 61, (house_20, house_22, house_45), ((ring_20, 90.6), (ring_22, 85.8), (ring_45, 90.3))),
    "kh_tolstoho_south": chunk("kh_tolstoho_south", 63, (house_42, house_1, house_24, light_column),
                               ((ring_42, 91.1), (ring_1, 89.8), (ring_24, 94.9)), lambda p: (square_shell(p), drum_shell(p))),
}
