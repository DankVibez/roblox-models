"""Helpers for building stylized low-poly models in Blender from code.

Conventions (so the game can place pieces without guessing):
- 1 Blender unit = 1 Roblox stud.
- Each model is built around its origin with the ground at z = 0. In Roblox that origin becomes the
  model's pivot (bottom centre).
- A model is split into pieces, one per Roblox material. Each piece is its own Blender object and
  becomes its own MeshPart, so it can use a real Roblox material (Wood, Slate, Metal...) and colour.
- Blender +Y is Roblox -Z (the way the model faces), Blender +Z is Roblox +Y (up).
"""

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def to_roblox(v):
    """Blender (x, y, z) -> Roblox (x, y, z)."""
    return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]


class Piece:
    """One material's worth of geometry, accumulated from primitives into a single bmesh."""

    def __init__(self, name, material, color, collide="Box", variant=None, neon_light=None, transparency=0.0):
        self.name = name
        self.material = material
        self.color = color
        self.collide = collide  # "Box", "Hull", "Default", "Precise" (walkable ground) or "None"
        self.variant = variant  # optional MaterialVariant name
        self.light = neon_light  # optional {"range":..,"brightness":..} for a PointLight
        self.transparency = transparency  # e.g. slime gel (Glass material) you can see into
        self.bm = bmesh.new()
        self.mods = []  # Blender modifiers applied when the piece is built (see organic / bevel / cut)
        self.cutters = []
        self.bone = None  # armor: the R15 body part this piece is fitted to
        self.ref = None  # armor: that body part's reference size (Roblox axes) the piece was modelled on

    def _added(self, result):
        return result["verts"]

    def mirrored(self):
        """A copy reflected left-right (across x = 0), for the other arm or leg."""
        twin = Piece(self.name, self.material, self.color, self.collide, self.variant, self.light, self.transparency)
        twin.bm = self.bm.copy()
        bmesh.ops.transform(twin.bm, matrix=Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0)), verts=twin.bm.verts)
        bmesh.ops.reverse_faces(twin.bm, faces=twin.bm.faces)
        twin.mods = list(self.mods)
        twin.bone, twin.ref = self.bone, self.ref
        return twin

    # ---- finishing passes (applied in build) -------------------------------------------------

    def organic(self, subdiv=1, strength=0.5, scale=1.0, decimate=0.4, kind="CLOUDS"):
        """Sculpted low-poly look: subdivide, push the surface around with noise, then collapse
        back down to big flat facets."""
        self.mods.append(("organic", subdiv, strength, scale, decimate, kind))
        return self

    def bevel(self, width=0.04, segments=1, angle=35):
        """Chamfers the sharp edges so they catch the light."""
        self.mods.append(("bevel", width, segments, angle))
        return self

    def cut(self, build_cutter):
        """Boolean-subtracts a shape. `build_cutter(piece)` adds the cutter's geometry to a scratch piece."""
        scratch = Piece("_cutter", "SmoothPlastic", (0, 0, 0))
        build_cutter(scratch)
        self.cutters.append(scratch)
        return self

    # ---- shapes ------------------------------------------------------------------------------

    def tube(self, points, radii, sides=8, twist=0.0, cap_end=True, tip=None):
        """A tube swept along a polyline (trunks, branches, grips). One radius per point; a radius
        can be a function of the ring angle for bumpy cross-sections. Ends are capped, or the last
        ring closes to `tip`."""
        pts = [Vector(p) for p in points]
        rings = []
        prev_u = None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
            u = (prev_u - d * prev_u.dot(d)).normalized() if prev_u is not None else d.cross(ref).normalized()
            if u.length < 1e-6:
                u = d.cross(ref).normalized()
            prev_u = u
            v = d.cross(u).normalized()
            r = radii[i]
            ring = []
            for k in range(sides):
                a = k / sides * math.tau + twist * i
                rr = r(a) if callable(r) else r
                ring.append(p + (u * math.cos(a) + v * math.sin(a)) * rr)
            rings.append([tuple(c) for c in ring])
        if tip is None and not cap_end:
            tip = tuple(pts[-1])
        return self.loft(rings, tip=tip)

    def box(self, size, at=(0, 0, 0), rot=(0, 0, 0), taper=None):
        """A box `size` (x, y, z) centred at `at`. `taper` shrinks the top face (x, y) factors."""
        m = Matrix.Translation(at) @ euler(rot)
        verts = self._added(bmesh.ops.create_cube(self.bm, size=1.0, matrix=m @ Matrix.Diagonal((*size, 1.0))))
        if taper:
            top = max(v.co.z for v in verts)
            centre = sum((v.co for v in verts), Vector()) / len(verts)
            for v in verts:
                if abs(v.co.z - top) < 1e-4:
                    v.co.x = centre.x + (v.co.x - centre.x) * taper[0]
                    v.co.y = centre.y + (v.co.y - centre.y) * taper[1]
        return verts

    def cyl(self, radius_bottom, radius_top, height, at=(0, 0, 0), rot=(0, 0, 0), segments=7):
        """A cylinder / cone standing on `at` (its base), `height` tall along its local +Z."""
        m = Matrix.Translation(at) @ euler(rot) @ Matrix.Translation((0, 0, height / 2))
        return self._added(
            bmesh.ops.create_cone(
                self.bm,
                cap_ends=True,
                cap_tris=False,
                segments=segments,
                radius1=radius_bottom,
                radius2=radius_top,
                depth=height,
                matrix=m,
            )
        )

    def ball(self, radius, at=(0, 0, 0), squash=(1, 1, 1), subdiv=2, rot=(0, 0, 0)):
        m = Matrix.Translation(at) @ euler(rot) @ Matrix.Diagonal((*squash, 1.0))
        return self._added(bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=radius, matrix=m))

    def poly(self, points, height, at=(0, 0, 0), rot=(0, 0, 0)):
        """Extrude a flat outline (list of (x, y)) `height` along local +Z. Good for blades."""
        m = Matrix.Translation(at) @ euler(rot)
        bottom = [self.bm.verts.new(m @ Vector((x, y, 0))) for x, y in points]
        top = [self.bm.verts.new(m @ Vector((x, y, height))) for x, y in points]
        self.bm.faces.new(list(reversed(bottom)))
        self.bm.faces.new(top)
        n = len(points)
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
        return bottom + top

    def poly_yz(self, points, thickness, x=0.0):
        """A flat outline drawn in the Y/Z plane (list of (y, z)), `thickness` thick along X."""
        half = thickness / 2
        front = [self.bm.verts.new(Vector((x + half, y, z))) for y, z in points]
        back = [self.bm.verts.new(Vector((x - half, y, z))) for y, z in points]
        self.bm.faces.new(front)
        self.bm.faces.new(list(reversed(back)))
        n = len(points)
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new((front[i], back[i], back[j], front[j]))
        return front + back

    def loft(self, rings, tip=None):
        """Joins rings of points (same count each) with quads. Caps the first ring, and the last
        ring too unless `tip` is given, in which case the last ring closes to that point."""
        vrings = [[self.bm.verts.new(Vector(p)) for p in ring] for ring in rings]
        n = len(rings[0])
        for a, b in zip(vrings, vrings[1:]):
            for i in range(n):
                j = (i + 1) % n
                self.bm.faces.new((a[i], a[j], b[j], b[i]))
        self.bm.faces.new(list(reversed(vrings[0])))
        out = [v for ring in vrings for v in ring]
        if tip is None:
            self.bm.faces.new(vrings[-1])
        else:
            t = self.bm.verts.new(Vector(tip))
            last = vrings[-1]
            for i in range(n):
                self.bm.faces.new((last[i], last[(i + 1) % n], t))
            out.append(t)
        return out

    def jitter(self, verts, amount, rng):
        """Push vertices around a little so nothing looks machine-perfect."""
        for v in verts:
            v.co += Vector((rng.uniform(-amount, amount), rng.uniform(-amount, amount), rng.uniform(-amount, amount)))

    def build(self):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        bmesh.ops.dissolve_degenerate(self.bm, dist=1e-5, edges=self.bm.edges)
        big = [f for f in self.bm.faces if len(f.verts) > 4]
        if big:
            bmesh.ops.triangulate(self.bm, faces=big)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for poly in mesh.polygons:
            poly.use_smooth = False  # flat shaded facets: the low-poly look
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        if self.mods or self.cutters:
            self._apply_mods(obj)
        return obj

    def _apply_mods(self, obj):
        cutter_objs = []
        for cutter in self.cutters:
            c = cutter.build()
            c.hide_render = True
            cutter_objs.append(c)
            m = obj.modifiers.new("cut", "BOOLEAN")
            m.operation = "DIFFERENCE"
            m.solver = "EXACT"
            m.object = c
        for mod in self.mods:
            if mod[0] == "organic":
                _, subdiv, strength, scale, decimate, kind = mod
                if subdiv > 0:
                    s = obj.modifiers.new("sub", "SUBSURF")
                    s.levels = subdiv
                    s.render_levels = subdiv
                tex = bpy.data.textures.new(f"{self.name}_noise", type=kind)
                tex.noise_scale = scale
                d = obj.modifiers.new("disp", "DISPLACE")
                d.texture = tex
                d.strength = strength
                d.mid_level = 0.5
                d.texture_coords = "GLOBAL"
                if decimate < 1:
                    dec = obj.modifiers.new("dec", "DECIMATE")
                    dec.ratio = decimate
            elif mod[0] == "bevel":
                _, width, segments, angle = mod
                b = obj.modifiers.new("bev", "BEVEL")
                b.width = width
                b.segments = segments
                b.limit_method = "ANGLE"
                b.angle_limit = math.radians(angle)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        evaluated = obj.evaluated_get(depsgraph)
        new_mesh = bpy.data.meshes.new_from_object(evaluated)
        old = obj.data
        obj.modifiers.clear()
        obj.data = new_mesh
        bpy.data.meshes.remove(old)
        for poly in obj.data.polygons:
            poly.use_smooth = False
        for c in cutter_objs:
            bpy.data.objects.remove(c, do_unlink=True)


def euler(rot):
    rx, ry, rz = (math.radians(a) for a in rot)
    return (Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X"))


def bounds(obj):
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def export(model_name, pieces, path):
    """Builds the pieces, exports them as one FBX, and returns the manifest entry for the game."""
    objects, kept = [], []
    for p in pieces:
        obj = p.build()
        if len(obj.data.vertices) == 0:  # nothing ended up in this piece
            bpy.data.objects.remove(obj, do_unlink=True)
            continue
        objects.append(obj)
        kept.append(p)
    pieces = kept
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        object_types={"MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )
    entry = {"pieces": []}
    for piece, obj in zip(pieces, objects):
        lo, hi = bounds(obj)
        size = hi - lo
        centre = (lo + hi) / 2
        entry["pieces"].append(
            {
                "name": piece.name,
                "material": piece.material,
                "color": list(piece.color),
                "collide": piece.collide,
                "variant": piece.variant,
                "light": piece.light,
                # Roblox axes: size is always positive, so swap rather than negate
                "size": [round(size.x, 4), round(size.z, 4), round(size.y, 4)],
                "offset": to_roblox(centre),
                "tris": sum(len(p.vertices) - 2 for p in obj.data.polygons),
            }
        )
        if piece.transparency:
            entry["pieces"][-1]["transparency"] = piece.transparency
        if piece.bone:
            entry["pieces"][-1]["bone"] = piece.bone
            entry["pieces"][-1]["ref"] = [round(v, 4) for v in piece.ref]
    return entry


def rng_for(name, seed=0):
    return random.Random(f"{name}:{seed}")
