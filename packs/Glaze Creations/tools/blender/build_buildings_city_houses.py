"""Houses for the royal capital (T-123): 12 outskirts rowhouses and 12 wealthy-quarter townhouses.

  blender --background --factory-startup --python tools/blender/build_buildings_city_houses.py -- [--preview <folder>] [--only A,B]

Writes art/Buildings/BuildingsCityHouses.blend/.fbx and src/server/Modules/AssetManifests/BuildingsCityHouses.luau.

Every house is closed (Enterable = false): shut doors, and windows with curtains or shutters over dark glass. The
origin is the centre of the footprint on the ground and the front door faces +Y. The +-X sides are plain party walls
with nothing sticking out past x = +-w/2, so the houses can stand side by side in rows. Corner buildings (Outer B, G,
K and Inner B) dress their +X side as well and overhang it a little. Steps, awnings, signs, balconies and eaves may
stick out past the front (+Y) line.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402

G.reset()

import random  # noqa: E402

import bmesh  # noqa: E402
from mathutils import Matrix  # noqa: E402

TAU = 2 * math.pi
UP = V(0, 0, 1)
GAP = 0.02

# --------------------------------------------------------------------------------------------------------------------
# Palettes

CREAM, OCHRE, PALEBLUE = (240, 230, 210), (220, 190, 130), (180, 200, 215)
TIMBER, STONE, REDTILE, SLATE = (80, 52, 34), (160, 154, 146), (176, 80, 52), (80, 86, 98)
GREEN_SH, BLUE_SH = (70, 120, 90), (70, 100, 140)
SHINGLE = (124, 102, 86)
LIME, MARBLE, BLUESLATE, GOLD, IRON, DEEPBLUE = (226, 220, 206), (236, 234, 228), (64, 86, 128), (236, 182, 58), \
    (50, 52, 60), (40, 64, 140)
GLASS = (38, 48, 66)


def pal(name, color, material, **kw):
    return (name, color, material, kw)


OUTER = {
    "found": pal("Foundation", G.shade(STONE, 0.62), "Cobblestone"),
    "mortar": pal("Mortar", G.shade(STONE, 0.8), "Slate"),
    "stone": pal("Stone", STONE, "Slate"),
    "trim": pal("Trim", (200, 194, 184), "Slate"),
    "plaster": pal("Plaster", CREAM, "Plaster"),
    "plaster2": pal("Plaster2", OCHRE, "Plaster"),
    "timber": pal("Timber", TIMBER, "Wood"),
    "roof": pal("Roof", REDTILE, "ClayRoofTiles", smooth=False),
    "ridge": pal("RoofRidge", G.shade(REDTILE, 0.8), "ClayRoofTiles"),
    "chimney": pal("Chimney", (150, 88, 66), "Brick"),
    "glass": pal("Glass", GLASS, "Glass"),
    "curtain": pal("Curtains", (234, 220, 192), "Fabric"),
    "shutter": pal("Shutters", GREEN_SH, "WoodPlanks"),
    "door": pal("Door", (112, 70, 44), "WoodPlanks"),
    "iron": pal("Iron", IRON, "Metal"),
    "glow": pal("LampGlow", (255, 200, 120), "Neon", glow={"range": 14, "brightness": 1.2}),
    "flowers": pal("Flowers", (222, 70, 84), "SmoothPlastic"),
    "leaves": pal("Leaves", (86, 140, 70), "Grass"),
    "awning": pal("Awning", (180, 60, 52), "Fabric"),
    "awning2": pal("AwningStripe", (240, 230, 210), "Fabric"),
    "sign": pal("SignBoard", (128, 86, 52), "Wood"),
    "icon": pal("SignIcon", (214, 160, 80), "SmoothPlastic"),
    "frame": "timber",
}

INNER = {
    "found": pal("Foundation", (150, 146, 140), "Granite"),
    "wall": pal("Wall", G.shade(LIME, 0.86), "Limestone"),
    "stone": pal("Ashlar", LIME, "Limestone"),
    "trim": pal("Marble", MARBLE, "Marble"),
    "roof": pal("Roof", BLUESLATE, "Slate", smooth=False),
    "ridge": pal("RoofRidge", (58, 62, 74), "Metal"),
    "chimney": pal("Chimney", G.shade(LIME, 0.92), "Limestone"),
    "gold": pal("Gold", GOLD, "Metal"),
    "iron": pal("Iron", IRON, "Metal"),
    "glass": pal("Glass", GLASS, "Glass"),
    "curtain": pal("Curtains", (236, 226, 204), "Fabric"),
    "blue": pal("BlueCloth", DEEPBLUE, "Fabric"),
    "door": pal("Door", (74, 46, 34), "WoodPlanks"),
    "shutter": pal("Shutters", (60, 84, 120), "WoodPlanks"),
    "glow": pal("LampGlow", (255, 214, 140), "Neon", glow={"range": 16, "brightness": 1.3}),
    "flowers": pal("Flowers", (236, 90, 120), "SmoothPlastic"),
    "leaves": pal("Leaves", (74, 132, 72), "Grass"),
    "timber": pal("Timber", (92, 60, 40), "Wood"),
    "frame": "trim",
}


# --------------------------------------------------------------------------------------------------------------------
# Geometry helpers


def frame_m(z_axis, y_hint):
    """Rotation (4x4) whose local Z runs along z_axis and local Y points as close to y_hint as it can."""
    z = V(z_axis).normalized()
    x = V(y_hint).cross(z)
    if x.length < 1e-6:
        x = V(1, 0, 0).cross(z) if abs(z.x) < 0.9 else V(0, 1, 0).cross(z)
    x.normalize()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed().to_4x4()


def stroke(part, p0, p1, normal, width, depth, bevel=0.0):
    """A straight bar from p0 to p1 whose thickness (depth) runs along `normal` (beams, braces, trims)."""
    p0, p1 = V(p0), V(p1)
    return part.box((width, depth, (p1 - p0).length), (p0 + p1) / 2, r=frame_m(p1 - p0, normal), bevel=bevel,
                    segments=1)


def merge(part, src):
    """Copies a scratch bmesh into the part (and frees it)."""
    src.verts.index_update()
    vmap = [part.bm.verts.new(v.co) for v in src.verts]
    for f in src.faces:
        try:
            part.bm.faces.new([vmap[v.index] for v in f.verts])
        except ValueError:
            pass
    src.free()
    return vmap


def warp_box(part, size, fn, bevel=0.05, cuts=0, segments=1):
    """A bevelled box of `size` whose points are then bent by fn(u, v, w) -> point (u, v, w in 0..1 across x, y, z)."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if cuts:
        edges = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > 1e-6]
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=cuts, use_grid_fill=True)
    if bevel > 0:
        edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > 0.5]
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(sx, sy, sz) * 0.4), segments=segments,
                        affect="EDGES", profile=0.5, clamp_overlap=True)
    for v in bm.verts:
        v.co = V(fn(v.co.x / sx + 0.5, v.co.y / sy + 0.5, v.co.z / sz + 0.5))
    return merge(part, bm)


def slab(part, quad, thick, normal=None):
    """A solid from 4 outer corners pushed `thick` inwards (against normal)."""
    q = [V(p) for p in quad]
    n = V(normal) if normal is not None else (q[1] - q[0]).cross(q[3] - q[0]).normalized()
    return part.loft([q, [p - n * thick for p in q]])


def linspace(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


class Face:
    """A wall plane. s runs along the wall, z is height, o is distance out of the wall along its normal n."""

    def __init__(self, origin, normal):
        self.o = V(origin)
        self.n = V(normal).normalized()
        self.u = self.n.cross(UP).normalized()
        self.R = Matrix((self.u, self.n, UP)).transposed().to_4x4()

    def pt(self, s, z, o=0.0):
        return self.o + self.u * s + UP * z + self.n * o

    def out(self, o):
        """The parallel plane o studs further out."""
        return Face(self.o + self.n * o, self.n)

    def box(self, part, s0, s1, z0, z1, o0, o1, bevel=0.0, seg=1, full=False, pillow=False):
        """A box on the wall. With a bevel, only the four front edges are chamfered (20 triangles instead of 44),
        unless full=True (for pieces seen from every side). pillow=True tapers the whole block from the wall to a
        smaller front face (12 triangles): masonry blocks and quoins."""
        s0, s1 = min(s0, s1), max(s0, s1)
        z0, z1 = min(z0, z1), max(z0, z1)
        o0, o1 = min(o0, o1), max(o0, o1)
        sx, sy, sz = s1 - s0, o1 - o0, z1 - z0
        if pillow:
            b = min(bevel, sx * 0.4, sz * 0.4)
            return part.loft([[self.pt(s0, z0, o0), self.pt(s1, z0, o0), self.pt(s1, z1, o0), self.pt(s0, z1, o0)],
                              [self.pt(s0 + b, z0 + b, o1), self.pt(s1 - b, z0 + b, o1), self.pt(s1 - b, z1 - b, o1),
                               self.pt(s0 + b, z1 - b, o1)]])
        if bevel > 0 and not full:
            b = min(bevel, sx * 0.4, sz * 0.4, sy * 0.8)
            ring = lambda a0, a1, c0, c1, o: [self.pt(a0, c0, o), self.pt(a1, c0, o), self.pt(a1, c1, o),
                                              self.pt(a0, c1, o)]
            return part.loft([ring(s0, s1, z0, z1, o0), ring(s0, s1, z0, z1, o1 - b),
                              ring(s0 + b, s1 - b, z0 + b, z1 - b, o1)])
        bev = min(bevel, min(sx, sy, sz) * 0.4)
        return part.box((sx, sy, sz), self.pt((s0 + s1) / 2, (z0 + z1) / 2, (o0 + o1) / 2), r=self.R,
                        bevel=bev, segments=seg)

    def plate(self, part, outline, o0, o1, bevel=0.0):
        return part.plate(outline, abs(o1 - o0), at=self.pt(0, 0, (o0 + o1) / 2), r=self.R, bevel=bevel)

    def stroke(self, part, a, b, width, o0, o1, bevel=0.0):
        o = (o0 + o1) / 2
        return stroke(part, self.pt(a[0], a[1], o), self.pt(b[0], b[1], o), self.n, width, abs(o1 - o0), bevel)

    def side(self, s, sign):
        """A plane at right angles to this one through s, facing sign * u (for returns of balconies, bays)."""
        return Face(self.o + self.u * s, self.u * sign)


def arcs(top, s, w, z1):
    """An opening's head: (spring height, [(centre s, centre z, radius, angle from, angle to), ...]) for a round
    "arch", a flat segmental "seg", a gothic "point" (two arcs) or "flat" (no arcs)."""
    r = w / 2
    if top == "arch":
        return z1 - r, [(s, z1 - r, r, 0.0, math.pi)]
    if top == "seg":
        rise = w * 0.17
        R = (r * r + rise * rise) / (2 * rise)
        a0 = math.acos(min(1.0, r / R))
        return z1 - rise, [(s, z1 - R, R, a0, math.pi - a0)]
    if top == "point":
        Rp = w * 0.8
        th = math.acos(1 - w / (2 * Rp))
        zs = z1 - Rp * math.sin(th)
        return zs, [(s + r - Rp, zs, Rp, 0.0, th), (s - r + Rp, zs, Rp, math.pi - th, math.pi)]
    return z1, []


def spring(top, s, w, z1):
    return arcs(top, s, w, z1)[0]


def head_z(top, s, w, z1, x):
    zs, al = arcs(top, s, w, z1)
    if not al:
        return z1
    cs, cz, R, a0, a1 = al[0] if (len(al) == 1 or x >= s) else al[1]
    return cz + math.sqrt(max(R * R - (x - cs) ** 2, 0.0))


def outline(s, w, z0, z1, top, g=0.0, n=10):
    """Outline (s, z) of an opening, grown by g."""
    r = w / 2
    pts = [(s - r - g, z0 - g), (s + r + g, z0 - g)]
    zs, al = arcs(top, s, w, z1)
    if not al:
        return pts + [(s + r + g, z1 + g), (s - r - g, z1 + g)]
    k = max(3, n // len(al))
    for j, (cs, cz, R, a0, a1) in enumerate(al):
        for i in range(k + 1):
            a = a0 + (a1 - a0) * i / k
            pts.append((cs + math.cos(a) * (R + g), cz + math.sin(a) * (R + g)))
    return pts


def arch_band(part, f, top, s, w, z1, g0, g1, o0, o1, n=1, bevel=0.06):
    """A curved band round an arched head between g0 and g1 outside the opening (frames, voussoirs)."""
    zs, al = arcs(top, s, w, z1)
    out = []
    per = max(1, round(n / len(al))) if n > 1 else 1
    for cs, cz, R, a0, a1 in al:
        span = (a1 - a0) / per
        for i in range(per):
            b0, b1 = a0 + i * span, a0 + (i + 1) * span
            if per > 1:
                b0, b1 = b0 + GAP / (R + g1), b1 - GAP / (R + g1)

            def fn(uu, vv, ww, b0=b0, b1=b1, cs=cs, cz=cz, R=R):
                a = G.lerp(b0, b1, uu)
                rr = R + G.lerp(g0, g1, ww)
                return f.pt(cs + math.cos(a) * rr, cz + math.sin(a) * rr, G.lerp(o0, o1, vv))

            out += warp_box(part, ((R + (g0 + g1) / 2) * (b1 - b0), abs(o1 - o0), g1 - g0), fn, bevel=bevel,
                            cuts=max(2, int(7 * (b1 - b0) / math.pi)) if per == 1 else 0)
    return out


# --------------------------------------------------------------------------------------------------------------------
# The house: a Model plus lazily made Parts, one per palette key


class House:
    def __init__(self, name, tier, w, d):
        self.name = name
        self.m = G.Model(name, "Building", meta={"Role": "House", "Tier": tier, "Enterable": False})
        self.w, self.d = w, d
        self.pal = dict(OUTER if tier == "CityOuter" else INNER)
        self.parts = {}
        self.rng = random.Random(sum(map(ord, name)) * 7)
        self.front = Face((0, d / 2, 0), (0, 1, 0))
        self.back = Face((0, -d / 2, 0), (0, -1, 0))
        self.right = Face((w / 2, 0, 0), (1, 0, 0))
        self.left = Face((-w / 2, 0, 0), (-1, 0, 0))

    def set(self, key, color=None, material=None, name=None, **kw):
        cur = self.pal.get(key)
        if cur is None or isinstance(cur, str):
            cur = (key.capitalize(), (200, 200, 200), "SmoothPlastic", {})
        n, c, m, k = cur
        self.pal[key] = (name or n, G.rgb(color) if color is not None else c, material or m, {**k, **kw})

    def alias(self, key, target):
        """Draw `key` into the same Part as `target` (one colour and material = one mesh)."""
        self.pal[key] = target

    def __call__(self, key):
        while isinstance(self.pal[key], str):
            key = self.pal[key]
        if key not in self.parts:
            n, c, mat, kw = self.pal[key]
            opts = {"smooth": True, "sharp": 35}
            opts.update(kw)
            self.parts[key] = self.m.part(n, c, mat, **opts)
        return self.parts[key]

    def box(self, key, x0, x1, y0, y1, z0, z1, bevel=0.0, seg=1):
        # Shrunk a hair so stacked wall blocks never share vertices (glazelib welds touching vertices).
        size = (abs(x1 - x0) - 0.006, abs(y1 - y0) - 0.006, abs(z1 - z0) - 0.006)
        return self(key).box(size, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                             bevel=min(bevel, min(size) * 0.4), segments=seg)

    def solid(self, x0, x1, y0, y1, z0, z1):
        self.m.collider((abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))

    def plinth(self, z1=0.8, front=0.3, back=0.3, right=0.0, left=0.0, key="found", bevel=0.15):
        hw, hd = self.w / 2, self.d / 2
        self.box(key, -hw - left, hw + right, -hd - back, hd + front, -2.0, z1, bevel=bevel)


def face_y(y, sign=1):
    return Face((0, y, 0), (0, sign, 0))


# --------------------------------------------------------------------------------------------------------------------
# Walls


def masonry(h, f, s0, s1, z0, z1, holes=(), key="stone", row=1.15, blk=(1.5, 2.9), out=0.13, gap=0.08, bevel=0.1,
            seed=1, jitter=0.025):
    """Fitted stone blocks on a wall, leaving the holes [(s0, s1, z0, z1)] (doors, windows) free."""
    rng = random.Random(seed)
    P = h(key)
    nrows = max(1, round((z1 - z0) / row))
    rh = (z1 - z0) / nrows
    for j in range(nrows):
        za, zb = z0 + j * rh, z0 + (j + 1) * rh
        iv = [(s0, s1)]
        for ha, hb, hz0, hz1 in holes:
            if hz1 <= za + 0.05 or hz0 >= zb - 0.05:
                continue
            new = []
            for a, b in iv:
                if hb <= a or ha >= b:
                    new.append((a, b))
                    continue
                if ha > a:
                    new.append((a, ha))
                if hb < b:
                    new.append((hb, b))
            iv = new
        for a, b in iv:
            if b - a < 0.3:
                continue
            x = a
            first = True
            while x < b - 0.05:
                bw = rng.uniform(*blk)
                if first and j % 2:
                    bw *= 0.55
                first = False
                if b - (x + bw) < blk[0] * 0.55:
                    bw = b - x
                o = out + rng.uniform(-jitter, jitter)
                f.box(P, x + gap / 2, x + bw - gap / 2, za + gap / 2, zb - gap / 2, 0.0, o, bevel=bevel, pillow=True)
                x += bw


def quoins(h, f, s_edges, z0, z1, key="trim", hq=1.15, long=1.7, short=1.0, out=0.24, gap=0.07, dirs=None):
    """Alternating long and short corner stones up the given wall edges (s positions; the stones grow inwards,
    or along dirs[i] = +1 / -1)."""
    P = h(key)
    n = max(1, round((z1 - z0) / hq))
    q = (z1 - z0) / n
    for k, s_edge in enumerate(s_edges):
        sgn = dirs[k] if dirs else (-1 if s_edge > 0 else 1)
        for i in range(n):
            ln = long if i % 2 == 0 else short
            a, b = s_edge, s_edge + sgn * ln
            f.box(P, min(a, b), max(a, b), z0 + i * q + gap / 2, z0 + (i + 1) * q - gap / 2, 0.0, out + 0.01 * (i % 2),
                  bevel=0.12, pillow=True)


def band(h, f, s0, s1, z, ht=0.5, out=0.35, key="trim", bevel=0.08):
    """A string course: a horizontal moulded band."""
    f.box(h(key), s0, s1, z, z + ht, -0.12, out, bevel=bevel)


def cornice(h, f, s0, s1, z, key="trim", depth=1.0, ht=1.2, steps=3, dentils=None, dent=0.55):
    """A stepped cornice (each step further out), optionally with a row of dentil blocks under the top step."""
    P = h(key)
    for i in range(steps):
        za = z + ht * i / steps
        zb = z + ht * (i + 1) / steps
        f.box(P, s0, s1, za - 0.02, zb, -0.12, depth * (i + 1) / steps + 0.005 * i, bevel=0.07)
    if dentils:
        D = h(dentils)
        za = z + ht * (steps - 1) / steps
        o = depth * (steps - 1) / steps
        n = int((s1 - s0 - 0.4) / (dent * 2.5))
        for i in range(n + 1):
            x = s0 + 0.2 + dent / 2 + (s1 - s0 - 0.4 - dent) * i / max(n, 1)
            f.box(D, x - dent / 2, x + dent / 2, za - dent * 0.95, za + 0.02, o - 0.1, o + dent * 0.8, bevel=0.05)


def timber(h, f, s0, s1, z0, z1, posts=(), rails=(), braces=(), key="timber", t=0.5, out=0.17, plates=True):
    """Half-timbering on a wall: sole and head plates, posts, rails, diagonal braces ((s, z), (s, z))."""
    P = h(key)
    if plates:
        f.box(P, s0, s1, z0, z0 + t, -0.1, out + 0.04, bevel=0.06)
        f.box(P, s0, s1, z1 - t, z1, -0.1, out + 0.05, bevel=0.06)
    for s in posts:
        f.box(P, s - t / 2, s + t / 2, z0 + t - 0.03, z1 - t + 0.03, -0.1, out, bevel=0.05)
    for z, a, b in rails:
        f.box(P, a, b, z - t * 0.45, z + t * 0.45, -0.1, out - 0.02, bevel=0.05)
    for a, b in braces:
        f.stroke(P, a, b, t * 0.85, -0.1, out - 0.01)


def frame_storey(h, f, s0, s1, z0, z1, wins=(), pattern="x", key="timber", t=0.5, out=0.17, fw=0.35, low="x",
                 extra_posts=()):
    """Half-timbering for one storey that works round its windows [(s, w, z0, z1)].

    pattern fills the panels between the windows: "x" crosses, "v" chevrons, "k" corner braces leaning in,
    "close" close studding, "grid" an extra rail. low fills the panels under the windows ("x", "v", "close", None)."""
    posts = {round(s0 + t / 2, 3), round(s1 - t / 2, 3)}
    for ws, ww, wz0, wz1 in wins:
        posts.add(round(ws - ww / 2 - fw - t / 2 + 0.05, 3))
        posts.add(round(ws + ww / 2 + fw + t / 2 - 0.05, 3))
    posts |= {round(p, 3) for p in extra_posts}
    posts = sorted(posts)
    zsr = (min(w[2] for w in wins) - fw - 0.15) if wins else z0 + (z1 - z0) * 0.32
    zhr = (max(w[3] for w in wins) + fw + 0.15) if wins else z0 + (z1 - z0) * 0.78
    rails = [(zsr, s0 + t / 2, s1 - t / 2), (zhr, s0 + t / 2, s1 - t / 2)]
    braces = []
    i = t * 0.5
    rows = [(z0 + t, zsr - t * 0.45, low), (zsr + t * 0.45, zhr - t * 0.45, pattern)]
    mid_s = (s0 + s1) / 2
    for a, b in zip(posts, posts[1:]):
        a, b = a + t / 2, b - t / 2
        if b - a < 0.8:
            continue
        is_win = any(abs((a + b) / 2 - ws) < ww / 2 + fw for ws, ww, wz0, wz1 in wins)
        for za, zb, pat in rows:
            if pat is None or zb - za < 0.9 or (is_win and za > zsr):
                continue
            if pat == "x":
                braces += [((a + i, za + i), (b - i, zb - i)), ((a + i, zb - i), (b - i, za + i))]
            elif pat == "v":
                m = (a + b) / 2
                braces += [((a + i, za + i), (m, zb - i)), ((b - i, za + i), (m, zb - i))]
            elif pat == "k":
                if (a + b) / 2 < mid_s:
                    braces.append(((a + i, za + i), (b - i, zb - i)))
                else:
                    braces.append(((a + i, zb - i), (b - i, za + i)))
            elif pat == "close":
                n = max(1, int((b - a) / 1.25))
                for k in range(1, n):
                    x = a + (b - a) * k / n
                    braces.append(((x, za + 0.05), (x, zb - 0.05)))
            elif pat == "grid":
                zm = (za + zb) / 2
                rails.append((zm, a - 0.05, b + 0.05))
    timber(h, f, s0, s1, z0, z1, posts, rails, braces, key=key, t=t, out=out)


def jetty(h, y_wall, y_out, z, s0, s1, key="timber", spacing=1.35, brackets=True):
    """The overhang of a jettied storey: joist ends, the bressumer beam and curved corner brackets."""
    P = h(key)
    n = max(2, int((s1 - s0 - 0.8) / spacing))
    fj = Face((0, y_out + 0.15, 0), (0, 1, 0))
    for i in range(n + 1):
        x = s0 + 0.45 + (s1 - s0 - 0.9) * i / n
        fj.box(P, x - 0.21, x + 0.21, z - 0.58, z - 0.03, -(y_out - y_wall + 0.35), 0.0, bevel=0.06)
    P.box((s1 - s0, 0.55, 0.7), ((s0 + s1) / 2, y_out - 0.22, z + 0.3), bevel=0.07)
    if brackets:
        for x in (s0 + 0.35, s1 - 0.35):
            stroke(P, (x, y_wall + 0.05, z - 2.6), (x, y_out - 0.3, z - 0.2), (1, 0, 0), 0.42, 0.42, bevel=0.05)


# --------------------------------------------------------------------------------------------------------------------
# Windows and doors


def frame_ring(part, f, s0, s1, z0, z1, fw, o0, o1, bevel=0.06):
    """A rectangular frame fw wide round an opening, as one closed ring chamfered on its front edges."""
    b = min(bevel, fw * 0.4)

    def rect(a0, a1, c0, c1, o):
        return [f.pt(a0, c0, o), f.pt(a1, c0, o), f.pt(a1, c1, o), f.pt(a0, c1, o)]

    rings = [rect(s0 - fw, s1 + fw, z0 - fw, z1 + fw, o0), rect(s0 - fw, s1 + fw, z0 - fw, z1 + fw, o1 - b),
             rect(s0 - fw + b, s1 + fw - b, z0 - fw + b, z1 + fw - b, o1), rect(s0 - b, s1 + b, z0 - b, z1 + b, o1),
             rect(s0, s1, z0, z1, o1 - b), rect(s0, s1, z0, z1, o0)]
    return part.loft(rings + [rings[0]], cap_start=False, cap_end=False)


def oculus(h, f, s, z, r, frame="trim", glass="glass", cross="frame", keys=4):
    """A round window with a moulded ring, a glazing cross and (optionally) four key blocks."""
    f.plate(h(glass), [(s + math.cos(a) * (r + 0.05), z + math.sin(a) * (r + 0.05))
                       for a in linspace(0, TAU, 17)[:-1]], -0.25, 0.03)
    F_ = h(frame)
    F_.torus(r + 0.22, 0.26, f.pt(s, z, 0.12), r=f.R @ G.rot(90, 0, 0), segments=14, sides=5)
    C = h(cross)
    f.box(C, s - r, s + r, z - 0.07, z + 0.07, 0.0, 0.2)
    f.box(C, s - 0.07, s + 0.07, z - r, z + r, 0.0, 0.21)
    for k in range(keys):
        a = math.pi / 2 * k
        cs, cz = s + math.cos(a) * (r + 0.3), z + math.sin(a) * (r + 0.3)
        f.box(F_, cs - 0.32, cs + 0.32, cz - 0.32, cz + 0.32, -0.1, 0.42, bevel=0.06)
    return (s - r - 0.6, s + r + 0.6, z - r - 0.6, z + r + 0.6)


def window(h, f, s, z0, w, ht, frame="frame", fw=0.35, fd=0.3, glass="glass", curtain="curtain", drape="open",
           panes=(2, 2), mull=None, sill="trim", lintel=None, top="flat", shutters=None, closed=False,
           flower=False, gold=None, keystone=None, ped=None, hood=None, voussoirs=None, planter=None):
    """A shut window on a wall. Returns its hole (s0, s1, z0, z1) for masonry."""
    s0, s1, z1 = s - w / 2, s + w / 2, z0 + ht
    zs = spring(top, s, w, z1)
    mull = mull or frame
    if top == "flat":
        f.box(h(glass), s0 - 0.04, s1 + 0.04, z0 - 0.04, z1 + 0.04, -0.25, 0.03)
    else:
        f.plate(h(glass), outline(s, w, z0, z1, top, g=0.04), -0.25, 0.03)
    if closed:
        SH = h(shutters or "shutter")
        for a, b in ((s0, s - 0.03), (s + 0.03, s1)):
            if top == "flat":
                f.box(SH, a, b, z0, z1, -0.1, 0.17, bevel=0.04)
            else:
                xs = linspace(b, a, 5)
                f.plate(SH, [(a, z0), (b, z0)] + [(x, head_z(top, s, w, z1, x) - 0.02) for x in xs], -0.1, 0.17)
            for zz in (z0 + (zs - z0) * 0.22, z0 + (zs - z0) * 0.78):
                f.box(SH, a + 0.12, b - 0.12, zz - 0.17, zz + 0.17, -0.1, 0.26, bevel=0.04)
    else:
        if curtain and drape:
            C = h(curtain)
            zt = zs - 0.12
            if drape == "open":
                for edge, sgn in ((s0, 1), (s1, -1)):
                    # A drape gathered back: wide at the top, tied in narrow below.
                    a, b = edge, edge + sgn * w * 0.3
                    c = edge + sgn * w * 0.14
                    f.plate(C, [(a, z0 + 0.15), (c, z0 + 0.15), (b, zt), (a, zt)] if sgn > 0 else
                            [(c, z0 + 0.15), (a, z0 + 0.15), (a, zt), (b, zt)], 0.03, 0.15)
                if top == "flat":
                    f.box(C, s0, s1, zt - 0.55, zt, 0.04, 0.165, bevel=0.06)
            elif drape == "closed":
                f.box(C, s0, s1, z0 + 0.1, zt, 0.03, 0.12, bevel=0.04)
                for k in range(1, 4):
                    x = s0 + w * k / 4
                    f.box(C, x - 0.14, x + 0.14, z0 + 0.12, zt - 0.02, 0.05, 0.18, bevel=0.06)
            elif drape == "half":
                f.box(C, s0, s1, z0 + 0.1, z0 + (zs - z0) * 0.45, 0.03, 0.14, bevel=0.05)
                if top == "flat":
                    f.box(C, s0, s1, zt - 0.5, zt, 0.04, 0.16, bevel=0.06)
        M = h(mull)
        nx, ny = panes
        for i in range(1, nx):
            x = s0 + w * i / nx
            f.box(M, x - 0.07, x + 0.07, z0, head_z(top, s, w, z1, x), 0.0, 0.21)
        for j in range(1, ny):
            zz = z0 + (zs - z0) * j / ny
            f.box(M, s0, s1, zz - 0.07, zz + 0.07, 0.0, 0.2)
        if top in ("arch", "point"):
            f.box(M, s0, s1, zs - 0.07, zs + 0.07, 0.0, 0.2)
        if top == "arch":
            for a in (math.pi / 4, 3 * math.pi / 4):
                f.stroke(M, (s, zs), (s + math.cos(a) * w / 2, zs + math.sin(a) * w / 2), 0.13, 0.0, 0.2)
        if top == "point" and nx % 2 == 1:
            f.box(M, s - 0.07, s + 0.07, zs, z1 - 0.05, 0.0, 0.21)
    FR = h(frame)
    if top == "flat":
        frame_ring(FR, f, s0, s1, z0, z1, fw, -0.15, fd)
    else:
        f.box(FR, s0 - fw, s0, z0 - 0.02, zs + 0.03, -0.15, fd, bevel=0.05)
        f.box(FR, s1, s1 + fw, z0 - 0.02, zs + 0.03, -0.15, fd + 0.004, bevel=0.05)
        f.box(FR, s0 - fw, s1 + fw, z0 - fw, z0, -0.15, fd + 0.01, bevel=0.05)
        arch_band(FR, f, top, s, w, z1, 0.0, fw, -0.15, fd + 0.02, bevel=0.0)
    zt = z1 + fw
    sw = 0.0
    if sill:
        f.box(h(sill), s0 - fw - 0.3, s1 + fw + 0.3, z0 - fw - 0.38, z0 - fw + 0.04, -0.15, fd + 0.38, bevel=0.07)
    if gold:
        Gd = h(gold)
        f.box(Gd, s0 - 0.13, s0 + 0.03, z0, zs, 0.0, fd + 0.06)
        f.box(Gd, s1 - 0.03, s1 + 0.13, z0, zs, 0.0, fd + 0.065)
        f.box(Gd, s0 - 0.13, s1 + 0.13, z0 - 0.13, z0 + 0.03, 0.0, fd + 0.07)
        if top == "flat":
            f.box(Gd, s0 - 0.13, s1 + 0.13, z1 - 0.03, z1 + 0.13, 0.0, fd + 0.075)
        else:
            arch_band(Gd, f, top, s, w, z1, -0.03, 0.13, 0.0, fd + 0.075, bevel=0.0)
    if voussoirs:
        arch_band(h(voussoirs), f, top if top != "flat" else "seg", s, w + 2 * fw, z1 + fw, 0.0, 0.85, -0.15,
                  fd + 0.1, n=5, bevel=0.07)
        zt = z1 + fw + 0.85
    elif lintel:
        f.box(h(lintel), s0 - fw - 0.35, s1 + fw + 0.35, zt - 0.04, zt + 0.62, -0.15, fd + 0.12, bevel=0.07)
        zt += 0.62
    if keystone:
        f.box(h(keystone), s - 0.42, s + 0.42, zt - 0.95, zt + 0.25, -0.15, fd + 0.3, bevel=0.07)
        zt += 0.25
    if hood:
        f.box(h(hood), s0 - fw - 0.55, s1 + fw + 0.55, zt, zt + 0.3, -0.15, fd + 0.55, bevel=0.06)
        f.box(h(hood), s0 - fw - 0.4, s1 + fw + 0.4, zt + 0.28, zt + 0.52, -0.15, fd + 0.4, bevel=0.06)
        zt += 0.52
    if ped:
        P = h(ped)
        a, b = s0 - fw - 0.6, s1 + fw + 0.6
        f.box(P, a, b, zt, zt + 0.35, -0.15, fd + 0.5, bevel=0.07)
        if ped == "seg" or (isinstance(ped, str) and ped.endswith("_seg")):
            pass
        rise = 0.9 + w * 0.16
        f.plate(P, [(a, zt + 0.3), (b, zt + 0.3), (s, zt + 0.3 + rise)], -0.15, fd + 0.38, bevel=0.05)
        if gold:
            h(gold).ball((0.28, 0.18, 0.28), f.pt(s, zt + 0.3 + rise * 0.38, fd + 0.4), r=f.R, segments=8, rings=4)
        zt += 0.3 + rise
    if shutters and not closed:
        SH = h(shutters)
        zz1 = zs
        sw = w / 2 + 0.05
        for sgn in (-1, 1):
            a = s0 - fw - 0.06 - sw if sgn < 0 else s1 + fw + 0.06
            b = a + sw
            f.box(SH, a, b, z0 - 0.05, zz1 + 0.05, -0.1, 0.21, bevel=0.05)
            for zz in (z0 + (zz1 - z0) * 0.17, z0 + (zz1 - z0) * 0.83):
                f.box(SH, a + 0.08, b - 0.08, zz - 0.17, zz + 0.17, -0.1, 0.3, bevel=0.04)
            f.stroke(SH, (a + 0.3, z0 + (zz1 - z0) * 0.17 + 0.15), (b - 0.3, z0 + (zz1 - z0) * 0.83 - 0.15), 0.28,
                     -0.1, 0.27)
        sw = 0.0  # shutters sit on top of masonry, so they don't widen the hole
    if flower:
        flower_box(h, f, s0 - 0.2, s1 + 0.2, z0 - fw + 0.04, fd + 0.05, planter or "timber")
    return (s0 - fw - 0.4 - sw, s1 + fw + 0.4 + sw, z0 - fw - 0.45, zt + 0.1)


def flower_box(h, f, s0, s1, z, o, key):
    P = h(key)
    f.box(P, s0, s1, z, z + 0.75, o, o + 0.9, bevel=0.07)
    L, Fl = h("leaves"), h("flowers")
    rng = random.Random(int(abs(s0) * 100 + z * 10))
    n = max(2, int((s1 - s0) / 0.65))
    for i in range(n):
        x = s0 + 0.25 + (s1 - s0 - 0.5) * (i + 0.5) / n
        L.jitter(L.ico((0.42, 0.36, 0.34), f.pt(x, z + 0.85, o + 0.45 + rng.uniform(-0.1, 0.1)), subdivisions=0),
                 0.06, seed=i)
        Fl.ico(0.2, f.pt(x + rng.uniform(-0.2, 0.2), z + 1.15 + rng.uniform(0, 0.15), o + 0.4 + rng.uniform(0, 0.3)),
               subdivisions=0)
        if i % 2 == 0:
            L.ico((0.24, 0.2, 0.4), f.pt(x + 0.2, z + 0.25, o + 1.0), subdivisions=0)


def door(h, f, s, z0, w, ht, leaf="door", frame="frame", fw=0.5, fd=0.38, top="flat", planks=4, iron="iron",
         double=False, panels=False, transom=None, gold=None, voussoirs=None, keystone=None, lintel=None,
         canopy=None, steps=0, step_key="found", step_depth=1.2, ped=None, knob=None):
    """A shut front door (planked or panelled, single or double). Returns its hole for masonry."""
    s0, s1, z1 = s - w / 2, s + w / 2, z0 + ht
    zs = spring(top, s, w, z1)
    L = h(leaf)
    leaf_top = zs if transom else z1
    leaves = [(s0, s - 0.03), (s + 0.03, s1)] if double else [(s0, s1)]

    def leaf_outline(a, b):
        if top == "flat" or transom:
            return [(a, z0), (b, z0), (b, leaf_top), (a, leaf_top)]
        xs = linspace(b, a, 6)
        return [(a, z0), (b, z0)] + [(x, head_z(top, s, w, z1, x)) for x in xs]

    if panels:
        for a, b in leaves:
            f.plate(L, leaf_outline(a, b), -0.15, 0.14)
            m = 0.3 if (b - a) < 2.6 else 0.4
            zmid = z0 + (leaf_top - z0) * 0.34
            f.box(L, a + m, b - m, z0 + 0.55, zmid - 0.2, 0.1, 0.25, bevel=0.08)
            top_z = leaf_top - 0.55 if (top == "flat" or transom) else spring(top, s, w, z1) - 0.3
            f.box(L, a + m, b - m, zmid + 0.25, top_z, 0.1, 0.25, bevel=0.08)
            kx = b - 0.42 if (double and a < s) else (a + 0.42 if double else b - 0.5)
            h(knob or gold or iron).ball(0.17, f.pt(kx, z0 + ht * 0.45, 0.3), segments=10, rings=6)
    else:
        n = planks * (2 if double else 1)
        for i in range(n):
            a, b = s0 + w * i / n + 0.03, s0 + w * (i + 1) / n - 0.03
            f.plate(L, leaf_outline(a, b), -0.15, 0.12 + 0.025 * (i % 2))
        I = h(iron)
        for zz in (z0 + (leaf_top - z0) * 0.2, z0 + (leaf_top - z0) * 0.68):
            for a, b in leaves:
                hinge_left = a < s or not double
                xa, xb = (a + 0.12, b - 0.5) if hinge_left else (a + 0.5, b - 0.12)
                f.box(I, xa, xb, zz - 0.12, zz + 0.12, 0.0, 0.22, bevel=0.03)
        hx = s1 - 0.55 if not double else s
        I.torus(0.24, 0.05, f.pt(hx + (0.0 if not double else 0.45), z0 + ht * 0.45, 0.25), r=f.R @ G.rot(90, 0, 0),
                segments=12, sides=4)
        I.ball(0.1, f.pt(hx + (0.0 if not double else 0.45), z0 + ht * 0.45 + 0.24, 0.22), segments=8, rings=4)
    if transom:
        T = h(transom)
        f.plate(h("glass"), [(s0, zs), (s1, zs)] + [(x, head_z(top, s, w, z1, x)) for x in linspace(s1, s0, 10)][1:-1],
                -0.2, 0.05)
        f.box(T, s0, s1, zs - 0.15, zs + 0.12, -0.1, 0.24)
        rr = (z1 - zs) if top == "arch" else w / 2
        for k in range(1, 6):
            a = math.pi * k / 6
            f.stroke(T, (s, zs), (s + math.cos(a) * w / 2 * 0.98, zs + math.sin(a) * rr * 0.98), 0.1, 0.0, 0.2)
        T.ball((0.4, 0.15, 0.3), f.pt(s, zs + 0.05, 0.2), r=f.R, segments=10, rings=5)
    FR = h(frame)
    f.box(FR, s0 - fw, s0, z0 - 0.02, zs + 0.03, -0.15, fd, bevel=0.06)
    f.box(FR, s1, s1 + fw, z0 - 0.02, zs + 0.03, -0.15, fd + 0.004, bevel=0.06)
    if top == "flat":
        f.box(FR, s0 - fw, s1 + fw, z1, z1 + fw, -0.15, fd + 0.02, bevel=0.06)
    else:
        arch_band(FR, f, top, s, w, z1, 0.0, fw, -0.15, fd + 0.02, bevel=0.0)
    zt = z1 + fw
    if gold:
        Gd = h(gold)
        f.box(Gd, s0 - 0.12, s0 + 0.03, z0, zs, 0.0, fd + 0.06)
        f.box(Gd, s1 - 0.03, s1 + 0.12, z0, zs, 0.0, fd + 0.065)
        if top != "flat":
            arch_band(Gd, f, top, s, w, z1, -0.03, 0.12, 0.0, fd + 0.07, bevel=0.0)
    if voussoirs:
        arch_band(h(voussoirs), f, top if top != "flat" else "seg", s, w + 2 * fw, z1 + fw, 0.0, 1.0, -0.15,
                  fd + 0.1, n=7, bevel=0.08)
        zt += 1.0
    elif lintel:
        f.box(h(lintel), s0 - fw - 0.4, s1 + fw + 0.4, zt - 0.04, zt + 0.75, -0.15, fd + 0.14, bevel=0.08)
        zt += 0.75
    if keystone:
        f.box(h(keystone), s - 0.5, s + 0.5, zt - 1.2, zt + 0.3, -0.15, fd + 0.32, bevel=0.08)
        zt += 0.3
    if ped:
        P = h(ped)
        a, b = s0 - fw - 0.9, s1 + fw + 0.9
        f.box(P, a, b, zt, zt + 0.45, -0.15, fd + 0.75, bevel=0.08)
        rise = 1.4 + w * 0.12
        f.plate(P, [(a, zt + 0.4), (b, zt + 0.4), (s, zt + 0.4 + rise)], -0.15, fd + 0.55, bevel=0.06)
        zt += 0.4 + rise
    if canopy:
        RK, BK = canopy
        zc = zt + 0.25
        a, b = s0 - fw - 0.7, s1 + fw + 0.7
        dep = 1.9
        plane_courses(h(RK), f.pt(a, zc, dep), f.pt(b, zc, dep), f.pt(a, zc + 1.4, -0.1), f.pt(b, zc + 1.4, -0.1), 2,
                      0.3, 0.12, "slate", random.Random(3))
        B = h(BK)
        for x in (a + 0.35, b - 0.35):
            stroke(B, f.pt(x, zc - 1.7, 0.05), f.pt(x, zc - 0.2, dep - 0.35), f.u, 0.32, 0.32, bevel=0.04)
            stroke(B, f.pt(x, zc - 0.12, -0.05), f.pt(x, zc - 0.12, dep - 0.1), f.u, 0.34, 0.34, bevel=0.04)
        zt = zc + 1.5
    for i in range(steps):
        sh = z0 / steps
        e = 0.6 + i * 0.35
        f.box(h(step_key), s0 - fw - e, s1 + fw + e, z0 - (i + 1) * sh - 0.02, z0 - i * sh, -0.2,
              step_depth * (i + 1), bevel=0.08)
    return (s0 - fw - 0.45, s1 + fw + 0.45, -5.0 if z0 < 2.5 else z0 - 0.6, zt + 0.1)


# --------------------------------------------------------------------------------------------------------------------
# Roofs


class RoofFrame:
    """The roof's own frame: the ridge runs along local x, the slopes fall to local +-y."""

    def __init__(self, cx, cy, axis):
        self.c = V(cx, cy, 0)
        self.R = Matrix.Identity(4) if axis == "x" else Matrix.Rotation(math.pi / 2, 4, "Z")
        self.R3 = self.R.to_3x3()

    def p(self, x, y, z):
        return self.c + self.R3 @ V(x, y, z)

    def v(self, x, y, z):
        return self.R3 @ V(x, y, z)


def prof_z(prof, hh):
    for (h0, z0), (h1, z1) in zip(prof, prof[1:]):
        if hh <= h1 + 1e-9:
            return z0 + (z1 - z0) * (hh - h0) / (h1 - h0)
    return prof[-1][1]


def gprof(S, z_e, rise, oh=0.9, lift=0.35, split=None):
    """A plain gable profile [(inset from the wall line, z)]: eave overhang oh, ridge rise above the wall top.
    split adds a point at that inset (where a half-hip starts)."""
    k = rise / (S / 2)
    pr = [(-oh, z_e + lift - oh * k), (S / 2, z_e + lift + rise)]
    if split is not None:
        pr.insert(1, (split, z_e + lift + split * k))
    return pr


def plane_courses(part, E0, E1, R0, R1, n, thick, kick, style, rng):
    """Covers one roof plane (eave edge E0-E1, top edge R0-R1) with n stepped courses of tiles."""
    T = E1 - E0
    if T.length < 1e-6:
        T = R1 - R0
    T = T.normalized()
    N = T.cross((R0 + R1) / 2 - (E0 + E1) / 2).normalized()
    if N.z < 0:
        N = -N
    U = N.cross(T).normalized()
    if U.z < 0:
        U = -U
    for k in range(n):
        a, b = k / n, (k + 1) / n
        BL, BR = E0.lerp(R0, a), E1.lerp(R1, a)
        TL, TR = E0.lerp(R0, b), E1.lerp(R1, b)
        if k == n - 1:
            TL, TR = TL - U * 0.03, TR - U * 0.03
        span = (BR - BL).length
        if style == "shingle":
            m = max(1, round(span / rng.uniform(2.2, 3.2)))
            cuts = sorted(rng.uniform(0.15, 0.85) / m + i / m for i in range(1, m)) if m > 1 else []
        elif style == "slate":
            m = max(1, round(span / 4.5))
            cuts = [(i + (0.5 if k % 2 else 0.0)) / m for i in range(1, m)]
        else:
            cuts = []
        edges = [0.0] + cuts + [1.0]
        g = 0.035 / max(span, 0.1)
        for fa, fb in zip(edges, edges[1:]):
            kk = kick
            drop = kick * 0.7
            if style == "shingle":
                kk *= rng.uniform(0.7, 1.3)
                drop += rng.uniform(0.0, 0.16)
            off = N * kk - U * drop
            ga = g if fa > 0 else 0.0
            gb = g if fb < 1 else 0.0
            q = [BL.lerp(BR, fa + ga) + off, BL.lerp(BR, fb - gb) + off, TL.lerp(TR, fb - gb), TL.lerp(TR, fa + ga)]
            slab(part, q, thick + kk, N)


def barrels(part, E0, E1, R0, R1, kick, sp=1.15, r=0.42):
    """Rows of round (barrel) clay tiles running down a roof plane, clipped at its edges."""
    T = E1 - E0
    W = T.length
    if W < 0.8:
        return
    T = T / W
    N = T.cross((R0 + R1) / 2 - (E0 + E1) / 2).normalized()
    if N.z < 0:
        N = -N
    U = N.cross(T).normalized()
    if U.z < 0:
        U = -U
    Lp = (R0 - E0).dot(U)
    dl = (R0 - E0).dot(T)
    dr = (R1 - E1).dot(T)
    n = max(1, int(W / sp))
    sp2 = W / n
    prof = [(math.cos(a) * r, math.sin(a) * r * 0.8) for a in [math.pi * i / 6 for i in range(7)]]
    for i in range(n):
        a = (i + 0.5) * sp2
        t_end = Lp
        if dl > 1e-6:
            t_end = min(t_end, (a - r) * Lp / dl)
        if dr < -1e-6:
            t_end = min(t_end, (W - a - r) * Lp / (-dr))
        if t_end < 0.8:
            continue
        p0 = E0 + T * a + N * (kick * 0.55) - U * (kick * 0.75)
        p1 = E0 + T * a + N * (kick * 0.55) + U * (t_end - 0.08)
        part.tube([p0, p1], 1.0, profile=prof, up=N)


class RoofInfo:
    pass


def roof(h, cx, cy, L, S, prof, axis="x", ends=("gable", "gable"), verge=0.7, key="roof", style="slate",
         course=1.25, thick=0.45, kick=0.17, ridge="ridge", ridge_style=None, gables=(True, True), gable_key="plaster",
         barge=None, parapet=(False, False), coping="trim", back=None, top=None, collide=True, seed=1, finial=None,
         walls=(0.0, 0.0)):
    """A roof over the rectangle L (along the ridge) x S centred on (cx, cy). prof [(inset, z)] runs from the eave
    (inset < 0 overhangs the wall) up to the ridge (inset S/2) or a flat top. ends: "gable", "hip" or ("jerkin",
    inset) for a half-hip that starts at that inset. verge: overhang past the gable ends (one value or one per end).
    parapet: gable ends that rise above the roof as a coped party wall (flush with the wall, no overhang). walls:
    where the front and back walls really stand (inset; negative = further out, for long saltbox slopes).
    Returns a RoofInfo for dormers."""
    F = RoofFrame(cx, cy, axis)
    back = back or prof
    rng = random.Random(seed)
    part = h(key)
    ridge_style = ridge_style or {"clay": "clay", "slate": "roll", "shingle": "board"}.get(style, "roll")
    verges = verge if isinstance(verge, (tuple, list)) else (verge, verge)

    def xl(ei, hh):
        end = ends[ei]
        if end == "hip":
            return L / 2 - hh
        if isinstance(end, tuple):
            return L / 2 + verges[ei] - max(0.0, hh - end[1])
        # Against a parapet the tiles stop inside the wall, so their ends never sit flush with its face.
        return L / 2 + (-0.35 if parapet[ei] else verges[ei])

    def lay(E0, E1, R0, R1):
        slope = ((R0 + R1) / 2 - (E0 + E1) / 2).length
        plane_courses(part, E0, E1, R0, R1, max(1, round(slope / course)), thick, kick, style, rng)
        if style == "clay":
            barrels(part, E0, E1, R0, R1, kick)

    for side, pr in ((1, prof), (-1, back)):
        for (h0, z0), (h1, z1) in zip(pr, pr[1:]):
            y0, y1 = side * (S / 2 - h0), side * (S / 2 - h1)
            lay(F.p(-xl(0, h0), y0, z0), F.p(xl(1, h0), y0, z0), F.p(-xl(0, h1), y1, z1), F.p(xl(1, h1), y1, z1))
    for ei, sx in ((0, -1), (1, 1)):
        if ends[ei] == "gable":
            continue
        for (h0, z0), (h1, z1) in zip(prof, prof[1:]):
            x0, x1 = xl(ei, h0), xl(ei, h1)
            if abs(x0 - x1) < 1e-6:
                continue
            lay(F.p(sx * x0, -(S / 2 - h0), z0), F.p(sx * x0, S / 2 - h0, z0), F.p(sx * x1, -(S / 2 - h1), z1),
                F.p(sx * x1, S / 2 - h1, z1))
    h_top, z_top = prof[-1]
    # Ridge and hip caps.
    if ridge:
        RP = h(ridge)
        lines = []
        if h_top >= S / 2 - 1e-6:
            lines.append((F.p(-xl(0, h_top), 0, z_top), F.p(xl(1, h_top), 0, z_top)))
        for ei, sx in ((0, -1), (1, 1)):
            if ends[ei] == "gable":
                continue
            for (h0, z0), (h1, z1) in zip(prof, prof[1:]):
                if abs(xl(ei, h0) - xl(ei, h1)) < 1e-6:
                    continue
                for sy in (-1, 1):
                    lines.append((F.p(sx * xl(ei, h0), sy * (S / 2 - h0), z0), F.p(sx * xl(ei, h1), sy * (S / 2 - h1), z1)))
        lift = UP * (kick + 0.12)
        for a, b in lines:
            a, b = a + lift, b + lift
            if (b - a).length < 0.3:
                continue
            if ridge_style == "clay":
                n = max(1, round((b - a).length / 1.5))
                for i in range(n):
                    pa, pb = a.lerp(b, i / n), a.lerp(b, (i + 1) / n + 0.04 / max((b - a).length, 0.1))
                    RP.cylinder(0.46, 0.4, pa, pb, segments=8)
            elif ridge_style == "board":
                RP.cylinder(0.42, 0.42, a, b, segments=4, roll=45)
            else:
                RP.cylinder(0.34, 0.34, a, b, segments=8)
                RP.ball(0.4, a, segments=8, rings=5)
                RP.ball(0.4, b, segments=8, rings=5)
        if h_top < S / 2 - 1e-6:
            xa, xb = -xl(0, h_top), xl(1, h_top)
            yy = S / 2 - h_top
            c = F.p((xa + xb) / 2, 0, z_top + kick * 0.5)
            RP.box((abs(xb - xa) + 0.3, 2 * yy + 0.3, 0.45), c, r=F.R, bevel=0.08)
    # Gable walls, parapets, barge boards.
    for ei, sx in ((0, -1), (1, 1)):
        end = ends[ei]
        if end == "hip" or not gables[ei]:
            continue
        clip = end[1] if isinstance(end, tuple) else S / 2
        lift = 0.6 if parapet[ei] else -(thick + 0.06)
        zb = min(prof_z(prof, walls[0]), prof_z(back, walls[1])) - 1.2

        def side_pts(pr, sgn, w0):
            pts = [(sgn * (S / 2 - w0), prof_z(pr, w0) + lift)]
            for hh, zz in pr:
                if w0 < hh <= clip + 1e-6:
                    pts.append((sgn * (S / 2 - hh), zz + lift))
            if pts[-1][0] != sgn * (S / 2 - clip) and clip < pr[-1][0]:
                pts.append((sgn * (S / 2 - clip), prof_z(pr, clip) + lift))
            return pts

        right = side_pts(prof, 1, walls[0])
        left = side_pts(back, -1, walls[1])
        out = [(-(S / 2 - walls[1]), zb), (S / 2 - walls[0], zb)] + right
        lv = list(reversed(left))
        if abs(lv[0][0] - out[-1][0]) < 1e-6 and abs(lv[0][1] - out[-1][1]) < 1e-6:
            lv = lv[1:]
        out += lv
        GW = h(gable_key)
        GW.plate(out, 1.0, at=F.p(sx * (L / 2 - 0.5), 0, 0), r=F.R @ G.rot(0, 0, 90))
        if parapet[ei]:
            C = h(coping)
            pts = right + list(reversed(left))[1:] if abs(right[-1][0]) < 1e-6 else right + list(reversed(left))
            for (ya, za), (yb, zb_) in zip(pts, pts[1:]):
                d = V(0, yb - ya, zb_ - za).normalized()
                nrm = V(0, -d.z, d.y)
                if nrm.z < 0:
                    nrm = -nrm
                pa = F.p(sx * (L / 2 - 0.62), ya, za) + F.v(0, nrm.y, nrm.z) * 0.12
                pb = F.p(sx * (L / 2 - 0.62), yb, zb_) + F.v(0, nrm.y, nrm.z) * 0.12
                stroke(C, pa - (pb - pa).normalized() * 0.15, pb + (pb - pa).normalized() * 0.15, F.v(1, 0, 0),
                       0.42, 1.22, bevel=0.06)
            for sy, pr, w0 in ((1, prof, walls[0]), (-1, back, walls[1])):
                C.box((1.24, 0.9, 0.9), F.p(sx * (L / 2 - 0.62), sy * (S / 2 - w0 - 0.45), prof_z(pr, w0) + 0.6),
                      r=F.R, bevel=0.08)
            if clip >= S / 2 - 1e-6:
                C.box((1.2, 0.8, 0.9), F.p(sx * (L / 2 - 0.62), 0, z_top + 0.6 + 0.55), r=F.R, bevel=0.08)
        elif barge and verges[ei] > 0:
            B = h(barge)
            x = sx * (L / 2 + verges[ei] + 0.1)
            for pr, sy in ((prof, 1), (back, -1)):
                pts = [(hh, zz) for hh, zz in pr if hh <= clip + 1e-6]
                if pts[-1][0] < clip - 1e-6:
                    pts.append((clip, prof_z(pr, clip)))
                for (ha, za), (hb, zb_) in zip(pts, pts[1:]):
                    pa = F.p(x, sy * (S / 2 - ha), za - thick * 0.35)
                    pb = F.p(x, sy * (S / 2 - hb), zb_ - thick * 0.35)
                    d = (pb - pa).normalized()
                    stroke(B, pa - d * 0.2, pb + d * (0.25 if hb >= S / 2 - 1e-6 else 0.0), F.v(1, 0, 0),
                           thick + 0.6, 0.3, bevel=0.06)
            if clip >= S / 2 - 1e-6:
                apex = F.p(x, 0, z_top + 0.1)
                B.box((0.4, 0.45, 2.2), apex + V(0, 0, 0.1), r=F.R, bevel=0.06)
                B.ball(0.32, apex + V(0, 0, 1.3), segments=6, rings=4)
                B.cylinder(0.18, 0.05, apex - V(0, 0, 1.0), apex - V(0, 0, 2.2), segments=6)
    if top == "flat" and h_top < S / 2:
        pass
    if collide:
        z_w = prof_z(prof, 0.0)
        rise = z_top - z_w
        Lc = L + verges[0] + verges[1]
        hspan = min(h_top, S / 2)
        xc = (verges[1] - verges[0]) / 2
        if h_top < S / 2 - 1e-6:
            h.m.collider((Lc, S - 2 * h_top, rise), F.p(xc, 0, z_w + rise / 2), r=F.R)
        for sy in (1, -1):
            rr = F.R if sy > 0 else F.R @ G.rot(0, 0, 180)
            h.m.collider((Lc, hspan, rise), F.p(xc, sy * (S / 2 - hspan / 2), z_w + rise / 2), r=rr, shape="Wedge")
    info = RoofInfo()
    info.F, info.prof, info.back, info.S, info.L, info.cx, info.cy, info.axis = F, prof, back, S, L, cx, cy, axis
    info.z_top = z_top
    return info


def dormer(h, ri, x, inset, w, ht, side=1, wall="plaster", key="roof", style="slate", rise=None, win=None,
           cheek=None, barge=None, kind="gable", win_at=(0.0,)):
    """A dormer standing on the front (side=1) or back (side=-1) slope of an axis-x roof, its window `inset` in from
    the eave line. win: window() keyword arguments."""
    S = ri.S
    y_f = ri.cy + side * (S / 2 - inset)
    z_b = prof_z(ri.prof if side > 0 else ri.back, inset) - 0.3
    z_t = z_b + ht
    # Go back until the main roof is above the dormer's eave.
    depth = 1.0
    while prof_z(ri.prof if side > 0 else ri.back, inset + depth) < z_t + 1.4 and inset + depth < S / 2:
        depth += 0.25
    W = h(wall)
    y_back = y_f - side * depth
    W.box((w, depth, ht + 1.0), (x, (y_f + y_back) / 2, z_b + (ht - 1.0) / 2), bevel=0.08)
    f = Face((x, y_f, 0), (0, side, 0))
    win = dict(win or {})
    ww = win.pop("w", w - 1.6)
    wh = win.pop("h", ht - 1.6)
    for wx in win_at:
        window(h, f, wx, z_b + 0.9, ww, wh, **win)
    if kind == "gable":
        rr = rise if rise is not None else (w / 2) * 0.95
        roof(h, x, (y_f + y_back) / 2, depth, w, gprof(w, z_t, rr, oh=0.45, lift=0.1),
             axis="y", ends=("gable", "gable"), verge=0.4, key=key, style=style, course=1.0, thick=0.35, kick=0.13,
             gables=(side < 0, side > 0), gable_key=wall, barge=barge, collide=False)
    else:
        # A shed dormer: one shallow plane from its eave back up into the main roof.
        P = h(key)
        e = z_t + 0.25
        back_z = prof_z(ri.prof if side > 0 else ri.back, inset + depth)
        plane_courses(P, V(x - w / 2 - 0.4, y_f + side * 0.7, e), V(x + w / 2 + 0.4, y_f + side * 0.7, e),
                      V(x - w / 2 - 0.4, y_back, back_z), V(x + w / 2 + 0.4, y_back, back_z), 3, 0.35, 0.13,
                      style, random.Random(5))
        for sx in (-1, 1):
            W.plate([(y_f, z_t - 0.2), (y_back, z_t - 0.2), (y_back, back_z - 0.3)], 0.5,
                    at=V(x + sx * (w / 2 - 0.25), 0, 0), r=G.rot(0, 0, 90))
    return f, z_b


def chimney(h, x, y, z0, z1, cw=2.2, cd=1.8, key="chimney", cap="trim", pots=2, pot_key=None):
    P = h(key)
    P.box((cw, cd, z1 - z0), (x, y, (z0 + z1) / 2), bevel=0.1)
    P.box((cw + 0.3, cd + 0.3, 0.4), (x, y, z1 - 1.4), bevel=0.08)
    C = h(cap)
    C.box((cw + 0.55, cd + 0.55, 0.38), (x, y, z1 + 0.15), bevel=0.08)
    C.box((cw + 0.15, cd + 0.15, 0.32), (x, y, z1 + 0.48), bevel=0.06)
    K = h(pot_key or key)
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * (cw / max(pots, 1)) * 0.9
        K.lathe([(0.0, 0.0), (0.36, 0.0), (0.3, 0.75), (0.38, 0.85), (0.38, 1.05), (0.24, 1.05), (0.24, 0.95),
                 (0.0, 0.95)], (px, y, z1 + 0.62), segments=8)


# --------------------------------------------------------------------------------------------------------------------
# Shop fronts, signs, lamps


def awning(h, f, s0, s1, z, depth=2.6, drop=1.3, keys=("awning", "awning2"), stripe=1.0, valance=0.55, rods="iron"):
    """A striped cloth awning on a wall, with a scalloped valance and iron stays."""
    n = max(2, round((s1 - s0) / stripe))
    for i in range(n):
        a, b = s0 + (s1 - s0) * i / n, s0 + (s1 - s0) * (i + 1) / n
        P = h(keys[i % 2])
        q = [f.pt(a, z, 0.05), f.pt(b, z, 0.05), f.pt(b, z - drop, depth), f.pt(a, z - drop, depth)]
        slab(P, q, 0.12)
        ze = z - drop
        r = (b - a) / 2
        pts = [(a, ze + 0.05), (b, ze + 0.05), (b, ze - valance)]
        pts += [((a + b) / 2 + math.cos(t) * r, ze - valance + math.sin(t) * r * 0.7)
                for t in linspace(0, -math.pi, 7)[1:-1]]
        pts += [(a, ze - valance)]
        f.plate(h(keys[(i + 1) % 2]), pts, depth - 0.08, depth + 0.02)
    I = h(rods)
    I.cylinder(0.09, 0.09, f.pt(s0, z - drop - 0.05, depth - 0.03), f.pt(s1, z - drop - 0.05, depth - 0.03),
               segments=6)
    f.box(I, s0 - 0.05, s1 + 0.05, z - 0.05, z + 0.3, -0.05, 0.25, bevel=0.04)
    for x in (s0 + 0.25, s1 - 0.25):
        I.cylinder(0.07, 0.07, f.pt(x, z - drop - 1.6, 0.05), f.pt(x, z - drop - 0.05, depth - 0.1), segments=6)


def icon(part, kind, c, ax, sd, scale=1.0):
    """A chunky shop-sign symbol centred on c, drawn in the plane of ax (across) and up, thick along sd."""
    Mi = Matrix((ax, sd, UP)).transposed().to_4x4()
    if Mi.to_3x3().determinant() < 0:
        sd = -sd
        Mi = Matrix((ax, sd, UP)).transposed().to_4x4()
    k = scale

    def P(x, z, y=0.0):
        return c + ax * x * k + sd * y * k + UP * z * k

    if kind == "bread":
        part.ball((0.8 * k, 0.32 * k, 0.42 * k), P(0, -0.05), r=Mi, segments=14, rings=8)
        for x in (-0.38, 0.0, 0.38):
            part.box((0.12 * k, 0.75 * k, 0.4 * k), P(x, 0.22), r=Mi @ G.rot(0, -30, 0))
    elif kind == "bottle":
        part.lathe([(0.0, 0.0), (0.42, 0.03), (0.5, 0.3), (0.44, 0.55), (0.16, 0.7), (0.14, 0.86), (0.2, 0.9),
                    (0.2, 0.98), (0.0, 1.0)], P(0, -0.75), P(0, 0.75), segments=12)
    elif kind == "key":
        part.torus(0.3 * k, 0.1 * k, P(-0.5, 0.0), r=Mi @ G.rot(90, 0, 0), segments=14, sides=6)
        part.box((1.2 * k, 0.24 * k, 0.2 * k), P(0.3, 0.0), r=Mi, bevel=0.04)
        part.box((0.18 * k, 0.24 * k, 0.45 * k), P(0.62, -0.25), r=Mi, bevel=0.03)
        part.box((0.18 * k, 0.24 * k, 0.3 * k), P(0.32, -0.18), r=Mi, bevel=0.03)
    elif kind == "boot":
        part.box((0.55 * k, 0.4 * k, 1.0 * k), P(-0.2, 0.25), r=Mi, bevel=0.1)
        part.ball((0.62 * k, 0.32 * k, 0.3 * k), P(0.2, -0.38), r=Mi, segments=12, rings=6)
        part.box((0.7 * k, 0.42 * k, 0.16 * k), P(-0.15, 0.76), r=Mi, bevel=0.05)
    elif kind == "scissors":
        for sgn in (-1, 1):
            part.torus(0.22 * k, 0.07 * k, P(-0.55, sgn * 0.28), r=Mi @ G.rot(90, 0, 0), segments=12, sides=5)
            stroke(part, P(-0.35, sgn * 0.2), P(0.75, -sgn * 0.12), sd, 0.16 * k, 0.24 * k)
        part.ball(0.1 * k, P(0.12, 0.0, 0.0), segments=8, rings=5)
    elif kind == "mug":
        part.lathe([(0.0, 0.0), (0.38, 0.0), (0.4, 0.9), (0.44, 1.0), (0.0, 1.0)], P(-0.1, -0.6), P(-0.1, 0.45),
                   segments=12)
        part.torus(0.26 * k, 0.07 * k, P(0.38, -0.08), r=Mi @ G.rot(90, 0, 0), segments=12, sides=5)
        part.ball((0.48 * k, 0.4 * k, 0.24 * k), P(-0.1, 0.5), r=Mi, segments=10, rings=6)
    elif kind == "fish":
        part.ball((0.7 * k, 0.24 * k, 0.36 * k), P(-0.1, 0.0), r=Mi, segments=12, rings=8)
        part.plate([(0.5, 0.0), (0.95, 0.38), (0.95, -0.38)], 0.2 * k, at=c, r=Mi @ Matrix.Diagonal((k, 1, k, 1)))
    elif kind == "hat":
        part.lathe([(0.0, 0.0), (0.8, 0.0), (0.8, 0.12), (0.42, 0.16), (0.4, 0.8), (0.0, 0.82)], P(0, -0.5),
                   P(0, 0.4), segments=14, scale=(1.0, 0.45))
    elif kind == "candle":
        part.cylinder(0.24 * k, 0.24 * k, P(0, -0.7), P(0, 0.35), segments=10)
        part.horn(P(0, 0.4), UP, 0.5 * k, 0.16 * k, segments=8, steps=4)
    elif kind == "ring":
        part.torus(0.45 * k, 0.12 * k, P(0, -0.15), r=Mi @ G.rot(90, 0, 0), segments=16, sides=6)
        part.gem(0.22 * k, P(0, 0.45), r=Mi, facets=6, height=1.2)


def hanging_sign(h, f, s, z, kind, length=3.2, bh=2.0, board="sign", paint="icon", iron="iron"):
    """An iron bracket sticking out of the wall with a board (and its symbol) hanging under it."""
    I = h(iron)
    f.box(I, s - 0.32, s + 0.32, z - 2.2, z + 0.35, -0.05, 0.12, bevel=0.04)
    I.cylinder(0.11, 0.11, f.pt(s, z, 0.0), f.pt(s, z, length), segments=8)
    I.cylinder(0.08, 0.08, f.pt(s, z - 1.95, 0.05), f.pt(s, z - 0.05, length * 0.6), segments=6)
    I.ball(0.2, f.pt(s, z, length + 0.1), segments=8, rings=6)
    I.torus(0.32, 0.06, f.pt(s, z - 0.42, 0.75), r=f.R @ G.rot(0, 90, 0), segments=12, sides=4)
    B = h(board)
    o0, o1 = 0.5, length - 0.2
    zb1 = z - 0.7
    zb0 = zb1 - bh
    for o in (o0 + 0.25, o1 - 0.25):
        I.cylinder(0.05, 0.05, f.pt(s, z - 0.08, o), f.pt(s, zb1 + 0.05, o), segments=5)
    f.box(B, s - 0.13, s + 0.13, zb0, zb1, o0, o1, bevel=0.06)
    f.box(I, s - 0.17, s + 0.17, zb1 - 0.14, zb1 + 0.02, o0 - 0.02, o1 + 0.02, bevel=0.03)
    f.box(I, s - 0.17, s + 0.17, zb0 - 0.02, zb0 + 0.14, o0 - 0.02, o1 + 0.02, bevel=0.03)
    icon(h(paint), kind, f.pt(s, (zb0 + zb1) / 2, (o0 + o1) / 2), f.n, f.u, scale=min(1.0, bh / 2.0) * 0.95)


def wall_lamp(h, f, s, z, iron="iron", glow="glow", arm=1.0):
    """An iron wall lantern hanging from a bracket (z = the bracket height)."""
    I = h(iron)
    f.box(I, s - 0.2, s + 0.2, z - 0.9, z + 0.45, -0.05, 0.1, bevel=0.03)
    I.cylinder(0.07, 0.07, f.pt(s, z + 0.2, 0.05), f.pt(s, z + 0.2, arm), segments=6)
    I.torus(0.26, 0.05, f.pt(s, z - 0.12, arm * 0.5), r=f.R @ G.rot(0, 90, 0), segments=10, sides=4)
    c = f.pt(s, z - 0.6, arm)
    I.cylinder(0.04, 0.04, c + UP * 0.45, f.pt(s, z + 0.2, arm), segments=4)
    I.lathe([(0.0, 0.0), (0.44, 0.0), (0.44, 0.08), (0.0, 0.45)], c + UP * 0.38, segments=4, roll=45)
    I.box((0.6, 0.6, 0.1), c - UP * 0.42, r=f.R, bevel=0.02)
    for sx in (-1, 1):
        for so in (-1, 1):
            I.box((0.08, 0.08, 0.8), c + f.u * 0.27 * sx + f.n * 0.27 * so, r=f.R)
    h(glow).box((0.46, 0.46, 0.72), c, r=f.R)
    I.ball(0.1, c + UP * 0.9, segments=6, rings=4)


def shop_window(h, f, s, z0, w, ht, frame="timber", panes=(4, 3), sill="trim", stall="timber", curtain="curtain"):
    """A wide display window with small panes over a panelled stall board. Returns its hole."""
    hole = window(h, f, s, z0, w, ht, frame=frame, fw=0.45, fd=0.4, panes=panes, curtain=curtain, drape="half",
                  sill=None)
    S = h(stall)
    f.box(S, s - w / 2 - 0.45, s + w / 2 + 0.45, z0 - 2.4, z0 - 0.43, -0.12, 0.3, bevel=0.06)
    n = max(2, round(w / 1.6))
    for i in range(n):
        a = s - w / 2 + w * i / n + 0.15
        b = s - w / 2 + w * (i + 1) / n - 0.15
        f.box(S, a, b, z0 - 2.15, z0 - 0.75, -0.1, 0.42, bevel=0.07)
    if sill:
        f.box(h(sill), s - w / 2 - 0.6, s + w / 2 + 0.6, z0 - 0.5, z0 - 0.2, -0.12, 0.62, bevel=0.06)
    return (hole[0], hole[1], z0 - 2.5, hole[3])


def pent(h, f, s0, s1, z, depth=1.8, drop=1.2, key="roof", style="slate", brackets="timber", n=2):
    """A small lean-to roof on brackets over a shop window or a landing (z = where it meets the wall)."""
    plane_courses(h(key), f.pt(s0, z - drop, depth), f.pt(s1, z - drop, depth), f.pt(s0, z, -0.1), f.pt(s1, z, -0.1),
                  n, 0.3, 0.13, style, random.Random(int(z * 10)))
    if brackets:
        B = h(brackets)
        k = max(1, round((s1 - s0) / 4.5))
        for i in range(k + 1):
            x = s0 + 0.35 + (s1 - s0 - 0.7) * i / k
            stroke(B, f.pt(x, z - drop - 1.5, 0.05), f.pt(x, z - drop - 0.12, depth - 0.45), f.u, 0.3, 0.3, bevel=0.04)


def railing(h, f, s0, s1, z, ht, o, key="iron", spacing=0.45, bar=0.1, top=0.2, rings=False):
    """A railing along f, o out from it: top and bottom rails and bars (or chunky balusters if bar is big)."""
    P = h(key)
    f.box(P, s0, s1, z + ht - top, z + ht, o - top * 0.6, o + top * 0.6, bevel=0.04)
    f.box(P, s0, s1, z + 0.2, z + 0.36, o - bar * 0.6, o + bar * 0.6)
    n = max(1, round((s1 - s0) / spacing))
    for i in range(n + 1):
        x = s0 + bar / 2 + (s1 - s0 - bar) * i / n
        f.box(P, x - bar / 2, x + bar / 2, z + 0.3, z + ht - top + 0.02, o - bar / 2, o + bar / 2)
        if rings and 0 < i < n and i % 6 == 3:
            P.torus(spacing * 0.42, 0.04, f.pt(x - (s1 - s0) / n / 2, z + (ht - top) * 0.55, o),
                    r=f.R @ G.rot(90, 0, 0), segments=8, sides=4)


def stepped_gable(h, f, S, zb, z0, rise, steps=5, wall="plaster", coping="trim", lift=0.3, finial="trim"):
    """A crow-stepped gable wall on face f (centred on s = 0, 1 stud thick behind the face) whose steps stand above a
    roof sloping from z0 at s = +-S/2 up to z0 + rise in the middle."""
    hw = S / 2

    def rz(s):
        return z0 + lift + rise * (1 - abs(s) / hw)

    sw = hw / (steps + 0.5)
    xs = [hw - i * sw for i in range(steps + 1)]
    tops = [rz(xs[i + 1]) + 0.9 for i in range(steps)]
    topc = rz(0) + 1.7
    right = []
    for i in range(steps):
        right += [(xs[i], tops[i]), (xs[i + 1], tops[i])]
    right.append((xs[-1], topc))
    left = [(-x, z) for x, z in reversed(right)]
    f.plate(h(wall), [(-hw, zb), (hw, zb)] + right + left, -1.0, 0.0)
    C = h(coping)
    for i in range(steps):
        for sgn in (1, -1):
            a, b = xs[i + 1] - 0.12, xs[i] + (0.15 if i else 0.0)
            f.box(C, sgn * a, sgn * b, tops[i] - 0.12, tops[i] + 0.36, -1.15, 0.16, bevel=0.07, full=True)
    f.box(C, -xs[-1] - 0.15, xs[-1] + 0.15, topc - 0.12, topc + 0.4, -1.15, 0.16, bevel=0.07, full=True)
    K = h(finial)
    K.lathe([(0.0, 0.0), (0.42, 0.0), (0.42, 0.3), (0.2, 0.45), (0.2, 0.75), (0.0, 0.8)],
            f.pt(0, topc + 0.38, -0.5), segments=10)
    K.ball(0.36, f.pt(0, topc + 1.45, -0.5), segments=10, rings=7)
    return topc


def bay(h, f, s, z0, z1, w, depth, wall="plaster", roof_key="roof", corbel="timber", posts="timber", win=None,
        rise=1.8, drop=1.8, wf=None, wins=True, levels=None, cap="roof", rail="iron"):
    """A three-sided bay (oriel) window on the wall: a body, windows on its facets, a hipped cap (or, with
    cap="flat", a slab with a railing round it) and a corbelled base. levels: [(window z0, height)] for bays that
    run through several storeys. Returns the facets as Faces."""
    wf = wf if wf is not None else w - 2 * depth
    Rb = Matrix((f.u, -UP, f.n)).transposed().to_4x4()

    def ring(grow, zz, squash=1.0):
        d_ = depth * squash
        pts = [(s - w / 2 - grow, -0.3), (s + w / 2 + grow, -0.3), (s + w / 2 + grow, 0.0),
               (s + wf / 2 + grow * 0.6, d_ + grow), (s - wf / 2 - grow * 0.6, d_ + grow), (s - w / 2 - grow, 0.0)]
        return [f.pt(a, zz, o) for a, o in pts]

    h(wall).plate([(a, o) for a, o in [(s - w / 2, -0.3), (s + w / 2, -0.3), (s + w / 2, 0.0), (s + wf / 2, depth),
                                        (s - wf / 2, depth), (s - w / 2, 0.0)]], z1 - z0,
                  at=f.pt(0, (z0 + z1) / 2, 0), r=Rb)
    if cap == "roof":
        h(roof_key).loft([ring(0.45, z1 - 0.05), ring(0.45, z1 + 0.25), ring(0.2, z1 + rise * 0.6, 0.55),
                          ring(0.0, z1 + rise, 0.02)])
    else:
        h(cap).loft([ring(0.4, z1 - 0.05), ring(0.4, z1 + 0.5), ring(0.25, z1 + 0.62)])
    h(corbel).loft([ring(0.12, z0 + 0.25), ring(0.12, z0 - 0.35), ring(0.0, z0 - drop * 0.6, 0.45),
                    ring(-0.2, z0 - drop, 0.05)])
    side = math.hypot((w - wf) / 2, depth)
    facets = [(Face(f.pt(s, 0, depth), f.n), wf)]
    for sgn in (1, -1):
        nrm = (f.u * depth * sgn + f.n * (w - wf) / 2).normalized()
        facets.append((Face(f.pt(s + sgn * (w + wf) / 4, 0, depth / 2), nrm), side))
    if cap != "roof" and rail:
        for fc, fw_ in facets:
            railing(h, fc, -fw_ / 2 - 0.1, fw_ / 2 + 0.1, z1 + 0.6, 2.8, 0.15, key=rail, spacing=0.4, bar=0.1,
                    top=0.2)
    P = h(posts)
    for sgn in (1, -1):
        for a, o in ((s + sgn * wf / 2, depth), (s + sgn * w / 2, 0.0)):
            c = f.pt(a, (z0 + z1) / 2, o)
            P.box((0.42, 0.42, z1 - z0 + 0.1), c, r=f.R @ G.rot(0, 0, 45 * sgn if o > 0 else 0), bevel=0.06)
    if wins:
        win = dict(win or {})
        wz0 = win.pop("z0", z0 + 1.2)
        wh = win.pop("h", z1 - z0 - 2.4)
        for lz, lh in (levels or [(wz0, wh)]):
            for fc, fw_ in facets:
                window(h, fc, 0, lz, fw_ - 1.3, lh, **win)
    return facets


def turret(h, c, r, z0, z1, sides=8, wall="plaster", roof_key="roof", rise=10.0, flare=0.8, corbel="trim",
           drop=3.5, bands="trim", band_z=(), roll=None, finial="iron", courses=6):
    """A polygonal (or, with many sides, round) turret on a corbel, with a stepped spire roof."""
    c = V(c)
    roll = 180.0 / sides if roll is None else roll
    h(wall).lathe([(0.0, 0.0), (r, 0.0), (r, 1.0), (0.0, 1.0)], c + UP * z0, c + UP * z1, segments=sides, roll=roll)
    B = h(bands)
    for zz in band_z:
        B.lathe([(0.0, 0.0), (r + 0.3, 0.0), (r + 0.3, 1.0), (0.0, 1.0)], c + UP * zz, c + UP * (zz + 0.5),
                segments=sides, roll=roll)
    if drop > 0:
        h(corbel).lathe([(0.0, 0.0), (0.45, 0.0), (r * 0.55, 0.45), (r * 0.8, 0.7), (r + 0.2, 0.92), (r + 0.2, 1.0),
                         (0.0, 1.0)], c + UP * (z0 - drop), c + UP * (z0 + 0.4), segments=sides, roll=roll)
    prof = [(0.0, 0.0), (r + flare, 0.0)]
    for i in range(courses):
        t0, t1 = i / courses, (i + 1) / courses
        rad0 = (r + flare) * (1 - t0) ** 1.15
        rad1 = (r + flare) * (1 - t1) ** 1.15
        prof += [(rad0 + 0.22, t0 * rise + 0.02), (rad1 + 0.02, t1 * rise - 0.01)]
    prof.append((0.0, rise))
    h(roof_key).lathe(prof, c + UP * (z1 - 0.3), segments=sides, roll=roll)
    if finial:
        K = h(finial)
        K.lathe([(0.0, 0.0), (0.3, 0.0), (0.18, 0.5), (0.3, 0.8), (0.12, 1.1), (0.08, 2.6), (0.0, 2.9)],
                c + UP * (z1 - 0.3 + rise - 0.3), segments=8)
        K.ball(0.34, c + UP * (z1 + rise + 0.55), segments=10, rings=7)
    out = []
    for i in range(sides):
        a = math.radians(roll) + (i + 0.5) * TAU / sides
        d = V(math.cos(a), math.sin(a), 0)
        out.append(Face(c + d * r * math.cos(math.pi / sides), d))
    return out


def weathervane(h, at, key="iron", accent="icon"):
    I = h(key)
    at = V(at)
    I.cylinder(0.09, 0.09, at, at + UP * 3.4, segments=6)
    I.ball(0.26, at + UP * 1.2, segments=8, rings=6)
    for d in (V(1, 0, 0), V(0, 1, 0)):
        I.cylinder(0.05, 0.05, at + UP * 1.9 - d * 0.9, at + UP * 1.9 + d * 0.9, segments=4)
    I.cylinder(0.06, 0.06, at + UP * 2.9 - V(1.3, 0, 0), at + UP * 2.9 + V(1.1, 0, 0), segments=5)
    I.horn(at + UP * 2.9 + V(1.05, 0, 0), (1, 0, 0), 0.6, 0.22, segments=4, steps=2)
    h(accent).plate([(-1.4, 2.5), (-0.6, 2.75), (-0.6, 3.25), (-1.4, 3.5), (-1.1, 3.0)], 0.08, at=at,
                    r=G.rot(0, 0, 0))


def anchor(h, f, s, z, key="iron"):
    """A wrought-iron wall anchor (the end of a tie beam) in an S shape."""
    I = h(key)
    f.box(I, s - 0.09, s + 0.09, z - 0.75, z + 0.75, 0.0, 0.16)
    I.torus(0.22, 0.06, f.pt(s + 0.2, z + 0.7, 0.1), r=f.R @ G.rot(90, 0, 0), segments=10, sides=4)
    I.torus(0.22, 0.06, f.pt(s - 0.2, z - 0.7, 0.1), r=f.R @ G.rot(90, 0, 0), segments=10, sides=4)
    I.ball(0.15, f.pt(s, z, 0.14), segments=8, rings=5)


# --------------------------------------------------------------------------------------------------------------------
# Classical pieces for the wealthy quarter


def rusticate(h, f, s0, s1, z0, z1, holes=(), seed=1):
    """Rusticated base: long limestone blocks with deep chamfered joints."""
    masonry(h, f, s0, s1, z0, z1, holes, key="stone", row=1.45, blk=(3.0, 5.2), out=0.24, gap=0.16, bevel=0.16,
            seed=seed, jitter=0.0)


def ashlar(h, f, s0, s1, z0, z1, holes=(), seed=1):
    """Smooth ashlar: big limestone blocks with fine joints."""
    masonry(h, f, s0, s1, z0, z1, holes, key="stone", row=2.2, blk=(4.0, 6.6), out=0.08, gap=0.05, bevel=0.05,
            seed=seed, jitter=0.0)


def column(h, base, top_z, r, key="trim", cap="gold", plinth="trim"):
    """A round column on a square plinth: a moulded base, a slightly tapering shaft, a capital and an abacus."""
    b = V(base)
    ht = top_z - b.z
    if plinth:
        h(plinth).box((2.7 * r, 2.7 * r, 0.55), b + UP * 0.275, bevel=0.07)
        b = b + UP * 0.55
        ht -= 0.55
    h(key).lathe([(0.0, 0.0), (1.3 * r, 0.0), (1.3 * r, 0.14), (1.08 * r, 0.3), (1.16 * r, 0.4), (r, 0.55),
                  (r * 0.98, ht * 0.4), (r * 0.86, ht - 0.95), (0.0, ht - 0.95)], b, segments=10)
    C = h(cap)
    C.lathe([(0.0, 0.0), (0.9 * r, 0.0), (0.98 * r, 0.14), (1.3 * r, 0.5), (1.34 * r, 0.6), (0.0, 0.6)],
            b + UP * (ht - 0.98), segments=10)
    C.box((2.9 * r, 2.9 * r, 0.4), b + UP * (ht - 0.2), bevel=0.06)


def pilaster(h, f, s, z0, z1, w=1.3, out=0.32, key="trim", cap=None):
    """A flat pilaster with a base and a capital."""
    P = h(key)
    f.box(P, s - w / 2 - 0.18, s + w / 2 + 0.18, z0, z0 + 0.6, -0.1, out + 0.14, bevel=0.06)
    f.box(P, s - w / 2, s + w / 2, z0 + 0.55, z1 - 0.7, -0.1, out, bevel=0.06)
    f.box(h(cap or key), s - w / 2 - 0.22, s + w / 2 + 0.22, z1 - 0.72, z1, -0.1, out + 0.2, bevel=0.06)


def balustrade(h, f, s0, s1, z, ht=2.6, o=0.0, key="trim", spacing=1.0, depth=0.9, ends=True):
    """A stone balustrade: plinth, vase-shaped balusters, a coping and end posts."""
    P = h(key)
    f.box(P, s0, s1, z, z + 0.36, o - depth / 2, o + depth / 2, bevel=0.06, full=True)
    f.box(P, s0, s1, z + ht - 0.42, z + ht, o - depth / 2 - 0.1, o + depth / 2 + 0.1, bevel=0.07, full=True)
    n = max(1, round((s1 - s0) / spacing))
    for i in range(n):
        x = s0 + (s1 - s0) * (i + 0.5) / n
        P.lathe([(0.0, 0.0), (0.24, 0.0), (0.15, 0.2), (0.3, 0.5), (0.14, 0.84), (0.22, 1.0), (0.0, 1.0)],
                f.pt(x, z + 0.34, o), f.pt(x, z + ht - 0.4, o), segments=6)
    if ends:
        for x in (s0, s1 - 0.75):
            f.box(P, x, x + 0.75, z, z + ht + 0.05, o - depth / 2 - 0.05, o + depth / 2 + 0.05, bevel=0.06, full=True)


def console(h, key, f, s, z_top, depth=1.6, height=2.0, width=0.7):
    """A scroll bracket (console) under a balcony or cornice: deep at the top, curling back to the wall below."""

    def fn(u, v, w_):
        return f.pt(s + (v - 0.5) * width, z_top - height + height * u, -0.1 + w_ * depth * (0.28 + 0.72 * u ** 0.6))

    warp_box(h(key), (height, width, depth), fn, bevel=0.0, cuts=2)
    h(key).torus(0.22, 0.09, f.pt(s, z_top - height + 0.35, 0.42), r=f.R @ G.rot(0, 90, 0), segments=6, sides=4)


def balcony(h, f, s0, s1, z, depth=1.8, slab="trim", rail="iron", consoles=3, rings=True, sides=True, rail_h=3.0):
    """A stone balcony slab on consoles with an iron railing (z = the balcony floor)."""
    P = h(slab)
    f.box(P, s0, s1, z - 0.55, z, -0.1, depth, bevel=0.08, full=True)
    f.box(P, s0 + 0.2, s1 - 0.2, z - 0.9, z - 0.5, -0.1, depth - 0.3, bevel=0.06)
    for i in range(consoles):
        x = s0 + 0.6 + (s1 - s0 - 1.2) * i / max(consoles - 1, 1)
        console(h, slab, f, x, z - 0.85, depth=depth - 0.45, height=1.8, width=0.55)
    o = depth - 0.22
    railing(h, f, s0 + 0.1, s1 - 0.1, z, rail_h, o, key=rail, spacing=0.4, bar=0.1, top=0.2, rings=rings)
    if sides:
        railing(h, f.side(s0 + 0.1, -1), 0.05, o, z, rail_h, 0.0, key=rail, spacing=0.4, bar=0.1, top=0.2)
        railing(h, f.side(s1 - 0.1, 1), -o, -0.05, z, rail_h, 0.0, key=rail, spacing=0.4, bar=0.1, top=0.2)


def star(h, f, s, z, r, o0, o1, key="gold", points=8):
    """A flat many-pointed star (a sunburst emblem) on a wall."""
    pts = []
    for k in range(points * 2):
        a = math.pi / 2 + math.pi * k / points
        rr = r if k % 2 == 0 else r * 0.45
        pts.append((s + math.cos(a) * rr, z + math.sin(a) * rr))
    f.plate(h(key), pts, o0, o1)
    h(key).gem(r * 0.3, f.pt(s, z, o1), r=f.R @ G.rot(90, 0, 0), facets=8, height=0.6)


def banner(h, f, s, z, length=5.5, width=1.9, key="blue", trim="gold"):
    """A swallow-tailed cloth banner hanging from a gold rod, with a gold stripe and star."""
    T = h(trim)
    o = 0.55
    a, b = s - width / 2 - 0.35, s + width / 2 + 0.35
    T.cylinder(0.1, 0.1, f.pt(a, z, o), f.pt(b, z, o), segments=8)
    for x in (a, b):
        T.ball(0.17, f.pt(x, z, o), segments=8, rings=5)
        T.cylinder(0.06, 0.06, f.pt(x + (0.2 if x < s else -0.2), z, 0.0), f.pt(x + (0.2 if x < s else -0.2), z, o),
                   segments=5)
    hw = width / 2
    zb = z - length
    f.plate(h(key), [(s - hw, z - 0.1), (s + hw, z - 0.1), (s + hw, zb), (s, zb + 0.9), (s - hw, zb)], o - 0.06,
            o + 0.06)
    f.box(T, s - hw, s + hw, z - 0.85, z - 0.55, o, o + 0.1)
    star(h, f, s, z - length * 0.48, 0.62, o, o + 0.12, key=trim, points=6)


def post_lamp(h, at, ht=4.6, key="iron", glow="glow", cap="gold"):
    """A street lamp post with a glass lantern."""
    a = V(at)
    I = h(key)
    I.lathe([(0.0, 0.0), (0.45, 0.0), (0.45, 0.3), (0.24, 0.5), (0.15, 0.85), (0.12, ht - 1.4), (0.22, ht - 1.25),
             (0.3, ht - 1.12), (0.0, ht - 1.12)], a, segments=8)
    c = a + UP * (ht - 0.6)
    h(glow).box((0.58, 0.58, 0.85), c)
    for sx in (-1, 1):
        for sy in (-1, 1):
            I.box((0.08, 0.08, 0.95), c + V(sx * 0.31, sy * 0.31, 0))
    h(cap).lathe([(0.0, 0.0), (0.56, 0.0), (0.56, 0.08), (0.0, 0.6)], c + UP * 0.45, segments=4, roll=45)
    h(cap).ball(0.14, c + UP * 1.15, segments=8, rings=5)


def cresting(h, p0, p1, key="iron", spacing=1.4, ht=0.9):
    """A row of little iron spears along a roof edge."""
    I = h(key)
    p0, p1 = V(p0), V(p1)
    I.cylinder(0.06, 0.06, p0 + UP * ht * 0.5, p1 + UP * ht * 0.5, segments=4)
    n = max(1, round((p1 - p0).length / spacing))
    for i in range(n + 1):
        p = p0.lerp(p1, i / n)
        I.cylinder(0.05, 0.05, p, p + UP * ht, segments=4)
        I.horn(p + UP * ht, UP, 0.32, 0.1, segments=4, steps=2)


def urn(h, at, key="trim", k=1.0):
    h(key).lathe([(0.0, 0.0), (0.5 * k, 0.0), (0.5 * k, 0.2 * k), (0.24 * k, 0.35 * k), (0.56 * k, 0.8 * k),
                  (0.44 * k, 1.2 * k), (0.28 * k, 1.3 * k), (0.34 * k, 1.42 * k), (0.1 * k, 1.6 * k), (0.0, 1.75 * k)],
                 V(at), segments=10)


def grand_door(h, f, s, z0, w=4.4, ht=9.0, top="arch", steps=4, surround="pilaster", lamps="wall", leaf="door",
               step_depth=0.85):
    """A double panelled front door with a gold-rayed fanlight, a marble frame and keystone, pilasters or columns
    with an entablature, steps and lamps. Returns its hole."""
    hole = door(h, f, s, z0, w, ht, top=top, double=True, panels=True, transom="gold" if top != "flat" else None,
                frame="trim", fw=0.6, fd=0.45, gold="gold", keystone="trim", steps=steps, step_key="found",
                step_depth=step_depth, knob="gold", leaf=leaf)
    s0, s1 = s - w / 2 - 0.6, s + w / 2 + 0.6
    zt = z0 + ht + 0.6
    T = h("trim")
    if surround == "pilaster":
        for x in (s0 - 0.85, s1 + 0.85):
            pilaster(h, f, x, z0, zt + 0.7, w=1.1, out=0.42, cap="gold")
        f.box(T, s0 - 1.6, s1 + 1.6, zt + 0.7, zt + 1.5, -0.1, 0.78, bevel=0.08)
        f.box(T, s0 - 1.85, s1 + 1.85, zt + 1.5, zt + 1.85, -0.1, 1.0, bevel=0.06)
    elif surround == "column":
        for x in (s0 - 1.0, s1 + 1.0):
            column(h, f.pt(x, z0, 1.0), zt + 0.7, 0.5)
        f.box(T, s0 - 1.8, s1 + 1.8, zt + 0.7, zt + 1.6, -0.1, 1.65, bevel=0.08, full=True)
        f.box(T, s0 - 2.0, s1 + 2.0, zt + 1.6, zt + 1.95, -0.1, 1.85, bevel=0.06, full=True)
    if lamps == "wall":
        for x in (s0 - 2.4, s1 + 2.4):
            wall_lamp(h, f, x, z0 + 6.4, arm=0.95)
    elif lamps == "post":
        for x in (s0 - 1.3, s1 + 1.3):
            post_lamp(h, f.pt(x, 0.0, steps * step_depth + 0.2), ht=4.8)
    return (min(hole[0], s0 - 2.0), max(hole[1], s1 + 2.0), hole[2], zt + 2.0)


def arcade(h, f, s0, s1, bays, z_spring, r, z_top, o0, o1, key="stone", vous="trim", keystone="gold"):
    """A wall from z_spring to z_top with round arches (centred on `bays`, radius r) cut into its bottom: the front
    of an arcade or loggia, with stone voussoirs and keystones."""
    pts = [(s0, z_spring)]
    for c in bays:
        pts += [(c + r * math.cos(a), z_spring + r * math.sin(a)) for a in linspace(math.pi, 0, 9)]
    pts += [(s1, z_spring), (s1, z_top), (s0, z_top)]
    f.plate(h(key), pts, o0, o1)
    for c in bays:
        arch_band(h(vous), f, "arch", c, 2 * r, z_spring + r, 0.0, 0.75, o0, o1 + 0.14, n=5, bevel=0.07)
        if keystone:
            f.box(h(keystone), c - 0.35, c + 0.35, z_spring + r - 0.2, z_spring + r + 1.05, o0, o1 + 0.3, bevel=0.06)


def clock(h, f, s, z, r, face="trim", gold="gold"):
    """A clock face: a marble disc in a gold ring with hour marks and hands."""
    f.plate(h(face), [(s + math.cos(a) * r, z + math.sin(a) * r) for a in linspace(0, TAU, 21)[:-1]], 0.0, 0.25)
    Gd = h(gold)
    Gd.torus(r + 0.1, 0.16, f.pt(s, z, 0.25), r=f.R @ G.rot(90, 0, 0), segments=20, sides=5)
    for k in range(12):
        a = TAU * k / 12
        m = 0.22 if k % 3 == 0 else 0.11
        cs, cz = s + math.cos(a) * r * 0.8, z + math.sin(a) * r * 0.8
        f.box(Gd, cs - m, cs + m, cz - m, cz + m, 0.2, 0.36)
    f.stroke(Gd, (s, z - 0.15), (s, z + r * 0.72), 0.18, 0.28, 0.42)
    f.stroke(Gd, (s - 0.1, z + 0.05), (s + r * 0.5, z - r * 0.22), 0.24, 0.3, 0.46)
    Gd.ball(0.2, f.pt(s, z, 0.45), segments=8, rings=5)


def pinnacle(h, at, w=0.9, ht=3.2, key="trim", tip="gold"):
    """A gothic pinnacle: a square shaft and a tall pyramid with a gold knob."""
    a = V(at)
    h(key).box((w, w, ht * 0.45), a + UP * ht * 0.225, bevel=0.06)
    h(key).lathe([(0.0, 0.0), (w * 0.78, 0.0), (0.0, 1.0)], a + UP * ht * 0.45, a + UP * ht, segments=4, roll=45)
    h(tip).ball(0.2, a + UP * (ht + 0.12), segments=8, rings=5)


def bush(h, at, r, key="leaves", seed=1, sub=1):
    L = h(key)
    L.jitter(L.ico((r, r, r * 0.9), V(at), subdivisions=sub), r * 0.1, seed=seed)


def tree(h, at, ht=4.6, r=1.6, seed=1):
    """A small clipped tree: a trunk and a two-lump crown."""
    a = V(at)
    h("timber").cylinder(0.22, 0.16, a, a + UP * (ht - r), segments=6)
    bush(h, a + UP * (ht - r * 0.7), r, seed=seed)
    bush(h, a + UP * (ht - r * 0.2) + V(0.3, -0.2, 0), r * 0.7, seed=seed + 1, sub=0)


# --------------------------------------------------------------------------------------------------------------------
# Outskirts houses (CityOuter)


def outer_a():
    """Narrow merchant's house: a stone ground floor, two jettied timber-framed storeys and a steep front gable with
    a hoist beam over the loft door. Red clay tiles."""
    w, d = 14.0, 18.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseA", "CityOuter", w, d)
    h.alias("frame", "timber")
    h.plinth(0.8)
    h.box("mortar", -hw, hw, -hd, hd, 0.7, 11.0, bevel=0.08)
    F0 = h.front
    holes = [
        door(h, F0, -3.1, 0.8, 4.2, 8.2, top="arch", frame="timber", voussoirs="trim", keystone="trim", steps=2),
        window(h, F0, 3.0, 3.6, 3.4, 4.6, panes=(2, 2), lintel="trim", shutters="shutter", flower=True),
    ]
    masonry(h, F0, -hw, hw, 0.8, 11.0, holes, seed=2)
    wall_lamp(h, F0, 0.2, 8.4)
    # Back: stone with a back door and two small windows.
    B0 = h.back
    holes = [door(h, B0, 3.5, 0.8, 4.0, 7.8, steps=2),
             window(h, B0, -3.0, 4.0, 3.2, 3.8, panes=(2, 2), lintel="trim", drape="closed")]
    masonry(h, B0, -hw, hw, 0.8, 11.0, holes, seed=3)
    # Jettied upper storeys.
    y1, y2 = hd + 0.9, hd + 1.8
    for (ya, yb, za, zb, key) in ((hd, y1, 11.0, 20.6, "plaster"), (y1, y2, 20.6, 30.0, "plaster")):
        h.box(key, -hw, hw, -hd, yb, za, zb, bevel=0.1)
        jetty(h, ya, yb, za, -hw, hw)
        f = face_y(yb)
        wins = [(-3.5, 2.8, za + 2.6, za + 7.0), (3.5, 2.8, za + 2.6, za + 7.0)]
        for ws, ww, wz0, wz1 in wins:
            window(h, f, ws, wz0, ww, wz1 - wz0, panes=(2, 3), sill="timber", shutters="shutter",
                   flower=(za < 15), drape="open")
        frame_storey(h, f, -hw, hw, za, zb, wins, pattern="x" if za < 15 else "v", low="x")
        bwins = [(-3.0, 2.8, za + 2.8, za + 6.8), (3.0, 2.8, za + 2.8, za + 6.8)]
        for ws, ww, wz0, wz1 in bwins:
            window(h, h.back, ws, wz0, ww, wz1 - wz0, panes=(2, 2), sill="timber", drape="closed")
        frame_storey(h, h.back, -hw, hw, za, zb, bwins, pattern="grid", low=None)
    # Steep front gable with the hoist.
    zt = 30.0
    rise = 12.5
    ri = roof(h, 0, (y2 - hd) / 2, d + 1.8, w, gprof(w, zt, rise, oh=-0.25, lift=0.3), axis="y", verge=1.2,
              style="clay", barge="timber", gable_key="plaster", seed=4)
    fg = face_y(y2)
    apex = zt + 0.3 + rise - 0.5
    k = rise / (w / 2)

    def line(s):
        return apex - abs(s) * k

    window(h, fg, 0, zt + 1.4, 3.0, 3.4, panes=(2, 2), sill="timber", drape="open")
    window(h, fg, 0, zt + 6.0, 2.3, 3.0, closed=True, shutters="door", sill="timber")
    posts = [-3.2, 3.2]
    rails = [(zt + 5.4, -line(zt + 5.4), 0)]
    P = h("timber")
    fg.box(P, -hw + 0.3, hw - 0.3, zt, zt + 0.5, -0.1, 0.21, bevel=0.06)
    for s in posts:
        fg.box(P, s - 0.25, s + 0.25, zt + 0.45, line(s) - 0.2, -0.1, 0.17, bevel=0.05)
    zc = zt + 5.3
    sc = (apex - zc) / k
    fg.box(P, -sc + 0.2, sc - 0.2, zc - 0.22, zc + 0.22, -0.1, 0.15, bevel=0.05)
    for sgn in (-1, 1):
        fg.stroke(P, (sgn * 3.45, zt + 0.6), (sgn * 5.6, line(5.6) - 0.3), 0.42, -0.1, 0.16)
        fg.stroke(P, (sgn * 2.95, zt + 0.6), (sgn * 1.85, zt + 4.9), 0.42, -0.1, 0.16)
    del rails
    # Back gable: a small window, a king post and a collar.
    bg = face_y(-hd, -1)
    window(h, bg, 0, zt + 2.0, 2.6, 3.2, panes=(2, 2), sill="timber", drape="closed")
    bg.box(P, -hw + 0.3, hw - 0.3, zt, zt + 0.5, -0.1, 0.21, bevel=0.06)
    bg.box(P, -sc + 0.2, sc - 0.2, zc + 0.6, zc + 1.04, -0.1, 0.15, bevel=0.05)
    bg.box(P, -0.25, 0.25, zc + 1.0, apex - 0.3, -0.1, 0.17, bevel=0.05)
    for sgn in (-1, 1):
        bg.box(P, sgn * 3.0 - 0.25, sgn * 3.0 + 0.25, zt + 0.45, line(3.0) - 0.2, -0.1, 0.17, bevel=0.05)
    # Hoist beam with a pulley and rope.
    zh = zt + 10.0
    fg.box(P, -0.32, 0.32, zh - 0.32, zh + 0.32, -0.3, 3.2, bevel=0.06)
    stroke(P, fg.pt(0, zh - 2.0, 0.05), fg.pt(0, zh - 0.3, 1.7), fg.u, 0.3, 0.3, bevel=0.04)
    I = h("iron")
    I.torus(0.42, 0.1, fg.pt(0, zh - 0.75, 2.75), r=fg.R @ G.rot(0, 90, 0), segments=14, sides=5)
    h("timber").cylinder(0.07, 0.07, fg.pt(0.08, zh - 1.1, 3.17), fg.pt(0.08, zh - 5.8, 3.17), segments=5)
    I.torus(0.22, 0.06, fg.pt(0.08, zh - 6.05, 3.17), r=fg.R @ G.rot(0, 90, 0), segments=10, sides=4)
    chimney(h, -hw + 1.4, -3.5, zt + 3, apex + 2.6, cw=2.0, cd=2.6, pots=2)
    h.solid(-hw, hw, -hd, hd, -2, 11.0)
    h.solid(-hw, hw, -hd, y1, 11.0, 20.6)
    h.solid(-hw, hw, -hd, y2, 20.6, zt)
    return h.m


def outer_b():
    """Corner bakery: stone shop floor under a long striped awning, a jettied timber-framed upper floor in ochre,
    a slate roof hipped over the corner with three dormers, and a big oven chimney. Corner on +X."""
    w, d = 28.0, 18.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseB", "CityOuter", w, d)
    h.alias("frame", "timber")
    h.set("plaster", OCHRE)
    h.set("roof", SLATE, "Slate")
    h.set("ridge", G.shade(SLATE, 0.75), "Slate")
    h.set("shutter", BLUE_SH)
    h.set("icon", (222, 168, 96))
    h.plinth(0.9, right=0.3)
    h.box("mortar", -hw, hw, -hd, hd, 0.8, 11.0, bevel=0.08)
    F0 = h.front
    holes = [
        door(h, F0, -11.3, 0.9, 3.8, 7.8, steps=2, lintel="trim", planks=4),
        shop_window(h, F0, -4.3, 3.6, 6.4, 5.2),
        door(h, F0, 1.0, 0.9, 3.6, 8.0, panels=True, frame="timber", steps=2, knob="iron"),
        shop_window(h, F0, 7.6, 3.6, 7.6, 5.2),
    ]
    masonry(h, F0, -hw, hw, 0.9, 11.0, holes, seed=5)
    quoins(h, F0, [hw], 0.9, 11.0)
    awning(h, F0, -8.0, 12.6, 10.6, depth=3.0, drop=1.5)
    hanging_sign(h, h.front, 12.9, 10.2, "bread", length=3.4, bh=2.3)
    # Corner side (+X): stone with two windows below, framing above.
    R0 = h.right
    holes = [window(h, R0, -4.0, 3.8, 3.4, 4.4, panes=(2, 2), lintel="trim", shutters="shutter"),
             window(h, R0, 3.6, 3.8, 3.4, 4.4, panes=(2, 2), lintel="trim", shutters="shutter")]
    masonry(h, R0, -hd, hd, 0.9, 11.0, holes, seed=6)
    quoins(h, R0, [-hd, hd], 0.9, 11.0)
    holes = [window(h, h.back, -6.0, 4.2, 3.2, 4.0, drape="closed", lintel="trim"),
             door(h, h.back, 6.0, 0.9, 4.0, 7.6, steps=2, lintel="trim"),
             window(h, h.back, 0.0, 4.2, 3.2, 4.0, drape="closed", lintel="trim")]
    masonry(h, h.back, -hw, hw, 0.9, 11.0, holes, seed=7)
    # Jettied upper floor (front only).
    y1 = hd + 0.9
    za, zb = 11.0, 20.8
    h.box("plaster", -hw, hw, -hd, y1, za, zb, bevel=0.1)
    jetty(h, hd, y1, za, -hw, hw)
    f1 = face_y(y1)
    wins = [(x, 3.0, za + 2.5, za + 6.9) for x in (-10.0, -3.4, 3.4, 10.0)]
    for ws, ww, wz0, wz1 in wins:
        window(h, f1, ws, wz0, ww, wz1 - wz0, panes=(2, 3), sill="timber", shutters="shutter",
               flower=abs(ws) < 5, drape="open")
    frame_storey(h, f1, -hw, hw, za, zb, wins, pattern="k", low="x")
    fr = Face((hw, 0.45, 0), (1, 0, 0))
    rwins = [(-3.6, 3.0, za + 2.5, za + 6.9), (3.6, 3.0, za + 2.5, za + 6.9)]
    for ws, ww, wz0, wz1 in rwins:
        window(h, fr, ws, wz0, ww, wz1 - wz0, panes=(2, 3), sill="timber", shutters="shutter")
    frame_storey(h, fr, -hd - 0.45, hd + 0.45 - 0.0, za, zb, rwins, pattern="k", low="v")
    bwins = [(x, 2.8, za + 2.7, za + 6.7) for x in (-9.0, 0.0, 9.0)]
    for ws, ww, wz0, wz1 in bwins:
        window(h, h.back, ws, wz0, ww, wz1 - wz0, panes=(2, 2), sill="timber", drape="closed")
    frame_storey(h, h.back, -hw, hw, za, zb, bwins, pattern=None, low=None)
    # Roof: parapet gable on the party wall (-X), hip over the corner (+X).
    S = d + 0.9
    ri = roof(h, 0, 0.45, w, S, gprof(S, zb, 9.0, oh=1.1, lift=0.3), axis="x", ends=("gable", "hip"),
              parapet=(True, False), style="slate", gable_key="plaster", seed=8)
    for x in (-8.5, 0.0, 6.5):
        dormer(h, ri, x, 2.6, 4.2, 5.0, wall="plaster", style="slate", barge="timber",
               win={"panes": (2, 2), "sill": "timber", "drape": "open", "frame": "timber"})
    dormer(h, ri, -4.0, 2.6, 4.2, 5.0, side=-1, wall="plaster", style="slate", barge="timber",
           win={"panes": (2, 2), "sill": "timber", "drape": "closed"})
    chimney(h, 4.0, -5.2, zb, ri.z_top + 3.2, cw=3.4, cd=2.6, pots=3)
    chimney(h, -hw + 1.3, 1.0, zb, ri.z_top + 1.6, cw=1.8, cd=2.2, pots=1)
    h.solid(-hw, hw, -hd, hd, -2, za)
    h.solid(-hw, hw, -hd, y1, za, zb)
    return h.m


def outer_c():
    """Stone rowhouse: coursed stone with quoins, a central door under a pedimented hood, flower boxes and blue
    shutters, a red clay roof between coped party-wall gables that carry the chimneys."""
    w, d = 18.0, 16.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseC", "CityOuter", w, d)
    h.set("frame", (236, 232, 222), "Wood", name="Frames")
    h.set("shutter", BLUE_SH)
    h.set("door", (70, 100, 140), "WoodPlanks")
    h.plinth(1.2)
    zt = 20.5
    h.box("mortar", -hw, hw, -hd, hd, 1.1, zt, bevel=0.08)
    F0 = h.front
    holes = [door(h, F0, 0, 1.2, 4.0, 8.0, panels=True, lintel="trim", ped="trim", steps=3, knob="iron",
                  frame="trim", fw=0.55)]
    for x in (-5.2, 5.2):
        holes.append(window(h, F0, x, 3.6, 3.2, 5.0, panes=(2, 3), lintel="trim", keystone="trim",
                            flower=True, frame="frame", fw=0.3))
    for x in (-5.2, 0.0, 5.2):
        holes.append(window(h, F0, x, 13.0, 3.2, 4.8, panes=(2, 3), lintel="trim", keystone="trim",
                            flower=True, frame="frame", fw=0.3, drape="open" if x else "closed"))
    band(h, F0, -hw, hw, 11.2, ht=0.55, out=0.4)
    holes.append((-hw, hw, 11.1, 11.8))
    masonry(h, F0, -hw + 1.6, hw - 1.6, 1.2, zt, holes, seed=9, row=1.05, blk=(1.3, 2.4))
    quoins(h, F0, [-hw, hw], 1.2, zt, long=1.8, short=1.15)
    cornice(h, F0, -hw, hw, zt - 0.2, depth=0.9, ht=1.0, steps=2, dentils="trim", dent=0.45)
    holes = [door(h, h.back, -4.5, 1.2, 3.8, 7.6, steps=3, lintel="trim")]
    for x in (4.5,):
        holes.append(window(h, h.back, x, 4.0, 3.0, 4.4, panes=(2, 2), lintel="trim", drape="closed", frame="frame"))
    for x in (-4.5, 4.5):
        holes.append(window(h, h.back, x, 13.2, 3.0, 4.4, panes=(2, 2), lintel="trim", drape="closed",
                            frame="frame"))
    masonry(h, h.back, -hw, hw, 1.2, zt, holes, seed=10, row=1.05, blk=(1.3, 2.4))
    ri = roof(h, 0, 0, w, d, gprof(d, zt + 0.6, 8.2, oh=0.9, lift=0.3), axis="x", ends=("gable", "gable"),
              parapet=(True, True), style="clay", gable_key="mortar", seed=11)
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), 0.0, ri.z_top - 2, ri.z_top + 2.8, cw=2.0, cd=3.4, pots=2, key="stone")
    h.solid(-hw, hw, -hd, hd, -2, zt)
    return h.m


def outer_d():
    """Tall narrow house with a crow-stepped gable to the street: pale blue plaster with white stone dressings,
    quoins and storey bands, iron wall anchors, an oculus high in the gable and a slate roof behind it."""
    w, d = 15.0, 20.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseD", "CityOuter", w, d)
    h.set("plaster", PALEBLUE)
    h.set("roof", SLATE, "Slate")
    h.set("ridge", G.shade(SLATE, 0.75), "Slate")
    h.set("frame", (240, 236, 228), "Wood", name="Frames")
    h.set("door", (70, 120, 90))
    h.set("trim", (228, 224, 214))
    h.set("flowers", (244, 196, 64))
    h.plinth(1.0)
    zs = [1.0, 11.4, 21.2, 30.6]
    h.box("plaster", -hw, hw, -hd, hd, 0.9, zs[3])
    F = h.front
    F.box(h("trim"), -hw, hw, 1.0, 2.4, -0.12, 0.34, bevel=0.08)
    for z in zs[1:3]:
        band(h, F, -hw, hw, z - 0.3, ht=0.6, out=0.4)
    quoins(h, F, [-hw, hw], 2.4, zs[3], long=1.4, short=0.85, out=0.22)
    door(h, F, -3.6, 1.0, 3.8, 8.2, panels=True, frame="trim", fw=0.55, lintel="trim", keystone="trim", steps=2,
         knob="iron")
    window(h, F, 2.9, 3.5, 4.2, 5.4, panes=(3, 3), lintel="trim", keystone="trim", fw=0.32, flower=True, drape="half")
    for z0, wh in ((zs[1] + 2.3, 5.2), (zs[2] + 2.2, 4.6)):
        for x in (-3.2, 3.2):
            window(h, F, x, z0, 2.8, wh, panes=(2, 3), lintel="trim", keystone="trim", fw=0.32, flower=z0 < 20,
                   drape="open")
    for z in (zs[1] + 1.4, zs[2] + 1.4):
        anchor(h, F, 0.0, z)
        for x in (-5.9, 5.9):
            anchor(h, F, x, z + 3.0)
    # The stepped gable stands on the facade; the roof runs back from it.
    rise = 9.6
    stepped_gable(h, F, w, zs[3] - 1.0, zs[3], rise, steps=4)
    window(h, F, 0, zs[3] + 1.3, 3.0, 3.9, panes=(2, 3), lintel="trim", fw=0.32, drape="closed")
    oculus(h, F, 0, zs[3] + 7.9, 1.0)
    roof(h, 0, -0.3, d - 0.6, w, gprof(w, zs[3], rise, oh=-0.2, lift=0.3), axis="y", verge=(0.9, 0.0),
         gables=(True, False), style="slate", barge="timber", seed=13)
    # Back: plaster with plain windows.
    B = h.back
    door(h, B, 3.6, 1.0, 3.6, 7.8, planks=4, frame="trim", lintel="trim", steps=2)
    window(h, B, -3.2, 3.8, 2.8, 4.4, panes=(2, 2), lintel="trim", fw=0.3, drape="closed")
    for z0 in (zs[1] + 2.4, zs[2] + 2.3):
        for x in (-3.2, 3.2):
            window(h, B, x, z0, 2.6, 4.4, panes=(2, 2), lintel="trim", fw=0.3, drape="closed")
    window(h, B, 0, zs[3] + 1.4, 2.4, 3.2, panes=(2, 2), fw=0.3, drape="closed")
    chimney(h, -hw + 1.3, -4.5, zs[3], zs[3] + rise + 3.0, cw=2.0, cd=2.4, pots=2)
    h.solid(-hw, hw, -hd, hd, -2, zs[3])
    return h.m


def outer_e():
    """Wide timber-framed hall house: close-studded ground floor, a jettied upper floor with crosses, a shingle roof
    along the street and a jettied cross-wing with its own front gable. A tailor's window under a pent roof."""
    w, d = 24.0, 18.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseE", "CityOuter", w, d)
    h.set("plaster", OCHRE)
    h.set("roof", SHINGLE, "RoofShingles")
    h.set("ridge", G.shade(SHINGLE, 0.7), "WoodPlanks")
    h.set("icon", (206, 210, 220), "Metal")
    h.set("shutter", BLUE_SH)
    z0, z1, z2 = 0.8, 10.8, 20.4
    wx0, wx1 = 1.0, 11.0
    yg, yu, y1 = hd + 2.0, hd + 3.0, hd + 1.0
    h.plinth(0.8)
    h.box("found", wx0, wx1, hd, yg + 0.3, -2.0, 0.8, bevel=0.12)
    h.box("plaster", -hw, hw, -hd, hd, 0.7, z1)
    h.box("plaster", wx0, wx1, hd - 0.6, yg, 0.7, z1)
    h.box("plaster", -hw, hw, -hd, y1, z1 - 0.05, z2)
    h.box("plaster", wx0, wx1, hd, yu, z1 - 0.04, z2 + 0.02)
    # Main front, ground floor.
    F0 = h.front
    door(h, F0, -9.2, 0.8, 3.6, 8.0, planks=4, frame="timber", steps=2)
    shop_window(h, F0, -3.2, 3.6, 5.6, 4.6)
    pent(h, F0, -6.6, 0.2, 9.7, depth=1.9, drop=1.1, key="roof", style="shingle")
    frame_storey(h, F0, -hw, wx0, z0, z1, [(-9.2, 3.6, 1.0, 8.8), (-3.2, 5.6, 1.2, 8.2)], pattern="close", low=None)
    hanging_sign(h, F0, 0.45, 9.4, "scissors", length=2.9, bh=1.9)
    # Wing front, ground floor.
    Fw = face_y(yg)
    wins = [(3.6, 2.6, 3.4, 7.8), (8.4, 2.6, 3.4, 7.8)]
    for ws, ww, a, b in wins:
        window(h, Fw, ws, a, ww, b - a, panes=(2, 3), sill="timber", shutters="shutter", drape="open")
    frame_storey(h, Fw, wx0, wx1, z0, z1, wins, pattern="close", low="close")
    frame_storey(h, Face((wx0, (hd + yg) / 2, 0), (-1, 0, 0)), -1.0, 1.0, z0, z1, [], pattern=None, low=None)
    # Upper floor: main part and the wing (jettied further).
    jetty(h, hd, y1, z1, -hw, wx0)
    jetty(h, yg, yu, z1, wx0, wx1)
    F1 = face_y(y1)
    wins = [(-8.4, 3.0, z1 + 2.4, z1 + 6.8), (-3.4, 3.0, z1 + 2.4, z1 + 6.8)]
    for ws, ww, a, b in wins:
        window(h, F1, ws, a, ww, b - a, panes=(2, 3), sill="timber", shutters="shutter", drape="open",
               flower=ws > -5)
    frame_storey(h, F1, -hw, wx0, z1, z2, wins, pattern="x", low="x")
    Fu = face_y(yu)
    wins = [(6.0, 4.6, z1 + 2.4, z1 + 6.8)]
    window(h, Fu, 6.0, z1 + 2.4, 4.6, 4.4, panes=(3, 3), sill="timber", drape="open", flower=True)
    frame_storey(h, Fu, wx0, wx1, z1, z2, wins, pattern="x", low="v")
    frame_storey(h, Face((wx0, (y1 + yu) / 2, 0), (-1, 0, 0)), -1.0, 1.0, z1, z2, [], pattern=None, low=None)
    # Back.
    B = h.back
    door(h, B, 7.0, 0.8, 3.4, 7.6, planks=4, frame="timber", steps=2)
    bw = [(-7.0, 2.8, 3.4, 7.6), (0.0, 2.8, 3.4, 7.6)]
    for ws, ww, a, b in bw:
        window(h, B, ws, a, ww, b - a, panes=(2, 2), sill="timber", drape="closed")
    frame_storey(h, B, -hw, hw, z0, z1, bw + [(7.0, 3.4, 0.8, 8.4)], pattern="grid", low=None)
    bw = [(x, 2.8, z1 + 2.6, z1 + 6.6) for x in (-8.0, -2.6, 2.6, 8.0)]
    for ws, ww, a, b in bw:
        window(h, B, ws, a, ww, b - a, panes=(2, 2), sill="timber", drape="closed")
    frame_storey(h, B, -hw, hw, z1, z2, bw, pattern="k", low=None)
    # Roofs: the main one along the street, the wing's gable crossing it.
    S = d + 1.0
    ri = roof(h, 0, 0.5, w, S, gprof(S, z2, 8.5, oh=1.0, lift=0.3), axis="x", parapet=(True, True),
              style="shingle", gable_key="plaster", seed=14)
    roof(h, (wx0 + wx1) / 2, (yu - 0.5) / 2, yu + 0.5, wx1 - wx0, gprof(wx1 - wx0, z2, 6.6, oh=0.5, lift=0.2),
         axis="y", verge=(0.0, 1.0), gables=(False, True), style="shingle", barge="timber", seed=15)
    fg = face_y(yu)
    cxw = (wx0 + wx1) / 2
    window(h, fg, cxw, z2 + 1.2, 2.4, 3.0, panes=(2, 2), sill="timber", drape="closed")
    P = h("timber")
    fg.box(P, wx0 + 0.3, wx1 - 0.3, z2, z2 + 0.5, -0.1, 0.21, bevel=0.06)
    kk = 6.6 / ((wx1 - wx0) / 2)
    apex = z2 + 0.2 + 6.6 - 0.5
    for sgn in (-1, 1):
        x = cxw + sgn * 2.6
        fg.box(P, x - 0.25, x + 0.25, z2 + 0.45, apex - 2.6 * kk - 0.25, -0.1, 0.17, bevel=0.05)
        fg.stroke(P, (cxw + sgn * 2.85, z2 + 0.6), (cxw + sgn * 4.4, apex - 4.4 * kk - 0.2), 0.42, -0.1, 0.16)
    fg.box(P, cxw - 1.6, cxw + 1.6, z2 + 4.9, z2 + 5.35, -0.1, 0.15, bevel=0.05)
    chimney(h, -5.0, 0.5, z2, ri.z_top + 2.6, cw=2.4, cd=2.4, pots=2)
    dormer(h, ri, -3.0, 1.6, 4.0, 4.4, side=-1, kind="shed", style="shingle", win_at=(0.0,),
           win={"panes": (2, 2), "sill": "timber", "drape": "closed", "w": 2.6, "h": 2.4})
    h.solid(-hw, hw, -hd, hd, -2, z1)
    h.solid(wx0, wx1, hd, yg, -2, z1)
    h.solid(-hw, hw, -hd, y1, z1, z2)
    h.solid(wx0, wx1, y1, yu, z1, z2)
    return h.m


def outer_f():
    """Apothecary under a gambrel roof: a stone shop floor with a green awning and a bottle sign, a cream plaster
    floor with corner boards above, and a long shed dormer in the steep lower slope."""
    w, d = 16.0, 18.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseF", "CityOuter", w, d)
    h.set("roof", SLATE, "Slate")
    h.set("ridge", G.shade(SLATE, 0.75), "Slate")
    h.set("shutter", GREEN_SH)
    h.set("awning", GREEN_SH)
    h.set("awning2", (238, 230, 208))
    h.set("icon", (96, 196, 132))
    h.set("door", (70, 120, 90))
    h.set("flowers", (190, 120, 220))
    z1, z2 = 11.0, 20.4
    h.plinth(0.8)
    h.box("mortar", -hw, hw, -hd, hd, 0.7, z1)
    h.box("plaster", -hw, hw, -hd, hd, z1 - 0.05, z2)
    F0 = h.front
    holes = [shop_window(h, F0, -2.4, 3.8, 6.2, 4.8), door(h, F0, 4.6, 0.8, 3.4, 7.8, panels=True, frame="timber",
                                                          steps=2, knob="iron")]
    masonry(h, F0, -hw, hw, 0.8, z1, holes, seed=16)
    awning(h, F0, -6.2, 6.6, 10.5, depth=2.6, drop=1.4)
    hanging_sign(h, F0, -7.3, 10.4, "bottle", length=3.0, bh=2.2)
    holes = [door(h, h.back, -4.0, 0.8, 3.4, 7.6, planks=4, frame="timber", lintel="trim", steps=2),
             window(h, h.back, 3.6, 3.8, 3.0, 4.2, panes=(2, 2), lintel="trim", drape="closed")]
    masonry(h, h.back, -hw, hw, 0.8, z1, holes, seed=17)
    P = h("timber")
    for f_ in (F0, h.back):
        f_.box(P, -hw, hw, z1 - 0.1, z1 + 0.6, -0.1, 0.3, bevel=0.06)
        for x in (-hw, hw - 0.6):
            f_.box(P, x, x + 0.6, z1 + 0.5, z2, -0.1, 0.24, bevel=0.06)
    for x in (-4.0, 4.0):
        window(h, F0, x, z1 + 2.3, 2.8, 4.6, panes=(2, 3), frame="timber", sill="timber", shutters="shutter",
               flower=True, drape="open")
        window(h, h.back, x, z1 + 2.5, 2.6, 4.2, panes=(2, 2), frame="timber", sill="timber", drape="closed")
    wall_lamp(h, F0, 0.0, z1 + 5.6)
    S = d
    prof = [(-0.8, z2 - 0.1), (0.3, z2 + 1.3), (2.1, z2 + 6.9), (S / 2, z2 + 10.2)]
    ri = roof(h, 0, 0, w, S, prof, axis="x", parapet=(True, True), style="slate", gable_key="plaster", seed=18)
    dormer(h, ri, 0.0, 0.9, 10.0, 4.6, kind="shed", style="slate", win_at=(-2.6, 2.6),
           win={"panes": (2, 2), "frame": "timber", "sill": "timber", "drape": "open", "w": 2.6, "h": 2.8})
    chimney(h, hw - 1.3, -3.5, z2, ri.z_top + 2.0, cw=2.0, cd=2.2, pots=2)
    h.solid(-hw, hw, -hd, hd, -2, z2)
    return h.m


def outer_g():
    """Corner house with a cut-off corner: a shop door in the chamfer under an octagonal oriel turret with a shingle
    spire, a stone ground floor with two blue awnings, pale blue plaster storeys and a hipped shingle roof.
    Corner on +X."""
    w, d, c = 26.0, 20.0, 4.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseG", "CityOuter", w, d)
    h.set("plaster", PALEBLUE)
    h.set("roof", SHINGLE, "RoofShingles")
    h.set("ridge", G.shade(SHINGLE, 0.7), "WoodPlanks")
    h.set("frame", (240, 236, 228), "Wood", name="Frames")
    h.set("door", BLUE_SH)
    h.set("awning", BLUE_SH)
    h.set("icon", GOLD, "Metal")
    h.set("flowers", (240, 120, 160))
    z1, z2, z3 = 11.0, 20.6, 30.0
    Rz = G.rot(-90, 0, 0)

    def footprint(g, gc):
        return [(-hw, -hd - g), (hw + g, -hd - g), (hw + g, hd - c + gc), (hw - c + gc, hd + g), (-hw, hd + g)]

    h("found").plate(footprint(0.3, 0.12), 2.8, at=(0, 0, -0.6), r=Rz, bevel=0.1)
    h("mortar").plate(footprint(0.0, 0.0), z1 - 0.7, at=(0, 0, (0.7 + z1) / 2), r=Rz)
    h("plaster").plate(footprint(0.0, 0.0), z3 - z1 + 0.05, at=(0, 0, (z1 - 0.05 + z3) / 2), r=Rz)
    F0, R0 = h.front, h.right
    Fc = Face((hw - c / 2, hd - c / 2, 0), (1, 1, 0))
    cl = c * math.sqrt(2) / 2
    # Ground floor.
    holes = [door(h, Fc, 0, 0.8, 3.0, 7.0, panels=True, frame="trim", lintel="trim", steps=2, knob="iron")]
    masonry(h, Fc, -cl, cl, 0.8, z1, holes, seed=19)
    holes = [shop_window(h, F0, 4.8, 3.8, 5.6, 4.8, frame="frame"),
             door(h, F0, -10.0, 0.8, 3.4, 7.8, planks=4, frame="trim", lintel="trim", steps=2),
             window(h, F0, -4.0, 3.8, 3.0, 4.6, panes=(2, 3), lintel="trim", fw=0.3, flower=True)]
    masonry(h, F0, -hw, hw - c, 0.8, z1, holes, seed=20)
    holes = [shop_window(h, R0, 0.0, 3.8, 5.0, 4.8, frame="frame"),
             window(h, R0, 6.6, 3.8, 2.8, 4.6, panes=(2, 3), lintel="trim", fw=0.3)]
    masonry(h, R0, -(hd - c), hd, 0.8, z1, holes, seed=21)
    quoins(h, R0, [hd], 0.8, z3)
    awning(h, F0, 1.6, 8.0, 10.6, depth=2.6, drop=1.3)
    awning(h, R0, -3.0, 3.0, 10.6, depth=2.6, drop=1.3)
    hanging_sign(h, R0, -5.0, 10.2, "key", length=3.0, bh=2.0)
    holes = [door(h, h.back, 6.0, 0.8, 3.4, 7.6, planks=4, frame="trim", lintel="trim", steps=2),
             window(h, h.back, -2.0, 3.8, 2.8, 4.2, lintel="trim", drape="closed", fw=0.3),
             window(h, h.back, -9.0, 3.8, 2.8, 4.2, lintel="trim", drape="closed", fw=0.3)]
    masonry(h, h.back, -hw, hw, 0.8, z1, holes, seed=22)
    # Upper storeys.
    for f_, s0, s1 in ((F0, -hw, hw - c), (R0, -(hd - c), hd), (h.back, -hw, hw)):
        band(h, f_, s0, s1, z1 - 0.2, ht=0.6, out=0.4)
        band(h, f_, s0, s1, z2 - 0.2, ht=0.5, out=0.34)
        cornice(h, f_, s0, s1, z3 - 1.0, depth=0.8, ht=1.0, steps=2)
    for z0 in (z1 + 2.4, z2 + 2.2):
        low = z0 < 20
        for x in (-10.0, -5.0, 0.0, 4.8):
            window(h, F0, x, z0, 2.8, 4.8, panes=(2, 3), lintel="trim", fw=0.3, hood="trim" if low else None,
                   flower=low)
        for x in (-2.0, 3.0, 8.0):
            window(h, R0, x, z0, 2.8, 4.8, panes=(2, 3), lintel="trim", fw=0.3, hood="trim" if low else None)
        for x in (-7.0, 4.0):
            window(h, h.back, x, z0 + 0.2, 2.6, 4.4, panes=(2, 2), fw=0.3, lintel="trim", drape="closed")
    # The oriel turret on the corner.
    tc = V(hw - c / 2, hd - c / 2, 0) + Fc.n * 1.4
    facets = turret(h, tc, 2.8, z1 + 1.2, z3 + 2.4, sides=8, wall="plaster", rise=11.5, drop=3.0, band_z=(z2 - 0.2,),
                    corbel="trim", finial="iron", roll=22.5)
    for z0 in (z1 + 3.0, z2 + 2.4):
        for i in (7, 0, 1):
            window(h, facets[i], 0, z0, 1.3, 4.0, panes=(1, 3), lintel="trim", fw=0.28, sill="trim", drape="closed"
                   if i != 0 else "open")
    ri = roof(h, 0, 0, w, d, gprof(d, z3, 9.0, oh=1.0, lift=0.3), axis="x", ends=("gable", "hip"),
              parapet=(True, False), style="shingle", gable_key="plaster", seed=23)
    for x in (-8.0, -1.0):
        dormer(h, ri, x, 2.4, 4.0, 4.6, wall="plaster", style="shingle", barge="timber",
               win={"panes": (2, 2), "sill": "timber", "drape": "open", "frame": "frame"})
    chimney(h, -hw + 1.3, -3.0, z3, ri.z_top + 1.8, cw=2.0, cd=2.6, pots=2)
    chimney(h, 2.0, -4.0, z3, ri.z_top + 1.2, cw=2.2, cd=2.2, pots=2)
    h.solid(-hw, hw, -hd, hd - c, -2, z3)
    h.solid(-hw, hw - c, hd - c, hd, -2, z3)
    return h.m


def outer_h():
    """Carriage-gate house: ochre plaster with stone quoins, a big arched double gate into a yard, and a wooden
    gallery along the upper floor under deep front eaves held on posts. Red clay roof between coped gables."""
    w, d = 22.0, 16.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseH", "CityOuter", w, d)
    h.set("plaster", OCHRE)
    h.set("door", (104, 66, 40))
    h.set("shutter", GREEN_SH)
    z1, z2 = 11.0, 20.6
    h.plinth(0.9)
    h.box("plaster", -hw, hw, -hd, hd, 0.8, z2)
    F0 = h.front
    door(h, F0, 5.4, 0.9, 6.0, 9.0, top="arch", double=True, planks=3, frame="trim", fw=0.6, voussoirs="trim",
         keystone="trim")
    T = h("trim")
    for x in (5.4 - 3.9, 5.4 + 3.9):
        T.lathe([(0.0, 0.0), (0.55, 0.0), (0.5, 1.2), (0.32, 1.7), (0.0, 1.85)], F0.pt(x, 0.9, 0.55), segments=10)
    door(h, F0, -3.2, 0.9, 3.4, 7.6, planks=4, frame="trim", lintel="trim", steps=2)
    window(h, F0, -7.8, 3.8, 2.6, 4.4, panes=(2, 3), lintel="trim", fw=0.3, shutters="shutter", drape="open")
    for f_ in (F0, h.back):
        quoins(h, f_, [-hw, hw], 0.9, z2, long=1.6, short=1.0)
        band(h, f_, -hw, hw, z1 - 0.3, ht=0.5, out=0.3)
    # The gallery.
    zg = z1 + 0.25
    P = h("timber")
    dep = 2.6
    F0.box(P, -hw + 0.2, hw - 0.2, zg - 0.45, zg, -0.1, dep, bevel=0.06, full=True)
    n = 12
    for i in range(n + 1):
        x = -hw + 0.6 + (w - 1.2) * i / n
        F0.box(P, x - 0.2, x + 0.2, zg - 0.95, zg - 0.4, -0.1, dep - 0.15)
    post_x = [-hw + 0.6, -3.7, 3.7, hw - 0.6]
    prof = gprof(d, z2, 7.6, oh=3.1, lift=0.3)
    z_under = prof_z(prof, -(dep - 0.3)) - 0.75
    for x in post_x:
        F0.box(P, x - 0.27, x + 0.27, zg, z_under, dep - 0.57, dep - 0.03, bevel=0.06, full=True)
        stroke(P, F0.pt(x, zg - 2.6, 0.05), F0.pt(x, zg - 0.5, dep - 0.5), F0.u, 0.36, 0.36, bevel=0.05)
        for sgn in (-1, 1):
            if -hw + 0.5 < x + sgn * 1.4 < hw - 0.5:
                F0.stroke(P, (x, z_under - 1.6), (x + sgn * 1.4, z_under - 0.1), 0.34, dep - 0.48, dep - 0.12)
    F0.box(P, -hw + 0.2, hw - 0.2, z_under - 0.05, z_under + 0.55, dep - 0.6, dep, bevel=0.06, full=True)
    railing(h, F0, -hw + 0.85, hw - 0.85, zg, 3.0, dep - 0.3, key="timber", spacing=0.6, bar=0.24, top=0.3)
    door(h, F0, 0.0, zg + 0.05, 3.0, 7.0, planks=4, frame="timber")
    for x in (-6.6, 6.6):
        window(h, F0, x, z1 + 2.6, 3.0, 4.6, panes=(2, 3), frame="timber", sill="timber", shutters="shutter",
               flower=True)
    # Back.
    B = h.back
    door(h, B, -6.0, 0.9, 3.4, 7.6, planks=4, frame="trim", lintel="trim", steps=2)
    for x, z0 in ((0.0, 3.8), (6.0, 3.8), (-6.0, z1 + 2.6), (0.0, z1 + 2.6), (6.0, z1 + 2.6)):
        window(h, B, x, z0, 2.8, 4.4, panes=(2, 2), lintel="trim", fw=0.3, drape="closed")
    ri = roof(h, 0, 0, w, d, prof, back=gprof(d, z2, 7.6, oh=0.9, lift=0.3), axis="x", parapet=(True, True),
              style="clay", gable_key="plaster", seed=24)
    dormer(h, ri, 0.0, 1.4, 4.2, 4.6, wall="plaster", style="clay", barge="timber",
           win={"panes": (2, 2), "sill": "timber", "drape": "open"})
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), -1.0, ri.z_top - 2, ri.z_top + 2.4, cw=2.0, cd=2.8, pots=2)
    h.solid(-hw, hw, -hd, hd, -2, z2)
    h.solid(-hw, hw, hd, hd + dep, zg - 0.45, zg)
    return h.m


def outer_i():
    """Cobbler's house: a stone shop floor with a blue awning and a boot sign, two jettied storeys of chevron
    half-timbering with a timber oriel in the middle, and a half-hipped (jerkinhead) front gable of shingles."""
    w, d = 16.0, 18.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseI", "CityOuter", w, d)
    h.set("roof", SHINGLE, "RoofShingles")
    h.set("ridge", G.shade(SHINGLE, 0.7), "WoodPlanks")
    h.set("shutter", BLUE_SH)
    h.set("awning", BLUE_SH)
    h.set("icon", (112, 70, 44), "Leather")
    h.set("flowers", (250, 150, 60))
    z1, z2, z3 = 10.8, 20.2, 29.4
    y1, y2 = hd + 0.8, hd + 1.6
    h.plinth(0.8)
    h.box("mortar", -hw, hw, -hd, hd, 0.7, z1)
    F0 = h.front
    holes = [door(h, F0, -4.4, 0.8, 3.4, 8.0, top="arch", planks=4, frame="timber", voussoirs="trim", steps=2),
             shop_window(h, F0, 2.8, 3.8, 5.4, 4.8)]
    masonry(h, F0, -hw, hw, 0.8, z1, holes, seed=25)
    awning(h, F0, -0.2, 6.2, 10.4, depth=2.4, drop=1.3)
    hanging_sign(h, F0, -1.35, 10.0, "boot", length=2.8, bh=1.9)
    holes = [door(h, h.back, 4.0, 0.8, 3.4, 7.6, planks=4, frame="timber", steps=2),
             window(h, h.back, -3.6, 3.8, 2.8, 4.2, panes=(2, 2), lintel="trim", drape="closed")]
    masonry(h, h.back, -hw, hw, 0.8, z1, holes, seed=26)
    h.box("plaster", -hw, hw, -hd, y1, z1 - 0.05, z2)
    h.box("plaster", -hw, hw, -hd, y2, z2 - 0.05, z3)
    jetty(h, hd, y1, z1, -hw, hw)
    jetty(h, y1, y2, z2, -hw, hw)
    F1, F2 = face_y(y1), face_y(y2)
    bay(h, F1, 0.0, z1 + 1.3, z2 - 0.7, 6.2, 1.5, wall="plaster", corbel="timber",
        win={"panes": (2, 3), "frame": "timber", "sill": "timber", "drape": "open"})
    wins = [(-5.7, 1.6, z1 + 2.6, z1 + 6.6), (5.7, 1.6, z1 + 2.6, z1 + 6.6)]
    for ws, ww, a, b in wins:
        window(h, F1, ws, a, ww, b - a, panes=(1, 3), sill="timber", drape="closed", flower=False)
    frame_storey(h, F1, -hw, hw, z1, z2, wins + [(0.0, 6.0, z1 + 1.3, z2 - 0.7)], pattern="v", low="v")
    wins = [(-3.4, 2.8, z2 + 2.4, z2 + 6.6), (3.4, 2.8, z2 + 2.4, z2 + 6.6)]
    for ws, ww, a, b in wins:
        window(h, F2, ws, a, ww, b - a, panes=(2, 3), sill="timber", shutters="shutter", flower=True)
    frame_storey(h, F2, -hw, hw, z2, z3, wins, pattern="v", low="x")
    for za, zb in ((z1, z2), (z2, z3)):
        bw = [(-3.4, 2.6, za + 2.6, za + 6.4), (3.4, 2.6, za + 2.6, za + 6.4)]
        for ws, ww, a, b in bw:
            window(h, h.back, ws, a, ww, b - a, panes=(2, 2), sill="timber", drape="closed")
        frame_storey(h, h.back, -hw, hw, za, zb, bw, pattern="grid", low=None)
    rise = 11.0
    clip = 5.0
    roof(h, 0, (y2 - hd) / 2, d + 1.6, w, gprof(w, z3, rise, oh=-0.2, lift=0.3, split=clip), axis="y",
         ends=("gable", ("jerkin", clip)), verge=(0.8, 1.1), style="shingle", barge="timber", seed=27)
    fg = face_y(y2)
    k = rise / hw
    window(h, fg, 0, z3 + 1.3, 3.0, 3.6, panes=(2, 2), sill="timber", drape="open")
    P = h("timber")
    fg.box(P, -hw + 0.3, hw - 0.3, z3, z3 + 0.5, -0.1, 0.21, bevel=0.06)
    zc = z3 + 0.3 + clip * k - 0.55
    fg.box(P, -(hw - clip) + 0.3, hw - clip - 0.3, zc - 0.45, zc, -0.1, 0.19, bevel=0.05)
    for sgn in (-1, 1):
        fg.box(P, sgn * 2.4 - 0.25, sgn * 2.4 + 0.25, z3 + 0.45, zc - 0.4, -0.1, 0.17, bevel=0.05)
        fg.stroke(P, (sgn * 2.7, z3 + 0.6), (sgn * 4.6, z3 + 0.3 + (hw - 4.6) * k - 0.9), 0.42, -0.1, 0.16)
        fg.stroke(P, (sgn * 2.1, z3 + 0.6), (sgn * 0.3, zc - 0.5), 0.42, -0.1, 0.16)
    chimney(h, hw - 1.3, -4.0, z3, z3 + rise + 2.2, cw=2.0, cd=2.4, pots=1)
    h.solid(-hw, hw, -hd, hd, -2, z1)
    h.solid(-hw, hw, -hd, y1, z1, z2)
    h.solid(-hw, hw, -hd, y2, z2, z3)
    return h.m


def outer_j():
    """Saltbox house with an outside stair: a stone ground floor, a pale blue plaster upper floor reached by a
    timber staircase along the front to a roofed landing, and a red clay roof whose long back slope sweeps down
    over a lean-to."""
    w, d = 18.0, 20.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseJ", "CityOuter", w, d)
    h.set("plaster", PALEBLUE)
    h.set("shutter", GREEN_SH)
    h.set("door", (120, 76, 46))
    z1, z2, zl = 10.8, 20.2, 14.6
    yb = -3.0
    h.plinth(0.8)
    h.box("mortar", -hw, hw, -hd, hd, 0.7, z1)
    h.box("plaster", -hw, hw, yb, hd, z1 - 0.05, z2)
    h.box("plaster", -hw, hw, -hd, yb + 0.5, z1 - 0.05, zl)
    F0 = h.front
    holes = [door(h, F0, 1.4, 0.8, 3.2, 7.6, planks=4, frame="timber", lintel="trim", steps=2),
             window(h, F0, 6.2, 3.8, 3.0, 4.4, panes=(2, 2), lintel="trim", fw=0.3, flower=True)]
    masonry(h, F0, -hw, hw, 0.8, z1, holes, seed=28)
    # Stone stair base and timber treads rising towards +x, then a landing.
    S_ = h("stone")
    x0, x1, zt = -8.7, -0.6, z1
    n = 13
    run = (x1 - x0) / n
    rise_ = (zt - 0.8) / n
    F0.plate(S_, [(x0, 0.8), (x1 + 0.1, 0.8), (x1 + 0.1, zt - 0.45)], 0.0, 2.3, bevel=0.08)
    for i in range(n):
        F0.box(h("timber"), x0 + i * run - 0.05, x0 + (i + 1) * run + 0.08, 0.8 + (i + 1) * rise_ - 0.3,
               0.8 + (i + 1) * rise_, -0.05, 2.35, bevel=0.05, full=True)
    P = h("timber")
    F0.box(P, -0.7, 3.8, zt - 0.4, zt + 0.02, -0.1, 2.7, bevel=0.06, full=True)
    for x in (-0.4, 3.5):
        F0.box(P, x - 0.25, x + 0.25, 0.8, zt - 0.35, 2.15, 2.65, bevel=0.05, full=True)
    F0.box(P, x0 - 0.15, x0 + 0.35, 0.8, 0.8 + rise_ + 3.0, 2.0, 2.5, bevel=0.05, full=True)
    hr0, hr1 = F0.pt(x0 + 0.1, 0.8 + rise_ + 2.9, 2.25), F0.pt(-0.5, zt + 3.0, 2.25)
    stroke(P, hr0, hr1, F0.u, 0.26, 0.3, bevel=0.04)
    for i in range(1, n, 2):
        xx = x0 + (i + 0.5) * run
        zz = 0.8 + (i + 1) * rise_
        F0.box(P, xx - 0.1, xx + 0.1, zz, zz + 2.9 - 0.15, 2.15, 2.35)
    railing(h, F0, -0.6, 3.75, zt, 3.0, 2.4, key="timber", spacing=0.55, bar=0.2, top=0.28)
    railing(h, F0.side(3.75, 1), -2.5, -0.1, zt, 3.0, 0.0, key="timber", spacing=0.55, bar=0.2, top=0.28)
    # Upper floor.
    F1 = face_y(hd)
    door(h, F1, 1.6, zt + 0.05, 3.0, 7.0, planks=4, frame="timber")
    for x in (-5.0, 6.0):
        window(h, F1, x, z1 + 2.6, 2.6, 4.4, panes=(2, 3), frame="timber", sill="timber", shutters="shutter",
               drape="open")
    for x in (-hw, hw - 0.6):
        F1.box(P, x, x + 0.6, z1 - 0.1, z2, -0.1, 0.26, bevel=0.06)
    F1.box(P, -hw, hw, z1 - 0.35, z1 + 0.35, -0.1, 0.3, bevel=0.06)
    pent(h, F1, -1.1, 4.2, z1 + 8.6, depth=3.0, drop=1.7, key="roof", style="slate", brackets="timber")
    # Back: the lean-to wall and the ground floor.
    B = h.back
    holes = [door(h, B, -4.0, 0.8, 3.4, 7.6, planks=4, frame="timber", lintel="trim", steps=2),
             window(h, B, 3.5, 3.8, 2.8, 4.2, panes=(2, 2), lintel="trim", fw=0.3, drape="closed")]
    masonry(h, B, -hw, hw, 0.8, z1, holes, seed=29)
    for x in (-4.5, 0.0, 4.5):
        window(h, B, x, z1 + 0.75, 2.2, 1.7, panes=(2, 1), frame="timber", sill="timber", drape="closed")
    B.box(P, -hw, hw, z1 - 0.35, z1 + 0.35, -0.1, 0.3, bevel=0.06)
    # Saltbox roof: the ridge is 7 back from the front, the back slope runs on down to the lean-to wall.
    S = 14.0
    cy = hd - S / 2
    ridge = z2 + 0.3 + 7.0
    k = 1.0
    back_in = -(cy - S / 2 + hd)
    back = [(back_in - 0.9, ridge - (S / 2 - back_in + 0.9) * k), (S / 2, ridge)]
    ri = roof(h, 0, cy, w, S, gprof(S, z2, 7.0, oh=0.9, lift=0.3), back=back, axis="x", parapet=(True, True),
              style="clay", gable_key="plaster", walls=(0.0, back_in), seed=30)
    chimney(h, 4.0, -4.0, zl, ridge + 2.0, cw=2.2, cd=2.2, pots=2)
    h.solid(-hw, hw, -hd, hd, -2, z1)
    h.solid(-hw, hw, yb, hd, z1, z2)
    h.solid(-hw, hw, -hd, yb, z1, zl)
    h.solid(x0, 3.8, hd, hd + 2.6, 0.8, zt)
    return h.m


def outer_k():
    """Twin-gabled corner house: two jettied, close-studded front gables side by side (an M-shaped roofline), one
    ochre and one cream, over a stone fishmonger's shop with a blue awning. Slate roofs. Corner on +X."""
    w, d = 28.0, 18.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseK", "CityOuter", w, d)
    h.set("roof", SLATE, "Slate")
    h.set("ridge", G.shade(SLATE, 0.75), "Slate")
    h.set("shutter", GREEN_SH)
    h.set("awning", BLUE_SH)
    h.set("icon", (170, 190, 210), "Metal")
    z1, z2, z3 = 10.8, 20.4, 29.8
    y1, y2 = hd + 0.8, hd + 1.6
    h.plinth(0.8, right=0.3)
    h.box("mortar", -hw, hw, -hd, hd, 0.7, z1)
    F0, R0 = h.front, h.right
    holes = [shop_window(h, F0, 5.6, 3.8, 6.4, 4.8), door(h, F0, 11.4, 0.8, 3.0, 7.8, panels=True, frame="timber",
                                                         steps=2, knob="iron"),
             door(h, F0, -10.6, 0.8, 3.4, 7.8, planks=4, frame="timber", lintel="trim", steps=2),
             window(h, F0, -4.2, 3.8, 3.6, 4.6, panes=(3, 3), lintel="trim", fw=0.3, flower=True)]
    masonry(h, F0, -hw, hw, 0.8, z1, holes, seed=31)
    awning(h, F0, 1.6, 12.9, 10.4, depth=2.8, drop=1.4)
    holes = [window(h, R0, x, 3.8, 2.8, 4.6, panes=(2, 3), lintel="trim", fw=0.3) for x in (-4.0, 4.0)]
    masonry(h, R0, -hd, hd, 0.8, z1, holes, seed=32)
    quoins(h, F0, [hw], 0.8, z1)
    quoins(h, R0, [-hd, hd], 0.8, z1)
    hanging_sign(h, R0, -hd + 0.9, 10.2, "fish", length=3.0, bh=1.8)
    holes = [door(h, h.back, 0.0, 0.8, 3.4, 7.6, planks=4, frame="timber", steps=2)]
    holes += [window(h, h.back, x, 3.8, 2.8, 4.2, panes=(2, 2), lintel="trim", drape="closed") for x in (-8, 8)]
    masonry(h, h.back, -hw, hw, 0.8, z1, holes, seed=33)
    h.set("plaster2", OCHRE)
    for (za, zb, ya, yb) in ((z1, z2, hd, y1), (z2, z3, y1, y2)):
        h.box("plaster2", 0.0, hw, -hd, yb, za - 0.05, zb)
        h.box("plaster", -hw, 0.0, -hd, yb, za - 0.05, zb)
        jetty(h, ya, yb, za, -hw, hw)
        f_ = face_y(yb)
        for cx in (-7.0, 7.0):
            wins = [(cx - 3.4, 2.6, za + 2.4, za + 6.8), (cx + 3.4, 2.6, za + 2.4, za + 6.8)]
            for ws, ww, a, b in wins:
                window(h, f_, ws, a, ww, b - a, panes=(2, 3), sill="timber", drape="open", flower=za < 15 and ws < cx)
            frame_storey(h, f_, cx - 7.0, cx + 7.0, za, zb, wins, pattern="close", low="x")
        fr = Face((hw, (yb - hd) / 2, 0), (1, 0, 0))
        wins = [(-3.8, 2.6, za + 2.4, za + 6.6), (3.8, 2.6, za + 2.4, za + 6.6)]
        for ws, ww, a, b in wins:
            window(h, fr, ws, a, ww, b - a, panes=(2, 3), sill="timber", shutters="shutter")
        frame_storey(h, fr, -(yb + hd) / 2, (yb + hd) / 2, za, zb, wins, pattern="x", low=None)
        bw = [(x, 2.6, za + 2.6, za + 6.6) for x in (-8.0, 0.0, 8.0)]
        for ws, ww, a, b in bw:
            window(h, h.back, ws, a, ww, b - a, panes=(2, 2), sill="timber", drape="closed")
        frame_storey(h, h.back, -hw, hw, za, zb, bw, pattern=None, low=None)
    rise = 10.0
    for cx, key, oh_l, oh_r in ((7.0, "plaster2", -0.15, 0.8), (-7.0, "plaster", -0.2, -0.15)):
        roof(h, cx, (y2 - hd) / 2, d + 1.6, hw, gprof(hw, z3, rise, oh=oh_l, lift=0.3),
             back=gprof(hw, z3, rise, oh=oh_r, lift=0.3), axis="y", verge=(0.7, 1.0), style="slate", barge="timber",
             gable_key=key, seed=34 + int(cx))
        fg = face_y(y2)
        kk = rise / 7.0
        apex = z3 + 0.3 + rise - 0.5
        window(h, fg, cx, z3 + 1.3, 3.0, 3.8, panes=(2, 3), sill="timber", drape="open")
        oculus(h, fg, cx, z3 + 7.2, 0.8, frame="timber", cross="timber", keys=0)
        P = h("timber")
        fg.box(P, cx - 6.7, cx + 6.7, z3, z3 + 0.5, -0.1, 0.21, bevel=0.06)
        for sgn in (-1, 1):
            x = cx + sgn * 2.6
            fg.box(P, x - 0.25, x + 0.25, z3 + 0.45, apex - 2.6 * kk - 0.25, -0.1, 0.17, bevel=0.05)
            fg.stroke(P, (cx + sgn * 2.9, z3 + 0.6), (cx + sgn * 5.0, apex - 5.0 * kk - 0.2), 0.42, -0.1, 0.16)
        fg.box(P, cx - 2.3, cx + 2.3, z3 + 5.6, z3 + 6.05, -0.1, 0.15, bevel=0.05)
    h("iron").box((0.9, d + 1.4, 0.4), (0.0, (y2 - hd) / 2, z3 + 0.25))
    chimney(h, -hw + 1.3, -4.0, z3, z3 + rise + 2.0, cw=2.0, cd=2.4, pots=2)
    chimney(h, 0.0, -5.5, z3, z3 + rise + 1.0, cw=2.2, cd=2.2, pots=2)
    h.solid(-hw, hw, -hd, hd, -2, z1)
    h.solid(-hw, hw, -hd, y1, z1, z2)
    h.solid(-hw, hw, -hd, y2, z2, z3)
    return h.m


def outer_l():
    """Old tower house: three storeys of rough stone, small deep windows with shutters, a timber balcony on
    brackets, a crenellated parapet on corbels and a steep pyramid roof of red tiles with a weathervane."""
    w, d = 14.0, 14.0
    hw, hd = w / 2, d / 2
    h = House("CityOuterHouseL", "CityOuter", w, d)
    h.set("stone", (156, 146, 132))
    h.set("mortar", (112, 106, 98))
    h.set("shutter", (150, 72, 52))
    h.set("icon", GOLD, "Metal")
    zs = [1.0, 11.0, 20.6, 30.0]
    h.plinth(1.0)
    h.box("mortar", -hw, hw, -hd, hd, 0.9, zs[3])
    F0, B0 = h.front, h.back
    holes = [door(h, F0, -2.4, 1.0, 3.6, 8.0, top="arch", planks=4, frame="trim", fw=0.5, voussoirs="trim",
                  keystone="trim", steps=2),
             window(h, F0, 3.6, 4.6, 1.8, 2.8, panes=(3, 1), mull="iron", lintel="trim", fw=0.4, drape="closed")]
    for x in (-3.0, 3.0):
        holes.append(window(h, F0, x, zs[1] + 2.4, 2.4, 4.4, top="seg", panes=(2, 3), frame="trim", fw=0.45,
                            voussoirs="trim", shutters="shutter", drape="open"))
    holes.append(door(h, F0, 0.0, zs[2] + 0.55, 2.8, 6.8, top="arch", planks=3, frame="trim", fw=0.45,
                      voussoirs="trim"))
    for x in (-4.4, 4.4):
        holes.append(window(h, F0, x, zs[2] + 2.6, 1.6, 3.4, top="arch", panes=(1, 2), frame="trim", fw=0.4,
                            drape="closed"))
    masonry(h, F0, -hw, hw, 1.0, zs[3], holes, row=1.35, blk=(1.6, 3.2), out=0.16, jitter=0.05, seed=35)
    holes = [door(h, B0, 2.6, 1.0, 3.2, 7.6, planks=4, frame="trim", lintel="trim", steps=2)]
    for z0 in (zs[1] + 2.6, zs[2] + 2.6):
        for x in (-3.0, 3.0):
            holes.append(window(h, B0, x, z0, 2.0, 3.6, top="seg", panes=(2, 2), frame="trim", fw=0.4,
                                voussoirs="trim", drape="closed"))
    masonry(h, B0, -hw, hw, 1.0, zs[3], holes, row=1.35, blk=(1.6, 3.2), out=0.16, jitter=0.05, seed=36)
    # Timber balcony in front of the top-floor door.
    P = h("timber")
    zb = zs[2] + 0.5
    F0.box(P, -3.2, 3.2, zb - 0.4, zb, -0.1, 1.9, bevel=0.06, full=True)
    for x in (-2.8, 0.0, 2.8):
        stroke(P, F0.pt(x, zb - 2.4, 0.05), F0.pt(x, zb - 0.4, 1.6), F0.u, 0.34, 0.34, bevel=0.05)
    railing(h, F0, -3.1, 3.1, zb, 2.8, 1.65, key="timber", spacing=0.55, bar=0.22, top=0.28)
    for s_, sg in ((-3.1, -1), (3.1, 1)):
        a, b = (-1.55, 0.0) if sg > 0 else (0.0, 1.55)
        railing(h, F0.side(s_, sg), a, b, zb, 2.8, 0.0, key="timber", spacing=0.55, bar=0.22, top=0.28)
    # Crenellated parapet standing out on corbels at the front and back.
    zp = zs[3]
    T = h("trim")
    for f_ in (F0, B0):
        for i in range(7):
            x = -hw + 1.0 + (w - 2.0) * i / 6
            f_.box(T, x - 0.35, x + 0.35, zp - 1.6, zp - 0.2, -0.1, 0.5, bevel=0.06)
            f_.box(T, x - 0.3, x + 0.3, zp - 2.3, zp - 1.6, -0.1, 0.25, bevel=0.05)
        f_.box(h("stone"), -hw, hw, zp - 0.3, zp + 1.4, -0.1, 0.62, bevel=0.08)
    S_ = h("stone")
    for f_ in (F0, B0):
        for i in range(5):
            x = -hw + 0.9 + (w - 1.8) * i / 4
            f_.box(S_, x - 0.85, x + 0.85, zp + 1.35, zp + 2.9, -0.95, 0.6, bevel=0.1, full=True)
    for sx in (-1, 1):
        fs = Face((sx * (hw - 0.6), 0, 0), (sx, 0, 0))
        fs.box(S_, -hd + 0.4, hd - 0.4, zp - 0.3, zp + 1.4, -0.6, 0.6, bevel=0.08)
        for i in range(1, 4):
            y = -hd + 0.9 + (d - 1.8) * i / 4
            fs.box(S_, y - 0.85, y + 0.85, zp + 1.35, zp + 2.9, -0.6, 0.6, bevel=0.1, full=True)
    rise = 11.5
    roof(h, 0, 0, w - 2.0, d - 2.0, gprof(d - 2.0, zp + 0.6, rise, oh=0.3, lift=0.3), axis="x",
         ends=("hip", "hip"), style="clay", seed=37)
    weathervane(h, (0, 0, zp + 0.9 + rise + 0.4))
    chimney(h, 2.8, -3.2, zp, zp + rise - 1.0, cw=2.0, cd=2.0, pots=2, key="stone")
    h.solid(-hw, hw, -hd, hd, -2, zp + 2.9)
    return h.m


# --------------------------------------------------------------------------------------------------------------------
# Wealthy-quarter townhouses (CityInner)


def bell_gable(h, f, S, zb, z_sh, neck, z_neck, z_top, wall="stone", coping="trim", finial="gold"):
    """A curved (bell) gable on face f: round shoulders from z_sh in to a neck `neck` wide, a small cornice and a
    pointed cap at z_top. It stands 1 stud thick behind the face."""
    hw, nw = S / 2, neck / 2
    rr = hw - nw
    right = [(hw, z_sh)] + [(nw + math.cos(a) * rr, z_sh + math.sin(a) * rr) for a in linspace(0, math.pi / 2, 9)[1:]]
    right += [(nw, z_neck), (nw + 0.5, z_neck), (nw + 0.5, z_neck + 0.55), (0.0, z_top)]
    left = [(-x, z) for x, z in reversed(right[:-1])]
    f.plate(h(wall), [(-hw, zb), (hw, zb)] + right + left, -1.0, 0.0)
    C = h(coping)
    for sgn in (1, -1):
        pts = [(sgn * x, z) for x, z in right[:9]]
        for (xa, za), (xb, zb_) in zip(pts, pts[1:]):
            d = V(xb - xa, 0, zb_ - za).normalized()
            nrm = V(-d.z, 0, d.x) * (1 if sgn > 0 else -1)
            a = (xa + nrm.x * 0.12 - d.x * 0.08, za + nrm.z * 0.12 - d.z * 0.08)
            b = (xb + nrm.x * 0.12 + d.x * 0.08, zb_ + nrm.z * 0.12 + d.z * 0.08)
            f.stroke(C, a, b, 0.42, -1.12, 0.16)
        f.stroke(C, (sgn * (nw + 0.6), z_neck + 0.55 + 0.15), (0.0, z_top + 0.2), 0.42, -1.12, 0.18)
        f.box(C, sgn * nw - 0.1 * sgn, sgn * (nw + 0.65), z_neck - 0.05, z_neck + 0.6, -1.12, 0.22, bevel=0.06)
        h(coping).torus(0.42, 0.14, f.pt(sgn * (hw - 0.55), z_sh - 0.1, 0.15), r=f.R @ G.rot(90, 0, 0), segments=12,
                        sides=5)
        urn(h, f.pt(sgn * (hw - 0.55), z_sh + 0.25, -0.45), key=coping, k=1.1)
    K = h(finial)
    K.lathe([(0.0, 0.0), (0.3, 0.0), (0.18, 0.5), (0.32, 0.8), (0.1, 1.1), (0.07, 2.2), (0.0, 2.5)],
            f.pt(0, z_top + 0.3, -0.5), segments=8)
    K.ball(0.36, f.pt(0, z_top + 1.25, -0.5), segments=10, rings=7)


def inner_a():
    """Mansard townhouse: a rusticated ground floor with arched windows and a grand arched door between lamps, a
    full-width iron balcony before three pedimented French windows, a dentilled cornice, and a blue slate mansard
    with three stone dormers and iron cresting."""
    w, d = 20.0, 20.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseA", "CityInner", w, d)
    h.alias("chimney", "stone")
    zs = [1.8, 13.0, 25.0, 35.2]
    h.plinth(zs[0], front=0.4)
    h.box("wall", -hw, hw, -hd, hd, zs[0] - 0.1, zs[3])
    F, B = h.front, h.back
    holes = [grand_door(h, F, 0.0, zs[0], 4.4, 9.0, steps=4, lamps="wall")]
    for x in (-7.0, 7.0):
        holes.append(window(h, F, x, zs[0] + 2.0, 3.0, 7.2, top="arch", panes=(2, 4), frame="trim", fw=0.35,
                            gold="gold", keystone="trim", drape="open"))
    rusticate(h, F, -hw, hw, zs[0], zs[1], holes, seed=40)
    band(h, F, -hw, hw, zs[1] - 0.3, ht=0.75, out=0.5)
    balcony(h, F, -hw + 0.3, hw - 0.3, zs[1] + 0.5, depth=1.9, consoles=5)
    holes = []
    for x in (-6.4, 0.0, 6.4):
        holes.append(window(h, F, x, zs[1] + 0.6, 3.0, 8.2, panes=(2, 5), frame="trim", fw=0.35, gold="gold",
                            ped="trim", sill=None, drape="open"))
    for x in (-6.4, 0.0, 6.4):
        holes.append(window(h, F, x, zs[2] + 2.0, 2.8, 5.6, panes=(2, 3), frame="trim", fw=0.35, gold="gold",
                            hood="trim", drape="open"))
        railing(h, F, x - 1.9, x + 1.9, zs[2] + 1.2, 1.7, 0.75, key="iron", spacing=0.38, bar=0.1, top=0.18)
    band(h, F, -hw, hw, zs[2] - 0.3, ht=0.6, out=0.42)
    holes += [(-hw, hw, zs[2] - 0.4, zs[2] + 0.4)]
    ashlar(h, F, -hw + 1.6, hw - 1.6, zs[1] + 0.45, zs[3] - 1.4, holes, seed=41)
    quoins(h, F, [-hw, hw], zs[1] + 0.45, zs[3] - 1.4, key="stone", long=1.6, short=1.6, out=0.2)
    cornice(h, F, -hw, hw, zs[3] - 1.5, depth=1.5, ht=1.7, steps=3, dentils="trim", dent=0.5)
    # Back.
    holes = [door(h, B, -5.0, zs[0], 3.6, 8.0, panels=True, frame="trim", fw=0.45, keystone="trim", steps=4,
                  step_depth=0.8, knob="gold")]
    holes.append(window(h, B, 5.0, zs[0] + 2.2, 2.8, 6.0, top="arch", panes=(2, 3), frame="trim", drape="closed"))
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=42)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0):
        for x in (-6.0, 0.0, 6.0):
            window(h, B, x, z0, 2.8, 5.6, panes=(2, 3), frame="trim", fw=0.35, lintel="trim", drape=None)
    cornice(h, B, -hw, hw, zs[3] - 1.5, depth=1.0, ht=1.3, steps=2)
    # The mansard.
    z3 = zs[3]
    prof = [(-1.2, z3 + 0.25), (0.3, z3 + 0.9), (2.6, z3 + 9.2), (7.0, z3 + 10.8)]
    ri = roof(h, 0, 0, w, d, prof, axis="x", parapet=(True, True), style="slate", gable_key="wall", seed=43)
    for sy in (1, -1):
        cresting(h, (-hw + 0.6, sy * (hd - 7.0), z3 + 11.3), (hw - 0.6, sy * (hd - 7.0), z3 + 11.3))
    for x in (-6.4, 0.0, 6.4):
        dormer(h, ri, x, 1.0, 3.8, 5.6, wall="stone", key="roof", style="slate", barge="trim",
               win={"top": "arch", "panes": (2, 3), "frame": "trim", "gold": "gold", "drape": "open", "w": 2.4,
                    "h": 3.8})
    for x in (-4.0, 4.0):
        dormer(h, ri, x, 1.0, 3.6, 5.2, side=-1, wall="stone", key="roof", style="slate", barge="trim",
               win={"panes": (2, 2), "frame": "trim", "drape": "closed", "w": 2.2, "h": 3.2})
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), -2.5, z3 + 8, z3 + 14.0, cw=2.0, cd=3.0, pots=3, cap="trim", pot_key="ridge")
    h.solid(-hw, hw, -hd, hd, -2, z3)
    h.solid(-hw, hw, hd, hd + 1.9, zs[1] - 0.05, zs[1] + 0.5)
    return h.m


def inner_b():
    """Corner mansion with a round tower: four storeys of limestone over a rusticated base, deep blue awnings over
    the arched ground-floor windows, iron balconettes, a dentilled cornice and a hipped blue slate roof; the corner
    tower rises a storey higher under a tall slate cone with a gold finial. Corner on +X."""
    w, d = 28.0, 24.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseB", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", DEEPBLUE)
    zs = [1.8, 12.8, 23.6, 34.0, 44.0]
    h.plinth(zs[0], front=0.4, right=0.4)
    h.box("wall", -hw, hw, -hd, hd, zs[0] - 0.1, zs[4])
    F, R, B = h.front, h.right, h.back
    tc = V(hw - 3.2, hd - 3.2, 0)
    tr = 4.8
    # Ground floor.
    holes = [grand_door(h, F, -8.6, zs[0], 4.2, 8.6, steps=4, lamps="wall", surround="pilaster")]
    for x in (-1.6, 3.4):
        holes.append(window(h, F, x, zs[0] + 2.0, 3.0, 6.8, top="arch", panes=(2, 4), frame="trim", gold="gold",
                            keystone="trim", drape="half"))
        awning(h, F, x - 2.0, x + 2.0, zs[0] + 9.6, depth=2.2, drop=1.4, keys=("blue", "curtain"), stripe=0.9,
               rods="gold")
    rusticate(h, F, -hw, tc.x - 3.0, zs[0], zs[1], holes, seed=44)
    holes = []
    for s_ in (-3.4, 3.6):
        holes.append(window(h, R, s_, zs[0] + 2.0, 3.0, 6.8, top="arch", panes=(2, 4), frame="trim", gold="gold",
                            keystone="trim", drape="half"))
        awning(h, R, s_ - 2.0, s_ + 2.0, zs[0] + 9.6, depth=2.2, drop=1.4, keys=("blue", "curtain"), stripe=0.9,
               rods="gold")
    rusticate(h, R, -(tc.y - 3.0), hd, zs[0], zs[1], holes, seed=45)
    holes = [door(h, B, 6.0, zs[0], 3.6, 7.8, panels=True, frame="trim", steps=4, step_depth=0.8, knob="gold")]
    holes += [window(h, B, x, zs[0] + 2.2, 2.8, 5.8, panes=(2, 3), frame="trim", drape="closed") for x in (-8, -1)]
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=46)
    # Upper storeys: front and corner side.
    for f_, xs_, s0, s1 in ((F, (-9.6, -3.6, 2.2), -hw, tc.x - 3.0), (R, (-1.6, 6.4), -(tc.y - 3.0), hd)):
        band(h, f_, s0, s1, zs[1] - 0.3, ht=0.7, out=0.5)
        for zi, z0 in enumerate((zs[1] + 1.8, zs[2] + 1.8, zs[3] + 1.8)):
            for x in xs_:
                window(h, f_, x, z0, 2.8, 6.0 if zi == 0 else 5.2, panes=(2, 4 if zi == 0 else 3), frame="trim",
                       fw=0.35, gold="gold" if zi < 2 else None, ped="trim" if zi == 0 else None,
                       hood="trim" if zi == 1 else None, lintel="trim" if zi == 2 else None,
                       drape="open" if zi < 2 else "half")
                if zi == 0 and f_ is F:
                    railing(h, f_, x - 1.9, x + 1.9, z0 - 0.6, 1.8, 0.75, key="iron", spacing=0.38, bar=0.1,
                            top=0.18)
        quoins(h, f_, [s0 if f_ is F else s1], zs[1], zs[4] - 1.6, key="stone", long=1.7, short=1.0, out=0.22)
        cornice(h, f_, s0, s1, zs[4] - 1.6, depth=1.5, ht=1.7, steps=3, dentils="trim" if f_ is F else None, dent=0.5)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0, zs[3] + 2.0):
        for x in (-7.0, 3.0):
            window(h, B, x, z0, 2.6, 5.0, panes=(2, 3), frame="trim", fw=0.32, lintel="trim", drape=None)
    cornice(h, B, -hw, hw, zs[4] - 1.6, depth=1.0, ht=1.3, steps=2)
    # The round corner tower.
    h("found").lathe([(0.0, 0.0), (tr + 0.4, 0.0), (tr + 0.4, 1.0), (0.0, 1.0)], tc + UP * -2.0, tc + UP * zs[0],
                     segments=12, roll=30)
    zt = zs[4] + 8.6
    fcs = turret(h, tc, tr, zs[0] - 0.1, zt, sides=12, wall="stone", roof_key="roof", rise=15.0, flare=1.1, drop=0,
                 bands="trim", band_z=(zs[1] - 0.3, zs[2] - 0.3, zs[3] - 0.3, zs[4] - 1.2, zt - 1.0), roll=30,
                 finial="gold", courses=7)
    for zi, z0 in enumerate((zs[0] + 2.0, zs[1] + 1.8, zs[2] + 1.8, zs[3] + 1.8, zs[4] + 1.6)):
        for i in ((11, 0, 1) if zi == 4 else (0,)):
            window(h, fcs[i], 0, z0, 1.6, 5.0 if zi < 4 else 4.2, top="arch" if zi in (0, 4) else "flat",
                   panes=(1, 3), frame="trim", fw=0.3, gold="gold", drape="open" if i == 0 else "closed")
    ri = roof(h, 0, 0, w, d, gprof(d, zs[4], 10.0, oh=1.0, lift=0.3), axis="x", ends=("gable", "hip"),
              parapet=(True, False), style="slate", gable_key="wall", seed=47)
    chimney(h, -hw + 1.3, -3.0, zs[4], ri.z_top + 2.5, cw=2.0, cd=3.0, pots=3, cap="trim", pot_key="ridge")
    h.solid(-hw, hw, -hd, hd, -2, zs[4])
    h.m.collider((tr * 1.8, tr * 1.8, zt + 2), (tc.x, tc.y, zt / 2 - 1))
    return h.m


def inner_c():
    """Temple-fronted townhouse: a giant portico of four marble columns with gold capitals carries a pediment with
    a gold sunburst; behind it a tall door and windows; narrow flanking bays; a balustrade with urns along a flat
    roof over a low slate roof."""
    w, d = 24.0, 22.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseC", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", (34, 52, 112))
    zs = [1.8, 13.2, 25.0, 33.6]
    yf = hd - 6.0
    yp = hd - 1.8
    h.box("found", -hw, hw, -hd - 0.3, yf + 0.3, -2.0, zs[0], bevel=0.12)
    h.box("found", -9.4, 9.4, yf, yp, -2.0, zs[0], bevel=0.12)
    T = h("trim")
    for i in range(4):
        e = 0.3 * i
        h.box("trim", -9.4 - e, 9.4 + e, yp - 0.3, yp + 0.45 * (i + 1), -1.0, zs[0] - 0.45 * i, bevel=0.06)
    h.box("wall", -hw, hw, -hd, yf, zs[0] - 0.1, zs[3])
    F = face_y(yf)
    # Behind the portico.
    holes = [door(h, F, 0.0, zs[0], 4.6, 10.0, top="arch", double=True, panels=True, transom="gold", frame="trim",
                  fw=0.6, gold="gold", keystone="trim", knob="gold")]
    for x in (-5.0, 5.0):
        holes.append(window(h, F, x, zs[0] + 2.0, 3.0, 7.2, top="arch", panes=(2, 4), frame="trim", gold="gold",
                            keystone="trim"))
        holes.append(window(h, F, x, zs[1] + 1.6, 3.0, 6.8, panes=(2, 4), frame="trim", gold="gold", ped="trim",
                            drape="open"))
    holes.append(window(h, F, 0.0, zs[1] + 1.6, 3.2, 6.8, top="arch", panes=(2, 4), frame="trim", gold="gold",
                        keystone="trim", drape="open"))
    railing(h, F, -2.2, 2.2, zs[1] + 0.9, 1.8, 0.8, key="iron", spacing=0.38, bar=0.1, top=0.18, rings=True)
    band(h, F, -hw, hw, zs[1] - 0.3, ht=0.6, out=0.45)
    # Narrow flanks outside the portico.
    for x in (-10.5, 10.5):
        for z0 in (zs[0] + 2.0, zs[1] + 1.8, zs[2] + 1.6):
            holes.append(window(h, F, x, z0, 1.8, 5.2 if z0 < 30 else 4.2, panes=(1, 3), frame="trim", fw=0.3,
                                gold="gold", drape="closed", sill="trim"))
    for x in (-7.5, 7.5):
        pilaster(h, F, x, zs[0], zs[2], w=1.4, out=0.4, cap="gold")
        holes.append((x - 1.0, x + 1.0, -5, zs[2] + 0.5))
    rusticate(h, F, -hw, hw, zs[0], zs[1] - 0.3, holes, seed=48)
    ashlar(h, F, -hw, hw, zs[1] + 0.3, zs[3] - 1.4, holes, seed=49)
    # The portico: giant columns, an entablature with a gold frieze, a pediment with a gold sunburst.
    yc = yp - 1.25
    for x in (-7.5, -2.5, 2.5, 7.5):
        column(h, (x, yc, zs[0]), zs[2], 0.8)
    ye = yp + 0.1
    T.box((19.0, ye - yf + 0.3, 1.2), (0, (yf - 0.3 + ye) / 2, zs[2] + 0.6), bevel=0.08)
    h("gold").box((18.4, 0.2, 0.4), (0, ye + 0.05, zs[2] + 0.75))
    T.box((19.6, ye + 0.4 - yf + 0.3, 0.5), (0, (yf - 0.3 + ye + 0.4) / 2, zs[2] + 1.45), bevel=0.06)
    zp = zs[2] + 1.7
    yr = ye + 0.3
    roof(h, 0, (yf + yr) / 2, yr - yf, 19.0, gprof(19.0, zp, 4.6, oh=0.35, lift=0.1), axis="y",
         verge=(0.0, 0.5), gables=(False, True), gable_key="trim", barge="trim", style="slate", collide=False,
         seed=50)
    fp = face_y(yr)
    star(h, fp, 0.0, zp + 1.6, 1.3, 0.0, 0.18, key="gold", points=10)
    for x, zz in ((0.0, zp + 5.0), (-9.4, zp + 0.5), (9.4, zp + 0.5)):
        h("gold").lathe([(0.0, 0.0), (0.4, 0.0), (0.25, 0.4), (0.45, 0.9), (0.12, 1.4), (0.0, 1.7)],
                        (x, yr + 0.2, zz), segments=8)
    # Flat roof with balustrade and a low slate roof behind it.
    cornice(h, F, -hw, hw, zs[3] - 1.4, depth=1.2, ht=1.4, steps=3, dentils="trim", dent=0.45)
    balustrade(h, face_y(yf - 0.6), -hw, hw, zs[3], ht=2.5, o=0.0)
    for x in (-hw + 0.4, -9.0, 9.0, hw - 0.4):
        urn(h, (x, yf - 0.6, zs[3] + 2.55), k=1.1)
    roof(h, 0, -2.2, w, d - 6.0 - 2.4, gprof(d - 8.4, zs[3], 3.6, oh=-0.6, lift=0.2), axis="x",
         parapet=(True, True), style="slate", gable_key="wall", seed=51)
    B = h.back
    door(h, B, 4.0, zs[0], 3.6, 7.8, panels=True, frame="trim", steps=4, step_depth=0.8, knob="gold")
    for z0 in (zs[0] + 2.2, zs[1] + 1.8, zs[2] + 1.4):
        for x in ((-6.0,) if z0 < 10 else (-6.0, 0.0, 6.0)):
            window(h, B, x, z0, 2.6, 5.2 if z0 < 30 else 4.2, panes=(2, 3), frame="trim", lintel="trim",
                   drape="closed")
    cornice(h, B, -hw, hw, zs[3] - 1.4, depth=0.9, ht=1.2, steps=2)
    h.box("trim", -hw, hw, -hd, -hd + 1.0, zs[3] - 0.1, zs[3] + 2.0, bevel=0.08)
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), -6.0, zs[3], zs[3] + 6.5, cw=2.0, cd=2.6, pots=2, cap="trim", pot_key="ridge")
    h.solid(-hw, hw, -hd, yf, -2, zs[3] + 2.5)
    h.solid(-9.4, 9.4, yf, yp, -2, zs[0])
    h.solid(-9.6, 9.6, yf, yr, zs[2], zp + 4.0)
    for x in (-7.5, -2.5, 2.5, 7.5):
        h.solid(x - 0.8, x + 0.8, yc - 0.8, yc + 0.8, zs[0], zs[2])
    return h.m


def inner_d():
    """Narrow townhouse with a curved bell gable: four storeys of limestone, a three-sided stone bay window through
    two storeys topped by an iron-railed balcony, gold-trimmed windows, and a scrolled gable with urns, an oculus
    and a gold finial in front of a steep slate roof."""
    w, d = 16.0, 20.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseD", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", (92, 40, 46))
    zs = [1.8, 12.4, 22.8, 32.8, 42.4]
    h.plinth(zs[0], front=0.4)
    h.box("wall", -hw, hw, -hd, hd, zs[0] - 0.1, zs[4])
    F, B = h.front, h.back
    holes = [grand_door(h, F, -3.6, zs[0], 3.6, 8.4, steps=4, surround=None, lamps=None),
             window(h, F, 3.8, zs[0] + 2.0, 3.0, 6.6, top="arch", panes=(2, 4), frame="trim", gold="gold",
                    keystone="trim", drape="half")]
    wall_lamp(h, F, -6.6, zs[0] + 6.2)
    rusticate(h, F, -hw, hw, zs[0], zs[1], holes, seed=52)
    band(h, F, -hw, hw, zs[1] - 0.3, ht=0.7, out=0.5)
    bay(h, F, 0.0, zs[1] + 0.8, zs[3] - 0.4, 7.2, 2.0, wall="stone", corbel="trim", posts="trim", cap="trim",
        win={"panes": (1, 3), "frame": "trim", "fw": 0.3, "gold": "gold", "sill": "trim", "drape": "open"},
        levels=[(zs[1] + 2.2, 6.0), (zs[2] + 1.8, 6.0)], drop=2.4)
    holes = []
    for z0 in (zs[1] + 2.2, zs[2] + 1.8):
        for x in (-6.0, 6.0):
            holes.append(window(h, F, x, z0, 2.0, 6.0, panes=(1, 3), frame="trim", fw=0.3, gold="gold",
                                hood="trim", drape="closed"))
    door(h, F, 0.0, zs[3] + 0.7, 3.0, 7.0, double=True, panels=True, frame="trim", fw=0.4, gold="gold", knob="gold",
         lintel="trim")
    for x in (-5.0, 5.0):
        holes.append(window(h, F, x, zs[3] + 1.8, 2.4, 5.2, panes=(2, 3), frame="trim", fw=0.3, gold="gold",
                            ped="trim", drape="open"))
    band(h, F, -hw, hw, zs[3] - 0.3, ht=0.6, out=0.45)
    ashlar(h, F, -hw, hw, zs[1] + 0.4, zs[4] - 1.2, holes + [(-4.2, 4.2, zs[1], zs[4]),
                                                               (-hw, hw, zs[3] - 0.4, zs[3] + 0.4)], seed=53)
    cornice(h, F, -hw, hw, zs[4] - 1.2, depth=1.0, ht=1.2, steps=2)
    # The bell gable and the steep roof behind it.
    z_sh = zs[4] + 1.0
    neck = 5.0
    z_neck = z_sh + (hw - neck / 2) + 1.2
    z_top = z_neck + 2.8
    bell_gable(h, F, w, zs[4] - 1.0, z_sh, neck, z_neck, z_top)
    window(h, F, 0, zs[4] + 1.0, 2.8, 4.2, top="arch", panes=(2, 3), frame="trim", gold="gold", drape="open")
    oculus(h, F, 0, z_neck - 0.6, 0.85, frame="trim", cross="gold", keys=4)
    rise = 8.0
    roof(h, 0, -0.3, d - 0.6, w, gprof(w, zs[4], rise, oh=-0.2, lift=0.3), axis="y", verge=(0.9, 0.0),
         gables=(True, False), gable_key="wall", barge="trim", style="slate", seed=54)
    # Back.
    holes = [door(h, B, 3.6, zs[0], 3.4, 7.8, panels=True, frame="trim", steps=4, step_depth=0.8, knob="gold")]
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=55)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0, zs[3] + 2.0):
        for x in (-3.6, 3.6):
            window(h, B, x, z0, 2.6, 5.4, panes=(2, 3), frame="trim", lintel="trim", drape="closed")
    window(h, B, 0, zs[4] + 1.0, 2.4, 3.6, panes=(2, 2), frame="trim", drape="closed")
    chimney(h, -hw + 1.3, -4.0, zs[4], zs[4] + rise + 2.6, cw=2.0, cd=2.6, pots=2, cap="trim", pot_key="ridge")
    h.solid(-hw, hw, -hd, hd, -2, zs[4])
    return h.m


def inner_e():
    """Roof-garden house: a rusticated ground floor with a columned door and lamp posts, pedimented windows, an open
    loggia of five columns and arches on the top floor, and a balustraded roof terrace with clipped trees, planters,
    a pergola under a deep blue canopy and a little stair pavilion with a gold finial."""
    w, d = 24.0, 20.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseE", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", DEEPBLUE)
    zs = [1.8, 13.0, 24.2, 34.4]
    yl = hd - 2.6
    h.plinth(zs[0], front=0.4)
    h.box("wall", -hw, hw, -hd, hd, zs[0] - 0.1, zs[2] + 0.1)
    h.box("wall", -hw, hw, -hd, yl, zs[2], zs[3])
    F, B = h.front, h.back
    holes = [grand_door(h, F, 0.0, zs[0], 4.0, 8.6, steps=4, surround="column", lamps="post")]
    for x in (-8.2, 8.2):
        holes.append(window(h, F, x, zs[0] + 2.0, 3.0, 6.6, top="arch", panes=(2, 4), frame="trim", gold="gold",
                            keystone="trim", drape="open"))
    rusticate(h, F, -hw, hw, zs[0], zs[1], holes, seed=56)
    band(h, F, -hw, hw, zs[1] - 0.3, ht=0.7, out=0.5)
    holes = []
    for i, x in enumerate((-8.4, -2.8, 2.8, 8.4)):
        holes.append(window(h, F, x, zs[1] + 1.8, 2.8, 6.2, panes=(2, 4), frame="trim", gold="gold",
                            ped="trim" if i in (0, 3) else None, hood="trim" if i in (1, 2) else None, drape="open"))
        if i in (1, 2):
            railing(h, F, x - 1.9, x + 1.9, zs[1] + 1.1, 1.7, 0.75, key="iron", spacing=0.38, bar=0.1, top=0.18)
    ashlar(h, F, -hw, hw, zs[1] + 0.4, zs[2] - 0.6, holes, seed=57)
    # The loggia: a floor, five columns carrying an arcaded wall, French windows behind.
    h.box("trim", -hw, hw, yl - 0.2, hd + 0.3, zs[2] - 0.6, zs[2] + 0.25, bevel=0.08)
    ya = hd - 0.6
    for x in (-9.6, -4.8, 0.0, 4.8, 9.6):
        column(h, (x, ya, zs[2] + 0.25), zs[2] + 5.6, 0.45)
        h.solid(x - 0.5, x + 0.5, ya - 0.5, ya + 0.5, zs[2], zs[2] + 5.6)
    for sx in (-1, 1):
        h.box("stone", sx * hw, sx * (hw - 1.1), ya - 0.6, ya + 0.45, zs[2] + 0.2, zs[2] + 5.7, bevel=0.06)
    arcade(h, face_y(ya), -hw, hw, [-7.2, -2.4, 2.4, 7.2], zs[2] + 5.6, 1.95, zs[3], -0.6, 0.45)
    Fl = face_y(yl)
    for x in (-7.2, -2.4, 2.4, 7.2):
        window(h, Fl, x, zs[2] + 0.5, 2.4, 6.2, panes=(2, 4), frame="trim", gold="gold", sill=None, drape="open")
    wall_lamp(h, Fl, 0.0, zs[2] + 5.0, arm=0.8)
    Fa = face_y(ya + 0.45)
    cornice(h, Fa, -hw, hw, zs[3] - 1.2, depth=1.1, ht=1.3, steps=3, dentils="trim", dent=0.45)
    # The roof terrace.
    zt = zs[3] + 0.3
    h.box("found", -hw, hw, -hd, ya + 0.4, zs[3] - 0.1, zt)
    balustrade(h, face_y(ya - 0.2), -hw, hw, zt, ht=2.4)
    for sx in (-1, 1):
        h.box("trim", sx * hw, sx * (hw - 0.8), -hd, ya - 0.6, zt, zt + 1.8, bevel=0.08)
    h.box("trim", -hw, hw, -hd, -hd + 0.8, zt, zt + 1.8, bevel=0.08)
    for x in (-8.6, 8.6):
        h.box("trim", x - 1.3, x + 1.3, 3.0, 5.6, zt, zt + 1.2, bevel=0.1)
        tree(h, (x, 4.3, zt + 1.2), ht=5.0, r=1.7, seed=int(x + 20))
    for x in (-4.6, 4.6):
        h.box("trim", x - 1.4, x + 1.4, ya - 1.9, ya - 0.9, zt, zt + 0.9, bevel=0.08)
        bush(h, (x - 0.6, ya - 1.4, zt + 1.3), 0.75, seed=int(x + 30), sub=0)
        bush(h, (x + 0.6, ya - 1.4, zt + 1.3), 0.7, seed=int(x + 31), sub=0)
        h("flowers").ico(0.22, (x, ya - 1.1, zt + 1.6), subdivisions=0)
    I = h("gold")
    for x in (-3.4, 3.4):
        for y in (-3.0, 2.0):
            I.cylinder(0.14, 0.14, (x, y, zt), (x, y, zt + 5.4), segments=6)
        I.cylinder(0.12, 0.12, (x, -3.4, zt + 5.4), (x, 2.4, zt + 5.4), segments=6)
    slab(h("blue"), [V(-4.0, 2.6, zt + 5.6), V(4.0, 2.6, zt + 5.6), V(4.0, -3.6, zt + 6.2), V(-4.0, -3.6, zt + 6.2)],
         0.15, V(0, 0.1, 1).normalized())
    # The stair pavilion.
    h.box("stone", -10.6, -5.4, -9.4, -4.4, zt - 0.2, zt + 6.6, bevel=0.1)
    fk = face_y(-4.4)
    door(h, fk, -8.0, zt, 2.4, 5.2, panels=True, frame="trim", fw=0.4, gold="gold", knob="gold")
    roof(h, -8.0, -6.9, 5.2, 5.0, gprof(5.0, zt + 6.6, 3.6, oh=0.5, lift=0.1), axis="x", ends=("hip", "hip"),
         style="slate", collide=False, seed=58)
    h("gold").lathe([(0.0, 0.0), (0.3, 0.0), (0.16, 0.5), (0.28, 0.8), (0.07, 1.2), (0.05, 2.0), (0.0, 2.2)],
                    (-8.0, -6.9, zt + 10.2), segments=8)
    # Back.
    holes = [door(h, B, 5.0, zs[0], 3.6, 7.8, panels=True, frame="trim", steps=4, step_depth=0.8, knob="gold")]
    holes += [window(h, B, x, zs[0] + 2.2, 2.6, 5.8, panes=(2, 3), frame="trim", drape=None) for x in (-6.0, 0.0)]
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=59)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0):
        for x in (-6.0, 0.0, 6.0):
            window(h, B, x, z0, 2.6, 5.4, panes=(2, 3), frame="trim", lintel="trim", drape=None)
    chimney(h, 7.5, -8.0, zt, zt + 5.0, cw=2.4, cd=2.0, pots=2, cap="trim", pot_key="ridge")
    h.solid(-hw, hw, -hd, hd, -2, zs[2])
    h.solid(-hw, hw, -hd, yl, zs[2], zt)
    h.solid(-hw, hw, ya - 0.6, hd, zs[2] + 5.6, zt)
    return h.m


def inner_f():
    """Twin-pavilion townhouse: two square corner pavilions stand forward and rise above the eaves under steep slate
    pyramids with gold finials; between them a columned door under a stone balcony, pedimented French windows and a
    slate roof with a central dormer."""
    w, d = 26.0, 22.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseF", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", (34, 52, 112))
    zs = [1.8, 13.0, 24.2, 34.6]
    zp = 41.2
    yc = hd - 1.2
    px = 7.0
    h.plinth(zs[0], front=0.4)
    h.box("wall", -hw, hw, -hd, yc, zs[0] - 0.1, zs[3])
    for sx in (-1, 1):
        h.box("wall", sx * px, sx * hw, hd - 6.0, hd, zs[0] - 0.1, zp)
    F, Fc, B = h.front, face_y(yc), h.back
    # Pavilions.
    for sx in (-1, 1):
        x = sx * (hw + px) / 2
        holes = [window(h, F, x, zs[0] + 2.0, 3.0, 6.6, top="arch", panes=(2, 4), frame="trim", gold="gold",
                        keystone="trim", drape="open")]
        rusticate(h, F, *((px, hw) if sx > 0 else (-hw, -px)), zs[0], zs[1], holes, seed=60 + sx)
        holes = [window(h, F, x, zs[1] + 1.8, 3.0, 6.4, panes=(2, 4), frame="trim", gold="gold", ped="trim",
                        drape="open"),
                 window(h, F, x, zs[2] + 1.8, 2.8, 5.6, panes=(2, 3), frame="trim", gold="gold", hood="trim",
                        drape="open"),
                 oculus(h, F, x, zs[3] + 2.8, 1.1, frame="trim", cross="gold", keys=4)]
        a, b = (px, hw) if sx > 0 else (-hw, -px)
        ashlar(h, F, a, b, zs[1] + 0.4, zp - 1.3, holes + [(a, b, zs[1] - 0.6, zs[1] + 0.4)], seed=62 + sx)
        band(h, F, a, b, zs[1] - 0.3, ht=0.7, out=0.5)
        quoins(h, F, [sx * hw, sx * px], zs[0], zp - 1.3, key="stone", long=1.5, short=0.9, out=0.3,
               dirs=[-sx, sx], hq=1.75)
        cornice(h, F, a, b, zp - 1.3, depth=1.1, ht=1.2, steps=3)
        fs = Face((sx * px, hd - 3.0, 0), (-sx, 0, 0))
        cornice(h, fs, -3.0, 3.0, zp - 1.3, depth=1.1, ht=1.2, steps=3)
        roof(h, x, hd - 3.0, 6.0, 6.0, gprof(6.0, zp, 8.6, oh=0.7, lift=0.1), axis="x", ends=("hip", "hip"),
             style="slate", collide=False, seed=64 + sx)
        h("gold").lathe([(0.0, 0.0), (0.34, 0.0), (0.18, 0.5), (0.32, 0.85), (0.08, 1.3), (0.06, 2.6), (0.0, 2.9)],
                        (x, hd - 3.0, zp + 8.4), segments=8)
        h("gold").ball(0.3, (x, hd - 3.0, zp + 9.6), segments=8, rings=6)
    # The centre.
    holes = [grand_door(h, Fc, 0.0, zs[0], 4.0, 8.6, steps=4, surround="column", lamps="wall", step_depth=0.75)]
    rusticate(h, Fc, -px, px, zs[0], zs[1], holes, seed=66)
    band(h, Fc, -px, px, zs[1] - 0.3, ht=0.7, out=0.5)
    balcony(h, Fc, -6.4, 6.4, zs[1] + 0.5, depth=1.7, consoles=4)
    holes = []
    for x in (-4.4, 0.0, 4.4):
        holes.append(window(h, Fc, x, zs[1] + 0.6, 2.6, 7.4, panes=(2, 5), frame="trim", gold="gold", ped="trim",
                            sill=None, drape="open"))
        holes.append(window(h, Fc, x, zs[2] + 1.8, 2.6, 5.6, panes=(2, 3), frame="trim", gold="gold", hood="trim",
                            drape="open"))
    ashlar(h, Fc, -px, px, zs[1] + 0.4, zs[3] - 1.4, holes, seed=67)
    cornice(h, Fc, -px, px, zs[3] - 1.4, depth=1.4, ht=1.6, steps=3, dentils="trim", dent=0.5)
    S = yc + hd
    ri = roof(h, 0, (yc - hd) / 2, w, S, gprof(S, zs[3], 8.4, oh=1.0, lift=0.3), axis="x", parapet=(True, True),
              style="slate", gable_key="wall", seed=68)
    dormer(h, ri, 0.0, 2.0, 4.0, 5.4, wall="stone", key="roof", style="slate", barge="trim",
           win={"top": "arch", "panes": (2, 3), "frame": "trim", "drape": "open", "w": 2.4, "h": 3.6})
    # Back.
    holes = [door(h, B, 6.0, zs[0], 3.6, 7.8, panels=True, frame="trim", steps=4, step_depth=0.8, knob="gold")]
    holes += [window(h, B, x, zs[0] + 2.2, 2.6, 5.8, panes=(2, 3), frame="trim", drape=None) for x in (-8.0, -1.0)]
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=69)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0):
        for x in (-6.0, 6.0):
            window(h, B, x, z0, 2.6, 5.4, panes=(2, 3), frame="trim", lintel="trim", drape=None)
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), -4.0, zs[3], ri.z_top + 2.0, cw=2.0, cd=2.8, pots=1, cap="trim", pot_key="ridge")
    h.solid(-hw, hw, -hd, yc, -2, zs[3])
    for sx in (-1, 1):
        h.solid(min(sx * px, sx * hw), max(sx * px, sx * hw), hd - 6.0, hd, -2, zp)
    return h.m


def inner_g():
    """Bow-fronted townhouse: a curved five-sided bow rises through all three storeys under its own rounded slate
    cap, with arched, pedimented and gold-trimmed windows on its faces; a side door with lamp posts, coped party
    gables, tall chimneys and two arched dormers."""
    w, d = 20.0, 20.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseG", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", (34, 52, 112))
    zs = [1.8, 13.0, 24.2, 34.6]
    rx, ry = 5.6, 2.8
    Rz = G.rot(-90, 0, 0)
    pts = [(rx * math.cos(a), hd + ry * math.sin(a)) for a in linspace(0, math.pi, 6)]

    def bow_outline(g):
        return [(rx + g, hd - 0.3)] + [(x * (1 + g / rx), hd + (y - hd) * (1 + g / ry) + (g if abs(x) < rx else 0))
                                        for x, y in pts] + [(-rx - g, hd - 0.3)]

    h.plinth(zs[0], front=0.4)
    h("found").plate(bow_outline(0.4), zs[0] + 2.0, at=(0, 0, (zs[0] - 2.0) / 2), r=Rz)
    h.box("wall", -hw, hw, -hd, hd, zs[0] - 0.1, zs[3])
    h("stone").plate(bow_outline(0.0), zs[3] - zs[0] + 0.1, at=(0, 0, (zs[0] - 0.1 + zs[3]) / 2), r=Rz)
    facets = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = V(x1 - x0, y1 - y0, 0)
        facets.append((Face(((x0 + x1) / 2, (y0 + y1) / 2, 0), (t.y, -t.x, 0)), t.length))
    T = h("trim")
    for zz, ht_, out_ in ((zs[1] - 0.3, 0.7, 0.5), (zs[2] - 0.3, 0.6, 0.42)):
        for fc, fl in facets:
            fc.box(T, -fl / 2 - 0.12, fl / 2 + 0.12, zz, zz + ht_, -0.12, out_, bevel=0.06)
    for fc, fl in facets:
        cornice(h, fc, -fl / 2 - 0.12, fl / 2 + 0.12, zs[3] - 1.4, depth=1.2, ht=1.4, steps=3)
    for fc, fl in facets[1:4]:
        ww = fl - 1.2
        window(h, fc, 0, zs[0] + 2.0, ww, 6.6, top="arch", panes=(2, 4), frame="trim", gold="gold", keystone="trim",
               drape="open")
        window(h, fc, 0, zs[1] + 1.8, ww, 6.2, panes=(2, 4), frame="trim", gold="gold", ped="trim", drape="open")
        window(h, fc, 0, zs[2] + 1.8, ww, 5.4, panes=(2, 3), frame="trim", gold="gold", hood="trim", drape="open")
    # The bow's rounded cap.

    def ring(g, z, squash):
        return [V(x * (1 + g / rx), hd - 0.3 + (y - hd + 0.3) * squash + g * squash, z) for x, y in
                [(rx, hd - 0.3)] + pts + [(-rx, hd - 0.3)]]

    h("ridge").loft([ring(0.55, zs[3] - 0.15, 1.0), ring(0.55, zs[3] + 0.3, 1.0), ring(0.3, zs[3] + 2.4, 0.62),
                    ring(0.0, zs[3] + 4.6, 0.08)])
    h("gold").ball(0.32, (0, hd + 0.2, zs[3] + 4.7), segments=8, rings=6)
    # The flat parts either side.
    F, B = h.front, h.back
    holes = [door(h, F, -7.9, zs[0], 3.0, 8.4, top="arch", panels=True, transom="gold", frame="trim", fw=0.5,
                  gold="gold", keystone="trim", steps=4, step_depth=0.8, knob="gold")]
    post_lamp(h, F.pt(-5.4, 0.0, 3.6), ht=4.8)
    holes.append(window(h, F, 7.9, zs[0] + 2.0, 2.6, 6.6, top="arch", panes=(2, 4), frame="trim", gold="gold",
                        keystone="trim", drape="open"))
    rusticate(h, F, -hw, hw, zs[0], zs[1], holes + [(-rx - 0.2, rx + 0.2, -5, 50)], seed=70)
    holes = []
    for z0, ht_ in ((zs[1] + 1.8, 6.2), (zs[2] + 1.8, 5.4)):
        for x in (-7.9, 7.9):
            holes.append(window(h, F, x, z0, 2.2, ht_, panes=(2, 3), frame="trim", gold="gold", hood="trim",
                                drape="closed"))
    for z in (zs[1] - 0.3, zs[2] - 0.3):
        band(h, F, -hw, -rx, z, ht=0.65, out=0.45)
        band(h, F, rx, hw, z, ht=0.65, out=0.45)
    ashlar(h, F, -hw, hw, zs[1] + 0.4, zs[3] - 1.4, holes + [(-rx - 0.2, rx + 0.2, -5, 50)], seed=71)
    cornice(h, F, -hw, -rx, zs[3] - 1.4, depth=1.2, ht=1.4, steps=3)
    cornice(h, F, rx, hw, zs[3] - 1.4, depth=1.2, ht=1.4, steps=3)
    ri = roof(h, 0, 0, w, d, gprof(d, zs[3], 9.0, oh=0.9, lift=0.3), axis="x", parapet=(True, True), style="slate",
              gable_key="wall", seed=72)
    for x in (-7.6, 7.6):
        dormer(h, ri, x, 2.0, 3.4, 5.0, wall="stone", key="roof", style="slate", barge="trim",
               win={"top": "arch", "panes": (2, 3), "frame": "trim", "gold": "gold", "drape": "open", "w": 2.0,
                    "h": 3.4})
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), -2.0, zs[3], ri.z_top + 3.2, cw=2.0, cd=3.4, pots=3, cap="trim", pot_key="ridge")
    holes = [door(h, B, -5.0, zs[0], 3.4, 7.8, panels=True, frame="trim", steps=4, step_depth=0.8, knob="gold")]
    holes.append(window(h, B, 4.0, zs[0] + 2.2, 2.6, 5.8, panes=(2, 3), frame="trim", drape=None))
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=73)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0):
        for x in (-5.0, 4.0):
            window(h, B, x, z0, 2.6, 5.4, panes=(2, 3), frame="trim", lintel="trim", drape=None)
    h.solid(-hw, hw, -hd, hd, -2, zs[3])
    h.solid(-rx, rx, hd, hd + ry, -2, zs[3])
    return h.m


def inner_h():
    """Arcaded palazzo: a ground-floor arcade of columns and round arches shelters shop doors and windows under
    hanging lanterns; above, giant pilasters frame pedimented gold-trimmed windows, deep blue banners hang between
    them, small attic windows sit under a deep bracketed cornice, and a low slate roof hides behind."""
    w, d = 24.0, 22.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseH", "CityInner", w, d)
    h.alias("chimney", "stone")
    zs = [1.2, 12.8, 23.8, 33.6, 41.2]
    yb = hd - 3.6
    ya = hd - 0.7
    h.plinth(zs[0], front=0.3)
    h.box("wall", -hw, hw, -hd, yb, zs[0] - 0.1, zs[4])
    h.box("wall", -hw, hw, yb - 0.5, hd, zs[1] - 0.7, zs[4])
    # The arcade.
    for x in (-7.2, -2.4, 2.4, 7.2):
        column(h, (x, ya, zs[0]), 7.6, 0.6)
        h.solid(x - 0.6, x + 0.6, ya - 0.6, ya + 0.6, zs[0], 7.6)
    for sx in (-1, 1):
        h.box("stone", sx * hw, sx * (hw - 1.6), yb, hd, zs[0], 7.7, bevel=0.1)
        h.solid(min(sx * hw, sx * (hw - 1.6)), max(sx * hw, sx * (hw - 1.6)), yb, hd, zs[0], zs[1])
    arcade(h, face_y(ya), -hw, hw, [-9.6, -4.8, 0.0, 4.8, 9.6], 7.6, 1.95, zs[1] - 0.3, -0.7, 0.7)
    Fb = face_y(yb)
    for i, x in enumerate((-9.6, -4.8, 0.0, 4.8, 9.6)):
        if i % 2:
            door(h, Fb, x, zs[0], 3.0, 7.0, double=True, panels=True, frame="trim", fw=0.4, gold="gold", knob="gold",
                 lintel="trim")
        else:
            shop_window(h, Fb, x, zs[0] + 2.6, 3.2, 4.2, frame="trim", stall="door")
        c = V(x, (yb + ya) / 2, zs[1] - 0.7)
        h("iron").cylinder(0.05, 0.05, c, c - UP * 1.9, segments=4)
        h("iron").lathe([(0.0, 0.0), (0.42, 0.0), (0.42, 0.08), (0.0, 0.45)], c - UP * 2.0, segments=4, roll=45)
        h("glow").box((0.5, 0.5, 0.75), c - UP * 2.45)
        h("iron").box((0.6, 0.6, 0.1), c - UP * 2.85)
    # Upper storeys: giant pilasters, windows, banners.
    F, B = h.front, h.back
    T = h("trim")
    band(h, F, -hw, hw, zs[1] - 0.3, ht=0.7, out=0.5)
    holes = [(-hw, hw, zs[1] - 0.4, zs[1] + 0.6)]
    for x in (-11.3, -7.2, -2.4, 2.4, 7.2, 11.3):
        pilaster(h, F, x, zs[1] + 0.4, zs[3] - 0.2, w=1.2, out=0.38, cap="gold")
        holes.append((x - 0.9, x + 0.9, zs[1], zs[3]))
    for x in (-9.6, -4.8, 0.0, 4.8, 9.6):
        holes.append(window(h, F, x, zs[1] + 1.8, 2.4, 6.4, panes=(2, 4), frame="trim", gold="gold", ped="trim",
                            drape="open"))
        holes.append(window(h, F, x, zs[2] + 1.6, 2.4, 5.4, panes=(2, 3), frame="trim", gold="gold", hood="trim",
                            drape="open"))
        holes.append(window(h, F, x, zs[3] + 1.6, 2.0, 2.8, panes=(2, 2), frame="trim", fw=0.3, drape="closed",
                            sill="trim"))
    for x in (-7.2, 7.2):
        banner(h, F, x, zs[3] - 1.2, length=5.6, width=1.5)
    F.box(T, -hw, hw, zs[3] - 0.3, zs[3] + 0.6, -0.12, 0.6, bevel=0.07)
    F.box(h("gold"), -hw, hw, zs[3] + 0.1, zs[3] + 0.4, 0.5, 0.66)
    holes.append((-hw, hw, zs[3] - 0.4, zs[3] + 0.7))
    ashlar(h, F, -hw, hw, zs[1] + 0.4, zs[4] - 1.0, holes, seed=74)
    cornice(h, F, -hw, hw, zs[4] - 1.0, depth=2.2, ht=1.3, steps=2)
    for i in range(11):
        x = -hw + 0.9 + (w - 1.8) * i / 10
        console(h, "trim", F, x, zs[4] - 0.95, depth=1.6, height=1.3, width=0.5)
    roof(h, 0, 0, w, d, gprof(d, zs[4] + 0.3, 4.5, oh=1.4, lift=0.2), axis="x", parapet=(True, True),
         style="slate", gable_key="wall", seed=75)
    # Back.
    holes = [door(h, B, 0.0, zs[0], 3.6, 7.8, panels=True, frame="trim", steps=2, step_depth=0.8, knob="gold")]
    holes += [window(h, B, x, zs[0] + 2.4, 2.6, 5.6, panes=(2, 3), frame="trim", drape=None) for x in (-7.0, 7.0)]
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=76)
    for z0, ht_ in ((zs[1] + 2.0, 5.6), (zs[2] + 2.0, 5.0), (zs[3] + 1.8, 2.8)):
        for x in (-7.0, 0.0, 7.0):
            window(h, B, x, z0, 2.4, ht_, panes=(2, 2), frame="trim", lintel="trim", drape=None)
    cornice(h, B, -hw, hw, zs[4] - 1.0, depth=1.2, ht=1.2, steps=2)
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), -3.0, zs[4], zs[4] + 7.5, cw=2.0, cd=3.0, pots=2, cap="trim", pot_key="ridge")
    h.solid(-hw, hw, -hd, yb, -2, zs[4])
    h.solid(-hw, hw, yb, hd, zs[1] - 0.7, zs[4])
    return h.m


def inner_i():
    """Gothic merchant's house: pointed-arch windows with gold tracery, buttresses at the corners, a two-storey
    stone oriel with a spired cap, and a tall coped front gable with crockets, pinnacles and a gold-spoked rose
    window over a steep slate roof."""
    w, d = 18.0, 22.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseI", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", (92, 40, 46))
    zs = [1.8, 12.6, 22.8, 32.6, 42.0]
    h.plinth(zs[0], front=0.4)
    h.box("wall", -hw, hw, -hd, hd, zs[0] - 0.1, zs[4])
    F, B = h.front, h.back
    S_ = h("stone")
    for sx in (-1, 1):
        for z0, z1, dep in ((zs[0] - 0.1, zs[1], 1.3), (zs[1], zs[3], 1.0), (zs[3], zs[4] + 0.6, 0.7)):
            F.box(S_, sx * hw, sx * (hw - 1.1), z0, z1, -0.1, dep, bevel=0.1)
            F.plate(S_, [(sx * hw, z1), (sx * (hw - 1.1), z1), (sx * (hw - 1.1), z1 + 0.55)][::sx], -0.1, dep)
    holes = [door(h, F, 0.0, zs[0], 4.0, 9.4, top="point", double=True, panels=True, frame="trim", fw=0.55,
                  gold="gold", voussoirs="trim", steps=4, step_depth=0.85, knob="gold")]
    wall_lamp(h, F, -4.0, zs[0] + 6.6)
    holes.append(window(h, F, 5.0, zs[0] + 2.0, 2.4, 7.0, top="point", panes=(2, 3), frame="trim", gold="gold",
                        voussoirs="trim", drape="open"))
    holes.append(window(h, F, -5.6, zs[0] + 3.0, 1.6, 4.6, top="point", panes=(1, 2), frame="trim", gold="gold",
                        drape="closed"))
    rusticate(h, F, -hw + 1.1, hw - 1.1, zs[0], zs[1], holes, seed=77)
    band(h, F, -hw + 1.1, hw - 1.1, zs[1] - 0.3, ht=0.7, out=0.5)
    bay(h, F, 0.0, zs[1] + 0.8, zs[3] - 0.6, 6.0, 1.8, wall="stone", corbel="trim", posts="trim", roof_key="roof",
        rise=4.4, drop=2.6, levels=[(zs[1] + 2.0, 6.4), (zs[2] + 1.8, 6.0)],
        win={"top": "point", "panes": (1, 3), "frame": "trim", "fw": 0.28, "gold": "gold", "sill": "trim",
             "drape": "open"})
    h("gold").ball(0.3, F.pt(0, zs[3] - 0.6 + 4.5, -0.2), segments=8, rings=6)
    holes = [(-3.4, 3.4, zs[1], zs[3] + 4.0)]
    for z0, ht_ in ((zs[1] + 2.0, 6.4), (zs[2] + 1.8, 6.0)):
        for x in (-5.6, 5.6):
            holes.append(window(h, F, x, z0, 2.0, ht_, top="point", panes=(2, 3), frame="trim", gold="gold",
                                fw=0.3, drape="open"))
    for x in (-4.4, 0.0, 4.4):
        holes.append(window(h, F, x, zs[3] + 1.8, 2.0, 5.6, top="point", panes=(2, 3), frame="trim", gold="gold",
                            fw=0.3, drape="open" if x else "closed"))
    band(h, F, -hw + 1.1, hw - 1.1, zs[3] - 0.3, ht=0.6, out=0.45)
    holes.append((-hw, hw, zs[3] - 0.4, zs[3] + 0.4))
    ashlar(h, F, -hw + 1.1, hw - 1.1, zs[1] + 0.4, zs[4], holes, seed=78)
    # The coped front gable with its rose window, crockets and pinnacles.
    rise = 13.0
    roof(h, 0, 0, d, w, gprof(w, zs[4], rise, oh=-0.2, lift=0.3), axis="y", verge=(0.8, 0.0),
         parapet=(False, True), gable_key="stone", barge="trim", style="slate", seed=79)
    apex = zs[4] + 0.3 + rise
    oculus(h, F, 0.0, zs[4] + 6.4, 2.0, frame="trim", cross="gold", keys=0)
    Gd = h("gold")
    for a in (math.pi / 4, 3 * math.pi / 4):
        F.stroke(Gd, (math.cos(a) * 1.95, zs[4] + 6.4 + math.sin(a) * 1.95),
                 (-math.cos(a) * 1.95, zs[4] + 6.4 - math.sin(a) * 1.95), 0.13, 0.0, 0.22)
    Gd.torus(0.75, 0.09, F.pt(0, zs[4] + 6.4, 0.18), r=F.R @ G.rot(90, 0, 0), segments=14, sides=4)
    for x in (-2.6, 2.6):
        window(h, F, x, zs[4] + 0.8, 1.4, 3.4, top="point", panes=(1, 2), frame="trim", fw=0.28, gold="gold",
               drape="closed")
    T = h("trim")
    k = rise / hw
    for sgn in (-1, 1):
        for i in range(1, 6):
            x = sgn * (hw - 0.4 - i * 1.4)
            T.ball((0.28, 0.4, 0.28), F.pt(x, zs[4] + 0.3 + 0.6 + (hw - abs(x)) * k + 0.45, -0.6), segments=6, rings=4)
        pinnacle(h, F.pt(sgn * (hw - 0.55), zs[4] + 0.6, -0.55), w=1.0, ht=4.2)
    pinnacle(h, F.pt(0, apex + 1.1, -0.6), w=1.1, ht=4.0)
    # Back.
    holes = [door(h, B, 3.6, zs[0], 3.2, 7.8, top="point", panels=True, frame="trim", steps=4, step_depth=0.8,
                  knob="gold")]
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=80)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0, zs[3] + 2.0):
        for x in (-3.6, 3.6):
            window(h, B, x, z0, 2.2, 5.6, top="point", panes=(2, 3), frame="trim", drape=None)
    window(h, B, 0, zs[4] + 1.2, 2.0, 4.0, top="point", panes=(1, 2), frame="trim", drape=None)
    chimney(h, hw - 1.3, -5.0, zs[4], apex - 1.5, cw=2.0, cd=2.6, pots=2, cap="trim", pot_key="ridge")
    h.solid(-hw, hw, -hd, hd, -2, zs[4])
    return h.m


def inner_j():
    """Guild house with a clock: a projecting centre bay with giant pilasters, a columned door, a balcony and a
    curved gable carrying a gold clock; flanks with blue awnings, deep blue banners and pedimented windows; a slate
    roof with arched dormers."""
    w, d = 26.0, 22.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseJ", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", (34, 52, 112))
    zs = [1.8, 12.8, 23.6, 33.8, 43.4]
    rx = 5.0
    ym = hd - 1.2
    h.plinth(zs[0], front=0.4)
    h.box("wall", -hw, hw, -hd, ym, zs[0] - 0.1, zs[4])
    h.box("wall", -rx, rx, ym - 1.0, hd, zs[0] - 0.1, zs[4])
    Fr, Fm, B = h.front, face_y(ym), h.back
    # Centre bay.
    holes = [grand_door(h, Fr, 0.0, zs[0], 3.8, 8.6, steps=4, surround="column", lamps=None, step_depth=0.75)]
    rusticate(h, Fr, -rx, rx, zs[0], zs[1], holes, seed=81)
    band(h, Fr, -rx, rx, zs[1] - 0.3, ht=0.7, out=0.5)
    holes = [(-rx, rx, zs[1] - 0.4, zs[1] + 0.4)]
    for x in (-4.3, 4.3):
        pilaster(h, Fr, x, zs[1] + 0.4, zs[3] - 0.2, w=1.2, out=0.4, cap="gold")
        holes.append((x - 0.9, x + 0.9, zs[1], zs[3]))
    balcony(h, Fr, -3.4, 3.4, zs[1] + 0.5, depth=1.5, consoles=3)
    holes.append(window(h, Fr, 0.0, zs[1] + 0.6, 3.0, 7.4, panes=(2, 5), frame="trim", gold="gold", ped="trim",
                        sill=None, drape="open"))
    holes.append(window(h, Fr, 0.0, zs[2] + 1.6, 3.0, 6.2, top="arch", panes=(2, 4), frame="trim", gold="gold",
                        keystone="trim", drape="open"))
    for x in (-1.8, 1.8):
        holes.append(window(h, Fr, x, zs[3] + 1.8, 1.8, 5.0, panes=(1, 3), frame="trim", fw=0.3, gold="gold",
                            drape="closed"))
    Fr.box(h("trim"), -rx, rx, zs[3] - 0.3, zs[3] + 0.5, -0.12, 0.6, bevel=0.07)
    holes.append((-rx, rx, zs[3] - 0.4, zs[3] + 0.6))
    ashlar(h, Fr, -rx, rx, zs[1] + 0.4, zs[4] - 1.2, holes, seed=82)
    cornice(h, Fr, -rx, rx, zs[4] - 1.2, depth=1.1, ht=1.2, steps=3)
    z_sh = zs[4] + 0.6
    neck = 4.4
    z_neck = z_sh + (rx - neck / 2) + 1.4
    bell_gable(h, Fr, 2 * rx, zs[4] - 1.0, z_sh, neck, z_neck, z_neck + 2.6)
    clock(h, Fr, 0.0, zs[4] + 2.7, 1.55)
    roof(h, 0.0, hd / 2, hd, 2 * rx, gprof(2 * rx, zs[4], 4.8, oh=-0.2, lift=0.2), axis="y", verge=(0.0, 0.0),
         gables=(False, False), style="slate", collide=False, seed=83)
    # Flanks.
    for sx in (-1, 1):
        x = sx * 9.0
        a, b = (rx, hw) if sx > 0 else (-hw, -rx)
        holes = [window(h, Fm, x, zs[0] + 2.0, 3.0, 6.6, top="arch", panes=(2, 4), frame="trim", gold="gold",
                        keystone="trim", drape="half")]
        awning(h, Fm, x - 2.0, x + 2.0, zs[0] + 9.6, depth=2.2, drop=1.4, keys=("blue", "curtain"), stripe=0.9,
               rods="gold")
        rusticate(h, Fm, a, b, zs[0], zs[1], holes, seed=84 + sx)
        band(h, Fm, a, b, zs[1] - 0.3, ht=0.7, out=0.5)
        holes = [(a, b, zs[1] - 0.4, zs[1] + 0.4),
                 window(h, Fm, x, zs[1] + 1.8, 2.8, 6.4, panes=(2, 4), frame="trim", gold="gold", ped="trim",
                        drape="open"),
                 window(h, Fm, x, zs[2] + 1.8, 2.8, 5.6, panes=(2, 3), frame="trim", gold="gold", hood="trim",
                        drape="open"),
                 window(h, Fm, x, zs[3] + 1.8, 2.6, 5.0, panes=(2, 3), frame="trim", lintel="trim", drape="open")]
        ashlar(h, Fm, a, b, zs[1] + 0.4, zs[4] - 1.4, holes, seed=86 + sx)
        quoins(h, Fm, [sx * hw], zs[1] + 0.4, zs[4] - 1.4, key="stone", long=1.5, short=0.9, out=0.25)
        cornice(h, Fm, a, b, zs[4] - 1.4, depth=1.4, ht=1.6, steps=3, dentils="trim", dent=0.5)
        banner(h, Fm, sx * 6.3, zs[3] - 0.8, length=5.4, width=1.3)
    S = ym + hd
    ri = roof(h, 0, (ym - hd) / 2, w, S, gprof(S, zs[4], 8.6, oh=1.0, lift=0.3), axis="x", parapet=(True, True),
              style="slate", gable_key="wall", seed=88)
    for x in (-9.0, 9.0):
        dormer(h, ri, x, 2.2, 3.6, 5.2, wall="stone", key="roof", style="slate", barge="trim",
               win={"top": "arch", "panes": (2, 3), "frame": "trim", "drape": "open", "w": 2.2, "h": 3.4})
    holes = [door(h, B, 0.0, zs[0], 3.6, 7.8, panels=True, frame="trim", steps=4, step_depth=0.8, knob="gold")]
    holes += [window(h, B, x, zs[0] + 2.2, 2.6, 5.8, panes=(2, 3), frame="trim", drape=None) for x in (-8.0,)]
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=89)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0, zs[3] + 2.0):
        for x in (-7.0, 7.0):
            window(h, B, x, z0, 2.4, 5.2, panes=(2, 3), frame="trim", lintel="trim", drape=None)
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), -4.0, zs[4], ri.z_top + 2.0, cw=2.0, cd=2.8, pots=2, cap="trim", pot_key="ridge")
    h.solid(-hw, hw, -hd, ym, -2, zs[4])
    h.solid(-rx, rx, ym, hd, -2, zs[4])
    return h.m


def inner_k():
    """Balcony townhouse: on each of its three upper floors a full-width iron balcony on stone consoles with tall
    French windows under little deep blue awnings; a rusticated ground floor with a shop window, a wall dormer
    gable with an arched window, coped party gables and tall chimneys."""
    w, d = 18.0, 20.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseK", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", (92, 40, 46))
    zs = [1.8, 12.4, 22.8, 33.0, 43.0]
    h.plinth(zs[0], front=0.4)
    h.box("wall", -hw, hw, -hd, hd, zs[0] - 0.1, zs[4])
    F, B = h.front, h.back
    holes = [grand_door(h, F, -4.6, zs[0], 3.4, 8.4, steps=4, surround=None, lamps=None, step_depth=0.8),
             shop_window(h, F, 3.8, zs[0] + 2.6, 6.0, 5.2, frame="trim", stall="door")]
    wall_lamp(h, F, -1.4, zs[0] + 6.4)
    awning(h, F, 0.4, 7.2, zs[0] + 9.8, depth=2.6, drop=1.4, keys=("blue", "curtain"), stripe=0.95, rods="gold")
    rusticate(h, F, -hw, hw, zs[0], zs[1], holes, seed=90)
    holes = []
    for i, (z, dep, ht_) in enumerate(((zs[1], 1.9, 7.2), (zs[2], 1.6, 6.8), (zs[3], 1.3, 6.2))):
        band(h, F, -hw, hw, z - 0.3, ht=0.6, out=0.45)
        balcony(h, F, -hw + 0.3, hw - 0.3, z + 0.5, depth=dep, consoles=4, rings=(i == 0))
        holes.append((-hw, hw, z - 0.4, z + 0.6))
        for x in (-5.6, 0.0, 5.6):
            holes.append(window(h, F, x, z + 0.6, 2.6, ht_, panes=(2, 5), frame="trim", gold="gold", sill=None,
                                drape="open"))
            awning(h, F, x - 1.9, x + 1.9, z + 0.6 + ht_ + 1.3, depth=1.3, drop=0.9, keys=("blue", "curtain"),
                   stripe=0.95, rods="gold")
    ashlar(h, F, -hw, hw, zs[1] + 0.4, zs[4] - 1.4, holes, seed=91)
    cornice(h, F, -hw, hw, zs[4] - 1.4, depth=1.4, ht=1.6, steps=3, dentils="trim", dent=0.5)
    # Wall dormer: the facade rises in a small gable in the middle.
    roof(h, 0.0, hd - 3.0, 6.0, 9.0, gprof(9.0, zs[4], 4.4, oh=0.4, lift=0.2), axis="y", verge=(0.0, 0.5),
         gables=(False, True), gable_key="stone", barge="trim", style="slate", collide=False, seed=92)
    window(h, F, 0.0, zs[4] + 0.3, 2.6, 3.8, top="arch", panes=(2, 3), frame="trim", gold="gold", drape="open")
    h("gold").ball(0.3, F.pt(0, zs[4] + 5.0, 0.2), segments=8, rings=6)
    ri = roof(h, 0, 0, w, d, gprof(d, zs[4], 9.0, oh=0.9, lift=0.3), axis="x", parapet=(True, True), style="slate",
              gable_key="wall", seed=93)
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), -1.5, zs[4], ri.z_top + 3.5, cw=2.0, cd=3.6, pots=3, cap="trim", pot_key="ridge")
    holes = [door(h, B, 3.6, zs[0], 3.4, 7.8, panels=True, frame="trim", steps=4, step_depth=0.8, knob="gold")]
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=94)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0, zs[3] + 2.0):
        for x in (-3.6, 3.6):
            window(h, B, x, z0, 2.4, 5.4, panes=(2, 3), frame="trim", lintel="trim", drape=None)
    h.solid(-hw, hw, -hd, hd, -2, zs[4])
    h.solid(-hw, hw, hd, hd + 1.9, zs[1], zs[1] + 0.5)
    return h.m


def inner_l():
    """Belvedere townhouse behind a front garden: a low wall with iron railings and a gate between urn-topped piers,
    clipped bushes, a two-column porch carrying a balustraded balcony, gold-trimmed windows, quoins, and a glazed
    belvedere with a gold finial on the ridge of the slate roof."""
    w, d = 20.0, 22.0
    hw, hd = w / 2, d / 2
    h = House("CityInnerHouseL", "CityInner", w, d)
    h.alias("chimney", "stone")
    h.set("door", (34, 52, 112))
    zs = [2.0, 13.2, 24.2, 34.4]
    yb = 7.0
    h.box("found", -hw, hw, -hd - 0.3, yb + 0.4, -2.0, zs[0], bevel=0.12)
    h.box("wall", -hw, hw, -hd, yb, zs[0] - 0.1, zs[3])
    # Front garden.
    h.box("leaves", -hw, hw, yb, hd, -1.0, 0.25)
    h.box("found", -1.7, 1.7, yb, hd, -1.0, 0.35)
    T = h("trim")
    for a, b in ((-hw, -2.8), (2.8, hw)):
        h.box("trim", a, b, hd - 0.7, hd, -1.0, 1.3, bevel=0.08)
        railing(h, face_y(hd - 0.35), a + 0.1, b - 0.1, 1.3, 2.0, 0.0, key="iron", spacing=0.42, bar=0.1, top=0.16)
    for sx in (-1, 1):
        h.box("trim", sx * 1.8, sx * 2.9, hd - 0.85, hd + 0.15, -1.0, 3.0, bevel=0.1)
        urn(h, (sx * 2.35, hd - 0.35, 3.0), k=0.9)
        h.box("trim", sx * hw, sx * (hw - 0.6), yb, hd - 0.7, -1.0, 1.1, bevel=0.06)
    railing(h, face_y(hd - 0.35), -1.75, 1.75, 0.3, 2.5, 0.0, key="iron", spacing=0.35, bar=0.1, top=0.18, rings=True)
    for x in (-6.0, 6.0):
        h("timber").cylinder(0.12, 0.12, (x, 9.0, 0.2), (x, 9.0, 1.6), segments=6)
        bush(h, (x, 9.0, 2.3), 1.0, seed=int(x + 40))
    for x in (-3.6, 3.6, -8.4, 8.4):
        h("leaves").lathe([(0.0, 0.0), (0.75, 0.0), (0.0, 1.0)], (x, 8.0, 0.2), (x, 8.0, 2.6), segments=8)
    for i in range(10):
        x = -9.0 + 2.0 * i
        if abs(x) > 2.0:
            h("flowers").ico(0.24, (x, yb + 0.5, 0.45), subdivisions=0)
    # Facade.
    F, B = face_y(yb), h.back
    holes = [door(h, F, 0.0, zs[0], 4.0, 8.4, top="arch", double=True, panels=True, transom="gold", frame="trim",
                  fw=0.6, gold="gold", keystone="trim", steps=4, step_depth=0.65, step_key="found", knob="gold")]
    for x in (-7.2, 7.2):
        holes.append(window(h, F, x, zs[0] + 2.0, 2.8, 6.4, top="arch", panes=(2, 4), frame="trim", gold="gold",
                            keystone="trim", drape="open"))
    rusticate(h, F, -hw, hw, zs[0], zs[1], holes + [(-5.2, 5.2, -5, zs[1])], seed=95)
    # Porch: two columns carrying a balustraded balcony.
    yp = yb + 3.0
    for x in (-4.2, 4.2):
        column(h, (x, yp, 0.2), zs[1] - 0.9, 0.5)
        h.solid(x - 0.5, x + 0.5, yp - 0.5, yp + 0.5, 0, zs[1] - 0.9)
    h.box("trim", -5.0, 5.0, yb - 0.2, yp + 0.8, zs[1] - 0.95, zs[1] + 0.05, bevel=0.08)
    h.box("gold", -4.9, 4.9, yp + 0.75, yp + 0.85, zs[1] - 0.7, zs[1] - 0.45)
    balustrade(h, face_y(yp + 0.35), -4.9, 4.9, zs[1], ht=2.4, depth=0.8)
    for sx in (-1, 1):
        balustrade(h, Face((sx * 4.55, (yb + yp + 0.35) / 2, 0), (sx, 0, 0)), -1.65, 1.65, zs[1], ht=2.4, depth=0.7,
                   ends=False)
    h.solid(-5.0, 5.0, yb, yp + 0.8, zs[1] - 0.95, zs[1] + 0.05)
    holes = [(-hw, hw, zs[1] - 0.6, zs[1] + 0.5)]
    holes.append(window(h, F, 0.0, zs[1] + 0.6, 3.0, 7.6, panes=(2, 5), frame="trim", gold="gold", sill=None,
                        ped="trim", drape="open"))
    for x in (-6.8, 6.8):
        holes.append(window(h, F, x, zs[1] + 1.8, 2.6, 6.2, panes=(2, 4), frame="trim", gold="gold", ped="trim",
                            drape="open"))
    for x in (-6.8, 0.0, 6.8):
        holes.append(window(h, F, x, zs[2] + 1.8, 2.6, 5.6, panes=(2, 3), frame="trim", gold="gold", hood="trim",
                            drape="open"))
    band(h, F, -hw, hw, zs[1] - 0.3, ht=0.7, out=0.5)
    ashlar(h, F, -hw + 1.6, hw - 1.6, zs[1] + 0.5, zs[3] - 1.4, holes, seed=96)
    quoins(h, F, [-hw, hw], zs[1] + 0.5, zs[3] - 1.4, key="stone", long=1.6, short=1.0, out=0.24)
    cornice(h, F, -hw, hw, zs[3] - 1.4, depth=1.3, ht=1.5, steps=3, dentils="trim", dent=0.5)
    # Roof and belvedere.
    S = yb + hd
    cy = (yb - hd) / 2
    ri = roof(h, 0, cy, w, S, gprof(S, zs[3], 8.0, oh=0.9, lift=0.3), axis="x", parapet=(True, True), style="slate",
              gable_key="wall", seed=97)
    zr = ri.z_top
    h.box("stone", -2.8, 2.8, cy - 2.8, cy + 2.8, zr - 3.0, zr + 4.6, bevel=0.1)
    for n_ in ((0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0)):
        fb = Face((n_[0] * 2.8, cy + n_[1] * 2.8, 0), n_)
        window(h, fb, 0.0, zr - 0.2, 2.2, 3.8, top="arch", panes=(2, 3), frame="trim", fw=0.3, gold="gold",
               sill="trim", drape="open")
        cornice(h, fb, -2.8, 2.8, zr + 3.7, depth=0.6, ht=0.9, steps=2)
    roof(h, 0, cy, 5.6, 5.6, gprof(5.6, zr + 4.6, 3.6, oh=0.6, lift=0.0), axis="x", ends=("hip", "hip"),
         style="slate", collide=False, seed=98)
    h("gold").lathe([(0.0, 0.0), (0.3, 0.0), (0.16, 0.5), (0.3, 0.85), (0.08, 1.3), (0.05, 2.2), (0.0, 2.4)],
                    (0, cy, zr + 8.0), segments=8)
    h("gold").ball(0.28, (0, cy, zr + 9.2), segments=8, rings=6)
    for sx in (-1, 1):
        chimney(h, sx * (hw - 1.3), -6.0, zs[3], zr + 2.4, cw=2.0, cd=2.6, pots=2, cap="trim", pot_key="ridge")
    holes = [door(h, B, -4.0, zs[0], 3.4, 7.8, panels=True, frame="trim", steps=4, step_depth=0.8, knob="gold")]
    holes.append(window(h, B, 4.0, zs[0] + 2.2, 2.6, 5.8, panes=(2, 3), frame="trim", drape=None))
    rusticate(h, B, -hw, hw, zs[0], zs[1], holes, seed=99)
    for z0 in (zs[1] + 2.0, zs[2] + 2.0):
        for x in (-5.0, 0.0, 5.0):
            window(h, B, x, z0, 2.4, 5.4, panes=(2, 3), frame="trim", lintel="trim", drape=None)
    h.solid(-hw, hw, -hd, yb, -2, zs[3])
    h.solid(-hw, hw, hd - 0.7, hd, -1, 1.3)
    return h.m


# --------------------------------------------------------------------------------------------------------------------

MODELS = [
    ("CityOuterHouseA", outer_a),
    ("CityOuterHouseB", outer_b),
    ("CityOuterHouseC", outer_c),
    ("CityOuterHouseD", outer_d),
    ("CityOuterHouseE", outer_e),
    ("CityOuterHouseF", outer_f),
    ("CityOuterHouseG", outer_g),
    ("CityOuterHouseH", outer_h),
    ("CityOuterHouseI", outer_i),
    ("CityOuterHouseJ", outer_j),
    ("CityOuterHouseK", outer_k),
    ("CityOuterHouseL", outer_l),
    ("CityInnerHouseA", inner_a),
    ("CityInnerHouseB", inner_b),
    ("CityInnerHouseC", inner_c),
    ("CityInnerHouseD", inner_d),
    ("CityInnerHouseE", inner_e),
    ("CityInnerHouseF", inner_f),
    ("CityInnerHouseG", inner_g),
    ("CityInnerHouseH", inner_h),
    ("CityInnerHouseI", inner_i),
    ("CityInnerHouseJ", inner_j),
    ("CityInnerHouseK", inner_k),
    ("CityInnerHouseL", inner_l),
]

models = [fn() for name, fn in MODELS if G.wanted(name)]
G.save_batch("BuildingsCityHouses", models, "Buildings")

if "--stats" in G.args:
    for mdl in models:
        for p in mdl.parts:
            print(f"[stats] {mdl.name}.{p.name}: {sum(len(f.vertices) - 2 for f in p.object.data.polygons)}")
