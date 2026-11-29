"""Village buildings: cottages, farm buildings, the shrine, the inn and the 18 chief houses (AGENTS.md > Models,
tools/blender/README.md > Buildings and decor).

  blender --background --factory-startup --python tools/blender/build_buildings_village.py -- [--preview <folder>] [--only A,B]

Writes art/Buildings/BuildingsVillage.blend, .fbx and src/server/Modules/AssetManifests/BuildingsVillage.luau.

None of these can be entered: doors are shut, windows are dark glass with warm curtains (or shutters), and each one
collides through one body box plus roof wedges. Origin = centre of the footprint at ground level, front door facing +Y.
The Windmill's sails are one Part called "Sails", centred on the hub, so Studio can spin them about the Y axis
(Roblox Z). Chief houses carry a "Chief" spot just outside the front door.
"""

import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G
from glazelib import V
G.reset()

import random  # noqa: E402

import bmesh  # noqa: E402
from mathutils import Matrix  # noqa: E402

TAU = 2 * math.pi

# --------------------------------------------------------------------------------------------------------------------
# Palette and the kinds of Part a building is made of (one Part per colour + material, created on first use)

THATCH = (204, 170, 96)
PLASTER = (238, 228, 206)
TIMBER = (92, 62, 40)
FIELDSTONE = (150, 144, 132)
PLANKS = (156, 112, 72)
MOSS = (110, 150, 80)
DOOR = (130, 70, 45)
DARK_GLASS = (40, 48, 60)
CURTAIN = (200, 120, 70)
SHINGLE = (120, 84, 60)
IRON = (64, 62, 68)
BRONZE = (196, 128, 66)
GLOW = (255, 196, 112)
SLATE_ROOF = (96, 102, 118)
CLAY_ROOF = (156, 86, 60)
MOSSY_ROOF = (104, 98, 70)

HARD = {"smooth": True, "sharp": 35}
SOFT = {"smooth": True, "sharp": 60}
FLAT = {"smooth": False}

KINDS = {
    "found": ("Foundation", G.shade(FIELDSTONE, 0.78), "Slate", HARD),
    "stone": ("StoneWalls", FIELDSTONE, "Cobblestone", HARD),
    "stone2": ("Fieldstones", G.shade(FIELDSTONE, 0.88), "Slate", HARD),
    "quoin": ("Quoins", G.shade(FIELDSTONE, 1.18), "Slate", HARD),
    "plaster": ("Walls", PLASTER, "Plaster", HARD),
    "timber": ("Timber", TIMBER, "Wood", HARD),
    "planks": ("Planks", PLANKS, "WoodPlanks", HARD),
    "boards": ("Boards", G.shade(PLANKS, 0.86), "WoodPlanks", HARD),
    "roof": ("Roof", SHINGLE, "RoofShingles", HARD),
    "roof2": ("RoofSmall", SHINGLE, "RoofShingles", HARD),
    "ridge": ("RoofTrim", G.shade(SHINGLE, 0.66), "Wood", HARD),
    "thatch": ("Thatch", THATCH, "Fabric", SOFT),
    "thatch2": ("ThatchTrim", G.shade(THATCH, 0.78), "Fabric", SOFT),
    "door": ("Door", DOOR, "WoodPlanks", HARD),
    "glass": ("Glass", DARK_GLASS, "Glass", FLAT),
    "curtain": ("Curtains", CURTAIN, "Fabric", HARD),
    "iron": ("Ironwork", IRON, "Metal", HARD),
    "shutter": ("Shutters", (92, 122, 112), "WoodPlanks", HARD),
    "flowers": ("Flowers", (228, 94, 108), "SmoothPlastic", FLAT),
    "flowers2": ("FlowersYellow", (250, 210, 90), "SmoothPlastic", FLAT),
    "leaves": ("Leaves", G.shade(MOSS, 0.88), "Grass", {"smooth": True}),
    "moss": ("Moss", MOSS, "Grass", {"smooth": True}),
    "logs": ("Logs", (116, 82, 54), "Wood", SOFT),
    "logend": ("LogEnds", (208, 172, 118), "Wood", HARD),
    "hay": ("Hay", G.shade(THATCH, 1.08), "Fabric", SOFT),
    "glow": ("LanternGlow", GLOW, "Neon", {"smooth": False, "glow": {"range": 14, "brightness": 1.2}}),
    "bronze": ("Bell", BRONZE, "Metal", HARD),
    "bone": ("Antlers", (232, 222, 196), "SmoothPlastic", {"smooth": True}),
    "cloth": ("Banners", (168, 52, 52), "Fabric", HARD),
    "gold": ("GoldTrim", (226, 178, 70), "Metal", HARD),
    "brick": ("Chimney", (150, 92, 72), "Brick", HARD),
    "pots": ("ChimneyPots", (180, 104, 72), "SmoothPlastic", HARD),
    "paint": ("Paint", (168, 52, 52), "WoodPlanks", HARD),
    "trim": ("PaintTrim", (238, 228, 206), "WoodPlanks", HARD),
    "water": ("Water", (70, 130, 170), "Glass", FLAT),
    "sails": ("Sails", G.shade(PLANKS, 1.15), "WoodPlanks", HARD),
    "cloth2": ("Sacks", (222, 206, 172), "Fabric", SOFT),
    "feathers": ("Hens", (246, 240, 228), "SmoothPlastic", {"smooth": True}),
    "soil": ("Soil", (96, 70, 50), "Ground", FLAT),
}


class VPart(G.Part):
    """A glazelib Part whose bevelled boxes default to one bevel segment: buildings are made of hundreds of blocks
    and beams, and a single chamfer reads just as chunky at a third of the triangles."""

    def box(self, size, at=(0, 0, 0), r=None, bevel=0.0, segments=1):
        return super().box(size, at, r, bevel, segments)


class B:
    """One building: the Model plus its Parts by kind, and a seeded RNG for hand-made wobble."""

    def __init__(self, name, role, seed=1, colors=None, mats=None):
        self.m = G.Model(name, "Building", meta={"Role": role, "Tier": "Village", "Enterable": False})
        self.parts = {}
        self.rng = random.Random(seed)
        self.colors = colors or {}
        self.mats = mats or {}
        self.spill = {}
        self.checked = {}

    def __getitem__(self, key):
        p = self.parts.get(key)
        # A Part that is getting close to the 10k triangle limit is closed off and a second one started (same colour
        # and material), so no mesh goes over.
        if p is not None and len(p.bm.faces) > 2400 and len(p.bm.faces) > self.checked.get(key, 0) + 150:
            self.checked[key] = len(p.bm.faces)
            if sum(len(f.verts) - 2 for f in p.bm.faces) > 8600:
                self.spill[key] = self.spill.get(key, 1) + 1
                self.checked[key] = 0
                p = None
        if p is None:
            name, color, mat, kw = KINDS[key]
            n = self.spill.get(key, 1)
            p = VPart(self.m, name if n == 1 else f"{name}{n}", None, self.colors.get(key, color),
                      self.mats.get(key, mat), **kw)
            self.m.parts.append(p)
            self.parts[key] = p
        return p

    def r(self, a):
        return self.rng.uniform(-a, a)

    def finish(self):
        # Big n-gons (gable caps, sawtooth roof ends) would be folded by the importer: ear-clip them now.
        for p in self.m.parts:
            ngons = [f for f in p.bm.faces if len(f.verts) > 4]
            if ngons:
                bmesh.ops.triangulate(p.bm, faces=ngons, quad_method="BEAUTY", ngon_method="EAR_CLIP")
        return self.m


# --------------------------------------------------------------------------------------------------------------------
# Geometry helpers


def frame_m(z_axis, y_hint):
    """Rotation (4x4) whose local Z runs along z_axis and local Y points as close to y_hint as it can."""
    z = V(z_axis).normalized()
    x = V(y_hint).cross(z)
    if x.length < 1e-6:
        x = V(1, 0, 0).cross(z) if abs(z.x) < 0.9 else V(0, 1, 0).cross(z)
    x.normalize()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed().to_4x4()


def stroke(part, p0, p1, normal, width, depth, bevel=0.0, segments=1):
    """A straight beam from p0 to p1; its depth runs along `normal`, its width across."""
    p0, p1 = V(p0), V(p1)
    return part.box((width, depth, max((p1 - p0).length, 0.01)), (p0 + p1) / 2, r=frame_m(p1 - p0, normal),
                    bevel=bevel, segments=segments)


def merge(part, src):
    """Copies a scratch bmesh into the part (and frees it). Returns the new verts."""
    src.verts.index_update()
    vmap = [part.bm.verts.new(v.co) for v in src.verts]
    for f in src.faces:
        try:
            part.bm.faces.new([vmap[v.index] for v in f.verts])
        except ValueError:
            pass
    src.free()
    return vmap


def _bevel_bm(bm, bevel, segments):
    edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > 0.5]
    bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segments, affect="EDGES", profile=0.5, clamp_overlap=True)


def hexa(part, c, bevel=0.0, segments=1):
    """A six-sided block from 8 corners, indexed i + 2j + 4k (i: the x pair, j: the y pair, k: bottom/top)."""
    c = [V(p) for p in c]

    def avg(pairs):
        return max(sum((c[b] - c[a]).length for a, b in pairs) / len(pairs), 0.02)

    sx = avg(((0, 1), (2, 3), (4, 5), (6, 7)))
    sy = avg(((0, 2), (1, 3), (4, 6), (5, 7)))
    sz = avg(((0, 4), (1, 5), (2, 6), (3, 7)))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if bevel > 0:
        _bevel_bm(bm, bevel, segments)
    for v in bm.verts:
        u, w, h = v.co.x / sx + 0.5, v.co.y / sy + 0.5, v.co.z / sz + 0.5
        v.co = (c[0] * (1 - u) * (1 - w) * (1 - h) + c[1] * u * (1 - w) * (1 - h) + c[2] * (1 - u) * w * (1 - h)
                + c[3] * u * w * (1 - h) + c[4] * (1 - u) * (1 - w) * h + c[5] * u * (1 - w) * h
                + c[6] * (1 - u) * w * h + c[7] * u * w * h)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return merge(part, bm)


def prism(part, outline, w0, w1, fn, cuts=0):
    """Extrudes a 2D outline [(s, t), ...] from w0 to w1; fn(s, t, w) -> world point. Concave outlines are fine
    (B.finish ear-clips the end caps). cuts adds loops along the extrusion (for bending)."""
    ws = [w0 + (w1 - w0) * i / (cuts + 1) for i in range(cuts + 2)]
    return part.loft([[V(fn(s, t, w)) for s, t in outline] for w in ws])


def rrect(hx, hy, z, r=0.0, nc=2, M=None, mx=0, my=0):
    """Points round a rectangle (half sizes hx, hy) with rounded corners, counter-clockwise, at height z. mx / my add
    points along the x / y edges (so the ring can be bent later)."""
    hx, hy = max(hx, 0.0), max(hy, 0.0)
    r = max(0.0, min(r, hx, hy))
    corners = ((1, 1), (-1, 1), (-1, -1), (1, -1))
    pts = []
    for q, (sx, sy) in enumerate(corners):
        cx, cy = sx * (hx - r), sy * (hy - r)
        for i in range(nc + 1):
            a = math.radians(q * 90 + 90 * i / nc)
            pts.append(V(cx + math.cos(a) * r, cy + math.sin(a) * r, z))
        nq = (q + 1) % 4
        a = math.radians(nq * 90)
        nx = corners[nq][0] * (hx - r) + math.cos(a) * r
        ny = corners[nq][1] * (hy - r) + math.sin(a) * r
        end = pts[-1]
        k = mx if q % 2 == 0 else my
        for j in range(1, k + 1):
            f = j / (k + 1)
            pts.append(V(end.x + (nx - end.x) * f, end.y + (ny - end.y) * f, z))
    return [M @ p for p in pts] if M is not None else pts


def loc(cx, cy, axis="x", z=0.0):
    """Local frame for roofs: local X runs along the ridge (world X for axis "x", world Y for axis "y")."""
    return Matrix.Translation((cx, cy, z)) @ Matrix.Rotation(math.radians(0 if axis == "x" else 90), 4, "Z")


def mdir(M, d):
    return (M.to_3x3() @ V(d)).normalized()


def blob(part, at, radius, seed=1, flat=0.6, jit=0.12, subdivisions=2):
    """A lumpy ball (bushes, moss, hay tufts)."""
    if isinstance(radius, (int, float)):
        radius = (radius, radius, radius * flat)
    vs = part.ico(radius, at, r=(0, 0, seed * 37 % 360), subdivisions=subdivisions)
    return part.jitter(vs, max(radius) * jit, seed=seed)


class Face:
    """A wall face: origin o on the wall surface at z = 0, u runs along the wall, n out of it, z up."""

    def __init__(self, o, rz, length=0.0):
        self.o = V(o[0], o[1], 0.0)
        self.rz = rz
        self.L = length
        a = math.radians(rz)
        self.U = V(math.cos(a), math.sin(a), 0)
        self.N = V(-math.sin(a), math.cos(a), 0)

    def p(self, u=0.0, n=0.0, z=0.0):
        return self.o + self.U * u + self.N * n + V(0, 0, z)

    def box(self, part, size, at, bevel=0.0, seg=1, tilt=0.0):
        return part.box(size, self.p(*at), r=(tilt, 0, self.rz), bevel=bevel, segments=seg)

    def plate(self, part, outline, thick, u=0.0, n=0.0, z=0.0, bevel=0.0):
        return part.plate(outline, thick, at=self.p(u, n, z), r=(0, 0, self.rz), bevel=bevel)

    def beam(self, part, a, b, w, d, n=0.0, bevel=0.05):
        return stroke(part, self.p(a[0], n, a[1]), self.p(b[0], n, b[1]), self.N, w, d, bevel)

    def shifted(self, n):
        return Face(self.p(0, n, 0), self.rz, self.L)


def faces(cx, cy, hx, hy):
    return {"front": Face((cx, cy + hy), 0, 2 * hx), "back": Face((cx, cy - hy), 180, 2 * hx),
            "right": Face((cx + hx, cy), -90, 2 * hy), "left": Face((cx - hx, cy), 90, 2 * hy)}


# --------------------------------------------------------------------------------------------------------------------
# Walls, foundations, corners


def plinth(b, cx, cy, hx, hy, top=0.8, out=0.35, key="found", blocks=True, bottom=-2.0, skip=()):
    """A stone foundation reaching 2 below the ground, with a course of chunky blocks round the visible part."""
    p = b[key]
    p.box((2 * (hx + out), 2 * (hy + out), top - bottom), (cx, cy, (top + bottom) / 2), bevel=0.14, segments=1)
    if not blocks:
        return
    for name, F in faces(cx, cy, hx + out, hy + out).items():
        if name in skip:
            continue
        L = F.L
        u = -L / 2 - 0.15
        while u < L / 2 + 0.1:
            ln = b.rng.uniform(1.9, 3.0)
            if L / 2 + 0.15 - (u + ln) < 1.0:
                ln = L / 2 + 0.15 - u
            h = top + 0.45 + b.r(0.08)
            F.box(p, (ln - 0.08, 0.34, h), (u + ln / 2, 0.06 + b.r(0.03), top - h / 2 + 0.06 + b.r(0.05)),
                  bevel=0.09)
            u += ln


def body(b, key, cx, cy, hx, hy, z0, z1, bevel=0.12):
    b[key].box((2 * hx, 2 * hy, z1 - z0), (cx, cy, (z0 + z1) / 2), bevel=bevel, segments=1)


def corner_posts(b, cx, cy, hx, hy, z0, z1, key="timber", w=0.8, which=None):
    for sx in (-1, 1):
        for sy in (-1, 1):
            if which and (sx, sy) not in which:
                continue
            x, y = cx + sx * hx, cy + sy * hy
            stroke(b[key], (x + b.r(0.04), y, z0), (x + b.r(0.04), y + b.r(0.04), z1), (0, 1, 0), w, w, bevel=0.07)


def quoins(b, cx, cy, hx, hy, z0, z1, key="quoin", course=1.35, long=1.8, short=1.05, out=0.14, which=None):
    """Alternating long and short dressed corner stones."""
    p = b[key]
    for sx in (-1, 1):
        for sy in (-1, 1):
            if which and (sx, sy) not in which:
                continue
            X, Y = cx + sx * hx, cy + sy * hy
            z, i = z0, 0
            while z < z1 - 0.2:
                h = min(course, z1 - z)
                la, lb = (long, short) if i % 2 == 0 else (short, long)
                la += b.r(0.1)
                lb += b.r(0.1)
                x0, x1 = sorted((X - sx * la, X + sx * out))
                y0, y1 = sorted((Y - sy * lb, Y + sy * out))
                p.box((x1 - x0, y1 - y0, h - 0.07), ((x0 + x1) / 2, (y0 + y1) / 2, z + h / 2), bevel=0.08)
                z += h
                i += 1


def fieldstones(b, F, z0, z1, n, key="stone2", ends=1.2, avoid=(), u0=None, u1=None):
    """Scattered proud stones on a rubble wall face (they break up the flat wall and read as fieldstone)."""
    p = b[key]
    L = F.L
    lo = -L / 2 + ends if u0 is None else u0
    hi = L / 2 - ends if u1 is None else u1
    tries = placed = 0
    while placed < n and tries < n * 10:
        tries += 1
        u = b.rng.uniform(lo, hi)
        z = b.rng.uniform(z0 + 0.6, z1 - 0.5)
        if any(abs(u - a) < w / 2 + 0.9 and zb - 0.7 < z < zt + 0.7 for a, w, zb, zt in avoid):
            continue
        w, h = b.rng.uniform(1.1, 2.0), b.rng.uniform(0.65, 1.0)
        vs = F.box(p, (w, 0.3, h), (u, 0.05, z), bevel=0.12, seg=1)
        p.jitter(vs, 0.06, seed=placed + tries)
        placed += 1


def clapboards(b, F, z0, z1, key="boards", board=0.75, u0=None, u1=None, out=0.22):
    """Horizontal overlapping weatherboards on a face (one sawtooth prism)."""
    u0 = -F.L / 2 if u0 is None else u0
    u1 = F.L / 2 if u1 is None else u1
    outline = [(0.0, z0)]
    z = z0
    while z < z1 - 0.05:
        zt = min(z + board, z1)
        outline += [(out, z), (0.03, zt)]
        z = zt
    outline += [(0.0, z1)]
    prism(b[key], outline, u0, u1, lambda s, t, w: F.p(w, s, t))


def battens(b, F, z0, z1, key="boards", gap=1.25, u0=None, u1=None, w=0.32, d=0.16):
    """Vertical board-and-batten strips on a face."""
    u0 = -F.L / 2 if u0 is None else u0
    u1 = F.L / 2 if u1 is None else u1
    n = max(1, int((u1 - u0) / gap))
    for i in range(n + 1):
        u = u0 + (u1 - u0) * i / n
        F.box(b[key], (w, d, z1 - z0), (u, d / 2, (z0 + z1) / 2))


def log_walls(b, x0, x1, y0, y1, z0, z1, r=0.55, over=0.9, key="logs", ends="logend", core=True):
    """A log-cabin box: round logs crossing at the corners with their cut ends showing."""
    lg, le = b[key], b[ends]
    step = r * 1.85
    z = z0 + r
    while z < z1 - r * 0.2:
        for side in (0, 1):
            zz = z + (step / 2 if side else 0.0)
            if zz > z1 - r * 0.2:
                continue
            if side == 0:
                runs = [(V(x0 - over, y, zz), V(x1 + over, y, zz)) for y in (y0, y1)]
            else:
                runs = [(V(x, y0 - over, zz), V(x, y1 + over, zz)) for x in (x0, x1)]
            for a, c in runs:
                rr = r * (0.94 + b.rng.uniform(0, 0.1))
                lg.cylinder(rr, rr, a, c, segments=9, roll=b.rng.uniform(0, 40))
                d = (c - a).normalized()
                le.cylinder(rr * 0.84, rr * 0.84, a - d * 0.05, a + d * 0.02, segments=9)
                le.cylinder(rr * 0.84, rr * 0.84, c - d * 0.02, c + d * 0.05, segments=9)
        z += step
    if core:
        lg.box((x1 - x0 - 0.3, y1 - y0 - 0.3, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def tudor(b, F, z0, z1, openings=(), key="timber", pw=0.5, d=0.3, gap=3.4, style="diag", zmid=None, ends=0.0,
          sill=True, u0=None, u1=None):
    """Timber framing on face F between z0 and z1. openings: [(u, width, z_bottom, z_top)] (windows and doors);
    posts frame them. Corner posts are separate (corner_posts). style: diag, x, rail, close, chevron."""
    tk = b[key]
    a = (-F.L / 2 if u0 is None else u0) + ends
    e = (F.L / 2 if u1 is None else u1) - ends

    def J():
        return b.r(0.05)

    if sill:
        F.beam(tk, (a, z0 + 0.25), (e, z0 + 0.25), 0.5, d, n=d / 2)
    F.beam(tk, (a, z1 - 0.25), (e, z1 - 0.25), 0.5, d, n=d / 2)
    openings = [o for o in openings if a - 0.5 < o[0] < e + 0.5]
    fixed = [a, e]
    for u, w, zb, zt in openings:
        fixed += [u - w / 2 + pw / 2, u + w / 2 - pw / 2]
    fixed = sorted(p for p in fixed if a - 0.01 <= p <= e + 0.01)
    panels = []
    for p0, p1 in zip(fixed, fixed[1:]):
        if p1 - p0 < 0.3:
            continue
        op = [o for o in openings if p0 - 0.01 < o[0] < p1 + 0.01]
        if op:
            panels.append((p0, p1, op[0]))
            continue
        n = max(1, math.ceil((p1 - p0) / gap))
        for k in range(n):
            panels.append((p0 + (p1 - p0) * k / n, p0 + (p1 - p0) * (k + 1) / n, None))
    xs = sorted({round(p0, 3) for p0, _, _ in panels} | {round(p1, 3) for _, p1, _ in panels})
    for x in xs:
        if abs(x - a) < 0.05 or abs(x - e) < 0.05:
            continue
        F.beam(tk, (x + J(), z0 + 0.45), (x + J(), z1 - 0.45), pw, d, n=d / 2)
    for p0, p1, op in panels:
        if op:
            u, w, zb, zt = op
            if zb > z0 + 0.9:
                F.beam(tk, (p0, zb + 0.15), (p1, zb + 0.15), 0.42, d, n=d / 2, bevel=0.0)
            if zt < z1 - 0.9:
                F.beam(tk, (p0, zt - 0.15), (p1, zt - 0.15), 0.42, d, n=d / 2, bevel=0.0)
            continue
        width = p1 - p0
        i0, i1 = p0 + pw / 2, p1 - pw / 2
        mid = (p0 + p1) / 2
        lo, hi = z0 + 0.5, z1 - 0.5
        zm = zmid if zmid is not None else (z0 + z1) / 2
        if style in ("rail", "x", "chevron") or zmid is not None:
            F.beam(tk, (p0, zm), (p1, zm), 0.42, d, n=d / 2, bevel=0.0)
        if style == "diag" and width > 1.5:
            if mid < (a + e) / 2:
                F.beam(tk, (i0, lo + J()), (i1, hi + J()), 0.42, d * 0.9, n=d / 2, bevel=0.0)
            else:
                F.beam(tk, (i0, hi + J()), (i1, lo + J()), 0.42, d * 0.9, n=d / 2, bevel=0.0)
        elif style == "x" and width > 1.5:
            F.beam(tk, (i0, lo), (i1, zm - 0.2), 0.36, d * 0.9, n=d / 2, bevel=0.0)
            F.beam(tk, (i0, zm - 0.2), (i1, lo), 0.36, d * 0.9, n=d / 2, bevel=0.0)
        elif style == "chevron" and width > 1.5:
            F.beam(tk, (i0, zm + 0.2), ((i0 + i1) / 2, hi), 0.36, d * 0.9, n=d / 2, bevel=0.0)
            F.beam(tk, ((i0 + i1) / 2, hi), (i1, zm + 0.2), 0.36, d * 0.9, n=d / 2, bevel=0.0)
        elif style == "close":
            k = max(1, int(width / 1.15))
            for j in range(1, k):
                x = p0 + width * j / k
                F.beam(tk, (x + J(), z0 + 0.45), (x + J(), z1 - 0.45), 0.34, d * 0.9, n=d / 2, bevel=0.0)


def gable_timber(b, F, hs, ze, apex, key="timber", d=0.28):
    """King post, collar and struts on a plastered gable triangle (F is the gable face, apex its top)."""
    tk = b[key]
    F.beam(tk, (-hs, ze + 0.2), (hs, ze + 0.2), 0.5, d, n=d / 2)
    F.beam(tk, (0, ze + 0.3), (0, apex - 0.4), 0.5, d, n=d / 2)
    zc = ze + (apex - ze) * 0.42
    half = hs * (1 - 0.42) - 0.3
    F.beam(tk, (-half, zc), (half, zc), 0.42, d, n=d / 2)
    for s in (-1, 1):
        F.beam(tk, (s * hs * 0.62, ze + 0.4), (s * 0.3, zc), 0.38, d * 0.9, n=d / 2)


def gable_battens(b, F, hs, ze, apex, pitch, key="timber", gap=1.3):
    """Vertical battens on a boarded gable triangle, each cut to the roof line, plus a sill beam."""
    F.beam(b[key], (-hs, ze + 0.2), (hs, ze + 0.2), 0.5, 0.3, n=0.15)
    k = int(hs / gap)
    for i in range(-k, k + 1):
        u = i * gap
        top = apex - abs(u) * pitch - 0.25
        if top > ze + 0.6:
            F.beam(b[key], (u, ze + 0.4), (u, top), 0.24, 0.16, n=0.08, bevel=0.0)


def jetty(b, F, z1, depth, key="timber", spacing=1.2, brackets=3.6, u0=None, u1=None):
    """Joist ends and curved brackets under a jettied upper floor (F is the lower wall face)."""
    tk = b[key]
    u0 = -F.L / 2 if u0 is None else u0
    u1 = F.L / 2 if u1 is None else u1
    F.beam(tk, (u0 - 0.2, z1 + 0.1), (u1 + 0.2, z1 + 0.1), 0.6, 0.5, n=depth + 0.05)
    n = max(1, int((u1 - u0) / spacing))
    for i in range(n + 1):
        u = u0 + (u1 - u0) * i / n
        F.box(tk, (0.42, depth + 0.35, 0.42), (u, (depth + 0.35) / 2, z1 - 0.28))
    m = max(1, int(round((u1 - u0) / brackets)))
    sq = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for i in range(m + 1):
        u = u0 + 0.4 + (u1 - u0 - 0.8) * i / m
        pts = [F.p(u, 0.2 + (depth - 0.15) * math.sin(a), z1 - 2.6 + 2.1 * (1 - math.cos(a)))
               for a in [math.pi / 2 * k / 6 for k in range(7)]]
        tk.tube(pts, 0.2, profile=sq, up=F.U)


# --------------------------------------------------------------------------------------------------------------------
# Windows and doors


def window(b, F, u, z0, w=2.6, h=3.2, mull=True, curtains=True, shutters=False, box=False, frame="timber",
           sill="planks", flowers=("flowers", "flowers2"), closed=False, lintel=None, diamond=False):
    """A window on face F centred at u, glass from z0 to z0 + h. Returns its opening (u, width, z_bottom, z_top)."""
    t, d = 0.36, 0.46
    fr = b[frame]
    if closed:
        sh = b["shutter"]
        for s in (-1, 1):
            for k in range(2):
                x = u + s * (w / 4) + (k - 0.5) * (w / 4)
                F.box(sh, (w / 4 - 0.05, 0.2, h), (x, 0.12, z0 + h / 2))
            F.box(sh, (w / 2 - 0.1, 0.12, 0.3), (u + s * w / 4, 0.27, z0 + 0.55))
            F.box(sh, (w / 2 - 0.1, 0.12, 0.3), (u + s * w / 4, 0.27, z0 + h - 0.55))
        F.box(b["iron"], (0.6, 0.1, 0.14), (u, 0.33, z0 + h / 2), bevel=0.02)
    else:
        F.box(b["glass"], (w + 0.05, 0.16, h + 0.05), (u, 0.08, z0 + h / 2))
        if diamond:
            for k in range(-2, 3):
                for s in (-1, 1):
                    a = F.p(u + k * w / 4 - s * w / 4, 0.2, z0)
                    c = F.p(u + k * w / 4 + s * w / 4, 0.2, z0 + h)
                    stroke(b["iron"], a, c, F.N, 0.06, 0.05)
        if mull:
            F.box(fr, (0.17, 0.28, h), (u, 0.2, z0 + h / 2))
            F.box(fr, (w, 0.28, 0.17), (u, 0.2, z0 + h * 0.64))
        if curtains:
            c = b["curtain"]
            cw = w * 0.32
            for s in (-1, 1):
                ol = [(0, h), (cw, h), (cw * 0.42, h * 0.5), (cw * 0.62, 0.05), (0, 0.05)]
                if s > 0:
                    ol = [(-x, z) for x, z in reversed(ol)]
                F.plate(c, ol, 0.08, u=u + s * w / 2, n=0.19, z=z0)
            F.box(c, (w, 0.1, 0.42), (u, 0.21, z0 + h - 0.21))
    for s in (-1, 1):
        F.box(fr, (t, d, h + 2 * t), (u + s * (w / 2 + t / 2), d / 2, z0 + h / 2))
    if lintel:
        F.box(b[lintel], (w + 2 * t + 1.0, 0.62, 0.8), (u, 0.3, z0 + h + 0.4), bevel=0.08)
    else:
        F.box(fr, (w + 2 * t + 0.5, d + 0.12, 0.44), (u, (d + 0.12) / 2, z0 + h + 0.22), bevel=0.07)
    F.box(b[sill], (w + 2 * t + 0.6, 0.78, 0.3), (u, 0.39, z0 - 0.15), bevel=0.06)
    if shutters and not closed:
        sh = b["shutter"]
        sw = w / 2 + 0.05
        for s in (-1, 1):
            cx = u + s * (w / 2 + t + sw / 2 + 0.06)
            for k in range(3):
                F.box(sh, (sw / 3 - 0.05, 0.18, h + 0.3), (cx + (k - 1) * sw / 3, 0.1, z0 + h / 2))
            F.box(sh, (sw - 0.1, 0.12, 0.28), (cx, 0.24, z0 + 0.5))
            F.box(sh, (sw - 0.1, 0.12, 0.28), (cx, 0.24, z0 + h - 0.5))
            F.beam(sh, (cx - s * (sw / 2 - 0.15), z0 + 0.6), (cx + s * (sw / 2 - 0.15), z0 + h - 0.6), 0.24, 0.12,
                   n=0.24, bevel=0.0)
    if box:
        flowerbox(b, F, u, z0 - 0.3, w + 0.8, flowers)
    return (u, w + 2 * t, z0 - t, z0 + h + t)


def flowerbox(b, F, u, ztop, w, flowers=("flowers", "flowers2"), seed=0):
    F.box(b["planks"], (w, 0.95, 0.8), (u, 0.6, ztop - 0.4), bevel=0.06)
    lv = b["leaves"]
    n = max(3, int(w / 1.0))
    for i in range(n):
        x = u - w / 2 + 0.35 + (w - 0.7) * i / (n - 1)
        blob(lv, F.p(x, 0.62 + b.r(0.12), ztop + 0.12), (0.5, 0.45, 0.34), seed=i + seed + int(abs(u) * 7),
             subdivisions=1)
    for i in range(n + 1):
        x = u - w / 2 + 0.3 + (w - 0.6) * i / n
        key = flowers[i % len(flowers)]
        b[key].ico(0.2 + b.r(0.03), F.p(x + b.r(0.1), 0.55 + b.r(0.3), ztop + 0.42 + b.r(0.1)), subdivisions=0)


def round_window(b, F, u, z, r=1.0, frame="timber", n=0.0):
    fr = b[frame]
    fr.torus(r + 0.18, 0.2, F.p(u, n + 0.14, z), r=(90, 0, F.rz), segments=16, sides=6)
    b["glass"].cylinder(r + 0.05, r + 0.05, F.p(u, n - 0.02, z), F.p(u, n + 0.1, z), segments=16)
    F.box(fr, (0.15, 0.2, 2 * r), (u, n + 0.12, z), bevel=0.02)
    F.box(fr, (2 * r, 0.2, 0.15), (u, n + 0.12, z), bevel=0.02)


def vent(b, F, u, z, w=1.6, h=1.6, key="timber"):
    """A louvred attic vent (dark slot with slats)."""
    F.box(b["glass"], (w, 0.1, h), (u, 0.05, z))
    for k in range(4):
        F.box(b[key], (w, 0.3, 0.14), (u, 0.18, z - h / 2 + h * (k + 0.5) / 4), tilt=-30, bevel=0.02)
    for s in (-1, 1):
        F.box(b[key], (0.24, 0.34, h + 0.4), (u + s * (w / 2 + 0.1), 0.17, z), bevel=0.03)
    F.box(b[key], (w + 0.6, 0.38, 0.24), (u, 0.19, z + h / 2 + 0.1), bevel=0.03)


def arch_ring(part, F, u, zs, r0, r1, n0, n1, count, key_extra=0.3, gap=0.03, bevel=0.06):
    """Wedge stones round a half-circle arch on face F (springing at height zs)."""
    for i in range(count):
        aa = math.pi * i / count + gap / r1
        ab = math.pi * (i + 1) / count - gap / r1
        rr1 = r1 + (key_extra if i == count // 2 and count % 2 == 1 else 0.0)
        corners = []
        for rr in (r0, rr1):
            for nn in (n0, n1):
                for a in (aa, ab):
                    corners.append(F.p(u + math.cos(a) * rr, nn, zs + math.sin(a) * rr))
        hexa(part, corners, bevel=bevel)


def door(b, F, u, z0=0.0, w=4.4, h=7.8, arch=False, planks=5, frame="timber", stone_arch=None, step=None,
         studs=False, hinges=True, double=False):
    """A shut plank door. arch rounds its top; stone_arch (a kind) puts wedge stones round it instead of a timber
    frame. step: a kind for a stone step in front. Returns its opening (u, width, z_bottom, z_top)."""
    dk = b["door"]
    r = w / 2
    hs = h - r if arch else h

    def top(x):
        return hs + math.sqrt(max(r * r - x * x, 0.0)) if arch else h

    pw = w / planks
    for i in range(planks):
        x0 = -w / 2 + i * pw + 0.035
        x1 = x0 + pw - 0.07
        if arch:
            xs = [x1 - (x1 - x0) * k / 3 for k in range(4)]
            ol = [(x0, 0), (x1, 0)] + [(x, top(x)) for x in xs]
        else:
            ol = [(x0, 0), (x1, 0), (x1, h), (x0, h)]
        F.plate(dk, ol, 0.3, u=u, n=0.15 + (0.04 if i % 2 else 0.0), z=z0)
    if double:
        F.box(b["timber"], (0.2, 0.42, hs), (u, 0.21, z0 + hs / 2), bevel=0.03)
    fr = b[frame]
    if stone_arch:
        st = b[stone_arch]
        for s in (-1, 1):
            zz = z0
            k = 0
            while zz < z0 + hs - 0.1:
                hh = min(1.15, z0 + hs - zz)
                ww = 1.1 if k % 2 == 0 else 0.8
                F.box(st, (ww, 0.7, hh - 0.06), (u + s * (r + ww / 2), 0.2, zz + hh / 2), bevel=0.08)
                zz += hh
                k += 1
        if arch:
            arch_ring(st, F, u, z0 + hs, r, r + 1.05, -0.15, 0.55, 7)
        else:
            F.box(st, (w + 2.4, 0.75, 1.0), (u, 0.22, z0 + h + 0.5), bevel=0.1)
    else:
        for s in (-1, 1):
            F.box(fr, (0.6, 0.6, hs + 0.05), (u + s * (r + 0.3), 0.3, z0 + hs / 2), bevel=0.07)
        if arch:
            pts = [F.p(u + math.cos(a) * (r + 0.3), 0.3, z0 + hs + math.sin(a) * (r + 0.3))
                   for a in [math.pi * k / 12 for k in range(13)]]
            fr.tube(pts, 1.0, profile=[(-0.3, -0.3), (0.3, -0.3), (0.3, 0.3), (-0.3, 0.3)], up=F.N)
        else:
            F.box(fr, (w + 1.7, 0.7, 0.62), (u, 0.35, z0 + h + 0.31), bevel=0.08)
    ir = b["iron"]
    if hinges:
        leaves = ((u - w / 4, w / 2), (u + w / 4, w / 2)) if double else ((u, w),)
        for lu, lw in leaves:
            for zz in (z0 + 1.3, z0 + hs - 1.0):
                F.box(ir, (lw * 0.62, 0.08, 0.26), (lu - lw * 0.17, 0.36, zz))
                F.box(ir, (0.26, 0.08, 0.42), (lu - lw * 0.17 + lw * 0.31, 0.36, zz))
    for hu in ((u - 0.5, u + 0.5) if double else (u + w * 0.3,)):
        ir.torus(0.3, 0.06, F.p(hu, 0.42, z0 + 3.6), r=(90, 0, F.rz), segments=10, sides=4)
        F.box(ir, (0.34, 0.08, 0.5), (hu, 0.36, z0 + 3.85))
    if studs:
        for zz in (z0 + 2.2, z0 + 4.4):
            for k in range(planks):
                x = u - w / 2 + pw * (k + 0.5)
                ir.ball(0.09, F.p(x, 0.36, zz), segments=6, rings=4)
    if step:
        F.box(b[step], (w + 1.8, 1.7, 0.5), (u, 0.85, z0 - 0.25), bevel=0.1)
        if z0 > 0.6:
            F.box(b[step], (w + 2.6, 2.6, z0 - 0.5), (u, 1.3, (z0 - 0.5) / 2), bevel=0.1)
    return (u, w + 1.2, z0, z0 + h + 0.6)


# --------------------------------------------------------------------------------------------------------------------
# Roofs


class Roof:
    """Where a roof is, for putting chimneys, dormers and moss on it. Local X runs along the ridge."""

    def __init__(self, M, hl, hs, ze, zr, t, over, verge, kind="gable", ratio=1.0):
        self.M, self.hl, self.hs, self.ze, self.zr, self.t = M, hl, hs, ze, zr, t
        self.over, self.verge, self.kind, self.ratio = over, verge, kind, ratio
        self.pitch = (zr - ze - t) / hs

    def z_at(self, x, y):
        """Height of the top surface over local (x, y) (ignoring shingle lips)."""
        z = self.zr - abs(y) * self.pitch
        if self.kind in ("hip", "thatch"):
            Hl = self.hl + self.over
            ridge = max(Hl - self.ratio * (self.hs + self.over), 0.0)
            dx = abs(x) - ridge
            if dx > 0:
                z = min(z, self.zr - dx / self.ratio * self.pitch)
        return z

    def w(self, x, y, z):
        return self.M @ V(x, y, z)

    @property
    def rz(self):
        return math.degrees(math.atan2(self.M[1][0], self.M[0][0]))

    def gable_face(self, sign):
        o = self.M @ V(sign * self.hl, 0, 0)
        return Face(o, self.rz - 90 if sign > 0 else self.rz + 90, 2 * self.hs)


def slope_slab(part, M, x0, x1, line, t, lip=0.24, course=2.1, cuts=0):
    """One roof slope: line [(y, z), ...] is the top surface from the ridge down to the outer eave. Shingle courses
    make the top a sawtooth; the slab is t thick (measured straight down) and runs along local X from x0 to x1."""
    top = [line[0]]
    for idx, ((ya, za), (yb, zb)) in enumerate(zip(line, line[1:])):
        n = max(1, round(math.hypot(yb - ya, zb - za) / course)) if lip > 0 else 1
        last_seg = idx == len(line) - 2
        for k in range(1, n + 1):
            f = k / n
            y, z = ya + (yb - ya) * f, za + (zb - za) * f
            if lip > 0:
                top.append((y, z + lip))
                if not (last_seg and k == n):
                    top.append((y, z))
            else:
                top.append((y, z))
    under = [(y, z - t) for y, z in reversed(line)]
    return prism(part, top + under, x0, x1, lambda s, tt, w: M @ V(w, s, tt), cuts=cuts)


def sag_verts(verts, M, half, amount):
    """Lets a ridge sag a little in the middle (cottage roofs)."""
    Mi = M.inverted()
    for v in verts:
        lx = (Mi @ v.co).x
        v.co.z -= amount * max(0.0, 1 - (lx / half) ** 2)


DIAMOND = [(1, 0), (0, 1), (-1, 0), (0, -1)]


def gable_roof(b, key, cx, cy, hl, hs, ze, zr, axis="x", over=1.4, verge=1.0, t=0.7, lip=0.24, course=1.7,
               ridge="ridge", barge="timber", gables=None, sag=0.0, collide=True, ridge_cap=True, knee=None,
               ends=(1, -1), kick=0.0):
    """A gable roof over a hs*2 wide, hl*2 long block whose walls stop at ze; zr is the ridge top. gables:
    {1: kind, -1: kind} for the triangular end walls (None leaves that end open). ends: which ends get an overhang and
    barge boards (an end buried in another roof gets none). knee: (y fraction, drop fraction) makes a gambrel.
    kick: the eave overhang flattens out (0..1 of the main pitch)."""
    M = loc(cx, cy, axis)
    Hs = hs + over
    pitch = (zr - ze - t) / hs
    x0 = -(hl + verge) if -1 in ends else -hl
    x1 = (hl + verge) if 1 in ends else hl
    lines = {}
    for s in (1, -1):
        if knee:
            fy, fz = knee
            yk = hs * fy
            zk = zr - (zr - ze - t) * fz
            p2 = (zk - (ze + t)) / (hs - yk)
            lines[s] = [(0.0, zr), (s * yk, zk), (s * Hs, zk - (Hs - yk) * p2)]
        elif kick:
            lines[s] = [(0.0, zr), (s * hs, ze + t), (s * Hs, ze + t - over * pitch * kick)]
        else:
            lines[s] = [(0.0, zr), (s * Hs, zr - Hs * pitch)]
    cuts = 6 if sag else 0
    made = []
    p = b[key]
    for s in (1, -1):
        made += slope_slab(p, M, x0, x1, lines[s], t, lip, course, cuts=cuts)
    if ridge_cap and ridge:
        pts = [M @ V(x0 - 0.2 + (x1 - x0 + 0.4) * i / 6, 0, zr + 0.06) for i in range(7)]
        rv = b[ridge].tube(pts, 0.55, profile=DIAMOND, up=(0, 0, 1))
        if sag:
            sag_verts(rv, M, x1 + 0.2, sag)
    if sag:
        sag_verts(made, M, x1, sag)
    if barge:
        for xs in ends:
            xe = (x1 if xs > 0 else x0) - xs * 0.2
            for s in (1, -1):
                for (ya, za), (yb, zb) in zip(lines[s], lines[s][1:]):
                    stroke(b[barge], M @ V(xe, ya, za - t - 0.28), M @ V(xe, yb, zb - t - 0.28), mdir(M, (1, 0, 0)),
                           0.62, 0.4, bevel=0.06)
    for xs, gk in (gables or {}).items():
        if not gk:
            continue
        if knee:
            fy, fz = knee
            yk = hs * fy
            zk = zr - (zr - ze - t) * fz
            ol = [(-hs, ze - 0.02), (hs, ze - 0.02), (yk, zk - t + 0.12), (0, zr - t + 0.15), (-yk, zk - t + 0.12)]
        else:
            ol = [(-hs, ze - 0.02), (hs, ze - 0.02), (0, zr - t + 0.15)]
        w0, w1 = (hl - 0.8, hl) if xs > 0 else (-hl, -hl + 0.8)
        prism(b[gk], ol, w0, w1, lambda s, tt, w: M @ V(w, s, tt))
    if collide:
        rz = 0 if axis == "x" else 90
        h = zr - ze
        for s in (1, -1):
            b.m.collider((x1 - x0, hs + over * 0.5, h), M @ V((x0 + x1) / 2, s * (hs + over * 0.5) / 2, ze + h / 2),
                         r=(0, 0, rz + (0 if s > 0 else 180)), shape="Wedge")
    return Roof(M, hl, hs, ze, zr, t, over, verge, "gable")


def hip_roof(b, key, cx, cy, hl, hs, ze, zr, axis="x", over=1.4, t=0.7, lip=0.24, course=1.7, ratio=1.0,
             ridge="ridge", hips=True, collide=True, flare=0.0):
    """A hipped roof (all four sides slope). ratio < 1 makes the end slopes steeper (shorter hips). flare lifts the
    lower courses into a swept eave."""
    M = loc(cx, cy, axis)
    Hs, Hl = hs + over, hl + over
    pitch = (zr - ze - t) / hs
    z_out = zr - Hs * pitch + flare

    def ring(d, z):
        hx, hy = max(Hl - ratio * d, 0.0), max(Hs - d, 0.0)
        return [M @ V(px, py, z) for px, py in ((hx, hy), (-hx, hy), (-hx, -hy), (hx, -hy))]

    rings = [ring(0, z_out - t), ring(0, z_out + lip)]
    n = max(2, round(Hs * math.hypot(1, pitch) / course)) if lip > 0 else 1
    for k in range(1, n + 1):
        f = k / n
        d = Hs * f
        z = G.lerp(z_out, zr, f) - flare * (f * (1 - f)) * 1.6
        rings.append(ring(d, z))
        if k < n and lip > 0:
            rings.append(ring(d, z + lip))
    b[key].loft(rings)
    rl = max(Hl - ratio * Hs, 0.0)
    if ridge:
        rp = b[ridge]
        if rl > 0.2:
            pts = [M @ V(-rl - 0.3, 0, zr + 0.06), M @ V(rl + 0.3, 0, zr + 0.06)]
            rp.tube(pts, 0.55, profile=DIAMOND, up=(0, 0, 1))
        if hips:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    a = M @ V(sx * Hl, sy * Hs, z_out + lip + 0.2)
                    c = M @ V(sx * rl, 0, zr + 0.1)
                    stroke(rp, a, c, V(0, 0, 1), 0.6, 0.5, bevel=0.06)
    if collide:
        rz = 0 if axis == "x" else 90
        h = zr - ze
        for s in (1, -1):
            b.m.collider((2 * hl + over, hs + over * 0.5, h), M @ V(0, s * (hs + over * 0.5) / 2, ze + h / 2),
                         r=(0, 0, rz + (0 if s > 0 else 180)), shape="Wedge")
    return Roof(M, hl, hs, ze, zr, t, over, 0.0, "hip", ratio)


def thatch_roof(b, cx, cy, hl, hs, ze, zr, axis="x", over=1.7, t=1.3, ratio=0.8, key="thatch", trim="thatch2",
                collide=True, corner=1.6, bulge=0.5, eyebrow=None, spars=True):
    """A plump hipped thatch: rounded corners, a fat rolled eave and a ridge roll. eyebrow: (x, half width, lift)
    sweeps the front eave up over a door."""
    M = loc(cx, cy, axis)
    Hs, Hl = hs + over, hl + over * ratio
    pitch = (zr - ze - t) / hs
    z_out = zr - Hs * pitch

    def ring(d, z, cr=corner):
        return rrect(Hl - ratio * d, Hs - d, z, r=cr, nc=3, M=M, mx=14, my=4)

    rings = [ring(0.45, z_out - t * 0.95, corner * 0.8), ring(-0.05, z_out - t * 0.55),
             ring(-0.12, z_out - t * 0.1), ring(0.05, z_out + 0.25)]
    n = 7
    for k in range(1, n):
        f = k / n
        d = Hs * f
        rings.append(ring(d, z_out + d * pitch + bulge * math.sin(math.pi * f) + 0.25 * (1 - f)))
    rings.append(ring(Hs - 0.35, zr - 0.12, 0.3))
    rings.append(ring(Hs, zr, 0.0))
    verts = b[key].loft(rings)
    if eyebrow:
        xc, hw, lift = eyebrow
        Mi = M.inverted()
        for v in verts:
            lc = Mi @ v.co
            if lc.y > hs - 2.0:
                fy = G.smoothstep((lc.y - (hs - 2.0)) / (over + 2.0))
                fx = max(0.0, 1 - ((lc.x - xc) / hw) ** 2)
                v.co.z += lift * fx * fy
    rl = max(Hl - ratio * Hs, 0.0)
    roll = b[trim]
    if rl > 0.3:
        pts = [M @ V(x, 0, zr - 0.05) for x in (-rl - 0.6, -rl * 0.5, 0, rl * 0.5, rl + 0.6)]
        roll.tube(pts, [0.45, 0.62, 0.62, 0.62, 0.45], segments=10)
        for sx in (-1, 1):
            roll.ball(0.62, M @ V(sx * (rl + 0.35), 0, zr - 0.05), segments=10, rings=6)
    if spars:
        for s in (1, -1):
            zz = []
            k = max(5, int(rl * 2 / 1.6) | 1)
            for i in range(k + 1):
                x = -rl - 0.3 + (2 * rl + 0.6) * i / k
                dy = 1.3 if i % 2 == 0 else 2.2
                zz.append(M @ V(x, s * dy, zr - dy * pitch + 0.42))
            roll.tube(zz, 0.16, segments=5, up=(0, 0, 1))
    if collide:
        rz = 0 if axis == "x" else 90
        h = zr - ze
        for s in (1, -1):
            b.m.collider((2 * hl + over, hs + over * 0.5, h), M @ V(0, s * (hs + over * 0.5) / 2, ze + h / 2),
                         r=(0, 0, rz + (0 if s > 0 else 180)), shape="Wedge")
    return Roof(M, hl, hs, ze, zr, t, over, 0.0, "thatch", ratio)


def shed_roof(b, key, M, x0, x1, hi, lo, t=0.6, lip=0.22, course=1.6, barge="timber", collide=True):
    """A lean-to roof in local frame M: top surface from hi (y, z) down to lo (y, z) along local X x0..x1."""
    slope_slab(b[key], M, x0, x1, [hi, lo], t, lip, course)
    if barge:
        for xe in (x0 + 0.18, x1 - 0.18):
            stroke(b[barge], M @ V(xe, hi[0], hi[1] - t - 0.26), M @ V(xe, lo[0], lo[1] - t - 0.26), mdir(M, (1, 0, 0)),
                   0.55, 0.36, bevel=0.05)
    if collide:
        dy = abs(lo[0] - hi[0])
        h = hi[1] - lo[1]
        rz = math.degrees(math.atan2(M[1][0], M[0][0]))
        flip = 0 if lo[0] > hi[0] else 180
        c = M @ V((x0 + x1) / 2, (hi[0] + lo[0]) / 2, lo[1] + h / 2)
        b.m.collider((x1 - x0, dy, h), c, r=(0, 0, rz + flip), shape="Wedge")


def chimney(b, key, x, y, z0, z1, w=2.2, d=2.0, cap=None, pots=1, course=1.2):
    """A chunky stacked chimney with a capping slab and pots."""
    p = b[key]
    z, i = z0, 0
    while z < z1 - 0.1:
        h = min(course, z1 - z)
        p.box((w + b.r(0.08), d + b.r(0.08), h - 0.05), (x + (0.05 if i % 2 else -0.05), y + b.r(0.04), z + h / 2),
              bevel=0.08)
        z += h
        i += 1
    cp = b[cap or key]
    cp.box((w + 0.6, d + 0.6, 0.42), (x, y, z1 + 0.18), bevel=0.1)
    cp.box((w + 0.15, d + 0.15, 0.3), (x, y, z1 + 0.52), bevel=0.07)
    for k in range(pots):
        px = x + (k - (pots - 1) / 2) * 0.95
        b["pots"].lathe([(0.0, 0.0), (0.38, 0.0), (0.32, 0.6), (0.42, 0.85), (0.42, 1.05), (0.0, 1.05)],
                        (px, y, z1 + 0.62), segments=10)


def outside_chimney(b, x, y, z1, side, key="stone2", cap="quoin", w=2.6, d=3.4, pots=2):
    """A big stone chimney stack built against a gable wall (side: +1 = the wall faces +X, -1 = -X)."""
    st = b[key]
    chimney(b, key, x, y, -1.8, 7.0, w=w, d=d, course=1.1, pots=0, cap=key)
    nx = x - side * w / 2
    fx = x + side * w / 2
    xa, xb = sorted((nx, fx))
    xa2, xb2 = sorted((nx, nx + side * (w - 0.7)))
    hexa(st, [(xa, y - d / 2, 7.4), (xb, y - d / 2, 7.4), (xa, y + d / 2, 7.4), (xb, y + d / 2, 7.4),
              (xa2, y - d / 2 + 0.6, 9.0), (xb2, y - d / 2 + 0.6, 9.0), (xa2, y + d / 2 - 0.6, 9.0),
              (xb2, y + d / 2 - 0.6, 9.0)], bevel=0.08)
    chimney(b, key, nx + side * (w - 0.7) / 2, y, 9.0, z1, w=w - 0.7, d=d - 1.2, course=1.05, cap=cap, pots=pots)
    b.m.collider((w, d, z1 + 2), (x, y, (z1 + 2) / 2 - 1))


def roof_moss(b, roof, spots, key="moss", sag=None):
    """Moss cushions on a roof: spots are local (x, y, size). sag: (amount, half length) if the ridge sags."""
    for i, (x, y, s) in enumerate(spots):
        z = roof.z_at(x, y) + 0.14
        if sag:
            z -= sag[0] * max(0.0, 1 - (x / sag[1]) ** 2)
        ang = math.degrees(math.atan(roof.pitch)) * (1 if y > 0 else -1)
        vs = b[key].ico((s, s * 0.8, 0.3), roof.w(x, y, z), r=(ang, 0, roof.rz), subdivisions=2)
        b[key].jitter(vs, s * 0.1, seed=i + 3)


def dormer(b, roof, x, w=4.2, h=4.4, wall="plaster", rkey="roof2", side=1, shutters=False, box=False):
    """A gabled dormer on the side of a roof whose ridge runs along world X (side +1 = front slope)."""
    M = roof.M
    hs, ze, t = roof.hs, roof.ze, roof.t
    zr_d = ze + h + 0.7 + w / 2 * 1.05
    depth = (zr_d - ze - t) / roof.pitch + 1.6
    yf = side * hs
    c = M @ V(x, side * (hs - depth / 2), 0)
    wc = b[wall]
    wc.box((w, depth, h + 0.8), (c.x, c.y, ze - 0.3 + (h + 0.8) / 2), bevel=0.1)
    F = Face(M @ V(x, yf, 0), 0 if side > 0 else 180, w)
    for s in (-1, 1):
        F.box(b["timber"], (0.45, 0.4, h + 0.6), (s * (w / 2 - 0.2), 0.2, ze + (h + 0.6) / 2 - 0.3), bevel=0.05)
    window(b, F, 0, ze + t + 0.6, w - 1.8, h - t - 1.6, shutters=shutters, box=box)
    gable_roof(b, rkey, c.x, c.y + side * 0.0, depth / 2, w / 2, ze + h, zr_d, axis="y", over=0.6, verge=0.7, t=0.55,
               lip=0.18, course=1.3, gables={side: wall}, ends=(side,), collide=False)


# --------------------------------------------------------------------------------------------------------------------
# Decor pieces


def lantern(b, F, u, z, arm=1.1):
    """A wall lantern on an iron bracket (the only Neon on most buildings)."""
    ir = b["iron"]
    F.box(ir, (0.42, 0.12, 1.3), (u, 0.06, z - 0.45), bevel=0.03)
    stroke(ir, F.p(u, 0, z), F.p(u, arm + 0.15, z), F.U, 0.16, 0.16, bevel=0.03)
    stroke(ir, F.p(u, 0.05, z - 0.95), F.p(u, arm * 0.62, z), F.U, 0.1, 0.1)
    c = F.p(u, arm, z - 1.15)
    ir.cylinder(0.05, 0.05, c + V(0, 0, 0.55), c + V(0, 0, 1.15), segments=4)
    ir.cylinder(0.5, 0.08, c + V(0, 0, 0.35), c + V(0, 0, 0.78), segments=4, roll=45)
    ir.box((0.66, 0.66, 0.14), c + V(0, 0, -0.5), r=(0, 0, F.rz), bevel=0.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = c + F.U * sx * 0.27 + F.N * sy * 0.27
            ir.cylinder(0.05, 0.05, q + V(0, 0, -0.45), q + V(0, 0, 0.38), segments=4)
    b["glow"].box((0.42, 0.42, 0.72), c + V(0, 0, -0.05), r=(0, 0, F.rz))


def post_lantern(b, x, y, h=5.5, key="timber", facing=0.0):
    """A lantern on a wooden post."""
    stroke(b[key], (x, y, -0.5), (x, y, h), (0, 1, 0), 0.5, 0.5, bevel=0.06)
    lantern(b, Face((x, y), facing), 0, h - 0.3, arm=1.0)


def barrel(b, x, y, z=0.0, r=0.9, h=2.0, key="planks", lid=False):
    b[key].lathe([(0.0, 0.0), (r * 0.84, 0.0), (r * 0.95, h * 0.25), (r, h * 0.5), (r * 0.95, h * 0.75),
                  (r * 0.84, h), (0.0, h)], (x, y, z), segments=12)
    for f in (0.18, 0.82):
        b["iron"].torus(r * 0.93, 0.06, (x, y, z + h * f), segments=14, sides=4)


def crate(b, x, y, z=0.0, s=1.6, rz=0.0, key="planks", frame="timber"):
    b[key].box((s - 0.1, s - 0.1, s - 0.1), (x, y, z + s / 2), r=(0, 0, rz), bevel=0.05)
    M = Matrix.Translation((x, y, z + s / 2)) @ Matrix.Rotation(math.radians(rz), 4, "Z")
    fr = b[frame]
    for sx in (-1, 1):
        for sy in (-1, 1):
            fr.box((0.22, 0.22, s), M @ V(sx * (s / 2 - 0.1), sy * (s / 2 - 0.1), 0), r=(0, 0, rz), bevel=0.03)
    for sz in (-1, 1):
        for sy in (-1, 1):
            fr.box((s, 0.22, 0.22), M @ V(0, sy * (s / 2 - 0.1), sz * (s / 2 - 0.1)), r=(0, 0, rz), bevel=0.03)


def sack(b, x, y, z=0.0, s=1.0, rz=0.0, key="cloth2"):
    p = b[key]
    vs = p.ball((0.75 * s, 0.6 * s, 0.75 * s), (x, y, z + 0.7 * s), r=(0, 0, rz), segments=10, rings=7)
    p.jitter(vs, 0.05 * s, seed=int(abs(x * 13 + y * 7)) + 1)
    p.cylinder(0.3 * s, 0.18 * s, (x, y, z + 1.3 * s), (x, y, z + 1.65 * s), segments=8)
    p.ball(0.2 * s, (x, y, z + 1.72 * s), segments=8, rings=5)


def hay_bale(b, x, y, z=0.0, rz=0.0, s=(2.6, 1.5, 1.3)):
    b["hay"].box(s, (x, y, z + s[2] / 2), r=(0, 0, rz), bevel=0.25, segments=2)
    M = Matrix.Translation((x, y, z + s[2] / 2)) @ Matrix.Rotation(math.radians(rz), 4, "Z")
    for k in (-1, 1):
        b["timber"].box((0.12, s[1] + 0.06, s[2] + 0.06), M @ V(k * s[0] * 0.25, 0, 0), r=(0, 0, rz))


def woodpile(b, M, length, rows, log_len=2.2, r=0.4, key="logs", ends="logend"):
    """Split logs stacked in a pile along local X, lying along local Y (their cut ends show), resting on z = 0."""
    lg, le = b[key], b[ends]
    n0 = max(1, int(length / (2 * r * 1.04)))
    for row in range(rows):
        n = n0 - (row % 2)
        for i in range(n):
            x = (i - (n - 1) / 2) * 2 * r * 1.04
            z = r + row * r * 1.72
            rr = r * (0.9 + b.rng.uniform(0, 0.2))
            jy = b.r(0.15)
            a, c = M @ V(x, -log_len / 2 + jy, z), M @ V(x, log_len / 2 + jy, z)
            lg.cylinder(rr, rr, a, c, segments=7, roll=b.rng.uniform(0, 50))
            dvec = (c - a).normalized()
            le.cylinder(rr * 0.82, rr * 0.82, a - dvec * 0.05, a + dvec * 0.01, segments=7)
            le.cylinder(rr * 0.82, rr * 0.82, c - dvec * 0.01, c + dvec * 0.05, segments=7)


def bush(b, x, y, s=1.0, seed=1, flowers=None):
    lv = b["leaves"]
    rng = random.Random(seed)
    for k in range(3):
        a = rng.uniform(0, TAU)
        blob(lv, (x + math.cos(a) * s * 0.45, y + math.sin(a) * s * 0.45, s * 0.55), (s * 0.75, s * 0.7, s * 0.62),
             seed=seed * 5 + k)
    if flowers:
        for k in range(5):
            a = rng.uniform(0, TAU)
            b[flowers].ico(0.18 * s, (x + math.cos(a) * s * 0.7, y + math.sin(a) * s * 0.7,
                                      s * (0.7 + rng.uniform(0, 0.4))), subdivisions=1)


def fence(b, pts, h=2.6, key="timber", rail="planks", post_gap=2.6, z=0.0, pickets=False, closed=False):
    """Posts and two rails along a polyline of (x, y) points."""
    pk, rk = b[key], b[rail]
    pts = list(pts) + ([pts[0]] if closed else [])
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, round(L / post_gap))
        dvec = V(x1 - x0, y1 - y0, 0).normalized()
        nrm = V(-dvec.y, dvec.x, 0)
        for i in range(n + 1):
            f = i / n
            x, y = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
            stroke(pk, (x, y, z - 0.6), (x + b.r(0.05), y + b.r(0.05), z + h), nrm, 0.36, 0.36, bevel=0.05)
            pk.cylinder(0.26, 0.02, (x, y, z + h), (x, y, z + h + 0.3), segments=4, roll=45)
        for zz in ((h * 0.3, h * 0.72) if pickets else (h * 0.38, h * 0.8)):
            stroke(rk, (x0, y0, z + zz + b.r(0.05)), (x1, y1, z + zz + b.r(0.05)), nrm, 0.3, 0.14, bevel=0.03)
        if pickets:
            m = int(L / 0.6)
            for i in range(1, m):
                f = i / m
                q = V(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, z) + nrm * 0.12
                rk.plate([(-0.17, 0), (0.17, 0), (0.17, h * 0.82), (0, h * 0.95), (-0.17, h * 0.82)], 0.1,
                         at=q, r=(0, 0, math.degrees(math.atan2(dvec.y, dvec.x))))


def bench(b, F, u, n=0.9, length=4.0, z=0.0, key="planks", legs="timber"):
    F.box(b[key], (length, 1.1, 0.24), (u, n, z + 1.6), bevel=0.05)
    F.box(b[key], (length, 0.2, 0.9), (u, n - 0.5, z + 2.45), bevel=0.04)
    for s in (-1, 1):
        F.box(b[legs], (0.3, 1.0, 1.5), (u + s * (length / 2 - 0.4), n, z + 0.75), bevel=0.04)
        F.box(b[legs], (0.26, 0.22, 2.6), (u + s * (length / 2 - 0.4), n - 0.5, z + 1.6), bevel=0.03)


def steps(b, F, u, n0, z_top, w, count, key="found", run=0.9):
    """Steps up to z_top in front of face F (n grows away from the wall), starting n0 out."""
    rise = z_top / count
    for i in range(count):
        top = z_top - i * rise
        depth = run * (i + 1)
        F.box(b[key], (w + 0.15 * i, depth + 0.2, top + 0.4), (u, n0 + depth / 2 - 0.1, (top - 0.4) / 2), bevel=0.08)


def footpath(b, F, u, n0, count, key="found", seed=1):
    rng = random.Random(seed)
    for i in range(count):
        s = rng.uniform(1.2, 1.6)
        vs = F.box(b[key], (s * 1.4, s, 0.3), (u + rng.uniform(-0.4, 0.4), n0 + i * 2.0, 0.08), bevel=0.12)
        b[key].jitter(vs, 0.08, seed=seed + i)


def shield(b, F, u, z, r=1.2):
    """A round painted shield hung on a wall."""
    b["paint"].cylinder(r, r, F.p(u, 0.6, z), F.p(u, 0.82, z), segments=14)
    b["trim"].torus(r, 0.12, F.p(u, 0.8, z), r=(90, 0, F.rz), segments=14, sides=5)
    stroke(b["trim"], F.p(u - r * 0.9, 0.86, z), F.p(u + r * 0.9, 0.86, z), F.N, 0.3, 0.06)
    b["iron"].ball((0.38, 0.38, 0.38), F.p(u, 0.9, z), segments=8, rings=5)


def bell(b, at, s=1.0):
    """A bronze bell hanging under `at` (the point it hangs from)."""
    at = V(at)
    b["bronze"].lathe([(0.0, 0.0), (1.05 * s, 0.0), (1.1 * s, 0.15 * s), (0.85 * s, 0.6 * s), (0.62 * s, 1.35 * s),
                       (0.55 * s, 1.75 * s), (0.25 * s, 1.95 * s), (0.0, 1.98 * s)], at - V(0, 0, 2.3 * s),
                      segments=14)
    b["bronze"].torus(0.2 * s, 0.07 * s, at - V(0, 0, 0.25 * s), r=(90, 0, 0), segments=8, sides=4)
    b["iron"].ball(0.22 * s, at - V(0, 0, 2.35 * s), segments=8, rings=5)


def antlers(b, F, u, z, s=1.0):
    """A stag skull with antlers on a wooden plaque, over a door."""
    F.plate(b["timber"], [(-0.9 * s, -1.0 * s), (0.9 * s, -1.0 * s), (1.1 * s, 0.4 * s), (0, 1.1 * s),
                          (-1.1 * s, 0.4 * s)], 0.25, u=u, n=0.14, z=z)
    bn = b["bone"]
    bn.ball((0.55 * s, 0.45 * s, 0.6 * s), F.p(u, 0.55 * s, z), segments=10, rings=7)
    bn.ball((0.32 * s, 0.4 * s, 0.38 * s), F.p(u, 0.85 * s, z - 0.45 * s), segments=8, rings=6)
    for sd in (-1, 1):
        base = F.p(u + sd * 0.4 * s, 0.5 * s, z + 0.35 * s)
        out = F.U * sd
        main = [base + out * 0.3 * s + V(0, 0, 0.2 * s), base + out * 1.3 * s + V(0, 0, 0.9 * s) + F.N * 0.3 * s,
                base + out * 1.9 * s + V(0, 0, 2.1 * s) + F.N * 0.4 * s, base + out * 1.7 * s + V(0, 0, 3.0 * s)]
        bn.tube([base] + main, [0.17 * s, 0.16 * s, 0.14 * s, 0.1 * s, 0.03 * s], segments=6)
        for k, (pi, ln) in enumerate(((1, 0.9), (2, 0.7))):
            p0 = main[pi]
            bn.horn(p0, out * -0.3 + V(0, 0, 1) + F.N * 0.4, ln * s, 0.09 * s, curve=out * 0.2 * s, segments=5,
                    steps=4)
        bn.horn(base + out * 0.6 * s + V(0, 0, 0.4 * s), F.N + V(0, 0, 0.4), 0.6 * s, 0.09 * s, segments=5, steps=3)


def banner(b, F, u, z_top, w=2.2, h=5.0, emblem=True):
    """A hanging cloth banner with a gold rod, a swallowtail end and a gold emblem."""
    gd = b["gold"]
    stroke(gd, F.p(u - w / 2 - 0.5, 0.75, z_top + 0.15), F.p(u + w / 2 + 0.5, 0.75, z_top + 0.15), V(0, 0, 1), 0.2,
           0.2, bevel=0.03)
    for s in (-1, 1):
        gd.ball(0.22, F.p(u + s * (w / 2 + 0.6), 0.75, z_top + 0.15), segments=8, rings=5)
        stroke(b["iron"], F.p(u + s * (w / 2 + 0.3), 0.0, z_top + 0.15), F.p(u + s * (w / 2 + 0.3), 0.8, z_top + 0.15),
               V(0, 0, 1), 0.12, 0.12)
    ol = [(-w / 2, 0), (w / 2, 0), (w / 2, -h), (0, -h + 0.9), (-w / 2, -h)]
    F.plate(b["cloth"], ol, 0.14, u=u, n=0.72, z=z_top)
    if emblem:
        c = F.p(u, 0.82, z_top - h * 0.38)
        gd.torus(0.55, 0.09, c, r=(90, 0, F.rz), segments=14, sides=4)
        gd.gem(0.32, c, r=(90, 0, F.rz), facets=4, height=1.6)
        F.box(gd, (w - 0.2, 0.1, 0.18), (u, 0.8, z_top - 0.4))


def well(b, x, y, rkey="roof2", r=1.7):
    """A covered well: a stone ring, a windlass and a little shingled roof."""
    st = b["quoin"]
    n = 12
    for i in range(n):
        a0, a1 = TAU * i / n + 0.02, TAU * (i + 1) / n - 0.02
        cs = []
        for z in (-0.3, 2.2):
            for rr in (r, r + 0.75):
                for a in (a0, a1):
                    cs.append((x + math.cos(a) * rr, y + math.sin(a) * rr, z + (0.08 if i % 2 else 0.0)))
        hexa(st, cs, bevel=0.07)
    b["water"].cylinder(r, r, (x, y, 1.2), (x, y, 1.3), segments=14)
    tk = b["timber"]
    for s in (-1, 1):
        stroke(tk, (x + s * (r + 0.4), y, 0.0), (x + s * (r + 0.4), y, 5.6), (0, 1, 0), 0.4, 0.4, bevel=0.05)
    b["logs"].cylinder(0.32, 0.32, (x - r - 0.6, y, 4.0), (x + r + 0.6, y, 4.0), segments=10)
    stroke(tk, (x + r + 0.8, y, 4.0), (x + r + 0.8, y + 0.9, 3.4), (1, 0, 0), 0.14, 0.14)
    b["cloth2"].cylinder(0.08, 0.08, (x, y, 3.7), (x, y, 2.5), segments=5)
    barrel(b, x, y, 1.6, r=0.45, h=0.8)
    gable_roof(b, rkey, x, y, r + 1.0, 1.5, 5.6, 7.6, axis="x", over=0.5, verge=0.3, t=0.4, lip=0.14, course=1.0,
               collide=False)
    b.m.collider((2 * r + 1.6, 2 * r + 1.6, 2.2), (x, y, 1.1))


def chickens(b, spots):
    """Little hens: a white body, a red comb, a yellow beak."""
    for x, y, rz in spots:
        M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(rz), 4, "Z")
        fe = b["feathers"]
        fe.ball((0.42, 0.55, 0.45), M @ V(0, 0, 0.75), segments=10, rings=7)
        fe.ball(0.26, M @ V(0, 0.42, 1.2), segments=8, rings=6)
        fe.horn(M @ V(0, -0.4, 0.9), mdir(M, (0, -0.6, 1)), 0.55, 0.22, segments=6, steps=3)
        b["flowers"].ball((0.06, 0.16, 0.12), M @ V(0, 0.45, 1.46), segments=6, rings=4)
        b["flowers2"].cylinder(0.08, 0.0, M @ V(0, 0.62, 1.2), M @ V(0, 0.82, 1.17), segments=4)
        for s in (-1, 1):
            b["flowers2"].cylinder(0.04, 0.04, M @ V(s * 0.15, 0, 0), M @ V(s * 0.15, 0, 0.4), segments=4)


# --------------------------------------------------------------------------------------------------------------------
# Houses


def village_cottage_a():
    """Small thatched cottage: timber frame on plaster, a plump hipped thatch whose eave sweeps up over the door."""
    b = B("VillageCottageA", "House", seed=11)
    hx, hy, z0, ze = 9.0, 7.0, 0.8, 9.8
    plinth(b, 0, 0, hx, hy, top=z0)
    body(b, "plaster", 0, 0, hx, hy, z0, ze)
    corner_posts(b, 0, 0, hx, hy, z0 - 0.1, ze)
    fs = faces(0, 0, hx, hy)
    F = fs["front"]
    ops = [door(b, F, 0, z0, w=4.2, h=7.3, step="found"),
           window(b, F, -5.2, 3.9, 2.6, 3.0),
           window(b, F, 5.2, 3.9, 2.6, 3.0)]
    tudor(b, F, z0, ze, ops, style="diag")
    for key, us in (("back", (-4.5, 4.5)), ("left", (0,)), ("right", (0,))):
        ops = [window(b, fs[key], u, 3.9, 2.4, 3.0) for u in us]
        tudor(b, fs[key], z0, ze, ops, style="diag")
    thatch_roof(b, 0, 0, hx, hy, ze, 19.6, axis="x", over=1.6, t=1.35, ratio=0.85, eyebrow=(0.0, 4.2, 1.7))
    chimney(b, "brick", 4.6, -1.8, 12.0, 21.6, w=2.0, d=1.8, pots=2)
    lantern(b, F, 3.1, 7.4)
    barrel(b, -hx - 1.4, hy - 1.2, 0.0, r=1.0, h=2.3)
    footpath(b, F, 0.0, 3.2, 3, seed=4)
    bush(b, -hx + 1.5, hy + 1.6, 1.0, seed=3, flowers="flowers")
    bush(b, hx - 1.8, hy + 1.5, 0.9, seed=5, flowers="flowers2")
    bush(b, hx + 1.2, -2.5, 1.1, seed=9)
    b.m.collider((2 * hx, 2 * hy, ze + 2), (0, 0, (ze - 2) / 2))
    return b.finish()


def village_cottage_b():
    """Fieldstone cottage: rubble walls with dressed quoins, a steep shingle roof and a big outside chimney."""
    b = B("VillageCottageB", "House", seed=21, colors={"shutter": (74, 110, 140)})
    hx, hy, ze = 8.0, 6.2, 10.2
    body(b, "stone", 0, 0, hx, hy, -2.0, ze)
    b["found"].box((2 * hx + 0.8, 2 * hy + 0.8, 2.6), (0, 0, -0.9), bevel=0.15)
    quoins(b, 0, 0, hx, hy, 0.4, ze)
    fs = faces(0, 0, hx, hy)
    F = fs["front"]
    ops = [door(b, F, -2.6, 0.4, w=4.0, h=7.2, arch=True, stone_arch="quoin", step="found"),
           window(b, F, 3.6, 3.8, 2.4, 2.8, shutters=True, sill="quoin", lintel="quoin")]
    fieldstones(b, F, 0.4, ze, 10, avoid=ops)
    Bk = fs["back"]
    ops = [window(b, Bk, u, 3.8, 2.4, 2.8, shutters=True, sill="quoin", lintel="quoin") for u in (-3.5, 3.5)]
    fieldstones(b, Bk, 0.4, ze, 10, avoid=ops)
    L = fs["left"]
    ops = [window(b, L, 0, 3.8, 2.2, 2.8, shutters=True, sill="quoin", lintel="quoin")]
    fieldstones(b, L, 0.4, ze, 6, avoid=ops)
    fieldstones(b, fs["right"], 0.4, ze, 6, avoid=[(0, 4.0, 0, 20)])
    roof = gable_roof(b, "roof", 0, 0, hx, hy, ze, 20.4, axis="x", over=1.2, verge=0.9, t=0.8, kick=0.45,
                      gables={1: "stone", -1: "stone"}, sag=0.35, course=1.5)
    round_window(b, roof.gable_face(-1), 0, 13.6, 0.95)
    outside_chimney(b, hx + 1.3, 0, 23.0, 1)
    roof_moss(b, roof, [(-4.5, 3.2, 1.3), (2.2, 5.6, 1.0), (5.0, -2.4, 1.2), (-2.4, -5.2, 1.1), (-6.5, -1.5, 0.8)])
    woodpile(b, Matrix.Translation((-hx - 1.3, -1.5, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), 4.5, 3,
             log_len=2.0, r=0.42)
    bush(b, 1.0, hy + 1.6, 0.9, seed=7)
    bush(b, -hx - 0.5, hy + 0.8, 1.0, seed=11, flowers="flowers2")
    b.m.collider((2 * hx, 2 * hy, ze + 2), (0, 0, (ze - 2) / 2))
    return b.finish()


def village_cottage_c():
    """L-shaped weatherboarded cottage with a covered porch in the corner of the L and a bench by the door."""
    b = B("VillageCottageC", "House", seed=31, colors={"shutter": (150, 70, 60), "roof": G.shade(SHINGLE, 1.05),
                                                       "boards": (124, 146, 132)})
    z0, ze = 0.8, 9.2
    # Main wing x -10..10, y -8..1; front wing x 2..10, y -3.5..8.
    plinth(b, 0, -3.5, 10, 4.5, top=z0)
    plinth(b, 6, 2.25, 4, 5.75, top=z0, skip=("back",))
    body(b, "boards", 0, -3.5, 10, 4.5, z0, ze)
    body(b, "boards", 6, 2.25, 4, 5.75, z0, ze)
    Fm = Face((0, 1), 0, 20)
    Fb = Face((0, -8), 180, 20)
    Fl = Face((-10, -3.5), 90, 9)
    Fr = Face((10, 2.25), -90, 11.5)
    Fw = Face((6, 8), 0, 8)
    Fwl = Face((2, 4.5), 90, 7)
    Frm = Face((10, -5.75), -90, 4.5)
    clapboards(b, Fm, z0, ze, u0=-10, u1=2)
    for F in (Fb, Fl, Fr, Fw, Fwl, Frm):
        clapboards(b, F, z0, ze)
    corner_posts(b, 0, -3.5, 10, 4.5, z0 - 0.1, ze, which=((-1, 1), (-1, -1), (1, -1)))
    corner_posts(b, 6, 2.25, 4, 5.75, z0 - 0.1, ze, which=((-1, 1), (1, 1)))
    stroke(b["timber"], (2, 1, z0), (2, 1, ze), (0, 1, 0), 0.7, 0.7, bevel=0.06)
    door(b, Fm, -3.4, z0, w=4.0, h=7.0)
    window(b, Fm, -8.0, 3.8, 2.2, 2.8, shutters=True)
    window(b, Fw, 0, 3.6, 3.0, 3.0, shutters=True)
    window(b, Fr, 2.6, 3.8, 2.4, 2.8, shutters=True)
    window(b, Fwl, 0.6, 3.8, 2.0, 2.8)
    for u in (-5.0, 4.5):
        window(b, Fb, u, 3.8, 2.4, 2.8, shutters=True)
    window(b, Fl, 0, 3.8, 2.2, 2.8, shutters=True)
    roof = gable_roof(b, "roof", 0, -3.5, 10, 4.5, ze, 15.0, axis="x", over=1.2, verge=0.9, t=0.7,
                      gables={1: "boards", -1: "boards"}, course=1.5)
    wroof = gable_roof(b, "roof", 6, 2.25, 5.75, 4, ze, 14.4, axis="y", over=1.2, verge=1.0, t=0.7,
                       gables={1: "boards"}, ends=(1,), course=1.5)
    vent(b, wroof.gable_face(1), 0, 11.6, 1.4, 1.4)
    vent(b, roof.gable_face(-1), 0, 11.8, 1.4, 1.4)
    chimney(b, "brick", -6.5, -5.0, 12.0, 17.6, w=2.0, d=1.8, pots=1)
    # Porch: a plank deck in the corner of the L, posts, rails and a lean-to roof.
    b["planks"].box((12.0, 4.8, 0.4), (-4.0, 3.4, 0.62), bevel=0.06)
    b["found"].box((12.2, 5.0, 2.2), (-4.0, 3.4, -0.7), bevel=0.1)
    for x in (-9.6, -5.6, -1.2, 1.6):
        stroke(b["timber"], (x, 5.4, 0.8), (x, 5.4, 7.3), (0, 1, 0), 0.5, 0.5, bevel=0.05)
    stroke(b["timber"], (-10.0, 5.4, 7.2), (2.0, 5.4, 7.2), (0, 1, 0), 0.55, 0.45, bevel=0.05)
    for xa, xb in ((-9.6, -5.6),):
        for zz in (1.9, 3.1):
            stroke(b["timber"], (xa, 5.45, zz), (xb, 5.45, zz), (0, 1, 0), 0.24, 0.24, bevel=0.03)
        for k in range(1, 8):
            x = xa + (xb - xa) * k / 8
            stroke(b["planks"], (x, 5.45, 0.8), (x, 5.45, 3.1), (0, 1, 0), 0.2, 0.14)
    stroke(b["timber"], (-10.0, 1.2, 1.9), (-10.0, 5.4, 1.9), (1, 0, 0), 0.24, 0.24)
    stroke(b["timber"], (-10.0, 1.2, 3.1), (-10.0, 5.4, 3.1), (1, 0, 0), 0.24, 0.24)
    b["found"].box((4.2, 1.4, 0.45), (-3.4, 6.5, 0.22), bevel=0.08)
    shed_roof(b, "roof2", loc(-4.0, 1.0, "x"), -6.6, 6.6, (-0.6, 9.9), (5.4, 7.3), t=0.5, lip=0.2, course=1.4)
    bench(b, Fm, -6.8, n=0.8, length=3.4, z=0.8)
    lantern(b, Fm, -0.8, 7.0)
    for x, y, f in ((-9.0, 4.6, "flowers"), (0.8, 4.4, "flowers2")):
        b["pots"].lathe([(0.0, 0.0), (0.5, 0.0), (0.65, 0.9), (0.0, 0.9)], (x, y, 0.82), segments=10)
        bush(b, x, y + 0.0, 0.55, seed=int(x * 3 + 20), flowers=f)
    bush(b, 10.8, 7.0, 1.0, seed=6, flowers="flowers")
    barrel(b, 11.2, -1.0, 0.0, r=0.9, h=2.1)
    b.m.collider((20, 9, ze + 2), (0, -3.5, (ze - 2) / 2))
    b.m.collider((8, 7, ze + 2), (6, 4.5, (ze - 2) / 2))
    return b.finish()


def village_cottage_d():
    """Gable-fronted cottage with flower boxes on every window and a lean-to woodshed on its side."""
    b = B("VillageCottageD", "House", seed=41, colors={"roof": CLAY_ROOF, "ridge": G.shade(CLAY_ROOF, 0.62),
                                                        "shutter": (96, 130, 84)})
    hx, hy, z0, ze = 7.0, 8.0, 0.8, 9.0
    plinth(b, 0, 0, hx, hy, top=z0)
    body(b, "plaster", 0, 0, hx, hy, z0, ze)
    body(b, "stone", 0, 0, hx + 0.2, hy + 0.2, z0, 3.0, bevel=0.1)
    corner_posts(b, 0, 0, hx + 0.1, hy + 0.1, 3.0, ze, w=0.7)
    fs = faces(0, 0, hx, hy)
    F = fs["front"]
    door(b, F, 0, z0, w=4.0, h=7.2, arch=True, step="found")
    for u in (-4.3, 4.3):
        window(b, F, u, 3.8, 2.0, 3.0, shutters=True, box=True)
    F.beam(b["timber"], (-hx, ze - 0.25), (hx, ze - 0.25), 0.5, 0.3, n=0.15)
    for key in ("left", "right", "back"):
        Fx = fs[key]
        us = (-3.6, 3.6) if key != "back" else (0,)
        for u in us:
            window(b, Fx, u, 3.8, 2.2, 3.0, shutters=key != "left", box=key != "left")
        Fx.beam(b["timber"], (-Fx.L / 2, ze - 0.25), (Fx.L / 2, ze - 0.25), 0.5, 0.3, n=0.15)
    roof = gable_roof(b, "roof", 0, 0, hy, hx, ze, 17.2, axis="y", over=1.3, verge=1.1, t=0.7,
                      gables={1: "boards", -1: "plaster"}, course=1.5)
    gf = roof.gable_face(1)
    for k in range(-4, 5):
        u = k * 1.25
        top = 17.2 - 0.7 - abs(u) * roof.pitch - 0.2
        if top > ze + 0.4:
            gf.beam(b["timber"], (u, ze), (u, top), 0.22, 0.14, n=0.07, bevel=0.02)
    round_window(b, gf, 0, 12.6, 0.9)
    flowerbox(b, gf, 0, 11.3, 2.6, seed=9)
    gable_timber(b, roof.gable_face(-1), hx, ze, 17.2 - 0.7)
    chimney(b, "brick", 0, -5.2, 12.0, 19.6, w=2.0, d=1.8, pots=1)
    # The lean-to woodshed: posts, a sloping roof off the left wall, logs stacked inside and a chopping block.
    for y in (-6.5, 0.0, 6.5):
        stroke(b["timber"], (-hx - 4.6, y, -0.4), (-hx - 4.6, y, 5.6), (1, 0, 0), 0.5, 0.5, bevel=0.05)
        stroke(b["timber"], (-hx - 4.6, y, 4.2), (-hx - 2.6, y, 6.1), (0, 1, 0), 0.3, 0.3, bevel=0.03)
    stroke(b["timber"], (-hx - 4.6, -7.0, 5.5), (-hx - 4.6, 7.0, 5.5), (1, 0, 0), 0.5, 0.45, bevel=0.05)
    shed_roof(b, "roof2", loc(-hx, 0, "y"), -7.6, 7.6, (0.0, 8.0), (5.6, 5.0), t=0.55, lip=0.2, course=1.5)
    b["found"].box((4.6, 13.4, 0.4), (-hx - 2.4, 0, 0.0), bevel=0.1)
    woodpile(b, Matrix.Translation((-hx - 2.0, -3.4, 0.2)), 5.2, 5, log_len=2.6, r=0.45)
    woodpile(b, Matrix.Translation((-hx - 2.0, 3.0, 0.2)), 4.4, 4, log_len=2.6, r=0.45)
    b["logs"].cylinder(0.9, 0.95, (-hx - 4.0, 9.6, 0), (-hx - 4.0, 9.6, 1.6), segments=10)
    b["logend"].cylinder(0.8, 0.8, (-hx - 4.0, 9.6, 1.6), (-hx - 4.0, 9.6, 1.66), segments=10)
    stroke(b["timber"], (-hx - 4.0, 9.6, 1.5), (-hx - 3.2, 10.6, 3.0), (1, 0, 0), 0.16, 0.16)
    b["iron"].box((0.7, 0.12, 0.5), (-hx - 4.15, 9.85, 1.55), r=(0, 0, -50), bevel=0.02)
    bush(b, hx + 1.4, hy + 1.0, 1.0, seed=8, flowers="flowers")
    bush(b, -hx + 1.0, hy + 1.8, 0.8, seed=12, flowers="flowers2")
    b.m.collider((2 * hx, 2 * hy, ze + 2), (0, 0, (ze - 2) / 2))
    b.m.collider((4.8, 15.0, 8.0), (-hx - 2.4, 0, 3.0))
    return b.finish()


def village_longhouse():
    """A long, low log house under a huge steep roof, with crossed carved ridge-beam ends and a gabled entrance."""
    b = B("VillageLonghouse", "House", seed=51, colors={"roof": (124, 114, 100), "ridge": (78, 70, 62),
                                                         "paint": (150, 54, 46), "trim": (226, 214, 186),
                                                         "shutter": G.shade(PLANKS, 0.8)})
    hx, hy, z0, ze = 17.0, 6.0, 0.6, 7.4
    plinth(b, 0, 0, hx, hy, top=z0, out=0.6)
    log_walls(b, -hx, hx, -hy, hy, z0, ze, r=0.55)
    fs = faces(0, 0, hx + 0.5, hy + 0.5)
    F = fs["front"]
    for u in (-9.5, 9.5):
        window(b, F, u, 3.2, 1.8, 2.0, closed=True, frame="timber")
    for u in (-12.5, -5.0, 5.0, 12.5):
        shield(b, F, u, 4.4, 1.1)
    Bk = fs["back"]
    for u in (-10.0, 0.0, 10.0):
        window(b, Bk, u, 3.2, 1.8, 2.0, closed=u != 0.0)
    roof = gable_roof(b, "roof", 0, 0, hx, hy, ze, 19.8, axis="x", over=1.8, verge=1.5, t=0.9, kick=0.4, sag=0.9,
                      gables={1: "boards", -1: "boards"}, course=1.7)
    roof_moss(b, roof, [(-12.0, 2.5, 1.4), (-6.0, 4.2, 1.1), (9.5, 1.8, 1.5), (13.5, 4.4, 1.0), (-10.0, -3.5, 1.3),
                        (5.0, -2.2, 1.2), (12.0, -4.6, 1.0)], sag=(0.9, hx + 1.5))
    for sgn in (1, -1):
        gf = roof.gable_face(sgn)
        for k in range(-4, 5):
            u = k * 1.3
            top = 19.8 - 0.9 - abs(u) * roof.pitch - 0.2
            if top > ze + 0.5:
                gf.beam(b["timber"], (u, ze), (u, top), 0.24, 0.16, n=0.08, bevel=0.02)
        vent(b, gf, 0, 14.0, 1.2, 1.2)
        # Carved ridge-beam ends: the barge boards cross above the apex and curl into dragon heads.
        x = sgn * (hx + 1.5 - 0.2)
        for s in (1, -1):
            a = V(x, s * 0.25, 19.8 - 0.9 - 0.28)
            d = V(0, -s, roof.pitch).normalized()
            tip = a + d * 4.4
            stroke(b["timber"], a, tip, V(1, 0, 0), 0.62, 0.4, bevel=0.06)
            b["timber"].horn(tip - d * 0.2, d + V(0, -s * 0.6, 0.4), 2.2, 0.42, curve=(0, s * 1.2, -1.1), segments=7,
                             steps=6)
            b["timber"].ball((0.42, 0.7, 0.48), tip + V(0, -s * 0.3, 0.05), segments=8, rings=6)
            b["timber"].horn(tip + V(0, -s * 0.2, 0.3), V(0, s * 0.3, 1), 0.9, 0.16, curve=(0, s * 0.3, 0), segments=5,
                             steps=3)
        # The ridge beam pokes out past the gable too, carved into a knob.
        b["timber"].cylinder(0.4, 0.4, (sgn * (hx + 1.4), 0, 19.6), (sgn * (hx + 2.4), 0, 19.6), segments=8)
        b["timber"].ball(0.5, (sgn * (hx + 2.5), 0, 19.6), segments=8, rings=6)
    # Smoke louvre on the ridge.
    b["timber"].box((3.0, 2.2, 1.4), (2.0, 0, 19.3), bevel=0.08)
    for s in (1, -1):
        Face((2.0, s * 1.1), 0 if s > 0 else 180, 3.0).box(b["glass"], (2.2, 0.1, 0.7), (0, 0.02, 19.3))
    gable_roof(b, "roof2", 2.0, 0, 1.8, 1.6, 20.0, 21.5, axis="x", over=0.5, verge=0.4, t=0.4, lip=0.14, course=1.0,
               collide=False, barge=None)
    # Gabled entrance porch with a studded door.
    ey = hy + 0.5
    b["boards"].box((6.0, 3.6, 6.2), (0, ey + 1.8 - 0.5, z0 + 3.1), bevel=0.1)
    Fe = Face((0, ey + 3.1), 0, 6.0)
    battens(b, Fe, z0, z0 + 6.2, gap=1.0)
    for side in (-1, 1):
        battens(b, Face((side * 3.0, ey + 1.3), -90 * side, 3.6), z0, z0 + 6.2, gap=1.0)
    door(b, Fe, 0, z0, w=3.4, h=5.8, studs=True, step="found")
    gable_roof(b, "roof2", 0, 6.3, 3.3, 3.0, z0 + 6.2, 13.0, axis="y", over=0.8, verge=0.9, t=0.6, lip=0.2,
               course=1.4, gables={1: "boards"}, ends=(1,))
    antl = Face((0, ey + 3.1), 0, 6.0)
    antlers(b, antl, 0, 8.7, 0.7)
    woodpile(b, Matrix.Translation((10.0, -hy - 2.0, 0.0)), 7.0, 4, log_len=2.2, r=0.45)
    barrel(b, 4.2, hy + 1.8, 0.0, r=0.9, h=2.1)
    barrel(b, 5.9, hy + 1.3, 0.0, r=0.8, h=1.8)
    b.m.collider((2 * hx + 2, 2 * hy + 1.2, ze + 2), (0, 0, (ze - 2) / 2))
    b.m.collider((6, 3.6, 7), (0, ey + 1.3, 3.5))
    return b.finish()


def village_two_story():
    """A narrow two-storey house: stone ground floor, a close-studded jettied upper floor and a steep front gable."""
    b = B("VillageTwoStory", "House", seed=61, colors={"roof": SLATE_ROOF, "ridge": G.shade(SLATE_ROOF, 0.66),
                                                        "shutter": (132, 70, 64)})
    hx, hy, z1, z2, jet = 6.0, 7.0, 11.0, 21.0, 1.5
    body(b, "stone", 0, 0, hx, hy, -2.0, z1)
    b["found"].box((2 * hx + 0.8, 2 * hy + 0.8, 2.6), (0, 0, -0.9), bevel=0.15)
    quoins(b, 0, 0, hx, hy, 0.4, z1)
    ux, uy0, uy1 = hx + 0.5, -hy, hy + jet
    ucy, uhy = (uy0 + uy1) / 2, (uy1 - uy0) / 2
    body(b, "plaster", 0, ucy, ux, uhy, z1, z2)
    corner_posts(b, 0, ucy, ux, uhy, z1, z2, w=0.75)
    fs = faces(0, 0, hx, hy)
    F = fs["front"]
    door(b, F, -2.2, 0.4, w=4.0, h=7.4, stone_arch="quoin", step="found")
    window(b, F, 3.2, 3.6, 2.2, 3.0, shutters=True, sill="quoin", lintel="quoin")
    fieldstones(b, F, 0.4, z1, 5, avoid=[(-2.2, 6.4, 0, 9), (3.2, 4.0, 3, 7)])
    for key in ("left", "right", "back"):
        Fx = fs[key]
        u = 0.0 if key == "back" else -2.0
        ops = [window(b, Fx, u, 3.6, 2.2, 3.0, sill="quoin", lintel="quoin")]
        fieldstones(b, Fx, 0.4, z1, 6, avoid=ops)
    jetty(b, F, z1, jet, brackets=3.0)
    for side, key in ((1, "right"), (-1, "left")):
        jetty(b, fs[key], z1, 0.5, brackets=4.6, spacing=1.6)
    uf = faces(0, ucy, ux, uhy)
    Fu = uf["front"]
    ops = [window(b, Fu, u, z1 + 2.4, 2.4, 3.4, box=True, diamond=True, mull=False) for u in (-3.2, 3.2)]
    tudor(b, Fu, z1, z2, ops, style="close")
    for key in ("left", "right"):
        ops = [window(b, uf[key], u, z1 + 2.6, 2.2, 3.2) for u in (-3.5, 3.5)]
        tudor(b, uf[key], z1, z2, ops, style="close")
    ops = [window(b, uf["back"], 0, z1 + 2.6, 2.4, 3.2)]
    tudor(b, uf["back"], z1, z2, ops, style="close")
    zr = 32.4
    roof = gable_roof(b, "roof", 0, ucy, uhy, ux, z2, zr, axis="y", over=1.1, verge=1.2, t=0.8, kick=0.35,
                      gables={1: "plaster", -1: "plaster"}, course=1.5)
    for sgn in (1, -1):
        gf = roof.gable_face(sgn)
        gable_timber(b, gf, ux, z2, zr - 0.8)
    window(b, roof.gable_face(1), 0, z2 + 2.0, 1.8, 2.4)
    # A small shingled hood over the door.
    for s in (-1, 1):
        stroke(b["timber"], (-2.2 + s * 2.6, hy + 0.1, 6.8), (-2.2 + s * 2.6, hy + 1.6, 8.6), (1, 0, 0), 0.3, 0.3,
               bevel=0.04)
    shed_roof(b, "roof2", Matrix.Translation((-2.2, hy, 0)), -3.3, 3.3, (0.0, 9.9), (2.2, 8.7), t=0.45, lip=0.16,
              course=1.1, collide=False)
    lantern(b, F, 0.6, 7.6)
    # Tall brick chimney up the right side wall.
    chimney(b, "brick", hx + 1.1, -3.0, -1.6, zr + 0.6, w=1.8, d=2.4, pots=2, course=1.0)
    b["pots"].lathe([(0.0, 0.0), (0.55, 0.0), (0.7, 1.0), (0.0, 1.0)], (-hx - 0.2, hy + 1.4, 0.0), segments=10)
    bush(b, -hx - 0.2, hy + 1.4, 0.7, seed=4, flowers="flowers")
    bush(b, hx + 0.8, hy + 0.6, 0.9, seed=6, flowers="flowers2")
    b.m.collider((2 * hx, 2 * hy, z1 + 2), (0, 0, (z1 - 2) / 2))
    b.m.collider((2 * ux, 2 * uhy, z2 - z1), (0, ucy, (z1 + z2) / 2))
    b.m.collider((2.4, 3.0, zr + 3), (hx + 1.1, -3.0, (zr + 3) / 2 - 1))
    return b.finish()


def work_shed():
    """An open-fronted tool and wood shed with a workbench, tools on the wall, a saw horse and a log pile."""
    b = B("WorkShed", "House", seed=131)
    hx, hy = 6.5, 4.0
    b["found"].box((2 * hx + 0.6, 2 * hy + 0.6, 2.3), (0, 0, -0.95), bevel=0.12)
    b["planks"].box((2 * hx, 2 * hy, 0.3), (0, 0, 0.3), bevel=0.05)
    zf, zb = 9.0, 7.0
    # Back wall and the two side walls (their tops follow the roof).
    b["boards"].box((2 * hx, 0.6, zb), (0, -hy + 0.3, zb / 2), bevel=0.06)
    for s in (-1, 1):
        prism(b["boards"], [(-hy, 0.0), (hy - 0.6, 0.0), (hy - 0.6, zf - 0.5), (-hy, zb)], s * hx - 0.3, s * hx + 0.3,
              lambda yy, zz, xx: V(xx, yy, zz))
    Bk = Face((0, -hy), 180, 2 * hx)
    battens(b, Bk, 0.4, zb, gap=1.1)
    for s in (-1, 1):
        battens(b, Face((s * (hx + 0.3), 0), -90 * s, 2 * hy), 0.4, zb, gap=1.1, u0=-hy + 0.3, u1=hy - 0.8)
    for s in (-1, 1):
        stroke(b["timber"], (s * (hx - 0.1), hy - 0.4, -0.5), (s * (hx - 0.1), hy - 0.4, zf - 0.4), (0, 1, 0), 0.6,
               0.6, bevel=0.06)
    stroke(b["timber"], (-hx - 0.4, hy - 0.4, zf - 0.6), (hx + 0.4, hy - 0.4, zf - 0.6), (0, 1, 0), 0.6, 0.5,
           bevel=0.06)
    for s in (-1, 1):
        stroke(b["timber"], (s * (hx - 0.1), hy - 0.4, zf - 2.4), (s * (hx - 2.0), hy - 0.4, zf - 0.6), (0, 1, 0),
               0.32, 0.3, bevel=0.03)
    shed_roof(b, "roof", Matrix.Rotation(0, 4, "Z"), -hx - 0.9, hx + 0.9, (hy + 1.2, zf + 0.5), (-hy - 1.3, zb - 0.6),
              t=0.55, lip=0.2, course=1.5)
    # Workbench and shelf on the back wall, tools hanging above.
    Fi = Face((0, -hy + 0.6), 0, 2 * hx)
    Fi.box(b["planks"], (8.0, 1.8, 0.35), (-1.0, 0.9, 3.2), bevel=0.05)
    for u in (-4.6, 2.6):
        for nn in (0.3, 1.5):
            Fi.box(b["timber"], (0.35, 0.35, 3.0), (u, nn, 1.55), bevel=0.04)
    Fi.box(b["timber"], (7.6, 1.2, 0.25), (-1.0, 0.9, 1.0), bevel=0.03)
    Fi.box(b["iron"], (0.7, 0.6, 0.6), (2.0, 1.6, 3.65), bevel=0.04)
    Fi.box(b["planks"], (5.0, 0.9, 0.22), (-2.0, 0.45, 6.3), bevel=0.03)
    for k, u in enumerate((-3.8, -2.9, -1.0, 0.0)):
        b["pots"].lathe([(0.0, 0.0), (0.3, 0.0), (0.36, 0.5), (0.2, 0.75), (0.0, 0.75)], Fi.p(u, 0.45, 6.41),
                        segments=8)
    # saw
    Fi.plate(b["iron"], [(-1.6, -0.35), (1.0, -0.3), (1.0, 0.3), (-1.6, 0.15)], 0.06, u=-3.2, n=0.15, z=4.7)
    Fi.box(b["timber"], (0.6, 0.2, 0.9), (-1.95, 0.15, 4.75), bevel=0.05)
    # axe
    Fi.beam(b["timber"], (0.8, 3.9), (0.8, 6.2), 0.22, 0.2, n=0.15)
    Fi.plate(b["iron"], [(0, -0.35), (0.8, -0.6), (0.9, 0.5), (0, 0.3)], 0.12, u=0.85, n=0.18, z=5.85)
    # hammer, shovel
    Fi.beam(b["timber"], (2.4, 4.2), (2.4, 5.9), 0.18, 0.18, n=0.15)
    Fi.box(b["iron"], (0.9, 0.3, 0.35), (2.4, 0.18, 5.9), bevel=0.05)
    Fi.beam(b["timber"], (4.4, 1.0), (4.6, 6.2), 0.2, 0.2, n=0.2)
    Fi.plate(b["iron"], [(-0.55, 0.0), (0.55, 0.0), (0.5, 1.3), (0, 1.6), (-0.5, 1.3)], 0.1, u=4.38, n=0.25, z=0.4)
    b["iron"].torus(0.6, 0.1, Fi.p(-4.8, 0.18, 5.3), r=(90, 0, 0), segments=12, sides=4)
    # Outside: saw horse with a log, a log pile, a chopping block.
    for s in (-1, 1):
        for d in (-1, 1):
            stroke(b["timber"], (2.6 + s * 1.3, hy + 3.4 + d * 0.6, 0.0), (2.6 + s * 1.3, hy + 3.4, 2.4), (1, 0, 0),
                   0.22, 0.22, bevel=0.03)
    stroke(b["timber"], (1.0, hy + 3.4, 2.4), (4.2, hy + 3.4, 2.4), (0, 1, 0), 0.32, 0.32, bevel=0.03)
    b["logs"].cylinder(0.55, 0.55, (0.0, hy + 3.4, 2.95), (5.4, hy + 3.4, 2.95), segments=10)
    b["logend"].cylinder(0.47, 0.47, (5.38, hy + 3.4, 2.95), (5.45, hy + 3.4, 2.95), segments=10)
    b["logend"].cylinder(0.47, 0.47, (-0.05, hy + 3.4, 2.95), (0.02, hy + 3.4, 2.95), segments=10)
    woodpile(b, Matrix.Translation((-hx - 2.0, 0.5, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), 6.0, 4, log_len=2.4,
             r=0.45)
    b["logs"].cylinder(0.95, 1.0, (-3.0, hy + 3.0, 0), (-3.0, hy + 3.0, 1.7), segments=10)
    b["logend"].cylinder(0.85, 0.85, (-3.0, hy + 3.0, 1.7), (-3.0, hy + 3.0, 1.76), segments=10)
    stroke(b["timber"], (-3.0, hy + 3.0, 1.6), (-2.2, hy + 4.0, 3.1), (1, 0, 0), 0.16, 0.16)
    b["iron"].box((0.7, 0.12, 0.5), (-3.15, hy + 3.25, 1.65), r=(0, 0, -50), bevel=0.02)
    # A grindstone on its frame.
    gx, gy = hx + 2.0, 1.5
    b["quoin"].cylinder(1.1, 1.1, (gx - 0.25, gy, 2.1), (gx + 0.25, gy, 2.1), segments=16)
    for s in (-1, 1):
        stroke(b["timber"], (gx + s * 0.55, gy - 0.8, 0), (gx + s * 0.55, gy, 2.2), (1, 0, 0), 0.22, 0.22)
        stroke(b["timber"], (gx + s * 0.55, gy + 0.8, 0), (gx + s * 0.55, gy, 2.2), (1, 0, 0), 0.22, 0.22)
    b["iron"].cylinder(0.1, 0.1, (gx - 0.9, gy, 2.1), (gx + 1.0, gy, 2.1), segments=6)
    stroke(b["iron"], (gx + 1.0, gy, 2.1), (gx + 1.0, gy + 0.5, 1.5), (1, 0, 0), 0.1, 0.1)
    b.m.collider((2 * hx, 2 * hy, zb), (0, 0, zb / 2))
    return b.finish()


# --------------------------------------------------------------------------------------------------------------------
# Farm


def farm_house():
    """A farmhouse with a deep front porch and a lower storage wing with big doors."""
    b = B("FarmHouse", "Farm", seed=71, colors={"shutter": (88, 110, 140)})
    # Main house x -13..4, y -7..5; storage wing x 4..13, y -7..3; porch y 5..9.
    mcx, mcy, mhx, mhy = -4.5, -1.0, 8.5, 6.0
    scx, scy, shx, shy = 8.5, -2.0, 4.5, 5.0
    ze = 10.0
    body(b, "stone", mcx, mcy, mhx, mhy, -2.0, ze)
    b["found"].box((2 * mhx + 0.8, 2 * mhy + 0.8, 2.6), (mcx, mcy, -0.9), bevel=0.15)
    quoins(b, mcx, mcy, mhx, mhy, 0.4, ze, which=((-1, 1), (-1, -1), (1, 1)))
    fm = faces(mcx, mcy, mhx, mhy)
    F = fm["front"]
    ops = [door(b, F, 0, 0.9, w=4.2, h=7.2),
           window(b, F, -5.4, 3.6, 2.6, 3.0, shutters=True, sill="quoin", lintel="quoin"),
           window(b, F, 5.0, 3.6, 2.6, 3.0, shutters=True, sill="quoin", lintel="quoin")]
    fieldstones(b, F, 0.4, ze, 8, avoid=ops)
    ops = [window(b, fm["back"], u, 3.6, 2.4, 3.0, shutters=True, sill="quoin", lintel="quoin") for u in (-4, 4)]
    fieldstones(b, fm["back"], 0.4, ze, 9, avoid=ops)
    ops = [window(b, fm["left"], 0, 3.6, 2.4, 3.0, shutters=True, sill="quoin", lintel="quoin")]
    fieldstones(b, fm["left"], 0.4, ze, 6, avoid=ops)
    roof = gable_roof(b, "roof", mcx, mcy, mhx, mhy, ze, 19.4, axis="x", over=1.3, verge=1.0, t=0.75,
                      gables={1: "boards", -1: "boards"}, course=1.6)
    for sgn in (1, -1):
        gf = roof.gable_face(sgn)
        battens(b, gf, ze, ze + 0.1, gap=10)  # keeps a trim line under the gable
    gl = roof.gable_face(-1)
    window(b, gl, 0, 12.0, 2.0, 2.4, shutters=True)
    dormer(b, roof, -5.0, w=3.8, h=4.0, wall="plaster")
    chimney(b, "stone2", -9.5, -2.5, 14.0, 22.0, w=2.4, d=2.2, cap="quoin", pots=2)
    # Storage wing: plank walls, big double doors, a lower roof.
    plinth(b, scx, scy, shx, shy, top=0.8, skip=("left",))
    body(b, "boards", scx, scy, shx, shy, 0.8, 7.6)
    fsw = faces(scx, scy, shx, shy)
    for key in ("front", "right", "back"):
        battens(b, fsw[key], 0.8, 7.6, gap=1.2)
    corner_posts(b, scx, scy, shx, shy, 0.7, 7.6, which=((1, 1), (1, -1)))
    Fs = fsw["front"]
    door(b, Fs, 0, 0.8, w=5.4, h=6.2, double=True, planks=6)
    for s in (-1, 1):
        Fs.beam(b["timber"], (s * 2.6, 1.2), (s * 0.2, 6.6), 0.3, 0.12, n=0.42, bevel=0.02)
    gable_roof(b, "roof2", scx, scy, shx, shy, 7.6, 13.4, axis="x", over=1.1, verge=0.9, t=0.6, ends=(1,),
               gables={1: "boards"}, course=1.4)
    vent(b, Face((scx + shx, scy), -90, 2 * shy), 0, 9.6, 1.4, 1.4)
    for x, y in ((scx + 3.6, scy + shy + 1.2), (scx + 2.4, scy + shy + 1.5)):
        sack(b, x, y, 0, 1.0)
    barrel(b, scx + shx + 1.2, scy + 2.0, 0.0)
    barrel(b, scx + shx + 1.3, scy + 0.1, 0.0, r=0.8, h=1.8)
    crate(b, scx - 2.8, scy + shy + 1.4, 0.0, 1.6, rz=12)
    # Porch: deck, posts, railings, steps and a lean-to roof off the main wall.
    py0, py1 = mcy + mhy, mcy + mhy + 4.0
    b["planks"].box((2 * mhx - 0.6, 4.0, 0.4), (mcx, (py0 + py1) / 2, 0.75), bevel=0.06)
    b["found"].box((2 * mhx - 0.4, 4.2, 2.6), (mcx, (py0 + py1) / 2, -0.75), bevel=0.1)
    xs = [mcx - mhx + 0.6, mcx - 4.2, mcx - 1.6, mcx + 1.6, mcx + 4.2, mcx + mhx - 0.6]
    for x in xs:
        stroke(b["timber"], (x, py1 - 0.4, 0.9), (x, py1 - 0.4, 7.4), (0, 1, 0), 0.5, 0.5, bevel=0.05)
    stroke(b["timber"], (mcx - mhx + 0.2, py1 - 0.4, 7.3), (mcx + mhx - 0.2, py1 - 0.4, 7.3), (0, 1, 0), 0.55, 0.45,
           bevel=0.05)
    for xa, xb in ((xs[0], xs[1]), (xs[1], xs[2]), (xs[3], xs[4]), (xs[4], xs[5])):
        for zz in (1.9, 3.2):
            stroke(b["timber"], (xa, py1 - 0.4, zz), (xb, py1 - 0.4, zz), (0, 1, 0), 0.24, 0.24, bevel=0.03)
        for k in range(1, 6):
            x = xa + (xb - xa) * k / 6
            stroke(b["planks"], (x, py1 - 0.4, 0.95), (x, py1 - 0.4, 3.2), (0, 1, 0), 0.2, 0.14)
    steps(b, Face((mcx, py1), 0, 3), 0, 0.0, 0.95, 3.0, 2, key="found", run=0.7)
    shed_roof(b, "roof2", loc(mcx, py0, "x"), -mhx - 0.4, mhx + 0.4, (-0.4, 10.2), (4.4, 7.6), t=0.5, lip=0.2,
              course=1.4)
    bench(b, F, -2.6, n=0.9, length=3.0, z=0.9)
    lantern(b, F, 2.8, 7.1)
    bush(b, mcx - mhx - 1.0, py1 - 0.5, 1.0, seed=3, flowers="flowers")
    # A cart wheel leaning on the storage wall.
    Fsr = fsw["right"]
    b["timber"].torus(1.3, 0.18, Fsr.p(-2.2, 0.35, 1.3), r=(80, 0, Fsr.rz), segments=16, sides=5)
    for k in range(4):
        a = math.pi * k / 4
        stroke(b["timber"], Fsr.p(-2.2 + math.cos(a) * 1.25, 0.35, 1.3 + math.sin(a) * 1.25),
               Fsr.p(-2.2 - math.cos(a) * 1.25, 0.35, 1.3 - math.sin(a) * 1.25), Fsr.N, 0.14, 0.12)
    b.m.collider((2 * mhx, 2 * mhy, ze + 2), (mcx, mcy, (ze - 2) / 2))
    b.m.collider((2 * shx, 2 * shy, 9.6), (scx, scy, 3.8))
    b.m.collider((2 * mhx, 4.0, 1.0), (mcx, (py0 + py1) / 2, 0.45))
    return b.finish()


def barn():
    """A big red barn: board-and-batten walls, a gambrel roof, double doors, a hayloft door with a hoist, a cupola."""
    b = B("Barn", "Farm", seed=81, colors={"paint": (150, 66, 52), "trim": (236, 226, 204),
                                            "roof": G.shade(SHINGLE, 0.82), "ridge": G.shade(SHINGLE, 0.55)})
    hx, hy, z0, ze = 11.0, 15.0, 0.8, 12.0
    zr = 27.0
    plinth(b, 0, 0, hx, hy, top=z0)
    body(b, "paint", 0, 0, hx, hy, z0, ze)
    fs = faces(0, 0, hx, hy)
    for key, F in fs.items():
        battens(b, F, z0, ze, key="paint", gap=1.3, u0=-F.L / 2 + 0.6, u1=F.L / 2 - 0.6)
        F.beam(b["trim"], (-F.L / 2, ze - 0.3), (F.L / 2, ze - 0.3), 0.6, 0.3, n=0.3)
        F.beam(b["trim"], (-F.L / 2, z0 + 0.25), (F.L / 2, z0 + 0.25), 0.5, 0.3, n=0.3)
    corner_posts(b, 0, 0, hx, hy, z0 - 0.1, ze, key="trim", w=0.9)
    roof = gable_roof(b, "roof", 0, 0, hy, hx, ze, zr, axis="y", over=1.2, verge=1.0, t=0.75, knee=(0.5, 0.3),
                      gables={1: "paint", -1: "paint"}, barge="trim", course=1.7)
    F = fs["front"]
    # Big double doors with white frames and X braces, on a track.
    dw, dh = 4.6, 9.4
    for s in (-1, 1):
        cu = s * dw / 2
        F.box(b["paint"], (dw - 0.1, 0.3, dh), (cu, 0.15, z0 + dh / 2), bevel=0.04)
        for k in range(-1, 2):
            F.box(b["paint"], (0.24, 0.12, dh - 0.2), (cu + k * dw / 3, 0.34, z0 + dh / 2))
        for a, c in (((cu - dw / 2, z0), (cu + dw / 2, z0)), ((cu - dw / 2, z0 + dh), (cu + dw / 2, z0 + dh)),
                     ((cu - dw / 2, z0), (cu - dw / 2, z0 + dh)), ((cu + dw / 2, z0), (cu + dw / 2, z0 + dh)),
                     ((cu - dw / 2, z0 + dh / 2), (cu + dw / 2, z0 + dh / 2)),
                     ((cu - dw / 2, z0), (cu + dw / 2, z0 + dh / 2)), ((cu - dw / 2, z0 + dh / 2), (cu + dw / 2, z0)),
                     ((cu - dw / 2, z0 + dh / 2), (cu + dw / 2, z0 + dh)), ((cu - dw / 2, z0 + dh), (cu + dw / 2, z0 + dh / 2))):
            F.beam(b["trim"], a, c, 0.36, 0.16, n=0.42, bevel=0.03)
        b["iron"].torus(0.3, 0.07, F.p(s * 0.6, 0.6, z0 + 4.6), r=(90, 0, 0), segments=10, sides=4)
    F.beam(b["iron"], (-2 * dw - 0.5, z0 + dh + 0.55), (2 * dw * 0.6, z0 + dh + 0.55), 0.24, 0.24, n=0.45)
    for u in (-dw * 1.5, -dw * 0.5, dw * 0.5, dw * 1.2):
        b["iron"].cylinder(0.24, 0.24, F.p(u, 0.4, z0 + dh + 0.3), F.p(u, 0.62, z0 + dh + 0.3), segments=8)
    # Hayloft door: open, hay inside, the two leaves swung back, a hoist beam above.
    gf = roof.gable_face(1)
    hz = ze + 2.0
    gf.box(b["glass"], (4.2, 0.12, 4.4), (0, 0.06, hz + 2.2))
    for s in (-1, 1):
        gf.box(b["trim"], (0.4, 0.5, 4.8), (s * 2.3, 0.25, hz + 2.2), bevel=0.04)
        gf.box(b["paint"], (2.1, 0.25, 4.2), (s * 3.6, 0.2, hz + 2.2), bevel=0.04)
        gf.beam(b["trim"], (s * 2.6, hz + 0.1), (s * 4.6, hz + 4.3), 0.3, 0.14, n=0.4)
    gf.box(b["trim"], (5.0, 0.5, 0.4), (0, 0.25, hz + 4.6), bevel=0.04)
    gf.box(b["trim"], (5.0, 0.7, 0.4), (0, 0.3, hz - 0.15), bevel=0.04)
    for k in range(5):
        blob(b["hay"], gf.p(-1.6 + k * 0.8, 0.3 + b.r(0.2), hz + 0.4 + b.r(0.15)), (0.6, 0.55, 0.5), seed=k + 2)
    for k in range(3):
        b["hay"].box((1.4, 1.0, 0.9), gf.p(-1.2 + k * 1.25, -0.4, hz + 1.0 + (k % 2) * 0.9), r=(0, 0, 8 * k),
                     bevel=0.15)
    hb0, hb1 = gf.p(0, -1.0, zr - 2.6), gf.p(0, 2.6, zr - 2.6)
    stroke(b["timber"], hb0, hb1, V(0, 0, 1), 0.6, 0.6, bevel=0.06)
    b["iron"].torus(0.32, 0.08, gf.p(0, 2.2, zr - 3.15), r=(0, 90, 90), segments=10, sides=4)
    b["cloth2"].cylinder(0.07, 0.07, gf.p(-0.15, 2.2, zr - 3.4), gf.p(-0.15, 2.2, hz + 1.6), segments=5)
    b["cloth2"].cylinder(0.07, 0.07, gf.p(0.15, 2.2, zr - 3.4), gf.p(0.15, 2.2, hz + 5.0), segments=5)
    b["iron"].torus(0.25, 0.06, gf.p(-0.15, 2.2, hz + 1.35), r=(90, 0, 0), segments=8, sides=4)
    # Small windows down the sides, louvred vents in the back gable.
    for key in ("left", "right"):
        Fx = fs[key]
        for u in (-9.0, -3.0, 3.0, 9.0):
            window(b, Fx, u, 6.0, 1.8, 1.8, curtains=False, frame="trim", sill="trim")
    vent(b, roof.gable_face(-1), 0, 17.0, 2.4, 2.4, key="trim")
    Bk = fs["back"]
    door(b, Bk, 0, z0, w=4.0, h=7.0, frame="trim")
    # Cupola with a weathervane on the ridge.
    cz = zr - 0.3
    b["paint"].box((3.0, 3.0, 2.6), (0, 0, cz + 1.3), bevel=0.08)
    for k in range(4):
        Fc = Face(V(0, 0, 0) + V(-math.sin(math.radians(90 * k)), math.cos(math.radians(90 * k)), 0) * 1.5, 90 * k, 3.0)
        vent(b, Fc, 0, cz + 1.3, 1.6, 1.5, key="trim")
    corner_posts(b, 0, 0, 1.5, 1.5, cz, cz + 2.6, key="trim", w=0.4)
    hip_roof(b, "roof2", 0, 0, 1.5, 1.5, cz + 2.6, cz + 4.8, over=0.6, t=0.4, lip=0.14, course=1.0, collide=False)
    ir = b["iron"]
    ir.cylinder(0.07, 0.07, (0, 0, cz + 4.6), (0, 0, cz + 7.6), segments=6)
    ir.ball(0.2, (0, 0, cz + 5.0), segments=8, rings=5)
    stroke(ir, (0, -1.2, cz + 7.0), (0, 1.2, cz + 7.0), (1, 0, 0), 0.08, 0.08)
    ir.plate([(-0.6, 0), (0.0, 0.5), (0.6, 0), (0.0, -0.1)], 0.06, at=(0, 1.3, cz + 7.0), r=(0, 0, 90))
    ir.plate([(-0.5, -0.3), (0.5, -0.3), (0.5, 0.35), (-0.5, 0.35)], 0.06, at=(0, -1.3, cz + 7.0), r=(0, 0, 90))
    ir.plate([(-0.7, 0.0), (-0.2, 0.0), (0.3, 0.4), (0.7, 0.9), (0.5, 0.2), (0.2, 0.0), (0.4, 0.0), (0.0, -0.1),
              (-0.5, 0.6)], 0.08, at=(0, 0, cz + 7.7), r=(0, 0, 90))
    # Hay bales and a trough along the right side.
    for (x, y, z, rz) in ((hx + 1.8, 6.0, 0, 90), (hx + 1.8, 8.8, 0, 90), (hx + 1.8, 7.4, 1.3, 85),
                          (hx + 1.6, -6.0, 0, 95)):
        hay_bale(b, x, y, z, rz)
    b["planks"].box((1.4, 4.0, 1.2), (hx + 1.6, -1.0, 0.6), bevel=0.08)
    b["water"].box((1.0, 3.6, 0.1), (hx + 1.6, -1.0, 1.1))
    b.m.collider((2 * hx, 2 * hy, ze + 2), (0, 0, (ze - 2) / 2))
    return b.finish()


def granary():
    """A raised plank granary on mushroom-shaped staddle stones, with detached steps (so rats can't climb in)."""
    b = B("Granary", "Farm", seed=91, colors={"roof": MOSSY_ROOF, "ridge": G.shade(MOSSY_ROOF, 0.62),
                                               "boards": (172, 134, 92)})
    hx, hy, zf, ze = 5.0, 4.0, 3.4, 9.8
    for x in (-4.2, 0.0, 4.2):
        for y in (-3.2, 3.2):
            b["found"].lathe([(0.0, -1.0), (0.85, -1.0), (0.75, 0.0), (0.45, 1.9), (0.42, 2.2), (0.0, 2.2)],
                             (x, y, 0), segments=10)
            b["quoin"].lathe([(0.0, 0.0), (0.7, 0.0), (1.25, 0.18), (1.3, 0.38), (1.05, 0.58), (0.0, 0.62)],
                             (x, y, 2.05), segments=12)
    tk = b["timber"]
    for y in (-3.2, 3.2):
        stroke(tk, (-hx - 0.5, y, 2.95), (hx + 0.5, y, 2.95), (0, 1, 0), 0.6, 0.6, bevel=0.06)
    for x in (-4.2, 0.0, 4.2):
        stroke(tk, (x, -hy - 0.4, 3.35), (x, hy + 0.4, 3.35), (1, 0, 0), 0.5, 0.5, bevel=0.05)
    b["planks"].box((2 * hx + 0.6, 2 * hy + 0.6, 0.4), (0, 0, zf + 0.0), bevel=0.06)
    body(b, "boards", 0, 0, hx, hy, zf, ze)
    fs = faces(0, 0, hx, hy)
    for key, F in fs.items():
        battens(b, F, zf + 0.2, ze, gap=1.0, u0=-F.L / 2 + 0.5, u1=F.L / 2 - 0.5)
        F.beam(tk, (-F.L / 2, zf + 2.9), (F.L / 2, zf + 2.9), 0.4, 0.3, n=0.3)
    corner_posts(b, 0, 0, hx, hy, zf, ze, w=0.75)
    F = fs["front"]
    door(b, F, 0, zf + 0.2, w=3.2, h=5.0, planks=4)
    for key in ("left", "right"):
        vent(b, fs[key], 0, ze - 2.0, 1.6, 1.0)
    hip_roof(b, "roof", 0, 0, hx, hy, ze, 15.6, axis="x", over=1.4, t=0.7, ratio=1.0, course=1.5, flare=0.5)
    b["iron"].cylinder(0.08, 0.02, (0, 0, 15.6), (0, 0, 17.6), segments=6)
    b["iron"].ball(0.3, (0, 0, 16.4), segments=8, rings=6)
    # Detached steps up to (but not touching) the door.
    for s in (-1, 1):
        stroke(tk, (s * 1.5, hy + 4.4, 0.0), (s * 1.5, hy + 0.9, 3.0), (1, 0, 0), 0.4, 0.3, bevel=0.04)
    for k in range(4):
        f = (k + 0.5) / 4
        b["planks"].box((3.2, 0.9, 0.22), (0, hy + 4.4 - 3.5 * f, 3.0 * f + 0.1), bevel=0.04)
    b["found"].box((3.6, 1.2, 0.4), (0, hy + 4.6, 0.0), bevel=0.1)
    for x, y in ((-hx - 1.0, 2.2), (-hx - 1.6, 0.8), (-hx - 0.9, -0.6)):
        sack(b, x, y, 0.0, 1.0)
    sack(b, -hx - 1.3, 1.5, 1.2, 0.85)
    b.m.collider((2 * hx + 1, 2 * hy + 1, ze), (0, 0, ze / 2))
    return b.finish()


def stable():
    """An open-fronted stable with three stalls, hay racks, half gates and a trough."""
    b = B("Stable", "Farm", seed=101, colors={"roof": (124, 114, 100), "ridge": (78, 70, 62),
                                              "planks": (178, 140, 96)})
    hx, hy, ze, zr = 12.0, 6.0, 8.6, 15.4
    b["found"].box((2 * hx + 0.8, 2 * hy + 0.8, 2.2), (0, 0, -1.0), bevel=0.12)
    b["hay"].box((2 * hx - 0.6, 2 * hy - 0.8, 0.2), (0, -0.2, 0.12), bevel=0.06)
    bd = b["boards"]
    bd.box((2 * hx, 0.6, ze), (0, -hy + 0.3, ze / 2), bevel=0.06)
    for s in (-1, 1):
        bd.box((0.6, 2 * hy, ze), (s * (hx - 0.3), 0, ze / 2), bevel=0.06)
        battens(b, Face((s * hx, 0), -90 * s, 2 * hy), 0.2, ze, gap=1.1)
    battens(b, Face((0, -hy), 180, 2 * hx), 0.2, ze, gap=1.1)
    tk = b["timber"]
    for x in (-hx + 0.3, -4.0, 4.0, hx - 0.3):
        stroke(tk, (x, hy - 0.3, -0.5), (x, hy - 0.3, ze), (0, 1, 0), 0.65, 0.65, bevel=0.06)
        stroke(tk, (x, hy - 0.3, ze - 2.0), (x + (1.6 if x < hx - 1 else -1.6), hy - 0.3, ze - 0.4), (0, 1, 0), 0.32,
               0.3, bevel=0.03)
        if -hx + 1 < x < hx - 1:
            stroke(tk, (x - 1.6, hy - 0.3, ze - 0.4), (x, hy - 0.3, ze - 2.0), (0, 1, 0), 0.32, 0.3, bevel=0.03)
    stroke(tk, (-hx, hy - 0.3, ze - 0.3), (hx, hy - 0.3, ze - 0.3), (0, 1, 0), 0.6, 0.6, bevel=0.06)
    # Stall partitions.
    for x in (-4.0, 4.0):
        b["planks"].box((0.4, 2 * hy - 1.0, 5.0), (x, -0.5, 2.5), bevel=0.05)
        stroke(tk, (x, -hy + 0.6, 5.1), (x, hy - 0.6, 5.1), (1, 0, 0), 0.4, 0.5, bevel=0.04)
    # Half gates across each stall.
    for xc in (-8.0, 0.0, 8.0):
        for zz in (1.2, 2.4, 3.6):
            stroke(b["planks"], (xc - 3.6, hy - 0.2, zz), (xc + 3.6, hy - 0.2, zz), (0, 1, 0), 0.5, 0.18, bevel=0.03)
        stroke(b["planks"], (xc - 3.4, hy - 0.05, 1.0), (xc + 3.4, hy - 0.05, 3.8), (0, 1, 0), 0.42, 0.14, bevel=0.03)
        b["iron"].torus(0.5, 0.11, (xc, hy - 0.2, ze - 1.35), r=(90, 0, 0), segments=12, sides=4)
        # Hay rack on the back wall and a pile of hay under it.
        Fi = Face((xc, -hy + 0.6), 0, 7.0)
        Fi.box(tk, (5.6, 1.3, 0.3), (0, 0.65, 4.4), bevel=0.04)
        for k in range(7):
            Fi.beam(tk, (-2.6 + k * 0.86, 4.4), (-2.6 + k * 0.86 + 0.2, 6.6), 0.16, 0.16, n=1.2)
        Fi.box(tk, (5.6, 0.3, 0.3), (0, 1.25, 6.6), bevel=0.03)
        for k in range(5):
            blob(b["hay"], Fi.p(-2.2 + k * 1.1, 0.5 + b.r(0.15), 5.1 + b.r(0.2)), (0.7, 0.55, 0.6), seed=k + int(xc))
        for k in range(4):
            blob(b["hay"], Fi.p(-1.6 + k * 1.1 + b.r(0.3), 1.6 + b.r(0.4), 0.3), (1.1, 0.9, 0.55), seed=k * 3 + 1)
        b["planks"].lathe([(0.0, 0.0), (0.45, 0.0), (0.55, 1.0), (0.0, 1.0)], Fi.p(2.2, 2.2, 0.2), segments=10)
        b["iron"].torus(0.53, 0.04, Fi.p(2.2, 2.2, 1.0), segments=10, sides=4)
    # A saddle on the left partition, a lantern on the middle post.
    b["paint"].ball((0.55, 0.9, 0.35), (-4.0, 2.4, 5.4), segments=10, rings=6)
    roof = gable_roof(b, "roof", 0, 0, hx, hy, ze, zr, axis="x", over=1.6, verge=1.0, t=0.7,
                      gables={1: "boards", -1: "boards"}, course=1.6)
    for sgn in (1, -1):
        vent(b, roof.gable_face(sgn), 0, 11.6, 1.6, 1.4)
    lantern(b, Face((-4.0, hy + 0.05), 0, 1), 0, 7.2, arm=0.9)
    # Water trough and hay bales outside.
    b["planks"].box((5.0, 1.4, 1.3), (6.5, hy + 2.4, 0.65), bevel=0.08)
    b["water"].box((4.6, 1.0, 0.1), (6.5, hy + 2.4, 1.2))
    for x, y, z, rz in ((-hx - 2.0, 3.0, 0, 90), (-hx - 2.0, 0.2, 0, 92), (-hx - 2.0, 1.6, 1.3, 88)):
        hay_bale(b, x, y, z, rz)
    b.m.collider((2 * hx, 2 * hy, ze), (0, 0, ze / 2))
    return b.finish()


def windmill():
    """A stone tower mill: tapered stone tower, a wooden stage, a shingled cap and four lattice sails (Part "Sails",
    centred on the hub so it can spin)."""
    b = B("Windmill", "Farm", seed=111, colors={"roof": G.shade(SHINGLE, 0.95)})
    tz = 21.0

    def rad(z):
        return G.lerp(6.3, 4.6, z / tz)

    b["stone"].lathe([(0.0, -2.0), (6.5, -2.0), (rad(0.0), 0.0), (rad(tz), tz), (0.0, tz)], (0, 0, 0), segments=24)
    st2 = b["stone2"]
    k = 0
    while k < 34:
        a = b.rng.uniform(0, 360)
        z = b.rng.uniform(1.4, tz - 1.0)
        if abs(((a + 180) % 360) - 180) < 30 and z < 9.5:
            continue  # keep the doorway clear
        if abs(z - 7.9) < 0.8 or abs(z - 14.9) < 0.8 or abs(z - 10.2) < 0.8:
            continue
        ar = math.radians(a)
        Ft = Face((-math.sin(ar) * rad(z), math.cos(ar) * rad(z)), a, 2.0)
        vs = Ft.box(st2, (b.rng.uniform(1.1, 1.9), 0.34, b.rng.uniform(0.6, 0.95)), (0, 0.02, z), bevel=0.12)
        st2.jitter(vs, 0.06, seed=k)
        k += 1
    for z in (0.0, 7.5, 14.5):
        b["quoin"].torus(rad(z) + 0.05, 0.32, (0, 0, z + 0.4), segments=24, sides=6)
    b["quoin"].lathe([(0.0, 0.0), (rad(tz) + 0.5, 0.0), (rad(tz) + 0.6, 0.6), (0.0, 0.6)], (0, 0, tz - 0.3),
                     segments=24)
    # Stage: a plank walkway round the tower with brackets and a railing.
    sz = 10.0
    b["planks"].lathe([(rad(sz) - 0.2, 0.0), (rad(sz) + 1.9, 0.0), (rad(sz) + 1.9, 0.35), (rad(sz) - 0.2, 0.35)],
                      (0, 0, sz), segments=24)
    tk = b["timber"]
    for k in range(12):
        a = TAU * k / 12
        d = V(math.cos(a), math.sin(a), 0)
        stroke(tk, d * rad(sz - 2.5) + V(0, 0, sz - 2.5), d * (rad(sz) + 1.5) + V(0, 0, sz), V(0, 0, 1), 0.3, 0.3)
        stroke(tk, d * (rad(sz) + 1.7) + V(0, 0, sz + 0.3), d * (rad(sz) + 1.7) + V(0, 0, sz + 2.6), d, 0.24, 0.24)
    tk.torus(rad(sz) + 1.7, 0.14, (0, 0, sz + 2.5), segments=24, sides=4)
    tk.torus(rad(sz) + 1.7, 0.1, (0, 0, sz + 1.4), segments=24, sides=4)
    # Door at the foot (in a stone porch block) and small windows.
    b["stone"].box((5.4, 2.2, 8.6), (0, rad(0) - 0.2, 4.0), bevel=0.15)
    Fd = Face((0, rad(0) + 0.9), 0, 5.4)
    door(b, Fd, 0, 0.3, w=3.6, h=6.6, arch=True, stone_arch="quoin", step="found")
    for a, z in ((0.0, sz + 1.0), (60.0, 16.5), (-120.0, 5.0), (180.0, 15.5)):
        ar = math.radians(a)
        r0 = rad(z + 1.0) + 0.05
        Fw = Face((-math.sin(ar) * r0, math.cos(ar) * r0), a, 2.0)
        window(b, Fw, 0, z, 1.4, 2.0, shutters=a == 60.0, mull=True)
    # The cap: a shingled dome with a front gable housing the windshaft.
    b["roof"].lathe([(0.0, 0.0), (5.6, 0.0), (5.8, 0.5), (5.3, 2.2), (4.1, 4.2), (2.2, 5.6), (0.0, 6.1)],
                    (0, 0, tz + 0.2), segments=20)
    b["ridge"].torus(5.6, 0.25, (0, 0, tz + 0.45), segments=20, sides=5)
    prof = [(5.95, 0.5), (5.45, 2.2), (4.25, 4.2), (2.3, 5.65), (0.3, 6.2)]
    for k in range(8):
        a = TAU * k / 8 + TAU / 16
        b["ridge"].tube([V(math.cos(a) * r, math.sin(a) * r, tz + 0.2 + h) for r, h in prof], 0.2, segments=5)
    b["iron"].cylinder(0.1, 0.02, (0, 0, tz + 6.0), (0, 0, tz + 8.0), segments=6)
    b["iron"].ball(0.32, (0, 0, tz + 6.5), segments=8, rings=6)
    hz = tz + 3.0
    b["boards"].box((3.6, 4.0, 4.0), (0, 4.2, hz), bevel=0.1)
    gable_roof(b, "roof2", 0, 4.6, 2.2, 1.8, hz + 2.0, hz + 4.0, axis="y", over=0.5, verge=0.5, t=0.4, lip=0.14,
               course=1.0, gables={1: "boards"}, ends=(1,), collide=False)
    hub = V(0, 8.8, hz)
    tk.cylinder(0.7, 0.6, (0, 5.5, hz), (0, hub.y - 0.7, hz), segments=10)
    # Tail pole down to a little capstan wheel.
    stroke(tk, (0, -4.8, tz + 1.0), (0, -12.5, 1.4), (1, 0, 0), 0.6, 0.6, bevel=0.06)
    stroke(tk, (-1.4, -4.6, tz + 0.8), (0, -9.5, 8.0), (1, 0, 0), 0.32, 0.32)
    stroke(tk, (1.4, -4.6, tz + 0.8), (0, -9.5, 8.0), (1, 0, 0), 0.32, 0.32)
    tk.torus(1.1, 0.14, (0, -12.7, 1.2), r=(0, 90, 0), segments=12, sides=4)
    for k in range(3):
        a = math.pi * k / 3
        stroke(tk, (0, -12.7 + math.cos(a) * 1.1, 1.2 + math.sin(a) * 1.1),
               (0, -12.7 - math.cos(a) * 1.1, 1.2 - math.sin(a) * 1.1), (1, 0, 0), 0.12, 0.12)
    # Sails: four lattice sails round the hub, symmetric so the Part's centre is the hub.
    sl = b["sails"]
    sl.cylinder(1.0, 1.0, hub - V(0, 0.6, 0), hub + V(0, 0.6, 0), segments=12)
    R = 13.5
    for k in range(4):
        a = math.radians(45 + 90 * k)
        d = V(math.cos(a), 0, math.sin(a))
        side = V(-math.sin(a), 0, math.cos(a))
        stroke(sl, hub + d * 0.6, hub + d * R, V(0, 1, 0), 0.6, 0.5, bevel=0.04)
        r0, r1 = 3.0, R - 0.3
        for off in (0.75, 3.1):
            stroke(sl, hub + d * r0 + side * off + V(0, 0.12, 0), hub + d * r1 + side * off + V(0, 0.12, 0),
                   V(0, 1, 0), 0.22, 0.22)
        n = 12
        for i in range(n + 1):
            rr = G.lerp(r0, r1, i / n)
            stroke(sl, hub + d * rr + side * 0.2 + V(0, 0.12, 0), hub + d * rr + side * 3.2 + V(0, 0.12, 0),
                   V(0, 1, 0), 0.16, 0.18)
        for off in (1.5, 2.3):
            stroke(sl, hub + d * r0 + side * off + V(0, 0.18, 0), hub + d * r1 + side * off + V(0, 0.18, 0),
                   V(0, 1, 0), 0.1, 0.1)
        stroke(sl, hub + d * r0 - side * 0.3 - V(0, 0.12, 0), hub + d * r1 - side * 0.3 - V(0, 0.12, 0),
               V(0, 1, 0), 0.5, 0.12)
    for x, y in ((3.2, rad(0) + 1.2), (4.1, rad(0) + 0.2)):
        sack(b, x, y, 0.0, 1.0)
    sack(b, 3.6, rad(0) + 0.7, 1.15, 0.85)
    b["quoin"].cylinder(1.6, 1.6, (-4.6, 4.4, 1.6), (-4.6, 4.95, 1.62), segments=16)
    b.m.collider((2 * rad(0) * 0.92, 2 * rad(0) * 0.92, tz + 6), (0, 0, (tz + 6) / 2))
    b.m.collider((2 * rad(0) * 0.92, 2 * rad(0) * 0.92, tz + 6), (0, 0, (tz + 6) / 2), r=(0, 0, 45))
    return b.finish()


def chicken_coop():
    """A little coop on legs with a ramp, a nest box and a wire-fenced run with hens."""
    b = B("ChickenCoop", "Farm", seed=121, colors={"roof": CLAY_ROOF, "ridge": G.shade(CLAY_ROOF, 0.62),
                                                   "boards": (176, 142, 102), "roof2": G.shade(CLAY_ROOF, 0.9)})
    cx, cy, hx, hy, zf = -3.6, -0.5, 3.0, 2.6, 1.8
    tk = b["timber"]
    for sx in (-1, 1):
        for sy in (-1, 1):
            stroke(tk, (cx + sx * (hx - 0.3), cy + sy * (hy - 0.3), -0.4), (cx + sx * (hx - 0.3), cy + sy * (hy - 0.3),
                   zf + 0.2), (0, 1, 0), 0.45, 0.45, bevel=0.04)
    b["planks"].box((2 * hx + 0.3, 2 * hy + 0.3, 0.3), (cx, cy, zf), bevel=0.05)
    zb, zf2 = zf + 3.6, zf + 4.6
    prism(b["boards"], [(-hy, zf), (hy, zf), (hy, zf2), (-hy, zb)], cx - hx, cx + hx,
          lambda yy, zz, xx: V(xx, cy + yy, zz))
    fs = faces(cx, cy, hx, hy)
    for key in ("left", "right"):
        battens(b, fs[key], zf, zb, gap=0.9)
    battens(b, fs["back"], zf, zb, gap=0.9)
    battens(b, fs["front"], zf, zf2, gap=0.9)
    corner_posts(b, cx, cy, hx, hy, zf, zb, w=0.45)
    F = fs["front"]
    # The keeper's door for collecting eggs, and a round window.
    F.box(b["door"], (1.9, 0.24, 3.0), (0.4, 0.12, zf + 1.65), bevel=0.04)
    for zz in (zf + 0.7, zf + 2.6):
        F.box(b["iron"], (1.3, 0.08, 0.22), (0.2, 0.28, zz))
    b["iron"].ball(0.12, F.p(1.1, 0.32, zf + 1.6), segments=6, rings=4)
    for s in (-1, 1):
        F.box(tk, (0.3, 0.32, 3.3), (0.4 + s * 1.1, 0.16, zf + 1.65), bevel=0.03)
    F.box(tk, (2.5, 0.34, 0.3), (0.4, 0.17, zf + 3.3), bevel=0.03)
    round_window(b, F, -1.8, zf + 2.6, 0.55)
    shed_roof(b, "roof", Matrix.Translation((cx, cy, 0)), -hx - 0.7, hx + 0.7, (hy + 0.8, zf2 + 0.6 + 0.3),
              (-hy - 0.9, zb - 0.2), t=0.45, lip=0.18, course=1.1)
    # The hens' hatch on the run side, and a ramp with cleats down into the run.
    Fr = fs["right"]
    Fr.box(b["glass"], (1.3, 0.1, 1.5), (0.0, 0.05, zf + 0.9))
    Fr.box(b["door"], (1.3, 0.16, 1.5), (0.0, 0.85, zf + 0.12), tilt=-80)
    Fr.box(tk, (1.9, 0.3, 0.3), (0.0, 0.2, zf + 1.8), bevel=0.03)
    rb = Fr.p(0.0, 0.2, zf + 0.15)
    re = Fr.p(0.0, 3.6, 0.05)
    stroke(b["planks"], rb, re, V(0, 0, 1), 1.2, 0.14)
    for k in range(1, 6):
        q = rb.lerp(re, k / 6)
        stroke(tk, q - Fr.U * 0.55 + V(0, 0, 0.1), q + Fr.U * 0.55 + V(0, 0, 0.1), V(0, 0, 1), 0.14, 0.12)
    # Nest box on the left side with a hinged lid.
    nx = cx - hx - 0.9
    b["boards"].box((1.8, 3.4, 1.5), (nx, cy, zf + 1.1), bevel=0.05)
    hexa(b["roof2"], [(nx - 1.1, cy - 1.9, zf + 1.85), (nx + 0.9, cy - 1.9, zf + 2.5), (nx - 1.1, cy + 1.9, zf + 1.85),
                      (nx + 0.9, cy + 1.9, zf + 2.5), (nx - 1.1, cy - 1.9, zf + 2.15), (nx + 0.9, cy - 1.9, zf + 2.8),
                      (nx - 1.1, cy + 1.9, zf + 2.15), (nx + 0.9, cy + 1.9, zf + 2.8)], bevel=0.05)
    # The run: posts, rails and a chicken-wire mesh on three sides, with a gate.
    x0, x1, y0, y1 = cx + hx, 7.2, -3.6, 4.4
    pts = [(x0, y1), (x1, y1), (x1, y0), (x0, y0)]
    ir = b["iron"]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        L = math.hypot(xb - xa, yb - ya)
        n = max(1, round(L / 2.6))
        for i in range(n + 1):
            f = i / n
            stroke(tk, (xa + (xb - xa) * f, ya + (yb - ya) * f, -0.5), (xa + (xb - xa) * f, ya + (yb - ya) * f, 3.6),
                   (1, 0, 0), 0.34, 0.34, bevel=0.04)
        for zz in (0.3, 3.4):
            stroke(tk, (xa, ya, zz), (xb, yb, zz), (0, 0, 1), 0.26, 0.26, bevel=0.03)
        m = int(L / 0.5)
        dvec = V(xb - xa, yb - ya, 0).normalized()
        for i in range(1, m):
            q = V(xa, ya, 0) + dvec * (L * i / m)
            ir.box((0.04, 0.04, 3.1), q + V(0, 0, 1.85))
        for zz in (1.0, 1.7, 2.4):
            stroke(ir, (xa, ya, zz), (xb, yb, zz), (0, 0, 1), 0.04, 0.04)
    for k in range(5):
        blob(b["hay"], (G.lerp(x0 + 1, x1 - 1, k / 4), G.lerp(y0 + 1, y1 - 1, (k * 3 % 5) / 4), 0.05),
             (1.2, 0.9, 0.18), seed=k + 4, subdivisions=1)
    b["planks"].box((2.6, 0.7, 0.5), (4.2, -2.4, 0.25), bevel=0.05)
    b["cloth2"].box((2.3, 0.45, 0.12), (4.2, -2.4, 0.48))
    b["pots"].lathe([(0.0, 0.0), (0.6, 0.0), (0.7, 0.35), (0.0, 0.35)], (6.0, 2.8, 0), segments=10)
    b["water"].cylinder(0.6, 0.6, (6.0, 2.8, 0.25), (6.0, 2.8, 0.32), segments=10)
    chickens(b, [(2.0, 2.0, 30), (4.6, 0.6, -60), (5.6, -1.2, 160), (0.8, 3.2, 200)])
    b.m.collider((2 * hx + 2, 2 * hy, zf2 + 1), (cx - 0.9, cy, (zf2 + 1) / 2))
    b.m.collider((x1 - x0, y1 - y0, 3.6), ((x0 + x1) / 2, (y0 + y1) / 2, 1.8))
    return b.finish()


# --------------------------------------------------------------------------------------------------------------------
# Civic


def village_shrine():
    """A small open shrine on a stone platform: four posts, a swept pyramid roof with a finial, a hanging bell, an
    altar stone with a glowing rune and two stone lanterns."""
    b = B("VillageShrine", "Civic", seed=141, colors={"roof": SLATE_ROOF, "ridge": G.shade(SLATE_ROOF, 0.66),
                                                       "glow": (150, 210, 255)})
    h, zt = 6.0, 1.4
    b["found"].box((2 * h + 0.6, 2 * h + 0.6, zt + 2.0), (0, 0, (zt - 2.0) / 2), bevel=0.15)
    st = b["quoin"]
    n = 4
    for i in range(n):
        for j in range(n):
            x0, y0 = -h + 2 * h * i / n, -h + 2 * h * j / n
            st.box((2 * h / n - 0.06, 2 * h / n - 0.06, 0.3), (x0 + h / n, y0 + h / n, zt + 0.1 + b.r(0.02)),
                   bevel=0.08)
    Ff = Face((0, h + 0.3), 0, 2 * h)
    steps(b, Ff, 0, 0.0, zt, 6.0, 2, key="found", run=1.0)
    tk = b["timber"]
    zp = 10.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 4.6, sy * 4.6
            b["stone2"].box((1.4, 1.4, 0.9), (x, y, zt + 0.6), bevel=0.12)
            stroke(tk, (x, y, zt + 1.0), (x, y, zp), (0, 1, 0), 0.8, 0.8, bevel=0.08)
    for s in (-1, 1):
        stroke(tk, (-5.6, s * 4.6, zp - 0.4), (5.6, s * 4.6, zp - 0.4), (0, 1, 0), 0.7, 0.7, bevel=0.06)
        stroke(tk, (s * 4.6, -5.6, zp - 1.1), (s * 4.6, 5.6, zp - 1.1), (1, 0, 0), 0.6, 0.6, bevel=0.06)
        for sy in (-1, 1):
            for d in ((1, 0), (0, 1)):
                p0 = V(s * 4.6, sy * 4.6, zp - 2.6)
                p1 = p0 + V(-s * 1.8 * d[0], -sy * 1.8 * d[1], 1.5)
                stroke(tk, p0, p1, V(d[1], d[0], 0), 0.34, 0.34, bevel=0.03)
    # Low lattice railings on the sides and back.
    for (a, c) in (((-4.6, -4.6), (4.6, -4.6)), ((-4.6, -4.6), (-4.6, 4.6)), ((4.6, -4.6), (4.6, 4.6))):
        a, c = V(a[0], a[1], 0), V(c[0], c[1], 0)
        dv = (c - a).normalized()
        nrm = V(-dv.y, dv.x, 0)
        stroke(tk, a + V(0, 0, zt + 2.6), c + V(0, 0, zt + 2.6), nrm, 0.3, 0.3, bevel=0.03)
        stroke(tk, a + V(0, 0, zt + 0.5), c + V(0, 0, zt + 0.5), nrm, 0.3, 0.3, bevel=0.03)
        L = (c - a).length
        for k in range(1, 9):
            q0 = a + dv * (L * (k - 1) / 8) + V(0, 0, zt + 0.5)
            q1 = a + dv * (L * k / 8) + V(0, 0, zt + 2.6)
            stroke(tk, q0, q1, nrm, 0.14, 0.12)
            stroke(tk, q1 - V(0, 0, 2.1), q0 + V(0, 0, 2.1), nrm, 0.14, 0.12)
    hip_roof(b, "roof", 0, 0, 5.0, 5.0, zp, 18.5, over=2.0, t=0.7, ratio=1.0, course=1.5, flare=1.2)
    gd = b["gold"]
    gd.lathe([(0.0, 0.0), (0.6, 0.0), (0.4, 0.5), (0.5, 0.9), (0.15, 1.3), (0.3, 1.7), (0.0, 2.6)], (0, 0, 18.3),
             segments=8)
    for sx in (-1, 1):
        for sy in (-1, 1):
            # Gilded upswept tips on the four eave corners (the eave corner tops out at about 9.0).
            gd.horn((sx * 6.75, sy * 6.75, 9.2), (sx, sy, 0.9), 1.3, 0.24, curve=(0, 0, 0.5), segments=6, steps=4)
    # The bell on a crossbeam, with its rope.
    stroke(tk, (-4.6, 0, zp - 0.8), (4.6, 0, zp - 0.8), (0, 1, 0), 0.6, 0.6, bevel=0.05)
    bell(b, (0, 0, zp - 1.1), 1.0)
    b["cloth2"].cylinder(0.07, 0.07, (0.0, 0.0, zp - 3.5), (0.3, 0.2, zt + 2.0), segments=5)
    # Altar and stele with a softly glowing rune.
    b["stone2"].box((4.2, 1.8, 2.2), (0, -3.2, zt + 1.1), bevel=0.12)
    b["quoin"].box((4.6, 2.2, 0.35), (0, -3.2, zt + 2.35), bevel=0.08)
    b["stone2"].plate([(-1.4, 0), (1.4, 0), (1.4, 3.8), (0.9, 4.5), (0, 4.8), (-0.9, 4.5), (-1.4, 3.8)], 0.8,
                      at=(0, -4.1, zt + 2.5), bevel=0.08)
    gl = b["glow"]
    rp = [(0, -3.66, zt + 4.0), (0, -3.66, zt + 6.0)]
    stroke(gl, rp[0], rp[1], V(0, 1, 0), 0.16, 0.06)
    stroke(gl, (-0.6, -3.66, zt + 5.4), (0.0, -3.66, zt + 6.0), V(0, 1, 0), 0.14, 0.06)
    stroke(gl, (0.6, -3.66, zt + 5.4), (0.0, -3.66, zt + 6.0), V(0, 1, 0), 0.14, 0.06)
    stroke(gl, (-0.5, -3.66, zt + 4.4), (0.5, -3.66, zt + 4.4), V(0, 1, 0), 0.14, 0.06)
    for x in (-1.5, 1.5):
        b["pots"].lathe([(0.0, 0.0), (0.4, 0.0), (0.5, 0.7), (0.0, 0.7)], (x, -2.8, zt + 2.52), segments=10)
        bush(b, x, -2.8, 0.45, seed=int(x * 10 + 30), flowers="flowers2")
    b["bronze"].lathe([(0.0, 0.0), (0.3, 0.0), (0.6, 0.35), (0.0, 0.3)], (0, -2.7, zt + 2.52), segments=10)
    # Stone lanterns at the foot of the steps.
    for s in (-1, 1):
        x, y = s * 4.6, h + 2.6
        st.lathe([(0.0, 0.0), (0.9, 0.0), (0.9, 0.4), (0.4, 0.6), (0.35, 2.4), (0.7, 2.6), (0.0, 2.6)], (x, y, 0),
                 segments=8)
        st.box((1.3, 1.3, 1.2), (x, y, 3.2), bevel=0.08)
        gl.box((0.7, 1.4, 0.7), (x, y, 3.2))
        gl.box((1.4, 0.7, 0.7), (x, y, 3.2))
        st.lathe([(0.0, 0.0), (1.2, 0.0), (1.0, 0.35), (0.3, 0.9), (0.0, 1.2)], (x, y, 3.8), segments=4,
                 roll=45)
    b.m.collider((2 * h + 0.6, 2 * h + 0.6, zt), (0, 0, zt / 2))
    b.m.collider((10.0, 10.0, zp - zt), (0, 0, (zp + zt) / 2))
    return b.finish()


def village_inn():
    """A two-storey inn: stone ground floor, a jettied timber-framed upper floor with dormers, two chimneys, a
    hanging sign, lanterns by the door, barrels and a bench."""
    b = B("VillageInn", "Inn", seed=151, colors={"shutter": (120, 60, 52), "paint": (60, 74, 110),
                                                 "trim": (236, 226, 204)})
    hx, hy, z1, z2, jet = 12.0, 7.5, 11.0, 21.0, 1.3
    body(b, "stone", 0, 0, hx, hy, -2.0, z1)
    b["found"].box((2 * hx + 0.8, 2 * hy + 0.8, 2.6), (0, 0, -0.9), bevel=0.15)
    quoins(b, 0, 0, hx, hy, 0.4, z1)
    fs = faces(0, 0, hx, hy)
    F = fs["front"]
    ops = [door(b, F, 0, 0.6, w=5.0, h=7.6, arch=True, stone_arch="quoin", step="found", double=True, planks=6)]
    for u in (-7.5, 7.5):
        ops.append(window(b, F, u, 3.4, 4.0, 3.6, sill="quoin", lintel="quoin"))
    fieldstones(b, F, 0.4, z1, 8, avoid=ops)
    for key in ("left", "right"):
        ops = [window(b, fs[key], u, 3.4, 2.6, 3.2, sill="quoin", lintel="quoin") for u in (-3.5, 3.5)]
        fieldstones(b, fs[key], 0.4, z1, 6, avoid=ops)
    ops = [window(b, fs["back"], u, 3.4, 2.6, 3.2, sill="quoin", lintel="quoin") for u in (-7.0, 0.0, 7.0)]
    fieldstones(b, fs["back"], 0.4, z1, 8, avoid=ops)
    uy0, uy1 = -hy - jet, hy + jet
    body(b, "plaster", 0, 0, hx + 0.4, uy1, z1, z2)
    corner_posts(b, 0, 0, hx + 0.4, uy1, z1, z2, w=0.8)
    jetty(b, F, z1, jet, brackets=4.0)
    jetty(b, fs["back"], z1, jet, brackets=4.0)
    uf = faces(0, 0, hx + 0.4, uy1)
    for key in ("front", "back"):
        us = (-8.4, -4.2, 4.2, 8.4) if key == "front" else (-8.0, -2.7, 2.7, 8.0)
        ops = [window(b, uf[key], u, z1 + 2.6, 2.4, 3.2, box=key == "front", shutters=key == "back") for u in us]
        tudor(b, uf[key], z1, z2, ops, style="diag")
    for key in ("left", "right"):
        ops = [window(b, uf[key], u, z1 + 2.6, 2.4, 3.2) for u in (-4.0, 4.0)]
        tudor(b, uf[key], z1, z2, ops, style="diag")
    zr = 31.0
    roof = gable_roof(b, "roof", 0, 0, hx + 0.4, uy1, z2, zr, axis="x", over=1.3, verge=1.1, t=0.8,
                      gables={1: "plaster", -1: "plaster"}, course=1.6, kick=0.3)
    for sgn in (1, -1):
        gable_timber(b, roof.gable_face(sgn), uy1, z2, zr - 0.8)
    for x in (-6.0, 6.0):
        dormer(b, roof, x, w=4.0, h=4.2, wall="plaster", shutters=True)
    chimney(b, "brick", -hx + 2.0, -2.5, 24.0, zr + 2.2, w=2.4, d=2.2, pots=2)
    chimney(b, "brick", hx - 2.6, -1.5, 24.0, zr + 1.4, w=2.2, d=2.0, pots=1)
    # A covered entrance on brackets.
    for s in (-1, 1):
        stroke(b["timber"], (s * 3.6, hy + 0.1, 6.4), (s * 3.6, hy + 2.6, 9.0), (1, 0, 0), 0.36, 0.36, bevel=0.04)
    gable_roof(b, "roof2", 0, hy + 1.3, 1.6, 3.8, 9.0, 11.4, axis="y", over=0.5, verge=0.8, t=0.5, lip=0.18,
               course=1.1, gables={1: "plaster"}, ends=(1,), collide=False)
    for s in (-1, 1):
        lantern(b, F, s * 4.6, 7.6)
    # Hanging sign: an iron bracket, chains and a painted board with a gold tankard.
    sx = -hx + 2.4
    by = hy + jet
    ir = b["iron"]
    stroke(ir, (sx, by, z1 + 1.4), (sx, by + 4.0, z1 + 1.4), (1, 0, 0), 0.22, 0.22, bevel=0.03)
    stroke(ir, (sx, by, z1 - 0.6), (sx, by + 2.6, z1 + 1.4), (1, 0, 0), 0.14, 0.14)
    ir.torus(0.6, 0.08, (sx, by + 1.6, z1 + 0.9), r=(0, 90, 0), segments=12, sides=4)
    for yy in (by + 1.5, by + 3.7):
        ir.cylinder(0.05, 0.05, (sx, yy, z1 + 1.35), (sx, yy, z1 + 0.3), segments=4)
    Fs = Face((sx + 0.12, by + 2.6), -90, 3.4)
    Fs.box(b["paint"], (3.4, 0.24, 2.4), (0, 0, z1 - 0.9), bevel=0.06)
    Fs.box(b["trim"], (3.7, 0.3, 0.22), (0, 0, z1 + 0.32), bevel=0.03)
    Fs.box(b["trim"], (3.7, 0.3, 0.22), (0, 0, z1 - 2.12), bevel=0.03)
    gd = b["gold"]
    for side in (1, -1):
        Fq = Face(Fs.p(0, 0.13 * side, 0), Fs.rz if side > 0 else Fs.rz + 180, 3.4)
        gd.lathe([(0.0, 0.0), (0.55, 0.0), (0.6, 1.1), (0.7, 1.25), (0.0, 1.3)], Fq.p(0, 0.08, z1 - 1.55), segments=8,
                 scale=(1, 0.2))
        gd.torus(0.35, 0.09, Fq.p(0.68, 0.08, z1 - 0.95), r=(90, 0, Fq.rz), segments=10, sides=4)
        blob(b["trim"], Fq.p(0, 0.08, z1 - 0.2), (0.75, 0.15, 0.32), seed=side + 5, subdivisions=1)
    # Barrels, a bench and planters out front.
    for x, y, r in ((-4.6, hy + 1.6, 0.95), (-5.8, hy + 2.6, 0.85)):
        barrel(b, x, y, 0, r=r, h=2.1)
    barrel(b, -5.1, hy + 1.9, 2.1, r=0.8, h=1.6)
    bench(b, F, 6.8, n=1.6, length=4.2)
    crate(b, 9.6, hy + 1.6, 0, 1.5, rz=20)
    for s in (-1, 1):
        b["planks"].box((1.6, 1.6, 1.4), (s * 11.0, hy + 1.6, 0.7), bevel=0.06)
        bush(b, s * 11.0, hy + 1.6, 0.8, seed=12 + s, flowers="flowers")
    b.m.collider((2 * hx, 2 * hy, z1 + 2), (0, 0, (z1 - 2) / 2))
    b.m.collider((2 * hx + 0.8, 2 * uy1, z2 - z1), (0, 0, (z1 + z2) / 2))
    return b.finish()


# --------------------------------------------------------------------------------------------------------------------
# Chief houses: one parametric builder, 18 hand-tuned parameter sets


class Wing:
    """A rectangular two-storey block of a chief house."""

    def __init__(self, x0, x1, y0, y1, axis, ends=(1, -1), jet=None):
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.axis = axis
        self.ends = ends
        self.jet = jet or {}

    @property
    def cx(self):
        return (self.x0 + self.x1) / 2

    @property
    def cy(self):
        return (self.y0 + self.y1) / 2

    @property
    def hx(self):
        return (self.x1 - self.x0) / 2

    @property
    def hy(self):
        return (self.y1 - self.y0) / 2

    def upper(self):
        j = self.jet
        return Wing(self.x0 - j.get("left", 0), self.x1 + j.get("right", 0), self.y0 - j.get("back", 0),
                    self.y1 + j.get("front", 0), self.axis, self.ends)

    def blocked(self, face, others):
        """u ranges (centre, half width) of this face covered by other wings."""
        out = []
        F = faces(self.cx, self.cy, self.hx, self.hy)[face]
        for o in others:
            if face in ("front", "back"):
                y = self.y1 if face == "front" else self.y0
                if o.y0 - 0.01 < y < o.y1 + 0.01 and o.x1 > self.x0 and o.x0 < self.x1:
                    a, c = max(o.x0, self.x0), min(o.x1, self.x1)
                    u = ((a + c) / 2 - F.o.x) * (1 if face == "front" else -1)
                    out.append((u, (c - a) / 2))
            else:
                x = self.x1 if face == "right" else self.x0
                if o.x0 - 0.01 < x < o.x1 + 0.01 and o.y1 > self.y0 and o.y0 < self.y1:
                    a, c = max(o.y0, self.y0), min(o.y1, self.y1)
                    u = ((a + c) / 2 - F.o.y) * (-1 if face == "right" else 1)
                    out.append((u, (c - a) / 2))
        return out


def slots(L, spacing, w, blocked=(), edge=2.2, gap=1.2):
    """Evenly spaced window positions along a face of length L, skipping blocked (centre, half width) ranges."""
    n = max(1, int(round((L - 2 * edge) / spacing)))
    us = [-L / 2 + edge + (L - 2 * edge) * (i + 0.5) / n for i in range(n)]
    return [u for u in us if all(abs(u - c) > hw + w / 2 + gap for c, hw in blocked)]


def chief_house(n, P):
    """The village chief's house: two storeys, 26-34 wide, built from wings (rect, L, T or cross plan)."""
    rc = P.get("rc", SHINGLE)
    colors = {"roof": rc, "roof2": rc, "ridge": G.shade(rc, 0.62), "cloth": P.get("banner", (168, 52, 52)),
              "shutter": P.get("shutter", (92, 122, 112))}
    colors.update(P.get("colors", {}))
    b = B(f"ChiefHouse{n}", "Chief", seed=1000 + 37 * n, colors=colors)
    W, D = P["W"], P["D"]
    plan = P.get("plan", "rect")
    z0, z1, z2 = 1.0, 11.5, 21.5
    lower, upper = P.get("lower", "stone"), P.get("upper", "tudor")
    jet = P.get("jet", 0.0)
    pitch = P.get("pitch", 1.05)
    roof_kind = P.get("roof", "gable")
    # Wings ------------------------------------------------------------------------------------------------------
    wings = []
    ww = P.get("ww", 10.0)
    p = P.get("proj", 6.0)
    if plan == "rect":
        # axis "y" turns the ridge front-to-back, so the house shows a big gable to the street.
        main = Wing(-W / 2, W / 2, -D / 2, D / 2, P.get("axis", "x"),
                    jet={"front": jet, "back": jet} if jet else None)
        wings = [main]
        entry, front_y = main, D / 2 + jet
    elif plan == "U":
        # Two front wings either side of a small courtyard, the door at the back of it.
        Dt = D + p
        main = Wing(-W / 2, W / 2, -Dt / 2, -Dt / 2 + D, "x")
        wl = Wing(-W / 2, -W / 2 + ww, main.cy, Dt / 2, "y", ends=(1,))
        wr = Wing(W / 2 - ww, W / 2, main.cy, Dt / 2, "y", ends=(1,))
        wings = [main, wl, wr]
        entry, front_y = main, main.y1
    elif plan == "L":
        s = P.get("side", 1)
        Dt = D + p
        main = Wing(-W / 2, W / 2, -Dt / 2, -Dt / 2 + D, "x", jet={"front": jet} if jet else None)
        xa, xb = sorted((s * (W / 2 - ww), s * W / 2))
        wing = Wing(xa, xb, main.cy, Dt / 2, "y", ends=(1,))
        wings = [main, wing]
        entry, front_y = main, main.y1
    elif plan == "T":
        Dt = D + p
        main = Wing(-W / 2, W / 2, -Dt / 2, -Dt / 2 + D, "x")
        wing = Wing(-ww / 2, ww / 2, main.cy, Dt / 2, "y", ends=(1,), jet={"front": jet} if jet else None)
        wings = [main, wing]
        entry, front_y = wing, Dt / 2 + (jet if jet else 0)
    else:  # cross
        main = Wing(-W / 2, W / 2, -D / 2, D / 2, "x")
        wing = Wing(-ww / 2, ww / 2, -D / 2 - p, D / 2 + p, "y", jet={"front": jet, "back": jet} if jet else None)
        wings = [main, wing]
        entry, front_y = wing, D / 2 + p + (jet if jet else 0)
    door_face_y = entry.y1
    # Walls ------------------------------------------------------------------------------------------------------
    wall_key = {"stone": "stone", "plaster": "plaster", "boards": "boards", "logs": "logs", "tudor": "plaster",
                "close": "plaster", "planks": "boards"}
    gable_key = {"stone": "stone", "plaster": "plaster", "boards": "boards", "logs": "boards", "tudor": "plaster",
                 "close": "plaster"}[upper]
    frame_style = P.get("frame", "diag")
    win_box = P.get("boxes", False)
    shutters = P.get("shutters", False)
    door_arch = P.get("door_arch", lower == "stone")
    banners = P.get("banner") is not None
    door_u = 0.0
    roofs = []
    for wi, wg in enumerate(wings):
        others = [o for o in wings if o is not wg]
        # Corners buried inside another wing get no corner stones or posts.
        seen = tuple((sx, sy) for sx in (-1, 1) for sy in (-1, 1)
                     if not any(o.x0 + 0.05 < wg.cx + sx * wg.hx < o.x1 - 0.05 and
                                o.y0 + 0.05 < wg.cy + sy * wg.hy < o.y1 - 0.05 for o in others))
        # Ground storey.
        if lower == "logs":
            plinth(b, wg.cx, wg.cy, wg.hx, wg.hy, top=z0, out=0.7)
            log_walls(b, wg.x0, wg.x1, wg.y0, wg.y1, z0, z1, r=0.6)
            fo = 0.55
        else:
            if lower == "stone":
                body(b, "stone", wg.cx, wg.cy, wg.hx, wg.hy, -2.0, z1)
                b["found"].box((2 * wg.hx + 0.8, 2 * wg.hy + 0.8, 2.0 + z0 + 0.4), (wg.cx, wg.cy, (z0 + 0.4 - 2.0) / 2),
                               bevel=0.15)
                quoins(b, wg.cx, wg.cy, wg.hx, wg.hy, z0 + 0.4, z1, which=seen)
            else:
                plinth(b, wg.cx, wg.cy, wg.hx, wg.hy, top=z0)
                body(b, wall_key[lower], wg.cx, wg.cy, wg.hx, wg.hy, z0, z1)
                if lower == "plaster":
                    quoins(b, wg.cx, wg.cy, wg.hx, wg.hy, z0, z1, which=seen)
                else:
                    corner_posts(b, wg.cx, wg.cy, wg.hx, wg.hy, z0, z1, which=seen)
            fo = 0.0
        fs = faces(wg.cx, wg.cy, wg.hx + fo, wg.hy + fo)
        for name, F in fs.items():
            blk = wg.blocked(name, others)
            if any(hw * 2 >= F.L - 0.5 for _, hw in blk):
                continue
            is_door = wg is entry and name == "front"
            if is_door:
                blk = blk + [(door_u, 3.2)]
            us = slots(F.L, P.get("spacing", 6.4), 2.8, blk)
            ops = []
            if is_door:
                ops.append(door(b, F, door_u, z0, w=4.6, h=8.0, arch=door_arch,
                                stone_arch="quoin" if lower == "stone" else None, step="found", studs=True,
                                double=P.get("double_door", False), planks=6 if P.get("double_door") else 5))
            for u in us:
                ops.append(window(b, F, u, z0 + 2.6, 2.8, 3.6, shutters=shutters and lower != "stone",
                                  sill="quoin" if lower == "stone" else "planks",
                                  lintel="quoin" if lower == "stone" else None,
                                  box=win_box and lower != "logs" and name == "front"))
            if lower == "stone":
                fieldstones(b, F, z0 + 0.4, z1, int(F.L / 4.5), avoid=ops)
            elif lower == "boards":
                clapboards(b, F, z0, z1)
            elif lower == "plaster":
                tudor(b, F, z0, z1, ops, style="rail", zmid=z0 + 2.2, gap=4.5)
        # Upper storey.
        up = wg.upper()
        for name, dj in wg.jet.items():
            if dj > 0:
                F = faces(wg.cx, wg.cy, wg.hx + fo, wg.hy + fo)[name]
                jetty(b, F, z1, dj + (0.0 if lower != "logs" else -fo), brackets=4.0)
        if upper == "logs":
            log_walls(b, up.x0, up.x1, up.y0, up.y1, z1, z2, r=0.55)
            ufo = 0.5
        else:
            body(b, wall_key[upper], up.cx, up.cy, up.hx, up.hy, z1, z2)
            uos = [o.upper() for o in others]
            useen = tuple((sx, sy) for sx in (-1, 1) for sy in (-1, 1)
                          if not any(o.x0 + 0.05 < up.cx + sx * up.hx < o.x1 - 0.05 and
                                     o.y0 + 0.05 < up.cy + sy * up.hy < o.y1 - 0.05 for o in uos))
            if upper == "stone":
                quoins(b, up.cx, up.cy, up.hx, up.hy, z1, z2, which=useen)
                b["quoin"].box((2 * up.hx + 0.6, 2 * up.hy + 0.6, 0.6), (up.cx, up.cy, z1 + 0.1), bevel=0.1)
            else:
                corner_posts(b, up.cx, up.cy, up.hx, up.hy, z1, z2, w=0.85, which=useen)
            ufo = 0.0
        ufs = faces(up.cx, up.cy, up.hx + ufo, up.hy + ufo)
        for name, F in ufs.items():
            blk = up.blocked(name, [o.upper() for o in others])
            if any(hw * 2 >= F.L - 0.5 for _, hw in blk):
                continue
            is_door = wg is entry and name == "front"
            extra = []
            if is_door and banners:
                extra = [(-3.6, 1.6), (3.6, 1.6)]
            if is_door and (P.get("balcony") or (P.get("antlers") and P.get("porch") in ("columns", "lean"))):
                extra.append((0.0, 2.6))
            us = slots(F.L, P.get("spacing", 6.4), 2.6, blk + extra)
            if is_door and banners and all(abs(u) > 0.5 for u in us) and not P.get("balcony") and not (
                    P.get("antlers") and P.get("porch") in ("columns", "lean")):
                us.append(0.0)
            ops = [window(b, F, u, z1 + 2.4, 2.6, 3.4, shutters=shutters, box=win_box and name != "back",
                          diamond=upper == "close", mull=upper != "close") for u in us]
            if is_door and P.get("balcony"):
                ops.append(door(b, F, 0.0, z1 + 0.6, w=3.4, h=6.6, planks=4, hinges=False))
            if upper in ("tudor", "close"):
                tudor(b, F, z1, z2, ops, style="close" if upper == "close" else frame_style)
            elif upper == "boards":
                clapboards(b, F, z1, z2)
            elif upper == "plaster":
                F.beam(b["timber"], (-F.L / 2, z1 + 0.3), (F.L / 2, z1 + 0.3), 0.6, 0.3, n=0.15)
            elif upper == "stone":
                fieldstones(b, F, z1 + 0.6, z2, int(F.L / 4.5), avoid=ops)
        # Roof.
        if wg.axis == "x":
            rcx, rcy, hl, hs = up.cx, up.cy, up.hx, up.hy
        else:
            rcx, rcy, hl, hs = up.cx, up.cy, up.hy, up.hx
        zr = z2 + 0.8 + hs * pitch
        kind = roof_kind if wi == 0 or P.get("wing_roof_same", True) else "gable"
        if kind in ("hip",) and wg.ends != (1, -1):
            kind = "gable"
        if kind == "gable":
            gk = {e: gable_key for e in wg.ends}
            roof = gable_roof(b, "roof" if wi == 0 else "roof2", rcx, rcy, hl, hs, z2, zr, axis=wg.axis,
                              over=1.4, verge=1.1, t=0.8, gables=gk, ends=wg.ends, kick=P.get("kick", 0.3),
                              course=1.7)
            for e in wg.ends:
                gf = roof.gable_face(e)
                if upper in ("tudor", "close"):
                    gable_timber(b, gf, hs, z2, zr - 0.8)
                elif gable_key == "boards":
                    gable_battens(b, gf, hs, z2, zr - 0.8, roof.pitch)
                if gf.N.y > 0.5 or (P.get("gable_windows") and wi == 0):
                    if upper in ("tudor", "close", "plaster"):
                        window(b, gf, 0, z2 + 1.6, 2.0, 2.6, mull=True)
                    else:
                        round_window(b, gf, 0, z2 + 3.2, 1.0)
        elif kind == "hip":
            roof = hip_roof(b, "roof" if wi == 0 else "roof2", rcx, rcy, hl, hs, z2, zr, axis=wg.axis, over=1.5,
                            t=0.8, ratio=P.get("ratio", 1.0), course=1.7, flare=P.get("flare", 0.0))
        else:
            roof = thatch_roof(b, rcx, rcy, hl, hs, z2, zr + 1.5, axis=wg.axis, over=1.8, t=1.4,
                               ratio=0.85 if wg.ends == (1, -1) else 0.0001, spars=wi == 0)
            if wg.ends != (1, -1):
                pass
        roofs.append((wg, roof, zr))
    # Body colliders.
    for wg in wings:
        up = wg.upper()
        b.m.collider((2 * wg.hx, 2 * wg.hy, z1 + 2), (wg.cx, wg.cy, (z1 - 2) / 2))
        b.m.collider((2 * up.hx, 2 * up.hy, z2 - z1), (up.cx, up.cy, (z1 + z2) / 2))
    main_roof = roofs[0][1]
    main_zr = roofs[0][2]
    Fd = Face((0, door_face_y + (0.55 if lower == "logs" else 0.0)), 0, 10)
    # Dormers on the main roof's front slope (clear of the front wing). Only for ridges along X.
    for x in (P.get("dormers", ()) if main.axis == "x" else ()):
        dormer(b, main_roof, x, w=4.2, h=4.4, wall="plaster" if upper != "boards" else "boards", shutters=shutters,
               box=win_box)
    # Chimneys.
    for spec in P.get("chimneys", ()):
        if spec[0] == "ridge":
            x = spec[1] * main.hx
            chimney(b, "brick" if P.get("brick") else "stone2", x, main.cy - 1.6, z2 + 2, main_zr + 2.6, w=2.4, d=2.2,
                    cap="quoin", pots=2)
        else:
            sd = spec[1]
            outside_chimney(b, sd * (main.hx + 1.3) + main.cx, main.cy + spec[2] if len(spec) > 2 else main.cy,
                            main_zr + 2.0, sd)
    # Tower.
    tw = P.get("tower")
    if tw:
        kind, sd = tw[0], tw[1]
        tx, ty = sd * (W / 2), main.y1
        if len(tw) > 2:
            tx, ty = tw[2], tw[3]
        # The tower always climbs past the main roof's eaves line so it reads as a tower, not a turret.
        th = max(z2 + 6.0, main_zr - 4.0)
        if kind == "round":
            r = 3.6
            b["stone"].lathe([(0.0, -2.0), (r + 0.3, -2.0), (r, 0.0), (r - 0.2, th), (0.0, th)], (tx, ty, 0),
                             segments=18)
            b["quoin"].torus(r + 0.05, 0.3, (tx, ty, z1 + 0.2), segments=18, sides=6)
            b["quoin"].lathe([(0.0, 0.0), (r - 0.1, 0.0), (r + 0.5, 0.6), (r + 0.5, 1.2), (0.0, 1.2)],
                             (tx, ty, th - 0.6), segments=18)
            b["roof2"].lathe([(0.0, 0.0), (r + 1.3, 0.0), (r + 1.4, 0.4), (r * 0.6, 4.0), (0.6, 7.6), (0.0, 8.6)],
                             (tx, ty, th + 0.4), segments=16)
            for a, z in ((0.0, z0 + 4.5), (0.0, z1 + 3.0), (0.0, th - 4.0), (90 * sd * -1, z1 + 3.0)):
                ar = math.radians(a)
                Fw = Face((tx - math.sin(ar) * (r - 0.1), ty + math.cos(ar) * (r - 0.1)), a, 2.0)
                window(b, Fw, 0, z, 1.4, 2.4, curtains=True, sill="quoin", lintel="quoin")
            b.m.collider((2 * r, 2 * r, th + 8), (tx, ty, (th + 8) / 2 - 1))
            ttop = th + 9.0
        else:
            r = 3.4
            body(b, "stone", tx, ty, r, r, -2.0, th)
            quoins(b, tx, ty, r, r, 0.4, th)
            b["quoin"].box((2 * r + 0.8, 2 * r + 0.8, 0.7), (tx, ty, th - 0.3), bevel=0.1)
            for name, F in faces(tx, ty, r, r).items():
                if name == "back":
                    continue
                window(b, F, 0, z1 + 3.0, 1.6, 2.6, sill="quoin", lintel="quoin")
                window(b, F, 0, th - 4.2, 1.6, 2.4, sill="quoin", lintel="quoin", curtains=False)
            hip_roof(b, "roof2", tx, ty, r, r, th, th + 7.5, over=1.0, t=0.6, ratio=1.0, course=1.4, collide=False,
                     flare=0.4)
            b.m.collider((2 * r, 2 * r, th + 7.5), (tx, ty, (th + 7.5) / 2 - 1))
            ttop = th + 7.6
        b["iron"].cylinder(0.09, 0.02, (tx, ty, ttop - 0.6), (tx, ty, ttop + 2.2), segments=6)
        b["gold"].ball(0.35, (tx, ty, ttop + 0.1), segments=8, rings=6)
        if P.get("flag"):
            b["cloth"].plate([(0, 0), (2.4, -0.4), (1.8, -0.8), (2.4, -1.2), (0, -1.5)], 0.08,
                             at=(tx, ty, ttop + 2.1), r=(0, 0, 0))
    # Porch.
    porch = P.get("porch")
    pw = 7.0
    if porch == "gable":
        for s in (-1, 1):
            stroke(b["timber"], (s * pw / 2, door_face_y + 3.0, -0.3), (s * pw / 2, door_face_y + 3.0, 9.4), (0, 1, 0),
                   0.7, 0.7, bevel=0.07)
            b["stone2"].box((1.2, 1.2, 0.9), (s * pw / 2, door_face_y + 3.0, 0.35), bevel=0.1)
            stroke(b["timber"], (s * pw / 2, door_face_y + 3.0, 7.4), (s * pw / 2, door_face_y + 0.2, 9.4), (1, 0, 0),
                   0.34, 0.34, bevel=0.04)
        stroke(b["timber"], (-pw / 2 - 0.4, door_face_y + 3.0, 9.4), (pw / 2 + 0.4, door_face_y + 3.0, 9.4), (0, 1, 0),
               0.6, 0.6, bevel=0.06)
        pr = gable_roof(b, "roof2", 0, door_face_y + 1.4, 1.9, pw / 2 + 0.2, 9.7, 13.4, axis="y", over=0.7,
                        verge=0.9, t=0.55, lip=0.18, course=1.3, ends=(1,), collide=False)
        gf = pr.gable_face(1)
        gf.beam(b["timber"], (0, 9.9), (0, 12.4), 0.4, 0.3, n=0.0)
        for s in (-1, 1):
            gf.beam(b["timber"], (s * 2.6, 9.9), (0, 11.6), 0.32, 0.3, n=0.0)
        b["found"].box((pw + 1.6, 3.6, 0.35), (0, door_face_y + 1.7, 0.0), bevel=0.1)
    elif porch == "lean":
        L = min(entry.hx * 2 - 2, 20.0)
        for k in range(4):
            x = -L / 2 + L * k / 3
            stroke(b["timber"], (x, door_face_y + 3.2, -0.3), (x, door_face_y + 3.2, 8.6), (0, 1, 0), 0.6, 0.6,
                   bevel=0.06)
        stroke(b["timber"], (-L / 2 - 0.3, door_face_y + 3.2, 8.5), (L / 2 + 0.3, door_face_y + 3.2, 8.5), (0, 1, 0),
               0.6, 0.5, bevel=0.05)
        shed_roof(b, "roof2", loc(0, door_face_y, "x"), -L / 2 - 0.8, L / 2 + 0.8, (-0.4, 10.8), (4.2, 8.4), t=0.55,
                  lip=0.2, course=1.4)
        b["found"].box((L + 1.0, 3.8, 0.35), (0, door_face_y + 1.8, 0.0), bevel=0.1)
    elif porch == "columns":
        for s in (-1, 1):
            b["quoin"].lathe([(0.0, 0.0), (0.9, 0.0), (0.9, 0.5), (0.6, 0.8), (0.55, z1 - 1.6), (0.85, z1 - 1.0),
                              (0.85, z1 - 0.5), (0.0, z1 - 0.5)], (s * pw / 2, door_face_y + 3.0, 0.0), segments=12)
        b["planks"].box((pw + 2.0, 3.8, 0.5), (0, door_face_y + 1.8, z1 - 0.25), bevel=0.08)
        b["found"].box((pw + 1.6, 3.6, 0.35), (0, door_face_y + 1.7, 0.0), bevel=0.1)
        if not P.get("balcony"):
            shed_roof(b, "roof2", loc(0, door_face_y, "x"), -pw / 2 - 1.2, pw / 2 + 1.2, (-0.4, z1 + 1.8),
                      (4.2, z1 + 0.2), t=0.5, lip=0.18, course=1.3)
    # Balcony above the door.
    if P.get("balcony"):
        bz = z1 + 0.4
        depth = 3.4 if porch == "columns" else 2.4
        if porch != "columns":
            b["planks"].box((pw + 1.0, depth, 0.45), (0, door_face_y + depth / 2, bz - 0.2), bevel=0.06)
            for s in (-1, 1):
                stroke(b["timber"], (s * pw / 2, door_face_y + 0.1, bz - 2.4), (s * pw / 2, door_face_y + depth - 0.3,
                       bz - 0.3), (1, 0, 0), 0.4, 0.4, bevel=0.04)
        yb = door_face_y + depth - 0.2
        rails = [(-pw / 2 - 0.4, door_face_y), (-pw / 2 - 0.4, yb), (pw / 2 + 0.4, yb), (pw / 2 + 0.4, door_face_y)]
        for (xa, ya), (xb, yb2) in zip(rails, rails[1:]):
            stroke(b["timber"], (xa, ya, bz + 2.9), (xb, yb2, bz + 2.9), (0, 0, 1), 0.36, 0.3, bevel=0.04)
            stroke(b["timber"], (xa, ya, bz + 0.25), (xb, yb2, bz + 0.25), (0, 0, 1), 0.3, 0.3, bevel=0.04)
            L = math.hypot(xb - xa, yb2 - ya)
            m = max(2, int(L / 0.55))
            for i in range(m + 1):
                f = i / m
                b["planks"].cylinder(0.11, 0.11, (G.lerp(xa, xb, f), G.lerp(ya, yb2, f), bz + 0.3),
                                     (G.lerp(xa, xb, f), G.lerp(ya, yb2, f), bz + 2.8), segments=6)
        for x in (-pw / 2 - 0.4, pw / 2 + 0.4):
            stroke(b["timber"], (x, yb, bz), (x, yb, bz + 3.2), (0, 1, 0), 0.4, 0.4, bevel=0.04)
            b["timber"].ball(0.28, (x, yb, bz + 3.35), segments=8, rings=5)
        if banners:
            b["cloth"].plate([(-pw / 2, 0), (pw / 2, 0), (pw / 2, -1.6), (0, -2.2), (-pw / 2, -1.6)], 0.1,
                             at=(0, yb + 0.25, bz + 2.6))
    # Banners either side of the door.
    if banners and not P.get("balcony"):
        Fu = Face((0, door_face_y + (entry.jet.get("front", 0.0) if entry.jet else 0.0)), 0, 10)
        for s in (-1, 1):
            banner(b, Fu, s * 3.6, z2 - 1.2, w=2.0, h=6.0)
    # Lanterns by the door.
    if P.get("lanterns"):
        for s in (-1, 1):
            lantern(b, Fd, s * 3.8, z0 + 6.4)
    # Antlers over the door (or on the porch gable).
    if P.get("antlers"):
        if porch == "gable":
            antlers(b, Face((0, door_face_y + 3.5), 0, 4), 0, 12.0, 0.75)
        elif P.get("balcony"):
            antlers(b, Face((0, door_face_y), 0, 4), 0, z2 - 1.3, 0.6)
        elif porch in ("columns", "lean"):
            antlers(b, Face((0, door_face_y), 0, 4), 0, z1 + 3.6, 0.9)
        else:
            antlers(b, Fd, 0, z0 + 9.6, 0.85)
    # Bell-cote on the ridge.
    if P.get("bell"):
        bx = P.get("bell_x", 0.0)
        tk = b["timber"]
        for s in (-1, 1):
            stroke(tk, (bx + s * 1.6, main.cy, main_zr - 1.6), (bx + s * 1.6, main.cy, main_zr + 4.4), (0, 1, 0), 0.5,
                   0.5, bevel=0.05)
        stroke(tk, (bx - 2.0, main.cy, main_zr + 3.8), (bx + 2.0, main.cy, main_zr + 3.8), (0, 1, 0), 0.5, 0.5,
               bevel=0.05)
        bell(b, (bx, main.cy, main_zr + 3.6), 0.8)
        gable_roof(b, "roof2", bx, main.cy, 1.8, 1.5, main_zr + 4.2, main_zr + 6.2, axis="y", over=0.4, verge=0.4,
                   t=0.4, lip=0.14, course=1.0, collide=False)
    # Front garden with a picket fence and a gate gap.
    yard = P.get("fence")
    if yard:
        fy0 = max(w.y1 for w in wings) + 0.5
        fy1 = max(front_y + 7.5, fy0 + 5.0)
        hw = min(W / 2 - 1.0, 13.0)
        fence(b, [(-2.4, fy1), (-hw, fy1), (-hw, fy0)], h=2.4, pickets=True, key="timber", rail="trim"
              if P.get("paint_fence") else "planks")
        fence(b, [(2.4, fy1), (hw, fy1), (hw, fy0)], h=2.4, pickets=True, key="timber", rail="trim"
              if P.get("paint_fence") else "planks")
        for s in (-1, 1):
            b["soil"].box((hw - 4.0, 1.6, 0.3), (s * (hw + 2.4) / 2, fy1 - 1.4, 0.1), bevel=0.1)
            for k in range(3):
                x = s * (3.8 + k * (hw - 5.0) / 2)
                bush(b, x, fy1 - 1.4, 0.75, seed=n * 7 + k * 3 + (s + 1), flowers="flowers" if k % 2 else "flowers2")
        footpath(b, Fd, 0, 4.4, 2, seed=n)
    if P.get("well"):
        wx, wy = P["well"]
        well(b, wx, wy)
    if P.get("woodpile"):
        wx, wy = P["woodpile"]
        woodpile(b, Matrix.Translation((wx, wy, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), 6.0, 4, log_len=2.2,
                 r=0.45)
    if P.get("barrels"):
        for (x, y) in P["barrels"]:
            barrel(b, x, y, 0, r=0.9, h=2.1)
    b.m.spot("Chief", (0, front_y + 4, 0), 0)
    return b.finish()


# Each chief house: a plan, materials, a roof and a few signature details. All 18 differ in silhouette.
CHIEFS = [
    # 1: classic Tudor hall, stone below, jettied timber above, gabled porch, two dormers, outside chimney, red banners.
    dict(plan="rect", W=28, D=16, lower="stone", upper="tudor", jet=1.2, roof="gable", porch="gable",
         dormers=(-8.0, 8.0), chimneys=[("ext", -1)], banner=(168, 52, 52), lanterns=True, pitch=1.05),
    # 2: L-plan with a round corner tower, plaster and close studding, slate hip roof, balcony, front garden.
    dict(plan="L", side=1, W=30, D=15, proj=7, ww=10, lower="plaster", upper="close", roof="hip", rc=SLATE_ROOF,
         tower=("round", -1), balcony=True, porch="columns", fence=True, lanterns=True, pitch=0.95, flag=True,
         banner=(60, 90, 160)),
    # 3: T-plan under fat thatch, stone and boards, a bell-cote and a covered well.
    dict(plan="T", W=30, D=14, proj=8, ww=11, lower="stone", upper="boards", roof="thatch", bell=True, bell_x=-8.0,
         well=(-11.0, 13.0), lanterns=True, chimneys=[("ridge", 0.6)], pitch=1.15),
    # 4: Cross-plan log hall, steep dark shingles, antlers, blue banners, woodpile.
    dict(plan="cross", W=32, D=14, proj=5, ww=11, lower="logs", upper="logs", roof="gable", rc=(124, 114, 100),
         pitch=1.6, antlers=True, banner=(60, 90, 160), woodpile=(-19.5, -2.0), barrels=[(9.0, 9.6), (10.8, 9.2)],
         kick=0.45),
    # 5: All-stone keep house with a square tower, clay hip roof and green banners.
    dict(plan="rect", W=26, D=18, lower="stone", upper="stone", roof="hip", rc=CLAY_ROOF, ratio=0.85,
         tower=("square", 1, 10.0, -6.0), banner=(70, 120, 70), lanterns=True, porch="gable", pitch=0.95,
         flag=True),
    # 6: L-plan, stone and Tudor 'x' frames, cross gables, lean-to porch, two ridge chimneys, a well.
    dict(plan="L", side=-1, W=32, D=15, proj=8, ww=11, lower="stone", upper="tudor", frame="x", roof="gable",
         porch="lean", chimneys=[("ridge", 0.45), ("ridge", -0.15)], well=(13.0, 12.0), dormers=(6.5,),
         shutters=True, shutter=(130, 70, 60)),
    # 7: wide thatched hall, plaster with chevron framing, column porch with roof, flower boxes, front garden.
    dict(plan="rect", W=34, D=16, lower="plaster", upper="tudor", frame="chevron", roof="thatch", porch="columns",
         boxes=True, fence=True, paint_fence=True, chimneys=[("ridge", -0.55), ("ridge", 0.55)], brick=True,
         pitch=1.1),
    # 8: T-plan with the wing behind... a front cross-gable, boards everywhere, slate gables, square tower, bell.
    dict(plan="T", W=28, D=15, proj=7, ww=10, lower="boards", upper="boards", roof="gable", rc=SLATE_ROOF,
         tower=("square", -1, -11.5, 1.5), bell=True, bell_x=8.0, porch="gable", shutters=True,
         shutter=(70, 96, 140), lanterns=True),
    # 9: cross-plan under slate hips, stone below, plaster above, purple banners, antlers, lanterns.
    dict(plan="cross", W=30, D=15, proj=6, ww=12, lower="stone", upper="plaster", roof="hip", rc=SLATE_ROOF,
         banner=(110, 70, 140), antlers=True, lanterns=True, pitch=1.0, chimneys=[("ext", 1)]),
    # 10: jettied close-studded front over stone, clay gable roof with three dormers, balcony, outside chimney.
    dict(plan="rect", W=30, D=15, lower="stone", upper="close", jet=1.4, roof="gable", rc=CLAY_ROOF,
         dormers=(-10.0, 10.0), balcony=True, chimneys=[("ext", 1)], boxes=True, pitch=1.0),
    # 11: L-plan log lower, boards upper, thatch, woodpile, well, antlers.
    dict(plan="L", side=1, W=28, D=14, proj=8, ww=8, lower="logs", upper="boards", roof="thatch",
         woodpile=(-17.5, -2.0), well=(-9.0, 12.5), antlers=True, chimneys=[("ridge", -0.5)], pitch=1.1),
    # 12: plaster with quoins, swept shingle hip roof, round tower on the right, gold banners, garden.
    dict(plan="rect", W=28, D=17, lower="plaster", upper="plaster", roof="hip", flare=1.0, ratio=1.0,
         tower=("round", 1), banner=(214, 160, 60), fence=True, shutters=True, shutter=(110, 60, 60), pitch=0.9,
         colors={"gold": (190, 60, 50)}),
    # 13: T-plan all stone, steep slate gables, a bell-cote, lanterns, double door.
    dict(plan="T", W=30, D=15, proj=7, ww=11, lower="stone", upper="stone", roof="gable", rc=SLATE_ROOF, pitch=1.45,
         bell=True, bell_x=-9.0, lanterns=True, double_door=True, chimneys=[("ext", -1), ("ext", 1)], kick=0.4),
    # 14: cross-plan, plaster ground floor, chevron timber above, mossy shingles, balcony, dormers.
    dict(plan="cross", W=32, D=14, proj=6, ww=11, lower="plaster", upper="tudor", frame="chevron", roof="gable",
         rc=MOSSY_ROOF, balcony=True, porch="columns", dormers=(-10.5, 10.5), shutters=True, boxes=True),
    # 15: long weatherboarded hall with Tudor upper, thatch, lean-to porch, antlers and red banners.
    dict(plan="rect", W=34, D=14, lower="boards", upper="tudor", frame="diag", roof="thatch", porch="lean",
         antlers=True, banner=(168, 52, 52), chimneys=[("ridge", 0.62)], brick=True, pitch=1.2),
    # 16: L-plan stone with close studding above, clay hip roofs, square tower with a flag, a well.
    dict(plan="L", side=-1, W=30, D=16, proj=7, ww=10, lower="stone", upper="close", roof="hip", rc=CLAY_ROOF,
         tower=("square", 1), flag=True, well=(12.5, 13.0), lanterns=True, pitch=0.95),
    # 17: a log hall turned gable-end to the street, a balcony with a green banner, a round tower behind.
    dict(plan="rect", axis="y", W=26, D=22, lower="logs", upper="logs", roof="gable", rc=G.shade(SHINGLE, 0.7),
         pitch=0.9, tower=("round", -1, -12.0, -7.0), banner=(70, 120, 70), balcony=True, kick=0.4,
         barrels=[(9.5, 13.6), (11.3, 13.2)], lanterns=True, woodpile=(16.5, -3.0)),
    # 18: U-plan stone and Tudor 'x' frames round a little courtyard, slate gables, twin outside chimneys, a column
    # porch, a bell-cote and a front garden.
    dict(plan="U", W=32, D=13, proj=8, ww=9, lower="stone", upper="tudor", frame="x", roof="gable", rc=SLATE_ROOF,
         pitch=1.2, chimneys=[("ext", -1, -3.0), ("ext", 1, -3.0)], porch="columns", bell=True, fence=True,
         lanterns=True),
]


MODELS = [
    ("VillageCottageA", village_cottage_a),
    ("VillageCottageB", village_cottage_b),
    ("VillageCottageC", village_cottage_c),
    ("VillageCottageD", village_cottage_d),
    ("VillageLonghouse", village_longhouse),
    ("VillageTwoStory", village_two_story),
    ("FarmHouse", farm_house),
    ("Barn", barn),
    ("Granary", granary),
    ("Stable", stable),
    ("Windmill", windmill),
    ("ChickenCoop", chicken_coop),
    ("WorkShed", work_shed),
    ("VillageShrine", village_shrine),
    ("VillageInn", village_inn),
] + [(f"ChiefHouse{i + 1}", (lambda i=i: chief_house(i + 1, CHIEFS[i]))) for i in range(len(CHIEFS))]

models = [fn() for name, fn in MODELS if G.wanted(name)]
G.save_batch("BuildingsVillage", models, "Buildings")

if "--stats" in G.args:
    for mdl in models:
        for p in mdl.parts:
            print(f"[stats] {mdl.name}.{p.name}: {sum(len(f.vertices) - 2 for f in p.object.data.polygons)}")
