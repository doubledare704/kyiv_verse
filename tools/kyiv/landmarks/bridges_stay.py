"""The Northern (Pivnichnyi, 1976), Southern (Pivdennyi, 1990) and Harbour (Havanskyi, 2007-10) bridges.

Plan lines are the mapped OpenStreetMap ways. Heights and sections marked "photo" are estimates from
Wikimedia Commons pictures; the game river is at y = WATER, so "d" below is metres above it.
"""

import math

import numpy as np

from bridge_kit import WATER, Axis, bar, block, column, dashes, lamp, loft, middle, rail, slab, strip, way
from kit import PALETTE, Part

PALETTE.update(
    landmark_paint_pivnichnyi_concrete="8a857b", landmark_paint_pivnichnyi_girder="5e4a3e",
    landmark_paint_pivdennyi_concrete="c4beb0", landmark_paint_pivdennyi_girder="6f7470",
    landmark_paint_havanskyi_yellow="e0bb2c", landmark_paint_havanskyi_blue="2b5fae",
)

ASPHALT, PAVING, MARK = "landmark_asphalt", "landmark_paving", "landmark_marking"
CONCRETE, SHADE, BALLAST = "landmark_concrete", "landmark_concrete_dark", "landmark_ballast"
METAL, DARK, WHITE, GREY = "landmark_metal", "landmark_metal_dark", "landmark_steel_white", "landmark_steel_grey"
# Signage glows at night, so painted metal uses the muted blue glass and gold slots instead.
SIGN, TEAL, LIGHT, GLASS = "landmark_signage_blue", "landmark_glass_blue", "landmark_emissive", "landmark_glass_dark"


# ---------------------------------------------------------------- shared pieces

def face(part, frame, points, mat, out):
    """Face given as (u, y, w), wound to look towards out, also (u, y, w)."""
    p = np.array(points, float)
    normal = sum(np.cross(a, b) for a, b in zip(p, np.roll(p, -1, 0)))
    if np.dot(normal, out) < 0:
        p = p[::-1]
    part.face([frame(*q) for q in p], mat)


def solid(part, frame, levels, mat):
    """Closed elevation in (w, y), thick along u: piers, pylons, walls with openings.

    levels run bottom to top as (y, u0, u1, w0, w1) or (y, u0, u1, w0, w1, h0, h1), h0..h1 an opening.
    """
    rows = [r if len(r) == 7 else (*r, (r[3] + r[4]) / 2, (r[3] + r[4]) / 2) for r in levels]
    for (y0, a0, b0, l0, r0, p0, q0), (y1, a1, b1, l1, r1, p1, q1) in zip(rows, rows[1:]):
        dy, hole = y1 - y0, p0 < q0 or p1 < q1
        for c0, d0, c1, d1 in ((l0, p0, l1, p1), (q0, r0, q1, r1)) if hole else ((l0, r0, l1, r1),):
            face(part, frame, [(b0, y0, c0), (b0, y0, d0), (b1, y1, d1), (b1, y1, c1)], mat, (dy, b0 - b1, 0))
            face(part, frame, [(a0, y0, c0), (a0, y0, d0), (a1, y1, d1), (a1, y1, c1)], mat, (-dy, a1 - a0, 0))
        sides = [(l0, l1, -1), (r0, r1, 1)] + ([(p0, p1, 1), (q0, q1, -1)] if hole else [])
        for c0, c1, s in sides:
            face(part, frame, [(a0, y0, c0), (b0, y0, c0), (b1, y1, c1), (a1, y1, c1)], mat,
                 (0, -s * (c1 - c0), s * dy))
    for (y, a, b, l, r, p, q), up in ((rows[0], -1), (rows[-1], 1)):
        for c, d in ((l, p), (q, r)) if p < q else ((l, r),):
            face(part, frame, [(a, y, c), (b, y, c), (b, y, d), (a, y, d)], mat, (0, up, 0))


def turned(axis):
    """Frame for walls that run along the bridge and face -w: (out, y, along)."""
    return lambda a, y, b: axis(b, y, -a)


def extend(line, by, after=None):
    """Run both ends of a mapped line straight on, for approach ramps up to higher ground."""
    ends = []
    for tip, back, by in ((line[0], line[1], by), (line[-1], line[-2], by if after is None else after)):
        d = math.dist(tip, back)
        ends.append((tip[0] + (tip[0] - back[0]) / d * by, tip[1] + (tip[1] - back[1]) / d * by))
    return [ends[0], *line, ends[1]]


def lanes(part, axis, u0, u1, inner, outer, count, side):
    """Edge lines and lane dashes of one carriageway, inner..outer metres from the middle on one side."""
    if part.lod:
        return
    for w in (inner, outer):
        strip(part, axis, u0, u1, side * w - 0.08, side * w + 0.08, 0.03, MARK)
    for i in range(1, count):
        dashes(part, axis, u0, u1, side * (inner + (outer - inner) * i / count))


def guardrail(part, axis, u0, u1, w, back, post=4.0, y=0.0):
    """Steel W-beam on posts; the posts stand at w + back, away from the traffic."""
    if part.lod == 2:
        return
    behind = w + back
    slab(part, axis, u0, u1, w - 0.04, w + 0.04, y + 0.45, y + 0.78, METAL)
    if part.lod == 0:
        for u in axis.cuts(u0, u1, 0, post):
            part.beam(axis(u, y, behind), axis(u, y + 0.74, behind), 0.14, DARK, 3)


def sheet(part, axis, u0, u1, y0, y1, w, mat):
    """Thin upright strip seen from both sides: pickets, signs, plates."""
    for s in (-1, 1):
        face(part, axis, [(u0, y0, w + s * 0.006), (u1, y0, w + s * 0.006), (u1, y1, w + s * 0.006),
                          (u0, y1, w + s * 0.006)], mat, (0, 0, s))


def stations(u0, u1, step):
    """Evenly spaced positions, centred in the run."""
    n = int((u1 - u0) / step)
    start = u0 + ((u1 - u0) - n * step) / 2
    return [start + i * step for i in range(n + 1)]


def plaque(part, frame, outline, u0, u1, mat):
    """A (w, y) outline given thickness along u: arms, struts, anything the deck cannot express."""
    for u, out in ((u0, -1), (u1, 1)):
        face(part, frame, [(u, y, w) for w, y in outline], mat, (out, 0, 0))
    turn = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, [*outline[1:], outline[0]]))
    for (w0, y0), (w1, y1) in zip(outline, [*outline[1:], outline[0]]):
        face(part, frame, [(u0, y0, w0), (u1, y0, w0), (u1, y1, w1), (u0, y1, w1)], mat,
             (0, -(w1 - w0) * turn, (y1 - y0) * turn))


def embankment(part, f, u0, u1, half, mat):
    """Earth or wall fill under an approach, spreading where the deck stands higher over the ground."""
    def ring(u):
        low = min(f.ground(u) - f.deck(u) - 1.5, -1.0)
        return [(low * 1.2 - half, low), (half - low * 1.2, low), (half, -0.37), (-half, -0.37)]
    loft(part, f, ring, u0, u1, mat, step=(10, 20, 40)[part.lod])


# ---------------------------------------------------------------- Havanskyi

# Spans 35-45-60-75-60-45-35 (Structurae), checked against a photo fit; ramps run past the mapped ends.
RAMP = 60.0
HAV_LINE = extend(middle(way("havanskyi", "83371634"), way("havanskyi", "90633829")), RAMP, 40)
HAV_SUPPORTS = [RAMP + s for s in (10, 45, 90, 150, 225, 285, 330, 365)]
HAV_HALF = 17.3
HAV_LAMPS = [RAMP + 325.5 - 28.5 * k for k in range(-2, 13)]


def havanskyi_axis():
    # Heights solved from a photo whose camera was fitted on the pier water lines: crest 14 m over the water;
    # both ramp ends come down to 0.3 m over the game terrain.
    profile = [(RAMP + s, h) for s, h in ((-60, 4.15), (0, 5.6), (38, 7.5), (90, 10.5), (133, 12.0), (187, 12.7),
                                          (225, 12.6), (275, 11.4), (312, 9.8), (365, 7.3), (414, 3.95))]
    return Axis("havanskyi", HAV_LINE, profile, soften=20)


def depth(u):
    """Girder depth under the slab: 1.85 m at midspan and abutments, 3.1 m at the river piers."""
    for a, b in zip(HAV_SUPPORTS, HAV_SUPPORTS[1:]):
        if a <= u <= b:
            t = (u - a) / (b - a) * 2 - 1
            if a == HAV_SUPPORTS[0]:
                t = max(t, 0)
            if b == HAV_SUPPORTS[-1]:
                t = min(t, 0)
            return 1.85 + 1.25 * t * t
    return 1.85


def hav_pier(p, f, u):
    """One hammerhead under both decks: slotted shaft, chamfered cap with fluted faces (photo)."""
    top = f.deck(u) - 0.35 - 3.1 - 0.6  # bearings keep the cap clear of the girder
    neck, foot = top - 3.4, f.ground(u) - 4
    flat = f.flat
    if p.lod < 2:
        for w0, w1 in ((-8, -0.6), (0.6, 8)):
            solid(p, flat, [(foot, u - 2, u + 2, w0, w1), (neck, u - 2, u + 2, w0, w1)], "landmark_stone_light")
        solid(p, flat, [(foot, u - 1.5, u + 1.5, -0.6, 0.6), (neck, u - 1.5, u + 1.5, -0.6, 0.6)], SHADE)
    else:
        solid(p, flat, [(foot, u - 2, u + 2, -8, 8), (neck, u - 2, u + 2, -8, 8)], "landmark_stone_light")
    solid(p, flat, [(neck, u - 2.3, u + 2.3, -8.3, 8.3), (top - 1.3, u - 2.3, u + 2.3, -15, 15),
                    (top, u - 2.3, u + 2.3, -15, 15)], "landmark_stone_light")
    if p.lod:
        return
    for w in (-14, -3, 3, 14):
        solid(p, flat, [(top, u - 0.7, u + 0.7, w - 0.7, w + 0.7), (top + 0.6, u - 0.7, u + 0.7, w - 0.7, w + 0.7)],
              DARK)
    for i in range(-22, 23):
        w = i * 0.5
        low = max(neck + 0.55, neck + (abs(w) - 8.3) / 6.7 * 2.1 + 0.45)
        for s in (-1, 1):
            at = u + s * 2.34
            face(p, flat, [(at, low, w - 0.11), (at, low, w + 0.11), (at, top - 0.4, w + 0.11),
                           (at, top - 0.4, w - 0.11)], SHADE, (s, 0, 0))


def hav_railing(p, f, side):
    """Steel pickets in alternating blue and yellow lengths of 3 m."""
    if p.lod == 2:
        return
    w = side * (HAV_HALF - 0.12)
    for n, u in enumerate(np.arange(0, f.length - 0.1, 3.0)):
        end = min(u + 3, f.length)
        paint = f"landmark_paint_havanskyi_{'yellow' if n % 2 else 'blue'}"
        if p.lod:
            sheet(p, f, u, end, 0.3, 1.15, w, paint)
            continue
        slab(p, f, u, end, w - 0.07, w + 0.07, 1.02, 1.16, paint)
        slab(p, f, u, end, w - 0.04, w + 0.04, 0.3, 0.38, paint)
        for at in np.arange(u + 0.2, end, 0.4):
            sheet(p, f, at, at + 0.07, 0.38, 1.02, w, paint)
        bar(p, f(u + 0.05, 0.15, w), f(u + 0.05, 1.1, w), 0.14, 0.14, paint, up=(1, 0, 0), caps=True)


def hav_deck(p, f, side):
    """One of the two twin decks: slab, footway, box girder, carriageway."""
    end = f.length
    w = lambda v: side * v
    slab(p, f, 0, end, w(14.6), w(HAV_HALF - 0.01), 0.004, 0.16, CONCRETE, top=PAVING)
    u0, u1 = HAV_SUPPORTS[0], HAV_SUPPORTS[-1]
    loft(p, f, lambda u: [(w(1.6), -0.35), (w(1.6), -0.35 - depth(u)), (w(16.2), -0.35 - depth(u)), (w(16.2), -0.35)],
         u0, u1, CONCRETE, step=(3, 7.5, 15)[p.lod])
    lanes(p, f, 0, end, 1.6, 12.85, 3, side)
    guardrail(p, f, 0, end, w(14.45), w(0.14))
    guardrail(p, f, 0, end, w(0.75), w(-0.14))
    hav_railing(p, f, side)
    if p.lod < 2:
        for u in HAV_LAMPS:
            lamp(p, f, u, w(15.1), -w(1.8), height=12.6, mat=GREY, y=0.16, size=0.22)
            if p.lod == 0:  # second, lower luminaire on the same column
                bar(p, f(u, 11.2, w(15.1)), f(u, 11.7, w(13.9)), 0.09, 0.09, GREY)
                slab(p, f, u - 0.14, u + 0.14, w(13.55), w(13.9), 11.62, 11.8, LIGHT)
    if p.lod:
        return
    for u in HAV_LAMPS[1::3]:
        for y in (6.0, 7.9):
            sheet(p, f, u - 0.8, u + 0.8, y, y + 1.5, w(15.35), WHITE)
    for a, b in zip(HAV_SUPPORTS, HAV_SUPPORTS[1:]):
        for u in (a + (b - a) * 0.3, a + (b - a) * 0.7):
            y = -0.35 - depth(u) / 2
            face(p, f, [(u + 0.28 * math.cos(t), y + 0.28 * math.sin(t), w(16.22))
                        for t in np.linspace(0, 2 * math.pi, 9)[:-1]], DARK, (0, 0, side))
    # Navigation marks over the wide middle span.
    for u, shape in ((RAMP + 187.5, ((0, -0.1), (0.8, -0.9), (0, -1.7), (-0.8, -0.9))),
                     (RAMP + 255, ((-0.9, -0.1), (0.9, -0.1), (0, -1.6)))):
        face(p, f, [(u + a, b - 0.3, w(16.25)) for a, b in shape], "landmark_roof_tile", (0, 0, side))


def arch_wall(p, f, u0, u1, a0, a1, spring, crown, y1, w0, w1, mat, n=8):
    """Wall running along the bridge (w0..w1) from the water to y1 with an arched opening a0..a1."""
    g = turned(f.flat)
    mid, half = (a0 + a1) / 2, (a1 - a0) / 2
    rows = [(WATER - 4, -w1, -w0, u0, u1, a0, a1), (spring, -w1, -w0, u0, u1, a0, a1)]
    for i in range(1, n + 1):
        t = math.pi / 2 * i / n
        k = half * math.cos(t)
        rows.append((spring + (crown - spring) * math.sin(t), -w1, -w0, u0, u1, mid - k, mid + k))
    rows.append((y1, -w1, -w0, u0, u1, mid, mid))
    solid(p, g, rows, mat)


def hav_abutments(p, f):
    """Granite abutments and the walled ramps beyond them; a glazed gallery sits in the south-west wall."""
    west, east = HAV_SUPPORTS[0], HAV_SUPPORTS[-1]
    edge = HAV_HALF + 0.9
    under = lambda u: f.deck(u) - 0.36
    gallery = (west - 16, west - 4)
    for u0, u1 in ((0.0, west - 24), (west - 24, west), (east, east + 20), (east + 20, f.length)):
        cuts = f.cuts(u0, u1, p.lod)
        for a, b in zip(cuts, cuts[1:]):
            foot = WATER - 4
            face(p, f.flat, [(a, foot, -edge), (b, foot, -edge), (b, foot, edge), (a, foot, edge)], SHADE, (0, -1, 0))
            for side in (-1, 1):
                if side < 0 and u0 == west - 24 and p.lod < 2:
                    continue
                w0, w1 = sorted((side * edge, side * (edge - 1.2)))
                face(p, f.flat, [(a, foot, side * (edge - 0.01)), (b, foot, side * (edge - 0.01)),
                                 (b, under(b) + 0.1, side * (edge - 0.01)), (a, under(a) + 0.1, side * (edge - 0.01))],
                     SHADE, (0, 0, side))
                face(p, f.flat, [(a, under(a), w0), (b, under(b), w0), (b, under(b), w1), (a, under(a), w1)],
                     SHADE, (0, 1, 0))
    for u, out in ((0.0, -1), (west, 1), (east, -1), (f.length, 1)):
        face(p, f.flat, [(u, WATER - 4, -edge), (u, WATER - 4, edge), (u, under(u), edge), (u, under(u), -edge)],
             SHADE, (out, 0, 0))
    for u0, u1 in ((west - 24, west), (east, east + 20)):
        for side in (-1, 1):
            slab(p, f, u0, u1, side * (HAV_HALF + 0.02), side * edge, -0.36, 1.05, SHADE)
    if p.lod == 2:
        return
    top = under(west - 24)  # the lowest point; the wedge up to the rising deck is filled below
    arch_wall(p, f, west - 24, west, *gallery, -0.4, min(top - 0.3, 4.6), top, -edge, -edge + 1.2, SHADE)
    cuts = f.cuts(west - 24, west, p.lod)
    for a, b in zip(cuts, cuts[1:]):
        face(p, f.flat, [(a, top, 0.01 - edge), (b, top, 0.01 - edge), (b, under(b) + 0.1, 0.01 - edge),
                         (a, under(a) + 0.1, 0.01 - edge)], SHADE, (0, 0, -1))
    mid = sum(gallery) / 2
    face(p, f.flat, [(gallery[0], -0.42, -edge - 0.05), (gallery[1], -0.42, -edge - 0.05),
                     (gallery[1], -0.42, -edge + 1.05), (gallery[0], -0.42, -edge + 1.05)], SHADE, (0, 1, 0))
    face(p, f.flat, [(gallery[0], -0.4, -edge + 1.0), (gallery[1], -0.4, -edge + 1.0), (gallery[1], 4.6, -edge + 1.0),
                     (gallery[0], 4.6, -edge + 1.0)], GLASS, (0, 0, -1))
    # Terrace and stepped quay in front of the gallery.
    for i, (y, reach) in enumerate(((-0.4, 4.0), (-0.55, 4.8), (-0.7, 5.6), (-0.85, 6.4))):
        slab(p, f.flat, gallery[0] - 2 - i, gallery[1] + 2 + i, -edge - reach, -edge - reach + 1.05 + (i == 0) * 3,
             WATER - 3, y, CONCRETE)
    if p.lod:
        return
    for u in np.linspace(*gallery, 9):
        bar(p, f.flat(u, -0.4, -edge + 0.93), f.flat(u, 3.4, -edge + 0.93), 0.12, 0.12, DARK, up=(1, 0, 0))
    bar(p, f.flat(gallery[0], 2.9, -edge + 0.9), f.flat(gallery[1], 2.9, -edge + 0.9), 0.2, 0.15, DARK)
    bar(p, f.flat(mid, 4.1, -edge + 0.9), f.flat(mid, 3.5, -edge - 1.6), 8.0, 0.08, DARK, caps=True)  # canopy
    for u in (mid - 4, mid + 4):
        bar(p, f.flat(u, -0.4, -edge - 1.5), f.flat(u, 3.5, -edge - 1.5), 0.14, 0.14, DARK, up=(1, 0, 0))
    sheet(p, f.flat, mid + 2.6, mid + 4.8, 1.6, 2.4, -edge + 0.8, WHITE)
    sign = lambda a, y, b: f.flat(2 * (mid + 3.7) - a, y, -edge + 0.77 - b)  # read from -w
    p.text("ГАЛЕРЕЯ", sign, mid + 3.7, 1.8, 0.36, DARK, depth=0.02, w=0.0)
    # Joints of the granite blocks.
    for y in np.arange(0.9, top - 0.4, 1.3):
        runs = [(west - 24, west)] if y > 5.1 else [(west - 24, gallery[0] - 0.2), (gallery[1] + 0.2, west)]
        for a, b in runs:
            face(p, f.flat, [(a, y, -edge - 0.01), (b, y, -edge - 0.01), (b, y + 0.06, -edge - 0.01),
                             (a, y + 0.06, -edge - 0.01)], DARK, (0, 0, -1))
    # Stone posts with balls mark the abutment corners.
    for u in (west - 24, west, east, east + 20):
        for side in (-1, 1):
            w = side * (edge - 0.6)
            y = f.deck(u)
            solid(p, f.flat, [(y - 0.35, u - 0.7, u + 0.7, w - 0.55, w + 0.55),
                              (y + 1.6, u - 0.7, u + 0.7, w - 0.55, w + 0.55)], SHADE)
            x, z = f.plan(u, w)
            p.lathe(x, z, [(0, y + 1.6), (0.3, y + 1.68), (0.5, y + 2.05), (0.3, y + 2.42), (0, y + 2.5)], 8,
                    SHADE)


def havanskyi(lod):
    f, p = AXES["havanskyi"], Part("havanskyi", lod)
    slab(p, f, 0, f.length, -HAV_HALF, HAV_HALF, -0.35, 0, CONCRETE, top=ASPHALT)
    for side in (-1, 1):
        hav_deck(p, f, side)
    for u in HAV_SUPPORTS[1:-1]:
        hav_pier(p, f, u)
    hav_abutments(p, f)
    if lod == 0:
        for u in HAV_SUPPORTS:
            strip(p, f, u - 0.15, u + 0.15, -14.4, 14.4, 0.035, DARK)
    return p


def havanskyi_collider():
    f, p = AXES["havanskyi"], Part("havanskyi_collider", 2)
    slab(p, f, 0, f.length, -HAV_HALF, HAV_HALF, -0.35, 0, CONCRETE, step=15)
    for side in (-1, 1):
        slab(p, f, 0, f.length, side * 14.6, side * (HAV_HALF - 0.01), 0, 0.16, CONCRETE, step=15)
        loft(p, f, lambda u: [(side * 1.6, -0.35), (side * 1.6, -0.35 - depth(u)), (side * 16.2, -0.35 - depth(u)),
                              (side * 16.2, -0.35)], HAV_SUPPORTS[0], HAV_SUPPORTS[-1], CONCRETE, step=15)
    for u in HAV_SUPPORTS[1:-1]:
        top = f.deck(u) - 4.05
        solid(p, f.flat, [(f.ground(u) - 4, u - 2, u + 2, -8, 8), (top - 3.4, u - 2, u + 2, -8, 8),
                          (top - 1.3, u - 2.2, u + 2.2, -15, 15), (top, u - 2.2, u + 2.2, -15, 15)], CONCRETE)
    edge = HAV_HALF + 0.9
    for u0, u1 in ((0, HAV_SUPPORTS[0]), (HAV_SUPPORTS[-1], f.length)):
        cuts = f.cuts(u0, u1, 2, step=24)
        for a, b in zip(cuts, cuts[1:]):
            rows = [(WATER - 4, a, b, -edge, edge), (min(f.deck(a), f.deck(b)) - 0.36, a, b, -edge, edge)]
            solid(p, f.flat, rows, CONCRETE)
    return p


# ---------------------------------------------------------------- Pivnichnyi

# Spans 21-42-4x63-64-300-85-27 (Structurae, Fuks 1991); 80 m of embankment past each mapped end.
PIV_RAMP = 80.0
PIV_LINE = extend(middle(way("pivnichnyi", "23145427"), way("pivnichnyi", "23145431")), PIV_RAMP)
PIV_PYLON = PIV_RAMP + 679
PIV_PIERS = [PIV_RAMP + s for s in (63.4, 126.4, 189.4, 252.4, 315.4, 379)]
PIV_GIRDER = (PIV_RAMP + 21.4, PIV_RAMP + 763.5)
PIV_BLOCK = (PIV_RAMP + 763.5, PIV_RAMP + 790)
PIV_PLATFORM = (PIV_PYLON - 4, PIV_PYLON + 4)  # footways step out round the legs (mapped outline)
PIV_HALF = 15.7
PIV_PYLON_PAINT, PIV_STEEL = "landmark_paint_pivnichnyi_concrete", "landmark_paint_pivnichnyi_girder"
# (height, half width) seen along the bridge, measured on a telephoto view: top 94 m above the road.
PIV_OUTER = ((-5, 25.5), (-1, 25.5), (23.3, 20.4), (37.4, 17.1), (56, 12.8), (73.8, 9.65), (82, 8.5), (93.3, 6.4),
             (105.3, 5.5), (117, 5.35))
PIV_INNER = ((-5, 20.5), (-1, 20.5), (23.3, 15.2), (37.4, 11.45), (56, 6.55), (66.3, 4.6), (70.8, 3.1),
             (73.8, 1.7), (75, 0))
PIV_THICK = ((-5, 6.0), (23, 5.2), (75, 5.0), (117, 4.6))
PIV_NICHES = (81.9, 93.0, 105.6)  # cable exits, 6.6 m wide and 2 m high
# (deck anchor, niche) of the three stays of one plane on each side of the pylon.
PIV_STAYS = [(PIV_RAMP + s, y) for s, y in ((479, 105.6), (542, 93.0), (606, 81.9),
                                             (764, 105.6), (761.5, 93.0), (759, 81.9))]


def pivnichnyi_axis():
    # Road 24 m above the water at the pylon; the ends come down onto the banks.
    profile = [(0, 12.4), (80, 14.8), (180, 18.0), (395, 23.0), (759, 23.3), (843, 21.3), (950, 16.35)]
    return Axis("pivnichnyi", PIV_LINE, profile, soften=30)


def along(y, table):
    heights, values = zip(*table)
    return float(np.interp(y, heights, values))


def piv_pylon(p, f, detail):
    """The A: two straight legs, a round-headed opening and a solid head with three cable niches."""
    u = PIV_PYLON

    def row(y, niche=0.0):
        t, out = along(y, PIV_THICK) / 2, along(y, PIV_OUTER)
        gap = niche or along(y, PIV_INNER)
        return (y, u - t, u + t, -out, out, -gap, gap)

    heights = (-5, -1, 23.3, 37.4, 56, 66.3, 70.8, 73.8, 75)
    rows = [row(y) for y in heights]
    for y in PIV_NICHES if detail else ():
        rows += [row(y - 1), row(y - 1, 3.3), row(y + 1, 3.3), row(y + 1)]
    solid(p, f.flat, [*rows, row(117)], PIV_PYLON_PAINT)
    top = [(y, u - 3.0, u + 3.0, -5.9, 5.9) for y in (117.0, 117.35)]
    solid(p, f.flat, top, PIV_PYLON_PAINT)
    if not detail:
        return
    for y in PIV_NICHES:
        t = along(y, PIV_THICK) / 2
        solid(p, f.flat, [(at, u - t + 1.2, u + t - 1.2, -3.35, 3.35) for at in (y - 1.05, y + 1.05)], DARK)
        for s in (-1, 1):  # lintel ledge over each niche
            a, b = sorted((u + s * (t - 0.05), u + s * (t + 0.35)))
            solid(p, f.flat, [(at, a, b, -3.7, 3.7) for at in (y + 1.0, y + 1.35)], PIV_PYLON_PAINT)


def piv_crest(p, f):
    """Kyiv's arms on both faces, the flag, the warning lights and the top railing."""
    u = PIV_PYLON
    shield = [(-2.4, 116.8), (2.4, 116.8), (2.4, 114.0), (1.4, 112.4), (0, 111.6), (-1.4, 112.4), (-2.4, 114.0)]
    for s in (-1, 1):
        face_u = u + s * along(114, PIV_THICK) / 2
        plaque(p, f.flat, shield, *sorted((face_u, face_u + s * 0.22)), "landmark_bronze")
        if p.lod:
            continue
        for outline in ([(-0.22, 112.6), (0.22, 112.6), (0.22, 116.1), (-0.22, 116.1)],
                        [(-1.9, 116.2), (-0.35, 115.2), (-0.35, 113.7)], [(1.9, 116.2), (0.35, 115.2), (0.35, 113.7)]):
            plaque(p, f.flat, outline, *sorted((face_u + s * 0.22, face_u + s * 0.3)), "landmark_gold")
    p.beam(f.flat(u, 117.3, 0), f.flat(u, 123.2, 0), 0.22 if p.lod < 2 else 0.6, GREY, 4)
    sheet(p, f.flat, u + 0.1, u + 3.1, 121.9, 122.9, 0, TEAL)
    sheet(p, f.flat, u + 0.1, u + 3.1, 120.9, 121.9, 0, "landmark_gold")
    if p.lod:
        return
    for s in (-1, 1):
        for w in (-5.5, 5.5):
            p.box(f.flat, u + s * 2.6 - 0.2, u + s * 2.6 + 0.2, 117.35, 117.75, w - 0.2, w + 0.2, LIGHT)
        out = along(68, PIV_OUTER) - 0.1
        p.box(f.flat, u - 0.25, u + 0.25, 67.8, 68.3, *sorted((s * (out - 0.05), s * (out + 0.3))), LIGHT)
    corners = [(u - 2.9, -5.8), (u + 2.9, -5.8), (u + 2.9, 5.8), (u - 2.9, 5.8)]
    for (a, c), (b, d) in zip(corners, [*corners[1:], corners[0]]):
        for h in (117.9, 118.45):
            p.beam(f.flat(a, h, c), f.flat(b, h, d), 0.08, DARK, 3)
        for t in np.linspace(0, 1, 6)[:-1]:
            at, w = a + (b - a) * t, c + (d - c) * t
            p.beam(f.flat(at, 117.35, w), f.flat(at, 118.45, w), 0.08, DARK, 3)


def piv_strut(p, f):
    """Haunched cross beam between the legs under the girder, and the footings in the water."""
    u = PIV_PYLON
    a, b = (along(y, PIV_INNER) + 0.6 for y in (18.2, 12.5))
    outline = [(-a, 18.2), (a, 18.2), (b, 12.5), (10, 15.4), (-10, 15.4), (-b, 12.5)]
    plaque(p, f.flat, outline, u - 2.0, u + 2.0, PIV_PYLON_PAINT)
    for s in (-1, 1):
        w0, w1 = sorted((s * 18.0, s * 28.0))
        solid(p, f.flat, [(y, u - 4.5, u + 4.5, w0, w1) for y in (-5.0, 0.4)], SHADE)
        for w in (s * 14.7,):
            solid(p, f.flat, [(y, u - 0.8, u + 0.8, w - 0.6, w + 0.6) for y in (18.2, f.deck(u) - 4.85)], DARK)
    if p.lod:
        return
    solid(p, f.flat, [(y, u - 3.1, u - 1.95, -4, 4) for y in (15.4, 15.6)], SHADE)
    for w in np.linspace(-3.9, 3.9, 6):
        p.beam(f.flat(u - 3.0, 15.6, w), f.flat(u - 3.0, 16.7, w), 0.07, DARK, 3)
    p.beam(f.flat(u - 3.0, 16.7, -3.9), f.flat(u - 3.0, 16.7, 3.9), 0.09, DARK, 3)


def piv_pier(p, f, u):
    """Transverse wall with one tall oval opening under a flared cross head."""
    top = f.deck(u) - 5.25
    foot, cap = f.ground(u) - 3, top - 2.0
    base = max(f.ground(u), WATER)
    half, mid = min(4.5, (cap - base) / 2 - 1.2), (cap + base) / 2
    rows = [(foot, u - 2.0, u + 2.0, -10.0, 10.0)]
    if half > 1.5 and p.lod < 2:
        for t in np.linspace(-math.pi / 2, math.pi / 2, 9 if p.lod == 0 else 5):
            gap = 3 * math.cos(t)
            rows.append((mid + half * math.sin(t), u - 2.0, u + 2.0, -10.0, 10.0, -gap, gap))
    rows.append((cap, u - 2.0, u + 2.0, -10.0, 10.0))
    solid(p, f.flat, rows, CONCRETE)
    solid(p, f.flat, [(y, u - 2.5, u + 2.5, -w, w) for y, w in ((cap, 10.4), (top - 0.8, 15.4), (top, 15.4))],
          CONCRETE)
    for w in (-14.7, -5, 5, 14.7):
        solid(p, f.flat, [(y, u - 0.6, u + 0.6, w - 0.6, w + 0.6) for y in (top, top + 0.42)], DARK)


def piv_girder(p, f):
    """Two rusty plate girders with stiffeners, stringers and cross beams."""
    u0, u1 = PIV_GIRDER
    if p.lod:
        slab(p, f, u0, u1, -14.75, 14.75, -4.85, -0.36, PIV_STEEL)
        return
    for side in (-1, 1):
        w = side * 14.7
        slab(p, f, u0, u1, w - 0.06, w + 0.06, -4.7, -0.36, PIV_STEEL)
        slab(p, f, u0, u1, w - 0.4, w + 0.4, -4.85, -4.7, PIV_STEEL)
        slab(p, f, u0, u1, side * 4.8, side * 5.2, -1.5, -0.36, PIV_STEEL)
        for u in stations(u0, u1, 3.0):
            p.box(f, u - 0.04, u + 0.04, -4.7, -0.36, *sorted((side * 14.76, side * 14.95)), PIV_STEEL,
                  skip="t")
    for u in stations(u0, u1, 6.0):
        p.box(f, u - 0.15, u + 0.15, -1.7, -0.36, -14.64, 14.64, PIV_STEEL, skip="t")


def piv_parapet(p, f, u0, u1, w, side):
    """Grey ribbed panels under a light blue handrail."""
    a, b = sorted((w, w + side * 0.18))
    slab(p, f, u0, u1, a, b, 0.14, 1.15, GREY)
    slab(p, f, u0, u1, a - 0.06, b + 0.06, 1.15, 1.28, TEAL)
    if p.lod:
        return
    for u in stations(u0, u1, 1.0):
        for at, out in ((a - 0.012, -1), (b + 0.012, 1)):
            face(p, f, [(u - 0.06, 0.2, at), (u + 0.06, 0.2, at), (u + 0.06, 1.1, at), (u - 0.06, 1.1, at)],
                 SHADE, (0, 0, out))


def piv_deck(p, f):
    end = f.length
    slab(p, f, 0, end, -PIV_HALF, PIV_HALF, -0.36, 0, CONCRETE, top=ASPHALT)
    a, b = PIV_PLATFORM
    for side in (-1, 1):
        slab(p, f, 0, end, side * 13.45, side * PIV_HALF, 0.004, 0.14, CONCRETE, top=PAVING)
        slab(p, f, a, b, side * PIV_HALF, side * 19.0, -0.36, 0.14, CONCRETE, top=PAVING)
        if p.lod == 2:
            continue
        lanes(p, f, 0, end, 0.7, 13.0, 4, side)
        guardrail(p, f, 0, end, side * 13.3, side * 0.12)
        for u0, u1 in ((0, a), (b, end)):
            piv_parapet(p, f, u0, u1, side * 15.5, side)
        piv_parapet(p, f, a, b, side * 18.8, side)
        for u in (a, b - 0.18):
            p.box(f, u, u + 0.18, 0.14, 1.15, *sorted((side * 15.68, side * 18.8)), GREY)
    slab(p, f, 0, end, -0.35, 0.35, 0.004, 0.8, CONCRETE)
    if p.lod:
        return
    slab(p, f, 0, end, -0.06, 0.06, 0.98, 1.12, METAL)
    for u in stations(1, end - 1, 3.0):
        p.beam(f(u, 0.8, 0), f(u, 1.0, 0), 0.1, DARK, 4)
    for u in (*PIV_PIERS, *PIV_GIRDER):
        strip(p, f, u - 0.18, u + 0.18, -13.2, 13.2, 0.035, DARK)


def piv_fill(p, f):
    """End embankments and the ribbed anchor block that takes the back stays."""
    embankment(p, f, 0, PIV_GIRDER[0], 16.0, BALLAST)
    embankment(p, f, PIV_BLOCK[1], f.length, 16.0, BALLAST)
    u0, u1 = PIV_BLOCK
    loft(p, f, lambda u: [(-15.5, f.ground(u) - f.deck(u) - 3), (15.5, f.ground(u) - f.deck(u) - 3),
                          (15.5, -0.36), (-15.5, -0.36)], u0, u1, CONCRETE, step=9)
    if p.lod == 2:
        return
    for u in stations(u0 + 1, u1 - 1, 2.4):
        for side in (-1, 1):
            p.box(f, u - 0.35, u + 0.35, f.ground(u) - f.deck(u) - 2, -0.7,
                  *sorted((side * 15.5, side * 15.85)), SHADE)
    for w in np.linspace(-13, 13, 11):
        p.box(f, u0 - 0.35, u0, f.ground(u0) - f.deck(u0) - 2, -4.9, w - 0.35, w + 0.35, SHADE, skip="r")


def piv_stays(p, f):
    """Twelve bundles: flat ribbons of twelve ropes up close, one bar each from afar."""
    for side in (-1, 1):
        for u_deck, y in PIV_STAYS:
            back = 1 if u_deck > PIV_PYLON else -1
            top = np.array(f.flat(PIV_PYLON + back * (along(y, PIV_THICK) / 2 - 0.7), y, side * 2.5))
            foot = np.array(f(u_deck, 0.1, side * 13.75))
            run = (top - foot) / np.linalg.norm(top - foot)
            across = np.cross(run, (0, 1, 0))
            across /= np.linalg.norm(across)
            up = np.cross(across, run)
            if p.lod:
                size = (0.85, 0.6) if p.lod == 1 else (1.0, 1.0)
                bar(p, tuple(foot), tuple(top), *size, DARK, up=tuple(up))
                continue
            for i in range(4):
                for j in range(3):
                    off = across * (i - 1.5) * 0.26 + up * (j - 1) * 0.27
                    p.beam(tuple(foot + off), tuple(top + off), 0.15, DARK, 4)
            length = float(np.linalg.norm(top - foot))
            for d in np.arange(14, length - 6, 20.0):
                c = foot + run * d
                bar(p, tuple(c - run * 0.09), tuple(c + run * 0.09), 1.1, 0.84, DARK, up=tuple(up), caps=True)
            paint = WHITE if back > 0 else "landmark_gold"
            bar(p, tuple(foot - run * 1.2), tuple(foot + run * 2.6), 1.2, 0.95, paint, up=tuple(up), caps=True)
            bar(p, tuple(foot + run * 2.6), tuple(foot + run * 3.1), 1.25, 1.0, WHITE if back > 0 else TEAL,
                up=tuple(up), caps=True)


def piv_lamp(p, f, u, side):
    """Pole with a crescent double arm, tied back to its tip like a small sail."""
    w = side * 14.9
    n = 6 if p.lod == 0 else 3
    p.beam(f(u, 0.14, w), f(u, 14.2, w), 0.26, GREY, n)
    arm = [(x, 12.4 + 0.7 * (x / 2.4) ** 2) for x in np.linspace(-2.4, 2.4, 9 if p.lod == 0 else 3)]
    for (x0, y0), (x1, y1) in zip(arm, arm[1:]):
        p.beam(f(u, y0, w + x0), f(u, y1, w + x1), 0.13, GREY, 3)
    for x, y in (arm[0], arm[-1]):
        p.box(f, u - 0.16, u + 0.16, y - 0.16, y, w + x - 0.3, w + x + 0.3, LIGHT)
        if p.lod == 0:
            p.beam(f(u, 14.2, w), f(u, y, w + x), 0.05, GREY, 3)
    if p.lod == 0:
        for out in (-1, 1):
            face(p, f, [(u + out * 0.008, 12.55, w - side * 1.9), (u + out * 0.008, 12.45, w),
                        (u + out * 0.008, 14.1, w)], GREY, (out, 0, 0))


def piv_furniture(p, f):
    """Lamps every 42 m, trolleybus wires, span wires and the round lane signs."""
    if p.lod == 2:
        return
    spots = [u for u in stations(14, f.length - 14, 42.0) if not PIV_PLATFORM[0] - 2 < u < PIV_PLATFORM[1] + 2]
    for u in spots:
        for side in (-1, 1):
            piv_lamp(p, f, u, side)
    if p.lod:
        return
    wires = f.cuts(spots[0], spots[-1], 0, step=21)
    for w in (-8.1, -7.5, 7.5, 8.1):
        for a, b in zip(wires, wires[1:]):
            p.beam(f(a, 5.8, w), f(b, 5.8, w), 0.035, DARK, 3)
    for n, u in enumerate(spots):
        for side in (-1, 1):
            p.beam(f(u, 6.6, side * 14.9), f(u, 6.0, side * 0.4), 0.05, DARK, 3)
            if n % 2:
                continue
            for w in (side * 4.0, side * 10.2):
                y = 6.6 - 0.6 * (14.9 - abs(w)) / 14.5 - 0.45
                p.box(f, u - 0.02, u + 0.02, y - 0.75, y - 0.45, w - 0.3, w + 0.3, WHITE)  # arrow plate
                for out in (-1, 1):
                    face(p, f, [(u + out * 0.01, y + 0.38 * math.sin(t), w + 0.38 * math.cos(t))
                                for t in np.linspace(0, 2 * math.pi, 9)[:-1]], SIGN, (out, 0, 0))


def pivnichnyi(lod):
    f, p = AXES["pivnichnyi"], Part("pivnichnyi", lod)
    piv_deck(p, f)
    piv_girder(p, f)
    piv_fill(p, f)
    for u in PIV_PIERS:
        piv_pier(p, f, u)
    piv_pylon(p, f, detail=lod < 2)
    piv_crest(p, f)
    piv_strut(p, f)
    piv_stays(p, f)
    piv_furniture(p, f)
    return p


def pivnichnyi_collider():
    f, p = AXES["pivnichnyi"], Part("pivnichnyi_collider", 0)
    end = f.length
    a, b = PIV_PLATFORM
    slab(p, f, 0, end, -PIV_HALF, PIV_HALF, -0.36, 0, CONCRETE)
    for side in (-1, 1):
        slab(p, f, 0, end, side * 13.45, side * PIV_HALF, 0, 0.14, CONCRETE)
        slab(p, f, a, b, side * PIV_HALF, side * 19.0, -0.36, 0.14, CONCRETE)
        for u0, u1, w in ((0, a, 15.5), (b, end, 15.5), (a, b, 18.8)):
            slab(p, f, u0, u1, side * w, side * (w + 0.18), 0.14, 1.28, CONCRETE)
    slab(p, f, 0, end, -0.35, 0.35, 0, 0.8, CONCRETE)
    slab(p, f, *PIV_GIRDER, -14.75, 14.75, -4.85, -0.36, CONCRETE)
    u0, u1 = PIV_BLOCK
    p.lod = 1  # piers and pylon keep their openings, with fewer facets; the fills need few sections
    for c, d in ((0, PIV_GIRDER[0]), (u1, end)):
        embankment(p, f, c, d, 16.0, CONCRETE)
    loft(p, f, lambda u: [(-15.5, f.ground(u) - f.deck(u) - 3), (15.5, f.ground(u) - f.deck(u) - 3),
                          (15.5, -0.36), (-15.5, -0.36)], u0, u1, CONCRETE, step=9)
    for u in PIV_PIERS:
        piv_pier(p, f, u)
    piv_pylon(p, f, detail=False)
    piv_strut(p, f)
    return p


# ---------------------------------------------------------------- Pivdennyi

# Spans 50.5-7x79-58.7-60-63-271-90-80.5 (Structurae); stations run along the metro, west abutment at 0.
SOUTH_PYLON = 795.2
SOUTH_PIERS = (60.5, 139.5, 218.5, 297.5, 376.5, 455.5, 534.5, 613.5, 672.2, 732.2, 1066.2, 1156.2)
SOUTH_ENDS = (10.0, 1236.7)
SOUTH_STEEL = 672.2  # the steel box and the metro gallery start here
SOUTH_HALF = 19.8
SOUTH_TOP = 134.0  # 135 m above the water
SOUTH_FANS = ((1, 20.0, 190.0), (-1, 15.0, 122.0))  # (direction, nearest, farthest anchor from the pylon)
SOUTH_RAMP = -340.0  # the metro comes down from the bridge to a portal on the right bank
SOUTH_CONCRETE, SOUTH_GIRDER = "landmark_paint_pivdennyi_concrete", "landmark_paint_pivdennyi_girder"


def south_axis():
    line = middle(way("pivdennyi", "483088890 264918912"), way("pivdennyi", "483088891 23196401"))
    # Road 24.5 m above the water (photo), coming down onto the left-bank embankment.
    return Axis("pivdennyi", line, [(0, 23.5), (850, 23.5), (1251.8, 11.95)], soften=40)


def densify(line, step):
    """Even out vertex spacing: the kit's spline overshoots (and folds) where 400 m meets 20 m."""
    dense = [line[0]]
    for a, b in zip(line, line[1:]):
        n = max(1, round(math.dist(a, b) / step))
        dense += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
    return dense


def south_approach(ids):
    """One right-bank road viaduct, its mapped line moved 2.2 m onto the carriageway of the main deck."""
    line = densify([(x + 0.18, z - 2.19) for x, z in way("pivdennyi", ids)], 20.0)
    flat = Axis("pivdennyi", line, [(0, 0), (1, 0)])
    profile = [(0, flat.ground(0) + 0.3), (150, 7.0), (flat.length - 150, 23.5), (flat.length, 23.5)]
    return Axis("pivdennyi", line, profile, soften=40)


SOUTH_ROADS = ((south_approach("4335942"), 1), (south_approach("23180724"), -1))  # 1: footway on the south


def girder_depth(u):
    return 4.8 if u > SOUTH_STEEL else 4.0


def south_track(p, frame, us):
    """Two metro tracks, rails on sleepers, with their third rails; us are the stations of one run."""
    for a, b in zip(us, us[1:]):
        for w in (-3.45, -2.66, -1.14, 1.14, 2.66, 3.45):
            half, mat = (0.07, DARK) if abs(w) < 3 else (0.1, SHADE)
            face(p, frame, [(a, 0.19, w - half), (b, 0.19, w - half), (b, 0.19, w + half), (a, 0.19, w + half)],
                 METAL, (0, 1, 0))
            for s in (-1, 1):
                face(p, frame, [(a, 0.03, w + s * half), (b, 0.03, w + s * half), (b, 0.19, w + s * half),
                                (a, 0.19, w + s * half)], mat, (0, 0, s))
    if p.lod:
        return
    for u in np.arange(us[0] + 0.5, us[-1], 1.2):
        for w in (-1.9, 1.9):
            face(p, frame, [(u - 0.13, 0.05, w - 1.3), (u + 0.13, 0.05, w - 1.3), (u + 0.13, 0.05, w + 1.3),
                            (u - 0.13, 0.05, w + 1.3)], SHADE, (0, 1, 0))


def south_wall(p, f, side):
    """Precast barrier with three saw-tooth ledges between the road and the metro."""
    steps = [(5.6, 0.0), (7.25, 0.0), (7.25, 0.5), (7.0, 0.6), (7.0, 1.15), (6.75, 1.25), (6.75, 1.8),
             (6.55, 1.9), (6.55, 2.2), (5.6, 2.2)]
    if p.lod == 2:
        slab(p, f, 0, f.length, side * 5.6, side * 7.0, 0.0, 2.2, SHADE)
        return
    loft(p, f, [(side * w, y) for w, y in steps], 0, f.length, SHADE)
    if p.lod:
        return
    for u in stations(3, f.length - 3, 6.0):
        for w, y0, y1 in ((7.265, 0.04, 0.46), (7.015, 0.62, 1.13), (6.765, 1.27, 1.78)):
            face(p, f, [(u - 0.05, y0, side * w), (u + 0.05, y0, side * w), (u + 0.05, y1, side * w),
                        (u - 0.05, y1, side * w)], DARK, (0, 0, side))


def south_gallery(p, f):
    """Flat roof on thin posts over the metro along the cable-stayed part."""
    u0, u1 = SOUTH_STEEL, SOUTH_ENDS[1]
    slab(p, f, u0, u1, -6.35, 6.35, 5.1, 5.75, CONCRETE)
    if p.lod == 2:
        return
    for side in (-1, 1):
        slab(p, f, u0, u1, side * 5.75, side * 6.15, 4.75, 5.1, DARK)
        if p.lod == 0:
            slab(p, f, u0, u1, side * 5.88, side * 6.02, 3.3, 3.5, DARK)
        for u in stations(u0 + 0.5, u1 - 0.5, 3.0 if p.lod == 0 else 12.0):
            p.box(f, u - 0.11, u + 0.11, 2.2, 4.75, *sorted((side * 5.84, side * 6.06)), DARK, skip="tu")
    if p.lod:
        return
    for u in stations(u0 + 0.5, u1 - 0.5, 6.0):
        p.box(f, u - 0.12, u + 0.12, 4.8, 5.1, -5.75, 5.75, DARK, skip="t")


def south_deck(p, f):
    end = f.length
    slab(p, f, 0, end, -5.6, 5.6, -0.35, 0, CONCRETE, top=BALLAST)
    for side in (-1, 1):
        slab(p, f, 0, end, side * 5.6, side * SOUTH_HALF, -0.35, 0, CONCRETE, top=ASPHALT)
        slab(p, f, 0, end, side * 17.9, side * SOUTH_HALF, 0.004, 0.14, CONCRETE, top=PAVING)
        south_wall(p, f, side)
        if p.lod == 2:
            continue
        lanes(p, f, 0, end, 7.85, 17.4, 3, side)
        slab(p, f, 0, end, side * 7.74, side * 7.82, 0.45, 0.78, METAL)  # barrier before the anchors
        guardrail(p, f, 0, end, side * 17.7, side * 0.14, post=5.0)
        rail(p, f, 0, end, side * 19.65, height=1.1, step=4.5, mat=GREY, y=0.14)
    south_track(p, f, f.cuts(0, end, p.lod))
    south_gallery(p, f)
    if p.lod == 0:
        for u in (*SOUTH_ENDS, *SOUTH_PIERS):
            for w0, w1 in ((-17.6, -7.3), (7.3, 17.6)):
                strip(p, f, u - 0.18, u + 0.18, w0, w1, 0.035, DARK)


def south_girder(p, f):
    """Concrete box on the long approach, grey-green steel box under the stays."""
    for u0, u1, mat in ((SOUTH_ENDS[0], SOUTH_STEEL, CONCRETE), (SOUTH_STEEL, SOUTH_ENDS[1], SOUTH_GIRDER)):
        depth = girder_depth(u1)
        half = [(19.8, -0.35), (19.8, -0.75), (14.5, -1.25), (14.5, -depth)]
        loft(p, f, [*half, *((-w, y) for w, y in reversed(half))], u0, u1, mat)
    if p.lod:
        return
    for u in stations(SOUTH_STEEL + 1, SOUTH_ENDS[1] - 1, 3.0):
        for side in (-1, 1):
            p.box(f, u - 0.04, u + 0.04, -4.75, -1.25, *sorted((side * 14.5, side * 14.68)), SOUTH_GIRDER,
                  skip="t")
    for u in stations(SOUTH_ENDS[0] + 2, SOUTH_ENDS[1] - 2, 6.0):
        for side in (-1, 1):
            for at, out in ((u - 0.06, -1), (u + 0.06, 1)):
                face(p, f, [(at, -1.25, side * 14.5), (at, -0.75, side * 19.7), (at, -2.9, side * 14.5)],
                     SOUTH_GIRDER if u > SOUTH_STEEL else CONCRETE, (out, 0, 0))


def south_pier(p, f, u, big=False):
    """Transverse wall with a pointed opening and a flared cap; the pylon stands on a bigger one."""
    top = f.deck(u) - girder_depth(u) - 0.4
    thick, shaft, cap = (4.0, 14.5, 18.0) if big else (2.25, 13.0, 17.0)
    foot = min(f.ground(u, w) for w in (-shaft, 0, shaft)) - 3
    crown = min(13.0, top - 4.0)
    rows = []
    if crown - max(f.ground(u), WATER) > 5.5 and p.lod < 2:
        arch = ((crown - 4, 2.25), (crown - 2.6, 1.9), (crown - 1.2, 1.1)) if p.lod == 0 else ((crown - 3, 2.25),)
        for y, gap in ((foot, 2.25), *arch, (crown, 0.0)):
            rows.append((y, u - thick, u + thick, -shaft, shaft, -gap, gap))
    else:
        rows.append((foot, u - thick, u + thick, -shaft, shaft))
    rows.append((top - 4.0, u - thick, u + thick, -shaft, shaft))  # flared, chamfered cap
    rows += [(y, u - thick - 0.5, u + thick + 0.5, -cap, cap) for y in (top - 1.4, top)]
    solid(p, f.flat, rows, CONCRETE)
    for w in (-12, -6, 6, 12) if p.lod == 0 else ():  # bearings
        solid(p, f.flat, [(y, u - 0.7, u + 0.7, w - 0.7, w + 0.7) for y in (top, top + 0.42)], DARK)


def south_abutments(p, f):
    for u0, u1 in ((0, SOUTH_ENDS[0]), (SOUTH_ENDS[1], f.length)):
        foot = min(f.ground(u, w) for u in (u0, u1) for w in (-20, 0, 20)) - 3
        loft(p, f, lambda u: [(-SOUTH_HALF, foot - f.deck(u)), (SOUTH_HALF, foot - f.deck(u)),
                              (SOUTH_HALF, -0.36), (-SOUTH_HALF, -0.36)], u0, u1, CONCRETE, step=8)


def south_pylon(p, f, detail):
    """Two tapering columns either side of the metro, tied by two cross beams."""
    u, deck = SOUTH_PYLON, f.deck(SOUTH_PYLON)
    base = deck - 5.0
    across = lambda y: 2.0 - 0.3 * (y - base) / (SOUTH_TOP - base)
    along_half = lambda y: 2.5 - 0.2 * (y - base) / (SOUTH_TOP - base)
    for side in (-1, 1):
        c = side * 5.8
        solid(p, f.flat, [(y, u - along_half(y), u + along_half(y), c - across(y), c + across(y))
                          for y in (base, SOUTH_TOP)], SOUTH_CONCRETE)
    for y0, y1 in ((deck + 31, deck + 38), (deck + 99.5, deck + 107.5)):
        solid(p, f.flat, [(y, u - 1.6, u + 1.6, -4.4, 4.4) for y in (y0, y1)], SOUTH_CONCRETE)
    if not detail:
        return
    low, high = deck + 39, deck + 105
    for side in (-1, 1):
        w0, w1 = (side * (5.8 + across(y) + 0.02) for y in (deck + 3, SOUTH_TOP - 6))
        face(p, f.flat, [(u - 0.35, deck + 3, w0), (u + 0.35, deck + 3, w0), (u + 0.35, SOUTH_TOP - 6, w1),
                         (u - 0.35, SOUTH_TOP - 6, w1)], SHADE, (0, 0, side))
        for end in (-1, 1):
            a, b = (u + end * (along_half(y) + 0.03) for y in (low, high))
            face(p, f.flat, [(a, low, side * 5.6), (a, low, side * 6.6), (b, high, side * 6.6),
                             (b, high, side * 5.6)], WHITE, (end, 0, 0))
            if p.lod:
                continue
            for i in range(36):
                y = deck + 40 + 63 * i / 35
                x = u + end * (along_half(y) + 0.14)
                p.box(f.flat, x - 0.11, x + 0.11, y - 0.14, y + 0.14, *sorted((side * 5.75, side * 6.65)), DARK)
    for y0, y1 in ((deck + 31, deck + 38), (deck + 99.5, deck + 107.5)):
        for s in (-1, 1):  # formwork joints on the beam faces
            for y in np.arange(y0 + 1.4, y1 - 0.5, 1.4):
                face(p, f.flat, [(u + s * 1.62, y, -3.9), (u + s * 1.62, y, 3.9), (u + s * 1.62, y + 0.07, 3.9),
                                 (u + s * 1.62, y + 0.07, -3.9)], SHADE, (s, 0, 0))
    for side in (-1, 1):
        for du in (-1.2, 1.2):
            p.beam(f.flat(u + du, SOUTH_TOP, side * 5.8), f.flat(u + du, SOUTH_TOP + 3.2, side * 5.8),
                   0.12 if p.lod == 0 else 0.3, DARK, 3)
        p.box(f.flat, u - 0.25, u + 0.25, SOUTH_TOP, SOUTH_TOP + 0.4, side * 5.8 - 0.25, side * 5.8 + 0.25, LIGHT)
    pole = f.flat(u, SOUTH_TOP + 6, 5.8)
    p.beam(f.flat(u, SOUTH_TOP, 5.8), pole, 0.16, GREY, 4)
    sheet(p, f.flat, u + 0.1, u + 3.0, SOUTH_TOP + 5.0, SOUTH_TOP + 6.0, 5.8, TEAL)
    sheet(p, f.flat, u + 0.1, u + 3.0, SOUTH_TOP + 4.0, SOUTH_TOP + 5.0, 5.8, "landmark_gold")
    if p.lod:
        return
    y = deck + 107.5
    for s in (-1, 1):
        for h in (0.6, 1.15):
            p.beam(f.flat(u + s * 1.5, y + h, -3.9), f.flat(u + s * 1.5, y + h, 3.9), 0.07, DARK, 3)
        for w in np.linspace(-3.6, 3.6, 7):
            p.beam(f.flat(u + s * 1.5, y, w), f.flat(u + s * 1.5, y + 1.15, w), 0.07, DARK, 3)
    for side in (-1, 1):  # cameras on the column faces
        p.box(f.flat, u + 2.45, u + 3.0, deck + 14, deck + 14.35, side * 5.8 - 0.18, side * 5.8 + 0.18, DARK)


def south_stays(p, f):
    """Two near-harp planes of twin white ropes, each opening into a V of two sockets."""
    deck = f.deck(SOUTH_PYLON)
    picks = {0: range(36), 1: range(0, 36, 2), 2: range(2, 36, 5)}[p.lod]
    for side in (-1, 1):
        for back, near, far in SOUTH_FANS:
            ties = []
            for i in picks:
                t = i / 35
                u = SOUTH_PYLON + back * (near + (far - near) * t)
                top = np.array(f.flat(SOUTH_PYLON + back * 2.35, deck + 40 + 63 * t, side * 6.3))
                foot = np.array(f(u, 0.35, side * 7.45))
                if p.lod:
                    p.beam(tuple(foot), tuple(top), 0.22 if p.lod == 1 else 0.55, WHITE, 3)
                    continue
                run = (top - foot) / np.linalg.norm(top - foot)
                for s in (-1, 1):
                    off = np.array((0, 0, 0.13 * s))
                    socket = np.array(f(u + s * 1.22, 0.35, side * 7.45))
                    split = foot + run * 6.0 + off
                    p.beam(tuple(split), tuple(top + off), 0.11, WHITE, 3)
                    p.beam(tuple(socket), tuple(split), 0.11, WHITE, 3)
                    p.box(f, u + s * 1.22 - 0.3, u + s * 1.22 + 0.3, 0, 0.5,
                          *sorted((side * 7.27, side * 7.65)), DARK, skip="u")
                ties.append((foot, top))
            for k, ((foot, top), (next_foot, next_top)) in enumerate(zip(ties, ties[1:])):
                if k % 4 > 1:  # rods come in pairs: a third of the way up, straight down to the neighbour
                    continue
                a = foot + (top - foot) * 0.22
                along = lambda v: (v - next_foot)[[0, 2]] @ (next_top - next_foot)[[0, 2]]
                b = next_foot + (next_top - next_foot) * (along(a) / along(next_top))
                p.beam(tuple(a), tuple(b), 0.08, DARK, 3)


def south_lamp(p, f, u, w, y=0.14):
    """Double bracket with one luminaire above the other and a round floodlight; reaches to the middle."""
    inward = -math.copysign(1, w)
    p.beam(f(u, y, w), f(u, y + 10.6, w), 0.22, GREY, 6 if p.lod == 0 else 3)
    for h, reach in ((11.2, 1.9), (10.5, 1.5)) if p.lod == 0 else ((11.2, 1.9),):
        p.beam(f(u, h - 0.7, w), f(u, h, w + inward * reach), 0.09, GREY, 3)
        tip = w + inward * (reach + 0.25)
        p.box(f, u - 0.17, u + 0.17, h - 0.1, h + 0.08, *sorted((tip - 0.35, tip + 0.35)), LIGHT)
    if p.lod == 0:
        p.box(f, u - 0.28, u + 0.28, y + 9.0, y + 9.55, *sorted((w + inward * 0.15, w + inward * 0.7)), METAL)
        p.box(f, u - 0.2, u + 0.2, y + 8.9, y + 9.0, *sorted((w + inward * 0.23, w + inward * 0.62)), LIGHT)


def south_approaches(p, ramp_only=False):
    """The two road viaducts over the right bank: deck, box girder, two columns under a cross head."""
    for f, side in SOUTH_ROADS:
        end = f.length
        out = lambda v: side * v  # v > 0 towards the footway
        slab(p, f, 0, end, out(-5.15), out(7.05), -0.35, 0, CONCRETE, top=ASPHALT)
        slab(p, f, 0, end, out(5.15), out(7.05), 0.004, 0.14, CONCRETE, top=PAVING)
        low = next(u for u in np.arange(0, end, 5.0) if f.deck(u) - f.ground(u) > 3.6)
        embankment(p, f, 0, low, 6.2, BALLAST)
        loft(p, f, [(out(-3.6), -2.0), (out(4.4), -2.0), (out(4.4), -0.36), (out(-3.6), -0.36)], low, end,
             CONCRETE)
        for u in stations(low + 8, end - 8, 40.0 if p.lod < 2 else 80.0):
            foot = f.ground(u) - 3
            head = f.deck(u) - 2.0
            if p.lod == 2:
                column(p, f, block(u - 0.8, u + 0.8, out(-1.4), out(2.2)), foot, head, CONCRETE)
                continue
            for v in (-2.6, 3.4):
                column(p, f, block(u - 0.8, u + 0.8, out(v) - 0.8, out(v) + 0.8), foot,
                       head if ramp_only else head - 0.9, CONCRETE)
            if not ramp_only:  # cross head
                solid(p, f.flat, [(y, u - 0.9, u + 0.9, *sorted((out(-4.4), out(5.4)))) for y in (head - 0.9, head)],
                      CONCRETE)
        if ramp_only or p.lod == 2:
            continue
        lanes(p, f, 0, end, -4.85, 4.85, 3, 1)
        for v, back in ((5.0, 0.14), (-5.0, -0.14)):
            guardrail(p, f, 0, end, out(v), out(back), post=8.0)
        rail(p, f, 0, end, out(6.92), height=1.1, step=6.0, mat=GREY, y=0.14)
        for u in stations(20, end - 40, 38.0) if p.lod == 0 else ():
            south_lamp(p, f, u, out(6.55))


def south_metro_ramp(p, f, furnished=True):
    """The tracks leave the main deck on their own viaduct and dive into a portal."""
    ground = f.ground(SOUTH_RAMP)
    height = lambda u: float(np.interp(u, (SOUTH_RAMP, 0), (ground + 0.4, f.deck(0))))
    low = lambda u: height(u) - f.deck(u)
    ring = lambda w0, w1, y0, y1: lambda u: [(w0, low(u) + y0), (w1, low(u) + y0), (w1, low(u) + y1),
                                             (w0, low(u) + y1)]
    step = (20, 40, 85)[p.lod]
    deck = lambda u: [*ring(-5.6, 5.6, -0.35, 0)(u)[:2], (5.6, low(u), BALLAST), (-5.6, low(u))]
    loft(p, f, deck, SOUTH_RAMP, 0, CONCRETE, step=step)
    for side in (-1, 1):
        loft(p, f, ring(*sorted((side * 5.25, side * 5.6)), 0.0, 1.1), SOUTH_RAMP, 0, SHADE, step=step)
    for u in stations(SOUTH_RAMP + 30, -12, 28.0):
        if height(u) - f.ground(u) > 3:
            solid(p, f.flat, [(y, u - 1.0, u + 1.0, -2.2, 2.2) for y in (f.ground(u) - 3, height(u) - 0.36)],
                  CONCRETE)
    mouth, back = SOUTH_RAMP + 6, SOUTH_RAMP - 14
    loft(p, f, ring(-5.6, 5.6, -(height(SOUTH_RAMP) - ground) - 3, -0.36), back, SOUTH_RAMP, CONCRETE, step=step)
    y0, y1 = ground - 3, height(SOUTH_RAMP) + 5.4
    solid(p, f.flat, [(y0, back, mouth, -8, 8, -5.6, 5.6), (y1, back, mouth, -8, 8, -5.6, 5.6),
                      (y1, back, mouth, -8, 8), (y1 + 1.4, back, mouth, -8, 8)], CONCRETE)
    for u, mat, out in ((back + 0.4, DARK, 1), (back + 0.01, CONCRETE, -1)):  # the tunnel is closed behind
        face(p, f.flat, [(u, y0, -5.6), (u, y0, 5.6), (u, y1, 5.6), (u, y1, -5.6)], mat, (out, 0, 0))
    if furnished and p.lod < 2:
        track = lambda u, y, w: f(u, low(u) + y, w)
        south_track(p, track, np.linspace(back + 0.5, 0, 14).tolist())


def pivdennyi(lod):
    f, p = AXES["pivdennyi"], Part("pivdennyi", lod)
    south_deck(p, f)
    south_girder(p, f)
    south_abutments(p, f)
    for u in SOUTH_PIERS:
        south_pier(p, f, u)
    south_pier(p, f, SOUTH_PYLON, big=True)
    south_pylon(p, f, detail=lod < 2)
    south_stays(p, f)
    south_approaches(p)
    south_metro_ramp(p, f)
    if lod < 2:
        for u in stations(16, f.length - 16, 28.5):
            for w in (-19.3, 19.3):
                south_lamp(p, f, u, w)
    return p


def pivdennyi_collider():
    f, p = AXES["pivdennyi"], Part("pivdennyi_collider", 0)
    end = f.length
    slab(p, f, 0, end, -SOUTH_HALF, SOUTH_HALF, -0.35, 0, CONCRETE)  # the only surface held to 3 cm
    p.lod = 1
    for side in (-1, 1):
        slab(p, f, 0, end, side * 17.9, side * SOUTH_HALF, 0, 0.14, CONCRETE)
        slab(p, f, 0, end, side * 5.6, side * 7.0, 0, 2.2, CONCRETE)
    slab(p, f, SOUTH_STEEL, SOUTH_ENDS[1], -6.35, 6.35, 5.1, 5.75, CONCRETE)
    for u0, u1 in ((SOUTH_ENDS[0], SOUTH_STEEL), (SOUTH_STEEL, SOUTH_ENDS[1])):
        slab(p, f, u0, u1, -14.5, 14.5, -girder_depth(u1), -0.35, CONCRETE)
    south_abutments(p, f)
    for u in SOUTH_PIERS:
        south_pier(p, f, u)
    south_pier(p, f, SOUTH_PYLON, big=True)
    south_pylon(p, f, detail=False)
    south_approaches(p, ramp_only=True)
    south_metro_ramp(p, f, furnished=False)
    return p


AXES = {
    "havanskyi": havanskyi_axis(),
    "pivdennyi": south_axis(),
    "pivnichnyi": pivnichnyi_axis(),
}
for _axis in (*AXES.values(), *(road for road, _ in SOUTH_ROADS)):  # no axis may fold back on itself
    _step = np.diff(_axis.xz, axis=0)
    assert ((_step[1:] * _step[:-1]).sum(1) > 0).all(), _axis.name

MODELS = {
    "havanskyi": (havanskyi, havanskyi_collider),
    "pivdennyi": (pivdennyi, pivdennyi_collider),
    "pivnichnyi": (pivnichnyi, pivnichnyi_collider),
}
