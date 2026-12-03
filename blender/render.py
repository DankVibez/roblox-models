"""Renders models nicely enough to judge them: soft sun and sky light, real-looking materials (metal,
glass, neon, wood...), a mid-grey ground, and the models laid out in a row or grid.

    blender -b --factory-startup --python blender/render.py -- <out.png> [--module NAME ...]
        [--view front|back|side|top|hero] [--spacing N] [--scale N] [--size WxH] [--dark] [Model ...]

Several --module options merge their MODELS (default: models.py). Models stand on z = 0 facing the
camera (their front is +Y). --dark lights the scene like a cave, so Neon pieces show their glow.
"""

import importlib
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lowpoly  # noqa: E402

# Roblox material -> (roughness, metallic)
LOOK = {"Metal": (0.35, 0.9), "DiamondPlate": (0.35, 0.9), "CorrodedMetal": (0.75, 0.7), "Foil": (0.2, 1.0), "Glass": (0.08, 0.0), "Ice": (0.15, 0.0), "SmoothPlastic": (0.35, 0.0), "Marble": (0.3, 0.0), "Neon": (0.5, 0.0)}


def material(piece):
    key = f"{piece.name}_{piece.material}_{piece.color}_{piece.transparency}"
    mat = bpy.data.materials.get(key)
    if mat:
        return mat
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    rgb = [(c / 255) ** 2.2 for c in piece.color]
    rough, metal = LOOK.get(piece.material, (0.85, 0.0))
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if piece.material == "Neon":
        bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
        bsdf.inputs["Emission Strength"].default_value = 3.0
    if piece.transparency:
        bsdf.inputs["Alpha"].default_value = 1 - piece.transparency
    return mat


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    out = os.path.abspath(args.pop(0))
    opt = {"--view": "hero", "--spacing": "0", "--scale": "0", "--size": "1600x900"}
    modules, names, dark = [], [], False
    while args:
        a = args.pop(0)
        if a == "--module":
            modules.append(args.pop(0))
        elif a == "--dark":
            dark = True
        elif a in opt:
            opt[a] = args.pop(0)
        else:
            names.append(a)
    models = {}
    for m in modules or ["models"]:
        models.update(importlib.import_module(m).MODELS)
    names = names or list(models)
    lowpoly.reset()
    built, widest = [], 1.0
    for name in names:
        objs = []
        for piece in models[name]():
            obj = piece.build()
            if not len(obj.data.vertices):
                continue
            obj.data.materials.append(material(piece))
            objs.append(obj)
        lo = Vector((min(lowpoly.bounds(o)[0][i] for o in objs) for i in range(3)))
        hi = Vector((max(lowpoly.bounds(o)[1][i] for o in objs) for i in range(3)))
        built.append((name, objs, lo, hi))
        widest = max(widest, hi.x - lo.x, hi.y - lo.y)
    spacing = float(opt["--spacing"]) or widest * 1.25
    cols = len(built) if len(built) <= 5 else math.ceil(math.sqrt(len(built) * 1.8))
    tallest = max(hi.z - min(lo.z, 0) for _, _, lo, hi in built)
    for i, (name, objs, lo, hi) in enumerate(built):
        ox, oy = -(i % cols) * spacing, -(i // cols) * max(spacing, tallest * 0.9)
        # (models face +Y, toward the camera, so left to right runs along -X)
        lift = -lo.z if lo.z < -0.2 else 0.0
        for o in objs:
            o.location = (ox, oy, lift)
    rows = math.ceil(len(built) / cols)
    centre = Vector((-(cols - 1) * spacing / 2, -(rows - 1) * max(spacing, tallest * 0.9) / 2, tallest * 0.42))
    bpy.ops.mesh.primitive_plane_add(size=4000)
    ground = bpy.context.object
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.022, 0.03, 1) if dark else (0.3, 0.31, 0.33, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(gm)
    scene = bpy.context.scene
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.06, 0.1, 1) if dark else (0.75, 0.82, 0.95, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.5 if dark else 0.55
    scene.world = world
    for energy, rot, color in ((1.2 if dark else 3.2, (48, 8, 150), (1, 0.95, 0.86)), (0.3 if dark else 0.8, (60, 0, 40), (0.8, 0.88, 1))):
        sun = bpy.data.lights.new("sun", "SUN")
        sun.energy, sun.color, sun.angle = energy, color, math.radians(6)
        obj = bpy.data.objects.new("sun", sun)
        obj.rotation_euler = [math.radians(a) for a in rot]
        scene.collection.objects.link(obj)
    w, h = (int(v) for v in opt["--size"].split("x"))
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Standard"
    views = {"front": (0, 1, 0.12), "back": (0, -1, 0.2), "side": (1, 0.15, 0.2), "top": (0, 0.25, 1), "hero": (0.35, 1, 0.42)}
    d = Vector(views[opt["--view"]]).normalized()
    extent = max((cols * spacing) * 1.02, (rows * max(spacing, tallest * 0.9) * 0.75 + tallest) * w / h * 0.85)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = float(opt["--scale"]) or extent
    cam.data.clip_end = 5000
    cam.location = centre + d * 400
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("[render]", out, ", ".join(n for n, *_ in built))


main()
