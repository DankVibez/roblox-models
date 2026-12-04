"""Hand props for things to do in town (Bot in an RPG, PLAN.md §11.9): a fishing rod and its bobber, and what you
carry on an errand: a loaf, a lump of iron ore, a bag of buns, a ring box, a cup of water, a fish, a parcel and a
letter.

Held props are built round the grip at the origin, in the hand's frame like the townsfolk's props (npcs.py): +Y to
the front, +Z up. The rod points along +Y, rising a little, its tip at (0, 6.4, 0.95). The bobber floats with its
waterline at z = 0.
"""

import math

from lowpoly import Piece
from npc_kit import TAU, bead, cap_dome, disc, fabric, leather, lerp, metal, rr, shade, smooth, wood

CORK = (196, 150, 98)
BLANK = (66, 58, 52)
BRASS = (206, 166, 84)
CRUST = (196, 120, 52)
CRUST_DARK = (150, 82, 36)
CRUMB = (246, 222, 172)
PAPER = (214, 180, 132)
TWINE = (236, 214, 170)
WAX = (196, 40, 44)


def rock(name, color):
    return Piece(name, "Slate", color, collide="None")


def tip_y(y, length=6.4, rise=0.95):
    """How high the rod is at `y` along it (it bows up a touch toward the tip)."""
    t = max(0.0, y) / length
    return rise * (t * 0.7 + t * t * 0.3)


def prop_fishing_rod():
    cork, blank, reel, guide = wood("Grip", CORK), smooth("Rod", BLANK), metal("Reel", BRASS), metal("Guides", (196, 200, 210))
    # the cork handle with a butt cap, the fist round its middle
    cork.tube([(0, -0.7, 0), (0, -0.6, 0), (0, 0.45, 0), (0, 0.55, 0)], [0.1, 0.125, 0.115, 0.1], sides=8)
    reel.tube([(0, -0.76, 0), (0, -0.68, 0)], [0.08, 0.13], sides=8)
    reel.tube([(0, 0.52, 0), (0, 0.62, 0)], [0.12, 0.09], sides=8)
    # the blank: thick at the handle, a whip at the tip
    ys = [0.6, 1.5, 2.6, 3.8, 5.0, 6.4]
    blank.tube([(0, y, tip_y(y)) for y in ys], [0.07, 0.058, 0.047, 0.036, 0.026, 0.018], sides=6)
    # the reel under the handle: a drum on a foot, and a crank on the left
    reel.box((0.08, 0.3, 0.16), at=(0, 0.05, -0.16))
    disc(reel, (0, 0.05, -0.36), 0.2, t=0.18, seg=10, facing="x")
    line = smooth("Line", (236, 236, 226))
    disc(line, (0.1, 0.05, -0.36), 0.15, t=0.02, seg=10, facing="x")
    reel.tube([(-0.12, 0.05, -0.36), (-0.24, 0.05, -0.36), (-0.24, 0.05, -0.5)], [0.025, 0.025, 0.025], sides=4)
    bead(cork, (-0.24, 0.05, -0.55), 0.05, seg=5)
    # line guides along the underside, smaller toward the tip, and the tip ring
    for y in (1.6, 2.8, 3.9, 4.9, 5.8):
        z = tip_y(y)
        r = lerp(0.1, 0.05, y / 6.4)
        guide.tube([(0, y, z - 0.02), (0, y, z - r - 0.06)], [0.012, 0.012], sides=4)
        pts = [(r * 0.9 * math.cos(a), y, z - r - 0.06 + r * 0.9 * math.sin(a)) for a in (j / 6 * TAU for j in range(7))]
        guide.tube(pts, [0.014] * 7, sides=4)
    bead(guide, (0, 6.42, tip_y(6.4)), 0.035, seg=5)
    return [cork, blank, reel, guide, line]


def prop_bobber():
    red, white, stick = smooth("BobberTop", (226, 52, 44)), smooth("BobberBottom", (246, 244, 236)), smooth("Antenna", (250, 220, 70))
    cap_dome(red, [(0.0, 0.24, 0.24, 0, 0), (0.12, 0.22, 0.22, 0, 0), (0.22, 0.12, 0.12, 0, 0)], seg=12, n=2, tip=(0, 0, 0.28))
    cap_dome(white, [(0.0, 0.24, 0.24, 0, 0), (-0.14, 0.2, 0.2, 0, 0), (-0.26, 0.08, 0.08, 0, 0)], seg=12, n=2, tip=(0, 0, -0.3))
    white.tube([(0, 0, 0.0), (0, 0, 0.02)], [0.245, 0.245], sides=12)
    stick.tube([(0, 0, 0.26), (0, 0, 0.62)], [0.03, 0.02], sides=5)
    bead(stick, (0, 0, 0.64), 0.04, seg=5)
    return [red, white, stick]


def prop_loaf():
    """A crusty loaf held across the fist, the scored top facing up."""
    crust, dark, flour = smooth("Crust", CRUST), smooth("Scores", CRUST_DARK), smooth("Flour", (250, 244, 230))
    y, z = 0.32, 0.12
    rows = [(-0.62, 0.1, 0.12), (-0.5, 0.2, 0.24), (-0.2, 0.26, 0.31), (0.2, 0.26, 0.31), (0.5, 0.2, 0.24), (0.62, 0.1, 0.12)]
    crust.loft([[(x, y + hw * math.cos(a), z + hh * max(-0.55, math.sin(a))) for a in (j / 10 * TAU for j in range(10))] for x, hw, hh in rows])
    for k in range(4):
        x = -0.36 + k * 0.24
        dark.loft([[(x - 0.05, y - 0.13, z + 0.27), (x + 0.03, y - 0.13, z + 0.3), (x + 0.03, y - 0.11, z + 0.31), (x - 0.05, y - 0.11, z + 0.28)], [(x + 0.06, y + 0.13, z + 0.27), (x + 0.14, y + 0.13, z + 0.3), (x + 0.14, y + 0.11, z + 0.31), (x + 0.06, y + 0.11, z + 0.28)]])
    for x, yy in ((-0.24, -0.06), (0.02, 0.1), (0.28, -0.04)):
        bead(flour, (x, y + yy, z + 0.3), 0.05, seg=5, squash=(1.4, 1, 0.3))
    return [crust, dark, flour]


def prop_ore():
    """A lump of iron ore in the fist: dark rock, rusty streaks, a few bright flecks."""
    stone, rust, fleck = rock("Ore", (128, 120, 124)), rock("Rust", (172, 96, 56)), metal("Iron", (196, 198, 206))
    stone.ball(0.42, at=(0, 0.34, 0.18), squash=(1.0, 0.9, 0.8), subdiv=1)
    stone.ball(0.26, at=(0.24, 0.42, 0.34), squash=(1, 0.9, 0.8), subdiv=1)
    stone.ball(0.24, at=(-0.22, 0.24, 0.32), squash=(1, 0.9, 0.9), subdiv=1)
    for x, yy, zz, r in ((0.3, 0.1, 0.1, 0.12), (-0.28, 0.4, 0.06, 0.1), (0.06, 0.66, 0.3, 0.11)):
        rust.ball(r, at=(x, yy, zz), squash=(1.2, 0.6, 0.8), subdiv=1)
    for x, yy, zz in ((0.12, 0.08, 0.36), (-0.1, 0.6, 0.42), (0.36, 0.5, 0.4), (-0.36, 0.2, 0.3)):
        bead(fleck, (x, yy, zz), 0.045, seg=5)
    return [stone, rust, fleck]


def prop_buns():
    """A paper bag of buns hanging from the fist, three peeking out of the top."""
    bag, fold, bun, glaze = fabric("Bag", PAPER), fabric("Fold", shade(PAPER, 0.82), ), smooth("Buns", (214, 150, 74)), smooth("Glaze", (246, 228, 196))
    bag.loft([rr(-1.2, 0.34, 0.26, r=0.06, k=1), rr(-0.5, 0.36, 0.28, r=0.06, k=1), rr(-0.3, 0.37, 0.29, r=0.06, k=1)])
    fold.loft([rr(-0.34, 0.375, 0.29, r=0.06, k=1), rr(-0.26, 0.385, 0.3, r=0.06, k=1)])
    for x, yy, zz in ((-0.16, -0.08, -0.26), (0.14, 0.06, -0.24), (0.0, 0.0, -0.16)):
        bun.ball(0.19, at=(x, yy, zz), squash=(1, 1, 0.75), subdiv=1)
        bead(glaze, (x, yy, zz + 0.13), 0.08, seg=5, squash=(1.2, 1.2, 0.3))
    fold.tube([(-0.3, 0, -0.3), (-0.2, 0, 0.0), (0.2, 0, 0.0), (0.3, 0, -0.3)], [0.03, 0.03, 0.03, 0.03], sides=4)
    return [bag, fold, bun, glaze]


def prop_ring_box():
    """A little velvet box held out in front, open, a gold ring with a stone in it."""
    velvet, satin, gold, gem = fabric("Box", (104, 40, 120)), fabric("Lining", (236, 226, 240)), metal("Ring", (236, 190, 72)), smooth("Stone", (80, 210, 230))
    y, z = 0.4, 0.1
    velvet.box((0.46, 0.42, 0.22), at=(0, y, z))
    satin.box((0.38, 0.34, 0.03), at=(0, y, z + 0.11))
    # the lid, open back
    velvet.box((0.46, 0.06, 0.4), at=(0, y - 0.24, z + 0.3), rot=(-12, 0, 0))
    satin.box((0.38, 0.02, 0.32), at=(0, y - 0.2, z + 0.3), rot=(-12, 0, 0))
    pts = [(0.11 * math.cos(a), y, z + 0.2 + 0.11 * math.sin(a)) for a in (j / 10 * TAU for j in range(11))]
    gold.tube(pts, [0.03] * 11, sides=5)
    bead(gem, (0, y, z + 0.34), 0.06, seg=6)
    return [velvet, satin, gold, gem]


def prop_cup():
    """A wooden cup of water from the well."""
    cup, hoop = wood("Cup", (150, 100, 58)), metal("Hoops", BRASS)
    water = Piece("Water", "Glass", (120, 190, 230), collide="None", transparency=0.3)
    cy = 0.42
    cap_dome(cup, [(-0.3, 0.22, 0.22, 0, cy), (-0.2, 0.25, 0.25, 0, cy), (0.26, 0.24, 0.24, 0, cy), (0.3, 0.21, 0.21, 0, cy)], seg=10, n=2)
    for zz in (-0.16, 0.18):
        cap_dome(hoop, [(zz - 0.04, 0.262, 0.262, 0, cy), (zz + 0.04, 0.255, 0.255, 0, cy)], seg=10, n=2)
    cap_dome(water, [(0.2, 0.2, 0.2, 0, cy), (0.24, 0.2, 0.2, 0, cy)], seg=10, n=2)
    return [cup, hoop, water]


def prop_fish():
    """A fish held up by the tail, hanging below the fist."""
    body, belly, fin, eye = smooth("Fish", (110, 150, 176)), smooth("Belly", (226, 232, 228)), smooth("Fins", (236, 176, 70)), smooth("Eye", (30, 30, 34))
    rings = []
    for zz, w, d in ((-0.14, 0.03, 0.08), (-0.34, 0.06, 0.2), (-0.7, 0.12, 0.32), (-1.06, 0.13, 0.32), (-1.36, 0.1, 0.22)):
        rings.append([(w * math.cos(a), 0.06 + d * math.sin(a), zz) for a in (j / 8 * TAU for j in range(8))])
    body.loft(rings, tip=(0, 0.06, -1.58))
    belly.loft([[(0.1 * math.cos(a) * 0.9, 0.06 - 0.24 + 0.05 * math.sin(a), zz) for a in (j / 6 * TAU for j in range(6))] for zz in (-0.6, -1.2)])
    fin.loft([[(-0.02, 0.06 - 0.06, -0.04), (0.02, 0.06 - 0.06, -0.04), (0.02, 0.06 + 0.06, -0.04), (-0.02, 0.06 + 0.06, -0.04)], [(-0.02, 0.06 - 0.26, 0.12), (0.02, 0.06 - 0.26, 0.12), (0.02, 0.06 + 0.26, 0.12), (-0.02, 0.06 + 0.26, 0.12)]])
    fin.loft([[(-0.02, 0.06 + 0.3, -0.7), (0.02, 0.06 + 0.3, -0.7), (0.02, 0.06 + 0.3, -1.0), (-0.02, 0.06 + 0.3, -1.0)], [(-0.02, 0.06 + 0.46, -0.78), (0.02, 0.06 + 0.46, -0.78), (0.02, 0.06 + 0.42, -1.04), (-0.02, 0.06 + 0.42, -1.04)]])
    for s in (-1, 1):
        bead(eye, (s * 0.1, 0.06 + 0.12, -1.32), 0.04, seg=5)
    return [body, belly, fin, eye]


def prop_parcel():
    """A parcel in brown paper and string, held in front of the fist, with a wax seal."""
    paper, string, seal = fabric("Paper", PAPER), fabric("String", TWINE), smooth("Seal", WAX)
    y, z = 0.4, 0.18
    paper.box((0.9, 0.62, 0.5), at=(0, y, z))
    string.box((0.06, 0.64, 0.52), at=(0, y, z))
    string.box((0.92, 0.06, 0.52), at=(0, y, z))
    string.box((0.92, 0.64, 0.02), at=(0, y, z + 0.25))
    bead(seal, (0.18, y + 0.12, z + 0.26), 0.07, seg=6, squash=(1, 1, 0.4))
    string.tube([(0, y, z + 0.26), (0.06, y - 0.1, z + 0.34), (0.12, y - 0.04, z + 0.28)], [0.02, 0.02, 0.02], sides=4)
    string.tube([(0, y, z + 0.26), (-0.08, y - 0.08, z + 0.33), (-0.12, y + 0.02, z + 0.28)], [0.02, 0.02, 0.02], sides=4)
    return [paper, string, seal]


def prop_letter():
    """A folded letter held upright, sealed in red wax."""
    paper, seal, ink = fabric("Envelope", (240, 230, 206)), smooth("Seal", WAX), fabric("Ink", (90, 74, 66))
    y = 0.3
    paper.box((0.86, 0.04, 0.56), at=(0, y, 0.34))
    paper.loft([[(-0.43, y + 0.021, 0.62), (0.43, y + 0.021, 0.62), (0.43, y + 0.03, 0.6), (-0.43, y + 0.03, 0.6)], [(0, y + 0.021, 0.36), (0.001, y + 0.021, 0.36), (0.001, y + 0.03, 0.36), (0, y + 0.03, 0.36)]])
    bead(seal, (0, y + 0.04, 0.38), 0.08, seg=6, squash=(1, 0.4, 1))
    for k in range(3):
        ink.box((0.34 - k * 0.06, 0.01, 0.025), at=(-0.18, y + 0.026, 0.2 - k * 0.06))
    return [paper, seal, ink]


MODELS = {
    "PropFishingRod": prop_fishing_rod,
    "PropBobber": prop_bobber,
    "PropLoaf": prop_loaf,
    "PropOre": prop_ore,
    "PropBuns": prop_buns,
    "PropRingBox": prop_ring_box,
    "PropCup": prop_cup,
    "PropFish": prop_fish,
    "PropParcel": prop_parcel,
    "PropLetter": prop_letter,
}
