"""Metro Bridge and Rusanivka Metro Bridge (both 1965) and Paton Bridge (1953) over the Dnipro.

Metro: 682.6 m, 28 m wide, 117 m main arches (uk.wikipedia); the other spans and all heights are
fitted to Wikimedia Commons photographs. Rusanivka: six 52.3 m spans, road 14 m beside two metro
tracks (uk.wikipedia). Paton: 17.5 + 11x58 + 4x87 + 9x58 + 17.5 m from the west, girders 3.6 to
6.1 m deep (Structurae), 27 m deck (uk.wikipedia). Plan lines from OpenStreetMap.
"""

from bisect import bisect_right
import math

import numpy as np

from bridge_kit import (WATER, Axis, block, column, dashes, lamp, middle, pill, slab, strip,
                        way)
from kit import PALETTE, Part, body, oriented, sheet

PALETTE.update(
    landmark_paint_metro_rail="5fb0cc",
    landmark_paint_metro_train="2467b0",
    landmark_paint_metro_post="7da878",
    landmark_paint_rusanivka_rust="5e4032",
    landmark_paint_paton_pier="c0a67c",
    landmark_paint_paton_girder="55564e",
)

CONCRETE, DARK_CONCRETE, CREAM = "landmark_concrete", "landmark_concrete_dark", "landmark_stone_light"
METAL, IRON, GREY = "landmark_metal", "landmark_metal_dark", "landmark_steel_grey"
ASPHALT, PAVING, BALLAST = "landmark_asphalt", "landmark_paving", "landmark_ballast"
GLASS, WINDOW, BRONZE, GOLD = "landmark_glass_dark", "landmark_window", "landmark_bronze", "landmark_gold"
LIGHT, RED_BROWN, GRANITE = "landmark_emissive", "landmark_roof_tile", "landmark_granite"
BLUE_RAIL, TRAIN = "landmark_paint_metro_rail", "landmark_paint_metro_train"


# ---------------------------------------------------------------- shared pieces

def stations(u0, u1, step):
    return np.linspace(u0, u1, max(1, round((u1 - u0) / step)) + 1).tolist()


def on(axis):
    """The axis as a path: (u, w, y) instead of (u, y, w)."""
    return lambda u, w, y: axis(u, y, w)


def ribbon(part, axis, u0, u1, w0, w1, y, mat):
    """strip() for either order of the two edges."""
    strip(part, axis, u0, u1, *sorted((w0, w1)), y, mat)


def sweep(part, pos, us, ring, mat, caps=""):
    """bridge_kit.loft over explicit stations; pos(u, w, y) also lets the path leave the axis.

    ring lists (w, y) or (w, y, material of the edge starting there), or is a function of u.
    """
    shape = ring if callable(ring) else lambda u: ring
    first = shape(us[0])
    turn = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(first, [*first[1:], first[0]])) < 0
    mats = [p[2] if len(p) > 2 else mat for p in first]
    rings = [[pos(u, p[0], p[1]) for p in shape(u)] for u in us]
    for a, b in zip(rings, rings[1:]):
        for i in range(len(first)):
            j = (i + 1) % len(first)
            quad = [a[i], b[i], b[j], a[j]]
            part.face(quad[::-1] if turn else quad, mats[i])
    if "s" in caps:
        part.face(rings[0][::-1] if turn else rings[0], mat)
    if "e" in caps:
        part.face(rings[-1] if turn else rings[-1][::-1], mat)


def rect(w0, w1, y0, y1, top=None):
    return [(w0, y0), (w1, y0), (w1, y1, top) if top else (w1, y1), (w0, y1)]


def upright(part, pos, u0, u1, y0, y1, w, mat, sides=(-1, 1)):
    """Thin plate along the path, one face for each listed side."""
    for side in sides:
        at = w + 0.008 * side
        ring = [pos(u0, at, y0), pos(u1, at, y0), pos(u1, at, y1), pos(u0, at, y1)]
        part.face(ring[::side], mat)


def two_sided(part, ring, mat, thick=0.004):
    """A flat piece seen from both sides; the faces stand apart or the final weld drops one."""
    a = np.array(ring, float)
    normal = np.cross(a, np.roll(a, -1, axis=0)).sum(axis=0)
    shift = normal / np.linalg.norm(normal) * thick / 2
    part.face([tuple(v) for v in a + shift], mat)
    part.face([tuple(v) for v in (a - shift)[::-1]], mat)


def slant(part, pos, u, y0, y1, w, mat, wide=0.11):
    """Flat bar turned 45 degrees, so it shows both from the side and along the deck."""
    half = wide / 2.8
    two_sided(part, [pos(u - half, w - half, y0), pos(u + half, w + half, y0), pos(u + half, w + half, y1),
                     pos(u - half, w - half, y1)], mat)


def fence(part, pos, us, w, y, height, post, mat, pickets=0.0):
    """Posts and two rails along a path; pickets are thin plates, closest level only."""
    if part.lod == 2:
        return
    for h in (height, height * 0.2) if part.lod == 0 else (height,):
        sweep(part, pos, us, rect(w - 0.04, w + 0.04, y + h - 0.07, y + h), mat)
    if part.lod:
        return
    for u in stations(us[0], us[-1], post):
        part.beam(pos(u, w, y), pos(u, w, y + height), 0.1, mat, 3)
    if pickets:
        for u in stations(us[0], us[-1], pickets)[:-1]:
            upright(part, pos, u + pickets / 2, u + pickets / 2 + 0.05, y + height * 0.2, y + height - 0.07, w, mat)


def track(part, pos, u0, u1, w, step, third=1):
    """Two rails, sleepers and the covered third rail; y = 0 is the top of the running rails."""
    if part.lod:
        return
    us = stations(u0, u1, step)
    for gauge in (-0.76, 0.76):
        sweep(part, pos, us, rect(w + gauge - 0.04, w + gauge + 0.04, -0.16, 0), IRON)
    sweep(part, pos, us, rect(w + third * 1.25, w + third * 1.45, -0.05, 0.14), RED_BROWN)
    for u in stations(u0, u1, 0.7)[:-1]:
        part.face([pos(u, w + 1.3, -0.17), pos(u + 0.28, w + 1.3, -0.17),
                   pos(u + 0.28, w - 1.3, -0.17), pos(u, w - 1.3, -0.17)], DARK_CONCRETE)


def train(part, pos, u0, w, cars=5):
    """Blue metro cars 19 m long standing on the track."""
    ring = [(w - 1.35, 0.95), (w + 1.35, 0.95), (w + 1.35, 3.15, GREY), (w + 0.95, 3.6, GREY),
            (w - 0.95, 3.6, GREY), (w - 1.35, 3.15)]
    for k in range(cars):
        a = u0 + k * 19.5
        b = a + 19.0
        sweep(part, pos, [a, b], ring, TRAIN, caps="se")
        if part.lod == 2:
            continue
        doors = [a + 2.0 + 4.6 * i for i in range(4)]
        for side in (-1, 1):
            at = w + side * 1.36
            for d in doors:
                upright(part, pos, d + 0.15, d + 1.15, 2.0, 2.85, at, WINDOW, (side,))
                if part.lod == 0:
                    for edge in (d, d + 0.63, d + 1.26):
                        upright(part, pos, edge, edge + 0.05, 1.1, 2.95, at, IRON, (side,))
            for lo, hi in zip([a + 0.4, *(d + 1.3 for d in doors)], [*doors, b - 0.4]):
                if hi - lo < 0.7:
                    continue
                upright(part, pos, lo + 0.25, hi - 0.25, 2.0, 2.8, at, WINDOW, (side,))
                upright(part, pos, lo, hi, 1.55, 1.73, at, GOLD, (side,))
        for end, out in ((a, -1), (b, 1)):
            face = [pos(end + out * 0.01, w + out * 1.05, 2.0), pos(end + out * 0.01, w - out * 1.05, 2.0),
                    pos(end + out * 0.01, w - out * 1.05, 2.95), pos(end + out * 0.01, w + out * 1.05, 2.95)]
            part.face(face, WINDOW)
        if part.lod == 0:
            for c in (a + 3.6, b - 3.6):
                sweep(part, pos, [c - 1.3, c + 1.3], rect(w - 1.15, w + 1.15, 0.05, 0.93), IRON, caps="se")


def train_solid(part, pos, u0, w, cars=5):
    sweep(part, pos, [u0, u0 + cars * 19.5 - 0.5], rect(w - 1.35, w + 1.35, 0.0, 3.6), TRAIN, caps="se")


def frustum(part, axis, low, y0, high, y1, mat, top=None):
    """Solid between two (u, w) rings of equal length at absolute heights."""
    f = axis.flat
    if oriented(low) != low:
        low, high = low[::-1], high[::-1]
    a, b = [f(u, y0, w) for u, w in low], [f(u, y1, w) for u, w in high]
    for i in range(len(low)):
        j = (i + 1) % len(low)
        part.face([a[i], a[j], b[j], b[i]], mat)
    part.face(b, top or mat)


def spin(part, axis, u, w, profile, n, mat, base=None, **kw):
    """Lathe at a station; profile heights are over the deck unless base is given."""
    x, z = axis.plan(u, w)
    y0 = axis.deck(u) if base is None else base
    part.lathe(x, z, [(r, y0 + y) for r, y in profile], n, mat, **kw)


# ---------------------------------------------------------------- Metro bridge

M_PIERS = (41.1, 125.6, 228.5, 347.6, 466.7, 569.6, 654.1)
M_SPRING = (2.0, 2.5, 3.5, 4.0, 3.5, 2.5, 2.0)  # absolute underside of the ribs at each pier
M_END = 695.3
M_WEST = -14.0  # where the road deck meets the embankment
M_SUPPORTS = (0.0, *M_PIERS, M_END)
M_RIB = 7.0  # rib centres
M_HALF = 14.4
M_STATION = (-99.0, -10.0)
M_VIADUCT_END = 888.0
M_ROAD = [(0, 9.2), (41, 11.5), (126, 15.5), (229, 19.0), (348, 20.0), (467, 19.0), (570, 16.0),
          (654, 13.0), (695, 10.7)]
M_RAIL = [(-100, 18.5), (0, 18.5), (41, 19.3), (126, 20.5), (229, 22.0), (348, 22.5), (467, 21.5),
          (570, 19.5), (654, 17.4), (695, 16.2), (762, 14.0), (820, 12.4), (888, 10.9)]
# The metro leaves the road axis east of the river and swings south to Hydropark (OSM tracks).
M_SWING = [(0, 0), (695, 0), (762, 2.5), (790, 7), (820, 13), (888, 28)]

METRO_AXIS = Axis("metro", middle(way("metro", "37558185"), way("metro", "23260778")), M_ROAD, soften=20)


def rail_y(u):
    return float(np.interp(u + np.linspace(-14, 14, 9), *zip(*M_RAIL)).mean())


def swing(u):
    return float(np.interp(u, *zip(*M_SWING)))


def metro_pos(u, w, y):
    """y over the running rails, w from the centre of the metro deck."""
    return METRO_AXIS.flat(u, rail_y(u) + y, swing(u) + w)


def rib(u):
    """Absolute underside and depth of the arch ribs: parabolas between piers, halves at the ends."""
    road = METRO_AXIS.deck
    i = min(max(bisect_right(M_SUPPORTS, u) - 1, 0), len(M_SUPPORTS) - 2)
    a, b = M_SUPPORTS[i], M_SUPPORTS[i + 1]
    if i in (0, len(M_SUPPORTS) - 2):
        crown, spring, low = (a, b, M_SPRING[0]) if i == 0 else (b, a, M_SPRING[-1])
        t = abs(u - spring) / (b - a)
        return low + (road(crown) - 2.75 - low) * (1 - (1 - t) ** 2), 1.5 + 1.7 * (1 - t) ** 2
    s0, s1 = M_SPRING[i - 1], M_SPRING[i]
    t = (u - a) / (b - a)
    y = s0 + (s1 - s0) * t + (road((a + b) / 2) - 2.75 - (s0 + s1) / 2) * 4 * t * (1 - t)
    return y, 1.5 + 1.7 * (2 * t - 1) ** 2


def metro_bays(step):
    """(span start, end, stations of the columns and cross-beams) from west to east."""
    for a, b in zip(M_SUPPORTS, M_SUPPORTS[1:]):
        yield a, b, stations(a, b, step)


def metro_arches(p):
    f = METRO_AXIS
    lod = p.lod
    for a, b, us in metro_bays((4.0, 9.0, 26.0)[lod]):
        for side in (-1, 1):
            c = side * M_RIB

            def ring(u, c=c):
                y, d = rib(u)
                if lod:
                    return rect(c - 1.6, c + 1.6, y, y + d)
                # A recess along each face splits the rib into its two flanges.
                g0, g1 = y + d * 0.38, y + d * 0.6
                return [(c - 1.6, y, DARK_CONCRETE), (c - 0.45, y, DARK_CONCRETE), (c - 0.45, y + 0.5, DARK_CONCRETE),
                        (c + 0.45, y + 0.5, DARK_CONCRETE), (c + 0.45, y, DARK_CONCRETE), (c + 1.6, y), (c + 1.6, g0), (c + 1.25, g0), (c + 1.25, g1), (c + 1.6, g1),
                        (c + 1.6, y + d), (c - 1.6, y + d), (c - 1.6, g1), (c - 1.25, g1), (c - 1.25, g0), (c - 1.6, g0)]

            sweep(p, on(f.flat), us, ring, DARK_CONCRETE)
    for a, b, us in metro_bays((5.2, 10.4, 26.0)[lod]):
        for u in us[1:-1]:
            y, d = rib(u)
            road = f.deck(u)
            assert y + d <= road - 1.0, ("rib breaks through the road deck", u)
            if lod == 0:  # ties across the slot
                for c in (-M_RIB, M_RIB):
                    p.box(f.flat, u - 0.3, u + 0.3, y, y + 0.5, c - 0.47, c + 0.47, DARK_CONCRETE, "tfb")
            if road - 1.25 - (y + d) > 0.2:
                for side in (-1, 1):
                    c = side * M_RIB
                    wide = (0.38, 0.45, 0.6)[lod]
                    p.box(f.flat, u - wide, u + wide, y + d - 0.15, road - 1.2, c - wide - 0.05, c + wide + 0.05,
                          DARK_CONCRETE, "tu")


def metro_piers(p):
    f = METRO_AXIS
    for u in M_PIERS:
        road = f.deck(u)
        foot = f.ground(u) - 4
        column(p, f, pill(u, -11, 11, 7.0, (6, 3, 2)[p.lod]), foot, 3.0, DARK_CONCRETE)
        for side in (-1, 1):
            p.box(f.flat, u - 1.6, u + 1.6, 3.0, road - 1.2, side * M_RIB - 1.75, side * M_RIB + 1.75, DARK_CONCRETE, "tu")
            if p.lod < 2:
                column(p, f, pill(u, *sorted((side * 8.0, side * 10.2)), 2.0, 3), 3.0, 6.2, DARK_CONCRETE, taper=0.8)
                p.box(f.flat, u - 1.0, u + 1.0, 6.2, road - 1.2, side * 8.7 - 0.6, side * 8.7 + 0.6, DARK_CONCRETE, "tu")
        p.box(f.flat, u - 0.7, u + 0.7, 3.0, road - 1.2, -5.3, 5.3, DARK_CONCRETE, "tulr" if p.lod == 2 else "tu")
        p.box(f.flat, u - 2.7, u + 2.7, road - 2.45, road - 1.15, -14.1, 14.1, DARK_CONCRETE)
    for u0, u1 in ((M_WEST, 1.5), (M_END - 1.5, M_END + 1.0)):
        p.box(f.flat, u0, u1, min(f.ground(u0), f.ground(u1)) - 3, f.deck((u0 + u1) / 2) - 0.3,
              -M_HALF + 0.3, M_HALF - 0.3, DARK_CONCRETE)


def metro_road(p):
    f = METRO_AXIS
    lod = p.lod
    slab(p, f, M_WEST, M_END, -M_HALF, M_HALF, -0.4, 0, CONCRETE)
    for side in (-1, 1):
        ribbon(p, f, M_WEST, M_END, side * 5.25, side * 12.2, 0.03, ASPHALT)
        slab(p, f, M_WEST, M_END, side * 12.2, side * M_HALF + side * 0.1, -0.05, 0.16, CONCRETE, top=PAVING)
        if lod < 2:
            slab(p, f, M_WEST, M_END, side * 4.95, side * 5.25, -0.02, 0.35, CONCRETE)
            # Red-brown edge beams show between the cantilever ends.
            slab(p, f, 0, M_END, side * 12.9, side * 13.35, -0.95, -0.35, RED_BROWN)
        fence(p, on(f), f.cuts(M_WEST, M_END, lod), side * 14.3, 0.16, 1.15, 2.6, BLUE_RAIL, 0.65)
        if lod == 0:  # the fat top rail
            sweep(p, on(f), f.cuts(M_WEST, M_END, lod), rect(side * 14.2, side * 14.4, 1.3, 1.46), BLUE_RAIL, "se")
        dashes(p, f, M_WEST + 4, M_END - 4, side * 8.7, gap=6.0, y=0.045)
        if lod == 0:
            for w in (5.55, 11.9):
                ribbon(p, f, 0, M_END, side * w - 0.08, side * w + 0.08, 0.045, "landmark_marking")
        if lod < 2:
            for u in range(60, int(M_END) - 10, 45):
                lamp(p, f, u, side * 14.1, -side * 2.2, 8.0, GREY, y=0.16)
    if lod == 2:
        return
    beam = [(-13.7, -0.38), (13.7, -0.38), (13.7, -0.95), (8.8, -1.55), (-8.8, -1.55), (-13.7, -0.95)]
    for _, _, us in metro_bays((5.2, 10.4)[lod]):
        for u in us[:-1]:
            sweep(p, on(f), [u - 0.32, u + 0.32], beam, DARK_CONCRETE, "se")


def metro_deck(p):
    f, lod = METRO_AXIS, p.lod
    start, end = M_STATION[0], M_VIADUCT_END
    us = stations(start, end, (8.0, 16.0, 48.0)[lod])
    if lod == 2:
        sweep(p, metro_pos, us, rect(-4.88, 4.88, -1.22, 0.14), CREAM, caps="se")
    else:
        sweep(p, metro_pos, us, rect(-4.7, 4.7, -1.1, -0.2, BALLAST), CONCRETE, caps="se")
        for side in (-1, 1):
            sweep(p, metro_pos, us, rect(side * 4.64, side * 4.88, -1.22, 0.14), CREAM, caps="se")
            track(p, metro_pos, start, end, side * 1.85, 8.0, third=side)
    if lod < 2:
        sweep(p, metro_pos, us, rect(-4.82, 4.82, -2.5, -1.9), DARK_CONCRETE, caps="se")
    # Columns that stand on the road deck, then the open viaduct beyond the river.
    for _, _, bay in metro_bays((5.2, 10.4, 52.0)[lod]):
        for u in bay[:-1]:
            road, soffit = f.deck(u), rail_y(u) - (1.05 if lod == 2 else 2.45)
            if soffit - road < 0.25 or u < 3:
                continue
            for side in (-1, 1):
                wide = (0.28, 0.32, 0.5)[lod]
                p.box(f.flat, u - wide, u + wide, road - 0.05, soffit, side * 4.25 - wide, side * 4.25 + wide,
                      CONCRETE, "tu")
    for u in range(706, 880, 22):
        top = rail_y(u) - (1.1 if lod == 2 else 2.45)
        for side in (-1, 1):
            w = swing(u) + side * 3.0
            foot = f.ground(u, w) - 3
            spin(p, f, u, w, [(0.75, foot - top), (0.75, -0.6), (0, -0.6)], (10, 6, 4)[lod], CONCRETE, base=top)
        sweep(p, metro_pos, [u - 0.7, u + 0.7], rect(-4.2, 4.2, -3.2, -2.45 if lod < 2 else -1.1), CONCRETE, caps="se")
    if lod == 2:
        return
    for u0, u1, mat in ((start, M_END, "landmark_paint_metro_post"), (M_END, end, GOLD)):
        cuts = stations(u0, u1, 8.0 if lod == 0 else 24.0)
        for side in (-1, 1):
            sweep(p, metro_pos, cuts, rect(side * 4.76 - 0.07, side * 4.76 + 0.07, 1.08, 1.2), GREY)
            if lod:
                continue
            sweep(p, metro_pos, cuts, rect(side * 4.76 - 0.05, side * 4.76 + 0.05, -1.95, -1.85), mat)
            for u in stations(u0, u1, 1.7)[:-1]:
                p.beam(metro_pos(u, side * 4.76, 0.12), metro_pos(u, side * 4.76, 1.1), 0.14, mat, 3)
            for u in stations(u0, u1, 2.6)[:-1]:
                upright(p, metro_pos, u, u + 0.2, -1.9, -1.2, side * 4.76, mat)


def metro_station(p):
    """Dnipro station: elevated side platforms, a shell portal into the hill, two glazed stair towers."""
    f, lod = METRO_AXIS, p.lod
    start, end = M_STATION
    deck = 18.5
    platform = deck + 1.1
    for side in (-1, 1):
        p.box(f.flat, start, end, deck - 0.2, platform, side * 6.1 - 2.75, side * 6.1 + 2.75, PAVING)
        if lod == 0:
            strip(p, f.flat, start, end, side * 3.45 - 0.07, side * 3.45 + 0.07, platform + 0.02, "landmark_marking")
        fence(p, on(f.flat), [start + 8, end], side * 8.75, platform, 1.15, 3.0, GREY, 0.4)
        for u in (-80, -56, -32, -16):
            if lod < 2:
                lamp(p, f.flat, u, side * 8.3, -side * 1.6, 6.5, "landmark_steel_white", y=platform)
    for u in stations(-86, -6, (10.0, 20.0, 40.0)[lod]):
        for w in (-7.6, -3.6, 3.6, 7.6):
            foot = f.ground(u, w) - 3
            if foot < deck - 2:
                p.box(f.flat, u - 0.45, u + 0.45, foot, deck - (1.05 if abs(w) < 5 else 0.15),
                      w - 0.45, w + 0.45, CONCRETE, "tu")

    # Portal: a white concrete front with a shallow arch and a raised parapet, then the vaulted hall.
    n = (14, 8, 4)[lod]
    arc = [(-10.2 * math.cos(math.pi * i / n), platform + 3.8 + 3.0 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    base = min(f.ground(-90, w) for w in (-14, 0, 14)) - 1
    front = [(-13.5, base), (-10.2, base), *arc, (10.2, base), (13.5, base), (13.5, platform + 7.6),
             (-13.5, platform + 7.6)]
    sweep(p, on(f.flat), [-91.2, -89.6], front, CREAM, caps="se")
    p.box(f.flat, -91.6, -89.9, platform + 7.6, platform + 10.2, -11.8, 11.8, CREAM, "u")
    p.box(f.flat, -102.0, -91.2, base, deck - 0.2, -10.2, 10.2, DARK_CONCRETE, "u")
    inner = [(-10.2, platform - 0.3, GLASS), *((w, y, CREAM) for w, y in arc), (10.2, platform - 0.3)]
    outer = [(10.9, platform - 0.3), *((w * 1.07, y + 0.6) for w, y in arc[::-1]), (-10.9, platform - 0.3)]
    inner[-2] = (arc[-1][0], arc[-1][1], GLASS)
    sweep(p, on(f.flat), [-102.0, -91.2], inner + outer, CREAM, caps="s")
    back = [f.flat(-101.5, y, w) for w, y in [(-10.3, base), *arc, (10.3, base)]]
    p.face(back, "landmark_screen")
    for side in (-1, 1):
        # Glazed side wings with a concrete roof slab.
        p.box(f.flat, -96.0, -90.4, base, platform + 5.8, side * 16.4 - 2.9, side * 16.4 + 2.9, GLASS, "tu")
        p.box(f.flat, -96.3, -89.9, platform + 5.8, platform + 6.6, side * 16.6 - 3.3, side * 16.6 + 3.3, CREAM)
        if lod:
            continue
        for k in range(9):
            w = side * (13.9 + 0.62 * k)
            p.box(f.flat, -90.42, -90.3, platform - 1, platform + 5.8, w - 0.05, w + 0.05, GREY, "tu")
        # The bunches of tall curved lamps beside the portal.
        for k in range(5):
            lamp(p, f.flat, -88.6 + 1.1 * k, side * (9.3 + 0.25 * k), -side * 1.3, 7.6, "landmark_steel_white",
                 y=platform, size=0.16)
    if lod == 0:
        for u in (-99.0, -96.0, -93.0):
            ribs = [(w * 0.985, y - 0.15) for w, y in arc]
            sweep(p, on(f.flat), [u - 0.2, u + 0.2], ribs + [(w, y - 0.02) for w, y in arc[::-1]], CREAM, caps="se")
            upright(p, on(f.flat), u + 0.4, u + 1.6, platform + 2.9, platform + 3.1, -9.9, LIGHT, (1,))
            upright(p, on(f.flat), u + 0.4, u + 1.6, platform + 2.9, platform + 3.1, 9.9, LIGHT, (-1,))

    for side in (-1, 1):
        metro_tower(p, side, deck)


def metro_tower(p, side, deck):
    """Glazed stair tower at the west abutment, its footbridge, the slender pylon and the statue on it."""
    f, lod = METRO_AXIS, p.lod
    w = side * 17.6
    foot = f.ground(0, w) - 3
    base, top = 12.4, deck + 3.6
    p.box(f.flat, -2.4, 2.4, foot, base, w - 2.2, w + 2.2, DARK_CONCRETE, "u")
    if lod == 2:
        p.box(f.flat, -2.4, 2.4, base, top, w - 2.2, w + 2.2, GLASS, "u")
    else:
        storey = (top - base) / 3
        for k in range(3):
            y = base + k * storey
            p.box(f.flat, -2.2, 2.2, y, y + storey - 0.6, w - 2.0, w + 2.0, GLASS, "tu")
            p.box(f.flat, -2.5, 2.5, y + storey - 0.6, y + storey, w - 2.3, w + 2.3, CONCRETE)
            if lod == 0:
                for u in (-1.3, 0.0, 1.3):
                    for edge in (w - 2.05, w + 2.05):
                        p.box(f.flat, u - 0.05, u + 0.05, y, y + storey - 0.6, edge - 0.04, edge + 0.04, GREY, "tu")
                for v in (w - 0.7, w + 0.7):
                    for end in (-2.25, 2.25):
                        p.box(f.flat, end - 0.04, end + 0.04, y, y + storey - 0.6, v - 0.05, v + 0.05, GREY, "tu")
    p.box(f.flat, -4.0, -1.0, deck + 0.4, deck + 1.1, min(side * 8.6, w - side * 2.0),
          max(side * 8.6, w - side * 2.0), CONCRETE)
    head = top + 2.9
    p.box(f.flat, -1.35, 1.35, top, head, w - 0.6, w + 0.6, CONCRETE, "u")
    if lod == 2:
        figure(p, f.flat, 0.0, head, w, [(0, 0, 0, 0.6, 0.6), (0.2, 3.6, 0, 0.5, 0.9), (0.3, 5.4, 0, 0.1, 0.1)], BRONZE)
    else:
        (worker if side > 0 else dove_bearer)(p, f.flat, 0.0, head, w)


def limb(part, axis, points, size, mat):
    """Jointed arm through (u, y, w) points."""
    for a, b in zip(points, points[1:]):
        part.beam(axis(*a), axis(*b), size, mat, 6 if part.lod == 0 else 3)


def figure(part, axis, u, y, w, sections, mat):
    body(part, axis, [(u + du, y + dy, w + dw, ru, rw) for du, dy, dw, ru, rw in sections],
         (10, 6, 4)[part.lod], mat)


def worker(part, axis, u, y, w):
    """'Labour': a man lunging east, coat flying behind, holding a satellite aloft."""
    def at(du, dy, dw):
        return (u + du, y + dy, w + dw)

    for foot, knee, hip in (((0.95, 0.45), (0.65, 0.35), 0.27), ((-1.05, -0.5), (-0.55, -0.4), -0.27)):
        figure(part, axis, u, y, w, [(foot[0], 0, foot[1], 0.32, 0.22), (knee[0], 1.15, knee[1], 0.28, 0.24),
                                     (0, 2.3, hip, 0.36, 0.3)], BRONZE)
    figure(part, axis, u, y, w, [(0, 2.15, 0, 0.45, 0.55), (0.15, 2.9, 0, 0.4, 0.52), (0.35, 3.6, 0, 0.46, 0.75),
                                 (0.42, 3.9, 0, 0.2, 0.27)], BRONZE)
    figure(part, axis, u, y, w, [(0.47, 3.85, 0, 0.13, 0.13), (0.55, 4.15, 0, 0.3, 0.27), (0.55, 4.5, 0, 0.2, 0.2),
                                 (0.55, 4.57, 0, 0.03, 0.03)], BRONZE)
    limb(part, axis, [at(0.35, 3.65, -0.65), at(0.85, 4.4, -0.9), at(1.05, 5.25, -0.75)], 0.34, BRONZE)
    limb(part, axis, [at(0.3, 3.65, 0.65), at(-0.45, 3.55, 1.35), at(-1.25, 3.85, 1.7)], 0.3, BRONZE)
    sheet(part, axis, [at(0.1, 3.6, -0.35), at(-1.0, 3.05, 0.3), at(-2.3, 2.85, 0.9), at(-2.05, 2.15, 1.0),
                       at(-1.0, 2.15, 0.5), at(-0.2, 2.35, 0.2)], BRONZE)
    centre = (u + 1.1, y + 5.5, w - 0.75)
    spin(part, METRO_AXIS, centre[0], centre[2], [(0, -0.25), (0.25, 0), (0, 0.25)], 6, BRONZE,
         base=centre[1], smooth=False)
    if part.lod < 2:
        for du, dy, dw in ((0.6, 0.9, 0.5), (-1.3, -1.8, 0.6), (0.3, -1.0, 1.0), (-0.6, 0.6, -0.8),
                           (0.8, -0.2, -0.7), (-0.2, 0.9, 0.3)):
            part.beam(axis(*centre), axis(centre[0] + du, centre[1] + dy, centre[2] + dw), 0.08, BRONZE, 3)


def dove_bearer(part, axis, u, y, w):
    """'Peace': a woman facing east, her long dress blown back, releasing doves."""
    def at(du, dy, dw):
        return (u + du, y + dy, w + dw)

    figure(part, axis, u, y, w, [(-0.35, 0, 0, 1.2, 0.95), (-0.2, 0.75, 0.05, 0.75, 0.72), (0, 1.8, 0, 0.46, 0.52),
                                 (0.2, 2.7, 0, 0.28, 0.33), (0.3, 3.3, 0, 0.36, 0.5), (0.34, 3.65, 0, 0.22, 0.42),
                                 (0.34, 3.8, 0, 0.1, 0.13)], BRONZE)
    figure(part, axis, u, y, w, [(0.37, 3.78, 0, 0.12, 0.12), (0.42, 4.02, 0, 0.27, 0.25), (0.4, 4.36, 0, 0.18, 0.2),
                                 (0.4, 4.43, 0, 0.03, 0.03)], BRONZE)
    limb(part, axis, [at(0.3, 3.55, 0.45), at(0.75, 4.3, 0.55), at(0.95, 5.15, 0.3)], 0.26, BRONZE)
    limb(part, axis, [at(0.3, 3.55, -0.45), at(0.85, 3.95, -0.65), at(1.2, 4.6, -0.4)], 0.26, BRONZE)
    sheet(part, axis, [at(0.0, 2.7, 0), at(-0.95, 2.05, 0.12), at(-2.0, 0.95, 0.25), at(-1.75, 0.3, 0.2),
                       at(-0.9, 0.3, 0.05), at(-0.3, 1.4, 0)], BRONZE)
    for du, dy, dw in ((1.0, 5.55, 0.4), (1.35, 5.1, -0.4), (0.75, 6.0, -0.1), (1.65, 5.75, 0.05)):
        a, b, c = at(du, dy, dw)
        part.beam(axis(a - 0.3, b, c), axis(a + 0.35, b + 0.1, c), 0.18, BRONZE, 4)
        for tip in (-0.65, 0.65):
            sheet(part, axis, [(a - 0.18, b + 0.05, c), (a + 0.18, b + 0.08, c), (a - 0.2, b + 0.55, c + tip)],
                  BRONZE, 0.05)


def metro(lod):
    p = Part("metro", lod)
    metro_road(p)
    metro_arches(p)
    metro_piers(p)
    metro_deck(p)
    metro_station(p)
    train(p, metro_pos, 190.0, -1.85)
    train(p, metro_pos, 455.0, 1.85)
    return p


def metro_collider():
    f, p = METRO_AXIS, Part("metro_collider", 2)
    slab(p, f, M_WEST, M_END, -M_HALF, M_HALF, -1.25, 0, CONCRETE)
    for u0, u1 in ((M_WEST, 1.5), (M_END - 1.5, M_END + 1.0)):
        p.box(f.flat, u0, u1, min(f.ground(u0), f.ground(u1)) - 3, f.deck((u0 + u1) / 2) - 1.2,
              -M_HALF + 0.3, M_HALF - 0.3, CONCRETE, "tu")
    for side in (-1, 1):
        slab(p, f, M_WEST, M_END, side * 12.2, side * M_HALF + side * 0.1, -0.1, 0.16, CONCRETE)
    sweep(p, metro_pos, stations(M_STATION[0], M_VIADUCT_END, 36.0), rect(-4.88, 4.88, -2.45, 0.0), CONCRETE, "se")
    for a, b, us in metro_bays(21.0):
        for side in (-1, 1):
            def ring(u, c=side * M_RIB):
                y, d = rib(u)
                return rect(c - 1.6, c + 1.6, y, y + d)

            # Neighbouring spans meet at the piers, so only the outer ends are capped.
            sweep(p, on(f.flat), us, ring, CONCRETE, ("s" if a == 0 else "") + ("e" if b == M_END else ""))
    for u in M_PIERS:
        column(p, f, pill(u, -11, 11, 7.0, 2), f.ground(u) - 4, 3.0, CONCRETE)
        p.box(f.flat, u - 1.6, u + 1.6, 3.0, f.deck(u) - 1.2, -8.75, 8.75, CONCRETE, "tu")
    for u in range(20, int(M_END), 22):
        if rail_y(u) - 2.45 - f.deck(u) > 1.0:
            for side in (-1, 1):
                p.box(f.flat, u - 0.3, u + 0.3, f.deck(u), rail_y(u) - 2.45, side * 4.25 - 0.3, side * 4.25 + 0.3,
                      CONCRETE, "tu")
    for u in range(706, 880, 22):
        for side in (-1, 1):
            w = swing(u) + side * 3.0
            column(p, f, block(u - 0.65, u + 0.65, w - 0.65, w + 0.65), f.ground(u, w) - 3, rail_y(u) - 2.4, CONCRETE)
    deck, platform = 18.5, 19.6
    for side in (-1, 1):
        p.box(f.flat, *M_STATION, deck - 0.2, platform, side * 6.1 - 2.75, side * 6.1 + 2.75, CONCRETE)
        p.box(f.flat, -102.0, -89.6, platform - 2, platform + 7.6, side * 11.85 - 1.65, side * 11.85 + 1.65, CONCRETE)
        p.box(f.flat, -96.3, -89.9, platform - 2, platform + 6.6, side * 16.7 - 3.2, side * 16.7 + 3.2, CONCRETE)
        w = side * 17.6
        p.box(f.flat, -2.4, 2.4, f.ground(0, w) - 3, deck + 3.6, w - 2.2, w + 2.2, CONCRETE, "u")
        p.box(f.flat, -1.35, 1.35, deck + 3.6, deck + 6.5, w - 0.6, w + 0.6, CONCRETE, "u")
        p.box(f.flat, -0.5, 0.5, deck + 6.5, deck + 11.0, w - 0.5, w + 0.5, BRONZE, "u")
    p.box(f.flat, -102.0, -89.6, platform + 6.8, platform + 10.2, -10.2, 10.2, CONCRETE)
    for u0, w in ((190.0, -1.85), (455.0, 1.85)):
        train_solid(p, metro_pos, u0, w)
    return p


# ---------------------------------------------------------------- Rusanivka metro bridge

R_PIERS = [73.9 + 52.3 * i for i in range(5)]
R_FACES = (21.6, 335.4)  # abutment faces
R_NORTH, R_SOUTH = -9.65, 19.15  # deck edges; the road midline is 4.75 m north of the deck centre
R_MID = 4.75
R_TRACKS = (12.85, 16.55)
R_SOFFIT = -3.9
RUST = "landmark_paint_rusanivka_rust"

RUSANIVKA_AXIS = Axis("rusanivka_metro",
                      middle(way("rusanivka_metro", "23278430"), way("rusanivka_metro", "107288485")),
                      [(0, 5.5), (90, 9.6), (180, 10.2), (280, 9.9), (357, 7.5)], soften=30)


def rusanivka_deck(p):
    f, lod = RUSANIVKA_AXIS, p.lod
    end = f.length
    slab(p, f, 0, end, R_NORTH, R_SOUTH, -0.7, 0, CONCRETE)
    faces = (R_NORTH + 0.55, R_SOUTH - 0.55)
    if lod:
        slab(p, f, 0, end, faces[0] - 0.25, faces[1] + 0.25, R_SOFFIT, -0.65, DARK_CONCRETE)
    else:
        for i in range(11):
            w = faces[0] + (faces[1] - faces[0]) * i / 10
            slab(p, f, 0, end, w - 0.25, w + 0.25, R_SOFFIT, -0.65, DARK_CONCRETE)
        for u in stations(21.6, 335.4, 13.1):
            p.box(f, u - 0.2, u + 0.2, -3.2, -0.65, faces[0], faces[1], DARK_CONCRETE, "t")
        for u in stations(1.5, end - 1.5, 3.0):
            for side, w in ((-1, R_NORTH), (1, R_SOUTH)):
                p.box(f, u - 0.14, u + 0.14, -1.05, -0.68, min(w, w - side * 0.55), max(w, w - side * 0.55),
                      CONCRETE, "t")
    if lod < 2:
        for u in R_PIERS:
            for side, w in ((-1, faces[0] - 0.26), (1, faces[1] + 0.26)):
                upright(p, on(f), u - 0.12, u + 0.12, R_SOFFIT, -0.05, w, IRON, (side,))


def rusanivka_road(p):
    f, lod = RUSANIVKA_AXIS, p.lod
    end = f.length
    ribbon(p, f, 0, end, -7.0, 7.0, 0.03, ASPHALT)
    for w0, w1 in ((R_NORTH + 0.4, -7.0), (7.0, 8.25)):
        slab(p, f, 0, end, w0, w1, -0.05, 0.16, CONCRETE, top=PAVING)
    slab(p, f, 0, end, R_NORTH, R_NORTH + 0.4, -0.05, 0.22, CONCRETE)
    fence(p, on(f), f.cuts(0, end, lod), R_NORTH + 0.2, 0.22, 1.1, 2.5, GREY, 0.35)
    ribbon(p, f, 0, end, 8.25, R_SOUTH, 0.03, BALLAST)
    for w in (8.45, R_SOUTH - 0.15):
        fence(p, on(f), f.cuts(0, end, lod), w, 0.03, 1.15, 2.5, RUST, 0.37)
    dashes(p, f, 3, end - 3, -3.5, gap=6.0, y=0.045)
    dashes(p, f, 3, end - 3, 3.5, gap=6.0, y=0.045)
    for i, w in enumerate(R_TRACKS):
        track(p, lambda u, w_, y: f(u, 0.28 + y, w_), 0, end, w, 8.0, third=1 if i else -1)
    if lod == 0:
        for w in (-0.15, 0.15):
            ribbon(p, f, 0, end, w - 0.06, w + 0.06, 0.045, "landmark_marking")
        for u in stations(2, end - 4, 3.2):
            p.box(f, u, u + 1.6, 0.02, 0.6, 6.35, 6.8, CREAM, "u")
    if lod < 2:
        lamps = stations(73.9 - 2 * 26.15, 335.4 + 26.15 * 0.5, 26.15)
        for u in lamps:
            lamp(p, f, u, 7.6, -2.6, 9.0, GREY, y=0.16)
            if lod == 0:
                p.beam(f(u, 8.6, 7.6), f(u, 9.3, 8.5), 0.12, GREY)
        if lod == 0:
            for a, b in zip(lamps, lamps[1:]):
                p.beam(f(a, 8.4, 7.6), f(b, 8.4, 7.6), 0.04, IRON, 3)


def rusanivka_piers(p):
    """Portals of two round-nosed columns: upright inside, flaring outward up to a straight cap."""
    f, lod = RUSANIVKA_AXIS, p.lod
    n = (10, 4, 2)[lod]
    for u in R_PIERS:
        top = f.deck(u) + R_SOFFIT - 0.3
        under = top - 2.8
        for side in (-1, 1):
            inner = R_MID + side * 4.25

            def ring(half, width, inner=inner, side=side):
                nose = [(u + half * math.cos(math.pi * i / n),
                         inner + side * (width - half + half * math.sin(math.pi * i / n))) for i in range(n + 1)]
                return [(u + half, inner), *nose, (u - half, inner)]

            frustum(p, f, ring(1.8, 4.4), f.ground(u, inner) - 3.5, ring(2.5, 6.0), under + 0.05, CONCRETE)
        profile = [(R_MID - 13.8, top), (R_MID + 13.8, top), (R_MID + 13.8, top - 1.4), (R_MID + 12.2, top - 1.4),
                   (R_MID + 10.6, under), (R_MID - 10.6, under), (R_MID - 12.2, top - 1.4), (R_MID - 13.8, top - 1.4)]
        sweep(p, on(f.flat), [u - 2.0, u + 2.0], profile, CONCRETE, "se")
        for side in (-1, 1):
            w = R_MID + side * 13.85
            p.box(f.flat, u - 1.1, u + 1.1, top - 1.4, top + 0.25, w - 0.3, w + 0.3, CREAM)
        if lod == 0:
            for i in range(11):
                w = R_MID - 13.4 + 2.68 * i
                p.box(f.flat, u - 0.8, u + 0.8, top - 0.02, top + 0.32, w - 0.3, w + 0.3, IRON, "tu")


def rusanivka_abutments(p):
    f, lod = RUSANIVKA_AXIS, p.lod
    for (u0, u1), toe in (((0.0, R_FACES[0]), 40.0), ((f.length, R_FACES[1]), f.length - 40.0)):
        us = sorted(stations(u0, u1, (5.0, 11.0, 22.0)[lod]))
        low = min(f.ground(u) for u in us) - 3

        def fill(u, low=low):
            return rect(R_NORTH + 0.3, R_SOUTH - 0.3, low, f.deck(u) + R_SOFFIT)

        sweep(p, on(f.flat), us, fill, DARK_CONCRETE, "se")
        end_wall = sorted((u0, u0 + (1.5 if u1 > u0 else -1.5)))
        sweep(p, on(f.flat), end_wall, lambda u, low=low: rect(R_NORTH + 0.1, R_SOUTH - 0.1, low, f.deck(u) - 0.68),
              CONCRETE, "se")

        def bank(u, u1=u1, toe=toe):
            t = (u - u1) / (toe - u1)
            y = (f.deck(u1) + R_SOFFIT - 0.4) * (1 - t) + (WATER - 0.6) * t
            return rect(R_NORTH - 1.5, R_SOUTH + 1.5, WATER - 3, y, PAVING)

        sweep(p, on(f.flat), sorted((u1, toe)), bank, CONCRETE, "se")


def rusanivka_metro(lod):
    p = Part("rusanivka_metro", lod)
    rusanivka_deck(p)
    rusanivka_road(p)
    rusanivka_piers(p)
    rusanivka_abutments(p)
    train(p, lambda u, w, y: RUSANIVKA_AXIS(u, 0.28 + y, w), 118.0, R_TRACKS[0])
    return p


def rusanivka_collider():
    f, p = RUSANIVKA_AXIS, Part("rusanivka_metro_collider", 2)
    slab(p, f, 0, f.length, R_NORTH, R_SOUTH, R_SOFFIT, 0.03, CONCRETE)
    for w0, w1 in ((R_NORTH + 0.4, -7.0), (7.0, 8.25)):
        slab(p, f, 0, f.length, w0, w1, 0.0, 0.16, CONCRETE)
    rusanivka_piers(p)
    rusanivka_abutments(p)
    train_solid(p, lambda u, w, y: f(u, 0.28 + y, w), 118.0, R_TRACKS[0])
    return p


# ---------------------------------------------------------------- Paton bridge

HAUNCHED = (655.5, 742.5, 829.5, 916.5, 1003.5)
T_PIERS = [*(75.5 + 58 * i for i in range(10)), *HAUNCHED, *(1061.5 + 58 * i for i in range(8))]
T_GIRDERS = (-9.0, -3.0, 3.0, 9.0)
T_HALF = 13.5
T_WEST = -9.0  # where the deck meets the embankment
T_PIER_PAINT, T_GIRDER = "landmark_paint_paton_pier", "landmark_paint_paton_girder"

PATON_AXIS = Axis("paton", middle(way("paton", "9451696"), way("paton", "45985363")),
                  [(0, 5.5), (90, 9.0), (175, 11.5), (365, 16.5), (540, 20.5), (655, 21.5), (830, 23.0),
                   (1003, 22.0), (1180, 19.5), (1360, 16.0), (1545, 10.0)], soften=40)


def girder_bottom(u):
    """Over the deck: 3.6 m girders, haunched to 6.1 m over the five navigation piers."""
    d = min(abs(u - h) for h in HAUNCHED)
    return -4.0 - 2.5 * min(1.0, max(0.0, (14 - d) / 13)) ** 1.15


def girder_stations(step):
    us = set(stations(0, PATON_AXIS.length, step))
    for h in HAUNCHED:
        us -= {u for u in us if abs(u - h) < 15}
        us |= {h + s * d for d in ((1, 5, 9.5, 14) if step < 40 else (1, 14)) for s in (-1, 1)}
    return sorted(us)


def paton_deck(p):
    f, lod = PATON_AXIS, p.lod
    end = f.length
    slab(p, f, T_WEST, end, -T_HALF, T_HALF, -0.45, 0, DARK_CONCRETE)
    ribbon(p, f, T_WEST, end, -10.5, 10.5, 0.03, ASPHALT)
    for side in (-1, 1):
        slab(p, f, T_WEST, end, side * 10.5, side * (T_HALF + 0.12), -0.3, 0.16, DARK_CONCRETE, top=ASPHALT)
        if lod == 2:
            continue
        for w in (1.5, 4.5, 7.5):
            dashes(p, f, 4, end - 4, side * w, gap=6.0, y=0.045)
        sweep(p, on(f), f.cuts(0, end, lod), rect(side * 10.7 - 0.08, side * 10.7 + 0.08, 0.6, 0.85), GREY)
        if lod == 0:
            for u in stations(2, end - 2, 6.0):
                upright(p, on(f), u, u + 0.18, 0.1, 0.6, side * 10.72, GREY)
        # A string of small lights along the fascia, as at night.
        for u in stations(3, end - 3, 4.0 if lod == 0 else 12.0):
            upright(p, on(f), u, u + 0.22, -0.2, -0.05, side * (T_HALF + 0.14), LIGHT, (side,))


def paton_girders(p):
    f, lod = PATON_AXIS, p.lod
    end = f.length
    us = girder_stations((29.0, 29.0, 90.0)[lod])
    if lod == 2:
        sweep(p, on(f), us, lambda u: rect(-9.2, 9.2, girder_bottom(u), -0.4), T_GIRDER, "se")
        return
    for c in T_GIRDERS if lod == 0 else (-9.0, 9.0):
        def ring(u, c=c):
            y = girder_bottom(u)
            if lod:
                return rect(c - 0.2, c + 0.2, y, -0.4)
            return [(c - 0.1, -0.4), (c - 0.1, y + 0.1), (c - 0.34, y + 0.1), (c - 0.34, y), (c + 0.34, y),
                    (c + 0.34, y + 0.1), (c + 0.1, y + 0.1), (c + 0.1, -0.4)]

        sweep(p, on(f), us, ring, T_GIRDER, "se")
    if lod:
        return
    for side in (-1, 1):
        face = side * 9.1
        # One plate every 2.9 m is both the web stiffener and the footway bracket.
        for u in stations(1.45, end - 1.45, 2.9):
            low = girder_bottom(u) + 0.12
            plate = [f(u, y, w) for w, y in ((face, -0.46), (side * 13.3, -0.46), (side * 13.3, -0.75),
                                             (face + side * 0.24, -1.65), (face + side * 0.24, low), (face, low))]
            two_sided(p, plate, T_GIRDER)
        for y in (-1.6, -2.9):
            sweep(p, on(f), us, rect(face + side * 0.02, face + side * 0.16, y, y + 0.09), T_GIRDER)
        for u0, u1 in ((203, 232), (357, 372), (1244, 1282)):
            upright(p, on(f), u0, u1, -2.75, -1.65, face + side * 0.012, RED_BROWN, (side,))
    for u in stations(2.9, end - 2.9, 11.6):
        p.box(f, u - 0.16, u + 0.16, -1.35, -0.42, -9.0, 9.0, T_GIRDER, "t")
    braces = stations(2.9, end - 2.9, 23.2)
    for i, (a, b) in enumerate(zip(braces, braces[1:])):
        for w0, w1 in ((-9.0, -3.0), (-3.0, 3.0), (3.0, 9.0)):
            if i % 2:
                w0, w1 = w1, w0
            p.beam(f(a, girder_bottom(a) + 0.2, w0), f(b, girder_bottom(b) + 0.2, w1), 0.2, T_GIRDER, 3)


def paton_piers(p):
    """Two round columns on granite drums under one crossbeam with curved ends."""
    f, lod = PATON_AXIS, p.lod
    for u in T_PIERS:
        top = f.deck(u) + girder_bottom(u) - 0.5
        under = top - 3.0
        drum = min(WATER + 3.0, under - 0.3)
        for side in (-1, 1):
            w = side * 5.25
            foot = f.ground(u, w) - 3.5
            if lod == 2:
                column(p, f, block(u - 2.6, u + 2.6, w - 2.6, w + 2.6), foot, under + 0.05, T_PIER_PAINT)
                continue
            n = (16, 8)[lod]
            coping = [(3.15, drum - 0.45), (3.35, drum - 0.35), (3.35, drum - 0.1)] if lod == 0 else []
            spin(p, f, u, w, [(3.15, foot), *coping, (2.8, drum)], n, "landmark_stone_shade", base=0.0, smooth=False)
            spin(p, f, u, w, [(2.75, drum), (2.55, under + 0.05)], n, T_PIER_PAINT, base=0.0)
            if lod == 0:
                for y in np.arange(drum + 1.7, under - 0.4, 3.4):
                    r = 2.75 - 0.2 * (y - drum) / (under - drum) + 0.012
                    spin(p, f, u, w, [(r, y), (r, y + 0.07)], n, DARK_CONCRETE, base=0.0)
        ends = [(8.2, under), (9.2, under + 0.7), (10.1, under + 1.4), (11.0, under + 1.8), (11.0, top)]
        if lod == 2:
            p.box(f.flat, u - 2.0, u + 2.0, under, top, -10.0, 10.0, T_PIER_PAINT)
        else:
            profile = [(-w, y) for w, y in ends[::-1]] + ends
            sweep(p, on(f.flat), [u - 2.0, u + 2.0], profile, T_PIER_PAINT, "se")
        if lod == 0:
            for w in T_GIRDERS:
                p.box(f.flat, u - 0.7, u + 0.7, top - 0.02, top + 0.55, w - 0.35, w + 0.35, IRON, "tu")
            for side in (-1, 1):
                    upright(p, on(f.flat), u - 0.35, u + 0.35, top - 0.55, top - 0.3, side * 11.02, LIGHT, (side,))


def paton_railing(p):
    """Cast-iron railing: fluted posts, balusters and a hanging garland, a star on every third panel."""
    f, lod = PATON_AXIS, p.lod
    if lod == 2:
        return
    end = f.length
    for side in (-1, 1):
        w = side * T_HALF
        cuts = f.cuts(0, end, lod)
        for y, size in ((1.32, 0.11), (1.1, 0.07), (0.24, 0.09)) if lod == 0 else ((1.32, 0.16),):
            sweep(p, on(f), cuts, rect(w - size / 2, w + size / 2, y, y + size), IRON)
        posts = stations(0.3, end - 0.3, 5.8)
        if lod:
            for u in posts[::3]:
                p.beam(f(u, 0.16, w), f(u, 1.4, w), 0.16, IRON, 3)
            continue
        for i, (a, b) in enumerate(zip(posts, posts[1:])):
            p.beam(f(a, 0.16, w), f(a, 1.5, w), 0.3, IRON, 3)
            step = (b - a) / 6
            for k in (1, 3, 5) if i % 3 else (1, 5):
                slant(p, on(f), a + k * step, 0.3, 1.1, w, IRON, 0.14)
            swag = [(a + 0.2, 1.0), (a + step * 1.8, 0.55), (b - step * 1.8, 0.55), (b - 0.2, 1.0)]
            for (u0, y0), (u1, y1) in zip(swag, swag[1:]):
                two_sided(p, [f(u0, y0 - 0.15, w), f(u1, y1 - 0.15, w), f(u1, y1 + 0.15, w), f(u0, y0 + 0.15, w)], IRON)
            if i % 3 == 0:
                c = (a + b) / 2
                turns = ((math.pi * k / 5, 0.36 if k % 2 == 0 else 0.15) for k in range(10))
                two_sided(p, [f(c + r * math.sin(t), 0.72 + r * math.cos(t), w) for t, r in turns], GOLD, 0.03)


def paton_lamps(p):
    f, lod = PATON_AXIS, p.lod
    if lod == 2:
        return
    us = [3.0 + 29 * i for i in range(54)]
    for u in us:
        for side in (-1, 1):
            w = side * 12.9
            if lod == 0:
                p.box(f, u - 0.3, u + 0.3, 0.14, 1.5, w - 0.3, w + 0.3, GREY, "u")
                p.beam(f(u, 1.5, w), f(u, 4.2, w), 0.38, GREY, 4)
            p.beam(f(u, 1.5 if lod else 4.2, w), f(u, 9.6, w), 0.22, GREY, 4 if lod == 0 else 3)
            if lod == 0:
                p.beam(f(u, 9.0, w - 0.55), f(u, 9.0, w + 0.55), 0.1, GREY)
                for d in (-0.55, 0.55):
                    spin(p, f, u, w + d, [(0, 9.0), (0.3, 9.5), (0, 9.85)], 4, LIGHT, smooth=False)
            else:
                p.box(f, u - 0.25, u + 0.25, 9.3, 9.8, w - 0.6, w + 0.6, LIGHT)
        if lod == 0:
            p.beam(f(u, 6.4, -12.9), f(u, 6.4, 12.9), 0.04, IRON, 3)
    if lod == 0:
        cuts = f.cuts(3, f.length - 3, 0)
        for w in (-7.3, -6.7, 6.7, 7.3):
            for a, b in zip(cuts, cuts[1:]):
                p.beam(f(a, 6.1, w), f(b, 6.1, w), 0.04, IRON, 3)


def globe_lamp(p, u, w):
    """Granite pillar with four white globes on curling arms."""
    f, lod = PATON_AXIS, p.lod
    spin(p, f, u, w, [(0.95, 0), (0.95, 1.6), (0.65, 1.75), (0.52, 4.4), (0.7, 4.65), (0, 4.95)],
         (10, 6, 4)[lod], DARK_CONCRETE)
    for du, dw in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        head = f(u + du * 0.85, 5.25, w + dw * 0.85)
        if lod == 0:
            limb(p, f, [(u + du * 0.3, 4.1, w + dw * 0.3), (u + du * 0.8, 4.3, w + dw * 0.8),
                        (u + du * 0.85, 5.0, w + dw * 0.85)], 0.14, IRON)
        p.lathe(head[0], head[2], [(0, head[1] - 0.28), (0.28, head[1]), (0, head[1] + 0.28)],
                (8, 4, 4)[lod], LIGHT)


def pavilion(p, side):
    """West end: a Doric pavilion of four fluted columns beside the deck."""
    f, lod = PATON_AXIS, p.lod
    w0, w1 = sorted((side * 13.75, side * 17.6))
    mid = side * 15.6
    y = f.deck(9.0)
    p.box(f.flat, 1.6, 16.4, f.ground(9, mid) - 3, y + 1.6, w0, w1, DARK_CONCRETE, "u")
    p.box(f.flat, 2.0, 4.6, y + 1.6, y + 7.4, w0 + 0.3, w1 - 0.3, DARK_CONCRETE, "tu")
    for u in (6.6, 9.4, 12.2, 15.0):
        for w in (mid - side * 0.95, mid + side * 0.95):
            if lod == 2 and w != mid - side * 0.95:
                continue
            spin(p, f, u, w, [(0.62, 1.6), (0.58, 1.9), (0.48, 6.9), (0.72, 7.15), (0.72, 7.4)],
                 (16, 8, 4)[lod], DARK_CONCRETE, base=y, flute=0.09 if lod == 0 else 0.0, smooth=False)
    p.box(f.flat, 1.9, 16.1, y + 7.4, y + 8.6, w0 + 0.2, w1 - 0.2, DARK_CONCRETE)
    p.box(f.flat, 1.4, 16.6, y + 8.6, y + 9.2, w0 - 0.3, w1 + 0.3, DARK_CONCRETE)
    if lod == 0:
        for u in stations(2.2, 15.8, 0.9):
            for w in (w0 - 0.02, w1 - 0.2):
                p.box(f.flat, u - 0.15, u + 0.15, y + 8.3, y + 8.6, w, w + 0.22, DARK_CONCRETE, "t")
        # Bronze wreath and the copper name plaque on the face towards the arriving traffic.
        for i in range(14):
            a, b = (2 * math.pi * k / 14 for k in (i, i + 1))
            p.beam(f.flat(1.9, y + 6.2 + 0.75 * math.sin(a), mid + 0.6 * math.cos(a)),
                   f.flat(1.9, y + 6.2 + 0.75 * math.sin(b), mid + 0.6 * math.cos(b)), 0.24, BRONZE)
        p.box(f.flat, 1.88, 2.02, y + 3.5, y + 4.8, mid - 0.95, mid + 0.95, GOLD, "r")
        p.box(f.flat, 1.9, 2.02, y + 5.7, y + 6.7, mid - 0.3, mid + 0.3, GOLD, "r")
    globe_lamp(p, -2.5, side * 14.6)


def triumph_column(p, side):
    """East end: a granite column over a rusticated pylon, crowned with a wreath and star."""
    f, lod = PATON_AXIS, p.lod
    u, w = 1533.0, side * 15.9
    y = f.deck(u)
    n = (16, 8, 4)[lod]
    foot = f.ground(u, w) - 3
    p.box(f.flat, u - 2.8, u + 2.8, foot, y + 0.6, w - 2.8, w + 2.8, GRANITE, "u")
    if lod == 0:
        for h in np.arange(foot + 1.0, y - 0.5, 0.85):
            p.box(f.flat, u - 2.87, u + 2.87, h, h + 0.1, w - 2.87, w + 2.87, DARK_CONCRETE, "tu")
    p.box(f.flat, u - 2.2, u + 2.2, y + 0.6, y + 5.6, w - 2.2, w + 2.2, DARK_CONCRETE, "u")
    p.box(f.flat, u - 2.55, u + 2.55, y + 5.6, y + 6.3, w - 2.55, w + 2.55, DARK_CONCRETE)
    if lod == 0:
        arch = [(-0.8, 1.4), (0.8, 1.4), *((0.8 * math.cos(math.pi * i / 6), 3.9 + 0.8 * math.sin(math.pi * i / 6))
                                          for i in range(7))]
        for face in (-1, 1):
            p.face([f.flat(u + a, y + b, w + face * 2.21) for a, b in arch][::face], GRANITE)
            p.face([f.flat(u + face * 2.21, y + b, w + a) for a, b in arch][::-face], GRANITE)
    spin(p, f, u, w, [(1.3, 6.3), (1.12, 6.9), (0.92, 15.6)], n, DARK_CONCRETE, base=y)
    spin(p, f, u, w, [(0.95, 13.6), (1.12, 13.9), (0.98, 14.2), (0.98, 14.8), (1.14, 15.1), (0.95, 15.4)],
         n, CREAM, base=y, smooth=False)
    p.box(f.flat, u - 1.3, u + 1.3, y + 15.6, y + 16.2, w - 1.3, w + 1.3, IRON)
    spin(p, f, u, w, [(0.55, 16.2), (1.0, 16.8), (0.85, 17.5), (0.25, 17.9), (0, 18.0)], n, IRON, base=y,
         flute=0.25 if lod == 0 else 0.0, smooth=False)
    ring = (14, 8, 4)[lod]
    for i in range(ring):
        a, b = (2 * math.pi * k / ring for k in (i, i + 1))
        p.beam(f.flat(u, y + 19.2 + 1.25 * math.sin(a), w + 1.25 * math.cos(a)),
               f.flat(u, y + 19.2 + 1.25 * math.sin(b), w + 1.25 * math.cos(b)), (0.42, 0.45, 0.6)[lod], IRON)
    if lod < 2:
        star = [(r * math.sin(math.pi * k / 5), 19.2 + r * math.cos(math.pi * k / 5))
                for k, r in ((k, 0.85 if k % 2 == 0 else 0.34) for k in range(10))]
        for face in (-1, 1):
            p.face([f.flat(u + face * 0.08, y + h, w + d) for d, h in star][::face], GOLD)
    globe_lamp(p, u - 5.5, side * 14.4)


def paton_abutments(p):
    f = PATON_AXIS
    for u0, u1 in ((T_WEST, 17.5), (1525.5, f.length)):
        us = stations(u0, u1, 6.0)
        low = min(f.ground(u) for u in us) - 3

        def fill(u, low=low):
            return rect(-T_HALF + 0.1, T_HALF - 0.1, low, f.deck(u) - 0.3)

        sweep(p, on(f.flat), us, fill, GRANITE, "se")


def paton(lod):
    p = Part("paton", lod)
    paton_deck(p)
    paton_girders(p)
    paton_piers(p)
    paton_railing(p)
    paton_lamps(p)
    paton_abutments(p)
    for side in (-1, 1):
        pavilion(p, side)
        triumph_column(p, side)
    return p


def paton_collider():
    f, p = PATON_AXIS, Part("paton_collider", 2)
    end = f.length
    slab(p, f, T_WEST, end, -T_HALF, T_HALF, -0.45, 0.03, CONCRETE)
    for side in (-1, 1):
        slab(p, f, T_WEST, end, side * 10.5, side * (T_HALF + 0.12), 0.0, 0.16, CONCRETE)
    sweep(p, on(f), girder_stations(90.0), lambda u: rect(-9.2, 9.2, girder_bottom(u), -0.4), CONCRETE, "se")
    paton_piers(p)
    paton_abutments(p)
    for side in (-1, 1):
        w0, w1 = sorted((side * 13.75, side * 17.6))
        y = f.deck(9.0)
        p.box(f.flat, 1.6, 16.4, f.ground(9, side * 15.6) - 3, y + 1.6, w0, w1, CONCRETE, "u")
        p.box(f.flat, 1.4, 16.6, y + 7.4, y + 9.2, w0 - 0.3, w1 + 0.3, CONCRETE)
        p.box(f.flat, 2.0, 15.5, y + 1.6, y + 7.4, side * 15.6 - 1.2, side * 15.6 + 1.2, CONCRETE, "tu")
        u, w, y = 1533.0, side * 15.9, f.deck(1533.0)
        p.box(f.flat, u - 2.8, u + 2.8, f.ground(u, w) - 3, y + 0.6, w - 2.8, w + 2.8, CONCRETE, "u")
        p.box(f.flat, u - 2.3, u + 2.3, y + 0.6, y + 6.3, w - 2.3, w + 2.3, CONCRETE, "u")
        p.box(f.flat, u - 1.0, u + 1.0, y + 6.3, y + 20.4, w - 1.0, w + 1.0, CONCRETE, "u")
    return p


AXES = {"metro": METRO_AXIS, "rusanivka_metro": RUSANIVKA_AXIS, "paton": PATON_AXIS}

MODELS = {
    "metro": (metro, metro_collider),
    "rusanivka_metro": (rusanivka_metro, rusanivka_collider),
    "paton": (paton, paton_collider),
}
