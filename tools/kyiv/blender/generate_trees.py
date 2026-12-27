"""Procedural Blender vegetation library generator for Kyiv.

Builds an editable ~/Desktop/kyiv_map/kyiv_vegetation.blend and exports
Draco-compressed GLBs under public/environment/vegetation/ plus catalog.json.

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
    -P tools/kyiv/blender/generate_trees.py -- [--blend PATH] [--out DIR] [--preview DIR]

Authoring uses Blender Z-up metres; glTF export converts to game Y-up metres.
Every mesh carries:
  - COLOR_0 (linear byte vertex color for bark/foliage painterly gradients + AO)
  - _VEG (float32 VEC2: x = windBendWeight [0..1], y = leafFlutterWeight [0..1])
    so vegetation.vert keeps trunk roots pinned and distinguishes bark vs foliage
    for seasonal recoloring & winter deciduous leaf drop.
"""

import json
import math
from pathlib import Path
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parents[3]
DEFAULT_BLEND = Path.home() / "Desktop/kyiv_map/kyiv_vegetation.blend"
DEFAULT_OUT = REPO / "public/environment/vegetation"
DEFAULT_PREVIEW = REPO / "docs/environment/blender"


def srgb_to_linear(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    vals = []
    for i in (0, 2, 4):
        c = int(h[i : i + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (vals[0], vals[1], vals[2])


def mix_rgb(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    t = max(0.0, min(1.0, t))
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def scale_rgb(c: tuple[float, float, float], s: float) -> tuple[float, float, float]:
    return (min(1.0, max(0.0, c[0] * s)), min(1.0, max(0.0, c[1] * s)), min(1.0, max(0.0, c[2] * s)))


SPECIES = [
    {
        "id": "chestnut",
        "uk": "Каштан",
        "evergreen": False,
        "bark": "#4f4339",
        "leaf_base": "#3b6b32",
        "leaf_tip": "#679647",
        "height": 14.5,
        "crown_r": 5.8,
        "trunk_r": 0.40,
        "shape": "broad_dome",
    },
    {
        "id": "linden",
        "uk": "Липа",
        "evergreen": False,
        "bark": "#534a42",
        "leaf_base": "#447238",
        "leaf_tip": "#74a14d",
        "height": 13.5,
        "crown_r": 5.2,
        "trunk_r": 0.36,
        "shape": "dense_oval",
    },
    {
        "id": "maple",
        "uk": "Клен",
        "evergreen": False,
        "bark": "#4b4640",
        "leaf_base": "#3f6934",
        "leaf_tip": "#6f9948",
        "height": 13.0,
        "crown_r": 5.4,
        "trunk_r": 0.34,
        "shape": "irregular",
    },
    {
        "id": "poplar",
        "uk": "Тополя",
        "evergreen": False,
        "bark": "#5a564f",
        "leaf_base": "#46703c",
        "leaf_tip": "#7aa258",
        "height": 19.5,
        "crown_r": 2.9,
        "trunk_r": 0.38,
        "shape": "columnar",
    },
    {
        "id": "birch",
        "uk": "Береза",
        "evergreen": False,
        "bark": "#d9d4cc",
        "leaf_base": "#5b8942",
        "leaf_tip": "#94ba62",
        "height": 13.5,
        "crown_r": 3.8,
        "trunk_r": 0.22,
        "shape": "airy_oval",
    },
    {
        "id": "oak",
        "uk": "Дуб",
        "evergreen": False,
        "bark": "#433830",
        "leaf_base": "#315b2b",
        "leaf_tip": "#5c863f",
        "height": 16.5,
        "crown_r": 6.8,
        "trunk_r": 0.50,
        "shape": "spreading",
    },
    {
        "id": "pine",
        "uk": "Сосна",
        "evergreen": True,
        "bark": "#7a4e33",
        "leaf_base": "#254c33",
        "leaf_tip": "#3f6e49",
        "height": 18.0,
        "crown_r": 4.2,
        "trunk_r": 0.33,
        "shape": "high_pine",
    },
    {
        "id": "spruce",
        "uk": "Ялина",
        "evergreen": True,
        "bark": "#4c3b2e",
        "leaf_base": "#1f4733",
        "leaf_tip": "#356649",
        "height": 15.5,
        "crown_r": 3.5,
        "trunk_r": 0.30,
        "shape": "conical",
    },
    {
        "id": "willow",
        "uk": "Верба",
        "evergreen": False,
        "bark": "#5a5042",
        "leaf_base": "#567d46",
        "leaf_tip": "#89ac64",
        "height": 11.5,
        "crown_r": 5.5,
        "trunk_r": 0.38,
        "shape": "weeping",
    },
    {
        "id": "locust",
        "uk": "Робінія",
        "evergreen": False,
        "bark": "#4c4741",
        "leaf_base": "#527c3d",
        "leaf_tip": "#85ac5b",
        "height": 12.0,
        "crown_r": 4.6,
        "trunk_r": 0.28,
        "shape": "airy_irregular",
    },
]


def get_veg_material():
    name = "kyiv_veg_material"
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = False
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.85
    vc = nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "COLOR_0"
    links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


class VegBuilder:
    """Accumulates vertices/faces with per-vertex linear color & (wind, flutter) weights."""

    def __init__(self):
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, int, int]] = []
        self.colors: list[tuple[float, float, float]] = []
        self.veg: list[tuple[float, float]] = []

    def add_tube(
        self,
        points: list[Vector],
        radii: list[float],
        sides: int,
        color_base: tuple[float, float, float],
        color_top: tuple[float, float, float],
        max_h: float,
        flutter: float = 0.0,
        birch_stripes: bool = False,
        rng: random.Random | None = None,
    ):
        rings: list[list[int]] = []
        n = len(points)
        for i, (pt, rad) in enumerate(zip(points, radii)):
            t = i / max(1, n - 1)
            if i == 0:
                tangent = (points[1] - points[0]).normalized()
            elif i == n - 1:
                tangent = (points[-1] - points[-2]).normalized()
            else:
                tangent = (points[i + 1] - points[i - 1]).normalized()
            ref = Vector((1, 0, 0)) if abs(tangent.x) < 0.8 else Vector((0, 1, 0))
            u = tangent.cross(ref).normalized()
            v = tangent.cross(u).normalized()
            base_idx = len(self.verts)
            ring = []
            wind_w = min(1.0, max(0.0, pt.z / max(1.0, max_h))) ** 1.4
            col = mix_rgb(color_base, color_top, t)
            for s in range(sides):
                ang = (2.0 * math.pi * s) / sides
                p = pt + (u * math.cos(ang) + v * math.sin(ang)) * rad
                c = col
                if birch_stripes and rng is not None:
                    if t < 0.16 or (rng.random() < 0.18 and s % 2 == 0):
                        c = scale_rgb(col, 0.22)
                self.verts.append((p.x, p.y, p.z))
                self.colors.append(c)
                self.veg.append((wind_w, flutter))
                ring.append(base_idx + s)
            rings.append(ring)
        for i in range(n - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(sides):
                sn = (s + 1) % sides
                self.faces.append((r0[s], r0[sn], r1[sn]))
                self.faces.append((r0[s], r1[sn], r1[s]))
        # Cap top lightly
        top_r = rings[-1]
        for s in range(1, sides - 1):
            self.faces.append((top_r[0], top_r[s], top_r[s + 1]))

    def add_blob(
        self,
        center: Vector,
        rx: float,
        ry: float,
        rz: float,
        subdivisions: int,
        color_bot: tuple[float, float, float],
        color_top: tuple[float, float, float],
        max_h: float,
        jitter: float,
        rng: random.Random,
        stretch_z_droop: float = 0.0,
        ao_bias: float = 1.0,
        crown_center: Vector | None = None,
    ):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        offset = len(self.verts)
        ph1 = rng.random() * math.tau
        ph2 = rng.random() * math.tau
        ph3 = rng.random() * math.tau
        for v in bm.verts:
            d = v.co
            # Coherent multi-frequency organic lobe displacement (no spiky vertex noise).
            lobe = (
                math.sin(d.x * 3.1 + ph1) * math.cos(d.y * 2.9 + ph2) * 0.55
                + math.sin(d.z * 3.7 + ph3) * math.cos(d.x * 2.3 - ph1) * 0.45
            )
            j = 1.0 + lobe * jitter
            px = d.x * rx * j
            py = d.y * ry * j
            pz = d.z * rz * j
            if stretch_z_droop > 0.0 and d.z < 0.25:
                radial = math.hypot(d.x, d.y)
                pz -= radial * stretch_z_droop * (0.55 + 0.45 * (0.5 + 0.5 * math.sin(math.atan2(d.y, d.x) * 5.0 + ph1)))
            wp = Vector((center.x + px, center.y + py, center.z + pz))
            self.verts.append((wp.x, wp.y, wp.z))
            top_t = max(0.0, min(1.0, (d.z + 1.0) * 0.5))
            # Soft crown-interior AO: darker beneath and toward inner core, sunlit on outer upper tufts.
            ao = 0.62 + 0.38 * top_t
            if crown_center is not None:
                rel = wp - crown_center
                radial_out = min(1.0, rel.length / max(1.0, max(rx, ry, rz) * 2.1))
                ao *= 0.78 + 0.22 * radial_out
            ao *= ao_bias
            c = scale_rgb(mix_rgb(color_bot, color_top, top_t), ao)
            self.colors.append(c)
            wind_w = min(1.0, max(0.0, wp.z / max(1.0, max_h))) ** 1.15
            flutter = 0.58 + 0.42 * min(1.0, math.hypot(d.x, d.y))
            self.veg.append((wind_w, min(1.0, flutter)))
        bm.verts.ensure_lookup_table()
        for f in bm.faces:
            ids = [offset + vv.index for vv in f.verts]
            self.faces.append((ids[0], ids[1], ids[2]))
        bm.free()

    def add_scalloped_tier(
        self,
        center: Vector,
        base_r: float,
        height: float,
        sides: int,
        color_bot: tuple[float, float, float],
        color_top: tuple[float, float, float],
        max_h: float,
        rng: random.Random,
        lobes: int = 7,
        scallop: float = 0.24,
        droop: float = 0.18,
    ):
        offset = len(self.verts)
        phase = rng.random() * math.tau
        apex = Vector((center.x, center.y, center.z + height))
        self.verts.append((apex.x, apex.y, apex.z))
        self.colors.append(color_top)
        self.veg.append((min(1.0, apex.z / max(1.0, max_h)), 0.55))

        mid_start = len(self.verts)
        mid_r = base_r * 0.58
        mid_z = center.z + height * 0.46
        for s in range(sides):
            ang = (2.0 * math.pi * s) / sides
            wave = math.cos(ang * lobes + phase)
            r = mid_r * (1.0 + wave * scallop * 0.55)
            wp = Vector((center.x + math.cos(ang) * r, center.y + math.sin(ang) * r, mid_z + wave * height * 0.04))
            self.verts.append((wp.x, wp.y, wp.z))
            self.colors.append(mix_rgb(color_bot, color_top, 0.55 + 0.15 * wave))
            self.veg.append((min(1.0, max(0.0, wp.z / max(1.0, max_h))), 0.78))

        skirt_start = len(self.verts)
        for s in range(sides):
            ang = (2.0 * math.pi * s) / sides
            wave = math.cos(ang * lobes + phase)
            r = base_r * (1.0 + wave * scallop)
            dz = -height * droop * (0.5 + 0.5 * wave)
            wp = Vector((center.x + math.cos(ang) * r, center.y + math.sin(ang) * r, center.z + dz))
            self.verts.append((wp.x, wp.y, wp.z))
            shade = 0.70 + 0.24 * (0.5 + 0.5 * wave)
            self.colors.append(scale_rgb(color_bot, shade))
            self.veg.append((min(1.0, max(0.0, wp.z / max(1.0, max_h))), 1.0))

        bottom_idx = len(self.verts)
        self.verts.append((center.x, center.y, center.z + height * 0.05))
        self.colors.append(scale_rgb(color_bot, 0.46))
        self.veg.append((min(1.0, max(0.0, center.z / max(1.0, max_h))), 0.35))

        for s in range(sides):
            sn = (s + 1) % sides
            self.faces.append((offset, mid_start + s, mid_start + sn))
            self.faces.append((mid_start + s, skirt_start + s, skirt_start + sn))
            self.faces.append((mid_start + s, skirt_start + sn, mid_start + sn))
            self.faces.append((bottom_idx, skirt_start + sn, skirt_start + s))

    def add_frond(
        self,
        top: Vector,
        length: float,
        width: float,
        outward: Vector,
        segments: int,
        color_top: tuple[float, float, float],
        color_bot: tuple[float, float, float],
        max_h: float,
        rng: random.Random,
    ):
        side = Vector((-outward.y, outward.x, 0.0))
        if side.length < 0.01:
            side = Vector((1.0, 0.0, 0.0))
        side.normalize()
        base_idx = len(self.verts)
        curl = rng.uniform(-0.18, 0.18)
        for i in range(segments + 1):
            t = i / segments
            w = width * (1.0 - 0.65 * (t ** 1.3))
            arch = math.sin(t * math.pi * 0.85) * 0.45 * (1.0 - 0.3 * t)
            center = top + outward * (arch + curl * t) - Vector((0.0, 0.0, length * t))
            col = mix_rgb(color_top, color_bot, t)
            wind_w = min(1.0, max(0.0, center.z / max(1.0, max_h))) ** 1.1
            flut = 0.65 + 0.35 * t
            for sgn in (-1.0, 1.0):
                p = center + side * (sgn * w * 0.5)
                self.verts.append((p.x, p.y, p.z))
                self.colors.append(scale_rgb(col, 0.86 if sgn < 0 else 1.0))
                self.veg.append((wind_w, flut))
        for i in range(segments):
            a = base_idx + i * 2
            self.faces.append((a, a + 1, a + 3))
            self.faces.append((a, a + 3, a + 2))

    def to_object(self, name: str, collection) -> bpy.types.Object:
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.update()

        col_attr = mesh.color_attributes.new(name="COLOR_0", type="BYTE_COLOR", domain="POINT")
        for i, c in enumerate(self.colors):
            col_attr.data[i].color = (c[0], c[1], c[2], 1.0)

        veg_attr = mesh.attributes.new(name="_VEG", type="FLOAT2", domain="POINT")
        for i, vw in enumerate(self.veg):
            veg_attr.data[i].vector = vw

        mesh.materials.append(get_veg_material())
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        return obj


def build_tree(spec: dict, variant: int, lod: int, collection) -> bpy.types.Object:
    seed = hash((spec["id"], variant)) & 0xFFFFFFFF
    rng = random.Random(seed)
    young = variant >= 3
    scale = (0.64 + 0.14 * (variant - 3)) if young else (0.90 + 0.12 * variant)
    height = spec["height"] * scale * (0.92 + 0.16 * rng.random())
    crown_r = spec["crown_r"] * scale * (0.90 + 0.20 * rng.random())
    trunk_r = spec["trunk_r"] * (0.72 if young else 1.0) * (0.92 + 0.16 * rng.random())
    shape = spec["shape"]

    bark_base = srgb_to_linear(spec["bark"])
    is_pine = spec["id"] == "pine"
    is_birch = spec["id"] == "birch"
    if is_pine:
        bark_base = srgb_to_linear("#4c3728")
        bark_top = srgb_to_linear("#a46037")
    elif is_birch:
        bark_top = scale_rgb(bark_base, 0.90)
    else:
        bark_top = scale_rgb(bark_base, 1.18)

    leaf_bot = srgb_to_linear(spec["leaf_base"])
    leaf_top = srgb_to_linear(spec["leaf_tip"])

    vb = VegBuilder()

    # Slight natural lean
    lean_ang = rng.random() * math.tau
    lean_amt = (0.28 + 0.35 * rng.random()) * (0.6 if shape == "columnar" else 1.0)
    lean = Vector((math.cos(lean_ang) * lean_amt, math.sin(lean_ang) * lean_amt, 0.0))

    trunk_top_z = height * (0.80 if shape in ("conical", "columnar") else 0.72 if shape == "high_pine" else 0.48)
    trunk_segs = 7 if lod == 0 else 5 if lod == 1 else 2
    trunk_sides = 10 if lod == 0 else 7 if lod == 1 else 5

    branch_tips: list[Vector] = []
    sub_tips: list[Vector] = []

    if lod <= 2:
        pts = []
        rads = []
        for i in range(trunk_segs + 1):
            t = i / trunk_segs
            wob = math.sin(t * math.pi) * (0.16 if shape != "columnar" else 0.04)
            p = Vector((0.0, 0.0, -0.25 + (trunk_top_z + 0.25) * t)) + lean * (t * t) + Vector((wob, -wob * 0.5, 0.0))
            flare = 1.42 if i == 0 else (1.14 if i == 1 else 1.0)
            r = trunk_r * flare * (1.0 - 0.68 * t)
            pts.append(p)
            rads.append(max(0.05, r))
        vb.add_tube(pts, rads, trunk_sides, bark_base, bark_top, height, 0.0, is_birch, rng)

        # Root buttress flares for mature broadleafs in LOD0
        if lod == 0 and not young and spec["id"] in ("chestnut", "linden", "maple", "oak", "willow"):
            butt_n = 4 if spec["id"] == "oak" else 3
            for k in range(butt_n):
                ang = (math.tau * k / butt_n) + rng.uniform(-0.3, 0.3)
                d = Vector((math.cos(ang), math.sin(ang), 0.0))
                vb.add_tube(
                    [d * (trunk_r * 0.45) + Vector((0, 0, height * 0.085)),
                     d * (trunk_r * 1.15) + Vector((0, 0, 0.22)),
                     d * (trunk_r * 1.85) + Vector((0, 0, -0.22))],
                    [trunk_r * 0.36, trunk_r * 0.28, trunk_r * 0.14],
                    5,
                    bark_base,
                    bark_base,
                    height,
                    0.0,
                    is_birch,
                    rng,
                )

        # Bare lower dead-branch stubs on Scots pine below elevated crown
        if lod == 0 and is_pine:
            for k in range(4):
                bt = 0.42 + 0.32 * (k / 3.0)
                origin = Vector((0, 0, trunk_top_z * bt)) + lean * (bt * bt)
                bang = k * 2.1 + rng.uniform(-0.35, 0.35)
                blen = crown_r * (0.20 + 0.16 * rng.random())
                end = origin + Vector((math.cos(bang) * blen, math.sin(bang) * blen, -blen * 0.18))
                vb.add_tube([origin, end], [trunk_r * 0.22, 0.035], 4, bark_top, bark_top, height, 0.0, False, rng)

        # Primary & secondary branching
        if lod in (0, 1) and shape != "conical":
            if lod == 0:
                b_count = 4 if young else (7 if shape in ("spreading", "broad_dome") else 6)
            else:
                b_count = 3 if young else 4

            for b in range(b_count):
                bt = (0.44 if shape == "columnar" else 0.56) + 0.40 * (b / max(1, b_count - 1))
                origin = Vector((0, 0, trunk_top_z * bt)) + lean * (bt * bt)
                bang = (math.tau * b / b_count) + rng.uniform(-0.30, 0.30)
                b_dir = Vector((math.cos(bang), math.sin(bang), 0.0))
                b_len = crown_r * (0.48 + 0.26 * rng.random())
                b_up = 0.72 if shape == "columnar" else (0.20 if shape == "weeping" else 0.38 if shape != "high_pine" else 0.28)
                p1 = origin + b_dir * (b_len * 0.35) + Vector((0, 0, b_len * b_up * 0.45))
                p2 = origin + b_dir * (b_len * 0.72) + Vector((0, 0, b_len * b_up * 0.85 + (0.2 if shape == "weeping" else 0.0)))
                p3 = origin + b_dir * b_len + Vector((0, 0, b_len * b_up + (-0.45 if shape == "weeping" else 0.15)))
                vb.add_tube(
                    [origin, p1, p2, p3] if lod == 0 else [origin, p2, p3],
                    ([max(0.08, trunk_r * 0.44), max(0.06, trunk_r * 0.32), max(0.05, trunk_r * 0.22), 0.04]
                     if lod == 0 else [max(0.07, trunk_r * 0.40), max(0.05, trunk_r * 0.24), 0.04]),
                    6 if lod == 0 else 5,
                    bark_top,
                    bark_top,
                    height,
                    0.0,
                    is_birch,
                    rng,
                )
                branch_tips.append(p3)

                # Secondary forked sub-branches in LOD0
                if lod == 0:
                    for side in (-1.0, 1.0):
                        fang = bang + side * rng.uniform(0.38, 0.70)
                        f_len = b_len * rng.uniform(0.42, 0.62)
                        f_up = b_up * rng.uniform(0.55, 1.15)
                        f_mid = p2 + Vector((math.cos(fang) * f_len * 0.5, math.sin(fang) * f_len * 0.5, f_len * f_up * 0.6))
                        f_end = p2 + Vector((math.cos(fang) * f_len, math.sin(fang) * f_len, f_len * f_up))
                        vb.add_tube(
                            [p2, f_mid, f_end],
                            [max(0.045, trunk_r * 0.20), max(0.035, trunk_r * 0.13), 0.03],
                            4,
                            bark_top,
                            bark_top,
                            height,
                            0.0,
                            is_birch,
                            rng,
                        )
                        sub_tips.append(f_end)

    # Crown geometry by species silhouette and LOD
    crown_center_z = height * (0.72 if shape == "high_pine" else 0.56 if shape == "columnar" else 0.60)
    top_lean = lean * 0.65
    c0 = Vector((top_lean.x, top_lean.y, crown_center_z))

    if lod == 3:
        if shape == "conical":
            vb.add_scalloped_tier(Vector((0, 0, height * 0.22)), crown_r * 0.95, height * 0.78, 6, leaf_bot, leaf_top, height, rng, lobes=3, scallop=0.10, droop=0.05)
        elif shape == "columnar":
            vb.add_blob(Vector((0, 0, height * 0.56)), crown_r * 0.9, crown_r * 0.9, height * 0.42, 0, leaf_bot, leaf_top, height, 0.08, rng)
        else:
            vb.add_blob(Vector((0, 0, crown_center_z)), crown_r * 1.0, crown_r * 1.0, height * 0.34, 0, leaf_bot, leaf_top, height, 0.10, rng)
        return vb.to_object(f"{spec['id']}_v{variant}_lod{lod}", collection)

    if shape == "conical":
        if lod == 0:
            tiers, sides, lobes = 10, 20, 9
        elif lod == 1:
            tiers, sides, lobes = 6, 14, 7
        else:
            tiers, sides, lobes = 3, 7, 4
        base_z = height * 0.13
        span = height * 0.87
        for i in range(tiers):
            t = i / max(1, tiers - 1)
            r = crown_r * (1.0 - 0.74 * (t ** 0.92)) * (0.94 + 0.12 * rng.random())
            th = (span / tiers) * (1.95 if tiers > 1 else 1.0)
            tz = base_z + span * t * 0.80
            vb.add_scalloped_tier(
                Vector((top_lean.x * t, top_lean.y * t, tz)),
                r, th, sides, leaf_bot, leaf_top, height, rng,
                lobes=max(4, lobes - i // 3),
                scallop=0.26 if lod == 0 else 0.18 if lod == 1 else 0.10,
                droop=0.20 if lod == 0 else 0.14,
            )
    elif shape == "high_pine":
        if lod == 0:
            # 13 asymmetric flattened umbrella needle pads at upper crooked boughs
            anchors = branch_tips + sub_tips
            for i in range(13):
                if i < len(anchors):
                    pos = anchors[i] + Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0.15, 0.65)))
                else:
                    ang = math.tau * i / 13.0 + rng.uniform(-0.3, 0.3)
                    rad = crown_r * (0.15 if i == 0 else 0.38 + 0.25 * rng.random())
                    pos = Vector((top_lean.x + math.cos(ang) * rad, top_lean.y + math.sin(ang) * rad, height * rng.uniform(0.74, 0.94)))
                pr = crown_r * rng.uniform(0.38, 0.56)
                vb.add_blob(pos, pr, pr * rng.uniform(0.85, 1.15), pr * rng.uniform(0.36, 0.50), 2, leaf_bot, leaf_top, height, 0.24, rng, crown_center=c0)
        elif lod == 1:
            for i in range(6):
                ang = math.tau * i / 6.0 + rng.uniform(-0.25, 0.25)
                rad = crown_r * (0.12 if i == 0 else 0.42 + 0.22 * rng.random())
                cz = height * (0.90 if i == 0 else 0.72 + 0.14 * rng.random())
                pos = Vector((top_lean.x + math.cos(ang) * rad, top_lean.y + math.sin(ang) * rad, cz))
                pr = crown_r * (0.60 if i == 0 else 0.48)
                vb.add_blob(pos, pr, pr * 0.92, pr * 0.42, 2, leaf_bot, leaf_top, height, 0.22, rng, crown_center=c0)
        else:
            for i in range(3):
                ang = math.tau * i / 3.0
                pos = c0 + Vector((math.cos(ang) * crown_r * 0.35, math.sin(ang) * crown_r * 0.35, height * (0.12 + 0.06 * i)))
                vb.add_blob(pos, crown_r * 0.56, crown_r * 0.52, height * 0.11, 0, leaf_bot, leaf_top, height, 0.18, rng)
    elif shape == "columnar":
        tiers = 15 if lod == 0 else 7 if lod == 1 else 4
        sub = 2 if lod <= 1 else 0
        for i in range(tiers):
            t = i / max(1, tiers - 1)
            cz = height * (0.24 + 0.68 * t)
            rr = crown_r * (0.62 + 0.42 * math.sin(t * math.pi * 0.92)) * (0.88 + 0.22 * rng.random())
            ang = i * 2.4 + rng.uniform(-0.25, 0.25)
            spread = rr * (0.28 if lod == 0 else 0.18)
            off = Vector((math.cos(ang) * spread, math.sin(ang) * spread, 0.0)) + lean * (0.4 + 0.5 * t)
            vb.add_blob(Vector((off.x, off.y, cz)), rr, rr * 0.90, height * (0.11 if lod == 0 else 0.15), sub, leaf_bot, leaf_top, height, 0.20, rng, crown_center=c0)
    elif shape == "weeping":
        if lod == 0:
            # 10 arching crown puffs + 16 hanging multi-segment frond curtains
            for i in range(10):
                ang = math.tau * i / 9.0 if i > 0 else 0.0
                rad = 0.0 if i == 0 else crown_r * (0.42 + 0.22 * rng.random())
                cz = height * (0.76 if i == 0 else 0.58 + 0.12 * rng.random())
                pos = Vector((top_lean.x + math.cos(ang) * rad, top_lean.y + math.sin(ang) * rad, cz))
                rb = crown_r * (0.56 if i == 0 else 0.36 + 0.12 * rng.random())
                vb.add_blob(pos, rb, rb * 0.94, height * 0.18, 2, leaf_bot, leaf_top, height, 0.18, rng, stretch_z_droop=height * 0.14, crown_center=c0)
            for k in range(16):
                ang = (math.tau * k / 16.0) + rng.uniform(-0.14, 0.14)
                out = Vector((math.cos(ang), math.sin(ang), 0.0))
                r_start = crown_r * rng.uniform(0.56, 0.88)
                top = Vector((top_lean.x, top_lean.y, height * rng.uniform(0.52, 0.68))) + out * r_start
                vb.add_frond(top, height * rng.uniform(0.32, 0.46), rng.uniform(0.75, 1.25), out, 4, leaf_top, leaf_bot, height, rng)
        elif lod == 1:
            for i in range(5):
                ang = math.tau * i / 4.0 if i > 0 else 0.0
                rad = 0.0 if i == 0 else crown_r * 0.48
                pos = Vector((top_lean.x + math.cos(ang) * rad, top_lean.y + math.sin(ang) * rad, height * (0.74 if i == 0 else 0.56)))
                rb = crown_r * (0.58 if i == 0 else 0.40)
                vb.add_blob(pos, rb, rb * 0.94, height * 0.20, 2, leaf_bot, leaf_top, height, 0.18, rng, stretch_z_droop=height * 0.20, crown_center=c0)
            for k in range(8):
                ang = math.tau * k / 8.0 + rng.uniform(-0.18, 0.18)
                out = Vector((math.cos(ang), math.sin(ang), 0.0))
                top = Vector((top_lean.x, top_lean.y, height * 0.58)) + out * (crown_r * 0.72)
                vb.add_frond(top, height * 0.36, 1.15, out, 3, leaf_top, leaf_bot, height, rng)
        else:
            for i in range(3):
                ang = math.tau * i / 3.0
                pos = c0 + Vector((math.cos(ang) * crown_r * 0.32, math.sin(ang) * crown_r * 0.32, 0.0))
                vb.add_blob(pos, crown_r * 0.58, crown_r * 0.54, height * 0.26, 0, leaf_bot, leaf_top, height, 0.16, rng, stretch_z_droop=height * 0.18)
    else:
        # broad_dome (chestnut), dense_oval (linden), irregular (maple), airy_oval (birch), spreading (oak), airy_irregular (locust)
        flat_z = 0.62 if shape in ("spreading", "broad_dome") else 0.78 if shape in ("dense_oval", "airy_oval") else 0.70
        jit = 0.24 if "irregular" in shape else 0.18
        if lod == 0:
            # 16–20 layered leaf-puff clouds: core inner pads + outer bough tufts anchored near branch tips
            core_n = 5
            for i in range(core_n):
                ang = math.tau * i / max(1, core_n - 1) if i > 0 else 0.0
                dist = 0.0 if i == 0 else crown_r * rng.uniform(0.22, 0.38)
                dz = crown_r * (0.28 if i == 0 else rng.uniform(-0.08, 0.18))
                pos = c0 + Vector((math.cos(ang) * dist, math.sin(ang) * dist, dz))
                br = crown_r * (0.56 if i == 0 else rng.uniform(0.42, 0.50))
                vb.add_blob(pos, br, br * rng.uniform(0.88, 1.12), br * flat_z, 2, leaf_bot, leaf_top, height, jit, rng, ao_bias=0.90, crown_center=c0)

            anchors = branch_tips + sub_tips
            tuft_n = 15 if shape in ("spreading", "broad_dome") else 13
            for i in range(tuft_n):
                if i < len(anchors):
                    pos = anchors[i] + Vector((rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0.25, 0.95)))
                else:
                    ang = math.tau * i / tuft_n + rng.uniform(-0.25, 0.25)
                    dist = crown_r * rng.uniform(0.45, 0.72)
                    dz = crown_r * rng.uniform(-0.18, 0.36)
                    pos = c0 + Vector((math.cos(ang) * dist, math.sin(ang) * dist, dz))
                br = crown_r * rng.uniform(0.30, 0.44)
                vb.add_blob(pos, br, br * rng.uniform(0.85, 1.15), br * flat_z * rng.uniform(0.85, 1.15), 2, leaf_bot, leaf_top, height, jit, rng, ao_bias=1.04, crown_center=c0)
        elif lod == 1:
            n_blobs = 7 if shape in ("spreading", "broad_dome") else 6
            for i in range(n_blobs):
                if i == 0:
                    pos = c0 + Vector((0, 0, crown_r * 0.26))
                    br = crown_r * 0.60
                else:
                    ang = math.tau * (i - 1) / (n_blobs - 1) + rng.uniform(-0.24, 0.24)
                    dist = crown_r * rng.uniform(0.40, 0.58)
                    dz = crown_r * rng.uniform(-0.16, 0.22)
                    pos = c0 + Vector((math.cos(ang) * dist, math.sin(ang) * dist, dz))
                    br = crown_r * rng.uniform(0.40, 0.50)
                vb.add_blob(pos, br, br * rng.uniform(0.88, 1.12), br * flat_z, 2, leaf_bot, leaf_top, height, jit, rng, crown_center=c0)
        else:
            for i in range(4):
                ang = math.tau * i / 3.0 if i > 0 else 0.0
                dist = 0.0 if i == 0 else crown_r * 0.42
                pos = c0 + Vector((math.cos(ang) * dist, math.sin(ang) * dist, crown_r * (0.22 if i == 0 else 0.0)))
                br = crown_r * (0.64 if i == 0 else 0.46)
                vb.add_blob(pos, br, br * 0.94, br * flat_z, 0, leaf_bot, leaf_top, height, jit * 0.8, rng)

    return vb.to_object(f"{spec['id']}_v{variant}_lod{lod}", collection)


def build_ground_asset(kind: str, variant: int, collection) -> bpy.types.Object:
    rng = random.Random(hash((kind, variant)) & 0xFFFFFFFF)
    vb = VegBuilder()

    if kind == "shrub":
        bot = srgb_to_linear("#2e5729")
        top = srgb_to_linear("#5b8a42")
        r = 0.85 + 0.30 * (variant % 3)
        for i in range(3):
            ang = math.tau * i / 3 + rng.random() * 0.5
            off = Vector((math.cos(ang) * r * 0.32, math.sin(ang) * r * 0.32, r * 0.48))
            vb.add_blob(off, r * 0.58, r * 0.55, r * 0.46, 1, bot, top, 2.2, 0.18, rng)
    elif kind == "hedge":
        bot = srgb_to_linear("#295026")
        top = srgb_to_linear("#4e7c38")
        # Trimmed rectangular cushion segment (~3m x 0.9m x 1.0m)
        length = 3.0 if variant == 0 else 2.2
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        offset = len(vb.verts)
        for v in bm.verts:
            px = v.co.x * length
            py = v.co.y * 0.9
            pz = (v.co.z + 0.5) * 1.02 + rng.uniform(-0.04, 0.04)
            vb.verts.append((px, py, pz))
            t = max(0.0, min(1.0, pz / 1.02))
            vb.colors.append(scale_rgb(mix_rgb(bot, top, t), 0.72 + 0.28 * t))
            vb.veg.append((t * 0.35, 0.65 * t))
        bm.verts.ensure_lookup_table()
        for f in bm.faces:
            ids = [offset + vv.index for vv in f.verts]
            vb.faces.append((ids[0], ids[1], ids[2]))
        bm.free()
    elif kind == "undergrowth":
        bot = srgb_to_linear("#2a4a24")
        top = srgb_to_linear("#567c3a")
        for i in range(4):
            ang = math.tau * i / 4 + rng.random() * 0.6
            off = Vector((math.cos(ang) * 0.55, math.sin(ang) * 0.55, 0.38))
            vb.add_blob(off, 0.55, 0.50, 0.36, 0, bot, top, 1.5, 0.22, rng)
    elif kind == "reeds":
        bot = srgb_to_linear("#4a5d32")
        top = srgb_to_linear("#9a8b58")
        blades = 9 if variant == 0 else 7
        for i in range(blades):
            ang = rng.random() * math.tau
            dist = rng.random() * 0.65
            h = 1.15 + rng.random() * 0.85
            p0 = Vector((math.cos(ang) * dist, math.sin(ang) * dist, -0.1))
            lean = Vector((math.cos(ang) * 0.25, math.sin(ang) * 0.25, 0.0))
            p1 = p0 + lean * 0.4 + Vector((0, 0, h * 0.55))
            p2 = p0 + lean + Vector((0, 0, h))
            vb.add_tube([p0, p1, p2], [0.055, 0.04, 0.015], 3, bot, top, 2.0, 1.0, False, rng)
    elif kind == "grass":
        bot = srgb_to_linear("#3e642b")
        top = srgb_to_linear("#78a247")
        blades = 7
        tall = variant == 1
        for i in range(blades):
            ang = math.tau * i / blades + rng.uniform(-0.25, 0.25)
            dist = 0.08 + rng.random() * 0.42
            h = (0.75 + rng.random() * 0.45) if tall else (0.35 + rng.random() * 0.25)
            p0 = Vector((math.cos(ang) * dist, math.sin(ang) * dist, -0.05))
            p1 = p0 + Vector((math.cos(ang) * 0.16, math.sin(ang) * 0.16, h))
            # Single tilted triangle blade
            s_vec = Vector((-math.sin(ang), math.cos(ang), 0.0)) * 0.12
            idx = len(vb.verts)
            vb.verts.extend([(p0 - s_vec).to_tuple(), (p0 + s_vec).to_tuple(), p1.to_tuple()])
            vb.colors.extend([bot, bot, top])
            vb.veg.extend([(0.0, 0.2), (0.0, 0.2), (0.8, 1.0)])
            vb.faces.append((idx, idx + 1, idx + 2))
    elif kind == "flowers":
        leaf_bot = srgb_to_linear("#356129")
        leaf_top = srgb_to_linear("#5c8d3f")
        petals = [srgb_to_linear("#d9534f"), srgb_to_linear("#f0c430"), srgb_to_linear("#e87fa4"), srgb_to_linear("#eef0e4")]
        vb.add_blob(Vector((0, 0, 0.18)), 1.05, 0.85, 0.20, 0, leaf_bot, leaf_top, 1.0, 0.15, rng)
        for i in range(6):
            ang = math.tau * i / 6 + rng.random() * 0.4
            d = 0.25 + rng.random() * 0.55
            pc = petals[(i + variant) % len(petals)]
            vb.add_blob(Vector((math.cos(ang) * d, math.sin(ang) * d, 0.36 + rng.random() * 0.10)), 0.22, 0.22, 0.14, 0, pc, scale_rgb(pc, 1.15), 1.0, 0.15, rng)
    elif kind == "stump":
        bark = srgb_to_linear("#4e3f32")
        cut = srgb_to_linear("#8f7454")
        vb.add_tube([Vector((0, 0, -0.15)), Vector((0, 0, 0.35)), Vector((0, 0, 0.65))], [0.42, 0.33, 0.30], 7, bark, cut, 1.0, 0.0, False, rng)
    elif kind == "fallen_branch":
        bark = srgb_to_linear("#4b3e31")
        vb.add_tube([Vector((-1.2, 0, 0.10)), Vector((0.0, 0.12, 0.14)), Vector((1.25, -0.08, 0.08))], [0.11, 0.08, 0.05], 5, bark, bark, 1.0, 0.0, False, rng)

    return vb.to_object(f"{kind}_v{variant}", collection)


def export_glb(obj: bpy.types.Object, path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_normals=True,
        export_texcoords=False,
        export_attributes=True,
        export_vertex_color="ACTIVE",
        export_materials="EXPORT",
        export_animations=False,
        export_draco_mesh_compression_enable=True,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_generic_quantization=12,
    )


def tri_count(obj: bpy.types.Object) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def render_contact_sheet(preview_dir: Path, objects: list[bpy.types.Object]):
    preview_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88

    # Hide all first, place one row of LOD0 variant 0 trees + one row of ground props
    for o in bpy.data.objects:
        o.hide_render = True
        o.hide_viewport = True

    clones = []
    # Arrange 10 tree species across X
    for i, spec in enumerate(SPECIES):
        src = bpy.data.objects.get(f"{spec['id']}_v0_lod0")
        if src:
            dup = src.copy()
            dup.data = src.data
            dup.location = Vector(((i - 4.5) * 14.0, 0.0, 0.0))
            dup.hide_render = False
            dup.hide_viewport = False
            scene.collection.objects.link(dup)
            clones.append(dup)

    # World sky & sun
    world = bpy.data.worlds.new("preview_world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.56, 0.66, 0.80, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    sun_data = bpy.data.lights.new("sun", type="SUN")
    sun_data.energy = 3.2
    sun = bpy.data.objects.new("sun", sun_data)
    sun.rotation_euler = (math.radians(52), math.radians(15), math.radians(-35))
    scene.collection.objects.link(sun)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 35
    cam = bpy.data.objects.new("cam", cam_data)
    cam.location = Vector((0.0, -96.0, 22.0))
    direction = Vector((0.0, 0.0, 8.5)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam

    out_path = preview_dir / "vegetation_sheet.jpg"
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"Rendered contact sheet: {out_path}", flush=True)

    # Remove preview objects before saving blend
    for o in clones + [sun, cam]:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.worlds.remove(world, do_unlink=True)
    for o in bpy.data.objects:
        o.hide_render = False
        o.hide_viewport = False


def make_collection(name: str, parent):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


def run(blend_path: Path, out_dir: Path, preview_dir: Path | None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = make_collection("KYIV_VEGETATION", bpy.context.scene.collection)
    trees_col = make_collection("TREES", root)
    ground_col = make_collection("GROUND_VEGETATION", root)

    catalog = {
        "version": 1,
        "species": [],
        "ground": [],
    }
    created = []
    lod_totals = {0: [], 1: [], 2: [], 3: []}

    for sp_idx, spec in enumerate(SPECIES):
        sp_col = make_collection(spec["id"].upper(), trees_col)
        variants_info = []
        for var in range(5):
            lods_info = {}
            for lod in range(4):
                obj = build_tree(spec, var, lod, sp_col)
                created.append(obj)
                rel = f"{spec['id']}/{spec['id']}_v{var}_lod{lod}.glb"
                export_glb(obj, out_dir / rel)
                tc = tri_count(obj)
                lod_totals[lod].append(tc)
                lods_info[f"lod{lod}"] = {
                    "url": f"/environment/vegetation/{rel}",
                    "triangles": tc,
                }
            # Reset location after export so instances spawn at origin (actually glTF exports local coords if wait: export_apply keeps world offset! Oops fix below!)
            variants_info.append(lods_info)
        catalog["species"].append({
            "index": sp_idx,
            "id": spec["id"],
            "uk": spec["uk"],
            "evergreen": spec["evergreen"],
            "baseHeight": spec["height"],
            "crownRadius": spec["crown_r"],
            "trunkRadius": round(spec["trunk_r"], 3),
            "variants": variants_info,
        })
        print(f"Species {spec['id']}: LOD0 avg={round(sum(v['lod0']['triangles'] for v in variants_info)/5)} tris", flush=True)

    ground_specs = [
        ("shrub", "shrubs", 3, False),
        ("hedge", "shrubs", 2, False),
        ("undergrowth", "shrubs", 2, False),
        ("reeds", "shrubs", 2, False),
        ("grass", "grass", 2, False),
        ("flowers", "flowers", 2, True),
        ("stump", "grass", 1, False),
        ("fallen_branch", "grass", 1, False),
    ]
    g_idx = 0
    for kind, folder, count, hide_winter in ground_specs:
        g_col = make_collection(kind.upper(), ground_col)
        for var in range(count):
            obj = build_ground_asset(kind, var, g_col)
            created.append(obj)
            rel = f"{folder}/{kind}_v{var}.glb"
            export_glb(obj, out_dir / rel)
            tc = tri_count(obj)
            catalog["ground"].append({
                "index": g_idx,
                "id": f"{kind}_v{var}",
                "kind": kind,
                "hideInWinter": hide_winter,
                "url": f"/environment/vegetation/{rel}",
                "triangles": tc,
            })
            g_idx += 1

    # Arrange objects visually in the editable .blend file ONLY after exporting at origin
    for sp_idx, spec in enumerate(SPECIES):
        for var in range(5):
            for lod in range(4):
                o = bpy.data.objects.get(f"{spec['id']}_v{var}_lod{lod}")
                if o:
                    o.location = Vector((var * 18.0 + sp_idx * 100.0, lod * 22.0, 0.0))

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "catalog.json").write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n")
    print("LOD triangle ranges:", {k: (min(v), round(sum(v)/len(v)), max(v)) for k, v in lod_totals.items()}, flush=True)

    if preview_dir:
        render_contact_sheet(preview_dir, created)

    blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 2
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"Saved editable library: {blend_path}", flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    blend = DEFAULT_BLEND
    out = DEFAULT_OUT
    preview: Path | None = DEFAULT_PREVIEW
    i = 0
    while i < len(args):
        if args[i] == "--blend":
            blend = Path(args[i + 1]).expanduser()
            i += 2
        elif args[i] == "--out":
            out = Path(args[i + 1]).expanduser()
            i += 2
        elif args[i] == "--preview":
            preview = Path(args[i + 1]).expanduser()
            i += 2
        elif args[i] == "--no-preview":
            preview = None
            i += 1
        else:
            i += 1
    run(blend, out, preview)
