"""Lane behind Khreshchatyk 27, from the cinema down to the yard at the arch of 27-A.

Plan coordinates u, w and all levels are those of druzhba.py. Sizes of the small houses, which OpenStreetMap does not
map, are read from street photographs of 2015.
"""

import math

import druzhba as hill
from khreshchatyk_central import F25, cheek, steps
from khreshchatyk_kit import (AWNING, BLACK, BRICK, BROWN, CREAM, GLASS_PANE, GREEN, GREY, OCHRE, PINK, RED, SAND, WHITE)
from khreshchatyk_south import balusters, chimneys, corbels, facade, ledge, pane, quad
from kit import PALETTE, Frame, Part, cells, dist, edges, ground, oriented
from maidan import METAL, balcony, cornice, lowest, slope_roof

COLORS = dict(blush="cfaaa0", slate="565b58", teal="2a8580", door="6d7779", tile="c08058", cream="d9d0bd", olive="8d8468", rust="96694c")
PALETTE.update({f"landmark_paint_yard_{k}": v for k, v in COLORS.items()})
BLUSH, SLATE, TEAL, DOOR, TILE, PALE, OLIVE, RUST = (f"landmark_paint_yard_{k}" for k in COLORS)
CONCRETE, PAVING = "landmark_concrete", "landmark_paving"
ROOF_27 = 75.0  # podium of number 27 in khreshchatyk_south.py
ABOVE = 0.43  # footway over the terrain, PAVEMENT in druzhba_ground.py
f = F25


def level(u, w):
    return ground(*f.plan(u, w))


def block(p, u0, u1, w0, w1, top, mat, roof=None, low=None):
    ring = [f.plan(*q) for q in ((u0, w0), (u1, w0), (u1, w1), (u0, w1))]
    p.prism(oriented(ring), lowest(*ring) if low is None else low, top, mat, roof or mat)


def split(a, b, step):
    n = max(1, round((b - a) / step))
    return [a + (b - a) * k / n for k in range(n + 1)]


def wall(p, line, rise, thick, mat, cope=None, over=None):
    """Wall that follows the ground, or the heights that over(u, w) gives."""
    tops = [(over(*q) if over else level(*q)) + rise for q in line]
    lows = [min(level(u + a, w + b) for a, b in ((0, 0.6), (0, -0.6), (0.6, 0), (-0.6, 0))) - 1 for u, w in line]
    cheek(p, [f.plan(*q) for q in line], tops, lows, thick, mat, False, cope)


def fence(p, line, height, mat, rise=0.0, step=0.22, post=2.6, spikes=False):
    """Bars between two rails; the far levels keep the posts and the rails."""
    for (u0, w0), (u1, w1) in zip(line, line[1:]):
        length = math.dist((u0, w0), (u1, w1))
        at = lambda t, h: (lambda u, w: (f.plan(u, w)[0], level(u, w) + rise + h, f.plan(u, w)[1]))(u0 + (u1 - u0) * t, w0 + (w1 - w0) * t)
        if p.lod == 2:
            continue
        posts = split(0, 1, post / length)
        for t in posts:
            p.beam(at(t, 0), at(t, height + 0.08), 0.09, mat)
        for a, b in zip(posts, posts[1:]):
            for h in (0.15, height - 0.12):
                p.beam(at(a, h), at(b, h), 0.05, mat, 3)
            if p.lod == 0:
                for t in split(a, b, step / length)[1:-1]:
                    p.beam(at(t, 0.1), at(t, height + (0.15 if spikes else 0)), 0.03, mat, 3)


def lane(p):
    """Kerbs, walls and fences along the drive."""
    road = lambda u, w: hill.lane(u)
    wall(p, [(u, 39.5) for u in split(62, 139, 6)], 0.16, 0.3, CONCRETE, over=road)
    wall(p, [(u, 33.2) for u in split(62, hill.GARAGE[0], 6)], 0.36, 0.45, CONCRETE, over=road)
    for a, b in ((hill.LEDGE[0], hill.GARDEN[0]), (hill.GARDEN[1], hill.POLICE[0])):
        wall(p, [(u, 33.1) for u in split(a, b, 5)], 0.25, 0.35, CONCRETE, over=road)
    wall(p, [(hill.LEDGE[0], w) for w in (hill.LEDGE[1], 33.1)], 0.25, 0.3, CONCRETE, over=road)
    wall(p, [(u, 34.8) for u in split(160.1, 202, 6)], 0.4, 0.3, CONCRETE)
    # Low wall with a fence in front of the podium of 27, red posts on the kerb.
    line = [(u, 42.2) for u in split(77, 108, 5)]
    wall(p, line, 0.95, 0.35, CONCRETE)
    fence(p, line, 1.9, BLACK, 0.95)
    if p.lod < 2:
        for u in split(80, 109, 2.4):
            y = hill.lane(u) + 0.1
            p.beam(f(u, y, 39.95), f(u, y + 1.0, 39.95), 0.1, RED)
    wall(p, [(112, 42.1), (112, 43.4)], 1.0, 0.45, CONCRETE, over=road)
    # Wall above the yard of 27-A: rough concrete, then taller and plastered with a white coping.
    wall(p, [(u, 42.1) for u in split(109, 127, 5)], 1.0, 0.45, CONCRETE, over=road)
    wall(p, [(u, 42.1) for u in split(127, 145.6, 5)], 1.55, 0.5, PINK, WHITE, road)
    # Gate across the end, with the yard of number 29 behind it.
    gate = [(hill.ARCH, 35.0), (hill.ARCH, 38.2), (hill.ARCH, 41.4), (hill.ARCH + 0.1, 44.5)]
    fence(p, gate, 2.2, BLACK, 0.28, 0.16, 3.2, True)
    if p.lod == 0:
        g = Frame(f.plan(hill.ARCH - 0.05, 35), f.plan(hill.ARCH - 0.05, 44.5))
        for u in (4.8, 7.6):
            y = hill.lane(150) + 1.1
            for side in (Frame(g.p, g.plan(g.length)), Frame(g.plan(g.length), g.p)):
                c = u if side.u[0] * g.u[0] + side.u[1] * g.u[1] > 0 else g.length - u
                quad(p, side, c - 0.3, c + 0.3, y, y + 0.42, WHITE, 0.08)
                quad(p, side, c - 0.3, c + 0.3, y + 0.08, y + 0.34, RED, 0.09)
    # Waste containers at the upper kerb.
    for u in (81.0, 83.0):
        y = hill.lane(u)
        if p.lod < 2:
            p.box(f, u - 0.8, u + 0.8, y + 0.2, y + 1.2, 33.6, 34.7, GREY, "u")
            p.box(f, u - 0.85, u + 0.85, y + 1.2, y + 1.32, 33.55, 34.75, DOOR, "u")


def garage(p):
    """Underground garage of 27-B in a concrete front, and the terrace of the house above it."""
    u0, u1, front, floor = hill.GARAGE
    end, edge, deck = hill.DECK
    top = floor + 3.7
    block(p, u0, u1, edge, front, top, CONCRETE, PAVING)
    quad(p, f, u0 + 2.6, u1 - 3.4, floor, floor + 2.5, BROWN, front + 0.04)
    quad(p, f, u1 - 2.9, u1 - 1.3, floor, floor + 2.5, AWNING, front + 0.04)
    wall(p, [(u0 - 0.2, w) for w in (front - 0.2, 28.5, 32, 33.2)], 1.3, 0.5, CONCRETE, over=lambda u, w: level(u + 1, w))
    if p.lod == 0:
        for k in range(1, 5):
            p.box(f, u0 + 2.6, u1 - 3.4, floor + 0.5 * k, floor + 0.5 * k + 0.04, front, front + 0.07, BLACK, "blr")
        for x in (u0 + 2.4, u1 - 3.4):
            p.box(f, x, x + 0.2, floor, floor + 2.7, front, front + 0.12, CONCRETE, "bu")
        for w in (27.6, 30.4):
            for u in (u0 + 1.6, u1 - 0.8):
                y = level(u, w) + ABOVE
                p.lathe(*f.plan(u, w), [(0.18, y), (0.18, y + 0.9), (0, y + 1.0)], 8, GREEN)
                for k in (-0.3, 0.3):
                    p.beam(f(u + k, y, w + 0.3), f(u + k, y + 1.25, w + 0.3), 0.07, OCHRE)
                p.beam(f(u - 0.3, y + 1.25, w + 0.3), f(u + 0.3, y + 1.25, w + 0.3), 0.07, OCHRE)
    if p.lod < 2:
        for u, w in ((u0 + 0.6, 32.6), (u1 + 0.3, 32.0)):
            y = level(u, w)
            p.box(f, u - 0.6, u + 0.6, y, y + 0.85, w - 0.45, w + 0.45, CONCRETE, "u", "landmark_lawn")
    # Terrace with a notch for the stairs.
    a, b = hill.STATION[1], hill.LEDGE[0]
    ring = [f.plan(*q) for q in ((u0, 9.7), (end, 9.7), (end, edge), (b, edge), (b, 12.5), (a, 12.5), (a, edge), (u0, edge))]
    p.prism(oriented(ring), lowest(*ring), deck, CONCRETE, PAVING)
    # The slope beside it stands higher than the terrace.
    wall(p, [(u0 - 0.2, w) for w in (9.5, 13, 16.5, 20.2)], 0.4, 0.4, CONCRETE, over=lambda u, w: max(deck, level(u - 1, w)))
    wall(p, [(u, 9.5) for u in (u0 - 0.2, 92, 98, 104.6)], 0.4, 0.4, CONCRETE, over=lambda u, w: max(deck, level(u, w - 1)))
    if p.lod < 2:
        for line in (((u0, edge - 0.2), (a, edge - 0.2)), ((b, edge - 0.2), (end - 0.2, edge - 0.2)), ((end - 0.2, edge - 0.2), (end - 0.2, 9.9))):
            (c, v), (d, t) = line
            for h in (0.5, 1.0):
                p.beam(f(c, deck + h, v), f(d, deck + h, t), 0.06, WHITE)
            n = max(2, round(math.dist(*line) / 2.5))
            for k in range(n + 1):
                x, z = c + (d - c) * k / n, v + (t - v) * k / n
                p.beam(f(x, deck, z), f(x, deck + 1.0, z), 0.06, WHITE)


def station(p):
    """Transformer house with five steel doors, its ledge and railing, and the stairs up to the terrace."""
    u0, u1, w, top = hill.STATION
    end, edge = hill.LEDGE
    block(p, u0, u1, hill.DECK[1], w, top, BLUSH, SLATE)
    for a, b, q in ((u0, u1, w),):
        for y, h, out in ((top - 0.95, 0.16, 0.12), (top - 0.7, 0.22, 0.2), (top - 0.12, 0.14, 0.1)):
            p.box(f, a - out, b + out, y, y + h, q, q + out, WHITE, "b")
    side = Frame(f.plan(u1, w), f.plan(u1, hill.DECK[1]))
    p.box(side, 0, side.length, top - 0.95, top - 0.57, 0, 0.18, WHITE, "b")
    head = hill.ledge(u0) + 2.55
    for i, (a, b) in enumerate(((99.95, 101.4), (102.65, 104.4), (106.9, 108.35), (110.8, 112.2), (114.2, 115.4))):
        y = min(hill.ledge(a), hill.ledge(b)) - 0.1
        h = max(head - 0.25 * i, y + 2.3)
        quad(p, f, a - 0.5, b + 0.5, y, h + 1.25, WHITE, w + 0.03)
        quad(p, f, a, b, h + 0.05, h + 0.85, BLUSH, w + 0.05)
        quad(p, f, a, b, y, h, DOOR, w + 0.06)
        if p.lod:
            continue
        p.box(f, a - 0.1, b + 0.1, h, h + 0.07, w, w + 0.28, GREEN, "b")
        c = (a + b) / 2
        p.box(f, c - 0.015, c + 0.015, y + 0.1, h - 0.05, w, w + 0.08, BLACK, "btu")
        for l, r in ((a + 0.12, c - 0.1), (c + 0.1, b - 0.12)):
            for v in (0.3, 0.42, 0.54, h - y - 0.3, h - y - 0.42, h - y - 0.54):
                p.box(f, l, r, y + v, y + v + 0.04, w, w + 0.08, BLACK, "b")
        v = (y + h) / 2
        p.face([f(c - 0.2, v, w + 0.09), f(c + 0.2, v, w + 0.09), f(c, v + 0.36, w + 0.09)], "landmark_signage")
    if p.lod < 2:
        for a, b in ((105.3, 105.8), (109.3, 109.8), (113.0, 113.4)):
            quad(p, f, a, b, hill.ledge(a) + 0.6, top - 1.2, WHITE, w + 0.03)
    over = lambda u, w: hill.ledge(u)
    wall(p, [(u, edge) for u in split(u0 - 0.1, end, 4)], 0.06, 0.45, CONCRETE, over=over)
    cheek(p, [f.plan(u0, w), f.plan(u0, edge)], [hill.ledge(u0) + 0.75] * 2, [hill.ledge(u0) - 1.5] * 2, 0.35, CONCRETE)
    # Steps at the low end.
    foot, side = end + 2.6, (edge, hill.HUT[2] + 1.2)
    y = hill.ledge(end)
    low = level(foot + 0.3, 30) + 0.08
    steps(p, lambda t: [f.plan(foot + (end - foot) * t, v) for v in side], round((y - low) / hill.RISE), low, y, CONCRETE)
    for v in side:
        cheek(p, [f.plan(end, v), f.plan(foot, v)], [y + 0.06, low + 0.1], [low - 1.5] * 2, 0.3, CONCRETE)
    cheek(p, [f.plan(end, hill.HUT[2]), f.plan(end, side[1])], [y + 0.06] * 2, [low - 1.5] * 2, 0.4, CONCRETE)
    if p.lod < 2:
        line = [(u, hill.ledge(u)) for u in split(u0, end, 2.6)] + [(foot, low)]
        for (a, h), (b, g) in zip(line, line[1:]):
            p.beam(f(a, h + 0.95, edge), f(b, g + 0.95, edge), 0.07, RUST)
        for a, h in line:
            p.beam(f(a, h, edge), f(a, h + 0.95, edge), 0.07, RUST)
    # Stairs: two flights between walls, closed by a gate.
    a, b = u1, end
    bottom, deck = hill.ledge((a + b) / 2), hill.DECK[2]
    half = (bottom + deck) / 2
    n = round((deck - bottom) / 2 / 0.18)
    for w0, w1, y0, y1 in ((28.0, 21.0, bottom, half), (19.5, 12.5, half, deck)):
        steps(p, lambda t: [f.plan(u, w0 + (w1 - w0) * t) for u in (a, b)], n, y0, y1, CONCRETE)
    p.cap(oriented([f.plan(*q) for q in ((a, 21), (b, 21), (b, 19.5), (a, 19.5))]), half, CONCRETE)
    cheek(p, [f.plan(b + 0.15, v) for v in (28.1, 21, 19.5, 13.7)], [bottom + 0.8, half + 0.8, half + 0.8, deck + 0.3], [bottom - 3] * 4, 0.3, CONCRETE, True)
    if p.lod == 0:
        for u in split(a + 0.1, b - 0.1, 0.2):
            p.beam(f(u, bottom, 28.3), f(u, bottom + 2.2, 28.3), 0.035, BLACK, 3)
        for h in (0.2, 2.0):
            p.beam(f(a, bottom + h, 28.3), f(b, bottom + h, 28.3), 0.06, BLACK)


def hut(p):
    """Small house faced with broken slate, and the steps into the garden."""
    u0, u1, w, floor = hill.HUT
    u0 += 0.4
    top = floor + 3.3
    block(p, u0, u1, 22, w, top, SLATE)
    ring = oriented([f.plan(*q) for q in ((u0, 22), (u1, 22), (u1, w), (u0, w))])
    p.sweep(ring, top, [(0, 0), (0.3, 0.12), (0.45, 0.4), (0.45, 0.5), (-1.6, 0.85)], WHITE)
    p.cap([(x, z) for x, z in oriented([f.plan(*q) for q in ((u0 + 1.6, 23.6), (u1 - 1.6, 23.6), (u1 - 1.6, w - 1.6), (u0 + 1.6, w - 1.6))])], top + 0.85, BLACK)
    for a, b, lo in ((u0 + 1.2, u0 + 3.3, 0.2), (u1 - 1.5, u1 - 0.5, 0.5)):
        quad(p, f, a, b, floor + lo, floor + 2.75, BRICK, w + 0.03)
        if p.lod == 0:
            for u in split(a, b, 0.3):
                p.beam(f(u, floor + lo, w + 0.1), f(u, floor + 2.1, w + 0.1), 0.035, WHITE, 3)
            for h in (0.3, 0.8, 1.3, 2.0):
                p.beam(f(a, floor + lo + h, w + 0.1), f(b, floor + lo + h, w + 0.1), 0.035, WHITE, 3)
    for k in range(6):
        u = u0 + 4.3 + 0.98 * k
        quad(p, f, u, u + 0.5, floor + 2.0, floor + 2.7, GLASS_PANE, w + 0.03)
        if p.lod == 0:
            for a, b in ((u - 0.05, u), (u + 0.5, u + 0.55)):
                p.box(f, a, b, floor + 1.95, floor + 2.75, w, w + 0.1, CONCRETE, "b")
    if p.lod < 2:
        p.box(f, u0 + 3.5, u1 - 1.7, floor + 1.82, floor + 1.95, w, w + 0.14, WHITE, "b")
        p.box(f, u0 + 3.5, u1 - 1.7, floor + 0.15, floor + 0.35, w, w + 0.16, WHITE, "b")
        quad(p, f, u0 + 0.25, u0 + 1.0, floor + 2.0, floor + 3.1, AWNING, w + 0.04)
        for k in range(2):
            p.box(f, u0 + 0.9, u0 + 3.6, floor - 0.6, floor + 0.15 - 0.17 * k, w, w + 0.45 + 0.4 * k, SLATE, "bu")
    if p.lod == 0:
        for u, v, mat in ((126.4, 0.9, WHITE), (128.4, 0.7, WHITE), (129.6, 1.3, CREAM)):
            quad(p, f, u, u + 0.35, floor + v, floor + v + 0.45, mat, w + 0.04)
    wall(p, [(u1, w - 0.1), (hill.GARDEN[0], w - 0.1)], 0.15, 0.3, CONCRETE, over=lambda u, v: max(level(u, v - 0.5), level(u, v + 0.5)))
    a, b, w0, w1, n = hill.GARDEN
    p.wall(f.plan(a, w0), f.plan(b, w0), hill.garden(w0) - 0.6, hill.garden(w0), SLATE)
    steps(p, lambda t: [f.plan(u, w0 + (w1 - w0) * t) for u in (a, b)], n, hill.garden(w0), hill.garden(w1), SLATE)
    p.cap(oriented([f.plan(*q) for q in ((a, w1), (b, w1), (b, 29.2), (a, 29.2))]), hill.garden(w1), SLATE)
    for u in (a, b):
        cheek(p, [f.plan(u, w) for w in (w0, w1, 29.2)], [hill.garden(w) + 0.35 for w in (w0, w1, 29.2)],
              [hill.garden(w0) - 1] * 3, 0.35, CONCRETE)


HOUSE_3 = (152.0, 34.7), (159.9, 34.3), (159.0, 16.8), (142.7, 17.6), (143.0, 24.0), (151.4, 23.6)  # way 114572087


def police(p):
    """Pink two-storey house at the end of the lane, its yard and the green fence."""
    ring = oriented([f.plan(*q) for q in HOUSE_3])
    y0 = hill.POLICE[1]
    top, belt = y0 + 7.9, y0 + 3.9
    for a, b in edges(ring):
        g = Frame(a, b)
        n = max(1, round(g.length / 2.9))
        cols = cells(0.3, g.length - 0.3, n, 1.15)
        facade(p, g, 0, g.length, [(lowest(a, b), belt, cols, y0 + 1.0, y0 + 3.1, None), (belt, top, cols, belt + 0.9, belt + 2.9, "flat")],
               BLUSH, WHITE, WHITE, 0.2)
        ledge(p, g, 0, g.length, belt - 0.1, 0.3, 0.16, WHITE)
        corbels(p, g, 0.1, g.length - 0.1, top - 0.35, 0.45, 0.2, 0.25, 0.22, WHITE)
        if p.lod == 0:
            for l, r in cols:
                p.box(g, (l + r) / 2 - 0.14, (l + r) / 2 + 0.14, belt + 3.05, belt + 3.5, 0, 0.14, WHITE, "b")
    cornice(p, ring, top - 0.15, 0.5, 0.5, WHITE)
    slope_roof(p, ring, top + 0.35, 2.6, 1.2, BROWN)
    chimneys(p, f, [(155, -32), (155.5, -27), (156, -22), (148, -20.5)], top + 1.2, BRICK)
    g = Frame(f.plan(143.2, 23.9), f.plan(151.3, 23.6))
    quad(p, g, 3.6, 4.8, y0, y0 + 2.3, WHITE, 0.06)
    # Lean-to towards the gate.
    a, b = f.plan(150.2, 24), f.plan(150.2, 34.5)
    u0, u1, w0, w1 = 149.9, 152.1, 27.5, 34.6
    corner = lambda u, w, y: f(u, y, w)
    low, high = y0 + 2.3, y0 + 3.6
    p.face([corner(u0, w0, y0 - 1), corner(u0, w1, y0 - 1), corner(u0, w1, low), corner(u0, w0, low)], BLUSH)
    for w, flip in ((w1, 1), (w0, -1)):
        p.face([corner(u0, w, y0 - 1), corner(u1, w, y0 - 1), corner(u1, w, high), corner(u0, w, low)][::flip], BLUSH)
    p.face([corner(u0 - 0.25, w0, low - 0.1), corner(u0 - 0.25, w1 + 0.2, low - 0.1), corner(u1, w1 + 0.2, high), corner(u1, w0, high)], BROWN)
    # Yard fence on a low wall.
    line = [(hill.POLICE[0] - 0.1, 24.2), (hill.POLICE[0] - 0.1, 33.3)]
    wall(p, [line[0], (line[0][0], 28.5), line[1]], 0.5, 0.35, CONCRETE, over=lambda u, w: max(level(u - 0.6, w), y0))
    fence(p, [line[1], (149.9, 33.6)], 2.1, TEAL, 0.28, 0.2, 2.4)
    fence(p, line, 2.1, TEAL, 0.5, 0.2, 2.4)
    if p.lod < 2:
        for u in (145.6, 147.2, 149.0):
            p.lathe(*f.plan(u, 24.6), [(0.28, y0), (0.34, y0 + 0.5), (0, y0 + 0.5)], 7, TEAL)


def booth(p):
    """Store room with a ribbed steel roof at the foot of the wall."""
    u0, u1, w0, w1 = 139.6, 142.8, 43.0, 46.2
    y = level(141, 44.6) + 0.28
    block(p, u0, u1, w0, w1, y + 2.5, PINK)
    c = (u0 + u1) / 2, (w0 + w1) / 2
    k = 0.35
    ring = [(u0 - k, w0 - k), (u1 + k, w0 - k), (u1 + k, w1 + k), (u0 - k, w1 + k)]
    for (a, b), (d, e) in zip(ring, ring[1:] + ring[:1]):
        p.face([f(d, y + 2.4, e), f(a, y + 2.4, b), f(c[0], y + 4.3, c[1])], AWNING)
        if p.lod == 0:
            for t in range(1, 12):
                t /= 12
                s = 1 - abs(2 * t - 1)
                m = a + (d - a) * t, b + (e - b) * t
                # Ribs run up the slope and end at the hips.
                inward = (c[0] - (a + d) / 2) * s, (c[1] - (b + e) / 2) * s
                p.beam(f(m[0], y + 2.43, m[1]), f(m[0] + inward[0], y + 2.43 + 1.9 * s, m[1] + inward[1]), 0.07, AWNING, 3)


def terrace(p):
    """Glazed shed on the podium roof of number 27, seen from the lane."""
    y, u0, u1, w0, w1 = ROOF_27, 80.0, 99.0, 45.2, 48.4
    block(p, u0, u1, w0, w1, y + 1.0, BROWN, low=y - 0.1)
    block(p, u0, u1, w0, w1, y + 2.6, GLASS_PANE, low=y + 1.0)
    g = Frame(f.plan(u1, w0), f.plan(u0, w0))
    p.face([f(u0 - 0.3, y + 2.55, w0 - 0.35), f(u0 - 0.3, y + 3.3, w1), f(u1 + 0.3, y + 3.3, w1), f(u1 + 0.3, y + 2.55, w0 - 0.35)], SLATE)
    for u, flip in ((u0, 1), (u1, -1)):
        p.face([f(u, y + 2.6, w0), f(u, y + 2.6, w1), f(u, y + 3.3, w1)][::flip], BROWN)
    if p.lod < 2:
        for u in split(0, g.length, 1.05):
            p.box(g, u - 0.06, u + 0.06, y, y + 2.6, 0, 0.07, OCHRE, "btu")
        for h in (0.95, 2.45):
            p.box(g, 0, g.length, y + h, y + h + 0.12, 0, 0.09, OCHRE, "b")


TOWER_B = ((105.6, 9.6), (127.9, 9.3), (127.1, -48.7), (108.5, -48.5), (108.8, -25.8), (104.9, -25.8), (105.1, -16.9), (108.3, -16.9),
           (108.4, -11.5), (104.7, -11.5), (104.8, -1.2), (108.5, -1.2), (108.5, 2.9), (105.5, 2.9))  # way 114572086
STOREYS, PITCH = 12, 3.2


def tower(p):
    """Apartment house 27-B: cream panels, brick-red strips, olive bays with dark glazing."""
    ring = oriented([f.plan(*q) for q in TOWER_B])
    base, top = hill.DECK[2], hill.DECK[2] + STOREYS * PITCH + 1.2
    front = (ring[0], ring[1])
    rows = lambda cols, sill, head: [(base + PITCH * k, base + PITCH * (k + 1) + (1.2 if k == STOREYS - 1 else 0), cols,
                                      base + PITCH * k + sill, base + PITCH * k + head, None) for k in range(STOREYS)]
    for a, b in edges(ring):
        g = Frame(a, b)
        L = g.length
        low = lowest(a, b)
        if low < base:
            p.wall(a, b, low, base, CONCRETE)
        facing = g.w[0] * f.w[0] + g.w[1] * f.w[1] > 0.9 and L > 20
        if facing:
            for u0, u1, mat, cols, sill in ((0, 5.1, OLIVE, [(1.2, 3.9)], 0.3), (5.1, 7.2, PALE, [], 1), (7.2, 11.4, PALE, [(7.9, 10.6)], 0.15),
                                            (11.4, 12.6, TILE, [], 1), (12.6, 19.8, PALE, [(13.8, 17.6)], 0.5), (19.8, L, TILE, [], 1)):
                facade(p, g, u0, u1, rows(cols, sill, 2.7), mat, depth=0.25)
            for k in range(1, STOREYS):
                y = base + PITCH * k
                if p.lod < 2:
                    p.box(g, 7.0, 11.4, y - 0.15, y + 0.02, 0, 1.3, WHITE, "b")
                    p.box(g, 7.0, 11.4, y + 0.1, y + 1.0, 1.2, 1.26, GREY if k % 3 else BROWN, "b")
                if p.lod == 0:
                    for v in (13.8, 15.1, 16.3, 17.55):
                        p.box(g, v, v + 0.06, y + 0.5, y + 2.7, -0.2, -0.1, BROWN, "btu")
                    p.box(g, 13.7, 17.7, y + 1.1, y + 1.16, 0, 0.08, GREY, "b")
        elif L < 4.5:
            facade(p, g, 0, L, rows([], 1, 2), OLIVE)
        else:
            n = max(1, round(L / 3.6))
            for i in range(n):
                u0, u1 = L * i / n, L * (i + 1) / n
                c = (u0 + u1) / 2
                bay = i % 3 == 1 or n < 4
                facade(p, g, u0, u1, rows([(c - (1.3 if bay else 0.85), c + (1.3 if bay else 0.85))], 0.35 if bay else 0.8, 2.7),
                       OLIVE if bay else TILE if i % 3 == 0 else PALE, depth=0.25)
                if bay and p.lod < 2:
                    # Bowed glazing of the bays.
                    line = [(c - 1.45, 0), (c - 0.8, 0.75), (c + 0.8, 0.75), (c + 1.45, 0)]
                    for (x, d), (z, e) in zip(line, line[1:]):
                        h = Frame(g.plan(x, d), g.plan(z, e))
                        p.wall(g.plan(x, d), g.plan(z, e), base + 0.2, top - 1.4, OLIVE)
                        for k in range(STOREYS):
                            pane(p, h, 0.06, h.length - 0.06, base + PITCH * k + 0.5, base + PITCH * k + 2.7, 0.04)
                    outline = oriented([g.plan(*q) for q in line])
                    p.cap(outline, top - 1.4, GREY)
                    p.cap(outline, base + 0.2, OLIVE, up=False)
        ledge(p, g, 0, L, top - 0.25, 0.25, 0.25, WHITE)
    p.cap(ring, top, GREY)
    block(p, 112, 122, -34, -6, top + 3.0, PALE, GREY, top - 0.1)


def kh_yard_27(lod):
    p = Part(f"kh_yard_27_lod{lod}", lod, 47)
    for build in (lane, garage, station, hut, police, booth, terrace, tower):
        build(p)
    return p


def kh_yard_27_collider():
    p = Part("kh_yard_27_collider", 2)
    for build in (lane, garage, station, hut, booth):
        build(p)
    for ring, top in ((HOUSE_3, hill.POLICE[1] + 9), (TOWER_B, hill.DECK[2] + STOREYS * PITCH + 1.2)):
        ring = oriented([f.plan(*q) for q in ring])
        p.prism(ring, lowest(*ring), top, CONCRETE, CONCRETE)
    block(p, 80, 99, 45.2, 48.4, ROOF_27 + 3, CONCRETE, low=ROOF_27 - 0.1)
    for a, b in ((hill.POLICE[0], 33.3), (149.9, 33.6)), ((hill.ARCH, 35.0), (hill.ARCH, 44.5)):
        y = level(*a)
        cheek(p, [f.plan(*a), f.plan(*b)], [y + 2.3] * 2, [y - 1] * 2, 0.12, CONCRETE)
    return p


MODELS = {"kh_yard_27": (kh_yard_27, kh_yard_27_collider)}
