"""Parkovyi suspension bridge (1957), the glass bridge (2019) and the Venetian arch (1966).

Parkovyi: spans 17.9 + 60 + 180 + 60 + 3x36 m, pylons 32 m, 7 m walkway (uk.wikipedia, Structurae).
Glass bridge: two plan bends and platform outline from OpenStreetMap w660559170 / w696378604.
Venetian: 160 m from OSM w995913744, 72 m arch. Heights, sections and colours of all three are
estimates from Wikimedia Commons photographs.
"""

import math

import numpy as np

from bridge_kit import (SURVEY, WATER, Axis, bar, cable, dashes, loft, rail, slab, strip,
                        way)
from kit import PALETTE, Frame, Part, edges, railing

PALETTE.update(
    landmark_paint_parkovyi_red="a8474c",
    landmark_paint_parkovyi_footway="a7b5a4",
    landmark_paint_glass_lane="8a504a",
    landmark_paint_glass_girder="a8a59c",
    landmark_paint_venetian="bcc0b1",
    landmark_paint_venetian_slab="b0a58f",
)

WHITE, GREY, STEEL = "landmark_steel_white", "landmark_steel_grey", "landmark_metal"
DARK, CONCRETE, STONE = "landmark_metal_dark", "landmark_concrete", "landmark_stone_light"
GOLD, LIGHT, ASPHALT = "landmark_gold", "landmark_emissive", "landmark_asphalt"


# ---------------------------------------------------------------- shared pieces

def rod(part, axis, a, b, size, mat, caps=False):
    """Square member between two (u, y, w) points."""
    bar(part, axis(*a), axis(*b), size, size, mat, caps=caps)


def card(part, axis, u0, u1, y0, y1, w, mat, sides=(-1, 1)):
    """Thin upright plate along the axis, seen from the listed sides."""
    for side in sides:
        at = w + 0.001 * side  # the edges are open: a wider gap shows the back face through them
        ring = [axis(u0, y0, at), axis(u1, y0, at), axis(u1, y1, at), axis(u0, y1, at)]
        part.face(ring[::side], mat)


def plate(part, axis, points, mat, up=True):
    """Face over (u, y, w) points, wound to be seen from above, or from below."""
    area = sum(a[0] * b[2] - b[0] * a[2] for a, b in edges(points))
    if (area > 0) == up:
        points = points[::-1]
    part.face([axis(*p) for p in points], mat)


def across(part, axis, outline, w0, w1, mat):
    """Solid with a (u, y) side profile, running from w0 to w1."""
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in edges(outline)) < 0:
        outline = outline[::-1]
    part.face([axis(u, y, w1) for u, y in outline], mat)
    part.face([axis(u, y, w0) for u, y in outline[::-1]], mat)
    for (u0, y0), (u1, y1) in edges(outline):
        part.face([axis(u0, y0, w0), axis(u1, y1, w0), axis(u1, y1, w1), axis(u0, y0, w1)], mat)


def flight(part, axis, u, wide, top, foot, mat):
    """Stair running across the axis from top (w, absolute y) down to foot (w, y)."""
    (w0, y0), (w1, y1) = top, foot
    points = [top]
    if part.lod == 0:
        n = max(2, round((y0 - y1) / 0.17))
        for i in range(1, n + 1):
            y = y0 - (y0 - y1) * i / n
            points += [(w0 + (w1 - w0) * (i - 1) / n, y), (w0 + (w1 - w0) * i / n, y)]
    else:
        points.append(foot)
    ring = [*points, (w1, y1 - 0.5), (w0, y0 - 0.5)]
    loft(part, axis.flat, ring, u - wide / 2, u + wide / 2, mat)
    if part.lod == 0:
        for du in (-wide / 2 + 0.1, wide / 2 - 0.1):
            rod(part, axis.flat, (u + du, y0 + 1.0, w0), (u + du, y1 + 1.0, w1), 0.08, STEEL, True)
            for t in np.linspace(0, 1, max(2, round(abs(w1 - w0) / 2)) + 1):
                w, y = w0 + (w1 - w0) * t, y0 + (y1 - y0) * t
                rod(part, axis.flat, (u + du, y - 0.3, w), (u + du, y + 1.0, w), 0.06, STEEL)


def lantern(part, axis, u, y, w, size, cap):
    """Bell lantern hanging under its cap; y is the rim of the cap above the deck."""
    x, z = axis.plan(u, w)
    h = axis.deck(u) + y
    part.lathe(x, z, [(0, h - size), (size * 0.5, h - size * 0.7), (size * 0.65, h)], 6, LIGHT, False)
    part.lathe(x, z, [(0, h), (size * 0.85, h), (size * 0.45, h + size * 0.35), (0, h + size * 0.6)],
               6, cap, False)


# ---------------------------------------------------------------- Parkovyi

RED, FOOT = "landmark_paint_parkovyi_red", "landmark_paint_parkovyi_footway"
P_HALF = 4.05  # deck outline is 8.1 m wide
P_PLANE = 4.0  # chain and hanger planes
P_WEB = 3.75
P_RAIL = 3.55
P_PYLONS = (88, 268)
P_APEX = 26.0  # chain centre at the pylon saddles
P_PIERS = (28, 88, 268, 328, 364, 400)
P_SPANS = ((28, 88), (88, 268), (268, 328))
P_HANGERS = [*range(38, 79, 10), *range(98, 259, 10), *range(278, 319, 10)]
P_DECK_END, P_END = 436, 468  # girders stop, paved ramp reaches the island
P_STAIRS = 430
P_PIER_DROP = 3.85  # deck to pier top: 2.75 girder and 1.1 bearing


def parkovyi_axis():
    a, b = (np.array(p) for p in SURVEY["parkovyi"]["lines"]["163254636"][:2])
    end = a + (b - a) / np.linalg.norm(b - a) * P_END
    profile = [(0, 27.0), (88, 24.2), (178, 24.7), (268, 23.8), (328, 21.6), (364, 18.0),
               (400, 14.0), (P_DECK_END, 9.5), (P_END, 7.6)]
    return Axis("parkovyi", [tuple(a), tuple(end)], profile)


def chain_y(u):
    """Chain centre above the deck: nearly straight side spans, parabolic 180 m main span."""
    if 88 <= u <= 268:
        return 3 + (P_APEX - 3) * ((u - 178) / 90) ** 2
    t = (u - 28) / 60 if u < 88 else (328 - u) / 60
    return 0.3 + (P_APEX - 0.3) * t - 4 * t * (1 - t)


def chain(p, f, w, step, wide=0.3, deep=0.8):
    for u0, u1 in P_SPANS:
        loft(p, f, lambda u: [(w - wide / 2, chain_y(u) - deep / 2), (w + wide / 2, chain_y(u) - deep / 2),
                              (w + wide / 2, chain_y(u) + deep / 2), (w - wide / 2, chain_y(u) + deep / 2)],
             u0, u1, WHITE, step=step)


def chain_trim(p, f, side):
    """Maintenance handrail on top of a chain, its LED string and the anti-climb fans."""
    w = side * P_PLANE
    for u in np.arange(29.5, 327, 2.5):
        rod(p, f, (u, chain_y(u) + 0.3, w), (u, chain_y(u) + 1.25, w), 0.05, WHITE)
    for u0, u1 in P_SPANS:
        us = np.linspace(u0, u1, round((u1 - u0) / 4) + 1)
        for a, b in zip(us, us[1:]):
            rod(p, f, (a, chain_y(a) + 1.25, w), (b, chain_y(b) + 1.25, w), 0.07, WHITE)
    for u in np.arange(29, 327, 1.6):
        glow = "landmark_emissive_green" if 140 < u < 216 else LIGHT
        card(p, f, u, u + 0.14, chain_y(u) - 0.07, chain_y(u) + 0.07, w + side * 0.2, glow, (side,))
    for u in (45, 311):
        y = chain_y(u)
        tips = [(u, y + 1.2 * math.sin(a), w + 1.2 * math.cos(a)) for a in np.linspace(-0.35, math.pi + 0.35, 9)]
        for tip in tips:
            rod(p, f, (u, y, w), tip, 0.05, GREY, True)
        for a, b in zip(tips, tips[1:]):
            rod(p, f, a, b, 0.06, GREY, True)


def hanger(p, f, u, side):
    """Ladder of two angles and batten plates."""
    w, top = side * P_PLANE, chain_y(u) - 0.3
    if p.lod:
        rod(p, f, (u, -0.5, w), (u, top, w), 0.3 if p.lod == 1 else 0.45, WHITE, True)
        return
    for du in (-0.22, 0.22):
        rod(p, f, (u + du, -0.6, w), (u + du, top, w), 0.09, WHITE, True)
    for y in np.arange(0.5, top - 0.4, 0.8):
        card(p, f, u - 0.2, u + 0.2, y, y + 0.14, w, WHITE)
    for y in np.arange(1.5, top, 1.6):
        card(p, f, u + 0.18, u + 0.26, y, y + 0.1, w + side * 0.055, LIGHT, (side,))
    p.box(f, u - 0.35, u + 0.35, top - 0.3, top + 0.05, w - 0.17, w + 0.17, WHITE)


def lattice(p, f, u, y0, y1, w0, w1, panels, chord):
    """Flat truss across the bridge: two chords, crossed diagonals and posts."""
    for y in (y0, y1):
        rod(p, f, (u, y, w0), (u, y, w1), chord, WHITE)
    ws = np.linspace(w0, w1, panels + 1)
    for i, (a, b) in enumerate(zip(ws, ws[1:])):
        if p.lod == 0 or i % 2 == 0:
            rod(p, f, (u, y0, a), (u, y1, b), 0.09, WHITE)
        if p.lod == 0 or i % 2 == 1:
            rod(p, f, (u, y1, a), (u, y0, b), 0.09, WHITE)
    if p.lod == 0:
        for a in ws[1:-1]:
            rod(p, f, (u, y0, a), (u, y1, a), 0.08, WHITE)


def pylon(p, f, u):
    for side in (-1, 1):
        w, half = side * P_PLANE, 0.5 if p.lod == 2 else 0.4
        p.box(f, u - 0.6, u + 0.6, -4.0, P_APEX, w - half, w + half, WHITE)
        p.box(f, u - 0.9, u + 0.9, P_APEX - 0.45, P_APEX + 0.5, w - 0.3, w + 0.3, WHITE)  # chain saddle
    if p.lod == 2:
        for y in (13, P_APEX - 0.7):
            rod(p, f, (u, y, -3.7), (u, y, 3.7), 1.1, WHITE)
        return
    lattice(p, f, u, 12, 14, -3.7, 3.7, 5, 0.28)
    lattice(p, f, u, P_APEX - 1.3, P_APEX, -3.7, 3.7, 8, 0.2)
    for side in (-1, 1):
        rod(p, f, (u, 14, side * 3.7), (u, P_APEX - 1.3, -side * 3.7), 0.16, WHITE)
        # Slender stiffening strut in the hanger plane, 20 m each way.
        w = side * P_PLANE
        for y in (5.25, 5.75):
            rod(p, f, (u - 20, y, w), (u + 20, y, w), 0.14, WHITE, True)
        if p.lod:
            continue
        for x in np.arange(u - 19.5, u + 20, 1.0):
            card(p, f, x, x + 0.1, 5.25, 5.75, w, WHITE)
        ladder = w + side * 0.47
        for du in (-0.25, 0.25):
            rod(p, f, (u + du, 0, ladder), (u + du, P_APEX - 1, ladder), 0.05, GREY, True)
        for y in np.arange(0.4, P_APEX - 1, 0.6):
            card(p, f, u - 0.25, u + 0.25, y, y + 0.05, ladder, GREY)


def cage_ladder(p, f, u, side, w, y0, y1):
    """Caged ladder up a pier face; f is the absolute frame."""
    for du in (-0.3, 0.3):
        rod(p, f, (u + du, y0, w), (u + du, y1, w), 0.07, DARK, True)
    for y in np.arange(y0 + 0.3, y1, 0.5):
        card(p, f, u - 0.3, u + 0.3, y, y + 0.05, w, DARK)
    angles = np.linspace(0, math.pi, 5)
    arc = [(u + 0.42 * math.cos(a), w + side * 0.65 * math.sin(a)) for a in angles]
    hoops = np.arange(y0 + 2.2, y1, 1.3)
    for y in hoops:  # flat bands: an outer and an inner face
        for grow, face in ((1.0, 1), (0.96, -1)):
            for a, b in zip(angles, angles[1:]):
                (ua, wa), (ub, wb) = [(u + grow * 0.42 * math.cos(t), w + side * grow * 0.65 * math.sin(t))
                                      for t in (a, b)]
                ring = [f(ua, y, wa), f(ub, y, wb), f(ub, y + 0.07, wb), f(ua, y + 0.07, wa)]
                p.face(ring[::-side * face], DARK)
    if len(hoops) > 1:
        for a in arc[1:-1]:
            rod(p, f, (a[0], hoops[0], a[1]), (a[0], hoops[-1], a[1]), 0.04, DARK, True)


def park_pier(p, f, u):
    """Concrete portal with a shallow arched cap beam; taller, wider columns under the pylons."""
    flat, main = f.flat, u in P_PYLONS
    top = f.deck(u) - P_PIER_DROP
    outer, inner, thick = (4.75, 2.5, 2.0) if main else (4.6, 3.2, 1.6)
    ground = f.ground(u)
    base = min(ground, WATER) - 3.5 if u > 80 else min(f.ground(u, -outer), f.ground(u, outer)) - 3.5
    if ground < 3:  # footing block standing in the river
        long, wide = (6.0, 13.0) if main else (4.0, 11.0)
        water = max(ground, WATER) + 1.5
        slab(p, flat, u - long / 2, u + long / 2, -wide / 2, wide / 2, base, water, CONCRETE)
        base = water - 0.05
    spring = top - (3.6 if main else 2.4)
    arch = [(w, spring + 0.8 * (1 - (w / inner) ** 2)) for w in np.linspace(-inner, inner, (7, 3, 3)[p.lod])]
    ring = [(-outer, base), (-inner, base), *arch, (inner, base), (outer, base),
            (outer, top - 0.45), (-outer, top - 0.45)]
    loft(p, flat, ring, u - thick / 2, u + thick / 2, CONCRETE)
    slab(p, flat, u - thick / 2 - 0.15, u + thick / 2 + 0.15, -outer - 0.15, outer + 0.15,
         top - 0.47, top, CONCRETE)
    if p.lod == 2:
        slab(p, flat, u - 0.4, u + 0.4, -P_WEB - 0.3, P_WEB + 0.3, top - 0.02, f.deck(u) - 2.72, DARK)
        return
    for w in (-P_WEB, P_WEB):
        slab(p, flat, u - 0.5, u + 0.5, w - 0.35, w + 0.35, top - 0.02, f.deck(u) - 2.72, DARK)
    if p.lod or not main:
        return
    ledge, reach, long = top - 0.56, outer + 0.9, thick / 2 + 0.9
    slab(p, flat, u - long, u + long, -reach, reach, ledge - 0.1, ledge, GREY)
    corners = [f.plan(u + du, w) for du, w in
               ((0.05 - long, 0.05 - reach), (long - 0.05, 0.05 - reach),
                (long - 0.05, reach - 0.05), (0.05 - long, reach - 0.05))]
    railing(p, corners, ledge, 1.0, 1.4, DARK, closed=True)
    for side in (-1, 1):
        cage_ladder(p, flat, u, side, side * (outer + 0.35), max(ground, WATER) + 0.3, ledge + 1.1)
        for end in (-1, 1):
            x = u + end * (thick / 2 + 0.3)
            slab(p, flat, x - 0.25, x + 0.25, side * 3.0 - 0.2, side * 3.0 + 0.2, top - 0.95, top - 0.7, DARK)
            plate(p, flat, [(x - 0.2, top - 0.96, side * 3.0 - 0.15), (x + 0.2, top - 0.96, side * 3.0 - 0.15),
                            (x + 0.2, top - 0.96, side * 3.0 + 0.15), (x - 0.2, top - 0.96, side * 3.0 + 0.15)],
                  LIGHT, up=False)


def islet(p, f, u):
    """Rubble heap with willow scrub round a footing in the river."""
    x, z = f.plan(u)
    water = max(f.ground(u), WATER)
    p.lathe(x, z, [(0, water - 1.0), (9.0, water - 1.0), (6.5, water + 0.5), (0, water + 0.8)], 11,
            "landmark_concrete_dark", False)
    for du, w, r in ((-4.6, 1.5, 1.7), (-5.2, -2.8, 1.2), (4.8, -4.0, 2.0), (4.4, 3.4, 1.4)):
        bx, bz = f.plan(u + du, w)
        p.lathe(bx, bz, [(r, water + 0.3), (r * 0.9, water + r), (0, water + r * 1.5)], 7,
                "landmark_spruce", False)


def park_girders(p, f):
    section = [(-0.25, -0.33), (0.25, -0.33), (0.25, -0.43), (0.03, -0.43), (0.03, -2.67), (0.25, -2.67),
               (0.25, -2.75), (-0.25, -2.75), (-0.25, -2.67), (-0.03, -2.67), (-0.03, -0.43), (-0.25, -0.43)]
    if p.lod:
        section = [(-0.2, -0.33), (0.2, -0.33), (0.2, -2.75), (-0.2, -2.75)]
    for side in (-1, 1):
        loft(p, f, [(side * P_WEB + w, y) for w, y in section], 10, P_DECK_END, GREY)
        if p.lod == 0:
            w0, w1 = sorted((side * (P_WEB + 0.02), side * (P_WEB + 0.22)))
            for u in np.arange(11.25, P_DECK_END, 2.5):
                p.box(f, u - 0.04, u + 0.04, -2.68, -0.42, w0, w1, GREY, "tu" + ("b" if side > 0 else "f"))
    if p.lod:
        return
    for u in np.arange(12.5, P_DECK_END, 5):
        p.box(f, u - 0.09, u + 0.09, -1.35, -0.34, 0.02 - P_WEB, P_WEB - 0.02, GREY, "tfb")
        end = min(u + 5, P_DECK_END)
        for side in (-1, 1):
            rod(p, f, (u, -2.62, -side * P_WEB), (end, -2.62, side * P_WEB), 0.14, GREY, True)


def park_deck(p, f):
    slab(p, f, 0, P_DECK_END, -P_HALF, P_HALF, -0.35, -0.025, CONCRETE, top=FOOT)

    def ramp(u):
        low = f.ground(u) - 1.5 - f.deck(u)
        return [(-P_HALF, low), (P_HALF, low), (P_HALF, -0.025, FOOT), (-P_HALF, -0.025)]

    loft(p, f, ramp, P_DECK_END, P_END, CONCRETE, step=(4, 8, 16)[p.lod])
    strip(p, f, 0, P_END, -1.75, 1.75, 0.0, RED)
    if p.lod:
        return
    for w in (-1.75, 1.75):
        strip(p, f, 0, P_END, w - 0.07, w + 0.07, 0.02, "landmark_marking")
    dashes(p, f, 0, P_END, 0, mark=1.0, gap=1.5, width=0.12, y=0.022)
    for side in (-1, 1):
        slab(p, f, 0, P_END, side * P_RAIL - 0.14, side * P_RAIL + 0.14, -0.03, 0.08, CONCRETE)
    for u in (10, 88, 268, 328, P_DECK_END):
        plate(p, f, [(u - 0.18, 0.03, -3.4), (u + 0.18, 0.03, -3.4), (u + 0.18, 0.03, 3.4),
                     (u - 0.18, 0.03, 3.4)], DARK)


def park_rail(p, f, side, u0, u1):
    """Red cast-iron railing with dense uprights and gilded post tops."""
    w = side * P_RAIL
    if p.lod == 1:
        rail(p, f, u0, u1, w, mat=RED, size=0.16)
        return
    if p.lod == 2:
        slab(p, f, u0, u1, w - 0.06, w + 0.06, 0.2, 1.1, RED)
        return
    for y0, y1, t in ((1.03, 1.14, 0.07), (0.84, 0.89, 0.025), (0.1, 0.3, 0.035)):
        slab(p, f, u0, u1, w - t, w + t, y0, y1, RED)
    for i, u in enumerate(f.cuts(u0, u1, 0, 2.5)):
        rod(p, f, (u, -0.02, w), (u, 1.22, w), 0.1, RED, True)
        if i % 2 == 0:
            rod(p, f, (u, 1.22, w), (u, 1.34, w), 0.15, GOLD, True)
    for u in np.arange(u0 + 0.14, u1 - 0.05, 0.33):
        card(p, f, u, u + 0.06, 0.29, 1.04, w, RED)


def park_lamp(p, f, u, side):
    """Red post with gilded collars and three lanterns."""
    w = side * 3.85
    if p.lod:
        rod(p, f, (u, 0, w), (u, 5, w), 0.22, RED, True)
        lantern(p, f, u, 5.2, w, 0.45, RED)
        return
    x, z = f.plan(u, w)
    y = f.deck(u)
    p.lathe(x, z, [(0.3, y - 0.05), (0.3, y + 0.2), (0.16, y + 0.5), (0.05, y + 0.5)], 6, GOLD, False)
    p.lathe(x, z, [(0.11, y + 0.45), (0.08, y + 5.3), (0, y + 5.4)], 6, RED)
    p.lathe(x, z, [(0.07, y + 2.85), (0.19, y + 3.0), (0.07, y + 3.2)], 6, GOLD)
    lantern(p, f, u, 5.65, w, 0.34, RED)
    for du in (-0.7, 0.7):
        rod(p, f, (u, 4.5, w), (u + du, 5.1, w), 0.07, RED)
        lantern(p, f, u + du, 4.95, w, 0.34, RED)


def park_landing(p, f):
    """Round paved terrace with embroidery tiles and two curved granite benches at the city end."""
    y = f.deck(3) - 0.06
    x, z = f.plan(3)
    p.lathe(x, z, [(0, y - 5.0), (8.0, y - 5.0), (8.0, y), (0, y)], 24 if p.lod == 0 else 12, CONCRETE, False)
    if p.lod:
        return
    flat = f.flat
    for i in range(-8, 9):
        for j in range(-8, 9):
            u, w = 3 + i * 0.85, j * 0.85
            if (i + j) % 2 == 0 and math.hypot(u - 3, w) < 7.5 and abs(w) > 4.4:
                plate(p, flat, [(u - 0.45, y + 0.02, w), (u, y + 0.02, w + 0.45),
                                (u + 0.45, y + 0.02, w), (u, y + 0.02, w - 0.45)], RED if j % 4 else GREY)
    for side in (-1, 1):
        points = [f.plan(3 + 6.8 * math.cos(a), side * 6.8 * math.sin(a)) for a in np.linspace(0.85, 2.3, 8)]
        for a, b in zip(points, points[1:]):
            frame = Frame(a, b, y)
            out = 1 if (frame.w[0] * (a[0] - x) + frame.w[1] * (a[1] - z)) > 0 else -1
            p.box(frame, 0, frame.length, 0, 0.45, -0.3, 0.3, "landmark_granite", "u")
            p.box(frame, 0, frame.length, 0.45, 1.0, *sorted((out * 0.15, out * 0.34)), "landmark_granite")
        w = side * 3.9
        rod(p, f, (10, 0, w), (10, 2.4, w), 0.08, STEEL, True)
        for face in (-1, 1):
            ring = [f(10 + face * 0.05, 2.6 + 0.35 * math.sin(a), w + 0.35 * math.cos(a))
                    for a in np.linspace(0, 2 * math.pi, 10, endpoint=False)]
            p.face(ring[::-face], "landmark_signage_blue")


def park_signs(p, f):
    """Blue name strip, navigation panels and the red diamonds at midspan."""
    card(p, f, 70, 84, -2.45, -1.9, P_HALF - 0.02, "landmark_signage_blue")
    for i, u in enumerate(np.arange(150, 214, 1.6)):
        card(p, f, u, u + 1.35, -2.2, -0.9, -P_HALF + 0.02, "landmark_signage_blue" if i % 2 else WHITE)
    for side in (-1, 1):  # diamonds: red plate with a white centre, red again at the back
        for size, w, face, mat in ((0.9, 0.02, side, RED), (0.45, 0.05, side, "landmark_marking"),
                                   (0.9, -0.01, -side, RED)):
            ring = [f(178 + a * size, -2.35 + b * size, side * (P_HALF + w))
                    for a, b in ((-1, 0), (0, -1), (1, 0), (0, 1))]
            p.face(ring[::face], mat)


def park_stairs(p, f):
    y0 = f.deck(P_STAIRS)
    for w1 in (22.0, -15.0):
        y1 = f.ground(P_STAIRS, w1)
        w0 = math.copysign(P_HALF - 0.1, w1)
        flight(p, f, P_STAIRS, 4.0, (w0, y0), (w1, y1), CONCRETE)
        mid = (w0 + w1) / 2
        slab(p, f.flat, P_STAIRS - 0.4, P_STAIRS + 0.4, mid - 0.4, mid + 0.4,
             f.ground(P_STAIRS, mid) - 3.5, (y0 + y1) / 2 - 0.3, CONCRETE)


def park_abutments(p, f):
    low = min(f.ground(u) for u in (0, 5, 10)) - 3.5
    across(p, f.flat, [(-0.5, low), (10, low), (10, f.deck(10) - 0.3), (-0.5, f.deck(0) - 0.3)],
           -4.2, 4.2, CONCRETE)
    low = f.ground(P_DECK_END) - 3.5
    across(p, f.flat, [(434.5, low), (437, low), (437, f.deck(437) - 2.72), (434.5, f.deck(434.5) - 2.72)],
           -4.6, 4.6, CONCRETE)


def parkovyi(lod):
    f, p = AXES["parkovyi"], Part("parkovyi", lod)
    park_deck(p, f)
    park_girders(p, f)
    park_abutments(p, f)
    park_landing(p, f)
    park_stairs(p, f)
    for u in P_PIERS:
        park_pier(p, f, u)
    if lod < 2:
        for u in (268, 328):
            islet(p, f, u)
    for u in P_PYLONS:
        pylon(p, f, u)
    for side in (-1, 1):
        w = side * P_PLANE
        chain(p, f, w, (3, 8, 20)[lod], *((0.3, 0.8), (0.35, 0.85), (0.6, 1.0))[lod])
        for u in P_HANGERS[:: 2 if lod == 2 else 1]:
            hanger(p, f, u, side)
        for u in (28, 328):  # anchor shoes on the girder
            p.box(f, u - 1.3, u + 1.3, -0.6, 0.75, *sorted((side * 3.75, side * 4.3)), WHITE)
        park_rail(p, f, side, 0.5, P_STAIRS - 2.3)
        park_rail(p, f, side, P_STAIRS + 2.3, P_END)
        if lod == 2:
            continue
        for u in (8, 25, 340, 358, 376, 394, 412, 448):
            park_lamp(p, f, u, side)
        if lod:
            continue
        chain_trim(p, f, side)
        for u in P_HANGERS[1::2]:
            if chain_y(u) > 5:
                rod(p, f, (u, 4.15, w), (u, 4.15, w - side * 0.6), 0.05, DARK, True)
                lantern(p, f, u, 3.95, w - side * 0.6, 0.27, RED)
    if lod < 2:
        park_signs(p, f)
    return p


def parkovyi_collider():
    f, p = AXES["parkovyi"], Part("parkovyi_collider", 2)
    slab(p, f, 0, P_DECK_END, -P_HALF, P_HALF, -2.75, 0, CONCRETE, step=7)

    def ramp(u):
        low = f.ground(u) - 1.5 - f.deck(u)
        return [(-P_HALF, low), (P_HALF, low), (P_HALF, 0), (-P_HALF, 0)]

    loft(p, f, ramp, P_DECK_END, P_END, CONCRETE, step=8)
    park_abutments(p, f)
    park_landing(p, f)
    park_stairs(p, f)
    for u in P_PIERS:
        park_pier(p, f, u)
    for side in (-1, 1):
        w = side * P_PLANE
        chain(p, f, w, 7)
        for u in P_PYLONS:
            p.box(f, u - 0.6, u + 0.6, -4.0, P_APEX + 0.4, w - 0.4, w + 0.4, WHITE)
            slab(p, f, u - 20, u + 20, w - 0.1, w + 0.1, 5.2, 5.8, WHITE)
    for u in P_PYLONS:
        for y0, y1 in ((11.9, 14.1), (P_APEX - 1.4, P_APEX + 0.1)):
            p.box(f, u - 0.15, u + 0.15, y0, y1, -3.65, 3.65, WHITE)
    return p


# ---------------------------------------------------------------- glass bridge

LANE, GIRDER = "landmark_paint_glass_lane", "landmark_paint_glass_girder"
PANE, FASCIA = "landmark_glass_blue", "landmark_roof"
G_END = 220  # past the mapped end, where the terrain climbs back to deck height
G_CENTRE = 0.4  # deck centre, right of the mapped path
G_PIERS = ((62, 1), (142, -1))  # (station, side of its viewing platform)
G_PLATFORMS = ((52, 76, 1), (117, 156, -1), (126, 157, 1), (186, 209.5, 1))
# (station, offset) of both deck edges, from the mapped outline.
G_NORTH = ((0, -4.0), (2.3, -6.1), (8.9, -2.6), (65, -2.6), (78, -4.0), (80, -2.6), (117, -2.6),
           (141, -7.6), (145, -7.4), (156.5, -2.6), (210, -2.6))
G_SOUTH = ((0, 4.6), (8.9, 3.4), (51, 3.4), (63, 8.2), (76, 3.5), (125, 3.5), (127, 5.4), (137, 5.5),
           (144, 6.0), (159, 3.5), (184, 3.5), (186, 4.8), (204.4, 9.6), (208, 9.6), (218, 3.6), (220, 3.6))


def glass_axis():
    line = way("glass", "660559170")
    # The first mapped node is a 4 m stub that would kink the spline.
    # The world has a terrace roof at y 67 under the east end: stay level above it.
    return Axis("glass", [line[0], *line[2:]], [(0, 74.5), (182, 67.35), (G_END, 67.3)])


def glass_edge(side, u):
    """Offset of a deck edge; platforms swell along S curves between the mapped corners."""
    keys = G_SOUTH if side > 0 else G_NORTH
    i = min(max(np.searchsorted([k[0] for k in keys], u, "right") - 1, 0), len(keys) - 2)
    (a, wa), (b, wb) = keys[i], keys[i + 1]
    t = min(max((u - a) / (b - a), 0), 1)
    return wa + (wb - wa) * t * t * (3 - 2 * t)


def glass_walk(p, f, low, top, step, mat):
    loft(p, f, lambda u: [(glass_edge(-1, u), low), (glass_edge(1, u), low),
                          (glass_edge(1, u), top, STONE if mat == GIRDER else mat), (glass_edge(-1, u), top)],
         0, G_END, mat, step=step)


def glass_box(p, f, low, top, step):
    """Trapezoidal steel box girder, shallower where it lands on the east abutment."""
    def ring(u):
        under = low + 1.1 * min(1.0, max(0.0, (u - 180) / 30))
        return [(G_CENTRE - 1.5, under), (G_CENTRE + 1.5, under), (G_CENTRE + 2.3, top), (G_CENTRE - 2.3, top)]

    loft(p, f, ring, 0, G_END, GIRDER, step=step)


def glass_deck(p, f):
    step = (2, 4, 10)[p.lod]
    glass_walk(p, f, -0.28, -0.025, step, GIRDER)
    strip(p, f, 0, G_END, G_CENTRE - 1.2, G_CENTRE + 1.2, 0.0, LANE, step=step)
    glass_box(p, f, -2.25, -0.27, step)
    for side in (-1, 1):
        def fascia(u, side=side):
            e = glass_edge(side, u)
            return [(e - side * 0.08, -0.62), (e + side * 0.03, -0.62), (e + side * 0.03, 0.04),
                    (e - side * 0.08, 0.04)]

        loft(p, f, fascia, 0, G_END, FASCIA, step=step)
        if p.lod:
            continue

        def kerb(u, side=side):
            e = glass_edge(side, u) - side * 0.55
            return [(e - 0.1, -0.04), (e + 0.1, -0.04), (e + 0.1, 0.07), (e - 0.1, 0.07)]

        loft(p, f, kerb, 0, G_END, CONCRETE, step=step)
    for u0, u1, side in G_PLATFORMS:
        def soffit(u, side=side):
            e, inner = glass_edge(side, u) - side * 0.04, G_CENTRE + side * 1.9
            return [(inner, -0.6), (e, -0.6), (e, -0.5), (inner, -0.5)]

        loft(p, f, soffit, u0, u1, FASCIA, step=step)
    if p.lod:
        return
    for u in np.arange(2.0, G_END - 1, 3.0):
        for side in (-1, 1):
            if any(a <= u <= b and side == s for a, b, s in G_PLATFORMS):
                continue
            tip = glass_edge(side, u) - side * 0.1
            loft(p, f, [(G_CENTRE + side * 1.75, -1.55), (tip, -0.52), (tip, -0.27),
                        (G_CENTRE + side * 2.2, -0.27)], u - 0.05, u + 0.05, GIRDER)


def glass_panels(p, f):
    """Glass floor panels with rounded corners and black gaskets along the platform edges."""
    half_u, half_w, cut = 0.95, 0.75, 0.3
    shape = [(-half_u + cut, -half_w), (half_u - cut, -half_w), (half_u, -half_w + cut), (half_u, half_w - cut),
             (half_u - cut, half_w), (-half_u + cut, half_w), (-half_u, half_w - cut), (-half_u, -half_w + cut)]
    for u0, u1, side in G_PLATFORMS:
        for u in np.arange(u0 + 2.5, u1 - 1.5, 2.35):
            edge = glass_edge(side, u)
            if abs(edge - G_CENTRE) < 4.3:
                continue
            slope = (glass_edge(side, u + 0.6) - glass_edge(side, u - 0.6)) / 1.2
            size = math.hypot(1, slope)
            w = edge - side * 1.45

            def ring(y, grow):
                return [(u + (a - b * slope) / size * grow, y, w + (a * slope + b) / size * grow) for a, b in shape]

            plate(p, f, ring(0.012, 1.14), "landmark_screen")
            plate(p, f, ring(0.03, 1.0), "landmark_glass_dark")
            plate(p, f, ring(-0.615, 1.0), PANE, up=False)


def glass_rail(p, f, side):
    """Bent stainless posts leaning in, round handrail, cables and framed glass outboard."""
    foot = lambda u: glass_edge(side, u) - side * 0.16
    head = lambda u: foot(u) - side * 0.28
    lean = lambda u, y: foot(u) + (head(u) - foot(u)) * max(y - 0.45, 0) / 0.73
    us = f.cuts(0.2, G_END - 0.2, 0, 1.8 if p.lod == 0 else 4.0)
    for a, b in zip(us, us[1:]):
        p.beam(f(a, 1.2, head(a)), f(b, 1.2, head(b)), 0.11 if p.lod == 0 else 0.16, STEEL, 4)
    for u in us[:: 1 if p.lod == 0 else 2]:
        rod(p, f, (u, -0.3, foot(u)), (u, 0.47, foot(u)), 0.08, STEEL, True)
        rod(p, f, (u, 0.43, foot(u)), (u, 1.2, head(u)), 0.08, STEEL, True)

    def ribbon(a, b, y, high, w, mat, shift=0.0):
        for face in (-1, 1):
            at, bt = w(a) + shift + face * 0.006, w(b) + shift + face * 0.006
            ring = [f(a, y, at), f(b, y, bt), f(b, y + high, bt), f(a, y + high, at)]
            p.face(ring[::face], mat)

    for a, b in zip(us, us[1:]):
        if p.lod:
            ribbon(a, b, 0.05, 0.22, foot, PANE, side * 0.09)
            continue
        plate(p, f, [(a, 1.13, head(a) - 0.04), (b, 1.13, head(b) - 0.04), (b, 1.13, head(b) + 0.04),
                     (a, 1.13, head(a) + 0.04)], LIGHT, up=False)
        for i in range(7):
            y = 0.14 + i * 0.135
            ribbon(a, b, y, 0.014, lambda u: lean(u, y), STEEL)
        pane = lambda u: foot(u) + side * 0.1
        mid = (a + b) / 2
        for y, high in ((-0.04, 0.09), (1.0, 0.03)):
            ribbon(a + 0.03, b - 0.03, y, high, pane, PANE)
        for u in (a + 0.03, b - 0.06):
            ribbon(u, u + 0.03, 0.05, 0.95, pane, PANE)
            for y in (0.16, 0.86):
                ribbon(u + (0.06 if u < mid else -0.09), u + (0.13 if u < mid else -0.02), y, 0.07, pane, STEEL)


def glass_pier(p, f, u):
    """Two slender columns on a plinth, clad in faceted mirror steel."""
    flat, c = f.flat, G_CENTRE
    soffit = f.deck(u) - 2.25
    ground = min(f.ground(u, c + w) for w in (-2.4, 0, 2.4))
    plinth = f.ground(u) + 3.5
    slab(p, flat, u - 1.1, u + 1.1, c - 2.4, c + 2.4, ground - 3.5, plinth, STONE)
    for side in (-1, 1):
        slab(p, flat, u - 0.5, u + 0.5, *sorted((c + side * 0.75, c + side * 1.95)), plinth - 0.05,
             soffit + 0.2, WHITE)
    if p.lod == 2:
        slab(p, flat, u - 0.3, u + 0.3, c - 0.8, c + 0.8, plinth - 0.05, soffit + 0.2, "landmark_glass_dark")
        return
    mirrors = ("landmark_glass_dark", "landmark_glass_dark", PANE, "landmark_glass_dark", STEEL,
               "landmark_glass_dark", "landmark_glass_green")
    rows = max(2, round((soffit - plinth) / (2.2 if p.lod == 0 else 5)))
    ys = np.linspace(plinth, soffit, rows + 1)
    ws = (c - 0.76, c, c + 0.76)
    for face in (-1, 1):
        for i in range(2):
            for j in range(rows):
                def at(a, b, face=face):
                    return (u + face * (0.3 + 0.17 * ((a * 5 + b * 3 + face) % 4) / 3), ys[b], ws[a])

                ring = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
                if face > 0:
                    ring = ring[::-1]
                p.face([flat(*q) for q in ring], mirrors[(i * 3 + j * 2 + face) % len(mirrors)])


def glass_supports(p, f):
    for u, side in G_PIERS:
        glass_pier(p, f, u)
        if p.lod < 2:  # tie rods from the platform to the ground
            for du in (-7, 7):
                top = f(u + du, -0.55, glass_edge(side, u + du) - side * 0.5)
                low = f.flat(u + du * 0.2, f.ground(u + du * 0.2, side * 3.2) - 0.3, side * 3.2)
                cable(p, low, top, 0.1, STEEL)
    flat = f.flat
    for u0, u1, mat in ((-1.0, 3.5, CONCRETE), (204.0, G_END + 0.6, STONE)):
        low = min(f.ground(u0), f.ground(u1)) - 3.5
        across(p, flat, [(u0, low), (u1, low), (u1, f.deck(u1) - 0.3), (u0, f.deck(u0) - 0.3)],
               G_CENTRE - 2.5, G_CENTRE + 2.9, mat)
    # Granite stair beside the east abutment.
    foot = (-13.0, f.ground(202, -13.0))
    flight(p, f, 202, 2.4, (G_CENTRE - 2.6, f.deck(202) - 0.05), foot, "landmark_granite")


def glass_furniture(p, f):
    """Angular white benches on the platforms and a few leaning lamp masts."""
    for u, w in ((57, 5.2), (68, 5.2), (135, -4.4), (148, -4.4)):
        loft(p, f, [(w - 0.45, -0.03), (w + 0.45, -0.03), (w + 0.3, 0.45), (w - 0.3, 0.45)],
             u - 1.0, u + 1.0, WHITE)
    for u, side in ((24, 1), (61, -1), (100, 1), (141, 1), (181, -1)):
        w = glass_edge(side, u) - side * 0.8
        rod(p, f, (u, -0.02, w), (u + 0.5, 4.2, w - side * 0.2), 0.12, GREY, True)
        rod(p, f, (u + 0.5, 4.2, w - side * 0.2), (u + 0.6, 4.7, w - side * 1.0), 0.09, GREY, True)
        rod(p, f, (u + 0.6, 4.7, w - side * 0.9), (u + 0.62, 4.72, w - side * 1.35), 0.16, LIGHT, True)


def glass(lod):
    f, p = AXES["glass"], Part("glass", lod)
    glass_deck(p, f)
    glass_supports(p, f)
    if lod < 2:
        for side in (-1, 1):
            glass_rail(p, f, side)
        glass_furniture(p, f)
    if lod == 0:
        glass_panels(p, f)
    return p


def glass_collider():
    f, p = AXES["glass"], Part("glass_collider", 2)
    glass_walk(p, f, -0.6, 0.0, 4, CONCRETE)
    glass_box(p, f, -2.25, -0.55, 6)
    glass_supports(p, f)
    return p


# ---------------------------------------------------------------- Venetian bridge

PALE, FACING = "landmark_paint_venetian", "landmark_paint_venetian_slab"
V_HALF = 5.5  # 7 m carriageway and two footways
V_RIB = 3.3
V_ENDS = (-40, 230)  # embankment ramps reach the ground
V_CROWN = WATER + 14.6  # deck top at midspan: 14 m on side_2014, plus what clears the west bank
V_LEDGE = WATER + 4.0  # flat top of the skewbacks
V_SPRING = (44, 116)
V_APPROACH = (7, 14.4, 21.8, 29.2, 36.6, 123.4, 130.8, 138.2, 145.6, 153)
V_ONARCH = (51.4, 58.8, 66.2, 73.6, 86.4, 93.8, 101.2, 108.6)
V_STAIRS = (-3, 163)


def venetian_axis():
    outline = SURVEY["venetian"]["lines"]["995913744"]
    ends = [tuple(np.mean(outline[2:4], axis=0)), tuple(np.mean(outline[:2], axis=0))]
    camber = [(u, V_CROWN - 3 * ((u - 80) / 80) ** 2) for u in range(0, 161, 10)]
    return Axis("venetian", ends, [(V_ENDS[0], 9.35), *camber, (V_ENDS[1], 6.4)], soften=8)


def rib_top(u):
    """Absolute extrados of the parabolic ribs: springing just above water, crown under the deck."""
    return V_CROWN - 0.9 - 11.1 * ((u - 80) / 36) ** 2


def rib_depth(u):
    return 1.3 + 1.3 * ((u - 80) / 36) ** 2


def ven_ribs(p, f, step, wide=1.2):
    for w in (-V_RIB, V_RIB):
        w0, w1 = w - wide / 2, w + wide / 2
        loft(p, f.flat, lambda u: [(w0, rib_top(u) - rib_depth(u)), (w1, rib_top(u) - rib_depth(u)),
                                   (w1, rib_top(u)), (w0, rib_top(u))], 44, 116, PALE, step=step)
        # At the crown the rib runs into the deck beams.
        loft(p, f.flat, lambda u: [(w0 + 0.02, rib_top(u) - 0.1), (w1 - 0.02, rib_top(u) - 0.1),
                                   (w1 - 0.02, f.deck(u) - 0.9), (w0 + 0.02, f.deck(u) - 0.9)],
             72, 88, PALE, step=step)


def ven_bents(p, f):
    flat, wide = f.flat, (0.8, 0.8, 1.0)[p.lod]
    for u in (*V_APPROACH, *V_SPRING, *V_ONARCH):
        top = f.deck(u) - 1.4
        if u in V_ONARCH:
            foot = rib_top(u) - 0.2
        else:
            foot = V_LEDGE - 0.1 if u in V_SPRING else f.ground(u) - 3.5
        for side in (-1, 1):
            w = side * V_RIB
            slab(p, flat, u - 0.43, u + 0.43, w - wide / 2, w + wide / 2, foot, top, PALE)
            if p.lod == 0 and top - foot > 2:
                card(p, flat, u - 0.04, u + 0.04, max(foot, f.ground(u)) + 0.5, top - 0.3,
                     w + side * (wide / 2 + 0.02), "landmark_emissive_green", (side,))
        slab(p, flat, u - 0.4, u + 0.4, -4.2, 4.2, top - 0.02, f.deck(u) - 0.9, PALE)
        if p.lod == 0:
            for side in (-1, 1):
                x, w = u + 0.52, side * (V_RIB + 0.1)
                slab(p, flat, u + 0.41, x, w - 0.15, w + 0.15, top - 0.3, top - 0.1, "landmark_emissive_green")
        if p.lod < 2 and (u in V_ONARCH or u in V_SPRING):
            low, depth = rib_top(u) - rib_depth(u), rib_depth(u)
            slab(p, flat, u - 0.25, u + 0.25, -V_RIB, V_RIB, low + 0.2 * depth, low + 0.7 * depth, PALE)


def ven_skewbacks(p, f):
    for u, toward in zip(V_SPRING, (1, -1)):
        low = f.ground(u) - 3.5
        outline = [(u - toward * 1.5, low), (u + toward * 4.0, low), (u + toward * 4.0, V_LEDGE - 3.5),
                   (u + toward * 1.0, V_LEDGE), (u - toward * 6.5, V_LEDGE), (u - toward * 1.5, WATER - 0.1)]
        across(p, f.flat, outline, -5.5, 5.5, PALE)
        if p.lod == 0:
            ends = (u - toward * 6.4, u + toward * 0.9)
            for w in (-5.35, 5.35):
                railing(p, [f.plan(ends[0], w), f.plan(ends[1], w)], V_LEDGE, 1.0, 1.5, STEEL)


def ven_embankment(p, f, step):
    """Earth ramps to the ground: slab facing near the river, grass further out."""
    def ring(u):
        height = max(f.deck(u) - f.ground(u), 0.4)
        toe = 6.0 + 1.5 * (height + 1.5)
        return [(-toe, -height - 1.5), (toe, -height - 1.5), (5.8, -0.36), (-5.8, -0.36)]

    for u0, u1, mat in ((V_ENDS[0], 0, FACING), (160, 205, FACING), (205, V_ENDS[1], "landmark_lawn")):
        loft(p, f, ring, u0, u1, mat, step=step)
    # Sloping apron under the end spans.
    for u, toward in ((0, 1), (160, -1)):
        height = f.deck(u) - f.ground(u)
        low = f.ground(u) - 2.0
        across(p, f.flat, [(u - toward * 0.5, low), (u + toward * 1.3 * height, low),
                           (u - toward * 0.5, f.deck(u) - 1.6)], -7.0, 7.0, FACING)
    if p.lod:
        return
    for u0, u1 in ((V_ENDS[0], -2), (164, 205)):
        for a, b in zip(np.arange(u0, u1, 4.0), np.arange(u0 + 4, u1 + 4, 4.0)):
            for t in (0.35, 0.68):
                for side in (-1, 1):
                    quad = []
                    for u, s in ((a, t), (min(b, u1), t), (min(b, u1), t + 0.012), (a, t + 0.012)):
                        toe, top = ring(u)[1], ring(u)[2]
                        quad.append((u, top[1] + (toe[1] - top[1]) * s + 0.03, side * (top[0] + (toe[0] - top[0]) * s)))
                    plate(p, f, quad, GREY)
    for u in (*range(V_ENDS[0] + 4, -2, 4), *range(166, 204, 4)):
        points = ring(u)
        for side in (-1, 1):
            toe, top = points[1], points[2]
            plate(p, f, [(u, top[1] + 0.03, side * top[0]), (u + 0.1, top[1] + 0.03, side * top[0]),
                         (u + 0.1, toe[1] + 0.03, side * toe[0]), (u, toe[1] + 0.03, side * toe[0])], GREY)


def ven_deck(p, f):
    a, b = V_ENDS
    slab(p, f, a, b, -V_HALF, V_HALF, -0.38, 0, PALE)
    for side in (-1, 1):
        if p.lod < 2:
            slab(p, f, a, b, *sorted((side * 3.5, side * (V_HALF - 0.05))), -0.02, 0.18, CONCRETE)
        slab(p, f, 0, 160, *sorted((side * (V_HALF - 0.15), side * (V_HALF + 0.05))), -0.6, 0.24, PALE)
    strip(p, f, a, b, -3.5, 3.5, 0.02, ASPHALT)
    for w in (-V_RIB, V_RIB) if p.lod else (-V_RIB, -1.1, 1.1, V_RIB):
        slab(p, f, 0, 160, w - 0.22, w + 0.22, -1.0, -0.36, "landmark_concrete_dark")
    if p.lod:
        return
    dashes(p, f, a, b, 0, mark=3, gap=6, y=0.04)
    for side in (-1, 1):
        slab(p, f, 0, 160, *sorted((side * 4.3, side * 4.5)), -1.25, -1.05, "landmark_steel_grey")
    for u in np.arange(1.25, 160, 2.5):
        for side in (-1, 1):
            loft(p, f, [(side * 3.5, -0.85), (side * (V_HALF - 0.15), -0.55), (side * (V_HALF - 0.15), -0.37),
                        (side * 3.5, -0.37)], u - 0.08, u + 0.08, PALE)
    for side in (-1, 1):
        for a, b in zip(range(44, 116, 4), range(48, 120, 4)):
            w = side * (V_RIB + 0.52)
            ring = [f.flat(a, rib_top(a) - 0.3, w), f.flat(b, rib_top(b) - 0.3, w),
                    f.flat(b, rib_top(b) - 0.24, w), f.flat(a, rib_top(a) - 0.24, w)]
            p.face(ring[::side], "landmark_emissive_green")


def ven_rail(p, f, side):
    """Plain steel upright railing, open where the corner stairs start."""
    w = side * 5.3
    cuts = [V_ENDS[0], *(u + d for u in V_STAIRS for d in (-1.3, 1.3)), V_ENDS[1]]
    for u0, u1 in zip(cuts[::2], cuts[1::2]):
        if p.lod:
            rail(p, f, u0, u1, w, mat=STEEL, y=0.18, size=0.12)
            continue
        for y0, y1 in ((1.23, 1.3), (0.3, 0.34)):
            slab(p, f, u0, u1, w - 0.04, w + 0.04, y0, y1, STEEL)
        for u in f.cuts(u0, u1, 0, 2.5):
            rod(p, f, (u, 0.16, w), (u, 1.3, w), 0.08, STEEL, True)
        u = u0 + 0.2
        while u < u1 - 0.1:
            card(p, f, u, u + 0.05, 0.33, 1.25, w, STEEL)
            u += 0.25 if -4 < u < 164 else 1.0


def ven_lamp(p, f, u, side):
    """Own copy of the kit lamp: that one leaves the head open below LOD0, showing back faces."""
    w, sides = side * 5.15, 6 if p.lod == 0 else 3
    top, arm = f(u, 7.28, w), f(u, 7.68, w - side * 1.3)
    p.beam(f(u, 0.18, w), top, 0.18, STEEL, sides)
    p.beam(top, arm, 0.126, STEEL, sides)
    bar(p, f(u, 7.68, w - side * 0.98), f(u, 7.68, w - side * 1.5), 0.35, 0.14, LIGHT, caps=True)


def ven_stairs(p, f):
    for u in V_STAIRS:
        y0 = f.deck(u) + 0.18
        for side in (-1, 1):
            reach = 5.5 + 1.5 * (y0 - f.ground(u, side * 18))
            foot = f.ground(u, side * reach)
            if y0 - foot > 1:  # elsewhere the bank already reaches the deck
                flight(p, f, u, 2.4, (side * 5.4, y0), (side * reach, foot), STONE)


def venetian(lod):
    f, p = AXES["venetian"], Part("venetian", lod)
    ven_deck(p, f)
    ven_ribs(p, f, (2.4, 4, 9)[lod])
    ven_bents(p, f)
    ven_skewbacks(p, f)
    ven_embankment(p, f, (8, 16, 40)[lod])
    if lod == 2:
        return p
    ven_stairs(p, f)
    for side in (-1, 1):
        ven_rail(p, f, side)
        heads = []
        for u in range(V_ENDS[0] + 10, V_ENDS[1] - 5, 18):
            ven_lamp(p, f, u, side)
            heads.append(f(u, 6.6, side * 5.15))
        if lod == 0 and side > 0:  # overhead wire
            for a, b in zip(heads, heads[1:]):
                cable(p, a, b, 0.03, DARK, sag=0.3, n=4)
    if lod == 0:
        for u, w in ((-18, -5.2), (178, 5.2)):
            rod(p, f, (u, 0.15, w), (u, 3.4, w), 0.12, STEEL, True)
            card(p, f, u - 0.06, u + 0.06, 2.6, 3.4, w - math.copysign(0.9, w), "landmark_signage_blue")
            rod(p, f, (u, 3.0, w), (u, 3.0, w - math.copysign(1.0, w)), 0.06, STEEL, True)
    return p


def venetian_collider():
    f, p = AXES["venetian"], Part("venetian_collider", 2)
    road = [(-V_HALF, -0.6), (V_HALF, -0.6), (V_HALF, 0.18), (3.5, 0.18), (3.5, 0), (-3.5, 0),
            (-3.5, 0.18), (-V_HALF, 0.18)]
    loft(p, f, road, *V_ENDS, PALE, step=10)
    ven_ribs(p, f, 7)
    ven_bents(p, f)
    ven_skewbacks(p, f)
    ven_embankment(p, f, 14)
    ven_stairs(p, f)
    return p


AXES = {
    "parkovyi": parkovyi_axis(),
    "glass": glass_axis(),
    "venetian": venetian_axis(),
}
MODELS = {
    "parkovyi": (parkovyi, parkovyi_collider),
    "glass": (glass, glass_collider),
    "venetian": (venetian, venetian_collider),
}


def check():
    """Deck ends sit on the terrain and the chains reach the deck."""
    for name, a, b in (("parkovyi", 0, P_END), ("glass", 0, G_END), ("venetian", *V_ENDS)):
        f = AXES[name]
        for u in (a, b):
            gap = f.deck(u) - f.ground(u)
            assert -0.2 < gap < 0.8, (name, u, gap)
    assert abs(chain_y(28) - 0.3) < 1e-6 and abs(chain_y(178) - 3) < 1e-6
    assert all(abs(chain_y(u) - P_APEX) < 1e-6 for u in (*P_PYLONS, 87.999999999, 268.000000001))


if __name__ == "__main__":
    check()
