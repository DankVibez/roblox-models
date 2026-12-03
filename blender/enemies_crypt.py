"""Sunken Crypt's enemies and boss, and the boss's trophy hat.

Each enemy is one model fitted to its invisible physics part ("Root"), modelled at that part's size
(ROOT) with the origin at its centre: +X its right, +Y the front, +Z up. Parts that move are their
own pieces (LegL, LegR, ArmL, ArmR, Head, Jaw, ClawL, ClawR, Lid, Tail); more colours on a limb go
in pieces named after it (ArmR_Cutlass moves with ArmR). PIVOTS has each moving part's joint, in
Roblox axes from the box's centre. The piece that flushes in a wind-up is named Gel.
"""

import math

from mathutils import Matrix, Vector

from armor import _fit as _fit_armor
from dungeon_crypt import (
    BARNACLE,
    BONE,
    GHOST,
    GOLD,
    KELP,
    STONE,
    T,
    TAU,
    VERDIGRIS,
    WAVE_SMALL,
    barnacle,
    barnacles,
    bone_stick,
    cbox,
    coin,
    ghost_flame,
    hoop,
    lancet,
    lathe,
    link_chain,
    ngon,
    put,
    rect,
    relief_skull,
    ribbon,
    slab,
    sweep,
    bar,
    torus,
    tricorne,
    waves,
)
from lowpoly import Piece, rng_for

# the root part sizes, Roblox axes (X, Y height, Z depth)
ROOT = {
    "DrownedBones": (3.0, 5.4, 2.4),
    "BarnacleCrab": (5.2, 3.2, 4.2),
    "Tidecaller": (3.2, 5.6, 3.0),
    "DrownedWisp": (3.2, 4.2, 3.2),
    "GildedMimic": (3.6, 3.0, 2.8),
    "AdmiralBarnacle": (9.0, 13.0, 7.0),
}

NAVY = (38, 56, 92)
NAVY_DARK = (26, 38, 64)

# each moving part's joint, in Roblox axes (x right, y up, z back) from the root box's centre
PIVOTS = {
    "DrownedBones": {
        "LegL": (-0.42, -0.95, 0.0),
        "LegR": (0.42, -0.95, 0.0),
        "ArmL": (-0.86, 0.42, 0.0),
        "ArmR": (0.86, 0.42, 0.0),
        "Head": (0.0, 0.75, 0.0),
        "Jaw": (0.0, 1.3, 0.0),
    },
    "BarnacleCrab": {
        "LegL": (-1.3, -0.75, 0.1),
        "LegR": (1.3, -0.75, 0.1),
        "ClawL": (-1.15, -0.6, -0.8),
        "ClawR": (1.15, -0.6, -0.8),
    },
    "Tidecaller": {
        "ArmL": (-0.72, 0.72, 0.0),
        "ArmR": (0.72, 0.72, 0.0),
        "Head": (0.0, 1.0, 0.0),
    },
    "DrownedWisp": {
        "ArmL": (-0.8, -0.15, -0.3),
        "ArmR": (0.8, -0.15, -0.3),
        "Lid": (0.0, 1.03, 1.15),
        "Tail": (0.0, -1.1, 0.0),
    },
    "GildedMimic": {
        "LegL": (-0.75, -0.65, 0.0),
        "LegR": (0.75, -0.65, 0.0),
        "Lid": (0.0, 0.42, 0.98),
    },
    "AdmiralBarnacle": {
        "LegL": (-1.15, -2.6, -0.05),
        "LegR": (1.15, -2.6, -0.05),
        "ArmL": (-2.65, 1.7, 0.0),
        "ArmR": (2.65, 1.7, 0.0),
        "Head": (0.0, 2.9, 0.0),
        "Jaw": (0.0, 3.7, -0.2),
    },
}


def P(name, material, color, **kw):
    return Piece(name, material, color, collide="None", **kw)


def skull_head(bone, sock, m, seg=12, teeth=5, brow=(0.0, 0.0)):
    """A big cartoon skull, about 1 wide, facing +Y: round orbits with dark sockets, cheekbones, a row
    of upper teeth. `brow` lifts the left and right brows (positive: raised outside)."""
    with put(m, bone, sock):
        lathe(bone, [(0.3, -0.2), (0.46, -0.03), (0.51, 0.18), (0.46, 0.38), (0.28, 0.54)], at=(0, -0.05, 0), seg=seg, squash=(1.0, 1.08), spin=0.13, tip=0.6)
        bone.loft([[(-w, 0.0, z), (w, 0.0, z), (w * 0.9, y, z), (0, y + 0.03, z), (-w * 0.9, y, z)] for z, w, y in ((-0.42, 0.22, 0.42), (-0.3, 0.27, 0.45), (-0.16, 0.38, 0.46), (0.0, 0.42, 0.45), (0.22, 0.4, 0.43))])
        for s in (-1, 1):
            bone.tube([(s * 0.26, 0.46, -0.16), (s * 0.43, 0.3, -0.1), (s * 0.49, 0.02, -0.06)], [0.06, 0.085, 0.06], sides=5)
            torus(bone, 0.165, 0.05, at=(s * 0.2, 0.45, 0.06), rot=(90, 0, s * -14), seg=9, sides=4, squash=(1.0, 1.0))
            lathe(sock, [(0.16, -0.12), (0.16, 0.0)], at=(s * 0.2, 0.46, 0.06), rot=(-90, 0, s * -14), seg=9)
            lift = brow[0 if s < 0 else 1]
            bone.loft([[(s * 0.04, 0.38, 0.2), (s * 0.4, 0.34, 0.2 + lift), (s * 0.4, 0.34, 0.32 + lift), (s * 0.04, 0.38, 0.3)], [(s * 0.06, 0.54, 0.19), (s * 0.37, 0.47, 0.2 + lift), (s * 0.35, 0.44, 0.29 + lift), (s * 0.07, 0.49, 0.27)]])
        slab(sock, [(0.0, -0.06), (0.075, -0.2), (0.02, -0.18), (0, -0.2), (-0.02, -0.18), (-0.075, -0.2)], 0.3, 0.505)
        for i in range(teeth):
            x = (i - (teeth - 1) / 2) * 0.1
            bone.box((0.085, 0.09, 0.13 - 0.015 * abs(i - (teeth - 1) / 2)), at=(x, 0.41 - abs(x) * 0.12, -0.46), rot=(0, 0, -x * 60))


def jaw_bone(bone, m, teeth=5):
    """The lower jaw that goes with skull_head: a U of bone with teeth, its hinge at the ears."""
    with put(m, bone):
        bone.tube([(-0.37, -0.02, -0.16), (-0.35, 0.08, -0.46), (-0.24, 0.36, -0.62), (0, 0.45, -0.64), (0.24, 0.36, -0.62), (0.35, 0.08, -0.46), (0.37, -0.02, -0.16)], [0.07, 0.085, 0.1, 0.115, 0.1, 0.085, 0.07], sides=6)
        for i in range(teeth):
            x = (i - (teeth - 1) / 2) * 0.105
            bone.box((0.085, 0.08, 0.14), at=(x, 0.42 - abs(x) * 0.3, -0.54), rot=(0, 0, -x * 80))


def oval(z, hx, hy, cx=0.0, cy=0.0, seg=12, spin=0.0):
    return [(cx + math.cos(k / seg * TAU + spin) * hx, cy + math.sin(k / seg * TAU + spin) * hy, z) for k in range(seg)]


# =============================================================================== Drowned Bones


def drowned_bones():
    """A goofy waterlogged skeleton sailor: seaweed hair, bandana, striped shirt rag, barnacle eye
    patch, a peg leg and a rusty cutlass."""
    rng = rng_for("DrownedBones")
    gel = P("Gel", "SmoothPlastic", (232, 224, 200))
    stripes = P("Stripes", "Fabric", (44, 74, 120))
    legl = P("LegL", "SmoothPlastic", BONE)
    legr = P("LegR", "Wood", (112, 80, 56))
    arml = P("ArmL", "SmoothPlastic", BONE)
    armr = P("ArmR", "SmoothPlastic", BONE)
    blade = P("ArmR_Cutlass", "CorrodedMetal", (150, 104, 78))
    head = P("Head", "SmoothPlastic", BONE)
    bandana = P("Head_Bandana", "Fabric", (134, 30, 42))
    hair = P("Head_Hair", "LeafyGrass", KELP)
    eyes = P("Head_Eyes", "Neon", GHOST)
    jaw = P("Jaw", "SmoothPlastic", BONE)

    # pelvis, spine, a pair of loose ribs under the shirt
    gel.loft([oval(-1.22, 0.2, 0.16, seg=8), oval(-1.0, 0.5, 0.3, seg=8), oval(-0.78, 0.56, 0.32, seg=8), oval(-0.66, 0.3, 0.22, seg=8)])
    for z in (-0.62, -0.42, -0.22):
        lathe(gel, [(0.13, z), (0.19, z + 0.09), (0.13, z + 0.18)], seg=7)
    for s in (-1, 1):
        gel.tube([(s * 0.06, -0.16, -0.16), (s * 0.5, -0.12, -0.2), (s * 0.56, 0.2, -0.3), (s * 0.24, 0.4, -0.36)], [0.08, 0.09, 0.09, 0.05], sides=5)
    # the shirt: cream with navy hoops, its hem torn to rags
    rows = [(-0.1, 0.72, 0.48), (0.12, 0.74, 0.5), (0.34, 0.78, 0.52), (0.52, 0.76, 0.48), (0.66, 0.42, 0.32)]
    gel.loft([oval(z, hx, hy, seg=14) for z, hx, hy in rows])
    for z0, z1, a, b in ((-0.06, 0.06, 0.76, 0.52), (0.18, 0.3, 0.79, 0.54), (0.42, 0.53, 0.8, 0.53)):
        hoop(stripes, [oval(z0, a, b, seg=14), oval(z1, a + 0.01, b + 0.01, seg=14), oval(z1, a - 0.2, b - 0.2, seg=14), oval(z0, a - 0.2, b - 0.2, seg=14)])
    for k in range(9):
        a = k / 9 * TAU + 0.2
        c, s = math.cos(a), math.sin(a)
        ln = (0.34, 0.62, 0.2, 0.5, 0.28, 0.66, 0.4, 0.24, 0.56)[k]
        w = 0.23
        p = stripes if k % 2 else gel
        tx, ty = -s, c
        out = [(c * 0.73 + tx * w, s * 0.49 + ty * w), (c * 0.73 - tx * w, s * 0.49 - ty * w), (c * 0.6 - tx * w, s * 0.38 - ty * w), (c * 0.6 + tx * w, s * 0.38 + ty * w)]
        p.loft([[(x, y, -0.04) for x, y in out], [(x * 1.03, y * 1.03, -0.12 - ln * 0.4) for x, y in out]], tip=(c * 0.72 + tx * 0.1, s * 0.48 + ty * 0.1, -0.14 - ln))
    # collar bones, neck, a knotted neckerchief of stripes
    lathe(gel, [(0.17, 0.6), (0.14, 0.72), (0.18, 0.8)], seg=7)
    for s in (-1, 1):
        gel.ball(0.2, at=(s * 0.8, 0, 0.45), squash=(1, 0.9, 0.9), subdiv=1)
        stripes.loft([[(s * 0.04, 0.42, 0.55), (s * 0.2, 0.46, 0.5), (s * 0.16, 0.36, 0.62)], [(s * 0.1, 0.56, 0.22), (s * 0.34, 0.52, 0.16), (s * 0.24, 0.48, 0.3)]])
    stripes.ball(0.12, at=(0, 0.5, 0.52), subdiv=1)
    barnacles(gel, [((-0.62, 0.22, 0.6), (-0.4, 0.2, 1))], rng, size=0.15, count=3, spread=0.2)

    # left leg: bone, with a floppy bare foot
    x = -0.42
    bone_stick(legl, (x, 0, -0.98), (x - 0.04, 0.06, -1.72), 0.15, sides=6)
    legl.ball(0.19, at=(x - 0.04, 0.1, -1.76), squash=(1, 1.1, 1), subdiv=1)
    bone_stick(legl, (x - 0.04, 0.04, -1.84), (x - 0.06, 0, -2.45), 0.13, sides=6)
    legl.tube([(x - 0.12, 0.0, -1.9), (x - 0.2, -0.02, -2.2), (x - 0.12, 0.0, -2.44)], [0.06, 0.06, 0.06], sides=4)
    legl.loft([[(x - 0.2, -0.26, -2.7), (x + 0.1, -0.26, -2.7), (x + 0.06, -0.22, -2.42), (x - 0.16, -0.22, -2.42)], [(x - 0.3, 0.32, -2.7), (x + 0.16, 0.32, -2.7), (x + 0.12, 0.26, -2.5), (x - 0.24, 0.26, -2.5)]])
    for i, dx in enumerate((-0.24, -0.07, 0.1)):
        legl.tube([(x + dx, 0.26, -2.6), (x + dx * 1.2, 0.5, -2.56), (x + dx * 1.3, 0.66, -2.64)], [0.085, 0.085, 0.06], sides=5)
    # right leg: a peg, with a bound cup at the knee
    x = 0.42
    legr.tube([(x, 0, -0.92), (x, 0.0, -1.5)], [0.16, 0.2], sides=7)
    lathe(legr, [(0.2, -1.95), (0.33, -1.8), (0.36, -1.5), (0.3, -1.44)], at=(x, 0, 0), seg=8)
    lathe(legr, [(0.15, -2.7), (0.17, -2.6), (0.11, -2.5), (0.14, -2.1), (0.19, -1.9)], at=(x, 0, 0), seg=7)
    for z in (-1.56, -1.74):
        torus(legr, 0.34, 0.045, at=(x, 0, z), seg=8, sides=3)

    # left arm: elbow out, hand up in a cheery wave
    sh = (-0.86, 0, 0.42)
    bone_stick(arml, sh, (-1.22, -0.12, -0.28), 0.12, sides=6)
    arml.ball(0.15, at=(-1.23, -0.12, -0.34), subdiv=1)
    bone_stick(arml, (-1.25, -0.06, -0.32), (-1.36, 0.34, 0.3), 0.1, sides=6)
    arml.tube([(-1.16, -0.02, -0.28), (-1.22, 0.2, 0.04), (-1.28, 0.34, 0.28)], [0.05, 0.05, 0.05], sides=4)
    arml.loft([[(-1.48, 0.28, 0.28), (-1.24, 0.28, 0.28), (-1.24, 0.44, 0.28), (-1.48, 0.44, 0.28)], [(-1.56, 0.32, 0.52), (-1.2, 0.32, 0.52), (-1.2, 0.46, 0.52), (-1.56, 0.46, 0.52)]])
    for k, (dx, fl) in enumerate(((-0.16, 0.3), (-0.05, 0.36), (0.06, 0.36), (0.16, 0.28))):
        arml.tube([(-1.38 + dx, 0.39, 0.5), (-1.38 + dx * 1.6, 0.42, 0.5 + fl * 0.6), (-1.38 + dx * 2.0, 0.5, 0.5 + fl)], [0.065, 0.06, 0.04], sides=4)
    arml.tube([(-1.24, 0.38, 0.36), (-1.06, 0.46, 0.5), (-1.0, 0.5, 0.64)], [0.07, 0.065, 0.045], sides=4)
    # right arm: fist round the cutlass
    sh = (0.86, 0, 0.42)
    bone_stick(armr, sh, (1.2, -0.1, -0.3), 0.12, sides=6)
    armr.ball(0.15, at=(1.21, -0.1, -0.34), subdiv=1)
    bone_stick(armr, (1.22, -0.04, -0.36), (1.3, 0.66, -0.52), 0.1, sides=6)
    armr.tube([(1.1, 0.0, -0.4), (1.14, 0.3, -0.52), (1.2, 0.6, -0.56)], [0.05, 0.05, 0.05], sides=4)
    armr.loft([[(1.14, 0.66, -0.68), (1.46, 0.66, -0.68), (1.46, 0.66, -0.36), (1.14, 0.66, -0.36)], [(1.12, 0.94, -0.7), (1.48, 0.94, -0.7), (1.48, 0.94, -0.34), (1.12, 0.94, -0.34)]])
    for k in range(4):
        armr.box((0.14, 0.12, 0.1), at=(1.1, 0.72 + 0.0 * k, -0.64 + 0.085 * k), rot=(0, 0, 0))
    with put(T(1.3, 0.82, -0.5, rot=(-14, 6, -42)), blade):
        blade.tube([(0, 0, -0.42), (0, 0, 0.3)], [0.09, 0.09], sides=6)
        lathe(blade, [(0.1, -0.56), (0.15, -0.48), (0.1, -0.4)], seg=6)
        # shell guard and knuckle bow
        lathe(blade, [(0.1, 0.22), (0.32, 0.26), (0.28, 0.36), (0.1, 0.4)], seg=8, squash=(0.8, 1.25))
        blade.tube([(0, 0.34, 0.3), (0, 0.42, 0.0), (0, 0.3, -0.36), (0, 0.04, -0.48)], [0.05, 0.06, 0.06, 0.05], sides=4)
        # a broad curved blade with a notch bitten out
        line = [(-0.13, 0.34), (-0.2, 0.9), (-0.16, 1.4), (0.02, 1.85), (0.42, 2.25), (0.4, 1.72), (0.24, 1.5), (0.3, 1.36), (0.22, 1.1), (0.16, 0.34)]
        mid = [(0.0, 0.34), (-0.02, 0.9), (0.02, 1.4), (0.14, 1.8), (0.42, 2.25), (0.3, 1.72), (0.12, 1.5), (0.14, 1.36), (0.1, 1.1), (0.06, 0.34)]
        blade.loft([[(-0.065, y, z) for y, z in mid], [(0.0, y, z) for y, z in line], [(0.065, y, z) for y, z in mid]])

    # head
    hm = T(0, 0.02, 1.58, rot=(0, 0, 0), s=1.52)
    skull_head(head, bandana, hm, brow=(0.02, 0.1))
    with put(hm, head, bandana, hair, eyes):
        # the glowing eye, and the barnacle patch over the other, on its strap
        lathe(eyes, [(0.085, -0.02), (0.07, 0.035)], at=(0.2, 0.47, 0.06), rot=(-90, 0, -14), seg=8)
        rs = rng_for("DrownedBonesPatch")
        for dx, dz, r in ((0, 0, 0.13), (0.11, 0.06, 0.08), (-0.1, 0.07, 0.09), (0.02, -0.12, 0.085), (-0.1, -0.09, 0.065)):
            barnacle(head, (-0.2 + dx, 0.47, 0.06 + dz), (-0.2 + dx, 1, dz), r, rs, seg=6)
        # bandana over the crown, knotted at the back on the right
        bandana.loft([oval(0.28, 0.515, 0.555, cy=-0.05, seg=14), oval(0.36, 0.53, 0.57, cy=-0.05, seg=14), oval(0.5, 0.44, 0.47, cy=-0.06, seg=14), oval(0.62, 0.24, 0.26, cy=-0.06, seg=14)], tip=(0, -0.06, 0.66))
        hoop(bandana, [oval(0.25, 0.535, 0.575, cy=-0.05, seg=14), oval(0.37, 0.56, 0.6, cy=-0.05, seg=14), oval(0.4, 0.48, 0.52, cy=-0.05, seg=14), oval(0.25, 0.44, 0.48, cy=-0.05, seg=14)])
        bandana.ball(0.11, at=(0.36, -0.5, 0.3), subdiv=1)
        for dx, dz, l in ((0.1, -0.02, 0.42), (-0.06, -0.1, 0.36)):
            ribbon(bandana, [(0.38, -0.54, 0.3), (0.42 + dx, -0.66, 0.2 + dz), (0.42 + dx * 2.2, -0.7, 0.2 + dz - l * 0.6)], [0.07, 0.14, 0.1], (0.6, -0.5, 0.6), 0.03, tip=False)
        # the patch's strap
        bandana.tube([(-0.36, 0.44, 0.15), (-0.5, 0.2, 0.22), (-0.54, -0.1, 0.3)], [0.03, 0.03, 0.03], sides=4)
        # seaweed hair hanging from under the bandana
        for k, (a, ln, w) in enumerate(((200, 0.85, 0.15), (222, 0.62, 0.16), (244, 1.0, 0.17), (266, 0.72, 0.16), (288, 0.95, 0.17), (312, 0.6, 0.15), (338, 0.8, 0.15), (178, 0.5, 0.12), (2, 0.46, 0.12))):
            r = math.radians(a)
            c, s = math.cos(r), math.sin(r)
            pts = [(c * 0.5, -0.05 + s * 0.53, 0.3), (c * 0.6, -0.05 + s * 0.62, 0.1), (c * 0.56 + 0.06 * (k % 2), -0.05 + s * 0.6, 0.3 - ln * 0.55), (c * 0.62, -0.05 + s * 0.66, 0.3 - ln)]
            ribbon(hair, pts, [w * 0.8, w * 1.1, w * 0.9, 0.02], (-s, c, 0), 0.05)
        # one lock across the forehead
        ribbon(hair, [(0.1, 0.5, 0.34), (0.2, 0.6, 0.28), (0.36, 0.55, 0.12), (0.42, 0.5, -0.06)], [0.08, 0.1, 0.07, 0.02], (0.8, 0.0, 0.5), 0.04)
    jaw_bone(jaw, hm)
    return [gel, stripes, legl, legr, arml, armr, blade, head, bandana, hair, eyes, jaw]


# =============================================================================== Barnacle Crab


def barnacle_crab():
    """A crab that moved into a chunk of the crypt: a carved skull and a lancet for a front, barnacles
    all over, and the crypt's own candle still burning on top."""
    rng = rng_for("BarnacleCrab")
    red = (206, 92, 66)
    gel = P("Gel", "SmoothPlastic", red)
    shell = P("Shell", "Slate", STONE)
    trim = P("ShellTrim", "Limestone", (150, 162, 160))
    barn = P("Barnacles", "Limestone", BARNACLE)
    wax = P("Candle", "SmoothPlastic", (214, 220, 206))
    flame = P("Flame", "Neon", GHOST)
    clawl = P("ClawL", "SmoothPlastic", (216, 100, 70))
    clawr = P("ClawR", "SmoothPlastic", (216, 100, 70))
    legl = P("LegL", "SmoothPlastic", (186, 78, 60))
    legr = P("LegR", "SmoothPlastic", (186, 78, 60))
    eyes = P("Eyes", "SmoothPlastic", (250, 250, 244))
    dark = P("Pupils", "SmoothPlastic", (24, 26, 34))

    # the body: a wide flattened bun with a lip, and a pale mouth plate
    gel.loft([oval(-1.18, 0.9, 0.8, cy=0.05, seg=16), oval(-1.0, 1.4, 1.2, cy=0.06, seg=16), oval(-0.72, 1.72, 1.5, cy=0.08, seg=16), oval(-0.45, 1.66, 1.46, cy=0.06, seg=16), oval(-0.28, 1.3, 1.15, seg=16)])
    for k in range(7):  # knobs round the lip
        a = math.radians(20 + k * 23.3)
        gel.ball(0.15, at=(math.cos(a) * 1.68, 0.08 + math.sin(a) * 1.46, -0.6), subdiv=1)
    # eyes on stalks: one droops
    for s, top, lean in ((-1, 0.62, 0.0), (1, 0.4, 0.16)):
        base, tip = (s * 0.42, 1.25, -0.42), (s * (0.56 + lean), 1.62 + lean * 0.3, top)
        gel.tube([base, (s * 0.46, 1.5, (top - 0.42) / 2), tip], [0.17, 0.14, 0.15], sides=7)
        eyes.ball(0.29, at=(tip[0], tip[1], top + 0.18), subdiv=2)
        gel.loft([[(tip[0] + math.cos(a) * r * 0.31, tip[1] + math.sin(a) * r * 0.31, top + z) for a in [k / 9 * TAU for k in range(9)]] for r, z in ((1.02, 0.22), (1.06, 0.3), (0.72, 0.46))], tip=(tip[0], tip[1], top + 0.51))  # heavy lid
        lathe(dark, [(0.12, -0.03), (0.1, 0.03)], at=(tip[0] - s * 0.04, tip[1] + 0.275, top + 0.13), rot=(-90, 0, 0), seg=8)
    # a grumpy mouth with two little pincers
    dark.loft([[(x, y, z) for x, z in ((-0.4, -0.72), (0.4, -0.72), (0.3, -0.92), (-0.3, -0.92))] for y in (1.3, 1.6)])
    for s in (-1, 1):
        gel.tube([(s * 0.42, 1.42, -0.86), (s * 0.34, 1.68, -0.94), (s * 0.12, 1.74, -0.84)], [0.12, 0.11, 0.04], sides=5)
        eyes.loft([[(s * 0.2 - 0.06, 1.58, -0.71), (s * 0.2 + 0.06, 1.58, -0.71), (s * 0.2 + 0.06, 1.66, -0.71), (s * 0.2 - 0.06, 1.66, -0.71)]], tip=(s * 0.2, 1.62, -0.84))

    # the shell: courses of crypt stone, tipped back, with a lancet front and a broken cornice
    with put(T(0, -0.15, -0.34, rot=(6, -3, 0)), shell, trim, barn, wax, flame, dark):
        cbox(shell, (3.1, 2.5, 0.56), at=(0, 0, 0.16), c=0.1, jit=0.03, rng=rng)
        for x, w in ((-0.98, 1.05), (0.98, 1.05)):
            cbox(shell, (w, 2.25, 0.72), at=(x, -0.02, 0.78), c=0.1, jit=0.03, rng=rng)
        cbox(shell, (1.1, 1.8, 0.8), at=(0, -0.2, 0.8), c=0.08)
        cbox(shell, (1.5, 2.1, 0.5), at=(-0.62, -0.05, 1.36), c=0.1, rot=(0, 2, 3), jit=0.03, rng=rng)
        cbox(shell, (1.0, 1.9, 0.44), at=(0.75, -0.1, 1.3), c=0.1, rot=(0, -5, -4), jit=0.03, rng=rng)
        cbox(shell, (0.8, 0.9, 0.4), at=(-0.75, -0.4, 1.78), c=0.09, rot=(4, 6, 24), jit=0.03, rng=rng)
        # lancet with a skull, a cornice, corner shafts
        sweep(trim, [(-0.5, 0.42)] + lancet(0.5, 0.82, 0.8, 3) + [(0.5, 0.42)], bar(-0.06, 0.2, 0.7, 1.34, 0.06))
        relief_skull(trim, dark, T(0, 0.74, 0.82, s=0.72), y0=-0.1, depth=0.34)
        for s in (-1, 1):
            lathe(trim, [(0.24, 0.3), (0.18, 0.5), (0.18, 1.05), (0.24, 1.16)], at=(s * 1.42, 1.05, 0), seg=7)
        trim.loft([[(x, y * 1.0, z) for x, y in ((-1.62, 1.14), (-1.62, -1.2), (1.0, -1.2), (1.1, 1.14))] for z in (1.1, 1.2)])
        waves(trim, -1.3, 1.3, 0.06, 0.34, 1.2, 1.31, 5)
        # candle and its drips
        lathe(wax, [(0.4, 1.46), (0.34, 1.54), (0.24, 1.62), (0.22, 2.02), (0.12, 2.0)], at=(0.62, -0.1, 0), seg=8, tip=1.94)
        for a, ln in ((0.6, 0.36), (2.4, 0.26), (4.2, 0.42)):
            wax.tube([(0.62 + math.cos(a) * 0.22, -0.1 + math.sin(a) * 0.22, 2.02), (0.62 + math.cos(a) * 0.25, -0.1 + math.sin(a) * 0.25, 2.02 - ln)], [0.05, 0.085], sides=5)
        ghost_flame(flame, None, (0.62, -0.1, 1.94), s=0.42, licks=1, seg=6)
        barnacles(barn, [((-1.2, 1.12, 0.8), (-0.2, 1, 0.2)), ((1.52, 0.2, 0.75), (1, 0, 0.2)), ((-1.52, -0.3, 0.8), (-1, 0, 0.2)), ((-0.9, -0.2, 1.62), (0, 0, 1)), ((0.4, -1.15, 0.8), (0, -1, 0.2)), ((-0.9, -1.15, 1.2), (0, -1, 0.2)), ((1.1, 1.15, 0.32), (0.1, 1, 0))], rng, size=0.2, count=4, spread=0.34)
    barnacles(barn, [((-1.2, 0.9, -0.36), (-0.4, 0.5, 1)), ((1.3, -0.5, -0.36), (0.6, -0.4, 1))], rng, size=0.16, count=3, spread=0.25)

    # legs: three a side in one piece, chunky and pointed
    for s, leg in ((-1, legl), (1, legr)):
        for y0, y1, r in ((0.5, 0.75, 0.2), (-0.15, -0.2, 0.21), (-0.75, -1.15, 0.19)):
            leg.tube([(s * 1.2, y0, -0.75), (s * 1.75, (y0 + y1) / 2, -0.42), (s * 2.12, y1, -0.5)], [r, r * 1.15, r * 1.05], sides=6)
            leg.ball(r * 1.15, at=(s * 2.12, y1, -0.52), subdiv=1)
            leg.tube([(s * 2.1, y1, -0.5), (s * 2.4, y1 * 1.05, -1.05)], [r * 0.95, r * 0.8], sides=6, tip=(s * 2.3, y1 * 1.08, -1.6))
    # claws: big mitts held up, one open wide
    for s, claw, gape in ((-1, clawl, 34), (1, clawr, 16)):
        claw.tube([(s * 1.15, 0.8, -0.6), (s * 1.75, 1.15, -0.62), (s * 2.0, 1.2, -0.35)], [0.25, 0.3, 0.26], sides=7)
        # local +Y runs up the claw, +Z towards the other one (the thumb's side)
        up = Vector((s * 0.12, 0.38, 0.9)).normalized()
        z = Vector((-s, 0.0, 0.0))
        z = (z - up * z.dot(up)).normalized()
        x = up.cross(z)
        m = Matrix(((x.x, up.x, z.x, s * 2.02), (x.y, up.y, z.y, 1.2), (x.z, up.z, z.z, -0.3), (0, 0, 0, 1)))
        with put(m, claw):
            claw.loft([[(px * w, y, pz * h) for px, pz in ((-0.4, -0.35), (0, -0.52), (0.4, -0.35), (0.48, 0.05), (0.36, 0.4), (0, 0.5), (-0.36, 0.4), (-0.48, 0.05))] for y, w, h in ((-0.1, 0.5, 0.5), (0.15, 1.0, 0.95), (0.55, 1.1, 1.12), (0.85, 0.85, 0.9))])
            # the fixed finger, curving in, with teeth
            claw.loft([[(px * w, y, pz * h + dz) for px, pz in ((-0.38, 0.2), (-0.26, -0.3), (0.26, -0.3), (0.38, 0.2))] for y, w, h, dz in ((0.7, 1.05, 1.0, -0.2), (1.15, 0.82, 0.85, -0.22), (1.55, 0.5, 0.55, -0.1))], tip=(0, 1.9, 0.16))
            for y in (1.05, 1.35):
                lathe(claw, [(0.12, 0)], at=(0, y, -0.06), seg=5, tip=0.18)
            with put(T(0, 0.75, 0.22, rot=(gape, 0, 0)), claw):
                claw.loft([[(px * w, y, pz * h + dz) for px, pz in ((-0.34, -0.12), (0.34, -0.12), (0.26, 0.3), (-0.26, 0.3))] for y, w, h, dz in ((-0.1, 1.05, 1.0, 0.0), (0.4, 0.85, 0.85, 0.04), (0.8, 0.45, 0.5, 0.0))], tip=(0, 1.1, -0.18))
                for y in (0.3, 0.58):
                    lathe(claw, [(0.1, 0)], at=(0, y, -0.06), rot=(180, 0, 0), seg=5, tip=0.16)
            for pz, py in ((-0.5, 0.35), (-0.5, 0.75)):  # spikes down the outer edge
                lathe(claw, [(0.14, -0.06)], at=(0, py, pz), rot=(180, 0, 0), seg=5, tip=0.22)
            lathe(claw, [(0.16, -0.06), (0.1, 0.1)], at=(0.42, 0.5, 0.0), rot=(0, 90, 0), seg=6)
    return [gel, shell, trim, barn, wax, flame, clawl, clawr, legl, legr, eyes, dark]


# =============================================================================== Tidecaller


def tidecaller():
    """A drowned priest: fluted robe under a fishnet, a mantle of kelp, a conch for a mitre, and a
    whalebone staff cradling an orb of glowing water. He sings through everything."""
    gel = P("Gel", "Fabric", (38, 82, 88))
    kelp = P("Kelp", "LeafyGrass", (70, 126, 82))
    net = P("Net", "Fabric", (186, 160, 112))
    trim = P("Trim", "Metal", GOLD, variant="Gold")
    arml = P("ArmL", "Fabric", (48, 98, 102))
    handl = P("ArmL_Hand", "SmoothPlastic", (164, 194, 180))
    armr = P("ArmR", "Fabric", (48, 98, 102))
    staff = P("ArmR_Staff", "SmoothPlastic", (186, 200, 182))
    orb = P("ArmR_Orb", "Neon", (90, 190, 255), transparency=0.1, neon_light={"range": 10, "brightness": 1.0})
    head = P("Head", "SmoothPlastic", (164, 194, 180))
    eyes = P("Head_Eyes", "Neon", GHOST)
    mitre = P("Head_Mitre", "SmoothPlastic", (240, 196, 168))

    rows = [(-2.75, 1.3, 1.22, 0.1), (-2.45, 1.24, 1.16, 0.1), (-1.5, 0.98, 0.9, 0.07), (-0.5, 0.76, 0.66, 0.03), (0.35, 0.8, 0.62, 0.0), (0.8, 0.72, 0.52, 0.0), (1.05, 0.36, 0.32, 0.0)]

    def robe(z):
        """The robe's half width and depth at height z."""
        for (z0, a0, b0, _), (z1, a1, b1, _) in zip(rows, rows[1:]):
            if z0 <= z <= z1:
                t = (z - z0) / (z1 - z0)
                return a0 + (a1 - a0) * t, b0 + (b1 - b0) * t
        return rows[0][1:3] if z < 0 else rows[-1][1:3]

    seg = 20
    gel.loft([[(math.cos(k / seg * TAU) * hx * (1 + (f if k % 2 else -f)), math.sin(k / seg * TAU) * hy * (1 + (f if k % 2 else -f)), z) for k in range(seg)] for z, hx, hy, f in rows])
    # the hem runs out in wet points
    for k in range(10):
        a = (k + 0.3) / 10 * TAU
        c, s = math.cos(a), math.sin(a)
        r = 1.3 + 0.16 * (k % 2)
        gel.loft([[(c * 1.0 - s * 0.26, s * 0.94 + c * 0.26, -2.5), (c * 1.0 + s * 0.26, s * 0.94 - c * 0.26, -2.5), (c * 1.1 + s * 0.22, s * 1.04 - c * 0.22, -2.79), (c * 1.1 - s * 0.22, s * 1.04 + c * 0.22, -2.79)]], tip=(c * (r + 0.1), s * r, -2.78))
    # the net over the skirt: crossing cords with knots
    n = 9
    for d in (-1, 1):
        for k in range(n):
            pts = []
            for i in range(4):
                z = -0.45 - i * 0.62
                hx, hy = robe(z)
                a = (k + d * i * 0.5) / n * TAU
                pts.append((math.cos(a) * (hx * 1.1 + 0.03), math.sin(a) * (hy * 1.1 + 0.03), z))
            net.tube(pts, [0.035] * 4, sides=3)
    hx, hy = robe(-1.69)
    for k in range(0, n, 3):  # cork floats
        a = k / n * TAU
        net.ball(0.1, at=(math.cos(a) * (hx * 1.1 + 0.03), math.sin(a) * (hy * 1.1 + 0.03), -1.69), subdiv=1)
    # rope girdle with a hanging end and a starfish caught in the net
    net.tube([(math.cos(a) * 0.84, math.sin(a) * 0.74, -0.42 + 0.04 * math.sin(3 * a)) for a in [k / 12 * TAU for k in range(13)]], [0.085] * 13, sides=5)
    net.tube([(0.3, 0.7, -0.45), (0.36, 0.86, -0.9), (0.32, 1.0, -1.4)], [0.07, 0.07, 0.07], sides=5)
    lathe(net, [(0.08, -1.62), (0.13, -1.5), (0.07, -1.38)], at=(0.32, 1.0, 0), seg=6)
    # a gold stole with waves, a gorget, a scallop brooch
    for s in (-1, 1):
        stole = [(s * 0.2, 0.62, 0.82), (s * 0.25, 0.8, 0.3), (s * 0.28, 0.78, -0.4), (s * 0.34, 0.98, -1.2), (s * 0.4, 1.13, -1.75)]
        ribbon(trim, stole, [0.13, 0.15, 0.15, 0.17, 0.2], (1, 0.0, 0), 0.05, tip=False)
        with put(T(s * 0.4, 1.1, -2.0, rot=(-14, 0, 0)), trim):
            slab(trim, [(-0.16 + x * 0.32, z * 0.3) for x, z in WAVE_SMALL] if s > 0 else [(0.16 - x * 0.32, z * 0.3) for x, z in WAVE_SMALL], -0.04, 0.08)
    hoop(trim, [oval(0.74, 0.8, 0.6, seg=14), oval(0.92, 0.66, 0.5, seg=14), oval(1.02, 0.5, 0.42, seg=14), oval(0.8, 0.4, 0.34, seg=14)])
    with put(T(0, 0.64, 0.78, rot=(-20, 0, 0)), trim):
        slab(trim, [(0, -0.2)] + [(math.cos(a) * 0.24, 0.02 + math.sin(a) * 0.22) for a in [math.pi * (0.0 + k / 6) for k in range(7)]], -0.05, 0.12, 0.04)
    # mantle: two rows of kelp blades over the shoulders and back
    for k in range(13):
        a = math.radians(140 + k * 260 / 12)
        c, s = math.cos(a), math.sin(a)
        ln = 1.0 + 0.4 * ((k * 5) % 3) * 0.5 + (0.35 if 3 < k < 9 else 0.0)
        w = 0.24
        ribbon(kelp, [(c * 0.4, s * 0.36, 1.06), (c * 0.8, s * 0.66, 0.84), (c * 1.0, s * 0.82, 0.84 - ln * 0.5), (c * 0.98, s * 0.84, 0.84 - ln)], [w * 0.7, w, w * 0.9, 0.03], (-s, c, 0), 0.06)
    for k in range(6):  # fronds round the hem
        a = k / 6 * TAU + 0.5
        c, s = math.cos(a), math.sin(a)
        h = 0.9 + 0.5 * (k % 3)
        ribbon(kelp, [(c * 1.36, s * 1.28, -2.8), (c * 1.46, s * 1.38, -2.8 + h * 0.35), (c * 1.4 - s * 0.1, s * 1.32 + c * 0.1, -2.8 + h * 0.7), (c * 1.28, s * 1.2, -2.8 + h)], [0.16, 0.2, 0.13, 0.02], (-s, c, 0), 0.05)

    # left arm: raised, palm up, blessing (or asking for money)
    arml.loft([[(-0.72 - 0.0 + math.cos(b) * 0.3, math.sin(b) * 0.3, 0.72 + math.cos(b) * 0.1) for b in [k / 8 * TAU for k in range(8)]]] + [[(x + math.cos(b) * r * 0.8, y + math.sin(b) * r, z + math.cos(b) * r * 0.6) for b in [k / 8 * TAU for k in range(8)]] for x, y, z, r in ((-1.05, 0.1, 0.2, 0.32), (-1.2, 0.5, 0.16, 0.36), (-1.3, 0.88, 0.3, 0.46))])
    lathe(arml, [(0.46, -0.06), (0.5, 0.0), (0.46, 0.06)], at=(-1.31, 0.92, 0.31), rot=(-70, 0, 12), seg=10)
    handl.tube([(-1.28, 0.75, 0.28), (-1.36, 1.12, 0.52), (-1.38, 1.22, 0.66)], [0.16, 0.15, 0.2], sides=6)
    for k, (dx, l) in enumerate(((-0.17, 0.36), (-0.05, 0.46), (0.07, 0.44), (0.17, 0.32))):
        handl.tube([(-1.38 + dx * 0.7, 1.26, 0.7), (-1.38 + dx * 1.3, 1.26, 0.7 + l * 0.6), (-1.38 + dx * 1.7, 1.36, 0.7 + l)], [0.085, 0.075, 0.045], sides=5)
    handl.loft([[(-1.56, 1.25, 0.78), (-1.2, 1.25, 0.78), (-1.16, 1.27, 0.96), (-1.38, 1.27, 1.02), (-1.62, 1.27, 0.96)], [(-1.56, 1.3, 0.78), (-1.2, 1.3, 0.78), (-1.16, 1.32, 0.96), (-1.38, 1.32, 1.02), (-1.62, 1.32, 0.96)]])  # webbing
    handl.tube([(-1.22, 1.22, 0.6), (-1.06, 1.3, 0.72), (-1.02, 1.36, 0.86)], [0.085, 0.075, 0.05], sides=5)
    # right arm and the staff
    armr.loft([[(0.72 + math.cos(b) * 0.3, math.sin(b) * 0.3, 0.72 - math.cos(b) * 0.1) for b in [k / 8 * TAU for k in range(8)]]] + [[(x + math.cos(b) * r * 0.8, y + math.sin(b) * r * 0.6, z + math.sin(b) * r) for b in [k / 8 * TAU for k in range(8)]] for x, y, z, r in ((1.02, 0.1, 0.16, 0.34), (1.12, 0.45, 0.04, 0.38), (1.16, 0.74, 0.02, 0.46))])
    lathe(armr, [(0.46, -0.06), (0.5, 0.0), (0.46, 0.06)], at=(1.165, 0.78, 0.02), rot=(-84, 0, -6), seg=10)
    staff.tube([(1.16, 0.7, 0.02), (1.2, 0.98, 0.05)], [0.17, 0.17], sides=6)
    for k in range(4):
        staff.tube([(1.06, 0.98, -0.12 + k * 0.11), (1.2, 1.28, -0.12 + k * 0.11), (1.34, 1.06, -0.12 + k * 0.11)], [0.065, 0.07, 0.055], sides=4)
    sx, sy = 1.21, 1.12
    staff.tube([(sx, sy, -2.75), (sx + 0.03, sy, -1.6), (sx - 0.02, sy, -0.4), (sx + 0.02, sy, 0.8), (sx, sy, 1.45)], [0.1, 0.12, 0.1, 0.12, 0.13], sides=7)
    for z in (-1.4, 0.55, 1.15):
        lathe(staff, [(0.12, z - 0.1), (0.19, z), (0.12, z + 0.1)], at=(sx, sy, 0), seg=7)
    # the cradle: two rib-like horns and a small back one
    for a in (0, 180, 270):
        with put(T(sx, sy, 0, rot=(0, 0, a)), staff):
            staff.tube([(0.02, 0, 1.36), (0.36, 0, 1.52), (0.58, 0, 1.9), (0.5, 0, 2.3), (0.28, 0, 2.52)], [0.13, 0.12, 0.1, 0.075, 0.03], sides=5)
    orb.ball(0.42, at=(sx, sy, 1.98), subdiv=2)
    for k in range(5):  # drops circling it
        a = k / 5 * TAU
        lathe(orb, [(0.05, -0.05), (0.08, 0.0)], at=(sx + math.cos(a) * 0.62, sy + math.sin(a) * 0.5, 1.98 + 0.3 * math.sin(a * 2)), seg=5, tip=0.13)
    for a0, z in ((0.4, 2.16), (2.5, 1.8)):  # a swirl of water
        torus(orb, 0.47, 0.045, at=(sx, sy, z - 0.08), rot=(18, 24, 0), seg=10, sides=3, arc=(a0, a0 + 4.2))

    # head: a long sad face, gills, and a mouth always open on a high note
    hz = 1.5
    lathe(head, [(0.2, -0.62), (0.33, -0.5), (0.42, -0.2), (0.5, 0.1), (0.5, 0.34)], at=(0, 0, hz), seg=12, squash=(0.96, 1.02), tip=0.62)
    head.tube([(0, 0, 0.9), (0, 0, 1.1)], [0.24, 0.24], sides=7)
    head.loft([[(-0.09, 0.4, hz + 0.18), (0.09, 0.4, hz + 0.18), (0.16, 0.38, hz - 0.2), (-0.16, 0.38, hz - 0.2)], [(-0.07, 0.56, hz + 0.14), (0.07, 0.56, hz + 0.14), (0.12, 0.78, hz - 0.24), (-0.12, 0.78, hz - 0.24)]])
    for s in (-1, 1):
        head.loft([[(s * 0.06, 0.4, hz + 0.24), (s * 0.44, 0.26, hz + 0.08), (s * 0.44, 0.26, hz + 0.2), (s * 0.06, 0.4, hz + 0.36)], [(s * 0.08, 0.6, hz + 0.22), (s * 0.42, 0.42, hz + 0.06), (s * 0.4, 0.38, hz + 0.17), (s * 0.08, 0.52, hz + 0.34)]])  # sorrowful brow
        lathe(eyes, [(0.11, -0.06), (0.09, 0.02)], at=(s * 0.2, 0.46, hz + 0.1), rot=(-90, 0, -s * 22), seg=8)
        head.tube([(s * 0.12, 0.47, hz - 0.06), (s * 0.27, 0.46, hz - 0.1), (s * 0.4, 0.32, hz - 0.02)], [0.05, 0.07, 0.04], sides=4)  # bags
        for k in range(3):  # gill frills
            head.loft([[(s * 0.42, 0.06 - 0.09 * k, hz - 0.08), (s * 0.4, 0.02 - 0.09 * k, hz - 0.36), (s * 0.4, -0.02 - 0.09 * k, hz - 0.22)]], tip=(s * (0.68 - 0.05 * k), -0.02 - 0.12 * k, hz - 0.26))
        head.loft([[(s * 0.46, -0.06, hz + 0.1), (s * 0.46, 0.06, hz - 0.02), (s * 0.44, -0.12, hz - 0.1)]], tip=(s * 0.86, -0.18, hz + 0.2))  # fin ears
    torus(head, 0.14, 0.055, at=(0, 0.37, hz - 0.36), rot=(76, 0, 0), seg=9, sides=4, squash=(0.85, 1.25))
    lathe(eyes, [(0.15, -0.1), (0.13, 0.0)], at=(0, 0.385, hz - 0.36), rot=(-90, 0, 0), seg=8, squash=(0.8, 1.2))
    # conch mitre: whorls climbing to a point, a flared lip in front, knobs
    lathe(mitre, [(0.5, -0.06), (0.6, 0.08), (0.56, 0.2), (0.42, 0.28), (0.47, 0.4), (0.42, 0.52), (0.3, 0.58), (0.34, 0.7), (0.27, 0.8), (0.18, 0.84), (0.2, 0.93), (0.1, 1.05)], at=(0, -0.03, hz + 0.28), seg=10, twist=0.22, tip=1.3)
    for k in range(8):
        a = k / 8 * TAU + 0.2
        lathe(mitre, [(0.11, 0.0)], at=(math.cos(a) * 0.54, -0.03 + math.sin(a) * 0.54, hz + 0.4), rot=(-math.degrees(math.sin(a)) * 0.9, math.degrees(math.cos(a)) * 0.9, 0), seg=4, tip=0.24)
    mitre.loft([[(-0.36, 0.36, hz + 0.3), (0.36, 0.36, hz + 0.3), (0.42, 0.28, hz + 0.6), (0, 0.4, hz + 0.95), (-0.42, 0.28, hz + 0.6)], [(-0.3, 0.6, hz + 0.34), (0.3, 0.6, hz + 0.34), (0.4, 0.56, hz + 0.66), (0, 0.52, hz + 1.12), (-0.4, 0.56, hz + 0.66)]])
    return [gel, kelp, net, trim, arml, handl, armr, staff, orb, head, eyes, mitre]


# =============================================================================== Drowned Wisp


def drowned_wisp():
    """An impish ghost flame that has moved into a cracked ship's lantern: it leans out of the broken
    front, its arms out of the sides and its hair out from under the lid, trailing ribbons."""
    rng = rng_for("DrownedWisp")
    gel = P("Gel", "Neon", (84, 226, 196), transparency=0.08, neon_light={"range": 10, "brightness": 0.9})
    face = P("Face", "SmoothPlastic", (12, 54, 58))
    shine = P("Shine", "SmoothPlastic", (250, 255, 250))
    cage = P("Cage", "CorrodedMetal", VERDIGRIS)
    lid = P("Lid", "CorrodedMetal", (96, 164, 142))
    glass = P("Glass", "Glass", (170, 230, 224), transparency=0.5)
    arml = P("ArmL", "Neon", (84, 226, 196), transparency=0.08)
    armr = P("ArmR", "Neon", (84, 226, 196), transparency=0.08)
    tail = P("Tail", "Neon", (80, 170, 255), transparency=0.35)
    kelp = P("Kelp", "LeafyGrass", KELP)
    barn = P("Barnacles", "Limestone", BARNACLE)

    # the lantern's base, posts and upper ring (one post is bent, the front is open)
    lathe(cage, [(0.16, -1.62), (0.3, -1.5), (0.5, -1.42), (0.95, -1.22), (1.22, -1.08), (1.24, -0.94), (1.0, -0.88)], seg=12, spin=TAU / 24)
    lathe(cage, [(0.1, -1.95), (0.2, -1.78), (0.1, -1.6)], seg=6)
    for k in range(6):
        a = k / 6 * TAU
        c, s = math.cos(a), math.sin(a)
        bend = 0.22 if k == 1 else 0.0
        cage.tube([(c * 1.08, s * 1.08, -0.98), (c * (1.1 + bend), s * (1.1 + bend * 0.4), 0.0), (c * 1.08, s * 1.08, 0.98)], [0.1, 0.1, 0.1], sides=6)
        lathe(cage, [(0.18, -0.96), (0.19, -0.86), (0.12, -0.78)], at=(c * 1.08, s * 1.08, 0), seg=6)
    for z, r in ((0.94, 1.12),):
        torus(cage, r, 0.13, at=(0, 0, z), seg=12, sides=4)
    torus(cage, 1.06, 0.06, at=(0, 0, -0.1), seg=10, sides=3, arc=(math.radians(125), math.radians(415)))
    # wave feet under the base
    for k in range(3):
        with put(T(0, 0, 0, rot=(0, 0, 120 * k + 30)), cage):
            slab(cage, [(0.45 + x * 0.6, -1.58 + z * 0.42) for x, z in WAVE_SMALL], -0.07, 0.07)
    # the lid, knocked askew
    with put(T(0, 0, 0, rot=(4, 3, 0)), lid):
        lathe(lid, [(1.1, 1.0), (1.28, 1.06), (1.28, 1.16), (0.98, 1.3), (0.6, 1.58), (0.4, 1.66), (0.44, 1.78), (0.24, 1.86)], seg=12, spin=TAU / 24)
        for k in range(6):
            a = (k + 0.5) / 6 * TAU
            lid.tube([(math.cos(a) * 1.12, math.sin(a) * 1.12, 1.23), (math.cos(a) * 0.62, math.sin(a) * 0.62, 1.6)], [0.07, 0.05], sides=4)
            lathe(lid, [(0.1, 1.08), (0.13, 1.18)], at=(math.cos(a) * 1.26, math.sin(a) * 1.26, 0), seg=5, tip=1.34)
        torus(lid, 0.26, 0.07, at=(0, 0, 2.06), rot=(90, 0, 25), seg=9, sides=4)
    # what glass is left: shards in the side and back panes
    for k in (0, 2, 3, 4, 5):
        a = (k + 0.5) / 6 * TAU
        with put(T(rot=(0, 0, math.degrees(a) - 90)), glass):
            y = 0.93
            if k in (3, 4):
                slab(glass, [(-0.5, -0.86), (0.5, -0.86), (0.5, 0.1), (0.1, 0.35), (-0.5, -0.1)], y - 0.02, y + 0.02)
                slab(glass, [(-0.5, 0.0), (0.06, 0.44), (0.5, 0.2), (0.5, 0.86), (-0.5, 0.86)], y - 0.02, y + 0.02)
            else:
                slab(glass, [(-0.5, -0.86), (0.5, -0.86), (0.5, -0.5), (0.2, -0.62), (0.0, -0.3), (-0.22, -0.6), (-0.5, -0.4)], y - 0.02, y + 0.02)
                slab(glass, [(-0.5, 0.86), (-0.5, 0.45), (-0.2, 0.6), (0.1, 0.35), (0.3, 0.62), (0.5, 0.5), (0.5, 0.86)], y - 0.02, y + 0.02)

    # the spirit: a fat flame leaning forward, tufts of fire for hair and whiskers
    def blob(rows, seg=14):
        return [[(math.cos(k / seg * TAU) * rx, cy + math.sin(k / seg * TAU) * ry, z) for k in range(seg)] for z, rx, ry, cy in rows]

    gel.loft(blob([(-0.9, 0.45, 0.45, 0.0), (-0.7, 0.78, 0.8, 0.06), (-0.3, 0.88, 0.98, 0.16), (0.15, 0.86, 1.0, 0.2), (0.55, 0.74, 0.84, 0.14), (0.85, 0.5, 0.55, 0.05)]), tip=(0.0, 0.0, 1.02))
    for x, y, z, h, r, lx, ly in ((-0.5, 0.75, 0.55, 0.75, 0.2, -0.42, 0.45), (0.5, 0.8, 0.5, 0.9, 0.22, 0.5, 0.4), (0.05, 0.9, 0.6, 0.85, 0.22, 0.12, 0.5), (0.62, -0.5, 0.4, 0.7, 0.2, 0.6, -0.5), (-0.6, -0.5, 0.4, 0.66, 0.2, -0.6, -0.4)):
        seg = 6
        gel.loft([[(x + lx * t * t + math.cos(k / seg * TAU) * r * f, y + ly * t + math.sin(k / seg * TAU) * r * f, z + h * t) for k in range(seg)] for t, f in ((0.0, 1.0), (0.35, 0.95), (0.7, 0.55))], tip=(x + lx * 1.1, y + ly * 0.9, z + h))
    # face: big sly eyes, one brow up, a wide crooked grin with a snaggletooth
    for s, w, h, dz in ((-1, 0.2, 0.26, 0.02), (1, 0.22, 0.32, 0.06)):
        with put(T(s * 0.32, 1.13, 0.2 + dz, rot=(-6, 0, -s * 18)), face, shine):
            lathe(face, [(1.0, -0.2), (1.0, 0.03)], rot=(-90, 0, 0), seg=10, squash=(w, h))
            shine.ball(0.085, at=(s * -0.05, 0.05, 0.06), squash=(1, 0.5, 1.2), subdiv=1)
            face.tube([(-0.24, 0.0, h + 0.02 + 0.1 * s), (0.0, 0.06, h + 0.12), (0.24, 0.0, h + 0.04 - 0.06 * s)], [0.04, 0.06, 0.04], sides=5)
    grin = [(-0.52, -0.2), (-0.25, -0.3), (0.0, -0.33), (0.28, -0.26), (0.58, -0.06), (0.44, -0.42), (0.1, -0.62), (-0.22, -0.56), (-0.44, -0.38)]
    face.loft([[(x, math.sqrt(max(0.05, 1 - (x / 0.9) ** 2)) * 1.0 + 0.17 - 0.22, z) for x, z in grin], [(x, math.sqrt(max(0.05, 1 - (x / 0.9) ** 2)) * 1.0 + 0.19, z) for x, z in grin]])
    for x, z, l in ((-0.3, -0.27, 0.16), (-0.08, -0.32, 0.13), (0.3, -0.24, 0.2)):
        y = math.sqrt(1 - (x / 0.9) ** 2) + 0.18
        shine.loft([[(x - 0.08, y - 0.04, z), (x + 0.08, y - 0.04, z), (x + 0.08, y + 0.05, z), (x - 0.08, y + 0.05, z)]], tip=(x, y + 0.02, z - l))
    # arms of fire, with three-fingered hands
    for s, arm, pts in ((-1, arml, [(-0.75, 0.3, -0.15), (-1.2, 0.5, -0.35), (-1.45, 0.8, -0.1), (-1.5, 0.95, 0.15)]), (1, armr, [(0.75, 0.3, -0.15), (1.25, 0.45, 0.0), (1.5, 0.65, 0.4), (1.45, 0.75, 0.7)])):
        arm.tube(pts, [0.24, 0.17, 0.15, 0.2], sides=7)
        ex, ey, ez = pts[-1]
        arm.ball(0.21, at=(ex, ey, ez + 0.06), subdiv=1)
        for k in range(3):
            a = (k - 1) * 0.7
            arm.tube([(ex + math.sin(a) * 0.12, ey + 0.02, ez + 0.14), (ex + math.sin(a) * 0.3, ey + 0.08, ez + 0.32)], [0.1, 0.08], sides=5, tip=(ex + math.sin(a) * 0.34, ey + 0.14, ez + 0.5))
    # spectral ribbons trailing from under the base
    for k, (a, ln) in enumerate(((1.1, 1.0), (2.5, 1.3), (3.9, 1.5), (5.3, 1.2), (0.2, 0.8))):
        c, s = math.cos(a), math.sin(a)
        pts = [(c * 0.8, s * 0.8, -1.16), (c * 1.0, s * 1.0 - 0.1, -1.45), (c * 0.7 - s * 0.2, s * 0.8 - 0.35 * ln, -1.75), (c * 0.9, s * 0.7 - 0.6 * ln, -2.0), (c * 0.6 + 0.2 * s, s * 0.6 - 0.95 * ln, -2.5)]
        ribbon(tail, pts, [0.26, 0.34, 0.27, 0.18, 0.02], (-s, c, 0.2), 0.045)
    for a, ln in ((1.9, 0.8), (3.5, 1.1), (5.8, 0.7)):
        c, s = math.cos(a), math.sin(a)
        ribbon(kelp, [(c * 1.18, s * 1.18, -0.92), (c * 1.34, s * 1.34, -1.1), (c * 1.28, s * 1.28, -1.2 - ln * 0.5), (c * 1.3, s * 1.3, -1.15 - ln)], [0.14, 0.18, 0.14, 0.02], (-s, c, 0), 0.045)
    barnacles(barn, [((0.55, 1.08, -1.02), (0.45, 0.9, 0.1)), ((-1.05, 0.62, -1.02), (-0.86, 0.5, 0.1)), ((0.9, -0.85, -1.02), (0.75, -0.7, 0.1)), ((-0.62, -1.0, 1.1), (-0.5, -0.85, 0.2))], rng, size=0.16, count=3, spread=0.26)
    return [gel, face, shine, cage, lid, glass, arml, armr, tail, kelp, barn]


# =============================================================================== Gilded Mimic


def gilded_mimic():
    """A golden treasure chest that grew legs: boots on, lid ajar over its teeth, tongue out, and two
    shifty eyes among the coins, looking anywhere but at you."""
    rng = rng_for("GildedMimic")
    gel = P("Gel", "Metal", (236, 188, 78), variant="Gold")
    trim = P("Trim", "Metal", (138, 88, 44))
    mouth = P("Mouth", "SmoothPlastic", (54, 14, 26))
    teeth = P("Teeth", "SmoothPlastic", (250, 246, 230))
    tongue = P("Tongue", "SmoothPlastic", (236, 104, 128))
    coins = P("Coins", "Metal", (255, 222, 120), variant="Gold")
    legl = P("LegL", "Fabric", (104, 64, 44))
    legr = P("LegR", "Fabric", (104, 64, 44))
    lid = P("Lid", "Metal", (236, 188, 78), variant="Gold")
    lidt = P("Lid_Trim", "Metal", (138, 88, 44))
    lidm = P("Lid_Mouth", "SmoothPlastic", (54, 14, 26))
    lidk = P("Lid_Teeth", "SmoothPlastic", (250, 246, 230))

    def sq(hx, hy, z):
        return [(-hx, -hy, z), (hx, -hy, z), (hx, hy, z), (-hx, hy, z)]

    with put(T(0, 0, 0.0756, s=(1, 1, 0.82)), gel, trim, mouth, coins):
        # the tub, flared, hollow
        hoop(gel, [sq(1.3, 0.8, -0.92), sq(1.5, 0.98, 0.3), sq(1.3, 0.8, 0.3), sq(1.12, 0.64, -0.92)])
        gel.box((2.5, 1.5, 0.2), at=(0, 0, -0.88))
        mouth.box((2.5, 1.5, 0.8), at=(0, 0, -0.36))
        # rim, corner straps, bands, skirting
        hoop(trim, [sq(1.5, 0.98, 0.18), sq(1.6, 1.08, 0.24), sq(1.6, 1.08, 0.42), sq(1.28, 0.76, 0.42), sq(1.28, 0.76, 0.18)])
        trim.loft([sq(1.36, 0.86, -1.06), sq(1.44, 0.94, -0.98), sq(1.46, 0.96, -0.8), sq(1.28, 0.78, -0.74)])
        for sx in (-1, 1):
            for sy in (-1, 1):
                trim.loft([[(sx * (x + (0.17 if z > 0 else 0)), sy * (y + (0.15 if z > 0 else 0)), z) for x, y in ((1.12, 0.62), (1.38, 0.62), (1.38, 0.88), (1.12, 0.88))] for z in (-0.82, 0.2)])
                lathe(trim, [(0.2, 0.2), (0.22, 0.36), (0.12, 0.5)], at=(sx * 1.5, sy * 0.98, 0), seg=6)
        for x in (-0.72, 0.72):
            with put(T(x, 0, 0), trim):
                trim.loft([[(dx, y, z) for dx, y in ((-0.16, 0.7), (0.16, 0.7), (0.16, yy), (-0.16, yy))] for z, yy in ((-0.82, 0.9), (0.2, 1.04))])
                trim.loft([[(dx, -y, z) for dx, y in ((-0.16, 0.7), (0.16, 0.7), (0.16, yy), (-0.16, yy))] for z, yy in ((-0.82, 0.9), (0.2, 1.04))])
            for z in (-0.5, -0.05):
                for s in (-1, 1):
                    y = 0.93 + (z + 0.82) * 0.137
                    lathe(coins, [(0.09, -0.03), (0.06, 0.06)], at=(x, s * y, z), rot=(-90 * s, 0, 0), seg=6)
        # embossed waves between the bands, rings on the sides
        for s in (-1, 1):
            with put(T(rot=(0, 0, 0 if s > 0 else 180)), gel, trim):
                with put(T(0, 0.87, -0.72, rot=(-8.5, 0, 0)), gel):
                    waves(gel, -0.5, 0.5, 0, 0.5, -0.05, 0.1, 2, shape=WAVE_SMALL)
            torus(trim, 0.24, 0.05, at=(s * 1.55, 0, -0.3), rot=(0, 90 - s * 9, 0), seg=9, sides=4)
            cbox(trim, (0.16, 0.5, 0.26), at=(s * 1.46, 0, -0.06), c=0.04)
        # lock plate with a keyhole, on the front
        with put(T(0, 0.98, -0.12, rot=(-8.5, 0, 0)), trim, mouth):
            slab(trim, [(-0.3, 0.3), (0.3, 0.3), (0.3, -0.12), (0, -0.36), (-0.3, -0.12)], -0.1, 0.13, 0.05, 0.0)
            slab(mouth, ngon(0.09, 7, 0, 0.06), 0.0, 0.16)
            slab(mouth, [(-0.05, 0.02), (0.05, 0.02), (0.08, -0.16), (-0.08, -0.16)], 0.0, 0.15)
    # lower teeth, big and uneven
    for i, (x, h, w) in enumerate(((-1.1, 0.3, 0.13), (-0.8, 0.44, 0.15), (-0.48, 0.26, 0.12), (0.72, 0.26, 0.12), (0.98, 0.46, 0.15), (1.2, 0.28, 0.11))):
        teeth.loft([[(x - w, 0.82, 0.36), (x + w, 0.82, 0.36), (x + w, 1.0, 0.36), (x - w, 1.0, 0.36)], [(x - w * 0.8, 0.86, 0.36 + h * 0.6), (x + w * 0.8, 0.86, 0.36 + h * 0.6), (x + w * 0.8, 0.99, 0.36 + h * 0.6), (x - w * 0.8, 0.99, 0.36 + h * 0.6)]], tip=(x, 0.95, 0.4 + h))
    for s in (-1, 1):
        for y in (0.3, -0.2):
            teeth.loft([[(s * 1.3, y - 0.12, 0.36), (s * 1.46, y - 0.12, 0.36), (s * 1.46, y + 0.12, 0.36), (s * 1.3, y + 0.12, 0.36)]], tip=(s * 1.4, y, 0.66))
    # the hoard inside, and the eyes in it
    lathe(coins, [(1.0, -0.02), (0.85, 0.26), (0.45, 0.42)], at=(0, -0.05, 0), seg=10, squash=(1.2, 0.72), tip=0.46)
    for k in range(13):
        a = k * 2.4
        r = 0.25 + 0.75 * ((k * 0.37) % 1.0)
        coin(coins, (math.cos(a) * r * 1.12, -0.05 + math.sin(a) * r * 0.62, 0.42 - 0.3 * r * r), 0.22, rng, tilt=38, seg=7, t=0.07)
    for s, h in ((-1, 0.66), (1, 0.58)):
        tongue.tube([(s * 0.42, 0.22, 0.15), (s * 0.42, 0.3, h - 0.1)], [0.16, 0.14], sides=6)
        teeth.ball(0.3, at=(s * 0.42, 0.36, h + 0.1), subdiv=2)
        lathe(mouth, [(0.15, -0.05), (0.13, 0.02)], at=(s * 0.42 + 0.14, 0.36 + 0.255, h + 0.12), rot=(-90, 0, -28), seg=8)
        # a sly lid over each eye
        tongue.loft([[(s * 0.42 + math.cos(a) * 0.32 * r, 0.36 + math.sin(a) * 0.32 * r, h + 0.1 + z) for a in [k / 9 * TAU for k in range(9)]] for r, z in ((0.99, 0.08), (1.03, 0.13), (0.74, 0.26))], tip=(s * 0.42, 0.36, h + 0.43))
    # tongue, lolling over the rim past the lock
    rows = [(0.15, 0.3, 0.24, 0.3), (0.2, 0.75, 0.5, 0.36), (0.28, 1.15, 0.52, 0.36), (0.36, 1.36, 0.16, 0.36), (0.42, 1.38, -0.3, 0.34), (0.46, 1.36, -0.62, 0.24)]
    rings = []
    for i, (x, y, z, w) in enumerate(rows):
        a = rows[max(0, i - 1)]
        b = rows[min(len(rows) - 1, i + 1)]
        d = Vector((0, b[1] - a[1], b[2] - a[2])).normalized()
        n = Vector((0, -d.z, d.y))
        rings.append([tuple(Vector((x + dx * w, y, z)) + n * t) for dx, t in ((-1, 0.0), (-0.6, 0.09), (0, 0.03), (0.6, 0.09), (1, 0.0), (0.6, -0.09), (-0.6, -0.09))])
    tongue.loft(rings, tip=(0.48, 1.36, -0.84))
    # stubby legs in floppy sea boots
    for s, leg in ((-1, legl), (1, legr)):
        x = s * 0.75
        leg.tube([(x, 0, -0.62), (x, 0.0, -1.15)], [0.28, 0.25], sides=8)
        lathe(leg, [(0.26, -1.2), (0.4, -1.08), (0.42, -0.96), (0.3, -0.96)], at=(x, 0, 0), seg=9)
        leg.loft([[(x + dx * w, y, z) for dx, z in ((-1, -1.5), (1, -1.5), (1, -1.5 + h * 0.6), (0.6, -1.5 + h), (-0.6, -1.5 + h), (-1, -1.5 + h * 0.6))] for y, w, h in ((-0.34, 0.22, 0.4), (-0.1, 0.3, 0.5), (0.25, 0.33, 0.42), (0.55, 0.3, 0.34), (0.68, 0.18, 0.24))])
        leg.box((0.5, 0.2, 0.1), at=(x, 0.08, -1.18))

    # ------------------------------------------------------------------ the lid, hinged at the back, ajar
    with put(T(0, -0.98, 0.42, rot=(36, 0, 0)), lid, lidt, lidm, lidk):
        steps = 8

        def arch(grow=0.0, floor=0.0):
            r, h = 1.02 + grow, 0.82 + grow
            t0 = math.asin(floor / h)
            ts = [t0 + (math.pi - 2 * t0) * k / steps for k in range(steps + 1)]
            return [(0.98 - r * math.cos(t), h * math.sin(t)) for t in ts]

        def span(piece, pts, x0, x1):
            piece.loft([[(x, y, z) for y, z in pts] for x in (x0, x1)])

        span(lid, arch(0, 0.16), -1.46, 1.46)
        for x in (-0.72, 0.72):
            span(lidt, arch(0.07, 0.12), x - 0.17, x + 0.17)
        for x in (-1.5, 1.5):
            span(lidt, arch(0.09, 0.12), x - 0.13, x + 0.13)
        hoop(lidt, [[(-1.6, -0.1, 0.04), (1.6, -0.1, 0.04), (1.6, 2.06, 0.04), (-1.6, 2.06, 0.04)], [(-1.6, -0.1, 0.24), (1.6, -0.1, 0.24), (1.6, 2.06, 0.24), (-1.6, 2.06, 0.24)], [(-1.26, 0.24, 0.24), (1.26, 0.24, 0.24), (1.26, 1.72, 0.24), (-1.26, 1.72, 0.24)], [(-1.26, 0.24, 0.04), (1.26, 0.24, 0.04), (1.26, 1.72, 0.04), (-1.26, 1.72, 0.04)]])
        lidm.box((2.6, 1.6, 0.14), at=(0, 0.98, 0.13))
        # hasp, rivets, a crest on top
        slab(lidt, [(-0.22, -0.2), (0.22, -0.2), (0.26, 0.3), (-0.26, 0.3)], 2.0, 2.16, 0.04)
        for x in (-0.72, 0.72):
            for t in (0.9, 1.57, 2.25):
                y, z = 0.98 - 1.08 * math.cos(t), 0.89 * math.sin(t)
                lathe(lidt, [(0.1, -0.02), (0.06, 0.08)], at=(x, y, z), rot=(math.degrees(t) - 90, 0, 0), seg=6)
        with put(T(0, 0.98, 0.84), lid):
            lathe(lid, [(0.3, -0.06), (0.34, 0.04), (0.2, 0.12)], seg=9)
        # upper teeth, hanging
        for x, h, w in ((-1.18, 0.34, 0.13), (-0.86, 0.26, 0.12), (-0.5, 0.5, 0.16), (-0.12, 0.28, 0.13), (0.2, 0.28, 0.13), (0.56, 0.5, 0.16), (0.9, 0.28, 0.12), (1.2, 0.36, 0.13)):
            lidk.loft([[(x - w, 1.84, 0.08), (x + w, 1.84, 0.08), (x + w, 2.0, 0.08), (x - w, 2.0, 0.08)], [(x - w * 0.8, 1.86, 0.08 - h * 0.6), (x + w * 0.8, 1.86, 0.08 - h * 0.6), (x + w * 0.8, 1.98, 0.08 - h * 0.6), (x - w * 0.8, 1.98, 0.08 - h * 0.6)]], tip=(x, 1.94, 0.04 - h))
        for s in (-1, 1):
            for y in (1.35, 0.9):
                lidk.loft([[(s * 1.3, y - 0.12, 0.08), (s * 1.46, y - 0.12, 0.08), (s * 1.46, y + 0.12, 0.08), (s * 1.3, y + 0.12, 0.08)]], tip=(s * 1.4, y, -0.2))
    return [gel, trim, mouth, teeth, tongue, coins, legl, legr, lid, lidt, lidm, lidk]


# =============================================================================== Admiral Barnacle


def admiral_barnacle():
    """The boss: a colossal skeletal admiral in a torn, barnacled greatcoat. A lantern burns where his
    heart was, his beard is a mass of kelp tentacles (it moves with the jaw), his left arm ends in a
    gilded hook and his right hand swings the ship's anchor. Gold does for the old ivory too: ribs
    and barnacles share it, so each colour stays one mesh."""
    rng = rng_for("AdmiralBarnacle")
    gel = P("Gel", "Fabric", (36, 56, 96))
    gold = P("Gold", "Metal", (234, 214, 162))
    heart = P("Heart", "Neon", GHOST, neon_light={"range": 18, "brightness": 1.4})
    arml = P("ArmL", "Metal", (206, 158, 74), variant="Gold")
    armr = P("ArmR", "Fabric", (36, 56, 96))
    anchor = P("ArmR_Anchor", "CorrodedMetal", (136, 88, 64))
    head = P("Head", "SmoothPlastic", (222, 212, 186))
    hat = P("Head_Hat", "Fabric", (28, 42, 74))
    eyes = P("Head_Eyes", "Neon", GHOST)
    jaw = P("Jaw", "LeafyGrass", (66, 122, 84))
    legl = P("LegL", "Fabric", (54, 46, 46))
    legr = P("LegR", "Fabric", (54, 46, 46))

    # ------------------------------------------------------------------ the greatcoat: open down the front
    def band_ring(z, rx, ry, gap, thick=0.3, steps=18, hem=None, cy=0.0):
        """A C-shaped ring, open at the front by 2 x gap degrees; hem(angle) drops the edge."""
        angles = [90 + gap + (360 - 2 * gap) * i / steps for i in range(steps + 1)]
        out, inn = [], []
        for i, a in enumerate(angles):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            dz = hem(i, a) if hem else 0.0
            out.append((c * rx, cy + s * ry, z + dz))
            inn.append((c * (rx - thick), cy + s * (ry - thick), z + dz))
        return out + list(reversed(inn))

    def hem(i, a):
        # torn points, longer behind
        back = 0.5 - 0.5 * math.sin(math.radians(a))
        return (-0.75 if i % 3 == 1 else 0.55 if i % 3 == 0 else -0.1) - 0.5 * back

    def fold(z, rx, ry, gap, cy=0.0, thick=0.3, f=0.06):
        pts = band_ring(z, rx, ry, gap, thick, cy=cy)
        n = len(pts) // 2
        return [(x * (1 + (f if (i if i < n else 2 * n - 1 - i) % 2 else -f)), cy + (y - cy) * (1 + (f if (i if i < n else 2 * n - 1 - i) % 2 else -f)), zz) for i, (x, y, zz) in enumerate(pts)]

    gel.loft([band_ring(-4.9, 3.15, 2.5, 40, hem=hem, cy=-0.25), fold(-4.0, 2.95, 2.35, 38, cy=-0.2), fold(-2.6, 2.45, 1.95, 32, cy=-0.1, f=0.04), band_ring(-1.2, 1.95, 1.5, 24), band_ring(0.2, 2.35, 1.72, 27), band_ring(1.5, 2.75, 1.85, 30), band_ring(2.3, 2.65, 1.65, 34), band_ring(2.8, 1.7, 1.15, 44), band_ring(3.0, 1.25, 0.95, 52)])
    # a tall collar, and lapels folded back off the opening
    gel.loft([band_ring(2.75, 1.45, 1.1, 48, 0.24), band_ring(3.5, 1.95, 1.4, 56, 0.2, cy=-0.12), band_ring(3.95, 2.1, 1.5, 62, 0.16, cy=-0.2)])
    for s in (-1, 1):
        rows = [(s * 0.72, 1.72, -1.1), (s * 1.0, 1.86, 0.2), (s * 1.3, 1.86, 1.4), (s * 1.3, 1.6, 2.2), (s * 0.95, 1.25, 2.75)]
        w = [0.1, 0.5, 0.75, 0.7, 0.3]
        gel.loft([[(x - s * 0.06, y - 0.05, z), (x + s * ww, y + 0.02 - ww * 0.35, z + 0.1), (x + s * ww, y + 0.22 - ww * 0.35, z + 0.1), (x - s * 0.06, y + 0.2, z)] for (x, y, z), ww in zip(rows, w)])
        gold.tube([(x + s * (ww + 0.02), y + 0.12 - ww * 0.35, z + 0.1) for (x, y, z), ww in zip(rows, w)], [0.07] * 5, sides=4)
        for z, x, y in ((0.1, 1.42, 1.83), (0.75, 1.62, 1.78), (1.4, 1.72, 1.73)):
            lathe(gold, [(0.2, -0.06), (0.14, 0.12)], at=(s * x, y, z), rot=(-90, 0, -s * 24), seg=6)
        # braid down the skirt's opening edges
        edge = [(-1.25, 1.95, 1.5, 24, 0.0), (-2.6, 2.45, 1.95, 32, -0.1), (-4.0, 2.95, 2.35, 38, -0.2)]
        gold.tube([(s * math.sin(math.radians(g + 3)) * rx * 1.02, cy + math.cos(math.radians(g + 3)) * ry * 1.03, z) for z, rx, ry, g, cy in edge], [0.09, 0.09, 0.09], sides=4)
        # epaulettes: a board, a crescent, a fringe of bullion
        with put(T(s * 2.55, 0.0, 2.42, rot=(0, s * 14, 0)), gold):
            lathe(gold, [(0.85, -0.12), (0.95, 0.08), (0.72, 0.26), (0.3, 0.36)], seg=12, squash=(1.0, 1.12), tip=0.38)
            gold.loft([[(s * -0.4, -0.42, 0.1), (s * -1.15, -0.3, 0.14), (s * -1.15, 0.3, 0.14), (s * -0.4, 0.42, 0.1)], [(s * -0.4, -0.42, 0.34), (s * -1.15, -0.3, 0.36), (s * -1.15, 0.3, 0.36), (s * -0.4, 0.42, 0.34)]])
            for k in range(8):
                a = (k / 7 - 0.5) * 3.5
                c, sn = math.cos(a) * s, math.sin(a)
                gold.loft([[(c * 0.88 - sn * 0.13 * s, sn * 0.98 + abs(c) * 0.13, 0.0), (c * 0.88 + sn * 0.13 * s, sn * 0.98 - abs(c) * 0.13, 0.0), (c * 0.7, sn * 0.78, 0.0)], [(c * 1.0 - sn * 0.11 * s, sn * 1.1 + abs(c) * 0.11, -0.55), (c * 1.0 + sn * 0.11 * s, sn * 1.1 - abs(c) * 0.11, -0.55), (c * 0.84, sn * 0.92, -0.55)]], tip=(c * 0.98, sn * 1.06, -0.72))
        # a puffed, torn sleeve head under each epaulette (static: the arms turn inside it)
        gel.loft([[(s * x, math.cos(b) * r, z + math.sin(b) * r * 0.92) for b in [k / 10 * TAU for k in range(10)]] for x, r, z in ((1.9, 0.95, 1.55), (2.6, 1.08, 1.6), (3.15, 1.0, 1.45))])
    # belt and buckle
    hoop(gold, [oval(-1.42, 2.04, 1.6, seg=18), oval(-1.1, 2.0, 1.56, seg=18), oval(-1.1, 1.8, 1.36, seg=18), oval(-1.42, 1.8, 1.36, seg=18)])
    hoop(gold, [[(x, y, z) for x, z in pts] for pts, y in ((rect(-0.62, 0.62, -1.78, -0.74), 1.45), (rect(-0.62, 0.62, -1.78, -0.74), 1.78), (rect(-0.36, 0.36, -1.52, -1.0), 1.78), (rect(-0.36, 0.36, -1.52, -1.0), 1.45))])
    # waistcoat front below the ribs, and breeches: dark, just filling the opening
    gel.loft([oval(-3.6, 1.6, 1.2, seg=12), oval(-2.4, 1.7, 1.3, seg=12), oval(-1.2, 1.5, 1.15, seg=12), oval(-0.55, 1.3, 0.9, seg=12)])
    # ribs round the lantern heart
    gold.tube([(0, -0.7, -0.9), (0, -0.85, 0.6), (0, -0.75, 2.0), (0, -0.3, 2.9)], [0.3, 0.26, 0.26, 0.24], sides=6)
    for k, (z, wd, dp) in enumerate(((1.95, 1.25, 1.0), (1.35, 1.5, 1.25), (0.7, 1.5, 1.28), (0.05, 1.3, 1.1))):
        for s in (-1, 1):
            gold.tube([(0, -0.8, z + 0.25), (s * wd * 0.85, -0.45, z + 0.3), (s * wd, 0.35, z + 0.05), (s * wd * 0.66, dp, z - 0.25), (s * (0.3 if k < 2 else 0.62), dp + 0.12, z - 0.35)], [0.14, 0.17, 0.18, 0.17, 0.1], sides=5)
    gold.loft([[(-0.24, 1.0, 2.0), (0.24, 1.0, 2.0), (0.2, 1.16, 1.9), (-0.2, 1.16, 1.9)], [(-0.2, 1.22, 1.0), (0.2, 1.22, 1.0), (0.18, 1.4, 1.0), (-0.18, 1.4, 1.0)]], tip=(0, 1.36, 0.7))
    # the lantern: cap, base, six bars; a fat ghost flame for a heart
    lathe(gold, [(0.2, 1.36), (0.62, 1.14), (0.66, 1.02), (0.4, 1.0)], at=(0, 0.2, 0), seg=8)
    lathe(gold, [(0.4, -0.18), (0.66, -0.22), (0.6, -0.4), (0.2, -0.56)], at=(0, 0.2, 0), seg=8)
    for k in range(6):
        a = (k + 0.5) / 6 * TAU
        gold.tube([(math.cos(a) * 0.56, 0.2 + math.sin(a) * 0.56, -0.25), (math.cos(a) * 0.66, 0.2 + math.sin(a) * 0.66, 0.4), (math.cos(a) * 0.56, 0.2 + math.sin(a) * 0.56, 1.06)], [0.06, 0.06, 0.06], sides=4)
    lathe(heart, [(0.2, -0.2), (0.46, 0.1), (0.5, 0.4), (0.36, 0.7), (0.16, 0.94)], at=(0, 0.2, 0), seg=9, twist=0.2, tip=1.12)
    # barnacles over the coat, set on its surface at (angle, height)
    rows = [(-4.9, 3.15, 2.5, -0.25), (-4.0, 2.95, 2.35, -0.2), (-2.6, 2.45, 1.95, -0.1), (-1.2, 1.95, 1.5, 0.0), (0.2, 2.35, 1.72, 0.0), (1.5, 2.75, 1.85, 0.0), (2.3, 2.65, 1.65, 0.0)]
    for i, (a, z) in enumerate(((142, 0.9), (36, 0.5), (232, 1.5), (305, -0.4), (206, -2.8), (18, -2.9), (300, -3.3), (148, -2.7))):
        (z0, a0, b0, c0), (z1, a1, b1, c1) = next(pair for pair in zip(rows, rows[1:]) if pair[0][0] <= z <= pair[1][0])
        t = (z - z0) / (z1 - z0)
        rx, ry, cy = a0 + (a1 - a0) * t, b0 + (b1 - b0) * t, c0 + (c1 - c0) * t
        c, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
        n = Vector((c / rx, sn / ry, 0.04)).normalized()
        barnacles(gold, [((c * rx * 0.985, cy + sn * ry * 0.985, z), n)], rng, size=0.36, count=4, spread=0.5)
    for s in (-1, 1):
        barnacles(gold, [((s * 1.72, -0.56, 3.3), (s * 0.9, -0.45, -0.2))], rng, size=0.26, count=3, spread=0.36)
    # an embroidered anchor between the shoulders, and the half-belt's buttons
    with put(T(0, -1.66, 1.1, rot=(-3, 0, 180)), gold):
        for k, pts in enumerate((rect(-0.11, 0.11, -0.8, 0.75), rect(-0.5, 0.5, 0.35, 0.56), [(-0.95, -0.2), (-0.8, -0.75), (0, -1.1), (0.8, -0.75), (0.95, -0.2), (0.5, -0.58), (0, -0.78), (-0.5, -0.58)])):
            slab(gold, pts, -0.2, 0.2 + 0.025 * k)
        torus(gold, 0.2, 0.07, at=(0, 0.2, 0.92), rot=(90, 0, 0), seg=8, sides=4)
    for s in (-1, 1):
        lathe(gold, [(0.22, -0.1), (0.15, 0.14)], at=(s * 0.62, -1.5, -0.85), rot=(90, 0, 0), seg=6)
        # braid down the coat tails
        gold.tube([(s * 0.5, -1.62, -1.45), (s * 0.62, -2.12, -2.6), (s * 0.72, -2.6, -4.0)], [0.08, 0.08, 0.08], sides=4)

    # ------------------------------------------------------------------ legs: bucket-top sea boots
    for s, leg in ((-1, legl), (1, legr)):
        x = s * 1.15
        leg.tube([(x, 0.05, -2.5), (x + s * 0.05, 0.1, -3.9)], [0.72, 0.62], sides=9)
        lathe(leg, [(0.6, -4.35), (0.95, -3.8), (1.02, -3.45), (0.8, -3.42)], at=(x + s * 0.05, 0.08, 0), seg=10)
        leg.tube([(x + s * 0.05, 0.08, -4.2), (x + s * 0.08, 0.0, -5.5)], [0.64, 0.6], sides=9)
        leg.loft([[(x + s * 0.1 + dx * w, y, z) for dx, z in ((-1, -6.5), (1, -6.5), (1, -6.5 + h * 0.55), (0.55, -6.5 + h), (-0.55, -6.5 + h), (-1, -6.5 + h * 0.55))] for y, w, h in ((-0.85, 0.5, 0.95), (-0.4, 0.68, 1.25), (0.35, 0.74, 1.1), (1.0, 0.78, 0.8), (1.45, 0.66, 0.6), (1.7, 0.36, 0.4))])
        leg.box((1.1, 0.5, 0.3), at=(x + s * 0.1, -0.64, -6.3))
        leg.box((0.7, 0.2, 0.42), at=(x + s * 0.1, 0.62, -5.35), rot=(-38, 0, 0))  # buckle strap
        torus(leg, 0.66, 0.09, at=(x + s * 0.08, 0.02, -5.1), seg=9, sides=3)

    # ------------------------------------------------------------------ left arm: a gilded contraption with a hook
    arml.tube([(-2.6, 0, 1.75), (-3.2, 0.05, 1.2), (-3.65, 0.1, 0.5)], [0.6, 0.55, 0.48], sides=8)
    arml.ball(0.62, at=(-3.7, 0.12, 0.25), subdiv=2)
    lathe(arml, [(0.36, -0.75), (0.5, -0.6), (0.5, 0.6), (0.36, 0.75)], at=(-3.7, 0.12, 0.25), rot=(0, 90, 0), seg=8)
    with put(T(-3.72, 0.3, 0.05, rot=(58, 0, 6)) @ T(rot=(0, 0, -62)), arml):
        # local -Z runs down the forearm, towards the hook
        lathe(arml, [(0.4, -2.4), (0.56, -2.3), (0.62, -1.9), (0.5, -0.9), (0.42, 0.1)], seg=9)
        for z in (-0.6, -1.25):
            torus(arml, 0.54 + (0.06 if z < -1 else 0), 0.1, at=(0, 0, z), seg=10, sides=4)
        for k in range(4):
            a = k / 4 * TAU + 0.4
            lathe(arml, [(0.12, 0), (0.08, 0.14)], at=(math.cos(a) * 0.58, math.sin(a) * 0.58, -1.9), rot=(0, 90, math.degrees(a)), seg=5)
        lathe(arml, [(0.3, -2.75), (0.44, -2.6), (0.4, -2.35)], seg=8)
        arml.tube([(0, 0, -2.6), (0, -0.15, -3.15), (0, 0.1, -3.8), (0, 0.8, -4.15), (0, 1.5, -3.8), (0, 1.75, -3.1)], [0.26, 0.27, 0.32, 0.32, 0.27, 0.18], sides=7, tip=(0, 1.62, -2.35))

    # ------------------------------------------------------------------ right arm: sleeve, big cuff, and the anchor
    armr.loft([[(x + math.cos(b) * r * 0.9, y + math.sin(b) * r * 0.6, z + math.sin(b) * r * 0.75 + math.cos(b) * r * 0.5) for b in [k / 10 * TAU for k in range(10)]] for x, y, z, r in ((2.55, 0, 1.7, 0.74), (3.3, 0.02, 1.0, 0.72), (3.8, 0.15, 0.2, 0.66))])
    armr.loft([[(x + math.cos(b) * r, y, z + math.sin(b) * r) for b in [k / 10 * TAU for k in range(10)]] for x, y, z, r in ((3.75, -0.15, 0.1, 0.5), (3.85, 0.3, 0.0, 0.7), (3.9, 1.0, -0.1, 0.66), (3.9, 1.25, -0.12, 0.6))])
    armr.loft([[(3.9 + math.cos(b) * r, y, -0.12 + math.sin(b) * r) for b in [k / 10 * TAU for k in range(10)]] for y, r in ((0.95, 0.72), (0.88, 0.98), (1.6, 1.08), (1.66, 0.9))])  # turned-back cuff
    hx, hy, hz = 3.9, 2.05, -0.12
    # gauntlet fist (corroded like the anchor), then the anchor: crown up, flukes fore and aft
    anchor.tube([(3.9, 1.4, -0.12), (3.9, 1.8, -0.12)], [0.46, 0.5], sides=7)
    for k in range(4):
        z = hz - 0.45 + k * 0.3
        anchor.tube([(hx - 0.5, 1.75, z), (hx - 0.55, 2.35, z), (hx + 0.1, 2.55, z), (hx + 0.5, 2.3, z)], [0.18, 0.2, 0.2, 0.15], sides=5)
    anchor.box((1.0, 0.7, 1.15), at=(hx, 1.85, hz))
    with put(T(hx, hy, hz, rot=(-6, 5, 18)), anchor):
        def o8(h, z, c=0.35):
            k = h * (1 - c)
            return [(-h, -k, z), (-k, -h, z), (k, -h, z), (h, -k, z), (h, k, z), (k, h, z), (-k, h, z), (-h, k, z)]

        anchor.loft([o8(0.3, -2.9), o8(0.32, -2.4), o8(0.3, 0.0), o8(0.4, 4.2), o8(0.56, 5.0), o8(0.4, 5.5)])
        torus(anchor, 0.55, 0.14, at=(0, 0, -3.35), rot=(90, 0, 0), seg=8, sides=4)
        anchor.loft([[(x, y * w, -2.25 + z) for x, z in ((-1.5, -0.2), (1.5, -0.2), (1.5, 0.2), (-1.5, 0.2))] for y, w in ((-0.22, 1.0), (0.22, 1.0))])  # iron stock
        for s in (-1, 1):
            lathe(anchor, [(0.18, 0), (0.3, 0.12), (0.2, 0.34)], at=(s * 1.45, 0, -2.25), rot=(0, 90 * s, 0), seg=6)
            rings = []
            for y, z, r in ((0.0, 4.9, 0.6), (0.9, 4.8, 0.52), (1.65, 4.2, 0.42), (2.1, 3.3, 0.3)):
                ang = min(1.35, y * 0.62)
                ny, nz = math.sin(ang), math.cos(ang)
                rings.append([(u * r * 0.8, s * (y + ny * v * r), z + nz * v * r) for u, v in ((-0.6, -1), (0.6, -1), (1, -0.5), (1, 0.5), (0.6, 1), (-0.6, 1), (-1, 0.5), (-1, -0.5))])
            anchor.loft(rings, tip=(0, s * 2.2, 2.5))
            anchor.loft([[(x, s * y, z) for x, y, z in ((0, 1.35, 4.3), (-0.95, 1.62, 3.7), (-0.6, 1.95, 2.95), (0, 2.1, 2.6), (0.6, 1.95, 2.95), (0.95, 1.62, 3.7))], [(x * 0.85, s * (y - 0.26), z - 0.1) for x, y, z in ((0, 1.35, 4.3), (-0.95, 1.62, 3.7), (-0.6, 1.95, 2.95), (0, 2.1, 2.7), (0.6, 1.95, 2.95), (0.95, 1.62, 3.7))]])
        lathe(anchor, [(0.6, 4.6), (0.72, 4.9), (0.6, 5.3), (0.3, 5.62)], seg=8, tip=5.8)
        for z in (1.4, 2.9):
            anchor.loft([o8(0.5, z), o8(0.52, z + 0.32)])
        rs = rng_for("AdmiralAnchor")
        barnacles(anchor, [((0, 0.38, 3.6), (0, 1, 0)), ((0.36, 0, 1.0), (1, 0, 0))], rs, size=0.24, count=2, spread=0.36)
    link_chain(anchor, [(3.75, 1.9, -3.5), (3.5, 1.7, -4.4), (3.6, 1.2, -5.0), (3.2, 0.9, -5.6)], size=0.42, thick=0.1, seg=6, sides=3)

    # ------------------------------------------------------------------ the head
    hm = T(0, 0.3, 4.15, s=2.75)
    skull_head(head, hat, hm, seg=14, teeth=6, brow=(-0.03, -0.03))
    with put(hm, head, eyes):
        for s in (-1, 1):
            lathe(eyes, [(0.105, -0.04), (0.11, 0.015), (0.05, 0.05)], at=(s * 0.2, 0.465, 0.05), rot=(-90, 0, -s * 14), seg=8)
            # flames licking up out of the sockets
            eyes.loft([[(s * 0.2 + dx, 0.5 + dy, 0.12) for dx, dy in ((-0.06, 0), (0, 0.035), (0.06, 0), (0, -0.03))], [(s * 0.23 + dx * 0.6, 0.52 + dy * 0.6, 0.24) for dx, dy in ((-0.06, 0), (0, 0.035), (0.06, 0), (0, -0.03))]], tip=(s * 0.3, 0.5, 0.42))
        rs = rng_for("AdmiralFace")
        barnacles(head, [((0.42, 0.2, 0.28), (0.8, 0.5, 0.3)), ((-0.36, 0.34, -0.2), (-0.6, 0.8, -0.1))], rs, size=0.09, count=3, spread=0.15, seg=5)
    lathe(head, [(0.4, 2.4), (0.34, 2.8), (0.46, 3.1), (0.36, 3.4)], at=(0, 0.0, 0), seg=8)  # neck
    # tricorne, with ivory braid and a skull badge on the head's own piece
    hatm = T(0, 0.1, 5.08, rot=(5, 4, 0), s=2.5)
    tricorne(hat, head, hatm, seg=18, crown=0.66)
    with put(hatm, head, hat):
        relief_skull(head, hat, T(0, 0.52, 0.42, rot=(14, 0, 0), s=0.36), y0=-0.2, depth=0.3, teeth=0)
        for s in (-1, 1):
            bone_stick(head, (s * 0.26, 0.46, 0.2), (-s * 0.22, 0.5, 0.36), 0.04)

    # ------------------------------------------------------------------ the beard: kelp tentacles along the jaw
    jaw.tube([(-1.05, 0.2, 3.7), (-0.98, 0.5, 3.15), (-0.62, 1.2, 2.75), (0, 1.5, 2.65), (0.62, 1.2, 2.75), (0.98, 0.5, 3.15), (1.05, 0.2, 3.7)], [0.22, 0.32, 0.42, 0.46, 0.42, 0.32, 0.22], sides=7)
    locks = [(-1.02, 0.45, 3.3, -1.7, 0.95, 2.2, -2.0, 1.7, 1.1, -1.5, 2.1, 0.35, 0.34), (1.02, 0.45, 3.3, 1.75, 0.9, 2.3, 2.15, 1.6, 1.3, 1.75, 2.1, 0.5, 0.34), (-0.85, 0.8, 3.0, -1.25, 1.6, 2.1, -1.45, 2.1, 0.9, -1.95, 2.5, 0.0, 0.36), (0.85, 0.8, 3.0, 1.3, 1.6, 2.1, 1.5, 2.1, 0.95, 1.2, 2.55, 0.05, 0.36), (-0.5, 1.2, 2.8, -0.8, 1.95, 2.2, -0.75, 2.3, 1.6, -1.15, 2.6, 1.15, 0.36), (0.5, 1.2, 2.8, 0.8, 1.95, 2.2, 0.8, 2.3, 1.55, 0.5, 2.7, 1.2, 0.36), (0.0, 1.4, 2.8, -0.1, 2.0, 2.35, 0.12, 2.25, 1.9, -0.1, 2.5, 1.6, 0.38)]
    for x0, y0, z0, x1, y1, z1, x2, y2, z2, x3, y3, z3, r in locks:
        jaw.tube([(x0, y0, z0), (x1, y1, z1), (x2, y2, z2), (x3, y3, z3)], [r, r * 0.9, r * 0.66, r * 0.4], sides=6, tip=(x3 + (x3 - x2) * 0.5 + 0.1, y3 + 0.25, z3 + 0.15))
        for t in (0.5,):  # suckers
            px = x1 + (x2 - x1) * t
            py, pz = y1 + (y2 - y1) * t, z1 + (z2 - z1) * t
            lathe(jaw, [(0.12, 0), (0.08, 0.08)], at=(px, py + r * 0.62, pz + 0.05), rot=(-80, 0, 0), seg=5)
    for s in (-1, 1):  # a moustache of two flat fronds, curling at the ends
        jaw.tube([(s * 0.12, 1.62, 3.12), (s * 0.7, 1.75, 3.05), (s * 1.35, 1.5, 2.85), (s * 1.75, 1.4, 3.2)], [0.2, 0.26, 0.2, 0.08], sides=5, tip=(s * 1.7, 1.35, 3.5))
    return [gel, gold, heart, arml, armr, anchor, head, hat, eyes, jaw, legl, legr]


# =============================================================================== the trophy hat


def admiral_tricorne():
    """Admiral Barnacle's tricorne, sized for a player's head: navy felt, gold braid, barnacles, and a
    tiny crab that has made the brim its home."""
    rng = rng_for("AdmiralTricorne")
    felt = P("Felt", "Fabric", (36, 54, 92))
    braid = P("Braid", "Metal", GOLD, variant="Gold")
    barn = P("Barnacles", "Limestone", BARNACLE)
    crab = P("Crab", "SmoothPlastic", (218, 84, 62))
    eyes = P("CrabEyes", "SmoothPlastic", (250, 250, 244))
    kelp = P("Kelp", "LeafyGrass", KELP)
    accent = P("Accent", "Metal", (255, 226, 140), variant="Gold")
    m = T(0, -0.02, 0.3, rot=(-4, 0, 0), s=1.34)
    tricorne(felt, braid, m, seg=30, crown=0.62)
    with put(m, braid, felt, accent, barn, crab, eyes, kelp):
        # hat band with a cord
        hoop(braid, [oval(0.15, 0.53, 0.53, seg=20), oval(0.24, 0.535, 0.535, seg=20), oval(0.24, 0.46, 0.46, seg=20), oval(0.15, 0.46, 0.46, seg=20)])
        # cockade on the left side: a rosette over a skull-and-anchor badge
        with put(T(-0.5, 0.34, 0.36, rot=(0, 0, 56)), accent, felt):
            slab(accent, ngon(0.16, 10), -0.06, 0.07, 0.03, 0.0)
            slab(felt, ngon(0.105, 8), 0.0, 0.085)
            relief_skull(accent, felt, T(0, 0.08, 0.0, s=0.17), y0=-0.05, depth=0.3, teeth=0)
        # studs along the brim, just under the braid
        for k in range(15):
            a = math.pi / 2 + (k + 0.5) / 15 * TAU
            t = 1 - abs((((k + 0.5) / 15 * 3 + 0.5) % 1.0) - 0.5) * 2
            rim = Vector((0.64 + 0.5 * t**1.7, 0, 0.6 - 0.5 * t**1.3))
            base = Vector((0.62, 0, 0.0))
            p = base.lerp(rim, 0.78)
            n = Vector((rim.z - base.z, 0, -(rim.x - base.x))).normalized()
            p = p + n * 0.012
            lathe(accent, [(0.036, -0.02), (0.022, 0.022)], at=(math.cos(a) * p.x, math.sin(a) * p.x, p.z), rot=(0, math.degrees(math.atan2(n.x, n.z)), math.degrees(a)), seg=5)
        # barnacles on the brim and crown
        barnacles(barn, [((0.34, 0.34, 0.36), (0.6, 0.6, 0.4)), ((-0.1, -0.46, 0.4), (-0.1, -0.9, 0.4)), ((0.42, -0.2, 0.36), (0.8, -0.4, 0.4))], rng, size=0.085, count=4, spread=0.13, seg=6)
        barnacles(barn, [((-0.3, 0.1, 0.56), (-0.3, 0.1, 1))], rng, size=0.07, count=3, spread=0.1, seg=6)
        # a frilled plume of kelp tucked in the band, curling back over the brim
        for path, w, side in (
            ([(-0.46, -0.1, 0.16), (-0.6, -0.26, 0.5), (-0.68, -0.48, 0.72), (-0.72, -0.76, 0.76), (-0.72, -1.02, 0.62), (-0.68, -1.2, 0.38), (-0.64, -1.28, 0.2)], 0.15, (1, 0.1, 0.35)),
            ([(-0.5, -0.02, 0.16), (-0.68, -0.06, 0.46), (-0.86, -0.16, 0.62), (-1.02, -0.32, 0.58), (-1.1, -0.46, 0.42)], 0.1, (0.3, 1, 0.1)),
        ):
            n = len(path)
            ribbon(kelp, path, [w * (1.2 if i % 2 else 0.72) * (0.4 if i == 0 else 1.0) * (1 - 0.35 * i / n) for i in range(n)], side, 0.022)
        # the crab: sitting on the front right of the brim, claws up
        with put(T(0.5, 0.52, 0.4, rot=(10, -10, -38), s=0.62), crab, eyes, felt):
            lathe(crab, [(0.1, -0.06), (0.22, 0.02), (0.22, 0.08), (0.12, 0.16)], seg=10, squash=(1.2, 0.85), tip=0.18)
            for s in (-1, 1):
                for k in range(3):
                    a = (k - 1) * 0.5
                    crab.tube([(s * 0.2, -0.02 + a * 0.2, 0.03), (s * 0.36, a * 0.3, 0.1), (s * 0.44, a * 0.4, -0.06)], [0.035, 0.035, 0.015], sides=4)
                crab.tube([(s * 0.2, 0.12, 0.06), (s * 0.32, 0.22, 0.1), (s * 0.34, 0.26, 0.2)], [0.04, 0.045, 0.05], sides=5)
                crab.loft([[(s * 0.34 + dx, 0.26, 0.2 + dz) for dx, dz in ((-0.07, 0), (0.07, 0), (0.11, 0.1), (0.07, 0.24), (0.02, 0.1), (-0.03, 0.24), (-0.1, 0.1))], [(s * 0.34 + dx, 0.33, 0.2 + dz) for dx, dz in ((-0.07, 0), (0.07, 0), (0.11, 0.1), (0.07, 0.24), (0.02, 0.1), (-0.03, 0.24), (-0.1, 0.1))]])
                crab.tube([(s * 0.08, 0.15, 0.1), (s * 0.09, 0.18, 0.22)], [0.025, 0.02], sides=4)
                eyes.ball(0.05, at=(s * 0.09, 0.19, 0.25), subdiv=1)
                felt.ball(0.022, at=(s * 0.085, 0.235, 0.255), subdiv=1)
    return [felt, braid, barn, crab, eyes, kelp, accent]


# =============================================================================== registry


def _fit(pieces, kind):
    for p in pieces:
        p.bone = "Root"
        p.ref = ROOT[kind]
    return pieces


MODELS = {
    "DrownedBones_Body": lambda: _fit(drowned_bones(), "DrownedBones"),
    "BarnacleCrab_Body": lambda: _fit(barnacle_crab(), "BarnacleCrab"),
    "Tidecaller_Body": lambda: _fit(tidecaller(), "Tidecaller"),
    "DrownedWisp_Body": lambda: _fit(drowned_wisp(), "DrownedWisp"),
    "GildedMimic_Body": lambda: _fit(gilded_mimic(), "GildedMimic"),
    "AdmiralBarnacle_Body": lambda: _fit(admiral_barnacle(), "AdmiralBarnacle"),
    "AdmiralTricorne_Head": lambda: _fit_armor(admiral_tricorne(), "Head", "Head"),
}
