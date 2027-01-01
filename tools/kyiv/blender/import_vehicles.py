"""Turns the Sketchfab car downloads into the game's vehicle library.

Usage:
  blender -b --factory-startup -P tools/kyiv/blender/import_vehicles.py -- \
    [--src DIR with the Sketchfab zips] [--preview PNG]

Writes public/environment/vehicles/<model>_lod{0,1}.glb and catalog.json.
Mesh contract (see src/shaders/vehicle.vert): one mesh, metres, forward = +Y in Blender
(-Z in game), ground at z = 0, origin midway between the axles, COLOR_0 plus _VEH
(x = part [0 paint, 1 glass, 2 trim/tyre, 3 head, 4 tail, 5 amber], y = shade;
0.72 = tyre and 0.94 = rim are the values the shader spins).
"""

import json
import math
import re
import sys
import tempfile
import zipfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "public/environment/vehicles"
SRC = Path.home() / "Desktop/kyiv_map/cars"

# Rules are (part, regex) matched against "material|object"; first hit wins, default trim.
# "lamp" becomes head or tail by which end of the car it is on.
MODELS = {
    "nissan_rogue_sport": {
        "zip": "2016-nissan-rogue-sport.zip", "file": "source/Nissan Rogue Sport.glb",
        "front": -1, "length": 4.38,
        "rules": [
            ("tire", r"^tire"), ("rim", r"^(qashqai16_silver2|steelwheel)"),
            ("paint", r"^qashqai16\|"), ("glass", r"^(glass_invisible|qashqai16_glass\|)"),
            ("tail", r"glass_b_red|glass_chmsl"), ("lamp", r"^qashqai16_(lights|chrome_dark|bastion)"),
            ("plate", r"^licenseplate"), ("chrome", r"^qashqai16_chrome"),
            ("drop", r"^(disc_brake|invis|screen|qashqai16_(alu_int|armrest|airbag|black2|blue|buttons|"
                     r"carpet|ceiling|domelight|doorhandle|doorpanel|engine|gauges|glass_b\||glass_int|"
                     r"glass_domelight|itp|key|mechanical|pedals|plastic\||plastic_detailed_white|"
                     r"plate_holder|rca|red|rubber|seat|speakers|steer|vents|yellow|silver\|))"),
        ],
    },
    "tesla_model_y": {
        "zip": "tesla-model-y-standard-2025.zip", "file": "source/Tesla_Model_Y_Standard_2025.glb",
        "front": 1, "length": 4.75,
        "rules": [
            ("tire", r"^Pirelli"), ("rim", r"^Helix2"), ("paint", r"^Stealth Grey"),
            ("drop", r"^(Cover\|Hood|Interior|White Seats|door_decor|Hidden|Seatbelt|interior_cup|ChargePort|"
                     r"Display|TrunkButton|Brakes|Glass_Lights)"),
            ("glass", r"^Glass"), ("amber", r"^(TurnSignal|Light\|)"), ("tail", r"^DarkRed"),
            ("lamp", r"^(Lamps|Reflector)"), ("plate", r"^Plates"),
        ],
    },
    "vw_tiguan": {
        "zip": "2022-volkswagen-tiguan-l-allspace.zip", "file": "FINAL_MODEL.fbx",
        "front": -1, "length": 4.70,
        "rules": [
            ("tire", r"^tire"), ("paint", r"^carpaint"),
            ("tail", r"^red_plastic.*trunk"), ("head", r"^(white_light|badge_L.*headlight)"),
            ("drop", r"^(glass.*headlight|inner|red_plastic|white_plastic|blue_plastic|breaks|blask)"),
            ("glass", r"^glass"), ("rim", r"^(chrome|black_metal)"),
        ],
    },
    "mazda_cx5": {
        "zip": "mazda-cx-5.zip", "file": "source/Mazda_HiPoly.fbx",
        "front": -1, "length": 4.55,
        "rules": [
            ("tire", r"^Protectors"), ("rim", r"^Wheels"), ("paint", r"^Main"),
            ("glass", r"^Glass"), ("head", r"^Lights"), ("tail", r"^BackLights"),
        ],
    },
    "audi_q5": {
        "zip": "2023-audi-q5-quattro-s-line-premium-plus-45-tfsi.zip", "file": "FINAL_MOEDL_Q5.fbx",
        "front": -1, "length": 4.68,
        "rules": [
            ("tire", r"^Audi:Tyer"), ("rim", r"^Audi:Rim"), ("paint", r"^Audi:dummy_material_1_166"),
            ("drop", r"^(Int_|Engine|Leather|Suspension|Audi:Breaks|DashBoard|Glass_Light|carbon)"),
            ("glass", r"^(Windows|Dark_glass)"), ("lamp", r"^Light_Map"),
        ],
    },
    "ford_escape": {
        "zip": "ford-escape-2021.zip", "file": "Ford Escape 2021.obj",
        "front": -1, "length": 4.58,
        "rules": [
            ("tire", r"Material_21\|"), ("paint", r"Material_01\|"),
            ("drop", r"Material_(05|04|15)\|"), ("glass", r"Material_07\|"),
            ("lamp", r"Material_(17|18|08)\|"), ("chrome", r"Material_(03|06|13)\|"),
        ],
    },
}

# Catalog order is the `kind` index baked into parked_*.bin and TrafficSimulation.
KINDS = [
    ("hatchback", "nissan_rogue_sport", 0.20),
    ("sedan", "tesla_model_y", 0.21),
    ("wagon", "vw_tiguan", 0.10),
    ("crossover", "mazda_cx5", 0.16),
    ("suv", "audi_q5", 0.08),
    ("compact_old", "nissan_rogue_sport", 0.06),
    ("sedan_old", "ford_escape", 0.05),
    ("taxi", "taxi", 0.04),
    ("van_small", "ford_escape", 0.06),
    ("van_large", "vw_tiguan", 0.04),
]
TAXI_BASE = "mazda_cx5"

# part -> (_VEH.x, _VEH.y, sRGB)
PARTS = {
    "paint": (0, 1.00, "#DCDCDC"), "glass": (1, 1.00, "#253447"), "trim": (2, 0.85, "#2A2D32"),
    "chrome": (2, 0.86, "#A8AFB8"), "plate": (2, 0.98, "#E8ECEF"), "tire": (2, 0.72, "#1E2024"),
    "rim": (2, 0.94, "#A8AFB8"), "hub": (2, 0.60, "#15171A"), "head": (3, 1.00, "#FFF4D6"),
    "tail": (4, 1.00, "#D92626"), "amber": (5, 1.00, "#F2A918"), "sign": (5, 1.00, "#FFD233"),
}
# LOD0 triangle budgets (wheel budgets are per wheel). LOD1 is a lofted hull, see loft().
BUDGET = {"paint": 7000, "glass": 900, "trim": 2200, "chrome": 600, "head": 250, "tail": 250,
          "amber": 60, "plate": 24, "tire": 220, "rim": 420}
SECTIONS, ANGLES = 30, 20
ENOUGH_SKY = 6  # escaping visibility rays, of 108 per triangle


def srgb_to_linear(hex_str):
    out = []
    for i in (1, 3, 5):
        c = int(hex_str[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def load_triangles(cfg, tmp):
    """Returns [(part, (v0, v1, v2))] in world space of the source file."""
    with zipfile.ZipFile(SRC / cfg["zip"]) as z:
        z.extractall(tmp)
    for inner in list(tmp.rglob("*.zip")):
        with zipfile.ZipFile(inner) as z:
            z.extractall(inner.parent)
    path = str(next(tmp.rglob(Path(cfg["file"]).name)))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = Path(path).suffix.lower()
    {".glb": bpy.ops.import_scene.gltf, ".fbx": bpy.ops.import_scene.fbx,
     ".obj": bpy.ops.wm.obj_import}[ext](filepath=path)
    bpy.context.view_layer.update()

    rules = [(part, re.compile(rx)) for part, rx in cfg["rules"]]
    tris = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        mesh, world = obj.data, obj.matrix_world
        mesh.calc_loop_triangles()
        parts = []
        for slot in obj.material_slots or [None]:
            key = f"{slot.material.name if slot and slot.material else '-'}|{obj.name}"
            parts.append(next((p for p, rx in rules if rx.search(key)), "trim"))
        points = [world @ v.co for v in mesh.vertices]
        for t in mesh.loop_triangles:
            part = parts[min(t.material_index, len(parts) - 1)]
            if part != "drop":
                tris.append((part, tuple(points[i] for i in t.vertices)))
    return tris


def find_wheels(tris):
    """Four (axle point, radius, half width) from the tyre triangles."""
    tyre = [v for part, vs in tris if part == "tire" for v in vs]
    mid = [(min(v[i] for v in tyre) + max(v[i] for v in tyre)) / 2 for i in range(2)]
    wheels = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = [v for v in tyre if (v.x - mid[0]) * sx > 0 and (v.y - mid[1]) * sy > 0]
            lo = Vector([min(v[i] for v in q) for i in range(3)])
            hi = Vector([max(v[i] for v in q) for i in range(3)])
            wheels.append(((lo + hi) / 2, (hi.z - lo.z) / 2, (hi.x - lo.x) / 2))
    return wheels


def normalise(cfg, tris):
    """Faces +Y, real length, ground at 0, origin midway between axles."""
    f = cfg["front"]
    tris = [(p, tuple(Vector((v.x * f, v.y * f, v.z)) for v in vs)) for p, vs in tris]
    ys = [v.y for _, vs in tris for v in vs]
    scale = cfg["length"] / (max(ys) - min(ys))
    tris = [(p, tuple(v * scale for v in vs)) for p, vs in tris]
    wheels = find_wheels(tris)
    origin = Vector((
        sum(w[0].x for w in wheels) / 4,
        sum(w[0].y for w in wheels) / 4,
        min(w[0].z - w[1] for w in wheels),
    ))
    tris = [(p, tuple(v - origin for v in vs)) for p, vs in tris]
    return tris, find_wheels(tris)


def split_wheels(tris, wheels):
    """Relabels everything inside a wheel cylinder as (tire|rim, wheel index)."""
    out = []
    for part, vs in tris:
        label = (part, None)
        if part not in ("paint", "glass"):
            for i, (c, r, hw) in enumerate(wheels):
                if all(math.hypot(v.y - c.y, v.z - c.z) <= r * 1.02 and abs(v.x - c.x) <= hw + 0.09
                       for v in vs):
                    mid = (vs[0] + vs[1] + vs[2]) / 3
                    outer = math.hypot(mid.y - c.y, mid.z - c.z) > r * 0.70
                    label = ("tire" if outer else "rim", i)
                    break
        if label[1] is None and part in ("tire", "rim"):
            label = ("trim" if part == "tire" else "chrome", None)
        out.append((label, vs))
    return out


def cull_hidden(tris):
    """Drops triangles no outside viewpoint at or above road level can see."""
    verts = [v for _, vs in tris for v in vs]
    tree = BVHTree.FromPolygons(verts, [(i, i + 1, i + 2) for i in range(0, len(verts), 3)])
    dirs = [Vector((0, 0, 1))]
    for elev, count in ((-0.12, 10), (0.35, 10), (0.9, 6)):
        dirs += [Vector((math.cos(a), math.sin(a), elev)).normalized()
                 for a in (math.tau * i / count for i in range(count))]
    paint = [v for (part, _), vs in tris if part == "paint" for v in vs]
    skin = BVHTree.FromPolygons(paint, [(i, i + 1, i + 2) for i in range(0, len(paint), 3)])
    keep = []
    for label, vs in tris:
        mid = (vs[0] + vs[1] + vs[2]) / 3
        if label[0] in ("trim", "chrome") and label[1] is None:
            out = Vector((mid.x, 0, mid.z - 0.7)).normalized()
            if skin.ray_cast(mid, out, 0.06)[0] is not None:
                continue  # a liner just under the bodywork: shows through once decimated
        samples = [mid] + [mid.lerp(v, 0.8) for v in vs]
        escapes = 0
        for s in samples:
            escapes += sum(tree.ray_cast(s + d * 0.004, d)[0] is None for d in dirs)
            if escapes >= ENOUGH_SKY:
                # Liners glimpsed through one panel gap stay below this and would
                # otherwise poke through the decimated paint.
                keep.append((label, vs))
                break
    return keep


def decimate(tri_list, budget):
    """Welds a triangle soup, drops specks and collapses it to roughly `budget` triangles."""
    verts = [v for vs in tri_list for v in vs]
    bm = bmesh.new()
    bverts = [bm.verts.new(v) for v in verts]
    for i in range(0, len(bverts), 3):
        bm.faces.new(bverts[i:i + 3])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.008)
    seen, specks = set(), []
    for start in bm.verts:
        if start in seen:
            continue
        seen.add(start)
        island, stack = [start], [start]
        while stack:
            for edge in stack.pop().link_edges:
                other = edge.verts[0] if edge.verts[1] in seen else edge.verts[1]
                if other not in seen:
                    seen.add(other)
                    island.append(other)
                    stack.append(other)
        if sum(f.calc_area() for f in {f for v in island for f in v.link_faces}) < 0.004:
            specks += island
    bmesh.ops.delete(bm, geom=specks, context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    count = len(bm.faces)
    mesh = bpy.data.meshes.new("part")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("part", mesh)
    bpy.context.scene.collection.objects.link(obj)
    if count > budget:
        obj.modifiers.new("dec", "DECIMATE").ratio = budget / count
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    result = evaluated.to_mesh()
    result.calc_loop_triangles()
    out_v = [tuple(v.co) for v in result.vertices]
    out_f = [tuple(t.vertices) for t in result.loop_triangles]
    evaluated.to_mesh_clear()
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)
    return out_v, out_f


def loft(tris):
    """Watertight low-poly shell: rays fired inwards around cross sections along the car.

    Collapsing a car made of loose panels tears holes at distance LODs; this cannot.
    """
    body = [(part, vs) for (part, wheel), vs in tris
            if wheel is None and not any(v.z > 0.85 and abs(v.x) > 0.95 for v in vs)]  # no mirrors
    verts = [v for _, vs in body for v in vs]
    tree = BVHTree.FromPolygons(verts, [(i, i + 1, i + 2) for i in range(0, len(verts), 3)])
    y0, y1 = min(v.y for v in verts), max(v.y for v in verts)
    rings = []
    for s in range(SECTIONS):
        # Cosine spacing puts more sections where the nose and tail curve away.
        y = (y0 + y1) / 2 - (y1 - y0) / 2 * 0.985 * math.cos(math.pi * s / (SECTIONS - 1))
        axis = Vector((0, y, 0.7))
        ring = []
        for a in range(ANGLES):
            t = math.radians(-32 + 244 * a / (ANGLES - 1))
            d = Vector((math.cos(t), 0, math.sin(t)))
            hit = tree.ray_cast(axis + d * 3.0, -d, 3.0)[0]
            ring.append(hit if hit else axis + d * 0.25)
        ring += [Vector((ring[-1].x * 0.8, y, 0.28)), Vector((ring[0].x * 0.8, y, 0.28))]
        rings.append(ring)
    n = len(rings[0])
    faces = []  # (corner points, ...) per panel, so both halves of a quad get one part
    for a_ring, b_ring in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.append([(a_ring[i], b_ring[i], b_ring[j]), (a_ring[i], b_ring[j], a_ring[j])])
    for ring, end, flip in ((rings[0], y0, False), (rings[-1], y1, True)):
        hub = sum(ring, Vector()) / n
        hub.y = end
        for i in range(n):
            j = (i + 1) % n
            faces.append([(hub, ring[j], ring[i]) if flip else (hub, ring[i], ring[j])])
    groups = {}
    for panel in faces:
        mid = sum((v for tri in panel for v in tri), Vector()) / (3 * len(panel))
        # Label by what the eye would hit, not by what lies nearest (often hidden trim).
        out = Vector((mid.x, 0, mid.z - 0.7)).normalized()
        index = tree.ray_cast(mid + out * 1.5, -out)[2]
        part = body[index if index is not None else tree.find_nearest(mid)[2]][0]
        if len(panel) == 1:
            part = "paint"  # nose and tail fans: mixed labels read as a starburst
        if part == "lamp":
            part = "head" if mid.y > 0 else "tail"
        v, f = groups.setdefault(part, ([], []))
        for tri in panel:
            f.append(tuple(range(len(v), len(v) + 3)))
            v.extend(tri)
    return list(groups.items())


def disc(cx, cy, cz, radius, outward, sides):
    ring = [(cx, cy + math.cos(math.tau * i / sides) * radius,
             cz + math.sin(math.tau * i / sides) * radius) for i in range(sides)]
    faces = [(sides, i, (i + 1) % sides) for i in range(sides)]
    if outward < 0:
        faces = [(a, c, b) for a, b, c in faces]
    return ring + [(cx, cy, cz)], faces


def cylinder_wheel(c, r, hw, sides=8):
    side = 1 if c.x > 0 else -1
    verts = [(c.x + x, c.y + math.cos(math.tau * i / sides) * r,
              c.z + math.sin(math.tau * i / sides) * r) for x in (-hw, hw) for i in range(sides)]
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces += [(i, j, sides + j), (i, sides + j, sides + i)]
    return [
        ("tire", (verts, faces)),
        ("tire", disc(c.x + side * hw, c.y, c.z, r, side, sides)),
        ("rim", disc(c.x + side * (hw + 0.005), c.y, c.z, r * 0.62, side, sides)),
    ]


def box(center, size):
    x, y, z = (s / 2 for s in size)
    v = [(center[0] + sx * x, center[1] + sy * y, center[2] + sz * z)
         for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    quads = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return v, [t for a, b, c, d in quads for t in ((a, b, c), (a, c, d))]


def build_lod(tris, wheels, lod):
    """List of (part, (verts, faces)) chunks."""
    if lod == 1:
        return loft(tris) + [chunk for wheel in wheels for chunk in cylinder_wheel(*wheel)]
    groups = {}
    for (part, wheel), vs in tris:
        if part == "lamp":
            part = "head" if vs[0].y > 0 else "tail"
        groups.setdefault((part, wheel), []).append(vs)
    chunks = [(part, decimate(soup, BUDGET[part])) for (part, _), soup in groups.items()]
    for c, r, hw in wheels:
        side = 1 if c.x > 0 else -1
        chunks.append(("hub", disc(c.x - side * hw * 0.3, c.y, c.z, r * 0.72, side, 12)))
    return chunks


def to_object(name, chunks):
    verts, faces, info = [], [], []
    for part, (v, f) in chunks:
        off = len(verts)
        verts += v
        faces += [tuple(i + off for i in face) for face in f]
        info += [PARTS[part]] * len(v)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    colour = mesh.color_attributes.new(name="COLOR_0", type="BYTE_COLOR", domain="CORNER")
    veh = mesh.attributes.new(name="_VEH", type="FLOAT2", domain="POINT")
    for i, (mask, shade, hex_str) in enumerate(info):
        if mask == 0:  # soft darkening towards the sills
            shade = 0.70 + 0.30 * min(1.0, max(0.0, verts[i][2] / 1.1))
        veh.data[i].vector = (mask, shade)
    for loop in mesh.loops:
        colour.data[loop.index].color = (*srgb_to_linear(info[loop.vertex_index][2]), 1.0)
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=math.radians(38))
    mat = bpy.data.materials.new("kyiv_vehicle_material")
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def export_glb(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
        export_apply=True, export_normals=True, export_texcoords=False, export_attributes=True,
        export_vertex_color="ACTIVE", export_materials="EXPORT", export_animations=False,
        export_draco_mesh_compression_enable=True, export_draco_position_quantization=14,
        export_draco_normal_quantization=10, export_draco_generic_quantization=12,
    )


def convert(name, chunks_by_lod, wheels):
    lods = []
    for lod, chunks in enumerate(chunks_by_lod):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obj = to_object(f"{name}_lod{lod}", chunks)
        export_glb(obj, OUT / f"{name}_lod{lod}.glb")
        pts = [v.co for v in obj.data.vertices]
        lods.append({"url": f"/environment/vehicles/{name}_lod{lod}.glb",
                     "triangles": len(obj.data.polygons)})
        size = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
        if lod == 0:
            width, length = size[0], size[1]
    entry = {
        "width": round(width * 0.92, 2),  # mirrors do not collide
        "length": round(length, 2),
        "height": round(max(p.z for p in pts), 2),  # from the hull: no antennas
        "wheelRadius": round(sum(w[1] for w in wheels) / 4, 3),
        "halfWheelbase": round(sum(abs(w[0].y) for w in wheels) / 4, 3),
        "lod0": lods[0], "lod1": lods[1],
    }
    print("CAR", name, entry["length"], entry["width"], entry["height"], entry["wheelRadius"],
          entry["halfWheelbase"], [l["triangles"] for l in lods], flush=True)
    return entry


def render_preview(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    names = [*MODELS, "taxi"]
    for lod in (0, 1):
        for i, name in enumerate(names):
            bpy.ops.import_scene.gltf(filepath=str(OUT / f"{name}_lod{lod}.glb"))
            obj = bpy.context.selected_objects[0]
            obj.rotation_mode = "XYZ"
            obj.rotation_euler.z += math.radians(125)
            obj.location = ((i % 4) * 6.0 + lod * 25.0, -(i // 4) * 5.5, 0)
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.color_type = "VERTEX"
    sc.render.resolution_x, sc.render.resolution_y = 2400, 700
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 49
    direction = Vector((0, -1, 0.65)).normalized()
    cam.location = Vector((21.5, -2.7, 0.6)) + direction * 60
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    if path.suffix == ".jpg":
        sc.render.image_settings.file_format = "JPEG"
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    global SRC
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = dict(zip(args[::2], args[1::2]))
    SRC = Path(opts.get("--src", SRC)).expanduser()
    OUT.mkdir(parents=True, exist_ok=True)

    built = {}
    for name, cfg in MODELS.items():
        with tempfile.TemporaryDirectory() as tmp:
            tris, wheels = normalise(cfg, load_triangles(cfg, Path(tmp)))
        tris = cull_hidden(split_wheels(tris, wheels))
        chunks = [build_lod(tris, wheels, lod) for lod in (0, 1)]
        built[name] = convert(name, chunks, wheels)
        if name == TAXI_BASE:
            top = built[name]["height"]
            sign = [("sign", box((0, -0.25, top + 0.06), (0.5, 0.22, 0.16)))]
            built["taxi"] = convert("taxi", [c + sign for c in chunks], wheels)

    entries = [
        {"index": i, "id": kind, "category": "taxi" if kind == "taxi" else "passenger",
         "weight": weight, "isTaxi": kind == "taxi", **built[model]}
        for i, (kind, model, weight) in enumerate(KINDS)
    ]
    (OUT / "catalog.json").write_text(json.dumps({"version": 1, "vehicles": entries}, indent=2) + "\n")
    if "--preview" in opts:
        render_preview(Path(opts["--preview"]).resolve())


if __name__ == "__main__":
    main()
