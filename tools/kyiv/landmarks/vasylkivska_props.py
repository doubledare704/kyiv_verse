"""Street furniture of Velyka Vasylkivska south (Fizkultury to Metro Palats Ukraina):
- Street kiosks (yellow ПРЕССА near #76, white/blue КВІТИ ЦІЛОДОБОВО & yellow mini kiosk near #90,
  ПРОДУКТИ ХАРЧУВАННЯ / Espresso near #94)
- Metro Palats Ukraina underpass stair entrances with blue-and-lit М signs
- Stone bollards along Toronto-Kyiv plaza & side-street corners
- Light boxes along the kerb
- Sidewalk square tree-pit borders
- Silver metal pedestrian guardrails near Ivan Fedorov corner

Positions come from vasylkivska_plan.json, written by tools/kyiv/vasylkivska_street.py.
"""

from functools import cache
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from kit import WORLD, Frame, Part, ground
from khreshchatyk_kit import AWNING, BLACK, BRASS, GLASS_PANE, LIT, SKY, WHITE
from maidan import BLUE, GRANITE, METAL, STEEL, YELLOW

PLAN_PATH = Path(__file__).parent / "vasylkivska_plan.json"
STONE, SHADE = "landmark_stone_light", "landmark_stone_shade"
METRO_PALATS = [(-298.0, 2690.0), (-398.0, 2465.0)]


def _plan():
    if not PLAN_PATH.exists():
        return dict(boxes=[], kiosks=[], bollards=[], plaza_bollards=[], tree_pits=[], lamps=[], stairs=[], guardrails=[])
    return json.loads(PLAN_PATH.read_text())


@cache
def _paving():
    path = WORLD / "kyiv_vasylkivska_south_collider.glb"
    if not path.exists():
        return None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    loaded = [o for o in bpy.data.objects if o not in before]
    points, faces = [], []
    for obj in loaded:
        if obj.type == "MESH":
            base = len(points)
            points += [obj.matrix_world @ v.co for v in obj.data.vertices]
            faces += [[base + i for i in f.vertices] for f in obj.data.polygons]
        bpy.data.objects.remove(obj)
    return BVHTree.FromPolygons(points, faces) if points and faces else None


def street(x, z):
    """Height of the baked footway or roadway, falling back to grid_0_1 terrain."""
    tree = _paving()
    if tree is not None:
        hit = tree.ray_cast(Vector((x, -z, 500)), Vector((0, 0, -1)))[0]
        if hit:
            return hit.z
    return ground(x, z)


def pad(p, frame, u0, u1, w0, w1, lift, mat):
    ring = [frame.plan(u, w) for u, w in ((u0, w1), (u1, w1), (u1, w0), (u0, w0))]
    p.face([(x, street(x, z) + lift, z) for x, z in ring], mat)


def at(x, z, facing, y=None):
    d = math.hypot(*facing) or 1.0
    fx, fz = facing[0] / d, facing[1] / d
    return Frame((x, z), (x + fz, z - fx), street(x, z) if y is None else y)


def tree_pit_border(p, x, z, dx, dz):
    """Crisp square granite curb border around a grassy sidewalk tree pit."""
    if p.lod == 2:
        return
    f = at(x, z, (dx, dz))
    half = 0.90
    rim = 0.12
    lift = 0.06
    for u0, u1, w0, w1 in (
        (-half, half, half - rim, half),
        (-half, half, -half, -half + rim),
        (-half, -half + rim, -half + rim, half - rim),
        (half - rim, half, -half + rim, half - rim),
    ):
        pad(p, f, u0, u1, w0, w1, lift, STONE)


def underpass(p, low, high, half, way_id=0):
    """Metro Palats Ukraina underpass stair between granite parapets with blue/lit М sign."""
    f = Frame(high, low, 0)
    n = f.length
    if n < 1.0:
        return
    if p.lod < 2:
        steps = round(n / 0.42) if p.lod == 0 else 5
        for i in range(steps):
            a, b = n * i / steps, n * (i + 1) / steps
            shade = SHADE if i < steps * 0.22 else GRANITE if i < steps * 0.5 else BLACK
            pad(p, f, a, b, -half, half, 0.03, shade)
            if p.lod == 0 and i < steps * 0.75:
                pad(p, f, a, a + 0.07, -half, half, 0.045, STONE if i < steps * 0.35 else SHADE)
    for u0, u1, w0, w1 in (
        (-0.2, n + 0.35, -half - 0.35, -half),
        (-0.2, n + 0.35, half, half + 0.35),
        (n, n + 0.35, -half, half),
    ):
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
        p.box(f, -0.24, -0.16, y, y + 2.95, half + 0.66, half + 0.74, STEEL, "u")
        p.box(f, -0.27, -0.13, y + 2.25, y + 2.95, half + 0.35, half + 1.05, BLUE, "")
        if p.lod == 0 and min(math.dist(low, m) for m in METRO_PALATS) < 55:
            for u, w, g in (
                (-0.28, half + 0.7, Frame(f.plan(0), f.plan(0, 1))),
                (-0.12, half + 0.7, Frame(f.plan(0, 1), f.plan(0))),
            ):
                x, z = f.plan(u, w)
                p.text("М", Frame((x, z), (x + g.u[0], z + g.u[1])), 0, y + 2.36, 0.44, LIT, 0, 0.01)


def kiosk(p, x, z, dx, dz, kind="pressa"):
    """Street kiosks styled from the Velyka Vasylkivska reference photos."""
    f = at(x, z, (dx, dz))
    if kind == "pressa":
        w, d, top = 2.0, 1.15, 2.55
        base_mat, frieze_mat, sign, sign_mat = YELLOW, YELLOW, "ПРЕССА", BLACK
    elif kind == "flowers":
        w, d, top = 2.9, 1.35, 2.75
        base_mat, frieze_mat, sign, sign_mat = WHITE, BLUE, "КВІТИ ЦІЛОДОБОВО", WHITE
    elif kind == "yellow_mini":
        w, d, top = 1.65, 1.1, 2.45
        base_mat, frieze_mat, sign, sign_mat = STEEL, YELLOW, "", BLACK
    else:  # espresso / ПРОДУКТИ ХАРЧУВАННЯ
        w, d, top = 3.2, 1.35, 2.75
        base_mat, frieze_mat, sign, sign_mat = WHITE, BLACK, "ПРОДУКТИ · ESPRESSO", LIT

    p.box(f, -w, w, -0.35, 0.78, -d, d, base_mat, "u")
    p.box(f, -w + 0.06, w - 0.06, 0.78, 2.22, -d + 0.06, d - 0.06, GLASS_PANE, "tu")
    p.box(f, -w - 0.14, w + 0.14, 2.22, top, -d - 0.14, d + 0.14, frieze_mat, "")
    if p.lod == 2:
        return
    p.box(f, -w - 0.24, w + 0.24, top, top + 0.08, -d - 0.24, d + 0.24, WHITE if kind == "flowers" else BRASS, "")
    if p.lod:
        return
    for side in (d, -d):
        for i in range(5):
            u = -w + 0.06 + (2 * w - 0.12) * i / 4
            p.box(f, u, u + 0.05, 0.78, 2.22, side - 0.05, side + 0.02, WHITE if kind in ("flowers", "espresso") else BLACK, "tu")
    p.box(f, -0.75, 0.75, 0.78, 0.85, d, d + 0.26, METAL, "")
    if sign:
        p.text(sign, f, 0, 2.34, 0.20, sign_mat, 0.03, d + 0.16)


def light_box(p, x, z, dx, dz):
    f = at(x, z, (dx, dz))
    p.box(f, -0.68, 0.68, 0.55, 2.55, -0.12, 0.12, BLACK, "")
    p.box(f, -0.32, 0.32, -0.2, 0.55, -0.09, 0.09, STEEL, "tu")
    if p.lod == 2:
        return
    for side, mats in ((0.13, (SKY, YELLOW)), (-0.13, (AWNING, WHITE))):
        ends = (-0.58, 0.58) if side > 0 else (0.58, -0.58)
        for a, b, mat in ((0.65, 1.75, mats[0]), (1.75, 2.45, mats[1])):
            p.face([f(ends[0], a, side), f(ends[1], a, side), f(ends[1], b, side), f(ends[0], b, side)], mat)


def corner_bollard(p, x, z):
    if p.lod == 2:
        return
    y = street(x, z)
    p.lathe(x, z, [(0.26, y - 0.08), (0.26, y + 0.12), (0.19, y + 0.30), (0.08, y + 0.38), (0.01, y + 0.40)], 8 if p.lod == 0 else 5, STONE)


def plaza_bollard(p, x, z):
    """Short beveled granite bollard matching the Toronto-Kyiv plaza entrance."""
    if p.lod == 2:
        return
    y = street(x, z)
    f = Frame((x, z), (x + 1, z), y)
    p.box(f, -0.13, 0.13, -0.1, 0.72, -0.13, 0.13, STONE, "u")
    if p.lod == 0:
        p.box(f, -0.11, 0.11, 0.72, 0.80, -0.11, 0.11, SHADE, "")


def guardrail(p, start, end):
    """Silver metal pedestrian guardrail matching the Ivan Fedorov corner photo."""
    f = Frame(start, end, 0)
    n = f.length
    if n < 0.8:
        return
    panels = max(1, round(n / 2.2))
    for i in range(panels + 1):
        u = n * i / panels
        y = street(*f.plan(u, 0))
        p.box(f, u - 0.03, u + 0.03, y - 0.15, y + 0.96, -0.03, 0.03, METAL, "u")
    for i in range(panels):
        a, b = n * i / panels, n * (i + 1) / panels
        y = street(*f.plan((a + b) / 2, 0))
        p.box(f, a, b, y + 0.90, y + 0.96, -0.025, 0.025, METAL, "")
        p.box(f, a, b, y + 0.18, y + 0.23, -0.02, 0.02, METAL, "")
        if p.lod == 0:
            # Simple vertical pickets between top and bottom rails
            for k in range(1, 5):
                u = a + (b - a) * k / 5
                p.box(f, u - 0.015, u + 0.015, y + 0.23, y + 0.90, -0.015, 0.015, METAL, "tu")


def section(name, north, south):
    inside = lambda spot: north <= spot[1] < south

    def build(lod):
        plan = _plan()
        p = Part(f"{name}_lod{lod}", lod, 11)
        for row in plan["tree_pits"]:
            if inside(row):
                tree_pit_border(p, *row)
        for row in plan["stairs"]:
            if inside(row[0]):
                underpass(p, *row)
        for row in plan["kiosks"]:
            if inside(row):
                kiosk(p, *row)
        for row in plan["boxes"]:
            if inside(row):
                light_box(p, *row)
        for spot in plan["bollards"]:
            if inside(spot):
                corner_bollard(p, *spot)
        for spot in plan["plaza_bollards"]:
            if inside(spot):
                plaza_bollard(p, *spot)
        for seg in plan["guardrails"]:
            if inside(seg[0]):
                guardrail(p, *seg)
        return p

    def collide():
        plan = _plan()
        p = Part(f"{name}_collider", 2)
        for row in plan["stairs"]:
            if inside(row[0]):
                underpass(p, *row)
        for row in plan["kiosks"]:
            if inside(row):
                kiosk(p, *row)
        for x, z, dx, dz in plan["boxes"]:
            if inside((x, z)):
                p.box(at(x, z, (dx, dz)), -0.68, 0.68, -0.3, 2.55, -0.12, 0.12, BLACK, "u")
        for seg in plan["guardrails"]:
            if inside(seg[0]):
                guardrail(p, *seg)
        return p

    return build, collide


MODELS = {
    "vv_props_north": section("vv_props_north", 1420, 1960),
    "vv_props_mid": section("vv_props_mid", 1960, 2360),
    "vv_props_south": section("vv_props_south", 2360, 2800),
}
