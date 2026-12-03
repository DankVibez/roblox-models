"""The tutorial level: a training meadow inside the game-in-the-game.

  TutorialGround   the whole clearing in field coordinates (Blender +Y = Roblox -Z, so the entrance is
                   at -Y): a flat disc (top z = 0 within 0.04), the path, the practice ring round
                   (0, 6), and a raised mossy rim from r 41 to 46 with a 14 wide gap at -Y.
  TutorialFence    10.4 long, origin at its centre: a lantern post at its -X end and a plain post in
                   the middle; lanterns on the +Y side. The rails run on to +X, where the next fence's
                   post takes them. TutorialPost is that lantern post alone, for the +X end of a run.
  TutorialGate     the entrance arch. Blank panels 8 x 2.2 centred at z 8.6 on both faces (POINTS).
  TutorialSign     a notice board; blank panel 5 x 2.4 facing +Y (POINTS).
  The rest are props on their own origins, fronts along +Y.

COLLIDERS are boxes in Blender axes; pieces with them don't collide themselves.
"""

import math

from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

from dungeon_crypt import T, cbox, hoop, lathe, ngon, plate, put, ribbon, slab, torus
from dungeon_hollow import blade, facing, frame, lerp, moss_pad, rock, spline
from hub_nature import (
    BARK, BARK_DARK, CREAM, GLOW, GOLD, IRON, LEAF, LEAF_LIGHT, LIMESTONE, NAVY, OAK, PINK, ROCK, ROCK_DARK, STONE, STRAW, TEAL, TERRACOTTA, VIOLET, WHITE, YELLOW,
    bloom, bracket, crag, gable, lathe_at, mini_pine, mini_round, puff, round_arch, spread, sprig, stem, tuft,
)
from lowpoly import Piece, euler, rng_for

TAU = math.tau

TURF = (108, 166, 72)
TURF_DARK = (92, 148, 64)
TURF_LIGHT = (130, 184, 82)
PATH = (182, 146, 104)
PATH_EDGE = (148, 114, 78)
MOSS = (116, 156, 72)
SLIME = (118, 206, 112)
INK = (52, 46, 58)
BOARD = (206, 162, 104)
SACK = (206, 176, 124)


class Sheet(Piece):
    """Flat ground: an open sheet whose faces all face up."""

    def build(self):
        obj = super().build()
        for poly in obj.data.polygons:
            if poly.normal.z < 0:
                poly.flip()
        obj.data.update()
        return obj

    def tri(self, *pts):
        self.bm.faces.new([self.bm.verts.new(p) for p in pts])


# =============================================================================== shape helpers


def wood_sword(blade_, grip, m, length=3.4):
    """A practice sword: frame m stands on the pommel with local +Z toward the point."""
    with put(m, blade_, grip):
        lathe(grip, [(0.16, 0.0), (0.2, 0.12), (0.12, 0.26)], seg=6)
        lathe(grip, [(0.12, 0.2), (0.135, 0.5), (0.12, 0.8)], seg=6)
        cbox(blade_, (1.05, 0.26, 0.24), at=(0, 0, 0.88), c=0.06)
        slab(blade_, [(-0.2, 0.9), (0.2, 0.9), (0.26, 1.6), (0.24, length - 0.45), (0.0, length), (-0.24, length - 0.45), (-0.26, 1.6)], -0.09, 0.09, c=0.04)


def slime_face(ink, m, w=1.0, mouth=0.0):
    """Eyes and a smile on a +Y surface (about 1 wide); m's origin sits on the surface. `mouth` brings
    the smile forward, on a belly that bulges."""
    with put(m @ Matrix.Scale(w, 4), ink):
        for s in (-1, 1):
            slab(ink, ngon(0.12, 7, s * 0.3, 0.12, math.pi / 2, sz=1.45), -0.22, 0.04)
        line = [(-0.22, -0.06), (-0.1, -0.22), (0.1, -0.22), (0.22, -0.06), (0.15, -0.01), (0.07, -0.11), (-0.07, -0.11), (-0.15, -0.01)]
        slab(ink, line, -0.2, 0.05 + mouth)


def slime_head(body, ink, shine, at, r, rng, yaw=0.0, both=False):
    """A jolly slime: a dome with a wobbly hem, a face to the front (+Y), and a highlight."""
    seg = 12
    with put(T(*at, rot=(0, 0, yaw)), body, ink, shine):
        rings = []
        for k, z in ((0.82, -0.02), (1.06, 0.1), (1.0, 0.45), (0.8, 0.86), (0.42, 1.16)):
            rings.append([(math.cos(j / seg * TAU) * r * k * (1 + (0.07 * math.cos(j * 2.6) if z < 0.4 else 0)), math.sin(j / seg * TAU) * r * k * (1 + (0.07 * math.cos(j * 2.6) if z < 0.4 else 0)), z * r) for j in range(seg)])
        body.loft(rings, tip=(0, 0, 1.3 * r))
        for turn in (0, 180) if both else (0,):
            with put(T(rot=(0, 0, turn)), ink, shine):
                slime_face(ink, facing((0, r * 0.9, r * 0.56), (0, 1, 0.32)), r * 0.95, mouth=0.1)
                shine.ball(0.17 * r, at=(-0.5 * r, 0.42 * r, 0.86 * r), squash=(1.3, 0.7, 0.8), subdiv=1, rot=(40, 0, 30))


def lantern(iron, glow, at, s=1.0, hang=0.4):
    """A hanging lantern: `at` is its hook."""
    with put(T(*at, s=s), iron, glow):
        iron.tube([(0, 0, 0.05), (0, 0, -hang)], [0.045, 0.045], sides=4)
        lathe(iron, [(0.34, -hang - 0.32), (0.36, -hang - 0.24), (0.14, -hang - 0.02)], seg=6, tip=-hang + 0.1)
        lathe(iron, [(0.3, -hang - 1.12), (0.33, -hang - 1.02), (0.33, -hang - 0.94)], seg=6)
        for k in range(6):
            a = (k + 0.0) / 6 * TAU
            iron.tube([(math.cos(a) * 0.28, math.sin(a) * 0.28, -hang - 0.98), (math.cos(a) * 0.28, math.sin(a) * 0.28, -hang - 0.28)], [0.045, 0.045], sides=3)
        lathe(glow, [(0.18, -hang - 0.95), (0.23, -hang - 0.72), (0.19, -hang - 0.3)], seg=6)


def bunting(rope, flags, a, b, sag, n, size=0.62, steps=6, plane=(0, 1, 0)):
    """A rope swag from a to b with little pennants hung along it, the pieces of `flags` taking turns."""
    a, b = Vector(a), Vector(b)

    def at(t):
        p = a.lerp(b, t)
        p.z -= sag * 4 * t * (1 - t)
        return p

    rope.tube([tuple(at(i / steps)) for i in range(steps + 1)], [0.07] * (steps + 1), sides=4)
    d = (b - a).normalized()
    out = Vector(plane)
    for i in range(n):
        p = at((i + 0.5) / n) - Vector((0, 0, 0.05))  # (its top edge inside the rope)
        piece = flags[i % len(flags)]
        w = size / 2
        top = [p - d * w + out * 0.05, p + d * w + out * 0.05, p + d * w - out * 0.05, p - d * w - out * 0.05]
        low = [q + Vector((0, 0, -size * 0.5)) + d * (0.45 * w if k in (0, 3) else -0.45 * w) + out * 0.03 for k, q in enumerate(top)]
        piece.loft([[tuple(q + Vector((0, 0, 0.03))) for q in top], [tuple(q) for q in low]], tip=tuple(p + Vector((0, 0, -size * 1.15)) + out * 0.02))


def slat(piece, size, at, rng, rot=(0, 0, 0), tilt=1.5, c=0.05):
    """A plank that isn't quite straight."""
    cbox(piece, size, at=at, rot=(rot[0] + rng.uniform(-tilt, tilt) * 0.3, rot[1] + rng.uniform(-tilt, tilt), rot[2] + rng.uniform(-tilt, tilt) * 0.3), c=c)


def rope_wrap(rope, at, r, z0, z1, turns=3, axis=(0, 0, 1), sides=4):
    """Rope wound round a post."""
    for k in range(turns):
        z = lerp(z0, z1, k / max(1, turns - 1))
        torus(rope, r, 0.09, at=(at[0], at[1], z), seg=8, sides=sides)


def flower_clump(green, petals, eyes, at, n, rng, r=0.6, h=(0.4, 0.8), size=0.24, cheap=False):
    """A few flowers growing at a spot, the pieces of `petals` taking turns."""
    for i, (dx, dy) in enumerate(spread(rng, n, r, size * 1.6)):
        hh = rng.uniform(*h)
        top = (at[0] + dx * 1.15, at[1] + dy * 1.15, at[2] + hh)
        if cheap:
            green.tube([(at[0] + dx, at[1] + dy, at[2] - 0.2), top], [0.07, 0.05], sides=3)
        else:
            stem(green, (at[0] + dx, at[1] + dy, at[2]), top, r=0.05, rng=rng)
        bloom(petals[i % len(petals)], eyes, top, (dx * 0.5, dy * 0.5, 1), size * rng.uniform(0.85, 1.15), rng, petals=5, cup=0.25, notch=0.7)


# =============================================================================== the ground

PATH_LINE = [(0.0, -46.5), (0.5, -39), (-1.5, -30), (1.4, -21), (-0.8, -12), (0.0, -4.0), (0.0, 0.5)]
RING_AT, RING_R = (0.0, 6.0), 9.0
RIM_GAP = math.asin(7.0 / 42.0)


def _inside(poly, x, y):
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def _path_edges(rng, k=1.0):
    """The path's left and right edges, wavering a little, `k` times its width."""
    mid = [Vector(p) for p in spline([(x, y, 0) for x, y in PATH_LINE], 26)]
    left, right = [], []
    for i, p in enumerate(mid):
        d = (mid[min(i + 1, len(mid) - 1)] - mid[max(i - 1, 0)]).normalized()
        n = Vector((-d.y, d.x, 0))
        w = (2.7 + 0.28 * math.sin(i * 1.7)) * k
        left.append(tuple((p + n * (w + rng.uniform(-0.22, 0.22)))[:2]))
        right.append(tuple((p - n * (w + rng.uniform(-0.22, 0.22)))[:2]))
    return left, right, mid


def ground():
    rng = rng_for("TutorialGround")
    base = Sheet("Grass", "Grass", TURF, collide="None")
    dark = Sheet("GrassDark", "Grass", TURF_DARK, collide="None")
    light = Sheet("GrassLight", "Grass", TURF_LIGHT, collide="None")
    dirt = Sheet("Path", "Ground", PATH, collide="None")
    dirt2 = Sheet("PathEdge", "Ground", PATH_EDGE, collide="None")

    left, right, mid = _path_edges(rng)
    l2, r2, _ = _path_edges(rng, 0.62)
    path_poly = left + right[::-1]
    worn_poly = l2 + r2[::-1]
    R = 41.3
    outer = [(math.cos(k / 72 * TAU) * R, math.sin(k / 72 * TAU) * R) for k in range(72)]
    ring = [(RING_AT[0] + math.cos(k / 40 * TAU) * RING_R, RING_AT[1] + math.sin(k / 40 * TAU) * RING_R) for k in range(40)]
    scuff = [(RING_AT[0] + math.cos(k / 14 * TAU) * 2.5 * rng.uniform(0.8, 1.2), RING_AT[1] + math.sin(k / 14 * TAU) * 2.1 * rng.uniform(0.8, 1.2)) for k in range(14)]
    blobs = []
    for i, (x, y, r, tone) in enumerate((
        (-16, 22, 8.0, 1), (17, 25, 7.0, 2), (27, 8, 7.5, 1), (-28, 4, 7.0, 2), (-20, -13, 6.0, 1), (17, -8, 6.0, 2), (28, -14, 6.5, 1), (12, -27, 6.0, 1), (-13, -30, 6.5, 2),
        (-31, -17, 5.5, 1), (1, 33, 7.0, 2), (-32, 20, 5.0, 1), (33, 23, 4.5, 2), (19, 11, 3.6, 2), (-15, 4, 3.4, 1), (23, -27, 4.6, 2), (-6, 22, 3.4, 2), (10, 19, 3.2, 1), (-7, -20, 2.6, 2), (8, -14, 2.4, 1),
    )):
        n = 11
        blobs.append(([(x + math.cos(k / n * TAU) * r * rng.uniform(0.72, 1.15), y + math.sin(k / n * TAU) * r * 0.8 * rng.uniform(0.72, 1.15)) for k in range(n)], tone))
    verts, edges = [], []

    def line(pts, closed=True):
        i0 = len(verts)
        verts.extend(Vector(p) for p in pts)
        edges.extend((i0 + k, i0 + k + 1) for k in range(len(pts) - 1))
        if closed:
            edges.append((i0 + len(pts) - 1, i0))

    line(outer)
    clip = lambda pts: [p for p in pts if math.hypot(*p) < R - 0.35]  # noqa: E731
    # the path runs out over the edge through the gap
    for side in (left, right, l2, r2):
        pts = clip(side)
        a, b = side[len(side) - len(pts) - 1], pts[0]
        for k in range(21):  # where it crosses the edge
            q = (lerp(b[0], a[0], k / 20), lerp(b[1], a[1], k / 20))
            if math.hypot(*q) >= R:
                break
        s = R / math.hypot(*q)
        line([(q[0] * s, q[1] * s)] + pts, closed=False)
    line(ring)
    line(scuff)
    for k in range(-3, 4):
        x = k * 2.25
        h = math.sqrt(RING_R ** 2 - x * x)
        line([(x, RING_AT[1] - h), (x, RING_AT[1] + h)], closed=False)
    for pts, _ in blobs:
        line(pts)
    lines = [left, right, l2, r2, ring + ring[:1], scuff + scuff[:1]] + [p + p[:1] for p, _ in blobs]

    def far(q):
        for pts in lines:
            for a, b in zip(pts, pts[1:]):
                ax, ay, bx, by = *a, *b
                t = max(0.0, min(1.0, ((q[0] - ax) * (bx - ax) + (q[1] - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2 + 1e-9)))
                if math.hypot(q[0] - lerp(ax, bx, t), q[1] - lerp(ay, by, t)) < 1.0:
                    return False
        return True

    for i in range(-7, 8):
        for j in range(-7, 8):
            q = (i * 5.6 + rng.uniform(-1.6, 1.6), j * 5.6 + rng.uniform(-1.6, 1.6))
            if math.hypot(*q) < R - 2 and far(q):
                verts.append(Vector(q))
    vs, _, faces, *_ = delaunay_2d_cdt(verts, edges, [], 0, 1e-4)
    heights = []
    for v in vs:
        r = math.hypot(v.x - RING_AT[0], v.y - RING_AT[1])
        if r < RING_R - 0.2:
            heights.append(0.0 if r > 3.2 else -0.03)
        elif _inside(worn_poly, v.x, v.y):
            heights.append(-0.04)
        else:
            heights.append(rng.uniform(-0.02, 0.035) if math.hypot(v.x, v.y) < R - 1 else 0.0)
    for f in faces:
        c = sum((vs[i] for i in f), Vector((0, 0))) / len(f)
        if c.length > R:
            continue
        r = math.hypot(c.x - RING_AT[0], c.y - RING_AT[1])
        if r < RING_R:
            piece = dirt if _inside(scuff, c.x, c.y) else (light if int((c.x + 90) // 2.25) % 2 else base)
        elif _inside(worn_poly, c.x, c.y):
            piece = dirt
        elif _inside(path_poly, c.x, c.y):
            piece = dirt2
        else:
            piece = base
            for pts, tone in blobs:
                if _inside(pts, c.x, c.y):
                    piece = dark if tone == 1 else light
        piece.tri(*[(vs[i].x, vs[i].y, heights[i]) for i in f])

    # ---- things that stand on it
    stone = Piece("Stones", "Slate", (172, 164, 154), collide="None")
    stone2 = Piece("StonesDark", "Slate", ROCK_DARK, collide="None")
    white = Piece("White", "SmoothPlastic", WHITE, collide="None")
    red = Piece("PaintRed", "SmoothPlastic", (214, 84, 72), collide="None")
    tufts = Piece("Tufts", LEAF, (126, 182, 78), collide="None")
    bank = Piece("Bank", LEAF, (98, 152, 66), collide="None")
    moss = Piece("Moss", LEAF, (140, 186, 86), collide="None")
    earth = Piece("Earth", "Ground", (124, 92, 66), collide="None")
    roots_ = Piece("Roots", "Wood", BARK, collide="None")
    pink = Piece("PetalsPink", "SmoothPlastic", PINK, collide="None")
    gold = Piece("PetalsYellow", "SmoothPlastic", YELLOW, collide="None")
    petal = white  # (the same paint)
    # stepping stones down the middle of the path, worn flat
    for i in range(2, 25):
        p = mid[i]
        for k in range(1 + (i % 2)):
            x = p.x + (rng.uniform(-0.5, 0.5) if i % 2 == 0 else (-0.95, 0.95)[k] + rng.uniform(-0.2, 0.2))
            y = p.y + rng.uniform(-0.35, 0.35)
            r = rng.uniform(0.55, 0.85)
            n = 6 + (i + k) % 2
            ph = rng.uniform(0, TAU)
            turn = rng.uniform(-0.5, 0.5)
            pts = []
            for j in range(n):
                aa = ph + (j + rng.uniform(-0.28, 0.28)) / n * TAU
                q = r * rng.uniform(0.8, 1.15)
                px, py = math.cos(aa) * q * 1.12, math.sin(aa) * q * 0.82
                pts.append((x + px * math.cos(turn) - py * math.sin(turn), y + px * math.sin(turn) + py * math.cos(turn)))
            if math.hypot(x, y) < 40.5:
                plate(stone if (i + k) % 3 else stone2, pts, -0.15, 0.06 + 0.02 * (i % 2))
    # kerb stones and grass along the path's edges
    for side, s in ((left, 1), (right, -1)):
        for i in range(1, 25):
            x, y = side[i]
            if math.hypot(x, y) > 40.6 or y > -3.2:
                continue
            o = Vector((x - mid[i].x, y - mid[i].y, 0)).normalized()
            if (i + (s > 0)) % 2 == 0:
                z = rng.uniform(0.35, 0.6)
                rock(stone if i % 4 else stone2, (x + o.x * 0.1, y + o.y * 0.1, z * 0.22), (rng.uniform(0.6, 1.0), rng.uniform(0.5, 0.8), z), rng, n=9, rot=(0, 0, rng.uniform(0, 180)))
            if (i + (s > 0)) % 3 != 1:
                tuft(tufts, (x + o.x * 0.45 + rng.uniform(-0.2, 0.2), y + o.y * 0.45 + rng.uniform(-0.4, 0.4), 0), rng, count=3, h=(0.5, 0.9), w=0.14, spread_r=0.3)
    # the ring of painted stones, red and white by turns, open where the path comes in
    for k in range(32):
        a = (k + 0.5) / 32 * TAU
        if abs(math.sin((a + math.pi / 2) / 2)) < 0.2:
            continue
        x, y = RING_AT[0] + math.cos(a) * (RING_R + 0.15), RING_AT[1] + math.sin(a) * (RING_R + 0.15)
        with put(T(x, y, 0, rot=(0, 0, math.degrees(a) + rng.uniform(-8, 8))), white, red):
            p = white if k % 2 else red
            hh = rng.uniform(0.38, 0.52)
            w = rng.uniform(0.62, 0.72)
            p.loft([[(math.cos(j / 5 * TAU) * 0.44 * q, math.sin(j / 5 * TAU) * w * q, z) for j in range(5)] for q, z in ((1.0, -0.12), (1.05, hh * 0.5), (0.7, hh))])
    # the rim: a grassy bank with bare earth on its inside, broken by the entrance
    n = 46
    a0, a1 = -math.pi / 2 + RIM_GAP + 0.02, math.pi * 1.5 - RIM_GAP - 0.02
    inner, top = [], []
    bank_rings, earth_rings = [], []
    for k in range(n + 1):
        t = k / n
        a = lerp(a0, a1, t)
        c, s = math.cos(a), math.sin(a)
        e = min(1.0, min(t, 1 - t) * n / 2.2)
        h = (1.0 + 0.28 * math.sin(a * 5.0) + 0.16 * math.sin(a * 11.0 + 1) + rng.uniform(-0.08, 0.08)) * (0.6 + 0.4 * e)
        wob = 0.25 * math.sin(a * 7) + rng.uniform(-0.1, 0.1)
        sec = ((41.5 + wob, h * 0.6 + 0.06), (42.2 + wob, h + 0.08), (43.5 + wob * 0.5, h + 0.18), (44.7, h * 0.7), (46.2, -0.7), (43.0, -0.9))
        bank_rings.append([(c * r, s * r, z) for r, z in sec])
        sec = ((40.95 + wob * 0.6, -0.5), (41.1 + wob * 0.7, 0.06), (41.72 + wob, h * 0.62 + 0.12), (42.6, h * 0.4), (42.8, -0.6))
        e2 = 0.02 if k == 0 else (-0.02 if k == n else 0.0)  # (its ends tuck inside the bank's)
        c, s = math.cos(a + e2), math.sin(a + e2)
        earth_rings.append([(c * r, s * r, z) for r, z in sec])
        top.append((a, h, wob))
    bank.loft(bank_rings)
    earth.loft(earth_rings)
    # moss over the lip, hanging down the bare earth
    for k in range(1, n - 2, 2):
        a, h, wob = top[k]
        w = rng.uniform(1.0, 1.7)
        r = 41.95 + wob
        moss_pad(moss, (math.cos(a) * r, math.sin(a) * r, h * 0.72 + 0.04), w * 1.1, w * 1.6, 0.26, rng, seg=6, sink=0.3, axis=(-math.cos(a) * 0.9, -math.sin(a) * 0.9, 1))
    # roots coming out of the bank and back into the ground
    for a in (0.35, 0.95, 1.75, 2.3, 3.0, 3.75, 4.2, 5.25):
        c, s = math.cos(a), math.sin(a)
        tx, ty = -s, c
        f = 1 if rng.random() < 0.5 else -1
        pts = [(c * 42.7 + tx * 0.6 * f, s * 42.7 + ty * 0.6 * f, 0.9), (c * 41.5 + tx * 0.3 * f, s * 41.5 + ty * 0.3 * f, 1.0), (c * 40.6 - tx * 0.6 * f, s * 40.6 - ty * 0.6 * f, 0.42), (c * 39.9 - tx * 1.9 * f, s * 39.9 - ty * 1.9 * f, 0.14)]
        q = spline(pts, 5)
        roots_.tube(q, [0.42, 0.4, 0.36, 0.3, 0.24, 0.17], sides=4, tip=(c * 39.6 - tx * 2.8 * f, s * 39.6 - ty * 2.8 * f, -0.2))
    # rocks along the rim, biggest at the gate
    for a, r, s in ((-math.pi / 2 + RIM_GAP + 0.01, 42.5, 2.5), (-math.pi / 2 - RIM_GAP - 0.01, 42.5, 2.3), (-1.05, 42.0, 1.4), (0.1, 41.9, 1.7), (0.6, 42.4, 1.3), (1.25, 42.0, 1.9), (2.0, 42.2, 1.3), (2.7, 41.9, 1.6), (3.4, 42.3, 1.3), (4.0, 41.9, 1.5), (4.6 - 0.35, 42.3, 1.2)):
        crag(stone2 if s < 1.45 else stone, (math.cos(a) * r, math.sin(a) * r, -0.1), (s * 1.25, s, s * 0.82), rng, n=6)
    # flowers and grass on the bank and in little drifts over the meadow
    for i in range(20):
        a = lerp(a0 + 0.1, a1 - 0.1, (i + rng.uniform(0.1, 0.9)) / 20)
        r = rng.uniform(42.9, 44.0)
        flower_clump(tufts, [(pink, petal, gold)[i % 3]], None, (math.cos(a) * r, math.sin(a) * r, 0.9 + 0.2 * math.sin(a * 5)), 2, rng, r=0.45, h=(0.45, 0.7), size=0.32, cheap=True)
    for i, (x, y) in enumerate(((-12, -4), (-18, 14), (14, 3), (20, 18), (-25, -8), (9, -22), (-10, -24), (25, -4), (4, 25), (-9, 27), (30, -20), (-30, 10))):
        flower_clump(tufts, [(petal, gold, pink)[i % 3]], None, (x, y, 0), 3, rng, r=1.0, h=(0.4, 0.7), size=0.32, cheap=True)
        tuft(tufts, (x + 0.6, y - 0.4, 0), rng, count=3, h=(0.4, 0.7), w=0.11, spread_r=0.5)
    return [base, dark, light, dirt, dirt2, stone, stone2, white, red, tufts, bank, moss, earth, roots_, pink, gold]


# =============================================================================== fence, gate, sign


def _fence_post(post, band, cap_, rope, iron, glow, x, rng):
    """A carved post with a slime-drop cap and a lantern on its inside (+Y)."""
    with put(T(x, 0, 0, rot=(0, 0, rng.uniform(-3, 3))), post, band, cap_, rope, iron, glow):
        post.loft([ngon3(0.5, 8, z, k) for z, k in ((-0.6, 1.1), (0.5, 1.02), (0.7, 0.88), (2.9, 0.84), (3.05, 1.02), (3.5, 1.02), (3.65, 0.8), (4.05, 0.76))])
        band.loft([ngon3(0.52, 8, z, k) for z, k in ((3.12, 1.04), (3.2, 1.1), (3.35, 1.1), (3.43, 1.04))])
        lathe(cap_, [(0.3, 3.95), (0.52, 4.15), (0.5, 4.45), (0.26, 4.85)], seg=8, tip=5.15)
        rope_wrap(rope, (0, 0), 0.46, 1.95, 2.25, turns=3)
        iron.tube([(0, 0.3, 3.7), (0, 0.72, 3.95), (0, 1.05, 3.8)], [0.08, 0.07, 0.06], sides=4)
        lantern(iron, glow, (0, 1.0, 3.84), s=0.82, hang=0.15)


def ngon3(r, n, z, k=1.0, ph=None, x=0.0):
    ph = TAU / (2 * n) if ph is None else ph
    return [(x + math.cos(ph + j / n * TAU) * r * k, math.sin(ph + j / n * TAU) * r * k, z) for j in range(n)]


def _fence_pieces():
    return (
        Piece("Posts", "Wood", (126, 90, 58), collide="None"),
        Piece("Bands", "Wood", TEAL, collide="None"),
        Piece("Caps", "SmoothPlastic", SLIME, collide="None"),
        Piece("Rope", "Fabric", (222, 196, 144), collide="None"),
        Piece("Iron", "Metal", IRON, collide="None", variant="BlackSteel"),
        Piece("Lantern", "Neon", GLOW, collide="None"),
    )


def fence():
    rng = rng_for("TutorialFence")
    post, band, cap_, rope, iron, glow = _fence_pieces()
    rail = Piece("Rails", "Wood", (162, 122, 80), collide="None")
    nails = Piece("Pennants", "Fabric", (214, 84, 72), collide="None")
    yellow = Piece("PennantsGold", "Fabric", YELLOW, collide="None")
    _fence_post(post, band, cap_, rope, iron, glow, -5.2, rng)
    # the middle post, plain, with a whittled point
    post.loft([ngon3(0.42, 6, z, k) for z, k in ((-0.6, 1.1), (3.0, 0.92))], tip=(0.04, 0, 3.65))
    rope_wrap(rope, (0, 0), 0.42, 2.5, 2.68, turns=2)
    # split-log rails: two pieces each side, lapped at the middle post
    for x0, x1, z0, z1, y in ((-5.35, 0.5, 1.18, 1.3, 0.12), (-0.5, 5.35, 1.36, 1.2, -0.1), (-5.35, 0.5, 2.5, 2.36, 0.1), (-0.5, 5.35, 2.32, 2.5, -0.12)):
        mx = (x0 + x1) / 2
        j = rng.uniform(-0.07, 0.07)
        sec = []
        for x, z in ((x0, z0), (mx, (z0 + z1) / 2 + j), (x1, z1)):
            q = 1.0 + rng.uniform(-0.08, 0.08)
            sec.append([(x, y - 0.15 * q, z - 0.13 * q), (x, y + 0.02, z - 0.24 * q), (x, y + 0.2 * q, z - 0.06), (x, y + 0.12 * q, z + 0.2 * q), (x, y - 0.14 * q, z + 0.17 * q)])
        rail.loft(sec)
    # a swag of rope and pennants along the top
    bunting(rope, [nails, yellow], (-5.2, 0.0, 3.82), (0.0, 0.0, 3.35), 0.45, 5, size=0.62)
    bunting(rope, [yellow, nails], (0.0, 0.0, 3.35), (5.2, 0.0, 3.82), 0.45, 5, size=0.62)
    return [post, band, cap_, rope, iron, glow, rail, nails, yellow]


def fence_end():
    rng = rng_for("TutorialPost")
    pieces = _fence_pieces()
    _fence_post(*pieces, 0.0, rng)
    return list(pieces)


def gate():
    rng = rng_for("TutorialGate")
    stone = Piece("Stone", "Cobblestone", STONE, collide="None")
    trim = Piece("Trim", "Limestone", LIMESTONE, collide="None")
    wood = Piece("Timber", "Wood", (126, 88, 56), collide="None")
    oak = Piece("Beams", "Wood", OAK, collide="None")
    board = Piece("Board", "WoodPlanks", BOARD, collide="None")
    iron = Piece("Iron", "Metal", IRON, collide="None", variant="BlackSteel")
    rope = Piece("Rope", "Fabric", (222, 196, 144), collide="None")
    slime = Piece("Slimes", "SmoothPlastic", SLIME, collide="None")
    ink = Piece("Faces", "SmoothPlastic", INK, collide="None")
    shine = Piece("Shine", "SmoothPlastic", (214, 248, 206), collide="None")
    glow = Piece("Lanterns", "Neon", GLOW, collide="None", neon_light={"range": 16, "brightness": 0.9})
    teal = Piece("Teal", "Wood", TEAL, collide="None")
    red = Piece("Pennants", "Fabric", (214, 84, 72), collide="None")
    gold = Piece("PennantsGold", "Fabric", YELLOW, collide="None")
    ivy_ = Piece("Ivy", LEAF, (92, 152, 68), collide="None")
    pink = Piece("Flowers", "SmoothPlastic", PINK, collide="None")
    for s in (-1, 1):
        x = s * 6.1
        # a stone footing, then a carved trunk
        with put(T(x, 0, 0, rot=(0, 0, 8 * s)), stone, trim):
            stone.loft([ngon3(1.35, 8, z, k) for z, k in ((-0.6, 1.04), (0.9, 1.0), (1.0, 0.9), (1.75, 0.84))])
            trim.loft([ngon3(1.35, 8, z, k) for z, k in ((0.82, 0.98), (0.9, 1.07), (1.06, 1.07), (1.14, 0.96))])
            trim.loft([ngon3(1.35, 8, z, k) for z, k in ((1.6, 0.8), (1.7, 0.92), (1.95, 0.9), (2.05, 0.74))])
        prof = ((1.6, 0.95), (2.65, 0.9), (2.78, 1.04), (3.12, 1.04), (3.25, 0.86), (6.15, 0.8), (6.28, 0.96), (6.58, 0.96), (6.7, 0.8), (9.5, 0.78), (9.7, 1.02), (10.75, 1.0))
        wood.loft([ngon3(1.0, 8, z, k, x=x) for z, k in prof])
        for z in (2.95, 6.43):
            teal.loft([ngon3(1.0, 8, zz, k, x=x) for zz, k in ((z - 0.14, 1.02), (z - 0.08, 1.1), (z + 0.08, 1.1), (z + 0.14, 1.02))])
        # carved leaves climbing the shaft, on the front and the back
        for turn in (0, 180):
            with put(T(x, 0, 0, rot=(0, 0, turn)), teal):
                for k in range(4):
                    z = 3.8 + k * 0.58
                    q = 1 if k % 2 else -1
                    with put(T(q * 0.2, 0.74, z, rot=(0, q * 38, 0)), teal):
                        slab(teal, [(0, -0.34), (0.23, 0.05), (0, 0.48), (-0.23, 0.05)], -0.2, 0.09)
        rope_wrap(rope, (x, 0), 0.84, 7.25, 7.75, turns=3, sides=3)
        slime_head(slime, ink, shine, (x, 0, 10.7), 1.02, rng, both=True)
        # a bracket with a lantern on the inside of each post, under the board
        iron.tube([(x - s * 0.6, 0, 6.72), (x - s * 1.25, 0, 6.85), (x - s * 1.6, 0, 6.66)], [0.1, 0.09, 0.08], sides=4)
        lantern(iron, glow, (x - s * 1.58, 0, 6.7), s=0.95, hang=0.1)
        # braces up to the beam
        oak.tube([(x - s * 0.6, 0, 9.0), (x - s * 1.5, 0, 10.7)], [0.3, 0.3], sides=4)
    # the beam: two curved timbers meeting at a keyed joint, with a peak over the middle
    for y0, y1 in ((-0.42, 0.42),):
        outline = [(-6.1, 10.2), (-3.4, 10.42), (0, 10.62), (3.4, 10.42), (6.1, 10.2), (6.1, 11.0), (3.4, 11.24), (0, 11.5), (-3.4, 11.24), (-6.1, 11.0)]
        for a, b in zip(range(0, 4), range(1, 5)):
            lo0, lo1, hi0, hi1 = outline[a], outline[b], outline[9 - a], outline[9 - b]
            oak.loft([[(lo0[0], y0, lo0[1]), (lo0[0], y1, lo0[1]), (hi0[0], y1 - 0.08, hi0[1]), (hi0[0], y0 + 0.08, hi0[1])], [(lo1[0], y0, lo1[1]), (lo1[0], y1, lo1[1]), (hi1[0], y1 - 0.08, hi1[1]), (hi1[0], y0 + 0.08, hi1[1])]])
    for x in (-3.4, 3.4):
        cbox(iron, (0.34, 1.02, 1.08), at=(x, 0, 10.83), c=0.05)
    # the badge over the middle: a round shield on crossed practice swords
    for s in (-1, 1):
        wood_sword(board, rope, T(s * 2.15, 0, 10.75, rot=(0, -s * 59, 0)), length=4.7)
    lathe(teal, [(0.9, -0.36), (0.9, 0.3), (0.72, 0.42)], at=(0, 0.0, 12.05), rot=(-90, 0, 0), seg=12)
    lathe(oak, [(1.04, -0.3), (1.04, 0.2)], at=(0, 0, 12.05), rot=(-90, 0, 0), seg=12)
    for turn in (0, 180):
        with put(T(0, 0, 12.05, rot=(0, 0, turn), s=0.92), slime, ink, shine, teal):
            slab(slime, [(math.cos(a) * 0.56, math.sin(a) * 0.5 - 0.12 + (0.12 if 0 < a < math.pi else 0)) for a in [k / 10 * TAU for k in range(10)]], 0.1, 0.56 if turn == 0 else 0.5)
            slime_face(ink, T(0, 0.55 if turn == 0 else 0.49, 0.02), 0.62)
    # the hanging board: a frame round a flat blank panel, the same on both faces
    board.box((8.1, 0.44, 2.3), at=(0, 0, 8.6))
    for z, h in ((9.92, 0.46), (7.28, 0.46)):
        slat(oak, (9.1, 0.78, h), (0, 0, z), rng, tilt=0.4, c=0.07)
    for x in (-4.27, 4.27):
        cbox(oak, (0.46, 0.7, 2.5), at=(x, 0, 8.6), c=0.07)
        for z in (7.28, 9.92):
            for y in (-0.42, 0.42):
                lathe(iron, [(0.14, -0.05)], at=(x, y * 0.95, z), rot=(-90 if y > 0 else 90, 0, 0), seg=6, tip=0.09)
    for x in (-3.4, 3.4):
        iron.tube([(x, 0, 10.05), (x, 0, 10.6)], [0.09, 0.09], sides=5)
    # bunting from the posts to the fences' line, on both faces
    for y in (0.46, -0.46):
        bunting(rope, [red, gold], (-4.1, y, 7.1), (0, y, 7.1), 0.2, 4, size=0.56, steps=4)
        bunting(rope, [gold, red], (0, y, 7.1), (4.1, y, 7.1), 0.2, 4, size=0.56, steps=4)
    # ivy and flowers at the feet
    for s in (-1, 1):
        for k, (dx, dy, z, r) in enumerate(((0.9, 1.0, 0.3, 0.9), (-0.7, 1.2, 0.2, 0.7), (0.3, -1.3, 0.25, 0.8))):
            puff(ivy_, (s * 6.1 + s * dx, dy, z), r, rng, lobes=5, flat=0.8, rows=2, under=False)
            for j in range(2):
                a = math.atan2(dy, s * dx) + (j - 0.5) * 1.5
                bloom(pink, None, (s * 6.1 + s * dx + math.cos(a) * r * 0.72, dy + math.sin(a) * r * 0.72, z + r * 0.48), (math.cos(a), math.sin(a), 1), 0.22, rng, cup=0.3, notch=0.7)
    # ivy up one post
    for k in range(9):
        a = 0.7 + k * 0.55
        z = 2.2 + k * 0.42
        c, q = math.cos(a), math.sin(a)
        sprig(ivy_, (6.1 + c * 0.78, q * 0.78, z), (c * 0.4 - q * 0.5, q * 0.4 + c * 0.5, -0.5), 0.85, 0.6)
    return [stone, trim, wood, oak, board, iron, rope, slime, ink, shine, glow, teal, red, gold, ivy_, pink]


def sign():
    rng = rng_for("TutorialSign")
    post = Piece("Posts", "Wood", (126, 88, 56), collide="None")
    oak = Piece("Frame", "Wood", OAK, collide="None")
    board = Piece("Board", "WoodPlanks", BOARD, collide="None")
    roof = Piece("Roof", "RoofShingles", TERRACOTTA, collide="None")
    iron = Piece("Iron", "Metal", IRON, collide="None", variant="BlackSteel")
    glow = Piece("Lantern", "Neon", GLOW, collide="None", neon_light={"range": 10, "brightness": 0.8})
    sword = Piece("Sword", "Wood", (214, 170, 108), collide="None")
    grip = Piece("Grip", "Leather", (150, 66, 54), collide="None", variant="GrainLeather")
    stone = Piece("Stones", "Slate", ROCK, collide="None")
    green = Piece("Grass", LEAF, (126, 182, 78), collide="None")
    petal = Piece("Flowers", "SmoothPlastic", YELLOW, collide="None")
    for s in (-1, 1):
        with put(T(s * 2.85, 0, 0, rot=(0, 1.5 * s, 4 * s)), post, oak, iron):
            post.loft([ngon3(0.45, 8, z, k) for z, k in ((-0.6, 1.06), (0.5, 1.0), (0.62, 0.84), (2.2, 0.82), (2.32, 0.98), (2.6, 0.98), (2.72, 0.82), (5.9, 0.78))])
            oak.loft([ngon3(0.45, 8, z, k) for z, k in ((2.36, 1.0), (2.42, 1.08), (2.5, 1.08), (2.56, 1.0))])
        for k in range(3):
            a = k * 2.2 + s
            rock(stone, (s * 2.85 + math.cos(a) * 0.62, math.sin(a) * 0.6, 0.12), (0.75, 0.6, 0.5), rng, n=10, rot=(0, 0, k * 50))
    board.box((5.1, 0.36, 2.5), at=(0, 0.1, 4.2))
    for z in (5.56, 2.84):
        slat(oak, (5.9, 0.6, 0.36), (0, 0.1, z), rng, tilt=0.5, c=0.06)
    for x in (-2.66, 2.66):
        cbox(oak, (0.3, 0.54, 2.6), at=(x, 0.1, 4.2), c=0.05)
    # planks nailed across the back
    for k, z in enumerate((3.4, 4.2, 5.0)):
        slat(post, (5.6, 0.16, 0.6), (0, -0.17, z), rng, tilt=0.8, c=0.03)
    # a little pitched roof on two bearers
    for s in (-1, 1):
        oak.box((0.4, 2.5, 0.32), at=(s * 2.85, 0.05, 5.98))
        oak.tube([(s * 2.85, 0.3, 5.1), (s * 2.85, 1.1, 5.9)], [0.15, 0.15], sides=4)
        oak.tube([(s * 2.85, -0.3, 5.1), (s * 2.85, -1.0, 5.9)], [0.15, 0.15], sides=4)
    oak.box((6.6, 0.4, 0.4), at=(0, 0.05, 6.62))
    for s in (-1, 1):
        for row in range(3):
            # three courses of shingles each side, lapped, each with a ragged lower edge
            t0 = row / 3
            y0, z0 = lerp(1.45, 0.0, t0), lerp(6.02, 7.12, t0)
            y1, z1 = lerp(1.45, 0.0, t0 + 0.42), lerp(6.02, 7.12, t0 + 0.42)
            cuts = [k / 6 for k in range(7)] if row != 1 else [0] + [(k + 0.5) / 6 for k in range(6)] + [1]
            for k, (ta, tb) in enumerate(zip(cuts, cuts[1:])):
                xa, xb = lerp(-3.5, 3.5, ta) + 0.03, lerp(-3.5, 3.5, tb) - 0.03
                d = rng.uniform(-0.06, 0.1)
                lift = 0.1 + 0.03 * ((k + row) % 2)
                yl, zl = y0 + d, z0 - d * 0.75
                roof.loft([[(x, 0.05 + s * yl, zl - 0.06), (x, 0.05 + s * yl, zl + lift + 0.06), (x, 0.05 + s * y1, z1 + lift - 0.02), (x, 0.05 + s * y1, z1 - 0.1)] for x in (xa, xb)])
    for s in (-1, 1):
        oak.loft([[(x, 0.05 + s * 1.3, 5.92), (x, 0.05 + s * 1.3, 6.05), (x, 0.05, 7.1), (x, 0.05, 6.9)] for x in (-3.4, 3.4)])
    oak.box((7.2, 0.5, 0.26), at=(0, 0.05, 7.3))
    # nails at the frame's corners
    for x in (-2.66, 2.66):
        for z in (2.84, 5.56):
            lathe(iron, [(0.11, 0), (0.08, 0.06)], at=(x, 0.39, z), rot=(-90, 0, 0), seg=6)
    # a lantern on the left post
    iron.tube([(-3.1, 0.1, 5.2), (-3.75, 0.1, 5.35), (-4.05, 0.1, 5.15)], [0.08, 0.07, 0.06], sides=4)
    lantern(iron, glow, (-4.02, 0.1, 5.18), s=0.85, hang=0.12)
    # the practice sword, leaning on the right post; a spare broken off in the grass
    wood_sword(sword, grip, T(3.5, 1.35, 3.62, rot=(158, 10, 12)), length=3.7)
    green_at = ((-3.2, 0.9), (2.2, 0.8), (3.2, -0.8), (-2.3, -0.7), (0.4, 0.5))
    for x, y in green_at:
        tuft(green, (x, y, 0), rng, count=5, h=(0.45, 0.95), w=0.12, spread_r=0.3)
    flower_clump(green, [petal], None, (-2.2, 1.0, 0), 4, rng, r=0.6, h=(0.4, 0.7), size=0.26)
    return [post, oak, board, roof, iron, glow, sword, grip, stone, green, petal]


# =============================================================================== training props


def shield(face, rim, boss, emblem, m, r=0.95):
    """A round practice shield on frame m (its back at the origin, facing local +Y)."""
    with put(m, *dict.fromkeys((face, rim, boss, emblem))):
        lathe(face, [(r * 0.96, 0.0), (r * 0.96, 0.14), (r * 0.6, 0.24)], rot=(-90, 0, 0), seg=12)
        torus(rim, r, 0.1, at=(0, 0.1, 0), rot=(90, 0, 0), seg=12, sides=4)
        lathe(boss, [(0.28, 0.16), (0.26, 0.34), (0.14, 0.44)], rot=(-90, 0, 0), seg=8)
        # four painted wedges round the boss
        for k in range(4):
            with put(T(0, 0, 0, rot=(0, k * 90 + 45, 0)), emblem):
                emblem.loft([[(x, y - 0.12, z) for x, y, z in q] for q in ([(-0.1, 0.24, 0.36), (0.1, 0.24, 0.36), (0.24, 0.17, r * 0.82), (-0.24, 0.17, r * 0.82)], )] + [[(-0.1, 0.275, 0.36), (0.1, 0.275, 0.36), (0.24, 0.215, r * 0.82), (-0.24, 0.215, r * 0.82)]])


def rack():
    """A weapon rack: wooden swords, a spear and two painted shields."""
    rng = rng_for("TutorialRack")
    oak = Piece("Frame", "Wood", OAK, collide="None")
    wood = Piece("Rails", "Wood", (150, 108, 68), collide="None")
    sword = Piece("Swords", "Wood", (218, 176, 114), collide="None")
    grip = Piece("Grips", "Leather", (150, 66, 54), collide="None", variant="GrainLeather")
    face = Piece("Shields", "WoodPlanks", (206, 162, 104), collide="None")
    iron = Piece("Iron", "Metal", IRON, collide="None", variant="BlackSteel")
    red = Piece("PaintRed", "SmoothPlastic", (214, 84, 72), collide="None")
    teal = Piece("PaintTeal", "SmoothPlastic", TEAL, collide="None")
    rope = Piece("Rope", "Fabric", (222, 196, 144), collide="None")
    for s in (-1, 1):
        x = s * 2.9
        # a trestle end: two legs crossed at the top, a foot and a brace
        oak.tube([(x, 1.15, -0.2), (x, -0.45, 4.9)], [0.26, 0.2], sides=6)
        oak.tube([(x + s * 0.22, -1.35, -0.2), (x + s * 0.22, 0.42, 4.6)], [0.24, 0.19], sides=6)
        oak.box((0.24, 1.7, 0.26), at=(x + s * 0.1, -0.05, 1.25))
        for k in range(3):
            torus(rope, 0.36, 0.075, at=(x + s * 0.1, -0.12 + 0.04 * k, 3.6 + k * 0.16), rot=(0, 0, 0), seg=7, sides=4, squash=(1.1, 1.0))
    # the rails, notched for the swords, and a tray for their points
    wood.box((6.9, 0.34, 0.42), at=(0, 0.22, 3.45), rot=(-16, 0, 0.6))
    wood.box((6.4, 0.5, 0.26), at=(0, 1.05, 0.42), rot=(0, 0, -0.5))
    wood.box((6.4, 0.16, 0.42), at=(0, 1.32, 0.58), rot=(0, 0, -0.5))
    for x in (-2.35, -1.45, -0.55, 0.45, 1.3, 2.2):
        wood.tube([(x, 0.3, 3.5), (x, 0.78, 3.72)], [0.12, 0.09], sides=5)
    # three swords point down between the pegs, and a spear
    for x, turn, ln in ((-1.9, 2, 3.5), (-1.0, -2, 3.3), (0.0, 3, 3.6)):
        wood_sword(sword, grip, T(x, 0.5, 4.5, rot=(0, 0, 0)) @ euler((170, turn, 0)), length=ln)
    sword.tube([(0.9, 1.0, 0.6), (0.82, 0.42, 4.2), (0.78, 0.18, 5.7)], [0.1, 0.1, 0.09], sides=6)
    lathe_at(iron, frame((0.78, 0.17, 5.62), (-0.04, -0.16, 1)), [(0.1, 0.0), (0.24, 0.22)], seg=4, tip=0.95)
    rope_wrap(rope, (0.785, 0.2), 0.13, 5.28, 5.48, turns=2)
    # shields hung on the right
    shield(face, iron, iron, red, T(1.95, 0.72, 2.55, rot=(-14, 0, 4)), r=0.98)
    shield(face, iron, iron, teal, T(2.5, 1.75, 0.95, rot=(-24, 12, -16)), r=0.92)
    # a dropped sword
    wood_sword(sword, grip, T(-3.2, 2.3, 0.14, rot=(90, 0, 62)), length=3.1)
    return [oak, wood, sword, grip, face, iron, red, teal, rope]


def arrow(shaft, fletch, at, d, length=2.0):
    """An arrow stuck in something at `at`, its tail along d."""
    m = frame(at, d)
    with put(m, shaft, fletch):
        shaft.tube([(0, 0, -0.25), (0, 0, length)], [0.055, 0.055], sides=4)
        for k in range(3):
            a = k / 3 * TAU
            c, s = math.cos(a), math.sin(a)
            fletch.loft([[(c * 0.04 - s * 0.03, s * 0.04 + c * 0.03, length - 0.62), (c * 0.04 + s * 0.03, s * 0.04 - c * 0.03, length - 0.62), (c * 0.04 + s * 0.03, s * 0.04 - c * 0.03, length - 0.05), (c * 0.04 - s * 0.03, s * 0.04 + c * 0.03, length - 0.05)], [(c * 0.26 - s * 0.03, s * 0.26 + c * 0.03, length - 0.4), (c * 0.26 + s * 0.03, s * 0.26 - c * 0.03, length - 0.4), (c * 0.26 + s * 0.03, s * 0.26 - c * 0.03, length + 0.08), (c * 0.26 - s * 0.03, s * 0.26 + c * 0.03, length + 0.08)]])


def target():
    """An archery butt: a straw roundel on an easel, with arrows in it and one wide of the mark."""
    rng = rng_for("TutorialTarget")
    oak = Piece("Easel", "Wood", OAK, collide="None")
    straw = Piece("Straw", "Grass", STRAW, collide="None")
    rope = Piece("Rope", "Fabric", (196, 158, 96), collide="None")
    white = Piece("RingWhite", "Fabric", CREAM, collide="None")
    red = Piece("RingRed", "Fabric", (214, 84, 72), collide="None")
    gold = Piece("RingGold", "Fabric", YELLOW, collide="None")
    shaft = Piece("Arrows", "Wood", (218, 176, 114), collide="None")
    fletch = Piece("Fletching", "Fabric", TEAL, collide="None")
    m = T(0, 0.12, 3.1, rot=(8, 0, 0)) @ euler((0, 0, 0))
    with put(m, straw, rope, white, red, gold):
        # the roundel: a coil of straw bound with cord
        lathe(straw, [(1.5, -0.55), (1.88, -0.42), (1.98, -0.05), (1.88, 0.32), (1.5, 0.42)], rot=(-90, 0, 0), seg=16)
        for k in range(8):
            with put(T(rot=(0, k * 45 + 22.5, 0)), rope):
                rope.loft([[(x, y, z) for x, y in ((-0.1, yy0), (0.1, yy0), (0.1, yy1), (-0.1, yy1))] for z, yy0, yy1 in ((1.36, -0.62, 0.46), (1.9, -0.5, 0.4), (2.04, -0.2, 0.1))])
        for piece, r, y in ((white, 1.34, 0.46), (red, 1.0, 0.5), (white, 0.66, 0.54), (gold, 0.34, 0.58)):
            lathe(piece, [(r, 0.2), (r, y)], rot=(-90, 0, 0), seg=14)
    for s in (-1, 1):
        oak.tube([(s * 1.75, 0.6, -0.2), (s * 0.35, -0.75, 5.75)], [0.24, 0.18], sides=6)
    oak.tube([(0, -2.6, -0.2), (0, -0.55, 5.4)], [0.22, 0.17], sides=6)
    oak.box((3.3, 0.36, 0.34), at=(0, 0.45, 1.1), rot=(0, 1.5, 0))
    oak.box((2.4, 0.3, 0.3), at=(0, -0.35, 4.2), rot=(0, -1.0, 0))
    for k in range(3):
        torus(rope, 0.42, 0.08, at=(0, -0.72, 5.2 + 0.15 * k), seg=8, sides=4)
    # (the roundel leans back 8 degrees: arrows stick out of it at odd angles)
    for x, z, dx, dz in ((0.22, 3.25, 0.12, 0.12), (-0.62, 3.62, -0.1, 0.2), (0.75, 2.45, 0.22, 0.1)):
        arrow(shaft, fletch, (x, 0.62 + (3.1 - z) * 0.14, z), (dx, 1, dz), length=1.7)
    arrow(shaft, fletch, (1.9, 1.5, 0.0), (0.25, 0.75, 0.75), length=1.6)
    for i in range(9):
        a = rng.uniform(0, TAU)
        blade(straw, (math.cos(a) * 1.2, 0.5 + math.sin(a) * 0.7, 0.0), math.degrees(a), 0.7, 0.4, 0.12)
    return [oak, straw, rope, white, red, gold, shaft, fletch]


def hay():
    """A stack of hay bales with a pitchfork and a hen on top."""
    rng = rng_for("TutorialHay")
    bale = Piece("Bales", "Grass", STRAW, collide="None")
    dark = Piece("BaleEnds", "Grass", (198, 160, 84), collide="None")
    cord = Piece("Cord", "Fabric", (150, 96, 60), collide="None")
    wood = Piece("Fork", "Wood", (150, 108, 68), collide="None")
    iron = Piece("Tines", "Metal", IRON, collide="None", variant="BlackSteel")
    white = Piece("Hen", "SmoothPlastic", WHITE, collide="None")
    red = Piece("Comb", "SmoothPlastic", (214, 64, 58), collide="None")
    orange = Piece("Beak", "SmoothPlastic", (240, 160, 60), collide="None")
    ink = Piece("Eyes", "SmoothPlastic", INK, collide="None")

    def bale_at(x, y, z, yaw, w=2.9):
        with put(T(x, y, z, rot=(0, 0, yaw)), bale, dark, cord):
            v = cbox(bale, (w, 1.7, 1.5), at=(0, 0, 0.75), c=0.14)
            bale.jitter(v, 0.05, rng)
            for s in (-1, 1):
                # the cut ends, a mat of straw stubs
                dark.loft([[(s * (w / 2 - 0.2), yy, zz) for yy, zz in ((-0.72, 0.16), (0.72, 0.16), (0.72, 1.34), (-0.72, 1.34))], [(s * (w / 2 + 0.06), yy, zz) for yy, zz in ((-0.64, 0.24), (0.64, 0.24), (0.64, 1.26), (-0.64, 1.26))]])
                hoop(cord, [[(s * w * 0.24 + dx, yy * 0.92 * k, 0.75 + zz * 0.82 * k) for yy, zz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for dx, k in ((-0.08, 1.0), (0.08, 1.0), (0.08, 0.85), (-0.08, 0.85))])
            for k in range(5):
                a = rng.uniform(0, 360)
                blade(bale, (rng.uniform(-1.2, 1.2), rng.uniform(-0.7, 0.7), 1.45), a, rng.uniform(0.25, 0.5), rng.uniform(0.25, 0.45), 0.08)

    bale_at(-1.5, 0.1, 0, 4)
    bale_at(1.6, -0.15, 0, -7)
    bale_at(0.1, 0.0, 1.5, 12)
    # loose straw at the foot
    for k in range(16):
        a = k / 16 * TAU + rng.uniform(-0.2, 0.2)
        blade(dark if k % 2 else bale, (math.cos(a) * 2.6, 0.2 + math.sin(a) * 1.0, 0.02), math.degrees(a) + rng.uniform(-40, 40), rng.uniform(0.6, 1.0), rng.uniform(0.15, 0.4), 0.11)
    # a pitchfork leaning on the stack
    wood.tube([(2.2, 1.6, 0.0), (1.5, 0.95, 3.5)], [0.1, 0.085], sides=6)
    d = Vector((-0.7, -0.65, 3.5)).normalized()
    m = frame(Vector((1.5, 0.95, 3.5)), d)
    with put(m, iron):
        iron.tube([(-0.42, 0, 0.05), (0.42, 0, 0.05)], [0.07, 0.07], sides=4)
        for x in (-0.4, 0.0, 0.4):
            iron.tube([(x, 0, 0.0), (x, 0.08, 0.5), (x, 0.0, 0.9)], [0.07, 0.06, 0.05], sides=4, tip=(x, -0.06, 1.15))
    # the hen
    with put(T(-0.35, 0.1, 2.98, rot=(0, 0, 24)), white, red, orange, ink):
        lathe(white, [(0.3, 0.0), (0.55, 0.22), (0.52, 0.5), (0.28, 0.74)], seg=8, squash=(0.82, 1.15), tip=0.82)
        white.tube([(0, 0.3, 0.5), (0, 0.5, 0.85), (0, 0.56, 1.1)], [0.3, 0.24, 0.2], sides=7, tip=(0, 0.54, 1.34))
        for k in (-1, 0, 1):
            sprig(white, (k * 0.14, -0.4, 0.5), (k * 0.35, -0.9, 0.9), 0.7, 0.34)
        for s in (-1, 1):
            sprig(white, (s * 0.4, 0.2, 0.46), (s * 0.12, -1, 0.1), 0.75, 0.5)
            ink.ball(0.055, at=(s * 0.185, 0.64, 1.12), subdiv=1)
        for k, y in enumerate((0.7, 0.54, 0.38)):
            red.ball(0.11, at=(0, y, 1.36 - 0.03 * k), subdiv=1, squash=(0.6, 1, 1.2))
        red.ball(0.09, at=(0, 0.76, 0.9), subdiv=1, squash=(0.7, 0.7, 1.3))
        orange.loft([[(-0.1, 0.7, 1.02), (0.1, 0.7, 1.02), (0, 0.72, 1.16)]], tip=(0, 0.98, 1.02))
    return [bale, dark, cord, wood, iron, white, red, orange, ink]


def wheel(rim, hub, iron, at, r=1.5, spokes=8, axis_rot=(0, 90, 0)):
    """A cart wheel: felloes, spokes, hub and an iron tyre."""
    with put(T(*at, rot=axis_rot), rim, hub, iron):
        n = 16
        hoop(rim, [[(math.cos(k / n * TAU) * q, math.sin(k / n * TAU) * q, z) for k in range(n)] for q, z in ((r * 0.98, -0.18), (r * 0.98, 0.18), (r * 0.8, 0.18), (r * 0.8, -0.18))])
        hoop(iron, [[(math.cos(k / n * TAU) * q, math.sin(k / n * TAU) * q, z) for k in range(n)] for q, z in ((r * 1.05, -0.13), (r * 1.05, 0.13), (r * 0.95, 0.13), (r * 0.95, -0.13))])
        for k in range(spokes):
            a = k / spokes * TAU + 0.2
            rim.tube([(math.cos(a) * 0.2, math.sin(a) * 0.2, 0), (math.cos(a) * r * 0.88, math.sin(a) * r * 0.88, 0)], [0.1, 0.085], sides=4)
        lathe(hub, [(0.2, -0.36), (0.32, -0.2), (0.32, 0.2), (0.2, 0.36)], seg=8)
        lathe(iron, [(0.12, -0.46), (0.12, 0.46)], seg=6)


def barrel(staves, bands, at, r=0.75, h=1.9, rot=(0, 0, 0)):
    """A barrel standing on `at`."""
    lathe(staves, [(r * 0.8, 0), (r * 0.96, h * 0.25), (r, h * 0.5), (r * 0.96, h * 0.75), (r * 0.8, h)], at=at, rot=rot, seg=10)
    for t, k in ((0.14, 0.925), (0.38, 1.015), (0.62, 1.015), (0.86, 0.925)):
        lathe(bands, [(r * k, h * t - 0.07), (r * k, h * t + 0.07)], at=at, rot=rot, seg=10)


def cart():
    """A two-wheeled cart, its shafts on the ground, loaded for the training camp."""
    rng = rng_for("TutorialCart")
    plank = Piece("Planks", "WoodPlanks", (172, 126, 80), collide="None")
    oak = Piece("Frame", "Wood", OAK, collide="None")
    wheel_ = Piece("Wheels", "Wood", (140, 98, 62), collide="None")
    iron = Piece("Iron", "Metal", IRON, collide="None", variant="BlackSteel")
    stave = Piece("Barrel", "WoodPlanks", (150, 104, 66), collide="None")
    sack = Piece("Sacks", "Fabric", SACK, collide="None", variant="WovenLinen")
    rope = Piece("Rope", "Fabric", (222, 196, 144), collide="None")
    orange = Piece("Pumpkins", "SmoothPlastic", (238, 142, 62), collide="None")
    green = Piece("Greens", LEAF, (112, 168, 72), collide="None")
    hay_ = Piece("Hay", "Grass", STRAW, collide="None")
    # the bed tips forward: shafts (toward +Y) rest on the ground
    tilt = T(0, 0, 1.95, rot=(-7, 0, 0))
    with put(tilt, plank, oak, iron, stave, sack, rope, orange, green, hay_):
        for k in range(5):
            slat(plank, (0.74, 5.2, 0.2), (-1.56 + k * 0.78, 0, 0), rng, tilt=0.5, c=0.04)
        for y in (-2.3, -0.1, 2.2):
            oak.box((4.1, 0.34, 0.34), at=(0, y, -0.24))
        for s in (-1, 1):
            oak.tube([(s * 1.5, -2.6, -0.42), (s * 1.5, 1.5, -0.42), (s * 1.3, 5.2, -0.5), (s * 1.25, 6.0, -0.32)], [0.2, 0.2, 0.16, 0.13], sides=6)
            # raked side boards on staves
            for y in (-2.2, -0.75, 0.75, 2.2):
                oak.tube([(s * 1.85, y, -0.3), (s * 2.25, y, 1.75)], [0.14, 0.11], sides=4)
            for j, z in enumerate((0.5, 1.1, 1.62)):
                if s == 1 and j == 1:
                    # one board has slipped its nail
                    slat(plank, (0.16, 5.0, 0.42), (s * (1.93 + z * 0.2), 0.1, z), rng, rot=(4.5, 0, 0), tilt=0.4, c=0.04)
                else:
                    slat(plank, (0.16, 5.1, 0.44), (s * (1.93 + z * 0.2), 0, z), rng, tilt=0.6, c=0.04)
        for k in range(3):
            slat(plank, (4.2, 0.16, 0.5), (0, 2.52, 0.4 + k * 0.56), rng, tilt=0.7, c=0.04)
        # the load
        barrel(stave, iron, (-1.0, 1.5, 0.1), r=0.78, h=1.9)
        barrel(stave, iron, (0.9, 1.55, 0.1), r=0.7, h=1.7)
        for x, y, k, turn in ((-0.9, -0.4, 1.0, 10), (0.6, -0.1, 0.9, -20), (-0.1, -1.4, 0.85, 40)):
            lathe(sack, [(0.6 * k, 0.1), (0.78 * k, 0.55 * k), (0.66 * k, 1.1 * k), (0.26 * k, 1.42 * k), (0.42 * k, 1.72 * k)], at=(x, y, 0.05), seg=8)
            torus(rope, 0.27 * k, 0.07, at=(x, y, 0.05 + 1.42 * k), seg=7, sides=4)
        for x, y, r in ((1.2, -1.2, 0.52), (1.25, -2.1, 0.42), (-1.3, -1.9, 0.5)):
            lathe(orange, [(r * 0.5, 0.0), (r, r * 0.45), (r * 0.95, r * 0.95), (r * 0.4, r * 1.25)], at=(x, y, 0.1), seg=8, tip=r * 1.15)
            green.tube([(x, y, 0.1 + r * 1.05), (x + 0.1, y, 0.1 + r * 1.55)], [0.09, 0.06], sides=4)
    wheel(wheel_, oak, iron, (2.75, -0.15, 1.62), r=1.6, axis_rot=(0, 90, 0))
    wheel(wheel_, oak, iron, (-2.75, -0.15, 1.62), r=1.6, axis_rot=(0, 90, 0))
    oak.box((5.4, 0.36, 0.36), at=(0, -0.15, 1.62))
    # a prop under the back, and a wisp of hay fallen from it
    oak.tube([(0, -2.2, 1.9), (0, -2.9, -0.15)], [0.15, 0.13], sides=5)
    for k in range(9):
        a = rng.uniform(0, TAU)
        blade(hay_, (math.cos(a) * 0.9 + 1.2, -3.0 + math.sin(a) * 0.6, 0.0), math.degrees(a), 0.7, 0.35, 0.11)
    return [plank, oak, wheel_, iron, stave, sack, rope, orange, green, hay_]


def campfire():
    """A ring of stones, crossed logs, a stew pot on a tripod and a log to sit on."""
    rng = rng_for("TutorialCampfire")
    stone = Piece("Stones", "Slate", ROCK, collide="None")
    stone2 = Piece("StonesDark", "Slate", ROCK_DARK, collide="None")
    bark = Piece("Logs", "Wood", BARK, collide="None")
    heart = Piece("LogEnds", "Wood", (218, 176, 120), collide="None")
    ash = Piece("Ash", "Ground", (78, 70, 70), collide="None")
    ember = Piece("Embers", "Neon", (255, 138, 58), collide="None", neon_light={"range": 14, "brightness": 1.1})
    iron = Piece("Iron", "Metal", IRON, collide="None", variant="BlackSteel")
    stew = Piece("Stew", "SmoothPlastic", (206, 128, 66), collide="None")
    veg = Piece("Veg", "SmoothPlastic", (132, 188, 84), collide="None")
    wood = Piece("Spoon", "Wood", (218, 176, 114), collide="None")
    for k in range(11):
        a = (k + rng.uniform(-0.15, 0.15)) / 11 * TAU
        s = rng.uniform(0.62, 0.86)
        crag(stone if k % 3 else stone2, (math.cos(a) * 1.95, math.sin(a) * 1.95, 0), (s, s * 1.05, s * 0.72), rng, n=6, turn=a)
    ash.loft([[(math.cos(k / 12 * TAU) * r * (1 + 0.06 * math.cos(k * 2.2)), math.sin(k / 12 * TAU) * r, z) for k in range(12)] for r, z in ((1.75, -0.2), (1.7, 0.08), (1.0, 0.22))], tip=(0, 0, 0.26))
    for k in range(5):
        a = k / 5 * TAU + 0.35
        c, s = math.cos(a), math.sin(a)
        p, q = Vector((c * 1.45, s * 1.45, 0.22)), Vector((-c * 0.12, -s * 0.12, 1.15))
        bark.tube([tuple(p), tuple(q)], [0.24, 0.2], sides=7)
        d = (p - q).normalized()
        lathe_at(heart, frame(p, d), [(0.19, -0.1), (0.18, 0.04)], seg=7)
    # embers among the logs, and a few licks of flame
    for k in range(7):
        a = k * 2.4
        r = 0.25 + 0.14 * k
        rock(ember, (math.cos(a) * r, math.sin(a) * r, 0.24), (0.36, 0.3, 0.26), rng, n=8)
    for a, r, h, w in ((0.0, 0.0, 1.25, 0.3), (1.0, 0.38, 0.95, 0.22), (3.1, 0.4, 1.0, 0.22), (5.0, 0.36, 0.85, 0.2)):
        x, y = math.cos(a) * r, math.sin(a) * r
        lathe(ember, [(w * 0.6, 0.3), (w, 0.3 + h * 0.3), (w * 0.55, 0.3 + h * 0.65)], at=(x, y, 0.1), seg=5, tip=0.3 + h, twist=0.4)
    # the tripod and its pot
    for k in range(3):
        a = k / 3 * TAU + 0.5
        bark.tube([(math.cos(a) * 2.45, math.sin(a) * 2.45, -0.2), (-math.cos(a) * 0.22, -math.sin(a) * 0.22, 4.75)], [0.14, 0.11], sides=5)
    torus(iron, 0.24, 0.07, at=(0, 0, 4.3), seg=8, sides=4)
    iron.tube([(0, 0, 4.3), (0, 0, 2.95)], [0.05, 0.05], sides=4)
    torus(iron, 0.74, 0.05, at=(0, 0, 2.28), rot=(90, 0, 25), seg=10, sides=4, arc=(0.0, math.pi))
    lathe(iron, [(0.42, 1.42), (0.78, 1.62), (0.88, 1.95), (0.76, 2.22), (0.84, 2.36), (0.7, 2.36), (0.66, 2.2)], seg=10)
    lathe(stew, [(0.7, 2.1), (0.68, 2.27)], seg=10)
    for x, y, s in ((0.25, 0.15, 0.14), (-0.2, 0.25, 0.12), (0.05, -0.3, 0.13)):
        veg.ball(s, at=(x, y, 2.28), subdiv=1)
    wood.tube([(0.2, -0.1, 2.15), (0.75, -0.35, 3.0)], [0.07, 0.06], sides=5)
    # a log to sit on
    with put(T(0.2, -3.7, 0, rot=(0, 0, 6)), bark, heart):
        bark.tube([(-1.8, 0, 0.5), (0, 0.06, 0.52), (1.8, 0, 0.48)], [0.6, 0.56, 0.58], sides=9)
        for s in (-1, 1):
            lathe_at(heart, frame((s * 1.8, 0, 0.5), (s, 0, 0)), [(0.46, -0.1), (0.44, 0.06)], seg=9)
    return [stone, stone2, bark, heart, ash, ember, iron, stew, veg, wood]


def tent():
    """A striped training-camp tent, 9 wide and 10 deep, open at the front (+Y), with a bed inside."""
    rng = rng_for("TutorialTent")
    red = Piece("CanvasRed", "Fabric", (206, 72, 66), collide="None")
    cream = Piece("CanvasCream", "Fabric", CREAM, collide="None")
    pole = Piece("Poles", "Wood", (150, 108, 68), collide="None")
    rope = Piece("Ropes", "Fabric", (222, 196, 144), collide="None")
    gold = Piece("Gold", "Metal", GOLD, collide="None", variant="Gold")
    rug = Piece("Rug", "Carpet", TEAL, collide="None")
    trim = Piece("RugTrim", "Carpet", YELLOW, collide="None")
    bed = Piece("Bedroll", "Fabric", (112, 140, 190), collide="None", variant="QuiltedCloth")
    pillow = Piece("Pillow", "Fabric", WHITE, collide="None")
    chest = Piece("Chest", "WoodPlanks", (160, 112, 70), collide="None")
    iron = Piece("Iron", "Metal", IRON, collide="None", variant="BlackSteel")
    glow = Piece("Lamp", "Neon", GLOW, collide="None", neon_light={"range": 12, "brightness": 0.9})
    flag = Piece("Pennant", "Fabric", TEAL, collide="None")
    Y0, Y1 = -5.0, 5.0
    N = 8

    def profile(sag):
        # one slope, ridge to ground: outer face down, inner face back up
        outer = [(0.0, 7.3), (2.3 - sag, 3.75 + sag * 0.6), (4.35, 1.35), (4.5, 0.0)]
        inner = [(4.3, 0.0), (4.17, 1.3), (2.16 - sag, 3.6 + sag * 0.6), (0.0, 7.05)]
        return outer + inner

    for s in (-1, 1):
        for k in range(N):
            y0, y1 = lerp(Y0, Y1, k / N), lerp(Y0, Y1, (k + 1) / N)
            piece = red if k % 2 else cream
            sag0, sag1 = 0.28 * math.sin(k / N * math.pi), 0.28 * math.sin((k + 1) / N * math.pi)
            piece.loft([[(s * x, y, z) for x, z in profile(sg)] for y, sg in ((y0, sag0), (y1, sag1))])
        # a scalloped valance along the eaves
        for k in range(N):
            y0, y1 = lerp(Y0, Y1, k / N) + 0.04, lerp(Y0, Y1, (k + 1) / N) - 0.04
            piece = cream if k % 2 else red
            ym = (y0 + y1) / 2
            # (its top edge is tucked into the canvas)
            piece.loft([[(s * 4.2, y, 1.5), (s * 4.36, y, 1.56), (s * 4.64, y, zz), (s * 4.5, y, zz)] for y, zz in ((y0, 1.02), (ym, 0.6), (y1, 1.02))])
        # the front edge, turned back in a triangular flap and tied
        cream.loft([[(s * 4.4, 4.75, 0.02), (s * 4.4, 4.9, 0.02), (s * 2.9, 5.25, 0.02), (s * 3.0, 5.05, 0.02)], [(s * 4.2, 4.75, 1.32), (s * 4.2, 4.9, 1.32), (s * 2.72, 5.22, 1.3), (s * 2.8, 5.03, 1.3)], [(s * 3.2, 4.75, 2.45), (s * 3.2, 4.9, 2.45), (s * 2.5, 5.2, 2.4), (s * 2.55, 5.0, 2.4)], [(s * 1.5, 4.75, 4.9), (s * 1.5, 4.9, 4.9), (s * 0.9, 5.05, 5.0), (s * 0.95, 4.9, 5.0)]], tip=(s * 0.3, 4.85, 6.6))
        torus(rope, 0.5, 0.08, at=(s * 2.86, 4.95, 2.42), rot=(0, -s * 40, 0), seg=8, sides=4, squash=(1.15, 0.75))
        # crossed poles at each end, standing through the ridge
        for y in (Y0 - 0.22, Y1 + 0.22):
            pole.tube([(s * 4.55, y, -0.3), (s * 2.1, y + (0.1 if s > 0 else -0.1), 3.95), (-s * 0.75, y + (0.14 if s > 0 else -0.14), 8.5)], [0.17, 0.15, 0.11], sides=6)
        # guy ropes and pegs
        for y in (-4.4, 0.0, 4.4):
            rope.tube([(s * 4.25, y, 1.75), (s * 6.0, y + (0.5 if y > 0 else -0.5 if y < 0 else 0), 0.12)], [0.05, 0.05], sides=3)
            py = y + (0.5 if y > 0 else -0.5 if y < 0 else 0)
            pole.tube([(s * 5.95, py, -0.2), (s * 6.16, py, 0.42)], [0.1, 0.08], sides=5)
    pole.tube([(0, Y0 - 1.0, 7.1), (0, Y1 + 1.0, 7.1)], [0.17, 0.17], sides=6)
    # the back: a striped gable
    edges = [-4.2, -2.8, -1.4, 0.0, 1.4, 2.8, 4.2]

    def top(x):
        ax = abs(x)
        return lerp(7.05, 3.6, ax / 2.16) if ax < 2.16 else lerp(3.6, 1.3, (ax - 2.16) / 2.01)

    for k, (xa, xb) in enumerate(zip(edges, edges[1:])):
        piece = red if k % 2 else cream
        pts = [(xa, 0.0), (xb, 0.0), (xb, top(xb)), (xa, top(xa))]
        slab(piece, pts, Y0 + 0.12, Y0 + 0.28)
    # pennants hanging from the front poles
    for s in (-1, 1):
        rope.tube([(s * 4.2, Y1 + 0.4, 0.75), (s * 2.1, Y1 + 0.42, 4.05), (s * 0.2, Y1 + 0.42, 7.1)], [0.05, 0.05, 0.05], sides=4)
        for k in range(6):
            t0, t1 = 0.06 + k * 0.15, 0.06 + (k + 1) * 0.15 - 0.02

            def q(t):
                return (s * (lerp(4.2, 2.1, t * 2) if t < 0.5 else lerp(2.1, 0.2, t * 2 - 1)), lerp(0.75, 4.05, t * 2) if t < 0.5 else lerp(4.05, 7.1, t * 2 - 1))

            (xa, za), (xb, zb) = q(t0), q(t1)
            (cream if k % 2 else red).loft([[(xa, Y1 + 0.48, za + 0.02), (xb, Y1 + 0.48, zb + 0.02), (xb, Y1 + 0.34, zb + 0.02), (xa, Y1 + 0.34, za + 0.02)]], tip=((xa + xb) / 2 - s * 0.12, Y1 + 0.46, min(za, zb) - 0.3))
    # finial and pennant
    for y in (Y0 - 1.0, Y1 + 1.0):
        lathe(gold, [(0.12, -0.3), (0.32, 0.0), (0.2, 0.28)], at=(0, y, 7.1), rot=(-90 if y > 0 else 90, 0, 0), seg=8, tip=0.6)
    pole.tube([(0, 4.2, 7.0), (0, 4.2, 10.2)], [0.1, 0.08], sides=6)
    lathe(gold, [(0.1, 0), (0.22, 0.2)], at=(0, 4.2, 10.1), seg=6, tip=0.6)
    ribbon(flag, [(0.05, 4.2, 9.5), (0.9, 4.35, 9.62), (1.8, 4.15, 9.42), (2.7, 4.3, 9.5)], [0.55, 0.45, 0.28], (0, 0, 1), t=0.06)
    # inside: a rug, a bedroll, a chest and a lamp hung from the ridge
    plate(rug, [(-2.0, -2.6), (2.0, -2.6), (2.0, 4.0), (-2.0, 4.0)], -0.1, 0.1, c=0.03)
    for y in (-2.2, 3.6):
        plate(trim, [(-1.8, y - 0.14), (1.8, y - 0.14), (1.8, y + 0.14), (-1.8, y + 0.14)], 0.02, 0.14)
    bed.loft([[(x, y, z) for x, z in ((-3.3, 0.0), (-1.1, 0.0), (-1.0, 0.36), (-1.3, 0.56), (-3.0, 0.56), (-3.25, 0.36))] for y in (-3.6, -0.6)])
    lathe(bed, [(0.42, -1.12), (0.5, -1.0), (0.5, 1.0), (0.42, 1.12)], at=(-2.15, -0.35, 0.5), rot=(0, 90, 0), seg=9)
    cbox(pillow, (1.6, 0.9, 0.42), at=(-2.15, -3.0, 0.72), rot=(8, 0, 4), c=0.16)
    cbox(chest, (1.7, 1.1, 0.9), at=(2.2, -3.4, 0.45), rot=(0, 0, -8), c=0.06)
    lathe(chest, [(0.55, -0.84), (0.55, 0.84)], at=(2.2, -3.4, 0.88), rot=(0, 90, -8), seg=8, squash=(0.62, 1.0))
    for dx in (-0.55, 0.55):
        cbox(iron, (0.18, 1.18, 0.92), at=(2.2 + dx, -3.4 - dx * 0.14, 0.48), rot=(0, 0, -8), c=0.04)
    lantern(iron, glow, (0, 0.6, 6.95), s=1.0, hang=0.5)
    return [red, cream, pole, rope, gold, rug, trim, bed, pillow, chest, iron, glow, flag]


def banner():
    """A tall pole with a slime pennant, its foot packed with stones."""
    rng = rng_for("TutorialBanner")
    pole = Piece("Pole", "Wood", (150, 108, 68), collide="None")
    teal = Piece("Bands", "Wood", TEAL, collide="None")
    stone = Piece("Stones", "Slate", ROCK, collide="None")
    red = Piece("Flag", "Fabric", (206, 72, 66), collide="None")
    cream = Piece("FlagEdge", "Fabric", CREAM, collide="None")
    slime = Piece("Emblem", "Fabric", SLIME, collide="None")
    ink = Piece("Face", "Fabric", INK, collide="None")
    gold = Piece("Gold", "Metal", GOLD, collide="None", variant="Gold")
    rope = Piece("Rope", "Fabric", (222, 196, 144), collide="None")
    green = Piece("Grass", LEAF, (126, 182, 78), collide="None")
    pole.loft([ngon3(0.26, 8, z, k) for z, k in ((-0.8, 1.3), (1.2, 1.15), (6.0, 0.95), (11.2, 0.8))])
    for z in (1.6, 2.1, 9.9):
        teal.loft([ngon3(0.3, 8, zz, k) for zz, k in ((z - 0.13, 1.0), (z - 0.06, 1.15), (z + 0.06, 1.15), (z + 0.13, 1.0))])
    lathe(gold, [(0.16, 11.0), (0.36, 11.35), (0.3, 11.7), (0.12, 11.9)], seg=8, tip=12.5)
    pole.tube([(-2.1, 0.2, 9.35), (2.1, 0.2, 9.35)], [0.13, 0.13], sides=6)
    for s in (-1, 1):
        lathe(gold, [(0.15, 0.0), (0.24, 0.15)], at=(s * 2.1, 0.2, 9.35), rot=(0, s * 90, 0), seg=6, tip=0.45)
        rope.tube([(s * 1.95, 0.2, 9.4), (s * 0.12, 0.12, 10.7)], [0.05, 0.05], sides=4)
    rope_wrap(rope, (0, 0.12), 0.3, 9.25, 9.45, turns=2)
    # the flag hangs in front of the pole, billowing a little; swallow-tailed, with a cream border
    zs = (9.3, 7.8, 6.2, 4.6)
    dy = (0.0, 0.18, 0.06, 0.24)

    def sheet(piece, w, z_in, y_off, tail, t):
        rings = []
        for z, d in zip(zs, dy):
            zz = min(z, 9.3 - z_in) if z == zs[0] else z
            rings.append([(-w, 0.42 + d + y_off, zz), (0, 0.42 + d * 1.35 + y_off, zz), (w, 0.42 + d * 0.8 + y_off, zz), (w, 0.42 + d * 0.8 + y_off - t, zz), (0, 0.42 + d * 1.35 + y_off - t, zz), (-w, 0.42 + d + y_off - t, zz)])
        piece.loft(rings)
        d = dy[-1]
        for s in (-1, 1):
            k = 1.0 if s < 0 else 0.8
            piece.loft([[(s * w, 0.42 + d * k + y_off, zs[-1] + 0.02), (0.0, 0.42 + d * 1.35 + y_off, zs[-1] + 0.02), (0.0, 0.42 + d * 1.35 + y_off - t, zs[-1] + 0.02), (s * w, 0.42 + d * k + y_off - t, zs[-1] + 0.02)]], tip=(s * w * 0.72, 0.42 + d + y_off - t / 2 + 0.1, zs[-1] - tail))

    sheet(cream, 1.75, 0.0, 0.0, 1.75, 0.16)
    sheet(red, 1.45, 0.3, 0.07, 1.25, 0.18)
    with put(T(0, 0.66, 6.75, rot=(-5, 0, -3)), slime, ink):
        pts = [(-0.95, -0.62), (-0.55, -0.75), (0.0, -0.66), (0.55, -0.76), (0.95, -0.62), (0.98, -0.2), (0.8, 0.35), (0.42, 0.72), (0.0, 0.84), (-0.42, 0.72), (-0.8, 0.35), (-0.98, -0.2)]
        slab(slime, pts, -0.14, 0.14)
        slime_face(ink, T(0, 0.14, -0.1, s=(1.0, 0.8, 1.0)), 1.0)
    for k in range(6):
        a = k / 6 * TAU
        s = rng.uniform(0.7, 0.95)
        crag(stone, (math.cos(a) * 0.62, math.sin(a) * 0.62, 0), (s, s, s * 0.8), rng, n=6, turn=a)
    tuft(green, (0.9, 0.7, 0), rng, count=5, h=(0.4, 0.8), w=0.11)
    tuft(green, (-0.9, 0.5, 0), rng, count=4, h=(0.4, 0.7), w=0.11)
    return [pole, teal, stone, red, cream, slime, ink, gold, rope, green]


def scarecrow():
    """A slime-shaped practice dummy: sacking on a post, much mended, in a cooking-pot helmet."""
    rng = rng_for("TutorialScarecrow")
    sack = Piece("Sacking", "Fabric", (150, 196, 118), collide="None", variant="WovenLinen")
    patch = Piece("Patches", "Fabric", (214, 110, 84), collide="None", variant="WovenLinen")
    stitch = Piece("Stitches", "Fabric", INK, collide="None")
    straw = Piece("Straw", "Grass", STRAW, collide="None")
    post = Piece("Post", "Wood", (126, 88, 56), collide="None")
    iron = Piece("Pot", "Metal", (120, 118, 124), collide="None", variant="HammeredSteel")
    white = Piece("Button", "SmoothPlastic", WHITE, collide="None")
    rope = Piece("Rope", "Fabric", (222, 196, 144), collide="None")
    sword = Piece("Sword", "Wood", (218, 176, 114), collide="None")
    grip = Piece("Grip", "Leather", (150, 66, 54), collide="None", variant="GrainLeather")
    post.tube([(0, 0, -0.5), (0.03, 0, 2.4), (0, 0, 4.4)], [0.3, 0.26, 0.22], sides=7)
    post.tube([(-2.35, 0.05, 2.75), (0, 0, 2.62), (2.35, -0.05, 2.9)], [0.17, 0.19, 0.16], sides=6)
    # the body: a slouching slime
    seg = 14
    rings = []
    for k, z in ((1.02, 1.25), (1.68, 1.18), (1.8, 1.55), (1.66, 2.25), (1.38, 2.95), (1.0, 3.55), (0.55, 3.95)):
        rings.append([(math.cos(j / seg * TAU) * k * (1 + (0.06 * math.cos(j * 2.7) if z < 1.6 else 0.02 * math.cos(j * 4.0 + z))), math.sin(j / seg * TAU) * k * 0.92 * (1 + (0.06 * math.cos(j * 2.7) if z < 1.6 else 0)), z + (0.1 * math.cos(j * 2.7) if z < 1.6 else 0)) for j in range(seg)])
    sack.loft(rings, tip=(0.05, 0, 4.1))
    # straw bursting out underneath and at the ends of its arms
    for k in range(16):
        a = k / 16 * TAU
        sprig(straw, (math.cos(a) * 1.2, math.sin(a) * 1.1, 1.32), (math.cos(a) * 0.35, math.sin(a) * 0.35, -1), rng.uniform(0.7, 1.05), 0.46)
    for s in (-1, 1):
        for k in range(6):
            a = k / 6 * TAU
            sprig(straw, (s * 2.2, 0, 2.78 + 0.05 * s), (s * 1.0, math.cos(a) * 0.7, math.sin(a) * 0.7), 0.8, 0.34)
        torus(rope, 0.22, 0.07, at=(s * 2.2, -0.03 * s, 2.8 + 0.06 * s), rot=(0, 90, 0), seg=7, sides=4)
    # a painted bullseye, patches and cross-stitches
    with put(facing((0, 1.6, 1.72), (0, 1, 0.14)), white, patch, stitch):
        for piece, r, y in ((white, 0.5, 0.1), (patch, 0.34, 0.14), (white, 0.16, 0.18)):
            lathe(piece, [(r, -0.3), (r, y)], rot=(-90, 0, 0), seg=12)
    for a, z, w in ((0.35, 2.4, 0.7), (2.75, 1.9, 0.62), (4.2, 2.6, 0.75)):
        r = lerp(1.74, 1.38, (z - 1.6) / 1.4)
        c, s = math.cos(a), math.sin(a) * 0.92
        with put(facing((c * r, s * r, z), (c, s, 0.4), up=(0, 0, 1)), patch, stitch):
            slab(patch, [(-w * 0.55, -w * 0.45), (w * 0.5, -w * 0.55), (w * 0.55, w * 0.5), (-w * 0.5, w * 0.45)], -0.3, 0.07)
            for x, zz, t in ((-w * 0.55, 0, 90), (w * 0.55, 0, 90), (0, w * 0.5, 0), (0, -w * 0.5, 0)):
                stitch.box((0.07, 0.12, 0.26), at=(x, 0.06, zz), rot=(0, t, 0))
    # its face: one button eye, one stitched cross, a lopsided grin
    with put(facing((0, 1.24, 3.02), (0, 1, 0.42)), white, stitch):
        lathe(white, [(0.25, -0.3), (0.25, 0.06), (0.17, 0.11)], at=(0.5, 0, 0.12), rot=(-90, 0, 0), seg=9)
        for dx in (-0.07, 0.07):
            stitch.box((0.07, 0.1, 0.1), at=(0.5 + dx, 0.12, 0.12))
        for t in (45, -45):
            stitch.box((0.12, 0.3, 0.56), at=(-0.5, -0.03, 0.12), rot=(0, t, 0))
        # (the grin follows the belly round: its ends sit further back)
        for k in range(5):
            x = -0.5 + k * 0.25
            z = -0.5 + 0.06 * (k - 2) ** 2
            stitch.box((0.3, 0.3, 0.11), at=(x, 0.02 - 0.035 * (k - 2) ** 2, z), rot=(0, (2 - k) * 16, (2 - k) * 9))
            if k in (1, 3):
                stitch.box((0.1, 0.34, 0.3), at=(x, 0.02 - 0.035, z))
    # the pot on its head, dented and askew
    with put(T(0.12, -0.05, 3.72, rot=(-4, 9, 0)), iron, rope):
        lathe(iron, [(1.12, 0.0), (1.2, 0.06), (1.2, 0.2), (1.02, 0.24), (0.98, 0.7), (0.72, 1.0)], seg=12, tip=1.06)
        torus(iron, 0.3, 0.07, at=(0, 0, 1.08), rot=(90, 0, 0), seg=8, sides=4, arc=(0, math.pi))
    # a practice sword somebody left in it, and the trampled straw underneath
    wood_sword(sword, grip, T(-1.5, 2.15, 4.0, rot=(128, 0, 34)), length=3.4)
    for k in range(18):
        a = k / 18 * TAU + rng.uniform(-0.2, 0.2)
        r = rng.uniform(0.5, 1.4)
        blade(straw, (math.cos(a) * r, math.sin(a) * r, 0.0), math.degrees(a) + rng.uniform(-50, 50), rng.uniform(0.6, 1.0), rng.uniform(0.15, 0.35), 0.12)
    return [sack, patch, stitch, straw, post, iron, white, rope, sword, grip]


def pond():
    """A little pond, 8 x 6, with lilies and a frog. The water is at z 0.3."""
    rng = rng_for("TutorialPond")
    water = Piece("Water", "Glass", (84, 170, 196), collide="None", transparency=0.3)
    bed = Piece("Bed", "Slate", (44, 96, 104), collide="None")
    stone = Piece("Stones", "Slate", (172, 164, 154), collide="None")
    stone2 = Piece("StonesDark", "Slate", ROCK_DARK, collide="None")
    pad = Piece("Lilies", LEAF, (104, 170, 78), collide="None")
    pink = Piece("LilyFlowers", "SmoothPlastic", (248, 170, 196), collide="None")
    gold = Piece("LilyHearts", "SmoothPlastic", YELLOW, collide="None")
    green = Piece("Reeds", LEAF, (122, 172, 76), collide="None")
    brown = Piece("ReedHeads", "Fabric", (124, 82, 52), collide="None")
    frog_ = Piece("Frog", "SmoothPlastic", (126, 204, 84), collide="None")
    ink = Piece("FrogEyes", "SmoothPlastic", INK, collide="None")
    cream = Piece("FrogBelly", "SmoothPlastic", (232, 240, 190), collide="None")
    n = 18

    def shore(k, r):
        a = k / n * TAU
        w = 1 + 0.1 * math.cos(2 * a + 0.6) + 0.07 * math.cos(3 * a)
        return math.cos(a) * 3.55 * r * w, math.sin(a) * 2.5 * r * w

    bed.loft([[(*shore(k, r), z) for k in range(n)] for r, z in ((1.05, -0.5), (1.04, 0.06))])
    water.loft([[(*shore(k, r), z) for k in range(n)] for r, z in ((1.0, 0.14), (1.02, 0.3))])
    for k in range(22):
        a = k / 22 * TAU
        w = 1 + 0.1 * math.cos(2 * a + 0.6) + 0.07 * math.cos(3 * a)
        x, y = math.cos(a) * 3.8 * w, math.sin(a) * 2.75 * w
        s = rng.uniform(0.7, 1.1)
        crag(stone if k % 3 else stone2, (x, y, -0.05), (s * 1.2, s, s * rng.uniform(0.5, 0.75)), rng, n=6, turn=a)
    # lily pads (notched) and flowers
    for x, y, r, turn in ((-1.5, 0.7, 0.62, 0.4), (-0.6, 1.2, 0.46, 2.0), (1.5, -0.5, 0.66, 3.2), (0.8, -1.1, 0.44, 5.0), (-2.1, -0.5, 0.5, 1.2), (1.9, 0.7, 0.42, 4.2)):
        pts = [(x, y)] + [(x + math.cos(turn + lerp(0.25, TAU - 0.25, k / 9)) * r, y + math.sin(turn + lerp(0.25, TAU - 0.25, k / 9)) * r) for k in range(10)]
        pad.loft([[(px, py, 0.24) for px, py in pts], [(px, py, 0.38 + 0.03 * (j % 2)) for j, (px, py) in enumerate(pts)]])
    for x, y, r in ((-1.45, 0.62, 0.4), (0.82, -1.05, 0.32)):
        for layer, (cup, k) in enumerate(((0.35, 1.0), (0.9, 0.7))):
            bloom(pink, gold if layer else None, (x, y, 0.5 + layer * 0.06), (0.1, 0.1, 1), r * k, rng, petals=7, cup=cup, notch=0.66)
    # rushes at the back
    for x, y in ((-2.7, -2.2), (-2.1, -2.6), (2.6, -2.1)):
        tuft(green, (x, y, 0), rng, count=5, h=(1.4, 2.6), w=0.14, spread_r=0.4, lean=(0.2, 0.6))
        green.tube([(x + 0.1, y, -0.1), (x + 0.2, y - 0.1, 3.0)], [0.07, 0.05], sides=4)
        lathe_at(brown, frame((x + 0.17, y - 0.07, 2.3), (0.04, -0.03, 1)), [(0.1, -0.05), (0.18, 0.06), (0.18, 0.6)], seg=6, tip=0.75)
    # the frog, on the big stone at the front
    crag(stone, (2.7, 2.3, -0.05), (1.7, 1.4, 0.95), rng, n=7, top=0.75, tilt=0.03)
    with put(T(2.65, 2.35, 0.86, rot=(0, 0, 18), s=1.15), frog_, ink, cream):
        lathe(frog_, [(0.34, 0.0), (0.48, 0.18), (0.4, 0.42), (0.24, 0.56)], seg=9, squash=(1.0, 0.9), tip=0.6)
        frog_.loft([[(x, y, z) for x, y in ((-0.36, 0.1), (0.36, 0.1), (0.3, 0.52), (-0.3, 0.52))] for z in (0.34, 0.48)])
        frog_.loft([[(x, y, z) for x, y in ((-0.34, 0.06), (0.34, 0.06), (0.28, 0.5), (-0.28, 0.5))] for z in (0.5, 0.66)])
        ink.box((0.5, 0.06, 0.035), at=(0, 0.49, 0.49))
        cream.ball(0.3, at=(0, 0.24, 0.26), subdiv=1, squash=(1, 0.75, 0.8))
        for s in (-1, 1):
            frog_.ball(0.16, at=(s * 0.24, 0.3, 0.72), subdiv=1)
            ink.ball(0.085, at=(s * 0.26, 0.42, 0.76), subdiv=1)
            frog_.tube([(s * 0.3, -0.1, 0.22), (s * 0.62, 0.12, 0.3), (s * 0.6, -0.1, 0.04), (s * 0.72, 0.34, 0.04)], [0.16, 0.14, 0.09, 0.1], sides=5)
            frog_.tube([(s * 0.22, 0.28, 0.2), (s * 0.3, 0.44, 0.03)], [0.1, 0.09], sides=5)
    tuft(green, (3.4, 1.2, 0), rng, count=5, h=(0.5, 0.9), w=0.12)
    tuft(green, (-3.2, 1.9, 0), rng, count=5, h=(0.5, 0.9), w=0.12)
    return [water, bed, stone, stone2, pad, pink, gold, green, brown, frog_, ink, cream]


def beehive():
    """A straw skep on a stand under a little roof, with a honey jar and three bees."""
    rng = rng_for("TutorialBeehive")
    oak = Piece("Stand", "Wood", (126, 88, 56), collide="None")
    straw = Piece("Skep", "Fabric", (226, 182, 98), collide="None", variant="WovenLinen")
    band = Piece("Coils", "Fabric", (190, 140, 72), collide="None")
    hole = Piece("Door", "SmoothPlastic", (58, 40, 34), collide="None")
    roof = Piece("Roof", "RoofShingles", TERRACOTTA, collide="None")
    honey = Piece("Honey", "SmoothPlastic", (246, 172, 52), collide="None")
    cloth = Piece("Cloth", "Fabric", (214, 84, 72), collide="None")
    bee = Piece("Bees", "SmoothPlastic", (250, 204, 72), collide="None")
    ink = Piece("Stripes", "SmoothPlastic", INK, collide="None")
    wing = Piece("Wings", "Glass", WHITE, collide="None", transparency=0.3)
    green = Piece("Grass", LEAF, (126, 182, 78), collide="None")
    petal = Piece("Flowers", "SmoothPlastic", VIOLET, collide="None")
    # the stand: four splayed legs, a top and a landing step
    for sx in (-1, 1):
        for sy in (-1, 1):
            oak.tube([(sx * 1.35, sy * 1.0, -0.2), (sx * 1.05, sy * 0.75, 1.9)], [0.17, 0.15], sides=5)
        oak.tube([(sx * 1.2, -0.85, 0.9), (sx * 1.2, 0.85, 0.9)], [0.11, 0.11], sides=4)
        oak.tube([(sx * 1.15, -1.0, 1.9), (sx * 1.15, -1.1, 5.1)], [0.15, 0.13], sides=5)
        oak.tube([(sx * 1.15, -1.06, 4.0), (sx * 1.15, 0.3, 5.0)], [0.1, 0.1], sides=4)
    for k in range(3):
        slat(oak, (3.2, 0.78, 0.22), (0, -0.8 + k * 0.8, 1.98), rng, tilt=0.5, c=0.04)
    oak.box((2.6, 0.14, 0.4), at=(0, -1.12, 4.6))
    # the skep: coils of straw, each a fat ring
    prof = [(0.8, 2.0)]
    for k in range(7):
        t = k / 6
        r = 1.12 * math.cos(t * 1.15) ** 0.62
        z = 2.12 + t * 1.95
        prof += [(r * 1.02, z + 0.06), (r * 0.94, z + 0.27)]
    lathe(straw, prof, seg=12, tip=4.46)
    lathe(band, [(0.12, 4.32), (0.17, 4.5), (0.1, 4.68)], seg=6)
    for t in (0.0, 0.5):
        r = 1.12 * math.cos(t * 1.15) ** 0.62
        torus(band, r * 1.0, 0.09, at=(0, 0, 2.12 + t * 1.95 + 0.32), seg=12, sides=4)
    with put(facing((0, 0.98, 2.22), (0, 1, 0.1)), hole, oak):
        slab(hole, round_arch(0.5, 0.62, n=4), -0.3, 0.2)
        slab(oak, [(-0.5, -0.1), (0.5, -0.1), (0.5, 0.0), (-0.5, 0.0)], -0.2, 0.55)
    # the roof
    for s in (-1, 1):
        for row in range(2):
            x0, z0 = s * lerp(1.9, 0.0, row * 0.48), lerp(4.75, 5.75, row * 0.48)
            x1, z1 = s * lerp(1.9, 0.0, row * 0.48 + 0.56), lerp(4.75, 5.75, row * 0.48 + 0.56)
            for k in range(4):
                y0, y1 = lerp(-1.7, 1.5, k / 4) + 0.025, lerp(-1.7, 1.5, (k + 1) / 4) - 0.025
                d = rng.uniform(-0.05, 0.08)
                lift = 0.1 + 0.025 * ((k + row) % 2) + 0.06 * row
                roof.loft([[(x0 + s * d, y, z0 - d * 0.5 + lift - 0.12 - 0.1 * row), (x0 + s * d, y, z0 - d * 0.5 + lift + 0.1), (x1, y, z1 + lift + 0.06), (x1, y, z1 + lift - 0.16)] for y in (y0, y1)])
    for s in (-1, 1):
        oak.loft([[(s * 1.75, y, 4.68), (s * 1.75, y, 4.82), (0, y, 5.76), (0, y, 5.6)] for y in (-1.55, 1.35)])
    oak.box((0.36, 3.4, 0.24), at=(0, -0.1, 5.98))
    # a honey jar with a cloth lid, and a dripper
    lathe(honey, [(0.3, 0), (0.42, 0.12), (0.4, 0.5), (0.3, 0.62)], at=(1.2, 0.75, 2.08), seg=8)
    lathe(cloth, [(0.44, 0.55), (0.34, 0.7), (0.3, 0.8)], at=(1.2, 0.75, 2.08), seg=8)
    # bees
    for x, y, z, yaw in ((0.9, 1.9, 3.3, 30), (-1.4, 1.5, 2.9, -50), (-0.5, 1.8, 4.1, 110)):
        with put(T(x, y, z, rot=(0, 8, yaw)), bee, ink, wing):
            lathe(bee, [(0.1, -0.3), (0.2, -0.14), (0.21, 0.1), (0.13, 0.28)], rot=(-90, 0, 0), seg=7, tip=0.34)
            for yy, r in ((-0.1, 0.222), (0.08, 0.228)):
                lathe(ink, [(r, yy - 0.045), (r, yy + 0.045)], rot=(-90, 0, 0), seg=7)
            ink.box((0.22, 0.08, 0.08), at=(0, 0.29, 0.03))
            for s in (-1, 1):
                sprig(wing, (s * 0.08, 0.0, 0.16), (s * 0.8, -0.35, 0.7), 0.42, 0.28)
    tuft(green, (-1.4, 1.0, 0), rng, count=5, h=(0.5, 0.9), w=0.12)
    flower_clump(green, [petal], None, (1.5, 1.2, 0), 5, rng, r=0.6, h=(0.5, 0.9), size=0.26)
    flower_clump(green, [petal], None, (-1.2, 1.3, 0), 3, rng, r=0.4, h=(0.5, 0.8), size=0.24)
    return [oak, straw, band, hole, roof, honey, cloth, bee, ink, wing, green, petal]


def well():
    """A stone well with a shingled roof, a windlass and a bucket."""
    rng = rng_for("TutorialWell")
    stone = Piece("Stone", "Cobblestone", STONE, collide="None")
    trim = Piece("Cap", "Limestone", LIMESTONE, collide="None")
    dark = Piece("StoneDark", "Slate", ROCK_DARK, collide="None")
    water = Piece("Water", "Glass", (70, 150, 180), collide="None", transparency=0.2)
    oak = Piece("Frame", "Wood", OAK, collide="None")
    wood = Piece("Wood", "WoodPlanks", (172, 126, 80), collide="None")
    roof = Piece("Roof", "RoofShingles", NAVY, collide="None")
    rope = Piece("Rope", "Fabric", (222, 196, 144), collide="None")
    iron = Piece("Iron", "Metal", IRON, collide="None", variant="BlackSteel")
    green = Piece("Moss", LEAF, MOSS, collide="None")
    petal = Piece("Flowers", "SmoothPlastic", PINK, collide="None")
    n = 12

    def circ(r, z, k=0.0):
        return [(math.cos((j + k) / n * TAU) * r, math.sin((j + k) / n * TAU) * r, z) for j in range(n)]

    hoop(stone, [circ(2.15, -0.4), circ(2.0, 2.2), circ(1.45, 2.2), circ(1.45, -0.4)])
    hoop(trim, [circ(2.4, -0.55), circ(2.36, 0.24), circ(2.1, 0.36), circ(1.8, 0.2), circ(1.8, -0.55)])
    # cap stones, each its own block
    for k in range(n):
        a0, a1 = (k + 0.04) / n * TAU, (k + 0.96) / n * TAU
        h = 2.5 + rng.uniform(-0.04, 0.06)
        sec = []
        for a in (a0, a1):
            c, s = math.cos(a), math.sin(a)
            sec.append([(c * 1.36, s * 1.36, 2.12), (c * 2.16, s * 2.16, 2.12), (c * 2.16, s * 2.16, h - 0.08), (c * 2.06, s * 2.06, h), (c * 1.44, s * 1.44, h), (c * 1.36, s * 1.36, h - 0.08)])
        trim.loft(sec)
    # stones standing proud of the wall
    for k in range(10):
        a = (k * 2.4) % TAU
        z = 0.65 + (k % 3) * 0.55
        c, s = math.cos(a), math.sin(a)
        cbox(dark, (0.35, rng.uniform(0.6, 0.85), 0.4), at=(c * lerp(2.1, 2.0, z / 2.2), s * lerp(2.1, 2.0, z / 2.2), z), rot=(0, 0, math.degrees(a)), c=0.06)
    water.loft([circ(1.5, 0.3), circ(1.5, 1.0)])
    # posts, the roof and the windlass
    for s in (-1, 1):
        oak.loft([[(s * 1.78 + x, y, z) for x, y in ((-0.2, -0.24), (0.2, -0.24), (0.2, 0.24), (-0.2, 0.24))] for z in (2.2, 6.15)])
        oak.tube([(s * 1.78, 0.1, 5.2), (s * 1.78, 1.2, 6.0)], [0.13, 0.13], sides=4)
        oak.tube([(s * 1.78, -0.1, 5.2), (s * 1.78, -1.2, 6.0)], [0.13, 0.13], sides=4)
        oak.box((0.44, 3.2, 0.3), at=(s * 1.78, 0, 6.2))
        wood.loft([[(s * 1.78 + dx, -1.25, 6.3), (s * 1.78 + dx, 1.25, 6.3), (s * 1.78 + dx, 0, 7.45)] for dx in (-0.1, 0.1)])
    oak.box((5.0, 0.34, 0.34), at=(0, 0, 7.36))
    for s in (-1, 1):
        oak.loft([[(x, s * 1.85, 6.06), (x, s * 1.85, 6.2), (x, 0, 7.62), (x, 0, 7.46)] for x in (-2.5, 2.5)])
        for row in range(3):
            t0 = row * 0.31
            for k in range(6):
                xa, xb = lerp(-2.65, 2.65, k / 6) + 0.025, lerp(-2.65, 2.65, (k + 1) / 6) - 0.025
                d = rng.uniform(-0.06, 0.08)
                if s == 1 and row == 1 and k == 4:
                    continue  # one shingle is missing
                y0, z0 = lerp(2.0, 0, t0) + d, lerp(6.1, 7.66, t0) - d * 0.78
                y1, z1 = lerp(2.0, 0, t0 + 0.38), lerp(6.1, 7.66, t0 + 0.38)
                lift = 0.1 + 0.025 * ((k + row) % 2) + 0.04 * row
                roof.loft([[(x, s * y0, z0 + lift - 0.1 - 0.04 * row), (x, s * y0, z0 + lift + 0.1), (x, s * y1, z1 + lift + 0.05), (x, s * y1, z1 + lift - 0.12)] for x in (xa, xb)])
    oak.box((5.5, 0.5, 0.26), at=(0, 0, 7.88))
    wood.cyl(0.32, 0.32, 3.3, at=(-1.65, 0, 4.7), rot=(0, 90, 0), segments=8)
    for k in range(6):
        torus(rope, 0.36, 0.075, at=(-0.45 + k * 0.17, 0, 4.7), rot=(0, 90, 0), seg=8, sides=4)
    iron.tube([(1.9, 0, 4.7), (2.45, 0, 4.7), (2.45, 0.75, 4.35), (2.95, 0.75, 4.35)], [0.09, 0.09, 0.09, 0.09], sides=5)
    rope.tube([(0.1, 0.34, 4.7), (0.1, 0.36, 3.5)], [0.06, 0.06], sides=4)
    # the bucket, hanging over the well
    torus(iron, 0.46, 0.05, at=(0.1, 0.36, 3.02), rot=(90, 0, 70), seg=8, sides=4, arc=(0, math.pi))
    with put(T(0.1, 0.36, 2.15), wood, iron, water):
        hoop(wood, [[(math.cos(j / 9 * TAU) * r, math.sin(j / 9 * TAU) * r, z) for j in range(9)] for r, z in ((0.42, 0.0), (0.54, 0.9), (0.44, 0.9), (0.34, 0.1))])
        lathe(wood, [(0.4, 0.02), (0.4, 0.14)], seg=9)
        for z, r in ((0.2, 0.46), (0.68, 0.525)):
            lathe_band(iron, r, z, 0.06, 9)
    # a second bucket on the ground, and moss and flowers round the foot
    with put(T(2.75, 1.35, 0, rot=(0, 0, 30)), wood, iron, water):
        hoop(wood, [[(math.cos(j / 9 * TAU) * r, math.sin(j / 9 * TAU) * r, z) for j in range(9)] for r, z in ((0.5, 0.0), (0.64, 1.05), (0.53, 1.05), (0.42, 0.1))])
        lathe(water, [(0.46, 0.4), (0.53, 0.82)], seg=9)
        for z, r in ((0.24, 0.55), (0.8, 0.62)):
            lathe_band(iron, r, z, 0.07, 9)
    for a, z, w in ((0.6, 0.3, 0.9), (2.4, 0.5, 1.1), (3.6, 0.3, 0.8), (5.0, 1.6, 0.8)):
        c, s = math.cos(a), math.sin(a)
        moss_pad(green, (c * 2.1, s * 2.1, z), w, w * 1.2, 0.2, rng, seg=8, sink=0.35, axis=(c, s, 0.35))
    for a in (0.9, 2.0, 4.1, 5.4):
        tuft(green, (math.cos(a) * 2.5, math.sin(a) * 2.5, 0), rng, count=5, h=(0.45, 0.85), w=0.12)
    flower_clump(green, [petal], None, (-1.9, 1.9, 0), 5, rng, r=0.6, h=(0.4, 0.8), size=0.26)
    return [stone, trim, dark, water, oak, wood, roof, rope, iron, green, petal]


def lathe_band(piece, r, z, half, seg):
    """A hoop round a bucket (an open band with thickness)."""
    hoop(piece, [[(math.cos(j / seg * TAU) * q, math.sin(j / seg * TAU) * q, zz) for j in range(seg)] for q, zz in ((r + 0.04, z - half), (r + 0.04, z + half), (r - 0.08, z + half), (r - 0.08, z - half))])


# =============================================================================== far away


def hill(seed):
    """A background hill about 90 wide, stepped in three greens, with trees, rocks and sheep."""

    def make():
        rng = rng_for("TutorialHill", seed)
        dark = Piece("HillLow", "Grass", (88, 146, 66), collide="None")
        mid = Piece("HillMid", "Grass", (110, 168, 72), collide="None")
        light = Piece("HillTop", "Grass", (142, 192, 86), collide="None")
        trunk = Piece("Trunks", "Wood", BARK_DARK, collide="None")
        leaf = Piece("Trees", LEAF, (76, 136, 64), collide="None")
        leaf2 = Piece("TreeTops", LEAF, LEAF_LIGHT, collide="None")
        path = Piece("Track", "Ground", PATH, collide="None")
        wool = Piece("Sheep", "SmoothPlastic", WHITE, collide="None")
        face = Piece("SheepFaces", "SmoothPlastic", INK, collide="None")
        rock_ = Piece("Rocks", "Slate", ROCK, collide="None")
        humps = {
            1: [(-18, 0, 30, 17, 15.0), (14, -2, 33, 18, 21.0), (36, 3, 16, 12, 10.0)],
            2: [(-30, 2, 17, 13, 11.0), (-6, -1, 30, 17, 17.5), (26, 0, 23, 15, 14.0)],
        }[seed]
        n = 18
        tops = []
        for hx, hy, rx, ry, h in humps:
            v = [1 + 0.07 * math.cos(2 * k / n * TAU + hx) + 0.05 * math.cos(5 * k / n * TAU + hy) + rng.uniform(-0.03, 0.03) for k in range(n)]
            w = [rng.uniform(-0.05, 0.05) for _ in range(n)]

            def ring(q, z, rag=0.0):
                return [(hx + math.cos(k / n * TAU) * rx * q * v[k], hy + math.sin(k / n * TAU) * ry * q * v[k], h * (z + w[k] * rag) if z > 0 else z) for k in range(n)]

            dark.loft([ring(1.1, -4.0), ring(1.0, 0.02), ring(0.9, 0.24), ring(0.78, 0.36), ring(0.6, 0.42)], tip=(hx, hy, h * 0.45))
            mid.loft([ring(0.7, 0.3), ring(0.79, 0.36, 1), ring(0.765, 0.43, 1), ring(0.62, 0.64), ring(0.52, 0.72), ring(0.4, 0.76)], tip=(hx, hy, h * 0.8))
            light.loft([ring(0.4, 0.64), ring(0.53, 0.7, 1), ring(0.505, 0.78, 1), ring(0.34, 0.92)], tip=(hx, hy, h))
            tops.append((hx, hy, rx, ry, h))

        prof = [(0.0, 1.0), (0.34, 0.92), (0.505, 0.78), (0.53, 0.7), (0.62, 0.64), (0.765, 0.43), (0.79, 0.36), (0.9, 0.24), (1.0, 0.0)]

        def height(x, y):
            best = 0.0
            for hx, hy, rx, ry, h in tops:
                q = math.hypot((x - hx) / rx, (y - hy) / ry)
                for (q0, z0), (q1, z1) in zip(prof, prof[1:]):
                    if q0 <= q <= q1:
                        best = max(best, h * lerp(z0, z1, (q - q0) / (q1 - q0)))
            return best

        def on(i, a, q):
            # a spot on hump i: q of the way out, at angle a; with the height of the ground there
            hx, hy, rx, ry, h = tops[i]
            x, y = hx + math.cos(a) * rx * q, hy + math.sin(a) * ry * q
            return x, y, height(x, y)

        trees = {
            1: [(0, 1.4, 0.15, 2.6), (0, 2.5, 0.64, 2.3), (0, 0.9, 0.85, 2.2), (1, 1.9, 0.12, 3.0), (1, 1.2, 0.3, 2.4), (1, 2.6, 0.82, 2.6), (1, 0.5, 0.85, 2.4), (2, 1.2, 0.2, 2.3)],
            2: [(0, 1.7, 0.15, 2.5), (1, 1.5, 0.1, 3.0), (1, 2.4, 0.4, 2.4), (1, 2.0, 0.86, 2.4), (1, 0.8, 0.82, 2.4), (2, 1.4, 0.14, 2.7), (2, 0.9, 0.84, 2.3), (2, 2.4, 0.42, 2.2)],
        }[seed]
        for k, (i, a, q, r) in enumerate(trees):
            x, y, z = on(i, a, q)
            if k % 3 == 2:
                mini_pine(trunk, leaf, leaf2, (x, y, z), r * 3.4, rng, tiers=3)
            else:
                mini_round(trunk, leaf, leaf2, (x, y, z), r, rng, tall=rng.uniform(0.9, 1.2))
        # a track up the front of the tallest hump
        i = max(range(len(tops)), key=lambda j: tops[j][4])
        pts = []
        for k in range(25):
            t = k / 24
            a = math.pi / 2 + math.sin(t * 7.5) * (0.3 if seed == 2 else 0.24) + (0.0 if seed == 2 else -0.12)
            x, y, z = on(i, a, lerp(1.0, 0.3, t))
            pts.append((x, y, z + 0.3))
        rings = []
        for k, p in enumerate(pts):
            w = lerp(1.5, 0.8, k / 24)
            rings.append([(p[0] - w, p[1], p[2] - 1.4), (p[0] - w, p[1] + 0.1, p[2] + 0.1), (p[0] + w, p[1] + 0.1, p[2] + 0.1), (p[0] + w, p[1], p[2] - 1.4)])
        path.loft(rings)
        # sheep
        for i_, a, q, yaw in (((0, 1.5, 0.66, 20), (0, 1.75, 0.7, 70), (0, 1.3, 0.72, -30), (1, 1.1, 0.64, 10), (2, 1.6, 0.6, 50)) if seed == 1 else ((1, 1.35, 0.66, 40), (1, 1.15, 0.68, -20), (2, 1.8, 0.62, 80), (2, 1.6, 0.66, 10))):
            x, y, z = on(i_, a, q)
            with put(T(x, y, z + 0.5, rot=(0, 0, yaw), s=1.25), wool, face):
                lathe(wool, [(0.55, 0.1), (0.9, 0.45), (0.8, 0.95)], seg=7, squash=(1.35, 1.0), tip=1.25)
                face.loft([[(1.0, -0.26, 0.5), (1.0, 0.26, 0.5), (1.0, 0.22, 1.05), (1.0, -0.22, 1.05)], [(1.62, -0.18, 0.4), (1.62, 0.18, 0.4), (1.6, 0.16, 0.75), (1.6, -0.16, 0.75)]])
                for lx in (-0.6, 0.6):
                    for ly in (-0.36, 0.36):
                        face.box((0.2, 0.2, 0.7), at=(lx, ly, 0.05))
        for i_, a, q, s in ((0, 1.2, 0.95, 3.2), (1, 2.1, 0.96, 3.8), (1, 0.9, 0.7, 2.4), (2, 1.9, 0.95, 2.6)):
            x, y, z = on(i_, a, q)
            crag(rock_, (x, y, z - 1.0), (s * 1.3, s, s + 0.6), rng, n=6)
        return [dark, mid, light, trunk, leaf, leaf2, path, wool, face, rock_]

    return make


def cloud(seed):
    """A puffy cloud about 30 wide, flat underneath. Origin at its middle, on its flat side."""

    def make():
        rng = rng_for("TutorialCloud", seed)
        white = Piece("Cloud", "SmoothPlastic", (255, 255, 255), collide="None")
        shade = Piece("CloudShade", "SmoothPlastic", (222, 234, 248), collide="None")
        balls = {
            1: [(-10.5, 0.4, 3.6, 2.6), (-5.0, -0.6, 5.4, 4.6), (1.4, 0.3, 6.6, 6.4), (7.2, -0.3, 5.2, 4.2), (11.6, 0.5, 3.4, 2.3)],
            2: [(-11.0, -0.3, 4.2, 3.2), (-4.6, 0.4, 5.8, 5.4), (2.2, -0.5, 5.0, 3.9), (7.4, 0.4, 5.8, 5.0), (12.2, -0.2, 3.0, 2.1)],
        }[seed]
        seg = 9
        for x, y, r, h in balls:
            ph = rng.uniform(0, TAU)

            def ring(q, z):
                return [(x + math.cos(ph + k / seg * TAU) * r * q * (1 + 0.05 * math.cos(k * 2.3 + x)), y + math.sin(ph + k / seg * TAU) * r * q * 0.82, z) for k in range(seg)]

            white.loft([ring(0.9, 0.1), ring(1.04, h * 0.28), ring(0.94, h * 0.6), ring(0.6, h * 0.88)], tip=(x, y, h))
            shade.loft([ring(0.6, -0.75), ring(0.86, -0.4), ring(0.96, 0.35)])
        return [white, shade]

    return make


# =============================================================================== the list

MODELS = {
    "TutorialGround": ground,
    "TutorialFence": fence,
    "TutorialPost": fence_end,
    "TutorialGate": gate,
    "TutorialSign": sign,
    "TutorialRack": rack,
    "TutorialTarget": target,
    "TutorialHay": hay,
    "TutorialCart": cart,
    "TutorialCampfire": campfire,
    "TutorialTent": tent,
    "TutorialBanner": banner,
    "TutorialScarecrow": scarecrow,
    "TutorialPond": pond,
    "TutorialBeehive": beehive,
    "TutorialWell": well,
    "TutorialHill1": hill(1),
    "TutorialHill2": hill(2),
    "TutorialCloud1": cloud(1),
    "TutorialCloud2": cloud(2),
}

POINTS = {
    "TutorialGate": {"PanelFront": (0.0, 0.22, 8.6), "PanelBack": (0.0, -0.22, 8.6)},
    "TutorialSign": {"Panel": (0.0, 0.28, 4.2)},
}

COLLIDERS = {
    "TutorialFence": [dict(at=(0, 0, 1.9), size=(10.6, 0.9, 3.8), yaw=0)],
    "TutorialPost": [dict(at=(0, 0, 2.2), size=(1.0, 1.0, 4.4), yaw=0)],
    "TutorialGate": [dict(at=(-6.1, 0, 5.5), size=(2.2, 2.2, 11.0), yaw=0), dict(at=(6.1, 0, 5.5), size=(2.2, 2.2, 11.0), yaw=0)],
    "TutorialSign": [dict(at=(0, 0.1, 3.0), size=(6.4, 0.9, 6.0), yaw=0)],
    "TutorialRack": [dict(at=(0, 0.1, 2.4), size=(6.6, 2.4, 4.8), yaw=0)],
    "TutorialTarget": [dict(at=(0, -0.2, 2.6), size=(3.8, 1.8, 5.2), yaw=0)],
    "TutorialHay": [dict(at=(0, 0, 0.75), size=(6.2, 2.0, 1.5), yaw=0), dict(at=(0.1, 0, 2.25), size=(2.9, 1.7, 1.5), yaw=12)],
    "TutorialCart": [dict(at=(0, 0, 1.9), size=(6.0, 5.4, 3.8), yaw=0)],
    "TutorialCampfire": [dict(at=(0, 0, 0.4), size=(3.8, 3.8, 0.8), yaw=0), dict(at=(0.2, -3.7, 0.5), size=(3.7, 1.1, 1.0), yaw=6)],
    "TutorialTent": [dict(at=(-3.75, 0, 1.2), size=(1.3, 10.0, 2.4), yaw=0), dict(at=(3.75, 0, 1.2), size=(1.3, 10.0, 2.4), yaw=0), dict(at=(0, -4.8, 2.5), size=(7.0, 0.5, 5.0), yaw=0)],
    "TutorialBanner": [dict(at=(0, 0, 5.5), size=(1.4, 1.4, 11.0), yaw=0)],
    "TutorialScarecrow": [dict(at=(0, 0, 2.4), size=(3.0, 3.0, 4.8), yaw=0)],
    "TutorialPond": [dict(at=(0, 0, 0.3), size=(7.4, 5.2, 0.6), yaw=0)],
    "TutorialBeehive": [dict(at=(0, -0.1, 2.4), size=(3.2, 2.4, 4.8), yaw=0)],
    "TutorialWell": [dict(at=(0, 0, 1.25), size=(4.3, 4.3, 2.5), yaw=0), dict(at=(-1.78, 0, 4.3), size=(0.5, 0.6, 3.8), yaw=0), dict(at=(1.78, 0, 4.3), size=(0.5, 0.6, 3.8), yaw=0)],
}
