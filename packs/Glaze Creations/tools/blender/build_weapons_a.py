"""Weapons batch A: one-handed swords and greatswords, Common to Legendary (AGENTS.md > Models).

  blender --background --factory-startup --python tools/blender/build_weapons_a.py -- [--preview <folder>] [--only A,B]

Writes art/Weapons/WeaponsA.blend, art/Weapons/WeaponsA.fbx and src/server/Modules/AssetManifests/WeaponsA.luau.
Conventions (tools/blender/README.md): the grip point (where the hand closes) is the origin, the blade points up +Z,
the edge runs along X and the flat along Y. One-handed swords are about 4.5 studs long, greatswords about 6.5 with a
two-hand grip (the origin is where the upper hand holds). Detail grows with rarity: Common = plain and practical,
Uncommon = themed, Rare = gems and fine metal, Epic = elemental glow and ornate guards, Legendary = unique silhouettes,
gold and glowing cores.
"""

import math
import os
import random
import sys

import bmesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402

G.reset()
TAU = 2 * math.pi


# --------------------------------------------------------------------------------------------------------------------
# Shared helpers


def weapon(name, display, rarity, level):
    return G.Model(name, "Weapon", meta={"DisplayName": display, "Rarity": rarity, "Level": level})


def octagon(aspect=1.0, c=0.42):
    """A chamfered-rectangle profile for tube(): x is the bar's height in its plane, y (times aspect) its thickness."""
    return [(1, c * aspect), (c, aspect), (-c, aspect), (-1, c * aspect),
            (-1, -c * aspect), (-c, -aspect), (c, -aspect), (1, -c * aspect)]


def ellipse(aspect=1.0, n=8):
    return [(math.cos(TAU * i / n), math.sin(TAU * i / n) * aspect) for i in range(n)]


def flat_strip(aspect=0.3):
    return [(1, aspect), (-1, aspect), (-1, -aspect), (1, -aspect)]


def bar(p, pts, radii, aspect=1.3, profile=None):
    """A guard bar or quillon along a path in the XZ plane (height in the plane, thickness along Y)."""
    return p.tube(pts, radii, profile=profile or octagon(aspect), up=(0, 1, 0))


def wrap(p, z0, z1, r, pitch, depth, segs=10, tilt=12.0, style="leather"):
    """A wrapped grip: tilted bands with grooves between (leather straps, rope coils or fur rolls)."""
    n = max(1, round((z1 - z0) / pitch))
    pitch = (z1 - z0) / n
    if style == "rope":
        band = [(0.0, 0.05), (0.25, 0.8), (0.5, 1.0), (0.75, 0.8)]
    elif style == "fur":
        band = [(0.0, 0.15), (0.35, 1.0), (0.7, 0.75)]
    else:
        band = [(0.0, 0.0), (0.16, 1.0), (0.84, 1.0)]
    prof = [(r + depth * h, z0 + (k + f) * pitch) for k in range(n) for f, h in band]
    prof.append((r + depth * band[0][1], z1))
    tz = math.tan(math.radians(tilt))
    rings = []
    for rad, z in prof:
        ring = []
        for i in range(segs):
            c, s = math.cos(TAU * i / segs), math.sin(TAU * i / segs)
            ring.append((c * rad, s * rad, z + c * rad * tz))
        rings.append(ring)
    return p.loft(rings)


def ferrule(p, z, r, h=0.07, segs=12):
    """A metal collar round the grip, centred on height z."""
    return p.lathe([(r * 0.9, 0.0), (r, h * 0.25), (r, h * 0.75), (r * 0.9, h)], (0, 0, z - h / 2), segments=segs)


def pommel(p, profile, z_bottom, segs=12):
    """A lathe pommel: profile [(radius, height above z_bottom)]."""
    return p.lathe(profile, (0, 0, z_bottom), segments=segs)


def disc_y(p, profile, z, half, x=0.0, segs=16):
    """A lathe spun round the Y axis (wheel pommels, gem settings): profile t runs 0..1 from y=-half to y=+half."""
    return p.lathe(profile, (x, -half, z), (x, half, z), segments=segs)


def gem_pair(p, radius, z, y, x=0.0, height=0.55, facets=8):
    """Two cut gems sitting on the two flats (the +Y and -Y faces) at distance y from the middle."""
    v = []
    for s in (1, -1):
        v += p.gem(radius, (x, s * y, z), r=(90, 0, 0), facets=facets, height=height)
    return v


def bezel_pair(p, radius, z, y, x=0.0, minor=0.02, segs=12, sides=5):
    v = []
    for s in (1, -1):
        v += p.torus(radius, minor, (x, s * y, z), r=(90, 0, 0), segments=segs, sides=sides)
    return v


def widen(stations, e):
    """Blade stations grown by e on both sides (glowing or honed edges sit just outside the main blade)."""
    out = [(st[0], st[1] + e) if len(st) == 2 else (st[0], st[1] + e, st[2] + e, st[3]) for st in stations]
    last = stations[-1]
    if (len(last) == 2 and last[1] < 1e-4) or (len(last) == 4 and last[1] + last[2] < 1e-4):
        z = last[0] + e * 1.6
        out[-1] = (z, 0.0) if len(last) == 2 else (z, 0.0, 0.0, last[3])
    return out


def pad(spine):
    """Extends a blade's spine list past both ends. Part.blade() only reads the spine for stations inside its z range
    (a station a float hair past the last entry falls back to the full thickness), so tips must stay inside it."""
    return [(spine[0][0] - 5.0, spine[0][1])] + list(spine) + [(spine[-1][0] + 5.0, spine[-1][1])]


def inlay(p, stations, spine=None, thickness=0.1, extra=0.012, edge=0.3):
    """A fuller, ridge or inlay strip: a thin blade a hair thicker than the main one, so it shows on both flats."""
    sp = [(z, t + extra) for z, t in spine] if spine else None
    return p.blade(stations, thickness=thickness + extra, edge=edge, spine=sp)


def edge_glow(p, stations, e=0.035, thickness=0.035, spine=None):
    """A thin blade just wider than the main one: only its edge shows, as a glowing (or honed) rim."""
    sp = [(z, min(t, thickness)) for z, t in spine] if spine else None
    return p.blade(widen(stations, e), thickness=thickness, edge=0.6, spine=sp)


def flatten(verts, k, y0=0.0):
    for v in verts:
        v.co.y = y0 + (v.co.y - y0) * k
    return verts


def seg_box(p, a, b, width, depth, y):
    """A thin bar from a=(x, z) to b=(x, z) lying on the plane at y (rune strokes)."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dz)
    ang = math.degrees(math.atan2(dx, dz))
    return p.box((width, depth, length + width * 0.7), ((a[0] + b[0]) / 2, y, (a[1] + b[1]) / 2), r=(0, ang, 0))


# Runic glyphs, strokes in a unit cell (x 0..1, z 0..1).
GLYPHS = [
    [((0.35, 0), (0.35, 1)), ((0.35, 1), (0.9, 0.75)), ((0.35, 0.65), (0.9, 0.4))],
    [((0.5, 0), (0.5, 1)), ((0.1, 1), (0.5, 0.6)), ((0.9, 1), (0.5, 0.6))],
    [((0.3, 0), (0.3, 1)), ((0.3, 0.85), (0.85, 0.55)), ((0.85, 0.55), (0.3, 0.3))],
    [((0.1, 0), (0.5, 1)), ((0.5, 1), (0.9, 0)), ((0.3, 0.45), (0.7, 0.45))],
    [((0.5, 0), (0.5, 1)), ((0.1, 0.3), (0.9, 0.7))],
    [((0.15, 0), (0.85, 1)), ((0.15, 1), (0.85, 0))],
    [((0.25, 0), (0.25, 1)), ((0.75, 0), (0.75, 1)), ((0.25, 0.7), (0.75, 0.35))],
    [((0.5, 0), (0.5, 1)), ((0.5, 0.5), (0.1, 0.85)), ((0.5, 0.5), (0.9, 0.85))],
]


def runes(p, zs, y, x=0.0, cell=(0.075, 0.15), stroke=0.017, depth=0.012, first=0):
    """A column of glyphs at heights zs, on both flats (y is the flat's distance from the middle)."""
    v = []
    for k, z in enumerate(zs):
        for (x0, z0), (x1, z1) in GLYPHS[(first + k) % len(GLYPHS)]:
            a = (x + (x0 - 0.5) * cell[0], z + (z0 - 0.5) * cell[1])
            b = (x + (x1 - 0.5) * cell[0], z + (z1 - 0.5) * cell[1])
            for s in (1, -1):
                v += seg_box(p, a, b, stroke, depth, s * (y + depth * 0.3))
    return v


def bolt(p, pts, y, width=0.045, depth=0.014, taper=True):
    """A flat zigzag strip on the plane at y (lightning veins, cracks). pts are (x, z)."""
    radii = [width / 2] * len(pts)
    if taper:
        radii[-1] = 0.0
    return p.tube([(x, y, z) for x, z in pts], radii, profile=flat_strip(depth / width), up=(0, 1, 0))


def offset_outline(pts, d):
    """Grows (d > 0) or shrinks a flat outline [(x, z)] by d, keeping its edges parallel (trims and insets)."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2
    sign = 1 if area > 0 else -1

    def normal(a, b):
        dx, dz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dz) or 1.0
        return (dz / length * sign, -dx / length * sign)

    out = []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        n1, n2 = normal(p0, p1), normal(p1, p2)
        mx, mz = n1[0] + n2[0], n1[1] + n2[1]
        length = math.hypot(mx, mz) or 1.0
        mx, mz = mx / length, mz / length
        cos_half = max(0.4, mx * n1[0] + mz * n1[1])
        out.append((p1[0] + mx * d / cos_half, p1[1] + mz * d / cos_half))
    return out


def mirrored(right):
    """A symmetric outline from its right half, listed from the bottom middle round to the top middle."""
    return right + [(-x, z) for x, z in reversed(right[1:-1])]


def _convex(face):
    face.normal_update()
    n = face.normal
    cos = [v.co for v in face.verts]
    k = len(cos)
    sign = 0
    for i in range(k):
        c = (cos[(i + 1) % k] - cos[i]).cross(cos[(i + 2) % k] - cos[(i + 1) % k]).dot(n)
        if abs(c) < 1e-9:
            continue
        s = 1 if c > 0 else -1
        if sign == 0:
            sign = s
        elif s != sign:
            return False
    return True


def fix_ngons(model):
    """Splits concave n-gons (from concave plate outlines) into triangles, so Studio's importer can't fold them."""
    for p in model.parts:
        if p.subdiv:
            continue
        faces = [f for f in p.bm.faces if len(f.verts) > 4 and not _convex(f)]
        if faces:
            bmesh.ops.triangulate(p.bm, faces=faces)
    return model


GLOW_SMALL = {"range": 5, "brightness": 1}
GLOW_MED = {"range": 8, "brightness": 1.5}
GLOW_BIG = {"range": 12, "brightness": 2}


# --------------------------------------------------------------------------------------------------------------------
# One-handed swords (~4.5 long): grip -0.42..0.22, guard at ~0.3, blade from ~0.33 up.


def training_sword():
    m = weapon("TrainingSword", "Wooden Sword", "Common", 1)
    spine = pad([(0.28, 0.17), (2.9, 0.16), (3.8, 0.08)])
    st = [(0.3, 0.2), (1.4, 0.2), (2.95, 0.19)]
    for k in range(1, 7):
        a = k / 6 * math.pi / 2
        st.append((2.95 + math.sin(a) * 0.85, 0.19 * math.cos(a) if k < 6 else 0.0))
    m.part("Blade", "LightWood", "Wood", sharp=35).blade(st, 0.17, edge=0.28, spine=spine)

    hilt = m.part("Hilt", "Wood", "Wood", sharp=35)
    inlay(hilt, [(0.45, 0.028), (2.55, 0.028), (2.78, 0.0)], spine, edge=0.3)  # carved groove
    bar(hilt, [(-0.52, 0, 0.31), (-0.28, 0, 0.28), (0, 0, 0.28), (0.28, 0, 0.28), (0.52, 0, 0.31)],
        [0.07, 0.072, 0.08, 0.072, 0.07], aspect=1.45)
    for s in (1, -1):
        hilt.ball((0.085, 0.11, 0.085), (s * 0.54, 0, 0.31), segments=10, rings=6)
    pommel(hilt, [(0.0, 0.0), (0.08, 0.015), (0.115, 0.07), (0.11, 0.14), (0.075, 0.185), (0.07, 0.2), (0.0, 0.21)],
           -0.62)

    pegs = m.part("Pegs", "DarkWood", "Wood")
    for x in (-0.3, 0.3):
        pegs.cylinder(0.03, 0.03, (x, -0.125, 0.28), (x, 0.125, 0.28), segments=8)

    rope = m.part("Rope", "Cloth", "Fabric")
    wrap(rope, -0.42, 0.2, 0.066, 0.075, 0.022, segs=10, tilt=16, style="rope")
    rope.torus(0.085, 0.026, (0, 0, 0.19), segments=12, sides=5)
    return m


def iron_sword():
    m = weapon("IronSword", "Iron Sword", "Common", 10)
    spine = pad([(0.28, 0.1), (3.2, 0.09), (3.75, 0.03)])
    st = [(0.32, 0.2), (1.6, 0.188), (2.9, 0.168), (3.4, 0.115), (3.75, 0.0)]
    m.part("Blade", "Iron", "Metal", sharp=30).blade(st, 0.1, edge=0.42, spine=spine)
    inlay(m.part("Fuller", "DarkSteel", "Metal", sharp=30), [(0.45, 0.032), (2.3, 0.032), (2.52, 0.0)], spine,
          edge=0.25)

    dark = G.shade("Iron", 0.7)
    guard = m.part("Guard", dark, "Metal", sharp=30)
    bar(guard, [(-0.6, 0, 0.3), (-0.56, 0, 0.3), (-0.3, 0, 0.29), (0, 0, 0.29), (0.3, 0, 0.29), (0.56, 0, 0.3),
                (0.6, 0, 0.3)], [0.045, 0.068, 0.056, 0.07, 0.056, 0.068, 0.045], aspect=1.35)
    guard.box((0.26, 0.2, 0.17), (0, 0, 0.29), bevel=0.035)
    pommel(guard, [(0.0, 0.0), (0.07, 0.01), (0.11, 0.06), (0.125, 0.12), (0.1, 0.19), (0.06, 0.23), (0.05, 0.26),
                   (0.0, 0.27)], -0.68)

    wrap(m.part("Grip", "Leather", "Leather"), -0.42, 0.22, 0.07, 0.11, 0.014)
    return m


def steel_sword():
    m = weapon("SteelSword", "Steel Sword", "Common", 20)
    spine = pad([(0.28, 0.11), (3.3, 0.095), (3.85, 0.03)])
    st = [(0.34, 0.21), (0.6, 0.205), (2.2, 0.188), (3.1, 0.162), (3.5, 0.1), (3.85, 0.0)]
    m.part("Blade", "Steel", "Metal", sharp=30, reflectance=0.08).blade(st, 0.11, edge=0.38, spine=spine)

    dark = m.part("Fuller", "DarkSteel", "Metal", sharp=30)
    inlay(dark, [(0.48, 0.036), (2.65, 0.036), (2.95, 0.0)], spine, edge=0.25)
    bar(dark, [(-0.68, 0, 0.42), (-0.5, 0, 0.33), (-0.25, 0, 0.29), (0, 0, 0.29), (0.25, 0, 0.29), (0.5, 0, 0.33),
               (0.68, 0, 0.42)], [0.045, 0.05, 0.06, 0.07, 0.06, 0.05, 0.045], aspect=1.4)
    dark.box((0.3, 0.22, 0.19), (0, 0, 0.29), bevel=0.04)
    for s in (1, -1):
        dark.ball((0.065, 0.075, 0.065), (s * 0.7, 0, 0.44), segments=10, rings=6)

    trim = m.part("Trim", "Steel", "Metal", sharp=30, reflectance=0.08)
    for s in (1, -1):  # langets: little chevrons running up onto the blade
        trim.plate([(-0.12, 0.0), (0.12, 0.0), (0.03, 0.2), (0.0, 0.24), (-0.03, 0.2)], 0.03,
                   at=(0, s * 0.068, 0.36), bevel=0.008)
    ferrule(trim, 0.2, 0.092, h=0.07)
    ferrule(trim, -0.42, 0.092, h=0.06)
    disc_y(trim, [(0.0, 0.08), (0.1, 0.08), (0.13, 0.0), (0.165, 0.18), (0.165, 0.82), (0.13, 1.0), (0.1, 0.92),
                  (0.0, 0.92)], -0.62, 0.065, segs=16)
    trim.cylinder(0.055, 0.045, (0, 0, -0.42), (0, 0, -0.48), segments=10)
    for s in (1, -1):
        trim.ball((0.06, 0.035, 0.06), (0, s * 0.06, -0.62), segments=10, rings=6)

    wrap(m.part("Grip", "DarkLeather", "Leather"), -0.4, 0.18, 0.07, 0.1, 0.014)
    return m


def wolf_fang_sword():
    m = weapon("WolfFangSword", "Wolf Fang Sword", "Uncommon", 6)
    z0, z1 = 0.34, 3.72

    def width(t):
        return 0.235 * (1 - t) ** 0.6 if t < 1 else 0.0

    def curve(t):
        return 0.13 * t ** 2.2

    # Saw teeth on the right edge: each ramps out toward the tip, then snaps back in.
    t_lo, period, count = 0.07, 0.095, 7
    st = []
    for i in range(4):
        t = t_lo * i / 4
        st.append((z0 + t * (z1 - z0), width(t), width(t), curve(t)))
    for k in range(count):
        for u, out in ((0.0, 0.0), (0.4, 0.5), (0.78, 1.0), (0.84, 0.75)):
            t = t_lo + (k + u) * period
            w = width(t)
            st.append((z0 + t * (z1 - z0), w, w + 0.085 * out * (1 - 0.4 * t), curve(t)))
    t_hi = t_lo + count * period
    for i in range(6):
        t = t_hi + (1 - t_hi) * i / 5
        st.append((z0 + t * (z1 - z0), width(t), width(t), curve(t)))
    st[-1] = (z1, 0.0, 0.0, curve(1.0))
    spine = pad([(0.3, 0.15), (2.6, 0.13), (3.72, 0.04)])
    bone = (212, 198, 160)
    blade = m.part("Blade", bone, "SmoothPlastic", sharp=35)
    blade.blade(st, 0.15, edge=0.45, spine=spine)
    ridge = m.part("Ridge", G.shade(bone, 0.8), "SmoothPlastic", sharp=35)
    inlay(ridge, [(z0 + 0.1, 0.035, 0.035, curve(0.03)), (z0 + 2.2, 0.03, 0.03, curve(0.66)),
                  (z0 + 2.6, 0.0, 0.0, curve(0.78))], spine, edge=0.4)

    fangs = m.part("Fangs", "Teeth", "SmoothPlastic", sharp=40)
    for k, t in enumerate((0.2, 0.36, 0.52, 0.68)):  # wolf teeth set into the left edge
        z = z0 + t * (z1 - z0)
        x = curve(t) - width(t)
        flatten(fangs.horn((x + 0.05, 0, z), (-1, 0, 0.55), 0.34 - 0.05 * k, 0.065, curve=(0, 0, 0.1),
                           segments=8, steps=4), 0.6)
    for s in (1, -1):  # the guard: two big canines curving up
        flatten(fangs.horn((s * 0.12, 0, 0.3), (s, 0, 0.2), 0.62, 0.095, curve=(0, 0, 0.32), segments=10,
                           steps=6), 0.8)
        fangs.horn((s * 0.042, 0.07, -0.86), (s * 0.15, 0.2, -1), 0.14, 0.024, curve=(0, -0.03, 0), segments=6,
                   steps=3)
        fangs.horn((s * 0.075, 0.05, -0.76), (s * 0.1, 0.25, -1), 0.08, 0.018, segments=6, steps=2)

    leather = m.part("Binding", "DarkLeather", "Leather", sharp=35)
    leather.box((0.32, 0.24, 0.17), (0, 0, 0.3), bevel=0.05)
    for s in (1, -1):
        leather.box((0.07, 0.27, 0.22), (s * 0.12, 0, 0.3), r=(0, s * 25, 0), bevel=0.02)
    leather.torus(0.088, 0.022, (0, 0, -0.41), segments=12, sides=5)

    fur = m.part("Fur", (124, 118, 124), "Fabric")
    fv = wrap(fur, -0.42, 0.17, 0.07, 0.12, 0.03, segs=10, tilt=-10, style="fur")
    fur.jitter(fv, 0.008, seed=3)
    collar = fur.ball((0.2, 0.15, 0.08), (0, 0, 0.2), segments=12, rings=6)
    fur.jitter(collar, 0.012, seed=4)

    # Wolf-skull pommel: the cranium under the grip, the snout pointing down, facing +Y.
    skull = m.part("Skull", "Bone", "SmoothPlastic", sharp=50)
    skull.ball((0.165, 0.135, 0.15), (0, -0.02, -0.53), segments=12, rings=8)
    rings = []
    for z, w, d, yc in [(-0.56, 0.12, 0.095, 0.02), (-0.67, 0.1, 0.08, 0.04), (-0.77, 0.078, 0.064, 0.055),
                        (-0.86, 0.06, 0.05, 0.062), (-0.91, 0.04, 0.034, 0.062)]:
        rings.append([(math.cos(TAU * i / 8) * w, yc + math.sin(TAU * i / 8) * d, z) for i in range(8)])
    skull.loft(rings)
    skull.box((0.05, 0.08, 0.2), (0, -0.12, -0.5), bevel=0.02)  # crest along the back of the skull
    for s in (1, -1):
        skull.ball((0.045, 0.06, 0.08), (s * 0.115, 0.0, -0.63), r=(0, s * 15, 0), segments=8, rings=5)  # cheeks
        skull.box((0.12, 0.05, 0.04), (s * 0.075, 0.11, -0.49), r=(0, -s * 22, 0), bevel=0.015)  # brows
    sockets = m.part("Sockets", "Black", "SmoothPlastic")
    for s in (1, -1):
        eye = [(-0.05, 0.012), (0.0, 0.03), (0.05, 0.014), (0.028, -0.024), (-0.022, -0.03)]
        sockets.plate([(s * x, z) for x, z in eye], 0.04, at=(s * 0.068, 0.1, -0.555), r=(0, -s * 16, -s * 22))
        sockets.ball((0.02, 0.02, 0.022), (s * 0.018, 0.09, -0.9), segments=6, rings=4)  # nostrils
    return m


def knight_blade():
    m = weapon("KnightBlade", "Knight's Blade", "Uncommon", 16)
    spine = pad([(0.28, 0.1), (3.6, 0.09), (4.1, 0.03)])
    st = [(0.34, 0.2), (0.9, 0.196), (2.6, 0.18), (3.55, 0.13), (4.1, 0.0)]
    m.part("Blade", "Steel", "Metal", sharp=30).blade(st, 0.1, edge=0.4, spine=spine)
    inlay(m.part("Fuller", "DarkSteel", "Metal", sharp=30), [(0.5, 0.032), (2.9, 0.032), (3.15, 0.0)], spine,
          edge=0.25)

    gold = m.part("Gold", "Gold", "Metal", sharp=30)
    bar(gold, [(-0.66, 0, 0.26), (-0.45, 0, 0.3), (-0.2, 0, 0.3), (0, 0, 0.3), (0.2, 0, 0.3), (0.45, 0, 0.3),
               (0.66, 0, 0.26)], [0.07, 0.05, 0.055, 0.06, 0.055, 0.05, 0.07], aspect=1.5)
    for s in (1, -1):  # trefoil finials
        gold.ball((0.07, 0.09, 0.07), (s * 0.72, 0, 0.26), segments=10, rings=6)
        gold.ball((0.05, 0.075, 0.05), (s * 0.67, 0, 0.35), segments=8, rings=6)
        gold.ball((0.05, 0.075, 0.05), (s * 0.67, 0, 0.17), segments=8, rings=6)
    shield = [(-0.15, 0.14), (0.15, 0.14), (0.15, 0.0), (0.1, -0.11), (0.0, -0.17), (-0.1, -0.11), (-0.15, 0.0)]
    gold.plate(offset_outline(shield, 0.028), 0.25, at=(0, 0, 0.3), bevel=0.012)
    gold.box((0.035, 0.32, 0.2), (0, 0, 0.29), bevel=0.008)  # the crest's cross
    gold.box((0.14, 0.32, 0.035), (0, 0, 0.34), bevel=0.008)
    ferrule(gold, 0.19, 0.092, h=0.07)
    ferrule(gold, -0.42, 0.092, h=0.06)
    pommel(gold, [(0.0, 0.0), (0.08, 0.01), (0.12, 0.06), (0.13, 0.12), (0.1, 0.18), (0.06, 0.21), (0.055, 0.24),
                  (0.0, 0.25)], -0.69, segs=8)

    crest = m.part("Crest", (38, 84, 190), "SmoothPlastic", sharp=30)
    crest.plate(shield, 0.29, at=(0, 0, 0.3), bevel=0.01)
    for s in (1, -1):
        crest.ball((0.05, 0.03, 0.05), (0, s * 0.115, -0.57), segments=10, rings=6)

    wrap(m.part("Grip", (34, 66, 150), "Leather"), -0.4, 0.17, 0.07, 0.1, 0.014)
    return m


def moonsteel_sword():
    m = weapon("MoonsteelSword", "Moonsteel Sword", "Rare", 12)
    moon = (176, 198, 232)
    spine = pad([(0.3, 0.1), (3.4, 0.09), (3.92, 0.03)])
    st = [(0.36, 0.19), (1.2, 0.178), (2.4, 0.205), (3.1, 0.18), (3.5, 0.11), (3.92, 0.0)]
    m.part("Blade", moon, "Metal", sharp=30, reflectance=0.1).blade(st, 0.1, edge=0.42, spine=spine)
    inlay(m.part("Fuller", (100, 128, 190), "Metal", sharp=30), [(0.52, 0.03), (2.55, 0.034), (2.95, 0.0)], spine,
          edge=0.3)

    silver = m.part("Silver", "Silver", "Metal", sharp=None, reflectance=0.1)
    pts, radii = [], []
    n = 18
    for i in range(n + 1):
        s = i / n
        a = math.radians(-90 + (s - 0.5) * 232)
        pts.append((math.cos(a) * 0.42, 0, 0.67 + math.sin(a) * 0.42))
        radii.append(0.125 * math.sin(math.pi * s) ** 0.8)
    radii[0] = radii[-1] = 0.0
    silver.tube(pts, radii, profile=ellipse(0.55, 10), up=(0, 1, 0))
    bezel_pair(silver, 0.108, 0.27, 0.062, minor=0.022)
    ferrule(silver, 0.17, 0.092, h=0.06)
    ferrule(silver, -0.42, 0.092, h=0.06)
    pommel(silver, [(0.0, 0.0), (0.06, 0.01), (0.1, 0.05), (0.12, 0.12), (0.1, 0.18), (0.06, 0.21), (0.055, 0.24),
                    (0.0, 0.25)], -0.69)

    stone = m.part("Moonstone", (205, 228, 255), "Neon", glow=GLOW_SMALL)
    stone.gem(0.1, (0, 0, 0.27), r=(90, 0, 0), facets=10, height=0.95)
    for s in (1, -1):
        stone.ball((0.05, 0.03, 0.05), (0, s * 0.112, -0.57), segments=10, rings=6)

    wrap(m.part("Grip", (42, 52, 100), "Leather"), -0.4, 0.15, 0.07, 0.1, 0.014)
    return m


def runeblade():
    m = weapon("Runeblade", "Runeblade", "Rare", 24)
    dark = (64, 68, 86)
    spine = pad([(0.28, 0.12), (3.25, 0.11), (3.85, 0.035)])
    st = [(0.34, 0.22), (2.9, 0.212), (3.25, 0.19), (3.85, 0.0)]
    m.part("Blade", dark, "Metal", sharp=30).blade(st, 0.12, edge=0.35, spine=spine)
    channel = m.part("Channel", (26, 28, 38), "SmoothPlastic", sharp=30)
    inlay(channel, [(0.62, 0.052), (2.95, 0.052), (3.15, 0.0)], spine, edge=0.15)

    glow = m.part("Runes", (90, 180, 255), "Neon", glow=GLOW_MED)
    runes(glow, [0.85 + 0.3 * k for k in range(7)], 0.067, cell=(0.07, 0.15), stroke=0.016)
    gem_pair(glow, 0.07, 0.33, 0.105, height=0.6)
    gem_pair(glow, 0.045, -0.56, 0.115, height=0.6)

    right = [(0.0, -0.14), (0.1, -0.12), (0.24, -0.06), (0.42, 0.0), (0.58, 0.1), (0.68, 0.27), (0.52, 0.16),
             (0.34, 0.11), (0.2, 0.13), (0.11, 0.22), (0.0, 0.4)]
    outline = mirrored(right)
    guard = m.part("Guard", G.shade(dark, 0.85), "Metal", sharp=30)
    guard.plate(outline, 0.21, at=(0, 0, 0.3), bevel=0.015)
    pommel(guard, [(0.0, 0.0), (0.06, 0.0), (0.11, 0.05), (0.125, 0.12), (0.09, 0.2), (0.055, 0.22), (0.0, 0.23)],
           -0.66, segs=6)
    silver = m.part("Silver", "Silver", "Metal", sharp=30)
    silver.plate(offset_outline(outline, 0.035), 0.15, at=(0, 0, 0.3), bevel=0.01)
    bezel_pair(silver, 0.075, 0.33, 0.105, minor=0.018)
    ferrule(silver, 0.16, 0.092, h=0.06)
    ferrule(silver, -0.42, 0.092, h=0.06)
    silver.torus(0.12, 0.022, (0, 0, -0.54), segments=12, sides=5)

    wrap(m.part("Grip", (30, 30, 40), "Leather"), -0.4, 0.14, 0.07, 0.1, 0.014)
    return m


def emberbrand():
    m = weapon("Emberbrand", "Emberbrand", "Epic", 18)
    n = 24
    z0, z1 = 0.36, 3.92
    st, ridge = [], []
    for i in range(n + 1):
        t = i / n
        z = z0 + t * (z1 - z0)
        w = 0.225 * (1 - 0.28 * t)
        if t > 0.76:
            w *= ((1 - t) / 0.24) ** 0.7
        wave = math.sin(t * TAU * 2.4 + 0.2)
        xo = 0.055 * wave * (0.4 + 0.6 * t) + 0.16 * max(0.0, t - 0.7) ** 2 / 0.09
        # the two edges flicker out of step, like flame
        left = w * (1 + 0.12 * math.sin(t * TAU * 3.3 + 1.1) * min(1.0, t * 4))
        right = w * (1 + 0.12 * math.sin(t * TAU * 2.9 + 2.4) * min(1.0, t * 4))
        st.append((z, left, right, xo))
        if t <= 0.72:
            ridge.append((z, 0.04 * (1 - 0.4 * t), 0.04 * (1 - 0.4 * t), xo))
    st[-1] = (z1, 0.0, 0.0, st[-1][3])
    ridge.append((z0 + 0.78 * (z1 - z0), 0.0, 0.0, ridge[-1][3] + 0.02))
    spine = pad([(0.3, 0.12), (3.2, 0.1), (3.92, 0.03)])
    m.part("Blade", (178, 58, 40), "Metal", sharp=30).blade(st, 0.12, edge=0.4, spine=spine)
    gold = m.part("Gold", "Gold", "Metal", sharp=30)
    inlay(gold, ridge, spine, edge=0.4)
    edge_glow(m.part("EmberEdge", (255, 150, 50), "Neon"), st, e=0.045, thickness=0.04)

    scales = m.part("Guard", (96, 26, 28), "Metal", sharp=30)
    bar(scales, [(-0.42, 0, 0.33), (-0.2, 0, 0.29), (0, 0, 0.28), (0.2, 0, 0.29), (0.42, 0, 0.33)],
        [0.07, 0.085, 0.07, 0.085, 0.07], aspect=1.4)
    disc_y(scales, [(0.0, 0.0), (0.12, 0.0), (0.155, 0.2), (0.155, 0.8), (0.12, 1.0), (0.0, 1.0)], 0.3, 0.1,
           segs=14)
    for s in (1, -1):
        scales.ball((0.1, 0.115, 0.1), (s * 0.43, 0, 0.34), segments=10, rings=6)  # the claw's knuckles
        for y in (0.075, -0.075):
            scales.ball((0.06, 0.05, 0.06), (s * 0.33, y, 0.37), segments=6, rings=4)

    # Dragon talons: two fingers per side clutch the blade's flats, a big claw rises outside, a spur points down.
    talons = m.part("Talons", (34, 28, 36), "SmoothPlastic", sharp=40)
    for s in (1, -1):
        for y in (0.075, -0.075):
            talons.horn((s * 0.33, y, 0.38), (s * 0.25, 0, 1), 0.44, 0.052, curve=(-s * 0.25, 0, -0.03),
                        segments=6, steps=5)
        talons.horn((s * 0.47, 0, 0.4), (s * 0.35, 0, 1), 0.52, 0.068, curve=(-s * 0.2, 0, 0), segments=7, steps=5)
        talons.horn((s * 0.5, 0, 0.3), (s, 0, -0.45), 0.3, 0.06, curve=(0, 0, 0.12), segments=6, steps=4)
    for k in range(4):  # the pommel claw gripping an ember
        a = TAU * (k + 0.5) / 4
        c, sn = math.cos(a), math.sin(a)
        talons.horn((c * 0.05, sn * 0.05, -0.45), (c * 0.7, sn * 0.7, -1), 0.24, 0.032,
                    curve=(-c * 0.12, -sn * 0.12, -0.03), segments=6, steps=4)

    ember = m.part("Ember", (255, 96, 30), "Neon", glow=GLOW_MED)
    gem_pair(ember, 0.09, 0.3, 0.1, height=0.7, facets=10)
    ember.ball(0.1, (0, 0, -0.6), segments=12, rings=8)

    bezel_pair(gold, 0.098, 0.3, 0.1, minor=0.02, sides=4)
    ferrule(gold, 0.18, 0.092, h=0.06)
    ferrule(gold, -0.42, 0.092, h=0.07)
    wrap(m.part("Grip", (72, 26, 28), "Leather"), -0.4, 0.15, 0.07, 0.1, 0.014)
    return m


def dawnbringer():
    m = weapon("Dawnbringer", "Dawnbringer", "Legendary", 28)
    spine = pad([(0.3, 0.11), (3.4, 0.1), (4.05, 0.03)])
    st = [(0.4, 0.23), (0.9, 0.2), (1.8, 0.2), (2.8, 0.26), (3.3, 0.24), (3.7, 0.14), (4.05, 0.0)]
    white = (246, 242, 230)
    m.part("Blade", white, "SmoothPlastic", sharp=30).blade(st, 0.11, edge=0.4, spine=spine)
    edge_glow(m.part("LightEdge", (255, 238, 170), "Neon"), st, e=0.035, thickness=0.035)

    gold = m.part("Gold", "Gold", "Metal", sharp=30)
    inlay(gold, [(0.5, 0.045), (2.55, 0.045), (2.85, 0.1), (3.25, 0.0)], spine, edge=0.35)
    # Sun setting: a disc with a ring of rays.
    disc_y(gold, [(0.0, 0.0), (0.16, 0.0), (0.2, 0.22), (0.2, 0.78), (0.16, 1.0), (0.0, 1.0)], 0.33, 0.09, segs=16)
    for k in range(16):
        a = TAU * k / 16
        c, s = math.cos(a), math.sin(a)
        if abs(c) < 0.45:
            continue  # leave room for the blade and grip
        length = 0.24 if k % 2 == 0 else 0.15
        flatten(gold.horn((c * 0.17, 0, 0.33 + s * 0.17), (c, 0, s), length, 0.05, segments=6, steps=3), 0.55)
    ferrule(gold, 0.18, 0.092, h=0.07)
    ferrule(gold, -0.42, 0.092, h=0.07)
    ferrule(gold, -0.12, 0.092, h=0.04)
    pommel(gold, [(0.0, 0.0), (0.06, 0.0), (0.1, 0.04), (0.12, 0.1), (0.1, 0.16), (0.06, 0.19), (0.0, 0.2)],
           -0.66, segs=10)
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        c, s = math.cos(a), math.sin(a)
        flatten(gold.horn((c * 0.1, 0, -0.56 + s * 0.1), (c, 0, s), 0.12, 0.035, segments=5, steps=2), 0.6)

    # Wings: a gold arm sweeping up and out, white primaries fanning from it, gold coverts over their roots.
    def arm(t):
        p0, p1, p2 = (0.15, 0.36), (0.52, 0.4), (0.7, 0.98)
        u = 1 - t
        return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])

    feathers = m.part("Feathers", (252, 250, 244), "SmoothPlastic", sharp=40)
    k = 9
    pts = [arm(i / (k - 1)) for i in range(k)]
    radii = [0.075 - 0.05 * i / (k - 1) for i in range(k)]
    radii[-1] = 0.0
    for s in (1, -1):
        bar(gold, [(s * x, 0, z) for x, z in pts], radii, aspect=1.0)
    n = 7
    for i in range(n):
        f = i / (n - 1)
        x, z = arm(0.12 + 0.86 * f)
        ang = -55 + 117 * f
        length = 0.24 + 0.26 * f ** 0.8
        hw = 0.075
        outline = [(0, -hw * 0.6), (length * 0.2, -hw), (length * 0.8, -hw * 0.7), (length, 0.0),
                   (length * 0.8, hw * 0.7), (length * 0.2, hw), (0, hw * 0.6)]
        y = 0.012 if i % 2 else -0.012
        fv = feathers.plate(outline, 0.035, at=(x, y, z), r=(0, -ang, 0))
        feathers.mirror(fv)
        if i < n - 1:
            cov = [(-0.02, -0.04), (0.07, -0.055), (0.17, 0.0), (0.07, 0.055), (-0.02, 0.04)]
            gv = gold.plate(cov, 0.06, at=(x, 0, z), r=(0, -ang - 6, 0))
            gold.mirror(gv)
            # a shorter secondary feather filling the gap to the next primary
            x2, z2 = arm(0.12 + 0.86 * (f + 0.5 / (n - 1)))
            ang2, length2, hw2 = ang + 117 / (n - 1) / 2, length * 0.72, 0.062
            outline2 = [(0, -hw2 * 0.6), (length2 * 0.2, -hw2), (length2 * 0.8, -hw2 * 0.7), (length2, 0.0),
                        (length2 * 0.8, hw2 * 0.7), (length2 * 0.2, hw2), (0, hw2 * 0.6)]
            sv = feathers.plate(outline2, 0.05, at=(x2, 0, z2), r=(0, -ang2, 0))
            feathers.mirror(sv)

    sun = m.part("SunGem", (255, 214, 96), "Neon", glow=GLOW_BIG)
    gem_pair(sun, 0.135, 0.33, 0.09, height=0.7, facets=12)
    gem_pair(sun, 0.05, -0.56, 0.035, height=0.9, facets=8)

    wrap(m.part("Grip", (236, 230, 214), "Leather"), -0.4, 0.15, 0.07, 0.1, 0.014)
    return m


# --------------------------------------------------------------------------------------------------------------------
# Greatswords (~6.5 long): grip -1.15..0.3 (the origin is the upper hand), guard at ~0.35, blade from ~0.42 up.


def oak_greatsword():
    m = weapon("OakGreatsword", "Oak Greatsword", "Common", 1)
    spine = pad([(0.35, 0.24), (4.2, 0.22), (5.15, 0.12)])
    st = [(0.4, 0.3), (1.5, 0.3), (4.25, 0.28)]
    for k in range(1, 7):
        a = k / 6 * math.pi / 2
        st.append((4.25 + math.sin(a) * 0.9, 0.28 * math.cos(a) if k < 6 else 0.0))
    m.part("Blade", "LightWood", "Wood", sharp=35).blade(st, 0.24, edge=0.25, spine=spine)

    wood = m.part("Hilt", "Wood", "Wood", sharp=35)
    wood.box((1.3, 0.32, 0.24), (0, 0, 0.34), bevel=0.06)
    pommel(wood, [(0.0, 0.0), (0.1, 0.02), (0.15, 0.09), (0.145, 0.17), (0.1, 0.23), (0.09, 0.26), (0.0, 0.27)],
           -1.4)

    iron = m.part("Bands", "Iron", "Metal", sharp=30)
    for z, w, t in [(1.35, 0.3, 0.234), (2.7, 0.295, 0.228), (3.95, 0.285, 0.224)]:
        iron.box((2 * w + 0.05, t + 0.045, 0.13), (0, 0, z), bevel=0.02)
        for x in (-w * 0.55, w * 0.55):
            for s in (1, -1):
                iron.ball(0.035, (x, s * (t / 2 + 0.024), z), segments=8, rings=5)
    for s in (1, -1):
        iron.box((0.13, 0.36, 0.28), (s * 0.62, 0, 0.34), bevel=0.03)
    iron.torus(0.1, 0.03, (0, 0, -1.16), segments=12, sides=5)
    ferrule(iron, 0.24, 0.11, h=0.07)

    wrap(m.part("Grip", "Leather", "Leather"), -1.16, 0.22, 0.085, 0.13, 0.016)
    return m


def iron_greatsword():
    m = weapon("IronGreatsword", "Iron Greatsword", "Common", 10)
    spine = pad([(0.35, 0.13), (4.4, 0.115), (5.15, 0.035)])
    st = [(0.42, 0.3), (1.0, 0.29), (3.6, 0.26), (4.5, 0.185), (5.15, 0.0)]
    m.part("Blade", "Iron", "Metal", sharp=30).blade(st, 0.13, edge=0.4, spine=spine)
    inlay(m.part("Fuller", "DarkSteel", "Metal", sharp=30), [(0.6, 0.045), (3.4, 0.045), (3.7, 0.0)], spine,
          edge=0.25)

    dark = G.shade("Iron", 0.7)
    guard = m.part("Guard", dark, "Metal", sharp=30)
    bar(guard, [(-0.86, 0, 0.3), (-0.6, 0, 0.35), (0, 0, 0.36), (0.6, 0, 0.35), (0.86, 0, 0.3)],
        [0.085, 0.065, 0.08, 0.065, 0.085], aspect=1.3)
    guard.box((0.34, 0.24, 0.22), (0, 0, 0.36), bevel=0.04)
    pommel(guard, [(0.0, 0.0), (0.08, 0.01), (0.13, 0.07), (0.145, 0.14), (0.12, 0.22), (0.07, 0.27), (0.06, 0.3),
                   (0.0, 0.31)], -1.44)
    ferrule(guard, -0.42, 0.118, h=0.06)

    wrap(m.part("Grip", "Leather", "Leather"), -1.15, 0.26, 0.085, 0.13, 0.016)
    return m


def steel_claymore():
    m = weapon("SteelClaymore", "Steel Claymore", "Common", 20)
    spine = pad([(0.35, 0.12), (4.6, 0.105), (5.2, 0.035)])
    st = [(0.44, 0.25), (1.2, 0.242), (3.8, 0.218), (4.6, 0.152), (5.2, 0.0)]
    m.part("Blade", "Steel", "Metal", sharp=30, reflectance=0.08).blade(st, 0.12, edge=0.4, spine=spine)
    inlay(m.part("Fuller", "DarkSteel", "Metal", sharp=30), [(0.75, 0.04), (3.6, 0.04), (3.9, 0.0)], spine,
          edge=0.25)

    hilt = m.part("Hilt", (150, 158, 174), "Metal", sharp=30, reflectance=0.05)
    hilt.box((0.32, 0.24, 0.2), (0, 0, 0.36), bevel=0.04)
    for s in (1, -1):
        end = V(s * 0.6, 0, 0.74)
        start = V(s * 0.12, 0, 0.36)
        d = (end - start).normalized()
        bar(hilt, [start, start.lerp(end, 0.5), end], [0.07, 0.055, 0.05], aspect=1.3)
        perp = V(-d.z, 0, d.x)
        c = end + d * 0.085
        for off in (d, -d, perp, -perp):
            ctr = c + off * 0.085
            hilt.torus(0.062, 0.021, ctr, r=(90, 0, 0), segments=10, sides=5)
        hilt.ball(0.035, c, segments=8, rings=5)
        hilt.plate([(-0.08, 0.0), (0.08, 0.0), (0.05, 0.3), (0.0, 0.38), (-0.05, 0.3)], 0.028,
                   at=(0, s * 0.072, 0.42), bevel=0.008)  # langets
    ferrule(hilt, 0.24, 0.11, h=0.07)
    ferrule(hilt, -1.13, 0.11, h=0.06)
    hilt.cylinder(0.06, 0.05, (0, 0, -1.14), (0, 0, -1.22), segments=10)
    disc_y(hilt, [(0.0, 0.08), (0.11, 0.08), (0.14, 0.0), (0.18, 0.18), (0.18, 0.82), (0.14, 1.0), (0.11, 0.92),
                  (0.0, 0.92)], -1.36, 0.07, segs=16)
    for s in (1, -1):
        hilt.ball((0.065, 0.035, 0.065), (0, s * 0.066, -1.36), segments=10, rings=6)

    wrap(m.part("Grip", "DarkLeather", "Leather"), -1.12, 0.22, 0.085, 0.12, 0.016)
    return m


def tusk_cleaver():
    m = weapon("TuskCleaver", "Tusk Cleaver", "Uncommon", 6)
    spine = pad([(0.35, 0.2), (4.6, 0.18), (5.15, 0.12)])
    st = [(0.42, 0.22, 0.28, 0.0), (1.2, 0.24, 0.33, 0.0), (2.6, 0.27, 0.43, 0.0), (4.0, 0.29, 0.52, 0.0),
          (4.55, 0.3, 0.56, 0.0), (5.12, 0.03, 0.03, 0.52)]
    iron = (112, 114, 122)
    m.part("Blade", iron, "Metal", sharp=30).blade(st, 0.2, edge=0.3, single_edge=True, spine=spine)
    honed = [(z, max(left - 0.12, 0.0), right + 0.045, xo) for z, left, right, xo in st[:-1]] + [(5.17, 0.0, 0.0, 0.53)]
    m.part("HonedEdge", (214, 220, 230), "Metal", sharp=30).blade(honed, 0.06, edge=0.4, single_edge=True)

    dark = m.part("Hilt", G.shade(iron, 0.7), "Metal", sharp=30)
    dark.box((0.82, 0.3, 0.2), (0.02, 0, 0.33), bevel=0.05)
    for x, z in [(-0.1, 1.0), (0.12, 1.0), (-0.12, 3.1), (-0.12, 4.2)]:
        for s in (1, -1):
            dark.ball(0.038, (x, s * 0.095, z), segments=8, rings=5)
    pommel(dark, [(0.0, 0.0), (0.09, 0.02), (0.13, 0.07), (0.12, 0.13), (0.1, 0.16), (0.0, 0.17)], -1.3)
    dark.torus(0.11, 0.026, (0, 0, -1.4), r=(90, 0, 0), segments=12, sides=5)

    tusks = m.part("Tusks", (238, 228, 200), "SmoothPlastic", sharp=40)
    for s in (1, -1):
        tusks.horn((s * 0.3, 0, 0.3), (s, 0, 0.5), 1.05, 0.12, curve=(-s * 0.3, 0, 0.42), segments=10, steps=8)
    for z in (2.0, 3.25):
        tusks.horn((-0.22, 0, z), (-1, 0, 0.6), 0.36, 0.06, curve=(0, 0, 0.12), segments=8, steps=4)

    straps = m.part("Straps", "DarkLeather", "Leather", sharp=35)
    for z, w in [(0.72, 0.28), (0.9, 0.29)]:
        straps.box((w * 2 + 0.06, 0.25, 0.09), (0.03, 0, z), bevel=0.02)
    for s in (1, -1):
        straps.box((0.12, 0.3, 0.3), (s * 0.42, 0, 0.36), r=(0, s * 60, 0), bevel=0.025)
    for z in (-0.95, -0.4, 0.1):
        straps.torus(0.098, 0.024, (0, 0, z), segments=12, sides=5)

    grip = m.part("Grip", "Wood", "Wood", sharp=35)
    grip.lathe([(0.08, 0.0), (0.09, 0.3), (0.085, 0.8), (0.09, 1.25), (0.085, 1.5)], (0, 0, -1.18), segments=10)
    return m


def troll_cleaver():
    m = weapon("TrollCleaver", "Troll Cleaver", "Uncommon", 16)
    st = [(0.44, 0.3, 0.36, 0.0), (1.2, 0.32, 0.42, 0.02), (1.96, 0.33, 0.46, 0.0), (2.04, 0.33, 0.462, 0.0),
          (2.12, 0.335, 0.465, 0.0), (3.0, 0.36, 0.5, -0.01), (3.54, 0.37, 0.53, 0.0), (3.62, 0.37, 0.532, 0.0),
          (3.7, 0.37, 0.534, 0.0), (4.4, 0.38, 0.55, 0.02), (4.8, 0.36, 0.48, 0.0), (5.08, 0.12, 0.1, -0.16)]
    slab_color = (118, 112, 106)
    slab = m.part("Slab", slab_color, "CorrodedMetal", sharp=30)
    sv = slab.blade(st, 0.32, edge=0.25, single_edge=True)
    for v in sv:  # chip two V-notches into the cutting edge
        if v.co.x > 0 and abs(v.co.y) < 0.01 and min(abs(v.co.z - 2.04), abs(v.co.z - 3.62)) < 0.01:
            v.co.x -= 0.12
    slab.jitter(sv, 0.004, seed=11)

    patch = m.part("Patches", (84, 82, 84), "Metal", sharp=30)
    patch.box((0.42, 0.35, 0.52), (-0.02, 0, 1.45), r=(0, 7, 0), bevel=0.02)
    patch.box((0.36, 0.35, 0.42), (-0.06, 0, 3.3), r=(0, -11, 0), bevel=0.02)
    bar(patch, [(-0.58, 0, 0.36), (-0.2, 0, 0.32), (0.2, 0, 0.33), (0.62, 0, 0.38)], [0.09, 0.1, 0.1, 0.09],
        aspect=1.6)
    gv = patch.box((0.36, 0.34, 0.24), (0, 0, 0.35), bevel=0.04)
    patch.jitter(gv, 0.015, seed=5)

    rivets = m.part("Rivets", (150, 146, 140), "Metal")
    spots = [(-0.17, 1.24), (0.15, 1.27), (-0.19, 1.63), (0.13, 1.66), (-0.2, 3.13), (0.07, 3.08), (-0.18, 3.48),
             (0.09, 3.43), (-0.3, 2.4), (-0.3, 4.1)]
    for x, z in spots:
        for s in (1, -1):
            rivets.ball((0.04, 0.025, 0.04), (x, s * 0.177, z), segments=6, rings=4)
    for x in (-0.4, 0.42):
        for s in (1, -1):
            rivets.ball((0.04, 0.025, 0.04), (x, s * 0.17, 0.36), segments=6, rings=4)

    bone = m.part("BoneGrip", "Bone", "SmoothPlastic")
    bone.lathe([(0.11, 0.0), (0.085, 0.18), (0.075, 0.5), (0.072, 0.9), (0.08, 1.25), (0.11, 1.48)], (0, 0, -1.14),
               segments=10)
    for s in (1, -1):
        bone.ball((0.1, 0.1, 0.11), (s * 0.07, 0, -1.2), segments=10, rings=7)
    bone.ball((0.09, 0.08, 0.06), (0, 0.04, -1.13), segments=8, rings=5)

    wraps = m.part("Wraps", "Leather", "Leather")
    for z in (-0.7, -0.15):
        wrap(wraps, z - 0.12, z + 0.12, 0.08, 0.08, 0.014, segs=10, tilt=10)
    wraps.box((0.2, 0.36, 0.12), (0.25, 0, 0.36), r=(0, 20, 0), bevel=0.02)
    return m


def golemheart_greatsword():
    m = weapon("GolemheartGreatsword", "Golemheart Greatsword", "Rare", 12)
    rng = random.Random(21)
    st = []
    zs = [0.44, 0.8, 1.2, 1.6, 2.0, 2.4, 2.8, 3.2, 3.6, 4.0, 4.4, 4.75]
    for z in zs:
        w = 0.35 if z < 4.4 else 0.35 - (z - 4.4) * 0.3
        st.append((z, w + rng.uniform(-0.025, 0.025), w + rng.uniform(-0.025, 0.025), 0.0))
    st.append((4.95, 0.22, 0.22, 0.0))
    st.append((5.2, 0.0, 0.0, 0.0))
    stone = m.part("Blade", (140, 136, 130), "Slate", sharp=30)
    sv = stone.blade(st, 0.3, edge=0.32, spine=pad([(0.4, 0.3), (4.3, 0.28), (5.18, 0.1)]))
    stone.jitter(sv, 0.012, seed=2)

    rock = m.part("Rock", (90, 88, 94), "Slate", sharp=30)
    gv = rock.box((0.7, 0.4, 0.3), (0, 0, 0.34), bevel=0.06)
    rock.jitter(gv, 0.015, seed=7)
    for s in (1, -1):
        rv = rock.ico((0.24, 0.22, 0.2), (s * 0.5, 0, 0.4), subdivisions=1)
        rock.jitter(rv, 0.025, seed=8 if s > 0 else 9)
    pv = rock.ico((0.17, 0.16, 0.16), (0, 0, -1.33), subdivisions=1)
    rock.jitter(pv, 0.02, seed=10)

    bronze = m.part("Bronze", "Bronze", "Metal", sharp=30)
    bronze.plate([(0.0, 0.5), (0.3, 0.0), (0.0, -0.5), (-0.3, 0.0)], 0.34, at=(0, 0, 2.4), bevel=0.03)
    for z, w, t in [(0.95, 0.35, 0.3), (3.55, 0.35, 0.29)]:
        bronze.box((2 * w + 0.06, t + 0.05, 0.12), (0, 0, z), bevel=0.025)
    bronze.box((1.32, 0.3, 0.07), (0, 0, 0.5), bevel=0.02)
    ferrule(bronze, 0.22, 0.11, h=0.07)
    ferrule(bronze, -1.15, 0.11, h=0.07)
    bronze.cylinder(0.12, 0.09, (0, 0, -1.19), (0, 0, -1.24), segments=10)

    core = m.part("Core", (255, 168, 40), "Neon", glow=GLOW_MED)
    cv = gem_pair(core, 0.19, 2.4, 0.17, height=0.75, facets=8)
    for v in cv:  # stretch the heart crystal to follow the diamond frame
        v.co.z = 2.4 + (v.co.z - 2.4) * 1.75
    for s in (1, -1):  # glowing cracks leaking from the heart
        for pts in ([(0.0, 2.88), (0.05, 3.05), (-0.03, 3.2), (0.02, 3.4)],
                    [(0.02, 1.92), (-0.05, 1.75), (0.03, 1.6), (-0.02, 1.42)],
                    [(0.18, 2.62), (0.24, 2.78), (0.2, 2.9)],
                    [(-0.18, 2.18), (-0.24, 2.02), (-0.2, 1.9)]):
            bolt(core, pts, s * 0.152, width=0.04, depth=0.014)
    gem_pair(core, 0.05, -1.33, 0.15, height=0.7)

    wrap(m.part("Grip", "DarkLeather", "Leather"), -1.12, 0.18, 0.088, 0.13, 0.016)
    return m


def stormcaller_greatsword():
    m = weapon("StormcallerGreatsword", "Stormcaller Greatsword", "Rare", 24)
    spine = pad([(0.4, 0.13), (4.6, 0.115), (5.2, 0.035)])
    st = [(0.46, 0.27), (1.0, 0.262), (3.8, 0.24), (4.6, 0.16), (5.2, 0.0)]
    m.part("Blade", (178, 190, 212), "Metal", sharp=30, reflectance=0.08).blade(st, 0.13, edge=0.38, spine=spine)

    bolts = m.part("Lightning", (255, 232, 90), "Neon", glow=GLOW_MED)
    main = [(0.0, 0.6), (0.08, 0.95), (-0.06, 1.3), (0.1, 1.75), (-0.08, 2.2), (0.07, 2.6), (-0.1, 3.05),
            (0.06, 3.45), (-0.05, 3.85), (0.03, 4.3)]
    branches = [[(0.08, 0.95), (0.15, 1.12), (0.12, 1.28)], [(-0.08, 2.2), (-0.15, 2.38), (-0.12, 2.55)],
                [(0.07, 2.6), (0.15, 2.82), (0.11, 2.95)], [(-0.05, 3.85), (-0.12, 4.0), (-0.09, 4.12)]]
    for s in (1, -1):
        y = s * 0.068
        bolt(bolts, main, y, width=0.045, depth=0.014)
        for br in branches:
            bolt(bolts, br, y, width=0.03, depth=0.014)
    for sx in (1, -1):  # bolts striking down out of the cloud
        bolt(bolts, [(sx * 0.42, 0.28), (sx * 0.5, 0.15), (sx * 0.42, 0.1), (sx * 0.52, -0.08)], 0.0, width=0.05,
             depth=0.04)
        bolt(bolts, [(sx * 0.66, 0.34), (sx * 0.74, 0.24), (sx * 0.68, 0.2), (sx * 0.78, 0.06)], 0.0, width=0.04,
             depth=0.035)
    gem_pair(bolts, 0.09, 0.4, 0.2, height=0.6)
    gem_pair(bolts, 0.045, -1.3, 0.125, height=0.6)

    cloud = m.part("Cloud", (90, 98, 128), "SmoothPlastic")
    puffs = [(0.0, 0.4, 0.25), (0.24, 0.44, 0.19), (0.44, 0.38, 0.15), (0.6, 0.43, 0.11), (0.16, 0.28, 0.15),
             (0.34, 0.29, 0.12)]
    for x, z, r in puffs:
        for s in ((1, -1) if x else (1,)):
            cloud.ball((r, r * 0.8, r * 0.9), (s * x, 0, z), segments=10, rings=6)
    cloud.ball((0.13, 0.11, 0.12), (0, 0, -1.3), segments=10, rings=6)
    for s in (1, -1):
        cloud.ball((0.09, 0.08, 0.08), (s * 0.1, 0, -1.26), segments=8, rings=5)
    light = m.part("CloudLight", (150, 160, 190), "SmoothPlastic")
    for x, z, r in [(0.12, 0.55, 0.14), (0.34, 0.52, 0.12)]:
        for s in (1, -1):
            light.ball((r, r * 0.72, r * 0.8), (s * x, 0, z), segments=8, rings=5)

    silver = m.part("Silver", "Silver", "Metal", sharp=30)
    bezel_pair(silver, 0.098, 0.4, 0.2, minor=0.022, sides=4)
    ferrule(silver, 0.16, 0.11, h=0.07)
    ferrule(silver, -1.15, 0.11, h=0.07)

    wrap(m.part("Grip", (40, 46, 78), "Leather"), -1.14, 0.14, 0.086, 0.12, 0.016, segs=8)
    return m


def demonbane():
    m = weapon("Demonbane", "Demonbane", "Epic", 18)
    spine = pad([(0.4, 0.13), (4.4, 0.115), (5.22, 0.035)])
    st = [(0.46, 0.26), (0.6, 0.27), (0.62, 0.42), (0.95, 0.25), (1.1, 0.26), (1.12, 0.37), (1.42, 0.24),
          (3.6, 0.22), (4.4, 0.16), (4.9, 0.08), (5.22, 0.0)]
    m.part("Blade", (34, 28, 40), "Metal", sharp=30).blade(st, 0.13, edge=0.38, spine=spine)
    inlay(m.part("Inlay", (160, 24, 38), "Metal", sharp=30),
          [(0.5, 0.075), (0.75, 0.05), (1.5, 0.05), (3.5, 0.05), (4.1, 0.0)], spine, edge=0.3)
    edge_glow(m.part("RedEdge", (255, 40, 52), "Neon"), st, e=0.035, thickness=0.035)

    black = m.part("Guard", (44, 32, 48), "Metal", sharp=30)
    disc_y(black, [(0.0, 0.0), (0.15, 0.0), (0.19, 0.2), (0.19, 0.8), (0.15, 1.0), (0.0, 1.0)], 0.38, 0.12, segs=14)
    bar(black, [(-0.3, 0, 0.36), (0, 0, 0.36), (0.3, 0, 0.36)], [0.1, 0.12, 0.1], aspect=1.0)
    for s in (1, -1):  # brows over the eye
        black.box((0.17, 0.05, 0.045), (s * 0.075, 0.12, 0.48), r=(0, s * 22, 0), bevel=0.012)
        black.box((0.17, 0.05, 0.045), (s * 0.075, -0.12, 0.48), r=(0, s * 22, 0), bevel=0.012)
    ferrule(black, 0.2, 0.11, h=0.08)
    ferrule(black, -1.14, 0.11, h=0.07)
    pommel(black, [(0.0, 0.0), (0.06, 0.0), (0.11, 0.05), (0.13, 0.12), (0.1, 0.19), (0.07, 0.21), (0.0, 0.22)],
           -1.38, segs=8)

    horns = m.part("Horns", (78, 26, 34), "SmoothPlastic", sharp=40)
    for s in (1, -1):
        pts, radii = [], []
        steps = 16
        base, d = V(s * 0.2, 0, 0.42), V(s * 1, 0, 0.12).normalized()
        for i in range(steps + 1):
            t = i / steps
            pts.append(base + d * 0.95 * t + V(-s * 0.08, 0, 0.62) * t * t)
            rr = 0.12 * (1 - t) ** 0.85
            radii.append(rr * (1 + 0.14 * abs(math.sin(t * 5.5 * math.pi))))
        radii[-1] = 0.0
        horns.tube(pts, radii, segments=8)
        horns.horn((s * 0.12, 0, 0.22), (s, 0, -0.9), 0.22, 0.05, curve=(0, 0, -0.02), segments=8, steps=3)
    for k in range(4):  # pommel spikes
        a = TAU * k / 4 + TAU / 8
        horns.horn((math.cos(a) * 0.1, math.sin(a) * 0.1, -1.27), (math.cos(a), math.sin(a), -0.5), 0.14, 0.04,
                   segments=6, steps=2)
    horns.horn((0, 0, -1.36), (0, 0, -1), 0.16, 0.05, segments=8, steps=2)

    eye = m.part("Eye", (255, 48, 40), "Neon", glow=GLOW_MED)
    for s in (1, -1):
        eye.ball((0.085, 0.035, 0.06), (0, s * 0.12, 0.38), segments=10, rings=6)
    gem_pair(eye, 0.045, -1.26, 0.1, height=0.6)
    pupil = m.part("Pupil", "Black", "SmoothPlastic")
    for s in (1, -1):
        pupil.box((0.022, 0.02, 0.1), (0, s * 0.148, 0.38), bevel=0.006)

    wrap(m.part("Grip", (128, 22, 34), "Leather"), -1.12, 0.18, 0.086, 0.12, 0.016)
    return m


def worldsplitter():
    m = weapon("Worldsplitter", "Worldsplitter", "Legendary", 28)
    obsidian = (40, 34, 52)
    prongs = m.part("Obsidian", obsidian, "Metal", sharp=30, reflectance=0.08)
    gold = m.part("Gold", "Gold", "Metal", sharp=30, reflectance=0.05)
    rift = m.part("Rift", (176, 110, 255), "Neon")

    n = 16
    st, edge, back = [], [], []
    for i in range(n + 1):
        t = i / n
        z = 0.8 + t * 5.15
        xo = 0.3 + 0.16 * math.sin(math.pi * min(t / 0.9, 1.0) * 0.85) - 0.22 * t ** 3
        left = 0.13 * (1 - t ** 3)
        right = 0.27 * (1 - t ** 2.2)
        st.append((z, left, right, xo))
        edge.append((z, max(left - 0.06, 0.0), right + 0.04, xo))
        if 0.02 <= t <= 0.93:
            back.append((xo - left + 0.005, z))
    st[-1] = (st[-1][0], 0.0, 0.0, st[-1][3])
    edge[-1] = (st[-1][0] + 0.06, 0.0, 0.0, st[-1][3])
    pv = prongs.blade(st, 0.2, edge=0.35, single_edge=True, spine=pad([(0.7, 0.2), (4.6, 0.18), (6.0, 0.06)]))
    prongs.mirror(pv)
    ev = gold.blade(edge, 0.06, edge=0.45, single_edge=True)
    gold.mirror(ev)
    radii = [0.03] * len(back)
    radii[-1] = 0.0
    bv = rift.tube([(x, 0, z) for x, z in back], radii, profile=ellipse(2.4, 8), up=(0, 1, 0))
    rift.mirror(bv)
    for s in (1, -1):  # runes on the prongs' flats
        runes(rift, [1.35, 1.7, 2.05], 0.085, x=s * 0.4, cell=(0.08, 0.15), stroke=0.018, first=2 if s > 0 else 5)

    # The socket the prongs grow from, an obsidian inset framed in gold, and the spiked guard.
    socket = [(-0.5, 0.42), (0.5, 0.42), (0.64, 0.62), (0.54, 0.98), (0.18, 0.86), (0.0, 0.8), (-0.18, 0.86),
              (-0.54, 0.98), (-0.64, 0.62)]
    gold.plate(socket, 0.3, bevel=0.02)
    prongs.plate(offset_outline(socket, -0.07), 0.34, bevel=0.01)
    guard = [(-0.95, 0.42), (-0.6, 0.38), (-0.3, 0.46), (0.3, 0.46), (0.6, 0.38), (0.95, 0.42), (0.72, 0.24),
             (0.36, 0.22), (0.14, 0.12), (-0.14, 0.12), (-0.36, 0.22), (-0.72, 0.24)]
    gold.plate(guard, 0.26, bevel=0.02)
    for s in (1, -1):
        prongs.horn((s * 0.86, 0, 0.36), (s, 0, -0.4), 0.38, 0.075, curve=(0, 0, -0.06), segments=8, steps=4)
        prongs.horn((s * 0.4, 0, 0.24), (s * 0.4, 0, -1), 0.26, 0.06, curve=(s * 0.04, 0, 0), segments=8, steps=3)
    gem_pair(rift, 0.08, 0.66, 0.17, height=0.6)

    # Grip, pommel.
    ferrule(gold, 0.18, 0.11, h=0.08)
    ferrule(gold, -0.45, 0.118, h=0.05)
    ferrule(gold, -1.12, 0.11, h=0.08)
    pommel(gold, [(0.0, 0.0), (0.07, 0.0), (0.13, 0.06), (0.15, 0.14), (0.12, 0.22), (0.08, 0.25), (0.0, 0.26)],
           -1.42, segs=8)
    prongs.horn((0, 0, -1.4), (0, 0, -1), 0.2, 0.06, segments=8, steps=2)
    gem_pair(rift, 0.05, -1.28, 0.14, height=0.6)
    wrap(m.part("Grip", "Black", "Leather"), -1.1, 0.14, 0.09, 0.12, 0.016)

    # The floating core between the prongs, with an orbit ring and two shards.
    core = m.part("Core", (196, 140, 255), "Neon", glow=GLOW_BIG)
    core.ico(0.22, (0, 0, 2.95), r=(20, 30, 0), subdivisions=1)
    core.gem(0.055, (0, 0, 3.42), facets=6, height=2.0)
    core.gem(0.05, (0, 0, 2.47), facets=6, height=2.0)
    halo = m.part("Halo", "Gold", "Metal")
    halo.torus(0.3, 0.026, (0, 0, 2.95), r=(25, 90, 0), segments=20, sides=6)
    return m


BUILDERS = [
    ("TrainingSword", training_sword),
    ("IronSword", iron_sword),
    ("SteelSword", steel_sword),
    ("WolfFangSword", wolf_fang_sword),
    ("KnightBlade", knight_blade),
    ("MoonsteelSword", moonsteel_sword),
    ("Runeblade", runeblade),
    ("Emberbrand", emberbrand),
    ("Dawnbringer", dawnbringer),
    ("OakGreatsword", oak_greatsword),
    ("IronGreatsword", iron_greatsword),
    ("SteelClaymore", steel_claymore),
    ("TuskCleaver", tusk_cleaver),
    ("TrollCleaver", troll_cleaver),
    ("GolemheartGreatsword", golemheart_greatsword),
    ("StormcallerGreatsword", stormcaller_greatsword),
    ("Demonbane", demonbane),
    ("Worldsplitter", worldsplitter),
]

models = [fix_ngons(build()) for name, build in BUILDERS if G.wanted(name)]
G.save_batch("WeaponsA", models, "Weapons")
