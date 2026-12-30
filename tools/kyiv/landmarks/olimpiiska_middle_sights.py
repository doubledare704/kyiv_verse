"""Sights between Shota Rustaveli and Esplanadna, modelled by hand from photographs."""

import math

from khreshchatyk_kit import AWNING_GREEN, BLACK, BROWN, GLASS_PANE, WHITE, pilasters
from khreshchatyk_south import at, corbels, erker, facade, hood, hull, ledge, pane, quad, rocks, street, words
from khreshchatyk_vasylkivska import gable
from kit import MASONRY, PALETTE, WINDOW, Frame, cells, dist, edges, ground, lerp, oriented
from maidan import GRANITE, ROOF, balcony, column, lowest, slope_roof
from khreshchatyk_baseina import glazed
from olimpiiska_kit import C, fronts_of, house, ring_of, roofline

# Read from the photographs of single houses.
PAINT = dict(yellowbrick="d9c48b", yellowarch="c4ab6c", hall="a8805f", slateblue="8ba1bd", teal="79b0a0", stalinbrick="9c8b74", tower="cfc3a2", peach="d6ac86",
             clay="b0705a", terracotta="c67f4e", salmon="d9957a", emerald="58a588", pistachio="c4c48c", seafoam="8fc0a4",
             aqua="4f8fa3", blush="c9a78f")
PALETTE.update({f"landmark_paint_ol_{k}": v for k, v in PAINT.items()})
C.update({k: f"landmark_paint_ol_{k}" for k in PAINT})
WALL, ARCHES, STONE = C["yellowbrick"], C["yellowarch"], C["ash"]


def disc(p, f, c, y, r, rim, glass=GLASS_PANE, w=0.06, width=0.16):
    """Round window with a raised rim."""
    if p.lod == 2:
        return
    n = 12 if p.lod == 0 else 6
    ring = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
    p.face([f(c + r * a, y + r * b, w) for a, b in ring], glass)
    for (a, b), (d, e) in zip(ring, ring[1:] + ring[:1]):
        k = r + width
        p.face([f(c + r * a, y + r * b, w + 0.08), f(c + k * a, y + k * b, w + 0.08), f(c + k * d, y + k * e, w + 0.08), f(c + r * d, y + r * e, w + 0.08)], rim)


# ------------------------------------------------------- Brodsky Synagogue, Shota Rustaveli 13

SYNAGOGUE = 45590766
D, PLINTH, UPPER, EAVES = 51.9, 53.5, 58.9, 65.2
PORCH = 8.0


def synagogue_plan():
    a, b, c, d = ring_of(SYNAGOGUE)
    f = Frame(d, a)
    L, deep = f.length, dist(c, d)
    main = [f.plan(L, -PORCH), f.plan(L, 4 - deep), f.plan(L - 4, -deep), f.plan(4, -deep), f.plan(0, 4 - deep), f.plan(0, -PORCH)]
    return f, main


def pairs(u0, u1, n, width=0.95, gap=0.45):
    step = (u1 - u0) / n
    return [q for i in range(n) for q in at([u0 + step * (i + 0.5) - (width + gap) / 2, u0 + step * (i + 0.5) + (width + gap) / 2], width)]


def synagogue_side(p, f, rich):
    """Long wall: paired round-headed windows on two floors between banded piers, three gables."""
    L, n = f.length, 8
    u0, u1 = 8.0, L - 8.0
    step = (u1 - u0) / n
    quad(p, f, 0, L, lowest(f.plan(0), f.plan(L)), PLINTH, STONE)
    for a, b, cols in ((0, u0, at([2.4, 5.6], 1.05)), (u0, u1, pairs(u0, u1, n)), (u1, L, at([L - 5.9, L - 2.3], 1.05))):
        facade(p, f, a, b, [(PLINTH, UPPER, cols, PLINTH + 0.9, UPPER - 1.5, "arch"), (UPPER, EAVES, cols, UPPER + 1.1, EAVES - 2.4, "arch")], WALL, ARCHES)
    ledge(p, f, 0, L, PLINTH - 0.2, 0.4, 0.3, STONE)
    ledge(p, f, 0, L, UPPER - 0.1, 0.3, 0.22, ARCHES)
    ledge(p, f, 0, L, EAVES - 0.25, 0.8, 0.65, STONE)
    corbels(p, f, 0.2, L - 0.2, EAVES - 0.8, 0.55, 0.25, 0.5, 0.3, ARCHES)
    if not rich:
        return
    corbels(p, f, u0 + 0.4, u1 - 0.4, UPPER - 0.6, 0.5, 0.22, 0.4, 0.16, ARCHES)
    piers = [u0 + step * i for i in range(n + 1)]
    pilasters(p, f, [0.45, *piers, L - 0.45], 0.8, PLINTH + 0.1, EAVES - 0.7, 0.3, WALL, cap=False)
    if p.lod == 0:
        for u in piers:
            for y in (PLINTH + 0.4, UPPER + 1.9):
                p.box(f, u - 0.42, u + 0.42, y, y + 0.6, 0.3, 0.38, STONE, "b")
        for a, b in cells(0.4, L - 0.4, 15, 1.0):
            pane(p, f, a, b, max(ground(*f.plan(a, 0.4)), ground(*f.plan(b, 0.4))) + 0.5, PLINTH - 0.4)
    for i in range(n):
        c = u0 + step * (i + 0.5)
        hood(p, f, c - 1.25, c + 1.25, EAVES - 2.9, 1.6, ARCHES, 0.25, 0.22)
        disc(p, f, c, EAVES - 1.75, 0.3, ARCHES, w=0.1)
    if p.lod < 2:
        for c, half in ((u0 + step / 2, 1.3), ((u0 + u1) / 2, 1.8), (u1 - step / 2, 1.3)):
            y = EAVES + 0.5
            line = [(c - half, y + 0.9), (c - half * 0.7, y + 1.0), (c, y + half * 1.5), (c + half * 0.7, y + 1.0), (c + half, y + 0.9)]
            gable(p, f, y, line, 0.6, WALL, STONE, 0.3)
            disc(p, f, c, y + half * 0.62, half * 0.26, ARCHES, ROOF, 0.32)
            for u in (c - half, c + half):
                p.box(f, u - 0.22, u + 0.22, y, y + 1.5, -0.3, 0.4, STONE, "u")


def synagogue_front(p, f):
    """Upper wall over the porch: a tall middle with the rose window under one wide arch."""
    L, w = f.length, -PORCH
    g = Frame(f.plan(0, w), f.plan(L, w))
    lo, hi, y = L / 2 - 4.0, L / 2 + 4.0, D + 6.0
    for a, b in ((0, lo), (hi, L)):
        c = (a + b) / 2
        facade(p, g, a, b, [(y, EAVES, pairs(a, b, 1), UPPER + 1.1, EAVES - 2.4, "arch")], WALL, ARCHES)
        hood(p, g, c - 1.25, c + 1.25, EAVES - 2.9, 1.6, ARCHES, 0.25, 0.2)
        ledge(p, g, a, b, EAVES - 0.25, 0.8, 0.65, STONE)
        corbels(p, g, a + 0.2, b - 0.2, EAVES - 0.8, 0.55, 0.25, 0.5, 0.3, ARCHES)
    top, c = EAVES + 3.4, L / 2
    p.box(g, lo, hi, y, top, -4.0, 0.35, WALL, "uf", ROOF)
    m = Frame(g.plan(lo, 0.35), g.plan(hi, 0.35))
    if p.lod == 2:
        quad(p, m, 0, m.length, y, top, WALL)
        pane(p, m, 1.6, 6.4, UPPER + 0.4, EAVES)
    else:
        p.arch(m, 0, m.length, y, top, 1.4, 6.6, EAVES - 2.9, WALL, 0.7, ARCHES, None, 12, UPPER + 0.4)
        quad(p, m, 1.4, 6.6, UPPER + 0.4, EAVES - 0.25, ARCHES, -0.7)
        for k in (2.3, 1.75):
            hood(p, m, 4 - k - 0.35, 4 + k + 0.35, EAVES - 2.9, k + 0.35, (ARCHES, STONE)[k < 2], 0.25, 0.14 if k > 2 else -0.5, n=12)
        disc(p, m, 4, EAVES - 2.3, 1.15, STONE, w=-0.6, width=0.25)
        for a, b in at([2.6, 4.0, 5.4], 0.85):
            pane(p, m, a, b, UPPER + 0.8, UPPER + 2.3, -0.64)
        if p.lod == 0:
            for i in range(8):
                t = math.pi * i / 8
                p.beam(m(4 - 1.1 * math.cos(t), EAVES - 2.3 - 1.1 * math.sin(t), -0.5), m(4 + 1.1 * math.cos(t), EAVES - 2.3 + 1.1 * math.sin(t), -0.5), 0.06, STONE)
            for a, b in cells(0.5, m.length - 0.5, 14, 0.24):
                p.box(m, a, b, top - 2.0, top - 0.8, 0, 0.2, ARCHES, "b")
    ledge(p, m, 0, m.length, top - 0.5, 0.8, 0.6, STONE)
    for a in (0, m.length - 0.7):
        p.box(m, a, a + 0.7, y, top - 0.5, 0, 0.16, WALL, "btu")


def synagogue_porch(p, f):
    """Low entrance block: two corner pavilions with walled-up doors, three arches on columns over steps."""
    L, c, floor = f.length, f.length / 2, D + 1.5
    left, right = 4.6, L - 4.6
    low, eave, top = lowest(f.plan(0), f.plan(L)), D + 6.4, D + 7.4
    for a, b in ((0, left), (right, L)):
        m = (a + b) / 2
        quad(p, f, a, b, low, top, WALL)
        if p.lod < 2:
            p.box(f, a, b, low, D + 3.2, 0, 0.1, STONE, "bu")
            p.box(f, m - 1.15, m + 1.15, low, D + 4.3, 0, 0.16, ARCHES, "bu")
            for i in range(5):
                u = m - 1.6 + 3.2 * i / 5
                p.box(f, u + 0.03, u + 0.61, D + 4.15 + 0.16 * (2 - abs(i - 2)), D + 5.0 + 0.16 * (2 - abs(i - 2)), 0, 0.2, STONE, "b")
            disc(p, f, m, eave + 0.5, 0.2, STONE, STONE)
        rocks(p, f, a + 0.05, m - 1.2, D + 2.0, D + 3.2, STONE, 0.6, 0.8, (0.12, 0.2))
        rocks(p, f, m + 1.2, b - 0.05, D + 2.0, D + 3.2, STONE, 0.6, 0.8, (0.12, 0.2))
        ledge(p, f, a, b, eave - 0.4, 0.4, 0.35, STONE)
        corbels(p, f, a + 0.1, b - 0.1, top - 0.5, 0.4, 0.2, 0.35, 0.14, WALL)
        ledge(p, f, a, b, top - 0.1, 0.35, 0.3, STONE)
    # The recess behind the arches.
    high = top + 1.1
    if p.lod == 2:
        quad(p, f, left, right, low, high, WALL)
        pane(p, f, c - 3.4, c + 3.4, floor, floor + 3.6)
    else:
        for u0, u1, half, spring in ((left, c - 2.05, 0.72, 2.9), (c - 2.05, c + 2.05, 1.65, 2.9), (c + 2.05, right, 0.72, 2.9)):
            m = (u0 + u1) / 2
            p.arch(f, u0, u1, floor, high, m - half, m + half, floor + spring, WALL, 0.9, ARCHES)
            hood(p, f, m - half, m + half, floor + spring, half, ARCHES, 0.3, 0.14)
        for u in (left + 0.12, c - 2.05, c + 2.05, right - 0.12):
            x, z = f.plan(u, 0.05)
            column(p, x, z, floor, floor + 2.95, 0.3, ARCHES, STONE, 8)
        quad(p, f, left, right, floor, floor + 5.0, ARCHES, -2.8)
        for m in (c - 2.9, c, c + 2.9):
            quad(p, f, m - 0.75, m + 0.75, floor, floor + 2.6, BROWN, -2.75)
            pane(p, f, m - 0.6, m + 0.6, floor + 1.0, floor + 2.4, -2.7)
        p.face([f(left, floor, 0), f(right, floor, 0), f(right, floor, -2.8), f(left, floor, -2.8)], GRANITE)
        p.face([f(left, floor + 5, -2.8), f(right, floor + 5, -2.8), f(right, floor + 5, 0), f(left, floor + 5, 0)], WALL)
        p.face([f(left, floor, 0), f(left, floor, -2.8), f(left, floor + 5, -2.8), f(left, floor + 5, 0)], ARCHES)
        p.face([f(right, floor, -2.8), f(right, floor, 0), f(right, floor + 5, 0), f(right, floor + 5, -2.8)], ARCHES)
        for u in (c - 2.45, c + 2.45):
            disc(p, f, u, floor + 4.6, 0.26, STONE, ARCHES)
    for i in range(5):
        p.box(f, left, right, low, floor - 0.3 * i, 0.4 * i, 0.4 * (i + 1), GRANITE, "bu")
    p.box(f, left, right, high - 0.05, high, -PORCH, 0, WALL, "uf", ROOF)
    corbels(p, f, left + 0.2, right - 0.2, high - 1.0, 0.42, 0.2, 0.6, 0.2, ARCHES)
    ledge(p, f, left - 0.1, right + 0.1, high - 0.4, 0.75, 0.45, STONE)
    words(p, "ЦЕНТРАЛЬНА СИНАГОГА", f, c, high - 1.5, 0.42, C["honey"], 0.3)


def synagogue(p):
    f, main = synagogue_plan()
    L, top = f.length, D + 7.4
    yard, cut, rear, cut2, rohn, _ = edges(main)
    synagogue_side(p, Frame(*rohn), True)
    synagogue_side(p, Frame(*yard), False)
    for e in (cut, rear, cut2):
        g = Frame(*e)
        m = 1 if g.length < 7 else 3
        quad(p, g, 0, g.length, lowest(*e), PLINTH, STONE)
        cols = cells(0.3, g.length - 0.3, m, 0.95)
        facade(p, g, 0, g.length, [(PLINTH, UPPER, cols, PLINTH + 0.9, UPPER - 1.5, "arch"), (UPPER, EAVES, cols, UPPER + 1.1, EAVES - 2.4, "arch")], WALL, ARCHES)
        ledge(p, g, 0, g.length, PLINTH - 0.2, 0.4, 0.3, STONE)
        ledge(p, g, 0, g.length, EAVES - 0.25, 0.8, 0.65, STONE)
        corbels(p, g, 0.2, g.length - 0.2, EAVES - 0.8, 0.55, 0.25, 0.5, 0.3, ARCHES)
        pilasters(p, g, [0.35, g.length - 0.35], 0.7, PLINTH, EAVES - 0.7, 0.2, WALL, cap=False)
    slope_roof(p, main, EAVES + 0.5, 5.5, 3.0, ROOF)
    synagogue_front(p, f)
    synagogue_porch(p, f)
    # Flanks of the porch: small arcade towards Rohnidynska, a blank wall towards number 15.
    for g, cols in ((Frame(f.plan(0, -PORCH), f.plan(0, 0)), cells(1.0, 6.4, 5, 0.75)), (Frame(f.plan(L, 0), f.plan(L, -PORCH)), [])):
        quad(p, g, 0, PORCH, lowest(g.plan(0), g.plan(PORCH)), D + 1.8, STONE)
        facade(p, g, 0, PORCH, [(D + 1.8, top, cols, D + 2.5, D + 4.9, "arch")], WALL, ARCHES)
        ledge(p, g, 0, PORCH, D + 6.0, 0.4, 0.35, STONE)
        ledge(p, g, 0, PORCH, top - 0.1, 0.35, 0.3, STONE)
    for a, b in ((0, 4.6), (L - 4.6, L)):
        p.box(f, a, b, top - 0.05, top, -PORCH, 0, WALL, "ulrfb", ROOF)


def synagogue_solid(p):
    f, main = synagogue_plan()
    L = f.length
    hull(p, main, EAVES + 0.5)
    slope_roof(p, main, EAVES + 0.5, 5.5, 3.0, "landmark_concrete")
    hull(p, [f.plan(L, 0), f.plan(L, -PORCH), f.plan(0, -PORCH), f.plan(0, 0)], D + 7.6)
    lo, hi = L / 2 - 4, L / 2 + 4
    hull(p, [f.plan(hi, 0.35 - PORCH), f.plan(hi, -4 - PORCH), f.plan(lo, -4 - PORCH), f.plan(lo, 0.35 - PORCH)], EAVES + 3.7)


# ------------------------------------------------------- former Kinopanorama, Shota Rustaveli 19

CINEMA = 45590728


def cinema(p):
    """Windowless brick hall with a white poster panel over a black two-storey base.

    shortcut: the slightly curved street wall is drawn straight.
    """
    ring, brick, y0 = ring_of(CINEMA), C["hall"], 52.4
    front = fronts_of(CINEMA)[0]
    f = Frame(*front)
    L, base, top = f.length, y0 + 7.0, y0 + 14.4
    windows = [(1.0, 2.8), (4.7, 6.6), (7.9, 9.8), (11.0, 12.9), (14.2, 15.9), (17.4, 19.0)]
    quad(p, f, 0, L, base + 2.4, top, brick)
    facade(p, f, 0, L, [(base, base + 2.4, windows, base + 0.5, base + 2.2, None)], brick)
    if p.lod < 2:
        p.box(f, 4.2, 16.4, base + 2.4, y0 + 12.4, 0, 0.14, WHITE, "b")
        ledge(p, f, 4.0, 16.6, y0 + 12.2, 0.4, 0.4, WHITE)
        for a, b in zip((4.2, 6.6, 9.8, 12.9, 15.9), (4.7, 7.9, 11.0, 14.2, 16.4)):
            p.box(f, a, b, base + 0.2, base + 2.4, 0, 0.14, WHITE, "b")
    ledge(p, f, 0, L, top - 0.7, 0.9, 0.35, C["stone"])
    if p.lod == 0:
        for u, _ in cells(0.6, L - 0.6, 7, 0):
            p.box(f, u - 0.2, u + 0.2, top + 0.1, top + 0.8, -0.3, 0.1, C["stone"], "u")
    p.box(f, 0, L, y0 + 6.3, base, 0, 0.9, C["pearl"], "b")
    quad(p, f, 0, L, y0 + 3.5, y0 + 6.3, BLACK)
    pane(p, f, 0.6, L - 0.6, y0 + 4.0, y0 + 5.9, 0.03, 12)
    street(p, f, y0 + 3.5, BLACK, [
        (0, 3.8, "shop", dict(awning=AWNING_GREEN)), (3.8, 7.6, "shop", dict(awning=AWNING_GREEN, door=True)), (7.6, 9.6, "door", dict(leaf=WHITE)),
        (9.6, 12.2, "wall"), (12.2, 16.2, "shop", dict(door=True)), (16.2, L, "shop")])
    for e in edges(ring):
        if e != front:
            p.wall(*e, lowest(*e), top + 0.2, brick)
            if p.lod < 2 and dist(*e) > 10:
                g = Frame(*e)
                pilasters(p, g, [g.length * i / 5 for i in range(1, 5)], 0.6, lowest(*e), top - 0.4, 0.25, brick, cap=False)
    slope_roof(p, ring, top + 0.2, 0.5, 0.15, ROOF)


# ------------------------------------------------------- houses with a skyline of their own


def dressed(way, spec, extra):
    """A house from its spec plus what the spec cannot say: extra(p, front frames, resolved spec)."""
    def build(p):
        o = house(p, way, **spec)
        if p.lod < 2:
            extra(p, [Frame(*e) for e in fronts_of(way)], o)
    return build, lambda p: hull(p, ring_of(way), roofline(way, spec))


def towers_34(p, frames, o):
    """Slate-blue strips that end in turrets above the eaves, a stair bay with a round window, the brewery emblem."""
    top, y, blue = o["eaves"], o["base"] + o["low_height"], C["slateblue"]
    f = frames[1]
    L = f.length
    for k in (0.12, 1, 3, 5, 6, 8, 10, 10.88):
        u = L * k / 11
        p.box(f, u - 0.38, u + 0.38, y - 0.4, top + 1.7, 0, 0.3, blue, "bu")
        p.box(f, u - 0.5, u + 0.5, top + 1.7, top + 2.3, -0.7, 0.42, blue)
        p.box(f, u - 0.38, u + 0.38, top + 0.2, top + 1.7, -0.6, 0.02, blue, "ufb")
    for a, b in ((0.12, 1), (5, 6), (10, 10.88)):
        p.box(f, L * a / 11, L * b / 11, top + 0.2, top + 1.3, -0.5, 0.12, blue, "u")
    disc(p, f, L * 5.5 / 11, top + 0.1, 0.5, C["white"], w=0.72)
    c = L * 0.5 / 11
    p.box(f, c - 1.2, c + 1.2, y + 1.0, y + 5.4, 0, 0.12, blue, "b")
    disc(p, f, c, y - 0.7, 0.75, C["green"], C["butter"], 0.1, 0.45)
    g = frames[0]
    for u in (0.4, g.length / 2, g.length - 0.4):
        p.box(g, u - 0.38, u + 0.38, y - 0.4, top + 1.7, 0, 0.3, blue, "bu")
        p.box(g, u - 0.5, u + 0.5, top + 1.7, top + 2.3, -0.7, 0.42, blue)
        p.box(g, u - 0.38, u + 0.38, top + 0.2, top + 1.7, -0.6, 0.02, blue, "ufb")


def gables_9(p, frames, o):
    """Three steep gables with rosettes, wide balconies across the side axes."""
    f, top = frames[0], o["eaves"]
    y, L, wall, trim = o["base"] + o["low_height"], f.length, C[o["wall"]], C[o["trim"]]
    for k in (2.5, 3.5, 4.5):
        c, half = L * k / 7, L / 14 - 0.05
        gable(p, f, top - 0.3, [(c - half, top + 0.3), (c, top + 4.4), (c + half, top + 0.3)], 2.6, wall, C["tile"], 0.75)
        for s in (-1, 1):
            p.beam(f(c + s * (half + 0.15), top + 0.3, 0.75), f(c, top + 4.6, 0.75), 0.45, C["wine"])
        disc(p, f, c, top + 1.4, 0.35, trim, w=0.78, width=0.3)
        for j in range(3):
            p.box(f, c - 0.55 + 0.1 * j, c + 0.55 - 0.1 * j, y + o["pitch"] * (j + 1) - 0.75, y + o["pitch"] * (j + 1) - 0.25, 0, 0.14, trim, "b")
    for k in (2, 3, 4, 5):
        u = L * k / 7
        p.box(f, u - 0.35, u + 0.35, y, top - 0.2, 0, 0.22, C["rose"], "bu")
    for j in range(o["floors"] - 1):
        for u in (L / 7, L * 6 / 7):
            balcony(p, f, u, 4.4, y + o["pitch"] * j + 0.1, BLACK, trim, 1.0)


def balconies(*rows, then=None):
    """Balconies wider than one axis: (position 0..1, width, upper storeys, kind) on the first front."""
    def extra(p, frames, o):
        f = frames[0]
        for at_, width, floors, kind in rows:
            for k in floors:
                v = o["base"] + o["low_height"] + o["pitch"] * k + 0.1
                if kind == "iron":
                    balcony(p, f, f.length * at_, width, v, BLACK, C["stone"], 1.0)
                else:
                    glazed(p, f, f.length * at_, width, v, 2.7, C[kind], BROWN if kind == "umber" else WHITE, 1.0)
        if then:
            then(p, f, o)
    return extra


def crown_38(p, f, o):
    """Wine-red attic floors at the sides, a stepped middle with a steel arc over the terrace."""
    L, top, y = f.length, o["eaves"], o["eaves"] - o["pitch"]
    for a, b in ((0.3, L * 0.27), (L * 0.73, L - 0.3)):
        p.box(f, a, b, y + 0.2, top + 0.5, 0, 0.3, C["wine"], "b")
        g = Frame(f.plan(a, 0.32), f.plan(b, 0.32))
        for l, r in cells(0.2, g.length - 0.2, 3, 1.05):
            pane(p, g, l, r, y + 0.9, y + 2.4)
            hood(p, g, l, r, y + 2.4, 0.5, C["cream"], 0.22, 0.1)
    for a, b, h in ((0.29, 0.71, 1.2), (0.38, 0.62, 2.0)):
        p.box(f, L * a, L * b, top + 0.3, top + h, -2.0, 0.15, C[o["trim"]], "u")
    arc = [(L * (0.27 + 0.46 * i / 8), top + 2.4 + 1.5 * math.sin(math.pi * i / 8)) for i in range(9)]
    for q, r in zip(arc, arc[1:]):
        for w in (0.6, -1.2, -3.0):
            p.beam(f(*q, w), f(*r, w), 0.09, C["graphite"])
    for q in arc:
        p.beam(f(*q, 0.6), f(*q, -3.0), 0.08, C["graphite"])
        p.beam(f(q[0], top + 0.4, -1.2), f(*q, -1.2), 0.08, C["graphite"])


def bay_29(p, f, o):
    """Faceted bay window through three floors over the entrance."""
    erker(p, f, f.length * 0.5, 4.0, 1.2, 1.2, o["base"] + o["low_height"] + o["pitch"], 4, o["pitch"], C[o["wall"]], C[o["trim"]], rail=False)


def bay_23(p, f, o):
    """Shallow bay in the middle under a stepped gable."""
    c, top = f.length / 2, o["eaves"]
    erker(p, f, c, 5.0, 1.0, 1.0, o["base"] + o["low_height"] + o["pitch"], 3, o["pitch"], C[o["wall"]], C[o["trim"]], rail=False)
    for half, h in ((5.6, 1.4), (3.4, 2.4)):
        p.box(f, c - half, c + half, top + 0.3, top + h, -0.8, 0.12, C[o["wall"]], "u")


# ------------------------------------------------------- office tower, Shota Rustaveli 39/41

TOWER = 45590739


def tower(p):
    """Eighteen cream storeys: close vertical fins on the long sides, blank ends split by a slot of balconies."""
    ring, y, top, wall = ring_of(TOWER), 57.0, 57.0 + 17 * 3.3, C["tower"]
    fronts = fronts_of(TOWER)
    for e in edges(ring):
        f = Frame(*e)
        L, n = f.length, max(1, round(f.length / 3.0))
        if e in fronts:
            street(p, f, y, C["stone"], [(L * i / 6, L * (i + 1) / 6, "door" if i == 3 else "shop", dict() if i == 3 else dict(fascia=None)) for i in range(6)])
        else:
            quad(p, f, 0, L, lowest(*e), y, C["stone"])
        if L < 20:
            c = L / 2
            quad(p, f, 0, L, y, top + 1.0, wall)
            pane(p, f, c - 1.2, c + 1.2, y, top, 0.03)
            for k in range(17 if p.lod == 0 else 0):
                p.box(f, c - 1.2, c + 1.2, y + 3.3 * k, y + 3.3 * k + 1.0, 0, 0.12, C["stone"], "blr")
            continue
        grid = dict(floors=17, uv=[(0, 0), (n, 0), (n, 17), (0, 17)])
        if p.lod == 2:
            quad(p, f, 0, L, y, top + 1.0, wall, style=MASONRY, **grid)
            continue
        quad(p, f, 0, L, y, top, GLASS_PANE, style=WINDOW, **grid)
        for k in range(18):
            v = y + 3.3 * k
            p.box(f, 0, L, v - 0.5, min(v + 0.9, top), 0, 0.3, wall, "blr")
        for i in range(n + 1):
            u = min(max(L * i / n, 0.16), L - 0.16)
            p.box(f, u - 0.16, u + 0.16, y - 0.5, top + 0.6, 0, 0.7, wall, "bu")
        p.box(f, 0, L, top, top + 1.0, -0.3, 0.75, wall, "b")
    p.cap(ring, top + 0.1, ROOF)
    if p.lod < 2:
        mid = tuple(sum(q[k] for q in ring) / 4 for k in (0, 1))
        p.prism([lerp(q, mid, 0.45) for q in ring], top, top + 3.4, C["pearl"], ROOF)


# ------------------------------------------------------- Budynok Kino, Saksahanskoho 6

CINEMA_HOUSE = 45590734


def hall_ring():
    return [(-406.5, 950.0), (-406.5, 980.0), (-372.0, 980.0), (-372.0, 950.0)]


def cinema_house(p):
    """Dark glazed foyer between bronze mullions along the street, the blank box of the hall behind it.

    shortcut: only aerial photographs were at hand, the relief at the entrance is left out.
    """
    ring, stone = ring_of(CINEMA_HOUSE), C["stone"]
    front, y, top = fronts_of(CINEMA_HOUSE)[0], 54.6, 62.2
    f = Frame(*front)
    L, n = f.length, 10
    for i in range(n):
        a, b = L * i / n, L * (i + 1) / n
        head = min(y, max(ground(*f.plan(a, 0.4)), ground(*f.plan(b, 0.4))) + 4.2)
        street(p, f, head, stone, [(a, b, "door", dict(width=2.6)) if i in (2, 3) else (a, b, "shop", dict(fascia=None, pier=0.25)) if i < 7 else (a, b, "wall")])
        if head < y - 0.01:
            quad(p, f, a, b, head, y, stone)
    m = 28
    quad(p, f, 0, L, y, top, GLASS_PANE, style=WINDOW, floors=3, uv=[(0, 0), (m, 0), (m, 3), (0, 3)])
    if p.lod < 2:
        for i in range(0, m + 1, 1 if p.lod == 0 else 4):
            u = min(max(L * i / m, 0.08), L - 0.08)
            p.box(f, u - 0.08, u + 0.08, y, top, 0, 0.3, C["umber"], "btu")
        for k in range(1, 3):
            v = y + (top - y) * k / 3
            p.box(f, 0, L, v - 0.12, v + 0.12, 0, 0.14, C["umber"], "blr")
        p.box(f, 0, L, y - 0.35, y, 0, 0.7, stone, "b")
        words(p, "БУДИНОК КІНО", f, L * 0.3, top + 0.2, 0.75, C["graphite"], 0.6)
    p.box(f, 0, L, top, top + 1.2, -0.3, 0.5, stone, "b")
    for e in edges(ring):
        if e != front:
            p.wall(*e, lowest(*e), top + 1.2, stone)
    p.cap(ring, top + 1.0, ROOF)
    p.prism(oriented(hall_ring()), top + 1.0, top + 5.2, C["pearl"], ROOF)


def cinema_house_solid(p):
    hull(p, ring_of(CINEMA_HOUSE), 63.2)
    hull(p, oriented(hall_ring()), 67.4)


# ------------------------------------------------------- smaller additions


def slits_11(p, frames, o):
    """Saw-toothed hall wall with tall slits."""
    teeth = [e for e in edges(ring_of(45592391)) if 2.0 < dist(*e) < 2.3 and Frame(*e).w[1] > 0.9]
    for e in teeth:
        g = Frame(*e)
        pane(p, g, 0.75, g.length - 0.45, o["base"] + 8.0, o["base"] + 14.5, 0.03)


def art_nouveau_12(p, f, o):
    """White corner strips with brick-red bands under round gables, twin bay windows in the middle."""
    L, top, y = f.length, o["eaves"], o["base"] + o["low_height"]
    for a, b in ((0, L / 7), (L * 6 / 7, L)):
        c = (a + b) / 2
        for u in (a + 0.3, b - 0.3):
            p.box(f, u - 0.3, u + 0.3, y, top, 0, 0.2, C["white"], "bu")
        p.box(f, c - 0.3, c + 0.3, y + 0.8, top - 0.8, 0, 0.14, C["clay"], "b")
    for c in (L * 6 / 14, L * 8 / 14):
        erker(p, f, c, 3.7, 1.1, 1.1, y + 0.2, 5, o["pitch"], C["white"], C["white"], (1, 1, 1), rail=False)
    for u in (3.5, 10.5):
        for k in range(o["floors"] - 1):
            c, v = L * u / 14, y + o["pitch"] * k + 0.1
            for s in (-1, 1):
                p.box(f, c + s * L / 28 - 0.25, c + s * L / 28 + 0.25, v + 0.7, v + o["pitch"] - 0.6, 0, 0.08, C["clay"], "b")
            balcony(p, f, c, 2.3, v, BROWN, C["stone"], 0.95)


ESPLANADNA_34 = dict(style="tenement", wall="butter", trim="slateblue", low="butter", groups=[(3, 3), (1, 2, 2, 1, 2, 2, 1), None], crowns=("flat",), decor="courses",
                     balconies=((1, (0, 1, 2), "iron", 2.7), (8, (0, 1, 2), "iron", 2.7)), chimneys=True)
RUSTAVELI_9 = dict(style="tenement", floors=5, wall="butter", trim="white", low="stone", groups=(2, 1, 1, 1, 2), crowns=("ledge", "arch", "ledge", "arch"),
                   decor="courses corbels rusticated aprons", roof="tile", mansard=2.4)
RUSTAVELI_23 = dict(style="tenement", wall="pearl", trim="ash", low="ash", groups=(1, 3, 2, 3, 1), crowns=("flat", None), decor="aprons rusticated", cornice=0.9)
RUSTAVELI_27 = dict(style="tenement", wall="seafoam", trim="white", low="sage", groups=(1, 3, 1, 3), crowns=("ledge", "flat"), decor="rusticated pilasters")
RUSTAVELI_29 = dict(style="tenement", wall="lemon", trim="white", groups=(2, 3, 2), crowns=("flat",), decor="courses aprons", crests=((0.5, 2.0, "gable"),))
RUSTAVELI_34 = dict(style="tenement", floors=5, low_height=4.6, pitch=4.1, wall="coral", trim="white", low="ash", groups=(1, 2, 1, 2, 1), crowns=("flat", "flat", "ledge", "flat"),
                    decor="pilasters courses corbels", crests=((0.5, 1.6, "block"),))
RUSTAVELI_38 = dict(style="tenement", floors=6, low_height=4.8, pitch=4.0, wall="sand", trim="cream", low="stone", groups=(2, 3, 2), crowns=("ledge", "flat", "flat", "arch", None),
                    decor="courses pilasters corbels", balconies=())
SAKSAHANSKOHO_12 = dict(style="tenement", floors=7, low_height=4.4, pitch=3.5, wall="teal", trim="white", low="clay", groups=(2, 3, 4, 3, 2), crowns=("flat",), decor="courses",
                        crests=((0.0, 2.1, "arc"), (0.5, 3.6, "arc"), (1.0, 2.1, "arc")))
RUSTAVELI_11 = dict(style="office", wall="tower", trim="tower", low="graphite", decor="", clutter=False)
SAKSAHANSKOHO_10 = dict(style="tenement", floors=5, low_height=4.6, pitch=3.9, wall="teal", trim="white", low="teal", groups=[(4, 1, 3, 5), (3, 1, 3)],
                        crowns=("ledge", "flat", None, None), decor="courses pilasters", balconies=((1, (3,), "iron"),))

MODELED = {
    SYNAGOGUE: (synagogue, synagogue_solid),
    CINEMA: (cinema, 67.1),
    TOWER: (tower, 114.1),
    CINEMA_HOUSE: (cinema_house, cinema_house_solid),
    45592391: dressed(45592391, RUSTAVELI_11, slits_11),
    45591618: dressed(45591618, SAKSAHANSKOHO_12, balconies(then=art_nouveau_12)),
    45590756: dressed(45590756, ESPLANADNA_34, towers_34),
    47172492: dressed(47172492, RUSTAVELI_9, gables_9),
    45590727: dressed(45590727, RUSTAVELI_23, balconies((0.25, 6.8, (0, 1, 2, 3), "iron"), (0.75, 6.8, (0, 1, 2, 3), "iron"), then=bay_23)),
    45590741: dressed(45590741, RUSTAVELI_27, balconies((0.31, 7.4, (0,), "iron"), (0.31, 4.2, (1, 3), "pearl"), (0.31, 4.2, (2,), "umber"), (0.31, 4.2, (4,), "iron"))),
    45590742: dressed(45590742, RUSTAVELI_29, balconies((0.12, 2.6, (0, 1, 2, 3), "iron"), (0.86, 3.2, (0, 1, 2, 3), "iron"), then=bay_29)),
    356792: dressed(356792, RUSTAVELI_34, balconies((2 / 7, 4.6, (0, 1, 3), "iron"), (2 / 7, 4.6, (2,), "white"), (5 / 7, 4.6, (0, 1, 2, 3), "iron"))),
    45591634: dressed(45591634, RUSTAVELI_38, balconies((0.12, 3.4, (0, 2), "umber"), (0.12, 3.4, (1, 3), "iron"), (0.88, 3.4, (2, 3), "umber"), (0.88, 3.4, (0, 1), "iron"),
                                                        then=crown_38)),
    45591639: dressed(45591639, SAKSAHANSKOHO_10, balconies((2 / 13, 5.0, (0,), "white"), (2 / 13, 5.0, (1, 2, 3), "iron"), (6.5 / 13, 3.6, (0,), "umber"),
                                                            (6.5 / 13, 3.6, (1, 2, 3), "iron"))),
}
