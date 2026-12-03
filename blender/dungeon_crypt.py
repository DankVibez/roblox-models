"""Sunken Crypt's kit: a drowned gothic crypt. Rooms, props and set pieces.

The room kit matches the first dungeon's (dungeon.py) sizes, origins and facing: 13-long walls that
tuck into pillars 8 to 17 studs apart, 18-stud doorways, a door leaf hinged on its left edge, a
sconce whose origin is on the wall. The pier's core is a solid 4.6 x 4.6 square with flat faces, so
wall ends, the arch and sconces all land on it; its round shafts stay at the corners.

Everything else stands on its origin with its front along +Y, except the things that hang from a
wall top (CryptChains, CryptWeeds, CryptBanner): origin at the top centre against the wall, hanging
down -Z and sticking out along +Y.

The shape helpers at the top (put, slab, sweep, hoop, lathe, skull, barnacles, strands, flames...)
are shared with enemies_crypt.py. Two pieces never share a face's plane: overlaps are buried or set
0.02 or more apart (blender/clipcheck.py checks it).
"""

import math
from contextlib import contextmanager

import bmesh
from mathutils import Matrix, Vector

from lowpoly import Piece, euler, rng_for

TAU = math.tau

STONE = (96, 112, 120)
STONE_DARK = (66, 80, 90)
MARBLE = (176, 186, 182)
CARVED = (138, 152, 154)
MORTAR = (44, 54, 62)
VERDIGRIS = (84, 150, 132)
VERDIGRIS_DARK = (54, 104, 96)
RUST = (132, 82, 60)
IRON = (74, 70, 70)
BARNACLE = (206, 200, 182)
CORAL_PINK = (232, 120, 120)
CORAL_ORANGE = (240, 150, 84)
KELP = (58, 110, 78)
KELP_LIGHT = (96, 148, 92)
BONE = (226, 216, 190)
GHOST = (110, 255, 220)
GHOST_PALE = (214, 255, 244)
DEEP = (80, 170, 255)
GOLD = (226, 180, 72)
WOOD = (92, 78, 68)
WOOD_DARK = (64, 56, 52)

WALL_H = 18.0


# =============================================================================== shape helpers


@contextmanager
def put(m, *pieces):
    """Everything added to these pieces inside the block is moved by the matrix `m`."""
    before = [set(p.bm.verts) for p in pieces]
    yield
    for p, old in zip(pieces, before):
        new = [v for v in p.bm.verts if v not in old]
        bmesh.ops.transform(p.bm, matrix=m, verts=new)


def T(x=0.0, y=0.0, z=0.0, rot=(0, 0, 0), s=1.0):
    """Scale, then turn (degrees, as in Piece.box), then move."""
    sc = Matrix.Diagonal((*s, 1.0)) if isinstance(s, (tuple, list)) else Matrix.Scale(s, 4)
    return Matrix.Translation((x, y, z)) @ euler(rot) @ sc


def both_faces(fn, *pieces):
    """Runs fn() twice: as drawn (the +Y face), and turned round for the -Y face."""
    for turn in (0, 180):
        with put(T(rot=(0, 0, turn)), *pieces):
            fn()


def aim(at, normal, spin=0.0):
    """A matrix standing local +Z along `normal` at `at`, turned `spin` radians about it."""
    n = Vector(normal).normalized()
    q = Vector((0, 0, 1)).rotation_difference(n)
    return Matrix.Translation(at) @ q.to_matrix().to_4x4() @ Matrix.Rotation(spin, 4, "Z")


def inset(pts, d):
    """A closed 2D outline moved inwards by d (mitred)."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sign = 1 if area > 0 else -1
    out = []
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        d1 = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        d2 = Vector((c[0] - b[0], c[1] - b[1])).normalized()
        n1, n2 = Vector((-d1.y, d1.x)) * sign, Vector((-d2.y, d2.x)) * sign
        m = (n1 + n2) / max(0.35, 1 + n1.dot(n2))
        out.append((b[0] + m.x * d, b[1] + m.y * d))
    return out


def slab(piece, pts, y0, y1, c=0.0, c0=None):
    """An outline drawn in X/Z, from y0 to y1, its edges chamfered by c (c0 at the y0 end)."""
    c0 = c if c0 is None else c0
    small = inset(pts, c) if c else pts
    rings = []
    if c0:
        rings.append([(x, y0, z) for x, z in (small if c0 == c else inset(pts, c0))])
    rings.append([(x, y0 + c0, z) for x, z in pts])
    rings.append([(x, y1 - c, z) for x, z in pts])
    if c:
        rings.append([(x, y1, z) for x, z in small])
    return piece.loft(rings)


def plate(piece, pts, z0, z1, c=0.0):
    """An outline drawn in X/Y lying flat from z0 to z1, its top edge chamfered by c."""
    rings = [[(x, y, z0) for x, y in pts], [(x, y, z1 - c) for x, y in pts]]
    if c:
        rings.append([(x, y, z1) for x, y in inset(pts, c)])
    return piece.loft(rings)


def rect(x0, x1, z0, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def ngon(r, n, cx=0.0, cz=0.0, spin=0.0, sx=1.0, sz=1.0):
    return [(cx + r * sx * math.cos(k / n * TAU + spin), cz + r * sz * math.sin(k / n * TAU + spin)) for k in range(n)]


def cbox(piece, size, at=(0, 0, 0), rot=(0, 0, 0), c=0.08, jit=0.0, rng=None, taper=1.0):
    """A box with its top and bottom edges chamfered (cheap: 28 triangles)."""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    m = Matrix.Translation(at) @ euler(rot)

    def r(d, z, k=1.0):
        return [tuple(m @ Vector(p)) for p in ((-hx * k + d, -hy * k + d, z), (hx * k - d, -hy * k + d, z), (hx * k - d, hy * k - d, z), (-hx * k + d, hy * k - d, z))]

    v = piece.loft([r(c, -hz), r(0, -hz + c), r(0, hz - c, taper), r(c, hz, taper)])
    if jit:
        piece.jitter(v, jit, rng)
    return v


def hoop(piece, rings):
    """Rings joined one to the next and the last back to the first (a closed band, no caps)."""
    vr = [[piece.bm.verts.new(Vector(p)) for p in r] for r in rings]
    n = len(rings[0])
    for a, b in zip(vr, vr[1:] + vr[:1]):
        for i in range(n):
            j = (i + 1) % n
            piece.bm.faces.new((a[i], a[j], b[j], b[i]))
    return [v for r in vr for v in r]


def sweep(piece, path, profile, closed=False):
    """A profile [(u, y)] swept along a path drawn in X/Z; u is to the left of travel."""
    n, rings = len(path), []
    for i, (x, z) in enumerate(path):
        ns = []
        pairs = []
        if i > 0 or closed:
            pairs.append((path[i - 1], path[i]))
        if i < n - 1 or closed:
            pairs.append((path[i], path[(i + 1) % n]))
        for a, b in pairs:
            d = Vector((b[0] - a[0], b[1] - a[1])).normalized()
            ns.append(Vector((-d.y, d.x)))
        m = ns[0] if len(ns) == 1 else (ns[0] + ns[1]) / max(0.4, 1 + ns[0].dot(ns[1]))
        rings.append([(x + m.x * u, y, z + m.y * u) for u, y in profile])
    return hoop(piece, rings) if closed else piece.loft(rings)


def bar(u0, u1, y0, y1, c=0.0):
    """A bar's cross-section for sweep(): from u0 to u1, y0 (back) to y1 (front, narrower by c)."""
    return [(u0, y0), (u1, y0), (u1 - c, y1), (u0 + c, y1)]


def lathe(piece, profile, at=(0, 0, 0), seg=8, rot=(0, 0, 0), tip=None, twist=0.0, squash=(1, 1), spin=0.0):
    """A turned shape: profile [(radius, z)] spun round local Z. `tip` closes the top to a point."""
    m = Matrix.Translation(at) @ euler(rot)
    rings = []
    for i, (r, z) in enumerate(profile):
        rings.append([tuple(m @ Vector((math.cos(k / seg * TAU + twist * i + spin) * r * squash[0], math.sin(k / seg * TAU + twist * i + spin) * r * squash[1], z))) for k in range(seg)])
    return piece.loft(rings, tip=tuple(m @ Vector((0, 0, tip))) if tip is not None else None)


def torus(piece, r, thick, at=(0, 0, 0), rot=(0, 0, 0), seg=10, sides=4, squash=(1, 1), arc=None):
    """A ring lying flat round local Z (arc=(from, to) radians for part of one)."""
    m = Matrix.Translation(at) @ euler(rot)
    rings = []
    count = seg if arc is None else seg + 1
    for k in range(count):
        a = k / seg * TAU if arc is None else arc[0] + (arc[1] - arc[0]) * k / seg
        ring = []
        for j in range(sides):
            b = (j + 0.5) / sides * TAU
            rr = r + math.cos(b) * thick
            ring.append(tuple(m @ Vector((math.cos(a) * rr * squash[0], math.sin(a) * rr * squash[1], math.sin(b) * thick))))
        rings.append(ring)
    return hoop(piece, rings) if arc is None else piece.loft(rings)


def lancet(w, z0, r, n=4):
    """A pointed arch from (-w, z0) over its apex to (w, z0); r is the arcs' radius (2w: equilateral)."""
    c = r - w
    end = math.acos(-c / r) if r > w else math.pi / 2
    left = [(c + r * math.cos(math.pi + (end - math.pi) * i / n), z0 + r * math.sin(math.pi + (end - math.pi) * i / n)) for i in range(n + 1)]
    left[-1] = (0.0, left[-1][1])
    return left + [(-x, z) for x, z in reversed(left[:-1])]


def lancet_half(w, z0, r, z):
    """Half the arch's width at height z (w below the springing, 0 above the apex)."""
    if z <= z0:
        return w
    k = r * r - (z - z0) ** 2
    return max(0.0, math.sqrt(max(0.0, k)) - (r - w))


# one curl of a rolling wave, 1 wide and about 1 tall, breaking to the right
WAVE = [(0.0, 0.0), (0.16, 0.42), (0.42, 0.8), (0.74, 0.96), (1.0, 0.78), (0.98, 0.5), (0.84, 0.42), (0.82, 0.62), (0.66, 0.66), (0.54, 0.44), (0.6, 0.14), (1.02, 0.0)]
WAVE_SMALL = [(0.0, 0.0), (0.2, 0.55), (0.6, 0.94), (0.98, 0.74), (0.94, 0.46), (0.78, 0.58), (0.58, 0.4), (0.66, 0.0)]


def waves(piece, x0, x1, z, h, y0, y1, n, shape=None, flip=False):
    """A running band of wave curls on a +Y face."""
    shape = shape or WAVE
    w = (x1 - x0) / n
    for i in range(n):
        slab(piece, [((x1 - (i + px * 0.97) * w) if flip else (x0 + (i + px * 0.97) * w), z + pz * h) for px, pz in shape], y0, y1)


def barnacle(piece, at, normal, r, rng, seg=5):
    """One barnacle: a little volcano with a dished top."""
    m = aim(at, normal, rng.uniform(0, TAU))
    h = r * rng.uniform(0.75, 1.15)
    rings = [[tuple(m @ Vector((math.cos(k / seg * TAU) * rr, math.sin(k / seg * TAU) * rr, z))) for k in range(seg)] for rr, z in ((r, -0.3 * r), (r * 0.58, h))]
    return piece.loft(rings, tip=tuple(m @ Vector((0, 0, h * 0.4))))


def barnacles(piece, spots, rng, size=0.3, count=4, spread=0.6, seg=5):
    """Clusters of barnacles. spots: (point, normal) with the surface flat around it."""
    for at, normal in spots:
        n = Vector(normal).normalized()
        u = n.orthogonal().normalized()
        v = n.cross(u)
        placed = []
        for k in range(count):
            for _ in range(12):
                a, d = rng.uniform(0, TAU), (0 if k == 0 else spread * rng.uniform(0.45, 1.0))
                r = size * (1.0 if k == 0 else rng.uniform(0.45, 0.8))
                if all(math.hypot(d * math.cos(a) - px, d * math.sin(a) - py) > (r + pr) * 0.85 for px, py, pr in placed):
                    break
            placed.append((d * math.cos(a), d * math.sin(a), r))
            p = Vector(at) + u * d * math.cos(a) + v * d * math.sin(a)
            barnacle(piece, p, n + u * rng.uniform(-0.2, 0.2) + v * rng.uniform(-0.2, 0.2), r, rng, seg)


def ribbon(piece, pts, widths, side, t=0.08, tip=True):
    """A flat strand along pts: `side` is its width direction, t its thickness (kelp, cloth, flame)."""
    side = Vector(side).normalized()
    rings = []
    n = len(pts)
    vec = [Vector(p) for p in pts]
    for i in range(n - (1 if tip else 0)):
        d = (vec[min(i + 1, n - 1)] - vec[max(i - 1, 0)]).normalized()
        s = (side - d * side.dot(d)).normalized()
        nrm = d.cross(s).normalized()
        w = widths[i]
        rings.append([tuple(vec[i] + s * w), tuple(vec[i] + nrm * t), tuple(vec[i] - s * w), tuple(vec[i] - nrm * t)])
    return piece.loft(rings, tip=tuple(vec[-1]) if tip else None)


def strand(piece, base, length, rng, width=0.3, lean=(0, 0), curl=0.35, up=1, steps=5, side=None, t=0.09):
    """A wavy strand of kelp growing up (up=1) or hanging down (up=-1) from base."""
    ph, ang = rng.uniform(0, TAU), rng.uniform(0, TAU) if side is None else side
    s = (math.cos(ang), math.sin(ang), 0)
    pts, ws = [], []
    for i in range(steps + 1):
        k = i / steps
        sway = (math.sin(ph + k * 5.2) - math.sin(ph)) * curl
        pts.append((base[0] + lean[0] * k * k + math.cos(ang) * sway - math.sin(ang) * sway * 0.5, base[1] + lean[1] * k * k + math.sin(ang) * sway + math.cos(ang) * sway * 0.5, base[2] + up * length * k))
        ws.append(width * (0.6 + 0.5 * math.sin(k * math.pi * 0.9 + 0.4)) * (1.2 if i % 2 else 0.85) * (1 - 0.5 * k))
    return ribbon(piece, pts, ws, s, t)


def drape(piece, x, y, z, length, rng, width=0.3, out=0.16, steps=4, face=1, t=0.07):
    """A strand of weed hanging flat against a face at y (face = +1 or -1 the way it looks)."""
    ph = rng.uniform(0, TAU)
    pts, ws = [], []
    for i in range(steps + 1):
        k = i / steps
        pts.append((x + (math.sin(ph + k * 4.5) - math.sin(ph)) * 0.16, y + face * (0.04 + out * math.sin(math.pi * min(1.0, k * 1.2)) * 0.8), z - length * k))
        ws.append(width * (1.15 if i % 2 else 0.85) * (1 - 0.5 * k))
    return ribbon(piece, pts, ws, (1, 0, 0), t)


def overhang(piece, x, path, rng, width=0.4, face=1, t=0.07):
    """A strand of weed draped over ledges: path is [(y, z)] going down, face = +1 or -1."""
    ph = rng.uniform(0, TAU)
    n = len(path)
    pts = [(x + (math.sin(ph + i * 1.3) - math.sin(ph)) * 0.14, face * y, z) for i, (y, z) in enumerate(path)]
    return ribbon(piece, pts, [width * (1.15 if i % 2 else 0.8) * (1 - 0.5 * i / n) for i in range(n)], (1, 0, 0), t)


def coral_tree(piece, base, height, rng, r=0.22, arms=3, levels=2, spread=0.75, sides=5, dirn=(0, 0, 1)):
    """Branching coral: stubby tubes that fork, each ending in a rounded knob."""

    def grow(p, d, length, rad, lvl):
        mid = p + d * length * 0.5 + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)) * length * 0.1
        end = p + d * length
        if lvl == 0:
            piece.tube([p - d * rad * 0.6, mid, end, end + d * rad * 0.7], [rad, rad * 0.85, rad * 0.95, rad * 0.5], sides=sides)
            return
        piece.tube([p - d * rad * 0.6, mid, end], [rad, rad * 0.86, rad * 0.8], sides=sides)
        a0 = rng.uniform(0, TAU)
        u = d.orthogonal().normalized()
        v = d.cross(u)
        for i in range(arms):
            a = a0 + i / arms * TAU + rng.uniform(-0.3, 0.3)
            nd = (d + (u * math.cos(a) + v * math.sin(a)) * spread * rng.uniform(0.8, 1.2) + Vector((0, 0, 0.35))).normalized()
            grow(end - d * rad * 0.2, nd, length * rng.uniform(0.62, 0.85), rad * 0.72, lvl - 1)

    total = sum(0.74**k for k in range(levels + 1))
    grow(Vector(base), Vector(dirn).normalized(), height / total, r, levels)


def skull(bone, dark, m, detail=0, teeth=3):
    """A chunky skull, about 1 wide and 1.15 tall, looking along +Y; m places it."""
    with put(m, bone, dark):
        lathe(bone, [(0.34, -0.16), (0.47, 0.04), (0.49, 0.26), (0.36, 0.47)], at=(0, -0.04, 0), seg=8 + 2 * detail, squash=(1.0, 1.08), spin=0.3, tip=0.56)
        bone.loft([[(-0.24, -0.1, -0.5), (0.24, -0.1, -0.5), (0.22, 0.42, -0.5), (-0.22, 0.42, -0.5)], [(-0.42, -0.1, -0.06), (0.42, -0.1, -0.06), (0.36, 0.38, -0.06), (-0.36, 0.38, -0.06)]])
        bone.loft([[(-0.44, 0.1, 0.16), (0.44, 0.1, 0.16), (0.44, 0.1, 0.34), (-0.44, 0.1, 0.34)], [(-0.36, 0.5, 0.17), (0.36, 0.5, 0.17), (0.34, 0.48, 0.27), (-0.34, 0.48, 0.27)]])  # brow
        for s in (-1, 1):
            lathe(dark, [(0.15, -0.2), (0.14, 0.0)], at=(s * 0.19, 0.46, 0.02), rot=(-90, 0, -s * 14), seg=6)
        dark.loft([[(-0.07, 0.36, -0.22), (0.07, 0.36, -0.22), (0.0, 0.36, -0.08)], [(-0.07, 0.44, -0.22), (0.07, 0.44, -0.22), (0.0, 0.44, -0.08)]])
        for i in range(teeth):
            x = (i - (teeth - 1) / 2) * 0.42 / max(1, teeth - 1) if teeth > 1 else 0
            bone.box((0.13, 0.1, 0.16), at=(x, 0.4, -0.54))


# a skull's front outline in X/Z, about 1 wide
_SKULL_LINE = [(0.3, 0.52), (0.48, 0.24), (0.44, -0.08), (0.28, -0.22), (0.25, -0.52)]
SKULL_LINE = _SKULL_LINE + [(-x, z) for x, z in reversed(_SKULL_LINE)]


def relief_skull(stone, dark, m, y0=-0.1, depth=0.4, teeth=2):
    """A skull carved on a +Y face: cheap, about 1 wide; m places it (y = 0 is the face)."""
    with put(m, stone, dark):
        stone.loft([[(x, y0, z) for x, z in SKULL_LINE], [(x * 0.84, depth, z * 0.84) for x, z in SKULL_LINE]])
        stone.loft([[(-0.38, depth - 0.12, 0.12), (0.38, depth - 0.12, 0.12), (0.34, depth - 0.12, 0.34), (-0.34, depth - 0.12, 0.34)], [(-0.32, depth + 0.12, 0.13), (0.32, depth + 0.12, 0.13), (0.28, depth + 0.07, 0.24), (-0.28, depth + 0.07, 0.24)]])  # brow
        for s in (-1, 1):
            slab(dark, ngon(0.125, 5, s * 0.17, -0.01, math.pi / 2 + s * 0.3), depth - 0.15, depth + 0.035)
        slab(dark, [(-0.06, -0.22), (0.06, -0.22), (0, -0.1)], depth - 0.15, depth + 0.035)
        for i in range(teeth):
            dark.box((0.035, 0.3, 0.16), at=((i - (teeth - 1) / 2) * 0.14, depth - 0.12, -0.35))


def bone_stick(piece, a, b, r=0.1, sides=4):
    """A long bone from a to b with knobbly ends."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    piece.tube([a - d * r * 0.5, a + (b - a) * 0.5, b + d * r * 0.5], [r * 1.5, r * 0.7, r * 1.5], sides=sides)


def ghost_flame(outer, core, at, s=1.0, lean=(0.0, 0.0), licks=2, seg=6, facing=0.0):
    """A ghost flame standing on `at` (about 1.75 s tall): a twisting teardrop with licking tongues
    and a pale core inside."""
    lx, ly = lean

    def drop(piece, rs, h, dx=0.0, dy=0.0, z=0.0, kx=0.0, tw=0.18):
        rings = []
        for i, (r, k) in enumerate(zip(rs, [0.0, 0.16, 0.36, 0.58, 0.78])):
            ox = dx + (lx + kx) * k * k * h + math.sin(k * 5.0) * 0.07
            oy = dy + ly * k * k * h
            rings.append([(ox + math.cos(j / seg * TAU + i * tw) * r, oy + math.sin(j / seg * TAU + i * tw) * r, z + k * h) for j in range(seg)])
        piece.loft(rings, tip=(dx + (lx + kx) * h + math.sin(5.0) * 0.07, dy + ly * h, z + h))

    with put(T(*at, rot=(0, 0, math.degrees(facing)), s=s), *[p for p in (outer, core) if p is not None]):
        drop(outer, (0.2, 0.46, 0.44, 0.28, 0.14), 1.75)
        for i in range(licks):
            s_ = 1 if i % 2 == 0 else -1
            drop(outer, (0.1, 0.2, 0.2, 0.13, 0.07), 0.85 - 0.12 * i, dx=s_ * 0.34, dy=0.06 * s_, z=0.28 + 0.12 * i, kx=s_ * 0.22)
        if core is not None:
            drop(core, (0.1, 0.24, 0.22, 0.12, 0.06), 1.0, z=0.1, tw=0.0)


def link_chain(piece, path, size=0.42, thick=0.085, seg=6, sides=3):
    """Chain links laid along a polyline, alternate links turned a quarter."""
    pts = [Vector(p) for p in path]
    lens = [(b - a).length for a, b in zip(pts, pts[1:])]
    total = sum(lens)
    count = max(1, int(round(total / (size * 1.38))))
    step = total / count

    def along(t):
        for (a, b), ln in zip(zip(pts, pts[1:]), lens):
            if t <= ln:
                return a + (b - a).normalized() * t, (b - a).normalized()
            t -= ln
        return pts[-1], (pts[-1] - pts[-2]).normalized()

    for i in range(count):
        p, d = along((i + 0.5) * step)
        ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        v = d.cross(u).normalized()
        if i % 2:
            u, v = v, u
        rings = []
        for k in range(seg):
            a = (k + 0.5) / seg * TAU
            ca, sa = math.cos(a), math.sin(a)
            c = p + d * ca * size + u * sa * size * 0.56
            rad = (d * ca + u * sa).normalized()
            rings.append([tuple(c + rad * math.cos(b) * thick + v * math.sin(b) * thick) for b in [(j + 0.5) / sides * TAU for j in range(sides)]])
        hoop(piece, rings)


def coin(piece, at, r, rng, tilt=25, seg=8, t=0.06):
    lathe(piece, [(r, 0), (r, t)], at=at, rot=(rng.uniform(-tilt, tilt), rng.uniform(-tilt, tilt), rng.uniform(0, 360)), seg=seg)


def starfish(piece, at, r, normal=(0, 0, 1), spin=0.0, h=0.12):
    m = aim(at, normal, spin)
    outer = []
    for k in range(10):
        a = k / 10 * TAU
        rr = r if k % 2 == 0 else r * 0.42
        outer.append(tuple(m @ Vector((math.cos(a) * rr, math.sin(a) * rr, -0.03))))
    piece.loft([outer], tip=tuple(m @ Vector((0, 0, h))))


def tricorne(felt, braid, m, seg=18, crown=0.62):
    """A three-cornered hat, about 2.3 across, a point to the front (+Y); z = 0 is where it sits (the
    head is about 0.5 round). `braid` (or None) edges the brim."""
    with put(m, *[p for p in (felt, braid) if p is not None]):

        def rim(k, dr, dz, j=0):
            a = k / seg * TAU + math.pi / 2
            t = abs(((k / seg * 3 + 0.5) % 1.0) - 0.5) * 2  # 0 at a corner... 1 halfway along a side
            t = 1 - t
            r = 0.64 + 0.5 * t**1.7 + dr
            return (math.cos(a) * r, math.sin(a) * r, 0.62 - 0.5 * t**1.3 + dz)

        def circle(r, z):
            return [(math.cos(k / seg * TAU + math.pi / 2) * r, math.sin(k / seg * TAU + math.pi / 2) * r, z) for k in range(seg)]

        hoop(felt, [circle(0.48, -0.06), circle(0.62, 0.0), [rim(k, 0.0, -0.02) for k in range(seg)], [rim(k, -0.08, 0.0) for k in range(seg)], circle(0.5, 0.14), circle(0.4, 0.14)])
        felt.loft([circle(0.52, -0.04), circle(0.5, crown * 0.6), circle(0.36, crown * 0.92)], tip=(0, 0, crown))
        if braid is not None:
            hoop(braid, [[rim(k, 0.035, -0.04) for k in range(seg)], [rim(k, 0.035, 0.05) for k in range(seg)], [rim(k, -0.115, 0.05) for k in range(seg)], [rim(k, -0.115, -0.02) for k in range(seg)]])



# =============================================================================== walls


HALF = 6.5
FACE = 1.8  # the ashlar's face, each side of the middle
STRING_Z = 13.0  # the string course, lined up with the piers' necking


def _wall_pieces():
    stone = Piece("Stone", "Slate", STONE, collide="Box")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="Box")
    mortar = Piece("Mortar", "Basalt", MORTAR, collide="None")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    return stone, dark, mortar, carved, barn, kelp


def _ashlar(rng, stone, dark, rows, hole, joints, y=FACE, c=0.09, gap=0.1):
    """Through-blocks in rows [(z0, z1)]; hole(z) is half the width of a central opening (or 0) and
    joints(row, side) the joints' x: "e" is the opening's edge, which may lean."""
    for r, (z0, z1) in enumerate(rows):
        h0, h1 = hole(z0 + gap / 2), hole(z1 - gap / 2)
        for side in (-1, 1) if max(h0, h1) > 0.01 else (0,):
            cuts = joints(r, side)
            for a, b in zip(cuts, cuts[1:]):
                p = dark if rng.random() < 0.3 else stone
                yy = y - rng.uniform(0.0, 0.1)
                x0, x1 = (h0, h1) if a == "e" else (a + gap / 2, a + gap / 2)
                pts = [(x0, z0 + gap / 2), (b - gap / 2, z0 + gap / 2), (b - gap / 2, z1 - gap / 2), (x1, z1 - gap / 2)]
                if side:
                    pts = [(side * x, z) for x, z in pts]
                p.jitter(slab(p, pts, -yy, yy, c), 0.018, rng)


def _wall_shell(rng, stone, dark, mortar, carved, hole, rows, joints, core_pts):
    """Plinth, ashlar, string courses and the frieze's ground."""
    slab(mortar, core_pts, -1.5, 1.5)
    # the plinth: big blocks with a sloping shoulder (a drip course)
    xs = [-HALF, -2.4 + rng.uniform(-0.3, 0.3), 2.0 + rng.uniform(-0.3, 0.3), HALF]
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        p = dark if i % 2 else stone
        hx, cx = (b - a) / 2 - 0.05, (a + b) / 2
        v = p.loft([[(cx - hx, -y, z), (cx + hx, -y, z), (cx + hx, y, z), (cx - hx, y, z)] for y, z in ((2.0, -0.1), (2.0, 1.1), (1.84, 1.4), (1.84, 1.56))])
        p.jitter(v, 0.02, rng)
    _ashlar(rng, stone, dark, rows, hole, joints)
    z = STRING_Z
    for prof in ([(1.7, z - 0.12), (2.12, z + 0.12), (2.12, z + 0.36), (1.86, z + 0.52)], [(1.86, z + 1.62), (2.14, z + 1.78), (2.14, z + 2.02), (1.7, z + 2.2)]):
        carved.loft([[(-HALF + 0.02, -y, zz), (HALF - 0.02, -y, zz), (HALF - 0.02, y, zz), (-HALF + 0.02, y, zz)] for y, zz in prof])
    dark.box((HALF * 2 - 0.1, 3.5, 1.5), at=(0, 0, z + 1.05))


def _wall_top(rng, stone, dark, carved, kelp, missing, z0=15.2):
    """Two rows above the frieze, the upper one ragged, with pieces of gothic cresting left on it."""
    z1 = z0 + 1.2
    xs = [-HALF, -2.6, 2.1, HALF]
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        p = dark if i in (0, 2) else stone
        p.jitter(slab(p, rect(a + 0.05, b - 0.05, z0 - 0.1, z1 - 0.05), -1.78, 1.78, 0.09), 0.02, rng)
    xs = [-HALF, -4.2, -0.9, 2.4, HALF]
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        if i in missing:
            # a fallen block: rubble and weed in the gap
            v = dark.box((1.1, 1.7, 0.6), at=(a + (b - a) * 0.4, rng.uniform(-0.5, 0.5), z1 + 0.1), rot=(rng.uniform(-8, 8), rng.uniform(-14, 14), rng.uniform(-25, 25)))
            dark.jitter(v, 0.07, rng)
        else:
            z2 = z1 + 0.95 + rng.uniform(-0.12, 0.05)
            p = stone if rng.random() < 0.7 else dark
            tilt = rng.uniform(-0.07, 0.07)
            p.jitter(slab(p, [(a + 0.05, z1 + 0.02), (b - 0.05, z1 + 0.02), (b - 0.05, z2 + tilt), (a + 0.05, z2 - tilt)], -1.7, 1.7, 0.1), 0.02, rng)
            m = 2 if b - a > 2.2 else 1
            for k in range(m):  # cresting: little pointed battlements
                if m > 1 and rng.random() < 0.25:
                    continue
                x, w = a + (b - a) * (k + 0.5) / m, 0.5
                slab(carved, [(x - w, z2 - 0.15), (x + w, z2 - 0.15), (x + w, z2 + 0.22), (x, z2 + 0.75), (x - w, z2 + 0.22)], -0.6, 0.6)
        for face in (-1, 1):
            if i in missing:
                x = a + (b - a) * rng.uniform(0.3, 0.55)
                overhang(kelp, x, [(1.6, z1 + 0.02), (1.92, z1 - 0.4), (2.26, STRING_Z + 2.0), (2.2, STRING_Z + 0.9), (2.24, STRING_Z + 0.2), (2.0, STRING_Z - rng.uniform(0.5, 1.2))], rng, width=0.42, face=face)
                overhang(kelp, x + 0.8, [(1.6, z1), (1.94, z1 - 0.5), (2.24, STRING_Z + 1.95), (2.06, STRING_Z + rng.uniform(0.6, 1.0))], rng, width=0.36, face=face)


def _wall_foot(rng, barn, kelp, weeds=2):
    """Barnacles and weed along the plinth of both faces."""
    for face in (-1, 1):
        for x in (rng.uniform(-4.6, -2.6), rng.uniform(1.0, 3.6)):
            barnacles(barn, [((x, face * 1.99, rng.uniform(0.45, 0.75)), (0, face, 0.1))], rng, size=rng.uniform(0.36, 0.44), count=2, spread=0.7)
        x = rng.uniform(-1.4, 0.2)
        for k in range(weeds):
            strand(kelp, (x + k * 0.42, face * 2.16, -0.05), (2.8, 1.8)[k], rng, width=0.36, lean=(rng.uniform(-0.2, 0.2), face * 0.15), curl=0.14, steps=3, side=0.0)


def crypt_wall_1():
    """Ashlar with a blind lancet on both faces: two lights and a roundel with a skull in it."""
    rng = rng_for("CryptWall", 1)
    stone, dark, mortar, carved, barn, kelp = _wall_pieces()
    w, spring, r, sill = 2.05, 7.6, 4.0, 1.6
    apex = spring + math.sqrt(r * r - (r - w) ** 2)
    out = 0.34  # blocks stop this far outside the opening, under the arch ring

    def hole(z):
        return lancet_half(w + out, spring, r + out, z)

    top = spring + math.sqrt((r + out) ** 2 - (r - w) ** 2)
    rows = [(1.5, 4.0), (4.0, 6.3), (6.3, 8.7), (8.7, top), (top, STRING_Z - 0.02)]

    def joints(i, side):
        if side == 0:
            return [-HALF, -1.6, 2.6, HALF]
        if i == 3:
            return ["e", 3.4, HALF]
        return ["e", 4.4, HALF] if (i + (side > 0)) % 2 else ["e", HALF]

    wide = lancet(w + 0.2, spring, r + 0.2, 3)
    core = [(-6.4, 0.1), (-6.4, 16.2), (6.4, 16.2), (6.4, 0.1), (w + 0.2, 0.1)] + list(reversed(wide)) + [(-w - 0.2, 0.1)]
    _wall_shell(rng, stone, dark, mortar, carved, hole, rows, joints, core)
    # the recess: a dark back panel through the middle, laid in courses
    mortar.box((4.5, 2.1, 10.4), at=(0, 0, 5.9))
    for i, (x0, x1, a, b) in enumerate(((-2.3, 0.6, sill, 4.0), (0.6, 2.3, sill, 4.0), (-2.3, -0.7, 4.0, 6.3), (-0.7, 2.3, 4.0, 6.3), (-2.3, 2.3, 6.3, 11.2))):
        slab(dark, rect(x0 + 0.05, x1 - 0.05, a + 0.05, b - 0.05), -1.16, 1.16)

    def face():
        # the arch ring over plain jambs, a keystone and a hood mould with round stops
        sweep(carved, [(-w, sill)] + lancet(w, spring, r, 3) + [(w, sill)], bar(-0.06, 0.62, 0.9, 1.98, 0.14))
        sweep(stone, lancet(w + 0.6, spring - 0.35, r + 0.9, 3), [(0.0, 1.5), (0.36, 1.5), (0.36, 1.96), (0.0, 2.12)])
        for s in (-1, 1):
            slab(carved, ngon(0.42, 4, s * (w + 0.78), spring - 0.55), 1.5, 2.18)
        slab(carved, [(-0.4, apex - 0.22), (0.4, apex - 0.22), (0.62, apex + 1.0), (0, apex + 1.3), (-0.62, apex + 1.0)], 1.4, 2.18)
        # tracery: a middle shaft, two sub-arches and a ring with a skull in it
        slab(carved, rect(-0.16, 0.16, sill, 7.3), 1.05, 1.56)
        for s in (-1, 1):
            sweep(carved, [(s * 1.0 + x, z) for x, z in lancet(0.98, 6.4, 1.6, 2)], bar(-0.14, 0.14, 1.05, 1.5, 0.06))
        sweep(carved, ngon(1.02, 8, 0, 9.2, TAU / 16), bar(-0.14, 0.14, 1.05, 1.52, 0.06), closed=True)
        relief_skull(carved, mortar, T(0, 1.16, 9.2, s=1.3), y0=-0.1, depth=0.36, teeth=0)
        slab(carved, rect(-2.68, 2.68, sill - 0.1, sill + 0.28), 1.0, 2.1)
        waves(carved, -6.0, 6.0, STRING_Z + 0.5, 1.02, 1.7, 1.92, 4, shape=WAVE_SMALL)

    both_faces(face, stone, dark, mortar, carved)
    _wall_top(rng, stone, dark, carved, kelp, missing=(0,))
    _wall_foot(rng, barn, kelp)
    return [stone, dark, mortar, carved, barn, kelp]


# an upright coffin's outline: foot, hips, shoulders, head (x, z), z from 0 to 1
COFFIN = [(-0.55, 0.0), (0.55, 0.0), (1.0, 0.7), (0.62, 1.0), (-0.62, 1.0), (-1.0, 0.7)]


def coffin(w, z0, h, cx=0.0):
    return [(cx + x * w, z0 + z * h) for x, z in COFFIN]


def crypt_wall_2():
    """The same wall with two upright coffin niches on each face. Their tenants: one folded his arms
    and went to sleep, the other has come apart at the bottom of his niche."""
    rng = rng_for("CryptWall", 2)
    stone, dark, mortar, carved, barn, kelp = _wall_pieces()
    bone = Piece("Bones", "Limestone", BONE, collide="None")
    cw, cz, ch, cx = 1.12, 2.5, 8.6, 1.5
    e = cx + cw + 0.16
    z_top = cz + ch + 0.34

    def hole(z):
        return e + 0.04 if z < z_top else 0.0

    rows = [(1.5, 4.6), (4.6, 8.0), (8.0, z_top), (z_top, STRING_Z - 0.02)]

    def joints(i, side):
        if side == 0:
            return [-HALF, -2.4, 2.0, HALF]
        return ["e", 4.6, HALF] if (i + (side > 0)) % 2 else ["e", HALF]

    core = [(-6.4, 0.1), (-6.4, 16.2), (6.4, 16.2), (6.4, 0.1), (2.5, 0.1), (2.5, 11.2), (-2.5, 11.2), (-2.5, 0.1)]
    _wall_shell(rng, stone, dark, mortar, carved, hole, rows, joints, core)
    mortar.box((4.9, 1.1, 11.2), at=(0, 0, 5.7))  # the niches' back

    def face():
        slab(stone, rect(-e, e, 1.5, cz - 0.1), 0.4, 1.9)
        a = coffin(cw + 0.1, cz - 0.1, ch + 0.2, cx)
        zt = z_top - 0.05
        # the wall between and round the coffins, cut to their outline
        slab(dark, [(-a[0][0], cz - 0.12), (a[0][0], cz - 0.12), a[5], (a[4][0], zt), (-a[4][0], zt), (-a[5][0], a[5][1])], 0.4, 1.62)
        for s in (-1, 1):
            slab(dark, [(s * x, z) for x, z in [a[1], (e, a[1][1]), (e, zt - 0.02), (a[3][0], zt - 0.02), a[2]]], 0.4, 1.6)
            # the coffin's carved rim, with a pointed plaque at its head
            sweep(carved, coffin(cw, cz, ch, s * cx), bar(-0.05, 0.26, 0.5, 1.96, 0.1), closed=True)
            slab(carved, [(s * cx - 0.75, z_top - 0.45), (s * cx + 0.75, z_top - 0.45), (s * cx + 0.75, z_top + 0.35), (s * cx, z_top + 0.8), (s * cx - 0.75, z_top + 0.35)], 1.4, 2.04)
        # the sleeper: skull, spine, ribs, folded arms, legs
        sx = -cx
        relief_skull(bone, mortar, T(sx, 1.0, 9.25, rot=(-8, 0, 8), s=1.35), y0=-0.4, teeth=0)
        bone.tube([(sx, 0.78, 4.6), (sx, 0.85, 8.6)], [0.17, 0.15], sides=4)
        for z, wd in ((7.8, 0.74),):
            bone.tube([(sx - wd, 0.7, z - 0.3), (sx - wd * 0.6, 1.2, z), (sx + wd * 0.6, 1.2, z), (sx + wd, 0.7, z - 0.3)], [0.1, 0.14, 0.14, 0.1], sides=4)
        bone_stick(bone, (sx - 0.78, 1.0, 8.0), (sx + 0.5, 1.46, 6.2), 0.16)
        bone_stick(bone, (sx + 0.78, 1.0, 8.0), (sx - 0.5, 1.42, 5.9), 0.16)
        bone.box((0.9, 0.5, 0.5), at=(sx, 0.9, 4.9), taper=(1.4, 1.0))
        for s in (-1, 1):
            bone.tube([(sx + s * 0.4, 1.0, 4.8), (sx + s * 0.27, 1.0, 2.6)], [0.16, 0.2], sides=4)
        # the other one: a heap of bones with a puzzled skull on top
        hx = cx
        relief_skull(bone, mortar, T(hx - 0.1, 1.05, 4.0, rot=(6, 16, -10), s=1.35), y0=-0.4, teeth=0)
        for x0, z0, x1, z1, y in ((-0.5, 2.8, 0.6, 3.2, 1.25), (0.6, 2.8, 0.45, 5.8, 0.85)):
            bone_stick(bone, (hx + x0, y, z0), (hx + x1, y, z1), 0.15)
        drape(kelp, hx - 0.3, 0.8, cz + ch - 0.1, 3.4, rng, width=0.36, steps=3)
        waves(carved, -6.0, 6.0, STRING_Z + 0.5, 1.02, 1.7, 1.92, 4, shape=WAVE_SMALL)

    both_faces(face, stone, dark, mortar, carved, bone, kelp)
    _wall_top(rng, stone, dark, carved, kelp, missing=(2,))
    _wall_foot(rng, barn, kelp, weeds=1)
    return [stone, dark, mortar, carved, barn, kelp, bone]


# =============================================================================== piers


def _pier_base(rng, stone, dark, mortar, carved, barn, kelp):
    """The plinth, its mouldings and what has grown on it."""
    cbox(dark, (5.8, 5.8, 1.0), at=(0, 0, 0.42), c=0.1, jit=0.02, rng=rng)
    carved.loft([[(-h, -h, z), (h, -h, z), (h, h, z), (-h, h, z)] for h, z in ((2.64, 0.85), (2.64, 1.15), (2.42, 1.4), (2.26, 1.62))])
    for k in range(4):
        nx, ny = round(math.cos(k * math.pi / 2)), round(math.sin(k * math.pi / 2))
        side = rng.choice((-1, 1)) * rng.uniform(1.1, 2.0)
        barnacles(barn, [((nx * 2.88 - ny * side, ny * 2.88 + nx * side, 0.5), (nx, ny, 0.1))], rng, size=0.4, count=3, spread=0.66)
        if k % 2 == 0:
            x, y = nx * 3.06 + ny * side, ny * 3.06 - nx * side
            for i, ln in enumerate((3.0, 1.9)):
                strand(kelp, (x - ny * 0.42 * i, y + nx * 0.42 * i, -0.05), ln, rng, width=0.36, curl=0.14, steps=3, side=math.atan2(nx, -ny))


def _pier_shaft(rng, stone, dark, mortar, carved, z0, z1, drums):
    """The square core in drums, the four corner shafts and the thin shafts on each face."""
    mortar.box((4.4, 4.4, z1 - z0 + 0.4), at=(0, 0, (z0 + z1) / 2))
    for i in range(drums):
        a, b = z0 + (z1 - z0) * i / drums, z0 + (z1 - z0) * (i + 1) / drums
        w = 4.62 + rng.uniform(0, 0.05)
        cbox(dark if i % 2 else stone, (w, w, b - a - 0.1), at=(0, 0, (a + b) / 2), c=0.07, rot=(0, 0, rng.uniform(-0.6, 0.6)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            lathe(carved, [(0.64, z0 - 0.3), (0.66, z0 + 0.15), (0.47, z0 + 0.5), (0.45, z1)], at=(sx * 2.14, sy * 2.14, 0), seg=7, spin=0.3)
    for k in range(4):
        with put(T(rot=(0, 0, 90 * k)), stone):
            for s in (-1, 1):
                stone.tube([(s * 1.42, 2.26, z0 - 0.1), (s * 1.42, 2.26, z1)], [0.27, 0.27], sides=6)


def _sq(h, z):
    return [(-h, -h, z), (h, -h, z), (h, h, z), (-h, h, z)]


def _oct(h, k, z):
    return [(-h, -k, z), (-k, -h, z), (k, -h, z), (h, -k, z), (h, k, z), (k, h, z), (-k, h, z), (-h, k, z)]


def crypt_pillar():
    """A clustered gothic pier with a skull-and-wave capital. The core is 4.6 square, so wall ends and
    the arch tuck in; its faces are flat at 2.31 for the sconces."""
    rng = rng_for("CryptPillar")
    stone = Piece("Stone", "Slate", STONE, collide="Box")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="Box")
    mortar = Piece("Mortar", "Basalt", MORTAR, collide="None")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    _pier_base(rng, stone, dark, mortar, carved, barn, kelp)
    _pier_shaft(rng, stone, dark, mortar, carved, 1.5, 13.0, 5)
    # rings halfway up the shafts, and a necking lined up with the walls' string course
    for sx in (-1, 1):
        for sy in (-1, 1):
            lathe(carved, [(0.48, 6.0), (0.62, 6.2), (0.62, 6.45), (0.48, 6.65)], at=(sx * 2.14, sy * 2.14, 0), seg=7, spin=0.3)
    carved.loft([_oct(2.5, 2.1, 12.85), _oct(2.78, 2.3, 13.04), _oct(2.78, 2.3, 13.24), _oct(2.5, 2.1, 13.42)])
    # the bell, flaring to the abacus
    stone.loft([_oct(2.36, 2.0, 13.3), _oct(2.46, 2.1, 14.4), _oct(2.84, 2.6, 15.5)])
    for k in range(4):
        with put(T(rot=(0, 0, 90 * k)), carved, mortar):
            relief_skull(carved, mortar, T(0, 2.4, 14.35, rot=(7, 0, 0), s=1.5), y0=-0.2, depth=0.36)
            for s in (-1, 1):  # waves breaking away from the skull
                slab(carved, [(s * (0.86 + x * 1.0), 13.45 + z * 1.15) for x, z in WAVE_SMALL], 2.2, 2.64)
        with put(T(rot=(0, 0, 90 * k + 45)), carved):
            # a scroll under each corner of the abacus
            carved.tube([(0, 2.7, 13.5), (0, 3.06, 14.4), (0, 3.5, 15.2)], [0.2, 0.28, 0.24], sides=4)
            lathe(carved, [(0.38, -0.28), (0.38, 0.28)], at=(0, 3.36, 14.9), rot=(0, 90, 0), seg=6)
    carved.loft([_sq(2.72, 15.4), _sq(2.9, 15.6), _sq(2.9, 16.1), _sq(2.66, 16.3)])
    dark.loft([_sq(2.5, 16.2), _sq(2.5, 17.25)])
    stone.loft([_sq(2.68, 17.12), _sq(2.68, 17.4), _sq(2.3, 17.56), _sq(1.2, 18.0)])
    for k in range(4):
        with put(T(rot=(0, 0, 90 * k)), carved):
            # a small pointed panel on each side of the attic, between the arch and the cap
            slab(carved, [(-0.7, 16.2), (0.7, 16.2), (0.7, 16.55), (0, 16.98), (-0.7, 16.55)], 2.3, 2.6)
    for x, face, ln in ((1.3, 1, 2.9), (1.95, 1, 1.5), (-1.7, -1, 2.4)):
        overhang(kelp, x, [(2.6, 16.28), (2.97, 16.0), (2.98, 15.5), (2.86, 16.0 - ln * 0.6), (2.8, 16.0 - ln)], rng, width=0.36, face=face)
    return [stone, dark, mortar, carved, barn, kelp]



def crypt_pillar_broken():
    """A snapped pier: a ragged stump, the upper shaft toppled against it, and coral moving in."""
    rng = rng_for("CryptPillarBroken")
    stone = Piece("Stone", "Slate", STONE, collide="Hull")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="Hull")
    mortar = Piece("Mortar", "Basalt", MORTAR, collide="None")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    rubble = Piece("Rubble", "Slate", STONE_DARK, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    coral = Piece("Coral", "SmoothPlastic", CORAL_PINK, collide="None")
    _pier_base(rng, stone, dark, mortar, carved, barn, kelp)
    mortar.box((4.4, 4.4, 5.0), at=(0, 0, 3.6))
    z = 1.5
    for i in range(2):
        w = 4.62 + rng.uniform(0, 0.05)
        cbox(dark if i % 2 else stone, (w, w, 2.2), at=(0, 0, z + 1.15), c=0.07, rot=(0, 0, rng.uniform(-0.6, 0.6)))
        z += 2.3
    # the snapped drum: its top is a ragged crater
    ring = _oct(2.31, 1.9, 0)
    tops = [0.5, 1.5, 2.3, 1.3, 0.35, 0.9, 1.9, 1.1]
    crater = [(x * 0.62, y * 0.62, z + t * 0.5) for (x, y, _), t in zip(ring, tops)]
    stone.loft([[(x, y, z + 0.05) for x, y, _ in ring], [(x, y, z + 0.4 + t) for (x, y, _), t in zip(ring, tops)], crater], tip=(0.1, -0.1, z + 0.3))
    heights = {(-1, -1): 7.3, (1, -1): 5.2, (1, 1): 4.4, (-1, 1): 8.4}
    for (sx, sy), top in heights.items():
        lathe(carved, [(0.64, 1.2), (0.66, 1.65), (0.47, 2.0), (0.45, top)], at=(sx * 2.14, sy * 2.14, 0), seg=7, spin=0.3, tip=top + 0.35)
    for k in range(4):
        with put(T(rot=(0, 0, 90 * k)), stone):
            for s in (-1, 1):
                stone.tube([(s * 1.42, 2.26, 1.4), (s * 1.42, 2.26, 4.4 + rng.uniform(0, 1.6))], [0.27, 0.24], sides=6)
    # the toppled shaft, leaning on the stump, still wearing a piece of its capital
    with put(T(4.6, 0.5, -0.2, rot=(4, -21, 12)), stone, dark, carved, mortar, kelp):
        mortar.box((2.6, 2.6, 6.4), at=(0, 0, 3.2))
        for i, (a, b) in enumerate(((-0.2, 1.9), (2.0, 4.1), (4.2, 6.2))):
            cbox(dark if i % 2 else stone, (2.9, 2.9, b - a), at=(0, 0, (a + b) / 2), c=0.09, rot=(0, 0, rng.uniform(-3, 3)), jit=0.03, rng=rng)
        for sx in (-1, 1):
            for sy in (-1, 1):
                lathe(carved, [(0.36, 0.2), (0.36, 6.0 + rng.uniform(-0.8, 0.4))], at=(sx * 1.38, sy * 1.38, 0), seg=6)
        v = stone.loft([_oct(1.5, 1.1, 6.15), _oct(1.75, 1.4, 6.8), _oct(1.2, 0.8, 7.2)], tip=(0.4, 0.2, 7.0))
        stone.jitter(v, 0.12, rng)
        carved.loft([_oct(1.55, 1.2, 5.9), _oct(1.78, 1.4, 6.05), _oct(1.78, 1.4, 6.25), _oct(1.5, 1.1, 6.4)])
    for x, y, s, a in ((1.4, 4.3, 1.5, 30), (-0.3, 4.6, 0.9, 70), (-4.3, 1.4, 1.2, 15), (-4.4, -0.2, 0.7, 50), (2.4, -4.2, 1.3, 65)):
        rubble.jitter(cbox(rubble, (s, s * 0.85, s * 0.75), at=(x, y, s * 0.28), rot=(rng.uniform(-14, 14), rng.uniform(-14, 14), a), c=0.09), 0.05, rng)
    # a capital skull that rolled off, blowing bubbles no more
    relief_skull(carved, mortar, T(-1.7, 4.0, 0.62, rot=(28, 16, 20), s=1.5), y0=-0.35, depth=0.36)
    coral_tree(coral, (0.3, 0.2, 6.4), 3.4, rng, r=0.34, arms=3, levels=2, spread=0.8, sides=5)
    coral_tree(coral, (-3.6, -3.2, -0.1), 2.2, rng, r=0.26, arms=3, levels=1, spread=0.7, sides=5)
    barnacles(barn, [((2.33, -1.0, 3.4), (1, 0, 0)), ((-2.33, 0.9, 4.6), (-1, 0, 0.1)), ((0.6, 2.33, 2.6), (0, 1, 0))], rng, size=0.4, count=4, spread=0.75)
    return [stone, dark, mortar, carved, rubble, barn, kelp, coral]


# =============================================================================== the gateway


def _king(carved, bronze, eyes, m):
    """The drowned king's face on a +Y face: about 2.8 wide and 3.7 tall, centred on z = 0."""
    with put(m, carved, bronze, eyes):
        carved.loft([[(x * k, y, z * k2) for x, z in ((-1.1, 0.9), (-1.15, 0.1), (-0.85, -0.8), (0.0, -1.2), (0.85, -0.8), (1.15, 0.1), (1.1, 0.9), (0, 1.25))] for y, k, k2 in ((-0.4, 1.0, 1.0), (0.5, 1.0, 1.0), (1.0, 0.68, 0.74))])
        # brow, nose, cheeks
        for s in (-1, 1):
            carved.loft([[(s * 0.05, 0.7, 0.18), (s * 0.95, 0.6, 0.5), (s * 0.95, 0.6, 0.8), (s * 0.05, 0.7, 0.52)], [(s * 0.08, 1.34, 0.2), (s * 0.8, 1.0, 0.5), (s * 0.8, 0.98, 0.7), (s * 0.08, 1.2, 0.46)]])
            lathe(eyes, [(0.15, -0.2), (0.15, 0.0)], at=(s * 0.4, 1.06, 0.2), rot=(-90, 0, -s * 8), seg=4)
            # moustache: a wave each side
            slab(carved, [(s * (0.04 + x * 1.15), -0.72 + (0.9 - z) * 0.62) for x, z in WAVE_SMALL], 0.6, 1.22)
            # beard locks and hair
            carved.tube([(s * 0.95, 0.35, 0.5), (s * 1.3, 0.45, -0.2), (s * 1.12, 0.5, -1.0), (s * 1.36, 0.45, -1.55)], [0.26, 0.34, 0.3, 0.12], sides=4)
            carved.tube([(s * 0.5, 0.7, -0.7), (s * 0.62, 0.85, -1.2), (s * 0.5, 0.75, -1.75)], [0.34, 0.3, 0.12], sides=4)
        carved.loft([[(-0.17, 0.8, -0.35), (0.17, 0.8, -0.35), (0.1, 0.8, 0.4), (-0.1, 0.8, 0.4)], [(-0.24, 1.46, -0.3), (0.24, 1.46, -0.3), (0.1, 1.2, 0.35), (-0.1, 1.2, 0.35)]])
        carved.tube([(0, 0.75, -0.7), (0, 0.98, -1.2), (0, 0.8, -1.95)], [0.36, 0.36, 0.12], sides=4)
        # crown
        ring0 = [(-1.2, -0.2), (-1.2, 0.5), (-0.7, 1.05), (0.7, 1.05), (1.2, 0.5), (1.2, -0.2)]
        bronze.loft([[(x * k, y * k, z) for x, y in ring0] for z, k in ((0.78, 1.0), (0.86, 1.08), (1.16, 1.08), (1.22, 1.0))])
        for x, y, h in ((-1.1, 0.35, 0.75), (-0.58, 0.9, 0.95), (0, 0.98, 1.2), (0.58, 0.9, 0.95), (1.1, 0.35, 0.75)):
            bronze.loft([[(x - 0.24, y - 0.16, 1.1), (x + 0.24, y - 0.16, 1.1), (x + 0.24, y + 0.16, 1.1), (x - 0.24, y + 0.16, 1.1)]], tip=(x * 1.04, y * 1.04, 1.1 + h))


def crypt_arch():
    """The lintel over an 18-stud doorway, resting on its two piers at x = +-11.5: a flat arch with a
    gable on top and the drowned king for a keystone. Nothing comes below z = 15.5."""
    rng = rng_for("CryptArch")
    stone = Piece("Stone", "Slate", STONE, collide="None")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="None")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    bronze = Piece("Bronze", "CorrodedMetal", VERDIGRIS, collide="None")
    eyes = Piece("Eyes", "Neon", GHOST, collide="None")
    iron = Piece("Chains", "CorrodedMetal", RUST, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    # flat-arch blocks, their joints leaning towards the middle
    bottom, top = 15.6, 18.3
    xs = [-12.9, -8.4, -5.7, -3.3, -1.3, 1.3, 3.3, 5.7, 8.4, 12.9]
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        lean = [0.0 if abs(x) > 12 else x * 0.13 for x in (a, b)]
        p = dark if i % 2 else stone
        pts = [(a + 0.06, bottom), (b - 0.06, bottom), (b + lean[1] - 0.06, top), (a + lean[0] + 0.06, top)]
        yy = 2.0 - rng.uniform(0.0, 0.08)
        p.jitter(slab(p, pts, -yy, yy, 0.1), 0.012, rng)
    dark.box((25.4, 3.4, 2.4), at=(0, 0, 16.95))
    carved.loft([[(-9.3, -y, z), (9.3, -y, z), (9.3, y, z), (-9.3, y, z)] for y, z in ((1.9, 18.1), (2.26, 18.34), (2.26, 18.62), (1.5, 18.9))])
    # the gable: a dark wall under ogee copings, with crockets up the curve and a trident on top
    apex = 26.0
    curve = [(9.0, 18.7), (6.7, 19.15), (4.5, 20.05), (2.7, 21.5), (1.4, 23.4), (0.45, 25.8)]
    back = [(x - 0.2, z + 0.06) if z < 21 else (x + 0.12, z + 0.05) for x, z in curve[:-1]] + [(0.5, 25.6)]
    slab(dark, [(-x, z) for x, z in back] + [(x, z) for x, z in reversed(back)], -0.95, 0.95)
    for s in (-1, 1):
        prof = [(0.0, -1.35), (0.0, 1.35), (0.62, 1.05), (0.62, -1.05)]
        sweep(carved, [(s * x, z) for x, z in curve], [(-s * u, y) for u, y in prof])
        for x, z, nx in ((7.6, 19.55, 0.2), (5.35, 20.35, 0.35), (3.45, 21.75, 0.6), (1.95, 23.6, 0.85)):
            carved.loft([[(s * (x - 0.36), -0.34, z - 0.05), (s * (x - 0.36), 0.34, z - 0.05), (s * (x + 0.36), 0.34, z - 0.05), (s * (x + 0.36), -0.34, z - 0.05)]], tip=(s * (x + nx), 0, z + 0.95))
    cbox(carved, (1.7, 1.9, 0.8), at=(0, 0, apex - 0.1), c=0.14)
    bronze.tube([(0, 0, apex + 0.4), (0, 0, apex + 3.6)], [0.17, 0.12], sides=5)
    for s in (-1, 1):
        bronze.tube([(0, 0, apex + 1.5), (s * 0.75, 0, apex + 1.7), (s * 0.8, 0, apex + 3.0)], [0.14, 0.14, 0.1], sides=4)
    for x, z in ((-0.8, 2.9), (0, 3.4), (0.8, 2.9)):
        lathe(bronze, [(0.24, 0.0)], at=(x, 0, apex + z), seg=4, tip=0.75)

    def face():
        _king(carved, bronze, eyes, T(0, 1.85, 18.0, s=1.24))
        # waves rising up the gable to a skull, and a chain swagged from each pinnacle to the king
        relief_skull(carved, dark, T(0, 0.95, 22.7, s=1.5), y0=-0.2, depth=0.3, teeth=0)
        for s in (-1, 1):
            slab(carved, [(s * (1.9 + x * 2.3), 19.0 + z * 1.6) for x, z in WAVE_SMALL], 0.8, 1.14)
            slab(carved, [(s * (4.5 + x * 1.6), 18.95 + z * 0.8) for x, z in WAVE_SMALL], 0.8, 1.14)
            link_chain(iron, [(s * 8.9, 2.3, 17.7), (s * 7.2, 2.46, 16.75), (s * 5.4, 2.46, 16.4), (s * 3.6, 2.46, 16.8), (s * 2.0, 2.4, 17.6)], size=1.02, thick=0.18, seg=5, sides=3)

    both_faces(face, carved, bronze, eyes, iron, dark)
    # a pinnacle over each pier
    for s in (-1, 1):
        x = s * 11.5
        with put(T(x, 0, 0), stone, carved, dark):
            stone.loft([_sq(2.46, 17.46), _sq(2.46, 18.7), _sq(2.2, 18.9)])
            dark.loft([_sq(1.7, 18.8), _sq(1.7, 20.2)])
            for k in range(4):
                with put(T(rot=(0, 0, 90 * k)), carved):
                    slab(carved, [(-1.5, 18.85), (1.5, 18.85), (1.5, 20.1), (0, 21.5), (-1.5, 20.1)], 1.35, 1.95)
            stone.loft([_sq(1.6, 20.0), _sq(1.25, 20.6)], tip=(0, 0, 24.4))
            lathe(carved, [(0.2, 23.5), (0.46, 23.9), (0.4, 24.2)], seg=5, tip=24.9)
    for face_, xs in ((1, (-7.2, -3.6, 7.4)), (-1, (-6.4, 7.0))):
        for x in xs:
            drape(kelp, x, face_ * 2.2, 18.5, rng.uniform(1.9, 2.8), rng, width=0.36, face=face_, steps=4)
    drape(kelp, 2.3, 1.2, 21.7, 2.2, rng, width=0.34, steps=3)
    barnacles(barn, [((-6.6, 1.98, 17.2), (0, 1, 0)), ((-4.6, -1.98, 17.0), (0, -1, 0))], rng, size=0.42, count=2, spread=0.8)
    return [stone, dark, carved, bronze, eyes, iron, kelp, barn]


def crypt_door():
    """One leaf of the double doors, hinged at the origin and running 8.5 studs along +X; both faces
    are the same. Each leaf carries half of a pointed arch, so the pair makes a whole one."""
    bronze = Piece("Bronze", "CorrodedMetal", VERDIGRIS, collide="None")
    panel = Piece("Panel", "CorrodedMetal", VERDIGRIS_DARK, collide="None")
    iron = Piece("Iron", "CorrodedMetal", RUST, collide="None")
    bolts = Piece("Rivets", "Metal", IRON, collide="None")
    pale = Piece("Relief", "CorrodedMetal", (126, 178, 154), collide="None")
    length, height = 8.5, 15.4
    panel.box((length - 0.3, 0.5, height - 0.3), at=(length / 2, 0, height / 2))
    # the frame runs right through the leaf
    for pts in (rect(0.1, 0.95, 0.0, height), rect(length - 0.75, length, 0.0, height)):
        slab(bronze, pts, -0.4, 0.4, 0.07)
    for z0, z1 in ((0.02, 0.9), (height - 0.8, height - 0.02)):
        slab(bronze, rect(0.9, length - 0.7, z0, z1), -0.38, 0.38, 0.07)
    # half a pointed arch, from the hinge side up to the free edge
    c = (length + 0.6, 7.6)
    r = length + 0.6 - 1.35
    arc = []
    for i in range(7):
        a = math.pi - (math.pi / 2 - 0.08) * i / 6
        arc.append((c[0] + r * math.cos(a), c[1] + r * 0.94 * math.sin(a)))
    arc = [(x, z) for x, z in arc if x < length - 0.5]
    end = arc[-1]
    arc.append((length - 0.4, end[1] + 0.06))
    for s in (-1, 1):
        # (drawn on each face: the profile's y is mirrored, not turned, so x stays put)
        with put(Matrix.Diagonal((1, s, 1, 1)), bronze, panel, iron, bolts, pale):
            sweep(bronze, arc, bar(-0.26, 0.26, 0.1, 0.5, 0.1))
            # the sea: three rows of waves rolling to the free edge
            for z, h, n, x0, p, y1 in ((0.85, 2.3, 3, 0.9, pale, 0.5), (2.75, 1.55, 4, 0.7, bronze, 0.42)):
                w = (length - 0.75 - 0.95) / n
                for i in range(n):
                    slab(p, [(0.95 + (i + x * 0.97) * w, z + zz * h) for x, zz in (WAVE if n == 3 else WAVE_SMALL)], 0.1, y1, 0.07, 0.0)
            # a moon with a drowned look over the water, under the arch
            slab(pale, ngon(1.15, 10, 5.0, 11.3), 0.1, 0.4, 0.1, 0.0)
            slab(panel, ngon(0.95, 10, 5.55, 11.6), 0.15, 0.45)
            for x, z, w in ((3.0, 9.1, 2.0), (4.4, 8.5, 2.6), (2.6, 12.6, 1.4)):
                pts = [(x, z), (x + w * 0.3, z + 0.16), (x + w, z + 0.02), (x + w * 0.6, z - 0.14)]
                slab(pale, pts, 0.1, 0.36)
            # iron straps with spear ends, over everything
            for z in (4.95, 7.4):
                slab(iron, [(0.02, z - 0.36), (7.0, z - 0.36), (7.2, z - 0.62), (8.1, z), (7.2, z + 0.62), (7.0, z + 0.36), (0.02, z + 0.36)], 0.1, 0.56, 0.07, 0.0)
            slab(iron, [(0.02, 13.5), (2.0, 13.5), (2.2, 13.25), (3.0, 13.85), (2.2, 14.45), (2.0, 14.2), (0.02, 14.2)], 0.1, 0.56, 0.07, 0.0)
            for z in (4.95, 7.4):
                for x in (0.55, 1.9, 3.25, 4.6, 5.9):
                    lathe(bolts, [(0.19, 0.5), (0.12, 0.66)], at=(x, 0, z), rot=(-90, 0, 0), seg=5)
            for x, z in ((0.55, 13.85), (1.5, 13.85)):
                lathe(bolts, [(0.19, 0.5), (0.12, 0.66)], at=(x, 0, z), rot=(-90, 0, 0), seg=5)
            for z in (1.6, 3.2, 9.4, 10.8, 12.2):
                lathe(bolts, [(0.17, 0.34), (0.11, 0.48)], at=(length - 0.38, 0, z), rot=(-90, 0, 0), seg=5)
            # the skull ring pull, at the free edge between the straps
            slab(iron, ngon(0.82, 8, 7.0, 6.2), 0.1, 0.5, 0.08, 0.0)
            relief_skull(pale, panel, T(7.0, 0.46, 6.28, s=1.0), y0=-0.1, depth=0.28, teeth=0)
            torus(bolts, 0.62, 0.1, at=(7.0, 0.7, 5.5), rot=(90, 0, 0), seg=9, sides=4)
    for z in (4.95, 7.4, 13.85):
        lathe(bolts, [(0.4, -0.75), (0.46, -0.6), (0.46, 0.6), (0.4, 0.75)], at=(0.02, 0, z), seg=7)
    return [bronze, panel, iron, bolts, pale]


# =============================================================================== lamp, floor pieces


def crypt_sconce():
    """A verdigris bracket with a ghost flame. Origin on the wall's face; sticks out along +Y."""
    bronze = Piece("Bronze", "CorrodedMetal", VERDIGRIS, collide="None")
    pale = Piece("Relief", "CorrodedMetal", (126, 178, 154), collide="None")
    dark = Piece("Dark", "CorrodedMetal", (36, 58, 58), collide="None")
    flame = Piece("Flame", "Neon", GHOST, collide="None", neon_light={"range": 18, "brightness": 1.4}, transparency=0.25)
    core = Piece("FlameCore", "Neon", GHOST_PALE, collide="None")
    # a pointed back plate with a raised rim
    plate_pts = [(0, -1.55), (0.6, -0.9), (0.72, 0.5), (0.42, 1.0), (0, 1.45), (-0.42, 1.0), (-0.72, 0.5), (-0.6, -0.9)]
    slab(bronze, plate_pts, -0.1, 0.16, 0.05, 0.0)
    slab(pale, inset(plate_pts, 0.16), 0.0, 0.25, 0.05, 0.0)
    relief_skull(bronze, dark, T(0, 0.24, -0.3, s=0.82), y0=-0.1, depth=0.34)
    # the arm curls out of the skull's jaw to a scalloped bowl
    bronze.tube([(0, 0.3, -0.78), (0, 0.72, -1.05), (0, 1.1, -0.85), (0, 1.12, -0.35)], [0.15, 0.17, 0.17, 0.14], sides=6)
    lathe(pale, [(0.26, 0.0), (0.26, 0.12), (0.16, 0.2)], at=(0, 1.12, -0.5), seg=6)
    pale.tube([(0, 0.45, -0.95), (0, 0.8, -1.4), (0, 0.45, -1.5), (0, 0.5, -1.22)], [0.1, 0.12, 0.1, 0.06], sides=4)
    lathe(bronze, [(0.16, -0.32), (0.34, -0.2), (0.56, 0.16), (0.58, 0.26), (0.42, 0.22)], at=(0, 1.12, 0), seg=10)
    for k in range(5):  # wave crests round the rim
        a = k / 5 * TAU + math.pi / 2
        with put(T(0, 1.12, 0.2, rot=(0, 0, math.degrees(a))), pale):
            pale.loft([[(0.46, -0.2, -0.08), (0.6, -0.2, -0.08), (0.6, 0.2, -0.08), (0.46, 0.2, -0.08)], [(0.5, -0.06, 0.16), (0.62, -0.06, 0.16), (0.62, 0.2, 0.16), (0.5, 0.2, 0.16)]], tip=(0.6, 0.3, 0.3))
    ghost_flame(flame, core, (0, 1.12, 0.16), s=0.92, lean=(0.04, 0.03))
    return [bronze, pale, dark, flame, core]


def crypt_path():
    """A 12 x 12 stretch of cracked marble slabs laid flat (tops at 0.14 to 0.2), with a wave medallion
    in the middle and a running wave let into two edges."""
    rng = rng_for("CryptPath")
    light = Piece("Slabs", "Marble", (150, 162, 162), collide="None")
    dark = Piece("SlabsDark", "Slate", (88, 104, 112), collide="None")
    inlay = Piece("Inlay", "Marble", (112, 172, 160), collide="None")

    def flag(piece, pts, top=None, g=0.07):
        top = rng.uniform(0.13, 0.17) if top is None else top
        return plate(piece, inset(pts, g), -0.12, top, 0.07)

    def cracked(piece, x0, x1, y0, y1):
        """One slab, whole or split across."""
        pick = rng.random()
        if pick < 0.45:
            flag(piece, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        elif pick < 0.8:
            a, b = x0 + (x1 - x0) * rng.uniform(0.3, 0.7), x0 + (x1 - x0) * rng.uniform(0.25, 0.75)
            flag(piece, [(x0, y0), (a, y0), (b, y1), (x0, y1)])
            flag(piece, [(a, y0), (x1, y0), (x1, y1), (b, y1)])
        else:
            # a corner gone
            k = rng.uniform(0.35, 0.55)
            flag(piece, [(x0, y0), (x1 - (x1 - x0) * k, y0), (x1, y0 + (y1 - y0) * k), (x1, y1), (x0, y1)])

    # wave borders along x = -5.9 and x = 5.9
    for s in (-1, 1):
        for j in range(3):
            y0 = -5.9 + j * 3.95
            flag(dark, [(s * 4.2, y0), (s * 5.95, y0), (s * 5.95, y0 + 3.9), (s * 4.2, y0 + 3.9)], top=0.15)
            for k in range(2):
                pts = [(s * (4.45 + z * 1.15), y0 + 0.3 + (k + x * 0.94) * 1.66) for x, z in WAVE_SMALL]
                plate(inlay, pts, 0.0, 0.185)
    # the field: slabs above and below the medallion
    for y0, y1 in ((-5.95, -3.4), (3.4, 5.95)):
        xs = [-4.15, rng.uniform(-1.9, -1.0), rng.uniform(1.0, 1.9), 4.15]
        for i, (a, b) in enumerate(zip(xs, xs[1:])):
            cracked(dark if (i + (y0 > 0)) % 3 == 1 else light, a, b, y0, y1)
    # the medallion: an octagon of wedges round a disc with three curling waves
    r0, r1 = 1.75, 3.35
    for k in range(8):
        a0, a1 = (k + 0.5) / 8 * TAU, (k + 1.5) / 8 * TAU
        pts = [(math.cos(a) * r, math.sin(a) * r) for r, a in ((r0, a0), (r1, a0), (r1, a1), (r0, a1))]
        if k != 5:
            flag(light if k % 2 else dark, pts)
        else:
            mid = (a0 + a1) / 2
            flag(dark, [pts[0], pts[1], (math.cos(mid) * r1 * 0.8, math.sin(mid) * r1 * 0.8), (math.cos(mid) * r0, math.sin(mid) * r0)])
    plate(light, ngon(1.66, 8, spin=TAU / 16), -0.12, 0.15, 0.07)
    for k in range(3):
        with put(T(rot=(0, 0, 120 * k + 20)), inlay):
            plate(inlay, [(0.1, -0.2), (0.34, 0.5), (0.85, 0.86), (1.34, 0.6), (1.4, 0.1), (1.12, -0.06), (1.06, 0.3), (0.8, 0.36), (0.6, 0.06), (0.66, -0.4)], 0.0, 0.19)
    plate(inlay, ngon(0.2, 6), 0.0, 0.19)
    # corner slabs beside the medallion, and grit in the gaps
    for sx in (-1, 1):
        for sy in (-1, 1):
            pts = [(sx * 4.15, sy * 3.35), (sx * 4.15, sy * 0.1), (sx * 3.3, sy * 0.1), (sx * 3.2, sy * 1.4), (sx * 1.4, sy * 3.2), (sx * 1.4, sy * 3.35)]
            flag(light if sx * sy > 0 else dark, pts)
    return [light, dark, inlay]


def crypt_spawn():
    """Where a run starts: a round marble pad with a carved compass rose that glows faintly."""
    rng = rng_for("CryptSpawn")
    light = Piece("Stone", "Marble", (150, 162, 162), collide="None")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="None")
    rose = Piece("Rose", "Limestone", (196, 204, 198), collide="None")
    bronze = Piece("Bronze", "CorrodedMetal", VERDIGRIS, collide="None")
    glow = Piece("Glow", "Neon", (70, 190, 170), collide="None", transparency=0.15)
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    plate(light, ngon(4.75, 16, spin=TAU / 32), -0.1, 0.2, 0.06)
    n = 16
    for i in range(n):
        a0, a1 = (i - 0.46) / n * TAU, (i + 0.46) / n * TAU
        pts = [(math.sin(a) * r, math.cos(a) * r) for r, a in ((4.72, a0), (5.72, a0), (5.72, a1), (4.72, a1))]
        v = plate(dark, pts, -0.16, 0.36 if i % 4 else 0.44, 0.08)
        dark.jitter(v, 0.02, rng)
    # the rose: eight split points, each half pale and half bronze
    for k in range(8):
        a = k / 8 * TAU
        big = k % 2 == 0
        tip, w, wa, base = (3.95, 1.1, math.pi / 4, 0.0) if big else (2.75, 0.95, math.pi / 8, 0.95)

        def at(r, ang):
            return (math.sin(ang) * r, math.cos(ang) * r)

        z = 0.34 if big else 0.28
        left = [at(base, a), at(tip, a), at(w, a - wa)]
        right = [at(base, a), at(w, a + wa), at(tip, a)]
        for p, pts in ((rose, left), (bronze, right)):
            p.loft([[(x, y, 0.1) for x, y in pts], [(x, y, zz) for (x, y), zz in zip(pts, (z + 0.06, z - 0.05, z - 0.08))]])
    plate(bronze, ngon(0.5, 8), 0.1, 0.5, 0.1)
    plate(glow, ngon(0.28, 8), 0.2, 0.56)
    # glowing rings and degree ticks, with a little wave at each quarter
    for r in (4.25, 3.05):
        pts_o, pts_i = ngon(r + 0.07, 24), ngon(r - 0.07, 24)
        hoop(glow, [[(x, y, z) for x, y in pts] for pts, z in ((pts_o, 0.12), (pts_o, 0.25), (pts_i, 0.25), (pts_i, 0.12))])
    for k in range(24):
        if k % 3 == 0:
            continue
        a = k / 24 * TAU
        glow.box((0.08, 0.5, 0.1), at=(math.sin(a) * 3.65, math.cos(a) * 3.65, 0.2), rot=(0, 0, -math.degrees(a)))
    for k in range(4):
        with put(T(rot=(0, 0, 90 * k)), glow):
            plate(glow, [(-0.34 + x * 0.7, 4.98 + z * 0.42) for x, z in WAVE_SMALL], 0.2, 0.5)
    for a in (0.7, 2.6, 4.4):
        barnacles(barn, [((math.sin(a) * 5.7, math.cos(a) * 5.7, 0.18), (math.sin(a), math.cos(a), 0.4))], rng, size=0.26, count=3, spread=0.45)
    return [light, dark, rose, bronze, glow, barn]


def crypt_portal():
    """The exit: a ship's wheel set with tombstones, standing on a dais round a glowing whirlpool."""
    rng = rng_for("CryptPortal")
    stone = Piece("Stone", "Slate", STONE, collide="None")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="None")
    wheel = Piece("Wheel", "Wood", (104, 84, 70), collide="None")
    bronze = Piece("Bronze", "CorrodedMetal", VERDIGRIS, collide="None")
    runes = Piece("Runes", "Neon", GHOST, collide="None")
    swirl = Piece("Swirl", "Neon", GHOST_PALE, collide="None")
    disc = Piece("Disc", "Neon", (70, 200, 230), collide="None", neon_light={"range": 26, "brightness": 2}, transparency=0.35)
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    cz, r_in = 8.6, 6.0
    cbox(dark, (13.0, 6.0, 0.6), at=(0, 0, 0.3), c=0.12, jit=0.03, rng=rng)
    cbox(stone, (10.6, 4.6, 0.56), at=(0, 0, 0.84), c=0.12, jit=0.02, rng=rng)

    def polar(r, a, y=0.0):
        return (math.sin(a) * r, y, cz + math.cos(a) * r)

    # the wheel's rim, with a raised band, spokes' ends (handles) and bronze straps
    for n, r0, r1, yy, p in ((20, r_in, 7.35, 0.75, wheel), (20, 6.45, 6.95, 0.94, bronze)):
        rings = []
        for k in range(n):
            a = k / n * TAU
            rings.append([polar(r, a, y) for r, y in ((r0, -yy + 0.2), (r0, yy - 0.2), (r0 + 0.2, yy), (r1, yy - 0.1), (r1, -yy + 0.1), (r0 + 0.2, -yy))] if p is wheel else [polar(r, a, y) for r, y in ((r0, -yy), (r0, yy), (r1, yy), (r1, -yy))])
        hoop(p, rings)
    for k in range(8):
        a = (k + 0.5) / 8 * TAU
        with put(T(0, 0, cz, rot=(0, math.degrees(a), 0)), wheel, bronze, stone, dark, runes):
            # local +Z points outwards here
            wheel.loft([[(math.cos(b) * r, math.sin(b) * r, z) for b in [(j + 0.5) / 5 * TAU for j in range(5)]] for r, z in ((0.32, 7.1), (0.28, 7.8), (0.54, 8.75), (0.3, 9.25))])
            cbox(bronze, (0.85, 1.95, 1.75), at=(0, 0, 6.75), c=0.14)
    for k in range(8):
        a = k / 8 * TAU
        with put(T(0, 0, cz, rot=(0, math.degrees(a), 0)), stone, dark, runes):
            # a tombstone: shouldered, pointed at the outer end, hugging the rim
            big = k == 0
            h = 1.15 if big else 1.0
            pts = [(-1.25, 5.9), (1.25, 5.9), (1.4, 7.6), (0.92, 8.0 * h), (0, 8.75 * h), (-0.92, 8.0 * h), (-1.4, 7.6)]
            p = stone if k % 2 == 0 else dark
            p.jitter(slab(p, pts, -1.12, 1.12, 0.12), 0.02, rng)
            for s in (-1, 1) if k != 4 else ():
                # a glowing mark on each face: an anchor, or a wave
                y0, y1 = (1.0, 1.2) if s > 0 else (-1.2, -1.0)
                if k % 2 == 0:
                    for i, pts in enumerate((rect(-0.09, 0.09, 6.3, 7.75), rect(-0.4, 0.4, 7.3, 7.46), [(-0.62, 6.75), (-0.5, 6.35), (0.0, 6.12), (0.5, 6.35), (0.62, 6.75), (0.3, 6.5), (0.0, 6.36), (-0.3, 6.5)])):
                        slab(runes, pts, y0 - (0.02 * i if s < 0 else 0), y1 + (0.02 * i if s > 0 else 0))
                else:
                    slab(runes, [(-0.6 + x * 1.2, 6.4 + z * 1.05) for x, z in WAVE_SMALL], y0, y1)
    # the whirlpool: a disc with four arms winding into a bright eye
    lathe(disc, [(r_in + 0.15, -0.12), (r_in + 0.15, 0.12)], at=(0, 0, cz), rot=(90, 0, 0), seg=24)
    steps = 11
    for arm in range(4):
        rings = []
        for k in range(steps + 1):
            t = k / steps
            ang = arm * TAU / 4 - t * 3.6
            rad = 0.55 + t * 5.3
            w = 0.1 + 0.34 * math.sin(t * math.pi) + 0.06 * t
            rings.append([polar(rad + w, ang, -0.2), polar(rad + w, ang, 0.2), polar(rad - w, ang + w / rad * 0.5, 0.2), polar(rad - w, ang + w / rad * 0.5, -0.2)])
        swirl.loft(rings)
    lathe(swirl, [(0.3, -0.34), (0.85, -0.16), (0.85, 0.16), (0.3, 0.34)], at=(0, 0, cz), rot=(90, 0, 0), seg=10)
    for x, y, z, n in ((-5.9, 2.96, 0.3, (0, 1, 0)), (5.4, 2.96, 0.35, (0, 1, 0)), (-4.6, -2.96, 0.3, (0, -1, 0)), (3.4, 1.0, 1.1, (0, 0, 1))):
        barnacles(barn, [((x, y, z), n)], rng, size=0.4, count=2, spread=0.65)
    for a in (2.2, 4.4):
        p = polar(7.34, a, 0.2)
        barnacles(barn, [(p, (math.sin(a), 0, math.cos(a)))], rng, size=0.32, count=2, spread=0.5)
    return [stone, dark, wheel, bronze, runes, swirl, disc, barn]


def crypt_rock(seed):
    """Fallen masonry, slightly sunk: 1 a tumble of blocks under coral, 2 a fallen pier drum, 3 the
    face of a toppled king, half buried."""

    def make():
        rng = rng_for("CryptRock", seed)
        stone = Piece("Rock", "Slate", STONE if seed != 2 else STONE_DARK, collide="Hull")
        carved = Piece("Carved", "Limestone", CARVED, collide="None")
        coral = Piece("Coral", "SmoothPlastic", CORAL_PINK if seed == 1 else CORAL_ORANGE, collide="None")
        barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
        kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
        extra = Piece("Dark", "Basalt", MORTAR, collide="None")

        def block(size, at, rot):
            cbox(stone, size, at=at, rot=rot, c=0.16, jit=0.07, rng=rng)

        if seed == 1:
            block((2.9, 2.2, 1.9), (-0.7, -0.2, 0.6), (6, 10, 18))
            block((2.1, 2.0, 1.6), (1.6, 0.5, 0.45), (-10, -6, -24))
            block((2.0, 1.6, 1.3), (0.0, -0.3, 2.1), (14, -16, 40))
            block((1.2, 1.0, 0.9), (-0.9, 1.75, 0.2), (8, 4, 62))
            # a piece of an arch ring
            with put(T(1.2, -1.5, 0.35, rot=(74, 8, 20)), carved):
                arc = [(1.6 * math.cos(a), 1.6 * math.sin(a)) for a in (0.3, 0.75, 1.2, 1.7)]
                sweep(carved, arc, bar(-0.4, 0.4, -0.4, 0.4, 0.12))
            coral_tree(coral, (-1.6, 0.9, 1.0), 2.4, rng, r=0.28, arms=3, levels=2, spread=0.8, dirn=(-0.3, 0.3, 1))
            barnacles(barn, [((-0.9, 1.0, 0.9), (0.1, 1, 0.2)), ((1.9, 1.5, 0.6), (0.2, 1, 0.2)), ((0.1, -0.3, 2.75), (0, -0.2, 1))], rng, size=0.32, count=3, spread=0.6)
            starfish(coral, (0.9, 1.7, 0.95), 0.46, (0.1, 1, 0.2), 0.4)
        elif seed == 2:
            # a clustered drum on its side, its cut end (shafts and dowel hole) to the front
            with put(T(0.2, -0.3, 0.95, rot=(-80, 0, 28)), stone, carved, barn, extra):
                stone.jitter(stone.loft([_oct(1.2, 0.9, -1.75), _oct(1.35, 1.0, -1.6), _oct(1.35, 1.0, 0.05), _oct(1.25, 0.9, 0.15)]), 0.04, rng)
                stone.jitter(stone.loft([_oct(1.25, 0.9, 0.22), _oct(1.35, 1.0, 0.32), _oct(1.35, 1.0, 1.6), _oct(1.24, 0.92, 1.72)]), 0.03, rng)
                for sx, sy, z0, z1 in ((1, 1, -1.9, 1.95), (-1, 1, -1.2, 1.8), (1, -1, -1.6, 1.5), (-1, -1, -1.85, 1.9)):
                    lathe(carved, [(0.46, z0), (0.46, z1 - 0.5), (0.56, z1 - 0.4), (0.56, z1 - 0.15), (0.42, z1)], at=(sx * 1.2, sy * 1.2, 0), seg=7)
                lathe(carved, [(0.74, 1.6), (0.7, 1.84)], seg=10)
                lathe(extra, [(0.3, 1.7), (0.3, 1.87)], seg=8)
                barnacles(barn, [((-1.38, 0.2, 0.9), (-1, 0, 0)), ((0.3, 1.38, -0.6), (0, 1, 0))], rng, size=0.32, count=3, spread=0.55)
            block((1.6, 1.3, 1.2), (2.0, 0.9, 0.35), (10, -8, 40))
            block((1.0, 1.1, 0.8), (-2.0, 1.3, 0.2), (8, 6, 15))
            coral_tree(coral, (2.75, -1.1, -0.1), 1.9, rng, r=0.28, arms=4, levels=1, spread=0.7, dirn=(0.35, -0.25, 1))
            coral_tree(coral, (-2.5, 0.2, -0.1), 1.6, rng, r=0.24, arms=3, levels=1, spread=0.7, dirn=(-0.4, 0.2, 1))
            for k in range(3):
                strand(kelp, (2.95 - k * 0.2, 0.0 - k * 0.3, -0.1), 2.4 - k * 0.5, rng, width=0.34, curl=0.2, steps=4, side=0.3)
        else:
            with put(T(0.2, 0.0, 0.5, rot=(42, 12, 8), s=1.3), carved, extra, kelp):
                _king(carved, kelp, extra, Matrix.Identity(4))
            block((2.6, 2.0, 1.6), (-1.3, -1.5, 0.4), (8, 12, 30))
            block((1.9, 1.6, 1.4), (1.7, -1.4, 0.35), (-8, 6, -20))
            block((1.1, 0.9, 0.8), (2.2, 1.2, 0.2), (4, 10, 50))
            coral_tree(coral, (-2.2, 0.9, -0.1), 2.0, rng, r=0.26, arms=3, levels=1, spread=0.8)
            barnacles(barn, [((-1.3, -1.4, 1.2), (-0.1, 0.1, 1)), ((1.7, -1.3, 1.05), (0.1, 0.1, 1))], rng, size=0.34, count=4, spread=0.6)
            # (the crown is bronze)
            kelp.material, kelp.color, kelp.name = "CorrodedMetal", VERDIGRIS, "Crown"
        return [stone, carved, coral, barn, kelp, extra]

    return make


# =============================================================================== growing things


def crypt_kelp():
    """A swaying clump of kelp, 5 tall, with air bladders on its stems."""
    rng = rng_for("CryptKelp")
    dark = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    light = Piece("KelpLight", "LeafyGrass", KELP_LIGHT, collide="None")
    pods = Piece("Pods", "SmoothPlastic", (176, 176, 92), collide="None")
    rock = Piece("Rock", "Slate", STONE_DARK, collide="None")
    for i in range(9):
        a = i / 8 * TAU + rng.uniform(-0.2, 0.2)
        r = 0.0 if i == 0 else 0.62 + 0.22 * (i % 2)
        h = 5.0 if i == 0 else (4.3, 2.6, 3.6, 2.2, 4.0, 2.9, 3.3, 2.4)[i - 1]
        p = light if i % 3 == 1 else dark
        lean = (math.cos(a) * 0.9 * (i > 0), math.sin(a) * 0.9 * (i > 0))
        strand(p, (math.cos(a) * r, math.sin(a) * r, -0.1), h, rng, width=0.3, lean=lean, curl=0.3, steps=5, side=a + 1.57, t=0.07)
        if i in (0, 3, 5):
            lathe(pods, [(0.1, -0.16), (0.2, 0.0), (0.1, 0.16)], at=(math.cos(a) * (r + 0.25), math.sin(a) * (r + 0.25), h * 0.42), seg=5)
    for k in range(4):
        a = k * 1.7 + 0.4
        v = rock.ball(rng.uniform(0.3, 0.5), at=(math.cos(a) * 0.75, math.sin(a) * 0.75, 0.08), squash=(1.2, 1, 0.6), subdiv=1)
        rock.jitter(v, 0.05, rng)
    return [dark, light, pods, rock]


def crypt_coral_1():
    """A branching coral on a lump of rock, with a little starfish at its foot."""
    rng = rng_for("CryptCoral", 1)
    coral = Piece("Coral", "SmoothPlastic", CORAL_PINK, collide="None")
    tips = Piece("CoralTips", "SmoothPlastic", (255, 190, 176), collide="None")
    rock = Piece("Rock", "Slate", STONE_DARK, collide="None")
    star = Piece("Starfish", "SmoothPlastic", CORAL_ORANGE, collide="None")

    def grow(p, d, length, r, lvl):
        end = p + d * length
        coral.tube([p - d * r * 0.6, p + d * length * 0.5, end], [r, r * 0.84, r * 0.8], sides=5)
        if lvl == 0:
            lathe(tips, [(r * 0.74, -0.04), (r * 0.94, r * 0.5), (r * 0.5, r * 1.15)], at=end, rot=(0, 0, 0), seg=5)
            return
        u, v = d.orthogonal().normalized(), d.cross(d.orthogonal().normalized())
        a0 = rng.uniform(0, TAU)
        n = 3 if lvl > 1 else 2
        for i in range(n):
            a = a0 + i / n * TAU
            nd = (d + (u * math.cos(a) + v * math.sin(a)) * rng.uniform(0.6, 0.9) + Vector((0, 0, 0.45))).normalized()
            grow(end - d * r * 0.25, nd, length * rng.uniform(0.6, 0.8), r * 0.74, lvl - 1)

    grow(Vector((0, 0, 0.2)), Vector((0.05, 0, 1)), 1.35, 0.4, 2)
    grow(Vector((-0.75, 0.25, 0.1)), Vector((-0.45, 0.2, 1)).normalized(), 0.85, 0.26, 1)
    grow(Vector((0.7, 0.35, 0.1)), Vector((0.5, 0.3, 1)).normalized(), 0.7, 0.24, 1)
    for x, y, r in ((0, 0, 0.95), (0.95, -0.3, 0.5), (-0.85, 0.45, 0.45)):
        rock.jitter(rock.ball(r, at=(x, y, r * 0.22), squash=(1.2, 1.05, 0.62), subdiv=1), 0.06, rng)
    starfish(star, (0.35, 0.95, 0.36), 0.42, (0.1, 0.75, 0.6), 0.5)
    return [coral, tips, rock, star]


def crypt_coral_2():
    """Two sea fans, orange, with lacy ribs, and a purple tube sponge beside them."""
    rng = rng_for("CryptCoral", 2)
    coral = Piece("Coral", "SmoothPlastic", CORAL_ORANGE, collide="None")
    web = Piece("Web", "SmoothPlastic", (250, 188, 120), collide="None")
    rock = Piece("Rock", "Slate", STONE_DARK, collide="None")
    sponge = Piece("Sponge", "SmoothPlastic", (150, 110, 190), collide="None")

    def fan(m, h, n):
        with put(m, coral, web):
            coral.tube([(0, 0, -0.1), (0, 0, h * 0.22)], [0.24, 0.17], sides=5)
            tipsl = []
            for i in range(n):
                a = (i / (n - 1) - 0.5) * 2.1
                ln = h * (0.78 - 0.16 * abs(a)) * rng.uniform(0.92, 1.05)
                base = (0, 0, h * 0.18)
                tip = (math.sin(a) * ln * 1.05, 0, base[2] + math.cos(a) * ln)
                mid = (math.sin(a * 0.75) * ln * 0.55, 0.03, base[2] + math.cos(a * 0.75) * ln * 0.55)
                coral.tube([base, mid, tip], [0.13, 0.1, 0.07], sides=4)
                tipsl.append((mid, tip))
                if 0 < i < n - 1:
                    for s in (-1, 1):
                        b = a + s * 0.3
                        q = (mid[0] + math.sin(b) * ln * 0.34, 0, mid[2] + math.cos(b) * ln * 0.34)
                        coral.tube([mid, q], [0.08, 0.05], sides=4)
            # the lace between the ribs: scalloped webs
            for (m0, t0), (m1, t1) in zip(tipsl, tipsl[1:]):
                base = (0, h * 0.26)
                pts = [base, (m0[0], m0[2]), (t0[0] * 0.86 + m0[0] * 0.14, t0[2] * 0.86 + m0[2] * 0.14), ((m0[0] + m1[0] + t0[0] + t1[0]) / 4, (m0[2] + m1[2] + t0[2] + t1[2]) / 4), (t1[0] * 0.86 + m1[0] * 0.14, t1[2] * 0.86 + m1[2] * 0.14), (m1[0], m1[2])]
                slab(web, pts, -0.035, 0.035)

    fan(T(0, 0, 0.2, rot=(0, 0, 10)), 3.5, 7)
    fan(T(1.0, 0.75, 0.1, rot=(-8, 10, -24)), 2.1, 5)
    for x, y, r in ((0, 0, 0.85), (0.95, 0.7, 0.5), (-0.9, 0.35, 0.5)):
        rock.jitter(rock.ball(r, at=(x, y, r * 0.2), squash=(1.2, 1.0, 0.6), subdiv=1), 0.06, rng)
    for x, y, h, r in ((-0.95, 0.5, 1.3, 0.28), (-1.4, 0.2, 0.9, 0.24), (-0.7, 0.9, 0.75, 0.22)):
        lathe(sponge, [(r * 0.7, -0.1), (r * 0.9, h * 0.5), (r * 1.15, h), (r * 0.75, h + 0.03)], at=(x, y, 0), seg=6, tip=h * 0.6, twist=0.1)
    return [coral, web, rock, sponge]


# =============================================================================== small things


def crypt_bones():
    """A scatter of bones round a skull that is still smiling about something."""
    bone = Piece("Bones", "Limestone", BONE, collide="None")
    dark = Piece("Dark", "Basalt", MORTAR, collide="None")
    skull(bone, dark, T(-0.1, 0.35, 0.5, rot=(8, 12, 24), s=1.05), detail=1, teeth=3)
    # its jaw, lying in front
    bone.tube([(-0.55, 1.1, 0.12), (-0.42, 1.5, 0.1), (0.0, 1.66, 0.1), (0.38, 1.46, 0.1), (0.42, 1.05, 0.12)], [0.09, 0.12, 0.12, 0.12, 0.09], sides=4)
    for x in (-0.22, 0.02, 0.24):
        bone.box((0.12, 0.1, 0.16), at=(x, 1.58, 0.24))
    for a, b, r in (((-1.6, -0.3, 0.12), (0.4, -0.9, 0.14), 0.14), ((0.7, 0.6, 0.1), (1.9, 1.2, 0.1), 0.12), ((1.0, -0.7, 0.1), (1.5, 0.5, 0.14), 0.11), ((-1.9, 0.9, 0.1), (-1.0, 0.5, 0.12), 0.11)):
        bone_stick(bone, a, b, r)
    # half a ribcage, standing like a wrecked boat
    bone.tube([(0.2, -1.5, 0.16), (1.0, -1.35, 0.2), (1.9, -1.0, 0.14)], [0.14, 0.16, 0.12], sides=5)
    for k in range(3):
        t = k / 2
        x, y = 0.35 + 1.4 * t, -1.48 + 0.42 * t
        h = 1.05 - 0.25 * abs(t - 0.4)
        for s in (-1, 1):
            bone.tube([(x, y, 0.18), (x - 0.1, y + s * 0.5, 0.3 + h * 0.4), (x - 0.12, y + s * 0.42, 0.2 + h)], [0.08, 0.075, 0.04], sides=4)
    return [bone, dark]


def crypt_urn():
    """A funerary urn, 3.6 tall: a wave band round its belly, wave handles and a chipped lid."""
    rng = rng_for("CryptUrn")
    stone = Piece("Urn", "Limestone", (150, 162, 160), collide="Hull")
    band = Piece("Bands", "CorrodedMetal", VERDIGRIS, collide="None")
    dark = Piece("Dark", "Slate", STONE_DARK, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    cbox(dark, (2.0, 2.0, 0.44), at=(0, 0, 0.18), c=0.08, jit=0.02, rng=rng)
    lathe(stone, [(0.7, 0.36), (0.72, 0.5), (0.36, 0.72), (0.36, 0.84), (0.8, 1.25), (1.08, 1.75), (1.1, 2.1), (0.86, 2.55), (0.5, 2.8), (0.46, 3.05), (0.66, 3.2), (0.64, 3.32)], seg=12)
    lathe(band, [(1.06, 1.62), (1.13, 1.66), (1.13, 1.74), (1.06, 1.78)], seg=12)
    lathe(band, [(1.0, 2.2), (1.09, 2.22), (1.05, 2.32), (0.95, 2.36)], seg=12)
    n = 7
    for k in range(n):
        a = k / n * TAU
        with put(T(rot=(0, 0, math.degrees(a))), band):
            slab(band, [(-0.4 + x * 0.78, 1.8 + z * 0.4) for x, z in WAVE_SMALL], 1.0, 1.13)
    # the lid, sitting a little askew, with a bite out of it
    with put(T(0.05, 0.0, 3.26, rot=(7, -6, 0)), stone, band):
        lathe(stone, [(0.7, 0.02), (0.74, 0.14), (0.5, 0.32), (0.18, 0.44)], seg=12, tip=0.46)
        lathe(band, [(0.14, 0.38), (0.22, 0.56), (0.12, 0.74)], seg=6, tip=0.84)
    for s in (-1, 1):
        band.tube([(s * 0.62, 0, 2.68), (s * 1.02, 0, 3.0), (s * 1.4, 0, 2.75), (s * 1.36, 0, 2.3), (s * 1.02, 0, 2.02)], [0.1, 0.12, 0.13, 0.12, 0.1], sides=5)
    barnacles(barn, [((0.5, 0.86, 1.36), (0.5, 0.8, -0.4)), ((-0.75, 0.7, 0.42), (-0.2, 0.2, 1))], rng, size=0.2, count=3, spread=0.36)
    for a, ln in ((1.9, 1.6), (2.25, 1.0)):
        ps = [(0.5, 2.82), (0.9, 2.56), (1.14, 2.12), (1.14, 1.8), (1.0, 1.45)][: 3 + int(ln > 1.2) * 2]
        ribbon(kelp, [(math.cos(a) * (r + 0.05), math.sin(a) * (r + 0.05), z) for r, z in ps], [0.16, 0.2, 0.22, 0.18, 0.1][: len(ps)], (-math.sin(a), math.cos(a), 0), 0.06)
    return [stone, band, dark, barn, kelp]


def crypt_shells():
    """Tiny ground clutter: a scallop, a conch, a cockle, a starfish and some pebbles."""
    rng = rng_for("CryptShells")
    pale = Piece("Shells", "SmoothPlastic", (240, 222, 200), collide="None")
    pink = Piece("ShellsPink", "SmoothPlastic", (236, 168, 158), collide="None")
    star = Piece("Starfish", "SmoothPlastic", CORAL_ORANGE, collide="None")
    stone = Piece("Pebbles", "Pebble", (118, 128, 132), collide="None")

    def scallop(piece, m, r, n=7):
        """A fan shell: ridged, hinge at the origin, opening along +Y, domed up."""
        with put(m, piece):
            bottom, top = [(0, -0.06 * r, 0)], []
            for i in range(n * 2 + 1):
                a = (i / (n * 2) - 0.5) * 2.3
                rr = r * (1.0 if i % 2 else 0.9) * (1 - 0.1 * abs(a))
                bottom.append((math.sin(a) * rr, math.cos(a) * rr, 0))
            for x, y, _ in bottom[1:]:
                top.append((x * 0.55, y * 0.55, r * 0.32))
            base = [piece.bm.verts.new(p) for p in bottom]
            mid = [piece.bm.verts.new((x * 1.0, y * 1.0, 0.05 * r)) for x, y, _ in bottom[1:]]
            hi = [piece.bm.verts.new(p) for p in top]
            hinge = piece.bm.verts.new((0, 0.02 * r, r * 0.14))
            f = piece.bm.faces.new
            f(list(reversed(base)))
            for i in range(1, len(base) - 1):
                f((base[i], base[i + 1], mid[i], mid[i - 1]))
                f((mid[i - 1], mid[i], hi[i], hi[i - 1]))
                f((hi[i - 1], hi[i], hinge))
            f((base[0], base[1], mid[0], hi[0], hinge))
            f((base[-1], base[0], hinge, hi[-1], mid[-1]))

    scallop(pink, T(0.55, 0.3, 0.04, rot=(10, 0, -30)), 0.6)
    scallop(pale, T(-0.9, -0.5, 0.04, rot=(6, 4, 130)), 0.42, n=5)
    # the conch: a spiral of shrinking whorls lying on its side
    with put(T(-0.45, 0.6, 0.24, rot=(0, 78, 35)), pale, pink):
        lathe(pale, [(0.06, -0.62), (0.2, -0.3), (0.34, -0.02), (0.22, 0.06), (0.26, 0.16), (0.15, 0.24), (0.18, 0.31), (0.08, 0.38)], seg=7, tip=0.56, twist=0.25)
        pink.loft([[(0.1, -0.1, -0.55), (0.26, -0.16, -0.2), (0.34, 0.0, 0.02), (0.22, 0.14, -0.2)], [(0.2, -0.12, -0.5), (0.4, -0.16, -0.2), (0.44, 0.02, 0.0), (0.34, 0.16, -0.22)]])
    starfish(star, (0.1, -0.75, 0.05), 0.48, spin=0.3)
    for _ in range(7):
        a, r = rng.uniform(0, TAU), rng.uniform(0.5, 1.4)
        stone.jitter(stone.ball(rng.uniform(0.1, 0.2), at=(math.cos(a) * r, math.sin(a) * r, 0.04), squash=(1.2, 1, 0.65), subdiv=0), 0.02, rng)
    return [pale, pink, star, stone]


# =============================================================================== hanging things


def _hang_bar(piece, half, y=0.6, z=-0.35):
    """A bar on two brackets, holding things clear of the wall's string course."""
    piece.tube([(-half, y, z), (half, y, z)], [0.13, 0.13], sides=6)
    for s in (-1, 1):
        x = s * (half - 0.35)
        piece.box((0.5, 0.16, 0.9), at=(x, 0.04, z - 0.05))
        piece.tube([(x, 0.0, z), (x, y + 0.05, z)], [0.16, 0.14], sides=5)
        piece.tube([(x, 0.08, z - 0.4), (x, y * 0.8, z - 0.06)], [0.09, 0.08], sides=4)
        lathe(piece, [(0.2, -0.12), (0.24, 0.06)], at=(s * half, y, z), rot=(0, 90 * s, 0), seg=6, tip=0.28)


def crypt_chains():
    """Chains for the inside top of a wall: hangs 8 down, sticks out 1. One ends in a hook, one in a
    manacle with a hand still in it, waving."""
    iron = Piece("Iron", "CorrodedMetal", RUST, collide="None")
    dark = Piece("IronDark", "Metal", IRON, collide="None")
    bone = Piece("Bones", "Limestone", BONE, collide="None")
    _hang_bar(dark, 2.2)
    for x, ln in ((-1.5, 7.0), (0.1, 4.6), (1.45, 5.6)):
        torus(dark, 0.26, 0.07, at=(x, 0.6, -0.36), rot=(0, 90, 0), seg=8, sides=4)
        link_chain(iron, [(x, 0.6, -0.5), (x, 0.6, -0.5 - ln + 0.6)], size=0.5, thick=0.105, seg=6, sides=3)
    # a hook
    z = -0.5 - 7.0 + 0.5
    dark.tube([(-1.5, 0.6, z + 0.35), (-1.5, 0.6, z), (-1.2, 0.6, z - 0.42), (-1.5, 0.6, z - 0.8), (-1.88, 0.6, z - 0.55), (-1.94, 0.6, z - 0.2)], [0.1, 0.12, 0.13, 0.13, 0.1, 0.03], sides=5)
    # an empty manacle, and one that isn't
    for x, zz in ((0.1, -0.5 - 4.6 + 0.2), (1.45, -0.5 - 5.6 + 0.2)):
        torus(dark, 0.36, 0.11, at=(x, 0.6, zz), rot=(78, 0, 20), seg=8, sides=4, squash=(1.0, 1.0))
    x, zz = 1.45, -0.5 - 5.6 + 0.2
    bone.tube([(x, 0.6, zz - 0.75), (x + 0.03, 0.62, zz), (x + 0.05, 0.62, zz + 0.5)], [0.14, 0.1, 0.13], sides=5)
    bone.loft([[(x - 0.14, 0.52, zz + 0.45), (x + 0.2, 0.52, zz + 0.45), (x + 0.2, 0.7, zz + 0.45), (x - 0.14, 0.7, zz + 0.45)], [(x - 0.22, 0.52, zz + 0.8), (x + 0.3, 0.52, zz + 0.8), (x + 0.3, 0.7, zz + 0.8), (x - 0.22, 0.7, zz + 0.8)]])
    for k, dx in enumerate((-0.22, -0.03, 0.15, 0.31)):
        bone.tube([(x + dx, 0.61, zz + 0.76), (x + dx * 1.5, 0.64, zz + 1.1), (x + dx * 1.7, 0.78, zz + 1.36)], [0.075, 0.07, 0.05], sides=4)
    bone.tube([(x - 0.16, 0.61, zz + 0.55), (x - 0.42, 0.66, zz + 0.78), (x - 0.5, 0.7, zz + 1.0)], [0.08, 0.07, 0.05], sides=4)
    return [iron, dark, bone]


def crypt_weeds():
    """Hanging kelp for the inside top of a wall: hangs 8 down, sticks out 1."""
    rng = rng_for("CryptWeeds")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    light = Piece("KelpLight", "LeafyGrass", KELP_LIGHT, collide="None")
    pods = Piece("Pods", "SmoothPlastic", (176, 176, 92), collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    rope = Piece("Net", "Fabric", (126, 112, 88), collide="None")
    # a rotten length of net the weed grows through
    rope.tube([(-2.3, 0.06, -0.2), (-1.1, 0.5, -0.45), (0.2, 0.55, -0.5), (1.3, 0.5, -0.42), (2.3, 0.06, -0.2)], [0.12] * 5, sides=5)
    for s in (-1, 1):
        lathe(rope, [(0.3, 0.0), (0.3, 0.14), (0.16, 0.26)], at=(s * 2.3, -0.02, -0.2), rot=(-90, 0, 0), seg=6)
    for i in range(9):
        x = -1.9 + i * 0.475
        ln = (3.4, 5.6, 7.7, 4.6, 6.6, 5.2, 7.2, 3.8, 2.6)[i]
        p = light if i in (1, 4, 7) else kelp
        y = 0.52 + (0.12 if i % 2 else -0.04)
        ph = rng.uniform(0, TAU)
        steps = 6
        pts = [(x + (math.sin(ph + k / steps * 5) - math.sin(ph)) * 0.22, y + 0.1 * math.sin(ph + k), -0.4 - ln * k / steps) for k in range(steps + 1)]
        ws = [0.34 * (1.2 if k % 2 else 0.85) * (1 - 0.45 * k / steps) * (0.7 if k == 0 else 1) for k in range(steps + 1)]
        ribbon(p, pts, ws, (1, 0.25 * (1 if i % 2 else -1), 0), 0.08)
        if i % 3 == 2:
            for k in (2, 4):
                lathe(pods, [(0.09, -0.17), (0.18, 0.0), (0.09, 0.17)], at=(pts[k][0] + 0.2, pts[k][1] + 0.1, pts[k][2]), seg=5)
    barnacles(barn, [((-2.3, 0.22, -0.2), (0, 1, 0)), ((0.2, 0.62, -0.5), (0, 1, 0.2))], rng, size=0.2, count=3, spread=0.3)
    return [kelp, light, pods, barn, rope]


def crypt_banner():
    """The Admiral's flag, 4 wide and 8 tall, tattered: crossed anchors over a grinning crab. Origin at
    the top centre against the wall."""
    cloth = Piece("Cloth", "Fabric", (34, 52, 82), collide="None")
    edge = Piece("Trim", "Fabric", (196, 160, 80), collide="None")
    crab = Piece("Crab", "Fabric", (206, 74, 62), collide="None")
    pale = Piece("Anchors", "Fabric", (222, 218, 200), collide="None")
    ink = Piece("Ink", "Fabric", (18, 24, 36), collide="None")
    pole = Piece("Pole", "CorrodedMetal", VERDIGRIS, collide="None")
    _hang_bar(pole, 2.5, y=0.62, z=-0.3)
    y0, y1 = 0.54, 0.7
    # the cloth: a torn lower edge, a notch up one side
    outline = [(-2.0, -0.25), (2.0, -0.25), (2.0, -4.9), (1.72, -5.15), (2.0, -5.5), (1.96, -7.2), (1.5, -6.6), (1.1, -7.9), (0.6, -6.9), (0.1, -7.5), (-0.4, -6.7), (-0.9, -8.0), (-1.4, -6.9), (-1.8, -7.5), (-2.0, -6.2)]
    slab(cloth, outline, y0, y1)
    for x in (-1.6, -0.8, 0, 0.8, 1.6):  # loops over the pole
        cloth.box((0.34, 0.36, 0.5), at=(x, 0.62, -0.3))
    for pts in (rect(-1.86, 1.86, -0.86, -0.7), rect(-1.86, -1.7, -6.0, -0.86), rect(1.7, 1.86, -4.8, -0.86)):
        slab(edge, pts, y0 + 0.03, y1 + 0.05)
    # crossed anchors
    for s in (-1, 1):
        d = y1 + (0.05 if s < 0 else 0.1)
        with put(T(0, 0, -2.35, rot=(0, s * 38, 0)), pale):
            slab(pale, rect(-0.11, 0.11, -1.2, 0.95), 0.6, d)
            slab(pale, rect(-0.46, 0.46, 0.55, 0.74), 0.6, d + 0.02)
            slab(pale, [(-0.95, -0.55), (-0.8, -1.05), (0, -1.42), (0.8, -1.05), (0.95, -0.55), (0.5, -0.92), (0, -1.12), (-0.5, -0.92)], 0.6, d - 0.02)
            torus(pale, 0.2, 0.07, at=(0, d - 0.04, 1.12), rot=(90, 0, 0), seg=7, sides=3)
    # the crab: shell, eyes on stalks, claws up, a big grin
    cz = -4.75
    slab(crab, [(-1.0, cz + 0.1), (-0.65, cz + 0.55), (0.65, cz + 0.55), (1.0, cz + 0.1), (0.72, cz - 0.5), (0.3, cz - 0.68), (-0.3, cz - 0.68), (-0.72, cz - 0.5)], 0.6, 0.8)
    for s in (-1, 1):
        slab(crab, [(s * x, cz + z) for x, z in ((0.75, 0.35), (1.15, 0.5), (1.3, 0.85), (1.15, 0.95), (0.95, 0.62), (0.62, 0.48))], 0.6, 0.78)
        slab(crab, [(s * x, cz + z) for x, z in ((0.86, 0.85), (0.82, 1.3), (1.1, 1.62), (1.2, 1.2), (1.34, 1.62), (1.62, 1.3), (1.5, 0.88), (1.15, 0.72))], 0.6, 0.82)
        for k in range(3):
            slab(crab, [(s * x, cz + z) for x, z in ((0.7, -0.1 - 0.17 * k), (1.15 - 0.1 * k, -0.2 - 0.25 * k), (1.35 - 0.16 * k, -0.62 - 0.22 * k), (1.22 - 0.16 * k, -0.64 - 0.22 * k), (1.02 - 0.1 * k, -0.34 - 0.25 * k), (0.62, -0.3 - 0.15 * k))], 0.6, 0.72 + 0.018 * k)
        slab(crab, rect(s * 0.32 - 0.07, s * 0.32 + 0.07, cz + 0.5, cz + 0.85), 0.6, 0.78)
        slab(pale, ngon(0.24, 7, s * 0.32, cz + 0.95), 0.6, 0.83)
        slab(ink, ngon(0.11, 5, s * 0.28, cz + 0.97), 0.7, 0.87)
    slab(ink, [(-0.66, cz - 0.04), (0.66, cz - 0.04), (0.5, cz - 0.36), (0.2, cz - 0.5), (-0.2, cz - 0.5), (-0.5, cz - 0.36)], 0.7, 0.84)
    for x in (-0.42, -0.14, 0.14, 0.42):
        slab(pale, [(x - 0.11, cz - 0.06), (x + 0.11, cz - 0.06), (x + 0.09, cz - 0.26), (x - 0.09, cz - 0.26)], 0.7, 0.88)
    return [cloth, edge, crab, pale, ink, pole]


# =============================================================================== candles


def _candle(wax, flame, core, x, y, z, r, h, rng, s=0.5):
    """A melted candle with drips, a pool at its foot and a ghost flame."""
    lathe(wax, [(r * 1.5, z), (r * 1.25, z + 0.06), (r, z + 0.18), (r * 0.94, z + h), (r * 0.6, z + h - 0.02)], at=(x, y, 0), seg=6, tip=z + h - 0.1)
    for k in range(1):
        a = rng.uniform(0, TAU)
        ln = h * rng.uniform(0.3, 0.55)
        wax.tube([(x + math.cos(a) * r * 0.9, y + math.sin(a) * r * 0.9, z + h + 0.02), (x + math.cos(a) * r * 1.02, y + math.sin(a) * r * 1.02, z + h - ln)], [r * 0.2, r * 0.34], sides=4)
    ghost_flame(flame, core, (x, y, z + h - 0.06), s=s, licks=0, seg=5)


def crypt_candles():
    """A cluster of melted candles on and round a skull. Ghost flames, no light of their own."""
    rng = rng_for("CryptCandles")
    wax = Piece("Wax", "SmoothPlastic", (214, 220, 206), collide="None")
    bone = Piece("Skull", "Limestone", BONE, collide="None")
    dark = Piece("Dark", "Basalt", MORTAR, collide="None")
    flame = Piece("Flame", "Neon", GHOST, collide="None", transparency=0.2)
    dark.jitter(dark.cyl(1.5, 1.35, 0.24, at=(0, 0, -0.05), segments=9), 0.05, rng)
    skull(bone, dark, T(0.05, 0.42, 0.66, rot=(0, 0, -8), s=0.95), teeth=3)
    _candle(wax, flame, None, 0.05, 0.34, 1.02, 0.22, 0.7, rng, 0.42)
    for x, y, r, h in ((-0.62, -0.25, 0.28, 1.9), (0.55, -0.45, 0.25, 1.35), (-0.95, 0.45, 0.22, 0.75), (0.95, 0.3, 0.24, 0.95)):
        _candle(wax, flame, None, x, y, 0.16, r, h, rng, 0.46)
    return [wax, bone, dark, flame]


def crypt_candelabra():
    """A standing bronze candelabrum, 7 tall, its stem an upturned anchor; one light."""
    rng = rng_for("CryptCandelabra")
    bronze = Piece("Bronze", "CorrodedMetal", VERDIGRIS, collide="None")
    pale = Piece("Relief", "CorrodedMetal", (126, 178, 154), collide="None")
    wax = Piece("Wax", "SmoothPlastic", (214, 220, 206), collide="None")
    flame = Piece("Flame", "Neon", GHOST, collide="None", neon_light={"range": 16, "brightness": 1.1}, transparency=0.2)
    core = Piece("FlameCore", "Neon", GHOST_PALE, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    # three wave feet
    for k in range(3):
        with put(T(rot=(0, 0, 120 * k + 30)), bronze, pale):
            bronze.tube([(0.1, 0, 0.75), (0.6, 0, 0.62), (1.05, 0, 0.2), (1.35, 0, 0.12), (1.5, 0, 0.36), (1.3, 0, 0.5)], [0.22, 0.2, 0.18, 0.16, 0.12, 0.06], sides=5)
            lathe(pale, [(0.2, -0.06), (0.22, 0.04)], at=(1.2, 0, 0.0), seg=6)
    lathe(bronze, [(0.42, 0.45), (0.5, 0.7), (0.34, 0.95), (0.2, 1.15), (0.16, 1.7), (0.3, 1.9), (0.32, 2.05), (0.17, 2.25), (0.14, 4.0), (0.32, 4.25), (0.34, 4.45), (0.16, 4.7), (0.14, 5.3)], seg=8)
    # the anchor's arms curving up, two each way, and crosspieces
    for a0 in (0, 90):
        with put(T(rot=(0, 0, a0 + 20)), bronze, pale):
            for s in (-1, 1):
                r, z1 = (1.75, 5.15) if a0 == 0 else (1.3, 5.6)
                bronze.tube([(0, 0, 4.0 if a0 == 0 else 4.5), (s * r * 0.5, 0, 4.0 if a0 == 0 else 4.6), (s * r * 0.92, 0, 4.4 if a0 == 0 else 4.9), (s * r, 0, z1)], [0.14, 0.13, 0.12, 0.1], sides=5)
                lathe(pale, [(0.12, z1 - 0.12), (0.42, z1 + 0.1), (0.3, z1 + 0.12)], at=(s * r, 0, 0), seg=7)
                pale.loft([[(s * r * 0.96, -0.08, z1 - 0.25), (s * (r + 0.32), -0.08, z1 - 0.42), (s * r * 0.9, -0.08, z1 - 0.75)], [(s * r * 0.96, 0.08, z1 - 0.25), (s * (r + 0.32), 0.08, z1 - 0.42), (s * r * 0.9, 0.08, z1 - 0.75)]])
    lathe(pale, [(0.12, 5.2), (0.46, 5.4), (0.48, 5.52), (0.34, 5.46)], seg=8)
    for a0, r, z1 in ((0, 1.75, 5.15), (90, 1.3, 5.6)):
        for s in (-1, 1):
            a = math.radians(a0 + 20)
            _candle(wax, flame, None, s * r * math.cos(a), s * r * math.sin(a), z1 + 0.06, 0.2, rng.uniform(0.45, 0.75), rng, 0.42)
    _candle(wax, flame, core, 0, 0, 5.42, 0.24, 0.8, rng, 0.52)
    barnacles(barn, [((0.08, 0.2, 3.0), (0.2, 1, 0))], rng, size=0.16, count=2, spread=0.24)
    return [bronze, pale, wax, flame, core, barn]


# =============================================================================== graves and treasure


def crypt_tombstone_1():
    """A pointed headstone, 5 tall, leaning: a skull in a lancet, an anchor scratched under it."""
    rng = rng_for("CryptTombstone", 1)
    stone = Piece("Stone", "Slate", STONE, collide="Box")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    dark = Piece("Dark", "Basalt", MORTAR, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    with put(T(0, 0, 0, rot=(-5, 4, 0)), stone, carved, dark, barn, kelp):
        out = [(-1.5, -0.5)] + lancet(1.5, 2.9, 2.5, 4) + [(1.5, -0.5)]
        stone.jitter(slab(stone, out, -0.42, 0.42, 0.12), 0.02, rng)
        sweep(carved, [(-1.16, 0.9)] + lancet(1.16, 2.9, 2.1, 3) + [(1.16, 0.9)], bar(-0.12, 0.14, 0.2, 0.56, 0.06))
        relief_skull(carved, dark, T(0, 0.42, 3.1, s=1.15), y0=-0.15, depth=0.3)
        for i, pts in enumerate((rect(-0.09, 0.09, 0.95, 2.15), rect(-0.42, 0.42, 1.8, 1.96), [(-0.75, 1.4), (-0.6, 0.98), (0.0, 0.72), (0.6, 0.98), (0.75, 1.4), (0.36, 1.1), (0.0, 0.96), (-0.36, 1.1)])):
            slab(carved, pts, 0.3, 0.5 + 0.02 * i)
        # cracks, and a lump of weed over the shoulder
        for pts in ([(1.5, 2.2), (1.0, 2.05), (0.98, 1.98), (1.5, 2.05)], [(-1.5, 1.2), (-0.95, 0.75), (-1.0, 0.68), (-1.5, 1.02)]):
            slab(dark, pts, 0.2, 0.45)
        drape(kelp, 1.05, 0.44, 4.2, 1.9, rng, width=0.26, out=0.12)
        drape(kelp, 1.3, 0.44, 3.8, 1.1, rng, width=0.2, out=0.12)
        barnacles(barn, [((-1.05, 0.42, 0.45), (0, 1, 0)), ((1.1, 0.42, 0.9), (0, 1, 0))], rng, size=0.22, count=3, spread=0.36)
    stone.jitter(cbox(stone, (3.6, 1.7, 0.8), at=(0, 0, 0.14), c=0.12), 0.04, rng)
    barnacles(barn, [((0.9, 0.86, 0.2), (0, 1, 0.2))], rng, size=0.24, count=3, spread=0.4)
    return [stone, carved, dark, barn, kelp]


def crypt_tombstone_2():
    """A ship's-wheel cross on a stepped base, 5.4 tall, sinking sideways."""
    rng = rng_for("CryptTombstone", 2)
    stone = Piece("Stone", "Slate", STONE_DARK, collide="Box")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    bronze = Piece("Bronze", "CorrodedMetal", VERDIGRIS, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    with put(T(0, 0, -0.1, rot=(3, -7, 8)), stone, carved, bronze, barn, kelp):
        stone.jitter(cbox(stone, (3.4, 2.2, 0.8), at=(0, 0, 0.2), c=0.12), 0.03, rng)
        stone.jitter(cbox(stone, (2.4, 1.6, 0.7), at=(0, 0, 0.85), c=0.12), 0.03, rng)
        slab(carved, [(-0.62, 1.1), (0.62, 1.1), (0.42, 2.5), (0.42, 4.4), (-0.42, 4.4), (-0.42, 2.5)], -0.32, 0.32, 0.1)
        # the wheel: rim, eight handles, hub
        c = 4.0
        for r0, r1, yy, p, n in ((0.95, 1.4, 0.36, carved, 12),):
            hoop(p, [[(math.sin(k / n * TAU) * r, y, c + math.cos(k / n * TAU) * r) for k in range(n)] for r, y in ((r0, -yy), (r0, yy), (r1, yy), (r1, -yy))])
        for k in range(8):
            with put(T(0, 0, c, rot=(0, 45 * k + 22.5, 0)), carved):
                carved.loft([[(sx * r, sy * r * 0.8, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for r, z in ((0.14, 0.2), (0.14, 1.5), (0.24, 1.8), (0.12, 2.06))])
        for s in (-1, 1):
            lathe(bronze, [(0.5, 0.28), (0.46, 0.46), (0.2, 0.56)], at=(0, 0, c), rot=(-90 * s, 0, 0), seg=8)
        slab(bronze, rect(-0.36, 0.36, 1.5, 2.3), 0.2, 0.4)
        waves(carved, -0.3, 0.3, 1.66, 0.4, 0.3, 0.44, 1, shape=WAVE_SMALL)
        barnacles(barn, [((0.9, 0.8, 1.0), (0, 1, 0.2)), ((-1.2, 1.1, 0.3), (0, 1, 0.2)), ((-0.9, 0.36, 3.2), (0, 1, 0))], rng, size=0.24, count=3, spread=0.36)
        drape(kelp, -1.0, 0.4, 4.6, 2.0, rng, width=0.24, out=0.12)
        drape(kelp, -0.72, 0.4, 4.9, 1.2, rng, width=0.2, out=0.12)
    return [stone, carved, bronze, barn, kelp]


def crypt_treasure():
    """Sunken treasure: an open chest up to its waist in coins, goblets, a crown and big gems."""
    rng = rng_for("CryptTreasure")
    gold = Piece("Gold", "Metal", GOLD, collide="Hull", variant="Gold")
    coins = Piece("Coins", "Metal", (250, 208, 96), collide="None", variant="Gold")
    wood = Piece("Wood", "WoodPlanks", (104, 76, 58), collide="None")
    iron = Piece("Iron", "CorrodedMetal", VERDIGRIS, collide="None")
    red = Piece("Rubies", "Glass", (220, 50, 80), collide="None")
    blue = Piece("Sapphires", "Glass", DEEP, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")

    def height(x, y):
        """The heap's surface (two overlapping mounds)."""
        a = 1.15 * max(0.0, 1 - (x / 2.9) ** 2 - ((y - 0.1) / 2.0) ** 2)
        b = 1.9 * max(0.0, 1 - ((x + 0.5) / 1.8) ** 2 - ((y + 0.5) / 1.4) ** 2)
        return max(a, b)

    n, rows = 14, 5
    rings = []
    for i in range(rows):
        t = 1 - i / rows
        ring = []
        for k in range(n):
            a = k / n * TAU
            x, y = math.cos(a) * 2.9 * t, math.sin(a) * 2.0 * t + 0.05
            ring.append((x, y, (height(x, y) if i else -0.12) + (rng.uniform(-0.05, 0.05) if i else 0)))
        rings.append(ring)
    gold.loft(rings, tip=(-0.2, -0.2, 1.75))
    for k in range(20):
        a, r = rng.uniform(0, TAU), math.sqrt(rng.uniform(0.02, 1.0))
        x, y = math.cos(a) * 2.75 * r, math.sin(a) * 1.9 * r
        coin(coins, (x, y, height(x, y) + 0.02), 0.34, rng, tilt=32, seg=6, t=0.09)
    for x, y in ((3.3, 0.6), (-3.1, 0.9), (1.8, 2.2), (-1.6, 2.3)):
        coin(coins, (x, y, 0.02), 0.34, rng, tilt=6, seg=6, t=0.09)
    # the chest, tipped back in the heap with its lid thrown open
    with put(T(-0.3, -0.35, 1.25, rot=(16, -9, 10), s=1.15), wood, iron, coins):
        cbox(wood, (2.5, 1.5, 1.2), at=(0, 0, 0.3), c=0.04)
        for x in (-1.0, 0, 1.0):
            cbox(iron, (0.24, 1.62, 1.32), at=(x, 0, 0.3), c=0.05)
        for y in (-0.72, 0.72):
            iron.box((2.62, 0.2, 0.18), at=(0, y, 0.92))
        for x in (-1.22, 1.22):
            iron.box((0.2, 1.4, 0.16), at=(x, 0, 0.89))
        iron.box((0.46, 0.16, 0.5), at=(0, 0.84, 0.62))
        # coins heaped in it
        lathe(coins, [(1.05, 0.8), (0.75, 1.1)], seg=9, squash=(1.0, 0.6), tip=1.28)
        with put(T(0, -0.74, 0.98, rot=(104, 0, 0)), wood, iron):
            arc = [(0.74 * math.cos(a) + 0.0, 0.6 * math.sin(a)) for a in [k / 6 * math.pi for k in range(7)]]
            wood.loft([[(x, 0.76 + y, z) for y, z in arc] for x in (-1.2, 1.2)])
            for x in (-1.0, 0, 1.0):
                iron.loft([[(x + dx, 0.75 + y * 1.1, z * 1.12 - 0.03) for y, z in arc] for dx in (-0.12, 0.12)])

    def goblet(m, s=1.0):
        with put(m @ Matrix.Scale(s, 4), coins):
            lathe(coins, [(0.34, 0), (0.3, 0.08), (0.09, 0.2), (0.1, 0.5), (0.32, 0.66), (0.4, 1.1), (0.34, 1.1)], seg=7, tip=0.75)

    goblet(T(1.5, 0.75, 0.6, rot=(-10, 8, 0)))
    goblet(T(-1.9, 1.2, 0.6, rot=(-30, -68, 20)), 0.95)
    # a crown on the slope
    with put(T(1.45, -0.35, 0.95, rot=(-14, 16, 0)), coins, blue):
        hoop(coins, [[(x, y, z) for x, y in ngon(r, 10)] for r, z in ((0.62, 0.0), (0.66, 0.4), (0.56, 0.4), (0.54, 0.0))])
        for k in range(5):
            a = k / 5 * TAU
            with put(T(rot=(0, 0, math.degrees(a))), coins, blue):
                coins.loft([[(-0.2, 0.52, 0.34), (0.2, 0.52, 0.34), (0.2, 0.66, 0.34), (-0.2, 0.66, 0.34)]], tip=(0, 0.64, 0.86))
                lathe(blue, [(0.09, 0.6), (0.06, 0.7)], at=(0, 0, 0.2), rot=(-90, 0, 0), seg=5)
    for p, x, y, r in ((red, 0.6, 1.2, 0.34), (blue, -0.9, 1.45, 0.3), (blue, 2.3, 0.2, 0.28), (red, -2.4, 0.1, 0.26)):
        lathe(p, [(r * 0.5, -r * 0.5), (r, r * 0.2), (r * 0.62, r * 0.62)], at=(x, y, height(x, y) + r * 0.3), rot=(rng.uniform(-30, 30), rng.uniform(-30, 30), 0), seg=6)
    barnacles(barn, [((0.75, 0.55, 1.45), (0, 1, 0.2))], rng, size=0.17, count=3, spread=0.25)
    return [gold, coins, wood, iron, red, blue, barn]


# =============================================================================== set pieces


def crypt_sarcophagus():
    """A stone coffin, 9 long (along X), its lid slid ajar over a glint of gold. The effigy is a sea
    captain with his boots up and a crab asleep on his belly. The body is hollow."""
    rng = rng_for("CryptSarcophagus")
    stone = Piece("Stone", "Slate", STONE, collide="Box")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="None")
    marble = Piece("Effigy", "Marble", MARBLE, collide="None")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    gold = Piece("Gold", "Metal", (250, 208, 96), collide="None", variant="Gold")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    black = Piece("Dark", "Basalt", MORTAR, collide="None")

    def rr(hx, hy, z):
        return [(-hx, -hy, z), (hx, -hy, z), (hx, hy, z), (-hx, hy, z)]

    stone.jitter(cbox(stone, (9.0, 4.7, 0.6), at=(0, 0, 0.24), c=0.1), 0.02, rng)
    carved.loft([rr(4.25, 2.1, 0.5), rr(4.25, 2.1, 0.74), rr(4.05, 1.9, 0.95)])
    # the hollow body
    hoop(dark, [rr(4.0, 1.85, 0.9), rr(4.0, 1.85, 2.9), rr(3.6, 1.6, 2.9), rr(3.6, 1.6, 0.9)])
    black.box((7.3, 3.3, 1.0), at=(0, 0, 1.2))
    hoop(carved, [rr(4.05, 1.9, 2.72), rr(4.3, 2.12, 2.95), rr(4.3, 2.12, 3.2), rr(3.56, 1.56, 3.2), rr(3.56, 1.56, 2.72)])
    for sx in (-1, 1):
        for sy in (-1, 1):
            lathe(carved, [(0.42, 0.75), (0.27, 1.15), (0.27, 2.8)], at=(sx * 3.95, sy * 1.82, 0), seg=4, spin=TAU / 8)

    # three pointed panels on the front: skull, anchor, skull; plainer ones behind
    for i, x in enumerate((-2.4, 0.0, 2.4)):
        path = [(x - 0.82, 1.05)] + [(x + px, pz) for px, pz in lancet(0.82, 1.75, 1.2, 2)] + [(x + 0.82, 1.05)]
        sweep(carved, path, bar(-0.1, 0.13, 1.7, 2.0, 0.05))
        if i == 1:
            for k, pts in enumerate((rect(x - 0.08, x + 0.08, 1.1, 2.3), rect(x - 0.36, x + 0.36, 1.95, 2.1), [(x - 0.55, 1.5), (x - 0.45, 1.2), (x, 1.0), (x + 0.45, 1.2), (x + 0.55, 1.5), (x + 0.25, 1.28), (x, 1.18), (x - 0.25, 1.28)])):
                slab(carved, pts, 1.7, 1.93 + 0.02 * k)
        else:
            relief_skull(carved, black, T(x, 1.82, 1.68, s=0.82), y0=-0.15, depth=0.24, teeth=0)
        slab(carved, [(x - 0.8, 1.15), (x + 0.8, 1.15), (x + 0.8, 1.9), (x, 2.5), (x - 0.8, 1.9)], -1.96, -1.7)
    for s in (-1, 1):
        with put(T(rot=(0, 0, 90 * s)), carved):
            waves(carved, -1.0, 1.0, 1.3, 0.95, 3.9, 4.12, 1, shape=WAVE_SMALL)
    # gold showing in the gap
    lathe(gold, [(1.0, 1.6), (0.85, 2.5), (0.4, 2.9)], at=(0.0, 0.7, 0), seg=8, squash=(3.3, 0.85), tip=3.0)
    for k in range(2):
        coin(gold, (-1.2 + k * 1.9, rng.uniform(1.0, 1.3), 2.72 + 0.1 * math.sin(k * 1.7)), 0.26, rng, tilt=40, seg=6, t=0.07)
    coin(gold, (2.5, 2.5, 0.02), 0.26, rng, tilt=8, seg=6, t=0.07)
    # the lid and its effigy, slid back and round
    with put(T(0.12, -1.16, 3.22, rot=(0, 0, 5)), stone, marble, carved):
        stone.loft([rr(4.25, 2.0, 0.0), rr(4.4, 2.15, 0.16), rr(4.4, 2.15, 0.4), rr(4.15, 1.9, 0.56)])
        # pillow and head (feet to +X)
        cbox(carved, (1.5, 2.0, 0.42), at=(-3.2, 0, 0.72), c=0.14)
        lathe(marble, [(0.36, -0.5), (0.56, -0.25), (0.58, 0.1), (0.4, 0.4)], at=(-2.95, 0, 1.2), rot=(0, 90, 0), seg=7, tip=0.5)
        marble.loft([[(-3.0, -0.16, 1.66), (-2.72, -0.16, 1.66), (-2.72, 0.16, 1.66), (-3.0, 0.16, 1.66)]], tip=(-2.75, 0, 2.02))  # nose
        for s in (-1, 1):
            # moustache, beard locks
            marble.tube([(-2.68, s * 0.04, 1.7), (-2.6, s * 0.4, 1.6), (-2.75, s * 0.66, 1.45)], [0.13, 0.14, 0.04], sides=3)
            marble.tube([(-2.6, s * 0.2, 1.5), (-2.15, s * 0.28, 1.42), (-1.8, s * 0.12, 1.36)], [0.24, 0.22, 0.06], sides=3)
        # his hat, tipped over his eyes
        tricorne(carved, None, T(-3.42, 0, 1.62, rot=(0, -38, 90), s=0.95), seg=6, crown=0.6)
        # coat, legs, boots up
        marble.loft([[(x, y * w, 0.5 + z * h) for y, z in ((-1, 0), (1, 0), (0.92, 0.6), (0.45, 1.0), (-0.45, 1.0), (-0.92, 0.6))] for x, w, h in ((-2.4, 0.95, 0.75), (-1.9, 1.15, 1.05), (-0.8, 0.95, 1.0), (0.0, 0.9, 0.9), (1.1, 1.15, 0.6), (1.5, 1.2, 0.35))])
        for s in (-1, 1):
            marble.tube([(0.6, s * 0.42, 1.0), (3.0, s * 0.45, 0.85)], [0.4, 0.31], sides=5)
            cbox(marble, (0.5, 0.56, 1.1), at=(3.2, s * 0.5, 1.15), rot=(0, 12, -s * 12), c=0.1)
            # arms to the sword hilt
            marble.tube([(-1.95, s * 1.12, 1.0), (-1.1, s * 1.18, 1.1), (-0.75, s * 0.3, 1.66)], [0.34, 0.3, 0.22], sides=5)
        cbox(carved, (0.4, 0.4, 0.3), at=(-0.75, 0, 1.75), c=0.06)
        carved.box((0.16, 1.1, 0.14), at=(-0.4, 0, 1.68))
        carved.loft([[(-0.4, -0.15, 1.62), (-0.4, 0.15, 1.62), (-0.4, 0, 1.76)], [(2.3, -0.12, 1.36), (2.3, 0.12, 1.36), (2.3, 0, 1.46)]], tip=(2.8, 0, 1.36))
        # the crab, asleep
        with put(T(0.45, -0.1, 1.72), carved):
            lathe(carved, [(0.34, -0.12), (0.46, 0.08), (0.32, 0.28)], seg=7, squash=(0.8, 1.15), tip=0.33)
            for s in (-1, 1):
                lathe(carved, [(0.1, 0), (0.2, 0.16)], at=(0.3, s * 0.48, -0.02), rot=(-s * 60, 20, 0), seg=5, tip=0.4)
    barnacles(barn, [((-3.6, 2.36, 0.3), (0, 1, 0)), ((3.2, 1.86, 2.2), (0, 1, 0))], rng, size=0.28, count=2, spread=0.44)
    for x, ln in ((-3.2, 1.9),):
        drape(kelp, x, 2.12, 3.2, ln, rng, width=0.26, out=0.14)
    return [stone, dark, marble, carved, gold, barn, kelp, black]


def _lantern(bronze, flame, core, at, s=1.0, seg=6):
    """A hanging ship's lantern, its ring at `at`, about 2.3 s tall below it."""
    with put(T(*at, s=s), bronze, flame, *([core] if core else [])):
        torus(bronze, 0.2, 0.06, at=(0, 0, 0), rot=(90, 0, 0), seg=8, sides=4)
        lathe(bronze, [(0.12, -0.3), (0.34, -0.42), (0.6, -0.72), (0.6, -0.82), (0.44, -0.8)], seg=seg)
        lathe(bronze, [(0.5, -2.05), (0.6, -1.95), (0.6, -1.84), (0.4, -1.8)], seg=seg)
        lathe(bronze, [(0.16, -2.3), (0.42, -2.05), (0.4, -2.0)], seg=seg)
        for k in range(seg):
            a = k / seg * TAU
            bronze.tube([(math.cos(a) * 0.5, math.sin(a) * 0.5, -1.9), (math.cos(a) * 0.5, math.sin(a) * 0.5, -0.75)], [0.055, 0.055], sides=4)
        ghost_flame(flame, core, (0, 0, -1.82), s=0.56, licks=0, seg=5)


def crypt_statue():
    """A drowned knight, 13 tall on its plinth, both hands busy: one on a planted sword, the other
    holding up a lantern that never went out (one light)."""
    rng = rng_for("CryptStatue")
    marble = Piece("Marble", "Marble", (158, 172, 168), collide="None")
    shade = Piece("MarbleDark", "Marble", (118, 136, 136), collide="None")
    stone = Piece("Plinth", "Slate", STONE, collide="Box")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    bronze = Piece("Bronze", "CorrodedMetal", VERDIGRIS, collide="None")
    flame = Piece("Flame", "Neon", GHOST, collide="None", neon_light={"range": 18, "brightness": 1.2}, transparency=0.15)
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    stone.jitter(cbox(stone, (5.2, 5.2, 0.8), at=(0, 0, 0.34), c=0.14), 0.03, rng)
    stone.loft([_sq(2.15, 0.6), _sq(2.15, 0.85), _sq(1.95, 1.0), _sq(1.95, 2.6)])
    carved.loft([_sq(1.95, 2.4), _sq(2.3, 2.7), _sq(2.3, 2.95), _sq(2.1, 3.12)])
    for k in range(4):
        with put(T(rot=(0, 0, 90 * k)), carved, shade):
            sweep(carved, [(-1.25, 1.1)] + lancet(1.25, 1.5, 1.5, 2) + [(1.25, 1.1)], bar(-0.08, 0.14, 1.85, 2.08, 0.05))
            if k % 2 == 0:
                waves(carved, -0.8, 0.8, 1.2, 0.8, 1.85, 2.04, 1, shape=WAVE)

    def rg(z, hx, hy, seg=14, fold=0.0, cy=0.0, n=2.4):
        pts = []
        for k in range(seg):
            a = k / seg * TAU
            c, s = math.cos(a), math.sin(a)
            f = 1 + (fold if k % 2 else -fold)
            pts.append((hx * f * math.copysign(abs(c) ** (2 / n), c), cy + hy * f * math.copysign(abs(s) ** (2 / n), s), z))
        return pts

    # surcoat: folds at the hem, belted, breastplate above
    marble.loft([rg(3.05, 1.62, 1.28, fold=0.1), rg(3.3, 1.66, 1.3, fold=0.1), rg(5.2, 1.36, 1.06, fold=0.06), rg(6.9, 1.04, 0.84, fold=0.02)])
    shade.loft([rg(6.75, 1.06, 0.9), rg(6.85, 1.16, 0.96), rg(7.15, 1.16, 0.96), rg(7.25, 1.02, 0.86)])
    marble.loft([rg(7.1, 1.04, 0.84), rg(8.2, 1.3, 1.02, cy=0.05), rg(9.2, 1.42, 1.0, cy=0.04), rg(9.9, 1.2, 0.8), rg(10.25, 0.6, 0.55)])
    carved.loft([[(x * k, y, z) for x, z in ((-0.34, 7.0), (0.34, 7.0), (0.34, 6.7), (0, 6.45), (-0.34, 6.7))] for y, k in ((0.8, 1.0), (1.1, 0.8))])
    # a surcoat panel down the front with a wave on it
    slab(shade, [(-0.62, 3.5), (0.62, 3.5), (0.5, 6.6), (-0.5, 6.6)], 0.7, 1.16)
    slab(carved, [(-0.42 + x * 0.84, 4.4 + z * 0.9) for x, z in WAVE], 0.9, 1.26)
    sweep(carved, [(-0.75, 8.6), (0, 8.1), (0.75, 8.6)], bar(-0.12, 0.12, 0.8, 1.16, 0.04))
    for s in (-1, 1):
        # sabatons peeping out, pauldrons in three plates
        marble.loft([[(s * 0.62 + x, y, z) for x, y, z in ((-0.36, 0.9, 3.05), (0.36, 0.9, 3.05), (0.36, 0.9, 3.6), (-0.36, 0.9, 3.6))], [(s * 0.66 + x, y, z) for x, y, z in ((-0.32, 1.6, 3.05), (0.32, 1.6, 3.05), (0.3, 1.5, 3.4), (-0.3, 1.5, 3.4))]], tip=(s * 0.68, 1.95, 3.1))
        for r, z, dx in ((0.84, 9.62, 0.0), (0.74, 9.2, 0.12), (0.64, 8.85, 0.2)):
            lathe(marble if r != 0.74 else shade, [(r, z - 0.3), (r * 1.04, z - 0.12), (r * 0.8, z + 0.34), (r * 0.4, z + 0.58)], at=(s * (1.48 + dx), 0.02, 0), seg=8, squash=(0.92, 1.05))
    # right arm: down to the sword's pommel
    marble.tube([(1.6, 0.1, 9.0), (1.95, 0.55, 7.9), (1.78, 0.8, 7.6)], [0.46, 0.4, 0.38], sides=7)
    marble.tube([(1.85, 0.75, 7.62), (1.25, 1.35, 7.7), (0.95, 1.5, 7.75)], [0.4, 0.34, 0.3], sides=7)
    cbox(shade, (0.62, 0.62, 0.5), at=(0.82, 1.52, 7.8), rot=(0, 0, 30), c=0.1)
    with put(T(0.78, 1.56, 0), bronze, carved):
        lathe(bronze, [(0.2, 8.0), (0.28, 8.15), (0.18, 8.35)], seg=6)
        bronze.loft([[(-1.0, -0.14, 6.95), (1.0, -0.14, 6.95), (1.0, 0.14, 6.95), (-1.0, 0.14, 6.95)], [(-0.4, -0.18, 7.3), (0.4, -0.18, 7.3), (0.4, 0.18, 7.3), (-0.4, 0.18, 7.3)]])
        lathe(bronze, [(0.16, 7.2), (0.16, 8.1)], seg=6)
        carved.loft([[(x, y, z) for x, y in ((-0.34, 0), (0, -0.12), (0.34, 0), (0, 0.12))] for z in (3.4, 7.1)])
    # left arm: out and up with the lantern
    marble.tube([(-1.6, 0.1, 9.1), (-2.1, 0.5, 8.3), (-2.15, 0.75, 8.15)], [0.46, 0.4, 0.38], sides=7)
    marble.tube([(-2.15, 0.65, 8.1), (-2.1, 1.6, 8.75), (-2.08, 1.95, 8.95)], [0.4, 0.34, 0.3], sides=7)
    cbox(shade, (0.56, 0.6, 0.56), at=(-2.06, 2.1, 9.05), rot=(20, 0, 0), c=0.1)
    _lantern(bronze, flame, None, (-2.06, 2.12, 8.72), s=1.12)
    # great helm with a fin crest, its tip broken off
    lathe(marble, [(0.5, 10.0), (0.66, 10.2), (0.78, 10.7), (0.76, 11.5), (0.52, 11.95)], seg=10, squash=(0.94, 1.08), tip=12.1)
    shade.loft([[(-0.8, 0.1, 11.02), (0.8, 0.1, 11.02), (0.8, 0.1, 11.2), (-0.8, 0.1, 11.2)], [(-0.5, 0.86, 11.0), (0.5, 0.86, 11.0), (0.5, 0.84, 11.16), (-0.5, 0.84, 11.16)]])
    slab(shade, rect(-0.07, 0.07, 10.3, 11.5), 0.5, 0.88)
    for s in (-1, 1):
        for z in (10.45, 10.68):
            shade.box((0.14, 0.3, 0.1), at=(s * 0.3, 0.72, z))
    carved.poly_yz([(0.8, 11.4), (0.85, 11.9), (0.5, 12.6), (0.1, 12.45), (-0.1, 13.0), (-0.45, 12.5), (-0.75, 12.7), (-0.8, 12.1), (-1.1, 12.0), (-0.85, 11.4)], 0.24)
    # cape, in folds down the back
    for k in range(7):
        x0, x1 = -1.5 + k * 0.43, -1.5 + (k + 1) * 0.43
        off = 0.14 if k % 2 else 0.0
        c = abs(k - 3) / 3
        shade.loft([[(x0 * w, y + c * 0.5, z), (x1 * w, y + c * 0.5, z), (x1 * w, y - 0.3 - off + c * 0.5, z), (x0 * w, y - 0.3 - off + c * 0.5, z)] for z, y, w in ((9.9, -0.6, 0.95), (7.0, -0.95, 1.0), (3.2 + 0.25 * ((k * 5) % 3), -1.35, 1.2))])
    barnacles(barn, [((1.5, 2.62, 0.4), (0, 1, 0)), ((-1.4, 1.96, 1.4), (0, 1, 0)), ((-1.2, 1.0, 5.2), (-0.7, 0.8, 0.1)), ((1.0, -1.7, 6.0), (0, -1, 0.1))], rng, size=0.26, count=3, spread=0.4)
    for x, y, z, ln in ((1.75, 0.82, 9.8, 2.2), (1.35, 0.95, 9.7, 1.3), (-0.5, 0.85, 11.9, 1.6)):
        drape(kelp, x, y, z, ln, rng, width=0.24, out=0.2)
    strand(kelp, (-2.3, 2.4, -0.05), 2.4, rng, width=0.32, steps=4, curl=0.2)
    return [marble, shade, stone, carved, bronze, flame, barn, kelp]


def crypt_anchor():
    """A huge rusted anchor, 11 tall, leaning with one fluke sunk in the ground and its chain
    snaking off."""
    rng = rng_for("CryptAnchor")
    iron = Piece("Iron", "CorrodedMetal", RUST, collide="Hull")
    dark = Piece("IronDark", "CorrodedMetal", (92, 62, 50), collide="None")
    wood = Piece("Stock", "Wood", WOOD, collide="None")
    chain = Piece("Chain", "CorrodedMetal", (112, 76, 60), collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    rock = Piece("Rock", "Slate", STONE_DARK, collide="None")
    coral = Piece("Coral", "SmoothPlastic", CORAL_PINK, collide="None")
    m = T(0.9, 0, 0.2, rot=(8, -20, 12))

    def o8(hx, hy, z, c=0.3):
        kx, ky = hx * (1 - c), hy * (1 - c)
        return [(-hx, -ky, z), (-kx, -hy, z), (kx, -hy, z), (hx, -ky, z), (hx, ky, z), (kx, hy, z), (-kx, hy, z), (-hx, ky, z)]

    with put(m, iron, dark, wood, barn, kelp):
        # shank
        iron.loft([o8(0.85, 0.72, -0.4), o8(0.8, 0.66, 1.2), o8(0.56, 0.5, 6.0), o8(0.5, 0.46, 9.3), o8(0.62, 0.5, 9.7), o8(0.5, 0.44, 10.2)])
        # arms: a crescent, thick in the middle
        for s in (-1, 1):
            rings = []
            for x, z, r in ((0.0, -0.1, 0.95), (1.5, 0.15, 0.82), (2.9, 1.0, 0.66), (3.9, 2.3, 0.52), (4.35, 3.5, 0.38)):
                ang = math.atan2(z + 0.1, x + 1.2) * 0.9
                nx, nz = math.sin(ang), -math.cos(ang)
                rings.append([(s * (x + nx * u * r), v * r * 0.78, z + nz * u * r) for u, v in ((-1, -0.6), (-0.6, -1), (0.6, -1), (1, -0.6), (1, 0.6), (0.6, 1), (-0.6, 1), (-1, 0.6))])
            iron.loft(rings, tip=(s * 4.55, 0, 4.5))
            # the fluke's palm: a spade
            dark.loft([[(s * x, y, z) for x, y, z in ((2.75, 0, 1.7), (3.15, -1.25, 2.35), (3.95, -0.85, 3.7), (4.2, 0, 4.15), (3.95, 0.85, 3.7), (3.15, 1.25, 2.35))], [(s * (x - 0.34), y * 0.86, z + 0.2) for x, y, z in ((2.75, 0, 1.75), (3.15, -1.25, 2.35), (3.95, -0.85, 3.65), (4.2, 0, 4.05), (3.95, 0.85, 3.65), (3.15, 1.25, 2.35))]])
        # the crown's point and bands
        lathe(dark, [(0.5, -0.9), (0.95, -0.4), (1.02, 0.3), (0.9, 0.5)], seg=8, squash=(1.0, 0.85))
        for z, h in ((3.4, 0.5), (7.2, 0.4)):
            dark.loft([o8(h + 0.24, h + 0.16, z), o8(h + 0.24, h + 0.16, z + 0.4)])
        # stock: a wooden beam across, with iron hoops
        wood.loft([[(x * w, y, 8.6 + z * w) for x, z in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))] for y, w in ((-3.5, 0.75), (-0.9, 1.15), (0.9, 1.15), (3.5, 0.75))])
        for y, h in ((-2.9, 0.48), (-1.2, 0.62), (1.2, 0.62), (2.9, 0.48)):
            cbox(dark, (h * 2, 0.4, h * 2), at=(0, y, 8.6), c=0.06)
        # the ring
        torus(iron, 0.95, 0.2, at=(0, 0, 10.75), rot=(90, 0, 20), seg=12, sides=5)
        barnacles(barn, [((0.55, 0.2, 5.0), (1, 0, 0.1)), ((-0.2, 0.62, 2.2), (0, 1, 0)), ((-0.4, 0.48, 7.9), (0, 1, 0)), ((1.8, 0.62, 0.3), (0, 1, 0)), ((3.0, 0.9, 2.6), (-0.6, 0.2, 1)), ((-2.6, 0.56, 1.0), (0, 1, 0))], rng, size=0.28, count=4, spread=0.46)
        for x, y, z, ln in ((0.2, 0.5, 8.1, 2.8), (-0.25, 0.5, 8.0, 1.8), (-3.6, 0.4, 2.6, 1.6), (0.0, 3.0, 8.15, 2.2), (0.05, -2.7, 8.15, 1.6)):
            drape(kelp, x, y, z, ln, rng, width=0.32, out=0.2)
    # the chain: from the ring down to the ground and away
    ring_at = m @ Vector((0, 0, 10.75))
    rx, ry, rz = ring_at
    path = [(rx, ry, rz - 0.6), (rx - 0.5, ry + 0.5, rz - 3.0), (rx - 0.9, ry + 0.9, rz - 6.0), (rx - 1.1, ry + 1.2, 2.2), (rx - 1.0, ry + 1.6, 0.5), (rx - 0.2, ry + 2.4, 0.32), (rx + 1.4, ry + 2.9, 0.3), (rx + 3.0, ry + 2.4, 0.3), (rx + 4.2, ry + 2.9, 0.3)]
    link_chain(chain, path, size=0.66, thick=0.15, seg=6, sides=4)
    # disturbed ground
    for x, y, r in ((0.6, 0.6, 1.5), (-0.6, -0.8, 1.1), (2.6, 0.2, 1.0), (-1.6, 0.9, 0.8), (3.4, 1.4, 0.6)):
        rock.jitter(rock.ball(r, at=(x, y, r * 0.05), squash=(1.3, 1.1, 0.5), subdiv=1), 0.1, rng)
    coral_tree(coral, (-1.6, 1.0, 0.2), 2.0, rng, r=0.26, arms=3, levels=1, spread=0.8)
    coral_tree(coral, (3.3, 1.4, 0.1), 1.6, rng, r=0.22, arms=3, levels=1, spread=0.8)
    return [iron, dark, wood, chain, barn, kelp, rock, coral]


# =============================================================================== the skyline


def crypt_tower():
    """A broken gothic spire for the skyline, 58 tall and 17 wide: meant to be seen over the walls, so
    nothing below z = 16 is dressed. Its rose window (front) and belfry glow."""
    stone = Piece("Stone", "Slate", STONE, collide="None")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="None")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    glow = Piece("Glow", "Neon", (90, 220, 220), collide="None")
    deep = Piece("GlowDeep", "Neon", (60, 130, 220), collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    stone.loft([_sq(7.0, 0), _sq(7.0, 34)])
    carved.loft([_sq(7.0, 32.6), _sq(7.6, 33.2), _sq(7.6, 33.9), _sq(6.6, 34.4)])
    for sx in (-1, 1):
        for sy in (-1, 1):
            with put(T(sx * 7.0, sy * 7.0, 0), dark, carved):
                dark.loft([_sq(1.9, -0.1), _sq(1.9, 22), _sq(1.4, 24), _sq(1.4, 35.5)])
                carved.loft([_sq(1.75, 35.2), _sq(1.75, 36.2)], tip=(0, 0, 42.5 if (sx, sy) != (1, 1) else 38.4))
    # the rose: glowing disc, two tracery rings, spokes, over a pointed hood
    rz, r = 25.0, 4.6
    lathe(deep, [(r, 6.6), (r, 7.14)], at=(0, 0, rz), rot=(-90, 0, 0), seg=10, spin=TAU / 20)
    lathe(glow, [(2.5, 6.8), (2.5, 7.22)], at=(0, 0, rz), rot=(-90, 0, 0), seg=8)
    for rr, w, y1 in ((r, 0.5, 7.9), (2.5, 0.28, 7.6)):
        sweep(carved, ngon(rr, 10 if rr > 3 else 8, 0, rz, TAU / 20 if rr > 3 else 0), bar(-w, w, 6.8, y1, 0.1), closed=True)
    for k in range(5):
        with put(T(0, 0, rz, rot=(0, 36 * k, 0)), carved):
            slab(carved, rect(-0.2, 0.2, -r, r), 6.9, 7.5 + 0.01 * k)
    lathe(carved, [(0.9, 6.9), (0.7, 7.9)], at=(0, 0, rz), rot=(-90, 0, 0), seg=6)
    sweep(carved, lancet(5.7, 24.0, 8.6, 3), bar(0.0, 0.8, 6.8, 7.9, 0.15))
    # belfry: four corner piers, glowing between them, a heavy cornice
    glow.loft([_sq(4.1, 34), _sq(4.1, 43)])
    for k in range(4):
        with put(T(rot=(0, 0, 90 * k)), dark, stone):
            with put(T(4.6, 4.6, 0), stone):
                stone.loft([_sq(1.1, 34), _sq(1.1, 43.4)])
            slab(dark, rect(-0.45, 0.45, 34, 43), 3.8, 5.0)
            for s in (-1, 1) if k % 2 == 0 else ():  # pointed heads over the openings
                slab(dark, [(s * 0.3, 43.2), (s * 0.3, 40.0), (s * 2.0, 42.6), (s * 3.7, 40.0), (s * 3.7, 43.2)], 4.0, 5.2)
    carved.loft([_sq(5.6, 42.8), _sq(6.4, 43.6), _sq(6.4, 44.4), _sq(5.4, 44.9)])
    # the spire, snapped: a ragged crown with one tall shard left
    base = _oct(5.2, 2.2, 44.6)
    heights = [49.0, 52.0, 55.5, 58.0, 54.0, 50.0, 48.2, 47.0]
    outer = []
    inner = []
    for (x, y, _), h in zip(base, heights):
        t = (h - 44.6) / 22.0
        outer.append((x * (1 - t), y * (1 - t), h))
        inner.append((x * (1 - t) * 0.72, y * (1 - t) * 0.72, h - 1.2))
    stone.loft([base, outer, inner], tip=(0, 0, 45.2))
    for k in range(8):
        (x0, y0, z0), (x1, y1, z1) = base[k], outer[k]
        if k % 2 == 0:
            carved.tube([(x0, y0, z0), (x1, y1, z1 + 0.6)], [0.5, 0.32], sides=4)
    for x, z, ln, w in ((-4.6, 33.4, 11, 0.9), (4.9, 33.4, 7, 0.8)):
        pts = [(x + math.sin(k * 1.4) * 0.5, 7.5 + 0.35 * (k % 2), z - ln * k / 3) for k in range(4)]
        ribbon(kelp, pts, [w, w * 1.1, w * 0.8, 0.1], (1, 0, 0), 0.2)
    return [stone, dark, carved, glow, deep, kelp]


def crypt_mast():
    """A wrecked ship's mainmast for the skyline, 50 tall, leaning: yards, torn sails, a crow's nest
    and a ghost light at the truck."""
    wood = Piece("Mast", "Wood", WOOD, collide="None")
    dark = Piece("WoodDark", "Wood", WOOD_DARK, collide="None")
    sail = Piece("Sails", "Fabric", (150, 164, 156), collide="None")
    rope = Piece("Rigging", "Fabric", (70, 66, 58), collide="None")
    flag = Piece("Flag", "Fabric", (34, 52, 82), collide="None")
    glow = Piece("Glow", "Neon", GHOST, collide="None")
    iron = Piece("Iron", "CorrodedMetal", RUST, collide="None")
    with put(T(0, 0, 0, rot=(-3, 7, 0)), wood, dark, sail, rope, flag, glow, iron):
        wood.tube([(0, 0, -1), (0, 0, 22), (0, 0, 30)], [1.25, 1.0, 0.85], sides=7)
        wood.tube([(0, 0.8, 27), (0, 0.8, 40), (0, 0.8, 49)], [0.75, 0.6, 0.34], sides=6)
        for z in (26,):
            lathe(iron, [(1.3 - z * 0.01, z), (1.3 - z * 0.01, z + 0.5)], seg=8)
        # crow's nest at the doubling
        lathe(dark, [(1.0, 28.6), (2.4, 30.2), (2.6, 30.2), (2.6, 30.6), (1.2, 30.6)], at=(0, 0.4, 0), seg=8)
        for k in range(6):
            a = 1.6 + k / 6 * 6.0
            dark.box((0.22, 0.22, 1.6), at=(math.cos(a) * 2.4, 0.4 + math.sin(a) * 2.4, 31.3))
        torus(dark, 2.4, 0.2, at=(0, 0.4, 32.1), seg=8, sides=3, arc=(1.6, 1.6 + 5.0))
        # yards (the lower one snapped) and torn sails hanging in strips
        wood.tube([(-10.5, 1.2, 21.6), (0, 1.3, 22.4), (7.2, 1.2, 23.4)], [0.3, 0.55, 0.42], sides=6)
        wood.tube([(7.0, 1.2, 23.3), (10.6, 1.4, 20.6)], [0.42, 0.28], sides=5)
        wood.tube([(-7.6, 1.5, 37.6), (0, 1.6, 38.2), (7.6, 1.5, 38.8)], [0.24, 0.45, 0.24], sides=6)
        for x0, x1, zt, lens, y in ((-9.6, -0.8, 22.2, (11.5, 8.0, 12.5, 9.0, 5.0), 1.75), (0.6, 6.6, 22.9, (4.0, 8.5, 6.0), 1.75), (-7.0, 7.0, 38.0, (6.0, 10.5, 8.6, 11.5, 7.2, 4.0), 2.0)):
            n = len(lens)
            w = (x1 - x0) / n
            for i, ln in enumerate(lens):
                a, b = x0 + i * w - 0.04, x0 + (i + 1) * w + 0.04
                z0 = zt + (a + b) / 2 * 0.08
                bulge = 1.1 if i % 2 else 0.8
                sail.loft([[(a, yy, z), (b, yy, z), (b, yy + 0.22, z), (a, yy + 0.22, z)] for z, yy in ((z0, y - 0.3 + 0.03 * i), (z0 - ln * 0.5, y + bulge))] + [[(a + w * 0.3, y + 0.5, z0 - ln), (b - w * 0.2, y + 0.5, z0 - ln * 0.86), (b - w * 0.2, y + 0.66, z0 - ln * 0.86), (a + w * 0.3, y + 0.66, z0 - ln)]])
        # rigging
        for s in (-1, 1):
            for dy in (-2.5, 0.5, 3.0):
                rope.tube([(s * 1.4, 0.4 + dy * 0.2, 30.0), (s * 7.2, dy, 0)], [0.13, 0.13], sides=3)
            for k in range(4):
                t = 0.1 + k * 0.1
                x, y0, y1 = s * (1.4 + 5.8 * t), 0.4 - 0.5 + (-2.0 * t), 0.4 + 0.6 + 2.0 * t
                rope.tube([(x, y0, 30 - 30 * t), (x, y1, 30 - 30 * t)], [0.09, 0.09], sides=3)
            rope.tube([(0, 0.8, 47), (s * 2.4, 0.4, 32)], [0.1, 0.1], sides=3)
        # a tattered pennant and the light
        slab(flag, [(0.2, 48.2), (3.0, 48.5), (6.4, 47.2), (4.6, 46.9), (6.0, 46.2), (3.2, 46.0), (0.2, 46.2)], 0.7, 0.9)
        lathe(iron, [(0.55, 48.7), (0.6, 48.9), (0.3, 49.0)], at=(0, 0.8, 0), seg=7)
        ghost_flame(glow, None, (0, 0.8, 48.9), s=1.15, licks=0, seg=5)
    return [wood, dark, sail, rope, flag, glow, iron]


# =============================================================================== the Admiral's galleon


def _siren(skin, coat, gold, scales, hair, ink):
    """The figurehead: a smug siren in an admiral's coat and tricorne, arms folded. Her back is at
    y = 0 (the ship's stem) and her hips at z = 0; about 5 tall above them."""
    # the tail curls down the stem and flicks out
    scales.tube([(0, 1.0, 0.3), (0, 1.15, -0.8), (0, 0.75, -2.2), (0.1, 0.2, -3.5), (0.25, 0.1, -4.6)], [0.86, 0.9, 0.72, 0.5, 0.3], sides=8)
    for s in (-1, 1):
        scales.loft([[(0.25, 0.05, -4.3), (0.25 + s * 0.5, 0.25, -4.5), (0.25 + s * 1.5, 0.45, -5.5), (0.25 + s * 0.9, 0.35, -5.3), (0.25 + s * 0.3, 0.2, -5.0)], [(0.25, 0.4, -4.3), (0.25 + s * 0.5, 0.5, -4.5), (0.25 + s * 1.5, 0.6, -5.5), (0.25 + s * 0.9, 0.55, -5.3), (0.25 + s * 0.3, 0.45, -5.0)]])
        scales.loft([[(s * 0.7, 1.1, -0.2), (s * 0.75, 1.5, -0.6), (s * 0.65, 1.2, -1.3)]], tip=(s * 1.55, 1.2, -1.5))  # hip fins
    for k, (y, z, r) in enumerate(((1.0, -1.1, 0.95),)):  # rows of big scales
        torus(scales, r * 0.86, 0.13, at=(0, y, z), rot=(-14, 0, 0), seg=8, sides=3)

    def oval(z, hx, hy, cy, seg=10):
        return [(math.cos(a) * hx, cy + math.sin(a) * hy, z) for a in [(k + 0.5) / seg * TAU for k in range(seg)]]

    # coat
    coat.loft([oval(0.0, 1.0, 0.95, 1.0), oval(0.45, 0.82, 0.76, 1.05), oval(1.15, 0.78, 0.68, 1.08), oval(1.9, 1.0, 0.82, 1.1), oval(2.35, 0.95, 0.6, 1.0), oval(2.6, 0.42, 0.4, 1.0)])
    gold.loft([oval(0.22, 0.98, 0.94, 1.02), oval(0.3, 1.02, 0.98, 1.02), oval(0.52, 0.94, 0.9, 1.05), oval(0.6, 0.84, 0.8, 1.05)])  # sash
    for s in (-1, 1):
        # collar, buttons, epaulettes, folded arms
        coat.loft([[(s * 0.18, 1.2, 2.3), (s * 0.7, 1.1, 2.4), (s * 0.62, 0.6, 2.75), (s * 0.4, 0.6, 2.4)], [(s * 0.3, 1.5, 2.6), (s * 0.82, 1.2, 2.75), (s * 0.7, 0.6, 3.05), (s * 0.45, 0.8, 2.7)]])
        for z in (0.95, 1.4):
            lathe(gold, [(0.13, 0), (0.08, 0.12)], at=(s * 0.28, 1.72 + (z - 0.95) * 0.12, z), rot=(-90, 0, 0), seg=4)
        lathe(gold, [(0.46, 2.12), (0.5, 2.3), (0.2, 2.5)], at=(s * 1.0, 1.0, 0), seg=8)
        for k in range(2):
            a = (k - 0.5) * 1.3
            gold.box((0.22, 0.2, 0.36), at=(s * (1.0 + 0.4 * math.cos(a)), 1.0 + 0.42 * math.sin(a), 1.98))
        coat.tube([(s * 0.98, 1.0, 2.1), (s * 1.3, 1.35, 1.35), (s * 1.12, 1.75, 1.1)], [0.34, 0.32, 0.3], sides=5)
        coat.tube([(s * 1.2, 1.6, 1.08), (s * 0.5, 2.1, 1.22 + 0.16 * s), (s * -0.3, 2.16, 1.3 + 0.16 * s)], [0.3, 0.28, 0.27], sides=5)
        lathe(gold, [(0.33, 0), (0.33, 0.2)], at=(s * -0.22, 2.16, 1.3 + 0.16 * s), rot=(0, -90 * s, 0), seg=6)
        skin.tube([(s * -0.35, 2.16, 1.3 + 0.16 * s), (s * -0.75, 2.05, 1.36 + 0.16 * s), (s * -0.95, 1.85, 1.44 + 0.14 * s)], [0.2, 0.22, 0.12], sides=5)
    # neck and head, chin up
    skin.tube([(0, 1.0, 2.4), (0, 1.1, 3.1)], [0.32, 0.3], sides=6)
    with put(T(0, 1.2, 3.65, rot=(8, -6, 0)), skin, ink, hair, coat, gold):
        lathe(skin, [(0.3, -0.72), (0.56, -0.42), (0.74, 0.1), (0.7, 0.5)], seg=10, squash=(1.0, 1.0), tip=0.75)
        skin.loft([[(-0.07, 0.66, 0.12), (0.07, 0.66, 0.12), (0.13, 0.64, -0.18), (-0.13, 0.64, -0.18)]], tip=(0, 0.94, -0.16))
        for s in (-1, 1):
            # half-shut eyes: dark almond under a heavy lid, one brow raised
            ink.loft([[(s * x, y, z) for x, z in ((0.16, 0.1), (0.46, 0.16), (0.4, 0.0), (0.22, -0.02))] for y in (0.4, 0.725)])
            skin.loft([[(s * 0.12, 0.5, 0.1), (s * 0.5, 0.42, 0.14), (s * 0.5, 0.42, 0.28), (s * 0.12, 0.5, 0.26)], [(s * 0.14, 0.79, 0.1), (s * 0.46, 0.73, 0.14), (s * 0.44, 0.68, 0.26), (s * 0.16, 0.74, 0.24)]])
            lift = 0.14 if s > 0 else 0.0
            ink.tube([(s * 0.12, 0.72, 0.3 + lift), (s * 0.34, 0.7, 0.4 + lift * 1.3), (s * 0.56, 0.54, 0.34 + lift)], [0.05, 0.06, 0.03], sides=4)
            lathe(skin, [(0.14, 0), (0.06, 0.1)], at=(s * 0.4, 0.5, -0.2), rot=(-90, 0, -s * 25), seg=5)  # cheeks
        # the smirk
        ink.tube([(-0.2, 0.6, -0.44), (0.06, 0.645, -0.45), (0.3, 0.575, -0.33), (0.36, 0.53, -0.25)], [0.035, 0.05, 0.05, 0.03], sides=4)
        # kelp hair: a fringe and long locks blown back
        for x0, y0, z0, x1, y1, z1, x2, y2, z2 in (
            (-0.62, 0.35, 0.45, -0.98, 0.2, -0.35, -0.82, 0.35, -1.5), (0.62, 0.35, 0.45, 0.98, 0.2, -0.35, 0.86, 0.5, -1.6),
            (-0.6, -0.3, 0.4, -1.15, -0.45, -0.5, -1.5, -0.4, -1.5), (0.6, -0.3, 0.4, 1.15, -0.45, -0.5, 1.6, -0.35, -1.3),
            (-0.2, -0.6, 0.3, -0.45, -0.95, -0.7, -0.8, -0.9, -1.8), (0.2, -0.6, 0.3, 0.45, -0.95, -0.7, 0.8, -0.9, -1.6)):
            hair.tube([(x0, y0, z0), (x1, y1, z1), (x2, y2, z2)], [0.34, 0.36, 0.05], sides=5)
        hair.loft([[(-0.6, 0.42, 0.34), (0.6, 0.42, 0.34), (0.72, 0.3, 0.6), (-0.72, 0.3, 0.6)], [(-0.4, 0.74, 0.4), (0.5, 0.72, 0.36), (0.5, 0.6, 0.64), (-0.5, 0.6, 0.64)]])
        tricorne(coat, gold, T(0, 0.02, 0.56, rot=(-6, 8, 4), s=1.32), seg=12)


def crypt_wreck():
    """The boss arena's centrepiece, 26 wide x 18 tall x 18 deep: the Admiral's galleon rammed clean
    through a tomb, its bow and its smug figurehead towards +Y. The tomb's wall runs along y = -7
    to -4."""
    rng = rng_for("CryptWreck")
    hull = Piece("Hull", "WoodPlanks", (112, 90, 72), collide="Hull")
    dark = Piece("HullDark", "WoodPlanks", (72, 60, 54), collide="None")
    beam = Piece("Beams", "Wood", (58, 50, 46), collide="None")
    gold = Piece("Gold", "Metal", GOLD, collide="None", variant="Gold")
    stone = Piece("Stone", "Slate", STONE, collide="Box")
    carved = Piece("Carved", "Limestone", CARVED, collide="None")
    bronze = Piece("Verdigris", "CorrodedMetal", VERDIGRIS, collide="None")
    skin = Piece("Figurehead", "SmoothPlastic", (222, 196, 168), collide="None")
    coat = Piece("Navy", "Fabric", (38, 56, 92), collide="None")
    kelp = Piece("Kelp", "LeafyGrass", KELP, collide="None")
    barn = Piece("Barnacles", "Limestone", BARNACLE, collide="None")
    glow = Piece("Glow", "Neon", GHOST, collide="None", neon_light={"range": 26, "brightness": 1.6})

    M = T(0, 0, 0.0, rot=(2.5, 6, 0))

    def half(u, t):
        u = max(0.0, min(1.0, u))
        return 5.9 * (0.16 + 0.84 * t**0.6) * (1 - u ** (2.0 + 1.3 * t)) ** 0.9 + 0.26

    def at(u, t, s=1, out=0.0):
        zk = -0.7 + 1.6 * max(0.0, (u - 0.55) / 0.45) ** 2
        zs = 9.6 + 2.6 * u * u
        return Vector((s * (half(u, t) + out), -8.4 + u * (12.4 + 2.6 * t), zk + t * (zs - zk)))

    def frame(u, t, s):
        """A matrix standing +Z out of the hull's side, +Y towards the stem."""
        p = at(u, t, s)
        du = (at(u + 0.02, t, s) - at(u - 0.02, t, s)).normalized()
        dt = (at(u, t + 0.02, s) - at(u, t - 0.02, s)).normalized()
        n = du.cross(dt).normalized()
        if n.x * s < 0:
            n = -n
        x = du.cross(n).normalized()
        return Matrix(((x.x, du.x, n.x, p.x), (x.y, du.y, n.y, p.y), (x.z, du.z, n.z, p.z), (0, 0, 0, 1)))

    with put(M, hull, dark, beam, gold, bronze, skin, coat, kelp, barn, glow):
        # the dark inside, showing through the holes
        us = [0.0, 0.3, 0.6, 0.82, 0.97]
        rings = []
        for u in us:
            pts = [at(u, t, 1, -0.5) for t in (0.04, 0.3, 0.6, 0.94)]
            pts = [Vector((max(0.05, p.x), p.y, p.z)) for p in pts]
            rings.append([tuple(p) for p in pts] + [(-p.x, p.y, p.z) for p in reversed(pts)])
        beam.loft(rings)
        # lapped strakes; some are broken away
        n = 8
        gaps = {(1, 4): (0.36, 0.6), (1, 5): (0.42, 0.56), (-1, 3): (0.3, 0.5), (-1, 5): (0.62, 0.8), (1, 2): (0.6, 0.74), (-1, 6): (0.66, 0.74)}
        for s in (-1, 1):
            for j in range(n):
                t0, t1 = 0.03 + j * 0.121, 0.03 + (j + 1) * 0.121 + 0.012
                start = rng.uniform(0.0, 0.1)
                runs = [(start, 1.0)]
                if (s, j) in gaps:
                    a, b = gaps[(s, j)]
                    runs = [(start, a), (b, 1.0)]
                p = dark if (j + (s > 0)) % 3 == 0 else hull
                for a, b in runs:
                    k = max(1, int(round((b - a) * 5)))
                    rr = []
                    for i in range(k + 1):
                        u = a + (b - a) * i / k
                        u = min(u, 0.995)
                        jag = rng.uniform(-0.02, 0.02) if i in (0, k) and u < 0.95 else 0.0
                        rr.append([tuple(at(u + jag, t0, s, 0.2)), tuple(at(u, t1, s, 0.05)), tuple(at(u, t1 - 0.03, s, -0.4))])
                    p.loft(rr)
            # wale and gilded band, rail cap
            for t, o, h, p in ((0.62, 0.42, 0.035, beam), (0.86, 0.34, 0.02, gold)):
                p.loft([[tuple(at(u, t - h, s, o)), tuple(at(u, t + h, s, o)), tuple(at(u, t + h, s, -0.1)), tuple(at(u, t - h, s, -0.1))] for u in (0.02, 0.22, 0.42, 0.6, 0.76, 0.89, 0.985)])
            beam.loft([[tuple(at(u, 1.0, s, 0.35) + Vector((0, 0, z))) for z in (0.05, 0.4)] + [tuple(at(u, 1.0, s, -0.35) + Vector((0, 0, z))) for z in (0.4, 0.05)] for u in (0.03, 0.22, 0.42, 0.6, 0.76, 0.89, 0.985)])
            # stanchions and what's left of the rail
            posts = [0.3, 0.45, 0.6, 0.74] if s > 0 else [0.2, 0.36, 0.7, 0.86]
            for u in posts:
                q = at(u, 1.0, s)
                beam.box((0.34, 0.34, 1.5), at=(q.x, q.y, q.z + 1.0), rot=(rng.uniform(-4, 4), rng.uniform(-4, 4), 0))
            for a, b in zip(posts, posts[1:]):
                if b - a > 0.2 or (s < 0 and a > 0.8):
                    continue
                p0, p1 = at(a - 0.02, 1.0, s), at(b + 0.02, 1.0, s)
                hull.tube([(p0.x, p0.y, p0.z + 1.75), (p1.x, p1.y, p1.z + 1.75)], [0.22, 0.22], sides=4)
            # a gunport each side, its cannon still hopeful
            for u, t in (((0.5, 0.75),) if s > 0 else ((0.42, 0.75),)):
                with put(frame(u, t, s), beam, dark, bronze, gold):
                    hoop(beam, [[(x * k, y * k, z) for x, y in ((-0.85, -0.85), (0.85, -0.85), (0.85, 0.85), (-0.85, 0.85))] for k, z in ((1.0, -0.1), (0.94, 0.45), (0.74, 0.45), (0.74, -0.1))])
                    dark.box((1.3, 1.3, 0.2), at=(0, 0, 0.14))
                    lathe(bronze, [(0.42, 0.1), (0.34, 1.2), (0.48, 1.35), (0.48, 1.6), (0.3, 1.62)], seg=7, tip=1.2)
        # stem: a heavy curved timber, with gilded trailboards behind the siren
        stem = [(at(0.985, t, 1).y, at(0.985, t, 1).z) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
        beam.loft([[(-0.42, y - 0.5, z), (0.42, y - 0.5, z), (0.34, y + 0.75, z), (-0.34, y + 0.75, z)] for y, z in stem] + [[(-0.42, stem[-1][0] - 0.5, stem[-1][1] + 1.1), (0.42, stem[-1][0] - 0.5, stem[-1][1] + 1.1), (0.34, stem[-1][0] + 0.6, stem[-1][1] + 1.3), (-0.34, stem[-1][0] + 0.6, stem[-1][1] + 1.3)]])
        for s in (-1, 1):
            for u, t, w in ((0.89, 0.94, 1.5),):
                with put(frame(u, t, s) @ Matrix.Rotation(math.radians(90), 4, "Z"), gold):
                    slab_pts = [((x - 0.5) * w * (1 if s > 0 else -1), (z - 0.4) * w * 0.7) for x, z in WAVE_SMALL]
                    gold.loft([[(x, y, 0.0) for x, y in slab_pts], [(x, y, 0.36) for x, y in slab_pts]])
            # head rails sweeping from the bow to the stem
            p0, p1 = at(0.8, 0.9, s, 0.3), at(0.985, 0.8, s)
            beam.tube([tuple(p0), (s * 1.5, p1.y - 0.2, p1.z + 0.3), (s * 0.4, p1.y + 0.5, p1.z - 0.1)], [0.28, 0.24, 0.2], sides=4)
        # bowsprit, snapped short and splintered
        a, b = Vector((0, 2.6, 11.2)), Vector((0, 7.0, 15.6))
        d = (b - a).normalized()
        beam.tube([tuple(a), tuple(b)], [0.75, 0.62], sides=8)
        for k in range(4):
            q = k / 4 * TAU
            o = Vector((math.cos(q) * 0.36, 0, math.sin(q) * 0.36))
            beam.loft([[tuple(b + o * 0.2 - d * 0.1), tuple(b + o * 1.5 - d * 0.1 + Vector((0.2, 0, 0))), tuple(b + o * 1.5 - d * 0.1 - Vector((0.2, 0, 0.1)))]], tip=tuple(b + o + d * (0.7 + 0.5 * (k % 2))))
        lathe(gold, [(0.86, 0), (0.86, 0.4)], at=tuple(a + d * 3.6), rot=(-45, 0, 0), seg=8)
        # the siren
        with put(T(0, stem[3][0] + 0.15, 7.7, rot=(-6, 0, 0), s=1.12), skin, coat, gold, bronze, kelp, beam):
            _siren(skin, coat, gold, bronze, kelp, beam)
        # a cathead each side: one holds a ghost lantern
        for s in (-1, 1):
            q = at(0.74, 1.0, s)
            beam.tube([(q.x - s * 1.2, q.y - 0.3, q.z + 0.25), (q.x + s * 2.4, q.y + 0.6, q.z + 0.7)], [0.36, 0.32], sides=4)
            lathe(bronze, [(0.42, 0), (0.42, 0.3)], at=(q.x + s * 2.0, q.y + 0.5, q.z + 0.65), rot=(0, 80 * s, 14 * s), seg=6)
        q = at(0.74, 1.0, 1)
        _lantern(bronze, glow, None, (q.x + 2.2, q.y + 0.55, q.z + 0.2), s=1.35, seg=5)
        # ghost light in the holes
        for s, u, t in ((1, 0.48, 0.57), (-1, 0.4, 0.45), (-1, 0.71, 0.7), (1, 0.67, 0.33)):
            with put(frame(u, t, s), glow):
                # a spectral face of a flame, licking aft
                glow.loft([[(x, y, z) for x, y in ((-0.42, 0.3), (-0.1, 0.75), (0.4, 0.5), (0.36, -0.2), (0.1, -1.0), (-0.1, -0.4), (-0.3, -0.75))] for z in (-0.5, -0.36)])
        # what grows on the hull
        for s, u, t in ((1, 0.3, 0.2), (1, 0.62, 0.42), (1, 0.84, 0.25), (-1, 0.5, 0.2), (-1, 0.74, 0.38)):
            m = frame(u, t, s)
            barnacles(barn, [(m @ Vector((0, 0, 0.14)), m.to_3x3() @ Vector((0, 0, 1)))], rng, size=0.44, count=3, spread=0.8)
        for s, u, t, ln in ((1, 0.35, 1.0, 4.2), (1, 0.4, 1.0, 2.6), (1, 0.82, 0.96, 3.4), (-1, 0.3, 1.0, 3.6), (-1, 0.6, 1.0, 4.4)):
            k = [at(u, t, s, 0.5) + Vector((0, 0, 0.3)), at(u, t - ln * 0.03, s, 0.65), at(u, t - ln * 0.06, s, 0.62), at(u, t - ln * 0.09, s, 0.5)]
            ribbon(kelp, [tuple(p) for p in k], [0.36, 0.42, 0.34, 0.1], (0, 1, 0), 0.1)

    # ------------------------------------------------------------------ the tomb it came through
    def wall_block(x0, x1, z0, z1, d=1.35, p=stone):
        p.jitter(slab(p, rect(x0 + 0.06, x1 - 0.06, z0 + 0.05, z1 - 0.05), -5.6 - d, -5.6 + d, 0.11, 0.0), 0.03, rng)

    for s in (-1, 1):
        # rows step back from the hole the ship made
        rows = [(0.0, 2.0, 6.0), (2.0, 4.1, 6.6), (4.1, 6.2, 6.4), (6.2, 8.3, 7.4), (8.3, 10.4, 7.9), (10.4, 12.2, 8.9 if s > 0 else 9.6)]
        for i, (z0, z1, x0) in enumerate(rows):
            x0 += rng.uniform(-0.3, 0.3)
            mid = x0 + (10.2 - x0) * (0.42 if i % 2 else 0.6)
            for a, b in ((x0, mid), (mid, 10.2)) if 10.2 - x0 > 2.6 else ((x0, 10.2),):
                wall_block(*sorted((s * a, s * b)), z0, z1, 1.35 - rng.uniform(0, 0.1), stone)
        wall_block(*sorted((s * 10.0, s * 13.0)), -0.1, 1.2, 1.75, carved)
        # the corner pier and its pinnacle, one of them snapped
        x = s * 11.5
        with put(T(x, -5.6, 0), stone, carved):
            for z0, z1 in ((1.1, 5.0), (5.05, 9.0), (9.05, 12.4)):
                cbox(stone, (2.5, 2.5, z1 - z0), at=(0, 0, (z0 + z1) / 2), c=0.1)
            for sx in (-1, 1):
                for sy in (1,):
                    lathe(carved, [(0.32, 1.1), (0.32, 12.2)], at=(sx * 1.22, sy * 1.22, 0), seg=5)
            carved.loft([_sq(1.4, 12.1), _sq(1.75, 12.5), _sq(1.75, 13.0), _sq(1.4, 13.3)])
            if s > 0:
                carved.loft([_sq(1.1, 13.2), _sq(1.1, 14.2)], tip=(0, 0, 18.0))
                for k in range(4):
                    with put(T(rot=(0, 0, 90 * k)), carved):
                        slab(carved, [(-0.9, 13.2), (0.9, 13.2), (0.9, 13.9), (0, 15.0), (-0.9, 13.9)], 0.95, 1.3)
            else:
                v = carved.loft([_sq(1.1, 13.2), _sq(1.1, 14.4)], tip=(0.4, 0.3, 14.9))
                carved.jitter(v[-5:], 0.25, rng)
        # a string course and a lancet niche with a skull, still standing
        slab(carved, rect(*sorted((s * 8.4, s * 10.3)), 8.2, 8.6), -7.15, -4.05)
        sweep(carved, [(s * 8.6 - 0.95, 2.4)] + [(s * 8.6 + px, pz) for px, pz in lancet(0.95, 5.0, 1.7, 2)] + [(s * 8.6 + 0.95, 2.4)], bar(-0.1, 0.3, -4.6, -4.0, 0.08))
        relief_skull(carved, beam, T(s * 8.6, -4.28, 4.6, s=1.35), y0=-0.2, depth=0.3, teeth=0)
    # the rubble it ploughed up, banked against the hull
    for x, y, z, sz, r in ((-5.2, 1.6, 0.6, 2.2, 20), (-4.2, 4.2, 0.5, 1.8, 50), (-6.8, -0.8, 0.8, 2.3, -15), (-7.2, 3.0, 0.35, 1.2, 70), (5.2, 2.2, 0.6, 2.1, -30), (4.0, 4.8, 0.45, 1.6, 12), (6.6, -0.6, 0.8, 2.4, 25), (2.2, 6.0, 0.35, 1.2, -20), (9.6, -2.2, 0.5, 1.6, -40)):
        rot = (rng.uniform(-16, 16), rng.uniform(-16, 16), r)
        if sz > 1.7:
            cbox(carved, (sz, sz * 0.8, sz * 0.75), at=(x, y, z), rot=rot, c=0.1, jit=0.06, rng=rng)
        else:
            carved.jitter(carved.box((sz, sz * 0.8, sz * 0.75), at=(x, y, z), rot=rot), 0.08, rng)
    # a tomb slab tipped up by the keel, and the gold that fell out of the hole
    with put(T(-8.9, 1.4, 0.3, rot=(48, -6, 20)), carved, gold, beam):
        slab(carved, coffin(1.35, -0.4, 5.2), -0.3, 0.3, 0.12)
        sweep(gold, coffin(0.95, 0.2, 4.2), bar(-0.08, 0.08, 0.1, 0.38, 0.03), closed=True)
        relief_skull(carved, beam, T(0, 0.28, 3.2, s=1.1), y0=-0.1, depth=0.22, teeth=0)
    lathe(gold, [(2.0, -0.1), (1.5, 0.5), (0.7, 0.95)], at=(7.4, 1.4, 0), seg=10, squash=(1.0, 0.8), tip=1.1)
    for k in range(5):
        a, r = rng.uniform(0, TAU), rng.uniform(0.5, 2.5)
        coin(gold, (7.4 + math.cos(a) * r, 1.4 + math.sin(a) * r * 0.85, max(0.02, 1.0 - r * 0.5)), 0.32, rng, tilt=28, seg=6, t=0.09)
    hawse = M @ frame(0.9, 0.62, -1) @ Vector((0, 0, 0.2))
    hx, hy, hz = hawse
    with put(M @ frame(0.9, 0.62, -1), beam):
        torus(beam, 0.5, 0.16, at=(0, 0, 0.16), seg=6, sides=3)
    link_chain(bronze, [(hx, hy, hz), (hx - 0.45, hy + 0.3, hz - 0.7), (hx - 1.2, hy + 0.7, 2.4), (hx - 1.5, hy + 0.9, 0.5), (hx - 0.6, hy + 1.1, 0.32), (hx + 1.4, hy + 0.9, 0.32)], size=0.88, thick=0.18, seg=5, sides=3)
    for x, y, z, h in ((9.4, 0.2, 0, 2.8),):
        coral_tree(barn, (x, y, z - 0.1), h, rng, r=0.28, arms=3, levels=1, spread=0.8)
    for x, y, ln in ((-3.4, 6.2, 2.6), (8.6, -2.6, 3.2), (9.1, -2.4, 2.0), (-9.9, -2.6, 3.0)):
        strand(kelp, (x, y, -0.1), ln, rng, width=0.36, steps=4, curl=0.25)
    return [hull, dark, beam, gold, stone, carved, bronze, skin, coat, kelp, barn, glow]


MODELS = {
    "CryptWall1": crypt_wall_1,
    "CryptWall2": crypt_wall_2,
    "CryptPillar": crypt_pillar,
    "CryptPillarBroken": crypt_pillar_broken,
    "CryptArch": crypt_arch,
    "CryptDoor": crypt_door,
    "CryptSconce": crypt_sconce,
    "CryptPath": crypt_path,
    "CryptSpawn": crypt_spawn,
    "CryptPortal": crypt_portal,
    "CryptRock1": crypt_rock(1),
    "CryptRock2": crypt_rock(2),
    "CryptRock3": crypt_rock(3),
    "CryptKelp": crypt_kelp,
    "CryptCoral1": crypt_coral_1,
    "CryptCoral2": crypt_coral_2,
    "CryptBones": crypt_bones,
    "CryptUrn": crypt_urn,
    "CryptShells": crypt_shells,
    "CryptChains": crypt_chains,
    "CryptWeeds": crypt_weeds,
    "CryptBanner": crypt_banner,
    "CryptCandles": crypt_candles,
    "CryptCandelabra": crypt_candelabra,
    "CryptTombstone1": crypt_tombstone_1,
    "CryptTombstone2": crypt_tombstone_2,
    "CryptTreasure": crypt_treasure,
    "CryptSarcophagus": crypt_sarcophagus,
    "CryptStatue": crypt_statue,
    "CryptAnchor": crypt_anchor,
    "CryptTower": crypt_tower,
    "CryptMast": crypt_mast,
    "CryptWreck": crypt_wreck,
}
