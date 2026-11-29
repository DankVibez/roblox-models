"""Floor 1 props and NPCs: the waystone, the floor gate, loot drops and the town NPCs (AGENTS.md > Models).

  blender --background --factory-startup --python tools/blender/build_props.py -- [--preview <folder>] [--only A,B]

Writes art/Props/Props.blend, art/Props/Props.fbx and src/server/Modules/AssetManifests/Props.luau.
Part names the game code relies on: Waystone.Base, Waystone.Crystal (Studio spins it), FloorGate.Base, FloorGate.Seal.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix  # noqa: E402

import bmesh  # noqa: E402
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402

G.reset()

TAU = 2 * math.pi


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
    """A straight bar from p0 to p1 whose thickness (depth) runs along `normal` (rune lines, straps, trims)."""
    p0, p1 = V(p0), V(p1)
    return part.box((width, depth, (p1 - p0).length), (p0 + p1) / 2, r=frame(p1 - p0, normal), bevel=bevel,
                    segments=1)


# Neighbouring stones keep this hairline gap: glazelib welds vertices that touch, which would join the blocks and
# smear their shading.
GAP = 0.012


def merge(part, src):
    """Copies a scratch bmesh into the part (and frees it). Returns the new verts.

    Shapes that need bmesh ops such as subdivide or solidify are built in their own bmesh first: those ops can
    reallocate the vertex table, after which glazelib's "verts that weren't there before" tracking stops matching."""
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
    """A bevelled box of `size` whose corners are then bent by fn(u, v, w) -> point, with u, v, w in 0..1 across the
    box's x, y and z. Use it for wedge-shaped masonry (arch stones, curved steps). cuts adds loops along x."""
    sx, sy, sz = size
    bm = bmesh.new()
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if cuts:
        edges = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > 1e-6]
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=cuts, use_grid_fill=True)
    del res
    if bevel > 0:
        edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > 0.5]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segments, affect="EDGES", profile=0.5,
                        clamp_overlap=True)
    for v in bm.verts:
        v.co = V(fn(v.co.x / sx + 0.5, v.co.y / sy + 0.5, v.co.z / sz + 0.5))
    return merge(part, bm)


def ring_blocks(part, n, r0, r1, z0, z1, a_start=0.0, bevel=0.07, cuts=1, jitter=0.0, seed=1):
    """A ring of n fitted stone blocks between radius r0 and r1 (a round step or platform)."""
    rng = random.Random(seed)
    out = []
    eps = GAP / r1
    for i in range(n):
        a0 = a_start + TAU * i / n + eps
        a1 = a0 + TAU / n - 2 * eps
        top = z1 + rng.uniform(-jitter, jitter)

        def fn(u, v, w, a0=a0, a1=a1, top=top):
            a = G.lerp(a0, a1, u)
            r = G.lerp(r0, r1, v)
            return V(math.cos(a) * r, math.sin(a) * r, G.lerp(z0, top, w))

        out += warp_box(part, ((r0 + r1) / 2 * (a1 - a0), r1 - r0, top - z0), fn, bevel=bevel, cuts=cuts)
    return out


def arc_block(part, centre, a0, a1, r0, r1, y0, y1, bevel=0.08, cuts=2):
    """A wedge stone of an arch in the XZ plane (angles in radians, 0 = +X, pi/2 = up), y0..y1 deep."""
    c = V(centre)
    eps = GAP / r1
    a0, a1 = a0 + eps, a1 - eps

    def fn(u, v, w):
        a = G.lerp(a0, a1, u)
        r = G.lerp(r0, r1, w)
        return V(c.x + math.cos(a) * r, G.lerp(y0, y1, v), c.z + math.sin(a) * r)

    return warp_box(part, ((r0 + r1) / 2 * abs(a1 - a0), abs(y1 - y0), r1 - r0), fn, bevel=bevel, cuts=cuts)


def chamfer_square(h, c, z, x=0.0, y=0.0, hy=None):
    """8 points of a square with cut corners (half size h, or h by hy), counter-clockwise."""
    hy = h if hy is None else hy
    pts = [(h, -hy + c), (h, hy - c), (h - c, hy), (-h + c, hy), (-h, hy - c), (-h, -hy + c), (-h + c, -hy),
           (h - c, -hy)]
    return [V(x + px, y + py, z) for px, py in pts]


def ellipse_ring(z, rx, ry_front, ry_back=None, n=16, x=0.0, y=0.0, power=2.0, wobble=None):
    """Points round an ellipse (front = +Y half). power > 2 makes it boxier. wobble(a) -> radius multiplier."""
    ry_back = ry_front if ry_back is None else ry_back
    pts = []
    for i in range(n):
        a = TAU * i / n
        c, s = math.cos(a), math.sin(a)
        cx = math.copysign(abs(c) ** (2 / power), c)
        sy = math.copysign(abs(s) ** (2 / power), s)
        k = wobble(a) if wobble else 1.0
        pts.append(V(x + cx * rx * k, y + sy * (ry_front if s > 0 else ry_back) * k, z))
    return pts


def arc_point(a, rx, ry, power=2.0):
    """Point on a (super)ellipse at angle a (radians), as an (x, y) offset."""
    c, s = math.cos(a), math.sin(a)
    return (math.copysign(abs(c) ** (2 / power), c) * rx, math.copysign(abs(s) ** (2 / power), s) * ry)


def sheet(part, levels, a0, a1, n=10, thick=0.05, power=2.0):
    """A curved cloth or plate panel: for each level (z, cx, cy, rx, ry[, wobble]) an arc of the ellipse from angle
    a0 to a1 (degrees, 90 = front/+Y, 270 = back), given thickness inwards. Lofted into a closed solid.
    wobble(a, t) -> extra radius (t runs 0..1 down the levels), for folds."""
    rings = []
    for li, lv in enumerate(levels):
        z, cx, cy, rx, ry = lv[:5]
        wob = lv[5] if len(lv) > 5 else None
        t = li / max(len(levels) - 1, 1)
        outer, inner = [], []
        for i in range(n + 1):
            a = math.radians(G.lerp(a0, a1, i / n))
            k = wob(a, t) if wob else 0.0
            ox, oy = arc_point(a, rx + k, ry + k, power)
            ix, iy = arc_point(a, rx + k - thick, ry + k - thick, power)
            outer.append(V(cx + ox, cy + oy, z))
            inner.append(V(cx + ix, cy + iy, z))
        rings.append(outer + list(reversed(inner)))
    return part.loft(rings)


def sheet_edge(levels, a, power=2.0, out=0.0):
    """The points down one side edge (angle a, degrees) of a sheet with these levels, pushed `out` radially."""
    pts = []
    for li, lv in enumerate(levels):
        z, cx, cy, rx, ry = lv[:5]
        wob = lv[5] if len(lv) > 5 else None
        t = li / max(len(levels) - 1, 1)
        k = wob(math.radians(a), t) if wob else 0.0
        x, y = arc_point(math.radians(a), rx + k + out, ry + k + out, power)
        pts.append(V(cx + x, cy + y, z))
    return pts


def shell(part, centre, radii, keep, thick=0.06, segments=20, rings=14):
    """A thick shell over an ellipsoid (hair caps, hoods, scarves). keep(d) gets each face's unit direction from the
    centre (in the ellipsoid's squashed space) and says whether that face stays."""
    bm = bmesh.new()
    c = V(centre)
    rx, ry, rz = radii
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0,
                              matrix=G.place(c, None, radii))
    drop = []
    for f in bm.faces:
        p = f.calc_center_median() - c
        if not keep(V(p.x / rx, p.y / ry, p.z / rz).normalized()):
            drop.append(f)
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=thick)
    return merge(part, bm)


def cap(part, centre, radii, levels, n=18, thick=0.06, front=90.0, wobble=None):
    """A shell over the top of an ellipsoid with a clean opening at the front (hair, scarves, hoods).
    levels: [(elevation degrees, gap degrees), ...] from the lowest ring up to the crown (elevation 90); gap is the
    half-angle of the face opening at that height (0 = closed all round). wobble(a, elevation) -> extra radius."""
    c = V(centre)
    rings = []
    for phi, gap in levels:
        ph = math.radians(phi)
        outer, inner = [], []
        for i in range(n + 1):
            a = math.radians(front + gap + (360 - 2 * gap) * i / n)
            k = wobble(a, phi) if wobble else 0.0
            for off, pts in ((0.0, outer), (-thick, inner)):
                pts.append(c + V(math.cos(a) * (radii[0] + off + k) * math.cos(ph),
                                 math.sin(a) * (radii[1] + off + k) * math.cos(ph),
                                 (radii[2] + off + k) * math.sin(ph)))
        rings.append(outer + list(reversed(inner)))
    return part.loft(rings)


def jag_edge(verts, centre, below, depth, count, phase=0.0):
    """Pulls the verts under height `below` down into points round the axis through centre (hair and cloth
    edges cut into locks or tatters)."""
    for v in verts:
        if v.co.z < below:
            a = math.atan2(v.co.y - centre.y, v.co.x - centre.x)
            v.co.z -= depth * max(0.0, math.sin(a * count + phase)) ** 1.5


def coin(part, centre, normal, r=0.26, th=0.065, segments=18):
    """A gold coin with a raised rim and centre boss."""
    n = V(normal).normalized()
    c = V(centre)
    prof = [(0.0, 0.0), (r * 0.93, 0.0), (r, 0.2), (r, 0.8), (r * 0.93, 1.0), (r * 0.8, 1.0), (r * 0.76, 0.72),
            (r * 0.42, 0.72), (r * 0.36, 0.98), (0.0, 0.98)]
    return part.lathe(prof, c - n * th / 2, c + n * th / 2, segments=segments)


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
    """Draws GLYPHS[idx] through to_world(u, v) -> point (size scales the cell)."""
    for (u0, v0), (u1, v1) in GLYPHS[idx % len(GLYPHS)]:
        stroke(part, to_world(u0 * size, v0 * size), to_world(u1 * size, v1 * size), normal, width, depth)


def moss(part, at, radius, seed=1, height=0.12):
    """A flattened, lumpy moss cushion: a main lump and a smaller one beside it (use on a subdiv=1 part)."""
    rng = random.Random(seed)
    at = V(at)
    a = rng.uniform(0, TAU)
    vs = part.ico((radius, radius * 0.8, height), at, r=(0, 0, math.degrees(a)), subdivisions=1)
    side = at + V(math.cos(a + 1.3), math.sin(a + 1.3), 0) * radius * 0.75
    vs += part.ico((radius * 0.5, radius * 0.45, height * 0.85), side, subdivisions=1)
    return part.jitter(vs, radius * 0.06, seed=seed)


# --------------------------------------------------------------------------------------------------------------------
# Props


def waystone():
    m = G.Model("Waystone", "Prop")
    stone = (150, 150, 160)
    pillar = (146, 152, 172)
    dark = (92, 92, 106)
    rune = (70, 175, 255)

    # Base: a round two-step platform of fitted stone blocks.
    base = m.part("Base", stone, "Slate", smooth=False, collide=True)
    ring_blocks(base, 14, 2.3, 4.0, 0.0, 0.6, jitter=0.03, seed=3)
    ring_blocks(base, 10, 0.9, 3.15, 0.55, 1.2, a_start=0.3, seed=5)
    base.cylinder(1.0, 1.0, (0, 0, 0.5), (0, 0, 1.18), segments=10)

    # Obelisk: a dark plinth, a tapering shaft with chamfered corners, a collar near the top.
    plinth = m.part("Plinth", dark, "Slate", smooth=False, collide=True)
    plinth.box((2.2, 2.2, 0.55), (0, 0, 1.45), bevel=0.09)
    plinth.box((1.85, 1.85, 0.35), (0, 0, 1.85), bevel=0.07)
    plinth.box((1.25, 1.25, 0.16), (0, 0, 6.9), bevel=0.04)
    for k in range(4):  # corner buttresses on the plinth
        a = math.radians(45 + 90 * k)
        plinth.box((0.42, 0.42, 0.75), (math.cos(a) * 1.13, math.sin(a) * 1.13, 1.55), r=(0, 0, 45 + 90 * k),
                   bevel=0.06)

    obelisk = m.part("Obelisk", pillar, "Slate", smooth=False, collide=True)
    z0, z1, h0, h1 = 2.0, 7.6, 0.7, 0.48

    def half(z):
        return G.lerp(h0, h1, (z - z0) / (z1 - z0))

    obelisk.loft([chamfer_square(half(z), 0.13, z) for z in (z0, 3.0, 5.0, z1)])
    # A raised carved frame round the rune column on each face.
    nrm0 = V(0, z1 - z0, h0 - h1).normalized()
    for f in range(4):
        rotm = Matrix.Rotation(f * math.pi / 2, 4, "Z")
        n = (rotm @ nrm0.to_4d()).to_3d()

        def fp(u, z, rotm=rotm):
            return rotm @ V(u * half(z), half(z), z)

        for s in (-1, 1):
            stroke(obelisk, fp(0.64 * s, 2.25), fp(0.64 * s, 6.62), n, 0.11, 0.08, bevel=0.02)
        for z in (2.25, 6.62):
            stroke(obelisk, fp(-0.7, z), fp(0.7, z), n, 0.11, 0.08, bevel=0.02)

    cap = m.part("Capstone", "Gold", "Metal", sharp=35)
    cap.loft([chamfer_square(0.55, 0.13, 7.55), chamfer_square(0.55, 0.13, 7.72), chamfer_square(0.5, 0.12, 7.72),
              [V(0, 0, 8.35)] * 8])
    for k in range(4):  # a cradle of prongs reaching up for the crystal
        a = math.radians(45 + 90 * k)
        d = V(math.cos(a), math.sin(a), 0)
        cap.horn(d * 0.5 + V(0, 0, 7.62), d * 0.5 + V(0, 0, 1), 1.05, 0.1, curve=-d * 0.32, segments=8, steps=6)

    # Runes: a column of glowing glyphs on each face, plus a rune ring on the platform.
    runes = m.part("Runes", rune, "Neon")
    nrm = V(0, z1 - z0, h0 - h1).normalized()
    for f in range(4):
        rotm = Matrix.Rotation(f * math.pi / 2, 4, "Z")
        n = (rotm @ nrm.to_4d()).to_3d()

        def on_face(u, z, rotm=rotm):
            return rotm @ (V(u, half(z), z) + nrm * 0.005)

        for g, zc in enumerate((2.75, 3.6, 4.45, 5.3, 6.15)):
            glyph(runes, g + f * 2, lambda u, v, zc=zc: on_face(u, zc + v * 1.1), n, 0.62, width=0.1, depth=0.05)
    runes.torus(2.55, 0.06, (0, 0, 1.2), segments=36, sides=4)
    runes.torus(2.95, 0.045, (0, 0, 1.2), segments=36, sides=4)
    for k in range(10):
        a = TAU * k / 10 + 0.31
        c = V(math.cos(a) * 2.75, math.sin(a) * 2.75, 1.21)
        t = V(-math.sin(a), math.cos(a), 0)
        rad = V(math.cos(a), math.sin(a), 0)
        glyph(runes, k, lambda u, v, c=c, t=t, rad=rad: c + t * u + rad * v * 0.55, V(0, 0, 1), 0.32,
              width=0.05, depth=0.04)

    # The floating crystal (its own part; Studio spins it): a hexagonal crystal with four small shards around it.
    crystal = m.part("Crystal", (110, 200, 255), "Neon", smooth=False, glow={"range": 16, "brightness": 1.5})
    crystal.lathe([(0.0, 0.0), (0.42, 0.55), (0.52, 0.85), (0.52, 1.2), (0.42, 1.5), (0.0, 2.05)], (0, 0, 8.8),
                  segments=6)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        d = V(math.cos(a), math.sin(a), 0)
        crystal.gem(0.13, d * 0.95 + V(0, 0, 9.8 + (0.15 if k % 2 else -0.15)), r=frame(V(0, 0, 1) + d * 0.35, d),
                    facets=4, height=2.4)

    # Moss and a few loose stones so it sits in the grass.
    green = m.part("Moss", "Moss", "SmoothPlastic", subdiv=1)
    for i, (x, y, z, r) in enumerate([(3.4, 1.2, 0.6, 0.5), (-2.6, -2.7, 0.6, 0.55), (-3.6, 0.9, 0.58, 0.4),
                                      (1.2, -2.75, 1.2, 0.45), (-0.55, 1.05, 1.72, 0.28), (1.1, -1.25, 1.2, 0.35)]):
        moss(green, (x, y, z), r, seed=i + 1, height=0.12)
    rubble = m.part("Rubble", dark, "Slate", smooth=False)
    for i, (x, y, s) in enumerate([(4.4, -0.8, 0.3), (4.15, -1.35, 0.18), (-4.3, -1.6, 0.26), (-1.2, 4.3, 0.22),
                                   (0.6, 4.35, 0.15)]):
        rubble.jitter(rubble.ico((s * 1.2, s, s * 0.7), (x, y, s * 0.45), subdivisions=1), s * 0.15, seed=i)
    return m


def floor_gate():
    m = G.Model("FloorGate", "Prop")
    stone = (182, 174, 160)
    dark = (112, 106, 118)
    violet = "Arcane"
    bright = (226, 196, 255)

    # Base: the bottom platform, then two steps up to the threshold (both sides, so it reads from behind too).
    base = m.part("Base", dark, "Slate", smooth=False, collide=True)
    rng = random.Random(4)
    xs = [-10.6, -7.0, -3.6, 0.0, 3.4, 7.0, 10.6]
    for ys in ((-5.4, -1.8), (-1.8, 1.8), (1.8, 5.4)):
        for x0, x1 in zip(xs, xs[1:]):
            h = 0.6 + rng.uniform(-0.03, 0.03)
            base.box((x1 - x0 - GAP, ys[1] - ys[0] - GAP, h), ((x0 + x1) / 2, (ys[0] + ys[1]) / 2, h / 2), bevel=0.1,
                     segments=1)

    steps = m.part("Steps", stone, "Slate", smooth=False, collide=True)
    for z0, hx, hy, n in ((0.6, 9.8, 4.4, 6), (1.2, 9.3, 3.2, 5)):
        xs = [G.lerp(-hx, hx, i / n) for i in range(n + 1)]
        for x0, x1 in zip(xs, xs[1:]):
            steps.box((x1 - x0 - GAP, hy * 2, 0.6), ((x0 + x1) / 2, 0, z0 + 0.3), bevel=0.09, segments=1)

    # Pillars: a dark plinth, a shaft of stacked stones with a carved inset panel, a dark capital.
    pillars = m.part("Pillars", stone, "Slate", smooth=False, collide=True)
    trim = m.part("PillarTrim", dark, "Slate", smooth=False, collide=True)
    panels = m.part("Panels", G.shade(dark, 0.8), "Slate", smooth=False)
    pr = m.part("PillarRunes", violet, "Neon")
    spring = 17.0
    for s in (-1, 1):
        x = 7.5 * s
        trim.box((3.6, 3.6, 0.7), (x, 0, 2.15), bevel=0.12, segments=1)
        trim.box((3.2, 3.2, 0.5), (x, 0, 2.7), bevel=0.1, segments=1)
        zs = [2.95, 5.05, 7.15, 9.25, 11.35, 13.45, 15.5]
        for i, (za, zb) in enumerate(zip(zs, zs[1:])):
            w = 2.6 if i % 2 == 0 else 2.5
            pillars.box((w, w, zb - za), (x, 0, (za + zb) / 2), bevel=0.11, segments=1)
        trim.box((3.0, 3.0, 0.45), (x, 0, 15.72), bevel=0.1, segments=1)
        trim.box((3.5, 3.5, 0.85), (x, 0, 16.37), bevel=0.12, segments=1)
        trim.box((3.8, 3.8, 0.25), (x, 0, 16.9), bevel=0.06, segments=1)
        for fy in (-1, 1):
            panels.box((1.5, 0.2, 9.0), (x, fy * 1.27, 9.3), bevel=0.06, segments=1)
            for g, zc in enumerate((5.8, 7.9, 10.0, 12.1)):
                glyph(pr, g + (s + 1) + (fy + 1) * 2, lambda u, v, zc=zc, fy=fy: V(x + u * fy, fy * 1.37, zc + v * 1.3),
                      V(0, fy, 0), 1.0, width=0.11, depth=0.08)

    # Arch: wedge stones (voussoirs) with a big keystone, framed by a dark moulding.
    arch = m.part("Arch", stone, "Slate", smooth=False, collide=True)
    arch_alt = m.part("ArchAlt", G.shade(stone, 0.86), "Slate", smooth=False, collide=True)
    centre = V(0, 0, spring)
    key_half = math.radians(8.5)
    n_side = 5
    for side in (0, 1):
        for i in range(n_side):
            span = (math.pi / 2 - key_half) / n_side
            a0 = i * span if side == 0 else math.pi - (i + 1) * span
            arc_block(arch if i % 2 == 0 else arch_alt, centre, a0, a0 + span, 6.0, 9.0, -1.3, 1.3, bevel=0.12)
    keystone = m.part("Keystone", dark, "Slate", smooth=False, collide=True)
    arc_block(keystone, centre, math.pi / 2 - key_half, math.pi / 2 + key_half, 5.6, 9.8, -1.75, 1.75, bevel=0.14)
    moulding = m.part("ArchTrim", dark, "Slate", smooth=False)
    prof = [(-0.3, -1.0), (0.3, -1.0), (0.3, 1.0), (-0.3, 1.0)]
    for a0, a1 in ((0.0, math.pi / 2 - key_half), (math.pi / 2 + key_half, math.pi)):
        pts = [centre + V(math.cos(a) * 9.25, 0, math.sin(a) * 9.25) for a in
               [G.lerp(a0, a1, i / 16) for i in range(17)]]
        moulding.tube(pts, 1.45, profile=prof, up=(0, 1, 0))

    # Emblem: a gold-framed glowing star on both faces of the keystone.
    frame_part = m.part("EmblemFrame", "Gold", "Metal", sharp=35)
    emblem = m.part("Emblem", bright, "Neon", smooth=False, glow={"range": 12, "brightness": 1.2})
    star = []
    for k in range(16):
        a = math.pi / 2 + TAU * k / 16
        rr = 0.8 if k % 4 == 0 else (0.24 if k % 2 else 0.4)
        star.append((math.cos(a) * rr, math.sin(a) * rr))
    for fy in (1, -1):
        ecentre = V(0, 1.78 * fy, spring + 7.7)
        frame_part.torus(0.95, 0.13, ecentre, r=(90, 0, 0), segments=20, sides=6)
        for k in range(4):
            a = math.radians(90 * k)
            frame_part.gem(0.17, ecentre + V(math.cos(a) * 0.95, 0.06 * fy, math.sin(a) * 0.95),
                           r=frame(V(0, fy, 0), V(math.cos(a), 0, math.sin(a))), facets=4, height=0.8)
        # The star is drawn as triangles from the centre so its concave outline works.
        for k in range(16):
            emblem.plate([(0, 0), star[k], star[(k + 1) % 16]], 0.14, at=ecentre + V(0, 0.02 * fy, 0))

    # The seal filling the opening (its own part, named Seal), with a magic circle inside it.
    outline = [(-6.3, 1.75), (6.3, 1.75)] + [(math.cos(a) * 6.3, spring + math.sin(a) * 6.3) for a in
                                                [math.radians(10 * k) for k in range(19)]]
    seal = m.part("Seal", violet, "Neon", transparency=0.5, smooth=False)
    seal.plate(outline, 0.25)
    circle = m.part("SealRunes", bright, "Neon", glow={"range": 20, "brightness": 1})
    cc = V(0, 0, 9.6)
    circle.torus(4.7, 0.1, cc, r=(90, 0, 0), segments=40, sides=4)
    circle.torus(3.95, 0.08, cc, r=(90, 0, 0), segments=40, sides=4)
    circle.torus(1.1, 0.08, cc, r=(90, 0, 0), segments=20, sides=4)
    for tri in (0, 1):
        pts = [cc + V(math.cos(a) * 3.95, 0, math.sin(a) * 3.95) for a in
               [math.pi / 2 + tri * math.pi + TAU * k / 3 for k in range(3)]]
        for k in range(3):
            stroke(circle, pts[k], pts[(k + 1) % 3], V(0, 1, 0), 0.12, 0.3)
    for k in range(12):
        a = TAU * k / 12
        c = cc + V(math.cos(a) * 4.32, 0, math.sin(a) * 4.32)
        t = V(-math.sin(a), 0, math.cos(a))
        rad = V(math.cos(a), 0, math.sin(a))
        glyph(circle, k, lambda u, v, c=c, t=t, rad=rad: c + t * u + rad * v * 0.9, V(0, 1, 0), 0.6,
              width=0.07, depth=0.3)

    # Braziers with violet flames either side of the steps.
    iron = m.part("Braziers", "DarkSteel", "Metal", sharp=35)
    flames = m.part("Flames", violet, "Neon", smooth=False)
    for s in (-1, 1):
        b = V(8.4 * s, 4.92, 0.6)
        iron.lathe([(0.0, 0.0), (0.46, 0.0), (0.46, 0.14), (0.22, 0.3), (0.17, 0.5), (0.15, 2.1), (0.26, 2.2),
                    (0.2, 2.3), (0.45, 2.4), (0.95, 2.75), (1.05, 3.1), (0.88, 3.1), (0.0, 2.95)], b, segments=12)
        iron.torus(0.2, 0.06, b + V(0, 0, 1.3), segments=12, sides=4)
        for k in range(4):  # little claws round the bowl rim
            a = TAU * k / 4 + 0.4
            d = V(math.cos(a), math.sin(a), 0)
            iron.horn(b + V(0, 0, 3.0) + d * 1.0, d * 0.4 + V(0, 0, 1), 0.4, 0.08, curve=-d * 0.08, segments=5,
                      steps=3)
        fc = b + V(0, 0, 2.95)
        flames.horn(fc, (0, 0, 1), 1.7, 0.62, curve=(0.15 * s, 0, 0.1), segments=7, steps=5)
        for k in range(5):
            a = TAU * k / 5 + 0.3
            d = V(math.cos(a), math.sin(a), 0)
            flames.horn(fc + d * 0.45, d * 0.25 + V(0, 0, 1), 0.85 + 0.15 * (k % 2), 0.28, curve=-d * 0.2,
                        segments=6, steps=4)

    # Moss on ledges and a few vines.
    green = m.part("Moss", "Moss", "SmoothPlastic", subdiv=1)
    for i, (x, y, z, r) in enumerate([(-7.5, 1.62, 17.03, 0.75), (8.0, -1.62, 17.03, 0.6), (-6.4, 2.4, 1.8, 0.7),
                                      (5.3, -2.4, 1.8, 0.6), (-9.9, 5.0, 0.6, 0.6), (10.2, -4.9, 0.6, 0.7),
                                      (4.2, 4.0, 1.2, 0.5)]):
        moss(green, (x, y, z), r, seed=i + 3, height=0.16)
    vines = m.part("Vines", G.shade("Moss", 0.8), "SmoothPlastic")
    for i, (x, y, z0, ln) in enumerate([(-8.85, 0.9, 16.9, 4.5), (-8.85, -0.3, 16.9, 2.6), (8.85, 0.4, 16.9, 3.6)]):
        pts = [V(x + 0.05 * math.sin(t * 3), y + 0.12 * math.sin(t * 5 + i), z0 - t * ln) for t in
               [k / 8 for k in range(9)]]
        vines.tube(pts, [0.09] * 8 + [0.03], segments=6)
        for k in range(1, 8, 2):
            p = pts[k]
            vines.ball((0.04, 0.2, 0.13), p + V(0.05 * (1 if x > 0 else -1), 0.1, 0), segments=6, rings=4)
    return m


def loot_coin():
    m = G.Model("LootCoin", "Prop")
    gold = m.part("Coins", (250, 196, 64), "Metal", sharp=30)
    pale = m.part("CoinsPale", (255, 220, 120), "Metal", sharp=30)
    r = 0.26
    # A little stack of three, a coin standing on its edge behind it, one leaning on the stack and two flat ones.
    for i, (dx, dy) in enumerate(((0.0, 0.0), (0.03, -0.02), (-0.02, 0.03))):
        coin(gold if i != 1 else pale, (0.12 + dx, -0.14 + dy, 0.0325 + i * 0.066), (0, 0, 1), r=r)
    coin(pale, (-0.3, -0.36, r), (0.35, 1, 0), r=r)
    coin(gold, (-0.34, 0.03, 0.125), (-0.45, 0.05, 1), r=r)  # leaning on the stack's edge
    coin(pale, (-0.12, 0.4, 0.0325), (0, 0, 1), r=r)
    coin(gold, (0.36, 0.26, 0.05), (0.15, 0.3, 1), r=r)
    # A star stamped on the top coin of the stack.
    star = []
    for k in range(10):
        a = math.pi / 2 + TAU * k / 10
        rr = 0.11 if k % 2 == 0 else 0.045
        star.append((math.cos(a) * rr, math.sin(a) * rr))
    for k in range(10):
        pale.plate([(0, 0), star[k], star[(k + 1) % 10]], 0.02, at=(0.1, -0.11, 0.2), r=(90, 0, 0))
    return m


def loot_potion():
    m = G.Model("LootPotion", "Prop")
    glass = m.part("Bottle", (255, 176, 186), "Glass", transparency=0.45)
    glass.lathe([(0.0, 0.0), (0.24, 0.0), (0.33, 0.035), (0.4, 0.13), (0.435, 0.29), (0.415, 0.44), (0.34, 0.56),
                 (0.2, 0.645), (0.13, 0.7), (0.115, 0.82), (0.15, 0.86), (0.155, 0.9), (0.13, 0.92), (0.0, 0.92)],
                (0, 0, 0), segments=20)
    liquid = m.part("Liquid", (255, 46, 76), "Neon")
    liquid.lathe([(0.0, 0.03), (0.23, 0.03), (0.31, 0.06), (0.375, 0.15), (0.405, 0.29), (0.395, 0.42),
                  (0.35, 0.5), (0.3, 0.53), (0.0, 0.53)], (0, 0, 0), segments=18)
    for p, rr in ((V(0.1, 0.05, 0.6), 0.035), (V(-0.06, 0.1, 0.66), 0.025), (V(0.03, -0.08, 0.63), 0.02)):
        liquid.ball(rr, p, segments=8, rings=5)  # bubbles rising off the surface, inside the neck
    # A painted-on highlight streak and dot on the glass, like a stylised game potion.
    shine = m.part("Shine", (255, 255, 255), "SmoothPlastic", transparency=0.2)
    prof = [(0.0, 0.24), (0.035, 0.33), (0.13, 0.4), (0.29, 0.435), (0.44, 0.415), (0.56, 0.34), (0.645, 0.2)]

    def bottle_r(z):
        for (z0, r0), (z1, r1) in zip(prof, prof[1:]):
            if z0 <= z <= z1:
                return G.lerp(r0, r1, (z - z0) / (z1 - z0))
        return prof[-1][1]

    pts = []
    for k in range(7):
        z = 0.14 + 0.3 * k / 6
        az = math.radians(100 + 6 * math.sin(k / 6 * math.pi))
        rr = bottle_r(z) + 0.004
        pts.append(V(math.cos(az) * rr, math.sin(az) * rr, z))
    vs = shine.tube(pts, [0.004, 0.014, 0.02, 0.022, 0.02, 0.014, 0.004], segments=6)
    for v in vs:  # flatten the streak onto the glass
        d = V(v.co.x, v.co.y, 0)
        r_here = bottle_r(v.co.z) + 0.004
        if d.length > 1e-6:
            v.co.xy = (d.normalized() * G.lerp(r_here, d.length, 0.35)).xy
    az = math.radians(98)
    shine.ball((0.022, 0.012, 0.022), V(math.cos(az), math.sin(az), 0) * (bottle_r(0.5) + 0.004) + V(0, 0, 0.5),
               r=(0, 0, 8), segments=8, rings=5)
    cork = m.part("Cork", (196, 150, 102), "Wood", sharp=40)
    cork.lathe([(0.0, 0.78), (0.11, 0.78), (0.125, 0.9), (0.15, 1.02), (0.145, 1.07), (0.12, 1.09), (0.0, 1.09)],
               (0, 0, 0), segments=12)
    twine = m.part("Twine", (214, 186, 140), "Fabric")
    twine.torus(0.128, 0.022, (0, 0, 0.76), segments=14, sides=5)
    twine.torus(0.128, 0.022, (0, 0, 0.8), segments=14, sides=5)
    twine.tube([V(0.11, 0.07, 0.77), V(0.2, 0.16, 0.7), V(0.24, 0.22, 0.6)], 0.016, segments=5)
    tag = m.part("Tag", "Bone", "SmoothPlastic", sharp=40)
    tag.plate([(-0.09, 0.0), (-0.05, 0.05), (0.05, 0.05), (0.09, 0.0), (0.09, -0.16), (-0.09, -0.16)], 0.02,
              at=(0.25, 0.24, 0.6), r=(8, 0, -40))
    heart = m.part("TagHeart", "Blood", "SmoothPlastic")
    tag_m = G.place((0.25, 0.24, 0.6), (8, 0, -40))
    tag_r = G.rot(8, 0, -40)
    for s in (-1, 1):
        heart.ball((0.026, 0.012, 0.026), tag_m @ V(0.021 * s, 0.012, -0.05), r=tag_r, segments=8, rings=5)
    heart.plate([(-0.046, 0.0), (0.046, 0.0), (0.0, -0.055)], 0.024, at=tag_m @ V(0, 0.012, -0.055), r=tag_r)
    return m


def loot_bag():
    m = G.Model("LootBag", "Prop")
    cloth = (176, 134, 88)
    rope_c = (214, 182, 126)
    bag = m.part("Bag", cloth, "Fabric", subdiv=1)
    levels = [(0.0, 0.3, 0.0), (0.04, 0.5, 0.03), (0.22, 0.6, 0.05), (0.46, 0.6, 0.065), (0.7, 0.5, 0.08),
              (0.88, 0.3, 0.12), (0.97, 0.21, 0.16), (1.04, 0.22, 0.12), (1.16, 0.3, 0.2), (1.28, 0.37, 0.26),
              (1.33, 0.33, 0.2), (1.25, 0.24, 0.1)]
    rings = []
    for i, (z, r, fold) in enumerate(levels):
        rings.append(ellipse_ring(z, r, r * 0.92, n=20,
                                  wobble=lambda a, f=fold, i=i: 1 + f * math.sin(a * (9 if i > 5 else 5) + i * 0.4)))
    bag.loft(rings)
    rope = m.part("Rope", rope_c, "Fabric")
    rope.torus(0.235, 0.05, (0, 0, 0.98), segments=20, sides=6)
    rope.torus(0.225, 0.045, (0, 0, 1.06), segments=20, sides=6)
    # Two short rope ends hanging from the knot, frayed at the tips.
    for s, tip in ((1, V(0.2, 0.36, 0.72)), (-1, V(-0.12, 0.4, 0.68))):
        a = V(0.04 * s, 0.25, 0.97)
        mid = V(G.lerp(a.x, tip.x, 0.4), 0.37, 0.88)
        rope.tube([a, mid, tip], [0.04, 0.036, 0.032], segments=6)
        rope.ball((0.05, 0.05, 0.065), tip, segments=8, rings=5)
        for k in range(3):
            d = V(0.03 * (k - 1), 0.02, -1)
            rope.horn(tip + V(0, 0, -0.03), d, 0.09, 0.022, segments=4, steps=2)
    patch = m.part("Patch", G.shade(cloth, 0.72), "Fabric", sharp=40)
    pc = V(-0.3, 0.5, 0.36)
    pn = V(-0.5, 0.86, 0.1).normalized()
    patch.box((0.28, 0.025, 0.26), pc, r=frame(V(0, 0, 1), pn), bevel=0.008)
    side = frame(V(0, 0, 1), pn)
    for k in range(4):  # stitches round the patch
        for j in range(3):
            t = (j - 1) * 0.085
            lx, lz = [(t, 0.13), (0.14, t), (t, -0.13), (-0.14, t)][k]
            p = pc + (side @ V(lx, 0.02, lz).to_4d()).to_3d()
            across = (side @ (V(0, 0, 0.035) if k % 2 == 0 else V(0.035, 0, 0)).to_4d()).to_3d() - \
                (side @ V(0, 0, 0).to_4d()).to_3d()
            stroke(rope, p - across, p + across, pn, 0.02, 0.02)
    gold = m.part("Gold", "Gold", "Metal")
    clasp_c = V(0.0, 0.26, 1.0)
    gold.lathe([(0.0, 0.0), (0.12, 0.0), (0.13, 0.3), (0.115, 0.6), (0.075, 0.65), (0.06, 1.0), (0.0, 1.0)],
               clasp_c, clasp_c + V(0, 0.06, 0), segments=14)
    for p, n in ((V(0.06, 0.0, 1.36), V(0.25, -0.9, 0.35)), (V(-0.1, -0.06, 1.36), V(-0.6, -0.5, 0.4)),
                 (V(0.0, 0.08, 1.3), V(0.1, 0.5, 1))):
        coin(gold, p, n, r=0.16, th=0.045, segments=14)
    gem = m.part("Gem", "Ruby", "Glass", smooth=False)
    gem.gem(0.045, clasp_c + V(0, 0.07, 0), r=(90, 0, 0), facets=6, height=0.9)
    return m


# --------------------------------------------------------------------------------------------------------------------
# NPC helpers. Joint positions are given for the right side (+X); side(p, -1) mirrors them to the left.


def side(p, s):
    return V(p[0] * s, p[1], p[2])


def sname(s):
    return "Left" if s < 0 else "Right"


def biped_bones(m, J):
    m.bone("Hips", J["hips"])
    m.bone("Torso", J["torso"])
    m.bone("Head", J["neck"])
    if "cape" in J:
        m.bone("Cape", J["cape"])
    for s in (-1, 1):
        n = sname(s)
        m.bone(f"{n}Arm", side(J["shoulder"], s))
        m.bone(f"{n}Forearm", side(J["elbow"], s))
        m.bone(f"{n}Leg", side(J["leg"], s))
        m.bone(f"{n}Shin", side(J["knee"], s))


def rot3(R, v):
    return R.to_3x3() @ V(v)


class Head:
    """A stylised head: an ellipsoid with a narrower jaw, plus a helper that finds points on its face."""

    def __init__(self, centre, radii, jaw=0.2, chin=0.04):
        self.c, self.r, self.jaw, self.chin = V(centre), V(radii), jaw, chin

    def warp(self, p):
        d = p - self.c
        t = max(0.0, -d.z / self.r.z)
        t2 = t * t
        return V(self.c.x + d.x * (1 - self.jaw * t2), self.c.y + d.y * (1 - 0.12 * t2) + self.chin * t2, p.z)

    def surface(self, dx, dz, out=0.0):
        """The point on the front of the face dx across and dz up from the centre, and its normal."""
        rx, ry, rz = self.r
        u, w = dx / rx, dz / rz
        y = ry * math.sqrt(max(0.0, 1 - u * u - w * w))
        n = V(dx / rx ** 2, y / ry ** 2, dz / rz ** 2).normalized()
        return self.warp(self.c + V(dx, y, dz)) + n * out, n


def build_head(m, H, skin, neck_base, nose=(0.075, 0.085, 0.07), nose_z=-0.13, neck_r=0.17, ears=True):
    """Skin: the head, ears (leave them off under a scarf), nose and neck (Head bone)."""
    head = m.part("Head", skin, bone="Head")
    vs = head.ball(tuple(H.r), H.c, segments=20, rings=13)
    head.bend(vs, lambda co: H.warp(co) - co)
    for s in ((-1, 1) if ears else ()):
        head.ball((0.075, 0.1, 0.14), H.c + V(s * H.r.x * 1.0, -0.04, -0.06), r=(0, 0, s * 20), segments=8,
                  rings=6)
    p, n = H.surface(0, nose_z, 0.0)
    head.ball(nose, p, r=frame(n, V(0, 0, 1)), segments=8, rings=6)
    head.cylinder(neck_r, neck_r * 0.95, V(neck_base) - V(0, 0, 0.08), H.c + V(0, -0.06, -H.r.z * 0.55), segments=12,
                  caps=False)
    return head


def hair_cap(part, H, hairline, out=0.065, inside=-0.09, puff=0.05, blend=14.0, ridges=0, ridge_depth=0.03,
             segments=20, rings=12):
    """A solid hair cap (use on a subdiv=1 part): an ellipsoid round the head whose vertices outside the hairline
    sink under the skin. The mesh stays closed, so its normals can't flip, and the visible hairline is wherever
    the hair surface meets the head. hairline: [(x, elevation), ...] where x is degrees round from the face (0)
    to the back of the head (180) and elevation is the hairline height in degrees (0 = level with the centre)."""
    verts = part.ball(tuple(H.r), H.c, segments=segments, rings=rings)
    for v in verts:
        d = v.co - H.c
        u = V(d.x / H.r.x, d.y / H.r.y, d.z / H.r.z).normalized()
        elev = math.degrees(math.asin(max(-1.0, min(1.0, u.z))))
        az = math.degrees(math.atan2(u.y, u.x))
        x = abs((az - 90 + 180) % 360 - 180)
        h = hairline[-1][1]
        for (x0, h0), (x1, h1) in zip(hairline, hairline[1:]):
            if x0 <= x <= x1:
                h = G.lerp(h0, h1, (x - x0) / (x1 - x0))
                break
        k = G.smoothstep((elev - h) / blend + 0.5)
        off = out + puff * max(0.0, u.z)
        if ridges:  # soft clumps round the back and sides
            off += ridge_depth * abs(math.sin(math.radians(az) * ridges / 2)) * max(0.0, 1 - u.z * 1.4) * min(1, x / 60)
        n = V(u.x / H.r.x, u.y / H.r.y, u.z / H.r.z).normalized()
        v.co = H.warp(H.c + V(u.x * H.r.x, u.y * H.r.y, u.z * H.r.z) + n * G.lerp(inside, off, k))
    return verts


def build_eyes(m, H, spacing=0.19, z=0.0, size=(0.09, 0.12), pupil="Pupil", lashes=None):
    """Eye whites with a highlight, dark pupils (and optional lashes, drawn in the pupil colour)."""
    whites = m.part("EyeWhites", "Eye", bone="Head")
    pupils = m.part("Pupils", pupil, bone="Head")
    w, h = size
    for s in (-1, 1):
        p, n = H.surface(s * spacing, z)
        R = frame(n, V(0, 0, 1))
        up = rot3(R, (0, 1, 0))
        whites.ball((w, h, 0.04), p, r=R, segments=12, rings=6)
        pupils.ball((w * 0.66, h * 0.74, 0.035), p + n * 0.022 - up * h * 0.1, r=R, segments=10, rings=6)
        whites.ball(0.02, p + n * 0.05 + up * h * 0.25 + V(-w * 0.22, 0, 0), segments=6, rings=4)
        if lashes:
            pts = [H.surface(s * (spacing + dx * w), z + dz * h, 0.02)[0] for dx, dz in
                   ((-0.9, 0.55), (0.0, 1.02), (0.85, 0.75), (1.25, 0.95))]
            pupils.tube(pts, [0.016, 0.026, 0.026, 0.006], segments=6)
    return whites, pupils


def brows(part, H, spacing, z, length=0.2, lift=0.03, r=0.03, out=0.025):
    """Two brows, each a short arched tube (lift raises the inner end)."""
    for s in (-1, 1):
        pts = [H.surface(s * (spacing + length * t), z + lift * (0.5 - t) * 2 + 0.03 * (1 - (2 * t) ** 2), out)[0]
               for t in (-0.5, -0.17, 0.17, 0.5)]
        part.tube(pts, [r * 0.8, r, r, r * 0.5], segments=6)


def mouth(m, H, z, width=0.11, smile=0.04, color=(118, 46, 46), r=0.022):
    part = m.part("Mouth", color, bone="Head")
    pts = [H.surface(width * t, z + smile * t * t, 0.0)[0] for t in (-1, -0.5, 0, 0.5, 1)]
    part.tube(pts, [r * 0.6, r, r * 1.1, r, r * 0.6], segments=6)
    return part


def hand(part, wrist, s, k=1.0):
    """A relaxed hanging hand: palm facing the leg, fingers slightly curled, thumb forward."""
    W = V(wrist)
    part.ball((0.085 * k, 0.125 * k, 0.15 * k), W + V(0, 0.02, -0.14) * k, segments=8, rings=6)
    for i in range(4):
        y = (-0.07 + i * 0.048) * k
        ln = 1.0 - abs(i - 1.6) * 0.12
        base = W + V(-s * 0.012, y + 0.02, -0.25) * k
        mid = base + V(-s * 0.03, 0.005, -0.1 * ln) * k
        tip = mid + V(-s * 0.055, 0.0, -0.06 * ln) * k
        part.tube([base, mid, tip], [0.04 * k, 0.037 * k, 0.032 * k], segments=5)
        part.ball(0.032 * k, tip, segments=5, rings=3)
    tb, tm = W + V(-s * 0.035, 0.1, -0.1) * k, W + V(-s * 0.06, 0.16, -0.19) * k
    tt = W + V(-s * 0.085, 0.17, -0.26) * k
    part.tube([tb, tm, tt], [0.05 * k, 0.043 * k, 0.036 * k], segments=6)
    part.ball(0.036 * k, tt, segments=6, rings=3)


def boot(part, ankle, top, r=0.2, top_r=0.23, foot=(0.2, 0.36, 0.17), cuff=True):
    """A chunky boot: a shaft up to `top` (z) with a turned-down cuff, and a foot with a flat sole."""
    A = V(ankle)
    prof = [(r * 1.02, 0.0), (r * 0.95, 0.28), (r, 0.6), (top_r * 0.95, top - 0.2)]
    if cuff:
        prof += [(top_r * 1.12, top - 0.17), (top_r * 1.15, top), (top_r * 0.9, top + 0.02)]
    else:
        prof += [(top_r, top), (top_r * 0.85, top + 0.01)]
    part.lathe([(rr, t - 0.12) for rr, t in prof] + [(0.0, top - 0.1)], V(A.x, A.y - 0.02, 0.12), segments=10)
    vs = part.ball(foot, V(A.x, A.y + foot[1] * 0.42, foot[2] * 0.62), segments=10, rings=6)
    for v in vs:
        v.co.z = max(v.co.z, 0.045)
        if v.co.y > A.y + foot[1] * 0.5:  # a slightly raised toe
            v.co.z += (v.co.y - A.y - foot[1] * 0.5) * 0.1


def sole(part, ankle, foot=(0.2, 0.36, 0.17)):
    """A dark sole and heel under a boot() foot."""
    A = V(ankle)
    for size, y, z in (((foot[0] * 0.98, foot[1] * 1.0, 0.06), foot[1] * 0.42, 0.05),
                       ((foot[0] * 0.85, foot[1] * 0.36, 0.08), -foot[1] * 0.3, 0.07)):
        vs = part.ball(size, V(A.x, A.y + y, z), segments=10, rings=4)
        for v in vs:
            v.co.z = max(v.co.z, 0.0)


def band(part, z0, z1, rx, ry_front, ry_back=None, n=24, power=2.2, y=0.0):
    """A belt-like band round the body."""
    return part.loft([ellipse_ring(z0, rx, ry_front, ry_back, n=n, power=power, y=y),
                      ellipse_ring(z1, rx, ry_front, ry_back, n=n, power=power, y=y)])


def captain_brann():
    m = G.Model("CaptainBrann", "Npc", rig="Biped", hip=2.6)
    skin = (240, 190, 150)
    hair_c = (168, 92, 50)
    blue = (46, 90, 190)
    cape_c = (32, 60, 136)
    trousers = (66, 68, 88)
    mail = (150, 156, 170)
    J = dict(hips=(0, 0, 2.6), torso=(0, 0, 3.02), neck=(0, 0.02, 4.34), shoulder=(0.98, 0, 4.1),
             elbow=(1.1, -0.06, 3.28), wrist=(1.15, 0.02, 2.6), leg=(0.4, 0, 2.5), knee=(0.44, 0.05, 1.42),
             ankle=(0.45, 0, 0.42), cape=(0, -0.45, 4.22))
    biped_bones(m, J)

    # Head: a broad friendly face, big nose, handlebar moustache, short spiky hair.
    H = Head((0, 0.06, 4.96), (0.5, 0.47, 0.56), jaw=0.16, chin=0.05)
    build_head(m, H, skin, J["neck"], nose=(0.07, 0.085, 0.07), nose_z=-0.12, neck_r=0.19)
    build_eyes(m, H, spacing=0.19, z=0.0, size=(0.085, 0.105))
    mouth(m, H, -0.33, width=0.1, smile=0.05)
    # Short hair: one smooth closed cap over the top, back and sides of the skull (it dips in front of the ears
    # into sideburns), with a quiff of chunky swept locks growing out of it at the front.
    hair = m.part("Hair", hair_c, bone="Head", subdiv=1)
    hair_cap(hair, H, [(0, 30), (30, 27), (55, 14), (68, -4), (76, -16), (84, 2), (92, 12), (104, 10),
                       (122, -30), (180, -42)], ridges=5, ridge_depth=0.045, segments=18, rings=11)
    # The quiff: chunky locks rooted in the cap's front-top that rise above the crown and sweep back.
    flat = [(math.cos(TAU * i / 6) * 1.35, math.sin(TAU * i / 6) * 0.55) for i in range(6)]
    for dx, h, r in ((-0.27, 0.46, 0.15), (-0.14, 0.55, 0.17), (0.0, 0.6, 0.18), (0.14, 0.55, 0.17),
                     (0.27, 0.46, 0.15)):
        p = H.c + V(dx, 0.12, 0.34)  # rooted inside the cap, behind the hairline
        lean = dx * 0.9
        path = [p, p + V(lean * 0.3, 0.15, h * 0.42), p + V(lean * 0.6, 0.04, h * 0.8),
                p + V(lean, -0.2, h * 0.95)]
        t0 = (path[1] - path[0]).normalized()
        hair.tube(path, [r, r * 0.85, r * 0.5, 0.0], profile=flat, up=(0, -t0.z, t0.y))
    brow_part = m.part("Brows", hair_c, bone="Head")
    brows(brow_part, H, 0.19, 0.17, length=0.22, lift=0.012, r=0.042)
    # Moustache and mutton-chop sideburns as one tube per side: under the nose, along the lip, round the mouth
    # corner and up the cheek, ending under the hair cap in front of the ear.
    tash = m.part("Moustache", hair_c, bone="Head")
    for s in (-1, 1):
        path = [(0.0, -0.205, 0.035), (0.1, -0.22, 0.045), (0.2, -0.255, 0.04), (0.29, -0.27, 0.035),
                (0.37, -0.22, 0.03), (0.43, -0.11, 0.03), (0.47, 0.03, 0.025)]
        pts = [H.surface(s * dx, dz, out)[0] for dx, dz, out in path]
        tash.tube(pts, [0.05, 0.085, 0.08, 0.07, 0.08, 0.07, 0.05], segments=8)
        if s < 0:
            tash.ball(0.055, pts[0], segments=8, rings=5)

    # Torso: a steel breastplate under a blue tabard with gold trim and a crest.
    breast = m.part("Breastplate", "Steel", "Metal", bone="Torso", sharp=55)
    tor = [(2.9, 0.6, 0.44, 0.38), (3.3, 0.68, 0.52, 0.42), (3.7, 0.78, 0.58, 0.47), (4.02, 0.8, 0.52, 0.46),
           (4.22, 0.66, 0.42, 0.4), (4.36, 0.34, 0.28, 0.28)]
    breast.loft([ellipse_ring(z, rx, f, b, n=20, power=2.2) for z, rx, f, b in tor])
    breast.lathe([(0.36, 0.0), (0.37, 0.08), (0.33, 0.2), (0.3, 0.22)], (0, 0.02, 4.22), segments=16)  # gorget

    tabard = m.part("Tabard", blue, "Fabric", bone="Torso")
    gold_t = m.part("TorsoGold", "Gold", "Metal", bone="Torso", sharp=40)
    front = [(z, 0, 0, rx + 0.05, f + 0.05) for z, rx, f, b in tor[:5]]
    back = [(z, 0, 0, rx + 0.05, b + 0.05) for z, rx, f, b in tor[:5]]
    sheet(tabard, front, 54, 126, n=8, thick=0.05, power=2.2)
    sheet(tabard, back, 234, 306, n=6, thick=0.05, power=2.2)
    for a in (54, 126):  # gold edging down the front panel (the back one is under the cape)
        pts = sheet_edge(front, a, power=2.2, out=0.005)
        for p0, p1 in zip(pts, pts[1:]):
            stroke(gold_t, p0, p1, V(p0.x, p0.y, 0), 0.07, 0.07)
    # Crest: a gold shield with a steel star on the chest.
    crest_m = G.place((0, 0.655, 3.62), (-8, 0, 0))
    shield = [(-0.22, 0.24), (0.22, 0.24), (0.22, 0.0), (0.14, -0.18), (0.0, -0.28), (-0.14, -0.18), (-0.22, 0.0)]
    gold_t.plate(shield, 0.04, at=crest_m @ V(0, 0, 0), r=(-8, 0, 0))
    star = []
    for k in range(10):
        a = math.pi / 2 + TAU * k / 10
        rr = 0.13 if k % 2 == 0 else 0.055
        star.append((math.cos(a) * rr, math.sin(a) * rr))
    for k in range(10):
        breast.plate([(0, 0), star[k], star[(k + 1) % 10]], 0.03, at=crest_m @ V(0, 0.025, 0.01), r=(-8, 0, 0))
    # Cape clasps and a chain across the chest.
    for s in (-1, 1):
        cp = V(s * 0.5, 0.49, 4.07)
        gold_t.lathe([(0.0, 0.0), (0.1, 0.0), (0.11, 0.4), (0.07, 0.9), (0.0, 1.0)], cp,
                     cp + V(s * 0.45, 0.8, 0.3).normalized() * 0.08, segments=9)
    gold_t.tube([V(-0.47, 0.52, 4.04), V(-0.25, 0.62, 3.95), V(0, 0.655, 3.91), V(0.25, 0.62, 3.95),
                 V(0.47, 0.52, 4.04)], 0.025, segments=6)

    # Cape: short, with folds and a gold hem.
    cape = m.part("Cape", cape_c, "Fabric", bone="Cape")

    def folds(a, t):
        return 0.045 * math.sin(a * 11) * t

    cape_lv = [(4.34, 0, 0.0, 0.6, 0.42), (4.1, 0, 0, 0.8, 0.58), (3.6, 0, 0, 0.88, 0.62, folds),
               (2.95, 0, 0, 0.95, 0.68, folds), (2.5, 0, 0, 0.98, 0.72, folds)]
    sheet(cape, cape_lv, 214, 326, n=16, thick=0.05)
    cape_gold = m.part("CapeTrim", "Gold", "Metal", bone="Cape")

    def hem_wob(a, t):
        return folds(a, 1.0) + 0.012

    sheet(cape_gold, [(2.6, 0, 0, 0.98, 0.72, hem_wob), (2.47, 0, 0, 0.98, 0.72, hem_wob)], 213, 327, n=16,
          thick=0.08)

    # Hips: trousers, a belt with a buckle, tabard flaps with gold hems, steel tassets and the sword.
    pelvis = m.part("Pelvis", trousers, "Fabric", bone="Hips")
    pelvis.loft([ellipse_ring(z, rx, ry, n=16) for z, rx, ry in
                 ((2.12, 0.42, 0.3), (2.3, 0.56, 0.38), (2.6, 0.6, 0.42), (3.0, 0.57, 0.4))])
    belt = m.part("Belt", "DarkLeather", "Leather", bone="Hips", sharp=50)
    band(belt, 2.82, 3.02, 0.68, 0.53, 0.47)
    hips_gold = m.part("HipsGold", "Gold", "Metal", bone="Hips", sharp=40)
    bk = V(0, 0.545, 2.92)
    for p0, p1 in (((-0.11, 0.1), (0.11, 0.1)), ((-0.11, -0.1), (0.11, -0.1)), ((-0.1, -0.11), (-0.1, 0.11)),
                   ((0.1, -0.11), (0.1, 0.11))):
        stroke(hips_gold, bk + V(p0[0], 0, p0[1]), bk + V(p1[0], 0, p1[1]), V(0, 1, 0), 0.045, 0.05)
    stroke(hips_gold, bk + V(-0.02, 0.02, 0), bk + V(0.06, 0.02, 0), V(0, 1, 0), 0.03, 0.04)

    flaps = m.part("TabardSkirt", blue, "Fabric", bone="Hips")

    def flap_wob(a, t):
        return 0.02 * math.sin(a * 14) * t

    f_lv = [(2.92, 0, 0, 0.66, 0.5), (2.5, 0, 0.02, 0.66, 0.56, flap_wob), (1.9, 0, 0.05, 0.66, 0.6, flap_wob),
            (1.58, 0, 0.06, 0.66, 0.61, flap_wob)]
    b_lv = [(z, cx, -cy, rx, ry - 0.06) + tuple(rest) for z, cx, cy, rx, ry, *rest in f_lv]
    sheet(flaps, f_lv, 60, 120, n=10, thick=0.045)
    sheet(flaps, b_lv, 240, 300, n=10, thick=0.045)
    for lv, (a0, a1) in ((f_lv, (60, 120)), (b_lv, (240, 300))):
        z0, cx, cy, rx, ry, wob = lv[-1]
        sheet(hips_gold, [(z0 + 0.1, cx, cy, rx + 0.012, ry + 0.012, wob), (z0 - 0.015, cx, cy, rx + 0.012,
                                                                             ry + 0.012, wob)],
              a0 - 0.5, a1 + 0.5, n=6, thick=0.075)

    tassets = m.part("Tassets", "Steel", "Metal", bone="Hips", sharp=55)
    for a0, a1 in ((-42, 42), (138, 222)):
        sheet(tassets, [(2.98, 0, 0, 0.71, 0.53), (2.6, 0, 0, 0.75, 0.57)], a0, a1, n=6, thick=0.05)
        sheet(tassets, [(2.66, 0, 0, 0.74, 0.56), (2.3, 0, 0, 0.79, 0.6)], a0 + 4, a1 - 4, n=6, thick=0.05)
        sheet(hips_gold, [(2.36, 0, 0, 0.8, 0.61), (2.28, 0, 0, 0.8, 0.61)], a0 + 3, a1 - 3, n=6, thick=0.07)
        for a in (a0 + 14, a1 - 14):
            x, y = arc_point(math.radians(a), 0.75, 0.57)
            hips_gold.gem(0.04, V(x, y, 2.9), r=frame(V(x, y, 0), V(0, 0, 1)), facets=5, height=0.7)

    # The sword in its scabbard on the left hip, hilt forward.
    top, bottom = V(-0.8, 0.22, 2.8), V(-0.92, -0.5, 1.28)
    axis = (top - bottom).normalized()
    across = axis.cross(V(1, 0, 0)).normalized()
    belt.tube([bottom, bottom.lerp(top, 0.5), top], [0.075, 0.095, 0.1], segments=8,
              profile=[(math.cos(TAU * i / 8), math.sin(TAU * i / 8) * 0.55) for i in range(8)], up=(1, 0, 0))
    hips_gold.cylinder(0.1, 0.11, top - axis * 0.18, top, segments=8)
    hips_gold.horn(bottom + axis * 0.15, -axis, 0.22, 0.08, segments=8, steps=3)  # chape
    hips_gold.box((0.08, 0.6, 0.09), top + axis * 0.04, r=frame(axis, across), bevel=0.025, segments=1)
    for s in (-1, 1):
        hips_gold.ball(0.055, top + axis * 0.04 + across * 0.3 * s, segments=6, rings=4)
    flaps.cylinder(0.055, 0.06, top + axis * 0.08, top + axis * 0.5, segments=8)  # blue-wrapped grip
    hips_gold.ball(0.08, top + axis * 0.56, segments=8, rings=5)  # pommel
    for s in (-1, 1):  # straps from the belt to the scabbard
        p = V(-0.72, 0.15 + 0.22 * s - 0.1, 2.86)
        belt.box((0.05, 0.08, 0.32), p + V(-0.02, 0, -0.12), r=(0, -10, 0), bevel=0.01, segments=1)

    # Legs: trousers, steel knee cops and greaves, chunky leather boots with dark soles.
    for s in (-1, 1):
        n = sname(s)
        leg, knee, ankle = side(J["leg"], s), side(J["knee"], s), side(J["ankle"], s)
        thigh = m.part(f"{n}Leg", trousers, "Fabric", bone=f"{n}Leg")
        thigh.limb(leg, knee, 0.32, 0.24, segments=8)
        bt = m.part(f"{n}Boot", "Leather", "Leather", bone=f"{n}Shin")
        bt.cylinder(0.2, 0.18, knee + V(0, 0, -0.08), ankle + V(0, 0, 0.3), segments=10, caps=False)
        boot(bt, ankle, 1.12, r=0.2, top_r=0.22, foot=(0.2, 0.37, 0.17), cuff=False)
        so = m.part(f"{n}Sole", "DarkLeather", "Leather", bone=f"{n}Shin", sharp=40)
        sole(so, ankle, foot=(0.2, 0.37, 0.17))
        gr = m.part(f"{n}Greave", "Steel", "Metal", bone=f"{n}Shin", sharp=55)
        kc = knee + V(0, 0.16, 0.0)
        gr.ball((0.17, 0.11, 0.17), kc, segments=8, rings=5)
        gr.ball((0.1, 0.06, 0.1), kc + V(0, 0.08, 0), segments=8, rings=4)
        sheet(gr, [(1.25, knee.x, 0.02, 0.24, 0.25), (0.75, ankle.x, 0.02, 0.23, 0.25)], 35, 145, n=8, thick=0.05)

    # Arms: mail sleeves, layered steel pauldrons, vambraces with elbow cops, leather gloves.
    for s in (-1, 1):
        n = sname(s)
        sh, el, wr = side(J["shoulder"], s), side(J["elbow"], s), side(J["wrist"], s)
        up = m.part(f"{n}Sleeve", mail, "Metal", bone=f"{n}Arm")
        up.limb(sh, el, 0.22, 0.18, segments=8)
        # Pauldron: a domed shoulder plate over a smaller lame, gold-rimmed, tilted out over the shoulder.
        pa = m.part(f"{n}Pauldron", "Steel", "Metal", bone=f"{n}Arm", sharp=60)
        pg = m.part(f"{n}PauldronTrim", "Gold", "Metal", bone=f"{n}Arm")
        dome = [(0.0, 0.3), (0.2, 0.27), (0.31, 0.17), (0.37, 0.04), (0.38, -0.02), (0.33, -0.02), (0.3, 0.1),
                (0.19, 0.2), (0.0, 0.23)]
        up_dir = V(s * 0.55, 0, 1).normalized()
        F = frame(up_dir, V(0, 1, 0))
        for off, sc in ((V(s * 0.16, 0, -0.2), 0.8), (V(s * 0.06, 0, 0.02), 1.0)):
            base = sh + off
            # With an end point given, lathe heights are fractions of the axis, so use a 1-stud axis.
            pa.lathe([(r_ * sc, t * sc) for r_, t in dome], base, base + up_dir, segments=12)
            pg.torus(0.375 * sc, 0.035, base, r=F, segments=12, sides=4)
        for b in (-50, 0, 50):
            b = math.radians(b)
            p = sh + V(s * 0.06, 0, 0.02) + rot3(F, (s * math.cos(b) * 0.27, math.sin(b) * 0.27, 0.19))
            pg.gem(0.045, p, r=frame(rot3(F, (s * math.cos(b), math.sin(b), 1.6)), V(0, 0, 1)), facets=5, height=0.7)
        va = m.part(f"{n}Vambrace", "Steel", "Metal", bone=f"{n}Forearm", sharp=60)
        axis = (wr - el).normalized()
        va.lathe([(0.17, 0.0), (0.175, 0.3), (0.19, 0.62), (0.225, 0.88), (0.25, 0.97), (0.245, 1.0),
                  (0.2, 1.0)], el + axis * 0.12, wr + axis * 0.02, segments=10)
        va.ball((0.15, 0.13, 0.15), el + V(0, -0.1, 0), segments=10, rings=6)  # elbow cop
        va.horn(el + V(0, -0.2, 0), V(0, -1, -0.3), 0.14, 0.06, segments=6, steps=2)
        gl = m.part(f"{n}Glove", (148, 96, 58), "Leather", bone=f"{n}Forearm")
        gl.cylinder(0.2, 0.17, wr - axis * 0.12, wr + axis * 0.06, segments=12)
        hand(gl, wr + axis * 0.04, s, k=1.35)
    return m


def surface_disc(part, p, n, r, th=0.012, segments=8):
    """A thin flat disc lying on a surface (polka dots, buttons)."""
    p, n = V(p), V(n).normalized()
    return part.cylinder(r, r, p - n * th, p + n * th, segments=segments)


def mira():
    m = G.Model("Mira", "Npc", rig="Biped", hip=2.45)
    skin = (246, 200, 165)
    hair_c = (104, 56, 36)
    scarf_c = (234, 158, 52)
    cream = (252, 243, 228)
    red = (186, 66, 52)
    apron_c = (234, 214, 172)
    leather = (146, 90, 52)
    J = dict(hips=(0, 0, 2.45), torso=(0, 0, 2.85), neck=(0, 0.02, 4.06), shoulder=(0.74, 0, 3.86),
             elbow=(0.86, -0.05, 3.12), wrist=(0.92, 0.03, 2.47), leg=(0.3, 0, 2.36), knee=(0.33, 0.04, 1.32),
             ankle=(0.34, 0, 0.38))
    biped_bones(m, J)

    # Head: big friendly eyes with lashes, rosy cheeks, a headscarf with polka dots and a braid.
    H = Head((0, 0.06, 4.68), (0.49, 0.46, 0.53), jaw=0.26, chin=0.03)
    build_head(m, H, skin, J["neck"], nose=(0.05, 0.055, 0.045), nose_z=-0.13, neck_r=0.14, ears=False)
    build_eyes(m, H, spacing=0.185, z=-0.03, size=(0.1, 0.13), lashes=True)
    mouth(m, H, -0.3, width=0.11, smile=0.06, color=(170, 62, 64))
    blush = m.part("Blush", (246, 150, 150), bone="Head")
    for s in (-1, 1):
        p, n = H.surface(s * 0.29, -0.17, 0.005)
        blush.ball((0.075, 0.045, 0.012), p, r=frame(n, V(0, 0, 1)), segments=10, rings=4)
    hair = m.part("Hair", hair_c, bone="Head", sharp=70)
    brows(hair, H, 0.19, 0.16, length=0.2, lift=0.02, r=0.024)
    for dx, d, ln in ((-0.24, (0.55, 0.2, -0.35), 0.34), (-0.08, (0.6, 0.25, -0.4), 0.32),
                      (0.1, (0.5, 0.3, -0.5), 0.28), (0.27, (0.15, 0.2, -1), 0.32)):
        p, n = H.surface(dx, 0.36, 0.02)
        lock = hair.horn(p, V(d), ln, 0.1, curve=(0, 0.05, -0.05), segments=6, steps=4)
        for v in lock:  # lay each lock flat against the forehead
            off = v.co - p
            v.co = p + off - n * off.dot(n) * 0.55
    # The braid, from behind her right ear over the shoulder, tied with a scarf-coloured ribbon.
    path = [V(0.36, -0.08, 4.5), V(0.45, 0.06, 4.2), V(0.45, 0.32, 3.92), V(0.42, 0.5, 3.62), V(0.38, 0.55, 3.38)]
    braid_pts = []
    for i in range(9):
        t = i / 8 * (len(path) - 1)
        k = min(int(t), len(path) - 2)
        braid_pts.append(path[k].lerp(path[k + 1], t - k))
    for i, p in enumerate(braid_pts):  # plaited lobes, tilted left and right in turn
        r = 0.12 - i * 0.005
        d = (braid_pts[min(i + 1, 8)] - braid_pts[max(i - 1, 0)]).normalized()
        hair.ball((r * 0.8, r * 0.7, r * 1.25), p + V(0.025 if i % 2 else -0.025, 0, 0),
                  r=frame(d, V(0, 1, 0)) @ G.rot(0, 28 if i % 2 else -28, 0), segments=8, rings=5)
    tip = braid_pts[-1]
    scarf_tie = tip + V(0, 0.02, -0.08)
    hair.horn(tip + V(0, 0.02, -0.1), (0, 0.15, -1), 0.26, 0.095, segments=6, steps=3)

    scarf = m.part("Scarf", scarf_c, "Fabric", bone="Head", sharp=70)
    sc_c = H.c + V(0, -0.03, 0.03)
    sc_r = (0.565, 0.54, 0.6)
    levels = [(-38, 84), (-18, 74), (2, 68), (20, 60), (34, 46), (46, 26), (58, -6), (72, -6), (90, -6)]
    cap(scarf, sc_c, sc_r, levels, n=18, thick=0.06)
    scarf.torus(0.08, 0.03, scarf_tie, segments=10, sides=4)  # ribbon round the end of the braid

    def scarf_pt(phi, a, out=0.0):
        ph, a = math.radians(phi), math.radians(a)
        return sc_c + V(math.cos(a) * (sc_r[0] + out) * math.cos(ph), math.sin(a) * (sc_r[1] + out) * math.cos(ph),
                        (sc_r[2] + out) * math.sin(ph))

    edge = [scarf_pt(phi, 90 + gap, -0.02) for phi, gap in levels[:6]]
    edge = edge + [scarf_pt(52, 90, -0.02)] + [scarf_pt(phi, 90 - gap, -0.02) for phi, gap in reversed(levels[:6])]
    scarf.tube(edge, 0.055, segments=6)  # rolled front hem
    knot = V(0, -0.5, 4.36)
    scarf.ball((0.15, 0.11, 0.12), knot, segments=10, rings=6)
    for s in (-1, 1):  # the knot's two tails
        scarf.tube([knot + V(s * 0.04, -0.02, -0.05), knot + V(s * 0.12, -0.08, -0.3),
                    knot + V(s * 0.16, -0.06, -0.58)], [0.07, 0.085, 0.07], segments=6,
                   profile=[(math.cos(TAU * i / 6), math.sin(TAU * i / 6) * 0.35) for i in range(6)], up=(0, 1, 0))
    dots = m.part("ScarfDots", cream, "Fabric", bone="Head")
    for phi, a in ((70, 150), (66, 30), (50, 210), (50, 330), (36, 270), (24, 180), (24, 0), (6, 225), (6, 315),
                   (80, 270), (60, 95)):
        p = scarf_pt(phi, a, 0.0)
        surface_disc(dots, p, p - sc_c, 0.06, th=0.01, segments=10)
    gold_h = m.part("Earrings", "Gold", "Metal", bone="Head")
    for s in (-1, 1):
        gold_h.torus(0.06, 0.016, H.c + V(s * 0.5, -0.04, -0.27), r=(0, 90, 0), segments=12, sides=4)

    # Torso: a cream blouse with a ruffled collar, a laced red bodice and the satchel strap.
    blouse = m.part("Blouse", cream, "Fabric", bone="Torso")
    tor = [(2.78, 0.47, 0.35, 0.31), (3.1, 0.5, 0.38, 0.33), (3.42, 0.58, 0.46, 0.36), (3.66, 0.62, 0.45, 0.38),
           (3.86, 0.56, 0.37, 0.35), (4.0, 0.3, 0.24, 0.24)]
    blouse.loft([ellipse_ring(z, rx, f, b, n=18, power=2.1) for z, rx, f, b in tor])
    blouse.loft([ellipse_ring(z, rx, rx * 0.85, n=20, wobble=lambda a, k=k: 1 + 0.07 * math.sin(a * 10))
                 for z, rx, k in ((3.92, 0.32, 0), (4.0, 0.34, 1), (4.06, 0.3, 2))])  # ruffled collar
    bodice = m.part("Bodice", red, "Fabric", bone="Torso", sharp=60)
    bod = [(z, rx + 0.035, f + 0.035, b + 0.035) for z, rx, f, b in tor[:3]] + [(3.5, 0.62, 0.5, 0.4)]
    bodice.loft([ellipse_ring(z, rx, f, b, n=18, power=2.2) for z, rx, f, b in bod])
    for k in range(4):  # criss-cross lacing up the front
        z0, z1 = 2.9 + k * 0.15, 3.05 + k * 0.15
        for s in (-1, 1):
            stroke(blouse, V(-0.08 * s, 0.41 + k * 0.025, z0), V(0.08 * s, 0.42 + k * 0.025, z1), V(0, 1, 0),
                   0.03, 0.03)
    strap = m.part("Strap", leather, "Leather", bone="Torso")
    path = [V(0.74, 0.12, 2.66), V(0.62, 0.3, 2.84), V(0.44, 0.4, 3.0), V(0.2, 0.49, 3.32), V(-0.12, 0.5, 3.62),
            V(-0.36, 0.34, 3.88), V(-0.44, 0.0, 4.0), V(-0.36, -0.32, 3.84), V(-0.05, -0.42, 3.45),
            V(0.4, -0.38, 2.98), V(0.6, -0.26, 2.8), V(0.74, -0.1, 2.66)]
    strap.tube(path, 0.07, profile=[(-1, -0.3), (1, -0.3), (1, 0.3), (-1, 0.3)], up=(0, 1, 0))

    # Hips: a full red skirt with folds, a tan apron with a red pocket, the bow at the back and the satchel.
    skirt = m.part("Skirt", red, "Fabric", bone="Hips")

    def sk_fold(a, t):
        return 0.045 * math.sin(a * 9) * t

    sk = [(2.98, 0.49, 0.36, 0.0), (2.7, 0.58, 0.44, 0.1), (2.2, 0.68, 0.54, 0.35), (1.5, 0.78, 0.64, 0.7),
          (0.72, 0.86, 0.73, 1.0), (0.6, 0.84, 0.71, 1.0)]
    skirt.loft([ellipse_ring(z, rx, ry, n=28, wobble=lambda a, t=t, rx=rx: 1 + sk_fold(a, t) / rx)
                for z, rx, ry, t in sk])
    apron = m.part("Apron", apron_c, "Fabric", bone="Hips")
    ap = [(2.95, 0, 0, 0.53, 0.4), (2.6, 0, 0, 0.62, 0.5), (2.0, 0, 0, 0.72, 0.6), (1.25, 0, 0, 0.82, 0.7)]
    ap = [(z, cx, cy, rx + 0.03, ry + 0.035, lambda a, t: 0.03 * math.sin(a * 9) * t) for z, cx, cy, rx, ry in ap]
    vs = sheet(apron, ap, 52, 128, n=16, thick=0.035)
    jag_edge(vs, V(0, 0, 0), 1.3, 0.05, 34)  # lace-scalloped hem
    band(apron, 2.86, 3.02, 0.53, 0.4, 0.36, n=20)
    for s in (-1, 1):  # the bow at the back
        loop = apron.torus(0.13, 0.04, V(s * 0.14, -0.42, 2.96), r=(90, 0, s * 20), segments=10, sides=4)
        apron.transform(loop, Matrix.Translation(V(s * 0.14, -0.42, 2.96)) @ Matrix.Diagonal((1.0, 1.0, 0.7, 1.0))
                        @ Matrix.Translation(-V(s * 0.14, -0.42, 2.96)))
        apron.tube([V(s * 0.04, -0.42, 2.92), V(s * 0.1, -0.46, 2.65), V(s * 0.12, -0.46, 2.4)],
                   [0.05, 0.06, 0.05], segments=5,
                   profile=[(math.cos(TAU * i / 5), math.sin(TAU * i / 5) * 0.4) for i in range(5)], up=(0, 1, 0))
    apron.ball((0.07, 0.06, 0.06), V(0, -0.42, 2.94), segments=8, rings=5)
    pocket_n = V(0.25, 1, 0).normalized()
    skirt.box((0.32, 0.03, 0.26), V(0.22, 0.68, 2.05), r=frame(V(0, 0.1, 1), pocket_n), bevel=0.02, segments=1)
    # Petticoat lace peeking under the hem.
    apron.loft([ellipse_ring(z, rx, ry, n=28, wobble=lambda a: 1 + 0.035 * abs(math.sin(a * 14)))
                for z, rx, ry in ((0.66, 0.82, 0.69), (0.5, 0.86, 0.73), (0.46, 0.8, 0.68))])

    sat = m.part("Satchel", leather, "Leather", bone="Hips", sharp=50)
    sc = V(0.7, 0.02, 2.48)
    sat.box((0.2, 0.52, 0.44), sc, r=(0, 8, 0), bevel=0.07)
    flap = m.part("SatchelFlap", G.shade(leather, 0.7), "Leather", bone="Hips", sharp=50)
    flap.box((0.06, 0.55, 0.28), sc + V(0.12, 0, 0.1), r=(0, 8, 0), bevel=0.03, segments=1)
    flap.box((0.21, 0.55, 0.06), sc + V(0.02, 0, 0.23), r=(0, 8, 0), bevel=0.02, segments=1)
    gold = m.part("HipsGold", "Gold", "Metal", bone="Hips", sharp=40)
    gold.box((0.04, 0.12, 0.1), sc + V(0.16, 0, -0.02), r=(0, 8, 0), bevel=0.015, segments=1)
    apron.lathe([(0.06, 0.0), (0.065, 0.1), (0.065, 0.32), (0.06, 0.34)], sc + V(-0.02, -0.15, 0.1),
                sc + V(-0.04, -0.2, 0.46), segments=8)  # a rolled scroll in the satchel

    # Legs: cream stockings and little brown shoes.
    for s in (-1, 1):
        n = sname(s)
        leg, knee, ankle = side(J["leg"], s), side(J["knee"], s), side(J["ankle"], s)
        thigh = m.part(f"{n}Leg", cream, "Fabric", bone=f"{n}Leg")
        thigh.cylinder(0.25, 0.19, leg, knee, segments=10, caps=False)
        shin = m.part(f"{n}Shin", cream, "Fabric", bone=f"{n}Shin")
        shin.limb(knee, ankle + V(0, 0, 0.2), 0.18, 0.14, segments=10)
        shoe = m.part(f"{n}Shoe", (96, 58, 40), "Leather", bone=f"{n}Shin")
        boot(shoe, ankle, 0.5, r=0.16, top_r=0.16, foot=(0.17, 0.3, 0.15), cuff=False)
        shoe.torus(0.165, 0.025, ankle + V(0, 0.0, 0.05), segments=12, sides=4)
        so = m.part(f"{n}Sole", "DarkLeather", "Leather", bone=f"{n}Shin")
        sole(so, ankle, foot=(0.17, 0.3, 0.15))

    # Arms: puffed cream sleeves rolled to the elbow, bare forearms, a gold bangle.
    for s in (-1, 1):
        n = sname(s)
        sh, el, wr = side(J["shoulder"], s), side(J["elbow"], s), side(J["wrist"], s)
        sl = m.part(f"{n}Sleeve", cream, "Fabric", bone=f"{n}Arm")
        sl.limb(sh, el, 0.2, 0.17, segments=10)
        sl.ball((0.25, 0.24, 0.23), sh + V(s * 0.03, 0, -0.06), segments=12, rings=7)
        axis = (wr - el).normalized()
        cuff = m.part(f"{n}Cuff", cream, "Fabric", bone=f"{n}Forearm")
        for k, rr in enumerate((0.19, 0.2)):
            cuff.torus(rr, 0.06, el + axis * (0.05 + k * 0.09), r=frame(axis, V(0, 1, 0)), segments=12, sides=5)
        fo = m.part(f"{n}Forearm", skin, bone=f"{n}Forearm")
        fo.limb(el, wr, 0.15, 0.115, segments=8)
        hand(fo, wr, s, k=1.15)
        if s < 0:
            bangle = m.part("Bangle", "Gold", "Metal", bone=f"{n}Forearm")
            bangle.torus(0.15, 0.025, wr - axis * 0.1, r=frame(axis, V(0, 1, 0)), segments=14, sides=4)
    return m


def scout_pell():
    m = G.Model("ScoutPell", "Npc", rig="Biped", hip=2.55)
    skin = (236, 186, 146)
    hair_c = (156, 104, 58)
    green = (66, 118, 70)
    shirt_c = (96, 110, 80)
    leather = (138, 88, 52)
    dleather = (74, 48, 32)
    brass = (210, 158, 72)
    trousers = (88, 70, 52)
    J = dict(hips=(0, 0, 2.55), torso=(0, 0, 2.95), neck=(0, 0.02, 4.22), shoulder=(0.82, 0, 3.98),
             elbow=(0.94, -0.05, 3.18), wrist=(0.99, 0.03, 2.5), leg=(0.34, 0, 2.45), knee=(0.37, 0.04, 1.38),
             ankle=(0.38, 0, 0.4), cape=(0, -0.42, 4.05))
    biped_bones(m, J)

    # Head: a sharp, confident face with freckles, a side-swept fringe and the green hood up.
    H = Head((0, 0.06, 4.82), (0.48, 0.46, 0.53), jaw=0.24, chin=0.05)
    build_head(m, H, skin, J["neck"], nose=(0.055, 0.075, 0.06), nose_z=-0.12, neck_r=0.16)
    build_eyes(m, H, spacing=0.18, z=-0.01, size=(0.09, 0.11))
    mth = m.part("Mouth", (122, 52, 48), bone="Head")  # a lopsided grin
    pts = [H.surface(dx, dz, 0.0)[0] for dx, dz in ((-0.1, -0.29), (-0.04, -0.305), (0.03, -0.3), (0.09, -0.27),
                                                    (0.12, -0.24))]
    mth.tube(pts, [0.012, 0.02, 0.022, 0.02, 0.01], segments=6)
    freckles = m.part("Freckles", G.shade(skin, 0.72), bone="Head")
    for s in (-1, 1):
        for dx, dz in ((0.2, -0.13), (0.26, -0.16), (0.23, -0.2), (0.3, -0.12)):
            p, n = H.surface(s * dx, dz, 0.0)
            surface_disc(freckles, p, n, 0.016, th=0.006, segments=5)
    hair = m.part("Hair", hair_c, bone="Head", sharp=70)
    brows(hair, H, 0.18, 0.15, length=0.2, lift=-0.015, r=0.03)
    for dx, d, ln, r in ((-0.26, (0.3, 0.25, -1), 0.3, 0.1), (-0.12, (0.8, 0.3, -0.6), 0.36, 0.11),
                         (0.04, (0.9, 0.3, -0.5), 0.34, 0.11), (0.2, (0.6, 0.2, -0.9), 0.3, 0.1)):
        p, n = H.surface(dx, 0.4, 0.04)
        lock = hair.horn(p, V(d), ln, r, curve=(0, 0.04, -0.04), segments=6, steps=4)
        for v in lock:
            off = v.co - p
            v.co = p + off - n * off.dot(n) * 0.5

    hood = m.part("Hood", green, "Fabric", bone="Head", sharp=70)
    hd_c = H.c + V(0, -0.07, 0.03)
    hd_r = (0.61, 0.62, 0.65)
    levels = [(-52, 74), (-32, 64), (-12, 58), (8, 54), (26, 48), (40, 38), (52, 22), (64, -6), (77, -6), (90, -6)]
    vs = cap(hood, hd_c, hd_r, levels, n=20, thick=0.07)

    def point_back(co):  # pull the back of the crown out into the hood's point, and flare the bottom
        u = max(0.0, -(co.y - hd_c.y) / hd_r[1])
        w = max(0.0, (co.z - hd_c.z) / hd_r[2])
        k = (u * w * 2.0) ** 2.2
        low = max(0.0, -(co.z - hd_c.z) / hd_r[2] - 0.3)
        d = V(co.x - hd_c.x, co.y - hd_c.y, 0)
        return V(0, -0.5 * k, -0.22 * k) + d * low * 0.5

    hood.bend(vs, point_back)

    def hood_pt(phi, a, out=0.0):
        ph, a = math.radians(phi), math.radians(a)
        return hd_c + V(math.cos(a) * (hd_r[0] + out) * math.cos(ph), math.sin(a) * (hd_r[1] + out) * math.cos(ph),
                        (hd_r[2] + out) * math.sin(ph))

    edge = [hood_pt(phi, 90 + gap, -0.03) for phi, gap in levels[:7]]
    edge = edge + [hood_pt(58, 90, -0.03)] + [hood_pt(phi, 90 - gap, -0.03) for phi, gap in reversed(levels[:7])]
    hood.tube(edge, 0.05, segments=6)  # rolled rim round the face

    # Torso: an olive shirt under a stitched leather jerkin, a green mantle, the bow and its strap.
    shirt = m.part("Shirt", shirt_c, "Fabric", bone="Torso")
    tor = [(2.82, 0.5, 0.36, 0.33), (3.15, 0.55, 0.41, 0.36), (3.5, 0.63, 0.46, 0.4), (3.82, 0.66, 0.42, 0.4),
           (4.02, 0.55, 0.34, 0.34), (4.16, 0.3, 0.24, 0.24)]
    shirt.loft([ellipse_ring(z, rx, f, b, n=18, power=2.1) for z, rx, f, b in tor])
    jerkin = m.part("Jerkin", leather, "Leather", bone="Torso", sharp=60)
    jk = [(z, rx + 0.035, f + 0.035, b + 0.035) for z, rx, f, b in tor[:4]]
    sheet(jerkin, [(z, 0, 0, rx, f) for z, rx, f, b in jk], 100, 440, n=22, thick=0.04, power=2.2)
    straps = m.part("Straps", dleather, "Leather", bone="Torso", sharp=60)
    for zc in (3.02, 3.36):  # dark leather bands across the jerkin
        t = (zc - 2.82) / 0.68
        rx, f = G.lerp(0.535, 0.665, t) + 0.012, G.lerp(0.395, 0.495, t) + 0.012
        sheet(straps, [(zc + 0.035, 0, 0, rx, f), (zc - 0.035, 0, 0, rx, f)], 100, 440, n=22, thick=0.05, power=2.2)
    # The bow strap, from the right shoulder down across the chest to the left hip.
    path = [V(0.36, -0.3, 4.12), V(0.42, 0.05, 4.1), V(0.3, 0.46, 3.78), V(-0.05, 0.53, 3.38),
            V(-0.42, 0.42, 2.98), V(-0.56, 0.1, 2.82)]
    straps.tube(path, 0.075, profile=[(-1, -0.35), (1, -0.35), (1, 0.35), (-1, 0.35)], up=(0, 1, 0))
    tbrass = m.part("TorsoBrass", brass, "Metal", bone="Torso", sharp=40)
    tbrass.box((0.13, 0.05, 0.13), V(0.14, 0.55, 3.6), r=(0, 40, 0), bevel=0.02, segments=1)
    for k in range(3):  # a few brass studs on the strap
        p = path[2].lerp(path[3], 0.5 + k * 0.3) if k < 2 else path[3].lerp(path[4], 0.5)
        tbrass.gem(0.035, p + V(0, 0.03, 0), r=(90, 0, 0), facets=5, height=0.6)

    mantle = m.part("Mantle", G.shade(green, 0.9), "Fabric", bone="Torso", sharp=70)

    def mantle_wob(a, t):
        return 0.03 * math.sin(a * 8) * t

    mv = sheet(mantle, [(4.26, 0, -0.02, 0.36, 0.31), (4.14, 0, -0.02, 0.85, 0.57, mantle_wob),
                        (3.86, 0, -0.02, 1.05, 0.68, mantle_wob), (3.6, 0, -0.02, 1.1, 0.73, mantle_wob)],
               108, 432, n=26, thick=0.05)
    shirt.lathe([(0.23, 0.0), (0.25, 0.08), (0.22, 0.17), (0.19, 0.18)], V(0, 0.0, 4.12), segments=14)  # collar
    jag_edge(mv, V(0, -0.02, 0), 3.66, 0.2, 11, phase=0.5)  # leaf-cut hem
    tbrass.lathe([(0.0, 0.0), (0.09, 0.0), (0.1, 0.4), (0.06, 1.0), (0.0, 1.0)], V(0.0, 0.36, 4.12),
                 V(0.0, 0.44, 4.14), segments=10)  # mantle clasp
    bow = m.part("Bow", (178, 126, 76), "Wood", bone="Torso", sharp=60)
    b_top, b_bot = V(0.62, -0.74, 4.5), V(-0.66, -0.74, 2.5)
    b_dir = (b_top - b_bot).normalized()
    b_mid = (b_top + b_bot) / 2
    out = V(0, -1, 0)
    bpts, brad = [], []
    for i in range(11):
        t = i / 10
        c = (t - 0.5) * 2
        p = b_bot.lerp(b_top, t) + out * (0.3 * (1 - c * c)) + out * (-0.08 * abs(c) ** 6)
        bpts.append(p)
        brad.append(0.06 if abs(c) < 0.15 else 0.045 * (1 - abs(c) * 0.45))
    bow.tube(bpts, brad, segments=6)
    for tip, d in ((b_top, b_dir), (b_bot, -b_dir)):  # recurved tips
        bow.horn(tip, d + out * 0.6, 0.18, 0.03, curve=out * 0.06, segments=5, steps=3)
    straps.cylinder(0.072, 0.072, b_mid + out * 0.3 - b_dir * 0.14, b_mid + out * 0.3 + b_dir * 0.14,
                    segments=8)  # grip wrap
    string = m.part("BowString", (236, 226, 200), "Fabric", bone="Torso")
    string.cylinder(0.012, 0.012, b_bot + out * 0.06 - b_dir * 0.08, b_top + out * 0.06 + b_dir * 0.08, segments=4)

    # Cape bone: the long green cloak with a ragged hem.
    cloak = m.part("Cloak", green, "Fabric", bone="Cape", sharp=70)

    def folds(a, t):
        return 0.05 * math.sin(a * 9) * t

    cv = sheet(cloak, [(4.08, 0, -0.04, 0.66, 0.46), (3.6, 0, -0.04, 0.84, 0.6, folds),
                       (2.8, 0, -0.06, 0.92, 0.7, folds), (2.0, 0, -0.08, 0.98, 0.76, folds),
                       (1.3, 0, -0.1, 1.02, 0.8, folds)], 200, 340, n=22, thick=0.05)
    jag_edge(cv, V(0, 0, 0), 1.45, 0.18, 11)

    # Hips: trousers, a belt with a pouch, leather tabs, and the brass spyglass on the right hip.
    pelvis = m.part("Pelvis", trousers, "Fabric", bone="Hips")
    pelvis.loft([ellipse_ring(z, rx, ry, n=16) for z, rx, ry in
                 ((2.12, 0.38, 0.28), (2.3, 0.5, 0.36), (2.6, 0.54, 0.4), (3.0, 0.52, 0.38))])
    belt = m.part("Belt", dleather, "Leather", bone="Hips", sharp=60)
    band(belt, 2.82, 2.98, 0.58, 0.43, 0.4, n=20)
    skirt = m.part("JerkinSkirt", leather, "Leather", bone="Hips", sharp=60)
    for a0 in (-30, 30, 75, 120, 165, 210, 255, 300):
        sheet(skirt, [(2.86, 0, 0, 0.6, 0.45), (2.3, 0, 0, 0.67, 0.52)], a0 - 20, a0 + 20, n=4, thick=0.04)
    hbrass = m.part("HipsBrass", brass, "Metal", bone="Hips", sharp=40)
    hbrass.box((0.15, 0.05, 0.13), V(0, 0.45, 2.9), bevel=0.02, segments=1)
    belt.box((0.24, 0.16, 0.24), V(-0.5, 0.32, 2.72), r=(0, 0, -35), bevel=0.04, segments=1)  # pouch
    skirt.box((0.26, 0.05, 0.12), V(-0.44, 0.42, 2.82), r=(-10, 0, -35), bevel=0.02, segments=1)  # pouch flap
    sg_top = V(0.66, 0.2, 2.78)
    sg_dir = V(0.12, 0.3, -1).normalized()
    for k, (r0, r1, ln) in enumerate(((0.075, 0.075, 0.26), (0.065, 0.065, 0.22), (0.055, 0.055, 0.2))):
        a = sg_top + sg_dir * (k * 0.22)
        hbrass.cylinder(r0, r1, a, a + sg_dir * ln, segments=10)
        hbrass.torus(r0 + 0.012, 0.014, a + sg_dir * 0.02, r=frame(sg_dir, V(0, 1, 0)), segments=10, sides=4)
    hbrass.lathe([(0.075, 0.0), (0.1, 0.4), (0.1, 1.0), (0.06, 1.0)], sg_top - sg_dir * 0.12, sg_top,
                 segments=10)  # eyepiece hood
    belt.cylinder(0.085, 0.085, sg_top + sg_dir * 0.05, sg_top + sg_dir * 0.16, segments=10)  # leather wrap
    belt.box((0.04, 0.06, 0.2), V(0.62, 0.17, 2.86), bevel=0.01, segments=1)  # loop to the belt

    # Legs: trousers into tall dark boots with turned-down cuffs and buckled straps.
    for s in (-1, 1):
        n = sname(s)
        leg, knee, ankle = side(J["leg"], s), side(J["knee"], s), side(J["ankle"], s)
        thigh = m.part(f"{n}Leg", trousers, "Fabric", bone=f"{n}Leg")
        thigh.limb(leg, knee, 0.29, 0.21, segments=10)
        bt = m.part(f"{n}Boot", dleather, "Leather", bone=f"{n}Shin")
        bt.cylinder(0.19, 0.17, knee + V(0, 0, -0.06), ankle + V(0, 0, 0.3), segments=10, caps=False)
        boot(bt, ankle, 1.22, r=0.19, top_r=0.215, foot=(0.19, 0.35, 0.16), cuff=False)
        sole(bt, ankle, foot=(0.19, 0.35, 0.16))
        cf = m.part(f"{n}BootCuff", leather, "Leather", bone=f"{n}Shin", sharp=60)
        cf.lathe([(0.235, 0.0), (0.255, 0.05), (0.26, 0.2), (0.23, 0.22)], V(ankle.x, ankle.y, 1.08),
                 segments=12)
        cf.torus(0.2, 0.03, V(ankle.x, ankle.y, 0.62), segments=12, sides=4)  # buckled strap
        cf.box((0.07, 0.03, 0.08), V(ankle.x + s * 0.17, ankle.y + 0.1, 0.62), r=(0, 0, s * 30), bevel=0.01,
               segments=1)

    # Arms: shirt sleeves, laced leather bracers, dark gloves.
    for s in (-1, 1):
        n = sname(s)
        sh, el, wr = side(J["shoulder"], s), side(J["elbow"], s), side(J["wrist"], s)
        sl = m.part(f"{n}Sleeve", shirt_c, "Fabric", bone=f"{n}Arm")
        sl.limb(sh + V(-s * 0.04, 0, -0.1), el, 0.19, 0.17, segments=10)  # tucked under the mantle
        axis = (wr - el).normalized()
        br = m.part(f"{n}Bracer", leather, "Leather", bone=f"{n}Forearm", sharp=60)
        br.cylinder(0.16, 0.14, el, wr, segments=10, caps=False)
        br.lathe([(0.17, 0.0), (0.18, 0.1), (0.175, 0.85), (0.19, 0.95), (0.16, 1.0)], el + axis * 0.18,
                 wr - axis * 0.02, segments=12)
        gl = m.part(f"{n}Glove", dleather, "Leather", bone=f"{n}Forearm")
        F = frame(axis, V(0, 1, 0))
        for k in range(3):  # laces up the outside of the bracer
            c = el + axis * (0.32 + k * 0.12)
            p0 = c + rot3(F, (s * 0.16, -0.06, 0))
            p1 = c + rot3(F, (s * 0.16, 0.06, 0.06))
            stroke(gl, p0, p1, rot3(F, (s, 0, 0)), 0.025, 0.03)
        hand(gl, wr, s, k=1.2)
    return m


MODELS = [
    ("Waystone", waystone),
    ("FloorGate", floor_gate),
    ("LootCoin", loot_coin),
    ("LootPotion", loot_potion),
    ("LootBag", loot_bag),
    ("CaptainBrann", captain_brann),
    ("Mira", mira),
    ("ScoutPell", scout_pell),
]

models = [fn() for name, fn in MODELS if G.wanted(name)]
G.save_batch("Props", models, "Props")

if "--stats" in G.args:  # per-part triangle counts, for keeping inside the budgets
    for mdl in models:
        for p in mdl.parts:
            print(f"[stats] {mdl.name}.{p.name}: {sum(len(f.vertices) - 2 for f in p.object.data.polygons)}")
