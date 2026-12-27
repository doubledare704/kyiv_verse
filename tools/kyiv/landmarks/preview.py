"""Render landmark views from Blender with game coordinates.

blender -b --factory-startup -P preview.py -- NAMES LOD OUT.png camx,y,z lookx,y,z [fov]
"""

import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
from generate import MODELS, collection


def run(names, lod, out, eye, target, fov="50"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    home = collection("preview", scene.collection)
    for name in names.split(","):
        MODELS[name][0](int(lod)).finish(home)
    place = lambda text: Vector((lambda x, y, z: (x, -z, y))(*map(float, text.split(","))))
    eye, target = place(eye), place(target)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.location = eye
    camera.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    camera.data.angle = math.radians(float(fov))
    camera.data.clip_end = 5000
    scene.collection.objects.link(camera)
    scene.camera = camera
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3
    sun.rotation_euler = (math.radians(50), 0, math.radians(-40))
    scene.collection.objects.link(sun)
    world = scene.world or bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.45, 0.6, 0.8, 1)
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 830
    scene.render.filepath = str(Path(out).resolve())
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    run(*sys.argv[sys.argv.index("--") + 1 :])
