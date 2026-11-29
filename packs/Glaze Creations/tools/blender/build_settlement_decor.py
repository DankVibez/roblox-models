"""Settlement decor: fences, walls, wells, carts, clutter, market stalls, lamp posts, seats, signs, farm and garden
pieces, a knight statue, a banner pole and a gazebo (AGENTS.md > Models). They dress the villages, towns and the royal
capital so the streets and yards feel lived in.

  blender --background --factory-startup --python tools/blender/build_settlement_decor.py -- [--preview <folder>] [--only A,B]

Writes art/Buildings/SettlementDecor.blend, art/Buildings/SettlementDecor.fbx and
src/server/Modules/AssetManifests/SettlementDecor.luau. Every model is Kind "Decor" (ServerStorage.Assets.Decor) with
meta Role (Fence, Well, Cart, Clutter, Stall, Lamp, Seat, Sign, Farm, Garden, Statue, Banner) and Tier (Village, Town,
City or Any).

Conventions: origin = the centre of the footprint at ground level, the front faces +Y. Fences and walls are 8-stud
sections centred on the origin that tile end to end along X (their end posts sit exactly on x = -4 and x = +4 and are
identical, so neighbouring sections share them). Meshes never collide: solid pieces get collider boxes.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402
from mathutils import Matrix  # noqa: E402

import bmesh  # noqa: E402

G.reset()

TAU = 2 * math.pi
# Neighbouring blocks keep this hairline gap: glazelib welds vertices that touch.
GAP = 0.012

# Palette
WOOD = (156, 112, 72)
TIMBER = (92, 62, 40)
STONE = (150, 144, 132)
WHITE = (238, 236, 228)
IRON = (50, 52, 60)
GOLD = (236, 182, 58)
MARBLE = (236, 234, 228)
RED = (190, 60, 50)
BLUE = (60, 100, 170)
GREEN = (70, 140, 80)
CREAM = (240, 230, 210)
HAY = (214, 180, 96)
HEDGE = (70, 120, 60)
ROYAL = (40, 64, 140)
ROPE = (200, 170, 118)
BURLAP = (184, 152, 106)
SOIL = (92, 66, 48)
GRASS = (104, 150, 66)
WATER = (64, 130, 180)
LAMP = (255, 196, 110)
ENDGRAIN = (210, 170, 118)
STEEL = (150, 156, 168)


def decor(name, role, tier):
    return G.Model(name, "Decor", meta={"Role": role, "Tier": tier})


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


def beam(part, p0, p1, w, d, up=(0, 0, 1), bevel=0.04, segments=1):
    """A bevelled bar from p0 to p1, w wide across it and d deep along `up` (rails, posts, battens, planks)."""
    p0, p1 = V(p0), V(p1)
    return part.box((w, d, (p1 - p0).length), (p0 + p1) / 2, r=frame(p1 - p0, up), bevel=bevel, segments=segments)


def crook(verts, deg, seed, jitter=0.0):
    """Tilts a finished shape a little about its middle, plus a tiny wobble: gently crooked, hand-made wood."""
    if not verts:
        return verts
    rng = random.Random(seed)
    c = sum((v.co for v in verts), V()) / len(verts)
    R = G.rot(rng.uniform(-deg, deg), rng.uniform(-deg, deg), rng.uniform(-deg, deg)).to_3x3()
    for v in verts:
        v.co = c + R @ (v.co - c)
        if jitter:
            v.co += V(rng.uniform(-jitter, jitter), rng.uniform(-jitter, jitter), rng.uniform(-jitter, jitter))
    return verts


def nail(part, at, normal, r=0.055):
    """A little square hand-forged nail or bolt head sticking out along `normal`."""
    n = V(normal).normalized()
    at = V(at)
    return part.cylinder(r * 1.2, r * 0.8, at - n * 0.03, at + n * 0.045, segments=4, roll=45)


def rock(part, at, size, seed=1, amount=0.18):
    """A low-poly fieldstone (size: a number or (x, y, z) radii)."""
    rng = random.Random(seed)
    sx, sy, sz = size if isinstance(size, (tuple, list)) else (size * 1.15, size, size * 0.7)
    vs = part.ico((sx, sy, sz), at, r=(rng.uniform(-8, 8), rng.uniform(-8, 8), rng.uniform(0, 360)), subdivisions=1)
    return part.jitter(vs, min(sx, sy, sz) * amount, seed=seed)


def tuft(part, at, h=0.7, n=5, seed=1, spread=0.35):
    """A clump of grass blades."""
    rng = random.Random(seed)
    at = V(at)
    out = []
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.5, 0.5)
        d = V(math.cos(a), math.sin(a), 0)
        hh = h * rng.uniform(0.6, 1.1)
        out += part.horn(at + d * rng.uniform(0.0, 0.1), d * spread * rng.uniform(0.6, 1.3) + V(0, 0, 1), hh,
                         0.05 + 0.04 * h, curve=d * hh * 0.3, segments=3, steps=3)
    return out


def hoop(part, centre, r_in, r_out, width, r=None, segments=16, phase=0.0, band=False):
    """A flat ring with a rectangular cross-section (barrel hoops, wheel rims, tyres, cornices). Its axis is local Z
    and r_in / r_out are corner radii, so a hoop with the same segments and phase hugs a lathe. band=True makes a
    cheaper three-sided section with a rounded-off outer face, for straps wrapped round something solid."""
    m = G.place(centre, r)
    rings = []
    for i in range(segments + 1):
        a = TAU * i / segments + phase
        d = V(math.cos(a), math.sin(a), 0)
        if band:
            rings.append([m @ (d * r_in - V(0, 0, width / 2)), m @ (d * r_out),
                          m @ (d * r_in + V(0, 0, width / 2))])
        else:
            rings.append([m @ (d * r_in - V(0, 0, width / 2)), m @ (d * r_out - V(0, 0, width / 2)),
                          m @ (d * r_out + V(0, 0, width / 2)), m @ (d * r_in + V(0, 0, width / 2))])
    return part.loft(rings, cap_start=False, cap_end=False)


def scroll(part, centre, u, v, radius, turns=1.1, start=0.0, r=0.05, n=11, shrink=0.8, up=None, segments=4):
    """A flat wrought-iron curl: a spiral in the plane of unit axes u and v, ending in a small ball."""
    c, u, v = V(centre), V(u), V(v)
    pts = []
    for i in range(n + 1):
        t = i / n
        a = start + TAU * turns * t
        rr = radius * (1 - shrink * t)
        pts.append(c + u * math.cos(a) * rr + v * math.sin(a) * rr)
    out = part.tube(pts, [r] * (n + 1), segments=segments, up=up or u.cross(v))
    out += part.ico(r * 1.5, pts[-1], subdivisions=1)
    return out


def wheel(rim, iron, centre, radius, width, spokes=8, side=1):
    """A spoked cart wheel turning about X: wooden rim, hub and spokes, iron tyre, axle cap and tyre bolts on the
    outer face (side = +1 or -1, which way is out)."""
    c = V(centre)
    R = G.rot(0, 90, 0)
    hoop(rim, c, radius - 0.32, radius - 0.07, width, r=R, segments=16)
    hoop(iron, c, radius - 0.09, radius, width + 0.05, r=R, segments=16)
    rim.lathe([(0.0, 0.0), (0.22, 0.0), (0.3, 0.3), (0.3, 0.7), (0.22, 1.0), (0.0, 1.0)],
              c - V(width * 1.1, 0, 0), c + V(width * 1.1, 0, 0), segments=8)
    iron.cylinder(0.14, 0.14, c - V(width * 1.3, 0, 0), c + V(width * 1.3, 0, 0), segments=8)
    for k in range(spokes):
        a = TAU * k / spokes + 0.2
        d = V(0, math.cos(a), math.sin(a))
        beam(rim, c + d * 0.25, c + d * (radius - 0.22), 0.15, width * 0.55, up=(1, 0, 0), bevel=0.0)
    for k in range(0, spokes, 2):  # bolts round the tyre
        a = TAU * (k + 0.5) / spokes + 0.2
        d = V(0, math.cos(a), math.sin(a))
        nail(iron, c + d * (radius - 0.05) + V(side * (width / 2 + 0.02), 0, 0), (side, 0, 0), r=0.045)


def barrel(staves, hoops, lid, base, axis=(0, 0, 1), height=2.8, radius=1.0, segments=12, roll=0.0,
           bands=(0.08, 0.2, 0.8, 0.92)):
    """A bellied barrel from `base` along `axis`: faceted staves, iron hoops and a recessed lid. Returns its ends."""
    a = V(base)
    ax = V(axis).normalized()
    b = a + ax * height

    def rad(t):
        return radius * (0.84 + 0.16 * math.sin(math.pi * t))

    re0, re1 = rad(0.0) * 0.88, rad(1.0) * 0.88
    prof = [(0.0, 0.04), (re0, 0.04), (re0, 0.0)]
    prof += [(rad(t), t) for t in (0.0, 0.12, 0.3, 0.5, 0.7, 0.88, 1.0)]
    prof += [(re1, 1.0), (re1, 0.96), (0.0, 0.96)]
    staves.lathe(prof, a, b, segments=segments, roll=roll)
    R = G.aim(ax, roll)
    for t in bands:
        rr = rad(t)
        hoop(hoops, a + ax * (t * height), rr - 0.03, rr + 0.05, 0.17, r=R, segments=segments, band=True)
    lid.cylinder(re1 * 0.93, re1 * 0.93, a + ax * (0.955 * height), a + ax * (0.975 * height), segments=segments,
                 roll=roll)
    return a, b


def crate(planks, battens, iron, base, size, yaw=0.0, braces=True, nails=True, lid=True):
    """A planked crate with corner posts, rims, optional diagonal braces and nails. base = centre of its bottom."""
    sx, sy, sz = size
    M = G.place(base, (0, 0, yaw))
    R = G.rot(0, 0, yaw)
    R3 = R.to_3x3()

    def P(x, y, z):
        return M @ V(x, y, z)

    b, t = 0.26, 0.12
    hx, hy = sx / 2, sy / 2
    planks.box((sx - 0.1, sy - 0.1, sz - 0.06), P(0, 0, sz / 2), r=R, bevel=0.03, segments=1)
    for cx in (-1, 1):
        for cy in (-1, 1):
            battens.box((b, b, sz), P(cx * (hx - b / 2 + 0.02), cy * (hy - b / 2 + 0.02), sz / 2), r=R, bevel=0.035, segments=1)
    for z in (b / 2, sz - b / 2):  # rims between the corner posts (plain: they are thin strips)
        for cy in (-1, 1):
            battens.box((sx - 2 * b + 0.04, t, b), P(0, cy * (hy - t / 2 + 0.02), z), r=R)
        for cx in (-1, 1):
            battens.box((t, sy - 2 * b + 0.04, b), P(cx * (hx - t / 2 + 0.02), 0, z), r=R)
    if braces:
        for cy in (-1, 1):
            y = cy * (hy - t / 2 + 0.02)
            beam(battens, P(-(hx - b * 0.9), y, b * 0.9), P(hx - b * 0.9, y, sz - b * 0.9), b * 0.85, t,
                 up=R3 @ V(0, cy, 0), bevel=0.0)
    if lid:  # two cross battens on the lid
        for k in (-1, 1):
            battens.box((t * 1.6, sy - 2 * b, 0.1), P(k * hx * 0.45, 0, sz + 0.02), r=R)
    if nails:
        for cy in (-1, 1):
            for cx in (-1, 1):
                for z in (b / 2, sz - b / 2):
                    nail(iron, P(cx * (hx - b * 0.55), cy * (hy + 0.03), z), R3 @ V(0, cy, 0), r=0.05)


def sack(cloth, rope, base, height=2.2, radius=0.85, tilt=(0.0, 0.0), yaw=0.0, seed=1, tied=True, n=12,
         squash=1.0):
    """A slumped grain sack from `base` (its bottom centre) up its own Z, tilted (x, y degrees) and turned by yaw:
    a fat saggy belly, creases, and a gathered neck tied with rope and a frilly tuft. tied=False leaves the mouth
    open with a rolled cuff. squash flattens it along its local X (for sacks lying down). Returns the transform."""
    rng = random.Random(seed)
    M = G.place(base, (tilt[0], tilt[1], yaw))
    if tied:
        levels = [(0.0, 0.0), (0.0, 0.62), (0.04, 0.95), (0.15, 1.05), (0.33, 1.03), (0.52, 0.95), (0.68, 0.8),
                  (0.79, 0.58), (0.86, 0.36), (0.9, 0.27), (0.94, 0.33), (0.99, 0.52), (1.04, 0.64), (1.02, 0.42),
                  (0.97, 0.0)]
    else:
        levels = [(-0.07, 0.0), (-0.05, 0.5), (0.0, 0.8), (0.07, 0.98), (0.22, 1.08), (0.42, 1.03), (0.6, 0.9),
                  (0.73, 0.8), (0.83, 0.84), (0.9, 0.98), (0.94, 0.95), (0.9, 0.8), (0.84, 0.0)]
    ph = [rng.uniform(0, TAU) for _ in range(4)]
    rings = []
    for i, (t, k) in enumerate(levels):
        ring = []
        frill = tied and t > 0.93 and k > 0.4
        for j in range(n):
            a = TAU * j / n
            if frill:
                w = 1 + 0.2 * math.sin(a * 7 + ph[3])
            else:
                w = 1 + 0.06 * math.sin(a * 3 + ph[0] + i * 0.9) + 0.035 * math.sin(a * 7 + ph[1] + i * 0.5)
            rr = radius * k * w
            lean = 0.06 * math.sin(math.pi * t) * height  # the belly slumps a little to one side
            ring.append(M @ V(math.cos(a) * rr * squash + lean * math.cos(ph[2]) * 0.3,
                              math.sin(a) * rr * 0.88 + lean * math.sin(ph[2]) * 0.3, t * height))
        rings.append(ring)
    cloth.loft(rings)
    if tied:
        rope.torus(radius * 0.3, 0.07, M @ V(0, 0, 0.9 * height), r=G.rot(tilt[0], tilt[1], yaw), segments=10,
                   sides=4)
        tip = M @ V(radius * 0.28, radius * 0.1, 0.9 * height)
        rope.tube([tip, tip + (M.to_3x3() @ V(0.18, 0.06, -0.2)), tip + (M.to_3x3() @ V(0.24, 0.1, -0.45))],
                  [0.055, 0.05, 0.045], segments=5)
    return M


def hay_pile(hay, straw, centre, rx, ry, h, seed=1, layers=(0.08, 0.3, 0.52, 0.72), straws=24):
    """A soft stylised heap of hay, thatched: a dome with rings of flat straw tufts hanging down over each other,
    and a few loose straws poking out."""
    rng = random.Random(seed)
    c = V(centre)

    def rad(u):
        return max(0.0, 1 - u ** 2.4) ** 0.5 * (1 + 0.05 * math.sin(u * math.pi))

    def surface(a, u, out=0.0):
        """A point on the dome at angle a and height fraction u, and its outward direction."""
        k = rad(u)
        p = c + V(math.cos(a) * rx * k, math.sin(a) * ry * k, u * h)
        q = c + V(math.cos(a) * rx * rad(u + 0.01), math.sin(a) * ry * rad(u + 0.01), (u + 0.01) * h)
        tangent = (q - p).normalized()
        d = tangent.cross(V(-math.sin(a), math.cos(a), 0)).normalized()
        if d.z < 0 or d.dot(V(math.cos(a), math.sin(a), 0)) < -0.1:
            d = -d
        return p + d * out, d

    vs = hay.lathe([(rad(u), u * h) for u in (0.0, 0.15, 0.3, 0.45, 0.6, 0.74, 0.86, 0.95, 1.0)], c, segments=18,
                   scale=(rx, ry))
    hay.bend(vs, lambda co: V(0, 0, 0.04 * h * wave3(co, seed, 1.3)) if co.z > c.z + 0.05 else V())
    for li, u0 in enumerate(layers):  # thatch: tufts pointing down the slope, each ring overlapping the one below
        count = max(6, int(3.5 * rad(u0) * (rx + ry)))
        ph = rng.uniform(0, TAU)
        for j in range(count):
            a = ph + TAU * j / count + rng.uniform(-0.08, 0.08)
            top, d = surface(a, min(u0 + 0.2, 0.97), 0.02)
            low, _ = surface(a, max(u0 - 0.06, 0.0), 0.16)
            ln = (low - top).length * rng.uniform(1.0, 1.2)
            wdt = math.pi * (rx + ry) * rad(u0) / count * 0.75
            part = straw if (j + li) % 3 == 0 else hay
            vs = part.horn(top, (low - top).normalized(), ln, wdt, segments=4, steps=2,
                           curve=d * 0.12)
            part.bend(vs, lambda co, top=top, d=d: -d * (co - top).dot(d) * 0.6)
    for i in range(straws):  # loose straws in little bunches
        p, d = surface(rng.uniform(0, TAU), rng.uniform(0.05, 0.9), 0.05)
        for j in range(2):
            tilt = V(rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), rng.uniform(-0.2, 0.6))
            straw.horn(p - d * 0.3, (d + tilt).normalized(), rng.uniform(0.6, 1.0), 0.075, curve=(0, 0, -0.15),
                       segments=3, steps=2)


def lantern(iron, glass, top, w=0.8, body=1.0, ring=True, roof=None, sides=4, trim=None):
    """A lantern whose top (its hanging ring, or roof tip) is at `top`, the glowing body below. Returns the bottom z."""
    roof = roof or iron
    trim = trim or iron
    t = V(top)
    hs = w / 2
    z = t.z
    if ring:
        iron.torus(0.13, 0.035, V(t.x, t.y, z - 0.12), r=(90, 0, 0), segments=8, sides=4)
        z -= 0.24
    rh = 0.5 * w + 0.05
    roll = 45 if sides == 4 else 0
    k = 1 / math.cos(math.pi / sides)
    roof.lathe([(0.0, 0.0), (hs * 1.25 * k, 0.0), (hs * 1.32 * k, 0.08), (hs * 0.45 * k, rh * 0.78), (0.07, rh),
                (0.0, rh)], V(t.x, t.y, z - rh), segments=sides, roll=roll)
    z -= rh
    glass.lathe([(0.0, 0.0), (hs * 0.92 * k, 0.0), (hs * 0.92 * k, body), (0.0, body)], V(t.x, t.y, z - body),
                segments=sides, roll=roll)
    for i in range(sides):
        a = TAU * i / sides + math.radians(roll)
        p = V(t.x + math.cos(a) * hs * k * 0.97, t.y + math.sin(a) * hs * k * 0.97, z - body / 2)
        iron.box((0.075, 0.075, body), p, r=(0, 0, math.degrees(a)))
    hoop(trim, V(t.x, t.y, z - body * 0.5), hs * k * 0.9, hs * k * 1.0, 0.06, segments=sides,
         phase=math.radians(roll))
    z -= body
    roof.lathe([(0.0, 0.0), (hs * 0.35 * k, 0.0), (hs * 1.12 * k, 0.12), (hs * 1.15 * k, 0.22), (0.0, 0.22)],
               V(t.x, t.y, z - 0.22), segments=sides, roll=roll)
    roof.ball(0.08, V(t.x, t.y, z - 0.27), segments=6, rings=4)
    return z - 0.3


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
    c, s = math.cos(a), math.sin(a)
    return (math.copysign(abs(c) ** (2 / power), c) * rx, math.copysign(abs(s) ** (2 / power), s) * ry)


def sheet(part, levels, a0, a1, n=10, thick=0.05, power=2.0):
    """A curved cloth or plate panel: for each level (z, cx, cy, rx, ry[, wobble]) an arc of the ellipse from angle
    a0 to a1 (degrees, 90 = front/+Y, 270 = back), given thickness inwards. wobble(a, t) -> extra radius."""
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


def cloth(part, x0, x1, z_top, z_bottom, y, wave, nx=8, nz=6, thick=0.06, bottom=None):
    """A hanging cloth panel in the XZ plane at depth y. wave(x, t) -> y offset (t = 0 at the top, 1 at the bottom);
    bottom(x) -> extra lift of the bottom edge (swallowtails, scallops)."""
    rings = []
    for iz in range(nz + 1):
        t = iz / nz
        front, back = [], []
        for ix in range(nx + 1):
            x = G.lerp(x0, x1, ix / nx)
            zb = z_bottom + (bottom(x) if bottom else 0.0)
            z = G.lerp(z_top, zb, t)
            yy = y + wave(x, t)
            front.append(V(x, yy + thick / 2, z))
            back.append(V(x, yy - thick / 2, z))
        rings.append(front + list(reversed(back)))
    return part.loft(rings)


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


def warp_box(part, size, fn, bevel=0.05):
    """A bevelled box of `size` whose corners are bent by fn(u, v, w) -> point, u, v, w in 0..1 across x, y, z."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if bevel > 0:
        edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > 0.5]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
    for v in bm.verts:
        v.co = V(fn(v.co.x / sx + 0.5, v.co.y / sy + 0.5, v.co.z / sz + 0.5))
    return merge(part, bm)


def ring_blocks(parts, n, r0, r1, z0, z1, a_start=0.0, bevel=0.08, jitter=0.0, seed=1):
    """A ring of n fitted stone blocks between radius r0 and r1, shared out over `parts` (a well wall)."""
    rng = random.Random(seed)
    eps = GAP / r1
    for i in range(n):
        a0 = a_start + TAU * i / n + eps
        a1 = a0 + TAU / n - 2 * eps
        top = z1 + rng.uniform(-jitter, jitter)
        out = rng.uniform(-0.04, 0.05)

        def fn(u, v, w, a0=a0, a1=a1, top=top, out=out):
            a = G.lerp(a0, a1, u)
            r = G.lerp(r0, r1 + out, v)
            return V(math.cos(a) * r, math.sin(a) * r, G.lerp(z0, top, w))

        part = parts[rng.randrange(len(parts))] if len(parts) > 1 else parts[0]
        warp_box(part, ((r0 + r1) / 2 * (a1 - a0), r1 - r0, top - z0), fn, bevel=bevel)


def star_outline(points, r_out, r_in, rot=90.0):
    pts = []
    for k in range(points * 2):
        a = math.radians(rot) + math.pi * k / points
        rr = r_out if k % 2 == 0 else r_in
        pts.append((math.cos(a) * rr, math.sin(a) * rr))
    return pts


def fan_plate(part, outline, thickness, at, r=None):
    """A concave plate drawn as triangles from its centre (stars, crowns). Returns the new verts."""
    out = []
    for k in range(len(outline)):
        out += part.plate([(0.0, 0.0), outline[k], outline[(k + 1) % len(outline)]], thickness, at=at, r=r)
    return out


def basis(x, y, z):
    """Rotation (4x4) whose local X, Y and Z axes point along x, y and z."""
    return Matrix((V(x).normalized(), V(y).normalized(), V(z).normalized())).transposed().to_4x4()


def inset(outline, d):
    """Moves each corner of a convex (x, z) outline inwards by d."""
    n = len(outline)
    area = sum(outline[i][0] * outline[(i + 1) % n][1] - outline[(i + 1) % n][0] * outline[i][1] for i in range(n))
    sgn = 1 if area > 0 else -1
    out = []
    for i in range(n):
        p0, p1, p2 = (V(outline[j][0], outline[j][1], 0) for j in (i - 1, i, (i + 1) % n))
        e1, e2 = (p1 - p0).normalized(), (p2 - p1).normalized()
        n1, n2 = V(-e1.y, e1.x, 0) * sgn, V(-e2.y, e2.x, 0) * sgn
        bis = (n1 + n2).normalized()
        p = p1 + bis * (d / max(bis.dot(n1), 0.3))
        out.append((p.x, p.y))
    return out


def slab(part, outline, thickness, at=(0, 0, 0), r=None, chamfer=0.03):
    """A cheap chamfered board: a convex (x, z) outline extruded `thickness` along Y with chamfered edges (like
    plate(bevel=...) at a fraction of the triangles)."""
    m = G.place(at, r)
    small = inset(outline, chamfer)
    h = thickness / 2

    def ring(pts, y):
        return [m @ V(x, y, z) for x, z in pts]

    return part.loft([ring(small, -h), ring(outline, -h + chamfer), ring(outline, h - chamfer), ring(small, h)])


def wave3(p, seed=0.0, k=1.0):
    """Smooth pseudo-noise in about -1.6..1.6 (lumpy hay, leaves)."""
    return (math.sin(p.x * 2.1 * k + seed) * math.cos(p.y * 1.7 * k + 0.5 * seed)
            + 0.6 * math.sin(p.z * 2.6 * k + p.x * 0.8 + seed * 1.3))


# --------------------------------------------------------------------------------------------------------------------
# Fences and walls (8 studs long, tiling along X)


def split_post(part, base, h, r, seed, sides=6, slant=0.35):
    """A rough split-log post with a slanted top, gently crooked."""
    rng = random.Random(seed)
    b = V(base)
    vs = part.cylinder(r, r * 0.86, b + V(0, 0, -0.4), b + V(0, 0, h), segments=sides, roll=rng.uniform(0, 60))
    for v in vs:
        if v.co.z > b.z + h - 0.01:
            v.co.z -= (b.y + r - v.co.y) * slant
    part.jitter(vs, 0.025, seed=seed)
    crook(vs, 1.2, seed)
    return vs


SPLIT = [(1.0, 0.0), (0.35, 0.92), (-0.75, 0.62), (-0.95, -0.45), (0.15, -0.95)]


def fence_wood():
    m = decor("FenceWood", "Fence", "Village")
    posts = m.part("Posts", TIMBER, "Wood", sharp=40)
    rails = m.part("Rails", WOOD, "Wood", sharp=40)
    rope = m.part("Rope", ROPE, "Fabric", sharp=70)
    grass = m.part("Grass", GRASS, "Grass", sharp=80)
    # The two end posts are the same shape, so neighbouring sections share them exactly.
    for x, seed, h in ((-4.0, 1, 3.75), (4.0, 1, 3.75), (0.0, 2, 3.6)):
        split_post(posts, (x, 0, 0), h, 0.27, seed)
    for bay, (x0, x1) in enumerate(((-4.0, 0.0), (0.0, 4.0))):
        for k, z in enumerate((0.95, 2.0, 3.05)):
            rng = random.Random(40 + bay * 3 + k)
            pts = []
            for i in range(5):
                u = i / 4
                inner = 0 < i < 4
                pts.append(V(G.lerp(x0, x1, u), rng.uniform(-0.04, 0.04) if inner else 0.0,
                             z - math.sin(math.pi * u) * rng.uniform(0.03, 0.08) + (rng.uniform(-0.03, 0.03) if inner else 0)))
            vs = rails.tube(pts, rng.uniform(0.18, 0.21), profile=SPLIT, up=(0, 0, 1))
            rails.jitter(vs, 0.02, seed=bay * 7 + k)
    # Rope lashings where the top rails meet the middle post.
    for z in (3.05, 2.0):
        for ang in (40, -40):
            rope.torus(0.34, 0.045, (0, 0, z), r=(90, ang, 0), segments=12, sides=4)
    for i, (x, y) in enumerate(((-0.35, 0.3), (0.4, -0.3), (-2.2, 0.25), (2.4, -0.2))):
        tuft(grass, (x, y, 0), h=0.7, seed=i + 3)
    m.collider((8.0, 0.5, 3.7), (0, 0, 1.85))
    return m


def fence_picket():
    m = decor("FencePicket", "Fence", "Town")
    white = m.part("Paint", WHITE, "Wood", sharp=35)
    iron = m.part("Nails", IRON, "Metal")
    grass = m.part("Grass", GRASS, "Grass", sharp=80)
    for x in (-4.0, 0.0, 4.0):
        white.box((0.5, 0.5, 3.9), (x, 0, 1.85), bevel=0.05, segments=1)
        white.box((0.64, 0.64, 0.14), (x, 0, 3.84), bevel=0.03, segments=1)
        white.lathe([(0.0, 0.0), (0.4, 0.0), (0.4, 0.06), (0.0, 0.42)], (x, 0, 3.9), segments=4, roll=45)
    for z in (0.95, 2.6):
        beam(white, (-4.0, -0.14, z), (4.0, -0.14, z), 0.14, 0.32)
    rng = random.Random(9)
    for x0, x1 in ((-4.0, 0.0), (0.0, 4.0)):
        for i in range(6):
            x = G.lerp(x0 + 0.57, x1 - 0.57, i / 5)
            top = 3.15 + rng.uniform(-0.04, 0.04)
            outline = [(-0.2, 0.0), (0.2, 0.0), (0.2, top - 0.5), (0.0, top - 0.15), (-0.2, top - 0.5)]
            vs = slab(white, outline, 0.14, at=(x, 0.0, 0.15), chamfer=0.03)
            crook(vs, 0.5, i + int(x0))
            for z in (0.95, 2.6):
                nail(iron, (x, 0.07, z), (0, 1, 0), r=0.045)
    for i, (x, y) in enumerate(((-2.0, 0.25), (1.6, 0.3), (2.8, -0.35), (-3.2, -0.3))):
        tuft(grass, (x, y, 0), h=0.6, seed=i + 11)
    m.collider((8.0, 0.5, 3.5), (0, 0, 1.75))
    return m


def fence_gate():
    m = decor("FenceGate", "Fence", "Village")
    posts = m.part("Posts", TIMBER, "Wood", sharp=40)
    boards = m.part("Boards", WOOD, "WoodPlanks", sharp=40)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    for x in (-4.0, 4.0):  # chunky gate posts with a cap and a knob
        posts.box((0.66, 0.66, 4.95), (x, 0, 2.375), bevel=0.06, segments=1)
        posts.box((0.84, 0.84, 0.18), (x, 0, 4.9), bevel=0.04, segments=1)
        posts.lathe([(0.0, 0.0), (0.2, 0.0), (0.27, 0.12), (0.23, 0.3), (0.1, 0.4), (0.0, 0.42)], (x, 0, 4.98),
                    segments=8)

    def top(x):
        return 3.0 + 0.55 * (abs(x) / 3.6) ** 2

    for s in (-1, 1):  # two leaves, hinged on the posts, meeting in the middle
        xa, xb = 0.05, 3.62
        n = 6
        w = (xb - xa - (n - 1) * 0.05) / n
        for i in range(n):
            u0 = xa + i * (w + 0.05)
            u1 = u0 + w
            x0, x1 = sorted((s * u0, s * u1))
            vs = slab(boards, [(x0, 0.3), (x1, 0.3), (x1, top(x1)), (x0, top(x0))], 0.16, chamfer=0.035)
            crook(vs, 0.6, 20 + i + s * 10)
            for z in (0.75, 2.55):
                nail(iron, ((x0 + x1) / 2, 0.08, z), (0, 1, 0), r=0.05)
        # Z-brace on the back
        for z in (0.75, 2.55):
            beam(posts, (s * 0.12, -0.17, z), (s * 3.55, -0.17, z), 0.18, 0.4, up=(0, 0, 1), bevel=0.04)
        beam(posts, (s * 3.3, -0.17, 0.95), (s * 0.35, -0.17, 2.35), 0.36, 0.18, up=(0, 1, 0), bevel=0.04)
        # strap hinges on the front, pintles on the post
        for z in (0.75, 2.55):
            iron.box((2.1, 0.06, 0.18), (s * 2.75, 0.1, z), bevel=0.02, segments=1)
            iron.cylinder(0.16, 0.16, (s * 1.7, 0.08, z), (s * 1.7, 0.13, z), segments=8)
            iron.cylinder(0.09, 0.09, (s * 3.72, 0.0, z - 0.25), (s * 3.72, 0.0, z + 0.25), segments=6)
            for k in range(3):
                nail(iron, (s * (2.1 + k * 0.6), 0.14, z), (0, 1, 0), r=0.045)
    # latch: a drop bar across the meeting boards and a ring pull
    iron.box((0.9, 0.08, 0.12), (0, 0.12, 2.25), bevel=0.02, segments=1)
    iron.box((0.16, 0.12, 0.3), (-0.5, 0.12, 2.25), bevel=0.02, segments=1)
    iron.box((0.16, 0.12, 0.3), (0.5, 0.12, 2.25), bevel=0.02, segments=1)
    iron.torus(0.17, 0.035, (0.32, 0.14, 1.78), r=(90, 0, 0), segments=10, sides=4)
    iron.cylinder(0.06, 0.06, (0.32, 0.08, 1.95), (0.32, 0.16, 1.95), segments=6)
    m.collider((8.0, 0.6, 3.6), (0, 0, 1.8))
    for x in (-4.0, 4.0):
        m.collider((0.7, 0.7, 5.2), (x, 0, 2.6))
    return m


def stone_wall_low():
    m = decor("StoneWallLow", "Fence", "Any")
    parts = [m.part("Stones", STONE, "Slate", sharp=35), m.part("StonesDark", G.shade(STONE, 0.84), "Slate", sharp=35),
             m.part("StonesLight", G.shade(STONE, 1.12), "Slate", sharp=35)]
    moss = m.part("Moss", (92, 134, 64), "LeafyGrass", sharp=80)
    grass = m.part("Grass", GRASS, "Grass", sharp=80)
    rng = random.Random(5)
    courses = [(-0.1, 0.78), (0.78, 1.5), (1.5, 2.12)]
    for ci, (z0, z1) in enumerate(courses):
        x = -4.0
        while x < 4.0 - 1e-6:
            ln = rng.uniform(0.85, 1.6)
            if 4.0 - (x + ln) < 0.6:
                ln = 4.0 - x
            x1 = x + ln
            d = 1.6 - ci * 0.12 + rng.uniform(-0.08, 0.06)
            h = z1 - z0 + rng.uniform(-0.03, 0.04)
            part = parts[rng.choice((0, 0, 1, 2))]
            vs = part.box((ln - 0.06, d, h - 0.05), ((x + x1) / 2, rng.uniform(-0.05, 0.05), z0 + h / 2), bevel=0.13, segments=1)
            part.jitter([v for v in vs if abs(v.co.x) < 3.97], 0.035, seed=int(x * 10) + ci * 31)
            x = x1
    x = -4.0
    i = 0
    while x < 4.0 - 0.2:  # coping: a row of stones set on edge
        th = rng.uniform(0.3, 0.42)
        if 4.0 - (x + th) < 0.2:
            th = 4.0 - x
        h = rng.uniform(0.5, 0.68)
        part = parts[rng.choice((0, 1, 1, 2))]
        vs = part.box((th - 0.04, 1.2 + rng.uniform(-0.08, 0.08), h), (x + th / 2, rng.uniform(-0.04, 0.04), 2.1 + h / 2),
                      bevel=0.08, segments=1)
        crook([v for v in vs], 3.0 if abs(x) < 3.5 else 0.0, 70 + i)
        x += th
        i += 1
    for k, (x, y, z, r) in enumerate(((-2.3, 0.2, 2.68, 0.35), (1.1, -0.3, 2.72, 0.3), (3.0, 0.75, 1.3, 0.28),
                                      (-1.0, -0.78, 0.9, 0.3))):
        vs = moss.ico((r * 1.3, r, r * 0.45), (x, y, z), r=(0, 0, k * 40), subdivisions=1)
        moss.jitter(vs, r * 0.12, seed=k)
    for k, (x, y) in enumerate(((-3.0, 0.95), (2.2, 0.9), (-1.0, -0.95))):
        tuft(grass, (x, y, 0), h=0.75, seed=k + 21)
    m.collider((8.0, 1.6, 2.75), (0, 0, 1.375))
    return m


def iron_fence():
    m = decor("IronFence", "Fence", "City")
    stone = m.part("Stone", STONE, "Slate", sharp=35)
    marble = m.part("Marble", MARBLE, "Marble", sharp=35)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    gold = m.part("Gold", GOLD, "Metal", sharp=35)
    for x0, x1 in ((-4.0, 0.0), (0.0, 4.0)):  # kerb in two blocks with a marble coping
        stone.box((x1 - x0 - GAP, 1.0, 0.75), ((x0 + x1) / 2, 0, 0.275), bevel=0.07, segments=1)
        marble.box((x1 - x0 - GAP, 1.12, 0.16), ((x0 + x1) / 2, 0, 0.71), bevel=0.04, segments=1)
    for x in (-4.0, 4.0):  # pillars (identical, shared by neighbouring sections)
        marble.box((1.55, 1.55, 0.32), (x, 0, 0.95), bevel=0.06, segments=1)
        stone.box((1.3, 1.3, 4.3), (x, 0, 3.2), bevel=0.08, segments=1)
        for s in (-1, 1):  # sunken panel on the front and back
            marble.box((0.8, 0.06, 3.0), (x, s * 0.66, 3.15), bevel=0.02, segments=1)
        marble.box((1.55, 1.55, 0.22), (x, 0, 5.4), bevel=0.05, segments=1)
        marble.box((1.32, 1.32, 0.22), (x, 0, 5.6), bevel=0.04, segments=1)
        gold.lathe([(0.0, 0.0), (0.3, 0.0), (0.3, 0.08), (0.14, 0.2), (0.11, 0.3), (0.0, 0.3)], (x, 0, 5.71),
                   segments=10)
        gold.ball(0.34, (x, 0, 6.3), segments=10, rings=6)
        gold.lathe([(0.0, 0.0), (0.08, 0.0), (0.0, 0.4)], (x, 0, 6.6), segments=6)
    xs = [G.lerp(-3.15, 3.15, i / 18) for i in range(19)]
    for x in xs:
        top = 4.1 + 0.4 * math.cos(x / 3.4 * math.pi / 2)
        iron.cylinder(0.06, 0.06, (x, 0, 0.75), (x, 0, top), segments=6)
        gold.lathe([(0.0, 0.0), (0.09, 0.0), (0.15, 0.2), (0.0, 0.55)], (x, 0, top - 0.04), segments=4, roll=45)
    for z in (1.2, 3.35, 3.95):
        beam(iron, (-3.36, 0, z), (3.36, 0, z), 0.12, 0.12, bevel=0.02)
    for i, (xa, xb) in enumerate(zip(xs, xs[1:])):  # rings between the top rails, gold studs in some
        c = V((xa + xb) / 2, 0, 3.65)
        iron.torus(0.13, 0.03, c, r=(90, 0, 0), segments=6, sides=3)
        if i % 3 == 1:
            gold.ico(0.06, c, subdivisions=1)
    # crest: a gold medallion with a star, wrought scrolls either side
    cc = V(0, 0, 2.3)
    gold.torus(0.48, 0.07, cc, r=(90, 0, 0), segments=16, sides=4)
    fan_plate(gold, star_outline(8, 0.36, 0.16), 0.1, cc)
    for s in (-1, 1):
        for sz in (-1, 1):
            scroll(iron, cc + V(s * 1.05, 0, sz * 0.25), V(-s, 0, 0), V(0, 0, sz), 0.5, turns=1.0,
                   start=math.pi * 0.5, r=0.045, up=V(0, 1, 0))
    m.collider((8.0, 1.0, 4.6), (0, 0, 2.3))
    for x in (-4.0, 4.0):
        m.collider((1.4, 1.4, 6.9), (x, 0, 3.45))
    return m


def hedge_row():
    m = decor("HedgeRow", "Fence", "City")
    kerb = m.part("Kerb", STONE, "Slate", sharp=35)
    hedge = m.part("Hedge", HEDGE, "LeafyGrass", sharp=80)
    for x0, x1 in ((-4.0, 0.0), (0.0, 4.0)):
        kerb.box((x1 - x0 - GAP, 2.7, 0.55), ((x0 + x1) / 2, 0, 0.175), bevel=0.08, segments=1)
    zc, H, W, n = 2.0, 1.65, 1.08, 28

    def noise(x, a):  # period 8 along X (and whole turns round a), so sections tile seamlessly
        k = TAU / 8
        lumps = (0.5 + 0.5 * math.sin(5 * k * x + 4 * a)) * (0.5 + 0.5 * math.sin(3 * k * x - 6 * a + 1))
        return (0.04 * math.sin(2 * k * x + 3 * a) + 0.03 * math.sin(3 * k * x + 5 * a + 1) + 0.13 * lumps
                + 0.025 * math.sin(13 * k * x + 11 * a + 0.5))

    def surf(x, a, out=0.0):
        c, s = math.cos(a), math.sin(a)
        y = W * math.copysign(abs(c) ** 0.4, c)
        z = zc + H * math.copysign(abs(s) ** 0.4, s)
        z = max(z, 0.38)
        y *= 1 - 0.07 * (z - 0.38) / 3.3
        d = V(0, y, z - zc).normalized()
        return V(x, y, z) + d * (noise(x, a) + out), d

    rings = []
    for i in range(29):
        x = -4.0 + i * 8 / 28
        rings.append([surf(x, TAU * j / n)[0] for j in range(n)])
    hedge.loft(rings)
    m.collider((8.0, 2.4, 3.7), (0, 0, 1.85))
    return m


# --------------------------------------------------------------------------------------------------------------------
# Wells


def well_village():
    m = decor("WellVillage", "Well", "Village")
    st = [m.part("Stones", STONE, "Slate", sharp=35), m.part("StonesDark", G.shade(STONE, 0.84), "Slate", sharp=35)]
    cap = m.part("Capstones", G.shade(STONE, 1.1), "Slate", sharp=35)
    water = m.part("Water", (52, 100, 140), "Glass", transparency=0.1, smooth=False)
    timber = m.part("Timber", TIMBER, "Wood", sharp=40)
    roof = m.part("Roof", WOOD, "WoodPlanks", sharp=40)
    rope = m.part("Rope", ROPE, "Fabric", sharp=70)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    grass = m.part("Grass", GRASS, "Grass", sharp=80)
    for ci, (z0, z1, n, a0) in enumerate(((-0.1, 0.78, 11, 0.0), (0.78, 1.5, 10, 0.3), (1.5, 2.18, 11, 0.12))):
        ring_blocks(st, n, 1.75, 2.45, z0 + GAP, z1, a_start=a0, bevel=0.1, jitter=0.03, seed=ci + 1)
    ring_blocks([cap], 9, 1.62, 2.62, 2.2, 2.5, a_start=0.2, bevel=0.08, jitter=0.03, seed=7)
    water.cylinder(1.6, 1.6, (0, 0, 1.2), (0, 0, 1.78), segments=16)
    # frame: two posts up to the ridge, a windlass with a rope drum and crank, a little gable roof
    ridge = 7.72
    for s in (-1, 1):
        vs = timber.box((0.42, 0.42, ridge + 0.1), (s * 2.1, 0, (ridge - 0.1) / 2), bevel=0.05, segments=1)
        crook(vs, 0.5, 30 + s)
        beam(timber, (s * 2.1, 0.0, 6.35), (s * 1.25, 0.0, ridge - 0.05), 0.18, 0.2, up=(0, 1, 0))
        beam(timber, (s * 2.1, -1.75, 6.45), (s * 2.1, 1.75, 6.45), 0.2, 0.24)
    timber.cylinder(0.17, 0.17, (-2.5, 0, 4.3), (2.62, 0, 4.3), segments=8)
    iron.cylinder(0.22, 0.22, (-2.52, 0, 4.3), (-2.36, 0, 4.3), segments=8)
    rope.cylinder(0.3, 0.3, (-0.75, 0, 4.3), (0.75, 0, 4.3), segments=10)
    for k in range(4):
        rope.torus(0.3, 0.06, (-0.5 + k * 0.33, 0, 4.3), r=(0, 90, 0), segments=10, sides=4)
    iron.box((0.12, 0.14, 0.95), (2.68, 0, 3.92), bevel=0.02, segments=1)
    iron.cylinder(0.12, 0.12, (2.62, 0, 4.3), (2.74, 0, 4.3), segments=8)
    timber.cylinder(0.1, 0.1, (2.68, 0, 3.5), (3.15, 0, 3.5), segments=8)
    timber.ball(0.12, (3.17, 0, 3.5), segments=8, rings=5)
    # bucket hanging on the rope
    bz = 2.78
    rope.tube([V(0.25, 0.0, 4.02), V(0.25, 0.0, bz + 1.0)], 0.05, segments=6)
    roof.lathe([(0.0, 0.0), (0.34, 0.0), (0.42, 0.62), (0.37, 0.62), (0.3, 0.1), (0.0, 0.1)], (0.25, 0, bz),
               segments=12)
    for z, r in ((bz + 0.1, 0.36), (bz + 0.5, 0.41)):
        hoop(iron, (0.25, 0, z), r - 0.03, r + 0.03, 0.07, segments=12)
    iron.tube([V(0.25 + 0.42 * math.cos(a), 0, bz + 0.6 + 0.42 * math.sin(a)) for a in
               [math.pi * k / 8 for k in range(9)]], 0.03, segments=5, up=(0, 1, 0))
    water.cylinder(0.33, 0.33, (0.25, 0, bz + 0.3), (0.25, 0, bz + 0.52), segments=10)
    # roof: rafters at the ends, ridge pole, three rows of shingle boards a side
    slope = math.atan2(1.62, 2.2)
    for s in (-1, 1):
        for x in (-2.1, 2.1):
            beam(timber, (x, s * 2.25, ridge - 1.65), (x, 0, ridge), 0.2, 0.22, up=(1, 0, 0))
    timber.cylinder(0.16, 0.16, (-3.0, 0, ridge), (3.0, 0, ridge), segments=8)
    for s in (-1, 1):
        for row, dc in enumerate((1.95, 1.3, 0.65)):
            zc = ridge + 0.2 - dc * math.tan(slope) + (2 - row) * 0.03
            for seg in range(3):
                xa = -3.05 + seg * 2.03
                vs = roof.box((2.02, 0.95, 0.12), (xa + 1.01, s * dc, zc),
                              r=(s * -math.degrees(slope), 0, 0), bevel=0.03, segments=1)
                crook(vs, 1.5, 50 + row * 7 + seg + s * 20, jitter=0.01)
        roof.box((6.1, 0.42, 0.12), (0, s * 0.16, ridge + 0.27), r=(s * -math.degrees(slope), 0, 0), bevel=0.03, segments=1)
    for k, (x, y) in enumerate(((2.9, 1.0), (-2.8, -1.2), (1.2, 2.6))):
        tuft(grass, (x, y, 0), h=0.8, seed=k + 31)
    m.collider((5.0, 5.0, 2.5), (0, 0, 1.25))
    for s in (-1, 1):
        m.collider((0.45, 0.45, 6.8), (s * 2.1, 0, 3.4))
        m.collider((6.2, 2.3, 1.6), (0, s * 1.15, 6.95), r=(0, 0, 0 if s > 0 else 180), shape="Wedge")
    return m


def well_city():
    m = decor("WellCity", "Well", "City")
    stone = m.part("Plinth", STONE, "Slate", sharp=35)
    marble = m.part("Marble", MARBLE, "Marble", sharp=35)
    panels = m.part("Panels", G.shade(MARBLE, 0.88), "Marble", sharp=35)
    gold = m.part("Gold", GOLD, "Metal", sharp=35)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    water = m.part("Water", (70, 150, 205), "Glass", transparency=0.15, smooth=False)
    wood = m.part("Bucket", TIMBER, "Wood", sharp=40)
    stone.lathe([(0.0, 0.0), (3.7, 0.0), (3.7, 0.42), (3.22, 0.42), (3.22, 0.8), (0.0, 0.8)], (0, 0, -0.1),
                segments=8, roll=22.5)
    marble.lathe([(0.0, 0.7), (2.74, 0.7), (2.78, 0.92), (2.56, 1.12), (2.5, 2.5), (2.62, 2.62), (2.84, 2.84),
                  (2.84, 3.04), (2.1, 3.04), (2.1, 2.3), (0.0, 2.3)], (0, 0, 0), segments=8, roll=22.5)
    water.lathe([(0.0, 0.0), (2.06, 0.0), (2.06, 0.45), (0.0, 0.45)], (0, 0, 2.3), segments=8, roll=22.5)
    hoop(gold, (0, 0, 2.62), 2.5, 2.66, 0.1, segments=8, phase=math.radians(22.5))
    hoop(gold, (0, 0, 1.12), 2.5, 2.62, 0.1, segments=8, phase=math.radians(22.5))
    apo = 2.5 * math.cos(math.radians(22.5))
    for k in range(8):
        a = math.radians(45 * k)
        d = V(math.cos(a), math.sin(a), 0)
        panels.box((1.25, 0.08, 0.95), d * (apo + 0.02) + V(0, 0, 1.85), r=(0, 0, 45 * k - 90), bevel=0.02, segments=1)
        gold.gem(0.17, d * (apo + 0.07) + V(0, 0, 1.85), r=frame(d, V(0, 0, 1)), facets=6, height=0.55)
    # two columns on the rim carrying a wrought arch, a pulley and a chain to the bucket
    for s in (-1, 1):
        c = V(s * 2.28, 0, 3.04)
        marble.lathe([(0.0, 0.0), (0.34, 0.0), (0.34, 0.16), (0.29, 0.26), (0.25, 0.38), (0.23, 3.6), (0.3, 3.74),
                      (0.4, 3.9), (0.4, 4.06), (0.0, 4.06)], c, segments=10)
        gold.torus(0.27, 0.05, c + V(0, 0, 0.34), segments=10, sides=4)
        gold.torus(0.26, 0.05, c + V(0, 0, 3.6), segments=10, sides=4)
    top = 7.1
    arch = [V(math.cos(a) * 2.28, 0, top + math.sin(a) * 2.0) for a in [math.pi * k / 14 for k in range(15)]]
    iron.tube(arch, 0.1, segments=6, up=(0, 1, 0))
    for s in (-1, 1):
        scroll(iron, V(s * 1.72, 0, top + 0.6), V(s, 0, 0), V(0, 0, 1), 0.5, turns=0.95, start=-math.pi / 2,
               r=0.05, up=V(0, 1, 0))
        scroll(iron, V(s * 1.5, 0, top + 1.45), V(-s, 0, 0), V(0, 0, 1), 0.35, turns=1.0, start=math.pi,
               r=0.045, up=V(0, 1, 0))
    gold.ball(0.22, (0, 0, top + 2.15), segments=10, rings=6)
    gold.lathe([(0.0, 0.0), (0.12, 0.0), (0.05, 0.15), (0.0, 0.7)], (0, 0, top + 2.3), segments=6)
    for k in range(4):
        a = TAU * k / 4
        gold.horn(V(0, 0, top + 2.15) + V(math.cos(a), math.sin(a), 0) * 0.15, V(math.cos(a), math.sin(a), 0.8), 0.32,
                  0.07, segments=4, steps=3)
    iron.box((0.08, 0.08, 0.55), (0, 0, top + 1.72), bevel=0.01, segments=1)
    gold.torus(0.3, 0.07, (0, 0, top + 1.25), r=(90, 0, 0), segments=14, sides=5)
    iron.cylinder(0.09, 0.09, (0, -0.1, top + 1.25), (0, 0.1, top + 1.25), segments=6)
    for k in range(11):  # chain links down to the bucket
        p = V(0.3, 0, top + 1.2 - 0.26 * k)
        iron.torus(0.11, 0.025, p, r=(0, 90, 90 * (k % 2)), segments=6, sides=4)
    bz = top + 1.2 - 0.26 * 10 - 0.98
    wood.lathe([(0.0, 0.0), (0.32, 0.0), (0.4, 0.6), (0.35, 0.6), (0.28, 0.1), (0.0, 0.1)], (0.3, 0, bz),
               segments=12)
    for z, r in ((bz + 0.1, 0.34), (bz + 0.5, 0.39)):
        hoop(gold, (0.3, 0, z), r - 0.03, r + 0.03, 0.07, segments=12)
    gold.tube([V(0.3 + 0.4 * math.cos(a), 0, bz + 0.58 + 0.4 * math.sin(a)) for a in
               [math.pi * k / 8 for k in range(9)]], 0.03, segments=5, up=(0, 1, 0))
    apo_p = 3.7 * math.cos(math.radians(22.5))
    apo_b = 2.84 * math.cos(math.radians(22.5))
    for rz in (0, 45):
        m.collider((apo_p * 2, apo_p * 2, 0.7), (0, 0, 0.25), r=(0, 0, rz))
        m.collider((apo_b * 2, apo_b * 2, 2.4), (0, 0, 1.84), r=(0, 0, rz))
    for s in (-1, 1):
        m.collider((0.8, 0.8, 4.06), (s * 2.28, 0, 5.07))
    return m


# --------------------------------------------------------------------------------------------------------------------
# Carts and clutter


def hand_cart():
    m = decor("HandCart", "Cart", "Any")
    planks = m.part("Planks", WOOD, "WoodPlanks", sharp=40)
    timber = m.part("Timber", TIMBER, "Wood", sharp=40)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    cloth = m.part("Sacks", BURLAP, "Fabric", sharp=70)
    rope = m.part("Rope", ROPE, "Fabric", sharp=70)
    wy, wr = -0.55, 1.3
    for s in (-1, 1):
        wheel(timber, iron, (s * 1.86, wy, wr), wr, 0.24, side=s)
    iron.cylinder(0.12, 0.12, (-1.75, wy, wr), (1.75, wy, wr), segments=8)
    for s in (-1, 1):  # frame rails that run on into the handles, and the front legs
        x = s * 1.15
        beam(timber, (x, -2.15, 1.42), (x, 1.95, 1.42), 0.26, 0.24)
        timber.tube([V(x, 1.9, 1.42), V(x * 1.02, 3.0, 1.55), V(x * 1.05, 4.2, 1.72)], 0.12, segments=8)
        timber.ball((0.15, 0.22, 0.15), (x * 1.05, 4.3, 1.73), segments=8, rings=5)
        beam(timber, (x, 1.55, 0.0), (x, 1.55, 1.36), 0.2, 0.2, up=(0, 1, 0))
        beam(timber, (x, 1.55, 0.45), (x, 0.9, 1.36), 0.12, 0.14, up=(1, 0, 0))
    for y in (-1.95, 0.0, 1.75):
        beam(timber, (-1.4, y, 1.42), (1.4, y, 1.42), 0.22, 0.2)
    rng = random.Random(3)
    for i in range(5):  # bed
        x = -1.16 + i * 0.58
        vs = planks.box((0.55, 4.15, 0.14), (x, -0.1, 1.61), bevel=0.03, segments=1)
        crook(vs, 0.6, i, jitter=0.01)
    for s in (-1, 1):  # side and end boards, stakes
        for z in (1.98, 2.5):
            vs = planks.box((0.12, 4.15, 0.48), (s * 1.5, -0.1, z), bevel=0.03, segments=1)
            crook(vs, 0.5, int(z * 10) + s)
        for z in (1.98, 2.5):
            vs = planks.box((2.88, 0.12, 0.48), (0, s * 2.0 - 0.1, z), bevel=0.03, segments=1)
            crook(vs, 0.5, int(z * 10) + s + 5)
        for y in (-2.05, -0.1, 1.85):
            timber.box((0.2, 0.22, 1.6), (s * 1.6, y, 2.0), bevel=0.03, segments=1)
        for y in (-2.0, 1.8):
            iron.box((0.05, 0.42, 0.95), (s * 1.71, y, 2.25), bevel=0.015, segments=1)
            for z in (1.95, 2.55):
                nail(iron, (s * 1.73, y, z), (s, 0, 0), r=0.045)
    # load: two sacks lying in the bed, a small crate and a coil of rope
    sack(cloth, rope, (-0.6, -0.65, 2.2), height=2.0, radius=0.62, tilt=(-84, 0), yaw=8, seed=4)
    sack(cloth, rope, (0.6, 0.75, 1.68), height=1.7, radius=0.6, tilt=(0, 0), yaw=30, seed=6)
    crate(planks, timber, iron, (0.5, -1.3, 1.68), (1.3, 1.1, 0.9), yaw=-12, braces=False, nails=False)
    for k in range(3):
        rope.torus(0.38 - k * 0.04, 0.065, (0.5, -1.3, 2.7 + k * 0.11), segments=10, sides=4)
    m.collider((4.1, 4.4, 2.8), (0, -0.15, 1.4))
    m.collider((2.7, 2.3, 0.5), (0, 3.15, 1.6))
    return m


def hay_cart():
    m = decor("HayCart", "Cart", "Village")
    planks = m.part("Planks", WOOD, "WoodPlanks", sharp=40)
    timber = m.part("Timber", TIMBER, "Wood", sharp=40)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    hay = m.part("Hay", HAY, "Grass", sharp=80)
    straw = m.part("Straw", G.shade(HAY, 1.12), "Grass", sharp=80)
    wy, wr = -0.6, 1.75
    for s in (-1, 1):
        wheel(timber, iron, (s * 2.35, wy, wr), wr, 0.3, spokes=8, side=s)
    iron.cylinder(0.15, 0.15, (-2.2, wy, wr), (2.2, wy, wr), segments=8)
    for x in (-1.6, 1.6):
        beam(timber, (x, -3.5, 1.86), (x, 3.2, 1.86), 0.3, 0.3)
    for y in (-3.3, -0.6, 2.9):
        beam(timber, (-2.05, y, 1.86), (2.05, y, 1.86), 0.26, 0.26)
    for s in (-1, 1):  # shafts down to the ground, with a crossbar
        timber.tube([V(s * 1.0, 2.9, 1.86), V(s * 0.95, 5.0, 1.15), V(s * 0.85, 7.4, 0.22)], 0.13, segments=8)
    beam(timber, (-1.0, 4.4, 1.36), (1.0, 4.4, 1.36), 0.18, 0.2)
    for i in range(7):  # bed boards
        x = -1.8 + i * 0.6
        vs = planks.box((0.58, 6.8, 0.15), (x, -0.15, 2.08), bevel=0.03, segments=1)
        crook(vs, 0.4, i + 40, jitter=0.01)
    for s in (-1, 1):  # ladder racks on the sides, low boards front and back
        for y in (-3.3, -1.95, -0.6, 0.75, 2.1, 3.0):
            vs = timber.box((0.18, 0.2, 2.1), (s * 2.0, y, 3.0), r=(0, s * 8, 0), bevel=0.03, segments=1)
            crook(vs, 1.5, int(y * 10) + s)
        for z in (2.6, 3.5):
            vs = planks.box((0.14, 6.9, 0.26), (s * (2.0 + (z - 3.0) * 0.14 + 0.1), -0.15, z), bevel=0.03, segments=1)
            crook(vs, 0.4, int(z * 10) + s * 3)
        vs = planks.box((3.9, 0.14, 0.7), (0, s * 3.45 - 0.15, 2.5), bevel=0.03, segments=1)
        crook(vs, 0.6, 60 + s)
        for y in (-3.3, 3.0):
            nail(iron, (s * 2.15, y, 2.6), (s, 0, 0))
            nail(iron, (s * 2.27, y, 3.5), (s, 0, 0))
    # the hay load, heaped over the racks, with a pitchfork stuck in the top
    hay_pile(hay, straw, (0, -0.15, 2.15), 2.15, 3.35, 2.9, seed=8, straws=20)
    fp = V(0.55, -1.2, 5.15)
    fd = V(0.75, -0.45, 1).normalized()
    side = (V(1, 0, 0) - fd * fd.x).normalized()
    planks.cylinder(0.07, 0.07, fp, fp + fd * 2.2, segments=6)
    beam(iron, fp - side * 0.3, fp + side * 0.3, 0.08, 0.08, up=fd, bevel=0.01)
    for k in range(3):
        iron.horn(fp + side * (k - 1) * 0.27, -fd, 0.6, 0.045, segments=4, steps=2)
    m.collider((5.3, 7.1, 5.1), (0, -0.2, 2.55))
    m.collider((2.2, 4.3, 0.8), (0, 5.2, 0.85), r=(-22, 0, 0))
    return m


def barrel_stack():
    m = decor("BarrelStack", "Clutter", "Any")
    staves = m.part("Staves", WOOD, "Wood", smooth=False)
    hoops = m.part("Hoops", IRON, "Metal", smooth=False)
    lids = m.part("Lids", TIMBER, "WoodPlanks", smooth=False)
    brass = m.part("Brass", (198, 150, 72), "Metal", sharp=35)
    barrel(staves, hoops, lids, (-1.15, -0.55, 0), height=3.0, radius=1.0, roll=7)
    barrel(staves, hoops, lids, (1.05, -0.75, 0), height=2.8, radius=0.95, roll=19)
    barrel(staves, hoops, lids, (-1.15, -0.55, 2.93), height=1.5, radius=0.6, roll=0, bands=(0.14, 0.86), segments=10)
    # one lying on its side on two chocks, with a tap
    r3, h3 = 0.92, 2.6
    a, b = barrel(staves, hoops, lids, (-0.75, 1.55, r3 + 0.04), axis=(1, 0, 0), height=h3, radius=r3)
    for x in (0.0, 1.1):  # wedges under it so it can't roll, their slopes touching its belly
        for s in (-1, 1):
            slab(lids, [(s * 0.2, 0.0), (-s * 0.25, 0.0), (s * 0.2, 0.45)], 0.3, at=(x, 1.55 + s * 0.55, 0.0),
                 r=(0, 0, 90), chamfer=0.025)
    tap = b + V(0.0, 0, -0.35)
    brass.cylinder(0.08, 0.08, tap - V(0.05, 0, 0), tap + V(0.3, 0, 0), segments=8)
    brass.cylinder(0.06, 0.045, tap + V(0.28, 0, 0), tap + V(0.3, 0, -0.25), segments=8)
    brass.box((0.06, 0.24, 0.06), tap + V(0.16, 0, 0.1), bevel=0.01, segments=1)
    brass.cylinder(0.1, 0.09, V(1.3, -0.5, 2.7), V(1.3, -0.5, 2.8), segments=8)
    m.collider((2.0, 2.0, 4.45), (-1.15, -0.55, 2.225))
    m.collider((1.9, 1.9, 2.8), (1.05, -0.75, 1.4))
    m.collider((2.8, 1.9, 1.9), (0.55, 1.55, 0.95))
    return m


def crate_stack():
    m = decor("CrateStack", "Clutter", "Any")
    planks = m.part("Planks", WOOD, "WoodPlanks", sharp=40)
    battens = m.part("Battens", TIMBER, "Wood", sharp=40)
    iron = m.part("Nails", IRON, "Metal")
    straw = m.part("Straw", HAY, "Grass", sharp=80)
    crate(planks, battens, iron, (-1.25, -0.45, 0), (2.6, 2.6, 2.5), yaw=4)
    crate(planks, battens, iron, (1.45, -0.3, 0), (2.3, 2.3, 2.3), yaw=-9)
    crate(planks, battens, iron, (-1.1, -0.35, 2.58), (1.9, 1.9, 1.7), yaw=17, braces=False, lid=False)
    crate(planks, battens, iron, (0.55, 1.95, 0), (1.5, 1.5, 1.3), yaw=28, braces=False, nails=False)
    # the top crate's lid is pushed aside and straw spills out
    planks.box((1.85, 1.9, 0.12), (-0.75, -0.55, 4.36), r=(4, -9, 35), bevel=0.03, segments=1)
    rng = random.Random(4)
    vs = straw.ico((0.8, 0.8, 0.25), (-1.1, -0.35, 4.2), r=(0, 0, 20), subdivisions=2)
    straw.jitter(vs, 0.06, seed=2)
    for k in range(14):
        a = rng.uniform(0, TAU)
        p = V(-1.1 + math.cos(a) * 0.55, -0.35 + math.sin(a) * 0.55, 4.25)
        d = V(math.cos(a) * 0.8, math.sin(a) * 0.8, rng.uniform(0.2, 0.9))
        straw.horn(p, d, rng.uniform(0.35, 0.6), 0.04, curve=(0, 0, -0.1), segments=3, steps=2)
    m.collider((2.7, 2.7, 2.5), (-1.25, -0.45, 1.25), r=(0, 0, 4))
    m.collider((2.4, 2.4, 2.3), (1.45, -0.3, 1.15), r=(0, 0, -9))
    m.collider((2.0, 2.0, 1.7), (-1.1, -0.35, 3.4), r=(0, 0, 17))
    m.collider((1.6, 1.6, 1.3), (0.55, 1.95, 0.65), r=(0, 0, 28))
    return m


def sacks():
    m = decor("Sacks", "Clutter", "Any")
    cloth = m.part("Sacks", BURLAP, "Fabric", sharp=70)
    dark = m.part("SacksDark", G.shade(BURLAP, 0.8), "Fabric", sharp=70)
    rope = m.part("Rope", ROPE, "Fabric", sharp=70)
    grain = m.part("Grain", (226, 196, 120), "SmoothPlastic", sharp=70)
    sack(cloth, rope, (-0.75, -0.55, 0), height=2.4, radius=0.92, yaw=10, seed=1)
    sack(dark, rope, (0.85, -0.7, 0), height=2.2, radius=0.86, tilt=(4, -6), yaw=60, seed=2)
    sack(cloth, rope, (1.45, 0.85, 0.02), height=1.6, radius=0.66, tilt=(-10, 14), yaw=-20, seed=5)
    # an open sack with its top rolled down, heaped with grain, a scoop stuck in it and a little spill
    h4, r4 = 1.6, 0.8
    sack(dark, rope, (0.05, 1.25, 0), height=h4, radius=r4, yaw=-15, seed=3, tied=False)
    grain.lathe([(0.0, 0.0), (r4 * 0.82, 0.0), (r4 * 0.6, 0.14), (r4 * 0.3, 0.24), (0.0, 0.28)],
                (0.05, 1.25, 0.84 * h4 - 0.03), segments=12, scale=(1.0, 0.88))
    scoop = m.part("Scoop", WOOD, "Wood", sharp=40)
    sc = V(0.25, 1.3, 0.84 * h4 + 0.1)
    sd = V(-0.35, 0.2, -1).normalized()  # pushed into the grain, mouth first
    scoop.lathe([(0.0, 0.0), (0.2, 0.0), (0.25, 0.3), (0.21, 0.32), (0.17, 0.05), (0.0, 0.05)], sc + sd * 0.3,
                sc - sd * 0.02, segments=8)
    scoop.cylinder(0.05, 0.04, sc - sd * 0.02, sc - sd * 0.55 + V(0.1, 0, 0), segments=6)
    spill = V(-0.75, 2.2, -0.02)
    grain.lathe([(0.0, 0.0), (0.75, 0.0), (0.5, 0.1), (0.25, 0.17), (0.0, 0.2)], spill, segments=10,
                scale=(1.0, 0.75))
    rng = random.Random(7)
    for k in range(9):
        a = rng.uniform(0, TAU)
        rr = rng.uniform(0.8, 1.25)
        grain.ico(0.05, V(spill.x + math.cos(a) * rr, spill.y + math.sin(a) * rr * 0.75, 0.03), subdivisions=1)
    # a patch sewn on the big sack
    dark.box((0.5, 0.05, 0.5), (-0.6, 0.27, 1.25), r=(0, 8, 20), bevel=0.01, segments=1)
    m.collider((3.5, 3.4, 2.4), (0.2, 0.1, 1.2))
    return m


# --------------------------------------------------------------------------------------------------------------------
# Market stalls


PX, YB, YF = 3.75, -1.9, 1.75  # post positions
YS = [-2.45, -1.9, -0.8, 0.4, 1.75, 2.4, 3.0]  # awning samples front to back


def roof_z(y):
    return 8.55 - 0.33 * (y + 2.35)


def cloth_z(x, y):
    z = roof_z(y)
    k = 1 - 0.7 * min(abs(x) / PX, 1.0) ** 2
    if YB < y < YF:
        z -= 0.22 * math.sin(math.pi * (y - YB) / (YF - YB)) * k
    elif y >= YF:
        z -= 0.12 * (y - YF) ** 2
    return z + 0.1


def market_stall(name, stripe_color, seed):
    """The shared frame of a market stall: posts, counter, back rail and shelf, striped awning with scalloped
    valances. Returns the model and a dict of its parts; the goods are added by the caller."""
    m = decor(name, "Stall", "Town")
    posts = m.part("Posts", TIMBER, "Wood", sharp=40)
    planks = m.part("Planks", WOOD, "WoodPlanks", sharp=40)
    stripe = m.part("Stripes", stripe_color, "Fabric", sharp=50)
    cream = m.part("Cream", CREAM, "Fabric", sharp=50)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    for x in (-PX, PX):
        for y in (YB, YF):
            top = roof_z(y) - 0.25
            vs = posts.box((0.42, 0.42, top + 0.1), (x, y, (top - 0.1) / 2), bevel=0.05, segments=1)
            crook(vs, 0.4, seed + int(x * 10 + y * 3))
        beam(posts, (x, -2.45, roof_z(-2.45) - 0.12), (x, 3.0, roof_z(3.0) - 0.12), 0.26, 0.26)
        sx = -1 if x > 0 else 1
        beam(posts, (x, YF, roof_z(YF) - 1.35), (x + sx * 0.95, YF, roof_z(YF) - 0.3), 0.18, 0.2, up=(0, 1, 0))
    for y in (YB, YF):
        beam(posts, (-4.05, y, roof_z(y) - 0.42), (4.05, y, roof_z(y) - 0.42), 0.3, 0.34)
    beam(posts, (-PX, YB + 0.05, 5.6), (PX, YB + 0.05, 5.6), 0.2, 0.22)  # back rail for hanging goods
    # counter
    planks.box((7.1, 1.75, 0.2), (0, 1.2, 2.95), bevel=0.04, segments=1)
    for i in range(8):
        vs = planks.box((0.84, 0.14, 2.65), (-3.06 + i * 0.875, 1.92, 1.45), bevel=0.03, segments=1)
        crook(vs, 0.4, seed + i, jitter=0.008)
    posts.box((6.9, 0.05, 2.6), (0, 1.83, 1.45))  # dark backing seen through the gaps
    for s in (-1, 1):
        planks.box((0.14, 1.5, 2.65), (s * 3.42, 1.2, 1.45), bevel=0.03, segments=1)
        posts.box((0.28, 0.28, 2.85), (s * 3.42, 1.92, 1.4), bevel=0.04, segments=1)
    beam(posts, (-3.4, 2.02, 2.68), (3.4, 2.02, 2.68), 0.12, 0.22)
    beam(posts, (-3.4, 2.02, 0.3), (3.4, 2.02, 0.3), 0.12, 0.22)
    # back shelf
    planks.box((6.6, 0.9, 0.14), (0, -1.4, 2.4), bevel=0.03, segments=1)
    for s in (-1, 1):
        for y in (-1.75, -1.05):
            posts.box((0.18, 0.18, 2.35), (s * 3.1, y, 1.17))
    # awning: alternating stripes, each a slightly sagging strip
    n = 11
    x0, x1 = -4.3, 4.3
    w = (x1 - x0) / n
    th = 0.07
    for i in range(n):
        part = stripe if i % 2 == 0 else cream
        xa, xb = x0 + i * w, x0 + (i + 1) * w
        rings = []
        for y in YS:
            za, zb = cloth_z(xa, y), cloth_z(xb, y)
            rings.append([V(xa, y, za), V(xb, y, zb), V(xb, y, zb - th), V(xa, y, za - th)])
        part.loft(rings)
        # scalloped valance under the front edge
        xm = (xa + xb) / 2
        hw = w / 2
        outline = [(-hw, 0.0), (hw, 0.0)] + [(hw * math.cos(a), -0.3 + 0.3 * math.sin(a))
                                             for a in [-math.pi * k / 4 for k in range(5)]]
        part.plate(outline, 0.05, at=(xm, YS[-1] + 0.03, cloth_z(xm, YS[-1]) - th * 0.5), r=(4, 0, 0))
    slope = math.degrees(math.atan(0.33))
    for s, part in ((-1, stripe), (1, stripe)):  # side valances
        x = s * (x1 + 0.02)
        for k in range(6):
            ya = G.lerp(YS[0], YS[-1], k / 6)
            yb = G.lerp(YS[0], YS[-1], (k + 1) / 6)
            ym = (ya + yb) / 2
            hw = (yb - ya) / 2
            outline = [(-hw, 0.0), (hw, 0.0)] + [(hw * math.cos(a), -0.25 + 0.22 * math.sin(a))
                                                 for a in [-math.pi * j / 4 for j in range(5)]]
            part.plate(outline, 0.05, at=(x, ym, cloth_z(x1, ym) - th * 0.5), r=(0, slope, 90))
    # hooks on the back rail and front beam
    for x in (-2.4, -0.8, 0.8, 2.4):
        iron.tube([V(x, YB + 0.17, 5.68), V(x, YB + 0.3, 5.55), V(x, YB + 0.3, 5.35), V(x, YB + 0.2, 5.28)],
                  0.035, segments=5)
    m.collider((7.1, 1.8, 3.05), (0, 1.2, 1.525))
    for x in (-PX, PX):
        for y in (YB, YF):
            m.collider((0.45, 0.45, roof_z(y) - 0.15), (x, y, (roof_z(y) - 0.15) / 2))
    m.collider((8.6, 5.6, 0.3), (0, 0.27, cloth_z(0, 0.27)), r=(-slope, 0, 0))
    return m, dict(posts=posts, planks=planks, stripe=stripe, cream=cream, iron=iron)


def basket(part, at, r=0.7, h=0.45, segments=10):
    """A wicker bowl filled to just under the rim (the goods sit on top)."""
    part.lathe([(0.0, 0.0), (r * 0.72, 0.0), (r * 0.95, h * 0.6), (r, h), (r * 1.07, h * 1.02), (r * 1.03, h * 1.14),
                (r * 0.93, h * 1.06), (0.0, h * 0.86)], at, segments=segments)


def heap(part, at, r, fr, seed, layers=((0.6, 6), (0.24, 3), (0.0, 1)), lumpy=0.0):
    """A heap of round goods (fruit, onions) on a basket of radius r, fruit radius fr."""
    rng = random.Random(seed)
    at = V(at)
    for li, (rr, n) in enumerate(layers):
        ph = rng.uniform(0, TAU)
        for k in range(n):
            a = ph + TAU * k / n
            p = at + V(math.cos(a) * r * rr, math.sin(a) * r * rr, fr * (0.75 + 0.85 * li))
            vs = part.ball((fr * rng.uniform(0.92, 1.08),) * 2 + (fr * 0.92,), p, segments=6, rings=4)
            if lumpy:
                part.jitter(vs, fr * lumpy, seed=seed * 31 + li * 7 + k)


def market_stall_red():
    m, P = market_stall("MarketStallRed", RED, 1)
    wicker = m.part("Baskets", (178, 130, 74), "Fabric", sharp=60)
    apples = m.part("Apples", (204, 40, 44), "SmoothPlastic", sharp=80)
    oranges = m.part("Oranges", (242, 140, 40), "SmoothPlastic", sharp=80)
    greens = m.part("Greens", (112, 170, 70), "SmoothPlastic", sharp=80)
    plums = m.part("Plums", (110, 56, 120), "SmoothPlastic", sharp=80)
    ct = 3.05
    for x, part, fr, seed in ((-2.55, apples, 0.17, 1), (-0.85, oranges, 0.18, 2), (0.85, plums, 0.13, 3)):
        basket(wicker, (x, 1.2, ct), r=0.68, h=0.4)
        heap(part, (x, 1.2, ct + 0.32), 0.68, fr, seed,
             layers=((0.62, 7), (0.26, 3), (0.0, 1)) if fr < 0.15 else ((0.6, 6), (0.24, 3), (0.0, 1)))
    for k in range(4):  # leaves on a few apples
        greens.plate([(0.0, 0.0), (0.06, 0.05), (0.0, 0.16), (-0.06, 0.05)], 0.02,
                     at=(-2.55 + 0.2 * math.cos(k * 1.7), 1.2 + 0.2 * math.sin(k * 1.7), ct + 0.74), r=(60, 0, k * 70))
    # a crate of cabbages and a bunch of carrots
    crate(P["planks"], P["posts"], P["iron"], (2.5, 1.15, ct), (1.25, 1.1, 0.5), braces=False, nails=False, lid=False)
    for k, (dx, dy) in enumerate(((-0.28, -0.22), (0.28, -0.2), (-0.25, 0.25), (0.3, 0.22))):
        vs = greens.ball(0.3, (2.5 + dx, 1.15 + dy, ct + 0.55), segments=8, rings=5)
        greens.jitter(vs, 0.03, seed=k)
    for k in range(5):
        a = math.radians(-20 + k * 9)
        base = V(1.65 + k * 0.1, 1.85, ct + 0.1)
        d = V(math.cos(a), -0.15, -0.02)
        oranges.horn(base, d, 0.6, 0.07, segments=6, steps=3)
        greens.horn(base, -d + V(0, 0, 0.3), 0.35, 0.05, segments=4, steps=2)
    # on the ground in front: a crate of pumpkins and a basket of apples
    crate(P["planks"], P["posts"], P["iron"], (-2.75, 2.85, 0), (1.5, 1.2, 0.8), yaw=-6, braces=False, nails=False,
          lid=False)
    for k, (dx, dy) in enumerate(((-0.35, -0.05), (0.38, 0.05))):
        p = V(-2.75 + dx, 2.85 + dy, 1.05)
        vs = oranges.ball((0.42, 0.42, 0.32), p, segments=8, rings=5)
        oranges.bend(vs, lambda co, p=p: V(co.x - p.x, co.y - p.y, 0) * 0.06 * math.sin(math.atan2(co.y - p.y, co.x - p.x) * 8))
        greens.cylinder(0.05, 0.04, p + V(0, 0, 0.28), p + V(0.05, 0, 0.45), segments=5)
    basket(wicker, (2.7, 2.75, 0), r=0.6, h=0.55)
    heap(apples, (2.7, 2.75, 0.45), 0.6, 0.16, 7, layers=((0.55, 6), (0.0, 1)))
    # a garlic string hanging from the front beam
    for k in range(5):
        P["cream"].ball((0.14, 0.14, 0.12), (-3.3, YF + 0.05, roof_z(YF) - 0.85 - k * 0.28), segments=6, rings=4)
    P["iron"].tube([V(-3.3, YF + 0.05, roof_z(YF) - 0.45), V(-3.3, YF + 0.05, roof_z(YF) - 2.0)], 0.02, segments=4)
    return m


def market_stall_blue():
    m, P = market_stall("MarketStallBlue", BLUE, 2)
    cols = [m.part("ClothPurple", (126, 72, 166), "Fabric", sharp=60),
            m.part("ClothGold", (226, 172, 62), "Fabric", sharp=60),
            m.part("ClothTeal", (52, 150, 148), "Fabric", sharp=60),
            m.part("ClothRose", (214, 104, 124), "Fabric", sharp=60), P["cream"]]
    ct = 3.05
    # bolts of cloth lying on the counter, a pyramid of five
    order = [0, 2, 1, 3, 4]
    spots = [(-3.0, 0.28), (-2.42, 0.28), (-1.84, 0.28), (-2.71, 0.76), (-2.13, 0.76)]
    for k, (x, z) in enumerate(spots):
        c = V(x, 1.2, ct + z)
        cols[order[k]].cylinder(0.28, 0.28, c - V(0, 0.72, 0), c + V(0, 0.72, 0), segments=12)
        P["posts"].cylinder(0.08, 0.08, c - V(0, 0.8, 0), c + V(0, 0.8, 0), segments=6)
    # folded stacks
    rng = random.Random(5)
    for sx in (-0.4, 1.0):
        z = ct
        for k in range(5):
            h = rng.uniform(0.14, 0.2)
            cols[(k * 2 + (1 if sx > 0 else 0)) % 5].box((1.05, 0.85, h), (sx + rng.uniform(-0.05, 0.05), 1.2, z + h / 2),
                                                         r=(0, 0, rng.uniform(-6, 6)), bevel=0.05, segments=1)
            z += h
    # spools of thread
    for k, x in enumerate((2.2, 2.55, 2.9)):
        P["posts"].lathe([(0.0, 0.0), (0.16, 0.0), (0.16, 0.05), (0.09, 0.07), (0.09, 0.33), (0.16, 0.35),
                          (0.16, 0.4), (0.0, 0.4)], (x, 1.3, ct), segments=8)
        cols[k].cylinder(0.13, 0.13, (x, 1.3, ct + 0.07), (x, 1.3, ct + 0.33), segments=8)
    # drapes hanging from the back rail
    for k, x in enumerate((-2.3, 0.0, 2.3)):
        cloth(cols[(k + 2) % 5 if k != 1 else 0], x - 1.0, x + 1.0, 5.68, 3.3 + 0.2 * (k % 2), YB + 0.22,
              lambda xx, t, k=k: 0.13 * math.sin(xx * 6.5 + k) * (0.4 + 0.6 * t), nx=12, nz=4, thick=0.05)
        P["posts"].cylinder(0.05, 0.05, (x - 1.05, YB + 0.18, 5.72), (x + 1.05, YB + 0.18, 5.72), segments=6)
    # a rolled rug leaning on the right front post, banded
    a, b = V(4.55, 2.35, 0.12), V(4.2, 2.02, 3.6)
    cols[3].cylinder(0.34, 0.34, a, b, segments=12)
    for t in (0.12, 0.5, 0.88):
        P["cream"].cylinder(0.36, 0.36, a.lerp(b, t) - (b - a).normalized() * 0.1, a.lerp(b, t) + (b - a).normalized() * 0.1,
                            segments=12)
    # a short stack of rugs on the ground at the left
    for k in range(3):
        cols[(k + 1) % 4].box((1.8, 1.3, 0.18), (-2.9, 2.85, 0.09 + k * 0.19), r=(0, 0, -8 + k * 7), bevel=0.06, segments=1)
    return m


def market_stall_green():
    m, P = market_stall("MarketStallGreen", GREEN, 3)
    clay = m.part("Clay", (186, 98, 62), "SmoothPlastic", sharp=50)
    glaze = m.part("Glaze", (54, 128, 146), "SmoothPlastic", sharp=50, reflectance=0.05)
    steel = m.part("Steel", STEEL, "Metal", sharp=35)
    handles = m.part("Handles", (182, 140, 92), "Wood", sharp=40)
    ct = 3.05
    # pots on the counter: jugs, vases, stacked bowls
    pots = [
        (clay, -3.0, [(0.0, 0.0), (0.22, 0.0), (0.34, 0.25), (0.36, 0.5), (0.22, 0.85), (0.16, 0.95), (0.2, 1.05),
                      (0.14, 1.05), (0.0, 0.9)]),
        (glaze, -2.3, [(0.0, 0.0), (0.18, 0.0), (0.3, 0.3), (0.3, 0.55), (0.14, 0.95), (0.13, 1.3), (0.2, 1.42),
                       (0.12, 1.42), (0.0, 1.2)]),
        (clay, -1.55, [(0.0, 0.0), (0.3, 0.0), (0.42, 0.2), (0.44, 0.42), (0.36, 0.62), (0.38, 0.7), (0.3, 0.7),
                       (0.0, 0.55)]),
        (glaze, 1.7, [(0.0, 0.0), (0.16, 0.0), (0.26, 0.2), (0.27, 0.5), (0.16, 0.72), (0.18, 0.8), (0.12, 0.8),
                      (0.0, 0.65)]),
        (clay, 2.35, [(0.0, 0.0), (0.2, 0.0), (0.32, 0.35), (0.3, 0.75), (0.12, 1.05), (0.1, 1.3), (0.17, 1.38),
                      (0.1, 1.38), (0.0, 1.1)]),
        (glaze, 3.0, [(0.0, 0.0), (0.22, 0.0), (0.33, 0.25), (0.34, 0.5), (0.24, 0.7), (0.26, 0.78), (0.2, 0.78),
                      (0.0, 0.6)]),
    ]
    for part, x, prof in pots:
        part.lathe(prof, (x, 1.2, ct), segments=10)
    clay.tube([V(-3.0 + 0.28, 1.2, ct + 0.85), V(-3.0 + 0.5, 1.2, ct + 0.75), V(-3.0 + 0.48, 1.2, ct + 0.4),
               V(-3.0 + 0.32, 1.2, ct + 0.3)], 0.05, segments=5)
    for k in range(4):  # stacked bowls
        z = ct + k * 0.17
        (clay if k % 2 else glaze).lathe([(0.0, 0.0), (0.25, 0.0), (0.5, 0.18), (0.56, 0.24), (0.5, 0.24),
                                          (0.0, 0.12)], (-0.45, 1.2, z), segments=12)
    for k, x in enumerate((0.45, 0.85)):  # small cups
        clay.lathe([(0.0, 0.0), (0.12, 0.0), (0.16, 0.28), (0.12, 0.28), (0.0, 0.2)], (x, 1.45, ct), segments=8)
        glaze.lathe([(0.0, 0.0), (0.12, 0.0), (0.16, 0.28), (0.12, 0.28), (0.0, 0.2)], (x, 0.95, ct), segments=8)
    # big jars on the ground in front
    for x, part, s in ((-2.85, clay, 1.0), (-2.1, glaze, 0.8)):
        part.lathe([(0.0, 0.0), (0.3 * s, 0.0), (0.55 * s, 0.3 * s), (0.68 * s, 0.85 * s), (0.58 * s, 1.45 * s),
                    (0.3 * s, 1.8 * s), (0.26 * s, 2.0 * s), (0.36 * s, 2.1 * s), (0.28 * s, 2.12 * s),
                    (0.0, 1.95 * s)], (x, 2.85, 0), segments=12)
    for sx in (-1, 1):
        clay.tube([V(-2.85 + sx * 0.32, 2.85, 1.85), V(-2.85 + sx * 0.6, 2.85, 1.9), V(-2.85 + sx * 0.62, 2.85, 1.55),
                   V(-2.85 + sx * 0.55, 2.85, 1.35)], 0.06, segments=5)
    # tools hanging on the back rail: hammer, saw, shovel, pick
    hz = 5.3
    yb = YB + 0.3
    x = -2.4  # hammer
    handles.cylinder(0.06, 0.06, (x, yb, hz), (x, yb, hz - 1.3), segments=6)
    steel.box((0.5, 0.16, 0.18), (x, yb, hz - 1.35), bevel=0.03, segments=1)
    x = -0.8  # saw
    handles.box((0.22, 0.12, 0.34), (x, yb, hz - 0.15), bevel=0.03, segments=1)
    steel.plate([(0.0, 0.0), (0.2, 0.0), (0.04, -1.4), (-0.12, -1.4), (-0.12, 0.0)], 0.03, at=(x, yb, hz - 0.3))
    x = 0.8  # shovel
    handles.cylinder(0.06, 0.06, (x, yb, hz + 0.1), (x, yb, hz - 1.6), segments=6)
    handles.box((0.34, 0.1, 0.08), (x, yb, hz + 0.12), bevel=0.02, segments=1)
    steel.plate([(-0.3, 0.0), (0.3, 0.0), (0.3, -0.55), (0.0, -0.8), (-0.3, -0.55)], 0.04, at=(x, yb, hz - 1.6))
    x = 2.4  # pickaxe
    handles.cylinder(0.06, 0.06, (x, yb, hz), (x, yb, hz - 1.5), segments=6)
    for s in (-1, 1):
        steel.horn(V(x, yb, hz - 1.5), V(s, 0, 0.15), 0.6, 0.08, curve=(0, 0, -0.18), segments=5, steps=4)
    # a barrel of tool handles by the right of the counter
    barrel(handles, P["iron"], P["posts"], (3.0, 2.75, 0), height=1.8, radius=0.62, bands=(0.12, 0.88))
    for k, (dx, dy, tilt) in enumerate(((-0.2, -0.15, 8), (0.18, 0.1, -10), (0.05, -0.2, 4))):
        base = V(3.0 + dx, 2.75 + dy, 1.0)
        top = base + V(math.sin(math.radians(tilt)) * 2.4, 0.15, 2.4)
        handles.cylinder(0.06, 0.06, base, top, segments=6)
        if k == 0:  # a rake head
            steel.box((0.7, 0.1, 0.08), top, bevel=0.01, segments=1)
            for j in range(5):
                steel.horn(top + V(-0.3 + j * 0.15, 0, 0), (0, 0.4, -1), 0.25, 0.03, segments=3, steps=1)
        elif k == 1:  # a spade blade
            steel.plate([(-0.25, 0.0), (0.25, 0.0), (0.25, 0.5), (-0.25, 0.5)], 0.04, at=top + V(0, 0, -0.0))
        else:  # a broom of straw
            P["cream"].lathe([(0.12, 0.0), (0.35, 0.6), (0.0, 0.7)], top - V(0, 0, 0.0), top + V(0, 0, 0.7),
                             segments=8)
    return m


# --------------------------------------------------------------------------------------------------------------------
# Lamp posts


def lamp_wood():
    m = decor("LampPostWood", "Lamp", "Village")
    timber = m.part("Timber", TIMBER, "Wood", sharp=40)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    glass = m.part("Glass", LAMP, "Neon", smooth=False, glow={"range": 18, "brightness": 1.2})
    stones = m.part("Stones", STONE, "Slate", sharp=35)
    vs = timber.box((0.5, 0.5, 8.9), (0, 0, 4.25), bevel=0.06, segments=1)
    crook(vs, 0.8, 4, jitter=0.012)
    timber.lathe([(0.0, 0.0), (0.42, 0.0), (0.42, 0.1), (0.0, 0.42)], (0, 0, 8.7), segments=4, roll=45)
    beam(timber, (0, -0.1, 8.0), (0, 2.1, 8.0), 0.3, 0.34)
    beam(timber, (0, 0.2, 6.75), (0, 1.35, 7.85), 0.22, 0.24, up=(1, 0, 0))
    iron.box((0.56, 0.56, 0.12), (0, 0, 7.92), bevel=0.02, segments=1)
    iron.box((0.56, 0.56, 0.12), (0, 0, 6.6), bevel=0.02, segments=1)
    for z in (6.6, 7.92):
        nail(iron, (0, 0.28, z), (0, 1, 0))
    iron.tube([V(0, 1.9, 7.83), V(0, 1.9, 7.6), V(0, 1.98, 7.52), V(0, 2.04, 7.6)], 0.04, segments=5)
    lantern(iron, glass, (0, 1.9, 7.55), w=0.75, body=0.95)
    for k, (x, y, s) in enumerate(((0.55, 0.3, 0.38), (-0.5, 0.4, 0.32), (0.1, -0.6, 0.36), (-0.5, -0.4, 0.28),
                                   (0.6, -0.35, 0.25))):
        rock(stones, (x, y, s * 0.3), s, seed=k)
    m.collider((0.6, 0.6, 8.9), (0, 0, 4.45))
    return m


def lamp_iron():
    m = decor("LampPostIron", "Lamp", "Town")
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    glass = m.part("Glass", LAMP, "Neon", smooth=False, glow={"range": 20, "brightness": 1.3})
    stone = m.part("Footing", STONE, "Slate", sharp=35)
    stone.box((1.4, 1.4, 0.45), (0, 0, 0.125), bevel=0.06, segments=1)
    iron.lathe([(0.0, 0.0), (0.58, 0.0), (0.58, 0.22), (0.48, 0.3), (0.45, 0.62), (0.32, 0.75), (0.3, 1.25),
                (0.22, 1.42), (0.17, 1.6), (0.0, 1.6)], (0, 0, 0.35), segments=8, roll=22.5)
    iron.lathe([(0.0, 0.0), (0.17, 0.0), (0.13, 1.0), (0.13, 6.4), (0.0, 6.4)], (0, 0, 1.9), segments=8, roll=22.5)
    for z in (1.95, 4.6, 8.0):
        iron.torus(0.19, 0.06, (0, 0, z), segments=10, sides=4)
    beam(iron, (-0.75, 0, 7.6), (0.75, 0, 7.6), 0.09, 0.09, bevel=0.015)  # lamplighter's ladder rest
    for s in (-1, 1):
        iron.ball(0.09, (s * 0.78, 0, 7.6), segments=6, rings=4)
        scroll(iron, (s * 0.35, 0, 7.92), V(s, 0, 0), V(0, 0, -1), 0.25, turns=0.9, start=math.pi, r=0.035,
               up=V(0, 1, 0))
    iron.lathe([(0.0, 0.0), (0.14, 0.0), (0.2, 0.15), (0.42, 0.32), (0.45, 0.4), (0.0, 0.4)], (0, 0, 8.2),
               segments=6)
    lantern(iron, glass, (0, 0, 10.45), w=0.95, body=1.1, ring=False, sides=6)
    iron.ball(0.1, (0, 0, 10.5), segments=6, rings=4)
    iron.lathe([(0.0, 0.0), (0.06, 0.0), (0.0, 0.45)], (0, 0, 10.55), segments=6)
    m.collider((0.9, 0.9, 10.6), (0, 0, 5.3))
    return m


def lamp_ornate():
    m = decor("LampPostOrnate", "Lamp", "City")
    marble = m.part("Marble", MARBLE, "Marble", sharp=35)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    gold = m.part("Gold", GOLD, "Metal", sharp=35)
    glass = m.part("Glass", LAMP, "Neon", smooth=False, glow={"range": 24, "brightness": 1.4})
    marble.box((1.7, 1.7, 0.4), (0, 0, 0.1), bevel=0.06, segments=1)
    marble.box((1.35, 1.35, 1.0), (0, 0, 0.8), bevel=0.06, segments=1)
    marble.box((1.6, 1.6, 0.22), (0, 0, 1.38), bevel=0.05, segments=1)
    gold.box((0.7, 0.05, 0.5), (0, 0.7, 0.8), bevel=0.02, segments=1)
    gold.box((0.7, 0.05, 0.5), (0, -0.7, 0.8), bevel=0.02, segments=1)
    iron.lathe([(0.0, 0.0), (0.5, 0.0), (0.5, 0.18), (0.36, 0.3), (0.3, 0.75), (0.22, 0.95), (0.2, 1.2),
                (0.0, 1.2)], (0, 0, 1.49), segments=8, roll=22.5)
    iron.lathe([(0.0, 0.0), (0.2, 0.0), (0.16, 1.2), (0.15, 8.0), (0.0, 8.0)], (0, 0, 2.6), segments=8, roll=22.5)
    for z in (2.65, 5.6, 10.45):
        gold.torus(0.2, 0.06, (0, 0, z), segments=10, sides=4)
    # cross arms curling out to both sides, a lantern hanging from each
    for s in (-1, 1):
        pts = [V(s * 0.12, 0, 9.85), V(s * 0.6, 0, 10.25), V(s * 1.2, 0, 10.4), V(s * 1.7, 0, 10.25),
               V(s * 1.9, 0, 9.95)]
        iron.tube(pts, 0.075, segments=6, up=(0, 1, 0))
        scroll(iron, V(s * 1.78, 0, 9.82), V(-s, 0, 0), V(0, 0, 1), 0.16, turns=1.1, start=0.0, r=0.05,
               up=V(0, 1, 0))
        scroll(iron, V(s * 0.6, 0, 9.55), V(s, 0, 0), V(0, 0, 1), 0.38, turns=1.0, start=math.pi * 1.0, r=0.05,
               up=V(0, 1, 0))
        gold.ball(0.09, V(s * 1.2, 0, 10.5), segments=6, rings=4)
        iron.cylinder(0.035, 0.035, V(s * 1.62, 0, 10.3), V(s * 1.62, 0, 10.1), segments=5)
        lantern(iron, glass, (s * 1.62, 0, 10.2), w=0.8, body=0.95, roof=gold, trim=gold)
    gold.lathe([(0.0, 0.0), (0.22, 0.0), (0.28, 0.15), (0.14, 0.35), (0.12, 0.45), (0.0, 0.45)], (0, 0, 10.55),
               segments=10)
    gold.ball(0.22, (0, 0, 11.25), segments=10, rings=6)
    gold.lathe([(0.0, 0.0), (0.09, 0.0), (0.0, 0.7)], (0, 0, 11.4), segments=6)
    for k in range(4):
        a = TAU * k / 4 + math.pi / 4
        d = V(math.cos(a), math.sin(a), 0)
        gold.horn(V(0, 0, 10.95) + d * 0.12, d + V(0, 0, 0.9), 0.4, 0.07, curve=d * 0.12, segments=4, steps=3)
    m.collider((1.7, 1.7, 1.5), (0, 0, 0.75))
    m.collider((0.6, 0.6, 10.2), (0, 0, 6.6))
    return m


# --------------------------------------------------------------------------------------------------------------------
# Seats and signs


def bench():
    m = decor("Bench", "Seat", "Any")
    slats = m.part("Slats", WOOD, "WoodPlanks", sharp=40)
    iron = m.part("Iron", IRON, "Metal", sharp=40)
    L = 6.0
    for i, y in enumerate((0.62, 0.21, -0.2, -0.61)):
        slats.box((L, 0.36, 0.14), (0, y, 1.8 - 0.02 * i), bevel=0.045, segments=1)
    for t in (0.15, 0.5, 0.85):
        p = V(0, -0.77, 2.25).lerp(V(0, -1.08, 3.85), t)
        slats.box((L, 0.12, 0.4), p, r=(-12, 0, 0), bevel=0.04, segments=1)
    for s in (-1, 1):
        x = s * 2.5
        iron.tube([V(x, -0.78, 0.05), V(x, -0.72, 0.9), V(x, -0.72, 1.72), V(x, -0.88, 2.4), V(x, -1.08, 3.4),
                   V(x, -1.2, 4.0), V(x, -1.12, 4.25)], 0.08, segments=6, up=(1, 0, 0))
        iron.tube([V(x, 0.82, 0.05), V(x, 0.74, 0.9), V(x, 0.72, 1.72), V(x, 0.72, 2.55)], 0.08, segments=6,
                  up=(1, 0, 0))
        iron.tube([V(x, 0.85, 1.66), V(x, -0.85, 1.66)], 0.07, segments=6, up=(1, 0, 0))
        iron.tube([V(x, -0.95, 2.72), V(x, -0.3, 2.8), V(x, 0.45, 2.8), V(x, 0.85, 2.68)], 0.085, segments=6,
                  up=(1, 0, 0))
        scroll(iron, V(x, 0.85, 2.5), V(0, 1, 0), V(0, 0, 1), 0.2, turns=0.95, start=math.pi * 0.5, r=0.06,
               up=V(1, 0, 0))
        scroll(iron, V(x, 0.0, 1.05), V(0, -1, 0), V(0, 0, 1), 0.42, turns=1.0, start=math.pi * 0.5, r=0.05,
               up=V(1, 0, 0))
        scroll(iron, V(x, -0.95, 3.25), V(0, 1, 0), V(0, 0, -1), 0.3, turns=1.0, start=math.pi * 0.5, r=0.045,
               up=V(1, 0, 0))
        for y in (-0.78, 0.82):
            iron.ball((0.13, 0.2, 0.06), (x, y, 0.04), segments=8, rings=4)
        for y in (0.62, 0.21, -0.2, -0.61):
            nail(iron, (x, y, 1.87), (0, 0, 1), r=0.05)
    m.collider((6.0, 1.8, 1.87), (0, 0, 0.935))
    m.collider((6.0, 0.35, 2.0), (0, -1.05, 3.05), r=(-12, 0, 0))
    return m


def signpost():
    m = decor("Signpost", "Sign", "Village")
    post = m.part("Post", TIMBER, "Wood", sharp=40)
    boards = m.part("Boards", WOOD, "WoodPlanks", sharp=40)
    iron = m.part("Iron", IRON, "Metal")
    stones = m.part("Stones", STONE, "Slate", sharp=35)
    grass = m.part("Grass", GRASS, "Grass", sharp=80)
    vs = post.cylinder(0.3, 0.26, (0, 0, -0.3), (0, 0, 8.2), segments=8, roll=22.5)
    crook(vs, 0.7, 3, jitter=0.012)
    post.lathe([(0.0, 0.0), (0.36, 0.0), (0.38, 0.1), (0.0, 0.5)], (0, 0, 8.15), segments=8, roll=22.5)
    outline = [(-0.6, -0.36), (2.35, -0.36), (2.9, 0.0), (2.35, 0.36), (-0.6, 0.36), (-0.32, 0.0)]
    for k, (z, yaw, side) in enumerate(((7.2, 20, 1), (6.25, 158, -1), (5.3, -62, 1))):
        R = G.rot(0, 0, yaw).to_3x3()
        at = V(0, 0, z) + R @ V(0, side * 0.36, 0)
        vs = boards.plate(outline, 0.16, at=at, r=(0, 0, yaw), bevel=0.03)
        crook(vs, 2.2, 60 + k)
        for dz in (-0.17, 0.17):
            nail(iron, at + R @ V(0.05, side * 0.085, dz), R @ V(0, side, 0), r=0.05)
    for k, (x, y, s) in enumerate(((0.6, 0.2, 0.38), (-0.45, 0.5, 0.33), (-0.2, -0.6, 0.4), (0.5, -0.45, 0.28))):
        rock(stones, (x, y, s * 0.3), s, seed=k + 5)
    tuft(grass, (0.9, 0.7, 0), h=0.8, seed=2)
    tuft(grass, (-0.8, -0.3, 0), h=0.7, seed=4)
    m.collider((0.7, 0.7, 8.5), (0, 0, 4.25))
    return m


def notice_board():
    m = decor("NoticeBoard", "Sign", "Town")
    timber = m.part("Timber", TIMBER, "Wood", sharp=40)
    board = m.part("Board", WOOD, "WoodPlanks", sharp=40)
    roof = m.part("Roof", (122, 80, 52), "WoodPlanks", sharp=40)
    paper = m.part("Paper", (238, 226, 192), "SmoothPlastic", sharp=40)
    ink = m.part("Ink", (88, 64, 50), "SmoothPlastic")
    iron = m.part("Iron", IRON, "Metal")
    wax = m.part("Wax", (178, 34, 40), "SmoothPlastic")
    for s in (-1, 1):
        vs = timber.box((0.5, 0.5, 8.0), (s * 2.75, 0, 3.8), bevel=0.06, segments=1)
        crook(vs, 0.4, 7 + s)
    for k in range(5):
        vs = board.box((5.0, 0.22, 0.72), (0, 0, 2.75 + k * 0.76), bevel=0.03, segments=1)
        crook(vs, 0.3, 20 + k, jitter=0.008)
    for z in (2.3, 6.35):
        beam(timber, (-2.55, 0.06, z), (2.55, 0.06, z), 0.3, 0.26)
    timber.box((5.0, 0.6, 0.12), (0, 0.32, 2.12), bevel=0.03, segments=1)
    for s in (-1, 1):
        beam(timber, (s * 2.2, 0.08, 1.55), (s * 2.2, 0.55, 2.06), 0.12, 0.14, up=(1, 0, 0))
    # roof: tie beam, gable rafters, ridge, a board each side
    beam(timber, (-3.05, 0, 7.6), (3.05, 0, 7.6), 0.3, 0.3)
    slope = math.atan2(0.85, 1.15)
    for s in (-1, 1):
        for x in (-2.75, 2.75):
            beam(timber, (x, s * 1.25, 7.55), (x, 0, 8.55), 0.18, 0.2, up=(1, 0, 0))
        vs = roof.box((6.5, 1.6, 0.14), (0, s * 0.64, 8.25), r=(s * -math.degrees(slope), 0, 0), bevel=0.03, segments=1)
        crook(vs, 0.5, 40 + s)
    timber.cylinder(0.13, 0.13, (-3.3, 0, 8.78), (3.3, 0, 8.78), segments=8)
    # notices
    notes = [(-1.65, 5.35, 1.15, 1.4, -4), (-0.25, 5.6, 1.0, 0.85, 3), (1.3, 5.25, 1.3, 1.5, 6),
             (-1.25, 3.55, 1.25, 1.1, 5), (0.3, 3.65, 0.95, 1.3, -6), (1.75, 3.4, 0.85, 0.95, 2)]
    for k, (x, z, w, h, ang) in enumerate(notes):
        at = V(x, 0.13 + k * 0.004, z)
        paper.box((w, 0.03, h), at, r=(0, ang, 0))
        R = G.rot(0, ang, 0).to_3x3()
        nail(iron, at + R @ V(0, 0.01, h / 2 - 0.12), (0, 1, 0), r=0.06)
        lines = 3 if h > 1.0 else 2
        for j in range(lines):
            ln = w * (0.7 if j < lines - 1 else 0.45)
            ink.box((ln, 0.02, 0.05), at + R @ V(-(w * 0.7 - ln) / 2, 0.02, h / 2 - 0.35 - j * 0.2), r=(0, ang, 0))
        if k in (0, 4):
            wax.ball((0.12, 0.04, 0.12), at + R @ V(w * 0.25, 0.03, -h / 2 + 0.2), segments=8, rings=4)
    # a rolled scroll on the shelf
    paper.cylinder(0.11, 0.11, (-1.2, 0.35, 2.3), (-0.4, 0.4, 2.3), segments=8)
    ink.torus(0.12, 0.02, (-0.8, 0.375, 2.3), r=(0, 90, 0), segments=8, sides=4)
    m.collider((6.0, 0.6, 7.9), (0, 0, 3.95))
    m.collider((6.6, 2.6, 1.1), (0, 0, 8.1))
    return m


# --------------------------------------------------------------------------------------------------------------------
# Farm


def haystack():
    m = decor("Haystack", "Farm", "Village")
    hay = m.part("Hay", HAY, "Grass", sharp=80)
    light = m.part("HayLight", G.shade(HAY, 1.12), "Grass", sharp=80)
    twine = m.part("Twine", ROPE, "Fabric", sharp=70)
    wood = m.part("Wood", TIMBER, "Wood", sharp=40)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    # a big soft stack round a centre pole, with a rope band round its middle
    hay_pile(hay, light, (0, -0.3, 0), 3.0, 3.0, 4.5, seed=3, layers=(0.04, 0.22, 0.4, 0.57, 0.73), straws=12)
    wood.cylinder(0.13, 0.1, (0.05, -0.3, 3.5), (0.2, -0.38, 6.0), segments=6)
    wood.ball(0.15, (0.2, -0.38, 6.02), segments=6, rings=4)
    twine.torus(0.32, 0.06, (0.08, -0.3, 4.4), segments=10, sides=4)
    # two bales with twine, one stacked on the other
    for k, (c, yaw) in enumerate(((V(2.45, 2.4, 0.55), 20), (V(2.35, 2.45, 1.64), -6))):
        vs = light.box((2.0, 1.15, 1.08), c, r=(0, 0, yaw), bevel=0.15, segments=2)
        light.jitter(vs, 0.03, seed=k)
        R = G.rot(0, 0, yaw).to_3x3()
        for dx in (-0.5, 0.5):
            twine.box((0.08, 1.22, 1.15), c + R @ V(dx, 0, 0), r=(0, 0, yaw), bevel=0.03, segments=1)
    # a pitchfork leaning on the stack, tines up
    a, b = V(-3.75, 1.75, 0.0), V(-2.3, 1.0, 3.0)
    wood.cylinder(0.07, 0.07, a, b, segments=6)
    d = (b - a).normalized()
    side = d.cross(V(0, 0, 1)).normalized()
    beam(iron, b - side * 0.3, b + side * 0.3, 0.08, 0.08, up=d, bevel=0.01)
    for k in range(3):
        iron.horn(b + side * (k - 1) * 0.26, d, 0.75, 0.045, curve=-side.cross(d) * 0.1, segments=4, steps=3)
    m.collider((5.6, 5.6, 2.6), (0, -0.3, 1.3))
    m.collider((3.6, 3.6, 2.0), (0, -0.3, 3.4))
    m.collider((2.4, 1.9, 2.2), (2.4, 2.42, 1.1), r=(0, 0, 10))
    return m


def wood_pile():
    m = decor("WoodPile", "Farm", "Village")
    bark = m.part("Bark", TIMBER, "Wood", sharp=40)
    grain = m.part("EndGrain", ENDGRAIN, "Wood", sharp=40)
    rings = m.part("Rings", G.shade(ENDGRAIN, 0.78), "Wood", sharp=40)
    iron = m.part("Iron", STEEL, "Metal", sharp=35)
    rng = random.Random(6)
    for x in (-1.7, 1.7):  # runners
        bark.cylinder(0.2, 0.2, (x, -1.4, 0.18), (x, 1.4, 0.18), segments=6)
    r = 0.38
    rows = [5, 4, 5, 4]
    for ri, n in enumerate(rows):
        z = 0.38 + r + ri * r * 1.72
        for k in range(n):
            x = (k - (n - 1) / 2) * r * 2.02 + (0.0 if ri % 2 == 0 else rng.uniform(-0.05, 0.05))
            rr = r * rng.uniform(0.85, 1.05)
            y0, y1 = -1.2 + rng.uniform(-0.15, 0.15), 1.2 + rng.uniform(-0.15, 0.15)
            vs = bark.cylinder(rr, rr, (x, y0, z), (x, y1, z), segments=7, roll=rng.uniform(0, 50))
            bark.jitter(vs, 0.03, seed=ri * 10 + k)
            for y, s in ((y1, 1), (y0, -1)):
                grain.cylinder(rr * 0.88, rr * 0.88, (x, y - s * 0.02, z), (x, y + s * 0.025, z), segments=7)
                if s > 0:  # growth rings on the front ends
                    rings.cylinder(rr * 0.3, rr * 0.3, (x, y + s * 0.02, z), (x, y + s * 0.035, z), segments=5)
    for s in (-1, 1):  # stakes holding the ends
        for y in (-0.8, 0.8):
            vs = bark.cylinder(0.13, 0.11, (s * 2.25, y, -0.3), (s * 2.25, y, 3.0), segments=6)
            crook(vs, 2.0, int(y * 10) + s)
    # chopping block with an axe and some kindling
    c = V(2.3, 2.4, 0)
    bark.lathe([(0.0, 0.0), (0.82, 0.0), (0.72, 0.15), (0.68, 1.1), (0.0, 1.1)], c, segments=10)
    grain.cylinder(0.66, 0.66, c + V(0, 0, 1.08), c + V(0, 0, 1.13), segments=10)
    rings.cylinder(0.2, 0.2, c + V(0, 0, 1.12), c + V(0, 0, 1.14), segments=6)
    ha, hb = c + V(-0.05, 0.1, 1.2), c + V(-1.2, 0.75, 2.35)
    grain.cylinder(0.07, 0.07, ha, hb, segments=6)
    hd = (hb - ha).normalized()
    side = hd.cross(V(0, 0, 1)).normalized()
    out = side.cross(hd).normalized()  # in the handle's plane, pointing down into the block
    if out.z > 0:
        out = -out
    iron.plate([(-0.14, -0.05), (0.14, -0.05), (0.24, 0.45), (-0.24, 0.45)], 0.09, at=ha + hd * 0.12,
               r=basis(hd, side, out))
    for k, (x, y, yaw) in enumerate(((1.0, 2.9, 30), (1.4, 3.4, -50), (3.2, 1.6, 80))):
        grain.plate([(-0.25, 0.0), (0.25, 0.0), (0.0, 0.3)], 0.6, at=(x, y, 0.0), r=(0, 0, yaw))
    m.collider((4.9, 2.7, 3.1), (0, 0, 1.55))
    m.collider((1.6, 1.6, 1.15), (2.3, 2.4, 0.575))
    return m


def trough():
    m = decor("Trough", "Farm", "Village")
    planks = m.part("Planks", WOOD, "WoodPlanks", sharp=40)
    timber = m.part("Timber", TIMBER, "Wood", sharp=40)
    iron = m.part("Iron", IRON, "Metal", sharp=35)
    water = m.part("Water", (70, 140, 180), "Glass", transparency=0.15, smooth=False)
    grass = m.part("Grass", GRASS, "Grass", sharp=80)
    for s in (-1, 1):  # sides lean out a little
        for k, z in enumerate((0.95, 1.55)):
            vs = planks.box((5.4, 0.16, 0.6), (0, s * (0.82 + (z - 0.95) * 0.1), z), r=(s * -6, 0, 0), bevel=0.03, segments=1)
            crook(vs, 0.4, k + s * 5)
        planks.box((0.16, 1.7, 1.25), (s * 2.6, 0, 1.25), bevel=0.03, segments=1)
    planks.box((5.3, 1.6, 0.16), (0, 0, 0.72), bevel=0.03, segments=1)
    water.box((5.05, 1.6, 0.9), (0, 0, 1.25))
    for x in (-1.85, 1.85):  # iron bands
        iron.box((0.16, 1.98, 0.08), (x, 0, 0.63), bevel=0.015, segments=1)
        for s in (-1, 1):
            iron.box((0.16, 0.07, 1.3), (x, s * 0.97, 1.25), r=(s * -6, 0, 0), bevel=0.015, segments=1)
            nail(iron, (x, s * 1.02, 1.55), (0, s, 0), r=0.045)
            nail(iron, (x, s * 0.98, 0.95), (0, s, 0), r=0.045)
    for s in (-1, 1):  # trestle legs
        for y in (-1, 1):
            beam(timber, (s * 2.1, y * 0.95, 0.0), (s * 2.1, y * 0.55, 0.72), 0.24, 0.24, up=(1, 0, 0))
        beam(timber, (s * 2.1, -0.8, 0.3), (s * 2.1, 0.8, 0.3), 0.18, 0.2, up=(0, 0, 1))
    # a bucket beside it
    c = V(3.4, 0.9, 0)
    planks.lathe([(0.0, 0.0), (0.38, 0.0), (0.46, 0.8), (0.4, 0.8), (0.32, 0.1), (0.0, 0.1)], c, segments=12)
    water.cylinder(0.38, 0.38, c + V(0, 0, 0.3), c + V(0, 0, 0.62), segments=10)
    for z, r in ((0.12, 0.39), (0.66, 0.45)):
        hoop(iron, c + V(0, 0, z), r - 0.03, r + 0.03, 0.08, segments=12)
    iron.tube([c + V(0.46 * math.cos(a), 0.46 * math.sin(a) * 0.3, 0.75 + 0.2 * math.sin(a)) for a in
               [math.pi * k / 8 for k in range(9)]], 0.03, segments=5)
    for k, (x, y) in enumerate(((-2.4, 1.1), (2.3, -1.15), (0.5, 1.2), (-1.3, -1.2))):
        tuft(grass, (x, y, 0), h=0.75, seed=k + 50)
    m.collider((5.5, 2.0, 1.95), (0, 0, 0.975))
    m.collider((1.0, 1.0, 0.85), (3.4, 0.9, 0.425))
    return m


def scarecrow():
    m = decor("Scarecrow", "Farm", "Village")
    post = m.part("Post", TIMBER, "Wood", sharp=40)
    shirt = m.part("Shirt", (174, 70, 56), "Fabric", sharp=70)
    patch = m.part("Patches", (70, 104, 150), "Fabric", sharp=60)
    pants = m.part("Trousers", (118, 96, 70), "Fabric", sharp=70)
    head = m.part("Head", BURLAP, "Fabric", sharp=70)
    dark = m.part("Dark", (34, 30, 34), "SmoothPlastic", sharp=60)
    straw = m.part("Straw", HAY, "Grass", sharp=80)
    hat = m.part("Hat", (204, 172, 104), "Fabric", sharp=60)
    twine = m.part("Twine", ROPE, "Fabric", sharp=70)
    beak = m.part("Beak", (236, 170, 54), "SmoothPlastic")
    vs = post.cylinder(0.17, 0.15, (0, 0, -0.3), (0, 0, 7.0), segments=6)
    crook(vs, 1.0, 2)
    vs = post.cylinder(0.14, 0.13, (-2.5, 0, 5.62), (2.5, 0, 5.55), segments=6)
    crook(vs, 1.2, 3)
    twine.torus(0.22, 0.04, (0, 0, 5.6), r=(90, 45, 0), segments=8, sides=4)
    twine.torus(0.22, 0.04, (0, 0, 5.6), r=(90, -45, 0), segments=8, sides=4)
    # shirt with sleeves along the crossbar, a patch on the front
    shirt.loft([ellipse_ring(z, rx, ry, n=14, wobble=lambda a, z=z: 1 + 0.05 * math.sin(a * 5 + z * 3))
                for z, rx, ry in ((3.55, 0.7, 0.42), (3.7, 0.66, 0.4), (4.4, 0.62, 0.38), (5.2, 0.68, 0.4),
                                  (5.65, 0.6, 0.36), (5.85, 0.3, 0.24))])
    for s in (-1, 1):
        shirt.tube([V(s * 0.4, 0, 5.55), V(s * 1.1, 0, 5.62), V(s * 1.7, 0, 5.55), V(s * 2.0, 0, 5.45)],
                   [0.32, 0.3, 0.28, 0.33], segments=8)
        for k in range(5):  # straw poking out of the cuff
            a = TAU * k / 5
            d = V(s * 1.0, math.cos(a) * 0.5, math.sin(a) * 0.5 - 0.5)
            straw.horn(V(s * 1.98, math.cos(a) * 0.15, 5.45 + math.sin(a) * 0.15), d, 0.55, 0.06, segments=3,
                       steps=2)
    patch.box((0.42, 0.06, 0.4), (0.25, 0.4, 4.5), r=(0, 12, 0), bevel=0.02, segments=1)
    patch.box((0.35, 0.3, 0.06), (-1.2, 0.0, 5.92), r=(0, -6, 0), bevel=0.02, segments=1)
    for k in range(3):
        dark.ball(0.06, (0.0, 0.4, 5.25 - k * 0.42), segments=6, rings=4)  # buttons
    # trousers dangling below, straw out of the cuffs
    for s in (-1, 1):
        pants.tube([V(s * 0.3, 0.02, 3.75), V(s * 0.34, 0.05, 2.7), V(s * 0.36, 0.0, 1.75)], [0.34, 0.3, 0.3],
                   segments=8)
        for k in range(5):
            a = TAU * k / 5
            d = V(math.cos(a) * 0.4, math.sin(a) * 0.4, -1)
            straw.horn(V(s * 0.36 + math.cos(a) * 0.12, math.sin(a) * 0.12, 1.8), d, 0.5, 0.06, segments=3, steps=2)
    pants.loft([ellipse_ring(z, rx, ry, n=14) for z, rx, ry in ((3.45, 0.62, 0.36), (3.85, 0.66, 0.4))])
    patch.box((0.3, 0.06, 0.32), (-0.35, 0.33, 2.6), r=(0, -10, 0), bevel=0.02, segments=1)
    twine.loft([ellipse_ring(z, 0.7, 0.43, n=14) for z in (3.72, 3.86)])
    # sack head with a stitched face, tied at the neck
    vs = head.ball((0.62, 0.58, 0.66), (0, 0.02, 6.55), segments=12, rings=8)
    head.jitter(vs, 0.025, seed=4)
    head.lathe([(0.0, 0.0), (0.4, 0.0), (0.22, 0.25), (0.3, 0.42), (0.0, 0.42)], (0, 0, 5.72), segments=10)
    twine.torus(0.26, 0.05, (0, 0, 5.95), segments=10, sides=4)
    for s in (-1, 1):
        dark.ball((0.1, 0.05, 0.1), (s * 0.22, 0.56, 6.68), segments=8, rings=5)
        dark.box((0.24, 0.04, 0.035), (s * 0.22, 0.57, 6.86), r=(0, s * -10, 0))
    pts = [V(x, 0.0, 6.36 - 0.12 * (1 - (x / 0.3) ** 2)) for x in (-0.3, -0.15, 0.0, 0.15, 0.3)]
    for p in pts:
        p.y = math.sqrt(max(0.0, 1 - (p.x / 0.62) ** 2 - ((p.z - 6.55) / 0.66) ** 2)) * 0.58 + 0.03
    dark.tube(pts, 0.025, segments=4)
    for p in pts[1:-1]:
        dark.box((0.025, 0.03, 0.14), p, r=(0, 0, 0))
    # a floppy straw hat
    hv = hat.lathe([(0.0, 0.0), (1.1, 0.0), (1.12, 0.05), (0.5, 0.12), (0.46, 0.5), (0.3, 0.6), (0.0, 0.62)],
                   (0, 0, 6.95), segments=16)
    hat.bend(hv, lambda co: V(0, 0, 0.12 * math.sin(math.atan2(co.y, co.x) * 2) * max(0.0, (co.xy.length - 0.5)))
             - V(0, 0, 0.0))
    hat.transform(hv, Matrix.Translation(V(0, 0, 6.95)) @ G.rot(-8, 6, 0) @ Matrix.Translation(V(0, 0, -6.95)))
    band = shirt.lathe([(0.51, 0.0), (0.51, 0.12), (0.47, 0.12), (0.47, 0.0)], (0, 0, 7.07), segments=16)
    shirt.transform(band, Matrix.Translation(V(0, 0, 6.95)) @ G.rot(-8, 6, 0) @ Matrix.Translation(V(0, 0, -6.95)))
    for k in range(6):  # hair straws under the hat
        a = math.pi + TAU * k / 12 + 0.3
        straw.horn(V(math.cos(a) * 0.45, math.sin(a) * 0.4, 6.95), V(math.cos(a), math.sin(a), -0.6), 0.45, 0.06,
                   segments=3, steps=2)
    # a crow perched on the left arm
    cp = V(-1.55, 0.05, 5.92)
    dark.ball((0.2, 0.32, 0.22), cp + V(0, 0, 0.18), r=(-15, 0, 0), segments=10, rings=6)
    dark.ball(0.15, cp + V(0, 0.25, 0.42), segments=8, rings=5)
    dark.plate([(-0.12, 0.0), (0.12, 0.0), (0.0, -0.45)], 0.04, at=cp + V(0, -0.25, 0.15), r=(-70, 0, 0))
    beak.horn(cp + V(0, 0.36, 0.42), V(0, 1, -0.2), 0.22, 0.06, segments=4, steps=2)
    for s in (-1, 1):
        dark.ball(0.03, cp + V(s * 0.09, 0.33, 0.48), segments=4, rings=3)
        beak.cylinder(0.025, 0.025, cp + V(s * 0.07, 0.05, 0.0), cp + V(s * 0.07, 0.05, -0.05), segments=4)
    m.collider((0.5, 0.5, 7.0), (0, 0, 3.5))
    return m


# --------------------------------------------------------------------------------------------------------------------
# Garden


def flower(part, centre, at, size, tilt, yaw, petals=5):
    """A flat star-shaped bloom facing up (tilted a little) with a round centre."""
    R = G.rot(90 + tilt[0], tilt[1], yaw)
    part.plate(star_outline(petals, size, size * 0.55, rot=yaw), 0.05, at=at, r=R)
    centre.gem(size * 0.3, V(at) + V(0, 0, 0.03), facets=5, height=0.6)


def flower_bed():
    m = decor("FlowerBed", "Garden", "Town")
    border = m.part("Border", STONE, "Slate", sharp=35)
    soil = m.part("Soil", SOIL, "Ground", sharp=60)
    leaves = m.part("Leaves", (78, 146, 66), "LeafyGrass", sharp=80)
    cols = [m.part("FlowersRed", (226, 58, 70), "SmoothPlastic", sharp=60),
            m.part("FlowersYellow", (252, 210, 60), "SmoothPlastic", sharp=60),
            m.part("FlowersPurple", (150, 92, 206), "SmoothPlastic", sharp=60),
            m.part("FlowersPink", (244, 140, 176), "SmoothPlastic", sharp=60)]
    rng = random.Random(4)
    # border of kerb stones round a 6 x 3 bed
    hx, hy, bw = 3.2, 1.7, 0.42
    for side in range(4):
        if side < 2:
            y = (hy - bw / 2) * (1 if side == 0 else -1)
            xs = [-hx, -1.6, 0.05, 1.65, hx]
            for xa, xb in zip(xs, xs[1:]):
                vs = border.box((xb - xa - 0.04, bw, 0.55), ((xa + xb) / 2, y, 0.17), bevel=0.07, segments=1)
                border.jitter(vs, 0.02, seed=int(xa * 10) + side)
        else:
            x = (hx - bw / 2) * (1 if side == 2 else -1)
            ys = [-hy + bw, 0.0, hy - bw]
            for ya, yb in zip(ys, ys[1:]):
                vs = border.box((bw, yb - ya - 0.04, 0.55), (x, (ya + yb) / 2, 0.17), bevel=0.07, segments=1)
                border.jitter(vs, 0.02, seed=int(ya * 10) + side)
    vs = soil.box((2 * hx - 0.5, 2 * hy - 0.5, 0.45), (0, 0, 0.12), bevel=0.06, segments=1)
    soil.jitter([v for v in vs if v.co.z > 0.3], 0.04, seed=3)
    # clumps of leaves with blooms on top
    clumps = [(-2.25, 0.5, 0), (-0.75, 0.55, 3), (0.75, 0.5, 2), (2.25, 0.55, 1), (-2.25, -0.55, 2),
              (-0.75, -0.5, 1), (0.75, -0.55, 0), (2.25, -0.5, 3)]
    for k, (x, y, ci) in enumerate(clumps):
        vs = leaves.ball((0.55, 0.48, 0.3), (x, y, 0.38), r=(0, 0, rng.uniform(0, 180)), segments=7, rings=4)
        leaves.jitter(vs, 0.04, seed=k)
        for j in range(3):  # leaf blades fanning out of the clump
            a = j * TAU / 3 + k
            out = V(math.cos(a) * 0.7, math.sin(a) * 0.7, 1)
            tangent = V(-math.sin(a), math.cos(a), 0)
            leaves.plate([(0.0, 0.0), (0.13, 0.22), (0.0, 0.6), (-0.13, 0.22)], 0.03,
                         at=(x + math.cos(a) * 0.3, y + math.sin(a) * 0.26, 0.35), r=frame(out, out.cross(tangent)))
        part = cols[ci]
        centre = cols[1] if ci != 1 else soil
        for j in range(3):
            a = rng.uniform(0, TAU) if j else 0.0
            rr = rng.uniform(0.25, 0.4) if j else 0.0
            p = V(x + math.cos(a) * rr, y + math.sin(a) * rr * 0.8, rng.uniform(0.85, 1.1) + (0.15 if j == 0 else 0))
            flower(part, centre, p, rng.uniform(0.27, 0.32), (rng.uniform(-15, 15), rng.uniform(-15, 15)),
                   rng.uniform(0, 72))
            leaves.cylinder(0.03, 0.03, V(p.x, p.y, 0.4), p - V(0, 0, 0.03), segments=4, caps=False)  # stem
    return m


def planter():
    m = decor("Planter", "Garden", "City")
    stone = m.part("Stone", STONE, "Slate", sharp=35)
    marble = m.part("Marble", MARBLE, "Marble", sharp=35)
    soil = m.part("Soil", SOIL, "Ground", sharp=60)
    trunk = m.part("Trunk", TIMBER, "Wood", sharp=50)
    leaves = m.part("Leaves", HEDGE, "LeafyGrass", sharp=80)
    gold = m.part("Gold", GOLD, "Metal", sharp=35)
    marble.box((3.4, 3.4, 0.35), (0, 0, 0.1), bevel=0.06, segments=1)
    stone.box((3.0, 3.0, 1.9), (0, 0, 1.2), bevel=0.07, segments=1)
    marble.box((3.45, 3.45, 0.3), (0, 0, 2.25), bevel=0.06, segments=1)
    marble.box((3.2, 3.2, 0.16), (0, 0, 2.08), bevel=0.04, segments=1)
    for k in range(4):
        a = math.radians(90 * k)
        d = V(math.cos(a), math.sin(a), 0)
        marble.box((1.9, 0.08, 1.15), d * 1.5 + V(0, 0, 1.15), r=(0, 0, 90 * k - 90), bevel=0.02, segments=1)
        gold.torus(0.2, 0.05, d * 1.56 + V(0, 0, 1.15), r=frame(d, V(0, 0, 1)), segments=10, sides=4)
        gold.gem(0.12, d * 1.58 + V(0, 0, 1.15), r=frame(d, V(0, 0, 1)), facets=6, height=0.6)
    vs = soil.box((2.85, 2.85, 0.2), (0, 0, 2.38), bevel=0.04, segments=1)
    soil.jitter([v for v in vs if v.co.z > 2.4], 0.03, seed=2)
    trunk.cylinder(0.16, 0.12, (0, 0, 2.3), (0, 0, 6.4), segments=7)
    trunk.lathe([(0.0, 0.0), (0.32, 0.0), (0.16, 0.35), (0.0, 0.35)], (0, 0, 2.38), segments=7)
    for c, r in ((V(0, 0, 4.05), 0.95), (V(0, 0, 6.15), 1.45)):  # two neatly clipped balls, gently leafy
        vs = leaves.ball(r, c, segments=16, rings=11)
        leaves.bend(vs, lambda co, c=c, r=r: (co - c).normalized() * r * (0.035 * wave3(co, 2.0, 4.0)
                                                                            + 0.02 * math.sin(co.x * 9 + co.z * 7)))
    gold.torus(0.17, 0.04, (0, 0, 2.6), segments=10, sides=4)  # a gold band round the trunk
    m.collider((3.45, 3.45, 2.4), (0, 0, 1.2))
    m.collider((0.4, 0.4, 3.0), (0, 0, 3.9))
    return m


def gazebo():
    m = decor("Gazebo", "Garden", "City")
    stone = m.part("Platform", STONE, "Slate", sharp=35)
    marble = m.part("Marble", MARBLE, "Marble", sharp=35)
    roof = m.part("Roof", (60, 84, 142), "Slate", sharp=35)
    gold = m.part("Gold", GOLD, "Metal", sharp=35)
    glass = m.part("Glass", LAMP, "Neon", smooth=False, glow={"range": 22, "brightness": 1.2})
    R8 = 22.5
    cos8 = math.cos(math.radians(22.5))
    stone.lathe([(0.0, 0.0), (7.05, 0.0), (7.05, 1.05), (0.0, 1.05)], (0, 0, -0.2), segments=8, roll=R8)
    marble.lathe([(0.0, 0.0), (7.2, 0.0), (7.2, 0.18), (6.9, 0.3), (0.0, 0.3)], (0, 0, 0.85), segments=8, roll=R8)
    apo = 7.05 * cos8
    for k, (h, out) in enumerate(((0.42, 1.6), (0.84, 0.8))):  # front steps
        stone.box((4.6 + 0.6 * (1 - k), out + 0.2, h), (0, apo + out / 2 - 0.1, h / 2), bevel=0.06, segments=1)
    fan_plate(gold, star_outline(8, 1.4, 0.55, rot=22.5), 0.06, (0, 0, 1.15), r=(90, 0, 0))
    gold.torus(1.9, 0.07, (0, 0, 1.15), segments=16, sides=4)
    # columns on the corners
    rc = 6.0
    corners = [math.radians(22.5 + 45 * k) for k in range(8)]
    for a in corners:
        c = V(math.cos(a) * rc, math.sin(a) * rc, 1.15)
        marble.box((1.05, 1.05, 0.35), c + V(0, 0, 0.17), r=(0, 0, math.degrees(a)), bevel=0.05, segments=1)
        marble.lathe([(0.0, 0.0), (0.48, 0.0), (0.48, 0.12), (0.38, 0.3), (0.34, 7.0), (0.44, 7.25), (0.52, 7.42),
                      (0.0, 7.42)], c + V(0, 0, 0.3), segments=10)
        gold.torus(0.37, 0.06, c + V(0, 0, 6.95), segments=8, sides=3)
        marble.box((1.2, 1.2, 0.3), c + V(0, 0, 7.85), r=(0, 0, math.degrees(a)), bevel=0.04, segments=1)
    # entablature, a gold band, and the dome
    hoop(marble, (0, 0, 9.45), 5.2, 6.75, 0.9, segments=8, phase=math.radians(R8))
    hoop(gold, (0, 0, 8.98), 5.4, 6.62, 0.08, segments=8, phase=math.radians(R8))
    hoop(marble, (0, 0, 9.97), 5.0, 7.0, 0.16, segments=8, phase=math.radians(R8))
    prof = [(7.05, 0.0), (7.05, 0.22), (6.4, 0.45), (5.2, 1.4), (3.9, 2.55), (2.6, 3.45), (1.4, 4.1), (0.55, 4.45),
            (0.0, 4.55)]
    roof.lathe([(0.0, 0.0)] + prof, (0, 0, 10.05), segments=8, roll=R8)
    for a in corners:  # gold ribs down the dome's edges
        d = V(math.cos(a), math.sin(a), 0)
        pts = [d * (r + 0.06) + V(0, 0, 10.05 + z) for r, z in prof[1:-1]]
        gold.tube(pts, 0.11, segments=5)
    gold.lathe([(0.0, 0.0), (0.6, 0.0), (0.65, 0.15), (0.3, 0.4), (0.22, 0.6), (0.0, 0.6)], (0, 0, 14.5),
               segments=10)
    gold.ball(0.38, (0, 0, 15.4), segments=12, rings=8)
    gold.lathe([(0.0, 0.0), (0.12, 0.0), (0.0, 1.2)], (0, 0, 15.7), segments=6)
    # balustrade between the columns, open at the front
    for k in range(8):
        a0, a1 = corners[k], corners[(k + 1) % 8]
        mid = (a0 + a1) / 2 if k < 7 else (a0 + a1 + TAU) / 2
        if abs(((mid - math.pi / 2) + math.pi) % TAU - math.pi) < 0.1:
            continue
        p0 = V(math.cos(a0) * rc, math.sin(a0) * rc, 0)
        p1 = V(math.cos(a1) * rc, math.sin(a1) * rc, 0)
        d = (p1 - p0).normalized()
        q0, q1 = p0 + d * 0.5, p1 - d * 0.5
        beam(marble, q0 + V(0, 0, 1.35), q1 + V(0, 0, 1.35), 0.5, 0.25, bevel=0.0)
        beam(marble, q0 + V(0, 0, 3.55), q1 + V(0, 0, 3.55), 0.6, 0.28, bevel=0.0)
        for j in range(4):
            p = q0.lerp(q1, (j + 0.5) / 4)
            marble.lathe([(0.17, 0.0), (0.23, 0.5), (0.12, 1.25), (0.17, 1.98)], p + V(0, 0, 1.47), segments=6)
    # a lantern hanging from the ceiling on a chain
    for k in range(4):
        gold.torus(0.1, 0.025, (0, 0, 9.9 - 0.2 * k), r=(0, 90, 90 * (k % 2)), segments=6, sides=4)
    lantern(gold, glass, (0, 0, 9.3), w=0.9, body=1.0, sides=6)
    for k in range(8):
        a = corners[k]
        m.collider((1.0, 1.0, 8.0), (math.cos(a) * rc, math.sin(a) * rc, 5.15), r=(0, 0, math.degrees(a)))
    for rz in (0, 45):
        m.collider((apo * 2, apo * 2, 1.15), (0, 0, 0.575), r=(0, 0, rz + 22.5))
        m.collider((14.0 * cos8, 14.0 * cos8, 1.1), (0, 0, 9.6), r=(0, 0, rz + 22.5))
    for k, (h, out) in enumerate(((0.42, 1.6), (0.84, 0.8))):
        m.collider((4.6 + 0.6 * (1 - k), out + 0.2, h), (0, apo + out / 2 - 0.1, h / 2))
    for k in range(8):
        a0, a1 = corners[k], corners[(k + 1) % 8]
        mid = (a0 + a1) / 2 if k < 7 else (a0 + a1 + TAU) / 2
        if abs(((mid - math.pi / 2) + math.pi) % TAU - math.pi) < 0.1:
            continue
        c = V(math.cos(mid), math.sin(mid), 0) * rc * cos8
        m.collider((4.6, 0.6, 2.6), c + V(0, 0, 2.45), r=(0, 0, math.degrees(mid) - 90))
    return m


# --------------------------------------------------------------------------------------------------------------------
# Statue and banner


def knight_statue():
    m = decor("KnightStatue", "Statue", "City")
    plinth = m.part("Plinth", STONE, "Slate", sharp=35)
    trim = m.part("Trim", MARBLE, "Marble", sharp=35)
    st = m.part("Statue", (214, 212, 204), "Marble", sharp=55)
    sd = m.part("StatueShade", (172, 170, 164), "Marble", sharp=55)
    gold = m.part("Gold", GOLD, "Metal", sharp=35)
    plinth.box((5.4, 5.4, 0.7), (0, 0, 0.25), bevel=0.08, segments=1)
    trim.box((4.7, 4.7, 0.45), (0, 0, 0.82), bevel=0.07, segments=1)
    plinth.box((4.0, 4.0, 3.0), (0, 0, 2.55), bevel=0.08, segments=1)
    trim.box((4.6, 4.6, 0.42), (0, 0, 4.2), bevel=0.07, segments=1)
    trim.box((4.2, 4.2, 0.2), (0, 0, 4.48), bevel=0.04, segments=1)
    for k in range(4):
        a = math.radians(90 * k)
        d = V(math.cos(a), math.sin(a), 0)
        R = G.rot(0, 0, 90 * k - 90)
        trim.box((3.2, 0.08, 2.3), d * 2.0 + V(0, 0, 2.55), r=R, bevel=0.03, segments=1)
    gold.box((2.0, 0.1, 1.0), (0, 2.06, 2.75), bevel=0.04, segments=1)
    gold.box((2.2, 0.06, 1.2), (0, 2.04, 2.75), bevel=0.03, segments=1)
    for s in (-1, 1):
        nail(gold, (s * 0.85, 2.12, 2.75), (0, 1, 0), r=0.07)
    # the knight, about 1.5 times life size, both gauntlets resting on a greatsword planted before him
    base = V(0, -0.2, 4.58)
    k = 1.55

    def K(x, y, z):
        return base + V(x, y, z) * k

    for s in (-1, 1):
        hip, knee, ankle = K(s * 0.3, 0, 2.55), K(s * 0.38, 0.07, 1.45), K(s * 0.42, 0.0, 0.34)
        st.limb(hip, knee, 0.27 * k, 0.2 * k, segments=8)
        st.limb(knee, ankle, 0.2 * k, 0.15 * k, segments=8)
        st.ball((0.2 * k, 0.17 * k, 0.17 * k), knee + V(0, 0.12, 0.02) * k, segments=8, rings=6)
        st.lathe([(0.0, 0.0), (0.19, 0.0), (0.22, 0.12), (0.17, 0.3), (0.0, 0.3)], ankle - V(0, 0, 0.1) * k,
                 ankle + V(0, 0, 0.2) * k, segments=8)
        vs = st.ball((0.2 * k, 0.38 * k, 0.16 * k), K(s * 0.43, 0.15, 0.15), segments=10, rings=6)
        for v in vs:
            v.co.z = max(v.co.z, base.z + 0.01)
    # tassets, belt, breastplate, gorget
    st.loft([ellipse_ring(base.z + z * k, rx * k, ry * k, n=16, power=2.3, y=base.y)
             for z, rx, ry in ((2.25, 0.66, 0.48), (2.6, 0.62, 0.44), (2.95, 0.56, 0.4))])
    for z, rx, ry in ((2.42, 0.645, 0.465), (2.7, 0.605, 0.435)):  # lines between the tasset plates
        sd.loft([ellipse_ring(base.z + zz * k, rx * k, ry * k, n=16, power=2.3, y=base.y) for zz in (z - 0.025, z + 0.025)])
    sd.loft([ellipse_ring(base.z + z * k, 0.6 * k, 0.43 * k, n=16, power=2.3, y=base.y) for z in (2.92, 3.08)])
    st.loft([ellipse_ring(base.z + z * k, rx * k, f * k, b * k, n=16, power=2.2, y=base.y)
             for z, rx, f, b in ((3.0, 0.56, 0.4, 0.38), (3.35, 0.6, 0.47, 0.4), (3.8, 0.72, 0.53, 0.45),
                                 (4.12, 0.74, 0.48, 0.44), (4.32, 0.58, 0.38, 0.38), (4.46, 0.3, 0.26, 0.26))])
    beam(sd, K(0, 0.5, 3.35), K(0, 0.5, 4.1), 0.05 * k, 0.04 * k, up=(0, 1, 0), bevel=0.0)
    st.lathe([(0.3, 0.0), (0.32, 0.1), (0.27, 0.22), (0.0, 0.22)], K(0, 0, 4.38), K(0, 0, 4.6), segments=12)
    # helm with a visor slit, crest and plume
    st.loft([ellipse_ring(base.z + z * k, r * k, r * 1.08 * k, n=14, y=base.y + 0.04 * k)
             for z, r in ((4.5, 0.32), (4.62, 0.37), (4.95, 0.39), (5.12, 0.35), (5.24, 0.24), (5.29, 0.1))])
    sd.box((0.5 * k, 0.08 * k, 0.07 * k), K(0, 0.45, 4.93), bevel=0.01, segments=1)
    sd.box((0.06 * k, 0.08 * k, 0.32 * k), K(0, 0.45, 4.75), bevel=0.01, segments=1)
    st.tube([K(0, 0.38, 5.05), K(0, 0.2, 5.27), K(0, -0.15, 5.3), K(0, -0.38, 5.1)], 0.05 * k, segments=5)
    for j, (dx, ln) in enumerate(((0.0, 1.0), (-0.07, 0.85), (0.07, 0.85))):
        st.horn(K(dx, -0.05, 5.25), V(0, -0.6, 1), ln * k, 0.13 * k, curve=V(0, -0.7, -0.45) * k, segments=6, steps=5)
    # pauldrons, arms, gauntlets
    for s in (-1, 1):
        sh, el, wr = K(s * 0.8, -0.02, 4.18), K(s * 0.74, 0.42, 3.55), K(s * 0.2, 0.84, 3.24)
        st.ball((0.38 * k, 0.4 * k, 0.3 * k), K(s * 0.8, 0, 4.3), r=(0, s * 18, 0), segments=10, rings=6)
        st.ball((0.34 * k, 0.37 * k, 0.24 * k), K(s * 0.88, 0, 4.06), r=(0, s * 28, 0), segments=10, rings=6)
        st.limb(sh, el, 0.18 * k, 0.16 * k, segments=8)
        st.limb(el, wr, 0.16 * k, 0.13 * k, segments=8)
        st.ball(0.17 * k, el, segments=8, rings=5)
        st.cylinder(0.2 * k, 0.15 * k, wr - (wr - el).normalized() * 0.3 * k, wr, segments=8)
        st.ball((0.15 * k, 0.18 * k, 0.15 * k), K(s * 0.1, 0.88, 3.24), segments=8, rings=5)
    # greatsword, point down on the plinth
    st.blade([(0.0, 0.13 * k), (2.0 * k, 0.12 * k), (2.42 * k, 0.06 * k), (2.6 * k, 0.0)], thickness=0.08 * k,
             edge=0.4, at=K(0, 0.9, 2.62), r=(180, 0, 0))
    for s in (-1, 1):  # fullers down both flats
        beam(sd, K(0, 0.9 + s * 0.042, 2.5), K(0, 0.9 + s * 0.042, 0.9), 0.05 * k, 0.03 * k, up=(0, 1, 0), bevel=0.0)
    beam(st, K(-0.5, 0.9, 2.66), K(0.5, 0.9, 2.66), 0.13 * k, 0.13 * k, bevel=0.03)
    for s in (-1, 1):
        st.ball(0.09 * k, K(s * 0.53, 0.9, 2.66), segments=8, rings=5)
    st.cylinder(0.065 * k, 0.065 * k, K(0, 0.9, 2.7), K(0, 0.9, 3.12), segments=8)
    st.ball(0.11 * k, K(0, 0.9, 3.38), segments=8, rings=5)
    # cape
    def folds(a, t):
        return 0.05 * k * math.sin(a * 9) * t

    sheet(st, [(base.z + z * k, 0, base.y + cy * k, rx * k, ry * k, folds) for z, cy, rx, ry in
               ((4.42, 0.0, 0.62, 0.42), (4.15, -0.04, 0.85, 0.56), (3.3, -0.1, 0.88, 0.62),
                (2.1, -0.16, 0.96, 0.7), (0.75, -0.26, 1.08, 0.78))], 205, 335, n=16, thick=0.06 * k)
    m.collider((5.4, 5.4, 4.6), (0, 0, 2.3))
    m.collider((2.6, 2.4, 8.3), (0, 0.1, 4.6 + 4.15))
    return m


def banner_pole():
    m = decor("BannerPole", "Banner", "City")
    base = m.part("Base", STONE, "Slate", sharp=35)
    pole = m.part("Pole", IRON, "Metal", sharp=35)
    gold = m.part("Gold", GOLD, "Metal", sharp=35)
    banner = m.part("Banner", ROYAL, "Fabric", sharp=70)
    base.box((1.8, 1.8, 0.5), (0, 0, 0.15), bevel=0.06, segments=1)
    base.box((1.4, 1.4, 0.55), (0, 0, 0.65), bevel=0.06, segments=1)
    pole.lathe([(0.0, 0.0), (0.42, 0.0), (0.42, 0.12), (0.3, 0.25), (0.2, 0.5), (0.0, 0.5)], (0, 0, 0.92),
               segments=8, roll=22.5)
    pole.cylinder(0.15, 0.13, (0, 0, 1.3), (0, 0, 14.4), segments=8, roll=22.5)
    for z in (1.45, 12.9):
        gold.torus(0.19, 0.06, (0, 0, z), segments=10, sides=4)
    gold.lathe([(0.0, 0.0), (0.2, 0.0), (0.24, 0.12), (0.12, 0.3), (0.0, 0.3)], (0, 0, 14.35), segments=8)
    gold.ball(0.22, (0, 0, 14.85), segments=10, rings=6)
    gold.lathe([(0.0, 0.0), (0.1, 0.0), (0.22, 0.25), (0.0, 1.0)], (0, 0, 15.0), segments=4, roll=45)
    # crossbar in front of the pole, with gold knobs
    yb = 0.3
    zt = 13.4
    pole.box((0.14, 0.32, 0.14), (0, 0.15, zt + 0.05), bevel=0.02, segments=1)
    pole.cylinder(0.07, 0.07, (-1.75, yb, zt), (1.75, yb, zt), segments=6)
    for s in (-1, 1):
        gold.ball(0.13, (s * 1.8, yb, zt), segments=8, rings=5)
    # the banner: swallowtail, gently rippling, trimmed in gold with a crown on both faces
    hw, zb, notch = 1.45, 6.6, 1.1

    def wave(x, t):
        return (0.04 + 0.12 * t) * math.sin(x * 2.2 + t * 2.5)

    def lift(x):
        return notch * (1 - abs(x) / hw)

    cloth(banner, -hw, hw, zt - 0.05, zb, yb, wave, nx=10, nz=8, thick=0.06, bottom=lift)
    banner.cylinder(0.13, 0.13, (-hw, yb, zt), (hw, yb, zt), segments=8)

    def at(x, t, out=0.0):
        z = G.lerp(zt - 0.05, zb + lift(x), t)
        return V(x, yb + wave(x, t) + out, z)

    for s in (-1, 1):  # trim down the sides and along the swallowtail
        gold.tube([at(s * hw, j / 8) for j in range(9)], 0.06, segments=5)
        gold.tube([at(s * hw * (1 - j / 6), 1.0) for j in range(7)], 0.06, segments=5)
        gold.horn(at(s * hw, 1.0) + V(0, 0, 0.05), (0, 0, -1), 0.5, 0.1, segments=6, steps=3)
        gold.ball(0.1, at(s * hw, 1.0), segments=6, rings=4)
    gold.tube([at(-hw + 2 * hw * j / 10, 0.08) for j in range(11)], 0.05, segments=5)
    span = zt - 0.05 - zb

    def on_cloth(co):  # pushes a flat emblem vertex onto the ripple at its height
        t = (zt - 0.05 - co.z) / span
        return V(0, wave(co.x, t), 0)

    zc = 11.2
    crown = [(-0.55, -0.3), (0.55, -0.3), (0.62, 0.32), (0.46, 0.06), (0.3, 0.38), (0.15, 0.08), (0.0, 0.5),
             (-0.15, 0.08), (-0.3, 0.38), (-0.46, 0.06), (-0.62, 0.32)]
    for side in (1, -1):  # the crown emblem and a star, laid onto the ripple on both faces
        out = side * 0.06
        vs = fan_plate(gold, crown, 0.04, V(0, yb + out, zc + 0.05))
        vs += gold.plate([(-0.62, -0.44), (0.62, -0.44), (0.62, -0.28), (-0.62, -0.28)], 0.05, at=(0, yb + out, zc),
                         bevel=0.01)
        for x, z in ((-0.62, 0.32), (0.0, 0.5), (0.62, 0.32)):
            vs += gold.ball(0.07, (x, yb + out, zc + 0.1 + z), segments=6, rings=4)
        vs += fan_plate(gold, star_outline(5, 0.36, 0.15), 0.04, V(0, yb + out, zc - 1.05))
        gold.bend(vs, on_cloth)
    m.collider((1.8, 1.8, 1.0), (0, 0, 0.5))
    m.collider((0.5, 0.5, 14.0), (0, 0, 7.4))
    return m


# --------------------------------------------------------------------------------------------------------------------

BUILDERS = [
    ("FenceWood", fence_wood), ("FencePicket", fence_picket), ("FenceGate", fence_gate),
    ("StoneWallLow", stone_wall_low), ("IronFence", iron_fence), ("HedgeRow", hedge_row),
    ("WellVillage", well_village), ("WellCity", well_city), ("HandCart", hand_cart), ("HayCart", hay_cart),
    ("BarrelStack", barrel_stack), ("CrateStack", crate_stack), ("Sacks", sacks),
    ("MarketStallRed", market_stall_red), ("MarketStallBlue", market_stall_blue),
    ("MarketStallGreen", market_stall_green), ("LampPostWood", lamp_wood), ("LampPostIron", lamp_iron),
    ("LampPostOrnate", lamp_ornate), ("Bench", bench), ("Signpost", signpost), ("NoticeBoard", notice_board),
    ("Haystack", haystack), ("WoodPile", wood_pile), ("Trough", trough), ("Scarecrow", scarecrow),
    ("FlowerBed", flower_bed), ("Planter", planter), ("KnightStatue", knight_statue), ("BannerPole", banner_pole),
    ("Gazebo", gazebo),
]

models = [build() for name, build in BUILDERS if G.wanted(name)]
G.save_batch("SettlementDecor", models, "Buildings")
