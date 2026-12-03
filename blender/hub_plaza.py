"""The hub's plaza, streets, street furniture and training yard.

Ground (walking surfaces; all `collide="None"`, they lie over the game's own flat collision):
  PlazaCentre       disc r 0-17, top 0.50, the spawn circle in its middle (r 8.5) at 0.75
  PlazaQuarter      r 17-37, top 0.45      } quarter circles centred on +Y (-45..+45 degrees),
  PlazaRoadQuarter  r 37-62.4, top 0.30    } origin at the plaza's middle: placed four times,
  PlazaWalkQuarter  r 62.4-84, top 0.20    } turned a quarter each time
  PlazaOverlook     the south walk quarter and the terrace out to y = -86, in hub coordinates
  PlazaBedA / B     raised flower beds, +-34.5 degrees about +Y, r 28.5-35.5

A ground module is a dark slab with individually cut stones standing 0.08 proud of it; its radial
edges are straight and its slab ends exactly on them, so neighbours meet face to face. Angles are in
degrees clockwise from +Y, seen from above, as in the game's Hub.polar.

Everything else stands on its origin with its front along +Y. COLLIDERS and POINTS (bottom of the
file) are in Blender axes.
"""

import math

from mathutils import Matrix, Vector

import dungeon_crypt
from dungeon_crypt import T, WAVE, aim, cbox, hoop, inset, lathe, ngon, plate, rect, ribbon, slab, torus, tricorne
from dungeon_hollow import blade, moss_pad, revolve, spline
from lowpoly import Piece, rng_for

TAU = math.tau

LIME = (206, 196, 178)
SHADE = (178, 166, 150)
MID = (152, 143, 131)
DARK = (118, 112, 106)
JOINT = (96, 90, 84)
OAK = (92, 62, 42)
HONEY = (168, 118, 70)
WEATHERED = (138, 112, 86)
TERRACOTTA = (176, 74, 56)
TERRACOTTA_DARK = (150, 58, 46)
NAVY = (54, 78, 120)
GOLD = (226, 180, 72)
IRON = (48, 46, 52)
TEAL = (44, 118, 120)
RED = (196, 60, 58)
CREAM = (240, 230, 210)
LEAF = (88, 150, 66)
LEAF_DARK = (66, 124, 58)
LEAF_LIGHT = (124, 178, 78)
PINK = (238, 130, 160)
YELLOW = (250, 208, 84)
WHITE = (246, 242, 234)
VIOLET = (164, 120, 214)
GLOW = (255, 214, 140)
RUNE = (84, 236, 216)
SOIL = (96, 70, 50)
EARTH = (150, 116, 86)
STRAW = (222, 188, 104)
STRAW_DARK = (190, 150, 76)
SAND = (228, 200, 148)
SKIN_SLIME = (116, 190, 92)



def put(m, *pieces):
    """dungeon_crypt.put, safe when a piece is given twice (moved once)."""
    return dungeon_crypt.put(m, *dict.fromkeys(pieces))


# ================================================================================ flat stonework


def pol(r, deg):
    """The point r from the middle at `deg` clockwise from +Y."""
    a = math.radians(deg)
    return (math.sin(a) * r, math.cos(a) * r)


def sector(r0, r1, a0, a1, step=5.0):
    """The outline of a ring segment."""
    n = max(1, int(round((a1 - a0) / step)))
    angs = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    return [pol(r1, a) for a in angs] + [pol(r0, a) for a in reversed(angs)]


def area(p):
    return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))


def middle(p):
    return (sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p))


def clip(poly, at, n):
    """The part of a convex outline on the side of the line through `at` that `n` points to."""
    out = []
    k = len(poly)
    for i in range(k):
        p, q = poly[i], poly[(i + 1) % k]
        dp = (p[0] - at[0]) * n[0] + (p[1] - at[1]) * n[1]
        dq = (q[0] - at[0]) * n[0] + (q[1] - at[1]) * n[1]
        if dp >= 0:
            out.append(p)
        if (dp >= 0) != (dq >= 0):
            t = dp / (dp - dq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def minus(poly, hole, small=0.3):
    """A convex outline without a convex hole: the pieces left (slivers dropped)."""
    h = hole if area(hole) > 0 else hole[::-1]
    best = None
    for first in range(len(h)):
        out, rest = [], poly
        for i in range(len(h)):
            a, b = h[(first + i) % len(h)], h[(first + i + 1) % len(h)]
            n = (b[1] - a[1], a[0] - b[0])  # outwards
            part = clip(rest, a, n)
            if len(part) >= 3 and abs(area(part)) > 0.02:
                out.append(part)
            rest = clip(rest, a, (-n[0], -n[1]))
            if len(rest) < 3:
                break
        # the cut that leaves the fewest, fattest pieces
        score = (len(out), -max((abs(area(p)) for p in out), default=0))
        if best is None or score < best[0]:
            best = (score, [p for p in out if abs(area(p)) > small])
    return best[1]


def minus_circle(poly, at, r, small=0.2):
    """A small stone cut back to a circle (along the tangent)."""
    mx, my = middle(poly)
    d = math.hypot(mx - at[0], my - at[1]) or 1.0
    n = ((mx - at[0]) / d, (my - at[1]) / d)
    if min(math.dist(p, at) for p in poly) > r and d > r:
        return [poly]
    p = clip(poly, (at[0] + n[0] * r, at[1] + n[1] * r), n)
    return [p] if len(p) >= 3 and abs(area(p)) > small else []


def minus_all(polys, holes, small=0.3):
    for h in holes:
        lo = (min(p[0] for p in h), min(p[1] for p in h))
        hi = (max(p[0] for p in h), max(p[1] for p in h))
        out = []
        for p in polys:
            if max(q[0] for q in p) < lo[0] or min(q[0] for q in p) > hi[0] or max(q[1] for q in p) < lo[1] or min(q[1] for q in p) > hi[1]:
                out.append(p)
                continue
            parts = minus(p, h, small)
            left = sum(abs(area(q)) for q in parts)
            out += [p] if left > abs(area(p)) * 0.985 else parts
        polys = out
    return polys


def tidy(poly, near=0.14):
    """Points too close together merged, and points on a straight line dropped."""
    p = list(poly)
    changed = True
    while changed and len(p) > 3:
        changed = False
        for i in range(len(p)):
            a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]
            d1, d2 = math.dist(a, b), math.dist(b, c)
            cross = abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
            if d1 < near or cross < 0.012 * max(1e-6, d1 * d2):
                p.pop(i)
                changed = True
                break
    return p


def stone(piece, poly, top, rng=None, gap=0.06, c=0.1, deep=0.22, tilt=0.014, least=0.12):
    """A paving stone: the outline less its joint, standing from under the slab to `top` with a
    chamfer that runs right down its sides. Tilted a hair, so the paving isn't one flat sheet."""
    poly = tidy(poly)
    if len(poly) < 3 or abs(area(poly)) < least:
        return None
    per = sum(math.dist(poly[i], poly[i - 1]) for i in range(len(poly)))
    inr = 2 * abs(area(poly)) / per
    if inr - gap < 0.1:
        return None
    gap = min(gap, inr * 0.3)
    c = min(c, (inr - gap) * 0.4)
    low = inset(poly, gap)
    high = inset(poly, gap + c)
    cx, cy = middle(poly)
    tx = ty = dz = 0.0
    if rng:
        half = max(math.dist(q, (cx, cy)) for q in poly)
        tx, ty = rng.uniform(-tilt, tilt) / half, rng.uniform(-tilt, tilt) / half
        dz = rng.uniform(-0.008, 0.008)
    # (no bottom face: it's under the slab)
    bm = piece.bm
    a = [bm.verts.new((x, y, top - deep)) for x, y in low]
    b = [bm.verts.new((x, y, top + dz + (x - cx) * tx + (y - cy) * ty)) for x, y in high]
    for i in range(len(a)):
        j = (i + 1) % len(a)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(b)
    return a + b


def wedge(r0, r1, a0, a1):
    """One stone of a ring: straight-edged unless it's long."""
    if (a1 - a0) * math.radians(1) * r1 > 3.2:
        m = (a0 + a1) / 2
        return [pol(r1, a0), pol(r1, m), pol(r1, a1), pol(r0, a1), pol(r0, m), pol(r0, a0)]
    return [pol(r1, a0), pol(r1, a1), pol(r0, a1), pol(r0, a0)]


def course(r0, r1, a0, a1, n, shift=0.0, vary=0.0, rng=None):
    """A row of ring stones; `shift` moves the joints along by that share of a stone (the row's ends
    stay put)."""
    cuts = [a0 + (a1 - a0) * (i + shift) / n for i in range(0 if shift else 1, n)]
    if vary:
        w = (a1 - a0) / n
        cuts = [q + rng.uniform(-vary, vary) * w for q in cuts]
    cuts = [a0] + cuts + [a1]
    return [wedge(r0, r1, p, q) for p, q in zip(cuts, cuts[1:]) if q - p > 1e-6]


def bed_slab(piece, outline, top, bottom=-0.3):
    """The slab the joints show: a closed prism."""
    return piece.loft([[(x, y, bottom) for x, y in outline], [(x, y, top) for x, y in outline]])


def moved(pts, x=0.0, y=0.0, deg=0.0, s=1.0):
    """A 2D outline scaled, turned `deg` clockwise and moved."""
    a = math.radians(deg)
    c, k = math.cos(a), math.sin(a)
    return [(x + (p[0] * c + p[1] * k) * s, y + (-p[0] * k + p[1] * c) * s) for p in pts]


def mirror(half):
    """An outline symmetric about x = 0 from its right half (listed from bottom to top)."""
    return half + [(-x, y) for x, y in reversed(half) if abs(x) > 1e-6]


# the town's emblems, about 2 across, for inlays, banners and signs
TOWER = [(0.2, -1.0), (0.64, -1.0), (0.54, 0.22), (0.78, 0.4), (0.78, 0.96), (0.5, 0.96), (0.5, 0.68), (0.18, 0.68), (0.18, 0.96), (-0.18, 0.96), (-0.18, 0.68), (-0.5, 0.68), (-0.5, 0.96), (-0.78, 0.96), (-0.78, 0.4), (-0.54, 0.22), (-0.64, -1.0), (-0.2, -1.0), (-0.2, -0.62), (0.0, -0.42), (0.2, -0.62)]
SLIME = mirror([(0.0, -0.66), (0.26, -0.82), (0.5, -0.66), (0.78, -0.8), (1.06, -0.62), (1.0, -0.2), (0.88, 0.24), (0.62, 0.62), (0.26, 0.82), (0.0, 0.86)])
SWORD = [(0.0, 1.3), (0.15, 1.08), (0.13, -0.36), (0.46, -0.36), (0.46, -0.56), (0.1, -0.56), (0.1, -0.94), (0.2, -1.04), (0.0, -1.22), (-0.2, -1.04), (-0.1, -0.94), (-0.1, -0.56), (-0.46, -0.56), (-0.46, -0.36), (-0.13, -0.36), (-0.15, 1.08)]
CAP = mirror([(0.0, -0.04), (0.5, -0.1), (1.0, -0.06), (0.98, 0.26), (0.7, 0.66), (0.3, 0.88), (0.0, 0.94)])
STALK = mirror([(0.0, -0.9), (0.4, -0.86), (0.34, -0.5), (0.3, -0.04)])
ANCHOR = [(0.14, 0.34), (0.5, 0.34), (0.5, 0.1), (0.14, 0.1), (0.14, -0.6), (0.5, -0.5), (0.72, -0.2), (0.6, -0.14), (1.0, 0.06), (1.04, -0.4), (0.92, -0.32), (0.66, -0.76), (0.2, -0.96), (0.0, -1.12), (-0.2, -0.96), (-0.66, -0.76), (-0.92, -0.32), (-1.04, -0.4), (-1.0, 0.06), (-0.6, -0.14), (-0.72, -0.2), (-0.5, -0.5), (-0.14, -0.6), (-0.14, 0.1), (-0.5, 0.1), (-0.5, 0.34), (-0.14, 0.34), (-0.14, 0.5), (-0.3, 0.62), (-0.34, 0.84), (-0.2, 1.06), (0.0, 1.12), (0.2, 1.06), (0.34, 0.84), (0.3, 0.62), (0.14, 0.5)]


def star(n, r, q, spin=0.0):
    """An n-pointed star outline."""
    return [pol(r if k % 2 == 0 else q, spin + k * 180 / n) for k in range(n * 2)]


def inlay(piece, pts, z0, z1):
    return plate(piece, pts, z0, z1)


# ================================================================================ the ground


def plaza_centre():
    rng = rng_for("PlazaCentre")
    joint = Piece("Joints", "Slate", JOINT, collide="None")
    lime = Piece("Lime", "Limestone", LIME, collide="None")
    shade = Piece("Shade", "Limestone", SHADE, collide="None")
    dark = Piece("Dark", "Slate", DARK, collide="None")
    teal = Piece("Teal", "Marble", TEAL, collide="None")
    navy = Piece("Navy", "Marble", NAVY, collide="None")
    gold = Piece("Gold", "Metal", GOLD, collide="None", variant="Gold")
    green = Piece("Green", "Marble", SKIN_SLIME, collide="None")
    red = Piece("Red", "Marble", RED, collide="None")
    runes = Piece("Runes", "Neon", RUNE, collide="None", neon_light={"range": 16, "brightness": 0.9})

    bed_slab(joint, [pol(17, i * 5) for i in range(72)], 0.42)
    # the outer border, a ring of long stones with a gold stud between every third
    for i in range(36):
        stone(dark if i % 3 == 0 else shade, wedge(15.6, 17, i * 10 - 5, i * 10 + 5), 0.5, rng)
    for i in range(12):
        x, y = pol(16.3, i * 30)
        plate(gold, ngon(0.34, 6, x, y), 0.4, 0.545, 0.05)
    # the rose: eight long split points and eight thin ones, four medallions between
    holes, rounds = [], []
    for k in range(4):
        tip, r0, w = pol(15.45, k * 90), pol(9.62, k * 90), 2.15
        base = [moved([(s * w, 9.62)], deg=k * 90)[0] for s in (-1, 1)]
        holes.append([base[0], tip, base[1]])
        stone(lime, [base[0], tip, r0], 0.505, gap=0.05, c=0.07)
        stone(teal, [r0, tip, base[1]], 0.505, gap=0.05, c=0.07)
        for s in (-1, 1):
            a = k * 90 + s * 21.5
            tip, r0 = pol(13.6, a), pol(9.62, a)
            base = [moved([(q * 0.85, 9.62)], deg=a)[0] for q in (-1, 1)]
            holes.append([base[0], tip, base[1]])
            stone(shade, [base[0], tip, r0], 0.505, gap=0.04, c=0.06)
            stone(navy, [r0, tip, base[1]], 0.505, gap=0.04, c=0.06)
    for k in range(4):
        x, y = pol(12.7, 45 + k * 90)
        rounds.append((x, y))
        outer, inner = ngon(2.42, 24, x, y), ngon(2.02, 24, x, y)
        hoop(gold, [[(px, py, z) for px, py in pts] for pts, z in ((outer, 0.36), (outer, 0.5), (ngon(2.36, 24, x, y), 0.535), (ngon(2.1, 24, x, y), 0.535), (inner, 0.5), (inner, 0.36))])
        plate(navy, ngon(2.03, 24, x, y), 0.36, 0.49)
    z0, z1 = 0.44, 0.525

    def at(pts, k, s, dx=0.0, dy=0.0, spin=0.0):
        x, y = pol(12.7, 45 + k * 90)
        return moved(moved(pts, dx, dy, spin, s), x, y, 45 + k * 90)

    inlay(lime, at(TOWER, 0, 1.55), z0, z1)
    for dx in (-0.32, 0.32):
        inlay(navy, at(ngon(0.16, 5, spin=TAU / 4), 0, 1.2, dx, 0.05), z0, 0.545)
    inlay(green, at(SLIME, 1, 1.45), z0, z1)
    for dx in (-0.45, 0.45):
        inlay(dark, at(ngon(0.2, 6), 1, 1.0, dx, 0.12), z0, 0.545)
        inlay(lime, at(ngon(0.075, 4), 1, 1.0, dx + 0.09, 0.22), z0, 0.56)
    inlay(dark, at([(-0.34, -0.2), (0.0, -0.34), (0.34, -0.2), (0.26, -0.36), (0.0, -0.5), (-0.26, -0.36)], 1, 1.1), z0, 0.545)
    for s in (-1, 1):
        inlay(lime if s > 0 else gold, at(SWORD, 2, 1.4, spin=s * 42), z0, z1 + s * 0.012)
    inlay(lime, at(STALK, 3, 1.45, 0, -0.1), z0, z1 - 0.014)
    inlay(red, at(CAP, 3, 1.5, 0, -0.1), z0, z1)
    for dx, dy, r in ((-0.75, 0.35, 0.26), (0.1, 0.72, 0.3), (0.85, 0.25, 0.22)):
        inlay(lime, at(ngon(r, 7), 3, 1.0, dx, dy), z0, 0.545)
    # the field between
    rows = ((9.62, 11.1, 48), (11.1, 12.6, 52), (12.6, 14.1, 56), (14.1, 15.6, 60))
    for j, (r0, r1, n) in enumerate(rows):
        for i in range(n):
            a = (i + 0.5 * (j % 2)) / n * 360
            parts = [wedge(r0, r1, a, a + 360 / n)]
            for c in rounds:
                parts = [q for p in parts for q in minus_circle(p, c, 2.47, 0.3)]
            for p in minus_all(parts, holes, 0.3):
                stone((shade, lime, lime)[rng.randrange(3)], p, 0.5, rng, gap=0.05, c=0.07, least=0.2)
    # the kerb the spawn circle stands in
    for i in range(48):
        stone(dark if i % 2 else shade, wedge(8.6, 9.62, i * 7.5, i * 7.5 + 7.5), 0.5, rng, gap=0.05)
    # the spawn circle's ring: sixteen carved stones with a bevelled edge, a rune on each
    n = 16
    for i in range(n):
        a0, a1 = (i - 0.5) * 360 / n, (i + 0.5) * 360 / n
        rings = []
        for k in range(3):
            g = 0.06 * (1 - k)
            ring = []
            for r, z in ((8.5, 0.3), (8.5, 0.53), (8.12, 0.75), (6.02, 0.75), (5.86, 0.62), (5.86, 0.3)):
                a = a0 + (a1 - a0) * k / 2 + math.degrees(g / r)
                ring.append((*pol(r, a), z))
            rings.append(ring)
        (lime if i % 2 else shade).loft(rings)
    glyphs = (
        ((0, -0.6, 0, 0.6), (0, 0.5, 0.36, 0.14), (0, 0.5, -0.36, 0.14)),
        ((-0.3, -0.6, -0.3, 0.6), (-0.3, 0.6, 0.36, 0.1), (0.36, 0.1, -0.3, -0.16)),
        ((-0.36, 0.5, 0.36, -0.5), (0.36, 0.5, -0.36, -0.5)),
        ((0, -0.6, 0, 0.6), (-0.4, 0.0, 0.0, 0.42), (0.4, 0.0, 0.0, -0.42)),
        ((-0.36, -0.6, 0, 0.6), (0.36, -0.6, 0, 0.6), (-0.2, -0.1, 0.2, -0.1)),
        ((-0.36, -0.56, -0.36, 0.56), (0.36, -0.56, 0.36, 0.56), (-0.36, 0.3, 0.36, -0.3)),
        ((-0.4, 0.0, 0.0, 0.55), (0.0, 0.55, 0.4, 0.0), (0.4, 0.0, 0.0, -0.55), (0.0, -0.55, -0.4, 0.0)),
        ((-0.34, 0.6, 0.0, 0.1), (0.34, 0.6, 0.0, 0.1), (0.0, 0.1, 0.0, -0.6)),
    )
    for i in range(n):
        for s, (x0, y0, x1, y1) in enumerate(glyphs[i % 8]):
            d = Vector((x1 - x0, y1 - y0)).normalized()
            q = Vector((-d.y, d.x)) * 0.085
            e = d * 0.06
            pts = [(x0 - e.x + q.x, y0 - e.y + q.y), (x1 + e.x + q.x, y1 + e.y + q.y), (x1 + e.x - q.x, y1 + e.y - q.y), (x0 - e.x - q.x, y0 - e.y - q.y)]
            plate(runes, moved(pts, *pol(7.08, i * 360 / n), i * 360 / n), 0.6, 0.772 + s * 0.004)
    # the glowing groove, in eight arcs
    for k in range(8):
        arc = sector(5.5, 5.68, k * 45 + 4, k * 45 + 41, 6)
        plate(runes, arc, 0.5, 0.7)
    # the floor inside: a slab, a sunburst of wedges and a gold star
    plate(joint, [pol(5.87, i * 7.5) for i in range(48)], 0.3, 0.64)
    for k in range(16):
        a = k * 22.5
        stone((teal if k % 2 else lime), [pol(5.36, a), pol(5.36, a + 11.25), pol(5.36, a + 22.5), pol(2.5, a + 22.5), pol(2.5, a)], 0.74, rng, gap=0.05, c=0.08, deep=0.3)
    for k in range(12):
        stone(dark, wedge(1.72, 2.5, k * 30, k * 30 + 30), 0.74, rng, gap=0.05, c=0.07, deep=0.3)
    plate(navy, ngon(1.68, 24), 0.4, 0.735)
    plate(gold, star(8, 1.5, 0.62), 0.5, 0.76, 0.02)
    plate(runes, star(8, 0.5, 0.26, 22.5), 0.6, 0.785)
    return [joint, lime, shade, dark, teal, navy, gold, green, red, runes]


def drain_bars(iron, a, r0, r1, z, half=0.4):
    """An iron grating laid along a radial drain."""
    n = int((r1 - r0) / 0.55)
    with put(T(rot=(0, 0, -a)), iron):
        for i in range(n):
            r = r0 + (r1 - r0) * (i + 0.5) / n
            iron.box((half * 2, 0.2, 0.12), at=(0, r, z - 0.06))
        for s in (-1, 1):
            iron.box((0.13, r1 - r0, 0.14), at=(s * half, (r0 + r1) / 2, z - 0.045))


def plaza_quarter():
    rng = rng_for("PlazaQuarter")
    joint = Piece("Joints", "Slate", JOINT, collide="None")
    lime = Piece("Lime", "Limestone", LIME, collide="None")
    shade = Piece("Shade", "Limestone", SHADE, collide="None")
    dark = Piece("Dark", "Slate", DARK, collide="None")
    teal = Piece("Teal", "Marble", TEAL, collide="None")
    gold = Piece("Gold", "Metal", GOLD, collide="None", variant="Gold")
    iron = Piece("Grates", "Metal", IRON, collide="None")
    moss = Piece("Moss", "Grass", LEAF, collide="None")
    top = 0.45
    bed_slab(joint, sector(17, 37, -45, 45, 5), top - 0.08)
    drains = []
    for a in (-22.5, 22.5):
        drains.append([moved([p], deg=a)[0] for p in ((-0.5, 18.42), (0.5, 18.42), (0.5, 29.5), (-0.5, 29.5))])
        drain_bars(iron, a, 18.55, 28.62, top - 0.02)

    def lay(polys, pick, cut=True, **kw):
        for i, p in enumerate(polys):
            for q in minus_all([p], drains, 0.25) if cut else [p]:
                stone(pick(i), q, top, rng, **kw)

    mix = lambda i: (lime, lime, shade)[rng.randrange(3)]  # noqa: E731
    lay(course(17.02, 18.4, -45, 45, 16), lambda i: dark if i % 4 == 1 else shade, c=0.12)
    # two rows of flags with a teal cabochon let in where four corners meet
    gems = [moved(ngon(0.5, 4), *pol(20.5, -45 + 90 * i / 16), -45 + 90 * i / 16) for i in range(17) if i % 4]
    for r0, r1 in ((18.4, 20.5), (20.5, 22.7)):
        for p in course(r0, r1, -45, 45, 16):
            for q in minus_all([p], gems, 0.3):
                lay([q], mix)
    for g in gems:
        stone(teal, g, top + 0.005, None, gap=0.05, c=0.06)
    # the checkered band, between two thin courses
    lay(course(22.7, 23.15, -45, 45, 20), lambda i: shade, c=0.06)
    for j in range(2):
        lay(course(23.15 + j * 1.02, 24.17 + j * 1.02, -45, 45, 36), lambda i: dark if (i + j) % 2 else lime, gap=0.04, c=0.07)
    lay(course(25.19, 25.65, -45, 45, 22), lambda i: shade, c=0.06)
    lay(course(25.65, 28.75, -45, 45, 18, 0.5, 0.12, rng), mix)
    # the ring outside the beds
    lay(course(35.2, 36.98, -45, 45, 22), lambda i: dark if i % 5 == 2 else shade, cut=False, c=0.12)
    # the threshold between two beds: edging, a checkered field and a star medallion
    lay(course(28.75, 29.7, -11.1, 11.1, 8), lambda i: dark if i % 2 else shade, cut=False)
    lay(course(34.3, 35.2, -11.1, 11.1, 8), lambda i: shade if i % 2 else dark, cut=False)
    mid = (0.0, 32.0)
    for a0, a1 in ((-11.1, -9.2), (9.2, 11.1)):
        for q in course(29.7, 34.3, a0, a1, 1):
            m0, m1 = pol(32, a0), pol(32, a1)
            stone(shade, [q[0], q[1], m1, m0], top, rng)
            stone(shade, [m0, m1, q[2], q[3]], top, rng)
    for j in range(4):
        r0, r1 = 29.7 + j * 1.15, 30.85 + j * 1.15
        for s in (-1, 1):
            for i, p in enumerate(course(r0, r1, 4.45, 9.2, 2)):
                stone(teal if (i + j) % 2 else lime, [(s * x, y) for x, y in p], top, rng, gap=0.05, c=0.07)
    # the medallion's square: eight spandrels round it
    for k in range(8):
        a0, a1 = k * 45, k * 45 + 45
        q0, q1 = pol(2.12, a0), pol(2.12, a1)
        arc = [pol(2.12, a0 + 15 * j) for j in range(4)]
        e0, e1 = [(p[0] / max(abs(p[0]), abs(p[1])) * 2.3, p[1] / max(abs(p[0]), abs(p[1])) * 2.3) for p in (q0, q1)]
        poly = [(x + mid[0], y + mid[1]) for x, y in arc + [e1, e0]]
        stone(dark if k in (1, 2, 5, 6) else shade, poly, top, None, gap=0.035, c=0.05, least=0.05)
    outer, inner = ngon(2.06, 24, *mid), ngon(1.66, 24, *mid)
    hoop(shade, [[(x, y, z) for x, y in pts] for pts, z in ((outer, 0.3), (outer, top - 0.03), (ngon(1.99, 24, *mid), top + 0.02), (ngon(1.73, 24, *mid), top + 0.02), (inner, top - 0.03), (inner, 0.3))])
    plate(dark, ngon(1.67, 24, *mid), 0.3, top - 0.01)
    plate(gold, moved(star(8, 1.5, 0.6), *mid), 0.3, top + 0.025)
    plate(teal, moved(star(8, 0.62, 0.3, 22.5), *mid), 0.3, top + 0.04)
    # moss in a few joints at the beds' feet
    for a, r in ((-40, 28.3), (-31, 28.4), (-17, 28.35), (14, 28.4), (27, 28.3), (43, 28.35), (-11.4, 33), (11.2, 30.2)):
        moss_pad(moss, (*pol(r, a), top - 0.04), rng.uniform(0.7, 1.3), rng.uniform(0.4, 0.6), 0.12, rng, seg=7, sink=0.1)
    return [joint, lime, shade, dark, teal, gold, iron, moss]


def tuft(piece, x, y, z, rng, n=5, h=0.7, w=0.09, spread=0.14):
    """A clump of grass blades."""
    a0 = rng.uniform(0, 360)
    for k in range(n):
        a = a0 + k * 360 / n + rng.uniform(-25, 25)
        hh = h * rng.uniform(0.7, 1.15)
        ox, oy = pol(spread * rng.uniform(0.3, 1.0), a)
        blade(piece, (x + ox, y + oy, z), 90 - a, hh * rng.uniform(0.3, 0.6), hh, w)


def plaza_road_quarter():
    rng = rng_for("PlazaRoadQuarter")
    earth = Piece("Earth", "Ground", EARTH, collide="None")
    damp = Piece("Damp", "Mud", (122, 92, 68), collide="None")
    stones = Piece("Cobbles", "Slate", (160, 150, 138), collide="None")
    pale = Piece("CobblesPale", "Limestone", SHADE, collide="None")
    kerb = Piece("Kerb", "Limestone", LIME, collide="None")
    kerb2 = Piece("KerbShade", "Limestone", SHADE, collide="None")
    grass = Piece("Grass", "Grass", LEAF, collide="None")
    ruts = (46.6, 52.2)

    def wander(r, a):
        """Ruts wander a little; the same at both radial edges, so quarters join."""
        return r + 0.5 * math.sin(math.radians(a * 4)) * math.cos(math.radians(a * 8))

    prof = [(37.4, 0.28), (39.4, 0.3), (42.4, 0.28), (45.2, 0.3)]
    for r in ruts:
        prof += [(r - 0.72, 0.312), (r - 0.4, 0.2), (r + 0.4, 0.19), (r + 0.74, 0.31)]
        prof += [(r + 2.8, 0.28)] if r == ruts[0] else []
    prof += [(55.4, 0.29), (58.4, 0.275), (60.2, 0.3), (62.0, 0.28)]
    n = 20
    noise = {}
    for i in range(1, n):
        for k, (r, z) in enumerate(prof):
            noise[i, k] = rng.uniform(-0.02, 0.02) if 0.25 < z < 0.32 else rng.uniform(-0.008, 0.008)
    rings = []
    for i in range(n + 1):
        a = -45 + 90 * i / n
        ring = [(*pol(prof[0][0], a), -0.3)]
        for k, (r, z) in enumerate(prof):
            rr = wander(r, a) if 44 < r < 55 else r
            ring.append((*pol(rr, a), z + noise.get((i, k), 0.0)))
        ring.append((*pol(prof[-1][0], a), -0.3))
        rings.append(ring)
    earth.loft(rings)
    # kerbs: real blocks, one crooked, one sunk, one cracked in two
    for r0, r1, count in ((37.0, 37.92, 24), (61.42, 62.4, 36)):
        odd = {rng.randrange(3, count - 3): k for k in ("sunk", "split")}
        for i in range(count):
            a0, a1 = -45 + 90 * i / count, -45 + 90 * (i + 1) / count
            parts = [(a0, a1)]
            z = 0.55 + rng.uniform(-0.02, 0.0)
            if odd.get(i) == "sunk":
                z = 0.46
            elif odd.get(i) == "split":
                parts = [(a0, a0 + (a1 - a0) * 0.42), (a0 + (a1 - a0) * 0.42, a1)]
            for p0, p1 in parts:
                poly = inset([pol(r1, p0), pol(r1, p1), pol(r0, p1), pol(r0, p0)], 0.035)
                # its plaza side (or the walk's) is exactly on the circle
                poly = [pol(r1 if k < 2 else r0, math.degrees(math.atan2(x, y))) for k, (x, y) in enumerate(poly)]
                hi = inset(poly, 0.12)
                tz = rng.uniform(-0.015, 0.015)
                v = [[(x, y, -0.25) for x, y in poly], [(x, y, z - 0.12) for x, y in poly], [(x, y, z + (tz if k in (0, 3) else -tz)) for k, (x, y) in enumerate(hi)]]
                (kerb2 if (i * 7 + int(r0)) % 3 == 0 else kerb).loft(v)
    # embedded cobbles, thickest by the kerbs and between the ruts
    taken = []

    def free(x, y, s):
        return all(math.hypot(x - px, y - py) > s + ps for px, py, ps in taken)

    def cobble(x, y, s, z=0.345):
        taken.append((x, y, s * 1.05))
        k = rng.choice((5, 6, 6))
        spin = rng.uniform(0, TAU)
        sx, sy = rng.uniform(0.85, 1.2), rng.uniform(0.75, 1.0)
        th = rng.uniform(0, 180)
        pts = moved([(math.cos(spin + j / k * TAU) * s * sx * rng.uniform(0.86, 1.08), math.sin(spin + j / k * TAU) * s * sy * rng.uniform(0.86, 1.08)) for j in range(k)], x, y, th)
        stone(pale if rng.random() < 0.35 else stones, pts, z + rng.uniform(-0.015, 0.0), rng, gap=0.0, c=0.16, deep=0.3, tilt=0.006)

    # damp patches: low smooth puddly shapes a hair above the earth
    for r, a, sx, sy in ((43.0, -30, 2.4, 1.3), (42.2, 11, 1.7, 1.2), (56.4, -14, 2.6, 1.3), (56.2, 33, 2.2, 1.4), (43.4, 36, 1.8, 1.1), (49.5, 20, 1.5, 0.8), (57.2, -37, 1.7, 1.1)):
        x, y = pol(r, a)
        pts = moved([(math.cos(j / 11 * TAU) * sx * rng.uniform(0.75, 1.1), math.sin(j / 11 * TAU) * sy * rng.uniform(0.75, 1.1)) for j in range(11)], x, y, a + 8)
        taken.append((x, y, sx * 0.85))
        damp.loft([[(px, py, 0.1) for px, py in pts], [(px, py, 0.315) for px, py in pts], [(px, py, 0.337) for px, py in inset(pts, 0.12)]])
    # a crossing of worn flags in line with the plaza's gates, sunk where the ruts cross it
    for j in range(13):
        r0 = 38.1 + j * 1.79
        r1 = r0 + 1.79
        rm = (r0 + r1) / 2
        low = any(abs(rm - q) < 1.0 for q in ruts)
        shift = 0.5 * (j % 2)
        for i in range(-1, 4):
            x0 = -4.2 + (i + shift) * 2.8 + rng.uniform(-0.2, 0.2)
            x1 = x0 + 2.8 + rng.uniform(-0.15, 0.1)
            if abs((x0 + x1) / 2) > 4.6 or (abs((x0 + x1) / 2) > 2.6 and rng.random() < 0.22):
                continue
            mx, my = (x0 + x1) / 2, math.sqrt(max(1.0, rm * rm - ((x0 + x1) / 2) ** 2))
            hx, hy = (x1 - x0) / 2, 0.895
            pts = [(mx + sx * hx * rng.uniform(0.88, 1.0) , my + sy * hy * rng.uniform(0.9, 1.0)) for sx, sy in ((-1, -1), (0.1, -1.04), (1, -1), (1, 1), (-0.1, 1.04), (-1, 1))]
            stone(pale if rng.random() < 0.6 else stones, pts, 0.262 if low else 0.345, rng, gap=0.07, c=0.14, deep=0.3, tilt=0.008)
            taken.append((mx, my, 1.35))
    # setts laid along both kerbs, some missing
    for r0, r1, count in ((37.98, 38.7, 34), (60.66, 61.36, 54)):
        for i, p in enumerate(course(r0, r1, -45, 45, count)):
            if rng.random() < 0.2:
                continue
            stone(pale if rng.random() < 0.4 else stones, p, 0.33, rng, gap=0.07, c=0.12, deep=0.3, tilt=0.025)
            taken.append((*middle(p), 0.75))
    bands = ((39, 41.6, 26), (48.9, 50.0, 14), (57.4, 60.2, 36), (41, 44.2, 14), (54.9, 58, 18))
    for r0, r1, count in bands:
        # in loose clusters: each new cobble near the last one when there's room
        near = None
        for _ in range(count * 14):
            if count <= 0:
                break
            s = rng.uniform(0.5, 0.95)
            if near and rng.random() < 0.6:
                x, y = near[0] + rng.uniform(-2.2, 2.2), near[1] + rng.uniform(-1.6, 1.6)
            else:
                x, y = pol(rng.uniform(r0, r1), rng.uniform(-44, 44))
            r = math.hypot(x, y)
            a = math.degrees(math.atan2(x, y))
            if r0 <= r <= r1 and free(x, y, s * 1.08) and abs(a) < 45 - math.degrees((s * 1.2 + 0.2) / r):
                cobble(x, y, s)
                near = (x, y)
                count -= 1
    # grass along the kerbs and on the crown between the ruts
    for r, a in ((38.15, -41), (38.1, -26), (38.1, 14), (38.2, 31), (61.1, -43), (61.2, -33), (61.1, -19), (61.1, 11), (61.2, 24), (61.15, 38), (49.4, -35), (49.6, -14), (49.5, 33)):
        x, y = pol(r, a)
        moss_pad(grass, (x, y, 0.28), rng.uniform(0.9, 1.6), rng.uniform(0.6, 0.9), 0.16, rng, seg=7, sink=0.15)
        tuft(grass, x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2), 0.36, rng, n=4, h=0.62)
    return [earth, damp, stones, pale, kerb, kerb2, grass]


def plaza_walk_quarter():
    rng = rng_for("PlazaWalkQuarter")
    joint = Piece("Joints", "Slate", JOINT, collide="None")
    lime = Piece("Lime", "Limestone", LIME, collide="None")
    shade = Piece("Shade", "Limestone", SHADE, collide="None")
    mid = Piece("Mid", "Slate", MID, collide="None")
    dark = Piece("Dark", "Slate", DARK, collide="None")
    iron = Piece("Grates", "Metal", IRON, collide="None")
    moss = Piece("Moss", "Grass", LEAF, collide="None")
    top = 0.2
    bed_slab(joint, sector(62.4, 84, -45, 45, 2.5), top - 0.08)
    # the gutter along the inner edge: dished dark setts between two rows of kerb setts, with grates
    for p in course(62.42, 63.0, -45, 45, 24):
        stone(shade, p, top, rng, c=0.08)
    grates = (-29, 1, 31)
    for p in course(63.0, 63.9, -45, 45, 45):
        x, y = middle(p)
        a = math.degrees(math.atan2(x, y))
        if min(abs(a - g) for g in grates) > 1.3:
            stone(mid, p, top - 0.035, rng, c=0.1, deep=0.16, tilt=0.006)
    for g in grates:
        with put(T(rot=(0, 0, -g)), iron):
            for s in (-1, 1):
                iron.box((1.9, 0.14, 0.12), at=(0, 63.45 + s * 0.4, top - 0.05))
                iron.box((0.14, 0.94, 0.11), at=(s * 0.93, 63.45, top - 0.058))
            for i in range(5):
                iron.box((0.14, 0.8, 0.1), at=(-0.62 + i * 0.31, 63.45, top - 0.065))
    for p in course(63.9, 64.5, -45, 45, 24, 0.5):
        stone(shade, p, top, rng, c=0.08)
    # fans of cobbles: fish-scale arcs opening toward the plaza
    radius = math.radians(90) * 72 / 18
    v0, v1, umax = 64.5, 80.6, math.radians(45) * 72
    bands = ((0.0, 0.25, 1), (0.25, 0.62, 9), (0.62, 1.0, 13))

    def to_xy(p):
        return pol(p[1], math.degrees(p[0] / 72))

    for row in range(-1, 5):
        vc = v0 + 1.6 + row * radius
        for col in range(-6, 7):
            uc = (col + 0.5 * (row % 2)) * 2 * radius
            if abs(uc) > umax + radius - 0.1:
                continue
            for ring, (f0, f1, m) in enumerate(bands):
                q0, q1 = radius * f0, radius * f1
                for k in range(m):
                    if ring == 0:
                        pts = [(uc + x, vc + y) for x, y in ngon(q1, 8, spin=TAU / 16)]
                    else:
                        b0, b1 = math.pi * 1.5 + k / m * TAU, math.pi * 1.5 + (k + 1) / m * TAU
                        pts = [(uc + math.cos(b) * q, vc + math.sin(b) * q) for q, b in ((q0, b0), (q1, b0), (q1, b1), (q0, b1))]
                    if max(p[1] for p in pts) < v0 or min(p[1] for p in pts) > v1:
                        continue
                    for cx, cy in ((uc - radius, vc + radius), (uc + radius, vc + radius)):
                        if len(pts) < 3:
                            break
                        mx, my = middle(pts)
                        d = math.hypot(mx - cx, my - cy) or 1.0
                        nx, ny = (mx - cx) / d, (my - cy) / d
                        pts = clip(pts, (cx + nx * radius, cy + ny * radius), (nx, ny))
                    for at, nrm in (((0, v0), (0, 1)), ((0, v1), (0, -1)), ((-umax, 0), (1, 0)), ((umax, 0), (-1, 0))):
                        if len(pts) >= 3:
                            pts = clip(pts, at, nrm)
                    if len(pts) < 3 or abs(area(pts)) < 0.6:
                        continue
                    piece = (dark, lime, shade)[ring]
                    if ring and rng.random() < 0.3:
                        piece = (mid, mid, shade, lime)[rng.randrange(4)]
                    stone(piece, [to_xy(p) for p in tidy(pts, 0.4)], top, rng, gap=0.045, c=0.12)
    # the slab band outside
    for p in course(80.6, 81.1, -45, 45, 28):
        stone(mid, p, top, rng, c=0.08)
    for p in course(81.1, 83.98, -45, 45, 28, 0.5, 0.1, rng):
        stone(lime if rng.random() < 0.6 else shade, p, top, rng, gap=0.07, c=0.12)
    for a in (-40, -19, -4, 16, 27, 37):
        moss_pad(moss, (*pol(rng.uniform(62.7, 64.3), a), top - 0.06), rng.uniform(0.6, 1.1), 0.4, 0.09, rng, seg=6, sink=0.08)
        moss_pad(moss, (*pol(rng.uniform(80.4, 83), a + 5), top - 0.06), rng.uniform(0.8, 1.4), 0.5, 0.1, rng, seg=6, sink=0.08)
    return [joint, lime, shade, mid, dark, iron, moss]


def plaza_overlook():
    rng = rng_for("PlazaOverlook")
    joint = Piece("Joints", "Slate", JOINT, collide="None")
    lime = Piece("Lime", "Limestone", LIME, collide="None")
    shade = Piece("Shade", "Limestone", SHADE, collide="None")
    dark = Piece("Dark", "Slate", DARK, collide="None")
    mid = Piece("Mid", "Slate", MID, collide="None")
    teal = Piece("Teal", "Marble", TEAL, collide="None")
    gold = Piece("Gold", "Metal", GOLD, collide="None", variant="Gold")
    iron = Piece("Grates", "Metal", IRON, collide="None")
    moss = Piece("Moss", "Grass", LEAF, collide="None")
    top = 0.2
    # built facing north with y counted southwards (Y = -y), then turned round: here +Y is the sea
    edge, side = 86.0, 60.0
    corner = math.degrees(math.asin(side / 84.0))
    inner = [pol(62.4, 45 - 90 * i / 36) for i in range(37)]
    outline = inner + [pol(84, -45), pol(84, -corner), (-side, edge), (side, edge), pol(84, corner), pol(84, 45)]
    bed_slab(joint, outline, top - 0.08)
    k = math.sqrt(0.5)
    b = 1.9  # the border along the radial edges

    def inside(poly):
        """Clipped to the field: inside the borders."""
        for at, n in (((0, 0), (k, k)), ((0, 0), (-k, k))):
            poly = clip(poly, (at[0] + n[0] * b, at[1] + n[1] * b), n)
            if len(poly) < 3:
                return []
        for at, n in (((side - b, 0), (-1, 0)), ((-side + b, 0), (1, 0)), ((0, edge - 2.3), (0, -1))):
            poly = clip(poly, at, n)
            if len(poly) < 3:
                return []
        mx, my = middle(poly)
        d = math.hypot(mx, my)
        return clip(poly, (mx / d * 66.0, my / d * 66.0), (mx / d, my / d))

    # the gutter and border along the road's kerb (as on the other quarters)
    for p in course(62.42, 63.0, -45, 45, 30):
        stone(shade, p, top, rng, c=0.08)
    grates = (-29, 1, 31)
    for p in course(63.0, 63.9, -45, 45, 45):
        x, y = middle(p)
        a = math.degrees(math.atan2(x, y))
        if min(abs(a - g) for g in grates) > 1.3:
            stone(mid, p, top - 0.035, rng, c=0.1, deep=0.16, tilt=0.006)
    for g in grates:
        with put(T(rot=(0, 0, -g)), iron):
            for s in (-1, 1):
                iron.box((1.9, 0.14, 0.12), at=(0, 63.45 + s * 0.4, top - 0.05))
                iron.box((0.14, 0.94, 0.11), at=(s * 0.93, 63.45, top - 0.058))
            for i in range(5):
                iron.box((0.14, 0.8, 0.1), at=(-0.62 + i * 0.31, 63.45, top - 0.065))
    for p in course(63.9, 66.0, -45, 45, 30, 0.5):
        stone(shade if rng.random() < 0.6 else lime, p, top, rng, c=0.12)
    # borders along the radial edges and down the sides
    for s in (-1, 1):
        r0, r1 = 66.0, 84.0
        count = 6
        for i in range(count):
            t0, t1 = r0 + (r1 - r0) * i / count, r0 + (r1 - r0) * (i + 1) / count
            poly = [(s * k * t, k * t) for t in (t0, t1)] + [(s * k * t - s * k * b, k * t + k * b) for t in (t1, t0)]
            poly = clip(poly, (s * (side - b), 0), (-s, 0))
            poly = [p for p in clip(poly, (0, edge - 2.3), (0, -1))]
            stone(mid if i % 3 == 1 else shade, poly, top, rng, c=0.12)
        y = math.sqrt(84.0**2 - side**2)
        ys = [y + (edge - 2.3 - y) * i / 7 for i in range(8)]
        for i, (y0, y1) in enumerate(zip(ys, ys[1:])):
            poly = [(s * side, y0), (s * side, y1), (s * (side - b), y1), (s * (side - b), y0)]
            if i == 0:
                poly = [(s * (side - b), side - b + 0.1), (s * 59.4, 59.45), (s * side, 59.45), (s * side, y1), (s * (side - b), y1)]
            stone(mid if i % 3 == 2 else shade, poly, top, rng, c=0.12)
    # the worn edge over the sea: long coping blocks, nibbled on the outside
    xs = [-side + 2 * side * i / 34 for i in range(35)]
    for i, (a, c) in enumerate(zip(xs, xs[1:])):
        out = edge - 0.02
        poly = [(a, edge - 2.3), (c, edge - 2.3), (c, out), ((a + c) / 2 + rng.uniform(-0.5, 0.5), out - rng.choice((0, 0, 0.12, 0.2))), (a, out)]
        stone((shade, lime, lime, mid)[(i * 5) % 4] if i % 4 else shade, poly, top, rng, gap=0.05, c=0.16)
    # the wave band with its anchor medallion, across the terrace
    band0, band1 = 71.4, 75.2
    med = (0.0, 73.4)
    half = 6.2  # the medallion's square
    for s in (-1, 1):
        x = half
        n = 13
        w = (58.1 - x) / n
        for i in range(n):
            a, c = x + w * i, x + w * (i + 1)
            stone(dark, [(s * a, band0), (s * c, band0), (s * c, band1), (s * a, band1)], top - 0.01, None, gap=0.05, c=0.08)
            # a running wave, its curl round a pale drop
            pts = [(s * (a + 0.14 + px * (w - 0.28) * 0.97), band0 + 0.3 + pz * 3.2) for px, pz in WAVE]
            plate(teal, pts, 0.05, top + 0.018)
            plate(lime, ngon(0.24, 7, s * (a + w * 0.33), band0 + 3.2), 0.05, top + 0.022)
            plate(lime, ngon(0.15, 6, s * (a + w * 0.14), band0 + 2.5), 0.05, top + 0.022)
            for y0 in (band0 - 0.55, band1):
                stone(shade, [(s * a, y0), (s * c, y0), (s * c, y0 + 0.55), (s * a, y0 + 0.55)], top, rng, gap=0.04, c=0.06)
    for k8 in range(8):
        a0, a1 = k8 * 45, k8 * 45 + 45
        e0, e1 = [(q[0] / max(abs(q[0]), abs(q[1])) * half, q[1] / max(abs(q[0]), abs(q[1])) * half) for q in (pol(1, a0), pol(1, a1))]
        poly = [(x + med[0], y + med[1]) for x, y in [pol(5.28, a0 + 11.25 * j) for j in range(5)] + [e1, e0]]
        stone(mid if k8 in (0, 3, 4, 7) else lime, poly, top, None, gap=0.05, c=0.08)
    for i in range(18):
        p = [(med[0] + x, med[1] + y) for x, y in wedge(4.2, 5.2, i * 20, i * 20 + 20)]
        stone(shade if i % 2 else dark, p, top, rng, gap=0.04, c=0.08)
    plate(teal, ngon(4.17, 36, *med), 0.0, top - 0.012)
    outer, inner2 = ngon(3.95, 36, *med), ngon(3.65, 36, *med)
    hoop(gold, [[(x, y, z) for x, y in pts] for pts, z in ((outer, 0.05), (outer, top + 0.015), (inner2, top + 0.015), (inner2, 0.05))])
    # the anchor's crown points out to sea, so it reads as you walk down to the steps
    plate(lime, moved(ANCHOR, med[0], med[1] + 0.1, 0, 2.75), 0.05, top + 0.012)
    plate(teal, ngon(0.52, 8, med[0], med[1] + 2.4), 0.06, top + 0.036)
    # the field: big dressed flags in courses, broken joints, a few split across
    def field(y0, y1, n, shift, split=False):
        w = 2 * 58.2 / n
        for i in range(-1, n + 1):
            x0 = -58.2 + (i + shift) * w
            poly = inside([(x0, y0), (x0 + w, y0), (x0 + w, y1), (x0, y1)])
            if len(poly) < 3:
                continue
            parts = [poly]
            if split:
                parts = [clip(poly, (-half, 0), (-1, 0)), clip(poly, (half, 0), (1, 0))]
            for p in parts:
                if len(p) < 3 or abs(area(p)) < 0.5:
                    continue
                tone = (lime, lime, lime, shade, shade, shade, mid, lime, shade, mid)[rng.randrange(10)]
                if rng.random() < 0.08 and abs(area(p)) > 8:
                    mx, my = middle(p)
                    n2 = (math.cos(0.5), math.sin(0.5)) if rng.random() < 0.5 else (math.cos(-0.6), math.sin(-0.6))
                    for d in (n2, (-n2[0], -n2[1])):
                        stone(tone, clip(p, (mx, my), d), top, rng, gap=0.045, c=0.1)
                else:
                    stone(tone, p, top, rng, gap=0.06, c=0.13)

    rows = [(44.6, 47.6), (47.6, 50.6), (50.6, 53.8), (53.8, 57.0), (57.0, 60.2), (60.2, 63.6), (63.6, 67.2), (67.2, band0 - 0.55)]
    for i, (y0, y1) in enumerate(rows):
        field(y0, y1, 22 + (i % 2), 0.5 * (i % 2), i == 7)
    field(band1 + 0.55, 79.6, 22, 0.0, True)
    field(79.6, edge - 2.3, 23, 0.5)
    for x, y in ((-54, 84.9), (-31, 85.2), (-13, 84.8), (19, 85.1), (38, 84.9), (55, 85.1), (-47, 60), (50, 64), (-20, 69.5), (27, 78.6), (58.2, 72)):
        moss_pad(moss, (x, y, top - 0.06), rng.uniform(0.8, 1.6), rng.uniform(0.4, 0.8), 0.1, rng, seg=7, sink=0.08)
    pieces = [joint, lime, shade, mid, dark, teal, gold, iron, moss]
    for p in pieces:
        for v in p.bm.verts:
            v.co.x, v.co.y = -v.co.x, -v.co.y
    return pieces



# ================================================================================ shared parts


def piece(name, material, color, **kw):
    kw.setdefault("collide", "None")
    return Piece(name, material, color, **kw)


def beam(p, a, b, w, h, up=(0, 0, 1), taper=1.0):
    """A bar of section w x h from a to b."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    up = Vector(up)
    if abs(d.dot(up)) > 0.98:
        up = Vector((0, 1, 0))
    s = d.cross(up).normalized()
    u = s.cross(d)

    def ring(q, k):
        return [tuple(q + s * (sx * w / 2 * k) + u * (sy * h / 2 * k)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    return p.loft([ring(a, 1.0), ring(b, taper)])


def rod(p, pts, r, sides=5, steps=0, tip=None):
    """A round bar along points (smoothed when steps is given)."""
    pts = spline(pts, steps) if steps else pts
    radii = [r] * len(pts) if not isinstance(r, (list, tuple)) else [r[0] + (r[1] - r[0]) * i / (len(pts) - 1) for i in range(len(pts))]
    return p.tube(pts, radii, sides=sides, tip=tip)


def scroll(p, m, pts, r=0.07, sides=3, steps=7):
    """A wrought-iron curl: points in X/Z of frame m."""
    return rod(p, [tuple(m @ Vector((x, 0, z))) for x, z in pts], r, sides, steps)


def leafball(p, at, r, rng, squash=(1, 1, 1), rough=0.1, subdiv=2):
    """A clipped ball of leaves."""
    v = p.ball(r, at=at, squash=squash, subdiv=subdiv, rot=(rng.uniform(0, 90), rng.uniform(0, 90), rng.uniform(0, 90)))
    for q in v:
        d = q.co - Vector(at)
        q.co = Vector(at) + d * (1 + rng.uniform(-rough, rough))
    return v


def lumps(p, at, w, d, h, rng, seg=9, sink=0.2, knobs=2):
    """A leafy mound: two uneven rings and a crown."""
    x, y, z = at
    f = [rng.uniform(0.82, 1.12) for _ in range(seg)]
    rings = []
    for k, zz in ((1.0, -sink), (0.8, h * 0.6)):
        rings.append([(x + math.cos(i / seg * TAU) * w / 2 * k * f[(i + int(zz * 9)) % seg], y + math.sin(i / seg * TAU) * d / 2 * k * f[i], z + zz + rng.uniform(-0.08, 0.08) * h) for i in range(seg)])
    return p.loft(rings, tip=(x, y, z + h))


def sprig(p, at, normal, r, rng):
    """One leaf standing out of a clipped bush."""
    m = aim(at, normal, rng.uniform(0, TAU))
    return p.loft([[tuple(m @ Vector(q)) for q in ((r * 0.55, 0, -0.06), (0, r, -0.02), (-r * 0.55, 0, -0.06), (0, -r, -0.1))]], tip=tuple(m @ Vector((0, r * 0.3, r * 0.5))))


def sprigs(p, at, r, n, rng, size=0.22, squash=(1, 1, 1), low=-0.2):
    """Leaves scattered over a ball."""
    for k in range(n):
        z = 1 - (1 - low) * (k + 0.5) / n
        a = k * 2.39996 + rng.uniform(-0.3, 0.3)
        q = math.sqrt(max(0.0, 1 - z * z))
        d = Vector((math.cos(a) * q, math.sin(a) * q, z))
        sprig(p, Vector(at) + Vector([d[i] * r * 0.96 * squash[i] for i in range(3)]), d, size * rng.uniform(0.8, 1.2), rng)


def blossom(p, at, r, normal=(0, 0, 1), spin=0.0, petals=5, dish=0.3):
    """A flower head: a petalled cup with a raised middle (the same colour)."""
    m = aim(at, normal, spin)
    outer = [tuple(m @ Vector((*q, r * dish))) for q in star(petals, r, r * 0.55)]
    return p.loft([outer], tip=tuple(m @ Vector((0, 0, -r * 0.5))))


def heart(p, at, r, normal=(0, 0, 1)):
    """A flower's middle."""
    m = aim(at, normal)
    return p.loft([[tuple(m @ Vector((*pol(r, k * 120), 0))) for k in range(3)]], tip=tuple(m @ Vector((0, 0, r * 0.9))))


def flowers(leaf, petal, middle_, at, w, d, h, n, rng, r=0.26, knots=True):
    """A clump: a leafy mound with n blossoms standing on it."""
    x, y, z = at
    lumps(leaf, at, w, d, h, rng, seg=8)
    a0 = rng.uniform(0, 360)
    for k in range(n):
        a = a0 + k * 360 / n + rng.uniform(-20, 20)
        q = 0.0 if n > 3 and k == 0 else rng.uniform(0.5, 0.8)
        ox, oy = pol(1, a)
        px, py = x + ox * q * w / 2, y + oy * q * d / 2
        nrm = Vector((ox * q * 0.8, oy * q * 0.8, 1.0))
        c = (px, py, z + h * (1.06 - 0.42 * q * q))
        blossom(petal, c, r * rng.uniform(0.85, 1.15), nrm, rng.uniform(0, 2))
        if middle_ is not None:
            heart(middle_, Vector(c) + nrm.normalized() * r * 0.28, r * 0.34, nrm)


def lantern(frame_, glow, cap_, m, w=0.5, h=1.0):
    """A square-ish six-sided lantern standing in frame m: w its half width, h the glass's height."""
    with put(m, *dict.fromkeys((frame_, glow, cap_))):
        lathe(frame_, [(w * 0.5, -0.14), (w * 1.02, -0.02), (w * 1.02, 0.08)], seg=6)
        lathe(glow, [(w * 0.62, 0.0), (w * 0.84, h + 0.02)], seg=6)
        for k in range(6):
            x, y = math.cos(k * TAU / 6), math.sin(k * TAU / 6)
            beam(frame_, (x * w * 0.72, y * w * 0.72, 0.0), (x * w * 0.95, y * w * 0.95, h + 0.04), 0.11, 0.11, up=(x, y, 0))
        lathe(cap_, [(w * 0.9, h - 0.06), (w * 1.3, h), (w * 1.3, h + 0.1), (w * 0.7, h + 0.34), (w * 0.36, h + 0.48)], seg=6, tip=h + 0.66)
        lathe(cap_, [(w * 0.18, -0.34), (w * 0.3, -0.24), (w * 0.2, -0.1)], seg=5)


def barrel(wood, iron, m, r=0.95, h=2.5, seg=10, lid=True, hoops=(0.16, 0.38, 0.84)):
    with put(m, wood, iron):
        prof = [(r * 0.8, 0.0), (r * 0.95, h * 0.25), (r, h * 0.5), (r * 0.95, h * 0.75), (r * 0.8, h)]
        if lid:
            prof += [(r * 0.7, h), (r * 0.7, h - 0.14)]
        lathe(wood, prof, seg=seg)
        for t in hoops:
            rr = r * (1 - 0.2 * (2 * t - 1) ** 2)
            torus_band(iron, rr, t * h, 0.11, 0.05, seg)


def torus_band(p, r, z, half, out, seg=12):
    """A flat hoop round local Z."""
    prof = ((r + out, z - half), (r + out, z + half), (r - 0.1, z))
    return hoop(p, [[(math.cos(k / seg * TAU) * rr, math.sin(k / seg * TAU) * rr, zz) for k in range(seg)] for rr, zz in prof])


def crate(wood, dark, m, w, d, h, rng, boards=3, open_top=False):
    """A slatted crate standing in frame m."""
    with put(m, wood, dark):
        for sx, sy, sw in ((0, 1, w), (0, -1, w), (1, 0, d), (-1, 0, d)):
            for i in range(boards):
                z0 = h * i / boards + 0.03
                z1 = h * (i + 1) / boards - 0.03
                q = rng.uniform(0, 0.03)
                if sy:
                    wood.box((sw - 0.12, 0.14, z1 - z0), at=(0, sy * (d / 2 - 0.12 - q), (z0 + z1) / 2))
                else:
                    wood.box((0.14, sw - 0.12, z1 - z0), at=(sx * (w / 2 - 0.12 - q), 0, (z0 + z1) / 2))
        for sx in (-1, 1):
            for sy in (-1, 1):
                dark.box((0.3, 0.3, h + 0.06), at=(sx * (w / 2 - 0.14), sy * (d / 2 - 0.14), h / 2 + 0.0))
        wood.box((w - 0.3, d - 0.3, 0.16), at=(0, 0, 0.12))
        if not open_top:
            n = max(2, int(d / 0.6))
            for i in range(n):
                wood.box((w - 0.04, d / n - 0.06, 0.14), at=(0, -d / 2 + (i + 0.5) * d / n, h + 0.06 + rng.uniform(0, 0.02)))


def bed_wall(p, r0, r1, a0, a1, prof, n):
    """A wall along an arc; prof is [(k, z)], k from 0 (inner face) to 1 (outer face)."""
    rings = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        rings.append([(*pol(r0 + (r1 - r0) * k, a), z) for k, z in prof])
    return p.loft(rings)


# ================================================================================ flower beds


def _bed(which):
    rng = rng_for("PlazaBed" + which)
    lime = piece("Walls", "Limestone", LIME)
    shade = piece("Trim", "Limestone", SHADE)
    iron = piece("Railing", "Metal", IRON)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    soil = piece("Soil", "Ground", SOIL)
    leaf = piece("Leaf", "LeafyGrass", LEAF)
    dark = piece("LeafDark", "LeafyGrass", LEAF_DARK)
    light = piece("LeafLight", "Grass", LEAF_LIGHT)
    pink = piece("Pink", "SmoothPlastic", PINK if which == "A" else VIOLET)
    yellow = piece("Yellow", "SmoothPlastic", YELLOW)
    white = piece("White", "SmoothPlastic", WHITE)
    extra = piece("Extra", "SmoothPlastic", VIOLET if which == "A" else RED)
    bark = piece("Bark", "Wood", OAK)
    pale = piece("Pale", "SmoothPlastic", (250, 182, 202))
    out = [lime, shade, iron, gold, soil, leaf, dark, light, pink, yellow, white, extra, bark, pale]
    aw = 33.4  # the curved walls run into the end piers
    n = 14
    # walls: plinth, body, coping, with pilasters and carved panels on their outer faces
    for r0, r1, face, ap in ((28.64, 29.7, -1, 30.8), (34.3, 35.36, 1, 31.5)):
        k = (lambda q: q) if face < 0 else (lambda q: 1 - q)  # 0 is always the face people see
        bed_wall(shade, r0, r1, -aw, aw, [(k(0.0), 0.25), (k(0.0), 0.95), (k(0.08), 1.1), (k(1.0), 1.1), (k(1.0), 0.25)], n)
        bed_wall(lime, r0, r1, -aw, aw, [(k(0.12), 1.0), (k(0.12), 2.5), (k(1.0), 2.5), (k(1.0), 1.0)], n)
        bed_wall(shade, r0, r1, -aw, aw, [(k(0.09), 2.36), (k(0.0), 2.46), (k(0.0), 2.7), (k(0.1), 2.8), (k(1.02), 2.8), (k(1.12), 2.7), (k(1.12), 2.4)], n)
        rf = r0 + 0.14 if face < 0 else r1 - 0.14
        bays = 8
        for i in range(bays):
            a = -ap + 2 * ap * (i + 0.5) / bays
            with put(T(*pol(rf, a), 0, rot=(0, 0, -a + (180 if face < 0 else 0))), lime, shade, gold):
                # (local +Y is out of the wall)
                w = rf * math.radians(2 * ap / bays)
                if i:
                    shade.box((0.62, 0.3, 1.4), at=(-w / 2, 0.0, 1.72))
                px = w / 2 - 0.66
                # a sunk panel's frame, with a lozenge between two leaves
                hoop(shade, [[(x, y, z) for x, z in rect(-q, q, 1.75 - h, 1.75 + h)] for q, h, y in ((px, 0.46, -0.1), (px, 0.46, 0.04), (px - 0.07, 0.4, 0.09), (px - 0.18, 0.3, -0.1))])
                for x, hx, hz in ((0, 0.34, 0.26), (-0.82, 0.42, 0.17), (0.82, 0.42, 0.17)):
                    shade.loft([[(x - hx, -0.05, 1.75), (x, -0.05, 1.75 - hz), (x + hx, -0.05, 1.75), (x, -0.05, 1.75 + hz)]], tip=(x, 0.13, 1.75))
    # end walls and their piers with ball finials
    for s in (-1, 1):
        with put(T(*pol(32, s * 33.45), 0, rot=(0, 0, -s * 33.45)), lime, shade, gold):
            cbox(shade, (1.18, 4.6, 0.86), at=(0, 0, 0.68), c=0.08)
            lime.box((0.96, 4.6, 1.5), at=(0, 0, 1.75))
            cbox(shade, (1.2, 4.4, 0.42), at=(0, 0, 2.58), c=0.08)
            for q in (-1, 1):
                with put(T(q * 0.48, 0, 0, rot=(0, 0, -90 * q)), shade):
                    for x in (-0.95, 0.95):
                        hoop(shade, [[(x + dx, y, z) for dx, z in rect(-k, k, 1.75 - h, 1.75 + h)] for k, h, y in ((0.75, 0.46, -0.1), (0.75, 0.46, 0.04), (0.68, 0.4, 0.09), (0.57, 0.3, -0.1))])
                        shade.loft([[(x - 0.3, -0.05, 1.75), (x, -0.05, 1.5), (x + 0.3, -0.05, 1.75), (x, -0.05, 2.0)]], tip=(x, 0.13, 1.75))
        for r, half in ((29.34, 0.84), (34.66, 0.84)):
            a = s * (34.5 - math.degrees(0.86 / r))
            with put(T(*pol(r, a), 0, rot=(0, 0, -a)), lime, shade, gold):
                cbox(shade, (half * 2, half * 2, 0.9), at=(0, 0, 0.7), c=0.1)
                cbox(lime, (1.48, 1.48, 2.0), at=(0, 0, 2.0), c=0.06)
                for q in (0, 1, 2, 3) if r < 30 else (0, 1 if s < 0 else 3):
                    with put(T(rot=(0, 0, 90 * q)), shade):
                        slab(shade, [(-0.42, 1.4), (0.42, 1.4), (0.42, 2.6), (0.0, 2.86), (-0.42, 2.6)], 0.6, 0.79, 0.06, 0.0)
                cbox(shade, (1.7, 1.7, 0.36), at=(0, 0, 3.1), c=0.1)
                cbox(lime, (1.3, 1.3, 0.3), at=(0, 0, 3.36), c=0.08)
                lathe(shade, [(0.42, 3.4), (0.42, 3.62), (0.26, 3.74), (0.52, 4.0), (0.62, 4.28), (0.48, 4.58), (0.18, 4.76)], seg=8)
                lathe(gold, [(0.18, 4.66), (0.2, 4.82)], seg=6, tip=5.1)
    # the railing on the outer wall: two rails, spear-headed bars, a ring and scrolls in each bay
    rr, ar = 34.9, 31.3
    bays = 10
    for z, h, w in ((3.02, 0.16, 0.14), (4.72, 0.18, 0.2)):
        rings = []
        for i in range(16):
            a = -ar + 2 * ar * i / 15
            rings.append([(*pol(rr - w / 2, a), z), (*pol(rr + w / 2, a), z), (*pol(rr + w / 2, a), z + h), (*pol(rr - w / 2, a), z + h)])
        iron.loft(rings)
    for i in range(bays + 1):
        a = -ar + 2 * ar * i / bays
        x, y = pol(rr, a)
        with put(T(x, y, 0, rot=(0, 0, -a)), iron, gold):
            lathe(iron, [(0.3, 2.74), (0.3, 2.92), (0.17, 3.06), (0.17, 4.9), (0.26, 5.0)], seg=4, spin=TAU / 8)
            lathe(gold, [(0.1, 4.95), (0.22, 5.18)], seg=5, tip=5.54)
        if i == bays:
            break
        am = a + ar / bays
        w = rr * math.radians(2 * ar / bays)
        with put(T(*pol(rr, am), 0, rot=(0, 0, -am)), iron, gold):
            for dx in (-1.34, -0.95, 0.95, 1.34):
                beam(iron, (dx, 0, 2.95), (dx, 0, 5.1), 0.11, 0.11)
                iron.loft([[(dx - 0.15, 0, 5.04), (dx, -0.1, 5.04), (dx + 0.15, 0, 5.04), (dx, 0.1, 5.04)]], tip=(dx, 0, 5.48))
            torus(iron, 0.56, 0.075, at=(0, 0, 3.94), rot=(90, 0, 0), seg=10, sides=3)
            lathe(gold, [(0.12, -0.14), (0.24, 0.0), (0.12, 0.14)], at=(0, 0, 3.94), rot=(90, 0, 0), seg=6)
            for q in (-1, 1):
                beam(iron, (q * 0.56, 0, 3.94), (q * 0.1, 0, 3.94), 0.1, 0.1)
                beam(iron, (0, 0, 3.94 + q * 0.84), (0, 0, 3.94 + q * 0.1), 0.12, 0.12)
    # soil, crowned a little
    bed_wall(soil, 29.55, 34.45, -33.4, 33.4, [(0, 0.5), (0, 2.46), (0.2, 2.5), (0.5, 2.58), (0.8, 2.5), (1, 2.46), (1, 0.5)], 14)

    def ring_clumps(r, a0, a1, petal, count, w, h, middle_, n=4, foliage=leaf, rb=0.28):
        for i in range(count):
            a = a0 + (a1 - a0) * (i + 0.5) / count + rng.uniform(-0.4, 0.4)
            flowers(foliage, petal, middle_, (*pol(r + rng.uniform(-0.12, 0.12), a), 2.48), w * rng.uniform(0.9, 1.12), w * rng.uniform(0.85, 1.0), h * rng.uniform(0.85, 1.15), n, rng, rb)

    def grasses(r, a, h, count=7):
        x, y = pol(r, a)
        for k in range(count):
            q = k * 360 / count + rng.uniform(-15, 15)
            hh = h * rng.uniform(0.7, 1.1)
            blade(light, (x + pol(0.18, q)[0], y + pol(0.18, q)[1], 2.5), 90 - q, hh * rng.uniform(0.25, 0.6), hh, 0.13)

    def spire(p, r, a, h, foliage=leaf):
        """A lupin: a stacked spike of florets on a leafy foot."""
        x, y = pol(r, a)
        lumps(foliage, (x, y, 2.48), 0.9, 0.9, 0.5, rng, seg=6)
        lean = (rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1))
        rings = []
        for j in range(5):
            t = j / 4
            rad = (0.12, 0.27, 0.24, 0.19, 0.12)[j]
            rings.append([(x + lean[0] * t + math.cos(q / 5 * TAU + j * 0.6) * rad, y + lean[1] * t + math.sin(q / 5 * TAU + j * 0.6) * rad, 2.75 + h * t) for q in range(5)])
        p.loft(rings, tip=(x + lean[0], y + lean[1], 2.75 + h * 1.22))

    if which == "A":
        # a blossoming cherry in the middle
        x, y = pol(32.1, 0)
        rod(bark, [(x, y, 2.3), (x + 0.12, y, 3.6), (x - 0.15, y + 0.1, 5.0), (x + 0.05, y, 6.4)], (0.42, 0.22), 7, 5)
        for dx, dy, dz in ((1.2, 0.2, 6.9), (-1.2, -0.3, 6.6), (0.2, 0.9, 7.0), (0.1, -0.9, 6.5)):
            rod(bark, [(x - 0.1, y + 0.05, 5.1), (x + dx * 0.5, y + dy * 0.5, 5.9), (x + dx, y + dy, dz)], (0.18, 0.1), 5, 3)
        crown = ((0.0, 0.1, 8.3, 1.35), (1.45, 0.25, 7.3, 1.1), (-1.4, -0.2, 7.1, 1.15), (0.2, 1.25, 7.2, 1.0), (0.0, -1.2, 7.0, 1.05), (0.85, -0.7, 7.95, 0.85), (-0.85, 0.75, 8.0, 0.85), (1.9, -0.75, 6.75, 0.65), (-1.95, 0.55, 6.6, 0.7))
        for k, (dx, dy, z, r) in enumerate(crown):
            leafball(pale if k in (0, 5, 6) else pink, (x + dx, y + dy, z), r, rng, (1, 1, 0.8), 0.1)
        for k in range(14):
            c = crown[k % 9]
            q, t = k * 2.4 + rng.uniform(-0.4, 0.4), rng.uniform(-0.1, 0.8)
            d = Vector((math.cos(q) * math.sqrt(1 - t * t), math.sin(q) * math.sqrt(1 - t * t), t))
            blossom(white, Vector((x + c[0], y + c[1], c[2])) + Vector((d.x, d.y, d.z * 0.8)) * c[3] * 1.02, 0.26, d)
        # fallen petals round its foot
        for k in range(6):
            q = k * 60 + rng.uniform(-15, 15)
            px, py = pol(rng.uniform(0.7, 1.5), q)
            blossom(pink, (x + px, y + py, 2.62), 0.15, (rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 1), dish=0.1)
        for a, r, s in ((-10, 33.2, 0.95), (10, 33.2, 0.95), (-21.5, 32.6, 1.15), (21.5, 32.6, 1.15), (-29.6, 33.3, 0.8), (29.6, 33.3, 0.8)):
            bx, by = pol(r, a)
            leafball(dark, (bx, by, 2.5 + s * 0.72), s, rng, (1, 1, 0.92), 0.05)
            sprigs(leaf, (bx, by, 2.5 + s * 0.72), s, 12, rng)
        ring_clumps(30.35, -31, -12.5, white, 7, 1.3, 0.62, yellow)
        ring_clumps(30.35, -11.5, 11.5, yellow, 8, 1.3, 0.62, None)
        ring_clumps(30.35, 12.5, 31, white, 7, 1.3, 0.62, yellow)
        for a in (-27, -24.5, 24.5, 27, -15.6, -13.6, 13.6, 15.6):
            spire(extra, 31.9 + rng.uniform(-0.2, 0.2), a, 1.5 + rng.uniform(-0.2, 0.3))
        for a, r in ((-17.5, 33.2), (17.5, 33.2), (-5.5, 33.5), (5.5, 33.5), (-26, 33.3), (26, 33.3)):
            grasses(r, a, 1.9)
    else:
        # two topiaries: three balls on a stem, in a low clipped ring
        for a in (-17.5, 17.5):
            x, y = pol(32.1, a)
            rod(bark, [(x, y, 2.3), (x, y, 7.6)], 0.17, 6)
            for z, r in ((4.0, 1.15), (5.95, 0.88), (7.4, 0.62)):
                leafball(dark, (x, y, z), r, rng, (1, 1, 0.94), 0.045)
                sprigs(leaf, (x, y, z), r, int(14 * r), rng, 0.2, low=-0.6)
            torus(leaf, 1.25, 0.34, at=(x, y, 2.62), seg=12, sides=5)
        # a birdbath in the middle, with a little blue bird on the rim
        x, y = pol(32.1, 0)
        with put(T(x, y, 0), lime, shade, gold, extra):
            lathe(shade, [(0.75, 2.3), (0.75, 2.7), (0.6, 2.82), (0.34, 3.0), (0.26, 3.4), (0.36, 3.7), (0.24, 3.9), (0.36, 4.12)], seg=10)
            lathe(lime, [(0.3, 4.0), (0.9, 4.2), (1.3, 4.46), (1.34, 4.6), (1.12, 4.6), (0.95, 4.42)], seg=12)
        water = piece("Water", "Glass", (110, 190, 220), transparency=0.15)
        with put(T(x, y, 0), water):
            lathe(water, [(0.9, 4.38), (1.06, 4.53)], seg=12)
        bird = piece("Bird", "SmoothPlastic", (74, 132, 200))
        with put(T(x + 1.14, y - 0.4, 4.58, rot=(0, 0, 140)), bird, yellow):
            lathe(bird, [(0.1, 0.0), (0.26, 0.14), (0.28, 0.34), (0.2, 0.5), (0.22, 0.62), (0.14, 0.76)], seg=7, tip=0.82, squash=(0.9, 1.1))
            bird.loft([[(-0.1, -0.2, 0.26), (0.1, -0.2, 0.26), (0.1, -0.2, 0.36), (-0.1, -0.2, 0.36)], [(-0.07, -0.56, 0.44), (0.07, -0.56, 0.44), (0.07, -0.56, 0.5), (-0.07, -0.56, 0.5)]])
            yellow.loft([[(-0.07, 0.16, 0.58), (0.07, 0.16, 0.58), (0.0, 0.16, 0.7)]], tip=(0, 0.42, 0.6))
        out += [water, bird]
        # a low clipped hedge waving along the back, hedge balls at its ends
        rings = []
        for i in range(25):
            a = -11.5 + 23 * i / 24
            h = 3.25 + 0.28 * math.cos(i / 24 * TAU * 3)
            q = 33.55
            rings.append([(*pol(q - 0.5, a), 2.4), (*pol(q + 0.5, a), 2.4), (*pol(q + 0.42, a), h), (*pol(q - 0.42, a), h)])
        dark.loft(rings)
        for a, r, s in ((-27.5, 32.9, 1.1), (27.5, 32.9, 1.1), (-12.6, 33.2, 0.85), (12.6, 33.2, 0.85)):
            bx, by = pol(r, a)
            leafball(dark, (bx, by, 2.5 + s * 0.72), s, rng, (1, 1, 0.92), 0.05)
            sprigs(leaf, (bx, by, 2.5 + s * 0.72), s, 12, rng)
        ring_clumps(30.35, -31, -21.5, pink, 4, 1.3, 0.62, yellow)
        ring_clumps(30.35, -20.5, -9.5, extra, 4, 1.3, 0.62, yellow)
        ring_clumps(30.35, -8.5, 8.5, white, 6, 1.3, 0.62, yellow)
        ring_clumps(30.35, 9.5, 20.5, extra, 4, 1.3, 0.62, yellow)
        ring_clumps(30.35, 21.5, 31, pink, 4, 1.3, 0.62, yellow)
        ring_clumps(31.9, -10.5, -4, yellow, 2, 1.3, 0.7, None)
        ring_clumps(31.9, 4, 10.5, yellow, 2, 1.3, 0.7, None)
        for a in (-24.5, -22.6, 22.6, 24.5):
            spire(pink, 32.2 + rng.uniform(-0.3, 0.3), a, 1.6)
        for a, r in ((-22.2, 33.6), (22.2, 33.6), (-30.8, 33.0), (30.8, 33.0)):
            grasses(r, a, 2.0)
    # low cushions between, so little bare soil shows
    for k in range(16):
        a = -30.5 + k * 61 / 15
        if abs(a) < 3 or (which == "B" and abs(abs(a) - 17.5) < 3.5):
            continue
        lumps(light if k % 3 == 1 else leaf, (*pol(31.55 + 0.25 * math.sin(k * 2.1) + (0.9 if abs(a) > 20 and k % 2 else 0.0), a), 2.5), rng.uniform(1.0, 1.4), rng.uniform(0.9, 1.1), rng.uniform(0.35, 0.5), rng, seg=7)
    # ivy spilling over the inner wall, kept off the carved faces' middles
    for a in (-28.4, 23.4) if which == "A" else (-23.4, 28.4):
        x, y = pol(28.56, a)
        ux, uy = pol(1, a)
        for k in range(5):
            dx = (k - 2) * 0.4
            px, py = x + uy * dx, y - ux * dx
            drop = (0.6, 1.2, 1.5, 0.9, 0.5)[k]
            back = (0.5, 0.75, 1.1, 0.7, 0.45)[k]
            pts = [(px + ux * back, py + uy * back, 2.84), (px + ux * 0.15, py + uy * 0.15, 2.9), (px - ux * 0.02, py - uy * 0.02, 2.5), (px, py, 2.6 - drop)]
            ribbon(dark if k % 2 else leaf, pts, [0.16, 0.32, 0.3, 0.2], (uy, -ux, 0), 0.09)
        lumps(leaf, (x + ux * 1.15, y + uy * 1.15, 2.7), 1.7, 1.0, 0.5, rng, seg=8)
        lumps(dark, (x + ux * 0.75 + uy * 0.8, y + uy * 0.75 - ux * 0.8, 2.72), 0.8, 0.7, 0.34, rng, seg=7)
    return out


def plaza_bed_a():
    return _bed("A")


def plaza_bed_b():
    return _bed("B")


# ================================================================================ balustrade, lamps


def plaza_balustrade():
    rng = rng_for("PlazaBalustrade")
    lime = piece("Stone", "Limestone", LIME)
    shade = piece("StoneShade", "Limestone", SHADE)
    soil = piece("Soil", "Ground", SOIL)
    leaf = piece("Leaf", "LeafyGrass", LEAF)
    pink = piece("Flowers", "SmoothPlastic", PINK)
    yellow = piece("Hearts", "SmoothPlastic", YELLOW)
    # the rail: from inside its own pier to just inside the next module's
    x0, x1 = -2.6, 4.1
    mid, w = (x0 + x1) / 2, x1 - x0
    cbox(shade, (w, 1.36, 0.46), at=(mid, 0, 0.13), c=0.08)
    cbox(lime, (w, 1.12, 0.36), at=(mid, 0, 0.46), c=0.06)
    # the handrail: moulded under its edge
    lime.loft([[(x, y, z) for y, z in ((-0.42, 2.62), (-0.42, 2.76), (-0.7, 2.94), (-0.7, 3.14), (-0.52, 3.28), (0.52, 3.28), (0.7, 3.14), (0.7, 2.94), (0.42, 2.76), (0.42, 2.62))] for x in (x0, x1)])
    prof = [(0.3, 0.58), (0.3, 0.82), (0.17, 0.94), (0.36, 1.32), (0.33, 1.56), (0.16, 2.1), (0.25, 2.28), (0.16, 2.4), (0.3, 2.66)]
    for i in range(6):
        lathe(shade if i % 2 else lime, prof, at=(-1.74 + i * 1.06, 0, 0), seg=8, spin=TAU / 16)
    # the pier, with a planter let into its top
    px = -3.12
    cbox(shade, (1.76, 1.6, 0.8), at=(px, 0, 0.3), c=0.1)
    cbox(lime, (1.5, 1.4, 2.3), at=(px, 0, 1.7), c=0.06)
    for q, face in ((0, 0.7), (180, 0.7)):
        with put(T(px, 0, 0, rot=(0, 0, q)), shade, lime):
            slab(shade, [(-0.5, 0.95), (0.5, 0.95), (0.5, 2.5), (-0.5, 2.5)], 0.5, face + 0.05, 0.05, 0.0)
            slab(lime, [(-0.28, 1.72), (0, 1.2), (0.28, 1.72), (0, 2.24)], 0.5, face + 0.12, 0.06, 0.0)
    cbox(shade, (1.84, 1.6, 0.3), at=(px, 0, 2.9), c=0.09)
    # planter bowl (square, hollow): four sides
    hoop(lime, [[(px + sx * k, sy * k, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for k, z in ((0.56, 2.96), (0.66, 3.06), (0.78, 3.34), (0.78, 3.4), (0.6, 3.4), (0.54, 3.1))])
    soil.box((1.18, 1.18, 0.4), at=(px, 0, 3.1))
    for dx, dy, h in ((-0.3, 0.26, 0.5), (0.3, 0.28, 0.56), (0.02, -0.3, 0.62)):
        flowers(leaf, pink, yellow, (px + dx, dy, 3.26), 0.74, 0.7, h, 3, rng, 0.22)
    ribbon(leaf, [(px + 0.45, 0.4, 3.4), (px + 0.56, 0.86, 3.46), (px + 0.58, 0.9, 3.0), (px + 0.5, 0.86, 2.4)], [0.16, 0.24, 0.2, 0.1], (1, 0, 0), 0.07)
    ribbon(leaf, [(px - 0.4, -0.3, 3.4), (px - 0.5, -0.86, 3.46), (px - 0.5, -0.9, 3.0), (px - 0.56, -0.86, 2.2)], [0.16, 0.24, 0.2, 0.1], (1, 0, 0), 0.07)
    moss = leaf
    for x, y in ((-1.2, 0.72), (1.6, -0.72), (3.0, 0.7)):
        moss_pad(moss, (x, y, 0.0), rng.uniform(0.7, 1.1), 0.4, 0.2, rng, seg=6, sink=0.1)
    return [lime, shade, soil, leaf, pink, yellow]


def plaza_pier():
    lime = piece("Stone", "Limestone", LIME)
    shade = piece("StoneShade", "Limestone", SHADE)
    iron = piece("Iron", "Metal", IRON)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    glow = piece("Glow", "Neon", GLOW, neon_light={"range": 16, "brightness": 0.9})
    cbox(shade, (2.1, 2.1, 0.85), at=(0, 0, 0.32), c=0.12)
    cbox(lime, (1.8, 1.8, 0.4), at=(0, 0, 0.86), c=0.1)
    cbox(lime, (1.62, 1.62, 2.6), at=(0, 0, 2.2), c=0.06)
    for q in range(4):
        with put(T(rot=(0, 0, 90 * q)), shade, lime, gold):
            slab(shade, [(-0.56, 1.25), (0.56, 1.25), (0.56, 2.75), (0.0, 3.05), (-0.56, 2.75)], 0.5, 0.87, 0.06, 0.0)
            slab(gold, moved(TOWER, 0, 2.0, 0, 0.42), 0.8, 0.94, 0.02, 0.0)
    cbox(shade, (2.1, 2.1, 0.32), at=(0, 0, 3.42), c=0.1)
    cbox(lime, (1.76, 1.76, 0.34), at=(0, 0, 3.7), c=0.12)
    lathe(iron, [(0.56, 3.8), (0.56, 3.98), (0.3, 4.1), (0.2, 4.3), (0.3, 4.44)], seg=8)
    lantern(iron, glow, iron, T(0, 0, 4.6), 0.62, 1.3)
    lathe(gold, [(0.12, 6.4), (0.17, 6.52), (0.1, 6.64)], seg=6, tip=6.9)
    return [lime, shade, iron, gold, glow]


def _lamp_base(lime, shade, iron, gold, s=1.0):
    """The stone foot and iron pedestal of a lamp post."""
    with put(T(s=s), lime, shade, iron, gold):
        lathe(shade, [(1.06, -0.1), (1.06, 0.62), (0.96, 0.74)], seg=8, spin=TAU / 16)
        lathe(lime, [(0.86, 0.6), (0.86, 1.3), (0.98, 1.4), (0.98, 1.56), (0.82, 1.68)], seg=8, spin=TAU / 16)
        for q in range(4):
            with put(T(rot=(0, 0, 90 * q)), gold):
                slab(gold, [(-0.2, 0.82), (0.2, 0.82), (0.2, 1.06), (0, 1.24), (-0.2, 1.06)], 0.7, 0.85, 0.03, 0.0)
        lathe(iron, [(0.66, 1.6), (0.66, 1.8), (0.46, 1.96), (0.5, 2.1), (0.34, 2.5), (0.3, 3.0), (0.22, 3.2)], seg=8)
        torus_band(gold, 0.3, 2.94, 0.12, 0.06, 8)


def plaza_lamp():
    lime = piece("Stone", "Limestone", LIME)
    shade = piece("StoneShade", "Limestone", SHADE)
    iron = piece("Iron", "Metal", IRON)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    glow = piece("Glow", "Neon", GLOW, neon_light={"range": 24, "brightness": 1.1})
    _lamp_base(lime, shade, iron, gold)
    revolve(iron, T(), [(0.24, 3.0), (0.2, 9.0), (0.18, 10.6)], seg=12, flute=0.045)
    for z, r in ((5.2, 0.22), (8.7, 0.22)):
        lathe(gold, [(r, z - 0.16), (r + 0.12, z), (r, z + 0.16)], seg=8)
    lathe(iron, [(0.2, 9.2), (0.36, 9.4), (0.36, 9.9), (0.2, 10.1)], seg=8)
    lathe(iron, [(0.2, 10.5), (0.4, 10.7), (0.4, 10.86), (0.24, 11.0)], seg=8)
    lathe(gold, [(0.2, 10.9), (0.44, 11.16), (0.46, 11.4), (0.26, 11.66), (0.14, 11.8), (0.22, 11.95), (0.1, 12.1)], seg=8, tip=12.5)
    for s in (-1, 1):
        # the arm: a swan neck out of the collar, with scrolls in its crook and under it
        rod(iron, [(s * 0.2, 0, 9.5), (s * 0.7, 0, 10.4), (s * 1.5, 0, 10.75), (s * 1.95, 0, 10.35), (s * 1.95, 0, 9.96)], 0.11, 5, 9)
        scroll(iron, T(), [(s * 0.24, 10.3), (s * 0.7, 10.0), (s * 1.05, 10.14), (s * 0.95, 10.42), (s * 0.74, 10.3)], 0.07, 4, 7)
        scroll(iron, T(), [(s * 0.2, 8.95), (s * 0.75, 9.2), (s * 0.95, 9.7), (s * 0.66, 9.86), (s * 0.58, 9.6)], 0.07, 4, 7)
        lathe(gold, [(0.1, -0.1), (0.2, 0.06), (0.1, 0.22)], at=(s * 1.95, 0, 9.9), seg=6)
        lantern(iron, glow, gold, T(s * 1.95, 0, 8.16), 0.6, 1.12)
        scroll(gold, T(), [(s * 1.3, 10.74), (s * 1.56, 11.1), (s * 1.9, 11.06), (s * 1.84, 10.82)], 0.07, 4, 5)
    return [lime, shade, iron, gold, glow]


def plaza_lamp_small():
    lime = piece("Stone", "Limestone", LIME)
    shade = piece("StoneShade", "Limestone", SHADE)
    iron = piece("Iron", "Metal", IRON)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    glow = piece("Glow", "Neon", GLOW, neon_light={"range": 20, "brightness": 1.0})
    leaf = piece("Leaf", "LeafyGrass", LEAF)
    pink = piece("Flowers", "SmoothPlastic", PINK)
    rng = rng_for("PlazaLampSmall")
    _lamp_base(lime, shade, iron, gold, 0.8)
    revolve(iron, T(), [(0.19, 2.4), (0.15, 8.2)], seg=12, flute=0.035)
    lathe(gold, [(0.16, 4.3), (0.27, 4.44), (0.16, 4.58)], seg=8)
    lathe(iron, [(0.16, 7.6), (0.28, 7.76), (0.28, 8.1), (0.2, 8.3)], seg=8)
    lathe(gold, [(0.2, 8.2), (0.3, 8.4), (0.16, 8.64)], seg=8, tip=9.0)
    # one arm over the front, with the lantern; behind, a short arm with a basket of flowers
    rod(iron, [(0, 0.1, 7.5), (0, 0.5, 8.7), (0, 1.2, 9.4), (0, 1.75, 9.05), (0, 1.8, 8.55)], 0.1, 5, 9)
    with put(T(rot=(0, 0, 90)), iron):
        scroll(iron, T(), [(0.18, 8.1), (0.6, 8.0), (0.9, 8.3), (0.72, 8.56), (0.54, 8.36)], 0.065, 4, 6)
        scroll(iron, T(), [(-0.16, 7.3), (-0.5, 7.55), (-1.1, 7.6), (-1.25, 7.36), (-1.1, 7.22)], 0.075, 4, 7)
    lantern(iron, glow, gold, T(0, 1.8, 6.86), 0.58, 1.08)
    lathe(gold, [(0.08, 8.4), (0.15, 8.5), (0.08, 8.6)], at=(0, 1.8, 0), seg=6)
    for k in range(3):
        x, y = pol(0.42, k * 120)
        rod(iron, [(0, -1.18, 7.35), (x, -1.18 + y, 6.6)], 0.045, 3)
    lathe(iron, [(0.16, 5.9), (0.46, 6.1), (0.56, 6.5)], at=(0, -1.18, 0), seg=8)
    flowers(leaf, pink, None, (0, -1.18, 6.46), 1.5, 1.5, 0.55, 8, rng, 0.25)
    for k in range(5):
        x, y = pol(0.55, k * 72 + 20)
        leafball(leaf, (x, -1.18 + y, 6.36 - 0.12 * (k % 2)), 0.36, rng, (1, 1, 0.9), 0.1, 1)
        blossom(pink, (x * 1.5, -1.18 + y * 1.5, 6.42 - 0.12 * (k % 2)), 0.22, (x, y, 0.25))
    return [lime, shade, iron, gold, glow, leaf, pink]


def plaza_bench():
    rng = rng_for("PlazaBench")
    wood = piece("Slats", "Wood", HONEY)
    iron = piece("Iron", "Metal", IRON)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    # (front +Y: the seat looks that way, the back is at -Y)
    for i, y in enumerate((0.95, 0.55, 0.15, -0.25)):
        cbox(wood, (5.9, 0.34, 0.16), at=(rng.uniform(-0.04, 0.04), y, 1.72 + 0.03 * (i == 0)), rot=(0, 0, rng.uniform(-0.3, 0.3)), c=0.04)
    for z in (2.1, 2.55, 3.0, 3.45):
        y = -0.62 - (z - 1.8) * 0.26
        cbox(wood, (5.9, 0.16, 0.34), at=(rng.uniform(-0.04, 0.04), y, z), rot=(-14.5, 0, rng.uniform(-0.3, 0.3)), c=0.04)
    for x in (-2.55, 0.0, 2.55):
        # legs, seat bearer and back stile in one run of bars
        rod(iron, [(x, 1.05, 0.0), (x, 0.82, 0.7), (x, 1.0, 1.36), (x, 0.9, 1.56)], 0.1, 5, 5)
        beam(iron, (x, 1.02, 1.56), (x, -0.5, 1.56), 0.16, 0.16)
        rod(iron, [(x, -0.95, 0.0), (x, -0.6, 0.8), (x, -0.42, 1.56), (x, -0.84, 2.4), (x, -1.22, 3.72)], 0.1, 5, 7)
        lathe(gold, [(0.09, 0), (0.17, 0.12), (0.09, 0.26)], at=(x, -1.24, 3.66), seg=6)
        rod(iron, [(x, -0.62, 0.72), (x, 0.0, 0.92), (x, 0.8, 0.72)], 0.07, 4, 4)
        for y in (1.05, -0.95):
            iron.box((0.36, 0.4, 0.14), at=(x, y, 0.05))
        if x:
            # arm rests with a curl at the front
            rod(iron, [(x, -0.84, 2.5), (x, 0.0, 2.62), (x, 0.8, 2.52), (x, 1.12, 2.22), (x, 0.9, 2.04), (x, 0.74, 2.2)], 0.09, 5, 9)
            rod(iron, [(x, 0.5, 1.6), (x, 0.28, 2.0), (x, 0.5, 2.5)], 0.07, 4, 4)
            cbox(wood, (0.34, 1.3, 0.12), at=(x, 0.05, 2.74), c=0.03)
    beam(iron, (-2.55, 0.0, 0.92), (2.55, 0.0, 0.92), 0.09, 0.12)
    return [wood, iron, gold]


def plaza_signpost():
    rng = rng_for("PlazaSignpost")
    oak = piece("Post", "Wood", OAK)
    boards = piece("Boards", "Wood", HONEY)
    pale = piece("Emblems", "SmoothPlastic", CREAM)
    iron = piece("Iron", "Metal", IRON)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    stone_ = piece("Stones", "Limestone", SHADE)
    grass = piece("Grass", "Grass", LEAF)
    glow = piece("Glow", "Neon", GLOW, neon_light={"range": 10, "brightness": 0.8})
    rod(oak, [(0, 0, 0.0), (0.03, 0.0, 2.5), (-0.04, 0.02, 5.4), (0.0, 0.0, 8.3)], (0.46, 0.34), 8, 5)
    lathe(oak, [(0.44, 8.2), (0.52, 8.36), (0.44, 8.5)], seg=8)
    lathe(gold, [(0.3, 8.44), (0.4, 8.6), (0.2, 8.8)], seg=8, tip=9.1)
    # a collar of stones round its foot
    for k in range(7):
        a = k / 7 * 360 + rng.uniform(-8, 8)
        x, y = pol(0.86, a)
        s = rng.uniform(0.42, 0.56)
        v = stone_.ball(s, at=(x, y, 0.16), squash=(1.0, 0.9, 0.75), subdiv=1, rot=(0, 0, rng.uniform(0, 90)))
        stone_.jitter(v, 0.05, rng)
    for a in (40, 170, 290):
        tuft(grass, *pol(1.35, a), 0.0, rng, n=5, h=0.7)
    for z in (4.2, 5.2, 6.2, 7.2):
        torus_band(iron, 0.49 - 0.0145 * z, z, 0.07, 0.04, 8)

    def board(z, yaw, length, tilt, emblem, s, h=0.78, broken=False):
        """An arrow board, its tip away from the post; carved on both faces."""
        pts = [(0.0, -h / 2), (length - 0.5, -h / 2), (length, 0.0), (length - 0.5, h / 2), (0.0, h / 2), (0.14, 0.12), (0.0, -0.1)]
        if broken:
            pts = [(0.0, -h / 2), (length - 0.75, -h / 2), (length - 0.6, -h / 2 + 0.2), (length - 0.42, -h / 2 + 0.16), (length, 0.0), (length - 0.5, h / 2), (0.0, h / 2), (0.14, 0.12), (0.0, -0.1)]
        x0 = -0.62
        with put(T(0, 0, z, rot=(0, tilt, yaw)), boards, pale, iron):
            with put(T(x0, 0.42, 0), boards):
                slab(boards, pts, -0.11, 0.11, 0.05)
            for q in (0.32, 0.52):
                iron.box((0.12, 0.1, 0.12), at=(x0 + q + 0.1, 0.5, 0.2 * (1 if q < 0.4 else -1)))
            for f in (-1, 1):
                for e, col in emblem:
                    q = [(x0 + length * 0.62 + px * s * f, pz * s) for px, pz in e]
                    slab(pale if col else iron, q, 0.42 + (0.04 if f > 0 else -0.15), 0.42 + (0.15 if f > 0 else -0.04))

    coin = [(ngon(0.9, 10), True)]
    hammer = [([(-0.16, -0.95), (0.16, -0.95), (0.16, 0.2), (0.7, 0.2), (0.7, 0.8), (-0.7, 0.8), (-0.85, 0.5), (-0.7, 0.2), (-0.16, 0.2)], True)]
    board(7.2, 28, 3.5, -4, [(TOWER, True)], 0.3)
    board(6.2, 196, 3.2, 3, coin, 0.28)
    board(5.2, -62, 2.9, 5, hammer, 0.28, broken=True)
    board(4.2, 118, 2.9, -3, [(ANCHOR, True)], 0.29)
    # a little lantern on a bracket
    rod(iron, [(0.0, 0.3, 8.0), (0.0, 0.8, 8.2), (0.0, 1.0, 8.0)], 0.06, 4, 4)
    lantern(iron, glow, iron, T(0, 1.0, 7.1, s=0.62), 0.5, 0.95)
    return [oak, boards, pale, iron, gold, stone_, grass, glow]


def plaza_banner_pole():
    lime = piece("Stone", "Limestone", LIME)
    shade = piece("StoneShade", "Limestone", SHADE)
    iron = piece("Iron", "Metal", IRON)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    navy = piece("Cloth", "Fabric", NAVY, variant="RoyalVelvet")
    trim = piece("ClothTrim", "Fabric", GOLD)
    _lamp_base(lime, shade, iron, gold, 1.0)
    lathe(iron, [(0.24, 3.0), (0.2, 9.0), (0.16, 14.4)], seg=8)
    for z in (4.4, 13.7):
        lathe(gold, [(0.2, z - 0.16), (0.32, z), (0.2, z + 0.16)], seg=8)
    # a gold tower on the tip
    lathe(gold, [(0.2, 14.3), (0.36, 14.5), (0.2, 14.7)], seg=8)
    with put(T(0, 0, 15.3), gold):
        slab(gold, moved(TOWER, 0, 0, 0, 0.7), -0.22, 0.22, 0.05)
    # the yard, held off the pole on its front, with scrolled brackets
    rod(iron, [(-2.0, 0.42, 13.3), (2.0, 0.42, 13.3)], 0.12, 6)
    beam(iron, (0, 0, 13.3), (0, 0.5, 13.3), 0.3, 0.3)
    for s in (-1, 1):
        lathe(gold, [(0.14, 0), (0.24, 0.14), (0.14, 0.3)], at=(s * 2.0, 0.42, 13.3), rot=(0, 90 * s, 0), seg=6)
        with put(T(0, 0.2, 0), iron):
            scroll(iron, T(), [(s * 0.16, 12.2), (s * 0.7, 12.5), (s * 0.9, 13.0), (s * 1.4, 13.16)], 0.07, 4, 6)
    # the banner: a swallow-tailed cloth, rippling toward its tails
    half, top, length = 1.62, 13.3, 8.2

    def drop(z):
        """How far the cloth hangs forward at height z."""
        t = (top - z) / length
        return 0.42 + 0.2 * math.sin(t * 5.2) * t

    def hang(p, outline, y0, y1):
        """An outline in X/Z laid on the cloth, from y0 to y1 in front of its middle."""
        bm = p.bm
        a = [bm.verts.new((x, drop(z) + y1, z)) for x, z in outline]
        b = [bm.verts.new((x, drop(z) + y0, z)) for x, z in outline]
        bm.faces.new(a)
        bm.faces.new(list(reversed(b)))
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((b[i], b[j], a[j], a[i]))

    def cloth(p, x0, x1, zs, y0, y1, end=None):
        """A strip of cloth in steps down, x0 and x1 functions of z or numbers."""
        rings = []
        for z in zs:
            a = x0(z) if callable(x0) else x0
            c = x1(z) if callable(x1) else x1
            rings.append([(a, drop(z) + y0, z), (c, drop(z) + y0, z), (c, drop(z) + y1, z), (a, drop(z) + y1, z)])
        return p.loft(rings)

    zs = [top - 0.02 - i * 0.72 for i in range(10)]
    low = zs[-1]
    cloth(navy, -half, half, zs, -0.07, 0.07)
    for s in (-1, 1):
        # the tails
        q = [(s * half, low), (s * half, low - 2.0), (0.0, low - 0.1), (0.0, low)]
        navy.loft([[(x, drop(low) + y, z) for x, z in q] for y in (-0.07, 0.07)])
        cloth(trim, s * half - 0.13, s * half + 0.13, zs, -0.11, 0.11)
        e = [(s * half + s * 0.13, low + 0.02), (s * half + s * 0.13, low - 2.2), (0.0, low - 0.3), (0.0, low + 0.0), (s * (half - 0.13), low - 1.68), (s * (half - 0.13), low + 0.02)]
        trim.loft([[(x, drop(low) + y, z) for x, z in e] for y in (-0.112, 0.112)])
        lathe(gold, [(0.06, 0.0), (0.17, 0.2)], at=(s * (half - 0.05), drop(low), low - 2.46), seg=6, tip=0.42)
    cloth(trim, -half - 0.1, half + 0.1, [top + 0.21, top + 0.2, top - 0.2, top - 0.22], -0.2, 0.2)
    # the emblem, on both faces: sewn strips following the cloth
    cz = 10.2
    for f in (0.06, -0.12):
        hang(trim, [(x * 0.95, cz + z * 1.25) for x, z in TOWER], f, f + 0.06 + (0.02 if f > 0 else 0.0))
    for f in (0.06, -0.12):
        hang(trim, [(x, 7.7 + y) for x, y in star(5, 0.5, 0.22)], f, f + 0.07)
        for s in (-1, 1):
            hang(trim, [(s * 0.95 + x, 7.95 + y) for x, y in star(5, 0.32, 0.14)], f, f + 0.07)
    return [lime, shade, iron, gold, navy, trim]


def plaza_hedge():
    rng = rng_for("PlazaHedge")
    lime = piece("Stone", "Limestone", LIME)
    shade = piece("StoneShade", "Limestone", SHADE)
    leaf = piece("Leaf", "LeafyGrass", LEAF)
    dark = piece("LeafDark", "LeafyGrass", LEAF_DARK)
    white = piece("Flowers", "SmoothPlastic", WHITE)
    # a stone trough in four blocks a side
    xs = [-3.97, -1.9, 0.15, 2.1, 3.97]
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        cbox(shade if i % 2 else lime, (b - a - 0.04, 2.3, 0.86), at=((a + b) / 2, 0, 0.36), c=0.09, jit=0.015, rng=rng)
    # the clipped body: a battered box of leaves with knocked corners and a ball at each third
    nx = 14
    outline = [(-0.98, 0.7), (-0.2, 0.7), (0.98, 0.7), (1.05, 1.35), (1.0, 2.0), (0.95, 2.6), (0.78, 2.94), (0.3, 3.04), (-0.3, 3.04), (-0.78, 2.94), (-0.95, 2.6), (-1.0, 2.0), (-1.05, 1.35)]
    rings = []
    for i in range(nx + 1):
        x = -3.95 + 7.9 * i / nx
        e = 0.9 if i in (0, nx) else 1.0
        ring = []
        for k, (y, z) in enumerate(outline):
            j = 0.075 if k > 2 else 0.0
            ring.append((x + (rng.uniform(-j, j) if 0 < i < nx else 0), y * e + rng.uniform(-j, j), z + rng.uniform(-j, j) - (0.1 if e < 1 and k > 5 else 0)))
        rings.append(ring)
    leaf.loft(rings)
    # a darker skirt low down, where it's thickest
    rings = []
    for i in range(nx + 1):
        x = -3.9 + 7.8 * i / nx
        h = 1.25 + 0.16 * (i % 2) + rng.uniform(-0.08, 0.08)
        rings.append([(x, -1.1, 0.74), (x, 1.1, 0.74), (x, 1.15, 0.95), (x, 1.08, h), (x, 0.8, h + 0.1), (x, -0.8, h + 0.1), (x, -1.08, h), (x, -1.15, 0.95)])
    dark.loft(rings)
    for x, r in ((-2.7, 0.78), (0.0, 0.95), (2.7, 0.78)):
        leafball(dark, (x, 0, 2.84 + r * 0.3), r, rng, (1, 1, 0.78), 0.06)
        sprigs(leaf, (x, 0, 2.84 + r * 0.3), r, 9, rng, 0.2, (1, 1, 0.78), low=0.3)
    for k in range(34):
        s_ = 1 if k % 2 else -1
        x = -3.6 + (k // 2) * 7.2 / 16 + rng.uniform(-0.15, 0.15)
        sprig(dark if k % 3 == 0 else leaf, (x, s_ * 0.97, rng.uniform(1.5, 2.75)), (0, s_, rng.uniform(0.0, 0.6)), rng.uniform(0.2, 0.3), rng)
    for x, y, z, n in ((-2.6, 1.0, 2.2, (0, 1, 0.2)), (-0.4, 1.02, 1.75, (0, 1, 0)), (1.5, 0.98, 2.4, (0, 1, 0.2)), (3.0, 1.02, 1.8, (0, 1, 0)), (-1.4, 0.2, 3.1, (0, 0, 1)), (1.5, -0.3, 3.1, (0, 0, 1)), (-3.0, -1.02, 1.9, (0, -1, 0)), (0.2, -1.0, 2.2, (0, -1, 0)), (2.3, -1.02, 1.7, (0, -1, 0))):
        blossom(white, (x, y, z), 0.26, n)
    for k, x in enumerate((-3.5, -2.0, -0.6, 0.9, 2.6, 3.4)):
        s_ = 1 if k % 2 else -1
        lumps(dark, (x, s_ * 1.3, 0.0), rng.uniform(0.7, 1.0), 0.5, rng.uniform(0.3, 0.5), rng, seg=7)
    return [lime, shade, leaf, dark, white]


def plaza_planter():
    rng = rng_for("PlazaPlanter")
    lime = piece("Stone", "Limestone", LIME)
    shade = piece("StoneShade", "Limestone", SHADE)
    wood = piece("Slats", "Wood", HONEY)
    soil = piece("Soil", "Ground", SOIL)
    leaf = piece("Leaf", "LeafyGrass", LEAF)
    light = piece("LeafLight", "Grass", LEAF_LIGHT)
    pink = piece("Pink", "SmoothPlastic", PINK)
    yellow = piece("Yellow", "SmoothPlastic", YELLOW)
    seg = 18

    def circ(r, z):
        return [(*pol(r, k * 360 / seg), z) for k in range(seg)]

    hoop(shade, [circ(r, z) for r, z in ((3.3, -0.1), (3.3, 0.3), (3.16, 0.4), (2.5, 0.4), (2.5, -0.1))])
    hoop(lime, [circ(r, z) for r, z in ((3.04, 0.3), (3.04, 1.1), (2.56, 1.1), (2.56, 0.3))])
    hoop(shade, [circ(r, z) for r, z in ((2.98, 1.02), (3.1, 1.08), (3.1, 1.26), (2.6, 1.26), (2.6, 1.02))])
    # pilasters and panels round the wall
    for k in range(12):
        with put(T(*pol(3.0, k * 30 + 15), 0, rot=(0, 0, -k * 30 - 15)), lime, shade):
            if k % 2:
                slab(shade, [(-0.45, 0.5), (0.45, 0.5), (0.45, 0.96), (-0.45, 0.96)], -0.2, 0.04, 0.04, 0.0)
            else:
                cbox(shade, (0.4, 0.3, 0.8), at=(0, 0, 0.66), c=0.05)
    # the bench: slats round the rim, in two runs with the corners between left as stone
    for run in (0, 1):
        for i in range(12):
            a = run * 180 + 14 + i * 13.8
            with put(T(*pol(3.0, a), 1.3, rot=(0, 0, -a)), wood):
                wood.loft([[(-0.31, -0.4, z), (0.31, -0.4, z), (0.35, 0.4, z), (-0.35, 0.4, z)] for z in (-0.1, 0.1)])
    for a in (0, 180):
        with put(T(*pol(2.86, a), 0, rot=(0, 0, -a)), lime, shade):
            cbox(lime, (1.25, 0.8, 0.3), at=(0, 0, 1.3), c=0.08)
            slab(shade, [(-0.3, 1.31), (0, 1.16), (0.3, 1.31), (0, 1.46)], 0.3, 0.46, 0.04, 0.0)
    lathe(soil, [(2.62, 0.6), (2.62, 1.16), (2.0, 1.3), (1.2, 1.46), (0.5, 1.5)], seg=12)
    # flowers round the edge; the middle (r 1.2) is left for a tree
    for k in range(8):
        a = k * 45 + rng.uniform(-5, 5)
        flowers(leaf, pink if k % 2 else yellow, yellow if k % 2 else None, (*pol(2.02, a), 1.24), 1.15, 1.05, 0.55 + rng.uniform(-0.08, 0.1), 3, rng, 0.27)
    for a in (22, 112, 202, 292):
        tuft(light, *pol(1.55, a), 1.36, rng, n=4, h=0.8, w=0.1)
    return [lime, shade, wood, soil, leaf, light, pink, yellow]


def plaza_telescope():
    brass = piece("Brass", "Metal", GOLD, variant="Gold")
    dark = piece("Iron", "Metal", IRON)
    wood = piece("Tripod", "Wood", OAK)
    lens = piece("Lens", "Glass", (150, 210, 235), transparency=0.2)
    stone_ = piece("Stone", "Limestone", SHADE)
    lathe(stone_, [(1.7, -0.1), (1.7, 0.2), (1.56, 0.32)], seg=10)
    for k in range(3):
        a = k * 120 + 60
        x, y = pol(1.28, a)
        rod(wood, [(x, y, 0.24), (x * 0.22, y * 0.22, 3.4)], (0.16, 0.2), 6)
        lathe(brass, [(0.22, 0.28), (0.22, 0.6)], at=(x, y, 0), seg=6)
        m = Vector((x, y, 0.24)).lerp(Vector((x * 0.22, y * 0.22, 3.4)), 0.52)
        rod(dark, [tuple(m), (0, 0, 1.75)], 0.06, 4)
    lathe(dark, [(0.16, 1.6), (0.22, 1.75), (0.12, 1.95)], seg=6)
    rod(dark, [(0, 0, 1.7), (0, 0, 3.3)], 0.08, 5)
    lathe(brass, [(0.5, 3.24), (0.5, 3.44), (0.34, 3.56), (0.26, 3.9)], seg=8)
    # the cradle and the tube, tipped up a little toward the sea (+Y)
    with put(T(0, 0, 4.25, rot=(-6, 0, 0)), brass, dark, lens, wood):
        for s in (-1, 1):
            beam(dark, (s * 0.46, 0, -0.55), (s * 0.46, 0, 0.14), 0.16, 0.34)
            lathe(brass, [(0.16, 0), (0.16, 0.14)], at=(s * 0.5, 0, 0.0), rot=(0, 90 * s, 0), seg=6)
        dark.box((1.06, 0.4, 0.16), at=(0, 0, -0.5))
        # local Z along +Y
        prof = [(0.17, -2.2), (0.26, -2.12), (0.26, -1.95), (0.16, -1.85), (0.2, -1.2), (0.28, -1.18), (0.28, -1.06), (0.26, -0.4), (0.36, -0.38), (0.36, -0.24), (0.34, 1.5), (0.42, 1.54), (0.42, 1.72), (0.4, 2.3), (0.5, 2.42), (0.5, 2.66), (0.42, 2.66), (0.4, 2.46)]
        lathe(brass, prof, rot=(-90, 0, 0), seg=10)
        lathe(wood, [(0.4, 0.2), (0.4, 1.3)], rot=(-90, 0, 0), seg=10)
        lathe(lens, [(0.36, 2.4), (0.39, 2.54)], rot=(-90, 0, 0), seg=10, tip=2.6)
        # a finder on top, a focus knob, a chained cap
        lathe(brass, [(0.08, -0.9), (0.11, -0.86), (0.11, 0.5), (0.15, 0.6)], at=(0, 0, 0.52), rot=(-90, 0, 0), seg=6)
        for y in (-0.6, 0.2):
            dark.box((0.1, 0.14, 0.3), at=(0, y, 0.38))
        lathe(brass, [(0.12, 0.2), (0.16, 0.3), (0.12, 0.5)], at=(0.1, -1.4, 0), rot=(0, 90, 0), seg=6)
    return [brass, dark, wood, lens, stone_]


def plaza_pennant():
    cloth = piece("Cloth", "Fabric", NAVY)
    trim = piece("Trim", "Fabric", CREAM)
    slab(cloth, [(-0.5, 0.0), (0.5, 0.0), (0.0, -1.32)], -0.035, 0.035)
    # a hem down both sides and a sleeve along the top
    for s in (-1, 1):
        slab(trim, [(s * 0.55, -0.02), (s * 0.46, -0.02), (0.0, -1.19), (0.0, -1.4)], -0.06, 0.06)
    trim.box((1.1, 0.17, 0.17), at=(0, 0, -0.06))
    return [cloth, trim]


def _pegs(p, xs, z=0.0):
    for x in xs:
        p.box((0.12, 0.32, 0.42), at=(x, 0, z - 0.06))


def _sheet(p, x0, x1, z0, z1, fold, n=8, t=0.06, hem=None):
    """Cloth hanging from z0 to z1 with folds that deepen downwards; fold(x, t) is its y."""
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    zs = [z0, (z0 + z1) / 2, z1]
    rings = []
    for x in xs:
        front = [(x, fold(x, k / 2) + t, z) for k, z in enumerate(zs)]
        back = [(x, fold(x, k / 2) - t, z) for k, z in reversed(list(enumerate(zs)))]
        if hem:
            front[-1] = (front[-1][0], front[-1][1], z1 + hem(x))
            back[0] = (back[0][0], back[0][1], z1 + hem(x))
        rings.append(front + back)
    return p.loft(rings)


def plaza_laundry_1():
    """A striped shirt, pegged by its tails."""
    shirt = piece("Cloth", "Fabric", (120, 160, 210))
    stripe = piece("Stripes", "Fabric", WHITE)
    peg = piece("Pegs", "Wood", HONEY)
    body = [(-0.78, 0.05), (0.78, 0.05), (0.8, -0.9), (0.74, -1.35), (1.36, -2.2), (1.02, -2.44), (0.62, -1.92), (0.36, -2.06), (0.14, -1.96), (-0.14, -1.96), (-0.36, -2.06), (-0.62, -1.92), (-1.02, -2.44), (-1.36, -2.2), (-0.74, -1.35), (-0.8, -0.9)]
    slab(shirt, body, -0.09, 0.09, 0.02)
    for z in (-0.3, -0.75, -1.2):
        shirt_w = 0.83 if z > -1.0 else 0.81
        stripe.box((shirt_w * 2, 0.24, 0.2), at=(0, 0, z))
    for s in (-1, 1):
        # cuffs
        with put(T(s * 1.19, 0, -2.32, rot=(0, s * 36, 0)), stripe):
            stripe.box((0.48, 0.26, 0.16), at=(0, 0, 0))
    stripe.box((0.34, 0.26, 0.14), at=(0, 0, -1.98))
    # a pocket, and a darn on one elbow
    stripe.box((0.4, 0.24, 0.36), at=(0.36, 0, -1.6))
    shirt.box((0.28, 0.3, 0.22), at=(0.36, 0, -1.62))
    _pegs(peg, (-0.62, 0.62))
    return [shirt, stripe, peg]


def plaza_laundry_2():
    """Trousers with a patch, and a pair of socks."""
    trousers = piece("Cloth", "Fabric", (150, 104, 74))
    patch = piece("Patch", "Fabric", RED)
    sock = piece("Socks", "Fabric", CREAM)
    peg = piece("Pegs", "Wood", HONEY)
    slab(trousers, [(-1.5, 0.05), (-0.1, 0.05), (-0.04, -0.8), (0.0, -2.5), (-0.6, -2.56), (-0.8, -0.95), (-1.02, -2.52), (-1.62, -2.44), (-1.56, -0.8)], -0.1, 0.1, 0.03)
    patch.box((0.4, 0.25, 0.4), at=(-0.36, 0, -1.6), rot=(0, 12, 0))
    trousers.box((1.46, 0.28, 0.24), at=(-0.8, 0, -0.06))
    for x, r in ((0.5, 6), (1.2, -5)):
        with put(T(x, 0, 0, rot=(0, r, 0)), sock, patch):
            slab(sock, [(-0.2, 0.04), (0.2, 0.04), (0.18, -0.8), (0.52, -1.02), (0.5, -1.24), (0.1, -1.28), (-0.2, -1.04)], -0.09, 0.09, 0.03)
            patch.box((0.46, 0.26, 0.18), at=(0, 0, -0.26))
    _pegs(peg, (-1.4, -0.2, 0.5, 1.2))
    return [trousers, patch, sock, peg]


def plaza_laundry_3():
    """A sheet with a border, drying in the breeze."""
    sheet = piece("Cloth", "Fabric", WHITE)
    band = piece("Border", "Fabric", TEAL)
    peg = piece("Pegs", "Wood", HONEY)
    fold = lambda x, t: 0.16 * math.sin(x * 3.4) * t + 0.12 * t * t  # noqa: E731
    _sheet(sheet, -1.5, 1.5, 0.05, -2.7, fold, 9)
    zs = (-2.2, -2.45)
    rings = []
    for i in range(10):
        x = -1.53 + 3.06 * i / 9
        y = [fold(x, -z / 2.7) for z in zs]
        rings.append([(x, y[0] + 0.1, zs[0]), (x, y[1] + 0.1, zs[1]), (x, y[1] - 0.1, zs[1]), (x, y[0] - 0.1, zs[0])])
    band.loft(rings)
    _pegs(peg, (-1.35, 0.0, 1.35))
    return [sheet, band, peg]


# ================================================================================ the market


def plaza_notice_board():
    rng = rng_for("PlazaNoticeBoard")
    oak = piece("Timber", "Wood", OAK)
    back = piece("Boards", "WoodPlanks", WEATHERED)
    roof = piece("Roof", "WoodPlanks", TERRACOTTA)
    roof2 = piece("RoofDark", "WoodPlanks", TERRACOTTA_DARK)
    paper = piece("Papers", "SmoothPlastic", CREAM)
    paper2 = piece("PapersOld", "SmoothPlastic", (226, 200, 150))
    ink = piece("Ink", "SmoothPlastic", (70, 58, 60))
    red = piece("Seals", "SmoothPlastic", RED)
    green = piece("Green", "SmoothPlastic", SKIN_SLIME)
    iron = piece("Iron", "Metal", IRON)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    stone_ = piece("Stone", "Limestone", SHADE)
    glow = piece("Glow", "Neon", GLOW, neon_light={"range": 12, "brightness": 0.8})
    for s in (-1, 1):
        cbox(stone_, (1.2, 1.2, 0.7), at=(s * 2.7, 0, 0.28), c=0.12)
        cbox(stone_, (0.96, 0.96, 0.3), at=(s * 2.7, 0, 0.72), c=0.1)
        cbox(oak, (0.6, 0.6, 7.4), at=(s * 2.7, 0, 4.0), c=0.06)
        # knee braces up to the beam, and out to the eaves
        beam(oak, (s * 2.5, 0, 6.3), (s * 1.7, 0, 7.2), 0.3, 0.34)
        for f in (-1, 1):
            beam(oak, (s * 2.7, f * 0.2, 6.5), (s * 2.7, f * 1.2, 7.45), 0.3, 0.3)
        iron.box((0.7, 0.7, 0.16), at=(s * 2.7, 0, 1.1))
    for z, w in ((1.9, 5.3), (7.25, 7.0)):
        cbox(oak, (w, 0.44, 0.44), at=(0, 0, z), c=0.06)
    for s in (-1, 1):
        cbox(oak, (0.36, 2.9, 0.36), at=(s * 2.7, 0, 7.56), c=0.05)
    # backing boards, not quite even
    xs = [-2.42, -1.5, -0.62, 0.3, 1.2, 2.42]
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        slab(back, rect(a + 0.02, b - 0.02, 2.0, 7.1), -0.13 - rng.uniform(0, 0.03), 0.1 + rng.uniform(0, 0.03), 0.03)
    # the back: ledges and a brace, and an old poster flapping on one pin
    for z in (2.7, 6.2):
        oak.box((4.9, 0.16, 0.36), at=(0, -0.2, z))
    beam(oak, (-2.1, -0.2, 2.85), (2.1, -0.2, 6.05), 0.16, 0.32, up=(0, 1, 0))
    with put(T(-1.1, -0.34, 5.0, rot=(0, 7, 180)), paper2, ink, red):
        paper2.loft([[(-0.6, y - 0.04, z), (0.6, y - 0.04, z), (0.6, y + 0.04, z), (-0.6, y + 0.04, z)] for z, y in ((0.85, 0.0), (0.0, 0.03), (-0.7, 0.08), (-0.88, 0.26))])
        slab(ink, [(x * 0.5, 0.2 + z * 0.5) for x, z in SLIME], 0.0, 0.1)
        red.loft([[(math.cos(q * TAU / 5) * 0.1, 0.02, 0.72 + math.sin(q * TAU / 5) * 0.1) for q in range(5)]], tip=(0, 0.18, 0.72))
    # the roof: two slopes of overlapping boards, a ridge, gables with a crossed-swords shield
    for f in (-1, 1):
        for j in range(4):
            run = min(0.5, 1.72 - j * 0.44 - 0.02)
            y0, z0 = f * (1.72 - j * 0.44), 7.52 + j * 0.42
            y1, z1 = y0 - f * run, z0 + 0.5 * run / 0.62
            n = 6
            for i in range(n):
                w = 7.2 / n
                x = -3.6 + w * (i + 0.5)
                if j == 1 and i == 4 and f > 0:
                    continue  # a missing shingle
                q = rng.uniform(-0.04, 0.04)
                p = roof2 if (i * 3 + j * 2 + (f > 0)) % 5 == 0 else roof
                hw = w / 2 - (0.02 if j % 2 else 0.045)
                p.loft([[(x - hw, y0 + f * q, z0 - q * 0.8), (x + hw, y0 + f * q, z0 - q * 0.8), (x + hw, y1, z1), (x - hw, y1, z1)], [(x - hw, y0 + f * (q + 0.06), z0 - q * 0.8 + 0.2), (x + hw, y0 + f * (q + 0.06), z0 - q * 0.8 + 0.2), (x + hw, y1 + f * 0.02, z1 + 0.14), (x - hw, y1 + f * 0.02, z1 + 0.14)]])
        # the underside
        back.loft([[(x, f * 1.62, 7.5), (x, f * 1.62, 7.6), (x, 0, 9.16), (x, 0, 9.02)] for x in (-3.44, 3.44)])
    beam(oak, (-3.75, 0, 9.22), (3.75, 0, 9.22), 0.4, 0.34)
    for s in (-1, 1):
        for f in (-1, 1):
            beam(oak, (s * 3.5, f * 1.72, 7.38), (s * 3.5, 0, 9.02), 0.2, 0.3)
        lathe(gold, [(0.1, 0.0), (0.2, 0.14), (0.1, 0.28)], at=(s * 3.74, 0, 9.22), rot=(0, s * 90, 0), seg=6)
    # header: a shield with two swords over the board
    shield = mirror([(0.0, -0.8), (0.5, -0.4), (0.66, 0.1), (0.62, 0.62), (0.0, 0.74)])
    slab(iron, [(x * 1.1, 7.36 + z * 1.1) for x, z in shield], 0.16, 0.42, 0.05)
    slab(red, [(x * 0.92, 7.36 + z * 0.92) for x, z in shield], 0.2, 0.48, 0.03)
    for s in (-1, 1):
        slab(gold, moved(SWORD, 0, 7.36, s * 40, 0.52), 0.3, 0.55 + s * 0.012)

    # the papers: pinned, tilted, curling, each with a drawing
    def sheet(x, z, w, h, tilt, p, draw, seal=True, curl=0.1):
        with put(T(x, 0.17, z, rot=(0, tilt, 0)), paper, paper2, ink, red, green, gold):
            rings = []
            for k, (zz, y) in enumerate(((h / 2, 0.0), (0.0, 0.015), (-h / 2 + 0.16, 0.05), (-h / 2, 0.05 + curl))):
                rings.append([(-w / 2, y - 0.04, zz), (w / 2, y - 0.04, zz), (w / 2, y + 0.04, zz), (-w / 2, y + 0.04, zz)])
            p.loft(rings)
            draw()
            (red if seal else gold).loft([[(math.cos(q * TAU / 5) * 0.1, 0.02, h / 2 - 0.12 + math.sin(q * TAU / 5) * 0.1) for q in range(5)]], tip=(0, 0.16, h / 2 - 0.12))

    def lines(w, z0, n, dz=0.14):
        for k in range(n):
            ink.box((w * (1.0 if k < n - 1 else 0.6), 0.04, 0.045), at=(0 if k < n - 1 else -w * 0.2, 0.062, z0 - k * dz))

    def icon(p, pts, z, s, y=0.075):
        slab(p, [(x * s, z + q * s) for x, q in pts], 0.0, y)

    sheet(-1.55, 5.85, 1.25, 1.75, -4, paper, lambda: (icon(green, SLIME, 0.22, 0.4), icon(ink, [(-0.2, 0.0), (-0.1, 0.1), (-0.2, 0.2), (-0.3, 0.1)], 0.24, 0.4, 0.09), icon(ink, [(0.2, 0.0), (0.3, 0.1), (0.2, 0.2), (0.1, 0.1)], 0.24, 0.4, 0.09), lines(0.8, -0.32, 3)))
    sheet(0.05, 5.95, 1.15, 1.6, 3, paper2, lambda: (icon(red, CAP, 0.12, 0.4), icon(ink, STALK, 0.14, 0.36), lines(0.75, -0.36, 2)), False)
    sheet(1.6, 5.75, 1.3, 1.9, -2, paper, lambda: (icon(ink, TOWER, 0.26, 0.45), lines(0.85, -0.42, 3)))
    sheet(-1.35, 3.85, 1.35, 1.5, 5, paper2, lambda: (icon(ink, ANCHOR, 0.06, 0.4), lines(0.8, -0.48, 1)))
    sheet(0.2, 4.0, 1.1, 1.35, -6, paper, lambda: (icon(gold, ngon(0.8, 8), 0.08, 0.32), lines(0.7, -0.34, 2)), False)
    sheet(1.6, 3.6, 1.2, 1.4, 4, paper2, lambda: (icon(ink, SWORD, 0.06, 0.4), lines(0.7, -0.5, 1)))
    # one that has come loose, and a scrap under a pin
    sheet(-0.1, 2.75, 1.0, 0.8, 24, paper, lambda: lines(0.6, 0.0, 2), False, 0.26)
    # a shelf with a rolled scroll, and a little lantern under the eaves
    cbox(oak, (2.0, 0.7, 0.14), at=(1.35, 0.42, 2.36), c=0.03)
    for x in (0.65, 2.05):
        beam(oak, (x, 0.14, 1.95), (x, 0.6, 2.3), 0.14, 0.14)
    lathe(paper2, [(0.13, -0.55), (0.13, 0.55)], at=(1.2, 0.5, 2.56), rot=(0, 90, 12), seg=7)
    lathe(red, [(0.145, -0.07), (0.145, 0.07)], at=(1.2, 0.5, 2.56), rot=(0, 90, 12), seg=7)
    lathe(iron, [(0.2, 2.42), (0.16, 2.72), (0.18, 2.78)], at=(1.95, 0.5, 0), seg=7)
    paper.loft([[(1.95, 0.5, 2.7), (2.02, 0.5, 2.7), (1.98, 0.56, 2.7)], [(2.2, 0.62, 3.3), (2.36, 0.66, 3.3), (2.26, 0.72, 3.3)]], tip=(2.4, 0.74, 3.6))
    rod(iron, [(-2.7, 1.1, 7.36), (-2.7, 1.1, 6.95)], 0.05, 4)
    lantern(iron, glow, iron, T(-2.7, 1.1, 6.06, s=0.66), 0.5, 0.9)
    for x in (-3.3, 3.25):
        tuft(green, x, 0.4, 0.0, rng, n=4, h=0.6)
    return [oak, back, roof, roof2, paper, paper2, ink, red, green, iron, gold, stone_, glow]


def _awning(a, b, z_back, z_front, y_back, y_front, half, n, rng, drop=0.75):
    """A striped, sagging awning with a scalloped valance: stripes alternate pieces a and b."""
    ym, zm = (y_back + y_front) / 2, (z_back + z_front) / 2 - 0.14
    t = 0.14
    w = 2 * half / n
    for i in range(n):
        p = a if i % 2 == 0 else b
        x0, x1 = -half + i * w, -half + (i + 1) * w
        rings = []
        for x in (x0, x1):
            rings.append([(x, y_back, z_back), (x, ym, zm), (x, y_front, z_front), (x, y_front, z_front - t), (x, ym, zm - t), (x, y_back, z_back - t)])
        p.loft(rings)
        # the scallop hanging off the front
        pts = [(x0 + 0.004, z_front + 0.02), (x1 - 0.004, z_front + 0.02), (x1 - 0.004, z_front - drop * 0.55), (x0 + w * 0.75, z_front - drop * 0.9), (x0 + w * 0.5, z_front - drop), (x0 + w * 0.25, z_front - drop * 0.9), (x0 + 0.004, z_front - drop * 0.55)]
        slab(p, pts, y_front - 0.02, y_front + 0.14)


def _stall(stripe, rng, posts_h=7.1):
    """The frame every stall shares: posts, beams, the awning, a counter with a panelled front."""
    oak = piece("Timber", "Wood", OAK)
    wood = piece("Boards", "WoodPlanks", HONEY)
    cloth = piece("Canvas", "Fabric", stripe)
    cream = piece("CanvasCream", "Fabric", CREAM)
    iron = piece("Iron", "Metal", IRON)
    hx = 3.85
    for s in (-1, 1):
        cbox(oak, (0.46, 0.46, 7.0), at=(s * hx, 1.9, 3.45), c=0.05)
        cbox(oak, (0.46, 0.46, 8.2), at=(s * hx, -2.2, 4.05), c=0.05)
        beam(oak, (s * hx, -2.5, 8.0), (s * hx, 2.3, 6.92), 0.28, 0.34)
        beam(oak, (s * hx, 1.7, 5.6), (s * hx, 0.7, 7.1), 0.24, 0.26)
        beam(oak, (s * (hx - 0.1), 1.9, 5.7), (s * (hx - 1.1), 1.9, 6.75), 0.24, 0.26)
        iron.box((0.56, 0.56, 0.2), at=(s * hx, 1.9, 0.12))
        iron.box((0.56, 0.56, 0.2), at=(s * hx, -2.2, 0.12))
        beam(oak, (s * hx, 1.7, 1.0), (s * hx, -2.0, 1.0), 0.2, 0.3)
    cbox(oak, (8.2, 0.34, 0.4), at=(0, 1.9, 6.75), c=0.05)
    cbox(oak, (8.2, 0.34, 0.4), at=(0, -2.2, 7.85), c=0.05)
    oak.box((7.4, 0.24, 0.3), at=(0, -2.2, 1.0))
    _awning(cloth, cream, 8.62, 7.2, -2.9, 2.9, 4.34, 9, rng)
    # the counter: a board front with a rail, a thick top
    for i in range(8):
        x = -3.45 + i * 6.9 / 8
        slab(wood, rect(x + 0.02, x + 6.9 / 8 - 0.02, 0.15, 2.5), 1.3 + rng.uniform(0, 0.03), 1.52 + rng.uniform(0, 0.03))
    for z in (0.5, 2.2):
        oak.box((7.1, 0.16, 0.3), at=(0, 1.62, z))
    beam(oak, (-3.3, 1.62, 0.6), (-1.0, 1.62, 2.1), 0.16, 0.24, up=(0, 1, 0))
    beam(oak, (3.3, 1.62, 0.6), (1.0, 1.62, 2.1), 0.16, 0.24, up=(0, 1, 0))
    cbox(oak, (7.5, 2.1, 0.26), at=(0, 0.95, 2.63), c=0.05)
    return oak, wood, cloth, cream, iron


def fish(body, fin, m, s=1.0, dark=None):
    """A fat cartoon fish about 1.5 long, lying on its side along X (nose +X)."""
    with put(m, *[p for p in (body, fin, dark) if p is not None]):
        rings = []
        for x, hy, hz in ((-0.5, 0.1, 0.12), (-0.1, 0.22, 0.34), (0.35, 0.22, 0.33)):
            rings.append([(x * s, math.cos(k / 6 * TAU + 0.5) * hz * s, math.sin(k / 6 * TAU + 0.5) * hy * s) for k in range(6)])
        body.loft(rings, tip=(0.76 * s, 0, 0))
        fin.loft([[(-0.42 * s, y * s, z * s) for y, z in ((-0.1, -0.05), (0.1, -0.05), (0.1, 0.05), (-0.1, 0.05))], [(-0.86 * s, y * s, z * s) for y, z in ((-0.27, -0.04), (0.27, -0.04), (0.27, 0.04), (-0.27, 0.04))]])
        fin.loft([[(0.3 * s, 0.24 * s, z) for z in (-0.04 * s, 0.04 * s)] + [(-0.2 * s, 0.2 * s, z) for z in (0.04 * s, -0.04 * s)], [(0.02 * s, 0.52 * s, z) for z in (-0.03 * s, 0.03 * s)] + [(-0.26 * s, 0.46 * s, z) for z in (0.03 * s, -0.03 * s)]])
        for q in (1, -1) if dark is not None else ():
            dark.loft([[(0.46 * s + math.cos(k * TAU / 5) * 0.08 * s, 0.06 * s + math.sin(k * TAU / 5) * 0.08 * s, q * 0.1 * s) for k in range(5)]], tip=(0.46 * s, 0.06 * s, q * 0.23 * s))


def plaza_stall_fish():
    rng = rng_for("PlazaStallFish")
    oak, wood, cloth, cream, iron = _stall(TEAL, rng)
    silver = piece("FishBlue", "SmoothPlastic", (126, 168, 196))
    coral = piece("FishRed", "SmoothPlastic", (232, 120, 96))
    fin = piece("Fins", "SmoothPlastic", YELLOW)
    ice = piece("Ice", "Ice", (214, 238, 248))
    dark = piece("Eyes", "SmoothPlastic", (40, 36, 44))
    rope = piece("Rope", "Fabric", (206, 176, 124))
    gold = piece("Brass", "Metal", GOLD, variant="Gold")
    # two tilted trays of ice along the counter
    for cx, w in ((-1.2, 2.75), (1.75, 2.75)):
        with put(T(cx, 0.95, 2.95, rot=(14, 0, 0)), oak, wood, ice, silver, coral, fin, dark):
            wood.box((w, 1.7, 0.16), at=(0, 0, 0))
            for s in (-1, 1):
                oak.box((0.14, 1.84, 0.5), at=(s * w / 2, 0, 0.1))
                oak.box((w + 0.1, 0.14, 0.46), at=(0, s * 0.86, 0.08))
            ice.box((w - 0.2, 1.58, 0.3), at=(0, 0, 0.16))
            for k in range(7):
                ice.box((0.34, 0.3, 0.26), at=(rng.uniform(-w / 2 + 0.3, w / 2 - 0.3), rng.uniform(-0.6, 0.6), 0.32), rot=(rng.uniform(-30, 30), rng.uniform(-30, 30), rng.uniform(0, 90)))
            for k in range(5):
                b = silver if k % 3 else coral
                fish(b, fin if b is silver else silver, T(-w / 2 + 0.36 + k * 0.5, rng.uniform(-0.12, 0.12), 0.5, rot=(0, 0, 80 + rng.uniform(-10, 10))), 0.92, dark)
    oak.box((5.6, 0.3, 0.5), at=(0.3, 0.1, 2.9))
    with put(T(0.0, 1.78, 1.34), oak, cloth, cream):
        slab(oak, [(x * 1.3, z) for x, z in ngon(0.82, 10)], -0.02, 0.12, 0.03)
        slab(cloth, [(x * 1.32, z) for x, z in ngon(0.68, 10)], 0.0, 0.16, 0.02)
        slab(cream, [(0.72, 0.0), (0.42, 0.28), (0.0, 0.34), (-0.36, 0.1), (-0.74, 0.34), (-0.66, 0.0), (-0.74, -0.34), (-0.36, -0.1), (0.0, -0.34), (0.42, -0.28)], 0.1, 0.22)
        slab(oak, ngon(0.07, 5, 0.42, 0.06), 0.15, 0.25)
    # fish hung by the tail along the front beam
    for k, (x, s) in enumerate(((-2.4, 0.9), (-1.3, 1.1), (1.25, 1.0), (2.35, 0.85))):
        b = coral if k % 2 else silver
        rod(rope, [(x, 1.9, 6.6), (x, 1.9, 6.1)], 0.05, 4)
        fish(b, fin, T(x, 1.9, 6.12 - 0.78 * s) @ T(rot=(0, 0, rng.uniform(-30, 30))) @ T(rot=(90, 90, 0)), s, dark)
    # an octopus draped on a barrel at the side, a scale, and a net with floats
    purple = piece("Octopus", "SmoothPlastic", (196, 110, 160))
    barrel(wood, iron, T(2.7, 2.6, 0.0), 0.62, 1.7, 9)
    with put(T(2.7, 2.6, 1.66), purple, dark):
        lathe(purple, [(0.42, 0.0), (0.48, 0.2), (0.56, 0.56), (0.42, 0.96)], seg=8, tip=1.14)
        for k in range(6):
            a = k * 60 + 15
            x, y = pol(1, a)
            purple.tube([(x * 0.3, y * 0.3, 0.12), (x * 0.66, y * 0.66, 0.08), (x * 0.78, y * 0.78, -0.4), (x * 0.95, y * 0.95, -0.7 - 0.12 * (k % 3))], [0.17, 0.14, 0.11, 0.07], sides=5)
        for s in (-1, 1):
            lathe(dark, [(0.11, -0.1), (0.1, 0.06)], at=(s * 0.2, 0.5, 0.48), rot=(-90, 0, 0), seg=6)
    with put(T(-3.2, 1.3, 2.76), gold, iron):
        lathe(iron, [(0.34, 0), (0.34, 0.12), (0.12, 0.24), (0.1, 1.1)], seg=8)
        beam(gold, (-0.46, 0, 1.06), (0.46, 0, 1.14), 0.1, 0.12)
        for s in (-1, 1):
            for q in (-1, 1):
                rod(gold, [(s * 0.44, 0, 1.1 + s * 0.04), (s * 0.44, q * 0.2, 0.6 + s * 0.04)], 0.035, 3)
            lathe(gold, [(0.12, 0.5), (0.28, 0.58), (0.28, 0.63)], at=(s * 0.44, 0, s * 0.04), seg=8)
    floats = ((-3.95, 2.16, 4.6), (-3.95, 2.2, 3.4), (-3.9, 2.18, 5.4))
    for k, z in enumerate((5.6, 4.7, 3.8, 2.9)):
        rod(rope, [(-3.2, 2.2, z + 0.2), (-3.62, 2.28, z - 0.12), (-4.1, 2.2, z + 0.1)], 0.045, 3)
    for x in (-3.2, -3.5, -3.8, -4.1):
        rod(rope, [(x, 2.22, 5.9), (x + 0.06, 2.3, 4.2), (x - 0.04, 2.24, 2.6)], 0.045, 3)
    for x, y, z in floats:
        lathe(coral, [(0.12, -0.2), (0.24, 0.0), (0.12, 0.2)], at=(x + 0.1, y + 0.16, z), seg=6)
    # a bucket of shells at its foot
    lathe(wood, [(0.44, 0.0), (0.56, 0.8)], at=(-2.6, 2.6, 0), seg=9)
    torus_bands = ((0.2, 0.47), (0.6, 0.53))
    for z, r in torus_bands:
        with put(T(-2.6, 2.6, 0), iron):
            torus_band(iron, r, z, 0.07, 0.05, 9)
    for k in range(5):
        x, y = pol(0.26, k * 72)
        cream.ball(0.2, at=(-2.6 + x, 2.6 + y, 0.84), squash=(1, 0.8, 0.7), subdiv=1, rot=(0, 30 * k, 50 * k))
    return [oak, wood, cloth, cream, iron, silver, coral, fin, ice, dark, rope, gold, purple]


def plaza_stall_fruit():
    rng = rng_for("PlazaStallFruit")
    oak, wood, cloth, cream, iron = _stall(RED, rng)
    red = piece("Apples", "SmoothPlastic", (214, 60, 56))
    orange = piece("Oranges", "SmoothPlastic", (244, 150, 60))
    green = piece("Greens", "SmoothPlastic", LEAF_LIGHT)
    leaf = piece("Leaves", "Grass", LEAF)
    yellow = piece("Yellow", "SmoothPlastic", YELLOW)
    purple = piece("Grapes", "SmoothPlastic", (124, 84, 168))
    straw = piece("Straw", "Fabric", STRAW)

    def ball(p, x, y, z, r, seg=6, sq=1.0):
        lathe(p, [(r * 0.6, -r * 0.7 * sq), (r, r * 0.02 * sq), (r * 0.62, r * 0.76 * sq)], at=(x, y, z), seg=seg, spin=rng.uniform(0, 1))

    # four tilted crates on the counter
    goods = ((red, 0.3, "apple"), (orange, 0.32, ""), (green, 0.4, "cabbage"), (yellow, 0.3, "pear"))
    for i, (p, r, kind) in enumerate(goods):
        cx = -2.75 + i * 1.83
        with put(T(cx, 1.0, 2.96, rot=(16, 0, 0)), oak, wood, red, orange, green, yellow, leaf, straw):
            wood.box((1.64, 1.7, 0.14), at=(0, 0, 0))
            for s in (-1, 1):
                oak.box((0.12, 1.76, 0.56), at=(s * 0.82, 0, 0.16))
                wood.box((1.6, 0.12, 0.5), at=(0, s * 0.84, 0.15))
            straw.box((1.46, 1.5, 0.2), at=(0, 0, 0.14))
            nx = 3
            for a in range(nx):
                for b in range(nx):
                    x, y = (a - (nx - 1) / 2) * 1.44 / nx, (b - (nx - 1) / 2) * 1.5 / nx
                    if rng.random() < 0.07:
                        continue
                    ball(p, x + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.03, 0.03), 0.42 + rng.uniform(-0.02, 0.05), r * 0.84, 5, 1.25 if kind == "pear" else 1.0)
            for k in range(2):
                ball(p, rng.uniform(-0.35, 0.35), rng.uniform(-0.45, 0.45), 0.72, r * 0.8, 5)
    oak.box((7.2, 0.3, 0.5), at=(0, 0.1, 2.9))
    # bananas and herbs hung from the front beam, a string of onions
    for x in (-2.5, 2.6):
        rod(straw, [(x, 1.9, 6.6), (x, 1.9, 5.9)], 0.05, 4)
        for k in range(6):
            a = k * 60
            ox, oy = pol(1, a)
            yellow.tube([(x + ox * 0.1, 1.9 + oy * 0.1, 5.95), (x + ox * 0.36, 1.9 + oy * 0.36, 5.55), (x + ox * 0.22, 1.9 + oy * 0.22, 4.96)], [0.07, 0.16, 0.06], sides=4)
    rod(straw, [(0.5, 1.9, 6.6), (0.5, 1.9, 4.9)], 0.05, 4)
    for k in range(7):
        x, y = pol(0.2, k * 140)
        ball(orange if k % 3 else cream, 0.5 + x, 1.9 + y, 6.2 - k * 0.2, 0.24, 6)
    for k in range(5):
        a = k * 72
        ox, oy = pol(1, a)
        leaf.loft([[(-0.6 + ox * 0.1 + q * 0.1, 1.9 + oy * 0.1, 6.4) for q in (-1, 1)] + [(-0.6 + ox * 0.2, 1.9 + oy * 0.2, 6.4)], [(-0.6 + ox * 0.34 + q * 0.16, 1.9 + oy * 0.34, 5.8) for q in (-1, 1)] + [(-0.6 + ox * 0.5, 1.9 + oy * 0.5, 5.8)]], tip=(-0.6 + ox * 0.45, 1.9 + oy * 0.45, 5.3))
    # at the front: pumpkins, a basket of grapes, a melon cut open
    for x, y, r in ((2.6, 2.55, 0.72), (3.5, 2.75, 0.5)):
        rings = []
        for rr, z in ((0.55, 0.0), (1.0, 0.36), (0.9, 0.82), (0.3, 1.04)):
            rings.append([(x + math.cos(k / 12 * TAU) * rr * r * (1.0 if k % 2 else 0.86), y + math.sin(k / 12 * TAU) * rr * r * (1.0 if k % 2 else 0.86), z * r * 1.25) for k in range(12)])
        orange.loft(rings)
        leaf.tube([(x, y, 1.2 * r), (x + 0.06, y, 1.5 * r), (x + 0.22, y + 0.06, 1.68 * r)], [0.12, 0.09, 0.06], sides=5)
    lathe(straw, [(0.5, 0.0), (0.72, 0.4), (0.66, 0.8), (0.76, 0.86)], at=(-2.7, 2.6, 0), seg=10)
    for k in range(9):
        x, y = pol(0.44 * (0.4 + 0.6 * (k % 3) / 2), k * 137)
        ball(purple, -2.7 + x, 2.6 + y, 0.92 + 0.22 * (1 - (k % 3) / 2), 0.23, 5)
    lumps(leaf, (-2.5, 2.8, 0.98), 0.5, 0.4, 0.2, rng, seg=5)
    lathe(green, [(0.05, -0.52), (0.36, -0.4), (0.5, 0.0)], at=(-1.1, 2.75, 0.45), seg=10, rot=(-55, 0, 20))
    lathe(red, [(0.46, -0.02), (0.44, 0.03)], at=(-1.1, 2.75, 0.45), seg=10, rot=(-55, 0, 20))
    # crates stacked behind, a price board
    crate(wood, oak, T(-2.6, -1.3, 0.0, rot=(0, 0, 4)), 1.7, 1.5, 1.4, rng)
    crate(wood, oak, T(-2.7, -1.35, 1.5, rot=(0, 0, -8)), 1.4, 1.3, 1.1, rng)
    with put(T(0.9, 1.78, 1.36, rot=(0, -4, 0)), oak, cream, red):
        slab(oak, rect(-0.75, 0.75, -0.5, 0.5), -0.02, 0.16, 0.03)
        slab(cream, rect(-0.62, 0.62, -0.38, 0.38), 0.0, 0.2, 0.02)
        slab(red, [(x * 0.28 - 0.2, z * 0.28) for x, z in ngon(0.9, 8)], 0.1, 0.24)
        slab(red, [(0.3, 0.2), (0.4, 0.2), (0.4, -0.2), (0.3, -0.2)], 0.1, 0.24)
    return [oak, wood, cloth, cream, iron, red, orange, green, leaf, yellow, purple, straw]


def bottle(glass, cork, m, kind=0, s=1.0):
    """A potion bottle: round, tall, or a cone flask."""
    prof = (
        [(0.22, 0.0), (0.37, 0.24), (0.11, 0.6), (0.11, 0.78)],
        [(0.23, 0.0), (0.23, 0.6), (0.11, 0.74), (0.11, 0.9)],
        [(0.38, 0.0), (0.38, 0.1), (0.11, 0.6), (0.11, 0.8)],
    )[kind]
    with put(m, glass, cork):
        lathe(glass, [(r * s, z * s) for r, z in prof], seg=6)
        top = prof[-1][1] * s
        lathe(cork, [(0.14 * s, top - 0.06 * s), (0.1 * s, top + 0.18 * s)], seg=5)


def plaza_stall_potion():
    rng = rng_for("PlazaStallPotion")
    oak, wood, cloth, cream, iron = _stall((116, 84, 170), rng)
    cols = [piece("PotionRed", "Glass", (230, 70, 84), transparency=0.15), piece("PotionBlue", "Glass", (70, 150, 240), transparency=0.15), piece("PotionGreen", "Glass", (96, 214, 110), transparency=0.15)]
    cork = piece("Corks", "Wood", (196, 152, 100))
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    brew = piece("Brew", "Neon", (120, 240, 150), neon_light={"range": 10, "brightness": 0.9})
    leaf = piece("Herbs", "Grass", LEAF)
    book = piece("Books", "Leather", (150, 58, 46))
    # bottles on the counter, in three steps
    for j, (y, z) in enumerate(((1.72, 2.76), (1.12, 3.06), (0.52, 3.36))):
        if j:
            wood.box((4.2, 0.58, 0.3 * j), at=(-1.2, y, 2.74 + 0.15 * j))
        for i in range(4):
            x = -2.95 + i * 1.12 + 0.3 * (j % 2)
            bottle(cols[(i + j * 2) % 3], cork, T(x, y, z, rot=(0, 0, rng.uniform(0, 60))), (i * 2 + j) % 3, rng.uniform(0.78, 0.95))
    # the cauldron on its iron stand at the right end, bubbling
    with put(T(2.35, 1.1, 2.76), iron, brew, gold):
        for k in range(3):
            x, y = pol(0.62, k * 120)
            beam(iron, (x * 1.1, y * 1.1, 0.0), (x * 0.8, y * 0.8, 0.5), 0.14, 0.14)
        lathe(iron, [(0.36, 0.16), (0.78, 0.42), (0.92, 0.82), (0.78, 1.16), (0.92, 1.26), (0.92, 1.36), (0.74, 1.36), (0.66, 1.2)], seg=12)
        lathe(brew, [(0.7, 1.22), (0.5, 1.32)], seg=10)
        for x, y, r in ((0.2, 0.1, 0.2), (-0.24, 0.16, 0.15), (-0.02, -0.28, 0.17)):
            brew.ball(r, at=(x, y, 1.36), subdiv=1)
        for s in (-1, 1):
            torus(gold, 0.17, 0.05, at=(s * 0.96, 0, 0.96), rot=(0, 90, 0), seg=8, sides=3)
        beam(iron, (0.1, 0.1, 1.2), (0.72, 0.5, 2.3), 0.12, 0.12)
    # shelves behind with more bottles, a skull-and-candle, books
    for z in (3.6, 5.2):
        cbox(wood, (7.3, 0.9, 0.18), at=(0, -2.0, z), c=0.03)
        for x in (-2.4, 2.4):
            beam(oak, (x, -2.25, z - 0.6), (x, -1.7, z - 0.08), 0.16, 0.16)
        for i in range(5):
            x = -3.0 + i * 1.5 + rng.uniform(-0.15, 0.15)
            if z < 4 and i in (2,):
                continue
            bottle(cols[(i + (z > 4)) % 3], cork, T(x, -1.95, z + 0.09), (i + (z > 4) * 2) % 3, rng.uniform(1.0, 1.25))
    for k, (dx, tilt, h) in enumerate(((0.0, 0, 1.0), (0.26, 0, 0.9), (0.56, 14, 1.0))):
        with put(T(-0.72 + dx, -2.0, 3.69, rot=(0, tilt, 0)), book, cream, cloth):
            (cloth if k == 1 else book).box((0.22, 0.66, h), at=(0, 0, h / 2))
            cream.box((0.14, 0.6, h - 0.1), at=(0, 0.06, h / 2))
    # a crystal on a cushion
    with put(T(0.75, -1.95, 3.69), cloth, brew, gold):
        lathe(cloth, [(0.3, 0), (0.42, 0.1), (0.3, 0.22)], seg=8)
        lathe(brew, [(0.1, 0.16), (0.22, 0.4), (0.18, 0.8)], seg=6, tip=1.05)
    # hung from the front beam: herbs, a star and a moon of gold, a string of vials
    for x in (-2.6, -0.8, 2.7):
        rod(cork, [(x, 1.9, 6.6), (x, 1.9, 6.2)], 0.05, 4)
        for k in range(5):
            ox, oy = pol(1, k * 72 + x * 30)
            leaf.loft([[(x + ox * 0.05 + q * 0.06, 1.9 + oy * 0.05, 6.25) for q in (-1, 1)] + [(x + ox * 0.12, 1.9 + oy * 0.12, 6.25)], [(x + ox * 0.3 + q * 0.14, 1.9 + oy * 0.3, 5.7) for q in (-1, 1)] + [(x + ox * 0.42, 1.9 + oy * 0.42, 5.7)]], tip=(x + ox * 0.34, 1.9 + oy * 0.34, 5.2))
    rod(iron, [(0.4, 1.9, 6.6), (0.4, 1.9, 6.1)], 0.04, 3)
    slab(gold, [(0.4 + x, 5.7 + z) for x, z in star(5, 0.46, 0.2)], 1.82, 1.98)
    rod(iron, [(1.5, 1.9, 6.6), (1.5, 1.9, 6.3)], 0.04, 3)
    moon = [(1.5 + math.cos(t) * 0.48, 5.85 + math.sin(t) * 0.48) for t in [math.radians(a) for a in range(50, 311, 37)]] + [(1.5 + 0.2 + math.cos(t) * 0.4, 5.85 + math.sin(t) * 0.36) for t in [math.radians(a) for a in range(290, 69, -44)]]
    slab(gold, moon, 1.82, 1.98)
    # a painted sign on the counter front: a flask
    with put(T(0.0, 1.78, 1.34), gold, oak, cloth):
        slab(oak, ngon(0.8, 8, spin=TAU / 16), -0.02, 0.12, 0.03)
        slab(cloth, ngon(0.64, 8, spin=TAU / 16), 0.0, 0.16, 0.02)
        slab(gold, [(-0.1, 0.44), (0.1, 0.44), (0.1, 0.14), (0.38, -0.34), (-0.38, -0.34), (-0.1, 0.14)], 0.1, 0.22)
    barrel(wood, iron, T(-3.2, 2.6, 0), 0.6, 1.6, 10)
    for k in range(3):
        x, y = pol(0.26, k * 120)
        bottle(cols[k], cork, T(-3.2 + x, 2.6 + y, 1.46), k, 0.7)
    return [oak, wood, cloth, cream, iron, *cols, cork, gold, brew, leaf, book]


def plaza_barrels():
    wood = piece("Staves", "Wood", HONEY)
    old = piece("StavesOld", "Wood", WEATHERED)
    iron = piece("Hoops", "Metal", IRON)
    red = piece("Apples", "SmoothPlastic", (214, 60, 56))
    oak = piece("Chocks", "Wood", OAK)
    leaf = piece("Leaf", "Grass", LEAF)
    barrel(wood, iron, T(-1.35, -0.5, 0), 1.15, 2.9)
    barrel(old, iron, T(1.15, -0.75, 0, rot=(0, 0, 20)), 1.1, 2.7)
    # one of apples, open
    barrel(wood, iron, T(-0.2, 1.35, 0, rot=(0, 0, 8)), 0.92, 1.9, hoops=(0.2, 0.8))
    lathe(oak, [(0.64, 1.6), (0.64, 1.7)], at=(-0.2, 1.35, 0), seg=12)
    for k in range(11):
        r = 0.0 if k == 0 else (0.3 if k < 5 else 0.52)
        x, y = pol(r, k * 97)
        lathe(red, [(0.17, -0.18), (0.27, 0.0), (0.17, 0.2)], at=(-0.2 + x, 1.35 + y, 1.98 + (0.16 if r < 0.4 else 0.0)), seg=5, spin=k)
    leaf.box((0.16, 0.1, 0.06), at=(-0.1, 1.35, 2.36), rot=(0, 20, 30))
    # one on its side on chocks, with a tap
    with put(T(1.9, 1.55, 0.0, rot=(0, 0, 14)), old, iron, oak):
        for y in (-0.65, 0.65):
            cbox(oak, (1.5, 0.36, 0.4), at=(0, y, 0.16), c=0.05)
        barrel(old, iron, T(0, -1.2, 1.12, rot=(-90, 0, 0)), 0.9, 2.4)
        lathe(oak, [(0.1, 0), (0.12, 0.4)], at=(0, 1.0, 0.72), rot=(-90, 0, 0), seg=6)
        beam(oak, (0, 1.34, 0.66), (0, 1.34, 1.02), 0.1, 0.1)
    lathe(old, [(0.3, 0), (0.36, 0.5)], at=(1.5, 3.0, 0), seg=8)
    # a lid leaning on the stack, a rope over one barrel
    with put(T(-2.1, 0.95, 0.83, rot=(-62, 0, 24)), wood, oak):
        lathe(wood, [(0.9, 0), (0.9, 0.14)], seg=12)
        for y in (-0.42, 0.42):
            oak.box((1.5, 0.22, 0.12), at=(0, y, 0.17))
        oak.box((0.2, 1.0, 0.1), at=(0, 0, 0.16))
    torus(oak, 1.02, 0.07, at=(1.15, -0.75, 2.4), seg=12, sides=4)
    return [wood, old, iron, red, oak, leaf]


def plaza_crates():
    rng = rng_for("PlazaCrates")
    wood = piece("Boards", "WoodPlanks", HONEY)
    oak = piece("Battens", "Wood", OAK)
    straw = piece("Straw", "Grass", STRAW)
    iron = piece("Iron", "Metal", IRON)
    red = piece("Stencils", "SmoothPlastic", RED)
    glass = piece("Bottles", "Glass", (70, 140, 96), transparency=0.15)
    cork = piece("Corks", "Wood", (196, 152, 100))
    crate(wood, oak, T(-1.0, 0, 0, rot=(0, 0, 6)), 2.5, 2.5, 2.3, rng)
    crate(wood, oak, T(1.7, -0.2, 0, rot=(0, 0, -9)), 2.2, 2.2, 2.0, rng)
    crate(wood, oak, T(-0.55, -0.1, 2.46, rot=(0, 0, -14)), 1.9, 1.9, 1.7, rng)
    # an opened one in front, bottles in straw
    with put(T(1.5, 2.05, 0, rot=(0, 0, 16)), wood, oak, straw, glass, cork):
        crate(wood, oak, T(), 2.0, 1.5, 1.1, rng, boards=2, open_top=True)
        straw.box((1.64, 1.14, 0.5), at=(0, 0, 0.6))
        for k in range(6):
            x, y = (k % 3 - 1) * 0.52, (k // 3 - 0.5) * 0.54
            bottle(glass, cork, T(x, y, 0.7, rot=(rng.uniform(-12, 12), rng.uniform(-12, 12), 0)), 1, 0.95)
        for k in range(9):
            a = k * 40
            x, y = pol(0.6, a)
            blade(straw, (x * 1.1, y * 0.8, 0.8), 90 - a, 0.5, 0.4, 0.08)
    # its lid leaning on the stack
    with put(T(-1.1, 1.62, 0.96, rot=(62, 0, 5)), wood, oak):
        for i in range(3):
            wood.box((2.0, 0.5, 0.13), at=(0, -0.54 + i * 0.54, 0))
        for x in (-0.7, 0.7):
            oak.box((0.26, 1.6, 0.12), at=(x, 0, 0.12))
    # stencilled marks, a crowbar
    with put(T(1.7, -0.2, 0, rot=(0, 0, -99)), red):
        slab(red, moved(ANCHOR, 0, 1.0, 0, 0.55), 0.96, 1.1)
    with put(T(-0.55, -0.1, 2.46, rot=(0, 0, -14)), red):
        slab(red, moved(TOWER, 0, 0.85, 0, 0.5), 0.8, 0.96)
    rod(iron, [(1.0, 0.6, 2.2), (2.2, -0.2, 2.2), (2.4, -0.3, 2.3), (2.4, -0.36, 2.46)], 0.07, 5)
    return [wood, oak, straw, iron, red, glass, cork]


def sack(cloth, rope, m, rng, s=1.0, fat=1.0):
    """A full sack tied at the neck."""
    with put(m, cloth, rope):
        f = [rng.uniform(0.92, 1.08) for _ in range(9)]
        rings = []
        for r, z in ((0.5, 0.0), (0.82, 0.16), (0.9, 0.6), (0.72, 1.15), (0.3, 1.55), (0.24, 1.68), (0.42, 2.02)):
            rings.append([(math.cos(k / 9 * TAU) * r * f[k] * s * fat, math.sin(k / 9 * TAU) * r * f[(k * 2) % 9] * s, z * s) for k in range(9)])
        cloth.loft(rings)
        torus(rope, 0.27 * s, 0.08 * s, at=(0, 0, 1.63 * s), seg=9, sides=4)


def plaza_sacks():
    rng = rng_for("PlazaSacks")
    cloth = piece("Sacks", "Fabric", (206, 180, 134), variant="WovenLinen")
    cloth2 = piece("SacksDark", "Fabric", (176, 146, 104), variant="WovenLinen")
    rope = piece("Rope", "Fabric", (120, 90, 60))
    grain = piece("Grain", "Sand", YELLOW)
    wood = piece("Pallet", "Wood", WEATHERED)
    red = piece("Marks", "SmoothPlastic", TEAL)
    for y in (-1.2, -0.4, 0.4, 1.2):
        cbox(wood, (4.4, 0.6, 0.16), at=(rng.uniform(-0.06, 0.06), y, 0.36), c=0.03)
    for x in (-1.9, 0, 1.9):
        wood.box((0.34, 3.0, 0.3), at=(x, 0, 0.14))
    sack(cloth, rope, T(-1.25, -0.55, 0.4, rot=(0, 4, 0)), rng, 1.05)
    sack(cloth2, rope, T(0.45, -0.75, 0.4, rot=(-4, 0, 40)), rng, 1.15)
    sack(cloth, rope, T(1.35, 0.5, 0.94, rot=(-96, 0, -62)), rng, 0.86)
    sack(cloth2, rope, T(-1.6, 1.05, 0.4, rot=(0, -6, 80)), rng, 0.8)
    # the open one: a rolled rim full of grain, with a scoop, a little spilt
    with put(T(0.15, 1.0, 0.42), cloth, grain, wood):
        lathe(cloth, [(0.5, 0.0), (0.78, 0.2), (0.8, 0.8), (0.84, 0.98), (0.78, 1.14), (0.62, 1.1), (0.58, 0.9)], seg=10)
        lathe(grain, [(0.66, 0.9), (0.5, 1.08)], seg=9, tip=1.26)
        beam(wood, (0.1, 0.1, 1.1), (0.5, 0.62, 1.85), 0.12, 0.12)
        lathe(wood, [(0.16, -0.1), (0.22, 0.25)], at=(0.02, 0.0, 1.0), rot=(-30, 20, 0), seg=6)
    lumps(grain, (0.9, 2.0, 0.0), 0.8, 0.6, 0.18, rng, seg=7)
    with put(T(-1.6, 1.05, 0.4, rot=(0, -6, 14)), red):
        slab(red, [(x * 0.3, 0.52 + z * 0.3) for x, z in star(5, 1.0, 0.45)], 0.4, 0.76)
    return [cloth, cloth2, rope, grain, wood, red]


def wheel(wood, iron, m, r=1.5, spokes=6, seg=12):
    """A spoked cartwheel in local X/Z, its axle along Y."""
    with put(m @ T(rot=(90, 0, 0)), wood, iron):
        hoop(wood, [[(math.cos(k / seg * TAU) * rr, math.sin(k / seg * TAU) * rr, z) for k in range(seg)] for rr, z in ((r * 0.8, -0.14), (r * 0.96, -0.14), (r * 0.96, 0.14), (r * 0.8, 0.14))])
        hoop(iron, [[(math.cos(k / seg * TAU) * rr, math.sin(k / seg * TAU) * rr, z) for k in range(seg)] for rr, z in ((r * 0.92, 0.0), (r, -0.18), (r, 0.18))])
        for k in range(spokes):
            a = k / spokes * TAU
            c, s = math.cos(a), math.sin(a)
            beam(wood, (c * 0.2, s * 0.2, 0), (c * r * 0.86, s * r * 0.86, 0), 0.16, 0.14)
        lathe(wood, [(0.24, -0.34), (0.34, 0.0), (0.24, 0.34)], seg=7)
        lathe(iron, [(0.14, -0.46), (0.14, 0.46)], seg=6)


def plaza_hand_cart():
    rng = rng_for("PlazaHandCart")
    wood = piece("Boards", "WoodPlanks", HONEY)
    oak = piece("Frame", "Wood", OAK)
    iron = piece("Iron", "Metal", IRON)
    clay = piece("Pots", "Brick", (198, 112, 76))
    leaf = piece("Leaf", "LeafyGrass", LEAF)
    pink = piece("Pink", "SmoothPlastic", PINK)
    yellow = piece("Yellow", "SmoothPlastic", YELLOW)
    violet = piece("Violet", "SmoothPlastic", VIOLET)
    # the bed runs along X; handles to -X, resting on a leg
    for s in (-1, 1):
        beam(oak, (-4.2, s * 1.0, 2.0), (2.3, s * 1.05, 2.0), 0.24, 0.28)
        lathe(oak, [(0.15, 0), (0.18, 0.5)], at=(-4.6, s * 1.0, 2.0), rot=(0, 90, 0), seg=6)
        wheel(oak, iron, T(0.5, s * 1.62, 1.5), 1.5)
        beam(oak, (-1.8, s * 1.0, 2.0), (-1.95, s * 1.1, 0.0), 0.22, 0.22)
        for i, z in enumerate((2.36, 2.86)):
            wood.box((4.3, 0.14, 0.42), at=(0.1, s * 1.16, z))
        for x in (-1.9, 0.1, 2.1):
            oak.box((0.22, 0.2, 1.1), at=(x, s * 1.28, 2.55))
    beam(oak, (-1.9, -1.05, 0.9), (-1.9, 1.05, 0.9), 0.16, 0.2)
    rod(iron, [(0.5, -1.7, 1.5), (0.5, 1.7, 1.5)], 0.12, 6)
    for x in (0.2, 0.8):
        oak.box((0.2, 2.2, 0.4), at=(x, 0, 1.76))
    for i in range(6):
        wood.box((0.68, 2.2, 0.16), at=(-1.68 + i * 0.72, 0, 2.2))
    for x in (-2.06, 2.26):
        cbox(wood, (0.14, 2.2, 0.5), at=(x, 0, 2.5), c=0.03)
    # a cargo of potted flowers for sale
    k = 0
    for x in (-1.45, -0.45, 0.55, 1.6):
        for y in (-0.55, 0.55):
            p = (pink, yellow, violet)[k % 3]
            h = 0.62 + 0.08 * (k % 2)
            lathe(clay, [(0.28, 2.26), (0.36, 2.26 + h * 0.75), (0.44, 2.26 + h * 0.78), (0.42, 2.26 + h)], at=(x, y, 0), seg=7)
            flowers(leaf, p, yellow if p is not yellow else None, (x, y, 2.26 + h), 0.95, 0.9, 0.55, 3, rng, 0.26)
            k += 1
    # a watering can on the ground beside the leg
    with put(T(-2.9, 1.5, 0, rot=(0, 0, 25)), iron):
        lathe(iron, [(0.36, 0.0), (0.36, 0.6), (0.2, 0.66)], seg=8)
        rod(iron, [(0.3, 0, 0.3), (0.75, 0, 0.7)], (0.1, 0.06), 5)
        rod(iron, [(-0.3, 0, 0.1), (-0.66, 0, 0.4), (-0.3, 0, 0.64)], 0.05, 4, 4)
    return [wood, oak, iron, clay, leaf, pink, yellow, violet]


def plaza_hay_cart():
    rng = rng_for("PlazaHayCart")
    wood = piece("Boards", "WoodPlanks", WEATHERED)
    oak = piece("Frame", "Wood", OAK)
    iron = piece("Iron", "Metal", IRON)
    hay = piece("Hay", "Grass", STRAW)
    hay2 = piece("HayDark", "Grass", STRAW_DARK)
    # along Y: the shafts come forward to +Y and rest on the ground
    for s in (-1, 1):
        beam(oak, (s * 1.3, -3.0, 2.0), (s * 1.3, 2.8, 2.0), 0.3, 0.34)
        beam(oak, (s * 1.24, 2.6, 2.0), (s * 0.95, 6.0, 0.16), 0.24, 0.26)
        wheel(oak, iron, T(s * 2.0, -0.4, 1.75, rot=(0, 0, 90)), 1.75, 8, 14)
        # ladder sides leaning out
        for y in (-2.7, -1.1, 0.7, 2.5):
            beam(oak, (s * 1.36, y, 2.0), (s * 1.95, y, 4.2), 0.2, 0.22)
        for k, t in enumerate((0.28, 0.62, 0.95)):
            x, z = 1.36 + 0.59 * t, 2.0 + 2.2 * t
            beam(wood, (s * (x - 0.16), -3.0, z), (s * (x - 0.16), 2.8, z + (0.12 if k == 1 and s > 0 else 0)), 0.14, 0.34, up=(0.25 * s, 0, 1))
    beam(oak, (-0.96, 5.9, 0.2), (0.96, 5.9, 0.2), 0.2, 0.2)
    rod(iron, [(-2.1, -0.4, 1.75), (2.1, -0.4, 1.75)], 0.14, 6)
    oak.box((2.4, 0.5, 0.34), at=(0, -0.4, 1.94))
    for i in range(7):
        wood.box((0.38, 5.7, 0.16), at=(-1.2 + i * 0.4, -0.1 + rng.uniform(-0.05, 0.05), 2.22))
    for y in (-2.95, 2.75):
        for z in (2.5, 3.1):
            beam(wood, (-1.55, y, z), (1.55, y, z), 0.14, 0.4)
    # the load: tumbled heaps, shaggy with wisps
    def heap(p, at, r, sq, n):
        v = p.ball(r, at=at, squash=sq, subdiv=2, rot=(0, 0, rng.uniform(0, 90)))
        p.jitter(v, 0.14, rng)
        for k in range(n):
            t = 1 - 1.35 * (k + 0.5) / n
            a = k * 2.39996 + rng.uniform(-0.3, 0.3)
            q = math.sqrt(max(0.0, 1 - t * t))
            d = Vector((math.cos(a) * q, math.sin(a) * q, t))
            c = Vector(at) + Vector([d[i] * r * sq[i] * 0.94 for i in range(3)])
            # each wisp lies along the heap, its tip lifting off it
            side = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))).normalized()
            run = (side * rng.uniform(-1, 1) + Vector((0, 0, -0.7)) + d * 0.35).normalized()
            u = run.cross(d).normalized() * 0.11
            (hay2 if (k + (p is hay2)) % 2 else hay).loft([[tuple(c - run * 0.4 + u), tuple(c - run * 0.4 - u), tuple(c - run * 0.4 - d * 0.14)], [tuple(c + u + d * 0.08), tuple(c - u + d * 0.08), tuple(c - d * 0.08)]], tip=tuple(c + run * rng.uniform(0.5, 0.8) + d * 0.22))

    for at, r, sq, p, n in (((0.0, -0.1, 3.0), 2.2, (0.78, 1.28, 0.62), hay, 26), ((-0.45, -1.2, 3.7), 1.5, (0.95, 1.0, 0.8), hay, 12), ((0.5, 0.9, 3.8), 1.45, (0.95, 1.1, 0.72), hay2, 12), ((0.1, -0.3, 4.5), 1.25, (1, 1, 0.8), hay, 12), ((-0.6, 1.3, 3.5), 1.15, (1, 1, 0.8), hay, 8)):
        heap(p, at, r, sq, n)
    # spilt hay, and a fork stuck in
    lumps(hay2, (2.4, 2.4, 0), 1.5, 1.2, 0.35, rng, seg=8)
    lumps(hay, (-2.2, 3.6, 0), 1.0, 0.8, 0.25, rng, seg=7)
    beam(oak, (0.3, 0.4, 4.6), (1.2, 2.4, 7.4), 0.16, 0.16)
    beam(iron, (0.02, 0.5, 4.72), (0.62, 0.3, 4.72), 0.1, 0.1)
    for q in (-1, 0, 1):
        beam(iron, (0.32 + q * 0.28, 0.4 - q * 0.1, 4.75), (0.1 + q * 0.28, 0.0 - q * 0.1, 4.0), 0.08, 0.08)
    return [wood, oak, iron, hay, hay2]


def plaza_well():
    rng = rng_for("PlazaWell")
    lime = piece("Stone", "Limestone", LIME)
    shade = piece("StoneShade", "Limestone", SHADE)
    oak = piece("Timber", "Wood", OAK)
    roof = piece("Roof", "ClayRoofTiles", TERRACOTTA)
    roof2 = piece("RoofDark", "ClayRoofTiles", TERRACOTTA_DARK)
    iron = piece("Iron", "Metal", IRON)
    wood = piece("Bucket", "Wood", HONEY)
    rope = piece("Rope", "Fabric", (206, 176, 124))
    water = piece("Water", "Glass", (86, 170, 214), transparency=0.2)
    leaf = piece("Ivy", "LeafyGrass", LEAF)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    # a step, then three rings of blocks and a coping
    lathe(shade, [(3.0, -0.1), (3.0, 0.3), (2.86, 0.42), (1.6, 0.42)], seg=18)
    for j in range(3):
        n = 10
        for i in range(n):
            a0 = (i + 0.5 * (j % 2)) * 360 / n + 0.9
            a1 = a0 + 360 / n - 1.8
            q = rng.uniform(-0.05, 0.05)
            z0, z1 = 0.36 + j * 0.72, 0.36 + (j + 1) * 0.72 - 0.05
            rings = []
            for a in (a0, (a0 + a1) / 2, a1):
                rings.append([(*pol(r, a), z) for r, z in ((1.7, z0), (2.26 + q, z0), (2.36 + q, (z0 + z1) / 2), (2.26 + q, z1), (1.7, z1))])
            (shade if (i * 5 + j * 3) % 4 == 0 else lime).loft(rings)
    lathe(shade, [(1.75, 0.4), (1.75, 2.5)], seg=14)
    for i in range(9):
        a0, a1 = i * 40 + 0.8, i * 40 + 39.2
        rings = [[(*pol(r, a), z) for r, z in ((1.5, 2.46), (2.5, 2.46), (2.5, 2.72), (2.4, 2.84), (1.6, 2.84), (1.5, 2.74))] for a in (a0, (a0 + a1) / 2, a1)]
        (lime if i % 3 else shade).loft(rings)
    plate(water, [pol(1.6, k * 30) for k in range(12)], 2.5, 2.56)
    # posts and the roof
    for s in (-1, 1):
        cbox(oak, (0.46, 0.5, 4.6), at=(s * 2.0, 0, 4.7), c=0.06)
        for f in (-1, 1):
            beam(oak, (s * 2.0, f * 0.2, 5.8), (s * 2.0, f * 1.25, 6.75), 0.28, 0.28)
        cbox(oak, (0.34, 3.2, 0.34), at=(s * 2.0, 0, 6.8), c=0.05)
        for f in (-1, 1):
            beam(oak, (s * 2.75, f * 1.9, 6.62), (s * 2.75, 0, 8.62), 0.2, 0.34)
        iron.box((0.56, 0.6, 0.14), at=(s * 2.0, 0, 3.0))
    cbox(oak, (5.9, 0.36, 0.36), at=(0, 0, 8.36), c=0.05)
    for f in (-1, 1):
        for j in range(4):
            run = min(0.68, 2.08 - j * 0.53 - 0.03)
            y0, z0 = f * (2.08 - j * 0.53), 6.76 + j * 0.555
            y1, z1 = y0 - f * run, z0 + 0.56 * run / 0.68
            n = 7
            w = 5.7 / n
            for i in range(n + j % 2):
                x0 = max(-2.85, -2.85 + w * (i - 0.5 * (j % 2))) + 0.02
                x1 = min(2.85, -2.85 + w * (i + 1 - 0.5 * (j % 2))) - 0.02
                q = rng.uniform(-0.05, 0.06)
                p = roof2 if (i * 3 + j + (f > 0)) % 4 == 0 else roof
                p.loft([[(x0, y0 + f * q, z0 - q), (x1, y0 + f * q, z0 - q), (x1, y1, z1), (x0, y1, z1)], [(x0, y0 + f * (q + 0.1), z0 - q + 0.16), (x1, y0 + f * (q + 0.1), z0 - q + 0.16), (x1, y1 + f * 0.02, z1 + 0.1), (x0, y1 + f * 0.02, z1 + 0.1)]])
        oak.loft([[(x, f * 1.9, 6.66), (x, f * 1.9, 6.78), (x, 0, 8.8), (x, 0, 8.64)] for x in (-2.66, 2.66)])
    for i in range(6):
        x = -2.5 + i
        lathe(roof2 if i % 2 else roof, [(0.3, -0.54), (0.36, 0.54)], at=(x, 0, 8.86), rot=(0, 90, 0), seg=6)
    for s in (-1, 1):
        lathe(gold, [(0.12, 0), (0.26, 0.16), (0.12, 0.34)], at=(s * 2.95, 0, 8.86), rot=(0, 90 * s, 0), seg=6)
    # the windlass with its crank, rope and bucket
    lathe(wood, [(0.3, -1.76), (0.3, 1.76)], at=(0, 0, 4.9), rot=(0, 90, 0), seg=8)
    for k in range(5):
        torus(rope, 0.35, 0.08, at=(-0.4 + k * 0.17, 0, 4.9), rot=(0, 90, 0), seg=8, sides=4)
    rod(iron, [(2.1, 0, 4.9), (2.62, 0, 4.9), (2.62, 0.5, 4.5), (3.0, 0.5, 4.5)], 0.09, 5)
    rod(rope, [(0.3, 0.32, 4.8), (0.3, 0.32, 4.14)], 0.07, 4)
    with put(T(0.3, 0.32, 3.0), wood, iron):
        lathe(wood, [(0.42, 0.0), (0.54, 0.8), (0.46, 0.8), (0.42, 0.6)], seg=9)
        for z, r in ((0.18, 0.45), (0.6, 0.52)):
            torus_band(iron, r, z, 0.06, 0.05, 9)
        rod(iron, [(-0.5, 0, 0.72), (-0.3, 0, 1.1), (0, 0, 1.2), (0.3, 0, 1.1), (0.5, 0, 0.72)], 0.05, 4)
    # ivy up one post and over the rim, a spare bucket, tufts
    pts = [(-2.3, 0.2, 2.6), (-2.36, 0.36, 3.6), (-2.1, 0.4, 4.6), (-2.3, 0.3, 5.6)]
    rod(leaf, pts, 0.08, 4)
    for k in range(13):
        t = k / 12
        z = 2.5 + t * 3.3
        x = -2.1 - 0.2 * math.sin(t * 9)
        sprig(leaf, (x, 0.3 + 0.1 * (k % 2), z), (-0.3 + 0.6 * (k % 2), 1, 0.2), 0.36, rng)
    for k in range(4):
        a = -118 + k * 11
        x, y = pol(2.5, a)
        ux, uy = pol(1, a)
        ribbon(leaf, [(x - ux * 0.6, y - uy * 0.6, 2.9), (x + ux * 0.05, y + uy * 0.05, 2.9), (x + ux * 0.08, y + uy * 0.08, 2.2), (x, y, 1.6 - 0.3 * (k % 2))], [0.2, 0.3, 0.28, 0.14], (uy, -ux, 0), 0.08)
    with put(T(1.9, 2.1, 0.42, rot=(0, 0, 30)), wood, iron):
        lathe(wood, [(0.4, 0.0), (0.52, 0.76), (0.44, 0.76), (0.4, 0.56)], seg=9)
        torus_band(iron, 0.45, 0.2, 0.06, 0.05, 9)
        torus_band(iron, 0.5, 0.58, 0.06, 0.05, 9)
    for a in (30, 150, 240, 310):
        tuft(leaf, *pol(3.05, a), 0.0, rng, n=4, h=0.7)
    return [lime, shade, oak, roof, roof2, iron, wood, rope, water, leaf, gold]


# ================================================================================ the training yard


def straw_tuft(p, at, normal, r, length, n, rng):
    """Straw bursting out of something along `normal`."""
    m = aim(at, normal, rng.uniform(0, TAU))
    for k in range(n):
        a = k / n * TAU + rng.uniform(-0.2, 0.2)
        q = r * (0.35 if k % 3 == 0 else 1.0)
        c, s = math.cos(a), math.sin(a)
        w = 0.09
        tip = (c * (q + length * 0.4), s * (q + length * 0.4), length * rng.uniform(0.75, 1.15))
        p.loft([[tuple(m @ Vector(v)) for v in ((c * q * 0.7 - s * w, s * q * 0.7 + c * w, -0.12), (c * q * 0.7 + s * w, s * q * 0.7 - c * w, -0.12), (c * (q * 0.7 + w * 1.6), s * (q * 0.7 + w * 1.6), -0.12))]], tip=tuple(m @ Vector(tip)))


def arrow(shaft, feather, m, length=1.7):
    """An arrow standing in frame m, its point buried below the origin, its feathers up local Z."""
    with put(m, shaft, feather):
        beam(shaft, (0, 0, -0.3), (0, 0, length), 0.09, 0.09)
        for k in range(2):
            with put(T(rot=(0, 0, 90 * k)), feather):
                slab(feather, [(0.0, length - 0.56), (0.2, length - 0.36), (0.2, length - 0.04), (-0.2, length - 0.04), (-0.2, length - 0.36)], -0.03, 0.03)


def bale(hay, rope, m, size, rng):
    """A straw bale, roped twice, with loose ends."""
    w, d, h = size
    with put(m, hay, rope):
        cbox(hay, size, at=(0, 0, h / 2), c=0.14, jit=0.035, rng=rng)
        for s in (-1, 1):
            x = s * w * 0.26
            hoop(rope, [[(x + dx, y, z) for y, z in rect(-d / 2 - k, d / 2 + k, -k, h + k)] for dx, k in ((-0.07, 0.0), (0.0, 0.07), (0.07, 0.0), (0.0, -0.08))])
        for s in (-1, 1):
            straw_tuft(hay, (s * (w / 2 - 0.05), rng.uniform(-0.2, 0.2) * d, h * rng.uniform(0.4, 0.7)), (s, 0, 0.1), d * 0.24, 0.3, 5, rng)


def target_face(white, red, blue, gold, m, r=1.6, seg=14, deep=0.5):
    """Painted rings on a straw boss; local Z is out of it."""
    with put(m, white, red, blue, gold):
        lathe(white, [(r, -deep), (r, 0.0), (r * 0.96, 0.05)], seg=seg)
        lathe(red, [(r * 0.76, -0.1), (r * 0.76, 0.085)], seg=seg)
        lathe(blue, [(r * 0.5, -0.1), (r * 0.5, 0.12)], seg=seg)
        lathe(gold, [(r * 0.24, -0.1), (r * 0.24, 0.155)], seg=8)


def wooden_sword(wood, grip, m, length=2.6):
    """A practice sword standing on its pommel along local Z."""
    with put(m, wood, grip):
        slab(wood, [(-0.15, 0.9), (0.15, 0.9), (0.13, length - 0.35), (0.0, length), (-0.13, length - 0.35)], -0.07, 0.07)
        beam(wood, (-0.45, 0, 0.84), (0.45, 0, 0.84), 0.18, 0.2)
        beam(grip, (0, 0, 0.16), (0, 0, 0.8), 0.13, 0.13)
        lathe(wood, [(0.1, 0.0), (0.16, 0.1), (0.08, 0.22)], seg=6)


def round_shield(wood, rim, boss, m, r=0.95, cross=False):
    """A shield hung facing local +Y."""
    with put(m @ T(rot=(-90, 0, 0)), wood, rim, boss):
        lathe(wood, [(r * 0.94, -0.06), (r * 0.94, 0.08), (r * 0.5, 0.17)], seg=10)
        hoop(rim, [[(math.cos(k / 10 * TAU) * rr, math.sin(k / 10 * TAU) * rr, z) for k in range(10)] for rr, z in ((r * 0.86, -0.1), (r, -0.1), (r, 0.13), (r * 0.86, 0.15))])
        lathe(boss, [(0.26, 0.1), (0.24, 0.24)], seg=8, tip=0.36)
        if cross:
            for a in (0, 90):
                with put(T(rot=(0, 0, a)), rim):
                    rim.box((0.18, r * 1.75, 0.12), at=(0, 0, 0.15 + a * 0.0004))


def plaza_yard():
    rng = rng_for("PlazaYard")
    sand = piece("Sand", "Sand", SAND)
    wood = piece("Boards", "WoodPlanks", WEATHERED)
    oak = piece("Timber", "Wood", OAK)
    honey = piece("Honey", "Wood", HONEY)
    rope = piece("Rope", "Fabric", (206, 176, 124))
    iron = piece("Iron", "Metal", IRON)
    steel = piece("Steel", "Metal", (176, 184, 192))
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    hay = piece("Hay", "Grass", STRAW)
    red = piece("Red", "Fabric", RED)
    navy = piece("Navy", "Fabric", NAVY)
    cream = piece("Cream", "Fabric", CREAM)
    roof = piece("Roof", "RoofShingles", TERRACOTTA)
    roof2 = piece("RoofDark", "RoofShingles", TERRACOTTA_DARK)
    grass = piece("Grass", "Grass", LEAF)
    glow = piece("Glow", "Neon", GLOW, neon_light={"range": 18, "brightness": 0.9})

    # ---- the ground: sand in raked furrows, with rings raked round the three dummies
    ys = [-10.1 + 20.2 * k / 38 for k in range(39)]
    rings = []
    for i in range(9):
        x = -12.95 + 25.9 * i / 8
        ring = [(x, ys[0], -0.4)]
        for k, y in enumerate(ys):
            z = 0.215 if k % 2 else 0.165
            ring.append((x, y + (0.22 * math.sin(i * 1.3 + 0.4) if 0 < k < 38 else 0), z + rng.uniform(-0.008, 0.008)))
        ring.append((x, ys[-1], -0.4))
        rings.append(ring)
    sand.loft(rings)
    for x in (-8, 0, 8):
        for r in (1.7, 2.5):
            seg = 16
            hoop(sand, [[(x + pol(rr, k * 360 / seg)[0], -2 + pol(rr, k * 360 / seg)[1], z) for k in range(seg)] for rr, z in ((r - 0.32, 0.05), (r, 0.25), (r + 0.32, 0.05))])
        # trampled smooth round the post
        lathe(sand, [(1.5, 0.0), (1.45, 0.2), (1.0, 0.222)], at=(x, -2, 0), seg=14)
    # the board border, in lengths, with pegs; a plank threshold in the gate
    def edge(a, b, n):
        a, b = Vector(a), Vector(b)
        d = (b - a) / n
        for i in range(n):
            p, q = a + d * i, a + d * (i + 1)
            g = d.normalized() * 0.03
            z = 0.12 + rng.uniform(-0.03, 0.03)
            beam(wood, (p.x + g.x, p.y + g.y, z), (q.x - g.x, q.y - g.y, z + rng.uniform(-0.03, 0.03)), 0.3, 0.7)
            m = (p + q) / 2
            side = Vector((-d.y, d.x)).normalized() * 0.24
            beam(oak, (m.x + side.x, m.y + side.y, -0.2), (m.x + side.x, m.y + side.y, 0.62), 0.2, 0.2)

    edge((-12.95, -10.0), (-12.95, 10.0), 5)
    edge((12.95, 10.0), (12.95, -10.0), 5)
    edge((12.95, -10.1), (-12.95, -10.1), 6)
    edge((-12.95, 10.1), (-4.9, 10.1), 2)
    edge((4.9, 10.1), (12.95, 10.1), 2)
    for i in range(3):
        cbox(wood, (9.4, 0.52, 0.5), at=(rng.uniform(-0.05, 0.05), 10.05 + i * 0.56, 0.0 + 0.004 * i), c=0.05)

    # ---- the fence: rough posts, three wandering rails, rope lashings
    def post(x, y, h=4.0):
        r = rng.uniform(0.27, 0.33)
        lx, ly = rng.uniform(-0.07, 0.07), rng.uniform(-0.07, 0.07)
        oak.loft([[(x + lx * t + math.cos(k / 6 * TAU) * r * q, y + ly * t + math.sin(k / 6 * TAU) * r * q, z) for k in range(6)] for t, q, z in ((0, 1.05, -0.3), (1, 0.95, h - 0.28), (1, 0.6, h))])

    def run(a, b, n, out, brace=()):
        a, b = Vector((*a, 0)), Vector((*b, 0))
        o = Vector((*out, 0)) * 0.25
        pts = [a + (b - a) * i / n for i in range(n + 1)]
        for i, p in enumerate(pts):
            post(p.x, p.y, 4.0 + rng.uniform(-0.12, 0.0))
        for i in range(n):
            p, q = pts[i], pts[i + 1]
            d = (q - p).normalized() * 0.28
            for j, z in enumerate((1.05, 2.15, 3.2)):
                z0, z1 = z + rng.uniform(-0.1, 0.1), z + rng.uniform(-0.1, 0.1)
                f = o * (1.0 if (i + j) % 2 else 0.9)
                beam(wood, p - d + f + Vector((0, 0, z0)), q + d + f + Vector((0, 0, z1)), 0.16, 0.4 + rng.uniform(-0.03, 0.05), taper=rng.uniform(0.86, 1.0))
            if i in brace:
                beam(wood, p + o * 1.55 + Vector((0, 0, 0.7)), q + o * 1.55 + Vector((0, 0, 3.3)), 0.14, 0.36)
        for i in range(0, n + 1, 2):
            torus(rope, 0.36, 0.08, at=(pts[i].x, pts[i].y, 3.2), seg=6, sides=3, rot=(8, 6, 0))

    fx, fy = 13.4, 10.55
    run((-fx, -fy), (-fx, fy), 6, (-1, 0), (1, 4))
    run((fx, -fy), (fx, fy), 6, (1, 0), (2, 5))
    run((-fx + 4.4, -fy), (fx - 4.4, -fy), 5, (0, -1), (1, 3))
    for s in (-1, 1):
        run((s * (fx - 4.4), -fy), (s * fx, -fy), 1, (0, -1))
        run((s * 6.25, fy), (s * fx, fy), 2, (0, 1), (1,) if s > 0 else ())
    # grass at the fence's feet, outside
    for x, y in ((-13.7, -6), (-13.7, 2.5), (-13.6, 8), (13.7, -8), (13.7, 0), (13.6, 6.5), (-1, -10.75), (-11.5, 10.75), (8.5, 10.75)):
        tuft(grass, x, y, 0.0, rng, n=5, h=0.9)
        moss_pad(grass, (x, y, 0.0), 0.9, 0.5, 0.15, rng, seg=6, sink=0.12)

    # ---- the gate: two great posts on stones, braced beams, a shingled roof, crossed swords
    stone_ = piece("Stone", "Limestone", SHADE)
    gx, gy = 5.35, 10.6
    for s in (-1, 1):
        x = s * gx
        cbox(stone_, (1.5, 1.5, 0.9), at=(x, gy, 0.3), c=0.14, jit=0.03, rng=rng)
        cbox(oak, (0.86, 0.86, 7.4), at=(x, gy, 3.9), c=0.1)
        for z in (1.3, 6.0):
            cbox(iron, (1.0, 1.0, 0.26), at=(x, gy, z), c=0.04)
        beam(oak, (s * (gx - 0.3), gy, 5.9), (s * (gx - 1.6), gy, 7.3), 0.4, 0.4)
        for f in (-1, 1):
            beam(oak, (x, gy + f * 0.3, 5.9), (x, gy + f * 1.25, 7.4), 0.34, 0.36)
        cbox(oak, (0.5, 3.5, 0.5), at=(x, gy, 7.62), c=0.06)
        # a lantern under each end of the front beam
        lantern(iron, glow, iron, T(s * 3.7, gy + 1.45, 6.2, s=0.66), 0.55, 1.0)
        rod(iron, [(s * 3.7, gy + 1.45, 7.6), (s * 3.7, gy + 1.45, 7.2)], 0.07, 4)
    cbox(oak, (12.4, 0.6, 0.6), at=(0, gy, 7.6), c=0.08)
    for f in (-1, 1):
        cbox(oak, (12.2, 0.4, 0.46), at=(0, gy + f * 1.45, 7.86), c=0.06)
    # the roof: a gable to the plaza, two slopes of shingles with a sagging edge and one missing
    half, low, pitch, depth = 6.7, 7.5, 0.5, 1.95
    for s in (-1, 1):
        for j in range(6):
            x0, z0 = half - j * 1.12, low + j * 1.12 * pitch
            n = 4
            w = 2 * depth / n
            for i in range(n + j % 2):
                y0 = max(-depth, -depth + w * (i - 0.5 * (j % 2))) + 0.025
                y1 = min(depth, -depth + w * (i + 1 - 0.5 * (j % 2))) - 0.025
                if s < 0 and j == 3 and i == 3:
                    continue
                q = rng.uniform(-0.05, 0.1)
                p = roof2 if (i * 5 + j * 3 + (s > 0)) % 7 < 2 else roof
                run_ = min(1.36, x0 - 0.04)
                xa, za, xb, zb = x0 + q, z0 - q * pitch, x0 - run_, z0 + run_ * (pitch - 0.088)
                p.loft([[(s * xa, gy + y0, za), (s * xa, gy + y1, za), (s * xb, gy + y1, zb), (s * xb, gy + y0, zb)], [(s * (xa + 0.06), gy + y0, za + 0.18), (s * (xa + 0.06), gy + y1, za + 0.18), (s * (xb + 0.02), gy + y1, zb + 0.1), (s * (xb + 0.02), gy + y0, zb + 0.1)]])
        wood.loft([[(s * (half - 0.3), y, low + 0.04), (0, y, low + (half - 0.3) * pitch + 0.04), (0, y, low + (half - 0.3) * pitch - 0.14), (s * (half - 0.3), y, low - 0.14)] for y in (gy - depth + 0.14, gy + depth - 0.14)])
        for f in (-1, 1):
            # barge boards, carved at the foot
            beam(oak, (s * (half + 0.1), gy + f * (depth + 0.02), low - 0.02), (0, gy + f * (depth + 0.02), low + (half + 0.1) * pitch - 0.02), 0.18, 0.5)
            lathe(oak, [(0.26, -0.1), (0.26, 0.1)], at=(s * (half + 0.05), gy + f * (depth + 0.02), low - 0.12), rot=(90, 0, 0), seg=8)
    ridge = low + half * pitch
    beam(oak, (0, gy - depth - 0.25, ridge + 0.1), (0, gy + depth + 0.25, ridge + 0.1), 0.42, 0.4)
    for f in (-1, 1):
        lathe(gold, [(0.14, 0), (0.28, 0.18), (0.14, 0.38)], at=(0, gy + f * (depth + 0.2), ridge + 0.1), rot=(-90 * f, 0, 0), seg=6)
        # boarded gables
        for i in range(8):
            xa, xb = -4.8 + i * 1.2 + 0.025, -4.8 + (i + 1) * 1.2 - 0.025
            t = lambda x: low + (half - abs(x)) * pitch - 0.1  # noqa: E731
            y = gy + f * (1.36 + 0.02 * (i % 2))
            slab(wood, [(xa, 7.9), (xb, 7.9), (xb, t(xb)), (xa, t(xa))], y - 0.08, y + 0.08)
        beam(oak, (0, gy + f * 1.49, 8.0), (0, gy + f * 1.49, ridge - 0.1), 0.3, 0.34)
    # the shield and crossed swords: big on the plaza side, small inside
    shield = mirror([(0.0, -1.0), (0.62, -0.5), (0.82, 0.12), (0.78, 0.78), (0.0, 0.92)])
    for f, k in ((1, 1.12), (-1, 1.0)):
        with put(T(0, gy + f * 1.35, 8.46, rot=(0, 0, 0 if f > 0 else 180)), iron, red, gold, steel, oak):
            for s in (-1, 1):
                q = 0.42 + 0.05 * s
                slab(steel, [(x * k, z * k) for x, z in moved([(0.0, 2.15), (0.2, 1.85), (0.18, -0.4), (-0.18, -0.4), (-0.2, 1.85)], 0, 0, s * 63)], q - 0.12, q + 0.02)
                slab(gold, [(x * k, z * k) for x, z in moved([(-0.5, -0.7), (0.5, -0.7), (0.58, -0.44), (-0.58, -0.44)], 0, 0, s * 63)], q - 0.16, q + 0.07)
                slab(oak, [(x * k, z * k) for x, z in moved(rect(-0.12, 0.12, -1.3, -0.6), 0, 0, s * 63)], q - 0.14, q + 0.04)
                slab(gold, [(x * k, z * k) for x, z in moved(ngon(0.22, 6, 0, -1.4), 0, 0, s * 63)], q - 0.16, q + 0.06)
            slab(iron, [(x * k * 0.78, z * k * 0.78) for x, z in shield], 0.1, 0.62, 0.06)
            slab(red, [(x * k * 0.64, z * k * 0.64) for x, z in shield], 0.2, 0.69, 0.04)
            slab(gold, [(x * k, z * k) for x, z in moved(TOWER, 0, 0.0, 0, 0.36)], 0.5, 0.76, 0.02)

    # ---- banners on tall poles: the back corners and either side of the gate's fence
    def banner(x, y, cloth, f=1):
        cbox(oak, (0.36, 0.36, 9.0), at=(x, y, 4.4), c=0.05)
        lathe(gold, [(0.2, 0), (0.3, 0.16), (0.16, 0.34)], at=(x, y, 8.86), seg=6, tip=0.7)
        with put(T(x, y, 0, rot=(0, 0, 0 if f > 0 else 180)), oak, cloth, gold, cream):
            beam(oak, (-0.95, 0.32, 8.4), (0.95, 0.32, 8.4), 0.18, 0.18)
            beam(oak, (0, 0, 8.4), (0, 0.4, 8.4), 0.2, 0.2)
            slab(cloth, [(-0.8, 8.44), (0.8, 8.44), (0.8, 4.4), (0.0, 5.1), (-0.8, 4.4)], 0.26, 0.4)
            for s in (-1, 1):
                slab(gold, [(s * 0.86, 8.3), (s * 0.7, 8.3), (s * 0.7, 4.72), (0.0, 5.32), (0.0, 5.04), (s * 0.86, 4.28)], 0.22, 0.44)
            slab(gold, rect(-0.86, 0.86, 8.28, 8.56), 0.2, 0.46)
            for s in (-1, 1):
                slab(cream, moved(SWORD, 0, 6.9, s * 38, 0.62), 0.23 - s * 0.01, 0.43 + s * 0.012)

    banner(-12.4, -9.5, navy)
    banner(12.4, -9.5, red)
    banner(-12.4, 9.5, red)
    banner(12.4, 9.5, navy)

    # ---- shields and a wreath of rope on the fence
    for x, y, yaw, c, cr in ((-10.2, -10.23, 0, red, False), (3.4, -10.23, 0, navy, True), (10.2, -10.23, 0, cream, False), (-13.08, -7.0, -90, navy, True), (13.08, -7.2, 90, red, False), (-13.08, 7.9, -90, cream, True)):
        round_shield(c, iron, gold, T(x, y, 2.5, rot=(0, 0, yaw)), 0.95, cr)
    torus(rope, 0.6, 0.1, at=(13.06, 7.7, 2.5), rot=(0, 90, 0), seg=10, sides=4)
    torus(rope, 0.46, 0.1, at=(12.96, 7.7, 2.42), rot=(6, 90, 0), seg=10, sides=4)

    # ---- the weapon racks: swords, axes and maces (east), spears and bows (west)
    # (racks face the middle of the yard: local +Y is out of the rack)
    with put(T(12.0, 3.6, 0.1, rot=(0, 0, 90)), oak, wood, honey, iron, steel, rope):
        for s in (-1, 1):
            beam(oak, (s * 2.6, 0.5, 0.0), (s * 2.6, -0.05, 3.4), 0.26, 0.26)
            beam(oak, (s * 2.6, -0.62, 0.0), (s * 2.6, 0.02, 3.2), 0.24, 0.24)
            beam(oak, (s * 2.6, -0.5, 0.45), (s * 2.6, 0.42, 0.45), 0.2, 0.24)
        cbox(wood, (5.8, 0.34, 0.32), at=(0, 0.14, 2.45), c=0.04)
        cbox(wood, (5.8, 0.5, 0.26), at=(0, 0.46, 0.62), c=0.04)
        for k, x in enumerate((-2.0, -1.3, -0.6)):
            wooden_sword(honey, rope, T(x, 0.6, 0.72, rot=(8, 0, 0)) @ T(rot=(0, rng.uniform(-3, 3), 0)), 2.7 + 0.2 * (k % 2))
        # an axe, a mace, a wooden maul
        with put(T(0.3, 0.6, 0.72, rot=(8, 0, 0)), honey, steel):
            beam(honey, (0, 0, 0), (0, 0, 2.9), 0.16, 0.16)
            slab(steel, [(-0.08, 2.2), (0.3, 2.1), (0.72, 1.9), (0.82, 2.4), (0.72, 2.9), (0.3, 2.66), (-0.12, 2.6)], -0.115, 0.115)
        with put(T(1.2, 0.6, 0.72, rot=(8, 0, 0)), honey, iron):
            beam(honey, (0, 0, 0), (0, 0, 2.3), 0.15, 0.15)
            lathe(iron, [(0.2, 2.1), (0.42, 2.4), (0.42, 2.66), (0.2, 2.96)], seg=8)
            for k in range(6):
                x, y = pol(0.4, k * 60)
                iron.loft([[(x * 0.9 - y * 0.2, y * 0.9 + x * 0.2, 2.4), (x * 0.9 + y * 0.2, y * 0.9 - x * 0.2, 2.4), (x * 0.9, y * 0.9, 2.7)]], tip=(x * 1.6, y * 1.6, 2.53))
        with put(T(2.0, 0.6, 0.72, rot=(8, 0, 0)), honey, oak):
            beam(honey, (0, 0, 0), (0, 0, 2.4), 0.16, 0.16)
            lathe(oak, [(0.36, -0.5), (0.4, 0.0), (0.36, 0.5)], at=(0, 0, 2.5), rot=(0, 90, 0), seg=8)
    with put(T(-12.0, 3.6, 0.1, rot=(0, 0, -90)), oak, wood, honey, iron, steel, rope, red):
        for s in (-1, 1):
            beam(oak, (s * 2.6, 0.5, 0.0), (s * 2.6, -0.05, 3.4), 0.26, 0.26)
            beam(oak, (s * 2.6, -0.62, 0.0), (s * 2.6, 0.02, 3.2), 0.24, 0.24)
            beam(oak, (s * 2.6, -0.5, 0.45), (s * 2.6, 0.42, 0.45), 0.2, 0.24)
        cbox(wood, (5.8, 0.34, 0.32), at=(0, 0.14, 2.45), c=0.04)
        cbox(wood, (5.8, 0.5, 0.26), at=(0, 0.46, 0.62), c=0.04)
        for k, x in enumerate((-2.1, -1.5, -0.9)):
            with put(T(x, 0.58, 0.72, rot=(7, 0, 0)), honey, steel, red):
                beam(honey, (0, 0, 0), (0, 0, 4.2), 0.14, 0.14)
                steel.loft([[(-0.18, 0, 4.2), (0, -0.07, 4.2), (0.18, 0, 4.2), (0, 0.07, 4.2)], [(-0.12, 0, 4.0), (0, -0.07, 4.0), (0.12, 0, 4.0), (0, 0.07, 4.0)]][::-1], tip=(0, 0, 4.9))
                lathe(red, [(0.2, 3.5), (0.1, 3.9)], seg=6)
        # two bows and a quiver
        for x in (0.2, 1.1):
            with put(T(x, 0.62, 0.8, rot=(7, 0, 0)), honey, rope):
                rod(honey, [(0.0, 0, 0.0), (0.34, 0, 0.5), (0.46, 0, 1.3), (0.34, 0, 2.1), (0.0, 0, 2.6)], 0.09, 5, 6)
                beam(rope, (0.02, 0, 0.04), (0.02, 0, 2.56), 0.05, 0.05)
        with put(T(2.1, 0.66, 0.74, rot=(10, 0, 0)), honey, red, oak, cream):
            lathe(oak, [(0.26, 0.0), (0.32, 1.5), (0.36, 1.6)], seg=8)
            for k in range(4):
                x, y = pol(0.15, k * 90 + 30)
                beam(honey, (x, y, 1.2), (x * 1.3, y * 1.3, 2.1), 0.06, 0.06)
                red.box((0.16, 0.05, 0.3), at=(x * 1.25, y * 1.25, 1.96), rot=(0, 0, 40 * k))

    # ---- archery butts along the back, arrows in them
    for x, yaw in ((-6.3, 6), (6.3, -6)):
        with put(T(x, -8.5, 0.1, rot=(0, 0, yaw)), oak, wood, honey, hay, cream, red, navy, gold, rope):
            for s in (-1, 1):
                beam(oak, (s * 1.5, 0.35, 0.0), (s * 0.55, -0.15, 4.2), 0.26, 0.26)
            beam(oak, (0, -1.35, 0.0), (0, -0.2, 4.1), 0.26, 0.26)
            beam(oak, (-1.2, 0.2, 1.0), (1.2, 0.2, 1.0), 0.2, 0.24)
            lathe(hay, [(1.6, 0.0), (1.72, 0.14), (1.72, 0.46), (1.6, 0.6)], at=(0, 0.02, 2.45), rot=(-90, 0, 0), seg=14)
            target_face(cream, red, navy, gold, T(0, 0.64, 2.45, rot=(-90, 0, 0)), 1.5, 14, 0.2)
            spots = ((0.2, 2.6), (-0.5, 2.1), (0.75, 3.1)) if x < 0 else ((-0.05, 2.42), (0.6, 1.9), (-0.8, 2.9))
            for k, (ax, az) in enumerate(spots):
                arrow(honey, red if k % 2 else cream, T(ax, 0.8, az, rot=(-90 + rng.uniform(-9, 9), 0, rng.uniform(-9, 9))), 1.35)
    # bales: a stack between the butts, more in the back corners
    bale(hay, rope, T(-1.1, -9.1, 0.12, rot=(0, 0, 3)), (2.1, 1.2, 1.15), rng)
    bale(hay, rope, T(1.15, -9.0, 0.12, rot=(0, 0, -5)), (2.1, 1.2, 1.15), rng)
    bale(hay, rope, T(0.05, -9.1, 1.28, rot=(0, 0, 8)), (2.1, 1.2, 1.1), rng)
    bale(hay, rope, T(10.6, -8.6, 0.12, rot=(0, 0, -24)), (2.2, 1.25, 1.2), rng)
    bale(hay, rope, T(-10.7, -8.6, 0.12, rot=(0, 0, 18)), (2.2, 1.25, 1.2), rng)
    # a wooden sword left stuck in the corner bale
    wooden_sword(honey, rope, T(10.4, -8.3, 3.9, rot=(0, 164, 20)), 2.9)

    # ---- the striking post in the front corner, bound with rope; a water butt and bucket, a bench
    with put(T(-9.6, 7.0, 0.1), oak, rope, wood, red):
        lathe(oak, [(0.5, -0.2), (0.46, 5.0), (0.36, 5.3)], seg=8)
        for k in range(5):
            torus(rope, 0.53, 0.12, at=(0, 0, 2.6 + k * 0.23), seg=10, sides=4, rot=(rng.uniform(-3, 3), rng.uniform(-3, 3), 0))
        for k in range(4):
            x, y = pol(1.3, k * 90 + 45)
            beam(oak, (x, y, 0.1), (x * 0.3, y * 0.3, 1.4), 0.24, 0.24)
        for z, a in ((4.4, 30), (4.0, 150)):
            x, y = pol(1, a)
            beam(wood, (x * 0.3, y * 0.3, z), (x * 1.7, y * 1.7, z), 0.24, 0.24, taper=0.8)
        torus_band(red, 0.48, 1.9, 0.14, 0.04, 8)
    # a straw mat before it
    cbox(rope, (2.6, 1.7, 0.12), at=(-7.4, 7.4, 0.24), rot=(0, 0, 8), c=0.03)
    with put(T(10.2, 7.4, 0.12, rot=(0, 0, -20)), wood, iron, honey, red):
        barrel(honey, iron, T(), 0.95, 2.4, 10, hoops=(0.18, 0.82))
        lathe(wood, [(0.4, 0.0), (0.52, 0.8), (0.44, 0.8), (0.4, 0.6)], at=(-1.5, 0.6, 0), seg=8)
        rod(iron, [(-1.98, 0.6, 0.74), (-1.8, 0.6, 1.14), (-1.5, 0.6, 1.24), (-1.2, 0.6, 1.14), (-1.02, 0.6, 0.74)], 0.05, 4)
        for z, r in ((0.16, 0.43), (0.62, 0.5)):
            with put(T(-1.5, 0.6, 0), iron):
                torus_band(iron, r, z, 0.06, 0.05, 8)
        # a ladle hooked on the butt, and a towel over its rim
        rod(iron, [(0.5, 0.75, 2.5), (0.6, 0.95, 2.1), (0.55, 1.0, 1.6)], 0.05, 4)
        with put(T(-0.35, 0.72, 2.3, rot=(0, 0, 25)), red):
            red.loft([[(x, 0.2, 0.2), (x, 0.3, 0.1), (x, 0.3, -0.9), (x, 0.18, -0.9), (x, 0.16, 0.08)] for x in (-0.35, 0.35)])
    with put(T(6.6, 8.6, 0.12, rot=(0, 0, 180)), honey, oak, red, rope):
        for y in (0.3, -0.3):
            cbox(honey, (3.6, 0.52, 0.2), at=(0, y, 1.35), c=0.04)
        for s in (-1, 1):
            for y in (0.34, -0.34):
                beam(oak, (s * 1.35, y * 1.4, 0.0), (s * 1.25, y * 0.8, 1.3), 0.22, 0.22)
            beam(oak, (s * 1.28, -0.4, 0.6), (s * 1.28, 0.4, 0.6), 0.16, 0.2)
        # a pair of practice gloves and a rolled bandage left on it
        for s in (-1, 1):
            lathe(red, [(0.2, 0.0), (0.3, 0.2), (0.3, 0.42), (0.16, 0.58)], at=(0.9 + s * 0.34, 0.1, 1.44), seg=7, rot=(0, s * 12, 0))
        lathe(rope, [(0.2, -0.2), (0.2, 0.2)], at=(-0.6, 0.0, 1.64), rot=(0, 90, 30), seg=8)
    return [sand, wood, oak, honey, rope, iron, steel, gold, hay, red, navy, cream, roof, roof2, grass, glow, stone_]


# ================================================================================ the dummies


def _dummy_base(oak, post, rope, iron):
    """The cross-shaped foot and the post every dummy stands on. Only the post is solid."""
    post.box((0.62, 0.62, 4.4), at=(0, 0, 2.2))
    for k in range(2):
        with put(T(rot=(0, 0, 45 + 90 * k)), oak):
            cbox(oak, (2.9, 0.5, 0.36), at=(0, 0, 0.2 + 0.07 * k), c=0.05)
    for k in range(4):
        x, y = pol(1, 45 + 90 * k)
        beam(oak, (x * 1.15, y * 1.15, 0.34), (x * 0.28, y * 0.28, 1.15), 0.24, 0.24)
        iron.box((0.16, 0.16, 0.1), at=(x * 1.2, y * 1.2, 0.46), rot=(0, 0, 45))


def _wide(profile, z):
    """A turned shape's radius at height z."""
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / max(1e-6, z1 - z0)
    return profile[-1][0]


def _skin(profile, ang, z):
    """The point and outward direction of a turned shape at `ang` degrees clockwise from +Y."""
    r, e = _wide(profile, z), 0.05
    slope = (_wide(profile, z + e) - _wide(profile, z - e)) / (2 * e)
    x, y = pol(1, ang)
    return Vector((x * r, y * r, z)), Vector((x, y, -slope)).normalized()


def _patch(p, stitch, profile, ang, z, w, h, spin):
    """A sewn patch lying on a turned body, with big stitches round it."""
    at, n = _skin(profile, ang, z)
    y = n
    x = Vector((0, 0, 1)).cross(y).normalized()
    up = y.cross(x)
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = -x[i], y[i], up[i], at[i]
    m = m @ T(rot=(0, spin, 0))
    with put(m, p, stitch):
        slab(p, [(-w / 2, -h / 2), (w / 2, -h / 2 + 0.04), (w / 2 - 0.05, h / 2), (-w / 2 + 0.03, h / 2 - 0.03)], -0.3, 0.07, 0.03, 0.0)
        for sx, sz in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            for q in (-0.28, 0.28):
                cx, cz = (q * w, sz * h / 2) if sz else (sx * w / 2, q * h)
                stitch.box((0.06, 0.12, 0.2) if sz else (0.2, 0.12, 0.06), at=(cx, 0.04, cz))


def _button(p, hole, at, n, r):
    m = aim(at, n)
    with put(m, p, hole):
        lathe(p, [(r, -0.12), (r, 0.08), (r * 0.8, 0.14)], seg=9)
        for s in (-1, 1):
            lathe(hole, [(r * 0.16, 0.0), (r * 0.16, 0.17)], at=(s * r * 0.3, 0, 0), seg=5)


def _board_target(cream, red, gold, rope, at, n, r=0.8):
    """A little painted target board tied on with rope."""
    with put(aim(at, n), cream, red, gold, rope):
        lathe(cream, [(r, -0.22), (r, 0.0), (r * 0.94, 0.05)], seg=12)
        lathe(red, [(r * 0.74, -0.1), (r * 0.74, 0.08)], seg=12)
        lathe(cream, [(r * 0.5, -0.1), (r * 0.5, 0.11)], seg=10)
        lathe(red, [(r * 0.26, -0.1), (r * 0.26, 0.145)], seg=8)


def plaza_dummy_slime():
    rng = rng_for("PlazaDummySlime")
    oak = piece("Base", "Wood", OAK)
    post = piece("Post", "Wood", HONEY, collide="Box")
    cloth = piece("Cloth", "Fabric", SKIN_SLIME, variant="WovenLinen")
    dark = piece("Stitches", "Fabric", (58, 46, 44))
    patch = piece("Patches", "Fabric", (206, 176, 124), variant="WovenLinen")
    straw = piece("Straw", "Grass", STRAW)
    rope = piece("Rope", "Fabric", (176, 140, 92))
    pink = piece("Cheeks", "Fabric", PINK)
    cream = piece("White", "SmoothPlastic", WHITE)
    red = piece("Red", "SmoothPlastic", RED)
    shaft = piece("Arrows", "Wood", HONEY)
    iron = piece("Iron", "Metal", IRON)
    _dummy_base(oak, post, rope, iron)
    # a gumdrop of sacking over the post, dripping at the hem, tied in a topknot
    prof = [(1.5, 1.35), (1.86, 1.75), (1.92, 2.3), (1.78, 3.0), (1.46, 3.7), (0.98, 4.3), (0.5, 4.72), (0.28, 4.9)]
    seg = 14
    rings = []
    for j, (r, z) in enumerate([(1.1, 1.5)] + prof):
        ring = []
        for k in range(seg):
            rr, zz = r, z
            if j == 1:
                rr, zz = r * (1.0 if k % 2 else 0.92), z - (0.34 if k % 2 else 0.0)
            elif j == 2:
                rr = r * (1.03 if k % 2 else 0.98)
            ring.append((math.sin(k / seg * TAU) * rr, math.cos(k / seg * TAU) * rr, zz))
        rings.append(ring)
    rings.append([(math.sin(k / seg * TAU) * (0.62 if k % 2 else 0.44), math.cos(k / seg * TAU) * (0.62 if k % 2 else 0.44), 5.4) for k in range(seg)])
    cloth.loft(rings)
    torus(rope, 0.3, 0.1, at=(0, 0, 4.92), seg=10, sides=4)
    torus(rope, 0.3, 0.09, at=(0, 0, 5.06), seg=10, sides=4, rot=(5, 3, 0))
    straw_tuft(straw, (0, 0, 5.34), (0, 0, 1), 0.3, 0.42, 9, rng)
    straw_tuft(straw, (0, 0, 1.5), (0, 0, -1), 0.95, 0.5, 14, rng)
    # its face: a button eye and a crossed-stitch one, cheeks, a stitched smile
    at, n = _skin(prof, -22, 3.62)
    _button(dark, cream, at, n, 0.34)
    at, n = _skin(prof, 22, 3.62)
    with put(aim(at, n), dark):
        for s in (-1, 1):
            with put(T(rot=(0, 0, 45 * s)), dark):
                dark.box((0.66, 0.14, 0.2 + 0.02 * s), at=(0, 0, 0.0))
    for a in (-42, 42):
        at, n = _skin(prof, a, 3.2)
        with put(aim(at, n), pink):
            lathe(pink, [(0.26, -0.1), (0.24, 0.07)], seg=8)
    pts = []
    for k in range(7):
        a = -17 + k * 34 / 6
        at, n = _skin(prof, a, 3.18 - 0.16 * math.cos((k - 3) / 3 * math.pi / 2))
        pts.append(tuple(at + n * 0.03))
    rod(dark, pts, 0.07, 4)
    for k in (1, 3, 5):
        x, y, z = pts[k]
        dark.box((0.07, 0.12, 0.26), at=(x, y + 0.03, z))
    # the target, patches, seams, arrows, a cut spilling straw
    at, n = _skin(prof, 0, 2.2)
    _board_target(cream, red, cream, rope, at + n * 0.12, n, 0.72)
    ring = [(*pol(2.0, k * 22.5), 2.82 - 0.14 * math.cos(k * 22.5 * math.pi / 180)) for k in range(16)]
    hoop(rope, [[(x * k, y * k, z + dz) for x, y, z in ring] for k, dz in ((0.86, 0.0), (0.97, -0.08), (0.97, 0.08))])
    _patch(patch, dark, prof, 62, 2.4, 0.9, 0.8, 8)
    _patch(patch, dark, prof, -70, 2.2, 0.8, 0.9, -10)
    _patch(patch, dark, prof, 160, 3.62, 0.85, 0.7, 5)
    for k in range(7):
        at, n = _skin(prof, 112, 1.9 + k * 0.36)
        with put(aim(at, n), dark):
            dark.box((0.36, 0.07, 0.16), at=(0, 0, 0), rot=(0, 0, 90 - 12 * (k % 2)))
    at, n = _skin(prof, -115, 2.9)
    straw_tuft(straw, at, n, 0.2, 0.45, 6, rng)
    for a, z, t in ((-28, 2.6, -16), (36, 1.95, 14), (150, 2.4, 8)):
        at, n = _skin(prof, a, z)
        m = aim(at, n + Vector((0, 0, 0.18)))
        arrow(shaft, red if a != 36 else cream, m, 1.25)
    return [oak, post, cloth, dark, patch, straw, rope, pink, cream, red, shaft, iron]


def plaza_dummy_mushroom():
    rng = rng_for("PlazaDummyMushroom")
    oak = piece("Base", "Wood", OAK)
    post = piece("Post", "Wood", HONEY, collide="Box")
    vest = piece("Vest", "Fabric", (130, 56, 104))
    skin = piece("Sacking", "Fabric", (226, 206, 170), variant="WovenLinen")
    cap_ = piece("Cap", "Fabric", (164, 98, 70))
    patch = piece("Patches", "Fabric", (206, 150, 100))
    dark = piece("Dark", "Fabric", (70, 44, 38))
    straw = piece("Straw", "Grass", STRAW)
    rope = piece("Rope", "Fabric", (176, 140, 92))
    cream = piece("White", "SmoothPlastic", WHITE)
    red = piece("Red", "SmoothPlastic", RED)
    gold = piece("Gold", "Metal", GOLD, variant="Gold")
    iron = piece("Iron", "Metal", IRON)
    _dummy_base(oak, post, rope, iron)
    # a stuffed waistcoat on a cross-bar, straw hands
    body = [(0.9, 1.2), (1.34, 1.5), (1.5, 2.0), (1.4, 2.6), (1.08, 3.05), (0.8, 3.3)]
    lathe(vest, body, seg=14, spin=TAU / 28)
    straw_tuft(straw, (0, 0, 1.3), (0, 0, -1), 0.75, 0.45, 12, rng)
    beam(oak, (-2.35, 0, 2.86), (2.35, 0, 2.86), 0.26, 0.26)
    for s in (-1, 1):
        lathe(skin, [(0.52, 0.0), (0.46, 0.5), (0.4, 0.95), (0.46, 1.12)], at=(s * 0.8, 0, 2.86), rot=(0, 90 * s, 0), seg=9)
        torus(rope, 0.42, 0.08, at=(s * 1.8, 0, 2.86), rot=(0, 90, 0), seg=8, sides=4)
        straw_tuft(straw, (s * 1.9, 0, 2.86), (s, 0, 0), 0.26, 0.42, 8, rng)
    # shirt front, bow tie, buttons, a watch chain of rope
    with put(T(0, 0, 0), cream, vest):
        a, b, c = (_skin(body, q, z)[0] for q, z in ((-40, 3.18), (40, 3.18), (0, 2.45)))
        o = Vector((0, 0.07, 0.0))
        cream.loft([[tuple(a + o), tuple(Vector((0, 1.12, 3.1))), tuple(b + o), tuple(c + o)], [tuple(q - Vector((0, 0.3, 0))) for q in (a, Vector((0, 1.0, 3.1)), b, c)]])
    for s in (-1, 1):
        red.loft([[(s * 0.1, 0.9 + dy, 3.2 + dz) for dy, dz in ((0, -0.1), (0.2, -0.08), (0.2, 0.08), (0, 0.1))], [(s * 0.52, 0.8 + dy, 3.2 + dz) for dy, dz in ((0, -0.26), (0.2, -0.22), (0.2, 0.22), (0, 0.26))]])
    lathe(red, [(0.14, -0.12), (0.18, 0.02), (0.14, 0.16)], at=(0, 0.98, 3.2), rot=(-90, 0, 0), seg=6)
    for z in (2.62, 2.34):
        at, n = _skin(body, 0, z)
        _button(gold, dark, at, n, 0.11)
    # the head: sacking drawn in with rope, button eyes, huge brows and moustache
    head = [(0.7, 3.2), (0.98, 3.5), (1.04, 3.9), (0.98, 4.4), (0.9, 4.7)]
    lathe(skin, head, seg=12)
    torus(rope, 0.8, 0.1, at=(0, 0, 3.28), seg=12, sides=4)
    for s in (-1, 1):
        at, n = _skin(head, s * 22, 4.06)
        _button(dark, cream, at, n, 0.19)
        p0, n0 = _skin(head, s * 10, 4.26)
        p1, n1 = _skin(head, s * 40, 4.46)
        beam(dark, tuple(p0 + n0 * 0.06), tuple(p1 + n1 * 0.06), 0.2, 0.18)
        # moustache: fat at the middle, curling up at the tips
        pts = spline([(s * 0.04, 1.06, 3.72), (s * 0.42, 1.12, 3.62), (s * 0.86, 0.94, 3.62), (s * 1.2, 0.7, 3.86), (s * 1.12, 0.66, 4.08)], 7)
        dark.tube(pts, [0.14, 0.22, 0.25, 0.23, 0.18, 0.13, 0.1, 0.07], sides=5)
    lathe(skin, [(0.2, -0.1), (0.24, 0.08), (0.14, 0.26)], at=(0, 0.98, 3.92), rot=(-90, 0, 0), seg=7)
    # the cap: a floppy brim, a dented crown with a band, cloth spots
    seg = 16

    def brim(r, z, d):
        return [(math.sin(k / seg * TAU) * r, math.cos(k / seg * TAU) * r, z + d * math.sin(k / seg * TAU * 2 + 0.6)) for k in range(seg)]

    cap_.loft([brim(0.8, 4.5, 0.0), brim(1.86, 4.42, 0.1), brim(1.96, 4.54, 0.12), brim(1.2, 4.7, 0.04), brim(1.14, 5.12, 0.0), brim(1.02, 5.42, 0.05), brim(0.62, 5.6, 0.08)], tip=(0, 0, 5.5))
    crown = [(1.2, 4.7), (1.14, 5.12), (1.02, 5.42), (0.62, 5.6)]
    torus_band(vest, 1.17, 4.86, 0.15, 0.07, 14)
    for a, z in ((0, 5.18), (130, 5.2), (235, 5.22)):
        _patch(patch, dark, crown, a + 30, z, 0.5, 0.42, 12)
    for a, r in ((-35, 1.6), (70, 1.55), (190, 1.6)):
        x, y = pol(r, a)
        lathe(patch, [(0.2, -0.12), (0.18, 0.09)], at=(x, y, 4.66), seg=7)
    # target, patch, arrows, loose straw
    at, n = _skin(body, 0, 1.86)
    _board_target(cream, red, gold, rope, at + n * 0.1, n, 0.58)
    _patch(patch, dark, body, 60, 2.0, 0.7, 0.7, 10)
    _patch(patch, dark, body, 200, 2.2, 0.8, 0.7, -8)
    at, n = _skin(body, -62, 2.1)
    straw_tuft(straw, at, n, 0.16, 0.4, 6, rng)
    for a, z in ((-34, 2.2), (34, 1.5)):
        at, n = _skin(body, a, z)
        arrow(straw, red, aim(at, n + Vector((0, 0, 0.15))), 1.2)
    arrow(straw, red, aim((0.7, 0.5, 5.35), (0.5, 0.6, 0.5)), 1.1)
    return [oak, post, vest, skin, cap_, patch, dark, straw, rope, cream, red, gold, iron]


def plaza_dummy_pirate():
    rng = rng_for("PlazaDummyPirate")
    oak = piece("Base", "Wood", OAK)
    post = piece("Post", "Wood", HONEY, collide="Box")
    coat = piece("Coat", "Fabric", NAVY)
    bone = piece("Sacking", "Fabric", (232, 218, 186), variant="WovenLinen")
    dark = piece("Dark", "Fabric", (44, 38, 44))
    gold = piece("Gold", "Fabric", GOLD)
    straw = piece("Straw", "Grass", STRAW)
    rope = piece("Rope", "Fabric", (176, 140, 92))
    kelp = piece("Beard", "Fabric", (70, 132, 88))
    red = piece("Red", "SmoothPlastic", RED)
    cream = piece("White", "SmoothPlastic", WHITE)
    iron = piece("Iron", "Metal", IRON)
    wood = piece("Sword", "Wood", (206, 160, 100))
    _dummy_base(oak, post, rope, iron)
    # the coat: a stuffed chest, belted, with ragged tails
    chest = [(0.86, 1.95), (0.9, 2.3), (1.08, 2.9), (1.04, 3.3), (0.6, 3.62)]
    lathe(coat, chest, seg=12)
    n = 12
    rings = []
    for r, z in ((0.5, 2.1), (0.94, 2.06)):
        rings.append([(*pol(r, k * 30), z) for k in range(n)])
    rings.append([(*pol(1.3 if k % 2 else 1.12, k * 30), 1.2 - (0.22 if k % 2 else 0.0) + rng.uniform(-0.08, 0.08)) for k in range(n)])
    rings.append([(*pol(0.9, k * 30), 1.3) for k in range(n)])
    hoop(coat, rings)
    straw_tuft(straw, (0, 0, 1.75), (0, 0, -1), 0.55, 0.5, 10, rng)
    torus_band(dark, 0.94, 2.1, 0.16, 0.08, 12)
    with put(T(0, 1.02, 2.1), gold, dark):
        hoop(gold, [[(x, y, z) for x, z in rect(-k, k, -k * 0.8, k * 0.8)] for k, y in ((0.32, -0.1), (0.32, 0.08), (0.18, 0.08), (0.18, -0.1))])
    # sewn ribs and breastbone, gold-edged lapels and shoulder fringes
    for j, z in enumerate((3.14, 2.84, 2.54)):
        for s in (-1, 1):
            pts = [tuple(_skin(chest, s * a, z - 0.05 * (a / 40))[0] + _skin(chest, s * a, z)[1] * 0.04) for a in (4, 20, 34)]
            rod(bone, pts, 0.1 - 0.008 * j, 4)
    a, b = _skin(chest, 0, 3.3), _skin(chest, 0, 2.4)
    beam(bone, tuple(a[0] + a[1] * 0.03), tuple(b[0] + b[1] * 0.03), 0.18, 0.14)
    for s in (-1, 1):
        pts = [tuple(_skin(chest, s * q, z)[0] + _skin(chest, s * q, z)[1] * 0.05) for q, z in ((26, 3.42), (44, 3.0), (42, 2.3))]
        rod(gold, pts, 0.07, 4)
        at = Vector((s * 0.98, 0, 3.46))
        lathe(gold, [(0.46, -0.1), (0.5, 0.0), (0.34, 0.16)], at=tuple(at), seg=8, rot=(0, s * 18, 0))
        for k in range(6):
            x, y = pol(0.44, k * 60 + 30)
            gold.box((0.12, 0.12, 0.3), at=(at.x + x, at.y + y, 3.3 - s * x * 0.3))
    # the cross-bar arms: a hook on one, a wooden cutlass lashed to the other
    beam(oak, (-2.3, 0, 3.2), (2.3, 0, 3.2), 0.26, 0.26)
    for s in (-1, 1):
        lathe(coat, [(0.46, 0.0), (0.44, 0.45), (0.52, 1.0), (0.56, 1.02)], at=(s * 0.8, 0, 3.2), rot=(0, 90 * s, 0), seg=9)
        with put(T(s * 1.76, 0, 3.2, rot=(0, 90, 0)), gold):
            torus_band(gold, 0.53, 0, 0.1, 0.05, 9)
        straw_tuft(straw, (s * 1.84, 0, 3.2), (s, 0, 0), 0.3, 0.36, 8, rng)
    rod(iron, [(2.2, 0, 3.2), (2.5, 0, 3.2), (2.72, 0.05, 3.0), (2.62, 0.1, 2.66), (2.36, 0.12, 2.64), (2.28, 0.12, 2.84)], (0.13, 0.07), 6, 9)
    with put(T(-2.2, 0.16, 3.1, rot=(-8, 14, 0)), wood, rope):
        slab(wood, [(-0.16, -0.2), (0.14, -0.2), (0.2, 0.9), (0.5, 1.9), (0.1, 1.7), (-0.14, 0.9)], -0.08, 0.08)
        beam(wood, (-0.42, 0, -0.2), (0.42, 0, -0.2), 0.2, 0.2)
        beam(wood, (0, 0, -0.9), (0, 0, -0.2), 0.18, 0.18)
        for z in (-0.32, -0.5):
            torus(rope, 0.2, 0.07, at=(0, -0.06, z), seg=7, sides=4, rot=(10, 0, 0))
    # the head: a stuffed skull with a patch, stitched teeth, rope beard, tricorne
    head = [(0.5, 3.5), (0.72, 3.66), (0.84, 4.06), (0.93, 4.42), (0.74, 4.72), (0.4, 4.9)]
    lathe(bone, head, seg=12)
    torus(rope, 0.56, 0.1, at=(0, 0, 3.58), seg=10, sides=4)
    at, nn = _skin(head, -24, 4.34)
    with put(aim(at, nn), dark):
        lathe(dark, [(0.24, -0.1), (0.2, 0.06)], seg=8)
    # (painted glint)
    lathe(cream, [(0.07, -0.1), (0.06, 0.1)], at=tuple(at + Vector((0.04, 0.0, 0.05))), rot=(-84, 0, -24), seg=5)
    at, nn = _skin(head, 24, 4.34)
    with put(aim(at, nn), dark):
        slab_pts = ngon(0.32, 7)
        plate(dark, slab_pts, -0.1, 0.1, 0.04)
    ring = [(*pol(0.93, k * 30), 4.5 + 0.16 * math.sin(math.radians(k * 30 - 20))) for k in range(12)]
    hoop(dark, [[(x * k, y * k, z + dz) for x, y, z in ring] for k, dz in ((0.9, 0.0), (1.03, -0.06), (1.03, 0.06))])
    at, nn = _skin(head, 0, 4.1)
    dark.loft([[tuple(at + Vector((dx, -0.1, dz))) for dx, dz in ((-0.13, -0.12), (0.13, -0.12), (0.0, 0.14))], [tuple(at + Vector((dx, 0.08, dz))) for dx, dz in ((-0.1, -0.1), (0.1, -0.1), (0.0, 0.1))]])
    pts = [tuple(_skin(head, q, 3.84)[0] + _skin(head, q, 3.84)[1] * 0.03) for q in (-34, -17, 0, 17, 34)]
    rod(dark, pts, 0.06, 4)
    for q in (-26, -13, 0, 13, 26):
        at, nn = _skin(head, q, 3.84)
        with put(aim(at, nn), dark):
            dark.box((0.06, 0.28, 0.16), at=(0, 0, 0), rot=(0, 0, 0))
    for k, q in enumerate((-70, -46, -22, 0, 22, 46, 70)):
        x, y = pol(1, q)
        ln = (0.5, 0.75, 0.95, 1.1, 0.9, 0.8, 0.5)[k]
        kelp.tube([(x * 0.6, y * 0.6, 3.72), (x * 0.86, y * 0.86 + 0.06, 3.5), (x * 0.98, y * 0.98 + 0.22, 3.5 - ln * 0.6), (x * 1.0 + 0.08 * (-1) ** k, y * 1.0 + 0.2, 3.5 - ln)], [0.13, 0.16, 0.12, 0.06], sides=5)
    tricorne(coat, gold, T(0, 0, 4.72, s=1.32))
    # a skull-and-bones cockade, the target on a rope, arrows, a patch
    with put(T(0, 1.02, 5.16, rot=(16, 0, 0)), bone):
        slab(bone, [(0.2, 0.16), (0.14, -0.06), (0.1, -0.2), (-0.1, -0.2), (-0.14, -0.06), (-0.2, 0.16), (0.0, 0.28)], -0.3, 0.06)
    _board_target(cream, red, gold, rope, (0, 1.3, 1.55), (0, 1, -0.06), 0.5)
    for s in (-1, 1):
        rod(rope, [(s * 0.25, 1.2, 1.95), (s * 0.5, 1.06, 2.3)], 0.05, 4)
    _patch(bone, dark, chest, 120, 2.8, 0.6, 0.6, 10)
    _patch(bone, dark, chest, -140, 2.7, 0.7, 0.55, -6)
    for q, z in ((-50, 2.75), (62, 2.5)):
        at, nn = _skin(chest, q, z)
        arrow(wood, red, aim(at, nn + Vector((0, 0, 0.15))), 1.2)
    at, nn = _skin(chest, 85, 2.4)
    straw_tuft(straw, at, nn, 0.14, 0.4, 6, rng)
    return [oak, post, coat, bone, dark, gold, straw, rope, kelp, red, cream, iron, wood]


MODELS = {
    "PlazaCentre": plaza_centre,
    "PlazaQuarter": plaza_quarter,
    "PlazaRoadQuarter": plaza_road_quarter,
    "PlazaWalkQuarter": plaza_walk_quarter,
    "PlazaOverlook": plaza_overlook,
    "PlazaBedA": plaza_bed_a,
    "PlazaBedB": plaza_bed_b,
    "PlazaBalustrade": plaza_balustrade,
    "PlazaPier": plaza_pier,
    "PlazaLamp": plaza_lamp,
    "PlazaLampSmall": plaza_lamp_small,
    "PlazaBench": plaza_bench,
    "PlazaSignpost": plaza_signpost,
    "PlazaBannerPole": plaza_banner_pole,
    "PlazaNoticeBoard": plaza_notice_board,
    "PlazaStallFish": plaza_stall_fish,
    "PlazaStallFruit": plaza_stall_fruit,
    "PlazaStallPotion": plaza_stall_potion,
    "PlazaBarrels": plaza_barrels,
    "PlazaCrates": plaza_crates,
    "PlazaSacks": plaza_sacks,
    "PlazaHandCart": plaza_hand_cart,
    "PlazaHayCart": plaza_hay_cart,
    "PlazaHedge": plaza_hedge,
    "PlazaPlanter": plaza_planter,
    "PlazaTelescope": plaza_telescope,
    "PlazaPennant": plaza_pennant,
    "PlazaLaundry1": plaza_laundry_1,
    "PlazaLaundry2": plaza_laundry_2,
    "PlazaLaundry3": plaza_laundry_3,
    "PlazaWell": plaza_well,
    "PlazaYard": plaza_yard,
    "PlazaDummySlime": plaza_dummy_slime,
    "PlazaDummyMushroom": plaza_dummy_mushroom,
    "PlazaDummyPirate": plaza_dummy_pirate,
}


def _box(x, y, z0, z1, sx, sy, yaw=0.0):
    """A collider standing from z0 to z1."""
    return dict(at=(round(x, 3), round(y, 3), round((z0 + z1) / 2, 3)), size=(sx, sy, round(z1 - z0, 3)), yaw=yaw)


def _bed_boxes():
    out = []
    for k in range(8):
        a = -34.5 + 69 * (k + 0.5) / 8
        out.append(_box(*pol(32, a), 0, 2.8, 4.96, 7.0, -a))
    for s in (-1, 1):  # the taller end piers
        for r in (29.34, 34.66):
            a = s * (34.5 - math.degrees(0.86 / r))
            out.append(_box(*pol(r, a), 0, 4.7, 1.68, 1.68, -a))
    return out


def _post_boxes(r, foot, half, top):
    return [_box(0, 0, 0, foot, r * 2, r * 2), _box(0, 0, foot, top, half * 2, half * 2)]


def _stall_boxes():
    out = [_box(0, 0.95, 0, 2.8, 7.5, 2.2)]
    for s in (-1, 1):
        out += [_box(s * 3.85, 1.9, 0, 7, 0.5, 0.5), _box(s * 3.85, -2.2, 0, 8, 0.5, 0.5)]
    return out


COLLIDERS = {
    "PlazaBedA": _bed_boxes(),
    "PlazaBedB": _bed_boxes(),
    "PlazaBalustrade": [_box(0.05, 0, 0, 3.3, 8.1, 1.4), _box(-3.12, 0, 0, 3.4, 1.8, 1.6)],
    "PlazaPier": [_box(0, 0, 0, 3.9, 2.0, 2.0)],
    "PlazaLamp": _post_boxes(0.9, 1.6, 0.35, 9.2),
    "PlazaLampSmall": _post_boxes(0.75, 1.3, 0.3, 8.0),
    "PlazaBannerPole": _post_boxes(0.9, 1.6, 0.35, 13.0),
    "PlazaBench": [_box(0, 0.25, 0, 1.8, 5.9, 1.7), _box(0, -0.95, 0, 3.6, 5.9, 0.6)],
    "PlazaSignpost": [_box(0, 0, 0, 8.8, 0.9, 0.9)],
    "PlazaNoticeBoard": [_box(0, 0, 1.7, 7.5, 6.0, 0.6), _box(2.7, 0, 0, 7.5, 1.0, 1.0), _box(-2.7, 0, 0, 7.5, 1.0, 1.0)],
    "PlazaStallFish": _stall_boxes() + [_box(2.7, 2.6, 0, 1.8, 1.2, 1.2), _box(-2.6, 2.6, 0, 0.9, 1.0, 1.0)],
    "PlazaStallFruit": _stall_boxes() + [_box(-2.65, -1.3, 0, 2.7, 1.9, 1.7), _box(2.9, 2.6, 0, 1.0, 1.9, 1.2), _box(-2.7, 2.6, 0, 1.0, 1.4, 1.4)],
    "PlazaStallPotion": _stall_boxes() + [_box(0, -2.0, 3.4, 6.4, 7.3, 0.9), _box(-3.2, 2.6, 0, 1.7, 1.2, 1.2)],
    "PlazaBarrels": [_box(-0.1, -0.6, 0, 2.8, 4.6, 2.2), _box(-0.2, 1.35, 0, 2.0, 1.8, 1.8), _box(1.9, 1.55, 0, 2.0, 1.9, 2.4, 14)],
    "PlazaCrates": [_box(-1.0, 0, 0, 2.4, 2.5, 2.5, 6), _box(1.7, -0.2, 0, 2.1, 2.2, 2.2, -9), _box(-0.55, -0.1, 2.4, 4.2, 1.9, 1.9, -14), _box(1.5, 2.05, 0, 1.2, 2.0, 1.5, 16)],
    "PlazaSacks": [_box(0, 0, 0, 0.5, 4.4, 3.0), _box(-0.4, -0.65, 0.4, 2.3, 3.4, 1.6), _box(0.1, 0.9, 0.4, 1.5, 4.2, 1.4)],
    "PlazaHandCart": [_box(0.1, 0, 0, 3.1, 4.6, 3.5), _box(-3.0, 1.0, 1.8, 2.2, 2.4, 0.3), _box(-3.0, -1.0, 1.8, 2.2, 2.4, 0.3)],
    "PlazaHayCart": [_box(0, -0.1, 0, 4.6, 4.2, 6.0)],
    "PlazaHedge": [_box(0, 0, 0, 3.1, 7.9, 2.2)],
    "PlazaPlanter": [_box(0, 0, 0, 1.4, 6.6, 2.75, 45 * k) for k in range(4)],
    "PlazaTelescope": [_box(0, 0, 0, 4.6, 1.5, 1.5)],
    "PlazaWell": [_box(0, 0, 0, 2.85, 4.9, 2.05, 45 * k) for k in range(4)] + [_box(s * 2.0, 0, 2.8, 7, 0.6, 0.6) for s in (-1, 1)],
    "PlazaYard": [
        _box(-13.4, 0, 0, 4.1, 0.8, 21.6),
        _box(13.4, 0, 0, 4.1, 0.8, 21.6),
        _box(0, -10.55, 0, 4.1, 26.4, 0.8),
        _box(-9.6, 10.55, 0, 4.1, 7.6, 0.8),
        _box(9.6, 10.55, 0, 4.1, 7.6, 0.8),
        _box(-5.35, 10.6, 0, 7.6, 1.2, 1.2),
        _box(5.35, 10.6, 0, 7.6, 1.2, 1.2),
        _box(12.1, 3.6, 0, 3.5, 1.5, 5.8),
        _box(-12.1, 3.6, 0, 3.5, 1.5, 5.8),
        _box(-6.3, -8.6, 0, 4.2, 3.4, 1.4, 6),
        _box(6.3, -8.6, 0, 4.2, 3.4, 1.4, -6),
        _box(0.05, -9.05, 0, 1.3, 4.4, 1.3),
        _box(0.05, -9.1, 1.2, 2.4, 2.1, 1.2, 8),
        _box(10.6, -8.6, 0, 1.35, 2.2, 1.3, -24),
        _box(-10.7, -8.6, 0, 1.35, 2.2, 1.3, 18),
        _box(-9.6, 7.0, 0, 5.4, 1.1, 1.1),
        _box(10.2, 7.4, 0, 2.5, 1.8, 1.8),
        _box(6.6, 8.6, 0, 1.55, 3.6, 1.2),
    ]
    + [_box(sx * 12.4, sy * 9.5, 0, 8.9, 0.5, 0.5) for sx in (-1, 1) for sy in (-1, 1)],
}

POINTS = {
    "PlazaCentre": {"Spawn": (0.0, 0.0, 0.75)},
    # where bunting is tied
    "PlazaLamp": {"Line": (0.0, 0.0, 11.9)},
    "PlazaLampSmall": {"Line": (0.0, 0.0, 8.6)},
    # first dungeon's dummy on the left as you walk in
    "PlazaYard": {"Dummy1": (8.0, -2.0, 0.2), "Dummy2": (0.0, -2.0, 0.2), "Dummy3": (-8.0, -2.0, 0.2), "Gate": (0.0, 10.6, 0.25)},
    "PlazaWell": {"Water": (0.0, 0.0, 2.56)},
    "PlazaPlanter": {"Tree": (0.0, 0.0, 1.5)},
}
