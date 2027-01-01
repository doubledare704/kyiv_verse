"""Build landmarks, save an editable .blend and export game GLBs.

blender -b --factory-startup -P tools/kyiv/landmarks/generate.py -- [--blend PATH] [names... | bridges | khreshchatyk | olimpiiska | pechersk | zvirynetska]
"""

import importlib
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).parent))
import hrushevskoho_podil_props
import hrushevskoho_podil_quarter
import maidan
import olimpiiska_quarter
import palats_ukraina_quarter
import pechersk
import towers
import vasylkivska_props
import zvirynetska
from bridge_render import surroundings
from kit import WORLD

BRIDGES = {}
for file in sorted(Path(__file__).parent.glob("bridges_*.py")):
    BRIDGES.update(importlib.import_module(file.stem).MODELS)
STREET = {}
for file in sorted(Path(__file__).parent.glob("khreshchatyk_*.py")):
    STREET.update(getattr(importlib.import_module(file.stem), "MODELS", {}))
MODELS = {
    **towers.MODELS,
    **maidan.MODELS,
    **STREET,
    **olimpiiska_quarter.MODELS,
    **palats_ukraina_quarter.MODELS,
    **vasylkivska_props.MODELS,
    **hrushevskoho_podil_quarter.MODELS,
    **hrushevskoho_podil_props.MODELS,
    **pechersk.MODELS,
    **zvirynetska.MODELS,
    **BRIDGES,
}
COLLECTIONS = {"independence_monument": "INDEPENDENCE_MONUMENT", "post_office": "MAIN_POST_OFFICE",
               "maidan_square": "PUBLIC_SPACE"}
# Maximum distance to the landmark bounds at which each level is requested.
RANGES = {0: 150, 1: 520}


def collection(name, parent):
    found = bpy.data.collections.new(name)
    parent.children.link(found)
    return found


def export(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path.parent.mkdir(parents=True, exist_ok=True)
    visual = "collider" not in obj.name
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_normals=visual,
        export_texcoords=False,
        export_attributes=visual,
        export_vertex_color="NONE",
        export_materials="EXPORT" if visual else "NONE",
        export_animations=False,
        export_draco_mesh_compression_enable=visual,
        export_draco_position_quantization=18,
        export_draco_normal_quantization=10,
        export_draco_generic_quantization=20,
        export_copyright="© OpenStreetMap contributors, ODbL 1.0",
    )


def triangles(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def run(names, blend):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = collection("KYIV_LANDMARKS", bpy.context.scene.collection)
    groups = {}
    for name in ("GULLIVER", "PARUS", "MAIDAN", "KHRESHCHATYK", "OLIMPIISKA", "PALATS_UKRAINA", "VASYLKIVSKA_PROPS", "HRUSHEVSKOHO_PODIL", "PECHERSK", "BRIDGES"):
        groups[name] = collection(name, root)
    colliders = collection("COLLIDERS", groups["MAIDAN"])
    stats = {}
    chunks = []
    for name in names:
        build, build_collider = MODELS[name]
        bridge = name in BRIDGES
        tower = collection(name.upper(), groups["BRIDGES"]) if bridge else groups.get(name.upper())
        if name in pechersk.MODELS or name in zvirynetska.MODELS:
            tower = collection(name.upper(), groups["PECHERSK"])
        if name in olimpiiska_quarter.MODELS:
            tower = collection(name.upper(), groups["OLIMPIISKA"])
        if name in palats_ukraina_quarter.MODELS:
            tower = collection(name.upper(), groups["PALATS_UKRAINA"])
        if name in vasylkivska_props.MODELS:
            tower = collection(name.upper(), groups["VASYLKIVSKA_PROPS"])
        if name in hrushevskoho_podil_quarter.MODELS or name in hrushevskoho_podil_props.MODELS:
            tower = collection(name.upper(), groups["HRUSHEVSKOHO_PODIL"])
        home = tower or collection(COLLECTIONS.get(name, name.upper()), groups["KHRESHCHATYK" if name in STREET else "MAIDAN"])
        entry = stats[name] = {}
        folder = WORLD / "landmarks" / name
        for lod in range(3):
            obj = build(lod).finish(collection(f"{name}_LOD{lod}", home))
            path = folder / f"visual_lod{lod}.glb"
            export(obj, path)
            entry[f"lod{lod}"] = dict(triangles=triangles(obj), kB=round(path.stat().st_size / 1000, 1),
                                      materials=len(obj.data.materials))
            if lod == 0:
                xs, ys, zs = zip(*((v.co.x, v.co.z, -v.co.y) for v in obj.data.vertices))
        obj = build_collider().finish(collection(f"{name}_COLLIDER", home) if tower else colliders)
        export(obj, folder / "collider.glb")
        entry["collider"] = dict(triangles=triangles(obj),
                                 kB=round((folder / "collider.glb").stat().st_size / 1000, 1))
        chunks.append(dict(
            id=f"landmark_{name}", name=name.replace("_", " ").title() + " Bridge" * bridge,
            visualUrl=f"/world/landmarks/{name}/visual_lod2.glb",
            colliderUrl=f"/world/landmarks/{name}/collider.glb",
            bounds=dict(min=dict(x=int(min(xs)) - 1, y=int(min(ys)) - 1, z=int(min(zs)) - 1),
                        max=dict(x=int(max(xs)) + 1, y=int(max(ys)) + 1, z=int(max(zs)) + 1)),
            surfaceTag="bridge" if bridge else "building",
            details=[dict(url=f"/world/landmarks/{name}/visual_lod{lod}.glb", distance=RANGES[lod])
                     for lod in (0, 1)],
        ))
        print(name, json.dumps(entry), flush=True)
    path = WORLD / "manifest.json"
    manifest = json.loads(path.read_text())
    ids = {c["id"] for c in chunks}
    kept = [c for c in manifest["chunks"] if c["id"] not in ids]
    manifest["chunks"] = kept[:1] + chunks + kept[1:]
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    report = WORLD / "landmarks/stats.json"
    old = json.loads(report.read_text()) if report.exists() else {}
    report.write_text(json.dumps({**old, **stats}, indent=2) + "\n")
    if blend:
        reference = collection("REFERENCE_GEOMETRY", bpy.context.scene.collection)
        before = set(bpy.data.objects)
        if set(names) <= set(BRIDGES):
            surroundings(names)
        else:
            bpy.ops.import_scene.gltf(filepath=str(WORLD / "kyiv_center_visual.glb"))
            if (
                olimpiiska_quarter.MODELS.keys()
                | palats_ukraina_quarter.MODELS.keys()
                | vasylkivska_props.MODELS.keys()
                | hrushevskoho_podil_quarter.MODELS.keys()
                | hrushevskoho_podil_props.MODELS.keys()
                | pechersk.MODELS.keys()
                | zvirynetska.MODELS.keys()
            ) & set(names):
                for tile in ("grid_0_0", "grid_0_1", "grid_1_1", "grid_0_-1"):
                    bpy.ops.import_scene.gltf(filepath=str(WORLD / f"kyiv_{tile}_visual.glb"))
        for obj in set(bpy.data.objects) - before:
            for owner in obj.users_collection:
                owner.objects.unlink(obj)
            reference.objects.link(obj)
        # Only the closest level starts visible in the editable scene.
        pending = [bpy.context.view_layer.layer_collection]
        while pending:
            layer = pending.pop()
            layer.hide_viewport = layer.name.endswith(("LOD1", "LOD2", "COLLIDER", "COLLIDERS"))
            pending.extend(layer.children)
        bpy.context.preferences.filepaths.save_version = 5
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(blend).expanduser()))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    blend = None
    if "--blend" in args:
        i = args.index("--blend")
        blend = args[i + 1]
        del args[i : i + 2]
    sets = {
        "zvirynetska": list(zvirynetska.MODELS),
        "pechersk": list(pechersk.MODELS),
        "bridges": list(BRIDGES),
        "khreshchatyk": list(STREET),
        "olimpiiska": list(olimpiiska_quarter.MODELS),
        "palats_ukraina": list(palats_ukraina_quarter.MODELS),
        "vasylkivska_props": list(vasylkivska_props.MODELS),
        "hrushevskoho_podil": list(hrushevskoho_podil_quarter.MODELS),
        "hp_props": list(hrushevskoho_podil_props.MODELS),
    }
    expanded = [n for arg in args for n in sets.get(arg, [arg])] if args else list(MODELS)
    run(expanded, blend)
