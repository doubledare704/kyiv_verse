"""Build Draco-compressed GLB characters for Spider-Gwen, Lynx, Mike, and Cyber Woman.

Extracts character archives from ~/Desktop/kyiv_map/characters/, normalizes
scale/orientation/bones to canonical Renderpeople names, prepares diffuse and
alpha-cutout textures, retargets the 10 Mixamo FBX clips from
~/Desktop/kyiv_map/body_animations/ using rest-pose-aware world-space rotation
transfer, and exports compact Draco GLBs plus public/characters/manifest.json.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
    -P tools/kyiv/blender/build_characters.py
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

REPO_ROOT = Path(__file__).resolve().parents[3]
CHAR_DIR = Path.home() / "Desktop" / "kyiv_map" / "characters"
ANIM_DIR = Path.home() / "Desktop" / "kyiv_map" / "body_animations"
OUT_DIR = REPO_ROOT / "public" / "characters"

ANIMATIONS = [
    ("idle", "Idle.fbx"),
    ("run", "Running.fbx"),
    ("jump", "Jumping.fbx"),
    ("fall", "Falling Idle.fbx"),
    ("land", "Hard Landing.fbx"),
    ("roll", "Stand To Roll.fbx"),
    ("climb", "Climbing Up Wall.fbx"),
    ("hang", "Hanging Idle.fbx"),
    ("swing", "Swinging.fbx"),
    ("dive", "Floating.fbx"),
]

# Top-down hierarchy order: Mixamo bone -> canonical bone -> optional direction child pair
BONE_MAP: list[tuple[str, str, tuple[str, str] | None]] = [
    ("mixamorig:Hips", "hip", None),
    ("mixamorig:Spine", "spine_01", ("mixamorig:Spine1", "spine_02")),
    ("mixamorig:Spine1", "spine_02", ("mixamorig:Spine2", "spine_03")),
    ("mixamorig:Spine2", "spine_03", ("mixamorig:Neck", "neck")),
    ("mixamorig:Neck", "neck", ("mixamorig:Head", "head")),
    ("mixamorig:Head", "head", None),
    ("mixamorig:LeftShoulder", "shoulder_l", ("mixamorig:LeftArm", "upperarm_l")),
    ("mixamorig:LeftArm", "upperarm_l", ("mixamorig:LeftForeArm", "lowerarm_l")),
    ("mixamorig:LeftForeArm", "lowerarm_l", ("mixamorig:LeftHand", "hand_l")),
    ("mixamorig:LeftHand", "hand_l", ("mixamorig:LeftHandMiddle1", "middle_01_l")),
    ("mixamorig:RightShoulder", "shoulder_r", ("mixamorig:RightArm", "upperarm_r")),
    ("mixamorig:RightArm", "upperarm_r", ("mixamorig:RightForeArm", "lowerarm_r")),
    ("mixamorig:RightForeArm", "lowerarm_r", ("mixamorig:RightHand", "hand_r")),
    ("mixamorig:RightHand", "hand_r", ("mixamorig:RightHandMiddle1", "middle_01_r")),
    ("mixamorig:LeftUpLeg", "upperleg_l", ("mixamorig:LeftLeg", "lowerleg_l")),
    ("mixamorig:LeftLeg", "lowerleg_l", ("mixamorig:LeftFoot", "foot_l")),
    ("mixamorig:LeftFoot", "foot_l", ("mixamorig:LeftToeBase", "ball_l")),
    ("mixamorig:LeftToeBase", "ball_l", None),
    ("mixamorig:RightUpLeg", "upperleg_r", ("mixamorig:RightLeg", "lowerleg_r")),
    ("mixamorig:RightLeg", "lowerleg_r", ("mixamorig:RightFoot", "foot_r")),
    ("mixamorig:RightFoot", "foot_r", ("mixamorig:RightToeBase", "ball_r")),
    ("mixamorig:RightToeBase", "ball_r", None),
]
for _side_src, _side_dst in [("Left", "_l"), ("Right", "_r")]:
    for _d_src, _d_dst in [
        ("Thumb", "thumb"),
        ("Index", "index"),
        ("Middle", "middle"),
        ("Ring", "ring"),
        ("Pinky", "pinky"),
    ]:
        for _j in (1, 2, 3):
            _child: tuple[str, str] | None = (
                (f"mixamorig:{_side_src}Hand{_d_src}{_j + 1}", f"{_d_dst}_0{_j + 1}{_side_dst}")
                if _j < 3
                else None
            )
            BONE_MAP.append(
                (
                    f"mixamorig:{_side_src}Hand{_d_src}{_j}",
                    f"{_d_dst}_0{_j}{_side_dst}",
                    _child,
                )
            )

GWEN_BONE_RENAME = {
    "Bip001": "root",
    "Bip001 Pelvis": "hip",
    "Bip001 Spine": "spine_01",
    "Bip001 Spine1": "spine_02",
    "Bip001 Spine2": "spine_03",
    "Bip001 Neck": "neck",
    "Bip001 Head": "head",
    "Bip001 L Clavicle": "shoulder_l",
    "Bip001 L UpperArm": "upperarm_l",
    "Bip001 L Forearm": "lowerarm_l",
    "Bip001 L Hand": "hand_l",
    "Bip001 R Clavicle": "shoulder_r",
    "Bip001 R UpperArm": "upperarm_r",
    "Bip001 R Forearm": "lowerarm_r",
    "Bip001 R Hand": "hand_r",
    "Bip001 L Thigh": "upperleg_l",
    "Bip001 L Calf": "lowerleg_l",
    "Bip001 L Foot": "foot_l",
    "Bip001 L Toe0": "ball_l",
    "Bip001 R Thigh": "upperleg_r",
    "Bip001 R Calf": "lowerleg_r",
    "Bip001 R Foot": "foot_r",
    "Bip001 R Toe0": "ball_r",
}

GWEN_KEEP_MESHES = {
    "hero_spidergwen01_s03_body_black",
    "hero_spidergwen01_S03_body_pink",
    "hero_spidergwen01_S03_body_white",
    "hero_spidergwen01_S03_body_wristband",
    "wait head",
}


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def prepare_diffuse_texture(src_path: Path, dst_path: Path, size: int = 1024) -> Path:
    img = bpy.data.images.load(str(src_path))
    img.scale(size, size)
    img.filepath_raw = str(dst_path)
    img.file_format = "JPEG"
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88
    img.save()
    bpy.data.images.remove(img)
    return dst_path


def make_diffuse_material(name: str, tex_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.78
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(tex_path))
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_alpha_cutout_material(
    name: str,
    diffuse_path: Path,
    opacity_path: Path,
    dst_png: Path,
    size: int = 512,
    alpha_threshold: float = 0.35,
) -> bpy.types.Material:
    dif = bpy.data.images.load(str(diffuse_path))
    op = bpy.data.images.load(str(opacity_path))
    dif.scale(size, size)
    op.scale(size, size)

    dif_px = list(dif.pixels[:])
    op_px = list(op.pixels[:])
    for i in range(0, len(dif_px), 4):
        dif_px[i + 3] = op_px[i]

    out_img = bpy.data.images.new(name=f"{name}_rgba", width=size, height=size, alpha=True)
    out_img.pixels[:] = dif_px
    out_img.filepath_raw = str(dst_png)
    out_img.file_format = "PNG"
    scene = bpy.context.scene
    prev_fmt = scene.render.image_settings.file_format
    scene.render.image_settings.file_format = "PNG"
    out_img.save()
    scene.render.image_settings.file_format = prev_fmt

    bpy.data.images.remove(dif)
    bpy.data.images.remove(op)
    bpy.data.images.remove(out_img)

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    if hasattr(mat, "blend_method"):
        mat.blend_method = "CLIP"
    if hasattr(mat, "alpha_threshold"):
        mat.alpha_threshold = alpha_threshold
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.78
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(dst_png))
    img.pack()
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_solid_material(
    name: str,
    rgba: tuple[float, float, float, float],
    dst_jpg: Path,
) -> bpy.types.Material:
    img = bpy.data.images.new(name=f"{name}_solid", width=16, height=16, alpha=False)
    r, g, b, a = rgba
    img.pixels[:] = [r, g, b, a] * (16 * 16)
    img.filepath_raw = str(dst_jpg)
    img.file_format = "JPEG"
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88
    img.save()
    bpy.data.images.remove(img)
    return make_diffuse_material(name, dst_jpg)


def clear_pose(arm_obj: bpy.types.Object) -> None:
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))


def remove_existing_actions(arm_obj: bpy.types.Object) -> None:
    if arm_obj.animation_data:
        arm_obj.animation_data_clear()
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)


def compute_rest_world_matrices(arm_obj: bpy.types.Object) -> dict[str, Matrix]:
    mw = arm_obj.matrix_world
    return {b.name: mw @ b.matrix_local for b in arm_obj.data.bones}


def compute_rest_world_dir(
    arm_obj: bpy.types.Object, bone_name: str, child_name: str | None
) -> Vector | None:
    bones = arm_obj.data.bones
    if bone_name not in bones:
        return None
    mw = arm_obj.matrix_world
    p0 = mw @ bones[bone_name].head_local
    if child_name is not None and child_name in bones:
        p1 = mw @ bones[child_name].head_local
    else:
        p1 = mw @ bones[bone_name].tail_local
    v = p1 - p0
    if v.length < 1e-5:
        return None
    return v.normalized()


def _frame_align_quat(
    src_primary: Vector,
    src_secondary: Vector,
    dst_primary: Vector,
    dst_secondary: Vector,
) -> Quaternion:
    """Compute quaternion mapping dst orthonormal frame (primary, orth(secondary)) to src."""
    def _basis(p: Vector, s: Vector) -> Matrix | None:
        x = p.normalized()
        y_proj = s - x * s.dot(x)
        if y_proj.length < 1e-4:
            return None
        y = y_proj.normalized()
        z = x.cross(y).normalized()
        # Columns are x, y, z
        return Matrix((
            (x.x, y.x, z.x),
            (x.y, y.y, z.y),
            (x.z, y.z, z.z),
        ))

    r_src = _basis(src_primary, src_secondary)
    r_dst = _basis(dst_primary, dst_secondary)
    if r_src is None or r_dst is None:
        return dst_primary.rotation_difference(src_primary)
    return (r_src @ r_dst.transposed()).to_quaternion()


ARM_LEVEL_BONES = {
    "shoulder_l",
    "shoulder_r",
    "upperarm_l",
    "upperarm_r",
    "lowerarm_l",
    "lowerarm_r",
}


def compute_alignment_quats(
    src_arm: bpy.types.Object, dst_arm: bpy.types.Object
) -> dict[str, Quaternion]:
    aligns: dict[str, Quaternion] = {}
    world_up = Vector((0.0, 0.0, 1.0))
    world_fwd = Vector((0.0, -1.0, 0.0))

    for src_name, dst_name, child_pair in BONE_MAP:
        if child_pair is None:
            src_child: str | None = None
            dst_child: str | None = None
        else:
            src_child, dst_child = child_pair
            # Handle 2-spine rigs (e.g. Spider-Gwen has spine_01 -> spine_03 directly)
            if (
                dst_child not in dst_arm.data.bones
                and dst_name == "spine_01"
                and "spine_03" in dst_arm.data.bones
            ):
                dst_child = "spine_03"
                src_child = "mixamorig:Spine2"
        d_src = compute_rest_world_dir(src_arm, src_name, src_child)
        d_dst = compute_rest_world_dir(dst_arm, dst_name, dst_child)
        if d_src is None or d_dst is None:
            aligns[dst_name] = Quaternion((1.0, 0.0, 0.0, 0.0))
            continue

        if dst_name in ARM_LEVEL_BONES:
            aligns[dst_name] = _frame_align_quat(d_src, world_up, d_dst, world_up)
        elif dst_name in ("hand_l", "hand_r"):
            sfx = "_l" if dst_name == "hand_l" else "_r"
            side_src = "Left" if dst_name == "hand_l" else "Right"
            src_palm = compute_rest_world_dir(
                src_arm,
                f"mixamorig:{side_src}HandPinky1",
                f"mixamorig:{side_src}HandIndex1",
            )
            dst_palm = compute_rest_world_dir(
                dst_arm,
                f"pinky_01{sfx}",
                f"index_01{sfx}",
            )
            if src_palm is not None and dst_palm is not None:
                aligns[dst_name] = _frame_align_quat(d_src, src_palm, d_dst, dst_palm)
            else:
                aligns[dst_name] = _frame_align_quat(d_src, world_fwd, d_dst, world_fwd)
        else:
            dot = max(-1.0, min(1.0, d_dst.dot(d_src)))
            if dot > 0.9999:
                aligns[dst_name] = Quaternion((1.0, 0.0, 0.0, 0.0))
            elif dot < -0.9999:
                aligns[dst_name] = Quaternion((0.0, 0.0, 1.0, 0.0))
            else:
                aligns[dst_name] = d_dst.rotation_difference(d_src)
    return aligns


def retarget_clip(
    dst_arm: bpy.types.Object,
    clip_name: str,
    fbx_path: Path,
    dst_rest_world: dict[str, Matrix],
    dst_hip_height: float,
) -> bpy.types.Action:
    before_objs = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)

    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    new_objs = [o for o in bpy.data.objects if o not in before_objs]
    new_acts = [a for a in bpy.data.actions if a not in before_acts]

    src_arm = next((o for o in new_objs if o.type == "ARMATURE"), None)
    if src_arm is None:
        raise RuntimeError(f"No armature found in {fbx_path}")

    bpy.context.view_layer.update()
    src_rest_world = compute_rest_world_matrices(src_arm)
    src_rest_inv_rot = {
        k: m.to_3x3().normalized().to_quaternion().inverted()
        for k, m in src_rest_world.items()
    }
    dst_rest_rot = {
        k: m.to_3x3().normalized().to_quaternion() for k, m in dst_rest_world.items()
    }

    src_hip_rest_pos = src_rest_world["mixamorig:Hips"].translation.copy()
    src_hip_height = max(0.2, src_hip_rest_pos.z)
    hip_scale = dst_hip_height / src_hip_height
    align_quats = compute_alignment_quats(src_arm, dst_arm)

    src_action = new_acts[0] if new_acts else (
        src_arm.animation_data.action if src_arm.animation_data else None
    )
    if src_action is None:
        raise RuntimeError(f"No action found in {fbx_path}")
    f_start = max(1, int(round(src_action.frame_range[0])))
    f_end = max(f_start + 1, int(round(src_action.frame_range[1])))
    frames = list(range(f_start, f_end + 1))

    dst_action = bpy.data.actions.new(name=clip_name)
    if dst_arm.animation_data is None:
        dst_arm.animation_data_create()
    dst_arm.animation_data.action = dst_action
    clear_pose(dst_arm)

    dst_mw_inv = dst_arm.matrix_world.inverted()
    dst_mw_inv_rot = dst_mw_inv.to_3x3().normalized().to_quaternion()
    dst_bone_names = set(dst_arm.data.bones.keys())
    src_bone_names = set(src_arm.data.bones.keys())
    active_map = [
        (s, d) for s, d, _ in BONE_MAP if s in src_bone_names and d in dst_bone_names
    ]

    scene = bpy.context.scene
    dst_hip_rest_world = dst_rest_world["hip"].translation.copy()

    for frame in frames:
        scene.frame_set(frame)
        bpy.context.view_layer.update()

        src_hip_pb = src_arm.pose.bones["mixamorig:Hips"]
        src_hip_pose_pos = (src_arm.matrix_world @ src_hip_pb.matrix).translation
        dz = (src_hip_pose_pos.z - src_hip_rest_pos.z) * hip_scale
        target_hip_world = Vector((dst_hip_rest_world.x, dst_hip_rest_world.y, dst_hip_rest_world.z + dz))

        for src_name, dst_name in active_map:
            src_pb = src_arm.pose.bones[src_name]
            dst_pb = dst_arm.pose.bones[dst_name]

            src_pose_rot = (src_arm.matrix_world @ src_pb.matrix).to_3x3().normalized().to_quaternion()
            d_src = src_pose_rot @ src_rest_inv_rot[src_name]
            q_align = align_quats[dst_name]
            q_dst_target_world = d_src @ q_align @ dst_rest_rot[dst_name]

            q_dst_target_arm = dst_mw_inv_rot @ q_dst_target_world
            arm_mat = q_dst_target_arm.to_matrix().to_4x4()

            if dst_name == "hip":
                arm_mat.translation = dst_mw_inv @ target_hip_world
            elif dst_pb.parent is not None:
                parent_pose_mat = dst_pb.parent.matrix
                parent_rest_mat = dst_pb.parent.bone.matrix_local
                bone_rest_local = parent_rest_mat.inverted() @ dst_pb.bone.matrix_local
                arm_mat.translation = (parent_pose_mat @ bone_rest_local).translation
            else:
                arm_mat.translation = dst_pb.matrix.translation

            dst_pb.matrix = arm_mat
            bpy.context.view_layer.update()

            dst_pb.rotation_mode = "QUATERNION"
            dst_pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
            if dst_name == "hip":
                dst_pb.keyframe_insert(data_path="location", frame=frame)

    dst_arm.animation_data.action = None
    track = dst_arm.animation_data.nla_tracks.new()
    track.name = clip_name
    strip = track.strips.new(clip_name, f_start, dst_action)
    strip.name = clip_name
    clear_pose(dst_arm)

    for obj in new_objs:
        bpy.data.objects.remove(obj, do_unlink=True)
    for act in new_acts:
        if act.users == 0:
            bpy.data.actions.remove(act)

    print(f"    Baked clip {clip_name!r}: {len(frames)} frames ({f_start}..{f_end})")
    return dst_action


def export_character_glb(
    arm_obj: bpy.types.Object,
    mesh_objs: list[bpy.types.Object],
    out_path: Path,
    image_format: str = "JPEG",
) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for m in mesh_objs:
        m.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_skins=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_image_format=image_format,
        export_jpeg_quality=88,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
    )
    print(f"  Exported {out_path.name}: {out_path.stat().st_size / 1024:.1f} kB")


def build_spider_gwen(tmp_root: Path) -> dict[str, str]:
    print("\n=== Building spider_gwen (Spider-Gwen Across the Spider-Verse) ===")
    clear_scene()

    extract_dir = tmp_root / "spider_gwen_atsv"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(CHAR_DIR / "spider-gwen-across-the-spider-verse.zip", "r") as zf:
        zf.extractall(extract_dir)

    inner_dir = extract_dir / "inner"
    inner_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(extract_dir / "source" / "Spider-Gwen.zip", "r") as zf:
        zf.extractall(inner_dir)

    fbx_path = inner_dir / "Spider-Gwen.fbx"
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))

    arm_obj = bpy.data.objects.get("Armature")
    if arm_obj is None:
        raise RuntimeError("Spider-Gwen (ATSV) missing Armature")

    mesh_objs: list[bpy.types.Object] = []
    for obj in list(bpy.data.objects):
        if obj == arm_obj:
            continue
        if obj.type == "MESH" and obj.name in GWEN_KEEP_MESHES:
            mesh_objs.append(obj)
        else:
            bpy.data.objects.remove(obj, do_unlink=True)

    if len(mesh_objs) != len(GWEN_KEEP_MESHES):
        found = {m.name for m in mesh_objs}
        raise RuntimeError(f"Expected Spider-Gwen meshes {GWEN_KEEP_MESHES}, found {found}")

    remove_existing_actions(arm_obj)
    clear_pose(arm_obj)

    # Rename Bip001 bones to canonical names
    for old_name, new_name in GWEN_BONE_RENAME.items():
        if old_name in arm_obj.data.bones:
            arm_obj.data.bones[old_name].name = new_name

    # Normalize scale to 1.70 m tall & feet at Z = 0
    bpy.context.view_layer.update()
    zs = [
        (m.matrix_world @ Vector(c)).z
        for m in mesh_objs
        for c in m.bound_box
    ]
    raw_h = max(zs) - min(zs)
    scale_factor = 1.70 / max(1e-4, raw_h)
    arm_obj.scale = (
        arm_obj.scale.x * scale_factor,
        arm_obj.scale.y * scale_factor,
        arm_obj.scale.z * scale_factor,
    )
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for m in mesh_objs:
        m.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()

    zs2 = [(m.matrix_world @ Vector(c)).z for m in mesh_objs for c in m.bound_box]
    arm_obj.location.z -= min(zs2)
    bpy.context.view_layer.update()
    print(f"  Scaled raw_h={raw_h:.3f} -> 1.70 m, min_z shifted by {-min(zs2):.4f} m")

    # Bind each material slot to its matching native-resolution PNG (glTF export converts to JPEG)
    prepared_mats: dict[str, bpy.types.Material] = {}
    for m in mesh_objs:
        for slot in m.material_slots:
            if not slot.material:
                continue
            mat_name = slot.material.name
            if mat_name not in prepared_mats:
                tex_src = inner_dir / f"{mat_name}.png"
                if not tex_src.exists():
                    tex_src = extract_dir / "textures" / f"{mat_name}.png"
                if not tex_src.exists():
                    raise FileNotFoundError(f"Missing texture for material {mat_name!r}")
                prepared_mats[mat_name] = make_diffuse_material(f"mat_{mat_name}", tex_src)
            slot.material = prepared_mats[mat_name]
    print(f"  Bound {len(prepared_mats)} textures: {sorted(prepared_mats.keys())}")

    bpy.context.scene.render.fps = 30
    bpy.context.view_layer.update()
    dst_rest_world = compute_rest_world_matrices(arm_obj)
    dst_hip_height = max(0.3, dst_rest_world["hip"].translation.z)
    print(f"  dst_hip_height={dst_hip_height:.3f} m, bones={len(arm_obj.data.bones)}")

    for clip_name, anim_file in ANIMATIONS:
        retarget_clip(arm_obj, clip_name, ANIM_DIR / anim_file, dst_rest_world, dst_hip_height)

    export_character_glb(arm_obj, mesh_objs, OUT_DIR / "spider_gwen.glb")
    return {
        "id": "spider_gwen",
        "name": "Spider-Gwen",
        "gender": "female",
        "url": "/characters/spider_gwen.glb",
    }


LYNX_BONE_RENAME: dict[str, str] = {
    "pelvis": "hip",
    "neck_01": "neck",
    "clavicle_l": "shoulder_l",
    "clavicle_r": "shoulder_r",
    "thigh_l": "upperleg_l",
    "thigh_r": "upperleg_r",
    "calf_l": "lowerleg_l",
    "calf_r": "lowerleg_r",
}


def build_lynx(tmp_root: Path) -> dict[str, str]:
    print("\n=== Building lynx (Lynx) ===")
    clear_scene()

    extract_dir = tmp_root / "lynx"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(CHAR_DIR / "rigged-lynx-model.zip", "r") as zf:
        zf.extractall(extract_dir)

    blend_path = extract_dir / "source" / "lyxn model.blend"
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))

    arm_obj = bpy.data.objects.get("lynx rig")
    body_obj = bpy.data.objects.get("lynx body")
    head_obj = bpy.data.objects.get("lynx head")
    if arm_obj is None or body_obj is None or head_obj is None:
        raise RuntimeError("Lynx missing 'lynx rig', 'lynx body', or 'lynx head'")

    keep = {arm_obj, body_obj, head_obj}
    for obj in list(bpy.data.objects):
        if obj not in keep:
            bpy.data.objects.remove(obj, do_unlink=True)

    for obj in keep:
        obj.hide_select = False
        obj.hide_viewport = False
        obj.hide_render = False
        obj.hide_set(False)

    bpy.context.view_layer.update()
    # Parent head to armature keeping world transform
    head_obj.parent = arm_obj
    head_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()

    # Remove all control-rig constraints before pruning bones
    for pb in arm_obj.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)

    # Collect deform bones referenced by vertex groups and their ancestor chains
    keep_bones: set[str] = {"root"}
    for mesh_obj in (body_obj, head_obj):
        for vg in mesh_obj.vertex_groups:
            if vg.name in arm_obj.data.bones:
                b = arm_obj.data.bones[vg.name]
                while b is not None:
                    keep_bones.add(b.name)
                    b = b.parent

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    removed = 0
    for eb in list(arm_obj.data.edit_bones):
        if eb.name not in keep_bones:
            arm_obj.data.edit_bones.remove(eb)
            removed += 1
    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"  Pruned {removed} control bones; kept {len(arm_obj.data.bones)} deform bones")

    remove_existing_actions(arm_obj)
    clear_pose(arm_obj)

    for old_name, new_name in LYNX_BONE_RENAME.items():
        if old_name in arm_obj.data.bones:
            arm_obj.data.bones[old_name].name = new_name

    mesh_objs = [body_obj, head_obj]
    bpy.context.view_layer.update()
    zs = [(m.matrix_world @ Vector(c)).z for m in mesh_objs for c in m.bound_box]
    raw_h = max(zs) - min(zs)
    scale_factor = 1.72 / max(1e-4, raw_h)
    arm_obj.scale = (
        arm_obj.scale.x * scale_factor,
        arm_obj.scale.y * scale_factor,
        arm_obj.scale.z * scale_factor,
    )
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for m in mesh_objs:
        m.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()

    zs2 = [(m.matrix_world @ Vector(c)).z for m in mesh_objs for c in m.bound_box]
    arm_obj.location.z -= min(zs2)
    bpy.context.view_layer.update()
    print(f"  Scaled raw_h={raw_h:.3f} -> 1.72 m, min_z shifted by {-min(zs2):.4f} m")

    body_jpg = prepare_diffuse_texture(
        extract_dir / "textures" / "T_F_MED_Neoncat_Cyber_Body_T_3_D.tga.png",
        extract_dir / "lynx_body_1024.jpg",
        size=1024,
    )
    head_jpg = prepare_diffuse_texture(
        extract_dir / "textures" / "T_F_MED_Neoncat_Cyber_Head_T_3_D.tga.png",
        extract_dir / "lynx_head_1024.jpg",
        size=1024,
    )
    body_obj.data.materials.clear()
    body_obj.data.materials.append(make_diffuse_material("mat_lynx_body", body_jpg))
    head_obj.data.materials.clear()
    head_obj.data.materials.append(make_diffuse_material("mat_lynx_head", head_jpg))

    bpy.context.scene.render.fps = 30
    bpy.context.view_layer.update()
    dst_rest_world = compute_rest_world_matrices(arm_obj)
    dst_hip_height = max(0.3, dst_rest_world["hip"].translation.z)
    print(f"  dst_hip_height={dst_hip_height:.3f} m, bones={len(arm_obj.data.bones)}")

    for clip_name, anim_file in ANIMATIONS:
        retarget_clip(arm_obj, clip_name, ANIM_DIR / anim_file, dst_rest_world, dst_hip_height)

    export_character_glb(arm_obj, mesh_objs, OUT_DIR / "lynx.glb")
    return {
        "id": "lynx",
        "name": "Lynx",
        "gender": "female",
        "url": "/characters/lynx.glb",
    }


MIKE_KEEP_MESHES = {
    "Body",
    "Bracelet",
    "Hair",
    "Pants",
    "Shirt",
    "Shoes",
    "Sweatshirt",
}

MIKE_BONE_RENAME: dict[str, str] = {
    "mixamorig_Hips": "hip",
    "mixamorig_Spine": "spine_01",
    "mixamorig_Spine1": "spine_02",
    "mixamorig_Spine2": "spine_03",
    "mixamorig_Neck": "neck",
    "mixamorig_Head": "head",
    "mixamorig_LeftShoulder": "shoulder_l",
    "mixamorig_LeftArm": "upperarm_l",
    "mixamorig_LeftForeArm": "lowerarm_l",
    "mixamorig_LeftHand": "hand_l",
    "mixamorig_RightShoulder": "shoulder_r",
    "mixamorig_RightArm": "upperarm_r",
    "mixamorig_RightForeArm": "lowerarm_r",
    "mixamorig_RightHand": "hand_r",
    "mixamorig_LeftUpLeg": "upperleg_l",
    "mixamorig_LeftLeg": "lowerleg_l",
    "mixamorig_LeftFoot": "foot_l",
    "mixamorig_LeftToeBase": "ball_l",
    "mixamorig_RightUpLeg": "upperleg_r",
    "mixamorig_RightLeg": "lowerleg_r",
    "mixamorig_RightFoot": "foot_r",
    "mixamorig_RightToeBase": "ball_r",
}
for _side_name, _sfx in (("Left", "_l"), ("Right", "_r")):
    for _digit_src, _digit_dst in (
        ("Thumb", "thumb"),
        ("Index", "index"),
        ("Middle", "middle"),
        ("Ring", "ring"),
        ("Pinky", "pinky"),
    ):
        for _j in (1, 2, 3, 4):
            MIKE_BONE_RENAME[f"mixamorig_{_side_name}Hand{_digit_src}{_j}"] = (
                f"{_digit_dst}_0{_j}{_sfx}"
            )


def build_mike(tmp_root: Path) -> dict[str, str]:
    print("\n=== Building mike (Mike) ===")
    clear_scene()

    extract_dir = tmp_root / "mike"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(CHAR_DIR / "rigged-t-pose-human-male-w-50-face-blendshapes.zip", "r") as zf:
        zf.extractall(extract_dir)

    fbx_path = extract_dir / "source" / "MikeAlger.fbx"
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))

    arm_obj = bpy.data.objects.get("MikeAlger")
    if arm_obj is None:
        raise RuntimeError("Mike missing armature 'MikeAlger'")

    mesh_objs: list[bpy.types.Object] = []
    for obj in list(bpy.data.objects):
        if obj == arm_obj:
            continue
        if obj.type == "MESH" and obj.name in MIKE_KEEP_MESHES:
            mesh_objs.append(obj)
        else:
            bpy.data.objects.remove(obj, do_unlink=True)

    if len(mesh_objs) != len(MIKE_KEEP_MESHES):
        found = {m.name for m in mesh_objs}
        raise RuntimeError(f"Expected Mike meshes {MIKE_KEEP_MESHES}, found {found}")

    for m in mesh_objs:
        if m.data.shape_keys is not None:
            m.shape_key_clear()

    remove_existing_actions(arm_obj)
    clear_pose(arm_obj)

    for old_name, new_name in MIKE_BONE_RENAME.items():
        if old_name in arm_obj.data.bones:
            arm_obj.data.bones[old_name].name = new_name

    bpy.context.view_layer.update()
    zs = [(m.matrix_world @ Vector(c)).z for m in mesh_objs for c in m.bound_box]
    raw_h = max(zs) - min(zs)
    scale_factor = 1.80 / max(1e-4, raw_h)
    arm_obj.scale = (
        arm_obj.scale.x * scale_factor,
        arm_obj.scale.y * scale_factor,
        arm_obj.scale.z * scale_factor,
    )
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for m in mesh_objs:
        m.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()

    xs2 = [(m.matrix_world @ Vector(c)).x for m in mesh_objs for c in m.bound_box]
    ys2 = [(m.matrix_world @ Vector(c)).y for m in mesh_objs for c in m.bound_box]
    zs2 = [(m.matrix_world @ Vector(c)).z for m in mesh_objs for c in m.bound_box]
    arm_obj.location.x -= (min(xs2) + max(xs2)) * 0.5
    arm_obj.location.y -= (min(ys2) + max(ys2)) * 0.5
    arm_obj.location.z -= min(zs2)
    bpy.context.view_layer.update()
    print(f"  Scaled raw_h={raw_h:.3f} -> 1.80 m, min_z shifted by {-min(zs2):.4f} m")

    tex_jpg = prepare_diffuse_texture(
        extract_dir / "textures" / "MikeAlger_Texture.jpeg",
        extract_dir / "mike_1024.jpg",
        size=1024,
    )
    shared_mat = make_diffuse_material("mat_mike", tex_jpg)
    for m in mesh_objs:
        m.data.materials.clear()
        m.data.materials.append(shared_mat)

    bpy.context.scene.render.fps = 30
    bpy.context.view_layer.update()
    dst_rest_world = compute_rest_world_matrices(arm_obj)
    dst_hip_height = max(0.3, dst_rest_world["hip"].translation.z)
    print(f"  dst_hip_height={dst_hip_height:.3f} m, bones={len(arm_obj.data.bones)}")

    for clip_name, anim_file in ANIMATIONS:
        retarget_clip(arm_obj, clip_name, ANIM_DIR / anim_file, dst_rest_world, dst_hip_height)

    export_character_glb(arm_obj, mesh_objs, OUT_DIR / "mike.glb")
    return {
        "id": "mike",
        "name": "Mike",
        "gender": "male",
        "url": "/characters/mike.glb",
    }


CYBER_KEEP_MESHES = {
    "Belt",
    "CC_Base_Body",
    "CC_Game_Eye",
    "Cyberwear_Face",
    "Cyberwear_Head",
    "Half_up",
    "Jacket",
    "Leg_Wrap",
    "Loose_Biker_Boots",
    "Samurai_bun",
    "Suit",
    "Undercut_fade",
}

CYBER_BONE_RENAME: dict[str, str] = {
    "CC_Base_BoneRoot": "root",
    "CC_Base_Hip": "hip",
    "CC_Base_Waist": "spine_01",
    "CC_Base_Spine01": "spine_02",
    "CC_Base_Spine02": "spine_03",
    "CC_Base_NeckTwist01": "neck",
    "CC_Base_Head": "head",
    "CC_Base_L_Clavicle": "shoulder_l",
    "CC_Base_L_Upperarm": "upperarm_l",
    "CC_Base_L_Forearm": "lowerarm_l",
    "CC_Base_L_Hand": "hand_l",
    "CC_Base_R_Clavicle": "shoulder_r",
    "CC_Base_R_Upperarm": "upperarm_r",
    "CC_Base_R_Forearm": "lowerarm_r",
    "CC_Base_R_Hand": "hand_r",
    "CC_Base_L_Thigh": "upperleg_l",
    "CC_Base_L_Calf": "lowerleg_l",
    "CC_Base_L_Foot": "foot_l",
    "CC_Base_L_ToeBase": "ball_l",
    "CC_Base_R_Thigh": "upperleg_r",
    "CC_Base_R_Calf": "lowerleg_r",
    "CC_Base_R_Foot": "foot_r",
    "CC_Base_R_ToeBase": "ball_r",
}

CYBER_HI_RES_SLOTS = {"Std_Skin_Head", "Std_Skin_Body", "Suit1", "Jacket1"}


def _find_cyber_tex(tex_dir: Path, stem: str) -> Path | None:
    for ext in (".jpg", ".png", ".jpeg"):
        p = tex_dir / f"{stem}{ext}"
        if p.exists():
            return p
    return None


def _is_cyber_cutout_slot(mat_name: str) -> bool:
    return (
        mat_name.startswith("Hair_")
        or mat_name.startswith("Scalp_")
        or mat_name == "Std_Eyelash"
        or mat_name == "Cyberwear_Face1"
    )


def build_cyber_woman(tmp_root: Path) -> dict[str, str]:
    print("\n=== Building cyber_woman (Cyber Woman) ===")
    clear_scene()

    extract_dir = tmp_root / "cyber_woman"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(CHAR_DIR / "woman-cyber-free-model-by-oscar-creativo.zip", "r") as zf:
        zf.extractall(extract_dir)

    fbx_path = extract_dir / "source" / "WOMAN CYBER BY Oscar creativo.fbx"
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))

    arm_obj = bpy.data.objects.get("Armature")
    if arm_obj is None:
        raise RuntimeError("Cyber Woman missing 'Armature'")

    mesh_objs: list[bpy.types.Object] = []
    for obj in list(bpy.data.objects):
        if obj == arm_obj:
            continue
        if obj.type == "MESH" and obj.name in CYBER_KEEP_MESHES:
            mesh_objs.append(obj)
        else:
            bpy.data.objects.remove(obj, do_unlink=True)

    if len(mesh_objs) != len(CYBER_KEEP_MESHES):
        found = {m.name for m in mesh_objs}
        raise RuntimeError(f"Expected Cyber Woman meshes {CYBER_KEEP_MESHES}, found {found}")

    for m in mesh_objs:
        if m.data.shape_keys is not None:
            m.shape_key_clear()

    remove_existing_actions(arm_obj)
    clear_pose(arm_obj)

    for old_name, new_name in CYBER_BONE_RENAME.items():
        if old_name in arm_obj.data.bones:
            arm_obj.data.bones[old_name].name = new_name

    bpy.context.view_layer.update()
    zs = [(m.matrix_world @ Vector(c)).z for m in mesh_objs for c in m.bound_box]
    raw_h = max(zs) - min(zs)
    scale_factor = 1.74 / max(1e-4, raw_h)
    arm_obj.scale = (
        arm_obj.scale.x * scale_factor,
        arm_obj.scale.y * scale_factor,
        arm_obj.scale.z * scale_factor,
    )
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for m in mesh_objs:
        m.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()

    xs2 = [(m.matrix_world @ Vector(c)).x for m in mesh_objs for c in m.bound_box]
    ys2 = [(m.matrix_world @ Vector(c)).y for m in mesh_objs for c in m.bound_box]
    zs2 = [(m.matrix_world @ Vector(c)).z for m in mesh_objs for c in m.bound_box]
    arm_obj.location.x -= (min(xs2) + max(xs2)) * 0.5
    arm_obj.location.y -= (min(ys2) + max(ys2)) * 0.5
    arm_obj.location.z -= min(zs2)
    bpy.context.view_layer.update()
    print(f"  Scaled raw_h={raw_h:.3f} -> 1.74 m, min_z shifted by {-min(zs2):.4f} m")

    tex_dir = extract_dir / "textures"
    prepared_dir = extract_dir / "prepared"
    prepared_dir.mkdir(parents=True, exist_ok=True)
    prepared_mats: dict[str, bpy.types.Material] = {}

    def get_prepared_material(src_mat: bpy.types.Material | None) -> bpy.types.Material:
        mat_name = src_mat.name if src_mat is not None else "fallback"
        if mat_name in prepared_mats:
            return prepared_mats[mat_name]

        dif_path = _find_cyber_tex(tex_dir, f"{mat_name}_Diffuse")
        op_path = _find_cyber_tex(tex_dir, f"{mat_name}_Opacity")

        # Fallback: check if source material already has a packed diffuse image with data
        if dif_path is None and src_mat is not None and src_mat.use_nodes:
            for node in src_mat.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image is not None:
                    img = node.image
                    if "diffuse" in img.name.lower() and img.has_data:
                        saved = prepared_dir / f"{mat_name}_packed.png"
                        img.filepath_raw = str(saved)
                        img.file_format = "PNG"
                        img.save()
                        dif_path = saved
                        break

        if dif_path is None and mat_name == "Std_Skin_Leg":
            dif_path = _find_cyber_tex(tex_dir, "Std_Skin_Body_Diffuse")

        if dif_path is None:
            mat = make_solid_material(
                f"mat_cyber_{mat_name}",
                (0.11, 0.12, 0.14, 1.0),
                prepared_dir / f"{mat_name}_solid.jpg",
            )
            prepared_mats[mat_name] = mat
            return mat

        if op_path is not None and _is_cyber_cutout_slot(mat_name):
            dst_png = prepared_dir / f"{mat_name}_cutout.png"
            mat = make_alpha_cutout_material(
                f"mat_cyber_{mat_name}",
                dif_path,
                op_path,
                dst_png,
                size=512,
                alpha_threshold=0.35,
            )
        else:
            sz = 1024 if mat_name in CYBER_HI_RES_SLOTS else 512
            dst_jpg = prepared_dir / f"{mat_name}_{sz}.jpg"
            prepare_diffuse_texture(dif_path, dst_jpg, size=sz)
            mat = make_diffuse_material(f"mat_cyber_{mat_name}", dst_jpg)

        prepared_mats[mat_name] = mat
        return mat

    for m in mesh_objs:
        for slot in m.material_slots:
            slot.material = get_prepared_material(slot.material)
    print(f"  Prepared {len(prepared_mats)} Cyber Woman materials")

    bpy.context.scene.render.fps = 30
    bpy.context.view_layer.update()
    dst_rest_world = compute_rest_world_matrices(arm_obj)
    dst_hip_height = max(0.3, dst_rest_world["hip"].translation.z)
    print(f"  dst_hip_height={dst_hip_height:.3f} m, bones={len(arm_obj.data.bones)}")

    for clip_name, anim_file in ANIMATIONS:
        retarget_clip(arm_obj, clip_name, ANIM_DIR / anim_file, dst_rest_world, dst_hip_height)

    export_character_glb(arm_obj, mesh_objs, OUT_DIR / "cyber_woman.glb", image_format="AUTO")
    return {
        "id": "cyber_woman",
        "name": "Cyber Woman",
        "gender": "female",
        "url": "/characters/cyber_woman.glb",
    }


SPIDER_PETER_BONE_RENAME: dict[str, str] = {
    "peter:Hips": "hip",
    "peter:Spine": "spine_01",
    "peter:Spine1": "spine_02",
    "peter:Spine2": "spine_03",
    "peter:Neck": "neck",
    "peter:Head": "head",
    "peter:LeftShoulder": "shoulder_l",
    "peter:LeftArm": "upperarm_l",
    "peter:LeftForeArm": "lowerarm_l",
    "peter:LeftHand": "hand_l",
    "peter:RightShoulder": "shoulder_r",
    "peter:RightArm": "upperarm_r",
    "peter:RightForeArm": "lowerarm_r",
    "peter:RightHand": "hand_r",
    "peter:LeftUpLeg": "upperleg_l",
    "peter:LeftLeg": "lowerleg_l",
    "peter:LeftFoot": "foot_l",
    "peter:LeftToeBase": "ball_l",
    "peter:RightUpLeg": "upperleg_r",
    "peter:RightLeg": "lowerleg_r",
    "peter:RightFoot": "foot_r",
    "peter:RightToeBase": "ball_r",
}
for _side_src, _side_dst in [("Left", "_l"), ("Right", "_r")]:
    for _d_src, _d_dst in [
        ("Thumb", "thumb"),
        ("Index", "index"),
        ("Middle", "middle"),
        ("Ring", "ring"),
        ("Pinky", "pinky"),
    ]:
        for _j in (1, 2, 3):
            SPIDER_PETER_BONE_RENAME[f"peter:{_side_src}Hand{_d_src}{_j}"] = (
                f"{_d_dst}_0{_j}{_side_dst}"
            )


def _create_procedural_suit_image(
    mesh_obj: bpy.types.Object,
    variant: str,
    dst_path: Path,
    size: int = 1024,
) -> Path:
    """Bake a crisp 1024x1024 Spider-Man suit texture onto the mesh's UV layout.

    Uses Cycles EMIT baking (1 sample) against normalized 3D body coordinates
    so every suit panel, web line, spider emblem, and eye lens aligns to the
    actual silhouette regardless of UV island arrangement.
    """
    import numpy as np

    bpy.context.view_layer.update()
    verts_world = np.array(
        [list(mesh_obj.matrix_world @ v.co) for v in mesh_obj.data.vertices],
        dtype=np.float32,
    )
    min_xyz = verts_world.min(axis=0)
    max_xyz = verts_world.max(axis=0)
    h = float(max(0.1, max_xyz[2] - min_xyz[2]))

    # Create a temporary coordinate bake: bake world XYZ into 3 channels via Emit
    bake_mat = bpy.data.materials.new(f"tmp_bake_{variant}")
    bake_mat.use_nodes = True
    nt = bake_mat.node_tree
    nt.nodes.clear()

    n_geom = nt.nodes.new("ShaderNodeNewGeometry")
    n_sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    # Map world X in [-0.75, 0.75], Y in [-0.45, 0.45], Z in [min_z, max_z] -> [0, 1]
    n_map_x = nt.nodes.new("ShaderNodeMapRange")
    n_map_x.inputs["From Min"].default_value = -0.75
    n_map_x.inputs["From Max"].default_value = 0.75
    n_map_y = nt.nodes.new("ShaderNodeMapRange")
    n_map_y.inputs["From Min"].default_value = -0.45
    n_map_y.inputs["From Max"].default_value = 0.45
    n_map_z = nt.nodes.new("ShaderNodeMapRange")
    n_map_z.inputs["From Min"].default_value = float(min_xyz[2])
    n_map_z.inputs["From Max"].default_value = float(max_xyz[2])

    n_comb = nt.nodes.new("ShaderNodeCombineColor")
    n_emit = nt.nodes.new("ShaderNodeEmission")
    n_out = nt.nodes.new("ShaderNodeOutputMaterial")

    pos_img = bpy.data.images.new(f"tmp_pos_{variant}", width=size, height=size, alpha=False, float_buffer=True)
    pos_img.colorspace_settings.name = "Non-Color"
    n_img = nt.nodes.new("ShaderNodeTexImage")
    n_img.image = pos_img
    nt.nodes.active = n_img

    nt.links.new(n_geom.outputs["Position"], n_sep.inputs["Vector"])
    nt.links.new(n_sep.outputs["X"], n_map_x.inputs["Value"])
    nt.links.new(n_sep.outputs["Y"], n_map_y.inputs["Value"])
    nt.links.new(n_sep.outputs["Z"], n_map_z.inputs["Value"])
    nt.links.new(n_map_x.outputs["Result"], n_comb.inputs["Red"])
    nt.links.new(n_map_y.outputs["Result"], n_comb.inputs["Green"])
    nt.links.new(n_map_z.outputs["Result"], n_comb.inputs["Blue"])
    nt.links.new(n_comb.outputs["Color"], n_emit.inputs["Color"])
    nt.links.new(n_emit.outputs["Emission"], n_out.inputs["Surface"])

    orig_mats = [s.material for s in mesh_obj.material_slots]
    for s in mesh_obj.material_slots:
        s.material = bake_mat

    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj

    prev_engine = bpy.context.scene.render.engine
    bpy.context.scene.render.engine = "CYCLES"
    bpy.context.scene.cycles.device = "CPU"
    bpy.context.scene.cycles.samples = 1
    bpy.context.scene.render.bake.margin = 12
    bpy.context.scene.render.bake.use_clear = True
    bpy.ops.object.bake(type="EMIT")
    bpy.context.scene.render.engine = prev_engine

    # Restore original material slots
    for s, m in zip(mesh_obj.material_slots, orig_mats):
        s.material = m

    # Decode baked world coordinates (H, W, 4)
    raw = np.array(pos_img.pixels[:], dtype=np.float32).reshape((size, size, 4))
    wx = raw[:, :, 0] * 1.50 - 0.75
    wy = raw[:, :, 1] * 0.90 - 0.45
    nz = np.clip(raw[:, :, 2], 0.0, 1.0)  # normalized height 0 (feet) .. 1 (head top)
    ax = np.abs(wx)
    front = wy < 0.0  # character faces -Y in Blender

    # Compute normalized suit colors in sRGB [0, 1]
    out = np.zeros((size, size, 4), dtype=np.float32)
    out[:, :, 3] = 1.0

    # Shared anatomical masks (normalized for standing hero mesh)
    is_head = nz > 0.855
    is_neck = (nz > 0.825) & (nz <= 0.855)
    is_torso = (nz > 0.48) & (nz <= 0.825) & (ax < 0.24)
    is_belt = (nz > 0.46) & (nz <= 0.50) & (ax < 0.21)
    is_chest_panel = is_torso & (ax < 0.135)
    is_shoulders = (nz > 0.73) & (nz <= 0.835) & (ax < 0.30)
    is_gloves = (ax > 0.39) & (nz > 0.50) & (nz < 0.82)
    is_boots = nz < 0.22
    is_hands_tip = (ax > 0.51) & (nz > 0.52) & (nz < 0.72)

    # Fine web-line grid in world space
    theta = np.arctan2(wx, -wy + 1e-5)
    ring_grid = np.abs(np.sin(nz * np.pi * 46.0))
    spoke_grid = np.abs(np.sin(theta * 14.0))
    web_line = (ring_grid < 0.10) | (spoke_grid < 0.075)

    # Bold Spider-Verse eye lenses (front of head)
    eye_dx = ax - 0.044
    eye_dz = nz - 0.916
    # Angled teardrop/almond lens
    rot_x = eye_dx * 0.88 - eye_dz * 0.48
    rot_z = eye_dx * 0.48 + eye_dz * 0.88
    eye_dist = (rot_x / 0.042) ** 2 + (rot_z / 0.022) ** 2
    in_eye_white = is_head & front & (eye_dist < 0.68)
    in_eye_rim = is_head & front & (eye_dist >= 0.68) & (eye_dist < 1.15)

    # Stylized chest & back spider emblem
    sp_z = (nz - 0.71) / 0.085
    sp_x = ax / 0.085
    spider_body = (
        is_torso
        & ((sp_x / 0.22) ** 2 + (sp_z / 0.48) ** 2 < 1.0)
    )
    leg_up1 = (sp_x > 0.12) & (sp_x < 0.85) & (np.abs(sp_z - (0.35 + 0.55 * sp_x)) < 0.11)
    leg_up2 = (sp_x > 0.12) & (sp_x < 0.98) & (np.abs(sp_z - (0.10 + 0.42 * sp_x)) < 0.10)
    leg_dn1 = (sp_x > 0.12) & (sp_x < 0.92) & (np.abs(sp_z - (-0.08 - 0.48 * sp_x)) < 0.10)
    leg_dn2 = (sp_x > 0.12) & (sp_x < 0.78) & (np.abs(sp_z - (-0.28 - 0.62 * sp_x)) < 0.10)
    spider_emblem = is_torso & (spider_body | leg_up1 | leg_up2 | leg_dn1 | leg_dn2)

    if variant == "classic":
        red = np.array([0.82, 0.11, 0.14], dtype=np.float32)
        blue = np.array([0.09, 0.26, 0.64], dtype=np.float32)
        dark = np.array([0.06, 0.06, 0.08], dtype=np.float32)
        white = np.array([0.96, 0.97, 1.0], dtype=np.float32)
        back_red = np.array([0.86, 0.14, 0.16], dtype=np.float32)

        # Base royal blue suit
        out[:, :, :3] = blue
        red_mask = is_head | is_neck | is_chest_panel | is_belt | is_shoulders | is_gloves | is_boots
        out[red_mask, :3] = red
        # Crisp black web lines on red areas
        out[red_mask & web_line, :3] = dark
        # Black spider on chest, bright red outline-spider on back
        out[spider_emblem & front, :3] = dark
        out[spider_emblem & (~front), :3] = back_red
        # Classic eyes
        out[in_eye_rim, :3] = dark
        out[in_eye_white, :3] = white
    elif variant == "2099":
        # Spider-Man 2099 (Miguel O'Hara): deep midnight blue + razor-sharp crimson skull-spider & gauntlets
        navy = np.array([0.07, 0.12, 0.34], dtype=np.float32)
        navy_dark = np.array([0.04, 0.06, 0.18], dtype=np.float32)
        crimson = np.array([0.88, 0.10, 0.15], dtype=np.float32)
        crimson_bright = np.array([0.98, 0.18, 0.20], dtype=np.float32)

        out[:, :, :3] = navy
        # Subtle darker muscular contour shading on inner torso/sides & head
        side_panel = is_torso & (ax > 0.115) & (ax < 0.22)
        out[side_panel, :3] = navy_dark
        # Jagged 2099 skull-spider emblem spanning chest & shoulders
        skull_head = is_torso & front & ((sp_x / 0.34) ** 2 + ((sp_z - 0.18) / 0.32) ** 2 < 1.0)
        skull_jaw = is_torso & front & (ax < 0.045) & (nz > 0.50) & (nz < 0.70)
        blade_up = is_torso & front & (sp_x > 0.15) & (sp_x < 1.65) & (np.abs(sp_z - (0.35 + 0.52 * sp_x)) < 0.16)
        blade_mid = is_torso & front & (sp_x > 0.15) & (sp_x < 1.45) & (np.abs(sp_z - (0.05 + 0.18 * sp_x)) < 0.13)
        blade_dn = is_torso & front & (sp_x > 0.12) & (sp_x < 1.15) & (np.abs(sp_z - (-0.12 - 0.65 * sp_x)) < 0.13)
        emblem_2099 = skull_head | skull_jaw | blade_up | blade_mid | blade_dn
        out[emblem_2099, :3] = crimson
        # Crimson back spider streak
        back_v = is_torso & (~front) & (ax < 0.08 + 0.12 * np.clip(nz - 0.55, 0.0, 0.3)) & (nz > 0.52)
        out[back_v & (ax > 0.02), :3] = crimson
        # Crimson forearm gauntlets/fins & boot accents
        out[is_gloves, :3] = crimson
        out[nz < 0.09, :3] = crimson
        # Glowing red mask eye lenses
        out[in_eye_rim, :3] = navy_dark
        out[in_eye_white, :3] = crimson_bright
    else:
        # Miles Morales: matte charcoal-black + bold crimson V-shoulders, webs & emblem
        black = np.array([0.10, 0.10, 0.13], dtype=np.float32)
        crimson = np.array([0.85, 0.11, 0.16], dtype=np.float32)
        crimson_dim = np.array([0.52, 0.07, 0.10], dtype=np.float32)
        white = np.array([0.96, 0.97, 1.0], dtype=np.float32)

        out[:, :, :3] = black
        # Subtle red web lines on head & shoulders
        red_zone = is_head | is_neck | is_shoulders | (is_torso & (nz > 0.68))
        out[red_zone & web_line, :3] = crimson_dim
        # Crimson collar / V-stripe along shoulders & upper arms
        v_stripe = (nz > 0.72) & (nz < 0.835) & (ax > 0.11) & (ax < 0.36)
        out[v_stripe, :3] = crimson
        # Crimson fingertips & boot soles/ankles
        out[is_hands_tip, :3] = crimson
        out[nz < 0.055, :3] = crimson
        # Bold red spray-paint spider emblem on chest & back
        out[spider_emblem, :3] = crimson
        # Iconic white lenses with thick crimson rims
        out[in_eye_rim, :3] = crimson
        out[in_eye_white, :3] = white

    suit_img = bpy.data.images.new(f"suit_{variant}", width=size, height=size, alpha=False)
    suit_img.pixels[:] = out.ravel().tolist()
    suit_img.filepath_raw = str(dst_path)
    suit_img.file_format = "JPEG"
    bpy.context.scene.render.image_settings.file_format = "JPEG"
    bpy.context.scene.render.image_settings.quality = 90
    suit_img.save()

    bpy.data.images.remove(suit_img)
    bpy.data.images.remove(pos_img)
    bpy.data.materials.remove(bake_mat)
    return dst_path


def build_spider_peter_variant(
    tmp_root: Path,
    char_id: str,
    display_name: str,
    target_height: float,
    variant: str,
    width_scale: float = 1.0,
    web_color: list[float] | None = None,
) -> dict[str, object]:
    print(f"\n=== Building {char_id} ({display_name}) ===")
    clear_scene()

    extract_dir = tmp_root / char_id
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        CHAR_DIR / "spiderman-2099-spiderman-across-the-spider-verse.zip", "r"
    ) as zf:
        zf.extractall(extract_dir)

    blend_path = next(extract_dir.rglob("*.blend"))
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))

    arm_obj = bpy.data.objects.get("Armature")
    mesh_obj = bpy.data.objects.get("peter:ripeterhero_hi_cn_body1.001")
    if arm_obj is None or mesh_obj is None:
        raise RuntimeError(f"{char_id}: missing Armature or peter body mesh in blend file")

    # Discard widgets, cape planes, cameras, lights
    for obj in list(bpy.data.objects):
        if obj not in (arm_obj, mesh_obj):
            bpy.data.objects.remove(obj, do_unlink=True)

    remove_existing_actions(arm_obj)
    clear_pose(arm_obj)

    # Remove all pose-bone constraints (e.g. leg IK / foot COPY_ROTATION targeting
    # HeelIK/KneeIK) so baked Mixamo keyframes drive the skeleton directly without
    # pulling the legs together at the knees.
    for pb in arm_obj.pose.bones:
        for con in list(pb.constraints):
            pb.constraints.remove(con)

    # Rename peter:* bones to canonical names (core + fingers)
    for old_name, new_name in SPIDER_PETER_BONE_RENAME.items():
        if old_name in arm_obj.data.bones:
            arm_obj.data.bones[old_name].name = new_name

    # Normalize scale to target height & feet at Z = 0
    bpy.context.view_layer.update()
    zs = [(mesh_obj.matrix_world @ Vector(c)).z for c in mesh_obj.bound_box]
    raw_h = max(zs) - min(zs)
    s = target_height / max(1e-4, raw_h)
    arm_obj.scale = (
        arm_obj.scale.x * s * width_scale,
        arm_obj.scale.y * s * width_scale,
        arm_obj.scale.z * s,
    )
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()

    zs2 = [(mesh_obj.matrix_world @ Vector(c)).z for c in mesh_obj.bound_box]
    arm_obj.location.z -= min(zs2)
    bpy.context.view_layer.update()
    print(f"  Scaled raw_h={raw_h:.3f} -> {target_height:.2f} m, min_z shifted by {-min(zs2):.4f} m")

    # Bind freshly baked diffuse suit texture (classic / miles / 2099)
    tex_path = extract_dir / f"{char_id}_1024.jpg"
    _create_procedural_suit_image(mesh_obj, variant, tex_path, size=1024)

    suit_mat = make_diffuse_material(f"mat_{char_id}", tex_path)
    for slot in mesh_obj.material_slots:
        slot.material = suit_mat
    if not mesh_obj.material_slots:
        mesh_obj.data.materials.append(suit_mat)

    bpy.context.scene.render.fps = 30
    bpy.context.view_layer.update()
    dst_rest_world = compute_rest_world_matrices(arm_obj)
    dst_hip_height = max(0.3, dst_rest_world["hip"].translation.z)
    print(f"  dst_hip_height={dst_hip_height:.3f} m, bones={len(arm_obj.data.bones)}")

    for clip_name, anim_file in ANIMATIONS:
        retarget_clip(arm_obj, clip_name, ANIM_DIR / anim_file, dst_rest_world, dst_hip_height)

    out_path = OUT_DIR / f"{char_id}.glb"
    export_character_glb(arm_obj, [mesh_obj], out_path)
    entry: dict[str, object] = {
        "id": char_id,
        "name": display_name,
        "gender": "male",
        "url": f"/characters/{char_id}.glb",
    }
    if web_color is not None:
        entry["webColor"] = web_color
    return entry


def build_spiderman_classic(tmp_root: Path) -> dict[str, object]:
    return build_spider_peter_variant(
        tmp_root,
        char_id="spiderman_classic",
        display_name="Spider-Man",
        target_height=1.78,
        variant="classic",
    )


def build_miles_morales(tmp_root: Path) -> dict[str, object]:
    return build_spider_peter_variant(
        tmp_root,
        char_id="miles_morales",
        display_name="Miles Morales",
        target_height=1.72,
        variant="miles",
        width_scale=0.95,
    )


def build_spiderman_2099(tmp_root: Path) -> dict[str, object]:
    return build_spider_peter_variant(
        tmp_root,
        char_id="spiderman_2099",
        display_name="Spider-Man 2099",
        target_height=1.88,
        variant="2099",
        web_color=[1.35, 0.28, 0.22],
    )


def main() -> None:
    import sys

    only: set[str] | None = None
    if "--only" in sys.argv:
        idx = sys.argv.index("--only")
        if idx + 1 < len(sys.argv):
            only = {s.strip() for s in sys.argv[idx + 1].split(",") if s.strip()}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        ("spiderman_classic", build_spiderman_classic),
        ("miles_morales", build_miles_morales),
        ("spider_gwen", build_spider_gwen),
        ("spiderman_2099", build_spiderman_2099),
    ]
    manifest_path = OUT_DIR / "manifest.json"
    existing_entries: dict[str, dict[str, object]] = {}
    if only is not None and manifest_path.exists():
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in data.get("characters", []):
            existing_entries[entry["id"]] = entry

    with tempfile.TemporaryDirectory(prefix="kyiv_chars_v2_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        entries: list[dict[str, object]] = []
        for cid, fn in builders:
            if only is not None and cid not in only:
                if cid in existing_entries:
                    entries.append(existing_entries[cid])
                continue
            entries.append(fn(tmp_root))

    manifest = {
        "version": 1,
        "defaultId": "spiderman_classic",
        "characters": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {manifest_path}")


if __name__ == "__main__":
    main()
