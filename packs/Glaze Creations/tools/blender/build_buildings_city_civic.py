"""Royal capital: noble manors near the castle and the inner-city civic buildings (AGENTS.md > Models).

  blender --background --factory-startup --python tools/blender/build_buildings_city_civic.py -- [--preview <folder>]
          [--only A,B]

Writes art/Buildings/BuildingsCityCivic.blend/.fbx and src/server/Modules/AssetManifests/BuildingsCityCivic.luau.

Models: NobleManorA..H (Tier CityNoble), Cathedral (enterable), MageTower, Barracks, Treasury, Bathhouse, ClockTower
(Tier CityInner). Every building faces +Y with its origin at the centre of its footprint on the ground.
"""

import math, os, sys  # noqa: E401

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402

G.reset()

import random  # noqa: E402

from mathutils import Matrix  # noqa: E402

TAU = 2 * math.pi
PI = math.pi

# --------------------------------------------------------------------------------------------------------------------
# Palette (royal capital, near the castle)

LIME = (226, 220, 206)
MARBLE = (236, 234, 228)
GRANITE = (170, 166, 160)
SLATE = (64, 86, 128)
GOLD = (236, 182, 58)
ROYAL = (40, 64, 140)
CRIMSON = (150, 30, 40)
IRON = (50, 52, 60)
HEDGE = (70, 120, 60)

# Every part a building can have: key -> (colour, Roblox material, Part options). Kit() makes them on first use, so a
# model only gets the parts it really uses, each merged into one mesh.
SPEC = {
    "Foundation": (GRANITE, "Granite", {"sharp": 35}),
    "Walls": (LIME, "Limestone", {"sharp": 35}),
    "Walls2": (G.shade(LIME, 0.93), "Limestone", {"sharp": 35}),
    "Trim": (MARBLE, "Marble", {"sharp": 38}),
    "Columns": (MARBLE, "Marble", {"sharp": 40}),
    "WinFrame": (MARBLE, "Marble", {"sharp": 38}),
    "Balusters": (MARBLE, "Marble", {"sharp": 40}),
    "Roof": (SLATE, "Slate", {"sharp": 35}),
    "RoofDark": (G.shade(SLATE, 0.72), "Slate", {"sharp": 35}),
    "Dome": (SLATE, "Slate", {"sharp": 40}),
    "Gold": (GOLD, "Metal", {"sharp": 38}),
    "Glass": ((126, 158, 196), "Glass", {"smooth": False, "transparency": 0.35}),
    "WindowDark": ((28, 30, 44), "SmoothPlastic", {"smooth": False}),
    "Curtains": (CRIMSON, "Fabric", {"sharp": 40}),
    "Banners": (ROYAL, "Fabric", {"sharp": 40}),
    "BannersRed": (CRIMSON, "Fabric", {"sharp": 40}),
    "Door": ((92, 54, 34), "Wood", {"sharp": 35}),
    "DoorPanels": ((70, 40, 26), "Wood", {"sharp": 35}),
    "Iron": (IRON, "Metal", {"sharp": 35}),
    "Hedges": (HEDGE, "LeafyGrass", {"sharp": 60}),
    "Lawn": ((92, 146, 70), "Grass", {"smooth": False}),
    "Paving": ((204, 198, 186), "Pavement", {"sharp": 35}),
    "Water": ((70, 150, 215), "Glass", {"smooth": False, "transparency": 0.2}),
    "Spray": ((200, 232, 252), "Glass", {"transparency": 0.35}),
    "OrangeryGlass": ((196, 228, 226), "Glass", {"smooth": False, "transparency": 0.55}),
    "Pots": ((178, 98, 64), "SmoothPlastic", {"sharp": 40}),
    "Fruit": ((255, 148, 36), "SmoothPlastic", {}),
    "Bronze": (G.PALETTE["Bronze"], "Metal", {"sharp": 40}),
    "Straw": ((214, 182, 108), "Fabric", {"sharp": 50}),
    "Leather": (G.PALETTE["Leather"], "Leather", {"sharp": 40}),
    "Steel": (G.PALETTE["Steel"], "Metal", {"sharp": 35}),
    "Sand": ((206, 188, 146), "Sand", {"smooth": False}),
    "ClockDial": ((246, 240, 222), "SmoothPlastic", {"smooth": False}),
    "GlassRed": ((196, 36, 52), "Glass", {"smooth": False, "transparency": 0.25}),
    "GlassBlue": ((40, 84, 200), "Glass", {"smooth": False, "transparency": 0.25}),
    "GlassGold": ((246, 190, 60), "Glass", {"smooth": False, "transparency": 0.25}),
    "GlassGreen": ((48, 150, 90), "Glass", {"smooth": False, "transparency": 0.25}),
    "RoseGlow": ((255, 214, 120), "Neon", {"smooth": False, "glow": {"range": 24, "brightness": 1.0}}),
    "Vault": ((238, 232, 220), "Limestone", {"sharp": 30}),
    "Floor": ((228, 224, 216), "Marble", {"sharp": 35}),
    "FloorDark": ((92, 90, 100), "Slate", {"smooth": False}),
    "Carpet": ((140, 26, 38), "Fabric", {"sharp": 35}),
    "Pews": ((84, 50, 32), "Wood", {"sharp": 35}),
    "Linen": ((244, 240, 230), "Fabric", {"sharp": 40}),
    "Wax": ((246, 238, 220), "SmoothPlastic", {"smooth": False}),
    "GardenStone": ((232, 226, 214), "Marble", {"sharp": 38}),
    "Flowers": ((214, 52, 72), "SmoothPlastic", {}),
    "Flowers2": ((250, 214, 96), "SmoothPlastic", {}),
    "Wood": (G.PALETTE["Wood"], "Wood", {"sharp": 35}),
    "Lamps": ((255, 206, 130), "Neon", {"smooth": False, "glow": {"range": 16, "brightness": 1.2}}),
}


class Kit:
    """Lazily made parts for one model, keyed by SPEC names. colors overrides a key's colour for this model."""

    def __init__(self, model, colors=None):
        self.m = model
        self.parts = {}
        self.colors = colors or {}

    def __call__(self, key, **kw):
        if key not in self.parts:
            color, mat, opts = SPEC[key]
            color = self.colors.get(key, color)
            o = dict(opts)
            o.update(kw)
            self.parts[key] = self.m.part(key, color, mat, **o)
        return self.parts[key]

    def extra(self, name, color, material, **kw):
        """A one-off part that isn't in SPEC (or a second copy of one, such as each chandelier's own light)."""
        if name not in self.parts:
            self.parts[name] = self.m.part(name, color, material, **kw)
        return self.parts[name]


# --------------------------------------------------------------------------------------------------------------------
# Small geometry helpers


def frame(z_axis, y_hint):
    """Rotation (4x4) whose local Z runs along z_axis and local Y points as close to y_hint as it can."""
    z = V(z_axis).normalized()
    x = V(y_hint).cross(z)
    if x.length < 1e-6:
        x = V(1, 0, 0).cross(z) if abs(z.x) < 0.9 else V(0, 1, 0).cross(z)
    x.normalize()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed().to_4x4()


def stroke(part, p0, p1, normal, width, depth, bevel=0.0):
    """A straight bar from p0 to p1 whose thickness (depth) runs along `normal`."""
    p0, p1 = V(p0), V(p1)
    return part.box((width, depth, (p1 - p0).length), (p0 + p1) / 2, r=frame(p1 - p0, normal), bevel=bevel,
                    segments=1)


def bx(part, size, at, r=None, bevel=0.1):
    """A box with chamfered edges (one bevel segment keeps the triangle count down)."""
    if bevel <= 0:
        return part.box(size, at, r=r)
    return part.box(size, at, r=r, bevel=bevel, segments=1)


def span(x0, y0, z0, x1, y1, z1):
    """(size, centre) of the axis-aligned box between two corners."""
    return (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)


def bxs(part, x0, y0, z0, x1, y1, z1, bevel=0.1):
    size, at = span(x0, y0, z0, x1, y1, z1)
    return bx(part, size, at, bevel=bevel)


def poly(part, pts, faces):
    """A closed solid from points and faces (lists of indices)."""

    def make():
        vs = [part.bm.verts.new(V(p)) for p in pts]
        for f in faces:
            try:
                part.bm.faces.new([vs[i] for i in f])
            except ValueError:
                pass

    return part._track(make)


def angles(a0, a1, n):
    return [G.lerp(a0, a1, i / n) for i in range(n + 1)]


def yaw_of(d):
    """Degrees about Z that turn local +X onto direction d (in XY)."""
    return math.degrees(math.atan2(d[1], d[0]))


class Face:
    """A wall face. Local x runs along the wall, local y out of it (the outward normal), z is world height. The origin
    is the middle of the wall's footprint edge at z = 0."""

    def __init__(self, origin, yaw, width=0.0):
        self.o = V(origin)
        self.yaw = yaw
        self.width = width
        self.M = G.place(self.o, (0, 0, yaw))
        self.R = G.rot(0, 0, yaw)
        self.n = (self.R @ V(0, 1, 0)).normalized()
        self.u = (self.R @ V(1, 0, 0)).normalized()

    def p(self, x, y=0.0, z=0.0):
        return self.M @ V(x, y, z)

    def box(self, part, size, x, y, z, bevel=0.1):
        return bx(part, size, self.p(x, y, z), r=(0, 0, self.yaw), bevel=bevel)

    def boxs(self, part, x0, y0, z0, x1, y1, z1, bevel=0.1):
        size, at = span(x0, y0, z0, x1, y1, z1)
        return self.box(part, size, *at, bevel=bevel)

    def plate(self, part, outline, th, y, bevel=0.0):
        return part.plate(outline, th, at=self.p(0, y, 0), r=(0, 0, self.yaw), bevel=bevel)

    def tube(self, part, pts, radius, profile=None, segments=8):
        return part.tube([self.p(*q) for q in pts], radius, segments=segments, profile=profile, up=self.n)

    def cyl(self, part, r1, r2, a, b, segments=12):
        return part.cylinder(r1, r2, self.p(*a), self.p(*b), segments=segments)

    def rot(self, x=0.0, y=0.0, z=0.0):
        return self.R @ G.rot(x, y, z)


def faces(cx, cy, hx, hy):
    """The four wall faces of a block centred (cx, cy) with half sizes hx, hy."""
    return {"front": Face((cx, cy + hy, 0), 0, 2 * hx), "back": Face((cx, cy - hy, 0), 180, 2 * hx),
            "right": Face((cx + hx, cy, 0), -90, 2 * hy), "left": Face((cx - hx, cy, 0), 90, 2 * hy)}


def spread(width, n, margin):
    """n positions spread evenly across a wall `width` wide, keeping `margin` clear at each end."""
    if n == 1:
        return [0.0]
    s = width - 2 * margin
    return [-s / 2 + s * i / (n - 1) for i in range(n)]


# -- arches and openings (local x across, z up) ---------------------------------------------------------------------


def arch_rise(hw, top, k=0.85):
    if top == "arch":
        return hw
    if top == "pointed":
        R = 2 * hw * k
        return math.sqrt(R * R - (R - hw) ** 2)
    if top == "segment":
        return hw * 0.35
    return 0.0


def arch_pts(x, s, hw, top, n=8, grow=0.0, k=0.85):
    """The curve of an arch from the right springing point over to the left one. s is the springing height. grow
    pushes the curve outwards (for mouldings round the opening)."""
    if top == "arch":
        r = hw + grow
        return [(x + math.cos(a) * r, s + math.sin(a) * r) for a in angles(0, PI, n)]
    if top == "pointed":
        R = 2 * hw * k
        cr = x + hw - R  # centre of the right-hand arc
        Rg = R + grow
        at = math.acos((R - hw) / Rg)
        m = max(2, n // 2)
        right = [(cr + math.cos(a) * Rg, s + math.sin(a) * Rg) for a in angles(0, at, m)]
        right[-1] = (x, right[-1][1])
        left = [(2 * x - px, pz) for px, pz in reversed(right)][1:]
        return right + left
    if top == "segment":
        f = hw * 0.35
        R = (hw * hw + f * f) / (2 * f)
        cz = s + f - R
        a0 = math.asin(hw / R)
        Rg = R + grow
        return [(x + math.sin(a) * Rg, cz + math.cos(a) * Rg) for a in angles(a0, -a0, n)]
    raise ValueError(top)


def opening(x, z, w, h, top="rect", n=8):
    """Outline of a window or door opening: bottom at z, total height h (arch included)."""
    hw = w / 2
    if top == "rect":
        return [(x - hw, z), (x + hw, z), (x + hw, z + h), (x - hw, z + h)]
    if top == "round":
        c = (x, z + h / 2)
        return [(c[0] + math.cos(a) * hw, c[1] + math.sin(a) * h / 2) for a in angles(0, TAU, 2 * n)[:-1]]
    s = z + h - arch_rise(hw, top)
    return [(x - hw, z), (x + hw, z)] + arch_pts(x, s, hw, top, n)


def arch_frame(f, part, x, s, hw, top, fw, depth, y0=0.0, n=8, grow=0.0):
    """A square-section moulding round the curved top of an opening (pushed `grow` further out)."""
    prof = [(-fw / 2, -depth / 2), (fw / 2, -depth / 2), (fw / 2, depth / 2), (-fw / 2, depth / 2)]
    pts = arch_pts(x, s, hw, top, n, grow=fw / 2 + grow)
    if top == "pointed":
        mid = len(pts) // 2
        f.tube(part, [(px, y0 + depth / 2, pz) for px, pz in pts[: mid + 1]], 1.0, profile=prof)
        f.tube(part, [(px, y0 + depth / 2, pz) for px, pz in pts[mid:]], 1.0, profile=prof)
    else:
        f.tube(part, [(px, y0 + depth / 2, pz) for px, pz in pts], 1.0, profile=prof)


def _ray_hit(poly_pts, c, d):
    """Where a ray from c along d first leaves the polygon (c must be inside it)."""
    best = None
    n = len(poly_pts)
    for i in range(n):
        ax, az = poly_pts[i]
        bx_, bz = poly_pts[(i + 1) % n]
        ex, ez = bx_ - ax, bz - az
        den = d[0] * ez - d[1] * ex
        if abs(den) < 1e-12:
            continue
        wx, wz = ax - c[0], az - c[1]
        t = (wx * ez - wz * ex) / den
        u = (wx * d[1] - wz * d[0]) / den
        if t > 1e-9 and -1e-9 <= u <= 1 + 1e-9 and (best is None or t < best):
            best = t
    return (c[0] + d[0] * best, c[1] + d[1] * best)


def holed_wall(part, f, x0, x1, z0, z1, hole, y0, y1, n=28):
    """A solid wall panel on face f (local x0..x1, z0..z1, from y0 to y1 out of the face) with a real opening
    through it (`hole`: an outline of (x, z) points, star-shaped round its centre). Rays cast from the hole's centre
    pair up points on the frame and the hole, so the panel is one clean closed solid."""
    cx = sum(p[0] for p in hole) / len(hole)
    cz = sum(p[1] for p in hole) / len(hole)
    rect = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    angs = {round(TAU * i / n, 5) for i in range(n)}
    for px, pz in rect + list(hole):
        angs.add(round(math.atan2(pz - cz, px - cx) % TAU, 5))
    R, H = [], []
    for a in sorted(angs):
        d = (math.cos(a), math.sin(a))
        R.append(_ray_hit(rect, (cx, cz), d))
        H.append(_ray_hit(hole, (cx, cz), d))
    rings = [[f.p(x, y, z) for x, z in pts] for pts, y in ((R, y1), (H, y1), (H, y0), (R, y0), (R, y1))]
    return part.loft(rings, cap_start=False, cap_end=False)


def spandrel(part, f, x, z_spring, hw, z_top, y0, y1, top="pointed", n=8, xa=None, xb=None, grow=0.0):
    """The wall above an open arch: from the arch curve up to z_top, between xa and xb (default the springing
    points), y0..y1 thick. grow widens the arch (same centres, as for nested archivolts)."""
    curve = list(reversed(arch_pts(x, z_spring, hw, top, n, grow=grow)))
    hw = hw + grow
    xa = x - hw if xa is None else xa
    xb = x + hw if xb is None else xb
    pts = [(xa, z_spring)] + ([(x - hw, z_spring)] if xa < x - hw - 1e-6 else []) + curve[1:-1]
    pts += ([(x + hw, z_spring)] if xb > x + hw + 1e-6 else []) + [(xb, z_spring), (xb, z_top), (xa, z_top)]
    f.plate(part, pts, abs(y1 - y0), (y0 + y1) / 2)


GLASS_SETS = [("GlassBlue", "GlassRed", "GlassGold"), ("GlassRed", "GlassBlue", "GlassGreen"),
              ("GlassGreen", "GlassGold", "GlassRed"), ("GlassBlue", "GlassGold", "GlassRed")]


def stained_glass(K, f, x, z, w, h, y=0.0, lights=2, colors=("GlassBlue", "GlassRed", "GlassGold"), rosette=True,
                  tracery="Iron"):
    """A pointed stained-glass window filling an opening on face f at depth y: a base pane, coloured lancet
    lights and a rosette (on both sides of the base pane, so it reads from inside and out) and iron tracery."""
    hw = w / 2
    rise = arch_rise(hw, "pointed")
    s = z + h - rise
    f.plate(K(colors[0]), opening(x, z, w, h, "pointed", 8), 0.1, y)
    gap = 0.35
    lw = (w - gap * (lights + 1)) / lights
    lh = (s - z) - 0.4 + arch_rise(lw / 2, "pointed")
    for i in range(lights):
        lx = x - hw + gap + lw / 2 + i * (lw + gap)
        out = opening(lx, z + 0.35, lw, lh, "pointed", 4)
        for sy in (-1, 1):
            f.plate(K(colors[1] if i % 2 == 0 else colors[2]), out, 0.05, y + sy * 0.09)
    ip = K(tracery)
    for i in range(1, lights):
        mx = x - hw + i * (lw + gap) + gap / 2
        f.box(ip, (0.22, 0.4, s - z + 0.1), mx, y, (z + s) / 2, bevel=0)
    for zz in [G.lerp(z, s, t) for t in (0.33, 0.66)]:
        f.box(ip, (w - 0.1, 0.3, 0.12), x, y, zz, bevel=0)
    if rosette:
        rr = min(hw * 0.5, rise * 0.32)
        rz = s + rise * 0.48
        ring = [(x + math.cos(a) * rr, rz + math.sin(a) * rr) for a in angles(0, TAU, 8)[:-1]]
        for sy in (-1, 1):
            f.plate(K(colors[2]), ring, 0.05, y + sy * 0.09)


def window(K, f, x, z, w, h, top="rect", curtain="Curtains", frame_key="WinFrame", fw=0.45, depth=0.5,
           mullion=True, head=None, keystone=None, sill=True, bars=False, glass="Glass", n=8):
    """A window on wall face f: dark backing, curtains, glass, a moulded frame, sill and an optional head
    ("cornice", "pediment") and keystone part key. The window hides the solid wall behind it."""
    hw = w / 2
    rise = arch_rise(hw, top) if top != "round" else 0.0
    s = z + h - rise
    out = opening(x, z, w, h, top, n)
    f.plate(K("WindowDark"), out, 0.14, 0.07)
    top_z = s if top not in ("rect", "round") else z + h
    if curtain and top != "round":
        cp = K(curtain)
        dh = top_z - z
        for sg in (-1, 1):
            e = x + sg * hw
            pts = [(e, z + 0.05), (e - sg * w * 0.2, z + 0.05), (e - sg * w * 0.1, z + dh * 0.42),
                   (e - sg * w * 0.33, top_z), (e, top_z)]
            f.plate(cp, pts, 0.06, 0.18)
        if top == "rect":
            f.box(cp, (w, 0.1, min(0.7, h * 0.12)), x, 0.2, z + h - min(0.35, h * 0.06), bevel=0)
    f.plate(K(glass), out, 0.05, 0.28)
    fp = K(frame_key)
    if top == "round":
        c = V(0, 0, 0)
        ring = [(x + math.cos(a) * (hw + fw / 2), z + h / 2 + math.sin(a) * (h / 2 + fw / 2)) for a in
                angles(0, TAU, 2 * n)]
        prof = [(-fw / 2, -depth / 2), (fw / 2, -depth / 2), (fw / 2, depth / 2), (-fw / 2, depth / 2)]
        f.tube(fp, [(px, depth / 2, pz) for px, pz in ring], 1.0, profile=prof)
        del c
    else:
        extra = fw if top == "rect" else 0.0
        for sg in (-1, 1):
            f.box(fp, (fw, depth, top_z - z + extra), x + sg * (hw + fw / 2), depth / 2, (z + top_z + extra) / 2,
                  bevel=0)
        if top == "rect":
            f.box(fp, (w + 2 * fw, depth, fw), x, depth / 2, z + h + fw / 2, bevel=0.06)
        else:
            arch_frame(f, fp, x, s, hw, top, fw, depth, n=n)
    if mullion:
        f.box(fp, (0.16, 0.3, (top_z if top != "round" else z + h) - z), x, 0.3, (z + top_z) / 2, bevel=0)
        if top != "round":
            f.box(fp, (w, 0.3, 0.16), x, 0.3, z + (top_z - z) * 0.64, bevel=0)
    if sill and top != "round":
        f.box(fp, (w + 2 * fw + 0.5, depth + 0.3, 0.4), x, (depth + 0.3) / 2, z - 0.2, bevel=0.06)
    if head == "cornice":
        zt = (z + h + fw) if top == "rect" else z + h + fw
        f.box(fp, (w + 2 * fw + 0.9, depth + 0.4, 0.45), x, (depth + 0.4) / 2, zt + 0.22, bevel=0.06)
    elif head == "pediment":
        zt = z + h + fw
        f.box(fp, (w + 2 * fw + 0.9, depth + 0.4, 0.4), x, (depth + 0.4) / 2, zt + 0.2, bevel=0.06)
        f.plate(fp, [(x - hw - fw - 0.45, zt + 0.4), (x + hw + fw + 0.45, zt + 0.4), (x, zt + 0.4 + w * 0.32)],
                depth + 0.3, (depth + 0.3) / 2)
    if keystone:
        kz = (z + h + fw * 0.2) if top != "rect" else z + h + fw * 0.5
        f.box(K(keystone), (0.6, depth + 0.2, 0.9), x, (depth + 0.2) / 2, kz, bevel=0.06)
    if bars:
        ip = K("Iron")
        nb = max(2, int(w / 0.7))
        for i in range(nb):
            bxp = x - hw + w * (i + 0.5) / nb
            f.cyl(ip, 0.07, 0.07, (bxp, 0.42, z), (bxp, 0.42, top_z + (rise * 0.6 if top != "rect" else 0)),
                  segments=5)
        f.box(ip, (w, 0.12, 0.14), x, 0.45, z + (top_z - z) * 0.5, bevel=0)


def windows(K, f, xs, z, w, h, **kw):
    for x in xs:
        window(K, f, x, z, w, h, **kw)


def door(K, f, x, z, w, h, top="arch", wood="Door", metal="Gold", frame_key="Trim", fw=0.7, depth=0.8,
         shut=True, keystone="Gold", n=10):
    """A grand double door (shut) with a moulded surround and keystone. With shut=False only the surround is made
    (an open doorway)."""
    hw = w / 2
    rise = arch_rise(hw, top)
    s = z + h - rise
    if shut:
        out = opening(x, z, w, h, top, n)
        f.plate(K(wood), out, 0.3, 0.15)
        dp = K("DoorPanels")
        lh = s - z
        for sg in (-1, 1):
            cx = x + sg * hw / 2
            f.box(dp, (hw * 0.6, 0.16, lh * 0.34), cx, 0.36, z + lh * 0.24, bevel=0.05)
            f.box(dp, (hw * 0.6, 0.16, lh * 0.4), cx, 0.36, z + lh * 0.68, bevel=0.05)
        mp = K(metal)
        f.box(mp, (0.16, 0.42, s - z + rise * 0.95), x, 0.32, (z + s + rise * 0.95) / 2, bevel=0)
        for zz in (z + lh * 0.47,):
            f.box(mp, (w * 0.98, 0.36, 0.22), x, 0.33, zz, bevel=0)
        for sg in (-1, 1):
            c = f.p(x + sg * 0.55, 0.48, z + lh * 0.5)
            mp.torus(0.32, 0.07, c, r=f.rot(90, 0, 0), segments=12, sides=5)
            mp.ball(0.16, f.p(x + sg * 0.55, 0.45, z + lh * 0.5 + 0.32), segments=8, rings=5)
    fp = K(frame_key)
    for sg in (-1, 1):
        f.box(fp, (fw, depth, s - z), x + sg * (hw + fw / 2), depth / 2, (z + s) / 2, bevel=0.06)
        f.box(fp, (fw + 0.4, depth + 0.2, 0.5), x + sg * (hw + fw / 2), (depth + 0.2) / 2, s - 0.25, bevel=0.06)
        f.box(fp, (fw + 0.3, depth + 0.2, 0.6), x + sg * (hw + fw / 2), (depth + 0.2) / 2, z + 0.3, bevel=0.06)
    if top == "rect":
        f.box(fp, (w + 2 * fw, depth, fw), x, depth / 2, z + h + fw / 2, bevel=0.06)
    else:
        arch_frame(f, fp, x, s, hw, top, fw, depth, n=n)
    if keystone:
        f.box(K(keystone), (0.9, depth + 0.3, 1.3), x, (depth + 0.3) / 2, z + h + fw * 0.35, bevel=0.08)


# -- classical pieces -----------------------------------------------------------------------------------------------


def column(shaft, cap, at, h, r, order="ionic", segs=14, plinth=None):
    """A classical column standing on `at`, h tall. Doric, ionic or corinthian capital (in the `cap` part)."""
    x, y, z = at
    plinth = plinth or cap
    ph = 0.45 * r
    bx(plinth, (2.6 * r, 2.6 * r, ph), (x, y, z + ph / 2), bevel=0.06)
    bh = 0.4 * r
    shaft.lathe([(1.22 * r, 0), (1.22 * r, 0.12 * r), (1.04 * r, 0.2 * r), (1.1 * r, 0.3 * r), (r, bh)],
                (x, y, z + ph), segments=segs)
    ch = {"doric": 0.7, "ionic": 0.95, "corinthian": 1.8}[order] * r
    zb = z + ph + bh
    zt = z + h - ch
    shaft.lathe([(r, 0.0), (r * 0.98, 0.4), (r * 0.86, 1.0)], (x, y, zb), (x, y, zt), segments=segs)
    if order == "doric":
        cap.lathe([(0.88 * r, 0), (0.96 * r, 0.12 * r), (1.22 * r, 0.38 * r), (1.22 * r, 0.42 * r)], (x, y, zt),
                  segments=segs)
        bx(cap, (2.5 * r, 2.5 * r, 0.3 * r), (x, y, z + h - 0.15 * r), bevel=0.05)
    elif order == "ionic":
        cap.lathe([(0.88 * r, 0), (1.0 * r, 0.12 * r), (1.08 * r, 0.42 * r), (1.08 * r, 0.6 * r)], (x, y, zt),
                  segments=segs)
        bx(cap, (2.4 * r, 2.4 * r, 0.3 * r), (x, y, z + h - 0.18 * r), bevel=0.05)
        for sg in (-1, 1):
            cap.cylinder(0.33 * r, 0.33 * r, (x + sg * 1.05 * r, y - 1.12 * r, z + h - 0.55 * r),
                         (x + sg * 1.05 * r, y + 1.12 * r, z + h - 0.55 * r), segments=10)
    else:
        cap.lathe([(0.88 * r, 0), (0.95 * r, 0.25 * ch), (1.12 * r, 0.7 * ch), (1.3 * r, 0.86 * ch)],
                  (x, y, zt), segments=segs)
        for k in range(6):
            a = TAU * k / 6 + PI / 6
            d = V(math.cos(a), math.sin(a), 0)
            cap.horn(V(x, y, zt + 0.15 * ch) + d * 0.9 * r, d * 0.55 + V(0, 0, 1), 0.72 * ch, 0.3 * r,
                     curve=d * 0.35 * r - V(0, 0, 0.1 * r), segments=4, steps=2)
        bx(cap, (2.6 * r, 2.6 * r, 0.3 * r), (x, y, z + h - 0.15 * r), bevel=0.05)


def pilaster(f, part, x, z0, z1, w=1.4, d=0.35, capital=None):
    """A flat pilaster on a wall face, with a base and capital block."""
    f.box(part, (w, d, z1 - z0), x, d / 2, (z0 + z1) / 2, bevel=0.05)
    f.box(capital or part, (w + 0.4, d + 0.2, 0.55), x, (d + 0.2) / 2, z0 + 0.28, bevel=0.06)
    f.box(capital or part, (w + 0.5, d + 0.25, 0.6), x, (d + 0.25) / 2, z1 - 0.3, bevel=0.06)


def baluster_line(rail, bal, a, b, z, h=2.4, spacing=1.45, depth=0.8, posts=True, post_w=1.2):
    """A balustrade from a to b (x, y) standing on height z: bottom and top rails, vase balusters, end posts."""
    a, b = V(a[0], a[1], 0), V(b[0], b[1], 0)
    d = b - a
    L = d.length
    u = d / L
    th = yaw_of(u)
    mid = (a + b) / 2
    bx(rail, (L, depth, 0.32), mid + V(0, 0, z + 0.16), r=(0, 0, th), bevel=0)
    bx(rail, (L, depth + 0.25, 0.34), mid + V(0, 0, z + h - 0.17), r=(0, 0, th), bevel=0.06)
    n = max(1, int(L / spacing))
    for i in range(n):
        p = a + u * (L * (i + 0.5) / n)
        bal.lathe([(0.17, 0), (0.3, 0.32), (0.13, 0.72), (0.18, 1.0)], p + V(0, 0, z + 0.32),
                  p + V(0, 0, z + h - 0.34), segments=5)
    if posts:
        for p in (a, b):
            bx(rail, (post_w, post_w, h + 0.2), p + V(0, 0, z + (h + 0.2) / 2), r=(0, 0, th), bevel=0)
            bx(rail, (post_w + 0.3, post_w + 0.3, 0.3), p + V(0, 0, z + h + 0.35), r=(0, 0, th), bevel=0.06)


def balustrade_rect(rail, bal, cx, cy, hx, hy, z, h=2.4, depth=0.8, skip=(), gap=0.0):
    """Balustrade round a rectangle (inset by depth/2). skip: sides to leave out ("front", "back", "left",
    "right"). gap leaves an opening that wide in the middle of the front."""
    ix, iy = hx - depth / 2, hy - depth / 2
    c = [(cx - ix, cy - iy), (cx + ix, cy - iy), (cx + ix, cy + iy), (cx - ix, cy + iy)]
    sides = {"back": (c[0], c[1]), "right": (c[1], c[2]), "front": (c[2], c[3]), "left": (c[3], c[0])}
    for name, (a, b) in sides.items():
        if name in skip:
            continue
        if name == "front" and gap > 0:
            baluster_line(rail, bal, a, (cx + gap / 2, a[1]), z, h, depth=depth)
            baluster_line(rail, bal, (cx - gap / 2, a[1]), b, z, h, depth=depth)
        else:
            baluster_line(rail, bal, a, b, z, h, depth=depth)


def parapet(part, coping, cx, cy, hx, hy, z, h=2.0, th=0.8, skip=()):
    """A solid low wall round a flat roof with a coping on top."""
    sides = {"front": (cx - hx, cy + hy - th, cx + hx, cy + hy), "back": (cx - hx, cy - hy, cx + hx, cy - hy + th),
             "left": (cx - hx, cy - hy, cx - hx + th, cy + hy), "right": (cx + hx - th, cy - hy, cx + hx, cy + hy)}
    for name, (x0, y0, x1, y1) in sides.items():
        if name in skip:
            continue
        bxs(part, x0, y0, z, x1, y1, z + h - 0.3, bevel=0)
        bxs(coping, x0 - 0.15, y0 - 0.15, z + h - 0.3, x1 + 0.15, y1 + 0.15, z + h, bevel=0.06)


def urn(part, at, s=1.0, segs=8):
    part.lathe([(0.0, 0.0), (0.42 * s, 0.0), (0.22 * s, 0.3 * s), (0.56 * s, 0.7 * s), (0.36 * s, 1.08 * s),
                (0.42 * s, 1.16 * s), (0.0, 1.6 * s)], V(at), segments=segs)


def finial(part, at, s=1.0, segs=8):
    """A gold ball-and-spike finial, about 2.4 * s tall."""
    part.lathe([(0.0, 0.0), (0.32 * s, 0.0), (0.12 * s, 0.32 * s), (0.4 * s, 0.65 * s), (0.3 * s, 0.95 * s),
                (0.08 * s, 1.1 * s), (0.0, 2.4 * s)], V(at), segments=segs)


def band(part, cx, cy, hx, hy, z0, z1, out=0.3, bevel=0.1):
    """A moulding band (string course, cornice) wrapped round a block."""
    bxs(part, cx - hx - out, cy - hy - out, z0, cx + hx + out, cy + hy + out, z1, bevel=bevel)


def cornice(part, cx, cy, hx, hy, z, out=0.9, h=1.6):
    """A stepped three-layer cornice whose top is at z + h."""
    band(part, cx, cy, hx, hy, z, z + h * 0.3, out * 0.35, 0.06)
    band(part, cx, cy, hx, hy, z + h * 0.3, z + h * 0.65, out * 0.65, 0.08)
    band(part, cx, cy, hx, hy, z + h * 0.65, z + h, out, 0.1)


def quoins(part, cx, cy, hx, hy, z0, z1, course=1.5, long=2.4, short=1.4, out=0.18):
    """Alternating corner stones up each corner of a block."""
    n = max(1, int((z1 - z0) / course))
    ch = (z1 - z0) / n
    for sx in (-1, 1):
        for sy in (-1, 1):
            for i in range(n):
                a, b = (long, short) if i % 2 == 0 else (short, long)
                x = cx + sx * (hx + out - a / 2)
                y = cy + sy * (hy + out - b / 2)
                bx(part, (a, b, ch - 0.16), (x, y, z0 + ch * (i + 0.5)), bevel=0)


def merlons(part, cx, cy, hx, hy, z, h=1.6, w=1.6, gap=1.2, th=1.0, skip=()):
    """Battlements round the top edge of a block."""
    sides = {"front": ((cx - hx, cy + hy - th / 2), (cx + hx, cy + hy - th / 2)),
             "back": ((cx - hx, cy - hy + th / 2), (cx + hx, cy - hy + th / 2)),
             "left": ((cx - hx + th / 2, cy - hy), (cx - hx + th / 2, cy + hy)),
             "right": ((cx + hx - th / 2, cy - hy), (cx + hx - th / 2, cy + hy))}
    for name, (a, b) in sides.items():
        if name in skip:
            continue
        a, b = V(a[0], a[1], 0), V(b[0], b[1], 0)
        L = (b - a).length
        n = max(1, int(round((L + gap) / (w + gap))))
        ww = (L + gap) / n - gap
        u = (b - a) / L
        for i in range(n):
            p = a + u * (i * (ww + gap) + ww / 2)
            bx(part, (ww, th, h), p + V(0, 0, z + h / 2), r=(0, 0, yaw_of(u)), bevel=0)


# -- roofs ------------------------------------------------------------------------------------------------------------


def hip_roof(part, cx, cy, hx, hy, z0, h, ridge=None, bands=3, lip=0.32, ridge_part=None):
    """A hipped roof built from overlapping courses (each course's lower edge stands proud). The ridge runs along
    the longer side; ridge sets its half length (0 makes a pyramid)."""
    if hx >= hy:
        rx, ry = (hx - hy if ridge is None else ridge), 0.05
    else:
        rx, ry = 0.05, (hy - hx if ridge is None else ridge)
    rx, ry = max(rx, 0.05), max(ry, 0.05)

    def ring(t, grow):
        ax = G.lerp(hx, rx, t) + grow
        ay = G.lerp(hy, ry, t) + grow
        z = z0 + h * t - grow * 0.4
        return [(cx - ax, cy - ay, z), (cx + ax, cy - ay, z), (cx + ax, cy + ay, z), (cx - ax, cy + ay, z)]

    for i in range(bands):
        lo = ring(i / bands, lip if i > 0 else 0.0)
        hi = ring((i + 1) / bands, 0.0)
        poly(part, lo + hi, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    rp = ridge_part or part
    zt = z0 + h
    if rx > 0.3:
        bx(rp, (2 * rx + 0.6, 0.7, 0.5), (cx, cy, zt + 0.05), bevel=0.12)
    elif ry > 0.3:
        bx(rp, (0.7, 2 * ry + 0.6, 0.5), (cx, cy, zt + 0.05), bevel=0.12)
    return zt


def gable_roof(part, cx, cy, hx, hy, z0, h, axis="x", bands=3, lip=0.32, ridge_part=None):
    """A gable roof from courses. axis is the ridge direction; hx/hy are the half sizes of its footprint
    (eaves and overhangs included)."""
    L, W = (hx, hy) if axis == "x" else (hy, hx)
    th = 0.8  # the slopes are slabs this thick, so the gable walls show at the ends

    def world(q):
        if axis == "x":
            return [(cx + px, cy + py, pz) for px, py, pz in q]
        return [(cx + py, cy + px, pz) for px, py, pz in q]

    for i in range(bands):
        ta, tb = i / bands, (i + 1) / bands
        grow = lip if i > 0 else 0.0
        wa, za = G.lerp(W, 0.0, ta) + grow, z0 + h * ta - grow * 0.4
        wb, zb = G.lerp(W, 0.0, tb), z0 + h * tb
        for s in (-1, 1):
            q = [(-L, s * wa, za), (L, s * wa, za), (L, s * wb, zb), (-L, s * wb, zb),
                 (-L, s * wa, za - th), (L, s * wa, za - th), (L, s * wb, zb - th), (-L, s * wb, zb - th)]
            poly(part, world(q), [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3),
                                  (3, 7, 4, 0)])
    rp = ridge_part or part
    size = (2 * L + 0.4, 0.7, 0.5) if axis == "x" else (0.7, 2 * L + 0.4, 0.5)
    bx(rp, size, (cx, cy, z0 + h + 0.05), bevel=0.12)
    return z0 + h


def gable_wall(part, f, x, z, w, h, th=1.0):
    """The triangular wall under a gable end."""
    f.plate(part, [(x - w / 2, z), (x + w / 2, z), (x, z + h)], th, -th / 2)


def cone_roof(part, c, r, z0, h, bands=4, lip=0.3, segs=16, flare=0.0, roll=0.0):
    """A conical (spire) roof from courses. flare > 0 bows the profile in (witch-hat curve)."""
    prof = [(0.0, 0.0), (r, 0.0)]
    for i in range(1, bands + 1):
        t = i / bands
        rr = r * (1 - t) * (1 - flare * math.sin(PI * t) * 0.5) + 0.0
        zz = h * t
        if i < bands:
            prof.append((rr, zz))
            prof.append((rr + lip, zz - lip * 0.6))
        else:
            prof.append((0.0, zz))
    # lathe needs the profile ordered by its own path, not by height: build the rings by hand
    rings = []
    for rr, zz in prof:
        rings.append([V(c[0] + math.cos(a + math.radians(roll)) * rr, c[1] + math.sin(a + math.radians(roll)) * rr,
                        z0 + zz) for a in angles(0, TAU, segs)[:-1]])
    return part.loft(rings)


def dome(part, c, r, h, z0, segs=24, rings=8, shape="round", lip=0.0):
    """A dome on a circle of radius r at height z0. shape: "round", "onion" or "bell"."""
    prof = []
    if shape == "round":
        for i in range(rings + 1):
            a = (PI / 2) * i / rings
            prof.append((r * math.cos(a), h * math.sin(a)))
    elif shape == "onion":
        prof = [(r, 0.0), (r * 1.18, h * 0.16), (r * 1.26, h * 0.32), (r * 1.18, h * 0.46), (r * 0.9, h * 0.6),
                (r * 0.5, h * 0.74), (r * 0.22, h * 0.86), (r * 0.1, h * 0.95), (0.0, h)]
    elif shape == "bell":
        prof = [(r, 0.0), (r * 0.98, h * 0.22), (r * 0.86, h * 0.45), (r * 0.62, h * 0.63), (r * 0.42, h * 0.74),
                (r * 0.34, h * 0.86), (r * 0.18, h * 0.97), (0.0, h)]
    if lip:
        prof = [(r + lip, -0.3), (r + lip, 0.0)] + prof
    rings_ = [[V(c[0] + math.cos(a) * rr, c[1] + math.sin(a) * rr, z0 + zz) for a in angles(0, TAU, segs)[:-1]]
              for rr, zz in prof]
    return part.loft(rings_)


def dome_ribs(part, c, r, h, z0, n=8, shape="round", rad=0.22, steps=8, phase=0.0):
    """Raised ribs running up a dome (gold or stone), following the same profile as dome()."""
    for k in range(n):
        a = TAU * k / n + phase
        d = V(math.cos(a), math.sin(a), 0)
        pts = []
        for i in range(steps + 1):
            t = i / steps
            if shape == "round":
                ang = (PI / 2) * t * 0.96
                rr, zz = r * math.cos(ang), h * math.sin(ang)
            else:
                prof = {"onion": [(1, 0), (1.18, 0.16), (1.26, 0.32), (1.18, 0.46), (0.9, 0.6), (0.5, 0.74),
                                  (0.22, 0.86), (0.1, 0.95)],
                        "bell": [(1, 0), (0.98, 0.22), (0.86, 0.45), (0.62, 0.63), (0.42, 0.74), (0.34, 0.86),
                                 (0.18, 0.97)]}[shape]
                j = min(len(prof) - 1, int(t * (len(prof) - 1)))
                rr, zz = prof[j][0] * r, prof[j][1] * h
            pts.append(V(c[0], c[1], z0 + zz) + d * (rr + rad * 0.5))
        dedup = [pts[0]]
        for p in pts[1:]:
            if (p - dedup[-1]).length > 1e-3:
                dedup.append(p)
        part.tube(dedup, rad, segments=5)


# -- garden ---------------------------------------------------------------------------------------------------------


def hedge(part, x0, y0, x1, y1, h, z=0.15, bevel=0.4):
    size, at = span(x0, y0, z, x1, y1, z + h)
    return part.box(size, at, bevel=min(bevel, h * 0.4, size[0] * 0.4, size[1] * 0.4), segments=2)


def topiary_ball(part, at, r, seed=1):
    vs = part.ico(r, V(at), subdivisions=2)
    return part.jitter(vs, r * 0.05, seed=seed)


def topiary_cone(part, at, r, h, tiers=3):
    x, y, z = at
    for i in range(tiers):
        t0 = i / tiers
        rr = r * (1 - t0 * 0.55)
        z0 = z + h * t0 * 0.8
        part.lathe([(0.0, 0.0), (rr, 0.0), (rr * 0.9, h * 0.12), (rr * 0.4, h * 0.36), (0.0, h * 0.44)],
                   (x, y, z0), segments=10)


def flower_bed(part, part2, x0, y0, x1, y1, z, n, seed=1, r=0.32):
    rng = random.Random(seed)
    for i in range(n):
        p = V(rng.uniform(x0, x1), rng.uniform(y0, y1), z + r * 0.6)
        (part if i % 3 else part2).ico(r * rng.uniform(0.8, 1.25), p, subdivisions=1)


def planter(stone, green, at, w=2.0, h=1.2, ball=True):
    x, y, z = at
    bx(stone, (w, w, h), (x, y, z + h / 2), bevel=0.1)
    bx(stone, (w + 0.3, w + 0.3, 0.25), (x, y, z + h), bevel=0.06)
    if ball:
        topiary_ball(green, (x, y, z + h + w * 0.42), w * 0.48)


def tree(trunk, crown, at, h=7.0, r=2.6, seed=1):
    x, y, z = at
    trunk.cylinder(0.35, 0.25, (x, y, z), (x, y, z + h * 0.6), segments=7)
    rng = random.Random(seed)
    vs = crown.ico(r, (x, y, z + h * 0.62 + r * 0.6), subdivisions=2)
    vs += crown.ico(r * 0.7, (x + r * 0.5, y + rng.uniform(-0.5, 0.5), z + h * 0.62 + r * 0.25), subdivisions=1)
    vs += crown.ico(r * 0.65, (x - r * 0.45, y + rng.uniform(-0.5, 0.5), z + h * 0.62 + r * 0.35), subdivisions=1)
    crown.jitter(vs, r * 0.08, seed=seed)


def lamp_post(K, at, h=5.5):
    """An iron lamp post with a glowing lantern."""
    x, y, z = at
    ip = K("Iron")
    ip.lathe([(0.0, 0.0), (0.45, 0.0), (0.45, 0.3), (0.22, 0.6), (0.16, 1.0)], (x, y, z), segments=8)
    ip.cylinder(0.14, 0.12, (x, y, z + 1.0), (x, y, z + h - 1.2), segments=8)
    ip.lathe([(0.0, 0.0), (0.5, 0.0), (0.42, 0.12), (0.3, 0.2), (0.0, 0.2)], (x, y, z + h - 1.25), segments=8)
    for k in range(4):
        a = PI / 4 + k * PI / 2
        ip.cylinder(0.05, 0.05, (x + math.cos(a) * 0.38, y + math.sin(a) * 0.38, z + h - 1.1),
                    (x + math.cos(a) * 0.38, y + math.sin(a) * 0.38, z + h - 0.1), segments=4)
    ip.lathe([(0.0, 0.0), (0.62, 0.0), (0.32, 0.35), (0.12, 0.6), (0.0, 0.9)], (x, y, z + h - 0.12), segments=8)
    K("Lamps").cylinder(0.32, 0.32, (x, y, z + h - 1.05), (x, y, z + h - 0.15), segments=8)


def wall_lantern(K, f, x, z):
    ip = K("Iron")
    f.box(ip, (0.5, 0.8, 0.2), x, 0.4, z + 1.6, bevel=0)
    c = f.p(x, 0.85, z)
    ip.lathe([(0.0, 0.0), (0.4, 0.0), (0.0, 0.3)], c + V(0, 0, 0.9), segments=6)
    ip.lathe([(0.0, 0.0), (0.3, 0.1), (0.0, 0.2)], c - V(0, 0, 0.25), segments=6)
    K("Lamps").cylinder(0.24, 0.24, c - V(0, 0, 0.15), c + V(0, 0, 0.9), segments=6)


def fountain(K, at, r=4.0, tiers=2, top="finial", stone="GardenStone"):
    """A round fountain: basin with water, tiered bowls and arcing jets."""
    x, y, z = at
    st = K(stone)
    st.lathe([(0.0, 0.0), (r, 0.0), (r, 1.1), (r + 0.4, 1.25), (r + 0.4, 1.75), (r - 0.55, 1.75), (r - 0.55, 0.9),
              (0.0, 0.9)], (x, y, z), segments=24)
    wp = K("Water")
    wp.cylinder(r - 0.55, r - 0.55, (x, y, z + 0.9), (x, y, z + 1.45), segments=24)
    zz = z + 0.9
    rr = r * 0.45
    for t in range(tiers):
        ph = 2.2 if t == 0 else 1.6
        st.lathe([(0.0, 0.0), (rr * 0.5, 0.0), (rr * 0.5, 0.25), (rr * 0.26, 0.5), (rr * 0.2, ph - 0.4),
                  (rr * 0.3, ph)], (x, y, zz), segments=12)
        zz += ph
        st.lathe([(0.3, 0.0), (rr * 0.9, 0.35), (rr, 0.7), (rr * 0.88, 0.7), (0.0, 0.45)], (x, y, zz), segments=16)
        wp.cylinder(rr * 0.87, rr * 0.87, (x, y, zz + 0.3), (x, y, zz + 0.62), segments=16)
        for k in range(8):
            a = TAU * k / 8 + t * 0.4
            d = V(math.cos(a), math.sin(a), 0)
            p0 = V(x, y, zz + 0.62) + d * rr * 0.96
            pts = [p0 + d * (0.3 * i) + V(0, 0, 0.25 * i - 0.2 * i * i) for i in range(5)]
            K("Spray").tube(pts, [0.07, 0.09, 0.1, 0.1, 0.09], segments=5)
        zz += 0.7
        rr *= 0.62
    if top == "finial":
        finial(K("Gold"), (x, y, zz - 0.1), 0.8)
    else:
        K("Spray").tube([V(x, y, zz - 0.2), V(x, y, zz + 1.2), V(x, y, zz + 1.9)], [0.25, 0.2, 0.05], segments=6)
    return zz


def statue(K, at, yaw=0.0, s=1.0, pose="sword", stone="Trim", accent="Gold"):
    """A stylised heroic figure (robed knight or sage) on `at`, about 6 * s tall."""
    M = G.place(V(at), (0, 0, yaw))

    def T(x, y, z):
        return M @ V(x * s, y * s, z * s)

    sp = K(stone)
    ap = K(accent)
    sp.lathe([(0.95 * s, 0.0), (0.9 * s, 0.2), (0.62 * s, 0.75), (0.55 * s, 1.0)], T(0, 0, 0), T(0, 0, 3.2),
             segments=10)
    sp.lathe([(0.55 * s, 0.0), (0.7 * s, 0.55), (0.74 * s, 0.85), (0.36 * s, 1.0)], T(0, 0, 3.2), T(0, 0, 4.95),
             segments=10)
    sp.ball(0.46 * s, T(0, 0.05, 5.45), segments=10, rings=7)
    for sg in (-1, 1):
        sp.ball(0.32 * s, T(sg * 0.7, 0, 4.62), segments=7, rings=5)
    if pose == "sword":
        for sg in (-1, 1):
            sp.limb(T(sg * 0.72, 0, 4.6), T(sg * 0.62, 0.45, 3.7), 0.24 * s, 0.2 * s, segments=6)
            sp.limb(T(sg * 0.62, 0.45, 3.7), T(sg * 0.14, 0.75, 3.55), 0.2 * s, 0.17 * s, segments=6)
        ap.cylinder(0.09 * s, 0.09 * s, T(0, 0.8, 3.25), T(0, 0.8, 3.95), segments=6)
        ap.ball(0.17 * s, T(0, 0.8, 4.05), segments=8, rings=5)
        ap.box((1.25 * s, 0.2 * s, 0.2 * s), T(0, 0.8, 3.2), r=(0, 0, yaw), bevel=0.04 * s, segments=1)
        ap.blade([(0.0, 0.28 * s), (2.2 * s, 0.24 * s), (2.75 * s, 0.0)], thickness=0.12 * s, at=T(0, 0.82, 3.12),
                 r=G.rot(180, 0, yaw))
        ap.torus(0.42 * s, 0.07 * s, T(0, 0.05, 5.75), r=(8, 0, 0), segments=12, sides=4)
    else:  # raised orb
        sp.limb(T(-0.72, 0, 4.6), T(-0.8, 0.2, 3.6), 0.24 * s, 0.2 * s, segments=6)
        sp.limb(T(-0.8, 0.2, 3.6), T(-0.7, 0.3, 2.9), 0.2 * s, 0.17 * s, segments=6)
        sp.limb(T(0.72, 0, 4.6), T(0.95, 0.15, 5.6), 0.24 * s, 0.2 * s, segments=6)
        sp.limb(T(0.95, 0.15, 5.6), T(0.85, 0.25, 6.6), 0.2 * s, 0.17 * s, segments=6)
        ap.ball(0.45 * s, T(0.85, 0.25, 7.1), segments=8, rings=6)
        ap.cylinder(0.06 * s, 0.06 * s, T(0.85, 0.25, 7.5), T(0.85, 0.25, 8.0), segments=5)
        ap.torus(0.42 * s, 0.07 * s, T(0, 0.05, 5.75), r=(8, 0, 0), segments=12, sides=4)


def banner(K, f, x, ztop, w, h, y=0.4, cloth="Banners", emblem="crown"):
    """A hanging swallowtail banner on a gold rod, with a gold border stripe and emblem."""
    out = [(x - w / 2, ztop), (x + w / 2, ztop), (x + w / 2, ztop - h), (x, ztop - h + w * 0.4), (x - w / 2, ztop - h)]
    f.plate(K(cloth), out, 0.12, y)
    gp = K("Gold")
    f.cyl(gp, 0.13, 0.13, (x - w / 2 - 0.45, y, ztop + 0.05), (x + w / 2 + 0.45, y, ztop + 0.05), segments=8)
    for sg in (-1, 1):
        gp.ball(0.24, f.p(x + sg * (w / 2 + 0.5), y, ztop + 0.05), segments=8, rings=5)
    f.box(gp, (w, 0.16, 0.28), x, y, ztop - 0.55, bevel=0)
    f.box(gp, (w, 0.16, 0.22), x, y, ztop - h + w * 0.2 + 0.7, bevel=0)
    cz = ztop - h * 0.45
    if emblem == "crown":
        e = w * 0.32
        f.plate(gp, [(x - e, cz - e * 0.5), (x + e, cz - e * 0.5), (x + e * 1.15, cz + e * 0.55), (x + e * 0.5, cz + e * 0.05),
                     (x, cz + e * 0.75), (x - e * 0.5, cz + e * 0.05), (x - e * 1.15, cz + e * 0.55)], 0.17, y)
    elif emblem == "sun":
        e = w * 0.2
        pts = []
        for k in range(16):
            a = TAU * k / 16
            rr = e * (1.7 if k % 2 == 0 else 0.95)
            pts.append((x + math.cos(a) * rr, cz + math.sin(a) * rr))
        for k in range(16):
            f.plate(gp, [(x, cz), pts[k], pts[(k + 1) % 16]], 0.17, y)
    elif emblem == "star":
        e = w * 0.3
        pts = []
        for k in range(10):
            a = PI / 2 + TAU * k / 10
            rr = e if k % 2 == 0 else e * 0.42
            pts.append((x + math.cos(a) * rr, cz + math.sin(a) * rr))
        f.plate(gp, pts, 0.17, y)


def sunburst(part, f, x, z, r, y=0.3, rays=12, th=0.25):
    """A gold sun emblem (disc and rays) on a face."""
    f.cyl(part, r * 0.45, r * 0.45, (x, y - th / 2, z), (x, y + th / 2 + 0.1, z), segments=14)
    for k in range(rays):
        a = TAU * k / rays
        ln = r if k % 2 == 0 else r * 0.75
        p0 = (x + math.cos(a + 0.12) * r * 0.4, z + math.sin(a + 0.12) * r * 0.4)
        p1 = (x + math.cos(a) * ln, z + math.sin(a) * ln)
        p2 = (x + math.cos(a - 0.12) * r * 0.4, z + math.sin(a - 0.12) * r * 0.4)
        f.plate(part, [p0, p2, p1], th, y)


def pediment(K, f, x, z, w, h, depth, y0=0.0, emblem="sun", tymp="Walls", trim="Trim"):
    """A triangular pediment on face f: tympanum, raking cornices, base cornice, emblem and gold acroteria."""
    yc = y0 - depth / 2
    f.plate(K(tymp), [(x - w / 2, z), (x + w / 2, z), (x, z + h)], depth, yc)
    tp = K(trim)
    f.box(tp, (w + 1.2, depth + 0.6, 0.6), x, yc + 0.3, z + 0.3 - 0.6, bevel=0.08)
    for sg in (-1, 1):
        p0 = f.p(x + sg * (w / 2 + 0.6), yc + 0.3, z - 0.05)
        p1 = f.p(x, yc + 0.3, z + h + 0.55)
        stroke(tp, p0, p1, V(0, 0, 1), depth + 0.6, 0.75, bevel=0.06)
    gp = K("Gold")
    if emblem == "sun":
        sunburst(gp, f, x, z + h * 0.36, h * 0.32, y=y0 + 0.1, th=0.3)
    elif emblem == "crown":
        e = h * 0.28
        cz = z + h * 0.3
        f.plate(gp, [(x - e, cz - e * 0.5), (x + e, cz - e * 0.5), (x + e * 1.15, cz + e * 0.55),
                     (x + e * 0.5, cz + e * 0.05), (x, cz + e * 0.75), (x - e * 0.5, cz + e * 0.05),
                     (x - e * 1.15, cz + e * 0.55)], 0.35, y0 + 0.1)
    for px, pz in ((x - w / 2 - 0.2, z + 0.3), (x + w / 2 + 0.2, z + 0.3), (x, z + h + 0.9)):
        finial(gp, f.p(px, yc + 0.2, pz), 0.75)


def stairs(part, f, x, w, z_top, n, tread=1.6, y0=0.0, m=None, base=-2.0):
    """n steps running out from face f (y0 = where the top step meets the building) down to the ground."""
    rise = z_top / n
    for i in range(n):
        y1 = y0 + tread * (i + 1)
        zt = z_top - rise * i
        f.boxs(part, x - w / 2 - i * 0.0, y0 - 0.5, base, x + w / 2, y1, zt, bevel=0.08)
        if m is not None:
            size, at = span(x - w / 2, y0, max(0.0, zt - rise), x + w / 2, y1, zt)
            m.collider(size, f.p(*at), r=(0, 0, f.yaw))


# -- colliders --------------------------------------------------------------------------------------------------------


def col(m, x0, y0, z0, x1, y1, z1):
    size, at = span(x0, y0, z0, x1, y1, z1)
    m.collider(size, at)


def col_gable(m, cx, cy, hx, hy, z0, h, axis="x"):
    """Two wedges for a gable or hipped roof over the hx * hy rectangle."""
    if axis == "x":
        m.collider((2 * hx, hy, h), (cx, cy + hy / 2, z0 + h / 2), shape="Wedge")
        m.collider((2 * hx, hy, h), (cx, cy - hy / 2, z0 + h / 2), r=(0, 0, 180), shape="Wedge")
    else:
        m.collider((2 * hy, hx, h), (cx + hx / 2, cy, z0 + h / 2), r=(0, 0, -90), shape="Wedge")
        m.collider((2 * hy, hx, h), (cx - hx / 2, cy, z0 + h / 2), r=(0, 0, 90), shape="Wedge")


def col_round(m, cx, cy, r, z0, z1):
    """A round tower or basin as two crossed boxes (an octagon)."""
    w = 2 * r * 0.92
    m.collider((w, w * 0.42, z1 - z0), (cx, cy, (z0 + z1) / 2))
    m.collider((w * 0.42, w, z1 - z0), (cx, cy, (z0 + z1) / 2))
    m.collider((w * 0.72, w * 0.72, z1 - z0), (cx, cy, (z0 + z1) / 2), r=(0, 0, 45))


# -- garden walls -----------------------------------------------------------------------------------------------------


def garden_enclosure(K, m, x0, x1, y0, y1, style="balustrade", gate=8.0, pier_every=9.0, h=3.2,
                     pier_top="urn", gate_top="finial", gates=True, sides=True):
    """A low ornate wall or iron fence along both sides (from y0 to the front y1) and the front of a garden,
    leaving a gate gap `gate` wide at x = 0, flanked by tall gate piers. Adds its colliders. Styles: "balustrade",
    "iron" (railings on a plinth), "wall" (panelled wall with coping), "hedgewall" (clipped hedge on a kerb)."""
    gx = gate / 2 + 1.0
    runs = [((x0, y1), (-gx, y1)), ((gx, y1), (x1, y1))]
    piers = [(x0, y1), (x1, y1)]
    if sides:
        runs = [((x0, y0), (x0, y1))] + runs + [((x1, y1), (x1, y0))]
        piers += [(x0, y0), (x1, y0)]
    for a, b in runs:
        a, b = V(a[0], a[1], 0), V(b[0], b[1], 0)
        L = (b - a).length
        n = max(1, int(round(L / pier_every)))
        u = (b - a) / L
        for i in range(n + 1):
            p = a + u * (L * i / n)
            if all((p - V(q[0], q[1], 0)).length > 0.5 for q in piers):
                piers.append((p.x, p.y))
        for i in range(n):
            pa, pb = a + u * (L * i / n), a + u * (L * (i + 1) / n)
            pa, pb = pa + u * 0.75, pb - u * 0.75
            seg_len = (pb - pa).length
            mid = (pa + pb) / 2
            th = yaw_of(u)
            if style == "balustrade":
                bx(K("Foundation"), (seg_len, 1.1, 0.8), mid + V(0, 0, 0.2), r=(0, 0, th), bevel=0.08)
                baluster_line(K("GardenStone"), K("Balusters"), pa, pb, 0.6, h - 0.6, depth=0.8, posts=False)
            elif style == "iron":
                bx(K("Foundation"), (seg_len, 1.0, 1.4), mid + V(0, 0, 0.5), r=(0, 0, th), bevel=0.1)
                bx(K("GardenStone"), (seg_len, 1.2, 0.25), mid + V(0, 0, 1.3), r=(0, 0, th), bevel=0.05)
                ip, gp = K("Iron"), K("Gold")
                for zz in (1.9, h + 0.6):
                    bx(ip, (seg_len, 0.14, 0.16), mid + V(0, 0, zz), r=(0, 0, th), bevel=0)
                nb = max(2, int(seg_len / 0.75))
                for j in range(nb):
                    p = pa + u * (seg_len * (j + 0.5) / nb)
                    ip.cylinder(0.08, 0.08, p + V(0, 0, 1.4), p + V(0, 0, h + 0.9), segments=5)
                    gp.cylinder(0.16, 0.0, p + V(0, 0, h + 0.9), p + V(0, 0, h + 1.35), segments=4)
                for j in range(max(1, nb // 4)):
                    p = pa + u * (seg_len * (j + 0.5) / max(1, nb // 4))
                    gp.torus(0.35, 0.05, p + V(0, 0, h - 0.2), r=G.rot(90, 0, th), segments=10, sides=4)
            elif style == "hedgewall":
                bx(K("Foundation"), (seg_len + 1.4, 1.8, 0.9), mid + V(0, 0, 0.0), r=(0, 0, th), bevel=0.1)
                K("Hedges").box((seg_len + 1.0, 1.4, h - 0.3), mid + V(0, 0, 0.45 + (h - 0.3) / 2), r=(0, 0, th),
                                bevel=0.4, segments=2)
            else:  # solid wall with panels and coping
                bx(K("Walls"), (seg_len, 1.0, h - 0.4), mid + V(0, 0, (h - 0.4) / 2 - 0.4), r=(0, 0, th),
                   bevel=0.1)
                bx(K("GardenStone"), (seg_len + 0.2, 1.4, 0.4), mid + V(0, 0, h - 0.2), r=(0, 0, th), bevel=0.08)
                bx(K("Foundation"), (seg_len, 1.2, 0.8), mid + V(0, 0, 0.0), r=(0, 0, th), bevel=0.08)
                nrm = V(-u.y, u.x, 0)
                for sg in (-1, 1):
                    bx(K("Walls2"), (seg_len - 1.4, 0.12, h - 2.2), mid + nrm * sg * 0.5 + V(0, 0, h * 0.5 - 0.15),
                       r=(0, 0, th), bevel=0.04)
            m.collider((seg_len + 1.5, 1.2, h + 0.4), mid + V(0, 0, (h + 0.4) / 2 - 0.2), r=(0, 0, th))
    gate_piers = [(-gx, y1), (gx, y1)]
    fp = K("Foundation")
    tp = K("GardenStone")
    gp = K("Gold")
    for (px, py) in piers + gate_piers:
        big = (px, py) in gate_piers
        w = 2.0 if big else 1.5
        ph = (h + 2.8) if big else h + 0.6
        bxs(fp, px - w / 2, py - w / 2, -0.5, px + w / 2, py + w / 2, ph - 0.6, bevel=0)
        bxs(tp, px - w / 2 - 0.25, py - w / 2 - 0.25, ph - 0.6, px + w / 2 + 0.25, py + w / 2 + 0.25, ph - 0.25,
            bevel=0.08)
        bxs(tp, px - w / 2 + 0.1, py - w / 2 + 0.1, ph - 0.25, px + w / 2 - 0.1, py + w / 2 - 0.1, ph, bevel=0.06)
        if big:
            bxs(tp, px - w / 2 - 0.15, py - w / 2 - 0.15, 0.0, px + w / 2 + 0.15, py + w / 2 + 0.15, 0.7, bevel=0.08)
            top = gate_top
        else:
            top = pier_top
        if top == "urn":
            urn(tp if not big else gp, (px, py, ph), 0.9 if not big else 1.2)
        elif top == "finial":
            finial(gp, (px, py, ph), 0.6 if not big else 0.95)
        elif top == "lamp":
            lamp_post(K, (px, py, ph), h=2.2)
        elif top == "ball":
            tp.ball(0.6 if not big else 0.85, (px, py, ph + 0.6), segments=10, rings=7)
        m.collider((w, w, ph + 0.5), (px, py, (ph + 0.5) / 2 - 0.25))
    if gates:  # wrought-iron gate leaves, swung open inwards
        ip = K("Iron")
        gw = gate / 2
        for sg in (-1, 1):
            hinge = V(sg * (gx - 1.0), y1, 0)
            d = V(-sg * math.cos(math.radians(55)), -math.sin(math.radians(55)), 0)
            th = yaw_of(d)
            for zz in (0.5, 2.0, h + 0.2):
                bx(ip, (gw, 0.14, 0.16), hinge + d * gw / 2 + V(0, 0, zz), r=(0, 0, th), bevel=0)
            for j in range(int(gw / 0.55) + 1):
                p = hinge + d * (gw * j / int(gw / 0.55))
                ip.cylinder(0.07, 0.07, p + V(0, 0, 0.3), p + V(0, 0, h + 0.4 + 0.6 * math.sin(PI * j / int(gw / 0.55))),
                            segments=5)
                gp.cylinder(0.13, 0.0, p + V(0, 0, h + 0.4 + 0.6 * math.sin(PI * j / int(gw / 0.55))),
                            p + V(0, 0, h + 0.8 + 0.6 * math.sin(PI * j / int(gw / 0.55))), segments=4)
            gp.torus(0.55, 0.07, hinge + d * gw * 0.5 + V(0, 0, 1.25), r=G.rot(90, 0, th), segments=12, sides=4)


def lawn(K, x0, y0, x1, y1, z=0.0, h=0.22):
    bxs(K("Lawn"), x0, y0, z - 0.4, x1, y1, z + h, bevel=0.06)


def path(K, x0, y0, x1, y1, h=0.32):
    bxs(K("Paving"), x0, y0, -0.3, x1, y1, h, bevel=0.06)


def paved_circle(K, at, r, h=0.3, rim=True):
    x, y = at
    K("Paving").cylinder(r, r, (x, y, -0.3), (x, y, h), segments=24)
    if rim:
        K("GardenStone").torus(r, 0.18, (x, y, h - 0.05), segments=28, sides=4)


def plinth_statue(K, m, at, yaw=0.0, s=1.0, pose="sword", h=2.2, w=2.4, stone="GardenStone"):
    """A statue on a moulded plinth, with its collider."""
    x, y, z = at
    fp, sp = K("Foundation"), K(stone)
    bxs(fp, x - w / 2 - 0.3, y - w / 2 - 0.3, z - 0.3, x + w / 2 + 0.3, y + w / 2 + 0.3, z + 0.5, bevel=0.08)
    bxs(sp, x - w / 2, y - w / 2, z + 0.5, x + w / 2, y + w / 2, z + h - 0.35, bevel=0.06)
    bxs(fp, x - w / 2 - 0.2, y - w / 2 - 0.2, z + h - 0.35, x + w / 2 + 0.2, y + w / 2 + 0.2, z + h, bevel=0.06)
    statue(K, (x, y, z + h), yaw=yaw, s=s, pose=pose, stone=stone)
    col(m, x - w / 2 - 0.3, y - w / 2 - 0.3, z, x + w / 2 + 0.3, y + w / 2 + 0.3, z + h + 5.5 * s)


def chimney(K, x, y, z0, z1, w=2.2, d=1.4, pots=2, key="Walls"):
    bxs(K(key), x - w / 2, y - d / 2, z0, x + w / 2, y + d / 2, z1, bevel=0.08)
    bxs(K("Trim"), x - w / 2 - 0.25, y - d / 2 - 0.25, z1 - 0.6, x + w / 2 + 0.25, y + d / 2 + 0.25, z1, bevel=0.06)
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * (w / pots)
        K("RoofDark").cylinder(0.32, 0.26, (px, y, z1), (px, y, z1 + 1.0), segments=8)


def dormer(K, f, x, z, w=3.4, h=4.2, d=4.0, top="arch", roof="Roof", curtain="Curtains"):
    """A dormer on a roof slope. f is a face whose origin line is where the dormer's front stands; z its base."""
    f.boxs(K("Walls"), x - w / 2, -d, z - 1.5, x + w / 2, 0, z + h, bevel=0.08)
    rp = K(roof)
    hw = w / 2 + 0.45
    rh = w * 0.5
    pts = [f.p(x - hw, 0.5, z + h), f.p(x + hw, 0.5, z + h), f.p(x, 0.5, z + h + rh),
           f.p(x - hw, -d, z + h), f.p(x + hw, -d, z + h), f.p(x, -d, z + h + rh)]
    poly(rp, pts, [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
    window(K, f, x, z + 0.4, w - 1.3, h - 1.0, top=top, sill=False, fw=0.3, depth=0.35, curtain=curtain)


def tower_face(c, r, a_deg):
    """The face on the outside of a round tower at angle a (degrees, 0 = +X, 90 = +Y = front)."""
    a = math.radians(a_deg)
    return Face((c[0] + math.cos(a) * r, c[1] + math.sin(a) * r, 0), a_deg - 90, 2.0)


def machicolations(K, c, r, z, n=16, key="Trim", h=1.5):
    """A projecting parapet ring on corbels round the top of a round tower (top at z + h)."""
    tp = K(key)
    for k in range(n):
        a = TAU * k / n
        d = V(math.cos(a), math.sin(a), 0)
        bx(tp, (0.9, 0.5, 1.0), V(c[0], c[1], z - 0.4) + d * (r + 0.2), r=(0, 0, math.degrees(a)), bevel=0)
    tp.lathe([(r - 0.3, 0.0), (r + 0.75, 0.0), (r + 0.75, h), (r - 0.3, h)], (c[0], c[1], z), segments=max(16, n))


def flight(part, m, xa, xb, y0, y1, z0, z1, n, axis="x", base=-1.0):
    """A straight flight of n steps rising from z0 at coordinate a (xa) to z1 at b (xb), across y0..y1. axis "y"
    swaps the roles (a and b are y values, y0 and y1 are x values)."""
    for i in range(n):
        s = G.lerp(xa, xb, i / n)
        zt = G.lerp(z0, z1, (i + 1) / n)
        if axis == "x":
            size, at = span(s, y0, base, xb, y1, zt)
        else:
            size, at = span(y0, s, base, y1, xb, zt)
        bx(part, size, at, bevel=0.07)
        if m is not None:
            if axis == "x":
                csize, cat = span(s, y0, zt - 1.0, xb, y1, zt)
            else:
                csize, cat = span(y0, s, zt - 1.0, y1, xb, zt)
            m.collider(csize, cat)


def slope_rail(rail, bal, p0, p1, h=2.4, spacing=1.45, depth=0.7):
    """A balustrade running up a stair from p0 to p1 (points on the stair edge at tread level)."""
    p0, p1 = V(p0), V(p1)
    up = V(0, 0, 1)
    d = p1 - p0
    side = V(-d.y, d.x, 0).normalized()
    stroke(rail, p0 + up * 0.18, p1 + up * 0.18, up, depth, 0.36)
    stroke(rail, p0 + up * (h - 0.17), p1 + up * (h - 0.17), up, depth + 0.25, 0.34, bevel=0.05)
    L = V(d.x, d.y, 0).length
    n = max(1, int(L / spacing))
    for i in range(n):
        p = p0 + d * ((i + 0.5) / n)
        bal.lathe([(0.16, 0), (0.28, 0.32), (0.12, 0.72), (0.17, 1.0)], p + up * 0.32, p + up * (h - 0.34),
                  segments=5)
    del side
    for p in (p0, p1):
        bx(rail, (depth + 0.5, depth + 0.5, h + 0.3), p + up * ((h + 0.3) / 2), bevel=0)
        bx(rail, (depth + 0.8, depth + 0.8, 0.3), p + up * (h + 0.45), bevel=0.06)


def gazebo(K, m, at, r=3.6, h=6.5, n=6, dome_key="Dome"):
    """A round garden temple: stepped base, a ring of columns, entablature and a dome with a gold finial."""
    x, y, z = at
    gs = K("GardenStone")
    gs.lathe([(0.0, 0.0), (r + 1.4, 0.0), (r + 1.4, 0.45), (r + 0.8, 0.45), (r + 0.8, 0.9), (0.0, 0.9)],
             (x, y, z - 0.2), segments=20)
    for k in range(n):
        a = TAU * k / n + PI / n
        column(K("Columns"), gs, (x + math.cos(a) * r, y + math.sin(a) * r, z + 0.7), h, 0.36, order="ionic",
               segs=8)
    gs.lathe([(r + 0.6, 0.0), (r + 0.6, 0.9), (r + 0.9, 1.1), (r + 0.9, 1.4), (0.0, 1.4)], (x, y, z + 0.7 + h),
             segments=20)
    dome(K(dome_key), (x, y), r + 0.5, r * 0.9, z + 2.1 + h, segs=20, rings=6)
    dome_ribs(K("Gold"), (x, y), r + 0.5, r * 0.9, z + 2.1 + h, n=n, rad=0.15, steps=6, phase=PI / n)
    finial(K("Gold"), (x, y, z + 2.0 + h + r * 0.9), 0.9)
    statue(K, (x, y, z + 0.7), yaw=0, s=0.7, pose="orb", stone="GardenStone")
    for k in range(n):
        a = TAU * k / n + PI / n
        px, py = x + math.cos(a) * r, y + math.sin(a) * r
        col(m, px - 0.5, py - 0.5, z, px + 0.5, py + 0.5, z + h + 1)
    col(m, x - r - 0.9, y - r - 0.9, z + h + 0.7, x + r + 0.9, y + r + 0.9, z + h + 2.1 + r * 0.6)


def pond(K, at, rx, ry, lilies=6, seed=1):
    """An oval pond with a stone rim, water and lily pads."""
    x, y, z = at
    s = ry / rx
    K("GardenStone").lathe([(0.0, 0.0), (rx, 0.0), (rx, 0.7), (rx + 0.35, 0.82), (rx + 0.35, 1.15), (rx - 0.5, 1.15),
                            (rx - 0.5, 0.4), (0.0, 0.4)], (x, y, z), segments=24, scale=(1, s))
    K("Water").lathe([(0.0, 0.0), (rx - 0.5, 0.0), (rx - 0.5, 0.45), (0.0, 0.45)], (x, y, z + 0.4), segments=24,
                     scale=(1, s))
    rng = random.Random(seed)
    for i in range(lilies):
        a = rng.uniform(0, TAU)
        d = rng.uniform(0.45, 0.8)
        p = V(x + math.cos(a) * (rx - 0.5) * d, y + math.sin(a) * (ry - 0.5) * d, z + 0.88)
        K("Hedges").cylinder(0.6, 0.6, p, p + V(0, 0, 0.06), segments=8)
        if i % 2 == 0:
            K("Flowers").ico(0.22, p + V(0.1, 0.1, 0.15), subdivisions=1)


def pergola(K, x0, y0, x1, y1, z, h=5.0, nx=4, ny=2):
    """Stone posts with wooden beams and vines on top."""
    wd, hp = K("Wood"), K("Hedges")
    xs = [G.lerp(x0, x1, i / (nx - 1)) for i in range(nx)]
    ys = [G.lerp(y0, y1, j / (ny - 1)) for j in range(ny)]
    for x in xs:
        for y in ys:
            K("Columns").cylinder(0.32, 0.3, (x, y, z), (x, y, z + h), segments=8)
            bxs(K("GardenStone"), x - 0.45, y - 0.45, z, x + 0.45, y + 0.45, z + 0.5, bevel=0.05)
    for y in ys:
        bxs(wd, x0 - 0.8, y - 0.2, z + h, x1 + 0.8, y + 0.2, z + h + 0.55, bevel=0.05)
    k = int(abs(x1 - x0) / 1.3)
    for i in range(k + 1):
        x = G.lerp(x0 - 0.4, x1 + 0.4, i / k)
        bxs(wd, x - 0.15, y0 - 0.8, z + h + 0.55, x + 0.15, y1 + 0.8, z + h + 0.9, bevel=0)
    rng = random.Random(int(x0 * 7 + y0))
    for i in range(int(abs(x1 - x0) / 1.6)):
        p = V(rng.uniform(x0, x1), rng.uniform(y0, y1), z + h + 1.0)
        hp.ico((0.9, 0.7, 0.45), p, subdivisions=1)
    for x in xs:
        for y in ys:
            hp.tube([V(x + 0.3, y, z + 0.4), V(x + 0.38, y + 0.2, z + h * 0.5), V(x + 0.3, y, z + h + 0.6)], 0.14,
                    segments=5)


def glass_bay(K, f, x, z, w, h, top="arch", glass="OrangeryGlass", grid=(2, 3)):
    """A clear glass window bay in iron glazing bars (conservatories): you can see in."""
    hw = w / 2
    out = opening(x, z, w, h, top, 8)
    f.plate(K(glass), out, 0.08, 0.0)
    ip = K("Iron")
    s = z + h - arch_rise(hw, top)
    for i in range(1, grid[0]):
        xx = x - hw + w * i / grid[0]
        f.box(ip, (0.14, 0.22, (s if top == "rect" else z + h - 0.2) - z), xx, 0.0,
              (z + (s if top == "rect" else z + h - 0.2)) / 2, bevel=0)
    for j in range(1, grid[1]):
        zz = z + (s - z) * j / grid[1]
        f.box(ip, (w, 0.22, 0.14), x, 0.0, zz, bevel=0)
    if top != "rect":
        arch_frame(f, ip, x, s, hw, top, 0.2, 0.3, y0=-0.15, n=8)
        f.box(ip, (w, 0.22, 0.14), x, 0.0, s, bevel=0)


def arcade(K, f, x0, x1, n, z, spring, top_z, depth=1.4, pier_key="Walls", y=0.0):
    """An open arcade of n round arches across face f between x0 and x1: square piers, spandrel walls up to top_z
    and a moulding round each arch. The arches stand `depth` deep with their front at local y."""
    bay = (x1 - x0) / n
    pw = bay * 0.24
    wp = K(pier_key)
    tp = K("Trim")
    for i in range(n + 1):
        px = x0 + bay * i
        f.boxs(wp, px - pw / 2, y - depth, z, px + pw / 2, y, spring, bevel=0.08)
        f.boxs(tp, px - pw / 2 - 0.2, y - depth - 0.1, spring - 0.5, px + pw / 2 + 0.2, y + 0.15, spring, bevel=0.06)
        f.boxs(tp, px - pw / 2 - 0.15, y - depth - 0.1, z, px + pw / 2 + 0.15, y + 0.15, z + 0.6, bevel=0.06)
    hw = (bay - pw) / 2
    for i in range(n):
        cx = x0 + bay * (i + 0.5)
        pts = [(cx - hw, spring)] + list(reversed(arch_pts(cx, spring, hw, "arch", 10)))[1:-1] + [(cx + hw, spring),
                                                                                                 (cx + hw + pw / 2, spring),
                                                                                                 (cx + hw + pw / 2, top_z),
                                                                                                 (cx - hw - pw / 2, top_z),
                                                                                                 (cx - hw - pw / 2, spring)]
        f.plate(wp, pts, depth, y - depth / 2)
        arch_frame(f, tp, cx, spring, hw, "arch", 0.35, 0.3, y0=y, n=10)
        f.box(K("Gold"), (0.5, 0.3, 0.8), cx, y + 0.15, spring + hw + 0.25, bevel=0)


# --------------------------------------------------------------------------------------------------------------------
# Noble manors (Tier CityNoble). Each sits on a lot with its front garden; origin at the lot centre.


def manor_meta():
    return {"Role": "Manor", "Tier": "CityNoble", "Enterable": False}


def noble_manor_a():
    """Dome palace: a symmetric palace with a giant corinthian portico, a drum and ribbed dome, corner pavilions and
    a parterre garden with a tiered fountain behind a stone balustrade."""
    m = G.Model("NobleManorA", "Building", meta=manor_meta())
    K = Kit(m, colors={"Curtains": CRIMSON})
    # Lot x -28..28, y -32..32. House body x -22..22, y -30..-8; pavilions at the corners.
    cy, hx, hy = -19.0, 22.0, 11.0
    z_pod, z1, z2, z_ent = 3.0, 14.5, 25.5, 28.0
    fp = K("Foundation")
    bxs(fp, -25.5, -32.5, -2.0, 25.5, -5.0, z_pod, bevel=0.2)
    band(K("Trim"), 0, -18.75, 25.5, 13.75, z_pod - 0.5, z_pod, out=0.25, bevel=0.08)
    # main block and pavilions
    wp = K("Walls")
    bxs(wp, -hx, cy - hy, z_pod, hx, cy + hy, z_ent, bevel=0.15)
    pav = [(-20.0, -18.75), (20.0, -18.75)]
    for px, py in pav:
        bxs(wp, px - 4.5, py - 12.25, z_pod, px + 4.5, py + 12.25, 30.5, bevel=0.15)
    # rusticated ground floor bands and string course
    tp = K("Trim")
    for zz in (6.0, 9.0, 12.0):
        band(K("Walls2"), 0, cy, hx, hy, zz - 0.25, zz + 0.25, out=0.12, bevel=0.06)
        for px, py in pav:
            band(K("Walls2"), px, py, 4.5, 12.25, zz - 0.25, zz + 0.25, out=0.12, bevel=0.06)
    band(tp, 0, cy, hx, hy, z1 - 0.4, z1 + 0.4, out=0.35, bevel=0.08)
    cornice(tp, 0, cy, hx, hy, z_ent - 2.2, out=1.0, h=1.6)
    bxs(K("Walls2"), -hx - 0.1, cy - hy - 0.1, z_ent - 3.2, hx + 0.1, cy + hy + 0.1, z_ent - 2.2, bevel=0.05)
    for px, py in pav:
        quoins(K("Trim"), px, py, 4.5, 12.25, z_pod, 28.5, course=1.6)
        band(tp, px, py, 4.5, 12.25, z1 - 0.4, z1 + 0.4, out=0.35, bevel=0.08)
        cornice(tp, px, py, 4.5, 12.25, 28.5, out=0.9, h=1.4)
        parapet(wp, tp, px, py, 5.2, 12.95, 29.9, h=2.0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                bxs(tp, px + sx * 4.8 - 0.7, py + sy * 12.55 - 0.7, 29.9, px + sx * 4.8 + 0.7,
                    py + sy * 12.55 + 0.7, 32.3, bevel=0.06)
                urn(K("Gold"), (px + sx * 4.8, py + sy * 12.55, 32.3), 0.9)
        # a small square "imperial" dome on each pavilion
        K("Dome").lathe([(4.3, 0.0), (4.3, 0.5), (3.6, 1.8), (2.2, 3.4), (1.2, 4.4), (0.7, 5.2), (0.0, 5.8)],
                        (px, py, 30.0), segments=4, roll=45)
        finial(K("Gold"), (px, py, 35.6), 0.9)
    balustrade_rect(tp, K("Balusters"), 0, cy, hx - 4.5, hy + 0.6, z_ent - 0.6, h=2.2, depth=0.8,
                    skip=("left", "right"))
    for xx in (-13.5, 13.5):
        bxs(tp, xx - 0.9, cy + hy - 0.5, z_ent - 0.6, xx + 0.9, cy + hy + 0.7, z_ent + 1.9, bevel=0.06)
        statue(K, (xx, cy + hy + 0.1, z_ent + 1.9), yaw=0, s=0.5, pose="orb")
    # drum, colonnade and dome
    dc = (0.0, cy)
    wp.lathe([(8.6, 0.0), (8.6, 10.0)], (0, cy, z_ent), segments=24)
    tp.lathe([(9.8, 0.0), (9.8, 0.6), (9.3, 0.9), (9.3, 1.1)], (0, cy, z_ent), segments=24)
    for k in range(12):
        a = TAU * k / 12 + PI / 12
        p = V(math.cos(a) * 9.4, cy + math.sin(a) * 9.4, z_ent + 1.1)
        column(K("Columns"), K("Gold"), p, 8.0, 0.42, order="doric", segs=8, plinth=tp)
    tp.lathe([(10.0, 0.0), (10.0, 0.7), (10.6, 1.0), (10.6, 1.6), (9.0, 1.6)], (0, cy, z_ent + 9.1), segments=24)
    win_drum = []
    for k in range(6):
        a = TAU * k / 6 + PI / 2
        f = Face((math.cos(a) * 8.6, cy + math.sin(a) * 8.6, 0), math.degrees(a) - 90, 4)
        window(K, f, 0, z_ent + 2.6, 2.4, 5.0, top="arch", curtain=None, mullion=False, sill=False, fw=0.35)
        win_drum.append(f)
    zd = z_ent + 10.7
    K("Dome").lathe([(9.6, 0.0), (9.6, 0.5)], (0, cy, zd - 0.5), segments=24)
    dome(K("Dome"), dc, 9.3, 12.5, zd, segs=24, rings=8)
    dome_ribs(K("Gold"), dc, 9.3, 12.5, zd, n=12, rad=0.26)
    # lantern
    zl = zd + 12.0
    tp.lathe([(2.6, 0.0), (2.6, 0.5), (2.2, 0.6)], (0, cy, zl), segments=12)
    K("WindowDark").cylinder(1.6, 1.6, (0, cy, zl + 0.5), (0, cy, zl + 3.6), segments=10)
    for k in range(8):
        a = TAU * k / 8
        K("Columns").cylinder(0.22, 0.22, (math.cos(a) * 2.1, cy + math.sin(a) * 2.1, zl + 0.5),
                              (math.cos(a) * 2.1, cy + math.sin(a) * 2.1, zl + 3.6), segments=6)
    tp.lathe([(2.6, 0.0), (2.6, 0.5)], (0, cy, zl + 3.6), segments=12)
    dome(K("Gold"), (0, cy), 2.4, 2.6, zl + 4.1, segs=12, rings=5)
    finial(K("Gold"), (0, cy, zl + 6.5), 1.3)
    # roof deck
    bxs(K("RoofDark"), -hx + 0.2, cy - hy + 0.2, z_ent - 0.6, hx - 0.2, cy + hy - 0.2, z_ent - 0.3, bevel=0)
    # portico: six giant corinthian columns with gold capitals, entablature and pediment
    py0, py1 = cy + hy, -1.0
    bxs(fp, -12.5, py0 - 1.0, -2.0, 12.5, py1 + 0.5, z_pod, bevel=0.15)
    for x in (-10.0, -6.4, -2.7, 2.7, 6.4, 10.0):
        column(K("Columns"), K("Gold"), (x, py1 - 0.8, z_pod), z2 - z_pod, 1.0, order="corinthian", segs=14,
               plinth=K("Trim"))
    for x in (-10.0, 10.0):
        column(K("Columns"), K("Gold"), (x, py0 + 1.6, z_pod), z2 - z_pod, 1.0, order="corinthian", segs=14,
               plinth=K("Trim"))
    bxs(tp, -10.8, py0, z2, 10.8, py1 + 0.6, z2 + 1.0, bevel=0.08)
    bxs(K("Walls2"), -10.6, py0, z2 + 1.0, 10.6, py1 + 0.4, z2 + 2.2, bevel=0.06)
    bxs(tp, -11.4, py0, z2 + 2.2, 11.4, py1 + 1.1, z2 + 2.9, bevel=0.1)
    fpr = Face((0, py1 + 0.9, 0), 0, 22)
    pediment(K, fpr, 0, z2 + 3.0, 21.6, 6.2, depth=py1 + 0.9 - py0, emblem="sun")
    gold_band = K("Gold")
    fpr.box(gold_band, (20.4, 0.2, 0.3), 0, 0.12, z2 + 1.6, bevel=0)
    # facade windows
    F = faces(0, cy, hx, hy)
    front = F["front"]
    door(K, front, 0, z_pod, 5.0, 9.5, top="arch", keystone="Gold")
    front.box(tp, (8.0, 0.7, 0.8), 0, 0.35, z_pod + 10.6, bevel=0.08)
    for x in (-5.4, 5.4):
        window(K, front, x, z_pod + 2.0, 3.0, 6.6, top="arch", keystone="Gold")
        window(K, front, x, z1 + 2.0, 3.0, 5.6, top="rect", head="pediment")
    for x in (-13.0, 13.0):
        window(K, front, x, z_pod + 2.0, 3.0, 6.6, top="arch", keystone="Gold")
        window(K, front, x, z1 + 2.0, 3.0, 5.6, top="rect", head="pediment")
    back = F["back"]
    for x in (-10.0, -3.5, 3.5, 10.0):
        window(K, back, x, z_pod + 2.0, 3.0, 6.6, top="arch")
        window(K, back, x, z1 + 2.0, 3.0, 5.6, top="rect", head="cornice")
    for px, py in pav:
        PF = faces(px, py, 4.5, 12.25)
        f = PF["front"]
        window(K, f, 0, z_pod + 2.0, 3.6, 7.4, top="arch", keystone="Gold")
        f.box(tp, (6.0, 1.6, 0.5), 0, 0.8, z1 + 0.9, bevel=0.08)
        baluster_line(tp, K("Balusters"), f.p(-2.8, 1.2, 0).xy, f.p(2.8, 1.2, 0).xy, z1 + 1.15, h=1.9, depth=0.5,
                      posts=False)
        window(K, f, 0, z1 + 2.0, 3.4, 6.4, top="arch", head=None, keystone="Gold")
        side = PF["right"] if px > 0 else PF["left"]
        for x in (-7.0, 0.0, 7.0):
            window(K, side, x, z_pod + 2.0, 3.0, 6.6, top="arch")
            window(K, side, x, z1 + 2.0, 3.0, 5.6, top="rect", head="pediment")
        window(K, PF["back"], 0, z_pod + 2.0, 3.0, 6.6, top="arch")
        window(K, PF["back"], 0, z1 + 2.0, 3.0, 5.6, top="rect", head="cornice")
    # banners hanging in the portico between the outer columns
    fb = Face((0, py1 - 2.6, 0), 0)
    for x in (-8.2, 8.2):
        banner(K, fb, x, z2 - 0.2, 2.4, 9.0, y=0.0, emblem="crown")
    # grand stairs down from the portico
    stairs(fp, Face((0, py1 + 0.5, 0), 0), 0, 25.0, z_pod, 3, tread=1.7, m=m)
    for sx in (-1, 1):
        bxs(tp, sx * 13.4 - 1.0, py1 - 0.5, -0.5, sx * 13.4 + 1.0, py1 + 5.6, z_pod + 1.2, bevel=0.1)
        urn(K("Gold"), (sx * 13.4, py1 + 4.6, z_pod + 1.2), 1.0)
        lamp_post(K, (sx * 13.4, py1 + 1.4, z_pod + 1.2), h=3.6)
    # garden: lawn, paths, fountain, parterre
    gy0, gy1 = -6.0, 32.0
    lawn(K, -27.4, gy0, 27.4, gy1 - 0.6)
    path(K, -3.0, py1 + 5.5, 3.0, gy1)
    paved_circle(K, (0, 18.0), 7.0)
    fountain(K, (0, 18.0, 0.3), r=4.4, tiers=2)
    col_round(m, 0, 18.0, 4.8, 0, 2.2)
    hp = K("Hedges")
    for sx in (-1, 1):
        for (ya, yb) in ((7.5, 14.5), (21.5, 29.0)):
            xa, xb = sx * 5.0, sx * 23.5
            x0, x1 = min(xa, xb), max(xa, xb)
            hedge(hp, x0, ya, x1, ya + 1.0, 1.4)
            hedge(hp, x0, yb - 1.0, x1, yb, 1.4)
            hedge(hp, x0, ya + 1.0, x0 + 1.0, yb - 1.0, 1.4)
            hedge(hp, x1 - 1.0, ya + 1.0, x1, yb - 1.0, 1.4)
            flower_bed(K("Flowers"), K("Flowers2"), x0 + 1.5, ya + 1.5, x1 - 1.5, yb - 1.5, 0.2, 18,
                       seed=int(ya * 3 + sx * 7))
            for cx_ in (x0 + 0.5, x1 - 0.5):
                topiary_ball(hp, (cx_, ya + 0.5, 2.3), 1.0, seed=int(cx_ * 5))
                topiary_ball(hp, (cx_, yb - 0.5, 2.3), 1.0, seed=int(cx_ * 7))
            col(m, x0, ya, 0, x1, yb, 1.6)
        topiary_cone(hp, (sx * 5.0, py1 + 6.6, 0.2), 1.1, 4.4)
    garden_enclosure(K, m, -27.5, 27.5, gy0, gy1 - 0.8, style="balustrade", gate=7.0, pier_top="urn",
                     gate_top="finial")
    # colliders: house
    col(m, -25.5, -32.5, -2, 25.5, -5.0, z_pod)
    col(m, -hx, cy - hy, z_pod, hx, cy + hy, z_ent)
    for px, py in pav:
        col(m, px - 4.5, py - 12.25, z_pod, px + 4.5, py + 12.25, 32.0)
    col_round(m, 0, cy, 9.8, z_ent, zd + 9.0)
    col_round(m, 0, cy, 4.0, zd + 9.0, zl + 7.0)
    for x in (-10.0, -6.4, -2.7, 2.7, 6.4, 10.0):
        col(m, x - 1.1, py1 - 1.9, z_pod, x + 1.1, py1 + 0.3, z2)
    col(m, -11.4, py0, z2, 11.4, py1 + 1.1, z2 + 9.0)
    for sx in (-1, 1):
        col(m, sx * 13.4 - 1.0, py1 - 0.5, 0, sx * 13.4 + 1.0, py1 + 5.6, z_pod + 3.0)
    return m


def noble_manor_b():
    """Towered chateau: steep slate roofs with dormers, four round corner towers with tall flared spires, a tall
    entrance pavilion with a balcony; a topiary walk and a knight statue behind iron railings."""
    m = G.Model("NobleManorB", "Building", meta=manor_meta())
    K = Kit(m, colors={"Curtains": ROYAL})
    cy, hx, hy = -19.0, 15.0, 8.0
    zb, z1, ze = 1.5, 12.0, 23.0
    fp, wp, tp, gp = K("Foundation"), K("Walls"), K("Trim"), K("Gold")
    bxs(fp, -hx - 0.6, cy - hy - 0.6, -2.0, hx + 0.6, cy + hy + 0.6, zb, bevel=0.15)
    bxs(wp, -hx, cy - hy, zb, hx, cy + hy, ze, bevel=0.12)
    band(tp, 0, cy, hx, hy, zb - 0.1, zb + 0.5, out=0.4, bevel=0.06)
    band(tp, 0, cy, hx, hy, z1 - 0.35, z1 + 0.35, out=0.3)
    cornice(tp, 0, cy, hx, hy, ze - 1.4, out=0.8, h=1.4)
    zr = hip_roof(K("Roof"), 0, cy, hx + 0.9, hy + 0.9, ze, 13.0, bands=4, ridge_part=K("RoofDark"))
    bxs(gp, -7.5, cy - 0.12, zr + 0.3, 7.5, cy + 0.12, zr + 0.75, bevel=0)
    for k in range(-5, 6):
        gp.cylinder(0.14, 0.0, (k * 1.4, cy, zr + 0.7), (k * 1.4, cy, zr + 1.6), segments=4)
    for sx in (-1, 1):
        finial(gp, (sx * 7.6, cy, zr + 0.2), 1.0)
        chimney(K, sx * 4.0, cy - 2.5, ze + 6.0, zr + 3.0, w=2.0, d=1.4)
    # four corner towers: big ones at the front, slimmer at the back
    towers = [((-hx, cy + hy), 4.6, 28.0, 22.0), ((hx, cy + hy), 4.6, 28.0, 22.0),
              ((-hx, cy - hy), 3.6, 25.0, 16.0), ((hx, cy - hy), 3.6, 25.0, 16.0)]
    for (tx, ty), r, zt, sh in towers:
        fp.cylinder(r + 0.5, r + 0.5, (tx, ty, -2.0), (tx, ty, zb), segments=16)
        wp.cylinder(r, r, (tx, ty, zb), (tx, ty, zt), segments=16)
        for zz in (z1,):
            tp.cylinder(r + 0.3, r + 0.3, (tx, ty, zz - 0.35), (tx, ty, zz + 0.35), segments=16)
        machicolations(K, (tx, ty), r, zt, n=16)
        cone_roof(K("Roof"), (tx, ty), r + 1.1, zt + 1.5, sh, bands=4, flare=0.45, segs=16)
        gp.lathe([(r + 1.15, 0.0), (r + 1.15, 0.3), (r + 0.9, 0.3)], (tx, ty, zt + 1.35), segments=16)
        finial(gp, (tx, ty, zt + 1.5 + sh - 0.3), 1.2)
        col_round(m, tx, ty, r + 0.5, -2.0, zt + 1.5)
        col_round(m, tx, ty, (r + 1.1) * 0.6, zt + 1.5, zt + 1.5 + sh * 0.5)
        sx = 1 if tx > 0 else -1
        front = ty > cy
        angs = (90 - 55 * sx, 90 - 125 * sx) if front else (-90 + 35 * sx,)
        levels = (zb + 2.0, z1 + 1.8) if front else (zb + 2.0, z1 + 1.8)
        for a in angs:
            for zz in levels:
                window(K, tower_face((tx, ty), r, a), 0, zz, 2.2, 5.0, top="arch", fw=0.35, depth=0.45)
            if front:
                window(K, tower_face((tx, ty), r, a), 0, 22.5, 1.8, 1.8, top="round", fw=0.3, depth=0.4,
                       mullion=False)
        if front:
            f = tower_face((tx, ty), r, 90)
            window(K, f, 0, zb + 2.0, 2.2, 5.0, top="arch", fw=0.35, depth=0.45)
            banner(K, f, 0, 25.5, 2.6, 8.5, y=0.35, cloth="BannersRed", emblem="crown")
    # entrance pavilion with a balcony and its own tall roof
    py1 = cy + hy + 2.0
    bxs(wp, -5.5, cy + hy - 4.0, zb, 5.5, py1, 27.0, bevel=0.12)
    quoins(tp, 0, cy + hy - 1.0, 5.5, 3.0, zb, 25.6, course=1.6)
    cornice(tp, 0, cy + hy - 1.0, 5.5, 3.0, 25.6, out=0.7, h=1.4)
    zp = hip_roof(K("Roof"), 0, cy + hy - 1.5, 6.4, 4.4, 27.0, 13.0, ridge=0.6, bands=4, ridge_part=K("RoofDark"))
    finial(gp, (0, cy + hy - 1.5, zp + 0.2), 1.3)
    fpv = Face((0, py1, 0), 0, 11)
    door(K, fpv, 0, zb, 4.6, 8.6, top="arch", keystone="Gold")
    for sg in (-1, 1):
        pilaster(fpv, tp, sg * 4.3, zb + 0.5, 25.6, w=1.2, d=0.4)
    fpv.boxs(tp, -3.6, 0, z1 - 0.1, 3.6, 2.0, z1 + 0.5, bevel=0.08)
    for x in (-2.8, -1.0, 1.0, 2.8):
        fpv.box(tp, (0.5, 1.2, 1.4), x, 0.6, z1 - 0.8, bevel=0.05)
    ip = K("Iron")
    for x in [G.lerp(-3.3, 3.3, i / 14) for i in range(15)]:
        fpv.cyl(ip, 0.07, 0.07, (x, 1.75, z1 + 0.5), (x, 1.75, z1 + 2.8), segments=5)
    fpv.boxs(ip, -3.4, 1.65, z1 + 2.7, 3.4, 1.85, z1 + 2.9, bevel=0)
    for sg in (-1, 1):
        fpv.cyl(ip, 0.07, 0.07, (sg * 3.4, 0.0, z1 + 2.8), (sg * 3.4, 1.75, z1 + 2.8), segments=5)
    window(K, fpv, 0, z1 + 0.6, 3.0, 7.4, top="arch", keystone="Gold", sill=False)
    window(K, fpv, 0, 21.6, 2.6, 2.6, top="round", mullion=False)
    sunburst(gp, fpv, 0, 22.9, 2.4, y=0.0, rays=16, th=0.2)
    # main block windows
    F = faces(0, cy, hx, hy)
    for x in (-8.0, 8.0):
        window(K, F["front"], x, zb + 2.0, 3.0, 6.6, top="segment", keystone="Gold")
        window(K, F["front"], x, z1 + 2.0, 3.0, 6.0, top="rect", head="cornice")
    for x in (-7.5, -2.5, 2.5, 7.5):
        window(K, F["back"], x, zb + 2.0, 3.0, 6.6, top="segment")
        window(K, F["back"], x, z1 + 2.0, 3.0, 6.0, top="rect", head="cornice")
    for s in ("left", "right"):
        window(K, F[s], 0, zb + 2.0, 3.0, 6.6, top="segment")
        window(K, F[s], 0, z1 + 2.0, 3.0, 6.0, top="rect", head="cornice")
    # dormers on both roof slopes
    for x in (-8.5, 8.5):
        dormer(K, Face((x, cy + hy - 0.4, 0), 0), 0, ze + 1.2, w=3.2, h=4.4, curtain="Curtains")
    for x in (-6.0, 6.0):
        dormer(K, Face((x, cy - hy + 0.4, 0), 180), 0, ze + 1.2, w=3.2, h=4.4, curtain="Curtains")
    # front steps with urns
    stairs(fp, Face((0, py1, 0), 0), 0, 9.0, zb, 2, tread=1.6, m=m)
    for sx in (-1, 1):
        bxs(tp, sx * 5.2 - 0.8, py1, -0.4, sx * 5.2 + 0.8, py1 + 3.4, zb + 0.9, bevel=0.08)
        urn(gp, (sx * 5.2, py1 + 2.4, zb + 0.9), 0.9)
    # garden: knight statue in a round court, topiary walk, flower beds, trees
    gy0, gy1 = -9.0, 29.4
    lawn(K, -25.4, gy0, 25.4, gy1 - 0.4)
    path(K, -2.5, py1 + 3.0, 2.5, gy1)
    paved_circle(K, (0, 12.0), 6.0)
    plinth_statue(K, m, (0, 12.0, 0.3), yaw=0, s=1.0, pose="sword", h=2.8, w=2.6)
    hp = K("Hedges")
    for i, a in enumerate(angles(0, TAU, 12)[:-1]):
        if i % 3 == 1:
            continue
        p = V(math.cos(a) * 4.6, 12 + math.sin(a) * 4.6, 0)
        if abs(p.x) < 2.0:
            continue
        topiary_ball(hp, p + V(0, 0, 1.0), 0.8, seed=i)
    for sx in (-1, 1):
        for y in (-1.0, 4.0, 20.0, 25.0):
            K("Pots").lathe([(0.0, 0.0), (0.7, 0.0), (0.9, 0.9), (0.95, 1.05), (0.0, 1.05)], (sx * 4.0, y, 0.2),
                            segments=10)
            topiary_cone(hp, (sx * 4.0, y, 1.2), 1.0, 4.0)
            col(m, sx * 4.0 - 0.9, y - 0.9, 0, sx * 4.0 + 0.9, y + 0.9, 4.5)
        for (ya, yb) in ((0.0, 9.0), (16.0, 25.0)):
            xa, xb = sx * 7.5, sx * 21.0
            x0, x1 = min(xa, xb), max(xa, xb)
            hedge(hp, x0, ya, x1, ya + 0.8, 1.0)
            hedge(hp, x0, yb - 0.8, x1, yb, 1.0)
            hedge(hp, x0, ya + 0.8, x0 + 0.8, yb - 0.8, 1.0)
            hedge(hp, x1 - 0.8, ya + 0.8, x1, yb - 0.8, 1.0)
            flower_bed(K("Flowers"), K("Flowers2"), x0 + 1.2, ya + 1.2, x1 - 1.2, yb - 1.2, 0.2, 14,
                       seed=int(ya + sx * 5))
            col(m, x0, ya, 0, x1, yb, 1.2)
        tree(K("Wood"), hp, (sx * 23.0, 27.0, 0.2), h=7.5, r=2.4, seed=3 + sx)
        col(m, sx * 23.0 - 0.5, 26.5, 0, sx * 23.0 + 0.5, 27.5, 6)
    garden_enclosure(K, m, -25.5, 25.5, gy0, gy1, style="iron", gate=7.0, pier_top="ball", gate_top="lamp")
    col(m, -hx - 0.6, cy - hy - 0.6, -2.0, hx + 0.6, cy + hy + 0.6, ze)
    col_gable(m, 0, cy, hx + 0.9, hy + 0.9, ze, 13.0)
    col(m, -5.5, cy + hy - 4.0, zb, 5.5, py1, 27.0)
    col_gable(m, 0, cy + hy - 1.5, 6.4, 4.4, 27.0, 13.0)
    for sx in (-1, 1):
        col(m, sx * 5.2 - 0.8, py1, 0, sx * 5.2 + 0.8, py1 + 3.4, zb + 2.5)
    return m


def noble_manor_c():
    """Palladian villa: a long raised piano nobile behind a full-width ionic colonnade with a terrace on top, an
    imperial double staircase with a grotto fountain, low hipped roof with a gold-domed belvedere, and a long
    reflecting pool lined with statues behind a panelled garden wall."""
    m = G.Model("NobleManorC", "Building", meta=manor_meta())
    K = Kit(m, colors={"Curtains": (182, 138, 50), "Banners": ROYAL})
    cy, hx, hy = -18.0, 25.0, 8.0
    zb, z1, ze = 5.0, 16.0, 23.5
    fp, wp, tp, gp = K("Foundation"), K("Walls"), K("Trim"), K("Gold")
    w2 = K("Walls2")
    bxs(fp, -hx - 0.5, cy - hy - 0.5, -2.0, hx + 0.5, cy + hy + 0.5, 0.6, bevel=0.12)
    for i in range(4):  # rusticated basement courses
        z0 = 0.6 + i * 1.1
        g = 0.0 if i % 2 == 0 else 0.1
        bxs(w2, -hx - 0.3 + g, cy - hy - 0.3 + g, z0, hx + 0.3 - g, cy + hy + 0.3 - g, z0 + 1.0, bevel=0.12)
    bxs(wp, -hx, cy - hy, zb, hx, cy + hy, ze, bevel=0.12)
    band(tp, 0, cy, hx, hy, zb - 0.1, zb + 0.4, out=0.45, bevel=0.06)
    band(tp, 0, cy, hx, hy, z1 + 1.0, z1 + 1.6, out=0.3)
    cornice(tp, 0, cy, hx, hy, ze - 1.6, out=0.9, h=1.6)
    for k in range(int(2 * hx / 1.0)):  # dentils under the front cornice
        x = -hx + 0.5 + k * 1.0
        bxs(tp, x - 0.25, cy + hy, ze - 2.1, x + 0.25, cy + hy + 0.45, ze - 1.6, bevel=0)
    zr = hip_roof(K("Roof"), 0, cy, hx + 1.0, hy + 1.0, ze, 6.5, bands=3, ridge_part=K("RoofDark"))
    for sx in (-1, 1):
        chimney(K, sx * 15.0, cy - 2.0, ze + 2.0, zr + 2.6)
    # belvedere: octagonal drum with arched windows and a gold dome
    bc = (0.0, cy)
    zc = zr - 1.0
    wp.lathe([(4.0, 0.0), (4.0, 5.2)], (0, cy, zc), segments=8, roll=22.5)
    for k in range(8):
        a = 22.5 + 45 * k
        f = tower_face(bc, 4.0 * math.cos(math.radians(22.5)), a + 22.5)
        window(K, f, 0, zc + 1.0, 1.6, 3.4, top="arch", curtain=None, fw=0.25, depth=0.3, sill=False)
    tp.lathe([(4.5, 0.0), (4.5, 0.5), (4.9, 0.8), (4.9, 1.1), (3.0, 1.1)], (0, cy, zc + 5.2), segments=8, roll=22.5)
    dome(gp, bc, 4.2, 4.0, zc + 6.3, segs=16, rings=6)
    tp.lathe([(1.0, 0.0), (1.0, 1.2), (0.6, 1.2)], (0, cy, zc + 10.1), segments=8)
    finial(gp, (0, cy, zc + 11.2), 1.0)
    col_round(m, 0, cy, 4.4, ze, zc + 10.0)
    # full-width colonnade with a terrace on top
    yc0, yc1 = cy + hy, -4.6
    bxs(fp, -hx + 0.6, yc0 - 0.5, -2.0, hx - 0.6, yc1, zb, bevel=0.12)
    for i in range(4):
        z0 = 0.6 + i * 1.1
        g = 0.0 if i % 2 == 0 else 0.1
        bxs(w2, -hx + 0.8 + g, yc0, z0, hx - 0.8 - g, yc1 + 0.3 - g, z0 + 1.0, bevel=0.12)
    xs = [G.lerp(-23.6, 23.6, i / 9) for i in range(10)]
    for x in xs:
        column(K("Columns"), tp, (x, yc1 - 0.8, zb), z1 - zb, 0.62, order="ionic", segs=12)
        col(m, x - 0.8, yc1 - 1.6, zb, x + 0.8, yc1, z1)
    bxs(tp, -24.4, yc0, z1, 24.4, yc1 + 0.1, z1 + 0.8, bevel=0.06)
    bxs(w2, -24.2, yc0, z1 + 0.8, 24.2, yc1 - 0.1, z1 + 1.5, bevel=0.05)
    bxs(gp, -24.2, yc1 - 0.2, z1 + 1.0, 24.2, yc1 - 0.05, z1 + 1.3, bevel=0)
    bxs(tp, -24.8, yc0, z1 + 1.5, 24.8, yc1 + 0.4, z1 + 2.1, bevel=0.08)
    baluster_line(tp, K("Balusters"), (-24.2, yc1 - 0.1), (24.2, yc1 - 0.1), z1 + 2.1, h=2.2, depth=0.7)
    for sx in (-1, 1):
        baluster_line(tp, K("Balusters"), (sx * 24.2, yc0 + 0.3), (sx * 24.2, yc1 - 0.1), z1 + 2.1, h=2.2,
                      depth=0.7)
        urn(gp, (sx * 24.2, yc1 - 0.1, z1 + 4.65), 0.9)
    col(m, -24.8, yc0, z1, 24.8, yc1 + 0.4, z1 + 4.3)
    # pedimented frontispiece rising above the cornice
    fpd = Face((0, cy + hy + 1.0, 0), 0, 18)
    fpd.boxs(wp, -9.0, -1.0, z1 + 2.0, 9.0, 0.0, ze, bevel=0.08)
    pediment(K, fpd, 0, ze + 0.2, 18.0, 5.0, depth=1.6, y0=0.2, emblem="crown")
    for sg in (-1, 1):
        pilaster(fpd, tp, sg * 8.4, z1 + 2.1, ze - 0.2, w=1.0, d=0.3)
    # windows
    F = faces(0, cy, hx, hy)
    bays = [(xs[i] + xs[i + 1]) / 2 for i in range(9)]
    for i, x in enumerate(bays):
        if i == 4:
            door(K, F["front"], x, zb, 3.8, 8.6, top="arch", keystone="Gold")
        else:
            window(K, F["front"], x, zb + 1.2, 2.8, 7.4, top="arch", keystone=None, head=None)
        window(K, F["front"], x, z1 + 2.6, 2.4, 3.2, top="rect", mullion=True, sill=False, fw=0.35,
               curtain="Curtains")
    for x in [G.lerp(-20, 20, i / 6) for i in range(7)]:
        window(K, F["back"], x, zb + 1.2, 2.8, 7.4, top="arch")
        window(K, F["back"], x, z1 + 2.6, 2.4, 3.2, top="rect", sill=False)
        window(K, F["back"], x, 1.4, 2.2, 2.4, top="rect", curtain=None, bars=True, sill=False, fw=0.3)
    for s in ("left", "right"):
        for y in (-4.0, 4.0):
            window(K, F[s], y, zb + 1.2, 2.8, 7.4, top="arch", head="cornice")
            window(K, F[s], y, z1 + 2.6, 2.4, 3.2, top="rect", sill=False)
    # imperial double staircase meeting at a landing, with a grotto fountain beneath
    ly0, ly1 = yc1, -1.0
    bxs(fp, -4.5, ly0 - 0.2, -2.0, 4.5, ly1, zb, bevel=0.1)
    col(m, -4.5, ly0, -1.0, 4.5, ly1, zb)
    for sx in (-1, 1):
        flight(fp, m, sx * 15.0, sx * 4.5, ly0, ly1, 0.0, zb, 5)
        slope_rail(tp, K("Balusters"), (sx * 15.0, ly1 - 0.35, 0.4), (sx * 4.9, ly1 - 0.35, zb), h=2.2)
    baluster_line(tp, K("Balusters"), (-4.5, ly1 - 0.35), (4.5, ly1 - 0.35), zb, h=2.2, depth=0.7)
    fg = Face((0, ly1, 0), 0, 9)
    fg.boxs(tp, -3.0, 0.0, 0.0, 3.0, 0.4, 4.2, bevel=0.08)
    arch_frame(fg, tp, 0, 2.2, 1.6, "arch", 0.35, 0.35, y0=0.3, n=8)
    gp.ball(0.55, fg.p(0, 0.75, 2.7), segments=10, rings=7)
    gp.torus(0.55, 0.16, fg.p(0, 0.6, 2.7), r=fg.rot(90, 0, 0), segments=12, sides=5)
    K("Spray").tube([fg.p(0, 1.0, 2.5), fg.p(0, 1.6, 2.1), fg.p(0, 1.9, 1.3)], [0.12, 0.13, 0.12], segments=5)
    K("GardenStone").lathe([(0.0, 0.0), (2.4, 0.0), (2.4, 1.0), (1.9, 1.0), (1.9, 0.4), (0.0, 0.4)],
                           fg.p(0, 0.6, 0.0), segments=16, scale=(1, 0.55))
    K("Water").lathe([(0.0, 0.0), (1.9, 0.0), (1.9, 0.45), (0.0, 0.45)], fg.p(0, 0.6, 0.4), segments=16,
                     scale=(1, 0.55))
    # garden: reflecting pool with jets and statues, hedges and trees
    gy0, gy1 = -2.0, 28.6
    lawn(K, -29.4, gy0, 29.4, gy1 - 0.4)
    path(K, -6.5, 0.0, 6.5, 27.0)
    path(K, -2.5, 27.0, 2.5, gy1)
    gs = K("GardenStone")
    px0, px1, py0_, py1_ = -3.4, 3.4, 4.0, 24.0
    bxs(gs, px0, py0_, -0.3, px1, py1_, 0.2, bevel=0)
    for (a, b, c, d) in ((px0 - 0.7, py0_ - 0.7, px1 + 0.7, py0_), (px0 - 0.7, py1_, px1 + 0.7, py1_ + 0.7),
                         (px0 - 0.7, py0_, px0, py1_), (px1, py0_, px1 + 0.7, py1_)):
        bxs(gs, a, b, -0.2, c, d, 0.95, bevel=0.1)
    bxs(K("Water"), px0, py0_, 0.2, px1, py1_, 0.7, bevel=0)
    for y in (8.0, 14.0, 20.0):
        K("Spray").tube([V(0, y, 0.6), V(0, y, 2.2), V(0, y, 3.6)], [0.3, 0.2, 0.06], segments=6)
        K("Spray").torus(0.6, 0.12, (0, y, 0.72), segments=10, sides=4)
        gs.lathe([(0.0, 0.0), (0.5, 0.0), (0.35, 0.3), (0.0, 0.35)], (0, y, 0.45), segments=8)
    col(m, px0 - 0.6, py0_ - 0.6, 0, px1 + 0.6, py1_ + 0.6, 1.0)
    plinth_statue(K, m, (0, 26.0, 0.3), yaw=0, s=0.9, pose="orb", h=2.0, w=2.2)
    for sx in (-1, 1):
        for i, y in enumerate((9.0, 19.0)):
            plinth_statue(K, m, (sx * 8.0, y, 0.3), yaw=-90 * sx, s=0.75, pose="sword" if i % 2 else "orb",
                          h=1.8, w=1.8)
        hp = K("Hedges")
        hedge(hp, sx * 11.0 - 0.6, 1.0, sx * 11.0 + 0.6, 26.0, 1.6)
        col(m, sx * 11.0 - 0.6, 1.0, 0, sx * 11.0 + 0.6, 26.0, 1.8)
        for y in (1.0, 9.33, 17.66, 26.0):
            topiary_cone(hp, (sx * 11.0, y, 1.6), 0.9, 3.2)
        for (x, y) in ((sx * 21.0, 6.0), (sx * 21.0, 19.0)):
            tree(K("Wood"), hp, (x, y, 0.2), h=8.0, r=2.8, seed=int(x + y))
            col(m, x - 0.5, y - 0.5, 0, x + 0.5, y + 0.5, 6)
        flower_bed(K("Flowers"), K("Flowers2"), sx * 13.0, 3.0, sx * 26.0, 25.0, 0.2, 16, seed=int(sx * 9))
    garden_enclosure(K, m, -29.5, 29.5, gy0, gy1, style="wall", gate=7.0, pier_top="ball", gate_top="urn")
    col(m, -hx - 0.5, cy - hy - 0.5, -2.0, hx + 0.5, cy + hy + 0.5, ze)
    col_gable(m, 0, cy, hx + 1.0, hy + 1.0, ze, 6.5)
    col(m, -hx + 0.6, yc0, -2.0, hx - 0.6, yc1, zb)
    return m


def noble_manor_d():
    """Terraced mansion: three storeys stepping back into roof terraces with planters, a pergola and small trees,
    twin grand stairs rising from the garden to the first terrace, a porch below, and a lily pond with a statue
    behind a clipped hedge wall."""
    m = G.Model("NobleManorD", "Building", meta=manor_meta())
    K = Kit(m, colors={"Curtains": CRIMSON, "Banners": ROYAL})
    fp, wp, tp, gp = K("Foundation"), K("Walls"), K("Trim"), K("Gold")
    hp = K("Hedges")
    blocks = [(0.0, -17.0, 24.0, 12.0, 0.6, 12.0), (0.0, -21.5, 17.0, 7.5, 12.0, 23.0),
              (0.0, -24.5, 9.0, 4.5, 23.0, 33.0)]
    bxs(fp, -24.6, -29.6, -2.0, 24.6, -4.4, 0.6, bevel=0.12)
    for i, (cx, cy, hx, hy, z0, z1) in enumerate(blocks):
        bxs(wp, cx - hx, cy - hy, z0, cx + hx, cy + hy, z1, bevel=0.12)
        cornice(tp, cx, cy, hx, hy, z1 - 1.3, out=0.7, h=1.3)
        if i < 2:
            bxs(K("RoofDark"), cx - hx + 0.3, cy - hy + 0.3, z1 - 0.2, cx + hx - 0.3, cy + hy - 0.3, z1 + 0.05,
                bevel=0)
            balustrade_rect(tp, K("Balusters"), cx, cy, hx + 0.2, hy + 0.2, z1, h=2.2, depth=0.7,
                            skip=("back", "front") if i == 0 else ("back",))
            if i == 0:  # leave the tops of the twin stairs open
                yf = cy + hy - 0.15
                for a_, b_ in ((-23.85, -19.6), (-14.4, 14.4), (19.6, 23.85)):
                    baluster_line(tp, K("Balusters"), (a_, yf), (b_, yf), z1, h=2.2, depth=0.7)
        quoins(K("Walls2"), cx, cy, hx, hy, z0, z1 - 1.3, course=1.8, out=0.12)
    # top block: hipped roof with a gold lantern
    cx, cy, hx, hy, z0, z1 = blocks[2]
    zr = hip_roof(K("Roof"), cx, cy, hx + 0.9, hy + 0.9, z1, 6.0, bands=3, ridge_part=K("RoofDark"))
    tp.lathe([(1.4, 0.0), (1.4, 1.6), (1.7, 1.8), (0.0, 1.8)], (0, cy, zr - 0.6), segments=8)
    dome(gp, (0, cy), 1.5, 1.8, zr + 1.2, segs=12, rings=5)
    finial(gp, (0, cy, zr + 2.9), 0.8)
    for sx in (-1, 1):
        chimney(K, sx * 6.5, cy - 1.5, z1, zr + 1.0, w=1.8, d=1.2)
    # windows on every block
    for i, (cx, cy, hx, hy, z0, z1) in enumerate(blocks):
        F = faces(cx, cy, hx, hy)
        zw = z0 + 1.6 if i else 2.4
        hw = 7.0 if i < 2 else 6.0
        if i == 0:
            fxs = (-21.0, -6.0, 6.0, 21.0)
        elif i == 1:
            fxs = (-13.5, -8.0, -3.0, 3.0, 8.0, 13.5)
        else:
            fxs = (-5.5, 5.5)
        for x in fxs:
            window(K, F["front"], x, zw, 2.8, hw, top="arch" if i != 1 else "rect",
                   head="pediment" if i == 1 else None, keystone="Gold" if i != 1 else None)
        nb = {0: 7, 1: 5, 2: 3}[i]
        for x in spread(2 * hx, nb, 4.0):
            window(K, F["back"], x, zw, 2.8, hw, top="rect", head="cornice")
        for s in ("left", "right"):
            for y in spread(2 * hy, {0: 3, 1: 2, 2: 1}[i], 4.5):
                window(K, F[s], y, zw, 2.8, hw, top="arch" if i != 1 else "rect")
        if i == 2:
            window(K, F["front"], 0, zw, 3.2, 7.0, top="arch", keystone="Gold", sill=False)
            F["front"].boxs(tp, -2.6, 0, zw - 0.6, 2.6, 1.6, zw - 0.1, bevel=0.06)
            baluster_line(tp, K("Balusters"), F["front"].p(-2.4, 1.3).xy, F["front"].p(2.4, 1.3).xy, zw - 0.1,
                          h=1.8, depth=0.4, posts=False)
    # main door and porch under a balcony
    ff = faces(*blocks[0][:4])["front"]
    door(K, ff, 0, 0.6, 4.4, 8.2, top="arch", keystone="Gold")
    ff.boxs(tp, -4.6, 0, 9.6, 4.6, 3.6, 10.4, bevel=0.08)
    for sg in (-1, 1):
        column(K("Columns"), tp, ff.p(sg * 3.8, 2.9, 0.6), 9.0, 0.5, order="doric", segs=12)
        col(m, *ff.p(sg * 3.8 - 0.7, 2.2, 0), *ff.p(sg * 3.8 + 0.7, 3.6, 9.6))
    baluster_line(tp, K("Balusters"), ff.p(-4.4, 3.25).xy, ff.p(4.4, 3.25).xy, 10.4, h=1.8, depth=0.5,
                  posts=True, post_w=0.8)
    banner(K, ff, -11.0, 11.0, 2.6, 7.5, y=0.35, emblem="crown")
    banner(K, ff, 11.0, 11.0, 2.6, 7.5, y=0.35, emblem="crown")
    # twin grand stairs from the garden up to the first terrace
    for sx in (-1, 1):
        xa, xb = sx * 15.0, sx * 19.0
        x0, x1 = min(xa, xb), max(xa, xb)
        flight(fp, m, 12.6, -4.4, x0, x1, 0.0, 12.0, 12, axis="y")
        bxs(fp, x0, -4.4, -2.0, x1, -3.6, 12.0, bevel=0.1)
        for xr in (x0 - 0.35, x1 + 0.35):
            slope_rail(tp, K("Balusters"), (xr, 12.6, 0.4), (xr, -3.9, 12.0), h=2.2, depth=0.6)
        for k in range(3):  # arched niches in the stair walls
            y = 8.0 - k * 4.2
            zt = 12.0 * (12.6 - y) / 17.0
            if zt > 4.0:
                f = Face((sx * (19.0 if sx > 0 else 19.0), y, 0), -90 if sx > 0 else 90)
                window(K, f, 0, 0.8, 1.8, min(zt - 1.6, 3.8), top="arch", curtain=None, mullion=False, sill=False,
                       fw=0.3)
    # terraces: planters, small trees and a pergola
    for x in (-21.0, -12.0, 12.0, 21.0):
        planter(K("GardenStone"), hp, (x, -6.2, 12.0), w=1.8, h=1.0)
    for x in (-15.0, -6.0, 6.0, 15.0):
        planter(K("GardenStone"), hp, (x, -15.4, 23.0), w=1.6, h=0.9)
    for sx in (-1, 1):
        K("Pots").lathe([(0.0, 0.0), (1.2, 0.0), (1.5, 1.2), (0.0, 1.2)], (sx * 20.0, -11.0, 12.0), segments=10)
        tree(K("Wood"), hp, (sx * 20.0, -11.0, 13.2), h=5.5, r=2.0, seed=7 + sx)
    pergola(K, -10.0, -12.8, 10.0, -7.2, 12.0, h=4.8, nx=5, ny=2)
    # garden
    gy0, gy1 = -4.4, 31.6
    lawn(K, -27.4, gy0, 27.4, gy1 - 0.4)
    path(K, -2.5, -1.0, 2.5, gy1)
    for sx in (-1, 1):
        path(K, min(sx * 14.6, sx * 19.4), 12.6, max(sx * 14.6, sx * 19.4), 15.6)
        path(K, min(sx * 2.5, sx * 19.4), 15.6, max(sx * 2.5, sx * 19.4), 18.4)
    pond(K, (0, 22.0, 0.0), 6.0, 4.2, lilies=7, seed=4)
    plinth_statue(K, m, (0, 22.0, 0.9), yaw=0, s=0.85, pose="orb", h=1.6, w=1.6)
    col_round(m, 0, 22.0, 4.5, 0, 1.2)
    for sx in (-1, 1):
        for y in (3.0, 8.0):
            planter(K("GardenStone"), hp, (sx * 4.2, y, 0.2), w=1.6, h=1.0)
        for (ya, yb) in ((20.0, 29.5),):
            xa, xb = sx * 9.0, sx * 25.0
            x0, x1 = min(xa, xb), max(xa, xb)
            hedge(hp, x0, ya, x1, ya + 0.8, 1.0)
            hedge(hp, x0, yb - 0.8, x1, yb, 1.0)
            hedge(hp, x0, ya + 0.8, x0 + 0.8, yb - 0.8, 1.0)
            flower_bed(K("Flowers"), K("Flowers2"), x0 + 1.2, ya + 1.2, x1 - 0.4, yb - 1.2, 0.2, 14,
                       seed=int(sx * 11))
            topiary_ball(hp, (sx * 9.4, ya + 0.4, 1.9), 0.9, seed=2)
            topiary_ball(hp, (sx * 9.4, yb - 0.4, 1.9), 0.9, seed=3)
        tree(K("Wood"), hp, (sx * 23.5, 3.5, 0.2), h=7.0, r=2.6, seed=5 + sx)
        col(m, sx * 23.5 - 0.5, 3.0, 0, sx * 23.5 + 0.5, 4.0, 6)
    garden_enclosure(K, m, -27.5, 27.5, gy0, gy1, style="hedgewall", gate=7.0, pier_top="ball", gate_top="lamp")
    for cx, cy, hx, hy, z0, z1 in blocks:
        col(m, cx - hx, cy - hy, z0 if z0 > 1 else -2.0, cx + hx, cy + hy, z1)
    col_gable(m, 0, blocks[2][1], blocks[2][2] + 0.9, blocks[2][3] + 0.9, 33.0, 6.0)
    for a_, b_ in ((-24.2, -19.6), (-14.4, 14.4), (19.6, 24.2)):  # terrace balustrades
        col(m, a_, -5.6, 12.0, b_, -4.8, 14.6)
    for (cx, cy, hx, hy, z0, z1) in blocks[:2]:
        for sx in (-1, 1):
            col(m, cx + sx * (hx + 0.2) - 0.4, cy - hy, z1, cx + sx * (hx + 0.2) + 0.4, cy + hy + 0.2, z1 + 2.6)
    col(m, -17.2, -14.4, 23.0, 17.2, -13.6, 25.6)
    return m


def noble_manor_e():
    """Gothic manor: asymmetric, with a tall square tower and needle spire, steep cross gables with pinnacles,
    lancet windows, buttresses and an oriel; a rose garden round a knight statue behind spiked iron railings."""
    m = G.Model("NobleManorE", "Building", meta=manor_meta())
    K = Kit(m, colors={"Walls": (212, 206, 196), "Roof": (52, 68, 102), "Curtains": CRIMSON})
    fp, wp, tp, gp, ip = K("Foundation"), K("Walls"), K("Trim"), K("Gold"), K("Iron")
    rp = K("Roof")
    zb, z1, ze = 0.8, 8.4, 15.5
    # main hall (ridge along x)
    mcx, mcy, mhx, mhy = 1.0, -19.0, 13.0, 6.0
    bxs(fp, mcx - mhx - 0.5, mcy - mhy - 0.5, -2.0, mcx + mhx + 0.5, mcy + mhy + 0.5, zb, bevel=0.12)
    bxs(wp, mcx - mhx, mcy - mhy, zb, mcx + mhx, mcy + mhy, ze, bevel=0.1)
    band(tp, mcx, mcy, mhx, mhy, z1 - 0.3, z1 + 0.3, out=0.25)
    band(tp, mcx, mcy, mhx, mhy, ze - 0.6, ze, out=0.45)
    gable_roof(rp, mcx, mcy, mhx + 0.8, mhy + 1.0, ze, 11.5, axis="x", bands=4, ridge_part=ip)
    for sx in (-1, 1):
        f = Face((mcx + sx * mhx, mcy, 0), -90 * sx)
        gable_wall(wp, f, 0, ze, 2 * mhy, 11.0, th=1.0)
    # front wing with a cross gable (ridge along y)
    wcx, wcy, whx, why = 8.0, -9.5, 5.0, 3.5
    bxs(fp, wcx - whx - 0.5, wcy - why - 2.0, -2.0, wcx + whx + 0.5, wcy + why + 0.5, zb, bevel=0.12)
    bxs(wp, wcx - whx, wcy - why - 2.0, zb, wcx + whx, wcy + why, ze, bevel=0.1)
    band(tp, wcx, wcy - 1.0, whx, why + 1.0, z1 - 0.3, z1 + 0.3, out=0.25)
    gable_roof(rp, wcx, wcy - 2.0, whx + 0.9, why + 3.0, ze, 11.0, axis="y", bands=4, ridge_part=ip)
    fw_ = Face((wcx, wcy + why, 0), 0, 2 * whx)
    gable_wall(wp, fw_, 0, ze, 2 * whx, 10.6, th=1.0)
    fw_.box(tp, (0.9, 0.9, 2.6), 0, -0.2, ze + 11.0, bevel=0.05)
    finial(gp, fw_.p(0, -0.2, ze + 12.3), 0.8)
    # oriel window on the wing front
    fw_.boxs(wp, -2.6, 0, z1 + 0.4, 2.6, 1.8, ze - 1.4, bevel=0.08)
    fw_.boxs(tp, -2.9, -0.1, ze - 1.4, 2.9, 2.1, ze - 0.9, bevel=0.06)
    poly(rp, [fw_.p(-3.0, -0.1, ze - 0.9), fw_.p(3.0, -0.1, ze - 0.9), fw_.p(3.0, 2.2, ze - 0.9),
              fw_.p(-3.0, 2.2, ze - 0.9), fw_.p(-1.0, 0.2, ze + 1.6), fw_.p(1.0, 0.2, ze + 1.6)],
         [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)])
    for k, zz in enumerate((z1 - 0.6, z1 - 1.6, z1 - 2.6)):
        w = 5.0 - k * 1.4
        fw_.boxs(tp, -w / 2, 0, zz, w / 2, 1.8 - k * 0.5, zz + 1.0, bevel=0.06)
    fo = Face(fw_.p(0, 1.8, 0), 0)
    for x in (-1.4, 1.4):
        window(K, fo, x, z1 + 1.4, 1.8, 4.2, top="pointed", fw=0.3, depth=0.35, sill=False)
    window(K, fw_, 0, zb + 1.6, 3.4, 5.4, top="pointed", head=None)
    window(K, fw_, 0, ze + 3.2, 2.0, 4.0, top="pointed", fw=0.3)
    # the tower
    tcx, tcy, th_ = -11.0, -10.0, 4.5
    zt = 34.0
    bxs(fp, tcx - th_ - 0.6, tcy - th_ - 0.6, -2.0, tcx + th_ + 0.6, tcy + th_ + 0.6, zb + 0.6, bevel=0.12)
    bxs(wp, tcx - th_, tcy - th_, zb, tcx + th_, tcy + th_, zt, bevel=0.1)
    for zz in (z1, ze + 1.0, 26.0):
        band(tp, tcx, tcy, th_, th_, zz - 0.3, zz + 0.3, out=0.25)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = tcx + sx * (th_ - 0.2), tcy + sy * (th_ - 0.2)
            for k, (z0, z1b, o) in enumerate(((0.0, 12.0, 1.3), (12.0, 22.0, 0.95), (22.0, 30.0, 0.6))):
                bxs(K("Walls2"), x + sx * 0.0 - o, y - o, z0, x + o, y + o, z1b, bevel=0.1)
                poly(K("Walls2"), [(x - o, y - o, z1b), (x + o, y - o, z1b), (x + o, y + o, z1b), (x - o, y + o, z1b),
                                   (x - o * 0.5, y - o * 0.5, z1b + 0.9), (x + o * 0.5, y - o * 0.5, z1b + 0.9),
                                   (x + o * 0.5, y + o * 0.5, z1b + 0.9), (x - o * 0.5, y + o * 0.5, z1b + 0.9)],
                     [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    # corbel table, battlement and pinnacles
    band(tp, tcx, tcy, th_, th_, zt - 0.6, zt + 0.3, out=0.6)
    merlons(tp, tcx, tcy, th_ + 0.5, th_ + 0.5, zt + 0.3, h=1.4, w=1.2, gap=0.9, th=0.7)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = tcx + sx * (th_ + 0.1), tcy + sy * (th_ + 0.1)
            bxs(tp, x - 0.6, y - 0.6, zt + 0.3, x + 0.6, y + 0.6, zt + 2.6, bevel=0.06)
            tp.lathe([(0.75, 0.0), (0.0, 3.2)], (x, y, zt + 2.6), segments=4, roll=45)
            finial(gp, (x, y, zt + 5.6), 0.5)
    cone_roof(rp, (tcx, tcy), th_ * 1.02, zt + 0.3, 24.0, bands=5, lip=0.25, segs=8, flare=0.1, roll=22.5)
    finial(gp, (tcx, tcy, zt + 24.0), 1.5)
    for a in (0, 90, 180, 270):  # lucarnes on the spire
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        p = V(tcx, tcy, zt + 5.0) + d * 4.1
        f = Face((p.x, p.y, 0), a - 90)
        f.boxs(wp, -0.9, -1.6, zt + 4.0, 0.9, 0.0, zt + 6.6, bevel=0.06)
        poly(rp, [f.p(-1.15, 0.3, zt + 6.6), f.p(1.15, 0.3, zt + 6.6), f.p(0, 0.3, zt + 8.0),
                  f.p(-1.15, -1.8, zt + 6.6), f.p(1.15, -1.8, zt + 6.6), f.p(0, -1.8, zt + 8.0)],
             [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
        window(K, f, 0, zt + 4.3, 1.0, 2.0, top="pointed", curtain=None, mullion=False, sill=False, fw=0.2,
               depth=0.25)
    T = faces(tcx, tcy, th_, th_)
    door(K, T["front"], 0, zb, 4.0, 8.0, top="pointed", keystone="Gold")
    T["front"].boxs(tp, -3.2, 0, zb + 8.6, 3.2, 0.6, zb + 9.2, bevel=0.06)
    window(K, T["front"], 0, 12.6, 2.4, 6.4, top="pointed")
    for s in ("front", "left", "back", "right"):
        window(K, T[s], 0, 27.0, 2.6, 5.4, top="pointed", curtain=None, mullion=True, sill=True)
        if s != "front":
            window(K, T[s], 0, 12.6, 2.2, 6.0, top="pointed")
    window(K, T["front"], 0, 20.2, 2.4, 2.4, top="round")
    T["front"].tube(gp, [(math.cos(a) * 1.55, 0.35, 21.4 + math.sin(a) * 1.55) for a in angles(0, TAU, 16)], 0.12,
                    segments=5)
    # main hall windows and buttresses
    F = faces(mcx, mcy, mhx, mhy)
    for x in (-3.2, 1.5):
        window(K, F["front"], x, zb + 1.6, 2.4, 5.6, top="pointed")
        window(K, F["front"], x, z1 + 1.2, 2.4, 5.0, top="pointed")
    for x in (-9.0, -4.5, 0.0, 4.5, 9.0):
        window(K, F["back"], x, zb + 1.6, 2.4, 5.6, top="pointed")
        window(K, F["back"], x, z1 + 1.2, 2.4, 5.0, top="pointed")
    for x in (-11.2, -6.75, -2.25, 2.25, 6.75, 11.2):
        bf = F["back"]
        for k, (z0, z1b, o) in enumerate(((0.0, 7.0, 1.6), (7.0, 12.5, 1.0))):
            bf.boxs(K("Walls2"), x - 0.55, 0, z0, x + 0.55, o, z1b, bevel=0.08)
    for s in ("left", "right"):
        window(K, F[s], 0, zb + 1.6, 2.4, 5.6, top="pointed")
        window(K, F[s], 0, z1 + 1.2, 2.4, 5.0, top="pointed")
        window(K, F[s], 0, ze + 2.4, 1.8, 3.6, top="pointed", fw=0.3)
        gpk = F[s].p(0, -0.3, ze + 11.2)
        finial(gp, gpk, 0.8)
    for s in ("left", "right"):
        f = faces(wcx, wcy - 1.0, whx, why + 1.0)[s]
        window(K, f, 0.0, zb + 1.6, 2.2, 5.4, top="pointed")
        window(K, f, 0.0, z1 + 1.2, 2.2, 5.0, top="pointed")
    chimney(K, mcx + 5.5, mcy - 3.0, ze + 3.0, ze + 14.5, w=2.4, d=1.6, pots=3)
    chimney(K, mcx - 6.0, mcy + 2.0, ze + 3.0, ze + 13.0, w=1.8, d=1.4, pots=2)
    banner(K, T["left"], 0, 25.0, 2.4, 7.0, y=0.35, cloth="BannersRed", emblem="star")
    # porch steps
    stairs(fp, T["front"], 0, 6.0, zb, 1, tread=1.6, m=m)
    for sg in (-1, 1):
        wall_lantern(K, T["front"], sg * 3.4, zb + 5.6)
    # garden: rose court with the knight statue, gravel walk to the tower
    gy0, gy1 = -5.5, 27.6
    lawn(K, -23.4, gy0, 23.4, gy1 - 0.4)
    path(K, -2.2, 2.0, 2.2, gy1)
    path(K, -14.0, -5.6, 2.2, 2.0)
    paved_circle(K, (0, 14.0), 6.4)
    plinth_statue(K, m, (0, 14.0, 0.3), yaw=0, s=1.1, pose="sword", h=2.6, w=2.4, stone="Trim")
    roses = K("Hedges")
    for i, a in enumerate(angles(0, TAU, 10)[:-1]):
        p = V(math.cos(a + 0.31) * 5.0, 14.0 + math.sin(a + 0.31) * 5.0, 0.3)
        if abs(p.x) < 2.4:
            continue
        topiary_ball(roses, p + V(0, 0, 0.9), 0.95, seed=i)
        for k in range(5):
            b = TAU * k / 5 + i
            K("Flowers").ico(0.24, p + V(math.cos(b) * 0.7, math.sin(b) * 0.7, 1.2 + 0.25 * (k % 2)), subdivisions=1)
    for sx in (-1, 1):
        for (x, y) in ((sx * 12.0, 6.0), (sx * 18.0, 13.0), (sx * 12.0, 21.0), (sx * 19.0, 23.5)):
            topiary_ball(roses, (x, y, 1.1), 1.1, seed=int(x * y))
            for k in range(6):
                b = TAU * k / 6
                K("Flowers").ico(0.26, (x + math.cos(b) * 0.85, y + math.sin(b) * 0.85, 1.4 + 0.3 * (k % 2)),
                                 subdivisions=1)
            col(m, x - 1.1, y - 1.1, 0, x + 1.1, y + 1.1, 2.0)
        topiary_cone(roses, (sx * 4.2, 25.0, 0.2), 1.0, 5.2, tiers=4)
        topiary_cone(roses, (sx * 4.2, 3.0, 0.2), 1.0, 5.2, tiers=4)
        lamp_post(K, (sx * 3.2, 8.0, 0.3), h=5.0)
        col(m, sx * 3.2 - 0.5, 7.5, 0, sx * 3.2 + 0.5, 8.5, 5)
        tree(K("Wood"), roses, (sx * 19.0, 3.0, 0.2), h=7.5, r=2.6, seed=11 + sx)
        col(m, sx * 19.0 - 0.5, 2.5, 0, sx * 19.0 + 0.5, 3.5, 6)
    garden_enclosure(K, m, -23.5, 23.5, gy0, gy1, style="iron", gate=6.5, pier_top="finial", gate_top="lamp",
                     h=3.8)
    col(m, mcx - mhx - 0.5, mcy - mhy - 0.5, -2.0, mcx + mhx + 0.5, mcy + mhy + 0.5, ze)
    col_gable(m, mcx, mcy, mhx + 0.8, mhy + 1.0, ze, 11.5)
    col(m, wcx - whx, wcy - why - 2.0, -2.0, wcx + whx, wcy + why, ze)
    col_gable(m, wcx, wcy - 2.0, whx + 0.9, why + 3.0, ze, 11.0, axis="y")
    col(m, tcx - th_ - 1.3, tcy - th_ - 1.3, -2.0, tcx + th_ + 1.3, tcy + th_ + 1.3, zt + 2.0)
    col_round(m, tcx, tcy, th_, zt + 2.0, zt + 12.0)
    return m


def noble_manor_f():
    """Onion-dome pavilion: a mansard-roofed palace with an arcaded loggia, octagonal corner towers crowned with gold
    onion domes, balconied arched windows, and a domed garden rotunda inside a lamp-lit balustrade."""
    m = G.Model("NobleManorF", "Building", meta=manor_meta())
    K = Kit(m, colors={"Walls": (232, 226, 214), "Curtains": (120, 36, 70), "Dome": (60, 98, 150)})
    fp, wp, tp, gp, ip = K("Foundation"), K("Walls"), K("Trim"), K("Gold"), K("Iron")
    cy, hx, hy = -17.0, 14.0, 9.0
    zb, z1, ze = 1.5, 12.8, 24.0
    bxs(fp, -hx - 0.6, cy - hy - 0.6, -2.0, hx + 0.6, cy + hy + 0.6, zb, bevel=0.12)
    bxs(wp, -hx, cy - hy, zb, hx, cy + hy, ze, bevel=0.12)
    band(tp, 0, cy, hx, hy, z1 - 0.4, z1 + 0.4, out=0.35)
    cornice(tp, 0, cy, hx, hy, ze - 1.4, out=0.8, h=1.4)
    # mansard roof: steep lower slope, low hipped top, round dormers
    rp = K("Roof")
    a0, a1 = 0.7, -2.4
    pts = [(-hx - a0, cy - hy - a0, ze), (hx + a0, cy - hy - a0, ze), (hx + a0, cy + hy + a0, ze),
           (-hx - a0, cy + hy + a0, ze), (-hx - a1, cy - hy - a1, ze + 6.5), (hx + a1, cy - hy - a1, ze + 6.5),
           (hx + a1, cy + hy + a1, ze + 6.5), (-hx - a1, cy + hy + a1, ze + 6.5)]
    poly(rp, pts, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    bxs(gp, -hx - a1 - 0.2, cy - hy - a1 - 0.2, ze + 6.3, hx + a1 + 0.2, cy + hy + a1 + 0.2, ze + 6.8, bevel=0.05)
    zr = hip_roof(K("RoofDark"), 0, cy, hx + a1 + 0.1, hy + a1 + 0.1, ze + 6.8, 3.2, bands=2)
    for k in range(-4, 5):
        gp.cylinder(0.12, 0.0, (k * 1.3, cy, zr + 0.2), (k * 1.3, cy, zr + 1.2), segments=4)
    for x in (-7.0, 0.0, 7.0):
        for yy, yaw in ((cy + hy + a0 - 1.2, 0), (cy - hy - a0 + 1.2, 180)):
            f = Face((x, yy, 0), yaw)
            f.boxs(wp, -1.6, -3.0, ze + 0.8, 1.6, 0.0, ze + 4.6, bevel=0.08)
            f.tube(tp, [(math.cos(a) * 1.6, 0.0, ze + 4.6 + math.sin(a) * 1.0) for a in angles(0, PI, 8)], 0.3,
                   segments=6)
            window(K, f, 0, ze + 1.6, 1.8, 2.4, top="round", fw=0.35, depth=0.4, mullion=False)
    for sx in (-1, 1):
        chimney(K, sx * 9.5, cy, ze + 5.0, zr + 2.0, w=1.8, d=1.8)
    # octagonal towers with onion domes
    towers = [((-hx, cy + hy), 5.0, 29.0, 11.0, "Gold"), ((hx, cy + hy), 5.0, 29.0, 11.0, "Gold"),
              ((-hx, cy - hy), 3.4, 26.0, 7.0, "Dome"), ((hx, cy - hy), 3.4, 26.0, 7.0, "Dome")]
    for (tx, ty), r, zt, dh, dk in towers:
        fp.lathe([(r + 0.6, 0.0), (r + 0.6, zb + 2.0)], (tx, ty, -2.0), segments=8, roll=22.5)
        wp.lathe([(r, 0.0), (r, zt - zb)], (tx, ty, zb), segments=8, roll=22.5)
        for zz in (z1, ze - 1.0):
            tp.lathe([(r + 0.35, 0.0), (r + 0.35, 0.8)], (tx, ty, zz - 0.4), segments=8, roll=22.5)
        tp.lathe([(r + 0.2, 0.0), (r + 0.9, 0.7), (r + 0.9, 1.3), (r * 0.8, 1.3)], (tx, ty, zt), segments=8,
                 roll=22.5)
        wp.lathe([(r * 0.78, 0.0), (r * 0.78, 1.6)], (tx, ty, zt + 1.3), segments=16)
        tp.lathe([(r * 0.86, 0.0), (r * 0.86, 0.5)], (tx, ty, zt + 2.9), segments=16)
        dome(K(dk), (tx, ty), r * 0.8, dh, zt + 3.4, segs=16, shape="onion")
        dome_ribs(gp if dk != "Gold" else tp, (tx, ty), r * 0.8, dh, zt + 3.4, n=8, shape="onion", rad=0.16)
        gp.lathe([(0.0, 0.0), (0.4, 0.0), (0.25, 0.8), (0.5, 1.2), (0.12, 1.6), (0.06, 3.4), (0.0, 3.8)],
                 (tx, ty, zt + 3.4 + dh - 0.3), segments=8)
        col_round(m, tx, ty, r + 0.3, -2.0, zt + 1.3)
        col_round(m, tx, ty, r * 0.9, zt + 1.3, zt + 3.4 + dh * 0.6)
        sx = 1 if tx > 0 else -1
        front = ty > cy
        ri = r * math.cos(math.radians(22.5))
        angs = (90, 90 - 45 * sx, 90 - 90 * sx) if front else (-90 + 45 * sx, -90 * 1.0 + 90 * sx + 0)
        for a in angs:
            f = tower_face((tx, ty), ri, a)
            window(K, f, 0, zb + 2.0, 2.0, 5.6, top="arch", fw=0.3, depth=0.4)
            window(K, f, 0, z1 + 2.0, 2.0, 5.6, top="arch", fw=0.3, depth=0.4)
            if front:
                window(K, f, 0, ze + 0.2, 1.6, 1.6, top="round", fw=0.25, depth=0.35, mullion=False)
    # arcaded loggia between the front towers, with a terrace on top
    yl = cy + hy + 4.6
    fl = Face((0, yl, 0), 0, 18)
    bxs(fp, -9.5, cy + hy - 0.5, -2.0, 9.5, yl + 0.2, zb, bevel=0.1)
    arcade(K, fl, -9.0, 9.0, 3, zb, 7.6, z1 - 0.2, depth=1.4)
    bxs(tp, -9.4, cy + hy, z1 - 0.2, 9.4, yl + 0.4, z1 + 0.5, bevel=0.08)
    bxs(tp, -9.0, cy + hy, zb + 9.9, 9.0, yl - 1.0, z1 - 0.2, bevel=0)
    baluster_line(tp, K("Balusters"), (-9.0, yl - 0.1), (9.0, yl - 0.1), z1 + 0.5, h=2.1, depth=0.7)
    for sg in (-1, 1):
        urn(gp, (sg * 9.0, yl - 0.1, z1 + 2.95), 0.8)
    F = faces(0, cy, hx, hy)
    door(K, F["front"], 0, zb, 4.0, 7.6, top="arch", keystone="Gold")
    for x in (-6.0, 6.0):
        window(K, F["front"], x, zb + 1.2, 2.8, 6.2, top="arch")
    for x in (-6.0, 0.0, 6.0):
        window(K, F["front"], x, z1 + 2.4, 3.0, 7.0, top="arch", keystone="Gold")
    for x in (-5.5, 0.0, 5.5):
        window(K, F["back"], x, zb + 1.6, 3.0, 7.0, top="arch")
        window(K, F["back"], x, z1 + 1.8, 3.0, 7.0, top="arch")
        fb = F["back"]
        fb.boxs(tp, x - 2.2, 0, z1 + 1.3, x + 2.2, 1.3, z1 + 1.8, bevel=0.05)
        for xx in [G.lerp(x - 2.0, x + 2.0, i / 8) for i in range(9)]:
            fb.cyl(ip, 0.06, 0.06, (xx, 1.1, z1 + 1.8), (xx, 1.1, z1 + 3.6), segments=4)
        fb.boxs(ip, x - 2.1, 1.0, z1 + 3.5, x + 2.1, 1.2, z1 + 3.7, bevel=0)
    for s in ("left", "right"):
        window(K, F[s], 0, zb + 1.6, 3.0, 7.0, top="arch", head="cornice")
        window(K, F[s], 0, z1 + 1.8, 3.0, 7.0, top="arch", head="cornice")
    banner(K, F["front"], -10.6, ze - 2.0, 1.9, 7.5, y=0.35, emblem="sun")
    banner(K, F["front"], 10.6, ze - 2.0, 1.9, 7.5, y=0.35, emblem="sun")
    stairs(fp, Face((0, yl + 0.2, 0), 0), 0, 18.0, zb, 2, tread=1.5, m=m)
    # garden: domed rotunda, curved hedges, lamps
    gy0, gy1 = -4.0, 29.6
    lawn(K, -27.4, gy0, 27.4, gy1 - 0.4)
    path(K, -2.5, yl + 3.0, 2.5, gy1)
    paved_circle(K, (0, 15.0), 8.2)
    gazebo(K, m, (0, 15.0, 0.3), r=3.4, h=6.0, n=6)
    hp = K("Hedges")
    for q in range(4):
        a0 = PI / 2 * q + 0.3
        for k in range(6):
            a = a0 + (PI / 2 - 0.6) * k / 6
            b = a0 + (PI / 2 - 0.6) * (k + 1) / 6
            p0 = V(math.cos(a) * 10.5, 15.0 + math.sin(a) * 10.5, 0)
            p1 = V(math.cos(b) * 10.5, 15.0 + math.sin(b) * 10.5, 0)
            mid = (p0 + p1) / 2
            hp.box(((p1 - p0).length + 0.4, 1.0, 1.4), mid + V(0, 0, 0.9), r=(0, 0, yaw_of(p1 - p0)), bevel=0.35,
                   segments=2)
        a = a0 + (PI / 2 - 0.6) / 2
        topiary_cone(hp, (math.cos(a) * 12.5, 15.0 + math.sin(a) * 12.5, 0.2), 1.0, 4.4)
        flower_bed(K("Flowers"), K("Flowers2"), math.cos(a) * 15.5 - 3.0, 15.0 + math.sin(a) * 10.0 - 2.0,
                   math.cos(a) * 15.5 + 3.0, 15.0 + math.sin(a) * 10.0 + 2.0, 0.2, 10, seed=q)
    for sx in (-1, 1):
        lamp_post(K, (sx * 3.4, 5.0, 0.3), h=5.0)
        col(m, sx * 3.4 - 0.5, 4.5, 0, sx * 3.4 + 0.5, 5.5, 5)
        tree(K("Wood"), hp, (sx * 23.0, 26.0, 0.2), h=7.5, r=2.5, seed=8 + sx)
        col(m, sx * 23.0 - 0.5, 25.5, 0, sx * 23.0 + 0.5, 26.5, 6)
    garden_enclosure(K, m, -27.5, 27.5, gy0, gy1, style="balustrade", gate=7.0, pier_top="lamp", gate_top="urn")
    col(m, -hx - 0.6, cy - hy - 0.6, -2.0, hx + 0.6, cy + hy + 0.6, ze)
    col_gable(m, 0, cy, hx + 0.7, hy + 0.7, ze, 10.0)
    for x in (-9.0, -3.0, 3.0, 9.0):
        col(m, x - 0.8, yl - 1.4, zb, x + 0.8, yl, z1)
    col(m, -9.4, cy + hy, z1 - 0.2, 9.4, yl + 0.4, z1 + 2.6)
    return m


def noble_manor_g():
    """Courtyard manor: a U-plan house whose two wings, ending in tall pavilions, frame a cour d'honneur garden with
    a statue fountain; a clock frontispiece and bell cupola, and an iron railing with a grand gate between the
    pavilions."""
    m = G.Model("NobleManorG", "Building", meta=manor_meta())
    K = Kit(m, colors={"Curtains": ROYAL, "Banners": CRIMSON})
    fp, wp, tp, gp, ip = K("Foundation"), K("Walls"), K("Trim"), K("Gold"), K("Iron")
    zb, z1, ze = 0.8, 10.5, 20.0
    # corps de logis
    cy, hx, hy = -19.0, 24.0, 6.0
    bxs(fp, -hx - 0.5, cy - hy - 0.5, -2.0, hx + 0.5, cy + hy + 0.5, zb, bevel=0.12)
    bxs(wp, -hx, cy - hy, zb, hx, cy + hy, ze, bevel=0.12)
    band(tp, 0, cy, hx, hy, z1 - 0.35, z1 + 0.35, out=0.3)
    cornice(tp, 0, cy, hx, hy, ze - 1.3, out=0.8, h=1.3)
    zr = hip_roof(K("Roof"), 0, cy, hx + 0.9, hy + 0.9, ze, 8.0, bands=3, ridge_part=K("RoofDark"))
    for x in (-12.0, 12.0):
        chimney(K, x, cy - 1.5, ze + 3.0, zr + 2.5)
    # bell cupola on the ridge
    for sx in (-1, 1):
        for sy in (-1, 1):
            bxs(tp, sx * 1.6 - 0.3, cy + sy * 1.6 - 0.3, zr, sx * 1.6 + 0.3, cy + sy * 1.6 + 0.3, zr + 3.4, bevel=0.05)
    bxs(tp, -2.2, cy - 2.2, zr - 0.6, 2.2, cy + 2.2, zr + 0.1, bevel=0.06)
    bxs(tp, -2.3, cy - 2.3, zr + 3.4, 2.3, cy + 2.3, zr + 4.0, bevel=0.06)
    K("Bronze").lathe([(0.0, 0.0), (1.0, 0.0), (0.9, 0.25), (0.62, 0.9), (0.55, 1.4), (0.3, 1.65), (0.0, 1.7)],
                      (0, cy, zr + 1.2), segments=12)
    dome(gp, (0, cy), 2.0, 2.4, zr + 4.0, segs=12, rings=5)
    finial(gp, (0, cy, zr + 6.2), 0.9)
    # clock frontispiece
    fcf = Face((0, cy + hy + 1.6, 0), 0, 13)
    fcf.boxs(wp, -6.5, -1.6, zb, 6.5, 0.0, ze + 4.0, bevel=0.1)
    quoins(K("Walls2"), 0, cy + hy + 0.8, 6.5, 0.8, zb, ze - 1.3, course=1.6, out=0.1)
    fcf.boxs(tp, -7.0, -1.6, ze - 1.3, 7.0, 0.5, ze, bevel=0.08)
    pediment(K, fcf, 0, ze + 4.0, 13.4, 4.4, depth=2.0, y0=0.2, emblem=None)
    fcf.boxs(tp, -6.9, -1.6, ze + 3.4, 6.9, 0.4, ze + 4.0, bevel=0.06)
    clock_face(K, fcf, 0, ze + 1.7, 2.2, y=0.0)
    door(K, fcf, 0, zb, 4.2, 8.0, top="arch", keystone="Gold")
    window(K, fcf, 0, z1 + 1.6, 3.0, 5.6, top="arch", keystone="Gold", sill=False)
    fcf.boxs(tp, -3.0, 0, z1 + 0.6, 3.0, 1.8, z1 + 1.2, bevel=0.06)
    baluster_line(tp, K("Balusters"), fcf.p(-2.8, 1.5).xy, fcf.p(2.8, 1.5).xy, z1 + 1.2, h=1.8, depth=0.45,
                  posts=True, post_w=0.6)
    for sg in (-1, 1):
        column(K("Columns"), tp, fcf.p(sg * 2.6, 1.3, zb), z1 + 0.6 - zb, 0.5, order="ionic", segs=10)
        col(m, *fcf.p(sg * 2.6 - 0.6, 0.7, zb), *fcf.p(sg * 2.6 + 0.6, 1.9, z1 + 0.6))
    F = faces(0, cy, hx, hy)
    for x in (-13.0, -9.0, 9.0, 13.0):
        window(K, F["front"], x, zb + 1.6, 2.6, 6.0, top="arch")
        window(K, F["front"], x, z1 + 1.6, 2.6, 5.6, top="rect", head="pediment")
    for x in spread(2 * hx, 7, 4.0):
        window(K, F["back"], x, zb + 1.6, 2.6, 6.0, top="arch")
        window(K, F["back"], x, z1 + 1.6, 2.6, 5.6, top="rect", head="cornice")
    for x in (-8.0, 8.0):
        dormer(K, Face((x, cy + hy + 0.3, 0), 0), 0, ze + 0.9, w=2.8, h=3.6)
    # wings (gable roofs along y) and tall square pavilions at their front ends
    for sx in (-1, 1):
        wcx, wcy, whx, why = sx * 20.0, -4.0, 4.0, 9.0
        bxs(fp, wcx - whx - 0.5, wcy - why, -2.0, wcx + whx + 0.5, wcy + why, zb, bevel=0.12)
        bxs(wp, wcx - whx, wcy - why - 1.0, zb, wcx + whx, wcy + why, 17.0, bevel=0.12)
        band(tp, wcx, wcy, whx, why, z1 - 0.35, z1 + 0.35, out=0.3)
        band(tp, wcx, wcy, whx, why, 16.3, 17.0, out=0.6)
        gable_roof(K("Roof"), wcx, wcy - 0.5, whx + 0.8, why + 0.5, 17.0, 6.0, axis="y", bands=3,
                   ridge_part=K("RoofDark"))
        WF = faces(wcx, wcy, whx, why)
        inner = WF["left"] if sx > 0 else WF["right"]
        outer = WF["right"] if sx > 0 else WF["left"]
        for y in (-5.0, 0.0, 5.0):
            window(K, inner, y, zb + 1.6, 2.6, 6.0, top="arch", keystone="Gold")
            window(K, inner, y, z1 + 1.6, 2.6, 4.6, top="rect", head="cornice")
        for y in (-3.5, 3.5):
            window(K, outer, y, zb + 1.6, 2.6, 6.0, top="arch")
            window(K, outer, y, z1 + 1.6, 2.6, 4.6, top="rect")
        gable_wall(wp, Face((wcx, wcy - why - 1.0, 0), 180), 0, 17.0, 2 * whx, 5.5, th=1.0)
        col(m, wcx - whx, wcy - why - 1.0, -2.0, wcx + whx, wcy + why, 17.0)
        col_gable(m, wcx, wcy - 0.5, whx + 0.8, why + 0.5, 17.0, 6.0, axis="y")
        pcx, pcy, phx, phy = sx * 20.0, 10.0, 5.0, 5.0
        bxs(fp, pcx - phx - 0.5, pcy - phy - 0.5, -2.0, pcx + phx + 0.5, pcy + phy + 0.5, zb, bevel=0.12)
        bxs(wp, pcx - phx, pcy - phy, zb, pcx + phx, pcy + phy, 21.0, bevel=0.12)
        quoins(tp, pcx, pcy, phx, phy, zb, 19.6, course=1.6)
        band(tp, pcx, pcy, phx, phy, z1 - 0.35, z1 + 0.35, out=0.3)
        cornice(tp, pcx, pcy, phx, phy, 19.6, out=0.8, h=1.4)
        zp = hip_roof(K("Roof"), pcx, pcy, phx + 0.9, phy + 0.9, 21.0, 11.0, ridge=0.0, bands=4)
        finial(gp, (pcx, pcy, zp - 0.3), 1.3)
        PF = faces(pcx, pcy, phx, phy)
        window(K, PF["front"], 0, zb + 1.6, 3.0, 6.4, top="arch", keystone="Gold")
        banner(K, PF["front"], 0, 19.0, 3.2, 7.4, y=0.35, emblem="crown")
        for s in ("left", "right", "back"):
            if (s == "back"):
                continue
            window(K, PF[s], 0, zb + 1.6, 2.8, 6.0, top="arch")
            window(K, PF[s], 0, z1 + 1.6, 2.8, 5.6, top="rect", head="pediment")
        col(m, pcx - phx - 0.5, pcy - phy - 0.5, -2.0, pcx + phx + 0.5, pcy + phy + 0.5, 21.0)
        col_gable(m, pcx, pcy, phx + 0.9, phy + 0.9, 21.0, 9.0)
    # courtyard: paving, lawns with hedges and a statue fountain
    path(K, -15.0, -11.6, 15.0, 15.4, h=0.25)
    for sx in (-1, 1):
        for (ya, yb) in ((-9.0, -0.5), (3.5, 12.5)):
            xa, xb = sx * 3.5, sx * 13.5
            x0, x1 = min(xa, xb), max(xa, xb)
            bxs(K("Lawn"), x0, ya, -0.3, x1, yb, 0.42, bevel=0.06)
            hp = K("Hedges")
            hedge(hp, x0, ya, x1, ya + 0.8, 1.0, z=0.3)
            hedge(hp, x0, yb - 0.8, x1, yb, 1.0, z=0.3)
            hedge(hp, x0, ya + 0.8, x0 + 0.8, yb - 0.8, 1.0, z=0.3)
            hedge(hp, x1 - 0.8, ya + 0.8, x1, yb - 0.8, 1.0, z=0.3)
            for (cx_, cy_) in ((x0 + 0.4, ya + 0.4), (x1 - 0.4, ya + 0.4), (x0 + 0.4, yb - 0.4), (x1 - 0.4, yb - 0.4)):
                topiary_ball(hp, (cx_, cy_, 1.9), 0.75, seed=int(cx_ * 3 + cy_))
            topiary_cone(hp, ((x0 + x1) / 2, (ya + yb) / 2, 0.42), 1.3, 4.6)
            flower_bed(K("Flowers"), K("Flowers2"), x0 + 1.2, ya + 1.2, x1 - 1.2, yb - 1.2, 0.42, 10,
                       seed=int(ya * sx))
            col(m, x0, ya, 0, x1, yb, 1.4)
    fountain(K, (0, 2.0, 0.25), r=3.6, tiers=1, top="finial")
    zt = 0.25 + 0.9 + 2.2 + 0.7
    statue(K, (0, 2.0, zt + 0.1), yaw=0, s=0.6, pose="orb", stone="Trim")
    col_round(m, 0, 2.0, 4.0, 0, 2.0)
    garden_enclosure(K, m, -15.0, 15.0, 15.4, 15.4, style="iron", gate=8.0, pier_top="urn", gate_top="finial",
                     sides=False, h=3.6)
    col(m, -hx - 0.5, cy - hy - 0.5, -2.0, hx + 0.5, cy + hy + 0.5, ze)
    col_gable(m, 0, cy, hx + 0.9, hy + 0.9, ze, 8.0)
    col(m, -6.5, cy + hy, -2.0, 6.5, cy + hy + 1.6, ze + 4.0)
    return m


def noble_manor_h():
    """Orangery estate: a mansard-roofed house with a pillared porch and a round belvedere tower, joined to a tall
    glass orangery under a glass dome where orange trees grow; an armillary sundial and orange trees in the garden."""
    m = G.Model("NobleManorH", "Building", meta=manor_meta())
    K = Kit(m, colors={"Curtains": (40, 96, 90), "Walls": (230, 222, 204)})
    fp, wp, tp, gp, ip = K("Foundation"), K("Walls"), K("Trim"), K("Gold"), K("Iron")
    hp = K("Hedges")
    cx, cy, hx, hy = -12.0, -18.0, 13.0, 8.0
    zb, z1, ze = 1.5, 12.0, 22.0
    bxs(fp, cx - hx - 0.6, cy - hy - 0.6, -2.0, cx + hx + 0.6, cy + hy + 0.6, zb, bevel=0.12)
    bxs(wp, cx - hx, cy - hy, zb, cx + hx, cy + hy, ze, bevel=0.12)
    band(tp, cx, cy, hx, hy, z1 - 0.35, z1 + 0.35, out=0.3)
    cornice(tp, cx, cy, hx, hy, ze - 1.4, out=0.8, h=1.4)
    quoins(K("Walls2"), cx, cy, hx, hy, zb, ze - 1.4, course=1.7, out=0.12)
    rp = K("Roof")
    a0, a1 = 0.7, -2.6
    pts = [(cx - hx - a0, cy - hy - a0, ze), (cx + hx + a0, cy - hy - a0, ze), (cx + hx + a0, cy + hy + a0, ze),
           (cx - hx - a0, cy + hy + a0, ze), (cx - hx - a1, cy - hy - a1, ze + 7.0), (cx + hx + a1, cy - hy - a1, ze + 7.0),
           (cx + hx + a1, cy + hy + a1, ze + 7.0), (cx - hx - a1, cy + hy + a1, ze + 7.0)]
    poly(rp, pts, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    zr = hip_roof(K("RoofDark"), cx, cy, hx + a1 + 0.2, hy + a1 + 0.2, ze + 7.0, 2.6, bands=2)
    bxs(ip, cx - hx - a1, cy - hy - a1 - 0.1, ze + 6.9, cx + hx + a1, cy + hy + a1 + 0.1, ze + 7.3, bevel=0)
    for x in (-8.0, 0.0, 8.0):
        dormer(K, Face((cx + x, cy + hy + a0 - 1.0, 0), 0), 0, ze + 1.0, w=3.0, h=4.0, top="rect")
    for x in (-6.0, 6.0):
        dormer(K, Face((cx + x, cy - hy - a0 + 1.0, 0), 180), 0, ze + 1.0, w=3.0, h=4.0, top="rect")
    for sx in (-1, 1):
        chimney(K, cx + sx * 10.0, cy, ze + 4.0, zr + 2.5, w=2.0, d=2.0, pots=3)
    F = faces(cx, cy, hx, hy)
    for x in (-9.5, -5.0, 5.0, 9.5):
        window(K, F["front"], x, zb + 1.8, 2.8, 6.6, top="segment", keystone="Gold")
        window(K, F["front"], x, z1 + 1.6, 2.8, 6.0, top="rect", head="pediment")
    window(K, F["front"], 0, z1 + 1.6, 3.2, 6.6, top="arch", keystone="Gold", sill=False)
    for x in spread(2 * hx, 5, 3.5):
        window(K, F["back"], x, zb + 1.8, 2.8, 6.6, top="segment")
        window(K, F["back"], x, z1 + 1.6, 2.8, 6.0, top="rect", head="cornice")
    for y in (-3.5, 3.5):
        window(K, F["left"], y, zb + 1.8, 2.8, 6.6, top="segment")
        window(K, F["left"], y, z1 + 1.6, 2.8, 6.0, top="rect", head="cornice")
    # pillared porch with a balcony
    ff = F["front"]
    door(K, ff, 0, zb, 4.2, 8.2, top="arch", keystone="Gold")
    ff.boxs(fp, -5.2, 0, -2.0, 5.2, 5.0, zb, bevel=0.1)
    for x in (-4.4, -1.8, 1.8, 4.4):
        column(K("Columns"), tp, ff.p(x, 4.2, zb), z1 - 0.6 - zb, 0.5, order="doric", segs=12)
        col(m, *ff.p(x - 0.6, 3.6, zb), *ff.p(x + 0.6, 4.8, z1))
    ff.boxs(tp, -5.4, 0, z1 - 0.6, 5.4, 5.2, z1 + 0.4, bevel=0.08)
    baluster_line(tp, K("Balusters"), ff.p(-5.0, 4.8).xy, ff.p(5.0, 4.8).xy, z1 + 0.4, h=2.0, depth=0.5)
    for sg in (-1, 1):
        baluster_line(tp, K("Balusters"), ff.p(sg * 5.0, 0.3).xy, ff.p(sg * 5.0, 4.8).xy, z1 + 0.4, h=2.0,
                      depth=0.5, posts=False)
    stairs(fp, Face(ff.p(0, 5.0, 0), 0), 0, 9.0, zb, 2, tread=1.5, m=m)
    col(m, *ff.p(-5.4, 0, z1 - 0.6), *ff.p(5.4, 5.2, z1 + 2.4))
    # round belvedere tower at the front-left corner
    tx, ty, r = cx - hx, cy + hy, 4.2
    zt = 34.0
    fp.cylinder(r + 0.6, r + 0.6, (tx, ty, -2.0), (tx, ty, zb), segments=16)
    wp.cylinder(r, r, (tx, ty, zb), (tx, ty, zt), segments=16)
    for zz in (z1, ze - 0.7):
        tp.cylinder(r + 0.3, r + 0.3, (tx, ty, zz - 0.35), (tx, ty, zz + 0.35), segments=16)
    tp.lathe([(r + 0.2, 0.0), (r + 1.2, 0.6), (r + 1.2, 1.2), (0.0, 1.2)], (tx, ty, zt), segments=16)
    for k in range(8):
        a = TAU * k / 8
        column(K("Columns"), tp, (tx + math.cos(a) * (r - 0.4), ty + math.sin(a) * (r - 0.4), zt + 1.2), 5.0, 0.32,
               order="ionic", segs=8)
    tp.lathe([(r + 0.5, 0.0), (r + 0.5, 0.9), (r + 0.9, 1.2), (0.0, 1.2)], (tx, ty, zt + 6.2), segments=16)
    dome(K("Dome"), (tx, ty), r + 0.4, 4.6, zt + 7.4, segs=16, rings=6)
    dome_ribs(gp, (tx, ty), r + 0.4, 4.6, zt + 7.4, n=8, rad=0.18, steps=6)
    finial(gp, (tx, ty, zt + 11.8), 1.1)
    K("WindowDark").cylinder(r - 1.0, r - 1.0, (tx, ty, zt + 1.2), (tx, ty, zt + 6.2), segments=12)
    for a in (90, 150, 210):
        f = tower_face((tx, ty), r, a)
        window(K, f, 0, zb + 2.0, 2.2, 5.6, top="arch", fw=0.35, depth=0.45)
        window(K, f, 0, z1 + 2.0, 2.2, 5.0, top="arch", fw=0.35, depth=0.45)
        window(K, f, 0, ze + 2.5, 2.0, 4.8, top="arch", fw=0.35, depth=0.45)
    banner(K, tower_face((tx, ty), r, 45), 0, ze + 1.0, 2.2, 7.5, y=0.35, emblem="sun")
    col_round(m, tx, ty, r + 0.6, -2.0, zt + 1.2)
    col_round(m, tx, ty, r + 0.4, zt + 6.2, zt + 9.5)
    # the orangery: glass bays between stone piers, a balustraded roof and a glass dome over orange trees
    ox, oy, ohx, ohy = 13.0, -17.0, 12.0, 7.0
    zo = 13.0
    bxs(fp, ox - ohx - 0.4, oy - ohy - 0.4, -2.0, ox + ohx + 0.4, oy + ohy + 0.4, 1.8, bevel=0.1)
    bxs(wp, ox - ohx, oy - ohy, 1.8, ox + ohx, oy - ohy + 1.0, zo, bevel=0.08)
    bxs(K("Paving"), ox - ohx + 0.5, oy - ohy + 1.0, 1.4, ox + ohx - 0.5, oy + ohy - 0.5, 1.9, bevel=0)
    of = Face((ox, oy + ohy, 0), 0, 2 * ohx)
    orf = Face((ox + ohx, oy, 0), -90, 2 * ohy)
    for f, xs in ((of, [-12.0, -7.2, -2.4, 2.4, 7.2, 12.0]), (orf, [-7.0, -2.4, 2.4, 7.0])):
        for x in xs:
            f.boxs(wp, x - 0.6, -0.6, 1.8, x + 0.6, 0.4, zo, bevel=0.08)
            f.boxs(tp, x - 0.8, -0.6, zo - 1.6, x + 0.8, 0.6, zo - 1.0, bevel=0.05)
        for x0_, x1_ in zip(xs, xs[1:]):
            glass_bay(K, f, (x0_ + x1_) / 2, 2.0, x1_ - x0_ - 1.2, zo - 2.6, top="arch", grid=(2, 3))
            f.boxs(K("Foundation"), x0_ + 0.6, -0.4, 1.8, x1_ - 0.6, 0.3, 2.1, bevel=0)
    bxs(tp, ox - ohx - 0.3, oy - ohy - 0.3, zo, ox + ohx + 0.3, oy + ohy + 0.3, zo + 0.9, bevel=0.08)
    bxs(K("Walls2"), ox - ohx + 0.4, oy - ohy + 0.4, zo - 0.4, ox + ohx - 0.4, oy + ohy - 0.4, zo + 0.1, bevel=0)
    balustrade_rect(tp, K("Balusters"), ox + 0.5, oy, ohx - 0.5, ohy + 0.2, zo + 0.9, h=2.0, depth=0.6,
                    skip=("left",))
    for sx in (-1, 1):
        for sy in (-1, 1):
            urn(gp, (ox + sx * (ohx - 0.3) + (0.5 if sx < 0 else 0.0), oy + sy * (ohy - 0.1), zo + 3.2), 0.8)
    K("OrangeryGlass").lathe([(5.2, 0.0), (5.2, 1.2)], (ox, oy, zo + 0.9), segments=16)
    dome(K("OrangeryGlass"), (ox, oy), 5.0, 5.6, zo + 2.1, segs=16, rings=6)
    dome_ribs(ip, (ox, oy), 5.0, 5.6, zo + 2.1, n=12, rad=0.14, steps=6)
    ip.torus(5.2, 0.16, (ox, oy, zo + 2.1), segments=24, sides=4)
    gp.lathe([(0.0, 0.0), (0.7, 0.0), (0.6, 0.5), (0.2, 0.8), (0.06, 2.2), (0.0, 2.6)], (ox, oy, zo + 7.5),
             segments=8)
    for i, (x, y) in enumerate(((5.0, -13.0), (10.0, -12.5), (16.0, -12.5), (21.0, -13.0), (8.0, -19.0),
                                (18.0, -19.0))):
        K("Pots").lathe([(0.0, 0.0), (0.9, 0.0), (1.2, 1.2), (1.3, 1.4), (0.0, 1.4)], (x, y, 1.9), segments=10)
        tree(K("Wood"), hp, (x, y, 3.3), h=5.0, r=1.6, seed=i + 20)
        for k in range(5):
            b = TAU * k / 5 + i
            K("Fruit").ico(0.22, (x + math.cos(b) * 1.5, y + math.sin(b) * 1.5, 3.3 + 3.1 + 1.0 + 0.4 * (k % 2)),
                           subdivisions=1)
    fountain(K, (13.0, -16.5, 1.9), r=1.8, tiers=1, top="spray")
    col(m, ox - ohx - 0.4, oy - ohy - 0.4, -2.0, ox + ohx + 0.4, oy + ohy + 0.4, zo + 3.0)
    col_round(m, ox, oy, 5.2, zo + 0.9, zo + 6.0)
    # garden: armillary sundial, paths to the porch and the orangery, orange trees in planters
    gy0, gy1 = -10.0, 27.6
    lawn(K, -27.4, gy0, 27.4, gy1 - 0.4)
    path(K, -14.5, -5.5, -9.5, 8.5)
    path(K, -14.5, 8.5, 15.5, 12.5)
    path(K, -2.2, 12.5, 2.2, gy1)
    path(K, 10.5, -9.8, 15.5, 8.5)
    paved_circle(K, (0, 19.0), 4.2)
    gs = K("GardenStone")
    gs.lathe([(0.0, 0.0), (1.2, 0.0), (1.2, 0.4), (0.6, 0.7), (0.45, 2.6), (0.9, 2.9), (0.9, 3.2), (0.0, 3.2)],
             (0, 19.0, 0.3), segments=10)
    for k, rot in enumerate(((0, 0, 0), (90, 0, 0), (90, 0, 90), (66, 0, 30))):
        gp.torus(1.35 - 0.04 * k, 0.07, (0, 19.0, 5.0), r=rot, segments=20, sides=4)
    gp.cylinder(0.07, 0.07, (0, 19.0 - 1.6, 5.0 - 1.0), (0, 19.0 + 1.6, 5.0 + 1.0), segments=5)
    gp.ball(0.3, (0, 19.0, 5.0), segments=8, rings=5)
    col(m, -1.2, 17.8, 0, 1.2, 20.2, 6.0)
    for sx in (-1, 1):
        for y in (14.5, 23.5):
            K("Pots").lathe([(0.0, 0.0), (0.8, 0.0), (1.05, 1.1), (1.15, 1.3), (0.0, 1.3)], (sx * 4.5, y, 0.2),
                            segments=10)
            tree(K("Wood"), hp, (sx * 4.5, y, 1.5), h=4.6, r=1.5, seed=int(y + sx))
            for k in range(4):
                b = TAU * k / 4 + y
                K("Fruit").ico(0.2, (sx * 4.5 + math.cos(b) * 1.35, y + math.sin(b) * 1.35, 1.5 + 2.9 + 1.0),
                               subdivisions=1)
            col(m, sx * 4.5 - 1.0, y - 1.0, 0, sx * 4.5 + 1.0, y + 1.0, 5.5)
        for (xa, xb, ya, yb) in ((sx * 7.5, sx * 25.0, 15.0, 25.5),):
            x0, x1 = min(xa, xb), max(xa, xb)
            hedge(hp, x0, ya, x1, ya + 0.8, 1.0)
            hedge(hp, x0, yb - 0.8, x1, yb, 1.0)
            flower_bed(K("Flowers"), K("Flowers2"), x0 + 1.0, ya + 1.4, x1 - 1.0, yb - 1.4, 0.2, 14, seed=int(sx * 3))
            col(m, x0, ya, 0, x1, yb, 1.2)
    hedge(hp, -26.5, -9.0, -24.0, 7.5, 2.2)
    hedge(hp, 24.0, -9.0, 26.5, 7.5, 2.2)
    col(m, -26.5, -9.0, 0, -24.0, 7.5, 2.4)
    col(m, 24.0, -9.0, 0, 26.5, 7.5, 2.4)
    # a small fountain on the west lawn and a flower parterre in front of the orangery
    paved_circle(K, (-19.6, 0.5), 4.6)
    fountain(K, (-19.6, 0.5, 0.3), r=3.0, tiers=1, top="finial")
    col_round(m, -19.6, 0.5, 3.4, 0, 2.0)
    for (xa, xb) in ((0.0, 9.0), (17.0, 23.0)):
        hedge(hp, xa, -6.0, xb, -5.2, 0.9)
        hedge(hp, xa, 5.2, xb, 6.0, 0.9)
        hedge(hp, xa, -5.2, xa + 0.8, 5.2, 0.9)
        hedge(hp, xb - 0.8, -5.2, xb, 5.2, 0.9)
        flower_bed(K("Flowers"), K("Flowers2"), xa + 1.2, -4.8, xb - 1.2, 4.8, 0.2, 12, seed=int(xa + 5))
        topiary_ball(hp, ((xa + xb) / 2, 0.0, 1.2), 1.0, seed=int(xb))
        col(m, xa, -6.0, 0, xb, 6.0, 1.1)
    # a glass door in the middle bay of the orangery
    bxs(K("Foundation"), 10.6, oy + ohy - 0.2, -0.5, 15.4, oy + ohy + 1.6, 1.0, bevel=0.08)
    for sg in (-1, 1):
        gp.cylinder(0.07, 0.07, (13.0 + sg * 0.35, oy + ohy + 0.12, 5.0), (13.0 + sg * 0.35, oy + ohy + 0.12, 6.4),
                    segments=6)
    garden_enclosure(K, m, -27.5, 27.5, gy0, gy1, style="iron", gate=7.0, pier_top="urn", gate_top="lamp")
    col(m, cx - hx - 0.6, cy - hy - 0.6, -2.0, cx + hx + 0.6, cy + hy + 0.6, ze)
    col_gable(m, cx, cy, hx + 0.7, hy + 0.7, ze, 9.0)
    return m


# --------------------------------------------------------------------------------------------------------------------
# Civic buildings (Tier CityInner)


def pinnacle(K, at, w=1.4, h=4.0, key="Walls2"):
    """A gothic pinnacle: a little square shaft, a steep pyramid and a gold finial."""
    x, y, z = at
    bxs(K(key), x - w / 2, y - w / 2, z, x + w / 2, y + w / 2, z + h * 0.35, bevel=0)
    K("Trim").lathe([(w * 0.72, 0.0), (0.0, h * 0.65)], (x, y, z + h * 0.35), segments=4, roll=45)
    finial(K("Gold"), (x, y, z + h * 0.95), w * 0.35, segs=4)


def cathedral():
    """Grand cathedral you can walk into: twin west towers with needle spires, a deep pointed portal under a rose
    window, flying buttresses on both sides and a flèche on the ridge. Inside, a vaulted nave on clustered pillars,
    rows of pews, stained glass all round, chandeliers, an organ gallery and the altar raised on steps."""
    m = G.Model("Cathedral", "Building", meta={"Role": "Temple", "Tier": "CityInner", "Enterable": True})
    K = Kit(m, colors={"Walls": (224, 218, 204), "Walls2": (204, 198, 186)})
    fp, wp, w2, tp, gp, ip = K("Foundation"), K("Walls"), K("Walls2"), K("Trim"), K("Gold"), K("Iron")
    cp = K("Columns")
    ti = K.extra("TrimInside", MARBLE, "Marble", sharp=38)  # interior mouldings (a second mesh keeps both under 10k)
    wu = K.extra("WallsUpper", (224, 218, 204), "Limestone", sharp=35)
    FL = 1.0  # floor level inside
    YE, YF = -43.5, 39.5  # inner faces of the east wall and the west (front) wall
    XO, XI = 21.0, 19.5  # aisle walls: outer and inner face
    XC = 10.0  # arcade line: pillars and the clerestory walls above them (1.6 thick)
    TY0, TY1 = 26.5, 41.5  # west towers span y TY0..TY1 and x 10..25
    ZS, ZA, ZC, ZV = 15.0, 22.0, 38.0, 34.0  # arch springing, arcade top, clerestory top, vault springing
    pil = [18.5 - 8 * k for k in range(8)]
    bays = [(TY0, pil[0])] + [(pil[i], pil[i + 1]) for i in range(7)] + [(pil[-1], YE)]

    # -- base, floor and carpet --
    bxs(fp, -XO - 0.6, YE - 2.6, -2.0, XO + 0.6, YF + 2.0, 0.8, bevel=0.12)
    bxs(K("Floor"), -XI, YE, 0.6, XI, YF, FL, bevel=0)
    fd = K("FloorDark")
    for i in range(6):
        for j in range(int((YF - YE) / 3)):
            if (i + j) % 2 == 0:
                x0, y0 = -9.0 + 3 * i, YE + 3 * j
                bxs(fd, x0 + 0.05, y0 + 0.05, FL - 0.1, x0 + 2.95, y0 + 2.95, FL + 0.03, bevel=0)
    bxs(K("Carpet"), -1.7, -29.5, FL, 1.7, YF + 4.5, FL + 0.09, bevel=0)
    col(m, -XO - 0.6, YE - 2.6, -2.0, XO + 0.6, YF + 2.0, FL)

    # -- aisle walls with stained-glass windows, buttress piers and flying buttresses --
    for sx in (-1, 1):
        for k, (ya, yb) in enumerate(bays):
            L = ya - yb
            ym = (ya + yb) / 2
            f = Face((sx * XO, ym, 0), -90 * sx, L)
            w = 4.0 if L > 7 else 3.2
            hole = opening(0, 4.5, w, 11.0, "pointed", 8)
            holed_wall(wp, f, -L / 2, L / 2, 0.0, 19.0, hole, -(XO - XI), 0.0, n=12)
            stained_glass(K, f, 0, 4.5, w, 11.0, y=-(XO - XI) / 2, lights=2, colors=GLASS_SETS[k % 4])
            s = 4.5 + 11.0 - arch_rise(w / 2, "pointed")
            arch_frame(f, tp, 0, s, w / 2, "pointed", 0.45, 0.3, y0=0.0, n=8)
            f.box(tp, (w + 1.2, 0.6, 0.4), 0, 0.3, 4.3, bevel=0)
        bxs(tp, min(sx * (XI - 0.1), sx * (XO + 0.5)), YE - 0.5, 18.6, max(sx * (XI - 0.1), sx * (XO + 0.5)), TY0, 19.4,
            bevel=0.08)
        col(m, min(sx * XI, sx * XO), YE, FL, max(sx * XI, sx * XO), TY0, 19.4)
        # lean-to aisle roof (its underside is the aisle ceiling)
        xo_, xi_ = sx * (XO + 0.9), sx * 10.8
        q = [(xo_, YE - 1.2, 19.2), (xi_, YE - 1.2, 24.4), (xi_, TY0, 24.4), (xo_, TY0, 19.2)]
        poly(K("Roof"), q + [(p[0], p[1], p[2] - 0.8) for p in q],
             [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
        m.collider((TY0 - YE + 1.2, XO + 0.9 - 10.8, 5.2), (sx * (10.8 + (XO + 0.9 - 10.8) / 2), (TY0 + YE - 1.2) / 2,
                                                              19.2 + 2.6), r=(0, 0, -90 * sx), shape="Wedge")
        # buttress piers with pinnacles and flying arches
        for y in pil + [YE - 1.0]:
            xa, xb = sorted((sx * XO, sx * (XO + 3.4)))
            bxs(w2, xa, y - 1.1, -1.0, xb, y + 1.1, 13.0, bevel=0.1)
            xa2, xb2 = sorted((sx * XO, sx * (XO + 2.6)))
            bxs(w2, xa2, y - 0.9, 13.0, xb2, y + 0.9, 30.0, bevel=0.1)
            poly(w2, [(sx * XO, y - 1.1, 13.0), (sx * (XO + 3.4), y - 1.1, 13.0), (sx * (XO + 3.4), y + 1.1, 13.0),
                      (sx * XO, y + 1.1, 13.0), (sx * (XO + 2.6), y - 1.1, 14.4), (sx * (XO + 2.6), y + 1.1, 14.4),
                      (sx * XO, y - 1.1, 14.4), (sx * XO, y + 1.1, 14.4)],
                 [(3, 2, 1, 0), (0, 1, 4, 6), (1, 2, 5, 4), (2, 3, 7, 5), (3, 0, 6, 7), (6, 4, 5, 7)])
            bxs(tp, xa2 - 0.15, y - 1.05, 29.6, xb2 + 0.15, y + 1.05, 30.2, bevel=0.05)
            pinnacle(K, (sx * (XO + 1.3), y, 30.2), w=1.4, h=6.0)
            m.collider((3.4, 2.2, 31.0), (sx * (XO + 1.7), y, 14.5))
            if y > YE:  # the flying arch, from the pier top over the aisle roof to the clerestory
                top = [(sx * (XO + 0.4), 29.6), (sx * 10.8, 35.4)]
                bot = []
                a_, c_, b_ = V(10.8, 0, 32.4), V(16.1, 0, 31.4), V(XO + 0.4, 0, 24.6)
                for t in angles(0.0, 1.0, 10):  # the arched underside, bowing up between wall and pier
                    p_ = a_ * (1 - t) ** 2 + c_ * 2 * t * (1 - t) + b_ * t * t
                    bot.append((sx * p_.x, p_.z))
                outline = [top[0], top[1]] + bot
                w2.plate(outline, 1.2, at=(0, y, 0))
                stroke(tp, V(sx * (XO + 0.4), y, 29.9), V(sx * 10.8, y, 35.7), V(0, 0, 1), 1.4, 0.5)

    # -- arcade: clustered pillars, pointed arches, clerestory with stained glass --
    for sx in (-1, 1):
        for y in pil:
            x = sx * XC
            ti.lathe([(1.7, 0.0), (1.7, 1.0), (0.0, 1.2)], (x, y, FL - 0.2), segments=8, roll=22.5)
            cp.cylinder(1.0, 1.0, (x, y, FL + 1.0), (x, y, ZS - 1.0), segments=12)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                cp.cylinder(0.34, 0.34, (x + dx * 1.0, y + dy * 1.0, FL + 1.0), (x + dx * 1.0, y + dy * 1.0, ZS - 1.0),
                            segments=6)
            ti.lathe([(1.15, 0.0), (1.7, 0.8), (1.7, 1.0), (0.0, 1.0)], (x, y, ZS - 1.0), segments=8)
            cp.cylinder(0.36, 0.36, (x - sx * 0.9, y, ZS), (x - sx * 0.9, y, ZV), segments=6)
            bxs(ti, x - sx * 0.9 - 0.5, y - 0.5, ZV - 0.6, x - sx * 0.9 + 0.5, y + 0.5, ZV, bevel=0.05)
            col(m, x - 1.4, y - 1.4, FL, x + 1.4, y + 1.4, ZS)
        for k, (ya, yb) in enumerate(bays):
            ym = (ya + yb) / 2
            L = ya - yb
            f = Face((sx * XC, ym, 0), -90 * sx, L)

            def lx(yy, ym=ym):
                return -(yy - ym) if sx > 0 else (yy - ym)

            ra = 0.0 if ya >= TY0 else 1.35
            rb = 0.0 if yb <= YE else 1.35
            ca, cb = lx(ya - ra), lx(yb + rb)
            xc_ = (ca + cb) / 2
            hw = abs(ca - cb) / 2
            xa, xb = sorted((lx(ya), lx(yb)))
            spandrel(wp, f, xc_, ZS, hw, ZA, -0.8, 0.8, xa=xa, xb=xb)
            arch_frame(f, ti, xc_, ZS, hw, "pointed", 0.4, 0.3, y0=-1.1, n=8)
            w = 3.6 if L > 7 else 3.0
            hole = opening(0, 25.6, w, 8.0, "pointed", 8)
            holed_wall(wu, f, -L / 2, L / 2, ZA, ZC, hole, -0.8, 0.8, n=12)
            stained_glass(K, f, 0, 25.6, w, 8.0, y=0.0, lights=2, colors=GLASS_SETS[(k + 2) % 4])
            s = 25.6 + 8.0 - arch_rise(w / 2, "pointed")
            arch_frame(f, tp, 0, s, w / 2, "pointed", 0.4, 0.3, y0=0.8, n=8)
        bxs(tp, min(sx * 9.2, sx * 11.4), YE - 0.4, ZC - 0.9, max(sx * 9.2, sx * 11.4), TY0, ZC + 0.1, bevel=0.06)
        col(m, min(sx * 9.2, sx * 10.8), YE, ZS, max(sx * 9.2, sx * 10.8), TY0, ZC)

    # -- the nave vault (pointed barrel, with ribs) and the roof over it --
    vp = K("Vault")
    R = 2 * 9.2 * 0.62
    ccx = 9.2 - R
    at = math.acos((R - 9.2) / R)
    n = 8
    inner = [(ccx + math.cos(a) * R, ZV + math.sin(a) * R) for a in angles(0, at, n)]
    outer = [(ccx + math.cos(a) * (R + 1.0), ZV + math.sin(a) * (R + 1.0)) for a in angles(0, at, n)]
    inner[-1] = (0.0, inner[-1][1])
    outer[-1] = (0.0, ZV + math.sqrt((R + 1.0) ** 2 - ccx * ccx))
    apex = inner[-1][1]
    for s_ in (-1, 1):
        for i in range(n):
            q2 = [inner[i], inner[i + 1], outer[i + 1], outer[i]]
            pts = [(s_ * x, YE, z) for x, z in q2] + [(s_ * x, YF, z) for x, z in q2]
            poly(vp, pts, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
    prof = [(-0.35, -0.35), (0.35, -0.35), (0.35, 0.35), (-0.35, 0.35)]
    for y in pil + [TY0, YE + 0.4, YF - 0.4]:
        half = [V(ccx + math.cos(a) * (R - 0.3), y, ZV + math.sin(a) * (R - 0.3)) for a in angles(0, at, n)]
        half[-1] = V(0.0, y, half[-1].z)
        ti.tube(half, 1.0, profile=prof, up=(0, 1, 0))
        ti.tube([V(-p.x, p.y, p.z) for p in half], 1.0, profile=prof, up=(0, 1, 0))
        gp.ball(0.55, (0, y, apex - 0.45), segments=6, rings=4)
    bxs(ti, -0.35, YE, apex - 0.7, 0.35, YF, apex + 0.1, bevel=0)
    gable_roof(K("Roof"), 0, -2.0, 12.4, 44.0, ZC - 0.4, 17.4, axis="y", bands=4, ridge_part=K("RoofDark"))
    col_gable(m, 0, -2.0, 12.4, 44.0, ZC - 0.4, 17.4, axis="y")
    # gold cresting along the nave ridge
    for k in range(-20, 21, 2):
        gp.cylinder(0.12, 0.0, (0, -2.0 + k * 2.0, ZC + 17.4), (0, -2.0 + k * 2.0, ZC + 18.6), segments=4)

    # -- west front: lower wall round the doorway, rose window wall, gable --
    DW, DH = 8.0, 15.0
    d_spring = FL + DH - arch_rise(DW / 2, "pointed")
    fw_ = Face((0, TY1, 0), 0, 20)
    for sg in (-1, 1):
        fw_.boxs(wp, sg * DW / 2, -2.0, 0.0, sg * 10.0, 0.0, 22.0, bevel=0.06)
    spandrel(wp, fw_, 0, d_spring, DW / 2, 22.0, -2.0, 0.0)
    rose_c = (0.0, 31.0)
    rr = 6.0
    circle = [(rose_c[0] + math.cos(a) * rr, rose_c[1] + math.sin(a) * rr) for a in angles(0, TAU, 24)[:-1]]
    holed_wall(wp, fw_, -10.0, 10.0, 22.0, 40.0, circle, -2.0, 0.0, n=16)
    fw_.plate(wp, [(-12.4, 38.4), (12.4, 38.4), (0.0, 56.0)], 2.1, -1.0)
    window(K, fw_, 0, 45.5, 2.6, 2.6, top="round", curtain=None, mullion=False, frame_key="Trim")
    fw_.box(gp, (0.5, 0.5, 3.4), 0, -0.8, 57.4, bevel=0)
    fw_.box(gp, (2.0, 0.5, 0.5), 0, -0.8, 58.2, bevel=0)
    for sg in (-1, 1):
        stroke(tp, fw_.p(sg * 12.8, 0.3, 38.2), fw_.p(0, 0.3, 56.4), V(0, 0, 1), 0.9, 0.7, bevel=0.05)
    # rose window: blue base, red and gold petals, a glowing heart, iron spokes, stone rings
    rc = fw_.p(rose_c[0], -1.0, rose_c[1])
    fw_.plate(K("GlassBlue"), circle, 0.1, -1.0)
    for k in range(12):
        a0, a1 = TAU * k / 12 + 0.06, TAU * (k + 1) / 12 - 0.06
        am = (a0 + a1) / 2
        pet = [(math.cos(a0) * 2.6, math.sin(a0) * 2.6), (math.cos(a0) * 5.3, math.sin(a0) * 5.3),
               (math.cos(am) * 5.8, math.sin(am) * 5.8), (math.cos(a1) * 5.3, math.sin(a1) * 5.3),
               (math.cos(a1) * 2.6, math.sin(a1) * 2.6)]
        pet = [(rose_c[0] + x, rose_c[1] + z) for x, z in pet]
        for sy in (-1, 1):
            fw_.plate(K("GlassRed" if k % 2 == 0 else "GlassGold"), pet, 0.05, -1.0 + sy * 0.09)
        stroke(ip, fw_.p(rose_c[0] + math.cos(a0 - 0.06) * 1.3, -1.0, rose_c[1] + math.sin(a0 - 0.06) * 1.3),
               fw_.p(rose_c[0] + math.cos(a0 - 0.06) * 6.0, -1.0, rose_c[1] + math.sin(a0 - 0.06) * 6.0), fw_.n,
               0.22, 0.4)
    disc = [(rose_c[0] + math.cos(a) * 1.4, rose_c[1] + math.sin(a) * 1.4) for a in angles(0, TAU, 12)[:-1]]
    fw_.plate(K("RoseGlow"), disc, 0.4, -1.0)
    for r_ in (1.4, 2.6, 6.0):
        ip.torus(r_, 0.16, rc, r=fw_.rot(90, 0, 0), segments=24, sides=4)
    for yy in (0.25, -2.25):
        (tp if yy > 0 else ti).torus(rr + 0.35, 0.4, fw_.p(rose_c[0], yy, rose_c[1]), r=fw_.rot(90, 0, 0), segments=28, sides=6)
    col(m, -10.0, YF, FL, -DW / 2, TY1, 40.0)
    col(m, DW / 2, YF, FL, 10.0, TY1, 40.0)
    col(m, -DW / 2, YF, FL + DH, DW / 2, TY1, 40.0)
    # -- portal: deep pointed archivolts, a gable with a sunburst, pinnacles, lanterns, steps --
    pf = Face((0, TY1 + 3.0, 0), 0, 18)
    hwd = DW / 2
    for i, g in enumerate((1.8, 1.2, 0.6)):  # three splayed orders of archivolts stepping in to the door
        y0_, y1_ = -1.0 * (i + 1), -1.0 * i
        for sg in (-1, 1):
            pf.boxs(w2, sg * (hwd + g), y0_, 0.0, sg * 9.0, y1_, 19.0, bevel=0.06)
            pf.cyl(cp, 0.3, 0.3, (sg * (hwd + g), y1_ - 0.05, FL), (sg * (hwd + g), y1_ - 0.05, d_spring), segments=6)
            pf.box(tp, (0.9, 0.9, 0.5), sg * (hwd + g), y1_ - 0.05, d_spring - 0.25, bevel=0.05)
        spandrel(w2, pf, 0, d_spring, hwd, 19.0, y0_, y1_, xa=-9.0, xb=9.0, grow=g)
        arch_frame(pf, tp, 0, d_spring, hwd, "pointed", 0.5, 0.4, y0=y1_ - 0.2, n=10, grow=g - 0.25)
    for sg in (-1, 1):
        pinnacle(K, pf.p(sg * 8.4, -1.5, 19.0), w=1.6, h=8.0)
        wall_lantern(K, pf, sg * 7.6, 7.5)
    pf.box(tp, (18.6, 3.6, 0.8), 0, -1.5, 19.2, bevel=0.08)
    pf.plate(w2, [(-8.6, 19.6), (8.6, 19.6), (0.0, 28.6)], 1.4, -1.2)
    for sg in (-1, 1):
        stroke(tp, pf.p(sg * 9.0, -0.4, 19.4), pf.p(0, -0.4, 29.0), V(0, 0, 1), 1.0, 0.6, bevel=0.05)
    sunburst(gp, pf, 0, 23.4, 2.7, y=-0.45, rays=16, th=0.25)
    finial(gp, pf.p(0, -1.0, 28.8), 1.0)
    col(m, -9.0, TY1, 0.0, -hwd - 0.6, TY1 + 3.0, 19.0)
    col(m, hwd + 0.6, TY1, 0.0, 9.0, TY1 + 3.0, 19.0)
    col(m, -hwd - 0.6, TY1, FL + DH, hwd + 0.6, TY1 + 3.0, 28.0)
    bxs(fp, -9.0, TY1 - 0.1, -2.0, 9.0, TY1 + 3.0, FL, bevel=0.06)
    col(m, -9.0, TY1 - 2.0, -2.0, 9.0, TY1 + 3.0, FL)
    stairs(fp, Face((0, TY1 + 3.0, 0), 0), 0, 26.0, FL, 3, tread=1.4, m=m)
    # open doors swung back into the nave
    for sg in (-1, 1):
        bxs(K("Door"), min(sg * DW / 2, sg * (DW / 2 - 0.35)), YF - DW / 2 - 0.2, FL, max(sg * DW / 2, sg * (DW / 2 - 0.35)),
            YF - 0.2, FL + 11.0, bevel=0.06)
        for zz in (FL + 2.5, FL + 8.5):
            bxs(ip, min(sg * (DW / 2 - 0.45), sg * (DW / 2 + 0.1)), YF - 3.5, zz - 0.2,
                max(sg * (DW / 2 - 0.45), sg * (DW / 2 + 0.1)), YF - 0.3, zz + 0.2, bevel=0)
        col(m, min(sg * DW / 2, sg * (DW / 2 - 0.4)), YF - 3.7, FL, max(sg * DW / 2, sg * (DW / 2 - 0.4)), YF, FL + 11)

    # -- west towers with belfries and spires --
    for sx in (-1, 1):
        tx0, tx1 = sorted((sx * 10.0, sx * 25.0))
        tcx, tcy = sx * 17.5, (TY0 + TY1) / 2
        bxs(fp, tx0 - 0.6, TY0 - 0.6, -2.0, tx1 + 0.6, TY1 + 0.6, 0.8, bevel=0.1)
        bxs(wp, tx0, TY0, 0.0, tx1, TY1, 57.0, bevel=0.12)
        for zz in (19.0, 40.0):
            band(tp, tcx, tcy, 7.5, 7.5, zz - 0.4, zz + 0.4, out=0.35)
        for cxs, cys in ((sx * 25.0, TY1), (sx * 25.0, TY0), (sx * 10.0, TY1)):
            for (z0, z1b, o) in ((-1.0, 20.0, 1.5), (20.0, 40.0, 1.1), (40.0, 54.0, 0.75)):
                bxs(w2, cxs - o, cys - o, z0, cxs + o, cys + o, z1b, bevel=0.1)
            pinnacle(K, (cxs, cys, 54.0), w=1.4, h=7.0)
        T = faces(tcx, tcy, 7.5, 7.5)
        for s_ in ("front", "left", "right", "back"):
            f = T[s_]
            outer_side = (s_ == "right" and sx > 0) or (s_ == "left" and sx < 0)
            if s_ in ("front",) or outer_side:
                for x in (-2.0, 2.0):
                    window(K, f, x, 24.0, 2.2, 12.0, top="pointed", curtain=None, frame_key="Trim", fw=0.4,
                           mullion=False)
            window(K, f, 0, 42.5, 4.4, 11.0, top="pointed", curtain=None, glass="WindowDark", frame_key="Trim",
                   fw=0.5, mullion=True)
            for zz in (44.5, 46.5, 48.5):  # louvres
                f.box(K("Wood"), (4.2, 0.2, 0.35), 0, 0.25, zz, bevel=0)
        banner(K, T["front"], 0, 17.5, 3.2, 12.0, y=0.4, cloth="Banners", emblem="crown")
        band(tp, tcx, tcy, 7.5, 7.5, 56.2, 57.4, out=0.7)
        merlons(tp, tcx, tcy, 8.1, 8.1, 57.4, h=1.4, w=1.3, gap=1.0, th=0.7)
        cone_roof(K("Roof"), (tcx, tcy), 6.9, 57.4, 32.0, bands=5, lip=0.25, segs=8, roll=22.5)
        finial(gp, (tcx, tcy, 89.0), 1.6)
        bxs(gp, tcx - 0.18, tcy - 0.18, 91.5, tcx + 0.18, tcy + 0.18, 94.0, bevel=0)
        bxs(gp, tcx - 0.9, tcy - 0.15, 92.6, tcx + 0.9, tcy + 0.15, 93.0, bevel=0)
        for a in (0, 90, 180, 270):  # lucarnes on the spire
            d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
            p = V(tcx, tcy, 0) + d * 6.0
            f = Face((p.x, p.y, 0), a - 90)
            f.boxs(w2, -1.1, -2.2, 62.0, 1.1, 0.0, 65.4, bevel=0.06)
            poly(K("Roof"), [f.p(-1.4, 0.3, 65.4), f.p(1.4, 0.3, 65.4), f.p(0, 0.3, 67.4),
                             f.p(-1.4, -2.4, 65.4), f.p(1.4, -2.4, 65.4), f.p(0, -2.4, 67.4)],
                 [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
            window(K, f, 0, 62.4, 1.2, 2.6, top="pointed", curtain=None, glass="WindowDark", mullion=False,
                   sill=False, fw=0.25, depth=0.3, frame_key="Trim")
        col(m, tx0 - 1.5, TY0 - 1.5, -2.0, tx1 + 1.5, TY1 + 1.5, 57.0)
        col_round(m, tcx, tcy, 6.0, 57.0, 72.0)
    # narthex banners on the tower walls inside
    for sx in (-1, 1):
        f = Face((sx * 10.0, 33.0, 0), 90 * sx)
        banner(K, f, 0, 22.0, 3.0, 10.0, y=0.3, cloth="BannersRed", emblem="sun")

    # -- east end: wall with the great east window, aisle-end windows, gable and corner buttresses --
    fe = Face((0, YE - 2.0, 0), 180, 42)
    ew_hole = opening(0, 12.0, 12.0, 23.0, "pointed", 10)
    holed_wall(wu, fe, -10.0, 10.0, 0.0, 40.0, ew_hole, -2.0, 0.0, n=18)
    stained_glass(K, fe, 0, 12.0, 12.0, 23.0, y=-1.0, lights=3, colors=("GlassBlue", "GlassRed", "GlassGold"))
    s = 12.0 + 23.0 - arch_rise(6.0, "pointed")
    arch_frame(fe, tp, 0, s, 6.0, "pointed", 0.6, 0.4, y0=0.0, n=10)
    fe.plate(wp, [(-12.4, 38.4), (12.4, 38.4), (0.0, 56.0)], 2.1, -1.0)
    for sg in (-1, 1):  # close the ends of the lean-to aisle roofs
        fe.plate(wp, [(sg * 10.0, 19.0), (sg * 20.9, 19.0), (sg * 10.0, 24.2)], 1.9, -1.0)
    window(K, fe, 0, 44.0, 3.0, 3.0, top="round", curtain=None, mullion=False, frame_key="Trim")
    fe.box(gp, (0.5, 0.5, 3.4), 0, -0.8, 57.4, bevel=0)
    fe.box(gp, (2.0, 0.5, 0.5), 0, -0.8, 58.2, bevel=0)
    for sg in (-1, 1):
        x = sg * 15.25
        hole = opening(x, 4.5, 3.4, 11.0, "pointed", 8)
        holed_wall(wp, fe, min(sg * 10.0, sg * 21.0), max(sg * 10.0, sg * 21.0), 0.0, 19.0, hole, -2.0, 0.0, n=12)
        stained_glass(K, fe, x, 4.5, 3.4, 11.0, y=-1.0, lights=2, colors=GLASS_SETS[1 + sg])
        for (z0, z1b, o) in ((-1.0, 16.0, 1.6), (16.0, 30.0, 1.1)):
            bxs(w2, sg * 21.0 - o, YE - 2.0 - o, z0, sg * 21.0 + o, YE - 2.0 + o, z1b, bevel=0.1)
        pinnacle(K, (sg * 21.0, YE - 2.0, 30.0), w=1.6, h=7.0)
        for (z0, z1b, o) in ((-1.0, 24.0, 1.3), (24.0, 38.0, 0.9)):
            bxs(w2, sg * 10.6 - o, YE - 2.6 - o, z0, sg * 10.6 + o, YE - 2.6 + o, z1b, bevel=0.1)
        pinnacle(K, (sg * 10.6, YE - 2.6, 38.0), w=1.4, h=6.5)
    col(m, -XO, YE - 2.0, FL, XO, YE, 40.0)

    # -- fleche on the ridge --
    fy = -6.0
    wp.lathe([(2.7, 0.0), (2.7, 6.0)], (0, fy, 53.0), segments=8, roll=22.5)
    K("WindowDark").lathe([(2.75, 0.0), (2.75, 3.4)], (0, fy, 54.6), segments=8, roll=22.5)
    for k in range(8):
        a = TAU * k / 8
        cp.cylinder(0.3, 0.3, (math.cos(a) * 2.85, fy + math.sin(a) * 2.85, 54.4),
                    (math.cos(a) * 2.85, fy + math.sin(a) * 2.85, 58.2), segments=6)
    tp.lathe([(3.2, 0.0), (3.2, 0.7), (2.6, 0.7)], (0, fy, 58.6), segments=8, roll=22.5)
    cone_roof(K("Roof"), (0, fy), 3.0, 59.3, 17.0, bands=4, lip=0.2, segs=8, roll=22.5)
    finial(gp, (0, fy, 76.0), 1.1)
    col_round(m, 0, fy, 2.8, 53.0, 62.0)

    # -- interior: pews, sanctuary steps, altar, reredos, pulpit, organ gallery, lights --
    pw = K("Pews")
    for k in range(16):
        y = 24.0 - 3.2 * k
        for sx in (-1, 1):
            x0, x1 = sorted((sx * 2.1, sx * 8.4))
            bxs(pw, x0, y - 0.6, FL + 1.1, x1, y + 0.6, FL + 1.45, bevel=0)
            bxs(pw, x0, y + 0.6, FL + 0.5, x1, y + 0.85, FL + 3.4, bevel=0)
            for xe in (x0 + 0.2, x1 - 0.2):
                bxs(pw, xe - 0.2, y - 0.75, FL, xe + 0.2, y + 0.9, FL + 3.0, bevel=0)
                pw.ball((0.24, 0.85, 0.5), (xe, y + 0.07, FL + 3.0), segments=6, rings=3)
            col(m, x0, y - 0.75, FL, x1, y + 0.6, FL + 1.45)
            col(m, x0, y + 0.6, FL, x1, y + 0.9, FL + 3.4)
    steps_ = [(-29.5, -31.7, 0.5), (-31.7, -33.9, 1.0), (-33.9, YE, 1.5)]
    for (ya, yb, h) in steps_:
        bxs(K("Floor"), -9.2, yb, FL - 0.2, 9.2, ya, FL + h, bevel=0.06)
        bxs(ti, -9.2, ya - 0.25, FL + h - 0.12, 9.2, ya + 0.05, FL + h + 0.02, bevel=0)
        col(m, -9.2, yb, FL, 9.2, ya, FL + h)
    zt = FL + 1.5
    ay = -38.8
    bxs(ti, -3.6, ay - 1.3, zt, 3.6, ay + 1.3, zt + 3.0, bevel=0.1)
    bxs(ti, -3.9, ay - 1.5, zt + 3.0, 3.9, ay + 1.5, zt + 3.35, bevel=0.06)
    bxs(gp, -2.6, ay + 1.3, zt + 0.5, 2.6, ay + 1.42, zt + 2.6, bevel=0)
    bxs(K("Linen"), -4.0, ay - 1.6, zt + 3.35, 4.0, ay + 1.6, zt + 3.5, bevel=0.04)
    bxs(K("Linen"), -4.0, ay + 1.45, zt + 1.6, 4.0, ay + 1.62, zt + 3.5, bevel=0)
    bxs(K("Carpet"), -0.9, ay + 1.5, zt + 1.4, 0.9, ay + 1.68, zt + 3.45, bevel=0)
    bxs(gp, -0.6, ay + 1.62, zt + 1.6, 0.6, ay + 1.72, zt + 3.0, bevel=0)
    col(m, -3.9, ay - 1.5, zt, 3.9, ay + 1.5, zt + 3.5)
    flames = K.extra("AltarFlames", (255, 196, 110), "Neon", smooth=False, glow={"range": 22, "brightness": 1.4})
    wax = K("Wax")
    for x in (-2.8, 2.8):
        gp.lathe([(0.0, 0.0), (0.5, 0.0), (0.2, 0.25), (0.14, 1.2), (0.32, 1.35), (0.3, 1.5), (0.0, 1.5)],
                 (x, ay, zt + 3.5), segments=8)
        wax.cylinder(0.14, 0.14, (x, ay, zt + 5.0), (x, ay, zt + 6.3), segments=6)
        flames.horn((x, ay, zt + 6.3), (0, 0, 1), 0.5, 0.13, segments=5, steps=2)
    gp.cylinder(0.2, 0.2, (0, ay, zt + 3.5), (0, ay, zt + 6.6), segments=6)
    gp.box((1.6, 0.3, 0.3), (0, ay, zt + 5.9))
    # candle stands round the sanctuary
    for (x, y) in ((-7.5, -31.0), (7.5, -31.0), (-7.5, -41.5), (7.5, -41.5)):
        z0 = FL + (0.5 if y > -31.7 else 1.5)
        ip.lathe([(0.0, 0.0), (0.7, 0.0), (0.35, 0.25), (0.12, 0.5), (0.1, 4.2), (0.55, 4.4), (0.5, 4.6), (0.0, 4.6)],
                 (x, y, z0), segments=8)
        wax.cylinder(0.24, 0.24, (x, y, z0 + 4.6), (x, y, z0 + 5.8), segments=8)
        flames.horn((x, y, z0 + 5.8), (0, 0, 1), 0.7, 0.2, segments=5, steps=2)
        col(m, x - 0.6, y - 0.6, z0, x + 0.6, y + 0.6, z0 + 5.8)
    # reredos: a gilded screen under the east window
    rf = Face((0, YE, 0), 0, 14)
    rf.boxs(ti, -6.5, 0.0, zt, 6.5, 0.8, zt + 9.0, bevel=0.08)
    for x in (-6.0, -2.0, 2.0, 6.0):
        rf.boxs(gp, x - 0.3, 0.8, zt + 0.3, x + 0.3, 1.05, zt + 8.5, bevel=0)
        pinnacle(K, rf.p(x, 0.4, zt + 9.0), w=0.8, h=3.0, key="Trim")
    for x in (-4.0, 0.0, 4.0):
        window(K, rf, x, zt + 1.0, 2.6, 7.0, top="pointed", curtain=None, glass="GlassGold", frame_key="Gold",
               fw=0.25, depth=1.0, mullion=False, sill=False)
    sunburst(gp, rf, 0, zt + 11.5, 2.2, y=0.5, rays=16, th=0.3)
    col(m, -6.5, YE, zt, 6.5, YE + 0.8, zt + 9.0)
    m.spot("Priest", (0, -41.4, zt), facing=0)
    # pulpit against a pillar
    px_, py_ = -7.6, -21.5
    ti.lathe([(0.0, 0.0), (0.9, 0.0), (0.5, 0.4), (0.4, 3.0), (1.2, 3.6), (0.0, 3.6)], (px_, py_, FL), segments=8)
    pw.lathe([(1.25, 0.0), (1.45, 0.3), (1.45, 2.2), (1.6, 2.4), (1.6, 2.6), (1.1, 2.6), (1.1, 0.3), (0.0, 0.3)],
             (px_, py_, FL + 3.6), segments=8)
    gp.torus(1.5, 0.08, (px_, py_, FL + 5.0), segments=16, sides=4)
    for i in range(4):
        bxs(pw, px_ - 0.9 - 0.0, py_ + 1.6 + i * 0.9, FL, px_ + 0.4, py_ + 2.5 + i * 0.9, FL + 3.6 - i * 0.9,
            bevel=0.04)
    col(m, px_ - 1.6, py_ - 1.6, FL, px_ + 1.6, py_ + 1.6, FL + 6.2)
    col(m, px_ - 0.9, py_ + 1.6, FL, px_ + 0.4, py_ + 5.2, FL + 3.6)
    # organ gallery over the entrance
    gy0 = 32.5
    bxs(ti, -9.2, gy0, 11.5, 9.2, YF, 12.6, bevel=0.08)
    baluster_line(ti, K("Balusters"), (-9.0, gy0 + 0.4), (9.0, gy0 + 0.4), 12.6, h=2.2, depth=0.6)
    for x in (-5.5, 5.5):
        column(cp, ti, (x, gy0 + 1.0, FL), 11.5 - FL, 0.55, order="doric", segs=10)
        col(m, x - 0.8, gy0 + 0.2, FL, x + 0.8, gy0 + 1.8, 11.5)
    bxs(pw, -7.0, 37.4, 12.6, 7.0, YF, 17.0, bevel=0.08)
    bxs(pw, -7.3, 37.2, 16.8, 7.3, YF, 17.4, bevel=0.06)
    for i in range(15):
        x = -6.3 + 0.9 * i
        hgt = 5.0 + 4.5 * math.sin(PI * i / 14)
        gp.cylinder(0.36, 0.36, (x, 36.9, 14.0), (x, 36.9, 14.0 + hgt), segments=8)
        gp.cylinder(0.36, 0.0, (x, 36.9, 14.0), (x, 36.9, 13.2), segments=8)
        K("WindowDark").box((0.4, 0.1, 0.25), (x, 36.5, 15.2))
    col(m, -9.2, gy0, 11.5, 9.2, YF, 12.6)
    col(m, -9.2, gy0, 12.6, 9.2, gy0 + 0.8, 14.8)
    col(m, -7.3, 37.2, 12.6, 7.3, YF, 17.4)
    # chandeliers (each its own light)
    for i, y in enumerate((14.0, -2.0, -18.0)):
        cz = 25.0
        fl = K.extra(f"Chandelier{i + 1}", (255, 204, 120), "Neon", smooth=False,
                     glow={"range": 32, "brightness": 1.6})
        gp.torus(3.4, 0.2, (0, y, cz), segments=16, sides=4)
        gp.torus(2.0, 0.16, (0, y, cz + 1.4), segments=12, sides=4)
        gp.lathe([(0.0, 0.0), (0.6, 0.4), (0.8, 1.2), (0.4, 1.9), (0.2, 2.6), (0.0, 3.0)], (0, y, cz - 1.4),
                 segments=8)
        for k in range(6):
            a = TAU * k / 6
            gp.cylinder(0.08, 0.08, (0, y, cz + 1.0), (math.cos(a) * 3.4, y + math.sin(a) * 3.4, cz), segments=4)
        for k in range(8):
            a = TAU * k / 8
            p = V(math.cos(a) * 3.4, y + math.sin(a) * 3.4, cz)
            wax.cylinder(0.13, 0.13, p, p + V(0, 0, 0.8), segments=5)
            fl.horn(p + V(0, 0, 0.8), (0, 0, 1), 0.45, 0.12, segments=4, steps=2)
        for k in range(6):
            a = TAU * k / 6 + 0.3
            p = V(math.cos(a) * 2.0, y + math.sin(a) * 2.0, cz + 1.4)
            wax.cylinder(0.12, 0.12, p, p + V(0, 0, 0.7), segments=5)
            fl.horn(p + V(0, 0, 0.7), (0, 0, 1), 0.4, 0.11, segments=4, steps=2)
        ip.cylinder(0.1, 0.1, (0, y, cz + 1.6), (0, y, apex - 0.6), segments=4)
    # wall sconces in the aisles
    for sx in (-1, 1):
        sc = K.extra("Sconces" + ("L" if sx < 0 else "R"), (255, 200, 116), "Neon", smooth=False,
                     glow={"range": 18, "brightness": 1.0})
        for y in pil:
            f = Face((sx * XI, y, 0), 90 * sx)
            f.box(ip, (0.6, 0.3, 0.9), 0, 0.15, 9.0, bevel=0)
            stroke(ip, f.p(0, 0.2, 8.8), f.p(0, 0.9, 9.6), V(0, 0, 1), 0.15, 0.15)
            ip.lathe([(0.0, 0.0), (0.35, 0.05), (0.3, 0.2), (0.0, 0.15)], f.p(0, 0.95, 9.6), segments=6)
            wax.cylinder(0.12, 0.12, f.p(0, 0.95, 9.75), f.p(0, 0.95, 10.4), segments=5)
            sc.horn(f.p(0, 0.95, 10.4), (0, 0, 1), 0.42, 0.12, segments=4, steps=2)
    # east-end banners either side of the great window
    for sg in (-1, 1):
        banner(K, rf, sg * 8.4, 31.0, 2.4, 9.0, y=0.35, cloth="Banners" if sg < 0 else "BannersRed", emblem="crown")
    return m


def civic_meta(role):
    return {"Role": role, "Tier": "CityInner", "Enterable": False}


def round_rail(K, c, r, z, h=2.0, n=24, key="Iron"):
    """An iron railing round a circular balcony edge."""
    ip = K(key)
    for k in range(n):
        a = TAU * k / n
        ip.cylinder(0.08, 0.08, (c[0] + math.cos(a) * r, c[1] + math.sin(a) * r, z),
                    (c[0] + math.cos(a) * r, c[1] + math.sin(a) * r, z + h), segments=4)
    ip.torus(r, 0.12, (c[0], c[1], z + h), segments=max(16, n), sides=4)
    ip.torus(r, 0.07, (c[0], c[1], z + h * 0.45), segments=max(16, n), sides=4)


def rune_ring(part, c, r, z, tilt=(0, 0), glyphs=12, width=0.7):
    """A floating ring of glowing runes: a flat band with glyph strokes standing up on it."""
    M = G.place(V(c[0], c[1], z), (tilt[0], tilt[1], 0))
    R = G.rot(tilt[0], tilt[1], 0)
    n = 40
    rings = []
    for rr, zz in ((r, -0.15), (r + width, -0.15), (r + width, 0.15), (r, 0.15), (r, -0.15)):
        rings.append([M @ V(math.cos(a) * rr, math.sin(a) * rr, zz) for a in angles(0, TAU, n)[:-1]])
    part.loft(rings, cap_start=False, cap_end=False)
    shapes = [[((0, 0), (0, 1)), ((-0.35, 0.65), (0, 1)), ((0.35, 0.65), (0, 1))],
              [((-0.3, 0), (0.3, 1)), ((0.3, 0), (-0.3, 1))],
              [((0, 0), (0, 1)), ((-0.35, 0.5), (0.35, 0.5))],
              [((-0.3, 0), (-0.3, 1)), ((-0.3, 1), (0.3, 0.6)), ((-0.3, 0.45), (0.3, 0.1))]]
    for k in range(glyphs):
        a = TAU * k / glyphs
        d = V(math.cos(a), math.sin(a), 0)
        t = V(-math.sin(a), math.cos(a), 0)
        base = d * (r + width * 0.5)
        for (u0, v0), (u1, v1) in shapes[k % len(shapes)]:
            p0 = M @ (base + t * u0 * 1.1 + V(0, 0, 0.1 + v0 * 1.3))
            p1 = M @ (base + t * u1 * 1.1 + V(0, 0, 0.1 + v1 * 1.3))
            stroke(part, p0, p1, (R @ d), 0.24, 0.16)


def mage_tower():
    """A tall slender wizard's library tower: stepped plinth, three tapering storeys with balconies, a flared
    witch-hat roof, three floating glowing rune rings and a floating crystal over a gold crown."""
    m = G.Model("MageTower", "Building", meta=civic_meta("Civic"))
    K = Kit(m, colors={"Walls": (234, 230, 222), "Walls2": (210, 206, 214), "Roof": (52, 64, 130),
                       "Curtains": (96, 50, 150), "BannersRed": (92, 48, 150)})
    fp, wp, w2, tp, gp, ip = K("Foundation"), K("Walls"), K("Walls2"), K("Trim"), K("Gold"), K("Iron")
    arc = (176, 120, 255)
    c = (0.0, 0.0)
    # stepped octagonal plinth and porch steps
    fp.lathe([(10.6, 0.0), (10.6, 2.8), (0.0, 2.8)], (0, 0, -2.0), segments=8, roll=22.5)
    fp.lathe([(9.4, 0.0), (9.4, 0.8), (0.0, 0.8)], (0, 0, 0.8), segments=8, roll=22.5)
    tp.lathe([(8.6, 0.0), (8.6, 0.8), (0.0, 0.8)], (0, 0, 1.6), segments=8, roll=22.5)
    col_round(m, 0, 0, 10.0, -2.0, 2.4)
    # storeys: (radius, z0, z1)
    st = [(7.4, 2.4, 16.0), (6.8, 16.0, 30.0), (6.0, 30.6, 44.0), (5.3, 44.6, 57.0)]
    for i, (r, z0, z1) in enumerate(st):
        wp.cylinder(r, r, (0, 0, z0), (0, 0, z1), segments=20)
        tp.cylinder(r + 0.3, r + 0.3, (0, 0, z1 - 0.7), (0, 0, z1), segments=20)
        tp.cylinder(r + 0.25, r + 0.25, (0, 0, z0), (0, 0, z0 + 0.6), segments=20)
        col_round(m, 0, 0, r, z0, z1)
    # buttress ribs round the ground storey
    for k in range(8):
        a = TAU * k / 8 + PI / 8
        if abs(math.degrees(a) - 90) < 30:
            continue
        d = V(math.cos(a), math.sin(a), 0)
        bx(w2, (2.4, 1.2, 11.0), d * 7.9 + V(0, 0, 2.4 + 5.5), r=(0, 0, math.degrees(a)), bevel=0.08)
        poly(w2, [d * 7.3 + V(0, 0, 13.4) + V(-d.y, d.x, 0) * 0.6, d * 9.1 + V(0, 0, 13.4) + V(-d.y, d.x, 0) * 0.6,
                  d * 9.1 + V(0, 0, 13.4) - V(-d.y, d.x, 0) * 0.6, d * 7.3 + V(0, 0, 13.4) - V(-d.y, d.x, 0) * 0.6,
                  d * 7.3 + V(0, 0, 15.2) + V(-d.y, d.x, 0) * 0.6, d * 7.3 + V(0, 0, 15.2) - V(-d.y, d.x, 0) * 0.6],
             [(3, 2, 1, 0), (0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)])
    # windows: arched below, tall library windows, round windows up top
    for a in (0, 180, 225, 315, 135, 45):
        window(K, tower_face(c, 7.4, a), 0, 6.0, 2.2, 5.4, top="arch", fw=0.35, depth=0.45)
    for a in (30, 90, 150, 210, 270, 330):
        window(K, tower_face(c, 6.8, a), 0, 18.6, 2.4, 9.0, top="arch", fw=0.35, depth=0.45, keystone="Gold")
    for a in (45, 135, 225, 315):
        window(K, tower_face(c, 6.0, a), 0, 33.6, 2.2, 6.6, top="pointed", fw=0.35, depth=0.45)
    for a in (0, 90, 180, 270):
        window(K, tower_face(c, 5.3, a), 0, 48.0, 2.6, 2.6, top="round", fw=0.35, depth=0.45, mullion=True)
    # door porch
    ff = tower_face(c, 7.4, 90)
    ff.boxs(w2, -3.2, -1.0, 2.4, 3.2, 1.4, 11.6, bevel=0.1)
    fd = Face(ff.p(0, 1.4, 0), 0)
    door(K, fd, 0, 2.4, 3.6, 7.2, top="pointed", frame_key="Trim", keystone="Gold")
    poly(K("Roof"), [fd.p(-3.6, 0.4, 11.6), fd.p(3.6, 0.4, 11.6), fd.p(0, 0.4, 14.0),
                     fd.p(-3.6, -2.6, 11.6), fd.p(3.6, -2.6, 11.6), fd.p(0, -2.6, 14.0)],
         [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
    stairs(fp, Face(ff.p(0, 1.4, 0), 0), 0, 7.0, 2.4, 3, tread=1.3, m=m)
    for sg in (-1, 1):  # crystal lanterns on pedestals by the door
        p = fd.p(sg * 5.4, 2.2, 0)
        tp.lathe([(0.0, 0.0), (1.0, 0.0), (0.7, 0.4), (0.45, 3.2), (0.9, 3.6), (0.0, 3.6)], p + V(0, 0, 0.8),
                 segments=8)
        K.extra("CrystalSmall", (130, 210, 255), "Neon", smooth=False, glow={"range": 14, "brightness": 1.2}).gem(
            0.45, p + V(0, 0, 5.6), facets=6, height=2.0)
        col(m, p.x - 1.0, p.y - 1.0, 0, p.x + 1.0, p.y + 1.0, 4.4)
    # balconies on corbels with iron rails, and banners hanging from the first one
    for (r_out, zb_) in ((9.4, 30.0), (8.2, 44.0)):
        tp.lathe([(r_out, 0.0), (r_out, 0.6), (0.0, 0.6)], (0, 0, zb_ - 0.6), segments=20)
        tp.lathe([(r_out - 0.2, 0.0), (r_out - 2.4, -1.4), (0.0, -1.4)], (0, 0, zb_ - 0.6), segments=20)
        round_rail(K, c, r_out - 0.3, zb_, h=2.0, n=24)
        col_round(m, 0, 0, r_out, zb_ - 2.0, zb_ + 2.2)
    for a in (55, 125, 235, 305):
        banner(K, tower_face(c, 6.8, a), 0, 29.0, 2.2, 8.0, y=0.4, cloth="BannersRed", emblem="star")
    # side stair turret
    tcx, tcy = math.cos(math.radians(-50)) * 7.2, math.sin(math.radians(-50)) * 7.2
    wp.cylinder(2.4, 2.4, (tcx, tcy, 2.4), (tcx, tcy, 50.0), segments=12)
    tp.cylinder(2.8, 2.8, (tcx, tcy, 49.4), (tcx, tcy, 50.4), segments=12)
    cone_roof(K("Roof"), (tcx, tcy), 3.0, 50.4, 8.0, bands=3, lip=0.2, segs=12, flare=0.3)
    finial(gp, (tcx, tcy, 58.2), 0.7)
    for z in (10.0, 20.0, 30.0, 40.0):
        window(K, tower_face((tcx, tcy), 2.4, -50), 0, z, 0.9, 2.8, top="arch", curtain=None, glass="WindowDark",
               fw=0.25, depth=0.3, mullion=False, sill=False)
    col_round(m, tcx, tcy, 2.4, 2.4, 50.0)
    # top: corbelled cornice, flared witch-hat roof with dormers, gold collar, crown and floating crystal
    machicolations(K, c, 5.3, 57.0, n=16, h=1.6)
    zr = 58.6
    cone_roof(K("Roof"), c, 8.2, zr, 26.0, bands=6, lip=0.28, segs=20, flare=0.55)
    gp.lathe([(8.25, 0.0), (8.25, 0.35), (7.9, 0.35)], (0, 0, zr - 0.2), segments=20)
    for a in (90, 270):
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        f = Face((d.x * 6.0, d.y * 6.0, 0), a - 90)
        dormer(K, f, 0, zr + 2.6, w=2.4, h=3.0, d=3.0, top="arch", curtain="Curtains")
    gp.lathe([(1.2, 0.0), (1.5, 0.6), (1.0, 1.4), (0.5, 2.2), (0.2, 3.4), (0.0, 4.4)], (0, 0, zr + 24.6), segments=8)
    for k in range(4):
        a = TAU * k / 4 + PI / 4
        d = V(math.cos(a), math.sin(a), 0)
        gp.horn(V(0, 0, zr + 26.0) + d * 0.9, d * 0.6 + V(0, 0, 1), 3.6, 0.22, curve=-d * 1.0, segments=5, steps=5)
    cr = K.extra("Crystal", (120, 210, 255), "Neon", smooth=False, glow={"range": 40, "brightness": 2.0})
    zc = zr + 29.8
    cr.lathe([(0.0, 0.0), (1.3, 1.4), (1.6, 2.6), (1.6, 4.0), (1.3, 5.0), (0.0, 7.2)], (0, 0, zc), segments=6)
    for k in range(5):
        a = TAU * k / 5 + 0.4
        d = V(math.cos(a), math.sin(a), 0)
        cr.gem(0.4, d * 3.0 + V(0, 0, zc + 3.0 + (0.6 if k % 2 else -0.4)), facets=4, height=2.2)
    col_round(m, 0, 0, 7.0, zr, zr + 10.0)
    col_round(m, 0, 0, 3.6, zr + 10.0, zr + 22.0)
    # floating rune rings (each its own part so Studio can spin them)
    for i, (r, z, tilt) in enumerate(((10.6, 22.0, (7, 0)), (9.2, 51.0, (-8, 5)), (8.6, 70.0, (0, 9)))):
        rp = K.extra(f"RuneRing{i + 1}", arc if i != 1 else (110, 200, 255), "Neon", smooth=False,
                     glow={"range": 18, "brightness": 1.0})
        rune_ring(rp, c, r, z, tilt=tilt, glyphs=12 if i < 2 else 10, width=0.7)
    return m


def training_dummy(K, m, at, yaw=0.0):
    """A straw practice dummy on a post, with a crossbar and a battered shield."""
    x, y, z = at
    M = G.place(V(at), (0, 0, yaw))
    wd, st = K("Wood"), K("Straw")
    wd.cylinder(0.26, 0.22, M @ V(0, 0, 0), M @ V(0, 0, 6.2), segments=6)
    for r_ in (0, 90):
        wd.box((2.6, 0.4, 0.35), M @ V(0, 0, 0.2), r=(0, 0, yaw + r_))
    st.lathe([(0.4, 0.0), (1.05, 0.3), (1.15, 1.0), (1.0, 1.9), (0.45, 2.4)], M @ V(0, 0, 2.0), segments=8)
    st.ball(0.66, M @ V(0, 0, 5.05), segments=8, rings=6)
    wd.box((3.4, 0.3, 0.3), M @ V(0, 0, 4.2), r=(0, 0, yaw))
    for sg in (-1, 1):
        st.ball((0.42, 0.42, 0.5), M @ V(sg * 1.75, 0, 4.2), segments=6, rings=4)
    lp = K("Leather")
    for zz in (2.5, 3.6):
        lp.torus(1.14, 0.1, M @ V(0, 0, zz), segments=10, sides=3)
    sh = M @ V(0, 1.12, 3.2)
    wd.cylinder(0.85, 0.85, sh, M @ V(0, 1.34, 3.2), segments=10)
    K("Iron").torus(0.85, 0.09, M @ V(0, 1.24, 3.2), r=G.rot(90, 0, yaw), segments=10, sides=3)
    K("Iron").ball(0.2, M @ V(0, 1.4, 3.2), segments=6, rings=4)
    m.collider((1.4, 1.4, 6.2), (x, y, z + 3.1))


def weapon_rack(K, m, at, yaw=0.0):
    """A wooden rack of swords, spears and an axe."""
    M = G.place(V(at), (0, 0, yaw))
    wd, steel, gp = K("Wood"), K("Steel"), K("Gold")
    for sx in (-1, 1):
        wd.box((0.35, 0.35, 4.2), M @ V(sx * 2.6, 0, 2.1), r=(0, 0, yaw))
        wd.box((0.35, 1.6, 0.3), M @ V(sx * 2.6, 0, 0.15), r=(0, 0, yaw))
    for zz in (1.0, 3.6):
        wd.box((5.6, 0.3, 0.25), M @ V(0, -0.25, zz), r=(0, 0, yaw))
    for i, x in enumerate((-1.8, -1.1, -0.4)):
        steel.blade([(0.0, 0.16), (2.3, 0.13), (2.65, 0.0)], thickness=0.08, at=M @ V(x, 0.15, 1.05),
                    r=G.rot(-8, 0, yaw))
        gp.box((0.8, 0.15, 0.15), M @ V(x, 0.15, 1.0), r=(0, 0, yaw))
        K("Leather").cylinder(0.08, 0.08, M @ V(x, 0.15, 0.95), M @ V(x, 0.15, 0.3), segments=5)
    for x in (0.5, 1.2):
        wd.cylinder(0.09, 0.09, M @ V(x, 0.2, 0.0), M @ V(x, 0.0, 6.0), segments=5)
        steel.cylinder(0.18, 0.0, M @ V(x, 0.0, 6.0), M @ V(x, 0.0, 6.8), segments=4)
    wd.cylinder(0.1, 0.1, M @ V(2.0, 0.25, 0.0), M @ V(2.0, 0.0, 4.4), segments=5)
    steel.plate([(0.0, -0.6), (0.9, -0.8), (1.0, 0.0), (0.9, 0.8), (0.0, 0.6)], 0.12, at=M @ V(2.0, 0.02, 4.0),
                r=G.rot(0, 0, yaw))
    m.collider((5.8, 1.6, 4.4), V(at) + V(0, 0, 2.2), r=(0, 0, yaw))


def archery_target(K, m, at, yaw=0.0):
    """A round straw target with painted rings on a wooden easel."""
    M = G.place(V(at), (0, 0, yaw))
    wd = K("Wood")
    for p in ((-1.2, 0.3), (1.2, 0.3), (0.0, -1.4)):
        wd.cylinder(0.14, 0.12, M @ V(p[0], p[1], 0.0), M @ V(0.0, -0.1, 4.6), segments=5)
    c = M @ V(0, 0.35, 3.0)
    nrm = (G.rot(0, 0, yaw) @ V(0, 1, 0.25)).normalized()
    K("Straw").cylinder(2.0, 2.0, c - nrm * 0.25, c + nrm * 0.25, segments=16)
    for r_, key, off in ((1.6, "Wax", 0.27), (1.15, "Flowers", 0.29), (0.7, "Wax", 0.31), (0.32, "Gold", 0.33)):
        K(key).cylinder(r_, r_, c + nrm * (off - 0.02), c + nrm * off, segments=14)
    m.collider((3.0, 1.6, 5.0), V(at) + V(0, 0, 2.5), r=(0, 0, yaw))


def crate(K, m, at, s=1.6, yaw=0.0):
    x, y, z = at
    bx(K("Wood"), (s, s, s), (x, y, z + s / 2), r=(0, 0, yaw), bevel=0.06)
    for zz in (z + 0.15, z + s - 0.15):
        bx(K("DoorPanels"), (s + 0.06, s + 0.06, 0.2), (x, y, zz), r=(0, 0, yaw), bevel=0)
    m.collider((s, s, s), (x, y, z + s / 2), r=(0, 0, yaw))


def barracks():
    """Stone barracks with crenellated corner towers and a walled training yard in front: practice dummies, weapon
    racks, archery targets and crates, entered through a gatehouse arch with a raised portcullis."""
    m = G.Model("Barracks", "Building", meta=civic_meta("Civic"))
    K = Kit(m, colors={"Curtains": ROYAL, "Walls2": (186, 180, 170)})
    fp, wp, w2, tp, gp, ip = K("Foundation"), K("Walls"), K("Walls2"), K("Trim"), K("Gold"), K("Iron")
    cy, hx, hy = -19.0, 20.0, 7.0
    bxs(fp, -hx - 0.5, cy - hy - 0.5, -2.0, hx + 0.5, cy + hy + 0.5, 0.6, bevel=0.12)
    for i in range(6):  # heavy granite courses on the ground storey
        z0 = 0.6 + i * 1.6
        g = 0.0 if i % 2 == 0 else 0.12
        bxs(w2, -hx - 0.2 + g, cy - hy - 0.2 + g, z0, hx + 0.2 - g, cy + hy + 0.2 - g, z0 + 1.5, bevel=0.1)
    bxs(wp, -hx, cy - hy, 10.2, hx, cy + hy, 19.0, bevel=0.12)
    band(tp, 0, cy, hx, hy, 10.0, 10.6, out=0.35)
    band(tp, 0, cy, hx, hy, 18.6, 19.4, out=0.5)
    merlons(w2, 0, cy, hx + 0.4, hy + 0.4, 19.4, h=1.6, w=1.6, gap=1.1, th=0.8)
    hip_roof(K("Roof"), 0, cy, hx - 0.5, hy - 0.5, 19.2, 6.5, bands=3, ridge_part=K("RoofDark"))
    for x in (-10.0, 10.0):
        chimney(K, x, cy - 2.0, 21.0, 28.5, w=2.0, d=1.6)
    F = faces(0, cy, hx, hy)
    door(K, F["front"], 0, 0.6, 5.0, 8.4, top="arch", wood="Door", metal="Iron", frame_key="Trim", keystone="Gold")
    fr = F["front"]
    fr.cyl(K("Steel"), 1.6, 1.6, (0, 0.0, 12.6), (0, 0.45, 12.6), segments=12)
    fr.plate(K("BannersRed"), [(-1.3, 13.8), (1.3, 13.8), (1.3, 12.0), (0.0, 10.6), (-1.3, 12.0)], 0.2, 0.55)
    for sg in (-1, 1):
        stroke(K("Steel"), fr.p(-2.4 * sg, 0.7, 10.8), fr.p(2.4 * sg, 0.7, 14.6), fr.n, 0.25, 0.15)
        fr.box(gp, (0.8, 0.3, 0.3), 2.0 * sg, 0.8, 11.3, bevel=0)
    for x in (-15.0, -10.0, -5.0, 5.0, 10.0, 15.0):
        window(K, fr, x, 3.0, 1.0, 4.2, top="arch", curtain=None, glass="WindowDark", fw=0.35, mullion=False,
               sill=False)
        window(K, fr, x, 12.0, 2.4, 4.8, top="rect", head="cornice", fw=0.35)
    for x in spread(2 * hx, 7, 3.0):
        window(K, F["back"], x, 3.0, 1.0, 4.2, top="arch", curtain=None, glass="WindowDark", fw=0.35,
               mullion=False, sill=False)
        window(K, F["back"], x, 12.0, 2.4, 4.8, top="rect", fw=0.35)
    for s in ("left", "right"):
        for y in (-2.5, 2.5):
            window(K, F[s], y, 12.0, 2.4, 4.8, top="rect", fw=0.35)
    for sg in (-1, 1):
        wall_lantern(K, fr, sg * 3.6, 5.0)
    col(m, -hx - 0.5, cy - hy - 0.5, -2.0, hx + 0.5, cy + hy + 0.5, 21.0)
    col_gable(m, 0, cy, hx - 0.5, hy - 0.5, 19.2, 6.5)
    # square corner towers at the front of the block
    for sx in (-1, 1):
        tx, ty, th_ = sx * hx, cy + hy, 3.6
        bxs(fp, tx - th_ - 0.4, ty - th_ - 0.4, -2.0, tx + th_ + 0.4, ty + th_ + 0.4, 0.8, bevel=0.1)
        bxs(w2, tx - th_, ty - th_, 0.0, tx + th_, ty + th_, 24.5, bevel=0.12)
        band(tp, tx, ty, th_, th_, 23.6, 24.6, out=0.6)
        merlons(w2, tx, ty, th_ + 0.5, th_ + 0.5, 24.6, h=1.5, w=1.3, gap=1.0, th=0.7)
        K("Roof").lathe([(3.4, 0.0), (0.0, 7.0)], (tx, ty, 24.6), segments=4, roll=45)
        finial(gp, (tx, ty, 31.4), 0.9)
        T = faces(tx, ty, th_, th_)
        for s in ("front", "left" if sx < 0 else "right"):
            for zz in (4.0, 11.0, 18.0):
                window(K, T[s], 0, zz, 0.9, 3.6, top="arch", curtain=None, glass="WindowDark", fw=0.3,
                       mullion=False, sill=False)
        banner(K, T["front"], 0, 22.6, 2.6, 8.0, y=0.35, cloth="BannersRed", emblem="crown")
        col(m, tx - th_ - 0.4, ty - th_ - 0.4, -2.0, tx + th_ + 0.4, ty + th_ + 0.4, 26.0)
    # the training yard: sand floor, crenellated walls, gatehouse
    YW0, YW1, XW = cy + hy, 26.0, 25.0
    bxs(K("Sand"), -XW + 1.4, YW0, -0.4, XW - 1.4, YW1 - 1.4, 0.25, bevel=0)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * XW, sx * (XW - 1.6)))
        bxs(wp, x0, YW0 - 3.0, -1.0, x1, YW1, 7.0, bevel=0.1)
        merlons(w2, (x0 + x1) / 2, (YW0 - 3.0 + YW1) / 2, 0.8, (YW1 - YW0 + 3.0) / 2, 7.0, h=1.4, w=1.4, gap=1.0,
                th=1.6, skip=("front", "back"))
        col(m, x0, YW0 - 3.0, -1.0, x1, YW1, 8.4)
        x0, x1 = sorted((sx * XW, sx * 9.0))
        bxs(wp, x0, YW1 - 1.6, -1.0, x1, YW1, 7.0, bevel=0.1)
        merlons(w2, (x0 + x1) / 2, YW1 - 0.8, (x1 - x0) / 2, 0.8, 7.0, h=1.4, w=1.4, gap=1.0, th=1.6,
                skip=("left", "right"))
        col(m, x0, YW1 - 1.6, -1.0, x1, YW1, 8.4)
        # gatehouse tower
        gx0, gx1 = sorted((sx * 4.0, sx * 9.5))
        bxs(fp, gx0 - 0.3, YW1 - 4.3, -2.0, gx1 + 0.3, YW1 + 2.3, 0.6, bevel=0.1)
        bxs(w2, gx0, YW1 - 4.0, 0.0, gx1, YW1 + 2.0, 15.0, bevel=0.12)
        band(tp, (gx0 + gx1) / 2, YW1 - 1.0, (gx1 - gx0) / 2, 3.0, 14.4, 15.2, out=0.5)
        merlons(w2, (gx0 + gx1) / 2, YW1 - 1.0, (gx1 - gx0) / 2 + 0.4, 3.4, 15.2, h=1.5, w=1.2, gap=0.9, th=0.7)
        gf = Face(((gx0 + gx1) / 2, YW1 + 2.0, 0), 0)
        window(K, gf, 0, 9.0, 0.9, 3.4, top="arch", curtain=None, glass="WindowDark", fw=0.3, mullion=False,
               sill=False)
        col(m, gx0 - 0.3, YW1 - 4.3, -2.0, gx1 + 0.3, YW1 + 2.3, 16.7)
        torch = K.extra("Torches", (255, 150, 60), "Neon", smooth=False, glow={"range": 16, "brightness": 1.2})
        p = V(sx * 4.6, YW1 + 2.5, 6.0)
        ip.cylinder(0.12, 0.2, p - V(0, 0.2, 1.4), p, segments=6)
        torch.horn(p, (0, 0, 1), 1.0, 0.3, segments=5, steps=3)
    gate = Face((0, YW1 + 2.0, 0), 0, 8)
    spandrel(w2, gate, 0, 7.0, 4.0, 15.0, -6.0, 0.0, top="arch")
    arch_frame(gate, tp, 0, 7.0, 4.0, "arch", 0.6, 0.5, y0=0.0, n=10)
    gate.box(gp, (0.9, 0.6, 1.3), 0, 0.3, 11.3, bevel=0)
    merlons(w2, 0, YW1 - 1.0, 3.4, 3.4, 15.2, h=1.5, w=1.2, gap=0.9, th=0.7, skip=("left", "right"))
    for i in range(7):  # the raised portcullis peeking out under the arch
        x = -3.3 + 1.1 * i
        gate.box(ip, (0.22, 0.22, 3.0), x, -3.0, 10.4 + 0.2 * (1 - abs(x) / 3.3), bevel=0)
    for zz in (9.4, 10.6):
        gate.box(ip, (7.6, 0.25, 0.22), 0, -3.0, zz, bevel=0)
    col(m, -4.0, YW1 - 4.0, 9.0, 4.0, YW1 + 2.0, 16.7)
    flag = K("BannersRed")
    ip.cylinder(0.14, 0.12, (6.8, YW1 - 1.0, 16.7), (6.8, YW1 - 1.0, 24.0), segments=6)
    flag.plate([(0.0, 23.6), (4.2, 23.4), (3.4, 22.2), (4.2, 21.0), (0.0, 20.8)], 0.12, at=(6.8, YW1 - 1.0, 0))
    gp.ball(0.3, (6.8, YW1 - 1.0, 24.2), segments=8, rings=5)
    # yard furniture
    for x in (-12.0, -6.0, 6.0, 12.0):
        training_dummy(K, m, (x, 4.0, 0.25), yaw=0.0)
    for sx in (-1, 1):
        weapon_rack(K, m, (sx * 21.6, 2.0, 0.25), yaw=-90 * sx)
        weapon_rack(K, m, (sx * 21.6, 14.0, 0.25), yaw=-90 * sx)
        archery_target(K, m, (sx * 14.0, 19.0, 0.25), yaw=180 + 20 * sx)
        crate(K, m, (sx * 20.5, -7.5, 0.25), s=1.8, yaw=10 * sx)
        crate(K, m, (sx * 18.4, -7.0, 0.25), s=1.5, yaw=-15 * sx)
        crate(K, m, (sx * 20.2, -7.4, 2.05), s=1.3, yaw=25 * sx)
        banner(K, Face((sx * (XW - 1.6), 10.0, 0), 90 * sx), 0, 6.6, 2.4, 5.0, y=0.25, cloth="Banners",
               emblem="crown")
    K("Wood").lathe([(0.0, 0.0), (0.8, 0.0), (0.95, 0.9), (0.8, 1.8), (0.0, 1.8)], (-16.0, -8.0, 0.25), segments=10)
    for i in range(6):
        a = TAU * i / 6
        K("Wood").cylinder(0.05, 0.05, (-16.0 + math.cos(a) * 0.3, -8.0 + math.sin(a) * 0.3, 1.0),
                           (-16.0 + math.cos(a) * 0.5, -8.0 + math.sin(a) * 0.5, 3.6), segments=4)
    col(m, -16.9, -8.9, 0, -15.1, -7.1, 2.0)
    m.spot("Captain", (6.0, YW1 + 4.5, 0.0), facing=0)
    return m


def treasury():
    """Royal treasury: a fortified bank with a rusticated granite base, four crenellated corner bastions with gold
    caps, a massive doric portico with a gold coin pediment, heavy riveted iron doors, barred windows and braziers."""
    m = G.Model("Treasury", "Building", meta=civic_meta("Civic"))
    K = Kit(m, colors={"BannersRed": CRIMSON, "Walls2": (182, 176, 168)})
    fp, wp, w2, tp, gp, ip = K("Foundation"), K("Walls"), K("Walls2"), K("Trim"), K("Gold"), K("Iron")
    cy, hx, hy = -4.0, 16.0, 11.0
    bxs(fp, -hx - 0.5, cy - hy - 0.5, -2.0, hx + 0.5, cy + hy + 0.5, 0.6, bevel=0.12)
    for i in range(7):
        z0 = 0.6 + i * 1.6
        g = 0.0 if i % 2 == 0 else 0.14
        bxs(w2, -hx - 0.2 + g, cy - hy - 0.2 + g, z0, hx + 0.2 - g, cy + hy + 0.2 - g, z0 + 1.5, bevel=0.12)
    bxs(wp, -hx, cy - hy, 11.8, hx, cy + hy, 22.0, bevel=0.12)
    band(tp, 0, cy, hx, hy, 11.6, 12.3, out=0.35)
    cornice(tp, 0, cy, hx, hy, 20.4, out=0.9, h=1.6)
    band(gp, 0, cy, hx, hy, 19.8, 20.3, out=0.08, bevel=0)
    # stepped stone roof and a gold dome
    for i, (s_, z0) in enumerate(((0.0, 22.0), (2.4, 23.2), (4.8, 24.4))):
        bxs(w2 if i % 2 == 0 else tp, -hx + 0.6 + s_, cy - hy + 0.6 + s_, z0, hx - 0.6 - s_, cy + hy - 0.6 - s_,
            z0 + 1.2, bevel=0.1)
    tp.lathe([(4.8, 0.0), (4.8, 1.4), (5.2, 1.7), (0.0, 1.7)], (0, cy, 25.6), segments=20)
    dome(gp, (0, cy), 4.4, 4.4, 27.3, segs=20, rings=6)
    dome_ribs(tp, (0, cy), 4.4, 4.4, 27.3, n=8, rad=0.16, steps=6)
    tp.lathe([(0.9, 0.0), (0.9, 1.2), (1.1, 1.4), (0.0, 1.4)], (0, cy, 31.5), segments=8)
    finial(gp, (0, cy, 32.9), 1.0)
    col(m, -hx - 0.5, cy - hy - 0.5, -2.0, hx + 0.5, cy + hy + 0.5, 25.6)
    col_round(m, 0, cy, 5.0, 25.6, 31.0)
    # corner bastions
    for sx in (-1, 1):
        for sy in (-1, 1):
            bxc, byc, bh = sx * hx, cy + sy * hy, 3.6
            bxs(fp, bxc - bh - 0.5, byc - bh - 0.5, -2.0, bxc + bh + 0.5, byc + bh + 0.5, 1.2, bevel=0.12)
            bxs(w2, bxc - bh, byc - bh, 1.2, bxc + bh, byc + bh, 26.0, bevel=0.12)
            quoins(tp, bxc, byc, bh, bh, 1.2, 24.6, course=1.7, out=0.12)
            band(tp, bxc, byc, bh, bh, 24.6, 26.2, out=0.6)
            merlons(w2, bxc, byc, bh + 0.5, bh + 0.5, 26.2, h=1.5, w=1.3, gap=1.0, th=0.7)
            gp.lathe([(3.0, 0.0), (2.2, 2.4), (0.8, 4.4), (0.0, 5.2)], (bxc, byc, 26.2), segments=4, roll=45)
            finial(gp, (bxc, byc, 31.4), 0.8)
            T = faces(bxc, byc, bh, bh)
            for s in (("front" if sy > 0 else "back"), ("right" if sx > 0 else "left")):
                for zz in ((6.0,) if (sy > 0 and s == "front") else (6.0, 15.0)):
                    window(K, T[s], 0, zz, 0.9, 3.6, top="arch", curtain=None, glass="WindowDark", fw=0.3,
                           mullion=False, sill=False)
            if sy > 0:
                banner(K, T["front"], 0, 23.6, 3.0, 8.5, y=0.35, cloth="BannersRed", emblem="sun")
            col(m, bxc - bh - 0.5, byc - bh - 0.5, -2.0, bxc + bh + 0.5, byc + bh + 0.5, 27.7)
    F = faces(0, cy, hx, hy)
    for s in ("left", "right"):
        for y in (-4.0, 4.0):
            window(K, F[s], y, 14.0, 2.2, 4.2, top="arch", curtain="Curtains", bars=True, fw=0.4)
    for x in (-6.0, 0.0, 6.0):
        window(K, F["back"], x, 14.0, 2.2, 4.2, top="arch", curtain="Curtains", bars=True, fw=0.4)
    # the portico on its podium
    py0, py1 = cy + hy, cy + hy + 8.0
    bxs(fp, -11.4, py0 - 0.5, -2.0, 11.4, py1, 3.0, bevel=0.12)
    bxs(tp, -11.6, py1 - 0.3, 2.6, 11.6, py1 + 0.2, 3.1, bevel=0.06)
    stairs(fp, Face((0, py1, 0), 0), 0, 19.0, 3.0, 4, tread=1.1, m=m)
    for x in (-8.6, -5.2, -1.75, 1.75, 5.2, 8.6):
        column(K("Columns"), tp, (x, py1 - 1.4, 3.0), 16.0, 1.15, order="doric", segs=16)
        col(m, x - 1.4, py1 - 2.8, 3.0, x + 1.4, py1, 19.0)
    bxs(tp, -10.6, py0, 19.0, 10.6, py1 - 0.1, 20.2, bevel=0.08)
    bxs(K("Walls2"), -10.4, py0, 20.2, 10.4, py1 - 0.3, 21.6, bevel=0.05)
    for k in range(10):  # gold triglyph blocks in the frieze
        x = -9.45 + k * 2.1
        bxs(gp, x - 0.35, py1 - 0.45, 20.25, x + 0.35, py1 - 0.2, 21.55, bevel=0)
    bxs(tp, -11.2, py0, 21.6, 11.2, py1 + 0.5, 22.4, bevel=0.1)
    fpd = Face((0, py1 + 0.3, 0), 0, 22)
    pediment(K, fpd, 0, 22.5, 21.4, 5.6, depth=py1 + 0.3 - py0, emblem=None)
    cc = fpd.p(0, 0.15, 24.6)
    fpd.cyl(gp, 1.9, 1.9, (0, -0.1, 24.6), (0, 0.35, 24.6), segments=20)
    gp.torus(1.9, 0.18, fpd.p(0, 0.35, 24.6), r=fpd.rot(90, 0, 0), segments=20, sides=4)
    fpd.plate(tp, [(-0.9, 24.0), (0.9, 24.0), (1.05, 25.0), (0.45, 24.55), (0.0, 25.3), (-0.45, 24.55),
                   (-1.05, 25.0)], 0.2, 0.42)
    del cc
    col(m, -11.2, py0, 19.0, 11.2, py1 + 0.5, 28.0)
    col(m, -11.4, py0, -2.0, 11.4, py1, 3.0)
    # heavy iron doors with gold bands and rivets
    fr = F["front"]
    fr.boxs(tp, -4.6, 0, 3.0, 4.6, 0.8, 15.6, bevel=0.1)
    fr.boxs(ip, -3.6, 0.6, 3.0, 3.6, 1.0, 14.0, bevel=0.06)
    fr.box(K("WindowDark"), (0.12, 0.2, 11.0), 0, 1.05, 8.5, bevel=0)
    for zz in (5.0, 8.5, 12.0):
        fr.box(gp, (7.0, 0.3, 0.4), 0, 1.1, zz, bevel=0)
    for sg in (-1, 1):
        for i in range(4):
            for j in range(5):
                fr.box(gp, (0.28, 0.25, 0.28), sg * (0.7 + i * 0.85), 1.05, 4.0 + j * 2.25, bevel=0)
        c_ = fr.p(sg * 1.2, 1.4, 9.6)
        gp.ball(0.45, c_, segments=8, rings=6)
        gp.torus(0.55, 0.1, fr.p(sg * 1.2, 1.5, 9.0), r=fr.rot(90, 0, 0), segments=12, sides=4)
    fr.box(gp, (2.2, 0.4, 2.2), 0, 1.0, 16.6, bevel=0.06)
    for sg in (-1, 1):  # braziers by the steps
        p = V(sg * 10.4, py1 + 2.6, 0.0)
        ip.lathe([(0.0, 0.0), (0.8, 0.0), (0.3, 0.3), (0.2, 3.0), (0.4, 3.2), (1.2, 3.9), (1.3, 4.3), (0.0, 4.0)],
                 p, segments=10)
        fire = K.extra("Fire", (255, 140, 50), "Neon", smooth=False, glow={"range": 18, "brightness": 1.4})
        fire.horn(p + V(0, 0, 4.0), (0, 0, 1), 1.8, 0.7, curve=(0.15 * sg, 0, 0), segments=6, steps=4)
        for k in range(4):
            a = TAU * k / 4 + 0.4
            d = V(math.cos(a), math.sin(a), 0)
            fire.horn(p + V(0, 0, 4.0) + d * 0.5, d * 0.3 + V(0, 0, 1), 1.0, 0.3, segments=4, steps=3)
        col(m, p.x - 1.3, p.y - 1.3, 0, p.x + 1.3, p.y + 1.3, 4.3)
    return m


def barrel_roof(part, x0, x1, cy, r, z, th=0.8, n=8):
    """A half-round barrel-vault roof (axis along x) springing at height z, r out from cy."""
    for i in range(n):
        a0, a1 = PI * i / n, PI * (i + 1) / n
        q = []
        for a in (a0, a1):
            q.append((cy + math.cos(a) * r, z + math.sin(a) * r))
        for a in (a1, a0):
            q.append((cy + math.cos(a) * (r - th), z + math.sin(a) * (r - th)))
        pts = [(x0, y, zz) for y, zz in q] + [(x1, y, zz) for y, zz in q]
        poly(part, pts, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])


def steam(part, at, n=5, s=1.0, seed=1):
    """A column of soft steam puffs rising from `at`."""
    rng = random.Random(seed)
    p = V(at)
    for i in range(n):
        r = s * (0.9 + 0.45 * i)
        p = p + V(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), r * 1.1)
        part.ico(r, p, subdivisions=2)


def bathhouse():
    """Domed bathhouse: a rotunda under a ribbed teal dome with an oculus lantern breathing steam, an ionic portico,
    barrel-vaulted wings with thermal windows, a steaming bathing pool in front and a tall steam vent behind."""
    m = G.Model("Bathhouse", "Building", meta=civic_meta("Civic"))
    K = Kit(m, colors={"Dome": (54, 112, 132), "Curtains": (40, 110, 130), "Banners": (40, 96, 150)})
    fp, wp, w2, tp, gp, ip = K("Foundation"), K("Walls"), K("Walls2"), K("Trim"), K("Gold"), K("Iron")
    sp = K.extra("Steam", (238, 244, 248), "SmoothPlastic", transparency=0.45)
    c = (0.0, -6.0)
    R = 11.0
    fp.lathe([(R + 0.8, 0.0), (R + 0.8, 2.8), (0.0, 2.8)], (0, c[1], -2.0), segments=24)
    wp.cylinder(R, R, (0, c[1], 0.8), (0, c[1], 15.0), segments=24)
    tp.lathe([(R + 0.3, 0.0), (R + 0.3, 0.5), (R + 0.8, 0.9), (R + 0.8, 1.5), (0.0, 1.5)], (0, c[1], 14.2),
             segments=24)
    w2.cylinder(R - 0.6, R - 0.6, (0, c[1], 15.7), (0, c[1], 17.2), segments=24)
    for k in range(16):
        a = TAU * k / 16 + PI / 16
        d = V(math.cos(a), math.sin(a), 0)
        bx(tp, (0.9, 0.5, 13.0), V(0, c[1], 0) + d * (R + 0.1) + V(0, 0, 7.6), r=(0, 0, math.degrees(a) + 90),
           bevel=0)
    for a in (225, 247.5, 270, 292.5, 315):
        window(K, tower_face(c, R, a), 0, 4.0, 2.4, 6.6, top="arch", fw=0.35, depth=0.45, keystone="Gold")
    dome(K("Dome"), c, R - 0.4, 10.0, 17.2, segs=24, rings=8)
    dome_ribs(gp, c, R - 0.4, 10.0, 17.2, n=12, rad=0.22)
    zt = 17.2 + 10.0
    gp.torus(2.6, 0.3, (0, c[1], zt - 0.6), segments=16, sides=5)
    for k in range(6):
        a = TAU * k / 6
        tp.cylinder(0.25, 0.25, (math.cos(a) * 2.3, c[1] + math.sin(a) * 2.3, zt - 0.6),
                    (math.cos(a) * 2.3, c[1] + math.sin(a) * 2.3, zt + 2.0), segments=6)
    K("WindowDark").cylinder(1.6, 1.6, (0, c[1], zt - 0.8), (0, c[1], zt + 2.0), segments=10)
    dome(gp, c, 2.7, 1.6, zt + 2.0, segs=12, rings=4)
    finial(gp, (0, c[1], zt + 3.4), 0.8)
    steam(sp, (1.4, c[1] + 0.5, zt + 2.6), n=4, s=0.9, seed=3)
    col_round(m, 0, c[1], R + 0.4, -2.0, 17.2)
    col_round(m, 0, c[1], R * 0.75, 17.2, zt)
    # wings with barrel vaults, thermal windows and end lunettes
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 9.5, sx * 22.0))
        wcy, why = -6.0, 6.0
        bxs(fp, x0, wcy - why - 0.5, -2.0, x1, wcy + why + 0.5, 0.8, bevel=0.1)
        bxs(wp, x0, wcy - why, 0.8, x1, wcy + why, 11.0, bevel=0.1)
        bxs(tp, x0 - 0.2, wcy - why - 0.4, 10.4, x1 + 0.2, wcy + why + 0.4, 11.2, bevel=0.06)
        barrel_roof(K("Dome"), x0 - 0.3, x1 + 0.3, wcy, why + 0.7, 11.0, th=0.8, n=8)
        for xx in [G.lerp(x0, x1, t) for t in (0.3, 0.62, 0.94)]:
            gp.tube([V(xx, wcy + math.cos(a) * (why + 0.72), 11.0 + math.sin(a) * (why + 0.72))
                     for a in angles(0, PI, 8)], 0.14, segments=4)
        ef = Face((sx * 22.0, wcy, 0), -90 * sx, 12)
        ef.plate(wp, [(math.cos(a) * why, 11.0 + math.sin(a) * why) for a in angles(0, PI, 10)], 1.0, -0.5)
        window(K, ef, 0, 11.3, 6.6, 3.6, top="arch", fw=0.4, depth=0.45, mullion=True, sill=False,
               curtain=None)
        window(K, ef, 0, 3.0, 2.6, 6.0, top="arch", fw=0.35, keystone="Gold")
        WF = faces((x0 + x1) / 2, wcy, (x1 - x0) / 2, why)
        for s_ in ("front", "back"):
            for x in (-3.0, 3.0):
                window(K, WF[s_], x, 3.0, 2.6, 6.0, top="arch", fw=0.35, keystone="Gold" if s_ == "front" else None)
        col(m, x0, wcy - why - 0.5, -2.0, x1, wcy + why + 0.5, 11.2)
        m.collider((x1 - x0, why * 1.4, 6.0), ((x0 + x1) / 2, wcy, 14.0))
    # portico
    py0, py1 = c[1] + R - 0.8, c[1] + R + 7.0
    bxs(fp, -8.6, py0, -2.0, 8.6, py1, 1.6, bevel=0.1)
    stairs(fp, Face((0, py1, 0), 0), 0, 17.2, 1.6, 2, tread=1.4, m=m)
    for x in (-6.6, -2.3, 2.3, 6.6):
        column(K("Columns"), tp, (x, py1 - 1.0, 1.6), 12.6, 0.75, order="ionic", segs=12)
        col(m, x - 0.9, py1 - 1.9, 1.6, x + 0.9, py1 - 0.1, 14.2)
    bxs(tp, -8.0, py0, 14.2, 8.0, py1 - 0.1, 15.2, bevel=0.06)
    bxs(K("Walls2"), -7.8, py0, 15.2, 7.8, py1 - 0.3, 16.2, bevel=0.05)
    bxs(gp, -7.8, py1 - 0.42, 15.45, 7.8, py1 - 0.28, 15.95, bevel=0)
    bxs(tp, -8.5, py0, 16.2, 8.5, py1 + 0.5, 16.9, bevel=0.08)
    pediment(K, Face((0, py1 + 0.3, 0), 0, 17), 0, 17.0, 16.6, 4.6, depth=py1 + 0.3 - py0, emblem="sun")
    fd = Face((0, py0 + 0.6, 0), 0)
    door(K, fd, 0, 1.6, 4.2, 8.0, top="arch", keystone="Gold")
    col(m, -8.5, py0, 14.2, 8.5, py1 + 0.5, 22.0)
    col(m, -8.6, py0, -2.0, 8.6, py1, 1.6)
    # bathing pool in front, tiled and steaming
    tl = K.extra("Tiles", (64, 128, 196), "CeramicTiles", sharp=35)
    px0, px1, py0p, py1p = -9.0, 9.0, py1 + 3.6, py1 + 9.2
    for (a, b, cc, d) in ((px0 - 0.8, py0p - 0.8, px1 + 0.8, py0p), (px0 - 0.8, py1p, px1 + 0.8, py1p + 0.8),
                          (px0 - 0.8, py0p, px0, py1p), (px1, py0p, px1 + 0.8, py1p)):
        bxs(tp, a, b, -0.3, cc, d, 1.0, bevel=0.08)
    bxs(tl, px0, py0p, -0.3, px1, py1p, 0.2, bevel=0)
    bxs(tl, px0 - 0.85, py0p - 0.85, 0.35, px1 + 0.85, py1p + 0.85, 0.65, bevel=0)
    bxs(K("Water"), px0, py0p, 0.2, px1, py1p, 0.75, bevel=0)
    for k, x in enumerate((-5.0, 0.0, 5.0)):
        steam(sp, (x, (py0p + py1p) / 2, 0.5), n=3, s=0.8, seed=10 + k)
    for sx in (-1, 1):
        p = V(sx * (px1 + 0.4), (py0p + py1p) / 2, 1.0)
        gp.ball(0.55, p + V(0, 0, 0.5), segments=8, rings=6)
        K("Spray").tube([p + V(-sx * 0.4, 0, 0.4), p + V(-sx * 1.4, 0, 0.6), p + V(-sx * 2.2, 0, -0.2)],
                        [0.14, 0.16, 0.12], segments=5)
    col(m, px0 - 0.8, py0p - 0.8, 0, px1 + 0.8, py1p + 0.8, 1.0)
    # steam vent stack behind
    vx, vy = 0.0, c[1] - R - 2.4
    bxs(fp, vx - 2.4, vy - 2.4, -2.0, vx + 2.4, vy + 2.4, 1.0, bevel=0.1)
    bxs(w2, vx - 1.9, vy - 1.9, 1.0, vx + 1.9, vy + 1.9, 28.0, bevel=0.1)
    for zz in (9.0, 18.0):
        band(tp, vx, vy, 1.9, 1.9, zz - 0.3, zz + 0.3, out=0.25)
    bxs(tp, vx - 2.4, vy - 2.4, 27.4, vx + 2.4, vy + 2.4, 28.4, bevel=0.08)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ip.cylinder(0.12, 0.12, (vx + sx * 1.8, vy + sy * 1.8, 28.4), (vx + sx * 1.8, vy + sy * 1.8, 30.2),
                        segments=5)
    ip.lathe([(0.0, 0.0), (3.0, 0.0), (1.2, 1.4), (0.0, 1.5)], (vx, vy, 30.2), segments=4, roll=45)
    K("WindowDark").box((3.0, 3.0, 0.1), (vx, vy, 28.45))
    steam(sp, (vx, vy, 30.6), n=5, s=1.0, seed=7)
    col(m, vx - 2.4, vy - 2.4, -2.0, vx + 2.4, vy + 2.4, 31.6)
    for sg in (-1, 1):
        banner(K, tower_face(c, R, 90 + sg * 28), 0, 13.4, 2.4, 7.0, y=0.35, emblem="sun")
    return m


def clock_tower():
    """Clock tower landmark: a rusticated base with a door, a pilastered shaft, a clock stage with a dial on every
    side and corner turrets, an open belfry with a bronze bell, and an ogee dome with a gilded lantern."""
    m = G.Model("ClockTower", "Building", meta={"Role": "Tower", "Tier": "CityInner", "Enterable": False})
    K = Kit(m, colors={"Walls2": (190, 184, 174)})
    fp, wp, w2, tp, gp, ip = K("Foundation"), K("Walls"), K("Walls2"), K("Trim"), K("Gold"), K("Iron")
    bxs(fp, -9.6, -9.6, -2.0, 9.6, 9.6, 0.8, bevel=0.12)
    for i in range(8):  # rusticated base storey
        z0 = 0.8 + i * 1.65
        g = 0.0 if i % 2 == 0 else 0.12
        bxs(w2, -9.0 + g, -9.0 + g, z0, 9.0 - g, 9.0 - g, z0 + 1.55, bevel=0.12)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 9.0, sy * 9.0
            bxs(w2, x - 1.5, y - 1.5, -1.0, x + 1.5, y + 1.5, 12.0, bevel=0.1)
            poly(w2, [(x - 1.5, y - 1.5, 12.0), (x + 1.5, y - 1.5, 12.0), (x + 1.5, y + 1.5, 12.0),
                      (x - 1.5, y + 1.5, 12.0), (x - sx * 1.5 + sx * 0.0, y - sy * 1.5, 14.0)],
                 [(3, 2, 1, 0), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
    band(tp, 0, 0, 9.0, 9.0, 13.6, 14.6, out=0.4)
    B = faces(0, 0, 9.0, 9.0)
    door(K, B["front"], 0, 0.8, 4.4, 8.0, top="arch", keystone="Gold")
    stairs(fp, Face((0, 9.0, 0), 0), 0, 8.0, 0.8, 1, tread=1.6, m=m)
    for sg in (-1, 1):
        wall_lantern(K, B["front"], sg * 3.6, 5.0)
    for s in ("left", "right", "back"):
        window(K, B[s], 0, 4.0, 2.0, 5.0, top="arch", fw=0.35, bars=True, curtain=None)
    col(m, -10.5, -10.5, -2.0, 10.5, 10.5, 14.6)
    # shaft
    h = 7.0
    bxs(wp, -h, -h, 14.0, h, h, 46.0, bevel=0.12)
    for sx in (-1, 1):
        for sy in (-1, 1):
            bxs(tp, sx * h - 0.9, sy * h - 0.9, 14.6, sx * h + 0.9, sy * h + 0.9, 46.0, bevel=0.08)
    for zz in (26.0, 38.0):
        band(tp, 0, 0, h, h, zz - 0.35, zz + 0.35, out=0.45)
    S = faces(0, 0, h, h)
    for s in ("front", "back", "left", "right"):
        window(K, S[s], 0, 17.6, 2.2, 6.4, top="arch", fw=0.35, curtain="Curtains")
        if s != "front":
            window(K, S[s], 0, 29.6, 2.2, 6.4, top="arch", fw=0.35, curtain="Curtains", keystone="Gold")
        window(K, S[s], 0, 40.0, 1.6, 3.6, top="arch", fw=0.3, curtain=None, glass="WindowDark", mullion=False)
    banner(K, S["front"], 0, 37.0, 3.0, 9.0, y=0.45, emblem="sun")
    col(m, -h - 0.9, -h - 0.9, 14.0, h + 0.9, h + 0.9, 46.0)
    # clock stage with four dials and corner turrets
    cs = 7.9
    cornice(tp, 0, 0, cs, cs, 45.6, out=0.6, h=1.4)
    bxs(wp, -cs, -cs, 46.8, cs, cs, 60.4, bevel=0.12)
    cornice(tp, 0, 0, cs, cs, 59.8, out=0.9, h=1.6)
    C = faces(0, 0, cs, cs)
    for s in ("front", "back", "left", "right"):
        C[s].boxs(tp, -6.2, 0, 47.6, 6.2, 0.3, 59.6, bevel=0.08)
        C[s].boxs(K("Walls2"), -5.8, 0.25, 48.0, 5.8, 0.4, 59.2, bevel=0)
        clock_face(K, C[s], 0, 53.6, 4.8, y=0.35)
        for sg in (-1, 1):
            C[s].box(gp, (0.9, 0.4, 0.9), sg * 5.3, 0.5, 58.6, bevel=0.06)
            C[s].box(gp, (0.9, 0.4, 0.9), sg * 5.3, 0.5, 48.6, bevel=0.06)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * cs, sy * cs
            wp.cylinder(1.4, 1.4, (x, y, 44.0), (x, y, 62.6), segments=10)
            tp.cylinder(1.7, 1.7, (x, y, 62.0), (x, y, 62.8), segments=10)
            cone_roof(K("Roof"), (x, y), 1.8, 62.8, 4.6, bands=2, lip=0.15, segs=10, flare=0.3)
            finial(gp, (x, y, 67.2), 0.55)
            tp.lathe([(1.4, 0.0), (0.0, -2.0)], (x, y, 44.0), segments=10)
    col(m, -cs - 1.4, -cs - 1.4, 44.0, cs + 1.4, cs + 1.4, 62.0)
    # open belfry with the bell
    zb0, zb1 = 61.4, 72.0
    bxs(tp, -7.6, -7.6, zb0, 7.6, 7.6, zb0 + 0.8, bevel=0.08)
    pw_ = 1.4
    for sx in (-1, 1):
        for sy in (-1, 1):
            bxs(wp, sx * 6.0 - pw_, sy * 6.0 - pw_, zb0 + 0.8, sx * 6.0 + pw_, sy * 6.0 + pw_, zb1, bevel=0.1)
            col(m, sx * 6.0 - pw_, sy * 6.0 - pw_, zb0, sx * 6.0 + pw_, sy * 6.0 + pw_, zb1)
    BF = faces(0, 0, 7.4, 7.4)
    hw = 6.0 - pw_
    for s in ("front", "back", "left", "right"):
        spandrel(wp, BF[s], 0, zb1 - hw - 1.4, hw, zb1 + 0.6, -2.8, 0.0, top="arch", xa=-7.4, xb=7.4)
        arch_frame(BF[s], tp, 0, zb1 - hw - 1.4, hw, "arch", 0.45, 0.4, y0=0.0, n=10)
    balustrade_rect(tp, K("Balusters"), 0, 0, 7.6, 7.6, zb0 + 0.8, h=2.0, depth=0.6)
    bxs(tp, -8.0, -8.0, zb1 + 0.6, 8.0, 8.0, zb1 + 1.6, bevel=0.1)
    bxs(K("Wood"), -5.0, -0.4, zb1 - 2.0, 5.0, 0.4, zb1 - 1.2, bevel=0.05)
    K("Bronze").lathe([(0.0, 0.0), (2.9, 0.0), (2.75, 0.4), (2.0, 1.4), (1.6, 3.0), (1.5, 3.9), (1.0, 4.4),
                       (0.0, 4.5)], (0, 0, zb1 - 6.6), segments=16)
    K("Bronze").torus(2.75, 0.18, (0, 0, zb1 - 6.4), segments=16, sides=4)
    ip.ball(0.5, (0, 0, zb1 - 6.3), segments=8, rings=5)
    ip.cylinder(0.15, 0.15, (0, 0, zb1 - 6.3), (0, 0, zb1 - 2.2), segments=5)
    col(m, -7.6, -7.6, zb0, 7.6, 7.6, zb0 + 0.8)
    col(m, -8.0, -8.0, zb1, 8.0, 8.0, zb1 + 1.6)
    # ogee dome, gold ribs and lantern
    zd = zb1 + 1.6
    prof = [(10.8, 0.0), (10.8, 0.6), (9.6, 2.4), (7.6, 4.2), (5.2, 5.8), (3.4, 7.2), (2.4, 8.6), (1.9, 10.0)]
    K("Roof").lathe(prof + [(0.0, 10.0)], (0, 0, zd), segments=4, roll=45)
    for k in range(4):
        a = TAU * k / 4
        d = V(math.cos(a), math.sin(a), 0)
        gp.tube([V(0, 0, zd + zz) + d * (rr * 0.7071 + 0.12) for rr, zz in prof[1:]], 0.22, segments=5)
        d2 = V(math.cos(a + PI / 4), math.sin(a + PI / 4), 0)
        gp.tube([V(0, 0, zd + zz) + d2 * (rr + 0.1) for rr, zz in prof[1:]], 0.26, segments=5)
    tp.lathe([(1.9, 0.0), (1.9, 0.4), (0.0, 0.4)], (0, 0, zd + 10.0), segments=8)
    for k in range(6):
        a = TAU * k / 6
        tp.cylinder(0.18, 0.18, (math.cos(a) * 1.2, math.sin(a) * 1.2, zd + 10.4),
                    (math.cos(a) * 1.2, math.sin(a) * 1.2, zd + 12.6), segments=5)
    K("WindowDark").cylinder(0.8, 0.8, (0, 0, zd + 10.4), (0, 0, zd + 12.6), segments=6)
    dome(gp, (0, 0), 1.6, 1.4, zd + 12.6, segs=10, rings=4)
    finial(gp, (0, 0, zd + 13.8), 0.9)
    col(m, -7.6, -7.6, zd, 7.6, 7.6, zd + 4.0)
    col(m, -3.4, -3.4, zd + 4.0, 3.4, 3.4, zd + 8.0)
    return m


def clock_face(K, f, x, z, r, y=0.0):
    """A clock dial on face f: marble disc, gold rim and hour marks, iron hands."""
    f.cyl(K("Trim"), r + 0.35, r + 0.35, (x, y - 0.05, z), (x, y + 0.3, z), segments=24)
    f.cyl(K("ClockDial"), r, r, (x, y + 0.2, z), (x, y + 0.42, z), segments=24)
    gp = K("Gold")
    gp.torus(r + 0.12, 0.16, f.p(x, y + 0.42, z), r=f.rot(90, 0, 0), segments=28, sides=5)
    for k in range(12):
        a = TAU * k / 12
        big = k % 3 == 0
        p = (x + math.cos(a) * r * 0.8, z + math.sin(a) * r * 0.8)
        ln = 0.42 * r * (0.55 if big else 0.32)
        stroke(gp, f.p(p[0] - math.cos(a) * ln / 2, y + 0.48, p[1] - math.sin(a) * ln / 2),
               f.p(p[0] + math.cos(a) * ln / 2, y + 0.48, p[1] + math.sin(a) * ln / 2), f.n, 0.14 * r * (1.4 if big else 1.0),
               0.1)
    ip = K("Iron")
    stroke(ip, f.p(x, y + 0.56, z), f.p(x + r * 0.5 * math.cos(math.radians(130)), y + 0.56,
                                       z + r * 0.5 * math.sin(math.radians(130))), f.n, 0.12 * r, 0.08)
    stroke(ip, f.p(x, y + 0.62, z), f.p(x + r * 0.75 * math.cos(math.radians(60)), y + 0.62,
                                       z + r * 0.75 * math.sin(math.radians(60))), f.n, 0.08 * r, 0.08)
    f.cyl(gp, 0.12 * r, 0.12 * r, (x, y + 0.4, z), (x, y + 0.72, z), segments=8)


# --------------------------------------------------------------------------------------------------------------------


def check(models):
    """Prints each model's mesh count and flags meshes over the per-mesh triangle budget."""
    verbose = "--verbose" in G.args
    for m in models:
        total = 0
        rows = []
        for p in m.parts:
            tris = sum(len(f.verts) - 2 for f in p.bm.faces)
            total += tris
            rows.append((tris, p.name))
            if tris > 9000:
                print(f"[citycivic] WARNING {m.name}.{p.name}: {tris} triangles")
        print(f"[citycivic] {m.name}: {len(m.parts)} parts, ~{total} triangles, {len(m.colliders)} colliders")
        if verbose:
            print("[citycivic]    " + ", ".join(f"{n} {t}" for t, n in sorted(rows, reverse=True)))


BUILDERS = [
    ("NobleManorA", noble_manor_a),
    ("NobleManorB", noble_manor_b),
    ("NobleManorC", noble_manor_c),
    ("NobleManorD", noble_manor_d),
    ("NobleManorE", noble_manor_e),
    ("NobleManorF", noble_manor_f),
    ("NobleManorG", noble_manor_g),
    ("NobleManorH", noble_manor_h),
    ("Cathedral", cathedral),
    ("MageTower", mage_tower),
    ("Barracks", barracks),
    ("Treasury", treasury),
    ("Bathhouse", bathhouse),
    ("ClockTower", clock_tower),
]

models = [fn() for name, fn in BUILDERS if G.wanted(name)]
check(models)
G.save_batch("BuildingsCityCivic", models, "Buildings")
