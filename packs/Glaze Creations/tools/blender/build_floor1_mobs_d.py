"""Floor 1 enemies, batch D: Bandit, BanditArcher, Troll, Demon, Minotaur (boss), Witch, Necromancer (boss).

Run from the repo root:
  blender --background --factory-startup --python tools/blender/build_floor1_mobs_d.py -- --preview <folder> [--only A,B]

Writes art/Enemies/Floor1MobsD.blend/.fbx and src/server/Modules/AssetManifests/Floor1MobsD.luau (README.md).
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402

import bmesh  # noqa: E402
from mathutils import Matrix  # noqa: E402

G.reset()

# ====================================================================================================================
# Shared shape helpers (everything takes world-space positions, like glazelib)
# ====================================================================================================================


def sgnpow(x, p):
    return math.copysign(abs(x) ** p, x)


def lerpv(a, b, t):
    return V(a).lerp(V(b), t)


def _radii(r):
    if isinstance(r, (int, float)):
        return float(r), float(r), float(r)
    if len(r) == 2:
        return float(r[0]), float(r[1]), float(r[1])
    return float(r[0]), float(r[1]), float(r[2])


def _tangent(pts, i):
    if i == 0:
        t = pts[1] - pts[0]
    elif i == len(pts) - 1:
        t = pts[-1] - pts[-2]
    else:
        t = pts[i + 1] - pts[i - 1]
    return t.normalized()


def sweep(p, pts, radii, n=12, side=(1, 0, 0), sq=1.0, ends=True, caps=True, twist=0.0):
    """Elliptical cross-sections along a path (limbs, necks, torsos that lean, horns with oval sections).

    radii per point: r, (rx, ry) or (rx, ry_front, ry_back). The cross-section's x follows `side`; its 'front' is
    tangent x side (for a path going up with side +X, front is +Y). ends=True rounds both ends off with a dome."""
    pts = [V(q) for q in pts]
    radii = [_radii(r) for r in radii]
    if ends:
        for which in (0, 1):
            i0, i1 = (0, 1) if which == 0 else (-1, -2)
            d = (pts[i0] - pts[i1]).normalized()
            rx, rf, rb = radii[i0]
            reach = (rx + max(rf, rb)) / 2
            extra_p, extra_r = [], []
            for ang in (35, 62, 82):
                s, c = math.sin(math.radians(ang)), math.cos(math.radians(ang))
                extra_p.append(pts[i0] + d * reach * s)
                extra_r.append((rx * c, rf * c, rb * c))
            if which == 0:
                pts = list(reversed(extra_p)) + pts
                radii = list(reversed(extra_r)) + radii
            else:
                pts = pts + extra_p
                radii = radii + extra_r
    side = V(side)
    rings = []
    for i, c in enumerate(pts):
        t = _tangent(pts, i)
        s = side - t * side.dot(t)
        if s.length < 1e-4:
            s = t.cross(V(0, 1, 0))
        s.normalize()
        f = t.cross(s).normalized()
        rx, rf, rb = radii[i]
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n + math.radians(twist)
            ca, sa = math.cos(a), math.sin(a)
            if sq != 1.0:
                ca, sa = sgnpow(ca, sq), sgnpow(sa, sq)
            ring.append(c + s * (ca * rx) + f * (sa * (rf if sa >= 0 else rb)))
        rings.append(ring)
    return p.loft(rings, cap_start=caps, cap_end=caps)


def body_ring(z, rx, rf, rb, cy=0.0, cx=0.0, n=16, sq=1.0, wob=None):
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n
        ca, sa = math.cos(a), math.sin(a)
        if sq != 1.0:
            ca, sa = sgnpow(ca, sq), sgnpow(sa, sq)
        w = 1.0 + (wob(a) if wob else 0.0)
        pts.append(V(cx + ca * rx * w, cy + sa * (rf if sa >= 0 else rb) * w, z))
    return pts


def loft_body(p, stations, n=16, sq=1.0, caps=True, wob=None):
    """Horizontal elliptical rings: stations [(z, rx, ry_front, ry_back, cy[, cx])]."""
    rings = []
    for st in stations:
        z, rx, rf, rb, cy = st[:5]
        cx = st[5] if len(st) > 5 else 0.0
        rings.append(body_ring(z, rx, rf, rb, cy, cx, n, sq, wob))
    return p.loft(rings, cap_start=caps, cap_end=caps)


def prof_at(stations, z):
    """Interpolated (rx, rf, rb, cy) of a loft_body station list at height z."""
    st = sorted(stations, key=lambda s: s[0])
    if z <= st[0][0]:
        return st[0][1:5]
    for a, b in zip(st, st[1:]):
        if a[0] <= z <= b[0]:
            t = (z - a[0]) / max(b[0] - a[0], 1e-6)
            return tuple(G.lerp(a[i], b[i], t) for i in range(1, 5))
    return st[-1][1:5]


def surf(stations, z, ang, off=0.0):
    """Point on a loft_body surface at height z and angle (degrees, 0 = +X, 90 = front), pushed out by off."""
    rx, rf, rb, cy = prof_at(stations, z)
    a = math.radians(ang)
    ry = rf if math.sin(a) >= 0 else rb
    n = V(math.cos(a) / rx, math.sin(a) / ry, 0).normalized()
    return V(math.cos(a) * rx, cy + math.sin(a) * ry, z) + n * off, n


def strap(p, pts, normals, width, thick, closed=False):
    """A flat band through pts, lying flat against `normals` (straps, belts, bandoliers, bands)."""
    pts = [V(q) for q in pts]
    if closed:
        pts = pts + [pts[0], pts[1]]
        normals = list(normals) + [normals[0], normals[1]]
    rings = []
    for i, c in enumerate(pts):
        t = _tangent(pts, i)
        nrm = V(normals[i]).normalized()
        w = nrm.cross(t)
        if w.length < 1e-5:
            w = t.cross(V(0, 0, 1))
        w.normalize()
        nrm = t.cross(w).normalized()
        hw, ht = width / 2, thick / 2
        rings.append([c + w * hw - nrm * ht, c + w * hw + nrm * ht, c - w * hw + nrm * ht, c - w * hw - nrm * ht])
    return p.loft(rings)


def belt(p, stations, z, width, thick, off=0.01, n=24, a_skip=None):
    """A belt that hugs a loft_body at height z."""
    pts, nrms = [], []
    for k in range(n):
        ang = 360 * k / n
        if a_skip and a_skip[0] <= ang <= a_skip[1]:
            continue
        q, nr = surf(stations, z, ang, off + thick / 2)
        pts.append(q)
        nrms.append(nr)
    return strap(p, pts, nrms, width, thick, closed=a_skip is None)


def surface_strap(p, stations, path, width, thick, off=0.01):
    """A strap across a body: path is [(z, angle_degrees), ...] on the loft_body surface."""
    pts, nrms = [], []
    for z, ang in path:
        q, nr = surf(stations, z, ang, off + thick / 2)
        pts.append(q)
        nrms.append(nr)
    return strap(p, pts, nrms, width, thick)


def drape(p, stations, n=14, thick=0.05, folds=0.0, nfolds=4.0, phase=0.0, hem=0.0, seed=1, flare=0.0):
    """A cloth panel (cloak, tabard, loincloth, sleeve) as a solid curved sheet.

    stations: [(z, rx, ry, cx, cy, a0, a1)] from top to bottom: an arc of an ellipse from angle a0 to a1 (degrees,
    0 = +X, 90 = front). folds: fold depth (fraction of radius) that grows towards the hem. hem: ragged hem height."""
    rng = random.Random(seed)
    K = len(stations)
    hem_off = [(-1.0 if i % 2 else 0.35) * rng.uniform(0.5, 1.0) for i in range(n)]
    outer, inner = [], []
    for k, (z, rx, ry, cx, cy, a0, a1) in enumerate(stations):
        f = k / max(K - 1, 1)
        o, w = [], []
        for i in range(n):
            t = i / (n - 1)
            a = math.radians(G.lerp(a0, a1, t))
            fold = 1 + folds * (0.25 + 0.75 * f) * math.sin(nfolds * 2 * math.pi * t + phase) + flare * f
            zz = z + (hem * hem_off[i] if k == K - 1 else 0.0)
            ca, sa = math.cos(a), math.sin(a)
            o.append(V(cx + ca * rx * fold, cy + sa * ry * fold, zz))
            w.append(V(cx + ca * (rx * fold - thick), cy + sa * (ry * fold - thick), zz))
        outer.append(o)
        inner.append(w)
    bm = p.bm

    def make():
        O = [[bm.verts.new(q) for q in row] for row in outer]
        I = [[bm.verts.new(q) for q in row] for row in inner]
        for k in range(K - 1):
            for i in range(n - 1):
                bm.faces.new([O[k][i], O[k][i + 1], O[k + 1][i + 1], O[k + 1][i]])
                bm.faces.new([I[k][i + 1], I[k][i], I[k + 1][i], I[k + 1][i + 1]])
            bm.faces.new([O[k][0], O[k + 1][0], I[k + 1][0], I[k][0]])
            bm.faces.new([O[k][n - 1], I[k][n - 1], I[k + 1][n - 1], O[k + 1][n - 1]])
        for k in (0, K - 1):
            for i in range(n - 1):
                bm.faces.new([O[k][i], I[k][i], I[k][i + 1], O[k][i + 1]])

    return p._track(make)


def skirt(p, stations, n=20, folds=0.0, nfolds=6, hem=0.0, seed=1, lip=0.85, phase=0.0, hemfn=None):
    """A closed cloth tube (robes, skirts, kilts, mantles): stations [(z, rx, ry, cx, cy)] top to bottom, with folds
    that grow towards a ragged hem, closed underneath by an inner lip. hemfn(angle_radians) -> z offset that
    shapes the lower rings (a V at the front, a longer back...)."""
    rng = random.Random(seed)
    K = len(stations)
    hem_off = [(-1.0 if i % 2 else 0.3) * rng.uniform(0.45, 1.0) for i in range(n)]
    rings = []
    for k, (z, rx, ry, cx, cy) in enumerate(stations):
        f = k / max(K - 1, 1)
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            fold = 1 + folds * (0.2 + 0.8 * f) * math.sin(nfolds * a + phase)
            zz = z + (hem * hem_off[i] if k == K - 1 else 0.0) + (hemfn(a) * f ** 1.5 if hemfn else 0.0)
            ring.append(V(cx + math.cos(a) * rx * fold, cy + math.sin(a) * ry * fold, zz))
        rings.append(ring)
    last = rings[-1]
    cxy = V(stations[-1][3], stations[-1][4], 0)
    rings.append([V(cxy.x + (q.x - cxy.x) * lip, cxy.y + (q.y - cxy.y) * lip, q.z + 0.06) for q in last])
    return p.loft(rings)


def shell(p, verts, cuts, thickness):
    """Cuts a closed shape with planes [(point, normal)] (removing the side each normal points to), then gives the
    open shell a thickness (grows inwards). Hoods, pauldrons, chest plates, helmets."""
    bm = p.bm
    vs = set(verts)
    for co, no in cuts:
        geom = list(vs) + list({e for v in vs for e in v.link_edges}) + list({f for v in vs for f in v.link_faces})
        res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=V(co), plane_no=V(no).normalized(),
                                     clear_outer=True)
        vs = {v for v in vs if v.is_valid} | {g for g in res["geom_cut"] if isinstance(g, bmesh.types.BMVert)}
    faces = list({f for v in vs for f in v.link_faces})
    before = set(bm.verts)
    bmesh.ops.solidify(bm, geom=faces, thickness=thickness)
    return [v for v in bm.verts if v.is_valid and (v in vs or v not in before)]


def fan_sheet(p, apex, outline, thickness):
    """A thin solid sheet fanned from apex to an outline (wing membranes, flames, ears). The outline should be
    visible from the apex (star-shaped)."""
    apex = V(apex)
    outline = [V(q) for q in outline]
    nrm = V()
    for a, b in zip(outline, outline[1:]):
        nrm += (a - apex).cross(b - apex)
    nrm = nrm.normalized() * (thickness / 2)
    bm = p.bm

    def make():
        fa, ba = bm.verts.new(apex + nrm), bm.verts.new(apex - nrm)
        F = [bm.verts.new(q + nrm) for q in outline]
        B = [bm.verts.new(q - nrm) for q in outline]
        for i in range(len(outline) - 1):
            bm.faces.new([fa, F[i], F[i + 1]])
            bm.faces.new([ba, B[i + 1], B[i]])
            bm.faces.new([F[i], B[i], B[i + 1], F[i + 1]])
        bm.faces.new([fa, ba, B[0], F[0]])
        bm.faces.new([fa, F[-1], B[-1], ba])

    return p._track(make)


def frame(origin, X, Y, Z):
    origin, X, Y, Z = V(origin), V(X), V(Y), V(Z)
    return lambda x, y, z: origin + X * x + Y * y + Z * z


def wmat(grip, wdir, edge_hint=(0, 0, -1)):
    """Matrix from weapon space (grip at origin, blade up +Z, edge along X, flat along Y) to the world."""
    Z = V(wdir).normalized()
    X = V(edge_hint) - Z * V(edge_hint).dot(Z)
    X.normalize()
    Y = Z.cross(X)
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = X[i], Y[i], Z[i], V(grip)[i]
    return m


def to_world(parts, M):
    for p in parts:
        p.transform(list(p.bm.verts), M)


def perp(d, f):
    """Component of direction d perpendicular to f, normalised."""
    d, f = V(d), V(f).normalized()
    return (d - f * d.dot(f)).normalized()


def hand(p, wrist, along, thumb, side, L, fist=False, curl=(18, 22, 16), spread=6.0, fr=0.06, seg=5, nails=None,
         bony=False, claw=0.0, fingers=4, palm_scale=1.0):
    """A hand (or glove) of length L from the wrist towards `along`, thumb side towards `thumb`. side: -1 left,
    +1 right (the back of the hand faces outwards). fist=True closes it around a grip that runs along `thumb`.
    Returns the grip point (centre of the fist). nails: optional Part for nails / claws."""
    Z = V(along).normalized()
    X = perp(thumb, Z)
    Y = Z.cross(X)
    if Y.x * side < 0 and abs(Y.x) > 0.2:
        Y = -Y
    elif abs(Y.x) <= 0.2 and side < 0:
        Y = -Y
    P = frame(wrist, X * L, Y * L, Z * L)
    ps = palm_scale
    if bony:
        p.ball((0.13 * L, 0.07 * L, 0.12 * L), P(0, 0, 0.08), segments=8, rings=6)
        for i in range(fingers):
            x = G.lerp(0.13, -0.13, i / max(fingers - 1, 1))
            p.limb(P(x * 0.5, 0, 0.1), P(x, 0.0, 0.42), 0.022 * L * 1.2, 0.02 * L * 1.2, segments=5)
    else:
        sweep(p, [P(0, 0, -0.04), P(0, 0, 0.14), P(0, 0, 0.32), P(0, 0, 0.46)],
              [(0.12 * ps, 0.075, 0.075), (0.17 * ps, 0.095, 0.09), (0.2 * ps, 0.1, 0.09), (0.2 * ps, 0.08, 0.075)],
              n=8, side=X, ends=True)
    xs =[G.lerp(0.14, -0.15, i / max(fingers - 1, 1)) for i in range(fingers)]
    lens = [0.45, 0.5, 0.46, 0.37, 0.35][:fingers]
    if fingers == 3:
        lens = [0.48, 0.5, 0.44]
    for i, x in enumerate(xs):
        ln = lens[i] * (1.12 if bony else 1.0)
        if fist:
            segs = [0.24, 0.16, 0.13]
            bends = [72, 92, 70]
        else:
            segs = [ln * 0.45, ln * 0.31, ln * 0.24]
            bends = [curl[0] * (0.7 + 0.15 * i), curl[1], curl[2]]
        sp = math.radians((i - (fingers - 1) / 2) * -spread) if not fist else 0.0
        pts = [P(x, 0.0, 0.44 if not bony else 0.42)]
        ang = 0.0
        loc = [x, 0.0, 0.44]
        for j in range(3):
            ang += math.radians(bends[j])
            d = (math.sin(sp), -math.sin(ang), math.cos(ang) * math.cos(sp))
            loc = [loc[0] + d[0] * segs[j], loc[1] + d[1] * segs[j], loc[2] + d[2] * segs[j]]
            pts.append(P(*loc))
        r0 = fr * (0.72 if bony else 1.0) * (0.85 if i == fingers - 1 and fingers > 3 else 1.0)
        rads = [r0, r0 * 0.92, r0 * 0.82, r0 * 0.7]
        p.tube(pts, [r * L for r in rads], segments=seg)
        p.ball(rads[-1] * L, pts[-1], segments=5, rings=3)
        if bony:
            for q in pts[1:-1]:
                p.ball(r0 * L * 1.25, q, segments=6, rings=4)
        if nails is not None:
            tip_d = (pts[-1] - pts[-2]).normalized()
            if claw > 0:
                nails.horn(pts[-1] - tip_d * 0.02 * L, tip_d.lerp(-Y, 0.35).normalized(), claw * L, r0 * L * 0.8,
                           segments=5, steps=3)
            else:
                nails.ball((r0 * L * 0.75, r0 * L * 0.75, r0 * L * 0.9), pts[-1] + Y * (r0 * L * 0.45),
                           segments=6, rings=4)
    # thumb
    if fist:
        tp = [P(0.15, -0.04, 0.1), P(0.21, -0.17, 0.26), P(0.15, -0.3, 0.38), P(0.04, -0.33, 0.43)]
    else:
        tp = [P(0.15, -0.04, 0.08), P(0.25, -0.12, 0.22), P(0.28, -0.2, 0.36), P(0.26, -0.26, 0.47)]
    tr = fr * (0.75 if bony else 1.1)
    p.tube(tp, [tr * L, tr * L, tr * 0.9 * L, tr * 0.75 * L], segments=seg)
    p.ball(tr * 0.75 * L, tp[-1], segments=5, rings=3)
    if not bony:
        p.ball((0.08 * L, 0.07 * L, 0.11 * L), P(0.15, -0.06, 0.13), segments=6, rings=4)  # thumb muscle
    if nails is not None:
        tip_d = (tp[-1] - tp[-2]).normalized()
        if claw > 0:
            nails.horn(tp[-1] - tip_d * 0.02 * L, tip_d, claw * L * 0.8, tr * L * 0.7, segments=5, steps=3)
        else:
            nails.ball((tr * L * 0.6,) * 3, tp[-1] + Y * (tr * L * 0.4), segments=6, rings=4)
    return P(0.0, -0.17, 0.4)


def boot(p, ankle, L=0.95, W=0.38, H=0.4, heel=0.28, n=12, toe_h=0.55, point=0.0, curl=0.0, z0=0.07):
    """A shoe or boot foot (flat sole at z0) under the ankle, pointing +Y. Returns verts."""
    a = V(ankle)
    toe = L - heel
    st = [(-heel - 0.02, 0.45, 0.55), (-heel * 0.75, 0.86, 0.9), (-heel * 0.2, 1.0, 1.0), (toe * 0.3, 1.0, 0.82),
          (toe * 0.62, 0.98, toe_h), (toe * 0.86, 0.8 - point * 0.4, toe_h * 0.82),
          (toe * 0.98, 0.45 - point * 0.3, toe_h * 0.6), (toe + 0.02 + point * 0.25, 0.12, 0.25)]
    rings = []
    for dy, wf, hf in st:
        ring = []
        y = a.y + dy
        lift = curl * max(0.0, dy / toe) ** 3
        for k in range(n):
            ang = 2 * math.pi * k / n
            ca, sa = math.cos(ang), math.sin(ang)
            z = z0 + (H * hf * sa if sa >= 0 else 0.03 * sa) + lift
            ring.append(V(a.x + ca * W / 2 * wf, y, z))
        rings.append(ring)
    return p.loft(rings)


def sole(p, ankle, L=0.95, W=0.38, heel=0.28, h=0.08, n=12, point=0.0):
    a = V(ankle)
    toe = L - heel
    outline = []
    for k in range(n * 2):
        ang = 2 * math.pi * k / (n * 2)
        ca, sa = math.cos(ang), math.sin(ang)
        y = a.y + ((toe + 0.03 + point * 0.2) * sa if sa >= 0 else (heel + 0.03) * sa)
        w = W / 2 * 1.06 * (1 - 0.35 * max(0, sa) ** 3 - point * 0.4 * max(0, sa) ** 4)
        outline.append((a.x + ca * w, y))
    rings = [[V(x, y, 0.0) for x, y in outline], [V(x, y, h) for x, y in outline]]
    return p.loft(rings)


def hoof(p, c, r, h, fwd=(0, 1, 0), slant=0.35):
    """Cloven hoof standing on z = 0 at c (two toes)."""
    c = V(c)
    f = V(fwd).normalized()
    s = f.cross(V(0, 0, 1)).normalized()
    out = []
    for k in (-1, 1):
        base = c + s * (k * r * 0.34)
        vs = p.lathe([(r * 0.6, 0.0), (r * 0.62, h * 0.12), (r * 0.52, h * 0.7), (r * 0.44, h), (0.0, h)],
                     a=base, segments=10, scale=(0.58, 1.0))
        for v in vs:
            ht = (v.co.z - c.z) / h
            v.co -= f * (slant * r * ht)
            d = v.co - base
            if d.dot(f) > 0:
                v.co += f * (d.dot(f) * 0.25 * (1 - ht))
        out += vs
    return out


def eye_whites(p, centers, r, squint=0.55, turn=14, tilt=0.0):
    for i, c in enumerate(centers):
        s = 1 if c[0] > 0 else -1
        p.ball((r, r * 0.55, r * squint), c, r=(0, s * tilt, -s * turn), segments=10, rings=6)


def rivets(p, pts, r=0.04, seg=6):
    for q in pts:
        p.ball(r, q, segments=seg, rings=4)


def sweep_surface(pts, radii, side=(1, 0, 0)):
    """f(u, ang_degrees, off) -> (point, normal) on the surface of sweep(pts, radii) (no end domes). u runs 0..1
    along the path; ang 0 = side (+X), 90 = front (tangent x side), 270 = back."""
    pts = [V(q) for q in pts]
    radii = [_radii(r) for r in radii]
    side = V(side)
    frames = []
    for i, c in enumerate(pts):
        t = _tangent(pts, i)
        s = side - t * side.dot(t)
        s.normalize()
        frames.append((c, s, t.cross(s).normalized(), radii[i]))

    def f(u, ang, off=0.0):
        x = u * (len(pts) - 1)
        i = min(int(x), len(pts) - 2)
        t = x - i
        c0, s0, f0, r0 = frames[i]
        c1, s1, f1, r1 = frames[i + 1]
        c, s, fr = c0.lerp(c1, t), s0.lerp(s1, t).normalized(), f0.lerp(f1, t).normalized()
        rx, rf, rb = (G.lerp(r0[k], r1[k], t) for k in range(3))
        a = math.radians(ang)
        ry = rf if math.sin(a) >= 0 else rb
        n = (s * (math.cos(a) / rx) + fr * (math.sin(a) / ry)).normalized()
        return c + s * (math.cos(a) * rx) + fr * (math.sin(a) * ry) + n * off, n

    return f


def warts(p, surface, n, size, seed, u=(0.0, 1.0), ang=(0, 360), sink=0.35):
    rng = random.Random(seed)
    for _ in range(n):
        q, nr = surface(rng.uniform(*u), rng.uniform(*ang))
        r = size * rng.uniform(0.6, 1.3)
        p.ico((r, r, r * 0.8), q - nr * r * sink, r=G.aim(nr), subdivisions=1 if r > 0.12 else 0)


def mushroom(stem, cap, base, up, h, r, tilt=0.0):
    up = V(up).normalized()
    top = V(base) + up * h
    stem.cylinder(r * 0.28, r * 0.22, base - up * 0.05, top, segments=6)
    prof = [(0.0, 0.0), (0.98, 0.02), (1.0, 0.25), (0.75, 0.68), (0.35, 0.94), (0.0, 1.0)]
    cap.lathe([(rr * r, t) for rr, t in prof], a=top - up * (r * 0.12), b=top + up * (r * 0.6), segments=8)


# ====================================================================================================================
# Bandits
# ====================================================================================================================

BANDIT_TORSO = [
    (2.92, 0.46, 0.31, 0.31, 0.0),
    (3.2, 0.45, 0.31, 0.3, 0.0),
    (3.5, 0.52, 0.36, 0.31, 0.0),
    (3.78, 0.58, 0.39, 0.32, 0.0),
    (3.98, 0.58, 0.35, 0.31, -0.02),
    (4.14, 0.48, 0.27, 0.27, -0.03),
    (4.27, 0.27, 0.19, 0.19, -0.02),
    (4.32, 0.18, 0.15, 0.15, 0.0),
]
BANDIT_HIPS = [
    (2.32, 0.38, 0.27, 0.27, 0.0),
    (2.5, 0.48, 0.32, 0.33, 0.0),
    (2.75, 0.5, 0.33, 0.34, 0.0),
    (3.0, 0.47, 0.31, 0.32, 0.0),
    (3.12, 0.44, 0.29, 0.3, 0.0),
]


def curved_sword(m, bone, M):
    """Curved short sword (scimitar), built in weapon space then moved into the hand."""
    blade = m.part("SwordBlade", "Steel", "Metal", bone=bone, sharp=35)
    st = []
    for i in range(9):
        z = G.lerp(0.32, 2.95, i / 8)
        t = i / 8
        back = 0.09 * (1 - t * 0.35)
        front = 0.12 + 0.11 * math.sin(t * math.pi * 0.85)
        xo = -0.07 * (z - 0.3) ** 2 * 0.55
        if i == 8:
            back, front = 0.0, 0.015
        st.append((z, back, front, xo))
    blade.blade(st, thickness=0.09, edge=0.45, single_edge=True)
    fuller = m.part("SwordFuller", "DarkSteel", "Metal", bone=bone)
    pts = [V(-0.065 * (z - 0.3) ** 2 * 0.55 + 0.0, 0, z) for z in (0.45, 0.9, 1.4, 1.9, 2.25)]
    fuller.tube(pts, 0.03, segments=4, profile=[(1, 0.6), (-1, 0.6), (-1, -0.6), (1, -0.6)])
    guard = m.part("SwordGuard", "Bronze", "Metal", bone=bone, sharp=35)
    guard.box((0.52, 0.2, 0.12), (0.02, 0, 0.24), bevel=0.04)
    guard.horn((0.26, 0, 0.24), (1, 0, 0.35), 0.28, 0.07, curve=(0, 0, 0.12), segments=6, steps=4)
    guard.horn((-0.24, 0, 0.24), (-1, 0, -0.45), 0.26, 0.07, curve=(0, 0, -0.1), segments=6, steps=4)
    guard.lathe([(0.0, 0.0), (0.09, 0.03), (0.11, 0.1), (0.07, 0.17), (0.0, 0.2)], (0, 0, -0.68), segments=8)
    grip = m.part("SwordGrip", "DarkLeather", "Leather", bone=bone)
    grip.cylinder(0.065, 0.075, (0, 0, -0.52), (0, 0, 0.19), segments=8)
    for i in range(4):
        grip.torus(0.073, 0.02, (0, 0, -0.42 + i * 0.17), r=(8, 0, 0), segments=8, sides=3)
    to_world([blade, fuller, guard, grip], M)


def _rot_basis(X, Y, Z):
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2] = X[i], Y[i], Z[i]
    return m


def crossbow(m, bone, M):
    """Crossbow held by the fore-stock like a sword grip. Weapon space: X up, Y right, Z forward, hand at 0."""
    wood = m.part("CrossbowStock", "Wood", "Wood", bone=bone, sharp=40)
    wood.box((0.24, 0.21, 1.15), (0.06, 0, 0.82), bevel=0.06)  # tiller in front of the hand
    wood.cylinder(0.075, 0.075, (0.0, 0, -0.3), (0.0, 0, 0.32), segments=8)  # fore-grip in the fist
    sweep(wood, [(0.02, 0, -0.22), (-0.04, 0, -0.62), (-0.16, 0, -1.08)],
          [(0.09, 0.11, 0.12), (0.1, 0.11, 0.19), (0.095, 0.11, 0.25)], n=8, side=(0, 1, 0), ends=False)
    metal = m.part("CrossbowMetal", "DarkSteel", "Metal", bone=bone, sharp=35)
    for s in (-1, 1):
        pts = [(0.12, s * 0.08, 1.3), (0.14, s * 0.48, 1.27), (0.14, s * 0.86, 1.14), (0.12, s * 1.15, 0.9),
               (0.11, s * 1.24, 0.98)]
        metal.tube(pts, [0.075, 0.065, 0.05, 0.035, 0.03], segments=6)
        metal.ball(0.045, pts[-1], segments=6, rings=4)
    metal.torus(0.17, 0.032, (0.08, 0, 1.6), r=(0, 90, 0), segments=12, sides=5)  # stirrup
    metal.box((0.3, 0.3, 0.24), (0.1, 0, 1.3), bevel=0.05)
    metal.box((0.14, 0.24, 0.18), (0.2, 0, 0.42), bevel=0.04)  # nut housing
    metal.tube([(0.0, 0, 0.35), (-0.16, 0, 0.3), (-0.26, 0, 0.16)], 0.028, segments=5)  # trigger lever
    for zz in (0.32, 0.9):
        metal.box((0.29, 0.25, 0.07), (0.06, 0, zz), bevel=0.02)
    metal.box((0.22, 0.24, 0.06), (-0.16, 0, -1.08), bevel=0.02)  # butt plate
    rivets(metal, [(0.17, s * 0.11, z) for s in (-1, 1) for z in (0.55, 1.1)], 0.028)
    string = m.part("CrossbowString", "Cloth", "Fabric", bone=bone)
    string.tube([(0.11, -1.22, 0.96), (0.25, 0, 0.42), (0.11, 1.22, 0.96)], 0.018, segments=4)
    bolt = m.part("CrossbowBolt", "LightWood", "Wood", bone=bone)
    bolt.cylinder(0.03, 0.03, (0.24, 0, 0.44), (0.24, 0, 1.7), segments=6)
    for k in (-1, 1):
        bolt.plate([(0, 0), (0.09, 0.03), (0.09, 0.18), (0, 0.24)], 0.014, at=(0.24, 0, 0.46),
                   r=(0, 0, 90 + k * 45))
    tip = m.part("CrossbowBoltTip", "Steel", "Metal", bone=bone, sharp=30)
    tip.horn((0.24, 0, 1.66), (0, 0, 1), 0.26, 0.065, segments=4, steps=2)
    to_world([wood, metal, string, bolt, tip], M)


def bandit(name="Bandit", archer=False):
    lvl = 13 if archer else 12
    m = G.Model(name, "Enemy", rig="Biped", hip=2.62,
                meta={"Level": lvl, "Role": "Ranged" if archer else "Melee"})
    leather, dleather = "Leather", "DarkLeather"
    cloak_c = (104, 94, 82) if not archer else (122, 100, 70)
    scarf_c = (170, 38, 48) if not archer else (34, 138, 128)
    pants_c = (70, 72, 88) if not archer else (92, 80, 70)
    linen = (180, 164, 132)
    skin = (214, 164, 126)
    metal = "Bronze"
    GL = 0.64  # glove length

    m.bone("Hips", (0, 0, 2.62))
    m.bone("Torso", (0, 0, 3.05))
    m.bone("Head", (0, 0.0, 4.32))
    if not archer:
        m.bone("Cape", (0, -0.3, 4.12))
    sh = {s: V(s * 0.74, -0.02, 4.0) for s in (-1, 1)}
    el = {s: V(s * 0.9, -0.06, 3.22) for s in (-1, 1)}
    wr = {-1: V(-0.96, 0.02, 2.47), 1: V(0.95, 0.24, 2.5)}
    hp = {s: V(s * 0.31, 0, 2.62) for s in (-1, 1)}
    kn = {s: V(s * 0.34, 0.06, 1.47) for s in (-1, 1)}
    an = {s: V(s * 0.36, 0.0, 0.42) for s in (-1, 1)}
    for s, n in ((-1, "Left"), (1, "Right")):
        m.bone(f"{n}Arm", sh[s])
        m.bone(f"{n}Forearm", el[s])
        m.bone(f"{n}Leg", hp[s])
        m.bone(f"{n}Shin", kn[s])

    # ---- Hips: trouser seat, belts, leather tassets, pouches, dagger
    hips = m.part("Pants", pants_c, "Fabric", bone="Hips")
    loft_body(hips, BANDIT_HIPS, n=14)
    beltp = m.part("Belt", dleather, "Leather", bone="Hips")
    belt(beltp, BANDIT_HIPS, 2.96, 0.17, 0.05, off=0.0, n=20)
    tas = m.part("Tassets", leather, "Leather", bone="Hips", sharp=50)
    for a0, a1 in ((97, 128), (52, 83), (155, 200), (-20, 25)):
        drape(tas, [(2.9, 0.5, 0.35, 0, 0.0, a0, a1), (2.55, 0.55, 0.39, 0, 0.0, a0, a1),
                    (2.2, 0.6, 0.44, 0, 0.0, a0, a1)], n=5, thick=0.045)
    hm = m.part("HipMetal", metal, "Metal", bone="Hips", sharp=35)
    q, nr = surf(BANDIT_HIPS, 2.96, 90, 0.05)
    hm.box((0.24, 0.05, 0.2), q, bevel=0.03)
    hm.box((0.12, 0.07, 0.09), q + V(0, 0.015, 0), bevel=0.02)
    for a in (64, 71, 106, 113):
        qq, _ = surf(BANDIT_HIPS, 2.84, a, 0.075)
        hm.ball(0.028, qq, segments=6, rings=4)
    pouch = m.part("Pouches", (140, 96, 60), "Leather", bone="Hips", sharp=45)
    flap = beltp
    for a, w in ((32, 0.22), (-25, 0.2), (232, 0.2)):
        q, nr = surf(BANDIT_HIPS, 2.86, a, 0.1)
        rz = math.degrees(math.atan2(nr.y, nr.x)) - 90
        pouch.box((w, 0.16, 0.24), q, r=(0, 0, rz), bevel=0.05, segments=1)
        flap.box((w + 0.03, 0.18, 0.09), q + V(0, 0, 0.1) + nr * 0.01, r=(0, 0, rz), bevel=0.03, segments=1)
        hm.ball(0.03, q + nr * 0.1 + V(0, 0, 0.06), segments=6, rings=4)
    dg = beltp
    base, nr = surf(BANDIT_HIPS, 2.8, 200, 0.14)
    ddir = V(-0.2, -0.45, -1).normalized()
    sweep(dg, [base, base + ddir * 0.55, base + ddir * 0.85], [(0.085, 0.04), (0.07, 0.035), (0.02, 0.02)], n=6,
          side=V(0.9, -0.4, 0), ends=False)
    hm.box((0.3, 0.08, 0.06), base - ddir * 0.03, r=G.aim(ddir, 25), bevel=0.02)
    dh = m.part("DaggerHandle", "DarkWood", "Wood", bone="Hips")
    dh.cylinder(0.04, 0.045, base - ddir * 0.05, base - ddir * 0.36, segments=6)
    hm.ball(0.06, base - ddir * 0.4, segments=6, rings=4)

    # ---- Torso: leather jerkin, chest plate, bands, bandolier, mantle
    tor = m.part("Jerkin", leather, "Leather", bone="Torso")
    loft_body(tor, BANDIT_TORSO, n=18)
    neck = m.part("Neck", skin, bone="Torso")
    neck.cylinder(0.15, 0.14, (0, 0.0, 4.1), (0, 0.04, 4.55), segments=10)
    chest = m.part("ChestPlate", dleather, "Leather", bone="Torso", sharp=60)
    vs = chest.ball((0.55, 0.42, 0.42), (0, 0.0, 3.68), segments=14, rings=8)
    shell(chest, vs, [((0, 0.05, 0), (0, -1, 0)), ((0, 0, 4.02), (0, 0, 1)), ((0, 0, 3.38), (0, 0, -1))], 0.045)
    for z in (3.12, 3.27):
        belt(chest, BANDIT_TORSO, z, 0.1, 0.04, off=0.0, n=18)
    tm = m.part("TorsoMetal", metal, "Metal", bone="Torso", sharp=35)
    if not archer:
        surface_strap(chest, BANDIT_TORSO, [(4.16, 60), (4.0, 85), (3.75, 112), (3.45, 140), (3.15, 170),
                                            (2.98, 200), (3.1, 235), (3.4, 265), (3.75, 295), (4.05, 320),
                                            (4.18, 345), (4.2, 20), (4.16, 60)], 0.13, 0.04, off=0.03)
        q, nr = surf(BANDIT_TORSO, 3.6, 125, 0.09)
        tm.box((0.16, 0.06, 0.16), q, r=(0, 0, 35), bevel=0.03)
        for z, a in ((3.95, 86), (3.3, 152)):
            qq, nn = surf(BANDIT_TORSO, z, a, 0.08)
            tm.ball(0.035, qq, segments=6, rings=4)
        for z, a in ((3.82, 103), (3.66, 117)):
            qq, nn = surf(BANDIT_TORSO, z, a, 0.08)
            tm.box((0.05, 0.03, 0.24), qq + V(0, 0, 0.05),
                   r=(0, -35, math.degrees(math.atan2(nn.y, nn.x)) - 90), bevel=0.01)
    if archer:
        mant = m.part("Mantle", cloak_c, "Fabric", bone="Torso")

        def mantle_hem(a):
            s = math.sin(a)
            return -0.34 * max(0.0, s) ** 6 - 0.2 * max(0.0, -s) ** 2 + 0.06

        skirt(mant, [(4.47, 0.26, 0.22, 0, -0.02), (4.42, 0.4, 0.3, 0, -0.025), (4.34, 0.58, 0.39, 0, -0.03),
                     (4.24, 0.78, 0.49, 0, -0.04), (4.12, 0.92, 0.57, 0, -0.05), (4.0, 1.0, 0.62, 0, -0.05),
                     (3.9, 1.03, 0.65, 0, -0.05)],
              n=30, folds=0.04, nfolds=10, hem=0.13, seed=3, hemfn=mantle_hem)
        tm.ball((0.12, 0.05, 0.12), (0.0, 0.64, 4.0), segments=8, rings=6)  # clasp
        tm.ball(0.05, (0.0, 0.69, 4.0), segments=6, rings=4)

    # ---- Head: face, eyes, mask, hood (with a dark lining so it reads as a hood)
    hc = V(0, 0.06, 4.84)
    face = m.part("Face", skin, bone="Head")
    face.ball((0.33, 0.36, 0.41), hc, segments=12, rings=9)
    face.ball((0.26, 0.3, 0.24), hc + V(0, 0.06, -0.2), segments=10, rings=6)
    face.ball((0.06, 0.07, 0.09), hc + V(0, 0.36, -0.02), segments=8, rings=5)  # nose bridge
    whites = m.part("EyeWhites", "Eye", bone="Head")
    ey = hc + V(0, 0.315, 0.06)
    eye_whites(whites, [ey + V(0.13, 0, 0), ey + V(-0.13, 0, 0)], 0.075, squint=0.55, turn=16)
    dark = m.part("Brows", (52, 36, 30), bone="Head")
    for s in (-1, 1):
        dark.ball((0.036, 0.03, 0.04), ey + V(s * 0.125, 0.04, -0.003), segments=6, rings=4)
        dark.box((0.17, 0.06, 0.05), ey + V(s * 0.13, 0.02, 0.085), r=(0, -s * 16, -s * 12), bevel=0.02,
                 segments=1)
    mask = m.part("Mask", scarf_c, "Fabric", bone="Head")
    mask.ball((0.35, 0.385, 0.25), hc + V(0, 0.02, -0.2), segments=16, rings=10)
    mask.plate([(-0.26, 0.0), (0.26, 0.0), (0.06, -0.34), (0.0, -0.4), (-0.06, -0.34)], 0.05,
               at=hc + V(0, 0.3, -0.33), r=(-12, 0, 0))
    hood = m.part("Hood", cloak_c, "Fabric", bone="Head")
    lining = m.part("HoodLining", G.shade(cloak_c, 0.45), "Fabric", bone="Head")
    hcc = hc + V(0, -0.04, 0.07)
    hr = V(0.53, 0.56, 0.58)

    def hood_shape(vs, k):
        for v in vs:
            d = v.co - hcc
            back = max(0.0, -d.y / hr.y)
            up = max(0.0, d.z / hr.z)
            v.co.y -= 0.36 * k * back ** 2 * (0.3 + up)
            v.co.z += 0.14 * k * back ** 2 * up
            v.co.x *= 1.0 + 0.12 * max(0.0, -d.z / hr.z)  # flares out over the shoulders

    vs = hood.ball(tuple(hr), hcc, segments=16, rings=11)
    hood_shape(vs, 1.0)
    shell(hood, vs, [(hc + V(0, 0.33, 0.0), (0, 1, -0.5)), (hc + V(0, 0, -0.5), (0, 0, -1))], 0.05)
    # the hood's point droops down the back
    sweep(hood, [hcc + V(0, -0.3, 0.28), hcc + V(0, -0.68, 0.16), hcc + V(0, -0.9, -0.1),
                 hcc + V(0, -0.96, -0.42)], [(0.3, 0.22), (0.21, 0.15), (0.11, 0.08), (0.02, 0.02)], n=10,
          side=(1, 0, 0), ends=False)
    vs = lining.ball(tuple(hr - V(0.07, 0.07, 0.07)), hcc, segments=12, rings=8)
    hood_shape(vs, 0.9)
    shell(lining, vs, [(hc + V(0, 0.24, 0.0), (0, 1, -0.5)), (hc + V(0, 0, -0.45), (0, 0, -1))], 0.02)

    # ---- Long cloak over the shoulders for the swordsman; quiver of bolts for the archer
    if not archer:
        cape = m.part("Cloak", cloak_c, "Fabric", bone="Cape")
        drape(cape, [(4.38, 0.38, 0.29, 0, -0.04, 15, -195), (4.3, 0.6, 0.38, 0, -0.05, 12, -192),
                     (4.18, 0.8, 0.47, 0, -0.07, 6, -186), (3.95, 0.9, 0.53, 0, -0.1, -6, -174),
                     (3.6, 0.88, 0.53, 0, -0.12, -18, -162), (3.1, 0.85, 0.54, 0, -0.15, -24, -156),
                     (2.5, 0.85, 0.56, 0, -0.18, -26, -154), (1.9, 0.87, 0.59, 0, -0.21, -28, -152),
                     (1.4, 0.9, 0.62, 0, -0.24, -29, -151), (1.05, 0.92, 0.64, 0, -0.26, -30, -150)],
              n=23, thick=0.05, folds=0.08, nfolds=3.5, hem=0.16, seed=5)
        for s in (-1, 1):
            tm.ball((0.1, 0.05, 0.1), (s * 0.38, 0.3, 4.2), r=(0, 0, s * -30), segments=8, rings=6)
        chest.tube([(-0.38, 0.3, 4.2), (-0.15, 0.4, 4.08), (0.15, 0.4, 4.08), (0.38, 0.3, 4.2)], 0.025,
                   segments=5)
    else:
        qv = m.part("Quiver", leather, "Leather", bone="Torso", sharp=40)
        qa, qb = V(0.3, -0.5, 2.95), V(-0.3, -0.55, 4.35)
        qd = (qb - qa).normalized()
        sweep(qv, [qa, lerpv(qa, qb, 0.5), qb], [(0.17, 0.12), (0.18, 0.13), (0.2, 0.14)], n=10,
              side=V(1, 0, 0.4), ends=False)
        trim = m.part("QuiverTrim", dleather, "Leather", bone="Torso")
        for t in (0.08, 0.55, 0.97):
            trim.torus(0.19, 0.03, lerpv(qa, qb, t), r=G.aim(qd), segments=12, sides=4)
        surface_strap(trim, BANDIT_TORSO, [(4.18, 300), (4.05, 330), (3.8, 0), (3.6, 30), (3.35, 60), (3.12, 85),
                                           (3.0, 110)], 0.1, 0.035, off=0.04)
        bolts = m.part("QuiverBolts", "LightWood", "Wood", bone="Torso")
        fl = m.part("Fletching", scarf_c, "Fabric", bone="Torso")
        rng = random.Random(4)
        for i in range(5):
            off = V(rng.uniform(-0.08, 0.08), rng.uniform(-0.05, 0.05), 0)
            b0 = qb - qd * 0.3 + off
            b1 = qb + qd * rng.uniform(0.34, 0.5) + off
            bolts.cylinder(0.026, 0.026, b0, b1, segments=5)
            for k in range(3):
                ang = k * 120 + i * 20
                dv = V(math.cos(math.radians(ang)), 0, math.sin(math.radians(ang)))
                dv = (dv - qd * dv.dot(qd)).normalized()
                fl.plate([(0, 0), (0.1, 0.04), (0.1, 0.22), (0, 0.27)], 0.014, at=b1 - qd * 0.3,
                         r=_rot_basis(dv, qd.cross(dv), qd))

    # ---- Arms: sleeves, bracers, gloves
    fwd = V(0, 1, 0.32)
    grip = None
    for s, n in ((-1, "Left"), (1, "Right")):
        up = m.part(f"{n}Sleeve", linen, "Fabric", bone=f"{n}Arm")
        sweep(up, [sh[s] + V(0, 0, 0.03), lerpv(sh[s], el[s], 0.3), lerpv(sh[s], el[s], 0.7), el[s]],
              [0.22, 0.215, 0.2, 0.17], n=10)
        up.ball(0.245, sh[s] + V(s * 0.02, 0, -0.04), segments=10, rings=7)
        fa = m.part(f"{n}Bracer", leather, "Leather", bone=f"{n}Forearm", sharp=50)
        d = (wr[s] - el[s]).normalized()
        sweep(fa, [el[s] + d * 0.2, lerpv(el[s], wr[s], 0.5), wr[s] - d * 0.04],
              [(0.18, 0.17), (0.175, 0.165), (0.15, 0.14)], n=12, ends=False)
        cuff = m.part(f"{n}Cuff", linen, "Fabric", bone=f"{n}Forearm")
        sweep(cuff, [el[s] - d * 0.02, el[s] + d * 0.22], [0.175, 0.185], n=12, ends=True)
        glove = m.part(f"{n}Glove", dleather, "Leather", bone=f"{n}Forearm")
        sweep(glove, [wr[s] - d * 0.16, wr[s] + d * 0.03], [0.165, 0.15], n=10, ends=False)
        for t in (0.42, 0.75):
            glove.torus(0.175, 0.024, lerpv(el[s], wr[s], t), r=G.aim(d), segments=10, sides=4)
        if s < 0:
            hand(glove, wr[s], d + V(0, 0.05, 0), V(0, 1, 0), s, GL, curl=(20, 25, 18))
        else:
            grip = hand(glove, wr[s], d, perp(fwd, d), s, GL, fist=True)
    if not archer:
        pa = m.part("Pauldron", dleather, "Leather", bone="LeftArm", sharp=55)
        pb = m.part("PauldronLight", leather, "Leather", bone="LeftArm", sharp=55)
        for i, (dz, sc) in enumerate(((0.14, 1.0), (-0.04, 0.92), (-0.2, 0.84))):
            tgt = pa if i % 2 == 0 else pb
            c = sh[-1] + V(-0.1, 0, dz)
            vs = tgt.ball((0.33 * sc, 0.34 * sc, 0.3 * sc), c, segments=14, rings=8)
            shell(tgt, vs, [(c - V(0, 0, 0.03), (0.5, 0, -1))], 0.04)
        pm = m.part("PauldronStuds", metal, "Metal", bone="LeftArm")
        rivets(pm, [sh[-1] + V(-0.3, 0.12, 0.34), sh[-1] + V(-0.3, -0.12, 0.34), sh[-1] + V(-0.38, 0, 0.27)],
               0.035)

    # ---- Legs: trousers, knee wraps, boots
    for s, n in ((-1, "Left"), (1, "Right")):
        th = m.part(f"{n}Thigh", pants_c, "Fabric", bone=f"{n}Leg")
        sweep(th, [hp[s] + V(0, 0, 0.1), lerpv(hp[s], kn[s], 0.4), lerpv(hp[s], kn[s], 0.75), kn[s]],
              [0.27, 0.26, 0.23, 0.2], n=10)
        sh_ = m.part(f"{n}Shin", pants_c, "Fabric", bone=f"{n}Shin")
        sweep(sh_, [kn[s], lerpv(kn[s], an[s], 0.45)], [0.2, 0.185], n=12)
        bt = m.part(f"{n}Boot", leather, "Leather", bone=f"{n}Shin", sharp=70)
        boot(bt, an[s], L=0.98, W=0.38, H=0.37, heel=0.27, n=14, toe_h=0.6)
        sweep(bt, [an[s] + V(0, -0.04, -0.12), an[s] + V(0, -0.01, 0.25), an[s] + V(0, 0.01, 0.5),
                   an[s] + V(0, 0.03, 0.74)], [0.17, 0.19, 0.19, 0.205], n=12, ends=False)
        bd = m.part(f"{n}BootTrim", dleather, "Leather", bone=f"{n}Shin", sharp=45)
        sole(bd, an[s], L=0.98, W=0.38, heel=0.27, h=0.09, n=14)
        sweep(bd, [an[s] + V(0, 0.02, 0.68), an[s] + V(0, 0.03, 0.88)], [0.235, 0.25], n=12, ends=False)
        bd.torus(0.2, 0.03, an[s] + V(0, 0.0, 0.3), segments=10, sides=4)
        bd.box((0.12, 0.06, 0.1), an[s] + V(s * 0.17, 0.08, 0.3), r=(0, 0, s * 30), bevel=0.02, segments=1)
        bd.torus(0.205, 0.03, kn[s] + V(0, -0.02, -0.12), segments=10, sides=4)
        bd.torus(0.21, 0.03, kn[s] + V(0, -0.02, 0.07), segments=10, sides=4)

    # ---- Weapon in the right fist
    d = (wr[1] - el[1]).normalized()
    wdir = perp(fwd, d)
    if not archer:
        curved_sword(m, "RightForearm", wmat(grip + wdir * 0.15, wdir, edge_hint=(0, 0.3, -1)))
    else:
        crossbow(m, "RightForearm", wmat(grip, wdir, edge_hint=(0, 0, 1)))
    return m


# ====================================================================================================================
# Troll
# ====================================================================================================================


def tree_club(m, bone, M):
    """A ripped-up young tree: thin end in the fist, a knotted trunk and a flared root ball with broken roots."""
    bark = m.part("ClubBark", (100, 72, 50), "Wood", bone=bone, sharp=60)
    pts = [V(0, 0, -0.85), V(0.02, 0, 0.0), V(0.0, 0.02, 1.3), V(-0.07, 0, 2.6), V(-0.03, 0.05, 3.8),
           V(0.04, 0, 4.8), V(0.06, 0, 5.6), V(0.02, 0, 6.3), V(0.0, 0, 6.75)]
    rads = [0.21, 0.24, 0.31, 0.38, 0.45, 0.55, 0.72, 0.78, 0.55]
    vs = sweep(bark, pts, rads, n=12, ends=True)
    rng = random.Random(7)
    for v in vs:  # bark ridges along the trunk
        a = math.atan2(v.co.y, v.co.x)
        v.co.x += math.cos(a) * 0.035 * math.sin(a * 5 + v.co.z * 0.6)
        v.co.y += math.sin(a) * 0.035 * math.sin(a * 5 + v.co.z * 0.6)
    bark.jitter(vs, 0.025, seed=11)
    for i in range(5):  # thick roots flaring back from the head
        a = math.radians(i * 72 + rng.uniform(-12, 12))
        d = V(math.cos(a), math.sin(a), 0)
        z0 = rng.uniform(5.9, 6.4)
        rp = [d * 0.45 + V(0, 0, z0), d * 0.85 + V(0, 0, z0 - 0.15), d * 1.05 + V(0, 0, z0 - 0.55),
              d * 1.0 + V(0, 0, z0 - 0.85)]
        bark.tube(rp, [0.3, 0.25, 0.18, 0.13], segments=7)
    for z, a in ((2.0, 40), (3.5, 210)):  # broken branch stubs
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.6).normalized()
        bark.tube([V(0, 0, z) + d * 0.15, V(0, 0, z) + d * 0.5, V(0, 0, z) + d * 0.72], [0.15, 0.12, 0.1], segments=7)
    wood = m.part("ClubWood", (186, 146, 98), "Wood", bone=bone)
    for z, a in ((2.0, 40), (3.5, 210)):  # pale broken ends
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.6).normalized()
        wood.cylinder(0.09, 0.07, V(0, 0, z) + d * 0.7, V(0, 0, z) + d * 0.76, segments=7)
    for i in range(5):
        a = math.radians(i * 72)
        wood.ball((0.12, 0.12, 0.05), V(math.cos(a), math.sin(a), 0) * 1.0 + V(0, 0, 5.4), segments=6, rings=4)
    wood.lathe([(0.56, 0.0), (0.42, 0.04), (0.22, 0.09), (0.0, 0.1)], a=(0, 0, 6.72), segments=10)  # torn top
    wood.box((0.3, 0.12, 0.7), (0.3, 0.0, 4.2), r=(0, 12, 0), bevel=0.04, segments=1)  # peeled bark scar
    moss = m.part("ClubMoss", (112, 152, 72), "Grass", bone=bone)
    for z, a, r in ((5.3, 120, 0.34), (5.8, 300, 0.36), (4.5, 60, 0.26), (6.4, 200, 0.3)):
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        rr = 0.62 + (z - 4.5) * 0.12
        for k in range(3):
            o = V(rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), rng.uniform(-0.2, 0.2))
            moss.ico((r * (1 - k * 0.25), r * (1 - k * 0.25), r * 0.45), V(0, 0, z) + d * rr + o, r=G.aim(d),
                     subdivisions=1)
    wrap = m.part("ClubWrap", (186, 160, 112), "Fabric", bone=bone)
    for i in range(3):
        wrap.torus(0.25 + i * 0.01, 0.05, (0.0, 0, -0.4 + i * 0.28), r=(10, 0, 0), segments=10, sides=4)
    to_world([bark, wood, moss, wrap], M)


def moss_clump(p, at, nrm, r, rng):
    nrm = V(nrm).normalized()
    p.ico((r, r, r * 0.5), at, r=G.aim(nrm), subdivisions=1)
    side = nrm.cross(V(0.3, 0.2, 1)).normalized()
    up2 = nrm.cross(side)
    for k in range(3):
        a = k * 2.1 + rng.uniform(0, 1)
        o = (side * math.cos(a) + up2 * math.sin(a)) * r * 0.8
        rr = r * rng.uniform(0.45, 0.65)
        p.ico((rr, rr, rr * 0.6), at + o + nrm * r * 0.1, r=G.aim(nrm), subdivisions=1)


def troll():
    m = G.Model("Troll", "Enemy", rig="Biped", hip=4.4, meta={"Level": 18, "Role": "Bruiser"})
    skin = (136, 152, 116)
    belly = (168, 170, 134)
    wart_c = (112, 122, 90)
    hide = (118, 86, 60)
    moss_c = (112, 152, 72)
    m.bone("Hips", (0, -0.1, 4.4))
    m.bone("Torso", (0, -0.1, 5.0))
    m.bone("Head", (0, 3.0, 8.8))
    m.bone("Jaw", (0, 3.45, 8.3))
    sh = {s: V(s * 1.95, 1.75, 8.2) for s in (-1, 1)}
    el = {s: V(s * 2.5, 1.55, 5.75) for s in (-1, 1)}
    wr = {-1: V(-2.6, 2.0, 3.6), 1: V(2.55, 2.65, 3.72)}
    hp = {s: V(s * 1.05, -0.15, 4.3) for s in (-1, 1)}
    kn = {s: V(s * 1.28, 0.4, 2.5) for s in (-1, 1)}
    an = {s: V(s * 1.18, 0.05, 0.85) for s in (-1, 1)}
    for s, n in ((-1, "Left"), (1, "Right")):
        m.bone(f"{n}Arm", sh[s])
        m.bone(f"{n}Forearm", el[s])
        m.bone(f"{n}Leg", hp[s])
        m.bone(f"{n}Shin", kn[s])

    # ---- Torso: hunched forward, pot belly, a hump of muscle over the shoulders
    spine = [V(0, -0.3, 4.75), V(0, 0.1, 5.85), V(0, 0.75, 6.95), V(0, 1.5, 7.85), V(0, 2.3, 8.45),
             V(0, 3.0, 8.7)]
    srad = [(1.38, 1.12, 1.0), (1.58, 1.5, 1.12), (1.82, 1.36, 1.36), (2.0, 1.1, 1.62), (1.66, 0.95, 1.42),
            (0.92, 0.72, 0.72)]
    body = m.part("Body", skin, bone="Torso")
    sweep(body, spine, srad, n=16)
    surf_t = sweep_surface(spine, srad)
    for s in (-1, 1):  # pecs, traps and shoulder muscle
        q, nr = surf_t(0.5, 90 - s * 35)
        body.ball((0.85, 0.62, 0.45), q - nr * 0.2, r=G.aim(nr), segments=12, rings=8)
        body.ball((1.0, 0.95, 1.0), sh[s] + V(-s * 0.2, -0.1, 0.45), segments=12, rings=8)
        q, nr = surf_t(0.78, 270 - s * 50)
        body.ball((0.8, 0.7, 0.5), q - nr * 0.25, r=G.aim(nr), segments=10, rings=7)
    bel = m.part("Belly", belly, bone="Torso")
    q, nr = surf_t(0.2, 90)
    bel.ball((1.15, 1.2, 0.5), q - nr * 0.26, r=G.aim(nr), segments=14, rings=9)
    q, nr = surf_t(0.48, 90)
    bel.ball((1.0, 0.7, 0.3), q - nr * 0.16, r=G.aim(nr), segments=12, rings=7)
    wt = m.part("Warts", wart_c, bone="Torso")
    warts(wt, surf_t, 18, 0.14, 3, u=(0.15, 0.85))
    for i in range(6):  # knobbly spine down the back
        q, nr = surf_t(0.12 + i * 0.1, 270)
        body.ball((0.2, 0.26, 0.14), q - nr * 0.04, r=G.aim(nr), segments=8, rings=5)

    # moss and mushrooms growing on the hump and shoulders
    moss = m.part("ShoulderMoss", moss_c, "Grass", bone="Torso")
    rng = random.Random(21)
    spots_on = []
    for u, a, r in ((0.72, 270, 0.6), (0.82, 235, 0.55), (0.8, 305, 0.55), (0.62, 250, 0.45), (0.64, 292, 0.45),
                    (0.68, 200, 0.42), (0.7, 340, 0.42), (0.9, 270, 0.42)):
        q, nr = surf_t(u, a)
        moss_clump(moss, q + nr * 0.05, nr, r, rng)
        spots_on.append((q, nr, r))
    for s in (-1, 1):
        moss_clump(moss, sh[s] + V(s * 0.1, -0.2, 1.4), V(s * 0.4, -0.1, 1), 0.45, rng)
    stem = m.part("MushroomStems", (232, 220, 190), bone="Torso")
    caps = m.part("MushroomCaps", (210, 84, 50), bone="Torso")
    dots = m.part("MushroomSpots", (250, 238, 214), bone="Torso")
    for (q, nr, r), h, cr in zip([spots_on[i] for i in (0, 1, 2, 5, 6, 7)], (0.55, 0.4, 0.5, 0.35, 0.42, 0.32),
                                 (0.3, 0.22, 0.27, 0.2, 0.24, 0.18)):
        up = (nr + V(0, 0, 1.2)).normalized()
        base = q + nr * r * 0.25
        mushroom(stem, caps, base, up, h, cr)
        top = base + up * h
        for a in (40, 220):
            side = up.cross(V(1, 0, 0)).normalized()
            d = (side * math.cos(math.radians(a)) + up.cross(side) * math.sin(math.radians(a))) * 0.7 + up * 0.6
            dots.ico(cr * 0.15, top + d.normalized() * cr * 0.62, subdivisions=0)
    mushroom(stem, caps, sh[1] + V(0.2, -0.1, 1.45), V(0.3, 0, 1), 0.32, 0.18)

    # ---- Hips: hide loincloth on a rope belt with bone trinkets
    hips = m.part("Hips", skin, bone="Hips")
    loft_body(hips, [(3.7, 1.0, 0.75, 0.7, -0.1), (4.1, 1.35, 0.95, 0.9, -0.1), (4.6, 1.4, 1.02, 0.94, -0.1),
                     (5.2, 1.36, 1.05, 0.95, -0.08)], n=16)
    cloth = m.part("Loincloth", hide, "Leather", bone="Hips", sharp=60)
    drape(cloth, [(4.85, 1.46, 1.12, 0, -0.08, 58, 122), (4.0, 1.54, 1.24, 0, -0.08, 62, 118),
                  (3.0, 1.46, 1.32, 0, -0.08, 65, 115), (2.6, 1.42, 1.34, 0, -0.08, 67, 113)], n=9, thick=0.09,
          folds=0.04, nfolds=2, hem=0.24, seed=2)
    drape(cloth, [(4.85, 1.46, 1.02, 0, -0.12, 240, 300), (4.0, 1.54, 1.14, 0, -0.12, 242, 298),
                  (3.15, 1.5, 1.22, 0, -0.12, 244, 296)], n=9, thick=0.09, folds=0.04, nfolds=2, hem=0.24, seed=4)
    drape(cloth, [(4.85, 1.48, 1.07, 0, -0.1, 296, 424), (4.3, 1.56, 1.14, 0, -0.1, 296, 424),
                  (3.85, 1.6, 1.18, 0, -0.1, 296, 424)], n=19, thick=0.08, folds=0.05, nfolds=4, hem=0.16, seed=6)
    patch = m.part("HidePatches", G.shade(hide, 0.68), "Leather", bone="Hips")
    patch.plate([(-0.3, 0), (0.28, 0.05), (0.25, -0.5), (-0.26, -0.45)], 0.04, at=(0.12, 1.43, 3.75), r=(-5, 0, 8))
    for a in (100, 80):
        q = V(math.cos(math.radians(a)) * 1.5, -0.08 + math.sin(math.radians(a)) * 1.27, 4.25)
        patch.ball((0.05, 0.04, 0.05), q + V(0, 0.02, 0), segments=5, rings=3)
    rope = m.part("RopeBelt", (186, 160, 112), "Fabric", bone="Hips")
    rpts = body_ring(4.85, 1.52, 1.17, 1.1, -0.1, n=22)
    rope.tube(rpts + [rpts[0], rpts[1]], 0.1, segments=5)
    rope.tube([V(0.55, 1.14, 4.85), V(0.68, 1.24, 4.45), V(0.62, 1.22, 4.1)], 0.075, segments=5)
    rope.tube([V(-0.95, 0.9, 4.85), V(-0.98, 0.98, 4.4)], 0.05, segments=4)
    trink = m.part("Trinkets", "Bone", bone="Hips")
    for x, y, z in ((0.66, 1.26, 4.1), (-0.5, 1.12, 4.72), (-1.3, 0.62, 4.72)):
        trink.horn(V(x, y, z), (0, 0.25, -1), 0.5, 0.11, curve=(0.1, 0.12, 0), segments=6, steps=4)
    trink.ball((0.26, 0.22, 0.24), (-0.98, 1.02, 4.25), segments=10, rings=7)  # a small skull
    trink.ball((0.18, 0.12, 0.1), (-0.98, 1.12, 4.08), segments=8, rings=5)

    # ---- Head: low brow, tiny eyes, a huge drooping nose, big ears, tusked underbite
    hc = V(0, 3.65, 8.72)
    head = m.part("Head", skin, bone="Head")
    head.ball((0.92, 0.95, 0.8), hc, segments=14, rings=10)
    head.ball((0.98, 0.42, 0.3), hc + V(0, 0.62, 0.12), r=(10, 0, 0), segments=12, rings=7)  # brow ridge
    head.ball((0.78, 0.6, 0.48), hc + V(0, 0.5, -0.42), segments=12, rings=7)  # upper jaw / cheeks
    nose = [hc + V(0, 0.86, 0.02), hc + V(0, 1.2, -0.22), hc + V(0, 1.45, -0.58), hc + V(0, 1.55, -0.86)]
    sweep(head, nose, [(0.2, 0.2), (0.23, 0.23), (0.26, 0.27), (0.26, 0.26)], n=12, ends=False)
    head.ball((0.38, 0.36, 0.35), hc + V(0, 1.5, -0.92), segments=12, rings=9)  # bulb
    for s in (-1, 1):
        head.ball((0.21, 0.18, 0.18), hc + V(s * 0.23, 1.34, -1.05), segments=10, rings=6)  # nostril wings
        ear = head.horn(hc + V(s * 0.82, -0.05, 0.05), (s * 1.0, -0.35, 0.2), 1.15, 0.36,
                        curve=(0, -0.15, -0.4), segments=8, steps=6)
        for v in ear:
            v.co.y = hc.y - 0.05 + (v.co.y - (hc.y - 0.05)) * 0.4
    dark = m.part("Pupils", (30, 26, 28), bone="Head")
    for s in (-1, 1):
        dark.ball((0.08, 0.06, 0.05), hc + V(s * 0.17, 1.4, -1.2), segments=6, rings=4)
    hw = m.part("HeadWarts", wart_c, bone="Head")
    for q in (V(0.18, 1.66, -0.68), V(-0.24, 1.44, -0.4), V(0.32, 0.9, 0.42), V(-0.5, 0.6, 0.55), V(0.55, 0.3, 0.7),
              V(-0.64, 0.78, -0.22)):
        hw.ico(0.09, hc + q, subdivisions=1)
    eyes = m.part("Eyes", (255, 214, 60), "Neon", bone="Head")
    for s in (-1, 1):
        e = hc + V(s * 0.38, 0.84, -0.08)
        eyes.ball((0.12, 0.07, 0.09), e, r=(0, 0, -s * 20), segments=8, rings=6)
        dark.ball((0.04, 0.03, 0.055), e + V(0, 0.065, 0), segments=6, rings=4)
    hair = m.part("Hair", (78, 94, 60), bone="Head")
    for i, (x, a) in enumerate(((-0.3, -20), (-0.05, 5), (0.22, 25), (0.05, -40), (-0.22, 45), (0.3, -10))):
        hair.horn(hc + V(x, 0.1 - i * 0.14, 0.72), (math.sin(math.radians(a)) * 0.4, -0.75, 0.7), 0.7, 0.1,
                  curve=(0, -0.2, -0.25), segments=5, steps=4)
    mouth = m.part("Mouth", (70, 34, 38), bone="Head")
    mouth.ball((0.64, 0.36, 0.17), hc + V(0, 0.88, -0.74), segments=12, rings=6)
    jaw = m.part("JawSkin", skin, bone="Jaw")
    jc = hc + V(0, 0.68, -0.97)
    jaw.ball((0.9, 0.64, 0.44), jc, segments=14, rings=9)
    jaw.ball((0.44, 0.32, 0.27), jc + V(0, 0.44, -0.12), segments=10, rings=7)  # chin
    tusk = m.part("Tusks", (236, 224, 190), bone="Jaw", sharp=50)
    for s in (-1, 1):
        tusk.horn(jc + V(s * 0.5, 0.48, 0.15), (s * 0.15, 0.25, 1), 0.8, 0.17, curve=(s * 0.14, -0.1, 0),
                  segments=8, steps=5)
        for k in range(2):
            tusk.horn(jc + V(s * (0.12 + k * 0.16), 0.6, 0.25), (0, 0.1, 1), 0.17, 0.05, segments=5, steps=2)

    # ---- Arms: long, heavy forearms, huge clawed hands
    for s, n in ((-1, "Left"), (1, "Right")):
        up = m.part(f"{n}UpperArm", skin, bone=f"{n}Arm")
        sweep(up, [sh[s], lerpv(sh[s], el[s], 0.35), lerpv(sh[s], el[s], 0.7), el[s]], [0.66, 0.64, 0.56, 0.46],
              n=12)
        up.ball((0.45, 0.42, 0.62), lerpv(sh[s], el[s], 0.45) + V(0, 0.3, 0), segments=10, rings=7)  # bicep
        fa = m.part(f"{n}Forearm", skin, bone=f"{n}Forearm")
        d = (wr[s] - el[s]).normalized()
        sweep(fa, [el[s], lerpv(el[s], wr[s], 0.3), lerpv(el[s], wr[s], 0.65), wr[s]],
              [0.47, 0.64, 0.54, 0.4], n=10)
        nails = m.part(f"{n}Nails", (78, 66, 52), bone=f"{n}Forearm")
        if s < 0:
            hand(fa, wr[s] - d * 0.05, d + V(0, 0.08, 0), V(0, 1, 0), s, 1.5, curl=(25, 30, 22), fr=0.085,
                 nails=nails, claw=0.16, fingers=4, seg=5, palm_scale=1.1)
            fa.torus(0.44, 0.08, wr[s] - d * 0.3, r=G.aim(d), segments=12, sides=5)  # skin fold at the wrist
            shackle = m.part("Shackle", (96, 98, 108), "CorrodedMetal", bone="LeftForearm", sharp=40)
            c = lerpv(el[s], wr[s], 0.72)
            shackle.cylinder(0.56, 0.56, c - d * 0.16, c + d * 0.16, segments=12)
            for k in range(3):  # a broken chain
                link = c + V(-0.35, 0.25, -0.35 - k * 0.32)
                shackle.torus(0.15, 0.045, link, r=(0, 90 if k % 2 else 0, 20), segments=10, sides=4)
        else:
            grip = hand(fa, wr[s] - d * 0.05, d, perp(V(0, 1, 0.55), d), s, 1.5, fist=True, fr=0.085,
                        nails=nails, claw=0.12, fingers=4, seg=5, palm_scale=1.1)
            wdir = perp(V(0, 1, 0.55), d)
            tree_club(m, "RightForearm", wmat(grip, wdir, edge_hint=(0, 0, 1)))
            wrapp = m.part("ArmWrap", (186, 160, 112), "Fabric", bone="RightForearm")
            for t in (0.35, 0.47, 0.59):
                wrapp.torus(0.6 - t * 0.2, 0.06, lerpv(el[s], wr[s], t), r=G.aim(d, 10), segments=12, sides=4)

    # ---- Legs: thick, bowed, big three-toed feet
    for s, n in ((-1, "Left"), (1, "Right")):
        th = m.part(f"{n}Thigh", skin, bone=f"{n}Leg")
        sweep(th, [hp[s] + V(0, 0, 0.25), lerpv(hp[s], kn[s], 0.45) + V(s * 0.12, 0.05, 0), kn[s]],
              [0.82, 0.78, 0.56], n=12)
        shn = m.part(f"{n}ShinSkin", skin, bone=f"{n}Shin")
        sweep(shn, [kn[s], lerpv(kn[s], an[s], 0.35) + V(0, -0.15, 0), an[s] + V(0, 0, 0.1)],
              [(0.56, 0.5, 0.6), (0.6, 0.5, 0.68), (0.44, 0.42, 0.42)], n=10)
        foot = [an[s] + V(0, -0.5, -0.5), an[s] + V(0, 0.1, -0.52), an[s] + V(0, 0.75, -0.58)]
        sweep(shn, foot, [(0.52, 0.3), (0.64, 0.36), (0.62, 0.28)], n=10, side=(1, 0, 0))
        toenail = m.part(f"{n}Toenails", (78, 66, 52), bone=f"{n}Shin")
        for k, x in enumerate((-0.38, 0.0, 0.38)):
            base = an[s] + V(s * x * 0.9, 0.95, -0.58)
            shn.limb(base - V(0, 0.25, 0), base + V(s * x * 0.12, 0.27, -0.04), 0.21, 0.18, segments=7)
            toenail.ball((0.14, 0.1, 0.09), base + V(s * x * 0.12, 0.38, 0.03), r=(-20, 0, 0), segments=6, rings=4)
    return m


# ====================================================================================================================
# Demon
# ====================================================================================================================


def ell_pt(c, radii, lon, lat, off=0.0):
    """Point and normal on an ellipsoid: lon 0 = +X, 90 = +Y (front); lat 90 = top (degrees)."""
    rx, ry, rz = radii
    lo, la = math.radians(lon), math.radians(lat)
    d = V(math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))
    p = V(c) + V(d.x * rx, d.y * ry, d.z * rz)
    n = V(d.x / rx, d.y / ry, d.z / rz).normalized()
    return p + n * off, n


def crack(p, pts, r=0.035, seg=4):
    """A glowing crack: a thin zig-zag tube through pts (already on the surface)."""
    p.tube(pts, [r * (0.6 if i in (0, len(pts) - 1) else 1.0) for i in range(len(pts))], segments=seg)


def zigzag(a, b, n, amp, nrm, seed):
    """Points from a to b with sideways jitter (lightning / crack shape)."""
    rng = random.Random(seed)
    a, b = V(a), V(b)
    d = b - a
    side = d.cross(V(nrm)).normalized()
    pts = []
    for i in range(n + 1):
        t = i / n
        j = 0.0 if i in (0, n) else amp * (1 if i % 2 else -1) * rng.uniform(0.5, 1.0)
        pts.append(a + d * t + side * j)
    return pts


def ram_horn(p, side, root, R0=0.75, R1=0.28, turns=0.9, out=0.6, r0=0.3, steps=26, ridges=True):
    """A spiral ram horn: rises from root, curls back, down, forward and out beside the head."""
    root = V(root)
    centre = root - V(0, 0, R0)
    pts, rads = [], []
    for i in range(steps + 1):
        t = i / steps
        phi = t * turns * 2 * math.pi
        R = G.lerp(R0, R1, t)
        y = centre.y - R * math.sin(phi)
        z = centre.z + R * math.cos(phi)
        x = root.x + side * out * smoothstep(min(1.0, t * 1.6))
        pts.append(V(x, y, z))
        rr = r0 * (1 - t) ** 0.8 + 0.02
        if ridges and 0 < i < steps:
            rr *= 1.0 + (0.09 if i % 2 else -0.04)
        rads.append(rr)
    return p.tube(pts, rads, segments=10)


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def cleaver(m, bone, M):
    """Jagged black demon cleaver with glowing cracks. Weapon space (grip at 0, blade +Z, edge +X)."""
    blk = (40, 32, 40)
    blade = m.part("CleaverBlade", blk, "Metal", bone=bone, sharp=35)
    st = [(0.35, 0.13, 0.3, 0.0), (0.8, 0.17, 0.44, 0.02), (1.6, 0.2, 0.58, 0.06), (2.5, 0.22, 0.7, 0.1),
          (3.3, 0.22, 0.8, 0.12), (3.75, 0.2, 0.78, 0.12), (4.0, 0.06, 0.42, 0.22)]
    blade.blade(st, thickness=0.15, edge=0.28, single_edge=True)
    for z in (1.0, 1.7, 2.4, 3.1, 3.7):  # jagged teeth along the spine
        back = -0.2 + 0.1 * (z / 4.0) - 0.02
        blade.horn((back + 0.05, 0, z), (-1, 0, 0.75), 0.38, 0.1, segments=4, steps=2)
    for z, w in ((1.3, 0.1), (2.2, 0.13), (3.0, 0.11)):  # chipped notches in the edge
        x = 0.06 + 0.6 * (z / 3.3)
        blade.horn((x + 0.02, 0, z), (1, 0, -0.5), w * 1.6, w, segments=4, steps=1)
    guard = m.part("CleaverGuard", (24, 20, 26), "Metal", bone=bone, sharp=40)
    guard.box((0.7, 0.26, 0.2), (0.08, 0, 0.28), bevel=0.05, segments=1)
    for s in (-1, 1):
        guard.horn((s * 0.36 + 0.08, 0, 0.28), (s, 0, 0.9), 0.5, 0.1, curve=(-s * 0.15, 0, 0.1), segments=6, steps=4)
    guard.horn((0, 0, -0.78), (0, 0, -1), 0.4, 0.12, segments=6, steps=3)  # pommel spike
    guard.ball(0.13, (0, 0, -0.76), segments=8, rings=5)
    grip = m.part("CleaverGrip", (58, 34, 30), "Leather", bone=bone)
    grip.cylinder(0.085, 0.1, (0, 0, -0.72), (0, 0, 0.2), segments=8)
    for i in range(4):
        grip.torus(0.1, 0.022, (0, 0, -0.6 + i * 0.22), r=(10, 0, 0), segments=8, sides=3)
    glow = m.part("CleaverGlow", (255, 118, 36), "Neon", bone=bone, glow={"range": 8, "brightness": 1.2})
    for sy in (-1, 1):
        y = sy * 0.068
        crack(glow, zigzag((0.0, y, 0.55), (0.12, y, 3.7), 7, 0.1, (0, 1, 0), 3 + sy), r=0.028)
        crack(glow, zigzag((0.3, y, 2.0), (0.55, y, 2.6), 3, 0.06, (0, 1, 0), 9 + sy), r=0.022)
    to_world([blade, guard, grip, glow], M)


DEMON_TORSO = [
    (4.85, 0.72, 0.5, 0.48, 0.0),
    (5.3, 0.8, 0.56, 0.5, 0.0),
    (5.8, 1.0, 0.66, 0.55, 0.02),
    (6.3, 1.18, 0.74, 0.6, 0.04),
    (6.8, 1.32, 0.72, 0.64, 0.02),
    (7.2, 1.28, 0.62, 0.6, 0.0),
    (7.5, 0.9, 0.45, 0.46, -0.02),
    (7.72, 0.42, 0.34, 0.34, 0.04),
]


def demon():
    m = G.Model("Demon", "Enemy", rig="Biped", hip=4.55, meta={"Level": 19, "Rarity": "Rare", "Elite": True})
    skin = (150, 34, 38)
    dskin = G.shade(skin, 0.7)
    blk = (48, 40, 52)
    ember = (255, 118, 36)
    membrane = (86, 18, 26)
    m.bone("Hips", (0, 0, 4.55))
    m.bone("Torso", (0, 0, 5.0))
    m.bone("Head", (0, 0.12, 7.72))
    m.bone("Jaw", (0, 0.42, 8.12))
    m.bone("Tail", (0, -0.5, 4.45))
    sh = {s: V(s * 1.38, 0.0, 7.2) for s in (-1, 1)}
    el = {s: V(s * 1.68, -0.15, 5.65) for s in (-1, 1)}
    wr = {-1: V(-1.8, 0.1, 4.25), 1: V(1.76, 0.42, 4.3)}
    hp = {s: V(s * 0.72, 0.0, 4.5) for s in (-1, 1)}
    kn = {s: V(s * 0.82, 0.62, 3.05) for s in (-1, 1)}
    hk = {s: V(s * 0.8, -0.42, 1.42) for s in (-1, 1)}
    hf = {s: V(s * 0.8, 0.14, 0.0) for s in (-1, 1)}
    wing_root = {s: V(s * 0.42, -0.55, 6.95) for s in (-1, 1)}
    for s, n in ((-1, "Left"), (1, "Right")):
        m.bone(f"{n}Arm", sh[s])
        m.bone(f"{n}Forearm", el[s])
        m.bone(f"{n}Leg", hp[s])
        m.bone(f"{n}Shin", kn[s])
        m.bone(f"{n}Wing", wing_root[s])

    # ---- Torso: V-shaped, muscled, black carapace plates with glowing cracks
    tor = m.part("TorsoSkin", skin, bone="Torso")
    loft_body(tor, DEMON_TORSO, n=18)
    tor.limb((0, 0.04, 7.45), (0, 0.24, 8.0), 0.4, 0.34, segments=12)  # neck
    for s in (-1, 1):
        tor.ball((0.6, 0.45, 0.34), (s * 0.62, -0.18, 7.38), r=(0, s * -12, 0), segments=12, rings=7)  # traps
    plates = m.part("TorsoPlates", blk, "SmoothPlastic", bone="Torso", sharp=45)

    def plate_rows(rows, off=0.06):
        out = []
        for z, a0, a1 in rows:
            rx, rf, rb, cy = prof_at(DEMON_TORSO, z)
            out.append((z, rx + off, rf + off, 0.0, cy, a0, a1))
        return out

    # breastplate with a V-shaped lower edge, then two abdomen plates
    drape(plates, plate_rows([(7.38, -12, 192), (7.15, -8, 188), (6.9, 2, 178), (6.62, 18, 162), (6.4, 42, 138),
                              (6.22, 78, 102)]), n=21, thick=0.08)
    for z0, z1 in ((6.02, 5.84), (5.74, 5.56)):
        drape(plates, plate_rows([(z0, 38, 142), (z1, 42, 138)], 0.05), n=11, thick=0.07)
    for i in range(5):  # spine spikes
        z = 7.25 - i * 0.48
        q, nr = surf(DEMON_TORSO, z, 270, -0.04)
        plates.horn(q, (0, -1, 0.5 - i * 0.08), 0.62 - i * 0.06, 0.15, segments=6, steps=3)
    tglow = m.part("TorsoCracks", ember, "Neon", bone="Torso")

    def on_body(path, off=0.075):
        return [surf(DEMON_TORSO, z, a, off)[0] for z, a in path]

    for s in (-1, 1):
        c = 90 - s * 0  # centre front
        crack(tglow, on_body([(7.2, c - s * 18), (7.0, c - s * 30), (6.86, c - s * 24), (6.66, c - s * 40),
                              (6.5, c - s * 34), (6.36, c - s * 50)]), r=0.045)
        crack(tglow, on_body([(7.05, c - s * 55), (6.95, c - s * 68), (6.78, c - s * 62), (6.7, c - s * 80)]),
              r=0.035)
    crack(tglow, on_body([(7.3, 90), (7.1, 93), (6.9, 88), (6.62, 92), (6.32, 90)], 0.085), r=0.04)
    crack(tglow, on_body([(5.79, a) for a in range(44, 140, 12)], 0.05), r=0.04)

    # ---- Hips: black plate skirt over a belt
    hips = m.part("HipSkin", dskin, bone="Hips")
    loft_body(hips, [(4.1, 0.6, 0.42, 0.42, 0.0), (4.4, 0.8, 0.52, 0.52, 0.0), (4.85, 0.8, 0.52, 0.5, 0.0),
                     (5.1, 0.76, 0.52, 0.5, 0.0)], n=14)
    hpl = m.part("HipPlates", blk, "SmoothPlastic", bone="Hips", sharp=45)
    belt(hpl, [(4.6, 0.84, 0.56, 0.54, 0.0), (5.1, 0.84, 0.56, 0.54, 0.0)], 4.86, 0.2, 0.07, n=20)
    for a0, a1, zb in ((64, 116, 3.35), (-30, 20, 3.9), (160, 210, 3.9), (236, 304, 3.6)):
        drape(hpl, [(4.82, 0.86, 0.6, 0, 0.0, a0, a1), (4.2, 0.94, 0.66, 0, 0.0, a0, a1),
                    (zb, 0.98, 0.72, 0, 0.0, a0 + 4, a1 - 4)], n=6, thick=0.06, hem=0.12, seed=int(a0) + 50)
    hpl.ball((0.2, 0.08, 0.2), (0, 0.6, 4.86), segments=8, rings=5)  # buckle
    hpl.horn((0, 0.64, 4.98), (0, 0.4, 1), 0.22, 0.06, segments=5, steps=2)

    # ---- Head: angular face, ram horns, glowing eyes, fanged jaw
    hc = V(0, 0.32, 8.42)
    head = m.part("HeadSkin", skin, bone="Head")
    head.ball((0.47, 0.52, 0.52), hc, segments=14, rings=10)
    head.ball((0.36, 0.34, 0.26), hc + V(0, 0.36, -0.24), segments=12, rings=7)  # muzzle
    for s in (-1, 1):
        head.ball((0.18, 0.2, 0.15), hc + V(s * 0.28, 0.34, -0.05), segments=8, rings=5)  # cheekbones
        ear = head.horn(hc + V(s * 0.42, 0.0, 0.02), (s, -0.45, 0.45), 0.55, 0.15, segments=6, steps=4)
        for v in ear:
            v.co.y = hc.y + (v.co.y - hc.y) * 0.55
    hpt = m.part("HeadPlates", blk, "SmoothPlastic", bone="Head", sharp=40)
    for s in (-1, 1):  # heavy angled brow plates
        hpt.box((0.36, 0.2, 0.12), hc + V(s * 0.2, 0.43, 0.2), r=(14, -s * 22, -s * 14), bevel=0.04, segments=1)
    hpt.horn(hc + V(0, 0.38, 0.32), (0, 0.15, 1), 0.35, 0.12, segments=6, steps=3)  # small forehead horn
    vs = hpt.ball((0.5, 0.55, 0.4), hc + V(0, -0.02, 0.18), segments=14, rings=8)
    shell(hpt, vs, [(hc + V(0, 0, 0.32), (0, 0.25, -1)), (hc + V(0, 0.32, 0), (0, 1, 0))], 0.05)  # skull cap
    horns = m.part("Horns", (124, 104, 94), "SmoothPlastic", bone="Head")
    for s in (-1, 1):
        ram_horn(horns, s, hc + V(s * 0.3, 0.05, 0.42), R0=0.7, R1=0.26, turns=0.95, out=0.66, r0=0.3)
    hglow = m.part("EyesGlow", ember, "Neon", bone="Head", glow={"range": 6, "brightness": 1.5})
    for s in (-1, 1):
        hglow.ball((0.14, 0.06, 0.065), hc + V(s * 0.19, 0.47, 0.06), r=(0, s * 10, -s * 18), segments=8, rings=5)
    hglow.ball((0.25, 0.1, 0.05), hc + V(0, 0.55, -0.34), segments=8, rings=5)  # glowing maw
    crack(hglow, [hc + V(0, 0.58, 0.32), hc + V(0.05, 0.56, 0.2), hc + V(-0.03, 0.55, 0.1)], r=0.025)
    fangs = m.part("Fangs", (240, 228, 200), bone="Head", sharp=40)
    for s in (-1, 1):
        fangs.horn(hc + V(s * 0.17, 0.62, -0.3), (0, 0.1, -1), 0.24, 0.05, segments=5, steps=2)
        fangs.horn(hc + V(s * 0.08, 0.66, -0.31), (0, 0.1, -1), 0.12, 0.03, segments=4, steps=1)
    jaw = m.part("JawSkin", skin, bone="Jaw")
    jaw.ball((0.32, 0.3, 0.16), hc + V(0, 0.42, -0.42), segments=12, rings=6)
    jaw.horn(hc + V(0, 0.62, -0.5), (0, 0.4, -1), 0.3, 0.07, segments=5, steps=3)  # chin spike
    jfang = m.part("JawFangs", (240, 228, 200), bone="Jaw")
    for s in (-1, 1):
        jfang.horn(hc + V(s * 0.2, 0.6, -0.36), (s * 0.15, 0.1, 1), 0.2, 0.05, segments=5, steps=2)
    # a bigger, more readable head: scale everything on the head about the neck
    S = Matrix.Translation(V(0, 0.2, 7.95)) @ Matrix.Scale(1.22, 4) @ Matrix.Translation(-V(0, 0.2, 7.95))
    for p in (head, hpt, horns, hglow, fangs, jaw, jfang):
        p.transform(list(p.bm.verts), S)

    # ---- Arms: muscled, carapace on the shoulders and forearms, black claws
    for s, n in ((-1, "Left"), (1, "Right")):
        up = m.part(f"{n}UpperArm", skin, bone=f"{n}Arm")
        sweep(up, [sh[s], lerpv(sh[s], el[s], 0.35), lerpv(sh[s], el[s], 0.7), el[s]], [0.46, 0.44, 0.38, 0.3],
              n=12)
        up.ball((0.3, 0.28, 0.42), lerpv(sh[s], el[s], 0.42) + V(0, 0.2, 0), segments=10, rings=6)  # bicep
        sp = m.part(f"{n}ShoulderPlate", blk, "SmoothPlastic", bone=f"{n}Arm", sharp=45)
        for i, (dz, sc) in enumerate(((0.18, 1.0), (-0.12, 0.86))):
            c = sh[s] + V(s * 0.08, 0, dz)
            vs = sp.ball((0.56 * sc, 0.55 * sc, 0.48 * sc), c, segments=14, rings=8)
            shell(sp, vs, [(c - V(0, 0, 0.05), (-s * 0.6, 0, -1))], 0.06)
        sp.horn(sh[s] + V(s * 0.3, -0.05, 0.6), (s * 0.5, -0.2, 1), 0.6, 0.13, curve=(-s * 0.1, -0.1, 0),
                segments=6, steps=4)
        sp.horn(sh[s] + V(s * 0.45, -0.15, 0.4), (s * 0.8, -0.3, 0.6), 0.4, 0.1, segments=6, steps=3)
        ag = m.part(f"{n}ArmCracks", ember, "Neon", bone=f"{n}Arm")
        a, _ = ell_pt(sh[s] + V(s * 0.08, 0, 0.18), (0.56, 0.55, 0.48), 90 + (1 - s) * 90 - s * 40, 55, 0.005)
        b, nr = ell_pt(sh[s] + V(s * 0.08, 0, 0.18), (0.56, 0.55, 0.48), 90 + (1 - s) * 90 + s * 50, 10, 0.005)
        crack(ag, zigzag(a, b, 4, 0.06, nr, 20 + s))
        fa = m.part(f"{n}Forearm", skin, bone=f"{n}Forearm")
        d = (wr[s] - el[s]).normalized()
        sweep(fa, [el[s], lerpv(el[s], wr[s], 0.3), lerpv(el[s], wr[s], 0.72), wr[s]], [0.31, 0.37, 0.3, 0.23],
              n=12)
        fp = m.part(f"{n}Bracer", blk, "SmoothPlastic", bone=f"{n}Forearm", sharp=45)
        c = lerpv(el[s], wr[s], 0.5)
        vs = fp.ball((0.4, 0.4, 0.7), c, r=G.aim(d), segments=12, rings=8)
        shell(fp, vs, [(c, V(-s, 0, 0))], 0.05)
        for t in (0.3, 0.55):
            fp.horn(lerpv(el[s], wr[s], t) + V(s * 0.36, 0, 0), (s, -0.3, 0.6), 0.32, 0.08, segments=5, steps=2)
        g = hand(fa, wr[s] - d * 0.04, d + V(0, 0.06, 0) if s < 0 else d,
                 V(0, 1, 0) if s < 0 else perp(V(0, 1, 0.35), d), s, 0.95, fist=s > 0, curl=(28, 32, 25),
                 fr=0.075, nails=fp, claw=0.22 if s < 0 else 0.1, seg=5)
        if s > 0:
            wdir = perp(V(0, 1, 0.35), d)
            cleaver(m, "RightForearm", wmat(g + wdir * 0.2, wdir, edge_hint=(0, 0.25, -1)))

    # ---- Digitigrade legs with hooves
    for s, n in ((-1, "Left"), (1, "Right")):
        th = m.part(f"{n}Thigh", skin, bone=f"{n}Leg")
        sweep(th, [hp[s] + V(0, -0.05, 0.15), lerpv(hp[s], kn[s], 0.45), kn[s]], [0.68, 0.62, 0.42], n=12)
        th.ball((0.38, 0.36, 0.62), lerpv(hp[s], kn[s], 0.42) + V(0, 0.2, 0), r=(-30, 0, 0), segments=10, rings=6)
        shn = m.part(f"{n}Shin", skin, bone=f"{n}Shin")
        sweep(shn, [kn[s], lerpv(kn[s], hk[s], 0.4), hk[s]], [0.42, 0.4, 0.25], n=12)
        shn.ball((0.3, 0.32, 0.5), lerpv(kn[s], hk[s], 0.3) + V(0, -0.15, 0), r=(-45, 0, 0), segments=10, rings=6)
        sweep(shn, [hk[s], hf[s] + V(0, -0.05, 0.45)], [0.25, 0.2], n=10)
        lp = m.part(f"{n}LegPlates", blk, "SmoothPlastic", bone=f"{n}Shin", sharp=45)
        vs = lp.ball(0.4, kn[s] + V(0, 0.08, 0.02), segments=12, rings=8)  # knee cap
        shell(lp, vs, [(kn[s] + V(0, 0.08, 0), (0, -1, 0.2))], 0.05)
        lp.horn(kn[s] + V(0, 0.42, 0.05), (0, 1, 0.5), 0.32, 0.1, segments=5, steps=2)
        dd = (hk[s] - kn[s]).normalized()
        c = lerpv(kn[s], hk[s], 0.55)
        vs = lp.ball((0.38, 0.4, 0.75), c, r=G.aim(dd), segments=12, rings=8)  # shin guard on the back
        shell(lp, vs, [(c, (0, 1, 0.25))], 0.05)
        hoof(lp, hf[s], 0.5, 0.56, slant=0.4)
        lp.torus(0.3, 0.08, hf[s] + V(0, -0.1, 0.56), segments=12, sides=5)  # fetlock ring
        lg = m.part(f"{n}LegCracks", ember, "Neon", bone=f"{n}Shin")
        a, _ = ell_pt(c, (0.38, 0.4, 0.75), -90, 0, 0)
        crack(lg, zigzag(c + dd * 0.55 + V(0, -0.4, 0), c - dd * 0.55 + V(0, -0.38, 0), 4, 0.06, (0, -1, 0),
                         40 + s))

    # ---- Bat wings
    for s, n in ((-1, "Left"), (1, "Right")):
        wb = m.part(f"{n}WingBones", blk, "SmoothPlastic", bone=f"{n}Wing")
        mem = m.part(f"{n}WingMembrane", membrane, "SmoothPlastic", bone=f"{n}Wing")
        r0 = wing_root[s]
        wrist = r0 + V(s * 1.45, -0.85, 1.75)
        tips = [r0 + V(s * 2.6, -1.35, 3.0), r0 + V(s * 3.45, -1.5, 1.75), r0 + V(s * 3.35, -1.45, 0.2),
                r0 + V(s * 2.5, -1.2, -1.0)]
        attach = r0 + V(s * 0.2, -0.05, -1.75)
        wb.tube([r0, lerpv(r0, wrist, 0.5) + V(0, 0, 0.15), wrist], [0.17, 0.15, 0.12], segments=8)
        wb.ball(0.15, wrist, segments=8, rings=6)
        wb.horn(wrist, (s * 0.2, 0.1, 1), 0.45, 0.09, curve=(s * 0.1, 0.15, 0), segments=5, steps=3)  # thumb claw
        for tp in tips:
            mid = lerpv(wrist, tp, 0.5) + V(0, -0.1, 0.12)
            wb.tube([wrist, mid, tp], [0.09, 0.07, 0.03], segments=6)
        outline = [r0 + V(s * 0.2, 0, 0.15)]
        prev = None
        chain = tips + [attach]
        for i in range(len(chain) - 1):
            a, b = chain[i], chain[i + 1]
            if i == 0:
                outline.append(a)
            for t in (0.33, 0.66):
                q = lerpv(a, b, t)
                q = q.lerp(wrist, 0.18 * math.sin(t * math.pi) * 1.6)
                outline.append(q)
            outline.append(b)
        fan_sheet(mem, wrist, outline, 0.04)

    # ---- Tail with a spade tip
    tail = m.part("Tail", skin, bone="Tail")
    tp = [V(0, -0.42, 4.5), V(0, -1.05, 3.85), V(0.15, -1.65, 2.95), V(0.45, -2.15, 2.25), V(0.8, -2.55, 2.0),
          V(1.1, -2.85, 2.15)]
    tail.tube(tp, [0.24, 0.2, 0.16, 0.12, 0.09, 0.07], segments=10)
    spade = m.part("TailSpade", blk, "SmoothPlastic", bone="Tail", sharp=40)
    d = (tp[-1] - tp[-2]).normalized()
    sideways = d.cross(V(0, 0, 1)).normalized()
    nrm = sideways.cross(d).normalized()
    base = tp[-1]
    outline = [(-0.08, 0.0), (-0.42, 0.05), (-0.5, 0.3), (0.0, 0.85), (0.5, 0.3), (0.42, 0.05), (0.08, 0.0)]
    pts = [base + sideways * x + d * z for x, z in outline]
    fan_sheet(spade, base + d * 0.35, pts + [pts[0]], 0.08)
    spade.ball(0.11, base, segments=8, rings=5)
    sg = m.part("SpadeGlow", ember, "Neon", bone="Tail")
    crack(sg, [base + d * 0.1 + nrm * 0.045, base + d * 0.4 + sideways * 0.08 + nrm * 0.045,
               base + d * 0.65 + nrm * 0.045], r=0.025)
    crack(sg, [base + d * 0.1 - nrm * 0.045, base + d * 0.4 - sideways * 0.08 - nrm * 0.045,
               base + d * 0.65 - nrm * 0.045], r=0.025)
    return m


# ====================================================================================================================
# Minotaur (boss)
# ====================================================================================================================


def axe_blade(p, side, zc, inner=0.2, reach=1.75, half=1.25, t0=0.17):
    """One crescent blade of a labrys: lofted lens-shaped slices from bottom to top tip (weapon space, X out)."""
    rings = []
    steps = 16
    for i in range(steps + 1):
        u = -1 + 2 * i / steps
        z = zc + u * half
        a = abs(u)
        xi = inner + 1.05 * max(0.0, (a - 0.3) / 0.7) ** 1.6
        xe = reach - 0.32 + 0.32 * math.cos(u * math.pi / 2) + 0.12 * a ** 4
        xe = max(xe, xi + 0.08)
        ti = t0 * (1 - 0.55 * a)
        xm = xi + (xe - xi) * 0.55
        tm = ti * 0.6
        ring = [(xi, ti), (xm, tm), (xe, 0.0), (xm, -tm), (xi, -ti)]
        rings.append([V(side * x, y, z) for x, y in ring])
    return p.loft(rings)


def battle_axe(m, bone, M):
    """Huge double-bladed axe: haft along +Z, blades along +-X, flats along Y; the fist is at the origin."""
    haft = m.part("AxeHaft", (92, 62, 42), "Wood", bone=bone)
    haft.cylinder(0.16, 0.19, (0, 0, -2.6), (0, 0, 5.4), segments=10)
    wraps = m.part("AxeWraps", (66, 40, 30), "Leather", bone=bone)
    for i in range(7):
        wraps.torus(0.2, 0.045, (0, 0, -0.75 + i * 0.25), r=(12, 0, 0), segments=10, sides=4)
    wraps.tube([(0.18, 0, 4.4), (0.35, 0.05, 4.0), (0.32, 0.08, 3.4)], 0.04, segments=4)  # hanging thong
    fit = m.part("AxeIron", (70, 72, 82), "Metal", bone=bone, sharp=40)
    fit.lathe([(0.26, 0.0), (0.3, 0.1), (0.3, 1.8), (0.26, 1.9), (0.0, 1.9)], a=(0, 0, 4.3), segments=10)  # socket
    fit.lathe([(0.0, 0.0), (0.24, 0.12), (0.26, 0.3), (0.2, 0.42)], a=(0, 0, -2.95), segments=10)  # butt cap
    fit.horn((0, 0, -2.9), (0, 0, -1), 0.45, 0.14, segments=6, steps=2)  # butt spike
    fit.horn((0, 0, 6.15), (0, 0, 1), 1.0, 0.2, segments=6, steps=3)  # top spike
    for z in (1.4, 2.8):
        fit.cylinder(0.22, 0.22, (0, 0, z - 0.08), (0, 0, z + 0.08), segments=10)
    blades = m.part("AxeBlades", (196, 202, 214), "Metal", bone=bone, sharp=35)
    for s in (-1, 1):
        axe_blade(blades, s, 5.25)
    gold = m.part("AxeGold", "Gold", "Metal", bone=bone, sharp=40)
    for z in (4.32, 6.18):
        gold.torus(0.31, 0.06, (0, 0, z), segments=12, sides=5)
    for s in (-1, 1):
        for sy in (-1, 1):
            rivets(gold, [(s * 0.45, sy * 0.16, 5.05), (s * 0.45, sy * 0.16, 5.45), (s * 0.75, sy * 0.13, 5.25)],
                   0.06)
        gold.ball((0.16, 0.1, 0.16), (s * 1.05, 0, 5.25), segments=8, rings=5)  # gem settings
    gem = m.part("AxeGems", (220, 40, 46), "Neon", bone=bone, glow={"range": 6, "brightness": 1})
    for s in (-1, 1):
        gem.gem(0.09, (s * 1.05, 0, 5.25), r=(90, 0, 0), facets=6)
    to_world([haft, wraps, fit, blades, gold, gem], M)


MINO_TORSO = [
    (5.9, 1.15, 0.85, 0.8, 0.0),
    (6.5, 1.25, 0.95, 0.85, 0.05),
    (7.2, 1.55, 1.05, 0.95, 0.1),
    (7.9, 1.85, 1.15, 1.05, 0.15),
    (8.6, 2.0, 1.12, 1.1, 0.15),
    (9.2, 1.9, 0.98, 1.1, 0.1),
    (9.6, 1.4, 0.78, 1.0, 0.05),
    (9.85, 0.8, 0.6, 0.7, 0.1),
]


def fur_sweep(p, pts, radii, n=14, seed=1, amount=0.06, tufts=None, tuft_len=0.4):
    vs = sweep(p, pts, radii, n=n)
    rng = random.Random(seed)
    for v in vs:
        v.co += V(rng.uniform(-amount, amount), rng.uniform(-amount, amount), rng.uniform(-amount, amount) * 0.5)
    if tufts:  # shaggy tufts hanging off the bottom ring
        c, r, k = tufts
        for i in range(k):
            a = 2 * math.pi * i / k + rng.uniform(-0.2, 0.2)
            d = V(math.cos(a), math.sin(a), 0)
            p.horn(V(c) + d * r * 0.9, d * 0.35 + V(0, 0, -1), tuft_len * rng.uniform(0.7, 1.2), r * 0.32,
                   segments=5, steps=3)
    return vs


def minotaur():
    m = G.Model("Minotaur", "Enemy", rig="Biped", hip=5.45,
                meta={"Level": 27, "Rarity": "Legendary", "Boss": True})
    hide = (112, 74, 52)
    muzzle_c = (158, 118, 90)
    fur = (70, 46, 34)
    paint = (200, 38, 38)
    iron = (82, 84, 94)
    m.bone("Hips", (0, 0, 5.45))
    m.bone("Torso", (0, 0.05, 6.1))
    m.bone("Head", (0, 0.45, 10.2))
    m.bone("Jaw", (0, 1.05, 10.45))
    m.bone("Tail", (0, -0.85, 5.6))
    sh = {s: V(s * 2.1, 0.1, 9.1) for s in (-1, 1)}
    el = {s: V(s * 2.6, -0.1, 7.05) for s in (-1, 1)}
    wr = {-1: V(-2.75, 0.2, 5.25), 1: V(2.65, 0.75, 5.4)}
    hp = {s: V(s * 0.95, 0.0, 5.35) for s in (-1, 1)}
    kn = {s: V(s * 1.1, 0.85, 3.6) for s in (-1, 1)}
    hk = {s: V(s * 1.05, -0.5, 1.7) for s in (-1, 1)}
    hf = {s: V(s * 1.05, 0.2, 0.0) for s in (-1, 1)}
    for s, n in ((-1, "Left"), (1, "Right")):
        m.bone(f"{n}Arm", sh[s])
        m.bone(f"{n}Forearm", el[s])
        m.bone(f"{n}Leg", hp[s])
        m.bone(f"{n}Shin", kn[s])

    # ---- Torso: massive, ripped, war paint, crossed straps and a mane over the shoulders
    body = m.part("Body", hide, bone="Torso")
    loft_body(body, MINO_TORSO, n=22)
    body.limb((0, 0.2, 9.4), (0, 0.6, 10.35), 0.85, 0.72, segments=14)  # bull neck
    for s in (-1, 1):
        q, nr = surf(MINO_TORSO, 8.5, 90 - s * 32)
        body.ball((0.9, 0.62, 0.36), q - nr * 0.1, r=G.aim(nr), segments=14, rings=8)  # pecs
        body.ball((0.9, 0.65, 0.55), (s * 0.95, -0.35, 9.65), r=(0, s * -15, 0), segments=12, rings=8)  # traps
        for k, z in enumerate((7.65, 7.15, 6.65)):  # abs
            q, nr = surf(MINO_TORSO, z, 90 - s * 17)
            body.ball((0.3, 0.26, 0.16), q - nr * 0.06, r=G.aim(nr), segments=10, rings=6)
        q, nr = surf(MINO_TORSO, 8.6, 270 + s * 35)
        body.ball((0.85, 0.7, 0.3), q - nr * 0.08, r=G.aim(nr), segments=12, rings=7)  # back muscles
    pnt = m.part("WarPaint", paint, bone="Torso")
    for s in (-1, 1):
        surface_strap(pnt, MINO_TORSO, [(9.05, 90 - s * 12), (8.75, 90 - s * 28), (8.5, 90 - s * 44),
                                        (8.3, 90 - s * 60)], 0.13, 0.02, off=0.33)
        surface_strap(pnt, MINO_TORSO, [(8.55, 90 - s * 10), (8.25, 90 - s * 26), (8.0, 90 - s * 40)], 0.11, 0.02,
                      off=0.31)
    straps = m.part("Straps", (64, 40, 28), "Leather", bone="Torso")
    for s in (-1, 1):
        surface_strap(straps, MINO_TORSO, [(9.75, 90 + s * 62), (9.4, 90 + s * 45), (8.9, 90 + s * 28),
                                           (8.2, 90 + s * 8), (7.5, 90 - s * 14), (6.8, 90 - s * 36),
                                           (6.25, 90 - s * 58)], 0.26, 0.06, off=0.05)
        surface_strap(straps, MINO_TORSO, [(9.75, 270 - s * 60), (9.0, 270 - s * 35), (8.0, 270), (7.0, 270 + s * 30),
                                           (6.3, 270 + s * 55)], 0.26, 0.06, off=0.05)
    sm = m.part("StrapGold", "Gold", "Metal", bone="Torso", sharp=40)
    q, nr = surf(MINO_TORSO, 7.95, 90, 0.12)
    sm.lathe([(0.0, 0.0), (0.38, 0.0), (0.42, 0.06), (0.3, 0.12), (0.0, 0.14)], a=q - nr * 0.04, b=q + nr * 0.1,
             segments=14)
    q2, _ = surf(MINO_TORSO, 7.95, 270, 0.1)
    sm.torus(0.24, 0.06, q2, r=(90, 0, 0), segments=12, sides=5)
    for s in (-1, 1):
        for z, a in ((9.2, 90 + s * 40), (8.6, 90 + s * 20), (7.2, 90 - s * 22), (6.6, 90 - s * 44)):
            qq, _ = surf(MINO_TORSO, z, a, 0.12)
            sm.ball(0.06, qq, segments=6, rings=4)
    mane = m.part("Mane", fur, bone="Torso")
    rng = random.Random(5)
    for i in range(30):  # shaggy mane over the back of the neck and the shoulder tops
        a = math.radians(170 + i * 200 / 29 + rng.uniform(-4, 4))
        z = rng.uniform(9.75, 10.45) - abs(math.cos(a)) * 0.4
        rr = 0.95 + rng.uniform(-0.05, 0.1)
        base = V(math.cos(a) * rr * 1.05, 0.3 + math.sin(a) * rr, z)
        d = V(math.cos(a) * 0.9, math.sin(a) * 1.0, -0.75)
        mane.horn(base, d, rng.uniform(0.75, 1.15), rng.uniform(0.22, 0.3), curve=(0, 0, -0.25), segments=5,
                  steps=3)
    mane.ball((0.95, 0.75, 0.42), (0, -0.05, 10.05), segments=12, rings=7)

    # ---- Tail with a tuft
    tail = m.part("Tail", fur, bone="Tail")
    tp = [V(0, -0.85, 5.6), V(0.0, -1.35, 5.0), V(0.15, -1.6, 4.1), V(0.3, -1.65, 3.3)]
    tail.tube(tp, [0.18, 0.14, 0.11, 0.09], segments=8)
    ttuft = tail
    rng = random.Random(8)
    for i in range(7):
        a = 2 * math.pi * i / 7
        d = V(math.cos(a) * 0.3, math.sin(a) * 0.3, -1)
        ttuft.horn(tp[-1] + V(math.cos(a) * 0.06, math.sin(a) * 0.06, 0.15), d, rng.uniform(0.55, 0.75), 0.13,
                   segments=5, steps=3)

    # ---- Hips: leather war-kilt with gold studs on a broad belt
    hips = m.part("Hips", fur, bone="Hips")
    loft_body(hips, [(4.85, 0.95, 0.7, 0.7, 0.0), (5.3, 1.25, 0.85, 0.85, 0.0), (5.85, 1.25, 0.9, 0.85, 0.0),
                     (6.3, 1.2, 0.9, 0.85, 0.02)], n=16)
    kilt = m.part("Kilt", (124, 80, 52), "Leather", bone="Hips", sharp=55)
    for i in range(9):
        a0 = -20 + i * 40
        drape(kilt, [(5.95, 1.3, 0.95, 0, 0.0, a0, a0 + 36), (5.2, 1.42, 1.06, 0, 0.0, a0, a0 + 36),
                     (4.1 if i in (2, 6) else 4.5, 1.52, 1.16, 0, 0.0, a0 + 1, a0 + 35)], n=5, thick=0.07)
    bt = m.part("Belt", (64, 40, 28), "Leather", bone="Hips")
    belt(bt, [(5.6, 1.3, 0.95, 0.9, 0.0), (6.4, 1.3, 0.95, 0.9, 0.0)], 6.02, 0.36, 0.09, n=24)
    bg = m.part("BeltGold", "Gold", "Metal", bone="Hips", sharp=40)
    q, nr = surf([(5.6, 1.3, 0.95, 0.9, 0.0), (6.4, 1.3, 0.95, 0.9, 0.0)], 6.02, 90, 0.1)
    bg.lathe([(0.0, 0.0), (0.42, 0.0), (0.46, 0.06), (0.36, 0.13), (0.0, 0.15)], a=q - nr * 0.05, b=q + nr * 0.1,
             segments=14)
    for s in (-1, 1):  # little bull horns on the buckle
        bg.horn(q + V(s * 0.25, 0.08, 0.2), (s, 0.2, 0.8), 0.32, 0.07, segments=5, steps=3)
    for i in range(9):
        a = -2 + i * 40
        qq, _ = surf([(5.0, 1.42, 1.06, 1.06, 0.0), (5.6, 1.36, 1.0, 1.0, 0.0)], 5.35, a, 0.09)
        bg.ball(0.07, qq, segments=6, rings=4)

    # ---- Head: bull skull, long horns (left one chipped), gold nose ring, glowing eyes, war paint
    hc = V(0, 0.85, 11.0)
    head = m.part("HeadSkin", hide, bone="Head")
    head.ball((0.85, 0.9, 0.8), hc, segments=16, rings=11)
    head.ball((0.9, 0.38, 0.24), hc + V(0, 0.55, 0.3), r=(14, 0, 0), segments=12, rings=7)  # heavy brow
    for s in (-1, 1):
        ear = head.horn(hc + V(s * 0.78, 0.15, 0.1), (s, -0.25, -0.2), 0.8, 0.24, curve=(0, 0.05, -0.12),
                        segments=8, steps=5)
        for v in ear:
            v.co.y = hc.y + 0.15 + (v.co.y - hc.y - 0.15) * 0.45
    muz = m.part("Muzzle", muzzle_c, bone="Head")
    sweep(muz, [hc + V(0, 0.4, -0.12), hc + V(0, 0.95, -0.38), hc + V(0, 1.35, -0.55)],
          [(0.62, 0.55), (0.6, 0.52), (0.56, 0.45)], n=16, side=(1, 0, 0))
    nose = m.part("NosePad", (58, 42, 40), bone="Head")
    nose.ball((0.6, 0.3, 0.42), hc + V(0, 1.45, -0.56), segments=14, rings=8)
    for s in (-1, 1):
        nose.ball((0.12, 0.08, 0.1), hc + V(s * 0.25, 1.73, -0.58), segments=8, rings=5)
    gold = m.part("HeadGold", "Gold", "Metal", bone="Head", sharp=40)
    gold.torus(0.27, 0.06, hc + V(0, 1.72, -0.88), r=(0, 90, 0), segments=16, sides=6)  # nose ring
    eyes = m.part("Eyes", (255, 60, 40), "Neon", bone="Head", glow={"range": 8, "brightness": 1.5})
    for s in (-1, 1):
        eyes.ball((0.17, 0.08, 0.09), hc + V(s * 0.5, 0.63, 0.12), r=(0, s * 15, -s * 34), segments=8, rings=5)
    horns = m.part("Horns", (220, 204, 170), bone="Head")
    chip = horns
    for s in (-1, 1):
        path = [hc + V(s * 0.6, 0.25, 0.55), hc + V(s * 1.3, 0.2, 0.78), hc + V(s * 2.0, 0.35, 1.05),
                hc + V(s * 2.45, 0.8, 1.55), hc + V(s * 2.55, 1.35, 2.2), hc + V(s * 2.45, 1.75, 2.75)]
        radii = [0.38, 0.32, 0.26, 0.19, 0.11, 0.0]
        if s < 0:  # the left horn snapped off part way
            path, radii = path[:5], radii[:4] + [0.13]
            end = path[-1]
            dd = (path[-1] - path[-2]).normalized()
            chip.lathe([(0.13, 0.0), (0.1, 0.04), (0.05, 0.02), (0.0, 0.06)], a=end - dd * 0.02, b=end + dd * 0.06,
                       segments=10)
            chip.horn(end - dd * 0.05 + V(0.04, 0, 0.04), dd + V(0.2, 0, 0.3), 0.16, 0.05, segments=4, steps=1)
        horns.tube(path, radii, segments=12)
        for t in (0.18, 0.36):
            gold.torus(radii[1] * (1.0 - t) + 0.05, 0.05, lerpv(path[0], path[2], t + 0.1),
                       r=G.aim(path[2] - path[0]), segments=14, sides=5)
    hf_ = m.part("HeadFur", fur, bone="Head")
    rng = random.Random(9)
    for i in range(9):  # forelock between the horns
        x = rng.uniform(-0.45, 0.45)
        hf_.horn(hc + V(x, 0.2 + rng.uniform(-0.1, 0.2), 0.68), (x * 0.6, 0.9, 0.35), rng.uniform(0.45, 0.65), 0.15,
                 curve=(0, 0.1, -0.35), segments=5, steps=3)
    fp = m.part("FacePaint", paint, bone="Head")
    for s in (-1, 1):
        for k in range(2):
            pts, nrs = [], []
            for lat in (8, -8, -24, -40):
                q, nr = ell_pt(hc, (0.85, 0.9, 0.8), 90 - s * (38 + k * 12), lat, 0.012)
                pts.append(q)
                nrs.append(nr)
            strap(fp, pts, nrs, 0.1, 0.02)
    strap(fp, [hc + V(0, 0.4, 0.62), hc + V(0, 0.7, 0.38), hc + V(0, 1.0, 0.08)],
          [V(0, 0.4, 1), V(0, 0.7, 0.7), V(0, 0.8, 0.6)], 0.12, 0.02)
    jaw = m.part("JawSkin", muzzle_c, bone="Jaw")
    jaw.ball((0.5, 0.62, 0.26), hc + V(0, 1.0, -0.86), segments=12, rings=7)
    beard = m.part("Beard", fur, bone="Jaw")
    for i, x in enumerate((-0.2, 0.0, 0.2, -0.1, 0.1)):
        beard.horn(hc + V(x, 1.05 + (i % 2) * 0.12, -1.0), (x * 0.5, 0.15, -1), 0.6 - abs(x), 0.13,
                   curve=(0, -0.1, 0), segments=5, steps=3)

    # ---- Arms: huge, iron pauldrons with gold rivets, chained manacles
    for s, n in ((-1, "Left"), (1, "Right")):
        up = m.part(f"{n}UpperArm", hide, bone=f"{n}Arm")
        sweep(up, [sh[s], lerpv(sh[s], el[s], 0.35), lerpv(sh[s], el[s], 0.72), el[s]], [0.72, 0.7, 0.6, 0.5],
              n=14)
        up.ball((0.5, 0.48, 0.7), lerpv(sh[s], el[s], 0.45) + V(0, 0.32, 0), segments=12, rings=7)  # bicep
        up.ball((0.42, 0.42, 0.6), lerpv(sh[s], el[s], 0.45) + V(0, -0.3, 0), segments=10, rings=6)  # tricep
        pa = m.part(f"{n}Pauldron", iron, "Metal", bone=f"{n}Arm", sharp=40)
        pg = m.part(f"{n}PauldronGold", "Gold", "Metal", bone=f"{n}Arm", sharp=40)
        layers = ((0.38, 1.0), (0.02, 0.9), (-0.32, 0.8)) if s < 0 else ((0.3, 0.92), (-0.04, 0.82))
        for i, (dz, sc) in enumerate(layers):
            c = sh[s] + V(s * 0.05, 0, dz)
            rr = (0.95 * sc, 0.92 * sc, 0.75 * sc)
            vs = pa.ball(rr, c, segments=18, rings=10)
            shell(pa, vs, [(c - V(0, 0, 0.08), (-s * 0.55, 0, -1))], 0.08)
            for lon in range(0, 360, 45):  # gold rivets round the rim
                q, nr = ell_pt(c, rr, lon, 8, 0.0)
                if (q - c).x * s > -0.2:
                    pg.ball(0.065, q + nr * 0.02, segments=6, rings=4)
        for k, (dl, ln) in enumerate(((0, 0.9), (-28, 0.6), (28, 0.6))):  # spikes
            qq, nn = ell_pt(sh[s] + V(s * 0.05, 0, layers[0][0]), (0.95, 0.92, 0.75), (0 if s > 0 else 180) + dl,
                            45 + (0 if k == 0 else -12))
            pa.horn(qq - nn * 0.05, nn + V(0, 0, 0.6), ln * (1.0 if s < 0 else 0.7), 0.15, segments=6, steps=3)
        fa = m.part(f"{n}Forearm", hide, bone=f"{n}Forearm")
        d = (wr[s] - el[s]).normalized()
        sweep(fa, [el[s], lerpv(el[s], wr[s], 0.3), lerpv(el[s], wr[s], 0.7), wr[s]], [0.52, 0.6, 0.5, 0.38], n=14)
        man = m.part(f"{n}Manacle", iron, "Metal", bone=f"{n}Forearm", sharp=40)
        c = lerpv(el[s], wr[s], 0.8)
        man.cylinder(0.48, 0.48, c - d * 0.2, c + d * 0.2, segments=14)
        for t in (-0.2, 0.2):
            man.torus(0.48, 0.05, c + d * t, r=G.aim(d), segments=14, sides=4)
        start = c + V(s * 0.35, -0.3, -0.05)
        for k in range(6):  # a hanging broken chain
            q = start + V(s * 0.06 * k, -0.18 * k, -0.28 * k)
            man.torus(0.15, 0.045, q, r=(0, 90 if k % 2 else 0, s * 20 + k * 10), segments=10, sides=4)
        g = hand(fa, wr[s] - d * 0.04, d + V(0, 0.06, 0) if s < 0 else d,
                 V(0, 1, 0) if s < 0 else perp(V(0, 1, 0.36), d), s, 1.35, fist=s > 0, curl=(28, 32, 25),
                 fr=0.085, nails=man, seg=5, palm_scale=1.1)
        if s > 0:
            wdir = perp(V(0, 1, 0.36), d)
            battle_axe(m, "RightForearm", wmat(g, wdir, edge_hint=(0, 0, 1)) @ Matrix.Scale(1.35, 4))
        bandp = m.part(f"{n}ArmPaint", paint, bone=f"{n}Arm")
        for t in (0.55, 0.68):
            cc = lerpv(sh[s], el[s], t)
            bandp.torus(0.66 - t * 0.12, 0.05, cc, r=G.aim(el[s] - sh[s]), segments=14, sides=3)

    # ---- Legs: shaggy fur, digitigrade, cloven hooves
    for s, n in ((-1, "Left"), (1, "Right")):
        th = m.part(f"{n}ThighFur", fur, bone=f"{n}Leg")
        fur_sweep(th, [hp[s] + V(0, -0.05, 0.25), lerpv(hp[s], kn[s], 0.45), kn[s]], [0.92, 0.86, 0.62], n=14,
                  seed=60 + s, amount=0.1)
        rng = random.Random(90 + s)
        tsurf = sweep_surface([hp[s] + V(0, -0.05, 0.25), lerpv(hp[s], kn[s], 0.45), kn[s]], [0.92, 0.86, 0.62])
        for i in range(16):  # shaggy clumps hanging off the thigh, longest at the knee
            u = 0.35 + 0.6 * (i % 4) / 3
            q, nr = tsurf(min(u, 0.95), i * 360 / 16 + rng.uniform(-10, 10), -0.08)
            th.horn(q, nr * 0.55 + V(0, 0, -1), rng.uniform(0.45, 0.7) * (0.7 + 0.5 * u), 0.2, segments=5, steps=3)
        th.ball((0.6, 0.55, 0.9), lerpv(hp[s], kn[s], 0.42) + V(0, 0.32, 0), r=(-30, 0, 0), segments=10, rings=7)
        sn = m.part(f"{n}ShinFur", fur, bone=f"{n}Shin")
        fur_sweep(sn, [kn[s], lerpv(kn[s], hk[s], 0.4), hk[s]], [0.62, 0.58, 0.36], n=14, seed=70 + s, amount=0.09)
        sweep(sn, [hk[s], hf[s] + V(0, -0.05, 0.62)], [0.36, 0.3], n=12)
        rng = random.Random(80 + s)
        top = hf[s] + V(0, -0.08, 0.72)
        for i in range(9):  # fetlock feathering over the hoof
            a = 2 * math.pi * i / 9
            dd = V(math.cos(a), math.sin(a), 0)
            sn.horn(top + dd * 0.3, dd * 0.55 + V(0, 0, -1), rng.uniform(0.35, 0.5), 0.14, segments=5, steps=3)
        hv = m.part(f"{n}Hoof", (44, 36, 36), bone=f"{n}Shin", sharp=50)
        hoof(hv, hf[s], 0.68, 0.7, slant=0.4)
    return m


# ====================================================================================================================
# Witch
# ====================================================================================================================


def gnarled_staff(m, bone, M):
    """Twisted wooden staff whose top claws hold a glowing green orb. Weapon space: grip at 0, shaft +Z."""
    wood = m.part("StaffWood", (86, 62, 44), "Wood", bone=bone)
    rng = random.Random(12)
    pts = [V(rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), z) for z in (-2.0, -1.2, -0.4, 0.4, 1.2, 2.0,
                                                                              2.8, 3.5)]
    pts.append(V(0.0, 0.0, 3.95))
    vs = wood.tube(pts, [0.07, 0.085, 0.09, 0.09, 0.095, 0.1, 0.11, 0.13, 0.15], segments=8)
    wood.jitter(vs, 0.018, seed=3)
    wood.ball(0.08, pts[0], segments=6, rings=4)
    for z in (-0.9, 1.6, 2.9):  # knots
        wood.ico((0.13, 0.12, 0.16), (0.05, 0.03, z), subdivisions=1)
    for i in range(4):  # claws curling round the orb
        a = math.radians(i * 90 + 20)
        d = V(math.cos(a), math.sin(a), 0)
        cp = [V(0, 0, 3.9) + d * 0.08, V(0, 0, 4.1) + d * 0.32, V(0, 0, 4.42) + d * 0.42, V(0, 0, 4.78) + d * 0.32,
              V(0, 0, 4.95) + d * 0.1]
        wood.tube(cp, [0.09, 0.075, 0.06, 0.04, 0.012], segments=6)
    wood.tube([V(0.1, 0, 3.6), V(0.35, 0.05, 3.75), V(0.5, 0.0, 3.68)], [0.05, 0.035, 0.01], segments=5)  # twig
    orb = m.part("StaffOrb", (120, 255, 90), "Neon", bone=bone, glow={"range": 10, "brightness": 2})
    orb.ball(0.3, (0, 0, 4.45), segments=14, rings=10)
    for k in range(5):  # sparks
        a = math.radians(k * 72 + 15)
        orb.ico(0.05, (math.cos(a) * 0.55, math.sin(a) * 0.55, 4.45 + 0.25 * math.sin(k * 2.1)), subdivisions=0)
    charm = m.part("StaffCharms", "Bone", bone=bone)
    cord = V(0.3, 0.0, 4.05)
    wood.tube([cord, cord + V(0.08, 0, -0.35), cord + V(0.1, 0, -0.55)], 0.015, segments=4)
    charm.ball((0.1, 0.09, 0.1), cord + V(0.1, 0, -0.66), segments=8, rings=6)  # a little skull
    charm.ball((0.07, 0.06, 0.04), cord + V(0.1, 0.05, -0.74), segments=6, rings=4)
    charm.horn(V(-0.3, 0.0, 3.95), (0, 0.1, -1), 0.5, 0.06, segments=5, steps=3)  # a dangling bone
    eyes = m.part("StaffCharmEyes", "Black", bone=bone)
    for sx in (-1, 1):
        eyes.ball(0.025, cord + V(0.1 + sx * 0.04, 0.085, -0.65), segments=5, rings=3)
    to_world([wood, orb, charm, eyes], M)


def witch():
    m = G.Model("Witch", "Enemy", rig="Biped", hip=1.9, meta={"Level": 18, "Role": "Caster"})
    skin = (156, 180, 124)
    robe = (62, 46, 78)
    shawl = (66, 82, 58)
    hair_c = (206, 206, 196)
    m.bone("Hips", (0, 0, 1.9))
    m.bone("Torso", (0, 0, 2.3))
    m.bone("Head", (0, 0.62, 3.5))
    sh = {s: V(s * 0.52, 0.42, 3.28) for s in (-1, 1)}
    el = {s: V(s * 0.72, 0.42, 2.68) for s in (-1, 1)}
    wr = {-1: V(-0.74, 0.78, 2.18), 1: V(0.86, 0.98, 2.42)}
    hp = {s: V(s * 0.25, 0, 1.85) for s in (-1, 1)}
    kn = {s: V(s * 0.27, 0.1, 1.0) for s in (-1, 1)}
    an = {s: V(s * 0.28, 0.0, 0.22) for s in (-1, 1)}
    for s, n in ((-1, "Left"), (1, "Right")):
        m.bone(f"{n}Arm", sh[s])
        m.bone(f"{n}Forearm", el[s])
        m.bone(f"{n}Leg", hp[s])
        m.bone(f"{n}Shin", kn[s])

    # ---- Hips: long ragged robe skirt, belt with potion bottles
    rb = m.part("Robe", robe, "Fabric", bone="Hips")
    skirt(rb, [(2.45, 0.5, 0.42, 0, 0.0), (2.1, 0.58, 0.5, 0, 0.02), (1.5, 0.7, 0.6, 0, 0.04),
               (0.9, 0.82, 0.7, 0, 0.05), (0.35, 0.92, 0.8, 0, 0.06), (0.06, 0.96, 0.84, 0, 0.06)],
          n=24, folds=0.06, nfolds=7, hem=0.16, seed=4)
    patch = m.part("RobePatches", (98, 74, 60), "Fabric", bone="Hips")
    q, nr = surf([(0.5, 0.92, 0.8, 0.8, 0.06), (1.2, 0.78, 0.66, 0.66, 0.05)], 0.85, 60, 0.02)
    patch.box((0.32, 0.03, 0.3), q, r=(0, 0, math.degrees(math.atan2(nr.y, nr.x)) - 90 + 8), bevel=0.01, segments=1)
    q, nr = surf([(0.5, 0.92, 0.8, 0.8, 0.06), (1.2, 0.78, 0.66, 0.66, 0.05)], 0.7, 215, 0.02)
    patch.box((0.28, 0.03, 0.34), q, r=(0, 0, math.degrees(math.atan2(nr.y, nr.x)) - 90 - 6), bevel=0.01, segments=1)
    bl = m.part("Belt", "DarkLeather", "Leather", bone="Hips")
    WST = [(2.0, 0.6, 0.52, 0.48, 0.02), (2.6, 0.56, 0.48, 0.44, 0.02)]
    belt(bl, WST, 2.28, 0.12, 0.04, n=20)
    bk = m.part("Buckle", "Bronze", "Metal", bone="Hips")
    q, nr = surf(WST, 2.28, 90, 0.05)
    bk.torus(0.09, 0.025, q, r=G.aim(nr, 45), segments=4, sides=4)
    glass_g = m.part("PotionsGreen", (110, 230, 90), "Glass", bone="Hips", transparency=0.25)
    glass_p = m.part("PotionsPurple", (190, 90, 240), "Glass", bone="Hips", transparency=0.25)
    cork = m.part("Corks", (176, 132, 86), "Wood", bone="Hips")
    flask = [(0.0, 0.0), (0.13, 0.02), (0.15, 0.1), (0.12, 0.2), (0.05, 0.27), (0.045, 0.34), (0.0, 0.34)]
    for a, part_, sc in ((35, glass_g, 1.0), (60, glass_p, 0.8), (140, glass_g, 0.85), (-30, glass_p, 1.05)):
        q, nr = surf(WST, 2.28, a, 0.17 * sc)
        base = q - V(0, 0, 0.38 * sc)
        part_.lathe([(r * sc, t * sc) for r, t in flask], a=base, segments=10)
        cork.cylinder(0.05 * sc, 0.045 * sc, base + V(0, 0, 0.3 * sc), base + V(0, 0, 0.42 * sc), segments=6)
        bl.tube([base + V(0, 0, 0.3 * sc) - nr * 0.02, q - nr * 0.1], 0.015, segments=4)

    # ---- Legs: thin striped stockings and pointy curled shoes
    for s, n in ((-1, "Left"), (1, "Right")):
        lg = m.part(f"{n}Leg", (40, 34, 44), "Fabric", bone=f"{n}Leg")
        sweep(lg, [hp[s], kn[s]], [0.17, 0.12], n=8)
        sn = m.part(f"{n}Stocking", (40, 34, 44), "Fabric", bone=f"{n}Shin")
        sweep(sn, [kn[s], an[s] + V(0, 0, 0.1)], [0.12, 0.09], n=8)
        stripes = m.part(f"{n}Stripes", (120, 150, 80), "Fabric", bone=f"{n}Shin")
        for t in (0.55, 0.72, 0.89):
            stripes.torus(0.105, 0.035, lerpv(kn[s], an[s], t), segments=10, sides=4)
        sh_ = m.part(f"{n}Shoe", (34, 28, 32), "Leather", bone=f"{n}Shin")
        boot(sh_, an[s], L=0.92, W=0.27, H=0.22, heel=0.2, n=10, toe_h=0.5, point=0.8, curl=0.32, z0=0.04)
        sh_.lathe([(0.12, 0.0), (0.13, 0.04), (0.0, 0.05)], a=an[s] + V(0, -0.14, 0.0), segments=8)  # heel

    # ---- Torso: hunched with a hump, a tattered shawl and a bone-bead necklace
    spine = [V(0, 0.0, 2.25), V(0, 0.08, 2.75), V(0, 0.28, 3.15), V(0, 0.55, 3.45)]
    srad = [(0.48, 0.4, 0.38), (0.52, 0.42, 0.46), (0.5, 0.38, 0.5), (0.3, 0.24, 0.26)]
    bod = m.part("Bodice", robe, "Fabric", bone="Torso")
    sweep(bod, spine, srad, n=14)
    tsurf = sweep_surface(spine, srad)
    q, nr = tsurf(0.62, 270)
    bod.ball((0.4, 0.34, 0.26), q - nr * 0.14, r=G.aim(nr), segments=12, rings=7)  # the hump
    neck = m.part("Neck", skin, bone="Torso")
    neck.limb(V(0, 0.45, 3.35), V(0, 0.68, 3.62), 0.11, 0.1, segments=8)
    sw = m.part("Shawl", shawl, "Fabric", bone="Torso")
    vs = skirt(sw, [(0.0, 0.2, 0.18, 0, 0.0), (-0.12, 0.46, 0.4, 0, -0.04), (-0.3, 0.68, 0.6, 0, -0.07),
                    (-0.55, 0.8, 0.72, 0, -0.1), (-0.8, 0.84, 0.74, 0, -0.1)],
               n=22, folds=0.06, nfolds=8, hem=0.18, seed=7,
               hemfn=lambda a: -0.25 * max(0.0, -math.sin(a)) ** 2 + 0.06 * math.cos(2 * a))
    sw.transform(vs, Matrix.Translation(V(0, 0.52, 3.5)) @ G.rot(-28, 0, 0))
    beads = m.part("Necklace", "Bone", bone="Torso")
    for i in range(11):
        a = math.radians(200 + i * 14)
        q = V(math.cos(a) * 0.24, 0.52 + math.sin(a) * -0.26 + 0.05, 3.42 - math.sin(math.radians(i * 180 / 10)) * 0.2)
        beads.ico(0.04 if i != 5 else 0.07, q, subdivisions=1)
    beads.horn(V(0, 0.82, 3.2), (0, 0.15, -1), 0.18, 0.05, segments=5, steps=2)  # a tooth pendant

    # ---- Head: gaunt face, long warty nose, pointed chin, glowing eyes, wild hair, crooked hat
    hc = V(0, 0.86, 3.74)
    head = m.part("HeadSkin", skin, bone="Head")
    head.ball((0.32, 0.34, 0.37), hc, segments=14, rings=10)
    head.ball((0.22, 0.2, 0.15), hc + V(0, 0.14, -0.26), segments=10, rings=6)  # jaw
    head.horn(hc + V(0, 0.28, -0.32), (0, 0.85, -0.25), 0.36, 0.11, curve=(0, 0, 0.08), segments=8, steps=4)  # chin
    nose = head.horn(hc + V(0, 0.3, 0.02), (0, 1, -0.3), 0.62, 0.1, curve=(0, 0, -0.2), segments=8, steps=6)
    for s in (-1, 1):
        head.ball((0.09, 0.07, 0.07), hc + V(s * 0.15, 0.26, -0.08), segments=8, rings=5)  # cheekbones
        ear = head.horn(hc + V(s * 0.3, -0.02, 0.0), (s, -0.3, 0.25), 0.22, 0.07, segments=6, steps=3)
    wart = m.part("Warts", (110, 136, 84), bone="Head")
    wart.ico(0.05, hc + V(0.05, 0.66, -0.07), subdivisions=1)
    wart.ico(0.04, hc + V(-0.03, 0.56, -0.5), subdivisions=1)
    wart.ico(0.035, hc + V(-0.18, 0.3, 0.05), subdivisions=1)
    mouth = m.part("Mouth", (60, 30, 40), bone="Head")
    mouth.ball((0.13, 0.04, 0.025), hc + V(0, 0.33, -0.2), r=(0, 0, 0), segments=8, rings=4)
    mouth.ico(0.022, hc + V(0.05, 0.35, -0.22) + V(0, 0, -0.01), subdivisions=0)
    tooth = m.part("Tooth", (226, 210, 150), bone="Head")
    tooth.horn(hc + V(0.06, 0.35, -0.2), (0, 0.15, -1), 0.08, 0.025, segments=4, steps=1)
    eyes = m.part("Eyes", (210, 255, 90), "Neon", bone="Head")
    for s in (-1, 1):
        eyes.ball((0.08, 0.04, 0.05), hc + V(s * 0.13, 0.31, 0.06), r=(0, s * 8, -s * 18), segments=8, rings=5)
    brow = m.part("Brows", hair_c, bone="Head")
    for s in (-1, 1):
        brow.box((0.15, 0.05, 0.05), hc + V(s * 0.14, 0.31, 0.15), r=(0, s * 22, -s * 16), bevel=0.02, segments=1)
    hair = m.part("Hair", hair_c, bone="Head")
    rng = random.Random(31)
    for i in range(20):
        a = math.radians(-30 + i * 240 / 19 + 150)  # round the sides and back
        start = hc + V(math.cos(a) * 0.3, math.sin(a) * 0.3 - 0.02, 0.2)
        out = V(math.cos(a), math.sin(a), 0)
        ln = rng.uniform(0.5, 0.95)
        pts = [start]
        for k in range(1, 5):
            t = k / 4
            pts.append(start + out * (0.22 * t + rng.uniform(-0.06, 0.06)) + V(0, -0.05 * t, -ln * t)
                       + V(rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 0))
        hair.tube(pts, [0.07, 0.065, 0.05, 0.03, 0.005], segments=5)
    for i in range(6):  # frizz poking out sideways
        s = -1 if i % 2 else 1
        st = hc + V(s * 0.3, rng.uniform(-0.15, 0.1), 0.22)
        hair.horn(st, (s, rng.uniform(-0.4, 0.2), rng.uniform(-0.1, 0.5)), rng.uniform(0.35, 0.5), 0.05,
                  curve=(0, 0, rng.uniform(-0.1, 0.15)), segments=5, steps=3)
    hat = m.part("Hat", (44, 36, 54), "Fabric", bone="Head")
    hb = hc + V(0, -0.04, 0.24)
    vs = hat.lathe([(0.3, 0.0), (0.62, -0.01), (0.9, -0.03), (0.98, -0.02), (0.96, 0.02), (0.6, 0.04),
                    (0.3, 0.05)], a=hb, b=hb + V(0, 0, 0.06), segments=24)
    for v in vs:  # droopy, wavy brim
        d = v.co - hb
        r = (d.x ** 2 + d.y ** 2) ** 0.5
        ang = math.atan2(d.y, d.x)
        v.co.z -= 0.18 * (r / 0.98) ** 2 * (0.7 + 0.5 * math.sin(3 * ang + 0.6))
    cone = [hb + V(0, 0, 0.0), hb + V(0, 0.02, 0.55), hb + V(0, -0.05, 1.08), hb + V(0.07, -0.18, 1.55),
            hb + V(0.24, -0.45, 1.88), hb + V(0.5, -0.68, 1.86)]
    hat.tube(cone, [0.42, 0.36, 0.27, 0.17, 0.08, 0.0], segments=14)
    hband = m.part("HatBand", (110, 74, 48), "Leather", bone="Head")
    sweep(hband, [hb + V(0, 0, 0.05), hb + V(0, 0.003, 0.2)], [0.43, 0.41], n=16, ends=False)
    hband.plate([(-0.12, 0.1), (0.13, 0.12), (0.12, -0.12), (-0.13, -0.1)], 0.03, at=hb + V(-0.22, -0.18, 0.95),
                r=(0, 0, 120))
    bk2 = m.part("HatBuckle", "Gold", "Metal", bone="Head", sharp=40)
    bk2.torus(0.13, 0.03, hb + V(0, 0.43, 0.125), r=G.aim((0, 1, 0), 45), segments=4, sides=4)

    # ---- Arms: ragged bell sleeves, bony green hands with long nails
    for s, n in ((-1, "Left"), (1, "Right")):
        up = m.part(f"{n}Sleeve", robe, "Fabric", bone=f"{n}Arm")
        sweep(up, [sh[s], el[s]], [0.17, 0.15], n=10)
        fa = m.part(f"{n}BellSleeve", robe, "Fabric", bone=f"{n}Forearm")
        d = (wr[s] - el[s]).normalized()
        vs = fa.lathe([(0.15, 0.0), (0.17, 0.3), (0.24, 0.7), (0.3, 0.97), (0.26, 1.0)], a=el[s],
                      b=wr[s] + d * 0.02, segments=12)
        rng = random.Random(40 + s)
        for v in vs:
            if (v.co - el[s]).dot(d) > (wr[s] - el[s]).length * 0.9:
                v.co += d * rng.uniform(-0.12, 0.08)
        skinp = m.part(f"{n}Hand", skin, bone=f"{n}Forearm")
        skinp.limb(wr[s] - d * 0.25, wr[s] + d * 0.02, 0.07, 0.065, segments=8)
        nails = m.part(f"{n}Nails", (52, 40, 44), bone=f"{n}Forearm")
        if s < 0:
            hand(skinp, wr[s], d + V(0, 0.12, -0.1), V(0, 1, 0), s, 0.5, curl=(30, 35, 25), fr=0.05, bony=True,
                 nails=nails, claw=0.14, spread=10)
        else:
            g = hand(skinp, wr[s], d, perp(V(0.42, 0.5, 1), d), s, 0.5, fist=True, fr=0.055, nails=nails, claw=0.07)
            wdir = perp(V(0.42, 0.5, 1), d)
            gnarled_staff(m, "RightForearm", wmat(g, wdir, edge_hint=(1, 0, 0)))
    return m


# ====================================================================================================================
# Necromancer (boss)
# ====================================================================================================================


def glyph(p, c, right, up, size, seed, depth=0.03):
    """A little rune: three or four bars on the plane (right, up) at c."""
    rng = random.Random(seed)
    right, up = V(right).normalized(), V(up).normalized()
    nrm = right.cross(up).normalized()
    bars = [((0.0, 0.0), 90, 1.0)]
    for k in range(rng.randint(2, 3)):
        bars.append(((rng.uniform(-0.25, 0.25), rng.uniform(-0.35, 0.35)), rng.choice((30, -30, 0, 60, -60)),
                     rng.uniform(0.4, 0.7)))
    for (ox, oy), ang, ln in bars:
        a = math.radians(ang)
        dirv = right * math.cos(a) + up * math.sin(a)
        side = nrm.cross(dirv).normalized()
        q = V(c) + right * (ox * size) + up * (oy * size)
        p.box((size * 0.14, depth, size * ln), q, r=_rot_basis(side, nrm, dirv), segments=1)


def skull(bone_p, dark_p, glow_p, c, r, fwd=(0, 1, 0), jaw=True, teeth_p=None):
    """A stylised skull of radius r at c looking along fwd."""
    F = V(fwd).normalized()
    Sd = F.cross(V(0, 0, 1))
    if Sd.length < 1e-3:
        Sd = V(1, 0, 0)
    Sd.normalize()
    U = Sd.cross(F).normalized()
    P = frame(c, Sd * r, F * r, U * r)
    R = _rot_basis(Sd, F, U)
    bone_p.ball((r, r * 1.08, r * 0.95), c, r=R, segments=12, rings=9)
    bone_p.ball((r * 0.78, r * 0.55, r * 0.5), P(0, 0.55, -0.55), r=R, segments=10, rings=6)  # cheeks / maxilla
    if jaw:
        bone_p.ball((r * 0.6, r * 0.5, r * 0.28), P(0, 0.5, -1.0), r=R, segments=10, rings=5)
    for s in (-1, 1):
        dark_p.ball((r * 0.27, r * 0.2, r * 0.25), P(s * 0.36, 0.86, 0.02), r=R, segments=8, rings=5)
        if glow_p is not None:
            glow_p.ball(r * 0.1, P(s * 0.36, 0.98, 0.02), segments=6, rings=4)
    dark_p.ball((r * 0.1, r * 0.1, r * 0.14), P(0, 1.02, -0.3), r=R, segments=6, rings=4)  # nose hole
    if teeth_p is not None:
        for k in range(6):
            x = -0.3 + k * 0.12
            teeth_p.box((r * 0.1, r * 0.08, r * 0.16), P(x, 0.92 - abs(x) * 0.35, -0.75), r=R, segments=1)


def necro_staff(m, bone, M):
    """Black staff topped with a horned skull wreathed in green and purple soul fire. Grip at 0, shaft +Z."""
    shaft = m.part("NStaffShaft", (40, 32, 46), "Wood", bone=bone)
    shaft.cylinder(0.1, 0.12, (0, 0, -2.4), (0, 0, 5.0), segments=8)
    shaft.horn((0, 0, -2.4), (0, 0, -1), 0.4, 0.12, segments=6, steps=2)
    bonep = m.part("NStaffBone", "Bone", bone=bone, sharp=50)
    for z in (-1.2, 1.4, 2.6, 3.6):  # vertebra rings along the shaft
        bonep.lathe([(0.13, 0.0), (0.19, 0.05), (0.19, 0.12), (0.13, 0.17)], a=(0, 0, z), segments=8)
    for s in (-1, 1):  # fork cradling the skull
        bonep.tube([(0, 0, 4.9), (s * 0.35, 0, 5.15), (s * 0.48, 0, 5.6), (s * 0.4, 0.05, 6.05)],
                   [0.09, 0.08, 0.06, 0.02], segments=6)
    dark = m.part("NStaffDark", (16, 12, 20), bone=bone)
    glow_g = m.part("NStaffFireGreen", (120, 255, 150), "Neon", bone=bone, glow={"range": 12, "brightness": 2})
    glow_p = m.part("NStaffFirePurple", (186, 96, 255), "Neon", bone=bone, transparency=0.15)
    sc = V(0, 0, 5.55)
    skull(bonep, dark, glow_g, sc, 0.42, fwd=(0, 1, 0.0), teeth_p=bonep)
    for s in (-1, 1):  # horns on the staff skull
        bonep.horn(sc + V(s * 0.3, 0.05, 0.25), (s, 0.1, 0.8), 0.6, 0.11, curve=(0, 0, 0.15), segments=6, steps=4)
    gold = m.part("NStaffGold", (182, 146, 70), "Metal", bone=bone)
    gold.torus(0.18, 0.05, (0, 0, 4.9), segments=10, sides=4)
    gold.torus(0.16, 0.04, (0, 0, -0.5), segments=10, sides=4)
    gold.torus(0.16, 0.04, (0, 0, 0.5), segments=10, sides=4)
    rng = random.Random(17)
    for i in range(9):  # tongues of soul fire licking up round the skull
        a = 2 * math.pi * i / 9
        d = V(math.cos(a), math.sin(a), 0)
        base = sc + d * 0.32 + V(0, 0, -0.2 + rng.uniform(-0.1, 0.2))
        tgt = glow_g if i % 2 == 0 else glow_p
        tgt.horn(base, d * 0.35 + V(0, 0, 1), rng.uniform(0.7, 1.15), rng.uniform(0.14, 0.2),
                 curve=(-d.x * 0.25, -d.y * 0.25, 0.1), segments=6, steps=4)
    glow_p.horn(sc + V(0, 0, 0.35), (0, 0, 1), 1.2, 0.22, curve=(0.1, 0.1, 0), segments=6, steps=4)
    for k in range(5):  # embers
        a = math.radians(k * 72 + 10)
        glow_g.ico(0.06, sc + V(math.cos(a) * 0.75, math.sin(a) * 0.75, 0.3 + 0.3 * math.sin(k * 1.7)),
                   subdivisions=0)
    to_world([shaft, bonep, dark, glow_g, glow_p, gold], M)


def tome(cover, pages, rune, c, size, rot, open_=False, seed=1):
    """A floating spell book. rot: Euler degrees."""
    R = G.rot(*rot)
    w, h, t = size * 0.8, size, size * 0.28

    def P(x, y, z):
        return V(c) + (R @ V(x, y, z).to_4d()).to_3d()

    if not open_:
        for sy in (-1, 1):
            cover.box((w, t * 0.16, h), P(0, sy * t * 0.42, 0), r=R, bevel=0.02, segments=1)
        cover.box((w * 0.12, t, h), P(-w * 0.47, 0, 0), r=R, bevel=0.02, segments=1)  # spine
        pages.box((w * 0.92, t * 0.7, h * 0.92), P(w * 0.03, 0, 0), r=R, segments=1)
        for k in range(2):  # corner guards
            cover.box((w * 0.2, t * 1.05, h * 0.18), P(w * 0.42, 0, (k * 2 - 1) * h * 0.42), r=R, segments=1)
        glyph(rune, P(w * 0.05, t * 0.52, 0), R @ V(1, 0, 0), R @ V(0, 0, 1), size * 0.5, seed, depth=0.03)
    else:
        for sx in (-1, 1):
            Rh = R @ G.rot(0, 0, sx * 14)
            cover.box((w, t * 0.12, h), P(sx * w * 0.5, -t * 0.1, 0), r=Rh, bevel=0.02, segments=1)
            pages.box((w * 0.94, t * 0.3, h * 0.94), P(sx * w * 0.48, t * 0.14, 0), r=Rh, segments=1)
            glyph(rune, P(sx * w * 0.5, t * 0.32, 0), Rh @ V(1, 0, 0), Rh @ V(0, 0, 1), size * 0.36, seed + sx,
                  depth=0.02)


NECRO_TORSO = [
    (5.0, 0.72, 0.5, 0.48, 0.0),
    (5.6, 0.82, 0.58, 0.55, 0.0),
    (6.3, 1.0, 0.66, 0.62, 0.02),
    (6.9, 1.12, 0.66, 0.66, 0.0),
    (7.25, 0.95, 0.56, 0.6, -0.02),
    (7.5, 0.45, 0.38, 0.4, 0.0),
]


def necromancer():
    m = G.Model("Necromancer", "Enemy", rig="Floater", hip=1.5,
                meta={"Level": 30, "Rarity": "Legendary", "Boss": True})
    robe = (72, 46, 98)
    robe2 = (70, 62, 84)
    hood_c = (48, 34, 62)
    gold_c = (182, 146, 70)
    green = (110, 255, 150)
    purple = (186, 96, 255)
    m.bone("Body", (0, 0, 5.4))
    m.bone("Head", (0, 0.05, 7.45))
    m.bone("Cape", (0, -0.5, 7.15))
    sh = {s: V(s * 1.12, 0.0, 7.0) for s in (-1, 1)}
    el = {s: V(s * 1.42, 0.05, 5.8) for s in (-1, 1)}
    wr = {-1: V(-1.55, 0.4, 4.8), 1: V(1.62, 0.78, 5.0)}
    for s, n in ((-1, "Left"), (1, "Right")):
        m.bone(f"{n}Arm", sh[s])
        m.bone(f"{n}Forearm", el[s])

    # ---- Robes: an open outer robe over a lighter inner robe, both torn into trailing wisps
    rb = m.part("Robe", robe, "Fabric", bone="Body")
    loft_body(rb, NECRO_TORSO, n=18)
    drape(rb, [(5.35, 0.92, 0.66, 0, 0.0, 104, 436), (4.6, 1.05, 0.8, 0, -0.02, 106, 434),
               (3.6, 1.25, 0.98, 0, -0.04, 108, 432), (2.7, 1.42, 1.12, 0, -0.06, 110, 430),
               (2.0, 1.56, 1.24, 0, -0.08, 112, 428)], n=30, thick=0.07, folds=0.05, nfolds=8, hem=0.55, seed=12)
    inner = m.part("InnerRobe", robe2, "Fabric", bone="Body")
    skirt(inner, [(5.2, 0.82, 0.6, 0, 0.0), (4.4, 0.95, 0.72, 0, 0.0), (3.4, 1.12, 0.88, 0, 0.0),
                  (2.5, 1.26, 1.02, 0, 0.0), (1.7, 1.34, 1.1, 0, 0.0)], n=26, folds=0.05, nfolds=9, hem=0.5, seed=13)
    wisp = m.part("Wisps", (120, 70, 170), "Neon", bone="Body", transparency=0.35)
    rng = random.Random(14)
    for i in range(12):
        a = 2 * math.pi * i / 12 + rng.uniform(-0.15, 0.15)
        rr = 1.25 + rng.uniform(-0.1, 0.1)
        base = V(math.cos(a) * rr, math.sin(a) * rr * 0.85, 1.95 + rng.uniform(-0.25, 0.2))
        sw = 0.5 * (1 if i % 2 else -1)
        pts = [base, base + V(math.cos(a) * 0.2, math.sin(a) * 0.2, -0.45),
               base + V(math.cos(a + sw) * 0.35, math.sin(a + sw) * 0.35, -0.9),
               base + V(math.cos(a + 2 * sw) * 0.3, math.sin(a + 2 * sw) * 0.3, -1.35)]
        wisp.tube(pts, [0.28, 0.2, 0.1, 0.0], segments=7)
    trim = m.part("Trim", gold_c, "Metal", bone="Body", sharp=40)
    for a in (104, 436 - 360):  # gold piping down the opening of the outer robe
        pts = []
        for z in (5.35, 4.6, 3.6, 2.7, 2.15):
            rx, ry = {5.35: (0.92, 0.66), 4.6: (1.05, 0.8), 3.6: (1.25, 0.98), 2.7: (1.42, 1.12),
                      2.15: (1.53, 1.21)}[z]
            cy = {5.35: 0.0, 4.6: -0.02, 3.6: -0.04, 2.7: -0.06, 2.15: -0.075}[z]
            pts.append(V(math.cos(math.radians(a)) * rx, cy + math.sin(math.radians(a)) * ry, z))
        trim.tube(pts, 0.055, segments=5)
    belt(trim, NECRO_TORSO, 5.1, 0.16, 0.05, off=0.02, n=22)
    sash = m.part("Sash", (96, 22, 38), "Fabric", bone="Body")
    drape(sash, [(5.05, 0.84, 0.64, 0, 0.0, 80, 100), (4.0, 1.0, 0.8, 0, 0.0, 81, 99), (3.0, 1.14, 0.93, 0, 0.0, 82, 98),
                 (2.2, 1.24, 1.03, 0, 0.0, 83, 97)], n=4, thick=0.05, hem=0.15, seed=4)
    ggl = m.part("GreenGlow", green, "Neon", bone="Body", glow={"range": 10, "brightness": 1.5})
    for i, z in enumerate((4.6, 3.95, 3.3, 2.7)):  # runes down the sash
        ry = {4.6: 0.8, 3.95: 0.86, 3.3: 0.96, 2.7: 1.08}[z]
        glyph(ggl, V(0, ry + 0.06, z), (1, 0, 0), (0, 0.15, 1), 0.3, 70 + i, depth=0.04)

    # chest cavity: the robe parts over a glowing ribcage
    bones = m.part("Bones", (226, 216, 190), bone="Body", sharp=50)
    dark = m.part("Shadow", (14, 10, 20), bone="Body")
    cav = V(0, 0.6, 6.35)
    dark.ball((0.5, 0.16, 0.66), cav, segments=12, rings=8)  # the dark hollow where the robe parts
    ggl.ball((0.2, 0.12, 0.2), cav + V(0, 0.08, -0.08), segments=10, rings=7)  # the soul
    bones.box((0.11, 0.08, 0.95), cav + V(0, 0.2, 0.1), r=(-6, 0, 0), bevel=0.03, segments=1)  # sternum
    for k in range(4):
        z = 6.82 - k * 0.24
        for s in (-1, 1):
            pts = [V(s * 0.06, 0.82, z), V(s * 0.24, 0.8, z - 0.04), V(s * 0.4, 0.72, z - 0.1),
                   V(s * 0.52, 0.6, z - 0.17)]
            bones.tube(pts, [0.05, 0.05, 0.045, 0.035], segments=5)
    # mantle and bone pauldrons
    mant = m.part("Mantle", hood_c, "Fabric", bone="Body")
    skirt(mant, [(7.62, 0.42, 0.36, 0, 0.0), (7.45, 0.82, 0.6, 0, -0.02), (7.2, 1.2, 0.8, 0, -0.04),
                 (6.85, 1.38, 0.9, 0, -0.06), (6.45, 1.42, 0.94, 0, -0.06)], n=26, folds=0.05, nfolds=9, hem=0.3,
          seed=15, hemfn=lambda a: -0.3 * max(0.0, -math.sin(a)) + 0.6 * max(0.0, math.sin(a)) ** 4)
    for s in (-1, 1):
        c = V(s * 1.15, -0.05, 7.25)
        vs = bones.ball((0.62, 0.62, 0.48), c, segments=14, rings=8)
        shell(bones, vs, [(c - V(0, 0, 0.05), (-s * 0.5, 0, -1))], 0.07)
        for k, (dy, ln) in enumerate(((-0.25, 0.85), (0.05, 1.05), (0.32, 0.75))):  # spikes
            bones.horn(c + V(s * 0.25, dy, 0.32), (s * 0.55, dy * 0.6, 1), ln, 0.12, curve=(s * 0.1, 0, -0.08),
                       segments=6, steps=4)
        skull(bones, dark, ggl, c + V(s * 0.38, 0.32, -0.08), 0.22, fwd=(s * 0.4, 1, 0.1))
    trim.torus(0.42, 0.05, V(0, 0.02, 7.55), segments=16, sides=4)  # collar ring

    # floating tomes and skulls orbiting the body, and a rune circle under the hem
    covers = m.part("TomeCovers", (92, 30, 44), "Leather", bone="Body")
    pages = m.part("TomePages", (232, 220, 186), bone="Body")
    tome(covers, pages, ggl, V(-2.45, 0.9, 6.4), 1.0, (8, 0, 30), open_=True, seed=81)
    tome(covers, pages, ggl, V(2.6, -0.9, 7.0), 0.9, (12, -20, -40), seed=82)
    tome(covers, pages, ggl, V(-2.0, -1.7, 4.0), 0.85, (-10, 25, 120), seed=83)
    for i, (a, z, rr) in enumerate(((60, 4.2, 2.3), (200, 5.4, 2.2), (320, 3.3, 2.1))):
        ang = math.radians(a)
        c = V(math.cos(ang) * rr, math.sin(ang) * rr, z)
        skull(bones, dark, ggl, c, 0.4, fwd=V(math.cos(ang), math.sin(ang), 0.15), teeth_p=bones)
    pgl = m.part("PurpleGlow", purple, "Neon", bone="Body", transparency=0.1)
    pgl.torus(1.75, 0.045, V(0, 0, 0.9), segments=36, sides=4)
    pgl.torus(1.45, 0.03, V(0, 0, 0.9), segments=32, sides=4)
    for i in range(8):
        a = math.radians(i * 45 + 22)
        c = V(math.cos(a) * 1.6, math.sin(a) * 1.6, 0.92)
        glyph(pgl, c, V(-math.sin(a), math.cos(a), 0), V(math.cos(a), math.sin(a), 0), 0.22, 90 + i, depth=0.03)

    # ---- Cape: torn, hanging down the back
    cape = m.part("Cape", hood_c, "Fabric", bone="Cape")
    drape(cape, [(7.3, 0.9, 0.62, 0, -0.08, -15, -165), (6.4, 1.15, 0.8, 0, -0.18, -20, -160),
                 (5.0, 1.25, 0.95, 0, -0.3, -22, -158), (3.6, 1.42, 1.12, 0, -0.42, -24, -156),
                 (2.4, 1.58, 1.26, 0, -0.52, -26, -154)], n=21, thick=0.06, folds=0.07, nfolds=4, hem=0.6, seed=16)

    # ---- Head: skull face in a deep tattered hood, crown of bone spikes
    hc = V(0, 0.28, 8.08)
    hd_bone = m.part("Skull", (226, 216, 190), bone="Head", sharp=60)
    hd_dark = m.part("HoodVoid", (12, 8, 16), bone="Head")
    hd_glow = m.part("EyeFlames", green, "Neon", bone="Head", glow={"range": 8, "brightness": 2})
    skull(hd_bone, hd_dark, hd_glow, hc, 0.42, fwd=(0, 1, -0.05), teeth_p=hd_bone)
    for s in (-1, 1):  # eye flames trailing up
        hd_glow.horn(hc + V(s * 0.15, 0.44, 0.04), (s * 0.3, -0.2, 1), 0.32, 0.06, segments=5, steps=3)
    hood = m.part("Hood", hood_c, "Fabric", bone="Head")
    hcc = hc + V(0, -0.08, 0.1)
    hr = V(0.74, 0.78, 0.82)

    def hood_shape(vs, k):
        for v in vs:
            d = v.co - hcc
            back = max(0.0, -d.y / hr.y)
            up = max(0.0, d.z / hr.z)
            v.co.y -= 0.42 * k * back ** 2 * (0.3 + up)
            v.co.z += 0.5 * k * up ** 3 * max(0.0, 1 - abs(d.x) / hr.x)  # peaked top
            v.co.x *= 1.0 + 0.15 * max(0.0, -d.z / hr.z)

    vs = hood.ball(tuple(hr), hcc, segments=20, rings=13)
    hood_shape(vs, 1.0)
    vs = shell(hood, vs, [(hc + V(0, 0.42, 0), (0, 1, -0.45)), (hc + V(0, 0, -0.62), (0, 0, -1))], 0.06)
    rng = random.Random(19)
    for v in vs:  # tattered front edge
        if (v.co - hc).y > 0.3:
            v.co += V(rng.uniform(-0.04, 0.04), rng.uniform(-0.06, 0.06), rng.uniform(-0.08, 0.04))
    vs = hd_dark.ball(tuple(hr - V(0.09, 0.09, 0.09)), hcc, segments=14, rings=10)
    hood_shape(vs, 0.9)
    shell(hd_dark, vs, [(hc + V(0, 0.3, 0), (0, 1, -0.45)), (hc + V(0, 0, -0.55), (0, 0, -1))], 0.03)
    crown = m.part("BoneCrown", (226, 216, 190), bone="Head", sharp=50)
    cc = hc + V(0, 0.0, 0.62)
    crown.torus(0.66, 0.07, cc, r=(-10, 0, 0), segments=20, sides=5)
    for i in range(9):
        a = math.radians(90 + (i - 4) * 32)
        h = 0.95 - abs(i - 4) * 0.12
        base = cc + V(math.cos(a) * 0.66, math.sin(a) * 0.66 * 0.98, 0.04 - math.sin(a) * 0.1)
        crown.horn(base, V(math.cos(a) * 0.35, math.sin(a) * 0.35, 1), h, 0.1 + (0.03 if i == 4 else 0),
                   curve=(math.cos(a) * 0.08, math.sin(a) * 0.08, 0), segments=6, steps=4)
    cgem = m.part("CrownGem", purple, "Neon", bone="Head")
    cgem.gem(0.11, cc + V(0, 0.68, 0.0), r=(90, 0, 0), facets=6)

    # ---- Arms: tattered bell sleeves, skeletal hands
    for s, n in ((-1, "Left"), (1, "Right")):
        up = m.part(f"{n}Sleeve", robe, "Fabric", bone=f"{n}Arm")
        sweep(up, [sh[s], el[s]], [0.42, 0.36], n=12)
        fa = m.part(f"{n}BellSleeve", robe, "Fabric", bone=f"{n}Forearm")
        d = (wr[s] - el[s]).normalized()
        vs = fa.lathe([(0.36, 0.0), (0.4, 0.3), (0.55, 0.7), (0.66, 0.95), (0.6, 1.0)], a=el[s] - d * 0.05,
                      b=wr[s] - d * 0.05, segments=16)
        rng = random.Random(50 + s)
        L = (wr[s] - el[s]).length
        for v in vs:
            if (v.co - el[s]).dot(d) > L * 0.85:
                v.co += d * rng.choice((-0.25, 0.05, 0.18)) + V(0, 0, -0.05)
        cuff = m.part(f"{n}SleeveTrim", gold_c, "Metal", bone=f"{n}Forearm")
        cuff.torus(0.37, 0.05, el[s] + d * 0.15, r=G.aim(d), segments=14, sides=4)
        hb = m.part(f"{n}BoneHand", (226, 216, 190), bone=f"{n}Forearm")
        hb.limb(wr[s] - d * 0.45, wr[s], 0.07, 0.06, segments=6)
        hb.limb(wr[s] - d * 0.45 + V(0, 0.07, 0), wr[s] + V(0, 0.05, 0), 0.05, 0.045, segments=6)
        if s < 0:
            hand(hb, wr[s], d + V(0, 0.15, -0.05), V(0, 1, 0), s, 0.85, curl=(25, 30, 25), fr=0.055, bony=True,
                 nails=hb, claw=0.12, spread=12)
            hd = wr[s] + d * 0.25 + V(0, 0.3, -0.05)
            for k in range(4):  # wisps of green magic dripping from the open hand
                a = math.radians(k * 90 + 20)
                ggl_hand = m.part("LeftHandMagic", green, "Neon", bone="LeftForearm") if k == 0 else ggl_hand
                ggl_hand.horn(hd + V(math.cos(a) * 0.15, math.sin(a) * 0.15, 0), (math.cos(a) * 0.3, math.sin(a) * 0.3,
                                                                                  1), 0.5, 0.07, segments=5, steps=3)
            ggl_hand.ball(0.16, hd, segments=10, rings=7)
        else:
            g = hand(hb, wr[s], d, perp(V(0.3, 0.55, 1), d), s, 0.85, fist=True, fr=0.06, bony=True, nails=hb,
                     claw=0.08)
            wdir = perp(V(0.3, 0.55, 1), d)
            necro_staff(m, "RightForearm", wmat(g, wdir, edge_hint=(1, 0, 0)))
    return m


# ====================================================================================================================

models = []
if G.wanted("Bandit"):
    models.append(bandit("Bandit"))
if G.wanted("BanditArcher"):
    models.append(bandit("BanditArcher", archer=True))
if G.wanted("Troll"):
    models.append(troll())
if G.wanted("Demon"):
    models.append(demon())
if G.wanted("Minotaur"):
    models.append(minotaur())
if G.wanted("Witch"):
    models.append(witch())
if G.wanted("Necromancer"):
    models.append(necromancer())

G.save_batch("Floor1MobsD", models, "Enemies")
