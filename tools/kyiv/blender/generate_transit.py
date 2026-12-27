"""Procedural Blender Kyiv public transport fleet library (Phase 6 — Public Transport).

Builds an editable ~/Desktop/kyiv_map/kyiv_transit.blend and exports
Draco-compressed GLBs under public/environment/transit/ plus catalog.json.

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
    -P tools/kyiv/blender/generate_transit.py -- [--blend PATH] [--out DIR] [--preview DIR]

Authoring uses Blender Z-up metres (ground = 0, forward = +Y); glTF export converts
to game Y-up metres (forward = -Z).
Every mesh carries:
  - COLOR_0 (linear byte vertex color; authentic multi-tone Kyiv liveries directly in COLOR_0)
  - _VEH (float32 VEC2: x = partMask [1=cab glass,2=livery/trim/wheels/pantograph,3=headlight,4=taillight,5=route LED,6=lit cabin windows], y = aoShade)
"""

import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parents[3]
DEFAULT_BLEND = Path.home() / "Desktop/kyiv_map/kyiv_transit.blend"
DEFAULT_OUT = REPO / "public/environment/transit"
DEFAULT_PREVIEW = REPO / "docs/environment/blender"

# Authentic Kyiv fleet sRGB palette
KPT_YELLOW = "#F2B705"
MARSHRUTKA_YELLOW = "#E6A817"
BODY_WHITE = "#E6E8EB"
STRIPE_BLUE = "#1B5FB8"
TATRA_RED = "#B22222"
TATRA_CREAM = "#F2DF9F"
PESA_DARK = "#2B303A"
PESA_YELLOW = "#EAB308"
ROOF_GREY = "#8B9098"
TRIM_DARK = "#22252A"
BELLOWS_DARK = "#1A1C20"
TIRE_DARK = "#1C1E22"
RIM_LIGHT = "#A8AFB8"
GLASS_DARK = "#1E2B3A"
WIN_WARM = "#3B4A5E"
HEADLIGHT = "#FFF4D6"
TAILLIGHT = "#D92626"
ROUTE_LED = "#FFB020"


def srgb_to_linear(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    vals = []
    for i in (0, 2, 4):
        c = int(h[i : i + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (vals[0], vals[1], vals[2])


def scale_rgb(c: tuple[float, float, float], s: float) -> tuple[float, float, float]:
    return (
        min(1.0, max(0.0, c[0] * s)),
        min(1.0, max(0.0, c[1] * s)),
        min(1.0, max(0.0, c[2] * s)),
    )


def get_transit_material():
    name = "kyiv_transit_material"
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = False
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.42
    vc = nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "COLOR_0"
    links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


class TransitBuilder:
    def __init__(self):
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, int, int]] = []
        self.colors: list[tuple[float, float, float]] = []
        self.veh: list[tuple[float, float]] = []

    def add_box(
        self,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        color_hex: str,
        part_mask: float = 2.0,
        ao_base: float = 0.84,
        ao_top: float = 1.0,
        rot_x: float = 0.0,
        rot_z: float = 0.0,
    ):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        col = srgb_to_linear(color_hex)
        rot = Matrix.Rotation(rot_z, 3, "Z") @ Matrix.Rotation(rot_x, 3, "X")
        sx, sy, sz = size
        cx, cy, cz = center
        off = len(self.verts)
        for v in bm.verts:
            p = rot @ Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            self.verts.append((cx + p.x, cy + p.y, cz + p.z))
            is_top = v.co.z > 0.0
            ao = ao_top if is_top else ao_base
            self.colors.append(scale_rgb(col, ao if part_mask < 2.5 else 1.0))
            self.veh.append((part_mask, ao))
        bm.verts.ensure_lookup_table()
        for f in bm.faces:
            ids = [off + vv.index for vv in f.verts]
            self.faces.append((ids[0], ids[1], ids[2]))
        bm.free()

    def add_rod(
        self,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        radius: float,
        sides: int,
        color_hex: str,
        part_mask: float = 2.0,
    ):
        a = Vector(p0)
        b = Vector(p1)
        axis = b - a
        if axis.length < 1e-4:
            return
        t = axis.normalized()
        ref = Vector((1, 0, 0)) if abs(t.x) < 0.8 else Vector((0, 1, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        col = srgb_to_linear(color_hex)
        off = len(self.verts)
        for pt in (a, b):
            for s in range(sides):
                ang = math.tau * s / sides
                pos = pt + (u * math.cos(ang) + v * math.sin(ang)) * radius
                self.verts.append((pos.x, pos.y, pos.z))
                self.colors.append(col)
                self.veh.append((part_mask, 0.88))
        for s in range(sides):
            sn = (s + 1) % sides
            self.faces.append((off + s, off + sn, off + sides + sn))
            self.faces.append((off + s, off + sides + sn, off + sides + s))

    def add_wheel(self, cx: float, cy: float, radius: float, width: float, detailed: bool):
        sides = 10 if detailed else 6
        self._add_x_cyl(cx, cy, radius, radius, width, sides, TIRE_DARK, 2.0, 0.72)
        if detailed:
            out_dir = 1.0 if cx >= 0 else -1.0
            self._add_x_cyl(
                cx + out_dir * (width * 0.5 + 0.01),
                cy,
                radius,
                radius * 0.56,
                0.03,
                8,
                RIM_LIGHT,
                2.0,
                0.94,
            )

    def _add_x_cyl(self, cx, cy, cz, radius, width, sides, color_hex, part_mask, ao):
        col = scale_rgb(srgb_to_linear(color_hex), ao)
        hx = width * 0.5
        off = len(self.verts)
        for sx in (-hx, hx):
            for s in range(sides):
                a = math.tau * s / sides
                self.verts.append((cx + sx, cy + math.cos(a) * radius, cz + math.sin(a) * radius))
                self.colors.append(col)
                self.veh.append((part_mask, ao))
        for s in range(sides):
            sn = (s + 1) % sides
            self.faces.append((off + s, off + sn, off + sides + sn))
            self.faces.append((off + s, off + sides + sn, off + sides + s))
        cl = len(self.verts)
        self.verts.append((cx - hx, cy, cz))
        self.colors.append(col)
        self.veh.append((part_mask, ao))
        cr = len(self.verts)
        self.verts.append((cx + hx, cy, cz))
        self.colors.append(col)
        self.veh.append((part_mask, ao))
        for s in range(sides):
            sn = (s + 1) % sides
            self.faces.append((cl, off + sn, off + s))
            self.faces.append((cr, off + sides + s, off + sides + sn))

    def to_object(self, name: str, collection: bpy.types.Collection) -> bpy.types.Object:
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        color_attr = mesh.color_attributes.new(name="COLOR_0", type="BYTE_COLOR", domain="CORNER")
        veh_attr = mesh.attributes.new(name="_VEH", type="FLOAT2", domain="POINT")
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                vi = mesh.loops[li].vertex_index
                c = self.colors[vi]
                color_attr.data[li].color = (c[0], c[1], c[2], 1.0)
        for vi, pair in enumerate(self.veh):
            veh_attr.data[vi].vector = pair
        mesh.materials.append(get_transit_material())
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        return obj


def add_common_bus_lights(tb: TransitBuilder, W: float, L: float, light_z: float, led_z: float, detailed: bool):
    for sx in (-1.0, 1.0):
        tb.add_box((sx * (W * 0.36), L * 0.503, light_z), (0.34, 0.06, 0.18), HEADLIGHT, 3.0)
        tb.add_box((sx * (W * 0.36), -L * 0.503, light_z + 0.08), (0.28, 0.06, 0.24), TAILLIGHT, 4.0)
    # Front amber route LED matrix
    tb.add_box((0.0, L * 0.505, led_z), (W * 0.48, 0.05, 0.20), ROUTE_LED, 5.0)
    if detailed:
        tb.add_box((0.0, -L * 0.505, led_z - 0.08), (W * 0.28, 0.05, 0.18), ROUTE_LED, 5.0)


def add_side_windows(tb: TransitBuilder, W: float, y0: float, y1: float, z: float, h: float, count: int):
    span = y1 - y0
    gap = 0.22
    seg = (span - gap * (count - 1)) / count
    for i in range(count):
        cy = y0 + i * (seg + gap) + seg * 0.5
        for sx in (-1.0, 1.0):
            tb.add_box((sx * (W * 0.504), cy, z), (0.04, seg, h), WIN_WARM, 6.0)


def build_bus_city(lod: int, col):
    """MAZ-203 solo Kyivpastrans bus (12.0 x 2.55 x 3.05 m)."""
    tb = TransitBuilder()
    d = lod == 0
    L, W, H = 12.0, 2.55, 3.05
    tb.add_box((0, 0, 1.56), (W, L, H - 0.36), KPT_YELLOW, 2.0, 0.78, 0.98)
    tb.add_box((0, 0, H - 0.08), (W * 0.94, L * 0.96, 0.16), ROOF_GREY, 2.0, 0.88, 1.0)
    if d:
        tb.add_box((0, 0, 0.46), (W * 1.01, L * 0.99, 0.22), TRIM_DARK, 2.0, 0.68, 0.80)
        # Roof AC unit
        tb.add_box((0, 0.6, H + 0.14), (1.45, 2.30, 0.26), BODY_WHITE, 2.0, 0.88, 0.98)
        # 3 right-side doors
        for dy in (4.1, 0.2, -3.7):
            tb.add_box((W * 0.508, dy, 1.38), (0.04, 1.05, 1.98), TRIM_DARK, 2.0, 0.70, 0.84)
    # Windshield + side passenger windows (night-lit)
    tb.add_box((0, L * 0.502, 1.90), (W * 0.88, 0.06, 1.32), GLASS_DARK, 1.0)
    tb.add_box((0, -L * 0.502, 1.95), (W * 0.78, 0.06, 0.96), WIN_WARM, 6.0)
    add_side_windows(tb, W, -5.2, 4.9, 1.92, 1.06, 5 if d else 3)
    add_common_bus_lights(tb, W, L, 0.78, 2.72, d)
    for wy in (3.6, -2.9):
        for wx in (-W * 0.47, W * 0.47):
            tb.add_wheel(wx, wy, 0.48, 0.28, d)
    return tb.to_object(f"bus_city_lod{lod}", col)


def build_bus_articulated(lod: int, col):
    """MAZ-215 articulated Kyivpastrans bus (18.5 x 2.55 x 3.20 m)."""
    tb = TransitBuilder()
    d = lod == 0
    W, H = 2.55, 3.12
    # Front section (+Y)
    tb.add_box((0, 3.95, 1.60), (W, 10.6, H - 0.36), KPT_YELLOW, 2.0, 0.78, 0.98)
    tb.add_box((0, 3.95, H - 0.04), (W * 0.94, 10.4, 0.16), ROOF_GREY, 2.0, 0.88, 1.0)
    # Center accordion bellows
    tb.add_box((0, -1.95, 1.60), (W * 0.94, 1.45, H - 0.48), BELLOWS_DARK, 2.0, 0.62, 0.76)
    # Rear section (-Y)
    tb.add_box((0, -5.95, 1.60), (W, 6.8, H - 0.36), KPT_YELLOW, 2.0, 0.78, 0.98)
    tb.add_box((0, -5.95, H - 0.04), (W * 0.94, 6.6, 0.16), ROOF_GREY, 2.0, 0.88, 1.0)
    if d:
        tb.add_box((0, 3.95, 0.46), (W * 1.01, 10.5, 0.22), TRIM_DARK, 2.0, 0.68, 0.80)
        tb.add_box((0, -5.95, 0.46), (W * 1.01, 6.7, 0.22), TRIM_DARK, 2.0, 0.68, 0.80)
        tb.add_box((0, 4.2, H + 0.16), (1.45, 2.2, 0.24), BODY_WHITE, 2.0, 0.88, 0.98)
        tb.add_box((0, -6.0, H + 0.16), (1.35, 1.8, 0.22), BODY_WHITE, 2.0, 0.88, 0.98)
    # Windshield + lit windows
    tb.add_box((0, 9.26, 1.94), (W * 0.88, 0.06, 1.32), GLASS_DARK, 1.0)
    tb.add_box((0, -9.36, 1.96), (W * 0.78, 0.06, 0.96), WIN_WARM, 6.0)
    add_side_windows(tb, W, -0.9, 8.3, 1.94, 1.08, 4 if d else 2)
    add_side_windows(tb, W, -8.8, -3.0, 1.94, 1.08, 3 if d else 2)
    for sx in (-1.0, 1.0):
        tb.add_box((sx * (W * 0.36), 9.28, 0.78), (0.34, 0.06, 0.18), HEADLIGHT, 3.0)
        tb.add_box((sx * (W * 0.36), -9.38, 0.86), (0.28, 0.06, 0.24), TAILLIGHT, 4.0)
    tb.add_box((0.0, 9.29, 2.76), (W * 0.48, 0.05, 0.20), ROUTE_LED, 5.0)
    for wy in (6.8, -0.2, -6.9):
        for wx in (-W * 0.47, W * 0.47):
            tb.add_wheel(wx, wy, 0.48, 0.28, d)
    return tb.to_object(f"bus_articulated_lod{lod}", col)


def build_trolleybus(lod: int, col):
    """Bogdan T701 Kyiv trolleybus (12.0 x 2.55 x 3.75 m w/ twin roof collector poles)."""
    tb = TransitBuilder()
    d = lod == 0
    L, W, H = 12.0, 2.55, 3.12
    tb.add_box((0, 0, 1.60), (W, L, H - 0.36), BODY_WHITE, 2.0, 0.82, 0.98)
    tb.add_box((0, 0, 0.96), (W * 1.008, L * 0.99, 0.46), STRIPE_BLUE, 2.0, 0.80, 0.95)
    tb.add_box((0, 0, 2.86), (W * 1.008, L * 0.99, 0.22), KPT_YELLOW, 2.0, 0.86, 0.98)
    tb.add_box((0, 0, H - 0.02), (W * 0.94, L * 0.96, 0.16), ROOF_GREY, 2.0, 0.88, 1.0)
    # Roof resistor pack & twin slanted collector poles reaching toward overhead catenary
    tb.add_box((0, 1.2, H + 0.16), (1.35, 2.8, 0.26), ROOF_GREY, 2.0, 0.85, 0.95)
    for sx in (-0.32, 0.32):
        tb.add_rod((sx, 0.2, H + 0.20), (sx, -4.4, H + 2.05), 0.035, 6, TRIM_DARK, 2.0)
    tb.add_box((0, L * 0.502, 1.94), (W * 0.88, 0.06, 1.32), GLASS_DARK, 1.0)
    tb.add_box((0, -L * 0.502, 1.96), (W * 0.78, 0.06, 0.96), WIN_WARM, 6.0)
    add_side_windows(tb, W, -5.2, 4.9, 1.94, 1.06, 5 if d else 3)
    add_common_bus_lights(tb, W, L, 0.78, 2.76, d)
    for wy in (3.6, -2.9):
        for wx in (-W * 0.47, W * 0.47):
            tb.add_wheel(wx, wy, 0.48, 0.28, d)
    return tb.to_object(f"trolleybus_lod{lod}", col)


def build_marshrutka(lod: int, col):
    """Bogdan A092 iconic yellow Kyiv marshrutka minibus (7.8 x 2.32 x 2.78 m)."""
    tb = TransitBuilder()
    d = lod == 0
    L, W, H = 7.8, 2.32, 2.78
    tb.add_box((0, 0, 1.44), (W, L, H - 0.34), MARSHRUTKA_YELLOW, 2.0, 0.80, 0.98)
    tb.add_box((0, 0, H - 0.05), (W * 0.92, L * 0.94, 0.14), ROOF_GREY, 2.0, 0.88, 1.0)
    if d:
        tb.add_box((0, L * 0.506, 0.46), (W * 0.98, 0.14, 0.24), TRIM_DARK, 2.0)
        tb.add_box((0, -L * 0.506, 0.46), (W * 0.98, 0.14, 0.24), TRIM_DARK, 2.0)
    tb.add_box((0, L * 0.502, 1.76), (W * 0.86, 0.06, 1.08), GLASS_DARK, 1.0)
    tb.add_box((0, -L * 0.502, 1.78), (W * 0.74, 0.06, 0.82), WIN_WARM, 6.0)
    add_side_windows(tb, W, -3.2, 2.9, 1.76, 0.92, 4 if d else 2)
    add_common_bus_lights(tb, W, L, 0.74, 2.48, d)
    for wy in (2.3, -2.1):
        for wx in (-W * 0.47, W * 0.47):
            tb.add_wheel(wx, wy, 0.40, 0.24, d)
    return tb.to_object(f"marshrutka_lod{lod}", col)


def add_pantograph(tb: TransitBuilder, cy: float, base_z: float):
    """Simplified diamond roof pantograph."""
    top_z = base_z + 1.15
    tb.add_box((0, cy, base_z + 0.06), (0.85, 0.95, 0.12), TRIM_DARK, 2.0)
    tb.add_rod((-0.35, cy, base_z + 0.10), (-0.35, cy + 0.65, base_z + 0.62), 0.028, 5, TRIM_DARK, 2.0)
    tb.add_rod((0.35, cy, base_z + 0.10), (0.35, cy + 0.65, base_z + 0.62), 0.028, 5, TRIM_DARK, 2.0)
    tb.add_rod((-0.35, cy + 0.65, base_z + 0.62), (-0.35, cy, top_z), 0.028, 5, TRIM_DARK, 2.0)
    tb.add_rod((0.35, cy + 0.65, base_z + 0.62), (0.35, cy, top_z), 0.028, 5, TRIM_DARK, 2.0)
    tb.add_box((0, cy, top_z), (1.35, 0.12, 0.06), TRIM_DARK, 2.0)


def build_tram_classic(lod: int, col):
    """Tatra T3 classic Kyiv tram (14.0 x 2.50 x 3.65 m w/ pantograph, crimson & cream)."""
    tb = TransitBuilder()
    d = lod == 0
    L, W = 14.0, 2.50
    # Lower crimson body, upper cream window belt, grey roof
    tb.add_box((0, 0, 1.00), (W, L, 1.18), TATRA_RED, 2.0, 0.78, 0.96)
    tb.add_box((0, 0, 2.18), (W * 0.98, L * 0.98, 1.24), TATRA_CREAM, 2.0, 0.88, 0.98)
    tb.add_box((0, 0, 2.92), (W * 0.92, L * 0.94, 0.28), ROOF_GREY, 2.0, 0.86, 1.0)
    # Recessed bogies / steel wheels
    for by in (4.0, -4.0):
        tb.add_box((0, by, 0.36), (W * 0.76, 2.4, 0.42), TRIM_DARK, 2.0, 0.62, 0.74)
    add_pantograph(tb, 1.2, 3.04)
    tb.add_box((0, L * 0.495, 2.18), (W * 0.82, 0.06, 0.98), GLASS_DARK, 1.0)
    tb.add_box((0, -L * 0.495, 2.18), (W * 0.76, 0.06, 0.92), WIN_WARM, 6.0)
    add_side_windows(tb, W * 0.98, -6.1, 6.1, 2.18, 0.92, 6 if d else 3)
    add_common_bus_lights(tb, W, L, 0.92, 2.74, d)
    return tb.to_object(f"tram_classic_lod{lod}", col)


def build_tram_modern(lod: int, col):
    """Pesa Fokstrot 71-414K modern low-floor Kyiv tram (24.0 x 2.50 x 3.65 m, 3-section)."""
    tb = TransitBuilder()
    d = lod == 0
    W = 2.50
    # 3 sections with articulated dark bellows
    for sy, sl in ((8.2, 7.2), (0.0, 7.2), (-8.2, 7.2)):
        tb.add_box((0, sy, 1.56), (W, sl, 2.66), PESA_DARK, 2.0, 0.78, 0.96)
        tb.add_box((0, sy, 0.56), (W * 1.01, sl * 0.99, 0.28), PESA_YELLOW, 2.0, 0.88, 0.98)
        tb.add_box((0, sy, 2.98), (W * 0.92, sl * 0.95, 0.22), ROOF_GREY, 2.0, 0.86, 1.0)
        add_side_windows(tb, W, sy - sl * 0.42, sy + sl * 0.42, 1.88, 1.32, 3 if d else 2)
    for by in (4.1, -4.1):
        tb.add_box((0, by, 1.56), (W * 0.92, 1.15, 2.48), BELLOWS_DARK, 2.0, 0.62, 0.75)
    add_pantograph(tb, 0.0, 3.08)
    tb.add_box((0, 11.82, 1.86), (W * 0.88, 0.06, 1.48), GLASS_DARK, 1.0)
    tb.add_box((0, -11.82, 1.86), (W * 0.88, 0.06, 1.32), WIN_WARM, 6.0)
    for sx in (-1.0, 1.0):
        tb.add_box((sx * (W * 0.36), 11.83, 0.78), (0.34, 0.06, 0.18), HEADLIGHT, 3.0)
        tb.add_box((sx * (W * 0.36), -11.83, 0.86), (0.28, 0.06, 0.24), TAILLIGHT, 4.0)
    tb.add_box((0.0, 11.84, 2.74), (W * 0.50, 0.05, 0.22), ROUTE_LED, 5.0)
    return tb.to_object(f"tram_modern_lod{lod}", col)


TRANSIT_SPECS = [
    {"id": "bus_city", "mode": "bus", "builder": build_bus_city, "length": 12.0, "width": 2.55, "height": 3.05, "cruiseMs": 9.5},
    {"id": "bus_articulated", "mode": "bus", "builder": build_bus_articulated, "length": 18.5, "width": 2.55, "height": 3.20, "cruiseMs": 8.8},
    {"id": "trolleybus", "mode": "trolleybus", "builder": build_trolleybus, "length": 12.0, "width": 2.55, "height": 3.75, "cruiseMs": 9.0},
    {"id": "marshrutka", "mode": "marshrutka", "builder": build_marshrutka, "length": 7.8, "width": 2.32, "height": 2.78, "cruiseMs": 10.5},
    {"id": "tram_classic", "mode": "tram", "builder": build_tram_classic, "length": 14.0, "width": 2.50, "height": 3.65, "cruiseMs": 8.5},
    {"id": "tram_modern", "mode": "tram", "builder": build_tram_modern, "length": 24.0, "width": 2.50, "height": 3.65, "cruiseMs": 9.5},
]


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


def render_contact_sheet(preview_dir: Path, lod0_objects: list[bpy.types.Object]):
    preview_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 840
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88

    for obj in scene.objects:
        if obj.name.endswith("_lod1"):
            obj.hide_render = True

    for idx, obj in enumerate(lod0_objects):
        row = idx // 3
        col = idx % 3
        obj.location = Vector(((col - 1) * 16.5, -row * 26.0, 0.0))
        obj.rotation_euler = (0.0, 0.0, math.radians(-38))

    world = bpy.data.worlds.new("transit_preview_world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.58, 0.65, 0.74, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    sun_data = bpy.data.lights.new("sun", type="SUN")
    sun_data.energy = 3.2
    sun = bpy.data.objects.new("sun", sun_data)
    sun.rotation_euler = (math.radians(50), math.radians(14), math.radians(-36))
    scene.collection.objects.link(sun)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 38
    cam = bpy.data.objects.new("cam", cam_data)
    cam.location = Vector((0.0, -68.0, 26.0))
    direction = Vector((0.0, -12.0, 1.8)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam

    out_path = preview_dir / "transit_sheet.jpg"
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"Rendered contact sheet: {out_path}", flush=True)

    bpy.data.objects.remove(sun, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.worlds.remove(world, do_unlink=True)


def run(blend_path: Path, out_dir: Path, preview_dir: Path | None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = bpy.data.collections.new("KYIV_TRANSIT")
    bpy.context.scene.collection.children.link(root)

    lod0_objs = []
    entries = []

    for idx, spec in enumerate(TRANSIT_SPECS):
        vid = spec["id"]
        obj0 = spec["builder"](0, root)
        obj1 = spec["builder"](1, root)
        lod0_objs.append(obj0)

        rel0 = f"{vid}_lod0.glb"
        rel1 = f"{vid}_lod1.glb"
        export_glb(obj0, out_dir / rel0)
        export_glb(obj1, out_dir / rel1)

        t0 = tri_count(obj0)
        t1 = tri_count(obj1)
        entries.append({
            "index": idx,
            "id": vid,
            "mode": spec["mode"],
            "length": spec["length"],
            "width": spec["width"],
            "height": spec["height"],
            "cruiseMs": spec["cruiseMs"],
            "lod0": {"url": f"/environment/transit/{rel0}", "triangles": t0},
            "lod1": {"url": f"/environment/transit/{rel1}", "triangles": t1},
        })
        print(f"  {vid:18s} ({spec['mode']:10s}): lod0={t0:4d} tris, lod1={t1:4d} tris", flush=True)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "catalog.json").write_text(json.dumps({"version": 1, "transit": entries}, indent=2) + "\n")

    if preview_dir:
        render_contact_sheet(preview_dir, lod0_objs)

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
        elif args[i] == "--no-preview":
            preview = None
            i += 1
        else:
            i += 1
    run(blend, out, preview)
