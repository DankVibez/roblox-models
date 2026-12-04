"""Renders a contact sheet of models so they can be checked without Roblox.

    blender -b --factory-startup --python blender/preview.py -- <out.png> [ModelName ...]
"""

import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lowpoly  # noqa: E402
import models  # noqa: E402


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    out = os.path.abspath(args[0])
    names = args[1:] or [n for n in models.MODELS if n != "PipelineTest"]
    lowpoly.reset()
    cols = math.ceil(math.sqrt(len(names)))
    spacing = 26
    for i, name in enumerate(names):
        ox = (i % cols) * spacing
        oy = -(i // cols) * spacing
        pieces = models.MODELS[name]()
        weapon = name.startswith(("Wooden", "Iron", "Meadow", "Gloopcaliber", "GloopScepter"))
        small = name in ("GrassTuft", "Flowers", "Pebbles", "WallTorch", "Bollard", "Buoy", "Telescope") or (name.startswith("Prop") and name != "PropFishingRod")
        for piece in pieces:
            obj = piece.build()
            obj.location = (ox, oy, 0)
            if weapon:
                # lay the sword flat-side to the camera so the edge, fuller and guard read
                obj.scale = (4.5, 4.5, 4.5)
                obj.rotation_euler = (0, 0, math.radians(90))
                obj.location = (ox + 9, oy, 4)
            elif small:
                obj.scale = (4, 4, 4)
            mat = bpy.data.materials.new(piece.name)
            mat.diffuse_color = (*[(c / 255) ** 2.2 for c in piece.color], 1)
            obj.data.materials.append(mat)
        # the camera looks from the models' front (+Y), so the label lies in front, turned to face it
        bpy.ops.object.text_add(location=(ox, oy + 10, 0), rotation=(0, 0, math.pi))
        label = bpy.context.object
        label.data.body = name
        label.data.size = 2
        label.data.align_x = "CENTER"

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_cavity = True
    shading.show_object_outline = False
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 1400
    world = bpy.data.worlds.new("w")
    scene.world = world
    rows = math.ceil(len(names) / cols)
    centre = Vector(((cols - 1) * spacing / 2, -(rows - 1) * spacing / 2, 4))
    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = max(cols, rows) * spacing * 1.25
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = centre + Vector((-50, 130, 80))
    direction = centre - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("[preview]", out)


main()
