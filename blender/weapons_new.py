"""New weapons: a great axe, a sword and shield and a pair of twin blades for each dungeon, and the five
oldest weapons made again.

Weapons are built round the GRIP at the origin: the blade or head runs along +Y, the pommel is at -Y,
the cutting edge faces -Z (down, in the hand) and the thickness is along X. Shields are built round
the arm strap: the face is toward -X, up is +Z.

Names the game reads: "Blade" (the swing trail hangs on it, and its width tells which way the edge
is), a name with "Edge" in it (an off-centre strip: makes that the only sharp side), "Accent" (takes
on the rarity's colour, glows from Epic up, so it's kept small).
"""

import math

import bmesh
from mathutils import Matrix, Vector

from lowpoly import Piece, rng_for

TAU = math.tau

# steel and gold
STEEL_BRIGHT = (222, 228, 236)
GOLD = (236, 190, 72)
GOLD_PALE = (250, 224, 140)
# Slime Meadow
OAK = (134, 92, 56)
GEL = (104, 224, 96)
GEL_PALE = (206, 255, 178)
LEAF = (96, 170, 70)
ROYAL = (40, 66, 170)
ROYAL_LIGHT = (74, 118, 224)
# Mushroom Hollow
BARK = (118, 84, 60)
CAP_RED = (190, 68, 56)
CREAM = (246, 234, 210)
GLOOM = (62, 40, 92)
VIOLET = (186, 120, 255)
LILAC = (214, 190, 244)
TEAL = (96, 240, 214)
AMBER = (255, 184, 84)
# Sunken Crypt
VERDIGRIS = (78, 142, 126)
IRON = (66, 68, 76)
BARNACLE = (214, 208, 190)
GHOST = (110, 255, 220)
CORAL = (240, 118, 104)
SHELL = (246, 178, 158)
SHELL_PALE = (252, 232, 212)
SEA = (34, 108, 146)
FOAM = (246, 252, 252)


def P(name, material, color, **kw):
    return Piece(name, material, color, collide="None", **kw)


# ================================================================================ shape helpers


def put(m, pieces, fn):
    """Runs fn() and moves whatever it added to these pieces by the matrix m."""
    before = [set(p.bm.verts) for p in pieces]
    fn()
    for p, old in zip(pieces, before):
        bmesh.ops.transform(p.bm, matrix=m, verts=[v for v in p.bm.verts if v not in old])


def both(pieces, fn):
    """Runs fn() as drawn, then again turned half way round the blade (x and z flipped)."""
    fn()
    put(Matrix.Rotation(math.pi, 4, "Y"), pieces, fn)


def mirror_x(pieces, fn):
    """Runs fn() as drawn (on the +X side), then again reflected onto the -X side."""
    fn()
    put(Matrix.Diagonal((-1, 1, 1, 1)), pieces, fn)


def mirror_z(pieces, fn):
    fn()
    put(Matrix.Diagonal((1, 1, -1, 1)), pieces, fn)


def aim(at, normal, spin=0.0):
    """A matrix standing local +Z along `normal` at `at`, turned `spin` radians about it."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized())
    return Matrix.Translation(at) @ q.to_matrix().to_4x4() @ Matrix.Rotation(spin, 4, "Z")


def loft(piece, rings, tip0=None, tip1=None, closed=False):
    """Rings of points joined one to the next; the ends are capped, or closed to a tip."""
    bm = piece.bm
    vr = [[bm.verts.new(Vector(p)) for p in r] for r in rings]
    n = len(rings[0])
    for a, b in list(zip(vr, vr[1:])) + ([(vr[-1], vr[0])] if closed else []):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if closed:
        return
    for ring, tip in ((vr[0], tip0), (vr[-1], tip1)):
        if tip is None:
            bm.faces.new(ring)
        else:
            t = bm.verts.new(Vector(tip))
            for i in range(n):
                bm.faces.new((ring[i], ring[(i + 1) % n], t))


def sym(half):
    """A closed ring from its right half [(x, s)], bottom to top (points with x = 0 aren't doubled)."""
    return list(half) + [(-x, s) for x, s in reversed(half) if x > 1e-6]


def blade(piece, stations, tip=None):
    """Cross-sections along Y: [(y, half)], half as in sym() with s = z."""
    loft(piece, [[(x, y, z) for x, z in sym(h)] for y, h in stations], tip1=tip)


def curved(piece, path, halves, tip=None):
    """Like blade(), along a bent path [(y, z)]: s is measured toward the spine (+Z side)."""
    rings = []
    for i, (y, z) in enumerate(path):
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        rings.append([(x, y - t.y * s, z + t.x * s) for x, s in sym(halves[i])])
    loft(piece, rings, tip1=tip)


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
        m = (n1 + n2) / max(0.5, 1 + n1.dot(n2))
        out.append((b[0] + m.x * d, b[1] + m.y * d))
    return out


def plate(piece, pts, x0, x1, c=0.04):
    """An outline drawn in Y/Z [(y, z)], from x0 to x1, its edges chamfered by c."""
    small = inset(pts, c) if c else pts
    rings = []
    if c:
        rings.append([(x0, y, z) for y, z in small])
        rings.append([(x0 + c, y, z) for y, z in pts])
        rings.append([(x1 - c, y, z) for y, z in pts])
        rings.append([(x1, y, z) for y, z in small])
    else:
        rings = [[(x0, y, z) for y, z in pts], [(x1, y, z) for y, z in pts]]
    loft(piece, rings)


def band(piece, a, b, ta, tb, shoulder=None):
    """A wedge between two lines drawn in Y/Z: ta half-thick along line a, tb along line b.
    `shoulder` = (t, x) adds a ridge at fraction t of the way, x half-thick."""
    rings = []
    for (ya, za), (yb, zb) in zip(a, b):
        ring = [(ta, ya, za)]
        if shoulder:
            t, x = shoulder
            ring.append((x, ya + (yb - ya) * t, za + (zb - za) * t))
        ring.append((tb, yb, zb))
        ring += [(-x, y, z) for x, y, z in reversed(ring)]
        rings.append(ring)
    loft(piece, rings)


def ribbon(piece, pts, widths, x0, x1):
    """A raised line on a blade's faces: follows [(y, z)], `widths` wide, from x0 to x1. Ends in points."""
    left, right = [], []
    for i, (y, z) in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        w = widths[i] / 2
        left.append((y - t.y * w, z + t.x * w))
        right.append((y + t.y * w, z - t.x * w))
    if widths[0] == 0:
        left = left[1:]
    if widths[-1] == 0:
        left = left[:-1]
    plate(piece, right + left[::-1], x0, x1, c=0)


def turned(piece, profile, seg=8, sq=(1, 1), m=None, spin=0.0):
    """A shape turned round the Y axis: [(y, r)]; a first or last r of 0 closes to a point."""
    m = m or Matrix.Identity(4)
    tip0 = tuple(m @ Vector((0, profile[0][0], 0))) if profile[0][1] == 0 else None
    tip1 = tuple(m @ Vector((0, profile[-1][0], 0))) if profile[-1][1] == 0 else None
    rings = []
    for y, r in profile:
        if r == 0:
            continue
        rings.append([tuple(m @ Vector((math.cos(k / seg * TAU + spin) * r * sq[0], y, math.sin(k / seg * TAU + spin) * r * sq[1]))) for k in range(seg)])
    loft(piece, rings, tip0, tip1)


def stand(piece, profile, at, normal, seg=6, spin=0.0, sq=(1, 1)):
    """A shape turned round `normal` standing at `at`: [(r, h)]; a last r of 0 closes to a point."""
    m = aim(at, normal, spin)
    rings = [[tuple(m @ Vector((math.cos(k / seg * TAU) * r * sq[0], math.sin(k / seg * TAU) * r * sq[1], h))) for k in range(seg)] for r, h in profile if r]
    tip = tuple(m @ Vector((0, 0, profile[-1][1]))) if profile[-1][0] == 0 else None
    loft(piece, rings, tip1=tip)


def dome(piece, at, normal, r, h, seg=6, sink=0.05, spin=0.0, sq=(1, 1)):
    """A rivet, spot or bubble: a low dome sitting on a surface."""
    stand(piece, [(r, -sink), (r * 0.94, h * 0.35), (r * 0.6, h * 0.85), (0, h)], at, normal, seg, spin, sq)


def stud(piece, at, normal, r, h, seg=6, sink=0.04):
    stand(piece, [(r, -sink), (r * 0.7, h * 0.75), (0, h)], at, normal, seg)


def jewel(piece, at, normal, r, h, seg=6, sink=0.05, sq=(1, 1), spin=0.0):
    """A cut stone: straight girdle, sloped crown, flat top."""
    stand(piece, [(r, -sink), (r, h * 0.35), (r * 0.58, h)], at, normal, seg, spin, sq)


def drop(piece, at, d, length, r0, r1, seg=6):
    """A drip of slime running from `at` along `d`: thin neck, fat end."""
    stand(piece, [(r0, -0.06), (r0 * 0.75, length * 0.18), (r1 * 0.72, length * 0.45), (r1, length * 0.72), (r1 * 0.72, length * 0.92), (0, length)], at, d, seg)


def ring(piece, y, r, h, seg=10, bulge=0.75, sq=(1, 1)):
    """A collar round the haft: h long, rounded over."""
    turned(piece, [(y - h / 2, r * bulge), (y - h / 4, r), (y + h / 4, r), (y + h / 2, r * bulge)], seg, sq)


def wrap(piece, y0, y1, r, turns, seg=8, tilt=0.35, sq=(1, 1)):
    """A wound grip: each turn swells then pinches, and every ring leans, so it reads as a strap
    wound round and round."""
    pitch = (y1 - y0) / turns
    rings = []
    lean = tilt * pitch
    for i in range(turns * 2 + 1):
        f = i / (turns * 2)
        y = y0 + (y1 - y0) * f
        rr = r * (1.09 if i % 2 else 0.89)
        k = 0 if i in (0, turns * 2) else lean
        rings.append([(math.cos(j / seg * TAU) * rr * sq[0], y + k * math.sin(j / seg * TAU), math.sin(j / seg * TAU) * rr * sq[1]) for j in range(seg)])
    loft(piece, rings)


def torus(piece, r, thick, at, normal, seg=10, sides=5, sq=(1, 1), spin=0.0):
    m = aim(at, normal, spin)
    rings = []
    for k in range(seg):
        a = k / seg * TAU
        rings.append([tuple(m @ Vector((math.cos(a) * (r * sq[0] + math.cos(b) * thick), math.sin(a) * (r * sq[1] + math.cos(b) * thick), math.sin(b) * thick))) for b in [(j + 0.5) / sides * TAU for j in range(sides)]])
    loft(piece, rings, closed=True)


def link(piece, at, along, normal, length, width, thick, sides=4):
    """A chain link: long axis `along`, lying flat across `normal`."""
    u, n = Vector(along).normalized(), Vector(normal).normalized()
    n = (n - u * n.dot(u)).normalized()
    v = n.cross(u)
    c = Vector(at)
    h, w = length / 2, width / 2
    outline = [(h, 0.0), (h * 0.55, w), (-h * 0.55, w), (-h, 0.0), (-h * 0.55, -w), (h * 0.55, -w)]
    rings = []
    for a, b in outline:
        o = (u * a + v * b).normalized()
        rings.append([tuple(c + u * a + v * b + o * math.cos(t) * thick + n * math.sin(t) * thick) for t in [(j + 0.5) / sides * TAU for j in range(sides)]])
    loft(piece, rings, closed=True)


def leaf(piece, at, d, up, length, width, thick=0.05, bend=0.0):
    """A chunky leaf from `at` along `d`, its face toward `up`, curling by `bend`."""
    d, up = Vector(d).normalized(), Vector(up)
    up = (up - d * up.dot(d)).normalized()
    side = d.cross(up)
    rings = []
    for t, w in ((0.0, 0.16), (0.22, 0.78), (0.48, 1.0), (0.76, 0.62)):
        c = Vector(at) + d * length * t + up * bend * t * t
        rings.append([tuple(c + side * width / 2 * w), tuple(c + up * thick), tuple(c - side * width / 2 * w), tuple(c - up * thick * 0.6)])
    loft(piece, rings, tip1=tuple(Vector(at) + d * length + up * bend))


def barnacle(piece, at, normal, r, rng, seg=5):
    """A little volcano with a dished top."""
    m = aim(at, normal, rng.uniform(0, TAU))
    h = r * rng.uniform(0.8, 1.15)
    rings = [[tuple(m @ Vector((math.cos(k / seg * TAU) * rr, math.sin(k / seg * TAU) * rr, z))) for k in range(seg)] for rr, z in ((r, -0.35 * r), (r * 0.6, h))]
    loft(piece, rings, tip1=tuple(m @ Vector((0, 0, h * 0.4))))


def fan(piece, c, angles, radii, profile, dirz=-1, squeeze=None):
    """A shelf of fungus: the cross-section `profile` [(fraction of the radius, half-thickness)] swept
    round the point c = (y, z), angles measured from the dirz Z direction."""
    rings = []
    for i, (a, r) in enumerate(zip(angles, radii)):
        s = squeeze[i] if squeeze else 1.0
        half = [(x * s, c[0] + math.sin(math.radians(a)) * r * f, c[1] + dirz * math.cos(math.radians(a)) * r * f) for f, x in profile]
        rings.append(half + [(-x, y, z) for x, y, z in reversed(half)])
    loft(piece, rings)


def mushroom(stem, cap, at, normal, h, r, seg=6):
    """A little mushroom: stem and cap."""
    stand(stem, [(r * 0.42, -0.06), (r * 0.3, h * 0.5), (r * 0.34, h * 0.8)], at, normal, 5)
    stand(cap, [(r * 0.55, h * 0.62), (r, h * 0.66), (r * 0.86, h * 0.98), (r * 0.45, h * 1.2), (0, h * 1.26)], at, normal, seg)


def box(piece, size, at, c=0.04, m=None):
    """A box with chamfered edges all round its X/Z outline and its Y ends."""
    sx, sy, sz = (v / 2 for v in size)
    out = []
    for y, k in ((-sy, c), (-sy + c, 0), (sy - c, 0), (sy, c)):
        a, b = sx - k, sz - k
        out.append([(a, y, -b + c), (a, y, b - c), (a - c, y, b), (-a + c, y, b), (-a, y, b - c), (-a, y, -b + c), (-a + c, y, -b), (a - c, y, -b)])
    m = (m or Matrix.Identity(4))
    m = Matrix.Translation(at) @ m
    loft(piece, [[tuple(m @ Vector(p)) for p in r] for r in out])


# =================================================================================== great axes


def meadow_splitter():
    """A woodsman's splitting maul that King Gloop's slimes got into: oak haft, a bearded steel crescent
    with gel running down it, gel oozing out of the eye, leaf charms on a cord."""
    steel = P("Blade", "Metal", (140, 150, 164), variant="HammeredSteel")
    edge = P("HonedEdge", "Metal", STEEL_BRIGHT, variant="HammeredSteel")
    haft = P("Haft", "Wood", OAK)
    grip = P("Grip", "Leather", (92, 58, 38), variant="GrainLeather")
    gel = P("Gel", "Glass", GEL, variant="GelCore", transparency=0.12)
    leaves = P("Leaves", "SmoothPlastic", LEAF)
    accent = P("Accent", "Metal", GOLD, variant="Gold")

    # haft: swells under the head, its end poking out of the top
    turned(haft, [(-1.8, 0.12), (0.44, 0.12), (0.54, 0.16), (0.95, 0.175), (1.7, 0.15), (2.4, 0.175), (3.92, 0.18), (4.0, 0.12)], seg=8)
    wrap(grip, -1.62, 0.52, 0.175, 8, seg=7)
    torus(grip, 0.17, 0.055, (0, 1.6, 0), (0, 1, 0), seg=8, sides=3)  # the charms' cord
    # butt: a gold cap holding a gel drop
    turned(accent, [(-2.02, 0.15), (-1.97, 0.2), (-1.78, 0.21), (-1.66, 0.17)], seg=7)
    turned(gel, [(-2.3, 0), (-2.2, 0.11), (-2.1, 0.15), (-1.96, 0.13)], seg=7)

    # the eye: an eight-sided socket round the haft
    turned(steel, [(2.58, 0.22), (2.64, 0.3), (2.8, 0.3), (2.86, 0.26), (3.48, 0.26), (3.54, 0.3), (3.7, 0.3), (3.76, 0.22)], seg=8, spin=TAU / 16)
    # the crescent, with a long beard
    inner = [(4.56, -0.6), (4.3, -0.92), (3.94, -1.15), (3.5, -1.28), (3.04, -1.31), (2.56, -1.28), (2.1, -1.18), (1.7, -1.02), (1.36, -0.82)]
    outer = [(4.78, -0.56), (4.54, -1.1), (4.1, -1.45), (3.58, -1.63), (3.04, -1.68), (2.5, -1.64), (1.98, -1.5), (1.5, -1.24), (1.1, -0.78)]
    body = [(3.6, -0.1), (3.52, -0.38), (3.68, -0.54), (4.0, -0.6), (4.3, -0.56)] + inner + [(1.76, -0.82), (2.16, -0.72), (2.52, -0.56), (2.74, -0.38), (2.74, -0.1)]
    plate(steel, body, -0.16, 0.16, 0.055)
    band(edge, [(y, z + 0.07) for y, z in inner], outer, 0.12, 0.016, shoulder=(0.22, 0.125))
    # the poll: a hammer face behind
    rings = []
    for z, hw, y0, y1 in ((0.1, 0.18, 2.86, 3.46), (0.44, 0.18, 2.88, 3.44), (0.56, 0.28, 2.72, 3.6), (0.86, 0.28, 2.72, 3.6), (0.94, 0.21, 2.8, 3.52)):
        c = 0.08
        rings.append([(hw, y0 + c, z), (hw, y1 - c, z), (hw - c, y1, z), (-hw + c, y1, z), (-hw, y1 - c, z), (-hw, y0 + c, z), (-hw + c, y0, z), (hw - c, y0, z)])
    loft(steel, rings)
    # gel let into the crescent, running toward the edge in fat drips, proud on both faces
    pool = [(4.14, -0.74), (3.96, -0.86)]
    for y, z, w in ((3.72, -1.16, 0.11), (3.24, -1.44, 0.14), (2.74, -1.2, 0.11), (2.32, -1.36, 0.12)):
        base = -0.96 if y > 2.5 else -0.92
        pool += [(y + w * 1.35, base), (y + w * 0.75, base - 0.08), (y + w, z + 0.12), (y + w * 0.45, z), (y - w * 0.45, z), (y - w, z + 0.12), (y - w * 0.75, base - 0.08)]
    pool += [(2.06, -0.9), (1.8, -0.9), (2.2, -0.8), (2.56, -0.68), (2.9, -0.56), (3.4, -0.56), (3.8, -0.66)]
    plate(gel, pool, -0.2, 0.2, 0.035)
    # gel oozing out of the eye and down the haft
    turned(gel, [(2.28, 0.18), (2.36, 0.25), (2.48, 0.28), (2.58, 0.2)], seg=8)
    for a, ln, r in ((0.35, 0.52, 0.12), (2.4, 0.36, 0.1), (4.2, 0.44, 0.12)):
        drop(gel, (math.cos(a) * 0.16, 2.38, math.sin(a) * 0.16), (math.cos(a) * 0.02, -1, math.sin(a) * 0.02), ln, 0.13, r, seg=4)
    # bubbles risen to the top of the pool

    def fizz():
        for y, z, r in ((3.36, -0.82, 0.13), (2.94, -0.74, 0.085)):
            stud(gel, (0.185, y, z), (1, 0, 0), r, 0.07, seg=5)

    mirror_x([gel], fizz)

    # leaf charms hanging from the cord
    for a, ln, w in ((0.2, 0.62, 0.34), (2.3, 0.5, 0.28), (4.3, 0.56, 0.3)):
        o = (math.cos(a), 0, math.sin(a))
        leaf(leaves, (o[0] * 0.19, 1.58, o[2] * 0.19), (o[0] * 0.5, -1, o[2] * 0.5), (o[0], 0.5, o[2]), ln, w, 0.05, bend=-0.12)

    ring(accent, 0.6, 0.215, 0.15, seg=7)
    ring(accent, 3.85, 0.24, 0.13, seg=7)
    # a gold strap round the poll's neck
    loft(accent, [[(hw, 2.82 + k, z), (hw, 3.5 - k, z), (-hw, 3.5 - k, z), (-hw, 2.82 + k, z)] for z, hw, k in ((0.3, 0.19, 0.03), (0.33, 0.215, 0.0), (0.45, 0.215, 0.0), (0.48, 0.19, 0.03))])

    def rivets():
        for y in (2.98, 3.36):
            stud(accent, (0.245, y, 0.0), (1, 0, 0), 0.085, 0.08, seg=5)

    mirror_x([accent], rivets)
    return [steel, edge, haft, grip, gel, leaves, accent]


def rootcutter():
    """A living root that grew round a giant bracket fungus: the fungus's hard pale lip is the edge."""
    cap = P("Blade", "SmoothPlastic", (112, 58, 84))
    rim = P("Growth", "SmoothPlastic", (212, 96, 62))
    edge = P("HonedEdge", "SmoothPlastic", CREAM)
    root = P("Root", "Wood", BARK)
    grip = P("Grip", "Leather", (92, 108, 62), variant="GrainLeather")
    spores = P("Spores", "Neon", TEAL, neon_light={"range": 6, "brightness": 0.5})
    accent = P("Accent", "Metal", AMBER, variant="Gold")

    c = (3.2, 0.12)
    # the outline: four scallops, longest at the horn
    ang, rad, inn, sq = [], [], [], []
    n = 13
    for i in range(n):
        a = -86 + 172 * i / (n - 1)
        wave = (0.0, 1.0, 0.94)[i % 3]
        base = 1.56 + 0.1 * math.cos(math.radians(a * 2.0)) + (0.06 if a > 0 else 0.0)
        end = 0.7 if i in (0, n - 1) else 1.0
        ang.append(a)
        rad.append((base + 0.17 * wave) * end)
        inn.append((base + 0.1 + 0.05 * wave) * end)
        sq.append(0.6 if i in (0, n - 1) else 1)
    fan(cap, c, ang, inn, [(0.03, 0.16), (0.22, 0.29), (0.37, 0.24), (0.5, 0.1)], squeeze=sq)
    fan(rim, c, ang, inn, [(0.42, 0.1), (0.485, 0.225), (0.62, 0.185), (0.735, 0.14)], squeeze=sq)
    fan(edge, c, ang, rad, [(0.66, 0.09), (0.74, 0.128), (1.0, 0.016)], squeeze=sq)

    # haft: a plain core under the grip, three roots twisting above it
    turned(root, [(-1.8, 0.15), (-1.64, 0.15), (-1.54, 0.11), (0.42, 0.11), (0.6, 0.18), (0.8, 0.13), (2.6, 0.13)], seg=6)
    wrap(grip, -1.62, 0.5, 0.178, 7, seg=6)
    for k in range(3):
        pts, rr = [], []
        for i in range(7):
            y = 0.5 + i * 0.37
            a = k * TAU / 3 + i * 0.78
            off = 0.11 + (0.05 if i == 6 else 0)
            pts.append((math.cos(a) * off, y, math.sin(a) * off))
            rr.append(0.125 if i % 2 else 0.11)
        root.tube(pts, rr, sides=4)
    # the trunk behind the shelf, ending in a hooked tip
    root.tube([(0, 2.5, 0.04), (0, 3.0, 0.12), (0, 3.6, 0.1), (0, 4.15, 0.16), (0, 4.5, 0.36), (0, 4.58, 0.62)], [0.2, 0.26, 0.23, 0.19, 0.13, 0.07], sides=6, tip=(0, 4.48, 0.86))

    def claws():
        # roots gripping the shelf's faces
        root.tube([(0.08, 2.3, 0.02), (0.24, 2.6, -0.14), (0.3, 2.82, -0.42), (0.25, 2.84, -0.7)], [0.12, 0.11, 0.09, 0.07], sides=5, tip=(0.16, 2.76, -1.0))
        root.tube([(0.05, 4.1, 0.14), (0.22, 3.92, -0.1), (0.29, 3.76, -0.36), (0.25, 3.74, -0.62)], [0.13, 0.11, 0.09, 0.06], sides=5, tip=(0.16, 3.84, -0.9))

    mirror_x([root], claws)
    # the butt: roots closing round an amber bead
    for k in range(3):
        a = k * TAU / 3 + 0.4
        ca, sa = math.cos(a), math.sin(a)
        root.tube([(ca * 0.05, -1.62, sa * 0.05), (ca * 0.18, -1.88, sa * 0.18), (ca * 0.2, -2.1, sa * 0.2)], [0.11, 0.09, 0.07], sides=4, tip=(ca * 0.06, -2.32, sa * 0.06))
    turned(accent, [(-2.2, 0), (-2.08, 0.13), (-1.92, 0.15), (-1.78, 0.1)], seg=6)
    # a little shelf on the back
    a2 = [-70, -36, 0, 36, 70]
    r2, s2 = [0.62, 0.8, 0.84, 0.8, 0.62], [0.7, 1, 1, 1, 0.7]
    fan(cap, (3.3, 0.14), a2, r2, [(0.1, 0.16), (0.5, 0.22), (0.74, 0.12)], dirz=1, squeeze=s2)
    fan(rim, (3.3, 0.14), a2, r2, [(0.6, 0.06), (0.7, 0.16), (1.0, 0.03)], dirz=1, squeeze=s2)

    # spores glowing along the growth ring, and two glowing mushrooms on the root
    def glow():
        for a, r in ((-58, 0.085), (-18, 0.1), (22, 0.095)):
            i = max(k for k in range(len(ang) - 1) if ang[k] <= a)
            t = (a - ang[i]) / (ang[i + 1] - ang[i])
            R = (inn[i] + (inn[i + 1] - inn[i]) * t) * 0.61
            stud(spores, (0.18, c[0] + math.sin(math.radians(a)) * R, c[1] - math.cos(math.radians(a)) * R), (1, 0, 0), r, 0.075, seg=5)

    mirror_x([spores], glow)
    for at, nm, h, r in (((0.12, 4.28, 0.2), (0.55, 0.8, 0.15), 0.36, 0.18), ((-0.12, 2.2, 0.12), (-0.6, 0.1, 0.75), 0.32, 0.16)):
        mushroom(root, spores, at, nm, h, r)
    ring(accent, 0.58, 0.235, 0.14, seg=6)
    ring(accent, -1.68, 0.215, 0.14, seg=6)

    def beads():
        jewel(accent, (0.2, 3.28, 0.06), (1, 0, 0), 0.13, 0.2, seg=5, sink=0.06)

    mirror_x([accent], beads)
    return [cap, rim, edge, root, grip, spores, accent]


def anchorfall():
    """A wreck's anchor hammered into an axe: one arm beaten out into a crescent, the other left as the
    fluke. Barnacles, chain, and the ghost-light of the crew."""
    rng = rng_for("Anchorfall")
    head = P("Blade", "Metal", VERDIGRIS, variant="HammeredSteel")
    edge = P("HonedEdge", "Metal", (206, 232, 228), variant="HammeredSteel")
    iron = P("Haft", "Metal", IRON, variant="BlackSteel")
    barn = P("Barnacles", "Limestone", BARNACLE)
    ghost = P("Ghost", "Neon", GHOST, neon_light={"range": 7, "brightness": 0.6})
    grip = P("Grip", "Fabric", (196, 168, 122), variant="WovenLinen")
    accent = P("Accent", "Metal", GOLD, variant="Gold")

    inner = [(4.46, -0.26), (4.22, -0.62), (3.9, -0.95), (3.5, -1.2), (3.06, -1.34), (2.62, -1.36), (2.2, -1.28)]
    outer = [(4.66, -0.28), (4.46, -0.76), (4.12, -1.18), (3.68, -1.5), (3.14, -1.68), (2.56, -1.7), (1.9, -1.46)]
    body = [(4.72, 0.0)] + inner + [(2.36, -1.0), (2.46, -0.66), (2.7, -0.8), (3.06, -0.76), (3.38, -0.6), (3.6, -0.38), (3.64, -0.12)]
    body += [(3.64, 0.14), (3.6, 0.42), (3.44, 0.64), (3.26, 0.76), (3.04, 0.58), (2.46, 1.18), (3.2, 1.6), (3.3, 1.22), (3.66, 1.12), (4.04, 0.82), (4.4, 0.4)]
    plate(head, body, -0.17, 0.17, 0.06)
    band(edge, [(y + (0.02 if i else -0.04), z + 0.07) for i, (y, z) in enumerate(inner)], outer, 0.125, 0.016, shoulder=(0.24, 0.13))
    turned(head, [(3.2, 0.2), (3.28, 0.29), (3.56, 0.29), (3.66, 0.22), (3.8, 0.2)], seg=8, spin=TAU / 16)

    # shank, with the stock across it as a guard, and the ring at its foot
    turned(iron, [(-1.94, 0.12), (-1.86, 0.17), (-1.66, 0.17), (-1.58, 0.11), (0.46, 0.11), (0.58, 0.19), (1.2, 0.18), (3.42, 0.17)], seg=8)
    iron.tube([(0, 0.84, -0.76), (0, 0.93, -0.36), (0, 0.95, 0), (0, 0.93, 0.36), (0, 0.84, 0.76)], [0.09, 0.12, 0.17, 0.12, 0.09], sides=6)
    torus(iron, 0.25, 0.08, (0, -2.16, 0), (1, 0, 0), seg=9, sides=4)
    # chain wound up the shank
    for i in range(8):
        a = -0.75 + i * 0.86
        y = 1.38 + i * 0.215
        r = 0.235
        out = Vector((math.cos(a), 0, math.sin(a)))
        along = Vector((-math.sin(a) * r * 0.86, 0.215, math.cos(a) * r * 0.86))
        nrm = out if i % 2 else out.cross(along).normalized()
        link(iron, Vector((0, y, 0)) + out * r, along, nrm, 0.3, 0.2 if i % 2 else 0.15, 0.05, sides=3)
    wrap(grip, -1.62, 0.52, 0.178, 9, seg=6, tilt=0.45)

    # ghost-light: runes down the crescent, an eye in the crown
    for pts, w in (([(4.2, -0.34), (3.96, -0.62), (3.8, -0.76)], 0.12), ([(3.66, -0.8), (3.4, -0.98), (3.18, -1.06)], 0.14), ([(3.04, -1.1), (2.8, -1.13), (2.5, -1.1)], 0.12)):
        ribbon(ghost, pts, [0, w, 0], -0.2, 0.2)

    def eye():
        jewel(ghost, (0.2, 3.94, 0), (1, 0, 0), 0.15, 0.12, seg=8, sink=0.06)
        torus(accent, 0.17, 0.06, (0.22, 3.94, 0), (1, 0, 0), seg=8, sides=3)

    mirror_x([ghost, accent], eye)

    # barnacles in clusters, different on each side
    for at, nm in (((0.15, 2.66, -0.88), (1, 0, 0)), ((0.15, 3.1, 1.1), (1, 0, 0)), ((-0.15, 3.5, 0.95), (-1, 0, 0)), ((0.1, 0.95, 0.34), (0.8, 0.5, 0.1))):
        nv = Vector(nm).normalized()
        u = nv.orthogonal().normalized()
        v = nv.cross(u)
        t0 = rng.uniform(0, TAU)
        barnacle(barn, at, nv, 0.14, rng, 5)
        for k in range(2):
            a = t0 + k * 1.7
            r = rng.uniform(0.07, 0.095)
            o = u * math.cos(a) + v * math.sin(a)
            barnacle(barn, Vector(at) + o * (0.11 + r), nv + o * 0.25, r, rng, 5)

    # gold: stock ends, collars
    for z in (-0.8, 0.8):
        turned(accent, [(-0.13, 0), (-0.07, 0.125), (0.07, 0.125), (0.13, 0)], seg=6, m=Matrix.Translation((0, 0.835, z)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    for y, r in ((0.58, 0.23), (-1.7, 0.21), (3.12, 0.235)):
        ring(accent, y, r, 0.15, seg=7)
    return [head, edge, iron, barn, ghost, grip, accent]


# ============================================================================ sword and shield sets


def edges(w, t, f=0.0, g=None, b=0.5):
    """A double-edged cross-section (half): w to each edge, t half-thick, a groove f wide and g half-thick
    left at its bottom, the bevels starting at b of the width."""
    g = t if g is None else g
    return [(0, -w), (t, -w * b), (t, -f), (g, 0), (t, f), (t, w * b), (0, w)]


def shell(piece, front, back):
    """A closed sheet from two grids of points [row][col]."""
    bm = piece.bm
    f = [[bm.verts.new(Vector(p)) for p in r] for r in front]
    k = [[bm.verts.new(Vector(p)) for p in r] for r in back]
    nr, nc = len(f), len(f[0])
    for i in range(nr - 1):
        for j in range(nc - 1):
            bm.faces.new((f[i][j], f[i][j + 1], f[i + 1][j + 1], f[i + 1][j]))
            bm.faces.new((k[i][j], k[i + 1][j], k[i + 1][j + 1], k[i][j + 1]))
    loop = [(0, j) for j in range(nc)] + [(i, nc - 1) for i in range(1, nr)] + [(nr - 1, j) for j in range(nc - 2, -1, -1)] + [(i, 0) for i in range(nr - 2, 0, -1)]
    for (a, b), (c, d) in zip(loop, loop[1:] + loop[:1]):
        bm.faces.new((f[a][b], k[a][b], k[c][d], f[c][d]))


def rim(piece, path, profile):
    """A moulding round a closed outline [(x, y, z)] (its plane about Y/Z): profile [(out, dx)]."""
    n = len(path)
    area = sum(path[i][1] * path[(i + 1) % n][2] - path[(i + 1) % n][1] * path[i][2] for i in range(n))
    s = 1 if area > 0 else -1
    rings = []
    for i in range(n):
        a, b, c = (Vector(path[k % n][1:]) for k in (i - 1, i, i + 1))
        d1, d2 = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((d1.y, -d1.x)) * s, Vector((d2.y, -d2.x)) * s
        m = (n1 + n2) / max(0.6, 1 + n1.dot(n2))
        rings.append([(path[i][0] + dx, b.x + m.x * o, b.y + m.y * o) for o, dx in profile])
    loft(piece, rings, closed=True)


def relief(piece, outline, at, steps, tip=None):
    """A shape standing off a shield's face: the outline [(y, z)] about `at` (y, z), at [(x, scale)]."""
    rings = [[(x, at[0] + y * s, at[1] + z * s) for y, z in outline] for x, s in steps]
    loft(piece, rings, tip1=(tip, at[0], at[1]) if tip is not None else None)


def straps(piece, x0, zs=((0.5, 0.17), (-0.5, 0.17)), wide=0.56, pad=(0.44, 0.86)):
    """Two leather loops for the forearm on a shield's back, from x0 out to x 0.34, and the pad between."""
    for z, h in zs:
        line = [(x0 - 0.06, -wide), (0.06, -wide * 0.98), (0.27, -wide * 0.62), (0.305, 0), (0.27, wide * 0.62), (0.06, wide * 0.98), (x0 - 0.06, wide)]
        rings = []
        for i, (x, y) in enumerate(line):
            a, b = line[max(i - 1, 0)], line[min(i + 1, len(line) - 1)]
            t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
            nx, ny = t.y * 0.04, -t.x * 0.04
            rings.append([(x + nx, y + ny, z - h), (x + nx, y + ny, z + h), (x - nx, y - ny, z + h), (x - nx, y - ny, z - h)])
        loft(piece, rings)
    py, pz = pad
    plate(piece, [(-py + 0.07, -pz), (py - 0.07, -pz), (py, -pz + 0.08), (py, pz - 0.08), (py - 0.07, pz), (-py + 0.07, pz), (-py, pz - 0.08), (-py, -pz + 0.08)], x0 - 0.06, x0 + 0.05, 0.03)


def meadowguard_sword():
    """The royal guard of Slime Meadow: a broad arming sword whose guard is a gold crown round the blade,
    blue enamel down the fuller, a drop of slime in the pommel."""
    steel = P("Blade", "Metal", (208, 216, 228), variant="HammeredSteel")
    hilt = P("Hilt", "Metal", GOLD, variant="EngravedGold")
    enamel = P("Enamel", "SmoothPlastic", ROYAL, variant="BlueEnamel")
    gel = P("Gel", "Glass", GEL, variant="GelCore", transparency=0.1)
    grip = P("Grip", "Leather", (38, 58, 138), variant="GrainLeather")
    accent = P("Accent", "Metal", GOLD_PALE, variant="Gold")

    blade(
        steel,
        [(0.56, edges(0.24, 0.1, 0.09, 0.06)), (2.2, edges(0.235, 0.095, 0.08, 0.055)), (2.5, edges(0.25, 0.09, 0.02, 0.08)), (2.78, edges(0.225, 0.08, 0.01, 0.075)), (3.1, edges(0.15, 0.06, 0.01, 0.055))],
        tip=(0, 3.44, 0),
    )
    # enamel laid in the groove, edged with gold
    blade(enamel, [(0.9, [(0.06, -0.07), (0.084, -0.045), (0.084, 0.045), (0.06, 0.07)]), (2.0, [(0.06, -0.062), (0.082, -0.04), (0.082, 0.04), (0.06, 0.062)])], tip=(0, 2.3, 0))

    def lines():
        for s in (-1, 1):
            ribbon(hilt, [(0.9, 0.105 * s), (2.02, 0.095 * s), (2.34, 0.0)], [0.04, 0.04, 0], 0.07, 0.112)

    mirror_x([hilt], lines)
    # the crown: points toward the blade, a band of enamel, a slime gem each side
    plate(hilt, [(0.52, -0.34), (0.52, 0.34), (0.72, 0.38), (1.0, 0.46), (0.82, 0.2), (1.14, 0.0), (0.82, -0.2), (1.0, -0.46), (0.72, -0.38)], -0.16, 0.16, 0.04)

    def face():
        plate(enamel, [(0.585, -0.26), (0.585, 0.26), (0.73, 0.28), (0.73, -0.28)], 0.11, 0.185, 0.025)
        jewel(gel, (0.18, 0.658, 0), (1, 0, 0), 0.1, 0.1, seg=6)
        for z in (-0.18, 0.18):
            stud(accent, (0.18, 0.658, z), (1, 0, 0), 0.04, 0.04, seg=5)
        stud(accent, (0.14, 1.0, 0), (1, 0.2, 0), 0.065, 0.07, seg=5)

    mirror_x([enamel, gel, accent], face)
    for z in (-0.47, 0.47):
        accent.ball(0.08, at=(0, 1.03, z), subdiv=1)

    # quillons dipping toward the hand, ending in drops of slime
    def quillon():
        hilt.tube([(0, 0.6, 0.26), (0, 0.57, 0.52), (0, 0.5, 0.72)], [0.12, 0.1, 0.085], sides=6)
        m = Matrix.Translation((0, 0.475, 0.79)) @ Matrix.Rotation(math.radians(108), 4, "X")
        turned(accent, [(-0.1, 0.08), (-0.06, 0.115), (0.0, 0.115), (0.04, 0.08)], seg=6, m=m)
        turned(gel, [(0.0, 0.08), (0.08, 0.11), (0.16, 0.085), (0.24, 0)], seg=6, m=m)

    mirror_z([hilt, gel, accent], quillon)
    wrap(grip, -0.5, 0.54, 0.165, 5)
    # pommel: a gold cup holding the slime
    turned(hilt, [(-0.78, 0.15), (-0.72, 0.21), (-0.6, 0.19), (-0.5, 0.15)], seg=8)
    turned(gel, [(-0.98, 0), (-0.92, 0.1), (-0.82, 0.16), (-0.72, 0.15)], seg=8)
    ring(accent, -0.53, 0.2, 0.09, seg=8)
    return [steel, hilt, enamel, gel, grip, accent]


def meadowguard_shield():
    """A quartered heater in blue enamel and gold; its crest is a slime in a crown."""
    enamel = P("Enamel", "SmoothPlastic", ROYAL, variant="BlueEnamel")
    field = P("Field", "SmoothPlastic", ROYAL_LIGHT)
    gold = P("Trim", "Metal", GOLD, variant="EngravedGold")
    gel = P("Gel", "Glass", GEL, variant="GelCore", transparency=0.06)
    face = P("Face", "SmoothPlastic", (24, 34, 30))
    leather = P("Straps", "Leather", (110, 72, 46), variant="GrainLeather")
    accent = P("Accent", "Metal", GOLD_PALE, variant="Gold")

    def X(y, z):
        return -0.3 + 0.17 * (y / 1.2) ** 2 + 0.03 * (z / 1.5) ** 2

    rows = [(1.5, 1.14), (0.95, 1.16), (0.4, 1.13), (-0.15, 1.02), (-0.65, 0.8), (-1.08, 0.5), (-1.4, 0.22), (-1.6, 0.03)]
    us = [-1, -0.62, -0.28, 0, 0.28, 0.62, 1]
    bump = [0.12, 0.0, 0.0, 0.1, 0.0, 0.0, 0.12]

    def grid(d):
        out = []
        for i, (z, w) in enumerate(rows):
            out.append([(X(u * w, z) + d, u * w, z + (bump[j] if i == 0 else 0)) for j, u in enumerate(us)])
        return out

    front, back = grid(0), grid(0.13)
    shell(enamel, front, back)
    path = front[0] + [r[-1] for r in front[1:-1]] + [(X(0, -1.62), 0.0, -1.64)] + [r[0] for r in reversed(front[1:-1])]
    rim(gold, path, [(-0.1, -0.03), (-0.07, -0.085), (0.05, -0.085), (0.1, -0.03), (0.1, 0.11), (0.05, 0.16), (-0.1, 0.16)])

    # two quarters in the lighter blue, and the gold cross between them
    def quarter(sy, zs):
        f, b = [], []
        for z, w in zs:
            ys = [sy * 0.06, sy * w * 0.5, sy * w]
            f.append([(X(y, z) - 0.035, y, z) for y in ys])
            b.append([(X(y, z) + 0.06, y, z) for y in ys])
        shell(field, f, b)

    quarter(-1, [(1.46, 1.06), (0.95, 1.08), (0.4, 1.06), (0.06, 1.0)])
    quarter(1, [(-0.06, 0.98), (-0.15, 0.95), (-0.65, 0.73), (-1.08, 0.44), (-1.4, 0.15)])

    def strip(pts, w, along_z):
        f, b = [], []
        for y, z in pts:
            o = ((-w, 0), (w, 0)) if along_z else ((0, -w), (0, w))
            f.append([(X(y, z) - 0.06, y + a, z + c) for a, c in o])
            b.append([(X(y, z) + 0.06, y + a, z + c) for a, c in o])
        shell(gold, f, b)

    strip([(0, 1.54), (0, 0.9), (0, 0.4), (0, -0.1), (0, -0.65), (0, -1.5)], 0.075, True)
    strip([(-1.04, 0), (-0.6, 0), (0, 0.0), (0.6, 0), (1.04, 0)], 0.075, False)

    # the crest: a gold-rimmed roundel, the slime, its crown
    disc = [(math.cos(k / 16 * TAU), math.sin(k / 16 * TAU)) for k in range(16)]
    relief(gold, disc, (0, 0.06), [(-0.2, 0.82), (-0.37, 0.82), (-0.41, 0.78), (-0.41, 0.68)])
    relief(enamel, disc, (0, 0.06), [(-0.25, 0.72), (-0.425, 0.72)])
    slime = [(-0.54, -0.3), (-0.44, -0.38), (0.0, -0.4), (0.44, -0.38), (0.54, -0.3), (0.56, -0.12), (0.46, 0.14), (0.26, 0.32), (0.0, 0.38), (-0.26, 0.32), (-0.46, 0.14), (-0.56, -0.12)]
    relief(gel, slime, (0, -0.1), [(-0.3, 1.0), (-0.47, 1.0), (-0.57, 0.92), (-0.63, 0.74), (-0.655, 0.4)], tip=-0.66)
    for s in (-1, 1):
        stand(face, [(0.085, -0.08), (0.075, 0.02), (0, 0.035)], (-0.645, s * 0.19, -0.1), (-1, s * 0.12, 0), 8, sq=(1.3, 1.0), spin=math.pi / 2)
    # (the smile)
    face.tube([(-0.645, -0.12, -0.2), (-0.655, -0.06, -0.25), (-0.658, 0.06, -0.25), (-0.645, 0.12, -0.2)], [0.02, 0.03, 0.03, 0.02], sides=4)
    tilt = Matrix.Translation((0, 0.05, 0.16)) @ Matrix.Rotation(math.radians(-8), 4, "X")

    def crown():
        relief(accent, [(-0.3, 0.0), (0.0, -0.04), (0.3, 0.0), (0.4, 0.4), (0.19, 0.22), (0.0, 0.5), (-0.19, 0.22), (-0.4, 0.4)], (0, 0), [(-0.36, 1.0), (-0.56, 1.0), (-0.6, 0.9)])
        for y, z in ((-0.41, 0.43), (0, 0.53), (0.41, 0.43)):
            accent.ball(0.07, at=(-0.48, y, z), subdiv=1)
        for y in (-0.15, 0.15):
            jewel(gel, (-0.58, y, 0.1), (-1, 0, 0), 0.06, 0.05, seg=6)

    put(tilt, [accent, gel], crown)
    # studs round the rim
    for i, (x, y, z) in enumerate(path):
        if i in (0, 3, 6, 8, 10, 12, 14, 16, 18):
            k = 0.985
            stud(accent, (x - 0.08, y * k, z * k), (-1, 0, 0), 0.07, 0.06, seg=5)
    straps(leather, X(0, 0) + 0.13)
    return [enamel, field, gold, gel, face, leather, accent]


def sporewall_sword():
    """Half sword, half toadstool: the cap is the guard, the stalk the grip, and roots hold the blade."""
    steel = P("Blade", "Metal", (214, 204, 226), variant="HammeredSteel")
    cap = P("Cap", "SmoothPlastic", CAP_RED)
    cream = P("Spots", "SmoothPlastic", CREAM)
    root = P("Root", "Wood", BARK)
    grip = P("Grip", "Leather", (214, 190, 152), variant="GrainLeather")
    spores = P("Spores", "Neon", TEAL)
    accent = P("Accent", "Metal", AMBER, variant="Gold")

    # a leaf-shaped blade
    blade(
        steel,
        [(0.6, edges(0.2, 0.1, 0.07, 0.06)), (1.1, edges(0.21, 0.1, 0.07, 0.055)), (1.5, edges(0.235, 0.1, 0.07, 0.055)), (2.1, edges(0.31, 0.1, 0.07, 0.055)), (2.5, edges(0.325, 0.095, 0.06, 0.055)), (2.85, edges(0.27, 0.085, 0.02, 0.07)), (3.15, edges(0.16, 0.065, 0.01, 0.06))],
        tip=(0, 3.46, 0),
    )
    # the cap: wider across the edge than the flat
    sq = (0.62, 1.0)
    turned(cap, [(0.5, 0.56), (0.48, 0.64), (0.58, 0.7), (0.74, 0.64), (0.9, 0.48), (1.02, 0.27), (1.06, 0.14)], seg=14, sq=sq)
    turned(cream, [(0.42, 0.3), (0.44, 0.5), (0.49, 0.645), (0.56, 0.62)], seg=14, sq=sq)
    # gills
    for k in range(12):
        a = (k + 0.5) / 12 * TAU
        ca, sa = math.cos(a) * sq[0], math.sin(a)
        d = Vector((-sa, 0, ca)).normalized() * 0.03
        loft(cream, [[(ca * r + d.x, y, sa * r + d.z), (ca * r, y - 0.05, sa * r), (ca * r - d.x, y, sa * r - d.z)] for r, y in ((0.26, 0.435), (0.5, 0.45), (0.62, 0.5))])

    def spots():
        for y, z, r in ((0.78, 0.06, 0.12), (0.66, -0.36, 0.09), (0.68, 0.42, 0.08), (0.93, -0.18, 0.07)):
            # find the cap's surface at this height
            prof = [(0.58, 0.7), (0.74, 0.64), (0.9, 0.48), (1.02, 0.27)]
            rr = 0.6
            for (y0, r0), (y1, r1) in zip(prof, prof[1:]):
                if y0 <= y <= y1:
                    rr = r0 + (r1 - r0) * (y - y0) / (y1 - y0)
                    slope = -(r1 - r0) / (y1 - y0)
            sa = z / rr
            x = math.sqrt(max(0.0, 1 - sa * sa)) * rr * sq[0]
            nm = Vector((x / (sq[0] ** 2), slope * rr, z))
            stand(cream, [(r, -0.05), (r * 0.8, 0.04), (0, 0.065)], (x, y, z), nm, 7)

    mirror_x([cream], spots)
    for z, r in ((0.67, 0.09), (-0.67, 0.1)):
        stand(cream, [(r, -0.05), (r * 0.8, 0.04), (0, 0.065)], (0, 0.64, z * 0.985), (0, 0.35, z), 7)

    # roots climbing from the cap over the blade's shoulders
    for s in (-1, 1):
        root.tube([(0.02 * s, 0.94, 0.3 * s), (0.1 * s, 1.16, 0.25 * s), (0.13 * s, 1.38, 0.1 * s), (0.12 * s, 1.58, -0.08 * s), (0.1 * s, 1.8, -0.2 * s)], [0.11, 0.095, 0.08, 0.065, 0.05], sides=5, tip=(0.02 * s, 2.0, -0.3 * s))
        root.tube([(-0.06 * s, 0.94, 0.26 * s), (-0.12 * s, 1.1, 0.2 * s), (-0.14 * s, 1.26, 0.06 * s)], [0.1, 0.08, 0.06], sides=5, tip=(-0.11 * s, 1.44, -0.06 * s))
    # spores caught in the groove
    def glow():
        for y, r in ((1.72, 0.06), (1.98, 0.075), (2.26, 0.06), (2.5, 0.05), (2.7, 0.04)):
            stud(spores, (0.06, y, 0), (1, 0, 0), r, 0.07, seg=6)

    mirror_x([spores], glow)
    wrap(grip, -0.52, 0.46, 0.165, 5)
    # pommel: a root bulb with an amber ring, and a glowing sprout
    turned(root, [(-0.98, 0.07), (-0.9, 0.17), (-0.76, 0.23), (-0.62, 0.2), (-0.5, 0.15)], seg=7)
    for k in range(3):
        a = k * TAU / 3 + 0.5
        root.tube([(math.cos(a) * 0.12, -0.86, math.sin(a) * 0.12), (math.cos(a) * 0.2, -1.0, math.sin(a) * 0.2)], [0.07, 0.055], sides=4, tip=(math.cos(a) * 0.14, -1.18, math.sin(a) * 0.14))
    ring(accent, -0.54, 0.205, 0.11, seg=8)
    ring(accent, 0.4, 0.2, 0.1, seg=8)

    def amber():
        jewel(accent, (0.13, 1.02, -0.02), (1, 0.5, 0), 0.085, 0.09, seg=6)

    mirror_x([accent], amber)
    return [steel, cap, cream, root, grip, spores, accent]


def sporewall_shield():
    """A giant toadstool cap carried as a shield, its rim bound with roots, gills on the inside."""
    cap = P("Cap", "SmoothPlastic", CAP_RED)
    cream = P("Spots", "SmoothPlastic", CREAM)
    root = P("Root", "Wood", BARK)
    spores = P("Spores", "Neon", TEAL, neon_light={"range": 6, "brightness": 0.5})
    leather = P("Straps", "Leather", (104, 74, 52), variant="GrainLeather")
    accent = P("Accent", "Metal", AMBER, variant="Gold")
    ry, rz, n = 1.24, 1.42, 20

    def ringpts(f, x, k=n, phase=0.0):
        return [(x, math.cos(a) * ry * f, math.sin(a) * rz * f) for a in [(i + phase) / k * TAU for i in range(k)]]

    prof = [(0.93, 0.02), (1.0, -0.03), (0.98, -0.1), (0.86, -0.23), (0.66, -0.35), (0.38, -0.44)]
    loft(cap, [ringpts(f, x) for f, x in prof], tip1=(-0.48, 0, 0))
    # the underside: cream, with gills running out from the stalk's scar
    loft(cream, [ringpts(f, x, 20, 0.5) for f, x in ((0.94, -0.03), (0.94, 0.03), (0.88, 0.06))])
    for i in range(20):
        a = (i + 0.5) / 20 * TAU
        ca, sa = math.cos(a), math.sin(a)
        t = Vector((0, -sa, ca)) * 0.04
        loft(cream, [[(0.04, ca * ry * f + t.y, sa * rz * f + t.z), (x, ca * ry * f, sa * rz * f), (0.04, ca * ry * f - t.y, sa * rz * f - t.z)] for f, x in ((0.3, 0.115), (0.86, 0.1))])

    # spots: where the dome is, and which way it faces
    def surface(y, z):
        f = math.hypot(y / ry, z / rz)
        for (f0, x0), (f1, x1) in zip(prof[1:], prof[2:] + [(0.0, -0.48)]):
            if f1 <= f <= f0:
                x = x0 + (x1 - x0) * (f - f0) / (f1 - f0)
                g = (x1 - x0) / (f1 - f0)
                return x, Vector((-1, g * y / (ry * ry * max(f, 0.05)), g * z / (rz * rz * max(f, 0.05)))).normalized()
        return 0, Vector((-1, 0, 0))

    for y, z, r in ((0.05, 0.08, 0.34), (-0.6, 0.52, 0.24), (0.5, 0.74, 0.2), (0.66, -0.2, 0.22), (-0.5, -0.42, 0.2), (0.24, -0.78, 0.24), (-0.14, 1.02, 0.17), (-0.84, -0.04, 0.13), (-0.26, -1.08, 0.13), (0.92, 0.28, 0.12), (0.32, 0.44, 0.1), (-0.32, 0.0, 0.09)):
        x, nm = surface(y, z)
        # stretch a touch across, as spots do on a dome
        stand(cream, [(r, -0.12), (r * 0.88, 0.035), (0, 0.08 if r > 0.2 else 0.06)], (x, y, z), nm, 9 if r > 0.22 else 7)

    # two roots twisted round the rim
    m = 22
    for k in range(2):
        rings = []
        for i in range(m):
            a = i / m * TAU
            tw = i / m * TAU * 7 + k * math.pi
            o = 0.065 * math.cos(tw)
            dx = 0.075 * math.sin(tw)
            rr = 0.085 + 0.012 * math.sin(i * 2.4 + k)
            ca, sa = math.cos(a), math.sin(a)
            rings.append([(-0.0 + dx + math.sin(b) * rr, ca * (ry + 0.03 + o + math.cos(b) * rr), sa * (rz + 0.03 + o + math.cos(b) * rr)) for b in [(j + 0.5) / 4 * TAU for j in range(4)]])
        loft(root, rings, closed=True)
    # root ends that let go of the rim
    for a, d in ((-1.2, 1), (-1.95, -1), (0.5, 1), (2.5, -1)):
        ca, sa = math.cos(a), math.sin(a)
        ta = Vector((0, -sa, ca)) * d
        p = Vector((-0.03, ca * ry, sa * rz))
        o = Vector((0, ca, sa))
        root.tube([p, p + o * 0.12 + ta * 0.16, p + o * 0.13 + ta * 0.34], [0.09, 0.075, 0.05], sides=4, tip=tuple(p + o * 0.05 + ta * 0.46))
    # glowing mushrooms sprouting low on the rim
    for a, h, r, lean in ((-0.62, 0.3, 0.15, 0.2), (-0.85, 0.36, 0.18, -0.1), (-1.08, 0.24, 0.13, -0.3)):
        ca, sa = math.cos(a), math.sin(a)
        mushroom(root, spores, (-0.08, ca * ry, sa * rz), (-0.7, ca + lean * -sa, sa + lean * ca), h, r)
    # amber set in the rim
    for a in (0.15, 1.57, 2.95, 4.4):
        ca, sa = math.cos(a), math.sin(a)
        jewel(accent, (-0.1, ca * (ry + 0.03), sa * (rz + 0.03)), (-1, ca * 0.25, sa * 0.25), 0.13, 0.12, seg=6, sink=0.1)
    straps(leather, 0.09, pad=(0.4, 0.78))
    return [cap, cream, root, spores, leather, accent]


def reefwarden_sword():
    """A blade that ripples like the sea, grown into a guard of coral and a scallop shell, a glowing pearl
    for a pommel."""
    steel = P("Blade", "Metal", (172, 218, 222), variant="HammeredSteel")
    shell_ = P("Shell", "SmoothPlastic", SHELL_PALE)
    coral = P("Coral", "SmoothPlastic", CORAL)
    pearl = P("Pearl", "Neon", (150, 250, 232))
    grip = P("Grip", "Leather", (36, 104, 116), variant="GrainLeather")
    accent = P("Accent", "Metal", GOLD, variant="Gold")

    path = [(0.56, 0.0), (0.95, 0.0), (1.2, 0.045), (1.5, -0.05), (1.8, 0.05), (2.1, -0.05), (2.4, 0.045), (2.7, -0.035), (3.0, 0.01)]
    ws = [0.22, 0.24, 0.275, 0.275, 0.27, 0.26, 0.245, 0.215, 0.16]
    curved(steel, path, [edges(w, 0.1 - 0.004 * i, 0.06, 0.065 if i < 7 else 0.075) for i, w in enumerate(ws)], tip=(0, 3.44, 0))
    # the light running up it
    curved(pearl, path[1:7], [[(0.065, -0.045), (0.085, 0.0), (0.065, 0.045)]] * 6, tip=(0, 2.66, -0.02))

    # scallop: ribs fanning toward the blade, thick enough to show on both faces
    for a in (-64, -32, 0, 32, 64):
        r = math.radians(a)
        L = 0.62 - 0.0016 * abs(a)
        pts = [(0, 0.42 + math.cos(r) * t * L, math.sin(r) * t * L) for t in (0.05, 0.45, 0.82, 1.0)]
        rr = [0.1, 0.16, 0.2, 0.14]
        shell_.tube(pts, rr, sides=6)
    turned(shell_, [(0.34, 0.14), (0.4, 0.2), (0.5, 0.2), (0.56, 0.12)], seg=8)

    # coral quillons
    def branch():
        coral.tube([(0, 0.46, 0.14), (0, 0.5, 0.42), (0, 0.62, 0.64), (0, 0.84, 0.78)], [0.12, 0.11, 0.1, 0.085], sides=6)
        coral.ball(0.11, at=(0, 0.9, 0.8), subdiv=1)
        coral.tube([(0, 0.52, 0.46), (0, 0.4, 0.64), (0, 0.4, 0.8)], [0.09, 0.08, 0.075], sides=5)
        coral.ball(0.095, at=(0, 0.4, 0.84), subdiv=1)
        coral.tube([(0.02, 0.6, 0.6), (0.08, 0.76, 0.5)], [0.075, 0.065], sides=5)
        coral.ball(0.08, at=(0.09, 0.79, 0.49), subdiv=1)

    mirror_z([coral], branch)
    wrap(grip, -0.52, 0.4, 0.165, 5)
    # gold: collars and the claws holding the pearl
    ring(accent, -0.54, 0.205, 0.11, seg=8)
    pearl.ball(0.2, at=(0, -0.86, 0), subdiv=2)
    for k in range(4):
        a = k * TAU / 4 + TAU / 8
        ca, sa = math.cos(a), math.sin(a)
        accent.tube([(ca * 0.14, -0.56, sa * 0.14), (ca * 0.23, -0.74, sa * 0.23), (ca * 0.215, -0.94, sa * 0.215)], [0.065, 0.055, 0.045], sides=4, tip=(ca * 0.1, -1.08, sa * 0.1))

    def pin():
        jewel(accent, (0.17, 0.46, 0), (1, 0, 0), 0.09, 0.1, seg=6)

    mirror_x([accent], pin)
    return [steel, shell_, coral, pearl, grip, accent]


def reefwarden_shield():
    """A giant scallop, hinge down, its edges overgrown with coral, a glowing pearl for a boss."""
    shell_ = P("Shell", "SmoothPlastic", SHELL)
    ribs = P("Ribs", "SmoothPlastic", SHELL_PALE)
    coral = P("Coral", "SmoothPlastic", CORAL)
    pearl = P("Pearl", "Neon", (176, 255, 240), neon_light={"range": 8, "brightness": 0.8})
    leather = P("Straps", "Leather", (44, 92, 104), variant="GrainLeather")
    accent = P("Accent", "Metal", GOLD, variant="Gold")

    H = (0.0, -1.46)
    cy, cz, ry, rz = 0.0, 0.1, 1.08, 1.42
    nr = 9  # ribs
    cols = nr * 2 + 1

    def reach(phi):
        # from the hinge to the shell's rounded outline, phi from straight up
        dy, dz = math.sin(phi), math.cos(phi)
        oy, oz = H[0] - cy, H[1] - cz
        A = (dy / ry) ** 2 + (dz / rz) ** 2
        B = 2 * (oy * dy / ry**2 + oz * dz / rz**2)
        C = (oy / ry) ** 2 + (oz / rz) ** 2 - 1
        return (-B + math.sqrt(max(0.0, B * B - 4 * A * C))) / (2 * A)

    def bulge(r, u):
        return -0.05 - 0.27 * math.sin(math.pi * min(1.0, 0.14 + 0.76 * r)) * (1 - 0.35 * u * u)

    spread = math.radians(64)
    rows = [0.02, 0.4, 0.76, 1.0]

    def grid(d):
        g = []
        for r in rows:
            row = []
            for j in range(cols):
                u = j / (cols - 1) * 2 - 1
                phi = u * spread
                R = reach(phi) * r * (0.955 if r == 1.0 and j % 2 == 0 else 1.0)
                row.append((bulge(r, u) + d, H[0] + math.sin(phi) * R, H[1] + math.cos(phi) * R))
            g.append(row)
        return g

    shell(shell_, grid(0), grid(0.13))
    # the ribs: cream, round-backed, swelling toward the rim, each ending in a scallop
    for k in range(nr):
        u = (2 * k + 1) / (cols - 1) * 2 - 1
        phi = u * spread
        half = spread / nr * 0.88
        rings = []
        for r, w, h in ((0.1, 0.8, 0.03), (0.42, 1.0, 0.065), (0.76, 1.02, 0.1), (0.93, 0.9, 0.1), (1.0, 0.6, 0.07), (1.02, 0.3, 0.02)):
            R = reach(phi) * r
            c = Vector((bulge(min(r, 1.0), u), H[0] + math.sin(phi) * R, H[1] + math.cos(phi) * R))
            sd = Vector((0, math.cos(phi), -math.sin(phi))) * R * half * w
            lift = Vector((-1, 0, 0))
            rings.append([tuple(c - sd - lift * 0.05), tuple(c - sd * 0.5 + lift * h), tuple(c + sd * 0.5 + lift * h), tuple(c + sd - lift * 0.05)])
        loft(ribs, rings)
    # the hinge and its ears
    plate(shell_, [(-0.16, -0.98), (-0.3, -1.2), (-0.7, -1.28), (-0.6, -1.56), (-0.2, -1.68), (0.2, -1.68), (0.6, -1.56), (0.7, -1.28), (0.3, -1.2), (0.16, -0.98)], -0.27, 0.02, 0.06)
    for y, w in ((-0.4, 0.05), (-0.14, 0.06), (0.14, 0.06), (0.4, 0.05)):
        ribs.tube([(-0.26, y * 0.8, -1.3), (-0.25, y * 1.2, -1.58)], [w, w * 1.2], sides=5)

    # coral growing up both edges
    def edge_pt(a, out=0.0):
        return Vector((-0.06, cy + math.sin(a) * (ry + out), cz - math.cos(a) * (rz + out)))

    def side():
        pts = [edge_pt(a, o) for a, o in ((0.5, 0.0), (0.8, 0.03), (1.1, 0.0), (1.4, 0.04), (1.7, 0.01), (1.95, 0.04))]
        coral.tube(pts, [0.13, 0.14, 0.11, 0.125, 0.1, 0.085], sides=6)
        coral.ball(0.12, at=tuple(edge_pt(2.0, 0.05)), subdiv=1)
        for a, ln, lean, r in ((0.64, 0.2, -0.5, 0.11), (0.98, 0.23, 0.5, 0.11), (1.3, 0.18, -0.3, 0.1), (1.62, 0.23, 0.6, 0.1)):
            p = edge_pt(a)
            o = Vector((-0.3, math.sin(a), -math.cos(a)))
            t = Vector((0, math.cos(a), math.sin(a)))
            q = p + (o + t * lean) * ln
            coral.tube([p, q], [r, r * 0.8], sides=5)
            coral.ball(r * 1.12, at=tuple(q), subdiv=1)

    mirror_y = Matrix.Diagonal((1, -1, 1, 1))
    side()
    put(mirror_y, [coral], side)
    # a starfish that came along for the ride
    star = []
    for k in range(10):
        a = k / 10 * TAU + 0.3
        r = 0.3 if k % 2 == 0 else 0.13
        star.append((math.cos(a) * r, math.sin(a) * r))
    relief(coral, star, (0.5, -0.46), [(-0.28, 1.0), (-0.45, 0.92)], tip=-0.52)

    # the boss: a pearl in gold
    bx = bulge(0.52, 0) - 0.06
    pz = 0.14
    stand(accent, [(0.44, -0.1), (0.44, 0.05), (0.38, 0.1), (0.3, 0.06)], (bx - 0.02, 0, pz), (-1, 0, 0), 12)
    pearl.ball(0.27, at=(bx - 0.07, 0, pz), subdiv=2)
    for k in range(6):
        a = k / 6 * TAU + TAU / 12
        d = Vector((0, math.cos(a), math.sin(a)))
        q = Vector((bx, 0, pz))
        accent.tube([q + d * 0.36 + Vector((-0.02, 0, 0)), q + d * 0.34 + Vector((-0.15, 0, 0)), q + d * 0.21 + Vector((-0.25, 0, 0))], [0.07, 0.06, 0.04], sides=4)
    straps(leather, -0.2, zs=((0.42, 0.16), (-0.42, 0.16)), wide=0.5, pad=(0.36, 0.44))
    return [shell_, ribs, coral, pearl, leather, accent]


# ======================================================================================= twin blades


def gel_twins():
    """Short curved swords of set slime, held in a spine of gelsteel; a pale lime edge, bubbles inside."""
    gel = P("Blade", "Glass", GEL, variant="GelCore", transparency=0.14)
    edge = P("HonedEdge", "SmoothPlastic", GEL_PALE)
    steel = P("Gelsteel", "Metal", (70, 80, 92), variant="BlackSteel")
    bubbles = P("Bubbles", "SmoothPlastic", (236, 255, 222))
    grip = P("Grip", "Leather", (44, 92, 60), variant="GrainLeather")
    accent = P("Accent", "Metal", GOLD, variant="Gold")

    path = [(0.5, 0.0), (0.85, -0.04), (1.3, -0.1), (1.75, -0.11), (2.15, -0.03), (2.5, 0.12)]
    lo = [0.2, 0.22, 0.29, 0.33, 0.31, 0.2]
    hi = [0.15, 0.16, 0.17, 0.17, 0.16, 0.12]
    curved(gel, path, [[(0.05, -l + 0.02), (0.13, -l * 0.55), (0.15, 0.0), (0.12, h + 0.02)] for l, h in zip(lo, hi)], tip=(0, 2.94, 0.46))
    e = [[(0.0, -l - 0.14), (0.075, -l + 0.0), (0.05, -l + 0.1)] for l in lo]
    e[0] = [(0.0, -0.2), (0.06, -0.18), (0.05, -0.1)]
    curved(edge, path, e, tip=(0, 2.78, 0.2))
    # the gelsteel spine, stepped like teeth, gripping the gel with two claws
    sp = [[(0.11, h - 0.07), (0.145, h + 0.02), (0.1, h + 0.1 + (0.05 if i % 2 else 0.0))] for i, h in enumerate(hi)]
    curved(steel, path, sp, tip=(0, 2.68, 0.33))

    def claw():
        for y, z, ln in ((0.98, 0.12, 0.34), (1.62, 0.06, 0.3)):
            loft(steel, [[(0.1, y - w, z - d), (x, y - w * 0.8, z - d), (x, y + w * 0.8, z - d), (0.1, y + w, z - d)] for d, w, x in ((-0.06, 0.11, 0.18), (ln * 0.5, 0.085, 0.185))], tip1=(0.12, y - 0.02, z - ln))

    mirror_x([steel], claw)

    def fizz():
        for y, z, r in ((1.2, -0.22, 0.06), (1.36, -0.06, 0.04), (1.9, -0.2, 0.055), (2.1, -0.04, 0.04), (2.36, 0.03, 0.045), (1.45, -0.3, 0.035)):
            stud(bubbles, (0.12, y, z), (1, 0, 0), r, 0.055, seg=5)

    mirror_x([bubbles], fizz)

    # guard: gelsteel sweeping forward under the blade and back over the hand
    steel.tube([(0, 0.6, -0.56), (0, 0.48, -0.36), (0, 0.46, 0), (0, 0.42, 0.34), (0, 0.28, 0.54)], [0.07, 0.105, 0.15, 0.11, 0.07], sides=6)
    for y, z in ((0.63, -0.6), (0.24, 0.59)):
        accent.ball(0.105, at=(0, y, z), subdiv=1)

    def eye():
        jewel(accent, (0.13, 0.47, 0), (1, 0, 0), 0.1, 0.08, seg=6)

    mirror_x([accent], eye)
    wrap(grip, -0.52, 0.4, 0.16, 5)
    # pommel: a bead of set slime
    turned(steel, [(-0.82, 0.1), (-0.74, 0.19), (-0.58, 0.2), (-0.5, 0.15)], seg=8)
    turned(edge, [(-1.0, 0), (-0.92, 0.1), (-0.84, 0.13), (-0.76, 0.1)], seg=7)
    ring(accent, -0.66, 0.225, 0.1, seg=8)
    return [gel, edge, steel, bubbles, grip, accent]


def gloom_twins():
    """Crescents of gloomsteel, each carried by a moth: wings for a guard, its furry body over the hand."""
    dark = P("Blade", "Metal", GLOOM, variant="BlackSteel")
    edge = P("HonedEdge", "Metal", LILAC, variant="HammeredSteel")
    wing = P("Wings", "SmoothPlastic", (116, 80, 170))
    fluff = P("Fluff", "Fabric", (228, 212, 240), variant="ErmineFur")
    glow = P("Glow", "Neon", VIOLET, neon_light={"range": 6, "brightness": 0.5})
    grip = P("Grip", "Leather", (58, 34, 78), variant="GrainLeather")
    accent = P("Accent", "Metal", (196, 172, 226), variant="HammeredSteel")

    # a crescent: the outside of the curve is the edge, both horns swept to the spine side
    inner = [(0.66, -0.28), (0.94, -0.46), (1.3, -0.58), (1.7, -0.6), (2.1, -0.5), (2.42, -0.28), (2.62, 0.02), (2.84, 0.13)]
    outer = [(0.44, -0.34), (0.82, -0.64), (1.26, -0.78), (1.72, -0.8), (2.2, -0.68), (2.58, -0.4), (2.8, -0.04), (2.88, 0.22)]
    body = inner[:-1] + [(2.7, 0.14), (2.54, 0.28), (2.46, 0.22), (2.16, -0.02), (1.86, -0.14), (1.62, -0.02), (1.46, -0.16), (1.18, -0.06), (0.92, 0.12), (0.62, 0.2), (0.5, 0.18), (0.5, -0.18)]
    plate(dark, body, -0.115, 0.115, 0.045)
    loft(dark, [[(0.105, 2.64, 0.05), (0.105, 2.46, 0.2), (-0.105, 2.46, 0.2), (-0.105, 2.64, 0.05)], [(0.095, 2.85, 0.26), (0.085, 2.66, 0.42), (-0.085, 2.66, 0.42), (-0.095, 2.85, 0.26)]], tip1=(0, 3.0, 0.74))
    band(edge, [(y - 0.01, z + 0.07) for y, z in inner], outer, 0.085, 0.014, shoulder=(0.25, 0.095))
    # moon phases let into the blade

    def moons():
        for y, z, r in ((1.06, -0.24, 0.07), (1.5, -0.36, 0.1), (1.98, -0.33, 0.085), (2.36, -0.08, 0.06)):
            stand(glow, [(r, -0.05), (r * 0.8, 0.03)], (0.115, y, z), (1, 0, 0), 6)

    mirror_x([glow], moons)

    # the moth: wings to either side of the hand, their trailing edges ragged
    def wings():
        plate(wing, [(0.36, 0.06), (0.62, 0.12), (0.84, 0.38), (0.98, 0.76), (1.0, 1.1), (0.84, 1.0), (0.72, 1.02), (0.64, 0.88), (0.5, 0.9), (0.44, 0.7), (0.36, 0.62), (0.3, 0.3)], -0.075, 0.075, 0.035)
        plate(wing, [(0.32, 0.1), (0.38, 0.42), (0.34, 0.66), (0.2, 0.84), (0.1, 0.74), (-0.04, 0.82), (-0.08, 0.64), (-0.18, 0.56), (-0.02, 0.36), (0.12, 0.2)], -0.055, 0.055, 0.03)
        # eyespots
        for y, z, r, x in ((0.7, 0.62, 0.14, 0.075), (0.16, 0.54, 0.1, 0.055)):
            for s in (-1, 1):
                stand(fluff, [(r, -0.04), (r * 0.85, 0.03)], (s * x, y, z), (s, 0, 0), 8)
                stand(glow, [(r * 0.55, 0.0), (r * 0.5, 0.055)], (s * x, y, z), (s, 0, 0), 6)
        # the pale leading vein
        for s in (-1, 1):
            accent.tube([(s * 0.06, 0.46, 0.12), (s * 0.085, 0.72, 0.34), (s * 0.075, 0.87, 0.64), (s * 0.06, 0.92, 0.94)], [0.055, 0.045, 0.04, 0.03], sides=4)

    mirror_z([wing, fluff, glow, accent], wings)

    # feathered antennae, curling out to each side
    def feelers():
        accent.tube([(0.06, 0.74, 0.0), (0.2, 0.9, 0.0), (0.27, 1.06, 0.0), (0.24, 1.18, 0.0)], [0.055, 0.05, 0.05, 0.06], sides=3)

    mirror_x([accent], feelers)
    # thorax: rows of fur
    for y, r in ((0.74, 0.14), (0.62, 0.21), (0.48, 0.235)):
        turned(fluff, [(y - 0.16, r * 0.8), (y - 0.1, r * 1.12), (y + 0.1, r * 0.6)], seg=7, spin=y * 5)

    def eyes():
        stud(glow, (0.09, 0.78, 0.08), (0.8, 0.4, 0.5), 0.06, 0.06, seg=5)
        stud(glow, (0.09, 0.78, -0.08), (0.8, 0.4, -0.5), 0.06, 0.06, seg=5)

    mirror_x([glow], eyes)
    wrap(grip, -0.52, 0.34, 0.16, 5, seg=7)
    # pommel: the moth's tail, ringed, coming to a point
    turned(wing, [(-1.04, 0), (-0.8, 0.15), (-0.66, 0.2), (-0.5, 0.16)], seg=8)
    ring(accent, -0.55, 0.2, 0.1, seg=7)
    ring(accent, -0.8, 0.185, 0.07, seg=7)
    return [dark, edge, wing, fluff, glow, grip, accent]


def tidal_twins():
    """A breaking wave for a blade: it rears up, curls over, and its foam is the edge."""
    sea = P("Blade", "Metal", SEA, variant="HammeredSteel")
    foam = P("FoamEdge", "SmoothPlastic", FOAM)
    crest_ = P("Crest", "SmoothPlastic", FOAM)
    swirl = P("Swirl", "SmoothPlastic", (112, 214, 222))
    brass = P("Hilt", "Metal", VERDIGRIS, variant="HammeredSteel")
    grip = P("Grip", "Leather", (30, 62, 96), variant="GrainLeather")
    accent = P("Accent", "Metal", GOLD, variant="Gold")

    spine = [(0.5, 0.2), (0.85, 0.28), (1.25, 0.37), (1.65, 0.42), (2.05, 0.38), (2.4, 0.24), (2.66, 0.0), (2.76, -0.3), (2.7, -0.5)]
    curl = [(2.56, -0.52), (2.5, -0.42), (2.42, -0.3)]
    belly = [(2.24, -0.22), (1.96, -0.22), (1.62, -0.28), (1.25, -0.34), (0.85, -0.32), (0.5, -0.2)]
    plate(sea, spine + curl + belly, -0.125, 0.125, 0.05)
    # the foam: an edge of scallops along the belly, up into the curl
    a = [(0.62, -0.2), (0.85, -0.25), (1.05, -0.27), (1.25, -0.27), (1.44, -0.24), (1.62, -0.21), (1.8, -0.17), (1.96, -0.15), (2.1, -0.14), (2.24, -0.15), (2.36, -0.2), (2.44, -0.3)]
    b = [(0.5, -0.24), (0.82, -0.42), (1.06, -0.4), (1.26, -0.5), (1.5, -0.4), (1.66, -0.44), (1.84, -0.33), (2.0, -0.36), (2.14, -0.28), (2.24, -0.34), (2.34, -0.34), (2.42, -0.44)]
    band(foam, a, b, 0.1, 0.02, shoulder=(0.4, 0.1))
    # the crest: foam over the lip, breaking into claws
    crest = [(2.1, 0.43), (2.5, 0.22), (2.76, -0.04), (2.9, -0.34), (2.84, -0.62), (2.66, -0.8), (2.48, -0.74), (2.4, -0.56), (2.5, -0.46), (2.6, -0.56), (2.64, -0.42), (2.58, -0.2), (2.44, 0.02)]
    plate(crest_, crest, -0.15, 0.15, 0.06)
    for pts, rr, tip in (
        ([(0, 2.72, -0.68), (0, 2.68, -0.86), (0, 2.56, -0.98)], [0.13, 0.1, 0.07], (0, 2.4, -1.02)),
        ([(0, 2.6, -0.72), (0.0, 2.44, -0.84), (0, 2.3, -0.86)], [0.12, 0.09, 0.06], (0, 2.16, -0.8)),
        ([(0, 2.46, -0.62), (0, 2.28, -0.64), (0, 2.18, -0.58)], [0.1, 0.08, 0.055], (0, 2.1, -0.47)),
    ):
        crest_.tube(pts, rr, sides=6, tip=tip)
    # bubbles clinging to the crest
    for x, y, z, r in ((0.0, 2.9, -0.42, 0.1), (0.04, 2.8, -0.1, 0.08), (0.0, 2.85, -0.64, 0.075), (-0.06, 2.56, 0.17, 0.07)):
        crest_.ball(r, at=(x, y, z), subdiv=1)

    # currents running up the blade, curling at the end
    def lines():
        ribbon(swirl, [(0.62, 0.1), (1.1, 0.2), (1.6, 0.28), (2.0, 0.25), (2.3, 0.1), (2.48, -0.1)], [0, 0.07, 0.09, 0.09, 0.07, 0], 0.08, 0.15)
        ribbon(swirl, [(0.62, -0.06), (1.05, -0.02), (1.5, 0.06), (1.86, 0.08), (2.14, 0.0), (2.2, -0.12), (2.06, -0.16)], [0, 0.07, 0.09, 0.085, 0.07, 0.05, 0], 0.08, 0.15)

    mirror_x([swirl], lines)

    # basket: a shell guard and a knuckle bow like a ship's cutlass
    turned(brass, [(0.38, 0.14), (0.42, 0.34), (0.5, 0.36), (0.56, 0.24), (0.6, 0.16)], seg=10, sq=(0.75, 1.1))
    brass.tube([(0, 0.46, -0.3), (0, 0.38, -0.56), (0, 0.1, -0.68), (0, -0.28, -0.62), (0, -0.58, -0.4), (0, -0.68, -0.12)], [0.09, 0.085, 0.085, 0.08, 0.075, 0.09], sides=6)
    brass.tube([(0, 0.48, 0.3), (0, 0.56, 0.52), (0, 0.74, 0.6)], [0.09, 0.08, 0.07], sides=6)
    accent.ball(0.105, at=(0, 0.8, 0.62), subdiv=1)
    turned(brass, [(-0.86, 0.1), (-0.8, 0.17), (-0.66, 0.2), (-0.56, 0.17), (-0.5, 0.14)], seg=8)
    wrap(grip, -0.52, 0.42, 0.16, 5)
    ring(accent, -0.86, 0.14, 0.12, seg=8)
    ring(accent, -0.53, 0.2, 0.08, seg=8)

    def studs():
        for z in (-0.24, 0.0, 0.24):
            stud(accent, (0.24 - abs(z) * 0.18, 0.46, z), (1, 0, z * 1.2), 0.065, 0.07, seg=6)

    mirror_x([accent], studs)
    return [sea, foam, crest_, swirl, brass, grip, accent]


# ======================================================================================== the remakes


def wooden_sword_new():
    """A child's practice sword, whittled out of a plank by someone who loved them: a crooked crossguard
    nailed on, twine round the grip, a nicked edge, a painted star, a scrap of red ribbon."""
    wood = P("Blade", "WoodPlanks", (206, 164, 112))
    hilt = P("Hilt", "Wood", (126, 82, 50))
    grip = P("Grip", "Fabric", (214, 186, 136), variant="WovenLinen")
    marks = P("Marks", "Wood", (110, 70, 42))
    ribbon_ = P("Ribbon", "Fabric", (206, 62, 58), variant="WovenLinen")
    accent = P("Accent", "Metal", (250, 206, 84), variant="Gold")

    # whittled: facets, not quite straight, a nick out of each edge
    def sec(lo, hi, t):
        return [(t * 0.45, -lo), (t, -lo * 0.6), (t * 1.08, 0.0), (t, hi * 0.6), (t * 0.45, hi)]

    shape = [
        (0.5, 0.0, 0.22, 0.22, 0.13), (0.86, 0.0, 0.28, 0.28, 0.13), (1.6, 0.012, 0.27, 0.27, 0.13), (2.3, -0.01, 0.275, 0.275, 0.13),
        (2.38, -0.01, 0.17, 0.275, 0.13), (2.5, -0.008, 0.27, 0.275, 0.13), (3.2, 0.008, 0.26, 0.26, 0.13), (3.28, 0.008, 0.26, 0.18, 0.128),
        (3.38, 0.006, 0.255, 0.25, 0.126), (3.6, 0.0, 0.245, 0.245, 0.125), (3.92, 0.0, 0.17, 0.18, 0.105), (4.12, 0.0, 0.09, 0.09, 0.08),
    ]
    blade(wood, [(y, [(x, z + dz) for x, z in sec(lo, hi, t)]) for y, dz, lo, hi, t in shape], tip=(0, 4.2, 0))

    # burnt-in chevrons, and a split bound up with twine
    def chevrons():
        for y in (1.12, 1.32, 1.52):
            plate(marks, [(y, -0.13), (y + 0.14, 0.0), (y, 0.13), (y + 0.09, 0.13), (y + 0.23, 0.0), (y + 0.09, -0.13)], 0.08, 0.16, 0)
        ribbon(marks, [(2.42, 0.0), (2.6, -0.06), (2.86, 0.02), (3.12, -0.04), (3.3, 0.03)], [0, 0.05, 0.05, 0.045, 0], 0.08, 0.16)

    mirror_x([marks], chevrons)
    for y in (2.72, 2.83, 2.94):
        o, i = sec(0.3, 0.3, 0.165), sec(0.27, 0.27, 0.14)
        blade(grip, [(y - 0.055, i), (y - 0.03, o), (y + 0.03, o), (y + 0.055, i)])

    # crossguard: one stick, a little crooked, its ends rounded off with a knife
    m = Matrix.Rotation(math.radians(3), 4, "X")
    rings = []
    for z, hx, hy in ((-0.76, 0.09, 0.08), (-0.7, 0.15, 0.13), (-0.3, 0.16, 0.14), (0.3, 0.17, 0.15), (0.64, 0.15, 0.13), (0.71, 0.09, 0.08)):
        c = 0.05
        rings.append([tuple(m @ Vector(p) + Vector((0, 0.66, 0))) for p in [(hx, -hy + c, z), (hx, hy - c, z), (hx - c, hy, z), (-hx + c, hy, z), (-hx, hy - c, z), (-hx, -hy + c, z), (-hx + c, -hy, z), (hx - c, -hy, z)]])
    loft(hilt, rings)
    # grip: the plank's tang under twine; a turned knob
    wrap(grip, -0.54, 0.54, 0.165, 7)
    turned(hilt, [(-0.94, 0.1), (-0.88, 0.2), (-0.74, 0.245), (-0.6, 0.2), (-0.5, 0.15)], seg=8)

    # ribbon tied under the guard, its tails blowing back
    turned(ribbon_, [(0.4, 0.18), (0.44, 0.2), (0.52, 0.2), (0.56, 0.18)], seg=8)
    for s, pts in ((1, [(0.14, 0.46, 0.1), (0.3, 0.36, 0.2), (0.36, 0.14, 0.26), (0.3, -0.08, 0.36)]), (-1, [(0.14, 0.46, 0.1), (0.34, 0.42, 0.1), (0.42, 0.24, 0.06), (0.36, 0.06, 0.14)])):
        rings = []
        for (x, y, z), w in zip(pts, (0.06, 0.09, 0.1, 0.11)):
            rings.append([(x - 0.02, y, z - w), (x + 0.02, y + 0.02, z - w), (x + 0.02, y + 0.02, z + w), (x - 0.02, y, z + w)])
        loft(ribbon_, rings)
    stand(ribbon_, [(0.1, -0.04), (0.1, 0.05), (0.06, 0.09)], (0.17, 0.48, 0.1), (1, 0, 0.3), 6)

    # a painted star and two nails
    def star():
        pts = []
        for k in range(10):
            a = k / 10 * TAU
            r = 0.15 if k % 2 == 0 else 0.07
            pts.append((0.66 + math.cos(a) * r, math.sin(a) * r))
        rings = [[(x, 0.66 + (y - 0.66) * s, z * s) for y, z in pts] for x, s in ((0.12, 1.0), (0.19, 1.0))]
        loft(accent, rings, tip1=(0.215, 0.66, 0))
        for z in (-0.44, 0.44):
            stud(accent, (0.155, 0.66 - z * 0.05, z), (1, 0, 0), 0.06, 0.05, seg=6)

    mirror_x([accent], star)
    return [wood, hilt, grip, marks, ribbon_, accent]


def iron_sword_new():
    """The plain good sword: a wide fullered blade, scrolled iron guard, wheel pommel with a brass boss."""
    iron = P("Blade", "Metal", (204, 210, 220), variant="HammeredSteel")
    groove = P("Fuller", "Metal", (128, 136, 150), variant="HammeredSteel")
    hilt = P("Hilt", "Metal", (92, 96, 106), variant="BlackSteel")
    grip = P("Grip", "Leather", (104, 62, 40), variant="GrainLeather")
    accent = P("Accent", "Metal", (222, 176, 84), variant="Gold")

    blade(
        iron,
        [(0.6, edges(0.22, 0.095, 0.085, 0.06)), (0.98, edges(0.22, 0.095, 0.085, 0.055)), (1.1, edges(0.28, 0.095, 0.085, 0.05)), (3.1, edges(0.235, 0.085, 0.07, 0.05)), (3.42, edges(0.225, 0.08, 0.01, 0.072)), (4.2, edges(0.15, 0.06, 0.01, 0.055))],
        tip=(0, 4.72, 0),
    )
    blade(groove, [(0.9, [(0.04, -0.075), (0.07, -0.055), (0.07, 0.055), (0.04, 0.075)]), (3.0, [(0.04, -0.06), (0.068, -0.045), (0.068, 0.045), (0.04, 0.06)])], tip=(0, 3.3, 0))
    # leather rain guard over the shoulders
    plate(grip, [(0.66, -0.27), (0.66, 0.27), (0.92, 0.29), (1.12, 0.0), (0.92, -0.29)], -0.135, 0.135, 0.03)
    # crossguard: thick in the middle, sweeping toward the blade, its ends rolled over
    def arm():
        rings = []
        for y, z, hx, hy in ((0.63, 0.0, 0.17, 0.15), (0.63, 0.2, 0.16, 0.13), (0.66, 0.5, 0.12, 0.1), (0.74, 0.78, 0.12, 0.085)):
            rings.append([(hx, y - hy * 0.6, z), (hx, y + hy * 0.6, z), (hx * 0.6, y + hy, z), (-hx * 0.6, y + hy, z), (-hx, y + hy * 0.6, z), (-hx, y - hy * 0.6, z), (-hx * 0.6, y - hy, z), (hx * 0.6, y - hy, z)])
        loft(hilt, rings)
        turned(hilt, [(-0.16, 0.1), (-0.12, 0.14), (0.12, 0.14), (0.16, 0.1)], seg=8, m=Matrix.Translation((0, 0.82, 0.84)) @ Matrix.Rotation(math.pi / 2, 4, "Z"))
        turned(accent, [(-0.2, 0.05), (-0.18, 0.07), (0.18, 0.07), (0.2, 0.05)], seg=6, m=Matrix.Translation((0, 0.82, 0.84)) @ Matrix.Rotation(math.pi / 2, 4, "Z"))

    mirror_z([hilt, accent], arm)

    def boss():
        plate(accent, [(0.5, 0.0), (0.62, -0.15), (0.78, 0.0), (0.62, 0.15)], 0.14, 0.205, 0.03)

    mirror_x([accent], boss)
    # grip: leather over cord, with a swell in the middle; iron ferrules
    wrap(grip, -0.5, 0.48, 0.165, 6)
    ring(hilt, 0.47, 0.2, 0.11, seg=8)
    ring(hilt, -0.52, 0.19, 0.1, seg=8)
    # wheel pommel, faceted, with a brass boss on each side and a peened nut
    wheel = Matrix.Translation((0, -0.78, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z")
    turned(hilt, [(-0.17, 0.15), (-0.12, 0.23), (-0.07, 0.28), (0.07, 0.28), (0.12, 0.23), (0.17, 0.15)], seg=12, m=wheel)
    for s in (-1, 1):
        stand(accent, [(0.13, -0.03), (0.13, 0.03), (0.07, 0.07)], (s * 0.165, -0.78, 0), (s, 0, 0), 8)
    turned(accent, [(-1.14, 0.05), (-1.1, 0.08), (-1.02, 0.08)], seg=6)
    return [iron, groove, hilt, grip, accent]


def meadow_cleaver_new():
    """The meadow's great kitchen chopper: green steel, a honed belly, a leaf cut into the cheek, and in
    the hole it would hang by, a gold-rimmed lens of slime that leaks."""
    green = P("Blade", "Metal", (128, 184, 104), variant="HammeredSteel")
    edge = P("HonedEdge", "Metal", (230, 238, 232), variant="HammeredSteel")
    wood = P("Grip", "Wood", (118, 76, 46))
    gel = P("Gel", "Glass", GEL, variant="GelCore", transparency=0.1)
    inlay = P("Leaf", "SmoothPlastic", (62, 116, 60))
    accent = P("Accent", "Metal", (236, 190, 92), variant="Gold")

    inner = [(0.86, -0.02), (1.3, -0.1), (1.9, -0.18), (2.5, -0.23), (3.1, -0.23), (3.6, -0.13), (4.0, 0.1)]
    outer = [(0.82, -0.2), (1.3, -0.33), (1.9, -0.45), (2.5, -0.53), (3.14, -0.54), (3.72, -0.42), (4.24, -0.06)]
    body = inner + [(4.16, 0.42), (4.22, 0.84), (3.98, 1.06), (3.7, 0.94), (3.3, 0.9), (1.1, 0.86), (0.94, 0.78), (0.82, 0.62), (0.8, 0.2)]
    plate(green, body, -0.13, 0.13, 0.05)
    band(edge, [(y, z + 0.06) for y, z in inner], outer, 0.095, 0.014, shoulder=(0.24, 0.105))
    # the back: a raised dark rib with three notches filed in it
    plate(inlay, [(1.0, 0.76), (1.1, 0.95), (1.5, 0.97), (1.58, 0.9), (1.66, 0.97), (2.1, 0.98), (2.18, 0.91), (2.26, 0.98), (2.7, 0.99), (2.78, 0.92), (2.86, 0.99), (3.2, 1.0), (3.3, 0.8)], -0.17, 0.17, 0.045)

    # a leaf on each cheek, with its vein and side shoots
    def leafs():
        plate(inlay, [(1.16, 0.34), (1.45, 0.12), (1.85, 0.06), (2.3, 0.16), (2.72, 0.4), (2.4, 0.54), (2.0, 0.62), (1.5, 0.57)], 0.1, 0.16, 0.02)
        ribbon(accent, [(1.02, 0.34), (1.6, 0.34), (2.2, 0.36), (2.56, 0.39)], [0, 0.07, 0.055, 0], 0.12, 0.19)
        for y, s in ((1.44, 1), (1.44, -1), (1.88, 1), (1.88, -1)):
            ribbon(accent, [(y, 0.345), (y + 0.14, 0.35 + s * 0.08), (y + 0.28, 0.35 + s * 0.15)], [0, 0.05, 0], 0.12, 0.185)

    mirror_x([inlay, accent], leafs)

    # the lens, its rim, and the drips running from it to the edge
    def lens():
        torus(accent, 0.24, 0.065, (0.13, 3.56, 0.5), (1, 0, 0), seg=10, sides=4)
        stand(gel, [(0.21, -0.06), (0.2, 0.04), (0.12, 0.09)], (0.13, 3.56, 0.5), (1, 0, 0), 8)

    mirror_x([accent, gel], lens)
    plate(gel, [(3.78, 0.36), (3.76, 0.04), (3.78, -0.08), (3.73, -0.16), (3.66, -0.08), (3.64, 0.06), (3.6, 0.1), (3.56, -0.1), (3.58, -0.3), (3.52, -0.4), (3.44, -0.4), (3.39, -0.3), (3.42, -0.06), (3.36, 0.12), (3.32, 0.02), (3.26, -0.02), (3.22, 0.04), (3.26, 0.2), (3.36, 0.36)], -0.153, 0.153, 0.03)
    # slime over the toe's corner too
    plate(gel, [(3.62, 0.98), (3.98, 1.14), (4.28, 0.88), (4.22, 0.5), (4.14, 0.4), (4.07, 0.5), (4.06, 0.72), (3.98, 0.78), (3.92, 0.66), (3.84, 0.68), (3.8, 0.82), (3.7, 0.84)], -0.17, 0.17, 0.045)

    # bolster and a riveted wooden grip with a hooked butt
    plate(accent, [(0.6, -0.2), (0.6, 0.28), (0.74, 0.62), (0.86, 0.7), (0.86, -0.12), (0.76, -0.24)], -0.18, 0.18, 0.05)
    rings = []
    for y, z0, z1, hx in ((0.64, -0.17, 0.17, 0.15), (0.4, -0.17, 0.16, 0.165), (0.0, -0.18, 0.18, 0.175), (-0.4, -0.16, 0.16, 0.165), (-0.6, -0.2, 0.16, 0.165), (-0.78, -0.28, 0.12, 0.16), (-0.9, -0.22, 0.04, 0.12)):
        c = 0.07
        rings.append([(hx, y, z0 + c), (hx, y, z1 - c), (hx - c, y, z1), (-hx + c, y, z1), (-hx, y, z1 - c), (-hx, y, z0 + c), (-hx + c, y, z0), (hx - c, y, z0)])
    loft(wood, rings)

    def rivets():
        for y in (-0.42, 0.0, 0.42):
            stud(accent, (0.16, y, 0), (1, 0, 0), 0.065, 0.06, seg=6)

    mirror_x([accent], rivets)
    torus(accent, 0.11, 0.04, (0, -0.98, -0.08), (1, 0, 0), seg=8, sides=4)
    return [green, edge, wood, gel, inlay, accent]


def gloopcaliber_new():
    """King Gloop's legendary sword. A wide bright blade with a vein of living slime, drawn from a crown:
    royal enamel, gold, and slime still running over the guard."""
    steel = P("Blade", "Metal", (224, 230, 240), variant="HammeredSteel")
    gel = P("Gel", "Glass", (110, 230, 120), variant="GelCore", transparency=0.1)
    bubbles = P("Bubbles", "SmoothPlastic", (226, 255, 214))
    hilt = P("Hilt", "Metal", GOLD, variant="EngravedGold")
    enamel = P("Enamel", "SmoothPlastic", ROYAL, variant="BlueEnamel")
    accent = P("Accent", "Metal", GOLD_PALE, variant="Gold")
    grip = P("Grip", "Leather", (40, 62, 160), variant="GrainLeather")

    blade(
        steel,
        [(0.66, edges(0.33, 0.115, 0.14, 0.055)), (1.3, edges(0.335, 0.12, 0.14, 0.05)), (3.3, edges(0.3, 0.11, 0.12, 0.05)), (3.75, edges(0.36, 0.1, 0.1, 0.055)), (4.05, edges(0.35, 0.095, 0.02, 0.085)), (4.6, edges(0.21, 0.07, 0.01, 0.065))],
        tip=(0, 5.16, 0),
    )
    # the vein of slime, fat and proud in its groove, swelling into pools
    vein = [(1.2, 0.11), (1.55, 0.1), (1.95, 0.14), (2.3, 0.1), (2.75, 0.095), (3.1, 0.13), (3.4, 0.09), (3.75, 0.075)]
    blade(gel, [(y, [(0.05, -w), (0.145, -w * 0.5), (0.145, w * 0.5), (0.05, w)]) for y, w in vein], tip=(0, 4.15, 0))

    def fizz():
        for y, z, r in ((1.74, -0.03, 0.04), (1.96, 0.04, 0.065), (2.4, -0.02, 0.045), (3.08, -0.03, 0.06)):
            stud(bubbles, (0.13, y, z), (1, 0, 0), r, 0.05, seg=5)

    mirror_x([bubbles], fizz)

    # gold wire along the groove, meeting in a fleur under the point
    def wires():
        for s in (-1, 1):
            ribbon(hilt, [(1.1, 0.185 * s), (3.4, 0.155 * s), (3.9, 0.12 * s), (4.3, 0.0)], [0.05, 0.05, 0.05, 0], 0.07, 0.13)
        plate(hilt, [(4.2, 0.0), (4.3, -0.07), (4.5, 0.0), (4.3, 0.07)], 0.05, 0.12, 0.02)

    mirror_x([hilt], wires)

    # the crown guard: five points round the blade's foot, a band of enamel
    plate(hilt, [(0.5, -0.54), (0.5, 0.54), (0.74, 0.6), (1.2, 0.76), (0.94, 0.5), (1.28, 0.42), (0.96, 0.2), (1.42, 0.0), (0.96, -0.2), (1.28, -0.42), (0.94, -0.5), (1.2, -0.76), (0.74, -0.6)], -0.185, 0.185, 0.045)
    for y, z in ((1.24, 0.78), (1.33, 0.44), (1.33, -0.44), (1.24, -0.78)):
        accent.ball(0.085, at=(0, y, z), subdiv=1)

    def face():
        plate(enamel, [(0.58, -0.46), (0.58, 0.46), (0.79, 0.51), (0.79, -0.51)], 0.12, 0.22, 0.03)
        jewel(gel, (0.215, 0.685, 0), (1, 0, 0), 0.14, 0.14, seg=8)
        for z in (-0.32, 0.32):
            jewel(accent, (0.215, 0.685, z), (1, 0, 0), 0.075, 0.08, seg=6)
        stud(accent, (0.17, 1.24, 0), (1, 0.2, 0), 0.07, 0.08, seg=5)

    mirror_x([enamel, gel, accent], face)

    # quillons curling up, each holding a drop of slime in a claw
    def quillon():
        hilt.tube([(0, 0.6, 0.44), (0, 0.52, 0.74), (0, 0.56, 0.98), (0, 0.74, 1.12)], [0.15, 0.125, 0.105, 0.09], sides=6)
        turned(accent, [(-0.06, 0.1), (0.0, 0.14), (0.07, 0.11)], seg=6, m=Matrix.Translation((0, 0.78, 1.14)) @ Matrix.Rotation(math.radians(20), 4, "X"))
        turned(gel, [(-0.04, 0.09), (0.06, 0.145), (0.17, 0.135), (0.3, 0.06), (0.4, 0)], seg=6, m=Matrix.Translation((0, 0.82, 1.15)) @ Matrix.Rotation(math.radians(12), 4, "X"))

    mirror_z([hilt, accent, gel], quillon)
    # grip: royal leather bound with gold
    wrap(grip, -0.54, 0.5, 0.168, 6, seg=7)
    ring(hilt, 0.46, 0.21, 0.1, seg=7)
    ring(hilt, -0.56, 0.21, 0.12, seg=7)
    # pommel: a slime gem in four gold claws, crowned
    turned(hilt, [(-0.78, 0.18), (-0.72, 0.25), (-0.62, 0.22), (-0.56, 0.16)], seg=8)
    gel.ball(0.24, at=(0, -0.92, 0), subdiv=2)
    for k in range(4):
        a = k * TAU / 4 + TAU / 8
        ca, sa = math.cos(a), math.sin(a)
        accent.tube([(ca * 0.2, -0.7, sa * 0.2), (ca * 0.265, -0.88, sa * 0.265), (ca * 0.22, -1.06, sa * 0.22)], [0.06, 0.055, 0.045], sides=3, tip=(ca * 0.08, -1.18, sa * 0.08))
    return [steel, gel, bubbles, hilt, enamel, accent, grip]


def gloop_scepter_new():
    """The King's scepter, swung as a mace: a gold haft, and on the end of it a little King Gloop in a
    gold cup of flanges, wearing his crown."""
    gold = P("Blade", "Metal", GOLD, variant="EngravedGold")
    enamel = P("Enamel", "SmoothPlastic", ROYAL, variant="BlueEnamel")
    gel = P("Gel", "Glass", (110, 230, 120), variant="GelCore", transparency=0.08)
    face = P("Core", "SmoothPlastic", (22, 40, 32))
    shine = P("Shine", "SmoothPlastic", (250, 255, 250))
    accent = P("Accent", "Metal", GOLD_PALE, variant="Gold")
    grip = P("Grip", "Leather", (40, 62, 160), variant="GrainLeather")

    # haft: gold with swells, enamel between
    turned(gold, [(-0.6, 0.12), (0.5, 0.12), (0.6, 0.2), (0.72, 0.2), (0.82, 0.12), (1.64, 0.12), (1.72, 0.18), (1.84, 0.18), (1.92, 0.12), (2.46, 0.12), (2.56, 0.2), (2.7, 0.2)], seg=8)
    turned(enamel, [(0.82, 0.14), (0.9, 0.165), (1.52, 0.15), (1.64, 0.125)], seg=8)
    turned(enamel, [(1.92, 0.125), (2.0, 0.145), (2.4, 0.155), (2.5, 0.13)], seg=8)
    # cup: gold opening round the slime
    turned(gold, [(2.64, 0.18), (2.8, 0.26), (3.0, 0.45), (3.12, 0.49), (3.15, 0.4)], seg=10)
    for k in range(5):
        a = k / 5 * TAU
        # flanges: hooked fins standing off the cup
        pts = [(2.62, 0.12), (2.74, 0.54), (2.98, 0.75), (3.34, 0.66), (3.06, 0.56), (2.98, 0.38)]
        put(Matrix.Rotation(a, 4, "Y"), [gold], lambda pts=pts: plate(gold, pts, -0.07, 0.07, 0.025))
    # the king
    body = [(2.98, 0.34), (3.1, 0.44), (3.3, 0.5), (3.54, 0.485), (3.76, 0.42), (3.94, 0.3), (4.06, 0.15), (4.1, 0)]
    turned(gel, body, seg=11, spin=TAU * 0.75)
    # his face looks the way the weapon strikes (-Z)
    for s in (-1, 1):
        n_ = (s * 0.38, 0.06, -1)
        stand(face, [(0.1, -0.08), (0.09, 0.02), (0, 0.04)], (s * 0.18, 3.53, -0.45), n_, 8, sq=(1.0, 1.3))
        stand(shine, [(0.04, -0.02), (0.025, 0.02)], (s * 0.18 - 0.035, 3.59, -0.485), n_, 5)
        face.tube([(s * 0.3, 3.76, -0.33), (s * 0.1, 3.7, -0.43)], [0.035, 0.04], sides=4)  # brows
    face.tube([(-0.13, 3.34, -0.475), (-0.06, 3.29, -0.5), (0.06, 3.29, -0.5), (0.13, 3.34, -0.475)], [0.025, 0.035, 0.035, 0.025], sides=4)
    # bubbles in him
    for a, y, r in ((0.6, 3.5, 0.06), (1.4, 3.72, 0.05), (2.3, 3.4, 0.045), (2.9, 3.64, 0.06)):
        rr = 0.47 if y < 3.6 else 0.425
        stud(shine, (math.cos(a) * rr, y, math.sin(a) * rr), (math.cos(a), 0.2, math.sin(a)), r, 0.035, seg=5)
    # his crown
    cr = []
    n = 10
    for y, r in ((3.86, 0.35), (3.86, 0.4), (4.02, 0.41)):
        cr.append([(math.cos(k / n * TAU) * r, y, math.sin(k / n * TAU) * r) for k in range(n)])
    cr.append([(math.cos(k / n * TAU) * (0.47 if k % 2 == 0 else 0.42), 4.36 if k % 2 == 0 else 4.12, math.sin(k / n * TAU) * (0.47 if k % 2 == 0 else 0.42)) for k in range(n)])
    cr.append([(math.cos(k / n * TAU) * (0.43 if k % 2 == 0 else 0.35), 4.33 if k % 2 == 0 else 4.1, math.sin(k / n * TAU) * (0.43 if k % 2 == 0 else 0.35)) for k in range(n)])
    cr.append([(math.cos(k / n * TAU) * 0.33, 3.96, math.sin(k / n * TAU) * 0.33) for k in range(n)])
    loft(gold, cr, closed=True)
    for k in range(5):
        a = k / 5 * TAU
        accent.ball(0.07, at=(math.cos(a) * 0.46, 4.39, math.sin(a) * 0.46), subdiv=1)
    ring(accent, 1.78, 0.225, 0.1, seg=7)
    ring(accent, 2.63, 0.235, 0.1, seg=7)
    # slime slopping over the cup
    for a, ln in ((0.35, 0.34), (1.2, 0.28), (2.75, 0.3)):
        drop(gel, (math.cos(a) * 0.46, 3.14, math.sin(a) * 0.46), (-math.cos(a) * 0.35, -1, -math.sin(a) * 0.35), ln, 0.13, 0.1, seg=5)
    wrap(grip, -0.56, 0.54, 0.165, 6, seg=7)
    # pommel: a gold orb with a band of enamel
    turned(gold, [(-1.02, 0.07), (-0.9, 0.2), (-0.74, 0.22), (-0.64, 0.17), (-0.56, 0.15)], seg=8)
    turned(enamel, [(-0.86, 0.2), (-0.81, 0.245), (-0.76, 0.2)], seg=8)
    ring(accent, -0.58, 0.205, 0.1, seg=7)
    return [gold, enamel, gel, face, shine, accent, grip]


MODELS = {
    "MeadowSplitter": meadow_splitter,
    "Rootcutter": rootcutter,
    "Anchorfall": anchorfall,
    "MeadowguardSword": meadowguard_sword,
    "MeadowguardShield": meadowguard_shield,
    "SporewallSword": sporewall_sword,
    "SporewallShield": sporewall_shield,
    "ReefwardenSword": reefwarden_sword,
    "ReefwardenShield": reefwarden_shield,
    "GelTwins": gel_twins,
    "GloomTwins": gloom_twins,
    "TidalTwins": tidal_twins,
    "WoodenSwordNew": wooden_sword_new,
    "IronSwordNew": iron_sword_new,
    "MeadowCleaverNew": meadow_cleaver_new,
    "GloopcaliberNew": gloopcaliber_new,
    "GloopScepterNew": gloop_scepter_new,
}
