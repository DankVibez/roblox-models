"""Renders the townsfolk (npcs.py) whole, on R15 bodies in their skin tones, so they can be checked
before import.

    blender -b --factory-startup --python blender/npc_preview.py -- <out.png> [--outfits A,B] [--views front,back]
        [--pose stand|walk] [--head] [--lids] [--props] [--hold] [--magenta] [--size WxH] [--samples N] [--tilt DEG]

  --views   any of front, back, side, left, hero, heroback (default: front,heroback)
  --pose    walk bends the arms and legs, to check nothing gaps or clips
  --head    close-ups of the heads
  --lids    eyes shut
  --props   the props instead of the outfits
  --hold    put each outfit's prop in its right hand
  --magenta paint the body under the clothes magenta, so any gap shows
  --tilt    how far down the camera looks (default 8 degrees; players look down at about 25)
"""

import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lowpoly  # noqa: E402
import npcs  # noqa: E402
from npc_kit import REF  # noqa: E402

# Roblox material -> (roughness, metallic), as in render.py
LOOK = {"Metal": (0.35, 0.75), "Glass": (0.08, 0.0), "SmoothPlastic": (0.45, 0.0), "Leather": (0.6, 0.0)}


def material(piece):
    key = f"{piece.material}_{piece.color}_{piece.transparency}"
    mat = bpy.data.materials.get(key)
    if mat:
        return mat
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    rough, metal = LOOK.get(piece.material, (0.85, 0.0))
    bsdf.inputs["Base Color"].default_value = (*[(c / 255) ** 2.2 for c in piece.color], 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if piece.transparency:
        bsdf.inputs["Alpha"].default_value = 1 - piece.transparency
    return mat


# part centres relative to the root (Roblox axes) and each part's joint (in the root's space, Roblox axes)
BONES = {
    "LowerTorso": (None, (0, -0.8, 0), (0, -0.99, 0)),
    "UpperTorso": ("LowerTorso", (0, 0.25, 0), (0, -0.6, 0)),
    "Head": ("UpperTorso", (0, 1.674, 0), (0, 1.1, 0)),
    "RightUpperArm": ("UpperTorso", (1.472, 0.428, 0), (1.2, 0.82, 0)),
    "RightLowerArm": ("RightUpperArm", (1.472, -0.202, 0), (1.472, 0.08, 0)),
    "RightHand": ("RightLowerArm", (1.472, -0.865, 0), (1.472, -0.74, 0)),
    "LeftUpperArm": ("UpperTorso", (-1.472, 0.428, 0), (-1.2, 0.82, 0)),
    "LeftLowerArm": ("LeftUpperArm", (-1.472, -0.202, 0), (-1.472, 0.08, 0)),
    "LeftHand": ("LeftLowerArm", (-1.472, -0.865, 0), (-1.472, -0.74, 0)),
    "RightUpperLeg": ("LowerTorso", (0.498, -1.471, 0), (0.498, -1.0, 0)),
    "RightLowerLeg": ("RightUpperLeg", (0.498, -2.334, 0), (0.498, -1.9, 0)),
    "RightFoot": ("RightLowerLeg", (0.498, -3.036, 0), (0.498, -2.93, 0)),
    "LeftUpperLeg": ("LowerTorso", (-0.498, -1.471, 0), (-0.498, -1.0, 0)),
    "LeftLowerLeg": ("LeftUpperLeg", (-0.498, -2.334, 0), (-0.498, -1.9, 0)),
    "LeftFoot": ("LeftLowerLeg", (-0.498, -3.036, 0), (-0.498, -2.93, 0)),
}
# degrees about X (Blender: + swings the limb backwards) and about Y
WALK = {
    "RightUpperLeg": 32, "RightLowerLeg": -8, "LeftUpperLeg": -24, "LeftLowerLeg": -42, "RightUpperArm": -28, "RightLowerArm": 30, "LeftUpperArm": 32, "LeftLowerArm": 55,
    "Head": -6, "UpperTorso": -3,
}
VIEWS = {"front": 0, "back": 180, "side": -90, "left": 90, "hero": -32, "heroback": 148}


def b(v):
    return Vector((v[0], -v[2], v[1]))


def figure(name, origin, yaw, opts):
    lift = Vector((0, 0, 3.23))
    world = Matrix.Translation(origin + lift) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    moved = {}
    pose = WALK if opts["pose"] == "walk" else {}
    for bone, (parent, centre, joint) in BONES.items():
        base = moved.get(parent, Matrix.Identity(4))
        j = b(joint)
        m = base @ Matrix.Translation(j) @ Matrix.Rotation(math.radians(pose.get(bone, 0)), 4, "X") @ Matrix.Translation(-j)
        moved[bone] = m
        place = world @ m @ Matrix.Translation(b(centre))
        if opts["head"] and bone not in ("Head", "UpperTorso"):
            continue
        kind = bone.removeprefix("Left").removeprefix("Right")
        w, h, d = REF[kind]
        bpy.ops.mesh.primitive_cube_add(size=1)
        box = bpy.context.object
        box.data.transform(Matrix.Diagonal((w, d, h, 1)))
        bev = box.modifiers.new("round", "BEVEL")
        bev.width = 0.22 if bone == "Head" else 0.05
        bev.segments = 4 if bone == "Head" else 2
        box.matrix_world = place
        under = npcs.UNDER[name]
        color = npcs.SKIN[name] if kind in ("Head", "Hand") else (255, 0, 255) if opts["magenta"] else under[0 if "Torso" in kind else 1 if kind == "UpperArm" else 2 if kind == "LowerArm" else 3 if "Leg" in kind else 4]
        fake = lowpoly.Piece("Body", "SmoothPlastic", color)
        box.data.materials.append(material(fake))
        key = f"{name}_{bone}"
        if key not in npcs.MODELS:
            continue
        for piece in npcs.MODELS[key]():
            if piece.name == "Lids" and not opts["lids"]:
                continue
            obj = piece.build()
            if not len(obj.data.vertices):
                continue
            obj.matrix_world = place
            obj.data.materials.append(material(piece))
        if bone == "RightHand" and opts["hold"] and name in npcs.HOLDS:
            for piece in npcs.MODELS[npcs.HOLDS[name]]():
                obj = piece.build()
                obj.matrix_world = place
                obj.data.materials.append(material(piece))


def light(scene):
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.82, 0.95, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    scene.world = world
    for energy, rot, color in ((3.0, (48, 8, 150), (1, 0.95, 0.86)), (0.8, (60, 0, 40), (0.8, 0.88, 1))):
        sun = bpy.data.lights.new("sun", "SUN")
        sun.energy, sun.color, sun.angle = energy, color, math.radians(6)
        obj = bpy.data.objects.new("sun", sun)
        obj.rotation_euler = [math.radians(a) for a in rot]
        scene.collection.objects.link(obj)


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    out = os.path.abspath(args.pop(0))
    opt = {"--outfits": "", "--views": "front,heroback", "--pose": "stand", "--size": "", "--samples": "32", "--tilt": "8"}
    flags = {"--head": False, "--lids": False, "--props": False, "--hold": False, "--magenta": False}
    while args:
        a = args.pop(0)
        if a in flags:
            flags[a] = True
        else:
            opt[a] = args.pop(0)
    opts = {"pose": opt["--pose"], "lids": flags["--lids"], "head": flags["--head"], "hold": flags["--hold"], "magenta": flags["--magenta"]}
    lowpoly.reset()
    scene = bpy.context.scene
    names = [n for n in opt["--outfits"].split(",") if n] or (list(npcs.PROPS) if flags["--props"] else list(npcs.OUTFITS))
    views = opt["--views"].split(",")
    if flags["--props"]:
        cols = min(6, len(names))
        small = all(n not in ("NpcPropHalberd", "NpcPropBroom") for n in names)
        cw, ch, mid = 3.4, 7.6, 1.3
        if small:
            cw, ch, mid = 3.0, 3.0, 0.1
        cells = [(n, None, i % cols, i // cols) for i, n in enumerate(names)]
        rows = math.ceil(len(names) / cols)
    else:
        per = len(views)
        n_cols = min(len(names), max(1, (8 if len(names) > 6 else 6) // per))
        if len(names) <= 3 and not flags["--head"]:
            n_cols = len(names)
        cols = n_cols * per
        cw, ch, mid = (4.5, 7.3, 3.55) if not flags["--head"] else (3.1, 4.4, 4.7)
        cells = [(n, v, (i % n_cols) * per + k, i // n_cols) for i, n in enumerate(names) for k, v in enumerate(views)]
        rows = math.ceil(len(names) / n_cols)
    # every cell is a figure in front of its own bit of wall, the camera straight on and level
    tilt = math.radians(float(opt["--tilt"]))
    for name, view, c, r in cells:
        origin = Vector((-c * cw, 0, -r * ch))
        if flags["--props"]:
            for piece in npcs.MODELS[name]():
                obj = piece.build()
                obj.matrix_world = Matrix.Translation(origin) @ Matrix.Rotation(math.radians(-55), 4, "Z")
                obj.data.materials.append(material(piece))
        else:
            figure(name, origin, VIEWS[view], opts)
    light(scene)
    bpy.ops.mesh.primitive_plane_add(size=4000)
    wall = bpy.context.object
    wall.rotation_euler = (math.radians(90), 0, 0)
    wall.location = (0, -6, 0)
    gm = bpy.data.materials.new("wall")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.22, 0.25, 0.3, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
    wall.data.materials.append(gm)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(opt["--samples"])
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Standard"
    w, h = cols * cw, rows * ch
    if opt["--size"]:
        scene.render.resolution_x, scene.render.resolution_y = (int(v) for v in opt["--size"].split("x"))
    else:
        s = min(2400 / w, 2000 / h, 300 if flags["--head"] else 200)
        scene.render.resolution_x, scene.render.resolution_y = int(w * s), int(h * s)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(w, h)
    cam.data.clip_end = 500
    target = Vector((-(cols - 1) * cw / 2, 0, -(rows - 1) * ch / 2 + mid))
    cam.location = target + Vector((0, 60 * math.cos(tilt), 60 * math.sin(tilt)))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("[preview]", out)


main()
