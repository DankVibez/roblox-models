"""The royal capital's landmarks: the King's castle, the central fountain and the city walls (AGENTS.md > Models).

  blender --background --factory-startup --python tools/blender/build_buildings_castle.py -- [--preview <folder>] [--only A,B]

Writes art/Buildings/BuildingsCastle.blend, .fbx and src/server/Modules/AssetManifests/BuildingsCastle.luau.
Every model's origin is the centre of its footprint at ground level, with its front facing +Y (README > Buildings).

  KingsCastle      The capital's centrepiece: curtain walls with corner towers, a gatehouse with a raised portcullis,
                   a courtyard and a keep of round towers. Inside the keep, a throne room. Spots: Throne (the seat),
                   King (beside the throne, facing the hall), Entrance (just inside the gatehouse).
  CentralFountain  The central plaza fountain; players can stand on its rim.
  CityWallSegment  40 studs of city wall along X, outer face toward -Y. Segments tile end to end (centres 40 apart).
  CityWallTower    A round tower for the wall's corners: wall walks reach its doors on +X and +Y.
  CityGatehouse    The city gate (passage 18 wide, 22 tall). Wall segments join its sides with their ends at x = +-20.
"""

import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G
from glazelib import V
G.reset()

import random  # noqa: E402

import bmesh  # noqa: E402
from mathutils import Matrix  # noqa: E402

TAU = 2 * math.pi
UP = V(0, 0, 1)
# Neighbouring blocks keep this hairline gap: glazelib welds vertices that touch, which would join the blocks.
GAP = 0.03

# Royal palette.
LIME = (226, 220, 206)          # limestone walls
LIME_ALT = (212, 205, 190)      # the odd darker block
GRANITE = (170, 166, 160)       # foundations, quoins, paving
TRIM = (120, 116, 112)          # dark stone: string courses, corbels, copings
ROOF = (52, 72, 130)            # deep blue roofs
ROOF_DARK = (40, 56, 104)
GOLD = (236, 182, 58)
BANNER = (40, 64, 140)
CARPET = (150, 30, 40)
MARBLE = (236, 234, 228)
MARBLE_ALT = (196, 200, 212)    # the darker floor tiles
IRON = (50, 52, 60)
SHADOW = (38, 38, 46)           # window and slit recesses
WOOD = (92, 60, 38)
FLAME = (255, 196, 110)
WATER = (110, 180, 230)


# --------------------------------------------------------------------------------------------------------------------
# Shape helpers (on top of glazelib's Part shapes)


def frame(z_axis, y_hint):
    """Rotation (4x4) whose local Z runs along z_axis and local Y points as close to y_hint as it can."""
    z = V(z_axis).normalized()
    x = V(y_hint).cross(z)
    if x.length < 1e-6:
        x = V(1, 0, 0).cross(z) if abs(z.x) < 0.9 else V(0, 1, 0).cross(z)
    x.normalize()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed().to_4x4()


def stroke(part, p0, p1, normal, width, depth, bevel=0.0):
    """A straight bar from p0 to p1 whose thickness (depth) runs along `normal` (leading, straps, trims)."""
    p0, p1 = V(p0), V(p1)
    return part.box((width, depth, (p1 - p0).length), (p0 + p1) / 2, r=frame(p1 - p0, normal), bevel=bevel,
                    segments=1)


def merge(part, src):
    """Copies a scratch bmesh into the part (and frees it). Returns the new verts."""
    src.verts.index_update()
    vmap = [part.bm.verts.new(v.co) for v in src.verts]
    for f in src.faces:
        try:
            part.bm.faces.new([vmap[v.index] for v in f.verts])
        except ValueError:
            pass
    src.free()
    return vmap


def cplate(part, outline, thick, at=(0, 0, 0), r=None):
    """Like Part.plate (an (x, z) outline extruded thick along Y), but safe for concave outlines: glazelib's plate
    ear-clips its caps before their normals exist, which folds concave caps over their notches."""
    m = G.place(at, r)
    bm = bmesh.new()
    front = [bm.verts.new(m @ V(x, -thick / 2, z)) for x, z in outline]
    back = [bm.verts.new(m @ V(x, thick / 2, z)) for x, z in outline]
    caps = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([front[j], front[i], back[i], back[j]])
    bm.normal_update()
    if n > 3:
        bmesh.ops.triangulate(bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return merge(part, bm)


def warp_box(part, size, fn, bevel=0.05, cuts=0, segments=1):
    """A bevelled box of `size` whose corners are then moved by fn(u, v, w) -> point, with u, v, w in 0..1 across the
    box's x, y and z (wedge stones, curved merlons). cuts adds loops along x so curved shapes stay round."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if cuts:
        edges = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > 1e-6]
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=cuts, use_grid_fill=True)
    if bevel > 0:
        edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > 0.5]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segments, affect="EDGES", profile=0.5,
                        clamp_overlap=True)
    for v in bm.verts:
        v.co = V(fn(v.co.x / sx + 0.5, v.co.y / sy + 0.5, v.co.z / sz + 0.5))
    return merge(part, bm)


def rz(deg):
    return G.rot(0, 0, deg)


def lin(a, b, n):
    """n + 1 evenly spaced values from a to b."""
    return [a + (b - a) * i / n for i in range(n + 1)]


def revolve(part, c, section, segs=24, a0=0.0, a1=TAU):
    """Sweeps a closed cross-section [(radius, z), ...] round the vertical axis through c: rings, bands, rails,
    parapets. a0..a1 (radians) short of a full turn makes an arc with capped ends."""
    c = V(c)
    full = abs((a1 - a0) - TAU) < 1e-6
    rings = []
    for i in range(segs + (0 if full else 1)):
        a = a0 + (a1 - a0) * i / segs
        d = V(math.cos(a), math.sin(a), 0)
        rings.append([c + d * r + V(0, 0, z) for r, z in section])
    if full:
        rings.append(rings[0])
        return part.loft(rings, cap_start=False, cap_end=False)
    return part.loft(rings)


def ring_piece(part, c, a0, a1, r0, r1, z0, z1, bevel=0.1, cuts=1):
    """One curved block of a ring (a merlon or a ring stone) between angles a0..a1 (radians)."""
    c = V(c)

    def fn(u, v, w):
        a = G.lerp(a0, a1, u)
        rr = G.lerp(r0, r1, v)
        return V(c.x + math.cos(a) * rr, c.y + math.sin(a) * rr, G.lerp(z0, z1, w))

    return warp_box(part, ((r0 + r1) / 2 * abs(a1 - a0), r1 - r0, z1 - z0), fn, bevel=bevel, cuts=cuts)


def cloth_sheet(part, P, normal, s0, s1, t0, t1, nu, nv, thick):
    """A thin closed slab over the surface P(s, t) for s in s0..s1, t in t0..t1 (banners, flags, drapes)."""
    n = V(normal).normalized()
    bm = bmesh.new()
    ss, ts = lin(s0, s1, nu), lin(t0, t1, nv)
    front = [[bm.verts.new(P(s, t) + n * thick / 2) for t in ts] for s in ss]
    back = [[bm.verts.new(P(s, t) - n * thick / 2) for t in ts] for s in ss]
    for i in range(nu):
        for j in range(nv):
            bm.faces.new([front[i][j], front[i + 1][j], front[i + 1][j + 1], front[i][j + 1]])
            bm.faces.new([back[i][j + 1], back[i + 1][j + 1], back[i + 1][j], back[i][j]])
    ring = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + [(i, nv) for i in range(nu, 0, -1)] + \
           [(0, j) for j in range(nv, 0, -1)]
    for k in range(len(ring)):
        a, b = ring[k], ring[(k + 1) % len(ring)]
        bm.faces.new([front[a[0]][a[1]], back[a[0]][a[1]], back[b[0]][b[1]], front[b[0]][b[1]]])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return merge(part, bm)


class Face:
    """A frame on a wall: local x runs along the wall, y out of it (the normal), z up. Facade details (openings,
    arches, quoins, banners) are written in these local coordinates."""

    def __init__(self, origin, normal):
        n = V(normal).normalized()
        u = n.cross(UP).normalized()
        self.n, self.u, self.o = n, u, V(origin)
        self.R = Matrix((u, n, UP)).transposed().to_4x4()

    def p(self, x, y=0.0, z=0.0):
        return self.o + self.u * x + self.n * y + UP * z

    def box(self, part, size, at, bevel=0.0, segments=1):
        return part.box(size, self.p(*at), r=self.R, bevel=bevel, segments=segments)

    def span(self, part, x0, x1, y0, y1, z0, z1, bevel=0.0):
        return self.box(part, (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                        bevel=bevel)

    def plate(self, part, outline, thick, y=0.0, x=0.0):
        return cplate(part, outline, thick, at=self.p(x, y, 0), r=self.R)

    def prism(self, part, x0, x1, section):
        """Extrudes a closed cross-section [(y, z), ...] from x0 to x1 (plinths, copings, sloped caps)."""
        return part.loft([[self.p(x0, y, z) for y, z in section], [self.p(x1, y, z) for y, z in section]])

    def collider(self, m, x0, x1, y0, y1, z0, z1, shape="Box"):
        m.collider((abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), self.p((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                   r=self.R, shape=shape)


def at_angle(c, r, deg, z=0.0):
    """A Face on the surface of a round tower (centre c, radius r) at angle deg, looking outwards."""
    a = math.radians(deg)
    d = V(math.cos(a), math.sin(a), 0)
    return Face(V(c) + d * r + V(0, 0, z), d)


def masonry(parts, face, x0, x1, y0, y1, z0, z1, grid, bevel=0.22, seed=0, alt=0.2):
    """Fills x0..x1 (along the face), y0..y1 (through the wall), z0..z1 with staggered bevelled blocks.
    grid = (x origin, z origin, block length, course height) is shared by every piece of one wall so the joints of
    piers, sills and lintels line up. parts = [main, alt]: a few blocks get the alt colour."""
    gx, gz, bl, ch = grid
    x0, x1 = min(x0, x1), max(x0, x1)
    lines = []
    k = math.ceil((z0 - gz) / ch - 1e-6)
    while gz + k * ch < z1 - 1e-6:
        zl = gz + k * ch
        if zl - z0 > 0.35 * ch and z1 - zl > 0.35 * ch:
            lines.append(zl)
        k += 1
    zs = [z0] + lines + [z1]
    rng = random.Random(seed * 7919 + int(x0 * 13.7) + int(z0 * 31.3))
    out = []
    for za, zb in zip(zs, zs[1:]):
        kk = math.floor(((za + zb) / 2 - gz) / ch)
        off = (kk % 2) * bl / 2
        i = math.floor((x0 - gx - off) / bl)
        joints = []
        while gx + off + i * bl < x1 - 1e-6:
            xj = gx + off + i * bl
            if xj - x0 > 0.3 * bl and x1 - xj > 0.3 * bl:
                joints.append(xj)
            i += 1
        xs = [x0] + joints + [x1]
        for xa, xb in zip(xs, xs[1:]):
            p = parts[1] if (len(parts) > 1 and rng.random() < alt) else parts[0]
            out += face.box(p, (xb - xa - GAP, abs(y1 - y0), zb - za - GAP),
                            ((xa + xb) / 2, (y0 + y1) / 2, (za + zb) / 2), bevel=bevel)
    return out


def arch_pts(xc, zs, r, a0, a1, n):
    """Points (x, z) on a circle round (xc, zs) from angle a0 to a1 (degrees, 0 = +x, 90 = up)."""
    return [(xc + r * math.cos(math.radians(a)), zs + r * math.sin(math.radians(a))) for a in lin(a0, a1, n)]


def opening_outline(xc, w, zb, zt, n=10):
    """An arched opening w wide from zb up to its apex zt (a half-circle top), as (x, z) points."""
    r = w / 2
    zs = zt - r
    pts = arch_pts(xc, zs, r, 0, 180, n)
    if zs - zb > 1e-3:
        pts = [(xc - r, zb), (xc + r, zb)] + pts
    return pts


def spandrels(part, face, xc, w, zt, y0, y1, n=6):
    """The two stone pieces that fill the corners above an arch (also the vault of a passage)."""
    r = w / 2
    zs = zt - r
    th, ym = abs(y1 - y0), (y0 + y1) / 2
    left = [(xc - r, zs), (xc - r, zt), (xc, zt)] + arch_pts(xc, zs, r, 90, 180, n)[1:-1]
    right = [(xc, zt), (xc + r, zt), (xc + r, zs)] + arch_pts(xc, zs, r, 0, 90, n)[1:-1]
    face.plate(part, left, th, y=ym)
    face.plate(part, right, th, y=ym)


def holed_wall(parts, face, x0, x1, y0, y1, z0, z1, openings, grid, span_part=None, seed=0, bevel=0.22):
    """A masonry wall x0..x1, z0..z1 with arched openings [(xc, w, zb, zt)]: piers, sills, lintels, spandrels."""
    xs = x0
    for xc, w, zb, zt in sorted(openings):
        a, b = xc - w / 2, xc + w / 2
        if a - xs > 0.05:
            masonry(parts, face, xs, a, y0, y1, z0, z1, grid, seed=seed, bevel=bevel)
        if zb - z0 > 0.05:
            masonry(parts, face, a, b, y0, y1, z0, zb, grid, seed=seed + 1, bevel=bevel)
        if z1 - zt > 0.05:
            masonry(parts, face, a, b, y0, y1, zt, z1, grid, seed=seed + 2, bevel=bevel)
        spandrels(span_part or parts[0], face, xc, w, zt, y0, y1)
        xs = b
    if x1 - xs > 0.05:
        masonry(parts, face, xs, x1, y0, y1, z0, z1, grid, seed=seed + 3, bevel=bevel)


def arc_stone(part, face, xc, zs, a0, a1, r0, r1, y0, y1, bevel=0.1, cuts=2):
    """A wedge stone of an arch round (xc, zs) in the face, angles in degrees, y0..y1 deep."""
    eps = math.degrees(GAP / max(r1, 0.1))
    a0r, a1r = math.radians(a0 + eps), math.radians(a1 - eps)

    def fn(u, v, w):
        a = G.lerp(a0r, a1r, u)
        rr = G.lerp(r0, r1, w)
        return face.p(xc + math.cos(a) * rr, G.lerp(y0, y1, v), zs + math.sin(a) * rr)

    return warp_box(part, ((r0 + r1) / 2 * abs(a1r - a0r), abs(y1 - y0), r1 - r0), fn, bevel=bevel, cuts=cuts)


def voussoirs(part, face, xc, zs, r0, r1, y0, y1, n=7, key=None, a0=0.0, a1=180.0, bevel=0.12, cuts=2):
    """n wedge stones round an arch; key = (part, extra) makes the middle one a bigger keystone."""
    span = (a1 - a0) / n
    for i in range(n):
        aa, ab = a0 + i * span, a0 + (i + 1) * span
        if key and i == n // 2:
            arc_stone(key[0], face, xc, zs, aa, ab, r0 - 0.1, r1 + key[1], y0, y1 + 0.15, bevel=bevel, cuts=1)
        else:
            arc_stone(part, face, xc, zs, aa, ab, r0, r1, y0, y1, bevel=bevel, cuts=cuts)


def jambs(part, face, xc, w, zb, zs, y0, y1, h=2.0, deep=(1.1, 1.9), bevel=0.12):
    """Alternating long and short quoin blocks up both sides of an opening, from zb to the springing zs."""
    n = max(1, round((zs - zb) / h))
    hh = (zs - zb) / n
    for i in range(n):
        wd = deep[i % 2]
        for s in (-1, 1):
            xa = xc + s * w / 2
            face.span(part, xa, xa + s * wd, y0, y1, zb + i * hh + GAP / 2, zb + (i + 1) * hh - GAP / 2, bevel=bevel)


def quoins(part, face, x, z0, z1, y0, y1, h=2.4, deep=(1.4, 2.4), side=1, bevel=0.14):
    """Alternating quoin stones up a corner at x (side = which way they reach along the face)."""
    n = max(1, round((z1 - z0) / h))
    hh = (z1 - z0) / n
    for i in range(n):
        wd = deep[i % 2]
        face.span(part, x, x - side * wd, y0, y1, z0 + i * hh + GAP / 2, z0 + (i + 1) * hh - GAP / 2, bevel=bevel)


def ngon_collider(m, c, r, z0, z1, n=8):
    """A regular n-gon prism (inner radius r) round a round tower, column or basin, as n/2 crossed boxes whose
    union is exactly the n-gon (n even)."""
    c = V(c)
    side = 2 * r * math.tan(math.pi / n)
    for k in range(n // 2):
        m.collider((2 * r, side, z1 - z0), V(c.x, c.y, (z0 + z1) / 2), r=(0, 0, 360.0 * k / n))


def octagon_collider(m, c, r, z0, z1):
    ngon_collider(m, c, r, z0, z1, n=8)


def bbox(part, lo, hi, bevel=0.0):
    """A box between two corners."""
    lo, hi = V(lo), V(hi)
    return part.box(hi - lo, (lo + hi) / 2, bevel=bevel, segments=1)


def box_collider(m, lo, hi, r=None, shape="Box"):
    lo, hi = V(lo), V(hi)
    m.collider(hi - lo, (lo + hi) / 2, r=r, shape=shape)


# --------------------------------------------------------------------------------------------------------------------
# Round towers


def tower_body(part, c, r, z0, z1, course=4.5, segs=24, taper=0.25):
    """A round tower shaft from z0 to z1 with a groove at every course joint."""
    c = V(c)
    n = max(1, round((z1 - z0) / course))
    h = (z1 - z0) / n
    prof = [(0.0, z0), (r, z0)]
    for i in range(1, n):
        z = z0 + i * h
        rr = r - taper * (z - z0) / (z1 - z0)
        prof += [(rr, z - 0.17), (rr - 0.16, z), (rr, z + 0.17)]
    prof += [(r - taper, z1), (0.0, z1)]
    return part.lathe(prof, a=(c.x, c.y, 0), segments=segs)


def tower_plinth(part, c, r, z0=-3.0, z1=2.0, segs=24):
    """A battered granite foot under a round tower."""
    c = V(c)
    return part.lathe([(0.0, z0), (r + 1.5, z0), (r + 1.5, z0 + 1.4), (r + 0.55, z1 - 0.35), (r + 0.3, z1),
                       (0.0, z1)], a=(c.x, c.y, 0), segments=segs)


def band(part, c, r, z, h=0.6, out=0.45, segs=24):
    """A string course round a tower: a moulded ring at height z."""
    return revolve(part, c, [(r - 0.4, z), (r + out, z), (r + out, z + h * 0.6), (r + out * 0.55, z + h),
                             (r - 0.4, z + h)], segs=segs)


def corbel_ring(part, c, r, z, n, proj=1.4, w=0.95, h=2.4):
    """Machicolation corbels round a tower top: n stepped brackets from z to z + h."""
    c = V(c)
    steps = ((0.7, 0.0, 0.5), (proj, 0.5, 0.5))
    for i in range(n):
        a = 360 * i / n
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        for pr, zf, hf in steps:
            part.box((pr + 0.5, w, h * hf - GAP), c + d * (r + pr / 2 - 0.25) + V(0, 0, z + h * (zf + hf / 2)), r=rz(a))


def merlon_ring(part, c, r0, r1, z0, z1, n, fill=0.58, a_start=0.0, bevel=0.0):
    for i in range(n):
        a = a_start + TAU * i / n
        half = TAU / n * fill / 2
        ring_piece(part, c, a - half, a + half, r0, r1, z0, z1, bevel=bevel, cuts=1)


def cone_roof(part, c, z0, r0, h, rows=7, flare=1.45, segs=24, lip=0.32):
    """A fairy-tale roof: a flared cone in overlapping rows of slates, from eave radius r0 at z0 up to a point."""
    c = V(c)

    def f(t):
        return r0 * (1 - t) ** flare

    prof = [(0.0, z0 + 0.2), (r0 * 0.7, z0 + 0.2)]
    for i in range(rows):
        t0, t1 = i / rows, (i + 1) / rows
        lp = lip * (1 - 0.5 * t0)
        za, zb = z0 + h * t0, z0 + h * t1
        prof += [(f(t0) + lp, za), (f(t0) + lp, za + 0.22), (f(t1) + 0.01, zb)]
    prof[-1] = (0.0, z0 + h)
    return part.lathe(prof, a=(c.x, c.y, 0), segments=segs)


def cone_r(r0, h, flare, z0, z):
    """The radius of cone_roof's surface (ignoring the slate lips) at height z."""
    t = max(0.0, min(1.0, (z - z0) / h))
    return r0 * (1 - t) ** flare


def finial(part, top, s=1.0, segs=8, simple=False):
    """A gold spire tip: collar, ball, spike. top = where it sits; returns the height of the spike's tip."""
    top = V(top)
    prof = [(0.0, 0.0), (0.7, 0.0), (0.38, 0.5), (0.3, 1.0), (0.76, 1.6), (0.4, 2.3), (0.2, 2.5), (0.38, 2.75),
            (0.12, 3.0), (0.1, 4.7), (0.0, 5.3)]
    if simple:
        prof, segs = [(0.0, 0.0), (0.6, 0.0), (0.8, 1.4), (0.2, 2.4), (0.12, 4.6), (0.0, 5.3)], 6
    part.lathe([(rr * s, zz * s) for rr, zz in prof], a=top, segments=segs)
    return top.z + 5.3 * s


def pennant(cloth, trim, at, direction, length, h, wave=0.35, seed=0):
    """A long swallow-tailed flag flying from a pole at `at` (its top inner corner) along `direction`."""
    d = V(direction).normalized()
    side = d.cross(UP).normalized()
    at = V(at)

    def P(s, t):
        hh = h * (1 - 0.55 * s)
        notch = 0.22 * length * (1 - abs(2 * t - 1)) * s ** 6
        x = s * length - notch
        return at + d * x + UP * (-t * hh - 0.25 * h * s * s) + side * (wave * s * math.sin(s * 7.0 + seed))

    cloth_sheet(cloth, P, side, 0, 1, 0, 1, 8, 2, 0.12)
    cloth_sheet(trim, P, side, 0, 0.08, 0, 1, 1, 2, 0.16)


CROWN = [(-1.0, -0.55), (1.0, -0.55), (1.12, 0.6), (0.55, 0.08), (0.0, 0.78), (-0.55, 0.08), (-1.12, 0.6)]


def banner(cloth, trim, face, xc, ztop, w, length, y=0.3, tail=1.3, swallow=True, wave=0.12, emblem=True, rod=None,
           phase=0.0, nu=6, nv=5):
    """A royal banner hanging on a face: blue cloth, gold border and crown, and a gold rod with ball ends."""
    hw = w / 2

    def bottom(s):
        k = abs(2 * s - 1)
        return -length + (tail * (1 - k) if swallow else tail * k)

    def P(s, t):
        return face.p(xc - hw + w * s, y + wave * math.sin(s * TAU + phase) * (0.35 + 0.65 * t),
                      ztop + bottom(s) * t)

    n = face.n
    cloth_sheet(cloth, P, n, 0, 1, 0, 1, nu, nv, 0.12)
    cloth_sheet(trim, P, n, 0, 0.09, 0, 1, 1, nv, 0.17)
    cloth_sheet(trim, P, n, 0.91, 1, 0, 1, 1, nv, 0.17)
    cloth_sheet(trim, P, n, 0, 1, 0, 0.07, nu, 1, 0.17)
    cloth_sheet(trim, P, n, 0, 1, 0.94, 1, nu, 1, 0.17)
    if emblem:
        k = w * 0.26
        c = P(0.5, 0.3)
        cplate(trim, [(x * k, z * k) for x, z in CROWN], 0.12 + 2 * wave + 0.1, at=c, r=face.R)
        d = c - UP * k * 1.35
        cplate(trim, [(0, -k * 0.45), (k * 0.3, 0), (0, k * 0.45), (-k * 0.3, 0)], 0.12 + 2 * wave + 0.1, at=d,
                   r=face.R)
    if rod is not None:
        a, b = face.p(xc - hw - 0.45, y, ztop + 0.15), face.p(xc + hw + 0.45, y, ztop + 0.15)
        rod.cylinder(0.16, 0.16, a, b, segments=6)
        rod.ball(0.3, a, segments=6, rings=4)
        rod.ball(0.3, b, segments=6, rings=4)


def lantern(iron, light, face, x, z, y=0.0, s=1.0):
    """A wall lantern hanging from an iron bracket at (x, z) on a face (s scales it). light is a Neon part."""
    face.box(iron, (0.7 * s, 0.4, 1.1 * s), (x, y + 0.2, z - 0.2 * s), bevel=0.05)
    stroke(iron, face.p(x, y + 0.2, z + 0.2 * s), face.p(x, y + 1.55 * s, z + 0.2 * s), face.u, 0.2 * s, 0.2 * s)
    stroke(iron, face.p(x, y + 0.2, z - 0.6 * s), face.p(x, y + 1.1 * s, z + 0.2 * s), face.u, 0.14 * s, 0.14 * s)
    c = face.p(x, y + 1.4 * s, z - 1.05 * s)
    iron.lathe([(0.0, 0.0), (0.46 * s, 0.0), (0.46 * s, 0.16 * s), (0.3 * s, 0.26 * s), (0.0, 0.26 * s)],
               a=c - UP * 0.82 * s, segments=8)
    iron.lathe([(0.0, 0.0), (0.55 * s, 0.0), (0.12 * s, 0.5 * s), (0.12 * s, 0.68 * s), (0.0, 0.8 * s)],
               a=c + UP * 0.5 * s, segments=8)
    stroke(iron, c + UP * 1.2 * s, face.p(x, y + 1.4 * s, z + 0.25 * s), face.u, 0.1 * s, 0.1 * s)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        off = V(math.cos(a), math.sin(a), 0) * 0.36 * s
        stroke(iron, c + off - UP * 0.6 * s, c + off + UP * 0.55 * s, off, 0.09 * s, 0.09 * s)
    light.lathe([(0.0, 0.0), (0.27 * s, 0.12 * s), (0.31 * s, 0.55 * s), (0.2 * s, 0.95 * s), (0.0, 1.1 * s)],
                a=c - UP * 0.56 * s, segments=8)


# --------------------------------------------------------------------------------------------------------------------
# Wall-top details shared by the city walls and the castle


def battlement(K, face, x0, x1, zw, y_face, merlon_xs, corbel_xs, slit_every=2, parapet_block=8.0, thick=1.7,
               ledge=1.5, corbel_bevel=0.06, bevel=0.16):
    """Machicolations, a ledge, a parapet and merlons along a wall whose outer face is at local y_face (the face
    frame's y points outwards). zw = wall-walk height."""
    yo = y_face + ledge                      # outer face of the parapet
    cb = K.get("corbel", K["trim"])
    for x in corbel_xs:
        cb.box((1.3, 0.6 + GAP, 1.0 - GAP), face.p(x, y_face + 0.3, zw - 3.35), r=face.R, bevel=corbel_bevel)
        cb.box((1.3, 1.0, 0.95 - GAP), face.p(x, y_face + 0.5, zw - 2.4), r=face.R, bevel=corbel_bevel)
        cb.box((1.3, 1.45, 0.95 - GAP), face.p(x, y_face + 0.72, zw - 1.5), r=face.R, bevel=corbel_bevel)
    face.prism(K["trim"], x0, x1, [(y_face - 0.2, zw - 1.05), (yo + 0.15, zw - 1.05), (yo + 0.15, zw - 0.25),
                                   (yo, zw - 0.05), (y_face - 0.2, zw - 0.05)])
    # The parapet in blocks, then the merlons on it.
    n = max(1, round((x1 - x0) / parapet_block))
    for xa, xb in zip(lin(x0, x1, n), lin(x0, x1, n)[1:]):
        face.span(K["top"], xa + GAP / 2, xb - GAP / 2, yo - thick, yo, zw - 0.05, zw + 2.6, bevel=bevel)
    for i, x in enumerate(merlon_xs):
        face.box(K["top"], (2.4, thick, 2.8), (x, yo - thick / 2, zw + 2.6 + 1.4), bevel=bevel)
        if slit_every and i % slit_every == 0:
            face.box(K["dark"], (0.32, 0.3, 1.5), (x, yo + 0.05, zw + 4.1))
            face.box(K["dark"], (0.9, 0.3, 0.3), (x, yo + 0.05, zw + 4.3))


def arrow_slit(dark, face, x, z, h=2.6, y=0.0):
    face.box(dark, (0.42, 0.5, h), (x, y, z))
    face.box(dark, (1.3, 0.5, 0.42), (x, y, z + h * 0.12))


def frame_path(part, face, pts, y, w=0.45, d=0.45):
    """Square-section stone bars along a path of (x, z) points on a face (window frames, mouldings)."""
    for (xa, za), (xb, zb) in zip(pts, pts[1:]):
        a, b = face.p(xa, y, za), face.p(xb, y, zb)
        ext = (b - a).normalized() * w * 0.5
        stroke(part, a - ext, b + ext, face.n, w, d)


def tower_window(K, face, x, zb, w=1.8, h=3.4, frame_part=None):
    """A small arched window: a dark glazed panel in a raised stone frame with a sill."""
    fp = frame_part or K["quoin"]
    r = w / 2
    zs = zb + h - r
    face.plate(K["dark"], opening_outline(x, w, zb, zb + h, n=4), 0.45, y=0.0)
    path = [(x - r - 0.2, zb)] + arch_pts(x, zs, r + 0.2, 180, 0, 4) + [(x + r + 0.2, zb)]
    frame_path(fp, face, path, 0.2, w=0.42, d=0.55)
    face.span(fp, x - r - 0.65, x + r + 0.65, -0.1, 0.65, zb - 0.55, zb - 0.1)


def tower_door(K, face, x, zb, w=4.0, h=7.4):
    """A shut, arched wooden door with an iron-strapped face in a stone surround."""
    face.plate(K["quoin"], opening_outline(x, w + 1.4, zb, zb + h + 0.7, n=10), 0.6, y=0.15)
    face.plate(K["wood"], opening_outline(x, w, zb, zb + h, n=10), 0.6, y=0.35)
    for zz in (zb + 1.4, zb + h - 2.8):
        face.span(K["iron"], x - w / 2 + 0.2, x + w / 2 - 0.2, 0.55, 0.8, zz, zz + 0.32)
    face.box(K["gold"], (0.3, 0.3, 0.3), (x + w * 0.28, 0.85, zb + h * 0.45), bevel=0.06)


def round_tower(K, c, r, z_body, segs=24, strings=(), slits=(), windows=(), doors=(), course=4.5, taper=0.25):
    """The shaft of a round tower: plinth, grooved body, string courses, slits (angle, z), windows (angle, z),
    doors (angle, z)."""
    c = V(c)
    tower_plinth(K["found"], c, r, segs=segs)
    tower_body(K["body"], c, r, 2.0, z_body, course=course, segs=segs, taper=taper)
    for z in strings:
        rr = r - taper * (z - 2.0) / (z_body - 2.0)
        band(K["trim"], c, rr, z, segs=segs)
    for ang, z in slits:
        rr = r - taper * (z - 2.0) / (z_body - 2.0)
        arrow_slit(K["dark"], at_angle(c, rr, ang), 0, z)
    for ang, z in windows:
        rr = r - taper * (z - 2.0) / (z_body - 2.0)
        tower_window(K, at_angle(c, rr, ang), 0, z)
    for ang, z in doors:
        rr = r - taper * (z - 2.0) / (z_body - 2.0)
        tower_door(K, at_angle(c, rr, ang), 0, z)


def battlement_crown(K, c, r, z, n_corbels, n_merlons, cone_h=None, segs=24, cone_segs=None, rows=7, a_start=0.0):
    """Corbels, a projecting parapet ring and merlons at the top of a round tower (body radius r, top at z), with an
    optional blue cone rising from inside the battlements. Returns the cone's tip height (or the merlon tops)."""
    c = V(c)
    corbel_ring(K["trim"], c, r, z - 2.4, n_corbels)
    revolve(K["trim"], c, [(r - 0.3, z - 0.05), (r + 1.55, z - 0.05), (r + 1.55, z + 0.55), (r - 0.3, z + 0.55)],
            segs=segs)
    revolve(K["top"], c, [(r - 0.6, z + 0.55), (r + 1.45, z + 0.55), (r + 1.45, z + 2.9), (r + 1.3, z + 3.05),
                          (r - 0.45, z + 3.05), (r - 0.6, z + 2.9)], segs=segs)
    merlon_ring(K["top"], c, r - 0.4, r + 1.4, z + 3.05, z + 5.6, n_merlons, a_start=a_start)
    if cone_h is None:
        return z + 5.6
    r0 = r - 0.5
    cone_roof(K["roof"], c, z + 1.2, r0, cone_h, rows=rows, segs=cone_segs or segs)
    revolve(K["gold"], c, [(r0 - 0.2, z + 1.0), (r0 + 0.45, z + 1.0), (r0 + 0.45, z + 1.6), (r0 - 0.2, z + 1.6)],
            segs=cone_segs or segs)
    return z + 1.2 + cone_h


def witch_crown(K, c, r, z, n_corbels, drum_h, cone_h, r_eave=None, segs=24, rows=8, windows=4, win_a=45.0):
    """A corbelled drum carrying a flared, overhanging blue cone (the fairy-tale tower top). Returns the tip height."""
    c = V(c)
    corbel_ring(K["trim"], c, r, z - 2.4, n_corbels, proj=1.0)
    rd = r + 0.8
    revolve(K["trim"], c, [(r - 0.3, z - 0.05), (rd + 0.35, z - 0.05), (rd + 0.35, z + 0.5), (r - 0.3, z + 0.5)],
            segs=segs)
    c.z = 0
    K["body"].lathe([(0.0, z + 0.5), (rd, z + 0.5), (rd, z + drum_h), (0.0, z + drum_h)], a=c, segments=segs)
    band(K["trim"], c, rd, z + drum_h - 0.7, h=0.7, out=0.35, segs=segs)
    for k in range(windows):
        tower_window(K, at_angle(c, rd, win_a + 360 * k / windows), 0, z + 1.6, w=1.5, h=max(1.6, drum_h - 3.8))
    re = r_eave or rd + 2.0
    zr = z + drum_h
    cone_roof(K["roof"], c, zr, re, cone_h, rows=rows, segs=segs)
    revolve(K["gold"], c, [(re - 0.1, zr - 0.15), (re + 0.42, zr - 0.15), (re + 0.42, zr + 0.42),
                           (re - 0.1, zr + 0.42)], segs=segs)
    return zr + cone_h


def spire_top(K, c, z_tip, cone_r0, cone_h, flare=1.45, s=1.0, flag=None):
    """A gold finial where a cone's tip is (sits where the cone is ~0.5 wide); flag = direction for a pennant."""
    c = V(c)
    z_tip_cone = z_tip
    # Find the height where the cone is 0.55 wide so the collar wraps the tip.
    t = 1 - (0.55 * s / cone_r0) ** (1 / flare)
    zb = z_tip_cone - cone_h * (1 - t)
    top = finial(K["gold"], V(c.x, c.y, zb), s=s)
    if flag is not None:
        pennant(K["banner"], K["gold"], V(c.x, c.y, top - 1.6 * s), flag, 6.5 * s, 2.2 * s, seed=c.x)
    return top


# --------------------------------------------------------------------------------------------------------------------
# Kits: the parts a building uses, by role


def city_kit(m, banners=True, roof=True):
    K = {
        "found": m.part("Foundation", GRANITE, "Granite", sharp=35),
        "body": m.part("Stone", LIME, "Limestone", sharp=35),
        "body_alt": m.part("StoneAlt", LIME_ALT, "Limestone", sharp=35),
        "trim": m.part("Trim", TRIM, "Slate", sharp=35),
        "quoin": m.part("Quoins", GRANITE, "Granite", sharp=35),
        "dark": m.part("Openings", SHADOW, "Slate", smooth=False),
        "gold": m.part("Gold", GOLD, "Metal", sharp=35),
        "iron": m.part("Iron", IRON, "Metal", sharp=35),
        "wood": m.part("Wood", WOOD, "WoodPlanks", sharp=35),
    }
    K["top"] = K["body"]
    if roof:
        K["roof"] = m.part("Roof", ROOF, "Slate", sharp=40)
    if banners:
        K["banner"] = m.part("Banners", BANNER, "Fabric", sharp=60)
    return K


def drop_empty(m):
    """Removes parts that ended up with no geometry (glazelib refuses empty meshes)."""
    m.parts = [p for p in m.parts if len(p.bm.verts)]
    return m


# --------------------------------------------------------------------------------------------------------------------
# City walls


WALL_WALK = 18.0


def city_wall_segment():
    m = G.Model("CityWallSegment", "Building", meta={"Role": "Wall", "Tier": "City"})
    K = city_kit(m, roof=False)
    zw = WALL_WALK
    F = Face((0, 0, 0), (0, -1, 0))        # local x = -X, y = outwards (-Y)
    grid = (-20.0, 2.0, 8.0, 4.0)
    masonry([K["body"], K["body_alt"]], F, -20, 20, -4, 4, 2.0, zw, grid, seed=1)
    for xa in (-20, -10, 0, 10):           # battered plinth in four long blocks
        F.prism(K["found"], xa + GAP, xa + 10 - GAP, [(5.4, -3), (5.4, -0.4), (4.25, 1.6), (4.25, 2.05),
                                                       (-4.25, 2.05), (-4.25, 1.6), (-4.9, -0.4), (-4.9, -3)])
    for sgn in (1, -1):                    # string course on both faces, on a course joint
        F.prism(K["trim"], -20, 20, [(sgn * 3.9, 9.7), (sgn * 4.35, 9.7), (sgn * 4.45, 10.0), (sgn * 4.35, 10.3),
                                     (sgn * 3.9, 10.3)])
    xs = [-18 + 4 * i for i in range(10)]
    battlement(K, F, -20, 20, zw, 4.0, xs, xs, parapet_block=8.0)
    # Walkway flagstones and a low curb on the city side.
    for xa in lin(-20, 20, 10)[:-1]:
        F.span(K["found"], xa + GAP, xa + 4 - GAP, -3.0, 3.75, zw - 0.3, zw + 0.3, bevel=0.1)
    for xa in lin(-20, 20, 5)[:-1]:
        F.span(K["body"], xa + GAP, xa + 8 - GAP, -4.2, -3.0, zw, zw + 1.3, bevel=0.12)
    F.prism(K["trim"], -20, 20, [(-4.35, zw + 1.3), (-2.85, zw + 1.3), (-2.85, zw + 1.55), (-3.1, zw + 1.7),
                                 (-4.1, zw + 1.7), (-4.35, zw + 1.55)])
    # A buttress in the middle of the outer face, with a sloped cap.
    for za, zb in ((-1.0, 3.0), (3.0, 7.5), (7.5, 12.0)):
        F.span(K["quoin"], -1.6, 1.6, 3.8, 6.0, za + GAP, zb - GAP, bevel=0.18)
    F.prism(K["trim"], -1.75, 1.75, [(3.8, 11.95), (6.25, 11.95), (6.25, 12.45), (3.8, 14.8)])
    for x in (-10.0, 10.0):
        arrow_slit(K["dark"], F, x, 12.0, y=4.0)
    # A royal banner on the city side, hanging from the walk.
    inner = Face((0, 4, 0), (0, 1, 0))
    banner(K["banner"], K["gold"], inner, 0, zw - 0.6, 4.6, 11.0, y=0.3, rod=K["gold"])
    for x in (-2.4, 2.4):
        inner.box(K["iron"], (0.3, 0.5, 0.8), (x * 1.25, 0.2, zw - 0.5))

    F.collider(m, -20, 20, -4, 4, -3, zw)
    F.collider(m, -20, 20, 4, 5.4, -3, 0)
    F.collider(m, -20, 20, 3.9, 5.5, zw, zw + 5.4)
    F.collider(m, -20, 20, -4.3, -2.9, zw, zw + 1.7)
    F.collider(m, -1.6, 1.6, 4, 6.2, -3, 13)
    return drop_empty(m)


def city_wall_tower():
    m = G.Model("CityWallTower", "Building", meta={"Role": "Tower", "Tier": "City"})
    K = city_kit(m)
    c = V(0, 0, 0)
    r = 8.0
    z_body = 28.6
    round_tower(K, c, r, z_body, strings=(9.7, WALL_WALK - 0.3),
                slits=[(45, 5.0), (135, 5.0), (225, 5.0), (315, 5.0), (0, 12.5), (90, 12.5), (180, 12.5),
                       (270, 12.5)],
                windows=[(180, 20.0), (270, 20.0), (225, 13.0)],
                doors=[(0, WALL_WALK + 0.3), (90, WALL_WALK + 0.3)], taper=0.2)
    top = battlement_crown(K, c, r - 0.2, z_body, 18, 12, cone_h=19.0, rows=7, a_start=math.radians(15))
    spire_top(K, c, top, r - 0.7, 19.0, s=0.85, flag=(-1, -1, 0))
    for ang in (45, 225):
        f = at_angle(c, r - 0.05, ang)
        banner(K["banner"], K["gold"], f, 0, z_body - 2.7, 3.6, 10.0, y=0.25, rod=K["gold"], phase=ang)
    octagon_collider(m, c, r + 0.3, -3, z_body + 0.5)
    octagon_collider(m, c, r + 1.4, z_body + 0.5, z_body + 5.6)
    octagon_collider(m, c, 4.5, z_body + 5.6, top - 6)
    return drop_empty(m)


def gatehouse(K, m, oy, hd, hw, pw, pz, zw, tr, tx, ty, t_body, string_z, walk, crown, bat, crest_s, seed=3):
    """A gatehouse centred on (0, oy): a block 2*hw wide and 2*hd deep with an arched passage pw wide (apex pz)
    through it along Y, battlements at zw, and two round towers (radius tr at x = +-tx, y = oy + ty) with
    fairy-tale roofs (crown = (drum height, cone height)). The passage stays open; colliders go round it."""
    spring = pz - pw / 2
    F = Face((0, oy, 0), (0, 1, 0))          # local x = +X, y = +Y (the front)
    grid = (0.0, 2.0, 8.0, 4.0)
    holed_wall([K["body"], K["body_alt"]], F, -hw, hw, -hd, hd, 2.0, zw, [(0, pw, 2.0, pz)], grid, seed=seed)
    for s in (-1, 1):                        # plinth under the two piers
        F.prism(K["found"], s * pw / 2, s * hw, [(hd + 1.4, -3), (hd + 1.4, -0.4), (hd + 0.25, 1.6), (hd + 0.25, 2.05),
                                                 (-hd - 0.25, 2.05), (-hd - 0.25, 1.6), (-hd - 1.4, -0.4),
                                                 (-hd - 1.4, -3)])
    # Arch rings, quoins and a string course on both faces.
    for fy in (1, -1):
        fF = Face((0, oy + hd * fy, 0), (0, fy, 0))
        voussoirs(K["quoin"], fF, 0, spring, pw / 2, pw / 2 + 2.2, -0.2, 0.6, n=11, key=(K["trim"], 0.9))
        jambs(K["quoin"], fF, 0, pw, 0.3, spring, -0.2, 0.45)
        for s in (-1, 1):
            fF.prism(K["trim"], s * (pw / 2 + 2.0), s * hw, [(-0.2, string_z), (0.45, string_z), (0.55, string_z + 0.3),
                                                             (0.45, string_z + 0.6), (-0.2, string_z + 0.6)])
    # Ribs across the passage vault, the raised portcullis and the open gates.
    for yr in (-0.58, 0.43):
        rib = Face((0, oy + hd * yr, 0), (0, 1, 0))
        for k in range(6):
            arc_stone(K["trim"], rib, 0, spring, 30 * k, 30 * (k + 1), pw / 2 - 0.45, pw / 2 + 0.1, -0.45, 0.45,
                      bevel=0.0, cuts=1)
    portcullis(K, Face((0, oy + hd - 1.4, 0), (0, 1, 0)), pw, spring, bottom=spring + pw * 0.255)
    gate_doors(K, pw, spring + 0.2, y_hinge=oy + hd - 2.3, length=pw / 2 - 0.4)
    nx, ny = max(2, round(pw / 4.5)), max(2, round(2 * hd / 4))
    for xa, xb in zip(lin(-pw / 2, pw / 2, nx), lin(-pw / 2, pw / 2, nx)[1:]):
        for ya, yb in zip(lin(oy - hd, oy + hd, ny), lin(oy - hd, oy + hd, ny)[1:]):
            bbox(K["found"], (xa + GAP, ya + GAP, -0.2), (xb - GAP, yb - GAP, 0.3), bevel=0.1)
    # Battlements front and back, walkway slabs, and the royal crest over the keystone.
    n = int((2 * bat - 2) // 4) + 1
    xs = [-(n - 1) * 2 + 4 * i for i in range(n)]
    for fy in (1, -1):
        fF = Face((0, oy + hd * fy, 0), (0, fy, 0))
        battlement(K, fF, -bat, bat, zw, 0.0, xs, [x for x in xs if abs(x) > 2.5], parapet_block=6.5)
    for xa, xb in zip(lin(-bat, bat, 6), lin(-bat, bat, 6)[1:]):
        F.span(K["found"], xa + GAP, xb - GAP, -hd + 1.8, hd - 1.8, zw - 0.3, zw + 0.3, bevel=0.1)
    crest(K, Face((0, oy + hd + 0.75, 0), (0, 1, 0)), 0, pz + 3.1 + crest_s * 0.62, crest_s)
    # Twin towers.
    for s in (-1, 1):
        c = V(tx * s, oy + ty, 0)
        round_tower(K, c, tr, t_body, strings=(string_z, walk - 0.3),
                    slits=[(90 - 40 * s, 6.0), (90 - 70 * s, 13.0), (90 - 115 * s, 6.0), (90 - 40 * s, walk + 4)],
                    windows=[(90 - 45 * s, t_body - 9.0), (90 - 135 * s, t_body - 12.0)],
                    doors=[(90 - 90 * s, walk + 0.3)], taper=0.2)
        tip = witch_crown(K, c, tr - 0.2, t_body, 18, crown[0], crown[1], segs=24, windows=4, win_a=90)
        spire_top(K, c, tip, tr + 0.6 + 2.0, crown[1], s=0.9, flag=(s, 0.3, 0))
        banner(K["banner"], K["gold"], at_angle(c, tr - 0.15, 90), 0, zw + 2.5, 4.2, 13.0, y=0.25, rod=K["gold"],
               phase=s)
        lantern(K["iron"], K["light"], at_angle(c, tr - 0.05, 90 + 38 * s), 0, 9.5, s=1.5)
        octagon_collider(m, c, tr, -3, t_body)
        octagon_collider(m, c, tr + 0.9, t_body, t_body + crown[0])
        octagon_collider(m, c, tr * 0.65, t_body + crown[0], t_body + crown[0] + crown[1] * 0.5)
    # Colliders: the piers either side of the passage, the block over it, parapets and paving.
    for s in (-1, 1):
        box_collider(m, (min(s * pw / 2, s * hw), oy - hd - 0.5, -3), (max(s * pw / 2, s * hw), oy + hd + 0.5, zw))
    box_collider(m, (-pw / 2, oy - hd - 0.5, pz), (pw / 2, oy + hd + 0.5, zw))
    for fy in (1, -1):
        y0, y1 = oy + hd * fy, oy + (hd + 1.7) * fy
        box_collider(m, (-bat, min(y0, y1), zw), (bat, max(y0, y1), zw + 5.4))
    box_collider(m, (-pw / 2, oy - hd, -0.2), (pw / 2, oy + hd, 0.3))


def city_gatehouse():
    m = G.Model("CityGatehouse", "Building", meta={"Role": "Gate", "Tier": "City"})
    K = city_kit(m)
    K["light"] = m.part("Lanterns", FLAME, "Neon", glow={"range": 22, "brightness": 1.6})
    gatehouse(K, m, oy=0.0, hd=6.0, hw=20.0, pw=18.0, pz=22.0, zw=30.0, tr=7.5, tx=16.8, ty=1.0, t_body=36.0,
              string_z=9.7, walk=WALL_WALK, crown=(4.2, 19.0), bat=13.0, crest_s=2.3)
    return drop_empty(m)


def portcullis(K, face, w, spring, bottom):
    """A raised iron portcullis: only its spiked bottom shows under the arch."""
    hw = w / 2 - 0.6
    top = spring + w / 2 + 0.6
    n = int(round(2 * hw / 1.6))
    for x in lin(-hw, hw, n):
        if abs(x) > hw + 1e-3:
            continue
        zc = spring + math.sqrt(max(0.0, (w / 2) ** 2 - x * x))
        if zc < bottom + 0.2:
            continue
        face.span(K["iron"], x - 0.22, x + 0.22, -0.22, 0.22, bottom, min(top, zc + 0.8))
        K["iron"].cylinder(0.3, 0.0, face.p(x, 0, bottom + 0.05), face.p(x, 0, bottom - 1.1), segments=4)
    for z in (bottom + 0.6, bottom + 2.4):
        half = math.sqrt(max(0.0, (w / 2) ** 2 - (z - spring) ** 2))
        if half > 0.5:
            face.span(K["iron"], -half, half, -0.3, 0.3, z - 0.22, z + 0.22)


def gate_doors(K, w, height, y_hinge, length, z0=0.3, thick=0.8):
    """Two plank gate leaves swung open flat against the passage walls (hinged at y_hinge, opening toward -Y)."""
    hw = w / 2
    for s in (-1, 1):
        f = Face((s * (hw - thick / 2 - 0.05), y_hinge, 0), (-s, 0, 0))
        sgn = 1 if s == -1 else -1                            # local x runs along -Y on both sides
        n = max(2, round(length / 1.6))
        for xa, xb in zip(lin(0, length, n), lin(0, length, n)[1:]):  # planks with a slightly ragged top
            f.span(K["wood"], sgn * (xa + GAP), sgn * (xb - GAP), -thick / 2, thick / 2, z0,
                   z0 + height - 0.25 * ((xa * 7.3) % 1.0), bevel=0.08)
        for zz in (z0 + 1.6, z0 + height * 0.5, z0 + height - 1.8):
            f.span(K["iron"], 0.2 * sgn, sgn * (length - 0.2), -thick / 2 - 0.12, thick / 2 + 0.12, zz, zz + 0.45)
            for xx in lin(0.8, length - 0.8, max(1, round(length / 2.2))):
                f.box(K["iron"], (0.3, thick + 0.4, 0.3), (sgn * xx, 0, zz + 0.22))
        f.box(K["gold"], (0.7, thick + 0.6, 0.7), (sgn * (length - 1.0), 0, z0 + height * 0.42), bevel=0.12)


def crest(K, face, x, z, s):
    """The royal crest: a gold shield with a raised crown, over gates and doors."""
    shield = [(-1.0, 0.9), (1.0, 0.9), (1.0, 0.0), (0.75, -0.6), (0.0, -1.1), (-0.75, -0.6), (-1.0, 0.0)]
    face.plate(K["gold"], [(x + px * s, z + pz * s) for px, pz in shield], 0.35, y=0.15)
    face.plate(K["banner"], [(x + px * s * 0.78, z + pz * s * 0.78 + 0.02 * s) for px, pz in shield], 0.35, y=0.3)
    face.plate(K["gold"], [(x + px * s * 0.42, z + pz * s * 0.42 + 0.05 * s) for px, pz in CROWN], 0.35, y=0.45)


# --------------------------------------------------------------------------------------------------------------------
# Castle pieces: stained glass, interiors, balconies


def bb(part, x0, x1, y0, y1, z0, z1, bevel=0.0):
    """A box from two corner coordinates in any order."""
    return bbox(part, (min(x0, x1), min(y0, y1), min(z0, z1)), (max(x0, x1), max(y0, y1), max(z0, z1)), bevel=bevel)


def fx(face, p):
    """The face-local x of a world point."""
    return (V(p) - face.o).dot(face.u)


def circle_corner(xc, zc, r, sx, sz, n=6):
    """The stone filling one corner of the square round a circular opening (sx, sz = which corner)."""
    a_side = 0.0 if sx > 0 else 180.0
    a_top = 90.0 if sz > 0 else 270.0
    if a_side == 0.0 and a_top == 270.0:
        a_side = 360.0
    return [(xc + sx * r, zc)] + arch_pts(xc, zc, r, a_side, a_top, n)[1:-1] + [(xc, zc + sz * r),
                                                                            (xc + sx * r, zc + sz * r)]


def stained_window(GL, face, xc, w, zb, zt, y=0.0, row_h=2.6, seed=0):
    """Stained glass filling an arched opening: panes in three colours in lead cames, with a glowing jewel in the
    arch and a medallion half way up. GL = dict(blue, red, gold, glow, lead)."""
    r = w / 2
    zs = zt - r
    cols = 3
    cw = w / cols
    nrows = max(2, round((zs - zb) / row_h))
    rh = (zs - zb) / nrows
    mid = nrows // 2
    for i in range(cols):
        for j in range(nrows):
            if i == 1:
                key = "gold" if j % 2 == 0 else "red"
            else:
                key = "red" if (j + seed) % 3 == 1 else "blue"
            face.span(GL[key], xc - r + i * cw, xc - r + (i + 1) * cw, y - 0.12, y + 0.12, zb + j * rh,
                      zb + (j + 1) * rh)
    face.plate(GL["gold"], arch_pts(xc, zs, r, 0, 180, 10), 0.24, y=y)
    k = min(cw * 0.42, rh * 0.42)
    zm = zb + (mid + 0.5) * rh
    face.plate(GL["glow"], [(xc, zm - k), (xc + k, zm), (xc, zm + k), (xc - k, zm)], 0.36, y=y)
    face.plate(GL["glow"], [(xc, zs + r * 0.2), (xc + r * 0.26, zs + r * 0.48), (xc, zs + r * 0.76),
                            (xc - r * 0.26, zs + r * 0.48)], 0.36, y=y)
    lead = GL["lead"]
    for i in range(1, cols):
        x = xc - r + i * cw
        face.span(lead, x - 0.09, x + 0.09, y - 0.2, y + 0.2, zb, zs)
    for j in range(1, nrows + 1):
        z = zb + j * rh
        face.span(lead, xc - r, xc + r, y - 0.2, y + 0.2, z - 0.09, z + 0.09)
    frame_path(lead, face, arch_pts(xc, zs, r * 0.55, 0, 180, 6), y, w=0.16, d=0.4)


def rose_window(GL, face, xc, zc, r, y=0.0, n=12):
    """A round stained-glass window: red and blue petals round a gold ring and a glowing heart."""
    ri = r * 0.42
    for k in range(n):
        a0, a1 = TAU * k / n, TAU * (k + 1) / n
        pts = [(xc + ri * math.cos(a0), zc + ri * math.sin(a0)), (xc + r * math.cos(a0), zc + r * math.sin(a0)),
               (xc + r * math.cos(a1), zc + r * math.sin(a1)), (xc + ri * math.cos(a1), zc + ri * math.sin(a1))]
        face.plate(GL["red"] if k % 2 else GL["blue"], pts, 0.24, y=y)
    face.plate(GL["gold"], [(xc + ri * math.cos(a), zc + ri * math.sin(a)) for a in [TAU * k / n for k in range(n)]],
               0.24, y=y)
    face.plate(GL["glow"], [(xc + ri * 0.45 * math.cos(a), zc + ri * 0.45 * math.sin(a))
                            for a in [TAU * k / 8 for k in range(8)]], 0.4, y=y)
    lead = GL["lead"]
    for k in range(n):
        a = TAU * k / n
        stroke(lead, face.p(xc + ri * math.cos(a), y, zc + ri * math.sin(a)),
               face.p(xc + r * math.cos(a), y, zc + r * math.sin(a)), face.n, 0.16, 0.42)
    for rr in (ri, r * 0.72):
        frame_path(lead, face, [(xc + rr * math.cos(a), zc + rr * math.sin(a)) for a in lin(0, TAU, n)], y, w=0.16,
                   d=0.42)


def arched_leaf(K, face, sgn, r, zb, spring, thick=0.6):
    """One leaf of an arched double door, swung open: hinge at the face origin, the leaf running along local x
    (sgn = which way), its top following the arch it closes (radius r, springing at `spring`)."""
    pts = [(0.0, zb), (sgn * r, zb)] + [(sgn * xx, spring + math.sqrt(max(0.0, r * r - (r - xx) ** 2)))
                                       for xx in lin(r, 0.0, 8)]
    face.plate(K["wood"], pts, thick)
    for zz in (zb + 1.5, zb + (spring - zb) * 0.5, spring - 0.6):
        face.span(K["iron"], sgn * 0.25, sgn * (r - 0.25), -thick / 2 - 0.1, thick / 2 + 0.1, zz, zz + 0.4)
    for yy in (-1, 1):
        face.box(K["gold"], (0.7, 0.3, 0.7), (sgn * (r - 0.9), yy * (thick / 2 + 0.1), zb + 6.5), bevel=0.1)


def tower_balcony(K, c, r, z, a0, a1, depth=2.4, door=True):
    """A half-round balcony on a tower (angles in degrees): corbels, a stone floor, a gold balustrade and a
    glazed door behind it."""
    c = V(c)
    ar0, ar1 = math.radians(a0), math.radians(a1)
    revolve(K["trim"], c, [(r - 0.6, z - 0.7), (r + depth, z - 0.7), (r + depth + 0.2, z - 0.35), (r + depth, z),
                           (r - 0.6, z)], segs=14, a0=ar0, a1=ar1)
    for a in lin(a0 + 12, a1 - 12, 4):
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        for k, pr in enumerate((0.8, 1.6, depth - 0.2)):
            top = z - 0.7 - 0.8 * (2 - k)
            K["trim"].box((pr + 0.4, 0.9, 0.8 - GAP), c + d * (r + pr / 2 - 0.2) + V(0, 0, top - 0.4), r=rz(a))
    rr = r + depth - 0.3
    gold = K["gold"]
    for zz, th in ((z + 0.15, 0.3), (z + 2.1, 0.32)):
        revolve(gold, c, [(rr - th / 2, zz), (rr + th / 2, zz), (rr + th / 2, zz + th), (rr - th / 2, zz + th)],
                segs=14, a0=ar0, a1=ar1)
    n = max(4, int(rr * (ar1 - ar0) / 0.75))
    for a in lin(ar0, ar1, n):
        p = c + V(math.cos(a) * rr, math.sin(a) * rr, 0)
        gold.box((0.26, 0.26, 1.8), V(p.x, p.y, z + 1.2), r=rz(math.degrees(a)))
    for a in (ar0, ar1):                     # end rails back to the wall
        d = V(math.cos(a), math.sin(a), 0)
        stroke(gold, c + d * (r - 0.2) + V(0, 0, z + 2.26), c + d * rr + V(0, 0, z + 2.26), UP, 0.3, 0.3)
    if door:
        am = (a0 + a1) / 2
        f = at_angle(c, r, am)
        f.plate(K["quoin"], opening_outline(0, 3.4, z, z + 5.4, n=8), 0.7, y=0.1)
        f.plate(K["glass"], opening_outline(0, 2.4, z, z + 4.8, n=8), 0.7, y=0.25)
        f.span(K["gold"], -0.06, 0.06, 0.55, 0.7, z, z + 4.2)


def pillar(marble, gold, c, z0, z_cap, r=1.0):
    """A marble column: square plinth, moulded base, shaft with a gold band, gold capital and abacus."""
    c = V(c)
    a = V(c.x, c.y, 0)
    marble.box((2.9, 2.9, 0.8), V(c.x, c.y, z0 + 0.4), bevel=0.12)
    marble.lathe([(0.0, z0 + 0.8), (1.3, z0 + 0.8), (1.3, z0 + 1.05), (1.12, z0 + 1.25), (1.2, z0 + 1.45),
                  (r, z0 + 1.7), (r * 0.93, z_cap - 1.6), (0.0, z_cap - 1.6)], a=a, segments=12)
    gold.lathe([(0.0, z0 + 2.0), (r + 0.12, z0 + 2.0), (r + 0.12, z0 + 2.35), (0.0, z0 + 2.35)], a=a, segments=12)
    gold.lathe([(0.0, z_cap - 1.7), (r + 0.1, z_cap - 1.5), (r * 0.95, z_cap - 1.35), (r * 1.35, z_cap - 0.55),
                (1.45, z_cap - 0.5), (0.0, z_cap - 0.5)], a=a, segments=12)
    gold.box((3.0, 3.0, 0.5), V(c.x, c.y, z_cap - 0.25), bevel=0.1)


def chandelier(gold, iron, wax, flames, c, z, top, r=3.2):
    """A gold ring chandelier with eight candles (and four on an upper ring), hung by chains from `top`."""
    c = V(c.x, c.y, z)
    gold.torus(r, 0.22, c, segments=20, sides=5)
    gold.torus(r * 0.5, 0.18, c + UP * 1.7, segments=12, sides=5)
    gold.lathe([(0.0, -1.9), (0.3, -1.6), (0.55, -0.8), (0.42, 0.0), (0.26, 0.3), (0.24, 2.9), (0.5, 3.2),
                (0.0, 3.5)], a=c, segments=8)
    for k in range(8):
        a = TAU * k / 8
        d = V(math.cos(a), math.sin(a), 0)
        stroke(gold, c + d * 0.4 + UP * 0.1, c + d * (r - 0.1), UP, 0.16, 0.16)
        p = c + d * r + UP * 0.2
        gold.lathe([(0.0, 0.0), (0.3, 0.0), (0.42, 0.3), (0.0, 0.36)], a=p, segments=6)
        wax.cylinder(0.15, 0.15, p + UP * 0.3, p + UP * 1.25, segments=6)
        flames.horn(p + UP * 1.2, (0, 0, 1), 0.75, 0.2, segments=6, steps=3)
    for k in range(4):
        a = TAU * k / 4 + TAU / 8
        d = V(math.cos(a), math.sin(a), 0)
        p = c + d * r * 0.5 + UP * 1.9
        gold.lathe([(0.0, 0.0), (0.26, 0.0), (0.36, 0.26), (0.0, 0.3)], a=p, segments=6)
        wax.cylinder(0.13, 0.13, p + UP * 0.25, p + UP * 1.0, segments=6)
        flames.horn(p + UP * 0.95, (0, 0, 1), 0.6, 0.17, segments=6, steps=3)
    hook = c + UP * 5.0
    for k in range(4):
        a = TAU * k / 4
        d = V(math.cos(a), math.sin(a), 0)
        stroke(iron, c + d * r + UP * 0.2, hook, UP.cross(d), 0.1, 0.1)
    stroke(iron, hook, V(c.x, c.y, top), V(1, 0, 0), 0.16, 0.16)
    gold.ball(0.35, hook, segments=8, rings=5)


def brazier(gold, flames, p, h=2.6, bowl=1.1):
    """A gold tripod brazier with a fire."""
    p = V(p)
    gold.lathe([(0.0, 0.0), (0.7, 0.0), (0.7, 0.2), (0.25, 0.4), (0.18, h - 0.4), (0.4, h - 0.3), (bowl, h + 0.3),
                (bowl + 0.1, h + 0.55), (bowl - 0.1, h + 0.55), (0.0, h + 0.35)], a=p, segments=12)
    for k in range(3):
        a = TAU * k / 3
        d = V(math.cos(a), math.sin(a), 0)
        foot = p + d * 0.95 + V(0, 0, 0.15)
        gold.cylinder(0.11, 0.11, p + V(0, 0, h - 0.1) + d * 0.35, foot, segments=5)
        gold.ball(0.2, foot, segments=6, rings=4)
    fc = p + V(0, 0, h + 0.35)
    flames.horn(fc, (0, 0, 1), 1.6, bowl * 0.62, curve=(0.1, 0, 0), segments=7, steps=4)
    for k in range(5):
        a = TAU * k / 5 + 0.4
        d = V(math.cos(a), math.sin(a), 0)
        flames.horn(fc + d * bowl * 0.45, d * 0.3 + V(0, 0, 1), 0.9, bowl * 0.28, curve=-d * 0.15, segments=5,
                    steps=3)


def throne(P, c, q=1.25):
    """The golden throne, facing +Y, standing on the dais at c (q scales it)."""
    c = V(c)
    gold, red, marble, gems = P["ThroneGold"], P["Carpet"], P["Marble"], P["Gems"]

    def S(dx, dy, dz):
        return c + V(dx, dy, dz) * q

    def box(part, x0, x1, y0, y1, z0, z1, bevel):
        bb(part, c.x + x0 * q, c.x + x1 * q, c.y + y0 * q, c.y + y1 * q, c.z + z0 * q, c.z + z1 * q, bevel=bevel * q)

    box(marble, -3.6, 3.6, -3.0, 2.6, 0.0, 0.5, 0.12)
    box(gold, -2.6, 2.6, -2.0, 1.8, 0.5, 2.1, 0.22)
    box(red, -2.15, 2.15, -1.7, 1.6, 2.1, 2.65, 0.22)
    back = [(-2.6, 0.0), (2.6, 0.0), (2.6, 7.4), (1.8, 8.5), (1.0, 8.3), (0.0, 10.2), (-1.0, 8.3), (-1.8, 8.5),
            (-2.6, 7.4)]
    bf = Face(S(0, -2.45, 2.1), (0, 1, 0))
    bf.plate(gold, [(px * q, pz * q) for px, pz in back], 1.0 * q)
    bf.plate(red, [(px * 0.74 * q, (0.6 + pz * 0.82) * q) for px, pz in back], 0.3 * q, y=0.55 * q)
    bf.plate(gold, [(px * 0.45 * q, (7.2 + pz * 0.45) * q) for px, pz in CROWN], 0.4 * q, y=0.7 * q)
    gems.gem(0.38 * q, bf.p(0, 0.85 * q, 7.25 * q), r=frame(V(0, 1, 0), UP), facets=6, height=0.8)
    gems.gem(0.3 * q, S(0, 1.85, 1.3), r=frame(V(0, 1, 0), UP), facets=6, height=0.8)
    for s in (-1, 1):
        box(gold, s * 2.15, s * 3.0, -2.0, 1.6, 2.1, 3.5, 0.15)
        gold.ball(0.55 * q, S(s * 2.58, 1.75, 3.6), segments=10, rings=6)
        gold.ball(0.45 * q, S(s * 2.2, 1.6, 0.75), segments=8, rings=5)
        gold.cylinder(0.36 * q, 0.36 * q, S(s * 2.6, -2.45, 2.0), S(s * 2.6, -2.45, 10.0), segments=8)
        gold.lathe([(rr * q, t * q) for rr, t in ((0.0, 0.0), (0.5, 0.0), (0.62, 0.35), (0.3, 0.8), (0.4, 1.0),
                                                  (0.0, 1.6))], a=S(s * 2.6, -2.45, 10.0), segments=8)
        gems.gem(0.26 * q, S(s * 2.58, 2.25, 3.6), r=frame(V(0, 1, 0), UP), facets=6, height=0.8)


# --------------------------------------------------------------------------------------------------------------------
# The King's Castle

CZW = 22.0                                   # wall-walk height of the curtain walls
HALL_X = 16.0                                # the throne room's inner half width
HALL_Y0, HALL_Y1 = -50.0, -4.0               # its back and front inner faces
FLOOR = 3.0                                  # the keep's floor height
CEIL = 34.0
PILLAR_Y = (-10.0, -18.0, -26.0, -34.0, -42.0)
WIN_Y = (-14.0, -22.0, -30.0, -44.0)
BUTT_Y = (-10.0, -18.0, -26.0, -34.0)
DAIS_Y = -37.9                               # front edge of the dais
THRONE = V(0, -46.0, 5.4)


def castle_parts(m):
    P = {}

    def add(name, color, material, **kw):
        P[name] = m.part(name, color, material, **kw)

    add("Foundation", GRANITE, "Granite", sharp=35)
    add("Walls", LIME, "Limestone", sharp=35)
    add("WallsAlt", LIME_ALT, "Limestone", sharp=35)
    add("Battlements", LIME, "Limestone", sharp=35)
    add("Towers", LIME, "Limestone", sharp=35)
    add("Gatehouse", LIME, "Limestone", sharp=35)
    add("Keep", LIME, "Limestone", sharp=35)
    add("KeepAlt", LIME_ALT, "Limestone", sharp=35)
    add("KeepTowers", LIME, "Limestone", sharp=35)
    add("Quoins", GRANITE, "Granite", sharp=35)
    add("KeepQuoins", GRANITE, "Granite", sharp=35)
    add("Paving", GRANITE, "Granite", sharp=35)
    add("Courtyard", (168, 163, 154), "Cobblestone", sharp=35)
    add("Trim", TRIM, "Slate", sharp=35)
    add("TowerTrim", TRIM, "Slate", sharp=35)
    add("KeepTrim", TRIM, "Slate", sharp=35)
    add("Corbels", TRIM, "Slate", sharp=35)
    add("Openings", SHADOW, "Slate", smooth=False)
    add("Roofs", ROOF, "Slate", sharp=40)
    add("KeepTowerRoofs", ROOF, "Slate", sharp=40)
    add("KeepRoof", ROOF, "Slate", sharp=40)
    add("Gold", GOLD, "Metal", sharp=35)
    add("KeepGold", GOLD, "Metal", sharp=35)
    add("GoldInterior", GOLD, "Metal", sharp=35)
    add("ThroneGold", GOLD, "Metal", sharp=35)
    add("Banners", BANNER, "Fabric", sharp=60)
    add("BannersInterior", BANNER, "Fabric", sharp=60)
    add("Iron", IRON, "Metal", sharp=35)
    add("Wood", WOOD, "WoodPlanks", sharp=35)
    add("Lawn", (104, 168, 74), "Grass", sharp=35)
    add("Hedges", (58, 116, 56), "LeafyGrass", sharp=50)
    add("Marble", MARBLE, "Marble", sharp=35)
    add("MarbleAlt", MARBLE_ALT, "Marble", sharp=35)
    add("Carpet", CARPET, "Carpet", sharp=35)
    add("Ceiling", ROOF_DARK, "SmoothPlastic", sharp=35)
    add("GlassBlue", (64, 104, 214), "Glass", smooth=False, transparency=0.25)
    add("GlassRed", (204, 52, 66), "Glass", smooth=False, transparency=0.25)
    add("GlassGold", (244, 192, 82), "Glass", smooth=False, transparency=0.25)
    add("GlassGlow", (255, 238, 176), "Neon", smooth=False)
    add("Gems", (230, 40, 70), "Neon", smooth=False)
    for nm in ("ChandelierA", "ChandelierB", "ChandelierC"):
        add(nm, FLAME, "Neon", smooth=False, glow={"range": 30, "brightness": 1.6})
    add("ThroneFlames", FLAME, "Neon", smooth=False, glow={"range": 24, "brightness": 1.8})
    add("CourtFlames", FLAME, "Neon", smooth=False, glow={"range": 26, "brightness": 1.6})
    add("GateLanterns", FLAME, "Neon", smooth=False, glow={"range": 24, "brightness": 1.5})
    return P


def ckit(P, **over):
    K = dict(found=P["Foundation"], body=P["Walls"], body_alt=P["WallsAlt"], top=P["Battlements"], trim=P["Trim"],
             corbel=P["Corbels"], quoin=P["Quoins"], dark=P["Openings"], roof=P["Roofs"], gold=P["Gold"],
             banner=P["Banners"], iron=P["Iron"], wood=P["Wood"], light=P["GateLanterns"], glass=P["GlassBlue"])
    K.update(over)
    return K


def glass_kit(P):
    return dict(blue=P["GlassBlue"], red=P["GlassRed"], gold=P["GlassGold"], glow=P["GlassGlow"], lead=P["Iron"])


PLINTH8 = [(5.6, -3), (5.6, -0.4), (4.3, 1.6), (4.3, 2.05), (-4.3, 2.05), (-4.3, 1.6), (-5.0, -0.4), (-5.0, -3)]


def castle_curtain(m, P):
    K = ckit(P)
    walls = [
        (Face((0, -60, 0), (0, -1, 0)), -70.0, 70.0, (-46, -23, 23, 46)),   # back
        (Face((70, -2, 0), (1, 0, 0)), -58.0, 58.0, (-29, 0, 29)),         # right side
        (Face((-70, -2, 0), (-1, 0, 0)), -58.0, 58.0, (-29, 0, 29)),       # left side
        (Face((45, 56, 0), (0, 1, 0)), -25.0, 25.0, (0,)),                 # front, right of the gate
        (Face((-45, 56, 0), (0, 1, 0)), -25.0, 25.0, (0,)),                # front, left of the gate
    ]
    for i, (F, x0, x1, butts) in enumerate(walls):
        masonry([K["body"], K["body_alt"]], F, x0, x1, -4, 4, 2.0, CZW, (x0, 2.0, 10.0, 5.0), seed=20 + i)
        n = max(1, round((x1 - x0) / 12))
        for xa, xb in zip(lin(x0, x1, n), lin(x0, x1, n)[1:]):
            F.prism(K["found"], xa + GAP, xb - GAP, PLINTH8)
        for sg in (1, -1):
            F.prism(K["trim"], x0, x1, [(sg * 3.9, 11.7), (sg * 4.35, 11.7), (sg * 4.45, 12.0), (sg * 4.35, 12.3),
                                        (sg * 3.9, 12.3)])
        nm = int((x1 - x0 - 6) // 4) + 1
        xs = [(x0 + x1) / 2 - (nm - 1) * 2 + 4 * k for k in range(nm)]
        battlement(K, F, x0, x1, CZW, 4.0, xs, xs, slit_every=4, parapet_block=10.0, corbel_bevel=0.0, bevel=0.0)
        nslab = max(1, round((x1 - x0) / 8))
        for xa, xb in zip(lin(x0, x1, nslab), lin(x0, x1, nslab)[1:]):
            F.span(P["Paving"], xa + GAP, xb - GAP, -4.0, 3.75, CZW - 0.3, CZW + 0.25)
        for bx in butts:
            for za, zb in ((-1.0, 4.5), (4.5, 10.0), (10.0, 15.5)):
                F.span(K["quoin"], bx - 1.8, bx + 1.8, 3.8, 6.4, za + GAP, zb - GAP, bevel=0.2)
            F.prism(K["trim"], bx - 1.95, bx + 1.95, [(3.8, 15.45), (6.65, 15.45), (6.65, 16.0), (3.8, 18.6)])
        for k in range(int((x1 - x0) // 14)):
            x = x0 + 7 + 14 * k
            if all(abs(x - bx) > 4 for bx in butts) and x1 - x > 8 and x - x0 > 8:
                arrow_slit(K["dark"], F, x, 15.5, y=4.0)
        F.collider(m, x0, x1, -4, 4, -3, CZW)
        F.collider(m, x0, x1, 4, 5.6, -3, 0)
        F.collider(m, x0, x1, 3.9, 5.5, CZW, CZW + 5.4)
    # Corner towers, with doors to the wall walks and banners on the two at the front.
    KT = ckit(P, body=P["Towers"], top=P["Towers"], trim=P["TowerTrim"])
    corners = [((70, -60), (180, 90), -45), ((-70, -60), (0, 90), -135), ((70, 56), (180, 270), 45),
               ((-70, 56), (0, 270), 135)]
    for (cx, cy), doors, out_a in corners:
        c = V(cx, cy, 0)
        round_tower(KT, c, 9.5, 34.0, strings=(CZW - 0.3,),
                    slits=[(out_a - 35, 7.0), (out_a + 35, 7.0), (out_a, 15.0), (out_a - 90, 15.0),
                           (out_a + 90, 15.0)],
                    windows=[(out_a, 26.5), (out_a + 180, 26.5), (out_a - 70, 26.5)],
                    doors=[(a, CZW + 0.3) for a in doors], taper=0.25)
        top = battlement_crown(KT, c, 9.25, 34.0, 18, 14, cone_h=22.0, rows=7, a_start=math.radians(out_a))
        d = V(math.cos(math.radians(out_a)), math.sin(math.radians(out_a)), 0)
        spire_top(KT, c, top, 9.25 - 0.5, 22.0, s=1.0, flag=d)
        if cy > 0:
            banner(K["banner"], K["gold"], at_angle(c, 9.3, out_a), 0, 31.0, 4.4, 13.0, y=0.25, rod=K["gold"],
                   phase=cx)
        octagon_collider(m, c, 9.5, -3, 34.0)
        octagon_collider(m, c, 10.8, 34.0, 39.6)
        octagon_collider(m, c, 6.0, 39.6, 48.0)


def castle_gate(m, P):
    K = ckit(P, body=P["Gatehouse"], top=P["Gatehouse"], trim=P["TowerTrim"], corbel=P["TowerTrim"])
    gatehouse(K, m, oy=56.0, hd=9.0, hw=20.0, pw=16.0, pz=20.0, zw=32.0, tr=8.0, tx=19.0, ty=6.0, t_body=40.0,
              string_z=11.7, walk=CZW, crown=(4.5, 21.0), bat=12.0, crest_s=2.6, seed=7)


def flag_field(part, x0, x1, y0, y1, size, z0=0.0, z1=0.45, seed=0):
    """Flagstones in running bond over a rectangle."""
    rng = random.Random(seed)
    ny = max(1, round((y1 - y0) / size))
    for j, (ya, yb) in enumerate(zip(lin(y0, y1, ny), lin(y0, y1, ny)[1:])):
        nx = max(1, round((x1 - x0) / size))
        off = (size / 2) if j % 2 else 0.0
        xs = [x0] + [x0 + off + size * i for i in range(1, nx + 1) if x0 + 0.4 * size < x0 + off + size * i <
                     x1 - 0.4 * size] + [x1]
        for xa, xb in zip(xs, xs[1:]):
            bb(part, xa + GAP, xb - GAP, ya + GAP, yb - GAP, z0, z1 + rng.uniform(-0.03, 0.03), bevel=0.12)


def castle_courtyard(m, P):
    yard = P["Courtyard"]
    bb(yard, -66, 66, -56, 52, -0.8, 0.2)
    box_collider(m, (-66, -56, -0.8), (66, 52, 0.2))
    flag_field(P["Paving"], -6, 6, 16, 47, 3.0, seed=1)
    flag_field(P["Paving"], -15, 15, 9, 16, 3.0, seed=2)
    # Lawns either side of the path, hedged, with topiary.
    lawn, hedge = P["Lawn"], P["Hedges"]
    for s in (-1, 1):
        xa, xb = s * 10.0, s * 44.0
        y0, y1 = 19.0, 44.0
        bb(lawn, xa, xb, y0, y1, 0.0, 0.55, bevel=0.15)
        for yy in (y0, y1):
            bb(hedge, xa - s * 0.2, xb + s * 0.2, yy - 0.65, yy + 0.65, 0.4, 2.0, bevel=0.45)
        bb(hedge, xb - s * 0.65, xb + s * 0.65, y0, y1, 0.4, 2.0, bevel=0.45)
        for ya, yb in ((y0, 29.5), (33.5, y1)):
            bb(hedge, xa - s * 0.65, xa + s * 0.65, ya, yb, 0.4, 2.0, bevel=0.45)
        for (px, py) in ((xa, y0), (xa, y1), (xb, y0), (xb, y1)):
            bb(P["Quoins"], px - 1.2, px + 1.2, py - 1.2, py + 1.2, 0.0, 1.4, bevel=0.15)
            hedge.ico(1.3, V(px, py, 2.6), subdivisions=1)
        cx = (xa + xb) / 2
        P["Quoins"].lathe([(0.0, 0.0), (2.4, 0.0), (2.4, 1.0), (2.1, 1.2), (0.0, 1.2)], a=V(cx, 31.5, 0.3),
                          segments=16)
        hedge.lathe([(0.0, 0.0), (1.9, 0.0), (1.6, 1.6), (0.9, 3.6), (0.0, 5.2)], a=V(cx, 31.5, 1.4), segments=12)
        hedge.ico(0.7, V(cx, 31.5, 6.8), subdivisions=1)
        for x in (xa + s * 8.5, xb - s * 8.5):
            hedge.ico(1.4, V(x, 31.5, 1.5), subdivisions=1)
        box_collider(m, (min(xa, xb) - 0.7, y0 - 0.7, 0.0), (max(xa, xb) + 0.7, y1 + 0.7, 0.55))
    # Rear gardens either side of the keep: hedged lawns with rows of clipped cones and an obelisk.
    for s in (-1, 1):
        xa, xb = s * 31.0, s * 58.0
        y0, y1 = -50.0, -10.0
        bb(lawn, xa, xb, y0, y1, 0.0, 0.55, bevel=0.15)
        xm = (xa + xb) / 2
        bb(hedge, xa - s * 0.2, xb + s * 0.2, y0 - 0.65, y0 + 0.65, 0.4, 2.0, bevel=0.45)
        for xx0, xx1 in ((xa - s * 0.2, xm - s * 2.5), (xm + s * 2.5, xb + s * 0.2)):
            bb(hedge, xx0, xx1, y1 - 0.65, y1 + 0.65, 0.4, 2.0, bevel=0.45)
        for xx in (xa, xb):
            bb(hedge, xx - 0.65, xx + 0.65, y0, y1, 0.4, 2.0, bevel=0.45)
        for x in (xa + s * 6.0, xb - s * 6.0):
            for y in (-42.0, -30.0, -18.0):
                P["Quoins"].lathe([(0.0, 0.0), (1.1, 0.0), (1.3, 1.0), (0.0, 1.0)], a=V(x, y, 0.5), segments=8)
                hedge.lathe([(0.0, 0.0), (1.5, 0.0), (1.2, 1.4), (0.6, 3.2), (0.0, 4.6)], a=V(x, y, 1.5), segments=10)
        P["Quoins"].lathe([(0.0, 0.0), (2.2, 0.0), (2.2, 0.8), (1.4, 1.0), (1.2, 1.6), (0.9, 1.8), (0.0, 1.8)],
                          a=V(xm, -30.0, 0.5), segments=8)
        P["Quoins"].lathe([(0.0, 0.0), (0.9, 0.0), (0.45, 7.0), (0.0, 7.6)], a=V(xm, -30.0, 2.3), segments=4, roll=45)
        finial(P["Gold"], V(xm, -30.0, 9.6), s=0.4, simple=True)
        box_collider(m, (min(xa, xb) - 0.7, y0 - 0.7, 0.0), (max(xa, xb) + 0.7, y1 + 0.7, 0.55))
        box_collider(m, (xm - 2.2, -32.2, 0.5), (xm + 2.2, -27.8, 9.6))
    # Banner poles along the path.
    for s in (-1, 1):
        for py in (22.0, 38.0):
            base = V(s * 7.6, py, 0.45)
            bb(P["Quoins"], base.x - 0.8, base.x + 0.8, py - 0.8, py + 0.8, 0.0, 1.2, bevel=0.12)
            P["Iron"].cylinder(0.22, 0.18, base + V(0, 0, 0.7), base + V(0, 0, 15.0), segments=8)
            finial(P["Gold"], base + V(0, 0, 14.9), s=0.45, simple=True)
            stroke(P["Iron"], base + V(0, 0, 13.6), base + V(s * 3.6, 0, 13.6), UP, 0.18, 0.18)
            f = Face(V(s * 9.6, py, 0), (0, 1, 0))
            banner(P["Banners"], P["Gold"], f, 0, 13.4, 2.6, 7.0, y=0.0, rod=None, phase=py)
            box_collider(m, (base.x - 0.8, py - 0.8, 0), (base.x + 0.8, py + 0.8, 15))
    # Stairs up to the wall walks along the inside of the side walls.
    fl = Face((0, 0, 0), (0, 1, 0))
    nsteps = 28
    rise, run = (CZW - 0.2) / nsteps, 32.0 / nsteps
    for s in (-1, 1):
        x0, x1 = s * 61.8, s * 66.0
        fl.prism(P["Walls"], min(x0, x1), max(x0, x1), [(41.0, -0.6), (8.0, -0.6), (8.0, CZW - 0.6),
                                                       (40.0 - run, 0.0)])
        for i in range(nsteps):
            ya, yb = 40.0 - i * run, 40.0 - (i + 1) * run
            zt = 0.2 + (i + 1) * rise
            bb(P["Paving"], x0, x1, ya - 0.03, yb + 0.03, zt - rise - 0.3, zt)
        m.collider((4.2, 32.0, CZW - 0.2), V(s * 63.9, 24.0, 0.2 + (CZW - 0.2) / 2), shape="Wedge")
    # The keep's front steps: a landing at floor height, steps down, cheek walls with braziers.
    bb(P["Foundation"], -12, 12, -0.5, 4.0, 0.0, FLOOR, bevel=0.15)
    for k in range(5):
        zt = FLOOR - (k + 1) * 0.56
        bb(P["Paving"], -11.6, 11.6, 4.0 + k * 1.0 + GAP, 5.0 + k * 1.0, 0.0, zt + 0.0, bevel=0.1)
    for s in (-1, 1):
        fc = Face((0, 0, 0), (0, 1, 0))
        fc.prism(P["Quoins"], min(s * 12.0, s * 13.8), max(s * 12.0, s * 13.8),
                 [(-0.5, 0.0), (9.4, 0.0), (9.4, 2.2), (4.0, FLOOR + 1.4), (-0.5, FLOOR + 1.4)])
        bb(P["Trim"], s * 11.8, s * 14.0, 7.2, 9.6, 2.2, 2.6, bevel=0.08)
        brazier(P["Gold"], P["CourtFlames"], V(s * 12.9, 8.4, 2.6), h=2.2, bowl=1.0)
        box_collider(m, (min(s * 12.0, s * 13.8), -0.5, 0), (max(s * 12.0, s * 13.8), 9.4, FLOOR + 1.4))
    box_collider(m, (-12, -0.5, 0), (12, 4.0, FLOOR))
    m.collider((23.2, 5.0, FLOOR - 0.2), V(0, 6.5, 0.2 + (FLOOR - 0.2) / 2), shape="Wedge")


def castle_keep(m, P):
    # The keep's own copies of the shared materials (each mesh stays under 10k triangles).
    P = dict(P, Quoins=P["KeepQuoins"], Gold=P["KeepGold"], Roofs=P["KeepTowerRoofs"], TowerTrim=P["KeepTrim"])
    KK = ckit(P, body=P["Keep"], body_alt=P["KeepAlt"], top=P["Keep"])
    GL = glass_kit(P)
    parts = [KK["body"], KK["body_alt"]]
    gridF = (0.0, FLOOR, 9.0, 4.25)
    zt = 37.0                                  # top of the keep walls (eaves)
    # Plinth round the keep.
    PL = [(1.6, -3.0), (1.6, 0.4), (0.55, 2.6), (0.3, FLOOR + 0.1), (-4.0, FLOOR + 0.1), (-4.0, -3.0)]
    sides = [(Face((0, 0, 0), (0, 1, 0)), 20.0), (Face((0, -54, 0), (0, -1, 0)), 20.0),
             (Face((20, -27, 0), (1, 0, 0)), 27.0), (Face((-20, -27, 0), (-1, 0, 0)), 27.0)]
    for F, half in sides:
        for xa, xb in zip(lin(-half, half, 4), lin(-half, half, 4)[1:]):
            F.prism(P["Foundation"], xa + GAP, xb - GAP, PL)
    # Front wall: the great door, the rose window above it, masonry round both.
    Fc = Face((0, -2, 0), (0, 1, 0))
    masonry(parts, Fc, -20, -5, -2, 2, FLOOR, zt, gridF, seed=31)
    masonry(parts, Fc, 5, 20, -2, 2, FLOOR, zt, gridF, seed=32)
    spandrels(KK["body"], Fc, 0, 10, 19, -2, 2)
    masonry(parts, Fc, -5, 5, -2, 2, 19, 22, gridF, seed=33)
    for sx in (-1, 1):
        for sz in (-1, 1):
            Fc.plate(KK["body"], circle_corner(0, 27, 5, sx, sz), 4.0)
    masonry(parts, Fc, -5, 5, -2, 2, 32, zt, gridF, seed=34)
    rose_window(GL, Fc, 0, 27, 5.0)
    Ff = Face((0, 0, 0), (0, 1, 0))
    Fi = Face((0, -4, 0), (0, -1, 0))
    voussoirs(P["Quoins"], Ff, 0, 14, 5.0, 6.9, -0.1, 0.7, n=9, key=(P["Trim"], 0.8))
    jambs(P["Quoins"], Ff, 0, 10, FLOOR + 0.1, 14, -0.1, 0.55, h=2.2, deep=(1.0, 1.8))
    voussoirs(P["Marble"], Fi, 0, 14, 5.0, 6.2, -0.1, 0.4, n=9, bevel=0.0)
    for k in range(12):
        arc_stone(P["Quoins"], Ff, 0, 27, 30 * k, 30 * (k + 1), 4.95, 6.05, -0.1, 0.75, bevel=0.0, cuts=1)
        arc_stone(P["Marble"], Fi, 0, 27, 30 * k, 30 * (k + 1), 4.95, 5.8, -0.1, 0.4, bevel=0.0, cuts=1)
    for s in (-1, 1):                          # the great doors, swung open into the hall
        arched_leaf(KK, Face((s * 4.7, -4.0, 0), (-s, 0, 0)), 1 if s == -1 else -1, 5.0, FLOOR, 14.0)
    for s in (-1, 1):
        Ff.prism(P["Trim"], s * 7.2, s * 20, [(-0.2, 8.4), (0.55, 8.4), (0.65, 8.7), (0.55, 9.0), (-0.2, 9.0)])
    Ff.prism(P["Trim"], -20.5, 20.5, [(-0.2, 35.6), (0.9, 35.6), (1.3, 36.2), (1.3, 37.0), (-0.2, 37.0)])
    # Side walls with tall stained-glass windows between buttresses.
    for s in (-1, 1):
        Fs = Face((s * 18, -27, 0), (s, 0, 0))
        Fe = Face((s * 20, -27, 0), (s, 0, 0))
        Fn = Face((s * 16, -27, 0), (-s, 0, 0))
        ops = [(fx(Fs, (s * 18, y, 0)), 5.0, 9.0, 27.0) for y in WIN_Y]
        holed_wall(parts, Fs, -23, 23, -2, 2, FLOOR, zt, ops, (0.0, FLOOR, 9.0, 4.25), seed=40 + s)
        for y in WIN_Y:
            x = fx(Fe, (s * 20, y, 0))
            voussoirs(P["Quoins"], Fe, x, 24.5, 2.5, 3.8, -0.1, 0.55, n=7, key=(P["Trim"], 0.6), bevel=0.0, cuts=1)
            jambs(P["Quoins"], Fe, x, 5.0, 9.0, 24.5, -0.1, 0.45, h=3.1, deep=(0.9, 1.5), bevel=0.0)
            stained_window(GL, Fs, fx(Fs, (s * 18, y, 0)), 5.0, 9.0, 27.0, seed=int(y))
            xi = fx(Fn, (s * 16, y, 0))
            frame_path(P["Marble"], Fn, [(xi - 2.75, 9.0)] + arch_pts(xi, 24.5, 2.75, 180, 0, 8) + [(xi + 2.75, 9.0)],
                       0.15, w=0.5, d=0.4)
            Fn.span(P["Marble"], xi - 3.3, xi + 3.3, -0.1, 0.7, 8.4, 9.0, bevel=0.08)
        Fe.prism(P["Trim"], -27, 27, [(-0.2, 8.4), (0.55, 8.4), (0.65, 8.7), (0.55, 9.0), (-0.2, 9.0)])
        Fe.prism(P["Trim"], -27, 27, [(-0.2, 35.6), (0.9, 35.6), (1.3, 36.2), (1.3, 37.0), (-0.2, 37.0)])
        for x in lin(-21, 21, 21):
            Fe.box(P["Corbels"], (0.7, 0.8, 1.0), (x, 0.4, 35.1))
        for y in BUTT_Y:                       # two-stage buttresses with pinnacles over the eaves
            x = fx(Fe, (s * 20, y, 0))
            for za, zb in ((-1.0, 5.0), (5.0, 11.0), (11.0, 17.0)):
                Fe.span(P["Quoins"], x - 1.3, x + 1.3, -0.1, 2.6, za + GAP, zb - GAP, bevel=0.18)
            Fe.prism(P["Trim"], x - 1.45, x + 1.45, [(-0.1, 16.95), (2.8, 16.95), (2.8, 17.4), (-0.1, 19.8)])
            for za, zb in ((17.4, 24.0), (24.0, 30.5)):
                Fe.span(P["Quoins"], x - 1.05, x + 1.05, -0.1, 1.6, za + GAP, zb - GAP, bevel=0.15)
            Fe.prism(P["Trim"], x - 1.2, x + 1.2, [(-0.1, 30.45), (1.8, 30.45), (1.8, 30.9), (-0.1, 33.0)])
            pc = Fe.p(x, 0.65, 37.0)
            P["Quoins"].box((1.3, 1.3, 3.6), pc + UP * 1.8, bevel=0.1)
            P["Roofs"].lathe([(0.0, 0.0), (1.0, 0.0), (0.0, 3.2)], a=pc + UP * 3.6, segments=4, roll=45)
            finial(P["Gold"], pc + UP * 6.2, s=0.32, simple=True)
        # Interior: marble pilasters at the pillar lines, a skirting.
        for y in PILLAR_Y:
            xi = fx(Fn, (s * 16, y, 0))
            Fn.span(P["Marble"], xi - 0.9, xi + 0.9, -0.1, 0.6, FLOOR, CEIL - 0.6, bevel=0.1)
            Fn.span(P["GoldInterior"], xi - 1.05, xi + 1.05, -0.1, 0.75, CEIL - 2.2, CEIL - 1.6, bevel=0.06)
        Fn.span(P["Marble"], -23, 23, -0.1, 0.35, FLOOR, FLOOR + 1.0)
    # Back wall.
    Fb = Face((0, -52, 0), (0, -1, 0))
    masonry(parts, Fb, -20, 20, -2, 2, FLOOR, zt, gridF, seed=50)
    # Gables front and back, with copings, and the steep roof between them.
    ridge = 60.0
    for gy, n in ((-2.0, 1), (-52.0, -1)):
        gf = Face((0, gy, 0), (0, n, 0))
        gf.plate(P["Keep"], [(-20.5, zt - 0.1), (20.5, zt - 0.1), (0.0, ridge - 0.6)], 4.0)
        for s in (-1, 1):
            e, r_ = V(s * 21.9, gy, zt - 0.6), V(0, gy, ridge + 0.4)
            nn = V(s * (ridge - zt), 0, 21.8).normalized()
            stroke(P["Trim"], e + nn * 0.55, r_ + nn * 0.55, V(0, 1, 0), 1.4, 4.9)
        finial(P["Gold"], V(0, gy, ridge + 0.6), s=0.7)
    roof_face = Face((0, 0, 0), (-1, 0, 0))     # local x = +Y, local y = -X
    rows = 9
    for s in (-1, 1):
        R, E = V(0, 0, ridge), V(s * 21.8, 0, zt - 0.4)
        d = (E - R).normalized()
        L = (E - R).length
        nn = V(s * abs(d.z), 0, abs(d.x)).normalized()
        for i in range(rows):
            t0, t1 = i / rows, min(1.0, (i + 1) / rows + 0.07)
            p0, p1 = R + d * L * t0, R + d * L * t1
            sec = [p0, p1, p1 + nn * 0.95, p0 + nn * 0.45]
            roof_face.prism(P["KeepRoof"], -53.0, -0.8, [(-p.x, p.z) for p in sec])
        # Dormers.
        for yd in (-16.0, -33.0):
            xf = s * 15.4
            bb(P["Keep"], s * 6.5, xf, yd - 2.5, yd + 2.5, 42.0, 49.5, bevel=0.12)
            df = Face((xf, yd, 0), (s, 0, 0))
            df.plate(P["Keep"], [(-2.5, 49.4), (2.5, 49.4), (0.0, 52.2)], 0.8, y=-0.4)
            tower_window(KK, df, 0, 44.4, w=2.0, h=3.8)
            yf = Face((0, yd, 0), (0, 1, 0))
            for sy in (-1, 1):
                yf.prism(P["KeepRoof"], min(s * 6.0, s * 16.2), max(s * 6.0, s * 16.2),
                         [(sy * 3.4, 48.8), (0.0, 52.7), (0.0, 53.4), (sy * 3.4, 49.5)])
            finial(P["Gold"], V(s * 16.0, yd, 52.9), s=0.3, simple=True)
    # Gold cresting along the ridge.
    bb(P["Gold"], -0.3, 0.3, -52.0, -1.0, ridge + 0.1, ridge + 0.6)
    for y in lin(-49.5, -3.5, 16):
        P["Gold"].lathe([(0.0, 0.0), (0.38, 0.0), (0.16, 0.45), (0.34, 0.9), (0.0, 1.7)], a=V(0, y, ridge + 0.5),
                        segments=4)
    # The royal balcony on the front gable, a glazed door behind it, and the crest above.
    gf = Face((0, 0, 0), (0, 1, 0))
    bb(P["Trim"], -6.4, 6.4, -0.2, 3.4, zt - 0.6, zt + 0.3, bevel=0.1)
    for x in (-5.0, -1.7, 1.7, 5.0):
        for k, (pr, h) in enumerate(((1.0, 0.9), (2.0, 0.9), (3.0, 0.85))):
            bb(P["Corbels"], x - 0.5, x + 0.5, -0.1, pr, zt - 0.6 - (3 - k) * 0.9, zt - 0.6 - (2 - k) * 0.9 - GAP)
    for zz, th in ((zt + 0.45, 0.3), (zt + 2.5, 0.35)):
        bb(P["Gold"], -6.1, 6.1, 2.95, 3.25, zz, zz + th)
        for s in (-1, 1):
            bb(P["Gold"], s * 5.95, s * 6.25, 0.0, 3.25, zz, zz + th)
    for x in lin(-5.8, 5.8, 14):
        bb(P["Gold"], x - 0.14, x + 0.14, 2.96, 3.24, zt + 0.7, zt + 2.55)
    for y in lin(0.5, 2.6, 2):
        for s in (-1, 1):
            bb(P["Gold"], s * 6.1 - 0.14, s * 6.1 + 0.14, y - 0.14, y + 0.14, zt + 0.7, zt + 2.55)
    frame_path(P["Quoins"], gf, [(-2.3, zt + 0.3)] + arch_pts(0, zt + 5.0, 2.3, 180, 0, 8) + [(2.3, zt + 0.3)],
               0.25, w=0.55, d=0.6)
    gf.plate(P["GlassBlue"], opening_outline(0, 4.0, zt + 0.3, zt + 7.0, n=8), 0.5, y=0.05)
    gf.span(P["Iron"], -0.08, 0.08, 0.0, 0.4, zt + 0.3, zt + 6.6)
    crest(dict(gold=P["Gold"], banner=P["Banners"]), Face((0, 0.0, 0), (0, 1, 0)), 0, 50.0, 3.0)
    for s in (-1, 1):
        banner(P["Banners"], P["Gold"], gf, s * 10.5, 33.5, 4.6, 16.0, y=0.25, rod=P["Gold"], phase=s * 2)
    # Colliders: walls round the door, side and back walls, the floor, the roof.
    box_collider(m, (-20, -4, FLOOR), (-5, 0, zt))
    box_collider(m, (5, -4, FLOOR), (20, 0, zt))
    box_collider(m, (-5, -4, 19), (5, 0, zt))
    for s in (-1, 1):
        box_collider(m, (min(s * 16, s * 20), -50, FLOOR), (max(s * 16, s * 20), -4, zt))
        for y in BUTT_Y:
            box_collider(m, (min(s * 20, s * 22.6), y - 1.3, -3), (max(s * 20, s * 22.6), y + 1.3, 17.0))
    box_collider(m, (-20, -54, FLOOR), (20, -50, zt))
    box_collider(m, (-20, -54, -3), (20, 0, FLOOR))
    box_collider(m, (-16, -50, CEIL), (16, -4, CEIL + 1.0))
    ang = math.degrees(math.atan2(ridge - zt, 21.8))
    for s in (-1, 1):
        m.collider((30.5, 53.0, 1.0), V(s * 10.6, -27.0, (ridge + zt) / 2 + 0.5), r=(0, s * ang, 0))
    # Keep towers: two at the front corners with balconies, two taller at the back, and the great spire.
    KT = ckit(P, body=P["KeepTowers"], top=P["KeepTowers"], trim=P["TowerTrim"], glass=P["GlassBlue"])
    for s in (-1, 1):
        c = V(s * 21.5, 1.0, 0)
        round_tower(KT, c, 6.5, 46.0, strings=(8.4, 36.3), course=6.0,
                    slits=[(90 - 100 * s, 12.0), (90 - 60 * s, 5.0)],
                    windows=[(90 - 50 * s, 14.0), (90 - 90 * s, 24.0), (90 - 150 * s, 40.0), (90, 40.0)],
                    taper=0.25)
        tower_balcony(KT, c, 6.3, 28.0, 40, 140)
        tip = witch_crown(KT, c, 6.25, 46.0, 14, 4.5, 22.0, windows=2, win_a=90 - 45 * s, segs=20, rows=7)
        spire_top(KT, c, tip, 6.25 + 0.8 + 2.0, 22.0, s=1.0, flag=(s, 0.3, 0))
        octagon_collider(m, c, 6.5, -3, 46.0)
        octagon_collider(m, c, 9.0, 27.3, 28.0)
        c = V(s * 22.5, -53.5, 0)
        round_tower(KT, c, 7.0, 58.0, strings=(8.4, 36.3), course=6.0,
                    windows=[(90 - 90 * s, 14.0), (90 - 90 * s, 28.0), (90 - 90 * s, 42.0), (-90 + 40 * s, 30.0),
                             (60 * s - 90 + 90, 52.0)],
                    slits=[(-90, 8.0), (90 - 90 * s - 30 * s, 8.0)], taper=0.3)
        tip = witch_crown(KT, c, 6.75, 58.0, 16, 5.0, 25.0, windows=2, win_a=90 - 45 * s, segs=20, rows=8)
        spire_top(KT, c, tip, 6.75 + 0.8 + 2.0, 25.0, s=1.1, flag=(s, -0.3, 0))
        octagon_collider(m, c, 7.0, -3, 58.0)
    c = V(0, -61.0, 0)
    round_tower(KT, c, 10.0, 76.0, strings=(zt - 0.5, 56.0), course=6.5, segs=28,
                windows=[(-90, 30.0), (-90, 46.0), (-90, 62.0), (-45, 66.0), (-135, 66.0), (-20, 46.0),
                         (-160, 46.0), (30, 66.0), (150, 66.0)],
                slits=[(-90, 8.0), (-60, 15.0), (-120, 15.0)], taper=0.5)
    corbel_ring(P["TowerTrim"], c, 9.5, 73.6, 24, proj=2.0)
    revolve(P["TowerTrim"], c, [(9.0, 75.8), (12.6, 75.8), (12.8, 76.2), (12.6, 76.6), (9.0, 76.6)], segs=28)
    for zz, th in ((76.8, 0.3), (78.8, 0.35)):
        revolve(P["Gold"], c, [(12.15, zz), (12.5, zz), (12.5, zz + th), (12.15, zz + th)], segs=28)
    for k in range(56):
        a = TAU * k / 56
        p = c + V(math.cos(a) * 12.32, math.sin(a) * 12.32, 0)
        P["Gold"].box((0.28, 0.28, 2.0), V(p.x, p.y, 77.8), r=rz(math.degrees(a)))
    P["KeepTowers"].lathe([(0.0, 76.5), (8.6, 76.5), (8.6, 86.0), (0.0, 86.0)], a=c, segments=28)
    band(P["TowerTrim"], c, 8.6, 85.2, h=0.8, out=0.4, segs=28)
    for k in range(6):
        f = at_angle(c, 8.6, 30 + 60 * k)
        f.plate(P["Quoins"], opening_outline(0, 2.8, 77.6, 83.8, n=8), 0.6, y=0.1)
        f.plate(P["GlassGold"] if k % 2 else P["GlassBlue"], opening_outline(0, 2.0, 78.0, 83.3, n=8), 0.6, y=0.25)
    tip = witch_crown_roof(KT, c, 86.0, 10.9, 27.0)
    spire_top(KT, c, tip, 10.9, 27.0, s=1.35, flag=(1, 0.15, 0))
    octagon_collider(m, c, 10.0, -3, 76.0)
    octagon_collider(m, c, 12.6, 75.8, 76.6)
    octagon_collider(m, c, 8.6, 76.6, 86.0)


def witch_crown_roof(K, c, z, re, h, segs=28, rows=9):
    """Just the flared cone and its gold eave band (for towers that build their own drum)."""
    cone_roof(K["roof"], c, z, re, h, rows=rows, segs=segs)
    revolve(K["gold"], c, [(re - 0.1, z - 0.15), (re + 0.42, z - 0.15), (re + 0.42, z + 0.42), (re - 0.1, z + 0.42)],
            segs=segs)
    return z + h


def castle_hall(m, P):
    M, MA, GI, BI, C = P["Marble"], P["MarbleAlt"], P["GoldInterior"], P["BannersInterior"], P["Carpet"]
    # Floor: white marble with grey-blue tiles in a checker.
    bb(M, -HALL_X, HALL_X, HALL_Y0, HALL_Y1, FLOOR - 0.6, FLOOR)
    for i in range(8):
        for j in range(12):
            if (i + j) % 2 == 0:
                continue
            x0, y0 = -HALL_X + 4 * i, HALL_Y0 + 4 * j
            y1 = min(y0 + 4, HALL_Y1)
            if abs(x0 + 2) < 13:                 # under the dais
                y0 = max(y0, DAIS_Y)
            if y1 - y0 < 0.4:
                continue
            bb(MA, x0 + 0.05, x0 + 3.95, y0 + 0.05, y1 - 0.05, FLOOR - 0.1, FLOOR + 0.03)
    # The crimson carpet from the courtyard steps to the throne, with gold edging.
    hw = 3.5
    bb(C, -hw, hw, DAIS_Y, 4.0, FLOOR, FLOOR + 0.16)
    for k in range(5):
        zt_ = FLOOR - (k + 1) * 0.56
        bb(C, -hw, hw, 4.0 + k + GAP, 5.0 + k + 0.05, zt_, zt_ + 0.12)
        bb(C, -hw, hw, 4.0 + k - 0.06, 4.0 + k + 0.06, zt_, zt_ + 0.56 + 0.12)
    for s in (-1, 1):
        bb(GI, s * hw, s * (hw + 0.3), DAIS_Y, -0.5, FLOOR, FLOOR + 0.18)
    # The dais: three marble steps with gold nosings.
    for k, (half, yf) in enumerate(((13.0, DAIS_Y), (12.5, DAIS_Y - 1.2), (12.0, DAIS_Y - 2.4))):
        z0, z1 = FLOOR + 0.8 * k, FLOOR + 0.8 * (k + 1)
        bb(M, -half, half, HALL_Y0, yf, z0, z1, bevel=0.08)
        bb(GI, -half, half, yf - 0.18, yf + 0.06, z1 - 0.16, z1 + 0.03)
        bb(C, -hw, hw, yf - 1.2, yf + 0.08, z1, z1 + 0.12)
        bb(C, -hw, hw, yf, yf + 0.12, z0, z1 + 0.12)
        box_collider(m, (-half, HALL_Y0, z0), (half, yf, z1))
    bb(C, -hw, hw, THRONE.y + 1.5, DAIS_Y - 2.4, THRONE.z, THRONE.z + 0.12)
    throne(P, THRONE)
    box_collider(m, (-4.5, THRONE.y - 3.75, THRONE.z), (4.5, THRONE.y + 2.6, THRONE.z + 3.3))
    box_collider(m, (-3.3, THRONE.y - 3.75, THRONE.z + 3.3), (3.3, THRONE.y - 2.4, THRONE.z + 15.0))
    for s in (-1, 1):
        brazier(P["ThroneGold"], P["ThroneFlames"], V(s * 7.8, THRONE.y - 0.5, THRONE.z), h=3.2, bowl=1.2)
        box_collider(m, (s * 7.8 - 1.0, THRONE.y - 1.5, THRONE.z), (s * 7.8 + 1.0, THRONE.y + 0.5, THRONE.z + 4.0))
    # Two rows of marble pillars carrying arcades.
    z_cap = 21.5
    for s in (-1, 1):
        for y in PILLAR_Y:
            z0 = FLOOR + 2.4 if y < DAIS_Y - 2.4 else FLOOR
            pillar(M, GI, V(s * 10.0, y, 0), z0, z_cap)
            octagon_collider(m, V(s * 10.0, y, 0), 1.45, z0, z_cap)
        Fa = Face((s * 10.0, -27.0, 0), (s, 0, 0))
        stops = [HALL_Y1] + list(PILLAR_Y) + [HALL_Y0]
        for ya, yb in zip(stops, stops[1:]):
            ea = ya - (1.5 if ya != HALL_Y1 else 0.0)
            eb = yb + (1.5 if yb != HALL_Y0 else 0.0)
            xa_, xb_ = fx(Fa, (s * 10, ea, 0)), fx(Fa, (s * 10, eb, 0))
            w = abs(xb_ - xa_)
            spandrels(M, Fa, (xa_ + xb_) / 2, w, 24.0, -0.8, 0.8)
            frame_path(GI, Fa, arch_pts((xa_ + xb_) / 2, 24.0 - w / 2, w / 2 + 0.12, 180, 0, 6), -0.82,
                       w=0.22, d=0.12)
        Fa.span(M, -23, 23, -0.9, 0.9, 24.0, 26.4, bevel=0.12)
        Fa.span(GI, -23, 23, -0.96, 0.96, 24.25, 24.55)
        Fa.span(M, -23, 23, -1.2, 1.2, 26.4, 26.95, bevel=0.1)
        # Banners hanging from the pillars, facing the carpet.
        for y in PILLAR_Y[:-1]:
            banner(BI, GI, Face((s * 8.75, y, 0), (-s, 0, 0)), 0, 19.6, 2.5, 9.0, y=0.0, rod=GI, phase=y)
    # Ceiling: deep blue panels between dark wooden beams with gold bosses.
    bb(P["Ceiling"], -HALL_X, HALL_X, HALL_Y0, HALL_Y1, CEIL, CEIL + 1.0)
    for y in PILLAR_Y:
        bb(P["Wood"], -HALL_X, HALL_X, y - 0.7, y + 0.7, CEIL - 1.5, CEIL, bevel=0.1)
    for x in (-10.0, 0.0, 10.0):
        bb(P["Wood"], x - 0.6, x + 0.6, HALL_Y0, HALL_Y1, CEIL - 1.1, CEIL, bevel=0.1)
        for y in PILLAR_Y:
            GI.gem(0.55, V(x, y, CEIL - 1.6), r=G.rot(180, 0, 0), facets=6, height=0.8)
    # Chandeliers.
    for name, y in (("ChandelierA", -14.0), ("ChandelierB", -22.0), ("ChandelierC", -30.0)):
        chandelier(P["ThroneGold"], P["Iron"], M, P[name], V(0, y, 0), 21.0, CEIL - 1.1)
    # Royal banners on the back wall behind the throne.
    Fbw = Face((0, HALL_Y0, 0), (0, 1, 0))
    banner(BI, GI, Fbw, 0, 31.5, 8.5, 20.0, y=0.3, tail=2.2, rod=GI)
    for s in (-1, 1):
        banner(BI, GI, Fbw, s * 10.8, 29.5, 4.2, 14.0, y=0.3, rod=GI, phase=s)


def kings_castle():
    m = G.Model("KingsCastle", "Building", meta={"Role": "Castle", "Tier": "Castle", "Enterable": True})
    P = castle_parts(m)
    castle_curtain(m, P)
    castle_gate(m, P)
    castle_courtyard(m, P)
    castle_keep(m, P)
    castle_hall(m, P)
    m.spot("Throne", V(0, THRONE.y + 0.1, THRONE.z + 2.65 * 1.25), 0.0)
    m.spot("King", V(5.2, THRONE.y + 3.6, THRONE.z), 0.0)
    m.spot("Entrance", V(0, 44.0, 0.45), 180.0)
    return drop_empty(m)


# --------------------------------------------------------------------------------------------------------------------
# The central fountain


def scallop(part, c, levels, lobes, amp, segs=48, closed=False):
    """A round shape lofted through rings [(radius, z, lobe weight)] whose radius swells into `lobes` scallops
    (weight 0 = round, 1 = fully scalloped). Start and end on radius 0 for a closed solid, or closed=True for a
    ring-shaped band."""
    c = V(c)
    rings = []
    for rr, z, w in levels:
        ring = []
        for i in range(segs):
            a = TAU * i / segs
            k = 1 + amp * w * math.cos(lobes * a)
            ring.append(c + V(math.cos(a) * rr * k, math.sin(a) * rr * k, z))
        rings.append(ring)
    if closed:
        rings.append(rings[0])
        return part.loft(rings, cap_start=False, cap_end=False)
    return part.loft(rings)


def falling_water(water, c, a, r_lip, z_lip, z_end, spread, width=0.2, fall=1.5, thick=0.16):
    """A sheet of water spilling over a basin lip at angle a (radians), arcing out and falling to z_end."""
    c = V(c)

    def P(s, t):
        ang = a + (s - 0.5) * width
        rr = r_lip + fall * t ** 0.6 * spread
        return c + V(math.cos(ang) * rr, math.sin(ang) * rr, z_lip - (z_lip - z_end) * t ** 1.15)

    cloth_sheet(water, P, V(math.cos(a), math.sin(a), 0), 0, 1, 0, 1, 2, 6, thick)
    return P(0.5, 1.0)


def hero_statue(stone, gold, base):
    """A chunky marble hero on a plinth, sword raised high in a gold blade, shield on the left arm, cape behind."""
    b = V(base)

    def P(x, y, z):
        return b + V(x, y, z)

    for s in (-1, 1):
        stone.box((0.62, 1.05, 0.6), P(s * 0.45, 0.12, 0.3), bevel=0.15)
        stone.limb(P(s * 0.42, 0, 0.6), P(s * 0.4, 0, 2.9), 0.34, 0.42, segments=10)
    stone.lathe([(0.0, 0.0), (1.12, 0.0), (1.02, 0.55), (0.86, 1.45), (0.0, 1.45)], a=P(0, 0, 2.15), segments=12)
    stone.ball((0.92, 0.64, 1.12), P(0, 0, 4.45), segments=12, rings=8)
    for s in (-1, 1):
        stone.ball((0.3, 0.26, 0.28), P(s * 0.42, 0.22, 1.75), segments=8, rings=5)
    cplate(gold, [(x * 0.32, z * 0.32) for x, z in CROWN], 0.16, at=P(0, 0.62, 4.7))
    gold.lathe([(0.0, 0.0), (0.9, 0.0), (0.96, 0.14), (0.96, 0.34), (0.9, 0.46), (0.0, 0.46)], a=P(0, 0, 3.35),
               segments=12, scale=(1, 0.74))
    for s in (-1, 1):
        stone.ball((0.56, 0.52, 0.42), P(s * 0.96, 0, 5.25), segments=10, rings=6)
    stone.cylinder(0.3, 0.3, P(0, 0, 5.35), P(0, 0, 5.95), segments=8)
    stone.ball((0.52, 0.56, 0.6), P(0, 0.05, 6.35), segments=12, rings=8)
    gold.lathe([(0.0, 0.0), (0.57, 0.0), (0.6, 0.3), (0.0, 0.3)], a=P(0, 0.05, 6.62), segments=10)
    for k in range(5):
        a = TAU * k / 5 + math.pi / 2
        gold.horn(P(math.cos(a) * 0.5, 0.05 + math.sin(a) * 0.5, 6.85), (math.cos(a) * 0.25, math.sin(a) * 0.25, 1),
                  0.42, 0.13, segments=4, steps=2)
    # Right arm raised, holding the sword up.
    sh, el, hd = P(0.96, 0, 5.15), P(1.5, 0.1, 6.2), P(1.32, 0.15, 7.3)
    stone.limb(sh, el, 0.31, 0.27, segments=8)
    stone.limb(el, hd, 0.27, 0.23, segments=8)
    stone.ball(0.3, hd, segments=8, rings=6)
    gold.box((1.15, 0.26, 0.24), hd + V(0, 0, 0.38), bevel=0.05)
    gold.cylinder(0.11, 0.11, hd - V(0, 0, 0.55), hd + V(0, 0, 0.3), segments=6)
    gold.ball(0.19, hd - V(0, 0, 0.62), segments=6, rings=4)
    gold.blade([(0.0, 0.21), (2.6, 0.17), (3.2, 0.0)], thickness=0.13, at=hd + V(0, 0, 0.48))
    # Left arm down behind a kite shield.
    sh, el, hd = P(-0.96, 0, 5.15), P(-1.35, 0.15, 4.1), P(-1.1, 0.7, 3.6)
    stone.limb(sh, el, 0.31, 0.27, segments=8)
    stone.limb(el, hd, 0.27, 0.23, segments=8)
    kite = [(-0.85, 0.95), (0.85, 0.95), (0.9, 0.0), (0.0, -1.45), (-0.9, 0.0)]
    sf = Face(P(-1.25, 0.95, 4.1), (-0.45, 1, 0))
    sf.plate(gold, [(x * 1.12, z * 1.1) for x, z in kite], 0.16, y=-0.02)
    sf.plate(stone, kite, 0.24, y=0.04)
    gold.ball(0.2, sf.p(0, 0.2, 0.15), segments=6, rings=4)
    # Cape.

    def cape(s, t):
        return P((s - 0.5) * (1.9 + 1.1 * t), -0.7 - 0.38 * t + 0.13 * math.sin(s * TAU * 1.5) * t, 5.35 - 4.7 * t)

    cloth_sheet(stone, cape, V(0, -1, 0), 0, 1, 0, 1, 6, 5, 0.2)


def central_fountain():
    m = G.Model("CentralFountain", "Decor", meta={"Role": "Fountain", "Tier": "City"})
    stone = m.part("Stone", GRANITE, "Granite", sharp=35)
    marble = m.part("Marble", MARBLE, "Marble", sharp=35)
    tiles = m.part("Tiles", BANNER, "CeramicTiles", sharp=35)
    pool = m.part("PoolFloor", (96, 140, 186), "CeramicTiles", sharp=35)
    gold = m.part("Gold", GOLD, "Metal", sharp=35)
    water = m.part("Water", WATER, "Glass", transparency=0.4, sharp=60)
    foam = m.part("Foam", (236, 248, 255), "SmoothPlastic", transparency=0.3)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    lamps = m.part("Lamps", FLAME, "Neon", smooth=False, glow={"range": 32, "brightness": 1.4})
    c = V(0, 0, 0)
    n = 16
    # The outer step and the basin: marble panels between granite posts, blue tiles, a gold band, a wide rim.
    for i in range(n):
        a0, a1 = TAU * i / n, TAU * (i + 1) / n
        e = GAP / 18
        ring_piece(stone, c, a0 + e, a1 - e, 16.3, 18.2, -0.6, 0.6, bevel=0.12, cuts=2)
        ring_piece(marble, c, a0 + 0.035, a1 - 0.035, 14.7, 16.2, 0.55, 2.45, bevel=0.1, cuts=2)
        ring_piece(stone, c, a0 - 0.035, a0 + 0.035, 14.6, 16.4, 0.55, 2.45, bevel=0.06, cuts=0)
        ring_piece(tiles, c, a0 + 0.07, a1 - 0.07, 16.15, 16.32, 0.95, 2.0, bevel=0.0, cuts=2)
        ring_piece(stone, c, a0 + e, a1 - e, 14.2, 16.9, 2.55, 3.15, bevel=0.14, cuts=2)
    revolve(gold, c, [(16.15, 2.28), (16.48, 2.28), (16.48, 2.52), (16.15, 2.52)], segs=48)
    pool.lathe([(0.0, 0.25), (14.75, 0.25), (14.75, 0.6), (0.0, 0.6)], a=c, segments=32)
    water.lathe([(0.0, 1.85), (14.6, 1.85), (14.6, 2.05), (0.0, 2.05)], a=c, segments=40)
    # The centre: a granite plinth in the pool, a marble column, the scalloped middle basin.
    stone.lathe([(0.0, 0.6), (3.5, 0.6), (3.5, 2.3), (3.2, 2.6), (0.0, 2.6)], a=c, segments=8, roll=22.5)
    marble.lathe([(0.0, 2.6), (2.5, 2.6), (2.5, 3.0), (1.95, 3.3), (1.6, 3.7), (1.38, 6.3), (1.7, 6.7), (1.5, 7.0),
                  (0.0, 7.0)], a=c, segments=16)
    gold.lathe([(0.0, 3.35), (1.75, 3.35), (1.75, 3.6), (0.0, 3.6)], a=c, segments=16)
    mid = [(0.0, 6.9, 0), (1.5, 6.9, 0), (2.7, 7.3, 0.2), (5.0, 8.2, 0.6), (7.2, 9.0, 1), (7.8, 9.5, 1),
           (7.65, 9.85, 1), (7.05, 9.75, 1), (6.7, 9.25, 0.9), (4.0, 8.85, 0.4), (0.0, 8.75, 0)]
    scallop(marble, c, mid, 8, 0.07, segs=48)
    scallop(gold, c, [(7.82, 9.3, 1), (7.98, 9.3, 1), (7.98, 9.6, 1), (7.82, 9.6, 1)], 8, 0.07, segs=48, closed=True)
    scallop(water, c, [(0.0, 9.1, 0), (6.8, 9.1, 1), (6.8, 9.35, 1), (0.0, 9.35, 0)], 8, 0.07, segs=48)
    # Upper column, the small top basin, and the statue's pedestal.
    marble.lathe([(0.0, 9.6), (1.45, 9.6), (1.2, 10.0), (0.88, 10.4), (0.8, 12.3), (1.1, 12.7), (0.0, 13.0)], a=c,
                 segments=14)
    top = [(0.0, 12.9, 0), (1.0, 12.9, 0), (2.2, 13.4, 0.4), (3.6, 14.1, 1), (3.95, 14.5, 1), (3.75, 14.8, 1),
           (3.4, 14.65, 1), (2.0, 14.25, 0.4), (0.0, 14.15, 0)]
    scallop(marble, c, top, 6, 0.08, segs=36)
    scallop(gold, c, [(3.95, 14.45, 1), (4.08, 14.45, 1), (4.08, 14.7, 1), (3.95, 14.7, 1)], 6, 0.08, segs=36,
            closed=True)
    scallop(water, c, [(0.0, 14.3, 0), (3.35, 14.3, 1), (3.35, 14.52, 1), (0.0, 14.52, 0)], 6, 0.08, segs=36)
    marble.lathe([(0.0, 14.3), (1.6, 14.3), (1.7, 14.7), (1.25, 15.0), (1.12, 16.0), (1.55, 16.2), (1.55, 16.65),
                  (0.0, 16.65)], a=c, segments=14)
    gold.lathe([(0.0, 15.75), (1.22, 15.75), (1.22, 15.95), (0.0, 15.95)], a=c, segments=14)
    # The statue is built at its own scale, then grown 1.5x onto the pedestal.
    ts, tg = G.Part(m, "_statue", None, MARBLE, "Marble"), G.Part(m, "_statue_gold", None, GOLD, "Metal")
    hero_statue(ts, tg, V(0, 0, 0))
    grow = Matrix.Translation(V(0, 0, 16.65)) @ Matrix.Scale(1.5, 4)
    for tmp, real in ((ts, marble), (tg, gold)):
        bmesh.ops.transform(tmp.bm, matrix=grow, verts=list(tmp.bm.verts))
        merge(real, tmp.bm)
    # Water spilling from the scallop tips of both basins, with foam where it lands.
    for k in range(8):
        a = TAU * k / 8
        end = falling_water(water, c, a, 7.8 * 1.07 + 0.05, 9.8, 2.0, 1.0, width=0.2, fall=1.6)
        foam.ico((1.1, 0.8, 0.22), V(end.x, end.y, 2.05), r=(0, 0, math.degrees(a)), subdivisions=1)
    for k in range(6):
        a = TAU * k / 6
        end = falling_water(water, c, a, 3.95 * 1.08 + 0.05, 14.75, 9.3, 1.0, width=0.32, fall=1.0)
        foam.ico((0.7, 0.5, 0.16), V(end.x, end.y, 9.35), r=(0, 0, math.degrees(a)), subdivisions=1)
    # Gold fish spouts on the rim jetting arcs into the pool.
    for k in range(8):
        a = TAU * k / 8 + TAU / 16
        d = V(math.cos(a), math.sin(a), 0)
        mouth = d * 14.2 + V(0, 0, 3.45)
        gold.lathe([(0.0, 0.0), (0.42, 0.0), (0.55, 0.35), (0.38, 0.8), (0.24, 1.05), (0.32, 1.2), (0.0, 1.25)],
                   a=mouth + d * 0.9 - UP * 0.25, b=mouth - d * 0.25 + UP * 0.15, segments=8)
        for s in (-1, 1):
            side = d.cross(UP) * s
            gold.horn(mouth + d * 0.55 - UP * 0.1, side * 0.6 + d * 0.5 + UP * 0.2, 0.55, 0.16, segments=4, steps=2)
        gold.horn(mouth + d * 0.85 - UP * 0.1, UP + d * 0.5, 1.1, 0.22, curve=-d * 0.55, segments=5, steps=4)
        pts = []
        for i in range(8):
            u = i / 7
            pts.append(mouth - d * (5.0 * u) + UP * (0.1 + 4.0 * u - 5.4 * u * u))
        water.tube(pts, [0.2 - 0.06 * i / 7 for i in range(8)], segments=6)
        foam.ico((0.75, 0.75, 0.16), V(pts[-1].x, pts[-1].y, 2.05), subdivisions=1)
    # Four lamp posts on the step.
    for k in range(4):
        a = TAU * k / 4 + TAU / 8
        p = V(math.cos(a) * 17.3, math.sin(a) * 17.3, 0.6)
        stone.lathe([(0.0, 0.0), (0.7, 0.0), (0.7, 0.4), (0.45, 0.65), (0.0, 0.65)], a=p, segments=8, roll=22.5)
        iron.cylinder(0.24, 0.18, p + UP * 0.6, p + UP * 6.6, segments=8)
        iron.torus(0.3, 0.08, p + UP * 2.4, segments=10, sides=4)
        iron.lathe([(0.0, 0.0), (0.5, 0.0), (0.5, 0.15), (0.32, 0.25), (0.0, 0.25)], a=p + UP * 6.5, segments=8)
        iron.lathe([(0.0, 0.0), (0.62, 0.0), (0.14, 0.55), (0.0, 0.7)], a=p + UP * 8.05, segments=8)
        for j in range(4):
            aa = math.radians(45 + 90 * j)
            off = V(math.cos(aa), math.sin(aa), 0) * 0.4
            stroke(iron, p + off + UP * 6.7, p + off + UP * 8.1, off, 0.09, 0.09)
        lamps.lathe([(0.0, 0.0), (0.3, 0.12), (0.34, 0.65), (0.22, 1.1), (0.0, 1.25)], a=p + UP * 6.75, segments=8)
        finial(gold, p + UP * 8.7, s=0.25, simple=True)
        box_collider(m, (p.x - 0.7, p.y - 0.7, 0.6), (p.x + 0.7, p.y + 0.7, 8.6))
    # Colliders: the base (step and pool floor), the rim you can walk round, the centre.
    ngon_collider(m, c, 18.2, -0.6, 0.6, n=16)
    for i in range(n):
        a = math.degrees(TAU * (i + 0.5) / n)
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        m.collider((2.7, 2 * math.pi * 15.55 / n + 0.25, 2.6), d * 15.55 + V(0, 0, 0.55 + 1.3), r=(0, 0, a))
    octagon_collider(m, c, 3.4, 0.6, 2.6)
    octagon_collider(m, c, 1.6, 2.6, 27.0)
    octagon_collider(m, c, 7.6, 7.0, 9.4)
    return drop_empty(m)


# --------------------------------------------------------------------------------------------------------------------


MODELS = [
    ("KingsCastle", kings_castle),
    ("CentralFountain", central_fountain),
    ("CityWallSegment", city_wall_segment),
    ("CityWallTower", city_wall_tower),
    ("CityGatehouse", city_gatehouse),
]

models = [fn() for name, fn in MODELS if G.wanted(name)]
G.save_batch("BuildingsCastle", models, "Buildings")

if "--stats" in G.args:  # per-part triangle counts, for keeping inside the budgets
    for mdl in models:
        for p in mdl.parts:
            print(f"[stats] {mdl.name}.{p.name}: {sum(len(f.vertices) - 2 for f in p.object.data.polygons)}")
