# Floor 1 mobs, batch C: goblin-kin, kobold, gnoll, imp and the undead (AGENTS.md > Models, tools/blender/README.md).
#
#   blender --background --factory-startup --python tools/blender/build_floor1_mobs_c.py -- [--preview <folder>] [--only A,B]
#
# Writes art/Enemies/Floor1MobsC.blend/.fbx and src/server/Modules/AssetManifests/Floor1MobsC.luau.
# Models: Goblin, GoblinArcher, Hobgoblin, GoblinKing (boss), Kobold, Gnoll, Imp, Zombie (+ RisenDead recolour).
# All use the Biped rig, face +Y, stand on z = 0, and hold their weapon in the right hand (the archer's bow in the left).
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402
from mathutils import Matrix  # noqa: E402

G.reset()

X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
SIDES = ((-1, "Left"), (1, "Right"))


# --------------------------------------------------------------------------------------------------------------------
# Small vector helpers


def nz(v):
    v = V(v)
    return v.normalized() if v.length > 1e-9 else V(0, 0, 1)


def orth(v, axis):
    """v with its component along axis removed, normalised."""
    v, axis = V(v), nz(axis)
    return nz(v - axis * v.dot(axis))


def rotv(v, axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, nz(axis)) @ V(v)


def basis(x, y, z):
    """4x4 rotation whose columns are x, y, z."""
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2] = x[i], y[i], z[i]
    return m


def frame_z(zdir, xhint):
    """Rotation with local +Z along zdir and local +X as close to xhint as possible."""
    z = nz(zdir)
    x = orth(xhint, z)
    return basis(x, z.cross(x), z)


def lerp(a, b, t):
    return a + (b - a) * t


def seg(n, res):
    return max(4, int(round(n * res)))


# Detail level for the model being built (each builder sets it): scales the default segment counts so fodder stays
# inside its triangle budget and the boss gets rounder shapes.
QUALITY = {"q": 1.0}


def qs(n):
    return seg(n, QUALITY["q"])


def ground(m):
    """Nothing pokes below the ground plane (claws, soles, cape hems)."""
    for p in m.parts:
        for v in p.bm.verts:
            if v.co.z < 0.0:
                v.co.z = 0.0
    return m


def scale_model(m, k):
    """Scales a finished model about the ground point under its origin (parts, bone pivots and hip height)."""
    S = Matrix.Diagonal((k, k, k, 1.0))
    for p in m.parts:
        p.transform(list(p.bm.verts), S)
    m.bones = {b: V(pv) * k for b, pv in m.bones.items()}
    m.hip = m.hip * k
    return m


def on_ellipsoid(c, radii, direction, off=0.0):
    """The point where a ray from c along direction leaves the ellipsoid (c, radii), pushed out by off."""
    d = nz(direction)
    t = 1.0 / math.sqrt((d.x / radii[0]) ** 2 + (d.y / radii[1]) ** 2 + (d.z / radii[2]) ** 2)
    return V(c) + d * (t + off)


# --------------------------------------------------------------------------------------------------------------------
# Body shapes


def st(z, cy, rx, ryf, ryb=None, cx=0.0, pw=2.0, tilt=0.0):
    """One horizontal body cross-section: centre (cx, cy, z), half width rx, depth ryf to the front and ryb to the
    back. pw > 2 makes it boxier. tilt (degrees) dips the front of the ring."""
    return dict(z=z, cx=cx, cy=cy, rx=rx, ryf=ryf, ryb=ryf if ryb is None else ryb, pw=pw, tilt=tilt)


def _ring_xy(rx, ryf, ryb, pw, a):
    c, s = math.cos(a), math.sin(a)
    e = 2.0 / pw
    return math.copysign(abs(c) ** e, c) * rx, math.copysign(abs(s) ** e, s) * (ryf if s > 0 else ryb)


def ring_of(S, n, off=0.0):
    pts = []
    for i in range(n):
        x, y = _ring_xy(S["rx"] + off, S["ryf"] + off, S["ryb"] + off, S["pw"], 2 * math.pi * i / n)
        p = V(x, y, 0)
        if S["tilt"]:
            p = rotv(p, X, -S["tilt"])
        pts.append(V(S["cx"], S["cy"], S["z"]) + p)
    return pts


def body(p, stations, n=14, cap=True):
    """Lofts a torso (or belly, pelvis, snout...) through st() cross-sections."""
    return p.loft([ring_of(S, n) for S in stations], cap_start=cap, cap_end=cap)


def surf(stations, z, ang, off=0.0):
    """A point on a body() surface at height z and angle ang (0 = right, 90 = front, 180 = left, 270 = back)."""
    S0 = S1 = stations[0] if z < stations[0]["z"] else stations[-1]
    for a, b in zip(stations, stations[1:]):
        if a["z"] <= z <= b["z"]:
            S0, S1 = a, b
            break
    t = 0.0 if S1["z"] == S0["z"] else (z - S0["z"]) / (S1["z"] - S0["z"])
    S = {k: lerp(S0[k], S1[k], t) for k in ("cx", "cy", "rx", "ryf", "ryb", "pw", "tilt")}
    x, y = _ring_xy(S["rx"] + off, S["ryf"] + off, S["ryb"] + off, S["pw"], math.radians(ang))
    q = V(x, y, 0)
    if S["tilt"]:
        q = rotv(q, X, -S["tilt"])
    return V(S["cx"], S["cy"], z) + q


def surf_n(stations, z, ang):
    """Rough outward normal of a body() surface."""
    return nz(surf(stations, z, ang, 0.1) - surf(stations, z, ang, 0.0))


def skirt(p, stations, n=16, thick=0.04, jag=0.0, seed=3):
    """A hollow, open-ended loft with real thickness (skirts, tunics, collars, cowls). jag rags the bottom hem."""
    outer = [ring_of(S, n) for S in stations]
    inner = [ring_of(S, n, off=-thick) for S in stations]
    if jag:
        rng = random.Random(seed)
        for i in range(n):
            dz = (jag if i % 2 else -jag * 0.5) + rng.uniform(-jag * 0.35, jag * 0.35)
            outer[-1][i].z += dz
            inner[-1][i].z += dz
    return p.loft(outer + inner[::-1] + [outer[0]], cap_start=False, cap_end=False)


def sleeve(p, a, b, r0, r1, thick=0.035, jag=0.0, n=12, rings=3, seed=2, flare=0.0):
    """A hollow tube round a limb from a to b (sleeves, trouser legs, boot cuffs). jag rags the b end."""
    a, b = V(a), V(b)
    ax = nz(b - a)
    xh = (1, 0, 0) if abs(ax.x) < 0.9 else (0, 1, 0)
    outer, inner = [], []
    for i in range(rings):
        t = i / (rings - 1)
        c = a + (b - a) * t
        r = lerp(r0, r1, t) + flare * t * t
        outer.append(circle(c, ax, r, n, xhint=xh))
        inner.append(circle(c, ax, r - thick, n, xhint=xh))
    if jag:
        rng = random.Random(seed)
        for i in range(n):
            d = ax * ((jag if i % 2 else -jag * 0.4) + rng.uniform(-jag * 0.3, jag * 0.3))
            outer[-1][i] = outer[-1][i] + d
            inner[-1][i] = inner[-1][i] + d
    return p.loft(outer + inner[::-1] + [outer[0]], cap_start=False, cap_end=False)


def capsule(p, a, b, r0, r1=None, bulge=0.0, bulge_at=0.4, n=None, body_rings=3, flat=1.0, up=(0, 0, 1)):
    """A smooth rounded limb from a to b (radius r0 -> r1) with an optional muscle bulge."""
    n = n or qs(10)
    a, b = V(a), V(b)
    r1 = r0 if r1 is None else r1
    d = b - a
    u = nz(d)
    pts, rad = [], []
    for phi in (28, 62):
        pts.append(a - u * r0 * math.cos(math.radians(phi)))
        rad.append(r0 * math.sin(math.radians(phi)))
    for i in range(body_rings + 1):
        t = i / body_rings
        pts.append(a + d * t)
        rad.append(lerp(r0, r1, t) + bulge * math.exp(-(((t - bulge_at) / 0.3) ** 2)))
    for phi in (62, 28):
        pts.append(b + u * r1 * math.cos(math.radians(phi)))
        rad.append(r1 * math.sin(math.radians(phi)))
    prof = None
    if flat != 1.0:
        prof = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n) * flat) for i in range(n)]
    return p.tube(pts, rad, segments=n, profile=prof, up=up)


def slab(p, grid, thick):
    """A thick sheet through a grid of points (rows x cols): capes, flaps, armour plates, wing membranes."""
    rows, cols = len(grid), len(grid[0])
    g = [[V(q) for q in row] for row in grid]

    def nrm(i, j):
        du = g[i][min(j + 1, cols - 1)] - g[i][max(j - 1, 0)]
        dv = g[min(i + 1, rows - 1)][j] - g[max(i - 1, 0)][j]
        nv = du.cross(dv)
        return nv.normalized() if nv.length > 1e-9 else V(0, 1, 0)

    def make():
        A = [[p.bm.verts.new(g[i][j] + nrm(i, j) * thick * 0.5) for j in range(cols)] for i in range(rows)]
        B = [[p.bm.verts.new(g[i][j] - nrm(i, j) * thick * 0.5) for j in range(cols)] for i in range(rows)]
        for i in range(rows - 1):
            for j in range(cols - 1):
                p.bm.faces.new([A[i][j], A[i][j + 1], A[i + 1][j + 1], A[i + 1][j]])
                p.bm.faces.new([B[i][j], B[i + 1][j], B[i + 1][j + 1], B[i][j + 1]])
        edge = ([(0, j) for j in range(cols)] + [(i, cols - 1) for i in range(1, rows)]
                + [(rows - 1, j) for j in range(cols - 2, -1, -1)] + [(i, 0) for i in range(rows - 2, 0, -1)])
        for k in range(len(edge)):
            (i0, j0), (i1, j1) = edge[k], edge[(k + 1) % len(edge)]
            p.bm.faces.new([A[i0][j0], A[i1][j1], B[i1][j1], B[i0][j0]])

    return p._track(make)


def surf_plate(p, stations, z0, z1, a0, a1, off, thick, rows=4, cols=5, inset=None):
    """An armour plate (or patch) lying on a body() surface between heights z0..z1 and angles a0..a1.
    inset(u, v) -> 0..1 can pull grid points in to shape the outline. Returns the border points."""
    grid = []
    for i in range(rows):
        v = i / (rows - 1)
        row = []
        for j in range(cols):
            u = j / (cols - 1)
            z, a = lerp(z0, z1, v), lerp(a0, a1, u)
            row.append(surf(stations, z, a, off))
        grid.append(row)
    slab(p, grid, thick)
    border = [grid[0][j] for j in range(cols)] + [grid[i][cols - 1] for i in range(1, rows)]
    border += [grid[rows - 1][j] for j in range(cols - 2, -1, -1)] + [grid[i][0] for i in range(rows - 2, 0, -1)]
    return border, grid


RRECT = [(1, 0.55), (0.55, 1), (-0.55, 1), (-1, 0.55), (-1, -0.55), (-0.55, -1), (0.55, -1), (1, -0.55)]
RRECT6 = [(1, 0.6), (0, 1), (-1, 0.6), (-1, -0.6), (0, -1), (1, -0.6)]
RRECT4 = [(1, 0.75), (-1, 0.75), (-1, -0.75), (1, -0.75)]


def band(p, pts, width, thick, centre=None, prof=RRECT6):
    """A closed flat band through a loop of points (belts, straps round a body, wraps round a limb)."""
    pts = [V(q) for q in pts]
    n = len(pts)
    c = V(centre) if centre is not None else sum(pts, V()) / n
    rings = []
    for i in range(n):
        tng = nz(pts[(i + 1) % n] - pts[i - 1])
        out = orth(pts[i] - c, tng)
        up = out.cross(tng)
        rings.append([pts[i] + out * x * thick * 0.5 + up * y * width * 0.5 for x, y in prof])
    return p.loft(rings + [rings[0]], cap_start=False, cap_end=False)


def circle(c, axis, r, n=12, xhint=(1, 0, 0), rx=None):
    ax = nz(axis)
    xh = V(xhint) if abs(ax.dot(nz(xhint))) < 0.95 else V(0, 1, 0)
    m = frame_z(ax, xh)
    rx = r if rx is None else rx
    return [V(c) + (m @ V(math.cos(2 * math.pi * i / n) * rx, math.sin(2 * math.pi * i / n) * r, 0))
            for i in range(n)]


def wrap(p, c, axis, r, width, thick=0.035, n=None, tilt=0.0):
    """A band wrapped round a limb at c (axis = limb direction)."""
    n = n or qs(10)
    ax = nz(axis)
    if tilt:
        ax = rotv(ax, orth((1, 0, 0) if abs(ax.x) < 0.9 else (0, 1, 0), ax), tilt)
    return band(p, circle(c, ax, r, n), width, thick, centre=c, prof=RRECT4)


def strap(p, pts, width, thick, up=(0, 1, 0)):
    """A flat strap along a path (up = the direction its flat side faces)."""
    k = thick / width
    prof = [(x, y * k) for x, y in RRECT6]
    return p.tube(pts, width * 0.5, profile=prof, up=up)


def tri_fan_slab(p, hub, ends, thick, sag=(0, 0, 0), mid=0.55):
    """A membrane fanned out from hub to each point in ends (bat wings). sag bows the middle of each spoke."""
    hub = V(hub)
    grid = []
    for e in ends:
        e = V(e)
        d = e - hub
        grid.append([hub + d * 0.02, hub + d * mid + V(sag), e])
    return slab(p, grid, thick)


def chain(p, pts, link=0.16, r=0.06, wire=0.022, sides=4, segs=8):
    """A chain of alternating links along a path."""
    pts = [V(q) for q in pts]
    total = sum((b - a).length for a, b in zip(pts, pts[1:]))
    count = max(2, int(total / link))
    k = 0
    for i in range(count):
        s = (i + 0.5) / count * total
        acc = 0.0
        for a, b in zip(pts, pts[1:]):
            L = (b - a).length
            if acc + L >= s:
                t = (s - acc) / L
                pos = a + (b - a) * t
                tng = nz(b - a)
                break
            acc += L
        # Each link is a stretched ring in a plane containing the path; alternate links turn 90 degrees.
        side = orth((0, 0, 1) if abs(tng.z) < 0.9 else (1, 0, 0), tng)
        if k % 2:
            side = tng.cross(side)
        m = basis(side, side.cross(tng) * -1, tng)
        vs = p.torus(r, wire, at=(0, 0, 0), segments=segs, sides=sides)
        p.transform(vs, Matrix.Diagonal((1.0, 1.0, 1.0, 1.0)))
        for v in vs:
            loc = V(v.co.x, v.co.y * 0.0 + v.co.z, v.co.y * 1.45)
            v.co = pos + (m @ loc)
        k += 1


# --------------------------------------------------------------------------------------------------------------------
# Hands and feet


def hand_open(p, wrist, down, palm, side, s=1.0, nf=4, curl=(14, 28, 30), spread=0.3, fr=0.05, fat=1.0,
              thumb=True, flen=1.0, fingers_out=None, fseg=None):
    """A relaxed hand hanging from the wrist. palm = the direction the palm faces. Returns [(tip, dir)] per digit."""
    fseg = fseg or max(5, qs(6))
    d = nz(down)
    n = orth(palm, d)
    t = d.cross(n) * side
    wrist = V(wrist)
    L, W, T = 0.3 * s, 0.28 * s * fat, 0.12 * s * fat
    p.ball((W * 0.5, T * 0.5, L * 0.55), wrist + d * L * 0.5, r=basis(t, n, d), segments=qs(10), rings=qs(7))
    fr = fr * s * fat
    tips = []
    for k in range(nf):
        u = (k / (nf - 1) - 0.5) if nf > 1 else 0.0
        base = wrist + d * L * 0.9 + t * (u * W * 0.78)
        fd = nz(d + t * u * spread)
        f = (1.0 - 0.4 * abs(u - 0.12)) * flen
        lens = [0.13 * s * f, 0.1 * s * f, 0.07 * s * f]
        cur, ang, dd = base, 0.0, fd
        pts = [base]
        for j in range(3):
            ang += curl[j]
            dd = fd * math.cos(math.radians(ang)) + n * math.sin(math.radians(ang))
            cur = cur + dd * lens[j]
            pts.append(cur)
        pts.append(cur + dd * fr * 0.7)
        p.tube(pts, [fr, fr * 0.96, fr * 0.88, fr * 0.8, fr * 0.35], segments=fseg)
        tips.append((cur, dd))
        if fingers_out is not None:
            fingers_out.append(pts)
    if thumb:
        tb = wrist + d * L * 0.28 + t * W * 0.4 + n * T * 0.25
        td = nz(d * 0.55 + t * 0.6 + n * 0.55)
        t1 = tb + td * 0.12 * s * flen
        td2 = nz(td + n * 0.35 + d * 0.45)
        t2 = t1 + td2 * 0.1 * s * flen
        p.tube([tb, t1, t2, t2 + td2 * fr * 0.7], [fr * 1.25, fr * 1.12, fr * 0.95, fr * 0.4], segments=fseg)
        tips.append((t2, td2))
    return tips


def hand_grip(p, wrist, down, shaft, side, s=1.0, nf=4, shaft_r=0.07, fr=0.05, fat=1.0, fingers_out=None,
              fseg=None):
    """A fist closed round a shaft. Returns (shaft centre, shaft direction, digit tips)."""
    fseg = fseg or max(5, qs(6))
    d = nz(down)
    t = orth(shaft, d)
    n = t.cross(d) * side
    L, W, T = 0.3 * s, 0.28 * s * fat, 0.13 * s * fat
    wrist = V(wrist)
    p.ball((W * 0.5, T * 0.5, L * 0.55), wrist + d * L * 0.48, r=basis(t, n, d), segments=qs(10), rings=qs(7))
    fr = fr * s * fat
    c = wrist + d * L * 0.84 + n * (T * 0.42 + shaft_r)
    rho = shaft_r + fr * 1.05
    tips = []
    for k in range(nf):
        u = (k / (nf - 1) - 0.5) if nf > 1 else 0.0
        ck = c + t * (u * W * 0.86)
        knuckle = wrist + d * L * 0.9 + t * (u * W * 0.86)
        pts = [knuckle]
        for phi in (65, 120, 175, 230):
            a = math.radians(phi)
            pts.append(ck + (-n * math.cos(a) + d * math.sin(a)) * rho)
        p.tube(pts, [fr * 1.08, fr * 1.04, fr, fr * 0.95, fr * 0.7], segments=fseg)
        tips.append((pts[-1], nz(pts[-1] - pts[-2])))
        if fingers_out is not None:
            fingers_out.append(pts)
    a1, a2 = math.radians(120), math.radians(190)
    tb = wrist + d * L * 0.3 + t * W * 0.42 + n * T * 0.1
    t1 = c + t * (W * 0.62) + (-n * math.cos(a1) + d * math.sin(a1)) * (rho + fr * 0.4)
    t2 = c + t * (W * 0.36) + (-n * math.cos(a2) + d * math.sin(a2)) * (rho + fr * 1.5)
    p.tube([tb, t1, t2], [fr * 1.3, fr * 1.15, fr * 0.6], segments=fseg)
    tips.append((t2, nz(t2 - t1)))
    return c, t, tips


def foot(p, nails, ankle, side, s=1.0, toes=3, splay=8, length=0.6, width=0.34, height=0.22, toe_r=0.075,
         toe_len=0.2, claw=0.07, ground=0.0, heel=True, fwd=(0, 1, 0)):
    """A bare foot under an ankle, with toes and optional toenails/claws (in the `nails` part)."""
    ankle = V(ankle)
    f = rotv(orth(fwd, Z), Z, -side * splay)
    r = f.cross(Z)
    g = V(ankle.x, ankle.y, ground)
    L, W, H = length * s, width * s, height * s
    vs = []
    vs += p.ball((W * 0.5, L * 0.48, H * 0.55), g + f * L * 0.2 + Z * H * 0.5, r=basis(r, f, Z), segments=qs(12),
                 rings=qs(7))
    if heel:
        vs += p.ball((W * 0.4, W * 0.42, H * 0.62), g - f * L * 0.1 + Z * H * 0.55, segments=qs(10), rings=qs(6))
    tips = []
    for k in range(toes):
        u = (k / (toes - 1) - 0.5) if toes > 1 else 0.0
        base = g + f * L * 0.48 + r * (u * W * 0.72) + Z * H * 0.45
        fd = nz(f + r * u * 0.35)
        ln = toe_len * s * (1 - 0.3 * abs(u))
        rr = toe_r * s * (1.1 - 0.25 * abs(u))
        pts = [base, base + fd * ln * 0.55 + Z * 0.01 * s, base + fd * ln - Z * H * 0.22,
               base + fd * (ln + rr * 0.6) - Z * H * 0.28]
        vs += p.tube(pts, [rr, rr * 1.02, rr * 0.88, rr * 0.35], segments=qs(7))
        tips.append((pts[2], nz(pts[3] - pts[1])))
    for v in vs:
        if v.co.z < ground:
            v.co.z = ground
    if nails is not None:
        for tip, dirn in tips:
            nails.horn(tip + Z * toe_r * s * 0.25, nz(dirn - Z * 0.15), claw * s, toe_r * s * 0.62,
                       curve=-Z * claw * s * 0.35, segments=5, steps=2)
    return tips


def claws_on(p, tips, length, radius, down=0.3):
    for tip, dirn in tips:
        p.horn(tip - dirn * radius * 0.4, dirn, length, radius, curve=V(0, 0, -length * down), segments=5, steps=2)


def finger_rings(p, fingers, which, r, wire, seg_=10):
    """Rings round the first segment of the chosen fingers."""
    for k in which:
        pts = fingers[k]
        c = lerp(pts[0], pts[1], 0.55)
        p.torus(r, wire, at=c, r=frame_z(pts[1] - pts[0], (1, 0, 0)), segments=seg_, sides=5)


# --------------------------------------------------------------------------------------------------------------------
# Faces


def eye(eyes, pupils, lids, c, r, side, angry=20.0, slit=False, look=(0, 1, 0), lid_drop=0.45, lower=True,
        lidr=1.0, res=None):
    """A glowing eyeball with a pupil and heavy upper lid (angled down towards the nose for a mean look)."""
    res = res or QUALITY["q"]
    c = V(c)
    eyes.ball((r, r * 0.62, r * 0.85), c, segments=seg(10, res), rings=seg(7, res))
    lk = nz(look)
    if pupils is not None:
        if slit:
            pupils.ball((r * 0.16, r * 0.2, r * 0.62), c + lk * r * 0.48, segments=8, rings=5)
        else:
            pupils.ball((r * 0.36, r * 0.2, r * 0.4), c + lk * r * 0.48 + V(-side * r * 0.08, 0, -r * 0.05),
                        segments=8, rings=5)
    if lids is not None:
        lids.ball((r * 1.3 * lidr, r * 0.8, r * 0.6), c + V(0, r * 0.1, r * (1.15 - lid_drop)),
                  r=G.rot(-8, -side * angry, 0), segments=seg(10, res), rings=seg(6, res))
        if lower:
            lids.ball((r * 1.15, r * 0.6, r * 0.32), c + V(0, r * 0.05, -r * 0.8), r=G.rot(0, side * 8, 0),
                      segments=seg(7, res), rings=4)


def ear(p, root, side, length, width, up=0.3, back=0.25, droop=0.0, cup=0.28, segs=None, inner=None, thick=0.24,
        tip=0.04, prof_w=None):
    """A long pointed ear (tube with a cupped profile). inner: optional part for the darker inner ear."""
    segs = segs or qs(10)
    root = V(root)
    dirn = nz(V(side, -back, up))
    pts, radii = [], []
    prof_w = prof_w or [0.75, 1.0, 0.95, 0.72, 0.42, tip]
    for i, t in enumerate((0.0, 0.18, 0.42, 0.66, 0.88, 1.0)):
        pts.append(root + dirn * length * t + V(0, 0, -droop) * t * t * length)
        radii.append(width * prof_w[i])
    prof = [(math.cos(a), thick * math.sin(a) + cup * math.cos(a) ** 2)
            for a in (2 * math.pi * i / segs for i in range(segs))]
    p.tube(pts, radii, profile=prof, up=(0, 1, 0))
    if inner is not None:
        ipts = [q + V(0, 0.035 * width / 0.2, 0) for q in pts[:5]]
        inner.tube(ipts, [rr * 0.62 for rr in radii[:4]] + [radii[4] * 0.3], profile=prof, up=(0, 1, 0))
    return pts


def teeth_arc(p, centre, rx, ry, z, a0, a1, count, length, radius, up=True, tilt=0.15, jitter=0.0, seed=1):
    """A row of pointed teeth along an arc in front of `centre` (angles in degrees, 90 = straight ahead)."""
    rng = random.Random(seed)
    c = V(centre)
    for i in range(count):
        a = math.radians(lerp(a0, a1, i / max(count - 1, 1)))
        base = V(c.x + math.cos(a) * rx, c.y + math.sin(a) * ry, z)
        out = nz(V(math.cos(a), math.sin(a), 0))
        dz = 1 if up else -1
        ln = length * (1 + rng.uniform(-jitter, jitter))
        p.horn(base, nz(V(0, 0, dz) + out * tilt), ln, radius, segments=5, steps=2)


# --------------------------------------------------------------------------------------------------------------------
# Arms and legs


def arm(m, side, sh, el, wr, r_up, r_fore, skin, bulge=(0.02, 0.025), n=None, delt=1.12, names=("Arm", "Forearm")):
    """Upper arm (on <Side>Arm) and forearm (on <Side>Forearm). Returns (upper part, forearm part)."""
    n = n or qs(10)
    nm = "Left" if side < 0 else "Right"
    m.bone(f"{nm}Arm", sh)
    m.bone(f"{nm}Forearm", el)
    up = m.part(f"{nm}{names[0]}", skin, bone=f"{nm}Arm")
    capsule(up, sh, el, r_up[0], r_up[1], bulge=bulge[0], bulge_at=0.45, n=n)
    if delt:
        up.ball(r_up[0] * delt, V(sh) + nz(V(el) - V(sh)) * r_up[0] * 0.3, segments=n, rings=qs(7))
    fo = m.part(f"{nm}{names[1]}", skin, bone=f"{nm}Forearm")
    capsule(fo, el, wr, r_fore[0], r_fore[1], bulge=bulge[1], bulge_at=0.22, n=n)
    return up, fo


def leg(m, side, hip, knee, ankle, r_th, r_sh, skin, bulge=(0.02, 0.03), n=None, hock=None, r_hock=None,
        thigh_color=None):
    """Thigh (on <Side>Leg) and shin (on <Side>Shin). hock: optional digitigrade ankle between knee and foot."""
    n = n or qs(10)
    nm = "Left" if side < 0 else "Right"
    m.bone(f"{nm}Leg", hip)
    m.bone(f"{nm}Shin", knee)
    th = m.part(f"{nm}Leg", thigh_color or skin, bone=f"{nm}Leg")
    capsule(th, hip, knee, r_th[0], r_th[1], bulge=bulge[0], bulge_at=0.35, n=n)
    sh = m.part(f"{nm}Shin", skin, bone=f"{nm}Shin")
    if hock is None:
        capsule(sh, knee, ankle, r_sh[0], r_sh[1], bulge=bulge[1], bulge_at=0.3, n=n)
    else:
        capsule(sh, knee, hock, r_sh[0], r_hock, bulge=bulge[1], bulge_at=0.3, n=n)
        capsule(sh, hock, ankle, r_hock, r_sh[1], n=n)
    return th, sh


def weapon_to_hand(parts, c, axis, edge_hint):
    """Moves weapon parts built in weapon space (grip at origin, +Z up the weapon, edge along +X) into the hand."""
    W = Matrix.Translation(V(c)) @ frame_z(axis, edge_hint)
    for p in parts:
        p.transform(list(p.bm.verts), W)
    return W


def sash(stations, zc, amp, off, high_side=-1, step=20):
    """Points of a strap loop running over one shoulder and under the other arm (high_side -1 = over the left)."""
    pts = []
    for a in range(0, 360, step):
        z = zc + amp * math.cos(math.radians(a)) * (-high_side)
        pts.append(surf(stations, z, a, off))
    return pts


# --------------------------------------------------------------------------------------------------------------------
# Goblin heads (Goblin, GoblinArcher, Hobgoblin, GoblinKing)


def goblin_head(m, hc, s, skin, dark, eye_col, *, ears=1.0, ear_up=0.35, ear_back=0.25, ear_droop=0.0, nose=1.0,
                tusks=0.26, lower_teeth=5, upper_fangs=2, upper_teeth=0, mouth=True, mouth_w=1.0, brow=22.0,
                cranium=(0.58, 0.52, 0.5), jaw_bone=None, jaw_pivot=None, teeth_col="Teeth",
                mouth_col=(62, 22, 28), lid_drop=0.42, flat_nose=False, jaw=True, jaw_size=1.0, res=None,
                neck=None, ear_width=0.21, cheeks=True):
    """Big-skulled goblin head: brow ridge, heavy-lidded glowing eyes, hooked nose, underbite with tusks, long ears.
    Returns a dict of the parts so callers can add hair, crowns, warpaint..."""
    res = res or QUALITY["q"]
    hc = V(hc)

    def P(x, y, z):
        return hc + V(x, y, z) * s

    def S(n):
        return seg(n, res)

    out = {}
    head = m.part("Head", skin, bone="Head")
    out["head"] = head
    if neck:
        capsule(head, neck[0], neck[1], neck[2], neck[2] * 0.95, n=S(12), body_rings=2)
    head.ball(V(cranium) * s, P(0, -0.04, 0.12), segments=S(18), rings=S(12))
    head.ball(V(0.4, 0.3, 0.25) * s, P(0, 0.24, -0.1), segments=S(14), rings=S(8))  # upper muzzle
    for sd in (-1, 1):
        if cheeks:
            head.ball(V(0.17, 0.15, 0.14) * s, P(sd * 0.3, 0.3, -0.02), segments=S(9), rings=S(5))
        head.ball(V(0.21, 0.14, 0.085) * s, P(sd * 0.2, 0.42, 0.25), r=G.rot(0, -sd * brow, sd * 8),
                  segments=S(10), rings=S(6))  # brow ridge
    # Nose: long and hooked, or flat and broad.
    k = nose
    if flat_nose:
        head.ball(V(0.15, 0.12, 0.1) * s * k, P(0, 0.55, -0.03), segments=S(10), rings=S(6))
        head.tube([P(0, 0.42, 0.18), P(0, 0.5, 0.08), P(0, 0.56, -0.02)], [0.07 * s, 0.08 * s * k, 0.09 * s * k],
                  segments=S(8))
        for sd in (-1, 1):
            head.ball(V(0.08, 0.08, 0.07) * s * k, P(sd * 0.1, 0.52, -0.07), segments=S(8), rings=S(5))
    else:
        head.tube([P(0, 0.42, 0.16), P(0, 0.56 + 0.05 * k, 0.07), P(0, 0.66 + 0.13 * k, -0.04),
                   P(0, 0.72 + 0.17 * k, -0.14), P(0, 0.7 + 0.16 * k, -0.2)],
                  [0.085 * s, 0.1 * s * k ** 0.5, 0.09 * s * k ** 0.5, 0.07 * s, 0.03 * s], segments=S(9))
        for sd in (-1, 1):
            head.ball(V(0.08, 0.09, 0.065) * s, P(sd * 0.075, 0.55, -0.06), segments=S(8), rings=S(5))
    # Lower jaw (underbite).
    jw = head
    if jaw_bone:
        m.bone(jaw_bone, jaw_pivot)
        jw = m.part("Jaw", skin, bone=jaw_bone)
        out["jaw"] = jw
    js = jaw_size
    if jaw:
        jw.ball(V(0.42 * js, 0.34 * js, 0.19) * s, P(0, 0.3, -0.36), segments=S(14), rings=S(8))
        jw.ball(V(0.16, 0.12, 0.1) * s * js, P(0, 0.52 + 0.1 * (js - 1), -0.44), segments=S(8), rings=S(5))
    # Eyes.
    eyes = m.part("Eyes", eye_col, "Neon", bone="Head")
    pupils = m.part("Pupils", "Black", bone="Head")
    out["eyes"], out["pupils"] = eyes, pupils
    for sd in (-1, 1):
        eye(eyes, pupils, head, P(sd * 0.21, 0.41, 0.08), 0.115 * s, sd, angry=brow, slit=True, lid_drop=lid_drop,
            res=res)
    # Dark details: nostrils, inner ears.
    dk = m.part("HeadDark", dark, bone="Head")
    out["dark"] = dk
    for sd in (-1, 1):
        if flat_nose:
            dk.ball(V(0.045, 0.04, 0.035) * s * k, P(sd * 0.08, 0.6, -0.1), segments=6, rings=4)
        else:
            dk.ball(V(0.035, 0.035, 0.03) * s, P(sd * 0.07, 0.6, -0.11), segments=6, rings=4)
    # Ears.
    for sd in (-1, 1):
        ear(head, P(sd * 0.5, 0.0, 0.12), sd, 0.95 * ears * s, ear_width * s, up=ear_up, back=ear_back,
            droop=ear_droop, inner=dk, segs=S(10))
    # Mouth and teeth.
    if mouth:
        tt = m.part("Teeth", teeth_col, bone="Head")
        out["teeth"] = tt
        mo = m.part("Mouth", mouth_col, bone=jaw_bone or "Head")
        out["mouth"] = mo
        mo.ball(V(0.31 * mouth_w, 0.18, 0.06) * s, P(0, 0.42, -0.25), segments=S(12), rings=5)
        jt = tt if not jaw_bone else m.part("JawTeeth", teeth_col, bone=jaw_bone)
        out["jaw_teeth"] = jt
        if lower_teeth:
            teeth_arc(jt, P(0, 0.3, 0), 0.3 * s * mouth_w, 0.27 * s * js, P(0, 0, -0.24).z, 55, 125,
                      lower_teeth, 0.08 * s, 0.035 * s, up=True, jitter=0.25)
        if upper_teeth:
            teeth_arc(tt, P(0, 0.26, 0), 0.3 * s * mouth_w, 0.25 * s, P(0, 0, -0.2).z, 50, 130,
                      upper_teeth, 0.09 * s, 0.035 * s, up=False, jitter=0.3, seed=4)
        if tusks:
            for sd in (-1, 1):
                jt.horn(P(sd * 0.25 * mouth_w, 0.47, -0.27), nz(V(sd * 0.25, 0.25, 1)), tusks * s, 0.06 * s,
                        curve=V(sd * 0.04, -0.05, 0) * s, segments=7, steps=4)
        for i in range(upper_fangs):
            sd = 1 if i % 2 == 0 else -1
            tt.horn(P(sd * (0.09 + 0.05 * i), 0.5, -0.2), nz(V(0, 0.15, -1)), 0.09 * s, 0.03 * s, segments=5,
                    steps=2)
    return out


# --------------------------------------------------------------------------------------------------------------------
# 1. Goblin: level 7 fodder.


def goblin():
    m = G.Model("Goblin", "Enemy", rig="Biped", hip=1.32)
    QUALITY["q"] = 0.75
    skin = (116, 168, 76)
    dark = G.shade(skin, 0.62)
    nail = (58, 48, 40)
    cloth = (150, 128, 96)
    hide = "Leather"
    strap_c = "DarkLeather"

    m.bone("Hips", (0, 0.02, 1.32))
    m.bone("Torso", (0, 0.05, 1.6))
    m.bone("Head", (0, 0.44, 2.72))

    # Head.
    hc = V(0, 0.6, 3.12)
    goblin_head(m, hc, 1.0, skin, dark, (255, 206, 60), ears=1.0, nose=1.0, tusks=0.24, brow=24,
                neck=((0, 0.36, 2.62), (0, 0.52, 2.92), 0.16))
    hair = m.part("Hair", (46, 38, 34), bone="Head")
    for (x, z, bk) in ((-0.12, 3.68, 0.5), (0.05, 3.71, 0.55), (0.18, 3.66, 0.45), (-0.02, 3.6, 0.6)):
        hair.horn(V(x, 0.45, z), nz(V(x * 0.8, -0.6, 0.6)), bk, 0.07, curve=V(0, -0.1, -0.22), segments=5, steps=4)
    ring = m.part("Earring", "Bronze", "Metal", bone="Head")
    ring.torus(0.075, 0.02, hc + V(0.66, -0.02, -0.08), r=G.rot(90, 0, 15), segments=10, sides=4)

    # Torso: pot belly and a hunched back.
    torso_st = [
        st(1.42, 0.02, 0.42, 0.34, 0.3),
        st(1.62, 0.06, 0.48, 0.44, 0.33),
        st(1.88, 0.12, 0.53, 0.52, 0.36),
        st(2.12, 0.16, 0.55, 0.46, 0.4),
        st(2.36, 0.21, 0.56, 0.37, 0.45, pw=2.3),
        st(2.56, 0.28, 0.48, 0.3, 0.42, tilt=14),
        st(2.7, 0.36, 0.25, 0.2, 0.25, tilt=24),
    ]
    torso = m.part("TorsoSkin", skin, bone="Torso", subdiv=1)
    body(torso, torso_st, n=12)
    # Leather sash over the left shoulder; a leather pad with iron studs.
    harness = m.part("Harness", strap_c, bone="Torso")
    band(harness, sash(torso_st, 2.16, 0.44, 0.035, high_side=-1, step=30), 0.13, 0.04)
    pad = m.part("ShoulderPad", hide, bone="Torso")
    pad.ball((0.3, 0.3, 0.13), (-0.58, 0.27, 2.6), r=G.rot(0, -32, 0), segments=10, rings=5)
    pad.ball((0.22, 0.24, 0.1), (-0.68, 0.27, 2.48), r=G.rot(0, -50, 0), segments=10, rings=5)
    studs = m.part("PadStuds", "Iron", "Metal", bone="Torso")
    for (x, y, z) in ((-0.5, 0.42, 2.69), (-0.5, 0.12, 2.69), (-0.7, 0.42, 2.56), (-0.72, 0.12, 2.55),
                      (-0.62, 0.27, 2.68)):
        studs.horn(V(x, y, z), nz(V(x + 0.3, (y - 0.27) * 0.5, 0.9)), 0.12, 0.04, segments=6, steps=2)

    # Hips: cloth wrap with a ragged hem, belt, leather flaps, pouch, a fang charm.
    loin = m.part("Loincloth", cloth, "Fabric", bone="Hips")
    skirt(loin, [st(1.66, 0.06, 0.49, 0.46, 0.35), st(1.42, 0.03, 0.52, 0.45, 0.38),
                 st(1.16, 0.03, 0.56, 0.49, 0.43)], n=18, thick=0.04, jag=0.06)
    loin.ball((0.4, 0.3, 0.24), (0, 0.03, 1.3), segments=8, rings=5)
    belt = m.part("Belt", strap_c, bone="Hips")
    band(belt, ring_of(st(1.66, 0.06, 0.52, 0.5, 0.39), 14), 0.13, 0.05)
    buckle = m.part("Buckle", "Bronze", "Metal", bone="Hips", sharp=35)
    buckle.box((0.18, 0.06, 0.16), (0, 0.58, 1.66), bevel=0.025, segments=1)
    flaps = m.part("HipLeather", hide, "Leather", bone="Hips")
    for yfront, sgn in ((0.53, 1), (-0.4, -1)):
        rows = []
        for i, z in enumerate((1.62, 1.38, 1.14, 0.94)):
            row = []
            for j, x in enumerate((-0.17, 0, 0.17)):
                zz = z + (0.05 if (j % 2 == 1 and i == 3) else 0)
                row.append(V(x, yfront + sgn * (0.02 + 0.03 * i - 0.12 * x * x), zz))
            rows.append(row)
        slab(flaps, rows, 0.035)
    pouch_at = surf([st(1.5, 0.04, 0.53, 0.47, 0.4)], 1.5, 20, 0.08)
    flaps.box((0.2, 0.12, 0.22), pouch_at, r=G.rot(0, 0, 20), bevel=0.04, segments=1)
    flaps.box((0.22, 0.13, 0.09), pouch_at + V(0, 0.01, 0.1), r=G.rot(0, 0, 20), bevel=0.03, segments=1)
    charm = m.part("Charm", "Bone", bone="Hips")
    for k in range(3):
        q = surf([st(1.6, 0.06, 0.5, 0.47, 0.4)], 1.6, 120 - k * 7, 0.05)
        charm.horn(q, nz(V(0, 0.2, -1)), 0.15 + 0.04 * (k % 2), 0.035, curve=V(0, 0.04, 0), segments=5, steps=3)

    # Arms: wiry, long, big hands. Right hand grips a rusty cleaver.
    for side, nm in SIDES:
        sh = V(side * 0.55, 0.28, 2.46)
        el = V(side * 0.76, 0.22, 1.9)
        wr = V(-0.81, 0.3, 1.38) if side < 0 else el + nz(V(0.03, 0.42, -0.9)) * 0.5
        up, fo = arm(m, side, sh, el, wr, (0.14, 0.11), (0.12, 0.09), skin, bulge=(0.02, 0.03))
        nails = m.part(f"{nm}Nails", nail, bone=f"{nm}Forearm")
        d = nz(wr - el)
        if side < 0:
            tips = hand_open(fo, wr, d, (1, -0.2, 0), side, s=1.3)
            claws_on(nails, tips, 0.06, 0.03)
            bracer = m.part("LeftBracer", hide, "Leather", bone="LeftForearm")
            bracer.lathe([(0.125, 0.0), (0.135, 0.15), (0.12, 0.85), (0.11, 1.0)], el + d * 0.12, el + d * 0.4,
                         segments=10)
            for k in range(3):
                bracer.ball(0.03, el + d * (0.17 + 0.1 * k) + V(-0.12, 0.03, 0), segments=6, rings=4)
        else:
            c, t, tips = hand_grip(fo, wr, d, (0, 1, 0.5), side, s=1.3, shaft_r=0.065)
            claws_on(nails, tips[:-1], 0.045, 0.028)
            wrapc = m.part("RightWrap", cloth, "Fabric", bone="RightForearm")
            for k in range(2):
                wrap(wrapc, el + d * (0.6 + 0.2 * k), d, 0.105 - 0.008 * k, 0.08, tilt=12 * (1 if k % 2 else -1))
            cleaver(m, c, t)

    # Legs: short, bowed; bare feet with cloth shin wraps.
    for side, nm in SIDES:
        hp = V(side * 0.27, 0.04, 1.3)
        kn = V(side * 0.4, 0.16, 0.74)
        an = V(side * 0.37, 0.04, 0.24)
        th, sh = leg(m, side, hp, kn, an, (0.19, 0.14), (0.14, 0.1), skin, bulge=(0.02, 0.035))
        nails = m.part(f"{nm}Toenails", nail, bone=f"{nm}Shin")
        sh.ball(0.12, an, segments=qs(10), rings=qs(6))
        foot(sh, nails, an, side, s=1.25, toes=3, splay=12, claw=0.06)
        wr_ = m.part(f"{nm}ShinWrap", cloth, "Fabric", bone=f"{nm}Shin")
        d = nz(an - kn)
        for k in range(2):
            wrap(wr_, kn + d * (0.38 + 0.22 * k), d, 0.135 - 0.012 * k, 0.09, tilt=10 * (1 if k % 2 else -1))
    return ground(m)


def cleaver(m, c, axis):
    """Rusty cleaver in weapon space, then moved into the hand (edge facing down)."""
    k = 0.82
    blade = m.part("CleaverBlade", (156, 152, 146), "Metal", bone="RightForearm", sharp=35)
    st_ = [(0.36, 0.06, 0.24, 0), (0.5, 0.07, 0.46, 0), (1.05, 0.07, 0.5, 0), (1.12, 0.07, 0.38, 0),
           (1.19, 0.07, 0.5, 0), (1.62, 0.07, 0.52, 0), (1.8, 0.06, 0.46, 0), (1.88, 0.03, 0.2, 0)]
    blade.blade([(z * k, a * k, b * k, 0) for z, a, b, _ in st_], thickness=0.08, edge=0.3, single_edge=True)
    spine = m.part("CleaverRust", (118, 84, 62), "CorrodedMetal", bone="RightForearm")
    rng = random.Random(5)
    for (x0, z0, rx, rz) in ((0.1, 0.68, 0.1, 0.2), (0.12, 1.42, 0.12, 0.26), (0.24, 1.02, 0.06, 0.09),
                             (0.3, 1.62, 0.08, 0.1)):
        outline = []
        for i in range(7):
            a = 2 * math.pi * i / 7
            q = rng.uniform(0.84, 1.1)
            outline.append(((x0 + math.cos(a) * rx * q) * k, (z0 + math.sin(a) * rz * q) * k))
        spine.plate(outline, 0.084)
    spine.box((0.05, 0.096, 1.4 * k), (-0.035 * k, 0, 1.12 * k), bevel=0.012, segments=1)  # dark spine bar
    handle = m.part("CleaverHandle", "DarkWood", "Wood", bone="RightForearm")
    handle.cylinder(0.06, 0.07, (0, 0, -0.4), (0, 0, 0.36), segments=10)
    handle.ball(0.085, (0, 0, -0.43), segments=10, rings=6)
    wrapc = m.part("CleaverWrap", (120, 110, 90), "Fabric", bone="RightForearm")
    for i in range(3):
        wrapc.torus(0.074, 0.022, (0, 0, -0.26 + i * 0.11), r=G.rot(10 if i % 2 else -10, 0, 0), segments=8,
                    sides=4)
    rivets = m.part("CleaverRivets", "DarkSteel", "Metal", bone="RightForearm")
    for (x, z) in ((0.04, 0.42), (0.18, 0.44), (0.04, 0.56)):
        rivets.ball((0.035, 0.055, 0.035), (x, 0, z), segments=6, rings=4)
    weapon_to_hand([blade, spine, handle, wrapc, rivets], c, axis, (0, -0.3, -1))


# --------------------------------------------------------------------------------------------------------------------
# 2. GoblinArcher: level 8 ranged. Hooded, leather jerkin, face scarf, short bow in the left hand, quiver.


def hood_shell(p, c, radii, front, open_deg, thick, segs=16, rings=8):
    """A hood: a thick shell round c with an opening facing `front`."""
    c, f = V(c), nz(front)
    e1 = orth((1, 0, 0), f)
    e2 = f.cross(e1)
    th = [lerp(open_deg, 172, i / (rings - 1)) for i in range(rings)]

    def ringat(theta, shrink):
        pts = []
        for i in range(segs):
            phi = 2 * math.pi * i / segs
            d = f * math.cos(math.radians(theta)) + (e1 * math.cos(phi) + e2 * math.sin(phi)) * math.sin(
                math.radians(theta))
            pts.append(c + V(d.x * (radii[0] - shrink), d.y * (radii[1] - shrink), d.z * (radii[2] - shrink)))
        return pts

    outer = [ringat(t, 0) for t in th]
    inner = [ringat(t, thick) for t in th]
    return p.loft(outer + inner[::-1] + [outer[0]], cap_start=False, cap_end=False)


def goblin_archer():
    m = G.Model("GoblinArcher", "Enemy", rig="Biped", hip=1.3)
    QUALITY["q"] = 0.75
    skin = (124, 172, 84)
    dark = G.shade(skin, 0.62)
    nail = (58, 48, 40)
    hood_c = (74, 88, 56)
    scarf_c = (148, 54, 46)
    tunic = (140, 120, 90)
    pants = (92, 76, 60)

    m.bone("Hips", (0, 0.02, 1.3))
    m.bone("Torso", (0, 0.05, 1.58))
    m.bone("Head", (0, 0.42, 2.62))
    s = 0.93
    hc = V(0, 0.55, 2.98)
    h = goblin_head(m, hc, s, skin, dark, (255, 214, 70), ears=0.9, ear_up=0.25, nose=1.1, mouth=False, jaw=False,
                    brow=20, lid_drop=0.4, neck=((0, 0.34, 2.52), (0, 0.48, 2.8), 0.15))

    def P(x, y, z):
        return hc + V(x, y, z) * s

    # Hood with a drooping point, and a cowl over the shoulders.
    hood = m.part("Hood", hood_c, "Fabric", bone="Head")
    hood_shell(hood, P(0, -0.06, 0.12), V(0.66, 0.62, 0.62) * s, (0, 1, -0.2), 64, 0.05, segs=14, rings=7)
    hood.horn(P(0, -0.5, 0.38), nz(V(0, -1, -0.35)), 0.75, 0.2, curve=V(0, -0.05, -0.35), segments=8, steps=5)
    # Face scarf over the mouth and jaw, with a hanging point.
    scarf = m.part("Scarf", scarf_c, "Fabric", bone="Head")

    def sst(z, cy, rx, ryf, ryb):
        return st(hc.z + z * s, hc.y + cy * s, rx * s, ryf * s, ryb * s)

    skirt(scarf, [sst(-0.06, 0.04, 0.57, 0.58, 0.6), sst(-0.3, 0.1, 0.46, 0.5, 0.48),
                  sst(-0.52, 0.06, 0.38, 0.44, 0.38), sst(-0.76, 0.0, 0.3, 0.32, 0.3)], n=14, thick=0.04)
    rows = []
    for i, z in enumerate((-0.42, -0.64, -0.86, -1.02)):
        w = [0.3, 0.24, 0.13, 0.01][i]
        rows.append([P(x * w, 0.5 - 0.12 * i - 0.1 * x * x, z) for x in (-1, 0, 1)])
    slab(scarf, rows, 0.035)

    torso_st = [
        st(1.42, 0.02, 0.4, 0.32, 0.3),
        st(1.62, 0.05, 0.44, 0.38, 0.32),
        st(1.88, 0.1, 0.47, 0.42, 0.34),
        st(2.12, 0.14, 0.5, 0.4, 0.38),
        st(2.34, 0.19, 0.52, 0.34, 0.42, pw=2.3),
        st(2.52, 0.26, 0.44, 0.28, 0.38, tilt=14),
        st(2.64, 0.33, 0.24, 0.19, 0.23, tilt=24),
    ]
    jerkin = m.part("Jerkin", "Leather", "Leather", bone="Torso", subdiv=1)
    body(jerkin, torso_st, n=12)
    trim = m.part("JerkinTrim", "DarkLeather", "Leather", bone="Torso")
    # Laced front seam, side seams and a quiver strap over the right shoulder.
    for k in range(3):
        z = 1.78 + k * 0.2
        a = surf(torso_st, z, 84, 0.03)
        b = surf(torso_st, z + 0.08, 96, 0.03)
        strap(trim, [a, b], 0.04, 0.02, up=surf_n(torso_st, z, 90))
        strap(trim, [surf(torso_st, z, 96, 0.03), surf(torso_st, z + 0.08, 84, 0.03)], 0.04, 0.02,
              up=surf_n(torso_st, z, 90))
    band(trim, sash(torso_st, 2.12, 0.44, 0.04, high_side=1, step=30), 0.11, 0.04)
    cowl = m.part("Cowl", hood_c, "Fabric", bone="Torso")
    skirt(cowl, [st(2.7, 0.33, 0.27, 0.22, 0.27, tilt=15), st(2.58, 0.27, 0.48, 0.36, 0.46, tilt=8),
                 st(2.32, 0.2, 0.66, 0.46, 0.56)], n=16, thick=0.04, jag=0.09)
    guard = m.part("ShoulderGuard", "DarkLeather", "Leather", bone="Torso")
    for i in range(3):
        guard.ball((0.26 - i * 0.03, 0.27, 0.09), (-0.6 - i * 0.06, 0.25, 2.36 - i * 0.12),
                   r=G.rot(0, -40 - i * 10, 0), segments=8, rings=4)
    # Quiver on the back with arrows.
    quiver = m.part("Quiver", "Leather", "Leather", bone="Torso")
    qa, qb = V(-0.22, -0.56, 1.62), V(0.32, -0.6, 2.66)
    qd = nz(qb - qa)
    quiver.lathe([(0.1, 0.0), (0.15, 0.06), (0.15, 0.9), (0.17, 0.94), (0.17, 1.0)], qa, qb, segments=10)
    qtrim = m.part("QuiverTrim", "DarkLeather", "Leather", bone="Torso")
    for t in (0.25, 0.6):
        wrap(qtrim, qa + (qb - qa) * t, qd, 0.155, 0.06, thick=0.03, n=10)
    shafts = m.part("ArrowShafts", "LightWood", "Wood", bone="Torso")
    fletch = m.part("Fletching", (196, 60, 52), "Fabric", bone="Torso")
    side_ax = orth((1, 0, 0), qd)
    up_ax = qd.cross(side_ax)
    for i, (u, w) in enumerate(((-0.06, -0.05), (0.05, -0.06), (0.0, 0.05), (-0.07, 0.06), (0.07, 0.04))):
        base = qb - qd * 0.3 + side_ax * u + up_ax * w
        tipd = nz(qd + side_ax * u * 1.5 + up_ax * w * 1.5)
        top = base + tipd * (0.62 + 0.05 * (i % 2))
        shafts.cylinder(0.018, 0.018, base, top, segments=6)
        for k in range(2):
            ang = k * 180 + i * 25
            fin_dir = rotv(side_ax, tipd, ang)
            fin = fletch.plate([(0, 0), (0.06, 0.03), (0.06, 0.2), (0, 0.24)], 0.008)
            fletch.transform(fin, frame_z(tipd, fin_dir))
            fletch.move(fin, top - tipd * 0.26)
    # Hips: tunic skirt, belt, pouch.
    tun = m.part("Tunic", tunic, "Fabric", bone="Hips")
    skirt(tun, [st(1.66, 0.05, 0.46, 0.4, 0.34), st(1.42, 0.03, 0.5, 0.42, 0.37), st(1.12, 0.03, 0.54, 0.46, 0.42)],
          n=18, thick=0.04, jag=0.07)
    tun.ball((0.38, 0.3, 0.22), (0, 0.03, 1.28), segments=8, rings=5)
    belt = m.part("Belt", "DarkLeather", "Leather", bone="Hips")
    band(belt, ring_of(st(1.62, 0.05, 0.48, 0.43, 0.36), 14), 0.12, 0.05)
    belt.box((0.16, 0.12, 0.2), surf([st(1.5, 0.04, 0.5, 0.45, 0.38)], 1.5, 160, 0.08), r=G.rot(0, 0, -20),
             bevel=0.04, segments=1)
    buckle = m.part("Buckle", "Bronze", "Metal", bone="Hips", sharp=35)
    buckle.box((0.15, 0.05, 0.14), (0, 0.5, 1.62), bevel=0.02, segments=1)

    # Arms. Left hand holds the bow; right hangs relaxed.
    for side, nm in SIDES:
        sh = V(side * 0.5, 0.26, 2.38)
        el = V(side * 0.7, 0.2, 1.84)
        wr = el + nz(V(-0.02, 0.8, -0.6)) * 0.46 if side < 0 else V(0.76, 0.3, 1.36)
        up, fo = arm(m, side, sh, el, wr, (0.13, 0.1), (0.11, 0.085), skin, bulge=(0.015, 0.025))
        nails = m.part(f"{nm}Nails", nail, bone=f"{nm}Forearm")
        d = nz(wr - el)
        br = m.part(f"{nm}Bracer", "DarkLeather" if side < 0 else "Leather", "Leather", bone=f"{nm}Forearm")
        br.lathe([(0.11, 0.0), (0.122, 0.12), (0.115, 0.88), (0.1, 1.0)], el + d * 0.15, el + d * (0.78 if side < 0
                 else 0.45), segments=10)
        if side < 0:
            c, t, tips = hand_grip(fo, wr, d, (0, 0.5, 0.86), side, s=1.2, shaft_r=0.06)
            claws_on(nails, tips[:-1], 0.04, 0.025)
            short_bow(m, c, t)
        else:
            tips = hand_open(fo, wr, d, (-1, -0.2, 0), side, s=1.2)
            claws_on(nails, tips, 0.05, 0.026)

    # Legs: trousers to the knee, wrapped shins, bare feet.
    for side, nm in SIDES:
        hp = V(side * 0.25, 0.04, 1.28)
        kn = V(side * 0.36, 0.14, 0.72)
        an = V(side * 0.34, 0.04, 0.24)
        th, sh = leg(m, side, hp, kn, an, (0.19, 0.15), (0.13, 0.095), skin, thigh_color=pants)
        th.ball(0.165, kn, segments=qs(10), rings=qs(6))
        nails = m.part(f"{nm}Toenails", nail, bone=f"{nm}Shin")
        sh.ball(0.11, an, segments=qs(10), rings=qs(6))
        foot(sh, nails, an, side, s=1.15, toes=3, splay=10, claw=0.05)
        wr_ = m.part(f"{nm}ShinWrap", (128, 110, 84), "Fabric", bone=f"{nm}Shin")
        d = nz(an - kn)
        for k in range(2):
            wrap(wr_, kn + d * (0.36 + 0.24 * k), d, 0.125 - 0.01 * k, 0.08, tilt=10 * (1 if k % 2 else -1))
    return ground(m)


def short_bow(m, c, axis):
    limbs = m.part("BowLimbs", "Wood", "Wood", bone="LeftForearm")
    grip = m.part("BowGrip", "DarkLeather", "Leather", bone="LeftForearm")
    string = m.part("BowString", (230, 224, 204), "Fabric", bone="LeftForearm")
    tips = m.part("BowTips", "Bone", bone="LeftForearm")
    L = 1.15
    ends = []
    for sgn in (1, -1):
        pts, radii = [], []
        for i in range(7):
            t = i / 6
            z = sgn * (0.12 + L * t)
            x = 0.32 * t ** 1.7 - 0.12 * t ** 6
            pts.append(V(-0.02 + x, 0, z))
            radii.append(lerp(0.055, 0.025, t))
        limbs.tube(pts, radii, segments=8, profile=[(math.cos(a) * 0.8, math.sin(a) * 1.2) for a in
                                                     (2 * math.pi * i / 8 for i in range(8))], up=(1, 0, 0))
        ends.append(pts[-1])
        tips.horn(pts[-1] - V(0, 0, sgn * 0.04), V(0.6, 0, sgn), 0.12, 0.03, segments=6, steps=2)
    grip.cylinder(0.065, 0.065, (-0.02, 0, -0.2), (-0.02, 0, 0.2), segments=8)
    for zz in (-0.2, 0.2):
        grip.torus(0.065, 0.015, (-0.02, 0, zz), segments=8, sides=4)
    string.cylinder(0.008, 0.008, ends[1] + V(0.01, 0, 0), ends[0] + V(0.01, 0, 0), segments=5)
    weapon_to_hand([limbs, grip, string, tips], c, axis, (0.7, -1, 0))


# --------------------------------------------------------------------------------------------------------------------
# 3. Hobgoblin: level 16 bruiser. Muscular, mismatched riveted plates, spiked pauldrons, great axe, warpaint.


def hobgoblin():
    m = G.Model("Hobgoblin", "Enemy", rig="Biped", hip=2.95)
    QUALITY["q"] = 0.9
    skin = (200, 116, 62)
    dark = G.shade(skin, 0.6)
    nail = (60, 44, 36)
    iron, dsteel = (136, 140, 150), (92, 86, 84)
    cloth = (128, 40, 38)
    pants = (78, 64, 54)

    m.bone("Hips", (0, 0, 2.95))
    m.bone("Torso", (0, 0.02, 3.35))
    m.bone("Head", (0, 0.3, 4.98))
    s = 1.12
    hc = V(0, 0.48, 5.6)
    h = goblin_head(m, hc, s, skin, dark, (255, 196, 60), ears=0.78, ear_up=0.4, ear_back=0.55, ear_width=0.17,
                    nose=0.75, tusks=0.38, lower_teeth=4, upper_fangs=0, brow=28, cranium=(0.55, 0.52, 0.47),
                    jaw_size=1.12, lid_drop=0.4, neck=((0, 0.16, 4.82), (0, 0.38, 5.3), 0.34))

    def P(x, y, z):
        return hc + V(x, y, z) * s

    # Warpaint that hugs the face: a stripe down the forehead and two bars under each eye.
    paint = m.part("Warpaint", (236, 232, 220), bone="Head")
    cc, cr = P(0, -0.04, 0.12), V(0.55, 0.52, 0.47) * s
    paint.tube([on_ellipsoid(cc, cr, V(0, 0.35 + 0.1 * k, 0.9 - 0.25 * k), 0.012) for k in range(4)],
               [0.025, 0.035, 0.035, 0.015], segments=6)
    for sd in (-1, 1):
        kc, kr = P(sd * 0.3, 0.3, -0.02), V(0.17, 0.15, 0.14) * s
        for j, zz in enumerate((0.25, -0.15)):
            pts = [on_ellipsoid(kc, kr, V(sd * (0.55 + 0.6 * u), 1.0, zz - 0.15 * u), 0.02) for u in (0, 0.5, 1)]
            paint.tube(pts, [0.018, 0.026, 0.014], segments=5)
    # Topknot: a bun with a long tail falling back, a bronze band, and earrings.
    hair = m.part("Hair", (30, 26, 28), bone="Head")
    hair.ball((0.2, 0.2, 0.16), P(0, -0.14, 0.62), segments=10, rings=7)
    hair.tube([P(0, -0.16, 0.7), P(0, -0.2, 0.92), P(0, -0.42, 1.0), P(0, -0.68, 0.82), P(0, -0.82, 0.5)],
              [0.12, 0.13, 0.12, 0.09, 0.02], segments=8)
    band_ = m.part("HairBand", "Bronze", "Metal", bone="Head")
    band_.torus(0.12, 0.035, P(0, -0.19, 0.86), r=G.rot(-20, 0, 0), segments=10, sides=5)
    for k in range(2):
        band_.torus(0.05, 0.014, P(-0.6 - k * 0.1, -0.05 - k * 0.04, 0.02 + k * 0.1), r=G.rot(90, 0, -30),
                    segments=8, sides=4)

    torso_st = [
        st(3.0, 0.0, 0.62, 0.45, 0.45),
        st(3.35, 0.04, 0.66, 0.5, 0.46),
        st(3.75, 0.08, 0.78, 0.56, 0.5, pw=2.2),
        st(4.15, 0.12, 0.95, 0.6, 0.55, pw=2.5),
        st(4.5, 0.12, 1.02, 0.55, 0.58, pw=2.7),
        st(4.8, 0.12, 0.86, 0.4, 0.52, pw=2.3, tilt=8),
        st(5.0, 0.18, 0.45, 0.32, 0.36, tilt=15),
    ]
    torso = m.part("TorsoSkin", skin, bone="Torso", subdiv=1)
    body(torso, torso_st, n=12)
    musc = m.part("Muscles", skin, bone="Torso")  # pecs, traps and abs (not subdivided, to save triangles)
    for sd in (-1, 1):
        musc.ball((0.42, 0.2, 0.28), surf(torso_st, 4.35, 90 + sd * 28, -0.12), r=G.rot(0, 0, sd * 15),
                  segments=10, rings=6)
        musc.ball((0.42, 0.3, 0.2), (sd * 0.45, 0.12, 4.88), r=G.rot(0, sd * 22, 0), segments=8, rings=5)
        for k in range(2):
            musc.ball((0.16, 0.08, 0.12), surf(torso_st, 3.55 + k * 0.28, 90 + sd * 14, -0.05), segments=7, rings=4)
    # Mismatched armour: an iron plate on the left chest, a rusty plate on the belly, held by straps.
    plate1 = m.part("ChestPlate", iron, "Metal", bone="Torso", sharp=35)
    b1, _ = surf_plate(plate1, torso_st, 3.95, 4.72, 96, 170, 0.12, 0.07, rows=4, cols=5)
    plate2 = m.part("BellyPlate", dsteel, "CorrodedMetal", bone="Torso", sharp=35)
    b2, _ = surf_plate(plate2, torso_st, 3.35, 4.0, 40, 112, 0.08, 0.07, rows=3, cols=5)
    surf_plate(plate2, torso_st, 3.98, 4.5, 30, 68, 0.1, 0.06, rows=3, cols=3)
    rivets = m.part("Rivets", "Bronze", "Metal", bone="Torso")
    for border in (b1, b2):
        for q in border[::2]:
            rivets.ball(0.05, q + nz(V(q.x, q.y - 0.1, 0)) * 0.04, segments=5, rings=3)
    straps = m.part("Straps", "DarkLeather", "Leather", bone="Torso")
    band(straps, sash(torso_st, 4.0, 0.62, 0.15, high_side=1, step=30), 0.18, 0.06)
    band(straps, ring_of(st(3.62, 0.06, 0.82, 0.64, 0.57), 14), 0.15, 0.06)

    # Hips: belt, red cloth skirt with front and back flaps, iron tassets.
    hips_st = [st(3.2, 0.03, 0.7, 0.55, 0.5), st(2.85, 0.0, 0.74, 0.55, 0.52), st(2.3, 0.0, 0.8, 0.6, 0.58)]
    sk = m.part("Skirt", cloth, "Fabric", bone="Hips")
    skirt(sk, hips_st, n=18, thick=0.05, jag=0.08)
    sk.ball((0.62, 0.45, 0.35), (0, 0.0, 2.85), segments=12, rings=7)
    for yf, sg in ((0.6, 1), (-0.56, -1)):
        rows = [[V(x, yf + sg * (0.03 * i - 0.15 * x * x), z) for x in (-0.28, 0, 0.28)]
                for i, z in enumerate((3.15, 2.7, 2.2, 1.9))]
        rows[-1][1] = rows[-1][1] - V(0, 0, 0.12)
        slab(sk, rows, 0.04)
    belt = m.part("Belt", "DarkLeather", "Leather", bone="Hips")
    band(belt, ring_of(st(3.18, 0.04, 0.74, 0.6, 0.55), 16), 0.22, 0.07)
    hipiron = m.part("Tassets", iron, "Metal", bone="Hips", sharp=35)
    for sd in (-1, 1):
        rows = [[V(sd * (0.55 + 0.25 * u), 0.5 - 0.25 * u * u - 0.1 * (sd * u > 0) - 0.02 * i, z) for u in (-1, 0, 1)]
                for i, z in enumerate((3.08, 2.72, 2.36))]
        slab(hipiron, rows, 0.06)
    buckle = m.part("Buckle", "Bronze", "Metal", bone="Hips", sharp=35)
    buckle.box((0.34, 0.08, 0.3), (0, 0.66, 3.18), bevel=0.04)
    buckle.ball(0.04, (0.55, 0.36, 2.98), segments=6, rings=4)
    buckle.ball(0.04, (-0.55, 0.36, 2.98), segments=6, rings=4)

    # Arms: heavy; pauldrons ride on the upper arms.
    for side, nm in SIDES:
        sh = V(side * 1.0, 0.12, 4.6)
        el = V(side * 1.22, 0.1, 3.65)
        wr = V(-1.28, 0.25, 2.82) if side < 0 else el + nz(V(0.02, 0.42, -0.9)) * 0.85
        up, fo = arm(m, side, sh, el, wr, (0.3, 0.25), (0.27, 0.19), skin, bulge=(0.06, 0.05), n=12)
        d = nz(wr - el)
        nails = m.part(f"{nm}Nails", nail, bone=f"{nm}Forearm")
        pa = m.part(f"{nm}Pauldron", iron if side < 0 else dsteel, "Metal" if side < 0 else "CorrodedMetal",
                    bone=f"{nm}Arm", sharp=40)
        spikes = m.part(f"{nm}Spikes", "Steel", "Metal", bone=f"{nm}Arm")
        if side < 0:
            for i in range(3):
                pa.ball((0.5 - i * 0.04, 0.5 - i * 0.03, 0.2), (-1.02 - i * 0.12, 0.1, 4.78 - i * 0.2),
                        r=G.rot(0, -28 - i * 12, 0), segments=12, rings=6)
            for i, (y, ln) in enumerate(((-0.18, 0.45), (0.1, 0.6), (0.36, 0.42))):
                spikes.horn(V(-1.12, y, 4.9), nz(V(-0.5, (y - 0.1) * 0.6, 1)), ln, 0.09, segments=7, steps=3)
        else:
            pa.ball((0.48, 0.48, 0.24), (1.05, 0.1, 4.78), r=G.rot(0, 32, 0), segments=12, rings=6)
            pa.ball((0.42, 0.44, 0.14), (1.22, 0.1, 4.5), r=G.rot(0, 48, 0), segments=12, rings=5)
            for i, y in enumerate((-0.08, 0.26)):
                spikes.horn(V(1.15, y, 4.9), nz(V(0.7, (y - 0.1) * 0.5, 1)), 0.7, 0.11, curve=V(0.1, 0, 0),
                            segments=7, steps=3)
            rivets_r = pa
            for k in range(5):
                a = math.radians(-60 + k * 30)
                rivets_r.ball(0.04, V(1.05, 0.1, 4.78) + rotv(V(math.cos(a) * 0.42, math.sin(a) * 0.42, 0.04),
                                                               Y, 32), segments=6, rings=4)
        if side < 0:
            tips = hand_open(fo, wr, d, (1, -0.2, 0), side, s=2.0, fat=1.15, curl=(20, 35, 35))
            claws_on(nails, tips, 0.07, 0.045)
            wr2 = m.part("LeftWraps", "Leather", "Leather", bone="LeftForearm")
            for k in range(3):
                wrap(wr2, el + d * (0.38 + 0.16 * k), d, 0.245 - 0.015 * k, 0.12, thick=0.04,
                     tilt=10 * (1 if k % 2 else -1), n=10)
        else:
            c, t, tips = hand_grip(fo, wr, d, (0, 1, 0.55), side, s=2.0, fat=1.15, shaft_r=0.105)
            claws_on(nails, tips[:-1], 0.06, 0.04)
            vb = m.part("RightVambrace", iron, "Metal", bone="RightForearm", sharp=40)
            vb.lathe([(0.24, 0.0), (0.27, 0.08), (0.26, 0.9), (0.22, 1.0)], el + d * 0.32, el + d * 0.86, segments=10)
            for k in range(4):
                a = math.radians(k * 90 + 45)
                ax = orth((1, 0, 0), d)
                ay = d.cross(ax)
                for tt in (0.4, 0.78):
                    vb.ball(0.035, el + d * tt + (ax * math.cos(a) + ay * math.sin(a)) * 0.27, segments=5, rings=3)
            great_axe(m, c, t)

    # Legs: trousers, boots, an iron greave on the right shin only.
    for side, nm in SIDES:
        hp = V(side * 0.38, 0.02, 2.9)
        kn = V(side * 0.48, 0.15, 1.6)
        an = V(side * 0.48, 0.02, 0.42)
        th, sh = leg(m, side, hp, kn, an, (0.36, 0.28), (0.29, 0.2), "DarkLeather", bulge=(0.04, 0.05), n=12,
                     thigh_color=pants)
        th.ball(0.29, kn, segments=10, rings=6)
        f = rotv(Y, Z, -side * 8)
        sh.ball((0.3, 0.58, 0.28), V(an.x, an.y, 0.28) + f * 0.28, r=frame_z(Z, f.cross(Z)), segments=10,
                rings=7)
        sh.ball((0.26, 0.26, 0.3), V(an.x, an.y, 0.3) - f * 0.05, segments=10, rings=6)
        sh.lathe([(0.27, 0.0), (0.33, 0.15), (0.33, 0.85), (0.29, 1.0)], an + V(0, 0, 0.6), an + V(0, 0, 0.82),
                 segments=12)
        sole = m.part(f"{nm}Sole", (40, 32, 30), bone=f"{nm}Shin")
        sole.box((0.6, 1.08, 0.12), V(an.x, an.y, 0.06) + f * 0.22, r=G.rot(0, 0, -side * 8), bevel=0.05, segments=1)
        if side > 0:
            gr = m.part("RightGreave", iron, "Metal", bone="RightShin", sharp=40)
            rows = []
            for i, z in enumerate((1.55, 1.2, 0.85, 0.6)):
                rr = lerp(0.33, 0.27, i / 3)
                rows.append([V(an.x + math.cos(math.radians(a)) * rr, an.y + 0.02 + math.sin(math.radians(a)) * rr,
                               z) for a in (20, 55, 90, 125, 160)])
            slab(gr, rows, 0.06)
            gr.ball((0.24, 0.16, 0.22), kn + V(0, 0.24, 0.02), segments=12, rings=6)
        else:
            lw = m.part("LeftShinStraps", "Leather", "Leather", bone="LeftShin")
            d = nz(an - kn)
            for k in range(3):
                wrap(lw, kn + d * (0.35 + 0.18 * k), d, 0.275 - 0.015 * k, 0.1, thick=0.04, tilt=12 * (-1) ** k,
                     n=10)
    return ground(m)


def great_axe(m, c, axis):
    haft = m.part("AxeHaft", "DarkWood", "Wood", bone="RightForearm")
    haft.cylinder(0.1, 0.11, (0, 0, -1.75), (0, 0, 3.3), segments=10)
    haft.ball(0.11, (0, 0, -1.72), segments=10, rings=6)
    head = m.part("AxeHead", "Steel", "Metal", bone="RightForearm", sharp=35)
    rings = []
    for x, zl, zh, th in ((0.05, -0.32, 0.32, 0.2), (0.4, -0.38, 0.36, 0.16), (0.75, -0.62, 0.55, 0.12),
                          (1.02, -0.86, 0.76, 0.07), (1.16, -0.98, 0.86, 0.012)):
        ht = th / 2
        rings.append([V(x, 0, zl), V(x, ht, zl * 0.88), V(x, ht, zh * 0.88), V(x, 0, zh), V(x, -ht, zh * 0.88),
                      V(x, -ht, zl * 0.88)])
    vs = head.loft(rings)
    head.bend(vs, lambda co: V(-0.22 * (co.z / 0.9) ** 2 * (co.x / 1.16), 0, 0))
    head.move(vs, (0, 0, 2.7))
    head.box((0.3, 0.26, 0.85), (0, 0, 2.72), bevel=0.04)  # eye of the axe
    head.horn((-0.12, 0, 2.72), (-1, 0, -0.15), 0.6, 0.14, curve=(0, 0, -0.15), segments=8, steps=4)
    head.horn((0, 0, 3.15), (0, 0, 1), 0.45, 0.1, segments=8, steps=3)
    edge = m.part("AxeEdge", (226, 230, 238), "Metal", bone="RightForearm", sharp=35)
    e_r = []
    for x, zl, zh, th in ((1.0, -0.84, 0.74, 0.08), (1.17, -0.99, 0.87, 0.006)):
        ht = th / 2 + 0.004
        e_r.append([V(x, 0, zl), V(x, ht, zl * 0.9), V(x, ht, zh * 0.9), V(x, 0, zh), V(x, -ht, zh * 0.9),
                    V(x, -ht, zl * 0.9)])
    ev = edge.loft(e_r)
    edge.bend(ev, lambda co: V(-0.22 * (co.z / 0.9) ** 2 * (co.x / 1.16), 0, 0))
    edge.move(ev, (0, 0, 2.7))
    big = Matrix.Translation((0, 0, 2.72)) @ Matrix.Diagonal((1.3, 1.3, 1.3, 1.0)) @ Matrix.Translation((0, 0, -2.72))
    head.transform(list(head.bm.verts), big)
    edge.transform(list(edge.bm.verts), big)
    wraps = m.part("AxeWraps", "Leather", "Leather", bone="RightForearm")
    for i in range(4):
        wraps.torus(0.115, 0.03, (0, 0, -0.4 + i * 0.22), r=G.rot(12 if i % 2 else -12, 0, 0), segments=8, sides=4)
    for i in range(2):
        wraps.torus(0.115, 0.032, (0, 0, 2.05 + i * 0.12), segments=8, sides=4)
    riv = m.part("AxeRivets", "Bronze", "Metal", bone="RightForearm")
    for (x, z) in ((0.35, 2.55), (0.35, 2.88), (0.65, 2.72)):
        riv.ball((0.045, 0.1, 0.045), (x, 0, z), segments=6, rings=4)
    riv.transform(list(riv.bm.verts), big)
    weapon_to_hand([haft, head, edge, wraps, riv], c, axis, (0, -0.3, -1))


# --------------------------------------------------------------------------------------------------------------------
# 4. GoblinKing: level 25 legendary boss. Fat, crowned, caped, dripping in gold, a huge spiked golden mace.


def goblin_king():
    m = G.Model("GoblinKing", "Enemy", rig="Biped", hip=2.6)
    QUALITY["q"] = 1.3
    skin = (104, 150, 70)
    dark = G.shade(skin, 0.58)
    nail = (70, 58, 40)
    gold = "Gold"
    purple = (98, 40, 132)
    fur = (240, 236, 226)
    scar_c = (196, 128, 120)

    m.bone("Hips", (0, 0.05, 2.6))
    m.bone("Torso", (0, 0.1, 3.0))
    m.bone("Head", (0, 0.42, 6.8))
    m.bone("Cape", (0, -0.85, 6.6))
    s = 2.3
    hc = V(0, 0.88, 7.72)

    def P(x, y, z):
        return hc + V(x, y, z) * s

    jp = P(0, 0.02, -0.14)
    h = goblin_head(m, hc, s, skin, dark, (255, 90, 50), ears=0.95, ear_up=0.2, ear_droop=0.25, nose=1.2,
                    tusks=0.34, lower_teeth=11, upper_teeth=10, upper_fangs=0, brow=28, mouth_w=1.25, jaw_size=1.12,
                    jaw_bone="Jaw", jaw_pivot=jp, lid_drop=0.38, res=1.3,
                    neck=((0, 0.45, 6.55), (0, 0.72, 7.15), 0.62))
    # A dark maw behind the teeth, then drop the jaw a little so both rows of teeth show.
    h["mouth"].ball(V(0.3, 0.2, 0.13) * s, P(0, 0.36, -0.3), segments=12, rings=6)
    Mj = Matrix.Translation(jp) @ G.rot(-9, 0, 0) @ Matrix.Translation(-jp)
    for prt in (h["jaw"], h["jaw_teeth"]):
        prt.transform(list(prt.bm.verts), Mj)
    # Crown: gold band with points, gems, and a velvet cap. Built round the origin then tilted onto the head.
    crown = m.part("Crown", gold, "Metal", bone="Head", sharp=40)
    velvet = m.part("CrownVelvet", (150, 30, 50), "Fabric", bone="Head")
    rubies = m.part("Rubies", "Ruby", "Glass", bone="Head", sharp=30)
    sapph = m.part("Sapphires", "Sapphire", "Glass", bone="Head", sharp=30)
    emer = m.part("Emeralds", "Emerald", "Glass", bone="Head", sharp=30)
    cv = {crown: [], velvet: [], rubies: [], sapph: [], emer: []}
    R0 = 0.53 * s
    cv[crown] += skirt(crown, [st(0.0, 0, R0, R0, R0), st(0.5, 0, R0 + 0.12, R0 + 0.12, R0 + 0.12)], n=24,
                       thick=0.1)
    cv[crown] += crown.torus(R0 + 0.03, 0.06, (0, 0, 0.02), segments=24, sides=6)
    cv[crown] += crown.torus(R0 + 0.15, 0.05, (0, 0, 0.5), segments=24, sides=6)
    cv[velvet] += velvet.ball((R0 * 0.98, R0 * 0.98, 0.75), (0, 0, 0.15), segments=16, rings=8)
    for i in range(7):
        a = math.radians(90 + i * 360 / 7)
        base = V(math.cos(a) * (R0 + 0.06), math.sin(a) * (R0 + 0.06), 0.45)
        out = V(math.cos(a), math.sin(a), 0)
        tip = base + V(0, 0, 0.75 if i == 0 else 0.6) + out * 0.12
        cv[crown] += crown.cylinder(0.2, 0.0, base, tip, segments=4, roll=math.degrees(a) + 45)
        cv[crown] += crown.ball(0.09, tip + V(0, 0, 0.04), segments=8, rings=5)
        gp = V(math.cos(a) * (R0 + 0.16), math.sin(a) * (R0 + 0.16), 0.25)
        tgt = (rubies if i == 0 else (sapph if i % 2 else emer))
        cv[tgt] += tgt.gem(0.16 if i == 0 else 0.1, gp, r=frame_z(out, (0, 0, 1)), facets=8, height=0.7)
        top_g = rubies if i % 2 == 0 else sapph
        cv[top_g] += top_g.gem(0.07, tip + V(0, 0, 0.16), facets=6, height=1.3)
    Mc = Matrix.Translation(P(0, -0.04, 0.32)) @ G.rot(-6, 9, 0)
    for prt, vs in cv.items():
        prt.transform(vs, Mc)
    # Jewelled earring (left ear) and scars.
    crown.torus(0.2, 0.05, P(-0.6, -0.02, -0.02), r=G.rot(90, 0, -15), segments=16, sides=6)
    sapph.gem(0.11, P(-0.62, -0.02, -0.17), facets=8, height=1.4)
    # Scars: one slashing over the right eye (stitched), one across the left temple.
    scars = m.part("Scars", scar_c, bone="Head")
    cc, cr = P(0, -0.04, 0.12), V(0.58, 0.52, 0.5) * s
    for dirs in ((V(0.12, 1, 0.75), V(0.3, 1, 0.42), V(0.42, 1, 0.1), V(0.5, 0.9, -0.15)),
                 (V(-0.55, 0.8, 0.7), V(-0.75, 0.6, 0.55), V(-0.9, 0.35, 0.45))):
        pts = [on_ellipsoid(cc, cr, dv, 0.02) for dv in dirs]
        if dirs[0].x > 0:
            pts[-2:] = [pts[-2] + V(0, 0.12, 0), pts[-1] + V(0, 0.2, 0)]  # crosses the brow and cheek
        scars.tube(pts, [0.03] + [0.05] * (len(pts) - 2) + [0.03], segments=6)
        for k in range(len(pts) - 1):
            q = lerp(pts[k], pts[k + 1], 0.5)
            sd = nz(nz(pts[k + 1] - pts[k]).cross(Y))
            scars.cylinder(0.02, 0.02, q - sd * 0.13, q + sd * 0.13, segments=4)

    torso_st = [
        st(2.55, 0.05, 1.3, 1.2, 1.05),
        st(3.0, 0.2, 1.6, 1.6, 1.15),
        st(3.7, 0.3, 1.85, 1.95, 1.25),
        st(4.5, 0.3, 1.9, 1.85, 1.3),
        st(5.3, 0.25, 1.85, 1.45, 1.35, pw=2.2),
        st(6.0, 0.2, 1.75, 1.05, 1.35, pw=2.4),
        st(6.55, 0.25, 1.45, 0.85, 1.15, tilt=10),
        st(6.9, 0.35, 0.85, 0.65, 0.75, tilt=18),
    ]
    torso = m.part("TorsoSkin", skin, bone="Torso", subdiv=1)
    body(torso, torso_st, n=18)
    torso.ball(0.09, surf(torso_st, 3.25, 90, -0.06), segments=8, rings=6)
    for sd in (-1, 1):  # saggy chest
        torso.ball((0.62, 0.35, 0.45), surf(torso_st, 5.55, 90 + sd * 33, -0.25), r=G.rot(-10, 0, sd * 20),
                   segments=12, rings=8)
    tgold = m.part("TorsoGold", gold, "Metal", bone="Torso", sharp=40)
    border, grid = surf_plate(tgold, torso_st, 3.6, 5.0, 58, 122, 0.1, 0.1, rows=5, cols=6)
    tgold.tube(border + [border[0]], 0.08, segments=6)
    for q in border[::2]:
        tgold.ball(0.08, q + surf_n(torso_st, q.z, 90) * 0.08, segments=8, rings=5)
    tgem = m.part("TorsoRuby", "Ruby", "Glass", bone="Torso", sharp=30)
    centre = surf(torso_st, 4.3, 90, 0.16)
    tgold.torus(0.36, 0.07, centre, r=G.rot(90, 0, 0), segments=18, sides=6)
    tgem.gem(0.32, centre + V(0, 0.04, 0), r=G.rot(-90, 0, 0), facets=10, height=0.6)
    for a, z in ((70, 4.65), (110, 4.65), (70, 3.9), (110, 3.9)):
        tgem.gem(0.1, surf(torso_st, z, a, 0.17), r=frame_z(surf_n(torso_st, z, a), (0, 0, 1)), facets=6,
                 height=0.7)
    # Gold chains draped across the chest, with a medallion.
    for zc, sag, rr in ((6.15, 0.55, 0.11), (6.05, 1.05, 0.13)):
        pts = []
        for i in range(15):
            u = i / 14
            a = lerp(150, 30, u)
            z = zc - sag * math.sin(math.pi * u)
            pts.append(surf(torso_st, z, a, 0.12))
        chain(tgold, pts, link=rr * 1.55, r=rr, wire=0.035, sides=4, segs=8)
    med = surf(torso_st, 5.0, 90, 0.16)
    tgold.cylinder(0.32, 0.32, med - V(0, 0.04, 0), med + V(0, 0.06, 0), segments=16)
    tgold.torus(0.32, 0.05, med + V(0, 0.06, 0), r=G.rot(90, 0, 0), segments=16, sides=5)
    tgem.gem(0.17, med + V(0, 0.1, 0), r=G.rot(-90, 0, 0), facets=8, height=0.6)
    # Fur collar with ermine spots, and gold clasps for the cape.
    collar = m.part("FurCollar", fur, "Fabric", bone="Torso")
    spots = m.part("ErmineSpots", "Black", bone="Torso")
    rng = random.Random(11)
    cpath = []
    for i in range(21):
        a = math.radians(lerp(122, 418, i / 20))
        cpath.append(V(math.cos(a) * 1.48, 0.28 + math.sin(a) * 1.14, 6.66 + 0.14 * max(0.0, -math.sin(a))))
    fluff = collar.tube(cpath, [0.3] + [0.46] * 19 + [0.3], segments=12)
    collar.jitter(fluff, 0.05, seed=4)
    for i in range(1, 20, 2):
        q = cpath[i]
        out = nz(V(q.x, q.y - 0.28, 0))
        rr = 0.26 + rng.uniform(0, 0.08)
        collar.ball(rr, q + out * 0.3 + V(0, 0, 0.18), segments=8, rings=6)
        if i % 4 == 1:
            spots.horn(q + out * 0.5 + V(0, 0, 0.12), nz(out * 0.5 - Z), 0.22, 0.055, segments=5, steps=2)
        else:
            spots.horn(q + V(0, 0, 0.47), nz(out * 0.3 + Z * 0.2 + out), 0.2, 0.05, segments=5, steps=2)
    for sd in (-1, 1):
        cl = V(sd * 0.95, 0.95, 6.55)
        tgold.cylinder(0.24, 0.24, cl - V(0, 0.03, 0), cl + V(0, 0.08, 0), segments=12)
        tgem.gem(0.12, cl + V(0, 0.1, 0), r=G.rot(-90, 0, 0), facets=8, height=0.6)
    tgold.tube([V(-0.95, 1.0, 6.55), V(0, 1.12, 6.2), V(0.95, 1.0, 6.55)], 0.05, segments=6)

    # Royal cape (Cape bone) with folds and a fur hem.
    cape = m.part("Cape", purple, "Fabric", bone="Cape")
    rows = []
    zs = (6.75, 6.1, 5.2, 4.2, 3.2, 2.2, 1.2, 0.3)
    cols = 15
    for i, z in enumerate(zs):
        u = i / (len(zs) - 1)
        rx = (1.45, 1.95, 2.15, 2.25, 2.35, 2.45, 2.55, 2.65)[i]
        ry = (1.2, 1.5, 1.62, 1.7, 1.76, 1.82, 1.9, 1.98)[i]
        a0, a1 = (205, 335) if i == 0 else (200, 340)
        row = []
        for j in range(cols):
            a = math.radians(lerp(a0, a1, j / (cols - 1)))
            fold = 1 + (0.025 + 0.09 * u) * math.sin(math.pi * 2.5 * j / (cols - 1) * 2)
            hem_dip = -0.12 * (j % 2) * (i == len(zs) - 1)
            row.append(V(math.cos(a) * rx * fold, 0.12 + math.sin(a) * ry * fold, z + hem_dip))
        rows.append(row)
    slab(cape, rows, 0.08)
    capefur = m.part("CapeFur", fur, "Fabric", bone="Cape")
    hem = [q + V(0, 0, 0.08) for q in rows[-1]]
    hv = capefur.tube(hem, 0.2, segments=8)
    capefur.jitter(hv, 0.03, seed=2)
    for j in (0, cols - 1):
        capefur.tube([rows[i][j] for i in range(1, len(rows))], 0.14, segments=7)
    # Gold trim above the fur hem and the royal crown emblem on the back.
    cgold = m.part("CapeGold", gold, "Metal", bone="Cape", sharp=40)
    trim = []
    for j in range(1, cols - 1):
        q = lerp(rows[-2][j], rows[-1][j], 0.62)
        trim.append(q + nz(V(q.x, q.y - 0.12, 0)) * 0.06)
    cgold.tube(trim, 0.055, segments=6)
    ec = V(0, 0.12 - 1.7 * (1 + 0.025 + 0.09 * 3 / 7) - 0.07, 4.25)
    cgold.box((0.8, 0.08, 0.2), ec, bevel=0.03, segments=1)
    for k, x in enumerate((-0.32, 0.0, 0.32)):
        h = 0.5 if x == 0 else 0.36
        cgold.cylinder(0.12, 0.0, ec + V(x, 0, 0.08), ec + V(x, 0, 0.08 + h), segments=4, roll=45)
        cgold.ball(0.065, ec + V(x, 0, 0.12 + h), segments=8, rings=5)

    # Hips: royal breeches with a gold hem.
    hips_st = [st(3.0, 0.15, 1.45, 1.3, 1.1), st(2.6, 0.08, 1.5, 1.3, 1.1), st(1.9, 0.08, 1.62, 1.4, 1.25)]
    brc = m.part("Breeches", purple, "Fabric", bone="Hips")
    skirt(brc, hips_st, n=22, thick=0.08)
    brc.ball((1.3, 1.05, 0.7), (0, 0.08, 2.4), segments=14, rings=8)
    hgold = m.part("HipsGold", gold, "Metal", bone="Hips")
    band(hgold, ring_of(st(1.93, 0.08, 1.64, 1.42, 1.27), 22), 0.16, 0.06)

    # Arms: fat, gold bracelets and rings.
    for side, nm in SIDES:
        sh = V(side * 1.75, 0.15, 6.15)
        el = V(side * 2.22, 0.2, 4.6)
        wr = V(-2.32, 0.5, 3.35) if side < 0 else el + nz(V(0.02, 0.42, -0.9)) * 1.2
        up, fo = arm(m, side, sh, el, wr, (0.6, 0.5), (0.5, 0.38), skin, bulge=(0.07, 0.06), n=14, delt=1.12)
        d = nz(wr - el)
        nails = m.part(f"{nm}Nails", nail, bone=f"{nm}Forearm")
        gl = m.part(f"{nm}Gold", gold, "Metal", bone=f"{nm}Forearm")
        fingers = []
        for k in range(2):
            gl.torus(0.42 - k * 0.02, 0.07, el + d * (0.72 + k * 0.12), r=frame_z(d, (1, 0, 0)), segments=16, sides=6)
        if side < 0:
            tips = hand_open(fo, wr, d, (1, -0.2, 0), side, s=3.0, fat=1.3, fingers_out=fingers, fseg=8)
            claws_on(nails, tips, 0.14, 0.07)
            finger_rings(gl, fingers, (0, 2, 3), 0.115, 0.035)
            ggem = m.part("LeftRingGems", "Ruby", "Glass", bone="LeftForearm")
            for k in (0, 2, 3):
                q = lerp(fingers[k][0], fingers[k][1], 0.55)
                ggem.gem(0.06, q + V(-0.13, 0.0, 0), r=G.rot(0, -90, 0), facets=6, height=0.8)
        else:
            c, t, tips = hand_grip(fo, wr, d, (0, 1, 0.55), side, s=3.0, fat=1.3, shaft_r=0.13,
                                   fingers_out=fingers, fseg=8)
            claws_on(nails, tips[:-1], 0.1, 0.06)
            finger_rings(gl, fingers, (1, 3), 0.115, 0.035)
            royal_mace(m, c, t)

    # Legs: short, fat; breeches over the thighs; bare feet.
    for side, nm in SIDES:
        hp = V(side * 0.75, 0.05, 2.55)
        kn = V(side * 0.98, 0.3, 1.38)
        an = V(side * 0.95, 0.1, 0.45)
        th, sh = leg(m, side, hp, kn, an, (0.75, 0.58), (0.55, 0.42), skin, bulge=(0.06, 0.06), n=14,
                     thigh_color=purple)
        th.ball(0.6, kn + V(0, 0, 0.1), segments=14, rings=8)
        sh.ball(0.42, an, segments=12, rings=7)
        nails = m.part(f"{nm}Toenails", nail, bone=f"{nm}Shin")
        foot(sh, nails, an, side, s=2.6, toes=4, splay=14, claw=0.07, toe_r=0.07)
    return ground(m)


def royal_mace(m, c, axis):
    haft = m.part("MaceHaft", "DarkWood", "Wood", bone="RightForearm")
    haft.cylinder(0.13, 0.15, (0, 0, -1.4), (0, 0, 3.0), segments=12)
    goldp = m.part("MaceGold", "Gold", "Metal", bone="RightForearm", sharp=40)
    for z in (-1.35, -0.55, 0.55, 1.4, 2.3):
        goldp.torus(0.16, 0.05, (0, 0, z), segments=14, sides=5)
    goldp.lathe([(0.0, 0.0), (0.2, 0.05), (0.24, 0.2), (0.15, 0.35), (0.0, 0.4)], (0, 0, -1.8), segments=12)
    goldp.lathe([(0.15, 0.0), (0.3, 0.25), (0.22, 0.45)], (0, 0, 2.6), segments=12)
    hc_ = V(0, 0, 3.65)
    goldp.ball(0.82, hc_, segments=18, rings=12)
    goldp.torus(0.84, 0.07, hc_, segments=24, sides=6)  # raised band round the middle
    spikes = m.part("MaceSpikes", "Silver", "Metal", bone="RightForearm")
    for ring_z, count, ln, off in ((0.0, 8, 0.62, 22.5), (0.55, 6, 0.48, 0.0), (-0.55, 6, 0.42, 30.0)):
        for i in range(count):
            a = math.radians(i * 360 / count + off)
            o = V(math.cos(a), math.sin(a), ring_z).normalized()
            spikes.horn(hc_ + o * 0.74, o, ln, 0.13, segments=7, steps=3)
    spikes.horn(hc_ + V(0, 0, 0.75), (0, 0, 1), 0.65, 0.15, segments=8, steps=3)
    grip = m.part("MaceGrip", (110, 34, 60), "Leather", bone="RightForearm")
    for i in range(7):
        grip.torus(0.15, 0.04, (0, 0, -0.45 + i * 0.15), r=G.rot(12 if i % 2 else -12, 0, 0), segments=12, sides=4)
    gem = m.part("MaceGems", "Emerald", "Glass", bone="RightForearm", sharp=30)
    for i in range(4):
        a = math.radians(i * 90)
        o = V(math.cos(a), math.sin(a), 0)
        gem.gem(0.12, V(0, 0, 2.82) + o * 0.29, r=frame_z(o, (0, 0, 1)), facets=8, height=0.6)
    gem.gem(0.12, (0, 0, -1.85), facets=8, height=1.2)
    weapon_to_hand([haft, goldp, spikes, grip, gem], c, axis, (0, -0.3, -1))


# --------------------------------------------------------------------------------------------------------------------
# 5. Kobold: level 11. Scaly reptile-dog miner with a candle helmet and a pickaxe.


def kobold():
    m = G.Model("Kobold", "Enemy", rig="Biped", hip=1.12)
    QUALITY["q"] = 0.9
    skin = (206, 84, 46)
    belly = (240, 178, 112)
    ridge = (140, 48, 34)
    claw = "Horn"
    m.bone("Hips", (0, -0.05, 1.12))
    m.bone("Torso", (0, -0.02, 1.32))
    m.bone("Head", (0, 0.24, 2.22))
    m.bone("Tail", (0, -0.28, 1.12))
    hc = V(0, 0.36, 2.58)

    def P(x, y, z):
        return hc + V(x, y, z)

    head = m.part("Head", skin, bone="Head")
    capsule(head, (0, 0.18, 2.12), (0, 0.32, 2.45), 0.13, 0.12, n=10, body_rings=2)
    head.ball((0.34, 0.34, 0.31), P(0, -0.04, 0.04), segments=16, rings=10)
    snout = [st(hc.z + 0.0, 0, 0.22, 0.2), st(hc.z - 0.03, 0, 0.18, 0.16), st(hc.z - 0.06, 0, 0.14, 0.12)]
    # Snout as a loft along +Y (rings in XZ).
    rings = []
    for y, rx, rz, zc in ((0.1, 0.24, 0.2, -0.02), (0.36, 0.2, 0.15, -0.04), (0.58, 0.16, 0.11, -0.06),
                          (0.72, 0.12, 0.08, -0.06), (0.78, 0.07, 0.05, -0.06)):
        rings.append([P(math.cos(a) * rx, y, zc + math.sin(a) * rz) for a in
                      (2 * math.pi * i / 12 for i in range(12))])
    head.loft(rings)
    for sd in (-1, 1):
        head.ball((0.12, 0.14, 0.06), P(sd * 0.16, 0.24, 0.12), r=G.rot(0, -sd * 18, 0), segments=10, rings=6)
        head.ball((0.07, 0.08, 0.06), P(sd * 0.07, 0.66, 0.0), segments=8, rings=5)  # nostril bumps
    jaw = head
    jrings = []
    for y, rx, rz, zc in ((0.08, 0.2, 0.1, -0.2), (0.34, 0.17, 0.08, -0.2), (0.58, 0.12, 0.06, -0.18),
                          (0.7, 0.08, 0.04, -0.16)):
        jrings.append([P(math.cos(a) * rx, y, zc + math.sin(a) * rz) for a in
                       (2 * math.pi * i / 10 for i in range(10))])
    jaw.loft(jrings)
    mouth = m.part("Mouth", (70, 24, 26), bone="Head")
    mouth.ball((0.15, 0.36, 0.035), P(0, 0.38, -0.13), segments=10, rings=5)
    teeth = m.part("Teeth", "Teeth", bone="Head")
    for sd in (-1, 1):
        for i in range(4):
            y = 0.24 + i * 0.13
            x = sd * (0.17 - i * 0.025)
            teeth.horn(P(x, y, -0.1), (0, 0.1, -1), 0.06 + 0.02 * (i == 0), 0.022, segments=5, steps=2)
        teeth.horn(P(sd * 0.12, 0.52, -0.16), (0, 0.1, 1), 0.06, 0.02, segments=5, steps=2)
    eyes = m.part("Eyes", (255, 176, 40), "Neon", bone="Head")
    pupils = m.part("Pupils", "Black", bone="Head")
    for sd in (-1, 1):
        eye(eyes, pupils, head, P(sd * 0.2, 0.22, 0.04), 0.115, sd, angry=14, slit=True, look=(sd * 0.4, 1, 0),
            lid_drop=0.32)
    nose = m.part("Nostrils", (60, 20, 20), bone="Head")
    for sd in (-1, 1):
        nose.ball(0.025, P(sd * 0.06, 0.74, 0.01), segments=6, rings=4)
    horns = m.part("Horns", "Horn", bone="Head")
    for sd in (-1, 1):
        horns.horn(P(sd * 0.2, -0.12, 0.2), nz(V(sd * 0.3, -1, 0.35)), 0.34, 0.07, curve=V(0, 0, 0.08), segments=7,
                   steps=5)
        horns.horn(P(sd * 0.26, -0.02, 0.04), nz(V(sd * 0.6, -1, 0.1)), 0.18, 0.04, segments=6, steps=3)
    frills = m.part("Frills", ridge, bone="Head")
    for sd in (-1, 1):
        for i in range(3):
            frills.horn(P(sd * 0.3, -0.08 - i * 0.06, -0.06 - i * 0.04), nz(V(sd * 1, -0.6, -0.1 - i * 0.2)),
                        0.2 - i * 0.03, 0.05, segments=5, steps=2)
    # Mining helmet with a candle.
    helm = m.part("Helmet", (120, 124, 132), "Metal", bone="Head", sharp=40)
    hz = 0.2  # helmet rim height above the head centre (it sits on top of the skull, eyes stay clear)
    helm.ball((0.37, 0.37, 0.27), P(0, -0.04, hz + 0.04), segments=16, rings=9)
    helm.lathe([(0.36, 0.0), (0.44, 0.02), (0.45, 0.05), (0.37, 0.07)], P(0, -0.04, hz - 0.02), segments=18)
    helm.cylinder(0.07, 0.09, P(0, 0.27, hz + 0.16), P(0, 0.33, hz + 0.27), segments=10)
    helm.lathe([(0.0, 0.0), (0.11, 0.0), (0.12, 0.05)], P(0, 0.33, hz + 0.27), segments=10)
    rivh = m.part("HelmetBand", "Bronze", "Metal", bone="Head")
    rivh.torus(0.37, 0.025, P(0, -0.04, hz + 0.06), segments=18, sides=4)
    for k in range(6):
        a = math.radians(30 + k * 60)
        rivh.ball(0.03, P(math.cos(a) * 0.38, -0.04 + math.sin(a) * 0.38, hz + 0.06), segments=6, rings=4)
    candle = m.part("Candle", (238, 228, 196), bone="Head")
    candle.cylinder(0.06, 0.055, P(0, 0.33, hz + 0.28), P(0, 0.33, hz + 0.47), segments=8)
    candle.ball((0.065, 0.065, 0.03), P(0, 0.33, hz + 0.44), segments=8, rings=4)
    candle.horn(P(0.04, 0.36, hz + 0.41), (0.3, 0.3, -1), 0.08, 0.02, segments=5, steps=2)  # wax drip
    flame = m.part("Flame", (255, 196, 80), "Neon", bone="Head", glow={"range": 10, "brightness": 1.5})
    flame.lathe([(0.0, 0.0), (0.05, 0.03), (0.055, 0.08), (0.03, 0.15), (0.0, 0.22)], P(0, 0.33, hz + 0.48),
                segments=8)

    torso_st = [
        st(1.08, -0.04, 0.3, 0.28, 0.26),
        st(1.32, 0.0, 0.36, 0.34, 0.28),
        st(1.62, 0.06, 0.38, 0.35, 0.3),
        st(1.92, 0.12, 0.38, 0.28, 0.32, pw=2.2),
        st(2.12, 0.2, 0.32, 0.22, 0.28, tilt=15),
        st(2.24, 0.26, 0.17, 0.14, 0.16, tilt=25),
    ]
    torso = m.part("TorsoSkin", skin, bone="Torso", subdiv=1)
    body(torso, torso_st, n=12)
    bel = m.part("BellyScales", belly, bone="Torso")
    for i in range(5):
        z = 1.24 + i * 0.16
        q = surf(torso_st, z, 90, -0.04)
        bel.ball((0.24 - abs(i - 2) * 0.02, 0.08, 0.09), q, r=G.rot(-10, 0, 0), segments=10, rings=5)
    spines = m.part("BackRidge", ridge, bone="Torso")
    for i in range(5):
        z = 1.3 + i * 0.18
        q = surf(torso_st, z, 270, -0.02)
        spines.horn(q, nz(V(0, -1, 0.6)), 0.2 - 0.015 * i, 0.07, segments=5, steps=2)
    gear = m.part("Harness", "Leather", "Leather", bone="Torso")
    band(gear, sash(torso_st, 1.68, 0.36, 0.03, high_side=1), 0.08, 0.03)
    gear.box((0.14, 0.1, 0.16), surf(torso_st, 1.6, 140, 0.07), r=G.rot(0, 0, 50), bevel=0.03)
    # Hips: loincloth and belt with a tool pouch.
    loin = m.part("Loincloth", (120, 104, 80), "Fabric", bone="Hips")
    skirt(loin, [st(1.3, 0.0, 0.36, 0.34, 0.28), st(1.12, -0.03, 0.38, 0.35, 0.3), st(0.88, -0.03, 0.4, 0.37, 0.32)],
          n=16, thick=0.03, jag=0.05)
    loin.ball((0.3, 0.25, 0.18), (0, -0.03, 1.08), segments=10, rings=6)
    belt = m.part("Belt", "DarkLeather", "Leather", bone="Hips")
    band(belt, ring_of(st(1.28, 0.0, 0.38, 0.36, 0.3), 16), 0.09, 0.04)
    belt.box((0.16, 0.12, 0.18), surf([st(1.18, -0.02, 0.38, 0.36, 0.3)], 1.18, 30, 0.08), r=G.rot(0, 0, 30),
             bevel=0.03)

    # Tail with ridge spines.
    tail = m.part("Tail", skin, bone="Tail")
    tpts = [V(0, -0.2, 1.15), V(0, -0.5, 0.92), V(0, -0.85, 0.55), V(0.08, -1.2, 0.3), V(0.22, -1.55, 0.26),
            V(0.38, -1.8, 0.36)]
    tail.tube(tpts, [0.17, 0.15, 0.12, 0.09, 0.06, 0.015], segments=10)
    tsp = m.part("TailRidge", ridge, bone="Tail")
    for i in range(1, 5):
        q = tpts[i]
        dd = nz(tpts[i + 1] - tpts[i - 1])
        upv = orth((0, 0, 1), dd)
        tsp.horn(q + upv * [0.17, 0.15, 0.12, 0.09, 0.06][i] * 0.8, nz(upv - dd * 0.6), 0.17 - 0.02 * i, 0.055,
                 segments=5, steps=2)

    # Arms: thin, three clawed fingers. Pickaxe in the right hand.
    for side, nm in SIDES:
        sh = V(side * 0.33, 0.16, 2.0)
        el = V(side * 0.45, 0.1, 1.6)
        wr = V(-0.5, 0.2, 1.25) if side < 0 else el + nz(V(0.02, 0.42, -0.9)) * 0.36
        up, fo = arm(m, side, sh, el, wr, (0.09, 0.075), (0.08, 0.065), skin, bulge=(0.01, 0.015))
        d = nz(wr - el)
        cl = m.part(f"{nm}Claws", claw, bone=f"{nm}Forearm")
        if side < 0:
            tips = hand_open(fo, wr, d, (1, -0.2, 0), side, s=0.95, nf=3, curl=(18, 30, 30))
            claws_on(cl, tips, 0.07, 0.022)
        else:
            c, t, tips = hand_grip(fo, wr, d, (0, 1, 0.5), side, s=0.95, nf=3, shaft_r=0.045)
            claws_on(cl, tips[:-1], 0.05, 0.02)
            pickaxe(m, c, t)

    # Legs: digitigrade with clawed feet.
    for side, nm in SIDES:
        hp = V(side * 0.22, -0.05, 1.1)
        kn = V(side * 0.29, 0.18, 0.72)
        hk = V(side * 0.29, -0.14, 0.32)
        an = V(side * 0.29, 0.0, 0.1)
        th, sh = leg(m, side, hp, kn, an, (0.15, 0.11), (0.1, 0.06), skin, hock=hk, r_hock=0.065)
        cl = m.part(f"{nm}ToeClaws", claw, bone=f"{nm}Shin")
        foot(sh, cl, an + V(0, 0.08, 0), side, s=0.85, toes=3, splay=10, length=0.5, heel=False, claw=0.1)
    return ground(m)


def pickaxe(m, c, axis):
    haft = m.part("PickHaft", "Wood", "Wood", bone="RightForearm")
    haft.cylinder(0.045, 0.05, (0, 0, -0.45), (0, 0, 1.6), segments=8)
    head = m.part("PickHead", "Iron", "Metal", bone="RightForearm", sharp=35)
    head.box((0.16, 0.14, 0.2), (0, 0, 1.5), bevel=0.03)
    head.horn((0.06, 0, 1.5), (1, 0, 0.1), 0.62, 0.075, curve=(0, 0, -0.22), segments=6, steps=5)
    rings = []
    for x, w, h in ((-0.06, 0.07, 0.09), (-0.3, 0.06, 0.07), (-0.5, 0.05, 0.08), (-0.56, 0.02, 0.08)):
        rings.append([V(x, w, h), V(x, -w, h), V(x, -w, -h), V(x, w, -h)])
    vs = head.loft(rings)
    head.move(vs, (0, 0, 1.5))
    head.bend(vs, lambda co: V(0, 0, -0.25 * (co.x / 0.56) ** 2))
    wrap_ = m.part("PickWrap", "DarkLeather", "Leather", bone="RightForearm")
    for i in range(3):
        wrap_.torus(0.055, 0.016, (0, 0, -0.2 + i * 0.09), segments=8, sides=4)
    wrap_.torus(0.06, 0.018, (0, 0, 1.36), segments=8, sides=4)
    weapon_to_hand([haft, head, wrap_], c, axis, (0, 0.3, -1))


# --------------------------------------------------------------------------------------------------------------------
# 6. Gnoll: level 13. Hunched spotted hyena-man with bone-and-leather armour and a spiked flail.


def gnoll():
    m = G.Model("Gnoll", "Enemy", rig="Biped", hip=2.72)
    QUALITY["q"] = 0.9
    fur = (200, 164, 108)
    fur_dk = (176, 140, 90)
    spot = (104, 76, 50)
    mane = (52, 40, 34)
    muzzle = (74, 62, 54)
    claw = (40, 34, 30)
    m.bone("Hips", (0, -0.1, 2.72))
    m.bone("Torso", (0, -0.05, 3.12))
    m.bone("Head", (0, 0.8, 4.58))
    m.bone("Tail", (0, -0.52, 2.86))
    s = 1.14
    hc = V(0, 1.1, 5.02)

    def P(x, y, z):
        return hc + V(x, y, z) * s

    head = m.part("Head", fur, bone="Head")
    capsule(head, (0, 0.7, 4.48), (0, 0.98, 4.9), 0.38, 0.33, n=12, body_rings=2)  # thick neck
    head.ball(V(0.42, 0.44, 0.4) * s, P(0, -0.05, 0.05), segments=16, rings=10)
    for sd in (-1, 1):
        head.ball(V(0.2, 0.18, 0.15) * s, P(sd * 0.27, 0.22, -0.05), segments=10, rings=6)  # cheeks
        head.ball(V(0.17, 0.14, 0.08) * s, P(sd * 0.17, 0.32, 0.2), r=G.rot(0, -sd * 24, 0), segments=10, rings=6)
    mz = m.part("Muzzle", muzzle, bone="Head")
    rings = []
    for y, rx, rz, zc in ((0.18, 0.27, 0.24, -0.05), (0.45, 0.22, 0.19, -0.08), (0.72, 0.17, 0.15, -0.1),
                          (0.92, 0.13, 0.12, -0.1), (1.0, 0.08, 0.07, -0.1)):
        rings.append([P(math.cos(a) * rx, y, zc + math.sin(a) * rz * (1.0 if math.sin(a) > 0 else 0.7)) for a in
                      (2 * math.pi * i / 14 for i in range(14))])
    mz.loft(rings)
    m.bone("Jaw", P(0, 0.1, -0.18))
    jw = m.part("JawFur", muzzle, bone="Jaw")
    jr = []
    for y, rx, rz, zc in ((0.12, 0.22, 0.12, -0.3), (0.45, 0.18, 0.1, -0.33), (0.75, 0.13, 0.07, -0.32),
                          (0.88, 0.09, 0.05, -0.3)):
        jr.append([P(math.cos(a) * rx, y, zc + math.sin(a) * rz) for a in (2 * math.pi * i / 12 for i in range(12))])
    jw.loft(jr)
    mouth = m.part("Mouth", (80, 26, 34), bone="Head")
    mouth.ball(V(0.16, 0.42, 0.06) * s, P(0, 0.5, -0.22), segments=12, rings=5)
    blk = m.part("NoseBlack", "Black", bone="Head")
    blk.ball(V(0.11, 0.08, 0.08) * s, P(0, 1.02, -0.03), segments=10, rings=6)
    teeth = m.part("Teeth", "Teeth", bone="Head")
    jteeth = m.part("JawTeeth", "Teeth", bone="Jaw")
    for sd in (-1, 1):
        for i in range(4):
            y = 0.42 + i * 0.13
            x = sd * (0.19 - i * 0.025)
            teeth.horn(P(x, y, -0.18), (0, 0.1, -1), 0.07, 0.028, segments=5, steps=2)
            jteeth.horn(P(x * 0.92, y - 0.03, -0.24), (0, 0.1, 1), 0.06, 0.025, segments=5, steps=2)
        teeth.horn(P(sd * 0.13, 0.86, -0.17), (sd * 0.1, 0.15, -1), 0.15, 0.045, segments=6, steps=3)
        jteeth.horn(P(sd * 0.11, 0.78, -0.25), (0, 0.2, 1), 0.13, 0.04, segments=6, steps=3)
    eyes = m.part("Eyes", (255, 160, 40), "Neon", bone="Head")
    for sd in (-1, 1):
        eye(eyes, blk, head, P(sd * 0.2, 0.3, 0.1), 0.085 * s, sd, angry=26, slit=False, lid_drop=0.42)
    inner = m.part("InnerEars", (120, 84, 70), bone="Head")
    for sd in (-1, 1):
        ear(head, P(sd * 0.26, -0.1, 0.3), sd, 0.54 * s, 0.155 * s, up=1.8, back=0.3, cup=0.4, inner=inner,
            tip=0.5, prof_w=[0.66, 0.95, 1.05, 1.02, 0.85, 0.5])
    hmane = m.part("HeadMane", mane, bone="Head")
    rng = random.Random(7)
    for i in range(7):
        t = i / 6
        q = P(0, lerp(0.3, -0.42, t), 0.38 - 0.28 * t * t)
        for sd in ((0,) if i < 2 else (-1, 1)):
            hmane.horn(q + V(sd * 0.07, 0, 0), nz(V(sd * 0.3, -0.7, 0.9 - t)), 0.28 + rng.uniform(-0.04, 0.08),
                       0.075, curve=V(0, -0.07, 0), segments=5, steps=3)
    for k in range(5):  # a few dark spots on the crown and cheeks
        dv = V((k - 2) * 0.35, -0.2 + 0.25 * (k % 2), 0.6 - 0.15 * (k % 3))
        q = on_ellipsoid(P(0, -0.05, 0.05), V(0.42, 0.44, 0.4) * s, dv, -0.01)
        hmane.ball((0.06, 0.07, 0.02), q, r=frame_z(dv, (0, 0, 1)), segments=6, rings=3)

    torso_st = [
        st(2.75, -0.1, 0.58, 0.42, 0.45),
        st(3.15, -0.02, 0.62, 0.45, 0.48),
        st(3.6, 0.12, 0.72, 0.52, 0.55, pw=2.2, tilt=10),
        st(4.0, 0.3, 0.85, 0.55, 0.62, pw=2.4, tilt=20),
        st(4.35, 0.48, 0.88, 0.5, 0.65, pw=2.5, tilt=28),
        st(4.6, 0.66, 0.68, 0.4, 0.55, tilt=35),
        st(4.75, 0.82, 0.36, 0.3, 0.36, tilt=45),
    ]
    torso = m.part("TorsoFur", fur, bone="Torso", subdiv=1)
    body(torso, torso_st, n=14)
    tm = m.part("Mane", mane, bone="Torso")
    for i in range(7):
        t = i / 6
        z = lerp(4.72, 3.5, t)
        q = surf(torso_st, z, 270, -0.03)
        for sd in (-1, 1):
            tm.horn(q + V(sd * 0.07, 0, 0), nz(V(sd * 0.3, -0.8, 0.9)), 0.36 - 0.16 * t, 0.075,
                    curve=V(0, -0.06, 0), segments=5, steps=3)
    sp = m.part("Spots", spot, bone="Torso")
    rng = random.Random(3)
    for i in range(18):
        z = rng.uniform(3.0, 4.5)
        a = rng.uniform(0, 360)
        if 50 < a < 130:
            continue
        q = surf(torso_st, z, a, -0.015)
        nrm = surf_n(torso_st, z, a)
        r = rng.uniform(0.07, 0.12)
        sp.ball((r, r * 1.2, 0.035), q, r=frame_z(nrm, (0, 0, 1)), segments=7, rings=3)
    chest = m.part("ChestFur", (232, 208, 160), bone="Torso")
    for z, rr in ((4.25, 0.36), (3.85, 0.3), (3.45, 0.26)):
        nrm = surf_n(torso_st, z, 90)
        chest.ball((rr, rr * 1.2, 0.07), surf(torso_st, z, 90, -0.04), r=frame_z(nrm, (0, 0, 1)), segments=10,
                   rings=5)
    # Bone and leather armour: crossing straps, a skull on the left shoulder, a fang necklace, rib plate.
    st_ = m.part("Straps", "DarkLeather", "Leather", bone="Torso")
    band(st_, sash(torso_st, 3.8, 0.55, 0.06, high_side=-1, step=30), 0.14, 0.05)
    band(st_, sash(torso_st, 3.8, 0.55, 0.06, high_side=1, step=30), 0.14, 0.05)
    bones = m.part("Bones", "Bone", bone="Torso")
    sk_c = V(-0.78, 0.45, 4.62)
    bones.ball((0.28, 0.36, 0.22), sk_c, segments=10, rings=7)
    bones.ball((0.14, 0.3, 0.11), sk_c + V(0, 0.36, -0.07), segments=8, rings=5)
    for sd in (-1, 1):
        bones.horn(sk_c + V(sd * 0.18, -0.08, 0.14), nz(V(sd * 0.8, -0.4, 0.6)), 0.55, 0.08, curve=V(0, -0.1, 0.18),
                   segments=6, steps=4)
    for i in range(7):
        t = i / 6
        a = lerp(30, 150, t)
        z = 4.45 - 0.35 * math.sin(math.pi * t)
        q = surf(torso_st, z, a, 0.06)
        bones.horn(q, nz(V(0, 0.3, -1)), 0.2 + 0.08 * math.sin(math.pi * t), 0.045, curve=V(0, 0.05, 0), segments=5,
                   steps=3)
    for i in range(3):
        z = 3.6 + i * 0.18
        a0, a1 = 25, 70
        pts = [surf(torso_st, z, a, 0.08) for a in range(a0, a1 + 1, 9)]
        bones.tube(pts, 0.045, segments=5)
    for sd in (-1, 1):  # the skull's eye sockets share the mane's near-black
        tm.ball(0.07, sk_c + V(sd * 0.11, 0.26, 0.06), segments=8, rings=5)
    st_.tube([surf(torso_st, 4.45, a, 0.03) for a in range(20, 165, 12)], 0.025, segments=5)  # necklace cord

    # Tail: short and bushy with a dark tip.
    tail = m.part("Tail", fur_dk, bone="Tail")
    tp = [V(0, -0.5, 2.88), V(0, -0.85, 2.68), V(0, -1.08, 2.3), V(0, -1.15, 1.95)]
    tail.tube(tp, [0.13, 0.19, 0.17, 0.1], segments=10)
    ttip = m.part("TailTip", mane, bone="Tail")
    ttip.tube([tp[2], tp[3], V(0, -1.17, 1.7)], [0.17, 0.12, 0.02], segments=10)

    # Hips: hide loincloth with ragged flaps, belt with bone trophies.
    hips_st = [st(3.05, -0.06, 0.62, 0.46, 0.48), st(2.75, -0.1, 0.64, 0.46, 0.5), st(2.3, -0.1, 0.68, 0.5, 0.54)]
    loin = m.part("Loincloth", (138, 98, 62), "Leather", bone="Hips")
    skirt(loin, hips_st, n=20, thick=0.04, jag=0.1)
    loin.ball((0.52, 0.4, 0.32), (0, -0.1, 2.7), segments=12, rings=6)
    belt = m.part("Belt", "DarkLeather", "Leather", bone="Hips")
    band(belt, ring_of(st(3.03, -0.06, 0.65, 0.5, 0.51), 18), 0.15, 0.06)
    hb = m.part("HipBones", "Bone", bone="Hips")
    for k, a in enumerate((60, 75, 105, 120, 200)):
        q = surf([st(2.98, -0.06, 0.66, 0.5, 0.52)], 2.98, a, 0.04)
        hb.horn(q, nz(V(0, 0.15, -1)), 0.26 + 0.05 * (k % 2), 0.05, curve=V(0, 0.05, 0), segments=5, steps=3)
    hb.ball((0.12, 0.14, 0.12), surf([st(2.9, -0.06, 0.66, 0.5, 0.52)], 2.9, 20, 0.12), segments=10, rings=6)

    # Arms: long and lanky with clawed hands. Flail in the right hand.
    for side, nm in SIDES:
        sh = V(side * 0.86, 0.48, 4.3)
        el = V(side * 1.05, 0.52, 3.25)
        wr = V(-1.1, 0.75, 2.3) if side < 0 else el + nz(V(0.02, 0.42, -0.9)) * 0.92
        up, fo = arm(m, side, sh, el, wr, (0.23, 0.18), (0.2, 0.14), fur, bulge=(0.04, 0.04))
        d = nz(wr - el)
        cl = m.part(f"{nm}Claws", claw, bone=f"{nm}Forearm")
        wr2 = m.part(f"{nm}Wraps", "Leather", "Leather", bone=f"{nm}Forearm")
        for k in range(2):
            wrap(wr2, el + d * (0.5 + 0.2 * k), d, 0.17 - 0.012 * k, 0.1, thick=0.035, tilt=12 * (-1) ** k, n=10)
        if side < 0:
            tips = hand_open(fo, wr, d, (1, -0.2, 0), side, s=1.65, curl=(20, 35, 35))
            claws_on(cl, tips, 0.12, 0.035)
        else:
            c, t, tips = hand_grip(fo, wr, d, (0, 1, 0.5), side, s=1.65, shaft_r=0.07)
            claws_on(cl, tips[:-1], 0.08, 0.03)
            flail(m, c, t)

    # Legs: digitigrade hyena legs with paws.
    for side, nm in SIDES:
        hp = V(side * 0.42, -0.1, 2.68)
        kn = V(side * 0.5, 0.32, 1.72)
        hk = V(side * 0.5, -0.32, 0.72)
        an = V(side * 0.5, -0.08, 0.2)
        th, sh = leg(m, side, hp, kn, an, (0.36, 0.24), (0.21, 0.13), fur, hock=hk, r_hock=0.15, bulge=(0.06, 0.04),
                     n=10)
        lsp = m.part(f"{nm}LegSpots", spot, bone=f"{nm}Leg")
        for k in range(3):
            q = lerp(hp, kn, 0.2 + 0.2 * k)
            nrm = rotv(V(side, 0, 0), Z, side * (30 * k - 20))
            lsp.ball((0.07, 0.09, 0.03), q + nrm * (0.3 - 0.03 * k), r=frame_z(nrm, (0, 0, 1)), segments=7, rings=3)
        cl = m.part(f"{nm}ToeClaws", claw, bone=f"{nm}Shin")
        foot(sh, cl, an + V(0, 0.12, 0), side, s=1.5, toes=4, splay=8, length=0.5, heel=False, claw=0.09)
    return ground(scale_model(m, 1.1))  # ~6.4 studs tall even hunched over


def flail(m, c, axis):
    handle = m.part("FlailHandle", "DarkWood", "Wood", bone="RightForearm")
    handle.cylinder(0.065, 0.075, (0, 0, -0.45), (0, 0, 0.95), segments=10)
    iron = m.part("FlailIron", "DarkSteel", "Metal", bone="RightForearm", sharp=40)
    iron.cylinder(0.1, 0.09, (0, 0, 0.9), (0, 0, 1.12), segments=10)
    iron.ball(0.1, (0, 0, -0.5), segments=8, rings=5)
    iron.torus(0.06, 0.02, (0, 0, 1.18), r=G.rot(90, 0, 0), segments=10, sides=4)
    grip = m.part("FlailGrip", "Leather", "Leather", bone="RightForearm")
    for i in range(4):
        grip.torus(0.078, 0.022, (0, 0, -0.32 + i * 0.12), r=G.rot(12 if i % 2 else -12, 0, 0), segments=8,
                   sides=4)
    Wm = weapon_to_hand([handle, iron, grip], c, axis, (0, -0.3, -1))
    top = Wm @ V(0, 0, 1.22)
    ball_c = V(top.x + 0.06, top.y + 0.35, 1.2)
    pts = [top, lerp(top, ball_c, 0.35) + V(0, 0.08, 0.0), lerp(top, ball_c, 0.7) + V(0, 0.08, 0), ball_c + V(0, 0, 0.4)]
    chain(iron, pts, link=0.15, r=0.06, wire=0.022, segs=6)
    iron.ball(0.36, ball_c, segments=12, rings=8)
    spikes = m.part("FlailSpikes", "Steel", "Metal", bone="RightForearm")
    phi = (1 + 5 ** 0.5) / 2
    dirs = [V(0, 1, phi), V(0, -1, phi), V(0, 1, -phi), V(0, -1, -phi), V(1, phi, 0), V(-1, phi, 0), V(1, -phi, 0),
            V(-1, -phi, 0), V(phi, 0, 1), V(-phi, 0, 1), V(phi, 0, -1), V(-phi, 0, -1)]
    for dd in dirs:
        dd = nz(dd)
        if dd.z > 0.8:
            continue
        spikes.horn(ball_c + dd * 0.32, dd, 0.32, 0.09, segments=6, steps=2)


# --------------------------------------------------------------------------------------------------------------------
# 7. Imp: level 12 ranged caster. Red, pot-bellied, bat wings, spade tail, a grin and a fireball.


def imp():
    m = G.Model("Imp", "Enemy", rig="Biped", hip=0.95)
    QUALITY["q"] = 1.0
    skin = (204, 52, 44)
    belly_c = (236, 118, 86)
    dark = (110, 22, 30)
    horn_c = (46, 34, 38)
    m.bone("Hips", (0, 0, 0.95))
    m.bone("Torso", (0, 0.0, 1.05))
    m.bone("Head", (0, 0.06, 1.78))
    m.bone("Tail", (0, -0.18, 0.98))
    hc = V(0, 0.14, 2.2)

    def P(x, y, z):
        return hc + V(x, y, z)

    head = m.part("Head", skin, bone="Head")
    capsule(head, (0, 0.04, 1.72), (0, 0.1, 1.95), 0.1, 0.1, n=10, body_rings=2)
    head.ball((0.42, 0.38, 0.38), P(0, -0.02, 0.06), segments=16, rings=10)
    head.ball((0.3, 0.24, 0.2), P(0, 0.14, -0.14), segments=12, rings=7)
    head.ball((0.09, 0.08, 0.1), P(0, 0.26, -0.33), segments=8, rings=5)  # pointy chin
    for sd in (-1, 1):
        head.ball((0.13, 0.11, 0.1), P(sd * 0.21, 0.26, -0.06), segments=10, rings=6)  # cheeks pushed up by grin
    head.tube([P(0, 0.34, 0.06), P(0, 0.42, -0.02), P(0, 0.45, -0.04)], [0.05, 0.06, 0.03], segments=8)  # nose
    eyes = m.part("Eyes", (255, 220, 60), "Neon", bone="Head")
    pupils = m.part("Pupils", "Black", bone="Head")
    # Mischievous: left brow raised, right brow low.
    eye(eyes, pupils, head, P(-0.16, 0.3, 0.1), 0.1, -1, angry=-12, slit=True, lid_drop=0.25, lower=True)
    eye(eyes, pupils, head, P(0.16, 0.3, 0.08), 0.1, 1, angry=24, slit=True, lid_drop=0.45, lower=True)
    brows = m.part("Brows", dark, bone="Head")
    brows.horn(P(-0.26, 0.32, 0.26), nz(V(1, 0.2, -0.3)), 0.2, 0.035, segments=5, steps=3)
    brows.horn(P(0.27, 0.32, 0.22), nz(V(-1, 0.2, -0.45)), 0.2, 0.035, segments=5, steps=3)
    # Grin: a wide curved mouth with a row of teeth.
    mouth = m.part("Mouth", (60, 10, 20), bone="Head")
    gpts = [P(math.cos(math.radians(a)) * 0.22, 0.26 + math.sin(math.radians(a)) * 0.1,
              -0.18 + 0.004 * abs(a - 90) * (1.2 if a < 90 else 0.9)) for a in range(20, 161, 20)]
    mouth.tube(gpts, [0.02, 0.04, 0.052, 0.058, 0.058, 0.052, 0.04, 0.02], segments=8)
    # A band of upper teeth along the top of the grin, plus two little fangs.
    teeth = m.part("Teeth", "Teeth", bone="Head")
    tpts = [q + V(0, 0.028, 0.026) for q in gpts[1:-1]]
    teeth.tube(tpts, [0.012, 0.022, 0.026, 0.026, 0.022, 0.012], segments=6)
    for i in (2, 5):
        teeth.horn(tpts[i - 1] + V(0, 0.01, -0.01), (0, 0.25, -1), 0.07, 0.02, segments=5, steps=2)
    for sd in (-1, 1):
        ear(head, P(sd * 0.36, -0.02, 0.1), sd, 0.42, 0.13, up=0.6, back=0.3, cup=0.2, inner=brows, segs=8)
    horns = m.part("Horns", horn_c, bone="Head")
    for sd in (-1, 1):
        horns.horn(P(sd * 0.14, 0.1, 0.36), nz(V(sd * 0.25, -0.2, 1)), 0.32, 0.065, curve=V(sd * 0.05, -0.12, 0),
                   segments=7, steps=5)
    gold = m.part("Earring", "Gold", "Metal", bone="Head")
    gold.torus(0.045, 0.012, P(0.38, 0.0, 0.02), r=G.rot(90, 0, 20), segments=10, sides=4)

    torso_st = [
        st(0.9, 0.0, 0.24, 0.24, 0.2),
        st(1.08, 0.06, 0.31, 0.36, 0.22),
        st(1.28, 0.08, 0.33, 0.36, 0.23),
        st(1.48, 0.06, 0.29, 0.25, 0.24),
        st(1.66, 0.05, 0.27, 0.19, 0.23, pw=2.2),
        st(1.78, 0.07, 0.14, 0.12, 0.13),
    ]
    torso = m.part("TorsoSkin", skin, bone="Torso", subdiv=1)
    body(torso, torso_st, n=12)
    bel = m.part("Belly", belly_c, bone="Torso")
    bel.ball((0.23, 0.09, 0.24), surf(torso_st, 1.2, 90, -0.055), r=G.rot(8, 0, 0), segments=12, rings=8)
    bel.ball(0.02, surf(torso_st, 1.17, 90, 0.04), segments=6, rings=4)
    # Wings.
    for side, nm in SIDES:
        root = V(side * 0.14, -0.2, 1.6)
        m.bone(f"{nm}Wing", root)
        bone_p = m.part(f"{nm}WingBones", skin, bone=f"{nm}Wing")
        memb = m.part(f"{nm}WingSkin", dark, bone=f"{nm}Wing", sharp=50)
        tips = m.part(f"{nm}WingClaws", horn_c, bone=f"{nm}Wing")
        S_ = V(side * 0.36, -0.42, 1.84)
        Wr = V(side * 0.88, -0.6, 2.42)
        F = [V(side * 1.42, -0.72, 2.02), V(side * 1.3, -0.72, 1.48), V(side * 0.88, -0.62, 1.12)]
        B = V(side * 0.22, -0.28, 1.22)

        def mid(a, b, k=0.28):
            return lerp(a, b, 0.5) + (Wr - lerp(a, b, 0.5)) * k

        ends = [F[0], mid(F[0], F[1]), F[1], mid(F[1], F[2]), F[2], mid(F[2], B, 0.2), B]
        tri_fan_slab(memb, Wr, ends, 0.025, sag=(0, 0.05, 0))
        slab(memb, [[root + V(0, -0.02, 0.02), S_], [B, Wr]], 0.025)
        bone_p.tube([root, S_, Wr], [0.07, 0.06, 0.045], segments=8)
        for f in F:
            bone_p.tube([Wr, lerp(Wr, f, 0.5) + V(0, 0.03, 0.04), f], [0.04, 0.03, 0.012], segments=6)
        tips.horn(Wr, nz(V(side * 0.2, 0.2, 1)), 0.14, 0.035, curve=V(0, 0.05, 0), segments=5, steps=3)
        for f in F:
            tips.horn(f, nz(f - Wr), 0.07, 0.018, segments=4, steps=2)

    # Tail: thin S-curve with a spade tip.
    tail = m.part("Tail", skin, bone="Tail")
    tp = [V(0, -0.18, 0.97), V(0, -0.45, 0.78), V(0.08, -0.78, 0.72), V(0.2, -1.0, 0.92), V(0.26, -1.08, 1.22)]
    tail.tube(tp, [0.06, 0.05, 0.04, 0.032, 0.025], segments=8)
    spade = m.part("TailSpade", dark, bone="Tail", sharp=50)
    sd_ = nz(tp[-1] - tp[-2])
    vs = spade.plate([(0, 0.32), (0.16, 0.06), (0.1, -0.02), (-0.1, -0.02), (-0.16, 0.06)], 0.04,
                     bevel=0.01)
    spade.transform(vs, frame_z(sd_, (1, 0, 0)) @ G.rot(90, 0, 0))
    spade.move(vs, tp[-1] - sd_ * 0.02)

    # Loincloth.
    lo = m.part("Loincloth", (62, 30, 54), "Fabric", bone="Hips")
    skirt(lo, [st(1.02, 0.03, 0.27, 0.3, 0.22), st(0.9, 0.0, 0.28, 0.28, 0.22), st(0.7, 0.0, 0.3, 0.3, 0.24)],
          n=14, thick=0.025, jag=0.05)
    lo.ball((0.22, 0.2, 0.14), (0, 0.0, 0.88), segments=10, rings=6)
    gbelt = m.part("BeltGold", "Gold", "Metal", bone="Hips")
    gbelt.torus(0.3, 0.025, (0, 0.03, 1.02), segments=16, sides=4)
    gbelt.gem(0.05, (0, 0.33, 1.02), r=G.rot(-90, 0, 0), facets=6, height=0.8)

    # Arms: skinny. Right hand holds a fireball palm-up; left dangles.
    for side, nm in SIDES:
        sh = V(side * 0.3, 0.04, 1.62)
        el = V(side * 0.4, 0.0, 1.3)
        wr = V(-0.44, 0.08, 0.98) if side < 0 else V(0.42, 0.34, 1.32)
        up, fo = arm(m, side, sh, el, wr, (0.07, 0.06), (0.06, 0.05), skin, bulge=(0.01, 0.01), n=8)
        d = nz(wr - el)
        cl = m.part(f"{nm}Claws", horn_c, bone=f"{nm}Forearm")
        if side < 0:
            tips = hand_open(fo, wr, d, (1, -0.2, 0), side, s=0.8, nf=3, curl=(18, 30, 30))
            claws_on(cl, tips, 0.06, 0.018)
        else:
            tips = hand_open(fo, wr, d, (0, 0, 1), side, s=0.8, nf=3, curl=(30, 40, 35), spread=0.5)
            claws_on(cl, tips, 0.06, 0.018, down=-0.3)
            fc = wr + d * 0.14 + Z * 0.27
            core = m.part("FireCore", (255, 238, 160), "Neon", bone="RightForearm",
                          glow={"range": 12, "brightness": 2})
            core.ball(0.17, fc, segments=14, rings=9)
            for k, o in enumerate((V(0.1, 0.06, 0.48), V(-0.12, -0.04, 0.56), V(0.02, -0.1, 0.66))):
                core.ball(0.035 - 0.006 * k, fc + o, segments=6, rings=4)  # sparks
            # Flame tongues curl up round the bright core (opaque, so they read in any light).
            flame = m.part("Fireball", (255, 118, 32), "Neon", bone="RightForearm")
            flame.ball((0.17, 0.17, 0.09), fc - V(0, 0, 0.11), segments=12, rings=6)
            rng = random.Random(9)
            for k in range(5):
                a = math.radians(k * 72 + 20)
                o = V(math.cos(a), math.sin(a), 0) * 0.16
                # Each tongue licks up the side of the core and curls in over the top, leaving the core visible.
                flame.horn(fc + o - V(0, 0, 0.06), nz(o * 0.4 + V(0, 0, 1)), 0.36 + rng.uniform(0, 0.1), 0.1,
                           curve=-o * 0.55 + V(-math.sin(a), math.cos(a), 0) * 0.1, segments=7, steps=5)
            flame.horn(fc + V(0, 0, 0.12), (0, 0, 1), 0.36, 0.09, curve=V(0.07, -0.05, 0), segments=7, steps=4)

    # Legs: little digitigrade legs with clawed feet.
    for side, nm in SIDES:
        hp = V(side * 0.16, 0.0, 0.92)
        kn = V(side * 0.22, 0.17, 0.58)
        hk = V(side * 0.22, -0.1, 0.24)
        an = V(side * 0.22, 0.0, 0.08)
        th, sh = leg(m, side, hp, kn, an, (0.1, 0.075), (0.065, 0.045), skin, hock=hk, r_hock=0.045, n=8)
        cl = m.part(f"{nm}ToeClaws", horn_c, bone=f"{nm}Shin")
        foot(sh, cl, an + V(0, 0.05, 0), side, s=0.65, toes=3, splay=10, length=0.55, heel=False, claw=0.1)
    return ground(m)


# --------------------------------------------------------------------------------------------------------------------
# 8. Zombie: level 5. Rotting, tattered, ribs showing, one arm reaching, slack jaw. RisenDead is a recolour.


def zombie():
    m = G.Model("Zombie", "Enemy", rig="Biped", hip=2.72)
    QUALITY["q"] = 0.85
    skin = (128, 150, 112)
    rot = (92, 108, 74)
    shirt = (176, 168, 146)
    pants = (86, 68, 54)
    flesh = (96, 32, 38)
    m.bone("Hips", (0, 0, 2.72))
    m.bone("Torso", (0, 0.02, 3.1))
    m.bone("Head", (0, 0.38, 4.5))
    hc = V(0, 0.56, 4.9)

    def P(x, y, z):
        return hc + V(x, y, z)

    # Head: sunken human skull shape, heavy brow, nose stub, glowing pinprick eyes, hanging jaw.
    head = m.part("Head", skin, bone="Head")
    capsule(head, (0, 0.38, 4.42), (0, 0.52, 4.76), 0.16, 0.15, body_rings=2)
    head.ball((0.37, 0.41, 0.42), P(0, -0.06, 0.12), r=G.rot(0, 6, 0), segments=16, rings=10)
    head.ball((0.28, 0.08, 0.06), P(0, 0.3, 0.16), segments=10, rings=5)  # brow ridge
    head.ball((0.26, 0.2, 0.15), P(0, 0.15, -0.14), segments=12, rings=7)  # upper jaw
    for sd in (-1, 1):
        head.ball((0.09, 0.07, 0.06), P(sd * 0.24, 0.23, -0.03), segments=8, rings=5)  # cheekbones
        head.ball((0.05, 0.09, 0.11), P(sd * 0.36, -0.04, 0.02), r=G.rot(0, 0, sd * 15), segments=8, rings=5)  # ears
    head.tube([P(0, 0.31, 0.1), P(0, 0.39, 0.0), P(0, 0.38, -0.05)], [0.045, 0.055, 0.035], segments=8)  # nose
    sock = m.part("Sockets", (30, 26, 28), bone="Head")
    eyes = m.part("Eyes", (110, 220, 90), "Neon", bone="Head")
    for sd in (-1, 1):
        c = P(sd * 0.14, 0.27, 0.06)
        sock.ball((0.095, 0.06, 0.075), c, segments=8, rings=5)
        eyes.ball(0.042, c + V(0, 0.035, -0.005), segments=8, rings=6)
    mouth = m.part("Mouth", (44, 18, 24), bone="Head")
    mouth.ball((0.2, 0.15, 0.14), P(0, 0.16, -0.32), segments=12, rings=7)
    teeth = m.part("Teeth", (214, 204, 170), bone="Head")
    rng = random.Random(4)
    for i in range(8):
        if i in (2, 6):
            continue  # missing teeth
        a = math.radians(lerp(50, 130, i / 7))
        q = P(math.cos(a) * 0.2, 0.15 + math.sin(a) * 0.185, -0.27)
        teeth.box((0.05, 0.03, 0.08 + rng.uniform(-0.015, 0.02)), q, r=G.rot(rng.uniform(-8, 8), 0,
                  math.degrees(a) - 90))
    jp = P(0, -0.02, -0.12)
    m.bone("Jaw", jp)
    jaw = m.part("Jaw", skin, bone="Jaw")
    jt = m.part("JawTeeth", (214, 204, 170), bone="Jaw")
    jaw.ball((0.25, 0.21, 0.085), P(0, 0.13, -0.42), segments=12, rings=7)
    jaw.ball((0.1, 0.07, 0.07), P(0, 0.31, -0.45), segments=8, rings=5)  # chin
    for sd in (-1, 1):
        capsule(jaw, P(sd * 0.21, 0.06, -0.4), P(sd * 0.24, 0.0, -0.24), 0.075, 0.07, n=8, body_rings=2)
    for i in range(7):
        if i == 4:
            continue
        a = math.radians(lerp(55, 125, i / 6))
        q = P(math.cos(a) * 0.18, 0.13 + math.sin(a) * 0.17, -0.34)
        jt.box((0.045, 0.03, 0.065 + rng.uniform(-0.01, 0.015)), q, r=G.rot(rng.uniform(-10, 10), 0,
               math.degrees(a) - 90))
    Mj = Matrix.Translation(jp) @ G.rot(-18, 0, 0) @ Matrix.Translation(-jp)
    for prt in (jaw, jt):
        prt.transform(list(prt.bm.verts), Mj)
    hair = m.part("Hair", (40, 38, 34), bone="Head")
    for i in range(7):
        a = math.radians(lerp(170, 370, i / 6))
        q = P(math.cos(a) * 0.3, -0.06 + math.sin(a) * 0.32, 0.36 - 0.12 * (math.sin(a) < 0))
        out = nz(V(math.cos(a), math.sin(a), 0))
        hair.horn(q, nz(out * 0.5 - Z), 0.42 + 0.12 * (i % 3), 0.035, curve=out * 0.08, segments=5, steps=4)
    rotp = m.part("Rot", rot, bone="Head")
    cc, cr = P(0, -0.06, 0.12), V(0.37, 0.41, 0.42)
    for dv, r in ((V(0.6, 0.5, 0.6), 0.11), (V(-0.8, 0.2, -0.1), 0.08), (V(0.1, -0.6, 0.8), 0.13)):
        rotp.ball((r, r * 0.8, 0.03), on_ellipsoid(cc, cr, dv, -0.012), r=frame_z(dv, (0, 0, 1)), segments=8,
                  rings=4)

    torso_st = [
        st(2.75, 0.0, 0.5, 0.36, 0.34),
        st(3.1, 0.03, 0.52, 0.36, 0.35),
        st(3.5, 0.1, 0.56, 0.37, 0.38),
        st(3.9, 0.18, 0.66, 0.36, 0.44, pw=2.3, tilt=6),
        st(4.2, 0.26, 0.72, 0.34, 0.46, pw=2.5, tilt=12),
        st(4.42, 0.34, 0.56, 0.27, 0.4, tilt=20),
        st(4.55, 0.42, 0.26, 0.2, 0.22, tilt=28),
    ]
    sht = m.part("Shirt", shirt, "Fabric", bone="Torso", subdiv=1)
    body(sht, torso_st, n=12)
    hem = m.part("ShirtHem", shirt, "Fabric", bone="Torso")
    skirt(hem, [st(3.2, 0.04, 0.56, 0.4, 0.39), st(2.9, 0.02, 0.57, 0.41, 0.4), st(2.62, 0.0, 0.58, 0.42, 0.41)],
          n=18, thick=0.035, jag=0.1, seed=8)
    neck = m.part("NeckSkin", skin, bone="Torso")  # the open collar
    neck.ball((0.2, 0.05, 0.2), surf(torso_st, 4.3, 90, -0.015), r=G.rot(-25, 0, 0), segments=10, rings=6)
    # Torn hole over the left ribs: dark flesh, four ribs across it, ragged cloth round the edge.
    wound = m.part("Wound", flesh, bone="Torso")
    wz, wa = 3.78, 128
    wn = surf_n(torso_st, wz, wa)
    wound.ball((0.27, 0.36, 0.06), surf(torso_st, wz, wa, -0.02), r=frame_z(wn, (0, 0, 1)), segments=12, rings=6)
    ribs = m.part("Ribs", "Bone", bone="Torso")
    for i in range(4):
        z = 3.56 + i * 0.14
        ribs.tube([surf(torso_st, z + 0.04 * (k - 2) ** 2 * -0.25, a, 0.03) for k, a in
                   enumerate((108, 118, 128, 138, 148))], [0.022, 0.032, 0.034, 0.03, 0.02], segments=6)
    for k in range(9):
        a = math.radians(k * 40)
        z = wz + math.sin(a) * 0.36
        ang = wa + math.cos(a) * 21
        q = surf(torso_st, z, ang, 0.0)
        inward = nz(surf(torso_st, wz, wa, 0.0) - q)
        hem.horn(q, inward, 0.09 + 0.04 * (k % 2), 0.05, segments=4, steps=2)
    sp = m.part("Stains", (140, 128, 102), "Fabric", bone="Torso")
    for (z, a, r) in ((3.35, 60, 0.13), (3.3, 250, 0.15)):
        nrm = surf_n(torso_st, z, a)
        sp.ball((r, r * 1.3, 0.025), surf(torso_st, z, a, -0.01), r=frame_z(nrm, (0, 0, 1)), segments=8, rings=4)

    # Hips: trousers seat and a rope belt.
    pants_p = m.part("Pants", pants, "Fabric", bone="Hips")
    body(pants_p, [st(3.05, 0.02, 0.5, 0.36, 0.34), st(2.75, 0.0, 0.53, 0.37, 0.36), st(2.45, 0.0, 0.5, 0.34, 0.34)],
         n=14)
    rope = m.part("RopeBelt", (150, 132, 96), "Fabric", bone="Hips")
    band(rope, ring_of(st(3.0, 0.02, 0.54, 0.4, 0.38), 16), 0.07, 0.05)
    rope.tube([V(0.25, 0.4, 3.0), V(0.3, 0.45, 2.75), V(0.28, 0.44, 2.55)], 0.03, segments=5)

    # Arms: right reaches forward, left hangs limp. Torn sleeves.
    skin_parts = ["Head", "Jaw", "NeckSkin"]
    for side, nm in SIDES:
        if side > 0:
            sh = V(0.7, 0.27, 4.22)
            el = V(0.78, 1.08, 4.08)
            wr = V(0.8, 1.85, 4.0)
        else:  # the limp side slumps lower
            sh = V(-0.7, 0.25, 4.12)
            el = V(-0.84, 0.22, 3.28)
            wr = V(-0.88, 0.42, 2.52)
        up, fo = arm(m, side, sh, el, wr, (0.17, 0.14), (0.14, 0.11), skin, bulge=(0.01, 0.02))
        skin_parts += [f"{nm}Arm", f"{nm}Forearm"]
        slv = m.part(f"{nm}Sleeve", shirt, "Fabric", bone=f"{nm}Arm")
        sd_ = nz(el - sh)
        sleeve(slv, sh - sd_ * 0.05, sh + sd_ * 0.45, 0.22, 0.2, thick=0.035, jag=0.07, n=12, seed=side + 5)
        d = nz(wr - el)
        nails = m.part(f"{nm}Nails", (60, 58, 46), bone=f"{nm}Forearm")
        if side > 0:
            tips = hand_open(fo, wr, d, (0, 0, -1), side, s=1.35, curl=(12, 30, 30), spread=0.45)
        else:
            tips = hand_open(fo, wr, d, (1, -0.2, 0), side, s=1.35, curl=(8, 18, 20))
        claws_on(nails, tips, 0.05, 0.03)

    # Legs: trousers, torn over the left shin; bare feet.
    for side, nm in SIDES:
        hp = V(side * 0.33, 0.0, 2.7)
        kn = V(side * 0.42, 0.14 + (0.06 if side < 0 else 0), 1.5)
        an = V(side * 0.42, -0.02, 0.3)
        th, sh = leg(m, side, hp, kn, an, (0.26, 0.2), (0.19, 0.13), skin, thigh_color=pants, n=10)
        th.ball(0.2, kn, segments=10, rings=6)
        skin_parts.append(f"{nm}Shin")
        sh.ball(0.13, an, segments=10, rings=6)
        nails = m.part(f"{nm}Toenails", (60, 58, 46), bone=f"{nm}Shin")
        foot(sh, nails, an, side, s=1.4, toes=4, splay=10, claw=0.04, toe_r=0.06)
        tr = m.part(f"{nm}Trouser", pants, "Fabric", bone=f"{nm}Shin")
        d = nz(an - kn)
        sleeve(tr, kn - d * 0.1, kn + d * (0.55 if side < 0 else 0.88), 0.23, 0.2, thick=0.035, jag=0.08, n=12,
               seed=side + 9)
    m.recolor("RisenDead", {
        **{p: (222, 216, 198) for p in skin_parts},
        "Eyes": (176, 84, 255), "Sockets": (30, 20, 40), "Rot": (176, 168, 150), "Wound": (70, 34, 60),
        "Shirt": (46, 40, 52), "ShirtHem": (46, 40, 52), "LeftSleeve": (46, 40, 52), "RightSleeve": (46, 40, 52),
        "Pants": (36, 32, 40), "LeftLeg": (36, 32, 40), "RightLeg": (36, 32, 40), "LeftTrouser": (36, 32, 40),
        "RightTrouser": (36, 32, 40), "RopeBelt": (70, 60, 56), "Stains": (30, 26, 34), "Hair": (200, 196, 190),
    }, meta={"Name": "Risen Dead"})
    return ground(m)


# --------------------------------------------------------------------------------------------------------------------

BUILDERS = [
    ("Goblin", goblin),
    ("GoblinArcher", goblin_archer),
    ("Hobgoblin", hobgoblin),
    ("GoblinKing", goblin_king),
    ("Kobold", kobold),
    ("Gnoll", gnoll),
    ("Imp", imp),
    ("Zombie", zombie),
]

models = [fn() for name, fn in BUILDERS if G.wanted(name)]
G.save_batch("Floor1MobsC", models, "Enemies")
