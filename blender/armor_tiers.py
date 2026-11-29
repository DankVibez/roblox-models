"""Slime Meadow's higher armor tiers (the game's PLAN.md §8.8), fitted to R15 like armor.py's Leather
and Iron sets and built with its shape helpers:

  Warden       (Hard)          green leather and brass, a hood and a shoulder cape
  Gelsteel     (Nightmare)     dark steel sealed in see-through green gel, with bubbles
  Royal Guard  (Abyss)         King Gloop's guard: blue enamel plate, gold trim, a tabard, a plumed barbute
  Regalia      (Transcendent)  gold and royal blue, slime-gem inlays, ermine and a velvet cape
  King Gloop's Crown           the Transcendent trophy: King Gloop's crown, sized for a player's head

Detail rises with the tier. Every model has a piece named "Accent" (studs, clasps, emblems, gem
settings) that the game recolours and lights by the item's rarity (Server/RarityLook).
"""

import math

from armor import (
    LIMB_N,
    TORSO_N,
    _fit,
    _limb,
    arc_band,
    band,
    buckle,
    dome,
    on_dome,
    pt,
    ring,
    ring_y,
    rivets,
)
from lowpoly import Piece

TAU = math.tau

# ------------------------------------------------------------------------------- shared bits


def torso_shell(piece, ridge=0.05, bottom=-0.86):
    """The body of a chest piece: swells at the chest, covers the shoulders, rolls in to the neck."""
    n = TORSO_N
    piece.loft([
        ring(bottom, 1.06, 0.6, 0.57, n=n, ridge=ridge * 0.6),
        ring(-0.2, 1.07, 0.63, 0.57, n=n, ridge=ridge),
        ring(0.25, 1.09, 0.67, 0.58, n=n, ridge=ridge * 1.2),
        ring(0.6, 1.08, 0.63, 0.58, n=n, ridge=ridge * 0.8),
        ring(0.87, 1.07, 0.61, 0.58, n=n),
        ring(0.93, 1.02, 0.58, 0.56, n=7.0),
        ring(1.0, 0.76, 0.5, 0.48, n=4.0),
    ])


def limb_tube(piece, z0, z1, r0=0.585, r1=0.59, mid=None, seg=24):
    rings = [ring(z0, r0, r0, n=LIMB_N, seg=seg)]
    if mid is not None:
        rings.append(ring((z0 + z1) / 2, mid, mid, n=LIMB_N, seg=seg))
    rings.append(ring(z1, r1, r1, n=LIMB_N, seg=seg))
    piece.loft(rings)


def shoulder_dome(piece, cx=0.06, z=0.42, rx=0.78, ry=0.74, rz=0.46, n=3.4):
    dome(piece, cx, 0, z, rx, ry, rz, rings=5, seg=24, n=n)
    piece.loft([ring(z - 0.12, rx, ry, n=n, seg=24, cx=cx), ring(z + 0.01, rx, ry, n=n, seg=24, cx=cx)])


def lames(piece, trim, cx, rows):
    """Overlapping plates down a shoulder: rows of (z0, z1, rx, ry)."""
    for z0, z1, rx, ry in rows:
        piece.loft([ring(z0, rx, ry, n=3.4, seg=24, cx=cx), ring(z1, rx + 0.02, ry + 0.02, n=3.4, seg=24, cx=cx)])
        if trim is not None:
            trim.loft([ring(z0 - 0.02, rx + 0.03, ry + 0.03, n=3.4, seg=24, cx=cx), ring(z0 + 0.03, rx + 0.03, ry + 0.03, n=3.4, seg=24, cx=cx)])


def foot_shell(piece, bottom=-0.19, toe=0.7):
    piece.loft([
        ring_y(-0.55, 0.58, 0.06, 0.3, flat_bottom=bottom),
        ring_y(-0.1, 0.59, 0.06, 0.32, flat_bottom=bottom),
        ring_y(0.25, 0.56, 0.02, 0.24, flat_bottom=bottom),
        ring_y(0.52, 0.44, -0.02, 0.17, flat_bottom=bottom),
    ], tip=(0, toe, -0.08))


def sole(piece, z=-0.2):
    piece.loft([ring_y(-0.6, 0.6, z, 0.04, n=6), ring_y(0.6, 0.46, z, 0.04, n=6)])


def gem(piece, setting, at, r, facing=(0, 1, 0), squash=0.55):
    """A cabochon gem with a ring setting around it, sitting on a surface facing `facing` (+Y or +X)."""
    x, y, z = at
    if facing[0]:
        piece.ball(r, at=(x + r * 0.2, y, z), squash=(squash, 1, 1.1), subdiv=2)
        setting.tube([(x, y + r * 1.05 * math.cos(a), z + r * 1.15 * math.sin(a)) for a in [k / 10 * TAU for k in range(11)]], [r * 0.18] * 11, sides=5)
    else:
        piece.ball(r, at=(x, y + r * 0.2, z), squash=(1, squash, 1.1), subdiv=2)
        setting.tube([(x + r * 1.05 * math.cos(a), y, z + r * 1.15 * math.sin(a)) for a in [k / 10 * TAU for k in range(11)]], [r * 0.18] * 11, sides=5)


def drips(piece, points, length=0.16, r=0.06):
    """Gel drips hanging from points: an elongated drop with a bead at the bottom."""
    for x, y, z in points:
        piece.ball(r, at=(x, y, z - length * 0.4), squash=(0.8, 0.8, 1.9), subdiv=1)
        piece.ball(r * 0.85, at=(x, y, z - length), subdiv=1)


# =============================================================================== Warden (Hard)

W_GREEN = (70, 112, 64)
W_DARK = (46, 74, 44)
W_BROWN = (98, 70, 44)
W_BRASS = (206, 166, 84)
W_THREAD = (214, 200, 150)


def warden_hood():
    hood = Piece("Hood", "Fabric", W_GREEN, collide="None")
    trim = Piece("Trim", "Fabric", W_DARK, collide="None")
    accent = Piece("Accent", "Metal", W_BRASS, collide="None")
    # the cowl: open at the face, closing over the forehead, ending in a point that droops back
    rows = [(-0.62, 0.86, 0.84, -0.02, 128), (-0.3, 0.8, 0.8, -0.02, 126), (0.1, 0.78, 0.79, -0.03, 122),
            (0.4, 0.73, 0.75, -0.05, 112), (0.6, 0.56, 0.6, -0.1, 100), (0.74, 0.3, 0.36, -0.22, 96)]
    hood.loft([arc_band(z, rx, ry, 0.06, a0, 540 - a0, steps=20, cy=cy, n=2.4) for z, rx, ry, cy, a0 in rows],
              tip=(0, -0.48, 0.86))
    # a rolled edge around the face opening
    edge = []
    for z, rx, ry, cy, a0 in rows[:5]:
        edge.append((*pt(a0, rx + 0.01, ry + 0.01, 2.4, cy=cy), z))
    top = (0, rows[4][2] + rows[4][3] + 0.02, rows[4][0] + 0.04)
    left = [(-x, y, z) for x, y, z in reversed(edge)]
    trim.tube(edge + [top] + left, [0.045] * (len(edge) * 2 + 1), sides=6)
    # a short mantle over the shoulders, and a leaf brooch pinning it at the throat
    hood.loft([ring(-0.78, 1.02, 0.94, n=2.6, seg=28, cy=-0.04), ring(-0.6, 0.86, 0.84, n=2.6, seg=28, cy=-0.02)])
    trim.loft([ring(-0.84, 1.05, 0.97, n=2.6, seg=28, cy=-0.04), ring(-0.76, 1.04, 0.96, n=2.6, seg=28, cy=-0.04)])
    accent.ball(0.13, at=(-0.07, 0.9, -0.66), squash=(1.6, 0.4, 0.8), rot=(0, 0, 35), subdiv=2)
    accent.ball(0.13, at=(0.07, 0.9, -0.66), squash=(1.6, 0.4, 0.8), rot=(0, 0, -35), subdiv=2)
    accent.ball(0.05, at=(0, 0.95, -0.66), subdiv=1)
    hood.organic(subdiv=1, strength=0.02, scale=0.4, decimate=0.6)
    return [hood, trim, accent]


def warden_jerkin_torso():
    main = Piece("Leather", "Leather", W_GREEN, collide="None")
    dark = Piece("Trim", "Leather", W_DARK, collide="None")
    cape = Piece("Cape", "Fabric", W_DARK, collide="None")
    strap = Piece("Strap", "Leather", W_BROWN, collide="None")
    accent = Piece("Accent", "Metal", W_BRASS, collide="None")
    torso_shell(main, ridge=0.02)
    band(dark, -0.92, -0.78, 1.1, 0.64, n=TORSO_N)
    dark.loft([ring(0.95, 0.68, 0.52, 0.5, n=3.0), ring(1.07, 0.62, 0.47, 0.45, n=3.0)])
    # shoulder capelet: covers the back and shoulders, open at the front
    cape.loft([arc_band(1.02, 0.96, 0.62, 0.05, 150, 390, steps=18, n=3.0),
               arc_band(0.75, 1.16, 0.74, 0.05, 150, 390, steps=18, n=4.0),
               arc_band(0.38, 1.26, 0.8, 0.05, 160, 380, steps=18, n=4.0)])
    cape.organic(subdiv=1, strength=0.02, scale=0.5, decimate=0.6)
    # a quiver baldric from the right shoulder across to the left hip, front and back
    for y in (0.665, -0.625):
        strap.tube([(0.72, y, 0.92), (0.2, y + (0.03 if y > 0 else -0.03), 0.2), (-0.4, y, -0.32), (-0.98, y * 0.96, -0.76)], [0.07] * 4, sides=6)
    buckle(accent, (0.18, 0.71, 0.18), w=0.18, h=0.14, t=0.035)
    # toggles down the front and a leaf badge on the chest
    for z in (0.7, 0.42, 0.14, -0.14):
        accent.cyl(0.05, 0.05, 0.22, at=(-0.11, 0.66, z), rot=(0, 90, 0), segments=8)
        dark.tube([(-0.14, 0.64, z), (0.06, 0.66, z)], [0.02, 0.02], sides=4)
    accent.ball(0.11, at=(-0.55, 0.69, 0.5), squash=(1.5, 0.35, 0.8), rot=(0, 0, 30), subdiv=2)
    return [main, dark, cape, strap, accent]


def warden_shoulder():
    main = Piece("Leather", "Leather", W_GREEN, collide="None")
    pad = Piece("Pad", "Leather", W_BROWN, collide="None")
    accent = Piece("Accent", "Metal", W_BRASS, collide="None")
    shoulder_dome(pad, cx=0.05, rx=0.76, ry=0.73, rz=0.42)
    lames(pad, None, 0.03, [(0.14, 0.3, 0.72, 0.7)])
    rivets(accent, [(*pt(a, 0.79, 0.76, 3.4, 0.05), 0.32) for a in (-60, -20, 20, 60, 100, 140)], 0.035)
    limb_tube(main, -0.62, 0.14)
    band(pad, -0.64, -0.54, 0.61, 0.61)
    return [main, pad, accent]


def warden_bracer():
    main = Piece("Leather", "Leather", W_BROWN, collide="None")
    plate = Piece("Plate", "Leather", W_DARK, collide="None")
    thread = Piece("Laces", "Fabric", W_THREAD, collide="None")
    accent = Piece("Accent", "Metal", W_BRASS, collide="None")
    limb_tube(main, -0.48, 0.44, 0.6, 0.6, mid=0.585)
    # a raised leaf-shaped plate on the outside of the arm
    plate.loft([arc_band(-0.36, 0.62, 0.62, 0.05, -30, 30, steps=8, n=LIMB_N),
                arc_band(0.0, 0.65, 0.65, 0.06, -42, 42, steps=8, n=LIMB_N),
                arc_band(0.34, 0.62, 0.62, 0.05, -26, 26, steps=8, n=LIMB_N)])
    plate.tube([(0.67, 0, -0.32), (0.69, 0, 0.0), (0.67, 0, 0.3)], [0.025] * 3, sides=4)
    for i in range(5):
        z = -0.36 + i * 0.17
        thread.tube([(-0.605, -0.08, z), (-0.605, 0.08, z + 0.08)], [0.016, 0.016], sides=4)
    band(main, -0.5, -0.42, 0.62, 0.62)
    band(main, 0.38, 0.46, 0.62, 0.62)
    rivets(accent, [(0.7, y, z) for y in (-0.2, 0.2) for z in (-0.2, 0.18)], 0.03)
    return [main, plate, thread, accent]


def warden_belt():
    belt = Piece("Belt", "Leather", W_BROWN, collide="None")
    flaps = Piece("Flaps", "Leather", W_DARK, collide="None")
    accent = Piece("Accent", "Metal", W_BRASS, collide="None")
    band(belt, -0.17, 0.17, 1.08, 0.6, n=10.0)
    # two flaps hanging over the front of the thighs, and a pouch on the left hip
    for x in (-0.5, 0.5):
        flaps.loft([[(x - 0.32, 0.63, -0.1), (x + 0.32, 0.63, -0.1), (x + 0.32, 0.68, -0.1), (x - 0.32, 0.68, -0.1)],
                    [(x - 0.3, 0.66, -0.72), (x + 0.3, 0.66, -0.72), (x + 0.3, 0.71, -0.72), (x - 0.3, 0.71, -0.72)]])
    belt.box((0.36, 0.22, 0.34), at=(-0.78, 0.62, -0.12))
    flaps.box((0.38, 0.24, 0.12), at=(-0.78, 0.64, 0.04))
    # a leaf buckle
    accent.ball(0.18, at=(0, 0.66, 0), squash=(1.5, 0.3, 0.9), subdiv=2)
    accent.tube([(0, 0.71, -0.14), (0, 0.72, 0.14)], [0.02, 0.02], sides=4)
    return [belt, flaps, accent]


def warden_legging():
    main = Piece("Leather", "Leather", W_DARK, collide="None")
    guard = Piece("Guard", "Leather", W_BROWN, collide="None")
    accent = Piece("Accent", "Metal", W_BRASS, collide="None")
    limb_tube(main, -0.66, 0.66, 0.585, 0.595, mid=0.59)
    # a padded knee guard strapped on
    guard.ball(0.32, at=(0, 0.55, -0.6), squash=(1.05, 0.62, 1.0), subdiv=2)
    band(guard, -0.42, -0.34, 0.61, 0.6)
    band(guard, -0.84, -0.76, 0.61, 0.6)
    accent.ball(0.07, at=(0, 0.76, -0.6), squash=(1, 0.6, 1), subdiv=1)
    return [main, guard, accent]


def warden_boot_shaft():
    main = Piece("Leather", "Leather", W_BROWN, collide="None")
    cuff = Piece("Cuff", "Leather", W_GREEN, collide="None")
    accent = Piece("Accent", "Metal", W_BRASS, collide="None")
    limb_tube(main, -0.66, 0.36, 0.585, 0.6, mid=0.58)
    cuff.loft([ring(0.26, 0.63, 0.63, n=LIMB_N, seg=24), ring(0.42, 0.66, 0.66, n=LIMB_N, seg=24), ring(0.56, 0.71, 0.71, n=LIMB_N, seg=24)])
    # wraps crossing the shin
    for z in (-0.4, -0.12):
        cuff.tube([(-0.6, 0.12, z - 0.08), (0, 0.62, z), (0.6, 0.12, z + 0.08)], [0.03] * 3, sides=4)
    band(main, 0.02, 0.1, 0.61, 0.61)
    buckle(accent, (0.635, 0.0, 0.06), w=0.13, h=0.09, t=0.028, facing="x")
    return [main, cuff, accent]


def warden_boot_foot():
    main = Piece("Leather", "Leather", W_BROWN, collide="None")
    soles = Piece("Sole", "Leather", (54, 40, 30), collide="None")
    accent = Piece("Accent", "Metal", W_BRASS, collide="None")
    foot_shell(main, bottom=-0.17, toe=0.66)
    sole(soles, -0.19)
    # a brass toe cap
    accent.loft([ring_y(0.42, 0.47, 0.0, 0.2, flat_bottom=-0.17), ring_y(0.6, 0.36, -0.04, 0.13, flat_bottom=-0.17)], tip=(0, 0.69, -0.08))
    return [main, soles, accent]


# =============================================================================== Gelsteel (Nightmare)

G_STEEL = (74, 82, 86)
G_TRIM = (40, 46, 50)
G_GEL = (110, 220, 100)
G_BUBBLE = (210, 255, 200)
G_STUD = (170, 196, 164)


def _gel():
    return Piece("Gel", "SmoothPlastic", G_GEL, collide="None", transparency=0.3)


def _bubbles(piece, centre, spread, count, size, seed):
    x0, y0, z0 = centre
    for k in range(count):
        a = (k * 2.39996 + seed) % TAU
        d = spread * ((k * 0.618 + seed * 0.1) % 1)
        piece.ball(size * (0.7 + 0.5 * ((k * 0.37) % 1)), at=(x0 + math.cos(a) * d, y0 + math.sin(a) * d * 0.3, z0 + math.sin(a * 1.7) * spread * 0.6), subdiv=1)


def gelsteel_helm():
    steel = Piece("Steel", "Metal", G_STEEL, collide="None")
    trim = Piece("Trim", "Metal", G_TRIM, collide="None")
    gel = _gel()
    bubbles = Piece("Bubbles", "SmoothPlastic", G_BUBBLE, collide="None")
    accent = Piece("Accent", "Metal", G_STUD, collide="None")
    z0 = 0.28
    dome(steel, 0, -0.03, z0, 0.74, 0.76, 0.5, rings=6, seg=28, n=2.4)
    # a sallet: sides and a long tail flaring out at the back
    steel.loft([arc_band(z0 + 0.04, 0.73, 0.75, 0.07, 130, 410, steps=20, cy=-0.03, n=2.4),
                arc_band(-0.12, 0.76, 0.77, 0.07, 130, 410, steps=20, cy=-0.06, n=2.4),
                arc_band(-0.42, 0.84, 0.88, 0.07, 150, 390, steps=20, cy=-0.16, n=2.4)])
    # visor: two plates over the face with a gap between for the eyes
    for za, zb in ((0.12, z0 + 0.05), (-0.3, 0.02)):
        steel.loft([arc_band(za, 0.77, 0.79, 0.06, 40, 140, steps=12, cy=-0.03, n=2.4), arc_band(zb, 0.77, 0.79, 0.06, 40, 140, steps=12, cy=-0.03, n=2.4)])
    trim.loft([ring(z0 - 0.06, 0.78, 0.8, cy=-0.03, n=2.4, seg=28), ring(z0 + 0.06, 0.78, 0.8, cy=-0.03, n=2.4, seg=28)])
    trim.loft([arc_band(-0.45, 0.88, 0.91, 0.08, 150, 390, steps=20, cy=-0.16, n=2.4), arc_band(-0.39, 0.87, 0.9, 0.08, 150, 390, steps=20, cy=-0.16, n=2.4)])
    # a crest of hardened gel over the top, with bubbles caught inside and a drip at each end
    path = [on_dome(0.74, 0.76, 0.5, z0, 0, v) for v in (0.9, 0.55, 0.15, -0.25, -0.65, -0.92)]
    path = [(x, y - 0.03, z + 0.06) for x, y, z in path]
    gel.tube(path, [0.08, 0.11, 0.13, 0.13, 0.11, 0.08], sides=8)
    for x, y, z in path[1:5]:
        bubbles.ball(0.035, at=(x, y, z + 0.02), subdiv=1)
    drips(gel, [(0, 0.66, 0.08), (0, -0.74, -0.2)], length=0.18, r=0.06)
    rivets(accent, [(*pt(130 + (410 - 130) * k / 11, 0.8, 0.82, 2.4, cy=-0.03), z0) for k in range(12)], 0.034)
    steel.bevel(width=0.012, angle=40)
    return [steel, trim, gel, bubbles, accent]


def gelsteel_cuirass_torso():
    steel = Piece("Steel", "Metal", G_STEEL, collide="None")
    trim = Piece("Trim", "Metal", G_TRIM, collide="None")
    gel = _gel()
    bubbles = Piece("Bubbles", "SmoothPlastic", G_BUBBLE, collide="None")
    accent = Piece("Accent", "Metal", G_STUD, collide="None")
    torso_shell(steel, ridge=0.04, bottom=-0.62)
    steel.loft([ring(-0.9, 1.1, 0.63, 0.6, n=TORSO_N), ring(-0.6, 1.07, 0.62, 0.59, n=TORSO_N)])
    band(trim, -0.92, -0.86, 1.11, 0.65, n=TORSO_N)
    band(trim, -0.66, -0.6, 1.1, 0.66, n=TORSO_N)
    trim.loft([ring(0.95, 0.68, 0.52, 0.5, n=3.0), ring(1.08, 0.62, 0.47, 0.45, n=3.0)])
    # two gel windows in the breastplate and a gel channel down the middle, full of bubbles
    for sx in (-1, 1):
        gel.ball(0.3, at=(sx * 0.44, 0.66, 0.34), squash=(1.0, 0.32, 1.2), subdiv=2)
        trim.tube([(sx * 0.44 + 0.32 * math.cos(a), 0.66 + 0.02, 0.34 + 0.38 * math.sin(a)) for a in [k / 14 * TAU for k in range(15)]], [0.035] * 15, sides=5)
        _bubbles(bubbles, (sx * 0.44, 0.72, 0.34), 0.16, 4, 0.035, sx + 2)
    gel.tube([(0, 0.69, 0.75), (0, 0.72, 0.1), (0, 0.7, -0.55)], [0.07, 0.09, 0.07], sides=8)
    _bubbles(bubbles, (0, 0.76, 0.1), 0.05, 4, 0.025, 5)
    drips(gel, [(x, 0.6, -0.92) for x in (-0.72, -0.28, 0.18, 0.66)], length=0.2, r=0.06)
    rivets(accent, [(*pt(a, 1.1, 0.645, TORSO_N), -0.7) for a in (25, 55, 125, 155)] + [(*pt(a, 0.66, 0.5, 3.0), 1.01) for a in (30, 60, 120, 150)], 0.04)
    steel.bevel(width=0.012, angle=40)
    return [steel, trim, gel, bubbles, accent]


def gelsteel_pauldron():
    steel = Piece("Steel", "Metal", G_STEEL, collide="None")
    trim = Piece("Trim", "Metal", G_TRIM, collide="None")
    gel = _gel()
    bubbles = Piece("Bubbles", "SmoothPlastic", G_BUBBLE, collide="None")
    accent = Piece("Accent", "Metal", G_STUD, collide="None")
    cx = 0.06
    shoulder_dome(steel, cx=cx)
    lames(steel, trim, cx * 0.6, [(0.12, 0.28, 0.7, 0.66), (-0.04, 0.12, 0.66, 0.64)])
    # a blob of gel sitting on the shoulder, dripping down the front and back
    gel.ball(0.38, at=(cx + 0.1, 0, 0.82), squash=(1.2, 1.0, 0.55), subdiv=2)
    gel.organic(subdiv=0, strength=0.03, scale=0.3, decimate=1.0)
    _bubbles(bubbles, (cx + 0.1, 0, 0.84), 0.2, 5, 0.035, 3)
    drips(gel, [(cx + 0.3, 0.5, 0.55), (cx + 0.2, -0.55, 0.5)], length=0.2, r=0.06)
    limb_tube(steel, -0.62, -0.04)
    band(trim, -0.64, -0.57, 0.61, 0.61)
    rivets(accent, [(*pt(a, 0.83, 0.79, 3.4, cx), 0.31) for a in (-60, -20, 20, 60, 100, 140)], 0.035)
    steel.bevel(width=0.01, angle=40)
    return [steel, trim, gel, bubbles, accent]


def gelsteel_vambrace():
    steel = Piece("Steel", "Metal", G_STEEL, collide="None")
    trim = Piece("Trim", "Metal", G_TRIM, collide="None")
    gel = _gel()
    accent = Piece("Accent", "Metal", G_STUD, collide="None")
    limb_tube(steel, -0.5, 0.44, 0.6, 0.59, mid=0.585)
    band(trim, -0.54, -0.46, 0.62, 0.62)
    band(trim, 0.4, 0.48, 0.61, 0.61)
    # a gel strip set into the outside of the arm
    gel.loft([arc_band(-0.36, 0.64, 0.62, 0.06, -22, 22, steps=6, n=LIMB_N), arc_band(0.32, 0.64, 0.62, 0.06, -22, 22, steps=6, n=LIMB_N)])
    trim.loft([arc_band(-0.4, 0.65, 0.63, 0.03, -28, 28, steps=6, n=LIMB_N), arc_band(-0.36, 0.65, 0.63, 0.03, -28, 28, steps=6, n=LIMB_N)])
    trim.loft([arc_band(0.32, 0.65, 0.63, 0.03, -28, 28, steps=6, n=LIMB_N), arc_band(0.36, 0.65, 0.63, 0.03, -28, 28, steps=6, n=LIMB_N)])
    rivets(accent, [(0.66, y, z) for y in (-0.3, 0.3) for z in (-0.3, 0.26)], 0.032)
    return [steel, trim, gel, accent]


def gelsteel_belt():
    steel = Piece("Steel", "Metal", G_STEEL, collide="None")
    strap = Piece("Belt", "Leather", (46, 56, 50), collide="None")
    gel = _gel()
    accent = Piece("Accent", "Metal", G_STUD, collide="None")
    band(strap, -0.18, 0.18, 1.08, 0.6, n=10.0)
    for a0, a1 in ((-28, 28), (152, 208)):
        steel.loft([arc_band(-0.18, 1.12, 0.64, 0.04, a0, a1, steps=6, n=10.0), arc_band(0.18, 1.12, 0.64, 0.04, a0, a1, steps=6, n=10.0)])
    # front fauld plates hanging over the hips
    for z0, z1 in ((-0.42, -0.16), (-0.66, -0.4)):
        steel.loft([arc_band(z0, 1.12, 0.66, 0.04, 30, 150, steps=10, n=10.0), arc_band(z1, 1.1, 0.65, 0.04, 30, 150, steps=10, n=10.0)])
    gel.ball(0.17, at=(0, 0.66, 0), squash=(1.1, 0.5, 1.1), subdiv=2)
    rivets(accent, [(s * 0.3, 0.66, 0) for s in (-1, 1)] + [(s * 1.14, 0, 0) for s in (-1, 1)], 0.035)
    return [steel, strap, gel, accent]


def gelsteel_cuisse():
    steel = Piece("Steel", "Metal", G_STEEL, collide="None")
    trim = Piece("Trim", "Metal", G_TRIM, collide="None")
    gel = _gel()
    bubbles = Piece("Bubbles", "SmoothPlastic", G_BUBBLE, collide="None")
    accent = Piece("Accent", "Metal", G_STUD, collide="None")
    steel.loft([ring(-0.52, 0.58, 0.58, 0.57, n=LIMB_N, seg=24, ridge=0.03), ring(0.1, 0.585, 0.6, 0.57, n=LIMB_N, seg=24, ridge=0.04), ring(0.64, 0.59, 0.59, 0.58, n=LIMB_N, seg=24)])
    band(trim, 0.58, 0.66, 0.61, 0.61)
    band(trim, -0.56, -0.48, 0.6, 0.6)
    # a gel orb set in the knee cop
    steel.ball(0.3, at=(0, 0.56, -0.62), squash=(1.05, 0.7, 1.0), subdiv=2)
    gel.ball(0.17, at=(0, 0.72, -0.62), squash=(1, 0.6, 1), subdiv=2)
    _bubbles(bubbles, (0, 0.76, -0.62), 0.06, 3, 0.025, 7)
    rivets(accent, [(sx * 0.6, 0.0, z) for sx in (-1, 1) for z in (0.4, 0.0, -0.32)], 0.035)
    steel.bevel(width=0.01, angle=40)
    return [steel, trim, gel, bubbles, accent]


def gelsteel_greave():
    steel = Piece("Steel", "Metal", G_STEEL, collide="None")
    trim = Piece("Trim", "Metal", G_TRIM, collide="None")
    gel = _gel()
    accent = Piece("Accent", "Metal", G_STUD, collide="None")
    steel.loft([ring(-0.66, 0.58, 0.58, 0.57, n=LIMB_N, seg=24), ring(-0.2, 0.575, 0.6, 0.57, n=LIMB_N, seg=24, ridge=0.05),
                ring(0.3, 0.58, 0.62, 0.58, n=LIMB_N, seg=24, ridge=0.05), ring(0.58, 0.62, 0.62, 0.6, n=LIMB_N, seg=24)])
    band(trim, 0.52, 0.62, 0.645, 0.645)
    band(trim, -0.66, -0.58, 0.6, 0.6)
    gel.tube([(0, 0.66, 0.42), (0, 0.68, 0.0), (0, 0.65, -0.48)], [0.07, 0.08, 0.06], sides=8)
    drips(gel, [(0, 0.64, -0.5)], length=0.14, r=0.05)
    rivets(accent, [(sx * 0.6, 0.15, z) for sx in (-1, 1) for z in (0.38, -0.1, -0.5)], 0.034)
    steel.bevel(width=0.01, angle=40)
    return [steel, trim, gel, accent]


def gelsteel_sabaton():
    steel = Piece("Steel", "Metal", G_STEEL, collide="None")
    trim = Piece("Trim", "Metal", G_TRIM, collide="None")
    soles = Piece("Sole", "Leather", (34, 38, 36), collide="None")
    gel = _gel()
    accent = Piece("Accent", "Metal", G_STUD, collide="None")
    foot_shell(steel)
    for y in (0.05, 0.24):
        h = 0.28 - (y - 0.05) * 0.55
        trim.loft([ring_y(y - 0.03, 0.62 - y * 0.25, 0.04, h, flat_bottom=-0.05), ring_y(y + 0.03, 0.62 - y * 0.25, 0.04, h, flat_bottom=-0.05)])
    gel.ball(0.2, at=(0, 0.5, 0.02), squash=(1.2, 1.0, 0.6), subdiv=2)
    sole(soles)
    rivets(accent, [(s * 0.6, -0.2, 0.06) for s in (-1, 1)], 0.035)
    steel.bevel(width=0.01, angle=40)
    return [steel, trim, soles, gel, accent]


# =============================================================================== Royal Guard (Abyss)

R_BLUE = (56, 82, 160)
R_GOLD = (214, 172, 74)
R_CLOTH = (36, 44, 96)
R_PLUME = (236, 236, 242)
R_EMBLEM = (240, 204, 100)


def _emblem(piece, at, s, facing="y"):
    """King Gloop's emblem: a gumdrop with a three-pointed crown on top."""
    x, y, z = at
    if facing == "y":
        piece.ball(s, at=(x, y, z), squash=(1.1, 0.3, 0.9), subdiv=2)
        for dx in (-0.6, 0, 0.6):
            piece.loft([[(x + dx * s - s * 0.22, y, z + s * 0.8), (x + dx * s + s * 0.22, y, z + s * 0.8), (x + dx * s, y + s * 0.15, z + s * 0.8)]],
                       tip=(x + dx * s, y + s * 0.05, z + s * (1.45 if dx == 0 else 1.25)))
        piece.box((s * 1.5, s * 0.2, s * 0.22), at=(x, y, z + s * 0.78))


def guard_barbute():
    steel = Piece("Steel", "Metal", R_BLUE, collide="None")
    gold = Piece("Trim", "Metal", R_GOLD, collide="None")
    plume = Piece("Plume", "Fabric", R_PLUME, collide="None")
    accent = Piece("Accent", "Metal", R_EMBLEM, collide="None")
    z0 = 0.3
    dome(steel, 0, -0.02, z0, 0.74, 0.75, 0.52, rings=6, seg=28, n=2.6)
    # forehead band all the way round, then a T-shaped opening: an eye slit across, a slot for the face
    steel.loft([ring(0.12, 0.74, 0.75, cy=-0.02, n=2.6, seg=28), ring(z0 + 0.01, 0.74, 0.75, cy=-0.02, n=2.6, seg=28)])
    steel.loft([arc_band(0.13, 0.74, 0.75, 0.07, 122, 418, steps=22, cy=-0.02, n=2.6), arc_band(0.0, 0.75, 0.76, 0.07, 122, 418, steps=22, cy=-0.02, n=2.6)])
    steel.loft([arc_band(0.01, 0.75, 0.76, 0.07, 101, 439, steps=24, cy=-0.02, n=2.6),
                arc_band(-0.3, 0.77, 0.78, 0.07, 101, 439, steps=24, cy=-0.03, n=2.6),
                arc_band(-0.5, 0.8, 0.8, 0.07, 101, 439, steps=24, cy=-0.04, n=2.6)])
    # gold edging round the T and the bottom, and a brow band
    gold.loft([ring(0.12, 0.77, 0.78, cy=-0.02, n=2.6, seg=28), ring(0.18, 0.77, 0.78, cy=-0.02, n=2.6, seg=28)])
    gold.loft([arc_band(-0.53, 0.83, 0.83, 0.09, 101, 439, steps=24, cy=-0.04, n=2.6), arc_band(-0.46, 0.83, 0.83, 0.09, 101, 439, steps=24, cy=-0.04, n=2.6)])
    for side in (-1, 1):
        a = 101 if side > 0 else 439
        gold.tube([(*pt(a, 0.79, 0.8, 2.6, cy=-0.03), z) for z in (-0.48, -0.2, 0.0)], [0.03] * 3, sides=5)
    # a raised ridge and a white plume along the top, the emblem on the brow
    path = [on_dome(0.74, 0.75, 0.52, z0, 0, v) for v in (0.85, 0.5, 0.15, -0.2, -0.55, -0.9)]
    path = [(x, y - 0.02, z + 0.03) for x, y, z in path]
    gold.tube(path, [0.05, 0.065, 0.07, 0.07, 0.065, 0.05], sides=6)
    # the plume: tufts packed tight along the ridge, tallest at the front, sweeping back
    for i in range(10):
        v = 0.8 - i * 0.17
        x, y, z = on_dome(0.74, 0.75, 0.52, z0, 0, v)
        h = 0.24 - i * 0.012
        plume.ball(h, at=(x, y - 0.06, z + h * 0.75), squash=(0.42, 1.25, 1.0), rot=(-12 - i * 3, 0, 0), subdiv=2)
    plume.organic(subdiv=1, strength=0.025, scale=0.15, decimate=0.6)
    _emblem(accent, (0, 0.78, 0.22), 0.09)
    rivets(accent, [(*pt(a, 0.8, 0.81, 2.6, cy=-0.02), 0.15) for a in (150, 200, 250, 290, 340, 390)], 0.032)
    steel.bevel(width=0.012, angle=40)
    return [steel, gold, plume, accent]


def guard_breastplate_torso():
    steel = Piece("Steel", "Metal", R_BLUE, collide="None")
    gold = Piece("Trim", "Metal", R_GOLD, collide="None")
    cloth = Piece("Tabard", "Fabric", R_CLOTH, collide="None")
    accent = Piece("Accent", "Metal", R_EMBLEM, collide="None")
    torso_shell(steel, ridge=0.06, bottom=-0.62)
    steel.loft([ring(-0.9, 1.1, 0.63, 0.6, n=TORSO_N), ring(-0.6, 1.07, 0.62, 0.59, n=TORSO_N)])
    band(gold, -0.92, -0.86, 1.11, 0.65, n=TORSO_N)
    band(gold, -0.66, -0.6, 1.1, 0.66, n=TORSO_N)
    gold.loft([ring(0.95, 0.7, 0.54, 0.52, n=3.0), ring(1.1, 0.64, 0.49, 0.47, n=3.0)])
    for side in (-1, 1):
        gold.tube([(side * 1.04, -0.45, 0.6), (side * 1.1, -0.1, 0.76), (side * 1.1, 0.25, 0.76), (side * 1.04, 0.55, 0.6)], [0.06, 0.07, 0.07, 0.06], sides=6)
    # the tabard: a cloth panel down the front and back, edged in gold, with the king's emblem
    for y, sgn in ((0.69, 1), (-0.66, -1)):
        cloth.loft([[(-0.42, y, 0.55), (0.42, y, 0.55), (0.42, y + sgn * 0.03, 0.55), (-0.42, y + sgn * 0.03, 0.55)],
                    [(-0.5, y + sgn * 0.01, -0.86), (0.5, y + sgn * 0.01, -0.86), (0.5, y + sgn * 0.04, -0.86), (-0.5, y + sgn * 0.04, -0.86)]])
        for x0, x1 in ((-0.42, -0.5), (0.42, 0.5)):
            gold.tube([(x0, y + sgn * 0.035, 0.55), (x1, y + sgn * 0.045, -0.86)], [0.025, 0.025], sides=4)
    _emblem(accent, (0, 0.74, 0.12), 0.17)
    rivets(accent, [(*pt(a, 0.68, 0.52, 3.0), 1.02) for a in (30, 60, 120, 150)], 0.04)
    steel.bevel(width=0.012, angle=40)
    return [steel, gold, cloth, accent]


def guard_pauldron():
    steel = Piece("Steel", "Metal", R_BLUE, collide="None")
    gold = Piece("Trim", "Metal", R_GOLD, collide="None")
    accent = Piece("Accent", "Metal", R_EMBLEM, collide="None")
    cx = 0.08
    shoulder_dome(steel, cx=cx, rx=0.82, ry=0.78, rz=0.5)
    gold.loft([ring(0.27, 0.85, 0.81, n=3.4, seg=24, cx=cx), ring(0.33, 0.85, 0.81, n=3.4, seg=24, cx=cx)])
    lames(steel, gold, cx * 0.6, [(0.12, 0.28, 0.74, 0.7), (-0.04, 0.12, 0.69, 0.67), (-0.2, -0.04, 0.65, 0.64)])
    # a raised gold rim along the top of the shoulder
    path = [(cx + 0.78 * u, 0, 0.42 + 0.5 * math.sqrt(max(0, 1 - u * u)) + 0.04) for u in (-0.8, -0.4, 0, 0.4, 0.85)]
    gold.tube(path, [0.04, 0.05, 0.055, 0.05, 0.04], sides=6)
    rivets(accent, [(*pt(a, 0.87, 0.83, 3.4, cx), 0.31) for a in (-60, -20, 20, 60, 100, 140)], 0.036)
    limb_tube(steel, -0.62, -0.2)
    band(gold, -0.64, -0.57, 0.61, 0.61)
    steel.bevel(width=0.01, angle=40)
    return [steel, gold, accent]


def guard_vambrace():
    steel = Piece("Steel", "Metal", R_BLUE, collide="None")
    gold = Piece("Trim", "Metal", R_GOLD, collide="None")
    accent = Piece("Accent", "Metal", R_EMBLEM, collide="None")
    limb_tube(steel, -0.5, 0.44, 0.6, 0.59, mid=0.585)
    # a flared gauntlet cuff at the wrist
    steel.loft([ring(-0.56, 0.7, 0.7, n=LIMB_N, seg=24), ring(-0.36, 0.62, 0.62, n=LIMB_N, seg=24)])
    gold.loft([ring(-0.6, 0.73, 0.73, n=LIMB_N, seg=24), ring(-0.54, 0.72, 0.72, n=LIMB_N, seg=24)])
    band(gold, 0.4, 0.48, 0.61, 0.61)
    steel.loft([arc_band(-0.3, 0.64, 0.62, 0.05, -45, 45, steps=8, n=LIMB_N), arc_band(0.36, 0.64, 0.62, 0.05, -45, 45, steps=8, n=LIMB_N)])
    gold.tube([(0.67, 0, -0.28), (0.68, 0, 0.04), (0.67, 0, 0.34)], [0.03] * 3, sides=5)
    rivets(accent, [(0.66, y, z) for y in (-0.32, 0.32) for z in (-0.24, 0.3)], 0.032)
    return [steel, gold, accent]


def guard_tassets():
    steel = Piece("Steel", "Metal", R_BLUE, collide="None")
    gold = Piece("Trim", "Metal", R_GOLD, collide="None")
    cloth = Piece("Tabard", "Fabric", R_CLOTH, collide="None")
    accent = Piece("Accent", "Metal", R_EMBLEM, collide="None")
    band(steel, -0.2, 0.2, 1.1, 0.62, n=10.0)
    band(gold, 0.14, 0.22, 1.12, 0.64, n=10.0)
    # tassets: plate skirts over the thighs, edged in gold
    for a0, a1 in ((20, 80), (100, 160)):
        for z0, z1 in ((-0.46, -0.18), (-0.72, -0.44)):
            steel.loft([arc_band(z0, 1.13, 0.67, 0.04, a0, a1, steps=8, n=10.0), arc_band(z1, 1.11, 0.66, 0.04, a0, a1, steps=8, n=10.0)])
            gold.loft([arc_band(z0 - 0.02, 1.14, 0.68, 0.04, a0, a1, steps=8, n=10.0), arc_band(z0 + 0.03, 1.14, 0.68, 0.04, a0, a1, steps=8, n=10.0)])
    # the tabard's lower half, front and back, between the tassets
    for y, sgn in ((0.66, 1), (-0.64, -1)):
        cloth.loft([[(-0.36, y, 0.18), (0.36, y, 0.18), (0.36, y + sgn * 0.03, 0.18), (-0.36, y + sgn * 0.03, 0.18)],
                    [(-0.4, y + sgn * 0.03, -1.0), (0.4, y + sgn * 0.03, -1.0), (0.4, y + sgn * 0.06, -1.0), (-0.4, y + sgn * 0.06, -1.0)]])
        gold.box((0.82, 0.03, 0.06), at=(0, y + sgn * 0.05, -0.98))
    buckle(accent, (0, 0.66, 0), w=0.26, h=0.2, t=0.045)
    rivets(accent, [(s * 1.15, 0, 0) for s in (-1, 1)], 0.04)
    return [steel, gold, cloth, accent]


def guard_cuisse():
    steel = Piece("Steel", "Metal", R_BLUE, collide="None")
    gold = Piece("Trim", "Metal", R_GOLD, collide="None")
    accent = Piece("Accent", "Metal", R_EMBLEM, collide="None")
    steel.loft([ring(-0.52, 0.58, 0.58, 0.57, n=LIMB_N, seg=24, ridge=0.03), ring(0.1, 0.585, 0.6, 0.57, n=LIMB_N, seg=24, ridge=0.05), ring(0.64, 0.59, 0.59, 0.58, n=LIMB_N, seg=24)])
    band(gold, 0.58, 0.66, 0.61, 0.61)
    band(gold, -0.56, -0.48, 0.6, 0.6)
    for z in (0.3, 0.0, -0.28):
        gold.loft([arc_band(z - 0.025, 0.615, 0.625, 0.05, 25, 155, steps=10, n=LIMB_N), arc_band(z + 0.025, 0.615, 0.625, 0.05, 25, 155, steps=10, n=LIMB_N)])
    # a gold knee cop with a fan on the outside
    gold.ball(0.3, at=(0, 0.56, -0.62), squash=(1.05, 0.7, 1.0), subdiv=2)
    steel.ball(0.22, at=(0.34, 0.44, -0.62), squash=(0.45, 1.0, 1.2), subdiv=2)
    accent.ball(0.09, at=(0, 0.76, -0.62), squash=(1, 0.6, 1), subdiv=1)
    rivets(accent, [(sx * 0.6, 0.0, z) for sx in (-1, 1) for z in (0.42, 0.14, -0.14)], 0.034)
    steel.bevel(width=0.01, angle=40)
    return [steel, gold, accent]


def guard_greave():
    steel = Piece("Steel", "Metal", R_BLUE, collide="None")
    gold = Piece("Trim", "Metal", R_GOLD, collide="None")
    accent = Piece("Accent", "Metal", R_EMBLEM, collide="None")
    steel.loft([ring(-0.66, 0.58, 0.58, 0.57, n=LIMB_N, seg=24), ring(-0.2, 0.575, 0.61, 0.57, n=LIMB_N, seg=24, ridge=0.06),
                ring(0.3, 0.58, 0.63, 0.58, n=LIMB_N, seg=24, ridge=0.06), ring(0.58, 0.63, 0.63, 0.61, n=LIMB_N, seg=24)])
    band(gold, 0.52, 0.62, 0.655, 0.655)
    band(gold, -0.66, -0.58, 0.61, 0.61)
    gold.tube([(0, 0.66, 0.5), (0, 0.69, 0.05), (0, 0.66, -0.55)], [0.03, 0.035, 0.03], sides=5)
    rivets(accent, [(sx * 0.6, 0.15, z) for sx in (-1, 1) for z in (0.38, -0.1, -0.5)], 0.034)
    steel.bevel(width=0.01, angle=40)
    return [steel, gold, accent]


def guard_sabaton():
    steel = Piece("Steel", "Metal", R_BLUE, collide="None")
    gold = Piece("Trim", "Metal", R_GOLD, collide="None")
    soles = Piece("Sole", "Leather", (34, 34, 44), collide="None")
    accent = Piece("Accent", "Metal", R_EMBLEM, collide="None")
    foot_shell(steel, toe=0.74)
    for y in (0.05, 0.24, 0.42):
        h = 0.28 - (y - 0.05) * 0.55
        gold.loft([ring_y(y - 0.025, 0.62 - y * 0.25, 0.04, h, flat_bottom=-0.05), ring_y(y + 0.025, 0.62 - y * 0.25, 0.04, h, flat_bottom=-0.05)])
    sole(soles)
    accent.ball(0.06, at=(0, 0.5, 0.12), squash=(1, 0.6, 1), subdiv=1)
    steel.bevel(width=0.01, angle=40)
    return [steel, gold, soles, accent]


# =============================================================================== Regalia (Transcendent)

K_GOLD = (226, 184, 80)
K_BLUE = (46, 70, 170)
K_VELVET = (130, 26, 48)
K_ERMINE = (240, 238, 232)
K_SPOT = (26, 26, 30)
K_GEM = (110, 230, 140)
K_STUD = (250, 222, 140)


def _slime_gems():
    return Piece("SlimeGems", "SmoothPlastic", K_GEM, collide="None", transparency=0.15)


def _ermine(piece, spots, path_rings, seed=0):
    """A fur roll (white with black tufts) lofted through `path_rings`, spots scattered on its outside."""
    piece.loft(path_rings)
    piece.organic(subdiv=1, strength=0.015, scale=0.15, decimate=0.6)
    outer = path_rings[len(path_rings) // 2]
    for k in range(0, len(outer), 3):
        x, y, z = outer[(k + seed) % len(outer)]
        spots.ball(0.035, at=(x * 1.02, y * 1.02, z), squash=(0.7, 0.7, 1.4), subdiv=1)


def regal_helm():
    gold = Piece("Gold", "Foil", K_GOLD, collide="None")
    blue = Piece("Enamel", "Metal", K_BLUE, collide="None")
    fur = Piece("Ermine", "Fabric", K_ERMINE, collide="None")
    spots = Piece("Spots", "Fabric", K_SPOT, collide="None")
    gems = _slime_gems()
    accent = Piece("Accent", "Metal", K_STUD, collide="None")
    z0 = 0.26
    dome(blue, 0, -0.02, z0, 0.74, 0.75, 0.5, rings=6, seg=28, n=2.6)
    # gold cheek and neck guards, open at the face
    gold.loft([arc_band(z0 + 0.03, 0.74, 0.75, 0.07, 122, 418, steps=22, cy=-0.02, n=2.6),
               arc_band(-0.2, 0.76, 0.77, 0.07, 122, 418, steps=22, cy=-0.02, n=2.6),
               arc_band(-0.44, 0.8, 0.8, 0.07, 128, 412, steps=22, cy=-0.04, n=2.6)])
    # gold ribs over the blue dome
    for u in (-0.6, 0.0, 0.6):
        path = [on_dome(0.74, 0.75, 0.5, z0, u * math.sqrt(1 - v * v), v) for v in (0.9, 0.5, 0.0, -0.5, -0.9)]
        gold.tube([(x, y - 0.02, z + 0.02) for x, y, z in path], [0.035] * 5, sides=5)
    # the crown round the top: a band, five points with pearls, slime gems set in front of each
    zc = z0 + 0.12
    gold.loft([ring(zc - 0.04, 0.79, 0.8, cy=-0.02, n=2.6, seg=30), ring(zc + 0.2, 0.8, 0.81, cy=-0.02, n=2.6, seg=30)])
    for i in range(5):
        a = 90 + i * 72
        x, y = pt(a, 0.8, 0.81, 2.6, cy=-0.02)
        tx, ty = -math.sin(math.radians(a)), math.cos(math.radians(a))
        gold.loft([[(x + tx * 0.2, y + ty * 0.2, zc + 0.2), (x - tx * 0.2, y - ty * 0.2, zc + 0.2), (x * 0.9, y * 0.9, zc + 0.2)]], tip=(x * 0.96, y * 0.96, zc + 0.6))
        accent.ball(0.06, at=(x * 0.96, y * 0.96, zc + 0.64), subdiv=1)
        gems.ball(0.07, at=(x * 1.01, y * 1.01, zc + 0.08), squash=(1, 0.6, 1.1), subdiv=2)
    # a big slime gem on the brow, an ermine roll round the base
    gem(gems, accent, (0, 0.8, z0 - 0.02), 0.13)
    _ermine(fur, spots, [arc_band(-0.52, 0.86, 0.86, 0.1, 128, 412, steps=22, cy=-0.04, n=2.6),
                         arc_band(-0.44, 0.9, 0.9, 0.12, 128, 412, steps=22, cy=-0.04, n=2.6),
                         arc_band(-0.36, 0.86, 0.86, 0.1, 128, 412, steps=22, cy=-0.04, n=2.6)])
    gold.bevel(width=0.012, angle=40)
    return [gold, blue, fur, spots, gems, accent]


def regal_mantle_torso():
    gold = Piece("Gold", "Foil", K_GOLD, collide="None")
    blue = Piece("Enamel", "Metal", K_BLUE, collide="None")
    velvet = Piece("Cape", "Fabric", K_VELVET, collide="None")
    fur = Piece("Ermine", "Fabric", K_ERMINE, collide="None")
    spots = Piece("Spots", "Fabric", K_SPOT, collide="None")
    gems = _slime_gems()
    accent = Piece("Accent", "Metal", K_STUD, collide="None")
    torso_shell(gold, ridge=0.06, bottom=-0.62)
    gold.loft([ring(-0.9, 1.1, 0.63, 0.6, n=TORSO_N), ring(-0.6, 1.07, 0.62, 0.59, n=TORSO_N)])
    # a blue enamel plastron down the front, framed in gold filigree
    blue.loft([arc_band(-0.86, 1.1, 0.64, 0.04, 62, 118, steps=8, n=TORSO_N), arc_band(0.25, 1.12, 0.69, 0.05, 58, 122, steps=8, n=TORSO_N), arc_band(0.8, 1.1, 0.63, 0.04, 66, 114, steps=8, n=TORSO_N)])
    for a in (58, 122):
        gold.tube([(*pt(a + (4 if a < 90 else -4), 1.11, 0.66, TORSO_N), z) for z in (-0.86, -0.3, 0.25, 0.8)], [0.035] * 4, sides=5)
    for z in (-0.4, 0.55):
        gold.tube([(-0.2, 0.71, z), (-0.08, 0.74, z + 0.08), (0.08, 0.74, z + 0.08), (0.2, 0.71, z)], [0.025] * 4, sides=4)
    # the big slime gem on the chest
    gem(gems, accent, (0, 0.72, 0.12), 0.22)
    # an ermine collar over the shoulders, and a velvet cape down the back, past the waist
    _ermine(fur, spots, [ring(0.88, 1.1, 0.66, 0.62, n=4.0, seg=28), ring(1.0, 1.0, 0.6, 0.58, n=3.4, seg=28), ring(1.1, 0.78, 0.52, 0.5, n=3.0, seg=28)], seed=1)
    velvet.loft([arc_band(0.95, 1.0, 0.62, 0.05, 200, 340, steps=16, n=3.4),
                 arc_band(0.2, 1.18, 0.74, 0.05, 195, 345, steps=16, n=4.0),
                 arc_band(-0.7, 1.3, 0.84, 0.05, 190, 350, steps=16, n=4.0),
                 arc_band(-1.6, 1.42, 0.96, 0.05, 188, 352, steps=16, n=4.0)])
    velvet.organic(subdiv=1, strength=0.03, scale=0.5, decimate=0.6)
    gold.tube([(*pt(a, 1.42, 0.96, 4.0), -1.62) for a in range(188, 353, 15)], [0.03] * len(range(188, 353, 15)), sides=5)
    rivets(accent, [(*pt(a, 1.1, 0.645, TORSO_N), -0.7) for a in (20, 45, 135, 160)], 0.045)
    gold.bevel(width=0.012, angle=40)
    return [gold, blue, velvet, fur, spots, gems, accent]


def regal_pauldron():
    gold = Piece("Gold", "Foil", K_GOLD, collide="None")
    blue = Piece("Enamel", "Metal", K_BLUE, collide="None")
    gems = _slime_gems()
    accent = Piece("Accent", "Metal", K_STUD, collide="None")
    cx = 0.08
    shoulder_dome(gold, cx=cx, rx=0.84, ry=0.8, rz=0.52)
    # blue enamel inset on the dome, and lames below
    dome(blue, cx, 0, 0.5, 0.62, 0.58, 0.4, rings=4, seg=20, n=3.0)
    lames(gold, blue, cx * 0.6, [(0.12, 0.28, 0.76, 0.72), (-0.04, 0.12, 0.71, 0.69), (-0.2, -0.04, 0.66, 0.65)])
    gem(gems, accent, (cx + 0.6, 0, 0.62), 0.1, facing=(1, 0, 0))
    # filigree scrolls on the front and back
    for y in (0.62, -0.62):
        gold.tube([(cx - 0.4, y, 0.55), (cx - 0.1, y * 1.04, 0.72), (cx + 0.25, y * 1.02, 0.6), (cx + 0.35, y, 0.4)], [0.025] * 4, sides=4)
    limb_tube(gold, -0.62, -0.2)
    blue.loft([arc_band(-0.56, 0.62, 0.62, 0.03, -40, 40, steps=8, n=LIMB_N), arc_band(-0.26, 0.62, 0.62, 0.03, -40, 40, steps=8, n=LIMB_N)])
    rivets(accent, [(*pt(a, 0.89, 0.85, 3.4, cx), 0.31) for a in (-60, -20, 20, 60, 100, 140)], 0.036)
    gold.bevel(width=0.01, angle=40)
    return [gold, blue, gems, accent]


def regal_vambrace():
    gold = Piece("Gold", "Foil", K_GOLD, collide="None")
    blue = Piece("Enamel", "Metal", K_BLUE, collide="None")
    gems = _slime_gems()
    accent = Piece("Accent", "Metal", K_STUD, collide="None")
    limb_tube(gold, -0.5, 0.44, 0.6, 0.59, mid=0.585)
    gold.loft([ring(-0.58, 0.72, 0.72, n=LIMB_N, seg=24), ring(-0.36, 0.62, 0.62, n=LIMB_N, seg=24)])
    blue.loft([arc_band(-0.3, 0.64, 0.62, 0.05, -50, 50, steps=10, n=LIMB_N), arc_band(0.36, 0.64, 0.62, 0.05, -50, 50, steps=10, n=LIMB_N)])
    gem(gems, accent, (0.68, 0, 0.04), 0.1, facing=(1, 0, 0))
    for z in (-0.2, 0.28):
        gold.tube([(0.67, -0.3, z), (0.69, 0, z + 0.06), (0.67, 0.3, z)], [0.022] * 3, sides=4)
    band(gold, 0.4, 0.48, 0.62, 0.62)
    rivets(accent, [(0.66, y, z) for y in (-0.36, 0.36) for z in (-0.26, 0.32)], 0.032)
    return [gold, blue, gems, accent]


def regal_belt():
    gold = Piece("Gold", "Foil", K_GOLD, collide="None")
    velvet = Piece("Fauld", "Fabric", K_VELVET, collide="None")
    gems = _slime_gems()
    accent = Piece("Accent", "Metal", K_STUD, collide="None")
    band(gold, -0.2, 0.2, 1.1, 0.62, n=10.0)
    for z in (-0.12, 0.12):
        gold.tube([(*pt(a, 1.13, 0.645, 10.0), z) for a in range(0, 361, 20)], [0.022] * 19, sides=4)
    # a velvet skirt hanging front and back, edged in gold
    for a0, a1 in ((40, 140), (220, 320)):
        velvet.loft([arc_band(-0.18, 1.12, 0.66, 0.04, a0, a1, steps=10, n=10.0), arc_band(-0.8, 1.18, 0.72, 0.04, a0 - 6, a1 + 6, steps=10, n=10.0)])
        gold.loft([arc_band(-0.84, 1.19, 0.73, 0.05, a0 - 6, a1 + 6, steps=10, n=10.0), arc_band(-0.78, 1.19, 0.73, 0.05, a0 - 6, a1 + 6, steps=10, n=10.0)])
    gem(gems, accent, (0, 0.66, 0), 0.15)
    return [gold, velvet, gems, accent]


def regal_cuisse():
    gold = Piece("Gold", "Foil", K_GOLD, collide="None")
    blue = Piece("Enamel", "Metal", K_BLUE, collide="None")
    gems = _slime_gems()
    accent = Piece("Accent", "Metal", K_STUD, collide="None")
    gold.loft([ring(-0.52, 0.58, 0.58, 0.57, n=LIMB_N, seg=24, ridge=0.03), ring(0.1, 0.585, 0.6, 0.57, n=LIMB_N, seg=24, ridge=0.05), ring(0.64, 0.59, 0.59, 0.58, n=LIMB_N, seg=24)])
    blue.loft([arc_band(-0.4, 0.615, 0.625, 0.04, 40, 140, steps=10, n=LIMB_N), arc_band(0.5, 0.615, 0.625, 0.04, 40, 140, steps=10, n=LIMB_N)])
    for z in (0.5, -0.4):
        gold.loft([arc_band(z - 0.03, 0.63, 0.64, 0.05, 36, 144, steps=10, n=LIMB_N), arc_band(z + 0.03, 0.63, 0.64, 0.05, 36, 144, steps=10, n=LIMB_N)])
    gold.ball(0.31, at=(0, 0.56, -0.64), squash=(1.05, 0.7, 1.0), subdiv=2)
    gold.ball(0.22, at=(0.34, 0.44, -0.64), squash=(0.45, 1.0, 1.2), subdiv=2)
    gem(gems, accent, (0, 0.76, -0.64), 0.11)
    rivets(accent, [(sx * 0.6, 0.0, z) for sx in (-1, 1) for z in (0.42, 0.14, -0.14)], 0.034)
    gold.bevel(width=0.01, angle=40)
    return [gold, blue, gems, accent]


def regal_greave():
    gold = Piece("Gold", "Foil", K_GOLD, collide="None")
    blue = Piece("Enamel", "Metal", K_BLUE, collide="None")
    accent = Piece("Accent", "Metal", K_STUD, collide="None")
    gold.loft([ring(-0.66, 0.58, 0.58, 0.57, n=LIMB_N, seg=24), ring(-0.2, 0.575, 0.61, 0.57, n=LIMB_N, seg=24, ridge=0.06),
               ring(0.3, 0.58, 0.63, 0.58, n=LIMB_N, seg=24, ridge=0.06), ring(0.58, 0.64, 0.64, 0.62, n=LIMB_N, seg=24)])
    blue.loft([arc_band(-0.5, 0.6, 0.63, 0.03, 60, 120, steps=6, n=LIMB_N), arc_band(0.44, 0.6, 0.65, 0.03, 60, 120, steps=6, n=LIMB_N)])
    # filigree: two scrolls climbing the shin
    for s in (-1, 1):
        gold.tube([(s * 0.25, 0.64, -0.55), (s * 0.4, 0.62, -0.25), (s * 0.28, 0.66, 0.05), (s * 0.4, 0.64, 0.35), (s * 0.3, 0.66, 0.52)], [0.022] * 5, sides=4)
    band(gold, 0.52, 0.62, 0.665, 0.665)
    band(gold, -0.66, -0.58, 0.61, 0.61)
    rivets(accent, [(sx * 0.6, 0.15, z) for sx in (-1, 1) for z in (0.38, -0.1, -0.5)], 0.034)
    gold.bevel(width=0.01, angle=40)
    return [gold, blue, accent]


def regal_sabaton():
    gold = Piece("Gold", "Foil", K_GOLD, collide="None")
    blue = Piece("Enamel", "Metal", K_BLUE, collide="None")
    soles = Piece("Sole", "Leather", (60, 40, 30), collide="None")
    gems = _slime_gems()
    accent = Piece("Accent", "Metal", K_STUD, collide="None")
    foot_shell(gold, toe=0.76)
    for y in (0.05, 0.24, 0.42):
        h = 0.28 - (y - 0.05) * 0.55
        blue.loft([ring_y(y - 0.025, 0.62 - y * 0.25, 0.04, h, flat_bottom=-0.05), ring_y(y + 0.025, 0.62 - y * 0.25, 0.04, h, flat_bottom=-0.05)])
    sole(soles)
    gem(gems, accent, (0, 0.46, 0.17), 0.07)
    gold.bevel(width=0.01, angle=40)
    return [gold, blue, soles, gems, accent]


# =============================================================================== King Gloop's Crown


def gloop_crown():
    """King Gloop's crown (enemies.king_slime), sized for a player's head."""
    gold = Piece("Crown", "Foil", (255, 196, 52), collide="None")
    gems = Piece("Gems", "SmoothPlastic", (220, 40, 70), collide="None")
    gems_blue = Piece("GemsBlue", "SmoothPlastic", (60, 200, 255), collide="None")
    velvet = Piece("Velvet", "Fabric", (150, 24, 44), collide="None")
    accent = Piece("Accent", "Foil", (255, 236, 160), collide="None")
    base, cr = 0.22, 0.66
    gold.loft([ring(base, cr, cr * 1.02, n=2.2, seg=28), ring(base + 0.4, cr * 1.08, cr * 1.1, n=2.2, seg=28)])
    gold.loft([ring(base + 0.33, cr * 1.13, cr * 1.15, n=2.2, seg=28), ring(base + 0.44, cr * 1.15, cr * 1.17, n=2.2, seg=28)])
    gold.loft([ring(base - 0.03, cr * 1.05, cr * 1.07, n=2.2, seg=28), ring(base + 0.07, cr * 1.06, cr * 1.08, n=2.2, seg=28)])
    for i in range(6):
        a = i / 6 * TAU + TAU / 12
        c, s = math.cos(a), math.sin(a)
        x, y = c * cr * 1.1, s * cr * 1.12
        side = (-s, c)
        half = 0.19
        gold.loft([[(x + side[0] * half, y + side[1] * half, base + 0.4), (x - side[0] * half, y - side[1] * half, base + 0.4), (x - c * 0.09, y - s * 0.09, base + 0.4)]],
                  tip=(x * 0.96, y * 0.96, base + 0.95))
        accent.ball(0.075, at=(x * 0.96, y * 0.96, base + 0.98), subdiv=1)
        g = gems if i % 2 == 0 else gems_blue
        ga = a + TAU / 12
        g.ball(0.1, at=(math.cos(ga) * cr * 1.11, math.sin(ga) * cr * 1.13, base + 0.2), squash=(1, 0.55, 1.15), subdiv=1)
    dome(velvet, 0, 0, base + 0.36, cr * 1.03, cr * 1.05, 0.32, rings=5, seg=20, n=2.0)
    accent.ball(0.09, at=(0, 0, base + 0.7), subdiv=1)
    gold.bevel(width=0.012, angle=35)
    return [gold, gems, gems_blue, velvet, accent]


# ------------------------------------------------------------------------------- registry


def _set(item_head, head_fn, item_body, torso_fn, upper_arm_fn, lower_arm_fn, item_legs, belt_fn, thigh_fn, item_boots, shin_fn, foot_fn):
    return {
        f"{item_head}_Head": lambda: _fit(head_fn(), "Head", "Head"),
        f"{item_body}_UpperTorso": lambda: _fit(torso_fn(), "UpperTorso", "UpperTorso"),
        **_limb(item_body, "UpperArm", upper_arm_fn),
        **_limb(item_body, "LowerArm", lower_arm_fn),
        f"{item_legs}_LowerTorso": lambda: _fit(belt_fn(), "LowerTorso", "LowerTorso"),
        **_limb(item_legs, "UpperLeg", thigh_fn),
        **_limb(item_boots, "LowerLeg", shin_fn),
        **_limb(item_boots, "Foot", foot_fn),
    }


MODELS = {
    **_set("WardenHood", warden_hood, "WardenJerkin", warden_jerkin_torso, warden_shoulder, warden_bracer,
           "WardenLeggings", warden_belt, warden_legging, "WardenBoots", warden_boot_shaft, warden_boot_foot),
    **_set("GelsteelHelm", gelsteel_helm, "GelsteelCuirass", gelsteel_cuirass_torso, gelsteel_pauldron, gelsteel_vambrace,
           "GelsteelGreaves", gelsteel_belt, gelsteel_cuisse, "GelsteelSabatons", gelsteel_greave, gelsteel_sabaton),
    **_set("GuardBarbute", guard_barbute, "GuardBreastplate", guard_breastplate_torso, guard_pauldron, guard_vambrace,
           "GuardTassets", guard_tassets, guard_cuisse, "GuardSabatons", guard_greave, guard_sabaton),
    **_set("RegalHelm", regal_helm, "RegalMantle", regal_mantle_torso, regal_pauldron, regal_vambrace,
           "RegalGreaves", regal_belt, regal_cuisse, "RegalBoots", regal_greave, regal_sabaton),
    "GloopCrown_Head": lambda: _fit(gloop_crown(), "Head", "Head"),
}

SETS = {
    "Warden": ["WardenHood", "WardenJerkin", "WardenLeggings", "WardenBoots"],
    "Gelsteel": ["GelsteelHelm", "GelsteelCuirass", "GelsteelGreaves", "GelsteelSabatons"],
    "Royal Guard": ["GuardBarbute", "GuardBreastplate", "GuardTassets", "GuardSabatons"],
    "Regalia": ["RegalHelm", "RegalMantle", "RegalGreaves", "RegalBoots"],
    "Crown": ["GloopCrown"],
}
