"""Kyiv arch and truss bridges: Darnytskyi road-rail arches, the old Darnytsia rail trusses beside
them, the Podilsko-Voskresenskyi arch and the Rybalskyi railway bridge.

Plan from OpenStreetMap, main spans from Wikipedia, heights and shapes from Wikimedia Commons photos.
Heights quoted "abs" are game metres (river surface -1); everything else is relative to the deck.
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))  # so Blender can run the self-check on this file
from bridge_kit import (WATER, Axis, bar, block, column, lamp, loft, middle, pill, slab, way)
from kit import PALETTE, Part

PALETTE.update(
    landmark_paint_darnytskyi="a89c86",
    landmark_paint_darnytskyi_girder="5f646b",
    landmark_paint_darnytsia_rail="bdbdb3",
    landmark_paint_darnytsia_rail_granite="6d5c4b",
    landmark_paint_podilskyi="d9d8cf",
    landmark_paint_podilskyi_leg="e3e5e1",
    landmark_paint_rybalskyi_rail="8e959a",
    landmark_paint_rybalskyi_rail_pier="7f6c56",
)

# ---------------------------------------------------------------- shared helpers


def axis_on(name, line, profile, soften=12):
    """Axis whose profile heights may be None: the deck lands on the terrain there."""
    flat = Axis(name, line, [(0, 0), (1, 0)])
    return Axis(name, line, [(u, flat.ground(u) + 0.3 if y is None else y) for u, y in profile], soften)


def table(*points):
    """Piecewise linear value along u."""
    us, vs = zip(*points)
    return lambda u: float(np.interp(u, us, vs))


def fixed(value):
    return value if callable(value) else lambda u: value


def stations(f, u0, u1, rise=0.04, sway=0.4):
    """Few loft rings that still keep the walking surface within rise metres."""
    us = np.linspace(u0, u1, max(1, round((u1 - u0) / 4)) + 1)
    at = np.array([f(u, 0) for u in us])

    def split(i, j):
        if j - i < 2:
            return []
        t = ((us[i + 1 : j] - us[i]) / (us[j] - us[i]))[:, None]
        off = at[i + 1 : j] - at[i] * (1 - t) - at[j] * t
        err = np.maximum(np.abs(off[:, 1]) / rise, np.hypot(off[:, 0], off[:, 2]) / sway)
        k = i + 1 + int(err.argmax())
        return [*split(i, k), k, *split(k, j)] if err.max() > 1 else []

    return [float(us[k]) for k in (0, *split(0, len(us) - 1), len(us) - 1)]


def chain(part, f, at, ring, mat, caps="se"):
    """loft() through chosen stations."""
    for i, (a, b) in enumerate(zip(at, at[1:])):
        loft(part, f, ring, a, b, mat, step=b - a, caps=("s" if i == 0 else "") + ("e" if i == len(at) - 2 else ""))


def deck(part, f, u0, u1, lo, hi, y0, y1, mat, top=None, step=None, caps="se"):
    """Slab between two edges that may vary along the bridge."""
    lo, hi = fixed(lo), fixed(hi)
    ring = lambda u: [(lo(u), y0), (hi(u), y0), (hi(u), y1, top or mat), (lo(u), y1)]
    if step:
        chain(part, f, np.linspace(u0, u1, max(1, round((u1 - u0) / step)) + 1).tolist(), ring, mat, caps)
    else:
        rise, sway = ((0.04, 0.1), (0.15, 0.6), (0.4, 1.8))[part.lod]
        chain(part, f, stations(f, u0, u1, rise, sway), ring, mat, caps)


def ribbon(part, f, u0, u1, lo, hi, y, mat):
    """Flat paving seen from above, between edges that may vary."""
    lo, hi = fixed(lo), fixed(hi)
    cuts = stations(f, u0, u1, 0.01 if part.lod == 0 else 0.1, 0.1 if part.lod == 0 else 0.6)
    for a, b in zip(cuts, cuts[1:]):
        part.face([f(a, y, hi(a)), f(b, y, hi(b)), f(b, y, lo(b)), f(a, y, lo(a))], mat)


def marks(part, f, u0, u1, w, length=3.0, gap=9.0, width=0.18, y=0.02):
    w = fixed(w)
    u = u0
    while u + length < u1:
        a, b = u, u + length
        part.face([f(a, y, w(a) + width / 2), f(b, y, w(b) + width / 2),
                   f(b, y, w(b) - width / 2), f(a, y, w(a) - width / 2)], "landmark_marking")
        u += length + gap


def railing(part, f, u0, u1, w, height=1.1, step=2.5, y=0.0, mat="landmark_metal", bars=2):
    """Posts and rails along an edge that may vary."""
    if part.lod == 2:
        return
    w = fixed(w)
    cuts = stations(f, u0, u1, 0.1, 0.3)
    fine = []
    for a, b in zip(cuts, cuts[1:]):
        fine += np.linspace(a, b, max(1, math.ceil((b - a) / 60)) + 1).tolist()[:-1]
    fine.append(u1)
    levels = [y + height * (i + 1) / bars for i in range(bars)] if part.lod == 0 else [y + height]
    for a, b in zip(fine, fine[1:]):
        for h in levels:
            part.beam(f(a, h, w(a)), f(b, h, w(b)), 0.09, mat, 3)
    if part.lod == 0:
        for u in np.linspace(u0, u1, max(1, round((u1 - u0) / step)) + 1):
            part.beam(f(u, y - 0.05, w(u)), f(u, y + height, w(u)), 0.08, mat, 3)


def fill(part, f, u0, u1, lo, hi, mat, top, batter=0.0, side=None, step=12):
    """Solid approach under a deck down into the terrain; batter slopes the sides."""
    lo, hi = fixed(lo), fixed(hi)

    def ring(u):
        g = min(f.ground(u) - 1.5 - f.deck(u), top - 0.3)
        s = batter * (top - g)
        return [(lo(u) - s, g), (hi(u) + s, g, side or mat), (hi(u), top, mat), (lo(u), top, side or mat)]

    at = np.linspace(u0, u1, max(1, round((u1 - u0) / (step if part.lod < 2 else 3 * step))) + 1).tolist()
    chain(part, f, at, ring, side or mat)


def toward(part, points, mat, out):
    """A face wound to look along out."""
    p = np.array(points, float)
    normal = sum(np.cross(a - p[0], b - p[0]) for a, b in zip(p[1:], p[2:]))
    part.face(points if np.dot(normal, out) > 0 else points[::-1], mat)


def heading(f, u):
    """Unit vectors along the bridge and to its right."""
    (ax, az), (bx, bz) = f.plan(u - 0.5), f.plan(u + 0.5)
    t = np.array((bx - ax, 0, bz - az))
    t /= np.linalg.norm(t)
    return t, np.array((-t[2], 0, t[0]))


def extrude(part, f, u, ring, thick, mat, hidden=None):
    """A wall across the bridge: ring of (w, abs y), thick(y) metres along u.

    hidden(a, b) drops edges buried inside a neighboring ring.
    """
    thick = fixed(thick)
    t, right = heading(f, u)
    up = np.array((0.0, 1.0, 0.0))
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))
    turn = 1 if area > 0 else -1
    front = [f.flat(u - thick(y) / 2, y, w) for w, y in ring]
    back = [f.flat(u + thick(y) / 2, y, w) for w, y in ring]
    toward(part, front, mat, -t)
    toward(part, back, mat, t)
    for i, a in enumerate(ring):
        j = (i + 1) % len(ring)
        b = ring[j]
        if hidden and hidden(a, b):
            continue
        out = turn * (right * (b[1] - a[1]) - up * (b[0] - a[0]))
        toward(part, [front[i], front[j], back[j], back[i]], mat, out)


def wedge(part, a, b, wide, high_a, high_b, mat):
    """Closed tapered box from a to b whose depth in the vertical plane changes along it."""
    a, b = np.array(a, float), np.array(b, float)
    axis = (b - a) / np.linalg.norm(b - a)
    side = np.cross(axis, (0, 1, 0))
    side /= np.linalg.norm(side)
    top = np.cross(side, axis)
    ends = [[c + side * s * wide / 2 + top * t * high / 2 for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for c, high in ((a, high_a), (b, high_b))]
    for i in range(4):
        j = (i + 1) % 4
        toward(part, [ends[0][i], ends[0][j], ends[1][j], ends[1][i]], mat,
               ends[0][i] + ends[0][j] - 2 * a)
    toward(part, ends[0], mat, -axis)
    toward(part, ends[1], mat, axis)


def post(part, a, b, size, mat, n=4):
    """Short alias for square members that start buried."""
    part.beam(a, b, size, mat, n)


def truss(part, f, u0, u1, top, mid, w, sizes, mat, clear=7.5, sway=1, braced=True):
    """Truss in two planes at +-w, chord heights above the deck given per panel point.

    With mid (crescent): hangers below it, web between mid and top. Without: web from deck to top;
    negative heights hang the truss under the deck. sizes: (chord, web) as (wide, high); diagonals
    alternate, end posts are the chord itself, sway frames stand at every sway-th panel point.
    """
    lod, n = part.lod, len(top) - 1
    us = np.linspace(u0, u1, n + 1)
    low = mid or [0.0] * (n + 1)
    chord, web = sizes
    if lod == 2:
        chord = web = (max(chord[0], 0.9), max(chord[1], 0.9))
    t, _ = heading(f, (u0 + u1) / 2)

    def at(i, h, side):
        return f(us[i], h, side)

    def member(a, b, size, up=(0, 1, 0), caps=False):
        bar(part, a, b, size[0], size[1], mat, up=up, caps=caps)

    def chain_of(heights, side):
        # Far away every other panel point is enough for a curve, and none for a straight run.
        bends = [i for i in range(3, n, 2) if abs(heights[i + 1] - 2 * heights[i] + heights[i - 1]) > 0.1]
        keep = sorted({0, 1, n - 1, n, *bends}) if lod == 2 else range(n + 1)
        for i, j in zip(keep, keep[1:]):
            member(at(i, heights[i], side), at(j, heights[j], side), chord, caps=i == 0 or j == n)

    for side in (-w, w):
        chain_of(top, side)
        if mid:
            chain_of(mid, side)
        for i in range(1, n):
            if mid and (lod < 2 or i % 2 == 0):
                member(at(i, -0.2, side), at(i, mid[i], side), web, up=t)
            if lod < 2:
                member(at(i, low[i], side), at(i, top[i], side), web, up=t)
        for i in range(1, n - 1):
            if lod < 2 or not mid:
                a, b = (top, low) if i % 2 else (low, top)
                member(at(i, a[i], side), at(i + 1, b[i + 1], side), web)
        if lod == 0:
            for heights in (top, mid) if mid else (top,):
                for i in range(1, n):
                    a, b = np.array(at(i - 1, heights[i - 1], side)), np.array(at(i + 1, heights[i + 1], side))
                    d = (b - a) / np.linalg.norm(b - a) * 0.7
                    c = np.array(at(i, heights[i], side))
                    bar(part, c - d, c + d, chord[0] * 1.08, chord[1] * 1.6, mat, caps=True)

    if lod == 2 or not braced:
        return
    brace = (0.28, 0.32)
    for i in range(1, n):
        member(at(i, top[i], -w), at(i, top[i], w), brace)
        if i < n - 1:
            member(at(i, top[i], -w), at(i + 1, top[i + 1], w), brace)
            member(at(i, top[i], w), at(i + 1, top[i + 1], -w), brace)
        floor = mid[i] if mid and mid[i] >= clear else top[i] - 2.6
        if floor < clear or i % sway:
            continue
        if mid and mid[i] >= clear:
            member(at(i, floor, -w), at(i, floor, w), brace)
        if lod == 0:
            member(at(i, floor, -w), at(i, floor, w), brace)
            member(at(i, floor, -w), at(i, top[i], w), brace, caps=True)  # ends show past thin posts
            member(at(i, floor, w), at(i, top[i], -w), brace, caps=True)
            if mid and i < n - 1 and mid[i + 1] >= clear:
                member(at(i, mid[i], -w), at(i + 1, mid[i + 1], w), brace)
                member(at(i, mid[i], w), at(i + 1, mid[i + 1], -w), brace)
    # Portal knees, leaving the track clear.
    for i in (1, n - 1) if top[1] > clear else ():
        for side in (-w, w):
            member(at(i, max(top[i] - 3.4, clear - 0.5), side), at(i, top[i], side * 0.45), brace, caps=True)


# ---------------------------------------------------------------- Darnytskyi road-rail bridge

DAR_PROFILE = [(0, None), (340, 19), (1440, 19), (1739, None), (1800, None), (1870, None),
               (1940, None), (2000, None), (2065, None)]
AXES = {}
AXES["darnytskyi"] = axis_on("darnytskyi", middle(way("darnytskyi", "37836984"), way("darnytskyi", "372515375"), n=200),
                             DAR_PROFILE, soften=30)
# Deck edges from the mapped outline, carriageway centres from the two road ways (w from the rail axis).
DAR_NORTH = table((0, -19.9), (114, -19.5), (412, -18.7), (815, -19.4), (1546, -21.2), (1739, -27.3))
DAR_SOUTH = table((0, 22.3), (412, 23.1), (815, 22.4), (1739, 23.8))
DAR_ROADS = (table((0, -12.7), (281, -12.9), (479, -13.6), (762, -13.5), (1528, -10.8), (1739, -16.4)),
             table((0, 12.8), (412, 13.6), (815, 12.9), (1470, 12.8), (1567, 15.7), (1739, 14.3)))
DAR_END = 1739.0
DAR_ARCHES = (1081.0, 1191.0, 1301.0, 1411.0)  # three 110 m arches, level with the old truss piers
DAR_RISE = 18.6
DAR_RIB_FOOT, DAR_RIB_CROWN = 5.3, 2.8  # basket-handle: the two ribs lean towards each other
DAR_PIERS = sorted([1081 - 57.5 * k for k in range(1, 19)] + list(DAR_ARCHES) + [1465.7, 1520.3, 1575, 1629.7, 1684.3])
TRACKS = (-2.05, 2.05)


def dar_edges(u):
    return DAR_NORTH(u), DAR_SOUTH(u)


def dar_pier_top(f, u):
    return f.deck(u) - 3.8


def dar_supported(f, u):
    return dar_pier_top(f, u) - f.ground(u) > 2.5


def dar_fills(f):
    """Stretches too low for piers, as closed intervals."""
    west = next(u for u in DAR_PIERS if dar_supported(f, u))
    east = [u for u in DAR_PIERS if dar_supported(f, u)][-1]
    return [(0.0, west - 25), (east + 25, DAR_END)]


def rib_y(x):
    return DAR_RISE * (1 - (x / 55) ** 2)


def rib_w(x, side):
    return side * (DAR_RIB_FOOT - (DAR_RIB_FOOT - DAR_RIB_CROWN) * rib_y(x) / DAR_RISE)


def dar_rib_ring(centre, side, half_w=0.7, half_d=0.9):
    def ring(u):
        x = u - centre
        y, w = rib_y(x), rib_w(x, side)
        d = half_d * math.hypot(1, 2 * DAR_RISE * x / 55**2)
        return [(w - half_w, y - d), (w + half_w, y - d), (w + half_w, y + d), (w - half_w, y + d)]
    return ring


def dar_arches(p, f):
    lod = p.lod
    steel = "landmark_steel_white"
    for k, (a, b) in enumerate(zip(DAR_ARCHES, DAR_ARCHES[1:])):
        c = (a + b) / 2
        caps = ("s" if k == 0 else "") + ("e" if k == 2 else "")
        for side in (-1, 1):
            loft(p, f, dar_rib_ring(c, side), a, b, steel, step=(3.5, 7, 14)[lod], caps=caps)
        # Box struts between the two ribs near the crown.
        for x in ((-24, -12, 0, 12, 24) if lod < 2 else (-18, 0, 18)):
            bar(p, f(c + x, rib_y(x), rib_w(x, -1)), f(c + x, rib_y(x), rib_w(x, 1)), 1.3, 1.1, steel)
        # Flat posts in V pairs from deck nodes every 11 m, heads about 2.5 m apart on the rib.
        nodes = range(1, 10) if lod < 2 else (1, 3, 5, 7, 9)
        for n in nodes:
            u = a + 11 * n
            t, _ = heading(f, u)
            for side in ((-1, 1) if lod < 2 else (1,)):
                top = u + side * 2.5
                x = top - c
                if abs(x) > 54:
                    continue
                for leaf in (-1, 1):
                    foot = np.array(f(u + side * 0.45, -0.3, leaf * DAR_RIB_FOOT))
                    head = np.array(f(top, rib_y(x), rib_w(x, leaf)))
                    bar(p, foot, head, 0.25 if lod < 2 else 0.6, (0.5, 0.6, 0.7)[lod], steel, up=t)
                    if lod == 0:
                        along = (head - foot) / np.linalg.norm(head - foot)
                        bar(p, foot + along * 0.3, foot + along * 1.9, 0.32, 0.95, steel, up=t, caps=True)
                        bar(p, head - along * 2.2, head - along * 0.6, 0.32, 0.9, steel, up=t, caps=True)


def dar_pier(p, f, u):
    lod = p.lod
    mat = "landmark_paint_darnytskyi"
    lo, hi = dar_edges(u)
    mid = (lo + hi) / 2
    top, ground = dar_pier_top(f, u), f.ground(u)
    foot = ground - 4
    big = u in DAR_ARCHES
    base, head = (14.0, 17.0) if big else (13.0, 16.5)
    thick = lambda y: (3.0 if big else 2.4) + 0.7 * max(0, min(1, (y - WATER) / (top - WATER)))
    half = lambda y: base + (head - base) * max(0, min(1, (y - WATER) / (top - WATER)))
    low = max(ground, WATER) + 3.5
    if top - low > 7 and (lod < 2 or big):
        # U opening: a circle cut off by the solid cap.
        r = min(7.2, (top - 2 - low) / 1.4)
        cy, lid = low + r, top - 2
        a0 = math.asin(min(1, (lid - cy) / r))
        n = (12, 7, 3)[lod]
        arc = [a0 + (-math.pi / 2 - a0) * i / n for i in range(n + 1)]
        for s in (-1, 1):
            ring = [(mid, foot), (mid + s * half(foot), foot), (mid + s * half(WATER), WATER),
                    (mid + s * head, top), (mid, top), (mid, lid)]
            ring += [(mid + s * r * math.cos(a), cy + r * math.sin(a)) for a in arc]
            extrude(p, f, u, ring, thick, mat,
                    hidden=lambda a, b: abs(a[0] - mid) < 1e-6 and abs(b[0] - mid) < 1e-6)
    else:
        extrude(p, f, u, [(mid - base, foot), (mid + base, foot), (mid + head, top), (mid - head, top)], thick, mat)
    if lod == 0:
        for w in (-12, -4, 4, 12):
            column(p, f, block(u - 0.7, u + 0.7, mid + w - 0.6, mid + w + 0.6), top, f.deck(u) - 3.45, "landmark_metal_dark")
    if lod == 0 and big:
        # Inspection balcony at each end of the cap and the ladder up to it.
        for s, edge in ((-1, mid - head), (1, mid + head)):
            slab(p, f.flat, u - 2.4, u + 2.4, *sorted((edge - s * 0.3, edge + s * 1.3)), top - 0.45, top - 0.25,
                 "landmark_metal_dark")
            for du in (-2.3, 0, 2.3):
                post(p, f.flat(u + du, top - 0.3, edge + s * 1.25), f.flat(u + du, top + 0.85, edge + s * 1.25), 0.08, "landmark_metal")
            post(p, f.flat(u - 2.3, top + 0.85, edge + s * 1.25), f.flat(u + 2.3, top + 0.85, edge + s * 1.25), 0.08, "landmark_metal")
        rungs = np.arange(WATER + 0.3, top - 0.4, 0.45)
        lean = lambda y: mid + half(y) + 0.12
        for du in (-0.3, 0.3):
            post(p, f.flat(u + du, rungs[0], lean(rungs[0])), f.flat(u + du, top - 0.3, lean(top - 0.3)), 0.08, "landmark_metal_dark")
        for y in rungs:
            post(p, f.flat(u - 0.3, y, lean(y)), f.flat(u + 0.3, y, lean(y)), 0.05, "landmark_metal_dark")


def darnytskyi(lod):
    f, p = AXES["darnytskyi"], Part("darnytskyi", lod)
    end = DAR_END
    north, south = DAR_NORTH, DAR_SOUTH
    girder, concrete = "landmark_paint_darnytskyi_girder", "landmark_concrete"

    # Deck slab and plate girders.
    if lod == 2:
        deck(p, f, 0, end, north, south, -3.5, -0.02, girder, top="landmark_asphalt")
    else:
        deck(p, f, 0, end, north, south, -0.55, -0.02, concrete)
        for side, edge in ((-1, north), (1, south)):
            deck(p, f, 0, end, lambda u: edge(u) - side * 0.6 - 0.25, lambda u: edge(u) - side * 0.6 + 0.25,
                 -3.5, -0.5, girder)
        for w in (-12, -4, 4, 12):
            deck(p, f, 0, end, w - 0.2, w + 0.2, -3.4, -0.5, girder)
    if lod == 0:
        for side, edge in ((-1, north), (1, south)):
            face = lambda u: edge(u) - side * 0.6 + side * 0.25
            deck(p, f, 0, end, lambda u: face(u) - 0.2, lambda u: face(u) + 0.2, -3.62, -3.45, girder)
            for u in np.arange(2, end, 4):
                post(p, f(u, -3.48, face(u) + side * 0.06), f(u, -0.52, face(u) + side * 0.06), 0.14, girder)
        for u in np.arange(4, end, 8):
            bar(p, f(u, -1.5, north(u) + 0.8), f(u, -1.5, south(u) - 0.8), 0.25, 1.4, girder)

    # Roadway, footways and the rail bed.
    for road in DAR_ROADS:
        ribbon(p, f, 0, end, lambda u: road(u) - 5.75, lambda u: road(u) + 5.75, 0.0, "landmark_asphalt")
    if lod < 2:
        ribbon(p, f, 0, end, lambda u: north(u) + 0.3, lambda u: DAR_ROADS[0](u) - 6.0, 0.03, concrete)
        ribbon(p, f, 0, end, lambda u: DAR_ROADS[1](u) + 6.0, lambda u: south(u) - 0.3, 0.03, concrete)
        ribbon(p, f, 0, end, -6.1, 6.1, 0.0, "landmark_ballast")
        for w in (-6.45, 6.45):
            slab(p, f, 0, end, w - 0.17, w + 0.17, -0.1, 0.35, concrete)
    if lod == 0:
        for road in DAR_ROADS:
            for off in (-1.75, 1.75):
                marks(p, f, 0, end, lambda u: road(u) + off)
            for off in (-5.45, 5.45):
                ribbon(p, f, 0, end, lambda u: road(u) + off - 0.09, lambda u: road(u) + off + 0.09, 0.02,
                       "landmark_marking")
    dar_track(p, f, 0, f.length, TRACKS)
    # Guard rails at both kerbs of each carriageway, one of them on top of the rail-zone barrier.
    for road in DAR_ROADS:
        for off in (-5.95, 5.95):
            at = lambda u: road(u) + off
            inner = abs(at(800)) < 8
            railing(p, f, 0, end, at, height=0.9 if inner else 0.75, step=4, y=0.35 if inner else 0.03, bars=2 if inner else 1)

    # Edge parapets, lamps, catenary.
    for side, edge in ((-1, north), (1, south)):
        railing(p, f, 0, end, lambda u: edge(u) - side * 0.15, step=3)
        if lod < 2:
            for u in np.arange(20, end, 29 if lod == 0 else 58):
                lamp(p, f, u, edge(u) - side * 0.9, -side * 3.0, height=9.3, mat="landmark_steel_white", size=0.24)
    if lod == 0:
        masts = [u for u in np.arange(30, f.length, 55) if not DAR_ARCHES[0] - 4 < u < DAR_ARCHES[-1] + 4]
        for u in masts:
            for w in (-5.7, 5.7):
                post(p, f(u, -0.05, w), f(u, 8.2, w), 0.3, "landmark_steel_white")
                post(p, f(u, 7.6, w), f(u, 6.6, math.copysign(1.6, w)), 0.14, "landmark_steel_white")
                post(p, f(u, 5.9, w), f(u, 6.2, math.copysign(1.6, w)), 0.1, "landmark_steel_white")
        for w in TRACKS:
            cuts = np.arange(0, f.length, 55).tolist() + [f.length]
            for a, b in zip(cuts, cuts[1:]):
                p.beam(f(a, 5.9, w), f(b, 5.9, w), 0.05, "landmark_metal_dark", 3)

    dar_arches(p, f)
    for u in DAR_PIERS:
        if dar_supported(f, u):
            dar_pier(p, f, u)
    for a, b in dar_fills(f):
        fill(p, f, a, b, lambda u: north(u) + 0.4, lambda u: south(u) - 0.4, "landmark_paint_darnytskyi", -0.5)
    # Tracks leave the bridge on the ground along the eastern curve.
    fill(p, f, end - 1, f.length, -5.5, 5.5, "landmark_ballast", -0.05, batter=1.2, side="landmark_lawn")
    dar_ramp(p)
    return p


def dar_track(p, f, u0, u1, tracks, gauge=1.52):
    """Rails on sleepers; a dark band per rail farther away."""
    if p.lod == 2:
        return
    for centre in tracks:
        for w in (centre - gauge / 2, centre + gauge / 2):
            if p.lod == 0:
                deck(p, f, u0, u1, w - 0.05, w + 0.05, 0.03, 0.2, "landmark_metal_dark", caps="")
            else:
                ribbon(p, f, u0, u1, w - 0.1, w + 0.1, 0.05, "landmark_metal_dark")
        if p.lod == 0:
            for u in np.arange(u0 + 0.5, u1 - 0.5, 1.1):
                p.face([f(u, 0.045, centre + 1.3), f(u + 0.28, 0.045, centre + 1.3),
                        f(u + 0.28, 0.045, centre - 1.3), f(u, 0.045, centre - 1.3)], "landmark_concrete_dark")


# West extension of the south carriageway, which leaves the deck at ground level.
DAR_RAMP = axis_on("darnytskyi", way("darnytskyi", "483265483"), [(0, None), (171, AXES["darnytskyi"].deck(0))])


def dar_ramp(p):
    f = DAR_RAMP
    deck(p, f, 0, f.length, -6.5, 6.5, -0.4, -0.02, "landmark_concrete", top="landmark_concrete")
    ribbon(p, f, 0, f.length, -5.75, 5.75, 0.0, "landmark_asphalt")
    fill(p, f, 0, f.length, -6.2, 6.2, "landmark_concrete_dark", -0.35, batter=0.8, side="landmark_lawn")


def darnytskyi_collider():
    f, p = AXES["darnytskyi"], Part("darnytskyi_collider", 1)
    north, south = DAR_NORTH, DAR_SOUTH
    mat = "landmark_concrete"
    chain(p, f, stations(f, 0, DAR_END, 0.04, 2), lambda u: [(north(u), -3.5), (south(u), -3.5), (south(u), 0), (north(u), 0)], mat)
    for w in (-6.45, 6.45):
        chain(p, f, stations(f, 0, DAR_END, 0.1, 2), lambda u: [(w - 0.2, -0.3), (w + 0.2, -0.3), (w + 0.2, 0.9), (w - 0.2, 0.9)], mat)
    for k, (a, b) in enumerate(zip(DAR_ARCHES, DAR_ARCHES[1:])):
        c = (a + b) / 2
        for side in (-1, 1):
            loft(p, f, dar_rib_ring(c, side), a, b, mat, step=11, caps=("s" if k == 0 else "") + ("e" if k == 2 else ""))
        for x in (-24, -12, 0, 12, 24):
            bar(p, f(c + x, rib_y(x), rib_w(x, -1)), f(c + x, rib_y(x), rib_w(x, 1)), 1.3, 1.1, mat)
    for u in DAR_PIERS:
        if not dar_supported(f, u):
            continue
        mid = sum(dar_edges(u)) / 2
        top, foot = dar_pier_top(f, u), f.ground(u) - 4
        low = max(f.ground(u), WATER) + 3.5
        legs = [(-16, -7), (7, 16)] if top - low > 7 else [(-16, 16)]
        for a, b in legs:
            column(p, f, block(u - 1.7, u + 1.7, mid + a, mid + b), foot, top, mat)
        if len(legs) == 2:
            column(p, f, block(u - 1.7, u + 1.7, mid - 7, mid + 7), top - 2, top, mat, bottom=mat)
            column(p, f, block(u - 1.7, u + 1.7, mid - 7, mid + 7), foot, low, mat)
    for a, b in dar_fills(f):
        fill(p, f, a, b, lambda u: north(u) + 0.4, lambda u: south(u) - 0.4, mat, -0.5, step=40)
    fill(p, f, DAR_END - 1, f.length, -5.5, 5.5, mat, 0.0, batter=1.2, step=40)
    r = DAR_RAMP
    chain(p, r, stations(r, 0, r.length, 0.04, 2), lambda u: [(-6.5, -0.4), (6.5, -0.4), (6.5, 0), (-6.5, 0)], mat)
    fill(p, r, 0, r.length, -6.2, 6.2, mat, -0.35, batter=0.8, step=40)
    return p


# ---------------------------------------------------------------- old Darnytsia railway bridge

OLD_END = 1120.0
OLD_RAIL = 17.1  # abs, from a camera fit on the piers
AXES["darnytsia_rail"] = axis_on(
    "darnytsia_rail", middle(way("darnytsia_rail", "372515361"), way("darnytsia_rail", "130231492 7701370")),
    [(-200, None), (0, OLD_RAIL), (OLD_END, OLD_RAIL), (1370, None)])
OLD_RAMPS = (-200.0, 1370.0)
OLD_ARCH_PIERS = [25 + 57.5 * k for k in range(13)]
OLD_TRUSS_PIERS = (715.0, 821.7, 928.3, 1035.0)
# Heights above rail at the eleven panel points of each 106.7 m crescent span.
OLD_TOP = [0, 10.6, 16.6, 19.9, 21.7, 22.3, 21.7, 19.9, 16.6, 10.6, 0]
OLD_MID = [0, 6.6, 11.2, 14.2, 15.9, 16.5, 15.9, 14.2, 11.2, 6.6, 0]
OLD_W = 5.0
OLD_SPRING = 3.6  # abs, concrete arches leave their granite piers here
GRANITE = "landmark_paint_darnytsia_rail_granite"
RC = "landmark_concrete_dark"


def old_rib(f, p, a, b, spring, w, width, segments):
    """Parabolic concrete rib from springing to the underside of the deck."""
    c, half = (a + b) / 2, (b - a) / 2
    crown = f.deck(c) - 0.95

    def extrados(u):
        return spring + (crown - spring) * (1 - ((u - c) / half) ** 2)

    def ring(u):
        x = (u - c) / half
        d = (0.9 + 0.6 * x * x) * math.hypot(1, 2 * (crown - spring) * x / half)
        y = extrados(u)
        return [(w - width / 2, y - d), (w + width / 2, y - d), (w + width / 2, y), (w - width / 2, y)]

    loft(p, f.flat, ring, a, b, RC, step=(b - a) / segments)
    return extrados


def old_arch_span(p, f, a, b, spring):
    lod = p.lod
    ribs = ((-4.3, -1.45, 1.45, 4.3), (-4.3, 4.3), (0.0,))[lod]
    top = None
    for w in ribs:
        top = old_rib(f, p, a, b, spring, w, 0.75 if lod < 2 else 9.3, (14, 8, 4)[lod])
    if lod == 2:
        return
    posts = np.linspace(a, b, 13)[1:-1]
    for i, u in enumerate(posts):
        low, high = top(u) - 0.3, f.deck(u) - 0.9
        if high - low < 0.8 or (lod == 1 and i % 2):
            continue
        for w in ribs:
            column(p, f, block(u - 0.3, u + 0.3, w - 0.3, w + 0.3), low, high, RC)
        if lod == 0:
            bar(p, f.flat(u, high - 0.35, -4.3), f.flat(u, high - 0.35, 4.3), 0.4, 0.6, RC)
            bar(p, f.flat(u, low - 0.3, -4.3), f.flat(u, low - 0.3, 4.3), 0.35, 0.5, RC)
            if i and high - low > 6:
                y = (max(low, top(posts[i - 1]) - 0.3) + high) / 2  # both posts must reach the strut
                for w in (-4.3, 4.3):
                    bar(p, f.flat(posts[i - 1], y, w), f.flat(u, y, w), 0.25, 0.35, RC)


def old_river_pier(p, f, u, thick, pilasters):
    lod = p.lod
    ground = f.ground(u)
    if lod == 2:
        column(p, f, block(u - thick / 2, u + thick / 2, -6.2, 6.2), ground - 4, f.deck(u) - 0.9 if pilasters else OLD_SPRING, GRANITE)
        return
    n = (4, 2)[lod]
    column(p, f, pill(u, -6.2, 6.2, thick, n), ground - 4, OLD_SPRING - 0.5, GRANITE)
    column(p, f, pill(u, -6.6, 6.6, thick + 0.8, n), OLD_SPRING - 0.5, OLD_SPRING + 0.1, GRANITE, bottom=GRANITE)
    top = f.deck(u) - 0.9
    if pilasters:
        for w in (-4.95, 4.95):
            column(p, f, block(u - 1.1, u + 1.1, w - 0.55, w + 0.55), OLD_SPRING, top + 0.9, GRANITE)
    else:
        for w in (-4.3, 4.3):
            column(p, f, block(u - 0.8, u + 0.8, w - 0.45, w + 0.45), OLD_SPRING, top, RC)


def old_truss_pier(p, f, u):
    """Granite shaft on a plinth, two bearings, and the V struts that carry the trusses."""
    lod = p.lod
    foot, seat = f.ground(u) - 4, 7.2
    column(p, f, block(u - 4.6, u + 4.6, -7.4, 7.4), foot, 1.5, GRANITE)
    column(p, f, block(u - 3.1, u + 3.1, -6.2, 6.2), 1.5, seat, GRANITE)
    column(p, f, block(u - 3.5, u + 3.5, -6.6, 6.6), seat, seat + 0.55, GRANITE, bottom=GRANITE)
    if lod == 0:  # the walk-round railing on the pier top
        corners = [(u - 3.4, -6.5), (u + 3.4, -6.5), (u + 3.4, 6.5), (u - 3.4, 6.5)]
        for a, b in zip(corners, corners[1:] + corners[:1]):
            p.beam(f.flat(a[0], seat + 1.6, a[1]), f.flat(b[0], seat + 1.6, b[1]), 0.08, "landmark_metal_dark", 3)
            for k in range(5):
                x, w = (a[i] + (b[i] - a[i]) * k / 5 for i in (0, 1))
                p.beam(f.flat(x, seat + 0.55, w), f.flat(x, seat + 1.6, w), 0.07, "landmark_metal_dark", 3)
    mat = "landmark_paint_darnytsia_rail"
    base, head = seat + 1.2, f.deck(u) - 0.4
    for w in (-OLD_W, OLD_W):
        if lod < 2:
            column(p, f, block(u - 0.7, u + 0.7, w - 0.6, w + 0.6), seat + 0.55, base + 0.15, "landmark_metal_dark")
        for du in ((-6.0, 0.0, 6.0) if lod < 2 else (-6.0, 6.0)):
            bar(p, f.flat(u, base, w), f.flat(u + du, head - 1.2, w), 0.55, 0.55 if du else 0.45, mat,
                up=(1, 0, 0) if not du else (0, 1, 0))
        if lod == 0:
            bar(p, f.flat(u - 3.6, head - 3.9, w), f.flat(u + 3.6, head - 3.9, w), 0.3, 0.3, mat)
    if lod < 2:
        halfway = (base + head - 1.6) / 2
        bar(p, f.flat(u, halfway, -OLD_W), f.flat(u, halfway, OLD_W), 0.45, 0.6, mat)
        for a, b in ((base + 0.3, halfway), (halfway, head - 1.8)):
            bar(p, f.flat(u, a, -OLD_W), f.flat(u, b, OLD_W), 0.3, 0.3, mat)
            bar(p, f.flat(u, a, OLD_W), f.flat(u, b, -OLD_W), 0.3, 0.3, mat)


def old_turret(p, f, u):
    """Stone transition pier: carries the last arch and a truss end, with a turret on each face."""
    deck_y = f.deck(u)
    column(p, f, block(u - 4.0, u + 4.0, -7.0, 7.0), f.ground(u) - 4, 2.0, GRANITE)
    column(p, f, block(u - 3.0, u + 3.0, -6.0, 6.0), 2.0, deck_y - 2.3, GRANITE)
    for s in (-1, 1):
        a, b = sorted((s * 5.95, s * 8.4))
        column(p, f, block(u - 1.6, u + 1.6, a, b), 2.0, deck_y + 2.6, GRANITE)
        column(p, f, block(u - 1.9, u + 1.9, a - 0.3, b + 0.3), deck_y + 2.6, deck_y + 3.2, GRANITE, bottom=GRANITE)
    if p.lod < 2 and u == OLD_TRUSS_PIERS[0]:
        column(p, f, block(u - 1.1, u + 1.1, 6.2, 8.1), deck_y + 3.2, deck_y + 5.5, "landmark_bronze")
        column(p, f, block(u - 1.35, u + 1.35, 5.95, 8.35), deck_y + 5.5, deck_y + 5.75, "landmark_roof", bottom="landmark_roof")
        if p.lod == 0:
            for w in (6.17, 8.13):
                slab(p, f.flat, u - 0.8, u + 0.8, w - 0.02, w + 0.02, deck_y + 4.1, deck_y + 5.0, "landmark_window")


def old_mast(p, f, u, w):
    """Lattice catenary mast with its two cantilevers."""
    mat = "landmark_metal_dark"
    s = math.copysign(1, w)
    for du in (-0.3, 0.3):
        post(p, f(u + du, -0.4, w), f(u + du * 0.4, 8.6, w), 0.14, mat)
    for i in range(7):
        a, b = 0.2 + i * 1.2, 0.2 + (i + 1) * 1.2
        k = lambda y: 0.3 - 0.18 * y / 8.6
        side = 1 if i % 2 else -1
        post(p, f(u - side * k(a), a, w), f(u + side * k(b), min(b, 8.6), w), 0.08, mat)
    post(p, f(u, 8.2, w), f(u, 6.9, s * 1.6), 0.1, mat)
    post(p, f(u, 6.2, w), f(u, 6.1, s * 1.6), 0.08, mat)


def darnytsia_rail(lod):
    f, p = AXES["darnytsia_rail"], Part("darnytsia_rail", lod)
    paint = "landmark_paint_darnytsia_rail"
    west, east = OLD_RAMPS
    first, last = OLD_TRUSS_PIERS[0], OLD_TRUSS_PIERS[-1]

    # Deck: concrete slab on the arches and abutments, steel floor under the trusses.
    for a, b in ((0, first), (last, OLD_END)):
        deck(p, f, a, b, -4.7, 4.7, -0.9, -0.02, RC, top="landmark_ballast")
        if lod < 2:
            for s in (-1, 1):
                deck(p, f, a, b, min(s * 4.7, s * 5.7), max(s * 4.7, s * 5.7), -0.3, 0.0, RC, top="landmark_concrete")
        else:
            deck(p, f, a, b, -5.6, 5.6, -0.4, 0.0, RC)
    deck(p, f, first, last, -4.6, 4.6, -0.3, -0.02, "landmark_metal_dark", top="landmark_metal_dark")
    for s in (-1, 1):
        deck(p, f, first, last, s * OLD_W - 0.28, s * OLD_W + 0.28, -2.2, -0.05, paint)
        deck(p, f, first, last, min(s * 5.25, s * 6.1), max(s * 5.25, s * 6.1), -0.2, 0.0, "landmark_metal_dark")
    if lod < 2:
        for u in np.arange(first + 5.33, last, 10.667 if lod else 5.333):
            bar(p, f(u, -1.3, -OLD_W), f(u, -1.3, OLD_W), 0.35, 1.3, paint)
    if lod == 0:
        for w in (-2.8, -1.3, 1.3, 2.8):
            deck(p, f, first, last, w - 0.12, w + 0.12, -1.0, -0.3, "landmark_metal_dark", caps="")
        for u in np.arange(first + 5.33, last, 10.667):
            for s in (-1, 1):
                for du in (-5.33, 5.33):
                    bar(p, f(u, -2.1, 0), f(u + du, -2.1, s * OLD_W), 0.18, 0.18, paint)

    dar_track(p, f, west, east, TRACKS)

    for a, b in zip(OLD_TRUSS_PIERS, OLD_TRUSS_PIERS[1:]):
        truss(p, f, a, b, OLD_TOP, OLD_MID, OLD_W, ((0.8, 0.85), (0.45, 0.5)), paint)
    for u in OLD_TRUSS_PIERS[1:-1]:
        old_truss_pier(p, f, u)
    for u in (first, last):
        old_turret(p, f, u)
        for w in (-OLD_W, OLD_W):
            bar(p, f.flat(u, 2.0, w * 1.18), f.flat(u, f.deck(u) - 0.3, w), 0.8, 0.8, GRANITE, up=(1, 0, 0))

    # Concrete arches: twelve over the west channel and one over the embankment road.
    for a, b in zip(OLD_ARCH_PIERS, OLD_ARCH_PIERS[1:]):
        old_arch_span(p, f, a + 2.2, b - 2.2, OLD_SPRING)
    for k, u in enumerate(OLD_ARCH_PIERS[1:-1], 1):
        old_river_pier(p, f, u, 6.0 if k % 4 == 0 else 4.4, k % 4 == 0)
    old_arch_span(p, f, last + 3, 1095, 5.0)
    old_river_pier(p, f, OLD_ARCH_PIERS[0], 4.4, True)

    # Abutments, the eastern one with a passage through it, then the embankments.
    for a, b in ((0, 24.9), (1095, 1103), (1111, OLD_END)):
        fill(p, f, a, b, -5.4, 5.4, GRANITE, -0.88)
    deck(p, f, 1103, 1111, -5.4, 5.4, -3.2, -0.88, GRANITE)
    for a, b in ((west, 0), (OLD_END, east)):
        fill(p, f, a, b, -5.6, 5.6, "landmark_ballast", -0.03, batter=1.2, side="landmark_lawn")

    # Walkway railings, the looped pattern on the concrete spans, corbels, masts and wires.
    for s in (-1, 1):
        for a, b, w in ((0, first - 1.8, 5.6), (first + 1.8, last - 1.8, 6.0), (last + 1.8, OLD_END, 5.6)):
            railing(p, f, a, b, s * w, height=1.1, step=2.5)
        if lod == 0:
            for a, b in ((0, first - 4), (last + 4, OLD_END)):
                for u in np.arange(a, b - 2.5, 2.5):
                    for y0, y1 in ((0.15, 0.95), (0.95, 0.15)):
                        post(p, f(u, y0, s * 5.6), f(u + 2.5, y1, s * 5.6), 0.05, "landmark_metal", 3)
                    post(p, f(u + 1.25, -1.5, s * 4.5), f(u + 1.25, -0.25, s * 5.55), 0.22, RC, 3)
    if lod == 0:
        spots = [u for u in np.arange(OLD_ARCH_PIERS[0] - 57.5 * 3, OLD_END + 250, 57.5) if not first - 3 < u < last + 3]
        for u in spots:
            old_mast(p, f, u, 5.2)
            old_mast(p, f, u, -5.2)
        for w in TRACKS:
            for h, size in ((5.9, 0.05), (7.2, 0.04)):
                cuts = np.arange(west, east, 57.5).tolist() + [east]
                for a, b in zip(cuts, cuts[1:]):
                    p.beam(f(a, h, w), f(b, h, w), size, "landmark_metal_dark", 3)
    return p


def darnytsia_rail_collider():
    f, p = AXES["darnytsia_rail"], Part("darnytsia_rail_collider", 1)
    first, last = OLD_TRUSS_PIERS[0], OLD_TRUSS_PIERS[-1]
    mat = "landmark_concrete"
    box = lambda lo, hi, y0: lambda u: [(lo, y0), (hi, y0), (hi, 0), (lo, 0)]
    for a, b, half, under in ((0, first, 5.65, -0.9), (first, last, 6.05, -1.0), (last, OLD_END, 5.65, -0.9)):
        chain(p, f, stations(f, a, b, 0.04, 2), box(-half, half, under), mat)
    for a, b in zip(OLD_TRUSS_PIERS, OLD_TRUSS_PIERS[1:]):
        us = np.linspace(a, b, len(OLD_TOP))
        for w in (-OLD_W, OLD_W):
            for i in range(len(OLD_TOP) - 1):
                bar(p, f(us[i], OLD_TOP[i], w), f(us[i + 1], OLD_TOP[i + 1], w), 0.8, 0.85, mat, caps=True)
        for i in (1, 2, 3, 5, 7, 8, 9):
            bar(p, f(us[i], OLD_TOP[i], -OLD_W), f(us[i], OLD_TOP[i], OLD_W), 0.4, 0.4, mat)
    for u in OLD_TRUSS_PIERS[1:-1]:
        column(p, f, block(u - 4.6, u + 4.6, -7.4, 7.4), f.ground(u) - 4, 1.5, mat)
        column(p, f, block(u - 3.1, u + 3.1, -6.2, 6.2), 1.5, 7.75, mat)
        column(p, f, block(u - 2.5, u + 2.5, -5.5, 5.5), 7.75, f.deck(u) - 1.0, mat)
    for u in (first, last):
        column(p, f, block(u - 3.0, u + 3.0, -6.0, 6.0), f.ground(u) - 4, f.deck(u) - 0.9, mat)
        for s in (-1, 1):
            column(p, f, block(u - 1.6, u + 1.6, *sorted((s * 5.9, s * 8.4))), 2.0, f.deck(u) + 3.2, mat)
    for a, b in zip(OLD_ARCH_PIERS, OLD_ARCH_PIERS[1:]):
        c, half = (a + b) / 2, (b - a) / 2 - 2.2
        crown = f.deck(c) - 0.95
        ring = lambda u: [(-4.7, y(u) - 1.2), (4.7, y(u) - 1.2), (4.7, y(u)), (-4.7, y(u))]
        y = lambda u: OLD_SPRING + (crown - OLD_SPRING) * (1 - ((u - c) / half) ** 2)
        loft(p, f.flat, ring, c - half, c + half, mat, step=half / 3)
    for u in OLD_ARCH_PIERS[:-1]:
        column(p, f, block(u - 2.2, u + 2.2, -6.2, 6.2), f.ground(u) - 4, OLD_SPRING, mat)
    old_rib(f, p, last + 3, 1095, 5.0, 0.0, 9.4, 6)
    for a, b in ((0, 24.9), (1095, 1103), (1111, OLD_END)):
        fill(p, f, a, b, -5.4, 5.4, mat, -0.88, step=40)
    for a, b in ((OLD_RAMPS[0], 0), (OLD_END, OLD_RAMPS[1])):
        fill(p, f, a, b, -5.6, 5.6, mat, 0.0, batter=1.2, step=25)
    return p


# ---------------------------------------------------------------- Podilsko-Voskresenskyi bridge
# Main span 344 m and deck 35.8 m wide (uk.wiki); arch and truss heights from a pose fit on a 2019 photo.

PD_CENTRE, PD_ALONG = (690.0, -3103.0), (0.911, 0.412)
PD_DECK, PD_METRO = 27.0, 19.0  # abs: road level, metro floor inside the truss
PD_HALF, PD_RIB_W, PD_TRUSS_W = 17.9, 19.0, 13.0
PD_TOP_CHORD, PD_LOW_CHORD = 25.4, 18.3
PD_CROWN, PD_SPAN, PD_KNEE = 73.0, 172.0, 153.0  # rib axis above water, half span, rib turns into a leg
PD_PANEL = 8.2
PD_END = 236.0  # deck truss reaches this far from the arch centre
FASCIA, LEG = "landmark_paint_podilskyi", "landmark_paint_podilskyi_leg"


def pd_xz(x, w=0.0):
    """Game position x metres east of the arch centre along the bridge, w metres to the south."""
    (cx, cz), (dx, dz) = PD_CENTRE, PD_ALONG
    return (cx + dx * x - dz * w, cz + dz * x + dx * w)


def pd_along(point):
    return (point[0] - PD_CENTRE[0]) * PD_ALONG[0] + (point[1] - PD_CENTRE[1]) * PD_ALONG[1]


AXES["podilskyi"] = Axis("podilskyi", [pd_xz(-PD_END), pd_xz(PD_END)], [(0, PD_DECK), (2 * PD_END, PD_DECK)])
PD_LOWER = Axis("podilskyi", [pd_xz(-PD_END), pd_xz(PD_END)], [(0, PD_METRO), (2 * PD_END, PD_METRO)])


def pd_approach(line, join, east=False, heights=()):
    """Axis of a mapped carriageway, bent to meet the main deck square on at x = join[0]."""
    x, w = join
    if east:
        pts = [pd_xz(x, w), pd_xz(x + 15, w)] + [q for q in line if pd_along(q) > x + 35]
    else:
        pts = [q for q in line if pd_along(q) < x - 35] + [pd_xz(x - 15, w), pd_xz(x, w)]
    length = Axis("podilskyi", pts, [(0, 0), (1, 0)]).length
    if east:
        profile = [(0, PD_DECK), (60, PD_DECK), (620, 18.5), (1200, 13.5), (length - 320, 11.5), (length, None)]
    else:
        profile = [(0, None), (length - 40, PD_DECK), (length, PD_DECK)]
    return axis_on("podilskyi", pts, [*heights, *profile], soften=25)


PD_WEST_SOUTH = pd_approach(way("podilskyi", "195033037 1228083604"), (-PD_END, 9.2))
PD_WEST_NORTH = pd_approach(way("podilskyi", "1227749045"), (-PD_END, -9.2))
PD_EAST_NORTH = pd_approach(way("podilskyi", "661363522"), (PD_END, -9.2), east=True)
PD_EAST_SOUTH = pd_approach(way("podilskyi", "835240851"), (PD_END, 9.2), east=True)
# The link slips into the southern road at a fine angle: it takes that road's height, a hair lower
# so the two do not fight, and the kerbs stop where the carriageways overlap.
_PD_LINK = way("podilskyi", "1227749044")
_PD_LINK_PLAN = Axis("podilskyi", _PD_LINK, [(0, 0), (1, 0)])


def pd_beside(u, w=0.0):
    """Station on the southern road beside a point of the link."""
    x, _, z = _PD_LINK_PLAN.flat(u, 0, w)
    return PD_WEST_SOUTH.station(x, z)


PD_LINK = axis_on("podilskyi", _PD_LINK, [
    (0, None),
    *((float(u), PD_WEST_SOUTH.deck(pd_beside(u)[0]) - 0.045)
      for u in np.linspace(_PD_LINK_PLAN.length - 80, _PD_LINK_PLAN.length + 8, 10))], soften=4)
# Where the link's inner kerb reaches the road, on the link and on the road.
PD_KERB_END, PD_GAP_START = next((float(u), pd_beside(u, 7.3)[0]) for u in np.arange(0, PD_LINK.length, 1.0)
                                 if pd_beside(u, 7.3)[1] > -7.3)
PD_GAP_END = pd_beside(PD_LINK.length, -7.3)[0]


def pd_kerbs(f):
    """(side, from, to) of the parapets along an approach."""
    north = [(-1, 0.0, f.length)]
    if f is PD_WEST_SOUTH:
        north = [(-1, 0.0, PD_GAP_START), (-1, PD_GAP_END, f.length)]
    return [*north, (1, 0.0, PD_KERB_END if f is PD_LINK else f.length)]


# (axis, distance along it of the end that meets the arch bridge or the other road)
PD_APPROACHES = ((PD_WEST_SOUTH, True), (PD_WEST_NORTH, True), (PD_LINK, True), (PD_EAST_NORTH, False),
                 (PD_EAST_SOUTH, False))


def pd_low(f):
    """Intervals where an approach is too close to the ground for piers."""
    us = np.linspace(0, f.length, int(f.length / 6) + 2)
    spans, start = [], None
    for u in us:
        near = f.deck(u) - f.ground(u) < 5.0
        if near and start is None:
            start = u
        if not near and start is not None:
            spans.append((start, u))
            start = None
    if start is not None:
        spans.append((start, f.length))
    return spans


def pd_pier_spots(f, meets_end):
    """65 m apart near the arch bridge and 42 m farther off, skipping the earth ramps."""
    from_join, spots = 45.0, []
    while from_join < f.length:
        u = f.length - from_join if meets_end else from_join
        if f.deck(u) - f.ground(u) >= 5.0:
            spots.append(float(u))
        from_join += 65.0 if from_join < 300 else 42.0
    return spots


def pd_viaduct(p, f, meets_end):
    """Concrete road deck on two steel plate girders with paired columns."""
    lod, length = p.lod, f.length
    if lod == 2:
        deck(p, f, 0, length, -7.5, 7.5, -2.6, -0.02, "landmark_steel_grey", top="landmark_asphalt")
    else:
        deck(p, f, 0, length, -7.5, 7.5, -0.6, -0.03, "landmark_concrete")
        for a, b in ((-4.5, -3.9), (3.9, 4.5)) if lod == 0 else ((-4.5, 4.5),):
            deck(p, f, 0, length, a, b, -2.9, -0.55, "landmark_steel_grey")
        ribbon(p, f, 0, length, -6.2, 6.2, 0.0, "landmark_asphalt")
        for side, a, b in pd_kerbs(f):
            slab(p, f, a, b, side * 7.3 - 0.2, side * 7.3 + 0.2, -0.1, 0.9, "landmark_concrete")
    if lod == 0:
        for w in (-3.0, 0.0, 3.0):
            marks(p, f, 4, length - 4, w)
        for u in np.arange(24, length - 20, 48):
            if f is PD_WEST_SOUTH and PD_GAP_START - 5 < u < PD_GAP_END + 5:
                continue
            lamp(p, f, u, -6.9, 2.6, height=9.0, mat="landmark_metal")
    for a, b in pd_low(f):
        fill(p, f, a, b, -7.4, 7.4, "landmark_concrete_dark", -0.55, batter=0.6, side="landmark_lawn")
    for k, u in enumerate(pd_pier_spots(f, meets_end)):
        top, foot = f.deck(u) - 2.9, f.ground(u) - 3.5
        if lod == 2:
            if k % 5 == 0:
                column(p, f, block(u - 1.2, u + 1.2, -5.0, 5.0), foot, top + 0.3, LEG)
            continue
        if lod == 1:
            column(p, f, block(u - 1.0, u + 1.0, -5.2, 5.2), foot, top, LEG)
            continue
        for w in (-4.2, 4.2):
            column(p, f, pill(u, w - 1.1, w + 1.1, 2.2, 5), foot, top - 1.3, LEG)
        column(p, f, block(u - 1.3, u + 1.3, -5.8, 5.8), top - 1.3, top + 0.02, LEG, bottom=LEG)


def pd_axis_y(x):
    """Rib axis height, abs."""
    return WATER + PD_CROWN * (1 - (abs(x) / PD_SPAN) ** 2.27)


def pd_slope(x):
    return -math.copysign(PD_CROWN * 2.27 * (abs(x) / PD_SPAN) ** 1.27 / PD_SPAN, x)


def pd_rib_box(side, w0, w1, lo, hi):
    """Ring for a strip of the rib: w offsets from the rib plane, lo/hi measured square to the curve."""
    def ring(u):
        x = u - PD_END
        y, k = pd_axis_y(x), math.hypot(1, pd_slope(x))
        c = side * PD_RIB_W
        return [(c + side * w0, y + lo * k), (c + side * w1, y + lo * k),
                (c + side * w1, y + hi * k), (c + side * w0, y + hi * k)]
    return ring


def pd_leg(p, f, end, side, mat):
    top = f.flat(PD_END + end * 149.0, pd_axis_y(149.0), side * PD_RIB_W)
    wedge(p, top, f.flat(PD_END + end * 176.0, WATER - 4.0, side * PD_RIB_W), 4.4, 5.8, 9.5, mat)


def pd_arch(p, f):
    lod = p.lod
    steel, night = "landmark_steel_white", "landmark_emissive"
    a, b = PD_END - PD_KNEE, PD_END + PD_KNEE
    step = (3.8, 9.0, 24.0)[lod]
    for side in (-1, 1):
        loft(p, f.flat, pd_rib_box(side, -1.5, 1.5, -2.25, 2.25), a, b, steel, step=step)
        if lod < 2:
            loft(p, f.flat, pd_rib_box(side, 1.5, 1.62, -2.05, -1.7), a + 2, b - 2, night, step=step * (1.5, 2.5)[lod], caps="")
        if lod == 0:
            loft(p, f.flat, pd_rib_box(side, 1.5, 1.55, -0.25, 0.25), a, b, "landmark_steel_grey", step=step, caps="")
        if lod == 0:
            for off in (-1.35, 1.35):
                pts = [f.flat(PD_END + x, pd_axis_y(x) + 2.25 * math.hypot(1, pd_slope(x)) + 1.0, side * PD_RIB_W + off)
                       for x in np.linspace(-138, 138, 61)]
                for q, r in zip(pts, pts[1:]):
                    p.beam(q, r, 0.07, "landmark_metal", 3)
                    p.beam((q[0], q[1] - 1.0, q[2]), q, 0.06, "landmark_metal", 3)
        # Concrete legs run the rib's thrust down to the water at 45 degrees.
        for end in (-1, 1):
            pd_leg(p, f, end, side, LEG)

    # Lattice between the ribs, two layers, from about 40 m above the water to the crown.
    xs = np.linspace(-118.9, 118.9, 30)
    inner = PD_RIB_W - 1.45
    at = lambda x, s, w: f.flat(PD_END + x, pd_axis_y(x) + s * 1.6, w)
    size = (0.34, 0.45, 0.8)[lod]
    for i, x in enumerate(xs):
        if lod == 2 and i % 4:
            continue
        for s in (-1, 1):
            bar(p, at(x, s, -inner), at(x, s, inner), size, size, steel)
        if lod == 0:
            bar(p, at(x, -1, -inner), at(x, 1, 0), size * 0.7, size * 0.7, steel)
            bar(p, at(x, -1, inner), at(x, 1, 0), size * 0.7, size * 0.7, steel)
        if lod < 2 and i + 1 < len(xs):
            for s in ((-1, 1) if lod == 0 else (1,)):
                bar(p, at(x, s, -inner), at(xs[i + 1], s, inner), size, size, steel)
                bar(p, at(x, s, inner), at(xs[i + 1], s, -inner), size, size, steel)
            if lod == 0:
                for w in (-inner, 0.0, inner):
                    bar(p, at(x, 1, w), at(xs[i + 1], 1, w), 0.25, 0.25, steel)

    # 34 rods a side, upright in the middle and splaying to 14 degrees at the ends.
    for i, x in enumerate(np.linspace(-135, 135, 34)):
        if lod == 2 and i % 4 != 1:
            continue
        lean = math.tan(math.radians(14) * x / 135)
        top = x
        for _ in range(6):
            top = x + lean * (pd_axis_y(top) - 2.6 - PD_DECK)
        for side in (-1, 1):
            foot = f.flat(PD_END + x, PD_DECK + 0.4, side * (PD_HALF - 0.45))
            head = f.flat(PD_END + top, pd_axis_y(top) - 2.25 * math.hypot(1, pd_slope(top)) + 0.3, side * (PD_RIB_W - 1.0))
            if lod == 0:
                p.beam(f.flat(PD_END + x, PD_DECK, side * (PD_HALF - 0.45)), foot, 0.7, FASCIA, 6)
                p.beam(foot, head, 0.2, "landmark_steel_grey", 4)
            else:
                p.beam(foot, head, (0.25, 0.5)[lod - 1], "landmark_steel_grey", 3)


def pd_edge(side):
    """Deck edge, stepping out around the rib where it passes through."""
    bulge = table((0, PD_HALF), (PD_END - 156, PD_HALF), (PD_END - 153, 21.4), (PD_END - 128, 21.4),
                  (PD_END - 124, PD_HALF), (PD_END + 124, PD_HALF), (PD_END + 128, 21.4), (PD_END + 153, 21.4),
                  (PD_END + 156, PD_HALF), (2 * PD_END, PD_HALF))
    return lambda u: side * bulge(u)


def pd_deck(p, f):
    lod, end = p.lod, 2 * PD_END
    grey = "landmark_steel_grey"
    breaks = [0, *(PD_END + x for x in (-156, -153, -128, -124, 124, 128, 153, 156)), end]
    for a, b in zip(breaks, breaks[1:]):
        caps = ("s" if a == 0 else "") + ("e" if b == end else "")
        for side in (-1, 1):
            edge = pd_edge(side)
            chain(p, f, [a, b], lambda u: [(min(edge(u), side * 16.6), -1.35), (max(edge(u), side * 16.6), -1.35),
                                           (max(edge(u), side * 16.6), 0.12), (min(edge(u), side * 16.6), 0.12)],
                  FASCIA, caps)
    deck(p, f, 0, end, -16.62, 16.62, -0.9, -0.03, "landmark_concrete")
    for side in (-1, 1):
        ribbon(p, f, 0, end, side * 9.2 - 6.2, side * 9.2 + 6.2, 0.0, "landmark_asphalt")
    if lod < 2:
        slab(p, f, 0, end, -2.6, 2.6, -0.1, 0.2, "landmark_concrete")
        for side in (-1, 1):
            railing(p, f, 0, end, lambda u: pd_edge(side)(u) - side * 0.25, y=0.12, step=4.1)
    if lod == 0:
        for side in (-1, 1):
            for off in (-3.0, 0.0, 3.0):
                marks(p, f, 3, end - 3, side * 9.2 + off)
            for off in (-6.0, 6.0):
                ribbon(p, f, 0, end, side * 9.2 + off - 0.09, side * 9.2 + off + 0.09, 0.02, "landmark_marking")

    # Two Warren trusses, their floor beams, side walkways and the brackets under the deck edges.
    panels = round(end / PD_PANEL)
    us = np.linspace(0, end, panels + 1)
    for side in (-1, 1):
        w = side * PD_TRUSS_W
        for y in (PD_TOP_CHORD, PD_LOW_CHORD):
            slab(p, f.flat, 0, end, w - 0.45, w + 0.45, y - 0.4, y + 0.4, grey)
        every = (1, 1, 6)[lod]
        for i in range(0, panels, every):
            a, b = us[i], us[min(i + every, panels)]
            mid = (a + b) / 2
            size = (0.55, 0.6, 1.1)[lod]
            bar(p, f.flat(a, PD_LOW_CHORD, w), f.flat(mid, PD_TOP_CHORD, w), size, size, grey)
            bar(p, f.flat(mid, PD_TOP_CHORD, w), f.flat(b, PD_LOW_CHORD, w), size, size, grey)
        if lod < 2:
            walk = side * (PD_TRUSS_W + 1.1)
            slab(p, f.flat, 0, end, walk - 0.6, walk + 0.6, 22.9, 23.05, grey)
            railing(p, f.flat, 0, end, walk + side * 0.55, y=23.05, step=4.1, height=1.1)
            for u in us[::(1 if lod == 0 else 3)]:
                bar(p, f.flat(u, 21.6, w), f.flat(u, PD_DECK - 1.3, side * 17.4), 0.4, 0.45, grey)
    if lod < 2:
        for u in us[::(1 if lod == 0 else 4)]:
            for y in (PD_TOP_CHORD, PD_LOW_CHORD):
                bar(p, f.flat(u, y, -PD_TRUSS_W), f.flat(u, y, PD_TRUSS_W), 0.45, 0.6, grey)
    slab(p, f.flat, 0, end, -12.4, 12.4, PD_METRO - 0.45, PD_METRO - 0.02, "landmark_concrete_dark")
    if lod < 2:
        dar_track(p, PD_LOWER, 0, end, (-4.0, 4.0))
    if lod == 0:
        for i, u in enumerate(us[:-1]):
            w = PD_TRUSS_W if i % 2 else -PD_TRUSS_W
            bar(p, f.flat(u, PD_LOW_CHORD - 0.1, -w), f.flat(us[i + 1], PD_LOW_CHORD - 0.1, w), 0.25, 0.25, grey)

    # Lamps with two raised arms along the median.
    if lod < 2:
        for u in np.arange(14, end, 24 if lod == 0 else 48):
            p.beam(f(u, 0.15, 0), f(u, 9.6, 0), 0.32, "landmark_metal", 6 if lod == 0 else 3)
            for side in (-1, 1):
                p.beam(f(u, 9.5, 0), f(u, 11.0, side * 2.3), 0.14, "landmark_metal", 4)
                bar(p, f(u, 11.0, side * 1.9), f(u, 11.15, side * 2.9), 0.4, 0.16, "landmark_emissive", caps=True)
    # Thin night line under each fascia.
    for side in (-1, 1):
        for a, b in ((0, PD_END - 157), (PD_END - 123, PD_END + 123), (PD_END + 157, end)):
            slab(p, f, a, b, *sorted((side * (PD_HALF + 0.02), side * (PD_HALF + 0.12))), -1.2, -1.0, "landmark_emissive",
                 caps="")


def pd_piers(p, f):
    """White wall piers with rounded corners at the arch springing and at the side span ends."""
    lod = p.lod
    for x in (-PD_END + 1.6, -PD_SPAN, PD_SPAN, PD_END - 1.6):
        u = PD_END + x
        thick = 3.2 if abs(x) > PD_SPAN + 1 else 5.0
        n = (4, 2, 1)[lod]
        if n > 1:
            column(p, f, pill(u, -12.0, 12.0, thick, n), f.ground(u) - 4, 16.6, LEG)
            column(p, f, pill(u, -12.4, 12.4, thick + 0.8, n), 16.6, 17.3, LEG, bottom=LEG)
        else:
            column(p, f, block(u - thick / 2, u + thick / 2, -12.0, 12.0), f.ground(u) - 4, 17.3, LEG)
        for w in (-PD_TRUSS_W, PD_TRUSS_W) if lod < 2 else ():
            column(p, f, block(u - 0.9, u + 0.9, w - 1.0, w + 1.0), 17.3, PD_LOW_CHORD - 0.3, "landmark_metal_dark")


def podilskyi(lod):
    f, p = AXES["podilskyi"], Part("podilskyi", lod)
    pd_deck(p, f)
    pd_arch(p, f)
    pd_piers(p, f)
    for axis, meets_end in PD_APPROACHES:
        pd_viaduct(p, axis, meets_end)
    return p


def podilskyi_collider():
    f, p = AXES["podilskyi"], Part("podilskyi_collider", 1)
    mat, end = "landmark_concrete", 2 * PD_END
    breaks = [0, *(PD_END + x for x in (-156, -153, -128, -124, 124, 128, 153, 156)), end]
    for a, b in zip(breaks, breaks[1:]):
        chain(p, f, [a, b], lambda u: [(pd_edge(-1)(u), -1.35), (pd_edge(1)(u), -1.35), (pd_edge(1)(u), 0.0),
                                       (pd_edge(-1)(u), 0.0)], mat, ("s" if a == 0 else "") + ("e" if b == end else ""))
    slab(p, f.flat, 0, end, -13.4, 13.4, PD_LOW_CHORD - 0.4, PD_METRO, mat)
    for side in (-1, 1):
        loft(p, f.flat, pd_rib_box(side, -1.5, 1.5, -2.25, 2.25), PD_END - PD_KNEE, PD_END + PD_KNEE, mat, step=22)
        for e in (-1, 1):
            pd_leg(p, f, e, side, mat)
    for x in np.linspace(-118.9, 118.9, 30)[::3]:
        bar(p, f.flat(PD_END + x, pd_axis_y(x) + 1.6, -17.55), f.flat(PD_END + x, pd_axis_y(x) + 1.6, 17.55), 0.5, 0.5, mat)
    for x in (-PD_END + 1.6, -PD_SPAN, PD_SPAN, PD_END - 1.6):
        column(p, f, block(PD_END + x - 2.0, PD_END + x + 2.0, -12.0, 12.0), f.ground(PD_END + x) - 4, PD_LOW_CHORD - 0.4, mat)
    for r, meets_end in PD_APPROACHES:
        kerbs = pd_kerbs(r)

        def ring(u):
            # Where there is no parapet it stays 2 cm high, so the outline keeps its corners.
            north, south = (0.9 if any(k == side and a <= u <= b for k, a, b in kerbs) else 0.02 for side in (-1, 1))
            return [(-7.5, -1.6), (7.5, -1.6), (7.5, south), (7.1, 0.0), (-7.1, 0.0), (-7.5, north)]

        breaks = {u + d for _, a, b in kerbs for u, d in ((a, 0.0), (a, -0.5), (b, 0.0), (b, 0.5)) if 0 < u < r.length}
        chain(p, r, sorted({*stations(r, 0, r.length, 0.05, 1.6), *breaks}), ring, mat)
        for a, b in pd_low(r):
            fill(p, r, a, b, -7.4, 7.4, mat, -1.55, batter=0.6, step=90)
        for u in pd_pier_spots(r, meets_end):
            column(p, r, block(u - 1.2, u + 1.2, -5.3, 5.3), r.ground(u) - 3.5, r.deck(u) - 1.55, mat)
    return p


# ---------------------------------------------------------------- Rybalskyi (Petrivskyi) railway bridge
# Span lengths from a joint fit of two panoramas, heights from the same photos; single track.

RYB_RAIL, RYB_END = 17.0, 1429.0
AXES["rybalskyi_rail"] = axis_on("rybalskyi_rail", way("rybalskyi_rail", "244211418"),
                                 [(-240, None), (0, RYB_RAIL), (RYB_END, RYB_RAIL), (1660, None)])
RYB_RAMPS = (-240.0, 1660.0)
# (start, end, truss height): three low through spans, five tall ones, then deck trusses.
RYB_LOW, RYB_TALL, RYB_W = 8.5, 15.0, 2.9
RYB_THROUGH = [(0, 55, RYB_LOW), (55, 110, RYB_LOW), (110, 165, RYB_LOW),
               *((u, u + 110, RYB_TALL) for u in (165, 275, 385, 495, 605))]
RYB_UNDER = [*(715 + 55 * k for k in range(13)), RYB_END]
RYB_RIVER_PIERS = (110, 165, 220, 275, 385, 495, 550, 605, 660, 715)
RYB_SEAT = 15.5  # abs, pier tops
STEEL, PIER = "landmark_paint_rybalskyi_rail", "landmark_paint_rybalskyi_rail_pier"


def ryb_shore_pier(p, f, u=55.0):
    """Round shaft, heavy ledge and a block upper part, with the painted flood gauge."""
    n = (6, 3, 2)[p.lod]
    mat = "landmark_concrete_dark"
    column(p, f, pill(u, -3.85, 3.85, 4.0, n), f.ground(u) - 4, 8.0, mat)
    column(p, f, pill(u, -4.2, 4.2, 4.8, n), 8.0, 9.2, PIER, bottom=PIER)
    column(p, f, block(u - 1.9, u + 1.9, -3.5, 3.5), 9.2, RYB_SEAT, mat)
    if p.lod:
        return
    for y in np.arange(10.3, RYB_SEAT - 0.5, 1.1):
        for w in (-3.53, 3.53):
            slab(p, f.flat, u - 1.93, u + 1.93, w - 0.02, w + 0.02, y, y + 0.06, "landmark_concrete")
    face = u - 2.02  # the gauge faces the west-bank promenade
    slab(p, f.flat, face - 0.05, face, -0.35, 0.35, max(f.ground(u), WATER) + 0.6, 7.8, "landmark_marking")
    for k, y in enumerate(np.arange(max(f.ground(u), WATER) + 0.9, 7.5, 0.4)):
        slab(p, f.flat, face - 0.07, face - 0.05, -0.3 if k % 5 else -0.35, 0.05, y, y + 0.18, "landmark_metal_dark")


def ryb_river_pier(p, f, u):
    """Battered concrete wall with a pointed ice breaker upstream."""
    lod = p.lod
    foot = f.ground(u) - 4
    if u == 495:  # the wide stepped base under the middle of the river
        column(p, f, block(u - 4.5, u + 4.5, -10.5, 8.5), foot, 2.5, PIER)
        column(p, f, block(u - 3.6, u + 3.6, -9.0, 7.0), 2.5, 4.0, PIER)
        foot = 4.0
    plan = [(u - 2.6, -3.6), (u, -7.0), (u + 2.6, -3.6), (u + 2.6, 5.4), (u - 2.6, 5.4)]
    column(p, f, plan, foot, RYB_SEAT - (0.7 if lod < 2 else 0.0), PIER, taper=0.84)
    if lod < 2:
        column(p, f, block(u - 2.5, u + 2.5, -5.4, 5.0), RYB_SEAT - 0.7, RYB_SEAT, PIER, bottom=PIER)


def ryb_bearings(p, f, u):
    for w in (-RYB_W, RYB_W):
        column(p, f, block(u - 0.6, u + 0.6, w - 0.45, w + 0.45), RYB_SEAT, f.deck(u) - 1.3, "landmark_metal_dark")


def ryb_through(p, f, a, b, height):
    lod = p.lod
    n = 6 if lod == 2 else 10
    top = [0.0] + [height] * (n - 1) + [0.0]
    chord = 0.75 if height == RYB_TALL else 0.55
    truss(p, f, a + 0.25, b - 0.25, top, None, RYB_W, ((chord, chord), (chord * 0.65, chord * 0.7)), STEEL, sway=2)
    if lod:
        return
    us = np.linspace(a + 0.25, b - 0.25, n + 1)
    for side in (-RYB_W, RYB_W):
        # Inspection rail along the top chord and a ladder up the western end post.
        for h in (0.55, 1.1):
            p.beam(f(us[1], height + h, side), f(us[-2], height + h, side), 0.07, STEEL, 3)
        for u in np.linspace(us[1], us[-2], 2 * (n - 2) + 1):
            p.beam(f(u, height + 0.2, side), f(u, height + 1.1, side), 0.07, STEEL, 3)
    foot, head = np.array(f(us[0], 0.5, RYB_W + 0.6)), np.array(f(us[1], height + 0.5, RYB_W + 0.6))
    across = np.array(heading(f, a)[1]) * 0.25
    for off in (-across, across):
        p.beam(foot + off, head + off, 0.08, "landmark_metal", 3)
    steps = int(np.linalg.norm(head - foot) / 0.6)
    for k in range(1, steps):
        c = foot + (head - foot) * k / steps
        p.beam(c - across, c + across, 0.05, "landmark_metal", 3)
    # Catenary frames standing on the top chords.
    for u in us[2:-2:2]:
        for side in (-RYB_W, RYB_W):
            post(p, f(u, height, side), f(u, height + 1.7, side), 0.12, STEEL, 3)
        post(p, f(u, height + 1.7, -RYB_W), f(u, height + 1.7, RYB_W), 0.12, STEEL, 3)


def ryb_under(p, f, a, b):
    """Deck truss: the train rides on top."""
    lod, depth = p.lod, 6.5
    if lod == 2:
        # One thick plane reads the same from the side.
        us = np.linspace(a + 0.3, b - 0.3, 5)
        for i, j, h, k in ((0, 1, 0, -depth), (1, 3, -depth, -depth), (3, 4, -depth, 0), (1, 2, -depth, 0),
                           (2, 3, 0, -depth)):
            bar(p, f(us[i], h - 0.6, 0), f(us[j], k - 0.6, 0), 0.9, 0.9, STEEL)
        return
    n = 8
    bottom = [-0.6] + [-depth] * (n - 1) + [-0.6]
    truss(p, f, a + 0.3, b - 0.3, bottom, None, RYB_W * 0.85, ((0.5, 0.55), (0.35, 0.4)), STEEL, braced=lod == 0)


def ryb_mast(p, f, u, w=3.4):
    mat = "landmark_metal_dark"
    for du in (-0.25, 0.25):
        post(p, f(u + du, -0.9, w), f(u + du * 0.4, 8.0, w), 0.12, mat)
    for i in range(7):
        a, b = 0.1 + i * 1.1, 0.1 + (i + 1) * 1.1
        side = 1 if i % 2 else -1
        post(p, f(u - side * 0.2, a, w), f(u + side * 0.2, b, w), 0.07, mat)
    post(p, f(u, 7.7, w), f(u, 6.4, 0.3), 0.09, mat)
    post(p, f(u, 5.9, w), f(u, 5.9, 0.2), 0.07, mat)


def rybalskyi_rail(lod):
    f, p = AXES["rybalskyi_rail"], Part("rybalskyi_rail", lod)
    west, east = RYB_RAMPS
    through_end = RYB_UNDER[0]
    for a, b, height in RYB_THROUGH:
        ryb_through(p, f, a, b, height)
    for a, b in zip(RYB_UNDER, RYB_UNDER[1:]):
        ryb_under(p, f, a, b)

    # Floor: deep side girders and plate under the through spans, top flanges over the deck trusses.
    for s in (-1, 1):
        deck(p, f, 0, through_end, s * RYB_W - 0.3, s * RYB_W + 0.3, -1.3, -0.1, "landmark_metal_dark")
        deck(p, f, through_end, RYB_END, s * RYB_W * 0.85 - 0.3, s * RYB_W * 0.85 + 0.3, -0.85, -0.25, STEEL)
        if lod < 2:
            deck(p, f, 0, RYB_END, min(s * 3.3, s * 3.9), max(s * 3.3, s * 3.9), -0.25, -0.12, STEEL)
            railing(p, f, 0, RYB_END, s * 3.85, y=-0.12, step=2.8, mat=STEEL)
    deck(p, f, 0, RYB_END, -2.0, 2.0, -0.22, -0.02, "landmark_metal_dark")
    if lod < 2:
        spots = np.arange(0, RYB_END, 5.5 if lod == 0 else 22)
        for u in spots:
            bar(p, f(u, -0.55, -3.8), f(u, -0.55, 3.8), 0.3, 0.45, STEEL)
    dar_track(p, f, west, east, (0.0,))
    if lod == 0:
        for u in np.arange(through_end + 20, RYB_END, 55.0):
            ryb_mast(p, f, u)
        for u in (-180.0, -120.0, -60.0, RYB_END + 40, RYB_END + 100, RYB_END + 160):
            ryb_mast(p, f, u)
        for a, b in zip(np.arange(west, east, 55.0), np.arange(west, east, 55.0)[1:]):
            for h, size in ((5.9, 0.05), (7.1, 0.04)):
                p.beam(f(a, h, 0.2), f(b, h, 0.2), size, "landmark_metal_dark", 3)

    ryb_shore_pier(p, f)
    for u in RYB_RIVER_PIERS:
        ryb_river_pier(p, f, u)
        if lod < 2:
            ryb_bearings(p, f, u)
    for u in RYB_UNDER[1:-1]:
        seat = RYB_SEAT - 0.5 if lod < 2 else f.deck(u) - 0.9
        column(p, f, block(u - 1.6, u + 1.6, -4.2, 4.2), f.ground(u) - 4, seat, PIER, taper=0.9)
        if lod < 2:
            column(p, f, block(u - 1.9, u + 1.9, -4.4, 4.4), seat, f.deck(u) - 0.9, PIER, bottom=PIER)
    ryb_bearings(p, f, 55.0)

    for a, b in ((west, 0), (RYB_END, east)):
        fill(p, f, a, b, -4.0, 4.0, "landmark_ballast", -0.03, batter=1.2, side="landmark_lawn")
    # Stone abutments where the embankments meet the spans.
    for a, b in ((-1.5, 0.4), (RYB_END - 0.4, RYB_END + 1.5)):
        column(p, f, block(a, b, -4.6, 4.6), f.ground((a + b) / 2) - 4, f.deck(a) - 0.25, "landmark_concrete")
    return p


def rybalskyi_rail_collider():
    f, p = AXES["rybalskyi_rail"], Part("rybalskyi_rail_collider", 1)
    mat = "landmark_concrete"
    chain(p, f, stations(f, 0, RYB_END, 0.04, 2), lambda u: [(-3.9, -1.3), (3.9, -1.3), (3.9, 0.0), (-3.9, 0.0)], mat)
    for a, b, height in RYB_THROUGH:
        panel = (b - a) / 10
        nodes = [(a + 0.25, 0.0), (a + panel, height), (b - panel, height), (b - 0.25, 0.0)]
        size = 0.75 if height == RYB_TALL else 0.55
        for w in (-RYB_W, RYB_W):
            for (u, h), (v, k) in zip(nodes, nodes[1:]):
                bar(p, f(u, h, w), f(v, k, w), size, size, mat, caps=True)
        for u in np.linspace(a + panel, b - panel, 5):
            bar(p, f(u, height, -RYB_W), f(u, height, RYB_W), 0.35, 0.35, mat)
    for a, b in zip(RYB_UNDER, RYB_UNDER[1:]):
        for w in (-RYB_W * 0.85, RYB_W * 0.85):
            bar(p, f(a + 7, -6.5, w), f(b - 7, -6.5, w), 0.5, 0.55, mat, caps=True)
    column(p, f, pill(55.0, -3.85, 3.85, 4.0, 2), f.ground(55) - 4, 8.0, mat)
    column(p, f, block(53.1, 56.9, -3.5, 3.5), 8.0, f.deck(55) - 1.3, mat)
    for u in RYB_RIVER_PIERS:
        if u == 495:
            column(p, f, block(u - 4.5, u + 4.5, -10.5, 8.5), f.ground(u) - 4, 2.5, mat)
        column(p, f, block(u - 2.4, u + 2.4, -5.4, 5.2), f.ground(u) - 4, f.deck(u) - 1.3, mat)
    for u in RYB_UNDER[1:-1]:
        column(p, f, block(u - 1.6, u + 1.6, -4.2, 4.2), f.ground(u) - 4, f.deck(u) - 1.3, mat)
    for a, b in ((RYB_RAMPS[0], 0), (RYB_END, RYB_RAMPS[1])):
        fill(p, f, a, b, -4.0, 4.0, mat, 0.0, batter=1.2, step=30)
    return p


MODELS = {
    "darnytskyi": (darnytskyi, darnytskyi_collider),
    "darnytsia_rail": (darnytsia_rail, darnytsia_rail_collider),
    "podilskyi": (podilskyi, podilskyi_collider),
    "rybalskyi_rail": (rybalskyi_rail, rybalskyi_rail_collider),
}


def check(budgets=(("darnytskyi", 80000), ("darnytsia_rail", 60000), ("podilskyi", 80000), ("rybalskyi_rail", 60000))):
    """Self-check inside Blender: triangle budgets, ends on the ground, the two Darnytsia bridges apart.

    blender -b --factory-startup --python-expr "import sys; sys.path.insert(0, 'tools/kyiv/landmarks'); \\
    import bridges_arch; bridges_arch.check()"
    """
    import bpy
    from mathutils.bvhtree import BVHTree

    meshes = {}
    for name, limit in budgets:
        build, solid = MODELS[name]
        for lod, cap in ((0, limit), (1, 12500), (2, 2500), (-1, 2500)):
            part = solid() if lod < 0 else build(lod)
            data = part.finish(bpy.context.scene.collection).data
            data.calc_loop_triangles()
            count = len(data.loop_triangles)
            print(f"CHECK {name} lod {lod}: {count} triangles (limit {cap})")
            assert count <= cap, (name, lod, count)
            if lod == 0:
                meshes[name] = BVHTree.FromPolygons([v.co for v in data.vertices], [p.vertices for p in data.polygons])
    crossing = meshes["darnytskyi"].overlap(meshes["darnytsia_rail"])
    assert not crossing, f"the Darnytsia bridges intersect in {len(crossing)} face pairs"
    ends = [(AXES["darnytskyi"], (0.0, DAR_END)), (AXES["darnytsia_rail"], OLD_RAMPS),
            (AXES["rybalskyi_rail"], RYB_RAMPS), (PD_LINK, (0.0,)),
            *((axis, (0.0,) if meets_end else (axis.length,)) for axis, meets_end in PD_APPROACHES if axis is not PD_LINK)]
    for axis, us in ends:
        for u in us:
            gap = axis.deck(u) - axis.ground(u)
            assert -0.1 < gap < 0.8, (axis.name, u, gap)
    print("CHECK ok")


if __name__ == "__main__":
    check()
