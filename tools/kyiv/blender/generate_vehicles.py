"""Procedural Blender vehicle asset library for Kyiv (Phase 4 — Parked Vehicles).

Builds an editable ~/Desktop/kyiv_map/kyiv_vehicles.blend and exports
Draco-compressed GLBs under public/environment/vehicles/ plus catalog.json.

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
    -P tools/kyiv/blender/generate_vehicles.py -- [--blend PATH] [--out DIR] [--preview DIR]

Authoring uses Blender Z-up metres (ground = 0, forward = +Y); glTF export converts
to game Y-up metres (forward = -Z).
Every mesh carries:
  - COLOR_0 (linear byte vertex color; body panels neutral #DCDCDC so instance paint multiplies cleanly)
  - _VEH (float32 VEC2: x = partMask [0=body,1=glass,2=trim/tire,3=headlight,4=taillight,5=taxi/amber], y = aoShade [0.55..1.0])
"""

import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parents[3]
DEFAULT_BLEND = Path.home() / "Desktop/kyiv_map/kyiv_vehicles.blend"
DEFAULT_OUT = REPO / "public/environment/vehicles"
DEFAULT_PREVIEW = REPO / "docs/environment/blender"

BODY_NEUTRAL = "#DCDCDC"
GLASS_DARK = "#253447"
TIRE_DARK = "#1E2024"
TRIM_DARK = "#2E3136"
RIM_LIGHT = "#A8AFB8"
HEADLIGHT = "#FFF4D6"
TAILLIGHT = "#D92626"
AMBER = "#F2A918"
TAXI_SIGN = "#FFD233"
PLATE_WHITE = "#E8ECEF"
PLATE_BLUE = "#1B5FB8"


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


def get_vehicle_material():
    name = "kyiv_vehicle_material"
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = False
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.36
    vc = nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "COLOR_0"
    links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


class VehicleBuilder:
    def __init__(self):
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, int, int]] = []
        self.colors: list[tuple[float, float, float]] = []
        self.veh: list[tuple[float, float]] = []  # (partMask, aoShade)

    def add_box(
        self,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        color_hex: str,
        part_mask: float = 0.0,
        ao_base: float = 0.86,
        ao_top: float = 1.0,
        rot_x: float = 0.0,
        rot_z: float = 0.0,
        top_scale_x: float = 1.0,
        top_scale_y: float = 1.0,
        top_shift_y: float = 0.0,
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
            lx = v.co.x * sx
            ly = v.co.y * sy
            lz = v.co.z * sz
            is_top = v.co.z > 0.0
            if is_top:
                lx *= top_scale_x
                ly = ly * top_scale_y + top_shift_y
            p = rot @ Vector((lx, ly, lz))
            self.verts.append((cx + p.x, cy + p.y, cz + p.z))
            ao = ao_top if is_top else ao_base
            self.colors.append(scale_rgb(col, ao if part_mask < 2.5 else 1.0))
            self.veh.append((part_mask, ao))
        bm.verts.ensure_lookup_table()
        for f in bm.faces:
            ids = [off + vv.index for vv in f.verts]
            self.faces.append((ids[0], ids[1], ids[2]))
        bm.free()

    def add_wheel(
        self,
        cx: float,
        cy: float,
        cz: float,
        radius: float,
        width: float,
        sides: int,
        detailed: bool,
    ):
        # Tire cylinder along X axis
        self._add_x_cyl(cx, cy, cz, radius, width, sides, TIRE_DARK, 2.0, 0.72)
        if detailed:
            # Alloy rim cap on outboard face
            out_dir = 1.0 if cx >= 0 else -1.0
            rim_x = cx + out_dir * (width * 0.5 + 0.008)
            self._add_x_cyl(rim_x, cy, cz, radius * 0.60, 0.025, max(8, sides - 2), RIM_LIGHT, 2.0, 0.94)

    def _add_x_cyl(
        self,
        cx: float,
        cy: float,
        cz: float,
        radius: float,
        width: float,
        sides: int,
        color_hex: str,
        part_mask: float,
        ao: float,
    ):
        col = scale_rgb(srgb_to_linear(color_hex), ao)
        hx = width * 0.5
        off = len(self.verts)
        for sx in (-hx, hx):
            for s in range(sides):
                a = math.tau * s / sides
                vy = cy + math.cos(a) * radius
                vz = cz + math.sin(a) * radius
                self.verts.append((cx + sx, vy, vz))
                self.colors.append(col)
                self.veh.append((part_mask, ao))
        # Side faces
        for s in range(sides):
            sn = (s + 1) % sides
            i0 = off + s
            i1 = off + sn
            i2 = off + sides + sn
            i3 = off + sides + s
            self.faces.append((i0, i1, i2))
            self.faces.append((i0, i2, i3))
        # Caps
        c_left = len(self.verts)
        self.verts.append((cx - hx, cy, cz))
        self.colors.append(col)
        self.veh.append((part_mask, ao))
        c_right = len(self.verts)
        self.verts.append((cx + hx, cy, cz))
        self.colors.append(col)
        self.veh.append((part_mask, ao))
        for s in range(sides):
            sn = (s + 1) % sides
            self.faces.append((c_left, off + sn, off + s))
            self.faces.append((c_right, off + sides + s, off + sides + sn))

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

        mesh.materials.append(get_vehicle_material())
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        return obj


def build_vehicle(spec: dict, lod: int, col: bpy.types.Collection) -> bpy.types.Object:
    vb = VehicleBuilder()
    vid = spec["id"]
    L = spec["length"]
    W = spec["width"]
    H = spec["height"]
    wheel_r = spec["wheelR"]
    wheel_w = spec["wheelW"]
    clear = spec["clearance"]
    belt_h = spec["beltH"]
    cab_len = spec["cabLen"]
    cab_shift = spec["cabShift"]
    cab_top_sx = spec["cabTopSX"]
    cab_top_sy = spec["cabTopSY"]
    cab_top_shift = spec["cabTopShift"]
    boxy = spec.get("boxy", False)
    is_van = spec.get("isVan", False)
    is_taxi = spec.get("isTaxi", False)

    body_col = TAXI_SIGN if is_taxi else BODY_NEUTRAL
    detailed = lod == 0

    body_h = belt_h - clear
    body_cz = clear + body_h * 0.5
    cab_h = H - belt_h
    cab_cz = belt_h + cab_h * 0.5

    # Main lower body hull
    vb.add_box(
        (0.0, 0.0, body_cz),
        (W, L, body_h),
        body_col,
        part_mask=0.0,
        ao_base=0.68,
        ao_top=0.96,
        top_scale_x=0.985 if not boxy else 0.995,
        top_scale_y=0.97 if not boxy else 0.99,
    )

    if detailed:
        # Subtle underbody shadow slab
        vb.add_box(
            (0.0, 0.0, clear + 0.04),
            (W * 0.88, L * 0.88, 0.08),
            TRIM_DARK,
            part_mask=2.0,
            ao_base=0.55,
            ao_top=0.65,
        )
        # Front & rear bumpers
        bumper_h = 0.22 if not is_van else 0.26
        bumper_z = clear + bumper_h * 0.52
        vb.add_box((0.0, L * 0.502, bumper_z), (W * 0.96, 0.14, bumper_h), TRIM_DARK, 2.0, 0.72, 0.88)
        vb.add_box((0.0, -L * 0.502, bumper_z), (W * 0.96, 0.14, bumper_h), TRIM_DARK, 2.0, 0.72, 0.88)
        # Front grille
        vb.add_box((0.0, L * 0.506, bumper_z + 0.22), (W * 0.44, 0.06, 0.18), TRIM_DARK, 2.0, 0.65, 0.78)
        # Side skirts / lower cladding
        for sx in (-1.0, 1.0):
            vb.add_box((sx * W * 0.495, 0.0, clear + 0.09), (0.04, L * 0.54, 0.14), TRIM_DARK, 2.0, 0.70, 0.82)

    # Upper greenhouse / cabin
    if is_van:
        # Cargo box + forward cab
        vb.add_box(
            (0.0, cab_shift, cab_cz),
            (W * 0.96, cab_len, cab_h),
            body_col,
            part_mask=0.0,
            ao_base=0.90,
            ao_top=1.0,
            top_scale_x=0.95,
            top_scale_y=0.96,
            top_shift_y=-0.04,
        )
        # Windshield
        vb.add_box(
            (0.0, cab_shift + cab_len * 0.475, cab_cz + cab_h * 0.04),
            (W * 0.84, 0.09, cab_h * 0.62),
            GLASS_DARK,
            part_mask=1.0,
            ao_base=0.80,
            ao_top=0.98,
            rot_x=math.radians(16 if vid == "van_large" else 24),
        )
        # Front side windows
        win_len = 0.95 if vid == "van_large" else 1.05
        win_y = cab_shift + cab_len * 0.30
        for sx in (-1.0, 1.0):
            vb.add_box(
                (sx * W * 0.478, win_y, cab_cz + cab_h * 0.05),
                (0.05, win_len, cab_h * 0.54),
                GLASS_DARK,
                part_mask=1.0,
                ao_base=0.80,
                ao_top=0.95,
            )
        if detailed:
            # Rear cargo doors seam / glass strip
            vb.add_box(
                (0.0, cab_shift - cab_len * 0.492, cab_cz + cab_h * 0.08),
                (W * 0.72, 0.04, cab_h * 0.42),
                GLASS_DARK,
                part_mask=1.0,
                ao_base=0.78,
                ao_top=0.92,
            )
    else:
        # Passenger cabin glass block slightly inset, with body-colored roof cap
        vb.add_box(
            (0.0, cab_shift, cab_cz),
            (W * 0.88, cab_len, cab_h * 0.96),
            GLASS_DARK,
            part_mask=1.0,
            ao_base=0.78,
            ao_top=0.96,
            top_scale_x=cab_top_sx,
            top_scale_y=cab_top_sy,
            top_shift_y=cab_top_shift,
        )
        roof_len = cab_len * cab_top_sy * 1.02
        roof_y = cab_shift + cab_top_shift
        vb.add_box(
            (0.0, roof_y, H - 0.05),
            (W * 0.88 * cab_top_sx * 1.02, roof_len, 0.11),
            body_col,
            part_mask=0.0,
            ao_base=0.92,
            ao_top=1.0,
        )
        if detailed:
            # B-pillars for readability
            for sx in (-1.0, 1.0):
                vb.add_box(
                    (sx * W * 0.425, cab_shift - 0.06, cab_cz),
                    (0.06, 0.14, cab_h * 0.86),
                    TRIM_DARK,
                    part_mask=2.0,
                    ao_base=0.76,
                    ao_top=0.92,
                )
            # Side mirrors
            for sx in (-1.0, 1.0):
                vb.add_box(
                    (sx * (W * 0.50 + 0.07), cab_shift + cab_len * 0.34, belt_h + 0.08),
                    (0.16, 0.12, 0.10),
                    body_col,
                    part_mask=0.0,
                    ao_base=0.82,
                    ao_top=0.96,
                )
            # Roof rails for wagon/crossover/suv
            if vid in ("wagon", "crossover", "suv"):
                for sx in (-1.0, 1.0):
                    vb.add_box(
                        (sx * W * 0.33, roof_y, H + 0.03),
                        (0.05, roof_len * 0.82, 0.05),
                        TRIM_DARK,
                        part_mask=2.0,
                        ao_base=0.82,
                        ao_top=0.94,
                    )

    if is_taxi:
        vb.add_box(
            (0.0, cab_shift + cab_top_shift * 0.6, H + 0.085),
            (0.46, 0.22, 0.15),
            TAXI_SIGN,
            part_mask=5.0,
            ao_base=0.95,
            ao_top=1.0,
        )

    # Headlights & taillights
    light_z = clear + body_h * 0.60
    light_w = 0.34 if detailed else 0.38
    light_h = 0.16 if not boxy else 0.18
    for sx in (-1.0, 1.0):
        vb.add_box((sx * (W * 0.34), L * 0.503, light_z), (light_w, 0.05, light_h), HEADLIGHT, 3.0, 1.0, 1.0)
        vb.add_box((sx * (W * 0.34), -L * 0.503, light_z + 0.02), (light_w * 0.95, 0.05, light_h), TAILLIGHT, 4.0, 1.0, 1.0)
        if detailed:
            vb.add_box((sx * (W * 0.45), L * 0.495, light_z), (0.10, 0.06, light_h * 0.85), AMBER, 5.0, 1.0, 1.0)

    if detailed:
        # Ukrainian blue-stripe fictional license plates (front & rear)
        for sy in (1.0, -1.0):
            pz = clear + 0.26
            py = sy * (L * 0.512)
            vb.add_box((0.0, py, pz), (0.50, 0.02, 0.11), PLATE_WHITE, 2.0, 0.94, 0.98)
            vb.add_box((-0.22, py + sy * 0.004, pz), (0.06, 0.02, 0.11), PLATE_BLUE, 2.0, 0.90, 0.96)

    # 4 Wheels
    wb_front = L * 0.315
    wb_rear = -L * 0.325
    track_x = W * 0.455
    sides = 10 if detailed else 6
    for wx in (-track_x, track_x):
        for wy in (wb_front, wb_rear):
            vb.add_wheel(wx, wy, wheel_r, wheel_r, wheel_w, sides, detailed)

    return vb.to_object(f"{vid}_lod{lod}", col)


VEHICLE_SPECS = [
    {
        "id": "hatchback", "category": "passenger",
        "length": 4.15, "width": 1.78, "height": 1.48,
        "wheelR": 0.32, "wheelW": 0.21, "clearance": 0.16, "beltH": 0.84,
        "cabLen": 2.35, "cabShift": -0.34, "cabTopSX": 0.85, "cabTopSY": 0.72, "cabTopShift": -0.14,
        "weight": 0.20, "lod0Dist": 150, "maxDist": 460,
    },
    {
        "id": "sedan", "category": "passenger",
        "length": 4.65, "width": 1.82, "height": 1.46,
        "wheelR": 0.33, "wheelW": 0.22, "clearance": 0.16, "beltH": 0.84,
        "cabLen": 2.32, "cabShift": -0.12, "cabTopSX": 0.85, "cabTopSY": 0.66, "cabTopShift": -0.02,
        "weight": 0.21, "lod0Dist": 150, "maxDist": 460,
    },
    {
        "id": "wagon", "category": "passenger",
        "length": 4.72, "width": 1.82, "height": 1.50,
        "wheelR": 0.33, "wheelW": 0.22, "clearance": 0.16, "beltH": 0.86,
        "cabLen": 2.90, "cabShift": -0.38, "cabTopSX": 0.86, "cabTopSY": 0.78, "cabTopShift": -0.14,
        "weight": 0.10, "lod0Dist": 150, "maxDist": 460,
    },
    {
        "id": "crossover", "category": "passenger",
        "length": 4.48, "width": 1.85, "height": 1.64,
        "wheelR": 0.36, "wheelW": 0.23, "clearance": 0.21, "beltH": 0.96,
        "cabLen": 2.55, "cabShift": -0.26, "cabTopSX": 0.86, "cabTopSY": 0.74, "cabTopShift": -0.10,
        "weight": 0.16, "lod0Dist": 150, "maxDist": 460,
    },
    {
        "id": "suv", "category": "passenger",
        "length": 4.88, "width": 1.96, "height": 1.84,
        "wheelR": 0.40, "wheelW": 0.26, "clearance": 0.24, "beltH": 1.08,
        "cabLen": 3.05, "cabShift": -0.32, "cabTopSX": 0.88, "cabTopSY": 0.80, "cabTopShift": -0.10,
        "weight": 0.08, "lod0Dist": 150, "maxDist": 460,
    },
    {
        "id": "compact_old", "category": "passenger",
        "length": 4.10, "width": 1.68, "height": 1.44,
        "wheelR": 0.30, "wheelW": 0.19, "clearance": 0.16, "beltH": 0.82,
        "cabLen": 2.38, "cabShift": -0.28, "cabTopSX": 0.89, "cabTopSY": 0.80, "cabTopShift": -0.06,
        "boxy": True, "weight": 0.06, "lod0Dist": 150, "maxDist": 460,
    },
    {
        "id": "sedan_old", "category": "passenger",
        "length": 4.45, "width": 1.72, "height": 1.45,
        "wheelR": 0.31, "wheelW": 0.19, "clearance": 0.17, "beltH": 0.84,
        "cabLen": 2.15, "cabShift": -0.06, "cabTopSX": 0.89, "cabTopSY": 0.78, "cabTopShift": 0.0,
        "boxy": True, "weight": 0.05, "lod0Dist": 150, "maxDist": 460,
    },
    {
        "id": "taxi", "category": "taxi",
        "length": 4.55, "width": 1.80, "height": 1.55,
        "wheelR": 0.32, "wheelW": 0.21, "clearance": 0.16, "beltH": 0.85,
        "cabLen": 2.30, "cabShift": -0.14, "cabTopSX": 0.85, "cabTopSY": 0.68, "cabTopShift": -0.04,
        "isTaxi": True, "weight": 0.04, "lod0Dist": 150, "maxDist": 460,
    },
    {
        "id": "van_small", "category": "commercial",
        "length": 4.40, "width": 1.84, "height": 1.85,
        "wheelR": 0.34, "wheelW": 0.22, "clearance": 0.19, "beltH": 1.00,
        "cabLen": 3.05, "cabShift": -0.28, "cabTopSX": 0.94, "cabTopSY": 0.94, "cabTopShift": -0.04,
        "isVan": True, "weight": 0.06, "lod0Dist": 150, "maxDist": 460,
    },
    {
        "id": "van_large", "category": "commercial",
        "length": 5.75, "width": 2.02, "height": 2.52,
        "wheelR": 0.38, "wheelW": 0.24, "clearance": 0.22, "beltH": 1.12,
        "cabLen": 4.25, "cabShift": -0.35, "cabTopSX": 0.95, "cabTopSY": 0.96, "cabTopShift": -0.04,
        "isVan": True, "weight": 0.04, "lod0Dist": 150, "maxDist": 460,
    },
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
    scene.render.resolution_y = 820
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88

    # Hide LOD1 meshes for clean contact sheet
    for obj in scene.objects:
        if obj.name.endswith("_lod1"):
            obj.hide_render = True

    for idx, obj in enumerate(lod0_objects):
        row = idx // 5
        col = idx % 5
        obj.location = Vector(((col - 2) * 5.2, -row * 8.2, 0.0))
        obj.rotation_euler = (0.0, 0.0, math.radians(-35))

    world = bpy.data.worlds.new("veh_preview_world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.58, 0.65, 0.74, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    sun_data = bpy.data.lights.new("sun", type="SUN")
    sun_data.energy = 3.2
    sun = bpy.data.objects.new("sun", sun_data)
    sun.rotation_euler = (math.radians(48), math.radians(12), math.radians(-38))
    scene.collection.objects.link(sun)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 42
    cam = bpy.data.objects.new("cam", cam_data)
    cam.location = Vector((0.0, -28.0, 12.5))
    direction = Vector((0.0, -4.0, 0.9)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam

    out_path = preview_dir / "vehicles_sheet.jpg"
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"Rendered contact sheet: {out_path}", flush=True)

    bpy.data.objects.remove(sun, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.worlds.remove(world, do_unlink=True)


def run(blend_path: Path, out_dir: Path, preview_dir: Path | None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = bpy.data.collections.new("KYIV_VEHICLES")
    bpy.context.scene.collection.children.link(root)

    lod0_objs = []
    entries = []

    for idx, spec in enumerate(VEHICLE_SPECS):
        vid = spec["id"]
        obj0 = build_vehicle(spec, 0, root)
        obj1 = build_vehicle(spec, 1, root)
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
            "category": spec["category"],
            "length": spec["length"],
            "width": spec["width"],
            "height": spec["height"],
            "weight": spec["weight"],
            "isTaxi": bool(spec.get("isTaxi", False)),
            "lod0": {"url": f"/environment/vehicles/{rel0}", "triangles": t0},
            "lod1": {"url": f"/environment/vehicles/{rel1}", "triangles": t1},
        })
        print(f"  {vid:14s} ({spec['category']:10s}): lod0={t0:4d} tris, lod1={t1:4d} tris", flush=True)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "catalog.json").write_text(
        json.dumps({"version": 1, "vehicles": entries}, indent=2) + "\n"
    )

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
