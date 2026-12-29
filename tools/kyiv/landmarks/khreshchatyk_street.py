"""Street furniture of Khreshchatyk, Velyka Vasylkivska and Baseina: tree grates, underpass stairs, kiosks, light boxes, garlands,
the flag circle on European Square and the skylight on Bessarabska.

Positions come from khreshchatyk_plan.json, which khreshchatyk.py writes next to the baked ground.
"""

from functools import cache
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from kit import WORLD, Frame, Part, circle, ground, offset
from khreshchatyk_kit import AWNING, BLACK, BRASS, GLASS_PANE, LIT, SKY, WHITE, plan
from maidan import BLUE, GRANITE, METAL, STEEL, YELLOW, flag

PLAN = json.loads((Path(__file__).parent / "khreshchatyk_plan.json").read_text())
STONE, SHADE = "landmark_stone_light", "landmark_stone_shade"
METRO = [(-593, 621), (-655, 600), (-655, 630)]  # Ploshcha Ukrainskykh Heroiv
FLAGPOLES = [(166.6, -896.3), (170.6, -900.8), (-279.5, -116.2), (-270.2, -157.8)]


@cache
def _paving():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(WORLD / "kyiv_khreshchatyk_collider.glb"))
    loaded = [o for o in bpy.data.objects if o not in before]
    points, faces = [], []
    for obj in loaded:
        if obj.type == "MESH":
            base = len(points)
            points += [obj.matrix_world @ v.co for v in obj.data.vertices]
            faces += [[base + i for i in f.vertices] for f in obj.data.polygons]
        bpy.data.objects.remove(obj)
    return BVHTree.FromPolygons(points, faces)


def street(x, z):
    """Height of the baked footway or roadway, or of the terrain beyond it."""
    hit = _paving().ray_cast(Vector((x, -z, 500)), Vector((0, 0, -1)))[0]
    return hit.z if hit else ground(x, z)


def pad(p, frame, u0, u1, w0, w1, lift, mat):
    """Flat piece draped on the paving by its corners."""
    ring = [frame.plan(u, w) for u, w in ((u0, w1), (u1, w1), (u1, w0), (u0, w0))]
    p.face([(x, street(x, z) + lift, z) for x, z in ring], mat)


def at(x, z, facing, y=None):
    """Frame centered on a spot whose front looks along a plan direction."""
    d = math.hypot(*facing)
    fx, fz = facing[0] / d, facing[1] / d
    return Frame((x, z), (x + fz, z - fx), street(x, z) if y is None else y)


def grate(p, x, z):
    if p.lod == 2:
        return
    f = at(x, z, (0.98, 0.21))
    pad(p, f, -0.8, 0.8, -0.8, 0.8, 0.025, STEEL)
    if p.lod:
        return
    for a, b, c, d in ((-0.9, 0.9, 0.78, 0.9), (-0.9, 0.9, -0.9, -0.78), (-0.9, -0.78, -0.78, 0.78), (0.78, 0.9, -0.78, 0.78)):
        pad(p, f, a, b, c, d, 0.045, SHADE)
    y = street(x, z) + 0.05
    for i in range(12):
        t = math.tau * i / 12
        c, s = math.cos(t), math.sin(t)
        q = lambda r, w: (x + r * c - w * s, y, z + r * s + w * c)
        p.face([q(0.34, 0.03), q(0.7, 0.05), q(0.7, -0.05), q(0.34, -0.03)], BLACK)


def underpass(p, low, high, half):
    """Open stair between granite parapets.

    shortcut: the flight is drawn on the paving and only darkens towards its foot; cutting the terrain
    is needed before the underpass can be entered.
    """
    f = Frame(high, low, 0)
    n = f.length
    if p.lod < 2:
        steps = round(n / 0.42) if p.lod == 0 else 5
        for i in range(steps):
            a, b = n * i / steps, n * (i + 1) / steps
            shade = SHADE if i < steps * 0.22 else GRANITE if i < steps * 0.5 else BLACK
            pad(p, f, a, b, -half, half, 0.03, shade)
            if p.lod == 0 and i < steps * 0.75:
                pad(p, f, a, a + 0.07, -half, half, 0.045, STONE if i < steps * 0.35 else SHADE)
    for u0, u1, w0, w1 in ((-0.2, n + 0.35, -half - 0.35, -half), (-0.2, n + 0.35, half, half + 0.35), (n, n + 0.35, -half, half)):
        spans = max(1, round((u1 - u0) / 3))
        for i in range(spans):
            a, b = u0 + (u1 - u0) * i / spans, u0 + (u1 - u0) * (i + 1) / spans
            y = street(*f.plan((a + b) / 2, (w0 + w1) / 2))
            p.box(f, a, b, y - 0.5, y + 0.95, w0, w1, GRANITE, "u")
            if p.lod == 0:
                p.box(f, a, b, y + 0.95, y + 1.07, w0 - 0.06, w1 + 0.06, STONE, "")
                if u1 - u0 > 2:
                    side = -half - 0.02 if w0 < 0 else half + 0.02
                    p.box(f, a, b, y + 1.22, y + 1.27, side - 0.03, side + 0.03, METAL, "")
                    p.box(f, a + 0.1, a + 0.15, y + 1.07, y + 1.22, side - 0.02, side + 0.02, METAL, "tu")
    if p.lod < 2:
        y = street(*f.plan(-0.2, half + 0.7))
        p.box(f, -0.24, -0.16, y, y + 2.9, half + 0.66, half + 0.74, STEEL, "u")
        p.box(f, -0.27, -0.13, y + 2.2, y + 2.9, half + 0.35, half + 1.05, BLUE, "")
        if p.lod == 0 and min(math.dist(low, m) for m in METRO) < 26:
            for u, w, g in ((-0.28, half + 0.7, Frame(f.plan(0), f.plan(0, 1))), (-0.12, half + 0.7, Frame(f.plan(0, 1), f.plan(0)))):
                x, z = f.plan(u, w)
                p.text("М", Frame((x, z), (x + g.u[0], z + g.u[1])), 0, y + 2.32, 0.42, LIT, 0, 0.01)


def kiosk(p, x, z, dx, dz):
    """Souvenir kiosk: dark polished granite, brass glazing bars, lit frieze."""
    f = at(x, z, (dx, dz))
    w, d, top = 2.2, 1.3, 2.75
    p.box(f, -w, w, -0.4, 0.75, -d, d, GRANITE, "u")
    p.box(f, -w + 0.06, w - 0.06, 0.75, 2.3, -d + 0.06, d - 0.06, GLASS_PANE, "tu")
    p.box(f, -w - 0.12, w + 0.12, 2.3, top, -d - 0.12, d + 0.12, BLACK, "")
    if p.lod == 2:
        return
    p.box(f, -w - 0.3, w + 0.3, top, top + 0.1, -d - 0.3, d + 0.3, BRASS, "")
    p.box(f, -w + 0.5, w - 0.5, top + 0.1, top + 0.5, -d + 0.4, d - 0.4, BLACK, "u")
    if p.lod:
        return
    for side in (d, -d):
        for i in range(6):
            u = -w + 0.04 + (2 * w - 0.12) * i / 5
            p.box(f, u, u + 0.05, 0.75, 2.3, side - 0.06, side + 0.02, BRASS, "tu")
        p.box(f, -w, w, 1.72, 1.77, side - 0.05, side + 0.02, BRASS, "")
    for u in (-w, w - 0.05):
        for v in (-d, 0, d - 0.05):
            p.box(f, u, u + 0.05, 0.75, 2.3, v, v + 0.05, BRASS, "tu")
    p.box(f, -0.8, 0.8, 0.75, 0.82, d, d + 0.3, METAL, "")
    p.text("УКРАЇНСЬКІ СУВЕНІРИ" if z < 330 else "ПРЕСА · КВИТКИ", f, 0, 2.41, 0.22, LIT, 0.04, d + 0.15)


def light_box(p, x, z, dx, dz):
    f = at(x, z, (dx, dz))
    p.box(f, -0.68, 0.68, 0.55, 2.55, -0.12, 0.12, BLACK, "")
    p.box(f, -0.32, 0.32, -0.2, 0.55, -0.09, 0.09, STEEL, "tu")
    if p.lod == 2:
        return
    for side, mats in ((0.13, (SKY, YELLOW)), (-0.13, (AWNING, WHITE))):
        ends = ((-0.58, 0.58) if side > 0 else (0.58, -0.58))
        for a, b, mat in ((0.65, 1.75, mats[0]), (1.75, 2.45, mats[1])):
            p.face([f(ends[0], a, side), f(ends[1], a, side), f(ends[1], b, side), f(ends[0], b, side)], mat)


def bollard(p, x, z):
    if p.lod == 2:
        return
    y = street(x, z)
    p.lathe(x, z, [(0.27, y - 0.1), (0.27, y + 0.12), (0.2, y + 0.3), (0.08, y + 0.39), (0.01, y + 0.4)], 8 if p.lod == 0 else 5, STONE)


def garlands(lamps):
    """Pairs of facing lamps about 60 m apart along the street."""
    chosen = []
    for a in lamps:
        best = None
        for b in lamps:
            span = math.dist(a, b)
            # The street runs within 25 degrees of south there, so a square crossing is mostly east.
            if b[0] > a[0] and 27.5 < span < 33 and abs(b[1] - a[1] - 0.24 * (b[0] - a[0])) < 5 and (best is None or span < best[0]):
                best = span, b
        if best and all(math.dist(a, c) > 55 for c, _ in chosen):
            chosen.append((a, best[1]))
    return chosen


def garland(p, a, b):
    if p.lod == 2:
        return
    ya, yb = street(*a) + 7.3, street(*b) + 7.3
    n = 26 if p.lod == 0 else 8
    at_ = lambda t: (a[0] + (b[0] - a[0]) * t, ya + (yb - ya) * t - 1.1 * 4 * t * (1 - t), a[1] + (b[1] - a[1]) * t)
    for i in range(n):
        p.beam(at_(i / n), at_((i + 1) / n), 0.025, STEEL, 3)
        if p.lod == 0 and i:
            x, y, z = at_(i / n)
            f = Frame((x, z), (x + 1, z), y)
            p.box(f, -0.08, 0.08, -0.24, -0.04, -0.08, 0.08, LIT, "")
    if p.lod:
        return
    # Star in the middle, as in the winter photographs.
    x, y, z = at_(0.5)
    d = math.dist(a, b)
    f = Frame((x, z), (x + (b[0] - a[0]) / d, z + (b[1] - a[1]) / d), y - 1.0)
    ring = [(math.cos(math.tau * i / 16 + math.pi / 2) * r, math.sin(math.tau * i / 16 + math.pi / 2) * r)
            for i, r in enumerate([0.95, 0.3] * 8)]
    for sign in (1, -1):
        pts = [f(u * sign, v, 0.04 * sign) for u, v in ring]
        for i in range(16):
            p.face([f(0, 0, 0.04 * sign), pts[i], pts[(i + 1) % 16]], LIT)


def flagpole(p, x, z, height, country=True):
    y = street(x, z)
    n = [8, 5, 3][p.lod]
    p.lathe(x, z, [(0.085, y - 0.3), (0.06, y + height), (0.01, y + height + 0.05)], n, METAL)
    size = height * 0.14
    f = Frame((x, z), (x + 0.93, z + 0.36))
    if country:
        flag(p, x, z, y + height - size * 1.05, size, f)
        return
    # European flag: a blue cloth with its ring of stars.
    long = size * 1.5
    cloth = [f(0.05, y + height - size * 1.05), f(long, y + height - size * 1.2), f(long, y + height - size * 0.2), f(0.05, y + height - 0.05)]
    p.face(cloth, BLUE)
    p.face(cloth[::-1], BLUE)
    if p.lod == 0:
        for i in range(12):
            t = math.tau * i / 12
            u, v = long / 2 + 0.3 * size * math.cos(t), y + height - size * 0.62 + 0.3 * size * math.sin(t)
            for w in (0.012, -0.012):
                q = [f(u + a * (1 if w > 0 else -1), v + b, w) for a, b in ((-0.045, -0.045), (0.045, -0.045), (0.045, 0.045), (-0.045, 0.045))]
                p.face(q, YELLOW)


def flag_circle(p):
    """Round plinth in the middle of European Square with its mast and sixteen flags."""
    ring = plan(1354917764)
    cx, cz = [sum(c) / len(ring) for c in zip(*ring)]
    y = max(street(x, z) for x, z in ring)
    n = [32, 16, 8][p.lod]
    p.lathe(cx, cz, [(4.9, y - 1.2), (4.9, y + 0.28), (4.45, y + 0.28), (4.45, y + 0.5)], n, GRANITE, smooth=False)
    p.cap(circle(cx, cz, 4.45, n), y + 0.5, STONE)
    p.lathe(cx, cz, [(0.9, y + 0.5), (0.8, y + 1.3), (0.32, y + 1.4), (0.17, y + 16)], max(6, n // 2), METAL)
    globe = [(1.25 * math.sin(math.pi * k / 8), y + 17.2 - 1.25 * math.cos(math.pi * k / 8)) for k in range(9)]
    p.lathe(cx, cz, globe, max(8, n // 2), SKY)
    if p.lod == 0:
        for r, h in ((1.29, 0), (1.14, 0.55), (1.14, -0.55)):
            p.lathe(cx, cz, [(r, y + 17.15 + h), (r + 0.03, y + 17.2 + h), (r, y + 17.25 + h)], 16, BRASS)
    for i in range(16):
        t = math.tau * i / 16
        flagpole(p, cx + 4.68 * math.cos(t), cz + 4.68 * math.sin(t), 8.5, country=i % 4 == 0)


def skylight(p):
    """Low glass cone over the Metrograd mall below Bessarabska Square."""
    ring = plan(661142091)
    cx, cz = [sum(c) / len(ring) for c in zip(*ring)]
    low, y = min(street(x, z) for x, z in ring), max(street(x, z) for x, z in ring)
    p.prism(ring, low - 0.5, y + 0.75, GRANITE)
    inner = offset(ring, -0.45)
    p.sweep(ring, y + 0.75, [(0, 0), (-0.45, 0.0)], STONE)
    tip = (cx, y + 2.6, cz)
    for a, b in zip(inner, inner[1:] + inner[:1]):
        p.face([(a[0], y + 0.75, a[1]), (b[0], y + 0.75, b[1]), tip], "landmark_glass_blue")
        if p.lod < 2:
            p.beam((a[0], y + 0.8, a[1]), (cx, y + 2.65, cz), 0.06, WHITE)
    if p.lod < 2:
        mid = [((a[0] + cx) / 2, (a[1] + cz) / 2) for a in inner]
        for a, b in zip(mid, mid[1:] + mid[:1]):
            p.beam((a[0], y + 1.72, a[1]), (b[0], y + 1.72, b[1]), 0.05, WHITE)


def section(name, north, south, extra=(), festive=True, west=-math.inf, east=math.inf):
    inside = lambda spot: north <= spot[1] < south and west <= spot[0] < east
    pick = lambda key: [row for row in PLAN[key] if inside(row)]
    flights = [row for row in PLAN["stairs"] if inside(row[0])]

    def build(lod):
        p = Part(f"{name}_lod{lod}", lod, 11)
        for spot in pick("grates"):
            grate(p, *spot)
        for row in flights:
            underpass(p, *row)
        for row in pick("kiosks"):
            kiosk(p, *row)
        for row in pick("boxes"):
            light_box(p, *row)
        for spot in pick("bollards"):
            bollard(p, *spot)
        for a, b in garlands(pick("lamps")) if festive else ():
            garland(p, a, b)
        for spot in filter(inside, FLAGPOLES):
            flagpole(p, *spot, 12)
        for piece in extra:
            piece(p)
        return p

    def collide():
        p = Part(f"{name}_collider", 2)
        for row in flights:
            underpass(p, *row)
        for row in pick("kiosks"):
            kiosk(p, *row)
        for x, z, dx, dz in pick("boxes"):
            p.box(at(x, z, (dx, dz)), -0.68, 0.68, -0.3, 2.55, -0.12, 0.12, BLACK, "u")
        for piece in extra:
            piece(p)
        return p

    return build, collide


MODELS = {
    "kh_street_upper": section("kh_street_upper", -950, -560, [flag_circle]),
    "kh_street_middle": section("kh_street_middle", -560, -60),
    "kh_street_lower": section("kh_street_lower", -60, 330, [skylight]),
    "kh_street_vasylkivska": section("kh_street_vasylkivska", 330, 700, festive=False, east=-300),
    "kh_street_baseina": section("kh_street_baseina", 330, 745, festive=False, west=-300),
}
