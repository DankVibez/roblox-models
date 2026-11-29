"""Shared helpers for every Glaze Creations model script (AGENTS.md > Models).

A model script builds one *batch* of models (for example all the level 1-10 enemies), then calls `save_batch`,
which writes:

  art/<Kind>/<Batch>.blend     the source, for humans to open and check
  art/<Kind>/<Batch>.fbx       what gets imported into Studio (Home > Import 3D)
  src/server/Modules/AssetManifests/<Batch>.luau
                               what each mesh is: its model, colour, Roblox material, the bone it moves with, the rig
                               joints. src/server/Modules/AssetSetup.luau reads it in Studio and turns the imported
                               meshes into ReplicatedStorage.Assets templates (rigs, weapon handles, props).

Run a script with:
  blender --background --factory-startup --python tools/blender/<script>.py -- [--preview <folder>] [--only A,B]

Conventions (keep to these, the Studio side depends on them):
  * 1 Blender unit = 1 stud. A player is about 5.5 studs tall.
  * Models stand on the ground at z = 0 and face +Y (Blender's "back" view looks at their face). Their right hand
    side is +X. In Roblox this becomes: facing -Z, up +Y, right +X.
  * Weapons: the grip (where the hand holds) is at the origin, the blade or head points up +Z, the edge (width)
    runs along X and the flat (thickness) along Y.
  * Every mesh belongs to a model and, for rigged models, to a bone. A bone is a pivot point that rotates the
    meshes attached to it (and its child bones). Bone names per rig are listed in RIGS below; the client's
    creature animator (src/client/Modules/CreatureAnimator.luau) only animates those names.
  * Colours are 0-255 RGB. Materials are Roblox material names (SmoothPlastic, Metal, Neon, Wood, Fabric, Slate,
    Glass, ForceField, Leather, Ice, Granite, Marble, Rock, Concrete, Foil, CorrodedMetal, Sand, Pebble, Plastic).
    Neon parts glow in Roblox; use them for eyes, runes, crystals and magic.
"""

import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MANIFEST_DIR = os.path.join(ROOT, "src", "server", "Modules", "AssetManifests")

ROBLOX_MATERIALS = {
    "SmoothPlastic", "Plastic", "Neon", "Metal", "Wood", "WoodPlanks", "Slate", "Granite", "Rock", "Fabric",
    "Glass", "ForceField", "Marble", "Concrete", "Ice", "Leather", "Foil", "DiamondPlate", "Cobblestone", "Sand",
    "Ground", "Grass", "Pebble", "CorrodedMetal", "Brick", "Basalt", "Cardboard", "Carpet", "Rubber", "Plaster",
    "Limestone", "Pavement", "CeramicTiles", "ClayRoofTiles", "RoofShingles", "Snow", "Salt", "Sandstone", "Mud",
    "Crackedlava", "LeafyGrass", "Glacier",
}

# Bones each rig may use. The first one is the root (it hangs off the HumanoidRootPart). Any bone can be left out
# except the root. Parents are fixed: a script only says where each pivot is.
RIGS = {
    # Two legs. Hips is the pelvis; Torso is the chest above the waist pivot.
    "Biped": {
        "Hips": None, "Torso": "Hips", "Head": "Torso", "Jaw": "Head",
        "LeftArm": "Torso", "LeftForearm": "LeftArm", "RightArm": "Torso", "RightForearm": "RightArm",
        "LeftLeg": "Hips", "LeftShin": "LeftLeg", "RightLeg": "Hips", "RightShin": "RightLeg",
        "Tail": "Hips", "LeftWing": "Torso", "RightWing": "Torso", "Cape": "Torso",
    },
    # Four legs. Legs pivot at the shoulder or hip; *Lower bones are the optional knee segments.
    "Quadruped": {
        "Body": None, "Head": "Body", "Jaw": "Head",
        "FrontLeftLeg": "Body", "FrontLeftLower": "FrontLeftLeg", "FrontRightLeg": "Body",
        "FrontRightLower": "FrontRightLeg", "BackLeftLeg": "Body", "BackLeftLower": "BackLeftLeg",
        "BackRightLeg": "Body", "BackRightLower": "BackRightLeg",
        "Tail": "Body", "Tail2": "Tail", "LeftWing": "Body", "RightWing": "Body",
    },
    # One bouncing blob (eyes, crowns and so on all sit on Body).
    "Slime": {"Body": None},
    # Eight legs, 1 is the front pair.
    "Spider": {
        "Body": None, "Abdomen": "Body", "Fangs": "Body",
        "Leg1L": "Body", "Leg2L": "Body", "Leg3L": "Body", "Leg4L": "Body",
        "Leg1R": "Body", "Leg2R": "Body", "Leg3R": "Body", "Leg4R": "Body",
    },
    # Claws and six walking legs.
    "Crab": {
        "Body": None, "LeftClaw": "Body", "LeftPincer": "LeftClaw", "RightClaw": "Body", "RightPincer": "RightClaw",
        "Leg1L": "Body", "Leg2L": "Body", "Leg3L": "Body", "Leg1R": "Body", "Leg2R": "Body", "Leg3R": "Body",
        "Eyes": "Body",
    },
    # Hovers above the ground (spirits, wisps, floating casters).
    "Floater": {
        "Body": None, "Head": "Body", "LeftArm": "Body", "LeftForearm": "LeftArm", "RightArm": "Body",
        "RightForearm": "RightArm", "Tail": "Body", "LeftWing": "Body", "RightWing": "Body", "Cape": "Body",
    },
    # Doesn't walk: training dummies and other things that only wobble when hit.
    "Post": {"Body": None},
}

KIND_FOLDERS = {
    "Enemy": "Enemies", "Weapon": "Weapons", "Prop": "Props", "Npc": "Npcs", "Building": "Buildings", "Decor": "Decor",
}
# Kinds only used while building the map in Studio: their templates live in ServerStorage.Assets, so players never
# download them (the placed copies in Workspace are what they see).
SERVER_KINDS = {"Building", "Decor"}
COLLIDER_SHAPES = {"Box", "Wedge"}

args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def arg_value(flag, default=None):
    if flag in args:
        i = args.index(flag)
        if i + 1 < len(args):
            return args[i + 1]
    return default


PREVIEW_DIR = arg_value("--preview")
ONLY = set(arg_value("--only").split(",")) if arg_value("--only") else None


def wanted(name):
    """True if the --only filter (if any) includes this model."""
    return ONLY is None or name in ONLY


# --------------------------------------------------------------------------------------------------------------------
# Colours


def rgb(value):
    """'#aabbcc', (r, g, b) in 0-255, or a named colour from PALETTE -> (r, g, b) in 0-255."""
    if isinstance(value, str):
        if value in PALETTE:
            return PALETTE[value]
        value = value.lstrip("#")
        return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))
    return tuple(int(round(c)) for c in value)


def shade(color, factor):
    """Lighter (factor > 1) or darker (< 1) version of a colour."""
    r, g, b = rgb(color)
    if factor >= 1:
        t = factor - 1
        return (r + (255 - r) * t, g + (255 - g) * t, b + (255 - b) * t)
    return (r * factor, g * factor, b * factor)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# A shared palette so every model sits in the same world. Saturated but not neon, like the UI (T-127).
PALETTE = {
    "Steel": (184, 192, 206), "DarkSteel": (96, 102, 118), "Iron": (128, 132, 142), "Gold": (236, 182, 58),
    "Bronze": (196, 128, 66), "Silver": (214, 220, 232), "Copper": (190, 110, 72), "Obsidian": (40, 34, 52),
    "Wood": (124, 84, 52), "DarkWood": (82, 54, 36), "LightWood": (182, 140, 92), "Leather": (120, 76, 46),
    "DarkLeather": (70, 44, 30), "Cloth": (150, 130, 104), "Bone": (232, 222, 196), "Horn": (196, 180, 150),
    "Stone": (132, 130, 128), "DarkStone": (84, 82, 86), "Moss": (96, 140, 70), "Grass": (106, 170, 76),
    "Skin": (236, 188, 150), "GoblinSkin": (122, 178, 84), "Blood": (170, 30, 40), "Tongue": (210, 90, 110),
    "Teeth": (246, 240, 220), "Eye": (255, 255, 255), "Pupil": (24, 20, 28), "Black": (24, 22, 30),
    "Fire": (255, 120, 40), "Ember": (255, 72, 30), "Ice": (130, 220, 255), "Frost": (200, 240, 255),
    "Lightning": (255, 236, 90), "Arcane": (170, 110, 255), "Holy": (255, 240, 170), "Shadow": (90, 40, 140),
    "Poison": (130, 230, 70), "Water": (70, 160, 230), "Wind": (170, 240, 210), "Earth": (150, 110, 70),
    "Ruby": (230, 40, 70), "Sapphire": (50, 110, 240), "Emerald": (40, 200, 110), "Amethyst": (170, 80, 230),
    "Topaz": (255, 190, 50), "Pearl": (240, 236, 228),
}


# --------------------------------------------------------------------------------------------------------------------
# Small maths helpers


def V(x=0.0, y=0.0, z=0.0):
    if isinstance(x, (tuple, list, Vector)):
        return Vector(x)
    return Vector((x, y, z))


def rot(x=0.0, y=0.0, z=0.0):
    """Rotation matrix (4x4) from Euler angles in degrees, applied X then Y then Z."""
    return (
        Matrix.Rotation(math.radians(z), 4, "Z")
        @ Matrix.Rotation(math.radians(y), 4, "Y")
        @ Matrix.Rotation(math.radians(x), 4, "X")
    )


def aim(direction, roll=0.0):
    """Rotation matrix (4x4) that turns local +Z to point along `direction` (then rolls about it, degrees)."""
    d = V(direction).normalized()
    q = Vector((0, 0, 1)).rotation_difference(d)
    return q.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(roll), 4, "Z")


def place(at=(0, 0, 0), r=None, s=None):
    """Translation @ rotation @ scale. r: (x, y, z) degrees or a Matrix. s: number or (x, y, z)."""
    m = Matrix.Translation(V(at))
    if r is not None:
        m = m @ (r if isinstance(r, Matrix) else rot(*r))
    if s is not None:
        if isinstance(s, (int, float)):
            s = (s, s, s)
        m = m @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
    return m


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# --------------------------------------------------------------------------------------------------------------------
# Geometry: each Part collects shapes into one bmesh. All shape functions take world-space positions.


class Part:
    """One mesh = one MeshPart in Roblox, with one colour and one material.

    Build it by calling shape methods (box, ball, limb, lathe, loft, blade, ...). Every method returns the list of
    new BMVerts, so you can tweak them (see `jitter`, `move`).
    """

    def __init__(self, model, name, bone, color, material="SmoothPlastic", smooth=True, subdiv=0, sharp=None,
                 transparency=0.0, reflectance=0.0, collide=False, glow=None):
        assert material in ROBLOX_MATERIALS, f"{name}: unknown Roblox material {material}"
        self.model = model
        self.name = name
        self.bone = bone
        self.color = rgb(color)
        self.material = material
        self.smooth = smooth
        self.subdiv = subdiv
        self.sharp = sharp  # degrees: edges sharper than this stay hard even when smooth
        self.transparency = transparency
        self.reflectance = reflectance
        self.collide = collide
        self.glow = glow  # {"range": studs, "brightness": n} adds a PointLight in Studio (Neon parts)
        self.bm = bmesh.new()
        self.object = None

    # -- primitives ---------------------------------------------------------------------------------------------

    def _track(self, fn):
        """Runs fn (which builds into self.bm) in a scratch bmesh, copies the result into the Part and returns the
        new vertices. Comparing against the vertices from before doesn't work: some bmesh ops (subdivided
        icospheres, subdivide_edges) make every existing vertex look new."""
        main = self.bm
        scratch = bmesh.new()
        self.bm = scratch
        try:
            fn()
        finally:
            self.bm = main
        copies = {}
        for v in scratch.verts:
            copies[v] = main.verts.new(v.co)
        for f in scratch.faces:
            try:
                main.faces.new([copies[v] for v in f.verts])
            except ValueError:
                pass
        for e in scratch.edges:
            if not e.link_faces:
                try:
                    main.edges.new([copies[e.verts[0]], copies[e.verts[1]]])
                except ValueError:
                    pass
        new = list(copies.values())
        scratch.free()
        return new

    def box(self, size, at=(0, 0, 0), r=None, bevel=0.0, segments=2):
        """A box of `size` (x, y, z) centred on `at`. bevel rounds the edges (studs)."""
        size = V(size)
        m = place(at, r) @ Matrix.Diagonal((size.x, size.y, size.z, 1.0))

        def make():
            res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
            if bevel > 0:
                edges = list({e for v in res["verts"] for e in v.link_edges})
                bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=segments,
                                affect="EDGES", profile=0.5, clamp_overlap=True)

        return self._track(make)

    def ball(self, radius, at=(0, 0, 0), r=None, segments=16, rings=10):
        """A sphere, or an ellipsoid if radius is (x, y, z)."""
        if isinstance(radius, (int, float)):
            radius = (radius, radius, radius)
        m = place(at, r, radius)
        return self._track(lambda: bmesh.ops.create_uvsphere(self.bm, u_segments=segments, v_segments=rings,
                                                             radius=1.0, matrix=m))

    def ico(self, radius, at=(0, 0, 0), r=None, subdivisions=1):
        """A low-poly faceted sphere (rocks, gems). radius may be (x, y, z)."""
        if isinstance(radius, (int, float)):
            radius = (radius, radius, radius)
        m = place(at, r, radius)
        return self._track(lambda: bmesh.ops.create_icosphere(self.bm, subdivisions=subdivisions, radius=1.0,
                                                              matrix=m))

    def cylinder(self, r1, r2, a, b, segments=12, caps=True, roll=0.0):
        """A tapered cylinder (cone when r2 = 0) from point a to point b."""
        a, b = V(a), V(b)
        length = (b - a).length
        m = Matrix.Translation((a + b) / 2) @ aim(b - a, roll)
        return self._track(lambda: bmesh.ops.create_cone(self.bm, cap_ends=caps, cap_tris=False, segments=segments,
                                                         radius1=r1, radius2=r2, depth=length, matrix=m))

    def limb(self, a, b, r1, r2=None, segments=12):
        """A rounded limb from a to b: a tapered tube with ball ends (arms, legs, fingers, tails)."""
        r2 = r1 if r2 is None else r2
        verts = self.cylinder(r1, r2, a, b, segments=segments, caps=False)
        verts += self.ball(r1, a, segments=segments, rings=max(6, segments // 2))
        verts += self.ball(r2, b, segments=segments, rings=max(6, segments // 2))
        return verts

    def lathe(self, profile, a=(0, 0, 0), b=None, segments=16, roll=0.0, scale=(1, 1)):
        """Spins a profile around an axis. profile: [(radius, t), ...] with t from 0 (at a) to 1 (at b). With b
        None, t is height in studs straight up from a. scale squashes the cross-section (x, y)."""
        a = V(a)
        if b is None:
            top = max(t for _, t in profile)
            b, profile = a + V(0, 0, top), [(rr, t / top if top else 0) for rr, t in profile]
        b = V(b)
        axis = b - a
        m = Matrix.Translation(a) @ aim(axis, roll)
        length = axis.length
        rings = []
        for radius, t in profile:
            ring = []
            for i in range(segments):
                ang = 2 * math.pi * i / segments
                p = m @ V(math.cos(ang) * radius * scale[0], math.sin(ang) * radius * scale[1], t * length)
                ring.append(p)
            rings.append(ring)
        return self.loft(rings)

    def loft(self, rings, cap_start=True, cap_end=True):
        """Joins rings of points (each a list of the same length, going round the same way) into a closed tube.
        A ring whose points all coincide makes a pointed end."""

        def make():
            vrings = [[self.bm.verts.new(V(p)) for p in ring] for ring in rings]
            n = len(rings[0])
            for r0, r1 in zip(vrings, vrings[1:]):
                for i in range(n):
                    j = (i + 1) % n
                    quad = [r0[i], r0[j], r1[j], r1[i]]
                    if len({id(v) for v in quad}) == 4:
                        try:
                            self.bm.faces.new(quad)
                        except ValueError:
                            pass
            if cap_start and len(vrings[0]) > 2:
                try:
                    self.bm.faces.new(list(reversed(vrings[0])))
                except ValueError:
                    pass
            if cap_end and len(vrings[-1]) > 2:
                try:
                    self.bm.faces.new(vrings[-1])
                except ValueError:
                    pass

        verts = self._track(make)
        bmesh.ops.remove_doubles(self.bm, verts=verts, dist=1e-4)
        return [v for v in verts if v.is_valid]

    def tube(self, points, radii, segments=10, profile=None, up=(0, 0, 1)):
        """Sweeps a circle (or `profile`, a list of (x, y) points) along a path. radii: one number or one per point
        (0 = pointed). Use for tails, horns, tentacles, shafts, cloth edges."""
        pts = [V(p) for p in points]
        if isinstance(radii, (int, float)):
            radii = [radii] * len(pts)
        if profile is None:
            profile = [(math.cos(2 * math.pi * i / segments), math.sin(2 * math.pi * i / segments))
                       for i in range(segments)]
        rings = []
        prev_side = None
        for i, p in enumerate(pts):
            if i == 0:
                tangent = pts[1] - pts[0]
            elif i == len(pts) - 1:
                tangent = pts[-1] - pts[-2]
            else:
                tangent = pts[i + 1] - pts[i - 1]
            tangent.normalize()
            side = tangent.cross(V(up)) if prev_side is None else prev_side - tangent * prev_side.dot(tangent)
            if side.length < 1e-5:
                side = tangent.cross(V(1, 0, 0))
            side.normalize()
            prev_side = side
            normal = side.cross(tangent).normalized()
            rings.append([p + (side * x + normal * y) * radii[i] for x, y in profile])
        return self.loft(rings)

    def horn(self, base, direction, length, radius, curve=(0, 0, 0), segments=10, steps=8, twist=0.0):
        """A tapering horn, claw, spike or tooth. curve bends the tip (studs of sideways offset at the tip)."""
        base, d = V(base), V(direction).normalized()
        pts, radii = [], []
        for i in range(steps + 1):
            t = i / steps
            bend = V(curve) * (t * t)
            pts.append(base + d * length * t + bend)
            radii.append(radius * (1 - t) ** 0.9 + 0.001)
        radii[-1] = 0.0
        return self.tube(pts, radii, segments=segments)

    def blade(self, stations, thickness=0.12, edge=0.35, at=(0, 0, 0), r=None, single_edge=False, spine=None):
        """A blade along +Z with its width along X and thickness along Y.

        stations: [(z, half_width), ...] from the guard to the tip, or (z, left, right, x_offset) for uneven or
        curved blades. thickness is the full thickness at the middle. edge (0..1) is how much of each half width is
        the bevelled cutting edge. single_edge keeps the back (left, -X side) thick, like a katana. spine: optional
        [(z, thickness)] to vary the thickness along the length.
        """
        m = place(at, r)
        rings = []
        for st in stations:
            if len(st) == 2:
                z, w = st
                left, right, xo = w, w, 0.0
            else:
                z, left, right, xo = st
            t = thickness
            if spine:
                # Past either end of the spine list, keep the end thickness (a tip a hair beyond the last entry
                # must not jump back to the full thickness).
                if z <= spine[0][0]:
                    t = spine[0][1]
                elif z >= spine[-1][0]:
                    t = spine[-1][1]
                for (z0, t0), (z1, t1) in zip(spine, spine[1:]):
                    if z0 <= z <= z1:
                        t = lerp(t0, t1, (z - z0) / max(z1 - z0, 1e-6))
            ht = t / 2
            if single_edge:
                ring = [
                    (xo - left, ht * 0.8), (xo + right * (1 - edge), ht), (xo + right, 0.0),
                    (xo + right * (1 - edge), -ht), (xo - left, -ht * 0.8), (xo - left - ht * 0.3, 0.0),
                ]
            else:
                ring = [
                    (xo - left, 0.0), (xo - left * (1 - edge), ht), (xo + right * (1 - edge), ht),
                    (xo + right, 0.0), (xo + right * (1 - edge), -ht), (xo - left * (1 - edge), -ht),
                ]
            rings.append([m @ V(x, -y, z) for x, y in ring])
        return self.loft(rings)

    def plate(self, outline, thickness, at=(0, 0, 0), r=None, bevel=0.0):
        """A flat shape: outline is [(x, z), ...] in the XZ plane, extruded thickness along Y (guards, ears, wings,
        fins, leaves, armour plates). Convex outlines work best."""
        m = place(at, r)

        def make():
            front = [self.bm.verts.new(m @ V(x, -thickness / 2, z)) for x, z in outline]
            back = [self.bm.verts.new(m @ V(x, thickness / 2, z)) for x, z in outline]
            n = len(outline)
            caps = []
            try:
                caps.append(self.bm.faces.new(front))
                caps.append(self.bm.faces.new(list(reversed(back))))
            except ValueError:
                pass
            # Concave outlines would stay one n-gon that the importer can fold the wrong way: ear-clip them.
            if caps and n > 4:
                # Ear-clipping needs the face normals, or concave outlines come out as overlapping triangles.
                self.bm.normal_update()
                bmesh.ops.triangulate(self.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")
            for i in range(n):
                j = (i + 1) % n
                try:
                    self.bm.faces.new([front[j], front[i], back[i], back[j]])
                except ValueError:
                    pass
            bmesh.ops.recalc_face_normals(self.bm, faces=list({f for v in front + back for f in v.link_faces}))
            if bevel > 0:
                edges = list({e for v in front + back for e in v.link_edges})
                bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)

        return self._track(make)

    def torus(self, major, minor, at=(0, 0, 0), r=None, segments=20, sides=8):
        """A ring (bracelets, halos, rope bands, guards)."""
        m = place(at, r)
        rings = []
        for i in range(segments + 1):
            a = 2 * math.pi * i / segments
            c = V(math.cos(a) * major, math.sin(a) * major, 0)
            out = V(math.cos(a), math.sin(a), 0)
            rings.append([m @ (c + out * math.cos(2 * math.pi * k / sides) * minor
                               + V(0, 0, 1) * math.sin(2 * math.pi * k / sides) * minor) for k in range(sides)])
        return self.loft(rings, cap_start=False, cap_end=False)

    def gem(self, radius, at=(0, 0, 0), r=None, facets=8, height=1.3):
        """A cut gemstone (two cones point to point)."""
        m = place(at, r)

        def make():
            top = self.bm.verts.new(m @ V(0, 0, radius * height))
            bottom = self.bm.verts.new(m @ V(0, 0, -radius * height))
            ring = [self.bm.verts.new(m @ V(math.cos(2 * math.pi * i / facets) * radius,
                                            math.sin(2 * math.pi * i / facets) * radius, 0)) for i in range(facets)]
            for i in range(facets):
                j = (i + 1) % facets
                self.bm.faces.new([ring[i], ring[j], top])
                self.bm.faces.new([ring[j], ring[i], bottom])

        return self._track(make)

    # -- edits --------------------------------------------------------------------------------------------------

    def mirror(self, verts=None, axis=0):
        """Copies shapes to the other side (default: everything so far, across X = 0)."""
        src = verts if verts is not None else list(self.bm.verts)
        faces = list({f for v in src for f in v.link_faces if all(w in set(src) for w in f.verts)})
        res = bmesh.ops.duplicate(self.bm, geom=faces)
        new_verts = [e for e in res["geom"] if isinstance(e, bmesh.types.BMVert)]
        scale = [1, 1, 1]
        scale[axis] = -1
        bmesh.ops.scale(self.bm, vec=scale, verts=new_verts)
        new_faces = [e for e in res["geom"] if isinstance(e, bmesh.types.BMFace)]
        bmesh.ops.reverse_faces(self.bm, faces=new_faces)
        return new_verts

    def jitter(self, verts, amount, seed=1):
        rng = random.Random(seed)
        for v in verts:
            v.co += V(rng.uniform(-amount, amount), rng.uniform(-amount, amount), rng.uniform(-amount, amount))
        return verts

    def move(self, verts, offset):
        for v in verts:
            v.co += V(offset)
        return verts

    def transform(self, verts, matrix):
        bmesh.ops.transform(self.bm, matrix=matrix, verts=verts)
        return verts

    def bend(self, verts, fn):
        """Moves each vertex by fn(co) -> offset Vector. Handy for curving or bulging a finished shape."""
        for v in verts:
            v.co += V(fn(v.co.copy()))
        return verts


class Model:
    """One Roblox model: a list of Parts plus (for rigged models) bone pivots.

    kind: "Enemy", "Weapon", "Prop", "Npc", "Building" or "Decor". rig: a key of RIGS (enemies and NPCs) or None.
    hip: for rigged models, how high the HumanoidRootPart floats (Humanoid.HipHeight): usually leg length.
    """

    def __init__(self, name, kind, rig=None, hip=None, root_size=None, meta=None):
        assert kind in KIND_FOLDERS, kind
        if rig is not None:
            assert rig in RIGS, f"{name}: unknown rig {rig}"
        self.name = name
        self.kind = kind
        self.rig = rig
        self.hip = hip
        self.root_size = root_size
        self.meta = dict(meta or {})
        self.parts = []
        self.bones = {}
        self.origin = V()
        self.recolors = {}
        self.colliders = []
        self.spots = {}

    def bone(self, name, pivot):
        """Says where a bone's pivot is (its parent comes from RIGS)."""
        assert self.rig, f"{self.name}: bones need a rig"
        assert name in RIGS[self.rig], f"{self.name}: {name} isn't a {self.rig} bone ({', '.join(RIGS[self.rig])})"
        self.bones[name] = V(pivot)
        return name

    def part(self, name, color, material="SmoothPlastic", bone=None, **kw):
        if self.rig:
            bone = bone or next(iter(RIGS[self.rig]))
            assert bone in RIGS[self.rig], f"{self.name}.{name}: {bone} isn't a {self.rig} bone"
        p = Part(self, name, bone, color, material, **kw)
        self.parts.append(p)
        return p

    def collider(self, size, at, r=None, shape="Box"):
        """An invisible collision block (Studio makes a Part for it, so it costs no upload). Buildings and decor
        don't collide with their meshes, only with these: cover walls, floors, roofs, counters and anything a player
        should bump into, and leave door openings clear. shape "Wedge" is a ramp for roofs: full height on its -Y
        side, sloping down to nothing on its +Y side (rotate it with r for other directions)."""
        assert shape in COLLIDER_SHAPES, shape
        matrix = place(at, r)
        self.colliders.append({"shape": shape, "size": V(size), "matrix": matrix})

    def spot(self, name, at, facing=0.0):
        """A named point (Studio makes an Attachment called `name` on the model's Pivot part): where a shopkeeper
        stands behind the counter ("Shopkeeper"), where a shop's counter is ("Counter"), a throne, a forge. facing is
        the way it looks, in degrees about Z (0 = +Y, the building's front)."""
        self.spots[name] = (V(at), facing)

    def recolor(self, new_name, colors, meta=None):
        """A copy of this model with some parts recoloured ({part name: colour}), made in Studio without uploading
        more meshes. Use it for colour variants (slimes, elemental golems)."""
        self.recolors[new_name] = {"colors": {k: rgb(c) for k, c in colors.items()}, "meta": dict(meta or {})}


# --------------------------------------------------------------------------------------------------------------------
# Turning Parts into Blender objects


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "NONE"
    return scene


def _material(color, material, transparency):
    key = f"{material}_{color[0]}_{color[1]}_{color[2]}_{int(transparency * 100)}"
    mat = bpy.data.materials.get(key)
    if mat:
        return mat
    mat = bpy.data.materials.new(key)
    c = (color[0] / 255, color[1] / 255, color[2] / 255)
    lin = tuple(x ** 2.2 for x in c)
    mat.diffuse_color = (*lin, 1 - transparency)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*lin, 1)
        bsdf.inputs["Roughness"].default_value = 0.35 if material in ("Metal", "Foil", "Glass", "Ice") else 0.8
        bsdf.inputs["Metallic"].default_value = 0.8 if material in ("Metal", "Foil") else 0.0
        if material == "Neon":
            bsdf.inputs["Emission Color"].default_value = (*lin, 1)
            bsdf.inputs["Emission Strength"].default_value = 3.0
        if transparency > 0:
            bsdf.inputs["Alpha"].default_value = 1 - transparency
    mat["roblox_material"] = material
    return mat


def _finish_part(part, collection):
    bm = part.bm
    if len(bm.verts) == 0:
        raise ValueError(f"{part.model.name}.{part.name} has no geometry")
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=list(bm.edges))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = bool(part.smooth)
    if part.smooth and part.sharp is not None:
        limit = math.radians(part.sharp)
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > limit:
                e.smooth = False
    name = f"{part.model.name}__{part.name}"
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    mesh.materials.append(_material(part.color, part.material, part.transparency))
    if part.subdiv:
        mod = obj.modifiers.new("Subdivision", "SUBSURF")
        mod.levels = part.subdiv
        mod.render_levels = part.subdiv
        depsgraph = bpy.context.evaluated_depsgraph_get()
        baked = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
        obj.modifiers.clear()
        old = obj.data
        obj.data = baked
        baked.name = name
        bpy.data.meshes.remove(old)
        if not part.smooth:
            for poly in baked.polygons:
                poly.use_smooth = False
    part.object = obj
    return obj


def build(model):
    """Makes the Blender objects for a model (each model gets its own collection)."""
    collection = bpy.data.collections.new(model.name)
    bpy.context.scene.collection.children.link(collection)
    names = set()
    for part in model.parts:
        assert part.name not in names, f"{model.name}: two parts called {part.name}"
        names.add(part.name)
        _finish_part(part, collection)
    if model.rig:
        root = next(iter(RIGS[model.rig]))
        assert root in model.bones, f"{model.name}: needs the root bone {root}"
        for part in model.parts:
            assert part.bone in model.bones, f"{model.name}.{part.name}: bone {part.bone} has no pivot"
        for bone in model.bones:
            parent = RIGS[model.rig][bone]
            assert parent is None or parent in model.bones, f"{model.name}: {bone} needs its parent {parent}"
            empty = bpy.data.objects.new(f"{model.name}__bone_{bone}", None)
            empty.empty_display_type = "SPHERE"
            empty.empty_display_size = 0.15
            empty.location = model.bones[bone]
            collection.objects.link(empty)
    for i, col in enumerate(model.colliders):
        # Shown as wire boxes in the .blend for checking; never exported.
        empty = bpy.data.objects.new(f"{model.name}__collider{i}", None)
        empty.empty_display_type = "CUBE"
        empty.matrix_world = col["matrix"] @ Matrix.Diagonal((col["size"].x / 2, col["size"].y / 2, col["size"].z / 2, 1))
        collection.objects.link(empty)
    return collection


def _world_bounds(obj):
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    lo = V(min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))
    hi = V(max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))
    return lo, hi


def _model_bounds(model):
    los, his = zip(*[_world_bounds(p.object) for p in model.parts])
    lo = V(min(v.x for v in los), min(v.y for v in los), min(v.z for v in los))
    hi = V(max(v.x for v in his), max(v.y for v in his), max(v.z for v in his))
    return lo, hi


def _centre_origin(obj):
    """Moves the object's origin to the middle of its bounding box (the importer centres meshes there too)."""
    lo, hi = _world_bounds(obj)
    centre = (lo + hi) / 2
    obj.data.transform(Matrix.Translation(-centre))
    obj.location = obj.location + centre


def to_roblox(v):
    """Blender (x, y, z) with +Y forward and +Z up -> Roblox (x, y, z) with -Z forward and +Y up."""
    return (v.x, v.z, -v.y)


def _r(x):
    return round(x, 4)


def _lua(value, indent=1):
    pad = "\t" * indent
    if isinstance(value, dict):
        if not value:
            return "{}"
        items = []
        for k, v in value.items():
            key = k if isinstance(k, str) and k.isidentifier() else f'["{k}"]'
            items.append(f"{pad}{key} = {_lua(v, indent + 1)},")
        return "{\n" + "\n".join(items) + "\n" + "\t" * (indent - 1) + "}"
    if isinstance(value, (list, tuple)):
        if not value:
            return "{}"
        if all(isinstance(x, (int, float)) for x in value):
            return "{ " + ", ".join(_lua(x) for x in value) + " }"
        return "{\n" + "\n".join(f"{pad}{_lua(x, indent + 1)}," for x in value) + "\n" + "\t" * (indent - 1) + "}"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return repr(_r(value))
    if isinstance(value, int):
        return str(value)
    if value is None:
        return "nil"
    return json.dumps(str(value), ensure_ascii=False)


def _manifest_entry(model):
    lo, hi = _model_bounds(model)
    origin = model.origin
    entry = {
        "Kind": model.kind,
        "Folder": KIND_FOLDERS[model.kind],
        "Storage": "ServerStorage" if model.kind in SERVER_KINDS else "ReplicatedStorage",
        "Origin": [_r(c) for c in to_roblox(origin)],
        "Size": [_r(c) for c in to_roblox(hi - lo)],
    }
    if entry["Size"][2] < 0:
        entry["Size"][2] = -entry["Size"][2]
    if model.rig:
        entry["Rig"] = model.rig
        entry["HipHeight"] = _r(model.hip if model.hip is not None else 1.0)
        if model.root_size:
            entry["RootSize"] = [_r(c) for c in model.root_size]
        entry["Bones"] = [
            {"Name": b, "Parent": RIGS[model.rig][b] or "", "Pivot": [_r(c) for c in to_roblox(p)]}
            for b, p in model.bones.items()
        ]
    parts = []
    for p in model.parts:
        plo, phi = _world_bounds(p.object)
        size = phi - plo
        info = {
            "Name": p.name,
            "Mesh": p.object.name,
            "Color": list(p.color),
            "Material": p.material,
            "Center": [_r(c) for c in to_roblox((plo + phi) / 2)],
            "Size": [_r(abs(c)) for c in (size.x, size.z, size.y)],
        }
        if p.bone:
            info["Bone"] = p.bone
        if p.transparency:
            info["Transparency"] = p.transparency
        if p.reflectance:
            info["Reflectance"] = p.reflectance
        if p.collide:
            info["Collide"] = True
        if p.glow:
            info["Glow"] = dict(p.glow)
        parts.append(info)
    entry["Parts"] = parts
    if model.spots:
        entry["Spots"] = {k: {"Position": [_r(c) for c in to_roblox(pos)], "Facing": facing}
                          for k, (pos, facing) in model.spots.items()}
    if model.colliders:
        cols = []
        for col in model.colliders:
            m = col["matrix"]
            rb = m.to_3x3()
            a = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))
            rr = a @ rb @ a.transposed()
            s = col["size"]
            cols.append({
                "Shape": col["shape"],
                "Center": [_r(c) for c in to_roblox(m.translation)],
                "Size": [_r(s.x), _r(s.z), _r(s.y)],
                "Rot": [_r(rr[i][j]) for i in range(3) for j in range(3)],
            })
        entry["Colliders"] = cols
    if model.recolors:
        entry["Recolors"] = {
            name: {"Colors": {k: list(c) for k, c in r["colors"].items()}, **r["meta"]}
            for name, r in model.recolors.items()
        }
    if model.meta:
        entry.update(model.meta)
    return entry


def save_batch(batch, models, kind_dir):
    """Builds every model, lays them out in a row (so the .blend is easy to look through), and writes the .blend,
    the .fbx and the Luau manifest. Returns the output paths."""
    out_dir = os.path.join(ROOT, "art", kind_dir)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(MANIFEST_DIR, exist_ok=True)
    built = [m for m in models if m.parts]
    for m in built:
        build(m)
    # Row layout along X with a gap, so models don't overlap in the file or in Studio.
    x = 0.0
    for m in built:
        lo, hi = _model_bounds(m)
        width = hi.x - lo.x
        shift = V(x - lo.x, 0, 0)
        for p in m.parts:
            p.object.location += shift
        for obj in bpy.data.collections[m.name].objects:
            if obj.type == "EMPTY":
                obj.location += shift
        for col in m.colliders:
            col["matrix"] = Matrix.Translation(shift) @ col["matrix"]
        m.spots = {k: (pos + shift, facing) for k, (pos, facing) in m.spots.items()}
        m.origin = shift.copy()
        m.bones = {b: pv + shift for b, pv in m.bones.items()}
        x += width + 4.0
    bpy.context.view_layer.update()
    for m in built:
        for p in m.parts:
            _centre_origin(p.object)
    bpy.context.view_layer.update()

    manifest = {"Batch": batch, "Models": {m.name: _manifest_entry(m) for m in built}}
    lua_path = os.path.join(MANIFEST_DIR, f"{batch}.luau")
    with open(lua_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("--!strict\n")
        f.write(f"-- Generated by tools/blender for art/{kind_dir}/{batch}.fbx. Don't edit by hand: change the Blender\n")
        f.write("-- script and run it again. AssetSetup.luau reads this in Studio (docs/ARCHITECTURE.md §9).\n")
        f.write("return " + _lua(manifest) + "\n")

    for obj in bpy.context.scene.objects:
        obj.select_set(obj.type == "MESH")
    fbx_path = os.path.join(out_dir, f"{batch}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path, use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True,
        mesh_smooth_type="FACE", axis_forward="-Z", axis_up="Y", apply_unit_scale=True, global_scale=0.01,
        apply_scale_options="FBX_SCALE_NONE", add_leaf_bones=False, bake_anim=False, use_custom_props=False,
    )
    blend_path = os.path.join(out_dir, f"{batch}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    tris = sum(sum(len(poly.vertices) - 2 for poly in p.object.data.polygons) for m in built for p in m.parts)
    print(f"[glazelib] {batch}: {len(built)} models, {sum(len(m.parts) for m in built)} meshes, {tris} triangles")
    for m in built:
        mt = sum(sum(len(poly.vertices) - 2 for poly in p.object.data.polygons) for p in m.parts)
        print(f"[glazelib]   {m.name}: {len(m.parts)} meshes, {mt} triangles")
    if PREVIEW_DIR:
        render_previews(built, PREVIEW_DIR)
    return fbx_path, lua_path, blend_path


# --------------------------------------------------------------------------------------------------------------------
# Previews (Workbench renders) so a script's author can look at what they made.


def _setup_render(size):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.show_object_outline = True
    shading.object_outline_color = (0.05, 0.04, 0.08)
    shading.show_shadows = True
    shading.shadow_intensity = 0.35
    shading.background_type = "VIEWPORT"
    shading.background_color = (0.62, 0.66, 0.72)
    scene.display.shadow_focus = 0.4
    cam_data = bpy.data.cameras.get("PreviewCam") or bpy.data.cameras.new("PreviewCam")
    cam = bpy.data.objects.get("PreviewCam") or bpy.data.objects.new("PreviewCam", cam_data)
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam


def _frame(cam, lo, hi, yaw, pitch, lens=50):
    centre = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 0.5)
    cam.data.lens = lens
    dist = radius / math.tan(math.atan(18 / lens)) * 1.15
    d = V(math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)),
          math.cos(math.radians(yaw)) * math.cos(math.radians(pitch)),
          math.sin(math.radians(pitch)))
    cam.location = centre + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = dist * 4


def render_previews(models, folder, size=640):
    """Writes <folder>/<Model>_front.png and _back.png for each model, plus <folder>/_lineup.png with every model
    next to a 5.5-stud player-sized pillar for scale."""
    os.makedirs(folder, exist_ok=True)
    scene, cam = _setup_render(size)
    every = [p.object for m in models for p in m.parts]
    for m in models:
        mine = {p.object for p in m.parts}
        for obj in every:
            obj.hide_render = obj not in mine
        lo, hi = _model_bounds(m)
        for label, yaw, pitch in (("front", 25, 15), ("back", 205, 22)):
            _frame(cam, lo, hi, yaw, pitch)
            scene.render.filepath = os.path.join(folder, f"{m.name}_{label}.png")
            bpy.ops.render.render(write_still=True)
    for obj in every:
        obj.hide_render = False
    # Line-up with a player-height pillar.
    mesh = bpy.data.meshes.new("ScalePillar")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=place((-3, 0, 2.75), s=(1.2, 0.8, 5.5)))
    bm.to_mesh(mesh)
    bm.free()
    pillar = bpy.data.objects.new("ScalePillar", mesh)
    mesh.materials.append(_material((255, 90, 90), "SmoothPlastic", 0))
    scene.collection.objects.link(pillar)
    los, his = zip(*[_model_bounds(m) for m in models])
    lo = V(min(min(v.x for v in los), -4), min(v.y for v in los), 0)
    hi = V(max(v.x for v in his), max(v.y for v in his), max(max(v.z for v in his), 5.5))
    scene.render.resolution_x = size * 2
    _frame(cam, lo, hi, 20, 12, lens=60)
    scene.render.filepath = os.path.join(folder, "_lineup.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(pillar)
