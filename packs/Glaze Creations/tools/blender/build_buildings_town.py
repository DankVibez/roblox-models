"""Floor 1 market town buildings: twelve townhouses, the shops players walk into (general store, blacksmith, inn),
the Earl's manor, and the chapel, town hall, small shops, warehouse, stable, guard house, watch tower and town gate
(AGENTS.md > Models, README > Buildings and decor).

  blender --background --factory-startup --python tools/blender/build_buildings_town.py -- [--preview <folder>] [--only A,B]

Writes art/Buildings/BuildingsTown.blend/.fbx and src/server/Modules/AssetManifests/BuildingsTown.luau.
Every model's origin is the centre of its footprint at ground level, with the front door facing +Y. Spots the game
code uses: TownGeneralStore/TownInn "Shopkeeper"/"Innkeeper" + "Counter", TownBlacksmith "Smith" + "Counter",
EarlManor "Earl".
"""

import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G
from glazelib import V
G.reset()

import random  # noqa: E402

from mathutils import Matrix, Vector  # noqa: E402

TAU = 2 * math.pi
GAP = 0.012  # hairline gap between neighbouring blocks, so glazelib doesn't weld them together

# --------------------------------------------------------------------------------------------------------------------
# Palette (town: a step up from the villages)

PLASTER = (240, 230, 210)
TIMBER = (80, 52, 34)
STONE = (160, 154, 146)
CLAY = (176, 80, 52)
SLATE = (80, 86, 98)
GREEN = (70, 120, 90)
BLUE = (70, 100, 140)
BRASS = (196, 150, 70)
GLASS = (36, 42, 54)
CURTAIN = (190, 110, 70)
IRON = (52, 50, 58)
WOOD = (150, 104, 64)
LEAF = (86, 146, 70)
WARM = (255, 196, 112)

# key: (part name, colour, Roblox material, Part options). A Kit makes each Part the first time it's used, so a model
# only gets the meshes it needs, and everything of one colour and material lands in one mesh.
STYLE = {
    "plaster": ("Plaster", PLASTER, "Plaster", {"sharp": 35}),
    "plaster2": ("PlasterUpper", (226, 212, 186), "Plaster", {"sharp": 35}),
    "timber": ("Timber", TIMBER, "Wood", {"sharp": 35}),
    "wood": ("Wood", WOOD, "Wood", {"sharp": 35}),
    "paint": ("PaintedWood", (236, 230, 216), "Wood", {"sharp": 35}),
    "stone": ("Stone", STONE, "Limestone", {"smooth": False}),
    "stone_light": ("StoneTrim", (206, 200, 188), "Limestone", {"smooth": False}),
    "trim2": ("WindowStone", (218, 210, 194), "Limestone", {"smooth": False}),
    "stone_dark": ("Foundation", (112, 108, 106), "Cobblestone", {"smooth": False}),
    "clay": ("RoofTiles", CLAY, "ClayRoofTiles", {"smooth": False}),
    "clay_dark": ("RoofTilesBase", G.shade(CLAY, 0.66), "ClayRoofTiles", {"smooth": False}),
    "slate": ("RoofSlates", SLATE, "Slate", {"smooth": False}),
    "slate_dark": ("RoofSlatesBase", G.shade(SLATE, 0.68), "Slate", {"smooth": False}),
    "glass": ("Glass", GLASS, "Glass", {"smooth": False, "reflectance": 0.1}),
    "glass_clear": ("WindowGlass", (160, 196, 220), "Glass", {"smooth": False, "transparency": 0.6}),
    "curtain": ("Curtains", CURTAIN, "Fabric", {"sharp": 40}),
    "shutter": ("Shutters", GREEN, "Wood", {"sharp": 35}),
    "door": ("Door", (116, 74, 44), "Wood", {"sharp": 35}),
    "iron": ("Iron", IRON, "Metal", {"sharp": 40}),
    "brass": ("Brass", BRASS, "Metal", {"sharp": 40}),
    "flowers": ("Flowers", (228, 72, 98), "SmoothPlastic", {"smooth": False}),
    "flowers2": ("FlowersYellow", (250, 206, 84), "SmoothPlastic", {"smooth": False}),
    "leaves": ("Leaves", LEAF, "SmoothPlastic", {"smooth": False}),
    "lamp": ("LampGlow", WARM, "Neon", {"glow": {"range": 16, "brightness": 1.2}}),
    "pots": ("ChimneyPots", (184, 104, 72), "Brick", {"sharp": 40}),
    "awning_a": ("AwningStripe", (184, 56, 52), "Fabric", {"sharp": 40}),
    "awning_b": ("AwningCream", (242, 230, 204), "Fabric", {"sharp": 40}),
    "sign": ("SignBoard", (48, 72, 100), "Wood", {"sharp": 35}),
    "emblem": ("SignEmblem", (236, 182, 58), "SmoothPlastic", {"sharp": 40}),
    "goods": ("Goods", (206, 160, 96), "SmoothPlastic", {"sharp": 40}),
    "goods2": ("GoodsDark", (120, 60, 70), "SmoothPlastic", {"sharp": 40}),
    "floor": ("Floor", (156, 108, 68), "WoodPlanks", {"smooth": False}),
    "floor2": ("FloorAlt", (136, 92, 58), "WoodPlanks", {"smooth": False}),
    "ceiling": ("Ceiling", (120, 82, 52), "WoodPlanks", {"smooth": False}),
    "rug": ("Rug", (150, 46, 50), "Fabric", {"sharp": 40}),
    "rug2": ("RugBorder", (226, 186, 96), "Fabric", {"sharp": 40}),
    "cloth": ("Cloth", (210, 190, 150), "Fabric", {"sharp": 40}),
    "water": ("Water", (70, 130, 170), "Glass", {"smooth": False, "transparency": 0.25}),
    "hay": ("Hay", (222, 190, 96), "Grass", {"smooth": False}),
    "banner": ("Banner", (58, 84, 150), "Fabric", {"sharp": 40}),
    "gold": ("Gold", (236, 182, 58), "Metal", {"sharp": 40}),
    "candle": ("Candles", (240, 232, 210), "SmoothPlastic", {"sharp": 40}),
    "steel": ("Steel", (150, 156, 170), "Metal", {"sharp": 35}),
    "furn": ("Furniture", (100, 64, 40), "Wood", {"sharp": 35}),
    "coal": ("Coal", (44, 40, 46), "Slate", {"smooth": False}),
    "leather": ("Leather", (120, 76, 46), "Leather", {"sharp": 40}),
    "marble": ("MarbleLight", (232, 226, 214), "Marble", {"smooth": False}),
    "marble2": ("MarbleDark", (92, 84, 96), "Marble", {"smooth": False}),
    "wood2": ("Boards", (132, 92, 58), "WoodPlanks", {"sharp": 35}),
    "stained": ("StainedGlass", (92, 78, 178), "Glass", {"smooth": False, "reflectance": 0.1}),
    "stained2": ("StainedGlassRed", (196, 62, 72), "Glass", {"smooth": False, "reflectance": 0.1}),
}


class Kit:
    """One building: its glazelib Model, the Parts made so far (by STYLE key) and a random stream for small wobbles.
    Colour overrides per building: Kit("Name", "House", shutter=BLUE, plaster=(...))."""

    def __init__(self, name, role, enterable=False, **colors):
        self.m = G.Model(name, "Building", meta={"Role": role, "Tier": "Town", "Enterable": enterable})
        self.parts = {}
        self.colors = colors
        self.rng = random.Random(sum(ord(c) * (i + 1) for i, c in enumerate(name)))
        self.extra = {}

    def __call__(self, key):
        if key not in self.parts:
            name, color, mat, kw = self.extra.get(key) or STYLE[key]
            self.parts[key] = self.m.part(name, self.colors.get(key, color), mat, **kw)
        return self.parts[key]

    def add(self, key, name, color, material, **kw):
        """A building-specific Part (a key STYLE doesn't have)."""
        self.extra[key] = (name, color, material, kw)
        return key

    def light(self, name, color=WARM, rng=16, bright=1.3):
        """A separate Neon Part with its own PointLight (Studio puts the light at the mesh's centre, so each lamp
        that should light its own corner of a room needs its own Part)."""
        return self.m.part(name, color, "Neon", glow={"range": rng, "brightness": bright})

    def col(self, size, at, r=None, shape="Box"):
        self.m.collider(size, at, r=r, shape=shape)

    def j(self, a):
        return self.rng.uniform(-a, a)


# --------------------------------------------------------------------------------------------------------------------
# Frames: every building piece is placed in a local frame (a wall face, a piece of furniture).


def rz(deg):
    return Matrix.Rotation(math.radians(deg), 4, "Z")


def as_m(r):
    if r is None:
        return Matrix.Identity(4)
    return r if isinstance(r, Matrix) else G.rot(*r)


def frame_m(z_axis, y_hint):
    """Rotation (4x4) whose local Z runs along z_axis and local Y points as close to y_hint as it can."""
    z = V(z_axis).normalized()
    x = V(y_hint).cross(z)
    if x.length < 1e-6:
        x = V(1, 0, 0).cross(z) if abs(z.x) < 0.9 else V(0, 1, 0).cross(z)
    x.normalize()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed().to_4x4()


def arc(a0, a1, n):
    return [a0 + (a1 - a0) * i / n for i in range(n + 1)]


SQ = [(1, 1), (-1, 1), (-1, -1), (1, -1)]


class Loc:
    """A local frame: a position plus a turn about Z. On a wall face (see faces()), local x runs along the wall,
    local y points out of it and z is the height above the ground."""

    def __init__(self, at=(0, 0, 0), yaw=0.0, M=None):
        self.M = M if M is not None else Matrix.Translation(V(at)) @ rz(yaw)
        self.R = self.M.to_3x3().to_4x4()

    def p(self, x=0.0, y=0.0, z=0.0):
        if isinstance(x, (tuple, list, Vector)):
            x, y, z = x
        return self.M @ V(x, y, z)

    def d(self, x, y, z):
        return self.R.to_3x3() @ V(x, y, z)

    def sub(self, at=(0, 0, 0), yaw=0.0):
        return Loc(M=self.M @ Matrix.Translation(V(at)) @ rz(yaw))

    def box(self, part, size, at, r=None, bevel=0.0, seg=1):
        return part.box(size, self.p(at), r=self.R @ as_m(r), bevel=bevel, segments=seg)

    def cyl(self, part, r1, r2, a, b, seg=12, caps=True):
        return part.cylinder(r1, r2, self.p(a), self.p(b), segments=seg, caps=caps)

    def lathe(self, part, profile, a, b=None, seg=16):
        """profile: [(radius, studs along a->b)]; b defaults to straight up."""
        a = V(a)
        top = max(h for _, h in profile)
        b = a + V(0, 0, top) if b is None else V(b)
        n = (b - a).length
        return part.lathe([(r, h / n) for r, h in profile], self.p(a), self.p(b), segments=seg)

    def ball(self, part, radius, at, r=None, seg=12, rings=8):
        return part.ball(radius, self.p(at), r=self.R @ as_m(r), segments=seg, rings=rings)

    def ico(self, part, radius, at, r=None):
        return part.ico(radius, self.p(at), r=self.R @ as_m(r), subdivisions=1)

    def plate(self, part, outline, th, at=(0, 0, 0), r=None, bevel=0.0):
        """outline: [(x, z)] in the local XZ plane, th thick along local y, centred on `at`."""
        return part.plate(outline, th, at=self.p(at), r=self.R @ as_m(r), bevel=bevel)

    def tube(self, part, pts, radii, seg=8, profile=None, up=(0, 0, 1)):
        return part.tube([self.p(q) for q in pts], radii, segments=seg, profile=profile, up=self.d(*up))

    def torus(self, part, major, minor, at, r=None, seg=16, sides=6):
        return part.torus(major, minor, self.p(at), r=self.R @ as_m(r), segments=seg, sides=sides)

    def bar(self, part, p0, p1, w, d, hint=(0, 1, 0), bevel=0.0, seg=1):
        """A box from p0 to p1: w wide and d deep (d along `hint`, by default out of the wall)."""
        p0, p1 = V(p0), V(p1)
        return self.box(part, (w, d, (p1 - p0).length), (p0 + p1) / 2, r=frame_m(p1 - p0, hint), bevel=bevel,
                        seg=seg)

    def col(self, k, size, at, r=None, shape="Box"):
        k.m.collider(size, self.p(at), r=self.R @ as_m(r), shape=shape)


def faces(x0, x1, y0, y1):
    """The four outer wall faces of a box footprint: {side: (Loc, half length)}. Local x runs left to right as you
    look at the wall from outside... mirrored for back/left, which doesn't matter for symmetric layouts."""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    return {"front": (Loc((cx, y1, 0), 0), hx), "back": (Loc((cx, y0, 0), 180), hx),
            "right": (Loc((x1, cy, 0), -90), hy), "left": (Loc((x0, cy, 0), 90), hy)}


def spread(n, half, margin=0.0):
    return [-half + margin + (2 * (half - margin)) * (i + 0.5) / n for i in range(n)]


def lerp(a, b, t):
    return a + (b - a) * t


# --------------------------------------------------------------------------------------------------------------------
# Masonry and bodies


def plinth(k, x0, x1, y0, y1, top=0.6, out=0.35, key="stone_dark", bottom=-2.0, sides="fblr"):
    """The foundation: a core plus a ring of big bevelled blocks round the footprint, from 2 below ground to `top`."""
    p = k(key)
    X0, X1, Y0, Y1 = x0 - out, x1 + out, y0 - out, y1 + out
    h = top - bottom
    p.box((X1 - X0 - 1.0, Y1 - Y0 - 1.0, h - 0.2), ((X0 + X1) / 2, (Y0 + Y1) / 2, bottom + (h - 0.2) / 2))
    runs = []
    if "f" in sides:
        runs.append(((X0, Y1 - 0.45), (X1, Y1 - 0.45), 0))
    if "b" in sides:
        runs.append(((X0, Y0 + 0.45), (X1, Y0 + 0.45), 0))
    if "l" in sides:
        runs.append(((X0 + 0.45, Y0 + 0.9), (X0 + 0.45, Y1 - 0.9), 1))
    if "r" in sides:
        runs.append(((X1 - 0.45, Y0 + 0.9), (X1 - 0.45, Y1 - 0.9), 1))
    for (ax, ay), (bx, by), axis in runs:
        length = abs(bx - ax) + abs(by - ay)
        t = 0.0
        while t < length - 0.05:
            bl = min(k.rng.uniform(2.0, 3.4), length - t)
            if length - t - bl < 1.0:
                bl = length - t
            c = t + bl / 2
            hh = h + k.j(0.05)
            if axis == 0:
                p.box((bl - GAP * 2, 0.9, hh), (ax + c, ay, bottom + hh / 2), bevel=0.12, segments=1)
            else:
                p.box((0.9, bl - GAP * 2, hh), (ax, ay + c, bottom + hh / 2), bevel=0.12, segments=1)
            t += bl


def courses(k, key, box, z0, z1, course=1.25, bevel=0.09, inset=0.0):
    """A stone storey as stacked courses (alternate courses a hair proud), so the bevels read as mortar lines."""
    x0, x1, y0, y1 = box
    p = k(key)
    n = max(1, round((z1 - z0) / course))
    hh = (z1 - z0) / n
    for i in range(n):
        g = 0.07 if i % 2 else 0.0
        p.box((x1 - x0 + g - inset * 2, y1 - y0 + g - inset * 2, hh - GAP), ((x0 + x1) / 2, (y0 + y1) / 2,
              z0 + hh * (i + 0.5)), bevel=bevel, segments=1)


def body(k, key, box, z0, z1, bevel=0.15):
    x0, x1, y0, y1 = box
    k(key).box((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), bevel=bevel,
               segments=1)


def quoins(k, x, y, sx, sy, z0, z1, key="stone_light", h=1.5, long=2.2, short=1.3, out=0.16):
    """Corner stones at the corner (x, y) of a wall, alternating long and short faces. sx, sy: which way is out."""
    p = k(key)
    n = max(1, round((z1 - z0) / h))
    hh = (z1 - z0) / n
    for i in range(n):
        lx, ly = (long, short) if i % 2 == 0 else (short, long)
        p.box((lx, ly, hh - 0.12), (x - sx * (lx / 2 - out), y - sy * (ly / 2 - out), z0 + hh * (i + 0.5)),
              bevel=0.07, segments=1)


def all_quoins(k, box, z0, z1, **kw):
    x0, x1, y0, y1 = box
    for x, sx in ((x0, -1), (x1, 1)):
        for y, sy in ((y0, -1), (y1, 1)):
            quoins(k, x, y, sx, sy, z0, z1, **kw)


def band(k, key, box, z, h=0.5, out=0.3, bevel=0.06, sides="fblr"):
    """A moulding round the outside of the walls at height z (string course, cornice layer, jetty beam)."""
    x0, x1, y0, y1 = box
    p = k(key)
    if "f" in sides:
        p.box((x1 - x0 + 2 * out, out + 0.3, h), ((x0 + x1) / 2, y1 + (out - 0.3) / 2, z), bevel=bevel, segments=1)
    if "b" in sides:
        p.box((x1 - x0 + 2 * out, out + 0.3, h), ((x0 + x1) / 2, y0 - (out - 0.3) / 2, z), bevel=bevel, segments=1)
    if "r" in sides:
        p.box((out + 0.3, y1 - y0 + 2 * out - 0.02, h - 0.01), (x1 + (out - 0.3) / 2, (y0 + y1) / 2, z),
              bevel=bevel, segments=1)
    if "l" in sides:
        p.box((out + 0.3, y1 - y0 + 2 * out - 0.02, h - 0.01), (x0 - (out - 0.3) / 2, (y0 + y1) / 2, z),
              bevel=bevel, segments=1)


def cornice(k, key, box, z, layers=((0.25, 0.35), (0.5, 0.3), (0.75, 0.4)), sides="fblr"):
    """A stepped cornice: bands growing outwards going up."""
    zz = z
    for out, h in layers:
        band(k, key, box, zz + h / 2, h=h, out=out, sides=sides)
        zz += h
    return zz


def chimney(k, x, y, z0, z1, w=2.6, d=2.4, key="stone", trim="stone_light", pots=2, col=True):
    """A stone chimney stack of courses, a band and a cap, with clay pots on top."""
    p = k(key)
    n = max(1, round((z1 - z0) / 1.5))
    hh = (z1 - z0) / n
    for i in range(n):
        g = 0.08 if i % 2 else 0.0
        p.box((w + g, d + g, hh - GAP), (x, y, z0 + hh * (i + 0.5)), bevel=0.08, segments=1)
    k(trim).box((w + 0.45, d + 0.45, 0.4), (x, y, z1 - 1.3), bevel=0.07, segments=1)
    k(trim).box((w + 0.7, d + 0.7, 0.5), (x, y, z1 + 0.25), bevel=0.09, segments=1)
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * (w * 0.42)
        k("pots").lathe([(0.0, 0.0), (0.44, 0.0), (0.37, 0.35), (0.35, 1.0), (0.45, 1.15), (0.45, 1.4), (0.28, 1.4),
                         (0.27, 0.9), (0.0, 0.9)], (px, y, z1 + 0.5), segments=8)
    if col:
        k.col((w, d, z1 - max(z0, 0)), (x, y, (z1 + max(z0, 0)) / 2))


# --------------------------------------------------------------------------------------------------------------------
# Roofs


def slope_R(s, a):
    """Rotation of one roof slope: columns (along the ridge, down the slope, out of the roof)."""
    ca, sa = math.cos(a), math.sin(a)
    X, D, N = V(s, 0, 0), V(0, s * ca, -sa), V(0, s * sa, ca)
    return Matrix(((X.x, D.x, N.x, 0), (X.y, D.y, N.y, 0), (X.z, D.z, N.z, 0), (0, 0, 0, 1)))


def gable_roof(k, cx, cy, length, span, z0, rise, axis="x", over_end=1.0, over_eave=1.3, style="clay", thick=0.6,
               ridge=True, barge="timber", collide=True, sides=(1, -1), finial=False):
    """A gable roof over walls `length` long (along the ridge) and `span` across, whose tops are at z0. axis: the
    ridge runs along world X ("x") or Y ("y"). style "clay" lays rows of barrel tiles, "slate" staggered courses."""
    L0 = Loc((cx, cy, 0), 0 if axis == "x" else 90)
    half = span / 2
    a = math.atan2(rise, half)
    ca = math.cos(a)
    zr = z0 + rise
    slen = (half + over_eave) / ca
    hl = length / 2 + over_end
    under, tiles = k(style + "_dark"), k(style)
    for s in sides:
        R = slope_R(s, a)
        R3 = R.to_3x3()

        def sp(u, v, w, R3=R3):
            return V(0, 0, zr) + R3 @ V(u, v, w)

        L0.box(under, (2 * hl, slen + 0.35, thick), sp(0, slen / 2 - 0.175, thick / 2), r=R)
        if style == "clay":
            nu = max(2, round(2 * hl / 1.75))
            du = 2 * hl / nu
            nv = max(2, round((slen - 0.2) / 1.8))
            dv = (slen - 0.2) / nv
            for i in range(nu):
                u = -hl + du * (i + 0.5)
                for jv in range(nv):
                    v0 = 0.2 + dv * jv
                    L0.cyl(tiles, du * 0.28, du * 0.35, sp(u, v0, thick + 0.12), sp(u, v0 + dv + 0.16, thick + 0.12),
                           seg=5)
        else:
            nv = max(2, round(slen / 1.3))
            dv = slen / nv
            for jv in range(nv):
                v0 = dv * jv
                u = -hl - (k.rng.uniform(0.4, 1.0) if jv % 2 else 0.0)
                while u < hl - 0.2:
                    pw = k.rng.uniform(1.5, 2.6)
                    ua, ub = max(u, -hl), min(u + pw, hl)
                    if ub - ua > 0.4:
                        L0.box(tiles, (ub - ua - 0.12, dv * 1.22, 0.2), sp((ua + ub) / 2, v0 + dv * 0.6, thick + 0.11),
                               r=R @ G.rot(6, 0, 0))
                    u += pw
        if barge:
            for e in (1, -1):
                L0.box(k(barge), (0.42, slen + 0.2, thick + 0.55), sp(e * s * (hl + 0.05), slen / 2 - 0.1,
                                                                      thick / 2 - 0.12), r=R, bevel=0.06)
    if ridge:
        zc = zr + thick / ca
        if style == "clay":
            L0.cyl(tiles, 0.62, 0.62, (-hl - 0.2, 0, zc), (hl + 0.2, 0, zc), seg=8)
            for e in (1, -1):
                L0.ball(tiles, (0.3, 0.7, 0.7), (e * (hl + 0.2), 0, zc), seg=8, rings=6)
        else:
            L0.box(under, (2 * hl + 0.3, 0.95, 0.95), (0, 0, zc - 0.05), r=(45, 0, 0), bevel=0.06)
    if finial:
        for e in (1, -1):
            L0.lathe(k("timber" if barge else style), [(0.0, 0.0), (0.22, 0.0), (0.22, 1.2), (0.32, 1.35), (0.0, 2.0)],
                     (e * (hl + 0.1), 0, zr + thick / ca - 0.3), seg=6)
    if collide:
        for s in sides:
            L0.col(k, (length + over_end, half + over_eave * 0.5, rise), (0, s * (half + over_eave * 0.5) / 2,
                   z0 + rise / 2), r=rz(0 if s > 0 else 180), shape="Wedge")
    return {"L": L0, "a": a, "zr": zr, "z0": z0, "half": half, "thick": thick, "hl": hl, "slen": slen}


def roof_z(info, y):
    """Height of the top of a gable roof's surface at local distance y from the ridge."""
    return info["zr"] - abs(y) * math.tan(info["a"]) + info["thick"] / math.cos(info["a"])


def gable_fill(k, key, L, half, z0, rise, th=1.0, out=0.0):
    """The triangle of wall under a gable (in face L's plane, th thick going inwards)."""
    L.plate(k(key), [(-half, z0 - 0.05), (half, z0 - 0.05), (0, z0 + rise)], th, at=(0, out - th / 2, 0))


def hip_roof(k, cx, cy, hx, hy, z0, rise=None, over=1.3, style="slate", thick=0.6, profile=None, collide=True,
             ridge=True):
    """A hipped roof over walls of half size hx by hy (hy <= hx: the ridge runs along X), built as stepped bands.
    profile: [(inset, z)] break points from the wall top (0, z0) up to the ridge (hy, top); default one slope."""
    if profile is None:
        profile = [(0.0, z0), (hy, z0 + rise)]
    (i0, za), (i1, zb) = profile[0], profile[1]
    slope = (zb - za) / (i1 - i0)
    pts = [(-over, za - over * slope)] + list(profile[1:])
    samples = [pts[0]]
    for (ia, za), (ib, zb) in zip(pts, pts[1:]):
        n = max(1, round(math.hypot(ib - ia, zb - za) / 1.4))
        samples += [(lerp(ia, ib, t / n), lerp(za, zb, t / n)) for t in range(1, n + 1)]

    def ring(inset, z, grow=0.0, dz=0.0):
        rx, ry = max(hx - inset + grow, 0.0), max(hy - inset + grow, 0.0)
        return [V(cx + rx, cy + ry, z + dz), V(cx - rx, cy + ry, z + dz), V(cx - rx, cy - ry, z + dz),
                V(cx + rx, cy - ry, z + dz)]

    under, tiles = k(style + "_dark"), k(style)
    under.loft([ring(i, z, dz=-thick) for i, z in samples[:-1]] + [ring(samples[-1][0], samples[-1][1], dz=-0.2)])
    for (ia, za), (ib, zb) in zip(samples, samples[1:]):
        rings = [ring(ia, za, grow=0.2, dz=0.14), ring(ib, zb, dz=0.04), ring(ib, zb, dz=-0.4), ring(ia, za, dz=-0.4)]
        tiles.loft(rings + [ring(ia, za, grow=0.2, dz=0.14)], cap_start=False, cap_end=False)
    itop, ztop = samples[-1]
    rh = max(hx - itop, 0.0)
    if ridge:
        if rh > 0.3:
            under.box((2 * rh + 0.6, 0.9, 0.9), (cx, cy, ztop + 0.12), r=(45, 0, 0), bevel=0.05)
        # caps down the hips, through each profile break
        for sx in (1, -1):
            for sy in (1, -1):
                corner = [V(cx + sx * max(hx - i, 0), cy + sy * max(hy - i, 0), z + 0.2) for i, z in pts]
                for p0, p1 in zip(corner, corner[1:]):
                    d = p1 - p0
                    if d.length > 0.2:
                        under.box((0.75, 0.75, d.length + 0.3), (p0 + p1) / 2,
                                  r=frame_m(d, V(sx, sy, 0)) @ G.rot(0, 0, 45), bevel=0.04)
    if collide:
        zt = profile[-1][1]
        if len(profile) > 2:
            im, zm = profile[1]
            k.col((2 * (hx - im / 2), 2 * (hy - im / 2), zm - z0), (cx, cy, (z0 + zm) / 2))
            hxx, hyy, zs = hx - im, hy - im, zm
        else:
            hxx, hyy, zs = hx, hy, z0
        for s in (1, -1):
            k.col((2 * hxx, hyy, zt - zs), (cx, cy + s * hyy / 2, (zs + zt) / 2), r=rz(0 if s > 0 else 180),
                  shape="Wedge")
    return {"top": ztop, "samples": samples}


def cone_roof(k, cx, cy, r, z0, h, over=0.8, style="slate", seg=16, finial="brass", col=True):
    """A conical turret roof with stepped courses and a finial."""
    re = r + over
    ze = z0 - over * h / r
    H = z0 + h - ze
    n = max(3, round(math.hypot(re, H) / 1.25))
    prof = [(0.0, 0.0), (re * 0.9, 0.0)]
    for j in range(n):
        t0, t1 = j / n, (j + 1) / n
        prof += [(re * (1 - t0) + 0.24, H * t0 + 0.05), (re * (1 - t1), H * t1)]
    k(style).lathe(prof, (cx, cy, ze), segments=seg)
    if finial:
        k(finial).lathe([(0.0, 0.0), (0.3, 0.0), (0.22, 0.5), (0.4, 0.9), (0.22, 1.3), (0.1, 1.4), (0.08, 2.6),
                         (0.0, 3.0)], (cx, cy, z0 + h - 0.3), segments=8)
    if col:
        k.col((r * 1.4, r * 1.4, h * 0.5), (cx, cy, z0 + h * 0.25))


# --------------------------------------------------------------------------------------------------------------------
# Wall details: timber framing, windows, doors, jetties


def arch_ring(part, L, u, zs, r0, r1, out, depth, n=7, key=None, key_up=0.35):
    """Wedge stones (or boards) round a semicircular arch springing at height zs."""
    for i in range(n):
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        big = key is not None and i == n // 2
        ra, rb = r0 - (0.12 if big else 0), r1 + (key_up if big else 0)
        rm = (ra + rb) / 2
        chord = 2 * rm * math.sin((a1 - a0) / 2) - 0.05
        dd = depth + (0.12 if big else 0)
        L.box(key if big else part, (rb - ra, dd, chord), (u + math.cos(am) * rm, out + dd / 2, zs + math.sin(am) * rm),
              r=(0, -math.degrees(am), 0), bevel=0.05 if big else 0.0)


def timber_frame(k, L, u0, u1, z0, z1, wins=(), pattern="x", pw=0.6, d=0.3, key="timber", out=0.0, mid=True):
    """Half-timbering on one storey of a wall: sole and top plates, corner posts, posts beside every opening and
    braces in the blank panels. wins: [(u, w, z_bottom, z_top)] openings (doors reach down to z0).
    pattern: x, diag, chevron, studs, lozenge, curved."""
    p = k(key)
    j = k.j

    def bar(a, b, w=pw * 0.78, dd=d):
        L.bar(p, (a[0] + j(0.05), out + dd / 2, a[1] + j(0.04)), (b[0] + j(0.05), out + dd / 2, b[1] + j(0.04)), w, dd)

    def brace(x0, x1, za, zb, pat):
        xm, zm = (x0 + x1) / 2, (za + zb) / 2
        if pat == "x":
            bar((x0, za), (x1, zb))
            bar((x0, zb), (x1, za))
        elif pat == "diag":
            if xm < (u0 + u1) / 2:
                bar((x0, za), (x1, zb))
            else:
                bar((x0, zb), (x1, za))
        elif pat == "chevron":
            bar((x0, za), (xm, zb))
            bar((x1, za), (xm, zb))
        elif pat == "studs":
            n = max(1, round((x1 - x0) / 1.15))
            for i in range(1, n):
                bar((lerp(x0, x1, i / n), za), (lerp(x0, x1, i / n), zb), w=pw * 0.6)
        elif pat == "lozenge":
            q = [(xm, za), (x1, zm), (xm, zb), (x0, zm)]
            for a, b in zip(q, q[1:] + q[:1]):
                bar(a, b, w=pw * 0.6)
        elif pat == "curved":
            for s, xa in ((1, x0), (-1, x1)):
                pts = [(xa, out + d / 2, lerp(za, zb, 0.25)), (xa + s * (x1 - x0) * 0.12, out + d / 2, lerp(za, zb, 0.62)),
                       (xa + s * (x1 - x0) * 0.32, out + d / 2, lerp(za, zb, 0.88)), (xm, out + d / 2, zb)]
                L.tube(p, pts, [pw * 0.36] * 4, profile=SQ, up=(0, 1, 0))

    # plates and corner posts
    bar((u0 - 0.03, z0 + pw / 2), (u1 + 0.03, z0 + pw / 2), w=pw, dd=d + 0.04)
    bar((u0 - 0.03, z1 - pw / 2), (u1 + 0.03, z1 - pw / 2), w=pw, dd=d + 0.04)
    posts = [u0 + pw / 2, u1 - pw / 2]
    spans = sorted((wu - ww / 2 - pw, wu + ww / 2 + pw, (wu, ww, wb, wt)) for wu, ww, wb, wt in wins)
    blanks = []
    cur = u0 + pw
    for a, b, (wu, ww, wb, wt) in spans:
        posts += [a + pw / 2, b - pw / 2]
        if a - cur > 0.9:
            blanks.append((cur, a))
        cur = max(cur, b)
        if wb - z0 > pw * 1.5:
            bar((a + pw / 2, wb - pw * 0.4), (b - pw / 2, wb - pw * 0.4), w=pw * 0.8)
            lo, hi = z0 + pw, wb - pw * 0.8
            if hi - lo > 1.6 and pattern not in ("studs",):
                brace(a + pw, b - pw, lo, hi, "x" if pattern in ("x", "diag") else ("lozenge" if pattern == "lozenge"
                                                                                       else "chevron"))
        if z1 - wt > pw * 1.5:
            bar((a + pw / 2, wt + pw * 0.4), (b - pw / 2, wt + pw * 0.4), w=pw * 0.8)
    if u1 - pw - cur > 0.9:
        blanks.append((cur, u1 - pw))
    for a, b in blanks:
        n = max(1, round((b - a) / 3.6))
        edges = [lerp(a, b, i / n) for i in range(n + 1)]
        posts += edges[1:-1]
        za, zb = z0 + pw, z1 - pw
        tall = zb - za > 6.5 and mid and pattern != "studs"
        if tall:
            zm = lerp(za, zb, 0.45)
            bar((a, zm), (b, zm), w=pw * 0.8)
        for c0, c1 in zip(edges, edges[1:]):
            x0 = c0 + (pw / 2 if c0 != a else 0)
            x1 = c1 - (pw / 2 if c1 != b else 0)
            if tall:
                brace(x0, x1, za, zm - pw * 0.4, pattern)
                brace(x0, x1, zm + pw * 0.4, zb, pattern)
            else:
                brace(x0, x1, za, zb, pattern)
    for x in posts:
        bar((x, z0 + pw * 0.9), (x, z1 - pw * 0.9), w=pw, dd=d + 0.06)


def curtains(k, L, u, z0, w, h, y):
    cw = w * 0.3
    for s in (-1, 1):
        pts = [(s * w / 2, h * 0.97), (s * (w / 2 - cw), h * 0.97), (s * (w / 2 - cw * 0.32), h * 0.5),
               (s * (w / 2 - cw * 0.62), h * 0.03), (s * w / 2, h * 0.03)]
        if s < 0:
            pts.reverse()
        L.plate(k("curtain"), [(u + x, z0 + z) for x, z in pts], 0.06, at=(0, y, 0))
    L.box(k("curtain"), (w, 0.08, h * 0.13), (u, y + 0.02, z0 + h * 0.91))


def foliage(k, L, u0, u1, y, z, seed=0, fl="flowers", trail=True):
    """Leaves and flowers along a planter or window box top (z is the soil line)."""
    rng = random.Random(seed)
    n = max(2, round((u1 - u0) / 0.75))
    for i in range(n + 1):
        uu = lerp(u0, u1, i / n)
        L.ico(k("leaves"), (0.42, 0.36, 0.32), (uu, y + rng.uniform(-0.15, 0.15), z + 0.15 + rng.uniform(0, 0.1)),
              r=(0, 0, rng.uniform(0, 90)))
    for i in range(n):
        uu = lerp(u0, u1, (i + 0.5) / n) + rng.uniform(-0.12, 0.12)
        L.ico(k(fl), 0.18, (uu, y + rng.uniform(-0.25, 0.3), z + 0.48 + rng.uniform(0, 0.1)))
    if trail:
        for i in range(0, n, 2):
            uu = lerp(u0, u1, (i + 0.5) / n)
            L.ico(k("leaves"), (0.22, 0.16, 0.42), (uu, y + 0.48, z - 0.35 - rng.uniform(0, 0.2)))


def planter(k, L, u, z, w, out=0.0, seed=0, key="timber", fl="flowers"):
    """A window box hung under a sill at height z."""
    L.box(k(key), (w, 1.0, 0.8), (u, out + 0.5, z - 0.45), bevel=0.08)
    foliage(k, L, u - w / 2 + 0.35, u + w / 2 - 0.35, out + 0.55, z - 0.1, seed, fl=fl)


def window(k, L, u, z0, w, h, frame="timber", jambs=True, head=True, sill="stone_light", shutters=None, wbox=False,
           drapes=True, arch=False, bars="timber", glass="glass", out=0.0, keystone=None, ft=0.36, fd=0.42,
           fl="flowers", lattice=False):
    """A window on face L, its glass from z0 up h. jambs/head: frame posts and lintel (leave them off when timber
    framing already frames the opening). shutters: None, "board" or "louvre"."""
    fp = k(frame)
    r = w / 2
    gz = z0 + h / 2
    if arch:
        outline = [(u - r, z0), (u + r, z0)] + [(u + math.cos(a) * r, z0 + h - r + math.sin(a) * r)
                                                for a in arc(0, math.pi, 10)[1:-1]]
        L.plate(k(glass), outline, 0.12, at=(0, out + 0.06, 0))
    else:
        L.box(k(glass), (w + 0.05, 0.12, h + 0.05), (u, out + 0.06, gz))
    jh = h - r if arch else h
    if jambs:
        for s in (-1, 1):
            L.box(fp, (ft, fd, jh + 0.1), (u + s * (r + ft / 2), out + fd / 2, z0 + jh / 2))
    if arch:
        arch_ring(fp, L, u, z0 + jh, r, r + ft + 0.12, out, fd, n=7, key=k(keystone) if keystone else None)
    elif head:
        L.box(fp, (w + 2 * ft + 0.4, fd + 0.1, 0.5), (u, out + (fd + 0.1) / 2, z0 + h + 0.25), bevel=0.06)
    if sill:
        L.box(k(sill), (w + 2 * ft + 0.6, fd + 0.35, 0.32), (u, out + (fd + 0.35) / 2, z0 - 0.16), bevel=0.06)
    if drapes:
        curtains(k, L, u, z0, w, jh if arch else h, out + 0.16)
    if lattice:
        lp = k("iron")
        step = 1.15
        for c in [i * step for i in range(-12, 13)]:
            for sgn in (1, -1):
                # line x = u + sgn * (z - gz) + c, clipped to the pane
                pts = []
                for zz in (z0, z0 + jh):
                    x = u + sgn * (zz - gz) + c
                    if u - r <= x <= u + r:
                        pts.append((x, zz))
                for xx in (u - r, u + r):
                    zz = gz + (xx - u - c) * sgn
                    if z0 <= zz <= z0 + jh:
                        pts.append((xx, zz))
                pts = sorted(set((round(a, 3), round(b, 3)) for a, b in pts))
                if len(pts) >= 2 and math.dist(pts[0], pts[-1]) > 0.3:
                    L.bar(lp, (pts[0][0], out + 0.2, pts[0][1]), (pts[-1][0], out + 0.2, pts[-1][1]), 0.06, 0.06)
    elif bars:
        bp = k(bars)
        L.box(bp, (0.14, 0.16, h - 0.05), (u, out + 0.22, gz))
        L.box(bp, (w, 0.16, 0.14), (u, out + 0.22, z0 + (jh * 0.62 if not arch else jh)))
    if shutters and not arch:
        sw = w / 2 + 0.1
        sp = k("shutter")
        for s in (-1, 1):
            cx = u + s * (r + ft + sw / 2 + 0.05)
            if shutters == "louvre":
                for zz in (z0 + 0.08, z0 + h - 0.08):
                    L.box(sp, (sw, 0.2, 0.22), (cx, out + 0.1, zz))
                for xx in (cx - sw / 2 + 0.1, cx + sw / 2 - 0.1):
                    L.box(sp, (0.2, 0.2, h), (xx, out + 0.1, gz))
                L.box(sp, (sw - 0.2, 0.08, h - 0.2), (cx, out + 0.04, gz))
                nl = max(3, round(h / 0.7))
                for i in range(nl):
                    L.box(sp, (sw - 0.3, 0.06, 0.36), (cx, out + 0.14, z0 + 0.2 + (h - 0.4) * (i + 0.5) / nl),
                          r=(-38, 0, 0))
            else:
                L.box(sp, (sw, 0.16, h), (cx, out + 0.08, gz), bevel=0.04)
                for zz in (z0 + h * 0.2, z0 + h * 0.8):
                    L.box(sp, (sw - 0.25, 0.12, 0.34), (cx, out + 0.2, zz))
                L.bar(sp, (cx - s * (sw / 2 - 0.2), out + 0.2, z0 + h * 0.24), (cx + s * (sw / 2 - 0.2), out + 0.2,
                      z0 + h * 0.76), 0.26, 0.1)
            for zz in (z0 + h * 0.2, z0 + h * 0.8):
                L.box(k("iron"), (sw * 0.55, 0.06, 0.12), (cx - s * sw * 0.2, out + 0.3, zz))
    if wbox:
        planter(k, L, u, z0 - 0.3, w + 2 * ft + 0.2, out=out + 0.1, seed=int(abs(u) * 10 + z0), fl=fl)


def door_leaf(part, L, u, z0, w, h, arch, y, th=0.24):
    n = max(3, round(w / 0.85))
    pw = w / n
    r = w / 2
    for i in range(n):
        xa, xb = u - r + i * pw + 0.03, u - r + (i + 1) * pw - 0.03
        if arch:
            def top(x):
                return z0 + h - r + math.sqrt(max(0.0, r * r - (x - u) ** 2))
            xm = (xa + xb) / 2
            L.plate(part, [(xa, z0), (xb, z0), (xb, top(xb)), (xm, top(xm)), (xa, top(xa))], th, at=(0, y + th / 2, 0))
        else:
            L.box(part, (pw - 0.06, th, h), (u - r + (i + 0.5) * pw, y + th / 2, z0 + h / 2), bevel=0.04)


def door(k, L, u, z0=0.6, w=4.4, h=8.0, frame="timber", leaf="door", arch=False, step="stone_light", out=0.0,
         jambs=True, double=False, open_=False, ft=0.5, fd=0.5, glazed=False, studs=False):
    """A plank door (shut unless open_) with a frame, iron straps, a brass ring handle and a step."""
    fp = k(frame)
    r = w / 2
    jh = h - r if arch else h
    if jambs:
        for s in (-1, 1):
            L.box(fp, (ft, fd, jh + 0.2), (u + s * (r + ft / 2), out + fd / 2, z0 + jh / 2), bevel=0.06)
    if arch:
        arch_ring(fp, L, u, z0 + jh, r, r + ft + 0.2, out, fd, n=7, key=fp, key_up=0.45)
    elif jambs:
        L.box(fp, (w + 2 * ft + 0.5, fd + 0.1, 0.7), (u, out + (fd + 0.1) / 2, z0 + h + 0.35), bevel=0.08)
    if not open_:
        lp = k(leaf)
        if glazed:
            gh = h * 0.42
            door_leaf(lp, L, u, z0, w, h - gh - 0.3, False, out)
            L.box(lp, (w, 0.26, 0.4), (u, out + 0.13, z0 + h - gh - 0.15))
            L.box(lp, (w, 0.26, 0.3), (u, out + 0.13, z0 + h - 0.15))
            for s in (-1, 1):
                L.box(lp, (0.3, 0.26, gh), (u + s * (r - 0.15), out + 0.13, z0 + h - gh / 2 - 0.15))
            L.box(k("glass"), (w - 0.5, 0.1, gh), (u, out + 0.06, z0 + h - gh / 2 - 0.2))
            L.box(lp, (0.12, 0.2, gh), (u, out + 0.12, z0 + h - gh / 2 - 0.2))
            L.box(lp, (w - 0.5, 0.2, 0.12), (u, out + 0.12, z0 + h - gh / 2 - 0.2))
        else:
            door_leaf(lp, L, u, z0, w, h, arch, out)
            for zz in (z0 + 1.5, z0 + jh - 1.3):
                L.box(k("iron"), (w - 0.5, 0.08, 0.3), (u, out + 0.28, zz))
                if studs:
                    for xx in spread(5, r - 0.4):
                        L.box(k("iron"), (0.16, 0.12, 0.16), (u + xx, out + 0.32, zz), r=(0, 45, 0))
        hx = [u + r * 0.55] if not double else [u - 0.6, u + 0.6]
        for xx in hx:
            L.cyl(k("brass"), 0.2, 0.2, (xx, out + 0.24, z0 + 3.9), (xx, out + 0.34, z0 + 3.9), seg=8)
            L.torus(k("brass"), 0.26, 0.055, (xx, out + 0.36, z0 + 3.62), r=(90, 0, 0), seg=10, sides=4)
        if double:
            L.box(lp, (0.22, 0.32, jh), (u, out + 0.16, z0 + jh / 2))
    if step:
        L.box(k(step), (w + 2 * ft + 1.0, 1.8, z0 + 0.6), (u, out + 0.9, (z0 - 0.6) / 2), bevel=0.08)


def jetty(k, L, u0, u1, z, out, brackets=(), key="timber", n=None):
    """Joist ends under an upper storey that overhangs this wall by `out`, plus curved brackets at `brackets`."""
    p = k(key)
    n = n or max(2, round((u1 - u0) / 1.3))
    for i in range(n + 1):
        u = lerp(u0 + 0.35, u1 - 0.35, i / n)
        L.box(p, (0.5, out + 0.3, 0.55), (u, (out + 0.3) / 2, z - 0.27))
    L.box(p, (u1 - u0 + 0.2, 0.5, 0.7), ((u0 + u1) / 2, 0.25, z - 0.35), bevel=0.05)
    for u in brackets:
        pts = [(u, 0.28, z - 3.2), (u, 0.3 + out * 0.2, z - 1.9), (u, out * 0.6, z - 1.0), (u, out + 0.05, z - 0.6)]
        L.tube(p, pts, 0.25, profile=SQ, up=(1, 0, 0))


# --------------------------------------------------------------------------------------------------------------------
# Street furniture on the walls: lanterns, signs, awnings


def lantern(k, L, c, glow="lamp", s=1.0, hang=0.0):
    """A brass lantern centred at c (local), optionally hanging `hang` below a chain."""
    x, y, z = c
    br = k("brass")
    L.box(br, (0.85 * s, 0.85 * s, 0.16 * s), (x, y, z - 0.55 * s), bevel=0.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            L.box(br, (0.1 * s, 0.1 * s, 1.0 * s), (x + sx * 0.36 * s, y + sy * 0.36 * s, z - 0.02 * s))
    L.lathe(br, [(0.0, 0.0), (0.62 * s, 0.0), (0.62 * s, 0.1 * s), (0.12 * s, 0.55 * s), (0.16 * s, 0.7 * s),
                 (0.0, 0.85 * s)], (x, y, z + 0.45 * s), seg=4)
    L.box(k(glow) if isinstance(glow, str) else glow, (0.56 * s, 0.56 * s, 0.82 * s), (x, y, z - 0.02 * s))
    if hang:
        L.cyl(k("iron"), 0.05, 0.05, (x, y, z + 1.2 * s), (x, y, z + 1.2 * s + hang), seg=4)


def wall_lantern(k, L, u, z, out=0.0, glow="lamp"):
    ir = k("iron")
    L.box(ir, (0.45, 0.14, 1.1), (u, out + 0.07, z + 0.2), bevel=0.03)
    L.bar(ir, (u, out, z + 0.6), (u, out + 1.55, z + 0.6), 0.14, 0.14, hint=(0, 0, 1))
    L.tube(ir, [(u, out + 0.1, z - 0.3), (u, out + 0.6, z + 0.05), (u, out + 1.0, z + 0.5)], 0.06, seg=5)
    L.cyl(ir, 0.05, 0.05, (u, out + 1.45, z + 0.6), (u, out + 1.45, z + 0.15), seg=4)
    lantern(k, L, (u, out + 1.45, z - 0.55), glow, s=0.8)


def hanging_sign(k, L, u, z, emblem=None, out=0.0, length=3.4, bw=2.8, bh=2.1):
    """A wrought-iron bracket with a painted board hanging from it, side-on to the street. emblem(k, B) draws on
    the board frame B (local x across the board, z up, the board is 0.22 thick along y)."""
    ir = k("iron")
    L.box(ir, (0.32, 0.16, 1.9), (u, out + 0.08, z - 0.5), bevel=0.03)
    L.bar(ir, (u, out, z), (u, out + length, z), 0.16, 0.16, hint=(0, 0, 1))
    L.tube(ir, [(u, out + 0.12, z - 1.3), (u, out + 0.5, z - 0.75), (u, out + 1.1, z - 0.3), (u, out + 1.9, z - 0.05)],
           0.07, seg=5)
    L.torus(ir, 0.28, 0.06, (u, out + length - 0.05, z + 0.27), r=(0, 90, 0), seg=10, sides=4)
    yc = out + length / 2 + 0.25
    for yy in (yc - bw / 2 + 0.3, yc + bw / 2 - 0.3):
        L.cyl(ir, 0.05, 0.05, (u, yy, z - 0.08), (u, yy, z - 0.55), seg=4)
    B = L.sub((u, yc, z - 0.55 - bh / 2), 90)
    B.box(k("sign"), (bw, 0.2, bh), (0, 0, 0), bevel=0.05)
    tp = k("timber")
    for zz in (-bh / 2, bh / 2):
        B.box(tp, (bw + 0.15, 0.28, 0.18), (0, 0, zz), bevel=0.04)
    for xx in (-bw / 2, bw / 2):
        B.box(tp, (0.18, 0.28, bh + 0.15), (xx, 0, 0), bevel=0.04)
    if emblem:
        emblem(k, B)


def awning(k, L, u, z, w, depth=3.2, drop=1.5, out=0.0, val=0.75, keys=("awning_a", "awning_b")):
    """A striped canvas awning from the wall at height z, sloping out `depth`, with a scalloped valance."""
    n = max(3, round(w / 1.1))
    if n % 2 == 0:
        n += 1
    sw = w / n
    a = math.atan2(drop, depth)
    sl = math.hypot(depth, drop)
    for i in range(n):
        pk = k(keys[i % 2])
        x = u - w / 2 + sw * (i + 0.5)
        L.box(pk, (sw + 0.01, sl, 0.14), (x, out + depth / 2, z - drop / 2), r=(-math.degrees(a), 0, 0))
        outline = [(x - sw / 2, z - drop + 0.05), (x + sw / 2, z - drop + 0.05)]
        outline += [(x + math.cos(t) * sw / 2, z - drop - val * 0.45 + math.sin(t) * val * 0.55)
                    for t in arc(0, -math.pi, 6)]
        L.plate(pk, outline, 0.1, at=(0, out + depth + 0.03, 0))
    ir = k("iron")
    for s in (-1, 1):
        L.bar(ir, (u + s * (w / 2 - 0.15), out + 0.1, z - drop - 1.7), (u + s * (w / 2 - 0.15), out + depth - 0.05,
              z - drop + 0.02), 0.1, 0.1, hint=(1, 0, 0))
    L.cyl(ir, 0.14, 0.14, (u - w / 2 - 0.1, out + 0.18, z + 0.05), (u + w / 2 + 0.1, out + 0.18, z + 0.05), seg=6)


def shopfront(k, L, u, w, door_u, z0=0.6, h=9.2, door_w=4.0, paint="shutter", goods=None, fascia=1.5, stall=2.6,
              out=0.0):
    """A painted timber shop front: pilasters, a fascia board, panelled stall risers and many-paned display windows
    (dark glass with goods in front of it), with the shop door. goods(k, L, u0, u1, z, y) fills a window."""
    pp = k(paint)
    top = z0 + h
    pil = 0.75
    le, re = u - w / 2, u + w / 2
    dl, dr = door_u - door_w / 2 - pil, door_u + door_w / 2 + pil
    xs = [le + pil / 2, re - pil / 2]
    for x in (dl + pil / 2, dr - pil / 2):
        if min(abs(x - q) for q in xs) > pil:
            xs.append(x)
    for x in xs:
        L.box(pp, (pil, 0.55, h - fascia), (x, out + 0.27, z0 + (h - fascia) / 2), bevel=0.06)
        L.box(pp, (pil + 0.25, 0.7, 0.5), (x, out + 0.35, z0 + 0.25), bevel=0.06)
        L.box(pp, (pil + 0.3, 0.75, 0.45), (x, out + 0.37, top - fascia - 0.2), bevel=0.06)
    L.box(pp, (w + 0.3, 0.65, fascia), (u, out + 0.32, top - fascia / 2), bevel=0.08)
    L.box(k("timber"), (w + 0.7, 0.95, 0.35), (u, out + 0.47, top + 0.12), bevel=0.06)
    L.box(k("timber"), (w + 0.4, 0.8, 0.25), (u, out + 0.4, top - fascia - 0.05), bevel=0.04)
    bays = [(a, b) for a, b in ((le + pil, dl), (dr, re - pil)) if b - a > 1.0]
    gb, gt = z0 + stall, top - fascia - 0.45
    for a, b in bays:
        if b - a < 1.0:
            continue
        c, bw = (a + b) / 2, b - a
        L.box(pp, (bw, 0.4, stall), (c, out + 0.2, z0 + stall / 2))
        L.box(k("timber"), (bw - 0.6, 0.12, stall - 0.8), (c, out + 0.42, z0 + stall / 2), bevel=0.05)
        L.box(pp, (bw + 0.1, 0.9, 0.25), (c, out + 0.45, gb), bevel=0.04)
        L.box(k("glass"), (bw, 0.12, gt - gb), (c, out + 0.06, (gb + gt) / 2))
        if goods:
            goods(k, L, a + 0.2, b - 0.2, gb + 0.12, out + 0.32)
        n = max(2, round(bw / 1.5))
        for i in range(1, n):
            L.box(pp, (0.14, 0.14, gt - gb), (a + bw * i / n, out + 0.62, (gb + gt) / 2))
        L.box(pp, (bw, 0.16, 0.14), (c, out + 0.62, gt - (gt - gb) * 0.22))
    door(k, L, door_u, z0, door_w, gt - z0 - 0.1, frame=paint, jambs=False, glazed=True, step="stone_light", out=out)
    L.box(pp, (door_w + 0.2, 0.5, 0.3), (door_u, out + 0.25, gt + 0.05))


# --------------------------------------------------------------------------------------------------------------------
# Storeys


def storey(k, box, z0, z1, wall="plaster", frame=None, wins=None, doors=None, win=None, bevel=0.15,
           sides=("front", "back", "left", "right"), make_body=True, fkw=None, col=True):
    """One storey of a closed house: a solid body (or courses of stone), optional half-timbering and windows.
    wins/doors: {side: [(u, w, h, sill)]} / {side: [(u, w, h)]} (doors only cut the timber framing; place the
    door itself with door()). win: window() options."""
    x0, x1, y0, y1 = box
    if make_body:
        if wall in ("stone", "stone_light", "stone_dark"):
            courses(k, wall, box, z0, z1)
        else:
            body(k, wall, box, z0, z1, bevel=bevel)
    if col:
        k.col((x1 - x0, y1 - y0, z1 - max(z0, 0)), ((x0 + x1) / 2, (y0 + y1) / 2, (z1 + max(z0, 0)) / 2))
    F = faces(x0, x1, y0, y1)
    win = dict(win or {})
    for side in sides:
        L, half = F[side]
        ws = (wins or {}).get(side, [])
        ds = (doors or {}).get(side, [])
        pat = frame.get(side) if isinstance(frame, dict) else frame
        if pat:
            timber_frame(k, L, -half, half, z0, z1, [(u, w, z0 + zs, z0 + zs + h) for u, w, h, zs in ws] +
                         [(u, w, z0, z0 + h) for u, w, h in ds], pattern=pat, **(fkw or {}))
        for u, w, h, zs in ws:
            opts = dict(win)
            if pat:
                opts["shutters"] = None
            if side != "front":  # the street front gets the fanciest detail
                opts["wbox"] = False
                if opts.get("shutters"):
                    opts["shutters"] = "board"
            window(k, L, u, z0 + zs, w, h, jambs=not pat, head=not pat, **opts)
    return F


# --------------------------------------------------------------------------------------------------------------------
# Sign emblems (drawn on a sign board's frame B: x across, z up, 0.2 thick along y)


def emblem_boot(k, B):
    e = k("emblem")
    B.plate(e, [(-0.3, 0.75), (0.25, 0.75), (0.25, -0.1), (0.75, -0.35), (0.8, -0.65), (-0.3, -0.65)], 0.34)
    B.box(k("timber"), (1.2, 0.36, 0.16), (0.24, 0, -0.62))


def emblem_candle(k, B):
    B.box(k("candle"), (0.5, 0.36, 1.2), (0, 0, -0.25), bevel=0.06)
    B.plate(k("emblem"), [(0, 0.95), (0.2, 0.6), (0.12, 0.42), (-0.12, 0.42), (-0.2, 0.6)], 0.36)


def emblem_gem(k, B):
    B.plate(k("emblem"), [(-0.75, 0.25), (-0.4, 0.6), (0.4, 0.6), (0.75, 0.25), (0, -0.7)], 0.34)
    B.plate(k("sign"), [(-0.4, 0.25), (0.4, 0.25), (0, -0.4)], 0.4)


def emblem_sack(k, B):
    e = k("emblem")
    B.plate(e, [(-0.35, 0.55), (0.35, 0.55), (0.2, 0.35), (0.62, -0.1), (0.55, -0.6), (-0.55, -0.6), (-0.62, -0.1),
                (-0.2, 0.35)], 0.34)
    B.box(k("timber"), (0.55, 0.38, 0.12), (0, 0, 0.38))


# --------------------------------------------------------------------------------------------------------------------
# Townhouses (closed: shut doors, curtained windows)


def town_house_a():
    """Tall and narrow: three timber-framed storeys, each jettied out over the street, under a steep clay gable."""
    k = Kit("TownHouseA", "House")
    x0, x1, y0, y1 = -8.0, 8.0, -9.0, 9.0
    z1, z2, z3 = 11.4, 22.0, 32.4
    plinth(k, x0, x1, y0, y1)
    win = {"shutters": "board", "sill": "timber"}
    side2 = [(-4.0, 3.0, 4.4, 3.0), (4.0, 3.0, 4.4, 3.0)]
    storey(k, (x0, x1, y0, y1), 0.6, z1, frame="diag",
           wins={"front": [(3.2, 4.6, 4.8, 2.6)], "left": side2, "right": side2, "back": [(0.0, 3.4, 4.4, 3.0)]},
           doors={"front": [(-3.6, 4.2, 8.0)]}, win=win)
    F1 = faces(x0, x1, y0, y1)
    door(k, F1["front"][0], -3.6, 0.6, 4.2, 8.0, jambs=False)
    wall_lantern(k, F1["front"][0], -0.6, 7.6)
    jetty(k, F1["front"][0], -8.0, 8.0, z1, 1.3, brackets=(-7.6, 7.6))
    up = [(-3.8, 3.4, 5.0, 2.4), (3.8, 3.4, 5.0, 2.4)]
    F2 = storey(k, (x0, x1, y0, y1 + 1.3), z1, z2, frame="x",
                wins={"front": up, "left": side2, "right": side2, "back": up},
                win={"shutters": "board", "sill": "timber", "wbox": True})
    jetty(k, F2["front"][0], -8.0, 8.0, z2, 1.3, brackets=(-7.6, 7.6))
    top = [(-4.6, 2.8, 4.6, 2.4), (0.0, 2.8, 4.6, 2.4), (4.6, 2.8, 4.6, 2.4)]
    F3 = storey(k, (x0, x1, y0, y1 + 2.6), z2, z3, frame="lozenge",
                wins={"front": top, "left": side2, "right": side2, "back": top[::2]}, win={"sill": "timber"})
    # the front gable: plaster with a king post, braces and an attic window
    ri = gable_roof(k, 0.0, (y0 + y1 + 2.6) / 2, y1 + 2.6 - y0, 16.0, z3, 10.5, axis="y", style="clay",
                    over_end=1.1, finial=True)
    for side in ("front", "back"):
        L, half = F3[side]
        gable_fill(k, "plaster", L, half, z3, 10.5)
        p = k("timber")
        L.bar(p, (0, 0.17, z3), (0, 0.17, z3 + 9.6), 0.6, 0.34)
        for s in (-1, 1):
            L.bar(p, (s * 0.3, 0.15, z3 + 5.6), (s * 5.2, 0.15, z3 + 0.6), 0.5, 0.3)
        L.bar(p, (-4.6, 0.16, z3 + 4.8), (4.6, 0.16, z3 + 4.8), 0.5, 0.32)
        window(k, L, 0.0 if side == "back" else 0.0, z3 + 1.0, 2.2, 3.0, jambs=True, frame="timber", sill="timber")
    chimney(k, x0 - 1.3, 0.0, -1.0, z3 + 12.5, w=2.2, d=2.8)
    return k.m


def emblem_none(k, B):
    pass


def goods_shoes(k, L, u0, u1, z, y):
    """Boots and shoes on little stands in a cobbler's window."""
    n = max(2, round((u1 - u0) / 1.2))
    for i in range(n):
        x = lerp(u0, u1, (i + 0.5) / n)
        part = k("goods2") if i % 2 else k("goods")
        L.box(k("timber"), (0.8, 0.5, 0.5 + 0.4 * (i % 2)), (x, y, z + 0.25 + 0.2 * (i % 2)))
        zz = z + 0.5 + 0.4 * (i % 2)
        L.plate(part, [(x - 0.3, zz + 1.1), (x + 0.15, zz + 1.1), (x + 0.15, zz + 0.35), (x + 0.5, zz + 0.2),
                       (x + 0.5, zz), (x - 0.3, zz)], 0.32, at=(0, y, 0))


def town_house_b():
    """The cobbler's: a stone ground floor with a shop front and striped awning, a jettied timber storey above and
    two slate dormers."""
    k = Kit("TownHouseB", "House", shutter=BLUE, awning_a=(178, 60, 52), sign=(110, 40, 40))
    x0, x1, y0, y1 = -10.0, 10.0, -9.0, 9.0
    z1, z2 = 11.6, 22.4
    plinth(k, x0, x1, y0, y1)
    sidew = [(-4.0, 3.0, 4.4, 3.4), (4.0, 3.0, 4.4, 3.4)]
    F = storey(k, (x0, x1, y0, y1), 0.6, z1, wall="stone", wins={"left": sidew, "right": sidew,
               "back": [(-4.5, 3.0, 4.4, 3.4), (4.5, 3.0, 4.4, 3.4)]},
               win={"frame": "stone_light", "shutters": "board", "sill": "stone_light"})
    all_quoins(k, (x0, x1, y0, y1), 0.6, z1)
    L = F["front"][0]
    shopfront(k, L, 0.0, 19.4, 6.95, h=9.6, stall=2.4, goods=goods_shoes, paint="shutter")
    awning(k, L, -2.4, 8.7, 12.6, depth=3.4, drop=1.4)
    hanging_sign(k, L, 9.3, 10.9, emblem_boot)
    jetty(k, L, -10.0, 10.0, z1, 1.0, brackets=(-9.6, -0.2, 9.6))
    up = [(-6.2, 3.2, 4.8, 2.6), (0.0, 3.2, 4.8, 2.6), (6.2, 3.2, 4.8, 2.6)]
    F2 = storey(k, (x0, x1, y0, y1 + 1.0), z1, z2, frame="curved",
                wins={"front": up, "back": up, "left": [(0.0, 3.0, 4.4, 2.6)], "right": [(0.0, 3.0, 4.4, 2.6)]},
                win={"shutters": "board", "sill": "timber", "wbox": True, "fl": "flowers2"})
    span = y1 + 1.0 - y0
    ri = gable_roof(k, 0.0, (y0 + y1 + 1.0) / 2, x1 - x0, span, z2, 8.0, axis="x", style="slate", over_end=1.2)
    for side in ("left", "right"):
        L2, half = F2[side]
        gable_fill(k, "plaster", L2, half, z2, 8.0)
        p = k("timber")
        L2.bar(p, (0, 0.17, z2), (0, 0.17, z2 + 7.4), 0.6, 0.34)
        L2.bar(p, (-6.5, 0.16, z2 + 2.6), (6.5, 0.16, z2 + 2.6), 0.5, 0.32)
        window(k, L2, 0.0, z2 + 3.4, 2.0, 2.6, sill="timber")
    for x in (-5.0, 5.0):
        dormer(k, ri, x, 4.4, 3.8, 6.3, style="slate")
    chimney(k, 6.5, (y0 + y1 + 1.0) / 2 - 2.0, z2 - 2.0, ri["zr"] + 3.0)
    return k.m


def dormer(k, ri, x, w, h, yd, style="slate", wall="plaster", win=None):
    """A gabled dormer on the front slope of an x-axis gable roof `ri`, its front wall at distance yd from the
    ridge (towards +Y), w wide, its window wall h tall above the roof surface."""
    L0 = ri["L"]
    zb = roof_z(ri, yd) - 0.4
    zt = zb + h
    rise = w * 0.42
    ridge_top = ri["zr"] + ri["thick"] / math.cos(ri["a"])
    if zt + rise > ridge_top - 1.8:  # keep the dormer's ridge (and its tiles) under the main one
        zt = ridge_top - 1.8 - rise
        h = zt - zb
    yb = max(0.4, (ridge_top - (zt + rise)) / math.tan(ri["a"]))
    # body: from the front face back into the roof
    depth = yd - yb + 0.6
    L0.box(k(wall), (w, depth, zt - zb + 2.0), (x, yd - depth / 2, (zb - 2.0 + zt) / 2), bevel=0.1)
    F = Loc(M=L0.M @ Matrix.Translation(V(x, yd, 0)))
    for s in (-1, 1):
        F.box(k("timber"), (0.5, 0.5, h), (s * (w / 2 - 0.2), 0.12, zb + h / 2), bevel=0.05)
    window(k, F, 0.0, zb + 0.8, w - 1.8, h - 1.4, jambs=True, sill="timber", **(win or {}))
    gable_fill(k, wall, F, w / 2, zt, rise, th=0.6)
    # its little roof, ridge running back into the main roof
    cxw = L0.p(x, (yd + 0.7 + yb) / 2, 0)
    along_x = abs(L0.R[0][0] - 1) < 1e-6
    gable_roof(k, cxw.x, cxw.y, yd + 0.7 - yb, w, zt, rise, axis="y" if along_x else "x",
               style=style, over_end=0.0, over_eave=0.5, thick=0.4, collide=False, finial=False)
    return zb


def oriel(k, L, u, z0, w, h, depth, wall="plaster", roof="clay", corbel="stone_light", win=None, roof_h=2.4):
    """A three-sided bay window sticking out of wall L: a corbel under it, windows on its faces, its own roof."""
    c = w / 2 - depth * 0.7

    def ring(z, grow=0.0, back=-0.3):
        return [L.p(u - w / 2 - grow, back, z), L.p(u - c - grow * 0.6, depth + grow, z),
                L.p(u + c + grow * 0.6, depth + grow, z), L.p(u + w / 2 + grow, back, z)]

    k(wall).loft([ring(z0), ring(z0 + h)])
    cp = k(corbel)
    cp.loft([ring(z0 - 0.5, 0.25), ring(z0 + 0.05, 0.25)])
    cp.loft([[L.p(u - w * 0.18, -0.2, z0 - 2.6), L.p(u - w * 0.12, 0.4, z0 - 2.6), L.p(u + w * 0.12, 0.4, z0 - 2.6),
              L.p(u + w * 0.18, -0.2, z0 - 2.6)], ring(z0 - 0.5, 0.1)])
    cp.loft([ring(z0 + h - 0.05, 0.2), ring(z0 + h + 0.35, 0.3)])
    rp = k(roof)
    top = [L.p(u - w * 0.3, -0.2, z0 + h + roof_h), L.p(u - c * 0.35, depth * 0.2, z0 + h + roof_h),
           L.p(u + c * 0.35, depth * 0.2, z0 + h + roof_h), L.p(u + w * 0.3, -0.2, z0 + h + roof_h)]
    rp.loft([ring(z0 + h + 0.3, 0.65), ring(z0 + h + 0.75, 0.55), top])
    k(roof + "_dark").loft([ring(z0 + h + 0.25, 0.5), ring(z0 + h + 0.35, 0.5)])
    opts = dict(win or {})
    fw = 2 * c - 1.0
    window(k, L.sub((u, depth, 0), 0), 0.0, z0 + 1.0, fw, h - 2.0, **opts)
    for s in (-1, 1):
        p0 = V(u + s * w / 2, 0, 0)
        p1 = V(u + s * c, depth, 0)
        mid = (p0 + p1) / 2
        t = p1 - p0
        n = V(-t.y, t.x, 0) * (-s)
        yaw = math.degrees(math.atan2(-n.x, n.y))
        window(k, L.sub((mid.x, mid.y, 0), yaw), 0.0, z0 + 1.0, max(0.8, t.length - 1.1), h - 2.0, **opts)


def balcony(k, L, u, z, w, depth, key="timber", rail="timber", boxes=True, seed=0, fl="flowers"):
    """A timber balcony at floor height z on face L: deck on joists, balustrade, flower boxes on the rail."""
    p, rp = k(key), k(rail)
    L.box(p, (w, depth, 0.5), (u, depth / 2, z - 0.25), bevel=0.06)
    n = max(2, round(w / 1.6))
    for x in spread(n, w / 2 - 0.3):
        L.box(p, (0.45, depth + 0.2, 0.55), (u + x, depth / 2, z - 0.75), bevel=0.04)
    for x in (u - w / 2 + 0.4, u + w / 2 - 0.4):
        L.tube(p, [(x, 0.2, z - 3.0), (x, depth * 0.25, z - 1.9), (x, depth * 0.6, z - 1.1), (x, depth - 0.3, z - 0.8)],
               0.22, profile=SQ, up=(1, 0, 0))
    yf = depth - 0.25
    for y, x0, x1 in ((yf, u - w / 2 + 0.15, u + w / 2 - 0.15),):
        L.box(rp, (x1 - x0 + 0.3, 0.4, 0.3), ((x0 + x1) / 2, y, z + 3.2), bevel=0.05)
        L.box(rp, (x1 - x0, 0.3, 0.25), ((x0 + x1) / 2, y, z + 0.4))
        nb = max(2, round((x1 - x0) / 0.55))
        for i in range(nb + 1):
            xx = lerp(x0, x1, i / nb)
            big = i % 5 == 0
            L.box(rp, (0.36 if big else 0.16, 0.36 if big else 0.16, 3.0), (xx, y, z + 1.65))
    for x in (u - w / 2 + 0.15, u + w / 2 - 0.15):
        L.box(rp, (0.4, depth - 0.1, 0.3), (x, depth / 2, z + 3.2), bevel=0.05)
        for i in range(1, max(2, round(depth / 0.55))):
            L.box(rp, (0.16, 0.16, 3.0), (x, depth * i / max(2, round(depth / 0.55)), z + 1.65))
    if boxes:
        for x in spread(max(1, round(w / 5)), w / 2 - 1.5):
            L.box(k("timber"), (2.6, 0.7, 0.7), (u + x, depth + 0.15, z + 2.9), bevel=0.06)
            foliage(k, L, u + x - 1.0, u + x + 1.0, depth + 0.15, z + 3.2, seed=seed + int(x * 7), fl=fl)


def oculus(k, L, u, z, r, frame="stone_light", out=0.0, bars="timber"):
    """A round window."""
    L.cyl(k("glass"), r, r, (u, out - 0.1, z), (u, out + 0.12, z), seg=16)
    L.torus(k(frame), r + 0.18, 0.26, (u, out + 0.12, z), r=(90, 0, 0), seg=16, sides=6)
    if bars:
        L.box(k(bars), (2 * r, 0.14, 0.14), (u, out + 0.2, z))
        L.box(k(bars), (0.14, 0.14, 2 * r), (u, out + 0.2, z))


def balconette(k, L, u, z, w, out=0.0):
    """A little iron railing across the bottom of a tall window."""
    ir = k("iron")
    L.box(k("stone_light"), (w + 0.8, 1.0, 0.3), (u, out + 0.5, z - 0.15), bevel=0.05)
    L.box(ir, (w + 0.6, 0.12, 0.14), (u, out + 0.9, z + 2.2))
    L.box(ir, (w + 0.6, 0.1, 0.1), (u, out + 0.9, z + 0.3))
    for x in spread(max(3, round(w / 0.4)), w / 2 + 0.2):
        L.box(ir, (0.08, 0.08, 1.9), (u + x, out + 0.9, z + 1.25))
    L.torus(ir, 0.34, 0.045, (u, out + 0.9, z + 1.25), r=(90, 0, 0), seg=10, sides=4)


def hoist(k, L, u, z, reach=3.4, drop=7.4):
    """A hoist beam over a loft door, with a pulley, rope and a crate on the hook."""
    p = k("timber")
    L.box(p, (0.7, reach + 1.0, 0.7), (u, (reach - 1.0) / 2, z), bevel=0.06)
    L.bar(p, (u, 0.2, z - 2.2), (u, reach * 0.55, z - 0.3), 0.45, 0.45, hint=(1, 0, 0))
    L.cyl(k("wood"), 0.5, 0.5, (u - 0.18, reach - 0.4, z - 0.85), (u + 0.18, reach - 0.4, z - 0.85), seg=12)
    ir = k("iron")
    L.box(ir, (0.1, 0.1, 0.8), (u, reach - 0.4, z - 0.6))
    L.cyl(k("cloth"), 0.07, 0.07, (u, reach - 0.9, z - 0.85), (u, reach - 0.9, z - drop + 1.2), seg=5)
    L.cyl(k("cloth"), 0.07, 0.07, (u, reach + 0.1, z - 0.85), (u, reach + 0.1, z - 3.0), seg=5)
    crate(k, L, (u, reach - 0.9, z - drop), 1.5)


def crate(k, L, c, s=2.0, yaw=0.0):
    """A wooden crate: a box with darker edge boards."""
    x, y, z = c
    S = L.sub((x, y, z), yaw)
    S.box(k("wood"), (s, s, s), (0, 0, 0), bevel=0.05)
    t = k("timber")
    for a in (-1, 1):
        for b in (-1, 1):
            S.box(t, (0.24, 0.24, s + 0.04), (a * (s / 2 - 0.1), b * (s / 2 - 0.1), 0))
            S.box(t, (s + 0.04, 0.24, 0.24), (0, a * (s / 2 - 0.1), b * (s / 2 - 0.1)))
            S.box(t, (0.24, s + 0.04, 0.24), (a * (s / 2 - 0.1), 0, b * (s / 2 - 0.1)))


def barrel(k, L, c, r=1.1, h=2.8, lying=False, yaw=0.0, key="wood"):
    """A stave barrel with iron hoops (standing, or lying along local x)."""
    x, y, z = c
    prof = [(0.0, 0.0), (r * 0.82, 0.0), (r * 0.95, h * 0.2), (r, h * 0.5), (r * 0.95, h * 0.8), (r * 0.82, h),
            (r * 0.74, h), (r * 0.74, h - 0.08), (0.0, h - 0.08)]
    S = L.sub((x, y, z), yaw)
    if lying:
        a, b = (-h / 2, 0, r), (h / 2, 0, r)
        S.lathe(k(key), prof, a, b, seg=12)
        for t in (0.12, 0.3, 0.7, 0.88):
            rr = r * (0.86 if t in (0.12, 0.88) else 0.98) + 0.04
            S.torus(k("iron"), rr, 0.06, (lerp(-h / 2, h / 2, t), 0, r), r=(0, 90, 0), seg=12, sides=4)
    else:
        S.lathe(k(key), prof, (0, 0, 0), seg=12)
        for t in (0.12, 0.3, 0.7, 0.88):
            rr = r * (0.86 if t in (0.12, 0.88) else 0.98) + 0.04
            S.torus(k("iron"), rr, 0.06, (0, 0, h * t), seg=12, sides=4)


def crow_gable(k, L, half, z0, rise, steps=5, th=1.2, key="stone", cap="stone_light"):
    """A stepped gable wall standing above the roof line on face L."""
    p = k(key)
    dz = rise / (steps + 0.5)
    for i in range(steps + 1):
        hw = half - half * i / (steps + 0.5)
        zb, zt = z0 + dz * i, z0 + dz * (i + 1)
        if i == steps:
            hw = max(hw, 1.1)
            zt += dz * 0.4
        L.box(p, (2 * hw, th, zt - zb + 0.02), (0, -th / 2 + 0.05, (zb + zt) / 2), bevel=0.08)
        L.box(k(cap), (2 * hw + 0.5, th + 0.4, 0.4), (0, -th / 2 + 0.05, zt + 0.15), bevel=0.06)
        if i < steps:
            for s in (-1, 1):
                L.box(k(cap), (half / (steps + 0.5) + 0.3, th + 0.4, 0.4), (s * (hw - half / (steps + 0.5) / 2 + 0.1),
                      -th / 2 + 0.05, zt + 0.15), bevel=0.06)


# --------------------------------------------------------------------------------------------------------------------


def town_house_c():
    """A merchant's house: rusticated stone ground floor, two plastered storeys with stone quoins and string
    courses, a bay window on a corbel over the door and a hipped clay roof between twin chimneys."""
    k = Kit("TownHouseC", "House", plaster=(236, 212, 168), shutter=GREEN, door=(96, 58, 40))
    x0, x1, y0, y1 = -11.0, 11.0, -9.0, 9.0
    box = (x0, x1, y0, y1)
    z1, z2, z3 = 11.6, 22.2, 32.4
    plinth(k, *box)
    stone = {"frame": "stone_light", "sill": "stone_light", "bars": "paint"}
    sides = [(-4.2, 3.0, 5.0, 3.0), (4.2, 3.0, 5.0, 3.0)]
    F = storey(k, box, 0.6, z1, wall="stone", wins={
        "front": [(-6.4, 3.4, 6.2, 2.4), (6.4, 3.4, 6.2, 2.4)], "back": [(-6.0, 3.0, 5.0, 3.0), (0, 3.0, 5.0, 3.0),
                                                                      (6.0, 3.0, 5.0, 3.0)],
        "left": sides, "right": sides}, win=dict(stone, arch=True, keystone="stone_light"))
    door(k, F["front"][0], 0.0, 0.6, 4.6, 8.8, frame="stone_light", arch=True)
    wall_lantern(k, F["front"][0], -3.6, 7.0)
    wall_lantern(k, F["front"][0], 3.6, 7.0)
    band(k, "stone_light", box, z1 + 0.2, h=0.6, out=0.35)
    up = dict(stone, shutters="louvre")
    F2 = storey(k, box, z1, z2, wins={"front": [(-7.4, 3.2, 5.4, 2.4), (7.4, 3.2, 5.4, 2.4)],
                                       "back": [(-6.0, 3.0, 5.2, 2.4), (0, 3.0, 5.2, 2.4), (6.0, 3.0, 5.2, 2.4)],
                                       "left": sides, "right": sides}, win=dict(up, wbox=True))
    oriel(k, F2["front"][0], 0.0, z1 + 1.2, 8.0, 8.2, 2.4, wall="plaster", roof="clay", win={"frame": "paint",
          "sill": None, "bars": "paint"})
    band(k, "stone_light", box, z2 + 0.2, h=0.5, out=0.3)
    F3 = storey(k, (x0, x1, y0, y1), z2, z3 + 1.0, wins={
        "front": [(-7.4, 3.0, 4.6, 2.2), (0.0, 3.0, 4.6, 2.2), (7.4, 3.0, 4.6, 2.2)],
        "back": [(-6.0, 3.0, 4.6, 2.2), (0, 3.0, 4.6, 2.2), (6.0, 3.0, 4.6, 2.2)], "left": sides, "right": sides},
        win=up)
    all_quoins(k, box, z1 + 0.5, z3)
    zc = cornice(k, "stone_light", box, z3, layers=((0.25, 0.35), (0.55, 0.3), (0.85, 0.35)))
    hip_roof(k, 0.0, 0.0, 11.0, 9.0, zc, 7.6, over=1.4, style="clay")
    for x in (-7.5, 7.5):
        chimney(k, x, 0.0, z3, zc + 9.0, w=2.6, d=2.6)
    return k.m


def town_house_d():
    """Narrow candle-maker's: a green shop front, a jettied storey braced in chevrons and a tall slate gable with
    a hoist beam over the loft door."""
    k = Kit("TownHouseD", "House", shutter=(56, 106, 76), awning_a=(60, 112, 80), sign=(40, 66, 50),
            plaster=(242, 234, 214))
    x0, x1, y0, y1 = -8.0, 8.0, -8.0, 8.0
    z1, z2 = 11.0, 21.6
    plinth(k, x0, x1, y0, y1)
    sw = [(0.0, 3.0, 4.6, 3.0)]
    F = storey(k, (x0, x1, y0, y1), 0.6, z1, frame="studs", wins={"left": sw, "right": sw, "back": sw},
               win={"sill": "timber"}, sides=("back", "left", "right"))
    L = F["front"][0]
    shopfront(k, L, 0.0, 15.4, -4.95, h=9.4, stall=2.2, goods=goods_candles, paint="shutter")
    awning(k, L, 2.3, 8.4, 9.4, depth=3.0, drop=1.3, keys=("awning_a", "awning_b"))
    hanging_sign(k, L, -7.6, 10.3, emblem_candle, length=3.0, bw=2.4, bh=2.0)
    jetty(k, L, x0, x1, z1, 1.2, brackets=(-7.6, 7.6))
    up = [(-3.6, 3.2, 5.0, 2.4), (3.6, 3.2, 5.0, 2.4)]
    F2 = storey(k, (x0, x1, y0, y1 + 1.2), z1, z2, frame="chevron",
                wins={"front": up, "back": up, "left": sw, "right": sw}, win={"sill": "timber", "wbox": True})
    rise = 13.0
    gable_roof(k, 0.0, (y0 + y1 + 1.2) / 2, y1 + 1.2 - y0, 16.0, z2, rise, axis="y", style="slate", over_end=1.2,
               finial=True)
    for side in ("front", "back"):
        Lg, half = F2[side]
        gable_fill(k, "plaster", Lg, half, z2, rise)
        p = k("timber")
        for s in (-1, 1):
            Lg.bar(p, (s * 2.4, 0.16, z2), (s * 2.4, 0.16, z2 + rise * (1 - 2.4 / 8) - 0.4), 0.5, 0.32)
            Lg.bar(p, (s * 5.6, 0.15, z2), (s * 5.6, 0.15, z2 + rise * (1 - 5.6 / 8) - 0.3), 0.45, 0.3)
        Lg.bar(p, (-5.6, 0.16, z2 + 6.6), (5.6, 0.16, z2 + 6.6), 0.5, 0.32)
        if side == "front":
            door(k, Lg, 0.0, z2 + 0.4, 3.4, 5.4, frame="timber", step=None, fd=0.4)
            hoist(k, Lg, 0.0, z2 + 9.0)
        else:
            window(k, Lg, 0.0, z2 + 1.6, 2.6, 3.6, sill="timber")
        window(k, Lg, 0.0, z2 + 7.8, 1.6, 2.2, sill="timber", drapes=False)
    chimney(k, 3.6, -5.0, z2 - 2.0, z2 + rise + 1.0, w=2.2, d=2.2)
    return k.m


def goods_candles(k, L, u0, u1, z, y):
    """Bundles of candles and lit lanterns on stepped shelves."""
    n = max(2, round((u1 - u0) / 0.9))
    for i in range(n):
        x = lerp(u0, u1, (i + 0.5) / n)
        hh = 0.9 + 0.6 * ((i * 7) % 3) / 2
        L.box(k("timber"), (0.8, 0.45, 0.3 + 0.5 * (i % 2)), (x, y, z + 0.15 + 0.25 * (i % 2)))
        zz = z + 0.3 + 0.5 * (i % 2)
        for dx in (-0.2, 0.0, 0.2):
            L.cyl(k("candle"), 0.11, 0.11, (x + dx, y, zz), (x + dx, y, zz + hh - abs(dx)), seg=6)
        L.ico(k("lamp"), (0.08, 0.08, 0.16), (x, y, zz + hh + 0.15))


def town_house_e():
    """A wide house with a stone ground floor and a long timber balcony across the plastered upper storey, under a
    deep clay eave held up on posts, and a stone chimney climbing the side wall."""
    k = Kit("TownHouseE", "House", plaster=(238, 214, 200), shutter=BLUE, flowers=(236, 96, 140))
    x0, x1, y0, y1 = -12.0, 12.0, -9.0, 9.0
    box = (x0, x1, y0, y1)
    z1, z2 = 11.6, 22.6
    plinth(k, *box)
    stone = {"frame": "stone_light", "sill": "stone_light", "bars": "timber"}
    sw = [(-4.0, 3.0, 4.8, 3.2), (4.0, 3.0, 4.8, 3.2)]
    F = storey(k, box, 0.6, z1, wall="stone", wins={"front": [(0.0, 3.4, 5.4, 2.6), (7.0, 3.4, 5.4, 2.6)],
                                                     "back": [(-6.0, 3.0, 4.8, 3.2), (0.0, 3.0, 4.8, 3.2),
                                                              (6.0, 3.0, 4.8, 3.2)], "left": sw, "right": sw},
               win=dict(stone, arch=True, keystone="stone_light"))
    door(k, F["front"][0], -7.0, 0.6, 4.4, 8.6, frame="stone_light", arch=True)
    all_quoins(k, box, 0.6, z1)
    tall = {"frame": "timber", "sill": "stone_light", "shutters": "board"}
    F2 = storey(k, box, z1, z2, wins={"front": [(-7.6, 3.4, 7.6, 0.6), (0.0, 3.4, 7.6, 0.6), (7.6, 3.4, 7.6, 0.6)],
                                       "back": [(-6.0, 3.0, 4.8, 2.6), (0.0, 3.0, 4.8, 2.6), (6.0, 3.0, 4.8, 2.6)],
                                       "left": [(0.0, 3.0, 4.8, 2.6)], "right": [(-4.0, 3.0, 4.8, 2.6)]}, win=tall)
    L = F["front"][0]
    balcony(k, L, 0.0, z1 + 0.6, 23.6, 3.4, seed=5, fl="flowers")
    rise = 7.4
    ri = gable_roof(k, 0.0, 0.0, 24.0, 18.0, z2, rise, axis="x", style="clay", over_end=1.2, over_eave=4.0,
                    sides=(1,), ridge=False)
    gable_roof(k, 0.0, 0.0, 24.0, 18.0, z2, rise, axis="x", style="clay", over_end=1.2, over_eave=1.3, sides=(-1,))
    p = k("timber")
    zbeam = ri["zr"] - (y1 + 3.0) * math.tan(ri["a"]) - 0.45  # under the eave, 3 out from the wall
    for x in (-11.4, -3.8, 3.8, 11.4):
        L.box(p, (0.6, 0.6, zbeam - z1 - 0.6), (x, 3.0, (zbeam + z1 + 0.6) / 2), bevel=0.06)
        L.bar(p, (x, 3.0, zbeam - 1.8), (x, 1.6, zbeam + 0.2), 0.4, 0.4, hint=(1, 0, 0))
    L.box(p, (24.4, 0.7, 0.8), (0.0, 3.0, zbeam), bevel=0.06)
    for side in ("left", "right"):
        Lg, half = F2[side]
        gable_fill(k, "plaster", Lg, half, z2, rise)
        oculus(k, Lg, 0.0, z2 + 3.2, 1.3)
    chimney(k, x1 + 1.3, -3.0, -1.0, z2 + rise + 2.5, w=2.6, d=3.0)
    for x in (-10.0,):
        barrel(k, L, (x + 0.5, 1.8, 0.0), r=1.0, h=2.6)
    return k.m


def town_house_f():
    """A corner house with a round stone turret and a slate cone, plaster below and half-timbering above."""
    k = Kit("TownHouseF", "House", shutter=GREEN, plaster=(244, 236, 220))
    x0, x1, y0, y1 = -11.0, 11.0, -10.0, 10.0
    box = (x0, x1, y0, y1)
    z1, z2 = 11.4, 22.0
    plinth(k, *box)
    win = {"frame": "timber", "sill": "stone_light", "shutters": "board", "wbox": True}
    F = storey(k, box, 0.6, z1, wins={"front": [(-1.0, 3.4, 5.0, 2.8)], "back": [(-5.0, 3.0, 4.8, 3.0),
                                                                              (5.0, 3.0, 4.8, 3.0)],
                                      "left": [(-4.0, 3.0, 4.8, 3.0), (4.0, 3.0, 4.8, 3.0)],
                                      "right": [(4.0, 3.0, 4.8, 3.0)]}, win=win)
    door(k, F["front"][0], -7.2, 0.6, 4.2, 8.2, frame="timber")
    wall_lantern(k, F["front"][0], -4.2, 7.2)
    for x, y, sx, sy in ((x0, y0, -1, -1), (x0, y1, -1, 1), (x1, y0, 1, -1)):
        quoins(k, x, y, sx, sy, 0.6, z1)
    up = [(-6.0, 3.2, 4.8, 2.6), (0.0, 3.2, 4.8, 2.6)]
    F2 = storey(k, (x0, x1, y0, y1), z1, z2, frame="x", wins={"front": up, "back": [(-5.0, 3.0, 4.8, 2.6),
                                                                                   (5.0, 3.0, 4.8, 2.6)],
                                                             "left": [(0.0, 3.0, 4.8, 2.6)],
                                                             "right": [(4.0, 3.0, 4.8, 2.6)]},
                win={"sill": "timber"})
    band(k, "timber", box, z1 + 0.1, h=0.8, out=0.45)
    rise = 8.6
    gable_roof(k, 0.0, 0.0, 22.0, 20.0, z2, rise, axis="x", style="slate", over_end=1.2)
    for side in ("left", "right"):
        Lg, half = F2[side]
        gable_fill(k, "plaster", Lg, half, z2, rise)
        Lg.bar(k("timber"), (0, 0.17, z2), (0, 0.17, z2 + rise - 0.6), 0.6, 0.34)
        for s in (-1, 1):
            Lg.bar(k("timber"), (s * 0.4, 0.15, z2 + 4.0), (s * 6.0, 0.15, z2 + 0.6), 0.5, 0.3)
        window(k, Lg, 0.0 if side == "left" else 2.5, z2 + 1.0, 2.0, 2.8, sill="timber")
    chimney(k, x0 + 2.0, -4.0, z2 - 2.0, z2 + rise + 1.5, w=2.4, d=2.4)
    # the turret on the front right corner
    tx, ty, tr = x1, y1, 3.6
    st = k("stone")
    k("stone_dark").cylinder(tr + 0.5, tr + 0.5, (tx, ty, -2.0), (tx, ty, 0.7), segments=16)
    nz = 22
    for i in range(nz):
        za, zb = 0.7 + (29.4 - 0.7) * i / nz, 0.7 + (29.4 - 0.7) * (i + 1) / nz
        rr = tr + (0.06 if i % 2 else 0.0)
        st.cylinder(rr, rr, (tx, ty, za + GAP), (tx, ty, zb - GAP), segments=16)
    for zz in (z1 + 0.2, z2 + 0.2, 29.4):
        k("stone_light").cylinder(tr + 0.35, tr + 0.35, (tx, ty, zz - 0.3), (tx, ty, zz + 0.3), segments=16)
    for zz, angs in ((2.8, (0, 90)), (z1 + 2.6, (45,)), (z2 + 2.2, (0, 90))):
        for a in angs:
            th = math.radians(a)
            Lt = Loc((tx + math.cos(th) * (tr - 0.1), ty + math.sin(th) * (tr - 0.1), 0), a - 90)
            window(k, Lt, 0.0, zz, 1.8, 4.0, frame="stone_light", sill="stone_light", bars="timber")
    cone_roof(k, tx, ty, tr, 29.7, 11.0, over=0.9, style="slate")
    k.col((tr * 1.6, tr * 1.6, 29.4), (tx, ty, 14.7))
    return k.m


def town_house_g():
    """An upmarket town house: rusticated stone ground floor, a plastered storey with tall shuttered windows and iron
    balconettes, a heavy cornice and a slate mansard roof with three dormers."""
    k = Kit("TownHouseG", "House", plaster=(240, 232, 214), shutter=BLUE, door=(52, 66, 96))
    x0, x1, y0, y1 = -13.0, 13.0, -9.0, 9.0
    box = (x0, x1, y0, y1)
    z1, z2 = 12.0, 23.0
    plinth(k, *box)
    stone = {"frame": "stone_light", "sill": "stone_light", "bars": "paint"}
    gw = [(-10.0, 3.0, 6.2, 2.4), (-5.4, 3.0, 6.2, 2.4), (5.4, 3.0, 6.2, 2.4), (10.0, 3.0, 6.2, 2.4)]
    sw = [(-4.0, 3.0, 5.6, 2.6), (4.0, 3.0, 5.6, 2.6)]
    F = storey(k, box, 0.6, z1, wall="stone", wins={"front": gw, "back": gw, "left": sw, "right": sw},
               win=dict(stone, arch=True, keystone="stone_light"))
    door(k, F["front"][0], 0.0, 0.6, 5.0, 9.6, frame="stone_light", arch=True, double=True)
    for s in (-1, 1):
        F["front"][0].box(k("stone_light"), (1.2, 1.0, 10.6), (s * 3.6, 0.5, 5.9), bevel=0.08)
        lantern(k, F["front"][0], (s * 3.6, 1.6, 9.0))
        F["front"][0].box(k("iron"), (0.14, 1.2, 0.14), (s * 3.6, 0.9, 10.0))
    band(k, "stone_light", box, z1 + 0.25, h=0.7, out=0.4)
    uw = [(-10.0, 3.0, 7.0, 1.4), (-5.2, 3.0, 7.0, 1.4), (0.0, 3.0, 7.0, 1.4), (5.2, 3.0, 7.0, 1.4),
          (10.0, 3.0, 7.0, 1.4)]
    F2 = storey(k, box, z1, z2, wins={"front": uw, "back": uw, "left": sw, "right": sw},
                win=dict(stone, shutters="louvre", drapes=True))
    for u, w, h, zs in uw:
        balconette(k, F2["front"][0], u, z1 + zs, w + 0.6)
    all_quoins(k, box, z1 + 0.6, z2)
    zc = cornice(k, "stone_light", box, z2, layers=((0.3, 0.4), (0.6, 0.3), (1.0, 0.45)))
    hip_roof(k, 0.0, 0.0, 13.0, 9.0, zc, over=0.25, style="slate",
             profile=[(0.0, zc), (2.0, zc + 7.8), (9.0, zc + 10.8)])
    for side, sgn in (("front", 1), ("back", -1)):
        Lf = faces(x0, x1, y0, y1)[side][0]
        for u in (-7.0, 0.0, 7.0):
            zb = zc + 0.6
            Ld = Lf.sub((u, 0.2, 0), 0)
            Ld.box(k("plaster"), (3.6, 3.8, 5.4), (0, -1.9, zb + 2.6), bevel=0.08)
            window(k, Ld, 0.0, zb + 0.7, 2.2, 3.8, frame="stone_light", sill="stone_light", bars="paint",
                   arch=True)
            for s in (-1, 1):
                Ld.box(k("stone_light"), (0.45, 0.5, 5.2), (s * 1.75, 0.2, zb + 2.6), bevel=0.05)
            Ld.plate(k("slate"), [(math.cos(a) * 2.4, math.sin(a) * 1.3) for a in arc(0, math.pi, 8)], 4.6,
                     at=(0, -1.6, zb + 5.25))
            Ld.plate(k("slate_dark"), [(math.cos(a) * 2.2, math.sin(a) * 1.15 - 0.15) for a in arc(0, math.pi, 8)],
                     4.4, at=(0, -1.5, zb + 5.25))
    for x in (-9.5, 9.5):
        chimney(k, x, 0.0, zc, zc + 13.5, w=2.8, d=3.2)
    return k.m


def town_house_h():
    """The crooked house: three storeys of dark close-set timbers, each jettied further out over the street and to
    both sides, leaning a little, with leaded windows under a steep clay gable."""
    k = Kit("TownHouseH", "House", plaster=(242, 234, 212), timber=(66, 42, 28), door=(90, 56, 36))
    z1, z2, z3 = 10.6, 20.6, 30.4
    b1 = (-9.0, 9.0, -8.0, 8.0)
    b2 = (-9.8, 9.8, -8.0, 9.2)
    b3 = (-10.6, 10.6, -8.0, 10.4)
    plinth(k, *b1)
    lw = {"sill": "timber", "lattice": True, "drapes": True, "bars": None}
    F = storey(k, b1, 0.6, z1, frame="studs", wins={"front": [(-4.6, 3.6, 4.2, 3.0)],
                                                   "left": [(0.0, 3.0, 4.0, 3.0)], "right": [(0.0, 3.0, 4.0, 3.0)],
                                                   "back": [(-3.0, 3.0, 4.0, 3.0), (3.0, 3.0, 4.0, 3.0)]},
               doors={"front": [(3.4, 4.0, 7.8)]}, win=lw)
    L = F["front"][0]
    door(k, L, 3.4, 0.6, 4.0, 7.8, jambs=False)
    # a little pent canopy over the door
    L.box(k("clay"), (6.2, 2.4, 0.4), (3.4, 1.2, 9.4), r=(-22, 0, 0), bevel=0.05)
    for s in (-1, 1):
        L.tube(k("timber"), [(3.4 + s * 2.8, 0.2, 7.0), (3.4 + s * 2.8, 0.8, 8.0), (3.4 + s * 2.8, 2.0, 8.9)], 0.2,
               profile=SQ, up=(1, 0, 0))
    L.box(k("wood"), (5.0, 1.2, 0.4), (-4.6, 1.0, 1.4), bevel=0.05)
    for x in (-6.6, -2.6):
        L.box(k("wood"), (0.4, 1.0, 1.2), (x, 1.0, 0.6))
    jetty(k, L, b1[0], b1[1], z1, 1.2, brackets=(-8.6, 8.6))
    for side in ("left", "right"):
        jetty(k, F[side][0], -8.0, 8.0, z1, 0.8)
    w2 = [(-4.4, 3.4, 4.4, 2.6), (4.4, 3.4, 4.4, 2.6)]
    F2 = storey(k, b2, z1, z2, frame="x", wins={"front": w2, "back": w2, "left": [(0.0, 3.0, 4.0, 2.6)],
                                               "right": [(0.0, 3.0, 4.0, 2.6)]}, win=lw)
    jetty(k, F2["front"][0], b2[0], b2[1], z2, 1.2, brackets=(-9.4, 9.4))
    for side in ("left", "right"):
        jetty(k, F2[side][0], -b2[3] + 0.6, b2[3] - 0.6, z2, 0.8)
    w3 = [(-5.4, 2.8, 4.2, 2.4), (0.0, 2.8, 4.2, 2.4), (5.4, 2.8, 4.2, 2.4)]
    F3 = storey(k, b3, z2, z3, frame="lozenge", wins={"front": w3, "back": w3[::2], "left": [(0.0, 3.0, 4.0, 2.4)],
                                                     "right": [(0.0, 3.0, 4.0, 2.4)]}, win=lw)
    rise = 9.4
    cy = (b3[2] + b3[3]) / 2
    gable_roof(k, 0.0, cy, b3[1] - b3[0], b3[3] - b3[2], z3, rise, axis="x", style="clay", over_end=1.0,
               finial=True)
    p = k("timber")
    for side in ("left", "right"):
        Lg, half = F3[side]
        gable_fill(k, "plaster", Lg, half, z3, rise)
        Lg.bar(p, (0, 0.17, z3), (0, 0.17, z3 + rise - 0.6), 0.6, 0.34)
        for s in (-1, 1):
            Lg.bar(p, (s * 4.2, 0.16, z3), (s * 4.2, 0.16, z3 + rise * (1 - 4.2 / half) - 0.3), 0.5, 0.32)
            Lg.bar(p, (s * 0.3, 0.14, z3 + 6.4), (s * 3.9, 0.14, z3 + 3.4), 0.4, 0.28)
        window(k, Lg, -2.2, z3 + 1.2, 1.6, 2.4, sill="timber", lattice=True, drapes=False, bars=None)
        window(k, Lg, 2.2, z3 + 1.2, 1.6, 2.4, sill="timber", lattice=True, drapes=False, bars=None)
    # a timbered cross gable over the middle of the street front, its ridge running back into the main roof
    crise = 7.0
    yb = cy + (rise - crise) * (b3[3] - b3[2]) / 2 / rise
    gable_roof(k, 0.0, (yb + b3[3]) / 2, b3[3] - yb, 10.4, z3, crise, axis="y", style="clay", over_end=1.0,
               collide=False, finial=True)
    Lc = F3["front"][0]
    gable_fill(k, "plaster", Lc, 5.2, z3, crise)
    Lc.bar(p, (0, 0.17, z3), (0, 0.17, z3 + crise - 0.5), 0.6, 0.34)
    Lc.bar(p, (-4.8, 0.16, z3 + 0.3), (4.8, 0.16, z3 + 0.3), 0.6, 0.34)
    for s in (-1, 1):
        Lc.bar(p, (s * 0.3, 0.14, z3 + 4.6), (s * 3.6, 0.14, z3 + 1.0), 0.4, 0.28)
        window(k, Lc, s * 2.4, z3 + 1.1, 1.4, 2.0, sill="timber", lattice=True, drapes=False, bars=None)
    chimney(k, -6.0, cy - 3.0, z3 - 2.0, z3 + rise + 1.4, w=2.2, d=2.2)
    lean(k, 1.4, 0.3)
    return k.m


def lean(k, amount_x, amount_y, height=32.0):
    """Leans the whole finished building a little (crooked old houses), more the higher up."""
    for part in k.m.parts:
        for v in part.bm.verts:
            t = max(0.0, v.co.z) / height
            v.co.x += amount_x * t ** 1.6
            v.co.y += amount_y * t ** 1.6


def town_house_i():
    """A wide house under twin clay gables facing the street, timber-framed above a plaster ground floor, with a
    chimney rising from the valley between them."""
    k = Kit("TownHouseI", "House", shutter=GREEN, plaster=(242, 230, 204), flowers=(240, 120, 60))
    x0, x1, y0, y1 = -12.0, 12.0, -9.0, 9.0
    box = (x0, x1, y0, y1)
    z1, z2 = 11.4, 21.8
    plinth(k, *box)
    win = {"frame": "timber", "sill": "stone_light", "shutters": "board", "wbox": True, "fl": "flowers"}
    gw = [(-6.8, 3.4, 4.8, 3.0), (6.8, 3.4, 4.8, 3.0)]
    sw = [(-4.0, 3.0, 4.8, 3.0), (4.0, 3.0, 4.8, 3.0)]
    F = storey(k, box, 0.6, z1, wins={"front": gw, "back": gw, "left": sw, "right": sw}, win=win)
    door(k, F["front"][0], 0.0, 0.6, 4.4, 8.6, frame="stone_light", arch=True)
    all_quoins(k, box, 0.6, z1)
    wall_lantern(k, F["front"][0], -2.6, 7.4)
    uw = [(-9.0, 3.0, 5.0, 2.4), (-3.0, 3.0, 5.0, 2.4), (3.0, 3.0, 5.0, 2.4), (9.0, 3.0, 5.0, 2.4)]
    F2 = storey(k, box, z1, z2, frame="curved", wins={"front": uw, "back": uw, "left": sw, "right": sw},
                win={"sill": "timber", "wbox": True, "fl": "flowers2"})
    rise = 8.0
    for cx in (-6.0, 6.0):
        gable_roof(k, cx, 0.0, 18.0, 12.0, z2, rise, axis="y", style="clay", over_end=1.1, finial=True)
        for side in ("front", "back"):
            Lg = faces(cx - 6, cx + 6, y0, y1)[side][0]
            gable_fill(k, "plaster", Lg, 6.0, z2, rise)
            p = k("timber")
            Lg.bar(p, (0, 0.17, z2), (0, 0.17, z2 + rise - 0.5), 0.6, 0.34)
            Lg.bar(p, (-4.4, 0.16, z2 + 2.2), (4.4, 0.16, z2 + 2.2), 0.5, 0.32)
            for s in (-1, 1):
                Lg.bar(p, (s * 0.3, 0.14, z2 + 5.0), (s * 3.0, 0.14, z2 + 2.4), 0.4, 0.28)
            window(k, Lg, -2.0, z2 + 2.6, 1.6, 2.4, sill="timber", drapes=False)
            window(k, Lg, 2.0, z2 + 2.6, 1.6, 2.4, sill="timber", drapes=False)
    k("clay_dark").box((1.6, 19.6, 0.6), (0.0, 0.0, z2 + 0.2))
    chimney(k, 0.0, -2.0, z2 - 1.0, z2 + rise + 2.0, w=2.6, d=2.4)
    return k.m


def goods_gems(k, L, u0, u1, z, y):
    """Cushions with rings, gems and goblets in a jeweller's window."""
    n = max(2, round((u1 - u0) / 1.4))
    for i in range(n):
        x = lerp(u0, u1, (i + 0.5) / n)
        L.box(k("rug"), (1.0, 0.5, 0.35), (x, y, z + 0.18), bevel=0.08)
        if i % 2:
            L.lathe(k("gold"), [(0.0, 0.0), (0.25, 0.0), (0.06, 0.12), (0.05, 0.5), (0.25, 0.65), (0.3, 1.0), (0.0, 0.9)],
                    (x, y, z + 0.35), seg=8)
        else:
            L.box(k("gold"), (0.5, 0.3, 0.12), (x, y, z + 0.42))
            k("emblem").gem(0.16, L.p(x, y, z + 0.7), facets=6, height=1.2)


def emblem_ring(k, B):
    B.torus(k("emblem"), 0.42, 0.11, (0, 0, -0.15), r=(90, 0, 0), seg=16, sides=5)
    B.plate(k("emblem"), [(-0.28, 0.32), (0.0, 0.62), (0.28, 0.32), (0.0, 0.12)], 0.36)


def town_house_j():
    """The jeweller's: a stone arcade along the street shelters the shop front, with a timber-framed storey above and
    a slate roof with a cross gable and round window."""
    k = Kit("TownHouseJ", "House", shutter=BLUE, sign=(70, 40, 90), plaster=(238, 230, 214),
            rug=(110, 50, 120))
    x0, x1, y0, y1 = -10.0, 10.0, -10.0, 10.0
    z1, z2 = 11.6, 22.0
    yr = 5.6  # the shop front, set back behind the arcade
    plinth(k, x0, x1, y0, y1)
    sw = [(-6.0, 3.0, 4.8, 3.0), (0.0, 3.0, 4.8, 3.0)]
    stone = {"frame": "stone_light", "sill": "stone_light", "bars": "timber", "shutters": "board"}
    Fb = storey(k, (x0, x1, y0, yr), 0.6, z1, wall="stone", wins={"back": [(-4.0, 3.0, 4.8, 3.0), (4.0, 3.0, 4.8, 3.0)],
                                                                 "left": [(-2.6, 3.0, 4.8, 3.0)],
                                                                 "right": [(-2.6, 3.0, 4.8, 3.0)]}, win=stone,
                sides=("back", "left", "right"))
    shopfront(k, Fb["front"][0], 0.0, 17.0, 5.6, h=9.4, stall=2.2, goods=goods_gems, paint="sign")
    # arcade: side walls, a middle pier, round arches and the spandrels above them
    st, tr = k("stone"), k("stone_light")
    for x in (x0 + 0.7, x1 - 0.7):
        st.box((1.4, y1 - yr, z1 - 0.6), (x, (y1 + yr) / 2, (z1 + 0.6) / 2), bevel=0.1, segments=1)
        k.col((1.4, y1 - yr, z1), (x, (y1 + yr) / 2, z1 / 2))
    st.box((1.6, 1.4, z1 - 0.6), (0.0, y1 - 0.7, (z1 + 0.6) / 2), bevel=0.1, segments=1)
    k.col((1.6, 1.4, z1), (0.0, y1 - 0.7, z1 / 2))
    L = Loc((0, y1, 0), 0)
    rr, zs = 3.95, 6.6
    for cxa in (-4.65, 4.65):
        outline = [(cxa + math.cos(a) * rr, zs + math.sin(a) * rr) for a in arc(math.pi, 0, 12)]
        outline += [(cxa + rr, z1), (cxa - rr, z1)]
        L.plate(st, outline, 1.4, at=(0, -0.7, 0))
        arch_ring(tr, L, cxa, zs, rr - 0.05, rr + 0.75, 0.0, 0.35, n=9, key=tr, key_up=0.4)
        lantern(k, L, (cxa, -0.7, zs + rr - 1.6), hang=0.4)
    for x in (x0 + 0.7, 0.0, x1 - 0.7):
        L.box(tr, (1.9, 1.7, 0.6), (x, -0.7, zs - 0.3), bevel=0.06)
        L.box(tr, (1.9, 1.7, 0.6), (x, -0.7, 0.9), bevel=0.06)
    k.col((x1 - x0, y1 - yr, z1 - 9.8), (0.0, (y1 + yr) / 2, (z1 + 9.8) / 2))
    p = k("timber")
    for x in spread(6, 9.0):
        p.box((0.5, y1 - yr, 0.6), (x, (y1 + yr) / 2, z1 - 0.35))
    hanging_sign(k, L, -9.0, 10.2, emblem_ring, length=3.0)
    band(k, "stone_light", (x0, x1, y0, y1), z1 + 0.15, h=0.5, out=0.3)
    uw = [(-6.4, 3.2, 5.0, 2.4), (0.0, 3.2, 5.0, 2.4), (6.4, 3.2, 5.0, 2.4)]
    F2 = storey(k, (x0, x1, y0, y1), z1, z2, frame="diag", wins={"front": uw, "back": uw, "left": sw, "right": sw},
                win={"sill": "timber"})
    rise = 7.6
    gable_roof(k, 0.0, 0.0, 20.0, 20.0, z2, rise, axis="x", style="slate", over_end=1.2)
    for side in ("left", "right"):
        Lg, half = F2[side]
        gable_fill(k, "plaster", Lg, half, z2, rise)
        Lg.bar(p, (-half + 1, 0.16, z2 + 1.2), (half - 1, 0.16, z2 + 1.2), 0.5, 0.32)
        window(k, Lg, 0.0, z2 + 2.0, 2.2, 2.8, sill="timber")
    # the cross gable over the middle of the front
    cg = gable_roof(k, 0.0, 6.0, 8.4, 10.0, z2, 6.0, axis="y", style="slate", over_end=1.0, collide=False,
                    finial=True)
    Lc = Loc((0, y1, 0), 0)
    gable_fill(k, "plaster", Lc, 5.0, z2, 6.0)
    oculus(k, Lc, 0.0, z2 + 2.4, 1.2)
    Lc.bar(p, (-4.6, 0.16, z2 + 0.3), (4.6, 0.16, z2 + 0.3), 0.5, 0.32)
    chimney(k, -6.0, -3.0, z2 - 1.0, z2 + rise + 1.0, w=2.2, d=2.2)
    return k.m


def town_house_k():
    """A narrow stone house, three storeys tall, with a crow-stepped front gable standing above a slate roof, tall
    shuttered windows and a round attic window."""
    k = Kit("TownHouseK", "House", shutter=BLUE, door=(60, 84, 120), stone=(168, 160, 150))
    x0, x1, y0, y1 = -8.0, 8.0, -9.0, 9.0
    box = (x0, x1, y0, y1)
    z3 = 32.4
    plinth(k, *box)
    stone = {"frame": "stone_light", "sill": "stone_light", "bars": "timber", "shutters": "board"}
    sw = [(-4.0, 2.6, 5.2, 3.0), (4.0, 2.6, 5.2, 3.0)]
    storey(k, box, 0.6, z3, wall="stone", wins={}, win=stone)
    F = faces(*box)
    for zb, front in ((0.6, [(3.6, 2.8, 5.6, 2.8)]), (11.4, [(-3.6, 2.6, 6.0, 2.2), (3.6, 2.6, 6.0, 2.2)]),
                      (22.0, [(-3.6, 2.6, 5.4, 2.2), (3.6, 2.6, 5.4, 2.2)])):
        for side, ws in (("front", front), ("back", sw), ("left", sw), ("right", sw)):
            L, half = F[side]
            for u, w, h, zs in ws:
                window(k, L, u, zb + zs, w, h, **dict(stone, shutters="board" if side in ("front", "back") else None))
        if zb > 1:
            band(k, "stone_light", box, zb + 0.1, h=0.45, out=0.22)
    L = F["front"][0]
    door(k, L, -3.4, 0.6, 4.0, 8.6, frame="stone_light", arch=True, studs=True)
    wall_lantern(k, L, -0.6, 7.4)
    all_quoins(k, box, 0.6, z3)
    rise = 11.0
    gable_roof(k, 0.0, -0.6, 17.4, 16.0, z3, rise, axis="y", style="slate", over_end=0.4, barge=None)
    crow_gable(k, L, 8.0, z3, rise + 1.2, steps=5)
    oculus(k, L, 0.0, z3 + 4.2, 1.4)
    for s in (-1, 1):
        L.box(k("iron"), (0.2, 0.2, 1.6), (s * 5.4, 0.3, z3 - 3.0), r=(0, 30 * s, 0))
    Lb = F["back"][0]
    gable_fill(k, "stone", Lb, 8.0, z3, rise)
    chimney(k, 0.0, y0 + 1.2, z3 + 4.0, z3 + rise + 2.6, w=2.6, d=2.4)
    return k.m


def town_house_l():
    """An L-shaped house: a stone-and-timber main block with an outside stair climbing to its upper door, and a
    low side wing under a lean-to roof."""
    k = Kit("TownHouseL", "House", shutter=GREEN, plaster=(244, 232, 206))
    m0 = (-12.0, 4.0, -8.0, 8.0)
    w0 = (4.0, 12.0, -8.0, 2.0)
    z1, z2 = 11.4, 21.6
    plinth(k, *m0)
    plinth(k, *w0, sides="fbr")
    sw = [(-3.6, 3.0, 4.8, 3.0), (3.6, 3.0, 4.8, 3.0)]
    stone = {"frame": "stone_light", "sill": "stone_light", "bars": "timber", "shutters": "board", "wbox": True}
    F = storey(k, m0, 0.6, z1, wall="stone", wins={"front": [(-6.0, 3.0, 4.4, 3.4), (0.0, 2.4, 3.6, 4.4)],
                                                   "back": [(-4.0, 3.0, 4.8, 3.0), (4.0, 3.0, 4.8, 3.0)],
                                                   "left": sw}, win=stone, sides=("front", "back", "left"))
    Fw = storey(k, w0, 0.6, 9.0, wall="stone", wins={"front": [(2.0, 2.6, 4.0, 3.2)], "back": [(0.0, 2.6, 4.0, 3.2)],
                                                     "right": [(-2.0, 2.6, 4.0, 3.2)]}, win=stone,
                sides=("front", "back", "right"))
    door(k, Fw["front"][0], -1.6, 0.6, 3.8, 7.6, frame="timber")
    for x, y, sx, sy in ((m0[0], m0[2], -1, -1), (m0[0], m0[3], -1, 1)):
        quoins(k, x, y, sx, sy, 0.6, z1)
    uw = [(-4.0, 3.0, 4.8, 2.6), (4.0, 3.0, 4.8, 2.6)]
    F2 = storey(k, m0, z1, z2, frame="studs", wins={"front": [(0.0, 3.0, 4.8, 2.6), (6.0, 3.0, 4.8, 2.6)],
                                                   "back": uw, "left": sw, "right": [(-3.0, 3.0, 4.8, 2.6)]},
                doors={"front": [(-5.4, 3.6, 7.6)]}, win={"sill": "timber", "wbox": True})
    L2 = F2["front"][0]
    door(k, L2, -5.4, z1, 3.6, 7.6, jambs=False, step=None)
    # the outside stair: up along the front wall from the right to a landing at the upper door
    p, rp = k("timber"), k("wood")
    land = (-7.6, -2.6)
    zl = z1
    Ls = Loc((-4.0, m0[3], 0), 0)
    Ls.box(p, (land[1] - land[0], 3.4, 0.5), ((land[0] + land[1]) / 2 - 0.0, 1.7, zl - 0.25), bevel=0.05)
    for x in land:
        Ls.box(p, (0.55, 0.55, zl), (x, 3.1, zl / 2 - 0.5), bevel=0.05)
    nsteps = 16
    xs0, xs1 = land[1], land[1] + 11.0
    for i in range(nsteps):
        t = (i + 0.5) / nsteps
        Ls.box(rp, ((xs1 - xs0) / nsteps + 0.12, 3.0, 0.3), (lerp(xs0, xs1, t), 1.6, zl * (1 - t) - 0.15), bevel=0.04)
    for y in (0.2, 3.1):
        Ls.bar(p, (xs0, y, zl - 0.45), (xs1 + 0.4, y, -0.45), 0.35, 0.9, hint=(0, 0, 1))
    Ls.box(p, (0.5, 0.5, 5.6), (xs0 + 3.6, 3.1, (zl * (1 - 3.6 / 11)) / 2 - 0.2), bevel=0.04)
    # balustrade up the stair and round the landing
    Ls.bar(p, (xs1 + 0.2, 3.25, 3.2), (xs0, 3.25, zl + 3.2), 0.32, 0.32, hint=(0, 0, 1))
    Ls.box(p, (land[1] - land[0], 0.32, 0.32), ((land[0] + land[1]) / 2, 3.25, zl + 3.2))
    Ls.box(p, (0.32, 3.4, 0.32), (land[0], 1.7, zl + 3.2))
    for i in range(14):
        t = (i + 0.5) / 14
        x = lerp(xs0, xs1, t)
        zb = zl * (1 - t)
        Ls.box(rp, (0.16, 0.16, 3.0), (x, 3.25, zb + 1.6))
    for x in spread(6, (land[1] - land[0]) / 2):
        Ls.box(rp, (0.16, 0.16, 3.0), ((land[0] + land[1]) / 2 + x, 3.25, zl + 1.6))
    k.col((land[1] - land[0], 3.4, 0.6), ((land[0] + land[1]) / 2 - 4.0, m0[3] + 1.7, zl - 0.3))
    k.col((math.hypot(11.0, zl), 3.0, 0.6), ((xs0 + xs1) / 2 - 4.0, m0[3] + 1.6, zl / 2),
          r=(0, math.degrees(math.atan2(zl, 11.0)), 0))
    # a little pent roof over the upper door
    L2.box(k("clay"), (5.6, 3.0, 0.4), (-5.4, 1.5, z1 + 9.0), r=(-20, 0, 0), bevel=0.05)
    wall_lantern(k, L2, -2.8, z1 + 6.0)
    rise = 8.0
    gable_roof(k, -4.0, 0.0, 16.0, 16.0, z2, rise, axis="x", style="clay", over_end=1.2, finial=True)
    for side in ("left", "right"):
        Lg, half = F2[side]
        gable_fill(k, "plaster", Lg, half, z2, rise)
        Lg.bar(k("timber"), (0, 0.17, z2), (0, 0.17, z2 + rise - 0.6), 0.6, 0.34)
        Lg.bar(k("timber"), (-6.4, 0.16, z2 + 1.6), (6.4, 0.16, z2 + 1.6), 0.5, 0.32)
        window(k, Lg, -2.4 if side == "left" else 2.4, z2 + 2.2, 1.8, 2.6, sill="timber")
    # the wing's lean-to roof against the main block
    gable_roof(k, 4.0, (w0[2] + w0[3]) / 2, w0[3] - w0[2], 16.0, 9.0, 2.6, axis="y", style="clay", over_end=0.8,
               sides=(-1,), ridge=False)
    chimney(k, m0[0] - 1.2, 0.0, -1.0, z2 + rise + 2.0, w=2.4, d=2.8)
    for x, y in ((10.8, 3.4), (10.2, 5.6)):
        barrel(k, Loc(), (x, y, 0.0), r=1.0, h=2.6)
    crate(k, Loc(), (8.6, 4.4, 1.0), 2.0, yaw=12)
    return k.m


# --------------------------------------------------------------------------------------------------------------------
# Interiors (buildings players can walk into)


def wall_run(k, L, u0, u1, z0, z1, layers, holes=(), col=True, coursed=False, wain=0.0, course=1.3):
    """A straight wall on face L from u0 to u1 and z0 to z1, built as boxes round its holes [(u, w, z_bottom,
    z_top)]. layers: [(key, thickness)] from the outside in; the outer face is at local y = 0. coursed: the outer
    layer is laid in stone courses. wain: timber wainscot this high inside. Colliders cover the wall except door
    holes (holes that reach down to z0)."""
    xs = sorted({u0, u1} | {h[0] - h[1] / 2 for h in holes} | {h[0] + h[1] / 2 for h in holes})
    xs = [x for x in xs if u0 - 1e-6 <= x <= u1 + 1e-6]

    def pieces():
        for a, b in zip(xs, xs[1:]):
            m = (a + b) / 2
            hole = next((h for h in holes if abs(h[0] - m) < h[1] / 2), None)
            yield a, b, hole, ([(z0, z1)] if hole is None else [(z0, hole[2]), (hole[3], z1)])

    y = 0.0
    for li, (key, t) in enumerate(layers):
        part = k(key)
        for a, b, hole, spans in pieces():
            for za, zb in spans:
                if zb - za < 0.05:
                    continue
                if coursed and li == 0:
                    n0 = int((za - z0) // course)
                    for i in range(n0, int((zb - z0 - 1e-6) // course) + 1):
                        ca, cb = max(za, z0 + i * course), min(zb, z0 + (i + 1) * course)
                        if cb - ca < 0.05:
                            continue
                        g = 0.07 if i % 2 else 0.0
                        L.box(part, (b - a - GAP, t + g, cb - ca - GAP), ((a + b) / 2, y - t / 2 + g / 2, (ca + cb) / 2),
                              bevel=0.08)
                else:
                    L.box(part, (b - a - GAP, t, zb - za - GAP), ((a + b) / 2, y - t / 2, (za + zb) / 2))
        y -= t
    T = -y
    if wain:
        for a, b, hole, spans in pieces():
            top = z0 + wain if hole is None else min(z0 + wain, hole[2])
            if top - z0 > 0.4 and b - a > 0.2:
                L.box(k("timber"), (b - a, 0.16, top - z0), ((a + b) / 2, -T - 0.08, (z0 + top) / 2))
                L.box(k("timber"), (b - a, 0.3, 0.25), ((a + b) / 2, -T - 0.15, top - 0.1), bevel=0.04)
    if col:
        doors = [h for h in holes if h[2] <= z0 + 0.05]
        cx = sorted({u0, u1} | {d[0] - d[1] / 2 for d in doors} | {d[0] + d[1] / 2 for d in doors})
        for a, b in zip(cx, cx[1:]):
            m = (a + b) / 2
            d = next((h for h in doors if abs(h[0] - m) < h[1] / 2), None)
            if d is None:
                L.col(k, (b - a, T, z1 - z0), (m, -T / 2, (z0 + z1) / 2))
            elif z1 - d[3] > 0.05:
                L.col(k, (b - a, T, z1 - d[3]), (m, -T / 2, (d[3] + z1) / 2))
    return T


def hole_window(k, L, u, zb, zt, w, T, frame="stone_light", sill="stone_light", bars="timber", arch=False, **kw):
    """Glazing in a real wall opening: a clear pane and frame outside, a deep sill inside."""
    window(k, L, u, zb, w, zt - zb, frame=frame, sill=sill, bars=bars, glass="glass_clear", drapes=False, arch=arch,
           **kw)
    L.box(k("timber"), (w + 0.5, 0.7, 0.25), (u, -T - 0.1, zb - 0.12), bevel=0.04)


def open_doors(k, L, u, z0, w, h, T, leaf="door", angle=80):
    """A pair of door leaves standing open into the room (hinged on the inside corners of the doorway)."""
    for s in (-1, 1):
        S = L.sub((u + s * w / 2, -T + 0.1, 0), -s * angle)
        lw = w / 2 - 0.1
        n = max(2, round(lw / 0.85))
        for i in range(n):
            S.box(k(leaf), (lw / n - 0.06, 0.24, h - 0.1), (-s * (lw * (i + 0.5) / n), -0.12, z0 + h / 2), bevel=0.04)
        for zz in (z0 + 1.5, z0 + h - 1.5):
            S.box(k("iron"), (lw - 0.3, 0.32, 0.28), (-s * lw / 2, -0.12, zz))


def plank_floor(k, x0, x1, y0, y1, z, w=1.3, keys=("floor", "floor2"), col=True):
    """A floor of planks running front to back (two tones), its top at z."""
    n = max(1, round((x1 - x0) / w))
    for i in range(n):
        xa, xb = lerp(x0, x1, i / n), lerp(x0, x1, (i + 1) / n)
        y, jn = y0, i
        while y < y1 - 0.01:
            ln = min(k.rng.uniform(4.5, 8.5), y1 - y)
            if y1 - (y + ln) < 1.5:
                ln = y1 - y
            k(keys[jn % 2]).box((xb - xa - GAP * 2, ln - GAP * 2, 0.4), ((xa + xb) / 2, y + ln / 2, z - 0.2))
            y += ln
            jn += 1
    if col:
        k.col((x1 - x0, y1 - y0, 1.0), ((x0 + x1) / 2, (y0 + y1) / 2, z - 0.5))


def flag_floor(k, x0, x1, y0, y1, z, size=2.4, keys=("stone", "stone_dark"), col=True):
    """A floor of stone flags in staggered rows, its top at z."""
    ny = max(1, round((y1 - y0) / size))
    for j in range(ny):
        ya, yb = lerp(y0, y1, j / ny), lerp(y0, y1, (j + 1) / ny)
        x = x0
        i = j
        while x < x1 - 0.01:
            ln = min(k.rng.uniform(1.8, 3.4), x1 - x)
            if x1 - (x + ln) < 1.0:
                ln = x1 - x
            k(keys[i % 2]).box((ln - 0.12, yb - ya - 0.12, 0.4), (x + ln / 2, (ya + yb) / 2, z - 0.2 + k.j(0.02)),
                               bevel=0.06, segments=1)
            x += ln
            i += 1
    k(keys[1]).box((x1 - x0, y1 - y0, 0.3), ((x0 + x1) / 2, (y0 + y1) / 2, z - 0.32))
    if col:
        k.col((x1 - x0, y1 - y0, 1.0), ((x0 + x1) / 2, (y0 + y1) / 2, z - 0.5))


def ceiling(k, x0, x1, y0, y1, z, beams="y", spacing=4.4, key="ceiling", beam="timber"):
    """A plank ceiling with its underside at z and timber beams under it (running along `beams`)."""
    k(key).box((x1 - x0, y1 - y0, 0.5), ((x0 + x1) / 2, (y0 + y1) / 2, z + 0.25))
    if beams == "y":
        n = max(1, round((x1 - x0) / spacing))
        for i in range(1, n):
            k(beam).box((0.8, y1 - y0, 0.9), (lerp(x0, x1, i / n), (y0 + y1) / 2, z - 0.45), bevel=0.06, segments=1)
    else:
        n = max(1, round((y1 - y0) / spacing))
        for i in range(1, n):
            k(beam).box((x1 - x0, 0.8, 0.9), ((x0 + x1) / 2, lerp(y0, y1, i / n), z - 0.45), bevel=0.06, segments=1)


def table(k, S, w, d, h=3.2, top="wood", legs="furn"):
    S.box(k(top), (w, d, 0.32), (0, 0, h - 0.16), bevel=0.06)
    for sx in (-1, 1):
        for sy in (-1, 1):
            S.box(k(legs), (0.36, 0.36, h - 0.32), (sx * (w / 2 - 0.4), sy * (d / 2 - 0.4), (h - 0.32) / 2))
    S.box(k(legs), (w - 0.8, 0.22, 0.3), (0, 0, 0.9))


def round_table(k, S, r=1.8, h=3.2):
    S.lathe(k("wood"), [(0.0, 0.0), (r * 0.5, 0.0), (r * 0.5, 0.2), (0.25, 0.4), (0.25, h - 0.6), (r * 0.3, h - 0.4),
                        (r, h - 0.3), (r, h), (0.0, h)], (0, 0, 0), seg=12)


def bench(k, S, w, h=1.9, d=1.1):
    S.box(k("wood"), (w, d, 0.28), (0, 0, h - 0.14), bevel=0.05)
    for sx in (-1, 1):
        S.box(k("furn"), (0.3, d - 0.2, h - 0.28), (sx * (w / 2 - 0.5), 0, (h - 0.28) / 2))


def stool(k, S, h=1.9):
    S.cyl(k("wood"), 0.6, 0.6, (0, 0, h - 0.25), (0, 0, h), seg=8)
    for a in (90, 210, 330):
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        S.cyl(k("furn"), 0.1, 0.1, tuple(d * 0.38 + V(0, 0, h - 0.25)), tuple(d * 0.55), seg=4)


def chair(k, S, h=1.9, back=4.6, key="wood", cushion=None, grand=False):
    """A chair facing local +y."""
    s = 1.35 if grand else 1.0
    S.box(k(key), (1.6 * s, 1.5 * s, 0.26), (0, 0, h), bevel=0.05)
    for sx in (-1, 1):
        for sy in (-1, 1):
            S.box(k("furn"), (0.24, 0.24, h), (sx * (0.65 * s), sy * (0.6 * s), h / 2))
    bt = back * (1.5 if grand else 1.0)
    for sx in (-1, 1):
        S.box(k("furn"), (0.26, 0.26, bt - h), (sx * 0.65 * s, -0.62 * s, (h + bt) / 2))
    S.box(k(key), (1.5 * s, 0.2, bt - h - 1.0), (0, -0.62 * s, (h + bt) / 2 + 0.2), bevel=0.04)
    if cushion:
        S.box(k(cushion), (1.4 * s, 1.3 * s, 0.25), (0, 0.05, h + 0.24), bevel=0.08)
        S.box(k(cushion), (1.2 * s, 0.22, bt - h - 1.8), (0, -0.48 * s, (h + bt) / 2 + 0.1), bevel=0.06)
    if grand:
        for sx in (-1, 1):
            S.ball(k("gold"), 0.26, (sx * 0.65 * s, -0.62 * s, bt + 0.15), seg=8, rings=6)
            S.box(k("furn"), (0.24, 1.3 * s, 0.24), (sx * 0.72 * s, 0.0, h + 1.3))
        S.plate(k("gold"), [(-0.5, bt - 0.4), (0.5, bt - 0.4), (0.0, bt + 0.6)], 0.3, at=(0, -0.62 * s, 0))


def bottle(k, part, S, at, h=1.0):
    x, y, z = at
    S.lathe(part, [(0.0, 0.0), (0.2 * h, 0.0), (0.22 * h, 0.5 * h), (0.1 * h, 0.72 * h), (0.08 * h, h),
                   (0.0, h)], (x, y, z), seg=6)


def sack(k, S, at, s=1.0, key="cloth"):
    x, y, z = at
    vs = S.lathe(k(key), [(0.0, 0.0), (0.55 * s, 0.0), (0.72 * s, 0.35 * s), (0.66 * s, 0.9 * s), (0.32 * s, 1.25 * s),
                          (0.18 * s, 1.35 * s), (0.28 * s, 1.55 * s), (0.0, 1.5 * s)], (x, y, z), seg=8)
    k(key).jitter(vs, 0.06 * s, seed=int(abs(x * 13 + y * 7)))


def counter(k, S, w, d=2.2, h=3.5, top="wood", body="furn", panel="wood"):
    """A shop counter (its customer side faces local +y)."""
    S.box(k(body), (w, d - 0.4, h - 0.3), (0, -0.2, (h - 0.3) / 2), bevel=0.06)
    n = max(1, round(w / 2.4))
    for i in range(n):
        x = -w / 2 + w * (i + 0.5) / n
        S.box(k(panel), (w / n - 0.7, 0.14, h - 1.6), (x, d / 2 - 0.36, h / 2 - 0.15), bevel=0.05)
    S.box(k(top), (w + 0.3, d + 0.1, 0.32), (0, 0, h - 0.16), bevel=0.07)
    S.box(k(body), (w + 0.1, d - 0.2, 0.4), (0, -0.1, 0.2), bevel=0.04)


def shelves(k, S, w, d, h, levels, fill=None):
    """A shelf unit with its back against a wall (local y = 0), open towards +y. fill(k, S, x0, x1, z, y, level)."""
    p = k("furn")
    for sx in (-1, 1):
        S.box(p, (0.32, d, h), (sx * (w / 2 - 0.16), d / 2, h / 2), bevel=0.04)
    S.box(k("wood"), (w - 0.3, 0.14, h - 0.2), (0, 0.08, h / 2))
    S.box(p, (w + 0.3, d + 0.2, 0.3), (0, d / 2, h + 0.15), bevel=0.05)
    for i in range(levels):
        z = 0.35 + (h - 1.4) * i / max(1, levels - 1)
        S.box(k("wood"), (w - 0.3, d, 0.2), (0, d / 2, z))
        if fill:
            fill(k, S, -w / 2 + 0.6, w / 2 - 0.6, z + 0.1, d / 2 + 0.05, i)


def rug(k, S, w, d, z=0.0):
    S.box(k("rug"), (w, d, 0.08), (0, 0, z + 0.04))
    for sy in (-1, 1):
        S.box(k("rug2"), (w - 0.5, 0.25, 0.1), (0, sy * (d / 2 - 0.4), z + 0.06))
    for sx in (-1, 1):
        S.box(k("rug2"), (0.25, d - 0.5, 0.1), (sx * (w / 2 - 0.4), 0, z + 0.06))
    S.box(k("rug2"), (min(w, d) * 0.4, min(w, d) * 0.4, 0.1), (0, 0, z + 0.06), r=(0, 0, 45))


def hearth_fire(k, S, at, light, s=1.0):
    """Logs and Neon flames (the flames are the light Part)."""
    x, y, z = at
    for a in (-25, 25):
        r = math.radians(a)
        d = V(math.cos(r), math.sin(r), 0) * 1.2 * s
        S.cyl(k("wood"), 0.28 * s, 0.28 * s, (x - d.x, y - d.y, z + 0.3 * s), (x + d.x, y + d.y, z + 0.3 * s), seg=6)
    light.horn(S.p(x, y, z + 0.3 * s), S.d(0, 0, 1), 1.9 * s, 0.7 * s, curve=S.d(0.15, 0, 0), segments=6, steps=4)
    for i in range(4):
        a = TAU * i / 4 + 0.5
        d = V(math.cos(a), math.sin(a), 0) * 0.5 * s
        light.horn(S.p(x + d.x, y + d.y, z + 0.3 * s), S.d(d.x * 0.6, d.y * 0.6, 1), 1.1 * s, 0.38 * s,
                   curve=S.d(-d.x * 0.4, -d.y * 0.4, 0), segments=5, steps=3)


def fireplace(k, S, w=6.4, h=5.4, d=2.2, top=12.0, light=None, key="stone_light", breast="stone"):
    """A stone fireplace with its back against a wall (local y = 0), facing +y, its breast running up to `top`."""
    st = k(key)
    for sx in (-1, 1):
        S.box(st, (1.3, d, h), (sx * (w / 2 - 0.65), d / 2, h / 2), bevel=0.08)
    S.box(st, (w + 0.4, d + 0.2, 1.1), (0, d / 2 + 0.05, h + 0.55), bevel=0.08)
    S.box(k("timber"), (w + 1.4, d + 0.7, 0.4), (0, d / 2 + 0.15, h + 1.3), bevel=0.06)
    S.box(k(breast), (w - 0.6, d - 0.6, top - h - 1.5), (0, (d - 0.6) / 2, (top + h + 1.5) / 2), bevel=0.08)
    S.box(k("stone_dark"), (w - 2.4, 0.4, h - 0.2), (0, 0.2, (h - 0.2) / 2))
    S.box(st, (w + 1.8, 1.8, 0.3), (0, d + 0.7, 0.15), bevel=0.06)
    S.box(k("stone_dark"), (w - 2.6, d - 0.3, 0.32), (0, d / 2, 0.16))
    if light:
        hearth_fire(k, S, (0, d * 0.45, 0.2), light)
    S.col(k, (w, d, h + 1.5), (0, d / 2, (h + 1.5) / 2))


def chandelier(k, S, at, r, light, ceil):
    """An iron ring chandelier with candles (the flames are the light Part), hung from the ceiling at `ceil`."""
    x, y, z = at
    ir = k("iron")
    S.torus(ir, r, 0.13, (x, y, z), seg=16, sides=5)
    S.torus(ir, r * 0.4, 0.1, (x, y, z + 0.7), seg=10, sides=4)
    for i in range(4):
        a = TAU * i / 4
        S.bar(ir, (x + math.cos(a) * r, y + math.sin(a) * r, z), (x, y, z + 1.6), 0.08, 0.08, hint=(0, 0, 1))
    S.cyl(ir, 0.07, 0.07, (x, y, z + 1.6), (x, y, ceil), seg=4)
    n = 8 if r > 1.6 else 6
    for i in range(n):
        a = TAU * (i + 0.5) / n
        p = (x + math.cos(a) * r, y + math.sin(a) * r, z + 0.1)
        S.cyl(k("candle"), 0.13, 0.13, p, (p[0], p[1], p[2] + 0.7), seg=6)
        light.gem(0.12, S.p(p[0], p[1], p[2] + 0.92), facets=4, height=1.8)


def banner(k, S, at, w, h, key="banner", trim="gold", crest=True):
    """A cloth banner hanging flat against a wall (facing local +y) from a pole, with a swallowtail and crest."""
    x, y, z = at
    S.cyl(k("iron"), 0.12, 0.12, (x - w / 2 - 0.5, y + 0.35, z), (x + w / 2 + 0.5, y + 0.35, z), seg=6)
    for sx in (-1, 1):
        S.ball(k(trim), 0.2, (x + sx * (w / 2 + 0.55), y + 0.35, z), seg=8, rings=5)
    S.plate(k(key), [(x - w / 2, z), (x + w / 2, z), (x + w / 2, z - h), (x, z - h + w * 0.4), (x - w / 2, z - h)], 0.12,
            at=(0, y + 0.3, 0))
    for sx in (-1, 1):
        S.box(k(trim), (0.16, 0.16, h - w * 0.2), (x + sx * (w / 2 - 0.2), y + 0.4, z - (h - w * 0.2) / 2))
    if crest:
        cz = z - h * 0.42
        S.plate(k(trim), [(x - w * 0.28, cz + w * 0.3), (x + w * 0.28, cz + w * 0.3), (x + w * 0.28, cz - w * 0.05),
                          (x, cz - w * 0.38), (x - w * 0.28, cz - w * 0.05)], 0.16, at=(0, y + 0.42, 0))


def stairs(k, S, w, run, rise, n=None, key="wood", riser="furn", rails=(1, -1), rail_key="furn", col=True):
    """A straight flight rising towards local +y from the floor (0, 0, 0) to (0, run, rise), with solid steps
    and banisters on the given sides (+1 = local +x)."""
    n = n or max(2, round(rise / 0.6))
    for i in range(n):
        ya, yb = run * i / n, run * (i + 1) / n
        zt = rise * (i + 1) / n
        S.box(k(riser), (w - 0.2, yb - ya + 0.02, zt - 0.3), (0, (ya + yb) / 2, (zt - 0.3) / 2))
        S.box(k(key), (w, yb - ya + 0.25, 0.3), (0, (ya + yb) / 2 + 0.1, zt - 0.15), bevel=0.05)
    rp = k(rail_key)
    for sx in rails:
        x = sx * (w / 2 - 0.2)
        for t in (0.0, 1.0):
            S.box(rp, (0.45, 0.45, 4.2), (x, run * t + (0.3 if t == 0 else -0.3), rise * t + 2.1), bevel=0.05)
            S.ball(rp, 0.3, (x, run * t + (0.3 if t == 0 else -0.3), rise * t + 4.35), seg=8, rings=5)
        S.bar(rp, (x, 0.3, 3.6), (x, run - 0.3, rise + 3.6), 0.3, 0.3, hint=(1, 0, 0))
        nb = max(2, round(run / 0.7))
        for i in range(1, nb):
            t = i / nb
            S.box(rp, (0.16, 0.16, 3.4), (x, run * t, rise * t + 1.9))
    if col:
        S.col(k, (w, run, rise), (0, run / 2, rise / 2), r=rz(180), shape="Wedge")


# --------------------------------------------------------------------------------------------------------------------
# Shelf and window fillers


def fill_store(k, S, x0, x1, z, y, level):
    """Mixed general-store goods: bottles and jars, boxes, cloth rolls, sacks on the bottom shelf."""
    rng = random.Random(level * 31 + int(x0 * 10))
    gk = [k.add("bottle_g", "BottlesGreen", (70, 150, 96), "Glass"), k.add("bottle_a", "BottlesAmber", (206, 130, 50),
                                                                           "Glass")]
    x = x0
    while x < x1 - 0.4:
        kind = (level + int((x - x0) / 2.2)) % 4
        if level == 0:
            sack(k, S, (x + 0.6, y, z), 0.9)
            x += 1.5
        elif kind == 0:
            for i in range(3):
                bottle(k, k(gk[i % 2]), S, (x + 0.3 + i * 0.45, y + rng.uniform(-0.2, 0.2), z), 1.0 + 0.3 * (i % 2))
            x += 1.6
        elif kind == 1:
            S.box(k("goods"), (1.0, 0.9, 0.8), (x + 0.55, y, z + 0.4), bevel=0.05)
            S.box(k("goods2"), (0.8, 0.8, 0.6), (x + 0.55, y, z + 1.1), bevel=0.05)
            x += 1.3
        elif kind == 2:
            for i in range(2):
                S.cyl(k("curtain" if i else "banner"), 0.38, 0.38, (x + 0.45 + i * 0.8, y - 0.6, z + 0.38),
                      (x + 0.45 + i * 0.8, y + 0.6, z + 0.38), seg=8)
            x += 1.8
        else:
            S.lathe(k("pots"), [(0.0, 0.0), (0.35, 0.0), (0.5, 0.4), (0.4, 0.85), (0.28, 0.95), (0.32, 1.05),
                                (0.0, 1.05)], (x + 0.5, y, z), seg=8)
            x += 1.2
    return x


def fill_produce(k, S, x0, x1, z, y):
    """Crates of apples and cabbages (a market display)."""
    n = max(1, round((x1 - x0) / 1.9))
    for i in range(n):
        x = lerp(x0, x1, (i + 0.5) / n)
        S.box(k("wood"), (1.7, 1.5, 0.7), (x, y, z + 0.35), bevel=0.05)
        key = k.add("apples", "Apples", (200, 50, 50), "SmoothPlastic") if i % 2 == 0 else "leaves"
        for a in range(5):
            S.ico(k(key), 0.32 if i % 2 == 0 else 0.42, (x - 0.5 + (a % 3) * 0.5, y - 0.3 + (a // 3) * 0.6, z + 0.85))


def emblem_mug(k, B):
    B.plate(k("emblem"), [(-0.45, 0.6), (0.35, 0.6), (0.3, -0.6), (-0.4, -0.6)], 0.34)
    B.torus(k("emblem"), 0.32, 0.1, (0.45, 0, 0.0), r=(90, 0, 0), seg=10, sides=4)
    B.plate(k("cloth"), [(-0.55, 0.55), (0.45, 0.55), (0.5, 0.85), (0.1, 1.0), (-0.3, 0.9), (-0.6, 0.8)], 0.38)


def emblem_anvil(k, B):
    B.plate(k("emblem"), [(-0.85, 0.35), (0.7, 0.35), (0.7, 0.05), (0.3, -0.05), (0.25, -0.35), (0.5, -0.6),
                          (-0.5, -0.6), (-0.25, -0.35), (-0.3, -0.05), (-0.55, 0.1)], 0.34)
    B.bar(k("cloth"), (0.2, 0, 0.55), (0.75, 0, 1.0), 0.14, 0.38)
    B.box(k("cloth"), (0.45, 0.38, 0.25), (0.82, 0, 1.06), r=(0, -40, 0))


# --------------------------------------------------------------------------------------------------------------------
# Enterable buildings


def town_general_store():
    """The general store: a stone shop with two big display windows under awnings and a jettied timber storey.
    Inside: a long counter, shelves of bottles, boxes, cloth and sacks, barrels and crates, lanterns."""
    k = Kit("TownGeneralStore", "Shop", True, shutter=GREEN, awning_a=(206, 140, 44), sign=(46, 84, 62))
    x0, x1, y0, y1 = -13.0, 13.0, -10.0, 10.0
    zf, zc, z2 = 0.6, 12.6, 22.6
    plinth(k, x0, x1, y0, y1)
    F = faces(x0, x1, y0, y1)
    Lf, Lb, Ll, Lr = (F[s][0] for s in ("front", "back", "left", "right"))
    layers = [("stone", 1.0), ("plaster", 0.2)]
    door_h = (0.0, 5.0, zf, zf + 8.6)
    shop = [(-7.4, 7.0, 2.8, 8.4), (7.4, 7.0, 2.8, 8.4)]
    T = wall_run(k, Lf, x0, x1, zf, zc, layers, [door_h] + shop, coursed=True, wain=3.0)
    wall_run(k, Lb, x0, x1, zf, zc, layers, [(9.6, 3.0, 4.6, 9.0)], coursed=True, wain=3.0)
    iy = y1 - T
    wall_run(k, Ll, -iy, iy, zf, zc, layers, [(6.2, 3.0, 3.8, 8.6)], coursed=True, wain=3.0)
    wall_run(k, Lr, -iy, iy, zf, zc, layers, [(-5.4, 3.0, 3.8, 8.6)], coursed=True, wain=3.0)
    for u, w, zb, zt in shop:
        hole_window(k, Lf, u, zb, zt, w, T, frame="timber", sill="timber")
    hole_window(k, Lb, 9.6, 4.6, 9.0, 3.0, T, shutters="board")
    hole_window(k, Ll, 6.2, 3.8, 8.6, 3.0, T, shutters="board")
    hole_window(k, Lr, -5.4, 3.8, 8.6, 3.0, T, shutters="board")
    door(k, Lf, 0.0, zf, 5.0, 8.6, frame="timber", open_=True, ft=0.6, fd=0.55)
    open_doors(k, Lf, 0.0, zf, 5.0, 8.4, T)
    all_quoins(k, (x0, x1, y0, y1), zf, zc)
    for s in (-1, 1):
        awning(k, Lf, s * 7.4, 9.8, 8.0, depth=3.2, drop=1.4)
        wall_lantern(k, Lf, s * 3.5, 7.8)
    hanging_sign(k, Lf, -12.2, 11.0, emblem_sack)
    S = Loc((7.4, y1, 0), 0)
    table(k, S.sub((0, 2.0, 0), 0), 6.0, 2.0, h=2.6)
    fill_produce(k, S, -2.6, 2.6, 2.6, 2.0)
    k.col((6.0, 2.0, 2.6), (7.4, y1 + 2.0, 1.3))
    for x, y in ((-11.8, 11.4), (-10.0, 11.8)):
        barrel(k, Loc(), (x, y, 0.0), r=0.95, h=2.6)
    k.col((4.0, 2.2, 2.6), (-10.9, 11.6, 1.3))
    # upper storey (closed), jettied over the street
    jetty(k, Lf, x0, x1, zc, 1.0, brackets=(x0 + 0.4, -3.4, 3.4, x1 - 0.4))
    up = [(-8.4, 3.2, 4.6, 2.6), (0.0, 3.2, 4.6, 2.6), (8.4, 3.2, 4.6, 2.6)]
    F2 = storey(k, (x0, x1, y0, y1 + 1.0), zc, z2, frame="x", wins={"front": up, "back": up,
                "left": [(-3.6, 3.0, 4.4, 2.6), (3.6, 3.0, 4.4, 2.6)],
                "right": [(-3.6, 3.0, 4.4, 2.6), (3.6, 3.0, 4.4, 2.6)]}, win={"sill": "timber", "wbox": True})
    rise = 8.0
    gable_roof(k, 0.0, 0.5, x1 - x0, y1 + 1.0 - y0, z2, rise, axis="x", style="clay", over_end=1.2, finial=True)
    for side in ("left", "right"):
        Lg, half = F2[side]
        gable_fill(k, "plaster", Lg, half, z2, rise)
        Lg.bar(k("timber"), (0, 0.17, z2), (0, 0.17, z2 + rise - 0.6), 0.6, 0.34)
        Lg.bar(k("timber"), (-7.0, 0.16, z2 + 1.8), (7.0, 0.16, z2 + 1.8), 0.5, 0.32)
        window(k, Lg, -2.6, z2 + 2.4, 1.8, 2.6, sill="timber")
        window(k, Lg, 2.6, z2 + 2.4, 1.8, 2.6, sill="timber")
    chimney(k, 8.5, -4.0, z2 - 2.0, z2 + rise + 1.0, w=2.4, d=2.4)
    # inside
    ix0, ix1, iy0, iy1 = x0 + T, x1 - T, y0 + T, y1 - T
    plank_floor(k, ix0, ix1, iy0, iy1, zf)
    ceiling(k, ix0, ix1, iy0, iy1, zc - 0.5, beams="y", spacing=4.7)
    C = Loc((3.0, -3.4, zf), 0)
    counter(k, C, 10.0, 2.2, 3.5)
    C.col(k, (10.3, 2.3, 3.5), (0, 0, 1.75))
    k.m.spot("Shopkeeper", (3.0, -6.0, zf), 0)
    k.m.spot("Counter", (3.0, -3.4, zf + 3.5), 0)
    ct = zf + 3.5
    br = k("brass")
    C.cyl(br, 0.5, 0.6, (-3.2, 0, 3.5), (-3.2, 0, 3.7), seg=10)
    C.cyl(br, 0.08, 0.08, (-3.2, 0, 3.7), (-3.2, 0, 5.4), seg=6)
    C.box(br, (2.2, 0.12, 0.12), (-3.2, 0, 5.4))
    for sx in (-1, 1):
        C.cyl(br, 0.03, 0.03, (-3.2 + sx * 1.05, 0, 5.4), (-3.2 + sx * 1.05, 0, 4.5), seg=4)
        C.lathe(br, [(0.0, 0.0), (0.45, 0.12), (0.5, 0.22), (0.0, 0.2)], (-3.2 + sx * 1.05, 0, 4.3), seg=10)
    C.box(k("goods2"), (1.3, 0.9, 0.3), (1.6, 0.2, 3.65), r=(0, 0, 12), bevel=0.04)
    C.box(k("candle"), (1.2, 0.8, 0.2), (1.6, 0.2, 3.85), r=(0, 0, 12))
    C.cyl(k("candle"), 0.12, 0.12, (4.4, -0.3, 3.5), (4.4, -0.3, 4.2), seg=6)
    C.box(k("wood"), (1.6, 1.1, 0.5), (3.4, 0.3, 3.75), bevel=0.04)
    for a in range(5):
        C.ico(k(k.add("apples", "Apples", (200, 50, 50), "SmoothPlastic")), 0.26,
              (2.9 + (a % 3) * 0.45, 0.1 + (a // 3) * 0.45, 4.15))
    B = Loc((3.0, iy0, zf), 0)
    shelves(k, B, 13.0, 1.6, 8.6, 4, fill=fill_store)
    B.col(k, (13.0, 1.6, 8.6), (0, 0.8, 4.3))
    Sl = Loc((ix0, -1.6, zf), -90)
    shelves(k, Sl, 8.6, 1.6, 8.0, 3, fill=fill_store)
    Sl.col(k, (8.6, 1.6, 8.0), (0, 0.8, 4.0))
    Sr = Loc((ix1, -0.4, zf), 90)
    shelves(k, Sr, 7.4, 1.6, 8.0, 3, fill=fill_store)
    Sr.col(k, (7.4, 1.6, 8.0), (0, 0.8, 4.0))
    for x, y in ((-10.2, 7.4), (-8.1, 7.7), (-10.4, 5.2)):
        barrel(k, Loc(), (x, y, zf), r=0.95, h=2.7)
    k.col((3.6, 4.0, 2.7), (-9.5, 6.6, zf + 1.35))
    for i, (x, y, zz) in enumerate(((-8.8, -7.4, zf + 1.0), (-8.8, -7.4, zf + 3.0), (-6.6, -7.6, zf + 1.0))):
        crate(k, Loc(), (x, y, zz), 2.0, yaw=8 * i)
    k.col((4.4, 2.2, 4.0), (-7.8, -7.5, zf + 2.0))
    for x, y in ((-4.6, -7.6), (-3.8, -6.9), (-10.4, 3.4)):
        sack(k, Loc(), (x, y, zf), 1.0)
    T2 = Loc((-5.0, 2.6, zf), 0)
    table(k, T2, 4.4, 2.6, h=3.0)
    T2.col(k, (4.4, 2.6, 3.0), (0, 0, 1.5))
    fill_produce(k, T2, -1.4, 1.4, 3.0, 0.0)
    barrel(k, Loc(), (9.6, 7.4, zf), r=0.95, h=2.7)
    for i in range(4):
        a = TAU * i / 4
        Loc().cyl(k("wood"), 0.09, 0.09, (9.6 + math.cos(a) * 0.4, 7.4 + math.sin(a) * 0.4, zf + 1.5),
                  (9.6 + math.cos(a) * 0.7, 7.4 + math.sin(a) * 0.7, zf + 5.2), seg=4)
    rug(k, Loc((0.0, 5.0, zf), 0), 5.2, 4.2)
    for name, (x, y) in (("LampWest", (-5.0, 2.6)), ("LampCounter", (3.0, -1.0)), ("LampEast", (7.0, 4.6))):
        lantern(k, Loc(), (x, y, zf + 7.4), glow=k.light(name, rng=18, bright=1.1), hang=zc - 0.5 - (zf + 7.4) - 1.2)
    return k.m


def anvil(k, S):
    """An anvil on a banded stump, its horn pointing along local -x."""
    S.lathe(k("wood"), [(0.0, 0.0), (1.25, 0.0), (1.2, 0.2), (1.05, 1.5), (1.1, 1.7), (0.0, 1.7)], (0, 0, 0), seg=10)
    S.torus(k("iron"), 1.1, 0.07, (0, 0, 1.25), seg=12, sides=4)
    out = [(-2.4, 1.78), (-1.6, 1.98), (-1.0, 2.05), (1.7, 2.05), (1.75, 1.55), (1.1, 1.42), (0.75, 1.0),
           (0.85, 0.55), (1.35, 0.3), (1.4, 0.0), (-1.2, 0.0), (-1.15, 0.3), (-0.65, 0.55), (-0.55, 1.0),
           (-0.95, 1.45), (-1.7, 1.62)]
    S.plate(k("steel"), [(x, z + 1.7) for x, z in out], 1.0)
    S.box(k("steel"), (2.6, 1.2, 0.12), (0.35, 0, 3.78))


def bellows(k, S):
    """Bellows on a stand, nozzle along local -x."""
    t = k("timber")
    for x in (-0.9, 0.9):
        S.box(t, (0.3, 0.3, 2.2), (x, 0, 1.1))
    S.box(t, (2.4, 0.3, 0.3), (0, 0, 2.0))
    board = [(-1.7, 0.0), (-0.6, 0.6), (1.2, 0.85), (1.7, 0.0), (1.2, -0.85), (-0.6, -0.6)]
    S.plate(k("wood"), board, 0.22, at=(0, 0, 2.3), r=(90, 0, 0))
    S.plate(k("wood"), board, 0.22, at=(0, 0, 3.15), r=(90, -6, 0))
    S.plate(k("leather"), [(x * 0.92, y * 0.9) for x, y in board], 0.75, at=(0, 0, 2.72), r=(90, 0, 0))
    S.cyl(k("iron"), 0.2, 0.1, (-1.6, 0, 2.7), (-2.8, 0, 2.6), seg=6)
    S.bar(t, (1.5, 0, 3.2), (2.5, 0, 4.6), 0.2, 0.2)


def trough(k, S, w=4.6, d=2.0, h=2.4):
    st = k("stone")
    S.box(st, (w, d, 0.4), (0, 0, 0.2), bevel=0.06)
    for sy in (-1, 1):
        S.box(st, (w, 0.4, h), (0, sy * (d / 2 - 0.2), h / 2), bevel=0.06)
    for sx in (-1, 1):
        S.box(st, (0.4, d - 0.8, h), (sx * (w / 2 - 0.2), 0, h / 2), bevel=0.06)
    S.box(k("water"), (w - 0.8, d - 0.8, 0.2), (0, 0, h - 0.45))
    S.col(k, (w, d, h), (0, 0, h / 2))


def hammer(k, S, at, ln=2.0):
    x, y, z = at
    S.cyl(k("wood"), 0.09, 0.09, (x, y, z), (x, y, z + ln), seg=5)
    S.box(k("steel"), (0.85, 0.34, 0.34), (x, y, z + ln), bevel=0.04)


def tongs(k, S, at):
    x, y, z = at
    S.bar(k("iron"), (x - 0.3, y, z), (x + 0.12, y, z + 2.6), 0.1, 0.1)
    S.bar(k("iron"), (x + 0.3, y, z), (x - 0.12, y, z + 2.6), 0.1, 0.1)


def sword(k, S, at, ln=4.2):
    """A sword standing point-up, its flat facing local +y; at is the bottom of the grip."""
    x, y, z = at
    S.cyl(k("leather"), 0.1, 0.1, (x, y, z), (x, y, z + 0.9), seg=6)
    S.ball(k("brass"), 0.17, (x, y, z - 0.05), seg=6, rings=4)
    S.box(k("brass"), (1.1, 0.22, 0.18), (x, y, z + 0.98))
    S.plate(k("steel"), [(x - 0.17, z + 1.05), (x + 0.17, z + 1.05), (x + 0.12, z + ln - 0.5), (x, z + ln),
                         (x - 0.12, z + ln - 0.5)], 0.1, at=(0, y, 0))


def axe(k, S, at, ln=3.6):
    x, y, z = at
    S.cyl(k("wood"), 0.1, 0.1, (x, y, z), (x, y, z + ln), seg=5)
    S.plate(k("steel"), [(x, z + ln - 0.2), (x + 0.6, z + ln - 0.1), (x + 1.0, z + ln + 0.3), (x + 1.0, z + ln - 1.0),
                         (x + 0.6, z + ln - 0.7), (x, z + ln - 0.6)], 0.14, at=(0, y, 0))


def armour_stand(k, S):
    t, st = k("timber"), k("steel")
    S.box(t, (1.8, 0.3, 0.3), (0, 0, 0.15))
    S.box(t, (0.3, 1.8, 0.3), (0, 0, 0.15))
    S.cyl(t, 0.14, 0.14, (0, 0, 0), (0, 0, 6.0), seg=6)
    S.box(t, (2.6, 0.24, 0.24), (0, 0, 5.3))
    S.ball(st, (1.15, 0.75, 1.4), (0, 0.05, 4.3), seg=12, rings=8)
    S.cyl(st, 0.95, 1.1, (0, 0.05, 2.7), (0, 0.05, 3.3), seg=10)
    for sx in (-1, 1):
        S.ball(st, (0.62, 0.6, 0.45), (sx * 1.15, 0, 5.35), seg=10, rings=6)
    S.torus(k("brass"), 1.0, 0.08, (0, 0.05, 3.35), seg=12, sides=4)
    S.ball(st, (0.6, 0.62, 0.7), (0, 0, 6.6), seg=10, rings=7)
    S.box(k("coal"), (0.7, 0.2, 0.12), (0, 0.6, 6.55))
    k("curtain").horn(S.p(0, 0.0, 7.2), S.d(0, -0.6, 0.5), 1.4, 0.22, curve=S.d(0, -0.3, -0.6), segments=6, steps=4)


def town_blacksmith():
    """The smithy: a stone workshop with a great open archway, a slate roof on open trusses and a big forge chimney
    up its side. Inside: a forge with fire, anvil, bellows, quench trough, tool rack, weapon rack, armour stand,
    coal pile, workbench and a counter."""
    k = Kit("TownBlacksmith", "Smith", True, stone=(150, 144, 138), sign=(62, 50, 46))
    x0, x1, y0, y1 = -14.0, 14.0, -11.0, 11.0
    zf, zw = 0.6, 15.0
    T = 1.4
    plinth(k, x0, x1, y0, y1)
    F = faces(x0, x1, y0, y1)
    Lf, Lb, Ll, Lr = (F[s][0] for s in ("front", "back", "left", "right"))
    lay = [("stone", T)]
    ar, zs = 6.4, 7.4
    wall_run(k, Lf, x0, -ar, zf, zw, lay, coursed=True)
    wall_run(k, Lf, ar, x1, zf, zw, lay, coursed=True)
    st, tr = k("stone"), k("stone_light")
    outline = [(math.cos(a) * ar, zs + math.sin(a) * ar) for a in arc(math.pi, 0, 14)] + [(ar, zw), (-ar, zw)]
    Lf.plate(st, outline, T, at=(0, -T / 2, 0))
    arch_ring(tr, Lf, 0.0, zs, ar - 0.05, ar + 1.1, 0.0, 0.45, n=11, key=tr, key_up=0.55)
    arch_ring(tr, Lf.sub((0, -T, 0), 180), 0.0, zs, ar - 0.05, ar + 0.9, 0.0, 0.3, n=11)
    for s in (-1, 1):
        Lf.box(tr, (1.6, T + 0.9, 0.7), (s * (ar + 0.6), -T / 2, zs - 0.35), bevel=0.06)
        Lf.box(tr, (1.8, T + 0.6, 0.8), (s * (ar + 0.6), -T / 2, zf + 0.4), bevel=0.06)
    for xa, xb, zb in ((-ar, ar, zs + ar * 0.93), (-ar, -ar * 0.7, zs + ar * 0.65), (ar * 0.7, ar, zs + ar * 0.65)):
        Lf.col(k, (xb - xa, T, zw - zb), ((xa + xb) / 2, -T / 2, (zb + zw) / 2))
    win = dict(frame="stone_light", sill="stone_light", bars="iron")
    wall_run(k, Lb, x0, x1, zf, zw, lay, [(-8.0, 3.0, 6.4, 11.4), (8.0, 3.0, 6.4, 11.4)], coursed=True)
    iy = y1 - T
    wall_run(k, Ll, -iy, iy, zf, zw, lay, coursed=True)
    wall_run(k, Lr, -iy, iy, zf, zw, lay, [(-4.6, 3.0, 6.4, 11.4), (4.6, 3.0, 6.4, 11.4)], coursed=True)
    for L_, u in ((Lb, -8.0), (Lb, 8.0), (Lr, -4.6), (Lr, 4.6)):
        hole_window(k, L_, u, 6.4, 11.4, 3.0, T, **win)
    all_quoins(k, (x0, x1, y0, y1), zf, zw)
    rise = 8.6
    ri = gable_roof(k, 0.0, 0.0, x1 - x0, y1 - y0, zw, rise, axis="x", style="slate", over_end=1.2)
    for L_ in (Ll, Lr):
        gable_fill(k, "stone", L_, y1, zw, rise, th=T)
    chimney(k, x0 - 1.3, 0.0, -1.0, zw + rise + 3.4, w=2.6, d=4.6)
    # the open roof: trusses and purlins under the slates
    tp = k("timber")
    ix0, ix1, iy0, iy1 = x0 + T, x1 - T, y0 + T, y1 - T
    a = ri["a"]
    W = Loc()
    for s in (1, -1):
        nrm = V(0, s * math.sin(a), math.cos(a))
        p0 = V(0, s * iy1, zw + (y1 - iy1) * math.tan(a)) - nrm * 0.5
        p1 = V(0, 0, zw + rise) - nrm * 0.5
        for x in (-7.0, 0.0, 7.0):
            W.bar(tp, p0 + V(x, 0, 0), p1 + V(x, 0, 0) + V(0, -s * 0.2, 0), 0.8, 0.7, hint=(1, 0, 0))
            W.bar(tp, V(x, 0, zw + 1.0), (p0 + p1) / 2 + V(x, 0, -0.4), 0.45, 0.5, hint=(1, 0, 0))
        pm = (p0 + p1) / 2 - nrm * 0.75
        W.bar(tp, V(ix0, pm.y, pm.z), V(ix1, pm.y, pm.z), 0.7, 0.7, hint=nrm)
    for x in (-7.0, 0.0, 7.0):
        tp.box((0.8, iy1 - iy0, 0.9), (x, 0, zw - 0.1), bevel=0.06, segments=1)
        tp.box((0.7, 0.7, rise - 0.9), (x, 0, zw + (rise - 0.9) / 2), bevel=0.05, segments=1)
    # floor, threshold and step through the archway
    flag_floor(k, ix0, ix1, iy0, iy1, zf)
    flag_floor(k, -ar, ar, iy1, y1, zf)
    tr.box((2 * ar + 1.2, 1.8, 1.2), (0, y1 + 0.9, zf - 0.6), bevel=0.08, segments=1)
    k.col((2 * ar + 1.2, 1.8, 1.2), (0, y1 + 0.9, zf - 0.6))
    # the forge against the left wall, under a stone hood that runs into the chimney
    Fg = Loc((ix0, 0.0, zf), -90)
    fw, fd, fh = 7.0, 4.4, 2.8
    Fg.box(st, (fw, fd, fh), (0, fd / 2, fh / 2), bevel=0.1)
    for s in (-1, 1):
        Fg.box(tr, (0.6, fd + 0.2, 0.5), (s * (fw / 2 - 0.3), fd / 2, fh + 0.25), bevel=0.05)
    Fg.box(tr, (fw, 0.6, 0.5), (0, fd - 0.2, fh + 0.25), bevel=0.05)
    Fg.box(k("coal"), (fw - 1.4, fd - 1.0, 0.3), (0, fd / 2 - 0.2, fh + 0.1))
    fire = k.light("ForgeFire", (255, 128, 44), rng=34, bright=2.4)
    rng = random.Random(3)
    for i in range(9):
        fire.ico((0.42, 0.36, 0.22), Fg.p(rng.uniform(-2.3, 2.3), rng.uniform(1.0, 3.2), fh + 0.32))
    hearth_fire(k, Fg, (0, 2.1, fh + 0.2), fire, s=0.85)

    def hood_ring(hw, d, z):
        return [Fg.p(-hw, 0.0, z), Fg.p(hw, 0.0, z), Fg.p(hw, d, z), Fg.p(-hw, d, z)]

    st.loft([hood_ring(3.7, 4.7, 7.2), hood_ring(3.7, 4.7, 7.9), hood_ring(1.9, 2.4, 12.6),
             hood_ring(1.9, 2.4, zw - zf)])
    tr.loft([hood_ring(3.95, 4.95, 6.7), hood_ring(3.95, 4.95, 7.3)])
    for s in (-1, 1):
        Fg.bar(k("iron"), (s * 3.3, 0.1, 5.2), (s * 3.3, 4.2, 6.75), 0.16, 0.16, hint=(1, 0, 0))
    Fg.col(k, (fw, fd, fh), (0, fd / 2, fh / 2))
    # anvil, bellows, quench trough, coal
    anvil(k, Loc((-4.6, 0.4, zf), 0))
    k.col((4.0, 1.6, 3.8), (-4.6, 0.4, zf + 1.9))
    bellows(k, Loc((-10.4, -5.5, zf), -90))
    k.col((1.8, 3.4, 3.2), (-10.4, -5.5, zf + 1.6))
    trough(k, Loc((-6.4, 6.2, zf), 0), 4.4, 1.9, 2.3)
    bin_ = Loc((-10.8, 6.6, zf), 0)
    for sx in (-1, 1):
        bin_.box(k("wood"), (0.3, 3.2, 1.4), (sx * 1.5, 0, 0.7))
    bin_.box(k("wood"), (3.3, 0.3, 1.4), (0, -1.5, 0.7))
    rng = random.Random(9)
    for i in range(18):
        r = rng.uniform(0.35, 0.6)
        bin_.ico(k("coal"), (r, r * 0.9, r * 0.8), (rng.uniform(-1.2, 1.2), rng.uniform(-1.2, 1.4),
                                                    0.3 + (1.0 - abs(rng.uniform(-1, 1))) * 0.9))
    k.col((3.4, 3.4, 1.4), (-10.8, 6.6, zf + 0.7))
    # tools on the back wall, a workbench, the weapon rack and an armour stand
    R = Loc((-2.6, iy0, zf), 0)
    R.box(k("wood"), (6.4, 0.3, 3.0), (0, 0.15, 6.6), bevel=0.05)
    for i, x in enumerate(spread(6, 2.7)):
        R.cyl(k("timber"), 0.08, 0.08, (x, 0.2, 7.6), (x, 0.7, 7.6), seg=4)
        if i % 3 == 1:
            tongs(k, R, (x, 0.55, 5.0))
        else:
            hammer(k, R, (x, 0.55, 5.6), ln=1.8 + 0.3 * (i % 2))
    Wb = Loc((5.4, iy0 + 1.2, zf), 0)
    table(k, Wb, 7.0, 2.2, h=3.2)
    Wb.col(k, (7.0, 2.2, 3.2), (0, 0, 1.6))
    Wb.box(k("iron"), (0.8, 0.9, 0.9), (2.6, 0.2, 3.65), bevel=0.05)
    Wb.cyl(k("iron"), 0.08, 0.08, (2.6, -0.6, 3.75), (2.6, 1.0, 3.75), seg=4)
    for x in (-2.4, -1.4, 0.4):
        Wb.box(k("steel"), (0.8, 0.4, 0.15), (x, 0.1, 3.4))
    Wb.cyl(k("wood"), 0.1, 0.1, (-0.4, -0.4, 3.45), (0.9, 0.2, 3.45), seg=5)
    Wb.box(k("steel"), (0.4, 0.8, 0.35), (1.0, 0.25, 3.5), bevel=0.04)
    Wr = Loc((ix1, -2.6, zf), 90)
    t = k("timber")
    for x in (-2.8, 2.8):
        Wr.box(t, (0.4, 0.4, 5.4), (x, 0.5, 2.7), bevel=0.04)
    for z in (0.9, 4.4):
        Wr.box(t, (6.0, 0.6, 0.35), (0, 0.5, z), bevel=0.04)
    for i, x in enumerate(spread(6, 2.3)):
        if i in (1, 4):
            axe(k, Wr, (x - 0.3, 0.8, 0.9))
        else:
            sword(k, Wr, (x, 0.8, 1.1), ln=3.8)
    Wr.col(k, (6.0, 1.2, 5.4), (0, 0.5, 2.7))
    sh = Wr.sub((0, 0.1, 0), 0)
    sh.plate(k("banner"), [(-1.0, 9.6), (1.0, 9.6), (1.0, 8.4), (0.0, 7.2), (-1.0, 8.4)], 0.3, at=(0, 0.2, 0))
    sh.plate(k("brass"), [(-0.25, 9.3), (0.25, 9.3), (0.25, 8.4), (0.0, 7.9), (-0.25, 8.4)], 0.4, at=(0, 0.2, 0))
    armour_stand(k, Loc((10.8, 7.6, zf), -140))
    k.col((2.4, 2.4, 6.0), (10.8, 7.6, zf + 3.0))
    # the counter, facing the archway
    C = Loc((6.6, 3.4, zf), 0)
    counter(k, C, 6.4, 2.2, 3.4)
    C.col(k, (6.6, 2.3, 3.4), (0, 0, 1.7))
    k.m.spot("Smith", (-4.6, -1.9, zf), 0)
    k.m.spot("Counter", (6.6, 3.4, zf + 3.4), 0)
    S2 = C.sub((0, 0, 3.4), 0)
    S2.box(k("steel"), (3.0, 0.25, 0.1), (-1.2, 0.0, 0.1), r=(0, 0, 15))
    S2.box(k("brass"), (0.8, 0.5, 0.2), (0.4, -0.1, 0.12), r=(0, 0, 15))
    S2.ball(k("steel"), (0.55, 0.6, 0.6), (1.9, 0.1, 0.45), seg=10, rings=6)
    S2.torus(k("iron"), 0.35, 0.08, (0.9, 0.3, 0.08), seg=10, sides=4)
    lantern(k, Loc(), (6.6, 1.6, zf + 9.0), glow=k.light("LampCounter", rng=20, bright=1.1),
            hang=zw - 0.55 - (zf + 9.0) - 1.2)
    # outside: sign, lanterns, a barrel of swords and a water butt
    hanging_sign(k, Lf, -10.2, 12.2, emblem_anvil)
    for s in (-1, 1):
        wall_lantern(k, Lf, s * 8.4, 8.2)
    barrel(k, Loc(), (-9.8, 12.7, 0.0), r=1.0, h=2.6)
    for i, a in enumerate((70, 110, 95)):
        Sb = Loc((-9.8 + 0.25 * (i - 1), 12.7, 1.4), a - 90)
        sword(k, Sb, (0, 0, 0), ln=3.4)
    barrel(k, Loc(), (10.0, 12.6, 0.0), r=1.1, h=2.8)
    k.col((2.4, 2.4, 2.8), (-9.8, 12.7, 1.4))
    k.col((2.4, 2.4, 2.8), (10.0, 12.6, 1.4))
    # a lean-to log store against the right wall, with a grindstone
    lt = Loc((x1, 0.0, 0), -90)
    for u in (-7.0, -0.4, 6.2):
        lt.box(tp, (0.6, 0.6, 9.2), (u, 4.9, 4.6), bevel=0.05)
        k.col((0.6, 0.6, 9.2), (x1 + 4.9, -u, 4.6))
    lt.box(tp, (14.2, 0.7, 0.8), (-0.4, 4.9, 9.3), bevel=0.05)
    gable_roof(k, x1, 0.4, 14.6, 11.6, 9.6, 2.6, axis="y", style="slate", over_end=0.6, sides=(-1,), ridge=False)
    for row in range(3):
        for i in range(5 - row):
            xx = x1 + 1.4 + i * 0.95 + row * 0.47
            zz = 0.45 + row * 0.82
            k("wood").cylinder(0.46, 0.46, (xx, -6.4, zz), (xx, -1.6, zz), segments=8)
    k.col((5.0, 4.8, 2.6), (x1 + 3.2, -4.0, 1.3))
    g = Loc((x1 + 3.4, 3.4, 0), 0)
    for sx in (-1, 1):
        g.box(tp, (0.3, 2.2, 2.6), (sx * 0.6, 0, 1.3))
    g.cyl(st, 1.35, 1.35, (-0.3, 0, 2.6), (0.3, 0, 2.6), seg=16)
    g.cyl(k("iron"), 0.1, 0.1, (-0.9, 0, 2.6), (0.9, 0, 2.6), seg=4)
    g.bar(k("iron"), (0.9, 0, 2.6), (0.9, 0.7, 3.1), 0.1, 0.1)
    k.col((1.6, 2.8, 4.0), (x1 + 3.4, 3.4, 2.0))
    return k.m


def pediment(k, L, u, z, w, h=1.2, key="stone_light", out=0.0):
    """A little triangular stone cap over a window head."""
    L.plate(k(key), [(u - w / 2, z), (u + w / 2, z), (u, z + h)], 0.5, at=(0, out + 0.35, 0))
    L.box(k(key), (w + 0.2, 0.7, 0.3), (u, out + 0.35, z - 0.1), bevel=0.05)


def column(k, S, at, h, r=0.7, key="marble", cap="stone_light"):
    """A round column with a moulded base and capital, standing at `at` (bottom)."""
    x, y, z = at
    S.box(k(cap), (2 * r + 0.7, 2 * r + 0.7, 0.5), (x, y, z + 0.25), bevel=0.06)
    S.lathe(k(key), [(0.0, 0.0), (r + 0.25, 0.0), (r + 0.25, 0.25), (r, 0.5), (r, h - 0.8), (r * 0.9, h - 0.6),
                     (r + 0.2, h - 0.35), (r + 0.2, h - 0.5), (0.0, h - 0.5)], (x, y, z + 0.5), seg=12)
    S.box(k(cap), (2 * r + 0.8, 2 * r + 0.8, 0.45), (x, y, z + h + 0.22 - 0.2), bevel=0.06)


def baluster_rail(k, S, x0, x1, y, z, h=3.0, key="marble", cap="stone_light", step=0.85):
    """A stone balustrade along local x from x0 to x1 at y, standing on z."""
    x0, x1 = min(x0, x1), max(x0, x1)
    n = max(2, round((x1 - x0) / step))
    for i in range(n + 1):
        x = lerp(x0, x1, i / n)
        if i in (0, n):
            S.box(k(cap), (0.75, 0.75, h), (x, y, z + h / 2), bevel=0.05)
        else:
            S.lathe(k(key), [(0.0, 0.0), (0.28, 0.0), (0.32, h * 0.35), (0.14, h * 0.75), (0.0, h - 0.4)], (x, y, z),
                    seg=6)
    S.box(k(cap), (x1 - x0 + 0.5, 0.8, 0.4), ((x0 + x1) / 2, y, z + h - 0.2), bevel=0.05)
    S.box(k(cap), (x1 - x0 + 0.3, 0.7, 0.3), ((x0 + x1) / 2, y, z + 0.15))


def roof_dormer(k, L, u, zb, w, h, depth, style="slate", wall="stone_light", along="y"):
    """A gabled dormer standing on a roof: its window wall on face L at local y = 0, running `depth` back."""
    L.box(k(wall), (w, depth, h + 1.5), (u, -depth / 2, zb + (h - 1.5) / 2), bevel=0.08)
    window(k, L, u, zb + 0.6, w - 1.6, h - 1.2, frame="stone_light", sill="stone_light", bars="paint")
    rise = w * 0.45
    gable_fill(k, wall, L.sub((u, 0, 0), 0), w / 2, zb + h, rise, th=0.6, out=0.05)
    c = L.p(u, -depth / 2 + 0.4, 0)
    gable_roof(k, c.x, c.y, depth + 0.8, w, zb + h, rise, axis=along, style=style, over_end=0.0, over_eave=0.45,
               thick=0.4, collide=False, barge="stone_light")


def earl_manor():
    """The Earl's manor: a symmetric stone mansion with a rusticated ground floor, a columned portico carrying a
    balcony, a pediment, two round corner turrets with slate cones and a hipped slate roof. Inside the ground floor:
    a double-height foyer with a grand staircase up to a closed landing, and a great hall with a long table,
    chairs, a fireplace, banners, chandeliers and rugs."""
    k = Kit("EarlManor", "Manor", True, stone=(198, 190, 176), stone_light=(230, 224, 210), stone_dark=(120, 114, 110),
            slate=(66, 74, 94), shutter=BLUE, banner=(44, 70, 140), rug=(122, 30, 42), rug2=(222, 178, 80),
            curtain=(150, 42, 52), door=(78, 50, 36), plaster=(236, 228, 212), ceiling=(112, 74, 48),
            paint=(244, 238, 224))
    x0, x1, y0, y1 = -22.0, 22.0, -16.0, 16.0
    zf, z1, z2, z3 = 1.8, 15.0, 26.0, 36.0
    plinth(k, x0, x1, y0, y1, top=zf)
    F = faces(x0, x1, y0, y1)
    Lf, Lb, Ll, Lr = (F[s][0] for s in ("front", "back", "left", "right"))
    lay = [("stone", 1.6), ("plaster", 0.2)]
    T = 1.8
    iy = y1 - T
    # ground storey: rusticated, with real openings where the foyer and great hall are
    hall_f = [(10.6, 3.0, zf + 2.8, zf + 10.2), (15.4, 3.0, zf + 2.8, zf + 10.2)]
    hall_r = [(9.0, 3.0, zf + 2.8, zf + 10.2), (-8.0, 3.0, zf + 2.8, zf + 10.2)]
    wall_run(k, Lf, x0, x1, zf, z1, lay, [(0.0, 6.0, zf, zf + 10.2)] + hall_f, coursed=True)
    wall_run(k, Lb, x0, x1, zf, z1, lay, coursed=True)
    wall_run(k, Lr, -iy, iy, zf, z1, lay, hall_r, coursed=True)
    wall_run(k, Ll, -iy, iy, zf, z1, lay, coursed=True)
    # upper storeys: smooth ashlar, solid (the rooms up there are closed)
    for L_, a, b in ((Lf, x0, x1), (Lb, x0, x1), (Lr, -iy, iy), (Ll, -iy, iy)):
        wall_run(k, L_, a, b, z1, z3, lay)
    gw = dict(frame="trim2", sill="trim2", bars="paint")
    for u, w, zb, zt in hall_f:
        hole_window(k, Lf, u, zb, zt, w, T, **gw)
        pediment(k, Lf, u, zt + 0.55, w + 1.2, key="trim2")
    for u, w, zb, zt in hall_r:
        hole_window(k, Lr, u, zb, zt, w, T, **gw)
        pediment(k, Lr, u, zt + 0.55, w + 1.2, key="trim2")
    for L_, us in ((Lf, (-10.6, -15.4)), (Lb, (-15.4, -10.6, 10.6, 15.4)), (Ll, (-8.0, 0.0, 9.0))):
        for u in us:
            window(k, L_, u, zf + 2.8, 3.0, 7.4, **gw)
            pediment(k, L_, u, zf + 10.75, 4.2, key="trim2")
    # upper windows: tall ones with pediments on the first floor, square ones on the second
    for L_, us in ((Lf, (-15.4, -10.6, 10.6, 15.4)), (Lb, (-15.4, -10.6, -4.4, 4.4, 10.6, 15.4)),
                   (Lr, (-8.0, 0.0, 9.0)), (Ll, (-8.0, 0.0, 9.0))):
        for u in us:
            window(k, L_, u, z1 + 2.4, 3.0, 7.0, **gw)
            pediment(k, L_, u, z1 + 9.95, 4.2, key="trim2")
            window(k, L_, u, z2 + 2.2, 3.0, 5.0, **gw)
    for u in (-4.4, 4.4):
        window(k, Lf, u, z1 + 2.4, 3.0, 7.0, **gw)
        window(k, Lf, u, z2 + 2.2, 3.0, 5.0, **gw)
    window(k, Lf, 0.0, z2 + 2.2, 3.0, 5.0, **gw)
    window(k, Lf, 0.0, z1 + 0.6, 4.4, 8.6, frame="stone_light", sill=None, bars="paint", arch=True,
           keystone="stone_light")
    band(k, "stone_light", (x0, x1, y0, y1), z1 + 0.3, h=0.8, out=0.4)
    band(k, "stone_light", (x0, x1, y0, y1), z2 + 0.2, h=0.5, out=0.3)
    all_quoins(k, (x0, x1, y0, y1), z1 + 0.7, z3, long=2.6, short=1.6)
    zc = cornice(k, "stone_light", (x0, x1, y0, y1), z3, layers=((0.3, 0.45), (0.65, 0.35), (1.1, 0.5)))
    # roof: slate hips, a pediment over the middle of the front, dormers and chimneys
    rise = 10.0
    hip_roof(k, 0.0, 0.0, 22.0, 16.0, zc, rise, over=1.2, style="slate")
    prise = 6.4
    yb = y1 - prise * 16.0 / rise
    gable_roof(k, 0.0, (yb + y1) / 2, y1 - yb, 17.0, zc, prise, axis="y", style="slate", over_end=1.2,
               barge="stone_light", collide=False)
    gable_fill(k, "stone", Lf, 8.5, zc, prise, th=1.2)
    Lf.plate(k("stone_light"), [(-8.9, zc - 0.05), (8.9, zc - 0.05), (0.0, zc + prise + 0.35)], 0.5, at=(0, 0.25, 0))
    Lf.plate(k("stone"), [(-7.9, zc + 0.35), (7.9, zc + 0.35), (0.0, zc + prise - 0.4)], 0.6, at=(0, 0.4, 0))
    oculus(k, Lf, 0.0, zc + 2.6, 1.3, out=0.7, bars="paint")
    for s in (-1, 1):
        L2 = Lf.sub((s * 3.2, 0.9, 0), 0)
        L2.plate(k("gold"), [(-0.6, zc + 1.4), (0.6, zc + 1.4), (0.6, zc + 0.6), (0.0, zc + 0.1), (-0.6, zc + 0.6)],
                 0.2)
    for L_, along in ((Lf, "y"), (Lb, "y")):
        for u in (-10.6, 10.6):
            roof_dormer(k, L_.sub((0, -2.4, 0), 0), u, zc + 0.9, 3.8, 4.4, 9.0, along=along)
    for x in (-12.0, 12.0):
        chimney(k, x, -3.0, zc + 2.0, zc + rise + 3.0, w=3.0, d=3.0)
    chimney(k, 18.4, 0.0, zc + 1.0, zc + 8.5, w=2.8, d=3.4)
    # the round corner turrets
    for sx in (-1, 1):
        tx, ty, tr = sx * x1, y1, 4.6
        k("stone_dark").cylinder(tr + 0.5, tr + 0.5, (tx, ty, -2.0), (tx, ty, zf), segments=20)
        nz = 16
        for i in range(nz):
            za, zb = lerp(zf, z1, i / nz), lerp(zf, z1, (i + 1) / nz)
            rr = tr + (0.08 if i % 2 else 0.0)
            k("stone").cylinder(rr, rr, (tx, ty, za + GAP), (tx, ty, zb - GAP), segments=20)
        k("stone").cylinder(tr, tr, (tx, ty, z1), (tx, ty, zc + 3.0), segments=20)
        for zz, hh in ((z1 + 0.3, 0.8), (z2 + 0.2, 0.5), (zc - 0.3, 1.0)):
            k("stone_light").cylinder(tr + 0.4, tr + 0.4, (tx, ty, zz - hh / 2), (tx, ty, zz + hh / 2), segments=20)
        k("stone_light").cylinder(tr + 0.6, tr + 0.6, (tx, ty, zc + 2.6), (tx, ty, zc + 3.4), segments=20)
        for zz, h in ((zf + 3.0, 6.0), (z1 + 2.4, 6.4), (z2 + 2.2, 5.0), (zc - 0.2, 2.6)):
            for a in (0, 90):
                ang = a if sx > 0 else 180 - a
                th = math.radians(ang)
                Lt = Loc((tx + math.cos(th) * (tr - 0.05), ty + math.sin(th) * (tr - 0.05), 0), ang - 90)
                window(k, Lt, 0.0, zz, 1.8, h, frame="trim2", sill="trim2", bars="paint")
        cone_roof(k, tx, ty, tr + 0.3, zc + 3.4, 12.0, over=1.0, style="slate", seg=20, finial="gold")
        k("banner").plate([(0.0, 0.0), (2.6, -0.4), (2.2, -0.9), (2.6, -1.4), (0.0, -1.6)], 0.08,
                          at=(tx + 0.1, ty, zc + 3.4 + 12.0 + 2.6))
        k.col((2 * tr, 2 * tr, zc + 3.4), (tx, ty, (zc + 3.4) / 2))
    # the portico: steps, columns, entablature and the balcony on top
    px = 8.6
    k("stone_dark").box((2 * px, 5.4, zf + 2.0), (0, y1 + 2.7, (zf - 2.0) / 2), bevel=0.1, segments=1)
    k("stone_light").box((2 * px + 0.4, 5.6, 0.3), (0, y1 + 2.8, zf - 0.15), bevel=0.06, segments=1)
    for i, (dy, zt) in enumerate(((6.6, zf - 0.6), (7.8, zf - 1.2))):
        k("stone_light").box((2 * px + 1.6 + i * 1.2, 1.25, zt + 0.6), (0, y1 + dy - 0.55, zt / 2 - 0.3), bevel=0.06,
                             segments=1)
    k.col((2 * px, 5.4, zf + 1.0), (0, y1 + 2.7, (zf - 1.0) / 2))
    k.col((2 * px + 1.6, 1.2, zf - 0.6 + 1.0), (0, y1 + 6.05, (zf - 0.6 - 1.0) / 2))
    k.col((2 * px + 2.8, 1.2, zf - 1.2 + 1.0), (0, y1 + 7.25, (zf - 1.2 - 1.0) / 2))
    W = Loc()
    ch = z1 - 1.4 - zf
    for x in (-6.8, -2.4, 2.4, 6.8):
        column(k, W, (x, y1 + 4.4, zf), ch)
        k.col((1.6, 1.6, ch), (x, y1 + 4.4, zf + ch / 2))
    k("stone_light").box((2 * px, 5.6, 1.6), (0, y1 + 2.8, z1 - 0.6), bevel=0.08, segments=1)
    k("stone").box((2 * px - 0.6, 5.0, 0.6), (0, y1 + 2.7, z1 - 1.6))
    k("stone_light").box((2 * px + 0.6, 6.0, 0.4), (0, y1 + 3.0, z1 + 0.35), bevel=0.06, segments=1)
    k.col((2 * px, 5.6, 2.0), (0, y1 + 2.8, z1 - 0.6))
    Bp = Loc((0, y1, 0), 0)
    baluster_rail(k, Bp, -px + 0.4, px - 0.4, 5.4, z1 + 0.55)
    for s in (-1, 1):
        Bs = Loc((s * (px - 0.4), y1, 0), 90)
        baluster_rail(k, Bs, 0.5, 5.0, 0.0, z1 + 0.55)
    k.col((2 * px, 0.6, 3.0), (0, y1 + 5.4, z1 + 2.0))
    for s in (-1, 1):
        k.col((0.6, 5.0, 3.0), (s * (px - 0.4), y1 + 2.8, z1 + 2.0))
    door(k, Lf, 0.0, zf, 6.0, 10.2, frame="stone_light", arch=True, open_=True, ft=1.0, fd=0.7, step=None)
    open_doors(k, Lf, 0.0, zf, 6.0, 9.8 - 3.0, T, angle=85)
    for s in (-1, 1):
        lantern(k, W, (s * 4.6, y1 + 4.4, zf + 8.6), glow="lamp", hang=ch - 8.6 - 1.2 - 0.1)
        urn = Loc((s * (px + 2.6), y1 + 2.0, 0), 0)
        urn.lathe(k("stone_light"), [(0.0, 0.0), (0.9, 0.0), (0.7, 0.4), (0.5, 0.9), (1.1, 1.6), (1.3, 2.4),
                                     (1.0, 2.6), (0.0, 2.6)], (0, 0, 0), seg=10)
        foliage(k, urn, -0.9, 0.9, 0.0, 2.6, seed=7 + s, fl="flowers")
        k.col((2.4, 2.4, 2.6), (s * (px + 2.6), y1 + 2.0, 1.3))
    # --- inside: the foyer ---
    ix0, ix1, iy0, iy1 = x0 + T, x1 - T, y0 + T, y1 - T
    fx = 6.5  # half width of the foyer (inner walls at +-7)
    for s in (-1, 1):
        Lw = Loc((s * (fx + 1.0), 0, 0), 90 if s < 0 else -90)
        holes = [(-4.0, 5.0, zf, zf + 9.0)] if s > 0 else []
        wall_run(k, Lw, -iy, iy, zf, z2, [("plaster", 1.0)], holes)
    Ld = Loc((-fx, 4.0, 0), -90)
    door(k, Ld, 0.0, zf, 5.0, 9.0, frame="stone_light", arch=True, double=True, step=None)
    La = Loc((fx, 4.0, 0), 90)
    arch_ring(k("stone_light"), La, 0.0, zf + 9.0 - 2.5, 2.5, 3.65, 0.0, 0.3, n=7, key=k("stone_light"))
    for s in (-1, 1):
        La.box(k("stone_light"), (0.6, 0.35, 6.5), (s * 2.8, 0.17, zf + 3.25))
    Lh = Loc((fx + 1.0, 4.0, 0), -90)
    arch_ring(k("stone_light"), Lh, 0.0, zf + 9.0 - 2.5, 2.5, 3.65, 0.0, 0.3, n=7, key=k("stone_light"))
    for s in (-1, 1):
        Lh.box(k("stone_light"), (0.6, 0.35, 6.5), (s * 2.8, 0.17, zf + 3.25))
    # checkered marble floor
    n = 6
    for i in range(n):
        for jy in range(12):
            xa, xb = lerp(-fx, fx, i / n), lerp(-fx, fx, (i + 1) / n)
            ya, yb = lerp(iy0, iy1, jy / 12), lerp(iy0, iy1, (jy + 1) / 12)
            k("marble" if (i + jy) % 2 else "marble2").box((xb - xa - 0.04, yb - ya - 0.04, 0.3),
                                                           ((xa + xb) / 2, (ya + yb) / 2, zf - 0.15))
    k.col((2 * fx, iy1 - iy0, 1.0), (0, 0, zf - 0.5))
    k("plaster").box((2 * fx + 0.2, iy1 - iy0, 0.6), (0, 0, z2 + 0.3))
    for y in spread(5, iy1):
        k("paint").box((2 * fx, 0.6, 0.7), (0, y, z2 - 0.35), bevel=0.05, segments=1)
    k("paint").box((0.6, iy1 - iy0, 0.7), (0, 0, z2 - 0.35), bevel=0.05, segments=1)
    # the grand staircase up to the landing at the back, and the landing's balustrade and door
    sw_ = 7.0
    run = 15.0
    St = Loc((0, 7.0, zf), 180)
    stairs(k, St, sw_, run, z1 - zf, key="marble", riser="stone", rails=(), col=True)
    for s in (-1, 1):
        x = s * (sw_ / 2 + 0.3)
        nb = 13
        for i in range(nb + 1):
            t = i / nb
            yy = 7.0 - run * t
            zz = zf + (z1 - zf) * t
            if i in (0, nb):
                k("stone_light").box((0.8, 0.8, 4.0), (x, yy, zz + 2.0), bevel=0.06, segments=1)
            else:
                W.lathe(k("marble"), [(0.0, 0.0), (0.22, 0.0), (0.3, 0.8), (0.12, 2.2), (0.0, 2.9)],
                        (x, yy, zz), seg=6)
        W.bar(k("stone_light"), (x, 7.0, zf + 3.2), (x, 7.0 - run, z1 + 3.2), 0.6, 0.45, hint=(1, 0, 0))
        W.bar(k("stone"), (x, 7.4, zf - 0.3), (x, 7.0 - run, z1 - 0.7), 0.9, 1.0, hint=(1, 0, 0))
    yl = 7.0 - run
    k("marble").box((2 * fx, yl - iy0, 0.6), (0, (yl + iy0) / 2, z1 - 0.3))
    k("stone_light").box((2 * fx, 0.6, 1.0), (0, yl - 0.1, z1 - 0.9), bevel=0.06, segments=1)
    k.col((2 * fx, yl - iy0, 0.6), (0, (yl + iy0) / 2, z1 - 0.3))
    Lr2 = Loc((0, yl, 0), 0)
    for s in (-1, 1):
        baluster_rail(k, Lr2, s * (sw_ / 2 + 0.3), s * (fx - 0.2), -0.3, z1)
        k.col((fx - sw_ / 2, 0.6, 3.0), (s * (fx + sw_ / 2) / 2, yl - 0.3, z1 + 1.5))
        column(k, W, (s * (sw_ / 2 + 0.6), yl - 0.9, zf), z1 - zf - 1.1, r=0.55)
    Lbd = Loc((0, iy0, 0), 0)
    door(k, Lbd, 0.0, z1, 4.8, 8.4, frame="stone_light", arch=True, double=True, step=None)
    banner(k, Loc((-fx, -2.0, 0), -90), (0.0, 0.0, z2 - 2.0), 2.4, 8.0)
    banner(k, Loc((fx, 2.0, 0), 90), (0.0, 0.0, z2 - 2.0), 2.4, 8.0)
    rug(k, Loc((0, 10.6, zf), 0), 6.0, 5.4)
    foyer = k.light("ChandelierFoyer", rng=30, bright=1.4)
    chandelier(k, W, (0.0, 4.0, z2 - 6.5), 2.6, foyer, z2)
    chandelier(k, W, (0.0, 4.0, z2 - 4.8), 1.5, foyer, z2 - 4.4)
    # --- inside: the great hall ---
    hx0 = fx + 1.0
    plank_floor(k, hx0, ix1, iy0, iy1, zf)
    ceiling(k, hx0, ix1, iy0, iy1, z1 - 0.6, beams="x", spacing=4.0)
    tx = (hx0 + ix1) / 2
    Tb = Loc((tx, 0.0, zf), 90)
    table(k, Tb, 18.0, 3.6, h=3.2, top="wood")
    Tb.col(k, (18.0, 3.6, 3.2), (0, 0, 1.6))
    rug(k, Loc((tx, 0.0, zf), 90), 23.0, 8.4)
    cloth = k.add("tablecloth", "TableRunner", (196, 50, 58), "Fabric")
    k(cloth).box((17.0, 1.4, 0.06), Tb.p(0, 0, 3.23), r=Tb.R)
    for i, yy in enumerate(spread(7, 7.6)):
        for s in (-1, 1):
            chair(k, Loc((tx + s * 2.7, yy, zf), 90 * s), h=2.0, back=5.0, cushion="rug")
            k("steel").cylinder(0.55, 0.55, (tx + s * 1.2, yy, zf + 3.2), (tx + s * 1.2, yy, zf + 3.28), segments=10)
            Loc((tx + s * 1.55, yy + 0.6, zf + 3.2), 0).lathe(k("gold"), [(0.0, 0.0), (0.22, 0.0), (0.05, 0.1), (0.05, 0.5),
                                                                          (0.24, 0.65), (0.26, 1.0), (0.0, 0.85)],
                                                               (0, 0, 0), seg=8)
    k.col((1.8, 18.0, 5.0), (tx - 2.7, 0.0, zf + 2.5))
    k.col((1.8, 18.0, 5.0), (tx + 2.7, 0.0, zf + 2.5))
    chair(k, Loc((tx, -10.4, zf), 0), h=2.2, back=5.2, cushion="rug", grand=True)
    k.col((2.4, 2.4, 6.0), (tx, -10.4, zf + 3.0))
    k.m.spot("Earl", (tx, -10.4, zf), 0)
    chair(k, Loc((tx, 10.4, zf), 180), h=2.0, back=5.0, cushion="rug")
    candles = k.light("TableCandles", rng=16, bright=0.9)
    for yy in (-4.5, 4.5):
        C = Loc((tx, yy, zf + 3.2), 0)
        C.lathe(k("gold"), [(0.0, 0.0), (0.5, 0.0), (0.12, 0.3), (0.1, 1.3), (0.2, 1.4), (0.0, 1.4)], (0, 0, 0), seg=8)
        C.bar(k("gold"), (-0.9, 0, 1.35), (0.9, 0, 1.35), 0.14, 0.14, hint=(0, 0, 1))
        for x in (-0.9, 0.0, 0.9):
            C.cyl(k("candle"), 0.12, 0.12, (x, 0, 1.4 + (0.2 if x == 0 else 0)), (x, 0, 2.1 + (0.2 if x == 0 else 0)),
                  seg=6)
            candles.gem(0.12, C.p(x, 0, 2.3 + (0.2 if x == 0 else 0)), facets=4, height=1.8)
    Loc((tx, 0, zf + 3.2), 0).lathe(k("steel"), [(0.0, 0.0), (1.3, 0.0), (1.4, 0.2), (0.0, 0.2)], (0, 0, 0), seg=12)
    k("goods").ball((0.9, 0.7, 0.55), (tx, 0, zf + 3.8), segments=10, rings=6)
    k("goods").box((1.4, 0.6, 0.5), (tx + 0.8, 2.0, zf + 3.45), bevel=0.15, segments=2)
    Fp = Loc((ix1, 0.0, zf), 90)
    fireplace(k, Fp, w=8.4, h=6.6, d=2.6, top=z1 - 0.6 - zf, light=k.light("HallFire", (255, 140, 60), rng=30,
                                                                              bright=1.8), key="marble")
    Fp.plate(k("gold"), [(-1.6, 11.2), (1.6, 11.2), (1.6, 9.6), (0.0, 8.4), (-1.6, 9.6)], 0.3, at=(0, 2.1, 0))
    Fp.plate(k("banner"), [(-1.2, 10.9), (1.2, 10.9), (1.2, 9.7), (0.0, 8.8), (-1.2, 9.7)], 0.4, at=(0, 2.1, 0))
    for x in (-3.2, 3.2):
        Fp.lathe(k("gold"), [(0.0, 0.0), (0.35, 0.0), (0.1, 0.25), (0.1, 1.0), (0.25, 1.1), (0.0, 1.1)],
                 (x, 1.6, 8.1), seg=8)
    rug(k, Loc((ix1 - 4.6, 0.0, zf), 90), 6.0, 3.0, z=0.02)
    for yy in (-9.0, 9.0):
        banner(k, Loc((hx0, yy, 0), -90), (0.0, 0.0, z1 - 1.8), 2.6, 9.0)
    banner(k, Loc((tx, iy0, 0), 0), (0.0, 0.0, z1 - 1.6), 4.0, 10.0)
    hall_a = k.light("ChandelierHallA", rng=26, bright=1.2)
    hall_b = k.light("ChandelierHallB", rng=26, bright=1.2)
    chandelier(k, W, (tx, -5.0, z1 - 5.0), 2.2, hall_a, z1 - 0.6)
    chandelier(k, W, (tx, 5.0, z1 - 5.0), 2.2, hall_b, z1 - 0.6)
    armour_stand(k, Loc((hx0 + 1.6, 11.4, zf), -60))
    k.col((2.4, 2.4, 6.0), (hx0 + 1.6, 11.4, zf + 3.0))
    Sb = Loc((hx0, -1.0, zf), -90)
    Sb.box(k("furn"), (5.0, 1.8, 3.4), (0, 0.9, 1.7), bevel=0.08)
    Sb.box(k("wood"), (5.4, 2.0, 0.3), (0, 1.0, 3.55), bevel=0.05)
    for x in (-1.6, 1.6):
        Sb.lathe(k("gold"), [(0.0, 0.0), (0.45, 0.0), (0.6, 0.6), (0.35, 1.3), (0.45, 1.6), (0.0, 1.6)], (x, 1.0, 3.7),
                 seg=10)
    Sb.col(k, (5.0, 1.8, 3.4), (0, 0.9, 1.7))
    return k.m


def keg_rack(k, S, w, rows=2, n=4):
    """Kegs lying on a rack against a wall (facing local +y), each with a brass tap."""
    t = k("furn")
    for sx in (-1, 1):
        S.box(t, (0.4, 2.4, rows * 2.4 + 0.6), (sx * (w / 2 - 0.2), 1.2, (rows * 2.4 + 0.6) / 2), bevel=0.04)
    for r in range(rows):
        z = 0.5 + r * 2.4
        for sy in (0.3, 2.1):
            S.box(t, (w, 0.3, 0.3), (0, sy, z), bevel=0.03)
        m = n - r
        for i in range(m):
            x = -w / 2 + 0.6 + (w - 1.2) * (i + 0.5) / m
            Sk = S.sub((x, 1.2, z - 0.85), 90)
            barrel(k, Sk, (0, 0, 0), r=0.95, h=2.3, lying=True)
            S.cyl(k("brass"), 0.1, 0.1, (x, 2.35, z + 0.15), (x, 2.75, z + 0.15), seg=6)
            S.cyl(k("brass"), 0.07, 0.07, (x, 2.75, z + 0.15), (x, 2.75, z - 0.25), seg=4)


def tankard(k, S, at, key="wood"):
    x, y, z = at
    S.cyl(k(key), 0.3, 0.32, (x, y, z), (x, y, z + 0.75), seg=8)
    S.torus(k("iron"), 0.32, 0.04, (x, y, z + 0.55), seg=8, sides=3)
    S.torus(k("iron"), 0.22, 0.05, (x + 0.38, y, z + 0.38), r=(90, 0, 0), seg=8, sides=3)


def town_inn():
    """The inn: a stone ground floor with a jettied timber storey and a central cross gable, under a clay roof
    with two chimneys. Inside: a bar with kegs behind it, tables, benches and stools, a fireplace, a chandelier
    and stairs up to a landing."""
    k = Kit("TownInn", "Inn", True, plaster=(242, 226, 196), shutter=(140, 62, 46), sign=(118, 42, 38),
            rug=(130, 52, 40), rug2=(214, 170, 90))
    x0, x1, y0, y1 = -15.0, 15.0, -12.0, 12.0
    zf, zc, z2 = 0.6, 12.6, 23.2
    plinth(k, x0, x1, y0, y1)
    F = faces(x0, x1, y0, y1)
    Lf, Lb, Ll, Lr = (F[s][0] for s in ("front", "back", "left", "right"))
    lay = [("stone", 1.0), ("plaster", 0.2)]
    fw = [(-10.2, 4.0, 3.2, 8.8), (4.2, 4.0, 3.2, 8.8), (10.4, 4.0, 3.2, 8.8)]
    T = wall_run(k, Lf, x0, x1, zf, zc, lay, [(-3.4, 5.0, zf, zf + 8.6)] + fw, coursed=True, wain=3.2)
    wall_run(k, Lb, x0, x1, zf, zc, lay, [(-0.4, 3.0, 4.6, 9.4)], coursed=True, wain=3.2)
    iy = y1 - T
    wall_run(k, Ll, -iy, iy, zf, zc, lay, [(4.6, 3.4, 3.6, 8.8)], coursed=True, wain=3.2)
    wall_run(k, Lr, -iy, iy, zf, zc, lay, [(-7.4, 3.4, 3.6, 8.8), (5.0, 3.0, 3.6, 8.8)], coursed=True, wain=3.2)
    win = dict(frame="timber", sill="stone_light", bars="timber", shutters="board")
    for u, w, zb, zt in fw:
        hole_window(k, Lf, u, zb, zt, w, T, **win)
    hole_window(k, Lb, -0.4, 4.6, 9.4, 3.0, T, **win)
    hole_window(k, Ll, 4.6, 3.6, 8.8, 3.4, T, **win)
    hole_window(k, Lr, -7.4, 3.6, 8.8, 3.4, T, **win)
    hole_window(k, Lr, 5.0, 3.6, 8.8, 3.0, T, **win)
    door(k, Lf, -3.4, zf, 5.0, 8.6, frame="timber", open_=True, ft=0.6, fd=0.55)
    open_doors(k, Lf, -3.4, zf, 5.0, 8.4, T)
    all_quoins(k, (x0, x1, y0, y1), zf, zc)
    for x in (-6.8, 0.0):
        wall_lantern(k, Lf, x, 7.8)
    hanging_sign(k, Lf, -14.2, 11.0, emblem_mug, length=3.6, bw=3.0, bh=2.3)
    for x in (-10.2, 7.3):
        Sb = Loc((x, y1 + 1.6, 0), 0)
        bench(k, Sb, 4.6)
        Sb.col(k, (4.6, 1.1, 1.9), (0, 0, 0.95))
    Sp = Loc((13.8, 13.4, 0), 0)
    barrel(k, Sp, (0, 0, 0), r=1.0, h=2.2)
    foliage(k, Sp, -0.6, 0.6, 0.0, 2.2, seed=4)
    k.col((2.2, 2.2, 2.2), (13.8, 13.4, 1.1))
    # upper storey, jettied, with a cross gable over the door
    jetty(k, Lf, x0, x1, zc, 1.2, brackets=(x0 + 0.4, -7.6, 1.0, 7.6, x1 - 0.4))
    up = [(-11.0, 3.2, 4.8, 2.6), (-5.6, 3.2, 4.8, 2.6), (5.6, 3.2, 4.8, 2.6), (11.0, 3.2, 4.8, 2.6)]
    sw = [(-5.0, 3.0, 4.6, 2.6), (5.0, 3.0, 4.6, 2.6)]
    yf = y1 + 1.2
    F2 = storey(k, (x0, x1, y0, yf), zc, z2, frame="curved", wins={"front": up + [(0.0, 3.4, 5.0, 2.4)],
                "back": up, "left": sw, "right": sw}, win={"sill": "timber", "wbox": True, "fl": "flowers2"})
    rise = 9.0
    span = yf - y0
    gable_roof(k, 0.0, (y0 + yf) / 2, x1 - x0, span, z2, rise, axis="x", style="clay", over_end=1.2, finial=True)
    for side in ("left", "right"):
        Lg, half = F2[side]
        gable_fill(k, "plaster", Lg, half, z2, rise)
        Lg.bar(k("timber"), (0, 0.17, z2), (0, 0.17, z2 + rise - 0.6), 0.6, 0.34)
        Lg.bar(k("timber"), (-8.6, 0.16, z2 + 1.8), (8.6, 0.16, z2 + 1.8), 0.5, 0.32)
        for s in (-1, 1):
            Lg.bar(k("timber"), (s * 0.3, 0.14, z2 + 6.0), (s * 5.0, 0.14, z2 + 2.2), 0.4, 0.28)
        window(k, Lg, 0.0, z2 + 2.4, 2.0, 2.6, sill="timber")
    crise = 7.0
    yb = (y0 + yf) / 2 + (rise - crise) * span / 2 / rise
    gable_roof(k, 0.0, (yb + yf) / 2, yf - yb, 11.0, z2, crise, axis="y", style="clay", over_end=1.2, collide=False,
               finial=True)
    Lc = F2["front"][0]
    gable_fill(k, "plaster", Lc, 5.5, z2, crise)
    Lc.bar(k("timber"), (0, 0.17, z2), (0, 0.17, z2 + crise - 0.5), 0.6, 0.34)
    Lc.bar(k("timber"), (-5.0, 0.16, z2 + 0.3), (5.0, 0.16, z2 + 0.3), 0.6, 0.34)
    for s in (-1, 1):
        Lc.bar(k("timber"), (s * 0.3, 0.14, z2 + 4.8), (s * 4.2, 0.14, z2 + 0.9), 0.4, 0.28)
    window(k, Lc, 0.0, z2 + 1.4, 1.8, 2.8, sill="timber", drapes=False)
    chimney(k, x1 + 1.3, 1.6, -1.0, z2 + rise + 2.0, w=2.6, d=4.0)
    chimney(k, -9.0, -6.0, z2 - 2.0, z2 + rise - 1.0, w=2.4, d=2.4)
    # inside
    ix0, ix1, iy0, iy1 = x0 + T, x1 - T, y0 + T, y1 - T
    plank_floor(k, ix0, ix1, iy0, iy1, zf)
    ceiling(k, ix0, ix1, iy0, iy1, zc - 0.5, beams="y", spacing=4.6)
    # the bar along the back left, kegs and shelves behind it
    C = Loc((-8.2, -5.2, zf), 0)
    counter(k, C, 10.8, 2.2, 3.6)
    C.col(k, (11.0, 2.3, 3.6), (0, 0, 1.8))
    k.m.spot("Innkeeper", (-8.2, -7.6, zf), 0)
    k.m.spot("Counter", (-8.2, -5.2, zf + 3.6), 0)
    for i, x in enumerate((-3.6, -2.2, 1.2, 2.9)):
        tankard(k, C, (x, 0.1 * (i % 2), 3.6))
    bottle(k, k(k.add("bottle_g", "BottlesGreen", (70, 150, 96), "Glass")), C, (-0.6, -0.3, 3.6), 1.2)
    C.cyl(k("candle"), 0.14, 0.14, (4.4, -0.2, 3.6), (4.4, -0.2, 4.4), seg=6)
    for x in (-12.0, -9.6, -7.2, -4.8):
        stool(k, Loc((x, -3.2, zf), 0), h=2.4)
    K = Loc((-8.2, iy0, zf), 0)
    keg_rack(k, K, 10.0, rows=2, n=4)
    K.col(k, (10.0, 2.6, 5.4), (0, 1.3, 2.7))
    K.box(k("timber"), (10.0, 1.4, 0.25), (0, 0.7, 7.4), bevel=0.04)
    K.box(k("timber"), (10.0, 1.4, 0.25), (0, 0.7, 9.4), bevel=0.04)
    for i, x in enumerate(spread(9, 4.5)):
        if i % 3 == 0:
            bottle(k, k("bottle_g"), K, (x, 0.7, 7.55), 1.1)
            bottle(k, k(k.add("bottle_a", "BottlesAmber", (206, 130, 50), "Glass")), K, (x + 0.3, 0.6, 9.55), 1.0)
        else:
            tankard(k, K, (x, 0.7, 7.55))
            K.lathe(k("pots"), [(0.0, 0.0), (0.3, 0.0), (0.4, 0.4), (0.25, 0.75), (0.3, 0.85), (0.0, 0.85)],
                    (x, 0.7, 9.55), seg=8)
    # stairs up the back wall to a landing with a door
    zl = zf + 5.0
    Sst = Loc((4.0, iy0 + 1.6, zf), -90)
    stairs(k, Sst, 3.2, 6.6, 5.0, rails=(-1,))
    Ld = Loc((10.6, iy0, zf), 0)
    Ld.box(k("wood"), (3.2, 4.2, 0.4), (1.6, 2.1, 5.0 - 0.2), bevel=0.05)
    Ld.box(k("timber"), (3.2, 4.0, 4.6), (1.6, 2.0, 2.3))
    Ld.box(k("timber"), (0.5, 0.5, 8.6), (0.25, 3.95, 4.3), bevel=0.04)
    Ld.box(k("timber"), (3.2, 0.3, 0.3), (1.6, 3.95, 8.4))
    for x in spread(4, 1.4):
        Ld.box(k("timber"), (0.16, 0.16, 3.4), (1.7 + x, 3.95, 6.7))
    Ld.col(k, (3.2, 4.2, 5.0), (1.6, 2.1, 2.5))
    Ld.col(k, (3.2, 0.3, 3.6), (1.6, 3.95, 6.8))
    Dr = Loc((ix1, iy0 + 2.0, zf), 90)
    door(k, Dr, 0.0, 5.0, 3.4, 5.8, frame="timber", step=None, studs=True)
    # the fireplace on the right wall
    Fp = Loc((ix1, 1.6, zf), 90)
    hearth = k.light("HearthFire", (255, 140, 60), rng=26, bright=1.8)
    fireplace(k, Fp, w=6.6, h=5.4, d=2.2, top=zc - 0.5 - zf, light=hearth)
    for sx in (-1, 1):
        sword(k, Fp, (sx * 1.6, 1.75, 6.95), ln=3.0)
    Fp.plate(k("banner"), [(-1.1, 9.6), (1.1, 9.6), (1.1, 8.4), (0.0, 7.2), (-1.1, 8.4)], 0.3, at=(0, 1.8, 0))
    Fp.plate(k("brass"), [(-0.3, 9.3), (0.3, 9.3), (0.3, 8.5), (0.0, 8.0), (-0.3, 8.5)], 0.4, at=(0, 1.8, 0))
    for x in (-2.6, 2.4):
        tankard(k, Fp, (x, 2.3, 6.9), key="pots")
    rug(k, Loc((9.4, 1.6, zf), 90), 6.0, 4.0)
    # tables
    T1 = Loc((-6.8, 3.6, zf), 0)
    table(k, T1, 7.4, 2.6)
    T1.col(k, (7.4, 2.6, 3.2), (0, 0, 1.6))
    for sy in (-1, 1):
        bench(k, T1.sub((0, sy * 2.2, 0), 0), 6.8)
        T1.col(k, (6.8, 1.1, 1.9), (0, sy * 2.2, 0.95))
    for x in (-2.0, 1.5):
        tankard(k, T1, (x, 0.3, 3.2))
    T2 = Loc((3.2, 4.8, zf), 0)
    round_table(k, T2, 1.9)
    T2.col(k, (3.6, 3.6, 3.2), (0, 0, 1.6))
    for a in (45, 135, 225, 315):
        r = math.radians(a)
        stool(k, T2.sub((math.cos(r) * 2.8, math.sin(r) * 2.8, 0), 0))
    tankard(k, T2, (0.4, 0.2, 3.2))
    T3 = Loc((5.2, -1.4, zf), 90)
    table(k, T3, 5.0, 2.6)
    T3.col(k, (5.0, 2.6, 3.2), (0, 0, 1.6))
    for sy in (-1, 1):
        bench(k, T3.sub((0, sy * 2.2, 0), 0), 4.4)
    T4 = Loc((-1.4, -1.2, zf), 0)
    table(k, T4, 3.0, 2.6)
    T4.col(k, (3.0, 2.6, 3.2), (0, 0, 1.6))
    for sy, yaw in ((-1, 0), (1, 180)):
        chair(k, T4.sub((0, sy * 2.0, 0), yaw))
    C4 = T4.sub((0, 0, 3.2), 0)
    C4.cyl(k("candle"), 0.14, 0.14, (0, 0, 0), (0, 0, 0.8), seg=6)
    for x, y in ((-12.0, 9.0), (-12.4, 6.8), (-10.0, 9.4)):
        barrel(k, Loc(), (x, y, zf), r=0.95, h=2.6)
    k.col((3.6, 4.0, 2.6), (-11.4, 8.0, zf + 1.3))
    wheel = k.light("Chandelier", rng=26, bright=1.3)
    chandelier(k, Loc(), (-1.0, 2.0, zf + 7.6), 2.0, wheel, zc - 0.5)
    lantern(k, Loc(), (-8.2, -3.6, zf + 7.8), glow=k.light("LampBar", rng=18, bright=1.1),
            hang=zc - 0.5 - (zf + 7.8) - 1.2)
    return k.m


# --------------------------------------------------------------------------------------------------------------------
# Closed civic buildings, small shops and fortifications


def boards(k, L, u0, u1, z0, z1, w=1.15, keys=("wood", "wood2"), out=0.0, top=None):
    """Vertical board cladding on face L. top(u) -> height lets the boards follow a gable."""
    n = max(1, round((u1 - u0) / w))
    for i in range(n):
        a, b = lerp(u0, u1, i / n) + 0.04, lerp(u0, u1, (i + 1) / n) - 0.04
        if top:
            m = (a + b) / 2
            L.plate(k(keys[i % 2]), [(a, z0), (b, z0), (b, top(b)), (m, top(m)), (a, top(a))], 0.22,
                    at=(0, out + 0.11, 0))
        else:
            L.box(k(keys[i % 2]), (b - a, 0.22, z1 - z0), ((a + b) / 2, out + 0.11, (z0 + z1) / 2))


def battlements(k, box, z, h=3.2, th=1.0, mw=1.7, gap=1.2, key="stone", cap="stone_light", corbels=True):
    """A crenellated parapet round the top of a box footprint: a low wall, merlons and a corbelled band below."""
    x0, x1, y0, y1 = box
    p = k(key)
    hp = h * 0.42
    runs = [((x0, y1 - th / 2), (x1, y1 - th / 2), 0), ((x0, y0 + th / 2), (x1, y0 + th / 2), 0),
            ((x0 + th / 2, y0 + th), (x0 + th / 2, y1 - th), 1), ((x1 - th / 2, y0 + th), (x1 - th / 2, y1 - th), 1)]
    for (ax, ay), (bx, by), axis in runs:
        ln = abs(bx - ax) + abs(by - ay)
        if axis == 0:
            p.box((ln, th, hp), ((ax + bx) / 2, ay, z + hp / 2), bevel=0.06, segments=1)
        else:
            p.box((th, ln, hp), (ax, (ay + by) / 2, z + hp / 2), bevel=0.06, segments=1)
        n = max(1, round((ln + gap) / (mw + gap)))
        for i in range(n):
            t = (i + 0.5) / n
            c = (lerp(ax, bx, t), lerp(ay, by, t))
            size = (mw, th, h - hp) if axis == 0 else (th, mw, h - hp)
            p.box(size, (c[0], c[1], z + hp + (h - hp) / 2), bevel=0.08, segments=1)
            k(cap).box((size[0] + 0.2, size[1] + 0.2, 0.25), (c[0], c[1], z + h + 0.1), bevel=0.04, segments=1)
    band(k, cap, box, z - 0.3, h=0.6, out=0.45)
    if corbels:
        for (ax, ay), (bx, by), axis in runs:
            ln = abs(bx - ax) + abs(by - ay)
            n = max(1, round(ln / 1.6))
            for i in range(n):
                t = (i + 0.5) / n
                cx, cy = lerp(ax, bx, t), lerp(ay, by, t)
                if axis == 0:
                    sy = 1 if ay > (y0 + y1) / 2 else -1
                    k(key).box((0.6, 0.6, 0.9), (cx, cy + sy * (th / 2 + 0.05), z - 1.05), bevel=0.04, segments=1)
                else:
                    sx = 1 if ax > (x0 + x1) / 2 else -1
                    k(key).box((0.6, 0.6, 0.9), (cx + sx * (th / 2 + 0.05), cy, z - 1.05), bevel=0.04, segments=1)
    k.col((x1 - x0, y1 - y0, hp), ((x0 + x1) / 2, (y0 + y1) / 2, z + hp / 2))


def slit(k, L, u, z, h=3.2, w=0.5, out=0.0, frame="stone_light"):
    """An arrow slit: a dark slot in a stone frame."""
    L.box(k("coal"), (w, 0.1, h), (u, out + 0.05, z + h / 2))
    for s in (-1, 1):
        L.box(k(frame), (0.4, 0.35, h + 0.4), (u + s * (w / 2 + 0.2), out + 0.17, z + h / 2))
    for zz in (z - 0.2, z + h + 0.2):
        L.box(k(frame), (w + 1.2, 0.4, 0.4), (u, out + 0.2, zz), bevel=0.04)


def clock(k, L, u, z, r, out=0.0):
    """A clock face: dial, gold rim, hour marks and hands."""
    L.cyl(k("paint"), r, r, (u, out - 0.1, z), (u, out + 0.25, z), seg=20)
    L.torus(k("gold"), r + 0.15, 0.24, (u, out + 0.25, z), r=(90, 0, 0), seg=20, sides=6)
    for i in range(12):
        a = TAU * i / 12
        L.box(k("coal"), (0.2, 0.1, 0.55 if i % 3 == 0 else 0.3), (u + math.sin(a) * (r - 0.5), out + 0.31,
              z + math.cos(a) * (r - 0.5)), r=(0, math.degrees(a), 0))
    for a, ln, w in ((math.radians(300), 0.55, 0.24), (math.radians(60), 0.85, 0.16)):
        L.bar(k("coal"), (u, out + 0.38, z), (u + math.sin(a) * r * ln, out + 0.38, z + math.cos(a) * r * ln), w, 0.08)
    L.ball(k("gold"), 0.22, (u, out + 0.4, z), seg=8, rings=5)


def bell(k, W, at, r=1.2):
    x, y, z = at
    W.lathe(k("brass"), [(0.0, 0.0), (r, 0.0), (r * 0.98, 0.12 * r), (r * 0.72, 0.4 * r), (r * 0.6, 1.0 * r),
                         (r * 0.55, 1.3 * r), (r * 0.25, 1.45 * r), (0.0, 1.45 * r)], (x, y, z), seg=12)
    W.box(k("timber"), (0.5, 3.6 * r, 0.5), (x, y, z + 1.6 * r), bevel=0.04)


def arcade(k, L, x0, x1, n, zs, ztop, depth, pier=1.2, key="stone", trim="stone_light", lamps=True):
    """A row of n round arches on face L between x0 and x1 (end piers included), depth deep into the wall."""
    inner0, inner1 = x0 + pier, x1 - pier
    op = (inner1 - inner0 - (n - 1) * pier) / n
    r = op / 2
    st, tr = k(key), k(trim)
    centres = [inner0 + r + i * (op + pier) for i in range(n)]
    piers = [x0 + pier / 2, x1 - pier / 2] + [c + r + pier / 2 for c in centres[:-1]]
    for x in piers:
        L.box(st, (pier, depth, zs - 0.6), (x, -depth / 2, (zs + 0.6) / 2), bevel=0.08)
        L.box(tr, (pier + 0.4, depth + 0.3, 0.5), (x, -depth / 2, zs - 0.25), bevel=0.05)
        L.box(tr, (pier + 0.5, depth + 0.3, 0.6), (x, -depth / 2, 0.9), bevel=0.05)
        L.col(k, (pier, depth, zs), (x, -depth / 2, zs / 2))
    for c in centres:
        outline = [(c + math.cos(a) * r, zs + math.sin(a) * r) for a in arc(math.pi, 0, 12)]
        outline += [(c + r + pier / 2, ztop), (c - r - pier / 2, ztop)]
        L.plate(st, outline, depth, at=(0, -depth / 2, 0))
        arch_ring(tr, L, c, zs, r - 0.03, r + 0.75, 0.0, 0.32, n=9, key=tr, key_up=0.4)
        if lamps:
            lantern(k, L, (c, -depth / 2, zs + r - 1.7), hang=0.5)
    L.col(k, (x1 - x0, depth, ztop - (zs + r * 0.9)), ((x0 + x1) / 2, -depth / 2, (ztop + zs + r * 0.9) / 2))
    return centres


def buttress(k, L, u, z0, z1, w=1.5, d=2.2, key="stone", cap="stone_light"):
    zm = lerp(z0, z1, 0.55)
    L.box(k(key), (w, d, zm - z0), (u, d / 2, (z0 + zm) / 2), bevel=0.08)
    L.box(k(key), (w * 0.9, d * 0.62, z1 - zm), (u, d * 0.31, (zm + z1) / 2), bevel=0.08)
    L.box(k(cap), (w + 0.2, d * 0.62, 0.45), (u, d * 0.75, zm + 0.1), r=(-32, 0, 0), bevel=0.04)
    L.box(k(cap), (w * 0.9 + 0.2, d * 0.5, 0.45), (u, d * 0.4, z1 + 0.05), r=(-32, 0, 0), bevel=0.04)
    L.col(k, (w, d, z1 - z0), (u, d / 2, (z0 + z1) / 2))


def rose_window(k, L, u, z, r, out=0.0):
    """A round stained-glass window with tracery."""
    L.cyl(k("stained"), r, r, (u, out - 0.1, z), (u, out + 0.1, z), seg=20)
    for i in range(8):
        a = TAU * i / 8
        p = [(u + math.cos(a + d) * rr, z + math.sin(a + d) * rr) for d, rr in ((0.0, r * 0.3), (0.28, r * 0.75),
                                                                                   (0.0, r * 0.92), (-0.28, r * 0.75))]
        L.plate(k("stained2"), p, 0.24, at=(0, out + 0.02, 0))
        L.bar(k("stone_light"), (u + math.cos(a) * r * 0.3, out + 0.2, z + math.sin(a) * r * 0.3),
              (u + math.cos(a) * r, out + 0.2, z + math.sin(a) * r), 0.22, 0.2)
    L.torus(k("stone_light"), r * 0.3, 0.16, (u, out + 0.2, z), r=(90, 0, 0), seg=12, sides=4)
    L.torus(k("stone_light"), r + 0.25, 0.4, (u, out + 0.22, z), r=(90, 0, 0), seg=24, sides=6)
    L.ball(k("gold"), r * 0.18, (u, out + 0.25, z), seg=10, rings=6)


def town_chapel():
    """The town chapel: a tall stone nave under a steep slate roof with a rose window and buttresses, a round apse,
    and a bell tower with an octagonal spire on its front corner."""
    k = Kit("TownChapel", "Temple", stone=(196, 190, 176), stone_light=(226, 220, 204), slate=(62, 70, 90),
            door=(92, 58, 38), banner=(150, 40, 50))
    nx0, nx1, ny0, ny1 = -5.5, 12.5, -10.0, 16.0
    cx = (nx0 + nx1) / 2
    zw = 17.0
    plinth(k, nx0, nx1, ny0, ny1)
    F = storey(k, (nx0, nx1, ny0, ny1), 0.6, zw, wall="stone", wins={})
    Lf, Lb, Ll, Lr = (F[s][0] for s in ("front", "back", "left", "right"))
    sg = dict(frame="trim2", sill="trim2", bars="iron", glass="stained", drapes=False, arch=True,
              keystone="trim2")
    for L_, half in ((Ll, (ny1 - ny0) / 2), (Lr, (ny1 - ny0) / 2)):
        us = spread(4, half, 0.8)
        for i, u in enumerate(us):
            window(k, L_, u, 4.2, 2.6, 9.4, **sg)
        for u in [-half + 1.0] + [(a + b) / 2 for a, b in zip(us, us[1:])] + [half - 1.0]:
            buttress(k, L_, u, 0.6, zw - 2.0)
    band(k, "stone_light", (nx0, nx1, ny0, ny1), zw - 0.2, h=0.6, out=0.4, sides="lr")
    rise = 11.5
    gable_roof(k, cx, (ny0 + ny1) / 2, ny1 - ny0, nx1 - nx0, zw, rise, axis="y", style="slate", over_end=1.0,
               barge="stone_light", finial=False)
    Lfc = Loc((cx, ny1, 0), 0)
    gable_fill(k, "stone", Lfc, 9.0, zw, rise, th=1.2)
    Lfc.plate(k("stone_light"), [(-9.5, zw - 0.1), (9.5, zw - 0.1), (0.0, zw + rise + 0.6)], 0.6, at=(0, 0.3, 0))
    Lfc.plate(k("stone"), [(-8.5, zw + 0.3), (8.5, zw + 0.3), (0.0, zw + rise - 0.5)], 0.7, at=(0, 0.45, 0))
    rose_window(k, Lfc, 0.0, zw - 1.2, 3.4, out=0.95)
    door(k, Lfc, 0.0, 0.6, 5.2, 9.6, frame="stone_light", arch=True, double=True, studs=True, ft=0.9)
    arch_ring(k("stone_light"), Lfc, 0.0, 0.6 + 9.6 - 2.6, 3.7, 4.5, 0.0, 0.7, n=9)
    for s in (-1, 1):
        buttress(k, Lfc, s * 8.4, 0.6, zw - 1.0, w=1.8, d=2.4)
        lantern(k, Lfc, (s * 4.6, 1.0, 8.2))
        Lfc.box(k("iron"), (0.14, 1.0, 0.14), (s * 4.6, 0.5, 9.2))
    Lfc.lathe(k("gold"), [(0.0, 0.0), (0.3, 0.0), (0.2, 0.4), (0.2, 3.0), (0.0, 3.0)], (0, 0.4, zw + rise + 0.6),
              seg=6)
    Lfc.box(k("gold"), (1.8, 0.4, 0.4), (0, 0.4, zw + rise + 2.6))
    Lb_ = Loc((cx, ny0, 0), 180)
    gable_fill(k, "stone", Lb_, 9.0, zw, rise, th=1.2)
    # the apse: a half-round end with lancets under a half cone
    ar = 7.2
    k("stone_dark").cylinder(ar + 0.4, ar + 0.4, (cx, ny0, -2.0), (cx, ny0, 0.7), segments=20)
    nz = 11
    for i in range(nz):
        za, zb = lerp(0.7, 14.0, i / nz), lerp(0.7, 14.0, (i + 1) / nz)
        rr = ar + (0.07 if i % 2 else 0.0)
        k("stone").cylinder(rr, rr, (cx, ny0, za + GAP), (cx, ny0, zb - GAP), segments=20)
    k("stone_light").cylinder(ar + 0.4, ar + 0.4, (cx, ny0, 13.8), (cx, ny0, 14.4), segments=20)
    for a in (-150, -90, -30):
        th = math.radians(a)
        La = Loc((cx + math.cos(th) * (ar - 0.05), ny0 + math.sin(th) * (ar - 0.05), 0), a - 90)
        window(k, La, 0.0, 4.0, 2.0, 7.6, **sg)
    cone_roof(k, cx, ny0, ar + 0.2, 14.4, 7.0, over=0.9, style="slate", seg=20, finial=None, col=False)
    k.col((2 * ar, ar, 14.0), (cx, ny0 - ar / 2, 7.0))
    # the bell tower on the front left corner
    tx0, tx1, ty0, ty1 = -12.5, -4.5, 9.0, 17.0
    tb = (tx0, tx1, ty0, ty1)
    plinth(k, *tb)
    zt = 31.0
    Ft = storey(k, tb, 0.6, zt, wall="stone", wins={})
    all_quoins(k, tb, 0.6, zt, long=2.0, short=1.3)
    for side in ("front", "left", "back", "right"):
        L_, half = Ft[side]
        for z in (6.0, 14.0):
            slit(k, L_, 0.0, z, h=3.4)
        band(k, "stone_light", tb, 20.4, h=0.6, out=0.35)
        L_.box(k("coal"), (3.4, 0.4, 6.2), (0.0, -0.2, 24.0))
        window(k, L_, 0.0, 21.4, 3.4, 6.4, frame="stone_light", sill="stone_light", bars=None, glass="coal",
               drapes=False, arch=True, keystone="stone_light")
        for zz in (22.0, 23.6, 25.2):
            L_.box(k("timber"), (3.4, 0.2, 0.5), (0.0, 0.35, zz), r=(-30, 0, 0))
    door(k, Ft["front"][0], 0.0, 0.6, 3.2, 6.8, frame="stone_light", arch=True, studs=True)
    zc = cornice(k, "stone_light", tb, zt, layers=((0.3, 0.4), (0.6, 0.4)))
    bell(k, Loc(), ((tx0 + tx1) / 2, (ty0 + ty1) / 2, 22.0), r=1.5)
    for s in (-1, 1):
        for q in (-1, 1):
            k("stone_light").lathe([(0.0, 0.0), (0.45, 0.0), (0.45, 1.4), (0.0, 2.6)],
                                   ((tx0 + tx1) / 2 + s * 3.7, (ty0 + ty1) / 2 + q * 3.7, zc), segments=6)
    sp = k("slate")
    tcx, tcy = (tx0 + tx1) / 2, (ty0 + ty1) / 2
    hgt = 17.0
    n = 13
    prof = [(0.0, 0.0), (4.4, 0.0)]
    for j in range(n):
        t0, t1 = j / n, (j + 1) / n
        prof += [(4.4 * (1 - t0) + 0.22, hgt * t0 + 0.05), (4.4 * (1 - t1), hgt * t1)]
    sp.lathe(prof, (tcx, tcy, zc), segments=8)
    k("gold").lathe([(0.0, 0.0), (0.35, 0.0), (0.22, 0.6), (0.45, 1.0), (0.2, 1.5), (0.12, 3.2), (0.0, 3.6)],
                    (tcx, tcy, zc + hgt - 0.4), segments=8)
    k("gold").torus(0.9, 0.12, (tcx, tcy, zc + hgt + 2.4), r=(90, 0, 0), segments=16, sides=4)
    k.col((8.0, 8.0, hgt * 0.5), (tcx, tcy, zc + hgt * 0.25))
    for x in (cx - 6.5, cx + 6.5):
        Sp = Loc((x, ny1 + 2.2, 0), 0)
        Sp.box(k("stone_light"), (2.6, 2.6, 1.8), (0, 0, 0.9), bevel=0.1)
        foliage(k, Sp, -0.9, 0.9, 0.0, 1.8, seed=int(x * 3), fl="flowers2")
        k.col((2.6, 2.6, 1.8), (x, ny1 + 2.2, 0.9))
    return k.m


def town_hall():
    """The town hall: an arcaded stone loggia to walk under, a grand plastered council storey with a balcony and
    banners, a hipped slate roof and a clock tower with a bell lantern and spire."""
    k = Kit("TownHall", "Civic", plaster=(240, 226, 194), stone=(182, 174, 162), stone_light=(222, 214, 198),
            banner=(46, 72, 140), slate=(66, 74, 94), door=(84, 54, 36))
    x0, x1, y0, y1 = -16.0, 16.0, -11.0, 11.0
    yr = 5.4
    zg, z1, z2 = 0.6, 12.4, 23.4
    plinth(k, x0, x1, y0, y1)
    stone = dict(frame="stone_light", sill="stone_light", bars="paint")
    sw = [(-4.0, 3.0, 6.0, 2.6), (2.0, 3.0, 6.0, 2.6)]
    Fb = storey(k, (x0, x1, y0, yr), zg, z1, wall="stone", wins={
        "back": [(-11.0, 3.0, 6.0, 2.6), (-4.0, 3.0, 6.0, 2.6), (4.0, 3.0, 6.0, 2.6), (11.0, 3.0, 6.0, 2.6)],
        "left": sw, "right": sw}, win=dict(stone, arch=True, keystone="stone_light"), sides=("back", "left", "right"))
    Lr_ = Fb["front"][0]
    door(k, Lr_, 0.0, zg, 5.6, 9.0, frame="stone_light", arch=True, double=True, studs=True)
    for u in (-12.3, -6.15, 6.15, 12.3):
        window(k, Lr_, u, zg + 2.6, 3.0, 5.6, **dict(stone, arch=True, keystone="stone_light"))
    for x in (x0, x1):
        k("stone").box((1.4, y1 - yr, z1 - zg), (x + (0.7 if x < 0 else -0.7), (y1 + yr) / 2, (z1 + zg) / 2),
                       bevel=0.1, segments=1)
        k.col((1.4, y1 - yr, z1), (x + (0.7 if x < 0 else -0.7), (y1 + yr) / 2, z1 / 2))
    L = Loc((0, y1, 0), 0)
    arcade(k, L, x0, x1, 5, 6.6, z1, 1.4, pier=1.3)
    for x in spread(8, 15.0):
        k("timber").box((0.5, y1 - yr - 1.4, 0.6), (x, (y1 - 1.4 + yr) / 2, z1 - 0.35))
    k("stone_dark").box((x1 - x0 - 2.8, y1 - yr, 0.3), (0, (y1 + yr) / 2, zg - 0.15))
    band(k, "stone_light", (x0, x1, y0, y1), z1 + 0.25, h=0.7, out=0.4)
    uw = [(-13.0, 3.0, 7.0, 2.2), (-8.6, 3.0, 7.0, 2.2), (-4.3, 3.0, 7.0, 2.2), (0.0, 3.4, 7.6, 1.2),
          (4.3, 3.0, 7.0, 2.2), (8.6, 3.0, 7.0, 2.2), (13.0, 3.0, 7.0, 2.2)]
    F2 = storey(k, (x0, x1, y0, y1), z1, z2, wins={"front": uw, "back": uw, "left": sw, "right": sw}, win=stone)
    Lf2 = F2["front"][0]
    for u, w, h, zs in uw:
        if u:
            pediment(k, Lf2, u, z1 + zs + h + 0.55, w + 1.2)
    all_quoins(k, (x0, x1, y0, y1), z1 + 0.6, z2)
    Lf2.box(k("stone_light"), (6.4, 2.6, 0.6), (0.0, 1.3, z1 + 1.0), bevel=0.06)
    k("stone_light").loft([[Lf2.p(-2.4, 0, z1 - 1.6), Lf2.p(2.4, 0, z1 - 1.6), Lf2.p(2.4, 0.6, z1 - 1.6),
                            Lf2.p(-2.4, 0.6, z1 - 1.6)],
                           [Lf2.p(-3.2, 0, z1 + 0.7), Lf2.p(3.2, 0, z1 + 0.7), Lf2.p(3.2, 2.6, z1 + 0.7),
                            Lf2.p(-3.2, 2.6, z1 + 0.7)]])
    baluster_rail(k, Lf2, -3.0, 3.0, 2.3, z1 + 1.3, h=2.8)
    for s in (-1, 1):
        Ls = Lf2.sub((s * 3.0, 0, 0), 90)
        baluster_rail(k, Ls, 0.4, 2.3, 0.0, z1 + 1.3, h=2.8)
    k.col((6.4, 2.6, 4.0), (0.0, y1 + 1.3, z1 + 2.6))
    for u in (-2.15, 2.15, -10.8, 10.8):
        banner(k, Lf2, (u, 0.0, z2 - 0.5), 1.3, 7.2)
    zc = cornice(k, "stone_light", (x0, x1, y0, y1), z2, layers=((0.3, 0.4), (0.6, 0.3), (0.95, 0.45)))
    hip_roof(k, 0.0, 0.0, 16.0, 11.0, zc, 7.4, over=1.2, style="slate")
    for x in (-11.0, 11.0):
        chimney(k, x, -3.0, zc + 1.0, zc + 9.0, w=2.6, d=2.6)
    # the clock tower on the ridge
    tcx, tcy, th = 0.0, -0.6, 4.2
    zt0, zt = zc + 2.0, zc + 15.0
    tb = (tcx - th, tcx + th, tcy - th, tcy + th)
    courses(k, "stone_light", tb, zt0, zt, course=1.4)
    Ft = faces(*tb)
    all_quoins(k, tb, zt0 + 4.0, zt, key="stone", long=1.8, short=1.1)
    band(k, "stone", tb, zt - 0.2, h=0.6, out=0.35)
    for side in ("front", "back", "left", "right"):
        L_, half = Ft[side]
        clock(k, L_, 0.0, zt - 4.4, 2.6, out=0.05)
        L_.box(k("stone"), (6.0, 0.35, 0.5), (0.0, 0.17, zt - 7.6), bevel=0.04)
        slit(k, L_, 0.0, zt0 + 4.6, h=2.6, frame="stone")
    k.col((2 * th, 2 * th, zt - zc), (tcx, tcy, (zt + zc) / 2))
    zb = zt + 0.3
    k("stone").box((2 * th + 0.8, 2 * th + 0.8, 0.6), (tcx, tcy, zt + 0.0), bevel=0.06, segments=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            k("stone_light").box((1.3, 1.3, 5.6), (tcx + sx * (th - 0.55), tcy + sy * (th - 0.55), zb + 2.8),
                                 bevel=0.08, segments=1)
    for side in ("front", "back", "left", "right"):
        L_, half = Ft[side]
        arch_ring(k("stone_light"), L_, 0.0, zb + 3.2, 2.05, 2.85, -0.5, 0.5, n=7)
        L_.box(k("stone_light"), (8.4, 1.0, 1.2), (0.0, -0.5, zb + 5.9), bevel=0.05)
    bell(k, Loc(), (tcx, tcy, zb + 1.6), r=1.6)
    hip_roof(k, tcx, tcy, th + 0.5, th + 0.5, zb + 6.4, 8.0, over=0.6, style="slate", collide=False)
    k("gold").lathe([(0.0, 0.0), (0.3, 0.0), (0.2, 0.6), (0.4, 1.0), (0.12, 1.4), (0.1, 3.8), (0.0, 4.0)],
                    (tcx, tcy, zb + 14.2), segments=8)
    k("gold").plate([(0.0, 0.0), (1.8, 0.3), (2.2, 0.0), (1.8, -0.3)], 0.08, at=(tcx, tcy, zb + 17.4))
    k("gold").plate([(0.0, 0.0), (-1.2, 0.5), (-1.0, 0.0), (-1.2, -0.5)], 0.08, at=(tcx, tcy, zb + 17.4))
    return k.m


def goods_bread(k, L, u0, u1, z, y):
    """Loaves, baguettes and pretzels in a baker's window."""
    n = max(2, round((u1 - u0) / 1.3))
    for i in range(n):
        x = lerp(u0, u1, (i + 0.5) / n)
        L.box(k("wood"), (1.1, 0.6, 0.2), (x, y, z + 0.1))
        if i % 3 == 0:
            L.ball(k("goods"), (0.5, 0.35, 0.3), (x, y, z + 0.45), seg=10, rings=6)
            L.ball(k("goods"), (0.42, 0.32, 0.26), (x + 0.1, y, z + 0.9), seg=10, rings=6)
        elif i % 3 == 1:
            for dx in (-0.25, 0.0, 0.25):
                L.cyl(k("goods"), 0.13, 0.13, (x + dx, y, z + 0.25), (x + dx * 1.6, y - 0.1, z + 1.5), seg=6)
        else:
            L.torus(k("goods"), 0.35, 0.11, (x, y, z + 0.6), r=(90, 0, 0), seg=10, sides=5)


def emblem_pretzel(k, B):
    for s in (-1, 1):
        B.torus(k("emblem"), 0.36, 0.11, (s * 0.3, 0, 0.05), r=(90, 0, 0), seg=12, sides=5)
    B.torus(k("emblem"), 0.62, 0.12, (0, 0, -0.1), r=(90, 0, 0), seg=14, sides=5)


def bakery():
    """The bakery: a low, warm butter-coloured shop under a steep clay roof with dormers, a bread stall under its
    awning and a big domed bread oven built onto its side."""
    k = Kit("Bakery", "Shop", plaster=(246, 226, 178), awning_a=(156, 96, 52), sign=(122, 72, 42),
            shutter=(128, 84, 52), goods=(214, 156, 84), flowers=(240, 140, 60))
    x0, x1, y0, y1 = -6.5, 13.5, -8.0, 8.0
    z1, z2 = 10.6, 14.0
    plinth(k, x0, x1, y0, y1)
    sw = [(-3.0, 3.0, 4.4, 3.0), (3.0, 3.0, 4.4, 3.0)]
    F = storey(k, (x0, x1, y0, y1), 0.6, z1, frame="diag", wins={"back": [(-5.0, 3.0, 4.4, 3.0), (5.0, 3.0, 4.4, 3.0)],
                                                                "right": sw, "left": [(3.6, 2.6, 4.0, 3.2)]},
               win={"sill": "timber"}, sides=("back", "left", "right"))
    L = F["front"][0]
    shopfront(k, L, 0.0, 19.4, -6.95, h=9.4, stall=2.4, goods=goods_bread, paint="shutter")
    awning(k, L, 2.4, 8.5, 12.6, depth=3.6, drop=1.5)
    hanging_sign(k, L, 9.4, 10.4, emblem_pretzel, length=3.0)
    St = L.sub((2.4, 2.2, 0), 0)
    table(k, St, 8.0, 1.8, h=2.6)
    St.col(k, (8.0, 1.8, 2.6), (0, 0, 1.3))
    for x in (-2.8, 0.0, 2.8):
        St.lathe(k("goods2"), [(0.0, 0.0), (0.8, 0.0), (1.1, 0.6), (1.05, 0.7), (0.0, 0.6)], (x, 0, 2.6), seg=10)
        for d in (-0.4, 0.4):
            St.ball(k("goods"), (0.45, 0.3, 0.26), (x + d, 0.0, 3.25), seg=8, rings=5)
    jetty(k, L, x0, x1, z1, 0.8, brackets=(x0 + 0.4, x1 - 0.4))
    up = [(-6.0, 2.6, 2.4, 0.6), (6.0, 2.6, 2.4, 0.6)]
    F2 = storey(k, (x0, x1, y0, y1 + 0.8), z1, z2, frame="studs", wins={"front": up, "back": up},
                win={"sill": "timber", "drapes": True})
    rise = 9.0
    ri = gable_roof(k, (x0 + x1) / 2, 0.4, x1 - x0, y1 + 0.8 - y0, z2, rise, axis="x", style="clay", over_end=1.2,
                    finial=True)
    for side in ("left", "right"):
        Lg, half = F2[side]
        gable_fill(k, "plaster", Lg, half, z2, rise)
        Lg.bar(k("timber"), (0, 0.17, z2), (0, 0.17, z2 + rise - 0.6), 0.6, 0.34)
        window(k, Lg, 0.0, z2 + 1.6, 2.0, 2.8, sill="timber")
    for x in (-1.0, 7.0):
        dormer(k, ri, x - (x0 + x1) / 2, 4.0, 3.6, 4.6, style="clay", win={"drapes": True})
    chimney(k, 9.6, -3.0, z2 - 2.0, z2 + rise + 1.0, w=2.4, d=2.4)
    # the domed bread oven on the left side
    ox, oy, orad = x0 - 4.4, -1.0, 3.6
    ob = (ox - 4.0, x0, oy - 4.2, oy + 4.2)
    plinth(k, *ob, top=2.4)
    k("pots").lathe([(0.0, 0.0), (orad, 0.0)] + [(orad * math.cos(a), orad * math.sin(a) * 0.95) for a in
                                                  arc(0.2, math.pi / 2, 7)], (ox, oy, 2.4), segments=16)
    Lo = Loc((ox, oy + orad - 0.3, 0), 0)
    arch_ring(k("stone_light"), Lo, 0.0, 3.2, 1.1, 1.7, 0.0, 0.7, n=5, key=k("stone_light"))
    Lo.box(k("coal"), (2.2, 0.4, 0.9), (0.0, 0.15, 2.85))
    Lo.plate(k("coal"), [(math.cos(a) * 1.1, 3.2 + math.sin(a) * 1.1) for a in arc(0, math.pi, 8)], 0.4,
             at=(0, 0.15, 0))
    glow = k.light("OvenGlow", (255, 130, 50), rng=12, bright=1.2)
    Lo.ico(glow, (0.9, 0.3, 0.4), (0.0, 0.0, 2.9))
    Lo.box(k("stone_light"), (3.0, 1.2, 0.4), (0.0, 0.5, 2.2), bevel=0.05)
    chimney(k, ox - 1.2, oy - 1.2, 4.5, 9.0, w=1.6, d=1.6, pots=1, col=False)
    k.col((8.0, 8.4, 5.6), (ox, oy, 2.8))
    for row in range(3):
        for i in range(4 - row):
            xx = ox - 2.6 + i * 0.95 + row * 0.47
            k("wood").cylinder(0.42, 0.42, (xx, oy + 4.8, 0.42 + row * 0.75), (xx, oy + 7.4, 0.42 + row * 0.75),
                               segments=8)
    k.col((4.0, 2.6, 2.2), (ox - 1.2, oy + 6.1, 1.1))
    return k.m


def goods_potions(k, L, u0, u1, z, y):
    """Rows of coloured potion bottles and jars in an apothecary's window."""
    cols = [k.add("potion_p", "PotionPurple", (150, 70, 200), "Glass"), k.add("potion_g", "PotionGreen", (80, 200, 110),
                                                                              "Glass"),
            k.add("potion_r", "PotionRed", (220, 60, 80), "Glass")]
    for tier, zz in enumerate((z, z + 1.7)):
        if tier:
            L.box(k("timber"), (u1 - u0, 0.6, 0.15), ((u0 + u1) / 2, y, zz - 0.08))
        n = max(2, round((u1 - u0) / 0.7))
        for i in range(n):
            x = lerp(u0, u1, (i + 0.5) / n)
            pk = k(cols[(i + tier) % 3])
            if (i + tier) % 4 == 3:
                L.lathe(k("pots"), [(0.0, 0.0), (0.28, 0.0), (0.3, 0.6), (0.2, 0.7), (0.0, 0.7)], (x, y, zz), seg=8)
            else:
                L.lathe(pk, [(0.0, 0.0), (0.12, 0.0), (0.3, 0.15), (0.32, 0.45), (0.12, 0.65), (0.08, 1.0),
                             (0.0, 1.0)], (x, y, zz), seg=8)


def emblem_potion(k, B):
    B.ball(k("emblem"), (0.62, 0.36, 0.62), (0, 0, -0.25), seg=12, rings=8)
    B.box(k("emblem"), (0.3, 0.36, 0.6), (0, 0, 0.55))
    B.ball(k(k.add("potion_g", "PotionGreen", (80, 200, 110), "Glass")), (0.45, 0.4, 0.38), (0, 0, -0.32), seg=12,
           rings=6)
    B.box(k("timber"), (0.4, 0.4, 0.22), (0, 0, 0.9))


def apothecary():
    """The apothecary: a narrow, tall green-fronted shop full of coloured bottles, bunches of herbs drying under
    its jetty, and a little corbelled turret with a witch-hat slate roof on its corner."""
    k = Kit("Apothecary", "Shop", plaster=(214, 222, 202), shutter=(46, 88, 66), sign=(70, 44, 98),
            timber=(70, 46, 32), flowers=(170, 110, 220))
    x0, x1, y0, y1 = -8.0, 8.0, -9.0, 9.0
    z1, z2 = 11.0, 21.4
    plinth(k, x0, x1, y0, y1)
    sw = [(-3.0, 2.6, 4.4, 3.0)]
    F = storey(k, (x0, x1, y0, y1), 0.6, z1, frame="studs", wins={"back": sw, "left": sw, "right": sw},
               win={"sill": "timber"}, sides=("back", "left", "right"))
    L = F["front"][0]
    shopfront(k, L, 0.0, 15.4, 4.95, h=9.6, stall=2.0, goods=goods_potions, paint="shutter")
    hanging_sign(k, L, -7.6, 10.4, emblem_potion, length=3.0, bw=2.4, bh=2.2)
    jetty(k, L, x0, x1, z1, 1.4, brackets=(x0 + 0.4, x1 - 0.4))
    for i, u in enumerate(spread(6, 6.6)):
        hb = L.sub((u, 1.1, z1 - 0.9), 0)
        hb.cyl(k("cloth"), 0.04, 0.04, (0, 0, 0), (0, 0, 0.9), seg=4)
        k("leaves" if i % 2 else "hay").cylinder(0.42, 0.08, hb.p(0, 0, -1.4), hb.p(0, 0, 0.1), segments=6)
        k("flowers").ico(0.18, hb.p(0, 0, -1.45))
    up = [(-3.4, 2.8, 4.8, 2.4), (3.4, 2.8, 4.8, 2.4)]
    F2 = storey(k, (x0, x1, y0, y1 + 1.4), z1, z2, frame="lozenge", wins={"front": up, "back": up,
                                                                        "left": [(0.0, 2.6, 4.4, 2.4)],
                                                                        "right": [(0.0, 2.6, 4.4, 2.4)]},
                win={"sill": "timber", "wbox": True})
    rise = 12.0
    gable_roof(k, 0.0, (y0 + y1 + 1.4) / 2, y1 + 1.4 - y0, 16.0, z2, rise, axis="y", style="slate", over_end=1.0,
               finial=True)
    for side in ("front", "back"):
        Lg, half = F2[side]
        gable_fill(k, "plaster", Lg, half, z2, rise)
        Lg.bar(k("timber"), (0, 0.17, z2), (0, 0.17, z2 + rise - 0.6), 0.6, 0.34)
        Lg.bar(k("timber"), (-6.0, 0.16, z2 + 2.6), (6.0, 0.16, z2 + 2.6), 0.5, 0.32)
        for s in (-1, 1):
            Lg.bar(k("timber"), (s * 0.3, 0.14, z2 + 7.0), (s * 4.0, 0.14, z2 + 3.0), 0.4, 0.28)
        window(k, Lg, 0.0, z2 + 3.4, 1.8, 2.6, sill="timber", lattice=True, bars=None)
    chimney(k, -3.6, -5.0, z2 - 2.0, z2 + rise + 0.8, w=2.2, d=2.2)
    # the corner turret, corbelled out from the jettied storey
    tx, ty, tr = x1, y1 + 1.4, 2.5
    k("timber").cylinder(0.6, tr + 0.2, (tx, ty, z1 - 2.6), (tx, ty, z1 + 0.6), segments=12)
    k("plaster").cylinder(tr, tr, (tx, ty, z1 + 0.6), (tx, ty, z2 + 4.0), segments=14)
    for zz in (z1 + 0.6, z2 - 0.2, z2 + 4.0):
        k("timber").cylinder(tr + 0.15, tr + 0.15, (tx, ty, zz - 0.3), (tx, ty, zz + 0.3), segments=14)
    for a, zz in ((45, z1 + 2.4), (90, z1 + 2.4), (45, z2 + 0.6)):
        th = math.radians(a)
        Lt = Loc((tx + math.cos(th) * (tr - 0.05), ty + math.sin(th) * (tr - 0.05), 0), a - 90)
        window(k, Lt, 0.0, zz, 1.3, 3.0, frame="timber", sill="timber", lattice=True, bars=None)
    cone_roof(k, tx, ty, tr, z2 + 4.3, 9.5, over=0.7, style="slate", seg=14)
    k("brass").torus(0.5, 0.06, (tx, ty, z2 + 4.3 + 9.5 + 2.2), r=(90, 0, 0), segments=12, sides=4)
    return k.m


def goods_cloth(k, L, u0, u1, z, y):
    """Bolts of cloth standing on end and a dress on a mannequin, in a tailor's window."""
    cols = ["curtain", "banner", k.add("cloth_p", "ClothPurple", (130, 70, 150), "Fabric"), "awning_b"]
    c = (u0 + u1) / 2
    for i, x in enumerate(spread(max(2, round((u1 - u0) / 0.9)), (u1 - u0) / 2)):
        if abs(x) < 1.3:
            continue
        L.box(k(cols[i % 4]), (0.6, 0.6, 2.0 + 0.5 * (i % 2)), (c + x, y, z + 1.0 + 0.25 * (i % 2)), bevel=0.15, seg=2)
    L.cyl(k("timber"), 0.5, 0.5, (c, y, z), (c, y, z + 0.15), seg=8)
    L.cyl(k("timber"), 0.06, 0.06, (c, y, z), (c, y, z + 1.4), seg=4)
    L.lathe(k(cols[2]), [(0.0, 1.0), (1.0, 1.0), (0.8, 1.6), (0.5, 2.6), (0.42, 3.0), (0.55, 3.5), (0.35, 3.9),
                         (0.12, 4.0), (0.0, 4.0)], (c, y, z), seg=10)
    L.ball(k("timber"), 0.14, (c, y, z + 4.15), seg=6, rings=4)


def emblem_scissors(k, B):
    for s in (-1, 1):
        B.bar(k("emblem"), (s * 0.35, 0, -0.35), (-s * 0.25, 0, 0.85), 0.16, 0.34)
        B.torus(k("emblem"), 0.22, 0.07, (s * 0.38, 0, -0.55), r=(90, 0, 0), seg=10, sides=4)


def tailor():
    """The tailor's: a stone ground floor with a cream shop front, a purple awning and a dress in the window; a
    close-studded, pale-blue storey jettied out on three sides under a hipped slate roof."""
    k = Kit("Tailor", "Shop", plaster=(212, 224, 236), awning_a=(118, 62, 140), sign=(96, 50, 120),
            shutter=(96, 60, 122), flowers=(240, 120, 170))
    x0, x1, y0, y1 = -10.0, 10.0, -8.0, 8.0
    z1, z2 = 11.0, 21.4
    plinth(k, x0, x1, y0, y1)
    sw = [(-3.0, 3.0, 4.4, 3.0), (3.0, 3.0, 4.4, 3.0)]
    st = dict(frame="stone_light", sill="stone_light", bars="paint", shutters="louvre")
    F = storey(k, (x0, x1, y0, y1), 0.6, z1, wall="stone", wins={"back": sw, "left": [(-3.0, 3.0, 4.4, 3.0)],
                                                                 "right": [(-3.0, 3.0, 4.4, 3.0)]}, win=st,
               sides=("back", "left", "right"))
    all_quoins(k, (x0, x1, y0, y1), 0.6, z1)
    L = F["front"][0]
    shopfront(k, L, 0.0, 19.4, 0.0, h=9.6, stall=2.2, goods=goods_cloth, paint="paint")
    for s in (-1, 1):
        awning(k, L, s * 5.35, 8.8, 7.6, depth=3.0, drop=1.3)
    hanging_sign(k, L, -9.3, 10.5, emblem_scissors)
    out = 0.9
    jetty(k, L, x0, x1, z1, out, brackets=(x0 + 0.4, x1 - 0.4))
    for side in ("left", "right"):
        jetty(k, F[side][0], -y1 + 0.4, y1 - 0.4, z1, out)
    up = [(-6.0, 2.8, 4.8, 2.4), (0.0, 2.8, 4.8, 2.4), (6.0, 2.8, 4.8, 2.4)]
    ub = (x0 - out, x1 + out, y0, y1 + out)
    F2 = storey(k, ub, z1, z2, frame="studs", wins={"front": up, "back": up, "left": [(0.0, 2.8, 4.8, 2.4)],
                                                   "right": [(0.0, 2.8, 4.8, 2.4)]},
                win={"sill": "timber", "wbox": True})
    hip_roof(k, 0.0, out / 2, (ub[1] - ub[0]) / 2, (ub[3] - ub[2]) / 2, z2, 8.4, over=1.3, style="slate")
    roof_dormer(k, F2["front"][0].sub((0, -1.4, 0), 0), 0.0, z2 + 0.4, 4.0, 4.0, 8.0, style="slate",
                wall="plaster")
    chimney(k, -5.6, -3.0, z2 - 1.0, z2 + 9.4, w=2.4, d=2.4)
    return k.m


def warehouse():
    """The warehouse: a big, deep timber-clad store on a stone base under a front slate gable, with great cargo
    doors, a hoist over the loft door, and crates, barrels and sacks waiting outside."""
    k = Kit("Warehouse", "Civic", stone=(150, 146, 140), wood=(150, 106, 66), door=(96, 62, 40))
    x0, x1, y0, y1 = -12.0, 12.0, -14.0, 14.0
    zb, zt = 4.4, 18.0
    plinth(k, x0, x1, y0, y1)
    storey(k, (x0, x1, y0, y1), 0.6, zb, wall="stone", wins={})
    body(k, "timber", (x0, x1, y0, y1), zb, zt, bevel=0.1)
    k.col((x1 - x0, y1 - y0, zt - zb), (0, 0, (zt + zb) / 2))
    F = faces(x0, x1, y0, y1)
    for side, (L_, half) in F.items():
        boards(k, L_, -half, half, zb, zt - 0.6)
        L_.box(k("timber"), (2 * half + 0.2, 0.5, 0.7), (0, 0.25, zb + 0.2), bevel=0.05)
        L_.box(k("timber"), (2 * half + 0.2, 0.5, 0.7), (0, 0.25, zt - 0.4), bevel=0.05)
        L_.box(k("timber"), (2 * half + 0.2, 0.45, 0.5), (0, 0.24, 11.6), bevel=0.05)
        for u in (-half + 0.3, half - 0.3):
            L_.box(k("timber"), (0.6, 0.55, zt - zb), (u, 0.27, (zb + zt) / 2), bevel=0.05)
        if side in ("left", "right"):
            for u in spread(4, half, 1.0):
                window(k, L_, u, 7.0, 2.4, 2.8, frame="timber", sill="timber", shutters="board", drapes=False,
                       bars=None, out=0.22)
    L = F["front"][0]
    # cargo doors, X-braced
    dw, dh = 9.0, 10.0
    for s in (-1, 1):
        lp = L.sub((s * dw / 4, 0.0, 0), 0)
        door_leaf(k("door"), lp, 0.0, 0.6, dw / 2 - 0.1, dh, False, 0.25)
        lp.bar(k("timber"), (-dw / 4 + 0.3, 0.6, 1.2), (dw / 4 - 0.3, 0.6, dh - 0.2), 0.45, 0.2)
        lp.bar(k("timber"), (dw / 4 - 0.3, 0.6, 1.2), (-dw / 4 + 0.3, 0.6, dh - 0.2), 0.45, 0.2)
        for z in (2.0, dh - 1.0):
            lp.box(k("iron"), (dw / 2 - 0.6, 0.12, 0.35), (0.0, 0.62, z))
    for s in (-1, 1):
        L.box(k("timber"), (0.8, 0.8, dh + 0.8), (s * (dw / 2 + 0.4), 0.4, 0.6 + (dh + 0.8) / 2), bevel=0.06)
    L.box(k("timber"), (dw + 2.4, 0.9, 1.0), (0.0, 0.45, dh + 1.3), bevel=0.06)
    L.box(k("sign"), (7.0, 0.3, 1.6), (0.0, 1.0, dh + 2.9), bevel=0.06)
    for x in (-2.4, 0.0, 2.4):
        L.box(k("emblem"), (0.9, 0.36, 0.9), (x, 1.05, dh + 2.9), r=(0, 45, 0))
    k("stone_light").box((dw + 3.0, 2.6, 1.2), (0.0, y1 + 1.3, 0.0), bevel=0.08, segments=1)
    # the loft door and hoist in the front gable
    rise = 9.5
    gable_roof(k, 0.0, 0.0, y1 - y0, x1 - x0, zt, rise, axis="y", style="slate", over_end=1.2, barge="timber")
    for side in ("front", "back"):
        Lg, half = F[side]
        gable_fill(k, "timber", Lg, half, zt, rise)
        boards(k, Lg, -half + 0.6, half - 0.6, zt - 0.6, 0, top=lambda u, half=half: zt + rise * (1 - abs(u) / half) - 0.5)
        oculus(k, Lg, 0.0, zt + 5.6, 1.0, frame="timber", out=0.22)
    door(k, L, 0.0, 12.0, 3.8, 5.4, frame="timber", step=None, out=0.22)
    hoist(k, L, 0.0, zt + 2.6, reach=4.0, drop=4.6)
    # goods waiting outside
    W = Loc()
    for i, (x, y, z, s, yaw) in enumerate(((-8.6, y1 + 1.6, 1.0, 2.0, 8), (-8.6, y1 + 1.6, 3.0, 2.0, -6),
                                           (-6.2, y1 + 2.4, 0.9, 1.8, 20), (8.0, y1 + 1.8, 1.1, 2.2, -10))):
        crate(k, W, (x, y, z), s, yaw=yaw)
    k.col((5.0, 3.6, 4.0), (-7.6, y1 + 2.0, 2.0))
    for x, y in ((10.2, y1 + 1.6), (10.6, y1 + 3.8), (8.2, y1 + 4.4)):
        barrel(k, W, (x, y, 0.0), r=1.0, h=2.6)
    k.col((4.4, 4.4, 2.6), (9.4, y1 + 3.0, 1.3))
    for x, y in ((-10.6, y1 + 1.8), (-10.4, y1 + 3.2), (-9.2, y1 + 4.0)):
        sack(k, W, (x, y, 0.0), 1.1)
    return k.m


def emblem_horseshoe(k, B):
    pts = [(math.cos(a) * 0.62, math.sin(a) * 0.62 - 0.1) for a in arc(-0.6, math.pi + 0.6, 10)]
    for p0, p1 in zip(pts, pts[1:]):
        B.bar(k("emblem"), (p0[0], 0, p0[1]), (p1[0], 0, p1[1]), 0.26, 0.34)


def town_stable():
    """The town stable: a long low block of stone and boards with red stall doors, a hay loft in a cross gable,
    a cupola with a horse weathervane, a water trough, hay bales and a hitching rail."""
    k = Kit("TownStable", "Farm", door=(150, 62, 48), stone=(156, 150, 142), wood=(156, 112, 70))
    x0, x1, y0, y1 = -14.0, 14.0, -8.0, 8.0
    zs, zt = 4.0, 10.0
    plinth(k, x0, x1, y0, y1)
    storey(k, (x0, x1, y0, y1), 0.6, zs, wall="stone", wins={})
    body(k, "timber", (x0, x1, y0, y1), zs, zt, bevel=0.1)
    k.col((x1 - x0, y1 - y0, zt - zs), (0, 0, (zt + zs) / 2))
    F = faces(x0, x1, y0, y1)
    for side, (L_, half) in F.items():
        boards(k, L_, -half, half, zs, zt - 0.5, w=1.0)
        L_.box(k("timber"), (2 * half + 0.2, 0.45, 0.6), (0, 0.22, zs + 0.1), bevel=0.05)
        L_.box(k("timber"), (2 * half + 0.2, 0.45, 0.6), (0, 0.22, zt - 0.3), bevel=0.05)
    L = F["front"][0]
    pp = k("paint")
    for u in (-10.5, -3.5, 3.5, 10.5):
        dw, dh = 4.0, 7.4
        for s in (-1, 1):
            L.box(pp, (0.4, 0.55, dh + 0.4), (u + s * (dw / 2 + 0.2), 0.27, 0.6 + (dh + 0.4) / 2))
        L.box(pp, (dw + 1.2, 0.6, 0.5), (u, 0.3, 0.6 + dh + 0.4))
        door_leaf(k("door"), L, u, 0.6, dw, dh / 2 - 0.05, False, 0.25)
        door_leaf(k("door"), L, u, 0.6 + dh / 2 + 0.05, dw, dh / 2 - 0.05, False, 0.25)
        for zb in (0.6, 0.6 + dh / 2 + 0.05):
            h2 = dh / 2 - 0.05
            for s in (-1, 1):
                L.box(pp, (0.3, 0.2, h2), (u + s * (dw / 2 - 0.15), 0.56, zb + h2 / 2))
            L.box(pp, (dw, 0.2, 0.3), (u, 0.56, zb + 0.15))
            L.box(pp, (dw, 0.2, 0.3), (u, 0.56, zb + h2 - 0.15))
            L.bar(pp, (u - dw / 2 + 0.3, 0.58, zb + 0.3), (u + dw / 2 - 0.3, 0.58, zb + h2 - 0.3), 0.26, 0.16)
            L.bar(pp, (u + dw / 2 - 0.3, 0.58, zb + 0.3), (u - dw / 2 + 0.3, 0.58, zb + h2 - 0.3), 0.26, 0.16)
        L.box(k("iron"), (0.5, 0.14, 0.14), (u + 1.2, 0.7, 0.6 + dh / 2 + 0.3))
        L.torus(k("iron"), 0.2, 0.05, (u + 1.4, 0.7, 6.0), r=(90, 0, 0), seg=8, sides=3)
    window(k, F["back"][0], 0.0, 5.0, 2.4, 2.6, frame="timber", sill="timber", shutters="board", drapes=False,
           bars=None, out=0.22)
    for side in ("left",):
        Ls, half = F[side]
        for s in (-1, 1):
            lp = Ls.sub((s * 2.4, 0, 0), 0)
            door_leaf(k("door"), lp, 0.0, 0.6, 4.6, 8.0, False, 0.25)
            lp.bar(pp, (-2.0, 0.55, 1.0), (2.0, 0.55, 8.2), 0.3, 0.16)
        Ls.box(pp, (10.0, 0.6, 0.5), (0.0, 0.3, 8.9))
    rise = 7.4
    ri = gable_roof(k, 0.0, 0.0, x1 - x0, y1 - y0, zt, rise, axis="x", style="clay", over_end=1.2, finial=False)
    for side in ("left", "right"):
        Lg, half = F[side]
        gable_fill(k, "timber", Lg, half, zt, rise)
        boards(k, Lg, -half + 0.5, half - 0.5, zt - 0.5, 0, w=1.0,
               top=lambda u, half=half: zt + rise * (1 - abs(u) / half) - 0.4)
    # hay loft: a cross gable over the middle with its door open on the hay
    crise = 5.6
    yb = ri["half"] * (rise - crise) / rise
    gable_roof(k, 0.0, (yb + y1) / 2, y1 - yb, 8.0, zt, crise, axis="y", style="clay", over_end=1.0, collide=False)
    Lc = Loc((0, y1, 0), 0)
    gable_fill(k, "timber", Lc, 4.0, zt, crise)
    boards(k, Lc, -3.6, 3.6, zt - 0.5, 0, w=1.0, top=lambda u: zt + crise * (1 - abs(u) / 4.0) - 0.4)
    Lc.box(k("timber"), (3.6, 0.4, 3.6), (0.0, 0.3, zt + 1.6))
    Lc.box(k("hay"), (3.0, 0.4, 3.0), (0.0, 0.42, zt + 1.4))
    rng = random.Random(5)
    for i in range(7):
        Lc.ico(k("hay"), (0.45, 0.4, 0.3), (rng.uniform(-1.2, 1.2), 0.75, zt + 0.15 + rng.uniform(0, 0.4)))
    for s in (-1, 1):
        Lc.sub((s * 1.8, 0.2, 0), s * -100).box(k("door"), (1.8, 0.24, 3.4), (s * 0.9, 0.0, zt + 1.6), bevel=0.04)
    hoist(k, Lc, 0.0, zt + crise - 0.6, reach=2.6, drop=3.4)
    # cupola and weathervane
    cz = zt + rise
    k("paint").box((2.4, 2.4, 2.4), (0, 0, cz + 0.6), bevel=0.06, segments=1)
    for s in (-1, 1):
        for zz in (cz + 0.3, cz + 0.9, cz + 1.5):
            k("timber").box((1.8, 0.2, 0.4), (0, s * 1.25, zz), r=(s * 30, 0, 0))
            k("timber").box((0.2, 1.8, 0.4), (s * 1.25, 0, zz), r=(0, s * -30, 0))
    hip_roof(k, 0.0, 0.0, 1.5, 1.5, cz + 1.8, 1.8, over=0.4, style="clay", collide=False)
    k("iron").cylinder(0.06, 0.06, (0, 0, cz + 3.4), (0, 0, cz + 6.0), segments=4)
    k("iron").plate([(-1.0, 0.0), (-0.6, 0.3), (0.2, 0.3), (0.6, 0.8), (0.9, 0.7), (0.7, 0.1), (1.0, -0.4),
                     (0.6, -0.4), (0.4, -0.05), (-0.4, -0.05), (-0.6, -0.4), (-0.9, -0.4)], 0.08,
                    at=(0, 0, cz + 5.0))
    k("iron").box((1.8, 0.08, 0.08), (0, 0, cz + 4.2))
    k("iron").box((0.08, 1.8, 0.08), (0, 0, cz + 4.2))
    # yard: trough, hay bales, hitching rail, a cart wheel
    W = Loc((0, y1, 0), 0)
    tr = W.sub((-7.0, 3.2, 0), 0)
    tr.box(k("wood"), (4.6, 1.6, 1.6), (0, 0, 0.8), bevel=0.06)
    tr.box(k("water"), (4.0, 1.1, 0.2), (0, 0, 1.5))
    tr.col(k, (4.6, 1.6, 1.6), (0, 0, 0.8))
    for x, y, z, yaw in ((9.0, 3.0, 0.0, 10), (11.2, 2.8, 0.0, -5), (10.1, 3.0, 1.4, 3)):
        Sb = W.sub((x, y, z), yaw)
        Sb.box(k("hay"), (2.2, 1.4, 1.4), (0, 0, 0.7), bevel=0.15, seg=2)
        for xx in (-0.5, 0.5):
            Sb.box(k("cloth"), (0.12, 1.45, 1.45), (xx, 0, 0.7))
    k.col((4.0, 2.0, 2.8), (10.1, y1 + 3.0, 1.4))
    for x in (-1.6, 1.6):
        W.box(k("timber"), (0.5, 0.5, 4.2), (x, 4.6, 2.1), bevel=0.05)
    W.box(k("timber"), (4.2, 0.4, 0.4), (0.0, 4.6, 3.6), bevel=0.04)
    k.col((4.2, 0.6, 4.2), (0.0, y1 + 4.6, 2.1))
    wl = W.sub((13.6, 0.8, 0), 0)
    wl.torus(k("wood"), 1.6, 0.16, (0, 0, 1.7), r=(80, 0, 0), seg=16, sides=5)
    for a in range(6):
        t = math.pi * a / 6
        wl.bar(k("wood"), (math.cos(t) * 1.5, 0.0, 1.7 + math.sin(t) * 1.5),
               (-math.cos(t) * 1.5, 0.0, 1.7 - math.sin(t) * 1.5), 0.14, 0.14)
    wl.cyl(k("timber"), 0.35, 0.35, (0, -0.3, 1.7), (0, 0.3, 1.7), seg=8)
    hanging_sign(k, F["front"][0], -13.4, 9.0, emblem_horseshoe, length=2.8, bw=2.2, bh=1.9)
    return k.m


def emblem_shield(k, B):
    B.plate(k("emblem"), [(-0.7, 0.7), (0.7, 0.7), (0.7, -0.05), (0.0, -0.8), (-0.7, -0.05)], 0.34)
    B.plate(k("banner"), [(-0.45, 0.5), (0.45, 0.5), (0.45, 0.0), (0.0, -0.5), (-0.45, 0.0)], 0.4)


def guard_house():
    """The guard house: a squat, dark stone keep with battlements, a corner bartizan with a slate cone, a stair
    tower behind, arrow slits, a studded door under the town's shield, banners and a rack of spears."""
    k = Kit("GuardHouse", "Civic", stone=(132, 128, 128), stone_light=(172, 166, 158), stone_dark=(96, 92, 94),
            banner=(46, 72, 140), door=(84, 54, 36), slate=(64, 70, 86))
    x0, x1, y0, y1 = -10.0, 10.0, -9.0, 9.0
    zt = 18.0
    box = (x0, x1, y0, y1)
    plinth(k, *box)
    F = storey(k, box, 0.6, zt, wall="stone", wins={})
    all_quoins(k, box, 0.6, zt, key="stone_light", long=2.2, short=1.4)
    band(k, "stone_light", box, 9.6, h=0.5, out=0.3)
    for side, (L_, half) in F.items():
        us = (-5.0, 5.0) if side in ("front", "back") else (-4.0, 4.0)
        for u in us:
            slit(k, L_, u, 3.6, h=3.6)
            window(k, L_, u, 12.0, 2.2, 3.4, frame="stone_light", sill="stone_light", bars="iron", drapes=True)
    k("stone_dark").box((x1 - x0 - 0.4, y1 - y0 - 0.4, 0.5), (0, 0, zt - 0.1))
    battlements(k, box, zt, h=3.4)
    L = F["front"][0]
    door(k, L, 0.0, 0.6, 4.4, 8.4, frame="stone_light", arch=True, double=True, studs=True, ft=0.8)
    Lsh = L.sub((0, 0.5, 0), 0)
    Lsh.plate(k("gold"), [(-1.3, 13.0), (1.3, 13.0), (1.3, 11.4), (0.0, 9.9), (-1.3, 11.4)], 0.4)
    Lsh.plate(k("banner"), [(-1.0, 12.75), (1.0, 12.75), (1.0, 11.5), (0.0, 10.3), (-1.0, 11.5)], 0.5)
    for s in (-1, 1):
        banner(k, L, (s * 3.4, 0.0, zt - 1.4), 1.8, 9.4)
        wall_lantern(k, L, s * 3.4, 6.6)
    # spear rack and a bench outside
    R = L.sub((-7.0, 1.8, 0), 0)
    for x in (-1.6, 1.6):
        R.box(k("timber"), (0.4, 0.4, 3.2), (x, 0, 1.6), bevel=0.04)
    R.box(k("timber"), (3.8, 0.4, 0.35), (0, 0, 2.8))
    R.box(k("timber"), (3.8, 0.8, 0.3), (0, 0, 0.5))
    for i, x in enumerate(spread(5, 1.4)):
        R.cyl(k("wood"), 0.08, 0.08, (x, 0.0, 0.6), (x, 0.0, 6.6), seg=5)
        R.cyl(k("steel"), 0.18, 0.0, (x, 0.0, 6.6), (x, 0.0, 7.5), seg=4)
    R.col(k, (3.8, 0.8, 3.2), (0, 0, 1.6))
    bench(k, L.sub((6.6, 1.6, 0), 0), 4.2)
    k.col((4.2, 1.1, 1.9), (6.6, y1 + 1.6, 0.95))
    # the bartizan on the front right corner
    bx, by, br = x1, y1, 2.4
    k("stone_light").cylinder(0.6, br + 0.2, (bx, by, 10.6), (bx, by, 13.4), segments=12)
    k("stone").cylinder(br, br, (bx, by, 13.4), (bx, by, zt + 3.0), segments=12)
    k("stone_light").cylinder(br + 0.2, br + 0.2, (bx, by, zt + 3.0), (bx, by, zt + 3.5), segments=12)
    for a in (0, 45, 90):
        th = math.radians(a)
        slit(k, Loc((bx + math.cos(th) * (br - 0.05), by + math.sin(th) * (br - 0.05), 0), a - 90), 0.0, 15.0, h=2.6)
    cone_roof(k, bx, by, br, zt + 3.5, 6.5, over=0.6, style="slate", seg=12)
    # the stair tower behind
    sb = (-12.4, -5.2, -11.6, -4.4)
    plinth(k, *sb)
    Fs = storey(k, sb, 0.6, zt + 6.0, wall="stone", wins={})
    all_quoins(k, sb, 0.6, zt + 6.0, key="stone_light", long=1.8, short=1.2)
    for side in ("back", "left"):
        L_, half = Fs[side]
        for z in (4.0, 11.0, 18.0):
            slit(k, L_, 0.0, z, h=3.0)
    hip_roof(k, (sb[0] + sb[1]) / 2, (sb[2] + sb[3]) / 2, 3.6, 3.6, zt + 6.0, 6.0, over=0.8, style="slate")
    k("gold").lathe([(0.0, 0.0), (0.25, 0.0), (0.12, 0.8), (0.06, 2.2), (0.0, 2.4)],
                    ((sb[0] + sb[1]) / 2, (sb[2] + sb[3]) / 2, zt + 11.6), segments=6)
    return k.m


def watch_tower():
    """The watch tower: a tall, slightly tapering stone shaft on a battered base, arrow slits all the way up, and
    a timber lookout gallery on corbels under a pyramid slate roof with a flag."""
    k = Kit("WatchTower", "Tower", stone=(152, 146, 140), stone_light=(190, 184, 172), banner=(46, 72, 140),
            slate=(64, 70, 86))
    h0, h1 = 6.0, 5.2   # half widths at the bottom and top of the shaft
    zb, zt = 3.0, 34.0
    k("stone_dark").loft([[V(x * 7.2, y * 7.2, -2.0) for x, y in SQ], [V(x * 7.2, y * 7.2, 0.4) for x, y in SQ],
                          [V(x * h0, y * h0, zb) for x, y in SQ]])
    n = round((zt - zb) / 1.4)
    st = k("stone")
    for i in range(n):
        za, zz = lerp(zb, zt, i / n), lerp(zb, zt, (i + 1) / n)
        hw = lerp(h0, h1, (i + 0.5) / n) + (0.06 if i % 2 else 0.0)
        st.box((2 * hw, 2 * hw, zz - za - GAP), (0, 0, (za + zz) / 2), bevel=0.09, segments=1)
    k.col((2 * h0, 2 * h0, zt + 2.0), (0, 0, zt / 2 - 1.0))
    for zz in (12.4, 23.0):
        hw = lerp(h0, h1, (zz - zb) / (zt - zb))
        band(k, "stone_light", (-hw, hw, -hw, hw), zz, h=0.5, out=0.3)
    for i in range(4):
        L = Loc((0, 0, 0), 90 * i)
        for zz in (7.0, 15.4, 25.0):
            hw = lerp(h0, h1, (zz + 1.6 - zb) / (zt - zb))
            slit(k, L.sub((0, hw, 0), 0), 0.0 if i % 2 else 1.6, zz, h=3.2)
    Lf = Loc((0, h0 - 0.1, 0), 0)
    door(k, Lf, 0.0, zb, 3.6, 7.0, frame="stone_light", arch=True, studs=True, step=None)
    for i in range(4):
        k("stone_light").box((5.0 - i * 0.6, 1.2, 0.6), (0, h0 + 0.6 + (3 - i) * 1.1 - 0.1, (i + 1) * 0.75 - 0.3),
                             bevel=0.05, segments=1)
        k.col((5.0, 1.2, 0.75 * (i + 1)), (0, h0 + 0.6 + (3 - i) * 1.1 - 0.1, 0.75 * (i + 1) / 2))
    # corbels, gallery floor, posts, rail boards and the roof
    tp = k("timber")
    for s in range(4):
        L = Loc((0, 0, 0), 90 * s)
        for u in spread(5, h1 - 0.4):
            L.box(k("stone_light"), (0.7, 1.6, 0.9), (u, h1 + 0.5, zt - 0.5), bevel=0.05)
            L.bar(tp, (u, h1, zt - 3.0), (u, h1 + 1.9, zt + 0.2), 0.4, 0.4, hint=(1, 0, 0))
    g = h1 + 2.0
    tp.box((2 * g, 2 * g, 0.6), (0, 0, zt + 0.5), bevel=0.06, segments=1)
    zr = zt + 6.4
    for sx in (-1, 1):
        for sy in (-1, 1):
            tp.box((0.6, 0.6, zr - zt), (sx * (g - 0.3), sy * (g - 0.3), (zr + zt) / 2), bevel=0.05, segments=1)
    for s in range(4):
        L = Loc((0, 0, 0), 90 * s)
        L.box(tp, (0.5, 0.5, zr - zt), (0, g - 0.3, (zr + zt) / 2), bevel=0.05)
        boards(k, L.sub((0, g - 0.45, 0), 0), -g + 0.6, g - 0.6, zt + 0.8, zt + 3.4, w=0.9)
        L.box(tp, (2 * g, 0.5, 0.4), (0, g - 0.25, zt + 3.5), bevel=0.04)
    k.col((2 * g, 2 * g, 3.8), (0, 0, zt + 1.9))
    hip_roof(k, 0.0, 0.0, g + 0.2, g + 0.2, zr, 8.0, over=1.0, style="slate")
    k("iron").cylinder(0.12, 0.12, (0, 0, zr + 7.0), (0, 0, zr + 14.0), segments=6)
    k("gold").ball(0.3, (0, 0, zr + 14.1), segments=8, rings=6)
    k("banner").plate([(0.0, 0.0), (3.6, -0.3), (3.0, -1.1), (3.6, -1.9), (0.0, -2.2)], 0.1,
                      at=(0.12, 0, zr + 13.6))
    beacon = k.light("Beacon", (255, 150, 60), rng=30, bright=1.6)
    k("iron").lathe([(0.0, 0.0), (0.3, 0.0), (0.2, 1.8), (1.1, 2.4), (1.2, 2.9), (0.0, 2.6)], (0, 0, zt + 0.8),
                    segments=10)
    beacon.horn(V(0, 0, zt + 3.2), V(0, 0, 1), 1.6, 0.8, curve=V(0.2, 0, 0), segments=6, steps=4)
    return k.m


def town_gate():
    """The town gate: a gatehouse with a vaulted passage players walk through (portcullis raised, doors open),
    battlements, the town crest over the arch, and two round towers with slate cones."""
    k = Kit("TownGate", "Gate", stone=(158, 152, 146), stone_light=(196, 190, 178), banner=(46, 72, 140),
            slate=(64, 70, 86), door=(92, 60, 40))
    gx, gy = 9.0, 7.0          # half size of the gatehouse block
    pw, zs = 5.2, 9.0          # half width of the passage, arch spring height
    zt = 21.0
    st, tr = k("stone"), k("stone_light")
    for s in (-1, 1):
        xa, xb = sorted((s * pw, s * gx))
        plinth(k, xa, xb, -gy, gy, top=0.4, out=0.3)
        courses(k, "stone", (xa, xb, -gy, gy), 0.4, zt)
        k.col((xb - xa, 2 * gy, zt), ((xa + xb) / 2, 0, zt / 2))
    outline = [(math.cos(a) * pw, zs + math.sin(a) * pw) for a in arc(math.pi, 0, 14)] + [(pw, zt), (-pw, zt)]
    W = Loc()
    W.plate(st, outline, 2 * gy, at=(0, 0, 0))
    k.col((2 * pw, 2 * gy, zt - (zs + pw * 0.92)), (0, 0, (zt + zs + pw * 0.92) / 2))
    for s in (-1, 1):
        k.col((pw * 0.32, 2 * gy, zt - zs - pw * 0.6), (s * pw * 0.84, 0, (zt + zs + pw * 0.6) / 2))
    flag_floor(k, -pw, pw, -gy - 1.0, gy + 1.0, 0.12, col=False)
    for fy in (1, -1):
        L = Loc((0, fy * gy, 0), 0 if fy > 0 else 180)
        arch_ring(tr, L, 0.0, zs, pw - 0.05, pw + 1.3, 0.0, 0.55, n=11, key=tr, key_up=0.6)
        for s in (-1, 1):
            L.box(tr, (1.8, 1.0, 0.8), (s * (pw + 0.7), 0.0, zs - 0.4), bevel=0.06)
            L.box(tr, (2.0, 1.1, 1.0), (s * (pw + 0.7), 0.1, 0.5), bevel=0.06)
            wall_lantern(k, L, s * (pw + 2.2), 7.4)
        band(k, "stone_light", (-gx, gx, -gy, gy), zs + pw + 2.2, h=0.5, out=0.3, sides="fb")
        if fy > 0:
            L.plate(k("gold"), [(-1.8, zs + pw + 5.6), (1.8, zs + pw + 5.6), (1.8, zs + pw + 3.6), (0.0, zs + pw + 1.8),
                                (-1.8, zs + pw + 3.6)], 0.5, at=(0, 0.25, 0))
            L.plate(k("banner"), [(-1.4, zs + pw + 5.3), (1.4, zs + pw + 5.3), (1.4, zs + pw + 3.7),
                                  (0.0, zs + pw + 2.3), (-1.4, zs + pw + 3.7)], 0.6, at=(0, 0.25, 0))
            L.ico(k("gold"), (0.5, 0.2, 0.5), (0.0, 0.6, zs + pw + 4.0))
            for s in (-1, 1):
                banner(k, L, (s * 7.0, 0.0, zt - 1.0), 2.0, 10.0)
        for u in (-6.6, 6.6):
            slit(k, L, u, 13.6, h=3.0)
    # portcullis (raised) and the open gate doors
    ir = k("iron")
    yp = gy - 1.6
    for x in spread(7, pw - 0.3):
        top = zs + math.sqrt(max(0.0, pw * pw - x * x)) - 0.1
        ir.box((0.26, 0.26, top - (zs + 2.0)), (x, yp, (top + zs + 2.0) / 2))
        ir.cylinder(0.2, 0.0, (x, yp, zs + 2.0), (x, yp, zs + 1.2), segments=4)
    for z in (zs + 2.6, zs + 4.0):
        w = math.sqrt(max(0.0, pw * pw - (z - zs) ** 2))
        ir.box((2 * w - 0.2, 0.3, 0.26), (0, yp, z))
    for s in (-1, 1):
        S2 = Loc((s * (pw - 0.2), -gy + 4.9, 0), 0)
        for i in range(4):
            S2.box(k("door"), (0.4, 1.2 - 0.05, zs - 0.6), (-s * 0.2, -i * 1.2 - 0.6, zs / 2 - 0.1), bevel=0.04)
        for z in (2.0, zs - 2.0):
            S2.box(ir, (0.5, 4.8, 0.36), (-s * 0.25, -2.4, z))
    battlements(k, (-gx, gx, -gy, gy), zt, h=3.2)
    k("stone_dark").box((2 * gx - 0.4, 2 * gy - 0.4, 0.5), (0, 0, zt - 0.1))
    # the round flanking towers
    for s in (-1, 1):
        tx, tr_ = s * (gx + 4.0), 5.4
        k("stone_dark").cylinder(tr_ + 0.6, tr_ + 0.6, (tx, 0, -2.0), (tx, 0, 0.8), segments=20)
        nz = 18
        for i in range(nz):
            za, zb = lerp(0.8, zt + 4.0, i / nz), lerp(0.8, zt + 4.0, (i + 1) / nz)
            rr = tr_ + (0.08 if i % 2 else 0.0)
            st.cylinder(rr, rr, (tx, 0, za + GAP), (tx, 0, zb - GAP), segments=20)
        for zz in (12.0,):
            tr.cylinder(tr_ + 0.35, tr_ + 0.35, (tx, 0, zz - 0.25), (tx, 0, zz + 0.25), segments=20)
        tr.cylinder(tr_ + 0.9, tr_ + 0.9, (tx, 0, zt + 4.0), (tx, 0, zt + 5.0), segments=20)
        for i in range(10):
            a = TAU * i / 10
            tr.box((0.7, 0.7, 1.2), (tx + math.cos(a) * (tr_ + 0.5), math.sin(a) * (tr_ + 0.5), zt + 3.4),
                   r=(0, 0, math.degrees(a)), bevel=0.04, segments=1)
        for a in (-60, 0, 60, 120, 180, 240):
            ang = a if s > 0 else 180 - a
            th = math.radians(ang)
            Lt = Loc((tx + math.cos(th) * (tr_ - 0.05), math.sin(th) * (tr_ - 0.05), 0), ang - 90)
            slit(k, Lt, 0.0, 6.0 if a % 120 else 16.0, h=3.0)
        cone_roof(k, tx, 0.0, tr_ + 0.6, zt + 5.0, 11.0, over=1.0, style="slate", seg=20)
        k("iron").cylinder(0.08, 0.08, (tx, 0, zt + 5.0 + 11.0 + 2.6), (tx, 0, zt + 5.0 + 11.0 + 6.0), segments=4)
        k("banner").plate([(0.0, 0.0), (2.8, -0.3), (2.3, -0.9), (2.8, -1.5), (0.0, -1.7)], 0.08,
                          at=(tx + 0.1, 0, zt + 5.0 + 11.0 + 6.0))
        k.col((2 * tr_, 2 * tr_, zt + 5.0), (tx, 0, (zt + 5.0) / 2))
    return k.m


MODELS = [
    ("TownHouseA", town_house_a),
    ("TownHouseB", town_house_b),
    ("TownHouseC", town_house_c),
    ("TownHouseD", town_house_d),
    ("TownHouseE", town_house_e),
    ("TownHouseF", town_house_f),
    ("TownHouseG", town_house_g),
    ("TownHouseH", town_house_h),
    ("TownHouseI", town_house_i),
    ("TownHouseJ", town_house_j),
    ("TownHouseK", town_house_k),
    ("TownHouseL", town_house_l),
    ("TownGeneralStore", town_general_store),
    ("TownBlacksmith", town_blacksmith),
    ("TownInn", town_inn),
    ("EarlManor", earl_manor),
    ("TownChapel", town_chapel),
    ("TownHall", town_hall),
    ("Bakery", bakery),
    ("Apothecary", apothecary),
    ("Tailor", tailor),
    ("Warehouse", warehouse),
    ("TownStable", town_stable),
    ("GuardHouse", guard_house),
    ("WatchTower", watch_tower),
    ("TownGate", town_gate),
]

models = [fn() for name, fn in MODELS if G.wanted(name)]
G.save_batch("BuildingsTown", models, "Buildings")

for mdl in models:
    for p in mdl.parts:
        tris = sum(len(f.vertices) - 2 for f in p.object.data.polygons)
        if tris > 9000 or "--stats" in G.args:
            print(f"[stats] {mdl.name}.{p.name}: {tris}")
    print(f"[stats] {mdl.name}: {len(mdl.parts)} meshes, {len(mdl.colliders)} colliders")
