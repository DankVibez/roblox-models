"""Enemies. Each is one model fitted to the enemy's invisible physics part ("Root"), modelled at that
part's size (Config.Enemies) with the origin at its centre: +X right, +Y the front (the way it
faces), +Z up. The game welds the pieces on with Art.attach and squashes them during wind-ups.
"""

import math

from armor import dome, ring
from lowpoly import Piece, rng_for

TAU = math.tau

# the root part sizes from Config.Enemies, Roblox axes (X, Y height, Z depth)
ROOT = {"Slime": (4.0, 3.0, 4.0), "KingSlime": (11.0, 8.0, 11.0)}


def _gumdrop(piece, w, h, rng, drips=8):
    """A slime body: flat wide base, a bulge low down, a soft rounded top."""
    hz = h / 2
    profile = [(-1.0, 0.86), (-0.86, 0.99), (-0.55, 1.0), (-0.1, 0.95), (0.3, 0.83), (0.62, 0.62), (0.85, 0.36)]
    rings = [ring(hz * z, w / 2 * r, w / 2 * r, n=2.0, seg=32) for z, r in profile]
    piece.loft(rings, tip=(0, 0, hz))
    # drips pooling around the base
    for i in range(drips):
        a = i / drips * TAU + rng.uniform(-0.2, 0.2)
        rr = w / 2 * rng.uniform(0.82, 0.92)
        s = w * rng.uniform(0.07, 0.1)
        piece.ball(s, at=(math.cos(a) * rr, math.sin(a) * rr, -hz + s * 0.45), squash=(1.3, 1.3, 0.55), subdiv=1)


def _surface_y(w, h, z, x):
    """How far forward the gumdrop's surface is at height z and across-offset x (for the face)."""
    hz = h / 2
    profile = [(-1.0, 0.86), (-0.86, 0.99), (-0.55, 1.0), (-0.1, 0.95), (0.3, 0.83), (0.62, 0.62), (0.85, 0.36), (1.0, 0.0)]
    t = z / hz
    for (z0, r0), (z1, r1) in zip(profile, profile[1:]):
        if z0 <= t <= z1:
            r = (r0 + (r1 - r0) * (t - z0) / (z1 - z0)) * w / 2
            return math.sqrt(max(0.0, r * r - x * x))
    return 0.0


def _slime(kind, gel_rgb, core_rgb, bubble_rgb, w, h, boss=False):
    rng = rng_for(kind)
    gel = Piece("Gel", "SmoothPlastic", gel_rgb, collide="None", transparency=0.22)
    core = Piece("Core", "SmoothPlastic", core_rgb, collide="None")
    bubbles = Piece("Bubbles", "SmoothPlastic", bubble_rgb, collide="None")
    face = Piece("Face", "SmoothPlastic", (22, 22, 30), collide="None")
    shine = Piece("Shine", "SmoothPlastic", (250, 252, 255), collide="None")
    blush = Piece("Blush", "SmoothPlastic", (255, 150, 172), collide="None")
    _gumdrop(gel, w, h, rng, drips=8 if not boss else 12)
    gel.organic(subdiv=1, strength=w * 0.022, scale=w * 0.35, decimate=0.45)
    # a darker core floating inside, with bubbles drifting up
    core.ball(w * 0.28, at=(0, -w * 0.02, -h * 0.12), squash=(1, 1, 0.85), subdiv=2)
    core.organic(subdiv=0, strength=w * 0.03, scale=w * 0.3, decimate=1.0)
    for i in range(6 if not boss else 10):
        a = rng.uniform(0, TAU)
        d = rng.uniform(0.1, 0.32) * w
        bubbles.ball(w * rng.uniform(0.025, 0.045), at=(math.cos(a) * d, math.sin(a) * d, rng.uniform(-0.2, 0.55) * h / 2), subdiv=1)
    # face
    ez = h * 0.13
    ex = w * 0.16
    for side in (-1, 1):
        x = side * ex
        y = _surface_y(w, h, ez, x)
        face.ball(w * 0.085, at=(x, y - w * 0.01, ez), squash=(0.9, 0.45, 1.3), subdiv=2)
        shine.ball(w * 0.024, at=(x - side * w * 0.025 - w * 0.01, y + w * 0.022, ez + w * 0.04), subdiv=1)
        by = _surface_y(w, h, h * -0.02, side * w * 0.29)
        blush.ball(w * 0.05, at=(side * w * 0.29, by + w * 0.002, -h * 0.02), squash=(1.2, 0.3, 0.7), subdiv=1)
        if boss:
            # angry brows sloping down to the middle
            bz = ez + h * 0.13
            b0 = (side * w * 0.26, _surface_y(w, h, bz + h * 0.04, side * w * 0.26) + w * 0.01, bz + h * 0.04)
            b1 = (side * w * 0.07, _surface_y(w, h, bz - h * 0.03, side * w * 0.07) + w * 0.01, bz - h * 0.03)
            face.tube([b0, b1], [w * 0.022, w * 0.026], sides=6)
    mz = -h * 0.05
    if boss:
        # a wide frown with two little fangs
        pts = [(x, _surface_y(w, h, mz + (abs(x) / w) * h * -0.25, x) + w * 0.004, mz - (abs(x) / w) * h * 0.25 + h * 0.03) for x in (-w * 0.12, -w * 0.06, 0, w * 0.06, w * 0.12)]
        pts = [(x, y, mz + h * 0.03 - (0.12 * w - abs(x)) / w * h * 0.25 * -1 - h * 0.05) for x, y, _ in pts]
        face.tube(pts, [w * 0.012] * 5, sides=6)
        for side in (-1, 1):
            x = side * w * 0.035
            y = _surface_y(w, h, mz, x) + w * 0.006
            shine.loft([[(x - w * 0.02, y, mz), (x + w * 0.02, y, mz), (x, y + w * 0.01, mz)]], tip=(x, y + w * 0.004, mz - h * 0.075))
    else:
        pts = [(x, _surface_y(w, h, mz - (0.08 * w - abs(x)) / w * h * 0.35, x) + w * 0.003, mz - (0.08 * w - abs(x)) / w * h * 0.35) for x in (-w * 0.08, -w * 0.04, 0, w * 0.04, w * 0.08)]
        face.tube(pts, [w * 0.011] * 5, sides=6)
    # a big glossy highlight on the upper left of the gel
    sx, sz = -w * 0.2, h * 0.32
    shine.ball(w * 0.08, at=(sx, _surface_y(w, h, sz, sx) - w * 0.012, sz), squash=(1.2, 0.35, 0.75), subdiv=2)
    shine.ball(w * 0.03, at=(sx + w * 0.1, _surface_y(w, h, sz + h * 0.06, sx + w * 0.1) - w * 0.005, sz + h * 0.06), squash=(1, 0.4, 1), subdiv=1)
    return [gel, core, bubbles, face, shine, blush]


def slime():
    return _slime("Slime", (96, 214, 92), (44, 140, 58), (190, 250, 170), 4.0, 3.0)


def king_slime():
    w, h = 11.0, 8.0
    pieces = _slime("KingSlime", (110, 124, 255), (52, 62, 190), (190, 200, 255), w, h, boss=True)
    gold = Piece("Crown", "Foil", (255, 196, 52), collide="None")
    gems = Piece("Gems", "SmoothPlastic", (220, 40, 70), collide="None")
    gems_blue = Piece("GemsBlue", "SmoothPlastic", (60, 200, 255), collide="None")
    # the crown sits on the top of the head: a tall band, a rim, six points with balls, and gems
    top = h / 2 * 0.86
    cr = w * 0.2
    gold.loft([ring(top - 0.2, cr * 1.0, cr * 1.0, n=2.0, seg=24), ring(top + 1.35, cr * 1.1, cr * 1.1, n=2.0, seg=24)])
    gold.loft([ring(top + 1.1, cr * 1.17, cr * 1.17, n=2.0, seg=24), ring(top + 1.45, cr * 1.19, cr * 1.19, n=2.0, seg=24)])
    gold.loft([ring(top - 0.25, cr * 1.07, cr * 1.07, n=2.0, seg=24), ring(top + 0.05, cr * 1.09, cr * 1.09, n=2.0, seg=24)])
    points = 6
    for i in range(points):
        a = i / points * TAU + TAU / 12
        c, s_ = math.cos(a), math.sin(a)
        x, y = c * cr * 1.12, s_ * cr * 1.12
        side = (-s_, c)
        half = 0.62
        gold.loft([[(x + side[0] * half, y + side[1] * half, top + 1.35),
                    (x - side[0] * half, y - side[1] * half, top + 1.35),
                    (x - c * 0.3, y - s_ * 0.3, top + 1.35)]],
                  tip=(x * 0.96, y * 0.96, top + 3.2))
        gold.ball(0.28, at=(x * 0.96, y * 0.96, top + 3.3), subdiv=1)
        g = gems if i % 2 == 0 else gems_blue
        ga = a + TAU / 12
        g.ball(0.36, at=(math.cos(ga) * cr * 1.13, math.sin(ga) * cr * 1.13, top + 0.6), squash=(1, 0.55, 1.15), subdiv=1)
    # red velvet inside the crown
    velvet = Piece("Velvet", "Fabric", (150, 24, 44), collide="None")
    dome(velvet, 0, 0, top + 1.2, cr * 1.04, cr * 1.04, 1.1, rings=5, seg=20, n=2.0)
    velvet.ball(0.3, at=(0, 0, top + 2.35), subdiv=1)
    pieces.append(velvet)
    for p in (gold,):
        p.bevel(width=0.03, angle=35)
    return pieces + [gold, gems, gems_blue]


def _fit(pieces, kind):
    for p in pieces:
        p.bone = "Root"
        p.ref = ROOT[kind]
    return pieces


MODELS = {
    "Slime_Body": lambda: _fit(slime(), "Slime"),
    "KingSlime_Body": lambda: _fit(king_slime(), "KingSlime"),
}
