"""The townsfolk: twelve outfits for R15 characters, and what they hold.

Every outfit is a set of models named <Outfit>_<BodyPart>, fitted to the body like armor (see armor.py
and npc_kit.py). The head carries the face as separate pieces (EyeWhites, Pupils, Lids, Brows, Nose,
Mouth...): take the default face decal off, keep Lids invisible, and show them for a blink. SKIN has
each outfit's skin tone, for the body parts underneath.

Props (NpcProp*) are built round the grip at the origin, in the hand's frame: +Y to the front, +Z up.
"""

import math

import bmesh
from mathutils import Matrix

from lowpoly import Piece, rng_for
from npc_kit import (
    HEAD_PIVOT,
    HEAD_SCALE,
    LONG,
    REF,
    ROUND,
    SOFT,
    SQUARE,
    TAU,
    bare_hand,
    bead,
    beard,
    blush,
    brim,
    cap_dome,
    cuff,
    cull,
    disc,
    fabric,
    face,
    feather,
    fingers,
    forearm,
    glove,
    goggle,
    leather,
    legging,
    lerp,
    linx,
    lock,
    loop,
    metal,
    moustache,
    oval,
    panel,
    part,
    part,
    rr,
    shade,
    sheet,
    Shell,
    shin,
    shoe,
    skirt,
    sleeve,
    smooth,
    tilt,
    tubeshell,
    visor,
    wood,
)

SKIN = {
    "NpcMerchant": (226, 176, 136),
    "NpcSmith": (218, 150, 116),
    "NpcJeweller": (242, 210, 184),
    "NpcGuard": (148, 100, 70),
    "NpcSailor": (204, 146, 104),
    "NpcDocker": (108, 72, 52),
    "NpcFishwife": (240, 190, 162),
    "NpcFarmer": (238, 184, 146),
    "NpcBaker": (236, 190, 156),
    "NpcLady": (156, 104, 74),
    "NpcScholar": (234, 198, 162),
    "NpcBard": (222, 170, 130),
}

BRASS = (206, 166, 84)
GOLD = (236, 190, 72)
IRON = (96, 98, 106)
STEEL = (150, 154, 164)
SOLE = (54, 40, 30)
WHITE = (244, 240, 230)


def body(belly=0.0, hips=0.0, off=0.0, chest=0.0):
    """The shells of an upper and a lower torso, with as much belly as wanted."""
    up = Shell([
        (-0.92, 1.02 + off, 0.575 + off, 0.565 + off, belly * 0.7),
        (-0.4, 1.025 + off, 0.59 + off, 0.57 + off, belly),
        (0.15, 1.03 + off, 0.595 + off, 0.575 + off, belly * 0.62 + chest),
        (0.62, 1.035 + off, 0.595 + off, 0.575 + off, belly * 0.1 + chest * 0.5),
        (0.84, 1.01 + off, 0.57 + off, 0.56 + off, 0.0),
        (0.98, 0.84 + off, 0.46 + off, 0.46 + off, 0.0),
    ])
    low = Shell([
        (-0.34, 1.045 + off, 0.585 + off, 0.575 + off, hips),
        (-0.06, 1.05 + off, 0.6 + off, 0.585 + off, hips),
        (0.34, 1.0 + off, 0.555 + off, 0.545 + off, belly * 0.6),
    ])
    return up, low


def neck_ring(piece, z=0.905, hw=0.84, hd=0.74, h=0.2, flare=0.04, cy=-0.12):
    """A collar or neckerchief standing round the base of the head (upper torso frame)."""
    piece.loft([rr(z - h / 2, hw + 0.02, hd - 0.04, r=0.42, k=2, cy=cy), rr(z, hw + flare, hd + flare, r=0.44, k=2, cy=cy), rr(z + h / 2, hw - 0.03, hd - 0.03, r=0.42, k=2, cy=cy)])


def lapels(piece, shell, pts_in, pts_out, off=0.07, t=0.06):
    """Lapels down both sides: matching inner and outer (x, z) points, top to bottom."""
    for s in (-1, 1):
        rows = []
        for (x0, z0), (x1, z1) in zip(pts_in, pts_out):
            rows.append([(s * x0, shell.front(x0, z0) + off, z0), (s * x1, shell.front(x1, z1) + off, z1)])
        sheet(piece, rows, t)


# --------------------------------------------------------------------------- shared garments


def apron_hips(low, apron, tie=None, half=0.86, z0=-0.46, z1=0.18):
    """The top of an apron on the lower torso, and its waistband."""
    low.band(tie or apron, 0.06, 0.24, 0.055)
    low.sheet(apron, [(z1, linx(-half, half, 5)), (-0.1, linx(-half, half, 5)), (z0, linx(-half, half, 5))], off=0.09, t=0.12)


def apron_bow(piece, y=-0.66, z=0.16):
    """An apron's bow at the back of the waist (lower torso)."""
    for s in (-1, 1):
        piece.loft([[(s * 0.03, y, z - 0.05), (s * 0.03, y, z + 0.05), (s * 0.03, y - 0.06, z + 0.05), (s * 0.03, y - 0.06, z - 0.05)], [(s * 0.3, y, z - 0.11), (s * 0.3, y, z + 0.11), (s * 0.3, y - 0.1, z + 0.11), (s * 0.3, y - 0.1, z - 0.11)]])
        piece.loft([[(s * 0.02, y - 0.01, z - 0.03), (s * 0.14, y - 0.01, z - 0.03), (s * 0.14, y - 0.05, z - 0.03), (s * 0.02, y - 0.05, z - 0.03)], [(s * 0.12, y, z - 0.5), (s * 0.28, y, z - 0.46), (s * 0.28, y - 0.05, z - 0.46), (s * 0.12, y - 0.05, z - 0.5)]])


def stripe_bars(piece, r, z0, z1, ys=(-0.21, 0.21), w=0.1, proud=0.015, faces="xyY"):
    """Vertical stripes down a right sleeve: outside (x), front (y), back (Y)."""
    zc, h = (z0 + z1) / 2, z1 - z0
    for u in ys:
        if "x" in faces:
            piece.box((0.06, w, h), at=(r + proud - 0.03, u, zc))
        if "y" in faces:
            piece.box((w, 0.06, h), at=(u, r + proud - 0.03, zc))
        if "Y" in faces:
            piece.box((w, 0.06, h), at=(u, -r - proud + 0.03, zc))


def bare_arm(outfit, strong=0.0):
    def make():
        p = smooth("Forearm", SKIN[outfit])
        forearm(p, strong)
        return [p]

    return make


def hand(outfit):
    return lambda: [bare_hand(SKIN[outfit])]


def trouser_thigh(color):
    def make():
        p = fabric("Trousers", color)
        legging(p)
        return [p]

    return make


def trouser_shin(color, hem=None, r0=0.55):
    """A trouser leg to the ankle, with a turned-up hem."""
    def make():
        p = fabric("Trousers", color)
        shin(p, r0=r0)
        out = [p]
        if hem:
            h = fabric("Hem", hem)
            cuff(h, -0.56, r0, h=0.2, bulge=0.03, flare=0.0)
            out.append(h)
        return out

    return make


def boot_shin(color, cuff_color, trousers, z_cuff=0.08, buckle=None):
    """A boot shaft with a folded cuff, the trouser leg going into it."""
    def make():
        t, b, c = fabric("Trousers", trousers), leather("Boot", color), leather("Cuff", cuff_color)
        tubeshell(t, [(z_cuff - 0.12, 0.535), (0.66, 0.53)], r=0.1)
        tubeshell(b, [(-0.7, 0.555), (-0.35, 0.55), (z_cuff, 0.58)], r=0.13)
        cuff(c, z_cuff - 0.02, 0.575, h=0.26, bulge=0.035, flare=0.045)
        out = [t, b, c]
        if buckle:
            m = metal("Buckle", buckle)
            cuff(c, -0.42, 0.55, h=0.13, bulge=0.03, flare=0.0)
            m.box((0.04, 0.2, 0.18), at=(0.6, 0.0, -0.42))
            out.append(m)
        return out

    return make


def plain_shoe(color, sole_color=SOLE, name="Shoe", material="Leather", **kw):
    def make():
        main, sole = part(name, material, color), leather("Sole", sole_color)
        shoe(main, sole, **kw)
        return [main, sole]

    return make


def belt(low, leather_piece, metal_piece, z=0.1, h=0.2, off=0.06, buckle_w=0.3):
    """A belt and a square buckle on the lower torso's shell."""
    low.band(leather_piece, z - h / 2, z + h / 2, off)
    y = low.front(0, z, off)
    metal_piece.box((buckle_w, 0.07, h * 1.35), at=(0, y + 0.02, z))
    leather_piece.box((buckle_w * 0.55, 0.06, h * 0.62), at=(0, y + 0.045, z))


def strap_over(piece, up, x_front, x_back, z_front, z_back, width=0.2, off=0.06, t=0.1, xs=0.62):
    """A strap from the chest over the shoulder and down the back (upper torso)."""
    xs = math.copysign(xs, x_front)
    up.strap(piece, [(x_front, z_front), (lerp(x_front, xs, 0.6), 0.6), (xs, 0.86)], width=width, off=off, t=t)
    up.strap(piece, [(x_back, z_back), (lerp(x_back, xs, 0.6), 0.6), (xs, 0.86)], width=width, off=off, t=t, back=True)
    w = width / 2
    yf, yb = up.front(xs, 0.84) + off, up.back(xs, 0.84) - off
    rows = [(yf, 0.8), (yf - 0.03, 0.96), (yf - 0.16, 1.05), (yb + 0.16, 1.05), (yb + 0.03, 0.96), (yb, 0.8)]
    piece.loft([[(xs - w, y, z), (xs + w, y, z), (xs + w, y * 0.8, z - 0.12), (xs - w, y * 0.8, z - 0.12)] for y, z in rows])


# =============================================================================== Merchant

MUSTARD = (208, 158, 58)
CREAM = (238, 228, 206)
CANVAS = (206, 188, 150)
M_TROUSERS = (86, 70, 58)
M_STRIPE = (152, 62, 54)


def merchant_head():
    skin = SKIN["NpcMerchant"]
    skull = ROUND()
    hair_c = (92, 62, 42)
    out = face(skull, skin, eyes=(0.225, 0.03, 0.135, 0.175), pupil_color=(58, 36, 24),
               brows={"color": hair_c, "z": 0.27, "r": 0.05, "arch": 0.05, "tilt": -0.02},
               nose={"kind": "bulb", "size": 0.125, "z": -0.14}, mouth={"kind": "grin", "z": -0.42, "w": 0.16, "curve": 0.03, "depth": 0.11})
    tache = smooth("Moustache", hair_c)
    moustache(tache, skull, [(0.0, -0.26, 0.03), (0.14, -0.32, 0.05), (0.31, -0.33, 0.03), (0.44, -0.24, 0.02), (0.47, -0.11, 0.03), (0.38, -0.06, 0.04)], [0.05, 0.09, 0.085, 0.06, 0.042, 0.018], off=0.04)
    hair = smooth("Hair", hair_c)
    skull.wrap(hair, [(-0.3, 0.02, 34), (-0.02, 0.07, 40), (0.44, 0.06, 42)], thick=0.12, steps=10)
    cap, band = fabric("Cap", (124, 92, 64)), fabric("CapBand", (86, 62, 46))
    cap_dome(cap, [(0.4, 0.72, 0.73, 0, 0.0), (0.46, 0.84, 0.84, 0, 0.02), (0.58, 0.88, 0.9, 0, 0.06), (0.72, 0.64, 0.7, 0, 0.08)], tip=(0, 0.06, 0.8))
    cap_dome(band, [(0.35, 0.77, 0.77, 0, 0.0), (0.46, 0.77, 0.77, 0, 0.0)])
    visor(band, 0.75, 0.75, 0.27, 0.41, 0.03, a0=24, a1=156, thick=0.08, steps=7)
    disc(band, (0, 0.06, 0.77), 0.08, t=0.06, seg=6, facing="z", dome=1)
    pencil = wood("Pencil", (228, 178, 62))
    pencil.tube([(0.82, -0.28, 0.1), (0.8, 0.32, 0.22)], [0.045, 0.045], sides=6, tip=(0.795, 0.44, 0.245))
    return out + [tache, hair, cap, band, pencil]


def merchant_torso():
    up, _ = body(belly=0.26)
    vest, trim = fabric("Waistcoat", MUSTARD), fabric("Lapels", shade(MUSTARD, 0.78))
    shirt, stripe = fabric("Shirt", CREAM), fabric("Stripes", M_STRIPE)
    brass, tie = metal("Buttons", BRASS), fabric("BowTie", (150, 48, 44))
    up.build(vest)
    up.sheet(shirt, [(0.96, [-0.5, 0, 0.5]), (0.72, [-0.42, 0, 0.42]), (0.4, [-0.22, 0, 0.22]), (0.12, [-0.05, 0, 0.05])], off=0.025, t=0.1)
    for s in (-1, 1):
        up.strap(stripe, [(s * 0.2, 0.76), (s * 0.17, 0.42)], width=0.06, off=0.045, t=0.08)
    up.strap(stripe, [(0, 0.74), (0, 0.24)], width=0.06, off=0.045, t=0.08)
    lapels(trim, up, [(0.36, 0.84), (0.25, 0.48), (0.05, 0.08)], [(0.62, 0.8), (0.46, 0.46), (0.07, 0.0)], off=0.075, t=0.12)
    neck_ring(shirt)
    for s in (-1, 1):
        tie.loft([[(s * 0.04, 0.74, 0.6), (s * 0.04, 0.74, 0.72), (s * 0.04, 0.82, 0.72), (s * 0.04, 0.82, 0.6)], [(s * 0.3, 0.68, 0.52), (s * 0.3, 0.68, 0.8), (s * 0.3, 0.78, 0.78), (s * 0.3, 0.78, 0.54)]])
    bead(tie, (0, 0.78, 0.66), 0.1)
    for z in (-0.1, -0.36, -0.62):
        disc(brass, (0, up.front(0, z), z), 0.075, t=0.07, seg=6, dome=1)
    for s in (-1, 1):
        up.strap(trim, [(s * 0.42, -0.36), (s * 0.78, -0.36)], width=0.14, off=0.05, t=0.08)
    up.strap(trim, [(-0.9, -0.34), (0.9, -0.34)], width=0.14, off=0.03, t=0.07, back=True)
    brass.box((0.2, 0.06, 0.2), at=(0, -0.6, -0.34))
    return [vest, trim, shirt, stripe, brass, tie]


def merchant_hips():
    _, low = body(belly=0.26, hips=0.1)
    trousers, apron, band = fabric("Trousers", M_TROUSERS), fabric("Apron", CANVAS), fabric("ApronTie", shade(CANVAS, 0.8))
    purse, gold = leather("Purse", (132, 84, 48)), metal("Coins", GOLD)
    low.build(trousers)
    apron_hips(low, apron, band)
    # a coin purse at the front of the right hip, its neck tied with gold
    x, y = 0.74, 0.86
    cap_dome(purse, [(-0.62, 0.13, 0.11, x, y), (-0.5, 0.25, 0.19, x, y), (-0.28, 0.25, 0.19, x, y), (-0.08, 0.11, 0.1, x, y), (0.03, 0.18, 0.15, x, y)], seg=8, n=2)
    cap_dome(gold, [(-0.12, 0.15, 0.13, x, y), (-0.04, 0.15, 0.13, x, y)], seg=8, n=2)
    apron_bow(band)
    return [trousers, apron, band, purse, gold]


def merchant_upper_arm():
    shirt, stripe = fabric("Shirt", CREAM), fabric("Stripes", M_STRIPE)
    sleeve(shirt, z0=-0.64, r0=0.59, r1=0.575)
    stripe_bars(stripe, 0.585, -0.5, 0.56, ys=(-0.22, 0.0, 0.22), w=0.09, faces="xy")
    cuff(shirt, -0.56, 0.585, h=0.24, bulge=0.045)
    return [shirt, stripe]


def merchant_thigh():
    trousers, apron, pocket = fabric("Trousers", M_TROUSERS), fabric("Apron", CANVAS), fabric("Pocket", shade(CANVAS, 0.84))
    legging(trousers)
    panel(apron, -0.492, 0.37, 0.5, -1.0, 0.71, 0.8, rows=2)
    panel(pocket, -0.36, 0.2, 0.12, -0.36, 0.785, 0.815, rows=1, n=3, curve=0.02, t=0.085)
    return [trousers, apron, pocket]


# =============================================================================== Smith

GINGER = (196, 88, 34)
S_APRON = (128, 80, 46)
S_SHIRT = (98, 94, 98)
S_GLOVE = (164, 116, 68)
S_BOOT = (60, 46, 40)


def smith_head():
    skin = SKIN["NpcSmith"]
    skull = SQUARE()
    skull.rows += [(0.56, 0.58, 0.58, 0.58), (0.67, 0.4, 0.4, 0.4)]
    out = face(skull, skin, eyes=(0.225, 0.0, 0.125, 0.155), pupils=(0.08, 0.105), pupil_color=(40, 66, 84), top=(0, 0, 0.71),
               brows={"color": GINGER, "z": 0.225, "r": 0.06, "arch": 0.045, "tilt": -0.03, "len": 0.16},
               nose={"kind": "broad", "size": 0.14, "z": -0.16, "color": (214, 124, 98)}, mouth={"kind": "grin", "z": -0.44, "w": 0.2, "curve": 0.05, "depth": 0.12})
    hair = smooth("Beard", GINGER)
    beard(hair, skull, lambda u: -0.58 + 0.66 * abs(u) ** 3, lambda u: -1.04 + 0.56 * u * u, lambda u, v: 0.05 + 0.1 * math.sin(math.pi * min(1, v * 0.75 + 0.1)), steps=10, rows=3, half=98, thick=0.16, forward=0.1)
    moustache(hair, skull, [(0.0, -0.3, 0.04), (0.14, -0.34, 0.06), (0.32, -0.38, 0.05), (0.46, -0.32, 0.06)], [0.06, 0.1, 0.09, 0.0], off=0.05, sides=5)
    for s in (-1, 1):  # two braids, tied with rings
        hair.tube([(s * 0.2, 0.72, -0.86), (s * 0.21, 0.79, -1.0), (s * 0.215, 0.82, -1.1), (s * 0.22, 0.83, -1.21), (s * 0.225, 0.84, -1.32)], [0.13, 0.15, 0.11, 0.14, 0.08], sides=5, tip=(s * 0.23, 0.85, -1.5))
    skull.wrap(hair, [(-0.34, 0.02, -8), (-0.06, 0.08, -8), (0.14, 0.03, -8)], thick=0.12, steps=7)
    ring = metal("Brass", BRASS)
    for s in (-1, 1):
        cap_dome(ring, [(-1.36, 0.105, 0.105, s * 0.225, 0.84), (-1.27, 0.115, 0.115, s * 0.225, 0.84)], seg=7, n=2)
    strap = leather("GoggleStrap", (72, 50, 38))
    strap.loft([skull.ring(0.41, off=0.045, seg=14), skull.ring(0.54, off=0.04, seg=14)])
    lens = smooth("GoggleGlass", (112, 196, 204))
    for s in (-1, 1):
        goggle(ring, (s * 0.21, 0.6, 0.5), 0.19, 0.2, seg=8)
        lens.loft([[(s * 0.21 + r * math.cos(a), y, 0.5 + r * math.sin(a)) for a in (j / 8 * TAU for j in range(8))] for y, r in ((0.66, 0.15), (0.72, 0.15))], tip=(s * 0.21, 0.76, 0.5))
    ring.box((0.12, 0.1, 0.07), at=(0, 0.68, 0.5))
    return out + [hair, ring, strap, lens]


def smith_torso():
    up, _ = body(belly=0.12, chest=0.06)
    shirt, apron, dark = fabric("Shirt", S_SHIRT), leather("Apron", S_APRON), leather("Scorches", (66, 42, 30))
    strap, brass = leather("Straps", (86, 54, 34)), metal("Rivets", BRASS)
    up.build(shirt)
    up.sheet(apron, [(0.6, linx(-0.5, 0.5, 5)), (0.3, linx(-0.62, 0.62, 5)), (-0.2, linx(-0.8, 0.8, 5)), (-0.95, linx(-0.82, 0.82, 5))], off=0.08, t=0.11)
    up.strap(strap, [(-0.54, 0.6), (0.54, 0.6)], width=0.14, off=0.11, t=0.12)
    for s in (-1, 1):
        strap_over(strap, up, s * 0.46, -s * 0.5, 0.5, -0.5, width=0.2, off=0.06)
        disc(brass, (s * 0.45, up.front(0.45, 0.58) + 0.1, 0.6), 0.075, t=0.06, seg=6, dome=1)
    rng = rng_for("smith burns")
    for x, z, r in ((0.34, 0.12, 0.13), (-0.46, -0.22, 0.11), (0.12, -0.5, 0.09)):
        pts = []
        for j in range(7):
            a = j / 7 * TAU
            k = r * rng.uniform(0.7, 1.25)
            pts.append((x + k * math.cos(a), z + k * math.sin(a)))
        dark.loft([[(px, up.front(px, pz) + 0.04, pz) for px, pz in pts], [(px, up.front(px, pz) + 0.105, pz) for px, pz in pts]])
    return [shirt, apron, dark, strap, brass]


def smith_hips():
    _, low = body(belly=0.12, hips=0.06)
    trousers, apron, tool, iron = fabric("Trousers", (74, 64, 62)), leather("Apron", S_APRON), leather("ToolBelt", (86, 54, 34)), metal("Tools", IRON)
    brass = metal("Buckle", BRASS)
    low.build(trousers)
    low.sheet(apron, [(0.3, linx(-0.84, 0.84, 5)), (-0.1, linx(-0.86, 0.86, 5)), (-0.46, linx(-0.86, 0.86, 5))], off=0.09, t=0.12)
    belt(low, tool, brass, z=0.1, h=0.22, off=0.12)
    apron_bow(apron, y=-0.7, z=0.12)
    # tongs at the right, a pouch at the left
    tool.box((0.3, 0.2, 0.34), at=(-0.62, 0.84, -0.08), taper=(1.1, 1.1))
    tool.box((0.34, 0.24, 0.1), at=(-0.62, 0.85, 0.12))
    for dx in (-0.05, 0.05):
        iron.tube([(0.6 + dx * 0.4, 0.84, -0.5), (0.62 + dx * 2.2, 0.85, -0.28), (0.62 - dx * 0.4, 0.87, 0.06), (0.62 - dx * 2.4, 0.87, 0.36)], [0.04, 0.045, 0.045, 0.035], sides=4)
    tool.box((0.26, 0.12, 0.12), at=(0.62, 0.88, 0.02))
    return [trousers, apron, tool, iron, brass]


def smith_upper_arm():
    shirt, skin = fabric("Shirt", S_SHIRT), smooth("Arm", SKIN["NpcSmith"])
    sleeve(shirt, z0=0.02, r0=0.6, r1=0.58)
    cuff(shirt, 0.04, 0.59, h=0.2, bulge=0.05)
    tubeshell(skin, [(-0.68, 0.54), (-0.3, 0.575), (0.1, 0.56)], r=0.16)
    return [shirt, skin]


def smith_lower_arm():
    skin, bracer, strap = smooth("Forearm", SKIN["NpcSmith"]), leather("Bracer", (104, 66, 40)), leather("BracerStraps", (66, 44, 32))
    tubeshell(skin, [(-0.2, 0.54), (0.1, 0.565), (0.32, 0.53)], r=0.14)
    tubeshell(bracer, [(-0.56, 0.56), (-0.02, 0.605)], r=0.15)
    for z in (-0.42, -0.16):
        cuff(strap, z, 0.565 if z < -0.3 else 0.59, h=0.1, bulge=0.03, flare=0.0)
    return [skin, bracer, strap]


def smith_glove():
    g = glove(S_GLOVE, material="Leather")
    g2 = leather("Gauntlet", shade(S_GLOVE, 0.78))
    tubeshell(g2, [(0.02, 0.55, 0.57), (0.24, 0.63, 0.65)], r=0.16)
    return [g, g2]


def smith_thigh():
    trousers, apron, dark = fabric("Trousers", (74, 64, 62)), leather("Apron", S_APRON), leather("Scorches", (66, 42, 30))
    brass = metal("Rivets", BRASS)
    legging(trousers)
    panel(apron, -0.492, 0.37, 0.5, -0.95, 0.69, 0.78, rows=2, t=0.1)
    disc(brass, (0.24, 0.755, -0.8), 0.06, t=0.06, seg=6, dome=1)
    disc(brass, (-0.36, 0.755, -0.8), 0.06, t=0.06, seg=6, dome=1)
    scorch = [(-0.2, -0.92), (-0.12, -0.7), (0.0, -0.78), (0.06, -0.58), (0.14, -0.76), (0.16, -0.95)]
    dark.loft([[(x, y, z) for x, z in scorch] for y in (0.66, 0.79)])
    return [trousers, apron, dark, brass]


def smith_foot():
    main, sole, cap = leather("Boot", S_BOOT), leather("Sole", (40, 32, 28)), metal("ToeCap", (110, 108, 112))
    shoe(main, sole, toe=0.76, toe_w=0.46, toe_h=0.1)
    cap.loft([oval(y, w, -0.16, zt, seg=8) for y, w, zt in ((0.38, 0.6, 0.27), (0.56, 0.58, 0.25), (0.79, 0.38, 0.12))])
    return [main, sole, cap]


# =============================================================================== Jeweller

PLUM = (104, 48, 98)
PLUM_DARK = (70, 30, 70)
BROCADE = (198, 150, 80)
J_GREY = (92, 88, 102)
J_LACE = (244, 236, 216)


def jeweller_head():
    skin = SKIN["NpcJeweller"]
    skull = LONG()
    hair_c = (66, 58, 66)
    out = face(skull, skin, eyes=(0.215, 0.03, 0.125, 0.155), pupils=(0.078, 0.1), pupil_color=(54, 76, 70),
               brows={"color": hair_c, "z": 0.25, "r": 0.034, "arch": 0.06, "tilt": 0.0, "len": 0.13, "lift": (0.0, 0.07)},
               nose={"kind": "long", "size": 0.14, "z": -0.14}, mouth={"kind": "smile", "z": -0.4, "w": 0.13, "curve": 0.045, "tilt": 0.02})
    hair = smooth("Hair", hair_c)
    skull.wrap(hair, [(-0.4, 0.02, 8), (-0.1, 0.06, 18), (0.2, 0.075, 34), (0.44, 0.05, 50)], thick=0.12, steps=10)
    cap_dome(hair, [(0.4, 0.685, 0.685, 0, 0), (0.56, 0.62, 0.62, 0, -0.02), (0.67, 0.42, 0.44, 0, -0.04)], seg=14, tip=(0, -0.05, 0.72))
    moustache(hair, skull, [(0.02, -0.29, 0.02), (0.16, -0.32, 0.02), (0.3, -0.27, 0.02), (0.36, -0.19, 0.03)], [0.03, 0.045, 0.03, 0.0], off=0.025, sides=5)
    lock(hair, [(0, 0.62, -0.5), (0, 0.69, -0.66), (0, 0.75, -0.86), (0, 0.84, -1.12)], [0.07, 0.13, 0.1], sides=6)
    hat, band = fabric("Hat", (62, 34, 66)), fabric("HatBand", (206, 162, 80))
    brim(hat, [(0.3, 0.3, 0.0, -0.06), (0.68, 0.7, 0.07, 0.01)], seg=14)
    cap_dome(hat, [(-0.02, 0.4, 0.42, 0, 0), (0.52, 0.45, 0.47, 0, 0), (0.58, 0.41, 0.43, 0, 0)], seg=14, n=2)
    cap_dome(band, [(0.03, 0.425, 0.445, 0, 0), (0.18, 0.435, 0.455, 0, 0)], seg=14, n=2)
    tilt([hat, band], (0, 12, 0), (0, 0, 0), move=(0.16, 0.02, 0.7))
    gold = metal("Monocle", GOLD)
    x, z, r = 0.215, 0.02, 0.185
    path = [(x + r * math.cos(a), skull.y(x, z) + 0.1, z + r * 1.06 * math.sin(a)) for a in (j / 11 * TAU for j in range(12))]
    gold.tube(path, [0.024] * 12, sides=4)
    gold.tube([(x + r * 0.85, skull.y(0.36, 0) + 0.1, z - 0.1), (0.5, 0.6, -0.26), (0.62, 0.42, -0.46), (0.66, 0.2, -0.6)], [0.016] * 4, sides=3)
    return out + [hair, hat, band, gold]


def jeweller_torso():
    up, _ = body(belly=0.1)
    coat, dark = fabric("Coat", PLUM), fabric("Lapels", PLUM_DARK)
    vest, cream = fabric("Waistcoat", BROCADE), fabric("Cravat", J_LACE)
    gold, stone = metal("Gold", GOLD), smooth("Gem", (38, 190, 176))
    pattern = fabric("Brocade", (156, 74, 62))
    up.build(coat)
    up.sheet(vest, [(0.8, linx(-0.4, 0.4, 3)), (0.3, linx(-0.34, 0.34, 3)), (-0.5, linx(-0.36, 0.36, 3)), (-0.95, linx(-0.42, 0.42, 3))], off=0.03, t=0.1)
    for x in (-0.17, 0.17):
        for z in (0.14, -0.2, -0.54):
            y = up.front(x, z) + 0.045
            shape = [(x - 0.075, z), (x, z + 0.11), (x + 0.075, z), (x, z - 0.11)]
            pattern.loft([[(px, y + d, pz) for px, pz in shape] for d in (-0.06, 0.0)])
    for z in (0.0, -0.36, -0.7):
        disc(gold, (0, up.front(0, z) + 0.02, z), 0.06, t=0.06, seg=6, dome=1)
    lapels(dark, up, [(0.36, 0.86), (0.36, 0.5), (0.3, 0.1), (0.4, -0.95)], [(0.72, 0.82), (0.74, 0.56), (0.44, 0.06), (0.5, -0.95)], off=0.08, t=0.12)
    neck_ring(dark, z=0.92, h=0.3, hw=0.86, flare=0.06)
    # the cravat: three ruffles falling from the chin, and its pin
    for z, w, y in ((0.36, 0.26, 0.7), (0.52, 0.23, 0.75), (0.68, 0.2, 0.8)):
        cream.loft([rr(z - 0.12, w, 0.06, r=0.05, k=1, cy=y + 0.02), rr(z + 0.02, w * 0.8, 0.09, r=0.06, k=1, cy=y), rr(z + 0.1, w * 0.5, 0.05, r=0.04, k=1, cy=y - 0.02)])
    cream.loft([rr(0.3, 0.3, 0.05, r=0.04, k=1, cy=0.63), rr(0.8, 0.36, 0.05, r=0.04, k=1, cy=0.62)])
    disc(gold, (0, 0.84, 0.55), 0.1, t=0.05, seg=8, rz=0.12)
    bead(stone, (0, 0.9, 0.55), 0.07, squash=(1, 0.7, 1.2))
    # watch chain
    gold.tube([(x, up.front(x, z) + 0.06, z) for x, z in ((0.04, -0.2), (0.16, -0.32), (0.32, -0.28))], [0.018] * 3, sides=4)
    return [coat, dark, vest, cream, gold, stone, pattern]


def open_coat(low, piece, rows):
    """A coat's skirts round the hips, open in front: rows of (z, half the gap, offset)."""
    rings = []
    for z, gap, o in rows:
        hw, hf, hb, _ = low.at(z)
        hw, hf, hb = hw + o, hf + o, hb + o
        outer = [(gap, hf), (hw - 0.2, hf), (hw, hf - 0.2), (hw, -hb + 0.2), (hw - 0.2, -hb), (0, -hb), (-hw + 0.2, -hb), (-hw, -hb + 0.2), (-hw, hf - 0.2), (-hw + 0.2, hf), (-gap, hf)]
        rings.append([(x, y, z) for x, y in outer] + [(x * 0.93, y * 0.9, z) for x, y in reversed(outer)])
    piece.loft(rings)


def jeweller_hips():
    _, low = body(belly=0.1, hips=0.03)
    trousers, coat, gold = fabric("Trousers", J_GREY), fabric("Coat", PLUM), metal("Gold", GOLD)
    vest = fabric("Waistcoat", BROCADE)
    low.build(trousers)
    # the coat wraps round the hips, cut away at the front; the waistcoat's two points show
    low.sheet(vest, [(0.32, linx(-0.5, 0.5, 5)), (0.08, linx(-0.46, 0.46, 5)), (-0.08, [-0.4, -0.24, 0.0, 0.24, 0.4])], off=0.05, t=0.1)
    open_coat(low, coat, [(0.3, 0.46, 0.06), (0.0, 0.62, 0.075), (-0.3, 0.8, 0.1)])
    for s in (-1, 1):
        disc(gold, (s * 0.2, -0.66, 0.14), 0.07, t=0.05, seg=6, facing="-y", dome=1)
    return [trousers, coat, gold, vest]


def jeweller_upper_arm():
    coat = fabric("Coat", PLUM)
    tubeshell(coat, [(-0.68, 0.595), (0.1, 0.58), (0.4, 0.62), (0.62, 0.6), (0.74, 0.46), (0.78, 0.28)], r=0.22)
    return [coat]


def jeweller_lower_arm():
    coat, dark, lace, gold = fabric("Coat", PLUM), fabric("Cuff", PLUM_DARK), fabric("Lace", J_LACE), metal("Gold", GOLD)
    tubeshell(coat, [(-0.4, 0.54), (0.5, 0.53)], r=0.1)
    tubeshell(dark, [(-0.44, 0.6), (-0.12, 0.645)], r=0.16)
    tubeshell(lace, [(-0.62, 0.615), (-0.4, 0.55)], r=0.16)
    for y in (-0.18, 0.18):
        disc(gold, (0.62, y, -0.28), 0.06, t=0.06, seg=6, facing="x", dome=1)
    return [coat, dark, lace, gold]


def jeweller_thigh():
    trousers, coat = fabric("Trousers", J_GREY), fabric("Coat", PLUM)
    legging(trousers)
    # the tail of the coat, hanging behind
    panel(coat, -0.47, 0.5, 0.42, -0.9, 0.64, 0.82, rows=2, side=-1, n=4, round_=0.22)
    return [trousers, coat]


def jeweller_shin():
    trousers, spat = fabric("Trousers", J_GREY), fabric("Spats", (232, 222, 200))
    tubeshell(trousers, [(-0.5, 0.54), (0.66, 0.522)], r=0.14)
    tubeshell(spat, [(-0.7, 0.6), (-0.34, 0.58)], r=0.15)
    return [trousers, spat]


def jeweller_foot():
    main, spat, sole, gold = leather("Shoe", (46, 34, 42)), fabric("Spats", (232, 222, 200)), leather("Sole", (34, 26, 30)), metal("Gold", GOLD)
    shoe(main, sole, toe=0.82, toe_w=0.36, toe_h=0.0)
    spat.loft([oval(-0.48, 0.5, -0.06, 0.25), oval(0.2, 0.6, -0.06, 0.28), oval(0.46, 0.44, 0.0, 0.24)])
    for y in (-0.2, 0.02):
        disc(gold, (0.58, y, 0.06), 0.05, t=0.05, seg=6, facing="x")
    return [main, spat, sole, gold]


# =============================================================================== Guard

G_BLUE = (48, 88, 168)
G_GOLD = (232, 184, 66)
MAIL = (112, 116, 126)
G_LEATHER = (112, 74, 46)


def star(cx, cz, r0, r1, n, turn=0.0):
    pts = []
    for j in range(n * 2):
        a = math.radians(turn) + j / (n * 2) * TAU + math.pi / 2
        r = r0 if j % 2 == 0 else r1
        pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def guard_head():
    skin = SKIN["NpcGuard"]
    skull = SQUARE()
    hair_c = (44, 32, 28)
    out = face(skull, skin, eyes=(0.225, 0.02, 0.135, 0.175), pupil_color=(58, 36, 26), brows={"color": hair_c, "z": 0.265, "r": 0.046, "arch": 0.05, "tilt": -0.03},
               nose={"kind": "broad", "size": 0.12, "z": -0.15, "color": shade(blush(skin, 0.2), 0.96)}, mouth={"kind": "open", "z": -0.33, "w": 0.22, "curve": 0.06, "depth": 0.16}, cheeks={"x": 0.44, "z": -0.16, "color": blush(skin, 0.35)})
    hair = smooth("Hair", hair_c)
    skull.wrap(hair, [(-0.2, 0.02, 24), (0.1, 0.06, 34), (0.44, 0.06, 40)], thick=0.12, steps=8)
    steel, dark, brass = metal("Helmet", STEEL), metal("HelmetTrim", (84, 88, 100)), metal("Gold", G_GOLD)
    cap_dome(steel, [(0.4, 0.76, 0.77, 0, 0), (0.6, 0.74, 0.75, 0, 0), (0.78, 0.6, 0.61, 0, 0), (0.92, 0.36, 0.37, 0, 0)], seg=14, n=2.2, tip=(0, 0, 0.97))
    brim(steel, [(0.74, 0.75, 0.44, 0.36), (1.05, 1.05, 0.39, 0.32)], seg=16)
    cap_dome(dark, [(0.42, 0.785, 0.795, 0, 0), (0.54, 0.775, 0.785, 0, 0)], seg=16, n=2.2)
    dark.tube([(0, 0.79, 0.5), (0, 0.65, 0.82), (0, 0.3, 1.0), (0, -0.3, 1.0), (0, -0.65, 0.82), (0, -0.79, 0.5)], [0.04, 0.055, 0.065, 0.065, 0.055, 0.04], sides=5)
    for j in range(5):
        a = math.radians(18 + j * 72)
        bead(brass, (0.8 * math.cos(a), 0.81 * math.sin(a), 0.48), 0.05, seg=5)
    strap = leather("ChinStrap", (84, 56, 38))
    for s in (-1, 1):
        strap.tube([(s * 0.71, 0.1, 0.36), (s * 0.74, 0.14, -0.1), (s * 0.64, 0.24, -0.5), (s * 0.3, 0.42, -0.72)], [0.045] * 4, sides=4)
    return out + [hair, steel, dark, brass, strap]


def guard_torso():
    up, _ = body(belly=0.06, chest=0.06)
    mail, blue, gold = metal("Mail", MAIL), fabric("Tabard", G_BLUE), fabric("TabardTrim", G_GOLD)
    up.build(mail)
    for back in (False, True):
        n = 3 if back else 5
        up.sheet(blue, [(0.94, linx(-0.6, 0.6, n)), (-0.95, linx(-0.74, 0.74, n))], off=0.05, t=0.09, back=back)
        for s in (-1, 1):
            up.strap(gold, [(s * 0.6, 0.92), (s * 0.73, -0.95)], width=0.1, off=0.085, t=0.1, back=back)
    # the town's badge: an anchor on a sun
    for outline, o0, o1, p in ((star(0, 0.12, 0.36, 0.26, 8), 0.03, 0.09, gold), (star(0, 0.12, 0.19, 0.19, 5), 0.06, 0.115, blue)):
        p.loft([[(x, up.front(x, z) + o, z) for x, z in outline] for o in (o0, o1)])
    y = up.front(0, 0.1) + 0.125
    gold.box((0.05, 0.05, 0.22), at=(0, y, 0.13))
    gold.box((0.17, 0.07, 0.05), at=(0, y, 0.18))
    gold.loft([[(x, yy, z) for x, z in ((-0.13, 0.1), (-0.08, 0.02), (0, -0.02), (0.08, 0.02), (0.13, 0.1), (0.07, 0.06), (0, 0.04), (-0.07, 0.06))] for yy in (y - 0.03, y + 0.035)])
    # mail collar round the neck
    neck_ring(mail, z=0.9, h=0.24, hw=0.86, hd=0.76)
    return [mail, blue, gold]


def guard_hips():
    _, low = body(belly=0.06, hips=0.04)
    mail, blue, gold, strap, iron = metal("Mail", MAIL), fabric("Tabard", G_BLUE), metal("Buckle", BRASS), leather("Belt", (86, 56, 36)), metal("Keys", (176, 160, 120))
    low.build(mail)
    for back in (False, True):
        low.sheet(blue, [(0.3, linx(-0.74, 0.74, 3)), (-0.42, linx(-0.8, 0.8, 3))], off=0.07, t=0.1, back=back)
    belt(low, strap, gold, z=0.14, h=0.22, off=0.1)
    # a ring of keys at the left hip
    loop(iron, (-0.7, 0.78, -0.12), 0.15, 0.032, seg=7, sides=3)
    for dx, a in ((-0.08, -12), (0.09, 12)):
        x = -0.7 + dx
        iron.box((0.05, 0.04, 0.34), at=(x, 0.82, -0.42), rot=(0, -a, 0))
        iron.box((0.11, 0.06, 0.09), at=(x + 0.03 + math.sin(math.radians(a)) * 0.12, 0.82, -0.55), rot=(0, -a, 0))
    return [mail, blue, gold, strap, iron]


def guard_upper_arm():
    mail, steel, gold = metal("Mail", MAIL), metal("Pauldron", STEEL), metal("Gold", G_GOLD)
    tubeshell(mail, [(-0.68, 0.6), (0.2, 0.575)], r=0.15)
    tubeshell(steel, [(0.23, 0.7), (0.42, 0.7), (0.66, 0.62), (0.82, 0.4)], r=0.28, cx=0.03)
    tubeshell(steel, [(-0.06, 0.65), (0.24, 0.66)], r=0.22, cx=0.02)
    cuff(gold, 0.25, 0.69, h=0.1, bulge=0.03, flare=0.0, cx=0.03)
    cuff(gold, -0.06, 0.64, h=0.08, bulge=0.03, flare=0.0, cx=0.02)
    return [mail, steel, gold]


def guard_lower_arm():
    blue, bracer, gold = fabric("Sleeve", shade(G_BLUE, 0.8)), leather("Bracer", G_LEATHER), metal("Gold", G_GOLD)
    tubeshell(blue, [(-0.2, 0.53), (0.5, 0.53)], r=0.1)
    tubeshell(bracer, [(-0.56, 0.545), (0.0, 0.6)], r=0.15)
    cuff(gold, -0.46, 0.55, h=0.08, bulge=0.025, flare=0.0)
    cuff(gold, -0.06, 0.585, h=0.08, bulge=0.025, flare=0.0)
    return [blue, bracer, gold]


def guard_thigh():
    trousers, blue, gold, mail = fabric("Trousers", (70, 62, 66)), fabric("Tabard", G_BLUE), fabric("TabardTrim", G_GOLD), metal("Mail", MAIL)
    legging(trousers)
    tubeshell(mail, [(0.08, 0.605), (0.46, 0.6)], r=0.15)
    for side in (1, -1):
        panel(blue, -0.492, 0.31, 0.5, -0.42, 0.645, 0.72, rows=1, side=side, n=4, round_=0.0, curve=0.03)
        panel(gold, -0.492, 0.32, -0.38, -0.52, 0.735, 0.745, rows=1, side=side, n=4, round_=0.0, curve=0.03, t=0.1)
    return [trousers, blue, gold, mail]


# =============================================================================== Sailor

NAVY = (40, 56, 96)
S_WHITE = (240, 236, 224)
S_RED = (204, 56, 50)


def sailor_head():
    skin = SKIN["NpcSailor"]
    skull = SQUARE()
    hair_c = (70, 46, 34)
    out = face(skull, skin, eyes=(0.225, 0.02, 0.13, 0.165), pupil_color=(34, 70, 96), brows={"color": hair_c, "z": 0.27, "r": 0.044, "arch": 0.05, "tilt": -0.02},
               nose={"kind": "bulb", "size": 0.11, "z": -0.15}, mouth={"kind": "grin", "z": -0.35, "w": 0.2, "curve": 0.05, "depth": 0.13, "tilt": 0.03})
    stubble = smooth("Stubble", shade(skin, 0.8))
    beard(stubble, skull, lambda u: -0.56 + 0.5 * abs(u) ** 2.2, lambda u: -0.74 + 0.28 * u * u, lambda u, v: 0.012, steps=10, rows=1, half=92, thick=0.1)
    hair = smooth("Hair", hair_c)
    skull.wrap(hair, [(-0.2, 0.02, 30), (0.1, 0.06, 36), (0.44, 0.06, 44)], thick=0.12, steps=8)
    cap, band, pom = fabric("Beret", NAVY), fabric("BeretBand", S_WHITE), fabric("Pompom", S_RED)
    cap_dome(band, [(0.37, 0.755, 0.76, 0, 0), (0.52, 0.765, 0.77, 0, 0)], seg=16)
    cap_dome(cap, [(0.5, 0.78, 0.78, 0, 0), (0.58, 0.94, 0.94, -0.05, -0.02), (0.7, 0.96, 0.96, -0.07, -0.03), (0.82, 0.7, 0.7, -0.05, -0.02)], seg=16, n=2.2, tip=(-0.02, 0, 0.88))
    bead(pom, (-0.02, 0, 0.98), 0.19, seg=8)
    tilt([cap, pom], (0, -7, 0), (0, 0, 0.5))
    return out + [stubble, hair, cap, band, pom]


def sailor_torso():
    up, _ = body(belly=0.06, chest=0.05)
    white, navy, scarf, rope = fabric("Jersey", S_WHITE), fabric("Stripes", NAVY), fabric("Neckerchief", S_RED), fabric("Rope", (206, 172, 116))
    up.build(white)
    for z in (-0.78, -0.42, -0.06, 0.3, 0.64):
        up.band(navy, z - 0.085, z + 0.085, 0.018)
    neck_ring(scarf, z=0.88, hw=0.86, hd=0.78, h=0.24, flare=0.06)
    bead(scarf, (0, 0.8, 0.66), 0.13, squash=(1.1, 0.8, 1))
    for s in (-1, 1):
        scarf.loft([[(s * 0.0, 0.7, 0.66), (s * 0.12, 0.7, 0.66), (s * 0.12, 0.8, 0.66), (s * 0.0, 0.8, 0.66)], [(s * 0.1, 0.69, 0.26), (s * 0.34, 0.68, 0.34), (s * 0.34, 0.75, 0.34), (s * 0.1, 0.76, 0.26)]])
    # a coil of rope from the right shoulder to the left hip, its twist showing
    for o, r in ((0.0, 0.11), (0.21, 0.1)):
        path = [(0.74, 0.42, 0.98), (0.6, 0.68, 0.78), (0.36, 0.74, 0.44), (0.12, 0.75, 0.14), (-0.12, 0.75, -0.12), (-0.38, 0.74, -0.36), (-0.66, 0.72, -0.56), (-0.94, 0.62, -0.7), (-1.1, 0.0, -0.76), (-0.94, -0.6, -0.66), (-0.5, -0.67, -0.28), (0.0, -0.67, 0.18), (0.44, -0.66, 0.6), (0.72, -0.46, 0.96), (0.82, 0.0, 1.06)]
        path = [(x - o * (1 if z > -0.5 else 0.6), y, z - (o * 0.5 if z < -0.4 else 0)) for x, y, z in path]
        rope.tube(path + path[:1], [r * (1.12 if j % 2 else 0.92) for j in range(16)], sides=4, twist=0.7)
    return [white, navy, scarf, rope]


def sailor_hips():
    _, low = body(belly=0.06, hips=0.03)
    trousers, sash, brass = fabric("Trousers", NAVY), fabric("Sash", S_RED), metal("Buttons", BRASS)
    low.build(trousers)
    low.band(sash, 0.1, 0.32, 0.06)
    for s in (-1, 1):
        for z in (-0.06, -0.22):
            disc(brass, (s * 0.46, low.front(0.46, z), z), 0.06, t=0.06, seg=6, dome=1)
    # the sash's ends at the left hip
    for dx, l in ((-0.1, 0.62), (0.12, 0.46)):
        x = -0.66 + dx
        sash.loft([[(x - 0.1, 0.64, 0.16), (x + 0.1, 0.64, 0.16), (x + 0.1, 0.72, 0.16), (x - 0.1, 0.72, 0.16)], [(x - 0.14, 0.68, 0.16 - l), (x + 0.1, 0.68, 0.22 - l), (x + 0.1, 0.74, 0.22 - l), (x - 0.14, 0.74, 0.16 - l)]])
    return [trousers, sash, brass]


def sailor_upper_arm():
    white, navy = fabric("Jersey", S_WHITE), fabric("Stripes", NAVY)
    sleeve(white, z0=-0.68, r0=0.58, r1=0.575)
    for z in (-0.44, -0.06, 0.32):
        cuff(navy, z, 0.577, h=0.17, bulge=0.025, flare=0.0)
    return [white, navy]


def sailor_lower_arm():
    white, skin = fabric("Jersey", S_WHITE), smooth("Forearm", SKIN["NpcSailor"])
    forearm(skin, 0.02)
    cuff(white, -0.02, 0.555, h=0.22, bulge=0.06)
    return [white, skin]


def sailor_lower_arm_left():
    """The left forearm, with an anchor tattoo on the outside."""
    out = sailor_lower_arm()
    ink = smooth("Tattoo", (52, 84, 104))
    x = 0.545
    ink.box((0.05, 0.06, 0.28), at=(x, 0, -0.32))
    ink.box((0.05, 0.2, 0.05), at=(x, 0, -0.24))
    ink.loft([[(x - 0.025 + d, y, z) for y, z in ((-0.17, -0.34), (-0.1, -0.45), (0, -0.5), (0.1, -0.45), (0.17, -0.34), (0.1, -0.4), (0, -0.44), (-0.1, -0.4))] for d in (0.0, 0.05)])
    return out + [ink]


def sailor_shin():
    p = fabric("Trousers", NAVY)
    tubeshell(p, [(-0.7, 0.7), (-0.3, 0.6), (0.2, 0.535), (0.66, 0.522)], r=0.18)
    return [p]


# =============================================================================== Docker

D_LEATHER = (132, 88, 52)
D_SHIRT = (206, 196, 168)
D_TROUSERS = (90, 92, 84)
D_RED = (184, 66, 46)


def docker_head():
    skin = SKIN["NpcDocker"]
    skull = SQUARE()
    hair_c = (44, 32, 28)
    out = face(skull, skin, eyes=(0.225, 0.03, 0.13, 0.165), pupil_color=(46, 28, 20), brows={"color": hair_c, "z": 0.255, "r": 0.056, "arch": 0.05, "tilt": -0.02, "len": 0.15},
               nose={"kind": "broad", "size": 0.145, "z": -0.15, "color": shade(blush(skin, 0.18), 0.95)}, mouth={"kind": "grin", "z": -0.39, "w": 0.2, "curve": 0.05, "depth": 0.13})
    hair = smooth("Beard", hair_c)
    beard(hair, skull, lambda u: -0.58 + 0.84 * abs(u) ** 4, lambda u: -1.04 + 0.5 * u * u, lambda u, v: 0.05 + 0.15 * math.sin(math.pi * min(1, v * 0.8 + 0.12)), steps=12, rows=3, half=96, thick=0.18, forward=0.04)
    moustache(hair, skull, [(0.0, -0.3, 0.03), (0.16, -0.31, 0.05), (0.32, -0.37, 0.05), (0.42, -0.52, 0.06)], [0.05, 0.085, 0.085, 0.0], off=0.04, sides=6)
    cloth, dark = fabric("Bandana", D_RED), fabric("BandanaBand", shade(D_RED, 0.72))
    cap_dome(cloth, [(0.42, 0.755, 0.765, 0, 0), (0.58, 0.75, 0.76, 0, 0), (0.74, 0.56, 0.58, 0, -0.02)], seg=16, n=2.5, tip=(0, -0.03, 0.79))
    cap_dome(dark, [(0.355, 0.775, 0.78, 0, 0), (0.5, 0.79, 0.795, 0, 0)], seg=16, n=2.5)
    skull.wrap(cloth, [(0.02, 0.06, -20), (0.4, 0.09, -8)], thick=0.12, steps=6)
    # the knot behind, with two tails
    bead(dark, (0.1, -0.82, 0.34), 0.14, squash=(1.2, 0.9, 1))
    for dx, z1 in ((-0.12, -0.28), (0.2, -0.16)):
        x = 0.1 + dx * 0.4
        cloth.loft([[(x - 0.07, -0.82, 0.34), (x + 0.07, -0.82, 0.34), (x + 0.07, -0.88, 0.34), (x - 0.07, -0.88, 0.34)], [(0.1 + dx - 0.13, -0.95, z1), (0.1 + dx + 0.13, -0.95, z1 + 0.06), (0.1 + dx + 0.13, -1.0, z1 + 0.06), (0.1 + dx - 0.13, -1.0, z1)]])
    ring = metal("Earring", GOLD)
    loop(ring, (0.83, 0.0, -0.28), 0.09, 0.026, seg=7, sides=4, facing="x")
    return out + [hair, cloth, dark, ring]


def docker_torso():
    up, _ = body(belly=0.2, chest=0.08)
    shirt, jerkin, dark, lace = fabric("Shirt", D_SHIRT), leather("Jerkin", D_LEATHER), leather("JerkinTrim", shade(D_LEATHER, 0.66)), fabric("Laces", (226, 206, 160))
    up.build(jerkin)
    up.sheet(shirt, [(0.96, linx(-0.5, 0.5, 3)), (0.6, linx(-0.4, 0.4, 3)), (0.1, linx(-0.22, 0.22, 3)), (-0.3, linx(-0.14, 0.14, 3))], off=0.025, t=0.1)
    skin = smooth("Chest", SKIN["NpcDocker"])
    up.sheet(skin, [(0.96, linx(-0.28, 0.28, 3)), (0.6, linx(-0.17, 0.17, 3)), (0.34, linx(-0.02, 0.02, 3))], off=0.045, t=0.1)
    lapels(dark, up, [(0.46, 0.88), (0.36, 0.6), (0.18, 0.1), (0.1, -0.34)], [(0.6, 0.86), (0.5, 0.58), (0.3, 0.06), (0.2, -0.4)], off=0.07, t=0.12)
    for z in (0.34, 0.1, -0.14):
        w = lerp(0.2, 0.32, (z + 0.14) / 0.48)
        for s in (-1, 1):
            lace.tube([(s * w, up.front(w, z) + 0.09, z), (0, up.front(0, z) + 0.07, z - 0.09), (-s * w * 0.9, up.front(w, z - 0.2) + 0.09, z - 0.2)], [0.024] * 3, sides=4)
    up.band(dark, -0.94, -0.78, 0.04)
    up.sheet(dark, [(0.86, linx(-0.8, 0.8, 3)), (0.56, linx(-0.8, 0.8, 3)), (0.44, [-0.3, 0.0, 0.3])], off=0.03, t=0.08, back=True)
    neck_ring(shirt, z=0.9, hw=0.85, hd=0.74, h=0.2)
    return [jerkin, shirt, skin, dark, lace]


def docker_hips():
    _, low = body(belly=0.2, hips=0.1)
    trousers, strap, brass, iron = fabric("Trousers", D_TROUSERS), leather("Belt", (72, 48, 34)), metal("Buckle", BRASS), metal("Hook", IRON)
    grip = wood("HookGrip", (150, 104, 62))
    low.build(trousers)
    belt(low, strap, brass, z=0.08, h=0.24, off=0.07, buckle_w=0.36)
    # a cargo hook hanging at the right hip
    x, y = 0.52, 0.84
    grip.cyl(0.06, 0.06, 0.34, at=(x - 0.17, y, 0.02), rot=(0, 90, 0), segments=6)
    iron.tube([(x, y, 0.0), (x, y, -0.24), (x + 0.13, y + 0.02, -0.4), (x + 0.04, y + 0.04, -0.55), (x - 0.12, y + 0.05, -0.5)], [0.04, 0.045, 0.05, 0.045, 0.035], sides=5, tip=(x - 0.17, y + 0.06, -0.36))
    return [trousers, strap, brass, iron, grip]


def docker_upper_arm():
    shirt = fabric("Shirt", D_SHIRT)
    sleeve(shirt, z0=-0.64, r0=0.6, r1=0.58)
    cuff(shirt, -0.55, 0.595, h=0.26, bulge=0.045)
    return [shirt]


def docker_upper_arm_left():
    """The left shoulder, with a leather pad for carrying crates."""
    out = docker_upper_arm()
    pad, dark, brass = leather("Pad", D_LEATHER), leather("PadStrap", shade(D_LEATHER, 0.6)), metal("Rivets", BRASS)
    tubeshell(pad, [(0.16, 0.68), (0.48, 0.68), (0.7, 0.58), (0.84, 0.36)], r=0.26, cx=0.02)
    cuff(dark, 0.2, 0.675, h=0.14, bulge=0.03, flare=0.0, cx=0.02)
    cuff(dark, -0.12, 0.585, h=0.12, bulge=0.03, flare=0.0)
    for y in (-0.3, 0.0, 0.3):
        bead(brass, (0.7, y, 0.4), 0.05, seg=5)
    return out + [pad, dark, brass]


def docker_lower_arm():
    skin, wrap = smooth("Forearm", SKIN["NpcDocker"]), leather("WristWrap", D_LEATHER)
    forearm(skin, 0.04)
    cuff(wrap, -0.4, 0.525, h=0.28, bulge=0.04, flare=0.0)
    return [skin, wrap]


def docker_thigh():
    p, patch = fabric("Trousers", D_TROUSERS), fabric("Patch", shade(D_TROUSERS, 0.72))
    legging(p)
    patch.box((0.46, 0.06, 0.42), at=(-0.02, 0.545, -0.4), rot=(0, 6, 0))
    return [p, patch]


# =============================================================================== Fishwife

F_SCARF = (208, 84, 62)
F_SHAWL = (86, 128, 138)
F_BLOUSE = (238, 226, 204)
F_SKIRT = (92, 78, 122)
F_APRON = (226, 214, 188)
F_HAIR = (128, 78, 48)
WICKER = (184, 140, 84)


def fishwife_head():
    skin = SKIN["NpcFishwife"]
    skull = ROUND()
    out = face(skull, skin, eyes=(0.225, 0.02, 0.13, 0.17), pupil_color=(60, 92, 72), lash=True, brows={"color": (104, 62, 40), "z": 0.215, "r": 0.03, "arch": 0.05, "tilt": -0.02, "len": 0.13},
               nose={"kind": "button", "size": 0.12, "z": -0.14, "color": blush(skin, 0.5)}, mouth={"kind": "open", "z": -0.32, "w": 0.22, "curve": 0.07, "depth": 0.17}, cheeks={"x": 0.45, "z": -0.18, "rx": 0.15, "rz": 0.13, "h": 0.04, "color": blush(skin, 0.6)})
    hair = smooth("Hair", F_HAIR)
    # a rolled fringe in front, the sides under the scarf, and the bun on top
    for s in (-1, 1):
        hair.tube([(s * 0.0, 0.72, 0.41), (s * 0.26, 0.71, 0.41), (s * 0.5, 0.56, 0.35), (s * 0.66, 0.34, 0.16), (s * 0.69, 0.22, -0.06)], [0.11, 0.13, 0.12, 0.09, 0.04], sides=6)
    hair.ball(0.34, at=(0, -0.2, 0.86), squash=(1, 1, 0.85), subdiv=2)
    scarf, dark = fabric("Headscarf", F_SCARF), fabric("ScarfTrim", shade(F_SCARF, 0.74))
    skull.wrap(scarf, [(-0.42, 0.04, -14), (-0.1, 0.1, 4), (0.24, 0.1, 24), (0.44, 0.09, 40)], thick=0.14, steps=10)
    cap_dome(scarf, [(0.4, 0.735, 0.73, 0, -0.02), (0.56, 0.69, 0.68, 0, -0.04), (0.7, 0.46, 0.46, 0, -0.1)], seg=16, n=2.4, tip=(0, -0.14, 0.75))
    # the rolled edge, and the knot with two rabbit-ear ends on top at the front
    edge = [(0, 0.71, 0.5), (0.34, 0.65, 0.48), (0.6, 0.42, 0.42), (0.74, 0.12, 0.2), (0.77, -0.02, -0.1), (0.7, -0.14, -0.4)]
    for s in (-1, 1):
        dark.tube([(s * x, y, z) for x, y, z in edge], [0.085, 0.085, 0.08, 0.07, 0.06, 0.045], sides=5)
    bead(dark, (0, 0.76, 0.54), 0.13)
    for s in (-1, 1):
        feather(scarf, [(s * 0.04, 0.74, 0.56), (s * 0.16, 0.76, 0.66), (s * 0.28, 0.74, 0.8), (s * 0.34, 0.7, 0.94)], 0.13, thick=0.06, up=(0, 1, 0.2))
    return out + [hair, scarf, dark]


def fishwife_torso():
    up, _ = body(belly=0.12, chest=0.14)
    blouse, bodice, shawl, fringe = fabric("Blouse", F_BLOUSE), fabric("Bodice", (132, 74, 60)), fabric("Shawl", F_SHAWL), fabric("ShawlTrim", shade(F_SHAWL, 0.72))
    lace, strap, wicker, fish = fabric("Laces", (240, 224, 180)), leather("Strap", (96, 62, 40)), fabric("Creel", WICKER), smooth("Fish", (138, 168, 184))
    up.build(blouse)
    up.band(bodice, -0.95, 0.26, 0.025)
    for z in (0.06, -0.2, -0.46):
        for s in (-1, 1):
            lace.tube([(s * 0.15, up.front(0.15, z) + 0.05, z), (-s * 0.15, up.front(0.15, z - 0.2) + 0.05, z - 0.2)], [0.026] * 2, sides=4)
    # the shawl: round the shoulders, crossed and knotted on the chest
    neck_ring(shawl, z=0.86, hw=0.9, hd=0.78, h=0.26, flare=0.06)
    shawl.loft([up.ring(0.5, 0.1), up.ring(0.84, 0.05), up.ring(1.03, 0.03)])
    up.band(fringe, 0.42, 0.52, 0.115)
    for s in (-1, 1):
        o = 0.1 if s > 0 else 0.125
        up.sheet(shawl, [(0.5, [s * 0.14, s * 0.5, s * 0.86]), (0.3, [s * 0.02, s * 0.28, s * 0.5]), (0.12, [-s * 0.04, s * 0.06, s * 0.14])], off=o, t=0.08)
        up.sheet(shawl, [(0.16, [s * 0.0, s * 0.14]), (-0.2, [s * 0.1, s * 0.36]), (-0.28, [s * 0.14, s * 0.3])], off=o, t=0.06)
    bead(shawl, (0, up.front(0, 0.16) + 0.12, 0.16), 0.15, squash=(1.1, 0.8, 0.9))
    # a creel on the back, its strap across the chest, a fish's tail sticking out
    up.strap(strap, [(0.62, 0.9), (0.3, 0.3), (-0.3, -0.4), (-0.8, -0.86)], width=0.15, off=0.045, t=0.07)
    wicker.loft([rr(-0.72, 0.42, 0.2, 0.2, r=0.16, k=2, cy=-0.84), rr(-0.3, 0.56, 0.28, 0.28, r=0.2, k=2, cy=-0.86), rr(0.12, 0.6, 0.3, 0.3, r=0.2, k=2, cy=-0.87)])
    strap.loft([rr(-0.34, 0.585, 0.305, r=0.2, k=2, cy=-0.86), rr(-0.22, 0.605, 0.315, r=0.2, k=2, cy=-0.86)])
    strap.loft([rr(0.08, 0.65, 0.34, r=0.22, k=2, cy=-0.87), rr(0.2, 0.65, 0.34, r=0.22, k=2, cy=-0.87)])
    fish.loft([[(0.1, -0.84, 0.1), (0.2, -0.95, 0.1), (0.3, -0.84, 0.1), (0.2, -0.73, 0.1)], [(0.2, -0.84, 0.42), (0.25, -0.88, 0.42), (0.3, -0.84, 0.42), (0.25, -0.8, 0.42)], [(0.08, -0.86, 0.66), (0.3, -0.92, 0.6), (0.5, -0.86, 0.62), (0.3, -0.8, 0.6)]])
    fish.loft([[(-0.3, -0.84, 0.1), (-0.2, -0.93, 0.1), (-0.1, -0.84, 0.1), (-0.2, -0.75, 0.1)], [(-0.22, -0.84, 0.34), (-0.18, -0.87, 0.34), (-0.14, -0.84, 0.34), (-0.18, -0.81, 0.34)], [(-0.38, -0.86, 0.5), (-0.18, -0.9, 0.46), (0.0, -0.86, 0.52), (-0.18, -0.82, 0.46)]])
    return [blouse, bodice, shawl, fringe, lace, strap, wicker, fish]


def skirt_hips(piece, flare=0.14, z0=-0.5, z1=0.3):
    """The top of a skirt over the hips (lower torso): flares over the thighs' own panels."""
    shell = Shell([(z0, 1.05 + flare * 0.7, 0.6 + flare * 1.1, 0.6 + flare, 0.0), (-0.1, 1.06, 0.64, 0.63, 0.0), (z1, 1.02, 0.585, 0.575, 0.0)], r=0.26)
    shell.build(piece)
    return shell


def fishwife_hips():
    trousers_skirt, apron, band = fabric("Skirt", F_SKIRT), fabric("Apron", F_APRON), fabric("ApronTie", shade(F_APRON, 0.82))
    low = skirt_hips(trousers_skirt)
    low.band(band, 0.08, 0.27, 0.05)
    low.sheet(apron, [(0.2, linx(-0.66, 0.66, 5)), (-0.48, linx(-0.74, 0.74, 5))], off=0.085, t=0.12)
    apron_bow(band, y=-0.64, z=0.2)
    return [trousers_skirt, apron, band]


def fishwife_upper_arm():
    shawl, trim, blouse = fabric("Shawl", F_SHAWL), fabric("ShawlTrim", shade(F_SHAWL, 0.72)), fabric("Blouse", F_BLOUSE)
    tubeshell(shawl, [(0.16, 0.69), (0.5, 0.65), (0.7, 0.55), (0.8, 0.3)], r=0.24, cx=0.02)
    cuff(trim, 0.15, 0.68, h=0.1, bulge=0.025, flare=0.0, cx=0.02)
    tubeshell(blouse, [(-0.64, 0.575), (-0.36, 0.64), (0.2, 0.58)], r=0.2)
    cuff(blouse, -0.6, 0.575, h=0.14, bulge=0.05)
    return [shawl, trim, blouse]


def fishwife_thigh():
    under, skirt_p, apron, trim = fabric("Trousers", (84, 66, 58)), fabric("Skirt", F_SKIRT), fabric("Apron", F_APRON), fabric("SkirtHem", shade(F_SKIRT, 0.7))
    legging(under, z1=0.5)
    skirt(skirt_p, [(0.56, 0.62, 0.62, 0.62, 0.02), (-0.1, 0.68, 0.72, 0.7, 0.05), (-0.86, 0.78, 0.82, 0.8, 0.09)])
    skirt(trim, [(-0.8, 0.815, 0.85, 0.83, 0.09), (-0.98, 0.835, 0.875, 0.855, 0.1)], t=0.1)
    panel(apron, -0.492, 0.25, 0.4, -0.7, 0.73, 0.86, rows=1, n=4, t=0.06, curve=0.06)
    return [under, skirt_p, apron, trim]


# =============================================================================== Farmer

DENIM = (74, 106, 152)
CHECK = (204, 74, 58)
CHECK_DARK = (150, 44, 40)
STRAW = (230, 198, 116)
STRAW_HAIR = (222, 172, 84)


def farmer_head():
    skin = SKIN["NpcFarmer"]
    skull = SOFT()
    out = face(skull, skin, eyes=(0.225, 0.03, 0.14, 0.185), pupils=(0.088, 0.122), pupil_color=(64, 88, 60), brows={"color": (186, 132, 56), "z": 0.29, "r": 0.04, "arch": 0.06, "tilt": -0.03},
               nose={"kind": "button", "size": 0.105, "z": -0.13}, mouth={"kind": "grin", "z": -0.34, "w": 0.23, "curve": 0.07, "depth": 0.13, "tilt": 0.02}, cheeks={"x": 0.42, "z": -0.2, "rx": 0.11, "rz": 0.09}, freckles=True)
    hair = smooth("Hair", STRAW_HAIR)
    skull.wrap(hair, [(-0.24, 0.02, 26), (0.08, 0.07, 34), (0.44, 0.06, 46)], thick=0.12, steps=8)
    for x0, x1, z1 in ((-0.4, -0.5, 0.16), (-0.16, -0.22, 0.2), (0.1, 0.02, 0.22), (0.36, 0.44, 0.14)):
        y = skull.y(x1, z1)
        lock(hair, [(x0, 0.58, 0.44), ((x0 + x1) / 2, y + 0.05, 0.32), (x1, y + 0.05, z1)], [0.1, 0.1], sides=4)
    for s in (-1, 1):
        lock(hair, [(s * 0.66, -0.1, 0.16), (s * 0.8, -0.16, -0.04), (s * 0.9, -0.2, -0.2)], [0.14, 0.11], sides=4)
    hat, ribbon, rim = fabric("StrawHat", STRAW), fabric("Ribbon", CHECK), fabric("StrawEdge", shade(STRAW, 0.8))
    wave = lambda a: 0.07 * math.sin(3 * a + 0.6)
    brim(hat, [(0.6, 0.6, 0.45, 0.37), (1.14, 1.14, 0.36, 0.3)], seg=18, n=2, wave=wave)
    cap_dome(hat, [(0.4, 0.76, 0.77, 0, 0), (0.66, 0.72, 0.73, 0, 0), (0.86, 0.6, 0.61, 0, 0), (0.94, 0.38, 0.39, 0, 0)], seg=14, n=2.2, tip=(0, 0, 0.92))
    cap_dome(ribbon, [(0.43, 0.79, 0.8, 0, 0), (0.6, 0.765, 0.775, 0, 0)], seg=14, n=2.2)
    for z1, dx, k in ((0.22, 0.1, 0.96), (0.3, 0.3, 1.0)):
        ribbon.loft([[(-0.72 * k, -0.36 * k, 0.56 * k), (-0.64 * k, -0.42 * k, 0.56 * k), (-0.64 * k, -0.42 * k, 0.45), (-0.72 * k, -0.36 * k, 0.45)], [(-0.84 - dx * 0.4, -0.5 - dx, z1 + 0.1), (-0.8 - dx * 0.4, -0.56 - dx, z1 + 0.1), (-0.8 - dx * 0.4, -0.56 - dx, z1 - 0.08), (-0.84 - dx * 0.4, -0.5 - dx, z1 - 0.08)]])
    edge = []
    for j in range(19):
        a = j / 18 * TAU
        edge.append((1.14 * math.cos(a), 1.14 * math.sin(a), 0.33 + wave(a)))
    rim.tube(edge, [0.05] * 19, sides=4)
    tilt([hat, ribbon, rim], (9, -4, 0), (0, 0, 0.4))
    wheat = fabric("Wheat", (238, 206, 104))
    wheat.tube([(0.12, 0.66, -0.37), (0.36, 0.92, -0.32), (0.62, 1.08, -0.2)], [0.02, 0.018, 0.016], sides=4)
    for k, (dx, dz) in enumerate(((0.0, 0.0), (0.07, 0.03), (0.14, 0.07))):
        bead(wheat, (0.62 + dx, 1.08 + dx * 0.5, -0.2 + dz), 0.065, seg=5, squash=(1.2, 0.8, 1))
    return out + [hair, hat, ribbon, rim, wheat]


def farmer_torso():
    up, _ = body(belly=0.08, chest=0.04)
    shirt, dark, denim, trim = fabric("Shirt", CHECK), fabric("Checks", CHECK_DARK), fabric("Dungarees", DENIM), fabric("Stitching", shade(DENIM, 0.74))
    brass = metal("Buckles", BRASS)
    up.build(shirt)
    for z in (0.66, 0.2, -0.26):
        up.band(dark, z - 0.06, z + 0.06, 0.014)
    for x in (-0.72, 0.72):
        for back in (False, True):
            up.strap(dark, [(x, 0.84), (x, -0.3)], width=0.12, off=0.024, t=0.05, back=back)
    neck_ring(shirt, z=0.9, hw=0.84, hd=0.74, h=0.2)
    # the dungarees: round the waist, a bib in front, a high back
    up.band(denim, -0.95, -0.44, 0.05)
    up.sheet(denim, [(0.38, linx(-0.44, 0.44, 5)), (0.1, linx(-0.5, 0.5, 5)), (-0.46, linx(-0.66, 0.66, 5))], off=0.065, t=0.1)
    up.sheet(denim, [(0.4, linx(-0.3, 0.3, 3)), (0.0, linx(-0.44, 0.44, 3)), (-0.46, linx(-0.7, 0.7, 3))], off=0.065, t=0.1, back=True)
    up.strap(trim, [(-0.45, 0.33), (0.45, 0.33)], width=0.06, off=0.085, t=0.1)
    up.sheet(trim, [(0.12, linx(-0.26, 0.26, 3)), (-0.24, linx(-0.26, 0.26, 3)), (-0.32, [-0.16, 0, 0.16])], off=0.085, t=0.08)
    # the right strap is up, the left one hangs undone
    strap_over(denim, up, 0.38, 0.2, 0.36, 0.34, width=0.2, off=0.06, xs=0.56)
    up.strap(denim, [(-0.2, 0.36), (-0.44, 0.1), (-0.6, -0.3)], width=0.18, off=0.1, t=0.06, back=True)
    denim.loft([[(x, up.front(x, z) + o, z) for x, z, o in row] for row in ([(-0.46, 0.36, 0.06), (-0.3, 0.36, 0.06), (-0.3, 0.36, 0.12), (-0.46, 0.36, 0.12)], [(-0.62, 0.3, 0.16), (-0.5, 0.24, 0.16), (-0.5, 0.24, 0.22), (-0.62, 0.3, 0.22)], [(-0.74, -0.1, 0.12), (-0.58, -0.14, 0.12), (-0.58, -0.14, 0.18), (-0.74, -0.1, 0.18)])])
    for x, z, o in ((0.36, 0.28, 0.08), (-0.36, 0.28, 0.08), (-0.65, -0.08, 0.17)):
        disc(brass, (x, up.front(x, z) + o, z), 0.08, t=0.06, seg=6, dome=1)
    return [shirt, dark, denim, trim, brass]


def farmer_hips():
    _, low = body(belly=0.08, hips=0.04)
    denim, trim, brass = fabric("Dungarees", DENIM), fabric("Stitching", shade(DENIM, 0.74)), metal("Buttons", BRASS)
    low.build(denim, off=0.02)
    low.band(denim, 0.14, 0.37, 0.06)
    for s in (-1, 1):
        low.strap(trim, [(s * 0.5, 0.06), (s * 0.86, -0.16)], width=0.07, off=0.035, t=0.06)
        low.sheet(trim, [(-0.04, [s * 0.3, s * 0.82]), (-0.3, [s * 0.34, s * 0.78])], off=0.045, t=0.08, back=True)
        disc(brass, (s * 0.95, 0.5, 0.06), 0.06, t=0.16, seg=6, dome=1)
    return [denim, trim, brass]


def checked_sleeve(short=True):
    def make():
        shirt, dark = fabric("Shirt", CHECK), fabric("Checks", CHECK_DARK)
        sleeve(shirt, z0=-0.64, r0=0.585, r1=0.575)
        stripe_bars(dark, 0.585, -0.5, 0.56, ys=(-0.2, 0.2), w=0.12, faces="xy")
        for z in (-0.16, 0.3):
            cuff(dark, z, 0.58, h=0.13, bulge=0.016, flare=0.0)
        cuff(shirt, -0.56, 0.585, h=0.24, bulge=0.05)
        return [shirt, dark]

    return make


def farmer_thigh(patched=False):
    def make():
        p, trim = fabric("Dungarees", DENIM), fabric("Stitching", shade(DENIM, 0.74))
        legging(p, r0=0.565, r1=0.565)
        trim.box((0.06, 0.06, 1.1), at=(0.555, 0, -0.06))
        out = [p, trim]
        if patched:
            patch = fabric("Patch", CHECK)
            patch.box((0.46, 0.06, 0.4), at=(0.0, 0.56, -0.36), rot=(0, -7, 0))
            out.append(patch)
        return out

    return make


# =============================================================================== Baker

B_WHITE = (246, 244, 238)
B_APRON = (228, 216, 192)
B_CHECK = (102, 112, 138)
B_RED = (200, 62, 54)


def baker_head():
    skin = SKIN["NpcBaker"]
    skull = ROUND()
    skull.rows = [(z, hw * (1.06 if z < 0.1 else 1.0), hf * (1.02 if z < 0.1 else 1.0), hb) for z, hw, hf, hb in skull.rows]
    hair_c = (80, 52, 36)
    out = face(skull, skin, eyes=(0.215, 0.05, 0.12, 0.16), pupils=(0.08, 0.11), pupil_color=(60, 38, 26), brows={"color": hair_c, "z": 0.29, "r": 0.042, "arch": 0.07, "tilt": -0.02, "len": 0.13},
               nose={"kind": "button", "size": 0.12, "z": -0.12, "color": blush(skin, 0.45)}, mouth={"kind": "open", "z": -0.34, "w": 0.24, "curve": 0.08, "depth": 0.18}, cheeks={"x": 0.45, "z": -0.17, "rx": 0.17, "rz": 0.15, "h": 0.07, "color": blush(skin, 0.7)})
    tache = smooth("Hair", hair_c)
    moustache(tache, skull, [(0.01, -0.24, 0.02), (0.12, -0.265, 0.03), (0.23, -0.23, 0.02), (0.28, -0.17, 0.02)], [0.04, 0.055, 0.04, 0.0], off=0.03, sides=5)
    skull.wrap(tache, [(-0.16, 0.02, 24), (0.14, 0.06, 34), (0.44, 0.06, 40)], thick=0.12, steps=8)
    hat, band = fabric("Toque", B_WHITE), fabric("ToqueBand", (226, 222, 214))
    cap_dome(band, [(0.36, 0.75, 0.755, 0, 0), (0.62, 0.77, 0.775, 0, 0)], seg=16)

    def puff(z, r, cx, cy, deep):
        return [(cx + r * (1 + (deep if j % 2 else 0)) * math.cos(a), cy + r * (1 + (deep if j % 2 else 0)) * math.sin(a), z) for j, a in ((j, j / 20 * TAU) for j in range(20))]

    hat.loft([puff(0.58, 0.74, 0, 0, 0.0), puff(0.8, 0.8, 0.0, 0.0, 0.05), puff(1.12, 1.0, -0.05, -0.02, 0.09), puff(1.36, 1.04, -0.13, -0.04, 0.09), puff(1.54, 0.84, -0.2, -0.06, 0.07)], tip=(-0.22, -0.06, 1.58))
    return out + [tache, hat, band]


def baker_torso():
    up, _ = body(belly=0.36, chest=0.04)
    white, trim, scarf, buttons = fabric("Jacket", B_WHITE), fabric("JacketTrim", (210, 208, 206)), fabric("Neckerchief", B_RED), smooth("Buttons", (70, 84, 120))
    up.build(white)
    # double-breasted: the flap's edge runs down the left side
    up.sheet(white, [(0.72, linx(-0.46, 0.5, 5)), (0.2, linx(-0.42, 0.46, 5)), (-0.4, linx(-0.38, 0.42, 5)), (-0.95, linx(-0.4, 0.4, 5))], off=0.04, t=0.08)
    up.strap(trim, [(-0.46, 0.74), (-0.42, 0.2), (-0.38, -0.4), (-0.4, -0.95)], width=0.07, off=0.055, t=0.08)
    for z in (0.44, 0.1, -0.24):
        for x in (-0.24, 0.28):
            disc(buttons, (x, up.front(x, z) + 0.035, z), 0.075, t=0.07, seg=6, dome=1)
    neck_ring(scarf, z=0.88, hw=0.86, hd=0.78, h=0.24, flare=0.06)
    bead(scarf, (0, 0.84, 0.66), 0.12, squash=(1.1, 0.8, 1))
    for s in (-1, 1):
        scarf.loft([[(0.0, 0.72, 0.64), (s * 0.1, 0.72, 0.64), (s * 0.1, 0.82, 0.64), (0.0, 0.82, 0.64)], [(s * 0.06, 0.76, 0.4), (s * 0.26, 0.74, 0.46), (s * 0.26, 0.81, 0.46), (s * 0.06, 0.83, 0.4)]])
    return [white, trim, scarf, buttons]


def floury(x, z, r, seed):
    """A splash of flour: an uneven outline of (x, z)."""
    rng = rng_for("flour", seed)
    return [(x + r * k * math.cos(a), z + r * k * math.sin(a)) for a, k in ((j / 9 * TAU, rng.uniform(0.7, 1.2)) for j in range(9))]


def baker_hips():
    _, low = body(belly=0.36, hips=0.16)
    trousers, apron, band, flour = fabric("Trousers", B_CHECK), fabric("Apron", B_APRON), fabric("ApronTie", shade(B_APRON, 0.82)), fabric("Flour", (252, 250, 246))
    towel = fabric("Towel", (146, 176, 196))
    low.build(trousers)
    apron_hips(low, apron, band)
    apron_bow(band)
    # a hand's worth of flour, and a tea towel tucked in at the right
    pts = floury(-0.34, -0.2, 0.16, 1)
    flour.loft([[(x, low.front(x, z) + o, z) for x, z in pts] for o in (0.06, 0.105)])
    towel.loft([[(x, y, z) for x, y in ((0.5, 0.8), (0.78, 0.74), (0.78, 0.82), (0.5, 0.88))] for z in (0.26, -0.1)] + [[(0.46, 0.85, -0.5), (0.8, 0.8, -0.46), (0.8, 0.87, -0.46), (0.46, 0.92, -0.5)]])
    return [trousers, apron, band, flour, towel]


def baker_upper_arm():
    white, trim = fabric("Jacket", B_WHITE), fabric("JacketTrim", (210, 208, 206))
    sleeve(white, z0=-0.64, r0=0.6, r1=0.58)
    cuff(trim, -0.55, 0.595, h=0.26, bulge=0.05)
    return [white, trim]


def baker_thigh():
    trousers, apron, flour = fabric("Trousers", B_CHECK), fabric("Apron", B_APRON), fabric("Flour", (252, 250, 246))
    legging(trousers)
    panel(apron, -0.492, 0.37, 0.5, -0.9, 0.76, 0.84, rows=2)
    for pts in (floury(-0.1, -0.5, 0.17, 2), floury(0.14, -0.12, 0.1, 3)):
        flour.loft([[(px, lerp(0.76, 0.84, (0.5 - pz) / 1.4) + o, pz) for px, pz in pts] for o in (-0.07, 0.016)])
    return [trousers, apron, flour]


# =============================================================================== Lady

TEAL = (26, 132, 134)
TEAL_DARK = (16, 92, 100)
L_CREAM = (246, 234, 210)
L_HAIR = (58, 32, 26)


def lady_head():
    skin = SKIN["NpcLady"]
    skull = SOFT()
    out = face(skull, skin, eyes=(0.225, 0.02, 0.135, 0.18), pupils=(0.09, 0.122), pupil_color=(44, 30, 24), eye_tilt=0, lash=True, brows={"color": L_HAIR, "z": 0.275, "r": 0.028, "arch": 0.065, "tilt": -0.015, "len": 0.13},
               nose={"kind": "button", "size": 0.085, "z": -0.14, "color": shade(blush(skin, 0.15), 0.97)}, mouth={"kind": "lips", "z": -0.34, "w": 0.17, "curve": 0.075, "color": (184, 58, 66)}, cheeks={"x": 0.42, "z": -0.19, "rx": 0.12, "rz": 0.09, "color": blush(skin, 0.4)}, ear=False)
    hair = smooth("Hair", L_HAIR)
    skull.wrap(hair, [(-0.36, 0.04, 8), (0.0, 0.1, 22), (0.44, 0.08, 40)], thick=0.14, steps=10)
    # a side-swept fringe and ringlets over both shoulders
    for s, pts in ((1, [(-0.22, 0.6, 0.46), (0.14, 0.72, 0.36), (0.42, 0.63, 0.22), (0.62, 0.46, 0.0)]), (-1, [(-0.16, 0.62, 0.46), (-0.4, 0.66, 0.34), (-0.56, 0.54, 0.16), (-0.66, 0.4, -0.04)])):
        lock(hair, pts, [0.12, 0.14, 0.12], sides=5)
    for s in (-1, 1):
        for x, y, n, dz in ((0.7, 0.22, 4, 0.0), (0.76, -0.16, 4, -0.08)):
            pts, radii = [], []
            for k in range(n + 1):
                pts.append((s * (x + 0.04 * math.cos(k * 2.2) + 0.03 * k / n), y + 0.04 * math.sin(k * 2.2) + 0.05 * k / n, 0.06 + dz - k * 0.19))
                radii.append(0.16 if k % 2 == 0 else 0.1)
            hair.tube(pts, radii, sides=5, tip=(s * (x + 0.04), y + 0.08, 0.06 + dz - (n + 0.7) * 0.19))
    pearl = smooth("Pearls", (250, 242, 226))
    hat, band, plume = fabric("Hat", TEAL_DARK), metal("HatBand", GOLD), fabric("Plume", L_CREAM)
    brim(hat, [(0.6, 0.6, 0.46, 0.38), (1.2, 1.1, 0.52, 0.45)], seg=16, n=2, wave=lambda a: 0.1 * math.cos(2 * a) + 0.02)
    cap_dome(hat, [(0.42, 0.78, 0.78, 0, 0), (0.68, 0.74, 0.74, 0, 0), (0.82, 0.56, 0.56, 0, 0)], seg=12, n=2.2, tip=(0, 0, 0.86))
    cap_dome(band, [(0.46, 0.81, 0.81, 0, 0), (0.58, 0.795, 0.795, 0, 0)], seg=12, n=2.2)
    # plumes sweeping back from a brooch on the right
    feather(plume, [(0.76, 0.3, 0.56), (0.86, 0.14, 0.84), (0.84, -0.16, 1.06), (0.74, -0.52, 1.14), (0.6, -0.9, 1.06), (0.5, -1.24, 0.84), (0.46, -1.4, 0.6)], 0.24, thick=0.08, up=(1, 0, 0.45))
    feather(plume, [(0.76, 0.26, 0.54), (0.96, 0.04, 0.68), (1.0, -0.28, 0.78), (0.98, -0.64, 0.74), (0.94, -0.94, 0.56)], 0.18, thick=0.07, up=(1, 0, 0.3))
    tilt([hat, band, plume], (8, 8, 0), (0, 0, 0.45))
    bead(pearl, (0.84, 0.26, 0.6), 0.1)
    for s in (-1, 1):
        bead(pearl, (s * 0.6, 0.46, -0.26), 0.08, seg=5)
    return out + [hair, hat, band, plume, pearl]


def lady_torso():
    up, _ = body(chest=0.16, belly=-0.02)
    teal, gold, cream, skin, pearl = fabric("Bodice", TEAL), fabric("GoldTrim", GOLD), fabric("Chemise", L_CREAM), smooth("Neck", SKIN["NpcLady"]), smooth("Pearls", (250, 242, 226))
    up.build(teal)
    # a wide neckline: skin above a lace edge
    skin.loft([up.ring(0.56, 0.02), up.ring(0.84, 0.02), up.ring(1.01, 0.015)])
    up.band(cream, 0.46, 0.62, 0.06)
    up.band(gold, 0.4, 0.48, 0.035)
    # the stomacher: a cream V laced with gold
    up.sheet(cream, [(0.44, linx(-0.36, 0.36, 3)), (-0.2, linx(-0.22, 0.22, 3)), (-0.95, linx(-0.07, 0.07, 3))], off=0.03, t=0.08)
    for s in (-1, 1):
        up.strap(gold, [(s * 0.39, 0.42), (s * 0.25, -0.2), (s * 0.09, -0.95)], width=0.075, off=0.05, t=0.08)
        up.strap(gold, [(s * 0.78, 0.42), (s * 0.66, -0.2), (s * 0.56, -0.9)], width=0.045, off=0.025, t=0.06)
    for z in (0.2, -0.1, -0.42):
        w = lerp(0.14, 0.29, (z + 0.42) / 0.62)
        up.strap(gold, [(-w, z), (w, z)], width=0.05, off=0.045, t=0.06)
    up.strap(gold, [(0, 0.42), (0, -0.9)], width=0.07, off=0.04, t=0.06, back=True)
    # pearls
    for j in range(7):
        a = math.radians(202 + j * 22.7)
        x, z = 0.48 * math.cos(a), 0.86 + 0.3 * math.sin(a)
        bead(pearl, (x, up.front(x, z) + 0.06, z), 0.1, seg=5)
    return [teal, gold, cream, skin, pearl]


def lady_hips():
    teal, gold, cream = fabric("Skirt", TEAL), fabric("GoldTrim", GOLD), fabric("Underskirt", L_CREAM)
    low = skirt_hips(teal, flare=0.22)
    low.band(gold, 0.14, 0.26, 0.045)
    low.sheet(cream, [(0.14, linx(-0.16, 0.16, 3)), (-0.12, linx(-0.26, 0.26, 3)), (-0.53, linx(-0.42, 0.42, 3))], off=0.03, t=0.08)
    for s in (-1, 1):
        low.strap(gold, [(s * 0.17, 0.14), (s * 0.28, -0.12), (s * 0.44, -0.5)], width=0.08, off=0.05, t=0.08)
    # a bustle bow behind
    for s in (-1, 1):
        feather(gold, [(s * 0.02, -0.66, 0.16), (s * 0.28, -0.75, 0.22), (s * 0.58, -0.72, 0.08)], 0.15, thick=0.06, up=(0, 1, 0))
        feather(gold, [(s * 0.02, -0.68, 0.14), (s * 0.16, -0.84, -0.14), (s * 0.26, -0.9, -0.52)], 0.1, thick=0.05, up=(0, 1, 0))
    return [teal, gold, cream]


def lady_upper_arm():
    teal, cream, gold = fabric("Sleeve", TEAL), fabric("Puff", L_CREAM), fabric("GoldTrim", GOLD)
    tubeshell(cream, [(-0.06, 0.6), (0.2, 0.77), (0.5, 0.77), (0.8, 0.46)], r=0.34, cx=0.04)
    # teal straps over the puff
    for x, y in ((0.79, 0.0), (0.0, 0.75), (0.0, -0.75)):
        k = 1.03
        pts = [(x * 0.82 * k, y * 0.82 * k, -0.04), (x * 1.06 * k, y * 1.06 * k, 0.2), (x * 1.06 * k, y * 1.06 * k, 0.5), (x * 0.66 * k, y * 0.64 * k, 0.83)]
        w = (0.0, 0.13) if x else (0.13, 0.0)
        teal.loft([[(px - w[0], py - w[1], pz), (px + w[0], py + w[1], pz), (px * 0.86 + w[0], py * 0.86 + w[1], pz - 0.02), (px * 0.86 - w[0], py * 0.86 - w[1], pz - 0.02)] for px, py, pz in pts])
    cuff(gold, -0.08, 0.59, h=0.12, bulge=0.04, flare=0.0)
    tubeshell(teal, [(-0.68, 0.605), (-0.04, 0.59)], r=0.14)
    return [teal, cream, gold]


def lady_lower_arm():
    teal, lace, gold = fabric("Sleeve", TEAL), fabric("Lace", L_CREAM), fabric("GoldTrim", GOLD)
    tubeshell(teal, [(-0.36, 0.535), (0.5, 0.53)], r=0.1)
    tubeshell(lace, [(-0.6, 0.68), (-0.3, 0.55)], r=0.2)
    cuff(gold, -0.32, 0.545, h=0.12, bulge=0.04, flare=0.0)
    return [teal, lace, gold]


def lady_thigh():
    teal, cream, gold = fabric("Skirt", TEAL), fabric("Underskirt", L_CREAM), fabric("GoldTrim", GOLD)
    tubeshell(cream, [(-0.7, 0.55), (0.6, 0.555)], r=0.15)
    # the outer skirt opens at the front over the cream one
    skirt(teal, [(0.56, 0.64, 0.66, 0.64, 0.02), (-0.1, 0.74, 0.78, 0.78, 0.07), (-1.0, 0.94, 0.96, 0.98, 0.16)])
    skirt(gold, [(-0.92, 0.965, 0.985, 1.005, 0.16), (-1.07, 0.985, 1.005, 1.025, 0.165)], t=0.1)
    panel(cream, -0.492, -0.1, 0.4, -1.0, 0.665, 0.99, rows=1, n=3, t=0.06, curve=0.0, round_=0.0)
    gold.loft([[(x, y, z) for x, y in ((-0.1 + d, y0), (0.0 + d, y0 - 0.005), (0.0 + d, y0 - 0.1), (-0.1 + d, y0 - 0.1))] for d, y0, z in ((-0.04, 0.685, 0.4), (0.02, 1.005, -1.04))])
    return [teal, cream, gold]


def lady_shin():
    cream, gold = fabric("Underskirt", L_CREAM), fabric("GoldTrim", GOLD)
    tubeshell(cream, [(-0.6, 0.72), (-0.1, 0.62), (0.66, 0.522)], r=0.2)
    cuff(gold, -0.58, 0.7, h=0.13, bulge=0.035, flare=0.0)
    return [cream, gold]


# =============================================================================== Scholar

S_GREEN = (40, 84, 60)
S_GREEN_DARK = (28, 60, 44)
S_TRIM = (212, 168, 82)
PARCHMENT = (236, 220, 180)


def scholar_head():
    skin = SKIN["NpcScholar"]
    skull = LONG()
    white = (238, 236, 230)
    out = face(skull, skin, eyes=(0.215, 0.05, 0.12, 0.15), pupils=(0.076, 0.1), pupil_color=(56, 70, 92), brows={"color": white, "z": 0.265, "r": 0.06, "arch": 0.035, "tilt": -0.045, "len": 0.15},
               nose={"kind": "long", "size": 0.14, "z": -0.15}, mouth={"kind": "smile", "z": -0.45, "w": 0.15, "curve": 0.06, "r": 0.032}, cheeks={"x": 0.42, "z": -0.17, "rx": 0.1, "rz": 0.08})
    hair = smooth("Beard", white)
    beard(hair, skull, lambda u: -0.57 + 0.72 * abs(u) ** 3.4, lambda u: -1.36 + 1.0 * abs(u) ** 1.5, lambda u, v: 0.05 + 0.11 * math.sin(math.pi * min(1, v * 0.7 + 0.1)), steps=12, rows=3, half=96, thick=0.17, forward=0.16)
    lock(hair, [(0, 0.84, -1.2), (0.02, 0.92, -1.5), (0.06, 0.9, -1.85)], [0.27, 0.19], sides=6)
    moustache(hair, skull, [(0.0, -0.27, 0.03), (0.16, -0.3, 0.06), (0.34, -0.34, 0.06), (0.44, -0.52, 0.12), (0.46, -0.78, 0.2)], [0.05, 0.085, 0.085, 0.06, 0.0], off=0.04, sides=5)
    skull.wrap(hair, [(-0.62, 0.14, -24), (-0.2, 0.1, 6), (0.16, 0.08, 24), (0.44, 0.06, 36)], thick=0.14, steps=10)
    # half-moon glasses, low on the nose
    glasses = metal("Glasses", GOLD)
    for s in (-1, 1):
        cx, cz, r = 0.2, -0.1, 0.15
        pts = [(s * cx + r * math.cos(a), 0.84, cz + r * math.sin(a) * 0.95) for a in (math.radians(180 + 180 * j / 5) for j in range(6))]
        glasses.tube(pts + [pts[0]], [0.024] * 7, sides=3)
        glasses.tube([(s * (cx + r), 0.84, cz), (s * 0.68, 0.5, 0.0), (s * 0.71, 0.05, 0.02)], [0.018] * 3, sides=3)
    glasses.tube([(-0.06, 0.84, -0.1), (0, 0.88, -0.07), (0.06, 0.84, -0.1)], [0.02] * 3, sides=4)
    hat, band, gold = fabric("Hat", (104, 40, 48)), fabric("HatBand", (74, 28, 36)), fabric("Tassel", GOLD)
    cap_dome(band, [(0.36, 0.75, 0.755, 0, 0), (0.54, 0.77, 0.775, 0, 0)], seg=16)
    rot = lambda ring: [((x - y) * 0.7071, (x + y) * 0.7071, z) for x, y, z in ring]
    hat.loft([rot(rr(0.52, 0.62, 0.62, r=0.3, k=2)), rot(rr(0.66, 0.84, 0.84, r=0.14, k=2)), rot(rr(0.78, 0.9, 0.9, r=0.09, k=2))], tip=(0, 0, 0.8))
    for a in range(4):  # ridges from the corners to the middle
        c, s = math.cos(a * TAU / 4), math.sin(a * TAU / 4)
        hat.tube([(c * 1.1, s * 1.1, 0.78), (c * 0.5, s * 0.5, 0.86), (0, 0, 0.84)], [0.06, 0.07, 0.04], sides=4)
    bead(gold, (0, 0, 0.88), 0.1)
    gold.tube([(0, 0, 0.9), (0.5, 0.32, 0.92), (0.74, 0.48, 0.78), (0.76, 0.5, 0.5)], [0.025] * 4, sides=4)
    cap_dome(gold, [(0.2, 0.1, 0.1, 0.76, 0.5), (0.44, 0.06, 0.06, 0.76, 0.5), (0.52, 0.08, 0.08, 0.76, 0.5)], seg=6, n=2)
    return out + [hair, glasses, hat, band, gold]


def scholar_torso():
    up, _ = body(belly=0.1)
    green, dark, gold, strap = fabric("Robe", S_GREEN), fabric("RobeLining", S_GREEN_DARK), fabric("Embroidery", S_TRIM), leather("Strap", (112, 74, 46))
    up.build(green)
    up.sheet(dark, [(0.9, linx(-0.36, 0.36, 3)), (0.2, linx(-0.22, 0.22, 3)), (-0.95, linx(-0.2, 0.2, 3))], off=0.03, t=0.08)
    for s in (-1, 1):
        up.strap(gold, [(s * 0.42, 0.88), (s * 0.28, 0.2), (s * 0.26, -0.95)], width=0.13, off=0.05, t=0.08)
        # embroidered knots down the band
    # a wide collar over the shoulders
    up.build(dark, off=0.07, z0=0.66)
    up.band(gold, 0.62, 0.7, 0.085)
    neck_ring(dark, z=0.92, hw=0.88, hd=0.76, h=0.22)
    # the satchel's strap, from the right shoulder to the left hip
    for back in (False, True):
        up.strap(strap, [(0.66, 0.9), (0.2, 0.2), (-0.4, -0.5), (-0.74, -0.9)], width=0.16, off=0.1, t=0.1, back=back)
    strap.loft([[(0.58, y, z), (0.74, y, z), (0.74, y * 0.8, z - 0.1), (0.58, y * 0.8, z - 0.1)] for y, z in ((0.66, 0.84), (0.6, 1.02), (0.4, 1.1), (-0.4, 1.1), (-0.6, 1.02), (-0.66, 0.84))])
    return [green, dark, gold, strap]


def scholar_hips():
    green, sash, gold, bag = fabric("Robe", S_GREEN), fabric("Sash", (142, 54, 52)), fabric("Embroidery", S_TRIM), leather("Satchel", (136, 92, 56))
    dark, scroll = leather("Strap", (112, 74, 46)), fabric("Scrolls", PARCHMENT)
    low = skirt_hips(green, flare=0.1)
    low.band(sash, 0.06, 0.27, 0.05)
    bead(sash, (0.2, 0.72, 0.18), 0.14, squash=(1, 0.8, 1))
    for dx, l in ((0.1, 0.6), (0.3, 0.46)):
        sash.loft([[(dx, 0.7, 0.16), (dx + 0.14, 0.7, 0.16), (dx + 0.14, 0.76, 0.16), (dx, 0.76, 0.16)], [(dx - 0.04, 0.84, 0.16 - l), (dx + 0.18, 0.84, 0.16 - l), (dx + 0.18, 0.9, 0.16 - l), (dx - 0.04, 0.9, 0.16 - l)]])
    # a satchel of scrolls at the left hip, in front of the arm
    bag.loft([rr(-0.66, 0.3, 0.12, r=0.1, k=2, cx=-0.66, cy=0.86), rr(-0.2, 0.34, 0.15, r=0.1, k=2, cx=-0.66, cy=0.86), rr(-0.06, 0.33, 0.14, r=0.1, k=2, cx=-0.66, cy=0.86)])
    dark.box((0.6, 0.1, 0.24), at=(-0.66, 0.99, -0.2))
    gold.box((0.12, 0.06, 0.12), at=(-0.66, 1.05, -0.28))
    for x, z1, tiltx in ((-0.84, 0.42, -0.06), (-0.66, 0.56, 0.02), (-0.5, 0.36, 0.08)):
        scroll.tube([(x, 0.86, -0.2), (x + tiltx, 0.88, z1)], [0.085, 0.085], sides=7)
    return [green, sash, gold, bag, dark, scroll]


def scholar_upper_arm():
    green = fabric("Robe", S_GREEN)
    tubeshell(green, [(-0.66, 0.625), (0.5, 0.6), (0.7, 0.49), (0.75, 0.34)], r=0.2)
    return [green]


def scholar_lower_arm():
    green, gold, dark = fabric("Robe", S_GREEN), fabric("Embroidery", S_TRIM), fabric("RobeLining", S_GREEN_DARK)
    # a bell sleeve, hanging deeper behind
    tubeshell(green, [(-0.52, 0.74, 0.8, 0.02, -0.06), (-0.1, 0.62, 0.64, 0.01, -0.02), (0.5, 0.53, 0.53)], r=0.22)
    tubeshell(gold, [(-0.56, 0.765, 0.83, 0.02, -0.06), (-0.42, 0.745, 0.8, 0.02, -0.055)], r=0.23)
    tubeshell(dark, [(-0.575, 0.7, 0.76, 0.02, -0.06), (-0.5, 0.7, 0.76, 0.02, -0.06)], r=0.2)
    return [green, gold, dark]


def scholar_thigh():
    under, green, gold = fabric("RobeLining", S_GREEN_DARK), fabric("Robe", S_GREEN), fabric("Embroidery", S_TRIM)
    tubeshell(under, [(-0.7, 0.55), (0.6, 0.555)], r=0.15)
    skirt(green, [(0.56, 0.62, 0.64, 0.64, 0.02), (-0.1, 0.67, 0.72, 0.71, 0.04), (-1.06, 0.8, 0.84, 0.86, 0.1)])
    skirt(gold, [(-0.94, 0.8, 0.84, 0.86, 0.1), (-1.14, 0.825, 0.865, 0.885, 0.105)], t=0.1)
    panel(gold, -0.494, -0.34, 0.48, -1.1, 0.69, 0.87, rows=1, n=3, t=0.07, curve=0.0, round_=0.0)
    return [under, green, gold]


def scholar_shin():
    green, gold = fabric("Robe", S_GREEN), fabric("Embroidery", S_TRIM)
    tubeshell(green, [(-0.62, 0.68), (-0.1, 0.6), (0.66, 0.522)], r=0.2)
    cuff(gold, -0.58, 0.665, h=0.14, bulge=0.035, flare=0.0)
    return [green, gold]


# =============================================================================== Bard

ORANGE = (236, 130, 44)
PURPLE = (112, 62, 148)
PURPLE_DARK = (76, 40, 104)
B_HAIR = (126, 72, 38)


def bard_head():
    skin = SKIN["NpcBard"]
    skull = SOFT()
    out = face(skull, skin, eyes=(0.225, 0.02, 0.135, 0.175), pupils=(0.086, 0.118), pupil_color=(58, 96, 60), brows={"color": (98, 54, 30), "z": 0.26, "r": 0.04, "arch": 0.05, "tilt": 0.02, "lift": (0.0, 0.08)},
               nose={"kind": "upturned", "size": 0.11, "z": -0.14}, mouth={"kind": "grin", "z": -0.34, "w": 0.18, "curve": 0.05, "depth": 0.1, "tilt": 0.06, "shift": 0.05}, cheeks={"x": 0.43, "z": -0.18, "rx": 0.1, "rz": 0.08})
    hair = smooth("Hair", B_HAIR)
    skull.wrap(hair, [(-0.66, 0.12, -14), (-0.4, 0.14, 4), (0.0, 0.1, 22), (0.44, 0.07, 42)], thick=0.15, steps=10)
    for pts, r in (([(-0.5, 0.4, 0.44), (-0.2, 0.7, 0.34), (0.12, 0.74, 0.24), (0.34, 0.68, 0.2)], [0.14, 0.14, 0.09]), ([(-0.4, 0.52, 0.46), (-0.48, 0.6, 0.24), (-0.6, 0.48, 0.02)], [0.13, 0.12]), ([(0.3, 0.56, 0.46), (0.5, 0.58, 0.26), (0.62, 0.46, 0.06)], [0.12, 0.1])):
        lock(hair, pts, r, sides=5)
    for s in (-1, 1):  # flicked-out ends
        lock(hair, [(s * 0.72, 0.1, -0.4), (s * 0.82, 0.06, -0.6), (s * 0.98, 0.02, -0.66)], [0.16, 0.12], sides=5)
    hat, trim, plume = fabric("Cap", PURPLE), fabric("CapBrim", PURPLE_DARK), fabric("Plume", ORANGE)
    cap_dome(hat, [(0.4, 0.76, 0.78, 0, 0), (0.62, 0.8, 0.8, 0.03, -0.02), (0.82, 0.6, 0.6, 0.06, -0.06)], seg=16, n=2.2, tip=(0.08, -0.1, 0.9))
    # a brim turned up behind and pulled out to a beak in front
    rings = []
    for j in range(15):
        a = j / 14 * TAU
        c, s = math.cos(a), math.sin(a)
        front = max(0.0, s)
        out_r = 0.2 + 0.2 * front ** 3
        up_z = 0.26 - 0.2 * front ** 1.5
        rings.append([(0.76 * c, 0.78 * s, 0.38), ((0.8 + out_r * 0.6) * c, (0.8 + out_r) * s, 0.36 + up_z), ((0.78 + out_r * 0.6) * c, (0.78 + out_r) * s, 0.44 + up_z), (0.74 * c, 0.76 * s, 0.48)])
    trim.loft(rings)
    feather(plume, [(-0.78, 0.22, 0.5), (-0.88, 0.06, 0.8), (-0.94, -0.24, 1.04), (-0.98, -0.62, 1.12), (-1.02, -1.02, 1.02), (-1.06, -1.4, 0.78), (-1.08, -1.6, 0.56)], 0.24, thick=0.08, up=(-1, 0, 0.5))
    gold = metal("Brooch", GOLD)
    bead(gold, (-0.82, 0.14, 0.5), 0.1)
    tilt([hat, trim, plume, gold], (3, -6, 0), (0, 0, 0.4))
    return out + [hair, hat, trim, plume, gold]


def bard_torso():
    up, _ = body(chest=0.08, belly=0.02)
    orange, purple, gold, cream, cape = fabric("Doublet", ORANGE), fabric("DoubletSlashes", PURPLE), metal("Buttons", GOLD), fabric("Ruff", L_CREAM), fabric("Cape", PURPLE_DARK)
    up.build(orange)
    # slashes fanning from the waist
    for x0, x1 in ((0.2, 0.26), (0.46, 0.6), (0.7, 0.9)):
        for s in (-1, 1):
            up.sheet(purple, [(0.62, [s * (x1 - 0.015), s * (x1 + 0.015)]), (0.1, [s * (x0 * 0.5 + x1 * 0.5 - 0.06), s * (x0 * 0.5 + x1 * 0.5 + 0.06)]), (-0.62, [s * (x0 - 0.02), s * (x0 + 0.02)])], off=0.022, t=0.06)
    up.strap(purple, [(0, 0.8), (0, -0.95)], width=0.16, off=0.03, t=0.07)
    for z in (0.36, 0.0, -0.36, -0.72):
        disc(gold, (0, up.front(0, z) + 0.02, z), 0.07, t=0.07, seg=6, dome=1)
    # a pleated ruff
    ringz = []
    for z, k in ((0.8, 0.86), (0.88, 1.0), (0.97, 0.86)):
        ringz.append([((0.92 * k + (0.04 if j % 2 else -0.04)) * math.cos(a), -0.06 + (0.84 * k + (0.04 if j % 2 else -0.04)) * math.sin(a), z + (0.03 if j % 2 else -0.03)) for j, a in ((j, j / 22 * TAU) for j in range(22))])
    cream.loft(ringz)
    # the half cape: over the left shoulder, falling behind
    def drape(off, n=7):
        rows = []
        for v in range(4):
            t = v / 3
            row = []
            for i in range(n):
                u = i / (n - 1)  # from the middle of the back round to the left shoulder
                x = lerp(0.36 + 0.16 * t, -1.02 - 0.3 * t, u)
                fold = (0.06 if i % 2 else -0.05) * (0.2 + t)
                y = -0.68 - 0.28 * t ** 1.2 + fold - 0.1 * u * min(1, t * 3)
                z = lerp(0.96, -1.2, t) + (0.0 if v < 3 else 0.22 * abs(u - 0.4))
                row.append((x, y - off, z))
            rows.append(row)
        return rows

    sheet(cape, drape(0.05), -0.07)
    tubeshell(cape, [(0.64, 0.5, 0.8), (0.94, 0.47, 0.74), (1.1, 0.3, 0.46)], r=0.24, cx=-0.72)
    # its cord across the chest
    gold.tube([(-0.62, 0.72, 0.78), (-0.2, 0.74, 0.5), (0.3, 0.72, 0.56), (0.66, 0.66, 0.84)], [0.035] * 4, sides=4)
    bead(gold, (-0.6, 0.76, 0.8), 0.11)
    return [orange, purple, gold, cream, cape]


def bard_hips():
    _, low = body(belly=0.02, hips=0.03)
    purple, orange, strap, gold = fabric("Hose", PURPLE), fabric("Peplum", ORANGE), leather("Belt", (92, 58, 38)), metal("Buckle", GOLD)
    low.build(purple)
    # the doublet's skirt under the belt, notched in front and behind
    Shell([(-0.37, 1.1, 0.7, 0.68, 0.0), (0.3, 1.02, 0.575, 0.565, 0.0)], r=0.24).build(orange)
    for x in (-0.6, 0.0, 0.6):
        for back in (False, True):
            low.strap(purple, [(x, 0.08), (x, -0.4)], width=0.13, off=0.1 if not back else 0.11, t=0.12, back=back)
    belt(low, strap, gold, z=0.16, h=0.2, off=0.06)
    strap.box((0.3, 0.18, 0.3), at=(0.6, 0.76, -0.06))
    gold.box((0.1, 0.05, 0.1), at=(0.6, 0.86, -0.06))
    return [purple, orange, strap, gold]


def bard_upper_arm():
    purple, orange, gold = fabric("Sleeve", PURPLE), fabric("Slashes", ORANGE), fabric("GoldTrim", GOLD)
    tubeshell(orange, [(-0.1, 0.6), (0.16, 0.72), (0.48, 0.72), (0.78, 0.42)], r=0.32, cx=0.04)
    for x, y, w in ((0.74, 0.26, 0.14), (0.74, -0.26, 0.14), (0.14, 0.72, 0.15), (0.14, -0.72, 0.15)):
        side = abs(x) > 0.7
        pts = []
        for z, k in ((-0.08, 0.86), (0.16, 1.04), (0.48, 1.04), (0.8, 0.62)):
            px, py = (0.04 + x * k, y * (0.75 + 0.25 * k)) if side else (x * (0.75 + 0.25 * k), y * k)
            pts.append((px, py, z))
        dx, dy = (0.0, w) if side else (w, 0.0)
        kx, ky = (0.84, 1.0) if side else (1.0, 0.84)
        purple.loft([[(px - dx, py - dy, pz), (px + dx, py + dy, pz), (px * kx + dx, py * ky + dy, pz - 0.02), (px * kx - dx, py * ky - dy, pz - 0.02)] for px, py, pz in pts])
    cuff(gold, -0.1, 0.59, h=0.12, bulge=0.04, flare=0.0)
    tubeshell(purple, [(-0.68, 0.605), (-0.06, 0.59)], r=0.14)
    return [purple, orange, gold]


def bard_lower_arm():
    purple, cream, gold = fabric("Sleeve", PURPLE), fabric("Ruffle", L_CREAM), fabric("GoldTrim", GOLD)
    tubeshell(purple, [(-0.36, 0.535), (0.5, 0.53)], r=0.1)
    tubeshell(cream, [(-0.58, 0.64), (-0.3, 0.55)], r=0.18)
    cuff(gold, -0.32, 0.545, h=0.12, bulge=0.04, flare=0.0)
    return [purple, cream, gold]


def bard_thigh(color, dark, off=0.0):
    """(`off` makes one leg a hair thicker than the other, so their colours don't flicker where they meet)"""
    def make():
        hose, slash = fabric("Hose", color), fabric("Breeches", dark)
        legging(hose, r0=0.56 + off, r1=0.56 + off)
        # short puffed breeches
        tubeshell(slash, [(-0.26, 0.59 + off), (-0.14, 0.67 + off), (0.2, 0.66 + off), (0.5, 0.57 + off)], r=0.2)
        for x in (-0.2, 0.2):
            hose.box((0.15, 0.1, 0.3), at=(x, 0.645 + off, 0.0))
        hose.box((0.1, 0.15, 0.3), at=(0.645 + off, 0.0, 0.0))
        return [hose, slash]

    return make


def bard_shin(color, other):
    def make():
        hose, boot, cuff_p = fabric("Hose", color), leather("Boot", (124, 78, 46)), leather("BootCuff", (92, 56, 34))
        tubeshell(hose, [(-0.3, 0.5), (0.0, 0.53), (0.66, 0.53)], r=0.1)
        tubeshell(boot, [(-0.7, 0.55), (-0.1, 0.57)], r=0.16)
        cuff(cuff_p, -0.1, 0.565, h=0.2, bulge=0.03, flare=0.05)
        return [hose, boot, cuff_p]

    return make


def bard_foot():
    main, sole, gold = leather("Boot", (124, 78, 46)), leather("Sole", SOLE), metal("Bell", GOLD)
    shoe(main, sole, toe=0.82, toe_w=0.3, toe_h=0.0)
    lock(main, [(0, 0.7, -0.08), (0, 0.86, -0.06), (0, 0.98, 0.04), (0, 1.0, 0.2)], [0.14, 0.11, 0.07], sides=5)
    bead(gold, (0, 1.0, 0.22), 0.09, seg=6)
    return [main, sole, gold]


# =============================================================================== props
# (round the grip at the origin, in the hand's frame: +Y to the front, +Z up)

P_WOOD = (150, 104, 62)
P_WOOD_DARK = (104, 68, 42)


SHAFT_Y = 0.68  # poles held upright stand just in front of the forearm, or they'd run up inside it


def grip_y(piece, r=0.085, y0=-0.5, y1=0.7, sides=7):
    piece.tube([(0, y0, 0), (0, y1, 0)], [r, r], sides=sides)


def prop_hammer():
    haft, iron, strap, steel = wood("Haft", P_WOOD), metal("Head", IRON), leather("Grip", (84, 54, 36)), metal("Faces", STEEL)
    grip_y(haft, 0.085, -0.55, 1.66)
    haft.ball(0.13, at=(0, -0.56, 0), squash=(1, 0.8, 1), subdiv=1)
    for k in range(4):
        strap.tube([(0, -0.34 + k * 0.17, 0), (0, -0.23 + k * 0.17, 0)], [0.115, 0.105], sides=7)
    iron.loft([rr_x(x, hy, hz, 1.4) for x, hy, hz in ((-0.34, 0.26, 0.26), (-0.22, 0.3, 0.3), (0.22, 0.3, 0.3), (0.3, 0.24, 0.24))])
    iron.loft([rr_x(x, hy, hz, 1.4) for x, hy, hz in ((0.26, 0.24, 0.22), (0.62, 0.22, 0.05))])
    steel.loft([rr_x(x, hy, hy, 1.4) for x, hy in ((-0.5, 0.27), (-0.46, 0.31), (-0.32, 0.31))])
    steel.tube([(0, 1.64, 0), (0, 1.76, 0)], [0.1, 0.1], sides=7)
    return [haft, iron, strap, steel]


def rr_x(x, hy, hz, cy, r=0.08, k=1):
    """A rounded square standing across X."""
    return [(x, cy + a, b) for a, b, _ in rr(0, hy, hz, r=r, k=k)]


def prop_broom():
    haft, straw, band = wood("Handle", P_WOOD), fabric("Bristles", (222, 182, 96)), fabric("Binding", (176, 60, 48))
    y = SHAFT_Y
    haft.tube([(0, y, 1.9), (0, y, -1.2)], [0.075, 0.08], sides=7)
    straw.loft([rr(-1.04, 0.12, 0.12, r=0.08, k=2, cy=y), rr(-1.24, 0.3, 0.2, r=0.14, k=2, cy=y), rr(-1.6, 0.42, 0.24, r=0.16, k=2, cy=y), rr(-2.14, 0.56, 0.28, r=0.12, k=2, cy=y)])
    for j in range(5):
        x = lerp(-0.42, 0.42, j / 4)
        straw.loft([rr(-2.1, 0.09, 0.2, r=0.05, k=1, cx=x, cy=y), rr(-2.24 - 0.05 * (j % 2), 0.07, 0.16, r=0.04, k=1, cx=x * 1.06, cy=y)])
    for z, hw, hd in ((-1.3, 0.34, 0.225), (-1.54, 0.415, 0.25)):
        band.loft([rr(z - 0.05, hw + 0.03, hd + 0.025, r=0.15, k=2, cy=y), rr(z + 0.05, hw + 0.01, hd + 0.02, r=0.15, k=2, cy=y)])
    return [haft, straw, band]


def prop_mug():
    staves, hoop, foam = wood("Mug", (158, 108, 62)), metal("Hoops", BRASS), smooth("Foam", (250, 246, 234))
    cy = 1.02
    cap_dome(staves, [(-0.34, 0.33, 0.33, 0, cy), (-0.2, 0.36, 0.36, 0, cy), (0.42, 0.32, 0.32, 0, cy), (0.46, 0.28, 0.28, 0, cy)], seg=10, n=2)
    for z, r in ((-0.22, 0.385), (0.3, 0.36)):
        cap_dome(hoop, [(z - 0.06, r, r, 0, cy), (z + 0.06, r - 0.01, r - 0.01, 0, cy)], seg=10, n=2)
    h = cy - 0.62
    staves.tube([(0, h + 0.34, 0.3), (0, h + 0.1, 0.3), (0, h, 0.18), (0, h, -0.12), (0, h + 0.1, -0.24), (0, h + 0.32, -0.24)], [0.07, 0.075, 0.08, 0.08, 0.075, 0.07], sides=5)
    for x, y, r in ((0.0, 0.0, 0.2), (0.16, 0.1, 0.15), (-0.15, 0.08, 0.16), (0.04, -0.17, 0.15), (-0.08, 0.18, 0.13)):
        bead(foam, (x, cy + y, 0.48 + r * 0.2), r, seg=7, squash=(1, 1, 0.8))
    foam.tube([(0.2, cy + 0.26, 0.46), (0.22, cy + 0.31, 0.3)], [0.09, 0.08], sides=5, tip=(0.22, cy + 0.32, 0.12))
    return [staves, hoop, foam]


def prop_halberd():
    haft, steel, gold, cloth = wood("Shaft", P_WOOD_DARK), metal("Blade", STEEL), metal("Fittings", G_GOLD), fabric("Ribbon", G_BLUE)
    haft.tube([(0, 0, -2.26), (0, 0, 3.7)], [0.075, 0.07], sides=7)
    gold.tube([(0, 0, -2.3), (0, 0, -2.1)], [0.07, 0.11], sides=7)
    gold.tube([(0, 0, 3.0), (0, 0, 3.1), (0, 0, 3.8), (0, 0, 3.9)], [0.09, 0.125, 0.125, 0.09], sides=7)
    # the spike, the axe blade in front and the fluke behind
    steel.loft([[(0.11, 0, 3.86), (0, 0.11, 3.86), (-0.11, 0, 3.86), (0, -0.11, 3.86)], [(0.05, 0, 4.2), (0, 0.16, 4.2), (-0.05, 0, 4.2), (0, -0.16, 4.2)]], tip=(0, 0, 5.0))
    blade = [(0.06, 3.2), (0.5, 2.94), (0.86, 2.8), (1.0, 3.1), (1.04, 3.45), (1.0, 3.8), (0.86, 4.1), (0.5, 3.86), (0.06, 3.7)]
    edge = 0.02
    mid = 0.07
    left, right = [], []
    for y, z in blade:
        w = lerp(mid, edge, min(1.0, y / 0.86))
        left.append((w, y, z))
        right.append((-w, y, z))
    steel.loft([left, right])
    steel.loft([[(0.06, -0.06, 3.24), (0.06, -0.06, 3.66), (-0.06, -0.06, 3.66), (-0.06, -0.06, 3.24)], [(0.04, -0.4, 3.34), (0.04, -0.4, 3.6), (-0.04, -0.4, 3.6), (-0.04, -0.4, 3.34)]], tip=(0, -0.86, 3.3))
    for s, l in ((-1, 0.9), (1, 0.66)):
        cloth.loft([[(s * 0.05, -0.1, 3.0), (s * 0.05 + 0.04, -0.12, 3.0), (s * 0.05 + 0.04, -0.12, 2.84), (s * 0.05, -0.1, 2.84)], [(s * 0.16, -0.34, 2.8 - l * 0.4), (s * 0.16 + 0.04, -0.36, 2.8 - l * 0.4), (s * 0.16 + 0.04, -0.2, 2.7 - l * 0.4), (s * 0.16, -0.18, 2.7 - l * 0.4)], [(s * 0.1, -0.46, 2.8 - l), (s * 0.1 + 0.04, -0.48, 2.8 - l), (s * 0.1 + 0.04, -0.28, 2.74 - l), (s * 0.1, -0.26, 2.74 - l)]])
    cloth.tube([(0, 0, 2.82), (0, 0, 3.02)], [0.11, 0.11], sides=7)
    for p in (haft, steel, gold, cloth):
        tilt(p, (0, 0, 0), (0, 0, 0), move=(0, SHAFT_Y, 0))
    return [haft, steel, gold, cloth]


def prop_lute():
    """Held by the neck: the fist round the neck at the origin, the body out in front, strings to +X."""
    back, top, dark, gold = wood("Body", (150, 84, 44)), wood("Soundboard", (226, 184, 120)), wood("Neck", (74, 48, 34)), metal("Strings", (232, 214, 160))
    outline = [(0.5, 0.06), (0.74, 0.2), (1.02, 0.44), (1.34, 0.56), (1.66, 0.52), (1.9, 0.34), (2.0, 0.0)]
    full = outline + [(y, -z) for y, z in reversed(outline[:-1])]
    board = [(0.16, y, z) for y, z in full]
    top.loft([[(0.1, y, z) for y, z in full], board])
    cy = 1.36
    back.loft([[(0.13, cy + (y - cy) * k, z * k) for y, z in full] for k in (1.02,)] + [[(x, cy + (y - cy) * k, z * k) for y, z in full] for x, k in ((-0.08, 0.98), (-0.28, 0.76))], tip=(-0.36, cy, 0))
    dark.box((0.16, 1.5, 0.17), at=(0.1, -0.1, 0))
    dark.box((0.14, 0.5, 0.24), at=(-0.02, -0.98, 0), rot=(0, 0, 30))
    disc(dark, (0.15, 1.2, 0), 0.2, t=0.05, seg=10, facing="x")
    dark.box((0.06, 0.08, 0.44), at=(0.17, 1.68, 0))
    for z in (-0.045, 0.0, 0.045):
        gold.box((0.014, 2.36, 0.016), at=(0.205, 0.5, z))
    for z in (-1, 1):
        for y in (-0.92, -1.06):
            gold.tube([(0.02, y, z * 0.1), (0.02, y, z * 0.24)], [0.03, 0.045], sides=5)
    return [back, top, dark, gold]


def prop_basket():
    """Carried by its handle, hanging below the hand, a little outwards so it clears the leg."""
    wicker, dark, fish, belly_p = fabric("Basket", WICKER), fabric("Weave", shade(WICKER, 0.72)), smooth("Fish", (126, 160, 180)), smooth("FishPale", (214, 224, 222))
    wicker.loft([rr(-1.3, 0.36, 0.48, r=0.2, k=2), rr(-1.02, 0.46, 0.6, r=0.24, k=2), rr(-0.78, 0.5, 0.64, r=0.26, k=2)])
    for z, g in ((-1.18, 0.0), (-0.96, 0.07)):
        dark.loft([rr(z - 0.04, 0.43 + g, 0.56 + g, r=0.24, k=2), rr(z + 0.04, 0.445 + g, 0.575 + g, r=0.24, k=2)])
    dark.loft([rr(-0.82, 0.54, 0.68, r=0.28, k=2), rr(-0.72, 0.54, 0.68, r=0.28, k=2)])
    dark.tube([(0, -0.62, -0.78), (0, -0.5, -0.3), (0, -0.2, 0.0), (0, 0.2, 0.0), (0, 0.5, -0.3), (0, 0.62, -0.78)], [0.06, 0.06, 0.075, 0.075, 0.06, 0.06], sides=5)
    for x, y, a, s in ((-0.16, 0.1, 8, 1), (0.2, -0.06, -10, -1), (0.0, 0.24, 24, 1)):
        c, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
        rows = [(-0.6, 0.02, 0.14), (-0.46, 0.04, 0.06), (-0.1, 0.12, 0.15), (0.24, 0.12, 0.14), (0.46, 0.07, 0.08)]
        rings = []
        for u, w, h in rows:
            u *= s
            px, py = x + sn * u, y + c * u
            rings.append([(px + w * c, py - w * sn, -0.64), (px, py, -0.64 + h), (px - w * c, py + w * sn, -0.64), (px, py, -0.64 - h)])
        (fish if s > 0 else belly_p).loft(rings, tip=(x + sn * 0.6 * s, y + c * 0.6 * s, -0.66))
    for p in (wicker, dark, fish, belly_p):
        for v in p.bm.verts:
            v.co.x += 0.3 * min(1.0, max(0.0, -v.co.z / 0.7))
    return [wicker, dark, fish, belly_p]


def prop_book():
    """Open, held by its lower edge, the pages facing up (+Z)."""
    cover, pages, gold, ink = leather("Cover", (120, 46, 46)), fabric("Pages", (244, 234, 206)), metal("Corners", GOLD), fabric("Ink", (96, 78, 66))
    z, y0 = -0.16, 0.44
    for s in (-1, 1):
        cover.loft([[(s * 0.0, y, z - 0.04), (s * 0.0, y, z + 0.02), (s * 0.66, y, z + 0.16), (s * 0.66, y, z + 0.1)] for y in (y0, y0 + 0.96)])
        pages.loft([[(s * 0.0, y, z), (s * 0.0, y, z + 0.1), (s * 0.2, y, z + 0.24), (s * 0.6, y, z + 0.26), (s * 0.6, y, z + 0.16)] for y in (y0 + 0.07, y0 + 0.89)])
        for k in range(4):
            y1 = y0 + 0.24 + k * 0.15
            ink.loft([[(s * 0.24, y, z + 0.22), (s * 0.24, y, z + 0.258), (s * 0.54, y, z + 0.273), (s * 0.54, y, z + 0.23)] for y in (y1, y1 + 0.045)])
        for y in (y0 + 0.04, y0 + 0.92):
            gold.box((0.16, 0.14, 0.12), at=(s * 0.62, y, z + 0.122), rot=(0, -s * 12, 0))
    cover.loft([[(-0.06, y, z - 0.07), (-0.06, y, z + 0.03), (0.06, y, z + 0.03), (0.06, y, z - 0.07)] for y in (y0 - 0.02, y0 + 0.98)])
    ribbon = [(0.06, y0 + 0.9, z + 0.14), (0.08, y0 + 1.02, z + 0.02), (0.1, y0 + 1.02, z - 0.28)]
    gold.loft([[(x - 0.045, y, zz), (x + 0.045, y, zz), (x + 0.045, y - 0.025, zz - 0.025), (x - 0.045, y - 0.025, zz - 0.025)] for x, y, zz in ribbon])
    return [cover, pages, gold, ink]


def prop_gem():
    """A cut gem in tweezers, and a loupe over it on a brass arm."""
    stone, gold, lens, steel = smooth("Gem", (60, 206, 190)), metal("Gold", GOLD), Piece("Lens", "Glass", (206, 232, 240), collide="None", transparency=0.45), metal("Tweezers", STEEL)
    for s in (-1, 1):
        steel.tube([(s * 0.05, -0.2, 0), (s * 0.13, 0.5, 0), (s * 0.24, 0.9, 0), (s * 0.26, 1.16, 0)], [0.07, 0.06, 0.05, 0.035], sides=4)
    gy = 1.2
    stone.loft([[(r * math.cos(a), gy + r * math.sin(a), z) for a in (j / 8 * TAU for j in range(8))] for z, r in ((-0.36, 0.05), (0.02, 0.32), (0.18, 0.21))])
    # the loupe
    gold.tube([(0, 0.2, 0.0), (0, 0.5, 0.16), (0, 0.6, 0.34)], [0.06, 0.05, 0.05], sides=5)
    cy, cz, r = 0.74, 0.62, 0.3
    tiltc, tilts = math.cos(math.radians(35)), math.sin(math.radians(35))
    ring = lambda k, d: [(k * r * math.cos(a), cy + k * r * math.sin(a) * tilts + d * tiltc, cz + k * r * math.sin(a) * tiltc - d * tilts) for a in (j / 12 * TAU for j in range(12))]
    rim = ring(1.0, 0.0)
    gold.tube(rim + rim[:1], [0.06] * 13, sides=5)
    lens.loft([ring(0.96, -0.03), ring(0.96, 0.03)])
    return [stone, gold, lens, steel]


def prop_rolling_pin():
    pin, dark, flour = wood("Pin", (214, 168, 108)), wood("Handles", (164, 72, 52)), fabric("Flour", (250, 246, 238))
    # held by one handle, the roller out in front
    dark.tube([(0, -0.34, 0), (0, -0.26, 0), (0, 0.0, 0), (0, 0.24, 0), (0, 0.36, 0)], [0.07, 0.12, 0.105, 0.12, 0.08], sides=8)
    pin.tube([(0, 0.34, 0), (0, 0.4, 0), (0, 1.66, 0), (0, 1.72, 0)], [0.2, 0.25, 0.25, 0.2], sides=10)
    dark.tube([(0, 1.7, 0), (0, 1.82, 0), (0, 2.04, 0), (0, 2.3, 0), (0, 2.38, 0)], [0.08, 0.12, 0.105, 0.12, 0.07], sides=8)
    flour.tube([(0, 0.8, 0), (0, 0.86, 0), (0, 1.24, 0), (0, 1.3, 0)], [0.24, 0.272, 0.272, 0.24], sides=10)
    return [pin, dark, flour]


def prop_coil():
    """A coil of rope hanging from the fist."""
    rope, band = fabric("Rope", (206, 172, 116)), fabric("Binding", (176, 60, 48))
    for k, (dx, r) in enumerate(((-0.16, 0.5), (0.0, 0.54), (0.16, 0.5))):
        pts = [(dx + 0.03 * math.sin(a * 2 + k), 0.06 + r * 0.82 * math.sin(a), -0.5 + r * math.cos(a) * 1.1) for a in (j / 13 * TAU for j in range(14))]
        rope.tube(pts, [0.095] * 14, sides=5)
    for s in (-1, 1):
        band.tube([(s * 0.29, 0.06, 0.1), (s * 0.02, 0.06, 0.18)], [0.03, 0.03], sides=4)
    band.box((0.6, 0.2, 0.28), at=(0, 0.06, 0.07))
    rope.tube([(0.18, 0.3, -0.06), (0.34, 0.4, -0.5), (0.3, 0.42, -0.95), (0.36, 0.36, -1.3)], [0.085, 0.085, 0.085, 0.075], sides=5)
    band.tube([(0.35, 0.37, -1.24), (0.37, 0.355, -1.38)], [0.11, 0.1], sides=5)
    return [rope, band]


def prop_telescope():
    tube_p, brass, lens, wrap = leather("Tube", (112, 62, 42)), metal("Brass", GOLD), Piece("Lens", "Glass", (170, 214, 232), collide="None"), leather("Grip", (62, 40, 32))
    brass.tube([(0, -0.72, 0), (0, -0.62, 0), (0, -0.3, 0)], [0.17, 0.14, 0.12], sides=9)
    tube_p.tube([(0, -0.32, 0), (0, 0.46, 0)], [0.17, 0.17], sides=9)
    brass.tube([(0, 0.4, 0), (0, 0.46, 0), (0, 0.54, 0)], [0.18, 0.21, 0.19], sides=9)
    tube_p.tube([(0, 0.5, 0), (0, 1.36, 0)], [0.21, 0.23], sides=9)
    brass.tube([(0, 1.3, 0), (0, 1.34, 0), (0, 1.5, 0), (0, 1.54, 0)], [0.23, 0.27, 0.28, 0.25], sides=9)
    brass.tube([(0, -0.34, 0), (0, -0.24, 0)], [0.185, 0.185], sides=9)
    lens.tube([(0, 1.5, 0), (0, 1.56, 0)], [0.22, 0.2], sides=9)
    for y in (0.72, 0.96):
        wrap.tube([(0, y - 0.05, 0), (0, y + 0.05, 0)], [0.245, 0.245], sides=9)
    return [tube_p, brass, lens, wrap]


def prop_fan():
    """Open, fanning out in front of the fist, its faces up and down (so it stands when the arm is raised)."""
    leaf, lace, gold = fabric("Leaf", TEAL), fabric("LeafTrim", (246, 234, 210)), metal("Ribs", GOLD)
    n = 10
    y0 = 0.3

    def rim(r):
        out = []
        for j in range(n + 1):
            a = math.radians(lerp(20, 160, j / n))
            out.append((r * math.cos(a), y0 + r * math.sin(a), 0.03 if j % 2 else -0.03))
        return out

    for piece, r0, r1, t in ((leaf, 0.42, 1.0, 0.045), (lace, 0.97, 1.12, 0.07)):
        rings = []
        for i, o in zip(rim(r0), rim(r1)):
            rings.append([(i[0], i[1], i[2] + t / 2), (o[0], o[1], o[2] + t / 2), (o[0], o[1], o[2] - t / 2), (i[0], i[1], i[2] - t / 2)])
        piece.loft(rings)
    for j in range(0, n + 1, 2):
        a = math.radians(lerp(20, 160, j / n))
        gold.tube([(0, y0 - 0.1, 0), (0.99 * math.cos(a), y0 + 0.99 * math.sin(a), -0.03)], [0.045, 0.04], sides=4)
    gold.tube([(0, -0.2, 0), (0, y0 - 0.05, 0)], [0.07, 0.09], sides=6)
    bead(gold, (0, y0 - 0.08, 0), 0.11)
    lace.tube([(0, -0.2, 0), (0, -0.3, -0.12), (0, -0.3, -0.5)], [0.03, 0.04, 0.1], sides=5)
    return [leaf, lace, gold]


# =============================================================================== registry


def _fit(pieces, bone, kind):
    for p in pieces:
        if kind == "Head":
            # bigger than the part it covers: a cartoon's head
            lift = Matrix.Translation((0, 0, HEAD_PIVOT))
            bmesh.ops.transform(p.bm, matrix=lift @ Matrix.Scale(HEAD_SCALE, 4) @ lift.inverted(), verts=p.bm.verts)
        if kind in ("UpperLeg", "LowerLeg", "Foot"):
            # the two legs stand against each other: press what's on the inside nearly flat, so that
            # their clothes don't fill the same space (layers keep their order), and turn the edge in a
            # touch so the two fronts cross instead of lying on each other
            side = 1 if bone.startswith("Right") else -1
            for v in p.bm.verts:
                x = -v.co.x * side
                if x > 0.42:
                    v.co.y *= 0.97
                if x > 0.36:
                    v.co.x = -side * (0.36 + (x - 0.36) * 2.08 if x < 0.42 else 0.485 + (x - 0.42) * 0.19 if x < 0.5 else 0.5 + (x - 0.5) * 0.48)
        p.bone = bone
        p.ref = REF[kind]
    return cull(pieces, kind)


def _models(name, parts, left=None):
    """An outfit's models; limbs are modelled as the right one, `left` overrides a kind's left one."""
    left = left or {}
    out = {}
    for kind, fn in parts.items():
        if kind in ("Head", "UpperTorso", "LowerTorso"):
            out[f"{name}_{kind}"] = lambda fn=fn, kind=kind: _fit(fn(), kind, kind)
        else:
            lf = left.get(kind, fn)
            out[f"{name}_Right{kind}"] = lambda fn=fn, kind=kind: _fit(fn(), f"Right{kind}", kind)
            out[f"{name}_Left{kind}"] = lambda lf=lf, kind=kind: _fit([p.mirrored() for p in lf()], f"Left{kind}", kind)
    return out


OUTFITS = {
    "NpcMerchant": ({
        "Head": merchant_head, "UpperTorso": merchant_torso, "LowerTorso": merchant_hips,
        "UpperArm": merchant_upper_arm, "LowerArm": bare_arm("NpcMerchant"), "Hand": hand("NpcMerchant"),
        "UpperLeg": merchant_thigh, "LowerLeg": trouser_shin(M_TROUSERS, shade(M_TROUSERS, 0.8)), "Foot": plain_shoe((104, 62, 40)),
    }, {}),
    "NpcSmith": ({
        "Head": smith_head, "UpperTorso": smith_torso, "LowerTorso": smith_hips,
        "UpperArm": smith_upper_arm, "LowerArm": smith_lower_arm, "Hand": smith_glove,
        "UpperLeg": smith_thigh, "LowerLeg": boot_shin(S_BOOT, (84, 62, 50), (74, 64, 62), z_cuff=-0.06), "Foot": smith_foot,
    }, {}),
    "NpcJeweller": ({
        "Head": jeweller_head, "UpperTorso": jeweller_torso, "LowerTorso": jeweller_hips,
        "UpperArm": jeweller_upper_arm, "LowerArm": jeweller_lower_arm, "Hand": lambda: [glove(WHITE)],
        "UpperLeg": jeweller_thigh, "LowerLeg": jeweller_shin, "Foot": jeweller_foot,
    }, {}),
    "NpcGuard": ({
        "Head": guard_head, "UpperTorso": guard_torso, "LowerTorso": guard_hips,
        "UpperArm": guard_upper_arm, "LowerArm": guard_lower_arm, "Hand": lambda: [glove(G_LEATHER, material="Leather")],
        "UpperLeg": guard_thigh, "LowerLeg": boot_shin((92, 60, 40), G_LEATHER, (70, 62, 66), z_cuff=0.12, buckle=BRASS), "Foot": plain_shoe((92, 60, 40), name="Boot"),
    }, {}),
    "NpcSailor": ({
        "Head": sailor_head, "UpperTorso": sailor_torso, "LowerTorso": sailor_hips,
        "UpperArm": sailor_upper_arm, "LowerArm": sailor_lower_arm, "Hand": hand("NpcSailor"),
        "UpperLeg": trouser_thigh(NAVY), "LowerLeg": sailor_shin, "Foot": plain_shoe((52, 40, 36)),
    }, {"LowerArm": sailor_lower_arm_left}),
    "NpcDocker": ({
        "Head": docker_head, "UpperTorso": docker_torso, "LowerTorso": docker_hips,
        "UpperArm": docker_upper_arm, "LowerArm": docker_lower_arm, "Hand": hand("NpcDocker"),
        "UpperLeg": docker_thigh, "LowerLeg": boot_shin((76, 54, 40), (104, 76, 54), D_TROUSERS, z_cuff=-0.1), "Foot": plain_shoe((76, 54, 40), name="Boot"),
    }, {"UpperArm": docker_upper_arm_left, "UpperLeg": trouser_thigh(D_TROUSERS)}),
    "NpcFishwife": ({
        "Head": fishwife_head, "UpperTorso": fishwife_torso, "LowerTorso": fishwife_hips,
        "UpperArm": fishwife_upper_arm, "LowerArm": bare_arm("NpcFishwife"), "Hand": hand("NpcFishwife"),
        "UpperLeg": fishwife_thigh, "LowerLeg": trouser_shin((84, 66, 58), r0=0.54), "Foot": plain_shoe((190, 140, 84), (132, 92, 54), name="Clog", material="Wood", top=0.24, toe_h=0.1, back=-0.6),
    }, {}),
    "NpcFarmer": ({
        "Head": farmer_head, "UpperTorso": farmer_torso, "LowerTorso": farmer_hips,
        "UpperArm": checked_sleeve(), "LowerArm": bare_arm("NpcFarmer"), "Hand": hand("NpcFarmer"),
        "UpperLeg": farmer_thigh(True), "LowerLeg": boot_shin((122, 84, 52), shade(DENIM, 1.25), DENIM, z_cuff=-0.22), "Foot": plain_shoe((122, 84, 52), name="Boot"),
    }, {"UpperLeg": farmer_thigh(False)}),
    "NpcBaker": ({
        "Head": baker_head, "UpperTorso": baker_torso, "LowerTorso": baker_hips,
        "UpperArm": baker_upper_arm, "LowerArm": bare_arm("NpcBaker"), "Hand": hand("NpcBaker"),
        "UpperLeg": baker_thigh, "LowerLeg": trouser_shin(B_CHECK, shade(B_CHECK, 0.8)), "Foot": plain_shoe((62, 54, 54)),
    }, {}),
    "NpcLady": ({
        "Head": lady_head, "UpperTorso": lady_torso, "LowerTorso": lady_hips,
        "UpperArm": lady_upper_arm, "LowerArm": lady_lower_arm, "Hand": hand("NpcLady"),
        "UpperLeg": lady_thigh, "LowerLeg": lady_shin, "Foot": plain_shoe(TEAL_DARK, GOLD, toe_w=0.36, toe_h=0.02),
    }, {}),
    "NpcScholar": ({
        "Head": scholar_head, "UpperTorso": scholar_torso, "LowerTorso": scholar_hips,
        "UpperArm": scholar_upper_arm, "LowerArm": scholar_lower_arm, "Hand": hand("NpcScholar"),
        "UpperLeg": scholar_thigh, "LowerLeg": scholar_shin, "Foot": plain_shoe((104, 66, 44)),
    }, {}),
    "NpcBard": ({
        "Head": bard_head, "UpperTorso": bard_torso, "LowerTorso": bard_hips,
        "UpperArm": bard_upper_arm, "LowerArm": bard_lower_arm, "Hand": hand("NpcBard"),
        "UpperLeg": bard_thigh(ORANGE, PURPLE), "LowerLeg": bard_shin(ORANGE, PURPLE), "Foot": bard_foot,
    }, {"UpperLeg": bard_thigh(PURPLE, ORANGE, 0.014), "LowerLeg": bard_shin(PURPLE, ORANGE)}),
}

# the colours that hide best under each outfit, for the body parts themselves: torso, upper arms, lower
# arms, legs, feet (the head and hands are SKIN, or a glove's colour)
UNDER = {
    "NpcMerchant": (MUSTARD, CREAM, SKIN["NpcMerchant"], M_TROUSERS, (104, 62, 40)),
    "NpcSmith": (S_SHIRT, SKIN["NpcSmith"], SKIN["NpcSmith"], (74, 64, 62), S_BOOT),
    "NpcJeweller": (PLUM, PLUM, PLUM, J_GREY, (46, 34, 42)),
    "NpcGuard": (MAIL, MAIL, shade(G_BLUE, 0.8), (70, 62, 66), (92, 60, 40)),
    "NpcSailor": (S_WHITE, S_WHITE, SKIN["NpcSailor"], NAVY, (52, 40, 36)),
    "NpcDocker": (D_LEATHER, D_SHIRT, SKIN["NpcDocker"], D_TROUSERS, (76, 54, 40)),
    "NpcFishwife": (F_BLOUSE, F_BLOUSE, SKIN["NpcFishwife"], (84, 66, 58), (190, 140, 84)),
    "NpcFarmer": (CHECK, CHECK, SKIN["NpcFarmer"], DENIM, (122, 84, 52)),
    "NpcBaker": (B_WHITE, B_WHITE, SKIN["NpcBaker"], B_CHECK, (62, 54, 54)),
    "NpcLady": (TEAL, TEAL, TEAL, L_CREAM, TEAL_DARK),
    "NpcScholar": (S_GREEN, S_GREEN, S_GREEN, S_GREEN_DARK, (104, 66, 44)),
    "NpcBard": (ORANGE, PURPLE, PURPLE, ORANGE, (124, 78, 46)),
}

PROPS = {
    "NpcPropHammer": prop_hammer,
    "NpcPropBroom": prop_broom,
    "NpcPropMug": prop_mug,
    "NpcPropHalberd": prop_halberd,
    "NpcPropLute": prop_lute,
    "NpcPropBasket": prop_basket,
    "NpcPropBook": prop_book,
    "NpcPropGem": prop_gem,
    "NpcPropRollingPin": prop_rolling_pin,
    "NpcPropCoil": prop_coil,
    "NpcPropTelescope": prop_telescope,
    "NpcPropFan": prop_fan,
}

# a prop that suits each outfit (the previews use this)
HOLDS = {
    "NpcMerchant": "NpcPropMug", "NpcSmith": "NpcPropHammer", "NpcJeweller": "NpcPropGem", "NpcGuard": "NpcPropHalberd", "NpcSailor": "NpcPropTelescope", "NpcDocker": "NpcPropCoil",
    "NpcFishwife": "NpcPropBasket", "NpcFarmer": "NpcPropBroom", "NpcBaker": "NpcPropRollingPin", "NpcLady": "NpcPropFan", "NpcScholar": "NpcPropBook", "NpcBard": "NpcPropLute",
}

MODELS = {}
for _name, (_parts, _left) in OUTFITS.items():
    MODELS.update(_models(_name, _parts, _left))
MODELS.update(PROPS)
