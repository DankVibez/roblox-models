"""Weapons batch C: one-handed maces and staves (Common to Legendary).

Run from the repo root:
  blender --background --factory-startup --python tools/blender/build_weapons_c.py -- [--preview <folder>] [--only A,B]

Weapon conventions (README.md): the grip (where the hand closes) is at the origin, the head points up +Z, the width
runs along X and the thickness along Y. Maces are ~3.5 long; staves ~6.5 with the shaft from about z = -2 to +4.5.
Detail grows with rarity: Common plain, Uncommon themed, Rare gems and fine metal, Epic elemental glow and ornate
fittings, Legendary unique silhouettes, gold and glowing cores.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402
from mathutils import Matrix  # noqa: E402

G.reset()


# --------------------------------------------------------------------------------------------------------------------
# Shared helpers


def lerp(a, b, t):
    return a + (b - a) * t


def prof_r(prof, z):
    """Radius of an absolute [(radius, z), ...] profile at height z."""
    if z <= prof[0][1]:
        return prof[0][0]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        if z0 <= z <= z1:
            return lerp(r0, r1, (z - z0) / max(z1 - z0, 1e-6))
    return prof[-1][0]


def lathe_z(part, prof, segments=12, roll=0.0, at=(0, 0), scale=(1, 1)):
    """Lathe straight up the Z axis from a profile of (radius, absolute z)."""
    z0 = prof[0][1]
    return part.lathe([(r, z - z0) for r, z in prof], (at[0], at[1], z0), segments=segments, roll=roll, scale=scale)


def lathe_ab(part, prof, a, b, segments=12, roll=0.0):
    """Lathe from point a towards b; prof is [(radius, studs from a), ...]."""
    a, b = V(a), V(b)
    length = (b - a).length
    return part.lathe([(r, d / length) for r, d in prof], a, b, segments=segments, roll=roll)


def band(part, z, r, h=0.08, segments=12, lip=0.015, roll=0.0, at=(0, 0)):
    """A bevelled ring (metal band, ferrule, collar) around the Z axis."""
    return lathe_z(part, [(r - lip, z - h / 2), (r, z - h / 2 + lip), (r, z + h / 2 - lip), (r - lip, z + h / 2)],
                   segments, roll, at)


def strap_wrap(part, z0, z1, r, pitch=0.11, thick=0.03, per_turn=8, phase=0.0, overlap=0.88):
    """A flat strap wound in a helix around the Z axis (leather grips, cloth and twine wraps)."""
    width = pitch * overlap
    za, zb = z0 + width / 2, z1 - width / 2
    turns = max((zb - za) / pitch, 0.5)
    n = max(int(turns * per_turn), 2)
    rings = []
    for i in range(n + 1):
        t = i / n
        a = phase + 2 * math.pi * turns * t
        u = V(math.cos(a), math.sin(a), 0)
        c = V(0, 0, lerp(za, zb, t)) + u * (r + thick * 0.3)
        rings.append([c + u * dx + V(0, 0, dz) for dx, dz in
                      ((thick / 2, width / 2), (-thick / 2, width / 2), (-thick / 2, -width / 2),
                       (thick / 2, -width / 2))])
    return part.loft(rings)


def helix(z0, z1, r, turns, per_turn=8, phase=0.0, at=(0, 0)):
    """Points along a helix around a vertical axis (coils, lashings, inlays)."""
    n = max(int(turns * per_turn), 2)
    pts = []
    for i in range(n + 1):
        a = phase + 2 * math.pi * turns * i / n
        pts.append(V(at[0] + math.cos(a) * r, at[1] + math.sin(a) * r, lerp(z0, z1, i / n)))
    return pts


def crystal(part, base, direction, r, h, sides=6, roll=0.0):
    """A pointed crystal prism growing from base along direction."""
    a = V(base)
    b = a + V(direction).normalized() * h
    prof = [(0.0, 0.0), (r * 0.8, 0.1), (r, 0.28), (r * 0.9, 0.72), (0.0, 1.0)]
    return part.lathe(prof, a, b, segments=sides, roll=roll)


def stud(part, base, direction, r, h, sides=4, roll=45.0):
    """A blunt pyramid stud."""
    a = V(base)
    b = a + V(direction).normalized() * h
    return part.lathe([(r, 0.0), (r * 0.85, 0.3), (r * 0.25, 0.9), (0.0, 1.0)], a, b, segments=sides, roll=roll)


def rot_about(part, verts, center, rx=0.0, ry=0.0, rz=0.0):
    c = V(center)
    return part.transform(verts, Matrix.Translation(c) @ G.rot(rx, ry, rz) @ Matrix.Translation(-c))


def ring_point(prof, z, deg, inset=1.0):
    a = math.radians(deg)
    r = prof_r(prof, z) * inset
    return V(math.cos(a) * r, math.sin(a) * r, z)


def radial(deg, up=0.0):
    a = math.radians(deg)
    return V(math.cos(a), math.sin(a), up)


def grip(m, z0=-0.45, z1=0.38, r=0.075, color="Leather", material="Leather", name="Grip", pitch=0.11, thick=0.03,
         per_turn=8):
    """A strap-wrapped grip centred on the hand (origin)."""
    p = m.part(name, color, material, sharp=60)
    strap_wrap(p, z0, z1, r, pitch=pitch, thick=thick, per_turn=per_turn)
    return p


def mace_pommel(part, top=-0.45, r=0.12, segments=10, roll=0.0):
    return lathe_z(part, [(0.0, top - 0.27), (r * 0.6, top - 0.265), (r * 0.95, top - 0.22), (r, top - 0.15),
                          (r * 0.75, top - 0.07), (r * 0.62, top - 0.035), (r * 0.7, top), (0.0, top + 0.01)],
                   segments, roll)


def sphere_crack(center, radius, direction, steps, step, rng, wiggle=0.8):
    """A jagged path that crawls over a sphere's surface."""
    c = V(center)
    d = V(direction).normalized()
    t = d.cross(V(0.3, 0.2, 1.0)).normalized()
    pts = [c + d * radius]
    for _ in range(steps):
        t = Matrix.Rotation(rng.uniform(-wiggle, wiggle), 3, d) @ t
        nd = (d + t * (step / radius)).normalized()
        t = (t - nd * t.dot(nd)).normalized()
        d = nd
        pts.append(c + d * radius)
    return pts


def jagged(a, b, n, amp, rng):
    """A zig-zag path from a to b (lightning)."""
    a, b = V(a), V(b)
    pts = [a]
    for i in range(1, n):
        pts.append(a.lerp(b, i / n) + V(rng.uniform(-amp, amp), rng.uniform(-amp, amp), rng.uniform(-amp, amp)))
    pts.append(b)
    return pts


def basis(z_dir, y_hint):
    """Rotation (4x4) whose local Z points along z_dir and local Y leans towards y_hint."""
    z = V(z_dir).normalized()
    x = V(y_hint).cross(z)
    if x.length < 1e-6:
        x = V(1, 0, 0).cross(z)
    x.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_4x4()


def leaf(part, base, direction, length, width, thickness=0.025, face=(0, 1, 0), cup=0.03):
    """A pointed-oval leaf (or petal) from base along direction, its flat side facing `face`, cupped a little."""
    out = [(0.0, 0.0), (width * 0.42, length * 0.18), (width * 0.5, length * 0.45), (width * 0.32, length * 0.78),
           (0.0, length), (-width * 0.32, length * 0.78), (-width * 0.5, length * 0.45), (-width * 0.42, length * 0.18)]
    mat = basis(direction, face)
    verts = part.plate(out, thickness, at=base, r=mat)
    side = (mat.to_3x3() @ V(1, 0, 0)).normalized()
    normal = (mat.to_3x3() @ V(0, 1, 0)).normalized()
    for v in verts:
        x = (v.co - V(base)).dot(side) / (width * 0.5)
        v.co += normal * (cup * x * x)
    return verts


def knot(part, center, deg, z, s, radius):
    """A flat knot bulging out of a round shaft whose axis passes through `center` at height z."""
    c = V(center.x, center.y, z) + radial(deg) * radius * 0.96
    return part.ball((s * 0.45, s, s * 1.5), c, r=(0, 0, deg), segments=8, rings=6)


def gnarled(z0, z1, n, amp, freq, r0, r1, seed=0):
    """Points and radii for a gently wandering branch whose axis passes through the origin at z = 0."""
    rng = random.Random(seed)
    ph1, ph2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    pts, radii = [], []
    for i in range(n + 1):
        z = lerp(z0, z1, i / n)
        x = amp * (math.sin(z * freq + ph1) - math.sin(ph1))
        y = amp * 0.8 * (math.sin(z * freq * 0.7 + ph2) - math.sin(ph2))
        pts.append(V(x, y, z))
        radii.append(lerp(r0, r1, i / n))
    return pts, radii


def path_at(pts, z):
    """Centre of a vertical-ish path at height z."""
    if z <= pts[0].z:
        return pts[0].copy()
    for a, b in zip(pts, pts[1:]):
        if a.z <= z <= b.z:
            return a.lerp(b, (z - a.z) / max(b.z - a.z, 1e-6))
    return pts[-1].copy()


def hex_band(part, r_out, r_in, thick, sides=6):
    """A flat polygonal ring in the XY plane."""
    rings = []
    for k in range(sides + 1):
        a = 2 * math.pi * k / sides
        d = V(math.cos(a), math.sin(a), 0)
        h = V(0, 0, thick / 2)
        rings.append([d * r_out + h, d * r_in + h, d * r_in - h, d * r_out - h])
    return part.loft(rings, cap_start=False, cap_end=False)


def staff_ferrule(part, bottom=-2.08, r=0.085, h=0.24, segments=10, roll=0.0, at=(0, 0)):
    return lathe_z(part, [(0.0, bottom), (r * 0.55, bottom + 0.01), (r * 1.05, bottom + 0.07),
                          (r * 1.1, bottom + h - 0.05), (r * 1.18, bottom + h - 0.025), (r * 1.1, bottom + h),
                          (0.0, bottom + h + 0.005)], segments, roll, at)


def fibonacci_dirs(n, min_z=-1.0):
    out = []
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        rr = math.sqrt(max(0.0, 1 - z * z))
        if z < min_z:
            continue
        out.append(V(rr * math.cos(golden * i), rr * math.sin(golden * i), z))
    return out


GEM_GLOW = {"range": 6, "brightness": 1.5}


# --------------------------------------------------------------------------------------------------------------------
# Maces (one-handed, ~3.5 long)


def wooden_club():
    """Common, level 1: a whittled wooden club with a leather grip."""
    m = G.Model("WoodenClub", "Weapon")
    prof = [(0.0, -0.62), (0.085, -0.61), (0.12, -0.57), (0.12, -0.5), (0.085, -0.44), (0.08, -0.3), (0.08, 0.38),
            (0.09, 0.8), (0.115, 1.3), (0.165, 1.9), (0.215, 2.3), (0.245, 2.58), (0.235, 2.75), (0.165, 2.86),
            (0.0, 2.91)]

    def bend(z):
        return 0.07 * (max(z, 0.0) / 2.9) ** 2

    club = m.part("Club", "Wood", "Wood", sharp=70)
    verts = lathe_z(club, prof, segments=9)
    rng = random.Random(3)
    for v in verts:
        if v.co.z > 0.45:
            # lumpy, hand-hewn head
            ang = math.atan2(v.co.y, v.co.x)
            lump = 1 + 0.1 * math.sin(ang * 3 + v.co.z * 2.5) * min(1.0, (v.co.z - 0.45) / 1.2)
            v.co.x *= lump
            v.co.y *= lump
            k = 0.018 * min(1.0, (v.co.z - 0.45) / 0.6)
            v.co += V(rng.uniform(-k, k), rng.uniform(-k, k), rng.uniform(-k, k) * 0.5)
        v.co.x += bend(v.co.z)

    knots = m.part("Knots", G.shade("Wood", 0.62), "Wood")
    for z, a, s in ((0.95, 40, 0.05), (1.55, 200, 0.065), (2.15, 110, 0.075), (2.5, 300, 0.065)):
        knot(knots, V(bend(z), 0, 0), a, z, s, prof_r(prof, z))

    g = grip(m, -0.42, 0.36, 0.08)
    # a leather wrist loop threaded through the butt
    loop = [V(0.0, 0.0, -0.58) + V(0.1 * math.sin(math.pi * 2 * i / 12), 0.035 * math.sin(math.pi * 2 * i / 12),
                                   -0.17 * (1 - math.cos(math.pi * 2 * i / 12))) for i in range(13)]
    g.tube(loop, 0.018, segments=5)
    return m


def iron_mace():
    """Common, level 10: a round iron head with pyramid studs on a wooden haft."""
    m = G.Model("IronMace", "Weapon")
    haft = m.part("Haft", "Wood", "Wood", sharp=60)
    lathe_z(haft, [(0.07, -0.46), (0.072, 0.4), (0.078, 2.0)], 10)
    grip(m, -0.45, 0.36, 0.072)

    iron = m.part("Fittings", "Iron", "Metal", sharp=40)
    mace_pommel(iron, -0.45, 0.115)
    band(iron, 0.41, 0.092, 0.08, 10)
    band(iron, -0.43, 0.088, 0.05, 10)
    band(iron, 1.42, 0.094, 0.07, 10)
    for k in range(4):
        deg = 45 + 90 * k
        c = radial(deg) * 0.082
        iron.box((0.03, 0.06, 0.52), (c.x, c.y, 1.72), r=(0, 0, deg), bevel=0.012)
        for z in (1.55, 1.88):
            iron.ball(0.022, (c.x * 1.25, c.y * 1.25, z), segments=6, rings=4)
    lathe_z(iron, [(0.08, 1.9), (0.12, 1.94), (0.13, 1.99), (0.0, 2.02)], 12)

    head = m.part("Head", "Iron", "Metal", sharp=50)
    hp = [(0.0, 1.97), (0.1, 1.98), (0.19, 2.03), (0.27, 2.13), (0.31, 2.27), (0.32, 2.4), (0.3, 2.54), (0.24, 2.66),
          (0.15, 2.73), (0.0, 2.76)]
    lathe_z(head, hp, 12)
    studs = m.part("Studs", "Steel", "Metal", sharp=30)
    for ring, (z, n, off, up) in enumerate(((2.22, 6, 0, -0.2), (2.52, 6, 30, 0.35))):
        for k in range(n):
            deg = off + k * 360 / n
            stud(studs, ring_point(hp, z, deg, 0.9), radial(deg, up), 0.085, 0.17)
    stud(studs, (0, 0, 2.7), (0, 0, 1), 0.085, 0.16)
    return m


def flanged_mace():
    """Common, level 20: an all-steel mace with seven flanges."""
    m = G.Model("FlangedMace", "Weapon")
    shaft = m.part("Shaft", "DarkSteel", "Metal", sharp=40)
    lathe_z(shaft, [(0.07, -0.48), (0.07, 0.36), (0.09, 0.38), (0.09, 0.47), (0.068, 0.5), (0.064, 1.18),
                    (0.082, 1.2), (0.082, 1.27), (0.064, 1.29), (0.07, 1.9)], 10)
    grip(m, -0.45, 0.36, 0.07, color="DarkLeather")

    steel = m.part("Steel", "Steel", "Metal", sharp=35)
    mace_pommel(steel, -0.45, 0.125, segments=8, roll=22.5)
    band(steel, -0.43, 0.085, 0.05, 8, roll=22.5)
    base = 1.86
    lathe_z(steel, [(0.06, base - 0.1), (0.13, base - 0.05), (0.15, base), (0.15, base + 0.06), (0.125, base + 0.1),
                    (0.125, base + 0.74), (0.15, base + 0.78), (0.15, base + 0.84), (0.09, base + 0.89),
                    (0.0, base + 1.0)], 12)
    band(steel, base - 0.16, 0.085, 0.05, 10)
    outline = [(0.08, -0.02), (0.15, 0.0), (0.36, 0.3), (0.36, 0.36), (0.15, 0.78), (0.08, 0.8)]
    flanges = m.part("Flanges", G.shade("Steel", 1.08), "Metal", sharp=25)
    for k in range(6):
        flanges.plate(outline, 0.055, at=(0, 0, base + 0.02), r=(0, 0, 30 + k * 60), bevel=0.012)
    return m


def spiked_cudgel():
    """Uncommon, level 6: a knotted club bound with iron and studded with spikes, fangs tied to the grip."""
    m = G.Model("SpikedCudgel", "Weapon")
    prof = [(0.0, -0.62), (0.09, -0.61), (0.125, -0.56), (0.12, -0.49), (0.085, -0.44), (0.082, 0.38),
            (0.092, 0.8), (0.12, 1.3), (0.17, 1.78), (0.225, 2.15), (0.26, 2.45), (0.255, 2.66), (0.2, 2.82),
            (0.0, 2.9)]
    wood = G.mix("Wood", "DarkWood", 0.25)
    club = m.part("Club", wood, "Wood", sharp=70)
    verts = lathe_z(club, prof, 9)
    rng = random.Random(11)
    for v in verts:
        if v.co.z > 0.45:
            k = 0.026 * min(1.0, (v.co.z - 0.45) / 0.5)
            v.co += V(rng.uniform(-k, k), rng.uniform(-k, k), rng.uniform(-k, k) * 0.5)
    knots = m.part("Knots", G.shade(wood, 0.62), "Wood")
    for z, a, s in ((0.9, 130, 0.05), (1.3, 320, 0.065), (1.5, 70, 0.055)):
        knot(knots, V(0, 0, 0), a, z, s, prof_r(prof, z))

    iron = m.part("Iron", "Iron", "Metal", sharp=35)
    for z, h in ((1.72, 0.1), (2.62, 0.1)):
        band(iron, z, prof_r(prof, z) + 0.025, h, 12)
    for k in range(6):
        for z in (1.72, 2.62):
            iron.ball(0.025, ring_point(prof, z, k * 60 + 15, 1.0) + radial(k * 60 + 15) * 0.03, segments=6, rings=4)
    for z, n, off in ((1.98, 5, 0), (2.26, 6, 30), (2.48, 5, 12)):
        for k in range(n):
            deg = off + k * 360 / n + rng.uniform(-8, 8)
            d = radial(deg, 0.15 + (z - 2.2) * 0.6) + V(rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0)
            iron.horn(ring_point(prof, z, deg, 0.8), d, 0.27, 0.048, segments=5, steps=2)
    iron.horn((0, 0, 2.8), (0, 0, 1), 0.24, 0.05, segments=5, steps=2)

    g = grip(m, -0.42, 0.36, 0.082, color="Cloth", material="Fabric", pitch=0.12)
    g.ball((0.1, 0.1, 0.05), (0, 0, 0.36), segments=8, rings=4)
    cord = m.part("Cord", "DarkLeather", "Leather")
    cord.tube([(0.09, 0.02, 0.34), (0.15, 0.06, 0.24), (0.18, 0.1, 0.08), (0.18, 0.11, 0.0)], 0.014, segments=5)
    cord.tube([(0.09, -0.02, 0.34), (0.14, -0.04, 0.22), (0.15, -0.05, 0.1)], 0.014, segments=5)
    fangs = m.part("Fangs", "Bone", "SmoothPlastic")
    fangs.horn((0.18, 0.11, 0.02), (0, 0, -1), 0.2, 0.04, curve=(0.04, 0.0, 0), segments=6, steps=4)
    fangs.horn((0.15, -0.05, 0.12), (0.1, 0, -1), 0.16, 0.035, curve=(0.03, -0.02, 0), segments=6, steps=4)
    return m


def hob_crusher():
    """Uncommon, level 16: a crude hobgoblin iron head set with beast teeth on a hide-wrapped haft."""
    m = G.Model("HobCrusher", "Weapon")
    haft = m.part("Haft", "DarkWood", "Wood", sharp=60)
    hv = lathe_z(haft, [(0.0, -0.6), (0.075, -0.59), (0.09, -0.52), (0.088, 0.6), (0.094, 2.0), (0.085, 2.64),
                        (0.0, 2.68)], 8)
    haft.jitter(hv, 0.008, seed=2)

    hide_col = (150, 116, 82)
    hide = m.part("Hide", hide_col, "Fabric", sharp=70)
    for i, (z0, z1, tilt) in enumerate(((-0.48, -0.14, 5), (-0.2, 0.16, -6), (0.1, 0.46, 4), (1.86, 2.04, 3))):
        cv = hide.cylinder(0.118 - i * 0.002, 0.112, (0, 0, z0), (0, 0, z1), segments=9)
        rot_about(hide, cv, (0, 0, (z0 + z1) / 2), rx=tilt, ry=tilt * 0.5)
        hide.jitter(cv, 0.01, seed=i + 4)
    lash = m.part("Lashing", "DarkLeather", "Leather")
    lash.tube(helix(-0.44, 0.42, 0.122, 2.2, 8), 0.016, segments=4)
    lash.tube(helix(-0.44, 0.42, 0.122, -2.2, 8, phase=1.3), 0.016, segments=4)
    fur = m.part("Fur", G.shade(hide_col, 0.66), "Fabric")
    rng = random.Random(5)
    for k in range(11):
        deg = k * 360 / 11 + rng.uniform(-10, 10)
        fur.horn(radial(deg) * 0.1 + V(0, 0, 0.44), radial(deg, 0.8 + rng.uniform(-0.2, 0.3)), 0.15 + rng.uniform(0, 0.06),
                 0.055, curve=(0, 0, -0.03), segments=5, steps=3)

    head = m.part("Head", "Iron", "Metal", sharp=35)
    cz = 2.3
    bv = head.box((0.95, 0.46, 0.5), (0, 0, cz), bevel=0.05)
    for v in bv:
        f = abs(v.co.x) / 0.475
        v.co.y *= 0.82 + 0.3 * f
        v.co.z = cz + (v.co.z - cz) * (0.84 + 0.3 * f)
    head.jitter(bv, 0.022, seed=7)
    for x, h, c in ((-0.28, 0.26, -0.05), (-0.08, 0.32, 0.04), (0.14, 0.28, -0.03), (0.32, 0.22, 0.05)):
        head.horn((x, 0, cz + 0.2), (x * 0.4, 0, 1), h, 0.075, curve=(c, 0.02, 0), segments=5, steps=3)

    plates = m.part("FacePlates", "DarkSteel", "Metal", sharp=35)
    for s in (-1, 1):
        pv = plates.box((0.12, 0.62, 0.7), (s * 0.5, 0, cz), bevel=0.035)
        plates.jitter(pv, 0.018, seed=8 + s)
        for y in (-0.2, 0.2):
            for z in (cz - 0.25, cz + 0.25):
                plates.ball(0.035, (s * 0.565, y, z), segments=6, rings=4)
    for s in (-1, 1):
        for x in (-0.25, 0.25):
            for z in (cz - 0.13, cz + 0.13):
                plates.ball(0.035, (x, s * 0.235, z), segments=6, rings=4)

    teeth = m.part("Teeth", "Teeth", "SmoothPlastic")
    tv = []
    for y in (-0.19, 0.0, 0.19):
        tv += teeth.horn((0.54, y, cz + 0.17), (1, y * 0.4, -0.35), 0.2, 0.055, segments=6, steps=3)
    for y in (-0.1, 0.1):
        tv += teeth.horn((0.54, y, cz - 0.17), (1, y * 0.4, 0.35), 0.18, 0.05, segments=6, steps=3)
    teeth.mirror(tv)
    return m


def golem_fist():
    """Rare, level 12: a stone fist on a bronze-cuffed haft, an amber crystal set in the back of the hand."""
    m = G.Model("GolemFist", "Weapon")
    haft = m.part("Haft", "DarkSteel", "Metal", sharp=40)
    lathe_z(haft, [(0.07, -0.46), (0.072, 1.0), (0.08, 1.62)], 10)
    grip(m, -0.45, 0.36, 0.072, color="DarkLeather")

    bronze = m.part("Bronze", "Bronze", "Metal", sharp=35)
    mace_pommel(bronze, -0.45, 0.12, 10)
    band(bronze, -0.43, 0.087, 0.05, 10)
    band(bronze, 0.41, 0.094, 0.08, 10)
    band(bronze, 1.05, 0.09, 0.06, 10)
    lathe_z(bronze, [(0.21, 1.66), (0.255, 1.68), (0.262, 1.72), (0.245, 1.79), (0.262, 1.86), (0.255, 1.9),
                     (0.21, 1.92)], 12)
    for k in range(8):
        bronze.ball(0.03, radial(k * 45 + 22.5) * 0.25 + V(0, 0, 1.79), segments=6, rings=4)

    stone = m.part("Fist", "Stone", "Slate", sharp=45)
    sv = lathe_z(stone, [(0.1, 1.5), (0.19, 1.6), (0.215, 1.8), (0.235, 2.05)], 8)
    sv += stone.box((0.58, 0.36, 0.44), (0, 0.02, 2.2), bevel=0.07, segments=1)
    for i, x in enumerate((-0.22, -0.075, 0.075, 0.22)):
        h = (0.0, 0.035, 0.02, -0.025)[i]
        sv += stone.box((0.14, 0.38, 0.18), (x, -0.01, 2.49 + h), bevel=0.05, segments=1)
        sv += stone.ball((0.07, 0.075, 0.07), (x, 0.15, 2.51 + h), segments=6, rings=4)
        sv += stone.box((0.14, 0.17, 0.3), (x, -0.24, 2.35 + h), bevel=0.05, segments=1)
    sv += stone.box((0.17, 0.2, 0.3), (-0.33, -0.1, 2.2), r=(0, -15, 0), bevel=0.06, segments=1)
    sv += stone.box((0.34, 0.15, 0.15), (-0.12, -0.36, 2.2), r=(0, 0, -8), bevel=0.05, segments=1)
    stone.jitter(sv, 0.012, seed=9)

    setting = m.part("Setting", "Gold", "Metal", sharp=35)
    setting.torus(0.13, 0.028, (0, 0.205, 2.22), r=(90, 0, 0), segments=12, sides=5)
    for k in range(4):
        a = math.radians(45 + k * 90)
        setting.horn((math.cos(a) * 0.14, 0.21, 2.22 + math.sin(a) * 0.14),
                     (-math.cos(a), 0.6, -math.sin(a)), 0.09, 0.025, segments=4, steps=2)
    amber = m.part("Amber", (255, 158, 40), "Neon", sharp=20, glow=GEM_GLOW)
    amber.gem(0.12, (0, 0.215, 2.22), r=(-90, 0, 0), facets=8, height=0.85)
    amber.gem(0.05, (0, 0, -0.75), r=(180, 0, 0), facets=6, height=1.3)
    return m


def thunder_maul():
    """Rare, level 24: a steel hammer with gold trim and yellow Neon lightning inlays."""
    m = G.Model("ThunderMaul", "Weapon")
    haft = m.part("Haft", "DarkSteel", "Metal", sharp=40)
    lathe_z(haft, [(0.072, -0.46), (0.072, 1.0), (0.078, 2.1)], 10)
    grip(m, -0.45, 0.36, 0.072, color="DarkLeather")

    cz = 2.3
    steel = m.part("Head", "Steel", "Metal", sharp=35)
    steel.box((0.6, 0.46, 0.5), (0, 0, cz), bevel=0.04)
    face_prof = [(0.21, 0.0), (0.24, 0.05), (0.24, 0.2), (0.28, 0.24), (0.28, 0.3), (0.25, 0.33), (0.0, 0.335)]
    fv = lathe_ab(steel, face_prof, (0.28, 0, cz), (0.62, 0, cz), segments=8, roll=22.5)
    steel.mirror(fv)

    gold = m.part("Gold", "Gold", "Metal", sharp=35)
    mace_pommel(gold, -0.45, 0.12, 8, roll=22.5)
    band(gold, -0.43, 0.087, 0.05, 10)
    band(gold, 0.41, 0.095, 0.08, 10)
    band(gold, 1.3, 0.09, 0.06, 10)
    for s in (-1, 1):
        lathe_ab(gold, [(0.25, 0.0), (0.262, 0.015), (0.262, 0.065), (0.25, 0.08)], (s * 0.3, 0, cz),
                 (s * 0.38, 0, cz), segments=8, roll=22.5)
    lathe_z(gold, [(0.075, 1.86), (0.11, 1.9), (0.14, 1.98), (0.15, 2.05), (0.0, 2.06)], 10)
    for deg in (0, 180):
        gold.plate([(0.07, 0.0), (0.3, 0.12), (0.34, 0.2), (0.12, 0.2)], 0.05, at=(0, 0, 1.86), r=(0, 0, deg),
                   bevel=0.012)
    lathe_z(gold, [(0.12, cz + 0.24), (0.14, cz + 0.27), (0.1, cz + 0.33), (0.0, cz + 0.34)], 10)

    bolt = m.part("Lightning", "Lightning", "Neon", sharp=30, glow={"range": 8, "brightness": 2})
    for s in (-1, 1):
        y = s * 0.235
        bolt.plate([(-0.02, 0.2), (0.14, 0.2), (0.01, 0.01), (-0.15, 0.01)], 0.03, at=(0, y, cz))
        bolt.plate([(-0.07, 0.04), (0.16, 0.04), (-0.12, -0.22)], 0.026, at=(0, y, cz))
    for s in (-1, 1):
        lathe_ab(bolt, [(0.17, 0.0), (0.12, 0.02), (0.0, 0.025)], (s * 0.62, 0, cz), (s * 0.66, 0, cz), segments=8,
                 roll=22.5)
    crystal(bolt, (0, 0, cz + 0.3), (0, 0, 1), 0.07, 0.26, sides=4, roll=45)
    return m


def infernal_morningstar():
    """Epic, level 18: a spiked obsidian ball split by Neon fire cracks, cupped in bronze flames."""
    m = G.Model("InfernalMorningstar", "Weapon")
    haft = m.part("Haft", "Obsidian", "Metal", sharp=40)
    lathe_z(haft, [(0.072, -0.46), (0.072, 1.0), (0.078, 1.95)], 10)
    grip(m, -0.45, 0.36, 0.072, color="DarkLeather")

    bronze = m.part("Bronze", "Bronze", "Metal", sharp=35)
    mace_pommel(bronze, -0.45, 0.125, 10)
    bronze.horn((0, 0, -0.7), (0, 0, -1), 0.16, 0.06, segments=6, steps=2)
    band(bronze, -0.43, 0.087, 0.05, 10)
    band(bronze, 0.41, 0.095, 0.08, 10)
    band(bronze, 1.0, 0.09, 0.06, 10)
    band(bronze, 1.5, 0.09, 0.06, 10)
    lathe_z(bronze, [(0.075, 1.84), (0.1, 1.88), (0.16, 1.96), (0.2, 2.04), (0.17, 2.09), (0.0, 2.11)], 12)
    cz, R = 2.42, 0.34
    for k in range(5):
        deg = 90 + k * 72
        bronze.horn(radial(deg) * 0.15 + V(0, 0, 1.97), radial(deg, 0.9), 0.46, 0.075,
                    curve=radial(deg) * -0.24 + V(0, 0, 0.06), segments=6, steps=6, twist=0)
        bronze.horn(radial(deg + 36) * 0.15 + V(0, 0, 1.99), radial(deg + 36, 1.4), 0.26, 0.05,
                    curve=radial(deg + 36) * -0.1, segments=5, steps=4)

    ball = m.part("Ball", (50, 42, 58), "Metal", sharp=60)
    ball.ball(R, (0, 0, cz), segments=16, rings=12)
    spikes = m.part("Spikes", (74, 66, 82), "Metal", sharp=35)
    for d in fibonacci_dirs(16, min_z=-0.6):
        spikes.horn(V(0, 0, cz) + d * R * 0.82, d, 0.34, 0.075, segments=6, steps=3)
    spikes.horn((0, 0, cz + R * 0.8), (0, 0, 1), 0.38, 0.08, segments=6, steps=3)

    fire = m.part("FireCracks", "Ember", "Neon", glow={"range": 8, "brightness": 2})
    rng = random.Random(4)
    for d in fibonacci_dirs(6):
        pts = sphere_crack((0, 0, cz), R + 0.004, d, 6, 0.1, rng)
        fire.tube(pts, [0.025, 0.038, 0.036, 0.034, 0.028, 0.02, 0.0], segments=5)
        branch = sphere_crack((0, 0, cz), R + 0.004, (pts[3] - V(0, 0, cz)), 3, 0.08, rng, wiggle=1.5)
        fire.tube(branch, [0.022, 0.018, 0.012, 0.0], segments=4)
    fire.gem(0.06, (0, 0, -0.62), facets=6, height=0.8)
    return m


def kingbreaker():
    """Legendary, level 28: a gold crown for a head, set with gems, a Neon gold core and a floating halo."""
    m = G.Model("Kingbreaker", "Weapon")
    royal = (150, 26, 44)
    haft = m.part("Haft", "Obsidian", "Metal", sharp=40)
    lathe_z(haft, [(0.074, -0.46), (0.074, 1.0), (0.08, 1.7)], 10)
    g = grip(m, -0.45, 0.36, 0.074, color=royal, material="Fabric")

    gold = m.part("Gold", "Gold", "Metal", sharp=35)
    lathe_z(gold, [(0.0, -0.8), (0.07, -0.79), (0.13, -0.72), (0.15, -0.63), (0.12, -0.55), (0.085, -0.5),
                   (0.095, -0.46), (0.0, -0.45)], 12)
    band(gold, -0.43, 0.09, 0.05, 12)
    band(gold, 0.41, 0.1, 0.09, 12)
    gold.tube(helix(0.48, 1.55, 0.076, 2.5, 8), 0.016, segments=4)
    band(gold, 1.0, 0.092, 0.05, 12)

    zc = 1.62  # crown base
    lathe_z(gold, [(0.08, zc), (0.105, zc + 0.04), (0.1, zc + 0.1), (0.13, zc + 0.14), (0.2, zc + 0.22),
                   (0.32, zc + 0.3), (0.41, zc + 0.36), (0.46, zc + 0.38), (0.465, zc + 0.43), (0.44, zc + 0.45),
                   (0.44, zc + 0.62), (0.465, zc + 0.64), (0.465, zc + 0.69), (0.4, zc + 0.7), (0.0, zc + 0.7)], 16)
    top = zc + 0.69
    tall = [(-0.12, 0.0), (0.12, 0.0), (0.07, 0.24), (0.0, 0.5), (-0.07, 0.24)]
    for k in range(8):
        deg = k * 45 + 22.5
        is_tall = k % 2 == 0
        s = 1.0 if is_tall else 0.6
        pos = radial(deg) * 0.43 + V(0, 0, top - 0.04)
        gold.plate([(x * s, z * s) for x, z in tall], 0.06, at=pos, r=(-14, 0, deg - 90), bevel=0.012)
        if is_tall:
            tip = pos + radial(deg) * (0.5 * math.sin(math.radians(14))) + V(0, 0, 0.5 * math.cos(math.radians(14)))
            gold.ball(0.045, tip, segments=8, rings=6)
    core_z = top + 0.18
    for deg in (0, 90):
        a = radial(deg)
        pts = [a * (0.42 * math.cos(math.pi * i / 12)) + V(0, 0, top + 0.5 * math.sin(math.pi * i / 12))
               for i in range(13)]
        gold.tube(pts, 0.032, segments=6)
    gold.ball(0.075, (0, 0, top + 0.55), segments=10, rings=8)

    gems = {"Ruby": m.part("Rubies", "Ruby", "Glass", sharp=20), "Sapphire": m.part("Sapphires", "Sapphire", "Glass",
                                                                                     sharp=20)}
    for k in range(8):
        deg = k * 45 + 22.5
        big = k % 2 == 0
        part = gems["Ruby" if k % 4 in (0, 1) else "Sapphire"]
        r = 0.075 if big else 0.045
        part.gem(r, radial(deg) * 0.44 + V(0, 0, zc + 0.535), r=G.aim(radial(deg)), facets=6, height=0.7)
    gems["Ruby"].gem(0.06, (0, 0, -0.84), r=(180, 0, 0), facets=6, height=1.2)
    crystal(gems["Ruby"], (0, 0, top + 0.6), (0, 0, 1), 0.06, 0.26, sides=6)

    glow = m.part("Core", (255, 228, 130), "Neon", glow={"range": 12, "brightness": 2.5})
    glow.ball(0.27, (0, 0, core_z), segments=14, rings=10)
    glow.torus(0.76, 0.024, (0, 0, zc + 0.56), r=(24, -10, 0), segments=32, sides=6)

    # Royal ribbon tied under the crown.
    g.ball((0.1, 0.1, 0.06), (0, 0, zc + 0.04), segments=10, rings=5)
    for s in (-1, 1):
        g.tube([(s * 0.06, 0.06, zc + 0.02), (s * 0.12, 0.1, zc - 0.15), (s * 0.13, 0.12, zc - 0.35),
                (s * 0.16, 0.12, zc - 0.5)], [0.045, 0.045, 0.042, 0.05], segments=4,
               profile=[(1, 0.25), (-1, 0.25), (-1, -0.25), (1, -0.25)])
    return m


# --------------------------------------------------------------------------------------------------------------------
# Staves (~6.5 long; the hand is a third of the way up)


def apprentice_staff():
    """Common, level 1: a plain wooden staff whose carved prongs hold a small violet crystal."""
    m = G.Model("ApprenticeStaff", "Weapon")
    wood = m.part("Shaft", "LightWood", "Wood", sharp=60)
    lathe_z(wood, [(0.07, -1.9), (0.08, -1.0), (0.085, 1.0), (0.085, 3.6), (0.095, 4.15), (0.12, 4.38),
                   (0.13, 4.48), (0.115, 4.54), (0.0, 4.56)], 10)
    for k in range(4):
        deg = 45 + k * 90
        wood.horn(radial(deg) * 0.1 + V(0, 0, 4.44), radial(deg, 2.2), 0.5, 0.046,
                  curve=radial(deg) * -0.1, segments=6, steps=4)
    iron = m.part("Ferrule", "Iron", "Metal", sharp=40)
    staff_ferrule(iron, -2.06, 0.072, 0.22)
    grip(m, -0.45, 0.45, 0.085, per_turn=7)
    twine = m.part("Twine", "Cloth", "Fabric", sharp=60)
    strap_wrap(twine, 3.95, 4.2, 0.093, pitch=0.055, thick=0.022, per_turn=8)
    gem = m.part("Crystal", (176, 110, 255), "Neon", sharp=20, glow=GEM_GLOW)
    crystal(gem, (0, 0, 4.42), (0, 0, 1), 0.125, 0.58, sides=6)
    return m


def oak_staff():
    """Common, level 10: a knotted oak staff, a green crystal held in its roots."""
    m = G.Model("OakStaff", "Weapon")
    pts, radii = gnarled(-2.0, 4.3, 16, 0.045, 1.2, 0.08, 0.1, seed=2)
    wood = m.part("Shaft", "Wood", "Wood", sharp=70)
    sv = wood.tube(pts, radii, segments=9)
    wood.jitter(sv, 0.01, seed=3)
    wood.horn(path_at(pts, 2.45) + radial(20) * 0.06, radial(20, 1.0), 0.26, 0.05, curve=(0, 0, 0.05),
              segments=6, steps=3)
    knots = m.part("Knots", G.shade("Wood", 0.62), "Wood")
    for z, deg, s in ((-1.3, 200, 0.05), (1.2, 70, 0.06), (1.9, 250, 0.055), (3.3, 140, 0.06)):
        knot(knots, path_at(pts, z), deg, z, s, lerp(0.08, 0.1, (z + 2) / 6.3))
    grip(m, -0.45, 0.45, 0.09)

    top = pts[-1]
    rv = wood.ball((0.15, 0.15, 0.13), top + V(0, 0, -0.06), segments=10, rings=6)
    wood.jitter(rv, 0.012, seed=4)
    roots = m.part("Roots", G.shade("Wood", 0.85), "Wood", sharp=70)
    for k in range(5):
        deg = k * 72 + 10
        d = radial(deg)
        path = [top + d * 0.05 + V(0, 0, -0.2), top + d * 0.17 + V(0, 0, 0.02), top + d * 0.255 + V(0, 0, 0.25),
                top + d * 0.245 + V(0, 0, 0.47), top + d * 0.19 + V(0, 0, 0.64), top + d * 0.22 + V(0, 0, 0.76)]
        roots.tube(path, [0.058, 0.052, 0.045, 0.036, 0.026, 0.01], segments=6)
    leaves = m.part("Leaves", "Moss", "SmoothPlastic", sharp=60)
    for deg, tilt in ((60, 0.5), (200, 0.3), (310, 0.7)):
        d = radial(deg)
        leaf(leaves, top + d * 0.18 + V(0, 0, -0.04), d + V(0, 0, tilt), 0.4, 0.2, face=V(0, 0, 1))
    gem = m.part("Crystal", (110, 228, 96), "Neon", sharp=20, glow=GEM_GLOW)
    crystal(gem, top + V(0, 0, -0.1), (0.04, 0.02, 1), 0.17, 0.88, sides=6, roll=12)
    return m


def ironwood_staff():
    """Common, level 20: a dark ironwood staff bound with iron bands, a blue orb held in iron prongs."""
    m = G.Model("IronwoodStaff", "Weapon")
    wood = m.part("Shaft", (68, 46, 34), "Wood", sharp=40)
    lathe_z(wood, [(0.08, -1.9), (0.085, 0.0), (0.088, 4.3)], 8, roll=22.5)
    iron = m.part("Iron", "Iron", "Metal", sharp=40)
    lathe_z(iron, [(0.0, -2.12), (0.04, -2.1), (0.08, -2.0), (0.1, -1.92), (0.1, -1.76), (0.085, -1.72)], 8,
            roll=22.5)
    for z in (-1.15, -0.5, 0.5, 1.45, 1.57, 2.75, 2.87, 3.75):
        band(iron, z, 0.1, 0.07 if z not in (1.45, 1.57, 2.75, 2.87) else 0.05, 8, roll=22.5)
    grip(m, -0.45, 0.45, 0.088, color="DarkLeather")
    lathe_z(iron, [(0.088, 4.12), (0.11, 4.18), (0.135, 4.3), (0.135, 4.38), (0.1, 4.44), (0.0, 4.46)], 8,
            roll=22.5)
    oc = V(0, 0, 4.7)
    for k in range(4):
        d = radial(45 + k * 90)
        path = [d * 0.08 + V(0, 0, 4.36), d * 0.21 + V(0, 0, 4.48), d * 0.265 + V(0, 0, 4.7),
                d * 0.2 + V(0, 0, 4.9), d * 0.09 + V(0, 0, 4.97)]
        iron.tube(path, [0.042, 0.04, 0.034, 0.028, 0.014], segments=6)
    orb = m.part("Orb", (70, 150, 255), "Neon", glow={"range": 8, "brightness": 1.5})
    orb.ball(0.22, oc, segments=14, rings=10)
    return m


def ember_staff():
    """Uncommon, level 6: charred wood with smouldering cracks, an ember crystal gripped in a dragon claw."""
    m = G.Model("EmberStaff", "Weapon")
    char = (54, 40, 36)
    pts, radii = gnarled(-2.0, 4.25, 16, 0.035, 1.4, 0.078, 0.095, seed=5)
    wood = m.part("Shaft", char, "Wood", sharp=70)
    sv = wood.tube(pts, radii, segments=8)
    wood.jitter(sv, 0.012, seed=6)

    embers = m.part("Embers", "Ember", "Neon", glow={"range": 5, "brightness": 1})
    rng = random.Random(8)
    for z, deg, n in ((3.55, 60, 4), (3.1, 220, 3), (2.55, 120, 3), (-1.55, 300, 3), (-1.2, 100, 3)):
        path = []
        for i in range(n + 1):
            zz = z + i * 0.13
            path.append(path_at(pts, zz) + radial(deg + rng.uniform(-28, 28)) * (lerp(0.078, 0.095, (zz + 2) / 6.25)
                                                                                  + 0.004))
        embers.tube(path, [0.0] + [0.022] * (n - 1) + [0.0], segments=4)
    grip(m, -0.45, 0.45, 0.088, color=(132, 40, 34), material="Fabric")

    top = pts[-1]
    claw_col = (96, 42, 34)
    claw = m.part("Claw", claw_col, "SmoothPlastic", sharp=70)
    claw.ball((0.14, 0.14, 0.17), top + V(0, 0, 0.02), segments=10, rings=6)
    talons = m.part("Talons", "Bone", "SmoothPlastic", sharp=60)
    for deg in (30, 150, 270):
        d = radial(deg)
        path = [top + d * 0.08 + V(0, 0, 0.06), top + d * 0.2 + V(0, 0, 0.17), top + d * 0.245 + V(0, 0, 0.36),
                top + d * 0.215 + V(0, 0, 0.55), top + d * 0.14 + V(0, 0, 0.68)]
        claw.tube(path, [0.06, 0.054, 0.046, 0.038, 0.032], segments=6)
        claw.ball(0.06, path[1], segments=8, rings=5)
        claw.ball(0.044, path[3], segments=8, rings=5)
        talons.horn(path[-1] - d * 0.01, -d * 0.6 + V(0, 0, 0.8), 0.26, 0.04, curve=-d * 0.12 - V(0, 0, 0.05),
                    segments=6, steps=5)
    gem = m.part("Crystal", (255, 128, 36), "Neon", sharp=20, glow={"range": 8, "brightness": 1.5})
    crystal(gem, top + V(0, 0, 0.08), (0, 0, 1), 0.15, 0.74, sides=6, roll=15)
    return m


def frostwood_staff():
    """Uncommon, level 16: pale frostwood with a fur cuff, crowned and studded with ice shards."""
    m = G.Model("FrostwoodStaff", "Weapon")
    pale = (214, 224, 232)
    pts, radii = gnarled(-1.85, 4.25, 16, 0.03, 1.0, 0.078, 0.095, seed=7)
    wood = m.part("Shaft", pale, "Wood", sharp=70)
    wood.tube(pts, radii, segments=9)
    top = pts[-1]
    wood.ball((0.12, 0.12, 0.1), top, segments=10, rings=6)

    ice = m.part("IceShards", (196, 236, 255), "Ice", sharp=20, transparency=0.15)
    core = m.part("IceCore", (130, 220, 255), "Neon", sharp=20, glow={"range": 8, "brightness": 1.5})
    crystal(core, top - V(0, 0, 0.06), (0, 0, 1), 0.13, 1.05, sides=6)
    for k in range(7):
        deg = k * 360 / 7 + 15
        tall = k % 2 == 0
        crystal(ice, top + radial(deg) * 0.07 - V(0, 0, 0.05), radial(deg, 1.25 if tall else 0.45),
                0.09 if tall else 0.07, 0.72 if tall else 0.4, sides=5, roll=deg)
    for k in range(5):
        deg = k * 72 + 40
        crystal(ice, top + radial(deg) * 0.09 - V(0, 0, 0.12), radial(deg, -0.15), 0.05, 0.24, sides=5, roll=deg)
    for z, deg, h in ((2.7, 30, 0.22), (2.76, 150, 0.16), (2.66, 260, 0.13), (-1.35, 250, 0.18), (-1.3, 20, 0.12)):
        c = path_at(pts, z) + radial(deg) * 0.06
        crystal(ice, c, radial(deg, 1.1), 0.042, h, sides=5, roll=deg)
    crystal(ice, pts[0] + V(0, 0, 0.08), (0, 0, -1), 0.075, 0.34, sides=6)

    silver = m.part("Silver", "Silver", "Metal", sharp=40)
    for z, r in ((-1.75, 0.09), (-0.48, 0.096), (0.48, 0.1), (3.95, 0.104), (4.05, 0.104)):
        band(silver, z, r, 0.06, 10, at=(path_at(pts, z).x, path_at(pts, z).y))
    grip(m, -0.45, 0.45, 0.088, color=(78, 108, 150))
    fur = m.part("Fur", (242, 242, 246), "Fabric", sharp=70)
    rng = random.Random(9)
    c = path_at(pts, 0.56)
    for k in range(12):
        deg = k * 30 + rng.uniform(-8, 8)
        fur.horn(c + radial(deg) * 0.08 + V(0, 0, 0.02), radial(deg, -0.35 + rng.uniform(-0.2, 0.2)),
                 0.13 + rng.uniform(0, 0.05), 0.06, curve=(0, 0, -0.04), segments=5, steps=3)
    return m


def stormglass_staff():
    """Rare, level 12: a glass orb of trapped lightning in a copper cage, copper coils down the shaft."""
    m = G.Model("StormglassStaff", "Weapon")
    wood = m.part("Shaft", "DarkWood", "Wood", sharp=60)
    lathe_z(wood, [(0.075, -1.85), (0.08, 0.0), (0.085, 4.15)], 10)
    copper = m.part("Copper", "Copper", "Metal", sharp=40)
    lathe_z(copper, [(0.0, -2.12), (0.04, -2.1), (0.085, -2.0), (0.095, -1.9), (0.095, -1.78), (0.08, -1.74)], 10)
    copper.tube(helix(3.32, 3.98, 0.1, 8, 6), 0.022, segments=4)
    copper.tube(helix(0.56, 0.84, 0.1, 3, 6), 0.02, segments=4)
    copper.tube(helix(-1.58, -1.32, 0.096, 3, 6), 0.02, segments=4)
    for z, r in ((3.26, 0.105), (4.04, 0.105), (0.5, 0.1), (0.9, 0.1), (-0.48, 0.096)):
        band(copper, z, r, 0.05, 10)
    lathe_z(copper, [(0.085, 4.1), (0.12, 4.15), (0.165, 4.25), (0.175, 4.32), (0.135, 4.37), (0.0, 4.38)], 12)
    oc, orr = V(0, 0, 4.64), 0.27
    for k in range(4):
        d = radial(45 + k * 90)
        cage = []
        for i in range(9):
            phi = math.radians(lerp(-58, 84, i / 8))
            cage.append(oc + d * ((orr + 0.03) * math.cos(phi)) + V(0, 0, (orr + 0.03) * math.sin(phi)))
        copper.tube(cage, 0.024, segments=4)
    copper.torus(orr + 0.03, 0.022, oc, segments=20, sides=4)
    lathe_z(copper, [(0.0, oc.z + 0.26), (0.06, oc.z + 0.28), (0.065, oc.z + 0.32), (0.03, oc.z + 0.36),
                     (0.016, oc.z + 0.6), (0.0, oc.z + 0.62)], 8)
    grip(m, -0.45, 0.45, 0.083, per_turn=6)

    glass = m.part("Glass", (196, 226, 255), "Glass", transparency=0.5)
    glass.ball(orr, oc, segments=14, rings=9)
    bolt = m.part("Lightning", (255, 240, 130), "Neon", glow={"range": 10, "brightness": 2})
    bolt.ball(0.065, oc, segments=8, rings=6)
    rng = random.Random(14)
    for d in fibonacci_dirs(6):
        bolt.tube(jagged(oc, oc + d * orr * 0.9, 4, 0.045, rng), [0.028, 0.024, 0.02, 0.014, 0.0], segments=4)
    bolt.ball(0.035, oc + V(0, 0, 0.62), segments=8, rings=6)
    gems = m.part("Topaz", "Topaz", "Glass", sharp=20)
    for deg in (90, 270):
        gems.gem(0.045, radial(deg) * 0.17 + V(0, 0, 4.28), r=G.aim(radial(deg)), facets=6, height=0.8)
    return m


def spiritbloom_staff():
    """Rare, level 24: a flowering branch cradling a glowing spirit bud, bound in gold with an emerald."""
    m = G.Model("SpiritbloomStaff", "Weapon")
    bark = (176, 150, 112)
    pts, radii = gnarled(-1.95, 4.1, 16, 0.045, 0.8, 0.076, 0.09, seed=12)
    wood = m.part("Branch", bark, "Wood", sharp=70)
    wood.tube(pts, radii, segments=8)
    top = pts[-1]
    leaves = m.part("Leaves", "Grass", "SmoothPlastic", sharp=60)
    petals = m.part("Petals", (250, 196, 216), "SmoothPlastic", sharp=70)
    spirit = m.part("Spirit", (176, 255, 226), "Neon", glow={"range": 10, "brightness": 2})

    def blossom(at, n, size):
        n = V(n).normalized()
        u = n.cross(V(0, 0, 1))
        if u.length < 1e-3:
            u = V(1, 0, 0)
        u.normalize()
        w = n.cross(u)
        for i in range(5):
            a = 2 * math.pi * i / 5
            pd = (u * math.cos(a) + w * math.sin(a)) * 0.85 + n * 0.45
            petals.ball((size * 0.55, size * 0.18, size), at + pd.normalized() * size * 0.85, r=basis(pd, n),
                        segments=6, rings=3)
        spirit.ball(size * 0.35, at + n * size * 0.15, segments=6, rings=4)

    # three branches curl up around the bud and burst into blossom
    for k in range(3):
        deg = 90 + k * 120
        d = radial(deg)
        path = [top - V(0, 0, 0.12) + d * 0.02, top + d * 0.15 + V(0, 0, 0.08), top + d * 0.3 + V(0, 0, 0.3),
                top + d * 0.33 + V(0, 0, 0.55), top + d * 0.42 + V(0, 0, 0.72)]
        wood.tube(path, [0.075, 0.062, 0.052, 0.042, 0.032], segments=7)
        blossom(path[-1], path[-1] - path[-2], 0.13)
        leaf(leaves, path[2] + d * 0.03, d * 1.0 + V(0, 0, 0.25) + radial(deg + 90) * 0.6, 0.34, 0.17,
             face=V(0, 0, 1))
        leaf(leaves, path[1] + d * 0.03, d * 1.0 - V(0, 0, 0.1) + radial(deg - 90) * 0.7, 0.28, 0.15,
             face=V(0, 0, 1))
    # side twigs with leaves
    for z, deg in ((2.35, 20), (-0.95, 200)):
        base = path_at(pts, z) + radial(deg) * 0.06
        tip = base + radial(deg, 1.1).normalized() * 0.34
        wood.horn(base, radial(deg, 1.1), 0.36, 0.035, segments=6, steps=3)
        leaf(leaves, tip - radial(deg, 1.1).normalized() * 0.04, radial(deg, 0.5), 0.28, 0.14, face=V(0, 0, 1))
        leaf(leaves, tip - radial(deg, 1.1).normalized() * 0.12, radial(deg + 50, 0.9), 0.22, 0.12,
             face=V(0, 0, 1))

    # the spirit bud: a glowing core inside five half-open petals
    bz = top.z + 0.12
    bud = V(top.x, top.y, bz)
    spirit.lathe([(0.0, 0.0), (0.12, 0.07), (0.17, 0.19), (0.15, 0.33), (0.08, 0.46), (0.0, 0.56)], bud,
                 segments=10)
    for i in range(5):
        deg = 90 + i * 72
        d = radial(deg)
        pd = d * 0.55 + V(0, 0, 1)
        petals.ball((0.12, 0.03, 0.23), bud + V(0, 0, 0.19) + d * 0.17, r=basis(pd, d), segments=8, rings=5)
        leaves.horn(bud - V(0, 0, 0.02) + d * 0.07, d * 0.9 + V(0, 0, 0.45), 0.18, 0.05, segments=5, steps=3)
    for off, s in ((V(0.3, 0.12, 0.62), 0.035), (V(-0.26, -0.05, 0.78), 0.03), (V(0.05, 0.28, 0.9), 0.026),
                   (V(-0.12, -0.24, 0.5), 0.028)):
        spirit.ball(s, bud + off, segments=6, rings=4)

    gold = m.part("Gold", "Gold", "Metal", sharp=35)
    for z, h in ((3.78, 0.1), (3.92, 0.04), (0.5, 0.07), (-0.5, 0.06)):
        c = path_at(pts, z)
        band(gold, z, lerp(0.076, 0.09, (z + 1.95) / 6.05) + 0.02, h, 12, at=(c.x, c.y))
    c = path_at(pts, 3.78)
    for deg in (30, 150, 270):
        leaf(gold, c + radial(deg) * 0.1 + V(0, 0, 0.02), radial(deg, 4.0), 0.24, 0.09, thickness=0.02,
             face=radial(deg), cup=-0.015)
    c0 = path_at(pts, -1.95)
    staff_ferrule(gold, -2.1, 0.08, 0.22, 10, at=(c0.x, c0.y))
    emerald = m.part("Emerald", "Emerald", "Glass", sharp=20)
    emerald.gem(0.055, c + radial(90) * 0.105, r=G.aim(radial(90)), facets=6, height=0.8)
    emerald.gem(0.045, c + radial(270) * 0.105, r=G.aim(radial(270)), facets=6, height=0.8)
    grip(m, -0.45, 0.45, 0.086, color=(118, 148, 96), material="Fabric", per_turn=6)
    return m


def twisted_loft(part, z0, z1, r, lobes=3, depth=0.25, twist=3.0, n=36, per=12):
    rings = []
    for i in range(n + 1):
        t = i / n
        ang0 = 2 * math.pi * twist * t
        ring = []
        for k in range(per):
            a = 2 * math.pi * k / per
            rad = r * (1 + depth * math.cos(lobes * a))
            ring.append(V(math.cos(a + ang0) * rad, math.sin(a + ang0) * rad, lerp(z0, z1, t)))
        rings.append(ring)
    return part.loft(rings)


def hexweaver_staff():
    """Epic, level 18: a twisted black staff, its claws holding a violet orb inside a floating hex sigil."""
    m = G.Model("HexweaverStaff", "Weapon")
    black = (40, 34, 50)
    shaft = m.part("Shaft", black, "Metal", sharp=50)
    twisted_loft(shaft, -1.85, 4.1, 0.078, twist=3.0)
    silver = m.part("Silver", "Silver", "Metal", sharp=35)
    lathe_z(silver, [(0.0, -2.32), (0.025, -2.24), (0.085, -1.98), (0.105, -1.88), (0.1, -1.82), (0.085, -1.8)], 8,
            roll=22.5)
    for z, r, h in ((-1.3, 0.1, 0.06), (-0.5, 0.104, 0.06), (0.5, 0.104, 0.06), (1.6, 0.1, 0.05),
                    (2.8, 0.1, 0.05)):
        band(silver, z, r, h, 12)
    lathe_z(silver, [(0.08, 3.8), (0.105, 3.84), (0.105, 3.98), (0.13, 4.04), (0.17, 4.14), (0.175, 4.2),
                     (0.13, 4.25), (0.0, 4.27)], 12)
    for k in range(3):
        deg = 150 + k * 120
        silver.horn(radial(deg) * 0.15 + V(0, 0, 4.14), radial(deg, -0.9), 0.32, 0.045,
                    curve=radial(deg) * 0.08 + V(0, 0, 0.08), segments=5, steps=4)
    grip(m, -0.45, 0.45, 0.09, color=(66, 40, 90), material="Fabric", per_turn=6)

    oc, orr = V(0, 0, 4.66), 0.2
    for k in range(3):
        deg = 90 + k * 120
        d = radial(deg)
        path = [d * 0.07 + V(0, 0, 4.16), d * 0.19 + V(0, 0, 4.36), d * 0.26 + V(0, 0, 4.6),
                d * 0.22 + V(0, 0, 4.8), d * 0.12 + V(0, 0, 4.92), d * 0.03 + V(0, 0, 4.93)]
        shaft.tube(path, [0.06, 0.052, 0.044, 0.035, 0.022, 0.0], segments=6)

    arcane = m.part("Arcane", (178, 112, 255), "Neon", sharp=30, glow={"range": 10, "brightness": 2})
    arcane.ball(orr, oc, segments=14, rings=10)
    sig = hex_band(arcane, 0.62, 0.55, 0.03)
    for k in range(6):
        d = radial(k * 60)
        sig += arcane.gem(0.055, d * 0.67, r=G.aim(d), facets=4, height=1.4)
        sig += arcane.box((0.13, 0.022, 0.012), d.lerp(radial(k * 60 + 60), 0.5) * 0.52, r=(0, 0, k * 60 + 120))
    sig += arcane.torus(0.44, 0.012, (0, 0, 0), segments=24, sides=4)
    arcane.transform(sig, G.place(oc + V(0, 0, 0.02), (22, -8, 0)))
    for k in range(6):
        d = radial(k * 60 + 30)
        arcane.gem(0.026, d * 0.104 + V(0, 0, 3.91), r=G.aim(d), facets=4, height=1.6)
    return m


def soulreaper_staff():
    """Legendary, level 28: a bone staff crowned with a horned skull burning with green soul fire, a bone scythe
    blade with a glowing edge sweeping from its temple."""
    m = G.Model("SoulreaperStaff", "Weapon")
    bone_col = (234, 226, 204)
    soul = (110, 255, 140)
    shaft = m.part("Bone", bone_col, "SmoothPlastic", sharp=60)
    prof = [(0.07, -1.85), (0.075, 0.6)]
    z = 0.78
    while z < 4.0:
        prof += [(0.077, z - 0.12), (0.1, z - 0.05), (0.1, z + 0.02), (0.079, z + 0.1)]
        z += 0.42
    prof.append((0.085, 4.25))
    lathe_z(shaft, prof, 10)

    gold = m.part("Gold", (214, 160, 60), "Metal", sharp=35)
    lathe_z(gold, [(0.0, -2.38), (0.03, -2.28), (0.085, -2.02), (0.1, -1.92), (0.1, -1.86), (0.08, -1.83)], 8,
            roll=22.5)
    band(gold, -0.48, 0.09, 0.06, 10)
    band(gold, 0.5, 0.092, 0.08, 10)
    lathe_z(gold, [(0.085, 4.12), (0.12, 4.18), (0.17, 4.28), (0.18, 4.34), (0.14, 4.4), (0.0, 4.41)], 12)
    grip(m, -0.45, 0.45, 0.077, color="Black", per_turn=6)

    # the skull, facing +Y (modelled small, then scaled up about its chin)
    sk = m.part("Skull", bone_col, "SmoothPlastic", sharp=70)
    teeth = m.part("Teeth", "Teeth", "SmoothPlastic")
    dark = m.part("Sockets", "Black", "SmoothPlastic")
    fire = m.part("SoulFire", soul, "Neon", glow={"range": 12, "brightness": 2.5})
    skv = sk.ball((0.23, 0.26, 0.24), (0, 0, 4.72), segments=14, rings=10)
    skv += sk.ball((0.16, 0.13, 0.12), (0, 0.14, 4.56), segments=10, rings=6)
    skv += sk.box((0.22, 0.16, 0.075), (0, 0.13, 4.44), bevel=0.03, segments=1)
    for s in (-1, 1):
        skv += sk.ball((0.065, 0.06, 0.05), (s * 0.135, 0.17, 4.6), segments=8, rings=5)
        skv += sk.horn((s * 0.17, -0.02, 4.84), (s * 1.0, -0.6, 0.5), 0.46, 0.075, curve=(s * -0.04, -0.14, 0.2),
                       segments=7, steps=6)
    tv = []
    for i in range(6):
        tv += teeth.box((0.032, 0.03, 0.05), (-0.1 + i * 0.04, 0.24, 4.49), bevel=0.008, segments=1)
    dv = []
    for s in (-1, 1):
        dv += dark.ball((0.068, 0.04, 0.06), (s * 0.085, 0.222, 4.67), segments=10, rings=6)
    dv += dark.ball((0.026, 0.02, 0.036), (0, 0.262, 4.585), segments=8, rings=5)
    ev = []
    for s in (-1, 1):
        ev += fire.ball(0.032, (s * 0.085, 0.25, 4.67), segments=8, rings=6)
    grow = Matrix.Translation(V(0, 0, 4.41)) @ Matrix.Diagonal((1.18, 1.18, 1.18, 1.0)) @ Matrix.Translation(
        V(0, 0, -4.41))
    for part, verts in ((sk, skv), (teeth, tv), (dark, dv), (fire, ev)):
        part.transform(verts, grow)

    # soul fire rising off the crown: S-curved tongues that lick up and curl, plus loose wisps
    fz = 4.9
    fire.ball((0.25, 0.27, 0.15), (0, -0.03, fz + 0.1), segments=10, rings=6)
    for base, length, r0, lean, sway in (
        ((0.0, -0.03, fz), 0.95, 0.23, (-0.1, 0.0), (0.13, 0.0)),
        ((0.14, 0.02, fz), 0.6, 0.15, (0.26, 0.04), (-0.09, 0.0)),
        ((-0.15, -0.02, fz), 0.68, 0.16, (-0.28, -0.02), (0.1, 0.0)),
        ((0.02, -0.18, fz), 0.56, 0.14, (0.06, -0.22), (0.0, 0.08)),
        ((0.03, 0.15, fz - 0.03), 0.38, 0.12, (0.1, 0.16), (-0.06, 0.0)),
    ):
        pts, radii = [], []
        for i in range(8):
            t = i / 7
            s = math.sin(math.pi * 1.5 * t)
            pts.append(V(base) + V(lean[0] * t * t + sway[0] * s, lean[1] * t * t + sway[1] * s, length * t))
            radii.append(r0 * (1 - t) ** 1.1)
        fire.tube(pts, radii, segments=7)
    for at, s in ((V(0.16, 0.02, fz + 0.86), 0.045), (V(-0.24, -0.06, fz + 0.9), 0.04)):
        fire.lathe([(0.0, 0.0), (s, s * 0.8), (s * 0.7, s * 2.2), (0.0, s * 3.4)], at, segments=6)

    # scythe blade from the skull's left temple, edge down, tip hooking down
    blade = m.part("Blade", (222, 212, 186), "SmoothPlastic", sharp=35)
    stations = [(0.0, 0.09, 0.15, 0.0), (0.35, 0.1, 0.2, 0.02), (0.75, 0.09, 0.21, 0.07), (1.1, 0.07, 0.18, 0.16),
                (1.4, 0.05, 0.14, 0.3), (1.62, 0.03, 0.09, 0.46), (1.8, 0.0, 0.0, 0.64)]
    bm = G.place((-0.16, -0.02, 4.8), (0, 90, 180))
    blade.blade(stations, thickness=0.06, edge=0.4, single_edge=True, at=(-0.16, -0.02, 4.8), r=(0, 90, 180))
    rings = []
    for z, _left, right, xo in stations:
        rings.append([bm @ V(xo + right * 0.62, -0.034, z), bm @ V(xo + right + 0.04, 0.0, z),
                      bm @ V(xo + right * 0.62, 0.034, z)])
    rings[-1] = [rings[-1][1]] * 3
    fire.loft(rings)
    gold.torus(0.13, 0.04, (-0.27, -0.02, 4.8), r=(0, 90, 0), segments=12, sides=6)
    gold.gem(0.05, (-0.27, 0.12, 4.8), r=(-90, 0, 0), facets=6, height=0.9)

    # tattered black cloth hanging from the collar
    rag = m.part("Rags", (34, 30, 40), "Fabric")
    for deg, length in ((215, 0.62), (250, 0.5), (300, 0.56)):
        d = radial(deg)
        rv = rag.plate([(-0.07, 0.0), (0.07, 0.0), (0.075, -length * 0.8), (0.02, -length), (-0.05, -length * 0.85)],
                       0.02, at=d * 0.17 + V(0, 0, 4.3), r=(0, 0, deg - 90))
        rag.bend(rv, lambda co, d=d: d * (0.08 * max(0.0, 4.3 - co.z)))
        rag.jitter(rv, 0.01, seed=deg)
    return m


BUILDERS = [
    ("WoodenClub", wooden_club),
    ("IronMace", iron_mace),
    ("FlangedMace", flanged_mace),
    ("SpikedCudgel", spiked_cudgel),
    ("HobCrusher", hob_crusher),
    ("GolemFist", golem_fist),
    ("ThunderMaul", thunder_maul),
    ("InfernalMorningstar", infernal_morningstar),
    ("Kingbreaker", kingbreaker),
    ("ApprenticeStaff", apprentice_staff),
    ("OakStaff", oak_staff),
    ("IronwoodStaff", ironwood_staff),
    ("EmberStaff", ember_staff),
    ("FrostwoodStaff", frostwood_staff),
    ("StormglassStaff", stormglass_staff),
    ("SpiritbloomStaff", spiritbloom_staff),
    ("HexweaverStaff", hexweaver_staff),
    ("SoulreaperStaff", soulreaper_staff),
]

models = [fn() for name, fn in BUILDERS if G.wanted(name)]
G.save_batch("WeaponsC", models, "Weapons")
