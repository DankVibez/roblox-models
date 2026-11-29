"""Armor, fitted to R15 body parts.

Every armor model is one item on one body part, named <ItemId>_<BodyPart> (IronHelm_Head,
IronChestplate_LeftUpperArm...). It's modelled around that body part at the standard R15 size, in the
part's own frame: origin at the part's centre, +X the character's right, +Y the front, +Z up.
In the game each piece is stretched per axis to the real body part's size (Art.attach), so the same
armor fits small, default and tall avatars. Left limbs are mirrored copies of the right.

R15 body parts are (rounded) boxes, so shells are rounded boxes too (superellipse rings with a high
exponent): a round shell would let the box's corners poke through.
"""

import math

from lowpoly import Piece

TAU = math.tau

# standard R15 body part sizes, Blender axes (width X, depth Y, height Z)
SIZE = {
    "Head": (1.159, 1.161, 1.182),
    "UpperTorso": (1.943, 1.004, 1.698),
    "LowerTorso": (1.991, 1.004, 0.401),
    "UpperArm": (1.001, 1.002, 1.242),
    "LowerArm": (1.001, 1.002, 1.118),
    "UpperLeg": (0.993, 0.973, 1.363),
    "LowerLeg": (0.993, 0.973, 1.301),
    "Foot": (1.009, 1.001, 0.312),
}

LIMB_N = 6.0  # limb shells: rounded boxes that still cover a box's corners
TORSO_N = 9.0

# palettes
STEEL = (128, 131, 138)
STEEL_DARK = (62, 64, 70)
BRASS = (206, 166, 84)
STRAP = (92, 62, 40)
LEATHER = (138, 92, 56)
LEATHER_DARK = (88, 58, 36)
LEATHER_PANTS = (104, 74, 50)
THREAD = (220, 194, 146)
IRON = (120, 122, 130)


# ------------------------------------------------------------------------------- shape helpers


def se(c, n):
    return math.copysign(abs(c) ** (2 / n), c)


def pt(deg, hw, hd, n, cx=0.0, cy=0.0):
    """The (x, y) point on a superellipse ring at an angle (90 = front)."""
    a = math.radians(deg)
    return (cx + hw * se(math.cos(a), n), cy + hd * se(math.sin(a), n))


def ring(z, hw, hd_front, hd_back=None, n=4.0, seg=28, cx=0.0, cy=0.0, ridge=0.0):
    """A horizontal superellipse ring (n=2 ellipse, bigger n = squarer). The front (+Y) and back
    can have different depths, and `ridge` raises a vertical crease down the front centre."""
    hd_back = hd_front if hd_back is None else hd_back
    pts = []
    for k in range(seg):
        a = k / seg * TAU
        c, s = math.cos(a), math.sin(a)
        x = hw * se(c, n)
        y = (hd_front if s > 0 else hd_back) * se(s, n)
        if ridge and s > 0:
            y += ridge * max(0.0, 1 - abs(x) / (hw * 0.28))
        pts.append((cx + x, cy + y, z))
    return pts


def ring_y(y, hw, zc, hh, n=5.0, seg=20, flat_bottom=None):
    """A ring standing across the Y axis (for feet), optionally with its bottom flattened."""
    pts = []
    for k in range(seg):
        a = k / seg * TAU
        x = hw * se(math.cos(a), n)
        z = zc + hh * se(math.sin(a), n)
        if flat_bottom is not None:
            z = max(z, flat_bottom)
        pts.append((x, y, z))
    return pts


def arc_band(z, rx, ry, thick, a0, a1, steps=14, cx=0.0, cy=0.0, n=2.0):
    """A C-shaped cross-section (part of a ring, `thick` deep), for plates that wrap only part of
    the way around (helmet skirts, ear flaps, knee patches). Angles in degrees, 90 = front."""
    angles = [a0 + (a1 - a0) * i / steps for i in range(steps + 1)]
    outer = [(*pt(a, rx, ry, n, cx, cy), z) for a in angles]
    inner = [(*pt(a, rx - thick, ry - thick, n, cx, cy), z) for a in reversed(angles)]
    return outer + inner


def band(piece, z0, z1, hw, hd, n=LIMB_N, cy=0.0, cx=0.0, flare=0.0):
    """A closed strap / trim ring around a limb or torso."""
    piece.loft([ring(z0, hw + flare, hd + flare, n=n, cx=cx, cy=cy), ring(z1, hw, hd, n=n, cx=cx, cy=cy)])


def dome(piece, cx, cy, z0, rx, ry, rz, rings=5, seg=24, n=2.2):
    """An upper half-dome standing on z0."""
    rs = []
    for i in range(rings):
        t = i / rings
        k = math.cos(t * math.pi / 2)
        rs.append(ring(z0 + rz * math.sin(t * math.pi / 2), rx * k, ry * k, n=n, seg=seg, cx=cx, cy=cy))
    piece.loft(rs, tip=(cx, cy, z0 + rz))


def rivets(piece, points, r=0.04):
    for p in points:
        piece.ball(r, at=p, subdiv=1)


def buckle(piece, at, w=0.2, h=0.16, t=0.04, facing="y"):
    """A square buckle frame with a prong, lying on a surface facing +Y (or +X)."""
    x, y, z = at
    if facing == "y":
        piece.box((w, t, t), at=(x, y, z + h / 2))
        piece.box((w, t, t), at=(x, y, z - h / 2))
        piece.box((t, t, h), at=(x - w / 2, y, z))
        piece.box((t, t, h), at=(x + w / 2, y, z))
        piece.box((w * 0.55, t * 0.8, t * 0.6), at=(x + w * 0.1, y + t * 0.3, z))
    else:
        piece.box((t, w, t), at=(x, y, z + h / 2))
        piece.box((t, w, t), at=(x, y, z - h / 2))
        piece.box((t, t, h), at=(x, y - w / 2, z))
        piece.box((t, t, h), at=(x, y + w / 2, z))
        piece.box((t * 0.8, w * 0.55, t * 0.6), at=(x + t * 0.3, y + w * 0.1, z))


def on_dome(rx, ry, rz, z0, u, v):
    """A point on an ellipsoid dome: u across (x), v front-back (y), both -1..1."""
    x, y = rx * u, ry * v
    k = max(0.0, 1 - (x / rx) ** 2 - (y / ry) ** 2)
    return (x, y, z0 + rz * math.sqrt(k))


# ------------------------------------------------------------------------------- iron set


def iron_helm():
    steel = Piece("Steel", "Metal", STEEL, collide="None")
    trim = Piece("Trim", "Metal", STEEL_DARK, collide="None")
    brass = Piece("Rivets", "Metal", BRASS, collide="None")
    z0 = 0.3
    # skull cap
    dome(steel, 0, -0.02, z0, 0.73, 0.74, 0.5, rings=6, seg=28, n=2.6)
    steel.loft([ring(z0 - 0.02, 0.73, 0.74, cy=-0.02, n=2.6, seg=28), ring(z0 + 0.01, 0.73, 0.74, cy=-0.02, n=2.6, seg=28)])
    # back and cheek plates: everything but the face, flaring out a little at the bottom
    steel.loft([arc_band(z0 + 0.04, 0.72, 0.73, 0.07, 128, 412, steps=20, cy=-0.02, n=2.6),
                arc_band(-0.18, 0.74, 0.74, 0.07, 128, 412, steps=20, cy=-0.02, n=2.6),
                arc_band(-0.36, 0.8, 0.8, 0.07, 128, 412, steps=20, cy=-0.04, n=2.6)])
    # brow band and bottom rim
    trim.loft([ring(z0 - 0.06, 0.76, 0.77, cy=-0.02, n=2.6, seg=28), ring(z0 + 0.08, 0.76, 0.77, cy=-0.02, n=2.6, seg=28)])
    trim.loft([arc_band(-0.33, 0.82, 0.82, 0.1, 128, 412, steps=20, cy=-0.04, n=2.6), arc_band(-0.41, 0.83, 0.83, 0.1, 128, 412, steps=20, cy=-0.04, n=2.6)])
    # nasal guard
    trim.loft([[(-0.07, 0.74, z0 + 0.04), (0.07, 0.74, z0 + 0.04), (0.07, 0.81, z0 + 0.04), (-0.07, 0.81, z0 + 0.04)],
               [(-0.045, 0.72, -0.06), (0.045, 0.72, -0.06), (0.045, 0.79, -0.06), (-0.045, 0.79, -0.06)]],
              tip=(0, 0.73, -0.12))
    # crest over the top, front to back
    path = [on_dome(0.73, 0.74, 0.5, z0, 0, v) for v in (0.92, 0.6, 0.2, -0.2, -0.6, -0.92)]
    path = [(x, y - 0.02, z + 0.03) for x, y, z in path]
    trim.tube(path, [0.045, 0.06, 0.065, 0.065, 0.06, 0.045], sides=6)
    # rivets around the brow band
    pts = [(*pt(128 + (412 - 128) * k / 13, 0.775, 0.785, 2.6, cy=-0.02), z0 + 0.01) for k in range(14)]
    rivets(brass, pts, 0.035)
    steel.bevel(width=0.012, angle=40)
    return [steel, trim, brass]


def iron_chestplate_torso():
    steel = Piece("Steel", "Metal", STEEL, collide="None")
    trim = Piece("Trim", "Metal", STEEL_DARK, collide="None")
    straps = Piece("Straps", "Leather", STRAP, collide="None")
    brass = Piece("Rivets", "Metal", BRASS, collide="None")
    n = TORSO_N
    # breastplate: swells at the chest, covers the shoulders and rolls in to a collar
    steel.loft([
        ring(-0.62, 1.06, 0.6, 0.57, n=n, ridge=0.03),
        ring(-0.2, 1.07, 0.63, 0.57, n=n, ridge=0.05),
        ring(0.25, 1.09, 0.67, 0.58, n=n, ridge=0.06),
        ring(0.6, 1.08, 0.63, 0.58, n=n, ridge=0.04),
        ring(0.87, 1.07, 0.61, 0.58, n=n),
        ring(0.93, 1.02, 0.58, 0.56, n=7.0),
        ring(1.0, 0.76, 0.5, 0.48, n=4.0),
    ])
    # two overlapping waist lames below it
    steel.loft([ring(-0.9, 1.1, 0.63, 0.6, n=n), ring(-0.76, 1.08, 0.62, 0.59, n=n)])
    steel.loft([ring(-0.76, 1.09, 0.64, 0.61, n=n), ring(-0.6, 1.07, 0.63, 0.6, n=n)])
    # trim: gorget collar, lame edges, armhole rolls
    trim.loft([ring(0.95, 0.68, 0.52, 0.5, n=3.0), ring(1.08, 0.62, 0.47, 0.45, n=3.0)])
    band(trim, -0.92, -0.86, 1.11, 0.65, n=n)
    band(trim, -0.66, -0.6, 1.1, 0.66, n=n)
    for side in (-1, 1):
        trim.tube([(side * 1.04, -0.45, 0.6), (side * 1.1, -0.1, 0.76), (side * 1.1, 0.25, 0.76), (side * 1.04, 0.55, 0.6)], [0.06, 0.07, 0.07, 0.06], sides=6)
    # side straps with buckles holding front and back together
    for side in (-1, 1):
        for z in (-0.25, 0.25):
            straps.box((0.06, 0.34, 0.12), at=(side * 1.1, 0, z))
            buckle(brass, (side * 1.13, 0.0, z), w=0.16, h=0.12, t=0.03, facing="x")
    # rivets along the waist lames and around the collar
    pts = [(*pt(a, 1.1, 0.645, n), -0.68) for a in (25, 55, 90, 125, 155)]
    pts += [(*pt(a, 1.12, 0.655, n), -0.83) for a in (25, 55, 90, 125, 155)]
    pts += [(*pt(a, 0.66, 0.5, 3.0), 1.01) for a in (30, 60, 90, 120, 150)]
    rivets(brass, pts, 0.04)
    steel.bevel(width=0.012, angle=40)
    return [steel, trim, straps, brass]


def iron_pauldron():
    """Right upper arm: a domed pauldron with two lames over the shoulder, and a rerebrace below."""
    steel = Piece("Steel", "Metal", STEEL, collide="None")
    trim = Piece("Trim", "Metal", STEEL_DARK, collide="None")
    straps = Piece("Straps", "Leather", STRAP, collide="None")
    brass = Piece("Rivets", "Metal", BRASS, collide="None")
    cx = 0.06
    dome(steel, cx, 0, 0.42, 0.78, 0.74, 0.46, rings=5, seg=24, n=3.4)
    steel.loft([ring(0.3, 0.78, 0.74, n=3.4, seg=24, cx=cx), ring(0.43, 0.78, 0.74, n=3.4, seg=24, cx=cx)])
    trim.loft([ring(0.27, 0.81, 0.77, n=3.4, seg=24, cx=cx), ring(0.33, 0.81, 0.77, n=3.4, seg=24, cx=cx)])
    # lames: each a bit narrower, overlapping like scales
    for z0, z1, rx, ry in ((0.12, 0.28, 0.7, 0.66), (-0.04, 0.12, 0.66, 0.64)):
        steel.loft([ring(z0, rx, ry, n=3.4, seg=24, cx=cx * 0.6), ring(z1, rx + 0.02, ry + 0.02, n=3.4, seg=24, cx=cx * 0.6)])
        trim.loft([ring(z0 - 0.02, rx + 0.03, ry + 0.03, n=3.4, seg=24, cx=cx * 0.6), ring(z0 + 0.03, rx + 0.03, ry + 0.03, n=3.4, seg=24, cx=cx * 0.6)])
    # a raised ridge across the dome
    path = [(cx + 0.74 * u, 0, 0.42 + 0.46 * math.sqrt(max(0, 1 - u * u)) + 0.03) for u in (-0.8, -0.4, 0, 0.4, 0.85)]
    trim.tube(path, [0.035, 0.045, 0.05, 0.045, 0.035], sides=6)
    rivets(brass, [(*pt(a, 0.83, 0.79, 3.4, cx), 0.31) for a in (-60, -20, 20, 60, 100, 140)], 0.035)
    # rerebrace: a plate tube down the rest of the upper arm, with a strap
    steel.loft([ring(-0.62, 0.585, 0.585, n=LIMB_N, seg=24), ring(-0.04, 0.59, 0.59, n=LIMB_N, seg=24)])
    band(trim, -0.64, -0.57, 0.61, 0.61)
    band(straps, -0.36, -0.28, 0.605, 0.605)
    steel.bevel(width=0.01, angle=40)
    return [steel, trim, straps, brass]


def iron_vambrace():
    """Right lower arm: a steel bracer with a raised outer plate and leather straps."""
    steel = Piece("Steel", "Metal", STEEL, collide="None")
    trim = Piece("Trim", "Metal", STEEL_DARK, collide="None")
    straps = Piece("Straps", "Leather", STRAP, collide="None")
    brass = Piece("Rivets", "Metal", BRASS, collide="None")
    steel.loft([ring(-0.5, 0.6, 0.6, n=LIMB_N, seg=24), ring(-0.1, 0.585, 0.585, n=LIMB_N, seg=24), ring(0.44, 0.59, 0.59, n=LIMB_N, seg=24)])
    band(trim, -0.54, -0.46, 0.62, 0.62)
    band(trim, 0.4, 0.48, 0.61, 0.61)
    # outer plate (towards +X, the outside of the right arm)
    steel.loft([arc_band(-0.4, 0.64, 0.62, 0.05, -45, 45, steps=8, n=LIMB_N), arc_band(0.36, 0.64, 0.62, 0.05, -45, 45, steps=8, n=LIMB_N)])
    for z in (-0.22, 0.14):
        band(straps, z - 0.05, z + 0.05, 0.615, 0.615)
        buckle(brass, (0.0, 0.63, z), w=0.14, h=0.1, t=0.03)
    rivets(brass, [(0.66, y, z) for y in (-0.3, 0.3) for z in (-0.32, 0.26)], 0.032)
    return [steel, trim, straps, brass]


def iron_belt():
    """Lower torso (greaves set): a leather war belt with a steel buckle plate and side plates."""
    straps = Piece("Belt", "Leather", STRAP, collide="None")
    steel = Piece("Steel", "Metal", STEEL, collide="None")
    brass = Piece("Rivets", "Metal", BRASS, collide="None")
    band(straps, -0.21, 0.21, 1.08, 0.6, n=10.0)
    steel.box((0.42, 0.06, 0.32), at=(0, 0.62, 0))
    steel.box((0.3, 0.07, 0.2), at=(0, 0.65, 0))
    for a0, a1 in ((-25, 25), (155, 205)):
        steel.loft([arc_band(-0.17, 1.12, 0.64, 0.04, a0, a1, steps=6, n=10.0), arc_band(0.17, 1.12, 0.64, 0.04, a0, a1, steps=6, n=10.0)])
    rivets(brass, [(sx * 0.17, 0.66, sz * 0.12) for sx in (-1, 1) for sz in (-1, 1)] + [(s * 1.14, 0, 0) for s in (-1, 1)], 0.035)
    return [straps, steel, brass]


def iron_cuisse():
    """Right upper leg: a thigh plate with a knee cop at the bottom."""
    steel = Piece("Steel", "Metal", STEEL, collide="None")
    trim = Piece("Trim", "Metal", STEEL_DARK, collide="None")
    straps = Piece("Straps", "Leather", STRAP, collide="None")
    brass = Piece("Rivets", "Metal", BRASS, collide="None")
    steel.loft([
        ring(-0.52, 0.58, 0.58, 0.57, n=LIMB_N, seg=24, ridge=0.03),
        ring(0.1, 0.585, 0.6, 0.57, n=LIMB_N, seg=24, ridge=0.04),
        ring(0.64, 0.59, 0.59, 0.58, n=LIMB_N, seg=24),
    ])
    band(trim, 0.58, 0.66, 0.61, 0.61)
    band(trim, -0.56, -0.48, 0.6, 0.6)
    # raised ridges across the front
    for z in (0.28, -0.08):
        trim.loft([arc_band(z - 0.03, 0.615, 0.625, 0.05, 25, 155, steps=10, n=LIMB_N), arc_band(z + 0.03, 0.615, 0.625, 0.05, 25, 155, steps=10, n=LIMB_N)])
    # knee cop: a dome on the front of the knee with a little fan on the outside
    steel.ball(0.3, at=(0, 0.56, -0.62), squash=(1.05, 0.7, 1.0), subdiv=2)
    steel.ball(0.2, at=(0.32, 0.46, -0.62), squash=(0.45, 1.0, 1.15), subdiv=2)
    trim.ball(0.1, at=(0, 0.76, -0.62), squash=(1, 0.6, 1), subdiv=1)
    band(straps, -0.38, -0.3, 0.615, 0.605)
    rivets(brass, [(sx * 0.6, 0.0, z) for sx in (-1, 1) for z in (0.4, 0.0, -0.32)], 0.035)
    steel.bevel(width=0.01, angle=40)
    return [steel, trim, straps, brass]


def iron_greave():
    """Right lower leg: a full greave with a shin ridge and a flared top."""
    steel = Piece("Steel", "Metal", STEEL, collide="None")
    trim = Piece("Trim", "Metal", STEEL_DARK, collide="None")
    brass = Piece("Rivets", "Metal", BRASS, collide="None")
    steel.loft([
        ring(-0.66, 0.58, 0.58, 0.57, n=LIMB_N, seg=24),
        ring(-0.2, 0.575, 0.6, 0.57, n=LIMB_N, seg=24, ridge=0.05),
        ring(0.3, 0.58, 0.62, 0.58, n=LIMB_N, seg=24, ridge=0.05),
        ring(0.58, 0.62, 0.62, 0.6, n=LIMB_N, seg=24),
    ])
    band(trim, 0.52, 0.62, 0.645, 0.645)
    band(trim, -0.66, -0.58, 0.6, 0.6)
    rivets(brass, [(sx * 0.6, 0.15, z) for sx in (-1, 1) for z in (0.38, -0.1, -0.5)], 0.034)
    steel.bevel(width=0.01, angle=40)
    return [steel, trim, brass]


def iron_sabaton():
    """Right foot: overlapping toe plates and a dark sole."""
    steel = Piece("Steel", "Metal", STEEL, collide="None")
    trim = Piece("Trim", "Metal", STEEL_DARK, collide="None")
    sole = Piece("Sole", "Leather", (54, 40, 30), collide="None")
    bottom = -0.19
    steel.loft([
        ring_y(-0.55, 0.58, 0.06, 0.3, flat_bottom=bottom),
        ring_y(-0.1, 0.59, 0.06, 0.32, flat_bottom=bottom),
        ring_y(0.25, 0.56, 0.02, 0.24, flat_bottom=bottom),
        ring_y(0.52, 0.44, -0.02, 0.17, flat_bottom=bottom),
    ], tip=(0, 0.7, -0.08))
    # lames over the top of the foot
    for y in (0.05, 0.24, 0.42):
        h = 0.28 - (y - 0.05) * 0.55
        trim.loft([ring_y(y - 0.03, 0.62 - y * 0.25, 0.04, h, flat_bottom=-0.05), ring_y(y + 0.03, 0.62 - y * 0.25, 0.04, h, flat_bottom=-0.05)])
    sole.loft([ring_y(-0.6, 0.6, -0.2, 0.04, n=6), ring_y(0.6, 0.46, -0.2, 0.04, n=6)])
    steel.bevel(width=0.01, angle=40)
    return [steel, trim, sole]


# ------------------------------------------------------------------------------- leather set


def leather_cap():
    main = Piece("Leather", "Leather", LEATHER, collide="None")
    dark = Piece("Band", "Leather", LEATHER_DARK, collide="None")
    thread = Piece("Stitching", "Fabric", THREAD, collide="None")
    iron = Piece("Button", "Metal", IRON, collide="None")
    z0 = 0.3
    dome(main, 0, -0.03, z0, 0.71, 0.72, 0.42, rings=6, seg=28, n=2.6)
    main.loft([ring(z0 - 0.02, 0.71, 0.72, cy=-0.03, n=2.6, seg=28), ring(z0 + 0.01, 0.71, 0.72, cy=-0.03, n=2.6, seg=28)])
    # back of the cap comes down over the neck
    main.loft([arc_band(z0 + 0.02, 0.7, 0.71, 0.06, 160, 380, steps=16, cy=-0.03, n=2.6), arc_band(-0.22, 0.72, 0.72, 0.06, 160, 380, steps=16, cy=-0.04, n=2.6)])
    # turned-up headband
    dark.loft([ring(z0 - 0.08, 0.75, 0.76, cy=-0.03, n=2.6, seg=28), ring(z0 + 0.1, 0.74, 0.75, cy=-0.03, n=2.6, seg=28)])
    # ear flaps
    for a0, a1 in ((-28, 28), (152, 208)):
        main.loft([arc_band(z0, 0.73, 0.73, 0.06, a0, a1, steps=8, cy=-0.03, n=2.6), arc_band(-0.1, 0.74, 0.74, 0.06, a0, a1, steps=8, cy=-0.03, n=2.6)])
        dark.loft([arc_band(-0.1, 0.75, 0.75, 0.07, a0 + 3, a1 - 3, steps=8, cy=-0.03, n=2.6), arc_band(-0.24, 0.7, 0.7, 0.07, a0 + 10, a1 - 10, steps=8, cy=-0.03, n=2.6)])
    # raised seams over the top, front to back and side to side
    for path in ([on_dome(0.71, 0.72, 0.42, z0, 0, v) for v in (0.95, 0.5, 0, -0.5, -0.95)],
                 [on_dome(0.71, 0.72, 0.42, z0, u, 0) for u in (-0.95, -0.5, 0, 0.5, 0.95)]):
        path = [(x, y - 0.03, z + 0.015) for x, y, z in path]
        thread.tube(path, [0.022] * len(path), sides=5)
    iron.ball(0.07, at=(0, -0.03, z0 + 0.44), squash=(1, 1, 0.6), subdiv=1)
    return [main, dark, thread, iron]


def leather_tunic_torso():
    main = Piece("Leather", "Leather", LEATHER, collide="None")
    dark = Piece("Trim", "Leather", LEATHER_DARK, collide="None")
    thread = Piece("Laces", "Fabric", THREAD, collide="None")
    n = TORSO_N
    main.loft([
        ring(-0.86, 1.06, 0.6, 0.57, n=n),
        ring(-0.2, 1.06, 0.61, 0.57, n=n),
        ring(0.35, 1.08, 0.63, 0.58, n=n),
        ring(0.87, 1.07, 0.61, 0.58, n=n),
        ring(0.93, 1.02, 0.58, 0.56, n=7.0),
        ring(1.0, 0.76, 0.5, 0.48, n=4.0),
    ])
    # hem and collar
    band(dark, -0.92, -0.78, 1.1, 0.64, n=n)
    dark.loft([ring(0.95, 0.68, 0.52, 0.5, n=3.0), ring(1.07, 0.62, 0.47, 0.45, n=3.0)])
    # V-neck opening with criss-cross lacing
    dark.loft([[(-0.36, 0.6, 0.92), (0.36, 0.6, 0.92), (0.36, 0.67, 0.92), (-0.36, 0.67, 0.92)],
               [(-0.04, 0.63, 0.3), (0.04, 0.63, 0.3), (0.04, 0.68, 0.3), (-0.04, 0.68, 0.3)]])
    for i in range(4):
        z = 0.84 - i * 0.14
        w = 0.3 - i * 0.07
        thread.tube([(-w, 0.69, z), (w, 0.69, z - 0.12)], [0.018, 0.018], sides=4)
        thread.tube([(w, 0.69, z), (-w, 0.69, z - 0.12)], [0.018, 0.018], sides=4)
    # side seams and shoulder seams
    for side in (-1, 1):
        thread.tube([(side * 1.07, 0, -0.78), (side * 1.08, 0, 0.0), (side * 1.07, 0, 0.8)], [0.018] * 3, sides=4)
        thread.tube([(side * 0.72, -0.1, 0.97), (side * 0.96, -0.05, 0.9), (side * 1.07, 0, 0.8)], [0.018] * 3, sides=4)
    return [main, dark, thread]


def leather_shoulder():
    """Right upper arm: a leather shoulder pad over a sleeve."""
    main = Piece("Leather", "Leather", LEATHER, collide="None")
    dark = Piece("Trim", "Leather", LEATHER_DARK, collide="None")
    iron = Piece("Rivets", "Metal", IRON, collide="None")
    thread = Piece("Stitching", "Fabric", THREAD, collide="None")
    cx = 0.04
    dome(main, cx, 0, 0.42, 0.74, 0.72, 0.44, rings=5, seg=24, n=3.4)
    main.loft([ring(0.14, 0.74, 0.72, n=3.4, seg=24, cx=cx), ring(0.43, 0.74, 0.72, n=3.4, seg=24, cx=cx)])
    dark.loft([ring(0.1, 0.77, 0.75, n=3.4, seg=24, cx=cx), ring(0.17, 0.77, 0.75, n=3.4, seg=24, cx=cx)])
    rivets(iron, [(*pt(a, 0.77, 0.75, 3.4, cx), 0.27) for a in (-50, 0, 50, 90, 130)], 0.035)
    # sleeve down the upper arm, with a cuff
    main.loft([ring(-0.62, 0.585, 0.585, n=LIMB_N, seg=24), ring(0.12, 0.59, 0.59, n=LIMB_N, seg=24)])
    band(dark, -0.64, -0.52, 0.61, 0.61)
    thread.tube([(0.6, 0, -0.5), (0.605, 0, -0.1), (0.605, 0, 0.12)], [0.017] * 3, sides=4)
    return [main, dark, iron, thread]


def leather_bracer():
    main = Piece("Leather", "Leather", LEATHER, collide="None")
    dark = Piece("Straps", "Leather", LEATHER_DARK, collide="None")
    iron = Piece("Buckles", "Metal", IRON, collide="None")
    thread = Piece("Laces", "Fabric", THREAD, collide="None")
    main.loft([ring(-0.48, 0.6, 0.6, n=LIMB_N, seg=24), ring(0.0, 0.585, 0.585, n=LIMB_N, seg=24), ring(0.42, 0.595, 0.595, n=LIMB_N, seg=24)])
    for z in (-0.3, 0.18):
        band(dark, z - 0.06, z + 0.06, 0.62, 0.62)
        buckle(iron, (0.635, 0.0, z), w=0.14, h=0.1, t=0.03, facing="x")
    # laced seam on the inside of the arm
    for i in range(5):
        z = -0.36 + i * 0.16
        thread.tube([(-0.605, -0.08, z), (-0.605, 0.08, z + 0.08)], [0.016, 0.016], sides=4)
    return [main, dark, iron, thread]


def leather_belt():
    dark = Piece("Belt", "Leather", LEATHER_DARK, collide="None")
    main = Piece("Pouch", "Leather", LEATHER, collide="None")
    iron = Piece("Buckle", "Metal", BRASS, collide="None")
    band(dark, -0.17, 0.17, 1.08, 0.6, n=10.0)
    buckle(iron, (0, 0.62, 0), w=0.28, h=0.24, t=0.05)
    # pouch on the right hip with a flap
    main.box((0.4, 0.22, 0.36), at=(0.72, 0.64, -0.1))
    dark.box((0.42, 0.24, 0.14), at=(0.72, 0.66, 0.06))
    iron.ball(0.035, at=(0.72, 0.78, 0.0), subdiv=1)
    return [dark, main, iron]


def leather_thigh():
    main = Piece("Leather", "Leather", LEATHER_PANTS, collide="None")
    dark = Piece("Patch", "Leather", LEATHER_DARK, collide="None")
    thread = Piece("Stitching", "Fabric", THREAD, collide="None")
    main.loft([ring(-0.66, 0.585, 0.575, n=LIMB_N, seg=24), ring(0.0, 0.59, 0.58, n=LIMB_N, seg=24), ring(0.66, 0.595, 0.585, n=LIMB_N, seg=24)])
    # knee patch, stitched around its edge
    dark.loft([arc_band(-0.62, 0.61, 0.6, 0.04, 50, 130, steps=8, n=LIMB_N), arc_band(-0.3, 0.61, 0.6, 0.04, 50, 130, steps=8, n=LIMB_N)])
    for z in (-0.6, -0.32):
        thread.loft([arc_band(z - 0.012, 0.625, 0.615, 0.02, 50, 130, steps=8, n=LIMB_N), arc_band(z + 0.012, 0.625, 0.615, 0.02, 50, 130, steps=8, n=LIMB_N)])
    # outer seam
    thread.tube([(0.595, 0, -0.64), (0.6, 0, 0.0), (0.6, 0, 0.64)], [0.017] * 3, sides=4)
    return [main, dark, thread]


def leather_boot_shaft():
    main = Piece("Leather", "Leather", LEATHER, collide="None")
    dark = Piece("Cuff", "Leather", LEATHER_DARK, collide="None")
    iron = Piece("Buckles", "Metal", IRON, collide="None")
    main.loft([ring(-0.66, 0.585, 0.585, n=LIMB_N, seg=24), ring(-0.1, 0.58, 0.58, n=LIMB_N, seg=24), ring(0.36, 0.6, 0.6, n=LIMB_N, seg=24)])
    # folded-over cuff
    dark.loft([ring(0.28, 0.63, 0.63, n=LIMB_N, seg=24), ring(0.42, 0.65, 0.65, n=LIMB_N, seg=24), ring(0.54, 0.69, 0.69, n=LIMB_N, seg=24)])
    for z in (-0.38, 0.0):
        band(dark, z - 0.05, z + 0.05, 0.61, 0.61)
        buckle(iron, (0.635, 0.0, z), w=0.13, h=0.09, t=0.028, facing="x")
    return [main, dark, iron]


def leather_shoe():
    main = Piece("Leather", "Leather", LEATHER, collide="None")
    dark = Piece("Toe", "Leather", LEATHER_DARK, collide="None")
    sole = Piece("Sole", "Leather", (54, 40, 30), collide="None")
    thread = Piece("Laces", "Fabric", THREAD, collide="None")
    bottom = -0.17
    main.loft([
        ring_y(-0.55, 0.58, 0.06, 0.28, flat_bottom=bottom),
        ring_y(-0.05, 0.59, 0.05, 0.3, flat_bottom=bottom),
        ring_y(0.35, 0.55, 0.0, 0.22, flat_bottom=bottom),
    ])
    dark.loft([ring_y(0.33, 0.56, 0.0, 0.23, flat_bottom=bottom), ring_y(0.56, 0.44, -0.04, 0.16, flat_bottom=bottom)], tip=(0, 0.64, -0.08))
    sole.loft([ring_y(-0.6, 0.6, -0.19, 0.035, n=6), ring_y(0.62, 0.46, -0.19, 0.035, n=6)])
    for i in range(3):
        y = -0.02 + i * 0.13
        thread.tube([(-0.2, y, 0.3 - i * 0.04), (0.2, y + 0.06, 0.3 - i * 0.04)], [0.017, 0.017], sides=4)
        thread.tube([(0.2, y, 0.3 - i * 0.04), (-0.2, y + 0.06, 0.3 - i * 0.04)], [0.017, 0.017], sides=4)
    return [main, dark, sole, thread]


# ------------------------------------------------------------------------------- registry


def _ref(kind):
    """Roblox-axis reference size (X width, Y height, Z depth) of a body part."""
    w, d, h = SIZE[kind]
    return (w, h, d)


def _fit(pieces, bone, kind):
    for p in pieces:
        p.bone = bone
        p.ref = _ref(kind)
    return pieces


def _limb(item, kind, right_fn):
    """Registers the right and (mirrored) left versions of a limb piece."""
    return {
        f"{item}_Right{kind}": lambda: _fit(right_fn(), f"Right{kind}", kind),
        f"{item}_Left{kind}": lambda: _fit([p.mirrored() for p in right_fn()], f"Left{kind}", kind),
    }


MODELS = {
    "IronHelm_Head": lambda: _fit(iron_helm(), "Head", "Head"),
    "IronChestplate_UpperTorso": lambda: _fit(iron_chestplate_torso(), "UpperTorso", "UpperTorso"),
    **_limb("IronChestplate", "UpperArm", iron_pauldron),
    **_limb("IronChestplate", "LowerArm", iron_vambrace),
    "IronGreaves_LowerTorso": lambda: _fit(iron_belt(), "LowerTorso", "LowerTorso"),
    **_limb("IronGreaves", "UpperLeg", iron_cuisse),
    **_limb("IronBoots", "LowerLeg", iron_greave),
    **_limb("IronBoots", "Foot", iron_sabaton),
    "LeatherCap_Head": lambda: _fit(leather_cap(), "Head", "Head"),
    "LeatherTunic_UpperTorso": lambda: _fit(leather_tunic_torso(), "UpperTorso", "UpperTorso"),
    **_limb("LeatherTunic", "UpperArm", leather_shoulder),
    **_limb("LeatherTunic", "LowerArm", leather_bracer),
    "LeatherPants_LowerTorso": lambda: _fit(leather_belt(), "LowerTorso", "LowerTorso"),
    **_limb("LeatherPants", "UpperLeg", leather_thigh),
    **_limb("LeatherBoots", "LowerLeg", leather_boot_shaft),
    **_limb("LeatherBoots", "Foot", leather_shoe),
}
