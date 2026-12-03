"""Mushroom Hollow's kit: rooms, props and set pieces for a vast fungal cavern at twilight.

Earth and boulder walls bound by twisting roots, giant toadstools for pillars, a gateway of living
roots, bioluminescent teal, violet and amber caps. Same sizes, origins and facing as dungeon.py's
kit, so a room can swap one for the other:

  HollowWall1/2 (RuinWall), HollowPillar, HollowPillarBroken, HollowArch (GateArch), HollowDoor
  (GateDoor, origin on its left edge hinge), HollowLamp (WallTorch, origin on the wall, sticks out
  +Y), HollowPath (12 x 12 tile), HollowSpawn, HollowPortal, HollowRock1-3

Props stand on z = 0 at their base centre. HollowVines and HollowBanner have their origin at the top
centre, against the wall: they hang down -Z and stick out along +Y.

Nothing on a pillar between the floor and the arch reaches past 2.53 from its centre, so an open
door (its outer face 2.55 from the jamb pillar's centre) swings clear of it.
"""

import math

import bmesh
from mathutils import Matrix, Vector

from lowpoly import Piece, rng_for

TAU = math.tau

SOIL = (72, 54, 50)
SOIL_LIGHT = (92, 70, 60)
STONE = (104, 96, 112)
STONE_DARK = (78, 70, 86)
BARK = (112, 80, 58)
BARK_DARK = (78, 54, 44)
STALK = (226, 212, 188)
STALK_DARK = (190, 168, 140)
GILL = (206, 176, 148)
RED = (186, 70, 58)
PLUM = (118, 62, 120)
PLUM_DARK = (78, 42, 86)
OCHRE = (214, 158, 76)
CREAM = (246, 234, 210)
MOSS = (86, 122, 66)
MOSS_LIGHT = (122, 158, 78)
TEAL = (96, 240, 214)
TEAL_DEEP = (38, 108, 112)
VIOLET = (186, 120, 255)
AMBER = (255, 190, 96)

WALL_H = 18.0


# ------------------------------------------------------------------------------- shape helpers


def frame(at, axis=(0, 0, 1), spin=0.0):
    """A matrix whose local +Z points along `axis`, standing on `at`, turned `spin` degrees."""
    z = Vector(axis).normalized()
    q = Vector((0, 0, 1)).rotation_difference(z)
    return Matrix.Translation(at) @ q.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(spin), 4, "Z")


def facing(at, out, up=(0, 0, 1)):
    """A matrix whose local +Y points along `out` (away from a surface) with local +Z near `up`."""
    y = Vector(out).normalized()
    x = y.cross(Vector(up)).normalized()
    z = x.cross(y)
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = x[i], y[i], z[i], at[i]
    return m


def spline(points, steps):
    """`steps` + 1 points on a smooth (Catmull-Rom) curve through `points`."""
    p = [Vector(q) for q in points]
    if len(p) == 2:
        return [tuple(p[0].lerp(p[1], i / steps)) for i in range(steps + 1)]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    n = len(p) - 3
    for i in range(steps + 1):
        u = i / steps * n
        k = min(int(u), n - 1)
        t = u - k
        a, b, c, d = p[k], p[k + 1], p[k + 2], p[k + 3]
        out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out


def lerp(a, b, t):
    return a + (b - a) * t


def sup(c, n):
    return math.copysign(abs(c) ** (2 / n), c)


def revolve(piece, m, profile, seg=12, tip=None, wave=None, n=2.0, flute=0.0, sq=(1.0, 1.0)):
    """A closed solid of rings (radius, z) round frame m's Z axis. `wave` = (count, dr, dz, phase)
    ripples the rings in proportion to how wide they are; `flute` pulls in every other point; n > 2
    squares the rings off."""
    wide = max(r for r, _ in profile)
    rings = []
    for r, z in profile:
        ring = []
        k2 = (r / wide) ** 3
        for k in range(seg):
            a = k / seg * TAU
            rr, zz = r, z
            if wave:
                w = math.sin(wave[0] * a + wave[3])
                rr += wave[1] * w * k2
                zz += wave[2] * w * k2
            if flute and k % 2:
                rr -= flute
            x, y = (math.cos(a), math.sin(a)) if n == 2.0 else (sup(math.cos(a), n), sup(math.sin(a), n))
            ring.append(tuple(m @ Vector((x * rr * sq[0], y * rr * sq[1], zz))))
        rings.append(ring)
    return piece.loft(rings, tip=tuple(m @ Vector(tip)) if tip else None)


def hull(piece, points):
    """The convex hull of some points: faceted rocks."""
    bm = piece.bm
    verts = [bm.verts.new(p) for p in points]
    res = bmesh.ops.convex_hull(bm, input=verts)
    dead = {v for v in res["geom_interior"] + res["geom_unused"] if isinstance(v, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(dead), context="VERTS")
    return [v for v in verts if v.is_valid]


def rock(piece, at, size, rng, n=15, rot=(0, 0, 0), block=0.78, limit=None):
    """A faceted boulder of about `size`; `block` below 1 makes it squarer. `limit` clamps |y|."""
    from lowpoly import euler

    m = Matrix.Translation(at) @ euler(rot)
    turn = rng.uniform(0, TAU)
    pts = []
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        a = i * 2.39996 + turn
        r = math.sqrt(1 - z * z)
        d = (math.cos(a) * r, math.sin(a) * r, z)
        p = m @ Vector([math.copysign(abs(d[k]) ** block, d[k]) * size[k] / 2 * rng.uniform(0.86, 1.0) for k in range(3)])
        if limit:
            p.y = max(-limit, min(limit, p.y))
        pts.append(p)
    return hull(piece, pts)


def cobble(piece, at, size, rng, rot=(0, 0, 0), sides=6, bevel=0.3):
    """A rounded boulder bedded right through a wall, with a worn face on each side of it (along Y)."""
    from lowpoly import euler

    m = Matrix.Translation(at) @ euler(rot)
    hx, hy, hz = (v / 2 for v in size)
    turn = rng.uniform(0.3, 0.7) * TAU / sides
    edge = []
    for k in range(sides):
        a = turn + (k + rng.uniform(-0.2, 0.2)) / sides * TAU
        c, s = math.cos(a), math.sin(a)
        edge.append((sup(c, 3.2) * hx * rng.uniform(0.86, 1.04), sup(s, 3.2) * hz * rng.uniform(0.86, 1.04)))
    rings = []
    for y, k in ((-hy, 0.0), (-(hy - bevel), 1.0), (hy - bevel, 1.0), (hy, 0.0)):
        if k:
            rings.append([tuple(m @ Vector((x, y + rng.uniform(-0.08, 0.08), z))) for x, z in edge])
        else:
            ox, oz = rng.uniform(-0.1, 0.1) * hx, rng.uniform(-0.02, 0.14) * hz
            q = rng.uniform(0.62, 0.74)
            rings.append([tuple(m @ Vector((x * q + ox, y + rng.uniform(-0.1, 0.02) * (1 if y > 0 else -1), z * q + oz))) for x, z in edge])
    return piece.loft(rings)


def root(piece, points, r0, r1, steps, rng, sides=6, knot=0.14, pointed=False, lobes=2):
    """A gnarled root: a smooth swept tube whose girth swells and whose section isn't round."""
    pts = spline(points, steps)
    phase = rng.uniform(0, TAU)
    radii = []
    for i in range(steps + 1):
        t = i / steps
        r = lerp(r0, r1, t) * (1 + rng.uniform(-knot, knot))
        radii.append(lambda a, r=r, i=i: r * (1 + 0.13 * math.cos(lobes * a + phase + i * 0.5)))
    if pointed:
        piece.tube(pts[:-1], radii[:-1], sides=sides, tip=pts[-1])
    else:
        piece.tube(pts, radii, sides=sides)
    return pts


def braid(piece, points, r0, r1, steps, rng, strands=2, sides=5, turns=3.0, spread=0.62, phase=0.0):
    """Roots twisted round each other along a path. `spread` is how far each strand sits from the
    middle, as a share of its radius."""
    mid = [Vector(p) for p in spline(points, steps)]
    for s in range(strands):
        pts, u_prev = [], None
        for i, p in enumerate(mid):
            d = (mid[min(i + 1, steps)] - mid[max(i - 1, 0)]).normalized()
            ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
            u = (u_prev - d * u_prev.dot(d)).normalized() if u_prev is not None else d.cross(ref).normalized()
            u_prev = u
            v = d.cross(u)
            t = i / steps
            a = s / strands * TAU + t * turns * TAU + phase
            pts.append(tuple(p + (u * math.cos(a) + v * math.sin(a)) * lerp(r0, r1, t) * spread))
        radii = [lerp(r0, r1, i / steps) * 0.72 * (1 + rng.uniform(-0.1, 0.1)) for i in range(steps + 1)]
        piece.tube(pts, radii, sides=sides)


# ------------------------------------------------------------------------------- fungi

# cap outlines: (radius, height) from the inside of the underside, round the rim and up the top,
# as shares of the cap's radius and height (the rim sits at 0)
CAPS = {
    "dome": [(0.24, 0.16), (0.85, 0.02), (0.97, -0.04), (1.0, 0.1), (0.94, 0.38), (0.77, 0.66), (0.52, 0.86), (0.25, 0.97)],
    "flat": [(0.2, 0.3), (0.86, 0.04), (0.97, -0.06), (1.0, 0.1), (0.9, 0.4), (0.62, 0.64), (0.34, 0.78), (0.16, 0.94)],
    "bell": [(0.22, 0.14), (0.84, 0.02), (0.98, -0.03), (1.0, 0.05), (0.86, 0.26), (0.66, 0.52), (0.4, 0.76), (0.2, 0.92)],
    "small": [(0.24, 0.12), (0.9, 0.0), (1.0, 0.1), (0.86, 0.5), (0.46, 0.88)],
    "mid": [(0.26, 0.1), (0.92, 0.0), (1.0, 0.12), (0.66, 0.72)],
    "tiny": [(0.3, 0.06), (1.0, 0.0), (0.74, 0.62)],
}


def cap(piece, m, r, h, kind="dome", seg=14, wave=None):
    prof = [(a * r, b * h) for a, b in CAPS[kind]]
    revolve(piece, m, prof, seg=seg, tip=(0, 0, h), wave=wave)


def cap_spot(m, r, h, kind, t, ang):
    """A frame standing on a cap's top, t from 0 (rim) to 1 (crown), at `ang` degrees."""
    prof = [(a * r, b * h) for a, b in CAPS[kind]]
    first = max(range(len(prof)), key=lambda i: prof[i][0])
    prof = prof[first:] + [(0.0, h)]
    u = t * (len(prof) - 1)
    k = min(int(u), len(prof) - 2)
    (r0, z0), (r1, z1) = prof[k], prof[k + 1]
    rr, zz = lerp(r0, r1, u - k), lerp(z0, z1, u - k)
    nr, nz = z1 - z0, r0 - r1
    a = math.radians(ang)
    p = m @ Vector((math.cos(a) * rr, math.sin(a) * rr, zz))
    nrm = m.to_3x3() @ Vector((math.cos(a) * nr, math.sin(a) * nr, nz))
    return frame(p, nrm)


def wart(piece, m, r, h, seg=6, sink=0.3):
    """A low round bump standing on frame m's XY plane (its skirt buried below it)."""
    revolve(piece, m, [(r, -sink * r), (r * 0.82, h * 0.62)], seg=seg, tip=(0, 0, h))


def spots(piece, m, r, h, kind, rng, rows, size, seg=6):
    """Warts scattered over a cap: `rows` of (t, how many, scale)."""
    for t, count, k in rows:
        off = rng.uniform(0, 360)
        for i in range(count):
            f = cap_spot(m, r, h, kind, t + rng.uniform(-0.04, 0.04), off + (i + rng.uniform(-0.22, 0.22)) * 360 / count)
            s = size * k * rng.uniform(0.8, 1.15)
            wart(piece, f @ Matrix.Translation((0, 0, -0.04 * r)), s, s * 0.42 + 0.04 * r, seg=seg)


def gills(piece, m, r, h, kind="dome", n=16, inner=0.22, deep=0.1):
    """Pleated gills under a cap (made with the same r, h, kind)."""
    (a0, b0), (a1, b1) = CAPS[kind][0], CAPS[kind][1]

    def under(a):
        return lerp(b0, b1, (a - a0) / (a1 - a0)) * h

    rings = []
    for a, low, high in ((0.84, 0.0, -0.1 * r), (0.84, 0.35, 0.05), (0.56, 1.0, 0.2), (inner, 0.75, 0.15)):
        ring = []
        for k in range(n * 2):
            ang = k / (n * 2) * TAU
            z = under(a) - (low if k % 2 else high) * deep * r if high >= 0 else under(a) + 0.06 * r
            ring.append(tuple(m @ Vector((math.cos(ang) * a * r, math.sin(ang) * a * r, z))))
        rings.append(ring)
    piece.loft(rings)


def stalk(piece, at, top, r0, r1, sides=7, steps=4, bend=(0, 0, 0), bulb=1.35):
    """A stalk from `at` to `top`, fatter at the foot."""
    a, b = Vector(at), Vector(top)
    mid = (a + b) / 2 + Vector(bend)
    pts = spline([a, mid, b], steps)
    radii = []
    for i in range(steps + 1):
        t = i / steps
        radii.append(lerp(r0, r1, t) * (1 + (bulb - 1) * max(0.0, 1 - t * 3)))
    piece.tube(pts, radii, sides=sides)
    return (Vector(pts[-1]) - Vector(pts[-2])).normalized()


def toadstool(stem, top, at, height, r, h, kind="small", seg=8, lean=(0.0, 0.0), r_stem=None, sides=5, steps=2, under=None, gill_n=0, wave=None, straight=0.35):
    """A whole mushroom: its stalk in `stem`, its cap in `top`, gills in `under`. Returns the cap's
    frame. `height` is to the rim."""
    r_stem = r_stem or r * 0.26
    head = Vector((at[0] + lean[0], at[1] + lean[1], at[2] + height))
    axis = Vector((lean[0] * straight, lean[1] * straight, height))
    m = frame(head, axis)
    inside = CAPS[kind][0][1] * h + 0.12 * h
    tip = m @ Vector((0, 0, inside))
    stalk(stem, (at[0], at[1], at[2] - 0.12), tip, r_stem, r_stem * 0.72, sides=sides, steps=steps, bend=(-lean[0] * 0.25, -lean[1] * 0.25, 0))
    cap(top, m, r, h, kind, seg=seg, wave=wave)
    if under is not None and gill_n:
        gills(under, m, r, h, kind, n=gill_n, inner=max(0.2, r_stem / r * 0.6))
    return m


def shelf(piece, m, w, d, t, seg=6, under=None, droop=0.12, back=0.3):
    """A bracket fungus growing out of frame m's local +Y, its back buried behind the origin."""
    arc = [math.pi * k / seg for k in range(seg + 1)]

    def ring(sw, sd, z, dz=0.0):
        pts = [(math.cos(a) * w * sw, math.sin(a) * d * sd, z - dz * math.sin(a)) for a in arc]
        pts += [(-w * sw * 0.8, -back, z), (w * sw * 0.8, -back, z)]
        return [tuple(m @ Vector(p)) for p in pts]

    piece.loft([ring(0.92, 0.9, -0.1 * t, droop * d), ring(1.0, 1.0, 0.14 * t, droop * d), ring(0.62, 0.56, t, 0)])
    if under is not None:
        back -= 0.05
        under.loft([ring(0.6, 0.6, -0.5 * t, droop * d * 0.5), ring(0.84, 0.8, -0.02 * t, droop * d)])


def moss_pad(piece, at, w, d, h, rng, seg=8, sink=0.18, axis=(0, 0, 1)):
    """A soft uneven cushion of moss."""
    m = frame(at, axis, rng.uniform(0, 40) if abs(w - d) < 0.3 * w else 0)
    f = [rng.uniform(0.82, 1.1) for _ in range(seg)]
    rings = []
    for k, z in ((1.0, -sink), (0.84, h * 0.6)):
        rings.append([tuple(m @ Vector((math.cos(i / seg * TAU) * w / 2 * k * f[i], math.sin(i / seg * TAU) * d / 2 * k * f[(i * 3) % seg], z + rng.uniform(-0.06, 0.06) * h))) for i in range(seg)])
    piece.loft(rings, tip=tuple(m @ Vector((0, 0, h))))


def drape(piece, a, b, out, drops, rng, thick=0.16, bulge=0.12, over=0.35, step=0.68):
    """Moss hanging over an edge from point a to point b, `out` facing away from the wall, with
    ragged points hanging `drops` (min, max) down."""
    a, b, out = Vector(a), Vector(b), Vector(out).normalized()
    n = max(3, int((b - a).length / step))
    front, back = [], []
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t)
        edge = 1.0 if 0 < i < n else 0.45
        long = (rng.uniform(0.72, 1.0) if i % 2 else rng.uniform(0.3, 0.55)) * edge
        drop = lerp(drops[0], drops[1], long)
        up = Vector((0, 0, over * (0.8 + 0.2 * (i % 2))))
        front.append([p + up - out * 0.25, p + out * (thick + bulge * edge) + up * 0.45, p + out * (thick + bulge * 0.6 * edge) - Vector((0, 0, drop * 0.55)), p + out * thick * 0.55 - Vector((0, 0, drop))])
        back.append([p - out * 0.25 - Vector((0, 0, 0.05)), p - out * 0.12 - Vector((0, 0, drop * 0.4)), p - out * 0.05 - Vector((0, 0, drop * 0.55)), p - Vector((0, 0, drop))])
    rings = []
    for f, k in zip(front, back):
        rings.append([tuple(v) for v in f + [k[3], k[1]]])
    piece.loft(rings)


def thread(piece, at, length, rng, r=0.04, sides=3, bead=None, sway=0.15, bead_r=0.1):
    """A hanging mycelium thread, with an optional glowing bead on its end."""
    x, y, z = at
    dx, dy = rng.uniform(-sway, sway), rng.uniform(-sway, sway)
    end = (x + dx, y + dy, z - length)
    piece.tube([(x, y, z), (x + dx * 0.9, y + dy * 0.9, z - length * 0.5), end], [r * 1.5, r, r * 0.7], sides=sides)
    if bead is not None:
        drop(bead, end, bead_r)


def drop(piece, at, r, seg=5):
    """A bead or dewdrop (an eight-ish sided gem)."""
    x, y, z = at
    ring = [(x + math.cos(k / seg * TAU) * r, y + math.sin(k / seg * TAU) * r, z) for k in range(seg)]
    ring2 = [(p[0], p[1], z - r * 0.5) for p in ring]
    low = [(x + (p[0] - x) * 0.5, y + (p[1] - y) * 0.5, z - r * 1.2) for p in ring]
    top = [(x + (p[0] - x) * 0.35, y + (p[1] - y) * 0.35, z + r * 0.9) for p in ring]
    piece.loft([low, ring2, ring, top])


def frond(piece, at, heading, length, rise, width, rng, steps=7):
    """A serrated fern frond arching out from `at` towards `heading` degrees."""
    a = math.radians(heading)
    out = Vector((math.cos(a), math.sin(a), 0))
    side = Vector((-out.y, out.x, 0))
    base = Vector(at)
    rings = []
    for i in range(steps):
        t = i / steps
        p = base + out * length * (t ** 0.9) + Vector((0, 0, rise * math.sin(t * 2.3)))
        w = width * math.sin(min(1.0, t * 1.5 + 0.16) * math.pi / 2) * (1 - t * 0.72) * (1.0 if i % 2 else 0.42)
        if i == 0:
            w = width * 0.1
        back = out * length * (0.07 if i % 2 else 0.0)
        rings.append([tuple(p + side * w - back - Vector((0, 0, w * 0.28))), tuple(p + Vector((0, 0, 0.06))), tuple(p - side * w - back - Vector((0, 0, w * 0.28))), tuple(p - Vector((0, 0, 0.05)))])
    end = base + out * length + Vector((0, 0, rise * math.sin(2.3) - 0.05))
    piece.loft(rings, tip=tuple(end))


def blade(piece, at, heading, lean, h, w):
    """A grass blade."""
    a = math.radians(heading)
    o = (math.cos(a), math.sin(a))
    s = (-o[1], o[0])
    rings = []
    for t in (0.0, 0.5):
        cx, cy, ww = at[0] + o[0] * lean * t * t, at[1] + o[1] * lean * t * t, w * (1 - t * 0.5)
        z = at[2] + h * t - (0.1 if t == 0 else 0)
        rings.append([(cx + s[0] * ww, cy + s[1] * ww, z), (cx - s[0] * ww, cy - s[1] * ww, z), (cx + o[0] * ww * 0.6, cy + o[1] * ww * 0.6, z)])
    piece.loft(rings, tip=(at[0] + o[0] * lean, at[1] + o[1] * lean, at[2] + h))


def sleeve(piece, rings):
    """A closed tube of rings that meets itself (hollow logs, hoops): the last ring joins the first."""
    v = [[piece.bm.verts.new(Vector(p)) for p in r] for r in rings]
    n = len(rings[0])
    for a, b in zip(v, v[1:] + v[:1]):
        for i in range(n):
            j = (i + 1) % n
            piece.bm.faces.new((a[i], a[j], b[j], b[i]))


# ------------------------------------------------------------------------------- walls


def wall(seed):
    def make():
        rng = rng_for("HollowWall", seed)
        soil = Piece("Soil", "Ground", SOIL, collide="Box")
        stone = Piece("Stone", "Slate", STONE, collide="Box")
        dark = Piece("StoneDark", "Rock", STONE_DARK, collide="None")
        roots = Piece("Roots", "Wood", BARK, collide="None")
        moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
        fungi = Piece("Fungi", "SmoothPlastic", OCHRE if seed == 1 else (204, 106, 74), collide="None")
        pale = Piece("Pale", "SmoothPlastic", STALK, collide="None")
        glow = Piece("Glow", "Neon", TEAL if seed == 1 else VIOLET, collide="None")
        half, nx, nz = 6.5, 6, 6
        xs = [-half + 2 * half * i / nx for i in range(nx + 1)]
        tops = [16.5 + rng.uniform(-0.8, 0.8) for _ in xs]
        # strata: every other level juts out a little, so the packed earth reads in layers
        hd = {s: [[(0.92 + (0.3 if k % 2 else 0.0) + rng.uniform(-0.12, 0.14)) * (0.8 if k == nz else 1) for _ in xs] for k in range(nz + 1)] for s in (1, -1)}
        rings = []
        for k in range(nz + 1):
            ring = []
            for s in (1, -1):
                for i in range(nx + 1) if s == 1 else reversed(range(nx + 1)):
                    z = tops[i] * k / nz - (0.15 if k == 0 else 0) + (rng.uniform(-0.25, 0.25) if 0 < k < nz else 0)
                    ring.append((xs[i], s * hd[s][k][i], z))
            rings.append(ring)
        soil.loft(rings)

        def top_at(x):
            u = max(0.0, min((x + half) / (2 * half) * nx, nx - 1e-6))
            i = int(u)
            return lerp(tops[i], tops[i + 1], u - i)

        def face(x, z, s):
            u = max(0.0, min((x + half) / (2 * half) * nx, nx - 1e-6))
            w = max(0.0, min(z / top_at(x) * nz, nz - 1e-6))
            i, k = int(u), int(w)
            lo = lerp(hd[s][k][i], hd[s][k][i + 1], u - i)
            hi = lerp(hd[s][k + 1][i], hd[s][k + 1][i + 1], u - i)
            return lerp(lo, hi, w - k)

        # a footing of big boulders, a broken second course, and clusters bedded higher up
        x, big = -half + 0.06, 0
        while x < half - 0.9:
            w = min(rng.uniform(2.4, 3.4), half - 0.06 - x)
            if half - x - w < 2.0:
                w = half - 0.06 - x
            h = rng.uniform(2.5, 3.5)
            cobble(stone if big % 2 == 0 else dark, (x + w / 2, rng.uniform(-0.04, 0.04), h / 2 - 0.25), (w + 0.12, rng.uniform(3.3, 3.55), h), rng, rot=(0, rng.uniform(-3, 3), 0), sides=6, bevel=0.45)
            x += w
            big += 1
        for k, (bx, bz, w, h) in enumerate(
            ((-4.9, 4.1, 2.6, 1.9), (1.3, 3.9, 2.5, 1.7), (4.8, 4.2, 2.4, 2.0), (-1.4, 9.0, 2.6, 1.9), (4.9, 11.4, 2.4, 2.2), (-5.2, 13.2, 2.0, 1.7), (0.6, 14.6, 2.6, 1.9))
            if seed == 1
            else ((-4.3, 4.0, 2.5, 1.8), (-1.8, 3.9, 1.8, 1.5), (3.6, 4.1, 2.9, 2.0), (0.3, 7.2, 2.4, 1.8), (5.2, 8.0, 2.0, 1.7), (-4.9, 10.2, 2.6, 2.1), (2.6, 13.4, 2.5, 1.9))
        ):
            cobble(dark if k % 2 else stone, (bx, 0, bz), (w * 1.06, rng.uniform(3.0, 3.4), h * 1.06), rng, rot=(0, rng.uniform(-12, 12), 0), sides=5 + k % 2, bevel=0.4)

        def hug(path, s, lift):
            return [(px, s * (face(px, pz, s) + lift), pz) for px, pz in path]

        # the great root: two strands climbing one face, over the top and down the other
        m = 1 if seed == 1 else -1
        up = [(m * p, q) for p, q in ((-5.0, -0.4), (-4.1, 3.2), (-1.9, 6.6), (0.6, 9.4), (2.5, 12.6), (3.1, 15.6))]
        down = [(m * p, q) for p, q in ((3.4, 15.2), (2.2, 12.2), (-0.4, 9.2), (-1.8, 5.6), (-2.6, 2.6), (-4.6, -0.4))]
        over = (m * 3.4, 0.0, top_at(m * 3.4) + 0.5)
        braid(roots, hug(up, 1, 0.2) + [over] + hug(down, -1, 0.2), 0.8, 0.68, 17, rng, turns=3.5, sides=5, spread=0.56)
        # thinner roots spilling down from the turf and crossing it
        for s in (1, -1):
            for path, r in (
                (((-4.0, 16.4), (-4.9, 13.4), (-3.1, 10.4), (-3.9, 6.4)), 0.42),
                (((5.0, 16.0), (5.3, 12.4), (3.5, 8.6), (4.4, 5.0), (3.3, 0.6)), 0.46),
            ):
                flip = m * s
                root(roots, hug([(flip * px, pz) for px, pz in path], s, 0.16), r, 0.1, 4, rng, sides=4, pointed=True)
        # turf over the ragged top, hanging down both faces
        for i in range(5):
            x = -5.1 + i * 2.55 + rng.uniform(-0.3, 0.3)
            moss_pad(moss, (x, rng.uniform(-0.12, 0.12), top_at(x) - 0.1), rng.uniform(2.7, 3.3), 2.7, rng.uniform(0.5, 0.85), rng, seg=7, sink=0.5)
        for s in (1, -1):
            for x0, x1, d in ((-5.4, -2.6, 2.6), (3.4, 5.6, 3.0)):
                x0, x1 = (x0 * m * s, x1 * m * s) if m * s > 0 else (x1 * m * s, x0 * m * s)
                z0, z1 = top_at(x0) - 0.35, top_at(x1) - 0.35
                y0, y1 = (max(face(x, z - k * 0.5, s) for k in range(5)) - 0.1 for x, z in ((x0, z0), (x1, z1)))
                drape(moss, (x0, s * y0, z0), (x1, s * y1, z1), (0, s, 0), (0.6, d), rng)
            # bracket fungi in a stepped group
            gx, gz = (2.6, 5.9) if seed == 1 else (-1.2, 9.2)
            for j, (dx, dz, k) in enumerate(((0, 0, 1.0), (0.95, 1.1, 0.78), (-0.35, 2.1, 0.58))):
                x, z = (gx + dx) * s, gz + dz
                f = facing((x, s * (face(x, z, s) - 0.05), z), (0.0, s, 0.0))
                shelf(fungi, f, 1.15 * k, 1.1 * k, 0.46 * k, seg=5, under=pale if j < 1 else None)
            # little glowing caps leaning out of the seams
            for gx, gz, k in ((-1.2, 5.3, 1.0), (-0.6, 4.9, 0.7), (4.5, 8.4, 0.9)) if seed == 1 else ((1.5, 5.3, 1.0), (2.1, 4.9, 0.7), (-3.2, 12.3, 0.9)):
                x, z = gx * s, gz
                y = s * face(x, z, s)
                f = frame((x + 0.1, y + s * 0.5 * k, z + 0.42 * k), (0.1, s * 0.45, 1.0))
                cap(glow, f, 0.5 * k, 0.4 * k, "tiny", seg=6)
                pale.tube([(x, y - s * 0.2, z - 0.35 * k), (x + 0.03, y + s * 0.4 * k, z - 0.1 * k), tuple(f @ Vector((0, 0, 0.12 * k)))], [0.17 * k, 0.15 * k, 0.12 * k], sides=3)
        # toadstools up on the turf
        for x, y, hh, r in ((-1.2 * m, 0.3, 0.85, 0.85), (0.2 * m, -0.4, 0.6, 0.6)):
            toadstool(pale, fungi, (x, y, top_at(x) + 0.35), hh, r, r * 0.75, "tiny", seg=7, lean=(0.12, -0.1), r_stem=0.2, sides=4, steps=2)
        # the game's walls are 4 thick: nothing sticks out past their faces
        for p in (roots, moss, fungi, pale, glow):
            for v in p.bm.verts:
                if abs(v.co.y) > 1.3:
                    v.co.y = math.copysign(min(2.02, 1.3 + (abs(v.co.y) - 1.3) * 0.72), v.co.y)
        return [soil, stone, dark, roots, moss, fungi, pale, glow]

    return make


# ------------------------------------------------------------------------------- pillars

PILLAR_N = 5.0  # how square the stalk is


def squircle(hw, n, count, shift=0.0):
    """`count` points spaced evenly along a rounded square."""
    dense = [(sup(math.cos(i / 720 * TAU), n) * hw, sup(math.sin(i / 720 * TAU), n) * hw) for i in range(720)]
    run = [0.0]
    for i in range(720):
        run.append(run[-1] + math.dist(dense[i], dense[(i + 1) % 720]))
    out, j = [], 0
    for k in range(count):
        want = (k + shift) / count * run[-1]
        while run[j + 1] < want:
            j += 1
        t = (want - run[j]) / max(1e-9, run[j + 1] - run[j])
        p, q = dense[j], dense[(j + 1) % 720]
        out.append((lerp(p[0], q[0], t), lerp(p[1], q[1], t)))
    return out


def _pillar_shaft(stem, rng, rows, seg=28, crown=None):
    """The stalk's fluted, rounded-square shaft through rows of (z, half width). Its flutes wander and
    vary in depth, like fibres."""
    deep = [rng.uniform(0.1, 0.3) if k % 2 else rng.uniform(0.0, 0.05) for k in range(seg)]
    rings = []
    for i, (z, hw) in enumerate(rows):
        ring = []
        drift = rng.uniform(0.3, 0.7)
        for k, (x, y) in enumerate(squircle(hw, PILLAR_N, seg, drift)):
            d = deep[k] * rng.uniform(0.6, 1.0) * (0.35 if i in (0, len(rows) - 1) else 1.0)
            q = 1 - d / hw
            zz = z + rng.uniform(-0.12, 0.12)
            if crown:
                zz, q2 = crown(i, k, math.atan2(y, x), zz)
                q *= q2
            ring.append((x * q, y * q, zz))
        rings.append(ring)
    stem.loft(rings)


def _pillar_roots(roots, moss, rng, tall=1.0):
    """Roots gripping the foot of a stalk: up its sides, with toes splaying flat over the floor, and
    two long ones climbing round its corners."""
    for k in range(8):
        a = k / 8 * TAU + TAU / 16 + rng.uniform(-0.08, 0.08)
        c, s = math.cos(a), math.sin(a)
        side = rng.uniform(-0.3, 0.3)
        sx, sy = sup(c, PILLAR_N), sup(s, PILLAR_N)
        top = rng.uniform(1.5, 2.6) * tall
        q = (-s * side, c * side)
        pts = [(sx * 2.0 - q[0], sy * 2.0 - q[1], top), (sx * 2.24, sy * 2.24, 1.0), (sx * 2.36 + q[0], sy * 2.36 + q[1], 0.3), (sx * 2.95 + q[0] * 2, sy * 2.95 + q[1] * 2, -0.1)]
        root(roots, pts, 0.36, 0.38, 4, rng, sides=4, knot=0.1, lobes=1, pointed=True)
    for turn, sign, reach in ((50, 1, 9.6), (225, 1, 7.2)):
        pts = []
        for i in range(8):
            t = i / 7
            a = math.radians(turn + sign * (t * 150 - 20 + 16 * math.sin(t * 9)))
            c, s = math.cos(a), math.sin(a)
            q = 2.33 / (abs(c) ** 5 + abs(s) ** 5) ** 0.2
            pts.append((c * q, s * q, t * reach * tall - 0.1))
        root(roots, pts, 0.48, 0.16, 10, rng, sides=5, knot=0.1, pointed=True)
    for v in roots.bm.verts:
        if v.co.z > 0.3:
            v.co.x, v.co.y = max(-2.5, min(2.5, v.co.x)), max(-2.5, min(2.5, v.co.y))
    for k in range(4):
        a = k / 4 * TAU + TAU / 8
        moss_pad(moss, (math.cos(a) * 2.95, math.sin(a) * 2.95, 0.02), 1.7, 1.3, 0.22, rng, seg=6, sink=0.2)


def pillar():
    """A giant toadstool for a pillar: a squared-off fluted stalk, a torn ring under pleated gills and a
    spotted cap that crowns the wall. Everything below 15.4 keeps within 2.53 of the middle (toes on
    the floor aside), so doors and lamps clear it."""
    rng = rng_for("HollowPillar")
    stem = Piece("Stalk", "Sand", STALK, collide="Box")
    gill = Piece("Gills", "SmoothPlastic", GILL, collide="None")
    roots = Piece("Roots", "Wood", BARK, collide="None")
    top = Piece("Cap", "SmoothPlastic", RED, collide="None")
    spot = Piece("Spots", "SmoothPlastic", CREAM, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    glow = Piece("Glow", "Neon", TEAL, collide="None")
    _pillar_shaft(stem, rng, [(-0.15, 2.4), (2.6, 2.36), (6.4, 2.36), (11.3, 2.44), (12.0, 2.52), (12.35, 2.38), (15.2, 2.3), (17.2, 2.1)])
    _pillar_roots(roots, moss, rng)
    m = frame((0, 0, 16.75), (0.05, -0.03, 1))
    r, h = 3.8, 2.9
    cap(top, m, r, h, "dome", seg=18, wave=(5, 0.1, 0.1, 0.6))
    gills(gill, m, r, h, "dome", n=15, inner=0.5, deep=0.16)
    spots(spot, m, r, h, "dome", rng, ((0.2, 6, 0.85), (0.5, 5, 1.1)), 0.54)
    # the torn ring under the gills
    revolve(stem, Matrix.Translation((0, 0, 0)), [(2.0, 15.62), (2.9, 15.48), (3.12, 15.56), (2.62, 16.0), (2.1, 16.2)], seg=16, wave=(5, 0.16, 0.0, 1.0))
    # glowing buttons and moss up the corners
    for k, (z, a) in enumerate(((6.2, 133), (4.6, 318))):
        for j, (dz, da, q) in enumerate(((0, 0, 1.0), (-0.62, 9, 0.7))):
            t = math.radians(a + da)
            x, y = sup(math.cos(t), PILLAR_N) * 2.22, sup(math.sin(t), PILLAR_N) * 2.22
            f = frame((x, y, z + dz), (math.cos(t), math.sin(t), 1.3))
            cap(glow, f, 0.34 * q, 0.28 * q, "tiny", seg=6)
            stem.tube([(x * 0.85, y * 0.85, z + dz - 0.3), tuple(f @ Vector((0, 0, 0.06)))], [0.12 * q, 0.1 * q], sides=3)
    moss_pad(moss, (-0.5, 0.3, 19.3), 3.2, 2.7, 0.55, rng, seg=8, sink=0.5)
    for a, w in ((20, 0.6), (200, 0.7)):
        t = math.radians(a)
        p = m @ Vector((math.cos(t) * (r + 0.02), math.sin(t) * (r + 0.02), 0.45))
        u = Vector((-math.sin(t), math.cos(t), 0))
        drape(moss, p - u * w * 1.6, p + u * w * 1.6, (math.cos(t), math.sin(t), 0), (0.2, 0.95), rng, thick=0.1, bulge=0.1, over=0.3)
    return [stem, gill, roots, top, spot, moss, glow]


def pillar_broken():
    """A snapped toadstool: a splintered stump, its cap fallen beside it in chunks."""
    rng = rng_for("HollowPillarBroken")
    stem = Piece("Stalk", "Sand", STALK, collide="Hull")
    inner = Piece("Flesh", "SmoothPlastic", CREAM, collide="None")
    gill = Piece("Gills", "SmoothPlastic", GILL, collide="None")
    roots = Piece("Roots", "Wood", BARK, collide="None")
    top = Piece("Cap", "SmoothPlastic", RED, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    glow = Piece("Glow", "Neon", TEAL, collide="None")
    fungi = Piece("Fungi", "SmoothPlastic", OCHRE, collide="None")
    # the shaft, its torn top higher at the back
    def tear(i, k, a, z):
        if i < 3:
            return z, 1.0
        t = 7.6 - math.sin(a - 0.5) * 1.3 + (0.75 if k % 3 == 0 else -0.35) + rng.uniform(-0.2, 0.2)
        return (t, 1.0) if i == 3 else (t - 1.05, 1.0)

    _pillar_shaft(stem, rng, [(-0.15, 2.4), (2.6, 2.36), (5.4, 2.34), (0, 2.32), (0, 1.8)], crown=tear)
    # pale fibrous flesh inside the break
    for i in range(6):
        a = i / 5 * TAU
        d = 1.0 if i else 0.0
        z = 6.6 - math.sin(a - 0.5) * 0.7
        inner.tube([(math.cos(a) * d, math.sin(a) * d, 4.6), (math.cos(a) * d * 1.08, math.sin(a) * d * 1.08, z)], [0.7, 0.55], sides=4, tip=(math.cos(a) * d * 1.1, math.sin(a) * d * 1.1, z + rng.uniform(0.5, 1.1)))
    _pillar_roots(roots, moss, rng, tall=0.75)
    # half the cap leaning on the stump, gills out, and a chunk lying on its back
    wedge_cap(top, gill, frame((1.3, 3.55, 2.1), (-0.25, 1.0, 0.42), 8), 3.2, 2.3, 188, 9, rng)
    wedge_cap(top, gill, frame((-4.3, -1.0, 0.95), (0.25, 0.3, -1), 30), 2.1, 1.15, 130, 6, rng)
    big = frame((1.3, 3.55, 2.1), (-0.25, 1.0, 0.42), 8)
    for t, ang in ((0.16, -60), (0.2, 4), (0.15, 58), (0.5, -30)):
        wart(inner, cap_spot(big, 3.2, 2.3, "dome", t, ang) @ Matrix.Translation((0, 0, -0.06)), 0.42, 0.22, seg=6)
    for x, y, s in ((-3.3, 2.9, 0.75), (3.9, -2.2, 0.6)):
        rock(top, (x, y, s * 0.3), (s * 1.7, s * 1.2, s), rng, n=10, rot=(rng.uniform(-20, 20), 10, rng.uniform(0, 90)))
    for x, y, hh, q in ((3.1, 2.75, 0.9, 1.0), (3.55, 2.3, 0.55, 0.7), (-2.9, -2.8, 0.75, 0.9), (-3.4, -2.4, 0.45, 0.6)):
        toadstool(inner, glow, (x, y, 0), hh, 0.5 * q, 0.4 * q, "tiny", seg=7, lean=(0.1 * x / 3, 0.1 * y / 3), r_stem=0.16 * q, sides=4)
    for deg, z, k in ((262, 3.6, 1.0), (276, 4.4, 0.72), (254, 5.0, 0.5)):
        t = math.radians(deg)
        c, n = math.cos(t), math.sin(t)
        q = 2.25 / (abs(c) ** 5 + abs(n) ** 5) ** 0.2
        shelf(fungi, facing((c * q, n * q, z), (round(c), round(n), 0)), 0.95 * k, 0.95 * k, 0.42 * k, seg=6, under=inner)
    return [stem, inner, gill, roots, top, moss, glow, fungi]


def wedge_cap(top, gill, m, r, h, sweep, seg, rng):
    """A broken piece of cap: `sweep` degrees of it round frame m's Z, gills underneath."""
    half = math.radians(sweep) / 2
    prof = CAPS["dome"][1:]

    def slice_(a):
        pts = [(x * r, z * h) for x, z in prof] + [(0.04 * r, h), (0.04 * r, h * 0.3)]
        return [tuple(m @ Vector((math.cos(a) * p, math.sin(a) * p, z))) for p, z in pts]

    top.loft([slice_(lerp(-half, half, i / seg) + (rng.uniform(-0.05, 0.05) if 0 < i < seg else 0)) for i in range(seg + 1)])
    n = seg * 2

    def blade_(a, k):
        d = 0.02 if k % 2 else 0.2
        pts = [(0.83 * r, 0.12 * h), (0.83 * r, -0.02 * h), (0.5 * r, 0.1 * h - d), (0.1 * r, 0.22 * h - d * 0.7), (0.1 * r, 0.42 * h)]
        return [tuple(m @ Vector((math.cos(a) * p, math.sin(a) * p, z))) for p, z in pts]

    gill.loft([blade_(lerp(-half * 0.97, half * 0.97, i / n), i) for i in range(n + 1)])


# ------------------------------------------------------------------------------- lamp


def lamp():
    """A bracket fungus on a wall or pillar, holding a cluster of glowing caps."""
    rng = rng_for("HollowLamp")
    bark = Piece("Bracket", "SmoothPlastic", (158, 92, 62), collide="None")
    rim = Piece("Rim", "SmoothPlastic", CREAM, collide="None")
    stem = Piece("Stalks", "SmoothPlastic", STALK, collide="None")
    amber = Piece("Amber", "Neon", AMBER, collide="None", neon_light={"range": 18, "brightness": 1.4})
    teal = Piece("Teal", "Neon", TEAL, collide="None")
    hood = Piece("Hoods", "SmoothPlastic", (150, 84, 48), collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    # brackets in three tiers: the shelf the lamp caps stand on, and smaller ones stepping down
    for x, z, k in ((0.0, -0.45, 1.0), (-0.35, -1.0, 0.68), (0.3, -1.45, 0.46)):
        f = facing((x, 0.0, z), (0, 1, 0))
        shelf(bark, f, 1.15 * k, 1.5 * k, 0.42 * k, seg=8, droop=0.06)
        shelf(rim, f @ Matrix.Translation((0, 0.0, -0.1 * k)), 1.22 * k, 1.58 * k, 0.17 * k, seg=8, droop=0.06, back=0.22)
    moss_pad(moss, (0.35, 0.2, -0.12), 1.3, 0.6, 0.22, rng, seg=7, sink=0.12)
    moss_pad(moss, (-0.6, 0.3, -0.14), 0.7, 0.5, 0.14, rng, seg=6, sink=0.1)
    # the lantern caps: glowing bells under little hoods
    for p, x, y, hh, r in ((amber, 0.06, 0.72, 0.95, 0.5), (amber, 0.62, 0.86, 0.42, 0.28), (teal, -0.52, 0.85, 0.5, 0.33), (teal, -0.28, 1.22, 0.2, 0.2), (teal, 0.38, 1.2, 0.16, 0.16)):
        at = (x, y, -0.2)
        lean = (x * 0.16, 0.05)
        m = frame((at[0] + lean[0], at[1] + lean[1], at[2] + hh), (lean[0] * 0.5, lean[1], hh))
        stalk(stem, (at[0], at[1], at[2] - 0.1), m @ Vector((0, 0, 0.1 * r)), r * 0.3, r * 0.24, sides=6, steps=3, bulb=1.5)
        big = r > 0.3
        revolve(p, m, [(r * 0.5, -0.04 * r), (r * 0.94, -0.1 * r), (r * 0.98, 0.22 * r), (r * 0.8, 0.62 * r)] + ([(r * 0.5, 0.9 * r)] if big else []), seg=10 if big else 7, tip=(0, 0, r * 1.02))
        if big:
            revolve(hood, m, [(r * 0.55, 0.74 * r), (r * 0.76, 0.74 * r), (r * 0.66, 0.92 * r), (r * 0.38, 1.12 * r)], seg=10, tip=(0, 0, r * 1.26))
            for k in range(5):
                a = k / 5 * TAU + 0.3
                f = frame(m @ Vector((math.cos(a) * r * 0.93, math.sin(a) * r * 0.93, r * 0.36)), m.to_3x3() @ Vector((math.cos(a), math.sin(a), 0.4)))
                wart(rim, f, r * 0.14, r * 0.07, seg=5)
    return [bark, rim, stem, amber, teal, hood, moss]


# ------------------------------------------------------------------------------- gateway


def arch():
    """Living roots twisted into an arch over an 18 x 15.4 doorway, their ends swallowed by the caps of
    the pillars at x = +-11.5. Moss hangs down its faces, with lantern mushrooms in it and a crown of
    toadstools on top."""
    rng = rng_for("HollowArch")
    roots = Piece("Roots", "Wood", BARK, collide="None")
    dark = Piece("RootsDark", "Wood", BARK_DARK, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    stem = Piece("Stalks", "SmoothPlastic", STALK, collide="None")
    top = Piece("Caps", "SmoothPlastic", RED, collide="None")
    plum = Piece("CapsPlum", "SmoothPlastic", PLUM, collide="None")
    spot = Piece("Spots", "SmoothPlastic", CREAM, collide="None")
    amber = Piece("Lanterns", "Neon", AMBER, collide="None")
    path = [(-12.6, 0, 16.9), (-9, 0, 17.0), (-5, 0, 17.12), (0, 0, 17.25), (5, 0, 17.12), (9, 0, 17.0), (12.6, 0, 16.9)]
    braid(roots, path, 1.12, 1.12, 17, rng, strands=2, sides=6, turns=2.5, spread=0.54)
    braid(dark, [(x, y, z + 0.06) for x, y, z in path], 0.98, 0.98, 17, rng, strands=1, sides=5, turns=3.5, spread=0.86, phase=1.3)
    # wiry roots wound over the trunks
    for k, (x0, x1) in enumerate(((-9.5, -1.0), (0.4, 9.2))):
        pts = []
        for i in range(8):
            t = i / 7
            a = t * TAU * 1.5 + k * 2.1 + 0.6
            x = lerp(x0, x1, t)
            pts.append((x, math.cos(a) * 1.4, 17.28 - abs(x) * 0.03 + math.sin(a) * 1.32))
        root(dark, pts, 0.3, 0.2, 11, rng, sides=4, knot=0.1, pointed=True)
    # moss along the back of the arch and hanging down both faces
    for x, w in ((-6.2, 3.0), (-3.4, 2.4), (3.6, 2.8), (6.6, 2.4)):
        moss_pad(moss, (x, rng.uniform(-0.2, 0.2), 18.3 - abs(x) * 0.03), w, 1.9, 0.5, rng, seg=7, sink=0.5)
    for s in (1, -1):
        for x0, x1, d in ((-7.3, -4.9, 1.75), (3.0, 5.6, 1.9)):
            z0, z1 = 17.5 - abs(x0) * 0.03, 17.5 - abs(x1) * 0.03
            a, b = (x0 * s, s * 1.28, z0), (x1 * s, s * 1.28, z1)
            if s < 0:
                a, b = b, a
            drape(moss, a, b, (0, s, 0), (0.45, min(d, min(z0, z1) - 15.6)), rng, thick=0.3, bulge=0.14, over=0.5, step=0.46)
        # lantern mushrooms hanging on curled stalks
        for x, z, k in ((-3.2, 16.2, 1.0), (6.6, 16.15, 0.8)):
            x *= s
            y = s * 2.0
            stem.tube(spline([(x - 0.3, s * 1.1, z + 1.35 * k), (x - 0.1, s * 1.95, z + 1.45 * k), (x, y, z + 0.9 * k)], 3), [0.17 * k, 0.15 * k, 0.13 * k, 0.12 * k], sides=4)
            revolve(amber, frame((x, y, z)), [(0.34 * k, -0.42 * k), (0.52 * k, -0.26 * k), (0.42 * k, 0.5 * k)], seg=7)
            cap(plum, frame((x, y, z + 0.32 * k)), 0.8 * k, 0.66 * k, "mid", seg=8)
    # the crown: a big spotted toadstool with two plum ones leaning off it
    m = toadstool(stem, top, (0.1, 0.0, 18.0), 1.6, 2.5, 1.9, "dome", seg=14, r_stem=0.85, sides=6, under=stem, gill_n=8, wave=(5, 0.06, 0.05, 0))
    spots(spot, m, 2.5, 1.9, "dome", rng, ((0.2, 5, 0.9), (0.54, 2, 1.2)), 0.42, seg=5)
    for x, y, hh, r, lean in ((-2.5, 0.35, 1.2, 1.1, (-0.5, 0.2)), (2.4, -0.3, 1.0, 0.95, (0.4, -0.2))):
        m = toadstool(stem, plum, (x, y, 17.75), hh, r, r * 0.75, "small", seg=9, lean=lean, r_stem=0.32, sides=5, steps=2)
        spots(spot, m, r, r * 0.75, "small", rng, ((0.4, 3, 1.0),), 0.2, seg=5)
    return [roots, dark, moss, stem, top, plum, spot, amber]


def door():
    """One leaf: bark planks bound with roots, half a carved toadstool on its free edge (the two leaves
    make the whole one), a ring pull. Hinged at the origin, 8.5 along +X, 0.8 thick at most, its foot
    0.32 off the floor so it swings over the path."""
    rng = rng_for("HollowDoor")
    planks = Piece("Planks", "WoodPlanks", (122, 86, 60), collide="None")
    dark = Piece("PlanksDark", "WoodPlanks", (98, 68, 50), collide="None")
    roots = Piece("Roots", "Wood", BARK_DARK, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    red = Piece("Emblem", "SmoothPlastic", RED, collide="None")
    cream = Piece("EmblemStalk", "SmoothPlastic", CREAM, collide="None")
    glow = Piece("Glow", "Neon", TEAL, collide="None")
    iron = Piece("Iron", "Metal", (84, 78, 84), collide="None")
    # planks: long bevelled boards with ragged feet and split tops
    xs = [0.06, 1.5, 3.2, 4.75, 6.35, 7.4, 8.47]
    for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
        p = dark if i % 2 else planks
        t = 0.25 if i % 2 else 0.2
        a, b = x0 + 0.035, x1 - 0.035
        mid = (a + b) / 2
        z0 = [0.36 + rng.uniform(0, 0.3) for _ in range(3)]
        z1 = [15.4 - rng.uniform(0.0, 0.2) - (0.15 if k == 1 else 0) for k in range(3)]
        ring = [(a, z0[0]), (mid + rng.uniform(-0.2, 0.2), z0[1] - 0.04), (b, z0[2]), (b, 7.5), (b, z1[2]), (mid, z1[1]), (a, z1[0]), (a, 7.9)]

        def shrink(q, inset=0.07):
            dx = inset if q[0] < mid - 0.25 else -inset if q[0] > mid + 0.25 else 0
            dz = inset if q[1] < 2 else -inset if q[1] > 13 else 0
            return (q[0] + dx, q[1] + dz)

        small = [shrink(q) for q in ring]
        p.loft([[(x, -t, z) for x, z in small], [(x, -t + 0.07, z) for x, z in ring], [(x, t - 0.07, z) for x, z in ring], [(x, t, z) for x, z in small]])
    for s in (1, -1):
        # root straps, twined in pairs, with a stray end curling off each
        for z in (2.5, 7.3, 13.2):
            for q in (1, -1):
                pts = []
                for i in range(7):
                    t = i / 6
                    x = 0.1 + t * (8.2 if z != 7.3 else 5.6)
                    pts.append((x, s * (0.235 + 0.045 * math.cos(t * 9 + q)), z + q * 0.24 * math.sin(t * 9.4 + 0.5) + rng.uniform(-0.05, 0.05)))
                root(roots, pts, 0.16, 0.1, 6, rng, sides=4, knot=0.06, lobes=1)
        for x0, z0, x1, z1 in ((1.6, 2.5, 3.6, 5.6), (5.4, 13.2, 3.4, 10.2), (4.2, 7.3, 1.6, 9.9)):
            pts = [(x0, s * 0.24, z0), (lerp(x0, x1, 0.4) + 0.25, s * 0.25, lerp(z0, z1, 0.35)), (lerp(x0, x1, 0.7) - 0.2, s * 0.25, lerp(z0, z1, 0.75)), (x1, s * 0.21, z1)]
            root(roots, pts, 0.13, 0.06, 4, rng, sides=4, knot=0.06, lobes=1, pointed=True)
        # half a toadstool, carved proud of the boards at the free edge
        cx, cz = 8.46, 9.35
        dome_ = [(cx - 2.35 * math.sin(t), cz + 0.02 + 2.5 * math.cos(t)) for t in [math.pi / 2 * k / 7 for k in range(7, -1, -1)]]
        half_cap = [(cx, cz - 0.12), (cx - 1.2, cz - 0.05), (cx - 2.15, cz - 0.28)] + dome_

        def relief(piece, outline, y0, y1, inset):
            mx = sum(p[0] for p in outline) / len(outline)
            mz = sum(p[1] for p in outline) / len(outline)
            top_ = [(lerp(x, mx, inset) if x < cx - 0.01 else x, lerp(z, mz, inset)) for x, z in outline]
            piece.loft([[(x, s * y0, z) for x, z in outline], [(x, s * lerp(y0, y1, 0.6), z) for x, z in outline], [(x, s * y1, z) for x, z in top_]])

        relief(red, half_cap, 0.1, 0.37, 0.13)
        relief(cream, [(cx, 6.55), (cx - 0.55, 6.55), (cx - 0.78, 6.8), (cx - 0.5, 7.6), (cx - 0.52, 9.2), (cx, 9.2)], 0.1, 0.33, 0.12)
        relief(cream, [(cx - 0.04, 9.0), (cx - 0.5, 8.85), (cx - 1.7, 9.0), (cx - 1.55, 9.22), (cx - 0.04, 9.24)], 0.1, 0.3, 0.1)
        for x, z, r in ((cx - 0.55, cz + 1.65, 0.3), (cx - 1.25, cz + 0.85, 0.36), (cx - 0.42, cz + 0.62, 0.22), (cx - 1.85, cz + 0.3, 0.2)):
            f = facing((x, s * 0.34, z), (0, s, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
            revolve(glow, f, [(r, -0.1), (r * 0.82, 0.045)], seg=6)
        # ring pull on a plate
        x, z = 6.85, 7.05
        f = facing((x, s * 0.2, z), (0, s, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
        revolve(iron, f, [(0.42, -0.06), (0.42, 0.06), (0.3, 0.12)], seg=8)
        iron.box((0.16, 0.16, 0.24), at=(x, s * 0.29, z))
        sleeve(iron, [[(x + math.sin(a) * (0.46 + 0.07 * math.cos(b)), s * 0.32 + 0.07 * math.sin(b), z - 0.46 + math.cos(a) * (0.46 + 0.07 * math.cos(b))) for b in (0.4, 1.97, 3.54, 5.11)] for a in [k / 10 * TAU for k in range(10)]])
        # moss along the foot and in the top corner
        drape(moss, (0.25, s * 0.14, 15.15), (2.3, s * 0.14, 15.05), (0, s, 0), (0.3, 1.5), rng, thick=0.12, bulge=0.07, over=0.0)
        drape(moss, (3.6, s * 0.17, 13.0), (4.9, s * 0.17, 13.1), (0, s, 0), (0.3, 0.95), rng, thick=0.14, bulge=0.07, over=0.0)
        for x, w, h in ((1.0, 1.5, 0.8), (2.6, 1.1, 0.5), (6.9, 1.6, 0.9), (5.7, 0.9, 0.45)):
            pts = [(x - w / 2, 0.42), (x + w / 2, 0.42), (x + w * 0.32, 0.42 + h * 0.6), (x + w * 0.08, 0.42 + h), (x - w * 0.2, 0.42 + h * 0.5)]
            moss.loft([[(a, s * 0.12, b) for a, b in pts], [(a, s * 0.3, b) for a, b in pts], [(lerp(a, x, 0.35), s * 0.36, lerp(b, 0.6, 0.35)) for a, b in pts]])
    # hinge knuckles on the origin edge
    for z in (2.5, 7.3, 13.2):
        revolve(iron, frame((0.02, 0, z)), [(0.08, -0.68), (0.2, -0.46), (0.34, -0.44), (0.34, 0.44), (0.2, 0.46), (0.08, 0.68)], seg=7)
    for p in (roots, moss, iron):
        for v in p.bm.verts:
            v.co.y = max(-0.42, min(0.42, v.co.y))
    return [planks, dark, roots, moss, red, cream, glow, iron]


# ------------------------------------------------------------------------------- floor pieces


def log_slice(bark, wood, grain, at, r, rng, top=0.2, sides=9):
    """A slice of log bedded in the floor: bark round pale wood, a dark growth ring and heart."""
    x, y = at
    f = [rng.uniform(0.92, 1.05) for _ in range(sides)]
    turn = rng.uniform(0, TAU)

    def ring(k, z, q=1.0, n=sides):
        return [(x + math.cos(turn + i / n * TAU) * r * k * lerp(1, f[i], q), y + math.sin(turn + i / n * TAU) * r * k * lerp(1, f[i], q), z) for i in range(n)]

    bark.loft([ring(1.0, -0.2), ring(1.0, top - 0.1), ring(0.9, top - 0.04)])
    wood.loft([ring(0.85, -0.1), ring(0.83, top)])
    grain.loft([ring(0.6, 0.0, 0.8, 8), ring(0.57, top + 0.022, 0.8, 8)])
    wood.loft([ring(0.48, 0.02, 0.6, 7), ring(0.46, top + 0.046, 0.6, 7)])
    grain.loft([ring(0.22, 0.04, 0.5, 6), ring(0.2, top + 0.07, 0.5, 6)])


def path():
    """A 12 x 12 stretch of log slices and mossy stones, laid flat; its top is at 0.24 at most."""
    rng = rng_for("HollowPath", 3)
    bark = Piece("Bark", "Wood", BARK_DARK, collide="None")
    wood = Piece("Slices", "Wood", (176, 138, 98), collide="None")
    grain = Piece("Grain", "Wood", (134, 96, 66), collide="None")
    stone = Piece("Stone", "Slate", STONE, collide="None")
    dark = Piece("StoneDark", "Rock", STONE_DARK, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    # circles pushed apart until they fill the tile
    sizes = [2.0, 1.9, 1.75, 1.65, 1.6, 1.5, 1.4, 1.35, 1.2, 1.15, 1.1, 1.0, 0.9, 0.8, 0.75, 0.6, 0.55, 0.5]
    spots_ = [[rng.uniform(-4, 4), rng.uniform(-4, 4), r] for r in sizes]
    for step in range(600):
        for p in spots_:
            for q in spots_:
                if p is q:
                    continue
                dx, dy = p[0] - q[0], p[1] - q[1]
                d = math.hypot(dx, dy) or 0.01
                want = p[2] + q[2] + 0.16
                if d < want:
                    k = (want - d) * 0.3 / d
                    p[0] += dx * k
                    p[1] += dy * k
            lim = 5.92 - p[2]
            p[0], p[1] = max(-lim, min(lim, p[0])), max(-lim, min(lim, p[1]))
    for k, (x, y, r) in enumerate(spots_):
        gap = min([math.hypot(x - a, y - b) - c for a, b, c in spots_ if (a, b) != (x, y)] + [99])
        r = min(r, gap - 0.05)  # whatever still overlaps gives way
        if r < 0.3:
            continue
        spots_[k][2] = r
        if k in (0, 3, 5, 8):
            log_slice(bark, wood, grain, (x, y), r, rng, top=rng.uniform(0.13, 0.16))
            continue
        n = 7 if r > 1.2 else 6 if r > 0.8 else 5
        t = rng.uniform(0.12, 0.21) if r > 0.7 else rng.uniform(0.06, 0.12)
        f = [rng.uniform(0.9, 1.04) for _ in range(n)]
        turn = rng.uniform(0, TAU)
        rings = [[(x + math.cos(turn + i / n * TAU) * r * q * f[i], y + math.sin(turn + i / n * TAU) * r * q * f[i], z + rng.uniform(-0.015, 0.015)) for i in range(n)] for q, z in ((1.0, -0.2), (1.0, t - 0.08), (0.86, t))]
        (stone if k % 3 else dark).loft(rings)
    # moss creeping over a few edges
    for x, y, r in spots_[1:12:2]:
        a = rng.uniform(0, TAU)
        moss_pad(moss, (x + math.cos(a) * r * 0.98, y + math.sin(a) * r * 0.98, 0.0), min(1.5, r * 1.2), min(1.0, r * 0.8), 0.235, rng, seg=6, sink=0.15)
    for v in moss.bm.verts:
        v.co.x, v.co.y = max(-5.98, min(5.98, v.co.x)), max(-5.98, min(5.98, v.co.y))
        v.co.z = min(v.co.z, 0.245)
    return [bark, wood, grain, stone, dark, moss]


def annulus(piece, r0, r1, z0, z1, seg=24, at=(0, 0)):
    """A flat ring lying on the ground, or a bevelled hoop."""
    sleeve(piece, [[(at[0] + math.cos(a) * r, at[1] + math.sin(a) * r, z) for r, z in ((r0, z0), (r1, z0), (r1 - 0.04, z1), (r0 + 0.04, z1))] for a in [k / seg * TAU for k in range(seg)]])


def spawn():
    """Where a run starts: a fairy ring of toadstools round a mossy mound with a glowing sigil."""
    rng = rng_for("HollowSpawn")
    earth = Piece("Earth", "Ground", SOIL_LIGHT, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    stone = Piece("Stone", "Slate", STONE, collide="None")
    stem = Piece("Stalks", "SmoothPlastic", STALK, collide="None")
    red = Piece("Caps", "SmoothPlastic", RED, collide="None")
    plum = Piece("CapsPlum", "SmoothPlastic", PLUM, collide="None")
    spot = Piece("Spots", "SmoothPlastic", CREAM, collide="None")
    glow = Piece("Sigil", "Neon", TEAL, collide="None")
    seg = 22
    f = [rng.uniform(0.97, 1.04) for _ in range(seg)]

    def ring(r, z, w=1.0):
        return [(math.cos(i / seg * TAU) * r * lerp(1, f[i], w), math.sin(i / seg * TAU) * r * lerp(1, f[(i * 5) % seg], w), z) for i in range(seg)]

    moss.loft([ring(5.75, -0.2, 1.6), ring(5.5, 0.08, 1.6), ring(4.9, 0.2)])
    earth.loft([ring(4.35, 0.0, 0.5), ring(4.3, 0.22, 0.5), ring(4.15, 0.25, 0.5)])
    # the sigil: rings, gill lines and a toadstool
    annulus(glow, 3.72, 3.9, 0.2, 0.3, seg=24)
    annulus(glow, 2.2, 2.32, 0.2, 0.3, seg=18)
    for k in range(16):
        a = k / 16 * TAU
        r0, r1 = (2.5, 3.55) if k % 2 == 0 else (3.05, 3.55)
        w = 0.07
        c, s = math.cos(a), math.sin(a)
        glow.loft([[(c * r + q * -s * ww, s * r + q * c * ww, z) for r, q, ww in ((r0, 1, w * 0.5), (r0, -1, w * 0.5), (r1, -1, w), (r1, 1, w))] for z in (0.2, 0.29)])
    cap_pts = [(-1.5, 0.05), (-1.2, -0.12), (-0.5, 0.0), (0.5, 0.0), (1.2, -0.12), (1.5, 0.05), (1.32, 0.62), (0.85, 1.1), (0.0, 1.32), (-0.85, 1.1), (-1.32, 0.62)]
    glow.poly(list(reversed([(-x, y) for x, y in cap_pts])), 0.1, at=(0, 0, 0.2))
    glow.poly([(-0.34, -0.2), (-0.36, -0.75), (-0.52, -1.25), (0.0, -1.42), (0.52, -1.25), (0.36, -0.75), (0.34, -0.2)], 0.1, at=(0, 0, 0.2))
    for x, y, r in ((0.0, 0.8, 0.22), (-0.72, 0.45, 0.17), (0.72, 0.45, 0.17)):
        earth.cyl(r, r * 0.8, 0.12, at=(x, y, 0.21), segments=8)
    # the ring of toadstools and stones
    n = 15
    for i in range(n):
        a = (i + rng.uniform(-0.2, 0.2)) / n * TAU
        r = rng.uniform(4.95, 5.35)
        x, y = math.cos(a) * r, math.sin(a) * r
        if i % 3 == 2:
            s = rng.uniform(0.6, 0.95)
            rock(stone, (x, y, 0.16 + s * 0.12), (s * 1.3, s, s * 0.8), rng, n=10, rot=(0, 0, math.degrees(a) + 90))
            continue
        q = rng.uniform(0.75, 1.2)
        lean = (math.cos(a) * 0.12 * q, math.sin(a) * 0.12 * q)
        m = toadstool(stem, red if i % 3 == 0 else plum, (x, y, 0.15), 0.58 * q, 0.54 * q, 0.44 * q, "mid", seg=7, lean=lean, r_stem=0.15 * q, sides=4)
        spots(spot, m, 0.54 * q, 0.44 * q, "mid", rng, ((0.4, 3, 1.0),), 0.12 * q, seg=4)
        if rng.random() < 0.5:
            b = a + 0.13
            toadstool(stem, red if i % 3 == 0 else plum, (math.cos(b) * (r + 0.1), math.sin(b) * (r + 0.1), 0.12), 0.28 * q, 0.26 * q, 0.22 * q, "tiny", seg=6, lean=lean, r_stem=0.09, sides=3)
    return [earth, moss, stone, stem, red, plum, spot, glow]


def portal():
    """A standing hoop of intertwined roots grown over with mushrooms, round a glowing swirl, on a
    stepped dais of root-bound stone."""
    rng = rng_for("HollowPortal")
    roots = Piece("Roots", "Wood", BARK, collide="None")
    dark = Piece("RootsDark", "Wood", BARK_DARK, collide="None")
    stone = Piece("Stone", "Slate", STONE, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    red = Piece("Caps", "SmoothPlastic", RED, collide="None")
    pale = Piece("Pale", "SmoothPlastic", CREAM, collide="None")
    swirl = Piece("Swirl", "Neon", (226, 255, 246), collide="None")
    disc = Piece("Disc", "Neon", (44, 176, 164), collide="None", neon_light={"range": 26, "brightness": 2}, transparency=0.3)
    cz = 8.6
    # the dais: two tiers of broad stones
    for z0, z1, hx, hy, n, count in ((-0.3, 0.5, 6.35, 2.85, 5.0, 12), (0.2, 1.0, 5.1, 2.1, 4.0, 12)):
        base = [(sup(math.cos(a), n) * hx, sup(math.sin(a), n) * hy) for a in [(k + 0.5) / count * TAU for k in range(count)]]
        base = [(x * rng.uniform(0.96, 1.03), y * rng.uniform(0.95, 1.03)) for x, y in base]
        stone.loft([[(x, y, z0) for x, y in base], [(x, y, z1 - 0.14) for x, y in base], [(x * 0.965, y * 0.94, z1) for x, y in base]])

    def strand(piece, R, amp, r, turns, phase, sides, steps):
        rings = []
        for i in range(steps):
            t = i / steps * TAU
            w = turns * t + phase
            rr = R + amp * math.cos(w)
            y = amp * 0.95 * math.sin(w)
            c = Vector((math.sin(t) * rr, y, cz + math.cos(t) * rr))
            out = Vector((math.sin(t), 0, math.cos(t)))
            q = r * rng.uniform(0.9, 1.1)
            rings.append([tuple(c + (out * math.cos(b) + Vector((0, 1, 0)) * math.sin(b)) * q) for b in [k / sides * TAU for k in range(sides)]])
        sleeve(piece, rings)

    strand(roots, 7.05, 0.42, 0.58, 5, 0.0, 5, 26)
    strand(dark, 7.05, 0.46, 0.54, 5, TAU / 3, 5, 26)
    strand(roots, 7.05, 0.44, 0.52, 5, 2 * TAU / 3, 5, 26)
    # roots bracing the hoop to the dais
    for s in (-1, 1):
        for y, reach in ((0.5, 5.3), (-0.6, 5.6)):
            pts = [(s * reach, y * 3.2, 0.1), (s * (reach - 0.4), y * 2.2, 1.0), (s * (reach - 0.5), y * 1.2, 2.2), (s * 6.1, y * 0.8, 4.2), (s * 7.0, y * 0.9, 6.4)]
            root(dark if y > 0 else roots, pts, 0.52, 0.18, 5, rng, sides=4, pointed=True)
    # mushrooms up the hoop
    for deg, y, rr, r in ((-16, 0.1, 7.9, 1.3), (9, -0.2, 7.8, 0.85), (-56, 0.25, 7.8, 0.85), (72, 0.1, 7.8, 0.95)):
        a = math.radians(deg)
        out = Vector((math.sin(a), 0, math.cos(a)))
        foot = Vector((out.x * (rr - 0.6), y * 1.4, cz + out.z * (rr - 0.6)))
        up = (out + Vector((0, y * 0.4, 0.8))).normalized()
        head = foot + up * (r * 0.95)
        m = frame(head, up)
        stalk(pale, foot, m @ Vector((0, 0, 0.12 * r)), r * 0.28, r * 0.2, sides=5, steps=2)
        cap(red, m, r, r * 0.78, "mid" if r < 1 else "dome", seg=7 if r < 1 else 11)
        spots(pale, m, r, r * 0.78, "mid" if r < 1 else "dome", rng, ((0.3, 3 if r < 1 else 4, 1.0),) + (((0.62, 2, 1.1),) if r > 1 else ()), r * 0.19, seg=4)
    for deg, w in ((0, 2.2), (23, 1.7), (-36, 1.8)):
        a = math.radians(deg)
        moss_pad(moss, (math.sin(a) * 7.78, 0, cz + math.cos(a) * 7.78), w, 1.3, 0.35, rng, seg=7, sink=0.4, axis=(math.sin(a), 0, math.cos(a)))
        if deg == -36:
            for s in (1, -1):
                p = Vector((math.sin(a) * 7.5, s * 0.62, cz + math.cos(a) * 7.5))
                u = Vector((0.75, 0, -0.75 * math.tan(a) * 0.6))
                q0, q1 = (p - u, p + u) if s > 0 else (p + u, p - u)
                drape(moss, q0, q1, (0, s, 0), (0.3, 1.1), rng, thick=0.2, bulge=0.12)
    for x, y in ((-5.6, 1.9), (5.4, 2.0), (5.6, -1.8)):
        moss_pad(moss, (x, y, 0.46), rng.uniform(1.0, 1.5), rng.uniform(0.7, 1.0), 0.2, rng, seg=6, sink=0.4)
    for x, y, hh, r in ((-4.6, 2.25, 0.7, 0.5), (4.5, 2.2, 0.6, 0.45)):
        toadstool(pale, red, (x, y, 0.42), hh, r, r * 0.8, "tiny", seg=6, lean=(0.08, 0.06), r_stem=r * 0.28, sides=3)
    # the glowing pool in the hoop, with spiral arms on both faces
    revolve(disc, facing((0, 0, cz), (0, 1, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X"), [(6.5, -0.1), (6.5, 0.1)], seg=16)
    for arm in range(3):
        for s in (1, -1):
            rings = []
            for k in range(10):
                t = k / 9
                ang = arm * TAU / 3 + t * 3.3
                rad = 0.35 + t * 5.6
                w = 0.1 + 0.62 * math.sin(math.pi * min(1.0, t * 1.02)) ** 0.8
                (x0, z0), (x1, z1) = ((math.sin(ang) * (rad + q * w), math.cos(ang) * (rad + q * w)) for q in (0.5, -0.5))
                rings.append([(x0, s * 0.07, cz + z0), (x1, s * 0.07, cz + z1), ((x0 + x1) / 2, s * 0.19, cz + (z0 + z1) / 2)])
            swirl.loft(rings)
    drop(swirl, (0, 0, cz), 0.5, seg=6)
    return [roots, dark, stone, moss, red, pale, swirl, disc]


def hollow_rock(seed):
    def make():
        rng = rng_for("HollowRock", seed)
        stone = Piece("Rock", "Slate", STONE, collide="Hull")
        dark = Piece("RockDark", "Rock", STONE_DARK, collide="None")
        roots = Piece("Roots", "Wood", BARK, collide="None")
        moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
        fungi = Piece("Fungi", "SmoothPlastic", (OCHRE, (204, 106, 74), PLUM)[seed - 1], collide="None")
        pale = Piece("Pale", "SmoothPlastic", CREAM, collide="None")
        glow = Piece("Glow", "Neon", (TEAL, AMBER, VIOLET)[seed - 1], collide="None")
        sx, sy, sz = ((4.6, 3.7, 3.0), (3.9, 3.4, 4.2), (5.0, 3.2, 2.5))[seed - 1]

        def boulder(piece, at, size, n, cut):
            verts = rock(piece, at, size, rng, n=n, rot=(0, 0, rng.uniform(0, 360)), block=0.7)
            c = Vector(at)
            if cut is not None:
                high = [v.co.copy() for v in verts if v.co.z > at[2] + size[2] * cut]
                blanket = [c + (p - c) * 1.05 + Vector((0, 0, 0.1)) for p in high]
                blanket += [c + (p - c) * 0.97 - Vector((0, 0, rng.uniform(0.25, 0.75))) for p in high if (p - c).xy.length > size[0] * 0.2]
                hull(moss, blanket)
            return verts

        boulder(stone, (0, 0, sz * 0.36), (sx, sy, sz), 30, 0.16)
        boulder(dark, (sx * 0.43, sy * 0.28, sz * 0.2), (sx * 0.46, sy * 0.5, sz * 0.5), 18, 0.2)
        boulder(dark, (-sx * 0.4, sy * 0.36, sz * 0.13), (sx * 0.34, sy * 0.36, sz * 0.36), 14, None)

        def on(deg, z, pull=1.0):
            # a point on the main boulder's side, roughly
            k = max(0.0, 1 - abs((z - sz * 0.36) / (sz / 2)) ** 2.4) ** (1 / 2.4)
            a = math.radians(deg)
            return Vector((sup(math.cos(a), 2.6) * sx / 2 * k * pull, sup(math.sin(a), 2.6) * sy / 2 * k * pull, z))

        # a root thrown over the rock, gripping it
        a0 = (205, 60, 150)[seed - 1]
        path_ = [on(a0, -0.2, 1.12), on(a0, sz * 0.4, 1.0), on(a0 + 25, sz * 0.68, 0.96), Vector((0, 0, sz * 0.86)), on(a0 + 150, sz * 0.66, 0.96), on(a0 + 172, sz * 0.36, 1.0), on(a0 + 178, -0.2, 1.15)]
        root(roots, path_, 0.34, 0.26, 13, rng, sides=5)
        root(roots, [path_[2], on(a0 + 62, sz * 0.5, 1.0), on(a0 + 70, sz * 0.2, 1.04), on(a0 + 78, -0.2, 1.1)], 0.22, 0.1, 6, rng, sides=4, pointed=True)
        # bracket fungi stepping up the front, and a glowing family at the foot
        for deg, z, k in ((80, 0.34, 1.0), (98, 0.54, 0.75), (74, 0.64, 0.55)):
            p = on(deg, sz * z, 0.9)
            shelf(fungi, facing(p, (p.x / sx, p.y / sy, 0)), 0.75 * k, 0.8 * k, 0.32 * k, seg=6, under=pale)
        for dx, dy, hh, k in ((0.0, 0.0, 0.7, 1.0), (0.4, 0.3, 0.42, 0.7), (-0.24, 0.42, 0.32, 0.6)):
            p = on(108, 0.1, 1.2)
            toadstool(pale, glow, (p.x + dx, p.y + dy, 0), hh, 0.36 * k, 0.32 * k, "tiny", seg=7, lean=(dx * 0.3, 0.1), r_stem=0.12 * k, sides=4)
        return [stone, dark, roots, moss, fungi, pale, glow]

    return make


# ------------------------------------------------------------------------------- clutter


def glowshroom(stem, hood, glow, at, height, r, lean=(0.0, 0.0), seg=9, dots=0, rng=None):
    """A mushroom with a dark cap, lit from underneath, with glowing dots."""
    h = r * 0.8
    m = toadstool(stem, hood, at, height, r, h, "mid", seg=seg, lean=lean, r_stem=r * 0.24, sides=4, steps=2)
    revolve(glow, m, [(0.86 * r, 0.06 * h), (0.8 * r, -0.07 * h), (0.3 * r, -0.16 * h)], seg=seg)
    if dots:
        spots(glow, m, r, h, "mid", rng, ((0.42, dots, 1.0),), r * 0.17, seg=4)
    return m


def shrooms():
    rng = rng_for("HollowShrooms")
    stem = Piece("Stalks", "SmoothPlastic", STALK, collide="None")
    hood = Piece("Caps", "SmoothPlastic", TEAL_DEEP, collide="None")
    glow = Piece("Glow", "Neon", TEAL, collide="None")
    violet = Piece("GlowViolet", "Neon", VIOLET, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    moss_pad(moss, (0, 0, 0), 2.5, 2.1, 0.26, rng, seg=9, sink=0.15)
    glowshroom(stem, hood, glow, (0.0, -0.15, 0.1), 2.0, 0.85, (0.1, 0.12), 8, 3, rng)
    glowshroom(stem, hood, glow, (-0.6, 0.25, 0.1), 1.25, 0.58, (-0.24, 0.12), 7)
    glowshroom(stem, hood, glow, (0.62, 0.3, 0.1), 0.92, 0.46, (0.2, 0.14), 6)
    for x, y, hh, r in ((-0.15, 0.72, 0.5, 0.27), (-0.92, -0.4, 0.55, 0.25)):
        toadstool(stem, violet, (x, y, 0.08), hh, r, r * 0.8, "tiny", seg=6, lean=(x * 0.12, y * 0.1), r_stem=r * 0.3, sides=3, steps=1)
    return [stem, hood, glow, violet, moss]


def fern():
    rng = rng_for("HollowFern")
    dark = Piece("Fronds", "Grass", (66, 108, 70), collide="None")
    light = Piece("FrondsLight", "Grass", (112, 152, 84), collide="None")
    curl = Piece("Curls", "SmoothPlastic", (134, 160, 92), collide="None")
    n = 7
    for i in range(n):
        a = i / n * 360 + rng.uniform(-14, 14)
        k = rng.uniform(0.85, 1.1)
        frond(dark if i % 3 else light, (math.cos(math.radians(a)) * 0.1, math.sin(math.radians(a)) * 0.1, 0.0), a, 1.75 * k, 1.15 * k, 0.4, rng)
    for i in range(2):
        a = math.radians(60 + i * 150)
        o = Vector((math.cos(a), math.sin(a), 0))
        pts = [o * 0.08, o * 0.18 + Vector((0, 0, 0.8)), o * 0.36 + Vector((0, 0, 1.4)), o * 0.62 + Vector((0, 0, 1.5)), o * 0.68 + Vector((0, 0, 1.26)), o * 0.52 + Vector((0, 0, 1.2))]
        root(curl, [tuple(p) for p in pts], 0.07, 0.04, 6, rng, sides=3, knot=0.02, lobes=1)
    return [dark, light, curl]


def puffball():
    rng = rng_for("HollowPuffball")
    puff = Piece("Puffballs", "SmoothPlastic", (232, 218, 192), collide="None")
    wart_ = Piece("Warts", "SmoothPlastic", (196, 158, 116), collide="None")
    pore = Piece("Pores", "SmoothPlastic", (92, 58, 50), collide="None")
    spore = Piece("Spores", "Neon", AMBER, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    moss_pad(moss, (0.1, 0.05, 0), 2.7, 2.2, 0.2, rng, seg=8, sink=0.15)
    prof = [(0.4, -0.12), (0.86, 0.4), (1.0, 0.9), (0.8, 1.36), (0.26, 1.72), (0.2, 1.64)]
    for x, y, k, tilt in ((-0.15, -0.1, 0.92, (0.05, 0.1)), (0.92, 0.35, 0.55, (0.18, 0.12)), (-0.82, 0.62, 0.42, (-0.2, 0.15))):
        m = frame((x, y, 0.05), (*tilt, 1), rng.uniform(0, 60))
        revolve(puff, m, [(r * k, z * k) for r, z in prof], seg=10 if k > 0.6 else 6, wave=(4, 0.04 * k, 0, 1))
        revolve(pore, m, [(0.21 * k, 1.55 * k), (0.21 * k, 1.68 * k)], seg=6)
        rows = ((0.55, 4, 0.92), (0.95, 5, 0.96), (1.36, 3, 0.76)) if k > 0.6 else ((0.95, 3, 0.94),)
        for z, c, rr in rows:
            off = rng.uniform(0, 6)
            for i in range(c):
                a = off + i / c * TAU
                p = m @ Vector((math.cos(a) * rr * k * 0.95, math.sin(a) * rr * k * 0.95, z * k))
                f = frame(p, m.to_3x3() @ Vector((math.cos(a), math.sin(a), (z - 0.9) * 1.2)))
                revolve(wart_, f, [(0.12 * k, -0.06)], seg=4, tip=(0, 0, 0.13 * k))
    for x, y, z, r in ((-0.05, 0.08, 1.95, 0.08), (0.2, -0.1, 2.2, 0.06), (1.1, 0.5, 1.25, 0.06)):
        revolve(spore, frame((x, y, z)), [(0.2 * r, -r), (r, 0)], seg=4, tip=(0, 0, r))
    return [puff, wart_, pore, spore, moss]


def sprouts():
    rng = rng_for("HollowSprouts")
    grass = Piece("Grass", "Grass", MOSS, collide="None")
    light = Piece("GrassLight", "Grass", MOSS_LIGHT, collide="None")
    stem = Piece("Stalks", "SmoothPlastic", STALK, collide="None")
    top = Piece("Caps", "SmoothPlastic", OCHRE, collide="None")
    stone = Piece("Pebbles", "Slate", STONE, collide="None")
    for i in range(11):
        a = rng.uniform(0, 360)
        d = rng.uniform(0.05, 0.35)
        blade(light if i % 3 == 0 else grass, (math.cos(math.radians(a)) * d, math.sin(math.radians(a)) * d, 0), a + rng.uniform(-30, 30), rng.uniform(0.15, 0.45), rng.uniform(0.5, 1.05), 0.08)
    for x, y, hh, r in ((0.5, 0.3, 0.5, 0.26), (0.72, 0.05, 0.3, 0.17), (-0.45, 0.42, 0.36, 0.2)):
        toadstool(stem, top, (x, y, 0), hh, r, r * 0.75, "tiny", seg=6, lean=(x * 0.15, 0.06), r_stem=r * 0.3, sides=4)
    for x, y, s in ((-0.6, -0.2, 0.34), (-0.3, -0.5, 0.22), (0.35, -0.45, 0.26)):
        rock(stone, (x, y, s * 0.2), (s * 1.3, s, s * 0.8), rng, n=8)
    return [grass, light, stem, top, stone]


# ------------------------------------------------------------------------------- props


def log():
    rng = rng_for("HollowLog")
    bark = Piece("Bark", "Wood", BARK, collide="Box")
    wood = Piece("Wood", "Wood", (178, 142, 104), collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    light = Piece("MossLight", "LeafyGrass", MOSS_LIGHT, collide="None")
    fungi = Piece("Fungi", "SmoothPlastic", (204, 106, 74), collide="None")
    pale = Piece("Pale", "SmoothPlastic", CREAM, collide="None")
    glow = Piece("Glow", "Neon", TEAL, collide="None")
    sides = 11
    zc, R = 1.3, 1.5
    lump = [rng.uniform(0.93, 1.06) for _ in range(sides)]

    def ring(x, r, ragged=0.0, sag=0.0):
        return [(x + (rng.uniform(-ragged, ragged) if ragged else 0), math.cos(k / sides * TAU) * r * lump[k], zc + sag + math.sin(k / sides * TAU) * r * lump[k]) for k in range(sides)]

    ends = [[rng.uniform(-0.35, 0.3) for _ in range(sides)] for _ in range(2)]

    def end_ring(x, r, e, push=0.0):
        base = ring(x, r)
        return [(p[0] + ends[e][k] + push, p[1], p[2]) for k, p in enumerate(base)]

    sleeve(bark, [end_ring(-4.9, R, 0), ring(-2.6, R * 1.05, 0.2), ring(0.2, R * 0.95, 0.2), ring(2.8, R * 1.02, 0.2), end_ring(4.9, R * 0.97, 1), end_ring(4.9, R * 0.78, 1, -0.04), ring(0, R * 0.78), end_ring(-4.9, R * 0.78, 0, 0.04)])
    sleeve(wood, [end_ring(-4.9, R * 0.86, 0, -0.07), ring(0, R * 0.86), end_ring(4.9, R * 0.86, 1, 0.07), end_ring(4.9, R * 0.68, 1, 0.03), ring(0, R * 0.66), end_ring(-4.9, R * 0.68, 0, -0.03)])
    # bark ridges, a broken branch and roots gripping the ground
    for k in (1, 4, 6, 10):
        a = k / sides * TAU + 0.2
        pts = [(x, math.cos(a) * R * 1.0, zc + math.sin(a) * R * 1.0) for x in (-4.0 + rng.uniform(0, 1.5), -1.0, 1.5, 4.0 - rng.uniform(0, 1.5))]
        root(bark, pts, 0.16, 0.12, 5, rng, sides=4, knot=0.25, pointed=True)
    bark.tube([(1.9, 0.9, 2.3), (2.2, 1.5, 3.1), (2.1, 1.75, 3.7)], [0.55, 0.42, 0.36], sides=7)
    wood.tube([(2.15, 1.6, 3.4), (2.1, 1.77, 3.76)], [0.27, 0.27], sides=6)
    # moss lying along the top, hanging down the sides
    for x, w, d in ((-3.2, 2.9, 1.9), (-0.7, 2.6, 1.7), (3.6, 1.9, 1.6)):
        moss_pad(moss, (x, rng.uniform(-0.1, 0.1), zc + R * 0.93), w, d, 0.42, rng, seg=8, sink=0.4)
    for x0, x1, s, d in ((-4.2, -2.4, 1, 1.4), (3.0, 4.3, 1, 1.1), (-3.6, -2.0, -1, 1.3)):
        a, b = (x0, s * 1.02, zc + R * 0.74), (x1, s * 1.02, zc + R * 0.74)
        if s < 0:
            a, b = b, a
        drape(light if d < 1.2 else moss, a, b, (0, s * 0.9, 0.2), (0.35, d), rng, thick=0.34, bulge=0.1, over=0.4, step=0.36)
    for x, z, k, s in ((1.0, 1.5, 1.0, 1), (1.7, 1.0, 0.7, 1), (0.5, 0.95, 0.55, 1), (0.6, 1.4, 0.8, -1)):
        shelf(fungi, facing((x, s * R * 0.93, z), (0, s, 0)), 0.75 * k, 0.8 * k, 0.32 * k, seg=6, under=pale)
    for x, y, hh, r in ((-4.5, 0.35, 0.7, 0.34), (-4.15, -0.1, 0.45, 0.24), (-4.7, -0.35, 0.35, 0.18)):
        toadstool(pale, glow, (x, y, 0.36), hh, r, r * 0.8, "tiny", seg=7, lean=(-0.08, 0.04), r_stem=r * 0.3, sides=4)
    for x, y, hh, r in ((-2.4, 0.2, 0.7, 0.5), (-2.0, -0.2, 0.45, 0.32), (0.2, 0.25, 0.55, 0.4)):
        toadstool(pale, fungi, (x, y, 3.05), hh, r, r * 0.75, "mid", seg=7, lean=(0.08, 0.1), r_stem=r * 0.28, sides=4)
    return [bark, wood, moss, light, fungi, pale, glow]


def roots_prop():
    rng = rng_for("HollowRoots")
    roots = Piece("Roots", "Wood", BARK, collide="None")
    dark = Piece("RootsDark", "Wood", BARK_DARK, collide="None")
    soil = Piece("Soil", "Ground", SOIL_LIGHT, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    pale = Piece("Pale", "SmoothPlastic", STALK, collide="None")
    glow = Piece("Glow", "Neon", VIOLET, collide="None")
    braid(roots, [(-3.5, 0.3, -0.5), (-3.0, 0.1, 1.2), (-1.4, -0.2, 3.2), (0.6, 0.0, 3.9), (2.4, 0.3, 2.8), (3.4, 0.2, 0.9), (3.6, 0.1, -0.5)], 0.72, 0.5, 18, rng, turns=2.2, sides=6, spread=0.5)
    root(dark, [(-3.3, -1.1, -0.4), (-2.1, -0.9, 1.3), (-0.6, 0.6, 2.3), (1.1, 1.1, 1.7), (2.0, 1.2, 0.5), (2.3, 1.2, -0.4)], 0.46, 0.3, 11, rng, sides=5)
    root(dark, [(1.0, -1.5, -0.4), (1.2, -1.0, 1.6), (0.5, -0.3, 2.9), (-0.7, 0.5, 3.7), (-1.3, 0.9, 4.6), (-1.1, 1.0, 5.1)], 0.4, 0.12, 10, rng, sides=5, pointed=True)
    root(roots, [(-1.6, 1.4, -0.3), (-1.2, 1.2, 0.8), (-1.5, 0.5, 1.9), (-1.7, 0.0, 2.8)], 0.3, 0.18, 6, rng, sides=5)
    root(roots, [(3.2, 0.2, 1.4), (3.9, -0.5, 1.1), (4.1, -1.1, 0.3), (4.0, -1.4, -0.3)], 0.3, 0.16, 6, rng, sides=4)
    root(dark, [(2.3, 0.3, 3.0), (3.2, 0.7, 3.6), (3.8, 0.7, 3.5), (3.9, 0.8, 3.0)], 0.22, 0.08, 6, rng, sides=4, pointed=True)
    for x, y, w, d in ((-3.4, -0.2, 2.2, 2.4), (3.4, 0.0, 2.2, 2.0), (1.2, -1.5, 1.4, 1.2), (2.2, 1.2, 1.3, 1.2), (-1.6, 1.4, 1.1, 1.0)):
        moss_pad(soil, (x, y, 0), w, d, 0.42, rng, seg=7, sink=0.2)
    for x, y, z, w, d in ((-0.4, -0.1, 4.2, 2.0, 1.3), (-2.4, -0.05, 2.75, 1.2, 1.0), (2.1, 0.25, 3.55, 1.3, 1.0)):
        moss_pad(moss, (x, y, z), w, d, 0.35, rng, seg=7, sink=0.5)
    drape(moss, (-0.5, 0.45, 3.9), (1.0, 0.5, 3.95), (0, 1, 0), (0.4, 1.2), rng, thick=0.24, bulge=0.1, step=0.36)
    for x, y, z, n in ((0.3, 0.25, 3.5, 1.3), (1.4, 0.1, 3.1, 0.9), (-0.9, -0.3, 3.3, 1.0)):
        thread(pale, (x, y, z), n, rng, bead=glow, bead_r=0.13)
    for x, y, hh, r in ((-2.5, 1.0, 0.75, 0.4), (-2.1, 1.35, 0.45, 0.26), (3.0, -1.0, 0.6, 0.34), (2.6, -0.8, 0.35, 0.2)):
        toadstool(pale, glow, (x, y, 0.1), hh, r, r * 0.8, "tiny", seg=7, lean=(0.06, 0.08), r_stem=r * 0.3, sides=4)
    return [roots, dark, soil, moss, pale, glow]


def _stalk_foot(roots, moss, rng, r, n=6, tall=1.6):
    for i in range(n):
        a = i / n * TAU + rng.uniform(-0.2, 0.2)
        c, s = math.cos(a), math.sin(a)
        b = a + rng.uniform(-0.3, 0.3)
        root(roots, [(c * r * 0.72, s * r * 0.72, tall * rng.uniform(0.8, 1.2)), (c * r * 1.0, s * r * 1.0, 0.6), (math.cos(b) * r * 1.6, math.sin(b) * r * 1.6, 0.14), (math.cos(b) * r * 2.4, math.sin(b) * r * 2.4, -0.12)], r * 0.3, r * 0.2, 4, rng, sides=4, pointed=True)
    for i in range(3):
        a = i / 3 * TAU + 0.5
        moss_pad(moss, (math.cos(a) * r * 1.4, math.sin(a) * r * 1.4, 0.02), r * 1.5, r * 1.2, 0.25, rng, seg=7, sink=0.2)


def toadstool_1():
    """A tall spotted toadstool with a frilled ring and a little one by its foot."""
    rng = rng_for("HollowToadstool1")
    stem = Piece("Stalk", "Sand", STALK, collide="Hull")
    top = Piece("Cap", "SmoothPlastic", RED, collide="None")
    gill = Piece("Gills", "SmoothPlastic", GILL, collide="None")
    spot = Piece("Spots", "SmoothPlastic", CREAM, collide="None")
    roots = Piece("Roots", "Wood", BARK, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    glow = Piece("Glow", "Neon", TEAL, collide="None")
    path_ = [(0, 0, -0.2), (0.25, 0.05, 2.2), (0.1, 0.0, 4.6), (-0.35, 0.1, 7.0), (-0.5, 0.12, 8.2)]
    stem.tube(spline(path_, 5), [lambda a, r=r: r * (1 + 0.05 * math.cos(5 * a)) for r in (1.35, 1.1, 0.92, 0.84, 0.76, 0.7)], sides=10)
    m = frame((-0.5, 0.12, 7.7), (-0.16, 0.06, 1))
    cap(top, m, 3.5, 2.7, "dome", seg=16, wave=(5, 0.1, 0.1, 0.4))
    gills(gill, m, 3.5, 2.7, "dome", n=13, inner=0.18, deep=0.13)
    spots(spot, m, 3.5, 2.7, "dome", rng, ((0.18, 6, 0.85), (0.5, 3, 1.25)), 0.5)
    f = frame((-0.25, 0.06, 6.15), (-0.1, 0.03, 1))
    revolve(stem, f, [(0.7, -0.1), (1.1, -0.5), (1.42, -0.62), (1.5, -0.46), (1.1, 0.0), (0.74, 0.3)], seg=10, wave=(4, 0.12, 0.12, 0))
    _stalk_foot(roots, moss, rng, 1.15)
    m2 = toadstool(stem, top, (1.9, 0.9, 0), 1.9, 0.95, 0.8, "small", seg=9, lean=(0.35, 0.2), r_stem=0.27, sides=7, steps=3)
    spots(spot, m2, 0.95, 0.8, "small", rng, ((0.35, 4, 1.0),), 0.18, seg=5)
    for deg, z, k in ((95, 2.4, 1.0), (115, 3.0, 0.7), (78, 1.9, 0.6)):
        a = math.radians(deg)
        p = Vector((math.cos(a) * 1.0 + 0.2, math.sin(a) * 1.0, z))
        f = frame(p + Vector((math.cos(a) * 0.3, math.sin(a) * 0.3, 0.25 * k)), (math.cos(a) * 0.5, math.sin(a) * 0.5, 1))
        cap(glow, f, 0.36 * k, 0.3 * k, "tiny", seg=7)
        stem.tube([p - Vector((math.cos(a) * 0.3, math.sin(a) * 0.3, 0.15)), f @ Vector((0, 0, 0.1 * k))], [0.12 * k, 0.1 * k], sides=4)
    return [stem, top, gill, spot, roots, moss, glow]


def toadstool_2():
    """A tall plum parasol lit from underneath, beads of dew hanging off its rim, with a companion."""
    rng = rng_for("HollowToadstool2")
    stem = Piece("Stalk", "Sand", (214, 198, 186), collide="Hull")
    top = Piece("Cap", "SmoothPlastic", PLUM, collide="None")
    dark = Piece("CapDark", "SmoothPlastic", PLUM_DARK, collide="None")
    glow = Piece("Gills", "Neon", TEAL, collide="None")
    spot = Piece("Spots", "SmoothPlastic", (222, 178, 214), collide="None")
    roots = Piece("Roots", "Wood", BARK, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    stem.tube(spline([(0, 0, -0.2), (-0.35, 0.1, 2.6), (-0.1, 0, 5.4), (0.45, 0, 8.0), (0.7, 0.05, 9.6)], 6), [lambda a, r=r: r * (1 + 0.06 * math.cos(4 * a)) for r in (1.1, 0.84, 0.68, 0.6, 0.54, 0.5, 0.46)], sides=8)
    m = frame((0.7, 0.05, 8.6), (0.2, 0.02, 1))
    R, H = 3.3, 3.3
    cap(top, m, R, H, "bell", seg=14, wave=(7, 0.1, 0.16, 0.0))
    gills(glow, m, R, H, "bell", n=11, inner=0.18, deep=0.12)
    revolve(dark, m, [(0.5 * R, 0.6 * H), (0.6 * R, 0.6 * H), (0.42 * R, 0.8 * H), (0.22 * R, 0.96 * H)], seg=10, tip=(0, 0, 1.06 * H))
    spots(spot, m, R, H, "bell", rng, ((0.34, 5, 1.1), (0.62, 2, 0.9)), 0.34, seg=5)
    for i in range(4):
        a = (i + 0.5) / 4 * TAU + 0.1
        p = m @ Vector((math.cos(a) * R * 0.97, math.sin(a) * R * 0.97, -0.1))
        thread(stem, p, rng.uniform(0.35, 1.0), rng, r=0.035, bead=glow, bead_r=0.12, sway=0.05)
    _stalk_foot(roots, moss, rng, 0.95)
    stem.tube(spline([(-1.0, 0.7, -0.1), (-1.7, 1.0, 2.0), (-1.9, 1.1, 4.0)], 4), [0.5, 0.38, 0.32, 0.28, 0.26], sides=7)
    m2 = frame((-1.9, 1.1, 3.6), (-0.2, 0.1, 1))
    cap(top, m2, 1.45, 1.4, "bell", seg=9)
    revolve(glow, m2, [(1.2, 0.1), (1.1, -0.06), (0.5, -0.12)], seg=9)
    spots(spot, m2, 1.45, 1.4, "bell", rng, ((0.4, 4, 1.0),), 0.19, seg=5)
    return [stem, top, dark, glow, spot, roots, moss]


def giant(kind):
    """A very large background mushroom, seen over the walls."""

    def make():
        rng = rng_for("HollowGiant", kind)
        stem = Piece("Stalk", "Sand", (176, 156, 160) if kind == 1 else (190, 164, 140), collide="None")
        top = Piece("Cap", "SmoothPlastic", PLUM if kind == 1 else (172, 78, 58), collide="None")
        glow = Piece("Gills", "Neon", TEAL if kind == 1 else AMBER, collide="None")
        shade = Piece("GillsDark", "SmoothPlastic", PLUM_DARK if kind == 1 else (118, 58, 50), collide="None")
        spot = Piece("Spots", "SmoothPlastic", (200, 150, 204) if kind == 1 else (240, 208, 160), collide="None")
        if kind == 1:
            stem.tube(spline([(0, 0, -1), (1.5, 0, 14), (-0.8, 0.5, 30), (0.6, 0, 46)], 5), [lambda a, r=r: r * (1 + 0.07 * math.cos(4 * a)) for r in (6.2, 4.0, 3.3, 2.9, 2.6, 2.4)], sides=8)
            m, R, H, k = frame((0.5, 0, 43), (0.06, -0.04, 1)), 18.0, 11.0, "flat"
            revolve(stem, frame((-0.2, 0.3, 36)), [(2.4, 0), (4.6, -2.0), (5.0, -1.4), (2.6, 1.0)], seg=8)
            kid = (frame((-11, 4, 24), (-0.2, 0.1, 1)), 7.0, 5.0)
            kid_stalk = [(-6, 3, -1), (-10.5, 4, 10), (-11, 4, 25)]
        else:
            stem.tube(spline([(0, 0, -1), (-1.4, 0, 12), (1.0, 0, 26), (0, 0, 38)], 5), [lambda a, r=r: r * (1 + 0.07 * math.cos(4 * a)) for r in (5.6, 3.8, 3.2, 2.8, 2.5, 2.3)], sides=8)
            m, R, H, k = frame((0, 0, 35), (-0.05, 0.05, 1)), 14.5, 12.0, "dome"
            revolve(stem, frame((0.6, 0, 29)), [(2.4, 0), (4.4, -1.8), (4.8, -1.2), (2.6, 0.9)], seg=8)
            kid = (frame((9, 3, 18), (0.2, 0.1, 1)), 6.0, 4.6)
            kid_stalk = [(5, 2, -1), (8.4, 3, 8), (9, 3, 19)]
        cap(top, m, R, H, k, seg=13, wave=(4, 0.5, 0.5, 0.5))
        gills(shade, m, R, H, k, n=8, inner=0.16, deep=0.1)
        # the glow: a band just inside the rim, between the gills and the lip
        z0 = CAPS[k][1][1] * H
        n = 15

        def lip(a, r, dz):
            w = math.sin(4 * a + 0.5) * r ** 3 * 0.5
            return tuple(m @ Vector((math.cos(a) * (r * R + w), math.sin(a) * (r * R + w), z0 + dz + w)))

        sleeve(glow, [[lip(i / n * TAU, r, dz) for r, dz in ((0.78, 0.03 * H), (0.9, 0.02 * H), (0.9, -0.075 * H), (0.78, -0.05 * H - (0.5 if i % 2 else 0)))] for i in range(n)])
        spots(spot, m, R, H, k, rng, ((0.24, 5, 0.9), (0.55, 2, 1.1)), R * 0.11, seg=5)
        stem.tube(spline(kid_stalk, 3), [2.0, 1.5, 1.2, 1.1], sides=6)
        cap(top, kid[0], kid[1], kid[2], "mid", seg=9)
        revolve(glow, kid[0], [(kid[1] * 0.88, 0.2), (kid[1] * 0.82, -0.5), (kid[1] * 0.4, -0.7)], seg=9)
        return [stem, top, glow, shade, spot]

    return make


def leaf(piece, at, out, length, width):
    """A small pointed leaf hanging from `at` towards `out`."""
    p, d = Vector(at), Vector(out).normalized()
    side = d.cross(Vector((0, 1, 0.1))).normalized()
    n = d.cross(side)
    mid = p + d * length * 0.42
    piece.loft([[tuple(mid + side * width / 2), tuple(mid + n * width * 0.16), tuple(mid - side * width / 2), tuple(p)]], tip=tuple(p + d * length))


def vines():
    """Mycelium and vines hanging down the inside top of a wall. Its turf lip runs back 0.7 into the
    wall; it hangs about 7 and sticks out 1.2."""
    rng = rng_for("HollowVines")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    vine = Piece("Vines", "Grass", (74, 98, 60), collide="None")
    leaves = Piece("Leaves", "LeafyGrass", MOSS_LIGHT, collide="None")
    thr = Piece("Threads", "SmoothPlastic", STALK, collide="None")
    top = Piece("Caps", "SmoothPlastic", PLUM, collide="None")
    glow = Piece("Beads", "Neon", TEAL, collide="None")
    amber = Piece("Lanterns", "Neon", AMBER, collide="None")
    for x, w in ((-1.9, 1.9), (-0.2, 2.2), (1.7, 1.8)):
        moss_pad(moss, (x, 0.0, -0.1 + rng.uniform(-0.1, 0.1)), w, 1.35, 0.3, rng, seg=8, sink=0.3)
    drape(moss, (2.7, 0.28, -0.3), (0.5, 0.28, -0.26), (0, 1, 0), (0.3, 2.1), rng, thick=0.24, bulge=0.1, over=0.2, step=0.38)
    drape(moss, (0.1, 0.24, -0.24), (-1.2, 0.24, -0.28), (0, 1, 0), (0.2, 1.2), rng, thick=0.24, bulge=0.1, over=0.2, step=0.38)
    drape(moss, (-1.0, 0.3, -0.26), (-2.7, 0.3, -0.32), (0, 1, 0), (0.3, 1.8), rng, thick=0.24, bulge=0.1, over=0.2, step=0.38)
    for i, (x, n) in enumerate(((-2.3, 4.6), (-1.45, 6.9), (-0.55, 3.8), (0.45, 5.8), (1.35, 7.0), (2.25, 4.4))):
        y0 = 0.34 + 0.12 * (i % 2)
        pts = [(x, y0, -0.2), (x + rng.uniform(-0.25, 0.25), y0 + 0.16, -n * 0.35), (x + rng.uniform(-0.3, 0.3), y0 + 0.02, -n * 0.7), (x + rng.uniform(-0.2, 0.2), y0 + 0.14, -n)]
        line = spline(pts, 6)
        vine.tube(line[:-1], [0.09, 0.08, 0.075, 0.065, 0.055, 0.045], sides=3, tip=line[-1])
        for k in range(1, 7):
            q = Vector(line[k])
            s = 1 if (k + i) % 2 else -1
            leaf(leaves, q, (s * 0.75, 0.35, -0.75), 0.62 - 0.04 * k, 0.32)
            if k % 2:
                leaf(leaves, q, (-s * 0.6, 0.45, -0.7), 0.5, 0.28)
    for x, n in ((-1.9, 2.9), (-1.0, 5.2), (0.0, 5.0), (0.9, 3.0), (1.8, 5.9)):
        thread(thr, (x, 0.62, -0.5), n - 0.5, rng, r=0.035, bead=glow, bead_r=0.14, sway=0.12)
    for x, z, k in ((-0.1, -2.6, 1.0), (1.85, -3.2, 0.75)):
        thr.tube([(x, 0.5, -0.5), (x + 0.05, 0.6, z + 0.9), (x, 0.62, z + 0.35)], [0.07, 0.055, 0.05], sides=4)
        revolve(amber, frame((x, 0.62, z)), [(0.2 * k, -0.28 * k), (0.31 * k, -0.18 * k), (0.28 * k, 0.28 * k)], seg=7)
        cap(top, frame((x, 0.62, z + 0.18 * k)), 0.5 * k, 0.44 * k, "mid", seg=8)
    return [moss, vine, leaves, thr, top, glow, amber]


def crate():
    """A forager's slatted crate, heaped with mushrooms."""
    rng = rng_for("HollowCrate")
    wood = Piece("Slats", "WoodPlanks", (156, 114, 74), collide="Box")
    dark = Piece("Posts", "Wood", (106, 74, 50), collide="None")
    rope = Piece("Rope", "Fabric", (206, 178, 128), collide="None")
    stem = Piece("Stalks", "SmoothPlastic", STALK, collide="None")
    red = Piece("CapsRed", "SmoothPlastic", RED, collide="None")
    ochre = Piece("CapsOchre", "SmoothPlastic", OCHRE, collide="None")
    plum = Piece("CapsPlum", "SmoothPlastic", PLUM, collide="None")
    spot = Piece("Spots", "SmoothPlastic", CREAM, collide="None")
    w, d, h = 3.2, 2.4, 1.75
    for sx in (-1, 1):
        for sy in (-1, 1):
            dark.box((0.3, 0.3, h + 0.15), at=(sx * (w / 2 - 0.27), sy * (d / 2 - 0.27), (h + 0.15) / 2), rot=(0, 0, rng.uniform(-2, 2)))
    for i, z in enumerate((0.36, 0.92, 1.48)):
        for s in (-1, 1):
            wood.jitter(wood.box((w + rng.uniform(-0.05, 0.1), 0.14, 0.44), at=(rng.uniform(-0.04, 0.04), s * (d / 2 - 0.06), z), rot=(0, rng.uniform(-1.4, 1.4), 0)), 0.02, rng)
            wood.jitter(wood.box((0.14, d - 0.34, 0.4), at=(s * (w / 2 - 0.1), 0, z + 0.03), rot=(rng.uniform(-1.2, 1.2), 0, 0)), 0.02, rng)
    dark.box((w - 0.36, d - 0.3, 1.15), at=(0, 0, 0.12 + 0.575))  # the dark bed under the mushrooms
    for s in (-1, 1):
        x = s * (w / 2 + 0.02)
        rope.tube(spline([(x, -0.5, 1.4), (x + s * 0.22, -0.35, 1.05), (x + s * 0.26, 0, 0.92), (x + s * 0.22, 0.35, 1.05), (x, 0.5, 1.4)], 6), [0.07] * 7, sides=4)
        for y in (-0.5, 0.5):
            drop(rope, (x + s * 0.03, y, 1.42), 0.13)
    heap = (
        (red, -0.82, 0.42, 1.55, 0.5, (-0.12, 0.1)), (ochre, 0.1, 0.5, 1.5, 0.46, (0.0, 0.1)), (plum, 0.9, 0.42, 1.55, 0.46, (0.1, 0.1)),
        (ochre, -0.88, -0.46, 1.52, 0.46, (-0.1, -0.1)), (plum, 0.02, -0.5, 1.55, 0.48, (0.0, -0.08)), (red, 0.88, -0.46, 1.56, 0.5, (0.1, -0.1)),
        (ochre, -0.42, -0.02, 2.0, 0.46, (-0.08, 0.04)), (red, 0.5, 0.0, 2.05, 0.5, (0.08, 0.04)),
    )
    for p, x, y, z, r, lean in heap:
        m = toadstool(stem, p, (x, y, z - 0.35), 0.55, r, r * 0.75, "mid", seg=8, lean=lean, r_stem=r * 0.34, sides=4, straight=1.0)
        if p is red:
            spots(spot, m, r, r * 0.75, "mid", rng, ((0.4, 4, 1.0),), r * 0.2, seg=5)
    # one that got away
    m = frame((2.15, 0.75, 0.28), (0.5, 0.4, -0.35))
    cap(ochre, m, 0.5, 0.36, "mid", seg=8)
    stem.tube([m @ Vector((0, 0, 0.1)), m @ Vector((0, 0, -0.5))], [0.14, 0.17], sides=5)
    return [wood, dark, rope, stem, red, ochre, plum, spot]


def lantern():
    """A standing lantern: a crooked root post curling over to hang a caged, glowing cap."""
    rng = rng_for("HollowLantern")
    roots = Piece("Post", "Wood", BARK, collide="Box")
    cage = Piece("Cage", "Wood", BARK_DARK, collide="None")
    stone = Piece("Stones", "Slate", STONE, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    top = Piece("Hood", "SmoothPlastic", RED, collide="None")
    spot = Piece("Spots", "SmoothPlastic", CREAM, collide="None")
    glow = Piece("Glow", "Neon", AMBER, collide="None", neon_light={"range": 18, "brightness": 1.2})
    braid(roots, [(-0.6, 0, -0.2), (-0.75, 0, 1.6), (-0.45, 0, 3.4), (-0.7, 0, 5.2), (-0.35, 0, 6.3)], 0.36, 0.24, 13, rng, turns=2.0, sides=5, spread=0.55)
    root(cage, [(-0.6, 0, 5.2), (-0.4, 0, 6.35), (0.15, 0, 6.85), (0.75, 0, 6.6), (0.85, 0, 6.1), (0.55, 0, 5.95), (0.45, 0, 6.2)], 0.25, 0.07, 13, rng, sides=5, knot=0.06, pointed=True)
    root(cage, [(-0.62, 0.1, 4.4), (-1.1, 0.3, 4.9), (-1.35, 0.35, 5.5), (-1.2, 0.4, 5.75)], 0.13, 0.05, 6, rng, sides=4, pointed=True)
    for i in range(6):
        a = i / 6 * TAU
        s = rng.uniform(0.5, 0.8)
        rock(stone, (-0.6 + math.cos(a) * 0.72, math.sin(a) * 0.72, s * 0.25), (s * 1.2, s, s * 0.95), rng, n=10, rot=(0, 0, math.degrees(a)))
    moss_pad(moss, (-0.6, 0, 0.05), 2.4, 2.2, 0.3, rng, seg=9, sink=0.2)
    moss_pad(moss, (-0.55, 0.0, 6.35), 0.75, 0.6, 0.2, rng, seg=6, sink=0.2)
    # the lantern
    x, z = 0.62, 4.6
    cage.tube([(x, 0, 6.02), (x, 0, 5.4)], [0.05, 0.05], sides=4)
    cap(top, frame((x, 0, z + 0.45)), 0.85, 0.7, "mid", seg=10)
    spots(spot, frame((x, 0, z + 0.45)), 0.85, 0.7, "mid", rng, ((0.35, 5, 1.0),), 0.15, seg=5)
    revolve(glow, frame((x, 0, z)), [(0.2, -0.55), (0.44, -0.36), (0.52, 0.05), (0.36, 0.55)], seg=9)
    for i in range(5):
        a = (i + 0.5) / 5 * TAU
        c, s = math.cos(a), math.sin(a)
        cage.tube(spline([(x + c * 0.5, s * 0.5, z + 0.5), (x + c * 0.63, s * 0.63, z), (x + c * 0.42, s * 0.42, z - 0.55), (x, 0, z - 0.72)], 4), [0.06] * 5, sides=4)
    drop(cage, (x, 0, z - 0.76), 0.14)
    for dx, dy, hh, r in ((0.5, 0.7, 0.5, 0.28), (0.2, 0.95, 0.3, 0.18)):
        toadstool(spot, top, (dx, dy, 0.1), hh, r, r * 0.8, "tiny", seg=7, lean=(0.06, 0.06), r_stem=r * 0.3, sides=4)
    return [roots, cage, stone, moss, top, spot, glow]


# ------------------------------------------------------------------------------- the Don's furniture


def plate(piece, outline, m, depth, inset=0.0, lift=0.0):
    """A flat outline (x, z) standing on frame m's XZ plane, `depth` thick along its +Y, its front
    edge bevelled by `inset`."""
    cx = sum(p[0] for p in outline) / len(outline)
    cz = sum(p[1] for p in outline) / len(outline)
    rows = [(lift, 0.0), (lift + depth * (0.6 if inset else 1.0), 0.0)]
    if inset:
        rows.append((lift + depth, inset))
    piece.loft([[tuple(m @ Vector((lerp(x, cx, q), y, lerp(z, cz, q)))) for x, z in outline] for y, q in rows])


FORK = [(-0.1, -2.1), (-0.17, -1.9), (-0.07, -0.2), (-0.12, 0.1), (-0.36, 0.5), (-0.36, 1.35), (-0.24, 1.35), (-0.22, 0.68), (-0.08, 0.68), (-0.06, 1.42), (0.06, 1.42), (0.08, 0.68), (0.22, 0.68), (0.24, 1.35), (0.36, 1.35), (0.36, 0.5), (0.12, 0.1), (0.07, -0.2), (0.17, -1.9), (0.1, -2.1)]


def fork(piece, m, depth, k=1.0):
    """A fork lying on frame m's XZ plane, as three convex-ish parts so its faces stay clean."""
    plate(piece, [(x * k, z * k) for x, z in ((0.1, -2.1), (0.17, -1.9), (0.07, -0.1), (-0.07, -0.1), (-0.17, -1.9), (-0.1, -2.1))], m, depth)
    plate(piece, [(x * k, z * k) for x, z in ((0.1, -0.16), (0.37, 0.4), (0.37, 0.7), (-0.37, 0.7), (-0.37, 0.4), (-0.1, -0.16))], m, depth * 0.6)
    for cx in (-0.28, 0.0, 0.28):
        plate(piece, [(x * k, z * k) for x, z in ((cx + 0.08, 0.6), (cx + 0.07, 1.3), (cx, 1.48), (cx - 0.07, 1.3), (cx - 0.08, 0.6))], m, depth)


def crest(gold, cream, cap_piece, m, k=1.0):
    """The Don's arms: crossed forks behind a mushroom."""
    from lowpoly import euler

    for s, lift in ((1, 0.0), (-1, 0.13)):
        fork(gold, m @ Matrix.Translation((0, lift * k, 0.25 * k)) @ Matrix.Rotation(math.radians(s * 35), 4, "Y"), 0.09 * k, k * 1.14)
    plate(cream, [(x * k, z * k) for x, z in ((0.26, -0.95), (0.36, -0.78), (0.22, 0.1), (-0.22, 0.1), (-0.36, -0.78), (-0.26, -0.95))], m, 0.12 * k, 0.1, lift=0.2 * k)
    dome_ = [(math.cos(t) * 0.86 * k, (math.sin(t) * 0.8) * k) for t in [math.pi * i / 8 for i in range(9)]]
    plate(cap_piece, [(0.6 * k, -0.12 * k)] + dome_ + [(-0.6 * k, -0.12 * k)], m, 0.22 * k, 0.14, lift=0.24 * k)


def banner():
    """The family banner: plum cloth on a root pole, gold trim, crossed forks behind a mushroom. Hangs
    from its origin like the vines, 8 down and 4 wide."""
    rng = rng_for("HollowBanner")
    cloth = Piece("Cloth", "Fabric", (104, 46, 92), collide="None")
    field = Piece("Field", "Fabric", (70, 34, 74), collide="None")
    gold = Piece("Gold", "Metal", (226, 180, 72), collide="None", variant="Gold")
    roots = Piece("Pole", "Wood", BARK, collide="None")
    cream = Piece("Cream", "Fabric", CREAM, collide="None")
    red = Piece("CrestCap", "Fabric", RED, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    root(roots, [(-2.3, 0.5, -0.5), (-1.0, 0.54, -0.42), (0.6, 0.5, -0.46), (2.3, 0.5, -0.4)], 0.2, 0.18, 4, rng, sides=6, knot=0.1)
    for s in (-1, 1):
        root(roots, [(s * 1.5, -0.6, -0.1), (s * 1.55, 0.2, 0.0), (s * 1.5, 0.52, -0.25)], 0.16, 0.12, 4, rng, sides=5)
        cap(red, frame((s * 2.36, 0.5, -0.44), (s, 0, 0.1)), 0.42, 0.4, "mid", seg=8)
        revolve(gold, frame((s * 2.22, 0.5, -0.44), (s, 0, 0.1)), [(0.26, -0.06), (0.26, 0.08)], seg=7)
    # the cloth: wavy, swallow-tailed, with a thickness
    nx, nz = 8, 6

    def drapery(x, z):
        return 0.46 + 0.07 * math.sin(x * 2.6 + 0.4) * min(1.0, -z / 3) + 0.02 * math.sin(z * 1.3)

    def bottom(x, half):
        return -7.9 + 1.25 * (1 - abs(x) / half)

    def sheet(piece, half, z_top, y_off, thick, inset_bottom=0.0):
        front, back = [], []
        for j in range(nz + 1):
            f, b = [], []
            for i in range(nx + 1):
                x = -half + 2 * half * i / nx
                z = lerp(z_top, bottom(x, 2.0) + inset_bottom, j / nz)
                y = drapery(x, z) + y_off
                f.append((x, y, z))
                b.append((x, y - thick, z))
            front.append(f)
            back.append(b)
        rings = []
        for f, b in zip(front, back):
            rings.append(f + list(reversed(b)))
        piece.loft(rings)

    sheet(cloth, 1.95, -0.42, 0.0, 0.1)
    sheet(field, 1.55, -0.78, 0.04, 0.08, inset_bottom=0.5)
    # gold braid and tassels
    for x0, x1, z0, z1 in ((-1.62, 1.62, -0.78, -0.78),):
        pts = [(lerp(x0, x1, i / 8), drapery(lerp(x0, x1, i / 8), z0) + 0.06, lerp(z0, z1, i / 8)) for i in range(9)]
        gold.tube(pts, [0.06] * 9, sides=3)
    for s in (-1, 1):
        pts = []
        for i in range(8):
            z = lerp(-0.7, bottom(1.6, 2.0) + 0.45, i / 7)
            pts.append((s * 1.62, drapery(s * 1.62, z) + 0.06, z))
        gold.tube(pts, [0.06] * 8, sides=3)
        pts = []
        for i in range(6):
            x = s * lerp(0, 1.62, i / 5)
            z = bottom(x, 2.0) + 0.45
            pts.append((x, drapery(x, z) + 0.06, z))
        gold.tube(pts, [0.06] * 6, sides=3)
        x, z = s * 1.9, bottom(1.9, 2.0)
        revolve(gold, frame((x, 0.46, z - 0.5)), [(0.17, 0.0), (0.1, 0.34), (0.15, 0.42), (0.06, 0.56)], seg=6)
    crest(gold, cream, red, facing((0, 0.6, -3.5), (0, 1, 0)), 1.05)
    for x, z, r in ((0.0, -3.08, 0.15), (-0.42, -3.22, 0.11), (0.42, -3.22, 0.11)):
        f = facing((x, 1.06, z - 0.02), (0, 1, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
        revolve(cream, f, [(r, -0.12), (r * 0.8, 0.05)], seg=6)
    moss_pad(moss, (-1.3, 0.48, -0.28), 1.2, 0.55, 0.22, rng, seg=7, sink=0.2)
    drape(moss, (1.8, 0.62, -0.4), (0.9, 0.62, -0.4), (0, 1, 0), (0.25, 0.75), rng, thick=0.08, bulge=0.06, over=0.25, step=0.3)
    return [cloth, field, gold, roots, cream, red, moss]


def pillow(piece, m, w, d, h, rng, n=3.2, seg=16, sag=0.0):
    """A plump cushion standing on frame m's XY plane."""
    rings = []
    for k, z in ((0.72, 0.0), (0.97, 0.22), (1.0, 0.5), (0.9, 0.82), (0.5, 1.0 - sag)):
        rings.append([tuple(m @ Vector((sup(math.cos(a), n) * w / 2 * k, sup(math.sin(a), n) * d / 2 * k, z * h))) for a in [(i + 0.5) / seg * TAU for i in range(seg)]])
    piece.loft(rings, tip=tuple(m @ Vector((0, 0, h * (1.0 - sag * 1.6)))))


def throne():
    """Don Portobello's armchair: oversized, crooked, grown of roots and bark, buttoned in velvet moss
    under a cap canopy, with a toadstool side table set for tea. About 16 wide and 14 tall, facing +Y.
    The chair stands at x = -1.6, the table at x = 5.9."""
    rng = rng_for("HollowThrone")
    roots = Piece("Roots", "Wood", BARK, collide="Default")
    dark = Piece("Bark", "Wood", BARK_DARK, collide="None")
    velvet = Piece("Velvet", "Fabric", (78, 112, 62), collide="None")
    velvet2 = Piece("VelvetDark", "Fabric", (58, 86, 52), collide="None")
    top = Piece("Canopy", "SmoothPlastic", PLUM, collide="None")
    gill = Piece("Gills", "SmoothPlastic", GILL, collide="None")
    china = Piece("China", "SmoothPlastic", CREAM, collide="None")
    gold = Piece("Gold", "Metal", (226, 180, 72), collide="None", variant="Gold")
    red = Piece("Table", "SmoothPlastic", RED, collide="None")
    moss = Piece("Moss", "LeafyGrass", MOSS, collide="None")
    stone = Piece("Stones", "Slate", STONE, collide="None")
    glow = Piece("Glow", "Neon", AMBER, collide="None", neon_light={"range": 20, "brightness": 1.2})
    ox = -1.6

    def at(x, y, z):
        return (ox + x, y, z)

    # a ring of stones round a mossy rug
    for i in range(9):
        a = (i + 0.5) / 9 * TAU
        s = rng.uniform(1.5, 2.1)
        rock(stone, at(math.cos(a) * 4.9, -0.3 + math.sin(a) * 3.7, 0.1), (s * 1.2, s, 0.9), rng, n=10, rot=(0, 0, math.degrees(a) + 90))
    moss_pad(moss, at(0, -0.3, 0.1), 9.6, 7.2, 0.3, rng, seg=13, sink=0.3)
    # clawed root legs
    for sx in (-1, 1):
        for sy, y0 in ((1, 2.5), (-1, -2.9)):
            root(roots, [at(sx * 5.0, y0 + sy * 1.1, 0.05), at(sx * 4.3, y0 + sy * 0.4, 0.5), at(sx * 3.7, y0, 1.4), at(sx * 3.9, y0 - sy * 0.3, 2.6)], 0.5, 0.85, 3, rng, sides=6, knot=0.06)
            for d in (-0.55, 0.55):
                root(roots, [at(sx * 4.2, y0 + sy * 0.4, 0.75), at(sx * 4.8 + d * 0.3, y0 + sy * 0.8 + d * 0.6, 0.35), at(sx * (5.5 + d * 0.3), y0 + sy * 1.3 + d * 1.3, -0.05)], 0.36, 0.28, 2, rng, sides=4, pointed=True)
    # seat frame: a bark apron under an arched skirt of roots, with a gold cap at its middle
    dark.loft([[at(sup(math.cos(a), 5) * 4.25 * k, -0.25 + sup(math.sin(a), 5) * 3.25 * k, z) for a in [(i + 0.5) / 12 * TAU for i in range(12)]] for k, z in ((0.95, 2.1), (1.0, 2.35), (1.0, 3.45))])
    root(roots, [at(-4.2, 3.0, 2.5), at(-2.0, 3.2, 1.95), at(0, 3.2, 2.5), at(2.0, 3.2, 1.95), at(4.2, 3.0, 2.5)], 0.36, 0.36, 8, rng, sides=4)
    root(roots, [at(-4.1, 3.05, 3.2), at(-1.5, 3.2, 3.05), at(1.2, 3.2, 3.25), at(4.1, 3.05, 3.1)], 0.26, 0.28, 6, rng, sides=4)
    cap(gold, facing(at(0, 3.38, 2.45), (0, 1, 0)) @ Matrix.Rotation(0.0, 4, "Z"), 0.75, 0.62, "mid", seg=8)
    # cushion, sagging where he sits
    pillow(velvet, frame(at(0, 0.15, 3.2)), 7.3, 6.2, 1.35, rng, seg=12, sag=0.14)
    # rolled arms: twisted roots behind scrolls like cut log ends, padded on top
    for s in (-1, 1):
        braid(roots, [at(s * 4.1, 2.5, 2.3), at(s * 4.35, 2.7, 4.2), at(s * 4.5, 2.3, 5.2), at(s * 4.45, 0.4, 5.65), at(s * 4.1, -2.6, 6.4)], 0.8, 0.62, 8, rng, turns=1.4, sides=4, spread=0.46, phase=s)
        m = facing(at(s * 4.45, 3.25, 5.15), (s * 0.12, 1, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
        revolve(dark, m, [(0.8, -1.0), (1.02, 0.05), (0.92, 0.34)], seg=10)
        revolve(gill, m, [(0.76, 0.2), (0.74, 0.41)], seg=10)
        revolve(dark, m, [(0.48, 0.25), (0.46, 0.48)], seg=7)
        revolve(gold, m, [(0.24, 0.3), (0.2, 0.56)], seg=6)
        pillow(velvet, frame(at(s * 4.4, 0.55, 5.9), (s * 0.05, 0.1, 1)), 1.6, 3.8, 0.6, rng, seg=8)
        dark.loft([[at(s * x, y, z) for y, z in ((2.7, 3.0), (2.7, 4.8), (0.8, 5.4), (-2.4, 5.8), (-2.8, 3.0))] for x in (3.7, 4.14)])  # side panel under the arm

    # the back: two crooked root uprights curling at the top, with a buttoned panel between
    def back(x, z, y=0.0):
        return at(x + 0.05 * (z - 4), -2.55 - 0.16 * (z - 3) + y, z)

    for pts in (
        [back(-3.9, 2.6), back(-4.1, 5.5), back(-3.7, 8.4), back(-4.0, 10.6), back(-4.9, 11.4, 0.1), back(-5.3, 10.8, 0.2), back(-4.9, 10.4, 0.2)],
        [back(3.9, 2.6), back(3.9, 5.6), back(4.2, 8.2), back(3.8, 10.2), back(4.5, 11.1, 0.1), back(5.0, 10.7, 0.2), back(4.7, 10.2, 0.2)],
    ):
        root(roots, pts, 0.95, 0.34, 10, rng, sides=6, knot=0.08)
    dark.loft([[back(x * k, z, y) for x, z in ((-3.8, 3.0), (3.8, 3.0), (3.9, 8.0), (3.5, 10.2), (1.6, 11.2), (-1.4, 11.3), (-3.5, 10.4), (-3.9, 8.0))] for y, k in ((-0.6, 0.92), (0.0, 1.0))])
    root(roots, [back(-3.5, 10.2, 0.05), back(-1.8, 11.4, 0.1), back(0.2, 11.1, 0.15), back(1.8, 11.4, 0.1), back(3.5, 10.0, 0.05)], 0.42, 0.42, 8, rng, sides=5)
    # the spine behind it, forking up to carry the canopy
    root(roots, [back(0.2, 2.2, -0.5), back(-0.3, 5.0, -0.75), back(0.2, 8.0, -0.7), back(0.1, 10.8, -0.5), back(0.4, 12.6, 0.2)], 0.75, 0.5, 5, rng, sides=6)
    for s in (-1, 1):
        root(roots, [back(0.0, 4.6, -0.7), back(s * 1.6, 6.6, -0.7), back(s * 3.0, 8.6, -0.5), back(s * 3.7, 10.0, -0.2)], 0.42, 0.28, 3, rng, sides=4)
    # buttoned tufts in a diamond pattern
    o = Vector((0, 1, 0.16)).normalized()
    for row in range(6):
        n = 4 if row % 2 == 0 else 3
        for i in range(n):
            x, z = (i - (n - 1) / 2) * 1.62, 4.75 + row * 1.02
            c = Vector(back(x, z, 0.0))
            f = [Vector(back(x + dx * 0.86, z + dz * 1.08, 0.0)) for dx, dz in ((0, -1), (1, 0), (0, 1), (-1, 0))]
            (velvet if row % 2 == 0 else velvet2).loft([[tuple(p - o * 0.1) for p in f], [tuple(c + (p - c) * 0.6 + o * 0.42) for p in f]], tip=tuple(c + o * 0.52))
    for row in range(5):
        n = 3 if row % 2 == 0 else 2
        for i in range(n):
            x = (i - (n - 1) / 2) * 1.62
            revolve(gold, frame(back(x, 4.8 + row * 1.02, 0.1), (0, 1, 0.16)), [(0.28, -0.15)], seg=5, tip=(0, 0, 0.26))
    # the canopy: a great plum cap leaning over him, fringed with gold
    m = frame(at(0.5, -1.7, 11.35), (0.1, 0.12, 1))
    R, H = 5.7, 2.9
    cap(top, m, R, H, "dome", seg=16, wave=(5, 0.18, 0.18, 0.3))
    gills(gill, m, R, H, "dome", n=10, inner=0.2, deep=0.08)
    spots(china, m, R, H, "dome", rng, ((0.22, 5, 0.95), (0.54, 2, 1.2)), 0.64, seg=5)
    for i in range(8):
        a = (i + 0.62) / 8 * TAU
        w = math.sin(5 * a + 0.3)
        p = m @ Vector((math.cos(a) * (R * 0.95 + 0.15 * w), math.sin(a) * (R * 0.95 + 0.15 * w), -0.06 + 0.15 * w))
        revolve(gold, frame(p - Vector((0, 0, 0.55))), [(0.15, 0.0), (0.06, 0.66)], seg=5)
    for x, n in ((-3.6, 1.6), (3.7, 1.3)):  # two lanterns hanging under its brim
        p = Vector(at(x, 1.6, 11.0))
        gold.tube([p, p - Vector((0, 0, n))], [0.05, 0.05], sides=3)
        q = p - Vector((0, 0, n + 0.3))
        revolve(glow, frame(q), [(0.2, -0.34), (0.36, -0.2), (0.3, 0.3)], seg=7)
        cap(red, frame(q + Vector((0, 0, 0.2))), 0.55, 0.45, "mid", seg=7)
    # footstool: a puffball with a moss cushion
    f = frame(at(-0.6, 5.9, 0.0), (0.05, 0.03, 1))
    revolve(gill, f, [(0.9, -0.1), (1.5, 0.35), (1.6, 0.8), (1.3, 1.15)], seg=9)
    pillow(velvet, f @ Matrix.Translation((0, 0, 1.0)), 2.7, 2.5, 0.5, rng, n=2.2, seg=8)
    # the side table: a flat red toadstool, set for tea
    tx, ty, tz = 5.9, 1.6, 4.3
    stalk(gill, (tx - 0.2, ty, -0.1), (tx, ty, tz - 0.2), 0.75, 0.5, sides=7, steps=3, bend=(0.2, 0, 0), bulb=1.6)
    revolve(red, frame((tx, ty, tz - 0.5), (0.02, 0.0, 1)), [(0.5, 0.1), (1.9, -0.06), (2.25, 0.12), (1.95, 0.5)], seg=15, wave=(5, 0.06, 0.0, 1))
    revolve(china, frame((tx, ty, tz - 0.06)), [(1.6, 0.0), (1.55, 0.1)], seg=14, wave=(7, 0.1, 0.0, 0))  # doily
    zt = tz + 0.04
    # teapot: a spotted cap for a lid
    px, py = tx - 0.45, ty - 0.35
    revolve(china, frame((px, py, zt)), [(0.44, -0.02), (0.72, 0.4), (0.7, 0.74), (0.46, 0.98)], seg=8)
    cap(red, frame((px, py, zt + 0.98)), 0.6, 0.42, "mid", seg=8)
    revolve(gold, frame((px, py, zt + 1.48)), [(0.04, -0.12), (0.13, 0.0)], seg=5, tip=(0, 0, 0.13))
    spots(china, frame((px, py, zt + 0.98)), 0.6, 0.42, "mid", rng, ((0.35, 4, 1.0),), 0.12, seg=4)
    china.tube(spline([(px + 0.5, py + 0.35, zt + 0.35), (px + 0.85, py + 0.6, zt + 0.55), (px + 0.95, py + 0.68, zt + 0.9), (px + 1.12, py + 0.8, zt + 1.0)], 4), [0.18, 0.15, 0.11, 0.09, 0.09], sides=5)
    gold.tube(spline([(px - 0.48, py - 0.35, zt + 0.82), (px - 0.95, py - 0.65, zt + 0.85), (px - 0.98, py - 0.68, zt + 0.45), (px - 0.5, py - 0.35, zt + 0.25)], 5), [0.07] * 6, sides=4)
    # cups, saucers and sugar
    for cx, cy in ((tx + 0.75, ty + 0.75), (tx + 0.85, ty - 0.75)):
        revolve(china, frame((cx, cy, zt)), [(0.2, -0.02), (0.48, 0.08)], seg=7)
        revolve(china, frame((cx, cy, zt + 0.07)), [(0.15, -0.02), (0.34, 0.42)], seg=7)
        revolve(dark, frame((cx, cy, zt + 0.4)), [(0.27, 0.0), (0.27, 0.12)], seg=7)
        sleeve(gold, [[(cx + 0.32 + (0.15 + 0.05 * math.cos(b)) * math.cos(a), cy + 0.05 * math.sin(b), zt + 0.3 + (0.15 + 0.05 * math.cos(b)) * math.sin(a)) for b in (0.4, 2.5, 4.6)] for a in [k / 6 * TAU for k in range(6)]])
    for x, y, t in ((-0.1, 0.95, 10), (0.16, 1.2, 40)):
        china.box((0.2, 0.2, 0.2), at=(tx + x, ty + y, zt + 0.16), rot=(0, 0, t))
    # moss and little caps on the crooked bits
    for p, w, d in ((back(-4.0, 10.9), 1.4, 1.1), (back(4.0, 10.5), 1.3, 1.0)):
        moss_pad(moss, p, w, d, 0.4, rng, seg=6, sink=0.35)
    for x, y, hh, r in ((-6.1, 2.6, 0.9, 0.6), (4.3, -2.9, 0.8, 0.5)):
        m = toadstool(gill, red, (x, y, 0.1), hh, r, r * 0.8, "mid", seg=7, lean=(0.1, 0.08), r_stem=r * 0.28, sides=4)
        spots(china, m, r, r * 0.8, "mid", rng, ((0.4, 3, 1.0),), r * 0.2, seg=4)
    return [roots, dark, velvet, velvet2, top, gill, china, gold, red, moss, stone, glow]


MODELS = {
    "HollowWall1": wall(1),
    "HollowWall2": wall(2),
    "HollowPillar": pillar,
    "HollowPillarBroken": pillar_broken,
    "HollowArch": arch,
    "HollowDoor": door,
    "HollowLamp": lamp,
    "HollowPath": path,
    "HollowSpawn": spawn,
    "HollowPortal": portal,
    "HollowRock1": hollow_rock(1),
    "HollowRock2": hollow_rock(2),
    "HollowRock3": hollow_rock(3),
    "HollowShrooms": shrooms,
    "HollowFern": fern,
    "HollowPuffball": puffball,
    "HollowSprouts": sprouts,
    "HollowLog": log,
    "HollowRoots": roots_prop,
    "HollowToadstool1": toadstool_1,
    "HollowToadstool2": toadstool_2,
    "HollowGiant1": giant(1),
    "HollowGiant2": giant(2),
    "HollowVines": vines,
    "HollowCrate": crate,
    "HollowLantern": lantern,
    "HollowThrone": throne,
    "HollowBanner": banner,
}
