# Floor 1 beasts, batch B: ForestWolf, Bear, GiantWolf, DireWolf, Sphinx, Gryphon (all rig "Quadruped").
#
#   blender --background --factory-startup --python tools/blender/build_floor1_mobs_b.py -- [--preview <folder>] [--only A,B]
#
# Writes art/Enemies/Floor1MobsB.blend/.fbx and src/server/Modules/AssetManifests/Floor1MobsB.luau (see README.md).
# Every model stands on z = 0, faces +Y and is built from smooth lofted sections (body, head, legs) plus jagged fur
# collars and feather plates. The three wolves share one canine builder (`canine`) at different scales and detail.
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402
from mathutils import Matrix  # noqa: E402

G.reset()

SIDES = ((-1, "Left"), (1, "Right"))


# --------------------------------------------------------------------------------------------------------------------
# Shape helpers (on top of glazelib's Part shapes)


def sweep(part, pts, secs, n=10, side_ref=(1, 0, 0), power=1.0, caps=(True, True)):
    """Lofts cross-sections along a path. Each section is (rx, rup, rdown[, rx_neg]): rx along `side_ref` (projected
    square to the path), rup/rdown along side x tangent (for a path heading +Y that is +Z/-Z, for one heading -Z it is
    +Y/-Y). power < 1 makes the sections boxier. A section of zeros ends in a point."""
    pts = [V(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
        t.normalize()
        sr = V(side_ref)
        side = sr - t * sr.dot(t)
        if side.length < 1e-5:
            side = V(0, 0, 1) - t * t.z
        side.normalize()
        up = side.cross(t)
        sec = secs[i]
        rx, ru, rd = sec[0], sec[1], sec[2]
        rxn = sec[3] if len(sec) > 3 else rx
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n
            c, s = math.cos(a), math.sin(a)
            cx = math.copysign(abs(c) ** power, c)
            sy = math.copysign(abs(s) ** power, s)
            ring.append(p + side * (cx * (rx if c >= 0 else rxn)) + up * (sy * (ru if s >= 0 else rd)))
        rings.append(ring)
    return part.loft(rings, cap_start=caps[0], cap_end=caps[1])


def spike(part, base, direction, length, width, flat=0.45, normal=(0, 0, 1), curve=(0, 0, 0), steps=3, n=6,
          taper=0.9):
    """A flattened tapering spike: a fur clump, a claw, a bone spur. Its width lies across `normal`."""
    base, d = V(base), V(direction).normalized()
    nrm = V(normal).normalized()
    side = d.cross(nrm)
    if side.length < 1e-4:
        side = d.cross(V(1, 0, 0))
    pts, secs = [], []
    for i in range(steps + 1):
        t = i / steps
        pts.append(base + d * length * t + V(curve) * (t * t))
        w = width * (1 - t) ** taper
        secs.append((w, w * flat, w * flat))
    secs[-1] = (0.0, 0.0, 0.0)
    return sweep(part, pts, secs, n=n, side_ref=side, caps=(True, False))


def _frame(direction, up_ref=(0, 0, 1)):
    d = V(direction).normalized()
    u = V(up_ref) - d * V(up_ref).dot(d)
    if u.length < 1e-4:
        u = V(1, 0, 0) - d * d.x
    u.normalize()
    side = u.cross(d)  # for d = -Y, u = +Z this is +X
    return d, side, u


def fur_collar(part, centre, direction, r0, r1, length, tips, arc=None, jag=0.55, up_ref=(0, 0, 1), seed=1,
               spin=0.0, droop=0.0, tip_var=0.25, puff=0.2, curl=0.15):
    """A jagged ring of fur clumps flowing along `direction` from an ellipse r0 (rx, rz) to pointed tips on r1.
    arc=(a, b) in degrees limits it to part of the ring (90 = up, 0 = the +X side for a backwards flow, 270 = down).
    droop pulls the lower tips down; puff bulges the clumps outwards."""
    rng = random.Random(seed)
    d, side, u = _frame(direction, up_ref)
    c = V(centre)
    if arc is None:
        n = tips * 2
        angs = [spin + 360.0 * i / n for i in range(n)]
    else:
        n = tips * 2 + 1
        angs = [arc[0] + (arc[1] - arc[0]) * i / (n - 1) for i in range(n)]

    def at(a, f, along, grow=1.0):
        r = math.radians(a)
        rx, rz = G.lerp(r0[0], r1[0], f) * grow, G.lerp(r0[1], r1[1], f) * grow
        return c + d * along + side * (math.cos(r) * rx) + u * (math.sin(r) * rz)

    rings = [[], [], [], [], []]
    for i, a in enumerate(angs):
        tip = (i % 2 == 1)
        k = 1.0 + (rng.uniform(-tip_var, tip_var) if tip else 0.0)
        drop = V(0, 0, -droop * max(0.0, -math.sin(math.radians(a))) * k) if droop else V()
        rings[0].append(at(a, 0.0, 0.0))
        rings[1].append(at(a, 0.55, length * 0.35, 1 + puff) + drop * 0.3)
        if tip:
            rings[2].append(at(a, 1.0 + curl, length * k) + drop)
            rings[3].append(at(a, 0.72, length * 0.6 * k) + drop * 0.6)
        else:
            rings[2].append(at(a, jag + 0.15, length * jag) + drop * 0.5)
            rings[3].append(at(a, jag, length * jag * 0.8) + drop * 0.4)
        rings[4].append(at(a, -0.25, length * 0.2))
    return part.loft(rings)


def fur_tail(parts_by_seg, path, radii, tips=6, seed=1, tip_part=None, overlap=1.4):
    """A bushy tail of stacked fur collars along `path`. parts_by_seg: a Part per collar (so the base collars can
    sit on Tail and the rest on Tail2). The last collar goes on tip_part if given."""
    rng = random.Random(seed)
    pts = [V(p) for p in path]
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        d = b - a
        part = parts_by_seg[i]
        if tip_part is not None and i == len(pts) - 2:
            part = tip_part
        r = radii[i]
        fur_collar(part, a, d, (r * 0.5, r * 0.5), (r, r), d.length * overlap, tips, jag=0.45, up_ref=(0, 0, 1),
                   seed=seed + i, spin=rng.uniform(0, 60), puff=0.18)


def scale_model(m, s):
    """Scales a model built at unit size (all parts and pivots, about the ground origin)."""
    for p in m.parts:
        for v in p.bm.verts:
            v.co *= s
    m.bones = {b: pv * s for b, pv in m.bones.items()}
    m.hip = m.hip * s


def grow(parts, centre, factor, bones=None, model=None):
    """Scales some parts (and optionally some bone pivots) about `centre`, e.g. to give a beast a bigger head."""
    c = V(centre)
    f = V(factor) if isinstance(factor, (tuple, list)) else V(factor, factor, factor)
    for p in parts:
        for v in p.bm.verts:
            d = v.co - c
            v.co = c + V(d.x * f.x, d.y * f.y, d.z * f.z)
    for b in bones or ():
        d = model.bones[b] - c
        model.bones[b] = c + V(d.x * f.x, d.y * f.y, d.z * f.z)


def paw(m, name, bone, color, at, W=1.0, toes=4, claw_color=None, claw_len=0.09, sock=0.26, size=1.0, n=8):
    """A paw at ground point `at` (toes towards +Y): a short sock bending into a flat foot, toe pads and claws."""
    k = size
    p = m.part(name, color, bone=bone)
    sweep(p, [at + V(0, -0.02, sock), at + V(0, 0.0, 0.17 * k), at + V(0, 0.07 * k, 0.085 * k),
              at + V(0, 0.2 * k, 0.065 * k)],
          [(0.12 * W, 0.12, 0.12), (0.155 * W * k, 0.15 * k, 0.14 * k), (0.18 * W * k, 0.12 * k, 0.085 * k),
           (0.17 * W * k, 0.07 * k, 0.065 * k)], n=n)
    pts = []
    for i in range(toes):
        f = i / (toes - 1) - 0.5 if toes > 1 else 0.0
        tp = at + V(f * 0.24 * W * k, (0.24 - abs(f) * 0.1) * k, 0.07 * k)
        p.ball((0.07 * W * k, 0.085 * k, 0.07 * k), tp, segments=6, rings=3)
        pts.append((tp, f))
    cl = m.part(name + "Claws", claw_color, bone=bone, smooth=True, sharp=40) if claw_color else None
    target = cl or p
    if claw_len > 0:
        for tp, f in pts:
            vs = spike(target, tp + V(f * 0.03, 0.05 * k, 0.0), (f * 0.35, 1, -0.45), claw_len, 0.04 * W * k,
                       flat=0.8, normal=(0, 0, 1), curve=(0, 0, -claw_len * 0.35), n=5, steps=2)
            for v in vs:  # long claws would dig into the ground: let their tips rest on it instead
                v.co.z = max(v.co.z, 0.006)
    return p


# --------------------------------------------------------------------------------------------------------------------
# Working on the surface of a lofted body: scars, runes, armour plates and stripes that hug it.


def surface_fn(table, shrink=1.0):
    """table: [(y, z centre, half width, up, down), ...] sorted by y, as used for a sweep along +Y. Returns
    f(y, angle, out=0) -> (point, normal) on that surface (angle 0 = +X side, 90 = top, 180 = -X, 270 = bottom)."""
    tab = sorted(table)

    def f(y, a, out=0.0):
        y = max(tab[0][0], min(tab[-1][0], y))
        for r0, r1 in zip(tab, tab[1:]):
            if r0[0] <= y <= r1[0]:
                t = (y - r0[0]) / max(r1[0] - r0[0], 1e-6)
                break
        zc, hw, up, dn = (G.lerp(r0[i], r1[i], t) for i in (1, 2, 3, 4))
        r = math.radians(a)
        c, s = math.cos(r), math.sin(r)
        ry = up if s >= 0 else dn
        centre = V(0, y, zc)
        p = centre + V(c * hw, 0, s * ry) * shrink
        n = V(c / max(hw, 1e-3), 0, s / max(ry, 1e-3)).normalized()
        return p + n * out, n

    return f


def stroke(part, surf, ya, width, height, out=0.0, n=6, taper=0.35, lift=0.0):
    """A raised line (scar, rune stroke, stitch) running over a surface through (y, angle) points. Half of it is
    sunk into the surface so only a ridge shows."""
    pts, nrms = [], []
    for y, a in ya:
        p, nr = surf(y, a, out)
        pts.append(p + nr * lift)
        nrms.append(nr)
    rings = []
    for i, (p, nr) in enumerate(zip(pts, nrms)):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = t.cross(nr).normalized()
        up = side.cross(t).normalized()
        f = i / (len(pts) - 1)
        w = width * (1 - (1 - taper) * abs(2 * f - 1) ** 2)
        rings.append([p + side * (math.cos(2 * math.pi * k / n) * w) + up * (math.sin(2 * math.pi * k / n) * height)
                      for k in range(n)])
    return part.loft(rings)


def patch(part, surf, ys, a_range, thick, nv=6, base=-0.05, bulge=0.0, edge=0.6):
    """An armour plate / stripe / mask hugging a surface: rows at each y in `ys`, each spanning a_range(y) ->
    (a0, a1) degrees. thick is how far it stands off the surface (bulge adds more in the middle); edge < 1 thins
    the rim so the plate looks bevelled."""
    rings = []
    for i, y in enumerate(ys):
        a0, a1 = a_range(y)
        outer, inner = [], []
        fi = i / max(len(ys) - 1, 1)
        for j in range(nv + 1):
            fj = j / nv
            a = G.lerp(a0, a1, fj)
            p, nr = surf(y, a)
            mid = math.sin(math.pi * fj) * math.sin(math.pi * fi)
            rim = edge + (1 - edge) * min(1.0, 4 * min(fj, 1 - fj, fi, 1 - fi) + 0.0)
            outer.append(p + nr * (thick * rim + bulge * mid))
            inner.append(p + nr * base)
        rings.append(outer + list(reversed(inner)))
    return part.loft(rings)


def fur_shingles(part, surf, rows_spec, length, width, lift=0.15, flat=0.3, seed=1, flow=(0, -1, 0), n=5):
    """Fur clumps lying on a surface like shingles. rows_spec: [(y, [angle, ...]), ...]; each clump starts just
    under the surface there and runs along `flow` (projected onto the surface), its tip lifting off by `lift`."""
    rng = random.Random(seed)
    for y, angles in rows_spec:
        for a in angles:
            p, nr = surf(y + rng.uniform(-0.04, 0.04), a + rng.uniform(-4, 4))
            f = V(flow) - nr * V(flow).dot(nr)
            if f.length < 1e-4:
                continue
            f.normalize()
            ln = length * rng.uniform(0.8, 1.15)
            w = width * rng.uniform(0.85, 1.12)
            base = p - nr * 0.06 * ln - f * 0.1 * ln
            d = (f + nr * lift * 0.4).normalized()
            side = d.cross(nr).normalized()
            pts = [base + d * ln * t + nr * (ln * lift * 0.6 * t * t) for t in (0.0, 0.35, 0.7, 1.0)]
            prof = (0.7, 1.0, 0.62, 0.0)  # leaf shaped: widest a third of the way along
            secs = [(w * k, w * k * flat, w * k * flat) for k in prof]
            sweep(part, pts, secs, n=n, side_ref=side, caps=(True, False))


def ellipse_range(y0, dy, a0, da, min_da=6.0):
    """An a_range for `patch` with an oval outline: centre (y0, a0), half sizes dy and da (degrees)."""
    def f(y):
        t = max(0.0, 1 - ((y - y0) / dy) ** 2)
        h = max(min_da, da * math.sqrt(t))
        return a0 - h, a0 + h
    return f


def rows(y0, y1, count):
    return [G.lerp(y0, y1, i / (count - 1)) for i in range(count)]


def ellipsoid_surface(centre, radii):
    """A surface function (like surface_fn) over an ellipsoid: f(v, angle) with v from -1 (bottom) to 1 (top) and
    the angle around Z (0 = +X, 90 = +Y)."""
    c = V(centre)
    rx, ry, rz = radii

    def f(v, a, out=0.0):
        v = max(-0.995, min(0.995, v))
        ring = math.sqrt(1 - v * v)
        r = math.radians(a)
        p = c + V(math.cos(r) * rx * ring, math.sin(r) * ry * ring, v * rz)
        n = V(math.cos(r) * ring / rx, math.sin(r) * ring / ry, v / rz).normalized()
        return p + n * out, n

    return f


def link(part, centre, axis, size, thick, roll=0.0, broken=False):
    """One chain link (an oval ring) hanging along `axis`; roll turns it about that axis. broken leaves a gap."""
    m = Matrix.Translation(V(centre)) @ G.aim(V(axis).normalized(), roll)  # local Z runs along the chain
    a, b = size * 0.3, size * 0.5
    steps, sides = 14, 6
    rings = []
    for i in range(steps + 1):
        t = 2 * math.pi * (0.12 + 0.76 * i / steps if broken else i / steps)
        c = V(math.sin(t) * a, 0, math.cos(t) * b)
        n = V(math.sin(t) / a, 0, math.cos(t) / b).normalized()
        rings.append([m @ (c + n * (math.cos(2 * math.pi * k / sides) * thick)
                           + V(0, 1, 0) * (math.sin(2 * math.pi * k / sides) * thick)) for k in range(sides)])
    return part.loft(rings, cap_start=broken, cap_end=broken)


# --------------------------------------------------------------------------------------------------------------------
# Canine (ForestWolf, GiantWolf, DireWolf). Built at ForestWolf size (about 3.2 tall), then scaled.


def canine(name, c, chunk=1.0, mane=1.0, level=0, extras=None):
    """c: colours {fur, light, dark, eye, inner, nose, brow, saddle}. chunk thickens body and legs, mane grows the
    ruff, level 0..2 adds detail (more fur and teeth). extras(m, parts, ctx) adds a variant's own details before the
    head is reshaped; ctx has surface functions for the body and head. Returns (model, parts) at unit scale; the
    caller then calls scale_model."""
    m = G.Model(name, "Enemy", rig="Quadruped", hip=1.55)
    parts = {}
    W = chunk
    m.bone("Body", (0, 0, 1.75))
    m.bone("Head", (0, 1.0, 2.1))
    m.bone("Jaw", (0, 1.68, 2.48))
    m.bone("Tail", (0, -1.5, 1.95))
    m.bone("Tail2", (0, -2.0, 1.76))

    # ---- body -------------------------------------------------------------------------------------------------
    st = [  # (y, z centre, half width, up, down)
        (-1.62, 1.74, 0.16, 0.14, 0.16),
        (-1.50, 1.72, 0.40, 0.36, 0.40),
        (-1.22, 1.72, 0.53, 0.44, 0.50),
        (-0.80, 1.70, 0.50, 0.40, 0.42),
        (-0.34, 1.73, 0.48, 0.40, 0.40),
        (0.16, 1.79, 0.56, 0.46, 0.56),
        (0.60, 1.84, 0.60, 0.50, 0.66),
        (0.98, 1.89, 0.54, 0.48, 0.62),
        (1.22, 1.94, 0.38, 0.36, 0.44),
        (1.32, 1.96, 0.12, 0.12, 0.16),
    ]
    body = m.part("Body", c["fur"], bone="Body", subdiv=1)
    sweep(body, [(0, y, z) for y, z, *_ in st], [(hw * W, u, d) for _, _, hw, u, d in st], n=10, power=0.9)
    parts["Body"] = body
    belly = m.part("Belly", c["light"], bone="Body", subdiv=1)
    bst = st[3:9]
    sweep(belly, [(0, y + (0.06 if y > 0.5 else 0), z - 0.03) for y, z, *_ in bst],
          [(hw * W * 0.84, u * 0.3, d * 1.04 + (0.02 if y > 0.5 else 0)) for y, _, hw, u, d in bst], n=8)
    parts["Belly"] = belly
    saddle = m.part("Saddle", c.get("saddle", G.shade(c["fur"], 0.72)), bone="Body", subdiv=1)
    sst = st[1:8]
    sweep(saddle, [(0, y, z + 0.035) for y, z, *_ in sst],
          [(hw * W * 0.93, u * 1.03, d * 0.2) for y, _, hw, u, d in sst], n=8)
    parts["Saddle"] = saddle

    # ---- neck + head ------------------------------------------------------------------------------------------
    head = m.part("Head", c["fur"], bone="Head", subdiv=1)
    sweep(head, [(0, 0.76, 1.94), (0, 1.08, 2.28), (0, 1.36, 2.56), (0, 1.52, 2.7)],
          [(0.42 * W, 0.44, 0.48), (0.38 * W, 0.4, 0.44), (0.34 * W, 0.35, 0.36), (0.3 * W, 0.3, 0.3)], n=8)
    hp = [(1.28, 2.84), (1.38, 2.84), (1.58, 2.82), (1.80, 2.77), (1.98, 2.70), (2.16, 2.64), (2.34, 2.61),
          (2.47, 2.60), (2.53, 2.60)]
    hs = [(0.18, 0.16, 0.16), (0.40, 0.33, 0.33), (0.50, 0.40, 0.40), (0.46, 0.34, 0.37), (0.33, 0.25, 0.29),
          (0.27, 0.21, 0.22), (0.245, 0.19, 0.17), (0.2, 0.15, 0.13), (0.1, 0.08, 0.07)]
    hs = [(a * (1 + (W - 1) * 0.6), b, cc) for a, b, cc in hs]
    sweep(head, [(0, y, z) for y, z in hp], hs, n=10, power=0.92)
    ear_side = [(math.cos(math.radians(22)), s * math.sin(math.radians(22)), 0) for s in (-1, 1)]
    for (s, _), sr in zip(SIDES, ear_side):
        sweep(head, [(s * 0.26, 1.52, 3.0), (s * 0.33, 1.47, 3.28), (s * 0.4, 1.42, 3.54)],
              [(0.22, 0.1, 0.06), (0.14, 0.07, 0.04), (0.0, 0.0, 0.0)], n=6, side_ref=sr, caps=(True, False))
    parts["Head"] = head

    muzzle = m.part("Muzzle", c["light"], bone="Head", subdiv=1)
    mi = list(range(2, 8))
    sweep(muzzle, [(0, hp[i][0], hp[i][1] - 0.025) for i in mi],
          [(hs[i][0] * 1.035, hs[i][1] * 0.42, hs[i][2] * 1.07) for i in mi], n=10, power=0.92)
    parts["Muzzle"] = muzzle

    inner = m.part("InnerEars", c["inner"], bone="Head")
    for (s, _), sr in zip(SIDES, ear_side):
        sweep(inner, [(s * 0.265, 1.55, 3.05), (s * 0.33, 1.5, 3.28), (s * 0.385, 1.455, 3.45)],
              [(0.14, 0.03, 0.03), (0.09, 0.025, 0.025), (0.0, 0.0, 0.0)], n=6, side_ref=sr, caps=(True, False))

    nose = m.part("Nose", c["nose"], bone="Head")
    nose.ball((0.12, 0.09, 0.085), (0, 2.55, 2.67), segments=8, rings=4)

    eyes = m.part("Eyes", c["eye"], "Neon", bone="Head", glow=c.get("glow"))
    pupils = m.part("Pupils", "Black", bone="Head") if c.get("pupils", True) else None
    brows = m.part("Brows", c.get("brow", G.shade(c["fur"], 0.62)), bone="Head", smooth=True, sharp=50)
    for s, _ in SIDES:
        e = V(s * 0.265 * (1 + (W - 1) * 0.6), 1.93, 2.83)
        ek = c.get("eye_size", 1.0)
        eyes.ball((0.145 * ek, 0.07 * ek, 0.09 * ek), e, r=(0, s * -12, s * 32), segments=8, rings=5)
        if pupils:
            pupils.box((0.035, 0.03, 0.12), e + V(s * 0.02, 0.055, 0), r=(0, 0, s * 32))
        brows.box((0.29, 0.11, 0.08), e + V(s * -0.02, -0.01, 0.115), r=(0, s * 18, s * 32), bevel=0.03,
                  segments=1)

    mc = c.get("mouth", (92, 34, 44))
    mouth = m.part("Mouth", mc, "Neon" if c.get("mouth_glow") else "SmoothPlastic", bone="Head")
    mouth.ball((0.16, 0.42, 0.07), (0, 2.05, 2.44), segments=8, rings=4)

    fangs = m.part("Fangs", "Teeth", bone="Head")
    for s, _ in SIDES:
        fangs.horn((s * 0.13, 2.36, 2.5), (s * 0.05, 0.05, -1), 0.21 + 0.04 * level, 0.045, curve=(0, -0.03, 0),
                   segments=5, steps=3)
        fangs.horn((s * 0.165, 2.18, 2.49), (0, 0, -1), 0.09, 0.027, segments=5, steps=2)
        if level >= 1:
            fangs.horn((s * 0.18, 2.02, 2.5), (0, 0, -1), 0.08, 0.025, segments=5, steps=2)
        if level >= 2:
            for k, y in enumerate((2.27, 2.1, 1.94, 1.86)):
                fangs.horn((s * (0.15 + k * 0.012), y, 2.5), (0, 0, -1), 0.1 - k * 0.012, 0.028, segments=5, steps=2)
    fangs.box((0.16, 0.04, 0.05), (0, 2.47, 2.49), bevel=0.015, segments=1)

    jaw = m.part("Jaw", c["light"], bone="Jaw", subdiv=1)
    sweep(jaw, [(0, 1.62, 2.48), (0, 1.86, 2.42), (0, 2.1, 2.37), (0, 2.3, 2.35), (0, 2.42, 2.36)],
          [(0.27, 0.09, 0.14), (0.23, 0.08, 0.13), (0.18, 0.06, 0.11), (0.15, 0.05, 0.08), (0.08, 0.04, 0.045)],
          n=8)
    parts["Jaw"] = jaw
    lower = m.part("LowerFangs", "Teeth", bone="Jaw")
    for s, _ in SIDES:
        lower.horn((s * 0.105, 2.3, 2.38), (s * 0.05, 0.08, 1), 0.15 + 0.03 * level, 0.038, segments=6, steps=3)
        if level >= 1:
            lower.horn((s * 0.14, 2.1, 2.4), (0, 0, 1), 0.07, 0.022, segments=5, steps=2)
        if level >= 2:
            for k, y in enumerate((2.2, 2.0, 1.9)):
                lower.horn((s * (0.12 + k * 0.015), y, 2.4), (0, 0, 1), 0.09 - k * 0.01, 0.026, segments=5, steps=2)
    if c.get("tongue", True):
        tongue = m.part("Tongue", "Tongue", bone="Jaw")
        tongue.ball((0.12, 0.3, 0.04), (0, 2.02, 2.43), segments=8, rings=4)

    # ---- fur --------------------------------------------------------------------------------------------------
    cheek = m.part("CheekFur", c["light"], bone="Head", smooth=True)
    fur_collar(cheek, (0, 1.62, 2.66), (0, -1, -0.3), (0.4 * W, 0.3), (0.66 * W * mane ** 0.3, 0.52),
               0.45 * mane ** 0.4, 5 + level, arc=(160, 380), seed=3)
    parts["CheekFur"] = cheek
    if c.get("head_tuft", True):
        headfur = m.part("HeadFur", c["fur"], bone="Head", smooth=True)
        fur_collar(headfur, (0, 1.4, 2.92), (0, -1, 0.3), (0.2, 0.18), (0.3, 0.3), 0.32, 2, arc=(35, 145), seed=4)

    ruff = m.part("Ruff", c["fur"], bone="Body", smooth=True)
    collars = [((0, 1.12, 2.26), (0.42, 0.44), (0.7, 0.62), 0.6, 9),
               ((0, 0.86, 2.1), (0.52, 0.52), (0.8, 0.7), 0.56, 10)]
    if level >= 1:
        collars.append(((0, 0.6, 1.98), (0.58, 0.56), (0.86, 0.84), 0.48, 11))
    for i, (cc, r0, r1, ln, tips) in enumerate(collars):
        fur_collar(ruff, cc, (0, -1, -0.12), (r0[0] * W, r0[1]), (r1[0] * W * mane ** 0.5, r1[1] * mane ** 0.5),
                   ln * mane ** 0.6, tips + level, arc=(-40, 220), seed=10 + i, droop=0.2)
    parts["Ruff"] = ruff
    chest = m.part("ChestFur", c["light"], bone="Body", smooth=True)
    fur_collar(chest, (0, 0.95, 1.85), (0, -0.3, -1), (0.38 * W, 0.3), (0.52 * W, 0.42), 0.45 * mane ** 0.5,
               5 + level, arc=(10, 170), up_ref=(0, 1, 0), seed=31)
    parts["ChestFur"] = chest

    # ---- legs -------------------------------------------------------------------------------------------------
    L = c.get("leg", 1.0)  # extra leg thickness for the heavier wolves

    def secs(lst):
        return [(a * W * L, b * W * L, cc * W * L) for a, b, cc in lst]

    for s, side in SIDES:
        x = s * W
        # front: shoulder -> elbow (upper), elbow -> wrist -> paw (lower); the two overlap well past the joint
        m.bone(f"Front{side}Leg", (x * 0.34, 0.72, 1.55))
        m.bone(f"Front{side}Lower", (x * 0.39, 0.63, 0.9))
        up = m.part(f"Front{side}Leg", c["fur"], bone=f"Front{side}Leg", subdiv=1)
        sweep(up, [(x * 0.31, 0.8, 1.98), (x * 0.36, 0.74, 1.55), (x * 0.39, 0.66, 1.1), (x * 0.39, 0.63, 0.74)],
              secs([(0.32, 0.38, 0.36), (0.28, 0.33, 0.32), (0.21, 0.22, 0.24), (0.18, 0.18, 0.2)]), n=8)
        lo = m.part(f"Front{side}Lower", c["fur"], bone=f"Front{side}Lower", subdiv=1)
        sweep(lo, [(x * 0.39, 0.62, 1.08), (x * 0.39, 0.64, 0.86), (x * 0.39, 0.67, 0.56), (x * 0.39, 0.7, 0.28)],
              secs([(0.19, 0.19, 0.21), (0.18, 0.18, 0.2), (0.15, 0.15, 0.16), (0.135, 0.135, 0.135)]), n=8)
        paw(m, f"Front{side}Paw", f"Front{side}Lower", c["dark"], V(x * 0.39, 0.71, 0.0), W, size=1.12 * L,
            claw_color=c.get("claw"), claw_len=0.09 * c.get("claw_len", 1.0))

        # back: hip -> stifle (thigh), stifle -> hock -> paw (lower): the classic dog-leg
        m.bone(f"Back{side}Leg", (x * 0.36, -1.12, 1.55))
        m.bone(f"Back{side}Lower", (x * 0.42, -0.76, 0.88))
        th = m.part(f"Back{side}Leg", c["fur"], bone=f"Back{side}Leg", subdiv=1)
        sweep(th, [(x * 0.3, -1.2, 1.98), (x * 0.38, -1.1, 1.5), (x * 0.42, -0.86, 1.06), (x * 0.42, -0.72, 0.8)],
              secs([(0.33, 0.44, 0.48), (0.31, 0.42, 0.46), (0.22, 0.24, 0.27), (0.19, 0.19, 0.21)]), n=8)
        lo = m.part(f"Back{side}Lower", c["fur"], bone=f"Back{side}Lower", subdiv=1)
        sweep(lo, [(x * 0.42, -0.7, 1.04), (x * 0.42, -0.96, 0.66), (x * 0.42, -1.24, 0.42), (x * 0.42, -1.18, 0.24)],
              secs([(0.18, 0.19, 0.21), (0.15, 0.15, 0.17), (0.125, 0.12, 0.15), (0.13, 0.13, 0.13)]), n=8)
        paw(m, f"Back{side}Paw", f"Back{side}Lower", c["dark"], V(x * 0.42, -1.16, 0.0), W, size=1.06 * L,
            claw_color=c.get("claw"), claw_len=0.09 * c.get("claw_len", 1.0))

    # ---- tail -------------------------------------------------------------------------------------------------
    tail = m.part("Tail", c["fur"], bone="Tail", smooth=True)
    tail2 = m.part("Tail2", c["fur"], bone="Tail2", smooth=True)
    tip = m.part("TailTip", c.get("tip", c["light"]), "Neon" if c.get("tip_glow") else "SmoothPlastic", bone="Tail2",
                 smooth=True)
    path = [(0, -1.4, 1.98), (0, -1.7, 1.92), (0, -2.0, 1.76), (0, -2.26, 1.54), (0, -2.46, 1.28), (0, -2.6, 1.02)]
    radii = [0.18, 0.23, 0.27, 0.26, 0.21]
    sweep(tail, path[:3], [(0.12, 0.12, 0.12), (0.14, 0.14, 0.14), (0.15, 0.15, 0.15)], n=8)
    fur_tail([tail, tail2, tail2, tail2, tail2], path, [r * mane ** 0.3 for r in radii], tips=6, seed=40,
             tip_part=tip)
    parts.update(Tail=tail, Tail2=tail2, TailTip=tip)

    parts.update({p.name: p for p in m.parts})
    if extras:
        ctx = {
            "W": W, "st": st, "tail_path": path,
            "body": surface_fn([(y, z, hw * W, u, d) for y, z, hw, u, d in st]),
            "head": surface_fn([(y, z, a, b, cc) for (y, z), (a, b, cc) in zip(hp, hs)]),
        }
        extras(m, parts, ctx)

    # a shorter, blunter muzzle and a slightly oversized head read better at game distance
    hj = [p for p in m.parts if p.bone in ("Head", "Jaw")]
    for p in hj:
        for v in p.bm.verts:
            if v.co.y > 1.96:
                v.co.y = 1.96 + (v.co.y - 1.96) * 0.86
    grow(hj, (0, 1.3, 2.5), 1.12, bones=["Jaw"], model=m)
    return m, parts


# --------------------------------------------------------------------------------------------------------------------
# Models


def forest_wolf():
    """Level 6 pack fodder: grey fur, light belly and muzzle, yellow eyes."""
    c = {"fur": (124, 128, 138), "light": (214, 210, 200), "dark": (58, 56, 66), "eye": (255, 204, 60),
         "inner": (150, 112, 118), "nose": (40, 38, 46)}
    m, _ = canine("ForestWolf", c, chunk=1.0, mane=1.0, level=0)
    return m


def giant_wolf():
    """Level 15 rare elite: charcoal-blue, bigger mane, bone spikes down the spine, scars, glowing eyes."""
    c = {"fur": (76, 86, 110), "light": (150, 162, 186), "dark": (30, 32, 42), "eye": (130, 236, 255),
         "inner": (92, 72, 96), "nose": (22, 22, 28), "saddle": (52, 60, 80), "brow": (34, 38, 52),
         "pupils": False, "glow": {"range": 8, "brightness": 1.5}, "claw": "Bone", "claw_len": 1.4,
         "eye_size": 1.2, "leg": 1.08}
    scar = (200, 176, 186)

    def extras(m, parts, ctx):
        body, head = ctx["body"], ctx["head"]
        spikes = m.part("SpineSpikes", "Bone", bone="Body", smooth=True, sharp=45)
        for i, y in enumerate((0.12, -0.2, -0.52, -0.84, -1.14)):
            p, nr = body(y, 90)
            ln = 0.56 - i * 0.06
            spikes.horn(p - nr * 0.08, (0, -0.5, 1), ln, 0.11 - i * 0.008, curve=(0, -ln * 0.4, 0), segments=7,
                        steps=4)
            for s in (-1, 1):  # smaller spurs either side of the big ones
                p2, nr2 = body(y - 0.12, 90 - s * 28)
                spikes.horn(p2 - nr2 * 0.05, nr2 * 0.6 + V(0, -0.6, 0.4), ln * 0.45, 0.06, curve=(0, -0.08, 0),
                            segments=6, steps=3)
        scars = m.part("FlankScars", scar, bone="Body")
        for k in range(3):  # three claw marks across the right flank
            stroke(scars, body, [(0.16 - k * 0.14, 50), (0.02 - k * 0.14, 25), (-0.12 - k * 0.14, 0),
                                 (-0.2 - k * 0.14, -16)], 0.04, 0.035)
        hs = m.part("FaceScars", scar, bone="Head")
        for k in range(3):  # and across the left brow
            stroke(hs, head, [(1.56 + k * 0.08, 112), (1.66 + k * 0.08, 140), (1.76 + k * 0.08, 168)], 0.03, 0.028)
        marks = m.part("Markings", (164, 182, 210), bone="Head")
        stroke(marks, head, [(1.86, 90), (1.7, 90), (1.52, 90), (1.4, 90)], 0.05, 0.03, taper=0.2)
        for s in (-1, 1):
            a = 90 - s * 90
            stroke(marks, head, [(2.0, a + s * 25), (1.9, a + s * 12), (1.8, a)], 0.035, 0.03)

    m, _ = canine("GiantWolf", c, chunk=1.15, mane=1.25, level=1, extras=extras)
    scale_model(m, 1.85)
    return m


def dire_wolf():
    """Level 23 Epic mini-boss: black fur with purple runes, bone armour, huge mane, spiked collar with a broken
    chain, scars and a smoking tail."""
    rune = (186, 100, 255)
    plate_c = (206, 194, 166)
    c = {"fur": (40, 36, 48), "light": (82, 74, 96), "dark": (20, 18, 26), "eye": (206, 130, 255),
         "inner": (70, 40, 80), "nose": (14, 12, 18), "saddle": (28, 24, 34), "brow": plate_c,
         "pupils": False, "glow": {"range": 10, "brightness": 2}, "mouth": (150, 70, 230), "mouth_glow": True,
         "tongue": False, "head_tuft": False, "tip": rune, "tip_glow": True, "claw_len": 1.6, "eye_size": 1.35,
         "leg": 1.15}
    scar = (150, 128, 150)
    W = 1.22

    def extras(m, parts, ctx):
        body, head = ctx["body"], ctx["head"]
        # bone skull plate with swept-back horns, glowing runes carved into it
        skull = m.part("SkullPlate", plate_c, bone="Head", smooth=True, sharp=38)

        def mask(y):  # wide over the brow, narrowing to a point on the muzzle
            t = (y - 1.42) / 0.86
            h = G.lerp(46, 12, t ** 0.8) * min(1.0, 0.45 + t * 4)
            return 90 - h, 90 + h
        patch(skull, head, rows(1.42, 2.28, 10), mask, 0.035, nv=8, base=-0.1, bulge=0.025, edge=0.5)
        stroke(skull, head, [(2.22, 90), (1.9, 90), (1.6, 90), (1.44, 90)], 0.05, 0.06, out=0.02, taper=0.3)
        for s in (-1, 1):
            p, nr = head(1.52, 90 - s * 38)
            skull.horn(p - nr * 0.06, (s * 0.35, -1, 0.5), 0.68, 0.1, curve=(s * 0.08, -0.05, 0.24), segments=7,
                       steps=5)
            p, nr = head(1.66, 90 - s * 58)
            skull.horn(p - nr * 0.04, (s * 0.8, -1, 0.15), 0.32, 0.055, curve=(0, 0, 0.08), segments=6, steps=3)
        hr = m.part("HeadRunes", rune, "Neon", bone="Head")
        for s in (-1, 1):
            stroke(hr, head, [(2.12, 90 - s * 8), (1.98, 90 - s * 16), (1.84, 90 - s * 22)], 0.024, 0.024, out=0.03)
            stroke(hr, head, [(1.76, 90 - s * 10), (1.66, 90 - s * 28), (1.58, 90 - s * 34)], 0.022, 0.022,
                   out=0.03)

        # spiked iron collar around the neck, with a broken chain hanging from its ring
        iron = m.part("Collar", "DarkSteel", "Metal", bone="Head", smooth=True, sharp=40)
        cc, tilt = V(0, 1.3, 2.5), -44
        iron.torus(0.47, 0.08, cc, r=(tilt, 0, 0), segments=20, sides=8)
        iron.torus(0.47, 0.05, cc + V(0, 0.07, -0.07), r=(tilt, 0, 0), segments=20, sides=6)
        rm = G.rot(tilt, 0, 0)
        for k in range(9):
            a = math.radians(160 + 220 * k / 8)
            out = (rm @ V(math.cos(a), math.sin(a), 0).to_4d()).to_3d()
            iron.horn(cc + out * 0.5, out, 0.22, 0.06, segments=6, steps=2)
        ring_at = cc + (rm @ V(0, 0.53, 0).to_4d()).to_3d()
        link(iron, ring_at + V(0, 0.02, -0.06), (0, 0, -1), 0.2, 0.03)
        for k in range(3):
            link(iron, ring_at + V(0, 0.03, -0.2 - k * 0.15), (0, 0, -1), 0.2, 0.028, roll=90 * ((k + 1) % 2),
                 broken=(k == 2))

        # bone pauldrons on the front legs, with runes
        for s, side in SIDES:
            pc = V(s * 0.4 * W, 0.72, 1.6)
            surf = ellipsoid_surface(pc, (0.34 * W, 0.44, 0.62))
            a0 = 0 if s > 0 else 180
            pl = m.part(f"Front{side}Plate", plate_c, bone=f"Front{side}Leg", smooth=True, sharp=30)
            # three overlapping lames, each lower one tucked under the one above
            patch(pl, surf, rows(-0.62, -0.06, 5), lambda v, a0=a0: (a0 - 62, a0 + 62), 0.05, nv=8, bulge=0.015,
                  base=-0.04)
            patch(pl, surf, rows(-0.2, 0.42, 5), lambda v, a0=a0: (a0 - 70, a0 + 70), 0.1, nv=8, bulge=0.015,
                  base=-0.04)
            patch(pl, surf, rows(0.3, 0.97, 6), ellipse_range(0.62, 0.36, a0, 74, 30), 0.16, nv=8, bulge=0.02,
                  base=-0.02)
            for k in (-1, 0, 1):
                p, nr = surf(0.78, a0 + k * 30)
                pl.horn(p + nr * 0.16, nr + V(0, -0.25, 1.0), 0.34 - abs(k) * 0.1, 0.07, curve=(0, -0.08, 0.04),
                        segments=6, steps=3)
            rn = m.part(f"Front{side}Runes", rune, "Neon", bone=f"Front{side}Leg")
            stroke(rn, surf, [(0.3, a0), (0.12, a0), (-0.1, a0)], 0.03, 0.03, out=0.15, taper=0.6)
            for k in (-1, 1):
                stroke(rn, surf, [(0.22, a0 + k * 8), (0.1, a0 + k * 26), (-0.04, a0 + k * 34)], 0.024, 0.024,
                       out=0.14)
                stroke(rn, surf, [(-0.3, a0 + k * 12), (-0.4, a0 + k * 30)], 0.022, 0.022, out=0.08)

        # glowing sigils on both haunches
        br = m.part("BodyRunes", rune, "Neon", bone="Body")
        for a0 in (12, 168):
            k = 1 if a0 < 90 else -1
            stroke(br, body, [(-0.55, a0 + 30 * k), (-0.7, a0 + 5 * k), (-0.85, a0 - 22 * k)], 0.035, 0.03)
            stroke(br, body, [(-0.88, a0 + 26 * k), (-0.74, a0 + 4 * k), (-0.6, a0 - 18 * k)], 0.03, 0.028)
            stroke(br, body, [(-0.45, a0 - 30 * k), (-0.72, a0 - 34 * k), (-1.0, a0 - 28 * k)], 0.03, 0.028)

        # scars: across the right flank and the left side of the face
        bs = m.part("FlankScars", scar, bone="Body")
        for k in range(3):
            stroke(bs, body, [(-0.1 - k * 0.15, 200), (-0.25 - k * 0.15, 178), (-0.42 - k * 0.15, 156)], 0.045, 0.04)
        stroke(bs, body, [(0.1, -30), (-0.2, -10), (-0.5, 8)], 0.04, 0.035)
        fs = m.part("FaceScars", scar, bone="Head")
        stroke(fs, head, [(1.66, 205), (1.86, 185), (2.06, 165), (2.26, 150)], 0.032, 0.03)
        stroke(fs, head, [(2.0, 25), (2.18, 5), (2.3, -12)], 0.028, 0.026)

        # the tail smoulders: translucent smoke puffs drifting off the glowing tip
        smoke = m.part("TailSmoke", (92, 66, 124), bone="Tail2", transparency=0.45, smooth=True)
        rng = random.Random(9)
        path = [V(p) for p in ctx["tail_path"]]
        d = (path[-1] - path[-2]).normalized()
        for k in range(9):
            t = k / 8
            base = path[3] + (path[-1] - path[3]) * min(1.0, t * 1.6) + d * max(0.0, t * 1.6 - 1.0) * 0.7
            p = base + V(rng.uniform(-0.12, 0.12), rng.uniform(-0.1, 0.1), rng.uniform(0.0, 0.2) + t * 0.25)
            smoke.ball((0.3 - t * 0.17) * rng.uniform(0.85, 1.15), p, segments=8, rings=6)

    m, _ = canine("DireWolf", c, chunk=W, mane=1.7, level=2, extras=extras)
    scale_model(m, 2.6)
    return m


def table_at(table, y):
    """Interpolates a [(y, z, hw, up, down), ...] table at y -> (z, hw, up, down)."""
    tab = sorted(table)
    y = max(tab[0][0], min(tab[-1][0], y))
    for r0, r1 in zip(tab, tab[1:]):
        if r0[0] <= y <= r1[0]:
            t = (y - r0[0]) / max(r1[0] - r0[0], 1e-6)
            return tuple(G.lerp(r0[i], r1[i], t) for i in (1, 2, 3, 4))
    return tab[-1][1:]


# --------------------------------------------------------------------------------------------------------------------
# Bear


def bear():
    """Level 9 bruiser: a heavy brown bear with a shoulder hump, darker legs, big bone claws, scars and two old
    arrows still stuck in its back."""
    fur, shag, legc, pawc, muz = (128, 86, 54), (96, 62, 38), (86, 56, 36), (60, 40, 28), (184, 144, 102)
    scar = (214, 156, 146)
    m = G.Model("Bear", "Enemy", rig="Quadruped", hip=3.2)
    m.bone("Body", (0, 0, 3.6))
    m.bone("Head", (0, 1.9, 3.95))
    m.bone("Jaw", (0, 3.0, 3.48))
    m.bone("Tail", (0, -2.85, 3.75))

    # ---- body: deep chest, big shoulder hump, heavy rump ---------------------------------------------------
    st = [
        (-3.0, 3.5, 0.4, 0.38, 0.4),
        (-2.8, 3.5, 1.05, 0.95, 0.95),
        (-2.2, 3.48, 1.3, 1.15, 1.18),
        (-1.4, 3.46, 1.35, 1.12, 1.25),
        (-0.5, 3.56, 1.42, 1.22, 1.32),
        (0.4, 3.76, 1.46, 1.42, 1.36),
        (1.1, 3.86, 1.42, 1.58, 1.4),
        (1.7, 3.82, 1.25, 1.4, 1.36),
        (2.15, 3.78, 0.85, 0.98, 1.05),
        (2.36, 3.74, 0.32, 0.4, 0.45),
    ]
    body = m.part("Body", fur, bone="Body", subdiv=1)
    sweep(body, [(0, y, z) for y, z, *_ in st], [(hw, u, d) for _, _, hw, u, d in st], n=12, power=0.88)
    bsurf = surface_fn(st)
    shaggy = m.part("ShaggyFur", shag, bone="Body", smooth=True)
    # overlapping clumps over the hump and shoulders, longer on top, flowing back and down
    hump = []
    for i, y in enumerate(rows(2.05, -0.35, 7)):
        span = 66 - abs(y - 1.0) * 14
        cnt = 6 if i % 2 == 0 else 5
        hump.append((y, [90 + span * (k / (cnt - 1) * 2 - 1) for k in range(cnt)]))
    fur_shingles(shaggy, bsurf, hump, 0.8, 0.42, lift=0.14, flat=0.28, seed=51, flow=(0, -1, -0.3), n=4)
    # ragged fringes: under the chest and belly, and over the tops of the legs to hide the joins
    fringe = [(y, [218 + 26 * k for k in range(5)]) for y in rows(1.5, -0.5, 3)]
    for y in (1.1, 1.45, 1.8, -1.55, -1.9, -2.25):
        fringe.append((y, [196, 212, -16, -32]))
    fur_shingles(shaggy, bsurf, fringe, 0.72, 0.4, lift=0.08, flat=0.28, seed=54, flow=(0, -0.35, -1), n=4)

    # ---- head ----------------------------------------------------------------------------------------------
    head = m.part("Head", fur, bone="Head", subdiv=1)
    sweep(head, [(0, 1.5, 4.0), (0, 2.1, 3.98), (0, 2.6, 3.96)],
          [(0.98, 1.05, 1.1), (0.88, 0.92, 0.98), (0.78, 0.8, 0.85)], n=10)
    ht = [(2.42, 4.02, 0.3, 0.3, 0.3), (2.58, 4.02, 0.74, 0.72, 0.66), (2.92, 4.0, 0.88, 0.78, 0.74),
          (3.28, 3.92, 0.78, 0.64, 0.66), (3.52, 3.82, 0.54, 0.46, 0.42), (3.82, 3.76, 0.44, 0.38, 0.28),
          (4.06, 3.74, 0.38, 0.32, 0.22), (4.18, 3.74, 0.21, 0.18, 0.13)]
    sweep(head, [(0, y, z) for y, z, *_ in ht], [(a, b, cc) for _, _, a, b, cc in ht], n=12, power=0.9)
    for s in (-1, 1):  # small round ears
        head.ball((0.27, 0.13, 0.26), (s * 0.6, 2.72, 4.66), r=(0, s * -20, s * -10), segments=8, rings=6)
    hsurf = surface_fn(ht)
    inner = m.part("InnerEars", pawc, bone="Head")
    for s in (-1, 1):
        inner.ball((0.17, 0.06, 0.16), (s * 0.61, 2.8, 4.64), r=(0, s * -20, s * -10), segments=8, rings=5)
    muzzle = m.part("Muzzle", muz, bone="Head", subdiv=1)
    my = [3.42, 3.6, 3.84, 4.06, 4.2]
    msecs = []
    for i, y in enumerate(my):
        z, hw, up, dn = table_at(ht, y)
        k = 0.88 if i == 0 else 1.05
        msecs.append(((0, y + (0.03 if i == len(my) - 1 else 0), z), (hw * k, up * k, dn * k)))
    sweep(muzzle, [p for p, _ in msecs], [sc for _, sc in msecs], n=12, power=0.9)
    nose = m.part("Nose", (30, 24, 24), bone="Head", subdiv=1)
    nose.ball((0.22, 0.14, 0.14), (0, 4.2, 3.86), segments=8, rings=5)
    eyes = m.part("Eyes", (26, 20, 20), bone="Head")
    shine = m.part("EyeShine", "Eye", bone="Head")
    brows = m.part("Brows", (70, 44, 28), bone="Head", smooth=True, sharp=50)
    for s in (-1, 1):
        e = V(s * 0.44, 3.38, 4.14)
        eyes.ball((0.1, 0.07, 0.09), e, r=(0, 0, s * 35), segments=8, rings=6)
        shine.ball(0.028, e + V(s * 0.03, 0.07, 0.04), segments=6, rings=4)
        brows.box((0.3, 0.12, 0.1), e + V(s * -0.02, -0.02, 0.12), r=(0, s * 16, s * 35), bevel=0.035, segments=1)
    mouth = m.part("Mouth", (96, 36, 44), bone="Head")
    mouth.ball((0.32, 0.55, 0.1), (0, 3.62, 3.46), segments=8, rings=4)
    fangs = m.part("Fangs", "Teeth", bone="Head")
    for s in (-1, 1):
        fangs.horn((s * 0.25, 3.98, 3.54), (s * 0.08, 0.05, -1), 0.24, 0.06, curve=(0, -0.03, 0), segments=6,
                   steps=3)
        fangs.horn((s * 0.3, 3.75, 3.52), (0, 0, -1), 0.1, 0.035, segments=5, steps=2)
    jaw = m.part("Jaw", muz, bone="Jaw", subdiv=1)
    sweep(jaw, [(0, 3.0, 3.5), (0, 3.45, 3.4), (0, 3.85, 3.36), (0, 4.06, 3.38)],
          [(0.6, 0.2, 0.3), (0.47, 0.15, 0.26), (0.36, 0.12, 0.2), (0.22, 0.08, 0.11)], n=10)
    lower = m.part("LowerFangs", "Teeth", bone="Jaw")
    for s in (-1, 1):
        lower.horn((s * 0.2, 3.94, 3.44), (s * 0.06, 0.06, 1), 0.2, 0.05, segments=6, steps=3)
    tongue = m.part("Tongue", "Tongue", bone="Jaw")
    tongue.ball((0.24, 0.42, 0.06), (0, 3.6, 3.47), segments=8, rings=4)
    cheeks = m.part("CheekFur", fur, bone="Head", smooth=True)
    jowls = [(y, [160 + 26 * k for k in range(5)] + [20 - 26 * k for k in range(5)]) for y in rows(2.66, 3.0, 2)]
    fur_shingles(cheeks, hsurf, jowls, 0.5, 0.3, lift=0.22, seed=57, flow=(0, -1, -0.6), n=4)
    fur_shingles(cheeks, hsurf, [(2.72, [72, 90, 108])], 0.42, 0.26, lift=0.3, seed=58, flow=(0, -1, 0.3), n=4)

    # ---- legs: thick columns tucked under the body, dark fur, flat paws with long bone claws ----------------
    for s, side in SIDES:
        m.bone(f"Front{side}Leg", (s * 0.86, 1.45, 3.2))
        m.bone(f"Front{side}Lower", (s * 0.94, 1.38, 1.85))
        up = m.part(f"Front{side}Leg", legc, bone=f"Front{side}Leg", subdiv=1)
        sweep(up, [(s * 0.78, 1.55, 4.1), (s * 0.86, 1.48, 3.2), (s * 0.92, 1.4, 2.3), (s * 0.94, 1.36, 1.55)],
              [(0.58, 0.7, 0.68), (0.57, 0.64, 0.62), (0.5, 0.53, 0.56), (0.47, 0.48, 0.5)], n=10)
        lo = m.part(f"Front{side}Lower", legc, bone=f"Front{side}Lower", subdiv=1)
        sweep(lo, [(s * 0.94, 1.38, 2.05), (s * 0.94, 1.42, 1.5), (s * 0.94, 1.5, 0.85), (s * 0.94, 1.56, 0.5)],
              [(0.43, 0.44, 0.46), (0.45, 0.46, 0.48), (0.42, 0.43, 0.43), (0.41, 0.42, 0.41)], n=10)
        paw(m, f"Front{side}Paw", f"Front{side}Lower", pawc, V(s * 0.94, 1.58, 0), toes=5, claw_color="Bone",
            claw_len=0.46, sock=0.7, size=2.45)

        m.bone(f"Back{side}Leg", (s * 0.86, -1.95, 3.2))
        m.bone(f"Back{side}Lower", (s * 0.96, -1.6, 1.8))
        th = m.part(f"Back{side}Leg", legc, bone=f"Back{side}Leg", subdiv=1)
        sweep(th, [(s * 0.72, -2.05, 4.1), (s * 0.86, -1.95, 3.1), (s * 0.94, -1.72, 2.2), (s * 0.96, -1.58, 1.5)],
              [(0.68, 0.9, 0.95), (0.66, 0.85, 0.9), (0.55, 0.6, 0.64), (0.48, 0.48, 0.5)], n=10)
        lo = m.part(f"Back{side}Lower", legc, bone=f"Back{side}Lower", subdiv=1)
        sweep(lo, [(s * 0.96, -1.6, 2.0), (s * 0.96, -1.72, 1.3), (s * 0.96, -1.86, 0.78), (s * 0.96, -1.82, 0.5)],
              [(0.44, 0.45, 0.47), (0.44, 0.45, 0.48), (0.41, 0.42, 0.44), (0.4, 0.42, 0.4)], n=10)
        paw(m, f"Back{side}Paw", f"Back{side}Lower", pawc, V(s * 0.96, -1.76, 0), toes=5, claw_color="Bone",
            claw_len=0.32, sock=0.7, size=2.35)

    # ---- stubby tail -----------------------------------------------------------------------------------------
    tail = m.part("Tail", shag, bone="Tail", smooth=True)
    tail.ball((0.28, 0.3, 0.28), (0, -2.98, 3.78), segments=8, rings=6)
    fur_collar(tail, (0, -2.92, 3.8), (0, -1, -0.35), (0.22, 0.22), (0.36, 0.36), 0.42, 5, seed=59)

    # ---- battle damage: claw-mark scars and two old arrows ---------------------------------------------------
    bs = m.part("BodyScars", scar, bone="Body")
    stroke(bs, bsurf, [(0.9, 22), (0.45, 8), (0.0, -4), (-0.45, -12), (-0.8, -16)], 0.08, 0.04)
    for k in range(3):
        stroke(bs, bsurf, [(-0.7 - k * 0.32, 150), (-0.95 - k * 0.32, 176), (-1.2 - k * 0.32, 200)], 0.07, 0.04)
    fs = m.part("FaceScars", scar, bone="Head")
    for k in range(3):
        stroke(fs, hsurf, [(2.86 + k * 0.17, 128), (3.0 + k * 0.17, 160), (3.12 + k * 0.17, 192)], 0.05, 0.035)
    shafts = m.part("Arrows", "LightWood", "Wood", bone="Body", smooth=True, sharp=40)
    fletch = m.part("Fletching", (196, 58, 52), "Fabric", bone="Body", smooth=False)
    for y, a, d, ln, broken in ((-0.9, 70, V(0.4, -0.45, 0.8), 1.5, False), (0.2, 118, V(-0.5, -0.2, 0.85), 0.55,
                                                                                    True)):
        p, nr = bsurf(y, a)
        d = d.normalized()
        b0, b1 = p - d * 0.35, p + d * ln
        shafts.cylinder(0.045, 0.045, b0, b1, segments=6)
        if broken:
            shafts.horn(b1, d + V(0.4, 0, 0), 0.14, 0.045, segments=6, steps=2)
            shafts.horn(b1, d + V(-0.3, 0.3, 0), 0.1, 0.035, segments=6, steps=2)
        else:
            for k in range(3):
                ang = k * 120
                rmat = Matrix.Rotation(math.radians(ang), 3, d)
                side = (rmat @ d.cross(V(0, 0, 1)).normalized())
                q0 = b1 - d * 0.42
                vs = fletch.plate([(0, 0), (0.13, 0.06), (0.13, 0.3), (0, 0.4)], 0.014)
                # orient the vane: local X -> side, local Z -> along the shaft
                mtx = Matrix((side, side.cross(d), d)).transposed().to_4x4()
                fletch.transform(vs, Matrix.Translation(q0) @ mtx)
    grow([p for p in m.parts if p.bone in ("Head", "Jaw")], (0, 2.3, 3.95), 1.1, bones=["Jaw"], model=m)
    return m


# --------------------------------------------------------------------------------------------------------------------
# Lion-bodied beasts (Sphinx, Gryphon): shared body, legs, tail and folded feathered wings.

LION_BODY = [  # (y, z centre, half width, up, down)
    (-3.58, 3.05, 0.3, 0.3, 0.3),
    (-3.41, 3.05, 0.82, 0.8, 0.82),
    (-2.8, 3.1, 1.02, 0.95, 0.98),
    (-1.87, 3.08, 0.9, 0.8, 0.76),
    (-0.88, 3.15, 0.96, 0.88, 0.88),
    (0.22, 3.3, 1.08, 1.0, 1.04),
    (1.15, 3.45, 1.12, 1.05, 1.15),
    (1.87, 3.55, 0.9, 0.9, 1.0),
    (2.25, 3.6, 0.35, 0.4, 0.45),
]


def lion_body(m, fur, light):
    body = m.part("Body", fur, bone="Body", subdiv=1)
    sweep(body, [(0, y, z) for y, z, *_ in LION_BODY], [(hw, u, d) for _, _, hw, u, d in LION_BODY], n=12,
          power=0.9)
    belly = m.part("Belly", light, bone="Body", subdiv=1)
    bst = LION_BODY[2:8]
    sweep(belly, [(0, y, z - 0.04) for y, z, *_ in bst], [(hw * 0.84, u * 0.3, d * 1.04) for _, _, hw, u, d in bst],
          n=10)
    return body, surface_fn(LION_BODY)


def lion_leg(m, s, side, front, fur, pawc, claws=None, k=1.22):
    """One lion leg: front legs straight and heavy, back legs with the hock. Paws with short claws. k thickens
    the leg. Built for a body at z 3.3; lower_lion() later squashes the legs to the final height."""
    def sc(lst):
        return [(a * k, b * k, c * k) for a, b, c in lst]

    if front:
        x, y = 0.6, 1.38
        m.bone(f"Front{side}Leg", (s * x, y, 3.0))
        m.bone(f"Front{side}Lower", (s * (x + 0.05), y - 0.2, 1.75))
        up = m.part(f"Front{side}Leg", fur, bone=f"Front{side}Leg", subdiv=1)
        sweep(up, [(s * (x - 0.04), y + 0.1, 3.9), (s * x, y, 3.0), (s * (x + 0.04), y - 0.15, 2.1),
                   (s * (x + 0.05), y - 0.21, 1.45)],
              sc([(0.44, 0.54, 0.52), (0.42, 0.5, 0.5), (0.35, 0.37, 0.42), (0.31, 0.31, 0.34)]), n=10)
        lo = m.part(f"Front{side}Lower", fur, bone=f"Front{side}Lower", subdiv=1)
        sweep(lo, [(s * (x + 0.05), y - 0.2, 1.95), (s * (x + 0.05), y - 0.17, 1.3), (s * (x + 0.05), y - 0.1, 0.7),
                   (s * (x + 0.05), y - 0.05, 0.45)],
              sc([(0.3, 0.3, 0.33), (0.29, 0.3, 0.31), (0.26, 0.27, 0.27), (0.26, 0.27, 0.26)]), n=8)
        return paw(m, f"Front{side}Paw", f"Front{side}Lower", pawc, V(s * (x + 0.05), y - 0.02, 0), toes=4,
                   claw_color=claws, claw_len=0.14 * k, sock=0.55, size=1.75 * k)
    x, y = 0.62, -2.7
    m.bone(f"Back{side}Leg", (s * x, y, 3.0))
    m.bone(f"Back{side}Lower", (s * (x + 0.08), y + 0.45, 1.8))
    th = m.part(f"Back{side}Leg", fur, bone=f"Back{side}Leg", subdiv=1)
    sweep(th, [(s * (x - 0.1), y - 0.1, 3.9), (s * x, y, 2.95), (s * (x + 0.07), y + 0.3, 2.1),
               (s * (x + 0.09), y + 0.5, 1.6)],
          sc([(0.5, 0.7, 0.78), (0.48, 0.66, 0.72), (0.36, 0.4, 0.44), (0.31, 0.32, 0.34)]), n=10)
    lo = m.part(f"Back{side}Lower", fur, bone=f"Back{side}Lower", subdiv=1)
    sweep(lo, [(s * (x + 0.09), y + 0.48, 2.0), (s * (x + 0.09), y + 0.12, 1.2), (s * (x + 0.09), y - 0.2, 0.72),
               (s * (x + 0.09), y - 0.12, 0.42)],
          sc([(0.31, 0.32, 0.35), (0.26, 0.26, 0.3), (0.22, 0.22, 0.28), (0.24, 0.25, 0.24)]), n=8)
    return paw(m, f"Back{side}Paw", f"Back{side}Lower", pawc, V(s * (x + 0.09), y - 0.08, 0), toes=4,
               claw_color=claws, claw_len=0.12 * k, sock=0.5, size=1.6 * k)


LEG_BONES = {f"{e}{s}{p}" for e in ("Front", "Back") for s in ("Left", "Right") for p in ("Leg", "Lower")}


def lower_lion(m, dz=0.35, kz=0.883, head_grow=1.0, head_centre=None):
    """Sets a lion-bodied model lower on shorter legs: everything but the legs moves down by dz and the legs are
    squashed by kz (so the hip pivots land at 3.0 * kz). head_grow scales the Head bone parts first."""
    if head_grow != 1.0:
        grow([p for p in m.parts if p.bone in ("Head", "Jaw")], head_centre, head_grow,
             bones=[b for b in ("Jaw",) if b in m.bones], model=m)
    for p in m.parts:
        if p.bone in LEG_BONES:
            for v in p.bm.verts:
                v.co.z *= kz
        else:
            for v in p.bm.verts:
                v.co.z -= dz
    for b, pv in m.bones.items():
        m.bones[b] = V(pv.x, pv.y, pv.z * kz) if b in LEG_BONES else pv - V(0, 0, dz)
    m.hip = 3.0 * kz


def lion_tail(m, fur, tuftc, seed=70):
    """A long lion tail in an S-curve with a dark tuft. Bones Tail (root) and Tail2 (half way)."""
    m.bone("Tail", (0, -3.35, 3.65))
    path = [V(0, -3.25, 3.7), V(0, -3.9, 3.5), V(0, -4.6, 3.0), V(0, -5.3, 2.55), V(0, -5.95, 2.45),
            V(0, -6.45, 2.75), V(0, -6.75, 3.2)]
    m.bone("Tail2", path[2])
    t1 = m.part("Tail", fur, bone="Tail", subdiv=1)
    sweep(t1, path[:4], [(0.17, 0.17, 0.17), (0.15, 0.15, 0.15), (0.13, 0.13, 0.13), (0.12, 0.12, 0.12)], n=8)
    t2 = m.part("Tail2", fur, bone="Tail2", subdiv=1)
    sweep(t2, path[2:], [(0.13, 0.13, 0.13), (0.12, 0.12, 0.12), (0.11, 0.11, 0.11), (0.1, 0.1, 0.1),
                         (0.08, 0.08, 0.08)], n=8)
    tuft = m.part("TailTuft", tuftc, bone="Tail2", smooth=True)
    d = (path[-1] - path[-2]).normalized()
    fur_collar(tuft, path[-2] + d * 0.15, d, (0.12, 0.12), (0.3, 0.3), 0.7, 6, seed=seed, puff=0.3)
    fur_collar(tuft, path[-2] + d * 0.4, d, (0.18, 0.18), (0.26, 0.26), 0.55, 5, seed=seed + 1, spin=30, puff=0.3)
    return path


def feather(part, base, direction, length, width, normal, flat=0.14, prof=(0.45, 1.0, 0.92, 0.55, 0.0),
            curl=0.0):
    """One stylised feather: a leaf shaped blade with a ridge, flat side facing `normal`."""
    d, nrm = V(direction).normalized(), V(normal).normalized()
    side = d.cross(nrm).normalized()
    n_pts = len(prof)
    pts = [V(base) + d * length * (i / (n_pts - 1)) + nrm * (curl * length * (i / (n_pts - 1)) ** 2)
           for i in range(n_pts)]
    secs = [(width * k, width * k * flat, width * k * flat) for k in prof]
    return sweep(part, pts, secs, n=4, side_ref=side, caps=(True, False))


def folded_wing(m, s, side, root, parts, span=1.0, length=1.0, lift=0.0, spread=0.0, seed=80):
    """A folded (or half-folded) feathered wing on bone {side}Wing with its pivot at `root`.
    parts: (arm/covert Part, secondaries Part, primaries Part). The wing lies in a plane that leans out over
    the flank; `lift` raises its trailing edge (degrees), `spread` opens it (0 folded .. 1 half-open)."""
    arm, sec, pri = parts
    rng = random.Random(seed + (s > 0))
    root = V(root)
    # wing frame: U runs back along the body, D down the side, N out of the wing's upper surface
    U = V(0, -1, 0.06 + spread * 0.5).normalized()
    D = V(s * 0.42, 0, -0.9).normalized()
    if lift:
        D = (Matrix.Rotation(math.radians(-s * lift), 3, U) @ D).normalized()
    N = (U.cross(D) if s < 0 else D.cross(U)).normalized()
    if N.x * s < 0:
        N = -N

    def P(u, v, out=0.0):
        u, v = u * length, v * span
        return root + U * u + D * v + N * (out - 0.12 * v * v)

    wrist = 1.75
    # arm along the leading edge
    arm_pts = [P(-0.1, 0.0, 0.05), P(0.6, -0.05, 0.08), P(1.2, -0.06, 0.08), P(wrist, 0.0, 0.06),
               P(wrist + 0.35, 0.08, 0.04)]
    sweep(arm, arm_pts, [(0.15, 0.12, 0.12), (0.15, 0.11, 0.11), (0.13, 0.1, 0.1), (0.12, 0.09, 0.09),
                         (0.08, 0.07, 0.07)], n=8, side_ref=D)
    # coverts: two rows of broad, short feathers over the arm
    for row, (v0, ln, w, out, cnt) in enumerate(((0.0, 0.7, 0.36, 0.1, 5), (0.22, 1.0, 0.4, 0.07, 4))):
        for k in range(cnt):
            u = 0.05 + (wrist - 0.05) * k / (cnt - 1) + row * 0.22
            dirv = U * 1.0 + D * (0.45 - k * 0.06)
            feather(arm, P(u, v0, out), dirv, ln * length * rng.uniform(0.94, 1.06), w, N, flat=0.07, curl=0.02,
                    prof=(0.55, 1.0, 0.95, 0.7, 0.0))
    # secondaries: the lower body of the folded wing
    for k in range(7):
        u = 0.15 + 1.75 * k / 6
        dirv = U * 1.0 + D * (0.95 - k * 0.1)
        feather(sec, P(u, 0.42, 0.07), dirv, (1.15 + k * 0.06) * length * rng.uniform(0.95, 1.05), 0.27, N,
                curl=0.03)
    # primaries: long feathers from the wrist, swept back past the rump
    for k in range(6):
        u = wrist - 0.3 + k * 0.1
        dirv = U * 1.0 + D * (0.36 - k * 0.07 + spread * 0.2)
        feather(pri, P(u, 0.14 + k * 0.05, 0.02 - k * 0.006), dirv, (2.1 + k * 0.12) * length, 0.25, N, curl=0.02)
    return P


def surface_fn_z(table):
    """Like surface_fn for a loft that runs up +Z: table [(z, y centre, half width, back, front), ...].
    f(z, angle) with angle 0 = +X, 90 = front (+Y), 180 = -X, 270 = back."""
    tab = sorted(table)

    def f(z, a, out=0.0):
        z = max(tab[0][0], min(tab[-1][0], z))
        for r0, r1 in zip(tab, tab[1:]):
            if r0[0] <= z <= r1[0]:
                t = (z - r0[0]) / max(r1[0] - r0[0], 1e-6)
                break
        yc, hw, back, front = (G.lerp(r0[i], r1[i], t) for i in (1, 2, 3, 4))
        r = math.radians(a)
        c, s = math.cos(r), math.sin(r)
        ry = front if s >= 0 else back
        p = V(c * hw, yc + s * ry, z)
        n = V(c / max(hw, 1e-3), s / max(ry, 1e-3), 0).normalized()
        return p + n * out, n

    return f


def striped(parts, rings_list, start=0):
    """Lofts consecutive closed rings into slabs, alternating between the given Parts (stripes)."""
    for i, (ra, rb) in enumerate(zip(rings_list, rings_list[1:])):
        parts[(i + start) % len(parts)].loft([ra, rb])


# --------------------------------------------------------------------------------------------------------------------
# Sphinx


def sphinx():
    """Level 20 rare elite: a sandstone lion with a stylised human face, a striped royal headdress, folded
    feathered wings, gold jewellery and glowing eyes."""
    fur, light, tuftc, pawc = (212, 166, 98), (238, 210, 158), (128, 80, 44), (176, 128, 74)
    skin = (230, 190, 138)
    gold, lapis, cream = (240, 188, 64), (42, 78, 178), (242, 224, 184)
    glow = (96, 244, 228)
    m = G.Model("Sphinx", "Enemy", rig="Quadruped", hip=3.0)
    m.bone("Body", (0, 0, 3.3))
    m.bone("Head", (0, 1.5, 4.05))

    body, bsurf = lion_body(m, fur, light)
    for s, side in SIDES:
        lion_leg(m, s, side, True, fur, pawc)
        lion_leg(m, s, side, False, fur, pawc)
    lion_tail(m, fur, tuftc)

    # ---- neck and face -------------------------------------------------------------------------------------
    neck = m.part("Neck", fur, bone="Head", subdiv=1)
    sweep(neck, [(0, 1.35, 3.85), (0, 1.85, 4.45), (0, 2.2, 4.95), (0, 2.36, 5.22)],
          [(0.66, 0.7, 0.74), (0.52, 0.54, 0.58), (0.42, 0.42, 0.46), (0.38, 0.38, 0.4)], n=10)
    ft = [(5.0, 2.68, 0.14, 0.12, 0.14), (5.12, 2.66, 0.27, 0.26, 0.24), (5.38, 2.6, 0.4, 0.36, 0.33),
          (5.68, 2.56, 0.48, 0.4, 0.36), (5.98, 2.54, 0.5, 0.42, 0.36), (6.28, 2.52, 0.47, 0.42, 0.34),
          (6.55, 2.5, 0.33, 0.3, 0.24), (6.7, 2.5, 0.1, 0.1, 0.08)]
    face = m.part("Face", skin, bone="Head", subdiv=1)
    sweep(face, [(0, yc, z) for z, yc, *_ in ft], [(hw, b, f) for _, _, hw, b, f in ft], n=10, power=0.92)
    fsurf = surface_fn_z(ft)
    # nose, cheekbones, chin
    sweep(face, [(0, 2.86, 6.1), (0, 2.94, 5.9), (0, 2.98, 5.76)], [(0.05, 0.04, 0.04), (0.08, 0.06, 0.06),
                                                                    (0.1, 0.07, 0.07)], n=6)
    face.ball((0.13, 0.08, 0.065), (0, 2.95, 5.75), segments=8, rings=5)
    face.ball((0.17, 0.1, 0.1), (0, 2.85, 5.14), segments=8, rings=5)
    lips = m.part("Lips", (184, 112, 96), bone="Head")
    lips.ball((0.17, 0.06, 0.045), (0, 2.9, 5.5), segments=8, rings=5)
    lips.ball((0.15, 0.06, 0.05), (0, 2.88, 5.41), segments=8, rings=5)
    eyes = m.part("Eyes", glow, "Neon", bone="Head", glow={"range": 8, "brightness": 1.5})
    kohl = m.part("Kohl", (26, 22, 34), bone="Head")
    for s in (-1, 1):
        p, nr = fsurf(6.0, 90 - s * 30)
        eyes.ball((0.14, 0.05, 0.075), p - nr * 0.012, r=(0, s * -6, s * 30), segments=8, rings=5)
        # liner: an upper lid line ending in a swept wing, and a strong arched brow
        stroke(kohl, fsurf, [(6.05, 90 - s * 14), (6.07, 90 - s * 30), (6.05, 90 - s * 46), (6.08, 90 - s * 60)],
               0.022, 0.02, out=0.02, taper=0.8)
        stroke(kohl, fsurf, [(5.95, 90 - s * 22), (5.95, 90 - s * 40), (5.99, 90 - s * 56)], 0.016, 0.016, out=0.015)
        stroke(kohl, fsurf, [(6.16, 90 - s * 12), (6.2, 90 - s * 30), (6.17, 90 - s * 50)], 0.024, 0.022, out=0.01)

    # ---- nemes headdress: striped cap, flaring hood, lappets and a cobra crest ------------------------------
    cap_g = m.part("HeaddressGold", gold, "Foil", bone="Head", smooth=True, sharp=50)
    cap_b = m.part("HeaddressBlue", lapis, "SmoothPlastic", bone="Head", smooth=True, sharp=50)
    cap_t = [(6.1, 2.5, 0.6, 0.52, 0.42), (6.3, 2.5, 0.62, 0.55, 0.4), (6.48, 2.49, 0.59, 0.53, 0.36),
             (6.62, 2.48, 0.5, 0.47, 0.28), (6.72, 2.47, 0.36, 0.35, 0.18), (6.78, 2.47, 0.12, 0.12, 0.06)]
    csurf = surface_fn_z(cap_t)
    zs = rows(6.1, 6.78, 6)
    cap_rings = [[csurf(z, 360 * k / 18)[0] for k in range(18)] for z in zs]
    striped([cap_g, cap_b], cap_rings)

    def hood_ring(z, n=14):
        t = (6.12 - z) / 1.25  # 0 at the temples .. 1 at the shoulders
        hw, back, front, yc = G.lerp(0.62, 1.25, t ** 0.85), G.lerp(0.55, 0.8, t), G.lerp(0.3, 0.44, t), 2.48 - 0.32 * t
        a0, a1 = 90 + 36, 360 + 90 - 36
        outer, inner = [], []
        for k in range(n + 1):
            a = math.radians(G.lerp(a0, a1, k / n))
            c, s_ = math.cos(a), math.sin(a)
            ry = front if s_ >= 0 else back
            outer.append(V(c * hw, yc + s_ * ry, z))
            inner.append(V(c * (hw - 0.09), yc + s_ * (ry - 0.09), z))
        return outer + list(reversed(inner))

    striped([cap_b, cap_g], [hood_ring(z) for z in rows(6.12, 4.87, 9)])
    # lappets hanging in front of the shoulders
    for s in (-1, 1):
        lz = rows(4.95, 4.15, 6)
        lap = []
        for i, z in enumerate(lz):
            t = i / (len(lz) - 1)
            cx, cy, w = s * G.lerp(0.73, 0.62, t), G.lerp(2.6, 2.36, t), G.lerp(0.2, 0.25, t)
            lap.append([V(cx - w, cy + 0.05, z), V(cx + w, cy + 0.05, z), V(cx + w, cy - 0.05, z),
                        V(cx - w, cy - 0.05, z)])
        striped([cap_g, cap_b], lap)
        cap_g.box((0.54, 0.12, 0.08), (s * 0.62, 2.36, 4.13), bevel=0.02, segments=1)
    # golden brow band and the rearing cobra (uraeus)
    band = [[csurf(z, 360 * k / 20, 0.025)[0] for k in range(20)] for z in (6.08, 6.2)]
    cap_g.loft(band)
    cobra = [V(0, 2.93, 6.12), V(0, 2.98, 6.26), V(0, 2.97, 6.42), V(0, 3.02, 6.52)]
    cap_g.tube(cobra, [0.04, 0.045, 0.045, 0.04], segments=6)
    cap_g.ball((0.1, 0.03, 0.12), (0, 2.96, 6.36), segments=8, rings=5)
    cap_g.ball((0.045, 0.06, 0.04), (0, 3.05, 6.54), segments=6, rings=4)
    # braided false beard: lapis with gold rings, curling forward at the tip
    beard = [V(0, 2.82, 5.12), V(0, 2.86, 4.9), V(0, 2.9, 4.68), V(0, 2.98, 4.52), V(0, 3.06, 4.5)]
    cap_b.tube(beard, [0.08, 0.1, 0.11, 0.1, 0.07], segments=8)
    for z, y in ((4.98, 2.84), (4.8, 2.875), (4.63, 2.92)):
        cap_g.torus(0.115, 0.025, (0, y, z), r=(8, 0, 0), segments=10, sides=5)

    # ---- jewellery: broad usekh collar over the chest, arm bands -------------------------------------------
    col_g = m.part("CollarGold", gold, "Foil", bone="Body", smooth=True, sharp=50)
    col_b = m.part("CollarBlue", lapis, bone="Body", smooth=True, sharp=50)
    gems = m.part("CollarGems", glow, "Neon", bone="Body")
    nc, nd = V(0, 1.42, 3.98), V(0, 0.62, 0.78).normalized()
    _, sd, up = _frame(nd, (0, -1, 0))

    def collar_ring(f, out):
        # f: 0 at the neck .. 1 at the collar's outer edge; it drapes back over the shoulders and chest
        pts = []
        for k in range(18):
            a = 2 * math.pi * k / 18
            r = G.lerp(0.72, 1.26, f)
            p = nc + sd * (math.cos(a) * r * 1.05) + up * (math.sin(a) * r) - nd * (0.48 * f * f + 0.1 * f)
            pts.append(p + nd * out)
        return pts

    bands = [0.0, 0.18, 0.36, 0.54, 0.72, 0.88, 1.0]
    for i, (f0, f1) in enumerate(zip(bands, bands[1:])):
        part = col_g if i % 2 == 0 else col_b
        part.loft([collar_ring(f0, 0.05), collar_ring(f1, 0.05), collar_ring(f1, -0.02), collar_ring(f0, -0.02)])
    for k in range(12):
        a = 2 * math.pi * (k + 0.5) / 12
        if math.sin(a) > 0.55:
            continue  # none on top under the hood
        p = nc + sd * (math.cos(a) * 1.33) + up * (math.sin(a) * 1.27) - nd * 0.6
        gems.gem(0.07, p, r=G.aim(p - nc), facets=6)
    for s, side in SIDES:
        band = m.part(f"Front{side}Band", gold, "Foil", bone=f"Front{side}Lower", smooth=True, sharp=50)
        x, y = s * 0.67, 1.2
        band.torus(0.37, 0.065, (x, y, 1.42), segments=12, sides=5)
        band.torus(0.37, 0.065, (x, y + 0.005, 1.2), segments=12, sides=5)
        band.cylinder(0.36, 0.36, (x, y, 1.18), (x, y + 0.01, 1.44), segments=12, caps=False)

    # ---- folded wings ---------------------------------------------------------------------------------------
    for s, side in SIDES:
        root = V(s * 0.78, 1.0, 4.25)
        m.bone(f"{side}Wing", root)
        wp = (m.part(f"{side}WingCoverts", gold, bone=f"{side}Wing", smooth=True),
              m.part(f"{side}WingFeathers", cream, bone=f"{side}Wing", smooth=True),
              m.part(f"{side}WingTips", lapis, bone=f"{side}Wing", smooth=True))
        folded_wing(m, s, side, root, wp, span=1.0, length=1.05, lift=8)

    # shorter neck, bigger head, then settle the body lower on shorter, heavier legs
    for p in m.parts:
        if p.bone == "Head" and p.name != "Neck":
            for v in p.bm.verts:
                v.co += V(0, -0.05, -0.28)
    lower_lion(m, head_grow=1.15, head_centre=(0, 1.5, 4.05))
    scale_model(m, 1.08)
    return m


# --------------------------------------------------------------------------------------------------------------------
# Gryphon


def raised_wing(s, root, parts, seed=90):
    """A big half-folded wing raised up and back from `root`: an arm up to a high wrist, secondaries hanging back
    from the arm and long primaries sweeping back from the wrist. parts: (coverts, secondaries, primaries)."""
    cov, sec, pri = parts
    rng = random.Random(seed + (s > 0))
    R = V(root)
    E = R + V(s * 0.62, 0.15, 1.05)          # elbow
    Wr = R + V(s * 1.1, -0.8, 1.9)           # wrist, high and a little back
    T0, T1 = V(s * 0.1, -0.55, -1).normalized(), V(s * 0.12, -1, -0.25).normalized()
    A = (Wr - R).normalized()
    N = A.cross(V(0, -1, 0)).normalized()
    if N.x * s < 0:
        N = -N

    def arm_at(t):  # 0 = root .. 1 = wrist along root -> elbow -> wrist
        return R.lerp(E, t / 0.45) if t < 0.45 else E.lerp(Wr, (t - 0.45) / 0.55)

    cov_arm = [arm_at(t) + N * 0.04 for t in (0.0, 0.25, 0.45, 0.7, 1.0)] + [Wr + V(0, -0.25, 0.1)]
    sweep(cov, cov_arm, [(0.22, 0.2, 0.2), (0.2, 0.18, 0.18), (0.17, 0.15, 0.15), (0.14, 0.13, 0.13),
                         (0.12, 0.11, 0.11), (0.07, 0.07, 0.07)], n=8, side_ref=N.cross(A))
    # secondaries hang from the arm, longer towards the wrist
    for k in range(9):
        t = 0.06 + 0.9 * k / 8
        d = T0.lerp(T1, t).normalized()
        feather(sec, arm_at(t) - N * 0.02, d, (1.35 + 0.75 * t) * rng.uniform(0.96, 1.04), 0.34, N, flat=0.1,
                curl=-0.03)
    # primaries fan back from the wrist
    for k in range(7):
        f = k / 6
        d = (V(s * 0.14, -1, 0.02 + 0.42 * f)).normalized()
        base = Wr + A * (-0.35 + 0.35 * f) - N * 0.06
        feather(pri, base, d, (2.5 + 0.55 * math.sin(math.pi * f * 0.8)) * rng.uniform(0.97, 1.03), 0.32, N,
                flat=0.09, curl=-0.04, prof=(0.45, 1.0, 0.95, 0.7, 0.0))
    # coverts: two rows of short broad feathers along the arm, on top
    for row, (ln, w, out, cnt) in enumerate(((0.75, 0.36, 0.1, 7), (1.05, 0.4, 0.06, 6))):
        for k in range(cnt):
            t = 0.04 + 0.92 * k / (cnt - 1)
            d = T0.lerp(T1, t).normalized()
            feather(cov, arm_at(t) + N * out + d * (row * 0.18), d, ln * rng.uniform(0.93, 1.07), w, N, flat=0.08,
                    curl=-0.02, prof=(0.55, 1.0, 0.95, 0.7, 0.0))


def talon_foot(m, s, side, at, scale_c, talon_c):
    """An eagle's foot at ground point `at`: three forward toes and one back toe with curved black talons, on the
    Front{side}Lower bone. Toes go into the scaly-leg Part; talons get their own Part."""
    lower = m.parts_by_name[f"Front{side}Lower"]
    tal = m.part(f"Front{side}Talons", talon_c, bone=f"Front{side}Lower", smooth=True, sharp=40)
    at = V(at)
    lower.ball((0.24, 0.26, 0.17), at + V(0, 0.02, 0.17), segments=8, rings=6)
    for ang, ln in ((-28, 0.62), (0, 0.72), (28, 0.62), (180, 0.4)):
        d = V(math.sin(math.radians(ang)), math.cos(math.radians(ang)), 0)
        p0, p1 = at + V(0, 0, 0.15) + d * 0.1, at + d * ln + V(0, 0, 0.09)
        lower.tube([p0, p0.lerp(p1, 0.5) + V(0, 0, 0.04), p1], [0.09, 0.08, 0.065], segments=6)
        for t in (0.45, 0.85):
            lower.ball(0.085, p0.lerp(p1, t) + V(0, 0, 0.03), segments=6, rings=4)
        tal.horn(p1 + d * 0.02 + V(0, 0, 0.04), d + V(0, 0, -0.2), 0.3, 0.06, curve=V(0, 0, -0.07) - d * 0.03,
                 segments=6, steps=4)
    return tal


def gryphon():
    """Level 22 Epic mini-boss: an eagle's head, golden beak and crest, feathered chest and taloned front legs on a
    lion's hindquarters, big half-folded wings, and a light harness with gems."""
    tawny, light, tuftc, pawc = (200, 150, 88), (234, 208, 160), (110, 70, 40), (150, 104, 60)
    white, cream, brown, dark = (242, 238, 228), (232, 218, 188), (132, 88, 52), (92, 60, 38)
    gold, beakc, scale_c, talon_c = (240, 188, 64), (246, 196, 70), (232, 178, 62), (36, 30, 40)
    blue = (60, 104, 214)
    m = G.Model("Gryphon", "Enemy", rig="Quadruped", hip=3.0)
    m.parts_by_name = {}
    m.bone("Body", (0, 0, 3.3))
    m.bone("Head", (0, 1.5, 4.05))
    m.bone("Jaw", (0, 2.82, 5.32))

    body, bsurf = lion_body(m, tawny, light)
    for s, side in SIDES:
        lion_leg(m, s, side, False, tawny, pawc)
    lion_tail(m, tawny, tuftc, seed=75)

    # ---- feathered front half: cream chest, brown back, a ragged edge where the feathers meet the fur -------
    chest = m.part("ChestFeathers", cream, bone="Body", smooth=True)
    back = m.part("BackFeathers", brown, bone="Body", smooth=True)
    spec = [(y, [196 + 24 * k for k in range(7)]) for y in rows(2.2, -0.2, 6)]
    spec += [(y, [150, 170, 10, 30]) for y in rows(2.0, 0.0, 4)]
    fur_shingles(chest, bsurf, spec, 0.62, 0.34, lift=0.12, flat=0.22, seed=91, flow=(0, -1, -0.45), n=4)
    spec = [(y, [50 + 20 * k for k in range(5)]) for y in rows(1.9, 0.1, 5)]
    fur_shingles(back, bsurf, spec, 0.62, 0.36, lift=0.1, flat=0.22, seed=92, flow=(0, -1, -0.1), n=4)
    fur_collar(back, (0, -0.45, 3.2), (0, -1, -0.05), (0.92, 0.84), (1.08, 1.02), 0.5, 7, arc=(-10, 190),
               seed=93, puff=0.15, curl=0.05)
    fur_collar(chest, (0, -0.45, 3.2), (0, -1, -0.05), (0.92, 0.86), (1.06, 1.02), 0.45, 5, arc=(190, 350),
               seed=94, puff=0.15, curl=0.05)

    # ---- eagle neck and head -------------------------------------------------------------------------------
    head = m.part("Head", white, bone="Head", subdiv=1)
    sweep(head, [(0, 1.35, 3.85), (0, 1.85, 4.5), (0, 2.15, 5.05), (0, 2.3, 5.38)],
          [(0.7, 0.74, 0.78), (0.54, 0.56, 0.6), (0.45, 0.45, 0.48), (0.42, 0.42, 0.42)], n=10)
    ht = [(1.98, 5.56, 0.2, 0.2, 0.2), (2.1, 5.58, 0.44, 0.44, 0.4), (2.36, 5.6, 0.52, 0.5, 0.46),
          (2.66, 5.56, 0.47, 0.42, 0.42), (2.9, 5.48, 0.34, 0.3, 0.32), (3.04, 5.42, 0.2, 0.2, 0.22)]
    sweep(head, [(0, y, z) for y, z, *_ in ht], [(a, b, c) for _, _, a, b, c in ht], n=12, power=0.92)
    hsurf = surface_fn(ht)
    ruff = m.part("NeckRuff", white, bone="Head", smooth=True)
    fur_collar(ruff, (0, 1.95, 4.75), (0, -0.8, -0.7), (0.5, 0.52), (0.82, 0.84), 0.62, 11, seed=95, droop=0.1,
               up_ref=(0, -0.6, 1))
    fur_collar(ruff, (0, 2.25, 5.3), (0, -0.85, -0.5), (0.44, 0.44), (0.64, 0.62), 0.5, 9, seed=96, spin=15,
               up_ref=(0, -0.5, 1))
    fur_shingles(ruff, hsurf, [(2.5, [150, 172, 196, 8, 30, 344]), (2.25, [160, 185, 20, 355])], 0.42, 0.22,
                 lift=0.25, flat=0.22, seed=97, flow=(0, -1, -0.2), n=4)
    # hooked golden beak (upper on Head, lower on Jaw)
    beak = m.part("Beak", beakc, "SmoothPlastic", bone="Head", smooth=True, sharp=55)
    sweep(beak, [(0, 2.78, 5.5), (0, 3.02, 5.48), (0, 3.28, 5.4), (0, 3.44, 5.24), (0, 3.47, 5.06)],
          [(0.27, 0.22, 0.2), (0.22, 0.2, 0.15), (0.16, 0.15, 0.1), (0.09, 0.09, 0.06), (0.0, 0.0, 0.0)], n=10,
          caps=(True, False))
    jaw = m.part("Jaw", G.shade(beakc, 0.86), bone="Jaw", smooth=True, sharp=55)
    sweep(jaw, [(0, 2.8, 5.3), (0, 3.0, 5.26), (0, 3.2, 5.2), (0, 3.3, 5.15)],
          [(0.22, 0.07, 0.1), (0.18, 0.06, 0.08), (0.11, 0.05, 0.05), (0.0, 0.0, 0.0)], n=8, caps=(True, False))
    eyes = m.part("Eyes", (255, 176, 44), "Neon", bone="Head", glow={"range": 10, "brightness": 2})
    pupils = m.part("Pupils", "Black", bone="Head")
    brows = m.part("Brows", dark, bone="Head", smooth=True, sharp=45)
    for s in (-1, 1):
        p, nr = hsurf(2.6, 90 - s * 52)
        eyes.ball((0.12, 0.06, 0.1), p - nr * 0.02, r=(0, s * -8, s * 52), segments=8, rings=6)
        pupils.ball(0.045, p + nr * 0.035, segments=6, rings=4)
        brows.box((0.36, 0.14, 0.09), p + nr * 0.03 + V(0, -0.02, 0.12), r=(0, s * 20, s * 44), bevel=0.035,
                  segments=1)
    # crest: long swept-back feathers with blue tips layered under them
    crest = m.part("Crest", white, bone="Head", smooth=True)
    tips = m.part("CrestTips", blue, bone="Head", smooth=True)
    for k in range(7):
        f = k / 6 - 0.5
        base = V(f * 0.5, 2.3 - abs(f) * 0.2, 5.98 - abs(f) * 0.12)
        d = V(f * 0.7, -1, 0.42 - abs(f) * 0.4)
        nrm = V(1, 0, -f * 1.5)
        ln = 1.05 - abs(f) * 0.5
        feather(tips, base - V(0, 0.05, 0.05), d, ln * 1.28, 0.15, nrm, flat=0.16, curl=0.08)
        feather(crest, base, d, ln, 0.17, nrm, flat=0.16, curl=0.06)

    # ---- eagle front legs: feathered thighs, scaly shanks, talons -------------------------------------------
    for s, side in SIDES:
        x, y = 0.6, 1.38
        m.bone(f"Front{side}Leg", (s * x, y, 3.0))
        m.bone(f"Front{side}Lower", (s * (x + 0.05), y - 0.25, 1.62))
        up = m.part(f"Front{side}Leg", cream, bone=f"Front{side}Leg", subdiv=1)
        sweep(up, [(s * (x - 0.04), y + 0.1, 3.9), (s * x, y, 3.0), (s * (x + 0.04), y - 0.15, 2.2),
                   (s * (x + 0.05), y - 0.25, 1.55)],
              [(0.54, 0.64, 0.62), (0.5, 0.58, 0.58), (0.42, 0.44, 0.48), (0.3, 0.3, 0.32)], n=10)
        cuff = m.part(f"Front{side}Feathers", cream, bone=f"Front{side}Leg", smooth=True)
        fur_collar(cuff, (s * (x + 0.04), y - 0.17, 2.3), (0, -0.15, -1), (0.4, 0.44), (0.52, 0.56), 0.62, 9,
                   up_ref=(0, 1, 0), seed=98 + s, puff=0.2)
        fur_collar(cuff, (s * (x + 0.03), y - 0.08, 2.85), (0, -0.2, -1), (0.46, 0.54), (0.6, 0.66), 0.6, 9,
                   up_ref=(0, 1, 0), seed=100 + s, spin=20, puff=0.2)
        lo = m.part(f"Front{side}Lower", scale_c, bone=f"Front{side}Lower", smooth=True)
        m.parts_by_name[f"Front{side}Lower"] = lo
        sx, sy = s * (x + 0.05), y - 0.25
        sweep(lo, [(sx, sy, 1.95), (sx, sy + 0.02, 1.2), (sx, sy + 0.08, 0.45), (sx, sy + 0.1, 0.25)],
              [(0.24, 0.24, 0.26), (0.2, 0.21, 0.22), (0.18, 0.19, 0.19), (0.2, 0.2, 0.2)], n=10)
        for k in range(6):  # scale rings down the shank
            z = 1.6 - k * 0.22
            lo.torus(0.2 - k * 0.006, 0.035, (sx, sy + 0.02 + k * 0.012, z), r=(-8, 0, 0), segments=12, sides=4)
        talon_foot(m, s, side, (sx, sy + 0.12, 0.0), scale_c, talon_c)

    # ---- wings ----------------------------------------------------------------------------------------------
    for s, side in SIDES:
        root = V(s * 0.72, 0.95, 4.3)
        m.bone(f"{side}Wing", root)
        raised_wing(s, root, (m.part(f"{side}WingCoverts", G.mix(brown, cream, 0.35), bone=f"{side}Wing",
                                     smooth=True),
                              m.part(f"{side}WingFeathers", brown, bone=f"{side}Wing", smooth=True),
                              m.part(f"{side}WingPrimaries", dark, bone=f"{side}Wing", smooth=True)))

    # ---- light harness: chest and belly straps, gold fittings, sapphires ----------------------------------
    strap = m.part("Harness", "DarkLeather", "Leather", bone="Body", smooth=True, sharp=40)
    fit = m.part("HarnessGold", gold, "Foil", bone="Body", smooth=True, sharp=40)
    gems = m.part("HarnessGems", blue, "Neon", bone="Body")
    for y0 in (1.72, -1.15):
        patch(strap, bsurf, rows(y0 - 0.12, y0 + 0.12, 2), lambda y: (-90, 270), 0.06, nv=28, base=-0.03,
              edge=1.0)
    # a strap from the chest band over the shoulders to the belly band on each side
    for s in (-1, 1):
        a0 = 90 - s * 58
        ya = [1.6, 1.0, 0.4, -0.2, -0.8, -1.05]
        stroke(strap, bsurf, [(y, a0 + s * (y - 1.6) * 6) for y in ya], 0.1, 0.05, taper=1.0)
        for y, a in ((1.72, a0), (-1.15, a0 + s * (-1.15 - 1.6) * 6)):
            p, nr = bsurf(y, a, 0.05)
            fit.box((0.3, 0.3, 0.1), p, r=G.aim(nr), bevel=0.04, segments=1)
            gems.gem(0.075, p + nr * 0.07, r=G.aim(nr), facets=6, height=0.8)
    p, nr = bsurf(1.72, 212)
    medal = p + nr * 0.06
    fit.cylinder(0.26, 0.26, medal - nr * 0.04, medal + nr * 0.06, segments=14)
    fit.torus(0.27, 0.04, medal + nr * 0.06, r=G.aim(nr), segments=14, sides=5)
    gems.gem(0.15, medal + nr * 0.1, r=G.aim(nr), facets=8, height=0.7)

    lower_lion(m, head_grow=1.12, head_centre=(0, 1.5, 4.05))
    scale_model(m, 1.19)
    del m.parts_by_name
    return m


BUILDERS = (("ForestWolf", forest_wolf), ("Bear", bear), ("GiantWolf", giant_wolf), ("DireWolf", dire_wolf),
            ("Sphinx", sphinx), ("Gryphon", gryphon))


models = [fn() for name, fn in BUILDERS if G.wanted(name)]
G.save_batch("Floor1MobsB", models, "Enemies")
if "--tris" in G.args:  # debugging aid: triangles per mesh and overall size
    for m in models:
        for p in m.parts:
            print(f"  {m.name}.{p.name}: {sum(len(f.vertices) - 2 for f in p.object.data.polygons)}")
        lo, hi = G._model_bounds(m)
        print(f"  {m.name}.SIZE: {hi.x - lo.x:.2f} wide, {hi.y - lo.y:.2f} long, {hi.z - lo.z:.2f} tall, z0 {lo.z:.2f}")
