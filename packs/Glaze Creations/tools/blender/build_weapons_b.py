# Weapons, batch B: katanas, rapiers and daggers (AGENTS.md > Models).
#
#   blender --background --factory-startup --python tools/blender/build_weapons_b.py -- [--preview <folder>]
#                                                                                      [--only Name1,Name2]
#
# Writes art/Weapons/WeaponsB.{blend,fbx} and src/server/Modules/AssetManifests/WeaponsB.luau (see
# tools/blender/README.md). Weapon convention: the grip (where the hand closes) is at the origin, the blade points
# up +Z, the edge (width) runs along X and the flat (thickness) along Y. Detail grows with rarity: Common is plain
# and practical, Uncommon themed, Rare adds gems and fine metal, Epic glows with an ornate guard, Legendary gets a
# unique silhouette, gold and a glowing core.
import math
import os
import sys

import bmesh
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402

G.reset()

PI = math.pi
TAU = 2 * math.pi

BRASS = (212, 168, 80)
ROSE_GOLD = (236, 164, 140)
SAME = (232, 224, 204)  # the pale ray-skin under a katana's cord wrap
LACQUER = (34, 28, 38)  # black lacquer
GEM_SHINE = 0.25  # reflectance for cut (non-glowing) gems


# ----------------------------------------------------------------------------------------------------------------------
# Small helpers


def lerp(a, b, t):
    return a + (b - a) * t


def basis(x_axis, z_axis, at=(0, 0, 0)):
    """4x4 matrix whose local Z points along z_axis and local X along x_axis (made perpendicular), placed at `at`."""
    z = V(z_axis).normalized()
    x = V(x_axis)
    x = (x - z * x.dot(z)).normalized()
    y = z.cross(x)
    m = Matrix(((x.x, y.x, z.x, 0), (x.y, y.y, z.y, 0), (x.z, y.z, z.z, 0), (0, 0, 0, 1)))
    return Matrix.Translation(V(at)) @ m


def triangulate_ngons(part, verts):
    faces = list({f for v in verts if v.is_valid for f in v.link_faces if len(f.verts) > 4})
    if faces:
        bmesh.ops.triangulate(part.bm, faces=faces, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    return [v for v in verts if v.is_valid]


def flat(part, outline, thickness, at=(0, 0, 0), r=None):
    """Part.plate with its caps triangulated by ear clipping, so concave outlines import correctly."""
    return triangulate_ngons(part, part.plate(outline, thickness, at=at, r=r))


def offset_outline(pts, d):
    """Moves every point of a closed 2D outline inwards by d (mitred), for chamfers."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sgn = 1.0 if area > 0 else -1.0
    out = []
    for i in range(n):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[(i + 1) % n]
        e1 = V(x1 - x0, y1 - y0, 0).normalized()
        e2 = V(x2 - x1, y2 - y1, 0).normalized()
        n1 = V(-e1.y, e1.x, 0) * sgn
        n2 = V(-e2.y, e2.x, 0) * sgn
        mm = n1 + n2 if (n1 + n2).length > 1e-6 else n1
        mm.normalize()
        k = max(mm.dot(n1), 0.35)
        out.append((x1 + mm.x * d / k, y1 + mm.y * d / k))
    return out


def slab(part, outline, thickness, at=(0, 0, 0), r=None, bevel=0.012):
    """A flat plate like Part.plate (outline [(x, z)] in the XZ plane, thickness along Y) with a cheap chamfer on
    both faces. Concave outlines are fine."""
    m = G.place(at, r)
    inset = offset_outline(outline, bevel)
    h = thickness / 2
    rings = [[m @ V(x, y, z) for x, z in pts]
             for pts, y in ((inset, -h), (outline, -h + bevel), (outline, h - bevel), (inset, h))]
    return triangulate_ngons(part, part.loft(rings))


def slab_xy(part, outline, thickness, z, bevel=0.012, at=(0, 0)):
    """A chamfered plate lying across the blade (XY plane) centred at height z: outline is [(x, y), ...]."""
    return slab(part, outline, thickness, at=(at[0], at[1], z), r=(-90, 0, 0), bevel=bevel)


def leaf_outline(length, width, n=6, base=0.08, round_tip=False):
    """A leaf or petal outline in the XZ plane, from its base at z = 0 to a point at z = length (round_tip: a
    feather's blunt rounded end instead)."""
    right = []
    for i in range(n + 1):
        t = i / n
        if round_tip:
            w = width / 2 * min(1.0, (base + t) / 0.45) ** 0.7 * max(0.0, 1 - t ** 4) ** 0.5
        else:
            w = width / 2 * math.sin(PI * (base + (1 - base) * t) ** 0.8)
        right.append((w, t * length))
    right[-1] = (0.0, length)
    left = [(-x, z) for x, z in reversed(right[:-1])]
    return right + left


def petal(part, length, width, thickness, matrix, cup=0.0, curl=0.0, n=6, base=0.08, round_tip=False):
    """A cupped, curled leaf or petal along local +Z (width along X, flat along Y), then placed by `matrix`."""
    verts = flat(part, leaf_outline(length, width, n, base, round_tip), thickness)
    for v in verts:
        x, z = v.co.x / (width / 2), v.co.z / length
        v.co.y += cup * x * x + curl * z * z
    part.transform(verts, matrix)
    return verts


def star3d(part, points, r_out, r_in, depth, matrix, back=None, spin=90.0):
    """A faceted star: 2 * points rim vertices in the local XZ plane and an apex at -depth (and +back) along Y."""
    back = depth if back is None else back

    def make():
        bm = part.bm
        ring = []
        for i in range(2 * points):
            a = math.radians(spin) + PI * i / points
            rr = (r_out[i // 2] if isinstance(r_out, (list, tuple)) else r_out) if i % 2 == 0 else r_in
            ring.append(bm.verts.new(matrix @ V(math.cos(a) * rr, 0, math.sin(a) * rr)))
        top = bm.verts.new(matrix @ V(0, -depth, 0))
        bottom = bm.verts.new(matrix @ V(0, back, 0))
        for i in range(2 * points):
            j = (i + 1) % (2 * points)
            bm.faces.new([ring[i], ring[j], top])
            bm.faces.new([ring[j], ring[i], bottom])

    return part._track(make)


def helix(part, z0, z1, radius, turns, phase=0.0, hand=1, width=0.06, thick=0.025, steps=10, sx=1.0, sy=1.0):
    """A flat ribbon wound round the Z axis (grip wraps, wire, katana cord). radius: a number or fn(z), scaled by
    (sx, sy) for oval grips. hand = 1 or -1 picks the winding direction."""
    n = max(2, int(round(abs(turns) * steps)))

    def point(t):
        z = lerp(z0, z1, t)
        r = radius(z) if callable(radius) else radius
        a = phase + hand * TAU * turns * t
        return V(math.cos(a) * r * sx, math.sin(a) * r * sy, z), a

    rings = []
    for i in range(n + 1):
        t = i / n
        c, a = point(t)
        c2, _ = point(t + 1e-3)
        nrm = V(math.cos(a) / sx, math.sin(a) / sy, 0).normalized()
        tan = (c2 - c).normalized()
        b = tan.cross(nrm).normalized()
        hw = width / 2
        base = c - nrm * 0.01
        rings.append([base + b * hw, base + b * hw * 0.7 + nrm * (thick + 0.01),
                      base - b * hw * 0.7 + nrm * (thick + 0.01), base - b * hw])
    return part.loft(rings)


def squash(verts, sx=1.0, sy=1.0, centre=(0, 0)):
    for v in verts:
        v.co.x = centre[0] + (v.co.x - centre[0]) * sx
        v.co.y = centre[1] + (v.co.y - centre[1]) * sy
    return verts


# ----------------------------------------------------------------------------------------------------------------------
# Blades. A Blade keeps its stations so stripes, hamon lines and glowing edges can be laid exactly on its surface.


class Blade:
    def __init__(self, samples, single=False, edge=0.5):
        self.s = samples  # [(z, left, right, x_offset, thickness)] from the guard to the tip
        self.single = single
        self.edge = edge

    @property
    def zs(self):
        return [s[0] for s in self.s]

    def build(self, part):
        stations = [(z, l, r, xo) for z, l, r, xo, _ in self.s]
        spine = [(z, t) for z, _, _, _, t in self.s]
        return part.blade(stations, thickness=max(t for *_, t in self.s), edge=self.edge, single_edge=self.single,
                          spine=spine)

    def params(self, z):
        s = self.s
        if z <= s[0][0]:
            return s[0][1:]
        for a, b in zip(s, s[1:]):
            if a[0] <= z <= b[0]:
                t = (z - a[0]) / max(b[0] - a[0], 1e-6)
                return tuple(lerp(a[i], b[i], t) for i in range(1, 5))
        return s[-1][1:]

    def top(self, z):
        """The upper (+Y) outline of the cross-section at z: [(x, half thickness), ...] from -X to +X."""
        l, r, xo, t = self.params(z)
        ht, e = t / 2, self.edge
        if self.single:
            return [(xo - l - 0.3 * ht, 0.0), (xo - l, 0.8 * ht), (xo + r * (1 - e), ht), (xo + r, 0.0)]
        return [(xo - l, 0.0), (xo - l * (1 - e), ht), (xo + r * (1 - e), ht), (xo + r, 0.0)]

    def y_at(self, z, x):
        pts = self.top(z)
        if x <= pts[0][0]:
            return pts[0][1]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= x <= x1:
                return lerp(y0, y1, (x - x0) / max(x1 - x0, 1e-6))
        return pts[-1][1]

    def edge_x(self, z, side=1):
        l, r, xo, _ = self.params(z)
        return xo + r if side > 0 else xo - l

    def bevel_x(self, z, side=1):
        """Where the cutting bevel starts (the shinogi ridge on a katana)."""
        l, r, xo, _ = self.params(z)
        return xo + r * (1 - self.edge) if side > 0 else xo - l * (1 - self.edge)

    def ring(self, z, x0, x1, eps):
        inner = [x for x, _ in self.top(z) if x0 + 1e-4 < x < x1 - 1e-4]
        xm = inner[0] if len(inner) == 1 else (x0 + x1) / 2
        pts = [(x, self.y_at(z, x) + eps) for x in (x0, xm, x1)]
        return [V(x, y, z) for x, y in pts] + [V(x, -y, z) for x, y in reversed(pts)]

    def band(self, part, zs, xfn, eps=0.006):
        """A strip on both faces of the blade: xfn(z) -> (x0, x1) gives its extent across the blade at each z."""
        rings = []
        for z in zs:
            x0, x1 = xfn(z)
            e = eps(z) if callable(eps) else eps
            rings.append(self.ring(z, x0, x1, e))
        return part.loft(rings)

    def edge_band(self, part, frac, side=1, zs=None, eps=0.006, z_from=None):
        """A strip along a cutting edge, reaching `frac` (number or fn(z)) of the way from the edge to the bevel's
        top (1 = the whole bevel). Ends in a point at the tip."""
        zs = sorted(set(zs or self.zs))
        if z_from is not None:
            zs = [z_from] + [z for z in zs if z > z_from]
        tipz = self.s[-1][0]

        def xfn(z):
            f = frac(z) if callable(frac) else frac
            xe, xb = self.edge_x(z, side), self.bevel_x(z, side)
            inner = xe + (xb - xe) * f
            outer = xe + side * eps * 0.8
            if z >= tipz - 1e-6:
                return xe, xe
            return (inner, outer) if side > 0 else (outer, inner)

        return self.band(part, zs, xfn, eps=lambda z: 0.0 if z >= tipz - 1e-6 else eps)


def katana_blade(z0=0.48, tip=3.72, w0=0.26, w1=0.2, curve=0.17, kissaki=0.42, th=0.075, edge=0.64, notches=(),
                 nb=10, drop=0.3):
    """A curved single-edged katana blade: the back (mune) on -X curves back towards the tip, the edge on +X, and
    the kissaki curves up to a point near the back."""
    zk = tip - kissaki
    length = tip - z0
    zs = [z0 + (zk - z0) * i / nb for i in range(nb + 1)]
    zs += [zk + kissaki * u for u in (0.22, 0.42, 0.6, 0.74, 0.85, 0.93, 0.98, 1.0)]
    for nz, _ in notches:
        zs += [nz - 0.035, nz, nz + 0.03]
    zs = sorted(set(round(z, 5) for z in zs))
    samples = []
    for z in zs:
        t = (z - z0) / length
        back = -w0 * 0.5 - curve * t * t
        if z <= zk + 1e-6:
            s = (z - z0) / (zk - z0)
            w = lerp(w0, w1, s)
            thick = lerp(th, th * 0.8, s)
        else:
            u = min(1.0, (z - zk) / kissaki)
            w = w1 * math.sqrt(max(0.0, 1 - u * u))
            thick = th * 0.8 * (1 - u) ** 0.55
            back += w1 * drop * u * u
        for nz, depth in notches:
            w -= depth * max(0.0, 1 - abs(z - nz) / 0.032)
        samples.append((z, 0.0, max(w, 0.0), back, thick))
    return Blade(samples, single=True, edge=edge)


def wave_zs(blade, z0, n):
    return blade.zs + [lerp(z0, blade.s[-1][0], i / n) for i in range(n + 1)]


# ----------------------------------------------------------------------------------------------------------------------
# Katana hilt: grip from the kashira (pommel cap) at the bottom to the fuchi collar, then seppa washers, tsuba and
# habaki. The hand closes just under the tsuba, at the origin.

K_LO, K_HI = -0.84, 0.36  # the wrapped grip
K_RX, K_RY = 0.1, 0.08  # oval grip radii (wider across the edge)
K_TURNS = 5.0
TSUBA_Z = 0.446  # tsuba centre (0.416 .. 0.476)


def tsuka_r(z):
    t = (z - K_LO) / (K_HI - K_LO)
    return 1.0 - 0.07 * math.sin(PI * t) + 0.03 * t


def katana_hilt(m, blade, ito, same=SAME, fit="DarkSteel", fit_mat="Metal", habaki=BRASS, habaki_mat="Metal",
                ito_mat="Fabric", same_mat="SmoothPlastic", width=0.096, habaki_on=True):
    parts = {}
    core = m.part("Same", same, same_mat)
    prof = [(0.0, 0.0)] + [(tsuka_r(lerp(K_LO, K_HI, t)), t) for t in (0, 0.25, 0.5, 0.75, 1)] + [(0.0, 1.0)]
    core.lathe(prof, a=(0, 0, K_LO), b=(0, 0, K_HI), segments=14, scale=(K_RX, K_RY))
    parts["Same"] = core
    # Two cords wound opposite ways cross on the flats, leaving diamond windows of ray-skin between them.
    wrap = m.part("Ito", ito, ito_mat, sharp=50)
    for hand, thick in ((1, 0.016), (-1, 0.024)):
        helix(wrap, K_LO + 0.04, K_HI - 0.05, tsuka_r, K_TURNS, phase=PI / 2, hand=hand, width=width, thick=thick,
              steps=7, sx=K_RX, sy=K_RY)
    parts["Ito"] = wrap
    f = m.part("Fittings", fit, fit_mat, sharp=40)
    # Fuchi collar under the tsuba and the kashira cap on the end.
    f.lathe([(0.0, 0.0), (1.1, 0.0), (1.15, 0.015), (1.15, 0.1), (1.08, 0.115), (0.0, 0.115)],
            a=(0, 0, K_HI - 0.07), segments=14, scale=(K_RX, K_RY))
    f.lathe([(0.0, 0.0), (0.7, 0.0), (0.98, 0.02), (1.12, 0.06), (1.14, 0.1), (1.1, 0.14), (0.0, 0.14)],
            a=(0, 0, K_LO - 0.12), segments=14, scale=(K_RX, K_RY))
    parts["Fittings"] = f
    if habaki_on:
        h = m.part("Habaki", habaki, habaki_mat, sharp=40)
        z0, l, r, xo, th = blade.s[0]
        h.box((r + l + 0.035, th + 0.04, 0.17), at=(xo + (r - l) / 2, 0, 0.575), bevel=0.012, segments=1)
        for zc in (0.408, 0.484):  # seppa washers either side of the tsuba
            h.lathe([(0.0, 0.0), (1.6, 0.0), (1.62, 0.008), (1.6, 0.016), (0.0, 0.016)], a=(0, 0, zc - 0.008),
                    segments=12, scale=(K_RX, K_RY))
        parts["Habaki"] = h
    return parts


def ito_window(k):
    """Height of the k-th diamond window of the katana wrap on the +Y face (k = 0 nearest the kashira); the -Y
    face's windows sit half way between these."""
    z0, z1 = K_LO + 0.04, K_HI - 0.05
    return lerp(z0, z1, (2 * k + 1) / (2 * K_TURNS))


def menuki_spot(k, side):
    z = ito_window(k) if side > 0 else lerp(ito_window(k), ito_window(k + 1), 0.5)
    return z, side * K_RY * tsuka_r(z)


def round_tsuba(part, r=0.27, sy=0.9, z=TSUBA_Z, t=0.06, segments=24):
    prof = [(0.0, 0.006), (r - 0.04, 0.006), (r - 0.022, 0.0), (r, 0.012), (r, t - 0.012), (r - 0.022, t),
            (r - 0.04, t - 0.006), (0.0, t - 0.006)]
    return part.lathe(prof, a=(0, 0, z - t / 2), segments=segments, scale=(1, sy))


def lobed_outline(r, lobes=4, depth=0.14, n=48, sy=0.9, sharp=0.35, spin=0.0):
    pts = []
    for i in range(n):
        a = TAU * i / n
        k = 1 - depth + depth * abs(math.cos(lobes / 2 * (a - spin))) ** sharp
        pts.append((math.cos(a) * r * k, math.sin(a) * r * k * sy))
    return pts


def tassel(m, name, color, top_z, accent=None):
    """A cord loop through the kashira with a knot and a hanging tassel."""
    cord = m.part(name, color, "Fabric")
    cord.torus(0.05, 0.016, at=(0, 0, top_z - 0.03), r=(90, 0, 0), segments=10, sides=5)
    cord.tube([V(0, 0, top_z - 0.07), V(0.015, 0, top_z - 0.13), V(0.0, 0, top_z - 0.19)], 0.022, segments=6)
    cord.ball((0.052, 0.052, 0.046), at=(0, 0, top_z - 0.21), segments=8, rings=5)
    cord.lathe([(0.0, 0.0), (0.04, 0.0), (0.062, 0.33), (0.072, 0.93), (0.07, 1.0), (0.0, 1.0)],
               a=(0, 0, top_z - 0.24), b=(0, 0, top_z - 0.39), segments=10)
    for i in range(9):
        a = TAU * i / 9
        base = V(math.cos(a) * 0.045, math.sin(a) * 0.045, top_z - 0.36)
        tip = base + V(math.cos(a) * 0.035, math.sin(a) * 0.035, -0.22 - 0.03 * (i % 3))
        cord.cylinder(0.017, 0.011, base, tip, segments=5)
    if accent:
        band = m.part(name + "Band", accent, "Metal")
        band.lathe([(0.0, 0.0), (0.06, 0.0), (0.066, 0.015), (0.06, 0.03), (0.0, 0.03)],
                   a=(0, 0, top_z - 0.27), segments=12)
    return cord


# ----------------------------------------------------------------------------------------------------------------------
# Katanas


def bamboo_katana():
    m = G.Model("BambooKatana", "Weapon")
    bamboo = (204, 186, 112)
    z0, z1, curve = 0.47, 3.56, 0.13

    def path(t):
        return V(-curve * t * t, 0, lerp(z0, z1, t))

    def rad(t):
        return lerp(0.088, 0.072, t)

    def tangent(t):
        return (path(min(1, t + 0.01)) - path(max(0, t - 0.01))).normalized()

    # Four bamboo slats bound into a round pole (the grooves between them run the whole length).
    prof = []
    for i in range(16):
        a = TAU * i / 16
        g = 0.9 if i % 4 == 2 else 1.0
        prof.append((math.cos(a) * 0.86 * g, math.sin(a) * g))
    ts = [i / 12 for i in range(13)]
    pole = m.part("Blade", bamboo, "Wood")
    pole.tube([path(t) for t in ts], [rad(t) for t in ts], profile=prof)
    nodes = m.part("Nodes", G.shade(bamboo, 0.7), "Wood")
    for t in (0.2, 0.46):
        nodes.lathe([(0.0, 0.0), (1.0, 0.0), (1.09, 0.5), (1.0, 1.0), (0.0, 1.0)], a=path(t - 0.012),
                    b=path(t + 0.012), segments=14, scale=(rad(t), rad(t) * 0.86))
    tips = m.part("TipLeather", (236, 226, 204), "Leather")
    r1 = rad(1)
    tips.lathe([(0.0, 0.0), (1.08, 0.0), (1.1, 0.12), (1.1, 0.55), (0.98, 0.76), (0.66, 0.92), (0.0, 1.0)],
               a=path(0.94), b=path(1.0) + tangent(1.0) * 0.1, segments=14, scale=(r1, r1 * 0.86))
    tips.lathe([(0.0, 0.0), (1.12, 0.0), (1.14, 0.5), (1.12, 1.0), (0.0, 1.0)], a=path(0.72), b=path(0.745),
               segments=14, scale=(rad(0.73), rad(0.73) * 0.86))
    # The tsuru cord runs down the back of the pole from the tip to the grip.
    cord = m.part("Tsuru", (92, 62, 40), "Fabric")
    cts = [i / 10 for i in range(11)]
    cord.tube([path(t * 0.97) + V(-rad(t * 0.97) - 0.006, 0, 0) for t in cts], 0.014, segments=6)
    guard = m.part("Tsuba", "DarkLeather", "Leather", sharp=40)
    round_tsuba(guard, r=0.24, t=0.05)
    guard.lathe([(0.0, 0.0), (0.12, 0.0), (0.11, 0.05), (0.095, 0.07), (0.0, 0.07)], a=(0, 0, 0.47), segments=14,
                scale=(1, 0.86))
    katana_hilt(m, None, ito=(110, 72, 44), same=(228, 218, 194), same_mat="Leather", fit="DarkWood", fit_mat="Wood",
                habaki_on=False)
    return m


def iron_katana():
    m = G.Model("IronKatana", "Weapon")
    bl = katana_blade()
    bl.build(m.part("Blade", (150, 154, 164), "Metal", sharp=30))
    katana_hilt(m, bl, ito=(46, 42, 52), fit="DarkSteel")
    round_tsuba(m.part("Tsuba", (78, 80, 92), "Metal", sharp=40), r=0.27)
    return m


def steel_katana():
    m = G.Model("SteelKatana", "Weapon")
    bl = katana_blade(w0=0.27, w1=0.21, curve=0.18)
    bl.build(m.part("Blade", "Steel", "Metal", sharp=30))
    bl.edge_band(m.part("Hamon", (240, 244, 252), "Metal", sharp=30), lambda z: 0.52 + 0.1 * math.sin(z * 15.0),
                 zs=wave_zs(bl, 0.66, 28), z_from=0.66)
    katana_hilt(m, bl, ito=(40, 50, 92), fit="DarkSteel")
    slab_xy(m.part("Tsuba", (70, 74, 86), "Metal", sharp=40), lobed_outline(0.28, lobes=4, depth=0.12, n=40), 0.06,
            TSUBA_Z)
    return m


def redwrap_katana():
    m = G.Model("RedwrapKatana", "Weapon")
    red = (198, 36, 50)
    bl = katana_blade(w0=0.26, w1=0.2, curve=0.18)
    bl.build(m.part("Blade", "Steel", "Metal", sharp=30))
    bl.edge_band(m.part("Hamon", (236, 240, 248), "Metal", sharp=30), lambda z: 0.6 + 0.06 * math.sin(z * 24.0),
                 zs=wave_zs(bl, 0.66, 14), z_from=0.66)
    katana_hilt(m, bl, ito=red, same=LACQUER, fit=(44, 36, 44), habaki="Gold")
    t = m.part("Tsuba", (40, 34, 42), "Metal", sharp=40)
    round_tsuba(t, r=0.27)
    rim = m.part("TsubaRim", red, "SmoothPlastic")
    squash(rim.torus(0.27, 0.017, at=(0, 0, TSUBA_Z), segments=24, sides=5), sy=0.9)
    men = m.part("Menuki", "Gold", "Metal", sharp=40)
    for side in (1, -1):
        z, y = menuki_spot(2, side)
        men.ball((0.04, 0.022, 0.06), at=(0, y + side * 0.004, z), segments=8, rings=6)
    tassel(m, "Tassel", red, K_LO - 0.12, accent="Gold")
    return m


def ronin_blade():
    m = G.Model("RoninBlade", "Weapon")
    bl = katana_blade(w0=0.27, w1=0.21, curve=0.16, notches=((1.35, 0.045), (1.95, 0.03), (2.45, 0.055), (2.95, 0.03)))
    bl.build(m.part("Blade", (100, 102, 112), "Metal", sharp=30))
    # A pale, worn edge and rust creeping over the flat.
    bl.edge_band(m.part("WornEdge", (168, 170, 176), "Metal", sharp=30), 0.35, z_from=0.68)
    rust = m.part("Rust", (140, 82, 50), "CorrodedMetal", sharp=30)
    for z0, z1, c, w, seed in ((0.66, 1.12, 0.3, 0.3, 1.0), (1.55, 1.8, 0.45, 0.2, 2.3), (2.5, 2.66, 0.25, 0.14, 4.1)):
        zs = [lerp(z0, z1, i / 7) for i in range(8)]

        def xfn(z, z0=z0, z1=z1, c=c, w=w, seed=seed):
            u = (z - z0) / (z1 - z0)
            hw = w * math.sin(PI * u) ** 0.6 * (1 + 0.25 * math.sin(u * 11 + seed))
            cc = c + 0.06 * math.sin(u * 7 + seed)
            x0 = lerp(bl.edge_x(z, -1), bl.edge_x(z), max(0.0, cc - hw))
            x1 = lerp(bl.edge_x(z, -1), bl.edge_x(z), min(0.85, cc + hw))
            return x0, max(x1, x0 + 0.002)

        bl.band(rust, zs, xfn, eps=0.005)
    katana_hilt(m, bl, ito=(112, 98, 80), same=(196, 186, 164), fit=(84, 78, 76), habaki="Copper")
    # A battered square tsuba: a chipped corner and dented edges.
    t = m.part("Tsuba", (74, 70, 70), "Metal", sharp=40)
    sq = []
    for i in range(36):
        a = TAU * i / 36
        c, s = math.cos(a), math.sin(a)
        rr = 0.25 / (abs(c) ** 5 + abs(s) ** 5) ** 0.2
        if 0.55 < a < 1.05:  # the chipped corner
            rr *= 0.84
        rr *= 1 + 0.03 * math.sin(i * 2.7)
        sq.append((c * rr, s * rr * 0.92))
    t.jitter(slab_xy(t, sq, 0.055, TSUBA_Z, bevel=0.01), 0.005, seed=7)
    # A faded cloth strip knotted round the blade above the habaki, its tail hanging over the guard.
    cloth = m.part("Cloth", (64, 76, 108), "Fabric")
    z0, l, r, xo, th = bl.s[0]
    cloth.box((r + 0.06, th + 0.06, 0.07), at=(xo + r / 2, 0, 0.71), r=(0, 4, 0), bevel=0.02, segments=1)
    cloth.ball((0.055, 0.045, 0.05), at=(xo + r + 0.04, 0, 0.71), segments=8, rings=6)
    flatband = [(1, 0.25), (0.3, 0.3), (-1, 0.25), (-1, -0.25), (0.3, -0.3), (1, -0.25)]
    cloth.tube([V(xo + r + 0.07, 0, 0.7), V(xo + r + 0.14, 0.03, 0.55), V(xo + r + 0.17, 0.02, 0.36),
                V(xo + r + 0.2, -0.01, 0.16)], [0.04, 0.045, 0.045, 0.035], profile=flatband)
    strand = m.part("LooseCord", (112, 98, 80), "Fabric")
    strand.tube([V(K_RX * 0.9, 0, -0.62), V(0.15, 0.02, -0.72), V(0.16, 0.0, -0.86), V(0.13, -0.02, -0.98)],
                [0.016, 0.016, 0.014, 0.01], segments=5)
    return m


def moonlit_katana():
    m = G.Model("MoonlitKatana", "Weapon")
    silver = "Silver"
    bl = katana_blade(w0=0.27, w1=0.21, curve=0.2, kissaki=0.46)
    bl.build(m.part("Blade", (156, 186, 238), "Metal", sharp=30))
    bl.edge_band(m.part("Hamon", (232, 242, 255), "Metal", sharp=30), lambda z: 0.55 + 0.08 * math.sin(z * 9.0),
                 zs=wave_zs(bl, 0.66, 7), z_from=0.66)
    katana_hilt(m, bl, ito=(34, 44, 96), same=(222, 230, 244), fit=silver, habaki=silver)
    # Crescent tsuba: a silver crescent moon hugging a night-blue disc.
    round_tsuba(m.part("Tsuba", (30, 38, 80), "Metal", sharp=40), r=0.235, t=0.055)
    moon = m.part("Crescent", silver, "Metal", sharp=40)
    r0, r1, d = 0.33, 0.25, 0.11
    xi = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
    yi = math.sqrt(r0 * r0 - xi * xi)
    a_max = math.atan2(yi, xi)
    b_max = math.atan2(yi, xi - d)
    outer = [(math.cos(a) * r0, math.sin(a) * r0 * 0.92) for a in [lerp(a_max, TAU - a_max, i / 22) for i in range(23)]]
    inner = [(d + math.cos(a) * r1, math.sin(a) * r1 * 0.92) for a in
             [lerp(TAU - b_max, b_max, i / 16) for i in range(1, 16)]]
    slab_xy(moon, outer + inner, 0.085, TSUBA_Z, bevel=0.016)
    # Moonstones: a domed cabochon through the crescent, one on the kashira and a small crescent inlaid in each flat.
    stone = m.part("Moonstone", (206, 228, 255), "Neon", glow={"range": 4, "brightness": 0.8})
    stone.ball((0.068, 0.064, 0.075), at=(-0.245, 0, TSUBA_Z), segments=10, rings=6)
    stone.ball((0.07, 0.06, 0.06), at=(0, 0, K_LO - 0.14), segments=10, rings=6)
    za, zb = 0.76, 1.1

    def crescent_x(z):
        s = math.sin(PI * (z - za) / (zb - za))
        f0 = 0.58 - 0.46 * s
        f1 = f0 + 0.03 + 0.34 * s
        return lerp(bl.bevel_x(z), bl.edge_x(z), f0), lerp(bl.bevel_x(z), bl.edge_x(z), f1)

    bl.band(stone, [lerp(za, zb, i / 8) for i in range(9)], crescent_x, eps=0.006)
    setting = m.part("Settings", silver, "Metal", sharp=40)
    for zz in (TSUBA_Z + 0.043, TSUBA_Z - 0.043):
        squash(setting.torus(0.066, 0.013, at=(-0.245, 0, zz), segments=10, sides=4), sy=0.94, centre=(-0.245, 0))
    setting.torus(0.072, 0.014, at=(0, 0, K_LO - 0.115), segments=10, sides=4)
    # Little silver crescents for menuki, peeking through the wrap.
    for side in (1, -1):
        z, y = menuki_spot(2, side)
        pts = [(math.cos(a) * 0.07, math.sin(a) * 0.07) for a in [lerp(0.6, TAU - 0.6, i / 7) for i in range(8)]]
        pts += [(0.035 + math.cos(a) * 0.055, math.sin(a) * 0.055) for a in
                [lerp(TAU - 0.95, 0.95, i / 4) for i in range(1, 4)]]
        slab(setting, pts, 0.024, at=(0, y + side * 0.006, z), r=(0, 90, 0), bevel=0.006)
    return m


def thunderclap():
    m = G.Model("Thunderclap", "Weapon")
    bl = katana_blade(w0=0.28, w1=0.22, curve=0.16, kissaki=0.44)
    bl.build(m.part("Blade", (74, 78, 98), "Metal", sharp=30))
    bolt = m.part("Lightning", "Lightning", "Neon", sharp=30, glow={"range": 6, "brightness": 1})
    # The main bolt zig-zags up the blade's flat; two short forks split off it.
    kinks = [(0.72, 0.62), (1.02, 0.3), (1.2, 0.72), (1.55, 0.22), (1.72, 0.66), (2.1, 0.26), (2.28, 0.7),
             (2.65, 0.3), (2.82, 0.6), (3.12, 0.42)]

    def bolt_x(kk, hw0=0.024):
        def xfn(z):
            for (za, fa), (zb, fb) in zip(kk, kk[1:]):
                if za <= z <= zb:
                    f = lerp(fa, fb, (z - za) / max(zb - za, 1e-6))
                    break
            else:
                f = kk[-1][1]
            taper = min(1.0, (z - kk[0][0]) / 0.12, (kk[-1][0] - z) / 0.25)
            hw = hw0 * max(0.0, taper)
            c = lerp(bl.bevel_x(z), bl.edge_x(z), f)
            return c - hw, c + hw
        return xfn

    bl.band(bolt, [k[0] for k in kinks], bolt_x(kinks), eps=0.007)
    for fork in ([(1.2, 0.72), (1.36, 0.88), (1.45, 0.8), (1.58, 0.92)],
                 [(2.1, 0.26), (2.24, 0.12), (2.32, 0.18), (2.46, 0.06)]):
        bl.band(bolt, [k[0] for k in fork], bolt_x(fork, 0.017), eps=0.007)
    katana_hilt(m, bl, ito=(236, 196, 44), same=(30, 28, 36), fit="Gold", habaki="Gold")
    round_tsuba(m.part("Tsuba", (52, 54, 70), "Metal", sharp=40), r=0.25)
    # Four gold lightning bolts burst out of the tsuba.
    gold = m.part("TsubaBolts", "Gold", "Metal", sharp=40)
    zig = [(0.15, -0.045), (0.3, -0.06), (0.27, -0.008), (0.44, -0.02), (0.29, 0.05), (0.32, 0.0), (0.16, 0.045)]
    for i in range(4):
        a = PI / 4 + i * PI / 2
        c, s = math.cos(a), math.sin(a)
        pts = [(x * c - y * s, (x * s + y * c) * 0.9) for x, y in zig]
        slab_xy(gold, pts, 0.08, TSUBA_Z, bevel=0.01)
    gem = m.part("Topaz", "Topaz", "Neon", glow={"range": 3, "brightness": 0.6})
    gem.gem(0.055, at=(0, 0, K_LO - 0.14), facets=6, height=1.1)
    return m


def lotus_tsuba(m, outer_color, inner_color, z=TSUBA_Z, outer_mat="Metal", inner_mat="SmoothPlastic", n_out=8,
                n_in=8, r_out=0.36):
    outer = m.part("LotusOuter", outer_color, outer_mat, sharp=50)
    inner = m.part("LotusInner", inner_color, inner_mat, sharp=50)
    for i in range(n_out):
        a = TAU * i / n_out
        d = V(math.cos(a), math.sin(a) * 0.92, 0.3)
        side = V(-math.sin(a), math.cos(a), 0)
        start = V(math.cos(a) * 0.08, math.sin(a) * 0.08, z - 0.035)
        petal(outer, r_out, 0.24, 0.035, basis(side, d, start), cup=-0.04, curl=-0.05, n=5)
    for i in range(n_in):
        a = TAU * (i + 0.5) / n_in
        d = V(math.cos(a), math.sin(a) * 0.92, 0.75)
        side = V(-math.sin(a), math.cos(a), 0)
        start = V(math.cos(a) * 0.07, math.sin(a) * 0.07, z - 0.01)
        petal(inner, 0.27, 0.18, 0.03, basis(side, d, start), cup=-0.035, curl=-0.04, n=4)
    return outer, inner


def crimson_lotus():
    m = G.Model("CrimsonLotus", "Weapon")
    pink = (255, 110, 176)
    bl = katana_blade(w0=0.28, w1=0.22, curve=0.2, kissaki=0.46)
    bl.build(m.part("Blade", (196, 38, 64), "Metal", sharp=30))
    bl.edge_band(m.part("Edge", pink, "Neon", sharp=30, glow={"range": 6, "brightness": 1.2}),
                 lambda z: 0.45 + 0.06 * math.sin(z * 11), zs=wave_zs(bl, 0.68, 10), z_from=0.68)
    katana_hilt(m, bl, ito=(40, 28, 40), same=(170, 30, 56), fit="Gold", habaki="Gold")
    round_tsuba(m.part("Tsuba", (110, 22, 46), "Metal", sharp=40), r=0.2, t=0.05, segments=20)
    lotus_tsuba(m, "Gold", (250, 160, 196))
    # A lotus-bud kashira: gold petals closing round a glowing pink heart.
    bud = m.part("BudPetals", "Gold", "Metal", sharp=50)
    for i in range(6):
        a = TAU * i / 6
        d = V(math.cos(a) * 0.55, math.sin(a) * 0.5, -1)
        side = V(-math.sin(a), math.cos(a), 0)
        petal(bud, 0.2, 0.12, 0.022, basis(side, d, V(math.cos(a) * 0.06, math.sin(a) * 0.05, K_LO - 0.08)),
              cup=-0.025, curl=0.03, n=4)
    heart = m.part("Heart", pink, "Neon", glow={"range": 3, "brightness": 0.8})
    heart.gem(0.06, at=(0, 0, K_LO - 0.2), facets=8, height=1.3)
    # Little gold lotus menuki.
    men = m.part("Menuki", "Gold", "Metal", sharp=50)
    for side in (1, -1):
        z, y = menuki_spot(2, side)
        flower = lobed_outline(0.065, lobes=5, depth=0.45, n=15, sy=1.0, sharp=0.6, spin=PI / 2)
        slab(men, flower, 0.026, at=(0, y + side * 0.008, z), bevel=0.007)
    return m


def heavenfall():
    m = G.Model("Heavenfall", "Weapon")
    white = (248, 245, 236)
    light = (255, 228, 140)
    bl = katana_blade(w0=0.3, w1=0.23, curve=0.22, kissaki=0.52, tip=3.84, th=0.08)
    bl.build(m.part("Blade", white, "Metal", sharp=30))
    # A gold back, a holy glowing edge and a glowing groove (bo-hi) down the flat.
    bl.band(m.part("GoldSpine", "Gold", "Metal", sharp=30), [z for z in bl.zs if z <= 3.25] + [3.4],
            lambda z: (bl.edge_x(z, -1) - 0.03, bl.edge_x(z, -1) + (0.035 if z < 3.3 else 0.0)), eps=0.006)
    holy = m.part("Edge", light, "Neon", sharp=30, glow={"range": 8, "brightness": 1.5})
    bl.edge_band(holy, 0.4, z_from=0.68)
    gz = [lerp(0.74, 3.0, i / 10) for i in range(11)]

    def groove(z):
        xb, xs = bl.edge_x(z, -1), bl.bevel_x(z)
        taper = min(1.0, (z - 0.74) / 0.1, (3.0 - z) / 0.3)
        c, hw = lerp(xb, xs, 0.5), max(0.0, taper) * 0.03 + 0.001
        return c - hw, c + hw

    bl.band(holy, gz, groove, eps=0.006)
    katana_hilt(m, bl, ito=(250, 248, 240), same="Gold", same_mat="Foil", fit="Gold", habaki="Gold")
    # Cloud tsuba: big gold cloud puffs round a gold disc, white swirls curling over them.
    cloud = m.part("Cloud", "Gold", "Metal")
    round_tsuba(cloud, r=0.25, t=0.06, segments=20)
    puffs = [(0, 0.24, 0.12), (62, 0.22, 0.1), (118, 0.25, 0.12), (180, 0.27, 0.13), (240, 0.24, 0.11),
             (300, 0.22, 0.1)]
    swirls = m.part("Swirls", white, "Metal")
    for k, (ang, rr, size) in enumerate(puffs):
        a = math.radians(ang)
        cx, cy = math.cos(a) * rr, math.sin(a) * rr * 0.9
        h = size * 0.55
        cloud.ball((size, size * 0.92, h), at=(cx, cy, TSUBA_Z), segments=12, rings=6)
        if k % 2 == 0:
            for zs in (1, -1):
                pts, radii = [], []
                for i in range(10):
                    t = i / 9
                    sr = lerp(size * 0.62, size * 0.12, t)
                    aa = a + PI * 0.6 + t * 4.2
                    px, py = cx + math.cos(aa) * sr, cy + math.sin(aa) * sr
                    dd = math.hypot((px - cx) / size, (py - cy) / (size * 0.92))
                    pz = TSUBA_Z + zs * (h * math.sqrt(max(0.0, 1 - dd * dd)) - 0.004)
                    pts.append(V(px, py, pz))
                    radii.append(lerp(0.02, 0.011, t))
                swirls.tube(pts, radii, segments=6)
    # Angel wings sweeping up off the back of the habaki: the unique silhouette.
    arm = m.part("WingArm", "Gold", "Metal", sharp=40)
    arm_pts = [V(-0.14, 0, 0.56), V(-0.24, 0, 0.66), V(-0.31, 0, 0.82), V(-0.33, 0, 0.98)]
    arm.tube(arm_pts, [0.035, 0.03, 0.025, 0.012], segments=8)
    # Long white flight feathers, with short gold covert feathers layered over their roots.
    wing = m.part("Wings", white, "SmoothPlastic", sharp=45)
    trim = m.part("WingTrim", "Gold", "Metal", sharp=45)
    feathers = [(1.05, 10, 0.21, 1.0), (0.95, 24, 0.21, 0.9), (0.84, 38, 0.2, 0.8), (0.72, 52, 0.18, 0.7),
                (0.58, 66, 0.16, 0.6)]
    for i, (ln, ang, w, along) in enumerate(feathers):
        a = math.radians(ang)
        d = V(-math.sin(a), 0, math.cos(a))
        t = (along - 0.6) / 0.4
        base = arm_pts[0].lerp(arm_pts[-1], t * 0.9)
        frame = basis(V(math.cos(a), 0, math.sin(a)), d, base + V(0, (-1) ** i * 0.006, 0))
        petal(wing, ln, w, 0.026, frame, base=0.2, n=7, round_tip=True)
        cover = basis(V(math.cos(a), 0, math.sin(a)), d, base + V(0, 0, 0))
        petal(trim, ln * 0.42, w * 0.78, 0.05, cover, base=0.3, n=4, round_tip=True)
    core = m.part("HolyCore", light, "Neon", glow={"range": 6, "brightness": 1.2})
    core.gem(0.075, at=(0, 0, K_LO - 0.16), facets=8, height=1.2)
    for side in (1, -1):
        core.ball((0.035, 0.022, 0.035), at=(0.02, side * 0.06, 0.575), segments=10, rings=6)
    return m


# ----------------------------------------------------------------------------------------------------------------------
# Rapier hilts: pommel, wire-wrapped grip, quillon block with quillons, a knuckle bow from the front quillon down to
# the pommel and, on the finer ones, side rings, swept bars or a cup. A short square ricasso runs up into the blade.

R_LO, R_HI = -0.42, 0.18  # the grip
R_QZ = 0.25  # quillon block centre
R_PZ = -0.52  # pommel centre


def spline(pts, n=4):
    """Catmull-Rom curve through the points, n samples per span."""
    pts = [V(p) for p in pts]
    ext = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t))
    out.append(pts[-1])
    return out


def rod(part, pts, r0, r1=None, n=3, segments=7):
    """A smooth bar through the points (knuckle bows, quillons, vines), tapering from r0 to r1."""
    path = spline(pts, n)
    r1 = r0 if r1 is None else r1
    return part.tube(path, [lerp(r0, r1, i / (len(path) - 1)) for i in range(len(path))], segments=segments)


def rapier_blade(z0=0.58, tip=4.0, w0=0.072, w1=0.022, th=0.058, n=8, point=0.16, edge=0.85):
    zk = tip - point
    zs = [lerp(z0, zk, i / n) for i in range(n + 1)] + [zk + point * u for u in (0.4, 0.75, 1.0)]
    samples = []
    for z in zs:
        if z <= zk + 1e-6:
            s = (z - z0) / (zk - z0)
            w, t = lerp(w0, w1, s ** 0.85), lerp(th, th * 0.55, s)
        else:
            u = min(1.0, max(0.0, (z - zk) / point))
            w, t = w1 * (1 - u) ** 0.7, th * 0.55 * (1 - u) ** 0.7
        samples.append((z, w, w, 0.0, t))
    return Blade(samples, single=False, edge=edge)


def barrel(z, lo=R_LO, hi=R_HI, r=0.066):
    t = (z - lo) / (hi - lo)
    return r * (0.86 + 0.16 * math.sin(PI * t))


def rapier_grip(m, color, mat, wire, ferrule=None, lo=R_LO, hi=R_HI, r=0.066, turns=8):
    core = m.part("Grip", color, mat)
    prof = [(0.0, 0.0)] + [(barrel(lerp(lo, hi, t), lo, hi, r), t) for t in (0, 0.25, 0.5, 0.75, 1)] + [(0.0, 1.0)]
    core.lathe(prof, a=(0, 0, lo), b=(0, 0, hi), segments=12)
    w = m.part("Wire", wire, "Metal", sharp=50)
    helix(w, lo + 0.03, hi - 0.03, lambda z: barrel(z, lo, hi, r), turns, width=0.03, thick=0.011, steps=6)
    f = m.part("Ferrules", ferrule or wire, "Metal", sharp=40)
    for z in (lo + 0.012, hi - 0.012):
        f.torus(barrel(z, lo, hi, r) + 0.004, 0.017, at=(0, 0, z), segments=12, sides=5)
    return core, w, f


def ricasso(part, z0=0.2, z1=0.62, w=0.09, t=0.064):
    return part.box((w, t, z1 - z0), at=(0, 0, (z0 + z1) / 2), bevel=0.012, segments=1)


def quillon_block(part, z=R_QZ, size=(0.13, 0.11, 0.1)):
    return part.box(size, at=(0, 0, z), bevel=0.018, segments=1)


def knuckle_bow_pts(out=0.38):
    return [V(0.05, 0, R_QZ), V(0.22, 0, R_QZ - 0.01), V(out - 0.02, 0, R_QZ - 0.1), V(out, 0, 0.0),
            V(out - 0.05, 0, -0.27), V(0.22, 0, -0.44), V(0.07, 0, R_PZ + 0.03)]


def egg_pommel(part, r=0.1, z=R_PZ, h=0.2, button=True):
    prof = [(0.0, 0.0), (r * 0.45, 0.0), (r * 0.85, h * 0.18), (r, h * 0.45), (r * 0.9, h * 0.72), (r * 0.55, h * 0.92),
            (r * 0.35, h), (0.0, h)]
    if button:
        prof = [(0.0, -0.04), (r * 0.3, -0.04), (r * 0.36, -0.012)] + prof[1:]
    return part.lathe([(rr, hh) for rr, hh in prof], a=(0, 0, z - h * 0.5), segments=14)


def cup_guard(part, z_top=0.42, z_rim=0.24, r_top=0.06, r_rim=0.27, t=0.022, segments=22, n=6, lip=0.02):
    outer = [(lerp(r_top, r_rim, math.sin(s * PI / 2)), lerp(z_top, z_rim, 1 - math.cos(s * PI / 2)))
             for s in [i / n for i in range(n + 1)]]
    inner = [(max(r - t, 0.01), z - t) for r, z in reversed(outer)]
    verts = part.lathe(outer + inner, a=(0, 0, 0), segments=segments)
    if lip:
        verts += part.torus(r_rim - t * 0.4, lip, at=(0, 0, z_rim - t * 0.4), segments=segments, sides=6)
    return verts


def practice_foil():
    m = G.Model("PracticeFoil", "Weapon")
    bl = rapier_blade(z0=0.3, tip=3.9, w0=0.04, w1=0.02, th=0.044, edge=0.5, point=0.02)
    bl.build(m.part("Blade", "Steel", "Metal", sharp=30))
    # The blunt practice button: a ball taped over the tip.
    button = m.part("Button", (238, 234, 222), "Fabric")
    button.ball(0.045, at=(0, 0, 3.92), segments=12, rings=8)
    button.cylinder(0.034, 0.03, (0, 0, 3.78), (0, 0, 3.9), segments=10)
    # A shallow bell guard over a leather pad.
    bell = m.part("Bell", (170, 176, 190), "Metal", sharp=50)
    cup_guard(bell, z_top=0.34, z_rim=0.25, r_top=0.045, r_rim=0.22, t=0.018, segments=20, lip=0.014)
    pad = m.part("Pad", "DarkLeather", "Leather")
    pad.lathe([(0.0, 0.0), (0.19, 0.0), (0.19, 0.03), (0.0, 0.04)], a=(0, 0, 0.27), segments=16)
    rapier_grip(m, "Leather", "Leather", "Iron", ferrule="DarkSteel", hi=0.26, turns=6)
    nut = m.part("Pommel", "DarkSteel", "Metal", sharp=40)
    nut.lathe([(0.0, 0.0), (0.05, 0.0), (0.07, 0.02), (0.075, 0.08), (0.06, 0.11), (0.0, 0.11)],
              a=(0, 0, R_LO - 0.11), segments=8)
    return m


def iron_rapier():
    m = G.Model("IronRapier", "Weapon")
    iron = (112, 116, 128)
    bl = rapier_blade()
    bl.build(m.part("Blade", (154, 158, 168), "Metal", sharp=30))
    hilt = m.part("Hilt", iron, "Metal", sharp=40)
    ricasso(hilt)
    quillon_block(hilt)
    rod(hilt, knuckle_bow_pts(), 0.026)
    rod(hilt, [V(0, 0, R_QZ), V(-0.2, 0, R_QZ + 0.01), V(-0.36, 0, R_QZ - 0.02)], 0.026, 0.022)
    hilt.ball(0.042, at=(-0.37, 0, R_QZ - 0.025), segments=10, rings=6)
    squash(hilt.torus(0.12, 0.02, at=(0, 0.15, R_QZ - 0.02), segments=16, sides=6), sx=1.15, centre=(0, 0.15))
    egg_pommel(hilt)
    rapier_grip(m, "DarkLeather", "Leather", iron)
    return m


def steel_rapier():
    m = G.Model("SteelRapier", "Weapon")
    steel = (176, 182, 196)
    bl = rapier_blade(w0=0.074)
    bl.build(m.part("Blade", "Steel", "Metal", sharp=30))
    hilt = m.part("Hilt", steel, "Metal", sharp=40)
    ricasso(hilt)
    quillon_block(hilt)
    rod(hilt, knuckle_bow_pts(), 0.026)
    rod(hilt, [V(0, 0, R_QZ), V(-0.24, 0, R_QZ + 0.0), V(-0.4, 0, R_QZ + 0.04)], 0.026, 0.02)
    hilt.ball(0.04, at=(-0.41, 0, R_QZ + 0.045), segments=10, rings=6)
    egg_pommel(hilt, r=0.095)
    cup = m.part("Cup", steel, "Metal", sharp=60)
    cup_guard(cup, z_top=0.44, z_rim=0.27, r_top=0.06, r_rim=0.26, t=0.02, segments=20, lip=0.018)
    rapier_grip(m, "Leather", "Leather", "Steel", ferrule=steel)
    return m


def swept_bars(part, out=0.38, r=0.02, sides=(1, -1)):
    """Bars sweeping from the quillon block round the hand to meet the knuckle bow, either side of the grip."""
    bow = spline(knuckle_bow_pts(out), 3)
    join = min(bow, key=lambda p: abs(p.z + 0.24))
    join2 = min(bow, key=lambda p: abs(p.z - 0.0))
    for s in sides:
        rod(part, [V(0.0, s * 0.05, R_QZ - 0.02), V(0.1, s * 0.2, 0.1), V(0.26, s * 0.2, -0.14), join], r)
        rod(part, [V(0.02, s * 0.05, R_QZ - 0.03), V(0.18, s * 0.14, 0.18), V(0.3, s * 0.1, 0.08), join2], r * 0.9)


def duelist_rapier():
    m = G.Model("DuelistRapier", "Weapon")
    bl = rapier_blade(w0=0.072)
    bl.build(m.part("Blade", "Steel", "Metal", sharp=30))
    hilt = m.part("Hilt", BRASS, "Metal", sharp=40)
    ricasso(hilt)
    quillon_block(hilt)
    rod(hilt, knuckle_bow_pts(), 0.026)
    swept_bars(hilt)
    # Rear quillon curling into a scroll, side rings and pas d'ane loops up round the ricasso.
    curl = [V(0, 0, R_QZ), V(-0.22, 0, R_QZ + 0.02), V(-0.36, 0, R_QZ - 0.04)]
    for i in range(6):
        a = -PI / 2 - i * 0.9
        curl.append(V(-0.38 + math.cos(a) * 0.055 * (1 - i * 0.1), 0, R_QZ - 0.05 - 0.055 + math.sin(a) * 0.055 + 0.055))
    rod(hilt, curl, 0.024, 0.014, n=2)
    for s in (1, -1):
        squash(hilt.torus(0.12, 0.018, at=(0, s * 0.15, R_QZ - 0.02), segments=14, sides=5), sx=1.1, centre=(0, s * 0.15))
        hilt.torus(0.065, 0.016, at=(s * 0.075, 0, R_QZ + 0.08), r=(90, 0, 0), segments=12, sides=5)
    egg_pommel(hilt, r=0.1)
    rapier_grip(m, (40, 30, 28), "Leather", BRASS)
    # A leather wrist strap looped through the pommel.
    strap = m.part("Strap", "Leather", "Leather")
    flatband = [(1, 0.3), (-1, 0.3), (-1, -0.3), (1, -0.3)]
    pts = [V(-0.02, 0, R_PZ - 0.07), V(-0.08, 0, R_PZ - 0.2), V(-0.04, 0, R_PZ - 0.36), V(0.06, 0, R_PZ - 0.4),
           V(0.1, 0, R_PZ - 0.28), V(0.04, 0, R_PZ - 0.12), V(0.02, 0, R_PZ - 0.06)]
    strap.tube(spline(pts, 3), 0.03, profile=flatband, up=(0, 1, 0))
    return m


def swiftsting():
    m = G.Model("Swiftsting", "Weapon")
    yellow, black = (250, 198, 40), (30, 28, 32)
    bl = rapier_blade(w0=0.07, w1=0.016, point=0.3)
    bl.build(m.part("Blade", black, "Metal", sharp=30))
    stripes = m.part("Stripes", yellow, "SmoothPlastic", sharp=30)
    for z0 in (0.68, 0.9, 1.12):
        bl.band(stripes, [z0, z0 + 0.1], lambda z: (bl.edge_x(z, -1) - 0.005, bl.edge_x(z) + 0.005), eps=0.006)
    ric = m.part("Ricasso", yellow, "SmoothPlastic", sharp=40)
    ricasso(ric)
    hilt = m.part("Hilt", black, "Metal", sharp=40)
    for z in (0.33, 0.45, 0.57):
        hilt.box((0.1, 0.074, 0.05), at=(0, 0, z), bevel=0.01, segments=1)
    quillon_block(hilt, size=(0.14, 0.12, 0.1))
    rod(hilt, knuckle_bow_pts(0.36), 0.024, 0.02)
    # Two pairs of amber wasp wings fan out of the quillon block, veined in black.
    wings = m.part("Wings", (255, 214, 120), "Glass", sharp=40, transparency=0.35)
    veins = m.part("Veins", black, "SmoothPlastic")
    for s in (1, -1):
        for ln, ang, w in ((0.5, 62, 0.16), (0.36, 82, 0.12)):
            a = math.radians(ang)
            d = V(s * math.sin(a), 0, math.cos(a))
            frame = basis(V(math.cos(a), 0, -s * math.sin(a)), d, V(s * 0.05, 0, R_QZ + 0.02))
            petal(wings, ln, w, 0.018, frame, base=0.25, n=6, round_tip=True)
            tip = frame @ V(0, 0, ln * 0.9)
            veins.tube([frame @ V(0, 0, 0.0), frame @ V(0, 0, ln * 0.5), tip], [0.012, 0.009, 0.005], segments=5)
    rapier_grip(m, black, "SmoothPlastic", yellow, ferrule=black)
    # The pommel is the wasp's striped abdomen, ending in a stinger.
    belly = m.part("Abdomen", yellow, "SmoothPlastic")
    belly.ball((0.1, 0.09, 0.15), at=(0, 0, R_PZ - 0.04), segments=12, rings=8)
    bands = m.part("AbdomenBands", black, "SmoothPlastic")
    for zc, rr in ((R_PZ + 0.07, 0.078), (R_PZ - 0.02, 0.1), (R_PZ - 0.11, 0.076)):
        bands.torus(rr - 0.012, 0.022, at=(0, 0, zc), segments=14, sides=5)
    bands.horn(V(0, 0, R_PZ - 0.16), (0, 0, -1), 0.14, 0.03, segments=6, steps=3)
    hilt.lathe([(0.0, 0.0), (0.05, 0.0), (0.06, 0.03), (0.0, 0.05)], a=(0, 0, R_LO - 0.04), segments=10)
    return m


def vine(part, pts, r, twist=5.0, strands=2, n=3, spread=None, segments=6):
    """Strands twisted round a curve, like a vine or twisted wire."""
    path = spline(pts, n)
    spread = r * 1.1 if spread is None else spread
    total = sum((b - a).length for a, b in zip(path, path[1:]))
    out = []
    for k in range(strands):
        acc, strand = 0.0, []
        for i, p in enumerate(path):
            if i:
                acc += (p - path[i - 1]).length
            tan = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            ref = V(0, 1, 0) if abs(tan.y) < 0.9 else V(1, 0, 0)
            u = tan.cross(ref).normalized()
            w = tan.cross(u).normalized()
            ang = TAU * twist * acc / max(total, 1e-6) + TAU * k / strands
            strand.append(p + (u * math.cos(ang) + w * math.sin(ang)) * spread)
        out += part.tube(strand, r, segments=segments)
    return path, out


def silver_thorn():
    m = G.Model("SilverThorn", "Weapon")
    silver = "Silver"
    bl = rapier_blade(w0=0.074, w1=0.02)
    bl.build(m.part("Blade", silver, "Metal", sharp=30))
    hilt = m.part("Hilt", (196, 202, 216), "Metal", sharp=40)
    ricasso(hilt)
    quillon_block(hilt)
    egg_pommel(hilt, r=0.1, button=False)
    # A thorny silver vine forms the knuckle bow, the quillons and a loop each side.
    vines = m.part("Vines", silver, "Metal")
    bow, _ = vine(vines, knuckle_bow_pts(0.4), 0.016, twist=4.5)
    back, _ = vine(vines, [V(0, 0, R_QZ), V(-0.2, 0, R_QZ + 0.04), V(-0.34, 0, R_QZ + 0.12), V(-0.36, 0, R_QZ + 0.24)],
                   0.016, twist=2.0)
    loops = []
    for s in (1, -1):
        loop = [V(0.0, s * 0.04, R_QZ), V(0.1, s * 0.18, R_QZ - 0.06), V(0.0, s * 0.27, R_QZ - 0.12),
                V(-0.14, s * 0.18, R_QZ - 0.08), V(-0.06, s * 0.05, R_QZ - 0.02)]
        p, _ = vine(vines, loop, 0.014, twist=2.5)
        loops.append(p)
    thorns = m.part("Thorns", (226, 230, 240), "Metal")
    for path, step, seed in ((bow, 3, 0), (back, 3, 1), (loops[0], 4, 2), (loops[1], 4, 3)):
        for i in range(2, len(path) - 1, step):
            tan = (path[i + 1] - path[i - 1]).normalized()
            ang = (i * 2.4 + seed) % TAU
            ref = V(0, 1, 0) if abs(tan.y) < 0.9 else V(1, 0, 0)
            u = tan.cross(ref).normalized()
            w = tan.cross(u).normalized()
            d = (u * math.cos(ang) + w * math.sin(ang)) + tan * 0.5
            thorns.horn(path[i], d, 0.09, 0.022, segments=5, steps=2)
    leaves = m.part("Leaves", (150, 160, 176), "Metal", sharp=40)
    for path, idx, s in ((bow, 5, 1), (bow, 11, -1), (back, 4, 1)):
        p = path[idx]
        tan = (path[idx + 1] - path[idx - 1]).normalized()
        out = V(0, s, 0).cross(tan).normalized() * 0.4 + V(0, s * 0.8, 0)
        petal(leaves, 0.14, 0.08, 0.016, basis(tan, out, p), cup=0.01)
    # Emeralds set in the quillon block and the pommel.
    gems = m.part("Emeralds", "Emerald", "SmoothPlastic", reflectance=GEM_SHINE)
    for s in (1, -1):
        gems.gem(0.045, at=(0, s * 0.058, R_QZ), r=(90, 0, 0), facets=8, height=0.6)
    gems.gem(0.05, at=(0, 0, R_PZ - 0.1), facets=8, height=1.0)
    rapier_grip(m, (36, 72, 52), "Leather", silver, ferrule=silver)
    return m


def spiritpiercer():
    m = G.Model("Spiritpiercer", "Weapon")
    ghost = (150, 232, 255)
    bl = rapier_blade(w0=0.085, w1=0.026, th=0.07)
    bl.build(m.part("Blade", (176, 226, 255), "Glass", sharp=30, transparency=0.45))
    core = rapier_blade(z0=0.6, tip=3.84, w0=0.03, w1=0.01, th=0.03, point=0.2, edge=0.6)
    core.build(m.part("SpiritCore", ghost, "Neon", glow={"range": 6, "brightness": 1}))
    hilt = m.part("Hilt", "Silver", "Metal", sharp=40)
    ricasso(hilt)
    quillon_block(hilt)
    rod(hilt, knuckle_bow_pts(), 0.024)
    swept_bars(hilt, r=0.018)
    rod(hilt, [V(0, 0, R_QZ), V(-0.22, 0, R_QZ + 0.04), V(-0.34, 0, R_QZ + 0.14)], 0.024, 0.016)
    egg_pommel(hilt, r=0.1, button=False)
    # Ghostly wisps curl off the hilt.
    wisp = m.part("Wisps", (206, 240, 255), "Glass", transparency=0.3)
    for start, d, s, ln in ((V(-0.345, 0, R_QZ + 0.13), V(-0.6, 0, 1), 1, 0.4), (V(0.37, 0, 0.0), V(1, 0, 0.5), -1, 0.34),
                            (V(0.0, 0, R_PZ - 0.13), V(0.25, 0, -1), 1, 0.3)):
        d = d.normalized()
        side = V(0, 1, 0).cross(d).normalized()
        pts = [start + d * (ln * i / 9) + side * (0.07 * s * math.sin(i / 9 * 5.5) * (i / 9) ** 0.7) for i in range(10)]
        wisp.tube(pts, [lerp(0.028, 0.004, i / 9) for i in range(10)], segments=6)
    gem = m.part("SpiritGems", ghost, "Neon", glow={"range": 3, "brightness": 0.7})
    for s in (1, -1):
        gem.gem(0.04, at=(0, s * 0.058, R_QZ), r=(90, 0, 0), facets=6, height=0.7)
    gem.ball(0.05, at=(0, 0, R_PZ - 0.1), segments=10, rings=6)
    rapier_grip(m, "Pearl", "Leather", "Silver")
    return m


def rosethorn():
    m = G.Model("Rosethorn", "Weapon")
    rose = (255, 70, 120)
    bl = rapier_blade(z0=0.66, w0=0.074, w1=0.022)
    bl.build(m.part("Blade", (232, 214, 214), "Metal", sharp=30))
    bl.band(m.part("Fuller", rose, "Neon", sharp=30, glow={"range": 5, "brightness": 1}),
            [lerp(0.72, 2.6, i / 4) for i in range(5)],
            lambda z: (-0.012 * min(1, (2.6 - z) / 0.4) - 0.001, 0.012 * min(1, (2.6 - z) / 0.4) + 0.001), eps=0.005)
    hilt = m.part("Hilt", ROSE_GOLD, "Metal", sharp=40)
    ricasso(hilt, z1=0.68)
    quillon_block(hilt)
    egg_pommel(hilt, r=0.09, button=False)
    # The cup guard is a rose in bloom: rose-gold outer petals, glowing inner petals, green-gold sepals beneath.
    outer = m.part("RosePetals", ROSE_GOLD, "Metal", sharp=50)
    inner = m.part("GlowPetals", rose, "Neon", glow={"range": 5, "brightness": 1.2})
    base_z = R_QZ + 0.06
    for i in range(7):
        a = TAU * i / 7
        d = V(math.cos(a), math.sin(a), 0.62)
        side = V(-math.sin(a), math.cos(a), 0)
        petal(outer, 0.3, 0.26, 0.028, basis(side, d, V(math.cos(a) * 0.05, math.sin(a) * 0.05, base_z)),
              cup=-0.07, curl=0.05, n=6, base=0.25, round_tip=True)
    for i in range(5):
        a = TAU * (i + 0.4) / 5
        d = V(math.cos(a), math.sin(a), 1.5)
        side = V(-math.sin(a), math.cos(a), 0)
        petal(inner, 0.22, 0.2, 0.026, basis(side, d, V(math.cos(a) * 0.04, math.sin(a) * 0.04, base_z + 0.02)),
              cup=-0.06, curl=0.02, n=5, base=0.25, round_tip=True)
    sepal = m.part("Sepals", (110, 150, 80), "Metal", sharp=50)
    for i in range(5):
        a = TAU * (i + 0.5) / 5
        d = V(math.cos(a), math.sin(a), -0.15)
        side = V(-math.sin(a), math.cos(a), 0)
        petal(sepal, 0.2, 0.08, 0.02, basis(side, d, V(math.cos(a) * 0.04, math.sin(a) * 0.04, base_z - 0.02)),
              cup=-0.01, curl=0.03, n=4)
    # A thorny rose stem is the knuckle bow, with a leaf.
    stem = m.part("Stem", (104, 140, 76), "Metal", sharp=40)
    bow = spline(knuckle_bow_pts(0.4), 3)
    stem.tube(bow, [0.026] * len(bow), segments=8)
    for i in range(2, len(bow) - 2, 3):
        tan = (bow[i + 1] - bow[i - 1]).normalized()
        out = tan.cross(V(0, 1 if i % 2 else -1, 0)).normalized()
        stem.horn(bow[i], out * 0.7 + V(0, (-1) ** i * 0.6, 0) + tan * 0.4, 0.08, 0.024, segments=5, steps=2)
    leaf_at = bow[8]
    tan = (bow[9] - bow[7]).normalized()
    petal(stem, 0.2, 0.11, 0.018, basis(tan, V(0.6, 0.6, 0.1), leaf_at), cup=0.015, curl=0.02)
    # A rosebud set on the pommel.
    bud = m.part("Bud", rose, "Neon", glow={"range": 3, "brightness": 0.7})
    bud.ball((0.06, 0.06, 0.08), at=(0, 0, R_PZ - 0.13), segments=10, rings=6)
    for i in range(4):
        a = TAU * i / 4
        petal(outer, 0.13, 0.1, 0.02, basis(V(-math.sin(a), math.cos(a), 0), V(math.cos(a) * 0.35, math.sin(a) * 0.35, -1),
                                            V(math.cos(a) * 0.04, math.sin(a) * 0.04, R_PZ - 0.08)), cup=-0.02, n=4)
    rapier_grip(m, (120, 30, 54), "Leather", ROSE_GOLD)
    return m


def starneedle():
    m = G.Model("Starneedle", "Weapon")
    star_light = (255, 236, 160)
    edge = (176, 220, 255)
    bl = rapier_blade(z0=0.6, tip=4.05, w0=0.08, w1=0.024, th=0.062)
    bl.build(m.part("Blade", (232, 236, 246), "Metal", sharp=30))
    glow = m.part("Edge", edge, "Neon", sharp=30, glow={"range": 7, "brightness": 1.3})
    bl.edge_band(glow, 0.55, side=1, z_from=0.66)
    bl.edge_band(glow, 0.55, side=-1, z_from=0.66)
    hilt = m.part("Hilt", "Gold", "Metal", sharp=40)
    ricasso(hilt, z1=0.66)
    quillon_block(hilt)
    rod(hilt, knuckle_bow_pts(0.36), 0.024, 0.02)
    # The guard is a great four-pointed gold star with a silver star behind it, both in the blade's plane.
    star = m.part("Star", "Gold", "Metal", sharp=20)
    sz = 0.34
    star3d(star, 4, [0.5, 0.4, 0.5, 0.15], 0.1, 0.075, G.place((0, 0, sz)), spin=0)
    silver = m.part("StarBack", "Silver", "Metal", sharp=20)
    star3d(silver, 4, 0.32, 0.09, 0.05, G.place((0, 0, sz), r=(0, 45, 0)), spin=0)
    # A glowing star gem sits in the heart of it, front and back, and another caps the pommel.
    gem = m.part("StarGem", star_light, "Neon", glow={"range": 8, "brightness": 1.6})
    star3d(gem, 4, 0.17, 0.06, 0.12, G.place((0, 0, sz)), spin=0)
    star3d(gem, 5, 0.09, 0.04, 0.05, G.place((0, 0, R_PZ - 0.08)), spin=90)
    pom = m.part("Pommel", "Gold", "Metal", sharp=40)
    pom.ball((0.09, 0.07, 0.08), at=(0, 0, R_PZ + 0.02), segments=12, rings=8)
    pom.torus(0.09, 0.02, at=(0, 0, R_PZ - 0.08), r=(90, 0, 0), segments=16, sides=5)
    rapier_grip(m, (30, 36, 86), "Leather", "Gold", ferrule="Gold")
    return m


# ----------------------------------------------------------------------------------------------------------------------
# Daggers and knives (~2 studs, held like a sword): grip from D_LO to D_HI, guard just above, blade to about 1.55.

D_LO, D_HI = -0.28, 0.17


def dagger_blade(z0=0.24, tip=1.56, w0=0.11, bulge=0.15, th=0.07, edge=0.6, xo=None, n=10):
    """A double-edged leaf-shaped dagger blade. xo(t) can bend or wave it."""
    samples = []
    for i in range(n + 1):
        t = i / n
        t = 1 - (1 - t) ** 1.25  # more stations towards the point
        z = lerp(z0, tip, t)
        w = w0 * (1 - t ** 2.4) * (1 + bulge * math.sin(PI * min(1.0, t * 1.4)))
        samples.append((z, w, w, xo(t) if xo else 0.0, th * (1 - t ** 1.6)))
    return Blade(samples, single=False, edge=edge)


def ring_wraps(part, lo, hi, r, count, minor=0.018):
    for i in range(count):
        z = lerp(lo, hi, (i + 0.5) / count)
        part.torus(r, minor, at=(0, 0, z), segments=12, sides=5)


def rusty_knife():
    m = G.Model("RustyKnife", "Weapon")
    bl = katana_blade(z0=0.2, tip=1.48, w0=0.22, w1=0.2, curve=0.0, kissaki=0.55, th=0.05, edge=0.5, nb=4, drop=0.12,
                      notches=((0.66, 0.025), (1.02, 0.02)))
    bl.build(m.part("Blade", (140, 100, 74), "CorrodedMetal", sharp=30))
    bl.edge_band(m.part("Edge", (150, 152, 160), "Metal", sharp=30), 0.3, z_from=0.24)
    # Two wooden scales riveted either side of the tang.
    outline = [(-0.085, 0.2), (0.09, 0.2), (0.1, 0.06), (0.094, -0.14), (0.108, -0.29), (0.088, -0.36),
               (-0.07, -0.36), (-0.098, -0.28), (-0.09, -0.1), (-0.086, 0.1)]
    tang = m.part("Tang", (120, 86, 64), "CorrodedMetal", sharp=40)
    slab(tang, offset_outline(outline, -0.006), 0.026, bevel=0.004)
    scales = m.part("Handle", "DarkWood", "Wood", sharp=40)
    for s in (1, -1):
        slab(scales, outline, 0.042, at=(0, s * 0.033, 0), bevel=0.014)
    rivets = m.part("Rivets", BRASS, "Metal")
    for z in (-0.25, -0.06, 0.12):
        rivets.cylinder(0.022, 0.022, (0, -0.062, z), (0, 0.062, z), segments=8)
    return m


def iron_dagger():
    m = G.Model("IronDagger", "Weapon")
    bl = dagger_blade()
    bl.build(m.part("Blade", (154, 158, 168), "Metal", sharp=30))
    bl.band(m.part("Fuller", (92, 96, 108), "Metal", sharp=30), [lerp(0.3, 1.0, i / 3) for i in range(4)],
            lambda z: (-0.014 * min(1, (1.0 - z) / 0.2) - 0.001, 0.014 * min(1, (1.0 - z) / 0.2) + 0.001), eps=0.004)
    guard = m.part("Guard", "DarkSteel", "Metal", sharp=35)
    guard.box((0.5, 0.11, 0.07), at=(0, 0, 0.215), bevel=0.02, segments=1)
    for s in (1, -1):
        guard.ball(0.05, at=(s * 0.26, 0, 0.215), segments=10, rings=6)
    grip = m.part("Grip", "Leather", "Leather")
    grip.cylinder(0.058, 0.058, (0, 0, D_LO), (0, 0, D_HI + 0.01), segments=10)
    ring_wraps(grip, D_LO + 0.02, D_HI - 0.02, 0.06, 4)
    pommel = m.part("Pommel", "DarkSteel", "Metal", sharp=40)
    pommel.lathe([(0.0, 0.0), (0.05, 0.0), (0.09, 0.03), (0.095, 0.07), (0.07, 0.1), (0.0, 0.11)],
                 a=(0, 0, D_LO - 0.1), segments=12, scale=(1, 0.75))
    return m


def steel_dirk():
    m = G.Model("SteelDirk", "Weapon")
    bl = katana_blade(z0=0.2, tip=1.62, w0=0.17, w1=0.13, curve=0.0, kissaki=0.34, th=0.058, edge=0.6, nb=5, drop=0.6)
    bl.build(m.part("Blade", "Steel", "Metal", sharp=30))
    groove = m.part("BackFuller", "DarkSteel", "Metal", sharp=30)
    bl.band(groove, [lerp(0.28, 1.1, i / 3) for i in range(4)],
            lambda z: (bl.edge_x(z, -1) + 0.012, bl.edge_x(z, -1) + 0.012 + 0.03 * min(1, (1.1 - z) / 0.2) + 0.001),
            eps=0.004)
    ferrule = m.part("Ferrule", "Steel", "Metal", sharp=40)
    ferrule.lathe([(0.0, 0.0), (0.07, 0.0), (0.095, 0.03), (0.1, 0.07), (0.09, 0.1), (0.0, 0.1)],
                  a=(0, 0, D_HI - 0.02), segments=14, scale=(1.15, 0.85))
    # A swelling black-wood grip carved with diamond knotwork, studded with brass.
    def thistle(z):
        t = (z - D_LO) / (D_HI - D_LO)
        return 0.058 * (0.9 + 0.22 * math.sin(PI * t))

    core = m.part("Grip", (44, 36, 32), "Wood")
    core.lathe([(0.0, 0.0)] + [(thistle(lerp(D_LO, D_HI, t)), t) for t in (0, 0.25, 0.5, 0.75, 1)] + [(0.0, 1.0)],
               a=(0, 0, D_LO), b=(0, 0, D_HI), segments=12)
    knots = m.part("Knotwork", (70, 58, 50), "Wood", sharp=50)
    for hand in (1, -1):
        helix(knots, D_LO + 0.03, D_HI - 0.03, thistle, 2.5, phase=PI / 2, hand=hand, width=0.04, thick=0.008, steps=8)
    studs = m.part("Studs", BRASS, "Metal")
    lo, hi = D_LO + 0.03, D_HI - 0.03
    for k in range(5):
        z = lerp(lo, hi, k / 5)
        a = PI / 2 + PI * k
        r = thistle(z)
        studs.ball(0.022, at=(math.cos(a) * r, math.sin(a) * r, z), segments=8, rings=5)
    pommel = m.part("Pommel", "Steel", "Metal", sharp=40)
    pommel.lathe([(0.0, -0.03), (0.03, -0.03), (0.04, 0.0), (0.09, 0.01), (0.1, 0.04), (0.07, 0.06), (0.0, 0.06)],
                 a=(0, 0, D_LO - 0.06), segments=14)
    return m


def fang_knife():
    m = G.Model("FangKnife", "Weapon")
    chitin = (46, 34, 56)
    fang = m.part("Blade", (58, 44, 72), "SmoothPlastic", reflectance=0.12)
    verts = fang.horn(V(0, 0, 0.2), (0, 0, 1), 1.36, 0.12, curve=(-0.3, 0, 0), segments=10, steps=10)
    squash(verts, sy=0.5)
    edge = m.part("FangEdge", (236, 226, 214), "SmoothPlastic")
    edge_pts = []
    for i in range(9):
        t = 0.15 + 0.8 * i / 8
        bend = -0.3 * t * t
        edge_pts.append(V(bend + 0.12 * (1 - t) ** 0.9 - 0.004, 0, 0.2 + 1.36 * t))
    edge.tube(edge_pts, [0.022 * (1 - i / 8) ** 0.7 + 0.003 for i in range(9)], segments=5)
    # A banded chitin collar where the fang meets the hilt, with two spider legs bent down as the guard.
    collar = m.part("Collar", (120, 34, 40), "SmoothPlastic", sharp=40)
    for z, rr in ((0.18, 0.14), (0.25, 0.12)):
        collar.lathe([(0.0, 0.0), (rr, 0.0), (rr + 0.01, 0.025), (rr, 0.05), (0.0, 0.05)], a=(0, 0, z - 0.025),
                     segments=12, scale=(1, 0.7))
    legs = m.part("Legs", chitin, "SmoothPlastic", reflectance=0.1)
    for s in (1, -1):
        knee = V(s * 0.3, 0, 0.3)
        legs.limb(V(s * 0.1, 0, 0.2), knee, 0.035, 0.03, segments=8)
        legs.horn(knee, (s * 0.35, 0, -1), 0.3, 0.03, curve=(s * -0.06, 0, 0), segments=6, steps=4)
        collar.ball(0.04, at=knee, segments=8, rings=6)
    # Spider-silk wrapping over a dark grip, a strand trailing loose.
    core = m.part("Grip", chitin, "SmoothPlastic")
    core.cylinder(0.056, 0.06, (0, 0, D_LO), (0, 0, D_HI), segments=10)
    silk = m.part("Silk", (240, 238, 232), "Fabric")
    for hand, ph in ((1, 0.0), (-1, 1.0)):
        helix(silk, D_LO + 0.02, D_HI - 0.02, 0.06, 3.0, phase=ph, hand=hand, width=0.035, thick=0.01, steps=7)
    silk.tube([V(0.05, 0.02, D_LO + 0.05), V(0.1, 0.03, D_LO - 0.05), V(0.09, 0.0, D_LO - 0.2)], [0.012, 0.01, 0.006],
              segments=5)
    # The pommel is a spider's abdomen with a red hourglass.
    belly = m.part("Abdomen", chitin, "SmoothPlastic", reflectance=0.12)
    belly.ball((0.1, 0.09, 0.13), at=(0, 0, D_LO - 0.1), segments=12, rings=8)
    mark = m.part("Hourglass", (210, 30, 40), "SmoothPlastic")
    for s in (1, -1):
        slab(mark, [(-0.035, 0.05), (0.035, 0.05), (0.008, 0.0), (0.035, -0.05), (-0.035, -0.05), (-0.008, 0.0)],
             0.02, at=(0, s * 0.084, D_LO - 0.1), bevel=0.004)
    return m


def bandit_shiv():
    m = G.Model("BanditShiv", "Weapon")
    bl = katana_blade(z0=0.2, tip=1.5, w0=0.15, w1=0.1, curve=-0.04, kissaki=0.4, th=0.05, edge=0.55, nb=5, drop=0.5,
                      notches=((0.36, 0.03), (0.48, 0.03), (0.6, 0.03), (0.9, 0.02)))
    bl.build(m.part("Blade", (54, 52, 60), "Metal", sharp=30))
    bl.edge_band(m.part("Edge", (170, 172, 180), "Metal", sharp=30), 0.32, z_from=0.24)
    # A crude guard of bent iron rod.
    guard = m.part("Guard", (92, 90, 96), "Metal")
    rod(guard, [V(-0.2, 0, 0.26), V(-0.08, 0, 0.2), V(0.08, 0, 0.2), V(0.18, 0, 0.14), V(0.2, 0, 0.04)], 0.026,
        0.02, segments=7)
    # Cloth-strip wrapping with a red rag knotted on.
    core = m.part("Grip", (60, 52, 46), "Wood")
    core.cylinder(0.055, 0.058, (0, 0, D_LO), (0, 0, D_HI + 0.03), segments=10)
    wrap = m.part("Wrap", (128, 108, 84), "Fabric", sharp=50)
    helix(wrap, D_LO + 0.02, D_HI, 0.057, 3.5, width=0.07, thick=0.014, steps=7)
    rag = m.part("Rag", (150, 40, 40), "Fabric")
    rag.torus(0.07, 0.02, at=(0, 0, 0.08), segments=12, sides=5)
    flatband = [(1, 0.25), (-1, 0.25), (-1, -0.25), (1, -0.25)]
    rag.tube([V(0.07, 0, 0.08), V(0.13, 0.02, 0.0), V(0.15, 0.0, -0.14), V(0.17, -0.02, -0.26)], [0.04, 0.042, 0.04,
                                                                                                    0.03],
             profile=flatband)
    ring = m.part("Pommel", (92, 90, 96), "Metal")
    ring.cylinder(0.05, 0.04, (0, 0, D_LO + 0.02), (0, 0, D_LO - 0.05), segments=10)
    ring.torus(0.085, 0.024, at=(0, 0, D_LO - 0.13), r=(90, 0, 0), segments=16, sides=6)
    return m


def serpent_kris():
    m = G.Model("SerpentKris", "Weapon")
    gold = "Gold"
    bl = dagger_blade(z0=0.3, tip=1.62, w0=0.09, bulge=0.05, th=0.06, edge=0.6, n=28,
                      xo=lambda t: 0.04 * math.sin(TAU * 3.5 * t) * (1 - t * 0.6))
    bl.build(m.part("Blade", (126, 132, 150), "Metal", sharp=30))
    # Pamor: pale wavy lines folded into the steel.
    pamor = m.part("Pamor", (196, 204, 220), "Metal", sharp=30)
    zs = [z for z in bl.zs if z < 1.4]
    for f in (-0.45, 0.4):
        bl.band(pamor, zs, lambda z, f=f: (bl.params(z)[2] + f * bl.params(z)[1] - 0.008,
                                           bl.params(z)[2] + f * bl.params(z)[1] + 0.008), eps=0.004)
    # The ganja: the kris's asymmetric base, swept into a hook on the edge side.
    ganja = m.part("Ganja", gold, "Metal", sharp=40)
    slab(ganja, [(-0.11, 0.24), (0.1, 0.24), (0.2, 0.27), (0.25, 0.33), (0.2, 0.3), (0.14, 0.33), (0.06, 0.34),
                 (-0.06, 0.33), (-0.11, 0.3)], 0.08, bevel=0.012)
    ganja.lathe([(0.0, 0.0), (0.06, 0.0), (0.09, 0.04), (0.1, 0.08), (0.08, 0.1), (0.0, 0.1)], a=(0, 0, D_HI - 0.01),
                segments=12, scale=(1.2, 0.85))
    # A gold serpent coils down the dark grip; its head is the pommel.
    core = m.part("Grip", "DarkWood", "Wood")
    core.cylinder(0.055, 0.06, (0, 0, D_LO - 0.02), (0, 0, D_HI), segments=10)
    snake = m.part("Serpent", gold, "Metal")
    pts = []
    for i in range(17):
        t = i / 16
        a = PI / 2 + TAU * 2.0 * t
        z = lerp(D_HI - 0.02, D_LO + 0.02, t)
        pts.append(V(math.cos(a) * 0.066, math.sin(a) * 0.066, z))
    pts += [V(0.03, 0.04, D_LO - 0.04), V(0.06, 0.0, D_LO - 0.1)]
    snake.tube(pts, [lerp(0.01, 0.03, min(1, i / 8)) for i in range(len(pts))], segments=7)
    head_c = V(0.09, 0, D_LO - 0.15)
    d = V(0.55, 0, -0.84).normalized()
    snake.ball((0.076, 0.066, 0.115), at=head_c, r=G.aim(d), segments=12, rings=8)
    snake.ball((0.058, 0.05, 0.075), at=head_c + d * 0.08 + V(0, 0, 0.0), r=G.aim(d), segments=10, rings=6)
    tongue = m.part("Tongue", (200, 40, 60), "SmoothPlastic")
    tip = head_c + d * 0.17
    for s in (1, -1):
        tongue.horn(tip - d * 0.03, d + V(0, s * 0.35, 0), 0.08, 0.012, segments=4, steps=2)
    eyes = m.part("Eyes", "Emerald", "SmoothPlastic", reflectance=GEM_SHINE)
    for s in (1, -1):
        eyes.gem(0.034, at=head_c + d * 0.03 + V(-0.02, s * 0.058, 0.012), r=(90, 0, 0), facets=6, height=0.7)
    return m


def shadowfang():
    m = G.Model("Shadowfang", "Weapon")
    # A fang: broad at the guard, its back hooking forward into a needle point over a glowing edge.
    samples = []
    for i in range(12):
        t = 1 - (1 - i / 11) ** 1.3
        back = -0.1 + 0.24 * t * t
        samples.append((lerp(0.22, 1.6, t), 0.0, 0.2 * (1 - t ** 1.4), back, 0.066 * (1 - t ** 1.8)))
    bl = Blade(samples, single=True, edge=0.6)
    bl.build(m.part("Blade", (72, 38, 108), "Metal", sharp=30))
    bl.edge_band(m.part("Edge", (190, 104, 255), "Neon", sharp=30, glow={"range": 5, "brightness": 1}), 0.45,
                 z_from=0.24)
    bl.band(m.part("SilverSpine", (176, 176, 196), "Metal", sharp=30), [z for z in bl.zs if z < 1.3] + [1.42],
            lambda z: (bl.edge_x(z, -1) - 0.02, bl.edge_x(z, -1) + (0.03 if z < 1.3 else 0.0)), eps=0.005)
    guard = m.part("Guard", (60, 60, 72), "Metal", sharp=40)
    guard.box((0.36, 0.11, 0.07), at=(0.01, 0, 0.2), bevel=0.02, segments=1)
    for s in (1, -1):
        guard.horn(V(s * 0.17, 0, 0.21), (s * 0.5, 0, 1), 0.24, 0.04, curve=(s * -0.08, 0, 0), segments=7, steps=4)
    grip = m.part("Grip", (28, 24, 34), "Leather")
    grip.cylinder(0.056, 0.058, (0, 0, D_LO), (0, 0, D_HI + 0.02), segments=10)
    wire = m.part("Wire", (150, 150, 170), "Metal", sharp=50)
    helix(wire, D_LO + 0.02, D_HI, 0.057, 4.0, width=0.024, thick=0.01, steps=6)
    # An amethyst held in a three-clawed silver setting.
    setting = m.part("Setting", (150, 150, 170), "Metal", sharp=40)
    setting.lathe([(0.0, 0.0), (0.06, 0.0), (0.075, 0.03), (0.06, 0.05), (0.0, 0.05)], a=(0, 0, D_LO - 0.04),
                  segments=12)
    gem = m.part("Amethyst", "Amethyst", "SmoothPlastic", reflectance=GEM_SHINE)
    gem.gem(0.07, at=(0, 0, D_LO - 0.12), facets=8, height=1.2)
    for i in range(3):
        a = TAU * i / 3
        setting.horn(V(math.cos(a) * 0.05, math.sin(a) * 0.05, D_LO - 0.03),
                     (math.cos(a) * 0.35, math.sin(a) * 0.35, -1), 0.12, 0.018, curve=(-math.cos(a) * 0.04,
                                                                                         -math.sin(a) * 0.04, 0),
                     segments=5, steps=3)
    return m


def venom_edge():
    m = G.Model("VenomEdge", "Weapon")
    venom = "Poison"
    bl = dagger_blade(w0=0.12, bulge=0.12, th=0.074, edge=0.55)
    bl.build(m.part("Blade", (50, 74, 58), "Metal", sharp=30))
    goo = m.part("Venom", venom, "Neon", sharp=30, glow={"range": 5, "brightness": 1.1})
    vz = [lerp(0.26, 1.28, i / 6) for i in range(7)]
    bl.band(goo, vz, lambda z: (-0.026 * min(1, (1.28 - z) / 0.5) - 0.002, 0.026 * min(1, (1.28 - z) / 0.5) + 0.002),
            eps=0.006)
    # An ornate guard with two curved fangs; venom drips from their tips.
    guard = m.part("Guard", (40, 46, 44), "Metal", sharp=40)
    guard.box((0.3, 0.12, 0.08), at=(0, 0, 0.21), bevel=0.02, segments=1)
    guard.lathe([(0.0, 0.0), (0.07, 0.0), (0.1, 0.03), (0.07, 0.06), (0.0, 0.06)], a=(0, 0, 0.17), segments=12,
                scale=(1, 0.8))
    fangs = m.part("Fangs", "Bone", "SmoothPlastic")
    tips = []
    for s in (1, -1):
        base = V(s * 0.14, 0, 0.22)
        fangs.horn(base, (s * 1, 0, 0.2), 0.3, 0.05, curve=(s * 0.02, 0, -0.2), segments=8, steps=5)
        tips.append(base + V(s * 0.3, 0, 0.06) + V(s * 0.02, 0, -0.2))
    for s, tip in zip((1, -1), tips):
        drop = tip + V(-s * 0.01, 0, -0.05)
        goo.cylinder(0.012, 0.016, tip + V(-s * 0.012, 0, 0.01), drop, segments=6)
        goo.lathe([(0.0, 0.0), (0.03, 0.02), (0.034, 0.045), (0.02, 0.07), (0.0, 0.09)], a=drop + V(0, 0, -0.08),
                  segments=8)
    # A drip beading off the channel at the guard.
    goo.lathe([(0.0, 0.0), (0.024, 0.25), (0.028, 0.5), (0.0, 1.0)], a=(0.0, 0.066, 0.1), b=(0.0, 0.062, 0.19),
              segments=8)
    grip = m.part("Grip", (36, 40, 38), "Leather")
    grip.cylinder(0.056, 0.058, (0, 0, D_LO), (0, 0, D_HI), segments=10)
    wire = m.part("Wire", (110, 200, 80), "Metal", sharp=50)
    helix(wire, D_LO + 0.02, D_HI - 0.02, 0.057, 4.0, width=0.024, thick=0.01, steps=6)
    # The pommel is a glass vial of venom with a gold cap.
    cap = m.part("Caps", "Gold", "Metal", sharp=40)
    cap.lathe([(0.0, 0.0), (0.07, 0.0), (0.08, 0.025), (0.06, 0.04), (0.0, 0.04)], a=(0, 0, D_LO - 0.03), segments=12)
    cap.lathe([(0.0, 0.0), (0.05, 0.0), (0.055, 0.02), (0.03, 0.04), (0.0, 0.05)], a=(0, 0, D_LO - 0.26), segments=10)
    vial = m.part("Vial", (200, 240, 210), "Glass", transparency=0.4)
    vial.lathe([(0.0, 0.0), (0.05, 0.0), (0.08, 0.05), (0.085, 0.12), (0.06, 0.18), (0.04, 0.2), (0.0, 0.2)],
               a=(0, 0, D_LO - 0.24), segments=12)
    goo.ball((0.06, 0.06, 0.06), at=(0, 0, D_LO - 0.155), segments=10, rings=6)
    return m


def nightwhisper():
    m = G.Model("Nightwhisper", "Weapon")
    black = (30, 26, 42)
    star = (220, 236, 255)
    z0, tip = 0.24, 1.66
    samples = []
    for i in range(15):
        t = i / 14
        t = 1 - (1 - t) ** 1.2
        z = lerp(z0, tip, t)
        back = -0.1 - 0.46 * t * t
        w = (0.2 + 0.12 * math.sin(PI * min(1.0, t * 1.15))) * (1 - t ** 3) ** 0.8
        samples.append((z, 0.0, w, back + 0.1 * t ** 3 * (1 - t), 0.07 * (1 - t ** 2) ** 0.7 + 0.0))
    bl = Blade(samples, single=True, edge=0.6)
    bl.build(m.part("Blade", black, "Metal", sharp=30))
    edge = m.part("Edge", (150, 130, 255), "Neon", sharp=30, glow={"range": 6, "brightness": 1.2})
    bl.edge_band(edge, 0.35, z_from=0.28)
    # Starlight specks scattered over both flats.
    specks = m.part("Starlight", star, "Neon", glow={"range": 5, "brightness": 1})
    spots = [(0.42, 0.45, 0.022), (0.58, 0.2, 0.014), (0.7, 0.7, 0.018), (0.82, 0.35, 0.026), (0.95, 0.6, 0.014),
             (1.05, 0.25, 0.018), (1.16, 0.5, 0.022), (1.28, 0.3, 0.014), (1.38, 0.55, 0.016), (0.5, 0.85, 0.012),
             (1.48, 0.4, 0.012)]
    for z, f, size in spots:
        x = lerp(bl.edge_x(z, -1), bl.edge_x(z), f)
        for s in (1, -1):
            y = bl.y_at(z, x)
            sl = (bl.y_at(z, x + 0.01) - bl.y_at(z, x - 0.01)) / 0.02
            outline = []
            for k in range(8):
                a = PI / 4 * k
                rr = size if k % 2 == 0 else size * 0.35
                outline.append((math.cos(a) * rr, math.sin(a) * rr))
            slab(specks, outline, 0.012, at=(x, s * (y + 0.003), z), r=(0, 0, s * math.degrees(math.atan(sl))),
                 bevel=0.003)
    # A smaller crescent horn sweeps back off the guard, so the whole blade reads as a crescent moon.
    horn = m.part("BackHorn", black, "Metal", sharp=30)
    hv = horn.horn(V(-0.08, 0, 0.26), (-1, 0, 0.6), 0.36, 0.07, curve=(0.04, 0, 0.16), segments=8, steps=6)
    squash(hv, sy=0.45)
    guard = m.part("Guard", "Silver", "Metal", sharp=40)
    r0, r1, d = 0.2, 0.15, 0.08
    xi = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
    yi = math.sqrt(r0 * r0 - xi * xi)
    a_max, b_max = math.atan2(yi, xi), math.atan2(yi, xi - d)
    outer = [(math.cos(a) * r0, math.sin(a) * r0 * 0.7) for a in [lerp(a_max, TAU - a_max, i / 16) for i in range(17)]]
    inner = [(d + math.cos(a) * r1, math.sin(a) * r1 * 0.7) for a in [lerp(TAU - b_max, b_max, i / 12)
                                                                       for i in range(1, 12)]]
    slab_xy(guard, [(-x, y) for x, y in outer + inner], 0.07, 0.2, bevel=0.012)
    trim = m.part("GoldTrim", "Gold", "Metal", sharp=40)
    trim.lathe([(0.0, 0.0), (0.075, 0.0), (0.09, 0.03), (0.075, 0.06), (0.0, 0.06)], a=(0, 0, 0.15), segments=12,
               scale=(1.2, 0.85))
    grip = m.part("Grip", (20, 18, 28), "Leather")
    grip.cylinder(0.055, 0.058, (0, 0, D_LO), (0, 0, D_HI), segments=10)
    wire = m.part("Wire", "Silver", "Metal", sharp=50)
    helix(wire, D_LO + 0.02, D_HI - 0.02, 0.057, 4.0, width=0.024, thick=0.01, steps=6)
    # A glowing moon orb cradled in a gold crescent.
    moon = m.part("MoonOrb", (226, 232, 255), "Neon", glow={"range": 6, "brightness": 1.2})
    moon.ball(0.075, at=(0, 0, D_LO - 0.12), segments=12, rings=8)
    cradle = [(math.cos(a) * 0.1, math.sin(a) * 0.1) for a in [lerp(0.0, PI, i / 10) for i in range(11)]]
    cradle += [(math.cos(a) * 0.07, math.sin(a) * 0.07) for a in [lerp(PI * 0.97, PI * 0.03, i / 10)
                                                                             for i in range(11)]]
    slab(trim, [(x, -zz) for x, zz in cradle], 0.05, at=(0, 0, D_LO - 0.12), bevel=0.008)
    trim.cylinder(0.04, 0.05, (0, 0, D_LO + 0.01), (0, 0, D_LO - 0.05), segments=10)
    return m


# ----------------------------------------------------------------------------------------------------------------------

BUILDERS = [
    ("BambooKatana", bamboo_katana),
    ("IronKatana", iron_katana),
    ("SteelKatana", steel_katana),
    ("RedwrapKatana", redwrap_katana),
    ("RoninBlade", ronin_blade),
    ("MoonlitKatana", moonlit_katana),
    ("Thunderclap", thunderclap),
    ("CrimsonLotus", crimson_lotus),
    ("Heavenfall", heavenfall),
    ("PracticeFoil", practice_foil),
    ("IronRapier", iron_rapier),
    ("SteelRapier", steel_rapier),
    ("DuelistRapier", duelist_rapier),
    ("Swiftsting", swiftsting),
    ("SilverThorn", silver_thorn),
    ("Spiritpiercer", spiritpiercer),
    ("Rosethorn", rosethorn),
    ("Starneedle", starneedle),
    ("RustyKnife", rusty_knife),
    ("IronDagger", iron_dagger),
    ("SteelDirk", steel_dirk),
    ("FangKnife", fang_knife),
    ("BanditShiv", bandit_shiv),
    ("SerpentKris", serpent_kris),
    ("Shadowfang", shadowfang),
    ("VenomEdge", venom_edge),
    ("Nightwhisper", nightwhisper),
]

models = [fn() for name, fn in BUILDERS if G.wanted(name)]
G.save_batch("WeaponsB", models, "Weapons")
