"""Mushroom Hollow's enemies, its boss and the boss's trophy hat.

Each enemy is one model fitted to its invisible physics part ("Root") and modelled at that part's
size with the origin at its centre: +X right, +Y the front, +Z up, feet on the bottom face. Every
moving part is one rigid piece named for what it is (LegL, LegR, ArmL, ArmR, Cap, Jaw, TailA, TailB);
pieces named after it (ArmR_Cane, Cap_Spots) move with it. PIVOTS has each moving part's joint, in
Roblox axes (x right, y up, z back) from the box's centre. The wind-up tints the piece named Gel.
"""

import math

import bmesh
from mathutils import Matrix, Vector

from armor import _fit as _fit_armor
from dungeon_hollow import (
    AMBER,
    CREAM,
    TEAL,
    VIOLET,
    cap,
    cap_spot,
    facing,
    frame,
    gills,
    leaf,
    lerp,
    revolve,
    root,
    spline,
    spots,
    sup,
    wart,
)
from lowpoly import Piece, rng_for

TAU = math.tau

# the root part sizes, Roblox axes (X, Y height, Z depth)
ROOT = {
    "Sporeling": (3.2, 4.2, 3.2),
    "Puffcap": (4.4, 4.6, 4.4),
    "Mendcap": (3.2, 4.6, 3.2),
    "Gloomcap": (3.6, 4.4, 3.6),
    "GoldenTruffle": (3.0, 2.6, 3.0),
    "DonPortobello": (10.0, 12.0, 10.0),
}

# each moving part's joint, Roblox axes (x right, y up, z back) from the box's centre
PIVOTS = {
    "Sporeling": {"LegL": (-0.45, -1.3, 0.0), "LegR": (0.45, -1.3, 0.0), "ArmL": (-0.86, -0.1, -0.1), "ArmR": (0.86, -0.1, -0.1), "Cap": (0.0, 0.75, 0.0)},
    "Puffcap": {"LegL": (-0.7, -1.55, -0.1), "LegR": (0.7, -1.55, -0.1), "ArmL": (-1.78, -0.1, -0.45), "ArmR": (1.78, -0.1, -0.45), "Cap": (0.0, 1.45, 0.0)},
    "Mendcap": {"LegL": (-0.42, -1.6, 0.0), "LegR": (0.42, -1.6, 0.0), "ArmL": (-0.8, 0.0, -0.1), "ArmR": (0.8, 0.0, -0.1), "Cap": (0.0, 0.85, 0.0)},
    "Gloomcap": {"ArmL": (-0.7, -0.08, -0.16), "ArmR": (0.7, -0.08, -0.16), "Cap": (0.0, 0.35, 0.1), "TailA": (-0.35, -1.0, 0.5), "TailB": (0.4, -1.0, 0.45)},
    "GoldenTruffle": {"LegL": (-0.5, -0.75, 0.0), "LegR": (0.5, -0.75, 0.0), "ArmL": (-1.1, -0.1, -0.3), "ArmR": (1.1, -0.1, -0.3), "Cap": (0.0, 0.9, 0.0)},
    "DonPortobello": {"LegL": (-1.45, -3.5, 0.0), "LegR": (1.45, -3.5, 0.0), "ArmL": (-2.6, 0.2, -1.15), "ArmR": (2.6, 0.2, -1.15), "Cap": (0.0, 3.6, 0.0), "Jaw": (0.0, 1.75, -1.6)},
}

DARK = (26, 20, 28)
WHITE = (252, 250, 244)


def _fit(pieces, kind):
    for p in pieces:
        p.bone = "Root"
        p.ref = ROOT[kind]
    return pieces


# ------------------------------------------------------------------------------- shared bits


def at_z(profile, z):
    """A profile's radius at height z."""
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if min(z0, z1) <= z <= max(z0, z1) and z0 != z1:
            return lerp(r0, r1, (z - z0) / (z1 - z0))
    return 0.0


def front(profile, x, z, out=0.0, deep=1.0):
    """The point on a round body's front at (x, z), pushed `out`; `deep` is its depth over its width."""
    r = at_z(profile, z)
    return Vector((x, math.sqrt(max(0.0, r * r - x * x)) * deep + out, z))


def normal(profile, x, z, deep=1.0):
    p, q = front(profile, x, z - 0.06, 0, deep), front(profile, x, z + 0.06, 0, deep)
    up = (q - p).normalized()
    r = max(at_z(profile, z), 1e-3)
    flat = Vector((x / r, math.sqrt(max(0.0, 1 - (x / r) ** 2)) / deep, 0)).normalized()
    return (flat - up * flat.dot(up)).normalized()


def body(piece, profile, seg=20, wave=None, deep=1.0, tip=None, at=(0, 0, 0)):
    revolve(piece, Matrix.Translation(at), profile, seg=seg, wave=wave, tip=tip, sq=(1.0, deep))


def oval(piece, p, n, w, h, d, seg=10, roll=0.0):
    """A domed oval (an eye, a cheek) lying on a surface at p, its normal n."""
    m = facing(p, n) @ Matrix.Rotation(math.radians(roll), 4, "Y")
    rings = []
    for k, y in ((1.0, -d * 0.6), (0.94, d * 0.3), (0.62, d * 0.82)):
        rings.append([tuple(m @ Vector((math.cos(a) * w * k, y, math.sin(a) * h * k))) for a in [i / seg * TAU for i in range(seg)]])
    piece.loft(rings, tip=tuple(m @ Vector((0, d, 0))))


def brow(piece, pts, radii, sides=5):
    piece.tube(pts, radii, sides=sides)


def curve_on(profile, pts, out, deep=1.0):
    return [tuple(front(profile, x, z, out, deep)) for x, z in pts]


def limb(piece, pts, radii, sides=8, steps=None, ball=None, seg_ball=8):
    """A rounded limb along a smooth path; `ball` ends it with a blob of that radius."""
    n = steps or len(pts) * 2
    line = spline(pts, n)
    rr = []
    for i in range(n + 1):
        u = i / n * (len(radii) - 1)
        k = min(int(u), len(radii) - 2)
        rr.append(lerp(radii[k], radii[k + 1], u - k))
    piece.tube(line, rr, sides=sides)
    if ball:
        d = Vector(line[-1]) - Vector(line[-2])
        blob(piece, frame(Vector(line[-1]), d), ball, seg=seg_ball)


def blob(piece, m, r, seg=8, squash=1.0):
    """A soft ball on frame m."""
    revolve(piece, m, [(r * 0.5, -r * 0.82 * squash), (r * 0.92, -r * 0.4 * squash), (r, 0.05 * r), (r * 0.82, r * 0.55 * squash), (r * 0.42, r * 0.9 * squash)], seg=seg, tip=(0, 0, r * squash))


def foot(piece, at, w, l, h, toe=0.0, seg=10):
    """A rounded shoe with its sole flat on z = at.z, pointing +Y."""
    x, y, z = at
    rings = []
    for k, zz, push in ((0.9, 0.0, 0.0), (1.0, 0.22, 0.0), (0.98, 0.5, 0.0), (0.72, 0.85, -0.06)):
        rings.append([(x + math.cos(a) * w * k, y + math.sin(a) * l * k * (1.15 if math.sin(a) > 0 else 0.85) + push * l + toe * max(0, math.sin(a)) * k, z + zz * h) for a in [i / seg * TAU for i in range(seg)]])
    piece.loft(rings, tip=(x, y - 0.1 * l, z + h))


def star(piece, at, s, thin=0.22):
    """A four-pointed sparkle facing +Y."""
    x, y, z = at
    pts = []
    for k in range(8):
        a = k / 8 * TAU
        r = s if k % 2 == 0 else s * thin
        pts.append((x + math.sin(a) * r, y, z + math.cos(a) * r))
    b, t = (x, y - s * 0.16, z), (x, y + s * 0.16, z)
    vs = [piece.bm.verts.new(p) for p in pts]
    vb, vt = piece.bm.verts.new(b), piece.bm.verts.new(t)
    for i in range(8):
        j = (i + 1) % 8
        piece.bm.faces.new((vs[i], vs[j], vt))
        piece.bm.faces.new((vs[j], vs[i], vb))


# ------------------------------------------------------------------------------- Sporeling


def sporeling():
    """A cute, grumpy walking toadstool."""
    rng = rng_for("Sporeling")
    gel = Piece("Gel", "SmoothPlastic", (236, 218, 188), collide="None")
    top = Piece("Cap", "SmoothPlastic", (206, 62, 52), collide="None")
    spot = Piece("Cap_Spots", "SmoothPlastic", CREAM, collide="None")
    leg = {s: Piece(f"Leg{s}", "SmoothPlastic", (196, 160, 122), collide="None") for s in "LR"}
    arm = {s: Piece(f"Arm{s}", "SmoothPlastic", (236, 218, 188), collide="None") for s in "LR"}
    face = Piece("Face", "SmoothPlastic", DARK, collide="None")
    shine = Piece("Shine", "SmoothPlastic", WHITE, collide="None")
    blush = Piece("Blush", "SmoothPlastic", (238, 140, 120), collide="None")
    prof = [(0.5, -1.62), (0.86, -1.5), (1.02, -1.15), (1.03, -0.7), (0.96, -0.2), (0.86, 0.25), (0.78, 0.7), (0.7, 1.0)]
    body(gel, prof, seg=20, wave=(4, 0.025, 0, 0.8))
    # a torn ring round its neck, like a ruff
    revolve(gel, frame((0, 0, 0.42), (0, 0.04, 1)), [(0.75, 0.12), (1.05, -0.06), (1.18, -0.2), (1.2, -0.12), (1.06, 0.1), (0.78, 0.26)], seg=20, wave=(7, 0.07, 0.07, 0))
    # the cap: plump, lopsided, rolled under at the rim
    m = frame((0.0, -0.04, 0.82), (-0.07, -0.06, 1))
    r, h = 1.7, 1.28
    cap(top, m, r, h, "dome", seg=22, wave=(3, 0.06, 0.08, 1.0))
    gills(spot, m, r, h, "dome", n=20, inner=0.36, deep=0.1)
    spots(spot, m, r, h, "dome", rng, ((0.2, 8, 0.8), (0.48, 5, 1.2), (0.82, 2, 1.0)), 0.25, seg=7)
    # face
    ez = -0.28
    for s in (-1, 1):
        p, n = front(prof, s * 0.37, ez, 0.0), normal(prof, s * 0.37, ez)
        oval(face, p, n, 0.17, 0.235, 0.11, seg=12)
        q = p + n * 0.1 + Vector((-0.045, 0.0, 0.085))
        oval(shine, q, n, 0.055, 0.065, 0.04, seg=7)
        oval(shine, p + n * 0.1 + Vector((0.06, 0, -0.08)), n, 0.028, 0.032, 0.03, seg=6)
        oval(blush, front(prof, s * 0.66, -0.56, -0.005), normal(prof, s * 0.66, -0.56), 0.13, 0.085, 0.05, seg=8)
        # brows, furious
        brow(face, curve_on(prof, [(s * 0.64, 0.12), (s * 0.4, 0.05), (s * 0.14, -0.12)], 0.05), [0.05, 0.085, 0.07])
    mouth = [(-0.2, -0.74), (-0.1, -0.66), (0.0, -0.64), (0.1, -0.66), (0.2, -0.75)]
    face.tube(curve_on(prof, mouth, 0.015), [0.03, 0.042, 0.045, 0.042, 0.03], sides=6)
    t = front(prof, 0.08, -0.69, 0.03)
    shine.loft([[tuple(t + Vector(v)) for v in ((-0.055, -0.03, 0.02), (0.055, -0.03, 0.02), (0.05, 0.04, 0.02), (-0.05, 0.04, 0.02))]], tip=tuple(t + Vector((0, 0.02, -0.11))))
    for s, k in ((-1, "L"), (1, "R")):
        # stubby arms, fists on their way up
        a = arm[k]
        limb(a, [(s * 0.72, 0.1, -0.02), (s * 1.08, 0.2, -0.3), (s * 1.32, 0.42, -0.52)], [0.24, 0.21, 0.19], sides=9, steps=5)
        f = frame((s * 1.36, 0.5, -0.56), (s * 0.3, 0.6, -0.35))
        blob(a, f, 0.29, seg=10)
        blob(a, frame((s * 1.16, 0.66, -0.42), (-s * 0.3, 0.5, 0.6)), 0.12, seg=7)
        # legs and big soft feet
        g = leg[k]
        limb(g, [(s * 0.42, 0, -1.2), (s * 0.46, 0.02, -1.55), (s * 0.5, 0.06, -1.85)], [0.34, 0.32, 0.36], sides=10, steps=4)
        foot(g, (s * 0.52, 0.14, -2.1), 0.42, 0.56, 0.46, seg=12)
    return [gel, top, spot, arm["L"], arm["R"], leg["L"], leg["R"], face, shine, blush]


# ------------------------------------------------------------------------------- Puffcap


def puffcap():
    """A bloated earthstar, holding its breath: cheeks full of spores, vents glowing."""
    rng = rng_for("Puffcap")
    gel = Piece("Gel", "SmoothPlastic", (222, 198, 158), collide="None")
    petals = Piece("Petals", "SmoothPlastic", (150, 98, 72), collide="None")
    rims = Piece("Rims", "SmoothPlastic", (168, 112, 80), collide="None")
    glow = Piece("Glow", "Neon", AMBER, collide="None")
    nozzle = Piece("Cap", "SmoothPlastic", (150, 98, 72), collide="None")
    nozzle_glow = Piece("Cap_Glow", "Neon", AMBER, collide="None")
    leg = {s: Piece(f"Leg{s}", "SmoothPlastic", (168, 112, 80), collide="None") for s in "LR"}
    arm = {s: Piece(f"Arm{s}", "SmoothPlastic", (222, 198, 158), collide="None") for s in "LR"}
    face = Piece("Face", "SmoothPlastic", DARK, collide="None")
    eyes = Piece("Eyes", "SmoothPlastic", (238, 246, 252), collide="None")
    prof = [(0.7, -1.72), (1.35, -1.5), (1.82, -1.0), (2.02, -0.35), (1.98, 0.3), (1.72, 0.92), (1.22, 1.4), (0.7, 1.62)]
    body(gel, prof, seg=20, wave=(5, 0.05, 0.0, 0.4), tip=(0, 0, 1.7))
    # an earthstar's split skin, curling out beneath it
    n = 8
    for i in range(n):
        a = (i + 0.5) / n * TAU + rng.uniform(-0.06, 0.06)
        o = Vector((math.cos(a), math.sin(a), 0))
        t = Vector((-o.y, o.x, 0))
        k = rng.uniform(0.92, 1.06)
        rows = [(1.05, -1.5, 0.62, 0.14), (1.55, -1.48, 0.6, 0.16), (1.95 * k, -1.2, 0.46, 0.14), (2.18 * k, -1.3, 0.3, 0.1)]
        rings = []
        for rr, z, w, th in rows:
            c = o * rr + Vector((0, 0, z))
            rings.append([tuple(c - t * w), tuple(c + t * w), tuple(c + t * w * 0.6 + Vector((0, 0, th))), tuple(c - t * w * 0.6 + Vector((0, 0, th)))])
        petals.loft(rings, tip=tuple(o * 2.3 * k + Vector((0, 0, -1.62))))
    # vent pores: raised craters with a glow inside
    for deg, z, s in ((28, 0.72, 1.0), (152, 0.82, 0.85), (330, 0.2, 0.9), (205, 0.15, 1.05), (250, 0.95, 0.9), (290, 0.75, 0.8), (265, -0.55, 1.1), (232, -0.4, 0.7), (310, -0.6, 0.75), (60, 1.28, 0.6), (115, 1.3, 0.55)):
        a = math.radians(deg)
        rr = at_z(prof, z)
        dz = (at_z(prof, z + 0.08) - at_z(prof, z - 0.08)) / 0.16
        nrm = Vector((math.cos(a), math.sin(a), -dz)).normalized()
        f = frame(Vector((math.cos(a) * rr, math.sin(a) * rr, z)), nrm)
        q = 0.27 * s
        revolve(rims, f, [(q * 1.34, -0.14), (q * 0.98, 0.15 * s), (q * 0.7, 0.13 * s), (q * 0.6, -0.02)], seg=8)
        revolve(glow, f, [(q * 0.62, -0.06), (q * 0.6, 0.05 * s)], seg=7, tip=(0, 0, 0.1 * s))
    # the blow-hole on top: a puckered nozzle that bobs
    m = frame((0.0, 0, 1.4), (0.06, -0.04, 1))
    revolve(nozzle, m, [(0.86, -0.1), (0.92, 0.12), (0.66, 0.32), (0.5, 0.62), (0.6, 0.86), (0.36, 0.84), (0.32, 0.5)], seg=14, flute=0.06)
    revolve(nozzle_glow, m, [(0.34, 0.5), (0.36, 0.72)], seg=10, tip=(0, 0, 0.78))
    for x, y, z, s in ((0.1, 0.05, 1.08, 0.07), (-0.14, 0.06, 1.2, 0.05), (0.02, -0.12, 1.32, 0.045)):
        p = m @ Vector((x, y, z))
        revolve(nozzle_glow, frame(p), [(s * 0.3, -s), (s, 0)], seg=5, tip=(0, 0, s))
    # face: cheeks packed with spores, eyes wide, brows up, lips pressed shut
    ez = 0.22
    for s in (-1, 1):
        c = front(prof, s * 0.98, -0.42, -0.18)
        blob(gel, frame(c, normal(prof, s * 0.98, -0.42)), 0.62, seg=10, squash=0.95)
        for k in range(5):
            a = k / 5 * TAU + 0.4
            nrm = (Vector((s * 0.55, 1, 0)).normalized() * 1.0 + Vector((math.cos(a) * 0.5, 0, math.sin(a) * 0.5))).normalized()
            wart(rims, frame(c + nrm * 0.585, nrm), 0.075, 0.05, seg=5)
        p, nn = front(prof, s * 0.44, ez, -0.02), normal(prof, s * 0.44, ez)
        oval(eyes, p, nn, 0.33, 0.38, 0.2, seg=12)
        q = p + nn * 0.185 + Vector((0.05, 0, -0.02))
        oval(face, q, nn, 0.1, 0.12, 0.05, seg=9)
        oval(eyes, q + nn * 0.04 + Vector((-0.03, 0.0, 0.045)), nn, 0.032, 0.036, 0.03, seg=6)
        brow(face, curve_on(prof, [(s * 0.78, 0.62), (s * 0.52, 0.8), (s * 0.24, 0.86)], 0.06), [0.04, 0.075, 0.05])
    lips = [(math.cos(a) * 0.17, -0.42 + math.sin(a) * 0.12) for a in [k / 9 * TAU for k in range(9)]]
    pts = [tuple(front(prof, x, z, 0.05)) for x, z in lips]
    rims.tube(pts + [pts[0]], [0.065] * 10, sides=4)
    oval(face, front(prof, 0, -0.42, 0.0), (0, 1, 0), 0.13, 0.085, 0.05, seg=8)
    # a bead of sweat
    p = front(prof, 1.0, 0.72, 0.06)
    revolve(eyes, frame(p, (0.25, 0.35, 1)), [(0.03, -0.17), (0.12, -0.1), (0.13, 0.0), (0.07, 0.14)], seg=7, tip=(0, 0, 0.28))
    for s, k in ((-1, "L"), (1, "R")):
        limb(arm[k], [(s * 1.7, 0.4, -0.05), (s * 2.0, 0.62, -0.3), (s * 2.05, 0.95, -0.2)], [0.24, 0.2, 0.18], sides=8, steps=5)
        blob(arm[k], frame((s * 2.02, 1.06, -0.14), (-s * 0.2, 0.7, 0.4)), 0.27, seg=9)
        blob(arm[k], frame((s * 1.84, 1.16, 0.02), (-s * 0.5, 0.4, 0.7)), 0.11, seg=6)
        limb(leg[k], [(s * 0.66, 0.1, -1.4), (s * 0.72, 0.12, -1.9), (s * 0.74, 0.14, -2.1)], [0.36, 0.33, 0.36], sides=9, steps=3)
        foot(leg[k], (s * 0.76, 0.26, -2.3), 0.38, 0.54, 0.4, seg=11)
    return [gel, petals, rims, glow, nozzle, nozzle_glow, arm["L"], arm["R"], leg["L"], leg["R"], face, eyes]


# ------------------------------------------------------------------------------- Mendcap


def mendcap():
    """A kindly nurse: a lit teal cap with a leaf-heart, an apron, a satchel and a ladle of broth."""
    rng = rng_for("Mendcap")
    gel = Piece("Gel", "SmoothPlastic", (226, 194, 156), collide="None")
    top = Piece("Cap", "SmoothPlastic", (52, 150, 142), collide="None")
    glow = Piece("Cap_Glow", "Neon", TEAL, collide="None")
    apron = Piece("Apron", "Fabric", (250, 246, 236), collide="None")
    bag = Piece("Satchel", "Fabric", (150, 102, 66), collide="None")
    arm = {s: Piece(f"Arm{s}", "SmoothPlastic", (226, 194, 156), collide="None") for s in "LR"}
    ladle = Piece("ArmR_Ladle", "Metal", (190, 152, 104), collide="None")
    leg = {s: Piece(f"Leg{s}", "SmoothPlastic", (118, 84, 66), collide="None") for s in "LR"}
    face = Piece("Face", "SmoothPlastic", (58, 40, 44), collide="None")
    blush = Piece("Blush", "SmoothPlastic", (246, 152, 146), collide="None")
    prof = [(0.55, -1.86), (0.9, -1.74), (1.0, -1.35), (0.96, -0.8), (0.84, -0.2), (0.76, 0.3), (0.7, 0.8), (0.64, 1.15)]
    body(gel, prof, seg=20)
    # the cap: a soft bell with a frilled, glowing rim
    m = frame((0.0, -0.03, 0.98), (0.05, -0.05, 1))
    r, h = 1.62, 1.42
    cap(top, m, r, h, "dome", seg=20, wave=(6, 0.05, 0.06, 0))
    gills(glow, m, r, h, "dome", n=11, inner=0.36, deep=0.1)
    for t, c, k, off in ((0.14, 8, 0.85, 22), (0.62, 5, 0.9, 126)):
        for i in range(c):
            ang = off + i * 360 / c
            if abs((ang - 90 + 180) % 360 - 180) < 34:
                continue
            wart(glow, cap_spot(m, r, h, "dome", t, ang) @ Matrix.Translation((0, 0, -0.03)), 0.17 * k, 0.11, seg=6)
    # the leaf-heart on the front of the cap: two leaves meeting at their tips
    f = cap_spot(m, r, h, "dome", 0.36, 90)
    o = f.to_3x3() @ Vector((0, 0, 1))
    f = facing(f @ Vector((0, 0, -0.02)), o) @ Matrix.Translation((0, 0, -0.42))
    for s in (-1, 1):  # each leaf turned out about the tip where they meet
        g = f @ Matrix.Rotation(math.radians(s * 31), 4, "Y")
        pts = [(0.0, 0.0), (0.16, 0.24), (0.27, 0.5), (0.24, 0.74), (0.1, 0.88), (-0.1, 0.88), (-0.24, 0.74), (-0.27, 0.5), (-0.16, 0.24)]
        rows = []
        for y, q in ((-0.3, 1.0), (0.06, 1.0), (0.11, 0.74)):
            rows.append([tuple(g @ Vector((x * q, y + (0.016 if s > 0 else 0.0), 0.5 + (z - 0.5) * q))) for x, z in pts])
        glow.loft(rows, tip=tuple(g @ Vector((0, 0.15, 0.5))))

    # face: smiling eyes, rosy cheeks
    ez = 0.24
    for s in (-1, 1):
        face.tube(curve_on(prof, [(s * 0.33 + x, ez + z) for x, z in ((-0.18, -0.07), (-0.11, 0.06), (0.0, 0.11), (0.11, 0.06), (0.18, -0.07))], 0.02), [0.03, 0.05, 0.056, 0.05, 0.03], sides=6)
        for k in (0, 1):  # lashes
            x = s * (0.45 + 0.07 * k)
            face.tube(curve_on(prof, [(x, ez + 0.0 - 0.02 * k), (x + s * 0.08, ez + 0.06 - 0.03 * k)], 0.025), [0.024, 0.012], sides=4)
        oval(blush, front(prof, s * 0.5, ez - 0.22, -0.005), normal(prof, s * 0.5, ez - 0.22), 0.15, 0.1, 0.05, seg=9)
        brow(face, curve_on(prof, [(s * 0.46, ez + 0.3), (s * 0.34, ez + 0.36), (s * 0.2, ez + 0.36)], 0.02), [0.018, 0.034, 0.022])
    face.tube(curve_on(prof, [(-0.16, ez - 0.2), (-0.08, ez - 0.28), (0.0, ez - 0.305), (0.08, ez - 0.28), (0.16, ez - 0.2)], 0.015), [0.026, 0.04, 0.042, 0.04, 0.026], sides=6)
    # the apron: a bib and a frilled skirt over the front, tied behind

    def cloth(z0, z1, half0, half1, out, rows, frill=0.0, cols=8):
        front_, back_ = [], []
        for j in range(rows + 1):
            t = j / rows
            z = lerp(z0, z1, t)
            half = lerp(half0, half1, t)
            f_, b_ = [], []
            for i in range(cols + 1):
                a = math.radians(90 + lerp(half, -half, i / cols))
                rr = at_z(prof, max(z, -1.8)) + out + (frill * (0.5 + 0.5 * math.cos(i * math.pi)) * t * t)
                f_.append((math.cos(a) * rr, math.sin(a) * rr, z))
                b_.append((math.cos(a) * (rr - 0.11), math.sin(a) * (rr - 0.11), z))
            front_.append(f_)
            back_.append(b_)
        apron.loft([a + list(reversed(b)) for a, b in zip(front_, back_)])

    cloth(-0.42, -0.82, 34, 44, 0.065, 2)
    cloth(-0.78, -1.72, 72, 82, 0.1, 3, frill=0.09, cols=13)
    revolve(apron, frame((0, 0, -0.86)), [(at_z(prof, -0.95) + 0.02, -0.1), (at_z(prof, -0.95) + 0.16, -0.08), (at_z(prof, -0.8) + 0.15, 0.08), (at_z(prof, -0.8) + 0.02, 0.1)], seg=18)
    for s in (-1, 1):  # straps over the shoulders, and the bow behind
        apron.tube([tuple(front(prof, s * 0.42, -0.46, 0.045)), (s * 0.6, 0.6, -0.1), (s * 0.79, 0.0, 0.08), (s * 0.6, -0.62, -0.16), (s * 0.28, -0.95, -0.8)], [0.07] * 5, sides=4)
        limb(apron, [(s * 0.06, -1.06, -0.86), (s * 0.3, -1.2, -0.72), (s * 0.46, -1.14, -0.82), (s * 0.3, -1.1, -0.95), (s * 0.06, -1.06, -0.88)], [0.06, 0.1, 0.12, 0.1, 0.06], sides=5, steps=6)
        apron.tube([(s * 0.06, -1.06, -0.9), (s * 0.16, -1.16, -1.2), (s * 0.26, -1.1, -1.5)], [0.07, 0.08, 0.1], sides=4)
    # a pocket with a folded leaf in it
    p = front(prof, 0.0, -1.25, 0.16)
    bag.loft([[tuple(p + Vector(v)) for v in ((-0.3, y, 0.16), (0.3, y, 0.16), (0.24, y + 0.02, -0.2), (-0.24, y + 0.02, -0.2))] for y in (-0.06, 0.05)])
    for a, l in ((-22, 0.42), (14, 0.5)):
        leaf(top, tuple(p + Vector((a * 0.004, -0.0, 0.05))), (math.sin(math.radians(a)), 0.12, math.cos(math.radians(a))), l, 0.2)
    # the satchel on its left hip, its strap across the body
    sx = -1.02
    bag.loft([[(sx + x * k, -0.12 + y * k, z) for x, y in ((-0.2, -0.42), (0.24, -0.46), (0.24, 0.46), (-0.2, 0.42))] for k, z in ((0.86, -1.5), (1.02, -1.42), (1.0, -0.95), (0.92, -0.86))])
    bag.loft([[(sx + x - 0.02, -0.12 + y, z) for x, y in ((-0.27, -0.44), (0.28, -0.48), (0.28, 0.48), (-0.27, 0.44))] for z in (-0.92, -0.8)])
    bag.loft([[(sx - 0.33 + dx, -0.12 + y, z) for y, z in ((-0.4, -0.86), (0.4, -0.86), (0.32, -1.16), (-0.32, -1.16))] for dx in (0.0, 0.1)])
    strap = []
    for i in range(15):  # wound round the body just off its surface, high on the right
        a = math.radians(170 - i / 14 * 330)
        z = -0.6 + 0.3 * math.cos(a + 0.25)
        rr = at_z(prof, z) + 0.07
        strap.append((math.cos(a) * rr, math.sin(a) * rr, z))
    bag.tube(strap, [0.075] * 15, sides=4)
    for s, k in ((-1, "L"), (1, "R")):
        a = arm[k]
        if s < 0:
            limb(a, [(-0.68, 0.06, 0.04), (-1.0, 0.26, -0.28), (-0.98, 0.66, -0.44)], [0.2, 0.18, 0.15], sides=8, steps=5)
            blob(a, frame((-0.94, 0.76, -0.44), (0.2, 0.8, 0.1)), 0.23, seg=9)
            blob(a, frame((-0.8, 0.82, -0.28), (0.4, 0.4, 0.7)), 0.09, seg=6)
        else:
            limb(a, [(0.68, 0.06, 0.04), (1.08, 0.28, -0.22), (1.18, 0.74, -0.16)], [0.2, 0.18, 0.15], sides=8, steps=5)
            blob(a, frame((1.2, 0.84, -0.12), (0.1, 0.8, 0.2)), 0.23, seg=9)
            blob(a, frame((1.04, 0.98, -0.04), (-0.4, 0.5, 0.6)), 0.09, seg=6)
        limb(leg[k], [(s * 0.38, 0, -1.5), (s * 0.42, 0.02, -1.85), (s * 0.44, 0.04, -2.1)], [0.28, 0.24, 0.26], sides=9, steps=3)
        foot(leg[k], (s * 0.45, 0.12, -2.3), 0.34, 0.48, 0.36, seg=11)
    # the ladle: handle up past the fist, bowl out in front
    ladle.tube(spline([(1.2, 0.84, 0.48), (1.2, 0.87, 0.1), (1.2, 0.95, -0.6), (1.18, 1.1, -0.86)], 6), [0.055, 0.06, 0.06, 0.06, 0.06, 0.06, 0.06], sides=6)
    blob(ladle, frame((1.2, 0.84, 0.52)), 0.11, seg=7)
    f = frame((1.16, 1.36, -0.82))
    revolve(ladle, f, [(0.14, -0.26), (0.3, -0.14), (0.36, 0.1), (0.29, 0.1), (0.24, -0.04)], seg=10)
    revolve(blush, f, [(0.28, -0.1), (0.31, 0.05)], seg=10)  # rosy broth
    return [gel, top, glow, apron, bag, arm["L"], arm["R"], ladle, leg["L"], leg["R"], face, blush]


# ------------------------------------------------------------------------------- Gloomcap


def gloomcap():
    """A hooded dark mushroom with lamp eyes, root-tendril arms and a ragged, half see-through hem."""
    rng = rng_for("Gloomcap")
    gel = Piece("Gel", "SmoothPlastic", (52, 30, 70), collide="None")
    hood = Piece("Cap", "SmoothPlastic", (84, 46, 116), collide="None")
    glow = Piece("Cap_Glow", "Neon", VIOLET, collide="None")
    trim = Piece("Cap_Gills", "SmoothPlastic", (52, 30, 66), collide="None")
    void = Piece("Face", "SmoothPlastic", (18, 10, 24), collide="None")
    eyes = Piece("Eyes", "Neon", (236, 200, 255), collide="None")
    hem = Piece("Hem", "SmoothPlastic", (150, 108, 204), collide="None", transparency=0.5)
    core = Piece("Core", "Neon", (150, 84, 230), collide="None")
    arm = {s: Piece(f"Arm{s}", "Wood", (66, 46, 60), collide="None") for s in "LR"}
    tail = {s: Piece(f"Tail{s}", "Wood", (66, 46, 60), collide="None") for s in "AB"}
    prof = [(0.34, -1.35), (0.62, -1.1), (0.84, -0.5), (0.88, 0.1), (0.78, 0.6), (0.6, 0.95)]
    body(gel, prof, seg=16, wave=(5, 0.05, 0, 0.3), tip=(0, 0, 1.05))
    # roots spilling from under the body, reaching the floor
    for i in range(5):
        a = i / 5 * TAU + 0.5
        c, s = math.cos(a), math.sin(a)
        root(gel, [(c * 0.3, s * 0.3, -1.0), (c * 0.5, s * 0.5, -1.5), (c * 0.62, s * 0.62, -1.9), (c * 0.95, s * 0.95, -2.18)], 0.2, 0.1, 5, rng, sides=5, knot=0.08, pointed=True)
    # the hood: a drooping cowl with its tip bent back, open at the front
    seg = 22
    rows = [
        # z, half width, back depth, front depth, centre y, lift of the rim at the front
        (-0.12, 1.62, 1.6, 1.42, 0.0, 1.0),
        (0.06, 1.7, 1.66, 1.52, 0.0, 1.0),
        (0.5, 1.5, 1.45, 1.34, 0.0, 0.78),
        (1.0, 1.18, 1.16, 1.06, -0.06, 0.42),
        (1.46, 0.84, 0.84, 0.74, -0.18, 0.12),
        (1.82, 0.54, 0.56, 0.46, -0.42, 0.0),
        (2.1, 0.3, 0.32, 0.26, -0.7, 0.0),
        (2.27, 0.15, 0.16, 0.14, -1.0, 0.0),
    ]
    rings = []
    for k, (z, hw, db, df, cy, lift) in enumerate(rows):
        ring = []
        for i in range(seg):
            a = i / seg * TAU
            c, s = math.cos(a), math.sin(a)
            w = 1 + (0.045 * math.sin(6 * a + 0.4) if k < 3 else 0.02 * math.sin(5 * a + k))
            droop = -0.16 * math.sin(6 * a + 0.4) - 0.1 * math.cos(2 * a) if k < 2 else 0.0
            f = max(0.0, s) ** 3
            ring.append((c * hw * w, cy + s * (df if s > 0 else db) * w, z + lift * f + droop))
        rings.append(ring)
    # the underside, tucked up inside
    inner = [[(x * 0.86, y * 0.86, z + 0.1) for x, y, z in rings[0]], [(x * 0.5, y * 0.5, 0.52 + 0.34 * max(0.0, y / 1.5)) for x, y, z in rings[0]]]
    hood.loft([inner[1], inner[0]] + rings, tip=(0.0, -1.42, 2.02))
    pleats = []
    for q, zz in ((0.9, 0.02), (0.88, -0.06), (0.62, 0.22), (0.46, 0.36)):
        ring = []
        for i in range(44):
            u = i / 44 * seg
            j = int(u)
            p0, p1 = rings[0][j], rings[0][(j + 1) % seg]
            p = [lerp(p0[t], p1[t], u - j) for t in range(3)]
            z = p[2] + zz if q > 0.85 else lerp(p[2], 0.5 + 0.34 * max(0.0, p[1] / 1.5), (0.9 - q) / 0.44) + zz * 0.2
            ring.append((p[0] * q, p[1] * q, z - (0.1 if (i % 2 and zz < 0.01) or (i % 2 and q < 0.85) else 0.0)))
        pleats.append(ring)
    trim.loft(pleats)
    # glowing freckles on the hood, and a seam of light round its brim
    for deg, k, u, s in ((20, 2, 0.5, 1.0), (62, 3, 0.2, 0.7), (118, 3, 0.1, 0.8), (160, 2, 0.6, 0.9), (200, 2, 0.4, 1.1), (236, 3, 0.4, 0.8), (290, 2, 0.5, 1.0), (330, 3, 0.2, 0.75), (265, 4, 0.3, 0.6), (150, 4, 0.1, 0.5), (40, 4, 0.2, 0.5)):
        i = deg / 360 * seg
        j = int(i)

        def on(kk, jj):
            return Vector(rings[kk][jj % seg])

        p = on(k, j).lerp(on(k, j + 1), i - j).lerp(on(k + 1, j).lerp(on(k + 1, j + 1), i - j), u)
        e1, e2 = on(k, j + 1) - on(k, j), on(k + 1, j) - on(k, j)
        nrm = e1.cross(e2).normalized()
        wart(glow, frame(p - nrm * 0.02, nrm), 0.13 * s, 0.08 * s, seg=6)
    # the dark inside the hood, and what looks out of it
    oval(void, (0, 0.6, 0.3), (0, 1, -0.02), 0.78, 0.62, 0.48, seg=16)
    for s in (-1, 1):
        n = Vector((s * 0.35, 1, 0)).normalized()
        m = facing(Vector((s * 0.31, 1.0, 0.36)), n) @ Matrix.Rotation(math.radians(s * -24), 4, "Y")
        pts = [(-0.26, 0.0), (-0.12, -0.13), (0.07, -0.15), (0.26, 0.0), (0.11, 0.08), (-0.08, 0.09)]
        eyes.loft([[tuple(m @ Vector((x, y, z))) for x, z in (pts if q else pts)] for y, q in ((-0.14, 1), (0.02, 1))], tip=tuple(m @ Vector((0, 0.07, -0.02))))
    for i in range(5):  # a jagged, glowing grin
        x = (i - 2) * 0.15
        z = 0.04 + abs(i - 2) * 0.04
        y = 1.03 - x * x * 0.5
        eyes.loft([[(x - 0.06, y - 0.1, z), (x + 0.06, y - 0.1, z), (x + 0.05, y + 0.02, z), (x - 0.05, y + 0.02, z)]], tip=(x + 0.01, y - 0.01, z - 0.13 - 0.04 * (i % 2)))
    # a light burning low in its body, seen through the hem
    blob(core, frame((0, 0.1, -0.72)), 0.4, seg=9)
    # the hem: a ragged see-through shroud in two layers
    for r0, r1, z0, z1, n, off, jag in ((0.86, 1.42, 0.15, -1.95, 22, 0.0, 0.55), (0.98, 1.3, -0.05, -1.25, 18, 0.5, 0.42)):
        outer, inner_ = [], []
        for t in (0.0, 0.35, 0.7, 1.0):
            ro, ri = [], []
            for i in range(n):
                a = (i + off) / n * TAU
                w = 1 + 0.07 * math.sin(a * 5 + t * 2)
                rr = lerp(r0, r1, t ** 0.8) * w
                z = lerp(z0, z1, t)
                if t == 1.0:
                    z += (jag if i % 2 else -0.05) + 0.12 * math.sin(a * 3)
                ro.append((math.cos(a) * rr, math.sin(a) * rr, z))
                ri.append((math.cos(a) * (rr - 0.06), math.sin(a) * (rr - 0.06), z))
            outer.append(ro)
            inner_.append(ri)
        rings_ = outer + list(reversed(inner_))
        v = [[hem.bm.verts.new(p) for p in r] for r in rings_]
        for a_, b_ in zip(v, v[1:] + v[:1]):
            for i in range(n):
                j = (i + 1) % n
                hem.bm.faces.new((a_[i], a_[j], b_[j], b_[i]))
    # root-tendril arms, long and clawed
    for s, k in ((-1, "L"), (1, "R")):
        a = arm[k]
        root(a, [(s * 0.55, 0.15, 0.0), (s * 1.08, 0.2, -0.3), (s * 1.46, 0.6, -0.62), (s * 1.42, 1.1, -0.66)], 0.23, 0.15, 8, rng, sides=7, knot=0.12)
        root(a, [(s * 0.65, 0.05, -0.15), (s * 1.12, 0.02, -0.48), (s * 1.54, 0.45, -0.56), (s * 1.5, 0.95, -0.58)], 0.12, 0.07, 7, rng, sides=5, knot=0.12)
        for d, up, l in ((-0.5, 0.25, 0.75), (0.0, 0.34, 0.85), (0.5, 0.2, 0.72), (0.95, -0.3, 0.5)):
            b = Vector((s * 1.42, 1.06, -0.66))
            o = Vector((s * d * 0.6, 1.0, up * 0.5)).normalized()
            root(a, [tuple(b - o * 0.12), tuple(b + o * l * 0.5 + Vector((0, 0, 0.14))), tuple(b + o * l * 0.85 + Vector((0, 0, 0.0))), tuple(b + o * l + Vector((0, 0, -0.26)))], 0.11, 0.06, 5, rng, sides=5, knot=0.08, pointed=True)
        root(a, [(s * 1.3, 0.4, -0.55), (s * 1.66, 0.2, -0.72), (s * 1.76, -0.05, -0.6)], 0.1, 0.05, 4, rng, sides=4, pointed=True)
    # tendrils trailing behind
    root(tail["A"], [(-0.3, -0.4, -0.9), (-0.55, -1.0, -1.3), (-0.4, -1.5, -1.75), (-0.75, -1.8, -2.0), (-0.95, -1.75, -1.8)], 0.24, 0.1, 9, rng, sides=6, knot=0.08, pointed=True)
    root(tail["B"], [(0.35, -0.35, -0.9), (0.7, -0.9, -1.45), (0.95, -1.3, -1.95), (1.35, -1.5, -2.05), (1.5, -1.3, -1.9)], 0.22, 0.09, 9, rng, sides=6, knot=0.08, pointed=True)
    return [gel, hood, glow, trim, void, eyes, hem, core, arm["L"], arm["R"], tail["A"], tail["B"]]


# ------------------------------------------------------------------------------- Golden Truffle


def golden_truffle():
    """A shiny golden truffle, knobbly and very pleased with itself."""
    rng = rng_for("GoldenTruffle")
    gel = Piece("Gel", "Metal", (255, 200, 70), collide="None", variant="Gold")
    legs = {s: Piece(f"Leg{s}", "Metal", (206, 148, 48), collide="None", variant="Gold") for s in "LR"}
    arms = {s: Piece(f"Arm{s}", "Metal", (206, 148, 48), collide="None", variant="Gold") for s in "LR"}
    sprig = Piece("Cap", "SmoothPlastic", (112, 158, 74), collide="None")
    face = Piece("Face", "SmoothPlastic", (44, 28, 20), collide="None")
    white = Piece("Shine", "SmoothPlastic", WHITE, collide="None")
    lids = Piece("Lids", "Metal", (232, 172, 54), collide="None", variant="Gold")
    sparkle = Piece("Sparkle", "Neon", (255, 246, 200), collide="None")
    blush = Piece("Blush", "SmoothPlastic", (246, 150, 96), collide="None")
    # a lumpy ball whose every facet rises to a blunt point, like a truffle's skin, except its face
    rx, ry, rz, cz = 1.36, 1.28, 1.02, 0.08
    bm = gel.bm
    res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    lump = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized(), rng.uniform(0.03, 0.09)) for _ in range(9)]
    for v in res["verts"]:
        d = v.co.normalized()
        k = 1 + sum(h * max(0.0, d.dot(o) - 0.55) / 0.45 for o, h in lump)
        v.co = Vector((d.x * rx * k, d.y * ry * k, d.z * rz * k + cz))
    bm.faces.ensure_lookup_table()
    pairs = [f for f in bm.faces if not (f.calc_center_median().y > 0.62 and abs(f.calc_center_median().x) < 0.95 and -0.55 < f.calc_center_median().z < 0.8)]
    picked = [f for f in pairs if rng.random() < 0.6]
    bmesh.ops.poke(bm, faces=picked, offset=0.085)

    def skin(x, z, out=0.0):
        return Vector((x, ry * math.sqrt(max(0.0, 1 - (x / rx) ** 2 - ((z - cz) / rz) ** 2)) + out, z))

    def skin_n(x, z):
        p = skin(x, z)
        return Vector((p.x / rx ** 2, p.y / ry ** 2, (p.z - cz) / rz ** 2)).normalized()

    # smug: half-shut eyes, one brow up, a lopsided smirk
    ez = 0.26
    for s in (-1, 1):
        p, n = skin(s * 0.42, ez, 0.02), skin_n(s * 0.42, ez)
        oval(white, p, n, 0.25, 0.26, 0.15, seg=12)
        q = p + n * 0.125 + Vector((0.06, 0.0, -0.07))
        oval(face, q, n, 0.11, 0.12, 0.06, seg=9)
        oval(white, q + n * 0.045 + Vector((-0.035, 0, 0.045)), n, 0.03, 0.03, 0.03, seg=6)
        # the lid: a heavy half dome over the top of the eye
        m = facing(p, n)
        tilt = 7 * s
        m = m @ Matrix.Rotation(math.radians(tilt), 4, "Y")
        arc = [math.pi * k / 8 for k in range(9)]
        rows = []
        for k, y in ((1.12, -0.12), (1.1, 0.1), (0.7, 0.2)):
            rows.append([tuple(m @ Vector((math.cos(a) * 0.26 * k, y, 0.03 + math.sin(a) * 0.27 * k))) for a in arc])
        lids.loft(rows)
        lift = 0.2 if s > 0 else 0.02
        brow(face, [tuple(skin(s * x, ez + z + lift, 0.05)) for x, z in ((0.66, 0.2), (0.44, 0.34), (0.2, 0.28))], [0.03, 0.06, 0.04])
    face.tube([tuple(skin(x, z, 0.025)) for x, z in ((-0.26, -0.3), (-0.08, -0.36), (0.14, -0.32), (0.34, -0.2), (0.42, -0.1))], [0.024, 0.042, 0.046, 0.04, 0.026], sides=6)
    face.tube([tuple(skin(x, z, 0.03)) for x, z in ((0.36, -0.06), (0.44, -0.1), (0.48, -0.17))], [0.016, 0.03, 0.016], sides=5)
    oval(blush, skin(-0.68, -0.12, 0.0), skin_n(-0.68, -0.12), 0.13, 0.085, 0.06, seg=8)
    oval(blush, skin(0.72, -0.1, 0.0), skin_n(0.72, -0.1), 0.13, 0.085, 0.06, seg=8)
    # a sprig of leaves, worn at an angle
    limb(sprig, [(0.02, 0.0, 0.95), (0.06, 0.02, 1.18), (0.16, 0.04, 1.3)], [0.09, 0.06, 0.05], sides=6, steps=4)
    for dx, dy, dz, l, w in ((0.9, 0.25, 0.35, 0.62, 0.34), (-0.8, 0.2, 0.5, 0.52, 0.3), (0.1, -0.6, 0.6, 0.4, 0.26)):
        leaf(sprig, (0.1, 0.03, 1.2), (dx, dy, dz), l, w)
    for s, k in ((-1, "L"), (1, "R")):
        # hands on hips
        limb(arms[k], [(s * 1.12, 0.22, -0.02), (s * 1.58, 0.28, -0.22), (s * 1.46, 0.62, -0.5)], [0.18, 0.15, 0.15], sides=7, steps=5)
        blob(arms[k], frame((s * 1.36, 0.72, -0.54), (-s * 0.6, 0.5, -0.2)), 0.2, seg=8)
        limb(legs[k], [(s * 0.48, 0, -0.65), (s * 0.54, 0.02, -0.95), (s * 0.56, 0.04, -1.15)], [0.27, 0.23, 0.25], sides=8, steps=3)
        foot(legs[k], (s * 0.58, 0.12, -1.3), 0.32, 0.44, 0.32, seg=10)
    for x, z, s, y in ((-0.85, 0.72, 0.24, 0.0), (1.02, 0.42, 0.19, 0.05), (-0.2, 1.0, 0.15, 0.1), (0.55, -0.62, 0.16, 0.06), (-1.15, -0.3, 0.14, 0.1)):
        p = skin(x * 0.9, z * 0.85 if abs(z) < 0.95 else 0.86, 0.26 + y)
        star(sparkle, p, s)
    for x, y, z, s in ((1.35, -0.2, 0.95, 0.16), (-1.3, -0.1, 0.9, 0.13), (0.2, -1.2, 0.8, 0.18)):
        star(sparkle, (x, y, z), s)
    return [gel, lids, legs["L"], legs["R"], arms["L"], arms["R"], sprig, face, white, sparkle, blush]


# ------------------------------------------------------------------------------- Don Portobello


def don_portobello():
    """The boss: a colossal portobello in a pinstriped bark jacket worn over the shoulders, vest, bow
    tie, root moustache and a cap like a fedora, leaning on a cane topped with a golden cap."""
    rng = rng_for("DonPortobello")
    flesh = (230, 212, 184)
    gel = Piece("Gel", "SmoothPlastic", flesh, collide="None")
    suit = Piece("Suit", "Wood", (72, 50, 46), collide="None")
    vest = Piece("Vest", "Fabric", (124, 52, 92), collide="None")
    top = Piece("Cap", "SmoothPlastic", (128, 84, 60), collide="None")
    band = Piece("Cap_Band", "Fabric", (116, 48, 88), collide="None")
    jaw = Piece("Jaw", "Wood", (86, 54, 38), collide="None")
    arm_l = Piece("ArmL", "SmoothPlastic", flesh, collide="None")
    rings_l = Piece("ArmL_Rings", "Metal", (240, 192, 74), collide="None", variant="Gold")
    arm_r = Piece("ArmR", "SmoothPlastic", flesh, collide="None")
    cane = Piece("ArmR_Cane", "Metal", (240, 192, 74), collide="None", variant="Gold")
    leg = {s: Piece(f"Leg{s}", "Wood", (72, 50, 46), collide="None") for s in "LR"}

    # ---- the body: shirt under a straining vest
    bp = [(2.3, -4.3), (3.0, -3.7), (3.45, -2.6), (3.52, -1.6), (3.3, -0.6), (2.9, 0.3), (2.5, 1.0), (2.1, 1.6)]
    deep = 0.94
    body(gel, [(r - 0.16, z) for r, z in bp if z > -2.0], seg=20, deep=deep)

    def vee(a):
        """How far the vest's top edge dips in front."""
        d = abs(math.atan2(math.cos(a), math.sin(a)))  # angle from the front
        return max(0.0, 1.0 - d / 0.62)

    seg = 24
    rows = []
    for r, z, k in [(2.35, -4.34, 0), (2.98, -3.82, 0), (3.46, -2.6, 0), (3.54, -1.6, 0.15), (3.34, -0.6, 0.45), (2.98, 0.2, 0.85), (2.72, 0.62, 1.0)]:
        ring = []
        for i in range(seg):
            a = i / seg * TAU
            zz = z - vee(a) * 1.55 * k
            rr = at_z([(q + 0.03, w) for q, w in bp], max(-4.25, min(1.5, zz))) if k else r
            # two points at the bottom of the waistcoat
            if z < -4.0:
                d = math.atan2(math.cos(a), math.sin(a))
                zz -= 0.42 * max(0.0, 1 - abs(abs(d) - 0.28) / 0.2)
            ring.append((math.cos(a) * rr, math.sin(a) * rr * deep, zz))
        rows.append(ring)
    vest.loft(rows)
    # piping round the vest's neckline, buttons, pockets and a watch chain
    neck = []
    for i in range(9):
        a = math.radians(90 + lerp(52, -52, i / 8))
        zz = 0.62 - vee(a) * 1.55
        rr = at_z(bp, zz) + 0.05
        neck.append((math.cos(a) * rr, math.sin(a) * rr * deep, zz))
    vest.tube(neck, [0.1] * 9, sides=4)

    def belly(x, z, out=0.0):
        r = at_z(bp, z) + 0.03
        return Vector((x, math.sqrt(max(0.0, r * r - x * x)) * deep + out, z))

    for z in (-1.25, -2.0, -2.75, -3.5):
        n = Vector((0, 1, (z + 1.9) * 0.28)).normalized()
        revolve(gel, frame(belly(0, z, -0.03), n), [(0.23, -0.08), (0.18, 0.11)], seg=7)
    chain = [(-0.02, -2.4), (0.5, -2.85), (1.1, -2.95), (1.65, -2.6)]
    gel.tube(spline([tuple(belly(x, z, 0.06)) for x, z in chain], 6), [0.06] * 7, sides=3)
    for s in (-1, 1):
        pts = [tuple(belly(s * x, z, 0.02)) for x, z in ((1.3, -2.45), (1.7, -2.5), (2.15, -2.42))]
        vest.tube(pts, [0.1, 0.11, 0.1], sides=5)
    # shirt collar wings and the bow tie
    for s in (-1, 1):
        base = [Vector((s * 0.18, 2.3, 1.22)), Vector((s * 1.35, 1.9, 1.62)), Vector((s * 1.15, 2.22, 0.78)), Vector((s * 0.42, 2.5, 0.62))]
        gel.loft([[tuple(p - Vector((0, 0.28, 0))) for p in base], [tuple(p + Vector((0, 0.14, 0))) for p in base]])
        m = facing((s * 0.1, 2.62, 0.85), (s * 0.22, 1, 0.05))
        pts = [(0.0, 0.16), (0.62, 0.44), (0.98, 0.5), (1.08, 0.0), (0.98, -0.5), (0.62, -0.42), (0.0, -0.16)]
        if s < 0:
            pts = [(-x, z) for x, z in reversed(pts)]
        c = (0.6 * s, 0.0)
        vest.loft([[tuple(m @ Vector((x, y, z))) for x, z in pts] for y in (-0.14, 0.12)] + [[tuple(m @ Vector((lerp(x, c[0], 0.42), 0.3, lerp(z, c[1], 0.42)))) for x, z in pts]])
    oval(vest, (0, 2.72, 0.85), (0, 1, 0.05), 0.27, 0.3, 0.3, seg=9)

    # ---- the jacket, hung over the shoulders like a cape, open in front
    jrows = [
        # z, half width, depth, opening each side of the front (degrees), thickness
        (-5.0, 4.35, 4.1, 72, 0.22),
        (-4.2, 4.3, 4.0, 70, 0.24),
        (-2.6, 4.2, 3.85, 66, 0.26),
        (-1.0, 4.15, 3.7, 62, 0.28),
        (0.2, 4.1, 3.5, 58, 0.3),
        (0.9, 3.75, 3.1, 54, 0.32),
        (1.35, 3.1, 2.6, 50, 0.34),
        (1.7, 2.4, 2.15, 48, 0.34),
    ]
    jn = 14

    def coat(k, t, out=0.0):
        """A point on the jacket's outside: row k, t from its right edge (0) round the back to its left (1)."""
        z, hw, hd, op, th = jrows[k]
        a = math.radians(90 - op - t * (360 - 2 * op))
        fold = 0.1 * math.sin(a * 9) * max(0.0, (0.3 - z) / 5.3)
        return Vector((sup(math.cos(a), 2.5) * (hw + out + fold), sup(math.sin(a), 2.5) * (hd + out + fold), z - (0.18 * math.sin(a * 5) if k == 0 else 0)))

    crings = []
    for k, row in enumerate(jrows):
        outer = [tuple(coat(k, i / jn)) for i in range(jn + 1)]
        inner = [tuple(coat(k, i / jn, -row[4])) for i in range(jn, -1, -1)]
        crings.append(outer + inner)
    suit.loft(crings)
    # pinstripes down it
    for i in range(jn):  # one on each facet's middle, so they lie flat on it
        if i in (0, jn - 1):
            continue
        pts = [(coat(k, i / jn) + coat(k, (i + 1) / jn)) / 2 for k in range(6)]
        if abs(pts[3].x) > 3.2 and -2.6 < pts[3].y < 0.8:
            pts = pts[:3]  # the empty sleeves hang over the rest
        gel.tube(pts, [0.075] * len(pts), sides=3)
    # lapels rolling back off its edges, with peaks, and a shawl collar behind the neck
    for s, t in ((1, 0.0), (-1, 1.0)):
        edge = [coat(k, t) for k in range(2, 8)]
        lap = []
        widths = [0.2, 0.85, 1.35, 1.1, 0.85, 0.6]
        for e, w in zip(edge, widths):
            back_ = Vector((s * 0.88, -0.55, 0.0)).normalized()
            o = Vector((s * 0.45, 0.9, 0.12)).normalized()
            a, b = e + Vector((-s * 0.1, 0.1, 0)), e + back_ * w
            lap.append([tuple(a - o * 0.1), tuple(a + o * 0.2), tuple(a.lerp(b, 0.5) + o * 0.34), tuple(b + o * 0.16), tuple(b - o * 0.1)])
        suit.loft(lap)
    collar = [tuple(coat(7, i / 10, 0.12) + Vector((0, 0.1, 0.12 + 0.3 * math.sin(math.pi * i / 10)))) for i in range(11)]
    suit.tube(collar[::2], [0.28, 0.34, 0.38, 0.38, 0.34, 0.28], sides=6)
    # epaulette-like knots of root where the sleeves hang empty
    for s in (-1, 1):
        x = s * 4.2
        limb(suit, [(s * 3.2, -0.5, -0.1), (s * 4.35, -0.7, -0.35), (s * 4.75, -0.95, -1.6), (s * 4.7, -1.1, -3.0)], [0.6, 0.86, 0.76, 0.66], sides=9, steps=5)
        revolve(gel, frame((s * 4.7, -1.1, -2.98), (0, -0.05, -1)), [(0.8, -0.36), (0.82, -0.14)], seg=9)
        revolve(suit, frame((s * 4.7, -1.1, -3.0), (0, -0.05, -1)), [(0.74, -0.16), (0.76, 0.1), (0.52, 0.16)], seg=9)

    # ---- the head: a pale stalk with jowls, a bulb of a nose and bagged, hooded eyes
    hp = [(1.9, 0.9), (2.15, 1.3), (2.22, 1.8), (2.08, 2.5), (1.98, 3.2), (1.94, 3.9), (1.85, 4.4)]
    body(gel, hp, seg=16, wave=(5, 0.04, 0, 0.6))
    for s in (-1, 1):
        blob(gel, frame(front(hp, s * 1.5, 1.75, -0.42), (s * 0.8, 1, -0.2)), 0.78, seg=9, squash=0.9)
    blob(gel, frame(front(hp, 0, 2.3, 0.2), (0, 1, 0.12)), 0.6, seg=10, squash=1.1)
    for s in (-1, 1):
        blob(gel, frame(front(hp, s * 0.46, 2.1, 0.06), (s * 0.4, 1, 0)), 0.35, seg=7)
    ez = 2.95
    for s in (-1, 1):
        p, n = front(hp, s * 0.84, ez, -0.04), normal(hp, s * 0.84, ez)
        oval(suit, p, n, 0.52, 0.44, 0.12, seg=11)  # the socket's shadow
        oval(gel, p + n * 0.04, n, 0.43, 0.35, 0.2, seg=11)
        q = p + n * 0.21 + Vector((-s * 0.07, 0, -0.05))
        oval(suit, q, n, 0.19, 0.21, 0.08, seg=10)
        oval(gel, q + n * 0.065 + Vector((-0.06, 0, 0.07)), n, 0.055, 0.055, 0.04, seg=6)
        # a heavy lid, and bags under the eye
        m = facing(p, n) @ Matrix.Rotation(math.radians(-s * 12), 4, "Y")
        arc = [math.pi * k / 7 for k in range(8)]
        gel.loft([[tuple(m @ Vector((math.cos(a) * 0.52 * k, y, 0.06 + math.sin(a) * 0.46 * k))) for a in arc] for k, y in ((1.04, -0.12), (1.0, 0.2), (0.7, 0.36))])
        gel.tube(curve_on(hp, [(s * 0.42, ez - 0.34), (s * 0.8, ez - 0.5), (s * 1.22, ez - 0.36)], 0.06), [0.07, 0.13, 0.08], sides=6)
        # brows like gnarled roots
        root(suit, curve_on(hp, [(s * 0.22, ez + 0.3), (s * 0.62, ez + 0.5), (s * 1.12, ez + 0.66), (s * 1.6, ez + 0.5)], 0.2), 0.24, 0.1, 6, rng, sides=6, knot=0.1, pointed=True)
        root(suit, curve_on(hp, [(s * 0.7, ez + 0.5), (s * 1.1, ez + 0.82), (s * 1.5, ez + 0.95)], 0.22), 0.14, 0.06, 4, rng, sides=5, pointed=True)

    # ---- the jaw: a sweeping root moustache and a goatee of rootlets on his chin
    for s in (-1, 1):
        o = Vector((0, 0, 0))
        root(jaw, [(s * 0.02, 2.62, 1.92), (s * 0.7, 2.78, 1.72), (s * 1.45, 2.45, 1.5), (s * 2.15, 1.95, 1.75), (s * 2.5, 1.75, 2.3), (s * 2.25, 1.85, 2.62)], 0.46, 0.14, 10, rng, sides=6, knot=0.08, pointed=True)
        root(jaw, [(s * 0.1, 2.6, 1.72), (s * 0.75, 2.66, 1.42), (s * 1.4, 2.35, 1.22), (s * 1.95, 1.95, 1.3), (s * 2.2, 1.8, 1.6)], 0.3, 0.1, 7, rng, sides=5, knot=0.1, pointed=True)
        root(jaw, [(s * 0.3, 2.62, 1.85), (s * 1.0, 2.6, 1.9), (s * 1.6, 2.3, 2.0), (s * 1.9, 2.1, 2.3)], 0.2, 0.08, 4, rng, sides=4, knot=0.1, pointed=True)
    blob(jaw, frame((0, 2.28, 1.12), (0, 0.8, -0.4)), 0.46, seg=8)
    for x, l in ((-0.3, 0.42), (0.0, 0.62), (0.3, 0.42)):
        root(jaw, [(x * 0.8, 2.42, 1.1), (x, 2.66, 0.78), (x * 1.1, 2.82, 0.95 - l)], 0.2, 0.08, 3, rng, sides=4, pointed=True)

    # ---- the cap: a portobello worn like a fedora
    cseg = 24
    cz = 4.0

    def brim(a, r, dz):
        s, c = math.sin(a), math.cos(a)
        k = (r / 4.9) ** 2
        z = cz + k * (0.7 * c * c + 0.3 * max(0.0, s) ** 2 - 0.1 * max(0.0, -s) ** 2) + dz
        q = 0.98 - 0.1 * k * max(0.0, s) ** 2  # shorter in front, so his eyes show
        return (c * r * 0.98, s * r * q, z)

    crown = [(2.95, 0.5, 0.0), (2.9, 1.3, 0.1), (2.6, 2.1, 0.34)]
    rows = [
        [brim(a, 2.0, 0.1) for a in [i / cseg * TAU for i in range(cseg)]],
        [brim(a, 4.5, -0.16) for a in [i / cseg * TAU for i in range(cseg)]],
        [brim(a, 4.85, -0.1) for a in [i / cseg * TAU for i in range(cseg)]],
        [brim(a, 4.95, 0.12) for a in [i / cseg * TAU for i in range(cseg)]],
        [brim(a, 4.6, 0.34) for a in [i / cseg * TAU for i in range(cseg)]],
        [brim(a, 3.4, 0.42) for a in [i / cseg * TAU for i in range(cseg)]],
    ]
    for r, z, pinch in crown:
        ring = []
        for i in range(cseg):
            a = i / cseg * TAU
            s, c = math.sin(a), math.cos(a)
            d = abs(math.atan2(c, s))
            q = 1 - 0.62 * pinch * max(0.0, 1 - abs(d - 0.62) / 0.5)  # pinched either side of the front
            ring.append((c * r * q, s * r * q, cz + z))
        rows.append(ring)
    for k, (r, z) in enumerate(((1.75, 2.4), (0.9, 2.32))):
        ring = []
        for i in range(cseg):
            a = i / cseg * TAU
            x, y = math.cos(a) * r, math.sin(a) * r
            ring.append((x, y, cz + z - 0.45 * math.exp(-((x / 0.75) ** 2)) * (1.0 if k else 0.75)))
        rows.append(ring)
    top.loft(rows, tip=(0, 0, cz + 1.86))
    # gills under the brim
    gm = 16
    prow = []
    for r, hi, lo in ((4.3, 0.1, 0.1), (4.32, -0.14, -0.32), (3.2, -0.06, -0.36), (2.05, -0.02, -0.24)):
        prow.append([brim(i / (gm * 2) * TAU, r, (lo if i % 2 else hi)) for i in range(gm * 2)])
    top.loft(prow)
    # scales on the crown
    for deg, z, s in ((15, 1.7, 1.0), (42, 1.35, 0.8), (150, 1.6, 0.9), (222, 1.75, 0.9), (262, 1.45, 1.0), (318, 1.7, 0.9)):
        a = math.radians(deg)
        rr = at_z([(r, zz) for r, zz, _ in crown], z)
        wart(top, frame((math.cos(a) * rr * 0.99, math.sin(a) * rr * 0.99, cz + z), (math.cos(a), math.sin(a), 0.5)), 0.4 * s, 0.12, seg=6)
    # the band, with its bow on his left
    bseg = 20
    revolve(band, frame((0, 0, cz)), [(2.7, 0.36), (3.12, 0.4), (3.1, 0.95), (2.7, 0.98)], seg=bseg)
    bx = facing((-3.02, 0.25, cz + 0.68), (-1, 0.08, 0))
    for s in (-1, 1):
        pts = [(0.0, 0.1), (0.55, 0.36), (0.9, 0.34), (0.94, -0.3), (0.55, -0.34), (0.0, -0.1)]
        pts = [(x * s, z) for x, z in pts]
        if s < 0:
            pts = list(reversed(pts))
        band.loft([[tuple(bx @ Vector((x, y, z))) for x, z in pts] for y in (-0.1, 0.16)] + [[tuple(bx @ Vector((lerp(x, 0.55 * s, 0.4), 0.3, lerp(z, 0, 0.4)))) for x, z in pts]])
    oval(band, bx @ Vector((0, 0.06, 0)), bx.to_3x3() @ Vector((0, 1, 0)), 0.2, 0.24, 0.28, seg=8)

    # ---- arms in shirtsleeves, with chunky, ringed hands
    def hand(piece, gold, s, grip):
        """A fist round a cane (grip) or held out, palm in."""
        if grip:
            c = Vector((s * 4.05, 2.55, -1.75))
            blob(piece, frame(c, (0, 0.5, 1)), 0.72, seg=9, squash=0.95)
            for i in range(4):  # fingers wrapped round the front of the shaft
                z = -1.32 - i * 0.31
                pts = [(s * 4.62, 2.5, z - 0.02), (s * 4.72, 3.0, z), (s * 4.35, 3.36, z + 0.02), (s * 3.85, 3.28, z), (s * 3.7, 2.95, z)]
                line = spline(pts, 5)
                piece.tube(line, [0.21, 0.23, 0.22, 0.21, 0.2, 0.18], sides=5)
                if i in (1, 2):
                    gold.tube([line[2], line[3]], [0.28, 0.28], sides=7)
                    p = (Vector(line[2]) + Vector(line[3])) / 2
                    revolve(gold, frame(p + Vector((s * 0.06, 0.2, 0)), (s * 0.2, 1, 0)), [(0.17, -0.06), (0.2, 0.06), (0.1, 0.16)], seg=6)
            limb(piece, [(s * 3.6, 2.5, -1.55), (s * 3.55, 2.95, -1.2), (s * 3.95, 3.25, -1.08)], [0.28, 0.26, 0.2], sides=6, steps=3)
        else:
            c = Vector((s * 3.95, 2.6, -1.5))
            blob(piece, frame(c, (s * 0.1, 1, -0.05)), 0.74, seg=9, squash=0.9)
            for i in range(4):  # fingers curled, as if beckoning
                x = s * (4.42 - i * 0.31)
                pts = [(x, 2.95, -1.55), (x - s * 0.02, 3.5, -1.62), (x - s * 0.04, 3.78, -1.25), (x - s * 0.05, 3.5, -0.95)]
                line = spline(pts, 4)
                piece.tube(line, [0.22, 0.24, 0.23, 0.2, 0.16], sides=5)
                if i in (0, 2):
                    gold.tube([tuple(Vector(line[0]).lerp(Vector(line[1]), 0.75)), tuple(Vector(line[1]).lerp(Vector(line[2]), 0.25))], [0.29, 0.29], sides=7)
                    p = Vector(line[1]) + Vector((0, 0.05, -0.2))
                    revolve(gold, frame(p, (0, 0.5, -1)), [(0.17, -0.1), (0.2, 0.06), (0.1, 0.16)], seg=6)
            limb(piece, [(s * 3.4, 2.5, -1.3), (s * 3.2, 2.95, -1.0), (s * 3.4, 3.3, -0.78)], [0.28, 0.26, 0.2], sides=6, steps=3)

    for s, piece, gold in ((-1, arm_l, rings_l), (1, arm_r, cane)):
        # out through the front of the jacket, clear of its lapels
        sh = (s * 2.5, 1.05, 0.2)
        if s < 0:
            pts = [sh, (s * 2.98, 2.3, -0.6), (s * 3.5, 2.95, -1.35), (s * 3.82, 3.3, -1.5)]
        else:
            pts = [sh, (s * 2.98, 2.3, -0.7), (s * 3.55, 2.95, -1.55), (s * 3.9, 3.25, -1.75)]
        limb(piece, pts, [0.8, 0.84, 0.78, 0.56], sides=9, steps=7)
        line = spline(pts, 7)
        d = Vector(line[-1]) - Vector(line[-3])
        f = frame(Vector(line[-2]), d)
        revolve(piece, f, [(0.78, -0.22), (0.82, 0.22)], seg=10)  # the cuff
        revolve(gold, f, [(0.84, 0.02), (0.87, 0.14)], seg=10)
        d2 = Vector(line[4]) - Vector(line[2])
        revolve(gold, frame(Vector(line[3]), d2), [(0.95, -0.14), (0.93, 0.14)], seg=12)  # sleeve garter
        starts = [(p, len(p.bm.verts)) for p in (piece, gold)]
        hand(piece, gold, s, s > 0)
        for p, n0 in starts:
            for v in list(p.bm.verts)[n0:]:
                v.co += Vector((-0.12 * s, 0.95, 0.0))
    # the cane: a twisted pale shaft under a golden toadstool
    cx, cy = 4.1, 3.93
    for k in range(2):
        pts = [(cx + math.cos(t * 9 + k * math.pi) * 0.12, cy + math.sin(t * 9 + k * math.pi) * 0.12, lerp(-0.6, -5.75, t)) for t in [i / 8 for i in range(9)]]
        arm_r.tube(pts, [lerp(0.2, 0.15, i / 8) for i in range(9)], sides=5)
    m = frame((cx, cy, -0.5))
    cap(cane, m, 0.95, 0.78, "dome", seg=12)
    spots(cane, m, 0.95, 0.78, "dome", rng, ((0.34, 4, 1.0),), 0.2, seg=5)
    revolve(cane, frame((cx, cy, -0.62)), [(0.3, -0.16), (0.42, -0.04), (0.34, 0.3)], seg=8)
    revolve(cane, frame((cx, cy, -6.0)), [(0.24, 0.0), (0.32, 0.12), (0.28, 0.5)], seg=8)

    # ---- legs: pinched trousers over two-tone-ish brogues
    for s, k in ((-1, "L"), (1, "R")):
        g = leg[k]
        limb(g, [(s * 1.35, 0.0, -3.3), (s * 1.6, 0.05, -4.3), (s * 1.7, 0.1, -5.2)], [1.45, 1.2, 0.95], sides=11, steps=3)
        revolve(g, frame((s * 1.7, 0.1, -5.2)), [(1.06, -0.2), (1.14, 0.0), (1.0, 0.2)], seg=11)
        foot(g, (s * 1.78, 0.5, -6.0), 1.0, 1.45, 0.95, toe=0.2, seg=12)
        # a welt round the sole and a cap on the toe
        rows_ = []
        for q, z in ((1.0, 0.02), (1.07, 0.1), (1.03, 0.28)):
            rows_.append([(s * 1.78 + math.cos(a) * 1.02 * q, 0.5 + math.sin(a) * 1.48 * q * (1.15 if math.sin(a) > 0 else 0.85) + 0.2 * max(0, math.sin(a)), -6.0 + z) for a in [i / 12 * TAU for i in range(12)]])
        g.loft(rows_)
    return [gel, suit, vest, top, band, jaw, arm_l, rings_l, arm_r, cane, leg["L"], leg["R"]]


# ------------------------------------------------------------------------------- the Don's fedora


def dons_fedora():
    """The trophy: a plum fedora that's also a mushroom cap, gills under the brim, a gold band and a
    little glowing cap tucked into it. Fitted to the R15 head."""
    rng = rng_for("DonsFedora")
    felt = Piece("Felt", "Fabric", (112, 52, 108), collide="None")
    gill = Piece("Gills", "SmoothPlastic", (226, 190, 200), collide="None")
    accent = Piece("Accent", "Metal", (246, 204, 92), collide="None", variant="Gold")
    spot = Piece("Spots", "SmoothPlastic", (222, 184, 220), collide="None")
    stem = Piece("Stalk", "SmoothPlastic", CREAM, collide="None")
    glow = Piece("Glow", "Neon", TEAL, collide="None")
    n, cz = 30, 0.3

    def brim(a, r, dz):
        s, c = math.sin(a), math.cos(a)
        k = (r / 1.2) ** 2
        return (c * r, s * r * 1.04, cz + k * (0.17 * c * c - 0.13 * max(0.0, s) ** 2 + 0.08 * max(0.0, -s) ** 2) + dz)

    angles = [i / n * TAU for i in range(n)]
    rows = [[brim(a, r, dz) for a in angles] for r, dz in ((0.62, 0.02), (1.08, -0.035), (1.17, -0.02), (1.19, 0.03), (1.1, 0.075), (0.8, 0.1))]
    for r, z, pinch in ((0.72, 0.13, 0.0), (0.71, 0.4, 0.1), (0.64, 0.66, 0.32)):
        ring = []
        for a in angles:
            s, c = math.sin(a), math.cos(a)
            d = abs(math.atan2(c, s))
            q = 1 - 0.55 * pinch * max(0.0, 1 - abs(d - 0.62) / 0.5)
            ring.append((c * r * q, s * r * 1.04 * q, cz + z))
        rows.append(ring)
    for k, (r, z) in enumerate(((0.42, 0.76), (0.22, 0.74))):
        rows.append([(math.cos(a) * r, math.sin(a) * r * 1.04, cz + z - 0.18 * math.exp(-((math.cos(a) * r / 0.18) ** 2)) * (1.0 if k else 0.75)) for a in angles])
    felt.loft(rows, tip=(0, 0, cz + 0.53))
    m = 22
    gill.loft([[brim(i / (m * 2) * TAU, r, (lo if i % 2 else hi)) for i in range(m * 2)] for r, hi, lo in ((1.02, 0.03, 0.03), (1.03, -0.03, -0.085), (0.82, -0.005, -0.085), (0.63, 0.0, -0.05))])
    # the band: gold, with a raised edge and a buckle of two leaves on the left
    revolve(accent, frame((0, 0, cz)), [(0.68, 0.115), (0.765, 0.12), (0.76, 0.29), (0.68, 0.295)], seg=28, sq=(1.0, 1.04))
    for z in (0.135, 0.275):
        revolve(accent, frame((0, 0, cz + z)), [(0.74, -0.03), (0.79, 0.0), (0.74, 0.03)], seg=28, sq=(1.0, 1.04))
    f = facing((-0.77, 0.1, cz + 0.205), (-1, 0.1, 0))
    revolve(accent, f @ Matrix.Rotation(-math.pi / 2, 4, "X"), [(0.12, -0.04), (0.12, 0.03), (0.07, 0.06)], seg=8)
    # spots on the crown
    for deg, z, s in ((20, 0.5, 1.1), (58, 0.56, 0.75), (200, 0.48, 1.0), (245, 0.54, 1.2), (290, 0.45, 0.85), (330, 0.58, 0.8)):
        a = math.radians(deg)
        rr = lerp(0.71, 0.64, (z - 0.4) / 0.26)
        wart(spot, frame((math.cos(a) * rr * 0.985, math.sin(a) * rr * 1.025, cz + z), (math.cos(a), math.sin(a), 0.35)), 0.085 * s, 0.04, seg=7)
    # the glowing caps tucked into the band on the left, and a feather of fern
    for x, y, hh, r, lx in ((-0.8, 0.2, 0.36, 0.14, -0.1), (-0.8, 0.02, 0.24, 0.1, -0.14)):
        base = Vector((x, y, cz + 0.17))
        head = base + Vector((lx, 0.04, hh))
        g = frame(head, (lx, 0.04, hh))
        stem.tube(spline([base, base + Vector((lx * 0.2, 0.0, hh * 0.5)), g @ Vector((0, 0, 0.02))], 4), [r * 0.3, r * 0.28, r * 0.26, r * 0.25, r * 0.25], sides=6)
        cap(glow, g, r, r * 0.85, "small", seg=9)
    return [felt, gill, accent, spot, stem, glow]


MODELS = {
    "Sporeling_Body": lambda: _fit(sporeling(), "Sporeling"),
    "Puffcap_Body": lambda: _fit(puffcap(), "Puffcap"),
    "Mendcap_Body": lambda: _fit(mendcap(), "Mendcap"),
    "Gloomcap_Body": lambda: _fit(gloomcap(), "Gloomcap"),
    "GoldenTruffle_Body": lambda: _fit(golden_truffle(), "GoldenTruffle"),
    "DonPortobello_Body": lambda: _fit(don_portobello(), "DonPortobello"),
    "DonsFedora_Head": lambda: _fit_armor(dons_fedora(), "Head", "Head"),
}
