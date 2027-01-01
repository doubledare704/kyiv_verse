"""Turn the downloaded people (static, unrigged, posed scans) into walking pedestrians.

Each model is split into limbs around hand-placed joints, re-posed into a neutral stance
(legs straight under the hips, arms hanging) and exported with two-bone skin weights that
src/world/pedestrians/walkCycle.ts animates. Vertex colour replaces the texture.

    blender -b --factory-startup -P tools/kyiv/blender/import_pedestrians.py -- [--src DIR]

Blender axes while building: +X the walker's right, +Y forward, +Z up (glTF: forward = -Z).
Writes public/environment/pedestrians/<id>_lod{0,1}.glb and catalog.json.
"""

import json
import math
import sys
import tempfile
import zipfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

ROOT = Path(__file__).resolve().parents[3]
SRC = Path("~/Desktop/kyiv_map/pedestrians").expanduser()
OUT = ROOT / "public/environment/pedestrians"

WORKING_TRIANGLES = 60_000
LOD_TRIANGLES = (8_000, 1_400)

# Must match PEDESTRIAN_BONES in walkCycle.ts.
BODY = 0
UPPER = {"r": 1, "l": 3}
FORE = {"r": 2, "l": 4}
THIGH = {"r": 5, "l": 8}
SHIN = {"r": 6, "l": 9}
FOOT = {"r": 7, "l": 10}
BONE_COUNT = 11
SIDES = ("r", "l")
SIGN = {"r": 1.0, "l": -1.0}

# Joints were read off gridded front and side views of each model at its real height.
MODELS = {
    "casual": {
        "zip": "midnight-casual.zip", "glb": "source/Midnight Casual.glb", "height": 1.68,
        "leg_radius": 0.10,
        "joints": {
            "neck": (0.055, -0.04, 1.42), "top": (0.07, 0.0, 1.66),
            "hip_r": (0.165, -0.01, 0.92), "knee_r": (0.15, -0.02, 0.49), "ankle_r": (0.103, -0.06, 0.095),
            "heel_r": (0.10, -0.13, 0.02), "toe_r": (0.10, 0.12, 0.02),
            "hip_l": (-0.01, -0.01, 0.92), "knee_l": (-0.07, -0.02, 0.49), "ankle_l": (-0.205, -0.06, 0.095),
            "heel_l": (-0.205, -0.13, 0.02), "toe_l": (-0.255, 0.12, 0.02),
            "shoulder_r": (0.215, -0.065, 1.33), "elbow_r": (0.235, -0.085, 1.085),
            "wrist_r": (0.27, 0.005, 0.81), "hand_r": (0.24, 0.04, 0.68),
            "shoulder_l": (-0.08, 0.015, 1.345), "elbow_l": (-0.098, 0.042, 1.095),
            "wrist_l": (-0.055, 0.08, 0.855), "hand_l": (-0.025, 0.105, 0.715),
        },
    },
    "dreads": {
        "zip": "orange-dreads-in-a-green-crochet-crop-top.zip",
        "glb": "source/Orange Dreads in a Green Crochet Crop Top.glb", "height": 1.70,
        "leg_radius": 0.12,
        # The raised left hand is replaced by a mirrored copy of the hanging right arm.
        "mirror_arm": ("r", "l"),
        "joints": {
            "neck": (0.055, -0.03, 1.45), "top": (0.065, 0.0, 1.68),
            "hip_r": (0.185, -0.01, 0.91), "knee_r": (0.165, -0.02, 0.49), "ankle_r": (0.103, -0.05, 0.11),
            "heel_r": (0.10, -0.11, 0.025), "toe_r": (0.09, 0.12, 0.025),
            "hip_l": (-0.02, -0.01, 0.91), "knee_l": (-0.07, -0.02, 0.49), "ankle_l": (-0.235, -0.04, 0.12),
            "heel_l": (-0.24, -0.09, 0.04), "toe_l": (-0.31, 0.11, 0.03),
            "shoulder_r": (0.20, -0.05, 1.36), "elbow_r": (0.265, -0.05, 1.085),
            "wrist_r": (0.30, -0.02, 0.91), "hand_r": (0.28, 0.01, 0.74),
            "shoulder_l": (-0.115, -0.05, 1.36), "elbow_l": (-0.125, -0.06, 1.095),
            "wrist_l": (-0.185, 0.06, 1.27), "hand_l": (-0.26, 0.11, 1.39),
        },
    },
    "hoodie": {
        "zip": "pondering-in-pink.zip", "glb": "source/Pondering in Pink.glb", "height": 1.66,
        "leg_radius": 0.11,
        # The hand-on-chin arm is replaced by a mirrored copy of the hanging left arm.
        "mirror_arm": ("l", "r"),
        "joints": {
            "neck": (0.08, -0.03, 1.41), "top": (0.09, 0.0, 1.64),
            "hip_r": (0.185, -0.01, 0.88), "knee_r": (0.185, 0.0, 0.47), "ankle_r": (0.147, -0.05, 0.095),
            "heel_r": (0.15, -0.12, 0.02), "toe_r": (0.15, 0.12, 0.02),
            "hip_l": (0.005, -0.01, 0.88), "knee_l": (-0.045, 0.0, 0.47), "ankle_l": (-0.22, -0.05, 0.10),
            "heel_l": (-0.205, -0.12, 0.02), "toe_l": (-0.25, 0.12, 0.02),
            "shoulder_r": (0.215, -0.07, 1.33), "elbow_r": (0.25, 0.08, 1.12),
            "wrist_r": (0.165, 0.10, 1.33), "hand_r": (0.12, 0.09, 1.43),
            "shoulder_l": (-0.075, 0.005, 1.33), "elbow_l": (-0.113, 0.048, 1.067),
            "wrist_l": (-0.10, 0.075, 0.80), "hand_l": (-0.075, 0.06, 0.69),
        },
    },
    "streetwear": {
        "zip": "urban-streetwear-look.zip", "glb": "source/Urban Streetwear Look.glb", "height": 1.81,
        "leg_radius": 0.10,
        # The right hand holds the bag strap: that arm stays put, and the black bag rides on the body.
        "static_arms": ("r",),
        "rigid_dark_box": ((0.05, 0.40), (0.79, 1.22)),
        "joints": {
            "neck": (0.0, 0.11, 1.55), "top": (0.0, 0.16, 1.80),
            "hip_r": (0.095, 0.07, 0.95), "knee_r": (0.07, 0.11, 0.50), "ankle_r": (0.03, 0.01, 0.12),
            "heel_r": (0.03, -0.055, 0.025), "toe_r": (0.03, 0.215, 0.025),
            "hip_l": (-0.095, 0.07, 0.95), "knee_l": (-0.135, 0.01, 0.50), "ankle_l": (-0.135, -0.19, 0.23),
            "heel_l": (-0.13, -0.28, 0.21), "toe_l": (-0.14, -0.14, 0.015),
            "shoulder_r": (0.22, 0.02, 1.425), "elbow_r": (0.265, -0.05, 1.175),
            "wrist_r": (0.17, 0.19, 1.067), "hand_r": (0.07, 0.28, 1.05),
            "shoulder_l": (-0.22, 0.09, 1.42), "elbow_l": (-0.255, 0.083, 1.165),
            "wrist_l": (-0.22, 0.18, 0.918), "hand_l": (-0.165, 0.215, 0.80),
        },
    },
}


def smoothstep(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.linalg.norm(v)


def srgb(linear):
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * np.power(linear, 1 / 2.4) - 0.055)


def skin_toned(linear):
    """Bare skin (and pink cloth): warm and fairly light. White trousers and jeans are not."""
    rgb = srgb(linear)
    return (rgb[:, 0] - rgb[:, 2] > 0.12) & (rgb[:, 0] > 0.35)


def read_mesh(obj):
    me = obj.data
    verts = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", verts)
    faces = np.array([p.vertices for p in me.polygons], dtype=np.int64)
    colours = np.empty(len(me.vertices) * 4, np.float32)
    me.color_attributes["COLOR_0"].data.foreach_get("color", colours)
    return verts.reshape(-1, 3), faces, colours.reshape(-1, 4)[:, :3].astype(float)


def make_object(name, verts, faces, colours):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces.tolist())
    rgba = np.ones((len(verts), 4), np.float32)
    rgba[:, :3] = colours
    attr = me.color_attributes.new("COLOR_0", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", rgba.ravel())
    me.color_attributes.active_color_index = 0
    for poly in me.polygons:
        poly.use_smooth = True
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def decimate(obj, triangles):
    mod = obj.modifiers.new("decimate", "DECIMATE")
    mod.ratio = min(1.0, triangles / len(obj.data.polygons))
    mod.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def load_model(cfg, tmp):
    """Texture baked to vertex colour, facing +Y, feet on the ground, at the real height."""
    with zipfile.ZipFile(SRC / cfg["zip"]) as archive:
        path = archive.extract(cfg["glb"], tmp)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    obj = next(o for o in bpy.data.objects if o.type == "MESH")
    world = obj.matrix_world.copy()
    obj.parent = None
    obj.data.transform(world)
    obj.matrix_world.identity()
    me = obj.data

    nodes = me.materials[0].node_tree
    node = next(n for n in nodes.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].links[0].from_node
    while node.type != "TEX_IMAGE":
        node = next(i.links[0].from_node for i in node.inputs if i.links)
    mapping = next(n for n in nodes.nodes if n.type == "MAPPING")  # KHR_texture_transform
    offset = np.array(mapping.inputs["Location"].default_value[:2])
    scale = np.array(mapping.inputs["Scale"].default_value[:2])
    width, height = node.image.size
    pixels = np.empty(width * height * 4, np.float32)
    node.image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(height, width, 4)[..., :3]

    loops = len(me.loops)
    uv = np.empty(loops * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    tri = (uv.reshape(-1, 2) * scale + offset).reshape(-1, 3, 2)
    # Sample a little inside each corner so the patchwork atlas does not bleed across charts.
    inner = (tri * 0.6 + tri.mean(axis=1, keepdims=True) * 0.4).reshape(-1, 2) % 1.0
    ix = np.minimum((inner[:, 0] * width).astype(int), width - 1)
    iy = np.minimum((inner[:, 1] * height).astype(int), height - 1)
    sample = pixels[iy, ix]
    linear = np.where(sample <= 0.04045, sample / 12.92, ((sample + 0.055) / 1.055) ** 2.4)
    loop_vertex = np.empty(loops, np.int32)
    me.loops.foreach_get("vertex_index", loop_vertex)
    total = np.zeros((len(me.vertices), 3))
    count = np.zeros(len(me.vertices))
    np.add.at(total, loop_vertex, linear)
    np.add.at(count, loop_vertex, 1)

    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.materials.clear()
    for attr in list(me.color_attributes):
        me.color_attributes.remove(attr)
    rgba = np.ones((len(me.vertices), 4), np.float32)
    rgba[:, :3] = total / np.maximum(count, 1)[:, None]
    me.color_attributes.new("COLOR_0", "FLOAT_COLOR", "POINT").data.foreach_set("color", rgba.ravel())

    bm = bmesh.new()
    bm.from_mesh(me)
    span = max(max(v.co[i] for v in bm.verts) - min(v.co[i] for v in bm.verts) for i in range(3))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=span * 4e-4)
    bm.to_mesh(me)
    bm.free()
    co = np.array([v.co for v in me.vertices])
    lo, hi = co.min(0), co.max(0)
    me.transform(
        Matrix.Rotation(math.pi, 4, "Z")
        @ Matrix.Scale(cfg["height"] / (hi[2] - lo[2]), 4)
        @ Matrix.Translation(-Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])))
    )
    decimate(obj, WORKING_TRIANGLES)
    return obj


def capsule_distance(verts, a, b, radius):
    ab = b - a
    t = np.clip((verts - a) @ ab / (ab @ ab), 0.0, 1.0)
    return np.linalg.norm(verts - a - t[:, None] * ab, axis=1) / radius


def largest_component(mask, faces):
    parent = np.arange(len(mask))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for f in faces:
        inside = [v for v in f if mask[v]]
        for v in inside[1:]:
            parent[find(v)] = find(inside[0])
    members = np.flatnonzero(mask)
    if not len(members):
        return mask
    roots = np.array([find(v) for v in members])
    keep = np.zeros(len(mask), bool)
    keep[members[roots == np.bincount(roots).argmax()]] = True
    return keep


def label_limbs(cfg, j, verts, faces, colours):
    """One bone per vertex, by distance to capsules around the posed skeleton."""
    centre = (j["hip_r"] + j["hip_l"]) / 2
    leg = cfg["leg_radius"]
    replaced = cfg.get("mirror_arm", (None, None))[1]
    capsules = [(BODY, centre, j["neck"], 0.15), (BODY, j["neck"], j["top"], 0.115)]
    for s in SIDES:
        inset = j["shoulder_" + s] * 0.6 + j["neck"] * 0.4
        capsules.append((BODY, j["hip_" + s] * 0.6 + centre * 0.4, inset, 0.09))
        capsules.append((THIGH[s], j["hip_" + s], j["knee_" + s], leg))
        capsules.append((SHIN[s], j["knee_" + s], j["ankle_" + s], leg * 0.85))
        capsules.append((FOOT[s], j["heel_" + s], j["toe_" + s], 0.075))
        capsules.append((FOOT[s], j["ankle_" + s], j["toe_" + s], 0.07))
        if s not in cfg.get("static_arms", ()):
            # The arm that is about to be replaced is taken generously: leftovers would float on the chest.
            wide = 1.4 if s == replaced else 1.0
            capsules.append((UPPER[s], j["shoulder_" + s], j["elbow_" + s], 0.055 * wide))
            capsules.append((FORE[s], j["elbow_" + s], j["wrist_" + s], 0.048 * wide))
            capsules.append((FORE[s], j["wrist_" + s], j["hand_" + s], 0.055 * wide))

    distance = np.full((len(verts), BONE_COUNT), np.inf)
    for bone, a, b, radius in capsules:
        distance[:, bone] = np.minimum(distance[:, bone], capsule_distance(verts, a, b, radius))

    # Only skin (or a pink sleeve) may be forearm or hand, so white trousers and jeans stay put;
    # saturated orange or dark hair is never arm. Wrist jewellery is whatever colour it is.
    rgb = srgb(colours)
    skin = skin_toned(colours)
    hair = rgb[:, 0] - rgb[:, 2] > 0.45
    for s in SIDES:
        wrist = np.linalg.norm(verts - j["wrist_" + s], axis=1) < 0.055
        if s == replaced:
            distance[(~(skin & (rgb[:, 0] > 0.45)) | hair) & ~wrist, FORE[s]] = np.inf
        else:
            distance[(~skin | hair) & ~wrist, FORE[s]] = np.inf
        distance[hair, UPPER[s]] = np.inf
        # A hand at the chin must not take the mouth and nose with it.
        face = verts[:, 2] > j["neck"][2] + 0.04
        distance[face, UPPER[s]] = np.inf
        distance[face, FORE[s]] = np.inf
    labels = distance.argmin(axis=1)

    for s in SIDES:
        arm = (labels == UPPER[s]) | (labels == FORE[s])
        stray = arm & ~largest_component(arm, faces)
        without = distance.copy()
        without[:, [UPPER[s], FORE[s]]] = np.inf
        labels[stray] = without[stray].argmin(axis=1)

    if "rigid_dark_box" in cfg:
        (x0, x1), (z0, z1) = cfg["rigid_dark_box"]
        dark = rgb.max(axis=1) < 0.2
        labels[dark & (verts[:, 0] > x0) & (verts[:, 0] < x1) & (verts[:, 2] > z0) & (verts[:, 2] < z1)] = BODY
    return labels


def crotch_height(j):
    return (j["hip_r"][2] + j["hip_l"][2]) / 2 - 0.15


def cut_fused_limbs(j, verts, faces, labels):
    """Drop triangles that glue a hand to a thigh, or one leg to the other."""
    face_labels = labels[faces]
    keep = np.ones(len(faces), bool)
    for s in SIDES:
        arm = np.isin(face_labels, (UPPER[s], FORE[s]))
        mixed = arm.any(axis=1) & ~arm.all(axis=1)
        near_shoulder = (np.linalg.norm(verts[faces] - j["shoulder_" + s], axis=2) < 0.13).all(axis=1)
        keep &= ~(mixed & ~near_shoulder)
    right = np.isin(face_labels, (THIGH["r"], SHIN["r"], FOOT["r"])).any(axis=1)
    left = np.isin(face_labels, (THIGH["l"], SHIN["l"], FOOT["l"])).any(axis=1)
    keep &= ~(right & left & (verts[faces][:, :, 2] < crotch_height(j)).any(axis=1))
    return faces[keep]


def cut_arm_leftovers(cfg, j, verts, faces, labels):
    """The inner side of a hanging forearm reads as cloth, so it stays behind on the body: drop it."""
    arm = np.isin(labels, [*UPPER.values(), *FORE.values()])
    leftover = np.zeros(len(verts), bool)
    for s in SIDES:
        if s in cfg.get("static_arms", ()) or s == cfg.get("mirror_arm", (None, None))[1]:
            continue
        near = np.minimum(capsule_distance(verts, j["elbow_" + s], j["wrist_" + s], 0.055),
                          capsule_distance(verts, j["wrist_" + s], j["hand_" + s], 0.06))
        leftover |= ~arm & (near < 1.0)
    return faces[~leftover[faces].any(axis=1)]


def local_colour(verts, colours, targets, donors):
    """Repaint each target with the median colour of its nearest donors."""
    donors = np.flatnonzero(donors)
    original = colours.copy()
    for i in np.flatnonzero(targets):
        near = np.argsort(np.linalg.norm(verts[donors] - verts[i], axis=1))[:40]
        colours[i] = np.median(original[donors[near]], axis=0)


def clean_hand_stains(cfg, j, verts, colours, labels):
    """A hand that rested on the trousers left its colour on them; repaint that spot from around it."""
    arm = np.isin(labels, [*UPPER.values(), *FORE.values()])
    trousers = ~arm & (verts[:, 2] < (j["hip_r"][2] + j["hip_l"][2]) / 2 + 0.03)
    for s in SIDES:
        if s in cfg.get("static_arms", ()) or s == cfg.get("mirror_arm", (None, None))[1]:
            continue
        distance = capsule_distance(verts, j["wrist_" + s], j["hand_" + s], 1.0)
        local_colour(verts, colours, trousers & (distance < 0.09),
                     trousers & (distance >= 0.09) & (distance < 0.18) & ~skin_toned(colours))


def skin_weights(j, verts, labels):
    """(bone A, bone B, share of B) per vertex: rigid along a limb, blended across each joint."""
    skin = np.zeros((len(verts), 3))
    skin[:, 0] = skin[:, 1] = labels
    centre = (j["hip_r"] + j["hip_l"]) / 2

    def blend(mask, a, b, joint, along, half):
        share = smoothstep(-half, half, (verts[mask] - joint) @ unit(along))
        skin[mask] = np.stack([np.full(len(share), a), np.full(len(share), b), share], axis=1)

    for s in SIDES:
        hip, knee, ankle = j["hip_" + s], j["knee_" + s], j["ankle_" + s]
        shoulder, elbow = j["shoulder_" + s], j["elbow_" + s]
        outward = SIGN[s] * (verts[:, 0] - centre[0])

        pelvis = (labels == THIGH[s]) | ((labels == BODY) & (verts[:, 2] < hip[2] + 0.1) & (outward > 0))
        blend(pelvis, BODY, THIGH[s], hip, knee - hip, 0.11)
        # Above the crotch the centre line stays with the pelvis, so the legs do not tear it apart.
        held = smoothstep(crotch_height(j) - 0.1, crotch_height(j), verts[pelvis, 2])
        skin[pelvis, 2] *= 1 - held * (1 - smoothstep(0.0, 0.08, outward[pelvis]))

        below_knee = (verts - knee) @ unit(ankle - knee) > -0.07
        blend(((labels == THIGH[s]) & below_knee) | (labels == SHIN[s]), THIGH[s], SHIN[s], knee, ankle - knee, 0.07)
        near_ankle = (verts - ankle) @ unit(ankle - knee) > -0.04
        blend(((labels == SHIN[s]) & near_ankle) | (labels == FOOT[s]), SHIN[s], FOOT[s], ankle, ankle - knee, 0.035)

        blend(labels == UPPER[s], BODY, UPPER[s], shoulder, elbow - shoulder, 0.06)
        past_elbow = (verts - elbow) @ unit(j["wrist_" + s] - elbow) > -0.05
        blend(((labels == UPPER[s]) & past_elbow) | (labels == FORE[s]), UPPER[s], FORE[s],
              elbow, j["wrist_" + s] - elbow, 0.05)
    return skin


def rotation(frm, to):
    return np.array(Vector(frm).normalized().rotation_difference(Vector(to).normalized()).to_matrix())


def neutral_pose(cfg, j):
    """Per-bone (R, rest joint, new joint) that stands the posed skeleton up straight."""
    bones = [(np.eye(3), np.zeros(3), np.zeros(3))] * BONE_COUNT
    new = {}
    centre = (j["hip_r"] + j["hip_l"]) / 2
    for s in SIDES:
        hip, knee, ankle = j["hip_" + s], j["knee_" + s], j["ankle_" + s]
        thigh, shin = np.linalg.norm(knee - hip), np.linalg.norm(ankle - knee)
        foot_x = centre[0] + SIGN[s] * 0.095
        down = unit(np.array([foot_x - hip[0], -0.02, -(thigh + shin)]))
        r_thigh = rotation(knee - hip, down)
        r_shin = rotation(r_thigh @ (ankle - knee), down) @ r_thigh
        r_foot = rotation(r_shin @ (j["toe_" + s] - j["heel_" + s]), (0, 1, 0)) @ r_shin
        new_knee = hip + down * thigh
        new_ankle = new_knee + down * shin
        bones[THIGH[s]] = (r_thigh, hip, hip)
        bones[SHIN[s]] = (r_shin, knee, new_knee)
        bones[FOOT[s]] = (r_foot, ankle, new_ankle)
        new.update({"hip_" + s: hip, "knee_" + s: new_knee, "ankle_" + s: new_ankle})

        shoulder, elbow, wrist = j["shoulder_" + s], j["elbow_" + s], j["wrist_" + s]
        new["shoulder_" + s] = shoulder
        if s in cfg.get("static_arms", ()):
            new["elbow_" + s] = elbow
            continue
        r_upper = rotation(elbow - shoulder, (SIGN[s] * 0.15, 0.0, -1.0))
        r_fore = rotation(r_upper @ (wrist - elbow), (SIGN[s] * 0.06, 0.1, -1.0)) @ r_upper
        new_elbow = shoulder + r_upper @ (elbow - shoulder)
        bones[UPPER[s]] = (r_upper, shoulder, shoulder)
        bones[FORE[s]] = (r_fore, elbow, new_elbow)
        new["elbow_" + s] = new_elbow
    return bones, new


def apply_pose(bones, verts, skin):
    moved = np.stack([(verts - rest) @ r.T + now for r, rest, now in bones], axis=1)
    index = np.arange(len(verts))
    a = moved[index, skin[:, 0].astype(int)]
    b = moved[index, skin[:, 1].astype(int)]
    return a + (b - a) * skin[:, 2:3]


def mirror_arm(cfg, new, verts, faces, colours, skin, labels):
    """Replace a posed arm by the other one, reflected onto its shoulder."""
    good, bad = cfg["mirror_arm"]
    faces = faces[~np.isin(labels[faces], (UPPER[bad], FORE[bad])).any(axis=1)]
    source = faces[np.isin(labels[faces], (UPPER[good], FORE[good])).any(axis=1)]
    used = np.unique(source)
    copy = verts[used].copy()
    mid = (new["shoulder_r"][0] + new["shoulder_l"][0]) / 2
    copy[:, 0] = 2 * mid - copy[:, 0]
    mirrored_shoulder = new["shoulder_" + good].copy()
    mirrored_shoulder[0] = 2 * mid - mirrored_shoulder[0]
    copy += new["shoulder_" + bad] - mirrored_shoulder

    swap = np.arange(BONE_COUNT)
    swap[[UPPER[good], FORE[good]]] = UPPER[bad], FORE[bad]
    copy_skin = skin[used].copy()
    copy_skin[:, :2] = swap[copy_skin[:, :2].astype(int)]
    remap = np.full(len(verts), -1)
    remap[used] = np.arange(len(used)) + len(verts)

    elbow = new["elbow_" + good].copy()
    elbow[0] = 2 * mid - elbow[0]
    new["elbow_" + bad] = elbow + (new["shoulder_" + bad] - mirrored_shoulder)
    return (
        np.vstack([verts, copy]),
        np.vstack([faces, remap[source][:, ::-1]]),  # reflection flips the winding
        np.vstack([colours, colours[used]]),
        np.vstack([skin, copy_skin]),
    )


def boundary_loops(faces):
    """Every open rim as simple cycles, including rims that pinch through a shared vertex."""
    edges = {(a, b) for f in faces.tolist() for a, b in zip(f, f[1:] + f[:1])}
    following = {}
    for a, b in sorted(edges):
        if (b, a) not in edges:  # walked against the face winding
            following.setdefault(b, []).append(a)
    loops = []
    while following:
        path = [next(iter(following))]
        while path[-1] in following:
            out = following[path[-1]]
            nxt = out.pop()
            if not out:
                del following[path[-1]]
            if nxt in path:
                at = path.index(nxt)
                loops.append(path[at:])
                del path[at + 1:]
            else:
                path.append(nxt)
        # A non-manifold spot breaks the rim; what was walked is still closed across the gap.
        loops.append(path)
    return [loop for loop in loops if len(loop) >= 3]


def limb_of(verts, skin, crotch):
    """Which separate limb each vertex is on: 0 trunk, 1/2 an arm, 3/4 a leg below the crotch."""
    bone = np.where(skin[:, 2] > 0.5, skin[:, 1], skin[:, 0]).astype(int)
    limb = np.zeros(len(verts), int)
    for number, s in enumerate(SIDES, 1):
        limb[np.isin(bone, (UPPER[s], FORE[s]))] = number
        limb[np.isin(bone, (THIGH[s], SHIN[s], FOOT[s])) & (verts[:, 2] < crotch)] = number + 2
    return limb


def split_by_limb(loop, limb):
    """A rim that runs down an arm and back up the ribs must be capped as two, or it webs them."""
    group = limb[loop]
    if not ((group == 3).any() and (group == 4).any()):
        group = np.where(group >= 3, 0, group)  # one leg and the hip above it are one surface
    turns = [i for i in range(len(loop)) if group[i] != group[i - 1]]
    if not turns:
        return [loop]
    loop = loop[turns[0]:] + loop[:turns[0]]
    cuts = [i - turns[0] for i in turns] + [len(loop)]
    return [loop[a:b] for a, b in zip(cuts, cuts[1:]) if b - a >= 3]


def fill_holes(verts, faces, colours, skin, crotch):
    """Close every open boundary left by the cuts with a smooth patch in the surrounding colour."""
    limb = limb_of(verts, skin, crotch)
    loops = [part for loop in boundary_loops(faces) for part in split_by_limb(loop, limb)]
    count = len(verts)
    extra_verts, extra_faces, extra_colours, extra_skin, rims = [], [], [], [], []
    for loop in loops:
        rim = verts[loop]
        centre = rim.mean(axis=0)

        def colour_at(point):
            """From the closest rim, so a long patch goes from top to trousers as the body does."""
            near = colours[loop][np.argsort(np.linalg.norm(rim - point, axis=1))[:12]]
            # A hand resting on jeans leaves a few skin vertices on the rim: do not paint the patch with them.
            warm = skin_toned(near)
            return np.median(near[warm if warm.mean() > 0.75 else ~warm], axis=0)
        # Concentric rings, so a large patch has inner vertices to relax instead of a star of slivers.
        rings = int(np.clip(round(np.linalg.norm(rim - centre, axis=1).mean() / 0.02), 1, 6))
        previous = loop
        for k in range(1, rings):
            ring = list(range(count + len(extra_verts), count + len(extra_verts) + len(loop)))
            points = rim + (centre - rim) * (k / rings)
            extra_verts.extend(points)
            extra_colours.extend(colour_at(point) for point in points)
            extra_skin.extend(skin[loop])
            for i in range(len(loop)):
                n = (i + 1) % len(loop)
                extra_faces.append([previous[i], previous[n], ring[n]])
                extra_faces.append([previous[i], ring[n], ring[i]])
            previous = ring
        middle = count + len(extra_verts)
        extra_verts.append(centre)
        extra_colours.append(colour_at(centre))
        extra_skin.append(skin[loop[np.linalg.norm(rim - centre, axis=1).argmin()]])
        extra_faces.extend([a, b, middle] for a, b in zip(previous, previous[1:] + previous[:1]))
    if not extra_verts:
        return verts, faces, colours, skin
    verts = np.vstack([verts, extra_verts])
    extra_faces = np.array(extra_faces)
    links = np.vstack([extra_faces[:, [0, 1]], extra_faces[:, [1, 2]], extra_faces[:, [2, 0]]])
    links = np.vstack([links, links[:, ::-1]])
    degree = np.bincount(links[:, 0], minlength=len(verts))
    for _ in range(40):
        total = np.zeros_like(verts)
        np.add.at(total, links[:, 0], verts[links[:, 1]])
        verts[count:] = total[count:] / degree[count:, None]
    return (
        verts, np.vstack([faces, extra_faces]),
        np.vstack([colours, extra_colours]), np.vstack([skin, extra_skin]),
    )


def heal_replaced_arm(cfg, j, verts, colours, skin, patched_from):
    """Where the removed arm lay: chest colour comes from the other side, the chin from the skin around it."""
    bad = cfg["mirror_arm"][1]
    covered = np.minimum.reduce([
        capsule_distance(verts, j[a + bad], j[b + bad], 0.075)
        for a, b in (("shoulder_", "elbow_"), ("elbow_", "wrist_"), ("wrist_", "hand_"))
    ]) < 1.3
    head = verts[:, 2] > j["neck"][2]
    # The chest under the arm was never photographed; on the head only the patches are, the rest is her face.
    stale = (skin[:, :2] == BODY).all(axis=1) & covered & ~head
    stale[patched_from:] = True
    tree = KDTree(patched_from)
    for i in range(patched_from):
        tree.insert(verts[i], i)
    tree.balance()
    mid = (j["shoulder_r"][0] + j["shoulder_l"][0]) / 2
    original = colours.copy()
    # The head is turned, so its mirror image is hair: the chin takes the nearest light skin instead.
    local_colour(verts, colours, stale & head, ~stale & head & skin_toned(colours) & (srgb(colours)[:, 0] > 0.75))
    for i in np.flatnonzero(stale & ~head):
        x, y, z = verts[i]
        _, nearest, distance = tree.find((2 * mid - x, y, z))
        if distance < 0.06:
            colours[i] = original[nearest]


def build(cfg, tmp):
    """Neutral-pose mesh (verts, faces, colours, skin) and the joints walkCycle.ts needs."""
    obj = load_model(cfg, tmp)
    verts, faces, colours = read_mesh(obj)
    j = {name: np.array(p, float) for name, p in cfg["joints"].items()}
    labels = label_limbs(cfg, j, verts, faces, colours)
    faces = cut_fused_limbs(j, verts, faces, labels)
    faces = cut_arm_leftovers(cfg, j, verts, faces, labels)
    clean_hand_stains(cfg, j, verts, colours, labels)
    skin = skin_weights(j, verts, labels)
    bones, new = neutral_pose(cfg, j)
    verts = apply_pose(bones, verts, skin)
    if "mirror_arm" in cfg:
        verts, faces, colours, skin = mirror_arm(cfg, new, verts, faces, colours, skin, labels)
    used = np.unique(faces)
    remap = np.full(len(verts), -1)
    remap[used] = np.arange(len(used))
    verts, colours, skin, faces = verts[used], colours[used], skin[used], remap[faces]
    patched_from = len(verts)
    verts, faces, colours, skin = fill_holes(verts, faces, colours, skin, crotch_height(j))
    if "mirror_arm" in cfg:
        heal_replaced_arm(cfg, j, verts, colours, skin, patched_from)

    # Both soles on the ground, hips centred over the origin.
    for s in SIDES:
        share = np.where(skin[:, 1] == FOOT[s], skin[:, 2], 0.0)
        drop = verts[share > 0.9, 2].min()
        verts[:, 2] -= drop * share
        new["ankle_" + s] = new["ankle_" + s] - np.array([0, 0, drop])
    origin = (new["hip_r"] + new["hip_l"]) / 2
    origin[2] = 0.0
    verts -= origin
    new = {name: p - origin for name, p in new.items()}
    for s in SIDES:
        sole = verts[(skin[:, 1] == FOOT[s]) & (skin[:, 2] > 0.9) & (verts[:, 2] < 0.05)]
        new["heel_" + s] = np.array([new["ankle_" + s][0], sole[:, 1].min() + 0.02, 0.0])
        new["toe_" + s] = np.array([new["ankle_" + s][0], sole[:, 1].max() - 0.04, 0.0])
    return verts, faces, colours, skin, new


def vertex_normals(verts, faces):
    face = np.cross(verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]])
    normals = np.zeros_like(verts)
    for corner in range(3):
        np.add.at(normals, faces[:, corner], face)
    return normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)


def make_lod(name, verts, faces, colours, skin, triangles):
    """Decimated copy. Weights ride through the collapse as vertex groups, so they follow the
    surface; colour is averaged from the nearest same-facing source vertices."""
    normals = vertex_normals(verts, faces)
    tree = KDTree(len(verts))
    for i, co in enumerate(verts):
        tree.insert(co, i)
    tree.balance()
    obj = make_object(name, verts, faces, colours)
    groups = [obj.vertex_groups.new(name=str(bone)) for bone in range(BONE_COUNT)]
    for i, (a, b, share) in enumerate(skin.tolist()):
        groups[int(a)].add([i], 1.0 - share, "ADD")
        groups[int(b)].add([i], share, "ADD")
    decimate(obj, triangles)
    lod_verts, lod_faces, lod_colours = read_mesh(obj)
    lod_normals = vertex_normals(lod_verts, lod_faces)
    lod_skin = np.zeros((len(lod_verts), 3))
    for i, vertex in enumerate(obj.data.vertices):
        ranked = sorted(((g.weight, g.group) for g in vertex.groups), reverse=True)
        (first, a), (second, b) = (ranked + [(0.0, ranked[0][1])])[:2]
        lod_skin[i] = a, b, second / (first + second)
        near = [k for _, k, _ in tree.find_n(lod_verts[i], 12) if normals[k] @ lod_normals[i] > 0.3]
        lod_colours[i] = colours[near or [tree.find(lod_verts[i])[1]]].mean(axis=0)
    obj.vertex_groups.clear()
    rgba = np.ones((len(lod_verts), 4), np.float32)
    rgba[:, :3] = lod_colours
    obj.data.color_attributes["COLOR_0"].data.foreach_set("color", rgba.ravel())
    obj.data.attributes.new("_SKIN", "FLOAT_VECTOR", "POINT").data.foreach_set(
        "vector", lod_skin.astype(np.float32).ravel())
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


def to_gltf(p):
    return [round(float(p[0]), 4), round(float(p[2]), 4), round(float(-p[1]), 4)]


JOINT_KEYS = {
    "hip": "hip", "knee": "knee", "ankle": "ankle", "heel": "heel", "toe": "toe",
    "shoulder": "shoulder", "elbow": "elbow",
}


def main():
    global SRC
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = dict(zip(args[::2], args[1::2]))
    SRC = Path(opts.get("--src", SRC)).expanduser()
    OUT.mkdir(parents=True, exist_ok=True)

    catalog = {"version": 1, "models": []}
    for name, cfg in MODELS.items():
        with tempfile.TemporaryDirectory() as tmp:
            verts, faces, colours, skin, joints = build(cfg, tmp)
        entry = {"id": name, "joints": {
            key + s.upper(): to_gltf(joints[key + "_" + s]) for s in SIDES for key in JOINT_KEYS
        }}
        for lod, triangles in enumerate(LOD_TRIANGLES):
            obj = make_lod(f"{name}_lod{lod}", verts, faces, colours, skin, triangles)
            export_glb(obj, OUT / f"{name}_lod{lod}.glb")
            entry[f"lod{lod}"] = {"url": f"/environment/pedestrians/{name}_lod{lod}.glb",
                                  "triangles": len(obj.data.polygons)}
        catalog["models"].append(entry)
        print("PERSON", name, entry["lod0"]["triangles"], entry["lod1"]["triangles"], flush=True)
    (OUT / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n")


if __name__ == "__main__":
    main()
