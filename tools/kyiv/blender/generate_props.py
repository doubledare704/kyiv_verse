"""Procedural Blender street furniture & urban infrastructure library for Kyiv.

Builds an editable ~/Desktop/kyiv_map/kyiv_street_furniture.blend and exports
Draco-compressed GLBs under public/environment/street_props/ plus catalog.json.

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
    -P tools/kyiv/blender/generate_props.py -- [--blend PATH] [--out DIR] [--preview DIR]

Authoring uses Blender Z-up metres (ground = 0, forward = +Y); glTF export converts
to game Y-up metres (forward = -Z).
Every mesh carries:
  - COLOR_0 (linear byte vertex color)
  - _PROP (float32 VEC2: x = emissiveNight [0..2.2], y = surfaceKind [0=metal,1=stone,2=paint/wood,3=glass])
"""

import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parents[3]
DEFAULT_BLEND = Path.home() / "Desktop/kyiv_map/kyiv_street_furniture.blend"
DEFAULT_OUT = REPO / "public/environment/street_props"
DEFAULT_PREVIEW = REPO / "docs/environment/blender"


def srgb_to_linear(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    vals = []
    for i in (0, 2, 4):
        c = int(h[i : i + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (vals[0], vals[1], vals[2])


def scale_rgb(c: tuple[float, float, float], s: float) -> tuple[float, float, float]:
    return (min(1.0, max(0.0, c[0] * s)), min(1.0, max(0.0, c[1] * s)), min(1.0, max(0.0, c[2] * s)))


def get_prop_material():
    name = "kyiv_prop_material"
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = False
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.62
    vc = nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "COLOR_0"
    links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


class PropBuilder:
    def __init__(self):
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, int, int]] = []
        self.colors: list[tuple[float, float, float]] = []
        self.props: list[tuple[float, float]] = []  # (emissiveNight, surfaceKind)

    def add_box(
        self,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        color_hex: str,
        emissive: float = 0.0,
        kind: float = 0.0,
        rot_z: float = 0.0,
        rot_x: float = 0.0,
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
            shade = 0.85 + 0.15 * max(0.0, min(1.0, v.co.z + 0.5))
            self.colors.append(scale_rgb(col, shade if emissive == 0.0 else 1.0))
            self.props.append((emissive, kind))
        bm.verts.ensure_lookup_table()
        for f in bm.faces:
            ids = [off + vv.index for vv in f.verts]
            self.faces.append((ids[0], ids[1], ids[2]))
        bm.free()

    def add_cylinder(
        self,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        r0: float,
        r1: float,
        sides: int,
        color_hex: str,
        emissive: float = 0.0,
        kind: float = 0.0,
        cap_bottom: bool = True,
        cap_top: bool = True,
    ):
        a = Vector(p0)
        b = Vector(p1)
        axis = b - a
        if axis.length < 1e-5:
            return
        tangent = axis.normalized()
        ref = Vector((1, 0, 0)) if abs(tangent.x) < 0.85 else Vector((0, 1, 0))
        u = tangent.cross(ref).normalized()
        v = tangent.cross(u).normalized()
        col = srgb_to_linear(color_hex)
        base_idx = len(self.verts)
        for i, (pt, rad) in enumerate(((a, r0), (b, r1))):
            c = scale_rgb(col, (0.86 + 0.14 * i) if emissive == 0.0 else 1.0)
            for s in range(sides):
                ang = math.tau * s / sides
                wp = pt + (u * math.cos(ang) + v * math.sin(ang)) * rad
                self.verts.append((wp.x, wp.y, wp.z))
                self.colors.append(c)
                self.props.append((emissive, kind))
        for s in range(sides):
            sn = (s + 1) % sides
            self.faces.append((base_idx + s, base_idx + sn, base_idx + sides + sn))
            self.faces.append((base_idx + s, base_idx + sides + sn, base_idx + sides + s))
        if cap_bottom:
            for s in range(1, sides - 1):
                self.faces.append((base_idx, base_idx + s + 1, base_idx + s))
        if cap_top:
            t0 = base_idx + sides
            for s in range(1, sides - 1):
                self.faces.append((t0, t0 + s, t0 + s + 1))

    def add_sphere(
        self,
        center: tuple[float, float, float],
        rx: float,
        ry: float,
        rz: float,
        subdivisions: int,
        color_hex: str,
        emissive: float = 0.0,
        kind: float = 3.0,
    ):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        col = srgb_to_linear(color_hex)
        cx, cy, cz = center
        off = len(self.verts)
        for v in bm.verts:
            self.verts.append((cx + v.co.x * rx, cy + v.co.y * ry, cz + v.co.z * rz))
            self.colors.append(col)
            self.props.append((emissive, kind))
        bm.verts.ensure_lookup_table()
        for f in bm.faces:
            ids = [off + vv.index for vv in f.verts]
            self.faces.append((ids[0], ids[1], ids[2]))
        bm.free()

    def to_object(self, name: str, collection) -> bpy.types.Object:
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
        mesh.update()

        col_attr = mesh.color_attributes.new(name="COLOR_0", type="BYTE_COLOR", domain="POINT")
        for i, c in enumerate(self.colors):
            col_attr.data[i].color = (c[0], c[1], c[2], 1.0)

        prop_attr = mesh.attributes.new(name="_PROP", type="FLOAT2", domain="POINT")
        for i, pv in enumerate(self.props):
            prop_attr.data[i].vector = pv

        mesh.materials.append(get_prop_material())
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        return obj


# --- LIGHTING ---

def build_lamp_historic(col):
    pb = PropBuilder()
    iron = "#2b3036"
    pb.add_cylinder((0, 0, -0.05), (0, 0, 0.55), 0.24, 0.16, 8, iron, 0.0, 0.0)
    pb.add_cylinder((0, 0, 0.55), (0, 0, 1.15), 0.15, 0.10, 8, iron, 0.0, 0.0)
    pb.add_cylinder((0, 0, 1.15), (0, 0, 4.95), 0.095, 0.065, 8, iron, 0.0, 0.0)
    pb.add_box((0, 0, 4.95), (0.28, 0.28, 0.08), iron, 0.0, 0.0)
    # Lantern glass globe + decorative cap
    pb.add_sphere((0, 0, 5.25), 0.22, 0.22, 0.26, 1, "#ffe6b0", 1.9, 3.0)
    pb.add_cylinder((0, 0, 5.45), (0, 0, 5.68), 0.25, 0.04, 8, iron, 0.0, 0.0)
    return pb.to_object("lamp_historic", col)


def build_lamp_khreshchatyk(col):
    """Cast-iron standard of the main street: scrolled arms around the shaft, five milk-glass globes."""
    pb = PropBuilder()
    iron, glass = "#23292b", "#ffe9bd"
    for z0, z1, r0, r1 in ((-0.05, 0.35, 0.42, 0.40), (0.35, 1.25, 0.27, 0.20), (1.25, 1.42, 0.27, 0.24),
                           (1.42, 6.6, 0.115, 0.08), (3.3, 3.48, 0.17, 0.17), (6.55, 6.75, 0.17, 0.17), (6.75, 7.75, 0.06, 0.05)):
        pb.add_cylinder((0, 0, z0), (0, 0, z1), r0, r1, 8, iron, 0.0, 0.0)
    pb.add_sphere((0, 0, 8.02), 0.29, 0.29, 0.31, 1, glass, 1.9, 3.0)
    for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        curl = ((0.05, 5.75), (0.50, 5.55), (0.98, 5.80), (1.12, 6.28))
        for (a, za), (b, zb) in zip(curl, curl[1:]):
            pb.add_cylinder((x * a, y * a, za), (x * b, y * b, zb), 0.042, 0.036, 5, iron, 0.0, 0.0)
        brace = ((0.05, 6.65), (0.42, 6.42), (0.62, 6.08), (0.42, 5.90))
        for (a, za), (b, zb) in zip(brace, brace[1:]):
            pb.add_cylinder((x * a, y * a, za), (x * b, y * b, zb), 0.026, 0.024, 4, iron, 0.0, 0.0)
        pb.add_cylinder((x * 1.12, y * 1.12, 6.26), (x * 1.12, y * 1.12, 6.38), 0.13, 0.15, 6, iron, 0.0, 0.0)
        pb.add_sphere((x * 1.12, y * 1.12, 6.62), 0.25, 0.25, 0.27, 1, glass, 1.9, 3.0)
    return pb.to_object("lamp_khreshchatyk", col)


def build_lamp_avenue_single(col):
    pb = PropBuilder()
    steel = "#66707a"
    pb.add_cylinder((0, 0, -0.05), (0, 0, 0.45), 0.20, 0.15, 8, "#4c535a", 0.0, 0.0)
    pb.add_cylinder((0, 0, 0.45), (0, 0, 8.6), 0.13, 0.075, 8, steel, 0.0, 0.0)
    pb.add_cylinder((0, 0, 8.55), (0, 1.4, 9.3), 0.07, 0.055, 6, steel, 0.0, 0.0)
    pb.add_cylinder((0, 1.4, 9.3), (0, 2.35, 9.42), 0.055, 0.045, 6, steel, 0.0, 0.0)
    pb.add_box((0, 2.45, 9.38), (0.34, 0.68, 0.11), "#3b4248", 0.0, 0.0)
    pb.add_box((0, 2.45, 9.31), (0.26, 0.54, 0.04), "#eef5ff", 1.8, 3.0)
    return pb.to_object("lamp_avenue_single", col)


def build_lamp_avenue_double(col):
    pb = PropBuilder()
    steel = "#66707a"
    pb.add_cylinder((0, 0, -0.05), (0, 0, 0.55), 0.23, 0.17, 8, "#4c535a", 0.0, 0.0)
    pb.add_cylinder((0, 0, 0.55), (0, 0, 9.5), 0.15, 0.08, 8, steel, 0.0, 0.0)
    for sgn in (-1.0, 1.0):
        pb.add_cylinder((0, 0, 9.45), (0, sgn * 1.45, 10.18), 0.065, 0.05, 6, steel, 0.0, 0.0)
        pb.add_cylinder((0, sgn * 1.45, 10.18), (0, sgn * 2.45, 10.28), 0.05, 0.042, 6, steel, 0.0, 0.0)
        pb.add_box((0, sgn * 2.55, 10.24), (0.34, 0.68, 0.11), "#3b4248", 0.0, 0.0)
        pb.add_box((0, sgn * 2.55, 10.17), (0.26, 0.54, 0.04), "#eef5ff", 1.8, 3.0)
    return pb.to_object("lamp_avenue_double", col)


def build_lamp_park(col):
    pb = PropBuilder()
    iron = "#2e3a35"
    pb.add_cylinder((0, 0, -0.05), (0, 0, 0.4), 0.16, 0.11, 8, iron, 0.0, 0.0)
    pb.add_cylinder((0, 0, 0.4), (0, 0, 3.25), 0.075, 0.05, 8, iron, 0.0, 0.0)
    pb.add_sphere((0, 0, 3.45), 0.19, 0.19, 0.22, 1, "#ffe2a4", 1.85, 3.0)
    pb.add_cylinder((0, 0, 3.63), (0, 0, 3.78), 0.22, 0.03, 8, iron, 0.0, 0.0)
    return pb.to_object("lamp_park", col)


def build_lamp_residential(col):
    pb = PropBuilder()
    conc = "#9a9892"
    pb.add_cylinder((0, 0, -0.05), (0, 0, 6.4), 0.14, 0.095, 7, conc, 0.0, 1.0)
    pb.add_cylinder((0, 0, 6.3), (0, 1.25, 6.9), 0.05, 0.04, 6, "#5c6268", 0.0, 0.0)
    pb.add_box((0, 1.32, 6.86), (0.28, 0.52, 0.10), "#484d52", 0.0, 0.0)
    pb.add_box((0, 1.32, 6.80), (0.22, 0.40, 0.04), "#ffe5ba", 1.65, 3.0)
    return pb.to_object("lamp_residential", col)


# --- TRAFFIC (DSTU 4100:2021 / 2587:2021) ---

def build_traffic_light(col):
    pb = PropBuilder()
    pole = "#5d646b"
    pb.add_cylinder((0, 0, -0.05), (0, 0, 5.4), 0.11, 0.085, 8, pole, 0.0, 0.0)
    pb.add_cylinder((0, 0, 5.1), (0, 1.5, 5.1), 0.06, 0.055, 6, pole, 0.0, 0.0)
    # Main 3-aspect vehicle signal housing
    pb.add_box((0, 1.5, 4.75), (0.34, 0.24, 0.96), "#232629", 0.0, 0.0)
    pb.add_sphere((0, 1.63, 5.06), 0.11, 0.05, 0.11, 1, "#ff3c2e", 2.0, 3.0)   # red
    pb.add_sphere((0, 1.63, 4.75), 0.11, 0.05, 0.11, 1, "#ffbe2e", 0.45, 3.0)  # amber
    pb.add_sphere((0, 1.63, 4.44), 0.11, 0.05, 0.11, 1, "#2be66c", 2.0, 3.0)   # green
    # Pedestrian signal box lower on pole
    pb.add_box((0, 0.18, 2.75), (0.24, 0.18, 0.50), "#232629", 0.0, 0.0)
    pb.add_sphere((0, 0.28, 2.87), 0.075, 0.03, 0.075, 1, "#ff3c2e", 1.7, 3.0)
    pb.add_sphere((0, 0.28, 2.63), 0.075, 0.03, 0.075, 1, "#2be66c", 1.7, 3.0)
    return pb.to_object("traffic_light", col)


def _sign_pole(pb: PropBuilder):
    pb.add_cylinder((0, 0, -0.05), (0, 0, 2.55), 0.045, 0.042, 6, "#8a9299", 0.0, 0.0)


def build_sign_crossing(col):
    pb = PropBuilder()
    _sign_pole(pb)
    pb.add_box((0, 0.04, 2.65), (0.64, 0.04, 0.64), "#1f5fb8", 0.0, 2.0)
    pb.add_box((0, 0.065, 2.63), (0.42, 0.02, 0.36), "#f2f4f7", 0.0, 2.0)
    return pb.to_object("sign_crossing", col)


def build_sign_priority(col):
    pb = PropBuilder()
    _sign_pole(pb)
    # Diamond rotated 45 deg around Y
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for col_hex, sc in (("#f5f5f5", 0.62), ("#f0bd20", 0.46)):
        off = len(pb.verts)
        c = srgb_to_linear(col_hex)
        rot = Matrix.Rotation(math.radians(45), 3, "Y")
        for v in bm.verts:
            p = rot @ Vector((v.co.x * sc, v.co.y * 0.035, v.co.z * sc))
            pb.verts.append((p.x, 0.05 + p.y + (0.015 if col_hex == "#f0bd20" else 0.0), 2.65 + p.z))
            pb.colors.append(c)
            pb.props.append((0.0, 2.0))
        bm.verts.ensure_lookup_table()
        for f in bm.faces:
            ids = [off + vv.index for vv in f.verts]
            pb.faces.append((ids[0], ids[1], ids[2]))
    bm.free()
    return pb.to_object("sign_priority", col)


def build_sign_speed(col):
    pb = PropBuilder()
    _sign_pole(pb)
    pb.add_cylinder((0, 0.03, 2.65), (0, 0.065, 2.65), 0.32, 0.32, 12, "#cc2b2b", 0.0, 2.0)
    pb.add_cylinder((0, 0.055, 2.65), (0, 0.075, 2.65), 0.25, 0.25, 12, "#f2f4f7", 0.0, 2.0)
    return pb.to_object("sign_speed", col)


def build_sign_oneway(col):
    pb = PropBuilder()
    _sign_pole(pb)
    pb.add_box((0, 0.04, 2.65), (0.60, 0.04, 0.60), "#1f5fb8", 0.0, 2.0)
    pb.add_box((0, 0.068, 2.62), (0.14, 0.02, 0.36), "#f2f4f7", 0.0, 2.0)
    return pb.to_object("sign_oneway", col)


def build_bollard(col):
    pb = PropBuilder()
    pb.add_cylinder((0, 0, -0.04), (0, 0, 0.84), 0.085, 0.072, 8, "#2c3138", 0.0, 0.0)
    pb.add_cylinder((0, 0, 0.66), (0, 0, 0.74), 0.078, 0.078, 8, "#e6e9ec", 0.3, 2.0)
    pb.add_sphere((0, 0, 0.85), 0.075, 0.075, 0.05, 1, "#2c3138", 0.0, 0.0)
    return pb.to_object("bollard", col)


def build_guardrail(col):
    pb = PropBuilder()
    steel = "#9ca4ab"
    for sx in (-1.2, 0.0, 1.2):
        pb.add_box((sx, 0, 0.38), (0.09, 0.09, 0.80), "#6e767d", 0.0, 0.0)
    pb.add_box((0, 0.08, 0.62), (3.0, 0.09, 0.24), steel, 0.0, 0.0)
    return pb.to_object("guardrail", col)


def build_zebra_crossing(col):
    pb = PropBuilder()
    # 6 DSTU 2587 white stripes lifted +0.08 m above road ribbon
    for i in range(6):
        x = (i - 2.5) * 0.78
        pb.add_box((x, 0, 0.08), (0.42, 3.2, 0.025), "#eceae2", 0.0, 2.0)
    return pb.to_object("zebra_crossing", col)


# --- PUBLIC TRANSPORT ---

def build_bus_stop_glass(col):
    pb = PropBuilder()
    frame = "#2d343d"
    # Back posts & curved flat roof
    for sx in (-2.1, -0.7, 0.7, 2.1):
        pb.add_box((sx, -0.75, 1.25), (0.10, 0.10, 2.50), frame, 0.0, 0.0)
    for sx in (-2.1, 2.1):
        pb.add_box((sx, 0.55, 1.25), (0.09, 0.09, 2.50), frame, 0.0, 0.0)
    pb.add_box((0, -0.05, 2.54), (4.65, 1.85, 0.14), frame, 0.0, 0.0)
    # Tinted glass back & sides
    pb.add_box((0, -0.74, 1.32), (4.12, 0.04, 2.05), "#8eb8cc", 0.0, 3.0)
    for sx in (-2.1, 2.1):
        pb.add_box((sx, -0.10, 1.32), (0.04, 1.30, 2.05), "#8eb8cc", 0.0, 3.0)
    # Bench inside shelter
    pb.add_box((-0.4, -0.42, 0.48), (2.2, 0.42, 0.07), "#a67546", 0.0, 2.0)
    for bx in (-1.2, 0.4):
        pb.add_box((bx, -0.42, 0.24), (0.08, 0.34, 0.46), frame, 0.0, 0.0)
    # Illuminated ad / route lightbox panel on right side
    pb.add_box((1.55, -0.12, 1.25), (0.08, 1.05, 1.65), "#fff2cf", 1.35, 3.0)
    # Blue Kyivpastrans stop sign post
    pb.add_cylinder((2.45, 0.55, -0.04), (2.45, 0.55, 2.95), 0.055, 0.05, 6, frame, 0.0, 0.0)
    pb.add_box((2.45, 0.55, 2.75), (0.48, 0.08, 0.62), "#215eb0", 0.35, 2.0)
    return pb.to_object("bus_stop_glass", col)


def build_bus_stop_metal(col):
    pb = PropBuilder()
    paint = "#46606e"
    for sx in (-1.9, 1.9):
        pb.add_box((sx, -0.7, 1.22), (0.12, 0.12, 2.44), paint, 0.0, 0.0)
        pb.add_box((sx, -0.08, 1.22), (0.06, 1.26, 1.85), "#607c8a", 0.0, 2.0)
    pb.add_box((0, -0.7, 1.22), (3.8, 0.06, 1.92), "#607c8a", 0.0, 2.0)
    pb.add_box((0, -0.02, 2.46), (4.25, 1.72, 0.12), paint, 0.0, 0.0)
    pb.add_box((0, -0.38, 0.46), (2.4, 0.40, 0.07), "#9e6f43", 0.0, 2.0)
    pb.add_cylinder((2.2, 0.50, -0.04), (2.2, 0.50, 2.85), 0.05, 0.045, 6, paint, 0.0, 0.0)
    pb.add_box((2.2, 0.50, 2.68), (0.45, 0.07, 0.58), "#f0bf2c", 0.25, 2.0)
    return pb.to_object("bus_stop_metal", col)


def build_metro_pavilion(col):
    pb = PropBuilder()
    granite = "#5a5552"
    steel = "#2f3d35"
    # Granite low surround walls + stairwell opening frame
    pb.add_box((0, 0, 0.35), (5.6, 3.8, 0.70), granite, 0.0, 1.0)
    pb.add_box((0, 0, 0.72), (5.0, 3.2, 0.10), "#25292e", 0.0, 1.0)
    # Canopy columns & roof
    for sx in (-2.55, 2.55):
        for sy in (-1.65, 1.65):
            pb.add_box((sx, sy, 1.95), (0.22, 0.22, 2.60), steel, 0.0, 0.0)
    pb.add_box((0, 0, 3.30), (6.0, 4.2, 0.28), "#3e5948", 0.0, 0.0)
    pb.add_box((0, 0, 3.12), (5.4, 3.6, 0.06), "#e8f5ec", 0.9, 3.0)  # under-canopy light
    # Glowing green Kyiv Metro "M" pylon sign at front
    pb.add_cylinder((0, 2.0, 3.44), (0, 2.0, 4.45), 0.10, 0.08, 6, steel, 0.0, 0.0)
    pb.add_box((0, 2.0, 4.75), (0.92, 0.22, 0.78), "#1f9c4e", 2.1, 3.0)
    # Simple white/green "M" bars on front face
    pb.add_box((-0.26, 2.12, 4.75), (0.12, 0.04, 0.48), "#f4fff7", 2.2, 3.0)
    pb.add_box((0.26, 2.12, 4.75), (0.12, 0.04, 0.48), "#f4fff7", 2.2, 3.0)
    pb.add_box((-0.12, 2.12, 4.82), (0.12, 0.04, 0.34), "#f4fff7", 2.2, 3.0, rot_x=0.0)
    pb.add_box((0.12, 2.12, 4.82), (0.12, 0.04, 0.34), "#f4fff7", 2.2, 3.0, rot_x=0.0)
    return pb.to_object("metro_pavilion", col)


# --- EVERYDAY URBAN OBJECTS ---

def build_bench_park(col):
    pb = PropBuilder()
    wood = "#9e6b3d"
    iron = "#282e33"
    pb.add_box((0, 0.04, 0.46), (1.85, 0.44, 0.07), wood, 0.0, 2.0)
    pb.add_box((0, -0.18, 0.78), (1.85, 0.07, 0.34), wood, 0.0, 2.0, rot_x=-0.16)
    for sx in (-0.75, 0.75):
        pb.add_box((sx, 0.02, 0.23), (0.09, 0.44, 0.46), iron, 0.0, 0.0)
        pb.add_box((sx, -0.16, 0.62), (0.09, 0.09, 0.44), iron, 0.0, 0.0)
    return pb.to_object("bench_park", col)


def build_trash_bin(col):
    pb = PropBuilder()
    pb.add_cylinder((0, 0, -0.02), (0, 0, 0.78), 0.20, 0.23, 8, "#333a40", 0.0, 0.0)
    pb.add_cylinder((0, 0, 0.72), (0, 0, 0.80), 0.24, 0.24, 8, "#4c6b53", 0.0, 2.0)
    return pb.to_object("trash_bin", col)


def build_recycling_bin(col):
    pb = PropBuilder()
    pb.add_box((-0.42, 0, 0.64), (0.72, 0.62, 1.28), "#2c64b5", 0.0, 2.0)
    pb.add_box((0.42, 0, 0.64), (0.72, 0.62, 1.28), "#d9ae2b", 0.0, 2.0)
    pb.add_box((-0.42, 0, 1.30), (0.76, 0.66, 0.09), "#1f4680", 0.0, 2.0)
    pb.add_box((0.42, 0, 1.30), (0.76, 0.66, 0.09), "#a3811d", 0.0, 2.0)
    return pb.to_object("recycling_bin", col)


def build_bike_rack(col):
    pb = PropBuilder()
    steel = "#6f7a84"
    for sx in (-0.65, 0.0, 0.65):
        pb.add_cylinder((sx, -0.28, -0.02), (sx, -0.28, 0.76), 0.03, 0.03, 6, steel, 0.0, 0.0)
        pb.add_cylinder((sx, 0.28, -0.02), (sx, 0.28, 0.76), 0.03, 0.03, 6, steel, 0.0, 0.0)
        pb.add_cylinder((sx, -0.28, 0.76), (sx, 0.28, 0.76), 0.03, 0.03, 6, steel, 0.0, 0.0)
    return pb.to_object("bike_rack", col)


def build_kiosk(col):
    pb = PropBuilder()
    pb.add_box((0, 0, 1.35), (3.4, 2.2, 2.70), "#c8c2b4", 0.0, 2.0)
    pb.add_box((0, 0, 2.76), (3.75, 2.65, 0.24), "#38464d", 0.0, 0.0)
    # Warm glowing coffee/shopfront window + awning
    pb.add_box((0, 1.11, 1.48), (2.4, 0.06, 1.15), "#ffd896", 1.75, 3.0)
    pb.add_box((0, 1.32, 2.15), (2.8, 0.56, 0.14), "#9e3d35", 0.0, 2.0, rot_x=-0.35)
    pb.add_box((0, 1.24, 0.90), (2.5, 0.30, 0.08), "#5a4636", 0.0, 2.0)
    return pb.to_object("kiosk", col)


def build_planter(col):
    pb = PropBuilder()
    pb.add_box((0, 0, 0.34), (1.35, 1.35, 0.68), "#8f8980", 0.0, 1.0)
    pb.add_box((0, 0, 0.66), (1.16, 1.16, 0.10), "#4a3c30", 0.0, 1.0)
    pb.add_sphere((0, 0, 0.96), 0.52, 0.50, 0.38, 1, "#4a7a38", 0.0, 2.0)
    return pb.to_object("planter", col)


def build_utility_box(col):
    pb = PropBuilder()
    pb.add_box((0, 0, 0.56), (0.86, 0.52, 1.12), "#7b857e", 0.0, 0.0)
    pb.add_box((0, 0, 1.14), (0.92, 0.58, 0.06), "#5d6660", 0.0, 0.0)
    return pb.to_object("utility_box", col)


def build_cafe_umbrella(col):
    pb = PropBuilder()
    pb.add_cylinder((0, 0, 0), (0, 0, 0.76), 0.06, 0.06, 6, "#3a3f45", 0.0, 0.0)
    pb.add_cylinder((0, 0, 0.76), (0, 0, 0.82), 0.52, 0.52, 10, "#9e7247", 0.0, 2.0)
    pb.add_cylinder((0, 0, 0.82), (0, 0, 2.38), 0.035, 0.035, 6, "#42474d", 0.0, 0.0)
    pb.add_cylinder((0, 0, 2.05), (0, 0, 2.52), 1.38, 0.08, 8, "#d9ccb4", 0.0, 2.0)
    return pb.to_object("cafe_umbrella", col)


def build_playground(col):
    pb = PropBuilder()
    # Two small towers + slide + bridge
    for sx in (-1.3, 1.3):
        pb.add_box((sx, 0, 0.75), (1.1, 1.1, 1.50), "#4b7ab5", 0.0, 2.0)
        pb.add_box((sx, 0, 1.58), (1.28, 1.28, 0.16), "#e0a92d", 0.0, 2.0)
        pb.add_cylinder((sx, 0, 1.66), (sx, 0, 2.45), 0.82, 0.08, 4, "#c9463b", 0.0, 2.0)
    pb.add_box((0, 0, 0.95), (1.6, 0.82, 0.14), "#a87948", 0.0, 2.0)
    pb.add_box((2.35, 0, 0.52), (1.65, 0.58, 0.10), "#e0a92d", 0.0, 2.0, rot_x=0.0)
    return pb.to_object("playground", col)


PROP_SPECS = [
    # (id, category, builder, cullDist, isLamp, lightHeight, lightWarmth, colliderRadius, colliderHeight)
    ("lamp_historic",      "lighting", build_lamp_historic,      580, True,  5.3, 1.00, 0.18, 5.4),
    ("lamp_avenue_single", "lighting", build_lamp_avenue_single, 620, True,  9.3, 0.25, 0.20, 8.6),
    ("lamp_avenue_double", "lighting", build_lamp_avenue_double, 650, True, 10.2, 0.25, 0.22, 9.6),
    ("lamp_park",          "lighting", build_lamp_park,          460, True,  3.5, 1.00, 0.14, 3.4),
    ("lamp_residential",   "lighting", build_lamp_residential,   520, True,  6.8, 0.70, 0.18, 6.4),
    ("traffic_light",      "traffic",  build_traffic_light,      380, False, 0.0, 0.00, 0.18, 5.2),
    ("sign_crossing",      "traffic",  build_sign_crossing,      240, False, 0.0, 0.00, 0.00, 0.0),
    ("sign_priority",      "traffic",  build_sign_priority,      240, False, 0.0, 0.00, 0.00, 0.0),
    ("sign_speed",         "traffic",  build_sign_speed,         240, False, 0.0, 0.00, 0.00, 0.0),
    ("sign_oneway",        "traffic",  build_sign_oneway,        240, False, 0.0, 0.00, 0.00, 0.0),
    ("bollard",            "traffic",  build_bollard,            160, False, 0.0, 0.00, 0.00, 0.0),
    ("guardrail",          "traffic",  build_guardrail,          260, False, 0.0, 0.00, 0.00, 0.0),
    ("zebra_crossing",     "traffic",  build_zebra_crossing,     260, False, 0.0, 0.00, 0.00, 0.0),
    ("bus_stop_glass",     "transit",  build_bus_stop_glass,     420, False, 0.0, 0.00, 1.50, 2.6),
    ("bus_stop_metal",     "transit",  build_bus_stop_metal,     380, False, 0.0, 0.00, 1.35, 2.5),
    ("metro_pavilion",     "transit",  build_metro_pavilion,     620, False, 0.0, 0.00, 2.15, 3.4),
    ("bench_park",         "urban",    build_bench_park,         200, False, 0.0, 0.00, 0.00, 0.0),
    ("trash_bin",          "urban",    build_trash_bin,          150, False, 0.0, 0.00, 0.00, 0.0),
    ("recycling_bin",      "urban",    build_recycling_bin,      190, False, 0.0, 0.00, 0.00, 0.0),
    ("bike_rack",          "urban",    build_bike_rack,          180, False, 0.0, 0.00, 0.00, 0.0),
    ("kiosk",              "urban",    build_kiosk,              380, False, 0.0, 0.00, 1.45, 2.8),
    ("planter",            "urban",    build_planter,            200, False, 0.0, 0.00, 0.00, 0.0),
    ("utility_box",        "urban",    build_utility_box,        180, False, 0.0, 0.00, 0.00, 0.0),
    ("cafe_umbrella",      "urban",    build_cafe_umbrella,      240, False, 0.0, 0.00, 0.00, 0.0),
    ("playground",         "urban",    build_playground,         300, False, 0.0, 0.00, 1.40, 2.2),
    ("lamp_khreshchatyk",  "lighting", build_lamp_khreshchatyk,  650, True,  6.8, 0.90, 0.28, 7.6),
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


def render_contact_sheet(preview_dir: Path, objects: list[bpy.types.Object]):
    preview_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88

    for idx, obj in enumerate(objects):
        row = idx // 5
        col = idx % 5
        obj.location = Vector(((col - 2) * 7.5, -row * 8.0, 0.0))

    world = bpy.data.worlds.new("preview_world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.58, 0.65, 0.74, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    sun_data = bpy.data.lights.new("sun", type="SUN")
    sun_data.energy = 3.2
    sun = bpy.data.objects.new("sun", sun_data)
    sun.rotation_euler = (math.radians(52), math.radians(15), math.radians(-35))
    scene.collection.objects.link(sun)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 38
    cam = bpy.data.objects.new("cam", cam_data)
    cam.location = Vector((0.0, -52.0, 26.0))
    direction = Vector((0.0, -14.0, 2.2)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam

    out_path = preview_dir / "props_sheet.jpg"
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"Rendered contact sheet: {out_path}", flush=True)

    bpy.data.objects.remove(sun, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.worlds.remove(world, do_unlink=True)


def run(blend_path: Path, out_dir: Path, preview_dir: Path | None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = bpy.data.collections.new("KYIV_STREET_FURNITURE")
    bpy.context.scene.collection.children.link(root)
    cat_cols = {}
    created = []
    entries = []

    for idx, (pid, category, builder, cull_dist, is_lamp, light_h, light_w, col_r, col_h) in enumerate(PROP_SPECS):
        if category not in cat_cols:
            c = bpy.data.collections.new(category.upper())
            root.children.link(c)
            cat_cols[category] = c
        obj = builder(cat_cols[category])
        created.append(obj)
        rel = f"{category}/{pid}.glb"
        export_glb(obj, out_dir / rel)
        tc = tri_count(obj)
        entries.append({
            "index": idx,
            "id": pid,
            "category": category,
            "url": f"/environment/street_props/{rel}",
            "triangles": tc,
            "cullDist": cull_dist,
            "isLamp": is_lamp,
            "lightHeight": light_h,
            "lightWarmth": light_w,
            "colliderRadius": col_r,
            "colliderHeight": col_h,
        })
        print(f"  {pid:20s} ({category:8s}): {tc:4d} tris", flush=True)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "catalog.json").write_text(json.dumps({"version": 1, "props": entries}, indent=2) + "\n")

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
        elif args[i] == "--no-preview":
            preview = None
            i += 1
        else:
            i += 1
    run(blend, out, preview)
