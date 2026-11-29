# Floor 1 foliage (T-122): low-poly trees and bushes for the grassland, made in Blender (AGENTS.md > Models).
#
#   blender --background --factory-startup --python tools/blender/build_floor1_foliage.py -- [preview.png]
#
# Writes art/Foliage/Floor1Foliage.blend and art/Foliage/Floor1Foliage.fbx (and a preview render if a path is given).
# Every mesh is named <Model>_<Part>: OakTree_Trunk, OakTree_Leaves, PineTree_..., BirchTree_..., Bush_Leaves.
# After importing the FBX into Studio, tools/studio/setup_foliage_templates.lua groups them into
# ReplicatedStorage.Assets.Foliage.<Model>, colours them and stands them upright (Studio's importer brings these in with
# their up axis pointing along -Z). Sizes are in studs (1 Blender unit = 1 stud);
# the Studio script rescales each model to its target height anyway.
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT_DIR = os.path.join(ROOT, "art", "Foliage")
args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
PREVIEW = args[0] if args else None
rng = random.Random(7)

BARK = (0.33, 0.22, 0.14)
BIRCH_BARK = (0.86, 0.84, 0.78)
LEAVES = (0.30, 0.55, 0.20)
PINE = (0.16, 0.36, 0.20)


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.materials):
        for item in list(block):
            block.remove(item)


def material(name, color):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1)
        bsdf.inputs["Roughness"].default_value = 0.9
    return mat


def jitter(verts, amount):
    for v in verts:
        v.co += Vector((rng.uniform(-amount, amount), rng.uniform(-amount, amount), rng.uniform(-amount, amount)))


def cone(bm, segments, r_bottom, r_top, height, base, tilt=(0.0, 0.0), spin=0.0):
    """A tapered cylinder (or a cone when r_top is 0) standing on `base`, tilted by (x, y) radians."""
    mat = (
        Matrix.Translation(Vector(base))
        @ Matrix.Rotation(tilt[0], 4, "X")
        @ Matrix.Rotation(tilt[1], 4, "Y")
        @ Matrix.Rotation(spin, 4, "Z")
        @ Matrix.Translation((0, 0, height / 2))
    )
    result = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segments, radius1=r_bottom, radius2=r_top, depth=height, matrix=mat
    )
    return result["verts"]


def blob(bm, radius, center, squash=1.0, amount=0.12, subdivisions=2):
    """A lumpy low-poly sphere for leaf clusters."""
    mat = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((1, 1, squash, 1))
    result = bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=radius, matrix=mat)
    jitter(result["verts"], radius * amount)
    return result["verts"]


def make_object(name, bm, mat, location):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = False
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def oak(location):
    bm = bmesh.new()
    cone(bm, 7, 1.6, 1.0, 1.6, (0, 0, 0))  # root flare
    trunk = cone(bm, 7, 1.1, 0.6, 10, (0, 0, 0.8))
    for v in trunk:  # a slight lean
        v.co.x += v.co.z * 0.03
    cone(bm, 5, 0.42, 0.18, 4.5, (0.3, 0, 7), tilt=(0, math.radians(48)))
    cone(bm, 5, 0.38, 0.16, 4.0, (0, 0.2, 8), tilt=(math.radians(-50), 0))
    make_object("OakTree_Trunk", bm, material("Bark", BARK), location)
    bm = bmesh.new()
    for radius, center in [
        (5.2, (0.3, 0, 13)),
        (3.8, (3.4, 0.8, 11.2)),
        (3.9, (-3.0, -1.4, 11.6)),
        (3.4, (0.6, -3.2, 12.2)),
        (3.6, (-1.0, 3.0, 13.6)),
        (3.2, (0.8, 0.6, 16.2)),
    ]:
        blob(bm, radius, center, squash=0.85)
    make_object("OakTree_Leaves", bm, material("Leaves", LEAVES), location)


def pine(location):
    bm = bmesh.new()
    cone(bm, 6, 0.75, 0.25, 15, (0, 0, 0))
    make_object("PineTree_Trunk", bm, material("Bark", BARK), location)
    bm = bmesh.new()
    for radius, height, z in [(4.8, 6.5, 3.5), (4.0, 6.0, 6.8), (3.1, 5.5, 9.8), (2.1, 5.0, 12.6)]:
        verts = cone(bm, 8, radius, 0.0, height, (0, 0, z), spin=rng.uniform(0, math.pi))
        jitter([v for v in verts if v.co.z < z + 0.5], radius * 0.08)
    make_object("PineTree_Leaves", bm, material("Pine", PINE), location)


def birch(location):
    bm = bmesh.new()
    trunk = cone(bm, 6, 0.5, 0.3, 13, (0, 0, 0))
    for v in trunk:
        v.co.y += math.sin(v.co.z * 0.35) * 0.25
    make_object("BirchTree_Trunk", bm, material("BirchBark", BIRCH_BARK), location)
    bm = bmesh.new()
    for radius, center in [(2.8, (0, 0, 11.5)), (2.4, (1.4, 0.6, 13.6)), (2.3, (-1.2, -0.8, 13.2)), (2.0, (0.2, 0.3, 15.4))]:
        blob(bm, radius, center, squash=1.3)
    make_object("BirchTree_Leaves", bm, material("Leaves", LEAVES), location)


def bush(location):
    bm = bmesh.new()
    for radius, center in [(2.0, (0, 0, 1.3)), (1.6, (1.6, 0.4, 1.0)), (1.5, (-1.4, -0.6, 1.0)), (1.3, (0.2, -1.5, 0.9))]:
        blob(bm, radius, center, squash=0.8, amount=0.1)
    make_object("Bush_Leaves", bm, material("Leaves", LEAVES), location)


def render_preview(path):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.render.resolution_x, scene.render.resolution_y = 1400, 600
    scene.render.film_transparent = False
    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam = bpy.data.objects.new("PreviewCamera", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (37.5, -105, 26)
    direction = Vector((37.5, 0, 8)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 35
    scene.camera = cam
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)


clear_scene()
oak((0, 0, 0))
pine((25, 0, 0))
birch((50, 0, 0))
bush((75, 0, 0))
os.makedirs(OUT_DIR, exist_ok=True)
bpy.ops.export_scene.fbx(
    filepath=os.path.join(OUT_DIR, "Floor1Foliage.fbx"),
    object_types={"MESH"},
    use_selection=False,
    mesh_smooth_type="FACE",
    axis_forward="-Z",
    axis_up="Y",
    apply_unit_scale=True,
)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, "Floor1Foliage.blend"))
if PREVIEW:
    render_preview(PREVIEW)
tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
print(f"[Foliage] {len([o for o in bpy.data.objects if o.type == 'MESH'])} meshes, {tris} faces -> {OUT_DIR}")
