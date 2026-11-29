"""Builds models into FBX files plus a manifest the game reads.

Run through tools/art.py, or directly:
    blender -b --factory-startup --python blender/build.py -- <out dir> [ModelName ...]
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lowpoly  # noqa: E402
import models  # noqa: E402


def main():
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    out_dir = os.path.abspath(args[0] if args else os.path.join(os.path.dirname(__file__), "..", "export"))
    names = args[1:] or list(models.MODELS)
    os.makedirs(out_dir, exist_ok=True)
    manifest_path = os.path.join(out_dir, "manifest.json")
    manifest = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            manifest = json.load(f)
    for name in names:
        lowpoly.reset()
        pieces = models.MODELS[name]()
        entry = lowpoly.export(name, pieces, os.path.join(out_dir, name + ".fbx"))
        manifest[name] = entry
        tris = sum(p["tris"] for p in entry["pieces"])
        print(f"[art] {name}: {len(entry['pieces'])} pieces, {tris} tris")
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)

    # The same models in one file (objects named Model__Piece), so Studio's 3D importer can bring the
    # whole batch in with a single import.
    lowpoly.reset()
    import bpy

    objects = []
    for name in names:
        for piece in models.MODELS[name]():
            obj = piece.build()
            if len(obj.data.vertices) == 0:
                bpy.data.objects.remove(obj, do_unlink=True)
                continue
            obj.name = f"{name}__{piece.name}"
            obj.data.name = obj.name
            objects.append(obj)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(out_dir, "AllArt.fbx"),
        use_selection=True,
        object_types={"MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
    )
    print(f"[art] AllArt: {len(objects)} pieces")


main()
