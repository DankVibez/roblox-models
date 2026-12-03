"""Plants and countryside for the hub town, the tutorial field and the bedroom's garden.

  Trees      WildOak1-3, WildPine1-2, WildBirch1-2, WildBlossom1-2, WildWillow1: origin at the foot
             of the trunk. Only the lower trunk collides (a Hull); leaves, limbs and roots don't.
  Plants     WildShrub1-3, WildWildflowers1-4, WildGrass1-3, WildFern, WildReeds, WildMushrooms,
             WildPebbles, WildBoulder1-3, WildLog, WildStump. WildIvy hangs: origin at the top
             centre against the wall, hanging down -Z and sticking out along +Y.
  Far away   WildForest1-3, WildOutcrop1-3, WildWindmill, WildFarm, WildRuin, WildTower: cheap
             pieces for 60 to 250 studs off. Their ground runs a few studs below z = 0, so they can
             stand on a slope.

Leaf masses are "puffs": domes with a scalloped hem, so a tree reads as layers of leaves and not as
balls. Every tree has a shaded mass underneath, a body, and sunlit crowns on top.
"""

import math

from mathutils import Vector

from dungeon_crypt import T, aim, cbox, hoop, lathe, plate, put, rect, ribbon, slab, torus
from dungeon_hollow import blade, facing, frame, frond, lerp, moss_pad, rock, spline, spots, toadstool
from lowpoly import Piece, euler, rng_for

TAU = math.tau

# materials for growing things: the lit leaves use the softer texture
LEAF = "Grass"
SHADE = "LeafyGrass"

LEAF_DARK = (66, 124, 58)
LEAF_MID = (88, 150, 66)
LEAF_LIGHT = (124, 178, 78)
LEAF_SUN = (156, 200, 92)
BARK = (112, 80, 56)
BARK_DARK = (86, 60, 44)
OAK = (92, 62, 42)
HONEY = (168, 118, 70)
WEATHERED = (138, 112, 86)
LIMESTONE = (206, 196, 178)
STONE = (178, 166, 150)
STONE_DARK = (118, 112, 106)
PLASTER = (244, 236, 220)
TERRACOTTA = (176, 74, 56)
TERRA_DARK = (150, 58, 46)
TERRA_LIGHT = (198, 96, 70)
NAVY = (54, 78, 120)
NAVY_DARK = (42, 62, 100)
GOLD = (226, 180, 72)
IRON = (48, 46, 52)
TEAL = (44, 118, 120)
RED = (196, 60, 58)
CREAM = (240, 230, 210)
PINK = (238, 130, 160)
YELLOW = (250, 208, 84)
WHITE = (246, 242, 234)
VIOLET = (164, 120, 214)
GLOW = (255, 214, 140)
LIT = (255, 206, 120)
GLASS = (96, 150, 190)
DIRT = (146, 112, 76)
STRAW = (226, 190, 104)


# =============================================================================== shape helpers


def puff(piece, at, r, rng, axis=(0, 0, 1), lobes=6, flat=0.8, under=True, rows=3):
    """A leafy mass: a dome whose hem is a ring of drooping points. `flat` squashes it along its axis."""
    m = frame(at, axis, rng.uniform(0, 360))
    n = lobes * 2
    vary = [rng.uniform(0.86, 1.12) for _ in range(lobes)]
    h = r * flat

    def ring(k_even, z_even, k_odd, z_odd):
        out = []
        for k in range(n):
            a = k / n * TAU
            v = vary[k // 2]
            even = k % 2 == 0
            rr = r * (k_even * v if even else k_odd)
            z = h * ((z_even * v) if even else z_odd)
            out.append(tuple(m @ Vector((math.cos(a) * rr, math.sin(a) * rr, z))))
        return out

    rings = []
    if under:
        rings.append(ring(0.5, -0.36, 0.5, -0.36))
    rings.append(ring(1.06, -0.52, 0.8, -0.06))
    if rows >= 3:
        rings.append(ring(0.88, 0.2, 1.02, 0.02))
        rings.append(ring(0.74, 0.42, 0.54, 0.74))
    else:
        rings.append(ring(0.66, 0.6, 0.7, 0.55))
    tip = m @ Vector((rng.uniform(-0.1, 0.1) * r, rng.uniform(-0.1, 0.1) * r, h * 0.92))
    return piece.loft(rings, tip=tuple(tip))


def crown(piece, at, r, rng, axis=(0, 0, 1), lobes=6, flat=0.8, size=0.86, lift=0.12):
    """A sunlit cap of leaves lying on the top of a puff (same at, r, axis, flat): a ragged hem of
    long and short points."""
    m = frame(at, axis, rng.uniform(0, 360))
    h = r * flat
    n = lobes * 2
    # long and short leaf points by turns, none alike: 1 reaches furthest down
    vary = [(rng.uniform(0.86, 1.06) if k % 2 else rng.uniform(0.6, 0.8)) for k in range(lobes)]
    rings = []
    for row in range(3):
        ring = []
        for k in range(n):
            a = k / n * TAU
            v = vary[k // 2]
            even = k % 2 == 0
            if row == 0:  # tucked inside the mass
                rr, z = 0.42, 0.3
            elif row == 1:  # the points and the notches between them
                w = 0.5 * (v + vary[((k + 1) // 2) % lobes])
                rr, z = (0.98 * v + 0.04, 1.06 - 0.86 * v) if even else (0.6 * w, 0.84)
            else:
                rr, z = (0.46, 0.92) if even else (0.36, 1.0)
            ring.append(tuple(m @ Vector((math.cos(a) * rr * r * size, math.sin(a) * rr * r * size, z * h + (lift * r if row else 0)))))
        rings.append(ring)
    tip = m @ Vector((rng.uniform(-0.1, 0.1) * r, rng.uniform(-0.1, 0.1) * r, h * 1.02 + lift * r))
    return piece.loft(rings, tip=tuple(tip))


def sprig(piece, at, out, length, width):
    """One fat pointed leaf sticking out of a mass (8 triangles)."""
    p, d = Vector(at), Vector(out).normalized()
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    side = d.cross(ref).normalized()
    n = side.cross(d)
    mid = p + d * length * 0.45
    ring = [mid + side * width / 2, mid + n * width * 0.2, mid - side * width / 2, mid - n * width * 0.12]
    piece.loft([[tuple(v) for v in ring]], tip=tuple(p + d * length))
    # (the loft's base face is where the leaf meets the mass)


def sprigs(piece, masses, count, rng, length=(0.9, 1.4), width=0.6, low=-0.5, high=0.75):
    """Leaves poking out round leaf masses: [(at, r, flat)]."""
    for i in range(count):
        at, r, flat = masses[i % len(masses)]
        a = rng.uniform(0, TAU)
        z = rng.uniform(low, high)
        c = math.sqrt(max(0.0, 1 - z * z))
        d = Vector((math.cos(a) * c, math.sin(a) * c, z * flat))
        p = Vector(at) + d * r * 0.72
        ln = rng.uniform(*length) + r * 0.2
        sprig(piece, p, d + Vector((0, 0, rng.uniform(-0.5, 0.1))), ln, width * rng.uniform(0.85, 1.2))


def trunk_tube(piece, points, radii, rng, sides=9, steps=6, bumps=4, amount=0.16):
    """A trunk: a smooth tube with ridges that twist slowly round it. Returns its centre line."""
    pts = spline(points, steps)
    ph = rng.uniform(0, TAU)
    rs = []
    for i in range(steps + 1):
        t = i / steps * (len(radii) - 1)
        k = min(int(t), len(radii) - 2)
        r = lerp(radii[k], radii[k + 1], t - k)
        rs.append(lambda a, r=r, i=i: r * (1 + amount * math.cos(bumps * a + ph + i * 0.35)))
    piece.tube(pts, rs, sides=sides)
    return [Vector(p) for p in pts]


def roots(piece, rng, r, count=5, reach=2.4, rise=1.5, girth=0.55, sides=5, start=0.0):
    """Roots flaring out of the foot of a trunk of radius r."""
    for i in range(count):
        a = start + (i + rng.uniform(-0.2, 0.2)) / count * TAU
        c, s = math.cos(a), math.sin(a)
        turn = rng.uniform(-0.5, 0.5)
        c2, s2 = math.cos(a + turn), math.sin(a + turn)
        k = rng.uniform(0.8, 1.15)
        piece.tube([(c * r * 0.5, s * r * 0.5, rise * 1.15 * k), (c * r * 0.86, s * r * 0.86, rise * 0.5 * k), (c * r * 0.9 + c2 * reach * 0.4, s * r * 0.9 + s2 * reach * 0.4, 0.2), (c * r * 0.9 + c2 * reach * 0.8 * k, s * r * 0.9 + s2 * reach * 0.8 * k, 0.0)], [girth * 0.7, girth * 1.05, girth * 0.82, girth * 0.5], sides=sides, tip=(c * r * 0.9 + c2 * reach * 1.1 * k, s * r * 0.9 + s2 * reach * 1.1 * k, -0.4))


def limb(piece, a, b, r0, r1, rng, bend=0.5, sides=6, steps=3):
    """A branch from a to b, bowed a little."""
    a, b = Vector(a), Vector(b)
    mid = (a + b) / 2 + Vector((rng.uniform(-bend, bend), rng.uniform(-bend, bend), -rng.uniform(0.1, 0.8) * bend))
    pts = spline([a, mid, b], steps)
    piece.tube(pts, [lerp(r0, r1, i / steps) for i in range(steps + 1)], sides=sides)


def knot(ring, hollow, at, out, r):
    """A knot in a trunk: a lumpy ring of bark round a dark hollow."""
    m = facing(at, out)
    with put(m @ euler((-90, 0, 0)), ring, hollow):
        torus(ring, r * 0.82, r * 0.34, seg=7, sides=4, squash=(0.8, 1.15))
        lathe(hollow, [(r * 0.7, -0.4), (r * 0.66, r * 0.06)], seg=7, squash=(0.8, 1.15))


def along(pts, t):
    """The point t of the way (0 to 1) along a list of vectors."""
    u = t * (len(pts) - 1)
    k = min(int(u), len(pts) - 2)
    return pts[k].lerp(pts[k + 1], u - k)


def bracket(piece, at, out, w, t=0.22):
    """A little shelf fungus on a trunk."""
    m = facing(at, out)
    arc = [math.pi * k / 5 for k in range(6)]

    def ring(k, z):
        return [tuple(m @ Vector((math.cos(a) * w * k, math.sin(a) * w * 0.8 * k - 0.15, z))) for a in arc] + [tuple(m @ Vector((-w * k * 0.7, -0.4, z))), tuple(m @ Vector((w * k * 0.7, -0.4, z)))]

    piece.loft([ring(0.8, -t * 0.4), ring(1.0, 0.0), ring(0.55, t)])


# =============================================================================== trees


def _leaf_pieces(dark=LEAF_DARK, mid=LEAF_MID, light=LEAF_LIGHT):
    return (
        Piece("LeavesDark", SHADE, dark, collide="None"),
        Piece("Leaves", LEAF, mid, collide="None"),
        Piece("LeavesLight", LEAF, light, collide="None"),
    )


# each oak: trunk line, trunk radii, and its leaf masses (x, y, z, r, flat, tone): tone d, m or l, and
# a capital means a sunlit crown on top
OAKS = {
    1: {
        "line": [(0, 0, -0.5), (0.1, 0.15, 2.6), (-0.25, 0.05, 5.6), (0.1, -0.1, 8.6), (0.2, 0, 10.6)],
        "radii": [1.55, 1.15, 1.02, 0.85, 0.55],
        "mass": [
            (5.2, 1.0, 8.4, 3.3, 0.72, "d"), (1.5, 5.0, 8.2, 3.2, 0.72, "d"), (-4.3, 3.2, 8.7, 3.2, 0.72, "d"), (-4.8, -2.2, 8.1, 3.2, 0.72, "d"), (0.8, -5.0, 8.6, 3.4, 0.72, "d"), (0.0, 0.0, 9.6, 4.4, 0.7, "d"),
            (3.6, 3.4, 10.5, 3.3, 0.78, "M"), (-1.9, 3.8, 11.0, 3.1, 0.78, "M"), (-4.1, -0.7, 10.6, 3.4, 0.78, "M"), (3.9, -2.4, 10.6, 3.5, 0.78, "M"), (-0.9, -4.0, 11.0, 3.0, 0.78, "M"),
            (0.3, 0.3, 12.8, 3.9, 0.78, "L"),
        ],
        "limbs": [0, 2, 3, 4, 5, 8],
    },
    2: {
        "line": [(0, 0, -0.5), (-0.2, -0.1, 3.0), (0.3, 0.1, 6.6), (0.0, 0.2, 10.0), (-0.1, 0.1, 12.6)],
        "radii": [1.35, 0.98, 0.9, 0.74, 0.45],
        "mass": [
            (3.6, 1.8, 8.2, 2.9, 0.8, "d"), (-2.4, 3.4, 8.7, 2.8, 0.8, "d"), (-3.4, -2.2, 8.1, 2.9, 0.8, "d"), (1.8, -3.6, 8.7, 2.8, 0.8, "d"), (0.0, 0.0, 10.4, 3.7, 1.0, "d"),
            (3.4, -0.8, 10.9, 3.1, 0.84, "M"), (0.6, 3.6, 11.2, 3.1, 0.84, "M"), (-3.5, 0.6, 11.3, 3.1, 0.84, "M"), (-0.6, -3.2, 11.5, 3.0, 0.84, "M"),
            (1.7, 0.9, 13.7, 2.9, 0.84, "M"), (-1.1, -0.2, 15.0, 3.0, 0.88, "L"),
        ],
        "limbs": [0, 1, 2, 3, 5, 7],
    },
    3: {
        "line": [(0, 0, -0.5), (0.35, 0.0, 2.4), (1.1, 0.1, 4.6), (1.3, 0.1, 6.6), (2.1, 0.1, 8.6)],
        "radii": [1.5, 1.12, 1.0, 0.8, 0.5],
        "mass": [
            (6.2, 0.6, 7.4, 3.0, 0.7, "d"), (3.6, 3.9, 7.2, 2.9, 0.7, "d"), (3.4, -3.8, 7.3, 2.9, 0.7, "d"), (-2.6, 2.0, 6.6, 2.8, 0.7, "d"), (-2.2, -2.5, 6.9, 2.7, 0.7, "d"), (1.6, 0.0, 8.0, 3.9, 0.7, "d"),
            (5.0, 2.0, 9.1, 3.1, 0.76, "M"), (4.5, -2.1, 9.2, 3.1, 0.76, "M"), (0.6, 3.6, 8.9, 2.9, 0.76, "M"), (0.0, -3.2, 9.0, 2.9, 0.76, "M"), (-3.2, -0.2, 8.4, 2.9, 0.76, "M"),
            (1.9, 0.2, 10.8, 3.6, 0.8, "L"),
        ],
        "limbs": [0, 1, 2, 3, 4, 10],
    },
}


def oak(seed):
    def make():
        spec = OAKS[seed]
        rng = rng_for("WildOak", seed)
        trunk = Piece("Trunk", "Wood", BARK, collide="Hull")
        limbs = Piece("Limbs", "Wood", BARK_DARK, collide="None")
        dark, mid, light = _leaf_pieces()
        extra = Piece("Fungus", "SmoothPlastic", (238, 196, 120), collide="None") if seed != 2 else Piece("BirdBox", "Wood", (206, 84, 70), collide="None")
        pts = trunk_tube(trunk, spec["line"], spec["radii"], rng)
        roots(limbs, rng, spec["radii"][0] * 0.82, count=5, reach=2.3, rise=1.7, girth=0.62, start=0.3)
        masses = []
        for x, y, z, r, flat, tone in spec["mass"]:
            mid_at = along(pts, 0.8)
            out = Vector((x - mid_at.x, y - mid_at.y, 0))
            axis = (out.x * 0.07, out.y * 0.07, 1) if tone != "L" else (0, 0, 1)
            low = tone.lower()
            piece = dark if low == "d" else mid
            puff(piece, (x, y, z), r, rng, axis=axis, lobes=7 if r > 2.8 and low != "d" else 6, flat=flat)
            if tone.isupper():
                crown(light, (x, y, z), r, rng, axis=axis, lobes=7 if r > 3.4 else 6, flat=flat)
            masses.append(((x, y, z), r, flat))
        for i in spec["limbs"]:
            (x, y, z), r, _ = masses[i]
            t = 0.5 + 0.28 * (z - 7) / 6 + rng.uniform(-0.04, 0.04)
            a = along(pts, max(0.42, min(0.8, t)))
            limb(limbs, a, (lerp(a.x, x, 0.92), lerp(a.y, y, 0.92), z - r * 0.2), 0.5, 0.24, rng, sides=5)
        # knots: one at the front, one round the side
        for t, turn in ((0.3, 80), (0.46, 205)):
            p = along(pts, t)
            a = math.radians(turn)
            r = lerp(spec["radii"][1], spec["radii"][2], t)
            knot(trunk, limbs, p + Vector((math.cos(a), math.sin(a), 0)) * r * 0.95, (math.cos(a), math.sin(a), 0.1), 0.6 if t < 0.4 else 0.45)
        if seed != 2:
            for k, (t, turn) in enumerate(((0.2, 20), (0.27, 34), (0.33, 8))):
                p = along(pts, t)
                a = math.radians(turn)
                bracket(extra, p + Vector((math.cos(a), math.sin(a), 0)) * spec["radii"][1] * 0.98, (math.cos(a), math.sin(a), 0), 0.5 - 0.08 * k)
        else:
            # a bird box, with a hole, a perch and a pitched lid
            p = along(pts, 0.31)
            with put(facing(p + Vector((math.cos(0.3), math.sin(0.3), 0)) * 0.9, (math.cos(0.3), math.sin(0.3), 0)), extra, limbs):
                extra.loft([[(x, y, z) for x, z in ((-0.42, 0.0), (0.42, 0.0), (0.5, 0.95), (0.0, 1.35), (-0.5, 0.95))] for y in (-0.3, 0.72)])
                for s in (-1, 1):
                    limbs.loft([[(s * 0.72, y, 0.78), (s * 0.68, y, 0.92), (0.0, y, 1.52), (0.0, y, 1.36)] for y in (-0.35, 0.9)])
                lathe(limbs, [(0.2, 0.5), (0.2, 0.755)], at=(0, 0, 0.66), rot=(-90, 0, 0), seg=8)
                limbs.tube([(0, 0.6, 0.28), (0, 1.0, 0.28)], [0.06, 0.06], sides=4)
        return [trunk, limbs, dark, mid, light, extra]

    return make


def pine(seed):
    def make():
        rng = rng_for("WildPine", seed)
        trunk = Piece("Trunk", "Wood", BARK_DARK, collide="Hull")
        low = Piece("Roots", "Wood", (102, 72, 52), collide="None")
        dark = Piece("NeedlesDark", SHADE, (40, 100, 74), collide="None")
        mid = Piece("Needles", LEAF, (56, 124, 84), collide="None")
        light = Piece("NeedlesLight", LEAF, (96, 158, 96), collide="None")
        H = 21.0 if seed == 1 else 18.5
        lean = (0.0, 0.0) if seed == 1 else (0.7, -0.3)
        trunk_tube(trunk, [(0, 0, -0.5), (lean[0] * 0.2, lean[1] * 0.2, 3), (lean[0] * 0.6, lean[1] * 0.6, 9)], [1.05, 0.78, 0.5], rng, sides=8, steps=4)
        roots(low, rng, 0.85, count=5, reach=1.7, rise=1.2, girth=0.42)
        # broken-off branch stubs under the lowest boughs
        for a, z in ((0.6, 2.9), (2.5, 2.2), (4.6, 3.1)):
            c, s = math.cos(a), math.sin(a)
            low.tube([(c * 0.4, s * 0.4, z), (c * 1.35, s * 1.35, z + 0.25)], [0.2, 0.13], sides=5)
        tiers = 7 if seed == 1 else 6
        z0 = 3.4
        for i in range(tiers):
            t = i / (tiers - 1)
            R = lerp(5.6, 1.5, t ** 0.86) * (1.0 if seed == 1 else 1.06)
            z = lerp(z0, H - 4.9, t ** 0.94)
            rise = lerp(3.4, 4.2, t)
            boughs = 9 if t < 0.3 else (8 if t < 0.7 else 6)
            cx, cy = lean[0] * z / 12, lean[1] * z / 12
            _bough_tier(dark if i % 2 == 0 else mid, light, rng, cx, cy, z, R, rise, boughs, skip=seed == 2 and i in (1, 3))
        # the leader: a tuft of three upward points
        cx, cy = lean[0] * H / 12, lean[1] * H / 12
        light.loft([[(cx + math.cos(a) * r, cy + math.sin(a) * r, H - 2.4 + dz) for a, r, dz in [(k / 10 * TAU, 0.95 if k % 2 == 0 else 0.55, 0.0 if k % 2 == 0 else 0.7) for k in range(10)]]], tip=(cx, cy, H))
        return [trunk, low, dark, mid, light]

    return make


def _bough_tier(piece, light, rng, cx, cy, z, R, rise, boughs, skip=False):
    """One ring of drooping boughs. Every other point of the hem is the notch between two boughs."""
    n = boughs * 2
    turn = rng.uniform(0, TAU)
    length = [rng.uniform(0.88, 1.12) for _ in range(boughs)]
    droop = [rng.uniform(0.75, 1.2) for _ in range(boughs)]
    if skip:
        gap = rng.randrange(boughs)
        length[gap] = 0.62

    def ring(tip_k, tip_z, notch_k, notch_z):
        out = []
        for k in range(n):
            a = turn + k / n * TAU
            if k % 2 == 0:
                rr, zz = R * tip_k * length[k // 2], z + tip_z * droop[k // 2]
            else:
                rr, zz = R * notch_k, z + notch_z
            out.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr, zz))
        return out

    # under, hem, the bend, up to the trunk
    piece.loft([
        ring(0.3, 0.3, 0.3, 0.3),
        ring(1.0, -1.15 * R / 5, 0.6, 0.12),
        ring(0.84, 0.0, 0.55, 0.5),
        ring(0.42, rise * 0.42, 0.34, rise * 0.4),
    ], tip=(cx, cy, z + rise))
    # sunlit ribs along some of the boughs
    for b in range(0, boughs, 2):
        a = turn + b / boughs * TAU
        c, s = math.cos(a), math.sin(a)
        px, py = -s, c
        L, D = length[b], droop[b]
        w = R * 0.15

        def at(k, zz, side, up):
            return (cx + c * R * k * L + px * side, cy + s * R * k * L + py * side, z + zz + up)

        light.loft([
            [at(0.4, rise * 0.4, -w * 0.5, 0.0), at(0.4, rise * 0.4, 0, 0.3), at(0.4, rise * 0.4, w * 0.5, 0.0), at(0.4, rise * 0.4, 0, -0.3)],
            [at(0.82, 0.02 * D, -w * 1.15, -0.12), at(0.82, 0.02 * D, 0, 0.3), at(0.82, 0.02 * D, w * 1.15, -0.12), at(0.82, 0.02 * D, 0, -0.4)],
        ], tip=at(1.07, -1.2 * D * R / 5, 0, 0.06))


def birch(seed):
    def make():
        rng = rng_for("WildBirch", seed)
        trunk = Piece("Trunk", "Wood", (238, 230, 216), collide="Hull")
        limbs = Piece("Limbs", "Wood", (222, 212, 196), collide="None")
        marks = Piece("Marks", "Wood", (78, 66, 62), collide="None")
        dark, mid, light = _leaf_pieces((98, 146, 60), (138, 182, 74), (182, 212, 94))
        stems = [
            ([(0, 0, -0.4), (0.1, 0.2, 3.5), (-0.3, 0.1, 8.0), (0.1, 0.0, 13.0)], [0.72, 0.5, 0.42, 0.2]),
        ]
        if seed == 2:
            stems = [
                ([(0.3, 0.1, -0.4), (0.8, 0.3, 3.5), (1.3, 0.2, 8.0), (1.6, 0.3, 11.6)], [0.6, 0.44, 0.36, 0.18]),
                ([(-0.4, -0.1, -0.4), (-1.0, -0.3, 3.0), (-1.9, -0.3, 6.5), (-2.3, -0.2, 9.4)], [0.54, 0.4, 0.32, 0.16]),
            ]
        lines = []
        for line, radii in stems:
            pts = spline(line, 7)
            trunk.tube(pts, [lerp(radii[min(2, int(i / 7 * 3))], radii[min(3, int(i / 7 * 3) + 1)], i / 7 * 3 - min(2, int(i / 7 * 3))) for i in range(8)], sides=8)
            lines.append(([Vector(p) for p in pts], radii))
        roots(limbs, rng, 0.55, count=5, reach=1.1, rise=0.9, girth=0.34)
        # peeling dark bands: short arcs standing proud of the bark
        for pts, radii in lines:
            for k in range(8 if seed == 1 else 5):
                t = 0.1 + k * (0.085 if seed == 1 else 0.12)
                p = along(pts, t)
                r = lerp(radii[0], radii[2], min(1.0, t * 1.5))
                a0 = rng.uniform(0, TAU)
                span = rng.uniform(0.9, 1.6)
                h = rng.uniform(0.12, 0.24)
                ring = []
                for j, (ang, hh) in enumerate(((0.0, 0.02), (0.5, 1.0), (1.0, 0.02))):
                    a = a0 + ang * span
                    o = Vector((math.cos(a), math.sin(a), 0))
                    ring.append([tuple(p + o * (r - 0.12) + Vector((0, 0, -h * hh))), tuple(p + o * (r + 0.05) + Vector((0, 0, -h * hh))), tuple(p + o * (r + 0.05) + Vector((0, 0, h * hh))), tuple(p + o * (r - 0.12) + Vector((0, 0, h * hh)))])
                marks.loft(ring)
        if seed == 1:
            mass = [
                (2.4, 0.8, 6.9, 2.0, 0.95, "d"), (-1.9, 1.8, 7.4, 2.0, 0.95, "d"), (-0.6, -2.4, 7.2, 2.0, 0.95, "d"),
                (2.0, -1.2, 9.3, 2.3, 1.0, "M"), (0.6, 2.2, 9.7, 2.3, 1.0, "M"), (-2.2, -0.3, 9.8, 2.2, 1.0, "M"),
                (0.9, 0.6, 12.0, 2.3, 1.05, "M"), (-0.8, -0.6, 12.2, 2.0, 1.05, "m"), (0.1, 0.0, 14.1, 1.9, 1.2, "L"),
            ]
        else:
            mass = [
                (3.2, 0.8, 6.6, 2.0, 0.95, "d"), (0.9, 2.2, 7.2, 1.9, 0.95, "d"), (1.2, -1.9, 6.9, 1.9, 0.95, "d"),
                (3.0, -0.6, 8.9, 2.1, 1.0, "M"), (0.9, 1.2, 9.6, 2.1, 1.0, "M"), (1.7, 0.2, 11.8, 2.0, 1.15, "L"),
                (-3.5, 0.6, 5.9, 1.9, 0.95, "d"), (-1.9, -1.6, 6.5, 1.8, 0.95, "d"), (-3.3, -0.7, 8.0, 2.0, 1.0, "M"), (-2.1, 0.5, 9.7, 1.9, 1.1, "M"),
            ]
        cloud = []
        for x, y, z, r, flat, tone in mass:
            puff(dark if tone == "d" else mid, (x, y, z), r, rng, axis=(x * 0.05, y * 0.05, 1), lobes=5, flat=flat)
            if tone.isupper():
                crown(light, (x, y, z), r, rng, axis=(x * 0.05, y * 0.05, 1), lobes=5, flat=flat, size=0.82)
            cloud.append(((x, y, z), r, flat))
            pts, radii = min(lines, key=lambda L: (along(L[0], 0.6) - Vector((x, y, 8))).length)
            t = max(0.35, min(0.9, (z - r - 1.2) / pts[-1].z))
            limb(limbs, along(pts, t), (x * 0.95, y * 0.95, z - 0.2 * r), 0.2, 0.12, rng, bend=0.2, sides=4, steps=2)
        return [trunk, limbs, marks, dark, mid, light]

    return make


def blossom(seed):
    def make():
        rng = rng_for("WildBlossom", seed)
        trunk = Piece("Trunk", "Wood", (104, 70, 62), collide="Hull")
        limbs = Piece("Limbs", "Wood", (82, 54, 52), collide="None")
        dark = Piece("BlossomDark", SHADE, (214, 100, 138), collide="None")
        mid = Piece("Blossom", LEAF, PINK, collide="None")
        light = Piece("BlossomLight", LEAF, (252, 190, 208), collide="None")
        petals = Piece("Petals", "SmoothPlastic", (255, 226, 234), collide="None")
        if seed == 1:
            line = [(0, 0, -0.5), (0.5, 0.1, 2.0), (0.1, -0.2, 4.2), (0.5, 0.0, 6.2)]
            fork = [((0.3, -0.1, 4.6), (3.6, 1.0, 8.2)), ((0.3, -0.1, 4.8), (-3.2, 1.4, 8.4)), ((0.2, -0.1, 4.4), (-0.2, -3.2, 8.0)), ((0.4, 0.0, 5.4), (0.9, 3.0, 9.2))]
            mass = [
                (4.5, 1.0, 8.2, 2.7, 0.72, "d"), (-4.1, 1.6, 8.2, 2.7, 0.72, "d"), (-0.4, -4.0, 8.0, 2.8, 0.72, "d"), (1.0, 4.0, 8.4, 2.7, 0.72, "d"), (0.2, 0.0, 9.2, 3.6, 0.7, "d"),
                (3.1, -2.1, 9.6, 2.9, 0.76, "M"), (3.2, 2.4, 9.9, 2.8, 0.76, "M"), (-2.5, 3.0, 9.9, 2.8, 0.76, "M"), (-3.1, -1.8, 9.7, 2.9, 0.76, "M"), (0.2, 0.2, 11.5, 3.4, 0.78, "L"),
            ]
        else:
            line = [(0, 0, -0.5), (-0.6, 0.0, 2.0), (-1.4, 0.2, 3.8), (-1.2, 0.2, 5.4)]
            fork = [((-1.3, 0.2, 4.4), (-4.2, 0.8, 7.0)), ((-1.2, 0.2, 4.0), (2.4, 1.2, 6.8)), ((-1.2, 0.2, 4.6), (-1.0, 3.0, 7.6)), ((-1.2, 0.2, 4.2), (0.2, -2.8, 7.4)), ((-1.2, 0.2, 5.0), (-1.2, 0.2, 8.6))]
            mass = [
                (3.2, 1.4, 6.6, 2.4, 0.7, "d"), (-4.9, 0.8, 6.8, 2.4, 0.7, "d"), (0.3, -3.3, 7.1, 2.5, 0.7, "d"), (-1.0, 3.6, 7.3, 2.4, 0.7, "d"), (-1.0, 0.0, 7.8, 3.2, 0.7, "d"),
                (1.9, -0.9, 8.1, 2.7, 0.76, "M"), (1.3, 2.4, 8.2, 2.5, 0.76, "M"), (-3.6, -1.7, 8.0, 2.7, 0.76, "M"), (-3.4, 2.0, 8.5, 2.5, 0.76, "M"), (-1.0, 0.0, 9.8, 3.0, 0.8, "L"),
            ]
        pts = trunk_tube(trunk, line, [1.15, 0.86, 0.72, 0.5], rng, sides=8, steps=5, bumps=3, amount=0.2)
        roots(limbs, rng, 0.95, count=5, reach=1.8, rise=1.1, girth=0.45)
        for a, b in fork:
            limb(limbs, a, b, 0.42, 0.2, rng, bend=0.7, steps=4)
        cloud = []
        cx, cy = pts[-1].x, pts[-1].y
        for x, y, z, r, flat, tone in mass:
            ax = ((x - cx) * 0.07, (y - cy) * 0.07, 1)
            puff(dark if tone == "d" else mid, (x, y, z), r, rng, axis=ax, lobes=6 if r < 2.9 else 7, flat=flat)
            if tone.isupper():
                crown(light, (x, y, z), r, rng, axis=ax, lobes=6 if r < 2.9 else 8, flat=flat)
            cloud.append(((x, y, z), r, flat))
        # five-petalled flowers standing on the masses
        top = [c for c, q in zip(cloud, mass) if q[5] != "d"] + cloud[:4]
        for i in range(12):
            (x, y, z), r, flat = top[i % len(top)]
            a = math.atan2(y - cy, x - cx) + rng.uniform(-1.0, 1.0) if i % len(top) != 4 else rng.uniform(0, TAU)
            up = rng.uniform(-0.05, 0.3)
            c = math.sqrt(1 - up * up)
            d = Vector((math.cos(a) * c, math.sin(a) * c, up))
            p = Vector((x, y, z)) + Vector((d.x * r, d.y * r, d.z * r * flat))
            bloom(petals, None, p + d * 0.03, d + Vector((0, 0, 0.2)), 0.5, rng, petals=5, cup=0.2, notch=0.74)
        return [trunk, limbs, dark, mid, light, petals]

    return make


def willow():
    rng = rng_for("WildWillow")
    trunk = Piece("Trunk", "Wood", (118, 92, 66), collide="Hull")
    limbs = Piece("Limbs", "Wood", (92, 70, 52), collide="None")
    dark = Piece("StrandsDark", SHADE, (84, 136, 62), collide="None")
    mid = Piece("Strands", LEAF, (122, 168, 76), collide="None")
    light = Piece("LeavesLight", LEAF, (164, 198, 96), collide="None")
    pts = trunk_tube(trunk, [(0, 0, -0.6), (0.6, 0.1, 2.4), (0.2, 0.0, 5.2), (0.9, 0.0, 8.2)], [1.75, 1.3, 1.15, 0.8], rng, sides=9, steps=6, amount=0.2)
    roots(limbs, rng, 1.4, count=6, reach=3.0, rise=1.7, girth=0.62)
    knot(trunk, limbs, along(pts, 0.42) + Vector((0.1, 1.2, 0)), (0.1, 1, 0.1), 0.45)
    arms = [(0.2, 4.4, 11.6), (1.4, 4.2, 12.4), (2.5, 4.6, 11.4), (3.6, 4.4, 12.2), (4.7, 4.2, 11.6), (5.6, 4.5, 12.2)]
    for a, reach, z in arms:
        limb(limbs, along(pts, 0.82), (0.6 + math.cos(a) * reach * 0.8, math.sin(a) * reach * 0.8, z - 0.6), 0.5, 0.2, rng, bend=0.4, steps=3)
    # the crown: a ring of masses and a dome, with curtains of strands hanging from its hem
    for a, reach, z in arms:
        at = (0.6 + math.cos(a) * reach, math.sin(a) * reach, z)
        puff(mid, at, 2.9, rng, axis=(math.cos(a) * 0.3, math.sin(a) * 0.3, 1), lobes=6, flat=0.66)
        crown(light, at, 2.9, rng, axis=(math.cos(a) * 0.3, math.sin(a) * 0.3, 1), lobes=6, flat=0.66)
    puff(mid, (0.6, 0, 12.6), 4.4, rng, lobes=7, flat=0.62)
    crown(light, (0.6, 0, 12.6), 4.4, rng, lobes=8, flat=0.62)
    # curtains: strands all round, in front of three ragged sheets that part here and there
    for i in range(24):
        a = (i + rng.uniform(-0.25, 0.25)) / 24 * TAU
        c, s = math.cos(a), math.sin(a)
        r0 = 6.9 * rng.uniform(0.9, 1.0)
        ln = rng.uniform(6.6, 9.8) * (0.6 if i % 5 == 0 else 1.0)
        x0, y0 = 0.6 + c * r0, s * r0
        sw = rng.uniform(-0.5, 0.5)
        line = [(x0 - c * 1.2, y0 - s * 1.2, 12.5), (x0 + c * 0.35, y0 + s * 0.35, 11.6 - 0.2 * ln), (x0 + c * 0.6 - s * sw * 0.6, y0 + s * 0.6 + c * sw * 0.6, 11.6 - 0.58 * ln), (x0 + c * 0.35 - s * sw, y0 + s * 0.35 + c * sw, 11.6 - ln)]
        w = rng.uniform(0.36, 0.52)
        ribbon(light if i % 4 == 1 else mid, line, [w * 0.8, w * 1.2, w * 0.85], (-s, c, 0), t=0.15)
    for a0, a1 in ((2.0, 3.7), (4.0, 5.5), (5.9, 7.2)):
        steps = 9
        rings = []
        for k in range(steps + 1):
            a = lerp(a0, a1, k / steps)
            c, s = math.cos(a), math.sin(a)
            edge = 0.7 if k in (0, steps) else 1.0
            low = 11.2 - (rng.uniform(6.6, 8.4) if k % 2 else rng.uniform(4.4, 5.4)) * edge
            mid_z = lerp(11.2, low, 0.5)
            ring = []
            for r, z in ((5.0, 11.8), (6.15, 11.0), (6.75, mid_z), (6.3, low), (6.1, low), (6.2, mid_z), (5.6, 11.0)):
                ring.append((0.6 + c * r, s * r, z))
            rings.append(ring)
        dark.loft(rings)
    return [trunk, limbs, dark, mid, light]


# =============================================================================== plants


def bloom(petal, centre, at, normal, r, rng, petals=5, cup=0.3, notch=0.6, eye=0.34):
    """A flower head: a ring of round-ended petals tipped up by `cup`, and its eye."""
    m = aim(at, normal, rng.uniform(0, TAU))
    n = petals * 2
    ring = []
    for k in range(n):
        a = k / n * TAU
        q = r if k % 2 == 0 else r * notch
        ring.append(tuple(m @ Vector((math.cos(a) * q, math.sin(a) * q, (cup if k % 2 == 0 else cup * 0.4) * r))))
    petal.loft([ring], tip=tuple(m @ Vector((0, 0, -0.45 * r))))
    if centre is not None:
        e = r * eye
        lathe_at(centre, m, [(e, cup * r * 0.1), (e * 0.8, cup * r * 0.4 + 0.1)], seg=5)


def lathe_at(piece, m, profile, seg=6, tip=None):
    """A turned shape standing on frame m."""
    rings = [[tuple(m @ Vector((math.cos(k / seg * TAU) * r, math.sin(k / seg * TAU) * r, z))) for k in range(seg)] for r, z in profile]
    return piece.loft(rings, tip=tuple(m @ Vector((0, 0, tip))) if tip is not None else None)


def stem(piece, at, top, r=0.06, bend=0.1, rng=None):
    """A flower's stem."""
    x, y, z = at
    bx = (rng.uniform(-bend, bend) if rng else 0.0)
    piece.tube([(x, y, z - 0.15), (lerp(x, top[0], 0.4) + bx, lerp(y, top[1], 0.4), lerp(z, top[2], 0.5)), top], [r * 1.2, r, r * 0.9], sides=3)


def spread(rng, count, radius, gap):
    """Spots in a disc that keep `gap` apart (best effort), the first near the middle."""
    out = []
    for i in range(count):
        best = None
        for _ in range(40):
            a, d = rng.uniform(0, TAU), radius * math.sqrt(rng.uniform(0, 1)) * (0.3 if i == 0 else 1.0)
            q = (math.cos(a) * d, math.sin(a) * d)
            near = min((math.hypot(q[0] - x, q[1] - y) for x, y in out), default=9.0)
            if best is None or near > best[0]:
                best = (near, q)
            if near >= gap:
                break
        out.append(best[1])
    return out


def tuft(piece, at, rng, count=6, h=(0.5, 0.9), w=0.1, spread_r=0.2, lean=(0.2, 0.5), turn=0.0):
    """A handful of grass blades."""
    for i in range(count):
        a = turn + (i + rng.uniform(-0.3, 0.3)) / count * 360
        r = math.radians(a)
        d = rng.uniform(0.3, 1.0) * spread_r
        blade(piece, (at[0] + math.cos(r) * d, at[1] + math.sin(r) * d, at[2]), a, rng.uniform(*lean), rng.uniform(*h), w * rng.uniform(0.85, 1.2))


def shrub(seed):
    """1: pink flowers. 2: red berries. 3: a trim round one with a sunlit top."""

    def make():
        rng = rng_for("WildShrub", seed)
        if seed == 1:
            dark, mid, light = _leaf_pieces()
            mass = [(1.0, 0.5, 0.55, 1.25, "d"), (-1.1, 0.35, 0.6, 1.3, "d"), (0.1, -0.75, 0.55, 1.25, "d"), (0.0, 0.2, 1.3, 1.4, "m")]
        elif seed == 2:
            dark, mid, light = _leaf_pieces((58, 112, 72), (76, 138, 78), (112, 166, 84))
            mass = [(1.1, -0.3, 0.6, 1.25, "d"), (-0.9, -0.5, 0.55, 1.2, "d"), (-0.2, 0.75, 0.55, 1.2, "m"), (0.2, -0.1, 1.4, 1.25, "M")]
        else:
            dark, mid, light = _leaf_pieces((72, 130, 56), (100, 158, 64), (140, 188, 80))
            mass = [(0.95, 0.15, 0.55, 1.3, "d"), (-0.95, -0.25, 0.55, 1.3, "d"), (0.0, 0.7, 0.5, 1.2, "d"), (0.0, 0.0, 1.05, 1.55, "M")]
        for x, y, z, r, tone in mass:
            ax = (x * 0.22, y * 0.22, 1)
            puff(dark if tone == "d" else mid, (x, y, z), r, rng, axis=ax, lobes=6, flat=0.86, under=True)
            if tone == "M":
                crown(light, (x, y, z), r, rng, axis=ax, lobes=6, flat=0.86)
        pieces = [dark, mid, light]
        if seed == 3:
            return pieces
        if seed == 1:
            pink = Piece("Blossom", "SmoothPlastic", PINK, collide="None")
            eye = Piece("Centres", "SmoothPlastic", YELLOW, collide="None")
            x0, y0, z0, r0 = 0.0, 0.2, 1.3, 1.4
            for i in range(9):
                a = i * 2.4 + 0.3
                up = (0.85, 0.35, 0.05)[i % 3]
                c = math.sqrt(1 - up * up)
                d = Vector((math.cos(a) * c, math.sin(a) * c, up))
                q = Vector((x0, y0, z0)) + Vector((d.x * r0 * 1.02, d.y * r0 * 1.02, d.z * r0 * 0.9))
                bloom(pink, eye, q, d + Vector((0, 0, 0.35)), 0.36, rng, cup=0.35, notch=0.66)
            return pieces[:2] + [pink, eye]
        berry = Piece("Berries", "SmoothPlastic", (214, 58, 60), collide="None")
        for i in range(8):
            a = i * 2.4
            up = (0.5, 0.15, -0.1)[i % 3]
            c = math.sqrt(1 - up * up)
            q = Vector((math.cos(a) * c * 1.42, math.sin(a) * c * 1.32, 1.0 + up * 1.2))
            for k in range(3):
                b = k / 3 * TAU + a
                at = q + Vector((math.cos(b) * 0.14, math.sin(b) * 0.14, (0.1, -0.12, 0.02)[k]))
                lathe_at(berry, frame(at, (math.cos(a), math.sin(a), 0.2)), [(0.1, -0.1), (0.15, 0.02)], seg=4, tip=0.15)
        return pieces + [berry]

    return make


def _flower_leaves():
    return Piece("Stems", LEAF, (104, 160, 70), collide="None")


def daisies():
    """Daisies and buttercups."""
    rng = rng_for("WildWildflowers1")
    green = _flower_leaves()
    white = Piece("PetalsWhite", "SmoothPlastic", WHITE, collide="None")
    gold = Piece("PetalsYellow", "SmoothPlastic", YELLOW, collide="None")
    for i, (x, y) in enumerate(spread(rng, 10, 1.35, 0.62)):
        h = rng.uniform(0.65, 1.15) * (0.7 if i % 3 == 2 else 1.0)
        top = (x + rng.uniform(-0.15, 0.15), y + rng.uniform(-0.15, 0.15), h)
        stem(green, (x, y, 0), top, rng=rng)
        tilt = (rng.uniform(-0.4, 0.4), rng.uniform(-0.1, 0.5), 1)
        if i % 3 == 2:
            bloom(gold, None, top, tilt, 0.26, rng, petals=5, cup=0.6, notch=0.7)
        else:
            bloom(white, gold, top, tilt, 0.38, rng, petals=7, cup=0.12, notch=0.78, eye=0.42)
    for x, y in spread(rng, 4, 1.2, 0.8):
        tuft(green, (x, y, 0), rng, count=4, h=(0.35, 0.6), w=0.11)
    return [green, white, gold]


def lupins():
    """Lupins: tall spikes of violet and pink."""
    rng = rng_for("WildWildflowers2")
    green = _flower_leaves()
    violet = Piece("PetalsViolet", "SmoothPlastic", VIOLET, collide="None")
    pink = Piece("PetalsPink", "SmoothPlastic", PINK, collide="None")
    for i, (x, y) in enumerate(spread(rng, 6, 1.15, 0.8)):
        h = rng.uniform(1.9, 2.6) * (1.1 if i == 0 else 0.9)
        lx, ly = rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)
        green.tube([(x, y, -0.15), (x + lx * 0.4, y + ly * 0.4, h * 0.5)], [0.09, 0.07], sides=3)
        petal = pink if i in (1, 4) else violet
        # the spike: whorls of florets, smaller toward the tip
        rings = []
        for k in range(7):
            t = k / 6
            r = 0.34 * (1 - t * 0.72) * (1.0 if k % 2 else 0.6)
            z = h * lerp(0.42, 0.96, t)
            q = lerp(0.42, 1.0, t)
            rings.append([(x + lx * q + math.cos(j / 5 * TAU + k * 0.6) * r, y + ly * q + math.sin(j / 5 * TAU + k * 0.6) * r, z) for j in range(5)])
        petal.loft(rings, tip=(x + lx, y + ly, h))
        for k in range(3):
            a = k / 3 * TAU + rng.uniform(0, 1)
            sprig(green, (x, y, 0.2), (math.cos(a), math.sin(a), 0.55), 0.9, 0.36)
    return [green, violet, pink]


def poppies():
    """Red poppies over white campion."""
    rng = rng_for("WildWildflowers3")
    green = _flower_leaves()
    red = Piece("PetalsRed", "SmoothPlastic", (226, 74, 62), collide="None")
    white = Piece("PetalsWhite", "SmoothPlastic", WHITE, collide="None")
    dark = Piece("Centres", "SmoothPlastic", (66, 48, 60), collide="None")
    for i, (x, y) in enumerate(spread(rng, 9, 1.3, 0.66)):
        big = i % 3 != 2
        h = rng.uniform(0.9, 1.4) if big else rng.uniform(0.5, 0.7)
        top = (x + rng.uniform(-0.15, 0.15), y + rng.uniform(-0.15, 0.15), h)
        stem(green, (x, y, 0), top, rng=rng)
        tilt = (rng.uniform(-0.4, 0.4), rng.uniform(0.0, 0.5), 1)
        if big:
            bloom(red, dark, top, tilt, 0.42, rng, petals=4, cup=0.55, notch=0.8, eye=0.3)
        else:
            bloom(white, None, top, tilt, 0.26, rng, petals=5, cup=0.3, notch=0.55)
    for x, y in spread(rng, 4, 1.2, 0.8):
        tuft(green, (x, y, 0), rng, count=4, h=(0.35, 0.7), w=0.11)
    return [green, red, white, dark]


def tulips():
    """Tulips in pink, yellow and white, with broad leaves."""
    rng = rng_for("WildWildflowers4")
    green = _flower_leaves()
    heads = [Piece("PetalsPink", "SmoothPlastic", PINK, collide="None"), Piece("PetalsYellow", "SmoothPlastic", YELLOW, collide="None"), Piece("PetalsWhite", "SmoothPlastic", WHITE, collide="None")]
    for i, (x, y) in enumerate(spread(rng, 8, 1.2, 0.7)):
        h = rng.uniform(1.0, 1.5)
        top = (x + rng.uniform(-0.1, 0.1), y + rng.uniform(-0.1, 0.1), h)
        stem(green, (x, y, 0), top, r=0.075, rng=rng)
        m = aim((top[0], top[1], top[2] - 0.06), (rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 1), rng.uniform(0, TAU))
        rings = []
        for r, z, r2, z2 in ((0.1, 0.0, 0.1, 0.0), (0.27, 0.16, 0.25, 0.16), (0.26, 0.44, 0.2, 0.36), (0.22, 0.66, 0.13, 0.42)):
            rings.append([tuple(m @ Vector((math.cos(k / 6 * TAU) * (r if k % 2 == 0 else r2), math.sin(k / 6 * TAU) * (r if k % 2 == 0 else r2), z if k % 2 == 0 else z2))) for k in range(6)])
        heads[i % 3].loft(rings, tip=tuple(m @ Vector((0, 0, 0.34))))
        for k in range(2):
            a = rng.uniform(0, 360)
            blade(green, (x, y, 0), a + k * 170, 0.45, h * rng.uniform(0.55, 0.75), 0.17)
    return [green, *heads]


def grass(seed):
    """Clumps of grass about 2 wide. 3 is tall, with seed heads."""

    def make():
        rng = rng_for("WildGrass", seed)
        dark = Piece("Grass", LEAF, (100, 158, 66), collide="None")
        light = Piece("GrassLight", LEAF, (142, 192, 84), collide="None")
        if seed == 1:
            for i, (x, y, n) in enumerate(((0.0, 0.0, 7), (0.5, 0.25, 5), (-0.45, -0.3, 5))):
                tuft(dark if i != 1 else light, (x, y, 0), rng, count=n, h=(0.8, 1.5) if i == 0 else (0.6, 1.0), w=0.14, lean=(0.3, 0.75), turn=i * 40)
            tuft(light, (0.1, -0.05, 0), rng, count=3, h=(1.2, 1.6), w=0.12, lean=(0.1, 0.4), turn=20)
        elif seed == 2:
            # a wide low tussock
            for i, (x, y) in enumerate(((0, 0), (0.7, 0.1), (-0.65, 0.25), (0.15, -0.6))):
                tuft(dark if i % 2 == 0 else light, (x, y, 0), rng, count=5, h=(0.45, 0.85), w=0.15, lean=(0.35, 0.7), turn=i * 50)
        else:
            straw = Piece("Seeds", "Grass", (226, 206, 128), collide="None")
            tuft(dark, (0, 0, 0), rng, count=8, h=(1.0, 1.7), w=0.13, spread_r=0.4, lean=(0.3, 0.8))
            tuft(light, (0, 0, 0), rng, count=5, h=(1.6, 2.2), w=0.12, spread_r=0.25, lean=(0.3, 0.6), turn=30)
            for i in range(5):
                a = i * 2.4
                c, s = math.cos(a), math.sin(a)
                h = rng.uniform(2.0, 2.7)
                top = (c * 0.75, s * 0.75, h)
                light.tube([(c * 0.1, s * 0.1, -0.1), (c * 0.25, s * 0.25, h * 0.55), top], [0.05, 0.045, 0.04], sides=3)
                d = Vector((c * 0.55, s * 0.55, 0.75)).normalized()
                lathe_at(straw, frame(Vector(top) - d * 0.12, d), [(0.07, 0.0), (0.15, 0.18), (0.1, 0.48)], seg=4, tip=0.72)
            return [dark, light, straw]
        return [dark, light]

    return make


def fern():
    rng = rng_for("WildFern")
    dark = Piece("Fronds", LEAF, (78, 142, 66), collide="None")
    light = Piece("FrondsLight", LEAF, (122, 178, 80), collide="None")
    for i in range(5):
        a = i / 5 * 360 + rng.uniform(-14, 14)
        frond(dark, (0, 0, 0.1), a, rng.uniform(1.9, 2.3), rng.uniform(0.75, 1.0), 0.48, rng, steps=6)
    for i in range(3):
        a = i / 3 * 360 + 40 + rng.uniform(-14, 14)
        frond(light, (0, 0, 0.2), a, rng.uniform(1.2, 1.5), rng.uniform(1.3, 1.6), 0.4, rng, steps=5)
    # two furled croziers
    for a in (70, 250):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts = [(0, 0, 0), (c * 0.15, s * 0.15, 0.8), (c * 0.3, s * 0.3, 1.35), (c * 0.6, s * 0.6, 1.45), (c * 0.66, s * 0.66, 1.2), (c * 0.45, s * 0.45, 1.12)]
        light.tube(pts, [0.1, 0.09, 0.09, 0.09, 0.08, 0.06], sides=4)
    return [dark, light]


def reeds():
    """Bulrushes for the water's edge."""
    rng = rng_for("WildReeds")
    green = Piece("Reeds", LEAF, (112, 158, 72), collide="None")
    light = Piece("ReedsLight", LEAF, (160, 192, 96), collide="None")
    brown = Piece("Heads", "Fabric", (124, 82, 52), collide="None")
    for i, (x, y) in enumerate(spread(rng, 15, 1.1, 0.42)):
        a = math.degrees(math.atan2(y, x)) + rng.uniform(-30, 30)
        blade(green if i % 3 else light, (x, y, -0.2), a, rng.uniform(0.5, 1.2), rng.uniform(2.6, 4.6), rng.uniform(0.13, 0.18))
    for i, (x, y) in enumerate(((0.1, 0.2), (0.75, -0.25), (-0.7, -0.1), (-0.15, -0.75), (0.4, 0.8))):
        h = (5.4, 4.5, 4.8, 4.0, 4.2)[i]
        lx, ly = x * 0.35, y * 0.35
        green.tube([(x, y, -0.2), (x + lx * 0.4, y + ly * 0.4, h * 0.5), (x + lx, y + ly, h + 0.6)], [0.09, 0.075, 0.04], sides=4)
        d = Vector((lx * 0.6, ly * 0.6, h * 0.5)).normalized()
        lathe_at(brown, frame(Vector((x + lx * 0.8, y + ly * 0.8, h - 0.75)), d), [(0.1, -0.06), (0.2, 0.06), (0.2, 0.86)], seg=6, tip=1.05)
    return [green, light, brown]


def mushrooms():
    """Red toadstools with a couple of buttons."""
    rng = rng_for("WildMushrooms")
    stalk_ = Piece("Stalks", "SmoothPlastic", (240, 228, 204), collide="None")
    red = Piece("Caps", "SmoothPlastic", (204, 66, 58), collide="None")
    white = Piece("Spots", "SmoothPlastic", WHITE, collide="None")
    green = Piece("Grass", LEAF, (112, 168, 72), collide="None")
    for at, h, r, ch, lean, k, seg in (((0, 0, 0), 1.1, 0.78, 0.6, (0.08, 0.06), "mid", 10), ((0.85, 0.35, 0), 0.62, 0.46, 0.42, (0.16, 0.0), "mid", 8), ((-0.7, 0.35, 0), 0.75, 0.5, 0.4, (-0.12, 0.08), "mid", 8), ((0.2, 0.85, 0), 0.34, 0.3, 0.3, (0, 0.05), "tiny", 7), ((-0.35, -0.6, 0), 0.42, 0.34, 0.32, (-0.05, -0.1), "tiny", 7)):
        m = toadstool(stalk_, red, at, h, r, ch, k, seg=seg, lean=lean, sides=5)
        if r > 0.4:
            spots(white, m, r, ch, k, rng, ((0.45, 4 if r > 0.6 else 3, 1.0), (0.9, 1, 0.9)), r * 0.2, seg=5)
    tuft(green, (0.35, -0.2, 0), rng, count=5, h=(0.35, 0.6), w=0.09, spread_r=0.3)
    tuft(green, (-0.6, -0.1, 0), rng, count=4, h=(0.3, 0.5), w=0.09, spread_r=0.25)
    return [stalk_, red, white, green]


ROCK = (152, 146, 140)
ROCK_DARK = (120, 114, 112)
MOSS_GREEN = (112, 152, 70)


def pebbles():
    rng = rng_for("WildPebbles")
    a = Piece("Pebbles", "Slate", ROCK, collide="None")
    b = Piece("PebblesDark", "Slate", ROCK_DARK, collide="None")
    for i, (x, y) in enumerate(spread(rng, 9, 1.25, 0.5)):
        s = rng.uniform(0.35, 0.75) if i < 5 else rng.uniform(0.22, 0.34)
        rock(a if i % 3 else b, (x, y, s * 0.14), (s * 1.25, s, s * 0.62), rng, n=11, rot=(0, 0, rng.uniform(0, 180)))
    return [a, b]


def boulder(seed):
    """1: one stone, 2 wide. 2: a pair with moss, 4 wide. 3: a great split one, 6 wide."""

    def make():
        rng = rng_for("WildBoulder", seed + 10)
        stone = Piece("Rock", "Slate", ROCK, collide="Hull")
        dark = Piece("RockDark", "Slate", ROCK_DARK, collide="None")
        moss = Piece("Moss", LEAF, MOSS_GREEN, collide="None")
        green = Piece("Tufts", LEAF, (126, 178, 78), collide="None")
        if seed == 1:
            line = crag(stone, (0, 0, 0), (2.7, 2.1, 1.25), rng, n=6, top=0.5, foot=0.82, lean=(0.2, -0.1))
            crag(dark, (1.05, 0.75, 0), (1.0, 0.9, 0.6), rng, n=6)
            crag(dark, (-1.1, 0.6, 0), (0.6, 0.55, 0.4), rng, n=5)
            turf(moss, line, rng, over=0.16, thick=0.3, drop=0.4, k=0.96)
            tuft(green, (0.3, 1.15, 0), rng, count=5, h=(0.4, 0.7), w=0.1)
        elif seed == 2:
            line = crag(stone, (-0.6, 0, 0), (4.0, 3.0, 2.25), rng, n=7, top=0.52, lean=(0.5, -0.2), foot=0.84)
            line2 = crag(stone, (1.75, 0.5, 0), (2.4, 2.0, 1.2), rng, n=6, top=0.52, lean=(0.2, 0.1), foot=0.84)
            crag(dark, (-2.2, 1.0, 0), (1.4, 1.2, 1.0), rng, n=6)
            crag(dark, (0.6, 1.65, 0), (0.9, 0.8, 0.6), rng, n=6)
            crag(dark, (0.4, -1.3, 0), (1.6, 1.4, 1.3), rng, n=6)
            turf(moss, line, rng, over=0.22, thick=0.4, drop=0.8, k=0.98)
            turf(moss, line2, rng, over=0.16, thick=0.3, drop=0.4, k=0.96)
            tuft(green, (1.3, 1.7, 0), rng, count=6, h=(0.5, 0.9), w=0.12)
            tuft(green, (-1.2, 1.7, 0), rng, count=5, h=(0.4, 0.8), w=0.12)
        else:
            # a great stone split by frost: two leaning halves and wedges fallen between them
            line = crag(stone, (-1.55, 0, 0), (3.8, 4.0, 3.5), rng, n=7, top=0.52, lean=(-0.7, 0.1), foot=0.86, tilt=0.08)
            line2 = crag(stone, (1.8, -0.1, 0), (3.5, 3.6, 2.6), rng, n=7, top=0.54, lean=(0.7, 0.0), foot=0.86, tilt=0.1)
            crag(dark, (0.15, 1.25, 0), (1.5, 1.4, 1.4), rng, n=6, tilt=0.25)
            crag(dark, (0.1, -0.5, 0), (1.6, 2.2, 2.3), rng, n=6)
            crag(dark, (-3.0, 1.3, 0), (1.4, 1.2, 0.9), rng, n=6)
            crag(dark, (2.9, 1.5, 0), (1.0, 0.9, 0.7), rng, n=6)
            turf(moss, line, rng, over=0.26, thick=0.4, drop=1.0, k=0.99)
            turf(moss, line2, rng, over=0.24, thick=0.4, drop=0.9, k=0.99)
            for x, y, n in ((-0.8, 2.1, 6), (1.9, 2.0, 5), (-2.4, 2.1, 5)):
                tuft(green, (x, y, 0), rng, count=n, h=(0.5, 1.0), w=0.12)
        return [stone, dark, moss, green]

    return make


def rings_end(wood, grain, m, r, seg=8):
    """The sawn end of a log on frame m (local +Z out): pale wood and two dark growth rings."""
    lathe_at(wood, m, [(r, -0.2), (r, 0.0)], seg=seg)
    for k in (0.74, 0.4):
        with put(m, grain):
            hoop(grain, [[(math.cos(j / seg * TAU) * q * r, math.sin(j / seg * TAU) * q * r, z) for j in range(seg)] for q, z in ((k, -0.05), (k, 0.045), (k - 0.12, 0.045), (k - 0.12, -0.05))])


def log():
    """A fallen, mossy log, 6 long, with shelf fungus and a leafy shoot."""
    rng = rng_for("WildLog")
    bark = Piece("Bark", "Wood", BARK, collide="Box")
    wood = Piece("Heart", "Wood", (214, 172, 118), collide="None")
    grain = Piece("Rings", "Wood", (164, 118, 74), collide="None")
    moss = Piece("Moss", LEAF, MOSS_GREEN, collide="None")
    fungus = Piece("Fungus", "SmoothPlastic", (240, 196, 118), collide="None")
    leaf = Piece("Shoots", LEAF, LEAF_LIGHT, collide="None")
    ph = rng.uniform(0, TAU)
    pts = [(-2.9, -0.15, 0.78), (-1.4, 0.05, 0.8), (0.2, 0.0, 0.76), (1.6, 0.1, 0.74), (2.9, 0.0, 0.72)]
    bark.tube(pts, [lambda a, r=r, i=i: r * (1 + 0.1 * math.cos(3 * a + ph + i * 0.5)) for i, r in enumerate((1.0, 0.92, 0.88, 0.86, 0.82))], sides=9)
    rings_end(wood, grain, frame((2.96, 0.0, 0.72), (1, -0.03, 0)), 0.68)
    rings_end(wood, grain, frame((-2.96, -0.15, 0.78), (-1, -0.05, 0)), 0.82)
    for a, b, r in (((0.9, 0.5, 1.0), (1.3, 1.1, 1.9), 0.26), ((-1.3, -0.4, 1.1), (-1.7, -0.8, 1.9), 0.22)):
        bark.tube([a, b], [r * 1.2, r], sides=6)
        d = Vector(b) - Vector(a)
        lathe_at(wood, frame(b, d), [(r * 0.72, -0.1), (r * 0.72, 0.04)], seg=6)
    moss_pad(moss, (-0.4, 0, 1.52), 2.4, 1.15, 0.26, rng, seg=10, sink=0.4)
    moss_pad(moss, (-2.1, -0.1, 1.6), 1.1, 1.0, 0.22, rng, seg=8, sink=0.35)
    for k, (x, z) in enumerate(((0.2, 0.95), (0.62, 0.66), (-0.15, 0.6), (-1.6, 0.9))):
        bracket(fungus, (x, 0.78, z), (0, 1, 0.1), 0.42 - 0.05 * k)
    for a in (-0.6, 0.2, 1.0):
        sprig(leaf, (2.0, 0.1, 1.45), (math.sin(a), 0.3, 0.9), 0.75, 0.32)
    tuft(leaf, (-2.2, 0.95, 0), rng, count=5, h=(0.4, 0.8), w=0.11)
    tuft(leaf, (1.7, 0.95, 0), rng, count=5, h=(0.4, 0.7), w=0.11)
    return [bark, wood, grain, moss, fungus, leaf]


def stump():
    """An old stump, its roots still in the ground, with a splintered edge and toadstools."""
    rng = rng_for("WildStump")
    bark = Piece("Bark", "Wood", BARK, collide="Box")
    root_ = Piece("Roots", "Wood", BARK_DARK, collide="None")
    wood = Piece("Heart", "Wood", (214, 172, 118), collide="None")
    grain = Piece("Rings", "Wood", (164, 118, 74), collide="None")
    moss = Piece("Moss", LEAF, MOSS_GREEN, collide="None")
    cap_ = Piece("Caps", "SmoothPlastic", (204, 66, 58), collide="None")
    pale = Piece("Stalks", "SmoothPlastic", (244, 232, 210), collide="None")
    n = 12
    rings = []
    for r, z in ((1.75, -0.3), (1.42, 0.5), (1.3, 1.2), (1.32, 1.62)):
        rings.append([(math.cos(k / n * TAU) * r * (1 + 0.07 * math.cos(k * 1.57 + 0.4)), math.sin(k / n * TAU) * r * (1 + 0.07 * math.cos(k * 1.57 + 0.4)), z) for k in range(n)])
    bark.loft(rings)
    # the splintered back edge, left standing when it fell
    edge = []
    for k in range(7):
        a = lerp(3.6, 5.5, k / 6)
        h = (1.7, 2.5, 2.2, 3.2, 2.6, 2.9, 1.7)[k]
        c, s = math.cos(a), math.sin(a)
        edge.append([(c * 1.3, s * 1.3, 1.3), (c * 1.3, s * 1.3, h), (c * 1.0, s * 1.0, h - 0.25), (c * 0.92, s * 0.92, 1.3)])
    bark.loft(edge)
    roots(root_, rng, 1.3, count=6, reach=1.9, rise=1.0, girth=0.46, start=0.4)
    rings_end(wood, grain, frame((0, 0.06, 1.68)), 1.1, seg=10)
    moss_pad(moss, (-1.0, 0.75, 1.5), 1.1, 0.8, 0.26, rng, seg=8, sink=0.35, axis=(-0.4, 0.3, 1))
    moss_pad(moss, (1.35, -0.5, 0.75), 0.9, 1.1, 0.22, rng, seg=8, sink=0.3, axis=(1, -0.4, 0.35))
    for at, h, r in (((1.2, 1.35, 0), 0.6, 0.42), ((1.75, 1.05, 0), 0.4, 0.3), ((0.75, 1.6, 0), 0.36, 0.26)):
        toadstool(pale, cap_, at, h, r, r * 0.8, "mid", seg=7, lean=(0.08, 0.08), sides=5, steps=2)
    return [bark, root_, wood, grain, moss, cap_, pale]


def ivy():
    """A sheet of ivy hanging down a wall: 4 wide, 6 tall. Origin: top centre, on the wall."""
    rng = rng_for("WildIvy")
    vine = Piece("Vines", "Wood", (104, 84, 58), collide="None")
    dark = Piece("IvyDark", SHADE, (62, 118, 58), collide="None")
    mid = Piece("Ivy", LEAF, (92, 152, 68), collide="None")
    light = Piece("IvyLight", LEAF, (134, 184, 84), collide="None")

    def leaf_at(piece, x, z, y, size, turn):
        # a broad ivy leaf hanging against the wall, its point down
        s, c = math.sin(turn), math.cos(turn)

        def q(u, v, d):
            return (x + u * c * size - v * s * size, y + d, z + u * s * size + v * c * size)

        # (every leaf leans its own way, so no two lie in one plane)
        lean, roll = rng.uniform(0.05, 0.3), rng.uniform(-0.25, 0.25)
        outline = [(0.0, 0.34), (0.42, 0.42), (0.5, 0.05), (0.0, -0.72), (-0.5, 0.05), (-0.42, 0.42)]
        piece.loft([[q(u, v, (lean * (0.3 - v) + roll * u) * size) for u, v in outline]], tip=q(0.0, 0.06, (0.2 + lean * 0.25) * size))

    strands = [(-1.65, 3.6), (-1.05, 5.4), (-0.35, 4.4), (0.3, 6.0), (0.95, 4.6), (1.6, 3.2)]
    for i, (x, ln) in enumerate(strands):
        sway = rng.uniform(-0.3, 0.3)
        pts = spline([(x, 0.06, 0.1), (x + sway, 0.14, -ln * 0.35), (x - sway * 0.5, 0.1, -ln * 0.7), (x + sway * 0.4, 0.12, -ln)], 5)
        vine.tube(pts, [0.09, 0.08, 0.075, 0.07, 0.06, 0.04], sides=3)
        n = int(ln * 2.5)
        for k in range(n):
            t = (k + 0.4) / n
            p = Vector(pts[min(5, int(t * 5))]).lerp(Vector(pts[min(5, int(t * 5) + 1)]), t * 5 - int(t * 5))
            side = 1 if (k + i) % 2 else -1
            size = lerp(0.9, 0.5, t) * rng.uniform(0.9, 1.1)
            piece = dark if k % 3 == 0 else (light if k % 3 == 1 and t > 0.3 else mid)
            leaf_at(piece, p.x + side * 0.24, p.z, p.y + 0.05 + 0.07 * (k % 3) + 0.02 * (i % 3), size, side * rng.uniform(0.1, 0.5))
    # the thick top where it comes over the edge
    for k in range(8):
        x = lerp(-1.9, 1.9, (k + 0.5) / 8)
        leaf_at(mid if k % 2 else dark, x + rng.uniform(-0.1, 0.1), -0.05 + rng.uniform(-0.12, 0.12), 0.24 + 0.06 * (k % 2), 0.95, rng.uniform(-0.3, 0.3))
    return [vine, dark, mid, light]


# =============================================================================== far away


def mini_round(trunk, body, top, at, r, rng, tall=1.0):
    """A cheap round tree: a trunk, a seven-lobed body and a sunlit cap (about 95 triangles)."""
    x, y, z = at
    h = r * 1.25 * tall
    trunk.tube([(x, y, z - 1.0), (x, y, z + h)], [r * 0.26, r * 0.16], sides=5)
    c = Vector((x, y, z + h + r * 0.3))
    lean = (rng.uniform(-0.1, 0.1) * r, rng.uniform(-0.1, 0.1) * r)
    n = 8
    ph = rng.uniform(0, TAU)
    vary = [rng.uniform(0.9, 1.1) for _ in range(n)]

    def ring(even, z_even, odd, z_odd, k2=1.0):
        out = []
        for k in range(n):
            a = ph + k / n * TAU
            q, zz = (even, z_even) if k % 2 == 0 else (odd, z_odd)
            out.append((c.x + lean[0] * zz + math.cos(a) * r * q * vary[k], c.y + lean[1] * zz + math.sin(a) * r * q * vary[k], c.z + zz * r))
        return out

    body.loft([ring(0.5, -0.5, 0.5, -0.5), ring(1.0, -0.42, 0.88, -0.14), ring(0.98, 0.16, 1.02, 0.1), ring(0.7, 0.7, 0.62, 0.74)], tip=(c.x + lean[0], c.y + lean[1], c.z + r * 0.95))
    top.loft([ring(1.04, 0.22, 0.86, 0.56), ring(0.66, 0.9, 0.58, 0.96)], tip=(c.x + lean[0], c.y + lean[1], c.z + r * 1.18))


def mini_pine(trunk, body, top, at, h, rng, tiers=3):
    """A cheap pine (about 90 triangles)."""
    x, y, z = at
    trunk.tube([(x, y, z - 1.0), (x, y, z + h * 0.3)], [h * 0.055, h * 0.045], sides=5)
    for i in range(tiers):
        t = i / max(1, tiers - 1)
        R = h * lerp(0.27, 0.16, t)
        z0 = z + h * lerp(0.15, 0.62, t)
        ph = rng.uniform(0, TAU)
        n = 10
        ring = [(x + math.cos(ph + k / n * TAU) * R * (1 if k % 2 == 0 else 0.66), y + math.sin(ph + k / n * TAU) * R * (1 if k % 2 == 0 else 0.66), z0 + (-0.05 * h if k % 2 == 0 else 0.03 * h)) for k in range(n)]
        (top if i == tiers - 1 else body).loft([ring], tip=(x, y, z0 + h * 0.38))


def crag(piece, at, size, rng, n=7, lean=(0.0, 0.0), top=0.6, turn=None, tilt=0.12, sink=0.15, foot=1.0):
    """A chiselled block of rock standing on `at`: big flat faces, a bevelled shoulder and a tilted top.
    `size` is (across, deep, tall); `foot` below 1 draws its base in, for a rounder boulder. Returns its
    top outline."""
    x, y, z = at
    hx, hy, h = size[0] / 2, size[1] / 2, size[2]
    ph = rng.uniform(0, TAU) if turn is None else turn
    vary = [rng.uniform(0.94, 1.12) if k % 2 == 0 else rng.uniform(0.76, 0.94) for k in range(n)]
    ang = [ph + (k + rng.uniform(-0.24, 0.24)) / n * TAU for k in range(n)]
    da = rng.uniform(0, TAU)

    def ring(k, t, jz=0.0, jr=0.0):
        out = []
        for i in range(n):
            a = ang[i]
            q = k * vary[i] * (1 + rng.uniform(-jr, jr))
            slope = math.cos(a - da) * tilt * h * t
            out.append((x + lean[0] * t + sup_(math.cos(a)) * hx * q, y + lean[1] * t + sup_(math.sin(a)) * hy * q, z + h * t + slope + (rng.uniform(-jz, jz) * h if jz else 0)))
        return out

    last = ring(top, 1.0)
    piece.loft([ring(foot, -sink), ring(1.0, 0.34, 0.1, 0.05), ring((1 + top) / 2 + 0.1, 0.8, 0.07, 0.06), last])
    return last


def sup_(c, n=2.5):
    return math.copysign(abs(c) ** (2 / n), c)


def turf(piece, outline, rng, over=0.5, thick=0.9, drop=0.8, k=1.06, dome=0.0):
    """Grass lying over the top of a rock: a rag hanging over the edge all round `outline`."""
    n = len(outline)
    cx, cy = sum(p[0] for p in outline) / n, sum(p[1] for p in outline) / n
    cz = sum(p[2] for p in outline) / n

    def ring(kk, dz, rag=0.0):
        out = []
        for i in range(n * 2):
            a, b = outline[i // 2], outline[(i // 2 + 1) % n]
            p = a if i % 2 == 0 else tuple((a[j] + b[j]) / 2 for j in range(3))
            out.append((cx + (p[0] - cx) * kk, cy + (p[1] - cy) * kk, p[2] + dz - (rng.uniform(0.3, 1.0) * rag if i % 2 else rng.uniform(0, 0.25) * rag)))
        return out

    piece.loft([ring(0.8, -0.3), ring(k, -0.2 * thick, drop), ring(k * 0.99, over * 0.4), ring(k * 0.8, over)], tip=(cx, cy, cz + over + dome))


def forest(seed):
    """A clump of simple trees on a low mound, about 30 wide."""

    def make():
        rng = rng_for("WildForest", seed + 4)
        trunk = Piece("Trunks", "Wood", BARK_DARK, collide="None")
        dark = Piece("LeavesDark", LEAF, (62, 118, 60), collide="None")
        mid = Piece("Leaves", LEAF, LEAF_MID, collide="None")
        light = Piece("LeavesLight", LEAF, LEAF_LIGHT, collide="None")
        ground = Piece("Ground", LEAF, (98, 152, 66), collide="None")
        # the mound: a low dome with an uneven edge, its skirt well under the ground
        n = 14
        edge = [rng.uniform(0.88, 1.08) for _ in range(n)]
        rings = [[(math.cos(k / n * TAU) * 15.5 * edge[k] * q, math.sin(k / n * TAU) * 13 * edge[k] * q, z) for k in range(n)] for q, z in ((1.12, -4.0), (1.0, -0.2), (0.72, 1.0))]
        ground.loft(rings, tip=(0, 0, 1.5))
        spots_ = {
            1: [(-10, 2, 3.6), (-5, -5.5, 4.0), (-3.5, 4.5, 3.4), (1, -1, 4.4), (5.5, -6, 3.6), (6, 4.5, 4.0), (11, -1, 3.6), (0.5, 8.5, 3.0), (-9.5, -4.5, "p", 13.0), (9.5, -7.5, "p", 12.0), (2.5, 5.0, "p", 11.0)],
            2: [(-9.5, -2, "p", 15.0), (-5, 4, "p", 17.0), (-3, -6, "p", 13.5), (0.5, 0, "p", 19.0), (5, -5.5, "p", 15.0), (5.5, 4.5, "p", 16.5), (10, 0.5, "p", 13.0), (-10, 5, 3.0), (1, 8, 2.8), (10.5, -6.5, 2.8), (-9, -7, 2.8)],
            3: [(-9.5, 0.5, 4.2), (-4, -5.5, 3.8), (-2.5, 4.5, 4.4), (3.5, 0.0, 4.8), (9, -4.0, 4.0), (9, 5.0, 3.6), (2.5, 8.5, 3.0), (-8.5, 7, "p", 11.5), (3.0, -7.5, "p", 13.0)],
        }[seed]
        for i, s in enumerate(spots_):
            x, y = s[0], s[1]
            z = 1.2 * max(0.0, 1 - math.hypot(x / 15, y / 12.5)) + 0.1
            if s[2] == "p":
                mini_pine(trunk, dark, mid, (x, y, z), s[3], rng, tiers=3)
            else:
                mini_round(trunk, dark if i % 3 == 0 else mid, mid if i % 3 == 0 else light, (x, y, z), s[2], rng, tall=rng.uniform(0.9, 1.25))
        # undergrowth between the trunks, so the clump has no daylight under it
        for x, y, r in ((-7, 8.0, 2.2), (6.5, 8.6, 1.9), (-12.6, 2.5, 2.0), (12.8, 2.0, 1.9), (0.5, -9, 2.1), (-1.5, 1.6, 2.4)):
            puff(dark if r < 2.15 else mid, (x, y, 0.8), r, rng, lobes=4, flat=0.8, rows=2)
        return [trunk, dark, mid, light, ground]

    return make


def outcrop(seed):
    """Rock outcrops with grassy ledges. 1: a long low one, 34 wide. 2: a stack, 22 wide and 20 tall.
    3: an arch of rock, 40 wide."""

    def make():
        rng = rng_for("WildOutcrop", seed + 2)
        rock_ = Piece("Rock", "Slate", ROCK, collide="None")
        dark = Piece("RockDark", "Slate", ROCK_DARK, collide="None")
        grass_ = Piece("Turf", LEAF, (106, 160, 68), collide="None")
        trunk = Piece("Trunks", "Wood", BARK_DARK, collide="None")
        pines = Piece("Pines", LEAF, (58, 122, 80), collide="None")
        pines2 = Piece("PinesLight", LEAF, (96, 156, 92), collide="None")

        def ledge(at, size, piece=None, n=8, grass=True, over=0.6, **kw):
            line = crag(piece or rock_, at, size, rng, n=n, **kw)
            if grass:
                turf(grass_, line, rng, over=over, drop=size[2] * 0.12 + 0.5)
            return line

        def buttress(spots_):
            for x, y, w, d, h, piece, cap_ in spots_:
                line = crag(piece, (x, y, -2.5), (w, d, h + 2.5), rng, n=5, top=0.62, tilt=0.1)
                if cap_:
                    turf(grass_, line, rng, over=0.4, drop=0.9)

        if seed == 1:
            ledge((-9, 0.5, -3), (18, 12, 8.5), dark, n=8, top=0.82)
            ledge((4, 0, -3), (20, 13, 11.5), rock_, n=8, top=0.78)
            ledge((13.5, 1.5, -3), (11, 10, 7.0), dark, n=7, top=0.8)
            ledge((2, -1.5, 6.0), (13, 8.5, 7.0), dark, n=7, top=0.76, tilt=0.08)
            ledge((-10.5, -1, 3.5), (8.5, 6, 5.0), rock_, n=6, top=0.75)
            ledge((4.5, -1.5, 11.5), (6.5, 5.5, 4.2), rock_, n=6, top=0.7)
            buttress([(-3.8, 5.6, 5.0, 4.0, 6.4, rock_, True), (0.8, 6.8, 3.6, 3.0, 4.2, dark, False), (7.5, 6.2, 4.6, 3.6, 6.8, dark, True), (-13.0, 5.6, 4.4, 3.4, 3.8, rock_, False), (-4.5, 2.6, 4.0, 3.4, 9.2, dark, False)])
            for x, y, z, sx, h in ((-15, 6, -1, 4, 3.4), (-1.5, 7.5, -1, 4.5, 4.0), (9, 8, -1, 3.6, 3.0), (17.5, 5, -1, 3.2, 2.8)):
                crag(rock_, (x, y, z), (sx, sx * 0.85, h), rng, n=6)
            trees = [(-13, 1.0, 5.3, 8.5), (8.2, 1.5, 8.4, 9.5), (-1.5, -1.0, 12.8, 8.0), (14.5, 1.0, 4.0, 7.0)]
        elif seed == 2:
            ledge((0, 0, -3), (22, 17, 9.0), dark, n=8, top=0.8)
            ledge((1.0, -1.0, 4.5), (16, 12, 8.0), rock_, n=7, top=0.78)
            ledge((-0.5, -1.5, 10.5), (11, 9, 7.0), dark, n=7, top=0.74)
            ledge((0.8, -1.5, 15.8), (7, 6, 5.0), rock_, n=6, top=0.66, over=0.5)
            ledge((-8.5, 3.0, -2), (8, 7, 9.0), rock_, n=6, top=0.72)
            buttress([(2.6, 6.8, 5.0, 4.4, 5.4, rock_, True), (8.6, 3.6, 5.2, 4.4, 7.4, rock_, True), (-2.4, 3.8, 4.4, 4.0, 10.4, dark, False)])
            for x, y, z, sx, h in ((7.5, 8, -1, 5.0, 4.5), (-2, 9.5, -1, 4.0, 3.4), (11.5, 2, -1, 4.0, 3.6)):
                crag(rock_, (x, y, z), (sx, sx * 0.85, h), rng, n=6)
            trees = [(6.5, 2.0, 5.2, 9.0), (-4.6, 2.2, 11.2, 8.0), (5.2, 0.4, 11.6, 7.0)]
        else:
            # two piers joined by a span
            ledge((-13, 0, -3), (14, 12, 12.0), dark, n=7, top=0.82)
            ledge((-12, -0.5, 7.0), (11, 9, 9.0), rock_, n=7, top=0.82, lean=(1.6, 0))
            ledge((12.5, 0, -3), (13, 12, 13.0), rock_, n=7, top=0.8)
            ledge((11.5, 0, 8.0), (10, 9, 8.0), dark, n=7, top=0.84, lean=(-1.4, 0))
            buttress([(-9.6, 4.6, 5.0, 4.0, 6.0, rock_, True), (-16.5, 4.2, 5.0, 4.0, 7.4, rock_, True), (9.6, 4.4, 4.6, 3.8, 7.6, dark, True), (15.6, 4.6, 4.6, 3.8, 5.0, dark, False)])
            rings = []
            for k in range(7):
                t = k / 6
                x = lerp(-10.5, 9.8, t)
                z = 13.4 + math.sin(t * math.pi) * 3.4
                hh = 2.6 + abs(t - 0.5) * 1.6
                w = 3.6 + abs(t - 0.5) * 1.6
                j = [rng.uniform(0.88, 1.1) for _ in range(7)]
                rings.append([(x, math.cos(a) * w * j[i], z + math.sin(a) * hh * j[i]) for i, a in enumerate([q / 7 * TAU + 0.4 for q in range(7)])])
            rock_.loft(rings)
            path = []
            for k in range(8):
                t = k / 7
                x = lerp(-9.0, 8.6, t)
                z = 13.4 + math.sin((x + 10.5) / 20.3 * math.pi) * 3.4 + 2.2
                w = 3.0
                path.append([(x, -w * 1.2, z - 1.4), (x, -w * 0.9, z + 0.9), (x, 0, z + 1.4 + 0.2 * (k % 2)), (x, w * 0.9, z + 0.9), (x, w * 1.22, z - 0.9 - 0.9 * (k % 2)), (x, 0, z - 1.0)])
            grass_.loft(path)
            for x, y, z, sx, h in ((-19, 5, -1, 4.5, 4.0), (-6, 6, -1, 3.8, 3.0), (6, 6.5, -1, 4.0, 3.6), (19, 4.5, -1, 4.0, 3.4), (0.5, 2.0, -1, 3.0, 2.0)):
                crag(dark, (x, y, z), (sx, sx * 0.85, h), rng, n=6)
            trees = [(-13.5, 0, 15.9, 8.5), (13.5, 0.5, 15.6, 7.5), (-16.5, 3.0, 8.0, 7.0), (2.0, 0.0, 18.8, 6.0)]
        for x, y, z, h in trees:
            mini_pine(trunk, pines, pines2, (x, y, z), h, rng)
        return [rock_, dark, grass_, trunk, pines, pines2]

    return make


def wall_at(at, out):
    """A frame on a wall: local +Y points out of it, +Z up."""
    return facing(at, out)


def round_arch(w, h, n=4, z0=0.0):
    """An outline (X/Z) of a round-headed opening w wide and h tall standing on z0."""
    r = w / 2
    pts = [(-r, z0), (r, z0)]
    for k in range(n + 1):
        a = k / n * math.pi
        pts.append((math.cos(a) * r, z0 + h - r + math.sin(a) * r))
    return pts


def window(frame_, pane, m, w, h, depth=0.3, sill=True, bars=True, head="round"):
    """A framed window on a wall frame m (its sill's middle at the origin)."""
    out = round_arch(w + 0.7, h + 0.5) if head == "round" else rect(-w / 2 - 0.35, w / 2 + 0.35, -0.15, h + 0.35)
    inn = round_arch(w, h) if head == "round" else rect(-w / 2, w / 2, 0, h)
    with put(m, frame_, pane):
        slab(frame_, [(x, z) for x, z in out], -0.5, depth)
        slab(pane, [(x, z + (0.15 if head == "round" else 0.0)) for x, z in inn], 0.0, depth + 0.06)
        if bars:
            frame_.box((0.18, 0.2, h + 0.1), at=(0, depth + 0.05, h / 2))
            frame_.box((w + 0.16, 0.22, 0.18), at=(0, depth + 0.05, h * 0.5))
        if sill:
            frame_.box((w + 1.1, 0.5, 0.3), at=(0, depth + 0.1, -0.1))


def windmill_base():
    """What the mill stands on where the hill's too steep for it: a tall stone drum with a paved top, a low wall
    round it, buttresses, and stairs down the front (+Y). Its top is z = 0."""
    stone = Piece("Stone", "Cobblestone", STONE, collide="None")
    trim = Piece("Trim", "Limestone", LIMESTONE, collide="None")
    pave = Piece("Paving", "Slate", (168, 160, 148), collide="None")
    timber = Piece("Timber", "Wood", OAK, collide="None")
    gold = Piece("Gold", "Metal", GOLD, collide="None", variant="Gold")
    glow = Piece("Glow", "Neon", (255, 214, 130), collide="None", neon_light={"range": 14, "brightness": 0.8})
    N = 12
    OFF = math.pi / N

    def ring_(r, z):
        return [(math.cos(OFF + k / N * TAU) * r, math.sin(OFF + k / N * TAU) * r, z) for k in range(N)]

    # the drum, battered outward as it goes down
    stone.loft([ring_(14.6, -17), ring_(13.6, -11), ring_(12.7, -5), ring_(12.2, -0.9)])
    trim.loft([ring_(12.75, -5.5), ring_(12.95, -5.2), ring_(12.95, -4.8), ring_(12.75, -4.5)])
    trim.loft([ring_(12.2, -1.0), ring_(12.75, -0.75), ring_(12.75, -0.1), ring_(12.5, 0.06)])
    pave.loft([ring_(12.3, -0.1), ring_(12.0, 0.1)], tip=(0, 0, 0.12))
    # buttresses
    for k in range(N):
        a = OFF + k / N * TAU
        d = (math.cos(a), math.sin(a))
        if d[1] > 0.8:
            continue
        if k % 2 == 0:
            for (z0, z1, r0, r1, w) in ((-17, -6.4, 16.2, 14.1, 1.5), (-6.4, -2.2, 13.9, 12.9, 1.3)):
                t = (-d[1], d[0])
                rows = []
                for z, r in ((z0, r0), (z1, r1)):
                    rows.append([(d[0] * (r - 2.6) + t[0] * w, d[1] * (r - 2.6) + t[1] * w, z), (d[0] * r + t[0] * w, d[1] * r + t[1] * w, z), (d[0] * r - t[0] * w, d[1] * r - t[1] * w, z), (d[0] * (r - 2.6) - t[0] * w, d[1] * (r - 2.6) - t[1] * w, z)])
                stone.loft(rows)
    # a low wall round the top, open at the stairs
    for k in range(N):
        a0, a1 = OFF + k / N * TAU, OFF + (k + 1) / N * TAU
        mid = (a0 + a1) / 2
        if math.sin(mid) > 0.94:
            continue
        m = (math.cos(mid) * 11.55, math.sin(mid) * 11.55)
        length = 2 * 11.95 * math.sin(math.pi / N) - 0.5
        rot = (0, 0, math.degrees(mid) + 90)
        stone.box((length, 0.8, 1.2), at=(m[0], m[1], 0.66), rot=rot)
        trim.box((length + 0.2, 1.1, 0.3), at=(m[0], m[1], 1.38), rot=rot)
    for k in range(N):
        a = OFF + k / N * TAU
        p_ = (math.cos(a) * 11.85, math.sin(a) * 11.85)
        trim.cyl(0.75, 0.68, 1.9, at=(p_[0], p_[1], 0.98), segments=8)
        trim.cyl(0.85, 0.6, 0.35, at=(p_[0], p_[1], 2.05), segments=8)
    # stairs down the front, with cheeks either side
    steps = 17
    for i in range(steps):
        z = -0.9 * i
        y = 11.6 + 1.15 * i
        pave.box((5.6 + 0.012 * i, 1.5, 0.34), at=(0, y + 0.55, z - 0.17 - 0.45))
        stone.box((5.5, 1.25, 3.0), at=(0, y + 0.5, z - 2.3))
    for s_ in (-1, 1):
        rows = []
        for (y, z) in ((10.9, 0.5), (11.9, 0.5), (31.4, -14.9)):
            rows.append([(s_ * 2.8, y, z - 5.5), (s_ * 3.7, y, z - 5.5), (s_ * 3.7, y, z + 0.5), (s_ * 2.8, y, z + 0.5)])
        stone.loft(rows)
        cap = []
        for (y, z) in ((10.8, 1.0), (11.95, 1.0), (31.5, -14.4)):
            cap.append([(s_ * 2.65, y, z), (s_ * 3.85, y, z), (s_ * 3.85, y, z + 0.28), (s_ * 2.65, y, z + 0.28)])
        trim.loft(cap)
        # lanterns at the top of the stairs
        timber.box((0.34, 0.34, 3.4), at=(s_ * 3.25, 11.3, 2.9))
        gold.box((0.9, 0.9, 0.16), at=(s_ * 3.25, 11.3, 4.64))
        glow.box((0.6, 0.6, 0.8), at=(s_ * 3.25, 11.3, 5.12))
        gold.cyl(0.62, 0.1, 0.5, at=(s_ * 3.25, 11.3, 5.78), segments=6)
    trim.bevel(0.05)
    return [stone, trim, pave, timber, gold, glow]


def windmill():
    """A plaster mill on a stone base, 40 tall to the top of its sails. "Sails" and "SailCloth" are both
    centred on POINTS Hub and spin about the model's front axis (+Y)."""
    rng = rng_for("WildWindmill")
    stone = Piece("Stone", "Cobblestone", STONE, collide="None")
    trim = Piece("Trim", "Limestone", LIMESTONE, collide="None")
    plaster = Piece("Plaster", "Plaster", PLASTER, collide="None")
    timber = Piece("Timber", "Wood", OAK, collide="None")
    plank = Piece("Planks", "WoodPlanks", HONEY, collide="None")
    roof = Piece("Roof", "RoofShingles", NAVY, collide="None")
    red = Piece("Shutters", "Wood", RED, collide="None")
    pane = Piece("Windows", "Glass", GLASS, collide="None")
    gold = Piece("Gold", "Metal", GOLD, collide="None", variant="Gold")
    sack = Piece("Sacks", "Fabric", CREAM, collide="None")
    sails = Piece("Sails", "Wood", WEATHERED, collide="None")
    cloth = Piece("SailCloth", "Fabric", (246, 238, 220), collide="None")
    grass_ = Piece("Mound", LEAF, (106, 160, 68), collide="None")
    A0 = math.pi / 8

    def octa(r, z):
        return [(math.cos(A0 + k / 8 * TAU) * r, math.sin(A0 + k / 8 * TAU) * r, z) for k in range(8)]

    def face(k):  # the middle of side k: direction
        a = (k + 1) / 8 * TAU
        return math.cos(a), math.sin(a)

    n = 12
    grass_.loft([[(math.cos(k / n * TAU) * r * (1 + 0.06 * math.cos(k * 2.3)), math.sin(k / n * TAU) * r, z) for k in range(n)] for r, z in ((14.5, -4), (12.5, 0.0), (10.4, 1.0))], tip=(0, 0, 1.2))
    stone.loft([octa(8.6, -0.5), octa(8.2, 2.6), octa(7.5, 2.6), octa(7.1, 5.0)])
    trim.loft([octa(8.5, 2.3), octa(8.5, 2.75), octa(8.0, 2.95)])
    R0, R1, Z0, Z1 = 6.8, 4.7, 4.6, 24.4

    def R(z):
        return lerp(R0, R1, (z - Z0) / (Z1 - Z0))

    plaster.loft([octa(R0, Z0), octa(R1, Z1)])
    trim.loft([octa(7.35, 4.7), octa(7.35, 5.25), octa(6.9, 5.45)])
    for k in range(8):
        a = A0 + k / 8 * TAU
        c, s = math.cos(a), math.sin(a)
        timber.tube([(c * (R(5.2) + 0.02), s * (R(5.2) + 0.02), 5.2), (c * (R1 + 0.02), s * (R1 + 0.02), Z1)], [0.34, 0.28], sides=4)
    for z in (12.6, 18.6):
        r = R(z)
        timber.loft([octa(r + 0.16, z - 0.25), octa(r + 0.14, z + 0.25)])
    # crossed braces on the back and side faces
    for k in (0, 2, 4, 5, 6, 7):
        fx, fy = face(k)
        tx, ty = -fy, fx
        for z0, z1, flip in ((12.8, 18.4, 1), (18.8, 24.2, -1)):
            ap0, ap1 = R(z0) * math.cos(math.pi / 8) + 0.05, R(z1) * math.cos(math.pi / 8) + 0.05
            h0, h1 = R(z0) * math.sin(math.pi / 8) * 0.9 * flip, R(z1) * math.sin(math.pi / 8) * 0.9 * flip
            timber.tube([(fx * ap0 - tx * h0, fy * ap0 - ty * h0, z0), (fx * ap1 + tx * h1, fy * ap1 + ty * h1, z1)], [0.24, 0.24], sides=4)
    # the gallery
    plank.loft([octa(9.6, 8.6), octa(9.6, 9.0)])
    timber.loft([octa(9.2, 8.2), octa(9.2, 8.65)])
    for k in range(8):
        a = A0 + k / 8 * TAU
        c, s = math.cos(a), math.sin(a)
        timber.box((0.4, 0.4, 2.2), at=(c * 9.15, s * 9.15, 10.0), rot=(0, 0, math.degrees(a)))
        b = A0 + (k + 1) / 8 * TAU
        for z in (10.9, 9.9):
            timber.tube([(c * 9.15, s * 9.15, z), (math.cos(b) * 9.15, math.sin(b) * 9.15, z)], [0.15, 0.15], sides=4)
        timber.tube([(c * (R(5.8)), s * (R(5.8)), 5.6), (c * 9.0, s * 9.0, 8.4)], [0.28, 0.26], sides=4)
    # door, steps and sacks at the front (+Y)
    ap = math.cos(math.pi / 8)
    m = wall_at((0, R(5.0) * ap - 0.1, 1.2), (0, 1, 0))
    with put(m, timber, red, trim, gold):
        slab(trim, round_arch(4.4, 6.9, n=5), -1.2, 0.75)
        slab(timber, round_arch(3.6, 6.3, n=5), -1.0, 0.95)
        slab(red, round_arch(3.0, 5.8, n=5), -1.0, 1.1)
        timber.box((0.14, 0.16, 5.6), at=(0, 1.1, 2.8))
        gold.ball(0.22, at=(0.45, 1.2, 2.6), subdiv=1)
    for k, top in enumerate((2.72, 2.1, 1.48)):
        trim.box((5.2 + k * 0.7, 2.4, 2.4), at=(0, 7.6 + k * 1.15, top - 1.2))
    for x, y, k in ((4.4, 8.6, 1.0), (5.5, 8.1, 0.85), (4.9, 9.6, 0.75)):
        lathe(sack, [(0.85 * k, 0.0), (1.0 * k, 0.8 * k), (0.6 * k, 1.5 * k), (0.28 * k, 1.75 * k), (0.5 * k, 2.1 * k)], at=(x, y, 0.75), seg=7)
    for k, z in ((1, 14.2), (1, 20.4), (3, 13.8), (7, 14.2), (5, 20.0), (3, 20.2)):
        fx, fy = face(k)
        m = wall_at((fx * R(z) * ap, fy * R(z) * ap, z), (fx, fy, 0.11))
        window(timber, pane, m, 1.7, 2.5)
        with put(m, red):
            for s in (-1, 1):
                cbox(red, (0.95, 0.22, 2.4), at=(s * 1.62, 0.24, 1.2), c=0.06)
    # the cap: a ship's-keel roof over a timber ring
    timber.loft([octa(5.3, 24.0), octa(5.5, 24.9), octa(5.0, 25.2)])
    roof.loft([octa(5.9, 24.7), octa(6.0, 25.3), octa(5.3, 27.2), octa(4.1, 29.6), octa(2.2, 31.8), octa(0.9, 32.8)])
    lathe(gold, [(0.35, 32.6), (0.5, 33.2), (0.2, 33.6), (0.14, 35.0)], seg=6, tip=35.6)
    gold.poly([(-1.2, -0.25), (0.9, -0.25), (1.5, 0.15), (0.9, 0.55), (-1.2, 0.55), (-0.7, 0.15)], 0.16, at=(0, 0.08, 34.1), rot=(90, 0, 20))
    # the windshaft, coming out of a dormer in the cap
    HUB = (0.0, 8.0, 27.4)
    m = T(0, 0, 0)
    roof.loft([[(x, 2.0, z) for x, z in ((-2.0, 25.4), (2.0, 25.4), (2.0, 28.2), (0, 30.4), (-2.0, 28.2))], [(x, 6.1, z) for x, z in ((-2.0, 25.4), (2.0, 25.4), (2.0, 28.2), (0, 30.4), (-2.0, 28.2))]])
    slab(plank, [(-1.65, 25.5), (1.65, 25.5), (1.65, 28.0), (0, 29.8), (-1.65, 28.0)], 5.6, 6.2)
    timber.cyl(0.75, 0.65, 4.2, at=(0, 4.2, HUB[2]), rot=(-90, 0, 0), segments=8)
    lathe(gold, [(0.95, -0.2), (0.85, 0.35), (0.3, 0.8)], at=(0, HUB[1] + 0.5, HUB[2]), rot=(-90, 0, 0), seg=8, tip=1.0)
    # four sails, each the same turned a quarter
    for q in range(4):
        with put(T(*HUB, rot=(0, q * 90 + 12, 0)), sails, cloth):
            sails.loft([[(-0.42, -0.3, 0.0), (0.42, -0.3, 0.0), (0.42, 0.3, 0.0), (-0.42, 0.3, 0.0)], [(-0.2, -0.18, 13.3), (0.2, -0.18, 13.3), (0.2, 0.18, 13.3), (-0.2, 0.18, 13.3)]])
            for x in (1.5, 2.7):
                sails.box((0.16, 0.16, 10.2), at=(x, -0.08, 8.0))
            for k in range(6):
                z = 2.95 + k * 2.02
                sails.box((3.5 if k in (0, 5) else 2.9, 0.2, 0.2), at=(1.15 if k in (0, 5) else 1.3, -0.04, z))
            # the cloth bellies out between the bars
            rings = []
            for k in range(6):
                z = 3.15 + k * 1.93
                belly = 0.22 if k % 2 else 0.06
                w1 = 2.6 if k < 5 else 2.3
                rings.append([(0.36, 0.12, z), (0.4 + w1 * 0.5, 0.2 + belly, z), (0.3 + w1, 0.14, z), (0.4 + w1 * 0.5, 0.09, z)])
            cloth.loft(rings)
    lathe(sails, [(0.9, -0.45), (1.05, -0.3), (1.05, 0.3), (0.85, 0.5)], at=HUB, rot=(-90, 0, 0), seg=8)
    return [stone, trim, plaster, timber, plank, roof, red, pane, gold, sack, sails, cloth, grass_]


def fence_run(piece, a, b, posts=None, h=1.9, r=0.2):
    """A two-rail fence from a to b on the ground."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    n = posts or max(2, round((b - a).length / 5) + 1)
    turn = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
    for i in range(n):
        p = a.lerp(b, i / (n - 1))
        piece.box((0.42, 0.42, h + 0.7), at=(p.x, p.y, h / 2 - 0.05), rot=(0, 0, turn), taper=(0.75, 0.75))
    mid = (a + b) / 2
    for z in (h * 0.42, h * 0.82):
        piece.box(((b - a).length, 0.2, 0.28), at=(mid.x, mid.y, z), rot=(0, 0, turn))


def gable(piece, w, d, z0, rise, eave=0.8, thick=0.5, at=(0, 0), along_x=True, lift=0.0):
    """A pitched roof: a solid ridge with overhanging eaves, its ridge along X (or Y)."""
    hw, hd = w / 2, d / 2 + eave
    prof = [(-hd, z0 - eave * rise / (d / 2)), (0, z0 + rise), (hd, z0 - eave * rise / (d / 2)), (hd, z0 - eave * rise / (d / 2) + thick), (0, z0 + rise + thick * 1.2), (-hd, z0 - eave * rise / (d / 2) + thick)]
    x0, x1 = -hw, hw

    def P(x, y, z):
        return (at[0] + x, at[1] + y, z) if along_x else (at[0] - y, at[1] + x, z)

    piece.loft([[P(x, y, z) for y, z in prof] for x in (x0, x1)])


def gabled_body(piece, w, d, z0, h, rise, at=(0, 0), along_x=True):
    """The walls under a pitched roof, gable ends and all."""
    hw, hd = w / 2, d / 2

    def P(x, y, z):
        return (at[0] + x, at[1] + y, z) if along_x else (at[0] - y, at[1] + x, z)

    prof = [(-hd, z0), (hd, z0), (hd, z0 + h), (0, z0 + h + rise), (-hd, z0 + h)]
    piece.loft([[P(x, y, z) for y, z in prof] for x in (-hw, hw)])


def farm():
    """A cottage, a red barn and their fields: 60 x 50. The yard is at the front (+Y)."""
    rng = rng_for("WildFarm")
    grass_ = Piece("Grass", LEAF, (112, 166, 70), collide="None")
    dirt = Piece("Dirt", "Ground", DIRT, collide="None")
    soil = Piece("Soil", "Ground", (112, 82, 58), collide="None")
    crop = Piece("Crops", LEAF, (104, 168, 72), collide="None")
    wheat = Piece("Wheat", "Grass", (232, 200, 104), collide="None")
    orange = Piece("Pumpkins", "SmoothPlastic", (236, 140, 60), collide="None")
    plaster = Piece("Plaster", "Plaster", PLASTER, collide="None")
    stone = Piece("Stone", "Cobblestone", STONE, collide="None")
    timber = Piece("Timber", "Wood", OAK, collide="None")
    barn = Piece("Barn", "WoodPlanks", (186, 70, 58), collide="None")
    white = Piece("BarnTrim", "Wood", (240, 230, 214), collide="None")
    thatch = Piece("Thatch", "Grass", (214, 176, 96), collide="None")
    roof = Piece("BarnRoof", "RoofShingles", (92, 84, 96), collide="None")
    pane = Piece("Windows", "Neon", LIT, collide="None")
    fence_ = Piece("Fences", "Wood", WEATHERED, collide="None")
    hay = Piece("Hay", "Grass", STRAW, collide="None")
    gold = Piece("Vane", "Metal", GOLD, collide="None", variant="Gold")
    # ground: one slab with bevelled, uneven edges
    edge = [(-30, -25), (-10, -26), (12, -25), (30, -25.5), (31, -8), (30, 10), (30.5, 25), (10, 26), (-12, 25), (-30, 25.5), (-31, 8), (-30, -10)]
    grass_.loft([[(x * 1.08, y * 1.08, -4.0) for x, y in edge], [(x, y, -0.2) for x, y in edge], [(x * 0.97, y * 0.97, 0.15) for x, y in edge]])
    # the lane and yard
    yard = [(-3.5, 25.2), (4.0, 25.2), (4.6, 20.5), (10, 18.0), (21, 16.8), (21.5, 13.2), (12.0, 11.0), (10.6, 3.0), (9, -1.5), (2, -3), (-6, -0.5), (-13, 3), (-12.5, 9), (-5, 13), (-3.4, 18)]
    plate(dirt, yard, -0.5, 0.26, c=0.2)
    # the fields: ploughed ridges with rows of plants
    for x0, x1, y0, y1, kind in ((-28, -3, -23, -6, "wheat"), (1, 28, -23, -6, "greens"), (15.5, 28, 18.4, 23.2, "pumpkin")):
        plate(soil, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], -0.5, 0.3, c=0.15)
        rows = int((y1 - y0) / 2.4)
        for i in range(rows):
            y = y0 + (i + 0.5) * (y1 - y0) / rows
            soil.loft([[(x, y - 0.8, 0.2), (x, y + 0.8, 0.2), (x, y + 0.3, 0.7), (x, y - 0.3, 0.7)] for x in (x0 + 0.8, x1 - 0.8)])
            if kind == "wheat":
                # a ragged hedge of wheat per row
                seg = 8
                ring = []
                for k in range(seg + 1):
                    x = lerp(x0 + 1.0, x1 - 1.0, k / seg)
                    h = rng.uniform(1.9, 2.5) + (0.35 if k % 2 else 0)
                    ring.append([(x, y - 0.7, 0.5), (x, y + 0.7, 0.5), (x, y + 0.45, h), (x, y - 0.45, h + 0.15)])
                if i < rows - 1:
                    wheat.loft(ring)
            else:
                count = int((x1 - x0) / (2.9 if kind == "greens" else 3.2))
                for k in range(count):
                    x = lerp(x0 + 1.6, x1 - 1.6, k / max(1, count - 1)) + rng.uniform(-0.2, 0.2)
                    r = rng.uniform(1.05, 1.3)
                    ph = rng.uniform(0, TAU)
                    crop.loft([[(x + math.cos(ph + j / 6 * TAU) * r * (1 if j % 2 else 0.7), y + math.sin(ph + j / 6 * TAU) * r * 0.9 * (1 if j % 2 else 0.7), 0.55 + (0.7 if j % 2 else 0.0)) for j in range(6)]], tip=(x, y, 1.75 if kind == "greens" else 1.05))
                    if kind == "pumpkin" and k % 2 == 0:
                        lathe(orange, [(0.3, 0.0), (0.72, 0.45), (0.5, 0.95)], at=(x + 0.5, y + 0.2, 0.5), seg=6, tip=0.9)
    # the cottage (front +Y): stone base, plaster, timber frame, a deep thatch
    cx, cy = -20.0, 11.0
    stone.box((13.4, 10.0, 1.6), at=(cx, cy, 0.5))
    gabled_body(plaster, 13.0, 9.6, 0.8, 4.6, 4.8, at=(cx, cy))
    for x in (-6.4, -2.2, 2.2, 6.4):
        for y in (-4.75, 4.75):
            timber.box((0.5, 0.4, 4.4), at=(cx + x, cy + y, 3.4))
    for y in (-4.78, 4.78):
        timber.box((13.3, 0.4, 0.5), at=(cx, cy + y, 5.1))
    for x in (-6.42, 6.42):
        timber.box((0.4, 9.7, 0.5), at=(cx + x, cy, 5.15))
        for s in (-1, 1):
            timber.tube([(cx + x, cy + s * 0.2, 5.3), (cx + x, cy + s * 2.6, 7.3)], [0.22, 0.22], sides=4)
        timber.box((0.4, 0.45, 4.6), at=(cx + x, cy, 7.4))
    gable(thatch, 15.2, 9.8, 5.5, 4.9, eave=1.5, thick=1.1, at=(cx, cy))
    thatch.loft([[(cx + x, cy - 1.3, 10.6), (cx + x, cy + 1.3, 10.6), (cx + x, cy + 0.5, 12.15), (cx + x, cy - 0.5, 12.15)] for x in (-7.9, 7.9)])
    with put(wall_at((cx + 0.0, cy + 4.75, 0.9), (0, 1, 0)), timber, fence_):
        slab(timber, round_arch(2.6, 4.3), -0.3, 0.35)
        slab(fence_, round_arch(2.0, 3.8), -0.3, 0.5)
    for x in (-4.3, 4.3):
        window(timber, pane, wall_at((cx + x, cy + 4.8, 2.3), (0, 1, 0)), 1.7, 1.6, head="flat")
    window(timber, pane, wall_at((cx + 6.5, cy + 2.3, 2.3), (1, 0, 0)), 1.6, 1.6, head="flat")
    stone.loft([[(cx - 5 + x * 1.0, cy - 1.5 + y, 0.0) for x, y in ((-1.2, -1.1), (1.2, -1.1), (1.2, 1.1), (-1.2, 1.1))], [(cx - 5 + x * 0.8, cy - 1.5 + y * 0.8, 13.4) for x, y in ((-1.2, -1.1), (1.2, -1.1), (1.2, 1.1), (-1.2, 1.1))]])
    stone.box((2.5, 2.3, 0.6), at=(cx - 5, cy - 1.5, 13.4))
    # the barn, its doors to the front: gambrel roof, white trim, a louvred cupola
    with put(T(18.5, 5.0, 0, rot=(0, 0, -90)), stone, barn, roof, white, timber, gold):
        bx, by = 0.0, 0.0
        stone.box((15.6, 13.6, 1.4), at=(bx, by, 0.3))
        prof = [(-6.4, 0.7), (6.4, 0.7), (6.4, 7.0), (4.2, 11.0), (0, 13.2), (-4.2, 11.0), (-6.4, 7.0)]
        barn.loft([[(bx + x, by + y, z) for y, z in prof] for x in (-7.4, 7.4)])
        rp = [(-7.3, 5.9), (-4.4, 11.3), (0, 13.7), (4.4, 11.3), (7.3, 5.9), (6.9, 5.6)]
        out_ = [(-7.4, 6.2), (-4.6, 11.7), (0, 14.3), (4.6, 11.7), (7.4, 6.2), (6.75, 6.0), (4.1, 11.05), (0, 13.25), (-4.1, 11.05), (-6.75, 6.0)]
        roof.loft([[(bx + x, by + y, z) for y, z in out_] for x in (-8.4, 8.4)])
        for x in (-7.5, 7.5):
            s = 1 if x > 0 else -1
            for y in (-6.3, 6.3):
                white.box((0.4, 0.6, 6.0), at=(bx + x, by + y, 3.98))
            white.box((0.34, 12.8, 0.6), at=(bx + x, by, 7.1))
            for a, b in (((-6.3, 7.1), (-4.1, 10.9)), ((-4.1, 10.9), (0, 13.0)), ((0, 13.0), (4.1, 10.9)), ((4.1, 10.9), (6.3, 7.1))):
                white.tube([(bx + x, by + a[0], a[1] - 0.1), (bx + x, by + b[0], b[1] - 0.1)], [0.3, 0.3], sides=4)
        # double doors with crossed boards, and the hay door above
        dx = bx - 7.4
        for s in (-1, 1):
            white.box((0.46, 0.35, 5.4), at=(dx, by + s * 2.9, 3.4))
            white.box((0.4, 0.3, 5.2), at=(dx, by + s * 0.2, 3.3))
            white.tube([(dx - 0.12, by + s * 0.4, 1.0), (dx - 0.12, by + s * 2.7, 5.8)], [0.22, 0.22], sides=4)
            white.tube([(dx - 0.12, by + s * 2.7, 1.0), (dx - 0.12, by + s * 0.4, 5.8)], [0.2, 0.2], sides=4)
        white.box((0.54, 6.3, 0.4), at=(dx, by, 6.1))
        white.box((0.54, 6.2, 0.35), at=(dx, by, 0.95))
        timber.box((0.5, 2.6, 2.6), at=(dx, by, 9.3))
        for y in (-1.4, 1.4):
            white.box((0.56, 0.3, 3.0), at=(dx - 0.05, by + y, 9.3))
        for z in (7.95, 10.65):
            white.box((0.66, 3.2, 0.3), at=(dx - 0.05, by, z))
        timber.box((2.6, 0.45, 0.5), at=(dx - 1.1, by, 12.2))
        roof.loft([[(x, y, z) for y, z in ((-0.5, 14.0), (0.5, 14.0), (0.35, 14.65), (-0.35, 14.65))] for x in (-8.6, 8.6)])
        white.box((2.4, 2.4, 2.8), at=(0, 0, 15.2))
        for s_ in (-1, 1):
            timber.box((1.5, 0.3, 1.5), at=(0, s_ * 1.2, 15.6))
            timber.box((0.3, 1.5, 1.5), at=(s_ * 1.2, 0, 15.6))
        roof.loft([[(x, y, z) for x, y in ((-r_, -r_), (r_, -r_), (r_, r_), (-r_, r_))] for r_, z in ((1.75, 16.4), (1.6, 16.7))], tip=(0, 0, 18.4))
        gold.box((0.16, 0.16, 1.8), at=(0, 0, 18.9))
        gold.loft([[(x, -0.1, z), (x, 0.1, z), (x, 0.1, z + h_), (x, -0.1, z + h_)] for x, z, h_ in ((-1.0, 19.2, 0.9), (-0.2, 19.0, 0.5), (0.6, 19.1, 0.6), (1.1, 19.5, 0.3))])
        # shingles patched with boards
        for x_, y0_, z0_, y1_, z1_ in ((-4.2, 5.3, 9.6, 6.2, 8.15), (3.0, 5.05, 10.3, 5.85, 8.9)):
            timber.loft([[(x_ + dx_, y0_, z0_ + 0.95), (x_ + dx_, y0_ + 0.35, z0_ + 1.15), (x_ + dx_, y1_ + 0.6, z1_ + 0.85), (x_ + dx_, y1_ + 0.25, z1_ + 0.65)] for dx_ in (-1.1, 1.1)])

    # haystacks, round and domed
    for x, y, r in ((8.2, 21.6, 2.2), (11.6, 22.6, 1.6), (-8.5, 20.2, 2.0)):
        lathe(hay, [(r * 0.9, -0.2), (r, r * 0.6), (r * 0.82, r * 1.15), (r * 0.4, r * 1.65)], at=(x, y, 0.2), seg=8, tip=r * 2.0, twist=0.2)
        timber.cyl(0.14, 0.1, 1.0, at=(x, y, 0.2 + r * 1.9), segments=4)
    # fences
    for a, b in (((-28.5, 24), (-5, 24)), ((5.5, 24), (28.5, 24)), ((-29, -4.5), (-29, 23.5)), ((29, 7.5), (29, 23.5)), ((-28.5, -4.6), (-14, -4.6)), ((-29, -24), (29, -24))):
        fence_run(fence_, a, b)
    # a scarecrow in the wheat and an apple tree by the cottage
    timber.box((0.3, 0.3, 4.6), at=(-15, -14.2, 2.4))
    timber.box((3.4, 0.28, 0.28), at=(-15, -14.2, 3.7))
    barn.loft([[(-15 + x * k, -14.2 + y * k, z) for x, y in ((-0.8, -0.45), (0.8, -0.45), (0.8, 0.45), (-0.8, 0.45))] for k, z in ((1.2, 2.2), (0.8, 4.0))])
    hay.ball(0.62, at=(-15, -14.2, 4.7), subdiv=1)
    thatch.loft([[(-15 + math.cos(k / 8 * TAU) * r, -14.2 + math.sin(k / 8 * TAU) * r, z) for k in range(8)] for r, z in ((1.3, 5.0), (0.55, 5.2), (0.4, 6.0))])
    mini_round(timber, crop, crop, (-27, 17.5, 0.1), 3.2, rng)
    mini_round(timber, crop, crop, (-9.5, 15.5, 0.1), 2.6, rng)
    return [grass_, dirt, soil, crop, wheat, orange, plaster, stone, timber, barn, white, thatch, roof, pane, fence_, hay, gold]


def ruin():
    """A broken watchtower on a knoll, 36 tall."""
    rng = rng_for("WildRuin", 3)
    grass_ = Piece("Knoll", LEAF, (106, 160, 68), collide="None")
    rock_ = Piece("Rock", "Slate", ROCK_DARK, collide="None")
    stone = Piece("Stone", "Limestone", (190, 180, 164), collide="None")
    block = Piece("Blocks", "Limestone", (166, 154, 140), collide="None")
    dark = Piece("Openings", "Slate", (74, 70, 76), collide="None")
    wood = Piece("Beams", "Wood", OAK, collide="None")
    ivy_ = Piece("Ivy", LEAF, (86, 142, 64), collide="None")
    flag = Piece("Banner", "Fabric", RED, collide="None")
    light = Piece("TreeTop", LEAF, LEAF_LIGHT, collide="None")
    n = 14
    vary = [rng.uniform(0.9, 1.1) for _ in range(n)]
    grass_.loft([[(math.cos(k / n * TAU) * r * vary[k], math.sin(k / n * TAU) * r * vary[k] * 0.92, z + (rng.uniform(-0.4, 0.4) if 0 < z < 6 else 0)) for k in range(n)] for r, z in ((19, -4), (16, 0.0), (12.8, 3.6), (10, 5.8))], tip=(0, 0, 6.2))
    for a, r, s, h in ((0.4, 13.5, 5, 4.0), (0.75, 14.5, 3.2, 2.4), (2.1, 13.0, 5.2, 3.8), (3.0, 13.8, 5, 4.2), (4.4, 13.0, 4.6, 4.4), (5.5, 13.2, 4.2, 3.6)):
        line = crag(rock_, (math.cos(a) * r, math.sin(a) * r * 0.92, -3.4), (s, s * 0.9, h + 3.6), rng, n=6, top=0.55, tilt=0.06)
        turf(grass_, line, rng, over=0.35, drop=0.7)
    # the wall: twelve staves, each its own height, round a hollow middle
    N = 12
    heights = [30.0, 34.0, 35.0, 33.0, 26.5, 20.5, 15.0, 12.5, 14.5, 18.5, 23.0, 26.0]  # (stave k is centred on k/N of a turn, +X first)
    Z0 = 4.6

    def ro(z):
        return lerp(7.2, 5.9, min(1.0, (z - Z0) / 24)) + (0.5 if z > 26.5 else 0)

    rings = [[], [], [], []]
    for k in range(N * 2):
        a = (k - 0.5) / (N * 2) * TAU
        h = heights[(k // 2) % N] - (0.0 if k % 2 == 0 else rng.uniform(0.0, 2.2) if heights[(k // 2) % N] < 33 else 0.0)
        c, s = math.cos(a), math.sin(a)
        rings[0].append((c * ro(Z0), s * ro(Z0), Z0))
        rings[1].append((c * ro(min(h, 26)), s * ro(min(h, 26)), h))
        rings[2].append((c * (ro(min(h, 26)) - 1.5), s * (ro(min(h, 26)) - 1.5), h - 0.15))
        rings[3].append((c * 4.9, s * 4.9, 9.0))
    stone.loft(rings)
    # string courses as far as the wall still stands
    for z, t in ((12.0, 0.4), (21.6, 0.4), (27.4, 0.55)):
        run = [k for k in range(N) if heights[k] > z + 1.5]
        for k in run:
            a0, a1 = (k * 2 - 0.5) / (N * 2) * TAU, (k * 2 + 1.5) / (N * 2) * TAU
            sec = []
            for a in (a0, (a0 + a1) / 2, a1):
                c, s = math.cos(a), math.sin(a)
                r0 = ro(z) - 0.8
                r1 = ro(z) + t
                sec.append([(c * r0, s * r0, z - 0.6), (c * r1, s * r1, z - 0.35), (c * r1, s * r1, z + 0.35), (c * r0, s * r0, z + 0.6)])
            block.loft(sec)
    # crenellations on the tall side
    for k in (1, 2, 3):
        a = k / N * TAU
        with put(T(math.cos(a) * 5.75, math.sin(a) * 5.75, heights[k], rot=(0, 0, math.degrees(a) + (0, 4, -9)[k - 1])), block):
            cbox(block, (1.75, 1.9, 2.4), at=(0, 0, 0.7), c=0.2)
    # masonry left standing along the broken edge
    for k in range(N):
        if heights[k] > 33:
            continue
        a = (k + 0.1) / N * TAU
        w = rng.uniform(1.2, 1.7)
        block.box((1.8, w, rng.uniform(1.0, 1.7)), at=(math.cos(a) * 5.75, math.sin(a) * 5.75, heights[k] - 0.1), rot=(0, 0, math.degrees(a) + rng.uniform(-8, 8)), taper=(0.85, 0.85))
    # a crack down the front
    crack = [(0.0, 0.0), (0.5, 1.4), (0.1, 2.6), (0.8, 4.2), (0.5, 5.6), (1.2, 7.0), (0.45, 5.7), (0.35, 4.2), (-0.35, 2.6), (0.05, 1.4)]
    a = 1.0
    with put(facing((math.cos(a) * ro(22), math.sin(a) * ro(22), 22.2), (math.cos(a), math.sin(a), 0.05)), dark):
        slab(dark, [(x * 1.2, z * 0.72) for x, z in crack], -0.5, 0.1)
    # quoins: odd stones standing proud of the wall
    for i in range(46):
        k = i % N
        z = rng.uniform(6.0, heights[k] - 2.0)
        if abs(z - 12) < 1.1 or abs(z - 21.6) < 1.1 or abs(z - 27.4) < 1.2:
            continue
        a = (k + rng.uniform(-0.25, 0.25)) / N * TAU
        r = ro(z)
        with put(T(math.cos(a) * r, math.sin(a) * r, z, rot=(0, 0, math.degrees(a))), block):
            block.box((0.75, rng.uniform(1.3, 2.2), rng.uniform(0.9, 1.3)), taper=(0.85, 0.94))
    # doorway at the front, two windows and an arrow slit
    for a, z, w, h in ((math.pi / 2, 5.0, 3.0, 5.2), (math.pi / 2 - 0.1, 15.2, 1.7, 3.2), (0.35, 23.0, 1.7, 3.2), (1.0, 29.0, 0.8, 2.6), (math.pi + 0.2, 8.5, 1.4, 3.0), (-0.9, 15.0, 1.5, 3.0)):
        c, s = math.cos(a), math.sin(a)
        m = wall_at((c * (ro(z) - 0.1), s * (ro(z) - 0.1), z), (c, s, 0.05))
        with put(m, block, dark):
            slab(block, round_arch(w + 1.5, h + 0.9, n=4, z0=-0.4), -1.0, 0.5, c=0.1)
            slab(dark, round_arch(w, h, n=4), -0.8, 0.62)
    # the floors that fell in: beams sticking out of the broken side
    for a, z, ln in ((3.15, 15.4, 3.4), (4.2, 14.9, 4.0), (4.5, 15.2, 2.4)):
        c, s = math.cos(a), math.sin(a)
        wood.tube([(c * 0.6, s * 0.6, z + 1.2), (c * (5.5 + ln), s * (5.5 + ln), z - 0.7)], [0.46, 0.38], sides=4)
    # rubble where the top came down
    for i in range(13):
        a = 3.7 + rng.uniform(-1.0, 1.0)
        r = rng.uniform(8.4, 13.5)
        z = lerp(6.2, 3.2, (r - 8) / 6)
        cbox(block if i % 2 else stone, (rng.uniform(1.4, 2.6), rng.uniform(1.2, 1.8), rng.uniform(1.0, 1.5)), at=(math.cos(a) * r, math.sin(a) * r * 0.95, z), rot=(rng.uniform(-25, 25), rng.uniform(-25, 25), rng.uniform(0, 180)), c=0.14)
    # steps up to the door
    for i in range(7):
        y = 14.3 - i * 1.05
        z = lerp(0.2, 3.6, (14.7 - y) / 2.9) if y > 11.8 else lerp(3.6, 5.8, (11.8 - y) / 2.6)
        block.box((4.6 - 0.1 * i, 1.8, 1.6), at=(0, y, min(z, 5.6) - 0.35), rot=(0, 0, (-3, 4, -2, 3, 0, -2, 1)[i]))
    block.box((4.0, 1.7, 0.7), at=(0, 7.9, 5.75))
    # a torn banner beside the window
    a = math.pi / 2 + 0.62
    with put(facing((math.cos(a) * ro(17), math.sin(a) * ro(17), 13.4), (math.cos(a), math.sin(a), 0.05)), wood, flag):
        wood.tube([(-1.7, 0.35, 6.3), (1.8, 0.35, 6.4)], [0.18, 0.18], sides=4)
        flag.loft([[(-1.35, 0.3 + dy, z), (1.35, 0.3 + dy, z), (1.35, 0.12 + dy, z), (-1.35, 0.12 + dy, z)] for z, dy in ((6.2, 0.1), (4.4, 0.35), (2.2, 0.15))])
        flag.loft([[(-1.35, 0.45, 2.25), (-0.1, 0.45, 2.25), (-0.1, 0.27, 2.25), (-1.35, 0.27, 2.25)]], tip=(-0.95, 0.4, 0.3))
        flag.loft([[(0.25, 0.45, 2.25), (1.35, 0.45, 2.25), (1.35, 0.27, 2.25), (0.25, 0.27, 2.25)]], tip=(0.9, 0.4, 1.1))
    # ivy up one side, and a little tree that seeded itself in the top
    for a, z, r in ((5.2, 8.0, 2.0), (5.35, 10.6, 1.7), (5.15, 13.0, 1.5), (5.4, 15.4, 1.2), (2.2, 7.4, 1.8), (2.35, 10.0, 1.3), (1.2, 25.2, 1.9), (1.05, 23.2, 1.4), (0.75, 18.0, 1.5)):
        c, s = math.cos(a), math.sin(a)
        puff(ivy_, (c * (ro(z) - 0.2), s * (ro(z) - 0.2), z), r, rng, axis=(c, s, 0.35), lobes=5, flat=0.55, rows=2)
    wood.tube([(-4.8, -2.8, 11.4), (-6.2, -3.6, 14.6), (-6.0, -3.5, 17.6)], [0.55, 0.4, 0.26], sides=5)
    for k in range(3):
        a = 3.67 + (k - 1) * 0.9
        wood.tube([(-4.9, -2.85, 12.6), (-4.9 + math.cos(a) * 1.3, -2.85 + math.sin(a) * 1.3, 11.2)], [0.36, 0.22], sides=4, tip=(-4.9 + math.cos(a) * 1.6, -2.85 + math.sin(a) * 1.6, 8.6))
    puff(ivy_, (-6.0, -3.5, 18.4), 2.5, rng, lobes=6, flat=0.85)
    crown(light, (-6.0, -3.5, 18.4), 2.5, rng, lobes=6, flat=0.85)
    return [grass_, rock_, stone, block, dark, wood, ivy_, flag, light]


def tower():
    """The Dungeon Tower on the horizon, 300 tall: a rock butte, four tiers with turrets, two outlying
    towers on bridges, and a crystal held in four horns at the top. Its gate faces +Y."""
    rng = rng_for("WildTower")
    rock_ = Piece("Rock", "Slate", (142, 138, 140), collide="None")
    rock2 = Piece("RockDark", "Slate", (112, 108, 116), collide="None")
    turf_ = Piece("Turf", LEAF, (98, 152, 72), collide="None")
    stone = Piece("Stone", "Limestone", (208, 200, 186), collide="None")
    shade = Piece("Trim", "Limestone", (168, 158, 152), collide="None")
    roof = Piece("Roofs", "RoofShingles", NAVY, collide="None")
    gold = Piece("Gold", "Metal", GOLD, collide="None", variant="Gold")
    lit = Piece("Windows", "Neon", LIT, collide="None")
    red = Piece("Banners", "Fabric", RED, collide="None")
    horn = Piece("Horns", "Slate", (70, 74, 104), collide="None")
    gem = Piece("Crystal", "Neon", (120, 225, 235), collide="None")
    pines = Piece("Pines", LEAF, (58, 118, 82), collide="None")
    A = math.pi / 8
    COS8 = math.cos(math.pi / 8)

    def octa(r, z, n=8, ph=A, x=0.0, y=0.0):
        return [(x + math.cos(ph + k / n * TAU) * r, y + math.sin(ph + k / n * TAU) * r, z) for k in range(n)]

    def drum(r0, r1, z0, z1, n=8, x=0.0, y=0.0):
        stone.loft([octa(r0, z0, n, x=x, y=y), octa(r1, z1, n, x=x, y=y)])

    def cornice(r, z, h, out, n=8, x=0.0, y=0.0):
        shade.loft([octa(r - 0.6, z - h * 0.6, n, x=x, y=y), octa(r + out, z, n, x=x, y=y), octa(r + out, z + h * 0.5, n, x=x, y=y)])

    def merlons(r, z, per, w, h, d, n=8):
        for k in range(n):
            a0, a1 = A + k / n * TAU, A + (k + 1) / n * TAU
            p0, p1 = Vector((math.cos(a0) * r, math.sin(a0) * r, 0)), Vector((math.cos(a1) * r, math.sin(a1) * r, 0))
            turn = math.degrees(math.atan2(p1.y - p0.y, p1.x - p0.x))
            for j in range(per):
                q = p0.lerp(p1, (j + 0.5) / per)
                if q.y > -r * 0.5:
                    shade.box((w, d, h), at=(q.x, q.y, z + h / 2), rot=(0, 0, turn), taper=(0.9, 0.9))

    def pane(at, out, w, h, proud=0.5):
        if out[1] < -0.6:  # nobody sees the back
            return
        with put(facing(at, out), lit):
            slab(lit, [(-w / 2, 0), (w / 2, 0), (w / 2, h * 0.74), (0, h), (-w / 2, h * 0.74)], -0.6, proud)

    def turret(x, y, z0, z1, r, roof_h, n=6, corbel=True, windows=True):
        """A round-ish turret: corbelled foot, body, overhanging head, a tall cone and a gold finial."""
        if corbel:
            shade.loft([octa(r, z0 + 0.4, n, x=x, y=y), octa(r, z0 - 0.4, n, x=x, y=y)], tip=(x, y, z0 - r * 2.0))
        drum(r * 0.97, r * 0.94, z0 + 0.3, z1, n, x, y)
        cornice(r * 0.94, z1, r * 0.4, r * 0.3, n, x, y)
        roof.loft([octa(r * 1.42, z1 + r * 0.16, n, x=x, y=y), octa(r * 0.88, z1 + roof_h * 0.32, n, x=x, y=y)], tip=(x, y, z1 + roof_h))
        lathe(gold, [(r * 0.1, 0), (r * 0.28, r * 0.35)], at=(x, y, z1 + roof_h - r * 0.4), seg=4, tip=r * 1.5)
        if windows:
            a = math.atan2(y, x)
            for da in (-0.9, 0.0, 0.9) if r > 8 else (0.0,):
                # on the middles of the sides that look outward
                k = round((a + da - A) / (TAU / n) - 0.5)
                b = A + (k + 0.5) / n * TAU
                c, s = math.cos(b), math.sin(b)
                ap = r * 0.96 * math.cos(math.pi / n)
                pane((x + c * ap, y + s * ap, z1 - r * 1.9), (c, s, 0), r * 0.42, r * 1.25, 0.35)

    # ---- the butte
    n = 11
    ang = [(k + rng.uniform(-0.2, 0.2)) / n * TAU for k in range(n)]
    v1 = [rng.uniform(0.9, 1.1) for _ in range(n)]
    v2 = [rng.uniform(0.9, 1.1) for _ in range(n)]

    def ring(r, z, v, j=0.0):
        return [(math.cos(ang[k]) * r * v[k], math.sin(ang[k]) * r * v[k], z + rng.uniform(-j, j)) for k in range(n)]

    rock2.loft([ring(84, -14, v1), ring(76, 4, v1, 1.5), ring(66, 18, v1, 2.0), ring(58, 22, v1, 1.0)])
    turf_.loft([ring(67.4, 15.5, v1, 2.0), ring(66.5, 19.6, v1, 1.2), ring(56, 23.4, v1)], tip=(0, 0, 24))
    rock_.loft([ring(58, 10, v2), ring(54, 26, v2, 1.5), ring(47, 42, v2, 1.5), ring(42, 46, v2, 0.8)])
    turf_.loft([ring(48.4, 39.4, v2, 1.6), ring(47.6, 43.4, v2, 1.0), ring(40, 46.8, v2)], tip=(0, 0, 47))
    # crags and pines round it
    for a, r, s, h, piece in ((0.25, 72, 22, 34, rock_), (0.95, 70, 17, 25, rock2), (2.25, 71, 20, 30, rock_), (2.9, 74, 16, 22, rock2), (3.8, 72, 24, 36, rock_), (4.7, 72, 19, 27, rock2), (5.5, 73, 22, 31, rock_)):
        line = crag(piece, (math.cos(a) * r, math.sin(a) * r, -6), (s, s * 0.85, h), rng, n=6, top=0.6)
        if math.sin(a) > -0.75:
            mid = Vector([sum(q[i] for q in line) / len(line) for i in range(3)])
            rag = [tuple(mid + (Vector(q) - mid) * 1.1 + Vector((0, 0, -rng.uniform(0.6, 3.0)))) for q in line]
            turf_.loft([rag, [tuple(Vector(q) + Vector((0, 0, 1.2))) for q in line]])
    for a, r, z, h in ((0.55, 60, 21, 15), (0.8, 57, 22, 18), (2.0, 60, 21, 16), (2.55, 58, 22, 19)):
        mini_pine(horn, pines, pines, (math.cos(a) * r, math.sin(a) * r, z), h, rng, tiers=2)
    # ---- the stair up to the gate
    for i, (y, z) in enumerate(((80, 2.0), (75, 6.4), (70, 10.8), (65, 15.2), (60, 19.6), (55, 24.0), (51, 29.0), (47.5, 34.0), (44, 39.0), (40.5, 44.0))):
        w = lerp(30, 20, i / 9)
        shade.box((w, 7.5, 9.0), at=(0, y - 2.0, z - 2.4))
        if i % 3 == 0:
            for s in (-1, 1):
                stone.box((4.2, 4.2, 10.5), at=(s * (w / 2 + 1.4), y - 2.0, z + 0.6), taper=(0.85, 0.85))
                lathe(lit, [(0.6, 5.4), (1.6, 6.6)], at=(s * (w / 2 + 1.4), y - 2.0, z), seg=5, tip=9.4)
    # ---- tier 1
    shade.loft([octa(40, 42), octa(39, 51), octa(36.5, 53)])
    drum(34.5, 32.5, 50, 102)
    cornice(32.5, 102, 5, 4.2)
    merlons(35.3, 104.3, 2, 6.0, 4.6, 2.4)
    for k in range(8):
        a = A + k / 8 * TAU
        with put(T(rot=(0, 0, math.degrees(a))), shade, gold):
            shade.loft([[(x, y, z) for x, y in ((r0, -h), (r1, -h), (r1, h), (r0, h))] for r0, r1, h, z in ((30, 44, 3.2, 46), (30, 42.4, 3.0, 66), (30, 39.0, 2.8, 70), (30, 37.4, 2.6, 88))], tip=(34.6, 0, 106))
    for k in range(8):
        b = k / 8 * TAU
        c, s = math.cos(b), math.sin(b)
        if k == 2:
            continue
        for t in (-1, 1):
            ap = 33.6 * COS8
            pane((c * ap - s * t * 5.2, s * ap + c * t * 5.2, 72), (c, s, 0), 4.4, 15, 0.9)
        pane((c * 34.2 * COS8, s * 34.2 * COS8, 57), (c, s, 0), 5.0, 9, 0.8)
    # the gate: two orders of arch round a warm glow, a gold tower crest over it
    with put(facing((0, 34.0 * COS8, 45.5), (0, 1, 0)), shade, stone, lit, gold, horn):
        slab(shade, round_arch(27, 37, n=6), -3.0, 5.5, c=0.8)
        slab(stone, round_arch(21, 33, n=6), -2.0, 6.6, c=0.5)
        slab(horn, round_arch(16.5, 30, n=6), -2.0, 7.0)
        slab(lit, round_arch(13.5, 28, n=6), -2.0, 7.35)
        for x in (-3.4, 0.0, 3.4):
            horn.box((0.9, 0.9, 28), at=(x, 7.3, 13))
        for z in (8, 16, 22):
            horn.box((13.0, 0.9, 0.9), at=(0, 7.2, z))
        slab(gold, [(-3.5, 33.5), (3.5, 33.5), (3.5, 37.5), (4.8, 37.5), (4.8, 40.5), (2.6, 40.5), (2.6, 39), (1.1, 39), (1.1, 40.5), (-1.1, 40.5), (-1.1, 39), (-2.6, 39), (-2.6, 40.5), (-4.8, 40.5), (-4.8, 37.5), (-3.5, 37.5)], 4.5, 6.6)
    # ---- tier 2, with four corner turrets standing clear of it
    drum(27, 25, 100, 154)
    shade.loft([octa(28.6, 102), octa(28.2, 108), octa(26.8, 109.5)])
    cornice(25, 154, 4.4, 3.6)
    merlons(27.4, 156.0, 2, 4.8, 4.0, 2.0)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2 + A * 0
        turret(math.cos(a) * 31, math.sin(a) * 31, 118, 152, 6.4, 27)
        # a flying bridge back to the drum
        c, s = math.cos(a), math.sin(a)
        with put(T(rot=(0, 0, math.degrees(a))), shade):
            shade.loft([[(x, y, z) for y, z in ((-2.0, 126 + (27.5 - x) * 0.6), (2.0, 127 + (27.5 - x) * 0.3), (2.0, 132), (-2.0, 132))] for x in (22, 25.5, 28.5)])
    for k in range(8):
        b = k / 8 * TAU
        c, s = math.cos(b), math.sin(b)
        ap = 26.2 * COS8
        if k % 2 == 0:
            for t in (-1, 1):
                pane((c * ap - s * t * 6.4, s * ap + c * t * 6.4, 124), (c, s, 0), 3.6, 14, 0.8)
        else:
            pane((c * 25.6 * COS8, s * 25.6 * COS8, 140), (c, s, 0), 4.0, 9, 0.6)
    # long banners on the four faces that have room
    for k in (0, 2, 4):
        b = k / 8 * TAU
        c, s = math.cos(b), math.sin(b)
        with put(facing((c * 26.2 * COS8, s * 26.2 * COS8, 120), (c, s, 0)), red, gold):
            red.loft([[(-4.0, 1.0, 29), (4.0, 1.0, 29), (4.0, 1.8, 29), (-4.0, 1.8, 29)], [(-4.0, 1.4, 14), (4.0, 1.4, 14), (4.0, 2.2, 14), (-4.0, 2.2, 14)], [(-4.0, 1.0, 1), (4.0, 1.0, 1), (4.0, 1.8, 1), (-4.0, 1.8, 1)]], tip=(0, 1.4, -6))
            gold.box((9.6, 1.6, 1.4), at=(0, 1.4, 29.6))
            slab(gold, [(-1.6, 12), (1.6, 12), (1.6, 18), (2.4, 18), (2.4, 21), (0.8, 21), (0.8, 19.6), (-0.8, 19.6), (-0.8, 21), (-2.4, 21), (-2.4, 18), (-1.6, 18)], 1.6, 2.7)
    # ---- tier 3
    drum(19.6, 18.2, 152, 202)
    shade.loft([octa(21, 155.5), octa(20.6, 161), octa(19.6, 162)])
    shade.loft([octa(19.0, 178), octa(22.5, 181.5), octa(22.5, 183.5), octa(18.6, 183.6)])  # a balcony
    merlons(21.6, 183.3, 2, 2.6, 3.0, 1.2)
    cornice(18.2, 202, 4, 3.0)
    for k in range(8):
        b = k / 8 * TAU
        c, s = math.cos(b), math.sin(b)
        pane((c * 19.1 * COS8, s * 19.1 * COS8, 165), (c, s, 0), 4.4, 11, 0.7)
        if k % 2:
            pane((c * 18.5 * COS8, s * 18.5 * COS8, 187), (c, s, 0), 3.8, 11, 0.6)
    for k in range(4):
        a = k * math.pi / 2
        turret(math.cos(a) * 18.6, math.sin(a) * 18.6, 196, 212, 4.6, 19)
    # ---- tier 4 and the horns that hold the crystal
    drum(13.4, 12.4, 200, 240)
    cornice(12.4, 240, 3.6, 3.4)
    for k in range(8):
        b = k / 8 * TAU
        c, s = math.cos(b), math.sin(b)
        pane((c * 13.0 * COS8, s * 13.0 * COS8, 216), (c, s, 0), 3.4, 15, 0.6)
    roof.loft([octa(15.2, 241.6), octa(12.4, 246), octa(6.0, 251.5), octa(3.6, 252.5)])
    lathe(gold, [(5.0, 251.5), (6.4, 254.5), (5.2, 256.0)], seg=8)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        path = spline([(12.0, 240.0), (18.5, 254.0), (17.5, 272.0), (9.0, 288.0)], 5)
        pts = [(c * q[0], s * q[0], q[1]) for q in path]
        horn.tube(pts, [4.4, 3.9, 3.4, 2.8, 2.2, 1.4], sides=4, tip=(c * 4.2, s * 4.2, 294))
        for i in (2, 3):
            p = Vector(pts[i])
            d = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
            lathe_at(gold, frame(p, d), [((0, 0, 3.75, 3.1)[i], -0.9), ((0, 0, 3.75, 3.1)[i], 0.9)], seg=4)
    gem.loft([octa(4.2, 264, 6, 0), octa(6.8, 276, 6, 0), octa(4.6, 287, 6, 0)], tip=(0, 0, 300))
    gem.loft([octa(4.2, 264.0, 6, 0), octa(1.6, 259.0, 6, 0)], tip=(0, 0, 256.6))
    # ---- two outlying towers, each on its own pillar of rock, joined by arched bridges
    for x, y, r, top, rh, z_b, n_b in ((-66, 14, 10.5, 112, 38, 90, 1), (60, -22, 8.8, 88, 32, 76, 2)):
        d = Vector((x, y, 0)).normalized()
        line = crag(rock_, (x, y, -8), (r * 4.2, r * 3.8, 54), rng, n=7, top=0.62, tilt=0.03)
        turf(turf_, line, rng, over=1.6, drop=3.0, thick=2.0)
        shade.loft([octa(r * 1.18, 40, x=x, y=y), octa(r * 1.14, 50, x=x, y=y), octa(r, 52, x=x, y=y)])
        turret(x, y, 46, top, r, rh, corbel=False)
        cornice(r * 0.98, 72 if n_b == 1 else 66, 2.2, 1.0, x=x, y=y)
        turret(x + d.x * r * 0.95 - d.y * r * 0.5, y + d.y * r * 0.95 + d.x * r * 0.5, top - 24, top - 8, r * 0.46, r * 2.0, n=5)
        # the bridge: a deck with a parapet, on arches
        L0, L1 = 32.0, Vector((x, y, 0)).length - r * 0.8
        with put(T(rot=(0, 0, math.degrees(math.atan2(y, x)))), shade, stone):
            arches = n_b + 1
            span = (L1 - L0) / arches
            prof = [(L0, z_b)]
            deck = [(L0 - 2, z_b + 2.4), (L1 + 2, z_b + 2.4)]
            under = []
            for i in range(arches):
                for j in range(5):
                    u = j / 4
                    under.append((L0 + span * (i + 0.06 + 0.88 * u), z_b - 9 + math.sin(u * math.pi) * 8.0))
            outline = [(L0 - 2, z_b + 2.2), (L0 - 2, z_b - 12)] + under + [(L1 + 2, z_b - 12), (L1 + 2, z_b + 2.2)]
            # strips between the deck and the arches, so every face is simple
            for p, q in zip(outline[1:-1], outline[2:-1]):
                if q[0] - p[0] > 0.01:
                    stone.loft([[(p[0], yy, zz) for yy, zz in ((-3.0, p[1]), (3.0, p[1]), (3.0, z_b + 2.0), (-3.0, z_b + 2.0))], [(q[0], yy, zz) for yy, zz in ((-3.0, q[1]), (3.0, q[1]), (3.0, z_b + 2.0), (-3.0, z_b + 2.0))]])
            for s in (-1, 1):
                shade.box((L1 - L0 + 3, 1.2, 4.2), at=((L0 + L1) / 2, s * 3.1, z_b + 3.2))
    return [rock_, rock2, turf_, stone, shade, roof, gold, lit, red, horn, gem, pines]


# =============================================================================== the list

MODELS = {
    "WildOak1": oak(1),
    "WildOak2": oak(2),
    "WildOak3": oak(3),
    "WildPine1": pine(1),
    "WildPine2": pine(2),
    "WildBirch1": birch(1),
    "WildBirch2": birch(2),
    "WildBlossom1": blossom(1),
    "WildBlossom2": blossom(2),
    "WildWillow1": willow,
    "WildShrub1": shrub(1),
    "WildShrub2": shrub(2),
    "WildShrub3": shrub(3),
    "WildWildflowers1": daisies,
    "WildWildflowers2": lupins,
    "WildWildflowers3": poppies,
    "WildWildflowers4": tulips,
    "WildGrass1": grass(1),
    "WildGrass2": grass(2),
    "WildGrass3": grass(3),
    "WildFern": fern,
    "WildReeds": reeds,
    "WildMushrooms": mushrooms,
    "WildPebbles": pebbles,
    "WildBoulder1": boulder(1),
    "WildBoulder2": boulder(2),
    "WildBoulder3": boulder(3),
    "WildLog": log,
    "WildStump": stump,
    "WildIvy": ivy,
    "WildForest1": forest(1),
    "WildForest2": forest(2),
    "WildForest3": forest(3),
    "WildOutcrop1": outcrop(1),
    "WildOutcrop2": outcrop(2),
    "WildOutcrop3": outcrop(3),
    "WildWindmill": windmill,
    "WildWindmillBase": windmill_base,
    "WildFarm": farm,
    "WildRuin": ruin,
    "WildTower": tower,
}

POINTS = {"WildWindmill": {"Hub": (0.0, 8.0, 27.4)}}
