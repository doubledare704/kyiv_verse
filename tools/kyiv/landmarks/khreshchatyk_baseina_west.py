"""Baseina Street, even side: Mandarin Plaza, the brick office block and the corner houses up to Esplanadna."""

import math

from khreshchatyk_baseina import (MIST, NAVY, OXBLOOD, SLATE, arc_crest, courses, eaves, glazed, rhythm)
from khreshchatyk_kit import (BLACK, BROWN, CREAM, GLASS_PANE, LIT, RED, WHITE, pilasters, plan)
from khreshchatyk_south import (aprons, at, backs, balusters, bow, chimneys, facade, hood, ledge, pane, pipes, quad, quoins,
                                seg, street, tidy, words)
from khreshchatyk_tolstoho import chunk
from khreshchatyk_vasylkivska import ASH, BASALT, CHALK, board, conditioners, cut, deck, portal, roof_frame, storeys
from kit import GLASS, PALETTE, Frame, cells, edges, ground, offset, oriented
from maidan import GRANITE, METAL, ROOF, STEEL, TILE, balcony, lowest, slope_roof

PAINT = dict(travertine="baa582", clinker="9d6440", khaki="9a835f", banana="d3bd80", lemonade="d2c17e", teal="4f9c98", tangerine="c96f2c")
PALETTE.update({f"landmark_paint_bw_{k}": v for k, v in PAINT.items()})
TRAVERTINE, CLINKER, KHAKI, BANANA, LEMONADE, TEAL, TANGERINE = (f"landmark_paint_bw_{k}" for k in PAINT)
GREEN_GLASS = "landmark_glass_green"


def curtain(p, f, u0, u1, y0, y1, w, bays, floors):
    """Tinted glazing with a frame grid from the glass style."""
    quad(p, f, u0, u1, y0, y1, GREEN_GLASS, w, style=GLASS, floors=floors, uv=[(0, 0), (bays, 0), (bays, floors), (0, floors)])


# ----------------------------------------------------------- Mandarin Plaza


MANDARIN_Y = 59.0


def ring_mandarin():
    return tidy(plan(9462949))


def vault(p, f, c, half, y0, y1, out, floors, deep=3.2):
    """Projecting glass bay closed by a barrel roof."""
    g = Frame(f.plan(c - half, out), f.plan(c + half, out))
    m = 2 * half
    if p.lod == 2:
        p.box(f, c - half, c + half, y0, y1 + half * 0.7, 0, out, GREEN_GLASS, "b")
        return
    curtain(p, g, 0.18, m - 0.18, y0, y1, 0, 3, floors)
    for a, b in ((0, 0.18), (m - 0.18, m)):
        p.box(g, a, b, y0, y1, -out, 0.08, STEEL, "btu")
    for a, b in ((0, "r"), (m, "l")):
        p.box(g, a, a, y0, y1, -out, 0, STEEL, "bftu" + b)
    p.box(g, 0, m, y0 - 0.35, y0, -out, 0.12, STEEL, "b")
    if p.lod == 0:
        for k in range(1, floors):
            v = y0 + (y1 - y0) * k / floors
            p.box(g, 0.18, m - 0.18, v - 0.06, v + 0.06, 0, 0.07, STEEL, "blr")
        for u in (m / 3, 2 * m / 3):
            p.box(g, u - 0.04, u + 0.04, y0, y1, 0, 0.06, STEEL, "btu")
    n = 8 if p.lod == 0 else 4
    arc = [(half - half * math.cos(math.pi * i / n), y1 + half * math.sin(math.pi * i / n)) for i in range(n + 1)]
    p.face([g(*q, 0) for q in arc[::-1]], GREEN_GLASS, GLASS, [(q[0], q[1] - y1) for q in arc[::-1]])
    for q, s in zip(arc, arc[1:]):
        p.face([g(*q, 0.12), g(*s, 0.12), g(*s, -deep), g(*q, -deep)], STEEL)
    hood(p, g, 0.12, m - 0.12, y1, half - 0.12, STEEL, 0.14, 0.12, n=8)


def helmet(p, x, z, r, y, spire=4.0):
    """Ribbed slate dome with a lantern and a spire."""
    n = [16, 8, 6][p.lod]
    p.lathe(x, z, [(r * 1.08, y), (r * 1.08, y + 0.3), (r, y + 0.4), (r * 0.97, y + r * 0.5), (r * 0.78, y + r * 0.95), (r * 0.45, y + r * 1.25),
                   (r * 0.2, y + r * 1.38), (0, y + r * 1.4)], n, STEEL)
    if p.lod < 2:
        t = y + r * 1.36
        p.lathe(x, z, [(r * 0.2, t), (r * 0.17, t + 0.7), (r * 0.26, t + 0.8), (0.08, t + 1.5), (0.05, t + spire), (0, t + spire + 0.1)], 6, STEEL)
        if p.lod == 0:
            p.lathe(x, z, [(0.02, t + 1.9), (0.22, t + 2.15), (0.02, t + 2.4)], 6, STEEL)


def mandarin(p):
    """Travertine department store: domed corner, glass bays under barrel vaults, black granite shop floor."""
    ring, D = ring_mandarin(), MANDARIN_Y
    south, nose, east = seg(ring, -216, 451.3), seg(ring, -196.7, 449.6), seg(ring, -200.4, 420)
    s, e = Frame(*south), Frame(*east)
    S, E = s.length, e.length
    y = [D + v for v in (5.7, 9.9, 14.1, 18.3, 21.6)]
    main, top = y[3], y[4]

    def stone(f, u0, u1, n, names):
        """Two-storey glazing, arched fourth floor, square attic windows."""
        cols = cells(u0, u1, n, (u1 - u0) / n - 1.5)
        small = cells(u0, u1, n * 2, 1.15)
        facade(p, f, u0, u1, [(y[0], y[2], cols, y[0] + 0.5, y[2] - 0.7, None), (y[2], main, cols, y[2] + 0.5, main - 0.75, "flat")],
               TRAVERTINE, CREAM)
        facade(p, f, u0, u1, [(main, top, small, main + 0.9, top - 0.75, None)], TRAVERTINE)
        if p.lod == 0:
            for a, b in cols:
                for k in range(1, 3):
                    u = a + (b - a) * k / 3
                    p.box(f, u - 0.05, u + 0.05, y[0] + 0.5, y[2] - 0.7, -0.28, -0.18, STEEL, "btu")
                p.box(f, a, b, y[1] - 0.35, y[1] + 0.1, -0.28, -0.14, STEEL, "blr")
                hood(p, f, a - 0.1, b + 0.1, main - 0.75, 0.5, CREAM, 0.25, 0.18, True)
        for u in (u0 + 0.35, *[(a[1] + b[0]) / 2 for a, b in zip(cols, cols[1:])], u1 - 0.35):
            pilasters(p, f, [u], 0.6, y[0], main - 0.3, 0.2, TRAVERTINE)
        bays = [(u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n, "shop", dict(fascia=None, pier=0.45, door=i % 2 == 1)) for i in range(n)]
        street(p, f, y[0], BLACK, bays, BLACK)
        for (a, b, *_), name in zip(bays, names):
            if name:
                board(p, f, a + 0.5, b - 0.5, y[0] - 2.0, y[0] - 0.55, WHITE, name, 0.5, BLACK, out=0.12)

    # East front, read from the domed corner northwards.
    stone(e, 0, 5.4, 1, ["CHANEL"])
    stone(e, 5.4, 15.4, 2, ["CHANEL", "CHANEL"])
    n, a0, a1 = 5, 15.4, 51.4
    names = ["DOLCE & GABBANA", "DOLCE & GABBANA", None, "TIFFANY & CO.", "ERMENEGILDO ZEGNA"]
    for i in range(n):
        u0, u1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        c, m = u0 + 2.5, u0 + 5.6
        side = at([m - 0.75, m + 0.75], 0.6)
        facade(p, e, u0, u1, [(y[0], y[1], side, y[0] + 1.6, y[0] + 3.2, None), (y[1], y[2], [], 0, 0, None), (y[2], main, side, y[2] + 1.4, main - 0.9, None),
                              (main, top, side, main + 0.8, top - 0.8, None)], TRAVERTINE)
        vault(p, e, c, 1.85, y[0] + 1.0, top - 0.6, 0.95, 4)
        if p.lod < 2:
            p.box(e, m - 0.85, m + 0.85, y[1] - 0.8, main - 1.2, 0.15, 0.27, [BASALT, NAVY, BLACK, MIST, BASALT][i], "b")
            if i != 2:
                quad(p, e, m - 0.55, m + 0.55, y[2] - 0.6, y[2] + 1.6, CREAM, 0.29)
        pilasters(p, e, [u1 - 0.3], 0.6, y[0], top - 0.3, 0.3, TRAVERTINE)
        g = max(ground(*e.plan(u0, 0.4)), ground(*e.plan(u1, 0.4))) + 0.05
        quad(p, e, u0, u1, lowest(e.plan(u0), e.plan(u1)), g, BLACK)
        mid = (u0 + u1) / 2
        bow(p, e, u0, u1, g, y[0], mid - 2.5, mid + 2.5, g + 0.05, y[0] - 2.0, 1.2, BLACK, 0.5, panes=4)
        hood(p, e, mid - 2.5, mid + 2.5, y[0] - 2.0, 1.2, GRANITE, 0.3, 0.14)
        if p.lod == 0:
            for u in (mid - 1.0, mid, mid + 1.0):
                p.box(e, u - 0.05, u + 0.05, g, y[0] - 1.0, -0.5, -0.4, BROWN, "btu")
            p.box(e, mid - 2.5, mid + 2.5, y[0] - 2.35, y[0] - 1.85, -0.5, -0.34, BLACK, "blr")
        if names[i]:
            words(p, names[i], e, mid, y[0] - 2.22, 0.27, WHITE, -0.32)
        for q in (u0 + 0.35, u1 - 0.35):
            if p.lod == 0:
                x, z = e.plan(q, 0.25)
                p.lathe(x, z, [(0.1, g + 2.6), (0.16, g + 2.7), (0.16, g + 3.3), (0.05, g + 3.4)], 6, LIT)
    stone(e, a1, E, 1, [None])
    # Vertical name and the glass canopy over the main doors.

    for k, letter in enumerate("МАНДАРИН"):
        words(p, letter, e, a0 + (a1 - a0) * 2 / n + 5.6, main - 1.9 - 1.0 * k, 0.72, TANGERINE, 0.32)
    if p.lod < 2:
        c = a0 + (a1 - a0) * 2.5 / n
        v = y[0] - 0.5
        for sgn in (1, -1):
            pts = [e(c - 4.2, v, 0.1), e(c - 4.2, v + 0.7, 3.4), e(c + 4.2, v + 0.7, 3.4), e(c + 4.2, v, 0.1)]
            p.face(pts[::-sgn], GREEN_GLASS)
        for q in (c - 4.2, c, c + 4.2):
            p.beam(e(q, v, 0.1), e(q, v + 0.7, 3.4), 0.12, STEEL)
            p.beam(e(q, v + 2.6, 0.1), e(q, v + 0.7, 3.4), 0.06, STEEL)
        p.beam(e(c - 4.2, v + 0.7, 3.4), e(c + 4.2, v + 0.7, 3.4), 0.12, STEEL)
    # South front on the lane.
    stone(s, 0, 5.2, 1, [None])
    stone(s, 5.2, 30.9, 5, [None, "BOSS", "BOSS", None, "CHANEL"])
    stone(s, 30.9, S, 1, ["CHANEL"])
    # Canted corner: tall bay window over the entrance.
    f = Frame(*nose)
    N = f.length
    quad(p, f, 0, N, y[0], top, TRAVERTINE)
    rim = [f.plan(N / 2 + a, w) for a, w in ((-1.9, 0), (-1.3, 0.8), (1.3, 0.8), (1.9, 0))]
    for a, b in edges(rim, False):
        g = Frame(a, b)
        curtain(p, g, 0, g.length, y[0] + 0.5, main - 0.2, 0, max(1, round(g.length / 1.2)), 3)
        p.box(g, 0, g.length, main - 0.2, main + 0.25, -0.8, 0.12, TRAVERTINE)
        p.box(g, 0, g.length, y[0] + 0.1, y[0] + 0.5, -0.8, 0.12, TRAVERTINE)
        if p.lod == 0:
            for v in (y[1], y[2]):
                p.box(g, 0, g.length, v - 0.12, v + 0.12, 0, 0.08, STEEL, "b")
            for q in (0, g.length):
                p.box(g, max(0, q - 0.06), max(0, q - 0.06) + 0.08, y[0] + 0.5, main - 0.2, 0, 0.07, STEEL, "btu")
    pane(p, f, N / 2 - 1.2, N / 2 + 1.2, main + 1.0, top - 0.7, 0.03, 2)
    street(p, f, y[0], BLACK, [(0, N, "shop", dict(fascia=None, pier=0.4, door=True))], BLACK)
    board(p, f, 0.45, N - 0.45, y[0] - 2.0, y[0] - 0.55, WHITE, "CHANEL", 0.5, BLACK, out=0.12)
    for h, L in ((s, S), (e, E), (f, N)):
        ledge(p, h, 0, L, y[0] - 0.2, 0.4, 0.25, TRAVERTINE)
        ledge(p, h, 0, L, main - 0.15, 0.5, 0.45, CREAM)
        ledge(p, h, 0, L, top - 0.15, 0.6, 0.6, CREAM)
    balusters(p, s, 5.4, 30.7, top + 0.45, 0.9, CREAM, 0.1, 0.8, 5)
    # Corner tower and its two lesser copies.
    tower = oriented([s.plan(S - 5.4), south[1], nose[1], e.plan(5.4), (-201.8, 444.4)])
    rise = top + 4.6
    p.prism(tower, top, rise, TRAVERTINE)
    for a, b in edges(tower):
        g = Frame(a, b)
        c = g.length / 2
        if g.length > 3:
            pane(p, g, c - 0.8, c + 0.8, top + 1.2, top + 3.1, 0.03, 2)
            hood(p, g, c - 0.85, c + 0.85, top + 3.1, 0.8, CREAM, 0.25, 0.2)
        ledge(p, g, 0, g.length, rise - 0.3, 0.6, 0.45, CREAM)
    p.cap(offset(tower, 0.4), rise + 0.3, STEEL)
    cx, cz = sum(q[0] for q in tower) / 5, sum(q[1] for q in tower) / 5
    helmet(p, cx, cz, 3.3, rise + 0.3, 5.0)
    for h, u0, u1 in ((s, 0.2, 5.0), (e, a1 + 0.2, E - 0.1)):
        p.box(h, u0, u1, top + 0.4, top + 3.6, -4.6, 0.05, TRAVERTINE, "u", STEEL)
        c = (u0 + u1) / 2
        pane(p, h, c - 0.75, c + 0.75, top + 1.0, top + 2.5, 0.08, 2)
        hood(p, h, c - 0.8, c + 0.8, top + 2.5, 0.7, CREAM, 0.22, 0.2)
        if p.lod < 2:
            p.box(h, u0 - 0.2, u1 + 0.2, top + 3.5, top + 3.9, -4.8, 0.3, CREAM)
        helmet(p, *h.plan(c, -2.3), 2.1, top + 3.9, 3.2)
    # Slate mansard with skylights behind both parapets.
    for h, u0, u1 in ((s, 5.0, S - 5.4), (e, 5.4, a1)):
        ring4 = [(u0, top + 0.45, -0.6), (u1, top + 0.45, -0.6), (u1, top + 3.9, -3.2), (u0, top + 3.9, -3.2)]
        p.face([h(*q) for q in ring4], STEEL)
        p.face([h(u0, top + 3.9, -3.2), h(u1, top + 3.9, -3.2), h(u1, top + 4.1, -12), h(u0, top + 4.1, -12)], ROOF)
        if p.lod < 2:
            for a, b in cells(u0 + 1, u1 - 1, round((u1 - u0) / 3), 1.2):
                pts = [(a, 0.25), (b, 0.25), (b, 0.72), (a, 0.72)]
                p.face([h(q, top + 0.45 + 3.45 * t + 0.03, -0.6 - 2.6 * t + 0.05) for q, t in pts], GLASS_PANE)
    p.cap(ring, top + 0.1, ROOF)
    done = (south, nose, east)
    backs(p, ring, done, top, TRAVERTINE, y[0] + 0.9, 4.2, [(-236.6, 433), (-214, 392.8), (-243, 400), (-225, 390), (-230, 386)], height=2.0)


# ------------------------------------------------------- Makulan, Baseina 10


def ring_makulan():
    return tidy(plan(140024255), 0.5)


def makulan(p):
    """Saw-toothed brick office block; its street end is all billboards."""
    ring, D = ring_makulan(), 57.2
    y, pitch, n = D + 4.6, 3.15, 8
    top = y + n * pitch
    end = seg(ring, -186.3, 502.4)
    names = iter(["АУДИТ", None, "OFFICE", None, "НОТАРІУС", None, "ТУРИЗМ", None])
    for e in edges(ring):
        f = Frame(*e)
        L = f.length
        front = f.w[1] < 0
        if L < 3.2 or e == end:
            quad(p, f, 0, L, lowest(*e), top, CLINKER)
        else:
            cols = cells(0.2, L - 0.2, max(1, round(L / 3.3)), 1.55)
            facade(p, f, 0, L, storeys(y, pitch, n, cols, 0.8, 1.7, None), CLINKER, None, CHALK if front else None)
            if front and L > 5.5:
                street(p, f, y, BASALT, [(0, L, "shop", dict(sign=next(names, None), size=0.38, fascia=BLACK, ink=WHITE, door=True))])
            else:
                street(p, f, y, CLINKER, [(0, L, "wall")])
        if p.lod < 2:
            p.box(f, 0, L, top, top + 0.9, -0.3, 0.1, CLINKER, "ulr", CHALK)
    p.cap(ring, top + 0.02, ROOF)
    f = Frame(*end)
    L = f.length
    if p.lod < 2:
        board(p, f, 0.3, L - 0.2, D + 13.5, D + 25.5, TEAL, None, w=0.1, out=0.25)
        words(p, "TIFFANY", f, L / 2, D + 18.0, 0.85, WHITE, 0.4)
        words(p, "& CO.", f, L / 2, D + 16.4, 0.7, WHITE, 0.4)
        board(p, f, 0.2, L - 0.1, D + 6.2, D + 11.2, "landmark_screen", None, w=0.1, out=0.7)
        quad(p, f, 0.45, L - 0.35, D + 6.45, D + 10.95, RED, 0.83)
        words(p, "НОВИЙ", f, L / 2, D + 9.1, 0.85, LIT, 0.86)
        words(p, "СЕЗОН", f, L / 2, D + 7.4, 0.85, LIT, 0.86)
        roof_frame(p, f, 0.2, L - 0.2, top + 0.8, 5.5, -0.6, STEEL)
        g = Frame(*seg(ring, -192, 505.6))
        board(p, g, 1.5, g.length - 1.5, D + 20, D + 27, BASALT, None, w=0.1, out=0.25)
        words(p, "MAKULAN", g, g.length / 2, D + 23, 1.1, CHALK, 0.4)


def ring_10():
    return tidy(plan(199182179))


def house_10(p):
    """Sixties infill in khaki brick with a bent front full of private balconies."""
    ring, D = ring_10(), 57.4
    upper, lower = seg(ring, -185.2, 516), seg(ring, -189, 534.4)
    y, pitch, n = D + 4.1, 2.95, 5
    top = y + n * pitch
    for k, e in enumerate((upper, lower)):
        f = Frame(*e)
        L = f.length
        axes = [1.6, 5.0, 8.2, 11.6, 15.0, L - 1.6] if k == 0 else [1.6, 5.4, 9.2, 13.0, L - 1.6]
        facade(p, f, 0, L, storeys(y, pitch, n, at(axes, 1.45), 0.85, 1.55, None), KHAKI, None, CHALK)
        stacks = (3.3, 10.0, 16.6) if k == 0 else (3.6, 11.1)
        for i, c in enumerate(stacks):
            for j in range(n):
                if (i * 2 + j + k) % 5 in (0, 3):
                    glazed(p, f, c, 3.4, y + pitch * j + 0.1, 2.6, (BROWN, CHALK, SLATE)[(i + j) % 3], WHITE if j % 2 else BROWN, 1.05)
                else:
                    balcony(p, f, c, 3.4, y + pitch * j + 0.1, (BLACK, BROWN)[j % 2], ASH, 1.05)
        ledge(p, f, 0, L, top - 0.05, 0.45, 0.45, ASH)
        conditioners(p, f, [(axes[-1] - 1.1, y + pitch * j + 0.5) for j in (0, 2, 3)] + [(axes[2] + 1.0, y + pitch * 4 + 0.5)])
        pipes(p, f, (0.1, L - 0.1), y, top)
        m = 4 if k == 0 else 3
        signs = [["LOUNGE", None, "ЛОМБАРД", "АПТЕКА"], ["КРЕДИТ", None, "КАФЕ"]][k]
        street(p, f, y, CHALK, [(L * i / m, L * (i + 1) / m, "shop", dict(sign=q, size=0.42, fascia=[BLACK, OXBLOOD, ASH][i % 3], ink=WHITE,
                                                                        door=i % 2 == 0)) for i, q in enumerate(signs)])
    f = Frame(*upper)
    board(p, f, 12.4, 19.6, y + 0.3, y + 1.3, TANGERINE, "АПТЕКА 24", 0.6, WHITE, w=1.0, out=0.12)
    backs(p, ring, (upper, lower), top + 0.4, KHAKI, y + 0.9, pitch, [(-192, 505.5), (-199, 537.6)], height=1.6)
    slope_roof(p, ring, top + 0.4, 3.5, 1.4, ROOF)


# ------------------------------------------------- Rustaveli 4, 1, Baseina 12


def ring_4():
    return tidy(plan(140024253))


def house_4(p):
    """Lemon stucco around one great arched stair window."""
    ring, D = ring_4(), 57.5
    front = seg(ring, -203, 548.7)
    f = Frame(*front)
    L, y, pitch, n = f.length, D + 4.7, 3.65, 4
    top = y + n * pitch
    a, b = L * 0.4, L * 0.6
    c = (a + b) / 2
    hats = ["ledge", "pediment", "flat", "arch"]
    for u0, u1 in ((0, a), (b, L)):
        cols = cells(u0 + 0.35, u1 - 0.25, 4, 1.05)
        facade(p, f, u0, u1, storeys(y, pitch, n, cols, 0.75, 2.15, hats), LEMONADE, CREAM, CREAM)
        for k in (0, 1):
            aprons(p, f, cols, y + pitch * k + 0.1, y + pitch * k + 0.6, CREAM)
        quoins(p, f, u0 + 0.02, u0 + 0.42, y, top - 0.4, CREAM, 0.55, 0.12)
        quoins(p, f, u1 - 0.42, u1 - 0.02, y, top - 0.4, CREAM, 0.55, 0.12)
        m = (u0 + u1) / 2
        balcony(p, f, m, 4.0 if u0 == 0 else 2.6, y + pitch + 0.1, BLACK, CREAM, 1.0)
        balcony(p, f, m, 2.6, y + 0.1 if u0 == 0 else y + 2 * pitch + 0.1, BLACK, CREAM, 1.0)
        balusters(p, f, u0 + 0.1, u1 - 0.1, top + 0.6, 0.7, CREAM, 0.05, 0.55, 3.4)
    facade(p, f, a, b, storeys(y, pitch, 2, at([c], 1.2), 0.75, 2.0, "flat"), LEMONADE, CREAM, CREAM)
    r = 1.15
    if p.lod == 2:
        quad(p, f, a, b, y + 2 * pitch, top, LEMONADE)
        pane(p, f, c - r, c + r, y + 2 * pitch + 0.6, top - 0.6, 0.04, 2)
    else:
        bow(p, f, a, b, y + 2 * pitch, top + 0.6, c - r, c + r, y + 2 * pitch + 0.5, top - 1.3, r, LEMONADE, 0.35, panes=3)
        hood(p, f, c - r, c + r, top - 1.3, r, CREAM, 0.45, 0.25, n=10)
        pilasters(p, f, (a + 0.4, b - 0.4), 0.45, y + 2 * pitch, top - 1.2, 0.22, CREAM)
    if p.lod == 0:
        for u in (c - 0.4, c + 0.4):
            p.box(f, u - 0.05, u + 0.05, y + 2 * pitch + 0.5, top - 0.5, -0.35, -0.26, BROWN, "btu")
        for v in (0.3, 0.6):
            p.box(f, c - r, c + r, y + 2 * pitch + 6 * v, y + 2 * pitch + 6 * v + 0.08, -0.35, -0.26, BROWN, "blr")
    arc_crest(p, f, c, (b - a) / 2, top + 0.6, 0.8, 1.4, LEMONADE, CREAM, w=0.2)
    courses(p, f, (y - 0.1, y + pitch, y + 2 * pitch), CREAM)
    for u0, u1 in ((0, a), (b, L)):
        ledge(p, f, u0, u1, top - 0.1, 0.7, 0.75, CREAM)
    street(p, f, y - 0.2, LEMONADE, [(0, 5.0, "shop", dict(sign="ХУТОР", fascia=BLACK, ink=WHITE, awning=BLACK, door=True, size=0.5)),
                                     (5.0, a, "shop", dict(sign="НІРВАНА", fascia=BLACK, ink=CREAM, size=0.36)),
                                     (b, 18.4, "shop", dict(fascia=BLACK)), (18.4, L, "shop", dict(fascia=BLACK, door=True))])
    portal(p, f, a, b, y - 0.2, 1.05, 2.3, LEMONADE, CREAM, leaf=BROWN, width=0.4)
    words(p, "OSCAR студія-хімчистка", f, (b + L) / 2, y - 0.95, 0.42, WHITE, 0.2)
    conditioners(p, f, [(4.6, y + 2 * pitch + 0.5), (17.6, y + 0.5), (2.4, y + 3 * pitch + 0.4)])
    backs(p, ring, (front,), top + 0.6, LEMONADE, y + 0.8, pitch, [(-199, 537.6)], height=1.8)
    deck(p, ring, top + 0.6, METAL, None, 1.7, 3.6)
    pipes(p, f, (0.6, L - 0.6), y, top)


CORNER = (-163.7, 552.1)


def ring_corner():
    return cut(tidy(plan(300361282)), *CORNER, 2.4)


def ring_12():
    return tidy(plan(300361278))


def yellow_front(p, f, groups, y, pitch, n, wall, signs, balconies=(), fascia=BLACK, trim=CREAM):
    """Regular tenement front: pilasters between window groups, arched top floor, one dark band of shops."""
    L = f.length
    top = y + n * pitch
    hats = ["flat", "ledge", "pediment", "arch"][-n:]
    parts = rhythm(L, groups, 1.45)
    for i, (u0, u1, mids) in enumerate(parts):
        cols = at(mids, 1.55 if len(mids) == 1 else 1.12)
        facade(p, f, u0, u1, storeys(y, pitch, n, cols, 0.75, 2.15, hats), wall, trim, trim)
        aprons(p, f, cols, y + pitch + 0.1, y + pitch + 0.58, trim)
        if len(mids) == 1:
            arc_crest(p, f, mids[0], (u1 - u0) / 2 - 0.1, top + 0.55, 0.6, 1.0, wall, trim)
            for k in range(1, n):
                balcony(p, f, mids[0], 2.6, y + pitch * k + 0.1, BLACK, trim, 1.0)
        for k in balconies:
            if (i + k) % 2 == 0 and len(mids) > 1:
                balcony(p, f, mids[len(mids) // 2], 2.5, y + pitch * k + 0.1, BLACK, trim, 0.95)
    marks = [0.32, *[q[0] for q in parts[1:]], L - 0.32]
    for k in range(n):
        pilasters(p, f, marks, 0.48, y + pitch * k + 0.18, y + pitch * (k + 1) - 0.15, 0.16, trim)
    courses(p, f, [y - 0.1] + [y + pitch * k for k in range(1, n)], trim)
    eaves(p, f, top, trim, 0.75, 0.55)
    m = len(signs)
    street(p, f, y - 0.2, BLACK if fascia == BLACK else wall, [
        (L * i / m, L * (i + 1) / m, "shop", dict(sign=q, size=0.42, fascia=fascia, ink=WHITE if i % 2 else LIT, door=i % 2 == 0, pier=0.3))
        for i, q in enumerate(signs)])
    conditioners(p, f, [(q[2][0] - 0.95, y + pitch * (i % n) + 0.5) for i, q in enumerate(parts) if len(q[2]) > 1])
    pipes(p, f, (0.7, L - 0.7), y, top)
    return top


def corner_block(p):
    """Rustaveli 1 and Baseina 12 as one cream front, turned at the lane by a canted oriel."""
    ring, long, D = ring_corner(), ring_12(), 53.4
    y, pitch, n = D + 5.2, 3.75, 4
    lane, side, nose = seg(ring, -175, 560.3), seg(ring, -158, 560), seg(ring, -163.7, 552.8)
    main, tail = seg(long, -139, 585.7), seg(long, -131.7, 608.6)
    top = yellow_front(p, Frame(*side), (2, 3, 2), y, pitch, n, BANANA, ["BLACK ROCK", None, "UPSTAR"], (2,))
    yellow_front(p, Frame(*main), (2, 3, 0, 3, 3, 0, 3, 2), y, pitch, n, BANANA,
                 ["КАВА", None, "САЛОН", "ХУТРО ТА ШКІРА", None, "ОПТИКА", "BISTRO"], (1, 3))
    yellow_front(p, Frame(*lane), (3, 0, 3, 3), y, pitch, n, BANANA, ["КРЕДИТ", None, "КВІТИ", None], (1, 2))
    yellow_front(p, Frame(*tail), (2, 2, 2), y, pitch, n, BANANA, ["LOUNGE", None], (2,))
    f = Frame(*nose)
    L, c = f.length, f.length / 2
    quad(p, f, 0, L, y, top + 0.6, BANANA)
    rim = [f.plan(c + u, w) for u, w in ((-1.7, 0), (-1.15, 1.0), (1.15, 1.0), (1.7, 0))]
    crown = top + 1.5
    p.prism(rim, y + 0.6, crown, BANANA, closed=False)
    p.cap(rim, y + 0.6, CREAM, False)
    p.cap(rim, crown, CREAM)
    for a, b in edges(rim, False):
        g = Frame(a, b)
        half = 0.62 if g.length > 2 else 0.36
        m = g.length / 2
        for k in range(n):
            pane(p, g, m - half, m + half, y + pitch * k + 0.95, y + pitch * k + 2.75, 0.03)
            if p.lod == 0:
                for q in (m - half - 0.14, m + half):
                    p.box(g, q, q + 0.14, y + pitch * k + 0.95, y + pitch * k + 2.75, 0, 0.09, CREAM, "btu")
                p.box(g, m - half - 0.14, m + half + 0.14, y + pitch * k + 2.75, y + pitch * k + 2.95, 0, 0.14, CREAM, "b")
                p.box(g, 0, g.length, y + pitch * k + 0.35 + 0.3 * (k == 0), y + pitch * k + 0.6 + 0.3 * (k == 0), 0, 0.15, CREAM, "b")
        p.box(g, -0.1, g.length + 0.1, crown - 0.5, crown, 0, 0.35, CREAM, "b")
    if p.lod < 2:
        p.sweep(rim, y - 0.2, [(-0.8, 0), (-0.1, 0.55), (0.1, 0.6), (0.1, 0.85)], CREAM, False)
    street(p, f, y - 0.2, BLACK, [(0, L, "shop", dict(fascia=BLACK, door=True, pier=0.3))])
    backs(p, ring, (lane, side, nose), top + 0.6, BANANA, y + 0.8, pitch, [(-181, 574.4), (-159, 571)], height=1.8)
    backs(p, long, (main, tail), top + 0.6, BANANA, y + 0.8, pitch, [(-158.7, 571.3)], height=1.8)
    for r in (ring, long):
        deck(p, r, top + 0.6, METAL, None, 1.6, 3.6)
    g = Frame(*side)
    roof_frame(p, g, 1.5, g.length - 1.5, top + 0.7, 4.0, -1.2, STEEL)
    chimneys(p, Frame(*main), [(6, 5), (19, 5), (33, 6), (42, 5)], top + 1.6, BANANA)


def ring_esplanadna():
    return tidy(plan(47172491))


def esplanadna(p):
    """Plainer neighbour on the lane towards the stadium."""
    ring, D = ring_esplanadna(), 52.8
    y, pitch, n = D + 5.0, 3.6, 4
    front, end = seg(ring, -152, 623.2), seg(ring, -170, 627.4)
    top = yellow_front(p, Frame(*front), (3, 3, 0, 3, 3), y, pitch, n, LEMONADE, ["АПТЕКА", None, "КНИГИ", "ВЕЛО", None], (1, 2), OXBLOOD)
    yellow_front(p, Frame(*end), (2, 2, 2), y, pitch, n, LEMONADE, [None, "ПОШТА"], (1,), OXBLOOD)
    backs(p, ring, (front, end), top + 0.6, LEMONADE, y + 0.8, pitch, [(-142, 606.9)], height=1.8)
    deck(p, ring, top + 0.6, TILE, None, 1.6, 3.4)


# --------------------------------------------------------------- chunks


def mandarin_tower(p):
    x, z, h = -200.4, 447.0, 2.9
    ring = oriented([(x - h, z - h), (x + h, z - h), (x + h, z + h), (x - h, z + h)])
    p.prism(ring, MANDARIN_Y + 21.6, MANDARIN_Y + 30, "landmark_concrete", "landmark_concrete")


MODELS = {
    "kh_mandarin": chunk("kh_mandarin", 83, (mandarin,), ((ring_mandarin, 81.0),), mandarin_tower),
    "kh_makulan": chunk("kh_makulan", 85, (makulan, house_10), ((ring_makulan, 87.9), (ring_10, 77.0))),
    "kh_rustaveli": chunk("kh_rustaveli", 87, (house_4, corner_block, esplanadna), (
        (ring_4, 78.0), (ring_corner, 75.0), (ring_12, 75.0), (ring_esplanadna, 73.6))),
}
