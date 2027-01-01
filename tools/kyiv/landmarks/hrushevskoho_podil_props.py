"""Street furniture & retaining structures for the Hrushevskoho -> Sahaidachnoho corridor:
- Low rough-hewn dark-grey rubble granite retaining walls with flat coping slabs (Volodymyrskyi Descent)
- Mariinskyi Park / Konstytutsii Square wrought-iron fence with white rusticated piers & gilded medallions
- Pedestrian guardrails (silver circular style at Dynamo #3 & Library #1; black wrought-iron at Hotel Riviera)
- Bollards (fluted grey-blue at #28/2, metal along Volodymyrskyi Descent, terracotta at Sahaidachnoho #4)
- Square granite tree-pit borders
- Poshtova Square metro entrance signs

Positions come from tools/kyiv/landmarks/hrushevskoho_podil_plan.json.
"""

from __future__ import annotations

from functools import cache
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from kit import WORLD, Frame, Part, ground
from khreshchatyk_kit import BLACK, BRASS, LIT, WHITE
from maidan import BLUE, GRANITE, METAL, STEEL

PLAN_PATH = Path(__file__).parent / "hrushevskoho_podil_plan.json"
STONE, SHADE = "landmark_stone_light", "landmark_stone_shade"
TERRACOTTA = "landmark_roof_tile"


def _plan():
    if not PLAN_PATH.exists():
        return dict(retaining_walls=[], park_fences=[], stairs=[], metro_entries=[], bollards=[], tree_pits=[], guardrails=[])
    return json.loads(PLAN_PATH.read_text())


@cache
def _paving():
    path = WORLD / "kyiv_hrushevskoho_podil_collider.glb"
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


def street(x: float, z: float) -> float:
    tree = _paving()
    if tree is not None:
        hit = tree.ray_cast(Vector((x, -z, 500)), Vector((0, 0, -1)))[0]
        if hit:
            return hit.z
    return ground(x, z)


def _sample_segments(coords, max_len=6.0):
    pts = list(coords)
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        dist = math.hypot(b[0] - a[0], b[1] - a[1])
        if dist < 0.4:
            continue
        steps = max(1, math.ceil(dist / max_len))
        for i in range(steps):
            t0, t1 = i / steps, (i + 1) / steps
            p0 = (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0)
            p1 = (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)
            out.append((p0, p1))
    return out


def retaining_wall(p: Part, coords):
    """Low dark-grey rubble granite retaining wall (~0.95m) with flat granite coping slab."""
    for a, b in _sample_segments(coords, max_len=8.0 if p.lod == 0 else 14.0):
        f = Frame(a, b, 0)
        n = f.length
        if n < 0.5:
            continue
        ya, yb = street(*a), street(*b)
        y_lo = min(ya, yb) - 0.8
        y_hi = max(ya, yb) + 0.95
        p.box(f, 0, n, y_lo, y_hi, -0.26, 0.26, GRANITE, "u")
        if p.lod < 2:
            p.box(f, -0.02, n + 0.02, y_hi, y_hi + 0.13, -0.32, 0.32, STONE, "")


def park_fence(p: Part, coords):
    """White rusticated piers + low curb + black wrought-iron fence (Mariinskyi / Rada / Library)."""
    for a, b in _sample_segments(coords, max_len=4.5):
        f = Frame(a, b, 0)
        n = f.length
        if n < 0.6:
            continue
        ya, yb = street(*a), street(*b)
        ymid = (ya + yb) / 2
        # Low stone curb base
        p.box(f, 0, n, min(ya, yb) - 0.4, ymid + 0.42, -0.20, 0.20, WHITE, "u")
        # Pier at start
        p.box(f, -0.28, 0.28, min(ya, yb) - 0.4, ya + 2.35, -0.28, 0.28, WHITE, "u")
        if p.lod < 2:
            p.box(f, -0.34, 0.34, ya + 2.35, ya + 2.50, -0.34, 0.34, STONE, "")
        # Top & bottom iron rails
        p.box(f, 0.28, n, ymid + 1.92, ymid + 2.00, -0.04, 0.04, BLACK, "")
        p.box(f, 0.28, n, ymid + 0.60, ymid + 0.66, -0.04, 0.04, BLACK, "")
        if p.lod == 0:
            # Pickets & small gilded medallion accent in center
            cnt = max(2, int((n - 0.3) / 0.32))
            for k in range(1, cnt):
                u = 0.28 + (n - 0.28) * k / cnt
                p.box(f, u - 0.018, u + 0.018, ymid + 0.66, ymid + 1.92, -0.018, 0.018, BLACK, "tu")
            if n > 2.4:
                mid = n / 2
                p.box(f, mid - 0.14, mid + 0.14, ymid + 1.18, ymid + 1.46, -0.03, 0.03, BRASS, "")


def guardrail(p: Part, start, end, style="silver"):
    mat = METAL if style == "silver" else BLACK
    f = Frame(start, end, 0)
    n = f.length
    if n < 0.8:
        return
    panels = max(1, round(n / 2.2))
    for i in range(panels + 1):
        u = n * i / panels
        y = street(*f.plan(u, 0))
        p.box(f, u - 0.03, u + 0.03, y - 0.15, y + 0.96, -0.03, 0.03, mat, "u")
    for i in range(panels):
        a, b = n * i / panels, n * (i + 1) / panels
        y = street(*f.plan((a + b) / 2, 0))
        p.box(f, a, b, y + 0.90, y + 0.96, -0.025, 0.025, mat, "")
        p.box(f, a, b, y + 0.18, y + 0.23, -0.02, 0.02, mat, "")
        if p.lod == 0:
            for k in range(1, 5):
                u = a + (b - a) * k / 5
                p.box(f, u - 0.015, u + 0.015, y + 0.23, y + 0.90, -0.015, 0.015, mat, "tu")


def bollard(p: Part, x: float, z: float, style: str):
    if p.lod == 2:
        return
    y = street(x, z)
    if style == "fluted":
        p.lathe(x, z, [(0.24, y - 0.08), (0.24, y + 0.14), (0.20, y + 0.56), (0.22, y + 0.64), (0.01, y + 0.66)], 8 if p.lod == 0 else 5, STEEL)
    elif style == "terracotta":
        p.lathe(x, z, [(0.16, y - 0.08), (0.16, y + 0.62), (0.12, y + 0.68), (0.01, y + 0.70)], 8 if p.lod == 0 else 5, TERRACOTTA)
    else:
        p.lathe(x, z, [(0.09, y - 0.08), (0.09, y + 0.78), (0.06, y + 0.84), (0.01, y + 0.85)], 8 if p.lod == 0 else 5, GRANITE)


def tree_pit_border(p: Part, x: float, z: float, dx: float, dz: float):
    if p.lod == 2:
        return
    d = math.hypot(dx, dz) or 1.0
    f = Frame((x, z), (x + dz / d, z - dx / d), street(x, z))
    half, rim = 0.88, 0.11
    for u0, u1, w0, w1 in (
        (-half, half, half - rim, half),
        (-half, half, -half, -half + rim),
        (-half, -half + rim, -half + rim, half - rim),
        (half - rim, half, -half + rim, half - rim),
    ):
        p.box(f, u0, u1, -0.1, 0.09, w0, w1, STONE, "")


def metro_marker(p: Part, x: float, z: float, name: str):
    if p.lod == 2:
        return
    y = street(x, z)
    f = Frame((x, z), (x + 1, z), y)
    p.box(f, -0.05, 0.05, -0.2, 3.1, -0.05, 0.05, STEEL, "u")
    p.box(f, -0.08, 0.08, 2.35, 3.05, -0.36, 0.36, BLUE, "")
    if p.lod == 0:
        p.text("М", Frame((x + 0.09, z), (x + 0.09, z + 1)), 0, y + 2.46, 0.44, LIT, 0, 0.01)


def build_props(lod: int):
    plan = _plan()
    p = Part(f"hp_props_lod{lod}", lod, 11)
    for wall in plan["retaining_walls"]:
        retaining_wall(p, wall)
    for fence in plan["park_fences"]:
        park_fence(p, fence)
    for seg in plan["guardrails"]:
        guardrail(p, seg[0], seg[1], seg[2])
    for row in plan["bollards"]:
        bollard(p, row[0], row[1], row[2])
    for row in plan["tree_pits"]:
        tree_pit_border(p, *row)
    for row in plan["metro_entries"]:
        metro_marker(p, row[0], row[1], row[2])
    return p


def build_props_collider():
    plan = _plan()
    p = Part("hp_props_collider", 2)
    for wall in plan["retaining_walls"]:
        retaining_wall(p, wall)
    for fence in plan["park_fences"]:
        park_fence(p, fence)
    for seg in plan["guardrails"]:
        guardrail(p, seg[0], seg[1], seg[2])
    return p


MODELS = {
    "hp_props": (build_props, build_props_collider),
}
