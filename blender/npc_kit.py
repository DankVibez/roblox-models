"""Shape helpers for the townsfolk in npcs.py: rounded-box shells that hug an R15 body, heads with a
cartoon face, hair, hats, hands and shoes. Same frames as armor.py: each part's own centre is the
origin, +X the character's right, +Y the front, +Z up.

A figure is cheap to draw (about 3,500 triangles), so the rings here are chamfered rounded boxes
(12 points for a limb, 18 for a torso) rather than the armor's 24-28 point superellipses.
"""

import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from armor import pt, se
from lowpoly import Piece, euler

TAU = math.tau

# standard R15 part sizes (Roblox axes: width, height, depth), see armor.SIZE; the hand is ours
REF = {
    "Head": (1.159, 1.182, 1.161),
    "UpperTorso": (1.943, 1.698, 1.004),
    "LowerTorso": (1.991, 0.401, 1.004),
    "UpperArm": (1.001, 1.242, 1.002),
    "LowerArm": (1.001, 1.118, 1.002),
    "Hand": (0.984, 0.316, 1.028),
    "UpperLeg": (0.993, 1.363, 0.973),
    "LowerLeg": (0.993, 1.301, 0.973),
    "Foot": (1.009, 0.312, 1.001),
}


class NpcPiece(Piece):
    """A piece whose hidden faces can be taken out (cull): its normals are fixed beforehand, since
    Blender can't work them out once the mesh has holes."""

    culled = False

    def mirrored(self):
        twin = NpcPiece(self.name, self.material, self.color, self.collide, self.variant, self.light, self.transparency)
        base = super().mirrored()
        twin.bm, twin.bone, twin.ref, twin.culled = base.bm, base.bone, base.ref, self.culled
        return twin

    def build(self):
        if not self.culled:
            return super().build()
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for poly in mesh.polygons:
            poly.use_smooth = False
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def islands(bm):
    """The separate closed shapes in a mesh, as lists of faces."""
    seen, out = set(), []
    for f in bm.faces:
        if f in seen:
            continue
        group, stack = [], [f]
        seen.add(f)
        while stack:
            g = stack.pop()
            group.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        out.append(group)
    return out


def cull(pieces, kind):
    """Takes out the faces nobody can see: the ones buried inside this model's other shapes or the body
    part (the inside of hair, the backs of patches, what's under a hat). Lids don't hide anything (they're only shown
    for a blink), nor does glass."""
    if os.environ.get("NPC_NO_CULL"):
        return pieces
    solids = []
    for p in pieces:
        bmesh.ops.remove_doubles(p.bm, verts=p.bm.verts, dist=1e-5)
        bmesh.ops.dissolve_degenerate(p.bm, dist=1e-5, edges=p.bm.edges)
        bmesh.ops.triangulate(p.bm, faces=p.bm.faces[:])
        bmesh.ops.recalc_face_normals(p.bm, faces=p.bm.faces)
        p.bm.faces.ensure_lookup_table()
        for group in islands(p.bm):
            closed = all(len(e.link_faces) == 2 for f in group for e in f.edges)
            if not closed or p.name == "Lids" or p.material == "Glass" or p.transparency:
                continue
            verts = {}
            polys = [[verts.setdefault(v, len(verts)) for v in f.verts] for f in group]
            co = [v.co.copy() for v in verts]
            lo = Vector([min(c[i] for c in co) for i in range(3)])
            hi = Vector([max(c[i] for c in co) for i in range(3)])
            solids.append((set(group), BVHTree.FromPolygons(co, polys), lo, hi))
    if kind != "Head":
        w, h, d = (v / 2 - (0.03 if kind == "Hand" else 0.06) for v in REF[kind])
        co = [Vector((x, y, z)) for x in (-w, w) for y in (-d, d) for z in (-h, h)]
        polys = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        solids.append((set(), BVHTree.FromPolygons(co, polys), co[0], co[-1]))
    ray = Vector((0.5377, 0.3129, 0.7829)).normalized()

    def inside(tree, q):
        # (well inside: a face lying on another's surface doesn't count, or the two would hide each other)
        if tree.find_nearest(q)[3] < 0.001:
            return False
        n, at = 0, q
        while n < 40:
            hit = tree.ray_cast(at, ray)
            if hit[0] is None:
                break
            n += 1
            at = hit[0] + ray * 1e-5
        return n % 2 == 1

    for p in pieces:
        gone = []
        for f in p.bm.faces:
            a, b, c = (v.co for v in f.verts)
            lo = Vector([min(a[i], b[i], c[i]) for i in range(3)])
            hi = Vector([max(a[i], b[i], c[i]) for i in range(3)])
            near = [tree for group, tree, l, h in solids if f not in group and all(l[i] <= hi[i] and h[i] >= lo[i] for i in range(3))]
            if not near:
                continue
            longest = max((a - b).length, (b - c).length, (c - a).length)
            n = max(4, min(30, math.ceil(longest / 0.03)))
            hidden = True
            for i in range(n):
                for j in range(n - i):
                    u, v = (i + 1 / 3) / n, (j + 1 / 3) / n
                    q = a * (1 - u - v) + b * u + c * v
                    if not any(inside(tree, q) for tree in near):
                        hidden = False
                        break
                if not hidden:
                    break
            if hidden and all(any(inside(tree, v.co.lerp((a + b + c) / 3, 0.02)) for tree in near) for v in f.verts):
                gone.append(f)
        bmesh.ops.delete(p.bm, geom=gone, context="FACES")
        p.culled = True
    return pieces


def part(name, material, color):
    return NpcPiece(name, material, color, collide="None")


def fabric(name, color):
    return part(name, "Fabric", color)


def leather(name, color):
    return part(name, "Leather", color)


def smooth(name, color):
    return part(name, "SmoothPlastic", color)


def metal(name, color):
    return part(name, "Metal", color)


def wood(name, color):
    return part(name, "Wood", color)


def shade(rgb, k):
    """A colour made darker (k < 1) or lighter (k > 1)."""
    if k <= 1:
        return tuple(round(c * k) for c in rgb)
    return tuple(round(c + (255 - c) * (k - 1)) for c in rgb)


def blush(rgb, k=0.35):
    """A skin tone, rosier."""
    return (round(rgb[0] + (214 - rgb[0]) * k * 0.6), round(rgb[1] + (84 - rgb[1]) * k), round(rgb[2] + (74 - rgb[2]) * k))


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------------------- rings and shells


def rr(z, hw, hf, hb=None, r=0.16, k=2, cx=0.0, cy=0.0, mids=0, belly=0.0):
    """A horizontal rounded-rectangle ring, k + 1 points a corner. `mids` extra points along the
    front and the back, where `belly` swells the front out."""
    hb = hf if hb is None else hb
    r = min(r, hw * 0.98, hf * 0.98, hb * 0.98)
    pts = []

    def swell(x):
        return belly * max(0.0, 1 - (x / max(hw - r, 1e-6)) ** 2)

    for corner, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        hd = hf if sy > 0 else hb
        ox, oy = sx * (hw - r), sy * (hd - r)
        for i in range(k + 1):
            a = math.radians(corner * 90 + 90 * i / k)
            pts.append((cx + ox + r * math.cos(a), cy + oy + r * math.sin(a), z))
        if corner in (0, 2):
            for m in range(mids):
                t = (m + 1) / (mids + 1)
                x = lerp(sx * (hw - r), -sx * (hw - r), t)
                pts.append((cx + x, cy + (hf + swell(x) if corner == 0 else -hb), z))
    return pts


def tubeshell(piece, rows, r=0.12, k=None, cx=0.0, cy=0.0):
    """A limb shell: rows of (z, hw[, hd[, cx[, cy]]]) joined up. Its corners are only as round as keeps
    the body part's own corners inside."""
    k = k or (2 if r >= 0.17 else 1)
    rings = []
    for row in rows:
        z, hw = row[0], row[1]
        hd = row[2] if len(row) > 2 else hw
        x = row[3] if len(row) > 3 else cx
        y = row[4] if len(row) > 4 else cy
        snug = min(hw, hd) - 0.488 - max(abs(x), abs(y)) * 0.5
        rings.append(rr(z, hw, hd, r=r if snug < 0 else min(r, max(0.05, snug * (2.0 if k == 1 else 3.2))), k=k, cx=x, cy=y))
    piece.loft(rings)


def cuff(piece, z, r0, h=0.2, bulge=0.05, flare=0.02, hd=None, cx=0.0, cy=0.0, r=0.12, k=1):
    """A turned-up cuff, hem or strap round a limb, `h` tall, centred on z."""
    hd = r0 if hd is None else hd
    tubeshell(piece, [(z - h / 2, r0 + bulge, hd + bulge, cx, cy), (z + h / 2, r0 + bulge + flare, hd + bulge + flare, cx, cy)], r=r, k=k)


class Shell:
    """A torso-like shell: rows of (z, half width, front depth, back depth, belly)."""

    def __init__(self, rows, r=0.2, k=2, mids=None):
        # (a flat front needs no points along it to swell)
        mids = (3 if max(row[4] for row in rows) > 0.13 else 1) if mids is None else mids
        self.rows, self.r, self.k, self.mids = rows, r, k, mids

    def at(self, z):
        rows = self.rows
        if z <= rows[0][0]:
            return rows[0][1:]
        for a, b in zip(rows, rows[1:]):
            if z <= b[0]:
                t = (z - a[0]) / max(b[0] - a[0], 1e-6)
                return tuple(lerp(p, q, t) for p, q in zip(a[1:], b[1:]))
        return rows[-1][1:]

    def ring(self, z, off=0.0):
        hw, hf, hb, belly = self.at(z)
        return rr(z, hw + off, hf + off, hb + off, r=self.r + off * 0.5, k=self.k, mids=self.mids, belly=belly)

    def build(self, piece, off=0.0, z0=None, z1=None):
        lo = self.rows[0][0] if z0 is None else z0
        hi = self.rows[-1][0] if z1 is None else z1
        zs = [lo] + [row[0] for row in self.rows if lo + 0.02 < row[0] < hi - 0.02] + [hi]
        piece.loft([self.ring(z, off) for z in zs])

    def band(self, piece, z0, z1, off):
        """A strip round the shell (hems, belts, stripes)."""
        self.build(piece, off, z0, z1)

    def front(self, x, z, off=0.0):
        hw, hf, hb, belly = self.at(z)
        hw, hf, r = hw + off, hf + off, self.r + off * 0.5
        e = abs(x) - (hw - r)
        if e <= 0:
            return hf + belly * max(0.0, 1 - (x / (hw - r)) ** 2)
        return hf - r + math.sqrt(max(0.0, r * r - e * e))

    def back(self, x, z, off=0.0):
        hw, hf, hb, belly = self.at(z)
        hw, hb, r = hw + off, hb + off, self.r + off * 0.5
        e = abs(x) - (hw - r)
        if e <= 0:
            return -hb
        return -(hb - r + math.sqrt(max(0.0, r * r - e * e)))

    def refine(self, rows, z_of, mix):
        """Adds rows where the shell's own rows bend, so what lies on it doesn't cut through."""
        out = []
        for a, b in zip(rows, rows[1:]):
            out.append(a)
            za, zb = z_of(a), z_of(b)
            for z in sorted((r[0] for r in self.rows[1:-1]), reverse=za > zb):
                k = (z - za) / (zb - za) if abs(zb - za) > 1e-6 else -1
                if 0.12 < k < 0.88:
                    out.append(mix(a, b, k))
        return out + [rows[-1]]

    def sheet(self, piece, rows, off=0.05, t=None, back=False):
        """A patch of cloth on the front (or back): rows of (z, [x...])."""
        t = off + 0.02 if t is None else t
        out = []
        rows = self.refine(rows, lambda r: r[0], lambda a, b, k: (lerp(a[0], b[0], k), [lerp(x, y, k) for x, y in zip(a[1], b[1])]))
        for z, xs in rows:
            if back:
                out.append([(x, self.back(x, z, off), z) for x in xs])
            else:
                out.append([(x, self.front(x, z) + off, z) for x in xs])
        sheet(piece, out, -t if back else t)

    def strap(self, piece, pts, width=0.12, off=0.06, t=0.08, back=False):
        """A strap along (x, z) points on the front or back."""
        rings = []
        pts = self.refine(pts, lambda p: p[1], lambda a, b, k: (lerp(a[0], b[0], k), lerp(a[1], b[1], k)))
        for i, (x, z) in enumerate(pts):
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            dx, dz = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dz) or 1
            nx, nz = -dz / length * width / 2, dx / length * width / 2
            ring = []
            for s in (-1, 1):
                px, pz = x + nx * s, z + nz * s
                y = self.back(px, pz) - off if back else self.front(px, pz) + off
                ring.append((px, y, pz))
            for s in (1, -1):
                px, pz = x + nx * s, z + nz * s
                y = self.back(px, pz) - off + t if back else self.front(px, pz) + off - t
                ring.append((px, y, pz))
            rings.append(ring)
        piece.loft(rings)


def sheet(piece, rows, t, axis=1):
    """A slab of cloth from rows of points; the other face is `t` further along -axis."""
    rings = []
    for row in rows:
        other = []
        for p in reversed(row):
            q = list(p)
            q[axis] -= t
            other.append(tuple(q))
        rings.append(list(row) + other)
    piece.loft(rings)


def linx(x0, x1, n):
    return [lerp(x0, x1, i / (n - 1)) for i in range(n)]


def bead(piece, at, r, seg=6, squash=(1, 1, 1)):
    """A cheap round stud (seg 6: 24 triangles)."""
    x, y, z = at
    sx, sy, sz = squash
    rings = [[(x + r * sx * c * math.cos(a), y + r * sy * c * math.sin(a), z + r * sz * h) for a in (j / seg * TAU for j in range(seg))] for c, h in (((0.8, -0.6), (0.8, 0.55)) if seg <= 5 else ((0.5, -0.9), (1.0, -0.1), (0.65, 0.75)))]
    piece.loft(rings, tip=(x, y, z + r * sz))


def ring_mid(ring):
    n = len(ring)
    return tuple(sum(p[i] for p in ring) / n for i in range(3))


def disc(piece, at, r, t=0.04, seg=8, facing="y", rz=None, dome=0.0):
    """A button or boss: a short cylinder with a pointed (dome) top, standing on a surface facing +Y, -Y,
    +X or +Z."""
    x, y, z = at
    rz = r if rz is None else rz

    def ring(d, k):
        out = []
        for j in range(seg):
            a = j / seg * TAU
            u, v = math.cos(a) * r * k, math.sin(a) * rz * k
            if facing == "y":
                out.append((x + u, y + d, z + v))
            elif facing == "-y":
                out.append((x + u, y - d, z + v))
            elif facing == "x":
                out.append((x + d, y + u, z + v))
            else:
                out.append((x + u, y + v, z + d))
        return out

    rings = [ring(-0.02, 1), ring(t * 0.6, 1)]
    piece.loft(rings, tip=ring_mid(ring(t + dome * 0.01, 0)))


def loop(piece, centre, r, thick, seg=10, sides=4, facing="y", rz=None, a0=0.0, a1=360.0):
    """A ring (or arc) of tube standing across an axis."""
    x, y, z = centre
    rz = r if rz is None else rz
    pts = []
    for j in range(seg + 1):
        a = math.radians(lerp(a0, a1, j / seg))
        u, v = math.cos(a) * r, math.sin(a) * rz
        pts.append((x + u, y, z + v) if facing == "y" else (x, y + u, z + v) if facing == "x" else (x + u, y + v, z))
    piece.tube(pts, [thick] * len(pts), sides=sides)


# ------------------------------------------------------------------------------- heads


class Skull:
    """A head shape: superellipse rows of (z, half width, front, back) that enclose the R15 head."""

    def __init__(self, rows, n=3.3, cy=0.0):
        self.rows, self.n, self.cy = rows, n, cy

    def at(self, z):
        rows = self.rows
        if z <= rows[0][0]:
            return rows[0][1:4]
        for a, b in zip(rows, rows[1:]):
            if z <= b[0]:
                t = (z - a[0]) / (b[0] - a[0])
                return tuple(lerp(p, q, t) for p, q in zip(a[1:4], b[1:4]))
        return rows[-1][1:4]

    def y(self, x, z, off=0.0):
        hw, hf, _ = self.at(z)
        k = max(0.0, 1 - min(1.0, abs(x) / hw) ** self.n)
        return self.cy + hf * k ** (1 / self.n) + off

    def x(self, y, z, off=0.0):
        hw, hf, hb = self.at(z)
        hd = hf if y > 0 else hb
        k = max(0.0, 1 - min(1.0, abs(y - self.cy) / hd) ** self.n)
        return hw * k ** (1 / self.n) + off

    def ring(self, z, off=0.0, seg=20):
        hw, hf, hb = self.at(z)
        pts = []
        for j in range(seg):
            a = j / seg * TAU
            c, s = math.cos(a), math.sin(a)
            pts.append(((hw + off) * se(c, self.n), self.cy + ((hf if s > 0 else hb) + off) * se(s, self.n), z))
        return pts

    def build(self, piece, seg=18, tip=None):
        piece.loft([self.ring(row[0], seg=seg) for row in self.rows], tip=tip)

    def arc(self, z, off, thick, a0, a1, steps=12):
        """A C-shaped cross-section hugging the skull (hair, beards, straps), degrees, 90 = front."""
        hw, hf, hb = self.at(z)
        angles = [lerp(a0, a1, i / steps) for i in range(steps + 1)]

        def p(a, o):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            return ((hw + o) * se(c, self.n), self.cy + ((hf if s > 0 else hb) + o) * se(s, self.n), z)

        return [p(a, off) for a in angles] + [p(a, off - thick) for a in reversed(angles)]

    def wrap(self, piece, rows, thick=0.1, steps=12):
        """Hair or cloth round the head, open at the front: rows of (z, offset, a0) where the ring
        runs from a0 degrees (90 = front, 0 = right) round the back to its mirror."""
        piece.loft([self.arc(z, off, thick, a0, -180 - a0, steps) for z, off, a0 in rows])

    def patch(self, piece, cx, cz, rx, rz, base, depth, seg=10, rings=1, rot=0.0, under=None):
        """A domed oval lying on the face (`under`: its sides go straight down to that height)."""
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))

        def p(u, v, h):
            x, z = cx + u * ca - v * sa, cz + u * sa + v * ca
            return (x, self.y(x, z) + h, z)

        loops = []
        for i in range(rings + 1):
            t = i / (rings + 1) * math.pi / 2
            loops.append([p(rx * math.cos(t) * math.cos(a), rz * math.cos(t) * math.sin(a), base + depth * math.sin(t)) for a in (j / seg * TAU for j in range(seg))])
        if under is not None:
            loops.insert(0, [(x, y - base + under, z) for x, y, z in loops[0]])
        piece.loft(loops, tip=p(0, 0, base + depth))

    def line(self, piece, pts, radii, off=0.02, sides=5, flat=1.0):
        """A tube along (x, z) points on the face (brows, mouths, moustaches)."""
        path = [(x, self.y(x, z) + off, z) for x, z in pts]
        piece.tube(path, radii, sides=sides)

    def shape(self, piece, outline, base=-0.05, height=0.02):
        """A flat shape on the face from a closed (x, z) outline."""
        piece.loft([[(x, self.y(x, z) + base, z) for x, z in outline], [(x, self.y(x, z) + height, z) for x, z in outline]])


# (the head models are made a bit bigger than the part, see HEAD_SCALE, so these can be round)
HEAD_SCALE, HEAD_PIVOT = 1.17, -0.55


def ROUND():
    return Skull([(-0.7, 0.34, 0.42, 0.36), (-0.62, 0.52, 0.57, 0.46), (-0.45, 0.66, 0.67, 0.6), (-0.16, 0.71, 0.69, 0.65), (0.15, 0.68, 0.67, 0.65), (0.42, 0.645, 0.645, 0.64)], n=2.7)


def SOFT():
    return Skull([(-0.71, 0.26, 0.42, 0.32), (-0.62, 0.43, 0.55, 0.44), (-0.42, 0.61, 0.655, 0.6), (-0.12, 0.68, 0.67, 0.64), (0.15, 0.67, 0.665, 0.64), (0.42, 0.645, 0.645, 0.64)], n=2.6)


def SQUARE():
    return Skull([(-0.73, 0.42, 0.54, 0.36), (-0.63, 0.57, 0.66, 0.48), (-0.42, 0.67, 0.69, 0.6), (-0.12, 0.68, 0.67, 0.64), (0.15, 0.67, 0.66, 0.64), (0.42, 0.645, 0.645, 0.64)], n=3.1)


def LONG():
    return Skull([(-0.82, 0.2, 0.46, 0.28), (-0.68, 0.38, 0.58, 0.42), (-0.44, 0.58, 0.65, 0.58), (-0.12, 0.655, 0.665, 0.63), (0.15, 0.655, 0.655, 0.64), (0.42, 0.645, 0.645, 0.64)], n=2.6)


def ears(piece, skull, z=-0.03, y=-0.04, size=0.17):
    for side in (-1, 1):
        x = skull.x(y, z)
        rings = []
        for d, k in ((-0.08, 0.6), (0.07, 1.0), (0.12, 0.8)):
            rings.append([(side * (x + d), y - 0.1 * (d + 0.08) / 0.2 + size * 0.75 * k * math.cos(a), z + size * k * math.sin(a) * (1.12 if math.sin(a) > 0 else 0.95)) for a in (j / 7 * TAU for j in range(7))])
        piece.loft(rings, tip=(side * (x + 0.06), y - 0.06, z))


def face(skull, skin, *, eyes=(0.225, 0.02, 0.135, 0.175), eye_tilt=0.0, pupils=(0.085, 0.115), pupil_color=(48, 32, 26), look=(0.0, 0.0),
         brows=None, lash=False, nose=None, mouth=None, cheeks=None, freckles=False, ear=True, top=None, ear_z=-0.03, lower_lid=False):
    """The head's skin and its face. Returns the pieces: Face (head, ears), EyeWhites, Pupils, Lids,
    Brows, Nose, Mouth (and Teeth, Cheeks, Freckles)."""
    face_p = smooth("Face", skin)
    skull.build(face_p, tip=top)
    if ear:
        ears(face_p, skull, z=ear_z)
    whites, pupil, lids = smooth("EyeWhites", (250, 248, 244)), smooth("Pupils", pupil_color), smooth("Lids", shade(skin, 0.9))
    ex, ez, erx, erz = eyes
    for s in (-1, 1):
        x, tilt = s * ex, s * eye_tilt
        skull.patch(whites, x, ez, erx, erz, -0.03, 0.075, seg=11, rings=1, rot=tilt)
        px, pz = x + look[0] - s * 0.012, ez + look[1] - 0.008
        skull.patch(pupil, px, pz, pupils[0], pupils[1], 0.042, 0.02, seg=10, rings=0, rot=tilt, under=0.0)
        skull.patch(whites, px + pupils[0] * 0.36, pz + pupils[1] * 0.42, pupils[0] * 0.36, pupils[1] * 0.32, 0.066, 0.008, seg=6, rings=0, under=0.03)
        # closed lid: the whole eye covered, and a heavier upper lid whose edge makes the crease
        skull.patch(lids, x, ez, erx + 0.022, erz + 0.022, -0.035, 0.15, seg=9, rings=1, rot=tilt)
        skull.patch(lids, x, ez + erz * 0.2, erx + 0.032, erz * 0.86, -0.03, 0.172, seg=9, rings=1, rot=tilt)
    out = [face_p, whites, pupil, lids]
    b = {"z": 0.28, "len": 0.15, "r": 0.04, "tilt": 0.0, "arch": 0.04, "color": (60, 40, 30), "x": ex, "lift": (0, 0)}
    b.update(brows or {})
    brow = smooth("Brows", b["color"])
    for s in (-1, 1):
        lift = b["lift"][0 if s < 0 else 1]
        pts = []
        for u in (-1.0, -0.35, 0.35, 1.0):  # inner to outer
            pts.append((s * (b["x"] + u * b["len"]), b["z"] + lift + b["arch"] * (1 - u * u) + b["tilt"] * u))
        skull.line(brow, pts, [b["r"] * 0.85, b["r"] * 1.1, b["r"], b["r"] * 0.45], off=0.03, sides=4 if b["r"] < 0.05 else 5)
        if lash:
            lp = []
            for a in (125, 85, 45, 12):
                c, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
                lp.append((s * (ex + (erx + 0.012) * c), ez + (erz + 0.012) * sn))
            lp.append((s * (ex + erx + 0.06), ez + 0.085))
            skull.line(brow, lp, [0.01, 0.022, 0.028, 0.028, 0.008], off=0.02, sides=3)
    out.append(brow)
    n = {"kind": "button", "z": -0.13, "size": 0.1, "color": blush(skin, 0.22)}
    n.update(nose or {})
    np_ = smooth("Nose", n["color"])
    k, z, size = n["kind"], n["z"], n["size"]
    y = skull.y(0, z)
    if k == "button":
        np_.ball(size, at=(0, y + size * 0.35, z), squash=(1.15, 0.9, 0.9), subdiv=2)
    elif k == "bulb":
        np_.ball(size, at=(0, y + size * 0.55, z), squash=(1.2, 0.95, 0.95), subdiv=2)
        np_.loft([[(x * size, skull.y(0, z) - 0.03, z) for x in (-0.6, 0.6)] + [(size * 0.35, y + size * 0.8, z + size * 0.4), (-size * 0.35, y + size * 0.8, z + size * 0.4)],
                  [(x * size, skull.y(0, z + size * 2) - 0.03, z + size * 2.2) for x in (-0.35, 0.35)] + [(size * 0.2, y + 0.03, z + size * 2.1), (-size * 0.2, y + 0.03, z + size * 2.1)]])
    elif k == "long":
        rows = [(z + size * 2.4, 0.3, 0.012), (z + size * 0.9, 0.48, 0.6), (z - size * 0.25, 0.85, 1.25), (z - size * 0.75, 0.6, 0.95)]
        np_.loft([[(size * w, y - 0.04, zz), (size * w * 0.55, y + size * d, zz), (-size * w * 0.55, y + size * d, zz), (-size * w, y - 0.04, zz)] for zz, w, d in rows])
    elif k == "broad":
        np_.ball(size, at=(0, y + size * 0.4, z), squash=(1.0, 0.95, 0.85), subdiv=2)
        for s in (-1, 1):
            bead(np_, (s * size * 0.85, y + size * 0.15, z - size * 0.15), size * 0.6)
    elif k == "upturned":
        rows = [(z + size * 1.5, 0.3, 0.1), (z + size * 0.5, 0.55, 0.6), (z - size * 0.1, 0.85, 1.15), (z - size * 0.65, 0.7, 0.7)]
        np_.loft([[(size * w, y - 0.04, zz), (size * w * 0.6, y + size * d, zz), (-size * w * 0.6, y + size * d, zz), (-size * w, y - 0.04, zz)] for zz, w, d in rows])
    out.append(np_)
    m = {"kind": "smile", "z": -0.34, "w": 0.2, "curve": 0.07, "color": (112, 44, 40), "r": 0.026, "shift": 0.0, "tilt": 0.0}
    m.update(mouth or {})
    mp = smooth("Mouth", m["color"])
    w, mz, c, sx = m["w"], m["z"], m["curve"], m["shift"]
    if m["kind"] == "smile":
        pts = [(sx + u * w, mz + c * u * u + m["tilt"] * u) for u in (-1, -0.6, -0.2, 0.2, 0.6, 1)]
        skull.line(mp, pts, [m["r"] * 0.6, m["r"], m["r"], m["r"], m["r"], m["r"] * 0.6], off=0.012)
    elif m["kind"] in ("grin", "open"):
        depth = m.get("depth", 0.15)
        up = [(sx + u * w, mz + c * u * u + m["tilt"] * u) for u in (-1, -0.5, 0, 0.5, 1)]
        low = [(sx + u * w, mz + c * u * u + m["tilt"] * u - depth * (1 - u * u) ** 0.6) for u in (0.75, 0.4, 0, -0.4, -0.75)]
        skull.shape(mp, up + low, -0.05, 0.022)
        teeth = smooth("Teeth", (250, 246, 236))
        tw = w * 0.78
        t_up = [(sx + u * tw, mz + c * u * u + m["tilt"] * u - 0.018) for u in (-1, -0.5, 0, 0.5, 1)]
        t_low = [(sx + u * tw * 0.86, mz + c * u * u + m["tilt"] * u - 0.018 - depth * 0.34) for u in (1, 0.4, -0.4, -1)]
        skull.shape(teeth, t_up + t_low, 0.0, 0.04)
        out.append(teeth)
        if m["kind"] == "open":
            tongue = smooth("Tongue", (214, 104, 96))
            skull.patch(tongue, sx, mz - depth * 0.74, w * 0.5, depth * 0.26, -0.01, 0.055, seg=8, rings=1)
            out.append(tongue)
    elif m["kind"] == "lips":
        up = [(sx + u * w, mz + c * u * u) for u in (-1, -0.5, 0, 0.5, 1)]
        low = [(sx + u * w, mz + c * u * u) for u in (-1, -0.4, 0.4, 1)]
        skull.line(mp, [(x, z + 0.018 - (0.006 if abs(x - sx) < 0.01 else 0)) for x, z in up], [0.008, 0.03, 0.026, 0.03, 0.008], off=0.012)
        skull.line(mp, [(x, z - 0.02) for x, z in low], [0.008, 0.036, 0.036, 0.008], off=0.012)
    if m["kind"] != "none":
        out.append(mp)
    if cheeks:
        ck = smooth("Cheeks", cheeks.get("color", blush(skin, 0.45)))
        for s in (-1, 1):
            skull.patch(ck, s * cheeks.get("x", 0.42), cheeks.get("z", -0.2), cheeks.get("rx", 0.12), cheeks.get("rz", 0.1), -0.02, cheeks.get("h", 0.02) + 0.02, seg=8, rings=1)
        out.append(ck)
    if freckles:
        fr = smooth("Freckles", shade(blush(skin, 0.3), 0.8))
        for s in (-1, 1):
            for x, z in ((0.2, -0.19), (0.29, -0.23), (0.37, -0.18), (0.3, -0.14)):
                skull.patch(fr, s * x, z, 0.032, 0.03, -0.01, 0.028, seg=5, rings=0)
        out.append(fr)
    return out


def moustache(piece, skull, pts, radii, off=0.06, sides=6):
    """Both halves of a moustache from the right half's (x, z) points."""
    for s in (-1, 1):
        path = [(s * x, skull.y(x, z) + off + o, z) for x, z, o in (p if len(p) == 3 else (*p, 0.0) for p in pts)]
        piece.tube(path[:-1], radii[:-1], sides=sides, tip=path[-1]) if radii[-1] == 0 else piece.tube(path, radii, sides=sides)


def lock(piece, pts, radii, sides=5):
    """A tapered lock of hair ending in a point."""
    piece.tube(pts[:-1], radii, sides=sides, tip=pts[-1])


def cap_dome(piece, rows, seg=16, n=2.6, tip=None):
    """A hat crown: rows of (z, rx, ry, cx, cy)."""
    rings = []
    for z, rx, ry, cx, cy in rows:
        rings.append([(cx + rx * se(math.cos(a), n), cy + ry * se(math.sin(a), n), z) for a in (j / seg * TAU for j in range(seg))])
    piece.loft(rings, tip=tip)


def brim(piece, rows, seg=20, n=2.2, cy=0.0, wave=None):
    """A hat brim: an annulus of (r inner, z inner) to (r outer, z outer), top and bottom, as a closed
    loft; rows of (rx, ry, z_top, z_bottom) from the inside out. `wave(a)` lifts the edge."""
    rings = []
    last = len(rows) - 1
    order = [(i, 2) for i in range(len(rows))] + [(i, 3) for i in reversed(range(len(rows)))]
    for i, which in order:
        rx, ry = rows[i][0], rows[i][1]
        z = rows[i][which]
        ring = []
        for j in range(seg):
            a = j / seg * TAU
            lift = wave(a) * (i / last) if wave else 0.0
            ring.append((rx * se(math.cos(a), n), cy + ry * se(math.sin(a), n), z + lift))
        rings.append(ring)
    piece.loft(rings)


def visor(piece, rx, ry, reach, z, drop, a0=20, a1=160, thick=0.06, steps=8, cy=0.0, n=2.6):
    """A cap's peak: a crescent standing out of the front."""
    rings = []
    for i in range(steps + 1):
        a = lerp(a0, a1, i / steps)
        k = math.sin(math.pi * i / steps) ** 0.6
        ix, iy = pt(a, rx, ry, n, cy=cy)
        ox, oy = pt(a, rx + reach * k * 0.45 + 0.02, ry + reach * k + 0.02, n, cy=cy)
        zz = z - drop * k
        rings.append([(ix, iy, z + thick / 2), (ox, oy, zz + thick / 2), (ox, oy, zz - thick / 2), (ix, iy, z - thick / 2)])
    piece.loft(rings)


def beard(piece, skull, top, bottom, off, steps=12, rows=3, half=100, thick=0.1, forward=0.0):
    """A beard round the jaw: top(u) and bottom(u) are its edges' heights from ear (u = -1) to ear (1),
    off(u, v) how far it stands off the skin (v = 0 top, 1 bottom)."""
    rings = []
    us = linx(-1, 1, steps + 1)
    for i in range(rows + 1):
        v = i / rows

        def p(u, o):
            a = math.radians(90 - half * u)
            z = lerp(top(u), bottom(u), v)
            hw, hf, hb = skull.at(max(z, -0.52))
            c, s = math.cos(a), math.sin(a)
            lead = forward * v * max(0.0, 1 - u * u)
            return ((hw + o) * se(c, skull.n), skull.cy + ((hf if s > 0 else hb) + o) * se(s, skull.n) + lead, z)

        rings.append([p(u, off(u, v)) for u in us] + [p(u, off(u, v) - thick) for u in reversed(us)])
    piece.loft(rings)


def feather(piece, pts, width, thick=0.05, up=(0, 0, 1)):
    """A feather along points: a leaf with a raised spine, ending in a point. The blade lies across
    `up` (a direction roughly square to the path)."""
    vs = [Vector(p) for p in pts]
    up = Vector(up)
    rings = []
    n = len(vs) - 1
    for i, v in enumerate(vs[:-1]):
        d = (vs[i + 1] - vs[max(i - 1, 0)]).normalized()
        side = d.cross(up).normalized()
        nrm = side.cross(d).normalized()
        w = width * (0.25 + 0.75 * math.sin(math.pi * min(1.0, (i + 0.45) / n)))
        rings.append([tuple(v + side * w), tuple(v + nrm * thick), tuple(v - side * w), tuple(v - nrm * thick)])
    piece.loft(rings, tip=tuple(vs[-1]))


def tilt(pieces, rot, pivot, move=(0, 0, 0)):
    """Turns pieces (whole) about a point, degrees about x, y, z, then moves them."""
    m = Matrix.Translation(move) @ Matrix.Translation(pivot) @ euler(rot) @ Matrix.Translation([-c for c in pivot])
    for p in pieces if isinstance(pieces, (list, tuple)) else [pieces]:
        bmesh.ops.transform(p.bm, matrix=m, verts=p.bm.verts)


def goggle(piece, at, r, depth, seg=10, inner=0.75):
    """A ring standing out along +Y."""
    x, y, z = at
    rings = []
    for d, k in ((-0.06, 1.0), (depth, 1.0), (depth, inner), (depth * 0.4, inner)):
        rings.append([(x + r * k * math.cos(a), y + d, z + r * k * math.sin(a)) for a in (j / seg * TAU for j in range(seg))])
    piece.loft(rings)


# ------------------------------------------------------------------------------- limbs


def fingers(piece):
    """Right hand: three chunky fingers and a thumb under the hand box, half closed."""
    for y in (0.335, 0.0, -0.335):
        piece.loft([rr(-0.06, 0.455, 0.148, r=0.06, k=1, cx=0.0, cy=y), rr(-0.4, 0.33, 0.14, r=0.06, k=1, cx=-0.06, cy=y * 0.97)])
    piece.loft([rr(0.02, 0.14, 0.11, r=0.05, k=1, cx=-0.26, cy=0.5), rr(-0.31, 0.11, 0.1, r=0.05, k=1, cx=-0.24, cy=0.53)])


def palm(piece):
    """Right hand: a glove's body over the hand box."""
    tubeshell(piece, [(0.2, 0.5, 0.52), (0.12, 0.535, 0.555), (-0.2, 0.5, 0.52)], r=0.1)


def bare_hand(skin):
    p = smooth("Hand", skin)
    fingers(p)
    return p


def glove(color, name="Glove", material="Fabric"):
    p = part(name, material, color)
    palm(p)
    fingers(p)
    return p


def forearm(piece, strong=0.0, z1=0.32):
    """Right lower arm: a rounded bare forearm over the arm box."""
    tubeshell(piece, [(-0.58, 0.49), (-0.53, 0.53), (0.1, 0.535 + strong), (z1, 0.525 + strong * 0.6)], r=0.12)


def sleeve(piece, z0=-0.62, r0=0.575, r1=0.565, mid=None, top=0.72):
    """Right upper arm: a sleeve from the shoulder down to z0."""
    rows = [(z0, r0)]
    if mid:
        rows.append(mid)
    rows += [(top - 0.14, r1), (top - 0.04, r1 - 0.08), (top, r1 - 0.2)]
    tubeshell(piece, rows, r=0.14)


def oval(y, hw, zb, zt, seg=10, n=5.0, cx=0.0):
    """A ring standing across Y, flat-bottomed, from zb up to zt (shoes)."""
    pts = []
    zc, hh = (zb + zt) / 2, (zt - zb) / 2
    for j in range(seg):
        a = j / seg * TAU + (0 if seg == 10 else TAU / seg / 2)
        c, s = math.cos(a), math.sin(a)
        k = 9.0 if s < 0 else n
        pts.append((cx + hw * se(c, k), y, zc + hh * se(s, k)))
    return pts


def shoe(piece, sole=None, toe=0.72, top=0.22, back=-0.55, width=0.56, toe_w=0.42, toe_h=0.06, seg=10, tip=None):
    """Right foot: a chunky shoe over the foot box."""
    b = -0.18
    rows = [(back, width * 0.96, b, top - 0.02), (0.14, width + 0.01, b, top), (0.52, max(0.54, toe_w + 0.08), b, max(0.2, toe_h + 0.1)), (toe, toe_w * 0.72, b + 0.02, toe_h - 0.02)]
    piece.loft([oval(y, w, zb, zt, seg=seg) for y, w, zb, zt in rows], tip=tip)
    if sole is not None:
        z = -0.225
        sole.loft([oval(back - 0.02, width * 0.93, z, z + 0.1, seg=8), oval(toe * 0.5, width + 0.03, z, z + 0.1, seg=8), oval(toe + 0.02, toe_w * 0.75, z, z + 0.1, seg=8)])


def legging(piece, r0=0.56, r1=0.56, z0=-0.7, z1=0.64):
    """Right upper leg: a trouser leg."""
    tubeshell(piece, [(z0, r0), (z1, r1)], r=0.11)


def shin(piece, r0=0.55, r1=0.53, z0=-0.7, z1=0.66, mid=None):
    """Right lower leg: a trouser leg or boot shaft (its top hides inside the thigh's)."""
    rows = [(z0, r0)]
    if mid:
        rows.append(mid)
    rows += [(z1, r1)]
    tubeshell(piece, rows, r=0.1)


def panel(piece, x0, x1, z_top, z_bot, y_top, y_bot, t=0.07, n=5, curve=0.05, round_=0.05, rows=3, side=1):
    """A hanging panel on the front (side=1) or back (-1) of a thigh: a cloth slab that curves back at
    its edges, its bottom corners rounded."""
    out = []
    for i in range(rows + 1):
        v = i / rows
        z = lerp(z_top, z_bot, v)
        y = lerp(y_top, y_bot, v)
        row = []
        for u in linx(-1, 1, n):
            x = lerp(x0, x1, (u + 1) / 2)
            zz = z + (round_ * abs(u) ** 3 if i == rows else 0)
            row.append((x, side * (y - curve * u * u), zz))
        out.append(row)
    if side < 0:
        t = -t
    sheet(piece, out, t)


def skirt(piece, rows, inner=0.492, t=0.07, steps=8, n=4.0, back=True, front=True):
    """Right upper leg: an over-skirt panel wrapped round the outside of the thigh from the middle of
    the body in front to the middle behind (so the legs still walk). Rows of (z, rx, ry front, ry back,
    cx)."""
    rings = []
    for z, rx, rf, rb, cx in rows:
        k = min(0.98, (inner + cx) / rx) ** (n / 2)
        edge = 180 - math.degrees(math.acos(k))
        a0, a1 = edge if front else 10, -edge if back else -10

        def p(a, o):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            return (cx + (rx + o) * se(c, n), ((rf if s > 0 else rb) + o) * se(s, n), z)

        angles = [lerp(a0, a1, i / steps) for i in range(steps + 1)]
        rings.append([p(a, 0) for a in angles] + [p(a, -t) for a in reversed(angles)])
    piece.loft(rings)
