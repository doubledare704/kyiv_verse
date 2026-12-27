"""Bridge pieces on top of kit.py.

An Axis turns (u, y, w) into game metres: u runs along the bridge from its west end, w is
metres to the right of travel, y is metres above the deck. axis.flat takes absolute heights
instead (river surface is about -1). Every Part method that wants a frame accepts both.
"""

import copy
import json
import math

import numpy as np

from kit import HERE, dist, lerp, oriented, smooth_line

SURVEY = json.loads((HERE / "survey.json").read_text())
WATER = -1.0
# Largest deviation from the true curve per detail level.
TOLERANCE = {0: 0.03, 1: 0.15, 2: 0.6}


def way(name, ids):
    """Mapped ways joined end to end and ordered west to east. ids: '244104746 4335942'."""
    parts = [[tuple(p) for p in SURVEY[name]["lines"][i]] for i in ids.split()]
    line = parts.pop(0)
    while parts:
        part = min(parts, key=lambda p: min(dist(a, b) for a in (line[0], line[-1]) for b in (p[0], p[-1])))
        parts.remove(part)
        if min(dist(line[0], p) for p in (part[0], part[-1])) < min(dist(line[-1], p) for p in (part[0], part[-1])):
            line.reverse()
        if dist(line[-1], part[-1]) < dist(line[-1], part[0]):
            part.reverse()
        line += part[1:] if dist(line[-1], part[0]) < 0.5 else part
    return line if line[0][0] <= line[-1][0] else line[::-1]


def middle(*lines, n=80):
    """Centerline between parallel ways such as two carriageways."""
    even = []
    for line in lines:
        p = np.array(line)
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        at = np.linspace(0, run[-1], n)
        even.append(np.column_stack([np.interp(at, run, p[:, i]) for i in (0, 1)]))
    return [tuple(p) for p in np.mean(even, axis=0)]


class Axis:
    def __init__(self, name, points, profile, soften=12):
        """profile: [(u, absolute deck height)], soften: half length of the vertical curves."""
        self.name, self.soften, self.absolute = name, soften, False
        self.xz = np.array(smooth_line(points, 5))
        self.run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.xz, axis=0), axis=1))]
        self.length = float(self.run[-1])
        step = np.gradient(self.xz, axis=0)
        self.along = step / np.linalg.norm(step, axis=1)[:, None]
        self.profile = np.array(sorted(profile), float)

    @property
    def flat(self):
        other = copy.copy(self)
        other.absolute = True
        return other

    def deck(self, u):
        """Absolute deck height."""
        near = u + np.linspace(-self.soften, self.soften, 9)
        return float(np.interp(near, self.profile[:, 0], self.profile[:, 1]).mean())

    def plan(self, u, w=0.0):
        s = min(max(u, 0), self.length)
        x, z, dx, dz = (float(np.interp(s, self.run, v)) for v in (*self.xz.T, *self.along.T))
        size = math.hypot(dx, dz)
        dx, dz = dx / size, dz / size
        return (x + dx * (u - s) - dz * w, z + dz * (u - s) + dx * w)

    def __call__(self, u, y, w=0.0):
        x, z = self.plan(u, w)
        return (x, y if self.absolute else self.deck(u) + y, z)

    def station(self, x, z):
        """(u, w) of a game position beside the bridge."""
        us = np.linspace(0, self.length, 2000)
        at = np.array([self.plan(u) for u in us])
        u = float(us[np.argmin(np.hypot(at[:, 0] - x, at[:, 1] - z))])
        (px, pz), (qx, qz) = self.plan(u), self.plan(u, 1)
        return u, (x - px) * (qx - px) + (z - pz) * (qz - pz)

    def ground(self, u, w=0.0):
        """Terrain or riverbed-level water height under a station."""
        area = SURVEY[self.name]
        h = np.array(area["heights"])
        x, z = self.plan(u, w)
        a, b = (x - area["origin"][0]) / 30, (z - area["origin"][1]) / 30
        i, j = min(max(int(a), 0), h.shape[1] - 2), min(max(int(b), 0), h.shape[0] - 2)
        a, b = a - i, b - j
        if a + b <= 1:
            return float(h[j, i] * (1 - a - b) + h[j, i + 1] * a + h[j + 1, i] * b)
        return float(h[j + 1, i + 1] * (a + b - 1) + h[j, i + 1] * (1 - b) + h[j + 1, i] * (1 - a))

    def cuts(self, u0, u1, lod, step=None):
        """Stations where a loft needs a ring: as few as the curve allows, or every step metres."""
        if step:
            return np.linspace(u0, u1, max(1, round((u1 - u0) / step)) + 1).tolist()
        us = np.linspace(u0, u1, max(1, round((u1 - u0) / 5)) + 1)
        at = np.array([self(u, 0) for u in us])

        def split(i, j):
            if j - i < 2:
                return []
            t = ((us[i + 1 : j] - us[i]) / (us[j] - us[i]))[:, None]
            off = np.linalg.norm(at[i + 1 : j] - at[i] * (1 - t) - at[j] * t, axis=1)
            k = i + 1 + int(off.argmax())
            return [*split(i, k), k, *split(k, j)] if off.max() > TOLERANCE[lod] else []

        return [float(us[k]) for k in (0, *split(0, len(us) - 1), len(us) - 1)]


def loft(part, axis, ring, u0, u1, mat, step=None, caps="se"):
    """Run a closed cross-section along the axis.

    ring lists (w, y) or (w, y, material of the edge that starts here), in either direction, or is a
    function of u returning such a list for haunched girders and arch ribs (then give step).
    """
    shape = ring if callable(ring) else lambda u: ring
    cuts = axis.cuts(u0, u1, part.lod, step)
    first = shape(u0)
    turn = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(first, [*first[1:], first[0]])) < 0
    mats = [p[2] if len(p) > 2 else mat for p in first]
    n = len(first)
    rings = [[axis(u, p[1], p[0]) for p in shape(u)] for u in cuts]
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            quad = [a[i], b[i], b[j], a[j]]
            part.face(quad[::-1] if turn else quad, mats[i])
    if "s" in caps:
        part.face(rings[0][::-1] if turn else rings[0], mat)
    if "e" in caps:
        part.face(rings[-1] if turn else rings[-1][::-1], mat)


def slab(part, axis, u0, u1, w0, w1, y0, y1, mat, top=None, **kw):
    """Rectangular loft: decks, curbs, parapets, walls."""
    loft(part, axis, [(w0, y0), (w1, y0), (w1, y1, top or mat), (w0, y1)], u0, u1, mat, **kw)


def strip(part, axis, u0, u1, w0, w1, y, mat, step=None):
    """Flat ribbon seen from above: asphalt, ballast, lane lines."""
    cuts = axis.cuts(u0, u1, part.lod, step)
    for a, b in zip(cuts, cuts[1:]):
        part.face([axis(a, y, w1), axis(b, y, w1), axis(b, y, w0), axis(a, y, w0)], mat)


def dashes(part, axis, u0, u1, w, mark=3.0, gap=9.0, width=0.15, y=0.03, mat="landmark_marking"):
    """Broken lane line, closest level only."""
    if part.lod:
        return
    u = u0
    while u + mark < u1:
        part.face([axis(u, y, w + width / 2), axis(u + mark, y, w + width / 2),
                   axis(u + mark, y, w - width / 2), axis(u, y, w - width / 2)], mat)
        u += mark + gap


def bar(part, a, b, wide, high, mat, up=(0, 1, 0), caps=False):
    """Box-section member between two game points; high is measured towards up."""
    a, b = np.array(a, float), np.array(b, float)
    axis = (b - a) / np.linalg.norm(b - a)
    side = np.cross(axis, up)
    if np.linalg.norm(side) < 1e-3:
        side = np.cross(axis, (1, 0, 0))
    side /= np.linalg.norm(side)
    top = np.cross(side, axis)
    ring = [side * s * wide / 2 + top * t * high / 2 for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):
        j = (i + 1) % 4
        part.face([tuple(a + ring[j]), tuple(a + ring[i]), tuple(b + ring[i]), tuple(b + ring[j])], mat)
    if caps:
        part.face([tuple(b + r) for r in ring[::-1]], mat)
        part.face([tuple(a + r) for r in ring], mat)


def cable(part, a, b, size, mat, sag=0.0, n=8):
    """Round cable between two game points. sag in metres at the middle."""
    sides = 5 if part.lod == 0 else 3
    n = (n if part.lod == 0 else max(2, n // 2)) if sag else 1
    at = [np.array(lerp(a, b, i / n)) - (0, 4 * sag * i / n * (1 - i / n), 0) for i in range(n + 1)]
    for p, q in zip(at, at[1:]):
        part.beam(p, q, size, mat, sides)


def column(part, axis, plan, y0, y1, mat, top=None, taper=1.0, bottom=None):
    """Vertical shaft over a plan of (u, w) points between absolute heights; taper scales its head."""
    f = axis.flat
    ring = oriented(plan)
    cu, cw = (sum(p[i] for p in ring) / len(ring) for i in (0, 1))
    head = [(cu + (u - cu) * taper, cw + (w - cw) * taper) for u, w in ring]
    lo, hi = [f(u, y0, w) for u, w in ring], [f(u, y1, w) for u, w in head]
    for i in range(len(ring)):
        j = (i + 1) % len(ring)
        part.face([lo[i], lo[j], hi[j], hi[i]], mat)
    part.face(hi, top or mat)
    if bottom:
        part.face(lo[::-1], bottom)


def block(u0, u1, w0, w1):
    return [(u0, w0), (u1, w0), (u1, w1), (u0, w1)]


def pill(u, w0, w1, thick, n=6):
    """Pier plan with round ends upstream and downstream; n=1 gives pointed ice cutters."""
    r = thick / 2
    if n == 1:
        return [(u - r, w0 + r), (u, w0), (u + r, w0 + r), (u + r, w1 - r), (u, w1), (u - r, w1 - r)]
    ends = []
    for center, start in ((w1 - r, 0.0), (w0 + r, math.pi)):
        ends += [(u + r * math.cos(start + math.pi * i / n), center + r * math.sin(start + math.pi * i / n))
                 for i in range(n + 1)]
    return ends


def rail(part, axis, u0, u1, w, height=1.1, step=2.5, mat="landmark_metal", bars=3, y=0.0, size=0.07):
    """Open railing: posts and horizontal bars up close, only the handrail at mid range."""
    if part.lod == 2:
        return
    cuts = axis.cuts(u0, u1, part.lod)
    levels = [y + height * (i + 1) / bars for i in range(bars)] if part.lod == 0 else [y + height]
    for h in levels:
        for a, b in zip(cuts, cuts[1:]):
            part.beam(axis(a, h, w), axis(b, h, w), size, mat, 3)
    if part.lod == 0:
        for u in axis.cuts(u0, u1, 0, step):
            part.beam(axis(u, y, w), axis(u, y + height, w), size, mat, 3)


def lamp(part, axis, u, w, reach, height=9.0, mat="landmark_metal", glow="landmark_emissive", y=0.0, size=0.2):
    """Street lamp; reach is the signed length of its arm across the deck."""
    head = axis(u, y + height, w + reach)
    if part.lod < 2:
        n = 6 if part.lod == 0 else 3
        part.beam(axis(u, y, w), axis(u, y + height - 0.4, w), size, mat, n)
        part.beam(axis(u, y + height - 0.4, w), head, size * 0.7, mat, n)
    a, b = axis(u, y + height, w + reach * 0.75), axis(u, y + height, w + reach * 1.15)
    bar(part, a, b, 0.35, 0.14, glow, caps=part.lod == 0)
