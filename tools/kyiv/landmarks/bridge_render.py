"""Render bridges in Blender with the river, terrain and buildings around them.

blender -b --factory-startup -P bridge_render.py -- NAMES LOD SHOTS.json OUT_FOLDER [--final] [--bare] [--backs] [--size 1280x720]
SHOTS.json: {"shot": {"eye": [x,y,z], "look": [x,y,z], "fov": 45, "sun": [elevation, azimuth], "night": false}}
Positions are game metres, or use "at"/"to": [u, height above the deck, w] on the first bridge's axis.
--bare skips the surroundings for quick looks at the model alone. LOD -1 renders the collider.
--backs paints reversed faces red (the game does not draw them).
"""

import importlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
from bridge_kit import SURVEY
from kit import PALETTE, WORLD, linear, material



def module(name):
    """Import only the file that defines a bridge, so unfinished neighbors do not matter."""
    file = next(f for f in Path(__file__).parent.glob("bridges_*.py") if f'"{name}": (' in f.read_text())
    return importlib.import_module(file.stem)


GROUND = dict(terrain="8a8468", park="4c7038", road="4a4a4f", roof="6a5f5c")


def paint(name, rgb=None, rough=0.9):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    if rgb:
        node.inputs["Base Color"].default_value = (*(linear(v) for v in bytes.fromhex(rgb)), 1)
    node.inputs["Roughness"].default_value = rough
    return mat, node


def river():
    mat, node = paint("env_water", "1d4657", 0.12)
    node.inputs["Specular IOR Level"].default_value = 0.35
    tree = mat.node_tree
    noise, bump = tree.nodes.new("ShaderNodeTexNoise"), tree.nodes.new("ShaderNodeBump")
    place, scale = tree.nodes.new("ShaderNodeNewGeometry"), tree.nodes.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = (0.35, 0.12, 1)
    noise.inputs["Detail"].default_value = 4
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.25
    tree.links.new(place.outputs["Position"], scale.inputs[0])
    tree.links.new(scale.outputs[0], noise.inputs["Vector"])
    tree.links.new(noise.outputs[0], bump.inputs["Height"])
    tree.links.new(bump.outputs[0], node.inputs["Normal"])
    return mat


def tinted(name, rgb):
    """Buildings keep their vertex colors."""
    mat, node = paint(name, rgb)
    color = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    mat.node_tree.links.new(color.outputs[0], node.inputs["Base Color"])
    return mat


def surroundings(names, reach=900):
    mats = {k: paint(f"env_{k}", v)[0] for k, v in GROUND.items()}
    mats["water"], mats["wall"] = river(), tinted("env_wall", "9d8468")
    points = [p for n in names for l in SURVEY[n]["lines"].values() for p in l]
    xs, zs = zip(*points)
    for chunk in json.loads((WORLD / "manifest.json").read_text())["chunks"]:
        low, high = chunk["bounds"]["min"], chunk["bounds"]["max"]
        if (not chunk["id"].startswith("grid_") or low["x"] > max(xs) + reach or high["x"] < min(xs) - reach
                or low["z"] > max(zs) + reach or high["z"] < min(zs) - reach):
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(WORLD / Path(chunk["visualUrl"]).name))
        for obj in set(bpy.data.objects) - before:
            if obj.type == "MESH":
                key = obj.name.split(".")[0]
                obj.data.materials.clear()
                obj.data.materials.append(mats[key])
                if key == "water":
                    # Terrain samples ripple by a metre along the river; ponds keep their height.
                    for v in obj.data.vertices:
                        if v.co.z < 1.5:
                            v.co.z = -1
    bpy.ops.mesh.primitive_plane_add(size=30000, location=(sum(xs) / len(xs), -sum(zs) / len(zs), -0.97))
    bpy.context.object.data.materials.append(mats["water"])


def show_backs():
    """Paint the hidden side of every face red to expose reversed windings."""
    for mat in bpy.data.materials:
        if mat.name.startswith("env_"):
            continue
        mat.use_backface_culling = False
        tree = mat.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        place, glow = tree.nodes.new("ShaderNodeNewGeometry"), shader.inputs["Emission Strength"]
        shader.inputs["Emission Color"].default_value = (1, 0, 0, 1)
        tree.links.new(place.outputs["Backfacing"], glow)


def light(night, sun):
    scene = bpy.context.scene
    world = scene.world or bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    back = next(n for n in tree.nodes if n.type == "BACKGROUND")
    for link in list(back.inputs[0].links):
        tree.links.remove(link)
    lamp = bpy.data.objects.get("sun") or bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    if lamp.name not in scene.collection.objects:
        scene.collection.objects.link(lamp)
    high, turn = (math.radians(v) for v in sun)
    # azimuth is a compass bearing, clockwise from north
    way = Vector((math.sin(turn) * math.cos(high), math.cos(turn) * math.cos(high), math.sin(high)))
    lamp.rotation_euler = way.to_track_quat("Z", "Y").to_euler()
    lamp.data.angle = 0.01
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    place, split = tree.nodes.new("ShaderNodeTexCoord"), tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(place.outputs["Generated"], split.inputs[0])
    tree.links.new(split.outputs[2], ramp.inputs[0])
    tree.links.new(ramp.outputs[0], back.inputs[0])
    horizon, zenith = ramp.color_ramp.elements
    zenith.position = 0.6
    if night:
        # Late dusk, so unlit steel still reads against the sky.
        horizon.color, zenith.color = (0.2, 0.13, 0.13, 1), (0.015, 0.03, 0.09, 1)
        back.inputs[1].default_value = 0.9
        lamp.data.energy, lamp.data.color = 0.25, (0.6, 0.7, 1)
    else:
        horizon.color, zenith.color = (0.5, 0.68, 0.88, 1), (0.05, 0.17, 0.5, 1)
        back.inputs[1].default_value = 0.7
        lamp.data.energy, lamp.data.color = 4.6, (1, 0.87, 0.7)
    for name in PALETTE:
        if "emissive" in name:
            node = next(n for n in material(name).node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            node.inputs["Emission Color"].default_value = node.inputs["Base Color"].default_value
            node.inputs["Emission Strength"].default_value = 25 if night else 0


def run(names, lod, shots, folder, cycles, bare, backs, size):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    home = scene.collection
    names = names.split(",")
    for name in names:
        build, solid = module(name).MODELS[name]
        part = solid() if int(lod) < 0 else build(int(lod))
        obj = part.finish(home)
        obj.data.calc_loop_triangles()
        print("MODEL", name, "lod", lod, "triangles", len(obj.data.loop_triangles), "materials",
              [m.name for m in obj.data.materials], flush=True)
    if not bare:
        surroundings([module(n).AXES[n].name for n in names])
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.clip_start, camera.data.clip_end = 0.3, 12000
    home.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "CYCLES" if cycles else "BLENDER_EEVEE"
    if cycles:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == "METAL"
        scene.cycles.device = "GPU"
        scene.cycles.samples = 96
        scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = map(int, size.split("x"))
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90
    axis = module(names[0]).AXES[names[0]]
    for shot, view in json.loads(Path(shots).read_text()).items():
        spots = []
        for free, fixed in (("eye", "at"), ("look", "to")):
            x, y, z = axis(*view[fixed]) if fixed in view else view[free]
            spots.append(Vector((x, -z, y)))
        camera.location = spots[0]
        camera.rotation_euler = (spots[1] - spots[0]).to_track_quat("-Z", "Y").to_euler()
        camera.data.angle = math.radians(view.get("fov", 45))
        light(view.get("night", False), view.get("sun", [38, 215]))
        if backs:
            show_backs()
        scene.view_settings.exposure = view.get("exposure", 0.8 if view.get("night") else 0.25)
        scene.render.filepath = str((Path(folder) / f"{shot}.jpg").resolve())
        bpy.ops.render.render(write_still=True)
        print("SHOT", shot, flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    size = "1280x720"
    if "--size" in args:
        i = args.index("--size")
        size = args[i + 1]
        del args[i : i + 2]
    flags = {a for a in args if a.startswith("--")}
    run(*[a for a in args if a not in flags], "--final" in flags, "--bare" in flags, "--backs" in flags, size)
