"""The hub town's buildings: the general store, the forge, the appraiser, three town houses, the
harbour warehouse and the dungeon portal on its dais.

A building's origin is the middle of its ground-floor front wall face at ground level. Its front is
+Y and it runs back along -Y. The shop, forge and appraiser are walk-in: COLLIDERS has their walls,
floors, counters and big furniture as boxes (Blender axes, `at` is the centre) and POINTS the spots
the game uses (where the customer and the keeper stand, the doorway, hearth, chimney tops). The
pieces themselves never collide.

How it's built: a `Kit` hands out one Piece per palette entry (PAL), so everything of one material
and colour in a building ends up in one mesh, and `with k.at(...)` moves whatever is drawn inside.
Walls are drawn as elevations: local X to the side, Z up, the wall's face at y = 0 looking along +Y
(see `face`). Faces of different pieces never share a plane (blender/clipcheck.py checks it).
"""

import math
from contextlib import contextmanager

import bmesh
from mathutils import Matrix, Vector

from lowpoly import Piece, euler, rng_for

TAU = math.tau

# name: (material, colour, variant, transparency)
PAL = {
    "Limestone": ("Limestone", (206, 196, 178)),
    "Shade": ("Limestone", (178, 166, 150)),
    "DarkStone": ("Slate", (118, 112, 106)),
    "Flags": ("Slate", (150, 142, 132)),
    "Plaster": ("Plaster", (244, 236, 220)),
    "Oak": ("Wood", (92, 62, 42)),
    "Char": ("Wood", (70, 54, 46)),
    "Honey": ("WoodPlanks", (168, 118, 70)),
    "Weathered": ("WoodPlanks", (138, 112, 86)),
    "Tarred": ("WoodPlanks", (88, 72, 60)),
    "TarredDark": ("WoodPlanks", (74, 60, 52)),
    "Roof": ("ClayRoofTiles", (176, 74, 56)),
    "RoofDark": ("ClayRoofTiles", (150, 58, 46)),
    "RoofLight": ("ClayRoofTiles", (198, 96, 70)),
    "Slate": ("RoofShingles", (54, 78, 120)),
    "SlateDark": ("RoofShingles", (42, 62, 100)),
    "SlateLight": ("RoofShingles", (70, 96, 138)),
    "Brick": ("Brick", (170, 92, 70)),
    "BrickDark": ("Brick", (138, 74, 60)),
    "Red": ("Fabric", (196, 60, 58)),
    "Cream": ("Fabric", (240, 230, 210)),
    "Navy": ("Wood", (54, 78, 120)),
    "NavyDark": ("Wood", (42, 62, 100)),
    "NavyCloth": ("Fabric", (54, 78, 120)),
    "Velvet": ("Fabric", (132, 46, 92)),
    "Teal": ("Wood", (44, 118, 120)),
    "Brass": ("Metal", (226, 180, 72), "Gold"),
    "Iron": ("Metal", (48, 46, 52)),
    "Steel": ("Metal", (176, 182, 192), "HammeredSteel"),
    "Glass": ("Glass", (96, 150, 190), None, 0.35),
    "Clear": ("Glass", (206, 232, 244), None, 0.8),
    "Dark": ("SmoothPlastic", (46, 42, 50)),
    "Lit": ("SmoothPlastic", (255, 206, 120)),
    "Leaf": ("LeafyGrass", (88, 150, 66)),
    "LeafDark": ("LeafyGrass", (66, 124, 58)),
    "LeafLight": ("LeafyGrass", (124, 178, 78)),
    "Pink": ("SmoothPlastic", (238, 130, 160)),
    "Yellow": ("SmoothPlastic", (250, 208, 84)),
    "White": ("SmoothPlastic", (246, 242, 234)),
    "Violet": ("SmoothPlastic", (164, 120, 214)),
    "Crimson": ("SmoothPlastic", (206, 66, 62)),
    "Leather": ("Leather", (140, 92, 58), "GrainLeather"),
    "Rope": ("Fabric", (186, 156, 106)),
    "Soil": ("Ground", (92, 66, 48)),
    "Bread": ("SmoothPlastic", (206, 148, 82)),
}

GLOW = (255, 214, 140)


# =============================================================================== the kit of pieces


class KitPiece(Piece):
    """A Piece whose shapes come out moved by its kit's current matrix."""

    kit = None

    def _m(self, verts):
        m = self.kit.M
        if m is not None:
            for v in verts:
                v.co = m @ v.co
        return verts

    def box(self, *a, **kw):
        return self._m(super().box(*a, **kw))

    def cyl(self, *a, **kw):
        return self._m(super().cyl(*a, **kw))

    def ball(self, radius, at=(0, 0, 0), squash=(1, 1, 1), subdiv=1, rot=(0, 0, 0)):
        return self._m(super().ball(radius, at, squash, subdiv, rot))

    def poly(self, *a, **kw):
        return self._m(super().poly(*a, **kw))

    def poly_yz(self, *a, **kw):
        return self._m(super().poly_yz(*a, **kw))

    def loft(self, *a, **kw):
        return self._m(super().loft(*a, **kw))

    def build(self):
        """Builds the mesh, then turns any part that came out inside out the right way round (the
        open-backed shapes can fool Blender's own normal fixing)."""
        obj = super().build()
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        seen, flip = set(), []
        for f in bm.faces:
            if f in seen:
                continue
            seen.add(f)
            island, stack = [], [f]
            while stack:
                g = stack.pop()
                island.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen:
                            seen.add(h)
                            stack.append(h)
            rim = {v for g in island for e in g.edges if len(e.link_faces) == 1 for v in e.verts}
            c = sum((v.co for v in rim), Vector()) / len(rim) if rim else island[0].verts[0].co.copy()
            volume = 0.0
            for g in island:
                vs = [v.co - c for v in g.verts]
                for i in range(1, len(vs) - 1):
                    volume += vs[0].dot(vs[i].cross(vs[i + 1]))
            if volume < 0:
                flip += island
        if flip:
            bmesh.ops.reverse_faces(bm, faces=flip)
            bm.to_mesh(obj.data)
        bm.free()
        return obj

    def shell(self, rings):
        """Like loft(), but without the first ring's cap: for shapes whose back is inside something."""
        vr = [[self.bm.verts.new(Vector(p)) for p in r] for r in rings]
        n = len(rings[0])
        for a, b in zip(vr, vr[1:]):
            for i in range(n):
                j = (i + 1) % n
                self.bm.faces.new((a[i], a[j], b[j], b[i]))
        self.bm.faces.new(vr[-1])
        return self._m([v for r in vr for v in r])

    def hoop(self, rings):
        """Rings joined one to the next and the last back to the first (a closed band)."""
        vr = [[self.bm.verts.new(Vector(p)) for p in r] for r in rings]
        n = len(rings[0])
        for a, b in zip(vr, vr[1:] + vr[:1]):
            for i in range(n):
                j = (i + 1) % n
                self.bm.faces.new((a[i], a[j], b[j], b[i]))
        return self._m([v for r in vr for v in r])


class Kit:
    """One piece per palette entry, made the first time it's used: k.Oak.box(...)."""

    def __init__(self):
        self.M = None
        self.made = {}

    def add(self, name, material=None, color=None, variant=None, transparency=0.0, light=None):
        if material is None:
            spec = PAL[name]
            material, color = spec[0], spec[1]
            variant = spec[2] if len(spec) > 2 else None
            transparency = spec[3] if len(spec) > 3 else 0.0
        p = KitPiece(name, material, color, collide="None", variant=variant, neon_light=light, transparency=transparency)
        p.kit = self
        self.made[name] = p
        return p

    def __getattr__(self, name):
        made = self.__dict__.get("made", {})
        if name in made:
            return made[name]
        if name in PAL:
            return self.add(name)
        raise AttributeError(name)

    def glow(self, name, reach, brightness=1.0, color=GLOW):
        """A Neon piece with one light at its middle."""
        return self.add(name, "Neon", color, light={"range": reach, "brightness": brightness})

    @contextmanager
    def at(self, x=0.0, y=0.0, z=0.0, rot=(0, 0, 0), s=1.0, m=None):
        old = self.M
        m = T(x, y, z, rot, s) if m is None else m
        self.M = m if old is None else old @ m
        yield
        self.M = old

    def pieces(self):
        return [p for p in self.made.values() if len(p.bm.verts)]


def T(x=0.0, y=0.0, z=0.0, rot=(0, 0, 0), s=1.0):
    """Scale, then turn (degrees), then move."""
    sc = Matrix.Diagonal((*s, 1.0)) if isinstance(s, (tuple, list)) else Matrix.Scale(s, 4)
    return Matrix.Translation((x, y, z)) @ euler(rot) @ sc


def face(k, side, w, y0, y1):
    """The elevation of one side of a block x -w..w, y y0 (back) .. y1 (front): centred, outward +Y."""
    d = (y0 + y1) / 2
    return {
        "front": k.at(0, y1, 0),
        "back": k.at(0, y0, 0, rot=(0, 0, 180)),
        "right": k.at(w, d, 0, rot=(0, 0, -90)),
        "left": k.at(-w, d, 0, rot=(0, 0, 90)),
    }[side]


# =============================================================================== shapes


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


def slab(piece, pts, y0, y1, c=0.0):
    """An outline drawn in X/Z, from y0 to y1 (the front), its front edges chamfered by c."""
    rings = [[(x, y0, z) for x, z in pts], [(x, y1 - c, z) for x, z in pts]]
    if c:
        rings.append([(x, y1, z) for x, z in inset(pts, c)])
    return piece.loft(rings)


def chip(piece, pts, y0, y1, c=0.08, back=False):
    """The same with its sides sloping all the way and (unless asked) no back: a bevelled block for 10
    triangles, to stand against or in something."""
    return (piece.loft if back else piece.shell)([[(x, y0, z) for x, z in pts], [(x, y1, z) for x, z in inset(pts, c)]])


def plate(piece, pts, z0, z1, c=0.0):
    """An outline drawn in X/Y lying flat from z0 to z1, its top edge chamfered by c."""
    rings = [[(x, y, z0) for x, y in pts], [(x, y, z1 - c) for x, y in pts]]
    if c:
        rings.append([(x, y, z1) for x, y in inset(pts, c)])
    return piece.loft(rings)


def rect(x0, x1, z0, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def arc(cx, cz, r, a0, a1, n):
    """n + 1 points along an arc (degrees)."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def cbox(piece, size, at=(0, 0, 0), rot=(0, 0, 0), c=0.08, taper=1.0):
    """A box with its top and bottom edges chamfered (28 triangles)."""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    m = Matrix.Translation(at) @ euler(rot)

    def r(d, z, q=1.0):
        return [tuple(m @ Vector(p)) for p in ((-hx * q + d, -hy * q + d, z), (hx * q - d, -hy * q + d, z), (hx * q - d, hy * q - d, z), (-hx * q + d, hy * q - d, z))]

    return piece.loft([r(c, -hz), r(0, -hz + c), r(0, hz - c, taper), r(c, hz, taper)])


def tbox(piece, x0, x1, y0, y1, z0, z1, c=0.08):
    """A box between two corners with its top edges chamfered (20 triangles)."""
    q = lambda d, z: [(x0 + d, y0 + d, z), (x1 - d, y0 + d, z), (x1 - d, y1 - d, z), (x0 + d, y1 - d, z)]
    return piece.loft([q(0, z0), q(0, z1 - c), q(c, z1)])


def bx(piece, x0, x1, y0, y1, z0, z1):
    return piece.box((x1 - x0, y1 - y0, z1 - z0), at=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def beam(piece, a, b, w, h=None, up=(0, 0, 1), over=0.0):
    """A square timber from a to b (3D), w wide and h tall (along `up`)."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    a, b = a - d * over, b + d * over
    u = Vector(up)
    s = d.cross(u).normalized() * (w / 2)
    t = s.cross(d).normalized() * ((h or w) / 2)
    return piece.loft([[tuple(p + s * i + t * j) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for p in (a, b)])


def board(piece, a, b, w, y0, y1, c=0.07, back=False):
    """A timber on an elevation, from a to b (x, z), w wide, standing from y0 out to y1 (give a
    free-standing one a back)."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    n = Vector((-d.y, d.x)) * (w / 2)
    pts = [tuple(a + n), tuple(a - n), tuple(b - n), tuple(b + n)]
    return chip(piece, pts, y0, y1, c, back)


def sweep(piece, path, profile, closed=False):
    """A profile [(u, y)] swept along a path drawn in X/Z; u is to the left of travel."""
    n, rings = len(path), []
    for i, (x, z) in enumerate(path):
        ns, pairs = [], []
        if i > 0 or closed:
            pairs.append((path[i - 1], path[i]))
        if i < n - 1 or closed:
            pairs.append((path[i], path[(i + 1) % n]))
        for a, b in pairs:
            d = Vector((b[0] - a[0], b[1] - a[1])).normalized()
            ns.append(Vector((-d.y, d.x)))
        m = ns[0] if len(ns) == 1 else (ns[0] + ns[1]) / max(0.4, 1 + ns[0].dot(ns[1]))
        rings.append([(x + m.x * u, y, z + m.y * u) for u, y in profile])
    return piece.hoop(rings) if closed else piece.loft(rings)


def bar(u0, u1, y0, y1, c=0.0):
    """A bar's cross-section for sweep(): from u0 to u1, y0 (back) to y1 (front, narrower by c)."""
    return [(u0, y0), (u1, y0), (u1 - c, y1), (u0 + c, y1)]


def lathe(piece, profile, at=(0, 0, 0), seg=8, rot=(0, 0, 0), tip=None, squash=(1, 1), spin=0.0):
    """A turned shape: profile [(radius, z)] spun round local Z. `tip` closes the top to a point."""
    m = Matrix.Translation(at) @ euler(rot)
    rings = [[tuple(m @ Vector((math.cos(i / seg * TAU + spin) * r * squash[0], math.sin(i / seg * TAU + spin) * r * squash[1], z))) for i in range(seg)] for r, z in profile]
    return piece.loft(rings, tip=tuple(m @ Vector((0, 0, tip))) if tip is not None else None)


def torus(piece, r, thick, at=(0, 0, 0), rot=(0, 0, 0), seg=10, sides=4, squash=(1, 1), part=None):
    """A ring lying flat round local Z (part=(from, to) degrees for part of one)."""
    m = Matrix.Translation(at) @ euler(rot)
    rings = []
    for i in range(seg if part is None else seg + 1):
        a = i / seg * TAU if part is None else math.radians(part[0] + (part[1] - part[0]) * i / seg)
        ring = []
        for j in range(sides):
            b = (j + 0.5) / sides * TAU
            rr = r + math.cos(b) * thick
            ring.append(tuple(m @ Vector((math.cos(a) * rr * squash[0], math.sin(a) * rr * squash[1], math.sin(b) * thick))))
        rings.append(ring)
    return piece.hoop(rings) if part is None else piece.loft(rings)


def chain(piece, a, b, size=0.3, thick=0.07, seg=6):
    """Chain links from a to b, alternate links turned a quarter."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    n = max(1, round((b - a).length / (size * 1.45)))
    ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
    u0 = d.cross(ref).normalized()
    for i in range(n):
        p = a + (b - a) * ((i + 0.5) / n)
        u, v = (u0, d.cross(u0)) if i % 2 else (d.cross(u0), u0)
        rings = []
        for q in range(seg):
            t = (q + 0.5) / seg * TAU
            c = p + d * math.cos(t) * size + u * math.sin(t) * size * 0.55
            rad = (d * math.cos(t) + u * math.sin(t)).normalized()
            rings.append([tuple(c + rad * math.cos(w) * thick + v * math.sin(w) * thick) for w in (0.5, 2.6, 4.7)])
        piece.hoop(rings)


def wall(piece, x0, x1, z0, z1, y0, y1, holes=(), back=True):
    """A wall on an elevation with rectangular holes (x0, x1, z0, z1) through it, as one clean shell.
    back=False leaves its inner face out (when it is never seen)."""
    xs = sorted({x0, x1} | {min(max(v, x0), x1) for h in holes for v in h[:2]})
    zs = sorted({z0, z1} | {min(max(v, z0), z1) for h in holes for v in h[2:]})
    nx, nz = len(xs) - 1, len(zs) - 1

    def solid(i, j):
        if not (0 <= i < nx and 0 <= j < nz):
            return False
        cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
        return not any(h[0] < cx < h[1] and h[2] < cz < h[3] for h in holes)

    made = {}

    def v(i, j, f):
        if (i, j, f) not in made:
            made[(i, j, f)] = piece.bm.verts.new(Vector((xs[i], y1 if f else y0, zs[j])))
        return made[(i, j, f)]

    def quad(*vs):
        piece.bm.faces.new([v(*q) for q in vs])

    for i in range(nx):
        for j in range(nz):
            if not solid(i, j):
                continue
            quad((i, j, 1), (i + 1, j, 1), (i + 1, j + 1, 1), (i, j + 1, 1))
            if back:
                quad((i, j, 0), (i, j + 1, 0), (i + 1, j + 1, 0), (i + 1, j, 0))
            for di, dj, a, b in ((-1, 0, (i, j), (i, j + 1)), (1, 0, (i + 1, j), (i + 1, j + 1)), (0, -1, (i, j), (i + 1, j)), (0, 1, (i, j + 1), (i + 1, j + 1))):
                if not solid(i + di, j + dj):
                    quad((*a, 0), (*b, 0), (*b, 1), (*a, 1))
    return piece._m(list(made.values()))


# =============================================================================== stonework


def ashlar(k, x0, x1, z0, z1, rng, holes=(), row=2.35, long=(3.2, 5.0), d=0.24, c=0.12, tones=(("Limestone", 0.72), ("Shade", 0.28)), gap=0.1):
    """Courses of bevelled blocks on a wall face (y = 0), keeping clear of the holes."""
    rows = max(1, round((z1 - z0) / row))
    for r in range(rows):
        a, b = z0 + (z1 - z0) * r / rows, z0 + (z1 - z0) * (r + 1) / rows
        free = [(x0, x1)]
        for h in holes:
            if h[2] < b - 0.15 and h[3] > a + 0.15:
                free = [s for lo, hi in free for s in ((lo, min(hi, h[0])), (max(lo, h[1]), hi)) if s[1] - s[0] > 0.5]
        for lo, hi in free:
            n = max(1, round((hi - lo) / rng.uniform(*long)))
            cuts = [lo + (hi - lo) * i / n for i in range(n + 1)]
            off = (0.22 if r % 2 else -0.22) * (hi - lo) / n
            cuts = [cuts[0]] + [q + off + rng.uniform(-0.25, 0.25) for q in cuts[1:-1]] + [cuts[-1]]
            for p, q in zip(cuts, cuts[1:]):
                t, name = rng.random(), tones[0][0]
                for nm, w in tones:
                    name = nm
                    if t < w:
                        break
                    t -= w
                chip(getattr(k, name), rect(p + gap / 2, q - gap / 2, a + gap / 2, b - gap / 2), -0.2, d + rng.uniform(-0.05, 0.07), c)


def quoins(k, w, y0, y1, z0, z1, step=1.9, d=0.42, corners=((-1, 1), (1, 1), (-1, 0), (1, 0)), piece="Limestone", long=2.6, short=1.7, front_max=9.0, c=True):
    """Alternating long and short corner stones round a block x -w..w, y y0..y1."""
    n = max(1, round((z1 - z0) / step))
    for sx, front in corners:
        for i in range(n):
            a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            lx, ly = (long, short) if i % 2 else (short, long)
            sy, ye = (1, y1) if front else (-1, y0)
            lx = min(lx, front_max) if front else lx
            pts = [(w + d, d), (w - lx, d), (w - lx, -0.6), (w - 0.6, -0.6), (w - 0.6, -ly), (w + d, -ly)]
            p = getattr(k, piece)
            plate(p, [(sx * x, ye + sy * y) for x, y in pts], a + 0.05, b - 0.05, 0.12 if front and c else 0.0)


def band(piece, x0, x1, y0, y1, prof):
    """A moulding running round a block: prof [(out, z)] from the bottom up."""
    return piece.loft([[(x0 - o, y0 - o, z), (x1 + o, y0 - o, z), (x1 + o, y1 + o, z), (x0 - o, y1 + o, z)] for o, z in prof])


def ringband(piece, x0, x1, y0, y1, prof, inner):
    """The same but hollow: prof is closed by going back along the inside, `inner` in from the edge."""
    rings = [[(x0 - o, y0 - o, z), (x1 + o, y0 - o, z), (x1 + o, y1 + o, z), (x0 - o, y1 + o, z)] for o, z in list(prof) + [(-inner, prof[-1][1]), (-inner, prof[0][1])]]
    return piece.hoop(rings)


# =============================================================================== roofs


def curve(pts, n):
    """n + 1 points spaced evenly along a polyline."""
    vec = [Vector(p) for p in pts]
    lens = [(b - a).length for a, b in zip(vec, vec[1:])]
    total, out = sum(lens), []
    for i in range(n + 1):
        t = total * i / n
        for j, ln in enumerate(lens):
            if t <= ln + 1e-6 or j == len(lens) - 1:
                out.append(tuple(vec[j] + (vec[j + 1] - vec[j]) * (t / ln)))
                break
            t -= ln
    return out


def tiles(k, x0, x1, prof, rng, tones, tile=2.0, t=0.34, lap=0.45, shape="round", span=None, slip=0.02, under=None, under_t=0.45, skip=()):
    """One slope of a tiled roof on an elevation: prof [(y, z)] climbs from the eave to the ridge, one
    point per course. span(j) gives (x0, x1) at profile point j for hips. `under` is the boarding.
    skip: (x0, x1, j0, j1) patches left bare (where a dormer or chimney stands)."""
    span = span or (lambda j: (x0, x1))
    n = len(prof) - 1
    if under is not None:
        top = [Vector(p) for p in prof]
        low = []
        for i, p in enumerate(top):
            d = (top[min(i + 1, n)] - top[max(i - 1, 0)]).normalized()
            low.append(p - Vector((d.y, -d.x)) * under_t)
        rings = []
        for side in (0, 1):
            rings.append([(span(i)[side], p.x, p.y) for i, p in enumerate(top)] + [(span(i)[side], p.x, p.y) for i, p in reversed(list(enumerate(low)))])
        under.loft(rings)
    for j in range(n):
        (ya, za), (yb, zb) = prof[j], prof[j + 1]
        d = Vector((yb - ya, zb - za))
        length = d.length
        d /= length
        nrm = Vector((d.y, -d.x))
        top = length + (lap if j < n - 1 else 0.0)
        lo0, hi0 = span(j)
        lo1, hi1 = span(min(j + 1, n))
        if j < n - 1:
            (lo2, hi2) = span(j + 2)
            f = lap / max(lap, math.dist(prof[j + 1], prof[j + 2]))
            lo1, hi1 = lo1 + (lo2 - lo1) * f, hi1 + (hi2 - hi1) * f
        count = max(1, round((hi0 - lo0) / tile))
        tw = (hi0 - lo0) / count
        cuts = [lo0 + tw * i for i in range(count + 1)]
        if j % 2:
            cuts = [lo0] + [q + tw / 2 for q in cuts[:-1]] + [hi0]
        i = 0
        while i < len(cuts) - 1:
            run = min(rng.choice((1, 2, 2, 3, 3, 4)), len(cuts) - 1 - i)
            slide = 0.0
            if run == 1 and rng.random() < slip * 6 and 0 < j < n - 1:
                slide = -0.3
            xs = cuts[i : i + run + 1]
            first, last = i == 0, i + run == len(cuts) - 1
            i += run
            if any(s[0] <= xs[0] and xs[-1] <= s[1] and s[2] <= j < s[3] for s in skip):
                continue
            r, name = rng.random(), tones[0][0]
            for nm, w in tones:
                name = nm
                if r < w:
                    break
                r -= w
            tt = t + rng.uniform(-0.06, 0.06)
            e = 0.03 * (j % 2)  # (the ends of two courses never line up exactly)
            xs = [xs[0] + 0.012 + (e if first else 0.0)] + xs[1:-1] + [xs[-1] - 0.012 - (e if last else 0.0)]
            low = []
            for a, b in zip(xs, xs[1:]):
                w = b - a
                if shape == "round":
                    low += [(a, 0.3), (a + 0.24 * w, 0.0), (b - 0.24 * w, 0.0)]
                elif shape == "point":
                    low += [(a, 0.36), (a + w / 2, 0.0)]
                else:
                    s = rng.choice((0.0, 0.0, 0.14, 0.22))
                    low += [(a, s), (b, s)]
            if shape in ("round", "point"):
                low.append((xs[-1], 0.3 if shape == "round" else 0.36))
            tx0 = lo1 + e if first else xs[0]
            tx1 = hi1 - e if last else xs[-1]
            drop = slide - (0.1 if j == 0 else 0.0)  # (the eave course hangs over the boarding)
            outline = [(x, v + drop) for x, v in low] + [(tx1, top), (tx0, top)]

            def at(x, v, w):
                return (x, ya + d.x * v + nrm.x * w, za + d.y * v + nrm.y * w)

            rise = lambda v: tt + (0.07 - tt) * v / top
            # (only what shows: the top, the lower lip and the ends; the rest is inside the roof)
            p = getattr(k, name)
            up = [p.bm.verts.new(Vector(at(x, v, rise(v)))) for x, v in outline]
            dn = [p.bm.verts.new(Vector(at(x, v, 0.0))) for x, v in outline]
            p.bm.faces.new(up)
            m = len(up)
            for q in range(m):
                if j == 0 or q != m - 2:
                    p.bm.faces.new((up[q], dn[q], dn[(q + 1) % m], up[(q + 1) % m]))
            if j == 0:
                p.bm.faces.new(list(reversed(dn)))
            p._m(up + dn)


def ridge(piece, a, b, r=0.6, step=2.4, seg=6, squash=0.85):
    """Overlapping half-round caps along a ridge or hip from a to b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    n = max(1, round(d.length / step))
    q = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    for i in range(n):
        p = a + d * (i / n)
        length = d.length / n
        m = Matrix.Translation(p) @ q
        rings = [[tuple(m @ Vector((math.cos((j + 0.5) / seg * TAU) * rr, math.sin((j + 0.5) / seg * TAU) * rr * squash, zz))) for j in range(seg)] for rr, zz in ((r, 0.0), (r * 0.86, length + 0.18))]
        piece.loft(rings)


def barge(piece, prof, x, w, up, down):
    """A board along a gable's edge: prof [(y, z)] from eave to ridge, x its middle, w thick, from
    `down` below the roof line to `up` above it."""
    return piece.loft([[(x - w / 2, y, z - down), (x + w / 2, y, z - down), (x + w / 2, y, z + up), (x - w / 2, y, z + up)] for y, z in prof])


# =============================================================================== joinery


def casing(piece, cx, z0, w, h, y0, y1, u0=0.2, u1=0.28, c=0.06):
    """A frame round a rectangular opening: u0 over the opening's edge, u1 outside it."""
    return sweep(piece, [(cx - w / 2, z0), (cx + w / 2, z0), (cx + w / 2, z0 + h), (cx - w / 2, z0 + h)], [(u0, y0), (-u1, y0), (-u1 + c, y1), (u0 - c, y1)], closed=True)


def window(k, cx, z0, w, h, frame="Oak", lit=False, nx=2, nz=3, deep=0.85, sill="Oak", curtain=None, through=False, hood=None):
    """A window in a hole already cut in the wall (or, with deep < 0, standing on the wall's face)."""
    fr = getattr(k, frame)
    if deep > 0:
        back, glass, m0, m1, f0 = -deep, -0.46, -0.52, -0.28, -0.6
        out = 0.24
    else:
        back, glass, m0, m1, f0 = 0.05, 0.16, 0.1, 0.34, -0.12
        out = 0.46
    if not through:
        back = back + 0.28 if lit and deep > 0 else back
        bx(k.Lit if lit else k.Dark, cx - w / 2 - 0.2, cx + w / 2 + 0.2, back - 0.12, back, z0 - 0.2, z0 + h + 0.2)
        if curtain and deep > 0:
            cu = getattr(k, curtain)
            for s in (-1, 1):
                e = cx + s * w / 2
                cu.loft([[(e + s * 0.1, y, z0 - 0.1), (e - s * w * 0.12, y, z0 - 0.1), (e - s * w * 0.14, y, z0 + h * 0.3), (e - s * w * 0.36, y, z0 + h + 0.1), (e + s * 0.1, y, z0 + h + 0.1)] for y in (back + 0.05, back + 0.17)])
    if through or not lit:
        bx(k.Clear if through else k.Glass, cx - w / 2 - 0.05, cx + w / 2 + 0.05, glass, glass + 0.07, z0 - 0.05, z0 + h + 0.05)
    for i in range(1, nx):
        x = cx - w / 2 + w * i / nx
        bx(fr, x - 0.1, x + 0.1, m0, m1, z0 - 0.06, z0 + h + 0.06)
    for j in range(1, nz):
        z = z0 + h * j / nz
        bx(fr, cx - w / 2 - 0.06, cx + w / 2 + 0.06, m0 + 0.03, m1 - 0.04, z - 0.08, z + 0.08)
    casing(fr, cx, z0, w, h, f0, out, 0.14, 0.26)
    if sill:
        s = getattr(k, sill)
        s.loft([[(cx - w / 2 - 0.5, -0.2, z), (cx + w / 2 + 0.5, -0.2, z), (cx + w / 2 + 0.5, y, z), (cx - w / 2 - 0.5, y, z)] for y, z in ((out + 0.2, z0 - 0.52), (out + 0.36, z0 - 0.16))])
    if hood:
        s = getattr(k, hood)
        s.loft([[(cx - w / 2 - 0.5, -0.2, z), (cx + w / 2 + 0.5, -0.2, z), (cx + w / 2 + 0.5, y, z), (cx - w / 2 - 0.5, y, z)] for y, z in ((out + 0.1, z0 + h + 0.18), (out + 0.4, z0 + h + 0.6))])


def shutters(k, piece, cx, z0, w, h, lw=None, y=0.06, gap=0.34, tilt=(4, 3), hinges=True):
    """A pair of panelled shutters folded back either side of a window, each on two hinges."""
    lw = lw or w / 2
    for i, s in enumerate((-1, 1)):
        with k.at(cx + s * (w / 2 + gap), y, z0, rot=(0, 0, s * tilt[i])):
            xa, xb = (0, lw) if s > 0 else (-lw, 0)
            chip(piece, rect(xa, xb, 0, h), 0.06, 0.28, 0.05, True)
            for a, b in ((0.08, 0.44), (0.52, 0.92)):
                chip(piece, rect(xa + 0.2, xb - 0.2, h * a, h * b), 0.2, 0.4, 0.2)
            for zz in (h * 0.04, h * 0.96) if hinges else ():
                bx(k.Iron, min(s * -0.12, s * lw * 0.7), max(s * -0.12, s * lw * 0.7), 0.16, 0.36, zz - 0.09, zz + 0.09)


def blossom(piece, at, r=0.24):
    x, y, z = at
    return piece.loft([[(x + math.cos(i * TAU / 5 + x) * r, y + math.sin(i * TAU / 5 + x) * r, z + 0.07 * math.cos(i * TAU / 5 + 7 * x + 5 * y)) for i in range(5)]], tip=(x, y + 0.04, z + r * 0.8))


def flower_box(k, cx, z, w, rng, y=0.0, out=1.0, wood="Oak", colors=("Pink", "Yellow", "Cream"), trail=True):
    """A trough on two brackets with leaves and blossoms spilling over; z is the trough's bottom."""
    p = getattr(k, wood)
    p.loft([[(cx - w / 2 - o, y - 0.1, zz), (cx + w / 2 + o, y - 0.1, zz), (cx + w / 2 + o, y + out + o, zz), (cx - w / 2 - o, y + out + o, zz)] for o, zz in ((-0.1, z), (0.0, z + 0.62), (0.1, z + 0.66), (0.1, z + 0.84))])
    for s in (-1, 1):
        p.poly_yz([(y - 0.1, z - 0.8), (y - 0.1, z + 0.1), (y + out * 0.8, z + 0.1), (y + out * 0.8, z - 0.1)], 0.22, x=cx + s * (w / 2 - 0.5))
    n = max(3, round(w / 1.0))
    for i in range(n):
        x = cx - w / 2 + w * (i + 0.5) / n
        leaf = (k.Leaf, k.LeafDark)[i % 2]
        leaf.ball(rng.uniform(0.5, 0.66), at=(x, y + out * 0.55 + rng.uniform(-0.1, 0.2), z + 0.95 + rng.uniform(0, 0.2)), squash=(1.05, 0.9, 0.8), rot=(0, 0, rng.uniform(0, 90)))
        if trail and i % 2 == 0:
            leaf.ball(0.36, at=(x + 0.2, y + out + 0.12, z + 0.4 + rng.uniform(-0.2, 0.1)), squash=(0.9, 0.55, 1.3))
        for q in range(2):
            blossom(getattr(k, colors[(i + q) % len(colors)]), (x + rng.uniform(-0.35, 0.35), y + out * 0.62 + rng.uniform(0.0, 0.5), z + 1.3 + rng.uniform(-0.1, 0.2)), rng.uniform(0.2, 0.27))


def leaf(piece, at, normal, size, spin, fold=0.16):
    """One pointed ivy leaf lying on a surface."""
    n = Vector(normal).normalized()
    m = Matrix.Translation(at) @ Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4() @ Matrix.Rotation(spin, 4, "Z")
    pts = [(0, -0.42), (0.42, -0.08), (0, 0.62), (-0.42, -0.08)]
    ring = [tuple(m @ Vector((x * size, y * size, -0.05))) for x, y in pts]
    return piece.loft([ring], tip=tuple(m @ Vector((0, 0.02, fold * size + 0.05))))


def ivy(k, path, rng, count=40, spread=1.0, size=(0.5, 0.85), normal=(0, 1, 0), stem=True, off=0.1, dark="LeafDark"):
    """Ivy climbing along a path of 3D points on a flat face, leaves thinning towards its end."""
    pts = [Vector(p) for p in path]
    n = Vector(normal).normalized()
    side = n.cross(Vector((0, 0, 1))).normalized()
    if stem:
        k.Oak.tube([tuple(p + n * 0.1) for p in pts], [0.16 - 0.1 * i / len(pts) for i in range(len(pts))], sides=4)
    for i in range(count):
        t = (i + rng.uniform(0, 1)) / count
        f = t * (len(pts) - 1)
        j = min(int(f), len(pts) - 2)
        p = pts[j].lerp(pts[j + 1], f - j)
        w = spread * (1.0 - 0.55 * t)
        p = p + side * rng.uniform(-w, w) + Vector((0, 0, rng.uniform(-0.4, 0.4))) + n * (off + rng.uniform(0.0, 0.14))
        tone = rng.choice((k.Leaf, k.Leaf, getattr(k, dark)))
        leaf(tone, tuple(p), tuple(n + side * rng.uniform(-0.35, 0.35) + Vector((0, 0, rng.uniform(-0.1, 0.4)))), rng.uniform(*size), rng.uniform(0, TAU))


def lantern(k, glow, at, s=1.0, hang=0.0, metal="Iron"):
    """A four-sided lantern; `at` is the middle of its bottom, `hang` a rod or chain above it."""
    iron = getattr(k, metal)
    x, y, z = at
    with k.at(x, y, z, s=s):
        lathe(iron, [(0.3, -0.14), (0.62, 0.0), (0.62, 0.16)], seg=4, spin=TAU / 8)
        lathe(glow, [(0.4, 0.14), (0.5, 1.14)], seg=4, spin=TAU / 8)
        for i in range(4):
            a = i / 4 * TAU + TAU / 8
            beam(iron, (math.cos(a) * 0.52, math.sin(a) * 0.52, 0.1), (math.cos(a) * 0.62, math.sin(a) * 0.62, 1.2), 0.14, up=(math.cos(a + 1.57), math.sin(a + 1.57), 0))
        lathe(iron, [(0.82, 1.12), (0.84, 1.26), (0.36, 1.62), (0.16, 1.74)], seg=4, spin=TAU / 8)
        torus(iron, 0.16, 0.06, at=(0, 0, 1.86), rot=(90, 0, 0), seg=5, sides=3)
    if hang:
        top = z + 1.95 * s
        iron.cyl(0.06, 0.06, hang, at=(x, y, top), segments=4)


def wall_lantern(k, glow, x, z, s=1.0, out=1.5, y=0.0):
    """A lantern on a curled iron bracket on an elevation; z is the bracket's height."""
    bx(k.Iron, x - 0.2, x + 0.2, y - 0.1, y + 0.16, z - 0.9, z + 0.5)
    k.Iron.tube([(x, y, z - 0.6), (x, y + out * 0.5, z - 0.35), (x, y + out * 0.85, z), (x, y + out, z + 0.3)], [0.1] * 4, sides=4)
    k.Iron.tube([(x, y + 0.05, z + 0.28), (x, y + out + 0.35, z + 0.28), (x, y + out + 0.5, z + 0.5)], [0.1, 0.1, 0.07], sides=4)
    lantern(k, glow, (x, y + out, z - 1.75 * s), s)


def awning(k, x0, x1, zt, zb, out, colors=("Red", "Cream"), stripe=1.6, y=0.3, drop=0.85, frame="Iron"):
    """A striped awning on an elevation, sloping from (y, zt) to (out, zb) with a scalloped edge."""
    n = max(3, round((x1 - x0) / stripe))
    n += 1 - n % 2
    w = (x1 - x0) / n
    ym, zm = y + (out - y) * 0.55, zt + (zb - zt) * 0.55 - 0.22
    for i in range(n):
        p = getattr(k, colors[i % 2])
        a, b = x0 + w * i, x0 + w * (i + 1)
        p.loft([[(x, y, zt), (x, ym, zm), (x, out, zb), (x, out, zb - 0.16), (x, ym, zm - 0.16), (x, y, zt - 0.16)] for x in (a, b)])
        scallop = [(a, zb - 0.04), (a, zb - drop * 0.55)] + [(a + w * t, zb - drop * (0.55 + 0.45 * math.sin(math.pi * t))) for t in (0.25, 0.5, 0.75)] + [(b, zb - drop * 0.55), (b, zb - 0.04)]
        slab(p, scallop, out - 0.12, out + 0.05)
    fr = getattr(k, frame)
    fr.cyl(0.14, 0.14, x1 - x0 + 0.5, at=(x0 - 0.25, out - 0.26, zb - 0.22), rot=(0, 90, 0), segments=6)
    for x in (x0 + 0.25, x1 - 0.25):
        beam(fr, (x, y - 0.4, zb - 0.9), (x, out - 0.3, zb - 0.26), 0.16)
    bx(fr, x0 - 0.15, x1 + 0.15, y - 0.5, y + 0.22, zt - 0.08, zt + 0.24)


def sign_bracket(k, x, z, reach=4.6, drop=1.0, y=0.0):
    """An iron bracket sticking straight out of the wall (+Y) with a scroll; returns the hanging points."""
    bx(k.Iron, x - 0.28, x + 0.28, y - 0.1, y + 0.2, z - 2.0, z + 0.6)
    beam(k.Iron, (x, y, z), (x, y + reach, z), 0.22, 0.26)
    k.Iron.ball(0.26, at=(x, y + reach + 0.1, z))
    k.Iron.tube([(x, y + 0.1, z - 1.7), (x, y + reach * 0.28, z - 1.45), (x, y + reach * 0.5, z - 0.85), (x, y + reach * 0.62, z - 0.1)], [0.11] * 4, sides=4)
    torus(k.Iron, 0.36, 0.08, at=(x, y + 0.62, z - 0.52), rot=(0, 90, 0), seg=8)
    pts = (y + reach * 0.32, y + reach * 0.92)
    for py in pts:
        chain(k.Iron, (x, py, z - 0.1), (x, py, z - drop), 0.2, 0.06)
    return pts


# =============================================================================== goods and furniture


def barrel(k, at, r=1.1, h=2.8, seg=8, wood="Honey", rot=(0, 0, 0), lid=True):
    with k.at(*at, rot=rot):
        lathe(getattr(k, wood), [(r * 0.8, 0.0), (r, h * 0.35), (r, h * 0.65), (r * 0.8, h)], seg=seg)
        if lid:
            lathe(k.Oak, [(r * 0.68, h - 0.1), (r * 0.68, h + 0.04)], seg=seg)
        for z, rr in ((0.16, 0.94), (0.84, 0.94)):
            lathe(k.Iron, [(r * rr, h * z - 0.14), (r * rr, h * z + 0.14)], seg=seg)


def crate(k, at, size, rot=0.0, wood="Honey", edge="Oak"):
    """A slatted crate; `at` is the middle of its bottom."""
    sx, sy, sz = size if isinstance(size, (tuple, list)) else (size, size, size)
    e = 0.24
    with k.at(*at, rot=(0, 0, rot)):
        p, q = getattr(k, edge), getattr(k, wood)
        bx(p, -sx / 2, sx / 2, -sy / 2, sy / 2, 0, sz)
        for rot, u, v in ((0, sx, sy), (90, sy, sx), (180, sx, sy), (270, sy, sx)):
            with k.at(0, 0, 0, rot=(0, 0, rot)):
                if rot == 0 and sx > 1.5:  # a diagonal batten: two panels either side of it
                    f = 0.2
                    chip(q, [(-u / 2 + e, e + f), (u / 2 - e - f, sz - e), (-u / 2 + e, sz - e)], v / 2 - 0.1, v / 2 + 0.04, -0.06)
                    chip(q, [(-u / 2 + e + f, e), (u / 2 - e, e), (u / 2 - e, sz - e - f)], v / 2 - 0.1, v / 2 + 0.04, -0.06)
                else:
                    chip(q, rect(-u / 2 + e, u / 2 - e, e, sz - e), v / 2 - 0.1, v / 2 + 0.04, 0.02)
        bx(q, -sx / 2 + e, sx / 2 - e, -sy / 2 + e, sy / 2 - e, sz - 0.1, sz + 0.05)


def sack(k, at, r=0.8, h=1.5, rot=0.0, lean=0.0, cloth="Rope"):
    with k.at(*at, rot=(lean, 0, rot)):
        lathe(getattr(k, cloth), [(r * 0.8, 0.0), (r * 1.05, h * 0.3), (r * 0.26, h * 0.92), (r * 0.5, h * 1.15)], seg=6, squash=(1.0, 0.85))
        if r > 0.55:
            lathe(k.Oak, [(r * 0.36, h * 0.84), (r * 0.36, h * 0.94)], seg=5)


def bottle(piece, cork, at, r=0.26, h=0.9, seg=5):
    lathe(piece, [(r, 0), (r, h * 0.5), (r * 0.4, h * 0.68), (r * 0.36, h * 0.9)], at=at, seg=seg)
    lathe(cork, [(r * 0.3, h * 0.86), (r * 0.34, h)], at=at, seg=4)


def flask(piece, cork, at, r=0.36, seg=6):
    """A round potion flask."""
    lathe(piece, [(r * 0.55, 0), (r, r * 0.9), (r * 0.34, r * 1.8), (r * 0.34, r * 2.4)], at=at, seg=seg)
    lathe(cork, [(r * 0.28, r * 2.3), (r * 0.32, r * 2.75)], at=at, seg=4)


def books(k, x0, x1, z, depth, rng, colors=("Red", "Teal", "Oak", "Cream"), h=(0.8, 1.15), y=0.0):
    x = x0
    while x < x1 - 0.2:
        w = rng.uniform(0.26, 0.42)
        hh = rng.uniform(*h)
        bx(getattr(k, rng.choice(colors)), x, min(x + w - 0.02, x1), y - depth / 2, y + depth / 2 + rng.uniform(-0.08, 0.04), z, z + hh)
        x += w


def sword(k, m, length=3.4, blade="Steel", guard="Brass", grip="Oak"):
    """A sword pointing up local +Z from its pommel, flat in X/Z."""
    with k.at(m=m):
        lathe(getattr(k, guard), [(0.1, 0.0), (0.2, 0.14), (0.1, 0.28)], seg=5)
        bx(getattr(k, grip), -0.09, 0.09, -0.09, 0.09, 0.22, 0.95)
        slab(getattr(k, guard), [(-0.62, 0.95), (0.62, 0.95), (0.7, 1.16), (-0.7, 1.16)], -0.12, 0.12)
        a, b = 0.24, 0.19
        getattr(k, blade).loft([[(-a, 0, 1.1), (0, -0.09, 1.1), (a, 0, 1.1), (0, 0.09, 1.1)], [(-b, 0, length - 0.5), (0, -0.08, length - 0.5), (b, 0, length - 0.5), (0, 0.08, length - 0.5)]], tip=(0, 0, length))


def axe(k, m, length=3.0):
    with k.at(m=m):
        bx(k.Honey, -0.1, 0.1, -0.1, 0.1, 0, length)
        slab(k.Steel, [(0.06, length - 1.0), (0.8, length - 1.25), (1.0, length - 0.6), (0.8, length + 0.05), (0.06, length - 0.3)], -0.12, 0.12, 0.05)
        slab(k.Iron, rect(-0.26, 0.2, length - 1.02, length - 0.28), -0.17, 0.17)


SHIELD = [(0.0, -1.25), (0.62, -0.72), (0.95, 0.05), (1.0, 0.95), (0.0, 1.15), (-1.0, 0.95), (-0.95, 0.05), (-0.62, -0.72)]


def star(piece, cx, cz, r, y0, y1, points=5):
    """A star on an elevation."""
    return chip(piece, [(cx + math.sin(i * math.pi / points) * r * (1 if i % 2 == 0 else 0.45), cz + math.cos(i * math.pi / points) * r * (1 if i % 2 == 0 else 0.45)) for i in range(points * 2)], y0, y1, 0.02)


def shield(k, m, color="Red", rim="Brass", emblem=None, s=1.0):
    """A heater shield facing +Y, about 2 wide and 2.4 tall."""
    with k.at(m=m):
        with k.at(s=s):
            chip(getattr(k, rim), SHIELD, -0.12, 0.1, 0.06, True)
            chip(getattr(k, color), [(x * 0.82, z * 0.82) for x, z in SHIELD], 0.0, 0.24, 0.2)
            if emblem == "coin":
                lathe(k.Brass, [(0.5, 0.1), (0.44, 0.38)], rot=(-90, 0, 0), seg=10)
                star(k.Oak, 0, 0, 0.3, 0.3, 0.44)
            elif emblem == "cross":
                slab(k.Cream, rect(-0.14, 0.14, -0.7, 0.75), 0.14, 0.32)
                slab(k.Cream, rect(-0.6, 0.6, 0.1, 0.36), 0.14, 0.3)
            elif emblem:
                lathe(getattr(k, emblem), [(0.34, 0.1), (0.2, 0.38)], rot=(-90, 0, 0), seg=7)


def armour_stand(k, x, y, z, rot=0.0, metal="Steel", cloth="Red"):
    """A breastplate, helmet and pauldrons on a wooden stand, about 5 tall, facing +Y."""
    with k.at(x, y, z, rot=(0, 0, rot)):
        m = getattr(k, metal)
        lathe(k.Oak, [(0.95, 0), (0.95, 0.26)], seg=8)
        bx(k.Oak, -0.16, 0.16, -0.16, 0.16, 0.2, 4.0)
        lathe(m, [(0.62, 1.95), (0.98, 3.0), (0.86, 3.5), (0.4, 3.75)], seg=8, squash=(1.0, 0.68))
        lathe(getattr(k, cloth), [(0.9, 1.25), (0.66, 2.1)], seg=8, squash=(1.0, 0.75))
        for s in (-1, 1):
            m.ball(0.46, at=(s * 1.0, 0, 3.35), squash=(1, 0.9, 0.75), rot=(0, s * 20, 0))
        lathe(m, [(0.42, 3.95), (0.5, 4.3), (0.4, 4.8)], seg=8, squash=(0.92, 1.0), tip=5.1)
        bx(k.Dark, -0.32, 0.32, 0.3, 0.52, 4.36, 4.5)
        bx(k.Dark, -0.05, 0.05, 0.3, 0.53, 4.0, 4.4)
        # a plume
        getattr(k, cloth).loft([[(-0.09, -0.5, 4.5), (0.09, -0.5, 4.5), (0.09, -0.3, 4.8), (-0.09, -0.3, 4.8)], [(-0.1, -0.45, 5.0), (0.1, -0.45, 5.0), (0.1, 0.0, 5.0), (-0.1, 0.0, 5.0)], [(-0.08, -0.15, 5.4), (0.08, -0.15, 5.4), (0.08, 0.35, 5.3), (-0.08, 0.35, 5.3)]])


def ham(k, at, s=1.0):
    x, y, z = at
    with k.at(x, y, z, s=s):
        lathe(k.Roof, [(0.14, 0.0), (0.2, -0.2), (0.5, -0.8), (0.52, -1.15), (0.26, -1.5)], seg=6)
        lathe(k.Cream, [(0.12, 0.2), (0.16, 0.02), (0.12, -0.12)], seg=5)


def shelf_unit(k, w, h, d, rows, rng, stock, wood="Oak", back="Honey", crown=True):
    """A shelf unit against a wall: its back at y = 0, front at +d, from x -w/2 to w/2. `stock` is
    called for each shelf as stock(k, x0, x1, z, y_mid, height, row)."""
    p = getattr(k, wood)
    for s in (-1, 1):
        bx(p, s * w / 2 - 0.14, s * w / 2 + 0.14, 0.0, d, 0.0, h)
    bx(getattr(k, back), -w / 2, w / 2, 0.03, 0.2, 0.1, h - 0.05)
    for r in range(rows + 1):
        z = 0.3 + (h - 0.45) * r / rows
        if r == 0:  # a cupboard below
            bx(p, -w / 2 + 0.05, w / 2 - 0.05, 0.1, d - 0.12, 0.0, z + (h - 0.45) / rows - 0.06)
            n = max(2, round(w / 3))
            for i in range(n):
                a, b = -w / 2 + w * i / n + 0.22, -w / 2 + w * (i + 1) / n - 0.22
                chip(getattr(k, back), rect(a, b, 0.4, (h - 0.45) / rows - 0.05), d - 0.2, d + 0.04, 0.16)
            continue
        bx(p, -w / 2 + 0.05, w / 2 - 0.05, 0.1, d - 0.06, z - 0.12, z + 0.06)
        if r < rows:
            stock(k, -w / 2 + 0.3, w / 2 - 0.3, z + 0.06, d * 0.52, (h - 0.45) / rows - 0.2, r)
    if crown:
        p.loft([[(-w / 2 - o, -0.0, z), (w / 2 + o, -0.0, z), (w / 2 + o, d + o, z), (-w / 2 - o, d + o, z)] for o, z in ((0.16, h - 0.04), (0.4, h + 0.28), (0.4, h + 0.42))])


def rug(k, x0, x1, y0, y1, z, field="Red", border="Cream", inner="Red", fringe="Cream"):
    """A rug lying on a floor at height z."""
    bx(getattr(k, fringe), x0 + 0.1, x1 - 0.1, y0 - 0.3, y1 + 0.3, z - 0.05, z + 0.05)
    bx(getattr(k, field), x0, x1, y0, y1, z - 0.05, z + 0.09)
    bx(getattr(k, border), x0 + 0.4, x1 - 0.4, y0 + 0.4, y1 - 0.4, z - 0.02, z + 0.125)
    bx(getattr(k, inner), x0 + 0.62, x1 - 0.62, y0 + 0.62, y1 - 0.62, z, z + 0.16)


def pot_plant(k, at, rng, s=1.0, pot="Roof", kind="bush", flowers=("Pink", "Cream"), dark="LeafDark"):
    """A clay pot with a bush, a topiary ball or flowers."""
    x, y, z = at
    with k.at(x, y, z, s=s):
        lathe(getattr(k, pot), [(0.55, 0.0), (0.78, 0.95), (0.9, 1.0), (0.92, 1.25)], seg=6)
        lathe(k.Oak, [(0.74, 1.1), (0.7, 1.31)], seg=6)
        if kind == "topiary":
            k.Oak.cyl(0.12, 0.1, 1.8, at=(0, 0, 1.2), segments=5)
            for r, zz in ((0.85, 2.3), (0.62, 3.4), (0.4, 4.2)):
                k.Leaf.ball(r, at=(0, 0, zz), squash=(1, 1, 0.92), subdiv=2 if r > 0.8 else 1)
        else:
            for i in range(4):
                a = i / 4 * TAU + 0.4
                (k.Leaf, getattr(k, dark))[i % 2].ball(0.64, at=(math.cos(a) * 0.42, math.sin(a) * 0.42, 1.55 + 0.1 * (i % 2)), squash=(1, 1, 0.9), rot=(0, 0, 40 * i))
            k.Leaf.ball(0.6, at=(0, 0, 1.95))
            for i in range(7):
                a = i / 7 * TAU
                rr = 0.75 if i % 2 else 0.35
                blossom(getattr(k, flowers[i % len(flowers)]), (math.cos(a) * rr, math.sin(a) * rr, 2.05 + (0.35 if rr < 0.5 else 0.0)), 0.22)


def finial(piece, at, s=1.0, tall=1.6):
    """A turned finial: ball, collar and spike."""
    lathe(piece, [(0.34 * s, 0), (0.18 * s, 0.22 * s), (0.44 * s, 0.6 * s), (0.14 * s, 1.0 * s)], at=at, seg=6, tip=1.05 * s + tall * s)


# =============================================================================== parts of houses


def solid_box(x0, x1, y0, y1, z0, z1, yaw=0):
    """A collider between two corners."""
    return dict(at=(round((x0 + x1) / 2, 3), round((y0 + y1) / 2, 3), round((z0 + z1) / 2, 3)), size=(round(x1 - x0, 3), round(y1 - y0, 3), round(z1 - z0, 3)), yaw=yaw)


def dormer(k, cx, yf, z0, w, wall_h, rise, back, rng, tones, wood="Oak", plaster="Plaster", lit=False, over=0.45, win=None, shape="round", tile=1.9, t=0.28):
    """A little gabled dormer: its front face at y = yf, its sides going `back` into the roof. The wall
    climbs from z0 to z0 + wall_h, then a gable of height `rise`."""
    h = w / 2
    with k.at(cx, yf, 0):
        pl, oak = getattr(k, plaster), getattr(k, wood)
        slab(pl, [(-h, z0 - 1.5), (h, z0 - 1.5), (h, z0 + wall_h), (0, z0 + wall_h + rise - 0.15), (-h, z0 + wall_h)], 0.4 - back, 0)
        for s in (-1, 1):
            board(oak, (s * (h - 0.2), z0 - 1.2), (s * (h - 0.2), z0 + wall_h + 0.1), 0.5, -0.3, 0.18)
            board(oak, (s * h, z0 + wall_h - 0.2), (s * 0.1, z0 + wall_h + rise - 0.3), 0.5, -0.3, 0.14)
        board(oak, (-h + 0.1, z0 + wall_h - 0.1), (h - 0.1, z0 + wall_h - 0.1), 0.42, -0.3, 0.22)
        board(oak, (-h - 0.1, z0 - 0.1), (h + 0.1, z0 - 0.1), 0.5, -0.3, 0.34)
        ww, wh = win or (w * 0.46, wall_h * 0.72)
        window(k, 0, z0 + 0.35, ww, wh, frame=wood, lit=lit, nx=2, nz=2, deep=-1, sill=None)
        e = h + over
        slope = rise / h
        prof = curve([(e, z0 + wall_h - over * slope), (0, z0 + wall_h + rise)], max(2, round(math.hypot(e, rise) / 1.9)))
        for rot in (-90, 90):
            with k.at(0, 0, 0, rot=(0, 0, rot)):
                a, b = (-0.5, back) if rot < 0 else (-back, 0.5)
                tiles(k, a, b, prof, rng, tones, tile=tile, t=t, lap=0.3, shape=shape, under=oak, under_t=0.3, slip=0)
                barge(oak, [(e + 0.1, prof[0][1] - 0.1 * slope), (-0.05, prof[-1][1])], (-0.42 if rot < 0 else 0.42), 0.26, 0.12, 0.62)
        ridge(getattr(k, tones[1][0]), (0, 0.62, z0 + wall_h + rise + 0.06), (0, 0.6 - back, z0 + wall_h + rise + 0.06), 0.34, 1.6)


def clock(k, at, r, rot=(0, 0, 0), ticks=True):
    """A clock face looking along local +Y (its middle at `at`)."""
    with k.at(*at, rot=rot):
        lathe(k.Brass, [(r, -0.2), (r, 0.16), (r * 0.82, 0.2)], rot=(-90, 0, 0), seg=10)
        lathe(k.Cream, [(r * 0.82, 0.1), (r * 0.8, 0.24)], rot=(-90, 0, 0), seg=10)
        for i in range(12):
            a = i / 12 * TAU
            q = 0.16 if i % 3 == 0 else 0.1
            if ticks and (i % 3 == 0 or r > 2):
                board(k.Dark, (math.sin(a) * r * 0.58, math.cos(a) * r * 0.58), (math.sin(a) * r * 0.76, math.cos(a) * r * 0.76), q * r, 0.1, 0.3, 0.01)
        board(k.Dark, (0, -r * 0.1), (r * 0.06, r * 0.6), 0.12 * r, 0.1, 0.32, 0.02)
        board(k.Dark, (-r * 0.08, -r * 0.03), (r * 0.42, r * 0.2), 0.15 * r, 0.1, 0.35, 0.02)


def chimney(k, x, y, z0, z1, sx=2.6, sy=2.2, pots=2, brick="Brick", cap="Shade", pot="Roof"):
    """A brick stack with a corbelled head, a stone cap and clay pots. Returns the pots' top."""
    b = getattr(k, brick)
    with k.at(x, y, 0):
        bx(b, -sx / 2, sx / 2, -sy / 2, sy / 2, z0, z1)
        band(b, -sx / 2, sx / 2, -sy / 2, sy / 2, [(0.0, z1 - 1.5), (0.22, z1 - 1.25), (0.22, z1 - 0.9), (0.36, z1 - 0.75), (0.36, z1 - 0.3)])
        band(getattr(k, cap), -sx / 2, sx / 2, -sy / 2, sy / 2, [(0.5, z1 - 0.34), (0.5, z1 + 0.06), (0.34, z1 + 0.24), (0.0, z1 + 0.3)])
        for i in range(pots):
            px = (i - (pots - 1) / 2) * sx * 0.52
            lathe(getattr(k, pot), [(0.42, z1 + 0.2), (0.34, z1 + 0.9), (0.4, z1 + 1.3), (0.5, z1 + 1.45), (0.46, z1 + 1.7), (0.3, z1 + 1.7), (0.28, z1 + 1.2)], at=(px, 0, 0), seg=7)
    return z1 + 1.7


# =============================================================================== the general store

S_W, S_D, S_H = 18.8, 31.0, 14.2
S_WIN = (7.8, 16.6, 2.6, 9.0)

SHOP_POINTS = {"Counter": (0, -18.2, 0.6), "Keeper": (0, -25.4, 0.6), "Door": (0, -0.5, 0.6)}
SHOP_COLLIDERS = [
    solid_box(-17.9, 17.9, -30.1, -0.6, 0.2, 0.6),  # floor
    solid_box(-4.2, 4.2, -0.8, 1.6, 0.0, 0.55),  # doorstep
    solid_box(-5.2, 5.2, 1.6, 3.0, 0.0, 0.3),
    solid_box(-18.8, -3.1, -1.4, 0.4, 0, 14),  # front wall, either side of the door and over it
    solid_box(3.1, 18.8, -1.4, 0.4, 0, 14),
    solid_box(-3.1, 3.1, -1.4, 0.4, 9.8, 14),
    solid_box(-18.9, -17.4, -31, 0, 0, 14),
    solid_box(17.4, 18.9, -31, 0, 0, 14),
    solid_box(-18.8, 18.8, -31.1, -29.6, 0, 14),
    solid_box(-17.4, -7.2, -3.1, -1.4, 0.6, 3.1),  # the window displays
    solid_box(7.2, 17.4, -3.1, -1.4, 0.6, 3.1),
    solid_box(-8.3, 8.3, -23.4, -20.4, 0.6, 4.0),  # counter
    solid_box(-16.2, 17.4, -29.7, -27.6, 0.6, 9.6),  # shelves behind it and down the sides
    solid_box(-17.5, -15.4, -20.6, -10.4, 0.6, 9.6),
    solid_box(15.4, 17.5, -20.6, -10.4, 0.6, 9.6),
    solid_box(-9.45, -8.55, -9.95, -9.05, 0.6, 14),  # posts
    solid_box(8.55, 9.45, -9.95, -9.05, 0.6, 14),
    solid_box(-9.45, -8.55, -19.95, -19.05, 0.6, 14),
    solid_box(8.55, 9.45, -19.95, -19.05, 0.6, 14),
    solid_box(-12.0, -7.2, -15.9, -13.1, 0.6, 3.4),  # table and weapon rack
    solid_box(6.2, 11.8, -15.4, -13.6, 0.6, 3.8),
    solid_box(13.5, 15.7, -6.7, -4.5, 0.6, 5.6),  # armour stands
    solid_box(14.2, 16.4, -10.1, -7.9, 0.6, 5.6),
    solid_box(-16.8, -12.2, -8.8, -4.6, 0.6, 3.2),  # sacks and barrels
    solid_box(11.5, 16.5, -26.5, -23.2, 0.6, 3.2),
    solid_box(-17.0, -14.6, -25.2, -22.8, 0.6, 3.2),
    solid_box(-6.8, -3.5, 0.4, 1.2, 0, 9.6),  # the door's two leaves, folded back
    solid_box(3.5, 6.8, 0.4, 1.2, 0, 9.6),
    solid_box(-18.2, -7.0, 0.4, 2.9, 0, 2.6),  # goods on the pavement
    solid_box(7.0, 17.4, 0.4, 3.2, 0, 2.0),
]


def _crop(k, at, colors, rng, size=(3.0, 2.0), tilt=28):
    """A slanted market crate full of something round."""
    with k.at(*at):
        bx(k.Honey, -size[0] / 2 + 0.2, size[0] / 2 - 0.2, -0.75, 0.75, 0, 0.9)
        with k.at(0, 0, 0.95, rot=(-tilt, 0, 0)):
            sx, sy = size[0] / 2, size[1] / 2
            bx(k.Oak, -sx, sx, -sy, sy, -0.1, 0.12)
            for s in (-1, 1):
                bx(k.Oak, -sx - 0.1, sx + 0.1, s * sy - 0.12, s * sy + 0.12, -0.16, 0.62)
                bx(k.Oak, s * sx - 0.12, s * sx + 0.12, -sy + 0.05, sy - 0.05, -0.14, 0.56)
            n = max(3, round(size[0] / 1.0))
            for i in range(n):
                for j in range(2):
                    x = -sx + (i + 0.5) * size[0] / n
                    y = -sy + (j + 0.5) * size[1] / 2
                    getattr(k, colors[(i + j) % len(colors)]).ball(rng.uniform(0.5, 0.56), at=(x + rng.uniform(-0.06, 0.06), y, 0.34 + rng.uniform(0, 0.12)), rot=(rng.uniform(0, 90), 0, rng.uniform(0, 90)))


def _shop_stock(rng):
    """Fills a shelf with several kinds of goods, big enough to make out from the door."""
    kinds = ["flask", "books", "box", "jar", "bottle", "cheese", "sack", "books"]

    def stock(k, x0, x1, z, y, h, row):
        x = x0 + rng.uniform(0.0, 0.4)
        last = None
        while x < x1 - 1.0:
            kind = rng.choice([q for q in kinds if q != last])
            last = kind
            if kind == "flask":
                for c in rng.sample(("Red", "Violet", "Teal"), 2):
                    if x < x1 - 1.0:
                        flask(getattr(k, c), k.Honey, (x + 0.55, y, z), 0.52)
                        x += 1.2
            elif kind == "bottle":
                for c in ("LeafDark", "Red"):
                    if x < x1 - 0.8:
                        bottle(getattr(k, c), k.Honey, (x + 0.4, y, z), 0.38, min(h - 0.2, 1.7))
                        x += 0.9
            elif kind == "books":
                for q in range(rng.randint(2, 4)):
                    if x < x1 - 0.5:
                        hh = min(rng.uniform(1.2, 1.7), h - 0.15)
                        bx(getattr(k, rng.choice(("Red", "Teal", "Cream", "Oak"))), x, x + 0.4, y - 0.5, y + rng.uniform(0.4, 0.5), z, z + hh)
                        x += 0.43
                x += 0.1
            elif kind == "box":
                w = min(rng.uniform(1.3, 1.9), x1 - x)
                hh = min(rng.uniform(0.9, 1.4), h - 0.3)
                bx(k.Honey, x, x + w, y - 0.5, y + 0.5, z, z + hh)
                bx(k.Oak, x - 0.04, x + w + 0.04, y - 0.55, y + 0.55, z + hh - 0.06, z + hh + 0.14)
                x += w + 0.15
            elif kind == "cheese":
                lathe(k.Yellow, [(0.66, 0), (0.66, 0.66)], at=(x + 0.7, y, z), seg=8)
                x += 1.5
            elif kind == "jar":
                lathe(k.Cream, [(0.42, 0), (0.56, 0.45), (0.4, 1.15)], at=(x + 0.58, y, z), seg=6)
                lathe(k.Red, [(0.5, 1.08), (0.48, 1.32)], at=(x + 0.58, y, z), seg=6)
                x += 1.25
            else:
                sack(k, (x + 0.65, y, z), 0.55, 1.1)
                x += 1.35
            x += rng.uniform(0.3, 0.9)

    return stock


def _shopfront(k, x0, x1, z0, z1, paint="Teal", panels=3, lights=4):
    """A painted timber shop window on the wall's face: bulkhead panels, mullions, small panes above."""
    p = getattr(k, paint)
    for x in (x0 - 0.42, x1 + 0.42):
        slab(p, rect(x - 0.45, x + 0.45, 0.0, z1 + 1.2), -0.3, 0.34, 0.06)
        chip(p, rect(x - 0.27, x + 0.27, 1.0, z1 - 0.3), 0.3, 0.46, 0.08)
        bx(p, x - 0.56, x + 0.56, -0.2, 0.5, 0.0, 0.8)
        lathe(k.Brass, [(0.22, 0.3), (0.18, 0.5)], at=(x, 0, z1 + 0.62), rot=(-90, 0, 0), seg=8)
    bx(p, x0 - 0.1, x1 + 0.1, -0.9, 0.2, 0.1, z0 - 0.1)
    w = (x1 - x0) / panels
    for i in range(panels):
        a, b = x0 + w * i + 0.22, x0 + w * (i + 1) - 0.22
        casing(p, (a + b) / 2, 0.75, b - a - 0.3, z0 - 1.4, 0.1, 0.36, 0.0, 0.22)
        chip(p, rect(a + 0.32, b - 0.32, 1.0, z0 - 0.9), 0.1, 0.3, 0.14)
    k.Oak.loft([[(x0 - 0.2, -0.95, z), (x1 + 0.2, -0.95, z), (x1 + 0.2, y, z), (x0 - 0.2, y, z)] for y, z in ((0.5, z0 - 0.24), (0.62, z0 - 0.14), (0.56, z0 + 0.08))])
    zt = z1 - 1.7
    bx(p, x0 - 0.1, x1 + 0.1, -0.5, 0.14, zt - 0.14, zt + 0.14)
    bx(p, x0 - 0.1, x1 + 0.1, -0.9, 0.22, z1 - 0.02, z1 + 1.3)
    e = (x1 - x0) / lights / 2
    for i in range(lights):
        x = x0 + (x1 - x0) * (i + 0.5) / lights
        if i:
            bx(p, x - e - 0.13, x - e + 0.13, -0.46, 0.1, z0 - 0.1, z1 + 0.1)
        bx(p, x - 0.07, x + 0.07, -0.36, 0.04, zt, z1 + 0.06)
        for u, v in ((x - e, 1), (x + e, -1)):  # rounded corners in the small panes
            slab(p, [(u, z1 + 0.05), (u + v * 0.7, z1 + 0.05), (u, z1 - 0.6)], -0.34, 0.0)
    bx(k.Clear, x0 - 0.05, x1 + 0.05, -0.26, -0.18, z0 - 0.05, z1 + 0.05)


def _double_door(k, x, z0, z1, w, paint="Teal", y=0.62, tilt=3, glass="Lit"):
    """Two panelled leaves folded back against the outside wall either side of a doorway (edges at ±x)."""
    p = getattr(k, paint)
    for s in (-1, 1):
        with k.at(s * x, y, 0, rot=(0, 0, s * tilt)):
            xa, xb = (0, w) if s > 0 else (-w, 0)
            slab(p, rect(xa, xb, z0, z1), 0.0, 0.3, 0.05)
            m = (xa + xb) / 2
            h = z1 - z0
            for a, b in ((0.06, 0.32), (0.37, 0.5)):
                chip(p, rect(xa + 0.4, xb - 0.4, z0 + a * h, z0 + b * h), 0.2, 0.46, 0.18)
            a, b = z0 + 0.57 * h, z0 + 0.93 * h
            g = w / 2 - 0.5
            bx(getattr(k, glass), m - g, m + g, 0.2, 0.34, a, b)
            bx(p, m - 0.08, m + 0.08, 0.2, 0.42, a - 0.1, b + 0.1)
            for q in (1, 2):
                z = a + (b - a) * q / 3
                bx(p, m - g - 0.05, m + g + 0.05, 0.2, 0.4, z - 0.08, z + 0.08)
            casing(p, m, a, g * 2, b - a, 0.2, 0.44, 0.06, 0.16)
            for q in (0.1, 0.5, 0.9):
                z = z0 + h * q
                bx(k.Iron, min(s * -0.2, s * 1.4), max(s * -0.2, s * 1.4), 0.2, 0.4, z - 0.12, z + 0.12)
            k.Brass.ball(0.22, at=(s * (w - 0.3), 0.5, z0 + 0.43 * h))


def _stone_doorway(k, w, z0, z1, d=0.5, n=5, key=True, wide=(1.45, 1.05)):
    """Jamb stones and a flat arch with a keystone round a doorway w to each side of x = 0."""
    for s in (-1, 1):
        h = (z1 - z0) / n
        for i in range(n):
            jw = wide[0] if i % 2 else wide[1]
            cbox(k.Limestone if i % 2 else k.Shade, (jw, d + 0.5, h - 0.06), at=(s * (w - 0.04 + jw / 2), (d - 0.5) / 2, z0 + h * (i + 0.5)), c=0.1)
    e = w + wide[0] - 0.05
    for i in range(7):
        a, b = -e + 2 * e * i / 7, -e + 2 * e * (i + 1) / 7
        ks = key and i == 3
        lo, hi = z1 + 0.03 - (0.28 if ks else 0), z1 + 1.9 + (0.4 if ks else 0)
        slab(k.Limestone if i % 2 == 0 or ks else k.Shade, [(a * 0.74 + 0.04, lo), (b * 0.74 - 0.04, lo), (b * 1.04 - 0.04, hi), (a * 1.04 + 0.04, hi)], -0.6, d + (0.24 if ks else 0.03), 0.1)


def hub_shop():
    """The general store: limestone below, timber and plaster above with an oriel under a cross gable,
    a terracotta roof with dormers, and a clock and bell turret on the ridge."""
    rng = rng_for("HubShop")
    k = Kit()
    W, D, H = S_W, S_D, S_H
    out_glow = k.glow("GlowOut", 22, 0.9)
    in_glow = k.glow("GlowIn", 40, 1.3)
    tones = (("Roof", 0.62), ("RoofDark", 0.2), ("RoofLight", 0.18))
    door = (-3.1, 3.1, -1, 9.8)
    wx0, wx1, wz0, wz1 = S_WIN
    # ---- ground floor
    side_holes = [(x - 1.7, x + 1.7, 4.4, 9.4) for x in (-10.4, 10.4)]
    holes = {"front": [door, (wx0, wx1, wz0, wz1), (-wx1, -wx0, wz0, wz1)], "left": side_holes, "right": side_holes, "back": []}
    for side in ("front", "back", "left", "right"):
        half = W if side in ("front", "back") else D / 2
        with face(k, side, W, -D, 0):
            hs = holes[side]
            wall(k.Shade, -half, half, -0.3, H, -1.0, 0.0, hs, back=False)
            lined = [(a - 0.05, b + 0.05, c - 0.05, d + 0.05) for a, b, c, d in hs if side != "back"]
            wall(k.Plaster, -half + 0.92, half - 0.92, 0.2, H, -1.3, -0.94, lined)
            for a, b in ((-half + 1.2, half - 1.2),) if side != "front" else ((-7.0, -3.6), (3.6, 7.0)):
                wall(k.Honey, a, b, 0.3, 3.6, -1.46, -1.2)
                wall(k.Oak, a - 0.04, b + 0.04, 3.5, 3.8, -1.56, -1.2)
                wall(k.Oak, a - 0.03, b + 0.03, 0.3, 1.1, -1.54, -1.2)
            cut = [(a - 0.5, b + 0.5, c - 0.6, d + 0.9) for a, b, c, d in hs]
            if side == "back":
                cut = [(-2.6, 2.6, -1, 9.2)]
            if side == "front":
                cut = [(-4.7, 4.7, -1, 12.0), (wx0 - 1.0, wx1 + 1.0, -1, wz1 + 1.4), (-wx1 - 1.0, -wx0 + 1.0, -1, wz1 + 1.4)]
            if side != "front":
                ashlar(k, -half + 1.75, half - 1.75, 0.0, 1.5, rng, [c for c in cut if c[2] < 0], row=1.5, long=(3.4, 4.6), d=0.6, tones=(("DarkStone", 0.8), ("Shade", 0.2)))
            ashlar(k, -half + 1.75, half - 1.75, 1.5, 13.1, rng, cut, row=2.9, long=(4.2, 6.0))
            if side != "front":
                for a, b, c, d in hs:
                    window(k, (a + b) / 2, c, b - a, d - c, through=side != "back", lit=True, sill="Limestone", hood="Limestone")
                    if side != "back":  # the frame inside
                        casing(k.Oak, (a + b) / 2, c, b - a, d - c, -1.5, -1.1, 0.1, 0.3)
    quoins(k, W, -D, 0, 0.3, 13.2, step=2.15, front_max=1.25)
    ringband(k.Limestone, -W, W, -D, 0, [(0.1, 13.1), (0.5, 13.35), (0.5, 13.7), (0.3, 13.95)], 0.5)
    # ---- the floor, the doorstep and the doorway
    bx(k.Honey, -W + 0.9, W - 0.9, -D + 0.9, -0.8, -0.2, 0.6)
    tbox(k.Limestone, -4.2, 4.2, -0.95, 1.6, -0.1, 0.55, 0.1)
    tbox(k.Shade, -5.2, 5.2, 0.2, 3.0, -0.3, 0.3, 0.1)
    _stone_doorway(k, 3.1, 0.5, 9.8)
    lathe(k.Brass, [(0.5, 0.6), (0.5, 0.86), (0.4, 0.92)], at=(0, 0, 10.95), rot=(-90, 0, 0), seg=10)
    star(k.Oak, 0, 10.95, 0.3, 0.8, 1.0)
    for s in (-1, 1):  # the oak lining seen from inside
        bx(k.Oak, s * 3.4 - 0.3, s * 3.4 + 0.3, -1.7, -1.15, 0.5, 10.2)
    bx(k.Oak, -4.0, 4.0, -1.75, -1.1, 9.8, 10.7)
    _double_door(k, 3.75, 0.75, 9.5, 2.85)
    # ---- shop windows, their awnings and what's in them
    for s in (-1, 1):
        a, b = sorted((s * wx0, s * wx1))
        _shopfront(k, a, b, wz0, wz1)
        awning(k, a - 0.9, b + 0.9, 12.4, 9.5, 4.4, y=0.5)
        bx(k.Honey, a - 0.2, b + 0.2, -2.9, -0.8, 2.0, wz0 - 0.3)
        bx(k.Oak, a - 0.3, b + 0.3, -3.1, -2.8, 0.5, wz0 + 0.5)
        bx(k.Red, a + 0.2, b - 0.2, -2.83, -1.5, 2.2, 3.16)
        bx(k.Cream, a + 0.0, b - 0.0, -2.87, -0.93, 2.1, 2.5)
        for x in (a, b):
            bx(k.Oak, x - 0.25, x + 0.25, -3.08, -1.12, 0.5, wz0 - 0.4)
    # right window (+X): arms. left: groceries and potions
    for x, col, em in ((8.9, "Red", "coin"), (12.2, "Teal", "cross"), (15.5, "Teal", "Yellow")):
        shield(k, T(x, -2.0, 4.5, rot=(8, 0, 0)), color=col, emblem=em, s=1.05)
    for x in (10.5, 13.9):
        sword(k, T(x, -2.0, 7.0, rot=(0, 180, 0)), 3.5)
        bx(k.Oak, x - 0.35, x + 0.35, -2.5, -1.8, 3.05, 3.6)
    for x, r in ((9.6, 10), (14.9, -14)):
        with k.at(x, -1.22, 2.5, rot=(0, 0, r)):
            lathe(k.Steel, [(0.5, 0), (0.55, 0.4), (0.4, 0.75)], seg=8, tip=0.95)
            lathe(k.Brass, [(0.58, -0.02), (0.58, 0.14)], seg=8)
    with k.at(12.2, -1.22, 2.48):  # a little chest of coins
        cbox(k.Oak, (1.3, 0.56, 0.6), at=(0, 0, 0.3), c=0.06)
        for x in (-0.4, 0.4):
            bx(k.Brass, x - 0.08, x + 0.08, -0.32, 0.32, 0.02, 0.66)
        for x, y in ((-0.1, 0.1), (0.1, -0.1), (0.02, 0.14)):
            lathe(k.Brass, [(0.17, 0), (0.17, 0.09)], at=(x, y, 0.58), rot=(90 * x, 60 * y, 0), seg=7)
    for x, c in ((-8.6, "Red"), (-9.9, "Violet"), (-11.2, "Teal"), (-12.5, "Red")):
        flask(getattr(k, c), k.Honey, (x, -2.1, 3.14), 0.6)
    for x in (-13.8, -15.2):
        lathe(k.Yellow, [(0.6, 0), (0.64, 0.3), (0.6, 0.6)], at=(x, -2.1, 3.14), seg=9)
    lathe(k.Yellow, [(0.5, 0), (0.54, 0.25), (0.5, 0.5)], at=(-14.5, -2.1, 3.72), seg=9)
    for i in range(4):
        k.Rope.ball(0.46, at=(-9.0 - i * 1.1, -1.2, 2.75), squash=(0.8, 1.0, 0.75), rot=(0, 0, 14 * (i % 3)))
    for i, x in enumerate((-14.0, -15.0, -16.0)):
        getattr(k, ("Red", "Leaf", "Yellow")[i]).ball(0.36, at=(x, -1.24, 2.8))
    # ---- the upper floor: plaster walls in an oak frame, standing out over the ground floor
    W2, Y0, Y1 = 19.4, -31.7, 0.9
    zs0, zs1 = 14.5, 23.5
    d2 = (Y1 - Y0) / 2
    bx(k.Honey, -W2 + 0.1, W2 - 0.1, Y0 + 0.1, Y1 - 0.1, 14.0, 14.7)
    for i in range(9):  # joist ends under the jetty
        x = -18.2 + 36.4 * i / 8
        for y0, y1 in ((Y1 - 1.37, Y1 + 0.15), (Y0 - 0.15, Y0 + 1.1)):
            bx(k.Oak, x - 0.35, x + 0.35, y0, y1, 13.75, 14.45)
    ringband(k.Oak, -W2, W2, Y0, Y1, [(0.14, 14.4), (0.24, 14.6), (0.24, 15.2), (0.14, 15.4)], 0.6)
    frame = {
        "front": ([-18.95, -11.75, -4.5, 4.5, 11.75, 18.95], [(-15.3, True), (-8.15, False), (8.15, True), (15.3, False)]),
        "back": ([-18.95, -6.3, 6.3, 18.95], [(-12.5, False), (0, True), (12.5, False)]),
        "left": ([-d2 + 0.45, -5.6, 5.6, d2 - 0.45], [(-10.6, True), (10.6, False)]),
        "right": ([-d2 + 0.45, -5.6, 5.6, d2 - 0.45], [(-10.6, False), (10.6, True)]),
    }
    for side, (posts, spots) in frame.items():
        half = W2 if side in ("front", "back") else d2
        with face(k, side, W2, Y0, Y1):
            wall(k.Plaster, -half, half, zs0, zs1, -1.0, 0.0, [(x - 1.4, x + 1.4, 18.1, 22.4) for x, _ in spots], back=False)
            for x in posts:
                board(k.Oak, (x, 15.2), (x, zs1), 0.9, -0.3, 0.22)
            board(k.Oak, (-half, 17.2), (half, 17.2), 0.62, -0.3, 0.16)
            board(k.Oak, (-half, 23.0), (half, 23.0), 0.9, -0.3, 0.26)
            for x, lit in spots:
                window(k, x, 18.1, 2.8, 4.3, lit=lit, curtain=None if lit else "Cream", nz=3 if side != "back" else 2)
                if side != "back":
                    shutters(k, k.Teal, x, 18.1, 2.8, 4.3, lw=1.3, tilt=(rng.uniform(1, 5), rng.uniform(1, 5)), hinges=side == "front")
            for a, b in zip(posts, posts[1:]):  # braces under the rail, and up to the plate
                if side == "front" and abs(a + b) < 1:
                    continue
                m = (a + b) / 2
                board(k.Oak, (a + 0.4, 15.4), (m, 16.95), 0.42, -0.3, 0.12)
                board(k.Oak, (b - 0.4, 15.4), (m, 16.95), 0.42, -0.3, 0.105)
                if b - a > 9:
                    for e, s in ((a, 1), (b, -1)):
                        board(k.Oak, (e + s * 0.4, 20.2), (e + s * 1.5, 22.7), 0.42, -0.3, 0.12)
            if side in ("left", "right"):  # the gable ends
                slab(k.Plaster, [(-d2, 23.0), (d2, 23.0), (14.6, 24.0), (0, 35.4), (-14.6, 24.0)], -1.0, 0.0)
                board(k.Oak, (-12.0, 25.6), (12.0, 25.6), 0.7, -0.3, 0.2)
                board(k.Oak, (-6.6, 30.4), (6.6, 30.4), 0.7, -0.3, 0.2)
                for s in (-1, 1):
                    board(k.Oak, (s * 14.4, 23.6), (s * 0.3, 34.8), 0.9, -0.3, 0.24)
                    board(k.Oak, (s * 3.0, 25.6), (s * 3.0, 30.4), 0.7, -0.3, 0.16)
                    board(k.Oak, (s * 3.4, 26.0), (s * 6.4, 29.9), 0.5, -0.3, 0.12)
                    board(k.Oak, (s * 11.0, 25.8), (s * 7.2, 28.6), 0.5, -0.3, 0.13)
                    board(k.Oak, (s * 0.4, 34.0), (s * 2.6, 30.6), 0.45, -0.3, 0.12)
                    board(k.Oak, (s * 7.5, 23.4), (s * 7.5, 25.4), 0.6, -0.3, 0.14)
                window(k, 0, 26.3, 3.0, 3.2, lit=side == "right", nx=2, nz=2, deep=-1)
                board(k.Oak, (0, 30.4), (0, 34.6), 0.7, -0.3, 0.22)
    # ---- the oriel under its gable
    with k.at(0, Y1, 0):
        k.Oak.loft([[(-x, -0.3, z), (x, -0.3, z), (x, y, z), (-x, y, z)] for x, y, z in ((2.2, 0.1, 13.0), (2.6, 0.5, 13.7), (3.3, 0.8, 14.0), (3.7, 1.5, 15.1), (3.9, 1.75, 15.2), (3.9, 1.75, 15.6))])
        for x in (-2.9, 0, 2.9):  # carved corbels
            k.Oak.poly_yz([(-0.6, 11.9), (-0.05, 11.9), (0.35, 12.6), (0.6, 13.2), (1.3, 14.2), (1.3, 15.0), (-0.6, 15.0)], 0.7, x=x)
        bx(k.Oak, -3.6, 3.6, -0.3, 1.5, 15.5, 17.8)
        for x in (-2.35, 0.0, 2.35):
            casing(k.Oak, x, 15.95, 1.7, 1.4, 1.4, 1.66, 0.0, 0.16)
            chip(k.Teal, rect(x - 0.72, x + 0.72, 16.05, 17.25), 1.4, 1.6, 0.12)
        for s in (-1, 1):
            with k.at(s * 3.6, 0.7, 0, rot=(0, 0, -90 * s)):
                chip(k.Teal, rect(-0.45, 0.5, 16.05, 17.25), -0.1, 0.12, 0.1)
        bx(k.Lit, -3.2, 3.2, -0.4, 1.1, 17.7, 23.3)
        bx(k.Glass, -3.42, 3.42, -0.3, 1.32, 17.6, 23.4)
        for x in (-3.4, -1.15, 1.15, 3.4):
            bx(k.Oak, x - 0.2, x + 0.2, 1.1, 1.55, 17.6, 23.4)
        for x in (-2.27, 0, 2.27):
            bx(k.Oak, x - 0.07, x + 0.07, 1.25, 1.42, 17.6, 23.4)
        for z in (19.5, 21.3):
            bx(k.Oak, -3.5, 3.5, 1.2, 1.46, z - 0.08, z + 0.08)
        for s in (-1, 1):
            for z in (19.5, 21.3):
                bx(k.Oak, s * 3.4 - 0.1, s * 3.4 + 0.1, -0.2, 1.3, z - 0.07, z + 0.07)
            bx(k.Oak, s * 3.45 - 0.16, s * 3.45 + 0.16, -0.2, 0.25, 17.6, 23.4)
        ringband(k.Oak, -3.5, 3.5, -0.2, 1.5, [(0.1, 17.5), (0.4, 17.65), (0.4, 17.95), (0.1, 18.05)], 0.5)
        ringband(k.Oak, -3.5, 3.5, -0.2, 1.5, [(0.1, 22.7), (0.3, 22.9), (0.3, 23.3), (0.5, 23.5), (0.5, 23.8)], 0.5)
        flower_box(k, 0, 17.35, 6.6, rng, y=1.8, out=1.0, colors=("Violet", "Yellow", "Cream"))
        slab(k.Plaster, [(-4.9, 22.5), (4.9, 22.5), (4.9, 23.6), (0, 30.2), (-4.9, 23.6)], -3.0, 0.02)
        for s in (-1, 1):
            board(k.Oak, (s * 4.75, 23.35), (s * 0.05, 29.75), 0.8, -0.3, 0.3)
            board(k.Oak, (s * 1.9, 23.9), (s * 1.9, 27.0), 0.5, -0.3, 0.18)
            board(k.Oak, (s * 2.2, 24.0), (s * 3.6, 25.0), 0.4, -0.3, 0.16)
        board(k.Oak, (-1.95, 27.3), (1.95, 27.3), 0.6, -0.3, 0.24)
        board(k.Oak, (0, 27.4), (0, 29.8), 0.5, -0.3, 0.2)
        shield(k, T(0, 0.16, 25.6), color="Red", emblem="coin", s=1.25)
        prof = curve([(6.3, 22.5), (4.9, 23.75), (0, 30.5)], 4)
        for rot in (-90, 90):
            with k.at(0, 0, 0, rot=(0, 0, rot)):
                a, b = (-2.7, 10.0) if rot < 0 else (-10.0, 2.7)
                tiles(k, a, b, prof, rng, tones, tile=2.4, under=k.Oak, under_t=0.4)
                barge(k.Oak, [(p[0] + (0.1 if i == 0 else 0), p[1]) for i, p in enumerate(prof)], (-2.6 if rot < 0 else 2.6), 0.36, 0.1, 0.95)
        ridge(k.RoofDark, (0, 2.85, 30.62), (0, -10.0, 30.62), 0.55)
        finial(k.Brass, (0, 2.6, 30.95), 0.8)
    # ---- the main roof
    yr = (Y0 + Y1) / 2
    prof = curve([(17.9, 22.3), (15.0, 24.3), (0, 36.2)], 8)
    xv = 20.5
    for rot in (0, 180):
        with k.at(0, yr, 0, rot=(0, 0, rot)):
            skip = [(-4.0, 4.0, 0, 3)] if rot == 0 else []
            tiles(k, -xv, xv, prof, rng, tones, tile=2.75, t=0.44, under=k.Oak, under_t=0.5, skip=skip)
            for x in (-xv + 0.05, xv - 0.05):
                barge(k.Oak, [(p[0] + (0.15 if i == 0 else 0), p[1]) for i, p in enumerate(prof)], x, 0.42, 0.22, 1.2)
            for i in range(10):  # rafter feet
                x = -18.0 + 4.0 * i
                if rot or abs(x) > 6.5:
                    beam(k.Oak, (x, 16.0, 23.05), (x, 17.75, 21.85), 0.42, 0.5)
    ridge(k.RoofDark, (-xv - 0.2, yr, 36.35), (xv + 0.2, yr, 36.35), 0.62, 2.05)
    for s in (-1, 1):
        finial(k.Brass, (s * (xv - 0.1), yr, 36.7), 0.85)
    for x, lit in ((-11.1, True), (11.1, False)):
        dormer(k, x, -2.6, 26.1, 4.6, 3.0, 2.6, 7.8, rng, tones, lit=lit)
    chimney(k, -13.0, yr - 8.2, 27.0, 40.2, 3.0, 2.4)
    # ---- the clock and bell turret
    with k.at(0, yr, 0):
        bx(k.Plaster, -2.0, 2.0, -2.0, 2.0, 33.0, 40.4)
        for sx in (-1, 1):
            for sy in (-1, 1):
                bx(k.Oak, sx * 1.95 - 0.28, sx * 1.95 + 0.28, sy * 1.95 - 0.28, sy * 1.95 + 0.28, 32.7, 42.9)
        band(k.Oak, -2.1, 2.1, -2.1, 2.1, [(0.0, 40.0), (0.3, 40.2), (0.3, 40.5), (0.12, 40.62)])
        for rot in (0, 90, 180, 270):
            with k.at(0, 0, 0, rot=(0, 0, rot)):
                clock(k, (0, 2.0, 38.55), 1.35, ticks=rot == 0)
                sweep(k.Oak, arc(0, 41.2, 1.6, 0, 180, 4), bar(-0.02, 0.4, 1.8, 2.2))
        band(k.Oak, -2.1, 2.1, -2.1, 2.1, [(0.05, 42.7), (0.25, 42.85), (0.25, 43.2)])
        lathe(k.Brass, [(0.86, 40.75), (0.7, 41.0), (0.52, 41.6), (0.4, 42.1), (0.12, 42.3)], seg=9)
        k.Iron.ball(0.2, at=(0, 0, 40.8))
        bx(k.Oak, -2.0, 2.0, -0.14, 0.14, 42.3, 42.7)
        for j, (r0, z0, r1, z1) in enumerate(((2.95, 42.9, 1.95, 44.2), (2.15, 44.0, 1.25, 45.6), (1.4, 45.45, 0.55, 47.1))):
            lathe(k.Roof if j != 1 else k.RoofDark, [(r0 * 1.2, z0), (r0 * 1.2, z0 + 0.22), (r1 * 1.2, z1)], seg=4, spin=TAU / 8)
        finial(k.Brass, (0, 0, 46.9), 0.8, 1.4)
        slab(k.Brass, [(-0.9, 49.5), (-0.5, 49.35), (0.1, 49.2), (0.5, 49.4), (0.75, 50.0), (1.0, 50.05), (0.75, 50.35), (0.5, 50.4), (0.25, 49.95), (-0.2, 49.85), (-0.6, 50.4), (-1.05, 50.2)], -0.08, 0.08)
        bx(k.Brass, -0.05, 0.05, -0.05, 0.05, 48.4, 49.4)
    # ---- what hangs on the front
    for s in (-1, 1):
        wall_lantern(k, out_glow, s * 5.75, 12.2, 0.9, 1.5, y=0.2)
    sx = 18.95
    py = sign_bracket(k, sx, 17.8, 4.6, 1.0, y=1.1)
    with k.at(sx, (py[0] + py[1]) / 2, 15.0, rot=(0, 0, 90)):
        for rot in (0, 180):
            shield(k, T(0, 0, 0, rot=(0, 0, rot)) @ T(0, 0.13, 0), color="Red", emblem="coin", s=1.7)
    ivy(k, [(-18.3, 0.42, 0.2), (-18.5, 0.42, 4.5), (-17.9, 0.42, 8.5), (-18.4, 0.42, 12.8)], rng, 34, 0.95, size=(0.6, 1.0))
    ivy(k, [(-19.25, -1.6, 0.2), (-19.25, -2.4, 4.0), (-19.25, -1.8, 8.0), (-19.25, -3.4, 12.4)], rng, 36, 1.6, normal=(-1, 0, 0), size=(0.6, 1.1))
    ivy(k, [(19.1, -27.5, 0.2), (19.1, -26.4, 4.0), (19.1, -27.6, 9.5)], rng, 28, 1.5, normal=(1, 0, 0), size=(0.6, 1.1))
    # ---- goods on the pavement
    _crop(k, (8.8, 2.2, 0), ("Red", "Red", "Yellow"), rng)
    _crop(k, (12.2, 2.2, 0), ("Leaf", "LeafDark"), rng)
    _crop(k, (15.6, 2.1, 0), ("Yellow", "Yellow", "Rope"), rng, tilt=24)
    barrel(k, (-8.4, 1.9, 0), 1.15, 2.9)
    with k.at(-8.4, 1.9, 2.2):  # brooms standing in it
        for dx, dy, lean in ((0.3, 0.2, 10), (-0.3, 0.1, -8), (0.0, -0.3, 3)):
            beam(k.Honey, (dx, dy, 0), (dx + lean * 0.06, dy, 4.4), 0.16)
        k.Rope.loft([[(0.45, 0.0, 4.2), (1.15, 0.0, 4.2), (1.15, 0.4, 4.2), (0.45, 0.4, 4.2)], [(0.35, -0.1, 5.2), (1.5, -0.1, 5.2), (1.5, 0.5, 5.2), (0.35, 0.5, 5.2)]])
    barrel(k, (-11.0, 1.7, 0), 1.1, 2.7)
    sack(k, (-11.0, 1.7, 2.72), 0.62, 1.0)
    crate(k, (-13.6, 1.8, 0), (2.2, 2.0, 2.0), 6)
    crate(k, (-13.4, 1.7, 2.02), (1.5, 1.4, 1.4), -10)
    sack(k, (-16.0, 1.8, 0), 0.85, 1.6, 20)
    sack(k, (-17.4, 1.5, 0), 0.75, 1.4, -10)
    for s in (-1, 1):
        pot_plant(k, (s * 5.9, 1.9, 0), rng, 0.95, kind="topiary")
    # behind the shop: a back door, barrels, firewood
    with face(k, "back", W, -D, 0):
        bx(k.Oak, -2.4, 2.4, -0.3, 0.46, -0.2, 9.0)
        slab(k.Teal, rect(-1.8, 1.8, 0.3, 8.2), 0.3, 0.6, 0.06)
        for x in (-0.9, 0.9):
            for a, b in ((1.0, 3.6), (4.4, 7.6)):
                chip(k.Teal, rect(x - 0.62, x + 0.62, a, b), 0.5, 0.74, 0.14)
        k.Brass.ball(0.2, at=(-1.4, 0.8, 4.1))
        tbox(k.Shade, -3.0, 3.0, 0.0, 1.8, -0.1, 0.4, 0.1)
        crate(k, (6.0, 1.8, 0), 2.4, 8)
        crate(k, (8.7, 1.6, 0), 2.0, -6)
        crate(k, (6.8, 1.7, 2.42), 1.8, 24)
        barrel(k, (-6.0, 1.8, 0))
        for r, cnt in enumerate((5, 4, 3)):
            for i in range(cnt):
                lathe(k.Honey, [(0.42, 0), (0.42, 2.0)], at=(-15.4 + i * 0.9 + r * 0.45, 0.5, 0.45 + r * 0.76), rot=(-90, 0, 0), seg=6)
    _shop_inside(k, rng, in_glow)
    return k.pieces()


def _shop_inside(k, rng, glow):
    F = 0.6
    # posts and beams
    for x in (-9.0, 9.0):
        bx(k.Oak, x - 0.5, x + 0.5, -29.9, -1.1, 13.0, 14.1)
        for y in (-9.5, -19.5):
            bx(k.Oak, x - 0.45, x + 0.45, y - 0.45, y + 0.45, 0.5, 13.2)
            tbox(k.Shade, x - 0.75, x + 0.75, y - 0.75, y + 0.75, 0.5, 1.5, 0.15)
            bx(k.Oak, x - 0.6, x + 0.6, y - 0.6, y + 0.6, 12.2, 12.6)
            for s in (-1, 1):
                beam(k.Oak, (x, y + s * 0.3, 10.8), (x, y + s * 2.6, 13.2), 0.5, up=(1, 0, 0))
    for i in range(7):
        y = -3.0 - 4.2 * i
        bx(k.Oak, -17.7, 17.7, y - 0.28, y + 0.28, 13.45, 14.1)
    # rugs
    rug(k, -2.8, 2.8, -13.6, -2.4, F + 0.06)
    rug(k, -5.2, 5.2, -19.6, -15.0, F + 0.06, field="Teal", inner="Red")
    # ---- the counter
    with k.at(0, -22.0, 0):
        bx(k.Oak, -8.0, 8.0, -1.2, 1.2, 0.5, 3.7)
        for i in range(5):
            x = -6.4 + 3.2 * i
            chip(k.Honey, rect(x - 1.15, x + 1.15, 1.35, 3.1), 1.1, 1.36, 0.28)
        bx(k.Honey, -8.15, 8.15, -1.25, 1.36, 0.5, 0.95)
        k.Honey.loft([[(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)] for x, y, z in ((8.1, 1.3, 3.5), (8.3, 1.5, 3.65), (8.3, 1.5, 3.9), (8.2, 1.4, 4.0))])
        for x in (-7.9, -4.8, -1.6, 1.6, 4.8, 7.9):
            bx(k.Honey, x - 0.2, x + 0.2, 1.1, 1.4, 0.6, 3.6)
        zt = 4.0
        with k.at(4.6, 0, zt):  # scales
            lathe(k.Brass, [(0.6, 0), (0.22, 0.26), (0.1, 1.9)], seg=7)
            k.Brass.ball(0.18, at=(0, 0, 1.95))
            beam(k.Brass, (-1.15, 0, 1.66), (1.15, 0, 1.9), 0.13)
            for x, zz in ((-1.1, 1.66), (1.1, 1.88)):
                for a in (0.5, 3.64):
                    beam(k.Brass, (x, 0, zz), (x + math.cos(a) * 0.45, math.sin(a) * 0.45, zz - 0.95), 0.05)
                lathe(k.Brass, [(0.2, zz - 1.12), (0.52, zz - 0.94)], at=(x, 0, 0), seg=8)
            for dx in (-0.12, 0.14):
                lathe(k.Red, [(0.14, 0), (0.1, 0.22)], at=(1.1 + dx, dx, 0.92), seg=6)
        with k.at(0.4, 0.1, zt, rot=(0, 0, 8)):  # the ledger, an inkwell and quill
            bx(k.Oak, -0.95, 0.95, -0.65, 0.65, 0, 0.1)
            for s in (-1, 1):
                k.Cream.loft([[(s * 0.02, -0.58, 0.05), (s * 0.88, -0.58, 0.05), (s * 0.88, 0.58, 0.05), (s * 0.02, 0.58, 0.05)], [(s * 0.02, -0.58, 0.26), (s * 0.86, -0.58, 0.16), (s * 0.86, 0.58, 0.16), (s * 0.02, 0.58, 0.26)]])
        lathe(k.Dark, [(0.22, 0), (0.26, 0.2), (0.14, 0.32)], at=(1.9, 0.3, zt), seg=7)
        k.Cream.loft([[(1.9, 0.28, zt + 0.2), (1.96, 0.3, zt + 0.2), (1.92, 0.34, zt + 0.2)], [(2.0, 0.2, zt + 0.7), (2.24, 0.3, zt + 0.8), (2.04, 0.36, zt + 0.7)]], tip=(2.35, 0.3, zt + 1.5))
        for x, y, n in ((-1.6, 0.4, 5), (-2.0, 0.0, 3), (-1.5, -0.2, 2), (-2.3, 0.5, 1)):
            lathe(k.Brass, [(0.2, 0), (0.2, 0.1 * n)], at=(x, y, zt), seg=8)
        lathe(k.Brass, [(0.36, 0), (0.26, 0.3), (0.06, 0.42)], at=(-3.4, 0.6, zt), seg=7)
        lathe(k.Clear, [(0.5, 0), (0.58, 0.9), (0.4, 1.1)], at=(-5.2, 0.1, zt), seg=8)
        for i in range(3):
            k.Red.ball(0.27, at=(-5.2 + 0.16 * math.cos(i * 2.1), 0.1 + 0.16 * math.sin(i * 2.1), zt + 0.28 + 0.2 * i))
        lathe(k.Brass, [(0.42, 1.08), (0.42, 1.2), (0.1, 1.3)], at=(-5.2, 0.1, zt), seg=8)
        with k.at(-6.9, 0, zt):
            bx(k.Oak, -0.6, 0.6, -0.5, 0.5, 0, 0.14)
            lathe(k.Steel, [(0.4, 0.14), (0.46, 0.5), (0.42, 0.8)], seg=8, tip=1.2)
        with k.at(7.0, 0.1, zt):
            for i, c in enumerate(("Red", "Teal", "Oak")):
                bx(getattr(k, c), -0.6 + 0.03 * i, 0.6 - 0.03 * i, -0.42, 0.42 - 0.03 * i, 0.02 + 0.22 * i, 0.22 + 0.22 * i)
    # ---- shelves along the back, with weapons over them, and down the sides
    for x, w in ((-11.3, 9.6), (-0.9, 9.6), (9.3, 9.2)):
        with k.at(x, -29.6, F):
            shelf_unit(k, w, 8.6, 1.9, 3, rng, _shop_stock(rng))
    for i, x in enumerate((-11.3, -0.9, 9.3)):
        shield(k, T(x, -29.5, 11.4), color=("Red", "Teal", "Teal")[i], emblem="cross", s=0.95)
        for s in (-1, 1):
            sword(k, T(x - s * 1.5, -29.4, 10.0, rot=(0, s * 46, 0)), 3.6)
    for s in (-1, 1):
        with k.at(s * 17.36, -15.5, F, rot=(0, 0, 90 * s)):
            shelf_unit(k, 9.6, 8.6, 1.9, 3, rng, _shop_stock(rng))
    for x, y, c in ((-15.6, -7.4, "Red"), (-15.8, -24.0, "Leaf")):
        barrel(k, (x, y, F), 1.15, 2.6, lid=False)
        for i in range(4):
            a = i / 4 * TAU + 0.3
            getattr(k, c).ball(0.48, at=(x + math.cos(a) * 0.46, y + math.sin(a) * 0.46, F + 2.5))
    sack(k, (-13.2, -5.6, F), 0.9, 1.6, 15)
    sack(k, (-13.6, -7.8, F), 0.8, 1.4, 80)
    crate(k, (15.4, -24.6, F), 2.2, 5)
    crate(k, (15.2, -24.5, F + 2.22), 1.5, -14)
    armour_stand(k, 14.6, -5.6, F, 205, "Steel", "Red")
    armour_stand(k, 15.3, -9.0, F, 110, "Iron", "Teal")
    with k.at(9.0, -14.5, F):  # a rack of swords and axes
        for s in (-1, 1):
            bx(k.Oak, s * 2.6 - 0.2, s * 2.6 + 0.2, -0.9, 0.9, 0, 0.3)
            bx(k.Oak, s * 2.6 - 0.16, s * 2.6 + 0.16, -0.16, 0.16, 0.1, 3.2)
        for z in (0.9, 2.6):
            bx(k.Oak, -2.7, 2.7, -0.32, 0.32, z - 0.14, z + 0.14)
        for i, x in enumerate((-1.75, -0.4, 1.75)):
            if i % 2:
                axe(k, T(x, 0.0, 0.4), 3.4)
            else:
                sword(k, T(x, 0.0, 4.4, rot=(0, 180, 0)), 3.6)
    with k.at(-9.6, -14.5, F):  # a table of bread, cheese and potions
        for sx in (-1, 1):
            for sy in (-1, 1):
                bx(k.Oak, sx * 2.0 - 0.18, sx * 2.0 + 0.18, sy * 1.0 - 0.18, sy * 1.0 + 0.18, 0, 2.5)
        cbox(k.Honey, (4.8, 2.8, 0.3), at=(0, 0, 2.6), c=0.08)
        bx(k.Red, -1.0, 1.0, -1.48, 1.48, 2.5, 2.8)
        for i in range(4):
            k.Rope.ball(0.42, at=(-1.9 + 0.1 * i, -0.8 + 0.55 * i, 3.0), squash=(1.2, 0.8, 0.75))
        lathe(k.Yellow, [(0.55, 0), (0.6, 0.25), (0.55, 0.5)], at=(0, 0.5, 2.78), seg=9)
        lathe(k.Cream, [(0.5, 0), (0.3, 0.1), (0.55, 0.7)], at=(0, -0.7, 2.78), seg=8)
        for i, c in enumerate(("Red", "Violet", "Teal")):
            flask(getattr(k, c), k.Honey, (1.6, -0.8 + 0.8 * i, 2.74), 0.36)
    # ---- what hangs from the beams
    for x in (-12.0, -13.6):
        k.Rope.cyl(0.05, 0.05, 1.6, at=(x, -11.4, 11.9), segments=4)
        ham(k, (x, -11.4, 12.0))
    for x in (12.2, 13.6):
        k.Rope.cyl(0.05, 0.05, 1.4, at=(x, -11.4, 12.1), segments=4)
        for i in range(4):  # strings of onions
            k.Rope.ball(0.36, at=(x + 0.2 * (-1) ** i, -11.4, 12.1 - 0.46 * i))
    for x in (-9.0, 9.0):
        lantern(k, glow, (x, -14.5, 9.9), 0.95, hang=1.4)
    lantern(k, glow, (0, -14.5, 9.6), 1.15, hang=2.4)


# =============================================================================== the forge

F_W, F_D, F_Z = 18.4, 34.0, 0.5

FORGE_POINTS = {
    "Counter": (10.6, -10.8, 0.5),
    "Keeper": (10.6, -18.0, 0.5),
    "Door": (0, -0.5, 0.5),
    "Hearth": (-4.0, -28.5, 4.4),
    "Smoke1": (-4.0, -33.1, 40.8),
    "Smoke2": (-14.6, -17.0, 30.1),
}
FORGE_COLLIDERS = [
    solid_box(-17.6, 17.6, -33.2, -0.2, 0.1, 0.5),  # floor
    solid_box(-11.6, 11.6, -0.4, 2.2, 0.0, 0.26),  # the step
    solid_box(-18.4, -11.0, -1.4, 0.9, 0, 13.0),  # front wings, with the doors and posts
    solid_box(11.0, 18.4, -1.4, 0.9, 0, 13.0),
    solid_box(-11.2, 11.2, -1.4, 0.6, 11.2, 14.0),  # the lintel
    solid_box(-18.6, -17.2, -34, 0, 0, 14),
    solid_box(17.2, 18.6, -34, 0, 0, 14),
    solid_box(-18.4, 18.4, -34.2, -32.8, 0, 14),
    solid_box(-10.2, 2.2, -33.0, -26.2, 0.5, 14),  # hearth and hood
    solid_box(2.2, 8.2, -32.6, -26.2, 0.5, 5.6),  # bellows
    solid_box(-17.4, -11.4, -20.2, -13.8, 0.5, 14),  # furnace
    solid_box(5.2, 17.3, -16.0, -13.2, 0.5, 3.9),  # counter
    solid_box(-5.2, -1.2, -20.8, -18.2, 0.5, 4.2),  # anvil
    solid_box(2.2, 5.2, -23.6, -21.2, 0.5, 4.0),  # the small anvil
    solid_box(-16.8, -10.6, -11.2, -8.0, 0.5, 3.4),  # trough
    solid_box(-15.2, -11.6, -6.6, -2.6, 0.5, 5.2),  # grinding wheel
    solid_box(-17.3, -11.2, -32.8, -22.4, 0.5, 3.8),  # coal bin and sword rack
    solid_box(9.4, 17.3, -32.8, -29.6, 0.5, 4.2),  # bench under the tool wall, ingots
    solid_box(15.6, 17.3, -28.5, -17.0, 0.5, 8.0),  # rack on the right wall
    solid_box(14.2, 17.3, -11.4, -2.0, 0.5, 4.6),  # armour and barrels by the door
    solid_box(13.8, 17.6, 1.6, 4.2, 0, 3.4),  # the anvil and barrel outside
    solid_box(-18.4, -13.4, 1.2, 3.8, 0, 2.8),
]


def _hammer(k, m, s=1.0, head="Steel", shaft="Honey"):
    """A hammer, its shaft up local Z from 0 to 3, head across X, flat in X/Z."""
    with k.at(m=m):
        with k.at(s=s):
            bx(getattr(k, shaft), -0.14, 0.14, -0.14, 0.14, 0, 2.6)
            cbox(getattr(k, head), (1.9, 0.72, 0.8), at=(0, 0, 2.9), c=0.12)
            bx(k.Brass, -0.24, 0.24, -0.4, 0.4, 2.4, 2.62)


def _tongs(k, m, length=2.6):
    with k.at(m=m):
        for s in (-1, 1):
            k.Iron.tube([(s * 0.3, 0, 0), (s * 0.16, 0, length * 0.62), (-s * 0.14, 0, length * 0.72), (-s * 0.26, 0, length * 0.88), (-s * 0.04, 0, length)], [0.09] * 5, sides=4)


def _anvil(k, at, rot=0.0, s=1.0, hot=None):
    """An anvil on a hooped stump, its horn along local +X; `hot` lays a glowing blade on it."""
    with k.at(*at, rot=(0, 0, rot), s=s):
        lathe(k.Oak, [(1.15, 0), (1.0, 0.3), (0.95, 1.5)], seg=9)
        lathe(k.Iron, [(1.08, 0.9), (1.05, 1.15)], seg=9)
        st = k.Iron
        st.loft([[(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)] for x, y, z in ((1.0, 0.75, 1.5), (0.95, 0.7, 1.75), (0.5, 0.4, 2.1), (0.5, 0.4, 2.3), (1.05, 0.55, 2.65), (1.05, 0.55, 3.2))])
        st.loft([[(1.0, -0.5, 2.7), (1.0, 0.5, 2.7), (1.0, 0.5, 3.18), (1.0, -0.5, 3.18)], [(1.6, -0.3, 2.85), (1.6, 0.3, 2.85), (1.6, 0.3, 3.17), (1.6, -0.3, 3.17)]], tip=(2.3, 0, 3.12))
        bx(k.Steel, -1.1, 1.08, -0.5, 0.5, 3.1, 3.27)
        if hot is not None:
            with k.at(-0.2, 0.05, 3.34, rot=(0, 90, 24)):
                hot.loft([[(-0.06, -0.26, -1.6), (0.06, -0.26, -1.6), (0.06, 0.26, -1.6), (-0.06, 0.26, -1.6)], [(-0.06, -0.24, 1.0), (0.06, -0.24, 1.0), (0.06, 0.24, 1.0), (-0.06, 0.24, 1.0)]], tip=(0, 0, 1.7))
                bx(k.Steel, -0.07, 0.07, -0.16, 0.16, -2.6, -1.58)
            _hammer(k, T(0.75, 0.3, 3.62, rot=(90, 0, 60)), 0.55)


def _truss(k, y, half, z, apex, w=1.0, king=True):
    """A roof truss across the building: tie beam, principal rafters, king post and struts."""
    c = k.Char
    bx(c, -half, half, y - w / 2, y + w / 2, z, z + 1.1)
    for s in (-1, 1):
        beam(c, (s * (half + 0.2), y, z + 0.4), (s * 0.2, y, apex), w * 0.8, 0.9)
        beam(c, (s * 0.4, y, z + 1.4), (s * half * 0.46, y, z + 1.0 + (apex - z) * 0.5), w * 0.6, 0.6)
        # knee braces down to the walls
        beam(c, (s * (half - 0.1), y, z - 3.4), (s * (half - 3.4), y, z + 0.2), w * 0.6, 0.7)
    if king:
        bx(c, -w * 0.45, w * 0.45, y - w * 0.42, y + w * 0.42, z + 0.6, apex - 0.2)
        bx(k.Iron, -w * 0.55, w * 0.55, y - w / 2 - 0.08, y + w / 2 + 0.08, z + 0.25, z + 0.7)


def _barn_door(k, x0, x1, z0, z1, y, flip=1):
    """A sliding plank door on an iron rail, with a ledge-and-brace front."""
    n = 5
    w = (x1 - x0) / n
    for i in range(n):
        slab(k.Honey if i % 2 else k.Oak, rect(x0 + w * i + 0.03, x0 + w * (i + 1) - 0.03, z0 + (0.12 if i == 1 else 0.0), z1), y, y + 0.26)
    for z in (z0 + 1.0, (z0 + z1) / 2, z1 - 1.0):
        board(k.Char, (x0 + 0.05, z), (x1 - 0.05, z), 0.7, y + 0.18, y + 0.46)
    a, b = (x0 + 0.5, x1 - 0.5) if flip > 0 else (x1 - 0.5, x0 + 0.5)
    for lo, hi in ((z0 + 1.2, (z0 + z1) / 2 - 0.2), ((z0 + z1) / 2 + 0.2, z1 - 1.2)):
        board(k.Char, (a, lo), (b, hi), 0.55, y + 0.18, y + 0.42)
    for x in (x0 + 0.8, x1 - 0.8):
        bx(k.Iron, x - 0.16, x + 0.16, y + 0.3, y + 0.62, z1 - 1.4, z1 + 0.75)
        lathe(k.Iron, [(0.42, 0.0), (0.42, 0.24)], at=(x, y + 0.4, z1 + 0.62), rot=(-90, 0, 0), seg=8)
    torus(k.Iron, 0.4, 0.09, at=(x0 + 0.5 if flip < 0 else x1 - 0.5, y + 0.36, (z0 + z1) / 2 - 1.0), rot=(90, 0, 0), seg=8)


def hub_forge():
    """The smithy: a wide gable with an open front between two great posts, two brick chimneys and a
    smoke louvre on the ridge; a glowing hearth, bellows, furnace, anvils and a counter inside."""
    rng = rng_for("HubForge")
    k = Kit()
    W, D, F = F_W, F_D, F_Z
    ember = k.glow("Embers", 30, 1.4, (255, 132, 54))
    glow = k.glow("GlowOut", 24, 0.9)
    tones = (("Roof", 0.6), ("RoofDark", 0.24), ("RoofLight", 0.16))
    H = 13.0
    # ---- stone walls
    win = {"left": [(-6.0, 4.6)], "right": [(-12.4, 4.6), (-4.2, 4.6)], "back": [(10.5, 4.6)]}
    for side in ("back", "left", "right"):
        half = W if side == "back" else D / 2
        with face(k, side, W, -D, 0):
            hs = [(x - 1.6, x + 1.6, 6.2, 6.2 + h) for x, h in win[side]]
            wall(k.Shade, -half, half, -0.3, H + 0.6, -1.0, 0.0, hs)
            cut = [(a - 0.4, b + 0.4, c - 0.6, d + 0.7) for a, b, c, d in hs]
            if side == "back":
                cut.append((-1.6, 9.8, -1, 14))  # the chimney breast
            ashlar(k, -half + 0.1, half - 0.1, 0.0, 1.9, rng, cut if side == "back" else (), row=1.9, long=(3.4, 5.0), d=0.6, tones=(("DarkStone", 0.85), ("Shade", 0.15)))
            ashlar(k, -half + 1.75, half - 1.75, 1.9, 12.2, rng, cut, row=2.6, long=(3.8, 5.6), tones=(("Limestone", 0.55), ("Shade", 0.3), ("DarkStone", 0.15)))
            # inside: a few proud blocks and a dark skirting
            with k.at(0, -1.0, 0, rot=(0, 0, 180)):
                ashlar(k, -half + 1.2, half - 1.2, 0.3, 1.6, rng, row=1.3, long=(4, 6), d=0.24, tones=(("DarkStone", 1.0),))
                for i in range(7 if side != "back" else 4):
                    x, z = rng.uniform(-half + 3, half - 3), rng.uniform(2.6, 11)
                    if all(not (-b - 2.6 < x < -a + 2.6 and c - 1.4 < z < d + 1.4) for a, b, c, d in hs):
                        chip(k.Limestone, rect(x - 1.4, x + 1.4, z - 0.7, z + 0.7), -0.1, 0.16, 0.12)
            for a, b, c, d in hs:
                window(k, (a + b) / 2, c, b - a, d - c, frame="Char", nx=3, nz=3, through=True, lit=True, sill="Limestone", hood="Limestone")
    quoins(k, W, -D, 0, 0.3, 12.3, step=2.0, d=0.4)
    # ---- the front wings
    for s in (-1, 1):
        a, b = sorted((s * 11.0, s * W))
        with k.at(0, 0, 0):
            wall(k.Shade, a, b, -0.3, 13.1, -1.15, 0.0)
            ashlar(k, a + 0.1, b - 0.1, 0.0, 1.9, rng, row=1.9, long=(3, 4), d=0.5, tones=(("DarkStone", 1.0),))
            ashlar(k, a + 0.1, b - 0.1, 1.9, 12.4, rng, row=2.3, long=(2.6, 4.2), d=0.26)
        # the great posts on their stone feet
        x = s * 11.95
        tbox(k.DarkStone, x - 1.35, x + 1.35, -1.6, 1.3, -0.36, 2.4, 0.25)
        tbox(k.Limestone, x - 1.15, x + 1.15, -1.4, 1.1, 2.2, 3.0, 0.15)
        k.Char.loft([[(x - r, -0.15 - r, z), (x + r, -0.15 - r, z), (x + r, -0.15 + r, z), (x - r, -0.15 + r, z)] for r, z in ((0.82, 2.9), (0.92, 3.4), (0.92, 11.4))])
        for z in (4.2, 9.2):
            bx(k.Iron, x - 1.0, x + 1.0, -1.1, 0.85, z, z + 0.45)
            for u in (-0.5, 0.5):
                k.Iron.ball(0.16, at=(x + u, 0.86, z + 0.22))
        # curved braces from the post to the lintel
        sweep(k.Char, arc(s * 8.0, 8.2, 3.2, 0 if s > 0 else 180, 90, 4), bar(-0.32, 0.32, -0.75, 0.45))
        _barn_door(k, *sorted((s * 13.3, s * 18.5)), 0.5, 10.7, 0.62, -s)
    # the lintel and its sill beam
    cbox(k.Char, (37.96, 2.1, 1.9), at=(0, -0.15, 12.15), c=0.16)
    for x in (-18.0, -6.0, 6.0, 18.0):
        bx(k.Iron, x - 0.35, x + 0.35, -1.32, 1.02, 11.1, 13.2)
    bx(k.Iron, -18.6, -12.6, 0.86, 1.06, 11.05, 11.25)
    bx(k.Iron, 12.6, 18.6, 0.86, 1.06, 11.05, 11.25)
    # ---- the floor and the step
    bx(k.Dark, -W + 0.9, W - 0.9, -D + 0.9, -0.1, -0.15, F - 0.12)
    for r in range(8):  # flagstones
        ya, yb = -33.0 + 4.1 * r, -33.0 + 4.1 * (r + 1)
        x = -W + 1.0 - rng.uniform(0, 2.0)
        while x < W - 1.0:
            w = rng.uniform(3.6, 5.6)
            xa, xb = max(x, -W + 0.95), min(x + w, W - 0.95)
            x += w
            if xb - xa > 0.8:
                p = getattr(k, rng.choice(("Flags", "Flags", "Flags", "Shade", "DarkStone")))
                top = F + rng.uniform(-0.03, 0.06)
                p.loft([[(xa + o, ya + o, z), (xb - o, ya + o, z), (xb - o, yb - o, z), (xa + o, yb - o, z)] for o, z in ((0.04, 0.1), (0.1, top))])
    for i in range(6):
        a, b = -11.6 + 23.2 * i / 6, -11.6 + 23.2 * (i + 1) / 6
        tbox(k.Limestone if i % 2 else k.Shade, a + 0.04, b - 0.04, -0.4, 2.2 - 0.12 * (i % 3), -0.22 - 0.03 * (i % 2), 0.26, 0.08)
    # ---- the gable
    ax = 31.4
    slab(k.Plaster, [(-W + 0.3, 12.6), (W - 0.3, 12.6), (16.6, 14.2), (0, ax), (-16.6, 14.2)], -1.1, 0.0)
    for s in (-1, 1):
        board(k.Char, (s * 16.6, 13.9), (s * 0.2, ax - 0.5), 1.0, -0.3, 0.3)
        board(k.Char, (s * 4.6, 13.0), (s * 4.6, 25.2), 0.8, -0.3, 0.22)
        board(k.Char, (s * 10.4, 13.0), (s * 10.4, 19.2), 0.8, -0.3, 0.22)
        board(k.Char, (s * 10.0, 14.0), (s * 5.0, 18.2), 0.55, -0.3, 0.15)
        board(k.Char, (s * 15.0, 13.8), (s * 10.8, 17.0), 0.55, -0.3, 0.15)
        board(k.Char, (s * 4.2, 25.0), (s * 0.5, 28.6), 0.5, -0.3, 0.14)
        window(k, s * 7.5, 20.2, 2.6, 2.6, frame="Char", lit=True, nx=2, nz=2, deep=-1)
    board(k.Char, (-11.6, 19.2), (11.6, 19.2), 0.8, -0.3, 0.26)
    board(k.Char, (-5.6, 25.2), (5.6, 25.2), 0.8, -0.3, 0.26)
    board(k.Char, (0, 25.2), (0, ax - 1.2), 0.7, -0.3, 0.2)
    # the sign: a hooped wooden roundel with two crossed hammers
    with k.at(0, 0.1, 19.2):
        lathe(k.Oak, [(3.5, -0.2), (3.5, 0.55), (3.3, 0.7)], rot=(-90, 0, 0), seg=16)
        hp = [(3.75, 0.0), (3.75, 0.85), (3.25, 0.85), (3.25, 0.0)]
        k.Iron.hoop([[(math.cos(i / 16 * TAU) * r, y, math.sin(i / 16 * TAU) * r) for i in range(16)] for r, y in hp])
        lathe(k.Red, [(3.1, 0.5), (3.1, 0.78)], rot=(-90, 0, 0), seg=16)
        for i in range(8):
            a = (i + 0.5) / 8 * TAU
            k.Brass.ball(0.2, at=(math.cos(a) * 3.5, 0.86, math.sin(a) * 3.5))
        _hammer(k, T(-1.75, 1.05, -2.2, rot=(0, 40, 0)), 1.45)
        _hammer(k, T(1.75, 1.5, -2.2, rot=(0, -40, 0)), 1.45)
    # ---- the roof
    prof = curve([(20.6, 12.2), (17.4, 14.2), (0, 32.2)], 9)
    y0, y1 = -35.4, 2.6
    for rot in (-90, 90):
        with k.at(0, 0, 0, rot=(0, 0, rot)):
            a, b = (-y1, -y0) if rot < 0 else (y0, y1)
            tiles(k, a, b, prof, rng, tones, tile=2.75, t=0.44, under=k.Char, under_t=0.5)
            for x in (a + 0.05, b - 0.05):
                barge(k.Char, [(p[0] + (0.15 if i == 0 else 0), p[1]) for i, p in enumerate(prof)], x, 0.44, 0.22, 1.3)
            for i in range(8):  # rafter feet, and the rafters inside
                x = a + 4.0 + (b - a - 8.0) * i / 7
                beam(k.Char, (x, 17.6, 13.2), (x, 20.4, 11.6), 0.5, 0.6)
                if 0 < i < 7:
                    beam(k.Oak, (x + 0.1, 17.2, 13.6), (x + 0.1, 0.4, 31.0), 0.45, 0.6)
    ridge(k.RoofDark, (0, y1 + 0.15, 32.35), (0, y0 - 0.15, 32.35), 0.65)
    finial(k.Iron, (0, y1, 32.8), 1.0)
    # a hammer-beam frame under the front overhang
    with k.at(0, 2.2, 0):
        for s in (-1, 1):
            for x, z in ((16.6, 13.8), (11.2, 19.4), (5.4, 25.4)):  # purlin ends on brackets
                bx(k.Char, s * x - 0.42, s * x + 0.42, -2.8, 0.25, z - 0.5, z + 0.5)
                k.Char.poly_yz([(-2.4, z - 2.6), (-1.9, z - 2.4), (-0.3, z - 0.9), (-0.3, z - 0.3), (-2.4, z - 0.3)], 0.5, x=s * x)
        board(k.Char, (-5.2, 26.6), (5.2, 26.6), 0.8, -0.4, 0.3, back=True)
        board(k.Char, (0, 26.4), (0, 31.4), 0.7, -0.4, 0.26, back=True)
    # the back gable: boards
    with face(k, "back", W, -D, 0):
        slab(k.Plaster, [(-W + 0.3, 12.8), (W - 0.3, 12.8), (16.6, 14.2), (0, ax), (-16.6, 14.2)], -0.9, -0.05)
        for s in (-1, 1):
            board(k.Char, (s * 16.6, 13.9), (s * 0.2, ax - 0.5), 1.0, -0.3, 0.3)
            board(k.Char, (s * 7.0, 13.4), (s * 7.0, 23.0), 0.8, -0.3, 0.22)
            board(k.Char, (s * 7.4, 14.2), (s * 11.6, 18.4), 0.5, -0.3, 0.15)
        board(k.Char, (-W, 13.5), (W, 13.5), 1.0, -0.3, 0.34)
        board(k.Char, (-8.0, 22.8), (8.0, 22.8), 0.8, -0.3, 0.26)
        board(k.Char, (0, 22.8), (0, ax - 1.0), 0.7, -0.3, 0.2)
    for side in ("left", "right"):  # the wall plate along the sides
        with face(k, side, W, -D, 0):
            board(k.Char, (-D / 2, 12.75), (D / 2, 12.75), 0.9, -0.3, 0.36)
    # the smoke louvre on the ridge
    with k.at(0, -15.0, 0):
        bx(k.Char, -2.2, 2.2, -5.0, 5.0, 29.0, 34.4)
        for s in (-1, 1):
            for i in range(3):
                z = 32.2 + 0.75 * i
                k.Oak.loft([[(s * 2.1, y, z - 0.1), (s * 2.6, y, z - 0.3), (s * 2.6, y, z - 0.12), (s * 2.1, y, z + 0.3)] for y in (-4.6, 4.6)])
            for y in (-4.8, 0, 4.8):
                bx(k.Char, s * 2.35 - 0.35, s * 2.35 + 0.35, y - 0.3, y + 0.3, 29.4, 34.4)
        p2 = curve([(3.6, 33.6), (0, 36.6)], 2)
        for rot in (-90, 90):
            with k.at(0, 0, 0, rot=(0, 0, rot)):
                tiles(k, -5.8, 5.8, p2, rng, tones, tile=2.3, t=0.36, under=k.Char, under_t=0.35)
                for x in (-5.7, 5.7):
                    barge(k.Char, [(3.7, 33.5), (0, 36.6)], x, 0.36, 0.16, 0.8)
        ridge(k.RoofDark, (0, 5.9, 36.72), (0, -5.9, 36.72), 0.46)
    # ---- chimneys
    with k.at(-4.0, -D, 0):  # the main one's breast on the back wall
        rings = [(4.8, 1.5, -0.42), (4.8, 1.5, 1.6), (4.5, 1.3, 1.9), (4.5, 1.3, 11.0), (2.2, 1.0, 15.5), (2.2, 1.0, 37.0)]
        k.Brick.loft([[(-x, -y, z), (x, -y, z), (x, 2.8 if z > 11.5 else 0.4, z), (-x, 2.8 if z > 11.5 else 0.4, z)] for x, y, z in rings])
        for x, z in ((-3.2, 3.4), (2.0, 5.6), (-1.0, 8.6), (3.2, 9.6), (-2.4, 6.6)):  # odd bricks
            bx(k.BrickDark, x - 0.7, x + 0.7, -1.42, -1.2, z - 0.28, z + 0.28)
    with k.at(-4.0, -D + 0.9, 0):
        band(k.Brick, -2.2, 2.2, -1.9, 1.9, [(0.0, 34.6), (0.35, 34.9), (0.35, 35.4), (0.0, 35.6)])
        band(k.BrickDark, -2.2, 2.2, -1.9, 1.9, [(0.0, 36.4), (0.4, 36.8), (0.4, 37.6)])
        band(k.Limestone, -2.2, 2.2, -1.9, 1.9, [(0.6, 37.5), (0.6, 38.0), (0.3, 38.3)])
        for x in (-1.0, 1.0):
            lathe(k.RoofLight, [(0.75, 38.1), (0.6, 39.0), (0.7, 39.8), (0.85, 40.0), (0.8, 40.4), (0.5, 40.4), (0.48, 39.4)], at=(x, 0, 0), seg=8)
    with k.at(-14.6, -17.0, 0):  # the furnace's
        bx(k.Brick, -1.6, 1.6, -1.6, 1.6, 10.0, 26.4)
        band(k.BrickDark, -1.6, 1.6, -1.6, 1.6, [(0.0, 25.2), (0.35, 25.6), (0.35, 26.4)])
        band(k.Limestone, -1.6, 1.6, -1.6, 1.6, [(0.5, 26.3), (0.5, 26.7), (0.3, 27.0)])
        lathe(k.RoofLight, [(0.85, 26.8), (0.7, 28.0), (0.8, 29.0), (0.95, 29.2), (0.9, 29.7), (0.6, 29.7), (0.55, 28.6)], seg=8)
        band(k.Iron, -1.6, 1.6, -1.6, 1.6, [(0.12, 22.4), (0.12, 22.8)])
    # ---- outside: an anvil and a barrel of spears by the doors, lamps, logs, a wheel, barrels
    _anvil(k, (15.6, 3.0, 0), 165, 0.95)
    barrel(k, (-14.6, 2.6, 0), 1.1, 2.7, lid=False)
    for i, (dx, dy) in enumerate(((0.35, 0.2), (-0.4, 0.1), (0.0, -0.35))):
        beam(k.Honey, (-14.6 + dx, 2.6 + dy, 0.4), (-14.6 + dx * 2.0, 2.6 + dy * 1.6, 6.4 + 0.4 * i), 0.2)
        with k.at(-14.6 + dx * 2.0, 2.6 + dy * 1.6, 6.3 + 0.4 * i):
            lathe(k.Steel, [(0.14, 0), (0.3, 0.35)], seg=4, tip=1.3)
    crate(k, (-17.2, 2.4, 0), 2.0, 10)
    for i, (x, z) in enumerate(((-17.4, 2.2), (-16.9, 2.5))):
        torus(k.Steel, 0.5, 0.13, at=(x, 2.4 + 0.2 * i, 2.14 + 0.14 * i), rot=(0, 0, 40 * i), seg=8, part=(-60, 240))
    for s in (-1, 1):
        with k.at(s * 11.95, 0.75, 0):
            wall_lantern(k, glow, 0, 8.6, 0.95, 1.5)
    with face(k, "left", W, -D, 0):
        for r, cnt in enumerate((7, 6, 5, 4)):
            for i in range(cnt):
                lathe(k.Honey if (i + r) % 4 else k.Oak, [(0.46, 0), (0.46, 2.0)], at=(6.0 + i * 1.0 + r * 0.5, 0.3, 0.46 + r * 0.82), rot=(-90, 0, 0), seg=6)
        for x in (5.2, 13.4):
            bx(k.Char, x - 0.2, x + 0.2, 0.2, 2.2, 0, 4.6)
        ivy(k, [(-12.4, 0.4, 0), (-11.8, 0.4, 5), (-12.8, 0.4, 10.4)], rng, 30, 1.6, size=(0.6, 1.1), dark="Leaf")
    with face(k, "right", W, -D, 0):
        barrel(k, (-12.0, 1.7, 0))
        barrel(k, (-9.4, 1.6, 0), 1.0, 2.6)
        # a cart wheel leaning on the wall
        with k.at(9.6, 0.95, 2.3, rot=(80, 0, 0)):
            torus(k.Oak, 2.1, 0.22, seg=14)
            torus(k.Iron, 2.34, 0.1, seg=14, sides=3)
            lathe(k.Oak, [(0.42, -0.35), (0.42, 0.35)], seg=7)
            for i in range(8):
                a = i / 8 * TAU
                beam(k.Oak, (0, 0, 0), (math.cos(a) * 2.0, math.sin(a) * 2.0, 0), 0.2)
        ivy(k, [(13.6, 0.4, 0), (14.2, 0.4, 4), (13.4, 0.4, 8)], rng, 22, 1.4, size=(0.6, 1.1), dark="Leaf")
    _forge_inside(k, rng, ember)
    return k.pieces()


def _forge_inside(k, rng, ember):
    F = F_Z
    W = F_W
    # ---- trusses, purlins and what hangs from them
    for y in (-8.0, -18.0, -27.6):
        _truss(k, y, 17.5, 13.2, 30.6)
    for s in (-1, 1):
        for x, z in ((11.4, 19.7), (5.6, 25.7)):
            beam(k.Char, (s * x, -0.8, z), (s * x, -33.2, z), 0.7, 0.8)
    for x, y, z0 in ((-7.0, -18.0, 8.2), (6.6, -18.0, 9.4), (-9.0, -8.0, 9.6)):
        chain(k.Iron, (x, y, 13.3), (x, y, z0 + 0.8), 0.34, 0.09)
        with k.at(x, y, z0):  # a hook
            k.Iron.tube([(0, 0, 0.8), (0, 0, 0.3), (0.28, 0, 0.0), (0.0, 0, -0.36), (-0.36, 0, -0.1)], [0.13, 0.13, 0.13, 0.12, 0.05], sides=5)
    # a pulley wheel with a casting on its rope, the rope's end coiled on the floor
    lathe(k.Oak, [(0.9, -0.16), (0.7, 0.0), (0.9, 0.16)], at=(-8.0, -19.1, 12.2), rot=(90, 0, 0), seg=10)
    bx(k.Iron, -8.2, -7.8, -19.5, -18.3, 12.1, 13.6)
    k.Cream.tube([(-7.15, -19.1, 12.2), (-7.1, -19.1, 8.0)], [0.1] * 2, sides=4)
    k.Cream.tube([(-8.85, -19.1, 12.2), (-8.9, -19.1, 4.0), (-9.2, -19.2, F + 0.2)], [0.1] * 3, sides=4)
    torus(k.Cream, 0.6, 0.16, at=(-9.4, -19.6, F + 0.14), seg=8)
    torus(k.Cream, 0.5, 0.14, at=(-9.4, -19.6, F + 0.36), seg=8)
    with k.at(-7.1, -19.1, 6.4):  # a cog wheel
        lathe(k.Iron, [(1.25, -0.2), (1.25, 0.2)], rot=(90, 0, 0), seg=12)
        for i in range(8):
            a = i / 8 * TAU
            with k.at(math.cos(a) * 1.35, 0, math.sin(a) * 1.35, rot=(0, -math.degrees(a), 0)):
                k.Iron.box((0.4, 0.36, 0.4))
        lathe(k.Steel, [(0.45, -0.32), (0.45, 0.32)], rot=(90, 0, 0), seg=8)
        chain(k.Iron, (0, 0, 1.2), (0, 0, 1.75), 0.24, 0.07)
    # ---- the hearth
    with k.at(-4.0, -33.0, 0):
        band(k.DarkStone, -5.6, 5.6, 0.0, 6.2, [(0.3, 0.2), (0.3, 1.1), (0.0, 1.4)])
        band(k.Brick, -5.5, 5.5, 0.0, 6.1, [(0.0, 1.0), (0.0, 3.3)])
        # the coping round the bed
        for a, b, c, d in ((-5.9, 5.9, 5.2, 6.5), (-5.9, -4.4, 0.2, 5.1), (4.4, 5.9, 0.2, 5.1)):
            tbox(k.Limestone, a, b, c, d, 3.1, 3.95, 0.12)
        bx(k.Dark, -4.6, 4.6, 0.1, 5.4, 2.6, 3.45)
        for i in range(22):  # coal and embers
            x, y = rng.uniform(-4.0, 4.0), rng.uniform(0.8, 4.8)
            r = rng.uniform(0.45, 0.75)
            hot = (x / 3.6) ** 2 + ((y - 2.8) / 2.0) ** 2 < 0.8
            (ember if hot and i % 2 else k.Dark).ball(r, at=(x, y, 3.5), squash=(1, 1, 0.7), rot=(rng.uniform(0, 90), 0, rng.uniform(0, 90)))
        for x, y, h in ((-1.2, 2.6, 2.4), (0.6, 2.2, 3.0), (1.7, 3.2, 1.9), (-2.2, 3.2, 1.6)):  # flames
            lathe(ember, [(0.2, 0), (0.55, h * 0.25), (0.34, h * 0.6)], at=(x, y, 3.6), seg=5, tip=h, spin=x)
        # brick piers, an arch and the hood
        for s in (-1, 1):
            bx(k.Brick, s * 5.0 - 0.75, s * 5.0 + 0.75, -0.2, 5.2, 3.6, 9.2)
            bx(k.BrickDark, s * 5.0 - 0.85, s * 5.0 + 0.85, -0.2, 5.3, 5.8, 6.2)
            tbox(k.Limestone, s * 5.0 - 1.0, s * 5.0 + 1.0, -0.15, 5.45, 8.9, 9.6, 0.12)
        for i in range(9):  # the arch's bricks
            a0, a1 = 180 - 20 * i, 180 - 20 * (i + 1)
            pts = [(math.cos(math.radians(a)) * r * 1.12, 8.0 + math.sin(math.radians(a)) * r * 0.5) for a, r in ((a0 - 1, 4.2), (a1 + 1, 4.2), (a1 + 1, 5.3), (a0 - 1, 5.3))]
            slab(k.BrickDark if i % 2 else k.Brick, pts, 4.0, 5.36)
        k.Brick.loft([[(-x, -0.1, z), (x, -0.1, z), (x, y, z), (-x, y, z)] for x, y, z in ((5.9, 5.0, 9.4), (5.9, 5.0, 11.0), (3.0, 3.2, 16.5), (2.4, 2.6, 26.0))])
        k.Iron.loft([[(-x, -0.1, z), (x, -0.1, z), (x, y, z), (-x, y, z)] for x, y, z in ((6.0, 5.15, 10.9), (6.05, 5.2, 11.0), (6.05, 5.2, 11.5), (5.8, 5.0, 11.6))])
        for x in (-4, -2, 0, 2, 4):
            k.Brass.ball(0.22, at=(x, 5.2, 11.25))
        bx(k.Char, -5.8, 5.8, 4.6, 5.9, 9.5, 10.3)  # the mantel, with horseshoes on it
        for i, x in enumerate((-3.4, 0.0, 3.4)):
            torus(k.Steel, 0.55, 0.13, at=(x, 6.0, 9.75), rot=(90, 0, 0), seg=8, part=(-60, 240))
        _tongs(k, T(4.9, 5.55, 5.0, rot=(0, 8, 0)), 3.2)
        _tongs(k, T(-5.1, 5.55, 5.2, rot=(0, -6, 0)), 3.0)
        # blades heating in the fire
        for x, r in ((-2.6, 10), (2.4, -8)):
            with k.at(x, 5.4, 4.15, rot=(-78, 0, r)):
                bx(k.Steel, -0.16, 0.16, -0.07, 0.07, -2.4, 0.8)
                bx(ember, -0.2, 0.2, -0.09, 0.09, 0.78, 2.4)
    # ---- the bellows
    with k.at(5.0, -29.2, F):
        for s in (-1, 1):
            for y in (-1.7, 1.7):
                beam(k.Oak, (s * 1.7, y, 0), (s * 1.4, y, 3.4), 0.42)
            bx(k.Oak, s * 1.5 - 0.2, s * 1.5 + 0.2, -2.0, 2.0, 2.4, 2.8)
        pear = lambda w, y0, y1: [(-w * 0.2, y1), (-w * 0.62, y1 - 1.0), (-w, y0 + 1.9), (-w * 0.92, y0 + 0.7), (-w * 0.4, y0), (w * 0.4, y0), (w * 0.92, y0 + 0.7), (w, y0 + 1.9), (w * 0.62, y1 - 1.0), (w * 0.2, y1)]
        with k.at(0, 0, 2.7, rot=(0, 0, 90)):  # its nose points along +X of the hearth
            out = pear(1.9, -2.6, 2.4)
            plate(k.Oak, out, 0.0, 0.28, 0.05)
            k.Leather.loft([[(x * g, y * g - 0.05, z) for x, y in out] for g, z in ((0.9, 0.2), (0.96, 0.5), (0.78, 0.75), (0.96, 1.0), (0.78, 1.3), (0.95, 1.6), (0.9, 1.8))])
            with k.at(0, 2.4, 1.75, rot=(9, 0, 0)):
                plate(k.Oak, [(x, y - 2.4) for x, y in out], 0.0, 0.28, 0.05)
                bx(k.Iron, -0.3, 0.3, -5.6, 0.1, 0.24, 0.42)
                bx(k.Oak, -0.22, 0.22, -6.4, -4.6, 0.2, 0.56)
            lathe(k.Iron, [(0.62, -0.2), (0.34, 1.0), (0.26, 2.2)], at=(0, 2.2, 0.95), rot=(-90, 0, 0), seg=8)
        chain(k.Iron, (2.6, 0.0, 5.8), (2.4, 0.0, 12.8), 0.3, 0.07)
    # ---- the furnace
    with k.at(-14.6, -17.0, F):
        lathe(k.DarkStone, [(3.1, -0.2), (3.1, 0.8), (2.9, 1.1)], seg=12)
        lathe(k.Brick, [(2.85, 0.8), (2.7, 5.0), (2.3, 7.6), (1.6, 10.4)], seg=12)
        for z, r in ((2.9, 2.83), (6.0, 2.62)):
            lathe(k.Iron, [(r, z), (r - 0.02, z + 0.4)], seg=12)
        with k.at(0, 0, 0, rot=(0, 0, -90)):  # the mouth looks along +X
            slab(k.BrickDark, [(-1.5, 0.9)] + arc(0, 2.9, 1.5, 180, 0, 6) + [(1.5, 0.9)], 1.6, 3.05, 0.1)
            slab(ember, [(-0.95, 1.2)] + arc(0, 2.8, 0.95, 180, 0, 6) + [(0.95, 1.2)], 2.0, 3.14)
            tbox(k.Limestone, -1.8, 1.8, 2.2, 3.9, 0.2, 1.05, 0.12)
            bx(k.Iron, -0.4, 0.4, 2.8, 5.4, 0.75, 1.1)  # the tapping channel
            bx(ember, -0.2, 0.2, 2.9, 5.2, 0.95, 1.17)
            with k.at(0, 5.9, 0):
                cbox(k.Iron, (1.9, 1.5, 0.75), at=(0, 0, 0.37), c=0.1)
                bx(ember, -0.6, 0.6, -0.4, 0.4, 0.6, 0.82)
    # ---- anvils
    _anvil(k, (-3.2, -19.5, F), 12, 1.08, hot=ember)
    _anvil(k, (3.6, -22.4, F), 200, 0.9)
    # ---- quench trough
    with k.at(-13.7, -9.6, F):
        for s in (-1, 1):
            k.Oak.loft([[(-2.9, s * (0.7 + 0.5 * t) - 0.14, z), (2.9, s * (0.7 + 0.5 * t) - 0.14, z), (2.9, s * (0.7 + 0.5 * t) + 0.14, z), (-2.9, s * (0.7 + 0.5 * t) + 0.14, z)] for t, z in ((0, 0.5), (1, 2.6))])
            bx(k.Oak, s * 2.75 - 0.15, s * 2.75 + 0.15, -1.1, 1.1, 0.1, 2.5)
            bx(k.Iron, s * 1.5 - 0.16, s * 1.5 + 0.16, -1.36, 1.36, 0.4, 0.7)
            for y in (-1, 1):
                beam(k.Iron, (s * 1.5, y * 0.92, 0.5), (s * 1.5, y * 1.4, 2.66), 0.3, 0.1, up=(0, y, 0))
        bx(k.Oak, -2.8, 2.8, -0.75, 0.75, 0.3, 0.6)
        bx(k.Glass, -2.7, 2.7, -1.0, 1.0, 1.8, 2.1)
        with k.at(0.6, 0.2, 1.4, rot=(0, 24, 0)):
            bx(k.Steel, -0.18, 0.18, -0.06, 0.06, 0, 2.8)
    # ---- the grinding wheel
    with k.at(-13.4, -4.6, F):
        for s in (-1, 1):
            for y in (-1.5, 1.5):
                beam(k.Oak, (s * 0.8, y, 0), (s * 0.8, y * 0.45, 3.1), 0.4)
            bx(k.Oak, s * 0.8 - 0.2, s * 0.8 + 0.2, -1.1, 1.1, 2.8, 3.2)
        lathe(k.Flags, [(1.75, -0.4), (1.85, 0.0), (1.75, 0.4)], at=(0, 0, 3.3), rot=(0, 90, 0), seg=14)
        lathe(k.Iron, [(0.16, -1.2), (0.16, 1.4)], at=(0, 0, 3.3), rot=(0, 90, 0), seg=6)
        beam(k.Iron, (1.35, 0, 3.3), (1.35, 0.8, 3.8), 0.16)
        beam(k.Oak, (1.3, 0.8, 3.8), (2.0, 0.8, 3.8), 0.24)
        bx(k.Oak, -0.5, 0.5, 1.3, 3.0, 1.2, 1.5)
        beam(k.Oak, (0, 2.6, 0), (0, 2.6, 1.3), 0.4)
    # ---- the counter, on the right
    with k.at(11.2, -14.6, F):
        bx(k.Oak, -5.6, 5.9, -1.1, 1.1, 0.0, 3.0)
        for i in range(4):
            x = -4.1 + 2.85 * i
            chip(k.Char, rect(x - 1.15, x + 1.15, 0.5, 2.6), 1.0, 1.26, 0.2)
        for x in (-5.5, -2.7, 0.15, 3.0, 5.8):
            bx(k.Iron, x - 0.18, x + 0.18, -1.18, 1.2, 0.1, 3.05)
        k.Honey.loft([[(-5.9 - o, -1.35 - o, z), (6.1 + o, -1.35 - o, z), (6.1 + o, 1.4 + o, z), (-5.9 - o, 1.4 + o, z)] for o, z in ((-0.1, 2.85), (0.05, 3.0), (0.05, 3.35), (-0.03, 3.42))])
        z = 3.42
        with k.at(-4.4, 0.1, z, rot=(0, 0, 14)):  # a helmet
            lathe(k.Steel, [(0.6, 0), (0.66, 0.5), (0.5, 0.95)], seg=8, tip=1.2)
            bx(k.Dark, -0.4, 0.4, 0.42, 0.68, 0.34, 0.5)
        bx(k.Red, -2.9, 0.9, -0.7, 0.8, z - 0.02, z + 0.05)
        sword(k, T(-2.7, 0.05, z + 0.17, rot=(0, 90, 0)) @ T(rot=(0, 0, 90)), 3.4)
        with k.at(2.4, 0.2, z, rot=(0, 0, -8)):  # the order book
            bx(k.Oak, -0.8, 0.8, -0.6, 0.6, 0, 0.1)
            bx(k.Cream, -0.74, 0.74, -0.54, 0.54, 0.06, 0.2)
        for i, (x, y) in enumerate(((4.2, 0.3), (4.2, -0.4), (4.25, -0.05))):  # ingots
            k.Brass.loft([[(x - 0.55 + o, y - 0.26 + o, zz), (x + 0.55 - o, y - 0.26 + o, zz), (x + 0.55 - o, y + 0.26 - o, zz), (x - 0.55 + o, y + 0.26 - o, zz)] for o, zz in ((0, z + (0.36 if i == 2 else 0)), (0.12, z + 0.36 + (0.36 if i == 2 else 0)))])
        _hammer(k, T(5.4, -0.5, z + 0.22, rot=(-90, 0, 20)), 0.5)
    # ---- the tool wall, the bench and the ingots behind the counter
    with k.at(12.4, -32.6, 0):
        bx(k.Oak, -4.6, 4.6, -0.2, 0.14, 4.6, 10.8)
        for z in (4.7, 7.7, 10.7):
            board(k.Char, (-4.8, z), (4.8, z), 0.4, 0.0, 0.34)
        for x, q in ((-3.8, 0.55), (-2.3, 0.65), (-0.8, 0.5)):
            _hammer(k, T(x, 0.42, 7.9), q)
        for x in (0.9, 2.3, 3.7):
            _tongs(k, T(x, 0.36, 7.9), 2.5)
        for x, h in ((-3.9, 2.2), (-3.0, 1.9), (-2.1, 2.4), (-1.2, 2.0)):  # files and chisels
            bx(k.Steel, x - 0.12, x + 0.12, 0.2, 0.4, 5.1, 5.1 + h * 0.6)
            bx(k.Honey, x - 0.17, x + 0.17, 0.15, 0.45, 5.0 + h * 0.6, 5.0 + h)
        for x in (0.4, 1.9, 3.4):
            torus(k.Steel, 0.62, 0.15, at=(x, 0.3, 6.2), rot=(90, 0, 0), seg=8, part=(-60, 240))
        for sx in (-2.6, 4.2):
            for y in (0.5, 2.4):
                bx(k.Oak, sx - 0.2, sx + 0.2, y - 0.2, y + 0.2, F, 3.2)
        cbox(k.Honey, (7.6, 2.6, 0.4), at=(0.8, 1.45, 3.4), c=0.08)
        with k.at(3.2, 1.6, 3.6):  # a vice
            cbox(k.Iron, (0.8, 1.0, 0.6), at=(0, 0, 0.3), c=0.08)
            bx(k.Iron, -0.5, 0.5, 0.2, 0.42, 0.5, 1.1)
            bx(k.Iron, -0.5, 0.5, -0.5, -0.28, 0.5, 1.1)
        shield(k, T(0.4, 0.9, 4.75, rot=(20, 0, 0)), color="Red", emblem="Brass", s=0.95)
        for r, n in enumerate((3, 2)):
            for i in range(n):
                x = -1.6 + 0.9 * i + 0.45 * r
                k.Steel.loft([[(x - 0.4 + o, 1.0 + o, zz), (x + 0.4 - o, 1.0 + o, zz), (x + 0.4 - o, 2.4 - o, zz), (x - 0.4 + o, 2.4 - o, zz)] for o, zz in ((0, 3.6 + 0.4 * r), (0.1, 4.0 + 0.4 * r))])
    # ---- the rack on the right wall: shields above, swords below
    with k.at(17.35, -22.8, F, rot=(0, 0, 90)):
        for x in (-5.2, 0, 5.2):
            bx(k.Oak, x - 0.22, x + 0.22, 0.0, 0.5, 0, 8.6)
        for z in (1.2, 3.6):
            bx(k.Oak, -5.4, 5.4, 0.3, 1.0, z - 0.16, z + 0.16)
        bx(k.Oak, -5.4, 5.4, 0.2, 1.3, 0.1, 0.4)
        for i in range(6):
            x = -4.4 + 1.75 * i
            if i % 3 == 2:
                axe(k, T(x, 0.75, 0.4), 4.2)
            else:
                sword(k, T(x, 0.75, 5.0, rot=(0, 180, 0)), 4.4)
        for i, (x, c, e) in enumerate(((-3.6, "Red", "Brass"), (0, "Honey", "cross"), (3.6, "Red", "cross"))):
            shield(k, T(x, 0.5, 7.0, rot=(0, 0, 0)), color=c, emblem=e, s=1.2)
    # ---- left: the coal bin and the rack of half-made blades
    with k.at(-14.4, -30.0, F):
        for a, b, c, d in ((-2.8, 2.8, 2.4, 2.8), (2.4, 2.8, -2.7, 2.3)):
            bx(k.Oak, a, b, c, d, 0, 2.4)
            bx(k.Oak, a - 0.04, b + 0.04, c - 0.04, d + 0.04, 0.9, 1.1)
        for i in range(16):
            k.Dark.ball(rng.uniform(0.6, 1.0), at=(rng.uniform(-2.2, 2.0), rng.uniform(-2.2, 2.0), rng.uniform(0.4, 1.7)), squash=(1, 1, 0.8), rot=(rng.uniform(0, 90), 20, rng.uniform(0, 90)))
        beam(k.Honey, (2.0, 1.6, 1.4), (3.4, 2.6, 4.6), 0.2)
    with k.at(-17.3, -24.6, F, rot=(0, 0, -90)):
        for x in (-2.2, 2.2):
            bx(k.Oak, x - 0.2, x + 0.2, 0.0, 1.8, 0, 0.4)
            beam(k.Oak, (x, 1.5, 0.2), (x, 0.3, 4.6), 0.36)
        for y, z in ((1.25, 1.0), (0.5, 3.9)):
            bx(k.Oak, -2.5, 2.5, y - 0.2, y + 0.2, z - 0.18, z + 0.18)
        for i in range(5):
            x = -1.7 + 0.85 * i
            with k.at(x, 1.55, 0.5, rot=(15, 0, 0)):
                k.Steel.loft([[(-0.24, -0.06, 0), (0.24, -0.06, 0), (0.24, 0.06, 0), (-0.24, 0.06, 0)], [(-0.2, -0.06, 3.2 + 0.2 * (i % 2)), (0.2, -0.06, 3.2 + 0.2 * (i % 2)), (0.2, 0.06, 3.2 + 0.2 * (i % 2)), (-0.2, 0.06, 3.2 + 0.2 * (i % 2))]], tip=(0, 0, 4.1))
    # ---- by the door
    armour_stand(k, 15.7, -8.6, F, 100, "Steel", "Red")
    barrel(k, (15.8, -4.6, F), 1.15, 2.8, lid=False)
    for i, (dx, dy) in enumerate(((0.3, 0.2), (-0.4, 0.0), (0.0, -0.4))):
        sword(k, T(15.8 + dx, -4.6 + dy, F + 5.0, rot=(8 * (i - 1), 180 + 8 * (i - 1), 0)), 4.0)
    crate(k, (15.9, -2.4, F), 1.8, 8)


# =============================================================================== the appraiser

A_W, A_D, A_F = 13.2, 25.0, 0.6

APPRAISER_POINTS = {"Counter": (0, -12.0, 0.6), "Keeper": (0, -18.6, 0.6), "Door": (0, -0.5, 0.6)}
APPRAISER_COLLIDERS = [
    solid_box(-12.4, 12.4, -24.2, -0.6, 0.2, 0.6),  # floor
    solid_box(-6.4, 6.4, -0.8, 3.6, 0.0, 0.58),  # portico floor and step
    solid_box(-7.2, 7.2, 3.6, 4.8, 0.0, 0.3),
    solid_box(-13.2, -3.1, -1.4, 0.3, 0, 14),
    solid_box(3.1, 13.2, -1.4, 0.3, 0, 14),
    solid_box(-3.1, 3.1, -1.4, 0.3, 9.8, 14),
    solid_box(-13.3, -11.8, -25, 0, 0, 14),
    solid_box(11.8, 13.3, -25, 0, 0, 14),
    solid_box(-13.2, 13.2, -25.1, -23.6, 0, 14),
    solid_box(-6.6, -3.5, 0.3, 1.0, 0, 9.6),  # the door's two leaves, folded back
    solid_box(3.5, 6.6, 0.3, 1.0, 0, 9.6),
    solid_box(-5.9, -4.3, 1.6, 3.2, 0.5, 11),  # columns
    solid_box(4.3, 5.9, 1.6, 3.2, 0.5, 11),
    solid_box(-12.2, -6.9, 0.2, 2.4, 0, 11),  # bay windows
    solid_box(6.9, 12.2, 0.2, 2.4, 0, 11),
    solid_box(-12.4, -6.6, -2.0, -1.0, 0.6, 2.9),
    solid_box(6.6, 12.4, -2.0, -1.0, 0.6, 2.9),
    solid_box(-6.2, 6.2, -16.6, -14.2, 0.6, 4.0),  # counter
    solid_box(-12.0, 12.0, -23.8, -21.8, 0.6, 10.0),  # bookcases
    solid_box(-12.0, -9.6, -21.0, -14.6, 0.6, 8.4),  # potion cabinet
    solid_box(9.6, 12.0, -21.0, -14.6, 0.6, 8.4),
    solid_box(-10.7, -8.1, -7.4, -4.8, 0.6, 6.4),  # display cases
    solid_box(8.1, 10.7, -7.4, -4.8, 0.6, 6.4),
    solid_box(-10.7, -8.1, -12.2, -9.6, 0.6, 6.4),
    solid_box(8.1, 10.7, -12.2, -9.6, 0.6, 6.4),
]


def gem(piece, at, r=0.4, seg=8, rot=(0, 0, 0)):
    """A cut gem sitting on its point."""
    m = Matrix.Translation(at) @ euler(rot)
    ring = lambda q, z, spin=0.0: [tuple(m @ Vector((math.cos(i / seg * TAU + spin) * r * q, math.sin(i / seg * TAU + spin) * r * q, r * z))) for i in range(seg)]
    vs = piece.loft([ring(0.1, 0.0), ring(1.0, 0.95), ring(0.6, 1.4)])
    return vs


def crown(k, at, r=0.55, rot=0.0):
    with k.at(*at, rot=(0, 0, rot)):
        n = 8
        base = [(math.cos(i / n * TAU) * r, math.sin(i / n * TAU) * r) for i in range(n)]
        k.Brass.loft([[(x, y, 0) for x, y in base], [(x * 1.05, y * 1.05, r * 0.5) for x, y in base]])
        for i in range(n // 2):
            a = i / (n // 2) * TAU + TAU / 16
            x, y = math.cos(a) * r, math.sin(a) * r
            k.Brass.loft([[(x * 1.04 - y * 0.35, y * 1.04 + x * 0.35, r * 0.45), (x * 1.04 + y * 0.35, y * 1.04 - x * 0.35, r * 0.45), (x * 0.8 + y * 0.35, y * 0.8 - x * 0.35, r * 0.45), (x * 0.8 - y * 0.35, y * 0.8 + x * 0.35, r * 0.45)]], tip=(x * 1.15, y * 1.15, r * 1.35))
            (k.Crimson if i % 2 else k.Violet).ball(r * 0.17, at=(x * 1.16, y * 1.16, r * 1.4))
        k.Crimson.ball(r * 0.72, at=(0, 0, r * 0.5), squash=(1, 1, 0.8))


def _plinth_case(k, x, y, what):
    """A display case: navy pedestal, gold trim, a velvet cushion and a glass box."""
    with k.at(x, y, A_F):
        band(k.Navy, -1.1, 1.1, -1.1, 1.1, [(0.2, -0.1), (0.2, 0.4), (0.0, 0.6), (0.0, 2.7), (0.18, 2.95), (0.18, 3.15)])
        band(k.Brass, -1.1, 1.1, -1.1, 1.1, [(0.08, 0.62), (0.08, 0.8)])
        for rot in (0, 90, 180, 270):
            with k.at(rot=(0, 0, rot)):
                chip(k.Navy, rect(-0.75, 0.75, 1.05, 2.45), 1.05, 1.22, 0.14)
        band(k.Brass, -1.1, 1.1, -1.1, 1.1, [(0.12, 3.05), (0.12, 3.26)])
        bx(k.Clear, -1.12, 1.12, -1.12, 1.12, 3.2, 5.6)
        for a in (-1, 1):
            for b in (-1, 1):
                bx(k.Brass, a * 1.12 - 0.08, a * 1.12 + 0.08, b * 1.12 - 0.08, b * 1.12 + 0.08, 3.2, 5.7)
        band(k.Brass, -1.1, 1.1, -1.1, 1.1, [(0.12, 5.55), (0.12, 5.75)])
        cbox(k.Velvet, (1.5, 1.5, 0.5), at=(0, 0, 3.5), c=0.2)
        what(k)


def _column(k, x, y, z0, z1, r=0.72, seg=10):
    lathe(k.Limestone, [(r * 1.4, z0 + 0.5), (r * 1.4, z0 + 0.75), (r * 1.1, z0 + 1.0), (r * 1.02, z0 + 1.15), (r, z0 + 3.5), (r * 0.84, z1 - 1.3), (r * 0.9, z1 - 1.1)], at=(x, y, 0), seg=seg)
    tbox(k.Limestone, x - r * 1.5, x + r * 1.5, y - r * 1.5, y + r * 1.5, z0 - 0.1, z0 + 0.52, 0.08)
    lathe(k.Brass, [(r * 0.9, z1 - 1.22), (r * 1.0, z1 - 1.05), (r * 1.3, z1 - 0.45)], at=(x, y, 0), seg=8, spin=TAU / 16)
    for i in range(4):
        a = i / 4 * TAU + TAU / 8
        k.Brass.ball(0.26, at=(x + math.cos(a) * r * 1.5, y + math.sin(a) * r * 1.5, z1 - 0.62))
    bx(k.Limestone, x - r * 1.5, x + r * 1.5, y - r * 1.5, y + r * 1.5, z1 - 0.5, z1 + 0.1)


def _bay(k, rng, x, goods):
    """A three-sided bay window with a bell roof, full of treasures."""
    oct_ = [(-2.9, -0.4), (-2.9, 0.0), (-1.75, 2.1), (1.75, 2.1), (2.9, 0.0), (2.9, -0.4)]
    grow = lambda o: [(px * (1 + o / 2.9), py + (o if py > 1 else 0.0 if py >= 0 else -o * 0.5)) for px, py in oct_]
    with k.at(x, 0, 0):
        plate(k.Shade, grow(0.35), -0.25, 0.9, 0.1)
        plate(k.Navy, oct_, 0.6, 2.7)
        plate(k.Brass, grow(0.1), 0.95, 1.12)
        plate(k.Limestone, grow(0.3), 2.5, 2.9, 0.08)
        plate(k.Velvet, [(px * 0.86, py * 0.86 - (0.9 if py < 0 else 0)) for px, py in oct_], 2.6, 3.04)
        sides = []
        for (xa, ya), (xb, yb) in ((oct_[1], oct_[2]), (oct_[2], oct_[3]), (oct_[3], oct_[4])):
            ang = math.degrees(math.atan2(ya - yb, xb - xa))
            sides.append(((xa + xb) / 2, (ya + yb) / 2, math.hypot(xb - xa, yb - ya), -ang))
        for cx, cy, ln, rot in sides:
            with k.at(cx, cy, 0, rot=(0, 0, rot)):
                h = ln / 2
                chip(k.Navy, rect(-h + 0.45, h - 0.45, 1.3, 2.35), -0.1, 0.16, 0.12)
                casing(k.Brass, 0, 1.35, ln - 0.8, 0.95, -0.1, 0.1, 0.0, 0.12)
                bx(k.Clear, -h + 0.1, h - 0.1, -0.12, -0.04, 2.8, 10.0)
                bx(k.Navy, -h + 0.1, h - 0.1, -0.18, 0.1, 7.7, 7.95)
                if ln > 3:
                    for mx in (-0.6, 0.6):
                        bx(k.Navy, mx - 0.1, mx + 0.1, -0.2, 0.08, 2.8, 10.0)
                else:
                    bx(k.Navy, -0.09, 0.09, -0.2, 0.08, 7.8, 10.0)
                # a little pelmet of scallops
                n = 3 if ln > 3 else 2
                for i in range(n):
                    c = -h + ln * (i + 0.5) / n
                    slab(k.Velvet, [(c - ln / n / 2 + 0.02, 9.95)] + [(c + math.cos(math.radians(a)) * (ln / n / 2 - 0.02), 9.35 - math.sin(math.radians(a)) * 0.5) for a in (180, 135, 90, 45, 0)] + [(c + ln / n / 2 - 0.02, 9.95)], -0.42, -0.26)
        for px, py in oct_[1:5]:
            k.Navy.cyl(0.26, 0.26, 7.4, at=(px, py, 2.7), segments=6)
            lathe(k.Brass, [(0.36, 9.5), (0.42, 9.9)], at=(px, py, 0), seg=6)
        plate(k.Navy, grow(0.22), 9.8, 10.5)
        plate(k.Brass, grow(0.34), 10.4, 10.62)
        roof = [(0.5, 10.56), (0.42, 10.85), (-0.55, 11.5), (-1.5, 12.5)]
        k.Slate.loft([[(px * (1 + o / 2.9), (py + o * 0.9 if py > 1 else (0.0 if py >= 0 else -0.66)) * (1 if o > -1 else 0.75), z) for px, py in oct_] for o, z in roof], tip=(0, 0.1, 13.9))
        finial(k.Brass, (0, 0.28, 13.2), 0.6, 0.9)
        goods(k)


def _round_dormer(k, y, z, r=1.35, back=2.5):
    """A gold-rimmed round window standing out of the mansard (on an elevation)."""
    with k.at(0, y, z):
        q = r + 0.37
        pts = [(-q, -r - 0.5)] + [(math.cos(math.radians(a)) * q, math.sin(math.radians(a)) * q) for a in (180, 150, 120, 90, 60, 30, 0)] + [(q, -r - 0.5)]
        slab(k.Navy, pts, -back, 0.0)
        sweep(k.Slate, pts[1:-1], [(-0.42, 0.3 - back), (0.12, 0.3 - back), (0.12, 0.32), (-0.42, 0.32)])
        ring = [(math.cos(i / 12 * TAU), math.sin(i / 12 * TAU)) for i in range(12)]
        k.Brass.hoop([[(px * q, yy, pz * q) for px, pz in ring] for q, yy in ((r + 0.12, -0.1), (r + 0.12, 0.2), (r - 0.18, 0.28), (r - 0.18, -0.1))])
        lathe(k.Lit, [(r - 0.1, -0.1), (r - 0.1, 0.08)], rot=(-90, 0, 0), seg=12)
        bx(k.Navy, -0.08, 0.08, 0.0, 0.18, -r + 0.1, r - 0.1)
        bx(k.Navy, -r + 0.1, r - 0.1, 0.0, 0.15, -0.08, 0.08)
        bx(k.Limestone, -r - 0.6, r + 0.6, 0.6 - back, 0.5, -r - 0.75, -r - 0.35)
        k.Brass.ball(0.24, at=(0, 0.2, r + 0.5))


def hub_appraiser():
    """The appraiser: cream walls, a columned porch between two bay windows, and a navy fish-scale
    mansard with gold ribs, round windows and a little observatory dome."""
    rng = rng_for("HubAppraiser")
    k = Kit()
    W, D, F = A_W, A_D, A_F
    k.add("Velvet", "Fabric", (126, 84, 176), "RoyalVelvet")
    k.add("Marble", "Marble", (240, 234, 222))
    k.add("MarbleNavy", "Marble", (62, 86, 128))
    out_glow = k.glow("GlowOut", 20, 0.9)
    in_glow = k.glow("GlowIn", 32, 1.2, (255, 222, 168))
    tones = (("Slate", 0.68), ("SlateDark", 0.32))
    H = 14.2
    # ---- walls
    holes = {"front": [(-3.1, 3.1, -1, 9.8), (-12.1, -7.1, 2.9, 10.0), (7.1, 12.1, 2.9, 10.0)], "left": [(1.0, 4.0, 4.2, 10.0)], "right": [(-4.0, -1.0, 4.2, 10.0)], "back": [(-8.6, -5.6, 4.6, 10.0), (5.6, 8.6, 4.6, 10.0)]}
    for side in ("front", "back", "left", "right"):
        half = W if side in ("front", "back") else D / 2
        with face(k, side, W, -D, 0):
            hs = holes[side]
            wall(k.Plaster, -half, half, -0.3, H, -1.0, 0.0, hs)
            lined = [(a - 0.05, b + 0.05, c - 0.05, d + 0.05) for a, b, c, d in hs if side != "back"]
            wall(k.Cream, -half + 0.92, half - 0.92, 0.2, H, -1.3, -0.94, lined)
            for a, b in ((-half + 1.2, half - 1.2),) if side != "front" else ((-7.0, -3.6), (3.6, 7.0)):
                wall(k.Navy, a, b, 0.3, 3.6, -1.46, -1.2)
                wall(k.Brass, a - 0.02, b + 0.02, 3.55, 3.8, -1.54, -1.2)
                wall(k.NavyDark, a - 0.04, b + 0.04, 0.3, 1.0, -1.56, -1.2)
            # plinth, string course and panels
            if side != "front":
                ashlar(k, -half + 1.6, half - 1.6, -0.2, 1.7, rng, [(-2.4, 2.4, -1, 9)] if side == "back" else (), row=2.0, long=(4.0, 5.4), d=0.52, tones=(("Shade", 0.75), ("Limestone", 0.25)))
                for a, b, c, d in hs:
                    window(k, (a + b) / 2, c, b - a, d - c, frame="Navy", nx=2, nz=4, through=side != "back", lit=side == "back", sill="Limestone", hood="Limestone")
                    star(k.Brass, (a + b) / 2, d + 1.55, 0.5, -0.1, 0.22)
                    if side != "back":
                        casing(k.Navy, (a + b) / 2, c, b - a, d - c, -1.5, -1.1, 0.1, 0.3)
                        for s in (-1, 1):  # velvet curtains inside
                            e = (a + b) / 2 + s * 1.9
                            k.Velvet.loft([[(e - 0.75, y, 2.9), (e + 0.75, y, 2.9), (e + 0.35 - s * 0.3, y, 5.4), (e + 0.8, y, 10.7), (e - 0.8, y, 10.7), (e - 0.35 - s * 0.3, y, 5.4)] for y in (-1.96, -1.6)])
                        lathe(k.Brass, [(0.13, -2.9), (0.13, 2.9)], at=((a + b) / 2, -1.8, 10.8), rot=(0, 90, 0), seg=6)
    quoins(k, W, -D, 0, 0.0, 12.6, step=2.1, d=0.36, long=2.2, short=1.4, front_max=0.9)
    # pilasters on the sides
    for side in ("left", "right"):
        with face(k, side, W, -D, 0):
            for x in (-6.0, 9.0) if side == "left" else (-9.0, 6.0):
                slab(k.Limestone, rect(x - 0.7, x + 0.7, 1.6, 12.4), -0.2, 0.26, 0.08)
                bx(k.Limestone, x - 0.95, x + 0.95, -0.2, 0.7, -0.26, 1.85)
                bx(k.Brass, x - 0.9, x + 0.9, -0.2, 0.46, 11.6, 12.1)
            for x, w in (((-9.0, 3.2), (-2.6, 4.0), (6.2, 2.6)) if side == "left" else ((9.0, 3.2), (2.6, 4.0), (-6.2, 2.6))):  # raised panels
                casing(k.Limestone, x, 2.9, w, 7.6, -0.1, 0.14, 0.0, 0.3)
    # ---- the entablature and cornice
    ringband(k.Limestone, -W, W, -D, 0, [(0.1, 12.4), (0.4, 12.55), (0.4, 12.9), (0.16, 13.0)], 0.6)
    ringband(k.Plaster, -W, W, -D, 0, [(0.12, 12.85), (0.12, 14.2)], 0.6)
    ringband(k.Limestone, -W, W, -D, 0, [(0.2, 14.1), (0.9, 14.7), (1.15, 14.8), (1.15, 15.2), (0.8, 15.4)], 0.6)
    for side in ("front", "left", "right"):
        half = W if side == "front" else D / 2
        with face(k, side, W, -D, 0):
            n = round(half * 2 / 2.2)
            for i in range(n):
                x = -half + 2 * half * (i + 0.5) / n
                if side != "front" or abs(x) > 5.5:
                    bx(k.Brass, x - 0.34, x + 0.34, 0.0, 0.46, 13.5, 14.2)
    # ---- the mansard
    yc = -D / 2
    ex = W - D / 2  # the sides stand this much further out than the front and back
    raw = curve([(13.6, 15.2), (12.5, 16.6), (11.3, 19.4), (10.7, 23.4)], 6)
    for rot in (0, 90, 180, 270):
        o = ex if rot % 180 else 0.0
        with k.at(0, yc, 0, rot=(0, 0, rot)):
            prof = [(p + o, z) for p, z in raw]
            tiles(k, 0, 0, prof, rng, tones, tile=1.75, t=0.3, lap=0.4, shape="point", under=k.SlateDark, under_t=0.6, span=lambda j, e=(0.0 if rot % 180 else ex): (-raw[j][0] - e, raw[j][0] + e), slip=0)
            # round windows
            spots = {0: (-7.2, 7.2), 90: (0,), 270: (0,), 180: (-5.5, 5.5)}[rot]
            for x in spots:
                with k.at(x, 0, 0):
                    _round_dormer(k, 12.7 + o, 18.7)
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.Brass.tube([(sx * (p + ex + 0.12), yc + sy * (p + 0.12), z + 0.1) for p, z in raw], [0.42, 0.32, 0.3, 0.28, 0.28, 0.26, 0.26], sides=6)
            k.Brass.ball(0.6, at=(sx * (raw[0][0] + ex), yc + sy * raw[0][0], 15.5))
    ringband(k.Limestone, -10.9 - ex, 10.9 + ex, yc - 10.9, yc + 10.9, [(0.0, 23.0), (0.3, 23.3), (0.3, 23.7), (0.0, 23.9)], 0.8)
    ringband(k.Brass, -10.9 - ex, 10.9 + ex, yc - 10.9, yc + 10.9, [(0.16, 22.75), (0.2, 23.05)], 0.6)
    k.Slate.loft([[(-x - ex, yc - x, z), (x + ex, yc - x, z), (x + ex, yc + x, z), (-x - ex, yc + x, z)] for x, z in ((10.8, 23.4), (6.2, 26.2), (6.2, 26.4))])
    for sx in (-1, 1):
        for sy in (-1, 1):
            beam(k.Brass, (sx * (10.7 + ex), yc + sy * 10.7, 23.75), (sx * (6.2 + ex), yc + sy * 6.2, 26.4), 0.36)
            finial(k.Brass, (sx * (10.9 + ex), yc + sy * 10.9, 23.8), 1.1, 1.8)
            finial(k.Brass, (sx * (6.1 + ex), yc + sy * 6.1, 26.2), 0.8, 1.2)
    ringband(k.Brass, -6.0 - ex, 6.0 + ex, yc - 6.0, yc + 6.0, [(0.06, 26.9), (0.06, 27.12)], 0.2)
    for rot in (0, 90, 180, 270):  # the cresting
        o = ex if rot % 180 else 0.0
        w = 6.0 + (0.0 if rot % 180 else ex)
        with k.at(0, yc, 0, rot=(0, 0, rot)):
            n = 8
            for i in range(1, n):
                x = -w + 2 * w * i / n
                k.Brass.loft([[(x - 0.1, 5.95 + o, 26.2), (x + 0.1, 5.95 + o, 26.2), (x + 0.1, 5.75 + o, 26.2), (x - 0.1, 5.75 + o, 26.2)], [(x - 0.28, 5.95 + o, 27.4), (x + 0.28, 5.95 + o, 27.4), (x + 0.28, 5.75 + o, 27.4), (x - 0.28, 5.75 + o, 27.4)]], tip=(x, 5.85 + o, 28.0))
    # ---- the observatory on top
    with k.at(0, yc, 0):
        lathe(k.Limestone, [(3.6, 26.1), (3.6, 26.7), (3.3, 26.9)], seg=8, spin=TAU / 16)
        lathe(k.Plaster, [(3.1, 26.6), (3.1, 30.2)], seg=8, spin=TAU / 16)
        for i in range(8):
            a = (i + 0.5) / 8 * TAU
            k.Limestone.cyl(0.36, 0.36, 3.6, at=(math.cos(a) * 3.1, math.sin(a) * 3.1, 26.7), segments=6)
            with k.at(0, 0, 0, rot=(0, 0, 45 * i)):
                if i % 2 == 0:
                    slab(k.Lit, [(-0.62, 27.3)] + arc(0, 28.7, 0.62, 180, 0, 4) + [(0.62, 27.3)], 2.6, 2.95)
                    sweep(k.Brass, [(0.62, 27.3)] + arc(0, 28.7, 0.62, 0, 180, 4) + [(-0.62, 27.3)], bar(-0.22, 0.0, 2.7, 3.06))
        lathe(k.Limestone, [(3.2, 30.0), (3.7, 30.3), (3.7, 30.7), (3.4, 30.85)], seg=8, spin=TAU / 16)
        dome = [(3.45, 30.8), (3.35, 31.6), (2.85, 32.8), (1.9, 33.8), (0.7, 34.4)]
        lathe(k.Slate, dome, seg=8, spin=TAU / 16)
        for i in range(8):
            a = (i + 0.5) / 8 * TAU
            k.Brass.tube([(math.cos(a) * r * 1.02, math.sin(a) * r * 1.02, z + 0.02) for r, z in dome], [0.17] * 5, sides=4)
        lathe(k.Brass, [(0.8, 34.2), (0.9, 34.5), (0.5, 34.8)], seg=8)
        gem(k.Violet, (0, 0, 34.7), 0.95)
        # the telescope, looking up over the plaza through its slot
        with k.at(0, 2.2, 32.2, rot=(-52, 0, 12)):
            lathe(k.Brass, [(0.62, -0.6), (0.62, 1.6)], seg=9)
            lathe(k.Navy, [(0.72, 1.4), (0.72, 3.2)], seg=9)
            lathe(k.Brass, [(0.8, 3.1), (0.9, 3.4), (0.9, 3.8)], seg=9)
            lathe(k.NavyDark, [(0.66, 3.6), (0.66, 3.84)], seg=9)
        slab(k.NavyDark, [(-0.9, 30.95), (0.9, 30.95), (0.8, 33.0), (-0.8, 33.0)], 1.2, 2.2)
    # ---- the porch
    bx(k.Marble, -W + 0.9, W - 0.9, -D + 0.9, -0.8, -0.2, F)
    tbox(k.Limestone, -6.4, 6.4, -0.95, 3.6, -0.25, 0.56, 0.1)
    tbox(k.Shade, -7.2, 7.2, 0.2, 4.8, -0.35, 0.3, 0.1)
    _stone_doorway(k, 3.1, 0.5, 9.8, d=0.36, n=4, wide=(1.1, 0.9))
    for s in (-1, 1):
        _column(k, s * 5.1, 2.4, 0.55, 11.2)
        bx(k.Limestone, s * 5.1 - 0.75, s * 5.1 + 0.75, -0.2, 0.3, 0.4, 11.2)
    bx(k.Limestone, -6.3, 6.3, -0.2, 3.5, 11.2, 12.0)
    bx(k.Navy, -6.1, 6.1, -0.2, 3.36, 11.9, 12.9)
    for i in range(5):
        star(k.Brass, -4.4 + 2.2 * i, 12.4, 0.36, 3.2, 3.5)
    bx(k.Limestone, -6.7, 6.7, -0.2, 3.9, 12.8, 13.3)
    slab(k.Plaster, [(-6.0, 13.2), (6.0, 13.2), (0, 16.0)], -0.75, 3.3)
    for s in (-1, 1):  # the pediment's raking cornice
        k.Limestone.loft([[(s * x, y, z) for x, z in ((6.95, 13.1), (6.95, 13.75), (0.0, 17.0), (0.0, 16.2))] for y in (-2.0, 3.95)])
    for s in (-1, 1):
        finial(k.Brass, (s * 6.6, 3.3, 13.7), 0.7, 1.0)
    finial(k.Brass, (0, 3.3, 16.8), 0.9, 1.4)
    with k.at(0, 3.3, 14.35):  # a gem in gold in the pediment
        lathe(k.Brass, [(0.95, -0.1), (0.95, 0.3), (0.75, 0.4)], rot=(-90, 0, 0), seg=10)
        slab(k.Violet, [(0, -0.62), (0.58, 0.1), (0.36, 0.48), (-0.36, 0.48), (-0.58, 0.1)], 0.2, 0.62, 0.2)
    _double_door(k, 3.7, 0.7, 9.5, 2.7, paint="Navy", y=0.5, tilt=1)
    # ---- the bays
    def left_goods(k):
        for i, (x, y, z, c) in enumerate(((-1.5, -0.4, 3.0, "Crimson"), (0, 1.0, 3.0, "Teal"), (1.5, -0.4, 3.0, "Violet"))):
            lathe(k.Brass, [(0.55, z), (0.2, z + 0.3), (0.2, z + 1.3 + 0.4 * (i == 1)), (0.5, z + 1.6 + 0.4 * (i == 1))], at=(x, y, 0), seg=8)
            gem(getattr(k, c), (x, y, z + 1.5 + 0.4 * (i == 1)), 0.72)
        for x, y, c in ((-0.8, 1.3, "Violet"), (0.9, 1.35, "Crimson"), (-0.2, -0.3, "Crimson")):
            gem(getattr(k, c), (x, y, 3.0), 0.34)

    def right_goods(k):
        cbox(k.Cream, (1.3, 1.3, 1.3), at=(0, 0.7, 3.6), c=0.1)
        crown(k, (0, 0.7, 4.3), 0.72, 10)
        for x, c in ((-1.6, "Violet"), (1.6, "Teal")):
            cbox(k.Cream, (0.9, 0.9, 0.7), at=(x, -0.2, 3.3), c=0.08)
            gem(getattr(k, c), (x, -0.2, 3.62), 0.5)
        for i in range(5):
            lathe(k.Brass, [(0.2, 0), (0.2, 0.1 + 0.1 * (i % 3))], at=(-0.9 + 0.45 * i, 1.55, 3.02), seg=7)

    _bay(k, rng, 9.6, right_goods)
    _bay(k, rng, -9.6, left_goods)
    # ---- lanterns, topiary, the gem sign
    for s in (-1, 1):
        lantern(k, out_glow, (s * 2.6, 2.2, 8.6), 0.62, hang=1.5, metal="Brass")
        pot_plant(k, (s * 7.6, 3.9, 0), rng, 0.95, pot="Limestone", kind="topiary")
        pot_plant(k, (s * 12.2, 3.6, 0), rng, 0.8, pot="Limestone", kind="topiary")
    py = sign_bracket(k, 12.95, 12.2, 4.6, 0.9, y=0.35)
    with k.at(12.95, (py[0] + py[1]) / 2, 9.9, rot=(0, 0, 90)):
        cut = [(0, -1.5), (1.45, 0.35), (0.9, 1.3), (-0.9, 1.3), (-1.45, 0.35)]
        slab(k.Brass, [(x * 1.16, z * 1.14) for x, z in cut], -0.2, 0.2)
        for rot in (0, 180):
            with k.at(rot=(0, 0, rot)):
                chip(k.Violet, cut, 0.1, 0.42, 0.3)
                slab(k.Brass, [(-1.3, 0.28), (1.3, 0.28), (1.3, 0.42), (-1.3, 0.42)], 0.1, 0.46)
                for x in (-0.55, 0.55):
                    board(k.Brass, (x, 0.35), (0, -1.1), 0.12, 0.1, 0.45, 0.02)
    # behind the shop
    with face(k, "back", W, -D, 0):
        bx(k.Limestone, -2.2, 2.2, -0.3, 0.4, -0.35, 9.2)
        slab(k.Navy, rect(-1.6, 1.6, 0.2, 8.4), 0.2, 0.55, 0.05)
        for a, b in ((0.9, 3.6), (4.3, 7.8)):
            chip(k.Navy, rect(-1.15, 1.15, a, b), 0.4, 0.74, 0.2)
        k.Brass.ball(0.22, at=(1.2, 0.8, 4.0))
        tbox(k.Shade, -2.8, 2.8, 0, 1.8, -0.2, 0.4, 0.1)
        crate(k, (6.2, 1.7, 0), 2.2, 8)
        crate(k, (6.4, 1.6, 2.22), 1.5, -20)
        pot_plant(k, (-6.4, 1.6, 0), rng, 1.0, pot="Limestone", kind="topiary")
    ivy(k, [(13.6, -22.6, 0), (13.6, -22.0, 4.5), (13.6, -22.8, 9.4)], rng, 26, 1.3, normal=(1, 0, 0), size=(0.6, 1.0), dark="Leaf")
    _appraiser_inside(k, rng, in_glow)
    return k.pieces()


def _appraiser_inside(k, rng, glow):
    F = A_F
    W = A_W
    # ---- the ceiling: navy with gold stars, and beams
    bx(k.NavyDark, -W + 0.9, W - 0.9, -24.1, -0.9, 13.9, 14.3)
    for x in (-6.2, 6.2):
        bx(k.Navy, x - 0.4, x + 0.4, -23.8, -1.2, 13.3, 14.0)
    for y in (-7.0, -13.0, -19.0):
        bx(k.Navy, -12.0, 12.0, y - 0.4, y + 0.4, 13.36, 14.0)
    for i, (x, y) in enumerate(((-9, -4), (-3, -3.6), (3.2, -4.4), (9.2, -3.6), (-2.6, -10), (3.0, -9.6), (-9.2, -10), (9, -10.4), (0, -16), (-9, -16), (9, -16))):
        with k.at(x, y, 13.9, rot=(-90, 0, 0)):
            star(k.Brass, 0, 0, 0.75 if i % 3 else 1.0, -0.06, 0.12, 5)
    ringband(k.Brass, -11.9, 11.9, -23.7, -1.3, [(0.0, 13.0), (0.0, 13.3)], 0.2)
    # ---- the chequered floor (the light squares are the floor itself)
    n = 9
    for i in range(n):
        for j in range(n):
            if (i + j) % 2:
                a, b = -11.7 + 2.6 * i, -23.5 + 2.45 * j
                k.MarbleNavy.loft([[(a, b, 0.3), (a + 2.6, b, 0.3), (a + 2.6, b + 2.45, 0.3), (a, b + 2.45, 0.3)], [(a, b, F + 0.035), (a + 2.6, b, F + 0.035), (a + 2.6, b + 2.45, F + 0.035), (a, b + 2.45, F + 0.035)]])
    rug(k, -2.8, 2.8, -11.6, -1.9, F + 0.07, field="Velvet", border="Brass", inner="Velvet")
    # oak lining of the doorway
    for s in (-1, 1):
        bx(k.Navy, s * 3.4 - 0.3, s * 3.4 + 0.3, -1.7, -1.15, 0.5, 10.2)
    bx(k.Navy, -4.0, 4.0, -1.75, -1.1, 9.8, 10.7)
    bx(k.Brass, -3.7, 3.7, -1.82, -1.6, 10.2, 10.4)
    # ---- the counter
    with k.at(0, -15.4, 0):
        pts = [(-6.0, -1.1), (6.0, -1.1), (6.0, 0.7), (5.2, 1.1), (-5.2, 1.1), (-6.0, 0.7)]
        plate(k.Navy, pts, 0.5, 3.6)
        big = [(x * 1.03, y * 1.16) for x, y in pts]
        plate(k.NavyDark, big, 0.45, 1.0, 0.1)
        plate(k.Honey, [(x * 1.05, y * 1.25) for x, y in pts], 3.5, 4.0, 0.1)
        plate(k.Brass, [(x * 1.02, y * 1.12) for x, y in pts], 3.25, 3.5)
        for i in range(4):
            x = -3.75 + 2.5 * i
            casing(k.Brass, x, 1.35, 1.7, 1.5, 1.0, 1.2, 0.0, 0.14)
            chip(k.Velvet, rect(x - 0.75, x + 0.75, 1.45, 2.75), 1.0, 1.24, 0.1)
        z = 4.0
        # the great magnifier lamp on its jointed arm
        with k.at(-3.4, 0, z):
            lathe(k.Brass, [(0.8, 0), (0.75, 0.2), (0.24, 0.36)], seg=9)
            k.Brass.tube([(0, 0, 0.3), (0, -0.2, 1.6), (0.3, 0.1, 2.6), (1.0, 0.6, 2.9)], [0.13] * 4, sides=5)
            for p in ((0, -0.2, 1.6), (0.3, 0.1, 2.6)):
                k.Brass.ball(0.24, at=p)
            with k.at(1.8, 1.0, 2.6, rot=(-20, 12, 0)):
                torus(k.Brass, 0.95, 0.15, seg=12, sides=4)
                lathe(k.Clear, [(0.9, -0.05), (0.9, 0.05)], seg=12)
                beam(k.Brass, (-1.5, -0.6, 0.2), (-0.75, -0.4, 0.05), 0.16)
            cbox(k.Velvet, (1.2, 1.0, 0.24), at=(1.8, 0.8, 0.12), c=0.08)
            gem(k.Crimson, (1.8, 0.8, 0.2), 0.42)
        with k.at(0.4, -0.2, z, rot=(0, 0, -6)):  # the ledger
            bx(k.Oak, -0.85, 0.85, -0.6, 0.6, 0, 0.1)
            for s in (-1, 1):
                k.Cream.loft([[(s * 0.02, -0.54, 0.05), (s * 0.8, -0.54, 0.05), (s * 0.8, 0.54, 0.05), (s * 0.02, 0.54, 0.05)], [(s * 0.02, -0.54, 0.26), (s * 0.78, -0.54, 0.16), (s * 0.78, 0.54, 0.16), (s * 0.02, 0.54, 0.26)]])
        with k.at(3.0, 0.1, z):  # fine scales
            lathe(k.Brass, [(0.55, 0), (0.2, 0.22), (0.09, 1.7)], seg=7)
            beam(k.Brass, (-0.95, 0, 1.6), (0.95, 0, 1.6), 0.12)
            for x in (-0.9, 0.9):
                for a in (0.5, 3.64):
                    beam(k.Brass, (x, 0, 1.6), (x + math.cos(a) * 0.4, math.sin(a) * 0.4, 0.8), 0.06)
                lathe(k.Brass, [(0.2, 0.66), (0.46, 0.82)], at=(x, 0, 0), seg=8)
            gem(k.Teal, (0.9, 0, 0.75), 0.24)
        lathe(k.Brass, [(0.34, 0), (0.24, 0.3), (0.06, 0.42)], at=(1.9, 0.7, z), seg=7)
        for i, (x, c) in enumerate(((4.6, "Violet"), (5.2, "Crimson"))):
            flask(getattr(k, c), k.Honey, (x, -0.1 + 0.3 * i, z), 0.36)
    # ---- behind it: bookcases either side of an arched niche with the shop's great crystal
    def scholar(k, x0, x1, z, y, h, row):
        x = x0 + rng.uniform(0, 0.3)
        while x < x1 - 0.5:
            kind = rng.choice(("books", "books", "books", "gem", "flask", "scroll"))
            if kind == "books":
                for _ in range(rng.randint(2, 4)):
                    if x < x1 - 0.4:
                        hh = min(rng.uniform(1.1, 1.6), h - 0.15)
                        bx(getattr(k, rng.choice(("Velvet", "Navy", "Crimson", "Cream"))), x, x + 0.4, y - 0.5, y + rng.uniform(0.4, 0.5), z, z + hh)
                        x += 0.43
            elif kind == "gem" and x < x1 - 0.9:
                lathe(k.Brass, [(0.4, 0), (0.22, 0.25)], at=(x + 0.5, y, z), seg=6)
                gem(getattr(k, rng.choice(("Violet", "Crimson", "Teal"))), (x + 0.5, y, z + 0.15), 0.44, seg=6)
                x += 1.1
            elif kind == "flask" and x < x1 - 1.0:
                flask(getattr(k, rng.choice(("Violet", "Teal"))), k.Honey, (x + 0.5, y, z), 0.44)
                x += 1.1
            elif kind == "scroll" and x < x1 - 1.0:
                for q in range(2):
                    lathe(k.Cream, [(0.2, 0), (0.2, 1.1)], at=(x + 0.3 + 0.42 * q, y - 0.5, z + 0.2), rot=(-90, 0, 0), seg=6)
                x += 1.1
            x += rng.uniform(0.1, 0.4)

    for s in (-1, 1):
        with k.at(s * 7.4, -23.6, F):
            shelf_unit(k, 8.4, 9.0, 1.8, 3, rng, scholar, wood="Navy", back="NavyDark")
            bx(k.Brass, -4.4, 4.4, 1.6, 2.26, 9.06, 9.2)
    with k.at(0, -23.7, 0):
        slab(k.NavyDark, [(-2.6, 0.5), (-2.6, 8.0)] + arc(0, 8.0, 2.6, 180, 0, 8)[1:-1] + [(2.6, 8.0), (2.6, 0.5)], -0.1, 0.3)
        sweep(k.Brass, [(2.6, 0.5)] + arc(0, 8.0, 2.6, 0, 180, 8) + [(-2.6, 0.5)], bar(-0.1, 0.36, 0.0, 0.7, 0.08))
        for a in range(5):
            t = math.radians(30 + 30 * a)
            star(k.Brass, math.cos(t) * 1.9, 8.0 + math.sin(t) * 1.9, 0.3, 0.2, 0.42)
        lathe(k.Limestone, [(1.3, 0.5), (1.3, 1.0), (0.9, 1.4), (0.8, 3.0), (1.2, 3.5), (1.2, 3.8)], at=(0, 1.4, 0), seg=8)
        for x, y, r, h, lean in ((0, 1.4, 0.75, 4.2, 4), (-0.7, 1.6, 0.45, 2.6, -18), (0.7, 1.7, 0.4, 2.2, 20), (0.2, 1.95, 0.35, 1.7, -4)):
            lathe(k.Violet, [(r * 0.7, 0), (r, h * 0.6)], at=(x, y, 3.6), rot=(0, lean, 0), seg=6, tip=h)
    # ---- potion cabinets on the side walls
    def potions(k, x0, x1, z, y, h, row):
        n = 4
        for i in range(n):
            x = x0 + (x1 - x0) * (i + 0.5) / n
            c = ("Violet", "Teal", "Crimson", "Leaf")[(i + row) % 4]
            if (i + row) % 2:
                flask(getattr(k, c), k.Honey, (x, y, z), 0.52)
            else:
                bottle(getattr(k, c), k.Honey, (x, y, z), 0.38, min(1.6, h - 0.2))

    for s in (-1, 1):
        with k.at(s * 11.9, -17.66, F, rot=(0, 0, 90 * s)):
            shelf_unit(k, 6.2, 7.8, 1.7, 3, rng, potions, wood="Navy", back="NavyDark")
            bx(k.Brass, -3.3, 3.3, 1.5, 2.16, 7.86, 8.0)
    # ---- the display cases
    def c_crown(k):
        crown(k, (0, 0, 3.74), 0.62, 20)

    def c_gem(k):
        gem(k.Teal, (0, 0, 3.7), 0.75)

    def c_ring(k):
        torus(k.Brass, 0.5, 0.12, at=(0, 0, 4.2), rot=(80, 0, 20), seg=10)
        gem(k.Crimson, (0, 0, 4.6), 0.36)

    def c_sceptre(k):
        with k.at(-0.4, -0.3, 3.8, rot=(0, 52, 30)):
            lathe(k.Brass, [(0.12, -0.5), (0.1, 1.0)], seg=6)
            gem(k.Violet, (0, 0, 0.9), 0.36)

    for x, y, what in ((-9.4, -6.1, c_gem), (9.4, -6.1, c_crown), (-9.4, -10.9, c_sceptre), (9.4, -10.9, c_ring)):
        _plinth_case(k, x, y, what)
    # ---- an armillary sphere and a telescope by the counter
    with k.at(-8.3, -15.4, F):
        lathe(k.Oak, [(0.95, 0), (0.9, 0.25), (0.28, 0.5), (0.22, 2.4), (0.5, 2.7)], seg=8)
        for rx, rz in ((90, 0), (90, 90), (60, 30), (0, 0)):
            torus(k.Brass, 1.25 if rx else 1.4, 0.09, at=(0, 0, 4.1), rot=(rx, 0, rz), seg=12, sides=3)
        k.Navy.ball(0.5, at=(0, 0, 4.1))
        beam(k.Brass, (-0.6, 0, 2.75), (0.6, 0, 5.45), 0.1)
    with k.at(8.3, -15.2, F):
        for i in range(3):
            a = i / 3 * TAU + 0.5
            beam(k.Oak, (math.cos(a) * 1.2, math.sin(a) * 1.2, 0), (0, 0, 3.6), 0.24)
        k.Brass.ball(0.36, at=(0, 0, 3.7))
        with k.at(0, 0, 4.0, rot=(-62, 0, -40)):
            lathe(k.Brass, [(0.28, -1.5), (0.28, -1.0), (0.36, -0.9), (0.36, 0.8)], seg=8)
            lathe(k.Navy, [(0.46, 0.7), (0.46, 2.0)], seg=8)
            lathe(k.Brass, [(0.54, 1.9), (0.6, 2.2)], seg=8)
    # ---- the chandelier
    with k.at(0, -8.2, 0):
        k.Brass.cyl(0.1, 0.1, 3.4, at=(0, 0, 10.6), segments=5)
        lathe(k.Brass, [(0.2, 9.8), (0.6, 10.2), (0.3, 10.7), (0.14, 10.9)], seg=8, tip=11.2)
        torus(k.Brass, 1.9, 0.14, at=(0, 0, 10.2), seg=12)
        for i in range(6):
            a = i / 6 * TAU
            x, y = math.cos(a) * 1.9, math.sin(a) * 1.9
            beam(k.Brass, (0, 0, 10.3), (x, y, 10.2), 0.14)
            lathe(k.Brass, [(0.16, 10.2), (0.34, 10.45)], at=(x, y, 0), seg=6)
            lathe(k.Cream, [(0.15, 10.4), (0.14, 10.95)], at=(x, y, 0), seg=6)
            lathe(glow, [(0.06, 10.95), (0.15, 11.12)], at=(x, y, 0), seg=5, tip=11.5)


# =============================================================================== the town houses

H_W, H_D = 9.6, 20.6
H_WIN = (-8.2, 1.8, 2.3, 8.5)  # the shop window in the front wall
H_DOOR = 5.9  # the middle of the front door

HOUSE_COLLIDERS = [
    solid_box(-10.0, 10.0, -20.8, 0.3, 0, 20.0),
    solid_box(H_DOOR - 2.5, H_DOOR + 2.5, 0.3, 1.55, 0, 0.45),  # doorstep
    solid_box(-8.9, 2.5, 0.3, 0.9, 0, 2.5),  # the window's sill
]


def _pretzel(k, m, r=1.0, t=0.2, piece="Bread"):
    """A pretzel standing in X/Z."""
    pts = [(-0.75, -0.95), (-0.1, -0.1), (0.7, 0.75), (1.15, 0.45), (1.05, -0.35), (0.0, -1.0), (-1.05, -0.35), (-1.15, 0.45), (-0.7, 0.75), (0.1, -0.1), (0.75, -0.95)]
    with k.at(m=m):
        getattr(k, piece).tube([(x * r, (0.14 if i < 3 else -0.1 if i > 7 else 0.0) * r, z * r) for i, (x, z) in enumerate(pts)], [t * r * (0.8 if i in (0, 10) else 1.0) for i in range(len(pts))], sides=4)


BOOT = [(-0.62, 0.0), (0.95, 0.0), (1.08, 0.22), (0.95, 0.52), (0.3, 0.72), (0.2, 1.0), (0.26, 1.95), (-0.62, 1.95), (-0.52, 1.0), (-0.66, 0.5)]


def _boot(k, at, color="Leather", s=0.6, rot=0.0):
    """A boot in X/Z, its toe along +X."""
    with k.at(*at, rot=(0, 0, rot), s=s):
        p = getattr(k, color)
        p.loft([[(x, y, z) for x, z in (BOOT if abs(y) < 0.2 else inset(BOOT, 0.12))] for y in (-0.34, -0.18, 0.18, 0.34)])
        bx(k.Oak, -0.6, 1.0, -0.36, 0.36, -0.1, 0.08)
        lathe(k.Cream, [(0.44, 1.8), (0.44, 2.04)], at=(-0.18, 0, 0), seg=7, squash=(1.0, 0.86))


def _bouquet(k, at, rng, colors, s=1.0, n=6, wrap="Cream", rot=(0, 0, 0)):
    """Flowers in a paper cone, standing up local Z."""
    with k.at(*at, rot=rot, s=s):
        lathe(getattr(k, wrap), [(0.12, 0), (0.5, 0.9), (0.62, 1.05)], seg=7)
        k.Leaf.ball(0.56, at=(0, 0, 1.1), squash=(1, 1, 0.7))
        for i in range(n):
            a = i / n * TAU
            r = 0.36 if i else 0.0
            blossom(getattr(k, colors[i % len(colors)]), (math.cos(a) * r, math.sin(a) * r, 1.4 + 0.12 * (i % 2) + (0.16 if i == 0 else 0)), 0.28)


def _loaf(k, at, s=0.5, rot=0.0, long=1.5, piece="Bread"):
    with k.at(*at, rot=(0, 0, rot)):
        getattr(k, piece).ball(s, at=(0, 0, s * 0.6), squash=(long, 0.8, 0.7))
        k.Cream.box((1.3 * s, 0.16 * s, 0.14 * s), at=(0, 0, s * 1.2), rot=(0, 0, 8))


def _basket(k, at, r=0.7, h=0.6):
    lathe(k.Honey, [(r * 0.75, 0), (r, h), (r * 1.06, h + 0.12), (r * 0.8, h + 0.08)], at=at, seg=8)


def _baker_goods(k, rng, x0, x1, z, y):
    """The shelves are z (front, low) and z + 1 (back)."""
    for i in range(3):
        _loaf(k, (x0 + 1.2 + 1.5 * i, y - 0.45, z + 1.0), 0.6, 10 * i)
    for i, x in enumerate((6.1, 7.6, 9.0)):  # cakes on stands
        with k.at(x0 + x, y - 0.4, z + 1.0):
            lathe(k.Cream, [(0.36, 0), (0.12, 0.3), (0.68, 0.54)], seg=7)
            lathe(getattr(k, ("Pink", "Cream", "Oak")[i]), [(0.56, 0.5), (0.54, 1.1)], seg=7)
            lathe(getattr(k, ("Cream", "Pink", "Cream")[i]), [(0.6, 1.06), (0.5, 1.26)], seg=7)
            k.Red.ball(0.17, at=(0, 0, 1.38))
    _basket(k, (x0 + 1.4, y + 0.75, z), 0.85, 0.55)
    for i in range(4):  # baguettes standing in the basket
        k.Bread.ball(0.22, at=(x0 + 1.1 + 0.18 * i, y + 0.7 + 0.1 * (i % 2), z + 0.95), squash=(0.8, 0.8, 4.0), rot=(4 * i - 8, 12 * (i - 2), 0))
    for i in range(3):
        _pretzel(k, T(x0 + 3.5 + 1.25 * i, y + 0.6, z + 0.5, rot=(-18, 0, 0)), 0.5, 0.24)
    for i in range(3):  # pies
        x = x0 + 7.2 + 1.15 * (i % 2)
        lathe(k.Bread, [(0.4, 0), (0.56, 0.3)], at=(x, y + 0.7, z + 0.46 * (i // 2)), seg=8)
        lathe(k.Cream, [(0.6, 0.28), (0.34, 0.46)], at=(x, y + 0.7, z + 0.46 * (i // 2)), seg=8)


def _cobbler_goods(k, rng, x0, x1, z, y):
    for i in range(4):
        x = x0 + 1.3 + 2.4 * i
        bx(k.Oak, x - 0.8, x + 0.8, y - 0.85, y - 0.05, z + 0.9, z + 1.35)
        c = ("Leather", "Red", "NavyCloth", "Leather")[i]
        _boot(k, (x - 0.25, y - 0.45, z + 1.4), c, 0.75)
    for i in range(5):
        x = x0 + 1.0 + 1.95 * i
        c = ("Red", "Leather", "Cream", "Leather", "NavyCloth")[i]
        for dy in (0, 0.42):  # pairs of shoes
            with k.at(x + 0.1 * (dy > 0), y + 0.4 + dy, z, rot=(0, 0, 8)):
                getattr(k, c).loft([[(x_, y_ * 0.8 if z_ > 0.3 else y_, z_) for x_, y_ in ((-0.4, -0.17), (0.62, -0.17), (0.62, 0.17), (-0.4, 0.17))] if q else [(x_, y_, 0.0) for x_, y_ in ((-0.44, -0.18), (0.7, -0.18), (0.7, 0.18), (-0.44, 0.18))] for q, z_ in ((0, 0.0), (1, 0.28))])
                bx(getattr(k, c), -0.4, 0.05, -0.15, 0.15, 0.2, 0.55)


def _florist_goods(k, rng, x0, x1, z, y):
    cols = ("Pink", "Yellow", "Cream", "Violet", "Red")
    for i in range(4):
        x = x0 + 1.3 + 2.45 * i
        with k.at(x, y - 0.4, z + 0.95):
            lathe(k.Roof, [(0.42, 0), (0.66, 0.95)], seg=7)
            k.Leaf.ball(0.72, at=(0, 0, 1.3), squash=(1, 0.85, 0.8))
            for q in range(6):
                a = q / 6 * TAU + i
                r = 0.5 if q else 0.0
                blossom(getattr(k, cols[(i + q % 2) % 5]), (math.cos(a) * r, math.sin(a) * r * 0.7 + 0.16, 1.66 + 0.16 * (q % 2)), 0.27)
    for i in range(5):
        x = x0 + 0.9 + 2.0 * i
        _bouquet(k, (x, y + 0.75, z - 0.02), rng, (cols[i % 5], cols[(i + 2) % 5]), 0.8, 5, wrap=("Cream", "Pink")[i % 2])


def _house(kind):
    def make():
        rng = rng_for("HubHouse" + kind)
        k = Kit()
        k.add("Shutters", "Wood", (44, 118, 120))
        glow = k.glow("Glow", 16, 0.9)
        W, D = H_W, H_D
        cloth = {"Baker": "Red", "Cobbler": "NavyCloth", "Florist": "Awning"}[kind]
        if kind == "Florist":
            k.add("Awning", "Fabric", (124, 178, 78))
        tones = (("Slate", 0.68), ("SlateDark", 0.32))
        wx0, wx1, wz0, wz1 = H_WIN
        dx = H_DOOR
        # ---- ground floor, in stone
        holes = {"front": [H_WIN, (dx - 1.9, dx + 1.9, -1, 8.9)], "left": [(2.6, 5.4, 3.6, 7.6)], "right": [(-5.4, -2.6, 3.6, 7.6)], "back": []}
        for side, hs in holes.items():
            half = W if side in ("front", "back") else D / 2
            with face(k, side, W, -D, 0):
                wall(k.Shade, -half, half, -0.3, 10.9, -1.0, 0.0, hs, back=False)
                if side == "front":
                    ashlar(k, 2.7, 3.5, 0.2, 9.9, rng, row=1.65, long=(2, 3))
                    continue
                cut = [(a - 0.5, b + 0.5, c - 0.6, d + 0.8) for a, b, c, d in hs]
                if side == "back":
                    cut.append((1.2, 6.0, -1, 9.2))
                ashlar(k, -half + 1.45, half - 1.45, -0.2, 1.4, rng, [c for c in cut if c[2] < 0], row=1.6, long=(3.4, 4.6), d=0.55, tones=(("DarkStone", 1.0),))
                ashlar(k, -half + 1.7, half - 1.7, 1.4, 10.0, rng, cut, row=2.6, long=(3.6, 5.4))
                for a, b, c, d in hs:
                    window(k, (a + b) / 2, c, b - a, d - c, frame="Oak", lit=side != "back", nx=2, nz=2, sill="Limestone", hood="Limestone")
        quoins(k, W, -D, 0, 0.2, 10.1, step=1.98, d=0.4, c=False, long=2.2, short=1.4, front_max=0.75)
        # ---- the shop window: a lit alcove, 1.6 deep, full of goods behind small-paned glass
        bx(k.Lit, wx0 - 0.3, wx1 + 0.3, -2.3, -2.0, wz0 - 0.5, wz1 + 0.5)
        for x in (wx0, wx1):
            bx(k.Honey, x - 0.25, x + 0.25, -2.1, -0.7, wz0 - 0.4, wz1 + 0.4)
        bx(k.Honey, wx0 - 0.2, wx1 + 0.2, -2.05, -0.75, wz1 - 0.05, wz1 + 0.45)
        bx(k.Honey, wx0 - 0.2, wx1 + 0.2, -2.1, -0.15, wz0 - 0.45, wz0 + 0.1)
        bx(k.Oak, wx0 - 0.1, wx1 + 0.1, -2.05, -1.2, wz0, wz0 + 1.06)
        {"Baker": _baker_goods, "Cobbler": _cobbler_goods, "Florist": _florist_goods}[kind](k, rng, wx0, wx1, wz0 + 0.1, -1.2)
        for x in (wx0 + 2.5, wx1 - 2.5):  # little lamps at the top of the window
            lathe(glow, [(0.2, -0.28), (0.32, 0.0)], at=(x, -1.2, wz1 - 0.1), seg=6)
        _shopfront(k, wx0, wx1, wz0, wz1, paint="Shutters", panels=3, lights=4)
        awning(k, wx0 - 0.9, wx1 + 0.9, 10.7, 8.5, 4.0, colors=(cloth, "Cream"), stripe=1.7, y=0.4, drop=0.75)
        # ---- the door
        with k.at(dx, 0, 0):
            for s in (-1, 1):
                for i in range(4):
                    cbox(k.Limestone, (0.95 if i % 2 else 0.7, 0.9, 2.02), at=(s * (1.9 + (0.95 if i % 2 else 0.7) / 2 - 0.04), -0.1, 0.5 + 2.08 * (i + 0.5)), c=0.08)
            bx(k.Shutters, -1.95, 1.95, -0.95, -0.6, 0.3, 8.95)
            for x in (-1.2, 0.0, 1.2):
                chip(k.Shutters, rect(x - 0.56, x + 0.56, 0.6, 5.4), -0.7, -0.45, 0.08)
            bx(k.Lit, -1.3, 1.3, -0.7, -0.54, 5.9, 8.2)
            casing(k.Shutters, 0, 5.9, 2.6, 2.3, -0.7, -0.4, 0.08, 0.2)
            bx(k.Shutters, -0.08, 0.08, -0.6, -0.45, 5.9, 8.2)
            bx(k.Shutters, -1.3, 1.3, -0.6, -0.47, 6.97, 7.13)
            k.Brass.ball(0.22, at=(-1.4, -0.36, 4.6))
            bx(k.Brass, -0.5, 0.5, -0.5, -0.36, 4.5, 4.8)
            tbox(k.Limestone, -2.5, 2.5, -0.9, 1.55, -0.25, 0.45, 0.1)
            # a slated hood on two brackets
            for s in (-1, 1):
                k.Oak.poly_yz([(-0.2, 8.0), (0.15, 8.0), (0.5, 9.0), (1.9, 9.6), (1.9, 10.0), (-0.2, 10.0)], 0.5, x=s * 2.2)
            tiles(k, -2.9, 2.9, curve([(2.5, 9.8), (0.0, 11.3)], 2), rng, tones, tile=1.45, t=0.24, lap=0.3, shape="slate", under=k.Oak, under_t=0.3, slip=0)
        # ---- the first floor, standing out over the street
        W1, Y0, Y1 = 10.0, -20.9, 0.9
        d1 = (Y1 - Y0) / 2
        bx(k.Oak, -W1 + 0.1, W1 - 0.1, Y0 + 0.1, Y1 - 0.1, 10.6, 11.4)
        ringband(k.Oak, -W1, W1, Y0, Y1, [(0.12, 11.1), (0.24, 11.25), (0.24, 11.8), (0.12, 11.95)], 0.6)
        for x in (-8.6, -4.3, 0.0, 4.3, 8.6):  # joist ends
            if abs(x - dx) > 2.0:
                bx(k.Oak, x - 0.32, x + 0.32, 0.2, 1.05, 10.55, 11.2)
        for s in (-1, 1):
            k.Oak.poly_yz([(-0.1, 8.8), (0.2, 8.8), (0.95, 10.4), (0.95, 11.2), (-0.1, 11.2)], 0.7, x=s * 9.5)
        for i in range(4):
            bx(k.Oak, -8.0 + 5.3 * i, -7.4 + 5.3 * i, Y0 - 0.14, Y0 + 0.6, 10.55, 11.2)
        top = 19.2
        spots = {"front": ([-9.6, 0.0, 9.6], [(-4.9, kind != "Cobbler"), (4.9, kind == "Cobbler")]), "back": ([-9.6, 0.0, 9.6], [(-4.9, False)]), "left": ([-d1 + 0.45, 0.0, d1 - 0.45], [(-5.4, True), (5.4, False)]), "right": ([-d1 + 0.45, 0.0, d1 - 0.45], [(-5.4, False), (5.4, True)])}
        for side, (posts, wins) in spots.items():
            half = W1 if side in ("front", "back") else d1
            with face(k, side, W1, Y0, Y1):
                wall(k.Plaster, -half, half, 11.3, top + 0.3, -1.0, 0.0, [(x - 1.3, x + 1.3, 13.9, 17.9) for x, _ in wins], back=False)
                for x in posts:
                    board(k.Oak, (x, 11.8), (x, top), 0.8, -0.3, 0.2)
                board(k.Oak, (-half, 18.75), (half, 18.75), 0.8, -0.3, 0.24)
                board(k.Oak, (-half, 13.1), (half, 13.1), 0.5, -0.3, 0.14)
                for x, lit in wins:
                    window(k, x, 13.9, 2.6, 4.0, lit=lit, nx=2, nz=2, curtain=None if lit else "Cream")
                    if side != "back":
                        shutters(k, k.Shutters, x, 13.9, 2.6, 4.0, lw=1.25, tilt=(rng.uniform(1, 7), rng.uniform(1, 7)), hinges=side == "front")
                for a, b in zip(posts, posts[1:]):
                    m = (a + b) / 2
                    for e, s in ((a, 1), (b, -1)):
                        board(k.Oak, (e + s * 0.35, 11.95), (m + s * -0.1, 12.95), 0.4, -0.3, 0.1 + 0.02 * s)
                        if side == "front":
                            board(k.Oak, (e + s * 0.35, 16.8), (e + s * 1.3, 18.5), 0.36, -0.3, 0.1)
        if kind != "Cobbler":
            for x in (-4.9, 4.9):
                with k.at(0, Y1, 0):
                    flower_box(k, x, 12.55, 3.2, rng, y=0.3, out=0.8, colors=("Pink", "Yellow", "Cream") if kind == "Florist" else ("Red", "Cream"), trail=True)
        else:
            with k.at(0, Y1, 0):
                flower_box(k, -4.9, 12.55, 3.2, rng, y=0.3, out=0.8, colors=("Yellow", "Cream"), trail=True)
        # ---- the gable, standing out again
        ax, yg = 34.2, 1.5
        for y1, t, sgn in ((yg, 1.4, 1), (Y0 - 0.0, 1.0, -1)):
            with (k.at(0, y1, 0) if sgn > 0 else k.at(0, y1, 0, rot=(0, 0, 180))):
                slab(k.Plaster, [(-9.9, 19.0), (9.9, 19.0), (9.9, 20.2), (0, ax), (-9.9, 20.2)], -t, 0.0)
                board(k.Oak, (-10.2, 19.6), (10.2, 19.6), 1.0, -0.4, 0.26)
                for s in (-1, 1):
                    board(k.Oak, (s * 9.7, 20.0), (s * 0.25, ax - 0.9), 0.8, -0.3, 0.2)
                    board(k.Oak, (s * 2.4, 19.8), (s * 2.4, 28.2), 0.6, -0.3, 0.15)
                    board(k.Oak, (s * 5.8, 19.8), (s * 5.8, 25.0), 0.6, -0.3, 0.15)
                    board(k.Oak, (s * 5.5, 20.2), (s * 2.7, 23.6), 0.4, -0.3, 0.11)
                    if sgn > 0:
                        board(k.Oak, (s * 8.6, 20.2), (s * 6.1, 23.6), 0.4, -0.3, 0.1)
                        board(k.Oak, (s * 2.1, 28.4), (s * 0.3, 31.4), 0.4, -0.3, 0.1)
                board(k.Oak, (-6.0, 24.4), (-2.2, 24.4), 0.5, -0.3, 0.17)
                board(k.Oak, (6.0, 24.4), (2.2, 24.4), 0.5, -0.3, 0.17)
                board(k.Oak, (-3.9, 28.2), (3.9, 28.2), 0.6, -0.3, 0.22)
                board(k.Oak, (0, 28.2), (0, ax - 1.4), 0.5, -0.3, 0.16)
                if sgn > 0:
                    window(k, 0, 22.4, 2.8, 4.2, lit=True, nx=2, nz=2, deep=-1)
                    shutters(k, k.Shutters, 0, 22.4, 2.8, 4.2, lw=1.2, y=0.3, gap=0.4, tilt=(8, 5), hinges=False)
                    flower_box(k, 0, 20.4, 3.4, rng, y=0.45, out=0.8, colors=("Pink", "Cream") if kind == "Florist" else ("Cream", "Red"), trail=False)
                else:
                    window(k, 0, 22.4, 2.4, 3.2, lit=False, nx=2, nz=2, deep=-1)
        for x in (-8.6, -2.9, 2.9, 8.6):
            bx(k.Oak, x - 0.3, x + 0.3, Y1 - 0.5, yg + 0.1, 18.4, 19.2)
        # ---- the roof
        prof = curve([(11.5, 18.6), (9.9, 20.4), (0, 34.9)], 7)
        y0, y1 = -22.2, 2.9
        for rot in (-90, 90):
            with k.at(0, 0, 0, rot=(0, 0, rot)):
                a, b = (-y1, -y0) if rot < 0 else (y0, y1)
                tiles(k, a, b, prof, rng, tones, tile=2.5, t=0.36, shape="slate", under=k.Oak, under_t=0.45)
                for x in (a + 0.05, b - 0.05):
                    barge(k.Oak, [(p[0] + (0.12 if i == 0 else 0), p[1]) for i, p in enumerate(prof)], x, 0.4, 0.18, 1.1)
                for i in range(5):
                    x = a + 4.4 + (b - a - 8.8) * i / 4
                    beam(k.Oak, (x, 9.8, 19.6), (x, 11.3, 17.9), 0.4, 0.5)
        ridge(k.SlateDark, (0, y1 + 0.1, 35.0), (0, y0 - 0.1, 35.0), 0.55)
        finial(k.Iron, (0, y1, 35.3), 0.8, 1.2)
        with k.at(0, 0, 0, rot=(0, 0, -90)):
            dormer(k, 9.0, 8.3, 23.4, 4.0, 2.8, 2.4, 5.6, rng, tones, lit=kind == "Baker", shape="slate", tile=1.8)
        chimney(k, -5.6, -14.6, 24.0, 34.4 if kind != "Baker" else 35.4, 2.6, 2.6, pots=2 if kind != "Baker" else 1)
        # ---- the sign
        sx = 0.0
        with k.at(0, Y1, 0):
            py = sign_bracket(k, sx, 17.0, 4.2, 0.8, y=0.07)
        with k.at(sx, Y1 + sum(py) / 2, 14.5, rot=(0, 0, 90)):
            hp = [(1.75, -0.16), (1.75, 0.16), (1.5, 0.16), (1.5, -0.16)]
            k.Iron.hoop([[(math.cos(i / 12 * TAU) * r, y, math.sin(i / 12 * TAU) * r) for i in range(12)] for r, y in hp])
            lathe(k.Oak, [(1.55, -0.1), (1.55, 0.1)], rot=(-90, 0, 0), seg=12)
            for rot in (0, 180):
                with k.at(rot=(0, 0, rot)):
                    if kind == "Baker":
                        _pretzel(k, T(0, 0.26, 0.05), 1.0, 0.2)
                    elif kind == "Cobbler":
                        chip(k.Brass, [(x * 1.05 - 0.15, z * 1.05 - 1.0) for x, z in BOOT], 0.05, 0.34, 0.08)
                        bx(k.Leather, -0.85, 0.16, 0.2, 0.4, 0.5, 0.75)
                    else:
                        chip(k.Cream, [(0, -1.2), (0.55, 0.1), (-0.55, 0.1)], 0.05, 0.3, 0.06)
                        for i, (x, z, c) in enumerate(((0, 0.75, "Pink"), (-0.6, 0.4, "Yellow"), (0.6, 0.4, "Violet"), (-0.3, 0.15, "Cream"), (0.32, 0.12, "Red"))):
                            getattr(k, c).ball(0.34, at=(x, 0.22, z), squash=(1, 0.6, 1))
                        for s in (-1, 1):
                            k.Leaf.ball(0.3, at=(s * 0.85, 0.16, 0.05), squash=(1.3, 0.5, 0.7), rot=(0, s * 30, 0))
        with k.at(0, 0.1, 0):
            wall_lantern(k, glow, 9.0, 8.9, 0.72, 1.2)
        # ---- the street: pots by the step and the shop's own clutter
        if kind == "Baker":
            pot_plant(k, (9.0, 0.72, 0), rng, 0.7, kind="topiary")
            sack(k, (2.6, 1.5, 0), 0.65, 1.3, 15, cloth="Cream")
            barrel(k, (-9.62, 0.75, 0), 0.62, 2.0, lid=False)
            for i in range(4):
                k.Bread.ball(0.22, at=(-9.86 + 0.15 * i, 0.68 + 0.12 * (i % 2), 2.3), squash=(0.8, 0.8, 4.2), rot=(5 * i - 8, 10 * (i - 1.5), 0))
        elif kind == "Cobbler":
            pot_plant(k, (9.0, 0.72, 0), rng, 0.7, flowers=("Yellow", "Cream"))
            with k.at(-9.6, 0.75, 0):  # a cobbler's bench with a giant boot on it
                cbox(k.Oak, (1.2, 1.2, 1.0), at=(0, 0, 0.5), c=0.08)
                _boot(k, (-0.05, 0, 1.1), "Leather", 0.7)
            crate(k, (2.4, 1.7, 0), 1.3, 12)
        else:
            for i, (x, y, s, f) in enumerate(((9.0, 0.72, 0.7, ("Pink", "Cream")), (2.5, 1.5, 0.7, ("Violet", "Yellow")), (-9.62, 0.75, 0.62, ("Red", "Yellow")))):
                pot_plant(k, (x, y, 0), rng, s, flowers=f)
            # a rose climbing round the door
            for path in ([(9.5, 0.5, 0.2), (9.4, 0.5, 4.0), (9.5, 0.5, 8.0)],):
                ivy(k, path, rng, 18, 0.7, off=0.06)
                for i in range(6):
                    k.Pink.ball(0.26, at=(9.5 + rng.uniform(-0.5, 0.5), 0.8, 1.2 + 1.2 * i))
        # round the back
        with face(k, "back", W, -D, 0):
            bx(k.Oak, 1.4, 5.8, -0.3, 0.42, -0.24, 8.8)
            slab(k.Shutters, rect(2.0, 5.2, 0.3, 8.1), 0.3, 0.56, 0.05)
            for x in (2.8, 4.4):
                chip(k.Shutters, rect(x - 0.6, x + 0.6, 0.9, 7.6), 0.45, 0.72, 0.14)
            tbox(k.Shade, 1.2, 6.0, 0, 1.6, -0.2, 0.4, 0.1)
            crate(k, (-2.0, 1.4, 0), 1.9, 8)
            barrel(k, (-8.0, 1.4, 0), 0.95, 2.4)
        ivy(k, [(-10.1, -17.6, 0), (-10.1, -16.8, 4.0), (-10.1, -17.8, 8.6)], rng, 14, 1.2, normal=(-1, 0, 0), size=(0.6, 1.0))
        return k.pieces()

    return make


# =============================================================================== the warehouse

W_W, W_D = 13.4, 33.0

WAREHOUSE_COLLIDERS = [
    solid_box(-13.8, 13.8, -33.2, -0.4, 0, 20.0),
    solid_box(-13.8, -5.2, -0.4, 0.5, 0, 14.0),
    solid_box(5.2, 13.8, -0.4, 0.5, 0, 14.0),
    solid_box(-7.2, -6.6, 0.2, 5.0, 0, 11.0, 0),
    solid_box(6.2, 6.8, 0.2, 5.0, 0, 11.0, 0),
    solid_box(8.2, 13.4, 0.5, 3.8, 0, 3.4),
    solid_box(-13.2, -8.6, 0.5, 3.6, 0, 3.0),
]


def _gull(k, at, rot=0.0, s=1.0):
    """A plump seagull, sitting, looking along local +Y."""
    with k.at(*at, rot=(0, 0, rot), s=s):
        k.White.ball(0.66, at=(0, 0, 0.6), squash=(0.85, 1.25, 0.85))
        k.White.ball(0.4, at=(0, 0.6, 1.15), squash=(0.95, 1.0, 1.0))
        for x in (-1, 1):
            k.Flags.ball(0.5, at=(x * 0.42, -0.15, 0.68), squash=(0.4, 1.4, 0.6), rot=(-8, 0, 0))
            k.Dark.ball(0.07, at=(x * 0.27, 0.86, 1.24))
        k.Yellow.loft([[(-0.1, 0.9, 1.02), (0.1, 0.9, 1.02), (0.1, 0.9, 1.18), (-0.1, 0.9, 1.18)]], tip=(0, 1.35, 1.02))
        k.Dark.loft([[(-0.25, -0.6, 0.6), (0.25, -0.6, 0.6), (0.2, -0.6, 0.78), (-0.2, -0.6, 0.78)]], tip=(0, -1.25, 0.72))


def _planks(k, outline_top, x0, x1, z0, rng, width=1.55, holes=(), y=0.0, t=0.22):
    """Vertical boards on an elevation from z0 up to outline_top(x), in two tones of tar."""
    n = max(1, round((x1 - x0) / width))
    w = (x1 - x0) / n
    for i in range(n):
        a, b = x0 + w * i, x0 + w * (i + 1)
        segs = [(z0 - rng.uniform(0.0, 0.25), None)]
        hit = [h for h in holes if h[0] < b - 0.02 and h[1] > a + 0.02]
        p = k.Tarred if rng.random() < 0.6 else k.TarredDark
        lo = segs[0][0]
        spans = []
        for h in sorted(hit, key=lambda q: q[2]):
            spans.append((lo, h[2]))
            lo = h[3]
        spans.append((lo, None))
        for s0, s1 in spans:
            ta, tb = (s1, s1) if s1 is not None else (outline_top(a), outline_top(b))
            if max(ta, tb) - s0 > 0.3:
                chip(p, [(a + 0.04, s0), (b - 0.04, s0), (b - 0.04, tb), (a + 0.04, ta)], y - 0.36, y + t + rng.uniform(-0.05, 0.05), 0.05)


def hub_warehouse():
    """A harbour warehouse: stone below, tarred boards above, a slate roof, and a loading gable with
    a hoist. The great doors stand half open on a dark hold with a lantern in it."""
    rng = rng_for("HubWarehouse")
    k = Kit()
    W, D = W_W, W_D
    glow = k.glow("Glow", 22, 1.0)
    tones = (("Slate", 0.56), ("SlateDark", 0.28), ("SlateLight", 0.16))
    ez, az = 14.4, 28.0

    def top(x):
        return min(az - 0.6, az - 0.5 - abs(x) * (az - ez) / 13.6)

    # ---- walls
    door = (-5.2, 5.2, -1, 11.4)
    loft = (-2.4, 2.4, 15.4, 20.8)
    for side in ("front", "back", "left", "right"):
        half = W if side in ("front", "back") else D / 2
        wins = [] if side == "front" else [(-7.6, 6.6), (7.6, 6.6)] if side == "back" else [(-10.6, 6.6), (10.6, 6.6)]
        hs = [door] if side == "front" else [(x - 1.3, x + 1.3, z, z + 3.4) for x, z in wins]
        with face(k, side, W, -D, 0):
            wall(k.TarredDark, -half, half, -0.3, ez + 0.2, -0.8, 0.0, hs, back=False)
            cut = [(-6.4, 6.4, -1, 12)] if side == "front" else []
            ashlar(k, -half + 0.1, half - 0.1, -0.2, 2.2, rng, cut, row=2.4, long=(3.2, 4.8), d=0.75, tones=(("DarkStone", 0.8), ("Flags", 0.2)))
            ashlar(k, -half + 0.1, half - 0.1, 2.2, 4.4, rng, cut, row=2.2, long=(3.0, 4.6), d=0.6, tones=(("DarkStone", 0.55), ("Flags", 0.45)))
            holes = [(a - 0.3, b + 0.3, c - 0.3, d + 0.3) for a, b, c, d in hs]
            if side == "front":
                holes = [(-6.3, 6.3, -1, 12.6), (loft[0] - 0.3, loft[1] + 0.3, loft[2] - 0.3, loft[3] + 0.55)]
            _planks(k, top if side in ("front", "back") else (lambda x: ez + 0.1), -half, half, 4.3, rng, holes=holes)
            for x, z in wins:
                window(k, x, z, 2.6, 3.4, frame="Oak", lit=side == "right" and x < 0, nx=3, nz=2, sill="Oak")
            # posts, girts
            for x in (-half + 0.35, half - 0.35) + ((-half / 3, half / 3) if side in ("left", "right") else ()):
                board(k.Oak, (x, 4.2), (x, ez - (0.6 if side in ("left", "right") else -0.1)), 0.9, -0.3, 0.46)
            if side != "front":
                board(k.Oak, (-half, 11.6), (half, 11.6), 0.7, -0.3, 0.4)
            if side != "front":
                board(k.Oak, (-half, 4.6), (half, 4.6), 0.7, -0.3, 0.8)
            if side in ("left", "right"):
                board(k.Oak, (-half, ez - 1.1), (half, ez - 1.1), 0.7, -0.3, 0.44)
    quoins(k, W, -D, 0, -0.1, 4.4, step=2.2, d=0.85, long=2.0, short=1.5, piece="Flags")
    for rot, y in ((0, 0.0), (180, -D)):  # the gables' boarding needs something behind it
        with k.at(0, y, 0, rot=(0, 0, rot)):
            slab(k.TarredDark, [(-W + 0.2, ez - 0.4), (W - 0.2, ez - 0.4), (0, az - 1.0)], -0.7, -0.06)
            for s in (-1, 1):
                board(k.Oak, (s * 13.0, ez - 0.2), (s * 0.3, az - 1.1), 0.9, -0.3, 0.5)
            if rot:
                board(k.Oak, (-9.0, 18.4), (9.0, 18.4), 0.8, -0.3, 0.42)
                board(k.Oak, (0, 11.6), (0, 26.6), 0.8, -0.3, 0.38)
    with k.at(0, 0, 0):
        board(k.Oak, (-13.0, 14.2), (13.0, 14.2), 1.0, -0.3, 0.56)
        board(k.Oak, (-6.6, 21.6), (6.6, 21.6), 0.8, -0.3, 0.5)
        for s in (-1, 1):
            board(k.Oak, (s * 7.2, 14.4), (s * 7.2, 20.6), 0.8, -0.3, 0.4)
            board(k.Oak, (s * 2.9, 14.4), (s * 2.9, 21.4), 0.8, -0.3, 0.44)
            board(k.Oak, (s * 6.8, 14.8), (s * 3.4, 19.6), 0.5, -0.3, 0.34)
            board(k.Oak, (s * 10.6, 14.6), (s * 7.6, 17.6), 0.5, -0.3, 0.34)
    # ---- the great doorway and its hold
    for s in (-1, 1):
        tbox(k.DarkStone, s * 5.85 - 0.75, s * 5.85 + 0.75, -0.7, 0.85, -0.35, 3.0, 0.2)
        bx(k.Oak, s * 5.8 - 0.55, s * 5.8 + 0.55, -0.7, 0.55, 2.8, 12.4)
        beam(k.Oak, (s * 5.5, -0.1, 8.8), (s * 3.6, -0.1, 11.4), 0.7, 0.6, up=(0, 1, 0))
    cbox(k.Oak, (14.6, 1.4, 1.4), at=(0, 0.0, 11.9), c=0.12)
    for x in (-6.2, 6.2):
        bx(k.Iron, x - 0.35, x + 0.35, -0.5, 0.78, 11.1, 12.7)
    for a, b, y0, y1, z0, z1 in ((-5.8, 5.8, -8.6, -8.2, -0.26, 12.0), (-5.8, 5.8, -8.5, -0.6, 11.2, 11.9), (-6.0, -5.5, -8.5, -0.7, -0.27, 11.6), (5.5, 6.0, -8.5, -0.7, -0.27, 11.6)):
        bx(k.Dark, a, b, y0, y1, z0, z1)
    bx(k.Weathered, -5.7, 5.7, -8.4, 0.2, -0.22, 0.35)
    for i in range(3):
        bx(k.Oak, -3.9 + 3.9 * i - 0.25, -3.9 + 3.9 * i + 0.25, -8.3, -0.85, 10.7, 11.4)
    tbox(k.DarkStone, -5.2, 5.2, 0.0, 1.6, -0.25, 0.3, 0.1)
    crate(k, (-3.4, -5.6, 0.35), 2.8, 6)
    crate(k, (-3.2, -5.4, 3.17), 2.2, -12)
    crate(k, (-0.4, -6.4, 0.35), 2.4, 20)
    barrel(k, (3.8, -5.6, 0.35), 1.15, 2.8)
    barrel(k, (2.0, -6.8, 0.35), 1.1, 2.8)
    sack(k, (2.4, -3.8, 0.35), 0.8, 1.4)
    lantern(k, glow, (0, -3.6, 7.4), 1.0, hang=2.2)
    # the leaves, standing open at different angles
    for s, ang in ((-1, 62), (1, 78)):
        with k.at(s * 5.2, 0.55, 0, rot=(0, 0, -s * ang)):
            xa, xb = (0, 5.0) if s < 0 else (-5.0, 0)
            n = 4
            for i in range(n):
                a = xa + (xb - xa) * i / n
                b = xa + (xb - xa) * (i + 1) / n
                bx(k.Weathered if (i + (s > 0)) % 2 else k.Tarred, a + 0.005, b - 0.005, -0.16 + 0.02 * (i % 2), 0.16 - 0.02 * (i % 2), 0.5 + 0.1 * (i == 2), 10.9)
            for face_ in (0, 180):
                with k.at((xa + xb) / 2, 0, 0, rot=(0, 0, face_)):
                    for z in (1.6, 5.7, 9.8):
                        board(k.Oak, (-2.45, z), (2.45, z), 0.7, 0.1, 0.36)
                    board(k.Oak, (-2.0, 2.0), (2.0, 5.3), 0.55, 0.1, 0.32)
                    board(k.Oak, (-2.0, 6.1), (2.0, 9.4), 0.55, 0.1, 0.32)
            for z in (1.6, 9.8):
                bx(k.Iron, min(-s * -0.2, -s * 3.4), max(-s * -0.2, -s * 3.4), 0.2, 0.46, z - 0.16, z + 0.16)
                bx(k.Iron, min(-s * -0.2, -s * 3.4), max(-s * -0.2, -s * 3.4), -0.46, -0.2, z - 0.16, z + 0.16)
            torus(k.Iron, 0.42, 0.09, at=(-s * 4.4, 0.34, 4.6), rot=(90, 0, 0), seg=8)
    # ---- the loading door in the gable, open, with a crate on the sill
    bx(k.Dark, -2.5, 2.5, -0.5, 0.06, 15.2, 21.0)
    casing(k.Oak, 0, 15.4, 4.8, 5.4, -0.2, 0.62, 0.1, 0.35)
    bx(k.Oak, -2.9, 2.9, 0.0, 1.8, 14.9, 15.4)
    for s in (-1, 1):
        k.Oak.poly_yz([(0.3, 13.2), (0.6, 13.2), (1.7, 14.6), (1.7, 15.0), (0.3, 15.0)], 0.45, x=s * 2.2)
        with k.at(s * 2.75, 0.66, 0, rot=(0, 0, s * 14)):  # shutters folded back
            a, b = (0, 2.3) if s > 0 else (-2.3, 0)
            bx(k.Teal, a, b, 0, 0.24, 15.5, 20.7)
            for z in (16.2, 18.2, 20.1):
                board(k.Oak, (a + 0.05, z), (b - 0.05, z), 0.45, 0.14, 0.4)
    crate(k, (0.7, 0.9, 15.42), 1.5, 10)
    sack(k, (-1.2, 0.9, 15.42), 0.6, 1.1)
    # ---- the hoist
    beam(k.Oak, (0, -2.0, 24.6), (0, 5.4, 24.6), 0.9, 1.0)
    beam(k.Oak, (0, 0.3, 22.4), (0, 3.4, 24.3), 0.6, 0.6, up=(1, 0, 0))
    bx(k.Iron, -0.55, 0.55, 4.3, 4.6, 24.0, 25.2)
    bx(k.Iron, -0.16, 0.16, 4.2, 4.7, 23.2, 24.2)
    lathe(k.Oak, [(0.7, -0.18), (0.5, 0.0), (0.7, 0.18)], at=(0, 4.45, 22.9), rot=(0, 90, 0), seg=10)
    k.Rope.tube([(0, 5.1, 22.9), (0, 5.1, 14.6)], [0.12, 0.12], sides=5)
    k.Rope.tube([(0, 3.8, 22.9), (0, 2.4, 19.0), (0, 0.4, 17.2)], [0.1] * 3, sides=4)
    with k.at(0, 5.1, 13.4):  # the hook, and a netful of crates under it
        k.Iron.tube([(0, 0, 1.4), (0, 0, 0.7), (0.4, 0, 0.3), (0.1, 0, -0.25), (-0.5, 0, 0.1)], [0.16, 0.16, 0.16, 0.14, 0.06], sides=5)
        crate(k, (-0.5, -0.2, -3.9), 1.6, 14)
        crate(k, (0.8, 0.3, -3.9), 1.3, -20)
        crate(k, (0.1, 0, -2.28), 1.2, 35)
        for i in range(6):
            a = i / 6 * TAU + 0.3
            k.Rope.tube([(0, 0, 0.0), (math.cos(a) * 1.5, math.sin(a) * 1.1, -2.2), (math.cos(a) * 1.7, math.sin(a) * 1.2, -3.6), (math.cos(a) * 0.9, math.sin(a) * 0.7, -4.1)], [0.08] * 4, sides=3)
        torus(k.Rope, 1.72, 0.09, at=(0, 0, -3.4), seg=10, sides=3, squash=(1, 0.72))
        torus(k.Rope, 1.2, 0.08, at=(0, 0, -1.8), seg=10, sides=3, squash=(1, 0.72))
    # ---- the painted number
    with k.at(9.6, 0.0, 8.6):
        slab(k.Weathered, rect(-2.1, 2.1, -2.3, 2.3), 0.0, 0.46, 0.06)
        board(k.Cream, (-1.2, 1.5), (1.15, 1.5), 0.6, 0.3, 0.56, 0.02)
        board(k.Cream, (-1.0, 1.4), (0.35, -1.75), 0.6, 0.3, 0.54, 0.02)
        for x in (-1.8, 1.8):
            for z in (-2.0, 2.0):
                k.Iron.ball(0.13, at=(x, 0.46, z))
    # ---- the roof
    prof = curve([(14.9, 13.2), (13.2, 14.6), (0, 28.4)], 8)
    y0, y1 = -34.4, 1.9
    for rot in (-90, 90):
        with k.at(0, 0, 0, rot=(0, 0, rot)):
            a, b = (-y1, -y0) if rot < 0 else (y0, y1)
            skip = [(10.0, 13.5, 4, 5)] if rot < 0 else []
            tiles(k, a, b, prof, rng, tones, tile=2.5, t=0.36, shape="slate", under=k.Oak, under_t=0.45, slip=0.04, skip=skip)
            for x in (a + 0.05, b - 0.05):
                barge(k.Oak, [(p[0] + (0.12 if i == 0 else 0), p[1]) for i, p in enumerate(prof)], x, 0.4, 0.18, 1.1)
            for i in range(7):
                x = a + 3.6 + (b - a - 7.2) * i / 6
                beam(k.Oak, (x, 13.2, 14.0), (x, 14.7, 12.6), 0.45, 0.5)
    ridge(k.SlateDark, (0, y1 + 0.1, 28.5), (0, y0 - 0.1, 28.5), 0.6)
    # a seagull's nest on the ridge, and its neighbour
    with k.at(0.3, -7.0, 29.0):
        torus(k.Rope, 0.95, 0.3, seg=8, at=(0, 0, 0.15))
        torus(k.Rope, 0.8, 0.22, seg=7, at=(0.05, 0.05, 0.4))
        for i in range(6):
            a = i * 1.1
            beam(k.Oak, (math.cos(a) * 0.5, math.sin(a) * 0.5, 0.2), (math.cos(a + 0.7) * 1.5, math.sin(a + 0.7) * 1.5, 0.35), 0.12)
        _gull(k, (0, 0, 0.3), -60)
    _gull(k, (0, 4.9, 25.1), 20, 0.9)
    # ---- the quayside: barrels, pallets, a net and floats on the wall, rope
    barrel(k, (12.0, 2.4, 0))
    barrel(k, (9.4, 2.2, 0), 1.0, 2.5)
    barrel(k, (10.7, 2.5, 2.75), 0.95, 2.4)
    for i in range(3):  # pallets
        z = 0.55 * i
        with k.at(-11.0, 2.0, z, rot=(0, 0, 4 * i - 3)):
            for x in (-1.5, 0, 1.5):
                bx(k.Oak, x - 0.16, x + 0.16, -1.3, 1.3, 0.0, 0.32)
            for j in range(4):
                bx(k.Weathered, -1.8, 1.8, -1.25 + 0.66 * j, -0.75 + 0.66 * j, 0.3, 0.5)
    sack(k, (-11.4, 1.9, 1.62), 0.75, 1.3)
    sack(k, (-10.2, 2.1, 1.62), 0.7, 1.2, 50)
    for q in range(3):
        torus(k.Rope, 0.8 - 0.1 * q, 0.17, at=(-8.0, 1.9, 0.18 + 0.3 * q), seg=9)
    with face(k, "right", W, -D, 0):  # a net drying on the wall
        net = k.add("Net", "Fabric", (74, 104, 92))
        ys = 0.95
        for i in range(8):
            x = -8.0 + 1.15 * i
            net.tube([(x, ys, 10.8 - 0.5 * math.sin(i / 7 * math.pi)), (x + 0.2, ys + 0.15, 7.5), (x - 0.1, ys + 0.3, 4.9 + 0.3 * (i % 2))], [0.09] * 3, sides=3)
        for j in range(4):
            z = 10.2 - 1.6 * j
            net.tube([(-8.1, ys + 0.05 * j, z), (-4.0, ys + 0.1 + 0.05 * j, z - 0.6), (0.2, ys + 0.05 * j, z)], [0.09] * 3, sides=3)
        for i, x in enumerate((-8.0, -5.7, -3.4, -1.1)):
            (k.Red if i % 2 else k.Yellow).ball(0.42, at=(x, ys + 0.1, 10.9 - 0.3 * (i in (1, 2))))
        bx(k.Oak, -8.6, 0.8, 0.4, 0.8, 11.1, 11.5)
        crate(k, (6.4, 2.0, 0), 2.6, -6)
        crate(k, (9.4, 1.8, 0), 2.2, 10)
        crate(k, (7.4, 1.8, 2.62), 1.8, 22)
    with face(k, "left", W, -D, 0):
        barrel(k, (-4.0, 1.9, 0))
        # oars and an anchor against the wall
        for i, x in enumerate((4.4, 5.6)):
            beam(k.Honey, (x, 1.6, 0), (x + 0.9, 0.7, 8.2), 0.24)
            k.Honey.loft([[(x + 0.6, 0.86, 6.4), (x + 1.0, 0.86, 6.4), (x + 1.0, 0.74, 6.4), (x + 0.6, 0.74, 6.4)], [(x + 0.6, 0.66, 8.6), (x + 1.3, 0.66, 8.6), (x + 1.3, 0.54, 8.6), (x + 0.6, 0.54, 8.6)]])
        with k.at(10.2, 1.2, 0.2, rot=(-12, 0, 0)):
            bx(k.Iron, -0.2, 0.2, -0.2, 0.2, 0, 4.6)
            bx(k.Oak, -1.4, 1.4, -0.22, 0.22, 3.6, 4.0)
            torus(k.Iron, 0.4, 0.12, at=(0, 0, 4.9), rot=(90, 0, 0), seg=8)
            sweep(k.Iron, arc(0, 1.9, 1.9, 200, 340, 6), bar(-0.22, 0.22, -0.2, 0.2))
            for s in (-1, 1):
                slab(k.Iron, [(s * 1.5, 1.2), (s * 2.3, 1.0), (s * 1.95, 2.0)], -0.3, 0.3)
    return k.pieces()


# =============================================================================== the dungeon portal

P_Y = 2.0  # the arch's middle plane
P_Z = 10.4  # the centre of its ring
P_IN, P_OUT = 7.6, 11.0
P_A0 = -24.0  # the ring runs from here (degrees) over the top to 180 - here; the legs go down from it
P_TOP = 1.6  # the dais

PORTAL_POINTS = {"Door": (0, 2.0, 5.0)}
PORTAL_COLLIDERS = [
    solid_box(6.6, 13.4, -1.2, 5.2, 0, 8.0),
    solid_box(-13.4, -6.6, -1.2, 5.2, 0, 8.0),
    solid_box(7.4, 11.6, -0.2, 4.2, 8.0, 14.0),
    solid_box(-11.6, -7.4, -0.2, 4.2, 8.0, 14.0),
    solid_box(-7.4, 7.4, -0.2, 4.2, 17.0, 28.0),
    solid_box(10.4, 12.8, 8.7, 11.1, 0, 5.6),  # braziers
    solid_box(-12.8, -10.4, 8.7, 11.1, 0, 5.6),
    solid_box(10.4, 12.8, -11.1, -8.7, 0, 5.6),
    solid_box(-12.8, -10.4, -11.1, -8.7, 0, 5.6),
    solid_box(-15.0, -12.2, 4.2, 7.0, 1.6, 3.6),  # the fallen block
]


def _ring_block(piece, r0, r1, a0, a1, z0, z1, c=0.1, n=2, cx=0.0, cy=0.0):
    """One stone of a paved ring: radii r0..r1, angles in degrees, lying from z0 to z1."""
    pts = [(cx + math.cos(math.radians(a0 + (a1 - a0) * i / n)) * r1, cy + math.sin(math.radians(a0 + (a1 - a0) * i / n)) * r1) for i in range(n + 1)]
    pts += [(cx + math.cos(math.radians(a1 + (a0 - a1) * i / n)) * r0, cy + math.sin(math.radians(a1 + (a0 - a1) * i / n)) * r0) for i in range(n + 1)]
    return plate(piece, pts, z0, z1, c)


RUNES = (
    (((-0.3, -0.7), (-0.3, 0.7)), ((-0.3, 0.7), (0.4, 0.2)), ((-0.3, 0.1), (0.4, -0.5))),
    (((0.0, -0.7), (0.0, 0.7)), ((0.0, 0.3), (0.45, 0.7)), ((0.0, 0.3), (-0.45, 0.7))),
    (((-0.4, -0.6), (0.4, 0.6)), ((0.4, -0.6), (-0.4, 0.6))),
    (((-0.35, -0.7), (-0.35, 0.6)), ((0.35, -0.7), (0.35, 0.6)), ((-0.35, 0.4), (0.35, -0.1))),
    (((0.0, -0.7), (0.0, 0.7)), ((0.0, 0.1), (0.45, -0.35)), ((0.0, 0.1), (-0.45, -0.35))),
    (((-0.4, 0.0), (0.0, 0.6)), ((0.0, 0.6), (0.4, 0.0)), ((0.4, 0.0), (0.0, -0.6)), ((0.0, -0.6), (-0.4, 0.0))),
)


def _rune(piece, i, s, y0, y1, w=0.17):
    for a, b in RUNES[i % len(RUNES)]:
        board(piece, (a[0] * s, a[1] * s), (b[0] * s, b[1] * s), w * s, y0, y1, 0.02)


def _flame(outer, core, at, s=1.0, seg=6):
    """A twisting flame with two licks and a paler heart."""
    x0, y0, z0 = at
    rs = ((0.3, 0.0), (0.62, 0.3), (0.5, 0.75), (0.28, 1.2))

    def drop(p, k, h, dx, dz, lean):
        rings = [[(x0 + (dx + lean * z * z + math.cos(j / seg * TAU + z * 0.9) * r * k) * s, y0 + math.sin(j / seg * TAU + z * 0.9) * r * k * s, z0 + (dz + z * h) * s) for j in range(seg)] for r, z in rs]
        p.loft(rings, tip=(x0 + (dx + lean * 3.4) * s, y0, z0 + (dz + 1.85 * h) * s))

    drop(outer, 1.0, 1.0, 0.0, 0.0, 0.06)
    drop(outer, 0.42, 0.62, 0.5, 0.25, 0.14)
    drop(outer, 0.42, 0.55, -0.48, 0.2, -0.16)
    drop(core, 0.5, 0.62, 0.0, 0.25, 0.0)


def _brazier(k, flames, core, x, y, turn):
    with k.at(x, y, P_TOP, rot=(0, 0, turn)):
        band(k.Shade, -0.9, 0.9, -0.9, 0.9, [(0.3, -0.2), (0.3, 0.35), (0.1, 0.55), (0.0, 0.7), (-0.2, 1.5)])
        for i in range(3):
            a = i / 3 * TAU + 0.5
            k.Iron.tube([(math.cos(a) * 0.42, math.sin(a) * 0.42, 1.2), (math.cos(a) * 0.35, math.sin(a) * 0.35, 2.0), (math.cos(a) * 0.95, math.sin(a) * 0.95, 2.9)], [0.14, 0.12, 0.14], sides=4)
        lathe(k.Iron, [(0.5, 2.3), (1.05, 2.75), (1.25, 3.2), (1.3, 3.35), (1.0, 3.3)], seg=9)
        torus(k.Brass, 1.26, 0.12, at=(0, 0, 3.3), seg=9)
        for i in range(5):
            a = i / 5 * TAU
            k.Dark.ball(0.4, at=(math.cos(a) * 0.6, math.sin(a) * 0.6, 3.35), squash=(1, 1, 0.7))
        _flame(flames, core, (0, 0, 3.35), 1.0)


def _monster(k, rng, runes):
    """The keystone: a watch-tower with a monster's face, on elevation (its face at y = 2.6)."""
    body = [(-3.2, 19.2), (3.2, 19.2), (3.9, 22.0), (3.6, 25.4), (-3.6, 25.4), (-3.9, 22.0)]
    slab(k.Shade, body, -2.6, 2.6, 0.2)
    for f in (0, 180):
        with k.at(rot=(0, 0, f)):
            # brow, cheeks, nose
            k.Limestone.loft([[(x, 2.2, z) for x, z in ((-3.5, 23.4), (0, 22.5), (3.5, 23.4), (3.4, 24.6), (0, 23.6), (-3.4, 24.6))], [(x * 0.94, 3.7, z) for x, z in ((-3.4, 23.7), (0, 22.8), (3.4, 23.7), (3.3, 24.3), (0, 23.3), (-3.3, 24.3))]])
            k.Limestone.loft([[(x, 2.3, z) for x, z in ((-0.95, 20.9), (0.95, 20.9), (0.55, 23.2), (-0.55, 23.2))], [(x, 3.6, z) for x, z in ((-0.75, 21.0), (0.75, 21.0), (0.3, 23.0), (-0.3, 23.0))]])
            for s in (-1, 1):
                chip(k.Dark, [(s * 0.9, 22.0), (s * 2.9, 22.5), (s * 2.7, 23.5), (s * 1.2, 22.9)], 2.2, 2.68, 0.04)
                chip(runes, [(s * 1.3, 22.25), (s * 2.5, 22.6), (s * 2.35, 23.1), (s * 1.5, 22.75)], 2.4, 2.86, 0.08)
                k.Limestone.loft([[(s * x, 2.3, z) for x, z in ((2.2, 20.0), (3.6, 21.0), (3.5, 22.2), (2.0, 21.6))], [(s * x, 3.3, z) for x, z in ((2.4, 20.5), (3.2, 21.1), (3.1, 21.8), (2.3, 21.4))]])
                chip(k.Dark, [(s * 0.2, 21.1), (s * 0.55, 21.15), (s * 0.4, 21.5)], 3.2, 3.68, 0.02)
            # the mouth over the arch, with its fangs
            chip(k.Dark, [(-2.4, 19.0), (2.4, 19.0), (2.7, 20.3), (0, 20.75), (-2.7, 20.3)], 2.3, 2.74, 0.04)
            for x, h, w in ((-2.1, 1.5, 0.42), (-1.15, 0.9, 0.36), (0.0, 0.7, 0.34), (1.15, 0.9, 0.36), (2.1, 1.5, 0.42)):
                k.White.loft([[(x - w, 2.5, 20.55), (x + w, 2.5, 20.55), (x + w * 0.8, 3.15, 20.55), (x - w * 0.8, 3.15, 20.55)]], tip=(x, 2.95, 20.55 - h))
            sweep(k.Limestone, [(2.9, 19.4), (2.8, 20.4), (0, 21.0), (-2.8, 20.4), (-2.9, 19.4)], bar(-0.25, 0.25, 2.4, 3.2, 0.06))
    for s in (-1, 1):  # horns
        k.Limestone.tube([(s * 3.2, 0.4, 24.2), (s * 4.9, 0.6, 24.6), (s * 6.2, 0.8, 25.8), (s * 6.5, 1.2, 27.4), (s * 5.8, 1.6, 28.6)], [1.0, 0.9, 0.7, 0.45, 0.08], sides=6)
        for a, b, t0, t1, r in (((3.2, 0.4, 24.2), (4.9, 0.6, 24.6), 0.5, 0.68, 1.08), ((4.9, 0.6, 24.6), (6.2, 0.8, 25.8), 0.3, 0.46, 0.97)):
            a, b = Vector((s * a[0], a[1], a[2])), Vector((s * b[0], b[1], b[2]))
            k.Brass.tube([tuple(a.lerp(b, t0)), tuple(a.lerp(b, t1))], [r, r * 0.97], sides=7)
        # ears like little pinnacles
        k.Shade.loft([[(s * 3.4, -1.0, 21.6), (s * 3.4, 1.0, 21.6), (s * 3.4, 1.0, 23.2), (s * 3.4, -1.0, 23.2)]], tip=(s * 5.6, 0.0, 22.9))
    # the tower's head: a corbelled parapet with battlements
    band(k.Limestone, -3.4, 3.4, -2.4, 2.4, [(-0.1, 25.0), (0.55, 25.7), (0.55, 26.3), (0.3, 26.4)])
    for x in (-3.2, 0.0, 3.2):
        for y in (-2.3, 2.3):
            cbox(k.Limestone if (x, y) != (3.2, 2.3) else k.Shade, (1.5, 1.1, 1.5 if (x, y) != (3.2, 2.3) else 0.8), at=(x, y, 27.0 if (x, y) != (3.2, 2.3) else 26.65), c=0.12)
    for x in (-3.3, 3.3):
        cbox(k.Limestone, (1.1, 1.3, 1.5), at=(x, 0, 27.0), c=0.12)
    bx(k.DarkStone, -2.9, 2.9, -1.9, 1.9, 25.9, 26.46)
    lathe(k.Brass, [(0.9, 26.3), (0.6, 26.7), (0.35, 27.2), (0.75, 27.7)], seg=8)
    runes.ball(0.62, at=(0, 0, 28.2))


def hub_portal():
    """The dungeon portal: a round stepped dais and, on it, a ruined stone arch that the town keeps
    in repair, with a monster-faced tower for a keystone and a violet swirl inside."""
    rng = rng_for("HubPortal")
    k = Kit()
    runes = k.add("Runes", "Neon", (176, 120, 255))
    swirl = k.add("Swirl", "Neon", (138, 84, 240), transparency=0.25, light={"range": 26, "brightness": 1.0})
    arms = k.add("SwirlArms", "Neon", (206, 170, 255))
    flames = k.add("Flames", "Neon", (96, 190, 255), light={"range": 30, "brightness": 0.8})
    core = k.add("FlameCore", "Neon", (206, 240, 255))
    # ---- the dais
    lathe(k.DarkStone, [(18.7, -0.3), (18.7, 0.62)], seg=28)
    n = 24
    for i in range(n):  # the lower step
        a = 360 * i / n
        p = k.Shade if rng.random() < 0.35 else k.Limestone
        _ring_block(p, 15.6, 19.0 + rng.uniform(-0.04, 0.04), a + 0.35, a + 360 / n - 0.35, -0.2, 0.9 + rng.choice((-0.03, 0.0, 0.0)), 0.16)
    lathe(k.DarkStone, [(16.2, 0.5), (16.2, 1.44)], seg=28)
    n = 20
    for i in range(n):  # the upper rim, with a boss and a stud on each stone
        a = 360 * (i + 0.5) / n
        p = k.Limestone if i % 4 else k.Shade
        _ring_block(p, 14.2, 16.5 + rng.uniform(-0.03, 0.03), a + 0.4, a + 360 / n - 0.4, 0.7, P_TOP + (0.0 if i % 3 else -0.025), 0.14)
        with k.at(0, 0, 0, rot=(0, 0, a + 180 / n - 90)):
            chip(k.Shade, rect(-1.5, 1.5, 0.96, 1.36), 16.2, 16.62, 0.12)
            lathe(k.Brass, [(0.2, 0.0), (0.13, 0.16)], at=(0, 16.55, 1.16), rot=(-90, 0, 0), seg=6)
    # the pavement inside: a gold ring, a ring of runes, two rings of flags and a star
    lathe(k.Flags, [(14.3, 1.0), (14.3, 1.5)], seg=28)
    pts = lambda r, seg=40: [(math.cos(i / seg * TAU) * r, math.sin(i / seg * TAU) * r) for i in range(seg)]
    for r0, r1 in ((13.75, 14.05), (11.35, 11.6)):
        k.Brass.hoop([[(x, y, z) for x, y in pts(r)] for r, z in ((r1, 1.2), (r1, P_TOP + 0.04), (r0, P_TOP + 0.04), (r0, 1.2))])
    n = 20
    for i in range(n):
        a = 360 * i / n
        _ring_block(k.Shade if i % 2 else k.Flags, 11.62, 13.72, a + 0.3, a + 360 / n - 0.3, 1.2, P_TOP + 0.0, 0.05)
        ax, ay = math.cos(math.radians(a + 9)) * 12.7, math.sin(math.radians(a + 9)) * 12.7
        if not (abs(ax) > 5.8 and -2.4 < ay < 6.4):
            with k.at(ax, ay, P_TOP, rot=(0, 0, a + 9 - 90)):
                with k.at(0, 0, 0, rot=(-90, 0, 0)):
                    with k.at(0, 0, 0, s=(1, -1, 1)):
                        _rune(runes, i, 0.95, -0.2, 0.05, 0.22)
    for r0, r1, n in ((7.4, 11.3, 14), (3.7, 7.36, 10)):
        for i in range(n):
            a = 360 * (i + (0.5 if r0 > 5 else 0)) / n
            p = getattr(k, rng.choice(("Limestone", "Limestone", "Shade", "Flags")))
            _ring_block(p, r0 + 0.05, r1 - 0.03, a + 0.5, a + 360 / n - 0.5, 1.2, P_TOP + rng.choice((-0.035, 0.0, 0.0)), 0.08)
    plate(k.Shade, pts(3.6, 20), 1.2, P_TOP - 0.02, 0.1)
    plate(k.Brass, [(math.sin(i * math.pi / 8) * (3.2 if i % 2 == 0 else 1.3), math.cos(i * math.pi / 8) * (3.2 if i % 2 == 0 else 1.3)) for i in range(16)], 1.3, P_TOP + 0.04, 0.06)
    # ---- the arch's ring of carved stones
    with k.at(0, P_Y, 0):
        n = 13
        span = 180 - 2 * P_A0
        for i in range(n):
            a0, a1 = P_A0 + span * i / n, P_A0 + span * (i + 1) / n
            p = k.Shade if i in (1, 4, 10) else k.Limestone
            grow = rng.uniform(-0.12, 0.2)
            o = P_OUT + grow - (0.35 if i == 10 else 0.0)  # one stone has lost its corner
            outline = [(math.cos(math.radians(a)) * r, P_Z + math.sin(math.radians(a)) * r) for a, r in ((a0 + 0.5, P_IN), (a0 + 0.4, o), ((a0 + a1) / 2, o + 0.06), (a1 - 0.4, P_OUT + grow), (a1 - 0.5, P_IN), ((a0 + a1) / 2, P_IN + 0.02))]
            p.loft([[(x, y, z) for x, z in (outline if abs(y) < 1.7 else inset(outline, 0.2))] for y in (-1.95, -1.7, 1.7, 1.95)])
            mid = math.radians((a0 + a1) / 2)
            if i in (1, 2, 3, 4, 8, 9, 10, 11):
                for f in (0, 180):
                    with k.at(0, 0, 0, rot=(0, 0, f)):
                        cx, cz = math.cos(mid) * 9.6 * (1 if f == 0 else -1), P_Z + math.sin(mid) * 9.6
                        with k.at(cx, 0, cz, rot=(0, -math.degrees(mid) + 90 if f == 0 else math.degrees(mid) - 90, 0)):
                            chip(k.DarkStone, rect(-0.95, 0.95, -0.85, 0.85), 1.8, 2.02, 0.08)
                            casing(k.Limestone, 0, -0.85, 1.9, 1.7, 1.8, 2.14, 0.0, 0.2)
                            _rune(runes, i, 0.95, 1.9, 2.12, 0.22)
        # mortar behind the joints
        sweep(k.DarkStone, arc(0, P_Z, 9.0, P_A0 + 2, 178 - P_A0, 22), [(-1.2, -1.5), (1.2, -1.5), (1.2, 1.5), (-1.2, 1.5)])
        # gold inlay: a band round the inside and one outside the runes, on both faces
        for f in (-1, 1):
            for r0, r1, y in ((7.55, 8.0, 2.12), (8.16, 8.34, 2.06)):
                path = arc(0, P_Z, (r0 + r1) / 2, P_A0 + 1.2, 178.8 - P_A0, 24)
                w = (r1 - r0) / 2
                prof = [(-w, f * 1.6), (w, f * 1.6), (w, f * y), (-w, f * y)]
                sweep(k.Brass, path, prof if f > 0 else prof[::-1])
        # ---- the legs
        for s in (-1, 1):
            inner = math.cos(math.radians(P_A0)) * P_IN
            z_top = P_Z + math.sin(math.radians(P_A0)) * P_IN
            rows = [(P_TOP - 0.3, 3.6, 11.9, 2.7), (3.6, 5.5, 11.2, 2.3), (5.5, z_top + 0.9, 10.7, 2.02)]
            for j, (z0, z1, ox, d) in enumerate(rows):
                p = (k.DarkStone, k.Limestone, k.Shade)[j]
                a, b = sorted((s * (inner - (0.35 if j == 0 else 0.0)), s * (ox + rng.uniform(-0.1, 0.1))))
                cbox(p, (b - a, d * 2, z1 - z0 - 0.06), at=((a + b) / 2, 0, (z0 + z1) / 2), c=0.18, rot=(0, 0, rng.uniform(-0.8, 0.8)))
            for f in (-1, 1):
                a, b = sorted((s * (inner + 0.05), s * (inner + 0.5)))
                bx(k.Brass, a, b, min(f * 1.6, f * 2.46), max(f * 1.6, f * 2.46), 3.7, z_top + 0.14)
            # the outer buttress: whole on one side, broken on the other
            tall = 10.6 if s > 0 else 7.2
            zz, j = P_TOP - 0.2, 0
            while zz < tall:
                h = rng.uniform(1.7, 2.3)
                w = 1.45 - 0.07 * j
                cbox((k.Shade, k.Limestone, k.Limestone)[j % 3], (w * 2, 3.8 - 0.25 * j, h - 0.06), at=(s * (12.3 - 0.12 * j) + rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), zz + h / 2), c=0.16, rot=(0, 0, rng.uniform(-3, 3)))
                zz += h
                j += 1
            if s > 0:  # a pinnacle on the whole one
                band(k.Limestone, 11.0, 12.8, -1.0, 1.0, [(0.3, zz - 0.1), (0.3, zz + 0.5), (0.0, zz + 0.7)])
                k.Shade.loft([[(11.0, -0.95, zz + 0.6), (12.8, -0.95, zz + 0.6), (12.8, 0.95, zz + 0.6), (11.0, 0.95, zz + 0.6)]], tip=(11.9, 0, zz + 4.2))
                k.Brass.ball(0.42, at=(11.9, 0, zz + 4.2))
                for z in (5.0, 8.2):  # iron cramps holding the old stones together
                    for f in (-1, 1):
                        bx(k.Iron, 10.4, 13.6, f * 1.75 - 0.16, f * 1.75 + 0.16, z, z + 0.5)
            else:
                cbox(k.Limestone, (1.7, 2.0, 0.9), at=(-12.1, 0.3, zz + 0.2), c=0.16, rot=(6, 16, 20))
                for x, y, zs in ((-12.6, 0.8, zz + 0.4), (-11.6, -0.6, zz + 0.2)):
                    k.LeafDark.ball(0.7, at=(x, y, zs), squash=(1.2, 1, 0.5))
            # a ring for the chain
            torus(k.Iron, 0.6, 0.14, at=(s * 10.9, 2.35, 6.3), rot=(90, 0, 0), seg=8)
        _monster(k, rng, runes)
        # ---- chains from the tower down to the legs
        for s in (-1, 1):
            a, b = Vector((s * 5.2, 1.7, 24.4)), Vector((s * 10.9, 2.5, 6.6))
            last = None
            for i in range(9):
                t = i / 8
                p = a.lerp(b, t) + Vector((s * 2.9 * math.sin(math.pi * t), 1.2 * math.sin(math.pi * t), -1.4 * math.sin(math.pi * t)))
                if last is not None:
                    chain(k.Iron, tuple(last), tuple(p), 0.54, 0.13, seg=5)
                last = p
            # a short one with a hooked lantern-gem under the ring
            chain(k.Iron, (s * 6.4, 2.2, 16.2), (s * 6.4, 2.2, 13.4), 0.3, 0.08, seg=5)
            gem(k.Violet, (s * 6.4, 2.2, 12.1), 0.62, seg=6)
            lathe(k.Brass, [(0.5, 12.85), (0.3, 13.2), (0.12, 13.5)], at=(s * 6.4, 2.2, 0), seg=6)
        # ---- the swirl
        seg = 22
        edge = [(math.cos(math.radians(a)) * (P_IN + 0.2), P_Z + math.sin(math.radians(a)) * (P_IN + 0.2)) for a in [P_A0 + span * i / seg for i in range(seg + 1)]]
        edge = [(math.cos(math.radians(P_A0)) * (P_IN + 0.2), P_TOP - 0.2)] + edge + [(-math.cos(math.radians(P_A0)) * (P_IN + 0.2), P_TOP - 0.2)]
        swirl.loft([[(x, -0.2, z) for x, z in edge], [(x, 0.2, z) for x, z in edge]])
        for f in (-1, 1):
            for i in range(5):
                a0 = i / 5 * TAU
                inner_pts, outer_pts = [], []
                steps = 11
                for j in range(steps + 1):
                    t = j / steps
                    r = 0.5 + 6.5 * t**0.85
                    ang = a0 + 3.7 * t
                    w = (0.1 + 0.8 * math.sin(math.pi * min(1.0, t * 1.02)) ** 0.8) * (0.55 + 0.45 * t)
                    cx, cz = math.cos(ang) * r, math.sin(ang) * r * 0.98
                    nx, nz = math.cos(ang), math.sin(ang)
                    inner_pts.append((cx - nx * w / 2, cz - nz * w / 2))
                    outer_pts.append((cx + nx * w / 2, cz + nz * w / 2))
                zc = P_Z - 0.6
                rings = []
                for (ix, iz), (ox, oz) in zip(inner_pts, outer_pts):
                    rings.append([(ix, f * 0.16, zc + iz), (ox, f * 0.16, zc + oz), ((ix + ox) / 2, f * (0.3 + 0.16 * (i % 2)), zc + (iz + oz) / 2)])
                arms.loft(rings)
            lathe(arms, [(0.95, 0.1), (0.5, 0.42)], at=(0, 0, P_Z - 0.6), rot=(-90 * f, 0, 0), seg=10, tip=0.6)
        # ---- moss, ivy and flowers; a fallen stone
        for ang, y, r in ((133, 0.3, 1.5), (52, -0.6, 1.3), (160, 0.9, 1.1), (27, 0.6, 1.0)):  # moss on the stones' backs
            a = math.radians(ang)
            x, z = math.cos(a) * (P_OUT + 0.02), P_Z + math.sin(a) * (P_OUT + 0.02)
            k.Leaf.ball(r, at=(x, y, z), squash=(1.0, 0.95, 0.24), rot=(0, 90 - ang, 0))
            k.LeafDark.ball(r * 0.6, at=(x * 0.98, y + 1.45, z - 0.2), squash=(0.9, 0.5, 0.9))
        ivy(k, [(-11.6, 2.5, 1.7), (-10.9, 2.35, 5.0), (-10.2, 2.1, 8.5), (-10.4, 2.0, 12.0), (-9.2, 2.0, 15.6)], rng, 54, 1.1, size=(0.6, 1.05), off=0.12)
        ivy(k, [(10.6, 2.45, 1.7), (11.0, 2.4, 4.2), (10.2, 2.1, 7.6)], rng, 24, 0.9, size=(0.55, 0.95), off=0.12)
        ivy(k, [(9.2, -2.5, 1.7), (9.6, -2.3, 5.0), (9.6, -2.05, 9.5), (8.4, -2.0, 13.4)], rng, 34, 1.1, size=(0.6, 1.0), normal=(0, -1, 0), off=0.12)
    cbox(k.Limestone, (2.5, 2.1, 1.8), at=(-13.6, 5.6, P_TOP + 0.75), c=0.2, rot=(6, 8, 24))
    for x, y, r in ((-13.0, 6.6, 0.5), (-14.6, 4.6, 0.55), (-12.5, 5.0, 0.36)):
        k.LeafDark.ball(r, at=(x, y, P_TOP + 0.15), squash=(1.2, 1, 0.6))
    for i, (x, y) in enumerate(((-12.6, 6.5), (-12.9, 7.1), (-13.6, 7.2), (12.9, 5.8), (13.5, 5.3), (12.4, 6.4))):
        k.Leaf.ball(0.45, at=(x, y, P_TOP + 0.2), squash=(1, 1, 0.8))
        for q in range(3):
            blossom(getattr(k, ("Pink", "White", "Yellow")[(i + q) % 3]), (x + 0.25 * math.cos(q * 2.1 + i), y + 0.25 * math.sin(q * 2.1 + i), P_TOP + 0.5), 0.22)
    for x, y, h in ((8.3, 6.0, 1.0), (8.9, 6.3, 0.7), (9.3, 5.8, 1.3), (-8.6, 6.0, 0.9), (-9.2, 6.2, 1.3), (-8.0, 6.3, 0.6)):  # candles left by the townsfolk
        lathe(k.Cream, [(0.28, 0), (0.22, 0.08), (0.2, h)], at=(x, y, P_TOP - 0.02), seg=6)
        lathe(core, [(0.05, 0), (0.12, 0.16)], at=(x, y, P_TOP + h - 0.02), seg=5, tip=0.5)
    # ---- braziers on the rim
    for sx in (-1, 1):
        for sy in (-1, 1):
            _brazier(k, flames, core, sx * 11.6, sy * 9.9, 45)
    return k.pieces()


MODELS = {
    "HubShop": hub_shop,
    "HubForge": hub_forge,
    "HubAppraiser": hub_appraiser,
    "HubHouseBaker": _house("Baker"),
    "HubHouseCobbler": _house("Cobbler"),
    "HubHouseFlorist": _house("Florist"),
    "HubWarehouse": hub_warehouse,
    "HubPortal": hub_portal,
}
COLLIDERS = {
    "HubShop": SHOP_COLLIDERS,
    "HubForge": FORGE_COLLIDERS,
    "HubAppraiser": APPRAISER_COLLIDERS,
    "HubHouseBaker": HOUSE_COLLIDERS,
    "HubHouseCobbler": HOUSE_COLLIDERS,
    "HubHouseFlorist": HOUSE_COLLIDERS,
    "HubWarehouse": WAREHOUSE_COLLIDERS,
    "HubPortal": PORTAL_COLLIDERS,
}
POINTS = {
    "HubShop": SHOP_POINTS,
    "HubForge": FORGE_POINTS,
    "HubAppraiser": APPRAISER_POINTS,
    "HubPortal": PORTAL_POINTS,
}
