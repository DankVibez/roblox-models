"""The royal capital's shops (Floor 1, inner city): eight buildings players walk into (AGENTS.md > Models).

  blender --background --factory-startup --python tools/blender/build_buildings_city_shops.py -- [--preview <dir>] [--only A,B]

Writes art/Buildings/BuildingsCityShops.blend/.fbx and src/server/Modules/AssetManifests/BuildingsCityShops.luau.

Every building: origin = centre of the footprint at ground level, main entrance facing +Y, floor top at z = FLOOR,
foundation down to z = -2.2. Meshes never collide: each building lists collider boxes for its floor (always the first
collider), walls (doorways left open), counters, furniture and roof. Spots: "Counter" (centre of the counter top),
the keeper's spot behind the counter at floor level facing the door (facing 0), plus a building's own extras.
"""

import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G
from glazelib import V
G.reset()

import random  # noqa: E402

import bmesh  # noqa: E402
from mathutils import Matrix  # noqa: E402
from mathutils.geometry import tessellate_polygon  # noqa: E402

TAU = 2 * math.pi
FLOOR = 1.5  # top of the ground floor; 0.5 steps lead up to it

# --------------------------------------------------------------------------------------------------------------------
# Palette (the capital's): limestone and timber, blue slate or red tile, gold, royal blue, crimson, iron.

LIME = (226, 220, 206)
TIMBER = (80, 52, 34)
PLANKS = (150, 108, 70)
SLATE = (64, 86, 128)
GOLD = (236, 182, 58)
ROYAL = (40, 64, 140)
CRIMSON = (150, 30, 40)
IRON = (60, 62, 70)
TILE = (166, 72, 50)
PLASTER = (238, 228, 206)
WARM = (255, 196, 112)  # candle and lantern light


def S(color, material, **kw):
    kw.setdefault("sharp", 40)
    return (G.rgb(color), material, kw)


# Part looks shared by every building. A Kit makes each Part the first time it's used, so a building only gets the
# meshes it needs, and everything of one look is merged into one mesh.
SPEC = {
    "Stone": S(LIME, "Limestone"),
    "Trim": S(G.shade(LIME, 0.86), "Limestone"),
    "Base": S((150, 146, 140), "Slate"),
    "Paving": S((176, 170, 158), "Slate"),
    "Timber": S(TIMBER, "Wood"),
    "DarkWood": S((54, 36, 26), "Wood"),
    "LightWood": S((178, 134, 88), "Wood"),
    "Floor": S(PLANKS, "WoodPlanks"),
    "Plaster": S(PLASTER, "Plaster"),
    "Roof": S(SLATE, "Slate"),
    "RoofTrim": S(G.shade(SLATE, 0.7), "Slate"),
    "RoofTile": S(TILE, "ClayRoofTiles"),
    "RoofTileTrim": S(G.shade(TILE, 0.72), "ClayRoofTiles"),
    "Gold": S(GOLD, "Metal"),
    "Iron": S(IRON, "Metal"),
    "Steel": S((184, 192, 206), "Metal"),
    "Copper": S((196, 116, 70), "Metal"),
    "Glass": S((176, 206, 228), "Glass", transparency=0.55),
    "Royal": S(ROYAL, "Fabric"),
    "Crimson": S(CRIMSON, "Fabric"),
    "Canvas": S((240, 230, 206), "Fabric"),
    "Burlap": S((182, 150, 106), "Fabric"),
    "Rope": S((196, 166, 112), "Fabric"),
    "Wax": S((246, 236, 212), "SmoothPlastic"),
    "Paper": S((240, 230, 202), "SmoothPlastic"),
    "BookA": S((130, 36, 42), "Leather"),
    "BookB": S((42, 72, 126), "Leather"),
    "BookC": S((58, 98, 58), "Leather"),
    "BookD": S((118, 80, 42), "Leather"),
    "Leaves": S((84, 140, 66), "SmoothPlastic"),
    "Lights": S(WARM, "Neon", glow={"range": 34, "brightness": 1.1}),
    "DoorLamps": S(WARM, "Neon", glow={"range": 20, "brightness": 1.2}),
}


class Kit:
    """kit(key) -> the Part for that look (made on first use). A Part that grows past LIMIT faces rolls over into
    a second Part with the same look, so no mesh goes over 10k triangles."""

    LIMIT = 3900

    def __init__(self, model, **extra):
        self.m = model
        self.spec = dict(SPEC)
        self.spec.update(extra)
        self.parts = {}
        self.count = {}

    def __call__(self, key):
        p = self.parts.get(key)
        if p is None or len(p.bm.faces) > self.LIMIT:
            n = self.count.get(key, 0) + 1
            self.count[key] = n
            color, material, kw = self.spec[key]
            kw = dict(kw)
            if "glow" in kw:
                kw["glow"] = dict(kw["glow"])
            p = self.m.part(key if n == 1 else f"{key}{n}", color, material, **kw)
            self.parts[key] = p
        return p


# --------------------------------------------------------------------------------------------------------------------
# Frames: shapes and colliders placed in a local frame (an origin and a turn about Z). Local +Y is "forward": out of
# a wall's outer face, or the way a piece of furniture faces.


class Fr:
    def __init__(self, at=(0, 0, 0), rz=0.0):
        self.o = V(at)
        self.rz = rz
        self.R = Matrix.Rotation(math.radians(rz), 4, "Z")

    @property
    def mat(self):
        return Matrix.Translation(self.o) @ self.R

    def p(self, x, y=0.0, z=0.0):
        if not isinstance(x, (int, float)):
            x, y, z = x
        return self.o + (self.R @ V(x, y, z))

    def d(self, x, y=0.0, z=0.0):
        if not isinstance(x, (int, float)):
            x, y, z = x
        return self.R.to_3x3() @ V(x, y, z)

    def sub(self, at, rz=0.0):
        return Fr(self.p(at), self.rz + rz)

    def rm(self, r=None):
        if r is None:
            return self.R
        return self.R @ (r if isinstance(r, Matrix) else G.rot(*r))

    def box(self, part, size, at, r=None, bevel=0.0, seg=1):
        return part.box(size, self.p(at), r=self.rm(r), bevel=bevel, segments=seg)

    def bx(self, part, x0, x1, y0, y1, z0, z1, bevel=0.0, seg=1):
        return self.box(part, (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)),
                        ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), bevel=bevel, seg=seg)

    def cyl(self, part, r1, r2, a, b, seg=12, caps=True):
        return part.cylinder(r1, r2, self.p(a), self.p(b), segments=seg, caps=caps, roll=self.rz)

    def lathe(self, part, prof, a, b=None, seg=16, roll=0.0):
        a = V(a)
        if b is None:
            top = max(t for _, t in prof)
            b = a + V(0, 0, top)
            prof = [(r, t / top) for r, t in prof]
        return part.lathe(prof, self.p(a), self.p(b), segments=seg, roll=self.rz + roll)

    def ball(self, part, radius, at, seg=12, rings=8):
        return part.ball(radius, self.p(at), r=self.R, segments=seg, rings=rings)

    def ico(self, part, radius, at, sub=1):
        return part.ico(radius, self.p(at), r=self.R, subdivisions=sub)

    def torus(self, part, major, minor, at, r=None, seg=20, sides=8):
        return part.torus(major, minor, self.p(at), r=self.rm(r), segments=seg, sides=sides)

    def plate(self, part, outline, th, at=(0, 0, 0), r=None):
        return solid_plate(part, outline, th, Matrix.Translation(self.p(at)) @ self.rm(r))

    def tube(self, part, pts, radii, seg=8, up=(0, 0, 1), profile=None):
        return part.tube([self.p(q) for q in pts], radii, segments=seg, up=self.d(up), profile=profile)

    def gem(self, part, radius, at, r=None, facets=8, height=1.3):
        return part.gem(radius, self.p(at), r=self.rm(r), facets=facets, height=height)

    def horn(self, part, base, direction, length, radius, curve=(0, 0, 0), seg=8, steps=6):
        return part.horn(self.p(base), self.d(direction), length, radius, curve=self.d(curve), segments=seg,
                         steps=steps)

    def col(self, m, size, at, r=None, shape="Box"):
        m.collider(size, self.p(at), r=self.rm(r), shape=shape)

    def cbx(self, m, x0, x1, y0, y1, z0, z1):
        self.col(m, (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


W0 = Fr()  # the world frame


def solid_plate(part, outline, th, M):
    """Like Part.plate (an outline in the XZ plane extruded th along Y, then moved by M), but its caps are
    triangulated with tessellate_polygon, so concave outlines (roof sections, stars, crescents, arch corners) stay
    correct."""

    def make():
        bm = part.bm
        front = [bm.verts.new(M @ V(x, -th / 2, z)) for x, z in outline]
        back = [bm.verts.new(M @ V(x, th / 2, z)) for x, z in outline]
        for a, b, c in tessellate_polygon([[V(x, z, 0) for x, z in outline]]):
            for vs in ((front[a], front[b], front[c]), (back[c], back[b], back[a])):
                try:
                    bm.faces.new(vs)
                except ValueError:
                    pass
        n = len(outline)
        for i in range(n):
            j = (i + 1) % n
            try:
                bm.faces.new([front[j], front[i], back[i], back[j]])
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    return part._track(make)


def wall_frames(hw, hd, t):
    """Frames on the centre lines of a rectangle's four walls (outer half sizes hw, hd, thickness t): local X runs
    along the wall, +Y points outside. Keys: front (+Y), back, left (-X), right (+X)."""
    return {
        "front": Fr((0, hd - t / 2, 0), 0),
        "back": Fr((0, -hd + t / 2, 0), 180),
        "left": Fr((-hw + t / 2, 0, 0), 90),
        "right": Fr((hw - t / 2, 0, 0), -90),
    }


# --------------------------------------------------------------------------------------------------------------------
# Small shape helpers


def frame_to(z_axis, y_hint):
    """Rotation (4x4) whose local Z runs along z_axis and local Y points as close to y_hint as it can."""
    z = V(z_axis).normalized()
    x = V(y_hint).cross(z)
    if x.length < 1e-6:
        x = V(1, 0, 0).cross(z) if abs(z.x) < 0.9 else V(0, 1, 0).cross(z)
    x.normalize()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed().to_4x4()


def stroke(part, p0, p1, normal, width, depth, bevel=0.0):
    """A straight bar from p0 to p1 whose thickness (depth) runs along `normal` (rune lines, straps, trims)."""
    p0, p1 = V(p0), V(p1)
    return part.box((width, depth, (p1 - p0).length), (p0 + p1) / 2, r=frame_to(p1 - p0, normal), bevel=bevel,
                    segments=1)


def rod(part, a, b, r, seg=6):
    return part.cylinder(r, r, a, b, segments=seg)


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


def warp_box(part, size, fn, bevel=0.05, cuts=0, M=None):
    """A bevelled box whose points are bent by fn(u, v, w) -> point (u, v, w in 0..1 across x, y, z), then moved by
    the matrix M. cuts adds loops along x so it can curve."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if cuts:
        edges = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > 1e-6]
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=cuts, use_grid_fill=True)
    if bevel > 0:
        edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > 0.5]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
    for v in bm.verts:
        p = V(fn(v.co.x / sx + 0.5, v.co.y / sy + 0.5, v.co.z / sz + 0.5))
        v.co = M @ p if M is not None else p
    return merge(part, bm)


def arc_block(part, fr, cu, cz, a0, a1, r0, r1, y0, y1, bevel=0.06, cuts=1):
    """A wedge stone of an arch in a wall frame's XZ plane around (cu, cz); angles in radians (0 = +X, pi/2 = up);
    y0..y1 is its depth across the wall."""
    eps = 0.012 / r1
    a0, a1 = a0 + eps, a1 - eps

    def fn(u, v, w):
        a = G.lerp(a0, a1, u)
        r = G.lerp(r0, r1, w)
        return V(cu + math.cos(a) * r, G.lerp(y0, y1, v), cz + math.sin(a) * r)

    return warp_box(part, ((r0 + r1) / 2 * abs(a1 - a0), abs(y1 - y0), r1 - r0), fn, bevel=bevel, cuts=cuts,
                    M=fr.mat)


def star_outline(r_out, r_in, n=5, rot=90.0):
    pts = []
    for k in range(2 * n):
        a = math.radians(rot + 180.0 * k / n)
        rr = r_out if k % 2 == 0 else r_in
        pts.append((math.cos(a) * rr, math.sin(a) * rr))
    return pts


def circle_outline(r, n=16, cx=0.0, cz=0.0, a0=0.0, a1=360.0, closed=True):
    count = n if closed else n + 1
    return [(cx + math.cos(math.radians(G.lerp(a0, a1, i / n))) * r,
             cz + math.sin(math.radians(G.lerp(a0, a1, i / n))) * r) for i in range(count)]


def crescent_outline(r, n=14):
    """A crescent moon opening to +x (outer circle minus a circle shifted right)."""
    oc, ic, ir = 0.0, 0.42 * r, 0.85 * r
    # The circles cross at x = (r^2 - ir^2 + ic^2) / (2 ic).
    xi = (r * r - ir * ir + ic * ic) / (2 * ic)
    yi = math.sqrt(max(r * r - xi * xi, 0.0))
    ao = math.degrees(math.atan2(yi, xi - oc))
    ai = math.degrees(math.atan2(yi, xi - ic))
    outer = [(math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r)
             for a in [G.lerp(ao, 360 - ao, i / n) for i in range(n + 1)]]
    inner = [(ic + math.cos(math.radians(a)) * ir, math.sin(math.radians(a)) * ir)
             for a in [G.lerp(360 - ai, ai, i / n) for i in range(1, n)]]
    return outer + inner


# Rune glyphs: strokes in a unit cell (u across, v up, both -0.5..0.5).
GLYPHS = [
    [((0, -0.5), (0, 0.5)), ((-0.35, 0.15), (0, 0.5)), ((0.35, 0.15), (0, 0.5))],
    [((0, 0.5), (0.35, 0)), ((0.35, 0), (0, -0.5)), ((0, -0.5), (-0.35, 0)), ((-0.35, 0), (0, 0.5))],
    [((-0.3, 0.5), (-0.3, -0.5)), ((-0.3, 0.1), (0.3, 0.45)), ((-0.3, -0.1), (0.3, -0.45))],
    [((0, -0.5), (0, 0.5)), ((-0.35, -0.1), (0.35, -0.1)), ((-0.25, 0.3), (0.25, 0.3))],
    [((-0.35, -0.5), (0, 0.5)), ((0, 0.5), (0.35, -0.5)), ((-0.2, -0.1), (0.2, -0.1))],
    [((0.3, 0.5), (-0.3, 0.0)), ((-0.3, 0.0), (0.3, -0.5)), ((0, -0.5), (0, 0.5))],
]


def glyph(part, idx, to_world, normal, size, width=0.07, depth=0.05):
    for (u0, v0), (u1, v1) in GLYPHS[idx % len(GLYPHS)]:
        stroke(part, to_world(u0 * size, v0 * size), to_world(u1 * size, v1 * size), normal, width, depth)


# --------------------------------------------------------------------------------------------------------------------
# Architecture


def wall(part, fr, u0, u1, z0, z1, t, holes=(), bevel=0.08, gap=0.012):
    """A straight wall along the frame's X from u0 to u1, centred on its Y = 0, t thick, with rectangular holes
    [(u_centre, width, z_bottom, z_top)]. Returns the solid pieces as (u0, u1, z0, z1)."""
    pieces = []
    u = u0
    for uc, w, zb, zt in sorted(holes):
        a, b = uc - w / 2, uc + w / 2
        if a > u + 1e-3:
            pieces.append((u, a, z0, z1))
        if zb > z0 + 1e-3:
            pieces.append((a, b, z0, zb))
        if zt < z1 - 1e-3:
            pieces.append((a, b, zt, z1))
        u = b
    if u1 > u + 1e-3:
        pieces.append((u, u1, z0, z1))
    if part is not None:
        for a, b, c, d in pieces:
            fr.bx(part, a + gap, b - gap, -t / 2, t / 2, c + gap, d - gap, bevel=bevel)
    return pieces


def wall_cols(m, fr, u0, u1, z0, z1, t, doors=()):
    """Colliders for a wall: solid except the door holes."""
    for a, b, c, d in wall(None, fr, u0, u1, z0, z1, t, doors):
        fr.cbx(m, a, b, -t / 2, t / 2, c, d)


class Opening:
    """A hole in a wall plus what dresses it. kind: 'arch', 'rect', 'round', 'door' (arched) or 'doorrect'."""

    def __init__(self, kind, u, w, zb, zs=None, **kw):
        self.kind, self.u, self.w, self.zb = kind, u, w, zb
        self.zs = zs  # spring line of an arch, or the top of a rectangular opening
        self.kw = kw

    @property
    def hole(self):
        if self.kind in ("arch", "door"):
            return (self.u, self.w, self.zb, self.zs + self.w / 2)
        if self.kind == "round":
            return (self.u, self.w, self.zb, self.zb + self.w)
        return (self.u, self.w, self.zb, self.zs)

    @property
    def is_door(self):
        return self.kind in ("door", "doorrect")


def build_wall(K, m, fr, u0, u1, z0, z1, t, openings=(), key="Stone", cols=True, bevel=0.08):
    """A wall with its openings cut and dressed (windows, doors), plus its colliders (doorways open)."""
    wall(K(key), fr, u0, u1, z0, z1, t, [o.hole for o in openings], bevel=bevel)
    if cols:
        wall_cols(m, fr, u0, u1, z0, z1, t, [o.hole for o in openings if o.is_door])
    for o in openings:
        dress(K, fr, o, t, key)


def spandrels(part, fr, uc, R, zs, t, sides=(-1, 1), n=8):
    """Fills the square corners above an arch's spring line (the hole is cut square)."""
    for s in sides:
        pts = [(uc + s * R, zs), (uc + s * R, zs + R), (uc, zs + R)]
        for i in range(1, n):
            a = math.radians(90 + s * 90 * i / n) if s < 0 else math.radians(90 - 90 * i / n)
            pts.append((uc + math.cos(a) * R, zs + math.sin(a) * R))
        fr.plate(part, pts, t - 0.03)


def round_fill(part, fr, uc, zc, R, t, n=6):
    """Fills the four corners round a circular hole cut square."""
    for sx in (-1, 1):
        for sz in (-1, 1):
            pts = [(uc + sx * R, zc), (uc + sx * R, zc + sz * R), (uc, zc + sz * R)]
            for i in range(1, n):
                a = math.radians(90 * i / n)
                pts.append((uc + sx * math.sin(a) * R, zc + sz * math.cos(a) * R))
            fr.plate(part, pts, t - 0.03)


def glass_bars(K, fr, o, R=None, bars="Iron", y=0.1, step=1.5):
    """Glazing bars across an opening (a vertical mullion and transoms), poking out both faces of the glass."""
    B = K(bars)
    u, w, zb = o.u, o.w, o.zb
    top = o.zs + (R or 0)
    fr.bx(B, u - 0.07, u + 0.07, y - 0.12, y + 0.12, zb, top)
    z = zb + step
    while z < top - 0.4:
        half = w / 2
        if R and z > o.zs:
            half = math.sqrt(max(R * R - (z - o.zs) ** 2, 0.0))
        if half > 0.3:
            fr.bx(B, u - half, u + half, y - 0.12, y + 0.12, z - 0.07, z + 0.07)
        z += step


def dress(K, fr, o, t, wall_key):
    """Frames, glass, sills, shutters and doors for an Opening."""
    kw = o.kw
    trim = kw.get("trim", "Trim")
    glass = kw.get("glass", "Glass")
    out = t / 2
    if o.kind in ("arch", "door"):
        R = o.w / 2
        spandrels(K(wall_key), fr, o.u, R, o.zs, t)
        # Voussoirs round the arch with a bigger keystone, standing proud of the outer face.
        n = kw.get("stones", 7)
        thick = kw.get("ring", 0.75)
        cuts = 1 if o.kind == "door" else 0
        T = K(trim)
        for i in range(n):
            a0 = math.pi * i / n
            a1 = math.pi * (i + 1) / n
            if i == n // 2:
                arc_block(T, fr, o.u, o.zs, a0, a1, R - 0.05, R + thick + 0.35, out - 0.1, out + 0.28, cuts=cuts)
            else:
                arc_block(T, fr, o.u, o.zs, a0, a1, R, R + thick, out - 0.1, out + 0.16, cuts=cuts)
        if kw.get("inner_ring", False):
            for i in range(n):
                arc_block(T, fr, o.u, o.zs, math.pi * i / n, math.pi * (i + 1) / n, R, R + 0.45, -out - 0.1,
                          -out + 0.08, cuts=0)
        # Jamb blocks down the sides.
        k = 0
        z = o.zb
        hstep = kw.get("jamb_step", 1.4 if o.kind == "door" else 1.8)
        if not kw.get("jambs", True):
            z = o.zs
        while z < o.zs - 0.3:
            z1 = min(z + hstep, o.zs)
            wid = 0.75 if k % 2 == 0 else 0.5
            for s in (-1, 1):
                x0 = o.u + s * R
                fr.bx(T, min(x0, x0 + s * wid), max(x0, x0 + s * wid), out - 0.1, out + 0.14, z + 0.02, z1 - 0.02,
                      bevel=0.05)
            z = z1
            k += 1
    if o.kind == "arch":
        R = o.w / 2
        outline = [(o.u - R, o.zb), (o.u + R, o.zb)] + [(o.u + math.cos(a) * R, o.zs + math.sin(a) * R)
                                                         for a in [math.pi * i / 12 for i in range(1, 12)]]
        fr.plate(K(glass), outline, 0.1, at=(0, 0.1, 0))
        glass_bars(K, fr, o, R, bars=kw.get("bars", "Iron"), step=kw.get("bar_step", 1.5))
        sill(K, fr, o, t, trim)
    elif o.kind == "rect":
        T = K(trim)
        u, w, zb, zt = o.u, o.w, o.zb, o.zs
        fr.plate(K(glass), [(u - w / 2, zb), (u + w / 2, zb), (u + w / 2, zt), (u - w / 2, zt)], 0.1, at=(0, 0.1, 0))
        glass_bars(K, fr, o, None, bars=kw.get("bars", "Iron"), step=kw.get("bar_step", 1.4))
        if kw.get("curtain"):
            # Drawn curtains behind the glass (rooms players can't reach).
            for s in (-1, 1):
                fr.bx(K(kw["curtain"]), min(u, u + s * w / 2), max(u, u + s * w / 2), -0.35, -0.2, zb, zt)
        fw = kw.get("frame_w", 0.5)
        for s in (-1, 1):
            fr.bx(T, u + s * w / 2, u + s * (w / 2 + fw), out - 0.1, out + 0.14, zb, zt, bevel=0.05)
        fr.bx(T, u - w / 2 - fw - 0.2, u + w / 2 + fw + 0.2, out - 0.1, out + 0.2, zt, zt + 0.75, bevel=0.07)
        if kw.get("keystone", True):
            fr.bx(T, u - 0.4, u + 0.4, out - 0.1, out + 0.3, zt - 0.15, zt + 0.95, bevel=0.06)
        sill(K, fr, o, t, trim)
    elif o.kind == "round":
        R = o.w / 2
        zc = o.zb + R
        round_fill(K(wall_key), fr, o.u, zc, R, t)
        T = K(trim)
        n = 10
        for i in range(n):
            arc_block(T, fr, o.u, zc, TAU * i / n, TAU * (i + 1) / n, R, R + 0.6, out - 0.1, out + 0.16)
        fr.plate(K(glass), circle_outline(R, 16, o.u, zc), 0.1, at=(0, 0.1, 0))
        B = K(kw.get("bars", "Iron"))
        fr.torus(B, R * 0.5, 0.08, (o.u, 0.1, zc), r=(90, 0, 0), seg=16, sides=4)
        for k in range(4):
            a = math.radians(45 * k)
            p0 = fr.p(o.u + math.cos(a) * R, 0.1, zc + math.sin(a) * R)
            p1 = fr.p(o.u - math.cos(a) * R, 0.1, zc - math.sin(a) * R)
            stroke(B, p0, p1, fr.d(0, 1, 0), 0.12, 0.24)
    if o.is_door and kw.get("leaves", True):
        door_leaves(K, fr, o, t)
    shutters = kw.get("shutters")
    if shutters:
        h = (o.zs if o.kind == "rect" else o.zs + o.w / 2) - o.zb
        sw = o.w / 2 + 0.1
        S_ = K(shutters)
        for s in (-1, 1):
            x0 = o.u + s * (o.w / 2 + 0.55)
            x1 = x0 + s * sw
            fr.bx(S_, min(x0, x1), max(x0, x1), out + 0.02, out + 0.24, o.zb + 0.1, o.zb + h - 0.1, bevel=0.04)
            # Z brace and battens in a darker wood.
            D = K(kw.get("shutter_trim", "Timber"))
            for zz in (o.zb + 0.6, o.zb + h - 0.6):
                fr.bx(D, min(x0, x1) + 0.1, max(x0, x1) - 0.1, out + 0.2, out + 0.34, zz - 0.18, zz + 0.18)
            stroke(D, fr.p(x0 + s * 0.2, out + 0.27, o.zb + 0.75), fr.p(x1 - s * 0.2, out + 0.27, o.zb + h - 0.75),
                   fr.d(0, 1, 0), 0.3, 0.12)
    if kw.get("flowers"):
        flower_box(K, fr, o.u, o.zb - 0.35, o.w + 0.4, out, seed=int(o.u * 10) + 7)


def sill(K, fr, o, t, trim):
    out = t / 2
    T = K(trim)
    fr.bx(T, o.u - o.w / 2 - 0.45, o.u + o.w / 2 + 0.45, out - 0.2, out + 0.55, o.zb - 0.4, o.zb, bevel=0.07)
    fr.bx(T, o.u - o.w / 2 - 0.2, o.u + o.w / 2 + 0.2, out - 0.1, out + 0.3, o.zb - 0.75, o.zb - 0.4)
    # Inner sill board.
    fr.bx(K("Timber"), o.u - o.w / 2 - 0.25, o.u + o.w / 2 + 0.25, -out - 0.35, -out + 0.3, o.zb - 0.22, o.zb,
          bevel=0.04)


def door_leaves(K, fr, o, t):
    """Two plank door leaves swung open outward against the jambs, with iron straps and a ring handle."""
    kw = o.kw
    wood = K(kw.get("leaf", "DarkWood"))
    I = K(kw.get("straps", "Iron"))
    R = o.w / 2
    arched = o.kind == "door"
    top_flat = o.zs if not arched else None
    lw = R - 0.06
    for s in (-1, 1):
        hinge = fr.p(o.u + s * R, t / 2 + 0.17, 0)
        rz = fr.rz + (100 if s < 0 else 80)
        lf = Fr(hinge, rz)
        if arched:
            outline = [(0.06, o.zb + 0.04), (lw, o.zb + 0.04)]
            for i in range(10):
                x = G.lerp(lw, 0.06, i / 9)
                outline.append((x, o.zs + math.sqrt(max(R * R - (x - R) ** 2, 0.0)) - 0.08))
        else:
            outline = [(0.06, o.zb + 0.04), (lw, o.zb + 0.04), (lw, top_flat - 0.06), (0.06, top_flat - 0.06)]
        lf.plate(wood, outline, 0.3)
        # Straps (on both faces) and a ring handle.
        for zz in (o.zb + 1.1, o.zb + (o.zs - o.zb) * 0.55, o.zs - 0.4):
            lf.bx(I, 0.0, lw * 0.82, -0.21, 0.21, zz - 0.16, zz + 0.16)
            lf.cyl(I, 0.2, 0.2, (0.15, -0.22, zz), (0.15, 0.22, zz), seg=8)
        lf.torus(I, 0.3, 0.06, (lw - 0.45, 0.26, o.zb + 3.6), r=(90, 0, 0), seg=10, sides=4)
        # Plank grooves.
        for k in range(1, 4):
            x = lw * k / 4
            hz = (o.zs + math.sqrt(max(R * R - (x - R) ** 2, 0.0)) - 0.3) if arched else top_flat - 0.3
            lf.bx(K(kw.get("leaf_trim", "Timber")), x - 0.04, x + 0.04, -0.17, 0.17, o.zb + 0.2, hz)


def flower_box(K, fr, u, z, w, out, seed=1):
    rng = random.Random(seed)
    fr.bx(K("Timber"), u - w / 2, u + w / 2, out + 0.05, out + 0.9, z - 0.75, z, bevel=0.06)
    n = max(3, int(w / 0.55))
    for i in range(n):
        x = u - w / 2 + 0.35 + (w - 0.7) * i / max(n - 1, 1)
        fr.ico(K("Leaves"), (0.38, 0.32, 0.3), (x, out + 0.5, z + 0.1), sub=1)
        if i % 2 == 0:
            key = rng.choice(["FlowerA", "FlowerB"])
            for k in range(3):
                fr.ico(K(key), 0.14, (x + rng.uniform(-0.25, 0.25), out + 0.5 + rng.uniform(-0.2, 0.25),
                                      z + 0.35 + rng.uniform(0, 0.15)), sub=1)


def foundation(K, m, hw, hd, top=FLOOR, out=0.5, key="Base"):
    """The plinth the building stands on (down to z = -2.2) and the floor collider (always the first collider)."""
    W0.bx(K(key), -hw - out, hw + out, -hd - out, hd + out, -2.2, top, bevel=0.15)
    W0.cbx(m, -hw - out, hw + out, -hd - out, hd + out, -2.2, top)


def plinth_course(K, hw, hd, z0, z1, out=0.22, gaps=(), key="Trim"):
    """A band round the walls standing out from the faces (gaps: (x0, x1) left open on the front, for doors)."""
    T = K(key)
    xs = [-hw - out]
    for a, b in sorted(gaps):
        xs += [a, b]
    xs.append(hw + out)
    for a, b in zip(xs[0::2], xs[1::2]):
        W0.bx(T, a, b, hd - 0.1, hd + out, z0, z1, bevel=0.07)
    W0.bx(T, -hw - out, hw + out, -hd - out, -hd + 0.1, z0, z1, bevel=0.07)
    for s in (-1, 1):
        W0.bx(T, s * (hw - 0.1), s * (hw + out), -hd, hd, z0, z1, bevel=0.07)


def quoins(K, hw, hd, z0, z1, h=1.3, long=2.2, short=1.3, out=0.14, key="Trim", corners=None):
    """Alternating long and short corner stones up a building's corners."""
    T = K(key)
    for sx, sy in corners or ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        k = 0
        z = z0
        while z + h <= z1 + 0.05:
            lx, ly = (long, short) if k % 2 == 0 else (short, long)
            x, y = sx * (hw + out), sy * (hd + out)
            W0.bx(T, x - sx * lx, x, y - sy * (out + 0.5), y, z + 0.03, z + h - 0.03, bevel=0.06)
            W0.bx(T, x - sx * (out + 0.5), x, y - sy * ly, y, z + 0.03, z + h - 0.03, bevel=0.06)
            z += h
            k += 1


def cornice(K, hw, hd, z, h=0.8, out=0.45, key="Trim", dentils=True):
    """A moulded band at the top of the walls: a deep cap, a cove and a row of dentils."""
    T = K(key)
    for s in (-1, 1):
        W0.bx(T, -hw - out, hw + out, s * hd - 0.2, s * (hd + out), z + h * 0.45, z + h, bevel=0.08)
        W0.bx(T, s * hw - 0.2 * s, s * (hw + out), -hd - out, hd + out, z + h * 0.45, z + h, bevel=0.08)
        W0.bx(T, -hw - out * 0.6, hw + out * 0.6, s * hd - 0.2, s * (hd + out * 0.6), z + h * 0.15, z + h * 0.45,
              bevel=0.06)
        W0.bx(T, s * hw - 0.2 * s, s * (hw + out * 0.6), -hd - out * 0.6, hd + out * 0.6, z + h * 0.15,
              z + h * 0.45, bevel=0.06)
    if dentils:
        step = 0.9
        for s in (-1, 1):
            n = int((2 * hw) / step)
            for i in range(n):
                x = -hw + step * (i + 0.5) + (2 * hw - n * step) / 2
                W0.bx(T, x - 0.22, x + 0.22, s * hd, s * (hd + 0.3), z - 0.15, z + h * 0.15)
            n = int((2 * hd) / step)
            for i in range(n):
                y = -hd + step * (i + 0.5) + (2 * hd - n * step) / 2
                W0.bx(T, s * hw, s * (hw + 0.3), y - 0.22, y + 0.22, z - 0.15, z + h * 0.15)


def steps(K, m, x0, x1, y0, top=FLOOR, rise=0.5, run=1.1, key="Paving", grow=0.0):
    """Steps from the floor edge at y0 down to the ground, out towards +Y (one block per rise; grow widens the
    lower ones). Returns where the bottom step ends."""
    P = K(key)
    n = int(round(top / rise)) - 1
    for i in range(n):
        z1 = top - rise * (i + 1)
        ya, yb = y0 + run * i - 0.05, y0 + run * (i + 1)
        g = grow * (i + 1)
        W0.bx(P, x0 - g, x1 + g, ya, yb, -1.0, z1, bevel=0.08)
        W0.cbx(m, x0 - g, x1 + g, ya, yb, -1.0, z1)
    return y0 + run * n


def rect_ring(cx, cy, hx, hy, z):
    return [V(cx + hx, cy + hy, z), V(cx - hx, cy + hy, z), V(cx - hx, cy - hy, z), V(cx + hx, cy - hy, z)]


def hip_roof(part, cx, cy, hx, hy, z_eave, slope, over=1.5, th=0.8, rows=7, lip=0.22, top=None, kick=None):
    """A hip roof (or, with `top`, a pyramid cut flat where its half size reaches `top`, for a lantern) over a
    rectangle of outer half sizes hx, hy whose walls end at z_eave. Rows of courses are stepped into the surface.
    kick: a flatter slope for the overhang (bell-cast eaves). Built as a closed shell, so the underside shows under
    the eaves."""
    ex, ey = hx + over, hy + over
    d_end = min(ex, ey) - (top or 0.0)
    thv = th * math.sqrt(1 + slope * slope)
    ks = slope if kick is None else kick

    def zu(d):
        return z_eave + (d - over) * (slope if d >= over else ks)

    def ring(d, z, grow=0.0):
        return rect_ring(cx, cy, max(ex - d + grow, 0.0), max(ey - d + grow, 0.0), z)

    if kick is None:
        ds = [d_end * i / rows for i in range(rows + 1)]
    else:
        ds = [0.0] + [G.lerp(over, d_end, i / (rows - 1)) for i in range(rows)]
    rings = [ring(d_end, zu(d_end))] + ([ring(over, zu(over))] if kick is not None else []) + [ring(0, zu(0))]
    for d0, d1 in zip(ds, ds[1:]):
        rings.append(ring(d0, zu(d0) + thv + lip * 0.8, lip * 0.5))
        rings.append(ring(d1, zu(d1) + thv))
    rings.append(ring(d_end, zu(d_end)))
    part.loft(rings, cap_start=False, cap_end=False)
    return {"ex": ex, "ey": ey, "d_end": d_end, "z_top": zu(d_end) + thv, "z_low": zu(0), "thv": thv,
            "zt": lambda d: zu(d) + thv}


def gable_roof(part, fr, half, length, z_wall, slope, over=1.6, th=0.8, rows=8, lip=0.24):
    """A gable roof in frame fr: the ridge runs along fr's X (length is the whole roof, overhangs included) and the
    slopes fall to fr's ±Y. half = the walls' outer half depth; z_wall = where the slope meets the wall face."""
    e = half + over
    thv = th * math.sqrt(1 + slope * slope)

    def zt(s):
        return z_wall + (half - abs(s)) * slope + thv

    left = []
    for i in range(rows):
        s0 = -e + e * i / rows
        s1 = -e + e * (i + 1) / rows
        left.append((s0 - lip * 0.3, zt(s0) + lip))
        left.append((s1, zt(s1)))
    right = [(-s, z) for s, z in reversed(left)][1:]
    under = [(e, zt(e) - thv), (0.0, zt(0) - thv), (-e, zt(-e) - thv)]
    outline = left + right + under
    g = fr.sub((0, 0, 0), 90)
    g.plate(part, outline, length)
    return {"e": e, "zt": zt, "ridge": zt(0), "eave": zt(e) - thv, "thv": thv}


def gable_cols(m, fr, half, length, z_wall, slope, over=1.6):
    e = half + over
    z_e = z_wall - over * slope
    h = e * slope
    for s in (1, -1):
        fr.col(m, (length, e, h), (0, s * e / 2, z_e + h / 2), r=(0, 0, 0 if s > 0 else 180), shape="Wedge")


def gable_end(part, fr, half, z_wall, slope, t, x):
    """The triangle of wall under a gable (in the plane across the ridge at fr-local x)."""
    g = fr.sub((x, 0, 0), 90)
    g.plate(part, [(-half, z_wall), (half, z_wall), (0, z_wall + half * slope)], t)


def bargeboards(part, fr, half, z_wall, slope, over, x, thv, w=0.5, th=0.35):
    """Boards along the sloping edges of a gable end."""
    e = half + over
    for s in (-1, 1):
        p0 = fr.p(x, s * e, z_wall - over * slope + thv * 0.5)
        p1 = fr.p(x, 0, z_wall + half * slope + thv * 0.5)
        stroke(part, p0, p1, fr.d(1, 0, 0), w * 2.2, th)


def cone_roof(part, at, r_wall, z_eave, slope, over=1.0, th=0.6, rows=6, lip=0.2, seg=16):
    """A conical roof (turrets): stepped courses, solid underside."""
    e = r_wall + over
    thv = th * math.sqrt(1 + slope * slope)

    def zu(r):
        return z_eave + (r_wall - r) * slope

    base = zu(e)
    prof = [(0.0, zu(0) - base), (e, 0.0)]
    for i in range(rows):
        r0 = e - e * i / rows
        r1 = e - e * (i + 1) / rows
        prof.append((r0 + lip * 0.5, zu(r0) + thv + lip * 0.8 - base))
        prof.append((max(r1, 0.0), zu(r1) + thv - base))
    part.lathe(prof, V(at) + V(0, 0, base), None, segments=seg)
    return zu(0) + thv


def chimney(K, x, y, z0, z1, w=2.6, d=2.0, key="Trim", cap="Stone", pots="RoofTile", n_pots=2):
    """A stone chimney stack with a capping course and pots."""
    W0.bx(K(key), x - w / 2, x + w / 2, y - d / 2, y + d / 2, z0, z1, bevel=0.1)
    W0.bx(K(cap), x - w / 2 - 0.3, x + w / 2 + 0.3, y - d / 2 - 0.3, y + d / 2 + 0.3, z1 - 0.9, z1 - 0.5, bevel=0.08)
    W0.bx(K(cap), x - w / 2 - 0.15, x + w / 2 + 0.15, y - d / 2 - 0.15, y + d / 2 + 0.15, z1, z1 + 0.35, bevel=0.08)
    for i in range(n_pots):
        px = x + (i - (n_pots - 1) / 2) * (w / max(n_pots, 1)) * 0.9
        W0.lathe(K(pots), [(0.42, 0), (0.36, 0.3), (0.3, 1.0), (0.4, 1.15), (0.4, 1.35), (0.28, 1.35), (0.28, 1.2),
                           (0.0, 1.2)], (px, y, z1 + 0.35), seg=10)


def awning(K, fr, u0, u1, z, depth, drop, keys=("Royal", "Canvas"), valance=0.9, n=None, rods="Iron"):
    """A striped canvas awning on a wall (frame: X along the wall, +Y out of the outer face at y = 0)."""
    L = math.hypot(depth, drop)
    ang = math.degrees(math.atan2(drop, depth))
    n = n or max(2, round((u1 - u0) / 1.4))
    sw = (u1 - u0) / n
    for i in range(n):
        uc = u0 + sw * (i + 0.5)
        part = K(keys[i % 2])
        fr.box(part, (sw + 0.01, L, 0.12), (uc, depth / 2, z - drop / 2), r=(-ang, 0, 0))
        # Scalloped valance hanging from the front edge.
        out =[(-sw / 2, 0.0), (-sw / 2, -valance * 0.5)] + [
            (math.cos(a) * sw / 2, -valance * 0.5 + math.sin(a) * valance * 0.5)
            for a in [math.radians(180 + 15 * k) for k in range(1, 12)]] + [(sw / 2, -valance * 0.5), (sw / 2, 0.0)]
        fr.plate(K(keys[(i + 1) % 2]), out, 0.08, at=(uc, depth + 0.05, z - drop + 0.02))
    I = K(rods)
    fr.cyl(I, 0.09, 0.09, (u0 - 0.1, depth + 0.1, z - drop + 0.05), (u1 + 0.1, depth + 0.1, z - drop + 0.05), seg=6)
    fr.cyl(I, 0.09, 0.09, (u0 - 0.1, 0.1, z + 0.05), (u1 + 0.1, 0.1, z + 0.05), seg=6)
    for u in (u0 + 0.2, u1 - 0.2):
        rod(I, fr.p(u, 0.05, z - drop - 1.6), fr.p(u, depth, z - drop + 0.05), 0.08)
        fr.bx(I, u - 0.15, u + 0.15, 0.0, 0.12, z - drop - 1.9, z - drop - 1.3)


def wall_lantern(K, fr, u, z, key="DoorLamps", out=1.2, iron="Iron"):
    """A lantern on a curly wall bracket (frame: wall's outer face at y = 0)."""
    I = K(iron)
    fr.bx(I, u - 0.25, u + 0.25, 0.0, 0.14, z - 0.4, z + 1.4, bevel=0.04)
    fr.bx(I, u - 0.07, u + 0.07, 0.0, out + 0.1, z + 1.12, z + 1.26)
    fr.tube(I, [(u, 0.1, z + 0.1), (u, 0.45, z + 0.35), (u, 0.75, z + 0.85), (u, out * 0.85, z + 1.15)], 0.06, seg=5)
    fr.cyl(I, 0.03, 0.03, (u, out, z + 1.12), (u, out, z + 0.75), seg=4)
    c = (u, out, z)
    fr.lathe(I, [(0.0, 0.0), (0.18, 0.0), (0.36, 0.12), (0.36, 0.2), (0.0, 0.2)], (u, out, z - 0.62), seg=8, roll=22.5)
    fr.lathe(I, [(0.0, 0.0), (0.42, 0.0), (0.42, 0.06), (0.1, 0.38), (0.06, 0.38), (0.06, 0.48), (0.0, 0.48)],
             (u, out, z + 0.32), seg=8, roll=22.5)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        fr.cyl(I, 0.045, 0.045, (u + math.cos(a) * 0.3, out + math.sin(a) * 0.3, z - 0.45),
               (u + math.cos(a) * 0.3, out + math.sin(a) * 0.3, z + 0.34), seg=4)
    fr.box(K(key), (0.44, 0.44, 0.76), c)


def lamp_post(K, at, h=7.0, key="DoorLamps", iron="Iron", base="Trim"):
    x, y = at[0], at[1]
    z0 = at[2] if len(at) > 2 else 0.0
    W0.bx(K(base), x - 0.6, x + 0.6, y - 0.6, y + 0.6, z0, z0 + 0.7, bevel=0.08)
    I = K(iron)
    W0.lathe(I, [(0.0, 0.0), (0.38, 0.0), (0.3, 0.04), (0.17, 0.09), (0.13, 0.14), (0.13, 0.98), (0.2, 1.0),
                 (0.0, 1.0)], (x, y, z0 + 0.7), (x, y, z0 + h - 1.0), seg=8)
    W0.torus(I, 0.2, 0.06, (x, y, z0 + 2.0), seg=8, sides=4)
    W0.lathe(I, [(0.0, 0.0), (0.22, 0.0), (0.4, 0.15), (0.4, 0.22), (0.0, 0.22)], (x, y, z0 + h - 1.05), seg=8,
             roll=22.5)
    zc = z0 + h - 0.45
    for k in range(4):
        a = math.radians(45 + 90 * k)
        W0.cyl(I, 0.05, 0.05, (x + math.cos(a) * 0.33, y + math.sin(a) * 0.33, z0 + h - 0.85),
               (x + math.cos(a) * 0.33, y + math.sin(a) * 0.33, zc + 0.42), seg=4)
    W0.lathe(I, [(0.0, 0.0), (0.5, 0.0), (0.5, 0.07), (0.12, 0.45), (0.08, 0.45), (0.12, 0.62), (0.0, 0.72)],
             (x, y, zc + 0.4), seg=8, roll=22.5)
    W0.box(K(key), (0.5, 0.5, 0.8), (x, y, zc))


def hanging_sign(K, fr, u, z, arm=4.2, chain=0.7, board=None, iron="Iron"):
    """An iron bracket sticking out of a wall with a sign hanging under it. board(K, sf) draws the board and its
    emblem in a frame sf whose X runs out from the wall, Z up, with the board's top centre at sf's origin; it's
    seen from up and down the street (sf's ±Y)."""
    I = K(iron)
    fr.bx(I, u - 0.35, u + 0.35, 0.0, 0.2, z - 2.6, z + 0.5, bevel=0.05)
    fr.bx(I, u - 0.1, u + 0.1, 0.0, arm, z - 0.12, z + 0.12)
    fr.ball(I, 0.22, (u, arm + 0.1, z), seg=8, rings=6)
    # Scrollwork under the arm: a brace and a curl.
    fr.tube(I, [(u, 0.15, z - 2.3), (u, 0.8, z - 1.3), (u, 1.7, z - 0.55), (u, arm * 0.75, z - 0.12)], 0.07, seg=5)
    curl = []
    for i in range(14):
        a = math.radians(-90 + 300 * i / 13)
        rr = 0.55 * (1 - 0.45 * i / 13)
        curl.append((u, 1.35 + math.cos(a) * rr, z - 0.75 + math.sin(a) * rr))
    fr.tube(I, curl, 0.05, seg=4)
    y0, y1 = arm * 0.3 + 0.3, arm - 0.4
    for yy in (y0, y1):
        fr.torus(I, 0.12, 0.04, (u, yy, z - 0.2), r=(0, 90, 0), seg=8, sides=4)
        fr.cyl(I, 0.04, 0.04, (u, yy, z - 0.3), (u, yy, z - chain), seg=4)
    sf = Fr(fr.p(u, (y0 + y1) / 2, z - chain), fr.rz + 90)
    if board:
        board(K, sf)
    return sf


# --------------------------------------------------------------------------------------------------------------------
# Furniture and goods


def table(K, fr, w, d, h, key="Timber", top=None, leg_r=0.2):
    T, TP = K(key), K(top or key)
    fr.bx(TP, -w / 2, w / 2, -d / 2, d / 2, h - 0.25, h, bevel=0.07)
    fr.bx(T, -w / 2 + 0.3, w / 2 - 0.3, -d / 2 + 0.3, d / 2 - 0.3, h - 0.6, h - 0.25, bevel=0.04)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (w / 2 - 0.45), sy * (d / 2 - 0.45)
            fr.lathe(T, [(leg_r, 0.0), (leg_r * 1.2, 0.1), (leg_r * 0.8, 0.3), (leg_r * 0.7, 0.55), (leg_r, 0.66),
                         (leg_r * 0.75, 0.8), (leg_r, 1.0)], (x, y, 0), (x, y, h - 0.25), seg=6)


def bench(K, fr, length, h=1.7, d=1.1, key="Timber"):
    T = K(key)
    fr.bx(T, -length / 2, length / 2, -d / 2, d / 2, h - 0.3, h, bevel=0.06)
    for s in (-1, 1):
        x = s * (length / 2 - 0.6)
        fr.bx(T, x - 0.16, x + 0.16, -d / 2 + 0.1, d / 2 - 0.1, 0.0, h - 0.3, bevel=0.04)
        fr.bx(T, x - 0.25, x + 0.25, -d / 2, d / 2, 0.0, 0.3, bevel=0.04)
    fr.bx(T, -length / 2 + 0.7, length / 2 - 0.7, -0.12, 0.12, 0.5, 0.75, bevel=0.03)


def stool(K, fr, at, h=1.8, r=0.55, key="Timber"):
    x, y = at
    T = K(key)
    fr.lathe(T, [(r, 0.0), (r, 0.6), (r * 0.9, 1.0)], (x, y, h - 0.25), (x, y, h), seg=10)
    for k in range(3):
        a = math.radians(30 + 120 * k)
        fr.cyl(T, 0.09, 0.09, (x + math.cos(a) * r * 0.55, y + math.sin(a) * r * 0.55, h - 0.25),
               (x + math.cos(a) * r * 0.95, y + math.sin(a) * r * 0.95, 0), seg=5)


def chair(K, fr, key="Timber", seat=None, h=1.8, w=1.5, back=4.0):
    """A chair facing fr's +Y."""
    T = K(key)
    fr.bx(K(seat or key), -w / 2, w / 2, -w / 2, w / 2, h - 0.25, h, bevel=0.06)
    for sx in (-1, 1):
        for sy in (-1, 1):
            top = back if sy < 0 else h - 0.25
            fr.bx(T, sx * (w / 2 - 0.12) - 0.12, sx * (w / 2 - 0.12) + 0.12, sy * (w / 2 - 0.12) - 0.12,
                  sy * (w / 2 - 0.12) + 0.12, 0.0, top, bevel=0.03)
    for zz in (h + 0.7, back - 0.45):
        fr.bx(T, -w / 2 + 0.1, w / 2 - 0.1, -w / 2 + 0.02, -w / 2 + 0.22, zz - 0.22, zz + 0.22, bevel=0.03)


def barrel(K, a, b, r=1.0, key="Timber", hoop="Iron", lid=None, seg=10):
    """A bulging barrel from point a to point b (stand it up or lay it down)."""
    a, b = V(a), V(b)
    prof = [(0.0, 0.0), (r * 0.84, 0.0)] + [(r * (0.84 + 0.16 * math.sin(math.pi * t)), t)
                                             for t in (0.02, 0.25, 0.5, 0.75, 0.98)] + [(r * 0.84, 1.0),
                                                                                        (r * 0.76, 1.0),
                                                                                        (r * 0.76, 0.975),
                                                                                        (0.0, 0.975)]
    K(key).lathe(prof, a, b, segments=seg)
    rm = G.aim(b - a)
    for t in (0.12, 0.88):
        rr = r * (0.84 + 0.16 * math.sin(math.pi * t)) + 0.03
        K(hoop).torus(rr, 0.07, a + (b - a) * t, r=rm, segments=10, sides=4)
    if lid:
        K(lid).cylinder(r * 0.76, r * 0.76, a + (b - a) * 0.97, a + (b - a) * 0.985, segments=seg)


def crate(K, fr, at, s=(2.0, 2.0, 2.0), rz=0.0, key="LightWood", trim="Timber"):
    c = fr.sub(at, rz)
    sx, sy, sz = s
    c.bx(K(key), -sx / 2 + 0.06, sx / 2 - 0.06, -sy / 2 + 0.06, sy / 2 - 0.06, 0.06, sz - 0.06)
    T = K(trim)
    b = 0.22
    for x in (-sx / 2, sx / 2 - b):
        for y in (-sy / 2, sy / 2 - b):
            c.bx(T, x, x + b, y, y + b, 0.0, sz)
    for z in (0.0, sz - b):
        for y in (-sy / 2, sy / 2 - b):
            c.bx(T, -sx / 2 + b, sx / 2 - b, y, y + b, z, z + b)
        for x in (-sx / 2, sx / 2 - b):
            c.bx(T, x, x + b, -sy / 2 + b, sy / 2 - b, z, z + b)
    stroke(T, c.p(-sx / 2 + b, sy / 2 - 0.02, b), c.p(sx / 2 - b, sy / 2 - 0.02, sz - b), c.d(0, 1, 0), 0.24, 0.12)
    stroke(T, c.p(sx / 2 - 0.02, -sy / 2 + b, b), c.p(sx / 2 - 0.02, sy / 2 - b, sz - b), c.d(1, 0, 0), 0.24, 0.12)


def sack(K, at, r=0.85, key="Burlap", seed=1, fill=None):
    """A filled sack; fill = a key for what spills out of its open top (grain, apples...)."""
    x, y, z = at
    rng = random.Random(seed)
    P = K(key)
    vs = P.ball((r, r * 0.92, r * 1.05), (x, y, z + r * 0.95), segments=10, rings=7)
    P.jitter(vs, r * 0.06, seed=seed)
    if fill:
        P.torus(r * 0.62, r * 0.16, (x, y, z + r * 1.85), segments=10, sides=5)
        K(fill).ball((r * 0.6, r * 0.6, r * 0.3), (x, y, z + r * 1.85), segments=10, rings=5)
    else:
        P.cylinder(r * 0.28, r * 0.5, (x, y, z + r * 1.8), (x, y, z + r * 2.3), segments=8)
        K("Rope").torus(r * 0.3, 0.06, (x, y, z + r * 1.88), segments=8, sides=4)
    return rng


def candle(K, at, h=0.7, r=0.13, holder="Gold", light="Lights"):
    x, y, z = at
    if holder:
        K(holder).lathe([(0.0, 0.0), (0.3, 0.0), (0.32, 0.06), (0.14, 0.1), (0.1, 0.2), (0.0, 0.2)], (x, y, z),
                        None, segments=8)
        z += 0.12
    K("Wax").cylinder(r, r * 0.95, (x, y, z), (x, y, z + h), segments=8)
    K(light).gem(0.09, (x, y, z + h + 0.17), facets=4, height=2.2)


def candelabra(K, at, h=5.2, arms=2, metal="Gold", light="Lights"):
    x, y, z = at
    M = K(metal)
    M.lathe([(0.0, 0.0), (0.6, 0.0), (0.6, 0.1), (0.35, 0.25), (0.14, 0.5), (0.1, 3.0), (0.16, 3.2), (0.1, 3.4),
             (0.1, h - 1.0), (0.0, h - 1.0)], (x, y, z), None, segments=8)
    for k in range(arms):
        a = TAU * k / arms
        d = V(math.cos(a), math.sin(a), 0)
        p0 = V(x, y, z + h - 1.6)
        M.tube([p0, p0 + d * 0.5 + V(0, 0, -0.2), p0 + d * 0.95 + V(0, 0, 0.3), p0 + d * 1.0 + V(0, 0, 0.6)], 0.06,
               segments=5)
        candle(K, tuple(p0 + d * 1.0 + V(0, 0, 0.6)), h=0.7, holder=metal, light=light)
    candle(K, (x, y, z + h - 1.0), h=0.9, holder=metal, light=light)


def chandelier(K, at, ceil, r=2.4, n=8, metal="Iron", light="Lights", tiers=1):
    """A hanging ring of candles on chains."""
    x, y, z = at
    M = K(metal)
    M.torus(r, 0.13, (x, y, z), segments=24, sides=6)
    M.lathe([(0.0, 0.0), (0.3, 0.1), (0.4, 0.5), (0.18, 0.9), (0.12, 1.6), (0.0, 1.7)], (x, y, z - 0.9), None,
            segments=8)
    for k in range(4):
        a = TAU * k / 4 + 0.4
        rod(M, V(x + math.cos(a) * r, y + math.sin(a) * r, z), V(x, y, z + 0.8), 0.05, seg=4)
        rod(M, V(x + math.cos(a) * r * 0.97, y + math.sin(a) * r * 0.97, z), V(x, y, z - 0.6), 0.05, seg=4)
    rod(M, V(x, y, z + 0.8), V(x, y, ceil), 0.07, seg=4)
    for k in range(n):
        a = TAU * k / n
        candle(K, (x + math.cos(a) * r, y + math.sin(a) * r, z + 0.1), h=0.6, holder=metal, light=light)
    if tiers > 1:
        r2 = r * 0.55
        M.torus(r2, 0.1, (x, y, z + 1.0), segments=18, sides=6)
        for k in range(n // 2):
            a = TAU * k / (n // 2) + 0.3
            candle(K, (x + math.cos(a) * r2, y + math.sin(a) * r2, z + 1.1), h=0.5, holder=metal, light=light)


def books(K, fr, u0, u1, z, depth=1.0, rng=None, keys=("BookA", "BookB", "BookC", "BookD"), hmax=1.4, gap=0.6):
    """A row of books standing on a shelf along fr's X (spines face fr's +Y), with a few gaps and leaners."""
    rng = rng or random.Random(1)
    u = u0
    while u < u1 - 0.2:
        if rng.random() < 0.07:
            u += gap * rng.uniform(0.5, 1.0)
            continue
        w = rng.uniform(0.16, 0.34)
        if u + w > u1:
            break
        h = hmax * rng.uniform(0.66, 1.0)
        dd = depth * rng.uniform(0.75, 1.0)
        key = rng.choice(keys)
        if rng.random() < 0.06 and u + h < u1:
            # A book lying flat.
            fr.bx(K(key), u, u + h, -dd / 2, dd / 2, z, z + w)
            u += h + 0.04
            continue
        fr.bx(K(key), u, u + w, -dd / 2, dd / 2, z, z + h)
        u += w + 0.015


def bookcase(K, fr, w, h, d=1.4, levels=5, rng=None, key="Timber", fill=True, keys=("BookA", "BookB", "BookC", "BookD")):
    """A tall bookcase with its back on fr's y = 0, facing +Y, from x = -w/2..w/2."""
    T = K(key)
    rng = rng or random.Random(3)
    fr.bx(T, -w / 2 + 0.05, w / 2 - 0.05, 0.0, 0.2, 0.0, h)
    for s in (-1, 1):
        fr.bx(T, min(s * w / 2, s * (w / 2 - 0.32)), max(s * w / 2, s * (w / 2 - 0.32)), 0.0, d, 0.0, h, bevel=0.05)
    fr.bx(T, -w / 2 - 0.2, w / 2 + 0.2, -0.05, d + 0.25, h, h + 0.35, bevel=0.07)
    fr.bx(T, -w / 2 - 0.05, w / 2 + 0.05, 0.0, d + 0.1, 0.0, 0.45, bevel=0.05)
    step = (h - 0.45) / levels
    for i in range(levels):
        zb = 0.45 + step * i
        if i > 0:
            fr.bx(T, -w / 2 + 0.3, w / 2 - 0.3, 0.2, d - 0.05, zb - 0.14, zb, bevel=0.03)
        if fill:
            books(K, fr.sub((0, d / 2 + 0.05, 0)), -w / 2 + 0.4, w / 2 - 0.4, zb, depth=d - 0.5, rng=rng, keys=keys,
                  hmax=min(step - 0.3, 1.5))


def shelves(K, fr, w, h, d=1.2, levels=4, key="Timber", back=True, posts=True):
    """Open wall shelving (back on fr's y = 0, facing +Y). Returns the shelf heights to put goods on."""
    T = K(key)
    if back:
        fr.bx(T, -w / 2, w / 2, 0.0, 0.18, 0.0, h)
    tops = []
    step = (h - 0.4) / levels
    for i in range(levels):
        z = 0.4 + step * i
        fr.bx(T, -w / 2, w / 2, 0.0, d, z - 0.16, z, bevel=0.04)
        tops.append(z)
    if posts:
        for x in (-w / 2, w / 2):
            fr.bx(T, x - 0.18, x + 0.18, d - 0.3, d, 0.0, h)
            fr.bx(T, x - 0.18, x + 0.18, 0.0, 0.3, 0.0, h)
    fr.bx(T, -w / 2 - 0.15, w / 2 + 0.15, -0.05, d + 0.15, h, h + 0.25, bevel=0.05)
    return tops


def bottle(K, key, at, r=0.22, h=0.9, cork="LightWood", seg=8, kind=0):
    x, y, z = at
    if kind == 0:
        prof = [(0.0, 0.0), (r, 0.0), (r, 0.55), (r * 0.5, 0.75), (r * 0.32, 0.82), (r * 0.32, 1.0), (0.0, 1.0)]
    elif kind == 1:  # round flask
        prof = [(0.0, 0.0), (r * 0.7, 0.0), (r * 1.2, 0.25), (r * 1.1, 0.5), (r * 0.4, 0.68), (r * 0.3, 1.0),
                (0.0, 1.0)]
    else:  # squat jar
        prof = [(0.0, 0.0), (r * 1.1, 0.0), (r * 1.2, 0.5), (r * 1.0, 0.85), (r * 0.9, 1.0), (0.0, 1.0)]
    K(key).lathe(prof, V(x, y, z), V(x, y, z + h), segments=seg)
    if cork:
        cr = r * (0.36 if kind < 2 else 0.95)
        K(cork).cylinder(cr, cr * 1.1, V(x, y, z + h), V(x, y, z + h + 0.14), segments=6)


def rug(K, fr, w, d, field, border, z=0.0, round_=False):
    if round_:
        fr.lathe(K(border), [(0.0, 0.0), (w, 0.0), (w, 0.06), (0.0, 0.06)], (0, 0, z), seg=28)
        fr.lathe(K(field), [(0.0, 0.0), (w - 0.5, 0.0), (w - 0.5, 0.1), (0.0, 0.1)], (0, 0, z), seg=28)
    else:
        fr.bx(K(border), -w / 2, w / 2, -d / 2, d / 2, z, z + 0.06)
        fr.bx(K(field), -w / 2 + 0.45, w / 2 - 0.45, -d / 2 + 0.45, d / 2 - 0.45, z, z + 0.1)


def potted_plant(K, at, r=0.6, pot="RoofTile", seed=1):
    x, y, z = at
    K(pot).lathe([(0.0, 0.0), (r * 0.7, 0.0), (r, 0.8), (r * 1.1, 0.85), (r * 1.1, 1.0), (r * 0.9, 1.0),
                  (0.0, 0.95)], V(x, y, z), V(x, y, z + r * 1.4), segments=10)
    rng = random.Random(seed)
    L = K("Leaves")
    for k in range(5):
        a = TAU * k / 5 + rng.uniform(0, 0.5)
        L.jitter(L.ico((r * 0.6, r * 0.6, r * 0.55), (x + math.cos(a) * r * 0.5, y + math.sin(a) * r * 0.5,
                                                       z + r * 1.6 + rng.uniform(0, 0.4)), subdivisions=1),
                 0.06, seed=seed + k)


def crystal_cluster(K, key, at, s=1.0, seed=1, base="Base", n=6):
    """Hexagonal crystals growing out of a rock."""
    rng = random.Random(seed)
    x, y, z = at
    if base:
        B = K(base)
        B.jitter(B.ico((s * 1.1, s * 0.95, s * 0.45), (x, y, z + s * 0.2), subdivisions=1), s * 0.08, seed=seed)
    C = K(key)
    for k in range(n):
        if k == 0:
            d, ln, r = V(0, 0, 1), s * 2.4, s * 0.42
            o = V(0, 0, 0)
        else:
            a = TAU * k / (n - 1) + rng.uniform(-0.3, 0.3)
            tilt = rng.uniform(0.35, 0.8)
            d = V(math.cos(a) * tilt, math.sin(a) * tilt, 1).normalized()
            ln, r = s * rng.uniform(0.9, 1.6), s * rng.uniform(0.2, 0.3)
            o = V(math.cos(a), math.sin(a), 0) * s * 0.4
        p0 = V(x, y, z + s * 0.2) + o
        C.lathe([(0.0, 0.0), (r, 0.05), (r, 0.72), (0.0, 1.0)], p0, p0 + d * ln, segments=6)


def sword(K, base, direction, length=4.4, blade="Steel", hilt="Gold", grip="DarkWood", width=0.32, side=(1, 0, 0)):
    """A sword from its pommel at `base` pointing along `direction`; its flat faces `side`'s normal."""
    d = V(direction).normalized()
    sd = V(side).normalized()
    p = V(base)
    K(hilt).ball(0.16, p, segments=8, rings=6)
    K(grip).cylinder(0.09, 0.09, p + d * 0.1, p + d * 1.0, segments=6)
    gc = p + d * 1.05
    rm = frame_to(d, sd)
    K(hilt).box((width * 3.2, 0.24, 0.22), gc, r=rm)
    tip = p + d * length
    K(blade).blade([(0.0, width), (length - 1.6, width * 0.9), (length - 1.15, 0.0)], thickness=0.1, edge=0.35,
                   at=gc, r=rm)
    return tip


def axe(K, base, direction, length=4.0, head="Steel", haft="Timber"):
    d = V(direction).normalized()
    p = V(base)
    K(haft).cylinder(0.1, 0.12, p, p + d * length, segments=6)
    top = p + d * (length - 0.7)
    side = V(0, 0, 1).cross(d)
    if side.length < 0.1:
        side = V(1, 0, 0)
    side.normalize()
    solid_plate(K(head), [(-0.3, -0.25), (0.0, -0.3), (1.1, -0.75), (1.25, 0.0), (1.1, 0.75), (0.0, 0.3), (-0.3, 0.25)],
                0.14, Matrix.Translation(top) @ frame_to(d, d.cross(side)))


def shield_round(K, at, normal, r=1.3, face="Crimson", rim="Iron", boss="Gold", seg=16):
    n = V(normal).normalized()
    c = V(at)
    K(face).lathe([(0.0, 0.0), (r, 0.0), (r * 0.92, 0.18), (0.0, 0.3)], c, c + n * 0.3, segments=seg)
    K(rim).torus(r, 0.09, c + n * 0.05, r=G.aim(n), segments=seg, sides=4)
    K(boss).ball(r * 0.25, c + n * 0.25, segments=8, rings=5)


def shield_kite(K, fr, at, w=1.6, h=2.4, face="Royal", rim="Gold", emblem=None):
    """A heater shield in fr's XZ plane, front facing fr's +Y."""
    x, y, z = at
    out = [(-w / 2, h * 0.35), (w / 2, h * 0.35), (w / 2, -h * 0.05), (w * 0.3, -h * 0.4), (0.0, -h * 0.62),
           (-w * 0.3, -h * 0.4), (-w / 2, -h * 0.05)]
    fr.plate(K(face), out, 0.25, at=(x, y, z))
    inner = [(px * 0.78, pz * 0.8 + h * 0.03) for px, pz in out]
    fr.plate(K(rim), [(px * 1.07, pz * 1.04 + 0.0) for px, pz in out], 0.15, at=(x, y - 0.06, z))
    if emblem:
        fr.plate(K(emblem), inner[:2] + [(0.12, -h * 0.05), (0.0, -h * 0.45), (-0.12, -h * 0.05)], 0.3,
                 at=(x, y + 0.02, z))


def armour_stand(K, fr, plate="Steel", trim="Gold", cloth="Crimson", wood="Timber", helm=True):
    """A suit of armour on a wooden stand, facing fr's +Y, standing on fr's origin."""
    T = K(wood)
    fr.lathe(T, [(0.0, 0.0), (0.9, 0.0), (0.9, 0.25), (0.7, 0.35), (0.0, 0.35)], (0, 0, 0), seg=8, roll=22.5)
    fr.cyl(T, 0.12, 0.12, (0, 0, 0.3), (0, 0, 5.0), seg=6)
    P = K(plate)
    # Chest and back plate.
    fr.lathe(P, [(0.0, 0.0), (0.62, 0.0), (0.72, 0.2), (0.82, 0.55), (0.78, 0.85), (0.4, 1.0), (0.0, 1.0)],
             (0, 0, 3.1), (0, 0, 4.85), seg=12)
    # Fauld (skirt plates) and tassets.
    for i, (z0, r0) in enumerate(((2.75, 0.66), (2.45, 0.72))):
        fr.lathe(P, [(0.0, 0.0), (r0 + 0.08, 0.0), (r0, 1.0), (0.0, 1.0)], (0, 0, z0), (0, 0, z0 + 0.4), seg=12)
    # Pauldrons.
    for s in (-1, 1):
        fr.ball(P, (0.5, 0.48, 0.42), (s * 0.85, 0, 4.6), seg=10, rings=6)
        fr.ball(P, (0.42, 0.4, 0.33), (s * 0.95, 0, 4.35), seg=10, rings=6)
        fr.cyl(P, 0.22, 0.18, (s * 1.0, 0, 4.2), (s * 1.05, 0.15, 3.0), seg=8)
        fr.ball(P, 0.24, (s * 1.05, 0.18, 2.85), seg=8, rings=6)
    if helm:
        fr.ball(P, (0.46, 0.5, 0.55), (0, 0, 5.45), seg=12, rings=8)
        fr.bx(K("Iron"), -0.3, 0.3, 0.38, 0.5, 5.35, 5.45)
        fr.horn(K(trim), (0, -0.05, 5.95), (0, -0.2, 1), 0.7, 0.12, curve=(0, -0.3, 0), seg=6, steps=4)
    G_ = K(trim)
    fr.torus(G_, 0.66, 0.05, (0, 0, 3.12), seg=14, sides=4)
    fr.bx(G_, -0.07, 0.07, 0.72, 0.84, 3.4, 4.6)
    fr.plate(K(cloth), [(-0.5, 0.0), (0.5, 0.0), (0.42, -1.1), (0.0, -1.3), (-0.42, -1.1)], 0.08,
             at=(0, 0.78, 2.75))


def keg_rack(K, fr, n=3, r=0.9, length=2.0, levels=2, key="Timber", wood="LightWood"):
    """Barrels lying in a timber cradle along fr's X, their lids facing fr's +Y."""
    T = K(key)
    w = n * (2 * r + 0.3) + 0.3
    for lv in range(levels):
        z = 0.3 + lv * (2 * r + 0.55)
        for s in (-1, 1):
            fr.bx(T, -w / 2, w / 2, s * (length / 2 - 0.25) - 0.2, s * (length / 2 - 0.25) + 0.2, z - 0.3, z + 0.05,
                  bevel=0.04)
        for i in range(n):
            x = -w / 2 + 0.3 + r + i * (2 * r + 0.3)
            barrel(K, fr.p(x, -length / 2, z + r), fr.p(x, length / 2, z + r), r=r, key=wood, lid=key)
            K("Iron").cylinder(0.08, 0.08, fr.p(x, length / 2, z + r * 0.5), fr.p(x, length / 2 + 0.5, z + r * 0.5),
                               segments=6)
    for x in (-w / 2, w / 2):
        for s in (-1, 1):
            fr.bx(T, x - 0.2, x + 0.2, s * (length / 2 - 0.25) - 0.2, s * (length / 2 - 0.25) + 0.2, 0.0,
                  0.3 + (levels - 1) * (2 * r + 0.55) + 0.05, bevel=0.04)


def counter(K, fr, w, d, h, body="Timber", top="LightWood", panel=None, trim=None):
    """A shop counter centred on fr (front facing +Y): plinth, panelled front, overhanging top."""
    B = K(body)
    fr.bx(B, -w / 2 + 0.15, w / 2 - 0.15, -d / 2 + 0.15, d / 2 - 0.15, 0.3, h - 0.3, bevel=0.05)
    fr.bx(K(trim or body), -w / 2 + 0.05, w / 2 - 0.05, -d / 2 + 0.05, d / 2 - 0.05, 0.0, 0.35, bevel=0.05)
    fr.bx(K(top), -w / 2 - 0.25, w / 2 + 0.25, -d / 2 - 0.1, d / 2 + 0.3, h - 0.32, h, bevel=0.08)
    n = max(2, round(w / 2.2))
    pw = (w - 0.6) / n
    for i in range(n):
        x = -w / 2 + 0.3 + pw * (i + 0.5)
        fr.bx(K(panel or body), x - pw / 2 + 0.18, x + pw / 2 - 0.18, d / 2 - 0.2, d / 2 + 0.02, 0.6, h - 0.65,
              bevel=0.06)
    if trim:
        fr.bx(K(trim), -w / 2 - 0.27, w / 2 + 0.27, -d / 2 - 0.12, d / 2 + 0.32, h - 0.36, h - 0.28)


def banner(K, fr, at, w=2.0, h=5.0, cloth="Royal", trim="Gold", rod_key="Iron", emblem=None, tails=True):
    """A cloth banner hanging from a rod (fr's XZ plane, front facing +Y); emblem(K, fr, centre) draws on it."""
    x, y, z = at
    out = [(-w / 2, 0.0), (w / 2, 0.0), (w / 2, -h)]
    if tails:
        out += [(w / 4, -h + w * 0.35), (0.0, -h), (-w / 4, -h + w * 0.35)]
    out += [(-w / 2, -h)]
    fr.plate(K(cloth), out, 0.1, at=(x, y, z))
    fr.plate(K(trim), [(-w / 2, -0.05), (w / 2, -0.05), (w / 2, -0.35), (-w / 2, -0.35)], 0.14, at=(x, y, z))
    fr.cyl(K(rod_key), 0.08, 0.08, (x - w / 2 - 0.35, y, z + 0.1), (x + w / 2 + 0.35, y, z + 0.1), seg=6)
    for s in (-1, 1):
        fr.ball(K(trim), 0.15, (x + s * (w / 2 + 0.4), y, z + 0.1), seg=8, rings=5)
    if emblem:
        emblem(K, fr, V(x, y + 0.08, z - h * 0.42))


def wainscot(K, hx, hy, z0, h, key="DarkWood", gaps=(), rail="Timber"):
    """Wooden panelling round the inside of the walls (inner half sizes hx, hy); gaps = (x0, x1) on the front wall."""
    P, R = K(key), K(rail)
    xs = [-hx]
    for a, b in sorted(gaps):
        xs += [a, b]
    xs.append(hx)
    runs = [(Fr((0, hy, 0), 180), -b, -a) for a, b in zip(xs[0::2], xs[1::2])]
    runs += [(Fr((0, -hy, 0), 0), -hx, hx), (Fr((-hx, 0, 0), -90), -hy, hy), (Fr((hx, 0, 0), 90), -hy, hy)]
    for fr, u0, u1 in runs:
        fr.bx(P, u0, u1, 0.0, 0.16, z0, z0 + h)
        fr.bx(R, u0, u1, 0.0, 0.3, z0 + h - 0.05, z0 + h + 0.25, bevel=0.05)
        fr.bx(R, u0, u1, 0.0, 0.26, z0, z0 + 0.45, bevel=0.04)
        n = max(1, int((u1 - u0) / 2.2))
        for i in range(n + 1):
            u = G.lerp(u0 + 0.12, u1 - 0.12, i / n)
            fr.bx(R, u - 0.12, u + 0.12, 0.05, 0.24, z0 + 0.45, z0 + h - 0.05)


def hip_cols(m, cx, cy, roof, slope):
    """Wedge colliders for the four faces of a hip_roof (roof = what hip_roof returned)."""
    ex, ey, d = roof["ex"], roof["ey"], roof["d_end"]
    z0 = roof["z_low"] + roof["thv"] * 0.5
    h = d * slope
    m.collider((2 * ex, d, h), (cx, cy + ey - d / 2, z0 + h / 2), shape="Wedge")
    m.collider((2 * ex, d, h), (cx, cy - ey + d / 2, z0 + h / 2), r=(0, 0, 180), shape="Wedge")
    m.collider((2 * ey, d, h), (cx + ex - d / 2, cy, z0 + h / 2), r=(0, 0, -90), shape="Wedge")
    m.collider((2 * ey, d, h), (cx - ex + d / 2, cy, z0 + h / 2), r=(0, 0, 90), shape="Wedge")


def sconce(K, fr, u, z, metal="Gold", light="Lights"):
    """A wall candle sconce (frame: the wall's inner face at y = 0, facing +Y)."""
    M = K(metal)
    fr.bx(M, u - 0.2, u + 0.2, 0.0, 0.12, z - 0.5, z + 0.3, bevel=0.03)
    fr.tube(M, [(u, 0.1, z - 0.3), (u, 0.45, z - 0.25), (u, 0.62, z + 0.05)], 0.06, seg=5)
    candle(K, fr.p(u, 0.65, z + 0.05), h=0.6, holder=metal, light=light)


# --------------------------------------------------------------------------------------------------------------------
# 1. The enchanter: a square limestone hall with a lantern tower over its star-map ceiling. The enchanting table
# stands under the lantern, wrapped in floating rings of runes.


def enchanting_shop():
    m = G.Model("EnchantingShop", "Building", meta={"Role": "Enchanter", "Tier": "CityInner", "Enterable": True})
    K = Kit(m,
            Violet=S((112, 62, 170), "Fabric"),
            VioletWood=S((80, 50, 124), "Wood"),
            Arcane=S((72, 60, 100), "Slate"),
            Ceiling=S((30, 34, 76), "SmoothPlastic"),
            Stars=S((255, 236, 184), "Neon"),
            Runes=S((190, 126, 255), "Neon", glow={"range": 28, "brightness": 2.0}),
            ShaftRunes=S((190, 126, 255), "Neon", glow={"range": 22, "brightness": 1.2}),
            Crystals=S((160, 110, 255), "Neon", glow={"range": 16, "brightness": 1.4}),
            CrystalsBlue=S((100, 190, 255), "Neon", glow={"range": 16, "brightness": 1.4}),
            GlassViolet=S((150, 112, 226), "Glass", transparency=0.4),
            DoorLamps=S((206, 160, 255), "Neon", glow={"range": 20, "brightness": 1.4}),
            Potions=S((90, 200, 255), "Neon"),
            PotionsB=S((232, 96, 210), "Neon"),
            PotionsC=S((130, 240, 150), "Neon"),
            Orb=S((196, 170, 255), "Glass", transparency=0.3))
    rng = random.Random(11)
    F = FLOOR
    hw = hd = 14.0
    t = 1.3
    ih = hw - t  # inner half size
    ceil = 16.0
    top = 17.6  # wall top
    fr = wall_frames(hw, hd, t)

    # ---- shell
    foundation(K, m, hw, hd, F)
    door = Opening("door", 0, 6.0, F, F + 8.2, leaf="VioletWood", straps="Gold")
    win = dict(glass="GlassViolet", bars="Iron")
    build_wall(K, m, fr["front"], -hw, hw, F, top, t,
               [door, Opening("arch", -8.6, 4.4, F + 2.2, F + 7.6, **win),
                Opening("arch", 8.6, 4.4, F + 2.2, F + 7.6, **win)])
    build_wall(K, m, fr["back"], -hw, hw, F, top, t, [Opening("round", 0, 3.6, F + 10.6, **win)])
    for side in ("left", "right"):
        build_wall(K, m, fr[side], -hd + t, hd - t, F, top, t,
                   [Opening("arch", -6.5, 3.2, F + 4.2, F + 9.6, jambs=False, stones=5, **win),
                    Opening("arch", 6.5, 3.2, F + 4.2, F + 9.6, jambs=False, stones=5, **win)])
    plinth_course(K, hw, hd, F, F + 0.9, gaps=[(-3.0, 3.0)])
    quoins(K, hw, hd, F + 0.9, top - 2.3, h=1.6)
    cornice(K, hw, hd, top - 0.9, h=0.9)
    steps(K, m, -5.0, 5.0, hd + 0.5, top=F, grow=0.4)
    # An arcane-stone frieze under the cornice, studded with gold stars, and pilasters on the plain walls.
    for side, (u0, u1) in (("front", (-hw, hw)), ("back", (-hw, hw)), ("left", (-hd, hd)), ("right", (-hd, hd))):
        f = fr[side]
        f.bx(K("Arcane"), u0 - 0.05, u1 + 0.05, t / 2 - 0.1, t / 2 + 0.12, top - 2.3, top - 0.95, bevel=0.05)
        for i in range(9):
            u = G.lerp(u0 + 2.2, u1 - 2.2, i / 8)
            f.plate(K("Gold"), star_outline(0.42, 0.17, 4, 90), 0.12, at=(u, t / 2 + 0.14, top - 1.62))
        pil = (-11.0, 11.0) if side == "back" else ((0.0,) if side in ("left", "right") else ())
        for u in pil:
            f.bx(K("Trim"), u - 0.75, u + 0.75, t / 2 - 0.1, t / 2 + 0.3, F + 0.9, top - 2.3, bevel=0.08)
            f.bx(K("Trim"), u - 0.95, u + 0.95, t / 2 - 0.1, t / 2 + 0.45, top - 3.1, top - 2.3, bevel=0.08)
            f.bx(K("Trim"), u - 0.95, u + 0.95, t / 2 - 0.1, t / 2 + 0.45, F + 0.9, F + 1.7, bevel=0.08)
    back_face = Fr((0, -hd, 0), 180)
    for s in (-1, 1):
        back_face.bx(K("Trim"), s * 5.5 - 2.0, s * 5.5 + 2.0, -0.1, 0.25, F + 4.0, F + 10.5, bevel=0.08)
        back_face.bx(K("Arcane"), s * 5.5 - 1.5, s * 5.5 + 1.5, -0.1, 0.3, F + 4.5, F + 10.0, bevel=0.05)
        back_face.plate(K("Gold"), crescent_outline(0.9), 0.12, at=(s * 5.5, 0.36, F + 7.6))

    # Crystal planters either side of the steps.
    for s in (-1, 1):
        W0.bx(K("Trim"), s * 6.6 - 1.1, s * 6.6 + 1.1, hd + 0.6, hd + 2.8, -0.5, 1.3, bevel=0.1)
        W0.bx(K("Arcane"), s * 6.6 - 0.9, s * 6.6 + 0.9, hd + 0.8, hd + 2.6, 1.0, 1.4)
        crystal_cluster(K, "Crystals" if s < 0 else "CrystalsBlue", (s * 6.6, hd + 1.7, 1.3), s=0.55, seed=4 + s)
        W0.cbx(m, s * 6.6 - 1.1, s * 6.6 + 1.1, hd + 0.6, hd + 2.8, -0.5, 2.6)

    face = Fr((0, hd, 0), 0)
    for s in (-1, 1):
        wall_lantern(K, face, s * 4.95, F + 5.6, iron="Iron")
        awning(K, face, s * 8.6 - 2.7, s * 8.6 + 2.7, F + 12.2, 2.4, 1.2, keys=("Violet", "Royal"), n=4)
    # A medallion over the door: an arcane stone disc with a violet star.
    face.lathe(K("Arcane"), [(0.0, 0.0), (1.25, 0.0), (1.25, 0.6), (1.05, 1.0), (0.0, 1.0)], (0, 0.0, F + 13.4),
               (0, 0.4, F + 13.4), seg=20)
    face.torus(K("Gold"), 1.2, 0.09, (0, 0.38, F + 13.4), r=(90, 0, 0), seg=20, sides=4)
    face.plate(K("Crystals"), star_outline(0.85, 0.36, 8, 90), 0.2, at=(0, 0.45, F + 13.4))

    def sign_board(K, sf):
        sf.plate(K("Royal"), circle_outline(1.75, 20, 0, -1.9), 0.3)
        sf.torus(K("Gold"), 1.75, 0.1, (0, 0, -1.9), r=(90, 0, 0), seg=20, sides=4)
        sf.plate(K("Gold"), [(x * 1.25 - 0.25, z * 1.25 - 1.9) for x, z in crescent_outline(1.0)], 0.5)
        for (x, z, r) in ((0.55, -1.25, 0.32), (0.8, -2.35, 0.22), (0.15, -2.65, 0.16)):
            sf.plate(K("Gold"), star_outline(r, r * 0.42, 5, 90), 0.46, at=(x, 0, z))
        sf.gem(K("Crystals"), 0.2, (0, 0, -3.85), facets=6, height=1.6)

    hanging_sign(K, face, -12.75, F + 12.4, arm=4.3, chain=0.6, board=sign_board)

    # ---- roof, lantern and spire
    slope = 0.95
    roof = hip_roof(K("Roof"), 0, 0, hw, hd, top, slope, over=1.8, th=0.8, rows=7, top=5.5, kick=0.4)
    hip_cols(m, 0, 0, roof, slope)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = V(sx * roof["ex"], sy * roof["ey"], roof["zt"](0) + 0.15)
            b = V(sx * (roof["ex"] - roof["d_end"]), sy * (roof["ey"] - roof["d_end"]), roof["z_top"] + 0.15)
            rod(K("RoofTrim"), a, b, 0.32, seg=6)
            K("Gold").ball(0.3, a + V(0, 0, 0.2), segments=8, rings=6)
    lw, lt = 5.5, 1.0
    lz0, lz1 = ceil, 35.0
    lf = wall_frames(lw, lw, lt)
    for side in ("front", "back", "left", "right"):
        u0, u1 = (-lw, lw) if side in ("front", "back") else (-lw + lt, lw - lt)
        build_wall(K, m, lf[side], u0, u1, lz0, lz1, lt, [Opening("arch", 0, 3.0, 27.4, 31.4, stones=5, jamb_step=9, **win)],
                   cols=False)
    quoins(K, lw, lw, 25.6, lz1 - 0.6, h=2.2, long=1.5, short=1.0)
    cornice(K, lw, lw, lz1 - 0.6, h=0.7, dentils=False)
    W0.cbx(m, -lw, lw, -lw, lw, roof["z_top"] - 2.0, lz1)
    spire = hip_roof(K("Roof"), 0, 0, lw, lw, lz1 + 0.1, 1.8, over=0.9, th=0.6, rows=6, lip=0.2)
    apex = spire["z_top"]
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = V(sx * lw, sy * lw, lz1 + 0.1)
            W0.bx(K("Trim"), c.x - 0.6, c.x + 0.6, c.y - 0.6, c.y + 0.6, c.z, c.z + 0.9, bevel=0.08)
            W0.lathe(K("Roof"), [(0.62, 0.0), (0.0, 2.4)], c + V(0, 0, 0.9), seg=4, roll=45)
            K("Gold").ball(0.2, c + V(0, 0, 3.45), segments=8, rings=6)
    W0.lathe(K("Gold"), [(0.0, 0.0), (0.55, 0.0), (0.3, 0.4), (0.45, 0.8), (0.16, 1.3), (0.14, 2.8), (0.0, 3.3)],
             (0, 0, apex - 0.4), seg=10)
    W0.torus(K("Gold"), 0.45, 0.07, (0, 0, apex + 1.0), seg=12, sides=4)
    moon = Fr((0, 0, apex + 3.8), 0)
    moon.plate(K("Gold"), crescent_outline(0.95), 0.24, r=(0, -90, 0))
    K("Crystals").gem(0.38, V(0, 0, apex + 5.4), facets=6, height=1.9)

    # ---- interior
    W0.bx(K("Floor"), -ih, ih, -ih, ih, F - 0.3, F + 0.01)
    wainscot(K, ih, ih, F, 3.0, key="DarkWood", gaps=[(-3.0, 3.0)])
    # Star-map ceiling round the lantern shaft.
    hole = lw - lt
    C = K("Ceiling")
    W0.bx(C, -ih, ih, hole, ih, ceil, ceil + 0.6)
    W0.bx(C, -ih, ih, -ih, -hole, ceil, ceil + 0.6)
    for s in (-1, 1):
        W0.bx(C, min(s * hole, s * ih), max(s * hole, s * ih), -hole, hole, ceil, ceil + 0.6)
    Gd = K("Gold")
    for s in (-1, 1):
        W0.bx(Gd, -ih, ih, min(s * (ih - 0.2), s * ih), max(s * (ih - 0.2), s * ih), ceil - 0.3, ceil)
        W0.bx(Gd, min(s * (ih - 0.2), s * ih), max(s * (ih - 0.2), s * ih), -ih, ih, ceil - 0.3, ceil)
        W0.bx(Gd, -hole - 0.3, hole + 0.3, s * hole - 0.15, s * hole + 0.15, ceil - 0.25, ceil)
        W0.bx(Gd, s * hole - 0.15, s * hole + 0.15, -hole - 0.3, hole + 0.3, ceil - 0.25, ceil)
    W0.torus(Gd, 7.2, 0.08, (0, 0, ceil - 0.06), seg=36, sides=4)
    W0.torus(Gd, 6.7, 0.05, (0, 0, ceil - 0.05), seg=36, sides=4)
    St = K("Stars")

    def free_spot(x, y):
        return max(abs(x), abs(y)) > hole + 0.8 and not (6.3 < math.hypot(x, y) < 7.6)

    n_stars = 0
    while n_stars < 46:
        x, y = rng.uniform(-ih + 0.6, ih - 0.6), rng.uniform(-ih + 0.6, ih - 0.6)
        if free_spot(x, y):
            St.gem(rng.uniform(0.08, 0.2), V(x, y, ceil - 0.08), facets=4, height=0.9)
            n_stars += 1
    for k in range(12):  # the zodiac's planets on the ring
        a = TAU * k / 12 + 0.1
        St.ball(0.22 if k % 3 else 0.32, V(math.cos(a) * 6.95, math.sin(a) * 6.95, ceil - 0.25), segments=8, rings=5)
    # Constellations: small groups of brighter stars joined by fine lines.
    for cx_, cy_ in ((-9.0, 9.0), (8.6, 9.2), (-9.2, -8.8), (9.0, -9.0), (0.0, 9.6), (-9.8, 0.5), (9.6, -0.5),
                     (0.5, -9.6)):
        pts = []
        a = rng.uniform(0, TAU)
        p = V(cx_, cy_, ceil - 0.06)
        for k in range(rng.randrange(4, 6)):
            pts.append(p.copy())
            St.gem(0.26 if k == 0 else 0.18, p, facets=4, height=0.9)
            a += rng.uniform(-1.3, 1.3)
            q = p + V(math.cos(a), math.sin(a), 0) * rng.uniform(1.0, 1.7)
            q.x = max(-ih + 0.6, min(ih - 0.6, q.x))
            q.y = max(-ih + 0.6, min(ih - 0.6, q.y))
            if not free_spot(q.x, q.y):
                break
            p = q
        for p0, p1 in zip(pts, pts[1:]):
            stroke(St, p0, p1, V(0, 0, 1), 0.05, 0.03)
    # The lantern shaft: its own dark ceiling with a rune circle, and a hanging armillary sphere.
    W0.bx(C, -hole, hole, -hole, hole, lz1 - 1.0, lz1 - 0.4)
    SR = K("ShaftRunes")
    W0.torus(SR, 3.3, 0.08, (0, 0, lz1 - 1.05), seg=32, sides=4)
    W0.torus(SR, 2.4, 0.06, (0, 0, lz1 - 1.05), seg=32, sides=4)
    for k in range(6):
        a0, a1 = TAU * k / 6, TAU * (k + 2) / 6
        stroke(SR, V(math.cos(a0) * 2.4, math.sin(a0) * 2.4, lz1 - 1.06),
               V(math.cos(a1) * 2.4, math.sin(a1) * 2.4, lz1 - 1.06), V(0, 0, 1), 0.08, 0.04)
    arm_z = 22.0
    rod(Gd, V(0, 0, arm_z + 2.0), V(0, 0, lz1 - 1.0), 0.06, seg=4)
    for i, rr in enumerate(((0, 0, 0), (90, 0, 0), (90, 0, 60), (30, 0, 0))):
        Gd.torus(1.9 - i * 0.12, 0.07, V(0, 0, arm_z), r=G.rot(*rr), segments=28, sides=4)
    rod(Gd, V(0, 0, arm_z - 2.2), V(0, 0, arm_z + 2.2), 0.05, seg=4)
    SR.ball(0.45, V(0, 0, arm_z), segments=10, rings=6)

    # Enchanting table under the lantern.
    tz = F + 2.85
    W0.lathe(K("Arcane"), [(0.0, 0.0), (1.9, 0.0), (1.9, 0.35), (1.6, 0.45), (1.6, 0.7), (1.1, 0.85), (0.75, 1.1),
                           (0.7, 2.0), (1.0, 2.25), (1.7, 2.45), (1.75, 2.85), (0.0, 2.85)], (0, 0, F), seg=8,
             roll=22.5)
    for z, r in ((F + 1.05, 0.8), (F + 2.0, 0.76), (F + 2.62, 1.76)):
        W0.torus(Gd, r, 0.07, (0, 0, z), seg=8, sides=4)
    Ru = K("Runes")
    for k in range(4):
        a = math.pi / 2 * k
        n_ = V(math.cos(a), math.sin(a), 0)
        tng = V(-math.sin(a), math.cos(a), 0)
        c = n_ * 0.67 + V(0, 0, F + 1.55)
        glyph(Ru, k, lambda u, v, c=c, tng=tng: c + tng * u + V(0, 0, v), n_, 0.55, width=0.06, depth=0.04)
    bk = Fr((0, 0, tz), 0)
    for s in (-1, 1):
        bk.box(K("BookA"), (1.0, 1.4, 0.1), (s * 0.5, 0, 0.12), r=(0, -s * 9, 0))
        bk.box(K("Paper"), (0.9, 1.25, 0.16), (s * 0.46, 0, 0.24), r=(0, -s * 9, 0))
    K("Crystals").gem(0.32, V(0, 0, F + 4.7), facets=6, height=1.9)
    ring1 = G.rot(7, 4, 0)
    rc = V(0, 0, F + 4.9)
    Ru.torus(3.0, 0.07, rc, r=ring1, segments=48, sides=4)
    R3 = ring1.to_3x3()
    for k in range(12):
        a = TAU * k / 12
        nrm = R3 @ V(math.cos(a), math.sin(a), 0)
        tng = R3 @ V(-math.sin(a), math.cos(a), 0)
        up = R3 @ V(0, 0, 1)
        c = rc + nrm * 3.0 + up * 0.5
        glyph(Ru, k, lambda u, v, c=c, tng=tng, up=up: c + tng * u + up * v, nrm, 0.6, width=0.07, depth=0.04)
    ring2 = G.rot(-9, -6, 25)
    rc2 = V(0, 0, F + 4.0)
    Ru.torus(2.35, 0.05, rc2, r=ring2, segments=40, sides=4)
    for k in range(10):
        a = TAU * k / 10 + 0.2
        p = rc2 + ring2.to_3x3() @ V(math.cos(a) * 2.35, math.sin(a) * 2.35, 0)
        Ru.gem(0.12, p, facets=4, height=1.6)
    # Magic circle on the floor round the table.
    for r in (3.6, 2.8):
        Ru.torus(r, 0.07, V(0, 0, F + 0.16), segments=48, sides=4)
    for k in range(2):
        pts = [V(math.cos(math.pi / 2 + TAU * (j / 3) + k * math.pi) * 2.8,
                 math.sin(math.pi / 2 + TAU * (j / 3) + k * math.pi) * 2.8, F + 0.16) for j in range(3)]
        for j in range(3):
            stroke(Ru, pts[j], pts[(j + 1) % 3], V(0, 0, 1), 0.09, 0.05)
    rug(K, Fr((0, 0, F)), 6.2, 0, "Royal", "Violet", round_=True)
    W0.torus(Gd, 5.2, 0.06, (0, 0, F + 0.12), seg=40, sides=4)
    W0.cbx(m, -1.9, 1.9, -1.9, 1.9, F, tz)

    # Counter at the back, with the enchanter behind it.
    cy = -7.0
    cf = Fr((0, cy, F), 0)
    counter(K, cf, 10.0, 2.2, 3.4, body="VioletWood", top="Arcane", panel="DarkWood", trim="Gold")
    W0.cbx(m, -5.25, 5.25, cy - 1.2, cy + 1.4, F, F + 3.4)
    ct = F + 3.4
    m.spot("Counter", (0, cy, ct))
    m.spot("Enchanter", (0, -9.4, F), 0)
    m.spot("Table", (0, 0, tz))
    # On the counter: a crystal ball, candles, books and a scroll.
    W0.lathe(Gd, [(0.0, 0.0), (0.55, 0.0), (0.5, 0.12), (0.22, 0.3), (0.3, 0.55), (0.42, 0.62), (0.0, 0.62)],
             (-3.0, cy, ct), seg=10)
    K("Orb").ball(0.62, V(-3.0, cy, ct + 1.15), segments=14, rings=10)
    K("Crystals").ico(0.28, V(-3.0, cy, ct + 1.15), subdivisions=1)
    for x in (-4.4, 4.4):
        candle(K, (x, cy - 0.2, ct), h=0.9)
    books(K, Fr((2.6, cy, ct), 90), -0.8, 0.6, 0.0, depth=0.9, rng=rng, hmax=1.0)
    W0.cyl(K("Paper"), 0.16, 0.16, (0.4, cy - 0.3, ct + 0.16), (1.5, cy + 0.2, ct + 0.16), seg=8)
    for x in (-6.5, 6.5):
        candelabra(K, (x, -6.0, F), h=5.6, arms=2)
        W0.cbx(m, x - 0.6, x + 0.6, -6.6, -5.4, F, F + 5.0)

    # Back wall: two bookcases and a violet tapestry under the round window.
    back = Fr((0, -ih, F), 0)
    for s in (-1, 1):
        bookcase(K, back.sub((s * 8.0, 0, 0)), 7.2, 9.5, d=1.4, levels=5, rng=rng)
        W0.cbx(m, s * 8.0 - 3.8, s * 8.0 + 3.8, -ih, -ih + 1.5, F, F + 9.9)
    back.plate(K("Violet"), [(-3.0, 0.0), (3.0, 0.0), (3.0, -6.2), (1.5, -7.0), (0.0, -6.2), (-1.5, -7.0),
                             (-3.0, -6.2)], 0.1, at=(0, 0.12, 9.6))
    back.cyl(Gd, 0.08, 0.08, (-3.4, 0.25, 9.7), (3.4, 0.25, 9.7), seg=6)
    back.torus(Gd, 1.8, 0.09, (0, 0.2, 5.6), r=(90, 0, 0), seg=24, sides=4)
    back.torus(Gd, 1.2, 0.06, (0, 0.2, 5.6), r=(90, 0, 0), seg=24, sides=4)
    back.plate(Gd, star_outline(1.0, 0.4, 6, 90), 0.08, at=(0, 0.2, 5.6))
    for s in (-1, 1):
        sconce(K, back, s * 3.8, 6.5)

    # Left wall: a tall bookcase between the windows, a low cabinet, a reading nook, crystals in the corner.
    left = Fr((-ih, 0, F), -90)
    bookcase(K, left, 7.0, 10.0, d=1.4, levels=5, rng=rng)
    W0.cbx(m, -ih, -ih + 1.5, -3.6, 3.6, F, F + 10.4)
    lc = left.sub((6.8, 0, 0))
    counter(K, lc.sub((0, 0.7, 0)), 5.4, 1.4, 3.0, body="DarkWood", top="Arcane")
    W0.cbx(m, -ih, -ih + 1.5, -9.6, -4.0, F, F + 3.0)
    for i, x in enumerate((-2.0, -1.2, -0.5, 0.3, 1.0)):
        bottle(K, ("Potions", "PotionsB", "PotionsC")[i % 3], lc.p(x, 0.7, 3.0), r=0.2, h=rng.uniform(0.7, 1.0),
               kind=i % 3)
    crystal_cluster(K, "Crystals", lc.p(1.9, 0.7, 3.0), s=0.45, seed=21, base="Arcane")
    nook = Fr((-9.6, 6.2, F), -90)
    chair(K, nook, key="DarkWood", seat="Violet", h=1.8, w=2.0, back=4.4)
    W0.cbx(m, -10.8, -8.4, 5.1, 7.3, F, F + 2.0)
    W0.lathe(K("DarkWood"), [(0.0, 0.0), (0.6, 0.0), (0.2, 0.1), (0.15, 0.85), (0.9, 0.92), (0.9, 1.0), (0.0, 1.0)],
             (-9.4, 9.0, F), (-9.4, 9.0, F + 2.6), seg=10)
    candle(K, (-9.2, 9.2, F + 2.6), h=0.7)
    books(K, Fr((-9.6, 8.6, F + 2.6), 0), -0.5, 0.2, 0.0, depth=0.8, rng=rng, hmax=0.8)
    crystal_cluster(K, "Crystals", (-10.6, 10.6, F), s=1.0, seed=7, base="Arcane")
    W0.cbx(m, -ih, -9.4, 9.4, ih, F, F + 3.2)

    # Right wall: potion shelves, a cabinet with blue crystals, and the telescope at the front window.
    right = Fr((ih, 0, F), 90)
    tops = shelves(K, right, 7.0, 9.0, d=1.3, levels=4, key="DarkWood")
    W0.cbx(m, ih - 1.4, ih, -3.7, 3.7, F, F + 9.3)
    keys = ("Potions", "PotionsB", "PotionsC", "Glass")
    for li, z in enumerate(tops):
        x = -3.1
        while x < 3.0:
            kind = rng.randrange(3)
            r = rng.uniform(0.17, 0.27)
            bottle(K, rng.choice(keys), right.p(x + r, 0.6, z), r=r, h=rng.uniform(0.6, 1.1), kind=kind)
            x += 2 * r + rng.uniform(0.15, 0.5)
    rc_ = right.sub((6.8, 0, 0))
    counter(K, rc_.sub((0, 0.7, 0)), 5.4, 1.4, 3.0, body="DarkWood", top="Arcane")
    W0.cbx(m, ih - 1.5, ih, -9.6, -4.0, F, F + 3.0)
    crystal_cluster(K, "CrystalsBlue", rc_.p(-0.6, 0.7, 3.0), s=0.6, seed=31, base="Arcane")
    crystal_cluster(K, "CrystalsBlue", (10.6, 10.6, F), s=1.0, seed=8, base="Arcane")
    W0.cbx(m, 9.4, ih, 9.4, ih, F, F + 3.2)
    tp = V(9.4, 6.4, F)
    for k in range(3):
        a = TAU * k / 3 + 0.4
        rod(K("DarkWood"), tp + V(math.cos(a) * 1.1, math.sin(a) * 1.1, 0), tp + V(0, 0, 4.0), 0.09, seg=5)
    K("Gold").ball(0.22, tp + V(0, 0, 4.0), segments=8, rings=6)
    tdir = V(0.75, 0.15, 0.65).normalized()
    t0 = tp + V(0, 0, 4.25) - tdir * 1.6
    K("Gold").lathe([(0.2, 0.0), (0.2, 0.1), (0.3, 0.12), (0.32, 0.55), (0.4, 0.6), (0.42, 0.98), (0.48, 1.0),
                     (0.0, 1.0)], t0, t0 + tdir * 4.2, segments=12)
    for f_ in (0.35, 0.62):
        K("DarkWood").torus(0.4, 0.06, t0 + tdir * 4.2 * f_, r=G.aim(tdir), segments=12, sides=4)
    W0.cbx(m, 8.3, 10.5, 5.3, 7.5, F, F + 4.5)

    # Window displays inside the front windows.
    for s in (-1, 1):
        dfr = Fr((s * 8.6, ih - 0.85, F), 180)
        dfr.bx(K("DarkWood"), -2.5, 2.5, -0.8, 0.8, 0.0, 2.1, bevel=0.06)
        dfr.bx(K("Violet"), -2.4, 2.4, -0.7, 0.7, 2.1, 2.2)
        W0.cbx(m, s * 8.6 - 2.5, s * 8.6 + 2.5, ih - 1.7, ih, F, F + 2.2)
        W0.lathe(Gd, [(0.0, 0.0), (0.4, 0.0), (0.18, 0.25), (0.3, 0.45), (0.0, 0.45)], dfr.p(0, 0, 2.2), seg=8)
        K("Orb").ball(0.48, dfr.p(0, 0, 3.05), segments=12, rings=8)
        K("CrystalsBlue" if s > 0 else "Crystals").ico(0.2, dfr.p(0, 0, 3.05), subdivisions=1)
        books(K, dfr.sub((-1.5, 0, 2.2)), -0.7, 0.5, 0.0, depth=0.9, rng=rng, hmax=1.0)
        for i, x in enumerate((1.2, 1.7, 2.1)):
            bottle(K, keys[(i + (s > 0)) % 3], dfr.p(x, 0.1, 2.2), r=0.2, h=0.8, kind=i % 3)

    # Sconces on the side walls, and star charts above the tall shelves.
    for fr_ in (left, right):
        for u in (-10.0, 10.0):
            sconce(K, fr_, u, 6.2)
        fr_.bx(K("DarkWood"), -3.4, 3.4, 0.0, 0.2, 10.6, 14.2, bevel=0.05)
        fr_.bx(K("Paper"), -3.1, 3.1, 0.15, 0.3, 10.9, 13.9)
        fr_.torus(Gd, 1.35, 0.06, (0, 0.34, 12.4), r=(90, 0, 0), seg=24, sides=4)
        fr_.torus(Gd, 0.8, 0.05, (0, 0.34, 12.4), r=(90, 0, 0), seg=20, sides=4)
        for k in range(9):
            a = rng.uniform(0, TAU)
            rr = rng.uniform(0.3, 1.6)
            fr_.gem(K("BookB"), 0.1, (math.cos(a) * rr * 1.5, 0.36, 12.4 + math.sin(a) * rr * 0.8), facets=4,
                    height=1.0)
        stroke(Gd, fr_.p(-2.6, 0.36, 11.3), fr_.p(2.6, 0.36, 13.5), fr_.d(0, 1, 0), 0.05, 0.04)

    # Floating candles drifting over the room.
    for k in range(16):
        while True:
            x, y = rng.uniform(-ih + 2.5, ih - 2.5), rng.uniform(-ih + 2.5, ih - 3.5)
            if max(abs(x), abs(y)) > hole + 1.5:
                break
        z = rng.uniform(F + 8.5, F + 12.0)
        K("Wax").cylinder(0.14, 0.13, V(x, y, z), V(x, y, z + rng.uniform(0.6, 1.1)), segments=8)
        K("Lights").gem(0.1, V(x, y, z + 1.3), facets=4, height=2.2)

    # Pedestals with enchanted items floating over them, either side of the rune circle.
    for s, (key, kind) in ((-1, ("Crystals", "sword")), (1, ("CrystalsBlue", "amulet"))):
        px, py = s * 7.6, 1.5
        W0.lathe(K("Arcane"), [(0.0, 0.0), (1.0, 0.0), (1.0, 0.3), (0.75, 0.45), (0.5, 0.6), (0.45, 2.3), (0.7, 2.45),
                               (0.85, 2.75), (0.0, 2.75)], (px, py, F), seg=8, roll=22.5)
        W0.torus(Gd, 0.86, 0.06, (px, py, F + 2.6), seg=8, sides=4)
        W0.cbx(m, px - 1.0, px + 1.0, py - 1.0, py + 1.0, F, F + 2.75)
        K(key).torus(1.05, 0.05, V(px, py, F + 3.3), segments=24, sides=4)
        if kind == "sword":
            sword(K, (px, py, F + 3.4), (0, 0, 1), length=3.4, blade=key, hilt="Gold", width=0.28)
        else:
            K("Gold").torus(0.55, 0.07, V(px, py, F + 4.7), r=G.rot(90, 0, 0), segments=16, sides=5)
            K(key).gem(0.32, V(px, py, F + 4.1), r=G.rot(90, 0, 0), facets=6, height=1.2)
            for k in range(5):
                a = math.radians(-90 + 36 * (k - 2))
                K("Gold").ball(0.1, V(px + math.cos(a) * 0.55, py, F + 4.7 + math.sin(a) * 0.55), segments=6, rings=4)

    # A globe and stacks of books by the shelves, and a chest of scrolls.
    gp = V(-6.2, -3.4, F)
    W0.lathe(K("DarkWood"), [(0.0, 0.0), (0.8, 0.0), (0.3, 0.15), (0.15, 0.7), (0.3, 1.0), (0.0, 1.0)], gp,
             gp + V(0, 0, 2.2), seg=8)
    K("BookB").ball(0.95, gp + V(0, 0, 3.15), segments=14, rings=10)
    for k in range(5):
        a = rng.uniform(0, TAU)
        K("BookC").ball((0.4, 0.3, 0.2), gp + V(0, 0, 3.15) + V(math.cos(a), math.sin(a), rng.uniform(-0.5, 0.5))
                        .normalized() * 0.83, segments=8, rings=5)
    Gd.torus(1.1, 0.06, gp + V(0, 0, 3.15), r=G.rot(90, 20, 0), segments=24, sides=4)
    W0.cbx(m, gp.x - 0.9, gp.x + 0.9, gp.y - 0.9, gp.y + 0.9, F, F + 4.0)
    for (bx_, by_, n, rz) in ((-9.8, -2.2, 6, 10), (9.7, 4.6, 5, -15), (5.6, -10.0, 4, 30), (-5.2, -10.0, 7, -5)):
        z = F
        for i in range(n):
            w_, d_ = rng.uniform(0.9, 1.2), rng.uniform(1.2, 1.5)
            Fr((bx_, by_, z), rz + rng.uniform(-14, 14)).bx(K(rng.choice(("BookA", "BookB", "BookC", "BookD"))),
                                                            -d_ / 2, d_ / 2, -w_ / 2, w_ / 2, 0.0, 0.28)
            z += 0.29
    chest = Fr((-5.2, 8.4, F), 200)
    chest.bx(K("VioletWood"), -1.3, 1.3, -0.8, 0.8, 0.0, 1.5, bevel=0.06)
    chest.cyl(K("VioletWood"), 0.8, 0.8, (-1.3, 0, 1.5), (1.3, 0, 1.5), seg=12)
    for x in (-1.0, 0.0, 1.0):
        chest.bx(Gd, x - 0.12, x + 0.12, -0.85, 0.85, 0.0, 1.55)
    chest.bx(Gd, -0.25, 0.25, 0.8, 0.92, 0.9, 1.45)
    for k in range(3):
        W0.cyl(K("Paper"), 0.18, 0.18, chest.p(-0.9 + 0.8 * k, -0.2, 2.35), chest.p(-0.6 + 0.8 * k, 0.6, 2.6), seg=8)
    W0.cbx(m, -6.5, -3.9, 7.4, 9.4, F, F + 2.3)
    return m





# --------------------------------------------------------------------------------------------------------------------
# More furniture: smithing gear, timber framing and shop goods


def anvil(K, at, rz=0.0, metal="Iron", stump="Timber"):
    """An anvil on a tree stump (the horn points along local +X)."""
    f = Fr(at, rz)
    f.lathe(K(stump), [(0.0, 0.0), (1.15, 0.0), (1.0, 0.12), (0.92, 0.5), (0.9, 1.6), (0.95, 1.75), (0.0, 1.75)],
            (0, 0, 0), seg=10)
    M = K(metal)
    f.bx(M, -0.9, 0.9, -0.65, 0.65, 1.75, 2.05, bevel=0.06)
    f.bx(M, -0.55, 0.55, -0.38, 0.38, 2.05, 2.6, bevel=0.05)
    f.bx(M, -1.25, 1.05, -0.55, 0.55, 2.6, 3.15, bevel=0.07)
    f.lathe(M, [(0.5, 0.0), (0.36, 0.45), (0.0, 1.0)], (1.05, 0, 2.95), (2.25, 0, 3.05), seg=8)
    f.bx(M, -1.65, -1.25, -0.3, 0.3, 2.8, 3.15, bevel=0.04)


def truss(K, fr, half, z_tie, slope, z_wall, key="Timber", th=0.8):
    """A king-post roof truss across fr's X (from -half to half): tie beam, king post, principal rafters, struts.
    The rafters follow the underside of a gable roof with that slope whose slope meets the walls at z_wall."""
    T = K(key)
    fr.bx(T, -half, half, -0.45, 0.45, z_tie - 0.9, z_tie, bevel=0.08)
    z_ridge = z_wall + half * slope - 0.1
    fr.bx(T, -0.4, 0.4, -0.4, 0.4, z_tie, z_ridge, bevel=0.06)
    for s in (-1, 1):
        stroke(T, fr.p(s * half, 0, z_wall - 0.3), fr.p(0, 0, z_ridge), fr.d(0, 1, 0), 0.8, 0.7, bevel=0.06)
        zs_ = z_wall + half * 0.5 * slope - 0.6
        stroke(T, fr.p(0, 0, z_tie + 0.6), fr.p(s * half * 0.5, 0, zs_), fr.d(0, 1, 0), 0.5, 0.5, bevel=0.04)
        # Curved-looking knee brace from the wall post to the tie beam.
        stroke(T, fr.p(s * (half - 0.2), 0, z_tie - 3.0), fr.p(s * (half - 2.4), 0, z_tie - 0.8), fr.d(0, 1, 0),
               0.5, 0.5, bevel=0.04)
    for s in (-1, 1):
        fr.bx(K("Iron"), s * 0.4 - 0.05, s * 0.4 + 0.05, -0.5, 0.5, z_tie + 0.1, z_tie + 0.5)


def hammer(K, base, direction, length=2.2, head="Iron", haft="Timber", side=(1, 0, 0)):
    d = V(direction).normalized()
    p = V(base)
    K(haft).cylinder(0.08, 0.1, p, p + d * length, segments=6)
    sd = V(side).normalized()
    K(head).box((0.9, 0.38, 0.38), p + d * (length - 0.15), r=frame_to(sd, d))


def tongs(K, base, direction, length=2.6, metal="Iron", side=(1, 0, 0)):
    d = V(direction).normalized()
    sd = V(side).normalized()
    p = V(base)
    for s in (-1, 1):
        K(metal).tube([p + sd * 0.08 * s, p + d * length * 0.55 + sd * 0.1 * s, p + d * length + sd * 0.28 * s], 0.05,
                      segments=4)


def weapon_rack(K, fr, w, h=5.5, rng=None, kinds=("sword", "axe", "spear", "sword")):
    """A wall rack (back on fr's y = 0, facing +Y) with weapons stood in it."""
    rng = rng or random.Random(5)
    T = K("Timber")
    for x in (-w / 2, w / 2):
        fr.bx(T, x - 0.2, x + 0.2, 0.0, 0.8, 0.0, h, bevel=0.05)
    for z, dy in ((0.5, 0.9), (h * 0.62, 0.7)):
        fr.bx(T, -w / 2, w / 2, 0.0, dy, z - 0.2, z + 0.2, bevel=0.05)
    fr.bx(T, -w / 2 - 0.2, w / 2 + 0.2, -0.05, 0.9, h, h + 0.3, bevel=0.05)
    n = max(2, int(w / 0.9))
    for i in range(n):
        x = -w / 2 + 0.6 + (w - 1.2) * i / max(n - 1, 1)
        kind = kinds[i % len(kinds)]
        base = fr.p(x, 0.55, 0.62)
        if kind == "sword":
            sword(K, base, fr.d(0, -0.05, 1), length=rng.uniform(3.6, 4.6), blade="Steel", hilt="Gold"
                  if rng.random() < 0.3 else "Iron", side=fr.d(0, 1, 0))
        elif kind == "axe":
            axe(K, base, fr.d(0, -0.05, 1), length=rng.uniform(3.4, 4.2), head="Steel", haft="Timber")
        else:
            K("Timber").cylinder(0.08, 0.08, base, base + fr.d(0, -0.05, 1) * (h + 0.4), segments=6)
            K("Steel").lathe([(0.0, 0.0), (0.18, 0.1), (0.24, 0.35), (0.0, 1.0)], base + fr.d(0, -0.05, 1) * (h + 0.4),
                             base + fr.d(0, -0.05, 1) * (h + 1.4), segments=4)


def goods(K, fr, u0, u1, z, depth, rng, kinds, height=1.6):
    """Fills a shelf (along fr's X, front facing +Y) with a random mix of goods. kinds: list of
    (kind, colour key) with kind in jar, pot, box, bottle, cheese, bread, cloth, basket, books, candles."""
    u = u0
    while u < u1 - 0.3:
        kind, key = rng.choice(kinds)
        if kind == "jar":
            r = rng.uniform(0.25, 0.38)
            bottle(K, key, fr.p(u + r, 0, z), r=r, h=rng.uniform(0.6, 1.0) * min(height, 1.4), kind=2,
                   cork="LightWood" if rng.random() < 0.5 else None, seg=8)
            u += 2 * r + 0.12
        elif kind == "pot":
            r = rng.uniform(0.3, 0.42)
            K(key).lathe([(0.0, 0.0), (r * 0.7, 0.0), (r, 0.3), (r * 0.9, 0.8), (r * 0.6, 0.95), (r * 0.7, 1.0),
                          (0.0, 1.0)], fr.p(u + r, 0, z), fr.p(u + r, 0, z + r * 2.0), segments=8)
            u += 2 * r + 0.15
        elif kind == "box":
            w_ = rng.uniform(0.6, 1.0)
            h_ = min(rng.uniform(0.5, 0.9), height)
            fr.bx(K(key), u, u + w_, -depth / 2 + 0.1, depth / 2 - 0.1, z, z + h_, bevel=0.05)
            if rng.random() < 0.5:
                fr.bx(K("Rope"), u + w_ / 2 - 0.06, u + w_ / 2 + 0.06, -depth / 2 + 0.05, depth / 2 - 0.05, z,
                      z + h_ + 0.03)
            u += w_ + 0.1
        elif kind == "bottle":
            for _ in range(rng.randrange(2, 4)):
                r = rng.uniform(0.15, 0.2)
                bottle(K, key, fr.p(u + r, rng.uniform(-0.2, 0.2), z), r=r, h=rng.uniform(0.8, 1.1), kind=0, seg=6)
                u += 2 * r + 0.08
        elif kind == "cheese":
            for i in range(rng.randrange(1, 3)):
                fr.cyl(K(key), 0.5, 0.5, (u + 0.5, 0, z + i * 0.38), (u + 0.5, 0, z + i * 0.38 + 0.36), seg=10)
            u += 1.1
        elif kind == "bread":
            for i in range(2):
                fr.ball(K(key), (0.42, 0.22, 0.2), (u + 0.45, -0.16 + i * 0.32, z + 0.18), seg=6, rings=4)
            u += 1.0
        elif kind == "cloth":
            for i in range(rng.randrange(1, 3)):
                fr.cyl(K(rng.choice(key) if isinstance(key, tuple) else key), 0.32, 0.32,
                       (u + 0.35, -depth / 2 + 0.1, z + 0.32 + i * 0.62), (u + 0.35, depth / 2 - 0.1, z + 0.32 + i * 0.62),
                       seg=10)
            u += 0.8
        elif kind == "basket":
            r = 0.55
            K("LightWood").lathe([(0.0, 0.0), (r * 0.75, 0.0), (r, 0.9), (r * 1.05, 1.0), (r * 0.95, 1.0),
                                  (0.0, 0.9)], fr.p(u + r, 0, z), fr.p(u + r, 0, z + 0.55), segments=8)
            K(key).ball((0.45, 0.45, 0.16), fr.p(u + r, 0, z + 0.5), segments=8, rings=4)
            for k in range(3):
                a = TAU * k / 3 + 0.5
                K(key).ball(0.2, fr.p(u + r + math.cos(a) * 0.22, math.sin(a) * 0.22, z + 0.68), segments=6, rings=4)
            u += 2 * r + 0.12
        elif kind == "books":
            n = rng.randrange(3, 7)
            books(K, fr, u, u + n * 0.3, z, depth=min(depth - 0.2, 1.0), rng=rng, hmax=min(height, 1.3))
            u += n * 0.3 + 0.1
        elif kind == "candles":
            for i in range(rng.randrange(3, 6)):
                fr.cyl(K("Wax"), 0.1, 0.1, (u + 0.15, -0.3 + (i % 2) * 0.3, z), (u + 0.15, -0.3 + (i % 2) * 0.3, z + 0.9),
                       seg=6)
                u += 0.22
            u += 0.15
        else:
            u += 0.5


def brazier(K, at, h=3.4, fire="Fire", flames="Flames", iron="Iron"):
    x, y, z = at
    I = K(iron)
    for k in range(3):
        a = TAU * k / 3 + 0.5
        I.tube([V(x + math.cos(a) * 0.9, y + math.sin(a) * 0.9, z), V(x + math.cos(a) * 0.55, y + math.sin(a) * 0.55,
                                                                       z + h * 0.5),
                V(x + math.cos(a) * 0.75, y + math.sin(a) * 0.75, z + h - 0.5)], 0.08, segments=5)
    I.torus(0.6, 0.06, V(x, y, z + h * 0.45), segments=12, sides=4)
    I.lathe([(0.0, 0.0), (0.4, 0.0), (1.0, 0.6), (1.1, 0.9), (0.95, 0.9), (0.0, 0.5)], V(x, y, z + h - 0.8), None,
            segments=12)
    F_ = K(fire)
    for k in range(5):
        a = TAU * k / 5
        F_.ico(0.32, V(x + math.cos(a) * 0.45, y + math.sin(a) * 0.45, z + h - 0.15), subdivisions=1)
    K(flames).horn(V(x, y, z + h - 0.1), (0, 0, 1), 1.5, 0.55, curve=(0.1, 0, 0), segments=6, steps=4)
    for k in range(4):
        a = TAU * k / 4 + 0.4
        K(flames).horn(V(x + math.cos(a) * 0.45, y + math.sin(a) * 0.45, z + h - 0.15), (0, 0, 1), 0.8, 0.25,
                       curve=(-math.cos(a) * 0.15, -math.sin(a) * 0.15, 0), segments=5, steps=3)


def forge(K, m, fr, w, d, fire, flue_top, hood_z=6.5, flue=(2.8, 2.6)):
    """A brick forge hearth with its back on fr's y = 0 (facing +Y), glowing coals, flames, a hood and a flue that
    rises to flue_top (z, from fr's origin)."""
    B = K("Brick")
    fr.bx(B, -w / 2, w / 2, 0.0, d, 0.0, 2.6, bevel=0.1)
    fr.bx(K("Trim"), -w / 2 - 0.15, w / 2 + 0.15, -0.05, d + 0.2, 2.6, 3.2, bevel=0.08)
    # The fire pit on top (a ring of trim with coals in it) and an arched ash hole in front.
    Fi = K(fire)
    rng = random.Random(int(w * 10 + d))
    for i in range(9):
        Fi.ico(rng.uniform(0.35, 0.55), fr.p(rng.uniform(-w / 2 + 1.0, w / 2 - 1.0), rng.uniform(0.9, d - 0.8), 3.25),
               subdivisions=1)
    fr.bx(Fi, -w / 2 + 1.4, w / 2 - 1.4, d - 0.05, d + 0.02, 0.4, 1.5)
    fr.bx(K("Iron"), -w / 2 + 1.2, w / 2 - 1.2, d, d + 0.12, 1.5, 1.7)
    for k in range(4):
        x = G.lerp(-w / 2 + 1.5, w / 2 - 1.5, k / 3)
        fr.bx(K("Iron"), x - 0.06, x + 0.06, d, d + 0.12, 0.4, 1.5)
    Fl = K("Flames")
    for k in range(4):
        x = G.lerp(-w / 2 + 1.3, w / 2 - 1.3, k / 3)
        Fl.horn(fr.p(x, d * 0.5, 3.3), (0, 0, 1), rng.uniform(0.9, 1.5), 0.32, curve=(rng.uniform(-0.2, 0.2), 0, 0.1),
                segments=5, steps=3)
    # Hood narrowing into the flue.
    fw, fd = flue
    B.loft([[fr.p(x, y, hood_z) for x, y in ((w / 2, 0.0), (w / 2, d + 0.3), (-w / 2, d + 0.3), (-w / 2, 0.0))],
            [fr.p(x, y, hood_z + 0.5) for x, y in ((w / 2, 0.0), (w / 2, d + 0.3), (-w / 2, d + 0.3), (-w / 2, 0.0))],
            [fr.p(x, y, hood_z + 3.4) for x, y in ((fw / 2, 0.0), (fw / 2, fd), (-fw / 2, fd), (-fw / 2, 0.0))]])
    fr.bx(K("Trim"), -w / 2 - 0.2, w / 2 + 0.2, -0.05, d + 0.55, hood_z - 0.3, hood_z + 0.1, bevel=0.06)
    fr.bx(B, -fw / 2, fw / 2, 0.0, fd, hood_z + 3.2, flue_top, bevel=0.08)
    fr.bx(K("Trim"), -fw / 2 - 0.3, fw / 2 + 0.3, -0.3, fd + 0.3, flue_top - 0.8, flue_top - 0.4, bevel=0.06)
    fr.bx(K("Trim"), -fw / 2 - 0.15, fw / 2 + 0.15, -0.15, fd + 0.15, flue_top, flue_top + 0.3, bevel=0.06)
    fr.cbx(m, -w / 2, w / 2, 0.0, d + 0.2, 0.0, 3.4)
    fr.cbx(m, -fw / 2, fw / 2, 0.0, fd, hood_z, flue_top)


def bellows(K, at, rz=0.0):
    f = Fr(at, rz)
    f.bx(K("Timber"), -1.6, 1.6, -0.9, 0.9, 0.0, 1.2, bevel=0.06)
    for z in (1.3, 2.4):
        f.plate(K("DarkWood"), [(-1.5, -0.9), (1.0, -0.9), (1.9, -0.15), (1.9, 0.15), (1.0, 0.9), (-1.5, 0.9)], 0.18,
                at=(0, 0, z), r=(-90, 0, 0))
    f.ball(K("Leather"), (1.6, 0.85, 0.5), (-0.1, 0, 1.85), seg=12, rings=6)
    f.lathe(K("Iron"), [(0.25, 0.0), (0.1, 1.0)], (1.9, 0, 1.85), (3.1, 0, 1.6), seg=6)
    f.cyl(K("Timber"), 0.1, 0.1, (-1.5, 0, 2.5), (-3.4, 0, 3.6), seg=6)


def grindstone(K, m, at, rz=0.0):
    f = Fr(at, rz)
    T = K("Timber")
    for x in (-0.9, 0.9):
        f.bx(T, x - 0.2, x + 0.2, -1.6, 1.6, 0.0, 0.35, bevel=0.04)
        f.bx(T, x - 0.18, x + 0.18, -0.2, 0.2, 0.0, 3.0, bevel=0.04)
        stroke(T, f.p(x, -1.4, 0.3), f.p(x, -0.1, 2.4), f.d(1, 0, 0), 0.3, 0.3)
        stroke(T, f.p(x, 1.4, 0.3), f.p(x, 0.1, 2.4), f.d(1, 0, 0), 0.3, 0.3)
    f.cyl(K("Grindstone"), 1.5, 1.5, (-0.35, 0, 3.0), (0.35, 0, 3.0), seg=16)
    f.cyl(K("Iron"), 0.12, 0.12, (-1.3, 0, 3.0), (1.6, 0, 3.0), seg=6)
    f.bx(K("Iron"), 1.5, 1.65, -0.1, 0.1, 2.3, 3.05)
    f.cyl(K("Timber"), 0.1, 0.1, (1.58, 0, 2.35), (2.1, 0, 2.35), seg=6)
    # A trough of water under the wheel.
    f.bx(T, -0.7, 0.7, -1.2, 1.2, 0.35, 1.3, bevel=0.04)
    f.bx(K("Water"), -0.55, 0.55, -1.05, 1.05, 1.0, 1.25)
    f.cbx(m, -1.1, 1.1, -1.7, 1.7, 0.0, 4.5)


def hanging_basket(K, at, ceil, key="Apples"):
    x, y, z = at
    rod(K("Rope"), V(x, y, z + 0.5), V(x, y, ceil), 0.04, seg=4)
    K("LightWood").lathe([(0.0, 0.0), (0.4, 0.0), (0.7, 0.55), (0.75, 0.6), (0.68, 0.6), (0.0, 0.45)], V(x, y, z),
                         None, segments=10)
    for k in range(4):
        a = TAU * k / 4
        rod(K("Rope"), V(x + math.cos(a) * 0.7, y + math.sin(a) * 0.7, z + 0.6), V(x, y, z + 1.5), 0.03, seg=4)
    for k in range(4):
        a = TAU * k / 4 + 0.6
        K(key).ball(0.22, V(x + math.cos(a) * 0.3, y + math.sin(a) * 0.3, z + 0.65), segments=6, rings=4)


def hanging_lantern(K, at, ceil, light="Lights", iron="Iron", size=1.0):
    x, y, z = at
    s = size
    I = K(iron)
    rod(I, V(x, y, z + 0.75 * s), V(x, y, ceil), 0.04, seg=4)
    I.lathe([(0.0, 0.0), (0.42 * s, 0.0), (0.42 * s, 0.07 * s), (0.1 * s, 0.4 * s), (0.0, 0.5 * s)],
            V(x, y, z + 0.38 * s), None, segments=6)
    I.lathe([(0.0, 0.0), (0.3 * s, 0.0), (0.36 * s, 0.1 * s), (0.0, 0.12 * s)], V(x, y, z - 0.5 * s), None,
            segments=6)
    for k in range(3):
        a = TAU * k / 3
        I.cylinder(0.035, 0.035, V(x + math.cos(a) * 0.3 * s, y + math.sin(a) * 0.3 * s, z - 0.4 * s),
                   V(x + math.cos(a) * 0.3 * s, y + math.sin(a) * 0.3 * s, z + 0.4 * s), segments=4)
    K(light).lathe([(0.0, 0.0), (0.27 * s, 0.0), (0.27 * s, 0.8 * s), (0.0, 0.8 * s)], V(x, y, z - 0.4 * s), None,
                   segments=6)


def timber_frame(K, fr, x0, x1, z0, z1, posts, braces=True, rails=(), key="Timber", out=0.0, w=0.5, d=0.3):
    """Half-timbering on a wall face (fr: X along the face, +Y out): posts at the given x, a sill and head beam,
    rails at the given heights, and diagonal braces between the outer posts."""
    T = K(key)
    fr.bx(T, x0, x1, out - 0.05, out + d, z0, z0 + w, bevel=0.05)
    fr.bx(T, x0, x1, out - 0.05, out + d, z1 - w, z1, bevel=0.05)
    for x in posts:
        fr.bx(T, x - w / 2, x + w / 2, out - 0.05, out + d, z0 + w, z1 - w, bevel=0.05)
    for z in rails:
        xs = sorted(posts)
        for a, b in zip(xs, xs[1:]):
            fr.bx(T, a + w / 2, b - w / 2, out - 0.05, out + d * 0.9, z - w / 2, z + w / 2)
    if braces:
        xs = sorted(posts)
        for a, b in ((xs[0], xs[1]), (xs[-1], xs[-2])):
            stroke(T, fr.p(a, out + d / 2, z0 + w), fr.p(b, out + d / 2, z1 - w), fr.d(0, 1, 0), w * 0.9, d * 0.9,
                   bevel=0.04)


# --------------------------------------------------------------------------------------------------------------------
# 2. The grand blacksmith: a forge hall with a wide open front under a timber gable, three forges with glowing
# hearths and chimneys, racks of weapons and armour, and the smith's counter by the door.


def grand_blacksmith():
    m = G.Model("GrandBlacksmith", "Building", meta={"Role": "Smith", "Tier": "CityInner", "Enterable": True})
    K = Kit(m,
            Brick=S((136, 70, 52), "Brick"),
            Flags=S((128, 122, 116), "Slate"),
            FlagsDark=S((104, 98, 94), "Slate"),
            Fire1=S((255, 110, 30), "Neon", glow={"range": 24, "brightness": 2.4}),
            Fire2=S((255, 110, 30), "Neon", glow={"range": 22, "brightness": 2.2}),
            Fire3=S((255, 110, 30), "Neon", glow={"range": 22, "brightness": 2.2}),
            Fire=S((255, 110, 30), "Neon", glow={"range": 16, "brightness": 1.8}),
            Flames=S((255, 196, 70), "Neon"),
            Water=S((70, 140, 190), "Glass", transparency=0.3),
            Grindstone=S((168, 160, 150), "Sandstone"),
            Leather=S((120, 76, 46), "Leather"),
            Coal=S((34, 32, 36), "Slate"),
            Ingot=S((214, 220, 230), "Metal"))
    rng = random.Random(21)
    F = FLOOR
    hw, hd, t = 18.0, 16.0, 1.6
    ix, iy = hw - t, hd - t
    zw = F + 13.0  # eaves
    slope = 0.66
    fr = wall_frames(hw, hd, t)

    # ---- shell: limestone walls, a wide open front, timber gables, red tile roof
    foundation(K, m, hw, hd, F)
    big = Opening("doorrect", 0, 16.0, F, F + 10.4, leaves=False)
    wkw = dict(trim="Timber", keystone=False, shutters="DarkWood", shutter_trim="Timber", bars="Timber", frame_w=0.45)
    build_wall(K, m, fr["front"], -hw, hw, F, zw, t, [big])
    build_wall(K, m, fr["back"], -hw, hw, F, zw, t, [Opening("rect", u, 3.2, F + 5.0, F + 9.8, **wkw)
                                                      for u in (-10.5, 10.5)])
    build_wall(K, m, fr["left"], -iy, iy, F, zw, t, [Opening("rect", u, 3.2, F + 5.0, F + 9.8, **wkw)
                                                      for u in (6.0, -12.0)])
    build_wall(K, m, fr["right"], -iy, iy, F, zw, t, [Opening("rect", u, 3.2, F + 5.0, F + 9.8, **wkw)
                                                       for u in (-6.0, 12.0)])
    plinth_course(K, hw, hd, F, F + 1.0, gaps=[(-8.0, 8.0)])
    quoins(K, hw, hd, F + 1.0, zw - 0.4, h=1.7, long=2.6, short=1.5)
    for side in ("left", "right"):
        f = fr[side]
        f.bx(K("Trim"), -hd, hd, t / 2 - 0.1, t / 2 + 0.35, zw - 0.9, zw, bevel=0.07)
    steps(K, m, -9.0, 9.0, hd + 0.5, top=F, grow=0.0, run=1.3)
    # The wide opening: heavy timber posts and lintel with knee braces, sliding barn doors on an iron rail.
    face = Fr((0, hd, 0), 0)
    T = K("Timber")
    for s in (-1, 1):
        face.bx(T, s * 8.0 - 0.6, s * 8.0 + 0.6, -t - 0.1, 0.45, F, F + 10.4, bevel=0.1)
        stroke(T, face.p(s * 7.4, 0.2, F + 7.6), face.p(s * 5.2, 0.2, F + 9.9), V(0, 1, 0), 0.6, 0.6, bevel=0.06)
    face.bx(T, -9.2, 9.2, -t - 0.1, 0.55, F + 10.4, F + 11.8, bevel=0.12)
    for x in (-8.6, -4.3, 0.0, 4.3, 8.6):
        face.cyl(K("Iron"), 0.18, 0.18, (x, 0.5, F + 11.1), (x, 0.7, F + 11.1), seg=8)
    I = K("Iron")
    face.bx(I, -16.8, 16.8, 0.2, 0.42, F + 10.55, F + 10.8)
    for s in (-1, 1):
        x0, x1 = s * 9.0, s * 16.4
        a, b = min(x0, x1), max(x0, x1)
        face.bx(K("DarkWood"), a, b, 0.45, 0.8, F + 0.2, F + 10.3, bevel=0.06)
        for k in range(1, 7):
            x = G.lerp(a, b, k / 7)
            face.bx(T, x - 0.06, x + 0.06, 0.75, 0.86, F + 0.4, F + 10.1)
        for z in (F + 1.2, F + 9.3):
            face.bx(T, a + 0.2, b - 0.2, 0.75, 1.0, z - 0.3, z + 0.3, bevel=0.04)
        stroke(T, face.p(a + 0.5, 0.88, F + 1.5), face.p(b - 0.5, 0.88, F + 9.0), V(0, 1, 0), 0.55, 0.22)
        for x in (a + 1.0, b - 1.0):
            face.cyl(I, 0.3, 0.3, (x, 0.3, F + 10.7), (x, 0.55, F + 10.7), seg=10)
        face.bx(I, a + 0.3, a + 0.9, 0.8, 0.95, F + 4.5, F + 5.5)
    # A tiled pent roof (the "awning") over the opening on timber brackets.
    canopy = Fr((0, hd, F + 13.6), 0)
    ca = math.degrees(math.atan2(1.7, 3.8))
    canopy.box(K("RoofTile"), (22.0, 4.3, 0.35), (0, 1.9, -0.85), r=(-ca, 0, 0))
    canopy.box(K("RoofTileTrim"), (22.2, 0.5, 0.45), (0, 3.95, -1.75), r=(-ca, 0, 0))
    for x in (-10.5, -3.5, 3.5, 10.5):
        stroke(T, canopy.p(x, 0.0, -1.0), canopy.p(x, 3.9, -1.9), V(1, 0, 0), 0.4, 0.4)
        stroke(T, canopy.p(x, 0.0, -3.4), canopy.p(x, 2.6, -1.5), V(1, 0, 0), 0.35, 0.35)
    W0.col(m, (22.0, 4.3, 0.6), canopy.p(0, 1.9, -0.9), r=(-ca, 0, 0))

    # Gables: plaster with timber framing, a round vent, the guild shield on the front.
    rf = Fr((0, 0, 0), 90)
    roof = gable_roof(K("RoofTile"), rf, hw, 2 * hd + 2.6, zw, slope, over=1.8, th=0.8, rows=9, lip=0.26)
    gable_cols(m, rf, hw, 2 * hd + 2.6, zw, slope, over=1.8)
    ridge = roof["ridge"]
    rf.cyl(K("RoofTileTrim"), 0.45, 0.45, (-hd - 1.4, 0, ridge + 0.1), (hd + 1.4, 0, ridge + 0.1), seg=8)
    for gy in (hd - 0.5, -hd + 0.5):
        gable_end(K("Plaster"), rf, hw - 0.2, zw, slope, 1.0, gy)
        bargeboards(T, rf, hw, zw, slope, 1.8, gy + (1.0 if gy > 0 else -1.0) * 0.9, roof["thv"])
    for gy, sgn in ((hd, 1), (-hd, -1)):
        gf = Fr((0, gy, 0), 0 if sgn > 0 else 180)
        posts = [-13.0, -8.0, -3.2, 3.2, 8.0, 13.0]
        T_ = K("Timber")
        gf.bx(T_, -hw + 0.3, hw - 0.3, -0.05, 0.3, zw - 0.1, zw + 0.5, bevel=0.05)
        for x in posts:
            ztop = zw + (hw - abs(x)) * slope - 0.6
            gf.bx(T_, x - 0.25, x + 0.25, -0.05, 0.3, zw + 0.5, ztop, bevel=0.05)
        for x0, x1, zz in ((-13.0, -8.0, zw + 3.0), (8.0, 13.0, zw + 3.0), (-8.0, -3.2, zw + 5.5), (3.2, 8.0, zw + 5.5)):
            gf.bx(T_, x0, x1, -0.05, 0.28, zz - 0.22, zz + 0.22, bevel=0.04)
        for x0, x1 in ((-13.0, -8.0), (8.0, 13.0)):
            stroke(T_, gf.p(x0, 0.12, zw + 0.5), gf.p(x1, 0.12, zw + 3.0), V(0, 1, 0), 0.4, 0.3)
            stroke(T_, gf.p(x1, 0.12, zw + 0.5), gf.p(x0, 0.12, zw + 3.0), V(0, 1, 0), 0.4, 0.3)
        gf.torus(T_, 1.3, 0.22, (0, 0.1, zw + 8.6), r=(90, 0, 0), seg=16, sides=4)
        gf.plate(K("DarkWood"), circle_outline(1.2, 16, 0, zw + 8.6), 0.2, at=(0, 0.0, 0))
        for k in range(4):
            a = math.radians(45 * k)
            stroke(T_, gf.p(math.cos(a) * 1.2, 0.12, zw + 8.6 + math.sin(a) * 1.2),
                   gf.p(-math.cos(a) * 1.2, 0.12, zw + 8.6 - math.sin(a) * 1.2), V(0, 1, 0) if sgn > 0 else V(0, -1, 0),
                   0.16, 0.2)
    # The smiths' shield on the front gable: crossed hammers on crimson.
    sh = Fr((0, hd + 0.45, 0), 0)
    shield_kite(K, sh, (0, 0, zw + 3.6), w=3.6, h=4.4, face="Crimson", rim="Gold")
    for s in (-1, 1):
        a = V(s * 1.4, hd + 0.75, zw + 1.6)
        b = V(-s * 1.0, hd + 0.75, zw + 5.2)
        hammer(K, a, b - a, length=(b - a).length, head="Steel", haft="Gold", side=(0, 1, 0))

    # Chimneys: flues from the three forges rise through the roof.
    def roof_z(x):
        return zw + (hw - abs(x)) * slope + roof["thv"]

    # ---- interior
    W0.bx(K("Flags"), -ix, ix, -iy, iy, F - 0.3, F + 0.01)
    for i in range(16):
        x, y = rng.uniform(-ix + 1.5, ix - 1.5), rng.uniform(-iy + 1.5, iy - 1.5)
        Fr((x, y, F), rng.uniform(0, 90)).bx(K("FlagsDark"), -1.1, 1.1, -0.9, 0.9, -0.05, 0.04)
    for y in (-8.0, 0.0, 8.0):
        truss(K, Fr((0, y, 0), 0), ix, F + 11.4, slope, zw - 0.1)
    for x in (-9.0, 9.0):
        z = zw + (hw - abs(x)) * slope - 0.6
        W0.bx(T, x - 0.4, x + 0.4, -iy, iy, z - 0.8, z, bevel=0.06)
    W0.bx(T, -0.4, 0.4, -iy, iy, zw + hw * slope - 1.3, zw + hw * slope - 0.3, bevel=0.06)

    # Three forges: the master forge on the back wall, two more on the side walls.
    forge(K, m, Fr((0, -iy, F), 0), 9.0, 4.4, "Fire1", roof_z(0) + 4.0 - F, hood_z=6.6, flue=(3.0, 2.6))
    forge(K, m, Fr((-ix, -4.0, F), -90), 6.5, 3.8, "Fire2", roof_z(15.0) + 4.5 - F, hood_z=6.2)
    forge(K, m, Fr((ix, -4.0, F), 90), 6.5, 3.8, "Fire3", roof_z(15.0) + 4.5 - F, hood_z=6.2)
    anvil(K, (0.0, -7.6, F), rz=0)
    anvil(K, (-10.4, -4.0, F), rz=90)
    anvil(K, (10.4, -4.0, F), rz=-90)
    for x, y in ((0.0, -7.6), (-10.4, -4.0), (10.4, -4.0)):
        W0.cbx(m, x - 1.3, x + 1.3, y - 1.3, y + 1.3, F, F + 3.1)
    hammer(K, V(-0.4, -7.3, F + 3.18), V(1, 0.15, 0.02), length=1.8, side=(0, 0, 1))
    tongs(K, V(10.2, -3.0, F + 3.2), V(0.1, -1, 0.0), length=2.2, side=(1, 0, 0))
    bellows(K, (6.6, -11.9, F), rz=180)
    W0.cbx(m, 4.6, 9.8, -13.0, -10.8, F, F + 2.6)
    # Coal bin, quench trough, grindstone, tool racks.
    cb = Fr((-7.6, -12.4, F), 0)
    cb.bx(T, -1.8, 1.8, -1.2, 1.2, 0.0, 1.6, bevel=0.06)
    for i in range(14):
        K("Coal").ico(rng.uniform(0.3, 0.5), cb.p(rng.uniform(-1.3, 1.3), rng.uniform(-0.8, 0.8), 1.5 + rng.uniform(0, 0.4)),
                      subdivisions=1)
    W0.cbx(m, -9.4, -5.8, -13.6, -11.2, F, F + 1.9)
    tr = Fr((-ix + 1.1, -11.2, F), -90)
    tr.bx(T, -2.4, 2.4, -1.0, 1.0, 0.0, 2.0, bevel=0.07)
    tr.bx(K("Water"), -2.1, 2.1, -0.75, 0.75, 1.0, 1.8)
    for x in (-1.8, 1.8):
        tr.bx(I, x - 0.08, x + 0.08, -1.05, 1.05, 0.1, 2.05)
    tongs(K, tr.p(0.5, 0.0, 1.9), tr.d(0.3, 0.4, 1.0), length=2.0, side=tr.d(1, 0, 0))
    W0.cbx(m, -ix, -ix + 2.2, -13.6, -8.8, F, F + 2.1)
    grindstone(K, m, (13.6, 4.6, F), rz=0)
    for s in (-1, 1):
        rk = Fr((s * 10.0, -iy, F), 0)
        rk.bx(T, -2.6, 2.6, 0.0, 0.3, 4.0, 8.4, bevel=0.06)
        for k in range(5):
            x = -2.0 + k
            rk.cyl(I, 0.05, 0.05, (x, 0.2, 7.8), (x, 0.6, 7.8), seg=4)
            if k % 2 == 0:
                hammer(K, rk.p(x, 0.55, 4.6), V(0, 0, 1), length=3.0, side=rk.d(1, 0, 0))
            else:
                tongs(K, rk.p(x, 0.55, 7.7), V(0, 0, -1), length=3.2, side=rk.d(1, 0, 0))
    # Stock: barrels of iron bars and crates of ingots in the back-right corner.
    for (x, y) in ((14.4, -12.4), (12.2, -12.7)):
        barrel(K, V(x, y, F), V(x, y, F + 2.6), r=0.95, key="LightWood")
        for k in range(5):
            a = TAU * k / 5
            K("Iron").cylinder(0.09, 0.09, V(x + math.cos(a) * 0.4, y + math.sin(a) * 0.4, F + 1.0),
                               V(x + math.cos(a) * 0.5, y + math.sin(a) * 0.5, F + 4.6), segments=4)
    W0.cbx(m, 11.2, ix, -iy, -11.3, F, F + 2.8)
    crate(K, W0, (14.2, -9.6, F), s=(2.2, 2.0, 1.8), rz=10)
    for k in range(6):
        Fr((14.2, -9.6, F + 1.8), 10).bx(K("Ingot"), -0.8 + (k % 3) * 0.55, -0.4 + (k % 3) * 0.55,
                                         -0.5 + (k // 3) * 0.65, -0.05 + (k // 3) * 0.65, 0.0, 0.3, bevel=0.05)
    W0.cbx(m, 13.0, 15.4, -10.8, -8.4, F, F + 2.2)

    # Weapon racks along the left wall, armour stands in front of them.
    left = Fr((-ix, 0, F), -90)
    for u in (4.0, 10.0):
        weapon_rack(K, left.sub((u, 0, 0)), 5.2, rng=rng, kinds=("sword", "axe", "sword", "spear"))
    W0.cbx(m, -ix, -ix + 1.0, 1.2, 12.8, F, F + 6.0)
    for y in (3.4, 7.2, 11.0):
        armour_stand(K, Fr((-12.2, y, F), -90), plate="Steel", trim="Gold" if y > 7 else "Iron", cloth="Crimson")
        W0.cbx(m, -13.1, -11.3, y - 0.9, y + 0.9, F, F + 5.8)
    # A work table with a blade being finished.
    wt = Fr((-5.4, -1.0, F), 0)
    table(K, wt, 5.0, 2.4, 3.0, key="Timber", top="DarkWood")
    sword(K, wt.p(-1.8, -0.2, 3.1), wt.d(1, 0.05, 0), length=4.0, side=(0, 0, 1))
    hammer(K, wt.p(1.6, 0.6, 3.05), wt.d(-0.2, -1, 0), length=1.6, side=(0, 0, 1))
    axe(K, wt.p(-1.6, 0.8, 3.15), wt.d(1, -0.1, 0), length=2.8)
    W0.cbx(m, -7.9, -2.9, -2.2, 0.2, F, F + 3.0)

    # The smith's counter by the door, on the right.
    cx, cy = 9.2, 6.8
    cf = Fr((cx, cy, F), 0)
    counter(K, cf, 8.4, 2.4, 3.4, body="Timber", top="DarkWood", panel="LightWood", trim="Iron")
    W0.cbx(m, cx - 4.45, cx + 4.45, cy - 1.3, cy + 1.5, F, F + 3.4)
    ct = F + 3.4
    m.spot("Counter", (cx, cy, ct))
    m.spot("Smith", (cx, cy - 2.6, F), 0)
    sword(K, V(cx - 3.4, cy + 0.2, ct + 0.15), V(1, 0.1, 0), length=4.2, side=(0, 0, 1))
    K("Steel").ball((0.62, 0.68, 0.55), V(cx + 2.4, cy, ct + 0.55), segments=12, rings=8)
    K("Steel").box((1.3, 0.12, 0.5), V(cx + 2.4, cy + 0.6, ct + 0.25))
    K("Iron").box((0.12, 0.5, 1.0), V(cx + 2.4, cy + 0.45, ct + 0.7))
    hammer(K, V(cx + 0.4, cy - 0.4, ct + 0.1), V(0.3, 1, 0), length=1.8, side=(0, 0, 1))
    books(K, Fr((cx - 0.8, cy - 0.5, ct), 90), -0.5, 0.2, 0.0, depth=0.9, rng=rng, hmax=0.9)
    # Shield display on the wall behind the counter's right, lanterns from the tie beams.
    right = Fr((ix, 0, F), 90)
    for u, z, face_ in ((-9.0, 8.0, "Crimson"), (-12.0, 8.0, "Royal"), (-10.5, 5.2, "Crimson")):
        shield_round(K, right.p(u, 0.25, z), right.d(0, 1, 0), r=1.2, face=face_, rim="Iron", boss="Gold")
    for y in (-8.0, 0.0, 8.0):
        for x in (-6.0, 6.0):
            hanging_lantern(K, (x, y, F + 8.4), F + 10.5)
    # Outside: braziers by the door, an anvil and a barrel of swords for show.
    for s in (-1, 1):
        brazier(K, (s * 10.6, hd + 2.6, 0.0), h=3.6)
        W0.cbx(m, s * 10.6 - 1.0, s * 10.6 + 1.0, hd + 1.6, hd + 3.6, 0.0, 3.6)
    anvil(K, (-13.8, hd + 3.2, 0.0), rz=20)
    W0.cbx(m, -15.0, -12.6, hd + 2.0, hd + 4.4, 0.0, 3.1)
    barrel(K, V(14.0, hd + 3.0, 0.0), V(14.0, hd + 3.0, 2.6), r=1.0, key="LightWood")
    for k in range(5):
        a = TAU * k / 5 + 0.3
        sword(K, V(14.0 + math.cos(a) * 0.4, hd + 3.0 + math.sin(a) * 0.4, 1.2),
              V(math.cos(a) * 0.15, math.sin(a) * 0.15, -1) * -1, length=3.4, side=(math.cos(a), math.sin(a), 0))
    W0.cbx(m, 12.9, 15.1, hd + 1.9, hd + 4.1, 0.0, 2.6)

    def sign_board(K, sf):
        # An anvil-shaped iron board with crossed hammers and sparks.
        out = [(-1.9, -0.6), (1.4, -0.6), (2.4, -0.9), (1.5, -1.25), (0.9, -1.4), (0.6, -2.2), (1.2, -2.9),
               (-1.2, -2.9), (-0.6, -2.2), (-0.9, -1.4), (-1.9, -1.2)]
        sf.plate(K("Iron"), out, 0.4)
        sf.plate(K("Gold"), [(x * 1.08, z * 1.03 - 0.02) for x, z in out], 0.2)
        for s in (-1, 1):
            a = sf.p(s * 1.4, 0, -3.4)
            b = sf.p(-s * 0.9, 0, -0.2)
            for side in (-1, 1):
                off = sf.d(0, side * 0.3, 0)
                hammer(K, a + off, b - a, length=(b - a).length, head="Steel", haft="Timber", side=sf.d(0, 1, 0))
        for k in range(5):
            sf.gem(K("Flames"), 0.12, (rng.uniform(-1.5, 1.5), 0, rng.uniform(-0.4, 0.3)), facets=4, height=1.5)

    hanging_sign(K, face, 15.2, F + 11.6, arm=4.6, chain=0.5, board=sign_board)
    return m


# --------------------------------------------------------------------------------------------------------------------
# 3. The general store: a market hall with a limestone arcade under a jettied, half-timbered storey and a hipped
# red tile roof. Inside: aisles of shelving, barrels, sacks and crates, and a long counter at the back.

GENERAL_GOODS = [("jar", "Pottery"), ("jar", "JarBlue"), ("pot", "Iron"), ("box", "LightWood"), ("box", "Canvas"),
                 ("bottle", "Glass"), ("cheese", "Cheese"), ("bread", "Bread"), ("cloth", ("Crimson", "Royal")),
                 ("box", "LightWood"), ("books", None), ("candles", None), ("jar", "JarGreen")]


def merchant_general():
    m = G.Model("MerchantGeneral", "Building", meta={"Role": "Shop", "Tier": "CityInner", "Enterable": True})
    K = Kit(m,
            Pottery=S((178, 98, 64), "Plastic"),
            JarBlue=S((84, 120, 170), "Plastic"),
            JarGreen=S((96, 140, 96), "Plastic"),
            Cheese=S((236, 196, 90), "SmoothPlastic"),
            Bread=S((196, 140, 72), "SmoothPlastic"),
            Apples=S((200, 50, 40), "SmoothPlastic"),
            Grain=S((228, 200, 130), "Sand"),
            Shutter=S((60, 96, 70), "Wood"),
            FlowerA=S((230, 80, 90), "SmoothPlastic"),
            FlowerB=S((250, 210, 80), "SmoothPlastic"),
            Cabbage=S((120, 180, 90), "SmoothPlastic"))
    rng = random.Random(31)
    F = FLOOR
    hw, hd, t = 18.0, 14.0, 1.3
    ix, iy = hw - t, hd - t
    z1 = F + 12.0  # top of the stone storey (first floor level)
    jet = 0.9  # the upper storey overhangs this much
    z2 = z1 + 10.5  # eaves
    fr = wall_frames(hw, hd, t)

    foundation(K, m, hw, hd, F)
    bays = [-13.0, -6.8, 6.8, 13.0]
    door = Opening("door", 0, 5.6, F, F + 7.0, leaf="Shutter", straps="Iron")
    shop = [Opening("arch", u, 4.0, F + 1.5, F + 7.2, bars="Timber", bar_step=1.8) for u in bays]
    build_wall(K, m, fr["front"], -hw, hw, F, z1, t, [door] + shop)
    side_w = [Opening("arch", u, 3.2, F + 4.0, F + 8.6, bars="Timber", jambs=False, stones=5) for u in (-6.0, 6.0)]
    build_wall(K, m, fr["back"], -hw, hw, F, z1, t, [Opening("arch", u, 3.2, F + 4.5, F + 8.6, bars="Timber", jambs=False, stones=5)
                                                      for u in (-9.0, 9.0)])
    build_wall(K, m, fr["left"], -iy, iy, F, z1, t, side_w)
    build_wall(K, m, fr["right"], -iy, iy, F, z1, t, side_w)
    plinth_course(K, hw, hd, F, F + 0.9, gaps=[(-2.8, 2.8)])
    quoins(K, hw, hd, F + 0.9, z1 - 0.3, h=1.9)
    steps(K, m, -4.0, 4.0, hd + 0.5, top=F, grow=0.5)

    # Upper storey: jettied, half-timbered plaster with shuttered windows and flower boxes.
    uhw, uhd, ut = hw + jet, hd + jet, 1.0
    uf = wall_frames(uhw, uhd, ut)
    W0.bx(K("Timber"), -uhw - 0.1, uhw + 0.1, -uhd - 0.1, uhd + 0.1, z1, z1 + 0.8, bevel=0.1)
    # Joist ends under the jetty.
    for x in [G.lerp(-uhw + 0.4, uhw - 0.4, i / 18) for i in range(19)]:
        W0.bx(K("Timber"), x - 0.22, x + 0.22, hd - 0.3, uhd + 0.2, z1 - 0.45, z1)
        W0.bx(K("Timber"), x - 0.22, x + 0.22, -uhd - 0.2, -hd + 0.3, z1 - 0.45, z1)
    uw = dict(trim="Timber", keystone=False, shutters="Shutter", flowers=True, bars="Timber", curtain="Crimson",
              frame_w=0.4)
    build_wall(K, m, uf["front"], -uhw, uhw, z1 + 0.8, z2, ut,
               [Opening("rect", u, 2.8, z1 + 3.4, z1 + 7.6, **uw) for u in (-13.0, -6.8, 0.0, 6.8, 13.0)],
               key="Plaster", cols=False)
    build_wall(K, m, uf["back"], -uhw, uhw, z1 + 0.8, z2, ut,
               [Opening("rect", u, 2.8, z1 + 3.4, z1 + 7.6, **uw) for u in (-9.0, 9.0)], key="Plaster", cols=False)
    for side in ("left", "right"):
        build_wall(K, m, uf[side], -uhd + ut, uhd - ut, z1 + 0.8, z2, ut,
                   [Opening("rect", u, 2.8, z1 + 3.4, z1 + 7.6, **uw) for u in (0.0,)], key="Plaster", cols=False)
    W0.cbx(m, -uhw, uhw, -uhd, uhd, z1, z2)
    for side, half in (("front", uhw), ("back", uhw), ("left", uhd), ("right", uhd)):
        f = Fr(uf[side].p(0, ut / 2, 0), uf[side].rz)
        xs = [-half + 0.3] + ([-10.0, -3.6, 3.6, 10.0, -15.8, 15.8] if half > 16 else [-8.5, -3.6, 3.6, 8.5]) + [half - 0.3]
        timber_frame(K, f, -half, half, z1 + 0.8, z2, sorted(xs), braces=True, rails=(z1 + 3.0, z1 + 8.2))
    W0.bx(K("Timber"), -uhw - 0.3, uhw + 0.3, -uhd - 0.3, uhd + 0.3, z2 - 0.1, z2 + 0.5, bevel=0.08)

    # Hipped red tile roof with two dormers and a cupola carrying a gold coin weathervane.
    slope = 0.78
    roof = hip_roof(K("RoofTile"), 0, 0, uhw, uhd, z2 + 0.4, slope, over=1.6, th=0.8, rows=8, lip=0.26, kick=0.45)
    hip_cols(m, 0, 0, roof, slope)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = V(sx * roof["ex"], sy * roof["ey"], roof["zt"](0) + 0.1)
            b = V(sx * (roof["ex"] - roof["d_end"]), sy * (roof["ey"] - roof["d_end"]), roof["z_top"] + 0.1)
            rod(K("RoofTileTrim"), a, b, 0.32, seg=6)
    rl = roof["ex"] - roof["d_end"]
    W0.cyl(K("RoofTileTrim"), 0.4, 0.4, (-rl, 0, roof["z_top"] + 0.1), (rl, 0, roof["z_top"] + 0.1), seg=8)
    for x in (-8.0, 8.0):
        zf = roof["zt"](2.6) - 0.4
        dm = Fr((x, uhd - 0.6, 0), 0)
        dm.bx(K("Plaster"), -2.2, 2.2, -4.0, 0.0, zf, zf + 4.2)
        dm.bx(K("Timber"), -2.4, 2.4, -4.0, 0.25, zf, zf + 0.4, bevel=0.05)
        for s in (-1, 1):
            dm.bx(K("Timber"), s * 2.2 - 0.25, s * 2.2 + 0.25, -0.1, 0.25, zf, zf + 4.2, bevel=0.05)
        dm.plate(K("Glass"), [(-1.1, zf + 0.9), (1.1, zf + 0.9), (1.1, zf + 3.2), (-1.1, zf + 3.2)], 0.1, at=(0, 0.05, 0))
        dm.bx(K("Timber"), -1.3, 1.3, -0.05, 0.3, zf + 0.7, zf + 0.95)
        dm.bx(K("Timber"), -0.07, 0.07, -0.05, 0.2, zf + 0.9, zf + 3.2)
        dm.bx(K("Crimson"), -1.1, 1.1, -0.4, -0.25, zf + 0.9, zf + 3.2)
        g = dm.sub((0, -1.6, 0), 90)
        gable_roof(K("RoofTile"), g, 2.4, 5.2, zf + 4.2, 0.9, over=0.5, th=0.4, rows=3, lip=0.16)
        gable_end(K("Plaster"), g, 2.2, zf + 4.2, 0.9, 0.3, 1.5)
        bargeboards(K("Timber"), g, 2.4, zf + 4.2, 0.9, 0.5, 2.65, 0.6, w=0.3, th=0.25)
    cz = roof["z_top"]
    W0.bx(K("Plaster"), -1.8, 1.8, -1.8, 1.8, cz - 0.5, cz + 2.8)
    for sx in (-1, 1):
        for sy in (-1, 1):
            W0.bx(K("Timber"), sx * 1.8 - 0.25, sx * 1.8 + 0.25, sy * 1.8 - 0.25, sy * 1.8 + 0.25, cz - 0.5, cz + 2.8,
                  bevel=0.04)
    for k in range(4):
        Fr((0, 0, 0), 90 * k).bx(K("DarkWood"), -0.9, 0.9, 1.75, 1.9, cz + 0.6, cz + 2.2)
    W0.lathe(K("RoofTile"), [(2.6, 0.0), (2.6, 0.3), (0.0, 3.0)], (0, 0, cz + 2.8), seg=4, roll=45)
    W0.cyl(K("Gold"), 0.08, 0.08, (0, 0, cz + 5.6), (0, 0, cz + 8.6), seg=6)
    W0.ball(K("Gold"), 0.25, (0, 0, cz + 6.0), seg=8, rings=6)
    for k in range(4):
        a = math.radians(90 * k)
        W0.cyl(K("Gold"), 0.05, 0.05, (0, 0, cz + 6.4), (math.cos(a) * 1.1, math.sin(a) * 1.1, cz + 6.4), seg=4)
    Fr((0, 0, cz + 7.7), 0).lathe(K("Gold"), [(0.0, 0.0), (0.75, 0.0), (0.75, 1.0), (0.0, 1.0)], (0, -0.08, 0),
                                  (0, 0.08, 0), seg=16)
    W0.cbx(m, -2.0, 2.0, -2.0, 2.0, cz - 0.5, cz + 5.0)

    # Front: a long striped awning, lamps, a hanging sign with a balance scale, produce outside.
    face = Fr((0, hd, 0), 0)
    awning(K, face, -16.0, 16.0, F + 10.4, 3.2, 1.5, keys=("Crimson", "Canvas"), n=16)
    for s in (-1, 1):
        lamp_post(K, (s * 5.0, hd + 2.2, 0.0), h=7.2)
        W0.cbx(m, s * 5.0 - 0.6, s * 5.0 + 0.6, hd + 1.6, hd + 2.8, 0.0, 7.0)

    def sign_board(K, sf):
        sf.plate(K("Crimson"), [(-1.9, 0.0), (1.9, 0.0), (1.9, -2.9), (0.0, -3.5), (-1.9, -2.9)], 0.3)
        sf.plate(K("Gold"), [(-2.05, 0.1), (2.05, 0.1), (2.05, -3.0), (0.0, -3.65), (-2.05, -3.0)], 0.18)
        Gd = K("Gold")
        sf.cyl(Gd, 0.08, 0.08, (0, 0, -3.0), (0, 0, -0.5), seg=6)
        sf.bx(Gd, -1.4, 1.4, -0.25, 0.25, -0.75, -0.6)
        sf.bx(Gd, -0.5, 0.5, -0.25, 0.25, -3.05, -2.85)
        for s in (-1, 1):
            for side in (-1, 1):
                sf.cyl(Gd, 0.03, 0.03, (s * 1.35, side * 0.25, -0.7), (s * 1.35 - 0.45, side * 0.25, -1.9), seg=4)
                sf.cyl(Gd, 0.03, 0.03, (s * 1.35, side * 0.25, -0.7), (s * 1.35 + 0.45, side * 0.25, -1.9), seg=4)
                sf.lathe(Gd, [(0.0, 0.0), (0.55, 0.12), (0.6, 0.22), (0.0, 0.18)], (s * 1.35, side * 0.25, -2.05),
                         seg=10)
        sf.ball(Gd, 0.18, (0, 0, -0.42), seg=8, rings=5)

    hanging_sign(K, Fr(uf["front"].p(0, ut / 2, 0), 0), -uhw + 0.6, z1 + 3.4, arm=4.8, chain=0.6, board=sign_board)
    for (x, y, rz, fill) in ((-10.0, hd + 1.6, 5, "Apples"), (-7.6, hd + 1.8, -8, "Cabbage"), (9.0, hd + 1.7, 3, "Apples")):
        c = Fr((x, y, 0), rz)
        crate(K, c, (0, 0, 0), s=(2.2, 1.6, 1.4))
        for k in range(6):
            K(fill).ball(0.33 if fill == "Cabbage" else 0.24, c.p(rng.uniform(-0.8, 0.8), rng.uniform(-0.5, 0.5),
                                                                 1.35 + rng.uniform(0, 0.15)), segments=6, rings=4)
        W0.cbx(m, x - 1.2, x + 1.2, y - 0.9, y + 0.9, 0.0, 1.5)
    for x in (11.6, 13.1):
        barrel(K, V(x, hd + 1.8, 0.0), V(x, hd + 1.8, 2.4), r=0.8, key="LightWood")
    sack(K, (14.6, hd + 1.6, 0.0), r=0.75, seed=3)
    W0.cbx(m, 10.7, 15.4, hd + 0.9, hd + 2.6, 0.0, 2.4)

    # ---- interior: a beamed ceiling on posts, aisles of shelving, wall shelves, barrels, sacks and the counter.
    ceil = z1 - 0.2
    W0.bx(K("Floor"), -ix, ix, -iy, iy, F - 0.3, F + 0.01)
    W0.bx(K("Floor"), -ix, ix, -iy, iy, ceil, ceil + 0.4)
    T = K("Timber")
    for y in (-8.4, -4.2, 0.0, 4.2, 8.4):
        W0.bx(T, -ix, ix, y - 0.45, y + 0.45, ceil - 0.9, ceil, bevel=0.07)
    for x in (-8.5, 8.5):
        W0.bx(T, x - 0.55, x + 0.55, -iy, iy, ceil - 1.6, ceil - 0.9, bevel=0.08)
        for y in (-4.2, 4.2):
            W0.bx(T, x - 0.5, x + 0.5, y - 0.5, y + 0.5, F, ceil - 1.6, bevel=0.08)
            W0.bx(K("Trim"), x - 0.75, x + 0.75, y - 0.75, y + 0.75, F, F + 0.6, bevel=0.06)
            for s in (-1, 1):
                stroke(T, W0.p(x, y + s * 0.4, ceil - 3.6), W0.p(x, y + s * 2.6, ceil - 1.6), V(1, 0, 0), 0.45, 0.45)
            W0.cbx(m, x - 0.6, x + 0.6, y - 0.6, y + 0.6, F, ceil)
    wainscot(K, ix, iy, F, 2.6, key="Timber", rail="DarkWood", gaps=[(-2.8, 2.8)])

    # The long counter at the back with the shopkeeper behind it, shelves of stock on the back wall.
    cy = -7.4
    cf = Fr((0, cy, F), 0)
    counter(K, cf, 16.0, 2.4, 3.4, body="Timber", top="LightWood", panel="DarkWood")
    W0.cbx(m, -8.25, 8.25, cy - 1.3, cy + 1.5, F, F + 3.4)
    ct = F + 3.4
    m.spot("Counter", (0, cy, ct))
    m.spot("Shopkeeper", (0, cy - 2.6, F), 0)
    Gd = K("Gold")
    # A balance scale, a ledger, coins and a cash box on the counter.
    sc = V(-2.6, cy, ct)
    Gd.lathe([(0.0, 0.0), (0.5, 0.0), (0.4, 0.1), (0.1, 0.25), (0.08, 1.8), (0.0, 1.9)], sc, None, segments=8)
    Gd.box((2.4, 0.12, 0.12), sc + V(0, 0, 1.8))
    for s in (-1, 1):
        Gd.lathe([(0.0, 0.0), (0.5, 0.1), (0.55, 0.18), (0.0, 0.14)], sc + V(s * 1.15, 0, 0.9), None, segments=10)
        rod(Gd, sc + V(s * 1.15, 0, 1.8), sc + V(s * 1.15, 0, 1.05), 0.025, seg=4)
    Fr((0.8, cy - 0.1, ct), 8).bx(K("BookD"), -0.8, 0.8, -0.6, 0.6, 0.0, 0.25)
    Fr((0.8, cy - 0.1, ct), 8).bx(K("Paper"), -0.75, 0.75, -0.55, 0.55, 0.25, 0.32)
    for k in range(4):
        n = rng.randrange(2, 6)
        for i in range(n):
            Gd.cylinder(0.22, 0.22, V(3.0 + k * 0.5, cy + 0.2, ct + i * 0.09), V(3.0 + k * 0.5, cy + 0.2, ct + i * 0.09 + 0.08),
                        segments=10)
    cbx = Fr((5.6, cy - 0.2, ct), -5)
    cbx.bx(K("DarkWood"), -0.8, 0.8, -0.55, 0.55, 0.0, 0.8, bevel=0.06)
    cbx.bx(K("Iron"), -0.85, 0.85, -0.12, 0.12, 0.0, 0.85)
    candle(K, (-6.4, cy, ct), h=0.9, holder="Iron")
    back = Fr((0, -iy, F), 0)
    for u in (-11.5, 11.5):
        tops = shelves(K, back.sub((u, 0, 0)), 6.4, 8.2, d=1.2, levels=4)
        for z in tops:
            goods(K, back.sub((0, 0.6, 0)), u - 3.0, u + 3.0, z, 1.0, rng, GENERAL_GOODS)
        W0.cbx(m, u - 3.3, u + 3.3, -iy, -iy + 1.3, F, F + 8.5)
    # A door to the storeroom between the back shelves (closed).
    back.bx(K("Timber"), -2.4, 2.4, 0.0, 0.3, 0.0, 8.0, bevel=0.06)
    back.bx(K("Shutter"), -1.9, 1.9, 0.1, 0.4, 0.0, 7.5)
    for z in (1.5, 6.0):
        back.bx(K("Iron"), -1.9, 1.0, 0.35, 0.5, z - 0.15, z + 0.15)
    back.torus(K("Iron"), 0.25, 0.05, (1.3, 0.5, 3.8), r=(90, 0, 0), seg=10, sides=4)
    for x in (-3.4, 3.4):
        hanging_lantern(K, (x, -iy + 1.2, F + 9.2), ceil - 0.9)

    # Wall shelves on both side walls (between the windows), full of stock.
    for side, fr_ in (("left", Fr((-ix, 0, F), -90)), ("right", Fr((ix, 0, F), 90))):
        for u in (-0.2,):
            tops = shelves(K, fr_.sub((u, 0, 0)), 8.6, 8.0, d=1.2, levels=4)
            for z in tops:
                goods(K, fr_.sub((0, 0.6, 0)), u - 4.1, u + 4.1, z, 1.0, rng, GENERAL_GOODS)
        sx = -1 if side == "left" else 1
        W0.cbx(m, min(sx * ix, sx * (ix - 1.3)), max(sx * ix, sx * (ix - 1.3)), -4.6, 4.2, F, F + 8.3)
    # Two double-sided shelf aisles down the middle.
    for x in (-4.6, 4.6):
        for rz in (90, -90):
            fr_ = Fr((x, 1.2, F), rz)
            tops = shelves(K, fr_, 9.0, 6.4, d=1.1, levels=3, back=(rz == 90))
            for z in tops:
                goods(K, fr_.sub((0, 0.6, 0)), -4.3, 4.3, z, 0.9, rng, GENERAL_GOODS, height=1.2)
        W0.cbx(m, x - 1.15, x + 1.15, 1.2 - 4.6, 1.2 + 4.6, F, F + 6.7)
    # Barrels, sacks and crates in the front corners and along the side walls.
    for (x, y, r, fill) in ((-14.8, 10.6, 1.0, "Apples"), (-12.6, 10.8, 0.9, None), (-14.9, 8.4, 0.9, "Grain"),
                            (-12.7, 8.6, 0.85, None)):
        barrel(K, V(x, y, F), V(x, y, F + 2.6 * r / 0.95), r=r, key="LightWood", lid=None if fill else "Timber")
        if fill:
            K(fill).ball((r * 0.72, r * 0.72, 0.3), V(x, y, F + 2.5 * r / 0.95), segments=10, rings=5)
            if fill == "Apples":
                for k in range(6):
                    a = TAU * k / 6
                    K("Apples").ball(0.24, V(x + math.cos(a) * 0.4, y + math.sin(a) * 0.4, F + 2.6 * r / 0.95 + 0.15),
                                     segments=6, rings=4)
    W0.cbx(m, -ix, -11.6, 7.4, iy, F, F + 2.8)
    for i, (x, y) in enumerate(((14.6, 10.8), (13.0, 11.0), (14.8, 9.1), (13.2, 9.3), (11.6, 11.1))):
        sack(K, (x, y, F), r=0.78, seed=i + 2, fill="Grain" if i in (1, 3) else None)
    crate(K, W0, (14.4, 6.6, F), s=(2.0, 2.0, 2.0), rz=4)
    crate(K, W0, (14.5, 6.6, F + 2.0), s=(1.7, 1.7, 1.5), rz=-12)
    W0.cbx(m, 10.8, ix, 5.4, iy, F, F + 2.6)
    crate(K, W0, (-14.4, -9.8, F), s=(2.4, 2.2, 1.9), rz=0)
    crate(K, W0, (-14.4, -9.8, F + 1.9), s=(2.0, 1.8, 1.6), rz=15)
    barrel(K, V(14.6, -9.8, F), V(14.6, -9.8, F + 2.6), r=0.95, key="LightWood", lid="Timber")
    for k in range(4):
        a = TAU * k / 4
        K("Timber").cylinder(0.07, 0.07, V(14.6 + math.cos(a) * 0.3, -9.8 + math.sin(a) * 0.3, F + 1.0),
                             V(14.6 + math.cos(a) * 0.45, -9.8 + math.sin(a) * 0.45, F + 5.0), segments=4)
        K("Burlap").box((0.5, 0.2, 1.2), V(14.6 + math.cos(a) * 0.45, -9.8 + math.sin(a) * 0.45, F + 5.4))
    W0.cbx(m, -ix, -13.0, -11.1, -8.5, F, F + 3.5)
    W0.cbx(m, 13.5, ix, -10.9, -8.7, F, F + 2.6)
    # Window displays: low benches inside the shop windows.
    for u in bays:
        dfr = Fr((u, iy - 0.9, F), 180)
        dfr.bx(K("DarkWood"), -2.2, 2.2, -0.8, 0.8, 0.0, 1.4, bevel=0.06)
        goods(K, dfr, -2.0, 2.0, 1.4, 1.2, rng, [("basket", "Apples"), ("cheese", "Cheese"), ("jar", "Pottery"),
                                                 ("bread", "Bread"), ("pot", "Copper")], height=1.4)
        W0.cbx(m, u - 2.2, u + 2.2, iy - 1.7, iy, F, F + 1.4)
    # Goods hanging from the beams: baskets, lanterns, hams, garlic and rope.
    for (x, y) in ((-12.0, -4.2), (12.0, -4.2), (-12.0, 4.2), (12.0, 4.2), (0.0, 4.2), (0.0, -4.2)):
        hanging_lantern(K, (x, y + 0.1, F + 8.6), ceil - 0.9)
    for (x, y, key) in ((-6.6, 8.4, "Apples"), (6.6, 8.4, "Cabbage"), (-2.4, 0.0, "Apples"), (2.4, 0.0, "Bread")):
        hanging_basket(K, (x, y, F + 8.4), ceil - 0.9, key=key)
    for (x, y) in ((-13.5, 0.0), (13.5, 0.0), (-6.0, -8.4), (6.0, -8.4)):
        for k in range(3):
            xx = x + (k - 1) * 0.7
            rod(K("Rope"), V(xx, y, F + 8.6), V(xx, y, ceil - 0.9), 0.03, seg=4)
            K("Bread" if k != 1 else "Pottery").ball((0.32, 0.32, 0.6), V(xx, y, F + 8.1), segments=6, rings=4)
    return m



def battlements(K, hw, hd, z0, h=2.4, t=1.0, merlon=1.6, gap=1.1, key="Stone", cap="Trim", corbels=True):
    """A parapet round a flat roof (outer half sizes hw, hd) with merlons, a capping course and machicolation
    corbels under its overhang."""
    S_, T = K(key), K(cap)
    o = 0.35  # overhang of the parapet past the wall below
    for s in (-1, 1):
        y0, y1 = s * (hd + o) - s * t, s * (hd + o)
        W0.bx(S_, -hw - o, hw + o, min(y0, y1), max(y0, y1), z0, z0 + h * 0.5, bevel=0.06)
        x0, x1 = (s * (hw + o) - s * t, s * (hw + o))
        W0.bx(S_, min(x0, x1), max(x0, x1), -hd - o + t, hd + o - t, z0, z0 + h * 0.5, bevel=0.06)
    W0.bx(T, -hw - o - 0.15, hw + o + 0.15, -hd - o - 0.15, -hd - o + t + 0.05, z0 - 0.4, z0, bevel=0.06)
    W0.bx(T, -hw - o - 0.15, hw + o + 0.15, hd + o - t - 0.05, hd + o + 0.15, z0 - 0.4, z0, bevel=0.06)
    for s in (-1, 1):
        x0, x1 = s * (hw + o + 0.15), s * (hw + o - t - 0.05)
        W0.bx(T, min(x0, x1), max(x0, x1), -hd - o, hd + o, z0 - 0.4, z0, bevel=0.06)
    # Merlons round the top.
    zt = z0 + h * 0.5

    def run(u0, u1, place):
        n = max(1, int((u1 - u0 + gap) / (merlon + gap)))
        step = (u1 - u0) / n
        for i in range(n):
            place(u0 + step * i + (step - merlon) / 2, u0 + step * i + (step + merlon) / 2)

    for s in (-1, 1):
        run(-hw - o, hw + o, lambda a, b, s=s: W0.bx(S_, a, b, min(s * (hd + o), s * (hd + o - t)),
                                                     max(s * (hd + o), s * (hd + o - t)), zt, zt + h * 0.5, bevel=0.06))
        run(-hd - o + t, hd + o - t, lambda a, b, s=s: W0.bx(S_, min(s * (hw + o), s * (hw + o - t)),
                                                             max(s * (hw + o), s * (hw + o - t)), a, b, zt, zt + h * 0.5,
                                                             bevel=0.06))
    if corbels:
        for s in (-1, 1):
            run(-hw, hw, lambda a, b, s=s: W0.bx(T, (a + b) / 2 - 0.3, (a + b) / 2 + 0.3, min(s * hd, s * (hd + o)),
                                                 max(s * hd, s * (hd + o)), z0 - 1.3, z0 - 0.4, bevel=0.04))
            run(-hd, hd, lambda a, b, s=s: W0.bx(T, min(s * hw, s * (hw + o)), max(s * hw, s * (hw + o)),
                                                 (a + b) / 2 - 0.3, (a + b) / 2 + 0.3, z0 - 1.3, z0 - 0.4, bevel=0.04))


def pennant(K, at, h=4.0, cloth="Crimson", pole="Iron", trim="Gold", length=3.0):
    x, y, z = at
    K(pole).cylinder(0.1, 0.08, V(x, y, z), V(x, y, z + h), segments=6)
    K(trim).ball(0.2, V(x, y, z + h + 0.1), segments=8, rings=5)
    pts = [(0.0, 0.0), (length, -0.45), (length * 0.78, -0.8), (length, -1.15), (0.0, -1.6)]
    Fr((x, y, z + h - 0.3), 0).plate(K(cloth), pts, 0.08)


def wagon_chandelier(K, at, ceil, r=2.6, n=8, light="Lights"):
    """An iron-bound wooden wagon wheel hung flat, with candles round the rim."""
    x, y, z = at
    W = K("DarkWood")
    W.torus(r, 0.2, V(x, y, z), segments=24, sides=6)
    W.cylinder(0.45, 0.45, V(x, y, z - 0.25), V(x, y, z + 0.25), segments=10)
    for k in range(8):
        a = TAU * k / 8
        W.box((r - 0.4, 0.18, 0.14), V(x + math.cos(a) * r * 0.5, y + math.sin(a) * r * 0.5, z),
              r=G.rot(0, 0, math.degrees(a)))
    K("Iron").torus(r, 0.09, V(x, y, z - 0.18), segments=24, sides=4)
    for k in range(3):
        a = TAU * k / 3 + 0.3
        rod(K("Iron"), V(x + math.cos(a) * r, y + math.sin(a) * r, z), V(x, y, z + 2.2), 0.05, seg=4)
    rod(K("Iron"), V(x, y, z + 2.2), V(x, y, ceil), 0.07, seg=4)
    for k in range(n):
        a = TAU * k / n + 0.2
        candle(K, (x + math.cos(a) * r, y + math.sin(a) * r, z + 0.2), h=0.6, holder="Iron", light=light)


# --------------------------------------------------------------------------------------------------------------------
# 4. The armory: a fortified limestone keep of a shop with battlements, a round corner turret flying a pennant,
# iron-barred display windows and crimson banners. Inside: armour on a dais, racks of weapons, a wall of shields
# and a velvet display table under wagon-wheel chandeliers.


def merchant_armory():
    m = G.Model("MerchantArmory", "Building", meta={"Role": "Shop", "Tier": "CityInner", "Enterable": True})
    K = Kit(m,
            Flags=S((126, 120, 116), "Slate"),
            Charcoal=S((52, 50, 58), "Fabric"),
            Leather=S((120, 76, 46), "Leather"),
            DarkSteel=S((96, 102, 118), "Metal"),
            Velvet=S((120, 22, 34), "Fabric"))
    rng = random.Random(41)
    F = FLOOR
    hw, hd, t = 15.0, 13.0, 1.6
    ix, iy = hw - t, hd - t
    top = F + 15.0
    fr = wall_frames(hw, hd, t)

    foundation(K, m, hw, hd, F)
    door = Opening("door", 0, 6.0, F, F + 8.0, leaf="DarkWood", straps="Iron", stones=9)
    wkw = dict(bars="Iron", bar_step=0.9, frame_w=0.6)
    build_wall(K, m, fr["front"], -hw, hw, F, top, t, [door] + [Opening("rect", u, 4.2, F + 2.0, F + 9.0, **wkw)
                                                               for u in (-8.6, 8.6)])
    slit = dict(bars="Iron", bar_step=1.0, frame_w=0.5, keystone=False, glass="Glass")
    build_wall(K, m, fr["back"], -hw, hw, F, top, t, [Opening("rect", u, 1.6, F + 6.0, F + 11.0, **slit)
                                                       for u in (-8.0, 8.0)])
    build_wall(K, m, fr["left"], -iy, iy, F, top, t, [Opening("rect", u, 1.6, F + 6.5, F + 11.5, **slit)
                                                       for u in (-6.0, 6.0)])
    build_wall(K, m, fr["right"], -iy, iy, F, top, t, [Opening("rect", u, 1.6, F + 6.5, F + 11.5, **slit)
                                                        for u in (-6.0, 6.0)])
    plinth_course(K, hw, hd, F, F + 1.2, out=0.3, gaps=[(-3.0, 3.0)])
    quoins(K, hw, hd, F + 1.2, top - 1.3, h=1.7, long=2.6, short=1.6, out=0.18)
    for side, (u0, u1) in (("front", (-hw, hw)), ("back", (-hw, hw)), ("left", (-hd, hd)), ("right", (-hd, hd))):
        fr[side].bx(K("Trim"), u0 - 0.1, u1 + 0.1, t / 2 - 0.1, t / 2 + 0.25, F + 11.6, F + 12.3, bevel=0.06)
    battlements(K, hw, hd, top, h=3.2, t=1.0)
    steps(K, m, -5.0, 5.0, hd + 0.5, top=F, grow=0.5)
    # Flat roof inside the parapet, and its colliders.
    W0.bx(K("Flags"), -hw, hw, -hd, hd, top - 1.0, top + 0.05)
    W0.cbx(m, -hw - 0.4, hw + 0.4, -hd - 0.4, hd + 0.4, top - 1.0, top)
    for s in (-1, 1):
        W0.cbx(m, -hw - 0.4, hw + 0.4, min(s * (hd + 0.35), s * (hd - 0.65)), max(s * (hd + 0.35), s * (hd - 0.65)), top,
               top + 3.2)
        W0.cbx(m, min(s * (hw + 0.35), s * (hw - 0.65)), max(s * (hw + 0.35), s * (hw - 0.65)), -hd, hd, top, top + 3.2)

    # The corner turret (front right), with a slate cone and a crimson pennant.
    tc = V(hw - 0.6, hd - 0.6, 0)
    tr = 3.6
    K("Stone").lathe([(tr + 0.4, 0.0), (tr + 0.4, 3.4), (tr, 3.6), (tr, 22.0), (0.0, 22.0)], tc + V(0, 0, -2.0), None,
                     segments=16)
    for z in (F + 1.2, F + 12.0):
        K("Trim").lathe([(tr + 0.25, 0.0), (tr + 0.25, 0.7), (0.0, 0.7)], tc + V(0, 0, z - 0.1), None, segments=16)
    K("Trim").lathe([(tr - 0.2, 0.0), (tr + 0.7, 0.9), (tr + 0.7, 1.6), (0.0, 1.6)], tc + V(0, 0, 19.6), None,
                    segments=16)
    for k in range(8):
        a = TAU * k / 8 + 0.2
        d = V(math.cos(a), math.sin(a), 0)
        if d.x < -0.3 and d.y < -0.3:
            continue
        Fr(tc + d * (tr + 0.12), math.degrees(a) - 90).plate(K("Glass"), [(-0.35, F + 13.5), (0.35, F + 13.5),
                                                                         (0.35, F + 16.0), (0.0, F + 16.5),
                                                                         (-0.35, F + 16.0)], 0.3)
        Fr(tc + d * (tr + 0.12), math.degrees(a) - 90).plate(K("Trim"), [(-0.6, F + 13.2), (0.6, F + 13.2),
                                                                        (0.6, F + 16.2), (0.0, F + 16.9),
                                                                        (-0.6, F + 16.2)], 0.15, at=(0, 0.0, 0))
    cone_top = cone_roof(K("Roof"), tc, tr + 0.5, F + 20.0, 1.9, over=0.8, th=0.5, rows=6, seg=16)
    K("Gold").lathe([(0.0, 0.0), (0.35, 0.0), (0.18, 0.5), (0.25, 0.8), (0.0, 1.1)], tc + V(0, 0, cone_top - 0.3),
                    None, segments=8)
    pennant(K, tuple(tc + V(0, 0, cone_top + 0.6)), h=3.6, cloth="Crimson", length=3.4)
    W0.cbx(m, tc.x - tr, tc.x + tr, tc.y - tr, tc.y + tr, -1.0, F + 21.0)

    # Front: crimson banners, awnings over the windows, lanterns, the shield sign.
    face = Fr((0, hd, 0), 0)

    def banner_emblem(K, fr_, c):
        fr_.plate(K("Gold"), [(-0.5, 0.3), (0.5, 0.3), (0.5, -0.2), (0.0, -0.75), (-0.5, -0.2)], 0.14,
                  at=(c.x, c.y + 0.02, c.z))
        fr_.plate(K("Crimson"), [(-0.32, 0.16), (0.32, 0.16), (0.32, -0.15), (0.0, -0.5), (-0.32, -0.15)], 0.2,
                  at=(c.x, c.y + 0.03, c.z))

    for s in (-1, 1):
        banner(K, face, (s * 4.95, 0.45, top - 0.6), w=1.7, h=7.0, cloth="Crimson", trim="Gold", emblem=banner_emblem)
        awning(K, face, s * 8.6 - 2.9, s * 8.6 + 2.9, F + 11.2, 2.2, 1.1, keys=("Crimson", "Charcoal"), n=4)
    for s in (-1, 1):
        lamp_post(K, (s * 6.0, hd + 2.6, 0.0), h=6.6)
        W0.cbx(m, s * 6.0 - 0.6, s * 6.0 + 0.6, hd + 2.0, hd + 3.2, 0.0, 6.6)

    def sign_board(K, sf):
        for s in (-1, 1):
            a = sf.p(-s * 1.7, 0, -4.1)
            b = sf.p(s * 1.7, 0, -0.3)
            sword(K, a, b - a, length=(b - a).length + 0.3, blade="Steel", hilt="Gold", width=0.26, side=sf.d(0, 1, 0))
        shield_kite(K, sf, (0, 0, -1.6), w=2.6, h=3.2, face="Crimson", rim="Gold", emblem="Gold")

    hanging_sign(K, face, -12.6, F + 12.2, arm=4.4, chain=0.4, board=sign_board)

    # ---- interior
    W0.bx(K("Flags"), -ix, ix, -iy, iy, F - 0.3, F + 0.01)
    ceil = top - 1.0
    T = K("DarkWood")
    for x in (-9.0, -3.0, 3.0, 9.0):
        W0.bx(T, x - 0.55, x + 0.55, -iy, iy, ceil - 1.1, ceil, bevel=0.08)
        for s in (-1, 1):
            Fr((x, s * iy, 0), 0 if s < 0 else 180).bx(K("Trim"), -0.7, 0.7, 0.0, 0.7, ceil - 2.2, ceil - 1.1,
                                                       bevel=0.06)
    W0.bx(K("Timber"), -ix, ix, -iy, iy, ceil - 0.2, ceil)
    # A crimson carpet runner from the door to the counter.
    W0.bx(K("Gold"), -1.9, 1.9, -5.2, iy, F, F + 0.06)
    W0.bx(K("Velvet"), -1.6, 1.6, -5.2, iy, F, F + 0.1)
    # The counter at the back, a weapon wall and the shopkeeper.
    cy = -6.4
    counter(K, Fr((0, cy, F), 0), 9.0, 2.4, 3.4, body="DarkWood", top="Timber", panel="Timber", trim="Iron")
    W0.cbx(m, -4.75, 4.75, cy - 1.3, cy + 1.5, F, F + 3.4)
    ct = F + 3.4
    m.spot("Counter", (0, cy, ct))
    m.spot("Shopkeeper", (0, cy - 2.6, F), 0)
    K("Steel").ball((0.6, 0.66, 0.6), V(-2.6, cy, ct + 0.58), segments=12, rings=8)
    K("Gold").torus(0.6, 0.05, V(-2.6, cy, ct + 0.3), segments=12, sides=4)
    K("Iron").box((0.9, 0.15, 0.25), V(-2.6, cy + 0.6, ct + 0.65))
    sword(K, V(0.2, cy - 0.2, ct + 0.12), V(1, 0.15, 0), length=3.6, side=(0, 0, 1))
    books(K, Fr((3.6, cy, ct), 90), -0.4, 0.3, 0.0, depth=0.9, rng=rng, hmax=0.9)
    candle(K, (2.6, cy - 0.5, ct), h=0.8, holder="Iron")
    back = Fr((0, -iy, F), 0)
    back.bx(K("DarkWood"), -5.0, 5.0, 0.0, 0.3, 5.0, 11.5, bevel=0.08)
    back.bx(K("Velvet"), -4.6, 4.6, 0.2, 0.4, 5.4, 11.1)
    shield_kite(K, back, (0, 0.55, 9.4), w=2.8, h=3.4, face="Royal", rim="Gold", emblem="Gold")
    for s in (-1, 1):
        a = back.p(-s * 3.4, 0.7, 6.2)
        b = back.p(s * 2.6, 0.7, 11.0)
        sword(K, a, b - a, length=6.6, blade="Steel", hilt="Gold", width=0.36, side=(0, 1, 0))
        weapon_rack(K, back.sub((s * 9.0, 0, 0)), 5.6, h=6.0, rng=rng, kinds=("axe", "spear", "sword", "spear"))
    W0.cbx(m, -ix, -6.0, -iy, -iy + 1.0, F, F + 6.4)
    W0.cbx(m, 6.0, ix, -iy, -iy + 1.0, F, F + 6.4)
    # Armour on a dais along the left wall.
    W0.bx(K("Trim"), -ix, -ix + 3.0, -8.4, 8.4, F, F + 0.6, bevel=0.08)
    W0.cbx(m, -ix, -ix + 3.0, -8.4, 8.4, F, F + 0.6)
    for i, y in enumerate((-6.3, -2.1, 2.1, 6.3)):
        armour_stand(K, Fr((-ix + 1.5, y, F + 0.6), -90), plate=("Steel", "DarkSteel")[i % 2],
                     trim=("Gold", "Iron")[i % 2], cloth=("Crimson", "Royal")[i % 2])
        W0.cbx(m, -ix + 0.6, -ix + 2.4, y - 0.9, y + 0.9, F + 0.6, F + 6.3)
    for y in (-8.2, 8.2):
        W0.lathe(K("Iron"), [(0.0, 0.0), (0.4, 0.0), (0.3, 0.2), (0.12, 0.4), (0.1, 3.4), (0.0, 3.4)],
                 (-ix + 1.5, y, F + 0.6), seg=8)
        candle(K, (-ix + 1.5, y, F + 4.0), h=1.0, holder="Iron")
    # A wall of shields above a long weapon rack on the right wall.
    right = Fr((ix, 0, F), 90)
    weapon_rack(K, right.sub((0.0, 0, 0)), 14.0, h=5.0, rng=rng, kinds=("sword", "sword", "axe", "spear", "sword"))
    W0.cbx(m, ix - 1.0, ix, -7.2, 7.2, F, F + 5.4)
    faces = ("Crimson", "Royal", "Charcoal")
    for i, u in enumerate((-6.0, -2.0, 2.0, 6.0)):
        if i % 2 == 0:
            shield_round(K, right.p(u, 0.3, 7.6), right.d(0, 1, 0), r=1.4, face=faces[i % 3], rim="Iron", boss="Gold")
        else:
            shield_kite(K, right, (u, 0.3, 8.2), w=2.2, h=2.8, face=faces[i % 3], rim="Gold", emblem="Gold")
    for i, u in enumerate((-4.0, 0.0, 4.0)):
        shield_round(K, right.p(u, 0.3, 10.4), right.d(0, 1, 0), r=1.1, face=faces[(i + 1) % 3], rim="Gold",
                     boss="Iron")
    # The velvet display table in the middle, laid with weapons and a helmet.
    dt = Fr((5.0, 1.0, F), 90)
    table(K, dt, 6.0, 3.0, 3.0, key="DarkWood", top="DarkWood")
    dt.bx(K("Velvet"), -2.9, 2.9, -1.2, 1.2, 3.0, 3.08)
    dt.bx(K("Gold"), -2.95, 2.95, -1.25, 1.25, 2.98, 3.03)
    for i, (x, y) in enumerate(((-2.0, -0.7), (-2.2, 0.3))):
        sword(K, dt.p(x, y, 3.2), dt.d(1, 0.05, 0), length=4.0, side=(0, 0, 1), hilt=("Gold", "Iron")[i])
    axe(K, dt.p(-2.2, 0.9, 3.25), dt.d(1, -0.1, 0), length=2.6)
    K("DarkSteel").ball((0.62, 0.68, 0.6), dt.p(1.9, 0.0, 3.6), segments=12, rings=8)
    K("Gold").horn(dt.p(1.9, 0.0, 4.15), (0, 0, 1), 0.7, 0.14, segments=6, steps=3)
    W0.cbx(m, 3.5, 6.5, -2.0, 4.0, F, F + 3.0)
    # Spear barrels by the door and window displays.
    for bx_ in (-ix + 1.3, ix - 1.3):
        barrel(K, V(bx_, iy - 3.8, F), V(bx_, iy - 3.8, F + 2.4), r=0.9, key="Timber")
        for k in range(5):
            a = TAU * k / 5
            p0 = V(bx_ + math.cos(a) * 0.35, iy - 3.8 + math.sin(a) * 0.35, F + 0.6)
            p1 = p0 + V(math.cos(a) * 0.4, math.sin(a) * 0.4, 6.0)
            K("Timber").cylinder(0.07, 0.07, p0, p1, segments=5)
            K("Steel").lathe([(0.0, 0.0), (0.16, 0.1), (0.2, 0.35), (0.0, 1.0)], p1, p1 + (p1 - p0).normalized() * 0.9,
                             segments=4)
        W0.cbx(m, bx_ - 1.0, bx_ + 1.0, iy - 4.8, iy - 2.8, F, F + 2.6)
    for s in (-1, 1):
        armour_stand(K, Fr((s * 8.6, iy - 1.4, F), 180), plate="Steel", trim="Gold", cloth="Crimson")
        W0.cbx(m, s * 8.6 - 1.0, s * 8.6 + 1.0, iy - 2.3, iy, F, F + 6.2)
    # Wagon-wheel chandeliers and hanging banners.
    for y in (-2.0, 5.0):
        wagon_chandelier(K, (0.0, y, F + 9.6), ceil - 1.1, r=2.4)
    for x in (-9.0, 9.0):
        bf = Fr((x, 0.0, 0), 90)
        banner(K, bf, (0, -0.6, ceil - 1.2), w=1.8, h=4.8, cloth="Royal" if x < 0 else "Crimson", trim="Gold",
               emblem=banner_emblem)
    for side, fr_ in (("left", Fr((-ix, 0, F), -90)), ("right", right)):
        for u in (-10.0, 10.0):
            sconce(K, fr_, u, 7.0, metal="Iron")
    return m


# --------------------------------------------------------------------------------------------------------------------
# 5. The alchemist: a crooked storybook shop under a steep blue slate roof, with a cross gable over a bay window
# full of glowing potions, sage plaster and a chimney puffing green smoke. Inside: a bubbling cauldron, shelves of
# glowing bottles, a copper distillery, apothecary drawers and bundles of herbs hanging from the rafters.

POTIONS = ("PotionG", "PotionP", "PotionB", "PotionR", "PotionY")


def herb_bundle(K, at, ceil, rng):
    x, y, z = at
    rod(K("Rope"), V(x, y, z), V(x, y, ceil), 0.03, seg=4)
    key = rng.choice(("HerbA", "HerbB", "HerbC"))
    K(key).lathe([(0.0, 0.0), (0.32, 0.25), (0.3, 0.8), (0.12, 1.0), (0.0, 1.0)], V(x, y, z - 1.3), V(x, y, z),
                 segments=6)
    K("Rope").torus(0.12, 0.04, V(x, y, z - 0.15), segments=6, sides=3)


def merchant_alchemist():
    m = G.Model("MerchantAlchemist", "Building", meta={"Role": "Shop", "Tier": "CityInner", "Enterable": True})
    K = Kit(m,
            Sage=S((196, 212, 174), "Plaster"),
            GreenWood=S((58, 92, 66), "Wood"),
            Brew=S((120, 255, 110), "Neon", glow={"range": 26, "brightness": 2.2}),
            Smoke=S((150, 240, 140), "Neon"),
            Fire=S((255, 120, 40), "Neon", glow={"range": 10, "brightness": 1.2}),
            Burner=S((255, 130, 50), "Neon"),
            PotionG=S((110, 240, 110), "Neon"),
            PotionP=S((200, 110, 255), "Neon"),
            PotionB=S((90, 190, 255), "Neon"),
            PotionR=S((255, 90, 110), "Neon"),
            PotionY=S((255, 220, 90), "Neon"),
            Shelfglow=S((140, 255, 150), "Neon", glow={"range": 18, "brightness": 1.0}),
            GlassGreen=S((150, 210, 160), "Glass", transparency=0.45),
            HerbA=S((96, 140, 70), "Grass"),
            HerbB=S((150, 120, 70), "Grass"),
            HerbC=S((130, 100, 150), "Grass"),
            Brick=S((136, 70, 52), "Brick"),
            FlowerA=S((200, 120, 230), "SmoothPlastic"),
            FlowerB=S((250, 230, 120), "SmoothPlastic"),
            Brass=S((214, 170, 80), "Metal"),
            Eye=S((240, 236, 220), "SmoothPlastic"),
            Pupil=S((40, 120, 60), "SmoothPlastic"))
    rng = random.Random(51)
    F = FLOOR
    hw, hd, t = 12.0, 12.0, 1.2
    ix, iy = hw - t, hd - t
    zw = F + 12.0  # eaves
    slope = 1.15
    fr = wall_frames(hw, hd, t)

    foundation(K, m, hw, hd, F)
    door = Opening("door", 5.2, 4.8, F, F + 7.4, leaf="GreenWood", straps="Brass", stones=7)
    bay = Opening("doorrect", -5.0, 6.0, F + 1.6, F + 8.4, leaves=False)
    build_wall(K, m, fr["front"], -hw, hw, F, zw, t, [door, bay])
    wkw = dict(glass="GlassGreen", bars="Timber", trim="Timber", keystone=False, shutters="GreenWood",
               shutter_trim="Timber", frame_w=0.4, flowers=True, jambs=False)
    build_wall(K, m, fr["back"], -hw, hw, F, zw, t, [Opening("rect", u, 2.6, F + 5.0, F + 9.0, **wkw)
                                                      for u in (-5.5, 5.5)])
    build_wall(K, m, fr["left"], -iy, iy, F, zw, t, [Opening("rect", u, 2.6, F + 5.0, F + 9.0, **wkw)
                                                      for u in (-4.5, 5.0)])
    build_wall(K, m, fr["right"], -iy, iy, F, zw, t, [Opening("rect", 0.0, 2.6, F + 5.0, F + 9.0, **wkw)])
    plinth_course(K, hw, hd, F, F + 0.9, gaps=[(2.8, 7.6), (-8.0, -2.0)])
    quoins(K, hw, hd, F + 0.9, zw - 0.3, h=1.8, long=2.0, short=1.2)
    steps(K, m, 2.4, 8.0, hd + 0.5, top=F, grow=0.3)

    # A tall front gable: steep slate roof (ridge front to back), sage-plaster gables jettied out over the walls on
    # a carved beam, framed in timber, with small curtained windows, a round window and a hoist beam at the apex.
    rf = Fr((0, 0, 0), 90)
    jet = 0.7
    roof = gable_roof(K("Roof"), rf, hw, 2 * hd + 2 * jet + 2.6, zw, slope, over=1.5, th=0.7, rows=9, lip=0.24)
    gable_cols(m, rf, hw, 2 * hd + 2 * jet + 2.6, zw, slope, over=1.5)
    ridge = roof["ridge"]
    rf.cyl(K("RoofTrim"), 0.4, 0.4, (-hd - jet - 1.4, 0, ridge + 0.1), (hd + jet + 1.4, 0, ridge + 0.1), seg=8)
    for sgn in (1, -1):
        gy = sgn * (hd + jet - 0.5)
        gable_end(K("Sage"), rf, hw + 0.2, zw, slope, 1.0, gy)
        bargeboards(K("Timber"), rf, hw, zw, slope, 1.5, sgn * (hd + jet + 1.25), roof["thv"])
        gf = Fr((0, sgn * (hd + jet), 0), 0 if sgn > 0 else 180)
        T_ = K("Timber")
        gf.bx(T_, -hw - 0.4, hw + 0.4, -jet - 0.1, 0.35, zw - 0.6, zw + 0.4, bevel=0.07)
        for x in (-hw + 0.6, -6.5, 6.5, hw - 0.6):
            stroke(T_, gf.p(x, -jet - 0.5, zw - 2.2), gf.p(x, -0.2, zw - 0.6), V(1, 0, 0), 0.45, 0.45)
        for x in (-8.0, -2.4, 2.4, 8.0):
            ztop = zw + (hw - abs(x)) * slope - 0.6
            gf.bx(T_, x - 0.25, x + 0.25, -0.05, 0.3, zw + 0.4, ztop, bevel=0.05)
        for x0, x1 in ((-8.0, -2.4), (8.0, 2.4)):
            stroke(T_, gf.p(x0, 0.12, zw + 0.5), gf.p(x1, 0.12, zw + 3.3), V(0, 1, 0), 0.4, 0.3)
            stroke(T_, gf.p(x1, 0.12, zw + 0.5), gf.p(x0, 0.12, zw + 3.3), V(0, 1, 0), 0.4, 0.3)
        gf.bx(T_, -8.0, 8.0, -0.05, 0.3, zw + 3.3, zw + 3.7, bevel=0.05)
        gf.bx(T_, -2.4, 2.4, -0.05, 0.3, zw + 9.4, zw + 9.8, bevel=0.05)
        for x in (-5.2, 5.2):
            gf.plate(K("GlassGreen"), [(x - 0.9, zw + 4.6), (x + 0.9, zw + 4.6), (x + 0.9, zw + 7.0),
                                       (x - 0.9, zw + 7.0)], 0.12, at=(0, -0.05, 0))
            gf.bx(K("Crimson"), x - 0.9, x + 0.9, -0.6, -0.45, zw + 4.6, zw + 7.0)
            gf.bx(T_, x - 1.2, x + 1.2, -0.1, 0.35, zw + 4.3, zw + 4.6, bevel=0.04)
            gf.bx(T_, x - 1.2, x + 1.2, -0.1, 0.3, zw + 7.0, zw + 7.3, bevel=0.04)
            for xx in (x - 1.05, x, x + 1.05):
                gf.bx(T_, xx - 0.1, xx + 0.1, -0.1, 0.25, zw + 4.6, zw + 7.0)
            gf.bx(K("GreenWood"), x - 2.1, x - 1.2, 0.0, 0.25, zw + 4.4, zw + 7.2, bevel=0.03)
            gf.bx(K("GreenWood"), x + 1.2, x + 2.1, 0.0, 0.25, zw + 4.4, zw + 7.2, bevel=0.03)
        gf.plate(K("GlassGreen"), circle_outline(1.2, 12, 0, zw + 7.4), 0.15)
        gf.torus(T_, 1.25, 0.2, (0, 0.05, zw + 7.4), r=(90, 0, 0), seg=12, sides=4)
        stroke(T_, gf.p(-1.2, 0.08, zw + 7.4), gf.p(1.2, 0.08, zw + 7.4), V(0, 1, 0), 0.14, 0.2)
        stroke(T_, gf.p(0, 0.08, zw + 6.2), gf.p(0, 0.08, zw + 8.6), V(0, 1, 0), 0.14, 0.2)
    # A hoist beam at the front apex with a pulley and a rope.
    hb = V(0, hd + jet + 0.2, zw + 11.0)
    K("Timber").box((0.55, 3.0, 0.55), hb + V(0, 1.0, 0))
    K("Iron").torus(0.3, 0.07, hb + V(0, 2.2, -0.5), r=G.rot(0, 90, 0), segments=10, sides=4)
    rod(K("Rope"), hb + V(0, 2.2, -0.8), hb + V(0, 2.2, -3.6), 0.04)
    W0.cbx(m, -hw - 0.4, hw + 0.4, hd - 0.2, hd + jet, zw - 0.6, zw + 0.4)

    # The bay window: a projecting glazed bay with a slate roof, glowing potions inside.
    bayf = Fr((-5.0, hd, 0), 0)
    bw, bd = 3.3, 2.2
    bayf.bx(K("Trim"), -bw, bw, -0.2, bd, F - 1.0, F + 1.6, bevel=0.1)
    bayf.bx(K("Stone"), -bw + 0.1, bw - 0.1, -0.2, bd - 0.1, F + 1.6, F + 2.2, bevel=0.06)
    for x0, x1 in ((-bw + 0.2, bw - 0.2),):
        bayf.plate(K("GlassGreen"), [(x0, F + 2.2), (x1, F + 2.2), (x1, F + 8.0), (x0, F + 8.0)], 0.1,
                   at=(0, bd - 0.2, 0))
    for s in (-1, 1):
        Fr(bayf.p(s * (bw - 0.15), bd / 2 - 0.1, 0), 90).plate(K("GlassGreen"), [(-bd / 2, F + 2.2), (bd / 2, F + 2.2),
                                                                               (bd / 2, F + 8.0), (-bd / 2, F + 8.0)],
                                                              0.1)
    for x in (-bw + 0.1, -1.1, 1.1, bw - 0.1):
        bayf.bx(K("Timber"), x - 0.18, x + 0.18, bd - 0.35, bd, F + 2.2, F + 8.0)
    for s in (-1, 1):
        bayf.bx(K("Timber"), s * bw - 0.18, s * bw + 0.18, -0.1, bd, F + 2.2, F + 8.0)
    for z in (F + 5.6,):
        bayf.bx(K("Timber"), -bw, bw, bd - 0.32, bd + 0.02, z - 0.12, z + 0.12)
    bayf.bx(K("Timber"), -bw - 0.2, bw + 0.2, -0.2, bd + 0.2, F + 8.0, F + 8.6, bevel=0.06)
    bayf.box(K("Roof"), (2 * bw + 0.8, 2.9, 0.35), (0, bd * 0.5 + 0.1, F + 9.3), r=(-28, 0, 0))
    bayf.bx(K("Trim"), -bw, bw, -0.2, 0.3, F + 8.6, F + 10.4)
    W0.cbx(m, -5.0 - bw, -5.0 + bw, hd - 0.2, hd + bd, F - 1.0, F + 9.0)
    awning(K, Fr((5.2, hd, 0), 0), -3.0, 3.0, F + 11.2, 1.8, 0.9, keys=("GreenWood", "Canvas"), n=4)
    # A crooked chimney through the roof with green smoke, herb planters, lanterns, the flask sign.
    chx, chy = -6.0, -3.0
    cz0 = zw + (hw - abs(chx)) * slope - 1.0
    W0.bx(K("Brick"), chx - 1.2, chx + 1.2, chy - 1.0, chy + 1.0, cz0, cz0 + 5.0, bevel=0.08)
    Fr((chx + 0.25, chy, cz0 + 5.0), 0).box(K("Brick"), (2.2, 1.8, 3.0), (0, 0, 1.4), r=(0, 8, 0), bevel=0.08)
    Fr((chx + 0.55, chy, cz0 + 8.0), 0).box(K("Trim"), (2.8, 2.4, 0.5), (0, 0, 0), r=(0, 8, 0), bevel=0.06)
    K("Brick").cylinder(0.5, 0.4, V(chx + 0.7, chy, cz0 + 8.2), V(chx + 0.8, chy, cz0 + 9.4), segments=8)
    for k, (dx, dz, r) in enumerate(((0.9, 10.4, 0.6), (1.5, 11.6, 0.8), (2.4, 13.0, 1.0))):
        K("Smoke").ico(r, V(chx + dx, chy + 0.2 * k, cz0 + dz), subdivisions=1)
    face = Fr((0, hd, 0), 0)
    for s in (-1, 1):
        wall_lantern(K, face, 5.2 + s * 3.4, F + 5.4)
    for x in (-10.4, 10.2):
        W0.bx(K("Timber"), x - 1.0, x + 1.0, hd + 0.2, hd + 1.8, 0.0, 1.4, bevel=0.06)
        for k in range(4):
            K(("HerbA", "HerbC", "HerbA", "HerbB")[k]).ico((0.45, 0.45, 0.6), V(x - 0.6 + k * 0.4, hd + 1.0,
                                                                                1.6 + (k % 2) * 0.3), subdivisions=1)
        W0.cbx(m, x - 1.0, x + 1.0, hd + 0.2, hd + 1.8, 0.0, 1.4)

    def sign_board(K, sf):
        # A round-bottomed flask with glowing green liquid.
        sf.lathe(K("GlassGreen"), [(0.0, 0.0), (1.0, 0.1), (1.35, 0.6), (1.3, 1.2), (0.8, 1.75), (0.38, 2.0),
                                   (0.36, 3.0), (0.48, 3.15), (0.0, 3.15)], (0, 0, -4.0), seg=12)
        sf.lathe(K("Brew"), [(0.0, 0.0), (0.9, 0.12), (1.22, 0.6), (1.18, 1.05), (0.0, 1.05)], (0, 0, -3.9), seg=12)
        sf.cyl(K("LightWood"), 0.3, 0.36, (0, 0, -0.95), (0, 0, -0.55), seg=8)
        for k in range(3):
            sf.ball(K("Smoke"), 0.18 + 0.06 * k, (0.2 * k, 0, -0.2 + 0.5 * k), seg=8, rings=5)
        sf.torus(K("Brass"), 0.42, 0.06, (0, 0, -1.2), seg=10, sides=4)

    hanging_sign(K, face, 9.6, F + 9.0, arm=3.8, chain=0.4, board=sign_board)

    # ---- interior: dark planks, rafters hung with herbs, the cauldron, shelves of potions, the distillery.
    W0.bx(K("Floor"), -ix, ix, -iy, iy, F - 0.3, F + 0.01)
    wainscot(K, ix, iy, F, 2.8, key="GreenWood", rail="Timber", gaps=[(2.8, 7.6), (-8.0, -2.0)])
    rug(K, Fr((0, 0.4, F)), 4.4, 0, "GreenWood", "Timber", round_=True)
    # A planked ceiling on heavy beams with braces down the walls.
    ceil = F + 11.0
    W0.bx(K("Floor"), -ix, ix, -iy, iy, ceil, ceil + 0.4)
    for x in (-8.0, -2.5, 2.5, 8.0):
        tf = Fr((x, 0, 0), 90)
        tf.bx(K("Timber"), -iy, iy, -0.45, 0.45, ceil - 0.9, ceil, bevel=0.07)
        for s in (-1, 1):
            stroke(K("Timber"), tf.p(s * (iy - 0.1), 0, ceil - 3.4), tf.p(s * (iy - 2.4), 0, ceil - 0.8),
                   tf.d(0, 1, 0), 0.45, 0.45)
    for y in (-5.4, 0.4, 5.6):
        W0.bx(K("Timber"), -ix, ix, y - 0.3, y + 0.3, ceil - 0.5, ceil)
    for x in (-8.0, -2.5, 2.5, 8.0):
        for y in (-7.5, -4.0, 4.0, 7.5):
            if rng.random() < 0.85:
                herb_bundle(K, (x + rng.uniform(-0.6, 0.6), y + rng.uniform(-0.4, 0.4), F + 10.2 - rng.uniform(0, 0.6)),
                            F + 10.6, rng)
    for (x, y) in ((-5.0, 0.0), (5.0, 0.0), (0.0, -6.0), (0.0, 6.0)):
        hanging_lantern(K, (x, y, F + 8.6), F + 10.6)

    # The cauldron: a stone hearth ring with fire, an iron pot of glowing brew, a hood and flue to the chimney.
    cc = V(0.0, 0.4, F)
    K("Trim").lathe([(1.4, 0.0), (2.4, 0.0), (2.4, 0.7), (2.1, 0.9), (1.5, 0.9), (1.4, 0.7)], cc, None, segments=10)
    for k in range(7):
        a = TAU * k / 7
        K("Fire").ico(0.42, cc + V(math.cos(a) * 0.9, math.sin(a) * 0.9, 0.35), subdivisions=1)
    for k in range(5):
        a = TAU * k / 5 + 0.3
        K("Burner").horn(cc + V(math.cos(a) * 0.9, math.sin(a) * 0.9, 0.5), (0, 0, 1), 1.0, 0.3, segments=5, steps=3)
    K("Iron").lathe([(0.0, 0.0), (0.9, 0.05), (1.6, 0.5), (1.8, 1.2), (1.7, 1.9), (1.45, 2.2), (1.6, 2.4),
                     (1.6, 2.55), (1.35, 2.55), (1.3, 2.3), (0.0, 2.3)], cc + V(0, 0, 0.9), None, segments=14)
    for k in range(3):
        a = TAU * k / 3 + 0.4
        K("Iron").cylinder(0.14, 0.1, cc + V(math.cos(a) * 1.2, math.sin(a) * 1.2, 1.2),
                           cc + V(math.cos(a) * 1.4, math.sin(a) * 1.4, 0.4), segments=5)
    K("Brew").cylinder(1.38, 1.38, cc + V(0, 0, 3.0), cc + V(0, 0, 3.22), segments=14)
    for k in range(9):
        a = rng.uniform(0, TAU)
        rr = rng.uniform(0.2, 1.1)
        K("Brew").ball(rng.uniform(0.12, 0.3), cc + V(math.cos(a) * rr, math.sin(a) * rr, 3.3), segments=6, rings=4)
    for k in range(4):
        K("Smoke").ball(0.25 + 0.08 * k, cc + V(0.2 * math.sin(k), 0.15 * k, 4.0 + 0.9 * k), segments=6, rings=4)
    K("Timber").cylinder(0.08, 0.08, cc + V(0.6, -0.3, 3.0), cc + V(1.9, -0.6, 5.2), segments=5)
    K("Copper").lathe([(1.9, 0.0), (1.9, 0.15), (0.5, 1.6), (0.5, 1.8)], cc + V(0, 0, 7.2), None, segments=12)
    K("Copper").cylinder(0.5, 0.5, cc + V(0, 0, 9.0), V(chx, chy, cz0 + 0.2), segments=8)
    for k in range(3):
        a = TAU * k / 3
        rod(K("Iron"), cc + V(math.cos(a) * 1.85, math.sin(a) * 1.85, 7.25), cc + V(0, 0, 10.0), 0.04, seg=4)
    W0.cbx(m, -2.4, 2.4, cc.y - 2.4, cc.y + 2.4, F, F + 3.5)

    # The counter at the back with jars and scales; apothecary drawers and potion shelves behind.
    cy = -6.0
    counter(K, Fr((0, cy, F), 0), 8.6, 2.2, 3.4, body="GreenWood", top="Timber", panel="Timber", trim="Brass")
    W0.cbx(m, -4.55, 4.55, cy - 1.2, cy + 1.4, F, F + 3.4)
    ct = F + 3.4
    m.spot("Counter", (0, cy, ct))
    m.spot("Shopkeeper", (0, cy - 2.5, F), 0)
    K("Stone").lathe([(0.0, 0.0), (0.55, 0.0), (0.6, 0.5), (0.45, 0.65), (0.0, 0.35)], V(-2.8, cy, ct), None,
                     segments=10)
    K("Timber").cylinder(0.1, 0.14, V(-2.7, cy, ct + 0.4), V(-2.4, cy + 0.2, ct + 1.3), segments=6)
    bottle(K, "GlassGreen", (2.6, cy - 0.1, ct), r=0.55, h=1.6, kind=2, cork="Timber", seg=10)
    for k in range(3):  # pickled eyes in the big jar
        p = V(2.6 + 0.2 * math.cos(k * 2), cy - 0.1 + 0.2 * math.sin(k * 2), ct + 0.5 + 0.3 * k)
        K("Eye").ball(0.18, p, segments=8, rings=5)
        K("Pupil").ball(0.08, p + V(0, 0.15, 0.02), segments=6, rings=4)
    for i, x in enumerate((0.4, 0.9, 1.3)):
        bottle(K, POTIONS[i], (x, cy + 0.3, ct), r=0.2, h=0.8, kind=1)
    candle(K, (-4.0, cy - 0.4, ct), h=0.8, holder="Brass")
    back = Fr((0, -iy, F), 0)
    db = back.sub((0, 0, 0))
    db.bx(K("GreenWood"), -3.2, 3.2, 0.0, 1.3, 0.0, 8.6, bevel=0.06)
    db.bx(K("Timber"), -3.4, 3.4, -0.05, 1.5, 8.6, 9.0, bevel=0.06)
    for r_ in range(6):
        for c_ in range(5):
            x = -2.6 + c_ * 1.3
            z = 0.8 + r_ * 1.3
            db.bx(K("Timber"), x - 0.55, x + 0.55, 1.25, 1.42, z - 0.5, z + 0.5, bevel=0.04)
            db.ball(K("Brass"), 0.1, (x, 1.5, z), seg=6, rings=4)
    W0.cbx(m, -3.4, 3.4, -iy, -iy + 1.5, F, F + 9.0)
    pot_keys = POTIONS + ("GlassGreen",)
    for s in (-1, 1):
        sf = back.sub((s * 7.0, 0, 0))
        tops = shelves(K, sf, 6.6, 9.0, d=1.2, levels=5, key="GreenWood")
        for z in tops:
            x = -3.0
            while x < 2.9:
                r = rng.uniform(0.16, 0.26)
                bottle(K, rng.choice(pot_keys), sf.p(x + r, 0.6, z), r=r, h=rng.uniform(0.6, 1.1), kind=rng.randrange(3))
                x += 2 * r + rng.uniform(0.1, 0.4)
        W0.cbx(m, s * 7.0 - 3.4, s * 7.0 + 3.4, -iy, -iy + 1.3, F, F + 9.3)
    # Right wall: tall potion shelves with a light of their own, and a lectern with the recipe book.
    right = Fr((ix, 0, F), 90)
    for u in (-6.0, 6.0):
        sf = right.sub((u, 0, 0))
        tops = shelves(K, sf, 5.4, 9.0, d=1.1, levels=5, key="GreenWood")
        for z in tops:
            x = -2.4
            while x < 2.3:
                r = rng.uniform(0.16, 0.24)
                bottle(K, rng.choice(pot_keys), sf.p(x + r, 0.55, z), r=r, h=rng.uniform(0.6, 1.0), kind=rng.randrange(3))
                x += 2 * r + rng.uniform(0.1, 0.4)
        W0.cbx(m, ix - 1.2, ix, -u - 2.8, -u + 2.8, F, F + 9.3)
    K("Shelfglow").ico(0.3, V(ix - 0.5, 6.0, F + 9.6), subdivisions=1)
    K("Shelfglow").ico(0.3, V(ix - 0.5, -6.0, F + 9.6), subdivisions=1)
    lec = Fr((7.6, 0.4, F), -90)
    lec.lathe(K("GreenWood"), [(0.0, 0.0), (0.8, 0.0), (0.3, 0.2), (0.22, 3.2), (0.0, 3.2)], (0, 0, 0), seg=8)
    lec.box(K("Timber"), (1.8, 1.3, 0.2), (0, 0, 3.4), r=(-25, 0, 0))
    for s in (-1, 1):
        lec.box(K("Paper"), (0.8, 1.1, 0.12), (s * 0.42, 0.05, 3.55), r=(-25, -s * 6, 0))
    W0.cbx(m, 6.8, 8.4, -0.4, 1.2, F, F + 3.4)
    # Left wall: the distillery on a workbench - a copper still over a burner, a swan neck, a coiled condenser and
    # flasks catching the drips.
    left = Fr((-ix, 0, F), -90)
    wb = left.sub((0.0, 1.3, 0))
    wb.bx(K("Timber"), -5.5, 5.5, -1.3, 1.3, 2.75, 3.1, bevel=0.06)
    for x in (-5.0, 5.0):
        for y in (-1.0, 1.0):
            wb.bx(K("Timber"), x - 0.2, x + 0.2, y - 0.2, y + 0.2, 0.0, 2.75)
    wb.bx(K("Timber"), -5.0, 5.0, -1.0, 1.0, 0.6, 0.8)
    W0.cbx(m, -ix, -ix + 2.6, -5.5, 5.5, F, F + 3.1)
    still = wb.p(2.4, 0, 3.1)
    K("Brick").box((1.8, 1.8, 1.1), still + V(0, 0, 0.55))
    K("Burner").gem(0.35, still + V(0, 0.9, 0.5), facets=4, height=1.0)
    K("Copper").lathe([(0.0, 0.0), (0.7, 0.05), (0.95, 0.5), (0.85, 1.0), (0.35, 1.4), (0.22, 1.9), (0.0, 1.9)],
                      still + V(0, 0, 1.1), None, segments=12)
    neck_top = still + V(0, 0, 3.0)
    coil = wb.p(-1.4, 0, 3.1)
    K("Copper").tube([neck_top, neck_top + V(0, 0, 0.5), (neck_top + coil) / 2 + V(0, 0, 1.6),
                      coil + V(0, 0, 3.6)], 0.12, segments=6)
    for k in range(5):
        K("Copper").torus(0.55, 0.09, coil + V(0, 0, 1.2 + 0.45 * k), segments=12, sides=4)
    K("Timber").cylinder(0.75, 0.75, coil + V(0, 0, 0.05), coil + V(0, 0, 1.0), segments=10)
    bottle(K, "PotionG", tuple(coil + V(0.6, 0.6, 0)), r=0.35, h=0.9, kind=1, cork=None)
    for i, x in enumerate((-3.4, -4.1, -4.7)):
        p = wb.p(x, rng.uniform(-0.5, 0.4), 3.1)
        bottle(K, POTIONS[i + 1], tuple(p), r=0.24, h=rng.uniform(0.8, 1.2), kind=1)
    K("Stone").lathe([(0.0, 0.0), (0.45, 0.0), (0.5, 0.4), (0.35, 0.5), (0.0, 0.3)], wb.p(0.4, 0.4, 3.1), None,
                     segments=8)
    # Plants, a herb barrel by the door, and the bay window's tiers of glowing potions.
    for (x, y) in ((-9.2, 9.4), (9.6, 9.6)):
        potted_plant(K, (x, y, F), r=0.7, pot="Brick", seed=int(x))
        W0.cbx(m, x - 0.8, x + 0.8, y - 0.8, y + 0.8, F, F + 2.4)
    barrel(K, V(9.6, 6.8, F), V(9.6, 6.8, F + 2.4), r=0.85, key="LightWood")
    for k in range(5):
        K(("HerbA", "HerbB", "HerbC")[k % 3]).lathe([(0.0, 0.0), (0.25, 0.3), (0.2, 1.0), (0.0, 1.0)],
                                                    V(9.6 + 0.35 * math.cos(k * 1.3), 6.8 + 0.35 * math.sin(k * 1.3),
                                                      F + 2.2), None, segments=5)
    W0.cbx(m, 8.7, 10.5, 5.9, 7.7, F, F + 2.6)
    for i, (z, dy) in enumerate(((F + 2.2, 1.6), (F + 3.4, 0.9), (F + 4.6, 0.2))):
        bayf.bx(K("GreenWood"), -bw + 0.3, bw - 0.3, dy - 0.5, dy + 0.4, z - 0.25, z)
        x = -bw + 0.6
        while x < bw - 0.6:
            r = rng.uniform(0.18, 0.26)
            bottle(K, rng.choice(POTIONS), tuple(bayf.p(x + r, dy, z)), r=r, h=rng.uniform(0.7, 1.0), kind=rng.randrange(3))
            x += 2 * r + rng.uniform(0.1, 0.3)
    W0.cbx(m, -5.0 - bw, -5.0 + bw, iy - 1.0, hd, F, F + 2.2)
    return m



def column(K, at, h, r=0.8, shaft="Stone", trim="Trim", cap=None, seg=12):
    """A classical column standing on `at`: square plinth, moulded base, tapering shaft, capital and abacus."""
    x, y, z = at
    W0.bx(K(trim), x - r * 1.35, x + r * 1.35, y - r * 1.35, y + r * 1.35, z, z + 0.5, bevel=0.06)
    W0.lathe(K(trim), [(r * 1.25, 0.0), (r * 1.25, 0.25), (r * 1.05, 0.45), (r * 1.1, 0.6), (r, 0.75), (0.0, 0.75)],
             (x, y, z + 0.5), seg=seg)
    W0.lathe(K(shaft), [(r, 0.0), (r * 0.98, 0.1), (r * 0.86, 0.96), (r * 0.9, 1.0), (0.0, 1.0)], (x, y, z + 1.25),
             (x, y, z + h - 1.3), seg=seg)
    W0.lathe(K(cap or trim), [(r * 0.9, 0.0), (r * 1.0, 0.15), (r * 1.3, 0.75), (0.0, 0.75)], (x, y, z + h - 1.3),
             seg=seg)
    W0.bx(K(trim), x - r * 1.45, x + r * 1.45, y - r * 1.45, y + r * 1.45, z + h - 0.55, z + h, bevel=0.06)


def display_case(K, m, at, rz=0.0, w=2.6, d=1.8, h=3.0, gem="GemC", seed=1):
    """A mahogany plinth with a glass case on top: a velvet cushion, a glowing gem and gold jewellery."""
    f = Fr(at, rz)
    rng = random.Random(seed)
    f.bx(K("Mahogany"), -w / 2, w / 2, -d / 2, d / 2, 0.0, h, bevel=0.08)
    f.bx(K("Gold"), -w / 2 - 0.08, w / 2 + 0.08, -d / 2 - 0.08, d / 2 + 0.08, h - 0.2, h, bevel=0.04)
    f.bx(K("Gold"), -w / 2 - 0.08, w / 2 + 0.08, -d / 2 - 0.08, d / 2 + 0.08, 0.0, 0.25)
    f.bx(K("Crimson"), -w / 2 + 0.25, w / 2 - 0.25, -d / 2 + 0.25, d / 2 - 0.25, h, h + 0.25, bevel=0.08)
    f.bx(K("Glass"), -w / 2 + 0.05, w / 2 - 0.05, -d / 2 + 0.05, d / 2 - 0.05, h, h + 1.7)
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.bx(K("Gold"), sx * (w / 2 - 0.05) - 0.06, sx * (w / 2 - 0.05) + 0.06, sy * (d / 2 - 0.05) - 0.06,
                 sy * (d / 2 - 0.05) + 0.06, h, h + 1.75)
    f.bx(K("Gold"), -w / 2, w / 2, -d / 2, d / 2, h + 1.7, h + 1.82)
    f.gem(K(gem), 0.32, (0, 0, h + 0.62), facets=8, height=1.1)
    f.lathe(K("Gold"), [(0.0, 0.0), (0.3, 0.0), (0.12, 0.1), (0.0, 0.12)], (0, 0, h + 0.25), seg=8)
    for k in range(3):
        a = rng.uniform(0, TAU)
        p = (math.cos(a) * w * 0.3, math.sin(a) * d * 0.25, h + 0.32)
        f.torus(K("Gold"), 0.16, 0.05, p, r=(90, 0, math.degrees(a)), seg=10, sides=4)
    m.collider((w, d, h + 1.8), f.p(0, 0, (h + 1.8) / 2), r=(0, 0, rz))


def crown(K, at, r=0.7, gem="GemR"):
    x, y, z = at
    K("Gold").lathe([(r, 0.0), (r * 1.05, 0.35), (r * 0.98, 0.42), (0.0, 0.42)], V(x, y, z), None, segments=16)
    for k in range(8):
        a = TAU * k / 8
        K("Gold").horn(V(x + math.cos(a) * r * 0.95, y + math.sin(a) * r * 0.95, z + 0.35), (math.cos(a) * 0.15,
                       math.sin(a) * 0.15, 1), 0.55 if k % 2 == 0 else 0.35, 0.16, segments=4, steps=2)
    for k in range(4):
        a = TAU * k / 4 + 0.4
        K(gem).gem(0.1, V(x + math.cos(a) * r * 1.03, y + math.sin(a) * r * 1.03, z + 0.2), facets=4, height=1.2)
    K("Crimson").ball((r * 0.85, r * 0.85, 0.45), V(x, y, z + 0.4), segments=10, rings=5)


# --------------------------------------------------------------------------------------------------------------------
# 6. The jeweller: an elegant white limestone shop with gold-capped pilasters, a blue slate mansard with gold
# cresting and round dormers, a glass door and a great gem over it. Inside: a marble floor, glass cases of
# glowing gems, a crown under a glass dome, mirrors, velvet and a crystal chandelier.


def merchant_jeweler():
    m = G.Model("MerchantJeweler", "Building", meta={"Role": "Shop", "Tier": "CityInner", "Enterable": True})
    K = Kit(m,
            Mahogany=S((96, 40, 32), "Wood"),
            MarbleFloor=S((236, 230, 218), "Marble"),
            MarbleDark=S((40, 64, 140), "Marble"),
            GoldCloth=S(GOLD, "Fabric"),
            GemC=S((120, 230, 255), "Neon", glow={"range": 14, "brightness": 1.4}),
            GemR=S((255, 70, 100), "Neon", glow={"range": 12, "brightness": 1.2}),
            GemG=S((70, 240, 140), "Neon"),
            GemSign=S((140, 236, 255), "Neon", glow={"range": 18, "brightness": 1.6}),
            Mirror=S((214, 226, 236), "Glass", reflectance=0.6),
            Pearl=S((240, 236, 228), "SmoothPlastic"),
            Bust=S((238, 234, 226), "Marble"),
            DoorLamps=S((255, 214, 140), "Neon", glow={"range": 18, "brightness": 1.2}))
    rng = random.Random(61)
    F = FLOOR
    hw, hd, t = 13.0, 11.0, 1.2
    ix, iy = hw - t, hd - t
    top = F + 13.0
    fr = wall_frames(hw, hd, t)

    foundation(K, m, hw, hd, F)
    door = Opening("doorrect", 0, 5.0, F, F + 8.6, leaf="Royal", straps="Gold", leaf_trim="Gold")
    win = dict(bars="Gold", bar_step=1.6, trim="Trim", stones=7)
    build_wall(K, m, fr["front"], -hw, hw, F, top, t, [door] + [Opening("arch", u, 5.0, F + 1.6, F + 7.6, **win)
                                                               for u in (-7.4, 7.4)])
    build_wall(K, m, fr["back"], -hw, hw, F, top, t, [])
    side = [Opening("arch", 0.0, 3.4, F + 3.4, F + 8.8, bars="Gold", jambs=False, stones=5)]
    build_wall(K, m, fr["left"], -iy, iy, F, top, t, side)
    build_wall(K, m, fr["right"], -iy, iy, F, top, t, side)
    plinth_course(K, hw, hd, F, F + 1.0, gaps=[(-2.5, 2.5)])
    cornice(K, hw, hd, top - 0.9, h=0.9)
    steps(K, m, -4.4, 4.4, hd + 0.5, top=F, grow=0.5, key="Trim")
    # Pilasters with gold capitals and a gold band under the cornice.
    face = Fr((0, hd, 0), 0)
    for side_, (u0, u1), pil in (("front", (-hw, hw), (-11.8, -3.6, 3.6, 11.8)), ("back", (-hw, hw), (-11.8, 11.8)),
                                 ("left", (-hd, hd), (-9.8, 9.8)), ("right", (-hd, hd), (-9.8, 9.8))):
        f = fr[side_]
        for u in pil:
            f.bx(K("Trim"), u - 0.65, u + 0.65, t / 2 - 0.1, t / 2 + 0.3, F + 1.0, top - 2.0, bevel=0.08)
            f.bx(K("Gold"), u - 0.85, u + 0.85, t / 2 - 0.1, t / 2 + 0.42, top - 2.0, top - 1.4, bevel=0.06)
            f.bx(K("Trim"), u - 0.85, u + 0.85, t / 2 - 0.1, t / 2 + 0.42, F + 1.0, F + 1.6, bevel=0.06)
        f.bx(K("Gold"), u0, u1, t / 2 - 0.1, t / 2 + 0.16, top - 1.25, top - 1.0)
    # The great gem over the door, in a gold sunburst.
    gem_c = (0, 0.6, F + 10.9)
    face.plate(K("Gold"), star_outline(1.9, 1.2, 12, 90), 0.2, at=(0, 0.3, F + 10.9))
    face.torus(K("Gold"), 1.15, 0.12, gem_c, r=(90, 0, 0), seg=20, sides=4)
    face.gem(K("GemSign"), 0.95, gem_c, r=(90, 0, 0), facets=8, height=1.0)
    for s in (-1, 1):
        awning(K, face, s * 7.4 - 3.0, s * 7.4 + 3.0, F + 10.6, 2.4, 1.0, keys=("Royal", "GoldCloth"), n=5)
        wall_lantern(K, Fr((0, hd + 0.3, 0), 0), s * 3.6, F + 5.8, iron="Gold")
        # Topiary in stone urns by the steps.
        ux = s * 5.6
        W0.lathe(K("Trim"), [(0.0, 0.0), (0.7, 0.0), (0.45, 0.25), (0.5, 0.6), (0.95, 1.4), (0.85, 1.5), (0.0, 1.45)],
                 (ux, hd + 1.4, 0.0), seg=10)
        K("Leaves").ball(0.9, V(ux, hd + 1.4, 2.3), segments=10, rings=7)
        K("Leaves").ball(0.6, V(ux, hd + 1.4, 3.6), segments=8, rings=6)
        W0.cbx(m, ux - 0.9, ux + 0.9, hd + 0.5, hd + 2.3, 0.0, 4.0)

    def sign_board(K, sf):
        sf.plate(K("Royal"), circle_outline(1.5, 18, 0, -1.7), 0.25)
        sf.torus(K("Gold"), 1.5, 0.1, (0, 0, -1.7), r=(90, 0, 0), seg=18, sides=4)
        sf.torus(K("Gold"), 0.75, 0.16, (0, 0, -1.95), r=(90, 0, 0), seg=16, sides=6)
        sf.gem(K("GemC"), 0.32, (0, 0, -1.0), r=(0, 0, 0), facets=6, height=1.1)

    hanging_sign(K, face, 12.0, F + 11.4, arm=3.8, chain=0.4, board=sign_board, iron="Gold")

    # Mansard roof: a steep slate skirt with round dormers, gold cresting, a low hipped top.
    skirt = hip_roof(K("Roof"), 0, 0, hw, hd, top + 0.1, 2.3, over=0.7, th=0.6, rows=4, lip=0.18, top=hd + 0.7 - 2.6)
    hip_cols(m, 0, 0, skirt, 2.3)
    zb = skirt["z_top"]
    cap = hip_roof(K("Roof"), 0, 0, hw + 0.7 - 2.6, hd + 0.7 - 2.6, zb, 0.42, over=0.3, th=0.4, rows=4, lip=0.14)
    W0.cbx(m, -(hw - 1.9), hw - 1.9, -(hd - 1.9), hd - 1.9, top, zb + 1.5)
    cx_, cy_ = hw + 0.7 - 2.6, hd + 0.7 - 2.6
    Gd = K("Gold")
    for s in (-1, 1):
        rod(Gd, V(-cx_, s * cy_, zb + 0.15), V(cx_, s * cy_, zb + 0.15), 0.08)
        rod(Gd, V(s * cx_, -cy_, zb + 0.15), V(s * cx_, cy_, zb + 0.15), 0.08)
    for k in range(13):
        x = G.lerp(-cx_, cx_, k / 12)
        for s in (-1, 1):
            Gd.cylinder(0.05, 0.05, V(x, s * cy_, zb + 0.15), V(x, s * cy_, zb + 0.75), segments=4)
            Gd.gem(0.13, V(x, s * cy_, zb + 0.95), facets=4, height=1.8)
    rl = cap["ex"] - cap["d_end"]
    Gd.cylinder(0.12, 0.12, V(-rl, 0, cap["z_top"] + 0.1), V(rl, 0, cap["z_top"] + 0.1), segments=6)
    for x in (-rl, rl):
        Gd.lathe([(0.0, 0.0), (0.3, 0.1), (0.1, 0.5), (0.25, 0.8), (0.0, 1.5)], V(x, 0, cap["z_top"]), None, segments=8)
    for x in (-7.4, 0.0, 7.4):
        d = Fr((x, hd - 0.2, top + 0.2), 0)
        d.bx(K("Trim"), -1.5, 1.5, -1.8, 0.3, 0.0, 3.6, bevel=0.08)
        d.cyl(K("Roof"), 1.6, 1.6, (0, -1.8, 3.6), (0, 0.6, 3.6), seg=12)
        d.torus(K("Trim"), 0.95, 0.18, (0, 0.35, 1.9), r=(90, 0, 0), seg=14, sides=4)
        d.plate(K("Glass"), circle_outline(0.85, 12, 0, 1.9), 0.1, at=(0, 0.3, 0))
        d.bx(Gd, -0.06, 0.06, 0.25, 0.45, 1.05, 2.75)
        d.ball(Gd, 0.18, (0, 0.65, 5.2), seg=8, rings=5)

    # ---- interior: marble floor with blue diamonds, velvet, cases of gems, mirrors and a crystal chandelier.
    W0.bx(K("MarbleFloor"), -ix, ix, -iy, iy, F - 0.3, F + 0.01)
    for i in range(-5, 6):
        for j in range(-4, 5):
            if (i + j) % 2 == 0:
                W0.box(K("MarbleDark"), (1.1, 1.1, 0.04), V(i * 2.1, j * 2.1, F + 0.01), r=G.rot(0, 0, 45))
    ceil = top - 1.0
    W0.bx(K("Trim"), -ix, ix, -iy, iy, ceil, ceil + 0.5)
    for s in (-1, 1):
        W0.bx(Gd, -ix, ix, min(s * iy, s * (iy - 0.3)), max(s * iy, s * (iy - 0.3)), ceil - 0.5, ceil)
        W0.bx(Gd, min(s * ix, s * (ix - 0.3)), max(s * ix, s * (ix - 0.3)), -iy, iy, ceil - 0.5, ceil)
    for x in (-6.0, 0.0, 6.0):
        W0.bx(K("Trim"), x - 0.4, x + 0.4, -iy, iy, ceil - 0.6, ceil, bevel=0.05)
    wainscot(K, ix, iy, F, 3.0, key="Mahogany", rail="Gold", gaps=[(-2.5, 2.5)])
    rug(K, Fr((0, 0.6, F)), 6.4, 8.0, "Crimson", "GoldCloth", z=0.02)
    # The counter: mahogany with gold trim and a glass top over velvet trays of jewels.
    cy = -5.0
    counter(K, Fr((0, cy, F), 0), 9.0, 2.2, 3.2, body="Mahogany", top="Mahogany", panel="Crimson", trim="Gold")
    W0.cbx(m, -4.75, 4.75, cy - 1.2, cy + 1.4, F, F + 4.2)
    ct = F + 3.2
    m.spot("Counter", (0, cy, ct))
    m.spot("Shopkeeper", (0, cy - 2.4, F), 0)
    W0.bx(K("Crimson"), -3.6, 3.6, cy - 0.7, cy + 0.8, ct, ct + 0.15)
    W0.bx(K("Glass"), -3.7, 3.7, cy - 0.8, cy + 0.9, ct, ct + 0.9)
    W0.bx(Gd, -3.75, 3.75, cy - 0.85, cy + 0.95, ct + 0.9, ct + 0.98)
    for i in range(7):
        x = -3.0 + i
        if i % 2 == 0:
            K(("GemC", "GemR", "GemG")[i % 3]).gem(0.16, V(x, cy, ct + 0.35), facets=6, height=1.2)
        else:
            Gd.torus(0.22, 0.05, V(x, cy + 0.1, ct + 0.3), r=G.rot(70, 0, 0), segments=10, sides=4)
    W0.lathe(Gd, [(0.0, 0.0), (0.4, 0.0), (0.1, 0.15), (0.06, 1.0), (0.5, 1.05), (0.0, 1.1)], (4.0, cy, ct + 0.98),
             seg=8)
    # The back wall: velvet drapes round a mirror, display shelves of jewellery boxes, a safe.
    back = Fr((0, -iy, F), 0)
    back.bx(Gd, -2.2, 2.2, 0.0, 0.25, 3.6, 10.2, bevel=0.06)
    back.bx(K("Mirror"), -1.9, 1.9, 0.1, 0.3, 3.9, 9.9)
    back.ball(Gd, 0.4, (0, 0.3, 10.5), seg=8, rings=5)
    for s in (-1, 1):
        back.plate(K("Crimson"), [(s * 2.4, 11.2), (s * 4.4, 11.2), (s * 4.0, 0.0), (s * 2.9, 0.0)], 0.3,
                   at=(0, 0.4, 0))
        back.bx(Gd, s * 2.9 - 0.3, s * 2.9 + 0.3, 0.25, 0.75, 4.8, 5.1)
        sf = back.sub((s * 8.4, 0, 0))
        tops = shelves(K, sf, 6.0, 8.5, d=1.1, levels=4, key="Mahogany")
        for z in tops:
            x = -2.5
            while x < 2.4:
                if rng.random() < 0.5:
                    sf.bx(K(rng.choice(("Royal", "Crimson", "Mahogany"))), x, x + 0.7, 0.2, 0.8, z, z + 0.45, bevel=0.05)
                    sf.bx(Gd, x + 0.3, x + 0.4, 0.75, 0.82, z + 0.15, z + 0.3)
                    x += 0.9
                else:
                    sf.lathe(Gd, [(0.0, 0.0), (0.25, 0.0), (0.06, 0.1), (0.05, 0.6), (0.0, 0.6)], (x + 0.3, 0.55, z),
                             seg=6)
                    sf.torus(K("Pearl"), 0.22, 0.04, (x + 0.3, 0.62, z + 0.45), r=(80, 0, 0), seg=10, sides=3)
                    x += 0.75
        W0.cbx(m, s * 8.4 - 3.2, s * 8.4 + 3.2, -iy, -iy + 1.2, F, F + 8.8)
    sfe = Fr((ix - 1.4, -5.4, F), 120)
    sfe.bx(K("Iron"), -1.0, 1.0, -1.0, 1.0, 0.0, 2.6, bevel=0.1)
    sfe.cyl(Gd, 0.35, 0.35, (0, 1.0, 1.5), (0, 1.15, 1.5), seg=12)
    for k in range(4):
        a = TAU * k / 4
        sfe.cyl(Gd, 0.04, 0.04, (0, 1.12, 1.5), (math.cos(a) * 0.5, 1.12, 1.5 + math.sin(a) * 0.5), seg=4)
    W0.cbx(m, ix - 2.8, ix, -6.8, -4.0, F, F + 2.6)

    # The crown under a glass dome on a pedestal, in the middle of the shop.
    pc = V(0, 1.6, F)
    W0.lathe(K("Trim"), [(0.0, 0.0), (1.1, 0.0), (1.1, 0.3), (0.8, 0.45), (0.55, 0.6), (0.5, 2.6), (0.75, 2.75),
                         (0.9, 3.0), (0.0, 3.0)], pc, seg=12)
    W0.torus(Gd, 0.9, 0.06, pc + V(0, 0, 2.95), seg=16, sides=4)
    crown(K, pc + V(0, 0, 3.05), r=0.55)
    K("Glass").lathe([(0.0, 0.0), (1.0, 0.0), (1.0, 0.8), (0.85, 1.4), (0.5, 1.8), (0.0, 1.95)], pc + V(0, 0, 3.0),
                     None, segments=14)
    W0.cbx(m, pc.x - 1.1, pc.x + 1.1, pc.y - 1.1, pc.y + 1.1, F, F + 5.0)
    # Glass display cases round the room and inside the windows.
    for (x, y, rz, gem) in ((-6.8, 2.0, 0, "GemC"), (6.8, 2.0, 0, "GemR"), (-6.8, -2.6, 0, "GemG"), (6.8, -2.6, 0, "GemC")):
        display_case(K, m, (x, y, F), rz=rz, gem=gem, seed=int(x * 10 + y))
    for s in (-1, 1):
        display_case(K, m, (s * 7.4, iy - 1.2, F), rz=0, w=4.2, d=1.6, h=1.6, gem="GemC" if s < 0 else "GemR",
                     seed=s + 5)
    # A bust wearing a necklace and a standing mirror by the side walls.
    for s, kind in ((-1, "bust"), (1, "mirror")):
        x = s * (ix - 1.4)
        if kind == "bust":
            W0.lathe(K("Trim"), [(0.0, 0.0), (0.7, 0.0), (0.5, 0.3), (0.4, 3.2), (0.65, 3.4), (0.0, 3.4)], (x, 6.4, F),
                     seg=10)
            K("Bust").ball((0.75, 0.5, 0.55), V(x, 6.4, F + 3.9), segments=12, rings=7)
            K("Bust").cylinder(0.25, 0.25, V(x, 6.4, F + 4.2), V(x, 6.4, F + 4.8), segments=8)
            K("Bust").ball((0.42, 0.46, 0.55), V(x, 6.4, F + 5.2), segments=12, rings=8)
            Gd.torus(0.4, 0.05, V(x, 6.45, F + 4.35), r=G.rot(-20, 0, 0), segments=16, sides=4)
            K("GemR").gem(0.12, V(x, 6.8, F + 4.05), r=G.rot(90, 0, 0), facets=6, height=1.3)
            W0.cbx(m, x - 0.8, x + 0.8, 5.6, 7.2, F, F + 5.8)
        else:
            mf = Fr((x, 6.4, F), 90 + 20)
            for xx in (-0.9, 0.9):
                mf.bx(K("Mahogany"), xx - 0.12, xx + 0.12, -0.6, 0.6, 0.0, 0.2)
                mf.bx(K("Mahogany"), xx - 0.1, xx + 0.1, -0.1, 0.1, 0.0, 4.0)
            mf.plate(K("Mirror"), [(math.cos(math.radians(a)) * 0.85, 3.1 + math.sin(math.radians(a)) * 1.6)
                                   for a in range(0, 360, 30)], 0.12)
            mf.plate(Gd, [(math.cos(math.radians(a)) * 0.98, 3.1 + math.sin(math.radians(a)) * 1.75)
                          for a in range(0, 360, 30)], 0.08, at=(0, -0.06, 0))
            W0.cbx(m, x - 1.1, x + 1.1, 5.4, 7.4, F, F + 5.0)
    # Velvet drapes in the side windows, potted palms, wall sconces.
    for fr_ in (Fr((-ix, 0, F), -90), Fr((ix, 0, F), 90)):
        for s in (-1, 1):
            fr_.plate(K("Crimson"), [(s * 1.6, 10.0), (s * 3.0, 10.0), (s * 2.6, 3.0), (s * 1.7, 3.0)], 0.25,
                      at=(0, 0.3, 0))
            sconce(K, fr_, s * 5.0, 6.5)
        fr_.bx(Gd, -3.2, 3.2, 0.2, 0.5, 10.0, 10.3)
    for (x, y) in ((-ix + 1.0, iy - 0.9), (ix - 1.0, iy - 0.9)):
        potted_plant(K, (x, y, F), r=0.75, pot="Trim", seed=int(x + y))
        W0.cbx(m, x - 0.9, x + 0.9, y - 0.9, y + 0.9, F, F + 2.6)
    # The crystal chandelier.
    chc = V(0, 0.8, ceil - 2.8)
    chandelier(K, tuple(chc), ceil - 0.5, r=2.2, n=8, metal="Gold", tiers=2)
    for k in range(16):
        a = TAU * k / 16
        rr = 2.2 if k % 2 == 0 else 1.6
        K("GemC" if k % 4 else "Pearl").gem(0.12, chc + V(math.cos(a) * rr, math.sin(a) * rr, -0.45), facets=4,
                                            height=2.4)
    return m


# --------------------------------------------------------------------------------------------------------------------
# 7. The grand tavern: two storeys, limestone below and jettied half-timbering above, a red tile roof with dormers
# and a great chimney, a porch and a foaming-tankard sign. Inside: a tall hall with a long bar and kegs, tables and
# benches, a roaring fireplace, a bard's stage, and stairs up to a gallery that overlooks it all.


def tankard(K, at, s=1.0, wood="LightWood", band="Iron", foam="Foam"):
    x, y, z = at
    K(wood).lathe([(0.0, 0.0), (0.34 * s, 0.0), (0.32 * s, 0.85 * s), (0.0, 0.85 * s)], V(x, y, z), None, segments=8)
    K(band).torus(0.34 * s, 0.035 * s, V(x, y, z + 0.15 * s), segments=8, sides=3)
    K(band).torus(0.33 * s, 0.035 * s, V(x, y, z + 0.7 * s), segments=8, sides=3)
    K(wood).torus(0.2 * s, 0.06 * s, V(x + 0.4 * s, y, z + 0.45 * s), r=G.rot(90, 0, 0), segments=8, sides=4)
    if foam:
        K(foam).ball((0.34 * s, 0.34 * s, 0.16 * s), V(x, y, z + 0.88 * s), segments=8, rings=4)


def grand_tavern():
    m = G.Model("GrandTavern", "Building", meta={"Role": "Inn", "Tier": "CityInner", "Enterable": True})
    K = Kit(m,
            Fire=S((255, 120, 40), "Neon", glow={"range": 30, "brightness": 2.4}),
            Flames=S((255, 200, 80), "Neon"),
            Brick=S((126, 66, 50), "Brick"),
            Foam=S((250, 246, 232), "SmoothPlastic"),
            Ale=S((210, 140, 40), "SmoothPlastic"),
            Pewter=S((150, 156, 166), "Metal"),
            Shutter=S((120, 44, 40), "Wood"),
            GlassWarm=S((255, 214, 150), "Glass", transparency=0.45),
            FlowerA=S((230, 80, 90), "SmoothPlastic"),
            FlowerB=S((250, 210, 80), "SmoothPlastic"),
            Lute=S((196, 132, 64), "Wood"))
    rng = random.Random(71)
    F = FLOOR
    hw, hd, t = 20.0, 15.0, 1.4
    ix, iy = hw - t, hd - t
    z1 = F + 11.0  # top of the stone storey: the gallery floor
    jet, ut = 0.8, 1.0
    uhw, uhd = hw + jet, hd + jet
    z2 = z1 + 9.5  # eaves
    uix, uiy = uhw - ut, uhd - ut
    fr = wall_frames(hw, hd, t)

    foundation(K, m, hw, hd, F)
    door = Opening("door", 0, 5.6, F, F + 7.4, leaf="Timber", straps="Iron")
    gw = dict(glass="GlassWarm", bars="Timber", trim="Trim", flowers=True, bar_step=1.3)
    build_wall(K, m, fr["front"], -hw, hw, F, z1, t, [door] + [Opening("rect", u, 3.4, F + 3.2, F + 8.0, **gw)
                                                               for u in (-14.0, -7.5, 7.5, 14.0)])
    build_wall(K, m, fr["back"], -hw, hw, F, z1, t, [Opening("rect", u, 3.0, F + 3.6, F + 8.0, **gw)
                                                      for u in (-12.0, 12.0)])
    build_wall(K, m, fr["left"], -iy, iy, F, z1, t, [Opening("rect", u, 3.0, F + 3.6, F + 8.0, **gw)
                                                      for u in (9.0,)])
    build_wall(K, m, fr["right"], -iy, iy, F, z1, t, [Opening("rect", u, 3.0, F + 3.6, F + 8.0, **gw)
                                                       for u in (-9.0, 9.0)])
    plinth_course(K, hw, hd, F, F + 0.9, gaps=[(-2.8, 2.8)])
    quoins(K, hw, hd, F + 0.9, z1 - 0.3, h=1.9)
    steps(K, m, -4.6, 4.6, hd + 0.5, top=F, grow=0.4)
    # Jettied, half-timbered upper storey on a ring of beams.
    for s in (-1, 1):
        W0.bx(K("Timber"), -uhw - 0.1, uhw + 0.1, min(s * (uhd + 0.1), s * iy), max(s * (uhd + 0.1), s * iy), z1 - 0.1,
              z1 + 0.7, bevel=0.1)
        W0.bx(K("Timber"), min(s * (uhw + 0.1), s * ix), max(s * (uhw + 0.1), s * ix), -iy, iy, z1 - 0.1, z1 + 0.7,
              bevel=0.1)
    for x in [G.lerp(-uhw + 0.5, uhw - 0.5, i / 16) for i in range(17)]:
        W0.bx(K("Timber"), x - 0.24, x + 0.24, hd - 0.3, uhd + 0.2, z1 - 0.55, z1 - 0.1)
    uf = wall_frames(uhw, uhd, ut)
    uw = dict(glass="GlassWarm", bars="Timber", trim="Timber", keystone=False, shutters="Shutter", frame_w=0.4,
              jambs=False)
    build_wall(K, m, uf["front"], -uhw, uhw, z1 + 0.7, z2, ut,
               [Opening("rect", u, 2.8, z1 + 3.0, z1 + 7.0, **uw) for u in (-15.0, -9.0, -3.0, 3.0, 9.0, 15.0)],
               key="Plaster", cols=False)
    build_wall(K, m, uf["back"], -uhw, uhw, z1 + 0.7, z2, ut,
               [Opening("rect", u, 2.8, z1 + 3.0, z1 + 7.0, **uw) for u in (-12.0, 12.0)], key="Plaster", cols=False)
    for s_ in ("left", "right"):
        build_wall(K, m, uf[s_], -uhd + ut, uhd - ut, z1 + 0.7, z2, ut,
                   [Opening("rect", 3.0 if s_ == "left" else -3.0, 2.8, z1 + 3.0, z1 + 7.0, **uw)], key="Plaster",
                   cols=False)
    for side_, half in (("front", uhw), ("back", uhw), ("left", uhd), ("right", uhd)):
        f = Fr(uf[side_].p(0, ut / 2, 0), uf[side_].rz)
        xs = [-half + 0.3, half - 0.3] + ([-18.0, -12.0, -6.0, 0.0, 6.0, 12.0, 18.0] if half > 18 else
                                          [-10.5, -6.0, 0.0, 6.0, 10.5])
        timber_frame(K, f, -half, half, z1 + 0.7, z2, sorted(xs), braces=True, rails=(z1 + 2.7,))
    for s_, (a, b) in (("front", (-uhw, uhw)), ("back", (-uhw, uhw)), ("left", (-uhd, uhd)), ("right", (-uhd, uhd))):
        wall_cols(m, uf[s_], a, b, z1 + 0.7, z2, ut)
    # Red tile roof (ridge along X), gable ends, three dormers on the front, the great chimney.
    slope = 0.82
    rf = Fr((0, 0, 0), 0)
    roof = gable_roof(K("RoofTile"), rf, uhd, 2 * uhw + 2.6, z2, slope, over=1.6, th=0.8, rows=10, lip=0.26)
    gable_cols(m, rf, uhd, 2 * uhw + 2.6, z2, slope, over=1.6)
    ridge = roof["ridge"]
    rf.cyl(K("RoofTileTrim"), 0.45, 0.45, (-uhw - 1.4, 0, ridge + 0.1), (uhw + 1.4, 0, ridge + 0.1), seg=8)
    for gx, sgn in ((uhw - 0.5, 1), (-uhw + 0.5, -1)):
        gable_end(K("Plaster"), rf, uhd - 0.2, z2, slope, 1.0, gx)
        bargeboards(K("Timber"), rf, uhd, z2, slope, 1.6, gx + sgn * 1.75, roof["thv"])
        gf = Fr((sgn * uhw, 0, 0), -90 if sgn > 0 else 90)
        for x in (-10.0, -4.0, 4.0, 10.0):
            gf.bx(K("Timber"), x - 0.25, x + 0.25, -0.05, 0.3, z2, z2 + (uhd - abs(x)) * slope - 0.6, bevel=0.05)
        gf.bx(K("Timber"), -uhd + 0.3, uhd - 0.3, -0.05, 0.3, z2 - 0.2, z2 + 0.4, bevel=0.05)
        gf.bx(K("Timber"), -10.0, 10.0, -0.05, 0.3, z2 + 4.6, z2 + 5.0, bevel=0.05)
    for x in (-11.0, 0.0, 11.0):
        zf = roof["zt"](uhd - 1.2) - 0.5
        dm = Fr((x, uhd - 1.2, 0), 0)
        dm.bx(K("Plaster"), -2.2, 2.2, -4.2, 0.0, zf, zf + 4.4)
        for s in (-1, 1):
            dm.bx(K("Timber"), s * 2.2 - 0.25, s * 2.2 + 0.25, -0.1, 0.25, zf, zf + 4.4, bevel=0.05)
        dm.plate(K("GlassWarm"), [(-1.1, zf + 0.9), (1.1, zf + 0.9), (1.1, zf + 3.3), (-1.1, zf + 3.3)], 0.1,
                 at=(0, 0.05, 0))
        dm.bx(K("Timber"), -1.3, 1.3, -0.05, 0.3, zf + 0.7, zf + 0.95)
        dm.bx(K("Shutter"), -1.1, 1.1, -0.45, -0.3, zf + 0.9, zf + 3.3)
        g = dm.sub((0, -1.6, 0), 90)
        gable_roof(K("RoofTile"), g, 2.5, 5.4, zf + 4.4, 0.95, over=0.5, th=0.4, rows=3, lip=0.16)
        gable_end(K("Plaster"), g, 2.2, zf + 4.4, 0.95, 0.3, 1.5)
        bargeboards(K("Timber"), g, 2.5, zf + 4.4, 0.95, 0.5, 2.75, 0.6, w=0.3, th=0.25)
    chx = uhw + 1.4
    W0.bx(K("Trim"), chx - 1.9, chx + 1.4, -2.8, 2.8, -1.0, z2 - 2.0, bevel=0.1)
    W0.bx(K("Trim"), chx - 1.5, chx + 1.0, -2.0, 2.0, z2 - 2.0, ridge + 4.0, bevel=0.1)
    chimney(K, chx - 0.25, 0.0, ridge + 3.0, ridge + 4.6, w=2.9, d=4.4, key="Trim", n_pots=3)
    W0.cbx(m, chx - 1.9, chx + 1.4, -2.8, 2.8, -1.0, ridge + 4.6)

    # Front: a gabled porch over the door (the tavern's awning), lamps, the tankard sign, barrels and benches.
    face = Fr((0, hd, 0), 0)
    T = K("Timber")
    for s in (-1, 1):
        face.lathe(T, [(0.35, 0.0), (0.35, 0.05), (0.28, 0.12), (0.28, 0.9), (0.36, 0.95), (0.36, 1.0)],
                   (s * 3.6, 3.6, 0.0), (s * 3.6, 3.6, F + 8.8), seg=8)
        stroke(T, face.p(s * 3.6, 3.6, F + 7.6), face.p(s * 3.6, 2.0, F + 8.8), V(1, 0, 0), 0.4, 0.4)
        wall_lantern(K, face, s * 4.6, F + 5.2)
        W0.cbx(m, s * 3.6 - 0.4, s * 3.6 + 0.4, hd + 3.2, hd + 4.0, 0.0, F + 8.8)
    face.bx(T, -4.2, 4.2, 3.2, 4.0, F + 8.8, F + 9.5, bevel=0.06)
    face.bx(T, -4.2, 4.2, -0.1, 0.5, F + 8.8, F + 9.5, bevel=0.06)
    for s in (-1, 1):
        face.bx(T, s * 3.6 - 0.25, s * 3.6 + 0.25, 0.0, 3.8, F + 8.8, F + 9.5)
    pg = face.sub((0, 2.2, 0), 90)
    gable_roof(K("RoofTile"), pg, 4.4, 5.4, F + 9.5, 0.75, over=0.6, th=0.45, rows=4, lip=0.18)
    gable_end(K("Plaster"), pg, 4.2, F + 9.5, 0.75, 0.3, 2.2)
    bargeboards(T, pg, 4.4, F + 9.5, 0.75, 0.6, 2.8, 0.6, w=0.35, th=0.3)
    tankard(K, face.p(0, 4.1, F + 10.1), s=1.6)
    W0.col(m, (10.0, 5.8, 3.6), face.p(0, 2.2, F + 11.0))

    def sign_board(K, sf):
        sf.plate(K("Timber"), [(-1.8, -0.2), (1.8, -0.2), (1.8, -3.2), (-1.8, -3.2)], 0.3)
        sf.plate(K("Shutter"), [(-1.6, -0.4), (1.6, -0.4), (1.6, -3.0), (-1.6, -3.0)], 0.36)
        sf.lathe(K("Ale"), [(0.0, 0.0), (0.85, 0.0), (0.8, 1.7), (0.0, 1.7)], (-0.2, 0, -2.85), seg=10)
        for z in (-2.5, -1.45):
            sf.torus(K("Iron"), 0.84, 0.07, (-0.2, 0, z), seg=10, sides=4)
        sf.torus(K("Ale"), 0.45, 0.14, (0.75, 0, -2.0), r=(90, 0, 0), seg=10, sides=5)
        for (x, z, r) in ((-0.6, -1.0, 0.45), (0.1, -0.95, 0.5), (-0.25, -0.65, 0.4), (0.55, -1.1, 0.3)):
            sf.ball(K("Foam"), r, (x, 0, z), seg=8, rings=5)

    hanging_sign(K, face, 10.8, F + 10.2, arm=4.4, chain=0.4, board=sign_board)
    for (x, y) in ((-17.2, hd + 1.8), (-15.4, hd + 1.8), (16.2, hd + 1.8)):
        barrel(K, V(x, y, 0.0), V(x, y, 2.6), r=0.9, key="LightWood")
        W0.cbx(m, x - 0.9, x + 0.9, y - 0.9, y + 0.9, 0.0, 2.6)
    for x in (-10.8, 10.8):
        bench(K, Fr((x, hd + 1.6, 0.0), 0), 5.0, h=1.7)
        W0.cbx(m, x - 2.5, x + 2.5, hd + 1.0, hd + 2.2, 0.0, 1.7)

    # ---- interior: a tall hall up to the beamed ceiling, with a gallery along the back.
    W0.bx(K("Floor"), -ix, ix, -iy, iy, F - 0.3, F + 0.01)
    ceil = z2 - 0.5
    W0.bx(K("Floor"), -uix, uix, -uiy, uiy, ceil, ceil + 0.4)
    for x in (-15.0, -9.0, -3.0, 3.0, 9.0, 15.0):
        W0.bx(T, x - 0.5, x + 0.5, -uiy, uiy, ceil - 1.0, ceil, bevel=0.08)
    W0.bx(T, -uix, uix, -0.5, 0.5, ceil - 1.6, ceil - 1.0, bevel=0.08)
    # The jetty ledge inside, where the upper walls step out.
    for s in (-1, 1):
        W0.bx(T, -uix, uix, min(s * iy, s * uiy), max(s * iy, s * uiy), z1 - 0.1, z1 + 0.5)
        W0.bx(T, min(s * ix, s * uix), max(s * ix, s * uix), -uiy, uiy, z1 - 0.1, z1 + 0.5)
    wainscot(K, ix, iy, F, 3.2, key="Timber", rail="DarkWood", gaps=[(-2.8, 2.8)])
    # Gallery along the back on posts, with a railing and doors to the rooms.
    gy0, gy1 = -uiy, -7.4
    W0.bx(K("Floor"), -uix, uix, gy0, gy1, z1 - 0.4, z1 + 0.05)
    W0.bx(T, -uix, uix, gy1 - 0.6, gy1, z1 - 1.3, z1 - 0.4, bevel=0.06)
    W0.cbx(m, -uix, uix, gy0, gy1, z1 - 1.3, z1)
    for x in (-12.0, -2.0, 8.0, 17.4):
        W0.bx(T, x - 0.45, x + 0.45, gy1 - 0.75, gy1 + 0.15, F, z1 - 1.3, bevel=0.07)
        for s in (-1, 1):
            stroke(T, W0.p(x, gy1 - 0.3, z1 - 3.6), W0.p(x + s * 2.0, gy1 - 0.3, z1 - 1.3), V(0, 1, 0), 0.4, 0.4)
        W0.cbx(m, x - 0.5, x + 0.5, gy1 - 0.75, gy1 + 0.15, F, z1 - 1.3)
    rail_x0 = -14.2  # leave the top of the stairs open
    W0.bx(T, rail_x0, uix, gy1 - 0.3, gy1 + 0.05, z1 + 3.0, z1 + 3.35, bevel=0.05)
    W0.bx(T, rail_x0, uix, gy1 - 0.3, gy1 + 0.05, z1 + 0.05, z1 + 0.35)
    x = rail_x0 + 0.4
    while x < uix - 0.2:
        W0.lathe(T, [(0.12, 0.0), (0.2, 0.15), (0.1, 0.5), (0.18, 0.85), (0.12, 1.0)], (x, gy1 - 0.12, z1 + 0.35),
                 (x, gy1 - 0.12, z1 + 3.0), seg=5)
        x += 0.8
    W0.cbx(m, rail_x0, uix, gy1 - 0.3, gy1 + 0.05, z1, z1 + 3.4)
    gback = Fr((0, -uiy, z1), 0)
    for u in (-9.0, 0.0, 9.0):
        gback.bx(T, u - 2.0, u + 2.0, 0.0, 0.3, 0.0, 7.2, bevel=0.06)
        gback.bx(K("DarkWood"), u - 1.6, u + 1.6, 0.1, 0.4, 0.0, 6.8)
        gback.torus(K("Iron"), 0.22, 0.05, (u + 1.0, 0.45, 3.4), r=(90, 0, 0), seg=8, sides=4)
        candle(K, gback.p(u + 2.8, 0.5, 4.6), h=0.6, holder="Iron")
    # Stairs up the left wall to the gallery.
    sx0, sx1 = -ix, -ix + 4.0
    sy_bot, sy_top = 4.4, gy1
    n_st = 14
    rise = (z1 - F) / n_st
    run = (sy_bot - sy_top) / n_st
    for i in range(n_st):
        ya = sy_bot - run * (i + 1)
        W0.bx(T, sx0, sx1, ya, ya + run + 0.1, F + rise * i, F + rise * (i + 1), bevel=0.04)
    stroke(T, W0.p(sx1 + 0.2, sy_bot + 0.3, F + 0.4), W0.p(sx1 + 0.2, sy_top - 0.1, z1 - 0.2), V(1, 0, 0), 0.9, 0.35)
    for i in range(0, n_st + 1, 2):
        yy = sy_bot - run * i
        zz = F + rise * i
        T.cylinder(0.1, 0.1, V(sx1 + 0.2, yy, zz), V(sx1 + 0.2, yy, zz + 3.2), segments=5)
    stroke(T, W0.p(sx1 + 0.2, sy_bot, F + 3.4), W0.p(sx1 + 0.2, sy_top, z1 + 3.2), V(1, 0, 0), 0.3, 0.3)
    W0.col(m, (sx1 - sx0, sy_bot - sy_top, z1 - F), ((sx0 + sx1) / 2, (sy_bot + sy_top) / 2, (F + z1) / 2),
           shape="Wedge")
    W0.cbx(m, sx1, sx1 + 0.4, sy_top, sy_bot, F, z1 + 3.3)
    # The bar: a long counter in front of the gallery, kegs and shelves of bottles and mugs under it.
    bx_, by_ = 3.0, -3.6
    counter(K, Fr((bx_, by_, F), 0), 15.0, 2.4, 3.6, body="DarkWood", top="Timber", panel="Timber", trim="Iron")
    W0.cbx(m, bx_ - 7.75, bx_ + 7.75, by_ - 1.3, by_ + 1.5, F, F + 3.6)
    ct = F + 3.6
    m.spot("Counter", (bx_, by_, ct))
    m.spot("Innkeeper", (bx_, by_ - 2.6, F), 0)
    for i, x in enumerate((-3.5, -2.2, 1.0, 2.6, 5.4)):
        tankard(K, (bx_ + x, by_ + rng.uniform(-0.3, 0.4), ct), s=0.9, foam="Foam" if i % 2 == 0 else None)
    for x in (-6.2, 6.0):
        candle(K, (bx_ + x, by_, ct), h=0.8, holder="Iron")
    W0.bx(K("Iron"), bx_ - 0.6, bx_ + 0.6, by_ - 0.3, by_ + 0.3, ct, ct + 0.2)
    barrel(K, V(bx_ - 0.1, by_ - 0.4, ct + 0.2), V(bx_ - 0.1, by_ + 0.8, ct + 0.2), r=0.55, key="LightWood")
    back = Fr((0, -iy, F), 0)
    keg_rack(K, back.sub((6.0, 0.05, 0)), n=4, r=0.9, length=2.1, levels=2)
    W0.cbx(m, 6.0 - 4.4, 6.0 + 4.4, -iy, -iy + 2.2, F, F + 4.6)
    for u in (-3.0, 13.5):
        tops = shelves(K, back.sub((u, 0, 0)), 4.6, 6.6, d=1.0, levels=4, key="DarkWood")
        for z in tops:
            xx = -2.0
            while xx < 1.9:
                if rng.random() < 0.6:
                    bottle(K, rng.choice(("Glass", "GlassWarm", "Ale")), back.p(u + xx + 0.2, 0.5, z), r=0.18,
                           h=rng.uniform(0.8, 1.1), kind=0, seg=6)
                    xx += 0.45
                else:
                    tankard(K, back.p(u + xx + 0.3, 0.5, z), s=0.7, foam=None)
                    xx += 0.75
        W0.cbx(m, u - 2.5, u + 2.5, -iy, -iy + 1.1, F, F + 6.8)
    # The fireplace on the right wall, with a chimney breast up to the ceiling.
    fp = Fr((ix, 1.0, F), 90)
    fp.bx(K("Trim"), -4.6, 4.6, 0.0, 1.8, 0.0, 6.8, bevel=0.1)
    fp.bx(K("Brick"), -2.9, 2.9, 0.4, 1.9, 0.0, 4.2)
    fp.bx(K("Trim"), -5.0, 5.0, -0.1, 2.3, 6.8, 7.4, bevel=0.08)
    fp.bx(K("Trim"), -3.6, 3.6, 0.0, 1.4, 7.4, ceil - F, bevel=0.1)
    fp.bx(K("Trim"), -4.8, 4.8, 1.8, 3.0, -0.05, 0.25, bevel=0.06)
    for k in range(5):
        fp.cyl(K("DarkWood"), 0.28, 0.28, (-1.6 + k * 0.4, 1.0, 0.45 + (k % 2) * 0.3),
               (-1.2 + k * 0.6, 1.9, 0.45 + (k % 2) * 0.3), seg=6)
    for k in range(6):
        fp.ico(K("Fire"), 0.4, (-1.5 + k * 0.6, 1.4, 0.7), sub=1)
    for k in range(5):
        K("Flames").horn(fp.p(-1.6 + k * 0.8, 1.4, 0.8), (0, 0, 1), rng.uniform(1.4, 2.2), 0.45, curve=(0, 0, 0.2),
                         segments=5, steps=3)
    fp.cyl(K("Iron"), 0.07, 0.07, (-2.4, 1.6, 3.4), (2.4, 1.6, 3.4), seg=4)
    fp.lathe(K("Iron"), [(0.0, 0.0), (0.5, 0.05), (0.7, 0.5), (0.6, 1.0), (0.0, 1.0)], (0.6, 1.6, 2.2), seg=8)
    shield_round(K, fp.p(0, 1.5, 9.6), fp.d(0, 1, 0), r=1.3, face="Crimson", rim="Iron", boss="Gold")
    for s in (-1, 1):
        a = fp.p(-s * 2.3, 1.6, 8.4)
        b = fp.p(s * 2.0, 1.6, 11.0)
        sword(K, a, b - a, length=4.4, side=fp.d(0, 1, 0))
        candle(K, fp.p(s * 4.2, 1.6, 7.4), h=0.9, holder="Iron")
    W0.cbx(m, ix - 3.0, ix, 1.0 - 5.0, 1.0 + 5.0, F, F + 7.4)
    # Round tables with stools by the fire, long tables with benches in the hall.
    for (x, y) in ((15.0, 10.4), (13.8, -5.6)):
        W0.lathe(T, [(0.0, 0.0), (1.0, 0.0), (0.3, 0.2), (0.25, 2.7), (1.7, 2.8), (1.7, 3.0), (0.0, 3.0)],
                 (x, y, F), seg=12)
        W0.cbx(m, x - 1.7, x + 1.7, y - 1.7, y + 1.7, F, F + 3.0)
        for dx, dy in ((2.4, 0.0), (0.0, 2.4), (0.0, -2.4)):
            stool(K, W0, (x + dx, y + dy), h=1.8, r=0.55)
        tankard(K, (x + 0.5, y, F + 3.0), s=0.8)
        candle(K, (x - 0.4, y + 0.3, F + 3.0), h=0.6, holder="Iron")
    for (x, y) in ((-7.0, 3.4), (7.0, 3.4), (-8.0, 10.0), (8.0, 10.0)):
        tf = Fr((x, y, F), 0)
        table(K, tf, 7.0, 2.6, 3.0)
        for s in (-1, 1):
            bench(K, tf.sub((0, s * 2.3, 0)), 6.4, h=1.8)
        W0.cbx(m, x - 3.5, x + 3.5, y - 2.9, y + 2.9, F, F + 3.0)
        for k in range(rng.randrange(2, 4)):
            tankard(K, tf.p(rng.uniform(-3.0, 3.0), rng.uniform(-0.7, 0.7), 3.0), s=0.8,
                    foam="Foam" if k % 2 == 0 else None)
        K("Pewter").cylinder(0.6, 0.55, tf.p(1.2, 0.2, 3.0), tf.p(1.2, 0.2, 3.1), segments=10)
        candle(K, tf.p(-0.4, -0.2, 3.0), h=0.7, holder="Iron")
    # The bard's stage in the front-left corner: a raised platform, a curtain, a lute and a drum.
    st = Fr((-ix + 3.6, iy - 3.0, F), 0)
    st.bx(T, -3.6, 3.6, -3.0, 3.0, 0.0, 1.0, bevel=0.06)
    st.bx(K("Floor"), -3.4, 3.4, -2.8, 2.8, 1.0, 1.05)
    W0.cbx(m, -ix, -ix + 7.2, iy - 6.0, iy, F, F + 1.0)
    left = Fr((-ix, 0, F), -90)
    left.plate(K("Crimson"), [(7.0, 9.0), (13.4, 9.0), (13.4, 1.0), (7.0, 1.0)], 0.2, at=(0, 0.25, 0))
    left.cyl(K("Iron"), 0.08, 0.08, (6.7, 0.35, 9.1), (13.6, 0.35, 9.1), seg=6)
    lute = st.sub((0.5, 0.4, 1.0), 30)
    lute.box(T, (0.9, 0.9, 0.2), (0, 0, 0.1))
    K("Lute").ball((0.75, 0.3, 0.95), lute.p(0, 0, 1.4), segments=10, rings=6)
    K("DarkWood").box((0.25, 0.14, 1.8), lute.p(0, 0, 2.9), r=G.rot(0, 0, 30))
    K("DarkWood").cylinder(0.13, 0.13, lute.p(0, 0.32, 1.3), lute.p(0, 0.34, 1.32), segments=8)
    stool(K, st.sub((0, 0, 1.0)), (-1.2, 0.2), h=1.8, r=0.6)
    K("Crimson").cylinder(0.7, 0.7, st.p(2.0, -1.0, 1.05), st.p(2.0, -1.0, 2.05), segments=12)
    K("Canvas").cylinder(0.72, 0.72, st.p(2.0, -1.0, 2.0), st.p(2.0, -1.0, 2.1), segments=12)
    for k in (-2.6, 2.6):
        candle(K, st.p(k, 2.4, 1.05), h=1.0, holder="Iron")
    # Wagon-wheel chandeliers and lanterns along the beams.
    for (x, y) in ((-3.0, 4.0), (6.0, 4.0)):
        wagon_chandelier(K, (x, y, z1 + 1.5), ceil - 1.0, r=2.6, n=8)
    for (x, y) in ((-15.0, -4.0), (15.0, 9.0), (-9.0, 11.0)):
        hanging_lantern(K, (x, y, z1 + 2.0), ceil - 1.0)
    for u in (-9.0, 9.0):
        sconce(K, Fr((ix, 0, F), 90), u, 6.4, metal="Iron")
    return m


# --------------------------------------------------------------------------------------------------------------------
# 8. The adventurers' guild hall: a grand limestone hall behind a columned portico with a pediment, a blue slate
# roof with a bell cupola and the guild's banner. Inside: stone columns, the reception desk under a giant sword, a
# great quest board, mounted monster heads, banners, long tables and a two-tier chandelier.


def monster_head(K, fr, at, kind, scale=1.0):
    """A trophy head on a wooden plaque, on a wall (fr: the wall face at y = 0, facing +Y)."""
    x, y, z = at
    s = scale
    fr.plate(K("Mahogany"), [(math.cos(math.radians(a)) * 1.5 * s, math.sin(math.radians(a)) * 1.9 * s)
                             for a in range(0, 360, 30)], 0.3, at=(x, 0.15, z))
    h = fr.sub((x, 0.3, z))
    if kind == "wyvern":
        h.ball(K("Wyvern"), (0.9 * s, 1.2 * s, 0.85 * s), (0, 0.9 * s, 0.1 * s), seg=12, rings=8)
        h.lathe(K("Wyvern"), [(0.0, 0.0), (0.7 * s, 0.1), (0.55 * s, 0.7), (0.3 * s, 1.0)], (0, 1.4 * s, 0.0),
                (0, 3.0 * s, -0.2 * s), seg=10)
        h.lathe(K("WyvernDark"), [(0.0, 0.0), (0.55 * s, 0.1), (0.35 * s, 1.0)], (0, 1.6 * s, -0.55 * s),
                (0, 2.9 * s, -0.75 * s), seg=8)
        for sd in (-1, 1):
            h.horn(K("Bone"), (sd * 0.5 * s, 0.6 * s, 0.6 * s), (sd * 0.4, -0.5, 1.0), 1.6 * s, 0.22 * s,
                   curve=(0, -0.5 * s, 0), seg=6, steps=5)
            h.ball(K("EyeGlow"), 0.14 * s, (sd * 0.48 * s, 1.75 * s, 0.25 * s), seg=6, rings=4)
            for k in range(3):
                h.horn(K("Bone"), (sd * 0.35 * s, 2.0 * s + k * 0.3 * s, -0.4 * s), (0, 0.1, -1), 0.35 * s,
                       0.07 * s, seg=4, steps=2)
    elif kind == "boar":
        h.ball(K("Boar"), (1.0 * s, 1.1 * s, 0.95 * s), (0, 0.8 * s, 0.0), seg=12, rings=8)
        h.lathe(K("Boar"), [(0.0, 0.0), (0.6 * s, 0.1), (0.5 * s, 0.9), (0.45 * s, 1.0), (0.0, 1.0)],
                (0, 1.5 * s, -0.3 * s), (0, 2.6 * s, -0.45 * s), seg=10)
        h.cyl(K("Tongue"), 0.38 * s, 0.38 * s, (0, 2.6 * s, -0.45 * s), (0, 2.66 * s, -0.46 * s), seg=10)
        for sd in (-1, 1):
            h.horn(K("Bone"), (sd * 0.35 * s, 2.3 * s, -0.6 * s), (sd * 0.4, 0.3, 1.0), 0.9 * s, 0.12 * s,
                   curve=(sd * 0.1 * s, -0.2 * s, 0), seg=5, steps=4)
            h.horn(K("Boar"), (sd * 0.7 * s, 0.6 * s, 0.7 * s), (sd * 0.6, 0.2, 0.8), 0.7 * s, 0.3 * s, seg=5, steps=3)
            h.ball(K("EyeGlow"), 0.1 * s, (sd * 0.45 * s, 1.6 * s, 0.2 * s), seg=6, rings=4)
    else:  # a horned beast's skull
        h.ball(K("Bone"), (0.85 * s, 0.9 * s, 1.0 * s), (0, 0.7 * s, 0.2 * s), seg=12, rings=8)
        h.lathe(K("Bone"), [(0.0, 0.0), (0.55 * s, 0.1), (0.4 * s, 1.0)], (0, 1.2 * s, -0.3 * s),
                (0, 2.2 * s, -0.9 * s), seg=8)
        for sd in (-1, 1):
            h.horn(K("Horn"), (sd * 0.6 * s, 0.6 * s, 0.8 * s), (sd * 1.0, 0.2, 0.3), 2.4 * s, 0.3 * s,
                   curve=(0, 0.4 * s, 1.2 * s), seg=6, steps=6)
            h.ball(K("Black"), 0.22 * s, (sd * 0.4 * s, 1.35 * s, 0.35 * s), seg=6, rings=4)


def guild_hall():
    m = G.Model("GuildHall", "Building", meta={"Role": "Guild", "Tier": "CityInner", "Enterable": True})
    K = Kit(m,
            Flags=S((132, 126, 120), "Slate"),
            Mahogany=S((96, 44, 34), "Wood"),
            Cork=S((176, 132, 84), "Fabric"),
            PaperB=S((226, 206, 160), "SmoothPlastic"),
            Pin=S((200, 40, 40), "SmoothPlastic"),
            Wyvern=S((90, 140, 80), "SmoothPlastic"),
            WyvernDark=S((60, 100, 56), "SmoothPlastic"),
            Boar=S((96, 66, 48), "Fabric"),
            Tongue=S((60, 40, 36), "SmoothPlastic"),
            Bone=S((232, 222, 196), "SmoothPlastic"),
            Horn=S((90, 76, 64), "SmoothPlastic"),
            Black=S((24, 22, 30), "SmoothPlastic"),
            EyeGlow=S((255, 190, 60), "Neon"),
            Fire=S((255, 120, 40), "Neon", glow={"range": 16, "brightness": 1.8}),
            Flames=S((255, 200, 80), "Neon"))
    rng = random.Random(81)
    F = 2.0
    hw, hd, t = 20.0, 17.0, 1.6
    ix, iy = hw - t, hd - t
    top = F + 15.0
    fr = wall_frames(hw, hd, t)

    foundation(K, m, hw, hd, F)
    door = Opening("door", 0, 6.4, F, F + 9.0, leaf="Royal", straps="Gold", stones=9)
    tall = dict(bars="Iron", bar_step=1.6, stones=7)
    build_wall(K, m, fr["front"], -hw, hw, F, top, t, [door] + [Opening("arch", u, 3.6, F + 3.0, F + 10.0, **tall)
                                                               for u in (-11.0, 11.0)])
    build_wall(K, m, fr["back"], -hw, hw, F, top, t, [Opening("arch", u, 3.4, F + 5.0, F + 11.0, jambs=False, **tall)
                                                       for u in (-13.0, 13.0)])
    build_wall(K, m, fr["right"], -iy, iy, F, top, t,
               [Opening("arch", u, 3.4, F + 5.0, F + 11.0, jambs=False, **tall) for u in (-9.0, 9.0)])
    build_wall(K, m, fr["left"], -iy, iy, F, top, t,
               [Opening("arch", u, 3.0, F + 10.0, F + 11.6, jambs=False, **tall) for u in (-11.6, 11.6)])
    plinth_course(K, hw, hd, F, F + 1.0, gaps=[(-3.2, 3.2)])
    quoins(K, hw, hd, F + 1.0, top - 1.2, h=2.0, long=2.8, short=1.7)
    cornice(K, hw, hd, top - 0.9, h=1.0)
    # The portico: a raised stylobate, four columns, an entablature and a pediment with the guild's arms.
    py0, py1 = hd, hd + 6.0
    W0.bx(K("Trim"), -12.0, 12.0, py0 - 0.2, py1, -1.0, F, bevel=0.12)
    W0.cbx(m, -12.0, 12.0, py0, py1, -1.0, F)
    steps(K, m, -10.0, 10.0, py1, top=F, grow=0.0, run=1.2, key="Trim")
    cols = (-9.6, -3.6, 3.6, 9.6)
    ch = 12.0
    for x in cols:
        column(K, (x, py1 - 1.4, F), ch, r=0.85)
        W0.cbx(m, x - 1.1, x + 1.1, py1 - 2.5, py1 - 0.3, F, F + ch)
    ez = F + ch
    W0.bx(K("Trim"), -11.4, 11.4, py0 - 0.2, py1 - 0.2, ez, ez + 1.2, bevel=0.1)
    W0.bx(K("Royal"), -11.2, 11.2, py1 - 0.35, py1 - 0.1, ez + 0.25, ez + 0.95)
    for k in range(12):
        x = G.lerp(-10.6, 10.6, k / 11)
        W0.plate(K("Gold"), star_outline(0.28, 0.12, 4, 90), 0.1, at=(x, py1 - 0.05, ez + 0.6))
    W0.bx(K("Trim"), -11.8, 11.8, py0 - 0.2, py1 + 0.2, ez + 1.2, ez + 1.8, bevel=0.1)
    pf = Fr((0, 0, 0), 90)
    gable_roof(K("Roof"), pf.sub((hd + 3.0, 0, 0)), 11.8, 7.0, ez + 1.8, 0.42, over=0.6, th=0.6, rows=5, lip=0.18)
    tymp = Fr((0, py1 - 0.6, 0), 0)
    tymp.plate(K("Trim"), [(-11.6, ez + 1.8), (11.6, ez + 1.8), (0.0, ez + 1.8 + 11.6 * 0.42)], 0.8)
    W0.col(m, (24.0, 6.5, 6.6), (0, (py0 + py1) / 2, ez + 3.3))
    # The arms in the tympanum: a royal shield with crossed swords.
    arms = Fr((0, py1 - 0.1, 0), 0)
    for s in (-1, 1):
        a = arms.p(-s * 2.6, 0.2, ez + 2.0)
        b = arms.p(s * 2.4, 0.2, ez + 5.6)
        sword(K, a, b - a, length=6.0, blade="Steel", hilt="Gold", width=0.36, side=(0, 1, 0))
    shield_kite(K, arms, (0, 0.35, ez + 4.2), w=2.4, h=2.9, face="Royal", rim="Gold", emblem="Gold")
    # Banners between the columns, braziers on the steps, lanterns by the door.
    face = Fr((0, hd, 0), 0)

    def guild_emblem(K, fr_, c):
        fr_.plate(K("Gold"), star_outline(0.6, 0.25, 4, 90), 0.14, at=(c.x, c.y + 0.02, c.z))

    for x in (-6.6, 6.6):
        banner(K, Fr((x, py1 - 1.4, 0), 0), (0, 0, ez - 0.4), w=2.2, h=6.8, cloth="Royal", trim="Gold",
               emblem=guild_emblem)
    for s in (-1, 1):
        brazier(K, (s * 11.0, py1 + 1.6, 0.0), h=3.8)
        W0.cbx(m, s * 11.0 - 1.0, s * 11.0 + 1.0, py1 + 0.6, py1 + 2.6, 0.0, 3.8)
        wall_lantern(K, face, s * 5.0, F + 6.0)

    def sign_board(K, sf):
        shield_kite(K, sf, (0, 0, -1.7), w=2.6, h=3.2, face="Royal", rim="Gold", emblem="Gold")
        for s in (-1, 1):
            a = sf.p(-s * 1.6, 0, -3.8)
            b = sf.p(s * 1.6, 0, -0.2)
            sword(K, a, b - a, length=(b - a).length + 0.4, side=sf.d(0, 1, 0))

    hanging_sign(K, face, 15.6, F + 11.6, arm=4.2, chain=0.4, board=sign_board)
    # Blue slate hip roof with a bell cupola flying the guild's banner.
    slope = 0.7
    roof = hip_roof(K("Roof"), 0, 0, hw, hd, top, slope, over=1.6, th=0.8, rows=8, lip=0.24, kick=0.35)
    hip_cols(m, 0, 0, roof, slope)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = V(sx * roof["ex"], sy * roof["ey"], roof["zt"](0) + 0.15)
            b = V(sx * (roof["ex"] - roof["d_end"]), sy * (roof["ey"] - roof["d_end"]), roof["z_top"] + 0.15)
            rod(K("RoofTrim"), a, b, 0.34, seg=6)
    rl = roof["ex"] - roof["d_end"]
    W0.cyl(K("RoofTrim"), 0.42, 0.42, (-rl, 0, roof["z_top"] + 0.1), (rl, 0, roof["z_top"] + 0.1), seg=8)
    cz = roof["z_top"] - 0.5
    W0.bx(K("Trim"), -3.0, 3.0, -3.0, 3.0, cz, cz + 1.2, bevel=0.1)
    for k in range(8):
        a = TAU * k / 8 + math.pi / 8
        column(K, (math.cos(a) * 2.2, math.sin(a) * 2.2, cz + 1.2), 4.2, r=0.32, seg=8)
    K("Iron").lathe([(0.0, 0.0), (0.9, 0.0), (1.1, 0.9), (1.4, 1.3), (1.4, 1.45), (0.0, 1.45)],
                    V(0, 0, cz + 2.9), None, segments=12)
    W0.lathe(K("Trim"), [(2.9, 0.0), (2.9, 0.5), (0.0, 0.5)], (0, 0, cz + 5.4), seg=16)
    W0.lathe(K("Roof"), [(3.0, 0.0), (2.9, 0.6), (2.4, 1.6), (1.5, 2.5), (0.6, 3.0), (0.0, 3.2)], (0, 0, cz + 5.9),
             seg=16)
    W0.lathe(K("Gold"), [(0.0, 0.0), (0.4, 0.0), (0.2, 0.5), (0.35, 0.9), (0.0, 1.3)], (0, 0, cz + 9.0), seg=8)
    pennant(K, (0, 0, cz + 10.2), h=4.6, cloth="Royal", length=4.4)
    W0.cbx(m, -3.0, 3.0, -3.0, 3.0, cz, cz + 9.0)

    # ---- interior
    W0.bx(K("Flags"), -ix, ix, -iy, iy, F - 0.3, F + 0.01)
    W0.bx(K("Gold"), -2.6, 2.6, -6.4, iy, F, F + 0.06)
    W0.bx(K("Royal"), -2.3, 2.3, -6.4, iy, F, F + 0.1)
    ceil = top - 1.2
    W0.bx(K("Timber"), -ix, ix, -iy, iy, ceil, ceil + 0.4)
    T = K("DarkWood")
    for y in (-10.0, -4.0, 4.0, 10.0):
        W0.bx(T, -ix, ix, y - 0.55, y + 0.55, ceil - 1.2, ceil, bevel=0.08)
    for x in (-9.0, 9.0):
        W0.bx(T, x - 0.6, x + 0.6, -iy, iy, ceil - 2.0, ceil - 1.2, bevel=0.08)
        for y in (-4.0, 4.0):
            column(K, (x, y, F), ceil - 2.0 - F, r=0.8)
            W0.cbx(m, x - 1.1, x + 1.1, y - 1.1, y + 1.1, F, ceil - 2.0)
    wainscot(K, ix, iy, F, 3.4, key="Mahogany", rail="Timber", gaps=[(-3.2, 3.2)])
    # Reception desk under the giant sword and the guild's banner.
    cy = -8.6
    counter(K, Fr((0, cy, F), 0), 11.0, 2.6, 3.6, body="Mahogany", top="Timber", panel="Royal", trim="Gold")
    for s in (-1, 1):
        Fr((s * 6.2, cy - 0.9, F), s * 25).bx(K("Mahogany"), -1.0, 1.0, -1.3, 1.3, 0.0, 3.3, bevel=0.06)
        Fr((s * 6.2, cy - 0.9, F), s * 25).bx(K("Timber"), -1.2, 1.2, -1.5, 1.5, 3.3, 3.6, bevel=0.06)
    W0.cbx(m, -7.4, 7.4, cy - 1.4, cy + 1.6, F, F + 3.6)
    ct = F + 3.6
    m.spot("Counter", (0, cy, ct))
    m.spot("Guildmaster", (0, cy - 2.9, F), 0)
    W0.bx(K("BookD"), -2.4, -0.8, cy - 0.5, cy + 0.6, ct, ct + 0.3)
    W0.bx(K("Paper"), -2.3, -0.9, cy - 0.45, cy + 0.55, ct + 0.3, ct + 0.36)
    W0.cyl(K("Black"), 0.18, 0.15, (1.2, cy + 0.2, ct), (1.2, cy + 0.2, ct + 0.35), seg=8)
    K("Bone").horn(V(1.25, cy + 0.2, ct + 0.3), (0.2, 0.1, 1), 0.9, 0.06, segments=4, steps=3)
    K("Gold").lathe([(0.0, 0.0), (0.4, 0.0), (0.1, 0.15), (0.06, 0.6), (0.3, 0.75), (0.0, 0.8)], V(3.4, cy, ct),
                    None, segments=8)
    for x in (-4.6, 4.6):
        candle(K, (x, cy, ct), h=0.9)
    back = Fr((0, -iy, F), 0)
    back.plate(K("Royal"), [(-4.0, 13.4), (4.0, 13.4), (4.0, 4.2), (0.0, 2.6), (-4.0, 4.2)], 0.15, at=(0, 0.2, 0))
    back.plate(K("Gold"), [(-4.2, 13.4), (4.2, 13.4), (4.2, 4.0), (0.0, 2.3), (-4.2, 4.0)], 0.08, at=(0, 0.1, 0))
    back.plate(K("Gold"), star_outline(1.6, 0.65, 4, 90), 0.2, at=(0, 0.3, 6.4))
    sword(K, back.p(0, 0.6, 2.4), V(0, 0, 1), length=10.2, blade="Steel", hilt="Gold", width=0.95, side=(0, 1, 0))
    for s in (-1, 1):
        banner(K, back.sub((s * 9.0, 0.3, 0)), (0, 0, 13.0), w=3.0, h=7.5, cloth="Crimson" if s < 0 else "Royal",
               trim="Gold", emblem=guild_emblem)
        weapon_rack(K, back.sub((s * 9.0, 0, 0)), 5.0, h=4.6, rng=rng, kinds=("spear", "axe", "sword"))
    W0.cbx(m, -ix, -6.4, -iy, -iy + 1.0, F, F + 5.0)
    W0.cbx(m, 6.4, ix, -iy, -iy + 1.0, F, F + 5.0)
    # The quest board on the left wall, crowded with notices.
    left = Fr((-ix, 0, F), -90)
    qb = left.sub((-2.0, 0, 0))
    qb.bx(K("Timber"), -7.0, 7.0, 0.0, 0.5, 2.0, 10.0, bevel=0.1)
    qb.bx(K("Cork"), -6.5, 6.5, 0.3, 0.6, 2.5, 9.5)
    qb.bx(K("Timber"), -7.4, 7.4, -0.05, 0.8, 9.9, 10.6, bevel=0.08)
    qb.bx(K("Timber"), -7.2, 7.2, -0.05, 1.0, 1.7, 2.1, bevel=0.06)
    shield_kite(K, qb, (0, 0.9, 11.6), w=1.8, h=2.2, face="Royal", rim="Gold", emblem="Gold")
    for s in (-1, 1):
        stroke(K("Steel"), qb.p(-s * 1.8, 0.85, 10.6), qb.p(s * 1.6, 0.85, 12.8), V(1, 0, 0), 0.3, 0.08)
    placed = 0
    tries = 0
    notes = []
    while placed < 34 and tries < 400:
        tries += 1
        w_, h_ = rng.uniform(0.9, 1.6), rng.uniform(1.1, 1.8)
        x, z = rng.uniform(-6.0 + w_ / 2, 6.0 - w_ / 2), rng.uniform(2.9 + h_ / 2, 9.1 - h_ / 2)
        if any(abs(x - a) < (w_ + b) / 2 * 0.75 and abs(z - c) < (h_ + d) / 2 * 0.75 for a, c, b, d in notes):
            continue
        notes.append((x, z, w_, h_))
        placed += 1
        n = qb.sub((x, 0.66, z))
        ang = rng.uniform(-8, 8)
        n.box(K(rng.choice(("Paper", "PaperB"))), (w_, 0.05, h_), (0, 0, 0), r=(0, ang, 0))
        n.ball(K("Pin"), 0.09, (0, 0.06, h_ / 2 - 0.15), seg=6, rings=4)
        for k in range(rng.randrange(2, 4)):
            n.box(K("Black"), (w_ * rng.uniform(0.4, 0.75), 0.04, 0.06), (0, 0.04, h_ / 2 - 0.4 - k * 0.25),
                  r=(0, ang, 0))
    W0.cbx(m, -ix, -ix + 1.0, -5.4, 9.4, F, F + 10.6)
    m.spot("QuestBoard", (-ix + 0.65, 2.0, F + 6.0), -90)
    # Trophies on the right wall: a wyvern, a boar and a horned skull, with crossed axes.
    right = Fr((ix, 0, F), 90)
    for (u, z, kind, sc) in ((-6.0, 9.4, "boar", 0.9), (0.0, 10.0, "wyvern", 1.25), (6.0, 9.4, "skull", 0.95)):
        monster_head(K, right, (u, 0, z), kind, scale=sc)
    for s in (-1, 1):
        a = right.p(-s * 1.6 + 11.0, 0.4, 5.4)
        b = right.p(s * 1.4 + 11.0, 0.4, 8.6)
        axe(K, a, b - a, length=3.8)
    # Long tables with benches for the adventurers, and a weapon rack by the door.
    for (x, y) in ((8.6, 9.6), (-8.4, 9.6)):
        tf = Fr((x, y, F), 0)
        table(K, tf, 9.0, 2.8, 3.0, key="Mahogany", top="Timber")
        for s in (-1, 1):
            bench(K, tf.sub((0, s * 2.4, 0)), 8.4, h=1.8)
        W0.cbx(m, x - 4.5, x + 4.5, y - 3.0, y + 3.0, F, F + 3.0)
        for k in range(3):
            tankard(K, tf.p(rng.uniform(-3.5, 3.5), rng.uniform(-0.8, 0.8), 3.0), s=0.8, foam=None)
        K("Paper").box((1.8, 1.3, 0.05), tf.p(-1.0, 0.0, 3.03), r=G.rot(0, 0, rng.uniform(-20, 20)))
        candle(K, tf.p(1.6, 0.2, 3.0), h=0.8, holder="Iron")
    for (x, y) in ((14.0, 2.0), (14.0, -3.6)):
        tf = Fr((x, y, F), 90)
        table(K, tf, 3.6, 2.4, 3.0, key="Mahogany", top="Timber")
        W0.cbx(m, x - 1.2, x + 1.2, y - 1.8, y + 1.8, F, F + 3.0)
        for s in (-1, 1):
            chair(K, Fr((x, y + s * 2.4, F), 180 if s > 0 else 0), key="Mahogany", seat="Royal")
    # The great chandelier and lanterns between the beams.
    chandelier(K, (0.0, 0.0, ceil - 4.6), ceil - 1.2, r=3.2, n=12, metal="Iron", tiers=2)
    for (x, y) in ((-14.0, -10.0), (14.0, -10.0), (-14.0, 10.0), (14.0, 10.0)):
        hanging_lantern(K, (x, y, ceil - 4.0), ceil - 1.2)
    for x in (-4.0, 4.0):
        banner(K, Fr((x, -4.0, 0), 0), (0, 0.7, ceil - 1.3), w=2.0, h=5.2, cloth="Royal" if x < 0 else "Crimson",
               trim="Gold", emblem=guild_emblem)
    for fr_ in (right,):
        for u in (-11.0, -3.0, 3.0):
            sconce(K, fr_, u, 6.6, metal="Iron")
    return m


BUILDERS = [
    ("EnchantingShop", enchanting_shop),
    ("GrandBlacksmith", grand_blacksmith),
    ("MerchantGeneral", merchant_general),
    ("MerchantArmory", merchant_armory),
    ("MerchantAlchemist", merchant_alchemist),
    ("MerchantJeweler", merchant_jeweler),
    ("GrandTavern", grand_tavern),
    ("GuildHall", guild_hall),
]

models = [fn() for name, fn in BUILDERS if G.wanted(name)]
G.save_batch("BuildingsCityShops", models, "Buildings")
