"""Renders the armor sets on R15 mannequins (front and back), so they can be checked before import.

    blender -b --factory-startup --python blender/armor_preview.py -- <out.png> [scale_x scale_y scale_z]

An optional body scale (e.g. 0.72 0.85 0.85) renders a smaller avatar with every piece stretched to
it the way the game does, to check the fit holds.
"""

import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import armor  # noqa: E402
import armor_tiers  # noqa: E402
import lowpoly  # noqa: E402

# R15 part centres relative to the root (Roblox axes), from a default rig
BONES = {
    "Head": ("Head", (0, 1.674, 0)),
    "UpperTorso": ("UpperTorso", (0, 0.25, 0)),
    "LowerTorso": ("LowerTorso", (0, -0.8, 0)),
    "LeftUpperArm": ("UpperArm", (-1.472, 0.428, 0)),
    "RightUpperArm": ("UpperArm", (1.472, 0.428, 0)),
    "LeftLowerArm": ("LowerArm", (-1.472, -0.202, 0)),
    "RightLowerArm": ("LowerArm", (1.472, -0.202, 0)),
    "LeftHand": (None, (-1.472, -0.865, 0)),
    "RightHand": (None, (1.472, -0.865, 0)),
    "LeftUpperLeg": ("UpperLeg", (-0.498, -1.471, 0)),
    "RightUpperLeg": ("UpperLeg", (0.498, -1.471, 0)),
    "LeftLowerLeg": ("LowerLeg", (-0.498, -2.334, 0)),
    "RightLowerLeg": ("LowerLeg", (0.498, -2.334, 0)),
    "LeftFoot": ("Foot", (-0.498, -3.036, 0)),
    "RightFoot": ("Foot", (0.498, -3.036, 0)),
}
HAND = (0.984, 1.028, 0.316)
SETS = {
    "Iron": ["IronHelm", "IronChestplate", "IronGreaves", "IronBoots"],
    "Leather": ["LeatherCap", "LeatherTunic", "LeatherPants", "LeatherBoots"],
    **armor_tiers.SETS,
}
MODELS = {**armor.MODELS, **armor_tiers.MODELS}


def material(name, rgb):
    mat = bpy.data.materials.get(name)
    if not mat:
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (*[(c / 255) ** 2.2 for c in rgb], 1)
    return mat


def mannequin(origin, rot, scale, items):
    sx, sy, sz = scale
    lift = 3.192 * sy
    for bone, (kind, pos) in BONES.items():
        size = armor.SIZE[kind] if kind else HAND
        # Roblox (x, y, z) -> Blender (x, -z, y), body scaled per axis
        centre = Vector((pos[0] * sx, -pos[2] * sz, pos[1] * sy + lift))
        bpy.ops.mesh.primitive_cube_add(size=1)
        body = bpy.context.object
        body.scale = (size[0] * sx, size[1] * sz, size[2] * sy)
        bev = body.modifiers.new("round", "BEVEL")
        bev.width = 0.22 if bone == "Head" else 0.06
        bev.segments = 4 if bone == "Head" else 2
        body.location = centre
        body.data.materials.append(material("Skin", (196, 200, 210) if "Torso" in bone or "Leg" in bone else (232, 196, 160)))
        group = [body]
        for item in items:
            name = f"{item}_{bone}"
            if name not in MODELS:
                continue
            for piece in MODELS[name]():
                obj = piece.build()
                obj.scale = (sx, sz, sy)
                obj.location = centre
                obj.data.materials.append(material(f"{piece.material}{piece.color}", piece.color))
                group.append(obj)
        for obj in group:
            # rotate the whole figure about the origin's vertical axis
            obj.location = origin + rot @ (obj.location)
            obj.rotation_euler = (0, 0, math.atan2(rot[1][0], rot[0][0]))


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    out = os.path.abspath(args[0])
    scale = tuple(float(v) for v in args[1:4]) if len(args) >= 4 else (1.0, 1.0, 1.0)
    zoom = os.environ.get("ZOOM") == "1"
    lowpoly.reset()
    from mathutils import Matrix

    front = Matrix.Rotation(math.radians(-25), 3, "Z")
    back = Matrix.Rotation(math.radians(180 - 25), 3, "Z")
    x = 0
    # PREVIEW_SETS picks the sets (comma-separated), e.g. "Warden,Gelsteel"; the default is the first two
    names = [s for s in os.environ.get("PREVIEW_SETS", "Leather,Iron").split(",") if s in SETS]
    for set_name in names:
        mannequin(Vector((x, 0, 0)), front, scale, SETS[set_name])
        mannequin(Vector((x + 4.2, 0, 0)), back, scale, SETS[set_name])
        x += 9.5
    mannequin(Vector((x, 0, 0)), front, scale, [])

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_cavity = True
    scene.render.resolution_x = 2000 if x <= 20 else 3600
    scene.render.resolution_y = 900 if not zoom else 1000
    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 11 if zoom else max(25, (x + 4) * 1.12)
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    target = Vector((x / 2, 0, 2.6)) if not zoom else Vector((4.75, 0, 4.4))
    cam.location = target + Vector((0, 40, 8))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("[preview]", out)


main()
