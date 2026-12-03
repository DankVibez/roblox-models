"""The intro's bedroom at night: his gaming corner, her cosy side, and the garden outside the window.

ROOM COORDINATES: every model inside the room (RoomShell .. RoomClutter) and RoomGarden is modelled
where it stands, so they all go at the room's one CFrame. Room-local Roblox (x, y, z) is Blender
(x, -z, y): the window wall is at +Y, the bed's headboard and the door are at -Y, the floor's top is
at z = 2.25. The exceptions have origins of their own: RoomPhone (its centre, screen on +Y),
RoomHouseA/B, RoomStreetLamp and RoomCloudNight (ground centre, front +Y) and RoomMoon (its centre).

Fixed facts the cutscenes rely on: the monitor's screen is the 4.36 x 2.42 rectangle centred
(-4.5, 10.335, 7.67) facing -Y (the game's own part sits there); the chair turns about (-4.5, 5.11);
the bed's sheet is at z 3.9 where she sits (0.55, -7.1).

Two pieces never share a face's plane: overlaps are buried or 0.03 apart (blender/clipcheck.py).
"""

import math

from mathutils import Matrix, Vector

from dungeon_crypt import T, bar, cbox, hoop, inset, lathe, ngon, plate, rect, ribbon, slab, sweep, torus
from dungeon_crypt import put as _put
from dungeon_hollow import hull, lerp, spline, sup
from lowpoly import Piece, euler, rng_for

TAU = math.tau

# the room (Blender axes)
F = 2.25  # floor top
XW, YB, YF, ZC = 13.8, -10.9, 11.4, 16.2  # inside faces of the walls, underside of the ceiling
WIN = (1.0, 8.0, 5.55, 12.05)  # the window opening
DOOR_X, DOOR_W, DOOR_TOP = -9.5, 3.6, F + 7.4
SCREEN = (-4.5, 10.335, 7.67)
DESK_Z = 5.45

SAGE, SAGE_LIGHT = (150, 174, 146), (166, 189, 160)
CREAM, WHITE = (238, 228, 206), (250, 244, 232)
OAK, HONEY, WEATHERED = (92, 62, 42), (168, 118, 70), (138, 112, 86)
FLOOR_A, FLOOR_B, FLOOR_C = (150, 98, 60), (132, 84, 52), (166, 112, 70)
TERRACOTTA, TERRA_LIGHT = (176, 74, 56), (198, 96, 70)
NAVY, NAVY_DARK = (54, 78, 120), (42, 62, 100)
BRASS, IRON = (226, 180, 72), (48, 46, 52)
TEAL, TEAL_LIGHT = (44, 118, 120), (96, 170, 164)
RED, CANVAS = (196, 60, 58), (240, 230, 210)
LEAF, LEAF_DARK, LEAF_LIGHT = (88, 150, 66), (66, 124, 58), (124, 178, 78)
PINK, YELLOW, PETAL, VIOLET = (238, 130, 160), (250, 208, 84), (246, 242, 234), (164, 120, 214)
MUSTARD = (222, 164, 70)
GLOW = (255, 214, 140)
PANE = (96, 150, 190)
BLACK, GREY = (34, 34, 40), (74, 74, 84)
SLIME = (108, 206, 96)
CYAN, MAGENTA = (60, 214, 255), (255, 70, 190)


# =============================================================================== shape helpers


def _icosphere(subdiv):
    g = (1 + math.sqrt(5)) / 2
    verts = [Vector(v).normalized() for v in ((-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1))]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(subdiv - 1):
        mids, out = {}, []

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in mids:
                mids[key] = len(verts)
                verts.append((verts[a] + verts[b]).normalized())
            return mids[key]

        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            out += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = out
    return verts, faces


ICO = {1: _icosphere(1), 2: _icosphere(2)}


class RoomPiece(Piece):
    """A Piece whose ball() builds its faces directly (bmesh's own icosphere operator renews every
    vertex handle, which put() relies on)."""

    def ball(self, radius, at=(0, 0, 0), squash=(1, 1, 1), subdiv=2, rot=(0, 0, 0)):
        m = Matrix.Translation(at) @ euler(rot) @ Matrix.Diagonal((*squash, 1.0))
        verts, faces = ICO[subdiv]
        new = [self.bm.verts.new(m @ (v * radius)) for v in verts]
        for f in faces:
            self.bm.faces.new([new[i] for i in f])
        return new


def P(name, material, color, **kw):
    kw.setdefault("collide", "None")
    return RoomPiece(name, material, color, **kw)


def put(m, *pieces):
    """Everything added to these pieces inside the block is moved by `m` (each once)."""
    return _put(m, *dict.fromkeys(pieces))


def wall(side, u=0.0, z=0.0, out=0.0):
    """Stands on a wall: local +Y points out into the room, X runs along it, u is the world
    coordinate along the wall."""
    if side == "back":
        return T(u, YB + out, z)
    if side == "front":
        return T(u, YF - out, z, rot=(0, 0, 180))
    if side == "left":
        return T(-XW + out, u, z, rot=(0, 0, -90))
    return T(XW - out, u, z, rot=(0, 0, 90))


def along(side, u):
    """The local X (with wall(side, 0)) of the world coordinate u."""
    return u if side in ("back", "right") else -u


def bx(piece, x0, x1, y0, y1, z0, z1, c=0.0):
    size, at = (x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return soft(piece, size, at, c=c) if c else piece.box(size, at=at)


def soft(piece, size, at=(0, 0, 0), rot=(0, 0, 0), c=0.06):
    """A box with every edge chamfered (44 triangles)."""
    h = [s / 2 for s in size]
    m = Matrix.Translation(at) @ euler(rot)
    c = min(c, min(h) * 0.9)
    pts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                for k in range(3):
                    d = [c, c, c]
                    d[k] = 0.0
                    pts.append(m @ Vector((sx * (h[0] - d[0]), sy * (h[1] - d[1]), sz * (h[2] - d[2]))))
    return hull(piece, pts)


def run(piece, prof, x0, x1):
    """A moulding: a closed profile [(y, z)] drawn out along X."""
    return piece.loft([[(x, y, z) for y, z in prof] for x in (x0, x1)])


def rrect(w, d, r, seg=3, cx=0.0, cy=0.0):
    """A rounded rectangle's outline."""
    pts = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + sx * (w / 2 - r) + math.cos(a) * r, cy + sy * (d / 2 - r) + math.sin(a) * r))
    return pts


def sheet(piece, grid, off):
    """A closed skin over a grid of points (rows of equal length); `off` = thickness vector, or a
    function (i, j) giving it."""
    bm = piece.bm
    off = off if callable(off) else (lambda i, j, v=Vector(off): v)
    top = [[bm.verts.new(Vector(p)) for p in row] for row in grid]
    bot = [[bm.verts.new(Vector(p) + off(i, j)) for j, p in enumerate(row)] for i, row in enumerate(grid)]
    ni, nj = len(grid), len(grid[0])
    for i in range(ni - 1):
        for j in range(nj - 1):
            bm.faces.new((top[i][j], top[i][j + 1], top[i + 1][j + 1], top[i + 1][j]))
            bm.faces.new((bot[i][j], bot[i + 1][j], bot[i + 1][j + 1], bot[i][j + 1]))
    edge = [(i, 0) for i in range(ni)] + [(ni - 1, j) for j in range(1, nj)] + [(i, nj - 1) for i in range(ni - 2, -1, -1)] + [(0, j) for j in range(nj - 2, 0, -1)]
    for a, b in zip(edge, edge[1:] + edge[:1]):
        bm.faces.new((top[a[0]][a[1]], top[b[0]][b[1]], bot[b[0]][b[1]], bot[a[0]][a[1]]))
    return top


def cushion(piece, w, d, h, m=None, seg=16, n=3.6, flat=0.0):
    """A stuffed cushion lying flat: w x d, h thick, with pinched corners."""
    m = m or Matrix.Identity(4)
    rings = []
    for k, z in ((0.42, -0.94), (0.82, -0.62), (1.0, 0.0), (0.82, 0.62), (0.42, 0.94)):
        e = lerp(2.3, n, k)
        rings.append([tuple(m @ Vector((sup(math.cos(a), e) * w / 2 * k, sup(math.sin(a), e) * d / 2 * k, max(z, flat - 1) * h / 2))) for a in [(j + 0.5) / seg * TAU for j in range(seg)]])
    return piece.loft(rings, tip=tuple(m @ Vector((0, 0, h / 2 * 1.02))))


def leaf(piece, base, d, up, length, width, thick=0.05, droop=0.0):
    """One folded leaf (8 triangles): from `base` along d, its face toward `up`."""
    d = Vector(d).normalized()
    b = Vector(base)
    s = d.cross(Vector(up))
    s = s.normalized() if s.length > 1e-4 else d.orthogonal().normalized()
    n = s.cross(d).normalized()
    mid = b + d * length * 0.45
    tip = b + d * length - n * droop * length
    v = [piece.bm.verts.new(p) for p in (b, mid + s * width / 2 - n * thick * 0.6, tip, mid - s * width / 2 - n * thick * 0.6, mid + n * thick * 1.6, mid - n * thick * 1.4)]
    for a, c in ((0, 1), (1, 2), (2, 3), (3, 0)):
        piece.bm.faces.new((v[a], v[c], v[4]))
        piece.bm.faces.new((v[c], v[a], v[5]))


def moulding(piece, w, h, b, d, m, back=-0.04, c=None):
    """A mitred picture frame round an opening w x h (local X/Z, sticking out +Y)."""
    c = min(b, d) * 0.4 if c is None else c
    with put(m, piece):
        sweep(piece, rect(-w / 2, w / 2, -h / 2, h / 2), [(0, back), (0, d * 0.72), (-c * 0.6, d), (-b + c, d), (-b, d - c), (-b, back)], closed=True)


def book(cover, page, w, h, t, m):
    """A book lying flat: spine along -X, w across, h long, t thick."""
    with put(m, cover, page):
        for z in (0.0, t - t * 0.22):
            cover.box((w, h, t * 0.22), at=(0, 0, z + t * 0.11))
        cover.box((t * 0.3, h * 0.99, t * 0.9), at=(-w / 2 + t * 0.12, 0, t / 2))
        page.box((w * 0.9, h * 0.94, t * 0.64), at=(w * 0.01, 0, t / 2))


def pot(piece, soil, m, r=0.3, h=0.5, seg=10, rim=0.14):
    """A flower pot standing on frame m, its soil a little below the rim."""
    with put(m, piece, soil):
        lathe(piece, [(r * 0.68, 0), (r * 0.95, h * (1 - rim * 1.6)), (r * 1.1, h * (1 - rim * 1.6)), (r * 1.12, h), (r * 0.9, h), (r * 0.86, h * 0.82)], seg=seg)
        lathe(soil, [(r * 0.8, h * 0.6), (r * 0.88, h * 0.88)], seg=seg, spin=0.2)


def star(r, k=0.45, n=5, cx=0.0, cz=0.0, spin=math.pi / 2):
    return [(cx + math.cos(spin + i / (2 * n) * TAU) * r * (1 if i % 2 == 0 else k), cz + math.sin(spin + i / (2 * n) * TAU) * r * (1 if i % 2 == 0 else k)) for i in range(2 * n)]


def heart(s, cx=0.0, cz=0.0):
    pts = [(0, -0.5), (0.34, -0.16), (0.5, 0.14), (0.46, 0.36), (0.28, 0.46), (0.1, 0.38), (0, 0.24)]
    return [(cx + x * s, cz + z * s) for x, z in pts + [(-x, z) for x, z in reversed(pts[1:-1])]]


BOLT = [(0.1, 0.5), (-0.28, -0.04), (-0.04, -0.04), (-0.14, -0.5), (0.28, 0.1), (0.04, 0.1), (0.24, 0.5)]
SLIME_LINE = [(-0.5, 0.0), (0.5, 0.0), (0.53, 0.14), (0.45, 0.4), (0.28, 0.6), (0.08, 0.7), (-0.08, 0.7), (-0.28, 0.6), (-0.45, 0.4), (-0.53, 0.14)]


# =============================================================================== 1. the shell


def room_shell():
    rng = rng_for("RoomShell")
    walls = P("Walls", "Plaster", SAGE)
    stripe = P("Stripes", "Plaster", SAGE_LIGHT)
    cream = P("Wainscot", "SmoothPlastic", CREAM)
    trim = P("Trim", "SmoothPlastic", WHITE)
    frieze = P("Frieze", "Plaster", (242, 234, 216))
    planks = [P("FloorA", "Wood", FLOOR_A), P("FloorB", "Wood", FLOOR_B), P("FloorC", "Wood", FLOOR_C)]
    gap = P("FloorGaps", "Wood", (56, 36, 26))
    ceil = P("Ceiling", "Wood", (232, 222, 200))
    beam = P("Beams", "Wood", (112, 76, 50))
    iron = P("Straps", "Metal", IRON)

    # the floor: staggered boards, every top at exactly 2.25
    bx(gap, -13.95, 13.95, -11.2, 11.55, 1.56, 2.2)
    n = 30
    w = 27.8 / n
    prev = []
    for i in range(n):
        x0, x1 = -13.9 + i * w + 0.02, -13.9 + (i + 1) * w - 0.02
        while True:
            cuts, y = [], -11.15 + rng.uniform(2.5, 8)
            while y < 10.5:
                cuts.append(y)
                y += rng.uniform(5.5, 8.5)
            if all(abs(a - b) > 1.2 for a in cuts for b in prev):
                break
        prev = cuts
        ys = [-11.15] + cuts + [11.5]
        for a, b in zip(ys, ys[1:]):
            p = planks[rng.choice((0, 0, 1, 1, 2))]
            plate(p, [(x0, a + 0.02), (x1, a + 0.02), (x1, b - 0.02), (x0, b - 0.02)], 2.05, F, 0.03)
            for ye in (a + 0.22, b - 0.22):  # a peg at each end
                if -10.7 < ye < 11.2 and rng.random() < 0.4:
                    plate(gap, ngon(0.075, 5, (x0 + x1) / 2 + rng.uniform(-0.1, 0.1), ye), 2.1, F + 0.014)

    # walls, with the window's and the door's openings (their linings cover the cut faces)
    wx0, wx1, wz0, wz1 = WIN
    for s in (-1, 1):
        bx(walls, *sorted((s * XW, s * 14.4)), -11.5, 12.0, 1.5, 16.75)
    d0, d1 = DOOR_X - DOOR_W / 2 - 0.04, DOOR_X + DOOR_W / 2 + 0.04
    for x0, x1, z0, z1 in ((-13.9, d0, 1.6, 16.7), (d1, 13.9, 1.6, 16.7), (d0, d1, DOOR_TOP + 0.04, 16.65)):
        bx(walls, x0, x1, -11.48, YB, z0, z1)
    for x0, x1, z0, z1 in ((-13.9, wx0 - 0.05, 1.6, 16.7), (wx1 + 0.05, 13.9, 1.6, 16.7), (wx0 - 0.05, wx1 + 0.05, 1.65, wz0 - 0.15), (wx0 - 0.05, wx1 + 0.05, wz1 + 0.05, 16.65)):
        bx(walls, x0, x1, YF, 11.98, z0, z1)
    runs = {"back": [(-XW, d0 - 0.36), (d1 + 0.36, XW)], "front": [(-XW, XW)], "left": [(YB, YF)], "right": [(YB, YF)]}
    for side, spans in runs.items():
        with put(wall(side), walls, stripe, cream, trim, frieze):
            for a, b in spans:
                x0, x1 = sorted((along(side, a), along(side, b)))
                # wainscot: boards, baseboard, chair rail, and raised panels in mouldings
                slab(cream, rect(x0, x1, 2.2, 5.3), -0.2, 0.08)
                run(trim, [(-0.1, 2.2), (0.26, 2.2), (0.26, 2.72), (0.2, 2.8), (0.2, 2.9), (0.14, 3.0), (-0.1, 3.0)], x0 - 0.03, x1 + 0.03)
                run(trim, [(-0.1, 5.12), (0.13, 5.12), (0.28, 5.28), (0.28, 5.4), (0.2, 5.48), (-0.1, 5.48)], x0 - 0.03, x1 + 0.03)
                k = max(1, round((x1 - x0) / 2.55))
                pw = (x1 - x0) / k
                for i in range(k):
                    c = x0 + (i + 0.5) * pw
                    h = pw / 2 - 0.2
                    sweep(trim, rect(c - h, c + h, 3.2, 4.96), [(0, 0.02), (0, 0.15), (0.07, 0.19), (0.18, 0.12), (0.2, 0.02)], closed=True)
                    slab(cream, rect(c - h + 0.36, c + h - 0.36, 3.56, 4.6), 0.0, 0.16, 0.09, 0.0)
            # wallpaper: soft stripes up to the picture rail
            a, b = (-XW, XW) if side in ("back", "front") else (YB, YF)
            k = round((b - a) / 2.0)
            sw = (b - a) / k
            for i in range(k):
                u0, u1 = a + (i + 0.25) * sw, a + (i + 0.75) * sw
                hole = {"front": (wx0 - 0.3, wx1 + 0.3, 12.4), "back": (d0 - 0.2, d1 + 0.2, 10.0)}.get(side)
                parts = [(u0, u1, 5.3)]
                if hole and u1 > hole[0] and u0 < hole[1]:  # only the bits beside and above an opening
                    parts = [(a_, b_, 5.3) for a_, b_ in ((u0, hole[0]), (hole[1], u1)) if b_ - a_ > 0.02]
                    parts.append((max(u0, hole[0]), min(u1, hole[1]), hole[2]))
                for a_, b_, z0 in parts:
                    x0, x1 = sorted((along(side, a_), along(side, b_)))
                    slab(stripe, rect(x0, x1, z0, 13.45), -0.1, 0.035)
            x0, x1 = sorted((along(side, a), along(side, b)))
            run(trim, [(-0.1, 13.3), (0.1, 13.3), (0.24, 13.42), (0.24, 13.54), (0.12, 13.64), (-0.1, 13.64)], x0, x1)
            slab(frieze, rect(x0, x1, 13.6, 15.6), -0.1, 0.05)
            run(trim, [(-0.1, 15.42), (0.12, 15.42), (0.16, 15.58), (0.3, 15.66), (0.46, 15.88), (0.62, 15.98), (0.66, 16.3), (-0.1, 16.3)], x0, x1)

    # ceiling boards and the beams that carry them
    bx(gap, -14.1, 14.1, -11.3, 11.8, 16.32, 16.6)
    for i in range(14):
        x0, x1 = -14 + i * 2.0 + 0.02, -14 + (i + 1) * 2.0 - 0.02
        pts = [(x0, -11.25), (x1, -11.25), (x1, 11.75), (x0, 11.75)]
        ceil.loft([[(x, y, 16.5) for x, y in pts], [(x, y, ZC + 0.08) for x, y in pts], [(x, y, ZC) for x, y in inset(pts, 0.08)]])
    for x in (-7.0, 0.0, 7.0):
        prof = [(-0.5, 16.35), (-0.5, 15.58), (-0.38, 15.44), (0.38, 15.44), (0.5, 15.58), (0.5, 16.35)]
        beam.loft([[(x + px, y, z) for px, z in prof] for y in (YB - 0.1, -3.6, 4.0, YF + 0.1)])
        for s, y in ((1, YB), (-1, YF)):
            # a carved bracket under each end, and an iron strap round the beam
            pts = [(y - s * 0.1, 15.5), (y + s * 1.5, 15.5), (y + s * 1.42, 15.24), (y + s * 0.9, 15.06), (y + s * 0.55, 14.6), (y + s * 0.42, 14.1), (y + s * 0.3, 13.92), (y - s * 0.1, 13.92)]
            beam.poly_yz(pts, 0.62, x=x)
            ys = y + s * 2.0
            for dx in (-0.53, 0.53):
                bx(iron, x + dx - 0.06, x + dx + 0.06, ys - 0.2, ys + 0.2, 15.36, 16.28)
            bx(iron, x - 0.56, x + 0.56, ys - 0.19, ys + 0.19, 15.36, 15.5)
            for dx in (-1, 1):
                lathe(iron, [(0.1, 0), (0.07, 0.07)], at=(x + dx * 0.58, ys, 15.9), rot=(0, dx * 90, 0), seg=6)

    # the window's reveal, stool (its top at 5.55), brackets and casing
    cx = (wx0 + wx1) / 2
    for s in (-1, 1):
        bx(trim, *sorted((cx + s * 3.44, cx + s * 3.7)), YF - 0.06, 11.95, wz0 - 0.1, wz1 + 0.2)
    bx(trim, wx0 - 0.1, wx1 + 0.1, YF - 0.06, 11.94, wz1 - 0.06, wz1 + 0.22)
    with put(wall("front", cx), trim, cream):
        run(trim, [(-0.62, 5.28), (0.42, 5.28), (0.5, 5.34), (0.5, 5.49), (0.44, 5.55), (-0.62, 5.55)], -4.2, 4.2)
        for x in (-3.4, 0, 3.4):
            trim.poly_yz([(-0.1, 5.3), (0.4, 5.3), (0.36, 5.1), (0.22, 4.86), (0.2, 4.5), (-0.1, 4.4)], 0.34, x=x)
        for s in (-1, 1):
            slab(trim, rect(*sorted((s * 3.4, s * 3.95)), 5.5, 12.2), -0.1, 0.16, 0.05, 0.0)
            slab(trim, rect(*sorted((s * 3.36, s * 3.99)), 12.0, 12.72), -0.1, 0.24, 0.06, 0.0)
            slab(cream, ngon(0.2, 8, s * 3.675, 12.36, math.pi / 8), 0.1, 0.31, 0.06, 0.0)
        slab(trim, rect(-3.4, 3.4, 11.99, 12.62), -0.1, 0.17, 0.05, 0.0)
        run(trim, [(-0.1, 12.66), (0.26, 12.66), (0.4, 12.8), (0.4, 12.9), (-0.1, 12.96)], -4.15, 4.15)
        slab(cream, [(-0.5, 12.1), (0.5, 12.1), (0.62, 12.68), (-0.62, 12.68)], 0.1, 0.28, 0.06, 0.0)  # keystone

    # light switch by the door, sockets in the skirting
    with put(wall("back", -6.75), trim, cream):
        soft(trim, (0.5, 0.1, 0.72), at=(0, 0.06, 6.7), c=0.04)
        soft(cream, (0.16, 0.12, 0.28), at=(0, 0.11, 6.72), rot=(14, 0, 0), c=0.03)
    for side, u in (("front", -9.7), ("back", 12.9), ("left", -4.9), ("right", 4.6)):
        with put(wall(side, u, 4.08), trim, gap):
            soft(trim, (0.8, 0.1, 0.5), at=(0, 0.17, 0), c=0.04)
            for x in (-0.18, 0.18):
                for dx in (-0.06, 0.06):
                    gap.box((0.05, 0.06, 0.16), at=(x + dx, 0.21, 0))
    return [walls, stripe, cream, trim, frieze, *planks, gap, ceil, beam, iron]


# =============================================================================== 2. window and door


def room_window():
    rng = rng_for("RoomWindow")
    frame = P("Frame", "SmoothPlastic", (244, 236, 220))
    glass = P("Glass", "Glass", PANE, transparency=0.78)
    curtain = P("Curtains", "Fabric", MUSTARD)
    band = P("CurtainBands", "Fabric", (246, 232, 200))
    tie = P("Tiebacks", "Fabric", TERRACOTTA)
    rod = P("Rod", "Metal", IRON)
    brass = P("Brass", "Metal", BRASS, variant="Gold")
    clay = P("Pots", "Sandstone", TERRA_LIGHT)
    white = P("PotsWhite", "SmoothPlastic", PETAL)
    soil = P("Soil", "Ground", (74, 52, 40))
    green = P("Leaves", "SmoothPlastic", LEAF)
    dark = P("LeavesDark", "SmoothPlastic", LEAF_DARK)
    bloom = P("Blooms", "SmoothPlastic", PINK)

    with put(wall("front", 4.5), frame, glass, curtain, band, tie, rod, brass, clay, white, soil, green, dark, bloom):
        # the outer frame and the post in the middle, deep in the reveal
        y0, y1 = -0.5, -0.2
        for s in (-1, 1):
            slab(frame, rect(*sorted((s * 3.16, s * 3.5)), 5.5, 12.06), y0, y1, 0.04)
        slab(frame, rect(-3.2, 3.2, 5.5, 5.86), y0 + 0.01, y1 - 0.02, 0.04)
        slab(frame, rect(-3.2, 3.2, 11.68, 12.06), y0 + 0.01, y1 - 0.02, 0.04)
        slab(frame, rect(-0.2, 0.2, 5.8, 11.75), y0 - 0.02, y1 + 0.06, 0.05)
        slab(frame, rect(-3.2, -0.15, 9.98, 10.28), y0 + 0.02, y1 + 0.01, 0.04)
        slab(frame, rect(0.15, 3.2, 9.98, 10.28), y0 + 0.02, y1 + 0.01, 0.04)
        # sashes: casements below, fixed lights above
        for s in (-1, 1):
            cx = s * 1.68
            for z0, z1, bw in ((5.84, 10.0, 0.22), (10.26, 11.7, 0.18)):
                sweep(frame, rect(cx - 1.49, cx + 1.49, z0, z1), bar(0, bw, -0.4, -0.27, 0.04), closed=True)
            slab(frame, rect(cx - 0.08, cx + 0.08, 5.9, 11.65), -0.38, -0.3, 0.03)
            slab(frame, rect(cx - 1.4, cx + 1.4, 7.86, 8.02), -0.385, -0.305, 0.03)
            # brass latch
            slab(brass, rect(s * 0.42 - 0.07, s * 0.42 + 0.07, 7.5, 8.1), -0.29, -0.22, 0.03)
            brass.tube([(s * 0.42, -0.24, 7.8), (s * 0.42, -0.1, 7.8), (s * 0.46, -0.08, 7.68), (s * 0.5, -0.08, 7.36)], [0.05, 0.05, 0.05, 0.06], sides=6)
            for z in (6.4, 9.4):  # hinges
                brass.cyl(0.07, 0.07, 0.4, at=(s * 3.14, -0.17, z), segments=6)
        bx(glass, -3.3, 3.3, -0.36, -0.33, 5.7, 11.85)

        # curtains on rings, tied back at the sides
        def drape(s):
            nf, nu, nv = 4, 16, 9
            grid = []
            for i in range(nv + 1):
                v = i / nv
                z = 12.98 - v * 10.5
                tie_v = 0.55
                k = math.exp(-((v - tie_v) / 0.15) ** 2)
                wide = lerp(1.95, 0.78, k) - (0.35 * v if v > tie_v else 0)
                sag = 0.16 * k
                row = []
                for j in range(nu + 1):
                    u = j / nu
                    x = s * (4.6 - u * wide)
                    amp = lerp(0.17, 0.09, k)
                    y = 0.72 + amp * math.sin(u * nf * TAU + 0.6) + 0.04 * math.sin(u * 9 + v * 4)
                    row.append((x, y, z - sag * math.sin(u * math.pi)))
                grid.append(row)
            sheet(curtain, grid, (0, -0.07, 0))
            # a cream band near the hem
            hem = []
            for zz in (2.95, 3.35):
                v = (12.98 - zz) / 10.5
                wide = 1.95 - 0.35 * v
                hem.append([(s * (4.6 - j / nu * wide + (0.03 if j == 0 else -0.03 if j == nu else 0.0)), 0.77 + 0.17 * math.sin(j / nu * nf * TAU + 0.6) + 0.04 * math.sin(j / nu * 9 + v * 4), zz) for j in range(nu + 1)])
            sheet(band, hem, (0, -0.17, 0))
            # the tie-back: a thick rope round the gathers, with a tassel
            zt = 12.98 - 0.55 * 10.5
            torus(tie, 0.43, 0.085, at=(s * 4.2, 0.69, zt + 0.1), rot=(0, s * 12, 0), seg=12, sides=5, squash=(1.08, 0.62))
            tie.tube([(s * 4.58, 0.5, zt + 0.16), (s * 4.72, 0.2, zt + 0.3), (s * 4.75, -0.02, zt + 0.36)], [0.07] * 3, sides=5)
            lathe(tie, [(0.15, -0.62), (0.16, -0.5), (0.1, -0.16), (0.13, -0.06), (0.1, 0.04)], at=(s * 3.96, 0.95, zt + 0.02), seg=8)
            lathe(brass, [(0.12, 0), (0.12, 0.08), (0.05, 0.14), (0.05, 0.26)], at=(s * 4.75, -0.03, zt + 0.36), rot=(-90, 0, 0), seg=8)

        for s in (-1, 1):
            drape(s)
            # finials and brackets
            lathe(brass, [(0.12, -0.02), (0.14, 0.06), (0.09, 0.12), (0.2, 0.28), (0.2, 0.4), (0.1, 0.54)], at=(s * 4.86, 0.72, 13.08), rot=(0, s * 90, 0), seg=8, tip=0.64)
            rod.tube([(s * 4.72, -0.05, 13.0), (s * 4.72, 0.5, 13.0), (s * 4.72, 0.72, 13.02)], [0.07, 0.07, 0.09], sides=6)
            soft(rod, (0.3, 0.1, 0.5), at=(s * 4.72, 0.04, 12.98), c=0.04)
            for i in range(6):
                torus(brass, 0.15, 0.04, at=(s * (2.75 + i * 0.36), 0.72, 13.03), rot=(0, 90, 0), seg=7, sides=3)
        rod.cyl(0.09, 0.09, 9.8, at=(-4.9, 0.72, 13.08), rot=(0, 90, 0), segments=8)

        # on the sill: a cactus, a blooming pot, a trailing one, a little watering can's worth of life
        m = T(-2.1, 0.12, 5.55)
        pot(clay, soil, m, 0.27, 0.46)
        with put(m, green, bloom):
            lathe(green, [(0.14, 0.36), (0.22, 0.55), (0.22, 0.82), (0.12, 1.0)], seg=8, tip=1.04)
            for s, z in ((-1, 0.62), (1, 0.74)):
                green.tube([(s * 0.14, 0, z), (s * 0.34, 0, z + 0.02), (s * 0.38, 0, z + 0.24)], [0.08, 0.085, 0.07], sides=6, tip=(s * 0.38, 0, z + 0.32))
            for k in range(5):
                leaf(bloom, (0, 0, 1.02), (math.cos(k * 1.257), math.sin(k * 1.257), 0.8), (0, 0, 1), 0.17, 0.12)
        m = T(-0.95, 0.1, 5.55)
        pot(white, soil, m, 0.3, 0.42)
        with put(m, green, dark, bloom):
            for k in range(11):
                a = k * 2.4
                d = (math.cos(a), math.sin(a) * 0.8, 1.5 - 0.1 * k)
                leaf(dark if k % 3 else green, (math.cos(a) * 0.08, math.sin(a) * 0.08, 0.36), d, (-d[0], -d[1], 1), rng.uniform(0.4, 0.6), 0.22, droop=0.2)
            for k, (x, y, z) in enumerate(((0.05, 0.0, 0.98), (-0.2, 0.06, 0.84), (0.24, 0.08, 0.8))):
                green.tube([(x * 0.3, y, 0.36), (x, y, z)], [0.035, 0.03], sides=4)
                for q in range(5):
                    a = q / 5 * TAU + k
                    leaf(bloom, (x, y, z), (math.cos(a), math.sin(a), 0.5), (0, 0, 1), 0.17, 0.14)
        m = T(1.75, 0.1, 5.55)
        pot(clay, soil, m, 0.32, 0.4)
        with put(m, green, dark):
            for k in range(5):
                a = -0.9 + k * 1.15
                pts = [(math.cos(a) * 0.1, 0.1, 0.36), (math.cos(a) * 0.3, 0.26 + 0.05 * k, 0.44), (math.cos(a) * 0.42, 0.42, 0.1), (math.cos(a) * 0.46 + 0.05, 0.46, -0.35 - 0.12 * (k % 3))]
                pts[2] = (pts[2][0], 0.5, pts[2][2])
                pts[3] = (pts[3][0], 0.52, pts[3][2])
                path = spline(pts, 6)
                dark.tube(path, [0.035] * 7, sides=4)
                for i, p in enumerate(path[1:]):
                    s = 1 if i % 2 else -1
                    leaf(green, p, (s * 0.8, 0.5, 0.1), (0, 0.6, 0.8), 0.26, 0.2, droop=0.3)
            for k in range(7):
                a = k * 0.9
                leaf(green if k % 2 else dark, (0, 0, 0.36), (math.cos(a), math.sin(a), 1.1), (0, 0, 1), 0.36, 0.24, droop=0.2)
    return [frame, glass, curtain, band, tie, rod, brass, clay, white, soil, green, dark, bloom]


def room_door():
    trim = P("Casing", "SmoothPlastic", WHITE)
    door = P("Door", "Wood", (176, 122, 74))
    core = P("DoorPanels", "Wood", (146, 96, 58))
    brass = P("Brass", "Metal", BRASS, variant="Gold")
    robe = P("Robe", "Fabric", (236, 150, 164))
    fluff = P("RobeTrim", "Fabric", (250, 236, 224))
    sign = P("Sign", "Wood", HONEY)
    ink = P("SignInk", "SmoothPlastic", RED)
    mat = P("Doormat", "Carpet", TEAL)
    with put(wall("back", DOOR_X), trim, door, core, brass, robe, fluff, sign, ink):
        top = DOOR_TOP
        # casing with plinth blocks, corner blocks and a cornice
        for s in (-1, 1):
            slab(trim, rect(*sorted((s * 1.74, s * 2.26)), 2.2, top + 0.1), -0.1, 0.2, 0.05, 0.0)
            slab(trim, rect(*sorted((s * 1.86, s * 2.14)), 3.2, top), 0.1, 0.27, 0.05, 0.0)
            slab(trim, rect(*sorted((s * 1.7, s * 2.31)), 2.2, 3.12), -0.1, 0.32, 0.06, 0.0)
            slab(trim, rect(*sorted((s * 1.7, s * 2.31)), top + 0.02, top + 0.62), -0.1, 0.3, 0.06, 0.0)
            slab(trim, ngon(0.18, 8, s * 2.0, top + 0.32, math.pi / 8), 0.2, 0.37, 0.06, 0.0)
            bx(trim, *sorted((s * 1.72, s * 1.9)), -0.54, 0.0, 2.2, top + 0.1)
        slab(trim, rect(-1.75, 1.75, top - 0.06, top + 0.5), -0.1, 0.18, 0.05, 0.0)
        bx(trim, -1.8, 1.8, -0.53, -0.02, top - 0.05, top + 0.12)
        run(trim, [(-0.1, top + 0.58), (0.3, top + 0.58), (0.46, top + 0.72), (0.46, top + 0.84), (-0.1, top + 0.92)], -2.5, 2.5)
        bx(core, -1.75, 1.75, -0.62, -0.1, 2.15, 2.3)  # threshold
        # the leaf: a thin core, stiles and rails, raised panels
        y = -0.16
        slab(core, rect(-1.65, 1.65, 2.4, top - 0.14), -0.46, y - 0.13)
        for s in (-1, 1):
            slab(door, rect(*sorted((s * 1.22, s * 1.7)), 2.33, top - 0.08), -0.42, y, 0.04, 0.0)
        slab(door, rect(-0.2, 0.2, 2.8, top - 0.6), -0.42, y - 0.01, 0.04, 0.0)
        for z0, z1 in ((2.33, 3.1), (5.2, 5.72), (7.85, 8.25), (top - 0.6, top - 0.08)):
            slab(door, rect(-1.24, 1.24, z0, z1), -0.42, y - 0.005 if z0 > 3 else y - 0.005, 0.04, 0.0)
        for s in (-1, 1):
            for z0, z1 in ((3.1, 5.2), (5.72, 7.85), (8.25, top - 0.6)):
                x0, x1 = sorted((s * 0.2, s * 1.22))
                slab(core, rect(x0 + 0.1, x1 - 0.1, z0 + 0.1, z1 - 0.1), -0.4, y - 0.02, 0.13, 0.0)
        # handle on the right, three hinges on the left
        slab(brass, rect(1.32, 1.62, 5.5, 6.6), y - 0.1, y + 0.07, 0.05, 0.0)
        brass.tube([(1.47, y, 6.2), (1.47, y + 0.3, 6.2), (1.36, y + 0.36, 6.2), (0.86, y + 0.36, 6.15)], [0.07, 0.07, 0.08, 0.09], sides=6)
        lathe(brass, [(0.1, 0), (0.1, 0.06)], at=(1.47, y + 0.04, 5.78), rot=(-90, 0, 0), seg=8)
        for z in (3.4, 6.0, 8.8):
            brass.cyl(0.08, 0.08, 0.5, at=(-1.72, y + 0.08, z), segments=8)
            for dz in (-0.04, 0.5):
                brass.ball(0.085, at=(-1.72, y + 0.08, z + dz), subdiv=1)
        # a crooked "do not disturb, raiding" sign on the handle
        with put(T(1.3, y + 0.5, 6.05, rot=(0, 9, 0)), sign, ink):
            soft(sign, (0.95, 0.1, 0.62), at=(0, 0, -0.72), c=0.05)
            sign.tube([(-0.32, 0, -0.45), (0, -0.02, 0.05), (0.32, 0, -0.45)], [0.035] * 3, sides=4)
            for a in (40, -40):
                with put(T(0, 0.0, -0.72, rot=(0, a, 0)), ink):
                    ink.box((0.07, 0.05, 0.5), at=(0, 0.045 + 0.0008 * a, 0.02))
                    ink.box((0.2, 0.08, 0.06), at=(0, 0.045 + 0.0008 * a, -0.12))
        # two hooks and her dressing gown
        slab(sign, rect(-0.75, 0.55, 8.6, 8.95), y - 0.1, y + 0.1, 0.05, 0.0)
        for x in (-0.5, 0.3):
            brass.tube([(x, y + 0.05, 8.82), (x, y + 0.3, 8.78), (x, y + 0.4, 8.86), (x, y + 0.42, 9.0)], [0.05, 0.05, 0.05, 0.06], sides=6)
        robe_at = T(-0.5, y + 0.34, 0)
        with put(robe_at, robe, fluff):
            rings = []
            for z, w, d, f in ((8.86, 0.12, 0.1, 0.0), (8.6, 0.4, 0.16, 0.0), (8.3, 0.72, 0.24, 0.02), (7.6, 0.62, 0.27, 0.03), (6.75, 0.54, 0.26, 0.05), (6.1, 0.62, 0.27, 0.07), (5.2, 0.72, 0.29, 0.09), (4.2, 0.8, 0.3, 0.11)):
                rings.append([(math.cos(a) * w * (1 + f * math.cos(a * 7)), max(-0.28, 0.06 + math.sin(a) * d * (1 + 1.6 * f * math.cos(a * 7 + 1))), z) for a in [k / 18 * TAU for k in range(18)]])
            robe.loft(rings)
            for s in (-1, 1):
                robe.tube([(s * 0.5, 0.05, 8.36), (s * 0.76, 0.1, 8.0), (s * 0.84, 0.14, 7.1), (s * 0.86, 0.18, 6.3)], [0.2, 0.22, 0.23, 0.26], sides=8)
                lathe(fluff, [(0.3, -0.2), (0.32, -0.04), (0.3, 0.12)], at=(s * 0.865, 0.18, 6.3), seg=8)
                fluff.tube([(s * 0.16, 0.14, 8.72), (s * 0.3, 0.26, 8.3), (s * 0.16, 0.36, 7.4), (s * 0.03, 0.36, 6.8)], [0.1, 0.13, 0.12, 0.1], sides=6)
            hemring = [[(math.cos(a) * 0.82 * k * (1 + 0.11 * math.cos(a * 7)), max(-0.3, 0.06 + math.sin(a) * 0.31 * k * (1 + 0.17 * math.cos(a * 7 + 1))), z) for a in [q / 18 * TAU for q in range(18)]] for k, z in ((1.0, 4.12), (1.12, 4.2), (1.12, 4.4), (1.0, 4.48))]
            fluff.loft(hemring)
            torus(fluff, 0.55, 0.1, at=(0, 0.06, 6.75), seg=14, sides=5, squash=(1.04, 0.56))
            fluff.tube([(0.1, 0.38, 6.72), (0.2, 0.42, 6.3), (0.16, 0.42, 5.7)], [0.08, 0.08, 0.09], sides=5)
            fluff.tube([(0.0, 0.38, 6.72), (-0.08, 0.42, 6.36), (-0.14, 0.42, 5.9)], [0.08, 0.08, 0.09], sides=5)
    plate(mat, rrect(2.9, 1.3, 0.2, 2, DOOR_X, -9.75), 2.2, F + 0.07, 0.04)
    for i in range(4):
        plate(fluff, rrect(0.12, 0.9, 0.05, 1, DOOR_X - 0.9 + i * 0.6, -9.75), 2.25, F + 0.105, 0.02)
    return [trim, door, core, brass, robe, fluff, sign, ink, mat]


# =============================================================================== 3. bed and nightstands

BX0, BX1 = -3.25, 5.35  # the mattress's sides
BED_FOOT = -0.6
BED_R = 0.34  # how round the bedclothes bend over its edge


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def bed_top(x, y):
    """Height of the quilt's base: a dip where she sits and her legs lie, gentle lumps elsewhere."""
    out = max(-0.9 - x, x - 2.0, y + 3.7)
    lumps = 0.12 + 0.07 * math.sin(1.5 * x + 0.8) * math.sin(1.25 * y + 0.4) + 0.05 * math.sin(2.6 * x + 1.1 * y)
    return lerp(3.8, 3.86 + lumps, smooth(out / 0.9))


def bed_surf(s, t, off=0.0):
    """A cloth's point: s across and t along the bed, bent down over its sides and foot."""
    cs, ct = max(BX0, min(BX1, s)), min(t, BED_FOOT)
    dx, dy = s - cs, t - ct
    d = max(abs(dx), dy)
    z = bed_top(cs, ct)
    if d <= 1e-6:
        return Vector((s, t, z + off))
    n = math.hypot(dx, dy)
    dirn = Vector((dx / n, dy / n, 0))
    a = min(d / BED_R, math.pi / 2)
    if d < BED_R * math.pi / 2:
        o, drop = BED_R * math.sin(a), BED_R * (1 - math.cos(a))
    else:
        rest = d - BED_R * math.pi / 2
        k = min(1.0, rest / 0.7)
        u = t if abs(dx) > dy else s
        o = BED_R + rest * 0.1 + 0.1 * k * math.sin(u * 3.6 + 0.7 * math.sin(u * 1.3))
        drop = BED_R + rest
    nrm = dirn * math.sin(a) + Vector((0, 0, 1)) * math.cos(a)
    return Vector((cs, ct, z)) + dirn * o - Vector((0, 0, drop)) + nrm * off


def room_bed():
    wood = P("Frame", "SmoothPlastic", (140, 92, 56))
    velvet = P("Headboard", "Fabric", (74, 128, 130), variant="RoyalVelvet")
    piping = P("HeadboardEdge", "Fabric", (54, 98, 102), variant="RoyalVelvet")
    brass = P("Buttons", "Metal", BRASS, variant="Gold")
    linen = P("Sheets", "Fabric", (248, 244, 236))
    cuff = P("Cuff", "Fabric", (226, 232, 226))
    quilt = P("QuiltCream", "Fabric", (240, 226, 200))
    q = [P("QuiltBlush", "Fabric", (226, 140, 132)), P("QuiltTeal", "Fabric", (92, 156, 152)), P("QuiltMustard", "Fabric", (232, 180, 88)), P("QuiltWhite", "Fabric", (250, 240, 222))]
    knit = P("Throw", "Fabric", (168, 72, 70))
    knit2 = P("ThrowStripe", "Fabric", (244, 222, 188))
    pillow2 = P("PillowsSage", "Fabric", (176, 198, 170))
    slime = P("SlimePlush", "Fabric", (124, 214, 110))
    bear = P("Bear", "Fabric", (186, 132, 84))
    black = P("Eyes", "SmoothPlastic", BLACK)

    # frame: posts, rails with a bead, low footboard, slats hidden by the mattress
    for s, x in ((-1, BX0 + 0.1), (1, BX1 - 0.1)):
        bx(wood, x - 0.16, x + 0.16, -10.0, BED_FOOT - 0.1, 2.72, 3.3, 0.06)
        for y in (-0.95, -9.9):
            lathe(wood, [(0.15, F), (0.2, F + 0.1), (0.26, F + 0.3), (0.2, F + 0.46), (0.26, F + 0.5)], at=(x - s * 0.08, y, 0), seg=8)
    bx(wood, BX0 + 0.2, BX1 - 0.2, BED_FOOT - 0.42, BED_FOOT - 0.12, 2.7, 3.36, 0.06)
    lathe(wood, [(0.15, F), (0.2, F + 0.1), (0.26, F + 0.3), (0.2, F + 0.5)], at=(1.05, -5.0, 0), seg=8)
    # headboard: an arched wooden surround, its padding of diamond tufts
    cx, hw = (BX0 + BX1) / 2, 4.62
    z_side, z_mid = 7.35, 8.6

    def arch(h, zs, zm, n=12):
        pts = []
        for i in range(n + 1):
            u = -1 + 2 * i / n
            pts.append((cx - u * h, zs + (zm - zs) * (1 - u * u)))
        return pts

    shell = [(cx - hw, F), (cx + hw, F)] + arch(hw, z_side, z_mid)
    slab(wood, shell, -10.6, -10.12, 0.08, 0.0)
    rim_out, rim_in = arch(hw + 0.1, z_side, z_mid + 0.12), arch(hw - 0.24, z_side - 0.26, z_mid - 0.26)
    prof = [(-10.62, 0.0), (-9.98, 0.0), (-9.86, 0.22), (-9.86, 0.78), (-9.98, 1.0), (-10.62, 1.0)]
    path = [((cx + hw + 0.1, F), (cx + hw - 0.24, F))] + list(zip(rim_out, rim_in)) + [((cx - hw - 0.1, F), (cx - hw + 0.24, F))]
    wood.loft([[(lerp(o[0], i[0], k), y, lerp(o[1], i[1], k)) for y, k in prof] for o, i in path])
    for s in (-1, 1):  # finials
        lathe(wood, [(0.34, 0), (0.34, 0.12), (0.2, 0.2), (0.3, 0.42), (0.26, 0.6)], at=(cx + s * (hw - 0.06), -10.24, z_side + 0.0), seg=10, tip=0.78)
    pad_line = [(cx - hw + 0.3, 3.4), (cx + hw - 0.3, 3.4)] + arch(hw - 0.3, z_side - 0.34, z_mid - 0.34, 10)
    slab(piping, pad_line, -10.2, -9.99, 0.05, 0.0)

    def clip(poly, outline):
        n = len(outline)
        for i in range(n):
            (ax, ay), (bx_, by) = outline[i], outline[(i + 1) % n]
            out = []
            for k in range(len(poly)):
                p, r = poly[k], poly[(k + 1) % len(poly)]
                dp = (bx_ - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)
                dr = (bx_ - ax) * (r[1] - ay) - (by - ay) * (r[0] - ax)
                if dp >= 0:
                    out.append(p)
                if (dp >= 0) != (dr >= 0):
                    t = dp / (dp - dr)
                    out.append((p[0] + t * (r[0] - p[0]), p[1] + t * (r[1] - p[1])))
            poly = out
            if len(poly) < 3:
                return []
        clean = []
        for p in poly:
            if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 0.04:
                clean.append(p)
        if len(clean) > 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 0.04:
            clean.pop()
        return clean if len(clean) > 2 else []

    inner = inset(pad_line, 0.06)
    dw, dh = 1.16, 1.36
    buttons = set()
    for i in range(-11, 12):
        for j in range(-6, 8):
            if (i + j) % 2:
                continue
            px, pz = cx + i * dw / 2, 5.6 + j * dh / 2
            poly = clip([(px - dw / 2 + 0.025, pz), (px, pz - dh / 2 + 0.03), (px + dw / 2 - 0.025, pz), (px, pz + dh / 2 - 0.03)], inner)
            area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2 if poly else 0
            if area < 0.06:
                continue
            c = min(0.2, 0.2 * area / 0.7)
            velvet.loft([[(x, -10.1, z) for x, z in poly], [(x, -9.93, z) for x, z in poly], [(x, -9.83, z) for x, z in inset(poly, c)]], tip=(sum(p[0] for p in poly) / len(poly), -9.79, sum(p[1] for p in poly) / len(poly)))
            for bx_, bz in ((px - dw / 2, pz), (px + dw / 2, pz), (px, pz - dh / 2), (px, pz + dh / 2)):
                buttons.add((round(bx_, 3), round(bz, 3)))
    for bx_, bz in sorted(buttons):
        u = (bx_ - cx) / hw
        if abs(u) < 0.9 and 4.4 < bz < z_side + (z_mid - z_side) * (1 - u * u) - 0.55:
            lathe(brass, [(0.11, -0.02)], at=(bx_, -9.93, bz), rot=(-90, 0, 0), seg=6, tip=0.1)

    # mattress and fitted sheet: 3.9 where she sits, lower under the quilt
    soft(linen, (BX1 - BX0, 4.2, 0.95), at=((BX0 + BX1) / 2, -7.85, 3.36), c=0.22)
    soft(linen, (BX1 - BX0 - 0.1, 5.5, 0.72), at=((BX0 + BX1) / 2, -3.4, 3.26), c=0.2)
    grid = []
    for i in range(7):
        y = -9.75 + i / 6 * 4.2
        row = []
        for j in range(13):
            x = BX0 + 0.06 + j / 12 * (BX1 - BX0 - 0.12)
            e = min(1.0, (x - BX0) / 0.5, (BX1 - x) / 0.5)
            far = smooth((abs(x - 0.55) - 1.2) / 0.8)
            row.append((x, y, 3.8 + 0.1 * smooth(e) + far * 0.045 * math.sin(2.3 * x + 1.9 * y) + far * 0.03 * math.sin(4.1 * y - x)))
        grid.append(row)
    sheet(linen, grid, (0, 0, -0.3))
    # the fitted sheet's side, and its elastic hem
    for s, x in ((-1, BX0), (1, BX1)):
        grid = []
        for i in range(11):
            y = -9.8 + i / 10 * 4.6
            grid.append([(x + s * (0.02 + 0.03 * (-1) ** i), y, 3.78), (x + s * (0.06 + 0.05 * (-1) ** i), y, 3.4), (x, y, 3.05)])
        sheet(linen, grid, (-s * 0.2, 0, 0))

    # the quilt: a cream ground with puffed patches sewn on it
    t0 = -5.7
    ns, nt = 9, 5
    s0, s1 = BX0 - 1.22, BX1 + 1.22
    t1 = BED_FOOT + 1.2
    ds, dt = (s1 - s0) / ns, (t1 - t0) / nt
    ms, mt = ns * 2, nt * 2 + 1
    grid = [[bed_surf(s0 + (s1 - s0) * j / ms, t0 + (t1 - t0) * i / mt, -0.02) for j in range(ms + 1)] for i in range(mt + 1)]
    low = [[bed_surf(s0 + (s1 - s0) * j / ms, t0 + (t1 - t0) * i / mt, -0.16) for j in range(ms + 1)] for i in range(mt + 1)]
    sheet(quilt, grid, lambda i, j: low[i][j] - grid[i][j])
    order = [0, 1, 2, 3]

    def turn(s):  # how far down the quilt's top is folded back: further on his side of the bed
        return 1.42 + 1.32 * smooth((s - 2.0) / 2.6) + 0.03 * math.sin(s * 1.3)

    for a in range(ns):
        for b in range(nt):
            if t0 + dt * (b + 1) - 0.1 < t0 - 0.2 + min(turn(s0 + ds * a), turn(s0 + ds * (a + 1))):
                continue  # wholly under the fold
            piece = q[order[(a + 2 * b + (a * b) % 2) % 4]]
            g = 0.1
            k = 3
            top, bot = [], []
            for i in range(k + 1):
                rt, rb = [], []
                for j in range(k + 1):
                    u, v = j / k, i / k
                    puff = 0.05 + (0.13 if 0 < i < k and 0 < j < k else 0.0)
                    su, tv = s0 + ds * a + g + u * (ds - 2 * g), t0 + dt * b + g + v * (dt - 2 * g)
                    if tv < t0 - 0.2 + turn(su) + 0.1:  # under the fold: flattened out of sight
                        puff = -0.09
                    rt.append(bed_surf(su, tv, puff))
                    rb.append(bed_surf(su, tv, -0.05))
                top.append(rt)
                bot.append(rb)
            sheet(piece, top, lambda i, j: bot[i][j] - top[i][j])
    # a star appliqued on some of the flat patches
    for a, b, p in ((2, 2, 3), (4, 3, 2), (3, 1, 3), (1, 3, 2), (5, 1, 2), (1, 1, 3)):
        cs, ct = s0 + ds * (a + 0.5), t0 + dt * (b + 0.5)
        piece = q[p]
        if order[(a + 2 * b + (a * b) % 2) % 4] == p:
            piece = q[(p + 1) % 4]
        outer = [bed_surf(cs + x, ct + z, 0.24) for x, z in star(0.4, 0.5, 5, spin=0.3 * a)]
        base = [bed_surf(cs + x, ct + z, 0.02) for x, z in star(0.42, 0.5, 5, spin=0.3 * a)]
        piece.loft([base, outer])

    # the top of the quilt and the sheet folded back over it, further on his side of the bed
    def fold(piece, ta, depth, off, thick, sa, sb, seed, m=16):
        """A turned-back edge: rounded where it rolls over, thinning to its hem, hem a little wavy."""
        prof = ((0.0, 0.2), (0.1, 0.95), (0.45, 1.0), (0.85, 0.8), (1.0, 0.45))
        grid, lower = [], []
        for v, k in prof:
            row, lo = [], []
            for j in range(m + 1):
                s = sa + (sb - sa) * j / m
                hang = smooth((max(BX0 - s, s - BX1, 0.0)) / 0.5)
                t = ta + v * (depth(s) + 0.1 * math.sin(j * 1.9 + seed) * (v > 0.8))
                flat = smooth((abs(s - 0.55) - 0.9) / 0.8)  # she sits in the middle: no lump there
                lift = lerp(0.12 + 0.04 * seed, off + thick * k + 0.035 * math.sin(j * 2.2 + v * 3 + seed) * (v < 0.9), flat)
                row.append(bed_surf(s, t, lift * (1 - 0.25 * hang)))
                lo.append(bed_surf(s, t, -0.1))
            grid.append(row)
            lower.append(lo)
        sheet(piece, grid, lambda i, j: lower[i][j] - grid[i][j])

    fold(q[0], t0 - 0.2, lambda s: turn(s) + 0.14, 0.1, 0.12, BX0 - 0.95, BX1 + 0.95, 1)
    fold(cuff, t0 - 0.5, lambda s: 0.8 + 0.45 * smooth((s - 2.4) / 2.4) + 0.06 * math.sin(s * 1.7 + 1), 0.22, 0.1, BX0 - 0.62, BX1 + 0.62, 2)

    # the chunky knitted throw across the foot corner, in ribs, with tassels
    ribs = 7
    for r in range(ribs):
        piece = knit2 if r in (1, 5) else knit
        grid, lower = [], []
        for j in range(13):
            s = 2.5 - 0.04 * (r % 2) + (j / 12) ** 0.8 * (BX1 + 1.0 + 0.08 * (r % 2) - 2.5)
            rows, lows = [], []
            for i in range(3):
                v = i / 2
                t = -2.55 + (r + v * 1.06) * 0.29 + 0.1 * (s - 4) + 0.05 * math.sin(s * 2.1)
                rows.append(bed_surf(s, t, 0.2 + (0.1 if i == 1 else 0.0) + (0.02 if r % 2 else 0)))
                lows.append(bed_surf(s, t, 0.02))
            grid.append(rows)
            lower.append(lows)
        sheet(piece, grid, lambda i, j: lower[i][j] - grid[i][j])
    for r in range(6):
        t = -2.5 + r * 0.36
        for s, ts, sgn in ((2.5, t - 0.15, -1), (BX1 + 1.0, t + 0.24, 1)):
            a, b = bed_surf(s + sgn * -0.06, ts, 0.2), bed_surf(s + sgn * 0.14, ts + 0.02, 0.2)
            c = bed_surf(s + sgn * 0.36, ts + 0.05, 0.14)
            knit2.tube([a, b, c], [0.06, 0.09, 0.07], sides=4)

    # pillows: three against the headboard, plump cushions and toys in front
    for x, tilt, yaw in ((-1.95, 68, 4), (1.05, 72, -2), (4.0, 66, -6)):
        cushion(linen, 2.85, 1.95, 0.95, T(x, -9.36, 4.8, rot=(tilt, 0, yaw)), seg=16, n=4.2)
    cushion(pillow2, 2.3, 1.7, 0.85, T(-2.2, -8.78, 4.62, rot=(58, 4, 12)), seg=16, n=4.0)
    cushion(pillow2, 2.2, 1.65, 0.85, T(3.55, -8.8, 4.6, rot=(56, -5, -10)), seg=16, n=4.0)
    cushion(q[2], 1.5, 1.5, 0.7, T(-1.45, -8.45, 4.5, rot=(54, -8, 16)), seg=16, n=4.0)
    with put(T(3.0, -8.28, 4.62, rot=(-28, 0, 188)), q[0]):  # a heart cushion
        q[0].loft([[(x * k, y, z * k) for x, z in heart(1.5)] for y, k in ((-0.1, 0.75), (0.0, 0.95), (0.16, 1.0), (0.32, 0.92), (0.42, 0.66))])
    # slime plush (the game's own): a dumpling with stubby arms and a happy face
    with put(T(4.3, -7.55, 3.86, rot=(0, 5, 10)), slime, black, q[0]):
        lathe(slime, [(0.62, 0.0), (0.74, 0.14), (0.7, 0.4), (0.52, 0.7), (0.26, 0.9)], seg=12, tip=0.98)
        for s in (-1, 1):
            slime.ball(0.17, at=(s * 0.68, 0.16, 0.34), subdiv=1)
            lathe(black, [(0.1, -0.1), (0.1, 0.0)], at=(s * 0.24, 0.62, 0.48), rot=(-78, 0, 0), seg=8, tip=0.05)
            q[0].ball(0.09, at=(s * 0.44, 0.55, 0.32), squash=(1.2, 0.5, 0.8), subdiv=1)
        black.tube([(-0.1, 0.68, 0.36), (0, 0.69, 0.3), (0.1, 0.68, 0.36)], [0.035] * 3, sides=4)
        slime.tube([(0, 0, 0.9), (0.04, 0, 1.06), (0.16, 0, 1.14)], [0.1, 0.07, 0.05], sides=6)
    # a bear, well loved
    with put(T(-2.75, -7.5, 3.9, rot=(0, -8, -30)), bear, black, linen, q[0]):
        bear.ball(0.5, at=(0, 0, 0.45), squash=(1, 0.85, 1.05), subdiv=2)
        bear.ball(0.4, at=(0, 0.06, 1.18), squash=(1.08, 0.95, 0.95), subdiv=2)
        linen.ball(0.2, at=(0, 0.38, 1.08), squash=(1.1, 0.7, 0.8), subdiv=1)
        linen.ball(0.32, at=(0, 0.3, 0.46), squash=(1, 0.62, 1.1), subdiv=2)
        black.ball(0.075, at=(0, 0.53, 1.13), subdiv=1)
        for s in (-1, 1):
            bear.ball(0.16, at=(s * 0.32, 0.02, 1.5), subdiv=1)
            black.ball(0.06, at=(s * 0.15, 0.4, 1.27), subdiv=1)
            bear.ball(0.2, at=(s * 0.46, 0.16, 0.66), squash=(0.75, 0.9, 1.4), rot=(30, s * 30, 0), subdiv=1)
            bear.ball(0.22, at=(s * 0.34, 0.5, 0.2), squash=(0.85, 1.3, 0.85), subdiv=1)
            linen.ball(0.12, at=(s * 0.35, 0.74, 0.22), squash=(1, 0.5, 1), subdiv=1)
            q[0].loft([[(s * x, 0.36, 0.82 + z) for x, z in pts] for pts in [[(0.02, 0.04), (0.02, -0.04), (0.26, -0.12), (0.26, 0.12)]]] + [[(s * x, 0.46, 0.82 + z) for x, z in [(0.02, 0.05), (0.02, -0.05), (0.24, -0.1), (0.24, 0.1)]]])
    # her book, face down, with its ribbon
    with put(T(2.6, -6.95, 3.95, rot=(0, 0, 24)), q[1], linen, knit):
        for s in (-1, 1):
            q[1].box((0.68, 1.0, 0.09), at=(s * 0.31, 0, 0.21), rot=(0, s * 26, 0))
            linen.box((0.6, 0.9, 0.14), at=(s * 0.28, 0, 0.12), rot=(0, s * 26, 0))
        knit.box((0.1, 0.4, 0.03), at=(0.1, -0.6, 0.03))
    # bunny slippers kicked off under the side
    for x, y, a in ((-4.28, -5.3, 8), (-4.36, -4.35, -24)):
        with put(T(x, y, F, rot=(0, 0, a)), q[0], linen, black):
            plate(linen, rrect(0.5, 1.05, 0.24, 3), 0.0, 0.12, 0.03)
            q[0].ball(0.3, at=(0, 0.22, 0.16), squash=(0.92, 1.05, 0.75), subdiv=2)
            for s in (-1, 1):
                q[0].ball(0.09, at=(s * 0.12, 0.08, 0.48), squash=(0.8, 0.6, 2.2), rot=(-18, s * 14, 0), subdiv=1)
                black.ball(0.04, at=(s * 0.1, 0.49, 0.25), subdiv=1)
            linen.ball(0.07, at=(0, 0.53, 0.17), subdiv=1)
    return [wood, velvet, piping, brass, linen, cuff, quilt, *q, knit, knit2, pillow2, slime, bear, black]


def room_nightstands():
    wood = P("Wood", "Wood", (158, 106, 62))
    dark = P("WoodDark", "Wood", (116, 76, 46))
    brass = P("Brass", "Metal", BRASS, variant="Gold")
    ceramic = P("LampBase", "CeramicTiles", (70, 138, 138))
    shade = P("LampShade", "Neon", (255, 206, 132), neon_light={"range": 14, "brightness": 1.1})
    cloth = P("ShadeTrim", "Fabric", (250, 236, 206))
    page = P("Pages", "SmoothPlastic", CANVAS)
    red = P("BooksRed", "SmoothPlastic", RED)
    navy = P("BooksNavy", "SmoothPlastic", NAVY)
    mustard = P("BooksMustard", "SmoothPlastic", MUSTARD)
    glass = P("Glass", "Glass", (190, 222, 236), transparency=0.5)
    black = P("Black", "SmoothPlastic", BLACK)
    white = P("White", "SmoothPlastic", PETAL)
    pink = P("Pink", "SmoothPlastic", PINK)
    leafp = P("Leaves", "SmoothPlastic", LEAF)
    digits = P("Digits", "Neon", (255, 96, 88))

    def stand(w):
        # splayed legs, carcass, drawer, open shelf
        for sx in (-1, 1):
            for sy in (-1, 1):
                wood.tube([(sx * (w / 2 - 0.1), sy * 0.58, -0.02), (sx * (w / 2 - 0.2), sy * 0.5, 0.75)], [0.1, 0.15], sides=6)
        soft(wood, (w, 1.45, 0.2), at=(0, 0, 0.75), c=0.05)
        for sx in (-1, 1):
            soft(wood, (0.18, 1.4, 1.75), at=(sx * (w / 2 - 0.13), 0, 1.65), c=0.04)
        bx(dark, -w / 2 + 0.1, w / 2 - 0.1, -0.68, -0.55, 0.8, 2.5)
        soft(wood, (w + 0.16, 1.62, 0.22), at=(0, 0.02, 2.6), c=0.07)
        bx(dark, -w / 2 + 0.2, w / 2 - 0.2, -0.6, 0.62, 1.68, 2.52)
        slab(wood, rect(-w / 2 + 0.25, w / 2 - 0.25, 1.74, 2.44), 0.5, 0.75, 0.05, 0.0)
        slab(dark, rect(-w / 2 + 0.42, w / 2 - 0.42, 1.9, 2.28), 0.6, 0.785, 0.04, 0.0)
        lathe(brass, [(0.05, 0.0), (0.05, 0.1), (0.12, 0.16), (0.12, 0.22)], at=(0, 0.74, 2.09), rot=(-90, 0, 0), seg=8, tip=0.26)

    top = 2.71
    with put(T(-4.95, -9.78, F), wood, dark, brass, ceramic, shade, cloth, page, red, navy, mustard, glass, black, white, pink, leafp):
        stand(1.7)
        # the lamp
        with put(T(-0.3, -0.2, top), ceramic, shade, cloth, brass):
            lathe(brass, [(0.36, -0.02), (0.36, 0.06), (0.26, 0.1)], seg=12)
            lathe(ceramic, [(0.22, 0.06), (0.38, 0.28), (0.42, 0.48), (0.32, 0.72), (0.14, 0.9)], seg=12)
            for z, r in ((0.3, 0.4), (0.62, 0.385)):
                torus(brass, r, 0.03, at=(0, 0, z), seg=12, sides=4)
            lathe(brass, [(0.08, 0.86), (0.08, 1.16), (0.14, 1.18), (0.14, 1.26)], seg=8)
            lathe(shade, [(0.68, 1.2), (0.46, 1.95)], seg=14)
            for z, r in ((1.18, 0.695), (1.95, 0.475)):
                lathe(cloth, [(r, -0.05), (r + 0.03, 0.0), (r, 0.06)], at=(0, 0, z), seg=14)
            for k in range(7):
                a = (k + 0.5) / 7 * TAU
                cloth.tube([(math.cos(a) * 0.69, math.sin(a) * 0.69, 1.2), (math.cos(a) * 0.47, math.sin(a) * 0.47, 1.95)], [0.028, 0.028], sides=4)
            lathe(brass, [(0.06, 1.95), (0.09, 2.08)], seg=6, tip=2.18)
            brass.tube([(0.3, 0.3, 1.2), (0.3, 0.3, 0.86)], [0.02, 0.02], sides=4)
            brass.ball(0.05, at=(0.3, 0.3, 0.84), subdiv=1)
        # her water, a little plant, hand cream, and her charger's cable
        lathe(glass, [(0.15, 0.0), (0.19, 0.45), (0.16, 0.45), (0.13, 0.1)], at=(0.5, 0.28, top - 0.01), seg=10)
        with put(T(0.42, -0.4, top), white, leafp):
            lathe(white, [(0.13, 0), (0.19, 0.12), (0.18, 0.3), (0.14, 0.3)], seg=8)
            for k in range(8):
                a = k * 2.4
                leaf(leafp, (0, 0, 0.26), (math.cos(a), math.sin(a), 1.3 - k * 0.08), (0, 0, 1), 0.36, 0.14, droop=0.15)
        soft(pink, (0.2, 0.34, 0.12), at=(0.02, 0.5, top + 0.06), rot=(0, 0, 30), c=0.04)
        white.tube(spline([(0.2, 0.62, top + 0.03), (0.52, 0.74, top + 0.04), (0.78, 0.78, top - 0.1), (0.86, 0.72, top - 0.8), (0.98, 0.3, 1.0), (0.96, -0.4, 0.12)], 12), [0.03] * 13, sides=4)
        soft(white, (0.1, 0.22, 0.07), at=(0.16, 0.6, top + 0.04), rot=(0, 0, -60), c=0.02)
        # books lying on the shelf, one leaning
        book(red, page, 0.95, 1.1, 0.2, T(-0.05, 0.04, 0.85, rot=(0, 0, 4)))
        book(navy, page, 0.85, 1.0, 0.17, T(-0.1, 0.04, 1.05, rot=(0, 0, -7)))
        book(mustard, page, 0.75, 0.95, 0.15, T(0.0, 0.05, 1.22, rot=(0, 0, 12)))
    with put(T(6.82, -9.78, F), wood, dark, brass, page, red, navy, mustard, glass, black, white, digits, pink):
        stand(1.5)
        # his: an alarm clock he ignores, comics, a mug, a game cartridge
        soft(black, (0.86, 0.4, 0.5), at=(0.36, -0.02, top + 0.25), rot=(0, 0, -6), c=0.07)
        with put(T(0.36, -0.02, top + 0.25, rot=(0, 0, -6)), digits):
            # 11:47, and he's still up. Seven segments, on the clock's face (y = 0.2); seen from in front,
            # +X is on the left
            h, w, t = 0.138, 0.068, 0.02  # half a digit's height and width, half a segment's thickness

            def seg(x, z, length, upright):
                e = t * 0.9
                pts = [(-length, 0), (-length + e, t), (length - e, t), (length, 0), (length - e, -t), (-length + e, -t)]
                slab(digits, [(x + (b if upright else a), z + (a if upright else b)) for a, b in pts], 0.16, 0.228)

            for cx, segs in ((0.288, "bc"), (0.176, "bc"), (-0.07, "fgbc"), (-0.264, "abc")):
                narrow = segs == "bc"  # (a 1 is one stroke wide, so it stands in the middle of its own space)
                for name in segs:
                    side = 0 if narrow else w if name in "ef" else -w
                    if name in "adg":
                        seg(cx, {"a": h - 0.004, "g": 0, "d": -h + 0.004}[name], w - 0.008, False)
                    else:
                        seg(cx + side, (h / 2 + 0.002) * (1 if name in "bf" else -1), h / 2 - 0.006, True)
            for dz in (-0.055, 0.055):
                slab(digits, ngon(0.024, 6, 0.082, dz), 0.16, 0.228)
        book(navy, page, 0.66, 0.9, 0.12, T(-0.47, -0.2, top, rot=(0, 0, 5)))
        book(red, page, 0.62, 0.84, 0.1, T(-0.47, -0.2, top + 0.12, rot=(0, 0, -5)))
        lathe(white, [(0.17, 0), (0.19, 0.06), (0.19, 0.36), (0.15, 0.36), (0.14, 0.2)], at=(-0.47, -0.14, top + 0.215), seg=10)
        torus(white, 0.11, 0.035, at=(-0.66, -0.06, top + 0.405), rot=(90, 0, -20), seg=8, sides=4)
        for i, (p, h) in enumerate(((mustard, 0.72), (red, 0.8), (navy, 0.66), (mustard, 0.78), (navy, 0.74), (red, 0.7))):
            p.box((0.15, 0.85, h), at=(-0.45 + i * 0.165, 0.06, 0.85 + h / 2), rot=(0, 0, 0))
            page.box((0.11, 0.88, 0.12), at=(-0.45 + i * 0.165, 0.1, 0.85 + h * 0.75))
    return [wood, dark, brass, ceramic, shade, cloth, page, red, navy, mustard, glass, black, white, pink, leafp, digits]


# =============================================================================== 4. the desk


def can(body, tin, accent, m, crushed=False):
    """A can of GIT GUD: 0.62 tall, a lightning bolt on its front."""
    with put(m, body, tin, accent):
        if crushed:
            lathe(tin, [(0.13, 0.0), (0.17, 0.04)], seg=10)
            lathe(body, [(0.17, 0.03), (0.19, 0.1), (0.13, 0.17), (0.19, 0.22), (0.15, 0.28)], seg=10, squash=(1.05, 0.85))
            lathe(tin, [(0.17, 0.27), (0.13, 0.33)], seg=10)
            return
        lathe(tin, [(0.14, 0.0), (0.18, 0.05)], seg=10)
        lathe(body, [(0.17, 0.04), (0.2, 0.08), (0.2, 0.52), (0.17, 0.58)], seg=10)
        lathe(tin, [(0.175, 0.57), (0.175, 0.61), (0.15, 0.61), (0.15, 0.6)], seg=10)
        tin.box((0.07, 0.12, 0.03), at=(0, 0.02, 0.615))
        for a in (0, 180):
            with put(T(0, 0, 0.3, rot=(0, 0, a)), accent):
                slab(accent, [(x * 0.38, z * 0.44) for x, z in BOLT], 0.1, 0.214)


def room_desk():
    rng = rng_for("RoomDesk")
    wood = P("Top", "Wood", (126, 82, 50))
    honey = P("Shelf", "Wood", HONEY)
    steel = P("Steel", "Metal", (52, 52, 60))
    black = P("Plastic", "SmoothPlastic", BLACK)
    grey = P("PlasticGrey", "SmoothPlastic", GREY)
    mat = P("Mat", "Fabric", (40, 42, 58))
    pink = P("GlowPink", "Neon", MAGENTA, neon_light={"range": 9, "brightness": 0.9})
    cyan = P("GlowCyan", "Neon", CYAN)
    glass = P("Glass", "Glass", (150, 170, 200), transparency=0.65)
    green = P("Cans", "Metal", (70, 196, 84))
    tin = P("Tin", "Metal", (204, 208, 216))
    yellow = P("Yellow", "SmoothPlastic", YELLOW)
    red = P("Red", "SmoothPlastic", (222, 66, 66))
    white = P("White", "SmoothPlastic", PETAL)
    gold = P("Gold", "Metal", BRASS, variant="Gold")
    navy = P("Navy", "SmoothPlastic", (38, 48, 84))
    slime = P("Slime", "SmoothPlastic", SLIME)
    violet = P("GlowViolet", "Neon", (160, 90, 255))
    note = P("NotesPink", "SmoothPlastic", (255, 150, 178))
    Z = DESK_Z

    # the top, curved in where you sit, on a drawer unit and a steel trestle
    edge = [(-8.7, 7.62), (-7.4, 7.58), (-6.4, 7.72), (-5.4, 7.92), (-4.5, 7.98), (-3.6, 7.92), (-2.6, 7.72), (-1.6, 7.58), (-0.3, 7.62)]
    plate(wood, edge + [(-0.3, 11.0), (-8.7, 11.0)], Z - 0.3, Z, 0.05)
    for (x0, y0), (x1, y1) in zip(edge[1:-1], edge[2:-1]):  # a glowing strip set in the front edge
        d = Vector((x1 - x0, y1 - y0, 0))
        cyan.box((d.length + 0.03, 0.1, 0.08), at=((x0 + x1) / 2, (y0 + y1) / 2 - 0.02, Z - 0.17), rot=(0, 0, math.degrees(math.atan2(d.y, d.x))))
    bx(honey, -8.45, -6.85, 7.95, 10.7, F + 0.16, Z - 0.28, 0.05)
    bx(black, -8.35, -6.95, 8.05, 10.6, F - 0.05, F + 0.2)
    with put(T(-7.65, 7.95, 0, rot=(0, 0, 180)), wood, steel, slime, red, yellow, white):
        for z0, z1 in ((F + 0.28, F + 1.22), (F + 1.3, F + 2.1), (F + 2.18, F + 2.86)):
            slab(wood, rect(-0.7, 0.7, z0, z1), -0.1, 0.1, 0.05, 0.0)
            zc = (z0 + z1) / 2 + 0.12
            steel.tube([(-0.3, 0.05, zc), (-0.3, 0.2, zc), (0.3, 0.2, zc), (0.3, 0.05, zc)], [0.045] * 4, sides=5)
        # stickers
        slab(slime, [(0.42 + x * 0.34, F + 0.4 + z * 0.4) for x, z in SLIME_LINE], 0.0, 0.135)
        slab(red, [(-0.46 + x * 0.3, F + 1.5 + z * 0.3) for x, z in heart(1.0)], 0.0, 0.135)
        slab(yellow, star(0.17, 0.45, 5, 0.48, F + 1.6), 0.0, 0.135)
    x = -0.85
    bx(steel, x - 0.13, x + 0.13, 7.9, 10.8, F, F + 0.16, 0.04)
    bx(steel, x - 0.12, x + 0.12, 7.9, 10.8, Z - 0.46, Z - 0.28, 0.04)
    for ya, yb in ((8.0, 10.5), (10.5, 8.0)):
        steel.tube([(x, ya, F + 0.08), (x, yb, Z - 0.35)], [0.1, 0.1], sides=6)
    lathe(steel, [(0.2, -0.16), (0.2, 0.16)], at=(x, 9.25, (F + Z) / 2 - 0.1), rot=(0, 90, 0), seg=8)
    bx(steel, -6.9, -0.8, 10.45, 10.6, Z - 0.75, Z - 0.45, 0.03)
    # cable tray, power strip, and the tangle
    bx(black, -5.6, -2.6, 10.1, 10.5, Z - 0.72, Z - 0.6)
    bx(white, -5.3, -3.2, 10.25, 10.6, F, F + 0.22, 0.04)
    for i in range(5):
        bx(black, -5.1 + i * 0.4, -4.86 + i * 0.4, 10.3, 10.54, F + 0.18, F + 0.4 + 0.06 * (i % 2), 0.03)
    for i, (p, a, b, sag) in enumerate(((black, (-6.0, 10.8, Z - 0.1), (-5.0, 10.42, F + 0.36), 0.5), (grey, (-4.6, 10.8, Z - 0.1), (-4.6, 10.42, F + 0.4), 0.35), (black, (-1.6, 10.8, Z - 0.1), (-4.2, 10.42, F + 0.36), 0.2), (red, (-3.4, 10.8, Z - 0.1), (-3.8, 10.42, F + 0.4), 0.45), (cyan, (-2.6, 10.8, Z - 0.1), (-3.42, 10.42, F + 0.36), 0.3))):
        mid1 = (lerp(a[0], b[0], 0.2) + 0.25 * (-1) ** i, 10.75 - 0.05 * i, F + 1.7 - sag)
        mid2 = (lerp(a[0], b[0], 0.7) - 0.3 * (-1) ** i, 10.65 - 0.06 * i, F + 0.75 - sag * 0.6)
        (p if p is not cyan else navy).tube(spline([a, mid1, mid2, b], 10), [0.05] * 11, sides=5)
    black.tube(spline([(-5.3, 10.42, F + 0.12), (-5.9, 10.2, F + 0.06), (-6.4, 10.6, F + 0.08), (-6.3, 10.9, F + 0.3), (-6.4, 11.05, F + 1.5)], 10), [0.06] * 11, sides=5)

    # LED strip along the back edge, washing the wall
    bx(pink, -8.5, -0.5, 10.96, 11.06, Z - 0.2, Z - 0.08)

    # the monitor: a bezel right round the game's screen, a tilted back, a stand
    sx, sy, sz = SCREEN
    w, h = 4.36, 2.42
    with put(T(sx, sy, sz, rot=(0, 0, 180)), black, grey, pink, red):
        y = -0.045  # the panel's face, a little behind the game's screen part (y = 10.38)
        bx(black, -w / 2 - 0.1, w / 2 + 0.1, -0.16, y, -h / 2 - 0.1, h / 2 + 0.1)
        for s in (-1, 1):
            slab(black, rect(*sorted((s * (w / 2 + 0.012), s * (w / 2 + 0.13))), -h / 2 - 0.2, h / 2 + 0.13), -0.2, 0.07, 0.03)
        slab(black, rect(-w / 2 - 0.05, w / 2 + 0.05, h / 2 + 0.012, h / 2 + 0.125), -0.195, 0.065, 0.03)
        slab(black, rect(-w / 2 - 0.05, w / 2 + 0.05, -h / 2 - 0.21, -h / 2 - 0.012), -0.195, 0.065, 0.03)
        slab(grey, ngon(0.05, 8, 0, -h / 2 - 0.11), 0.0, 0.09)
        red.box((0.06, 0.06, 0.03), at=(-1.9, 0.06, -h / 2 - 0.11))
        black.loft([[(x * 1.95, -0.14, z * 1.0) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(x * 1.4, -0.36, z * 0.66) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(x * 1.2, -0.42, z * 0.5) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]])
        torus(pink, 0.42, 0.04, at=(0, -0.42, 0), rot=(90, 0, 0), seg=16, sides=4)
        # webcam with a plaster over its eye, light bar
        soft(black, (0.62, 0.22, 0.2), at=(0, -0.02, h / 2 + 0.24), c=0.06)
        lathe(grey, [(0.08, 0), (0.08, 0.05)], at=(0, 0.06, h / 2 + 0.24), rot=(-90, 0, 0), seg=8)
        soft(grey, (0.16, 0.36, 2.0), at=(0, -0.42, -1.2), rot=(-5, 0, 0), c=0.04)
        soft(black, (0.5, 0.2, 0.5), at=(0, -0.4, -0.05), c=0.05)
    plate(black, rrect(1.9, 1.0, 0.3, 3, sx, 10.42), Z - 0.02, Z + 0.1, 0.04)
    # the second monitor, upright: chat scrolling past
    with put(T(-1.3, 10.42, 7.05, rot=(0, 0, 153)), black, grey, navy, cyan, note, slime, white, yellow):
        slab(black, rect(-0.78, 0.78, -1.28, 1.28), -0.14, 0.02, 0.04)
        slab(navy, rect(-0.7, 0.7, -1.2, 1.2), -0.05, 0.055)
        lines = ((0.5, cyan), (0.95, white), (0.4, slime), (1.0, white), (0.7, white), (0.45, yellow), (0.9, white), (0.42, pink), (0.8, white), (0.5, cyan), (0.98, white))
        for i, (ln, p) in enumerate(lines):
            if p is pink:
                p = note
            zz = 1.0 - i * 0.185
            p.box((ln, 0.05, 0.08), at=(0.56 - ln / 2, 0.068, zz))
        slab(grey, rect(-0.6, 0.6, -1.12, -0.96), 0.0, 0.09)
        grey.box((0.14, 0.16, 1.2), at=(0, -0.22, -0.9))
        plate(black, rrect(0.95, 0.7, 0.2, 2, 0, -0.2), Z - 7.05 - 0.02, Z - 7.05 + 0.08, 0.03)

    # keyboard, every key
    with put(T(-4.5, 8.55, Z + 0.05, rot=(0, 0, 180)) @ T(rot=(3, 0, 0)), black, grey, red, slime, cyan, white):
        plate(black, rrect(3.1, 1.16, 0.1, 2), -0.02, 0.12, 0.04)
        bx(cyan, -1.48, 1.48, -0.5, 0.5, 0.05, 0.15)
        unit = 0.192
        rows = ([1] * 13 + [2], [1.5] + [1] * 12 + [1.5], [1.75] + [1] * 11 + [2.25], [2.25] + [1] * 10 + [2.75], [1.25] * 3 + [6.25] + [1.25] * 4)
        wasd = {(1, 2), (2, 1), (2, 2), (2, 3), (0, 0)}
        for r, widths in enumerate(rows):
            x = -7.5 * unit
            for k, wd in enumerate(widths):
                kw = wd * unit
                p = red if (r, k) in wasd else slime if (r, k) == (4, 3) else black if wd != 1 else grey
                if (r, k) in ((2, len(widths) - 1),):
                    p = red
                p.box((kw - 0.035, 0.155, 0.13), at=(x + kw / 2, -0.4 + r * 0.2, 0.225 + 0.012 * (4 - r) * 0.5), taper=(1 - 0.04 / kw, 0.74))
                x += kw
    black.tube(spline([(-4.9, 9.15, Z + 0.1), (-5.1, 9.6, Z + 0.08), (-4.7, 10.1, Z + 0.05), (-5.0, 10.9, Z + 0.05)], 8), [0.045] * 9, sides=5)
    # desk mat with stitched edge, a slime on it; mouse with a glowing wheel
    plate(mat, rrect(5.6, 1.75, 0.16, 3, -4.35, 8.78), Z - 0.02, Z + 0.05, 0.02)
    hoop(navy, [[(x, y, z) for x, y in rrect(a, b, 0.14, 3, -4.35, 8.78)] for a, b, z in ((5.48, 1.63, Z + 0.02), (5.48, 1.63, Z + 0.085), (5.36, 1.51, Z + 0.085), (5.36, 1.51, Z + 0.02))])
    plate(navy, [(-2.3 - x * 0.75, 8.62 - z * 0.75 + 0.45) for x, z in reversed(SLIME_LINE)], Z + 0.02, Z + 0.085)
    with put(T(-2.35, 8.5, Z + 0.05, rot=(0, 0, 172)), black, cyan, grey):
        rings = []
        for yv, wv, hv in ((-0.34, 0.1, 0.06), (-0.26, 0.19, 0.2), (-0.05, 0.21, 0.27), (0.18, 0.19, 0.2), (0.32, 0.15, 0.1)):
            rings.append([(wv, yv, 0.0), (wv * 0.95, yv, hv * 0.6), (wv * 0.5, yv, hv), (-wv * 0.5, yv, hv), (-wv * 0.95, yv, hv * 0.6), (-wv, yv, 0.0)])
        black.loft(rings)
        lathe(cyan, [(0.08, -0.03), (0.08, 0.03)], at=(0, 0.16, 0.19), rot=(0, 90, 0), seg=8)
        cyan.box((0.2, 0.04, 0.05), at=(0, -0.31, 0.12))
    grey.tube(spline([(-2.35, 8.82, Z + 0.12), (-2.2, 9.2, Z + 0.1), (-2.7, 9.6, Z + 0.1), (-2.9, 10.9, Z + 0.04)], 8), [0.035] * 9, sides=4)

    # the PC: glass side showing its insides, RGB fans
    x0, x1, y0, y1, z0, z1 = -8.6, -7.3, 8.5, 10.9, Z + 0.1, Z + 2.9
    for fx in (x0 + 0.2, x1 - 0.2):
        for fy in (y0 + 0.3, y1 - 0.3):
            bx(grey, fx - 0.12, fx + 0.12, fy - 0.15, fy + 0.15, Z - 0.02, z0 + 0.05)
    bx(black, x0, x1, y0, y1, z0, z0 + 0.16, 0.04)
    bx(black, x0, x1, y0, y1, z1 - 0.16, z1, 0.04)
    bx(black, x0 + 0.02, x0 + 0.16, y0 + 0.03, y1 - 0.03, z0 + 0.1, z1 - 0.1)
    bx(black, x0 + 0.03, x1 - 0.06, y1 - 0.16, y1 - 0.02, z0 + 0.1, z1 - 0.1)
    for s, yy in ((-1, y0 + 0.07), (1, y1 - 0.07)):
        bx(black, x1 - 0.14, x1 - 0.005, yy - 0.065, yy + 0.065, z0 + 0.1, z1 - 0.1)
    bx(glass, x1 - 0.075, x1 - 0.035, y0 + 0.1, y1 - 0.1, z0 + 0.12, z1 - 0.12)
    # front: mesh slats with three glowing fans behind
    with put(T((x0 + x1) / 2, y0, 0, rot=(0, 0, 180)), black, violet, cyan, grey):
        for s in (-1, 1):
            slab(black, rect(*sorted((s * 0.5, s * 0.64)), z0 + 0.1, z1 - 0.1), -0.2, 0.0)
        bx(black, -0.55, 0.55, -0.4, -0.32, z0 + 0.1, z1 - 0.1)
        for i in range(3):
            zc = z0 + 0.56 + i * 0.85
            torus(violet if i != 1 else cyan, 0.36, 0.05, at=(0, -0.16, zc), rot=(90, 0, 0), seg=14, sides=4)
            lathe(grey, [(0.12, -0.3), (0.12, -0.1)], at=(0, -0.02, zc), rot=(-90, 0, 0), seg=8)
            for k in range(5):
                with put(T(0, -0.2, zc, rot=(0, k * 72, 0)), grey):
                    grey.box((0.16, 0.05, 0.22), at=(0, 0, 0.2), rot=(0, 0, 25))
            if i:
                bx(black, -0.55, 0.55, -0.12, -0.03, zc - 0.47, zc - 0.38)
    cyan.box((0.5, 0.06, 0.04), at=((x0 + x1) / 2, y0 + 0.0, z1 - 0.08))
    # inside: board, graphics card, cooler, memory, tubes
    bx(navy, x0 + 0.14, x0 + 0.22, y0 + 0.6, y1 - 0.3, z0 + 0.6, z1 - 0.25)
    bx(black, x0 + 0.2, x1 - 0.25, y0 + 0.45, y1 - 0.2, z0 + 0.14, z0 + 0.56)
    bx(grey, x0 + 0.2, x1 - 0.35, y0 + 0.65, y1 - 0.2, z0 + 1.0, z0 + 1.3, 0.04)
    bx(violet, x1 - 0.37, x1 - 0.33, y0 + 0.75, y1 - 0.35, z0 + 1.1, z0 + 1.18)
    lathe(black, [(0.34, 0.0), (0.34, 0.3)], at=(x0 + 0.2, 9.9, z0 + 1.95), rot=(0, 90, 0), seg=12)
    torus(cyan, 0.27, 0.045, at=(x0 + 0.5, 9.9, z0 + 1.95), rot=(0, 90, 0), seg=12, sides=4)
    for k in range(4):
        bx(black, x0 + 0.2, x0 + 0.5, 9.2 + k * 0.1, 9.25 + k * 0.1, z0 + 1.6, z0 + 2.25)
        bx(violet if k % 2 else cyan, x0 + 0.49, x0 + 0.54, 9.18 + k * 0.1, 9.27 + k * 0.1, z0 + 1.57, z0 + 2.29)
    for dz in (0.1, -0.1):
        black.tube(spline([(x0 + 0.45, 9.8, z0 + 1.95 + dz), (x0 + 0.8, 9.6, z0 + 2.3 + dz), (x0 + 0.6, 9.0, z0 + 2.4 + dz), (x0 + 0.4, 8.8, z0 + 2.0 + dz)], 6), [0.06] * 7, sides=5)
    # a wee slime standing guard on top, and a note
    with put(T(-7.9, 9.3, z1, rot=(0, 0, 140)), slime, black):
        lathe(slime, [(0.3, -0.02), (0.36, 0.08), (0.32, 0.26), (0.2, 0.42)], seg=10, tip=0.5)
        for s in (-1, 1):
            black.ball(0.05, at=(s * 0.12, 0.3, 0.24), subdiv=1)

    # speakers
    for x, y, a in ((-7.02, 9.82, 168), (-2.02, 9.8, 190)):
        with put(T(x, y, Z, rot=(0, 0, a)), black, grey, cyan):
            soft(black, (0.5, 0.5, 0.95), at=(0, 0, 0.475), c=0.05)
            for z, r in ((0.32, 0.17), (0.7, 0.1)):
                lathe(grey, [(r, 0.2), (r, 0.275), (r * 0.8, 0.275), (r * 0.35, 0.21)], at=(0, 0, z), rot=(-90, 0, 0), seg=10)
            cyan.box((0.3, 0.06, 0.035), at=(0, 0.245, 0.08))
    # headset on its stand
    with put(T(-0.85, 8.85, Z, rot=(0, 0, 130)), black, grey, violet, wood):
        plate(wood, ngon(0.36, 10), -0.02, 0.1, 0.03)
        wood.tube([(0, 0, 0.05), (0, 0, 1.35)], [0.07, 0.06], sides=6)
        arc = [(0.52 * math.cos(a), 0.02, 1.0 + 0.5 * math.sin(a)) for a in [math.radians(v) for v in (0, 30, 60, 90, 120, 150, 180)]]
        black.tube(arc, [0.07, 0.08, 0.09, 0.09, 0.09, 0.08, 0.07], sides=6)
        for s in (-1, 1):
            lathe(black, [(0.3, -0.06), (0.32, 0.04), (0.26, 0.16)], at=(s * 0.44, 0.02, 0.86), rot=(0, s * 90, 0), seg=10)
            lathe(grey, [(0.28, -0.16), (0.3, -0.05)], at=(s * 0.44, 0.02, 0.86), rot=(0, s * 90, 0), seg=10)
            torus(violet, 0.15, 0.03, at=(s * 0.6, 0.02, 0.86), rot=(0, 90, 0), seg=10, sides=4)
            # cat ears: she bought it for him
            black.loft([[(s * 0.14, -0.05, 1.5), (s * 0.4, -0.05, 1.36), (s * 0.4, 0.09, 1.36), (s * 0.14, 0.09, 1.5)]], tip=(s * 0.38, 0.02, 1.76))
        grey.tube([(-0.5, 0.12, 0.74), (-0.46, 0.34, 0.62), (-0.36, 0.5, 0.6)], [0.035, 0.035, 0.06], sides=5)
    # drinks: an empties pyramid, a fresh one, one down, one crushed
    for x, y, a in ((-1.52, 9.42, 20), (-1.1, 9.5, -15)):
        can(green, tin, yellow, T(x, y, Z, rot=(0, 0, 180 + a)))
    can(green, tin, yellow, T(-1.31, 9.46, Z + 0.62, rot=(0, 0, 200)))
    can(green, tin, yellow, T(-6.72, 8.98, Z, rot=(0, 0, 160)))
    can(green, tin, yellow, T(-7.0, 8.2, Z + 0.2, rot=(0, 90, 70)))
    can(green, tin, yellow, T(-6.35, 9.75, Z, rot=(0, 0, 30)), crushed=True)
    # mug with a heart, bowl of chips, notebook
    with put(T(-7.62, 8.02, Z, rot=(0, 0, 150)), white, red, wood):
        lathe(white, [(0.2, -0.01), (0.24, 0.06), (0.24, 0.5), (0.2, 0.5), (0.19, 0.4)], seg=12)
        lathe(wood, [(0.18, 0.3), (0.195, 0.43)], seg=10)
        torus(white, 0.15, 0.045, at=(0.3, 0, 0.27), rot=(90, 0, 0), seg=10, sides=4)
        slab(red, [(x, 0.27 + z) for x, z in heart(0.24)], 0.1, 0.265)
    with put(T(-1.35, 8.2, Z), navy, yellow):
        lathe(navy, [(0.2, -0.01), (0.3, 0.06), (0.5, 0.3), (0.46, 0.32), (0.4, 0.22)], seg=12)
        for k in range(15):
            a, r = k * 2.4, 0.34 * math.sqrt((k + 0.5) / 15)
            yellow.poly([(-0.15, -0.1), (0.15, -0.1), (0, 0.16)], 0.05, at=(math.cos(a) * r, math.sin(a) * r, 0.26 + 0.08 * (1 - r / 0.34) + 0.03 * (k % 3)), rot=(rng.uniform(-35, 35), rng.uniform(-35, 35), rng.uniform(0, 360)))
    book(red, white, 0.62, 0.8, 0.12, T(-8.28, 8.05, Z, rot=(0, 0, 8)))
    yellow.tube([(-8.35, 7.8, Z + 0.15), (-8.1, 8.3, Z + 0.15)], [0.035, 0.035], sides=5)
    # sticky notes on the bezel, the wall and the tower
    with put(wall("front", 0), yellow, note, slime):
        for x, z, p, r in ((6.4, 9.16, yellow, -6), (5.85, 9.12, note, 5), (6.15, 8.62, slime, 3)):
            p.box((0.46, 0.14, 0.46), at=(x, 0.0, z), rot=(0, r, 0))
    for x, z, p, r in ((-6.5, 9.21, note, 6), (-2.55, 9.2, yellow, -5)):
        p.box((0.36, 0.05, 0.36), at=(x, 10.36, z), rot=(0, r, 0))

    # shelf above on the left: the merch
    with put(wall("front", -7.15), honey, steel, slime, black, gold, red, white, navy, grey, yellow, tin, wood):
        soft(honey, (3.0, 1.1, 0.2), at=(0, 0.52, 9.75), c=0.05)
        for x in (-1.1, 1.1):
            steel.poly_yz([(0.0, 9.68), (0.9, 9.68), (0.9, 9.58), (0.2, 9.48), (0.12, 9.1), (0.0, 9.1)], 0.16, x=x)
        sh = 9.85
        # Dungeon Tower: a little gold-topped tower
        with put(T(1.0, 0.55, sh), grey, gold, red, wood):
            lathe(wood, [(0.4, -0.02), (0.4, 0.1)], seg=8)
            lathe(grey, [(0.3, 0.08), (0.26, 0.7), (0.34, 0.76), (0.34, 0.92)], seg=8)
            lathe(red, [(0.39, 0.9)], seg=8, tip=1.42)
            gold.ball(0.07, at=(0, 0, 1.42), subdiv=1)
            slab(gold, [(-0.06, 0.4), (0.06, 0.4), (0.06, 0.52), (0, 0.6), (-0.06, 0.52)], 0.15, 0.31)
        # the hero: helmet, sword up
        with put(T(0.15, 0.55, sh), tin, red, gold, black):
            plate(black, ngon(0.3, 10), -0.02, 0.07)
            for s in (-1, 1):
                tin.box((0.13, 0.16, 0.34), at=(s * 0.1, 0, 0.22))
                tin.tube([(s * 0.2, 0, 0.66), (s * 0.34, 0.04, 0.5)] if s < 0 else [(0.2, 0, 0.66), (0.36, 0.06, 0.82)], [0.08, 0.07], sides=6)
            tin.box((0.4, 0.24, 0.36), at=(0, 0, 0.54), taper=(1.1, 1.0))
            lathe(tin, [(0.17, 0.72), (0.2, 0.82), (0.2, 1.0), (0.12, 1.12)], seg=8, tip=1.16)
            black.box((0.24, 0.08, 0.06), at=(0, 0.17, 0.92))
            red.tube([(0, -0.02, 1.1), (0, -0.12, 1.24), (0, -0.26, 1.2)], [0.05, 0.08, 0.04], sides=5)
            red.box((0.42, 0.06, 0.6), at=(0, -0.17, 0.42), rot=(8, 0, 0))
            tin.poly([(-0.05, 0), (0.05, 0), (0.04, 0.5), (0, 0.6), (-0.04, 0.5)], 0.05, at=(0.38, 0.1, 0.9), rot=(90, 0, 0))
            gold.box((0.22, 0.08, 0.06), at=(0.38, 0.08, 0.88))
        # a pet slime with a crown
        with put(T(-0.62, 0.55, sh, rot=(0, 0, -14)), slime, black, gold):
            lathe(slime, [(0.34, -0.01), (0.4, 0.1), (0.36, 0.3), (0.24, 0.48)], seg=10, tip=0.56)
            for s in (-1, 1):
                black.ball(0.055, at=(s * 0.14, 0.33, 0.28), subdiv=1)
            lathe(gold, [(0.17, 0.46), (0.19, 0.64), (0.14, 0.64), (0.13, 0.56)], seg=8)
            for k in range(4):
                a = k * math.pi / 2 + 0.4
                gold.box((0.08, 0.08, 0.14), at=(math.cos(a) * 0.17, math.sin(a) * 0.17, 0.68))
        # art books at the end
        for i, (p, hh) in enumerate(((navy, 0.86), (red, 0.74), (yellow, 0.8))):
            soft(p, (0.14, 0.62, hh), at=(-1.12 - i * 0.16, 0.5, sh + hh / 2 - 0.01), c=0.02)
    # a sword in a shadow box over the monitor
    with put(wall("front", -2.95, 11.05), wood, navy, gold, tin, red, black):
        moulding(wood, 3.7, 1.2, 0.24, 0.4, T(), back=-0.16)
        slab(navy, rect(-1.95, 1.95, -0.7, 0.7), -0.1, 0.1)
        with put(T(0.1, 0.2, 0, rot=(0, -4, 0)), gold, tin, red, black):
            tin.loft([[(x, -0.02 + 0.0, z) for x, z in ((-0.62, 0.0), (-0.62, -0.17), (1.2, -0.12), (1.55, 0.0), (1.2, 0.12), (-0.62, 0.17))], [(x, 0.06, z) for x, z in ((-0.62, 0.0), (-0.62, -0.17), (1.2, -0.12), (1.55, 0.0), (1.2, 0.12), (-0.62, 0.17))], [(x, 0.14, z) for x, z in ((-0.62, 0.0), (-0.62, -0.05), (1.1, -0.03), (1.4, 0.0), (1.1, 0.03), (-0.62, 0.05))]])
            slab(gold, [(-0.78, -0.4), (-0.6, -0.44), (-0.54, -0.12), (-0.54, 0.12), (-0.6, 0.44), (-0.78, 0.4), (-0.7, 0.0)], -0.04, 0.2, 0.04)
            black.tube([(-0.7, 0.07, 0), (-1.3, 0.07, 0)], [0.09, 0.08], sides=6)
            gold.ball(0.14, at=(-1.36, 0.07, 0), subdiv=1)
            lathe(red, [(0.09, 0.14), (0.09, 0.2)], at=(-0.64, 0.0, 0), rot=(-90, 0, 0), seg=6, tip=0.25)
        for x in (-0.95, 0.95):  # pegs that hold it
            gold.box((0.1, 0.28, 0.1), at=(x, 0.2, -0.2))
        slab(gold, rect(-0.45, 0.45, -0.95, -0.73), 0.2, 0.44, 0.03, 0.0)
    return [wood, honey, steel, black, grey, mat, pink, cyan, glass, green, tin, yellow, red, white, gold, navy, slime, violet, note]


# =============================================================================== 5. the chair


def room_chair():
    black = P("Leather", "Leather", (44, 44, 52), variant="GrainLeather")
    red = P("Accent", "Leather", (198, 52, 58), variant="GrainLeather")
    white = P("Piping", "Fabric", (240, 236, 226))
    plastic = P("Plastic", "SmoothPlastic", (30, 30, 36))
    metal = P("Metal", "Metal", (96, 98, 108))
    pillow = P("Pillows", "Fabric", (36, 36, 44))
    gold = P("Emblem", "SmoothPlastic", YELLOW)
    top = 4.51
    with put(T(-4.5, 5.11, 0), black, red, white, plastic, metal, pillow, gold):
        # star base on casters
        for k in range(5):
            a = k / 5 * TAU + math.pi / 2
            c, s = math.cos(a), math.sin(a)
            plastic.tube([(c * 0.1, s * 0.1, F + 0.72), (c * 0.8, s * 0.8, F + 0.62), (c * 1.55, s * 1.55, F + 0.46)], [0.2, 0.16, 0.11], sides=6)
            red.box((0.5, 0.12, 0.06), at=(c * 1.1, s * 1.1, F + 0.68), rot=(0, 9, math.degrees(a)))
            metal.tube([(c * 1.5, s * 1.5, F + 0.5), (c * 1.5, s * 1.5, F + 0.3)], [0.07, 0.07], sides=5)
            for d in (-0.11, 0.11):
                lathe(plastic, [(0.17, -0.06), (0.2, 0.0), (0.17, 0.06)], at=(c * 1.5 - s * d, s * 1.5 + c * d, F + 0.2), rot=(0, 90, math.degrees(a) + 90), seg=10)
        lathe(plastic, [(0.3, F + 0.5), (0.32, F + 0.82), (0.24, F + 0.9)], seg=10)
        lathe(plastic, [(0.2, F + 0.85), (0.18, F + 1.4)], seg=8)
        lathe(metal, [(0.11, F + 1.3), (0.11, 3.9)], seg=8)
        soft(plastic, (1.3, 1.5, 0.24), at=(0, -0.05, 3.88), c=0.06)
        metal.tube([(0.5, 0.2, 3.86), (1.3, 0.35, 3.82), (1.42, 0.36, 3.84)], [0.05, 0.05, 0.09], sides=6)
        # seat: centre cushion, side bolsters, white piping, a rolled front
        soft(black, (2.36, 2.3, 0.5), at=(0, 0.05, top - 0.25), c=0.14)
        for i in (-1, 1):
            black.loft([[(i * 1.16, y, top - 0.5), (i * 1.16, y, top - 0.1), (i * 1.3, y, top + 0.1 * k), (i * 1.46, y, top - 0.06), (i * 1.42, y, top - 0.5)] for y, k in ((-1.0, 0.4), (-0.6, 1.2), (0.7, 1.2), (1.12, 0.2))])
            red.loft([[(i * 1.42, y, top - 0.42), (i * 1.485, y, top - 0.3), (i * 1.485, y, top - 0.14), (i * 1.42, y, top - 0.08)] for y in (-0.8, 0.9)])
            white.tube([(i * 1.12, -0.95, top - 0.06), (i * 1.14, 0.0, top - 0.03), (i * 1.12, 1.02, top - 0.07)], [0.045] * 3, sides=5)
        for y in (-0.35, 0.35):  # stitched channels: thin welts across
            white.box((1.9, 0.05, 0.06), at=(0, y, top - 0.018))
        soft(red, (2.1, 0.2, 0.34), at=(0, 1.16, top - 0.28), c=0.07)
        # the hinge plates
        for i in (-1, 1):
            lathe(plastic, [(0.34, -0.1), (0.34, 0.1), (0.2, 0.15)], at=(i * 1.36, -1.02, top - 0.12), rot=(0, i * 90, 0), seg=10)
            lathe(gold, [(0.12, 0.1), (0.12, 0.18)], at=(i * 1.36, -1.02, top - 0.12), rot=(0, i * 90, 0), seg=8)
        # backrest, leaning back: a winged shell, padded panels, slots with rims, pillows
        with put(T(0, -1.06, top - 0.1, rot=(9, 0, 0)), black, red, white, plastic, pillow, gold):
            half = [(0.95, 0.0), (1.18, 0.5), (1.02, 1.1), (1.06, 1.5), (1.4, 2.0), (1.42, 2.45), (1.1, 2.75), (0.92, 3.2), (0.78, 3.52), (0.4, 3.66)]
            line = half + [(-x, z) for x, z in reversed(half)]
            slab(black, line, -0.42, 0.0, 0.1)
            # side wings that hug you, in the accent colour
            for i in (-1, 1):
                wing = [(0.86, 0.12), (1.1, 0.5), (0.96, 1.1), (0.99, 1.52), (1.32, 2.02), (1.33, 2.4), (1.04, 2.66), (0.72, 2.2), (0.66, 1.2), (0.7, 0.3)]
                wing = [(i * x, z) for x, z in wing]
                slab(red, wing, -0.1, 0.12, 0.08, 0.0)
                tr = [(i * 0.68, 0.12, 0.3), (i * 0.64, 0.12, 1.2), (i * 0.7, 0.12, 2.18), (i * 1.02, 0.12, 2.66)]
                white.tube([(x, 0.06, z) for x, _, z in tr], [0.045] * 4, sides=5)
            for k in range(4):  # ribbed padding down the middle
                soft(black, (1.2, 0.24, 0.44), at=(0, 0.0, 0.4 + k * 0.46), c=0.1)
            # slots for the headrest strap
            for i in (-1, 1):
                pts = [(i * 0.28, 2.6), (i * 0.66, 2.5), (i * 0.64, 2.8), (i * 0.3, 2.86)]
                slab(red, pts, -0.2, 0.06, 0.0)
                slab(plastic, inset(pts, 0.06), -0.2, 0.095, 0.0)
            # backs: an emblem and stripes
            slab(red, [(-0.5, 0.4), (0.5, 0.4), (0.66, 1.1), (0.56, 2.0), (-0.56, 2.0), (-0.66, 1.1)], -0.48, -0.3, 0.0, 0.05)
            with put(T(0, -0.46, 1.2, rot=(0, 0, 180)), gold):
                slab(gold, [(x * 0.95, z * 0.95) for x, z in BOLT], -0.1, 0.08, 0.04, 0.0)
            for i in (-1, 1):  # racing stripes and piping down the shell's back
                slab(red, [(i * x, z) for x, z in ((0.84, 0.5), (0.98, 0.56), (0.84, 1.12), (0.88, 1.5), (1.2, 2.06), (1.2, 2.36), (1.04, 2.46), (0.72, 1.6), (0.7, 1.1))], -0.47, -0.3, 0.0, 0.04)
                white.tube([(i * x, -0.42, z) for x, z in ((0.62, 2.3), (0.7, 2.9), (0.56, 3.3), (0.2, 3.4))], [0.04] * 4, sides=4)
            white.tube([(-0.62, -0.42, 2.3), (0.62, -0.42, 2.3)], [0.04, 0.04], sides=4)
            with put(T(0, -0.42, 2.86, rot=(0, 0, 180)), white, plastic):
                slab(white, [(x * 0.62, -0.24 + z * 0.7) for x, z in SLIME_LINE], -0.1, 0.06)
                for i in (-1, 1):
                    slab(plastic, ngon(0.055, 6, i * 0.12, -0.02), -0.05, 0.1)
            # headrest pillow on its strap, and the lumbar pillow
            cushion(pillow, 1.25, 0.72, 0.42, T(0, 0.14, 3.0, rot=(90, 0, 0)), seg=16, n=4.0)
            plastic.tube([(-0.66, 0.02, 2.72), (-0.45, 0.16, 2.9), (0.45, 0.16, 2.9), (0.66, 0.02, 2.72)], [0.07] * 4, sides=4)
            cushion(pillow, 1.4, 0.8, 0.4, T(0, 0.16, 0.62, rot=(90, 0, 0)), seg=16, n=4.0)
            with put(T(0, 0.3, 3.0), red):
                slab(red, [(x, z) for x, z in star(0.18)], 0.0, 0.085)
        # armrests
        for i in (-1, 1):
            soft(plastic, (0.6, 0.44, 0.2), at=(i * 1.3, -0.1, top - 0.62), c=0.05)
            soft(plastic, (0.2, 0.42, 1.2), at=(i * 1.62, -0.1, top - 0.1), c=0.05)
            soft(metal, (0.14, 0.28, 0.7), at=(i * 1.62, -0.1, top + 0.66), c=0.03)
            red.box((0.24, 0.12, 0.3), at=(i * 1.62, -0.1, top + 0.3))
            soft(plastic, (0.5, 1.4, 0.2), at=(i * 1.62, 0.05, top + 1.02), c=0.08)
    return [black, red, white, plastic, metal, pillow, gold]


# =============================================================================== 6. the rug


def room_rug():
    base = P("Field", "Carpet", (172, 70, 58))
    navy = P("Border", "Carpet", (48, 70, 108))
    cream = P("Cream", "Carpet", (240, 226, 196))
    gold = P("Gold", "Carpet", (226, 170, 80))
    teal = P("Teal", "Carpet", (74, 142, 138))
    x0, x1, y0, y1 = -3.3, 4.3, 1.75, 10.35
    lo, hi = F + 0.03, F + 0.06
    b = 1.15
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def flat(p, pts, top=hi):
        plate(p, pts, F - 0.06 if top == lo else F - 0.02, top)

    def box(p, a, c, d, e, top=hi):
        flat(p, [(a, d), (c, d), (c, e), (a, e)], top)

    def ring(p, m0, m1):
        """A rectangular band, from m0 to m1 inside the edge."""
        rings = []
        for m, z in ((m0, F - 0.02), (m0, hi), (m1, hi), (m1, F - 0.02)):
            rings.append([(x0 + m, y0 + m, z), (x1 - m, y0 + m, z), (x1 - m, y1 - m, z), (x0 + m, y1 - m, z)])
        hoop(p, rings)

    box(base, x0 + b, x1 - b, y0 + b, y1 - b, lo)
    for a, c, d, e in ((x0, x0 + b, y0, y1), (x1 - b, x1, y0, y1), (x0 + b, x1 - b, y0, y0 + b), (x0 + b, x1 - b, y1 - b, y1)):
        box(navy, a, c, d, e, lo)
    ring(cream, 0.03, 0.18)
    ring(gold, 0.24, 0.32)
    ring(cream, b - 0.14, b + 0.04)
    ring(gold, b + 0.14, b + 0.22)
    # the border: diamonds and dots between the lines
    for side in range(4):
        horiz = side < 2
        a0, a1 = (x0, x1) if horiz else (y0, y1)
        n = 8 if horiz else 9
        step = (a1 - a0 - 2 * b) / n
        for i in range(n):
            u = a0 + b + (i + 0.5) * step
            v = (y0 + 0.665, y1 - 0.665, x0 + 0.665, x1 - 0.665)[side]
            px, py = (u, v) if horiz else (v, u)
            flat(teal if i % 2 else gold, ngon(0.26 if i % 2 else 0.3, 4, px, py))
            if i < n - 1:
                qx, qy = (u + step / 2, v) if horiz else (v, u + step / 2)
                flat(cream, ngon(0.08, 6, qx, qy))
    for sx in (x0 + 0.665, x1 - 0.665):
        for sy in (y0 + 0.665, y1 - 0.665):
            flat(cream, star(0.36, 0.5, 4, sx, sy, math.pi / 4))
    # the medallion: nested stepped diamonds, with a tower star at its heart
    def diamond(k):
        return [(cx - 2.0 * k, cy), (cx, cy - 2.75 * k), (cx + 2.0 * k, cy), (cx, cy + 2.75 * k)]

    def dring(p, k0, k1):
        hoop(p, [[(x, y, z) for x, y in diamond(k)] for k, z in ((k0, F - 0.02), (k0, hi), (k1, hi), (k1, F - 0.02))])

    dring(cream, 1.0, 0.9)
    dring(navy, 0.86, 0.6)
    dring(gold, 0.57, 0.5)
    flat(teal, diamond(0.46))
    # eight-pointed heart star sits in its own hole of colour: raised a hair above the teal
    plate(cream, star(0.62, 0.45, 4, cx, cy, math.pi / 4), F - 0.02, hi + 0.035, 0.01)
    plate(gold, ngon(0.16, 8, cx, cy), F - 0.02, hi + 0.07, 0.01)
    # corner sprays in the field
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = cx + sx * 1.82, cy + sy * 2.35
            flat(gold, ngon(0.24, 4, px, py))
            for dx, dy, r in ((0.42, 0.0, 0.15), (0.0, 0.46, 0.15), (-0.4, 0.06, 0.12), (0.02, -0.46, 0.12)):
                flat(teal if r > 0.13 else cream, ngon(r, 6, px + sx * dx, py + sy * dy))
    # tassels at both ends
    for yy, s in ((y0, -1), (y1, 1)):
        for i in range(26):
            x = x0 + 0.14 + i * (x1 - x0 - 0.28) / 25
            j = 0.03 * math.sin(i * 2.3)
            cream.box((0.12, 0.3 + j, 0.06), at=(x + j, yy + s * 0.14, F + 0.02), rot=(0, 0, j * 200))
    return [base, navy, cream, gold, teal]


# =============================================================================== 7. around the room


def room_dresser():
    white = P("Paint", "SmoothPlastic", (246, 238, 222))
    sage = P("Drawers", "Wood", (150, 184, 172))
    dark = P("Inside", "Wood", (112, 78, 52))
    gold = P("Gold", "Metal", BRASS, variant="Gold")
    glass = P("MirrorGlass", "Glass", (188, 212, 226))
    pink = P("Pink", "SmoothPlastic", PINK)
    red = P("Red", "SmoothPlastic", (206, 48, 70))
    black = P("Black", "SmoothPlastic", BLACK)
    petal = P("White", "SmoothPlastic", PETAL)
    bottle = P("Perfume", "Glass", (232, 160, 190), transparency=0.35)
    violet = P("Violet", "SmoothPlastic", VIOLET)
    cloth = P("Clothes", "Fabric", (232, 130, 120))
    bulbs = P("MirrorBulbs", "SmoothPlastic", (255, 240, 208))
    with put(T(-12.1, -2.1, F, rot=(0, 0, -90)), white, sage, dark, gold, glass, pink, red, black, petal, bottle, violet, cloth, bulbs):
        w, d, h = 4.2, 2.7, 4.0
        for sx in (-1, 1):
            for sy in (-1, 1):
                lathe(white, [(0.12, 0.0), (0.16, 0.12), (0.22, 0.34), (0.16, 0.5), (0.24, 0.62)], at=(sx * (w / 2 - 0.28), sy * (d / 2 - 0.3), 0), seg=8)
        soft(white, (w, d, 0.3), at=(0, 0, 0.68), c=0.07)
        bx(white, -w / 2 + 0.12, w / 2 - 0.12, -d / 2 + 0.08, d / 2 - 0.2, 0.7, h - 0.15)
        for s in (-1, 1):  # corner posts, recessed side panels
            soft(white, (0.3, 0.3, h - 0.7), at=(s * (w / 2 - 0.16), d / 2 - 0.22, h / 2 + 0.2), c=0.05)
            with put(T(s * (w / 2 - 0.12), -0.1, 2.3, rot=(0, 0, -s * 90)), white):
                sweep(white, rect(-1.15, 1.15, -1.3, 1.3), bar(0, 0.22, -0.05, 0.09, 0.04), closed=True)
        soft(white, (w + 0.24, d + 0.16, 0.26), at=(0, 0.0, h - 0.13), c=0.09)
        # drawers: two small over two wide; the third is open with a sleeve hanging out
        y = d / 2 - 0.2
        for x0, x1, z0, z1, out, pulls in ((-1.78, -0.06, 2.95, 3.62, 0, 1), (0.06, 1.78, 2.95, 3.62, 0, 1), (-1.78, 1.78, 1.98, 2.83, 0.38, 2), (-1.78, 1.78, 0.96, 1.86, 0, 2)):
            slab(dark, rect(x0 - 0.03, x1 + 0.03, z0 - 0.03, z1 + 0.03), y - 0.1, y + 0.02)
            if out:
                bx(dark, x0 + 0.1, x1 - 0.1, y - 0.3, y + out, z0 + 0.1, z0 + 0.2)
                for s in (x0 + 0.1, x1 - 0.22):
                    bx(dark, s, s + 0.12, y - 0.3, y + out, z0 + 0.1, z1 - 0.12)
            slab(sage, rect(x0, x1, z0, z1), y + out - 0.05, y + out + 0.14, 0.05, 0.0)
            sweep(white, rect(x0 + 0.1, x1 - 0.1, z0 + 0.1, z1 - 0.1), bar(0, 0.07, y + out + 0.1, y + out + 0.18, 0.02), closed=True)
            for k in range(pulls):
                px = (x0 + x1) / 2 + (0 if pulls == 1 else (-0.95 if k == 0 else 0.95))
                lathe(gold, [(0.07, 0), (0.07, 0.08), (0.14, 0.14), (0.14, 0.22)], at=(px, y + out + 0.12, (z0 + z1) / 2), rot=(-90, 0, 0), seg=8, tip=0.27)
        cushion(cloth, 2.9, 0.6, 0.5, T(0, y + 0.1, 2.72))
        sheet(cloth, [[(-0.6 + 0.4 * u + 0.05 * math.sin(v * 2), y + 0.16 + yy + 0.03 * math.sin(u * 6), z) for u in range(4)] for v, (yy, z) in enumerate(((0.0, 2.9), (0.3, 2.96), (0.46, 2.9), (0.5, 2.5), (0.5, 2.0), (0.52, 1.55)))], (0, -0.1, -0.05))
        sheet(petal, [[(1.15 + 0.22 * u, y + 0.18 + yy, z - 0.1 * (u == 1)) for u in range(3)] for yy, z in ((0.0, 2.86), (0.3, 2.94), (0.43, 2.86), (0.46, 2.4))], (0, -0.08, -0.05))
        # the mirror, between posts, with bulbs round it like a film star's
        with put(T(0, -d / 2 + 0.36, h), white, gold, glass, bulbs):
            for s in (-1, 1):
                lathe(white, [(0.16, -0.02), (0.18, 0.1), (0.1, 0.3), (0.13, 1.2), (0.1, 1.9), (0.16, 2.0), (0.12, 2.1)], at=(s * 1.45, 0, 0), seg=8, tip=2.3)
                gold.ball(0.1, at=(s * 1.3, 0.02, 1.7), subdiv=1)
            oval = [(1.12 * math.cos(a), 1.72 + 1.42 * math.sin(a)) for a in [k / 20 * TAU for k in range(20)]]
            sweep(gold, oval, [(0.14, -0.1), (0.14, 0.12), (0.06, 0.2), (-0.1, 0.16), (-0.14, 0.04), (-0.14, -0.1)], closed=True)
            slab(white, [(x * 0.98, 1.72 + (z - 1.72) * 0.98) for x, z in oval], -0.14, 0.0)
            slab(glass, [(x * 0.95, 1.72 + (z - 1.72) * 0.95) for x, z in oval], -0.05, 0.05)
            for k in range(9):
                a = math.radians(-20 + k * 27.5)
                bulbs.ball(0.11, at=(1.14 * math.cos(a), 0.22, 1.72 + 1.44 * math.sin(a)), subdiv=1)
            slab(gold, heart(0.42, 0, 3.28), -0.06, 0.14, 0.04)
        # on top: a runner, tray, perfumes, lipsticks, brushes, palette, jewellery tree, hand mirror
        t = h
        plate(pink, rrect(2.6, 1.1, 0.12, 2, 0.2, 0.42), t - 0.05, t + 0.035)
        with put(T(-1.45, 0.35, t), gold, pink, petal):  # jewellery tree
            lathe(gold, [(0.34, -0.02), (0.34, 0.06), (0.2, 0.14), (0.07, 0.24), (0.06, 1.5)], seg=10, tip=1.64)
            for z, l in ((1.36, 0.46), (0.98, 0.58)):
                gold.tube([(-l, 0, z - 0.04), (-l * 0.5, 0, z + 0.05), (0, 0, z), (l * 0.5, 0, z + 0.05), (l, 0, z - 0.04)], [0.035, 0.05, 0.05, 0.05, 0.035], sides=5)
            for x, z, l, p in ((-0.42, 1.34, 0.5, pink), (0.3, 1.38, 0.62, petal), (-0.5, 0.96, 0.36, petal), (0.5, 0.96, 0.42, pink)):
                pts = [(x - 0.1, 0.05, z + 0.02), (x - 0.12, 0.08, z - l * 0.5), (x, 0.08, z - l), (x + 0.12, 0.08, z - l * 0.5), (x + 0.1, 0.05, z + 0.02)]
                gold.tube(pts, [0.028] * 5, sides=4)
                p.ball(0.075, at=(x, 0.09, z - l - 0.03), subdiv=1)
        for x, yy, p, k in ((-0.35, 0.1, bottle, 0), (0.02, 0.02, violet, 1), (0.34, 0.14, bottle, 2)):
            with put(T(x, yy, t + 0.03), p, gold):
                if k == 1:
                    lathe(p, [(0.14, 0), (0.2, 0.1), (0.2, 0.3), (0.06, 0.42), (0.06, 0.5)], seg=8)
                    gold.ball(0.1, at=(0, 0, 0.56), subdiv=1)
                else:
                    soft(p, (0.3, 0.2, 0.42), at=(0, 0, 0.21), c=0.05)
                    lathe(gold, [(0.07, 0.4), (0.07, 0.5), (0.1, 0.5), (0.1, 0.62)], seg=6)
        for x, yy, p in ((0.75, 0.5, red), (0.98, 0.62, pink)):
            with put(T(x, yy, t + 0.03), black, gold, p):
                lathe(black, [(0.09, 0), (0.09, 0.2)], seg=8)
                lathe(gold, [(0.075, 0.18), (0.075, 0.28)], seg=8)
                lathe(p, [(0.06, 0.26), (0.06, 0.36)], seg=8, tip=0.46)
        with put(T(1.1, 0.12, t), petal, black, pink, dark):  # brushes in a cup
            lathe(petal, [(0.2, -0.02), (0.24, 0.36), (0.2, 0.36), (0.17, 0.1)], seg=10)
            for k in range(5):
                a = k * 1.3
                ox, oy = math.cos(a), math.sin(a)
                dark.tube([(ox * 0.05, oy * 0.05, 0.1), (ox * 0.17, oy * 0.17, 0.66)], [0.03, 0.035], sides=5)
                pink.tube([(ox * 0.17, oy * 0.17, 0.64), (ox * 0.2, oy * 0.2, 0.78)], [0.045, 0.07], sides=5, tip=(ox * 0.21, oy * 0.21, 0.9))
        with put(T(0.0, 0.62, t + 0.02, rot=(0, 0, 14)), black, pink, red, violet, glass):  # eyeshadow palette
            soft(black, (0.72, 0.46, 0.08), at=(0, 0, 0.04), c=0.02)
            black.box((0.72, 0.07, 0.46), at=(0, -0.27, 0.26), rot=(14, 0, 0))
            for i in range(6):
                (pink, red, violet)[i % 3].box((0.17, 0.15, 0.04), at=(-0.21 + (i % 3) * 0.21, -0.09 + (i // 3) * 0.19, 0.092))
        for x, yy, p in ((1.55, 0.6, red), (1.72, 0.4, violet), (1.5, 0.95, pink)):  # nail polish
            lathe(p, [(0.09, t - 0.02), (0.1, t + 0.14), (0.05, t + 0.18)], at=(x, yy, 0), seg=8)
            lathe(black, [(0.045, t + 0.16), (0.035, t + 0.38)], at=(x, yy, 0), seg=6)
    return [white, sage, dark, gold, glass, pink, red, black, petal, bottle, violet, cloth, bulbs]


def room_chair_reading():
    fabric = P("Fabric", "Fabric", (212, 140, 66))
    seat = P("Seat", "Fabric", (228, 162, 86))
    wood = P("Legs", "Wood", (112, 72, 44))
    button = P("Buttons", "Fabric", (166, 100, 44))
    blanket = P("Blanket", "Fabric", (92, 150, 148))
    stripe = P("BlanketStripe", "Fabric", (240, 230, 206))
    pad = P("Cushion", "Fabric", (206, 88, 84))
    cover = P("BookCover", "SmoothPlastic", NAVY)
    page = P("BookPages", "SmoothPlastic", CANVAS)
    with put(T(-11.78, -7.35, F, rot=(0, 0, -72)), fabric, seat, wood, button, blanket, stripe, pad, cover, page):
        for sx in (-1, 1):
            for sy in (-1, 1):
                wood.tube([(sx * 1.12, sy * 1.02, 0), (sx * 1.0, sy * 0.92, 0.62)], [0.09, 0.15], sides=6)
        soft(fabric, (2.5, 2.3, 0.72), at=(0, 0, 0.86), c=0.14)
        soft(seat, (1.86, 2.1, 0.5), at=(0, 0.2, 1.4), c=0.18)
        # the back: an arched, buttoned pad with wings
        line = [(-1.2, 0.6), (1.2, 0.6), (1.3, 2.2), (1.22, 3.3), (0.86, 3.8), (0.4, 3.98), (-0.4, 3.98), (-0.86, 3.8), (-1.22, 3.3), (-1.3, 2.2)]
        with put(T(0, -0.72, 0, rot=(7, 0, 0)), fabric, seat, button):
            slab(fabric, line, -0.46, 0.06, 0.12)
            slab(seat, [(x * 0.82, 1.2 + (z - 0.6) * 0.78) for x, z in line], -0.2, 0.2, 0.12, 0.0)
            for x, z in ((-0.5, 2.3), (0, 2.3), (0.5, 2.3), (-0.25, 2.85), (0.25, 2.85), (0.0, 3.35)):
                lathe(button, [(0.11, 0.1), (0.11, 0.24)], at=(x, 0, z), rot=(-90, 0, 0), seg=6, tip=0.28)
        for s in (-1, 1):
            fabric.loft([[(s * x, y, z) for x, y, z in ring] for ring in (
                [(0.98, -0.75, 1.9), (1.36, -0.75, 1.9), (1.36, 0.1, 1.9), (1.02, 0.1, 1.9)],
                [(0.98, -0.9, 2.9), (1.38, -0.9, 2.9), (1.42, 0.0, 2.9), (1.06, 0.05, 2.9)],
                [(0.96, -1.0, 3.5), (1.28, -1.0, 3.5), (1.3, -0.42, 3.46), (1.02, -0.4, 3.46)])])
            # rolled arms
            soft(fabric, (0.5, 2.1, 1.0), at=(s * 1.16, 0.06, 1.46), c=0.12)
            fabric.tube([(s * 1.2, -0.95, 2.0), (s * 1.2, 1.1, 2.0)], [0.3, 0.3], sides=10)
            lathe(seat, [(0.2, 0.0), (0.2, 0.05)], at=(s * 1.2, 1.08, 2.0), rot=(-90, 0, 0), seg=10, tip=0.09)
        # cushion, a striped blanket over one arm and down the front, her open book
        cushion(pad, 1.35, 1.35, 0.6, T(-0.12, -0.28, 2.2, rot=(62, 0, 12)), seg=16, n=4.0)
        path = [(0.62, 1.7), (0.86, 2.02), (1.02, 2.28), (1.22, 2.37), (1.42, 2.28), (1.54, 2.02), (1.56, 1.6), (1.58, 1.1), (1.64, 0.72)]
        for k in range(5):
            piece = stripe if k in (1, 3) else blanket
            y0, y1 = -0.35 + k * 0.26, -0.35 + (k + 1) * 0.26 + 0.02
            g = [[(x + 0.03 * math.sin(i * 1.7 + k), y + 0.05 * math.sin(i), z + (0.016 if k % 2 else 0)) for y in (y0, y1)] for i, (x, z) in enumerate(path)]
            sheet(piece, g, lambda i, j: Vector((-0.12 if i > 3 else 0.02, 0, -0.14 if i < 6 else 0)))
        for k in range(6):
            stripe.tube([(1.64, -0.28 + k * 0.23, 0.76), (1.66, -0.28 + k * 0.23, 0.52)], [0.05, 0.065], sides=5)
        with put(T(0.22, 0.62, 1.7, rot=(0, 0, 160)), cover, page):
            for s in (-1, 1):
                cover.box((0.56, 0.82, 0.06), at=(s * 0.27, 0, 0.06), rot=(0, -s * 9, 0))
                page.box((0.5, 0.76, 0.1), at=(s * 0.26, 0, 0.12), rot=(0, -s * 9, 0))
    return [fabric, seat, wood, button, blanket, stripe, pad, cover, page]


def room_mirror():
    wood = P("Frame", "SmoothPlastic", HONEY)
    dark = P("Stand", "Wood", (116, 76, 46))
    glass = P("Mirror", "Glass", (190, 214, 228))
    gold = P("Gold", "Metal", BRASS, variant="Gold")
    scarf = P("Scarf", "Fabric", (214, 96, 92))
    scarf2 = P("ScarfStripe", "Fabric", (244, 226, 190))
    with put(T(11.15, 2.3, F, rot=(0, 0, 108)), wood, dark, glass, gold, scarf, scarf2):
        # feet and posts
        for s in (-1, 1):
            dark.poly_yz([(-0.75, 0.0), (-0.5, 0.0), (-0.3, 0.16), (0.3, 0.16), (0.5, 0.0), (0.75, 0.0), (0.6, 0.3), (0.2, 0.46), (-0.2, 0.46), (-0.6, 0.3)], 0.26, x=s * 1.3)
            lathe(dark, [(0.16, 0.3), (0.18, 0.5), (0.1, 0.7), (0.13, 2.4), (0.1, 3.6), (0.16, 3.7), (0.16, 3.9), (0.1, 3.98)], at=(s * 1.3, 0, 0), seg=8, tip=4.2)
            lathe(gold, [(0.12, -0.12), (0.12, 0.1)], at=(s * 1.22, 0, 2.95), rot=(0, 90, 0), seg=8)
        bx(dark, -1.2, 1.2, -0.1, 0.1, 0.42, 0.64, 0.04)
        # the glass tilts in an arched frame
        with put(T(0, 0, 2.95, rot=(8, 0, 0)), wood, glass, gold):
            arch = [(-0.98, -2.1), (0.98, -2.1), (0.98, 1.7)] + [(0.98 * math.cos(a), 1.7 + 0.62 * math.sin(a)) for a in [k / 8 * math.pi for k in range(1, 8)]] + [(-0.98, 1.7)]
            sweep(wood, arch, [(0.1, -0.12), (0.1, 0.1), (0.04, 0.16), (-0.1, 0.16), (-0.16, 0.08), (-0.16, -0.12)], closed=True)
            slab(wood, inset(arch, 0.04), -0.1, -0.02)
            slab(glass, inset(arch, 0.06), -0.06, 0.045)
            slab(gold, star(0.2, 0.5, 4, 0, 2.46), -0.05, 0.2)
        # a scarf slung over one post, its ends hanging at different heights
        for y, z1, ph in ((0.22, 1.7, 0.0), (-0.22, 2.3, 1.4)):
            for k in range(5):
                za, zb = lerp(4.02, z1, k / 5), lerp(4.02, z1, (k + 1) / 5) - 0.02
                p = scarf2 if k in (1, 3) else scarf
                wide = 0.02 * (k % 2)
                rows = []
                for q in range(3):
                    z = lerp(za, zb, q / 2)
                    w = 0.2 + wide + 0.1 * (4.02 - z) / 2.3
                    c = -1.32 + 0.04 * math.sin(z * 3 + ph)
                    yy = y * (0.75 + 0.35 * min(1.0, (4.02 - z) * 2)) + 0.03 * math.sin(z * 4 + ph)
                    rows.append([(c - w, yy - 0.04 * (1 if y > 0 else -1), z), (c - w * 0.3, yy + 0.05 * (1 if y > 0 else -1), z), (c + w * 0.35, yy - 0.02 * (1 if y > 0 else -1), z), (c + w, yy + 0.02 * (1 if y > 0 else -1), z)])
                sheet(p, rows, (0, (-0.09 - wide) if y > 0 else (0.09 + wide), 0))
            for q in range(5):
                x = -1.32 - 0.24 + q * 0.12
                scarf.tube([(x, y * 1.1, z1 + 0.04), (x + 0.01, y * 1.1, z1 - 0.26)], [0.05, 0.04], sides=4)
        torus(scarf, 0.2, 0.1, at=(-1.32, 0, 3.98), seg=10, sides=5, squash=(1.0, 1.25))
    return [wood, dark, glass, gold, scarf, scarf2]


def room_chest():
    rng = rng_for("RoomChest")
    wood = P("Wood", "WoodPlanks", (150, 100, 60))
    dark = P("WoodDark", "Wood", (108, 70, 42))
    iron = P("Iron", "Metal", IRON)
    cloth = P("SeatPad", "Fabric", (96, 150, 146))
    basket = P("Basket", "Wood", (206, 164, 104))
    leafp = P("Leaves", "SmoothPlastic", LEAF)
    leafd = P("LeavesDark", "SmoothPlastic", LEAF_DARK)
    pink = P("Roses", "SmoothPlastic", PINK)
    cream = P("Cream", "SmoothPlastic", PETAL)
    violet = P("Violet", "SmoothPlastic", VIOLET)
    navy = P("BookNavy", "SmoothPlastic", NAVY)
    red = P("BookRed", "SmoothPlastic", (196, 74, 70))
    with put(T(10.1, -9.45, F), wood, dark, iron, cloth, basket, leafp, leafd, pink, cream, violet, navy, red):
        w, d = 4.2, 1.9
        bx(wood, -w / 2 + 0.1, w / 2 - 0.1, -d / 2 + 0.08, d / 2 - 0.1, 0.2, 1.6)
        soft(dark, (w + 0.18, d + 0.18, 0.34), at=(0, 0, 0.3), c=0.06)
        for s in (-1, 1):
            for sy in (-1, 1):
                soft(dark, (0.34, 0.34, 1.5), at=(s * (w / 2 - 0.14), sy * (d / 2 - 0.14), 0.9), c=0.06)
                soft(dark, (0.5, 0.5, 0.18), at=(s * (w / 2 - 0.22), sy * (d / 2 - 0.22), 0.07), c=0.05)
            iron.tube([(s * (w / 2 - 0.1), -0.3, 1.1), (s * (w / 2 + 0.14), -0.3, 1.0), (s * (w / 2 + 0.14), 0.3, 1.0), (s * (w / 2 - 0.1), 0.3, 1.1)], [0.05] * 4, sides=5)
        for x in (-0.95, 0.95):
            slab(dark, rect(x - 0.82, x + 0.82, 0.55, 1.5), d / 2 - 0.2, d / 2 - 0.02, 0.05, 0.0)
            slab(wood, rect(x - 0.62, x + 0.62, 0.72, 1.34), d / 2 - 0.2, d / 2 + 0.02, 0.06, 0.0)
        soft(dark, (w + 0.2, d + 0.16, 0.3), at=(0, 0, 1.72), c=0.09)
        # lid straps and a hasp
        for x in (-1.5, 1.5):
            bx(iron, x - 0.13, x + 0.13, -d / 2 - 0.1, d / 2 + 0.12, 1.6, 1.92, 0.03)
        slab(iron, [(-0.2, 1.3), (0.2, 1.3), (0.26, 1.8), (-0.26, 1.8)], d / 2 - 0.1, d / 2 + 0.16, 0.03)
        # a padded seat on the lid's right half
        cushion(cloth, 1.9, 1.55, 0.42, T(0.45, 0.0, 2.0), seg=20, n=6.0, flat=0.3)
        for x in (0.1, 0.8):
            for yy in (-0.3, 0.3):
                lathe(cream, [(0.07, 2.12), (0.07, 2.21)], at=(x, yy, 0), seg=6, tip=2.23)
        # books piled at the far right
        book(navy, cream, 0.9, 1.15, 0.2, T(1.62, 0.05, 1.9, rot=(0, 0, 8)))
        book(red, cream, 0.85, 1.05, 0.17, T(1.6, 0.05, 2.1, rot=(0, 0, -10)))
        book(violet, cream, 0.7, 0.95, 0.15, T(1.62, 0.08, 2.27, rot=(0, 0, 4)))
        # a flower basket on the left
        with put(T(-1.35, 0.05, 1.87), basket, leafp, leafd, pink, cream, violet):
            for k in range(5):
                r = 0.6 + 0.035 * k
                torus(basket, r, 0.1, at=(0, 0, 0.08 + k * 0.13), seg=14, sides=5, squash=(1.2, 0.95))
            lathe(basket, [(0.62, 0.02), (0.74, 0.6)], seg=12, squash=(1.18, 0.93))
            basket.tube(spline([(-0.88, 0, 0.5), (-0.8, 0, 1.2), (0, 0, 1.62), (0.8, 0, 1.2), (0.88, 0, 0.5)], 10), [0.07] * 11, sides=5)
            spots = []
            for k in range(13):
                a, r = k * 2.4, 0.6 * math.sqrt((k + 0.5) / 13)
                x, y, z = math.cos(a) * r * 1.2, math.sin(a) * r, 0.95 - 0.45 * (r / 0.6) ** 2 + rng.uniform(-0.05, 0.08)
                spots.append((x, y, z))
                if k % 3 == 2:  # lavender spikes
                    tip = (x * 1.25, y * 1.2, z + 0.55)
                    leafd.tube([(x * 0.5, y * 0.5, 0.4), tip], [0.03, 0.025], sides=4)
                    for q in range(4):
                        violet.ball(0.09 - 0.012 * q, at=(x * (1.02 + 0.07 * q), y * (1.0 + 0.06 * q), z + 0.14 + 0.15 * q), subdiv=1)
                else:
                    p = pink if k % 3 == 0 else cream
                    lathe(p, [(0.07, -0.1), (0.2, 0.0), (0.23, 0.12), (0.16, 0.17)], at=(x, y, z), rot=(-y * 40, x * 40, 0), seg=7, spin=k)
                    lathe(p, [(0.09, 0.12), (0.12, 0.2)], at=(x, y, z), rot=(-y * 40, x * 40, 0), seg=5, spin=k + 1, tip=0.16)
            for k in range(16):
                a = k * 2.4 + 0.5
                leaf(leafp if k % 2 else leafd, (math.cos(a) * 0.5, math.sin(a) * 0.42, 0.55), (math.cos(a), math.sin(a), rng.uniform(0.2, 1.0)), (0, 0, 1), rng.uniform(0.4, 0.6), 0.24, droop=0.25)
    return [wood, dark, iron, cloth, basket, leafp, leafd, pink, cream, violet, navy, red]


def trophy(p, base, m, h=1.0):
    with put(m, p, base):
        base.box((0.4 * h, 0.4 * h, 0.22 * h), at=(0, 0, 0.1 * h), taper=(0.8, 0.8))
        lathe(p, [(0.14 * h, 0.2 * h), (0.05 * h, 0.3 * h), (0.06 * h, 0.4 * h), (0.24 * h, 0.58 * h), (0.28 * h, 0.95 * h), (0.22 * h, 0.95 * h), (0.16 * h, 0.7 * h)], seg=10)
        for s in (-1, 1):
            torus(p, 0.14 * h, 0.035 * h, at=(s * 0.28 * h, 0, 0.74 * h), rot=(90, 0, 0), seg=8, sides=4)


def room_shelves():
    rng = rng_for("RoomShelves")
    wood = P("Wood", "Wood", (158, 106, 62))
    iron = P("Brackets", "Metal", IRON)
    red = P("Red", "SmoothPlastic", RED)
    navy = P("Navy", "SmoothPlastic", NAVY)
    teal = P("Teal", "SmoothPlastic", TEAL_LIGHT)
    yellow = P("Yellow", "SmoothPlastic", YELLOW)
    cream = P("Cream", "SmoothPlastic", CANVAS)
    violet = P("Violet", "SmoothPlastic", VIOLET)
    gold = P("Gold", "Metal", BRASS, variant="Gold")
    black = P("Black", "SmoothPlastic", BLACK)
    clay = P("Pots", "Sandstone", TERRA_LIGHT)
    soil = P("Soil", "Ground", (74, 52, 40))
    leafp = P("Leaves", "SmoothPlastic", LEAF)
    leafd = P("LeavesDark", "SmoothPlastic", LEAF_DARK)
    skin = P("PhotoPaper", "SmoothPlastic", (206, 224, 232))
    slime = P("Slime", "SmoothPlastic", SLIME)
    grey = P("Grey", "SmoothPlastic", (150, 152, 162))
    allp = [wood, iron, red, navy, teal, yellow, cream, violet, gold, black, clay, soil, leafp, leafd, skin, slime, grey]
    books = (red, navy, teal, yellow, violet, cream)

    def spines(x, z, n, lean=0.0):
        """A run of game cases; returns where it ends."""
        for i in range(n):
            t, hh = rng.choice((0.16, 0.18, 0.2)), rng.uniform(0.78, 1.05)
            p = books[(i * 5 + i // 3 + n) % 6]
            last = lean and i == n - 1
            with put(T(x + t / 2 + (0.2 if last else 0), 0.48, z, rot=(0, -lean if last else 0, 0)), p, cream, black):
                p.box((t - 0.02, 0.66, hh), at=(0, 0, hh / 2 - 0.02))
                (black if p is cream else cream).box((t - 0.06, 0.05, 0.12), at=(0, 0.33, hh * 0.72))
            x += t
        return x

    with put(wall("right", 0), *allp):
        # (local X is the world's Y here: shelves run from -8 to 0)
        for x0, x1, z in ((-7.9, -2.6, 7.5), (-5.4, -0.3, 9.35), (-7.9, -3.6, 11.1)):
            soft(wood, (x1 - x0, 1.1, 0.22), at=((x0 + x1) / 2, 0.5, z - 0.11), c=0.06)
            for x in (x0 + 0.6, x1 - 0.6):
                iron.poly_yz([(0.0, z - 0.2), (0.9, z - 0.2), (0.9, z - 0.3), (0.3, z - 0.42), (0.12, z - 0.7), (0.12, z - 0.95), (0.0, z - 0.95)], 0.14, x=x)
                iron.ball(0.07, at=(x, 0.88, z - 0.28), subdiv=1)
        # bottom: games, an old console with two pads, a photo
        spines(-7.75, 7.5, 9, 16)
        soft(grey, (1.15, 0.8, 0.3), at=(-5.1, 0.5, 7.64), c=0.05)
        bx(black, -5.45, -4.75, 0.3, 0.6, 7.75, 7.86)
        for dx in (-0.35, 0.0):
            bx(red, -5.1 + dx + 0.1, -5.1 + dx + 0.22, 0.86, 0.94, 7.58, 7.66)
        soft(red, (0.16, 0.5, 0.4), at=(-5.1, 0.45, 8.02), c=0.02)  # a cartridge
        with put(T(-3.9, 0.42, 7.5, rot=(-10, 0, 0)), gold, skin, black, cream):  # the wedding photo
            moulding(gold, 0.86, 1.1, 0.13, 0.12, T(0, 0, 0.66), back=-0.09)
            slab(skin, rect(-0.45, 0.45, 0.1, 1.22), -0.05, 0.03)
            couple(black, cream, T(0, 0.0, 0.2), 0.9, 0.0, 0.07)
        trophy(gold, black, T(-3.1, 0.5, 7.49), 0.9)
        # middle: trophies, a plant, more games
        trophy(gold, black, T(-5.0, 0.5, 9.34), 1.15)
        trophy(grey, black, T(-4.35, 0.5, 9.34), 0.85)
        spines(-3.95, 9.35, 8)
        pot(clay, soil, T(-2.0, 0.5, 9.34), 0.34, 0.5)
        for k in range(12):
            a = k * 2.4
            leaf(leafp if k % 2 else leafd, (-2.0, 0.5, 9.78), (math.cos(a), math.sin(a) * 0.9, 1.5 - k * 0.1), (0, 0, 1), 0.7, 0.26, droop=0.25)
        with put(T(-1.15, 0.5, 9.34, rot=(0, 0, 10)), slime, black, gold):
            lathe(slime, [(0.36, -0.01), (0.42, 0.1), (0.38, 0.34), (0.26, 0.54)], seg=10, tip=0.64)
            for s in (-1, 1):
                black.ball(0.06, at=(s * 0.14, 0.35, 0.3), subdiv=1)
        # top: a globe, photo, a trailing plant
        pot(clay, soil, T(-7.2, 0.5, 11.09), 0.36, 0.5)
        for k in range(6):
            a = 0.3 + k * 0.5
            dx, dy = math.cos(a), abs(math.sin(a))
            L = (1.2, 2.0, 2.8, 2.3, 1.5, 0.9)[k]
            x0 = -7.2 + dx * 0.32
            path = spline([(x0, 0.5 + dy * 0.28, 11.5), (x0 + dx * 0.2, 0.95 + 0.14 * dy, 11.62), (x0 + dx * 0.32, 1.22, 11.0), (x0 + dx * 0.36 + 0.06, 1.24, 11.0 - L * 0.5), (x0 + dx * 0.3, 1.2, 11.0 - L)], 9)
            leafd.tube(path[::3], [0.045] * 4, sides=3)
            for i, p in enumerate(path[2:]):
                s = 1 if i % 2 else -1
                leaf(leafp if i % 3 else leafd, p, (s, 0.5, -0.2), (0, 0.8, 0.5), 0.36, 0.28, droop=0.3)
        for k in range(8):
            a = k * 0.8
            leaf(leafp, (-7.2, 0.5, 11.5), (math.cos(a), math.sin(a) * 0.8, 1.0), (0, 0, 1), 0.46, 0.3, droop=0.3)
        with put(T(-5.9, 0.5, 11.09), gold, teal, yellow):  # a globe
            lathe(gold, [(0.3, -0.01), (0.3, 0.06), (0.08, 0.14), (0.06, 0.26)], seg=10)
            teal.ball(0.4, at=(0, 0, 0.64), subdiv=2)
            torus(gold, 0.47, 0.035, at=(0, 0, 0.64), rot=(90, 20, 0), seg=14, sides=4)
            for a, b in ((0.6, 0.2), (1.9, -0.3), (2.6, 0.5)):
                yellow.ball(0.15, at=(math.cos(a) * 0.31 * math.cos(b), math.sin(a) * 0.31 * math.cos(b), 0.64 + 0.31 * math.sin(b)), squash=(1, 1, 0.8), subdiv=1)
        with put(T(-4.6, 0.42, 11.09, rot=(-10, 0, -8)), wood, skin, yellow, teal):
            moulding(wood, 1.0, 0.72, 0.12, 0.12, T(0, 0, 0.47), back=-0.09)
            slab(skin, rect(-0.52, 0.52, 0.09, 0.85), -0.05, 0.03)
            slab(teal, [(-0.48, 0.12), (0.48, 0.12), (0.48, 0.34), (0.1, 0.46), (-0.2, 0.36), (-0.48, 0.42)], 0.0, 0.07)
            slab(yellow, ngon(0.11, 8, 0.2, 0.64), 0.0, 0.07)
        with put(T(-3.92, 0.5, 11.38, rot=(0, 0, 24)), red, cream):  # a big die
            soft(red, (0.56, 0.56, 0.56), c=0.07)
            for x, z in ((-0.14, -0.14), (0, 0), (0.14, 0.14)):
                slab(cream, ngon(0.06, 6, x, z), 0.2, 0.31)
            for y in (-0.12, 0.12):
                for s in (-1, 1):
                    plate(cream, ngon(0.06, 6, s * 0.13, y), 0.2, 0.31)
    return allp


def couple(dark, pale, m, s, y0, y1):
    """A wedding picture's two silhouettes, hand in hand: about 0.9 s tall."""
    with put(m, dark, pale):
        slab(dark, [(x * s, z * s) for x, z in ((-0.3, 0), (-0.08, 0), (-0.06, 0.3), (-0.04, 0.56), (-0.1, 0.62), (-0.28, 0.62), (-0.34, 0.56), (-0.36, 0.3))], y0, y1)
        slab(dark, ngon(0.11 * s, 8, -0.19 * s, 0.74 * s), y0, y1)
        slab(pale, [(x * s, z * s) for x, z in ((-0.02, 0), (0.42, 0), (0.3, 0.2), (0.22, 0.36), (0.26, 0.52), (0.2, 0.58), (0.06, 0.58), (0.0, 0.52), (0.06, 0.36), (0.04, 0.2))], y0, y1)
        slab(pale, ngon(0.1 * s, 8, 0.13 * s, 0.69 * s), y0, y1)


def room_plants():
    rng = rng_for("RoomPlants")
    white = P("PotWhite", "SmoothPlastic", (236, 228, 212))
    basket = P("Basket", "Wood", (200, 158, 98))
    clay = P("PotClay", "Sandstone", TERRA_LIGHT)
    soil = P("Soil", "Ground", (74, 52, 40))
    stem = P("Stems", "Wood", (112, 84, 54))
    leafp = P("Leaves", "SmoothPlastic", LEAF)
    leafd = P("LeavesDark", "SmoothPlastic", LEAF_DARK)
    leafl = P("LeavesLight", "SmoothPlastic", LEAF_LIGHT)
    rope = P("Rope", "Fabric", (232, 218, 190))
    wood = P("Shelf", "Wood", HONEY)
    iron = P("Iron", "Metal", IRON)

    # the big leafy one in the corner by the window, in a woven basket
    with put(T(12.15, 9.35, F), basket, soil, stem, leafp, leafd, leafl):
        for k in range(6):
            r = (0.76, 0.83, 0.88, 0.9, 0.9, 0.87)[k]
            torus(basket, r, 0.14, at=(0, 0, 0.12 + k * 0.23), seg=12, sides=4)
        lathe(basket, [(0.74, 0.02), (0.84, 1.2), (0.8, 1.2)], seg=12)
        lathe(soil, [(0.7, 0.9), (0.76, 1.24)], seg=10)
        for s in (-1, 1):
            torus(basket, 0.22, 0.06, at=(s * 0.98, 0, 1.18), rot=(90, 0, 0), seg=8, sides=4)
        base = Vector((0, 0, 1.15))
        for k in range(11):
            a = k * 2.4 + 0.6
            lift = 1.0 - k / 13
            reach = 0.65 + 0.75 * (1 - lift)
            top = Vector((math.cos(a) * reach, math.sin(a) * reach, 1.7 + 3.6 * lift))
            # keep clear of the walls
            top.x, top.y = min(top.x, 0.75), min(top.y, 1.0)
            path = spline([base + Vector((math.cos(a), math.sin(a), 0)) * 0.16, base.lerp(top, 0.5) + Vector((0, 0, 0.25)), top], 5)
            stem.tube(path, [0.07, 0.065, 0.06, 0.055, 0.05, 0.045], sides=5)
            out = Vector((math.cos(a), math.sin(a), 0.05))
            if top.x > 0.6 and out.x > 0:
                out.x *= -0.4
            if top.y > 0.8 and out.y > 0:
                out.y *= -0.3
            monstera((leafp, leafd, leafl)[k % 3], top, out, rng.uniform(1.15, 1.5))
    # snake plant under the poster
    with put(T(-13.0, 10.55, F), white, soil, leafp, leafd, leafl):
        lathe(white, [(0.42, 0), (0.52, 0.2), (0.56, 0.8), (0.48, 0.8), (0.46, 0.66)], seg=10)
        lathe(soil, [(0.44, 0.5), (0.48, 0.72)], seg=8)
        for k in range(8):
            a, r = k * 2.4, 0.08 + 0.028 * k
            h = 2.7 - 0.2 * k + rng.uniform(-0.1, 0.2)
            bx_, by = math.cos(a) * r, math.sin(a) * r
            ribbon(leafd if k % 2 else leafp, [(bx_, by, 0.6), (bx_ * 1.3, by * 1.3, 0.6 + h * 0.4), (bx_ * 1.7, by * 1.7, 0.6 + h * 0.75), (bx_ * 1.9, by * 1.9, 0.6 + h)], [0.17, 0.2, 0.15, 0.0], (math.cos(a + 1.3), math.sin(a + 1.3), 0), 0.06)
    # a hanging plant in a macrame sling from the end beam
    with put(T(11.1, 8.7, 0), clay, soil, rope, leafp, leafd, leafl, iron):
        lathe(iron, [(0.14, ZC - 0.1), (0.14, ZC + 0.1)], seg=8)
        iron.tube([(0, 0, ZC - 0.05), (0, 0, ZC - 0.4), (0.12, 0, ZC - 0.52), (0.0, 0, ZC - 0.62)], [0.05] * 4, sides=5)
        top, rim = ZC - 0.6, 12.7
        lathe(rope, [(0.12, top - 0.3), (0.16, top - 0.1), (0.1, top + 0.05)], seg=6)
        for k in range(4):
            a = k / 4 * TAU + 0.4
            c, s = math.cos(a), math.sin(a)
            rope.tube(spline([(c * 0.06, s * 0.06, top - 0.1), (c * 0.3, s * 0.3, 14.2), (c * 0.62, s * 0.62, rim), (c * 0.5, s * 0.5, 12.1), (c * 0.08, s * 0.08, 11.6)], 10), [0.05] * 11, sides=4)
            rope.ball(0.1, at=(c * 0.63, s * 0.63, rim), subdiv=1)
            b = a + TAU / 4
            rope.tube([(c * 0.62, s * 0.62, rim - 0.05), (math.cos((a + b) / 2) * 0.5, math.sin((a + b) / 2) * 0.5, rim - 0.45), (math.cos(b) * 0.62, math.sin(b) * 0.62, rim - 0.05)], [0.045] * 3, sides=4)
        lathe(rope, [(0.08, 10.7), (0.16, 10.8), (0.1, 11.3), (0.14, 11.5), (0.1, 11.7)], seg=7)
        lathe(clay, [(0.3, 11.75), (0.52, 12.2), (0.58, 12.65), (0.62, 12.65), (0.62, 12.85), (0.5, 12.85)], seg=10)
        lathe(soil, [(0.46, 12.5), (0.5, 12.8)], seg=8)
        for k in range(8):
            a = k / 8 * TAU
            c, s = math.cos(a), math.sin(a)
            L = (2.6, 1.6, 3.0, 2.0, 2.3, 1.4, 2.8, 1.8)[k]
            path = spline([(c * 0.3, s * 0.3, 12.8), (c * 0.62, s * 0.62, 13.1), (c * 0.92, s * 0.92, 12.5), (c * 0.95, s * 0.95, 12.4 - L * 0.5), (c * 0.85, s * 0.85, 12.4 - L)], 9)
            leafd.tube(path[::3], [0.045] * 4, sides=3)
            for i, p in enumerate(path[2:]):
                e = 1 if i % 2 else -1
                leaf((leafp, leafl, leafd)[(i + k) % 3], p, (-s * e + c * 0.4, c * e + s * 0.4, -0.15), (c, s, 0.6), 0.42, 0.32, droop=0.3)
        for k in range(10):
            a = k * 2.4
            leaf(leafp if k % 2 else leafl, (0, 0, 12.8), (math.cos(a), math.sin(a), 1.1), (0, 0, 1), 0.6, 0.36, droop=0.3)
    # a rail over the headboard, ivy trailing along it and down both sides
    with put(wall("back", 1.05), wood, iron, clay, soil, leafp, leafd, leafl, rope):
        soft(wood, (6.6, 0.8, 0.2), at=(0, 0.42, 10.1), c=0.06)
        for x in (-2.7, 0, 2.7):
            iron.poly_yz([(0.0, 10.02), (0.66, 10.02), (0.66, 9.92), (0.24, 9.82), (0.12, 9.5), (0.0, 9.5)], 0.14, x=x)
        for x, r, h, p in ((-2.6, 0.32, 0.5, clay), (2.55, 0.34, 0.52, clay), (0.35, 0.24, 0.36, clay)):
            pot(p, soil, T(x, 0.42, 10.19), r, h)
        # three little keepsakes between the pots
        for x, r, h in ((-1.2, 0.14, 0.6), (-0.85, 0.12, 0.42), (1.35, 0.13, 0.5)):
            lathe(rope, [(r, 10.18), (r * 1.05, 10.2 + h)], at=(x, 0.42, 0), seg=8)
            iron.box((0.03, 0.03, 0.12), at=(x, 0.42, 10.22 + h))
        for x0, dirs in ((-2.6, ((-1, 1.75), (-0.5, 1.25), (0.5, 0.95), (0.15, 0.8), (-0.8, 1.1))), (2.55, ((1, 1.85), (0.45, 1.2), (-0.5, 1.0), (-0.1, 0.75), (0.8, 1.15))), (0.35, ((-0.7, 0.75), (0.6, 0.85)))):
            for k, (dx, L) in enumerate(dirs):
                x1 = x0 + dx * 0.5
                path = spline([(x0 + dx * 0.15, 0.45, 10.62), (x0 + dx * 0.4, 0.75, 10.75), (x1, 0.98, 10.2), (x1 + dx * 0.3, 1.0, 10.2 - L * 0.5), (x1 + dx * 0.5 + 0.1 * (-1) ** k, 0.94, 10.2 - L)], 9)
                leafd.tube(path[::3], [0.05] * 4, sides=3)
                for i, p in enumerate(path[1:]):
                    e = 1 if i % 2 else -1
                    leaf((leafp, leafd, leafl)[(i + k) % 3], p, (e, 0.35, -0.25 + 0.2 * math.sin(i * 2.1 + k)), (0.35 * math.sin(i * 1.7 + 2.3 * k), 1, 0.4 + 0.3 * math.cos(i * 2.9 + k * 1.3)), 0.42, 0.34, droop=0.3)
            for k in range(7):
                a = k * 0.9
                leaf(leafp if k % 2 else leafl, (x0, 0.42, 10.56 + 0.03 * k), (math.cos(a), math.sin(a) * 0.7 + 0.2, 1.1 + 0.13 * k), (0, 0, 1), 0.46, 0.34, droop=0.3)
    return [white, basket, clay, soil, stem, leafp, leafd, leafl, rope, wood, iron]


def monstera(piece, at, out, size):
    """A big split leaf: a notched heart, folded down its middle, hanging outward."""
    d = Vector(out).normalized()
    d = (d + Vector((0, 0, -0.45))).normalized()
    side = d.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(d).normalized()
    half = [(0.0, -0.12), (0.34, -0.22), (0.52, 0.02), (0.3, 0.16), (0.56, 0.26), (0.5, 0.42), (0.28, 0.4), (0.44, 0.58), (0.3, 0.74), (0.18, 0.62), (0.14, 0.86), (0.0, 1.02)]

    def pt(x, y, n):
        dr = -0.28 * max(0.0, y) ** 2
        return at + (side * x + d * y + up * (n + dr - abs(x) * 0.22)) * size

    for s in (-1, 1):
        for a, b in zip(half, half[1:]):
            # each lobe's a thin wedge from the midrib
            ma, mb = (0.0, max(0.0, a[1])), (0.0, max(0.02, b[1]))
            top = [pt(0, ma[1], 0.02), pt(s * a[0], a[1], 0.02), pt(s * b[0], b[1], 0.02), pt(0, mb[1], 0.02)]
            if abs(ma[1] - mb[1]) < 0.015 and a[0] < 0.01:
                top = top[1:]
            vt = [piece.bm.verts.new(p) for p in top]
            vb = [piece.bm.verts.new(p - up * 0.05 * size) for p in top]
            n = len(vt)
            piece.bm.faces.new(vt)
            piece.bm.faces.new(list(reversed(vb)))
            for i in range(n):
                j = (i + 1) % n
                piece.bm.faces.new((vt[i], vb[i], vb[j], vt[j]))


def room_laundry():
    rng = rng_for("RoomLaundry")
    cane = P("Basket", "Wood", (204, 164, 106))
    cane2 = P("BasketDark", "Wood", (164, 122, 72))
    white = P("White", "Fabric", (246, 242, 234))
    pink = P("Pink", "Fabric", (232, 140, 150))
    navy = P("Navy", "Fabric", (62, 84, 132))
    plaid = P("Red", "Fabric", (204, 70, 66))
    black = P("Black", "Fabric", (46, 46, 54))
    mustard = P("Mustard", "Fabric", MUSTARD)
    with put(T(2.95, 0.98, F), cane, cane2, white, pink, navy, plaid, black, mustard):
        for k in range(9):
            r = 0.72 + 0.022 * k
            torus(cane2 if k in (2, 6) else cane, r, 0.105, at=(0, 0, 0.09 + k * 0.185), seg=16, sides=5)
        lathe(cane2, [(0.7, 0.03), (0.86, 1.62), (0.8, 1.62), (0.7, 0.9)], seg=14)
        for k in range(14):
            a = k / 14 * TAU
            c, s = math.cos(a), math.sin(a)
            cane.tube([(c * 0.8, s * 0.8, 0.05), (c * 0.96, s * 0.96, 1.66)], [0.055, 0.055], sides=4)
        for s in (-1, 1):
            cane.tube([(s * 0.9, -0.3, 1.6), (s * 1.06, -0.26, 1.9), (s * 1.06, 0.26, 1.9), (s * 0.9, 0.3, 1.6)], [0.07] * 4, sides=5)
        # the heap
        for p, x, y, z, w, d, h, r in ((navy, 0.0, 0.0, 1.5, 1.4, 1.3, 0.6, 0), (white, -0.26, 0.2, 1.84, 0.9, 0.8, 0.5, 30), (pink, 0.3, -0.16, 1.86, 0.85, 0.75, 0.46, -20), (mustard, 0.02, 0.28, 2.06, 0.7, 0.55, 0.36, 60)):
            cushion(p, w, d, h, T(x, y, z, rot=(rng.uniform(-14, 14), rng.uniform(-14, 14), r)), seg=12, n=2.6)
        # a plaid shirt spilling over the rim toward the room, a sleeve dangling
        path = [(0.1, 1.95), (0.5, 2.05), (0.86, 1.98), (1.08, 1.66), (1.14, 1.25), (1.17, 0.85)]
        for k in range(5):
            p = black if k in (1, 3) else plaid
            g = [[(r * math.cos(a) , r * math.sin(a), z + (0.02 if k % 2 else 0)) for a in (math.radians(64 + k * 11 + 2 * math.sin(i)), math.radians(64 + (k + 1) * 11 + 1.0 + 2 * math.sin(i)))] for i, (r, z) in enumerate(path)]
            sheet(p, g, lambda i, j: Vector((0, -0.1 if i > 2 else 0, -0.1 if i < 4 else -0.02)))
        g = [[(r * math.cos(a), r * math.sin(a), z) for a in (math.radians(-40), math.radians(-28), math.radians(-14))] for r, z in ((0.3, 2.0), (0.7, 2.06), (0.96, 1.94), (1.12, 1.6), (1.13, 1.2), (1.16, 0.86))]
        sheet(white, g, (-0.06, 0.03, -0.1))
        # socks and a vest on the floor
        for p, x, y, a in ((mustard, 1.35, -0.45, 40), (mustard, 1.6, 0.5, -100), (white, -0.95, 1.45, 120)):
            sock(p, plaid, T(x, y, 0, rot=(0, 0, a)))
    return [cane, cane2, white, pink, navy, plaid, black, mustard]


def room_wall_art():
    dark = P("FramesDark", "Wood", (74, 52, 40))
    gold = P("FramesGold", "Metal", BRASS, variant="Gold")
    panel = P("PosterPanel", "SmoothPlastic", (46, 30, 74))
    cream = P("Paper", "SmoothPlastic", (244, 234, 212))
    navy = P("Navy", "SmoothPlastic", (44, 58, 104))
    teal = P("Teal", "SmoothPlastic", (74, 150, 148))
    slime = P("Green", "SmoothPlastic", SLIME)
    red = P("Red", "SmoothPlastic", (214, 78, 68))
    yellow = P("Yellow", "SmoothPlastic", YELLOW)
    pink = P("Pink", "SmoothPlastic", (240, 150, 170))
    black = P("Black", "SmoothPlastic", BLACK)
    cork = P("Cork", "Sand", (196, 150, 98))
    weave = P("Tapestry", "Fabric", (240, 226, 198))
    weave2 = P("TapestryDark", "Fabric", (196, 96, 76))
    wood = P("Dowels", "Wood", HONEY)
    allp = [dark, gold, panel, cream, navy, teal, slime, red, yellow, pink, black, cork, weave, weave2, wood]

    # the Dungeon Tower Hero poster's frame: a blank 3.4 x 4.8 panel for the game to draw on
    with put(wall("front", -11.0, 9.85), gold, panel, black, red):
        moulding(gold, 3.44, 4.84, 0.26, 0.24, T(), back=-0.16)
        slab(panel, rect(-1.74, 1.74, -2.44, 2.44), -0.1, 0.05)
        for sx in (-1, 1):
            for sz in (-1, 1):
                slab(red, ngon(0.15, 4, sx * 1.85, sz * 2.55), 0.1, 0.29, 0.05, 0.0)
    # left wall, from the window back: corkboard, two posters, clock, tapestry
    with put(wall("left", 8.55, 9.1), dark, cork, cream, navy, yellow, pink, red, teal, black, slime):
        moulding(dark, 3.0, 2.2, 0.2, 0.18, T(), back=-0.16)
        slab(cork, rect(-1.52, 1.52, -1.12, 1.12), -0.1, 0.07)
        for i, (x, z, a, p) in enumerate(((-0.98, 0.5, -6, navy), (-0.05, 0.56, 5, teal), (0.92, 0.46, -4, pink), (-0.86, -0.5, 4, red), (0.1, -0.48, -7, navy))):
            with put(T(x, 0, z, rot=(0, a, 0)), cream, p, yellow, red):
                slab(cream, rect(-0.36, 0.36, -0.42, 0.38), 0.0, 0.11)
                slab(p, rect(-0.29, 0.29, -0.22, 0.3), 0.0, 0.145)
                (slab(yellow, ngon(0.1, 7, 0.08, 0.12), 0.0, 0.18) if i % 2 else slab(cream, heart(0.3, 0, 0.04), 0.0, 0.18))
                lathe(red if p is not red else yellow, [(0.06, 0.1), (0.06, 0.2)], at=(0, 0, 0.36), rot=(-90, 0, 0), seg=6)
        for x, z, p, a in ((0.95, -0.36, yellow, 6), (1.1, -0.86, slime, -8), (0.62, -0.84, pink, 3)):
            with put(T(x, 0, z, rot=(0, a, 0)), p):
                slab(p, rect(-0.2, 0.2, -0.2, 0.2), 0.0, 0.115)
    with put(wall("left", 5.15, 9.3), cream, slime, black, dark, red, yellow):  # "WANTED: one (1) slime"
        slab(cream, rect(-1.2, 1.2, -1.65, 1.65), -0.1, 0.07)
        sweep(dark, rect(-1.08, 1.08, -1.53, 1.53), bar(0, 0.06, 0.0, 0.1), closed=True)
        slab(slime, [(x * 1.5, -0.62 + z * 1.6) for x, z in SLIME_LINE], 0.0, 0.11)
        for s in (-1, 1):
            slab(black, ngon(0.12, 8, s * 0.27, -0.1), 0.0, 0.145)
        slab(black, [(-0.2, -0.36), (0.2, -0.36), (0.12, -0.46), (-0.12, -0.46)], 0.0, 0.145)
        for z0, w in ((1.22, 1.6), (0.86, 1.1), (-0.95, 1.4), (-1.22, 0.9)):
            slab(red if z0 > 0 else dark, rect(-w / 2, w / 2, z0 - 0.1, z0 + 0.1), 0.0, 0.11)
        for sx in (-1, 1):
            for sz in (-1, 1):
                with put(T(sx * 1.1, 0, sz * 1.56, rot=(0, 45 * sx * sz, 0)), yellow):
                    slab(yellow, rect(-0.22, 0.22, -0.08, 0.08), 0.0, 0.135)
    with put(wall("left", 1.75, 9.55), navy, dark, yellow, red, cream, teal, gold):  # tower by moonlight
        moulding(dark, 2.3, 3.2, 0.18, 0.18, T(), back=-0.16)
        slab(navy, rect(-1.17, 1.17, -1.62, 1.62), -0.1, 0.05)
        slab(yellow, ngon(0.5, 12, 0.38, 0.72), 0.0, 0.085)
        slab(teal, [(-1.14, -1.58), (1.14, -1.58), (1.14, -0.9), (0.6, -0.55), (0.1, -0.85), (-0.5, -0.45), (-1.14, -0.9)], 0.0, 0.085)
        slab(dark, [(-0.4, -1.2), (0.16, -1.2), (0.1, 0.3), (0.22, 0.36), (0.22, 0.62), (-0.46, 0.62), (-0.46, 0.36), (-0.34, 0.3)], 0.0, 0.12)
        slab(red, [(-0.54, 0.6), (0.3, 0.6), (-0.12, 1.2)], 0.0, 0.155)
        slab(yellow, [(-0.18, -0.1), (-0.06, -0.1), (-0.06, 0.1), (-0.12, 0.16), (-0.18, 0.1)], 0.0, 0.155)
        for x, z in ((-0.8, 1.2), (0.85, 1.3), (-0.7, 0.3), (0.8, 0.05)):
            slab(cream, star(0.1, 0.45, 4, x, z), 0.0, 0.085)
    with put(wall("left", -2.1, 11.55), dark, cream, black, red, gold):  # clock
        sweep(dark, ngon(0.85, 16), [(0.1, -0.16), (0.1, 0.16), (-0.02, 0.24), (-0.16, 0.14), (-0.16, -0.16)], closed=True)
        slab(cream, ngon(0.84, 16), -0.1, 0.06)
        for k in range(12):
            a = k / 12 * TAU
            r = 0.6
            with put(T(math.sin(a) * r, 0, math.cos(a) * r, rot=(0, math.degrees(a), 0)), black):
                slab(black, rect(-0.03, 0.03, -0.08 if k % 3 else -0.12, 0.06), 0.0, 0.095)
        for a, l, p, y in ((6.5, 0.36, black, 0.13), (78, 0.54, black, 0.165)):
            with put(T(rot=(0, a, 0)), p):
                slab(p, [(-0.06, -0.08), (0.06, -0.08), (0.03, l), (-0.03, l)], 0.0, y)
        lathe(red, [(0.07, 0.1), (0.07, 0.2)], rot=(-90, 0, 0), seg=8)
    with put(wall("left", -7.3, -0.85), wood, weave, weave2, gold, teal):  # woven sun-and-mountains tapestry
        wood.cyl(0.09, 0.09, 3.2, at=(-1.6, 0.16, 11.6), rot=(0, 90, 0), segments=8)
        for s in (-1, 1):
            wood.ball(0.14, at=(s * 1.62, 0.16, 11.6), subdiv=1)
            weave.tube([(s * 1.3, 0.16, 11.66), (0, 0.1, 12.5)], [0.04, 0.04], sides=4)
        lathe(gold, [(0.08, -0.05), (0.08, 0.14)], at=(0, 0, 12.5), rot=(-90, 0, 0), seg=6, tip=0.2)
        n = 9
        half = 1.35
        pts = [(-half, 11.62), (half, 11.62), (half, 8.9), (0, 8.2), (-half, 8.9)]
        slab(weave, list(reversed(pts)), 0.08, 0.2)
        slab(weave2, [(-half + 0.04, 9.7), (-half + 0.04, 9.0), (0, 8.32), (half - 0.04, 9.0), (half - 0.04, 9.7), (0.7, 10.25), (0.25, 9.8), (-0.4, 10.45), (-0.9, 9.95)], 0.15, 0.24)
        slab(weave, [(-half + 0.1, 9.2), (0, 8.52), (half - 0.1, 9.2), (half - 0.1, 9.4), (0, 8.75), (-half + 0.1, 9.4)], 0.15, 0.275)
        for k in range(7):
            a = math.pi * k / 6
            with put(T(0.1, 0, 10.62, rot=(0, math.degrees(a) - 90, 0)), weave2):
                slab(weave2, [(-0.07, 0.44), (0.07, 0.44), (0.0, 0.72)], 0.15, 0.24)
        slab(weave2, [(0.1 + 0.36 * math.cos(math.pi * k / 8), 10.6 + 0.36 * math.sin(math.pi * k / 8)) for k in range(9)], 0.15, 0.24)
        for k in range(n):
            x = -half + 0.08 + (2 * half - 0.16) * k / (n - 1)
            zb = 8.9 - 0.7 * (1 - abs(x) / half)
            weave.tube([(x, 0.14, zb + 0.06), (x, 0.15, zb - 0.2), (x, 0.15, zb - 0.6)], [0.06, 0.05, 0.085], sides=5)
    # back wall: the wedding picture over his side, two little prints over hers
    with put(wall("back", 8.0, 8.9), gold, cream, black, pink, teal):
        moulding(gold, 2.1, 2.5, 0.28, 0.26, T(), back=-0.16)
        slab(teal, rect(-1.1, 1.1, -1.3, 1.3), -0.1, 0.06)
        slab(pink, [(-0.95, -1.1), (0.95, -1.1), (0.95, -0.5), (0.5, -0.3), (-0.3, -0.42), (-0.95, -0.2)], 0.0, 0.095)
        couple(black, cream, T(0, 0, -0.98), 2.05, 0.0, 0.13)
        slab(pink, heart(0.4, -0.02, 0.98), 0.0, 0.13)
    for x, z, w, h in ((-5.75, 8.5, 1.0, 1.3), (-4.45, 8.9, 1.1, 1.1)):
        with put(wall("back", x, z), dark, cream, slime, yellow, red):
            moulding(dark, w, h, 0.14, 0.16, T(), back=-0.16)
            slab(cream, rect(-w / 2 - 0.02, w / 2 + 0.02, -h / 2 - 0.02, h / 2 + 0.02), -0.1, 0.06)
            if w < 1.05:
                slab(slime, [(0.0, -0.4), (0.1, -0.1), (0.3, 0.1), (0.12, 0.12), (0.06, 0.4), (-0.06, 0.4), (-0.12, 0.12), (-0.3, 0.1), (-0.1, -0.1)], 0.0, 0.095)
            else:
                slab(red, heart(0.66), 0.0, 0.095)
    # right wall, between the mirror and the window: a wide harbour sunset
    with put(wall("right", 6.47, 9.3), dark, navy, yellow, red, pink, cream, teal):
        moulding(dark, 4.6, 2.8, 0.3, 0.26, T(), back=-0.16)
        slab(pink, rect(-2.33, 2.33, -1.43, 1.43), -0.1, 0.05)
        slab(yellow, ngon(0.62, 14, 0.5, 0.0), 0.0, 0.085)
        slab(teal, rect(-2.28, 2.28, -1.38, -0.22), 0.0, 0.12)
        for x, z, w in ((0.5, -0.5, 1.2), (0.45, -0.8, 0.8), (0.55, -1.1, 0.5)):
            slab(yellow, [(x - w / 2, z), (x + w / 2, z), (x + w / 2 - 0.1, z + 0.09), (x - w / 2 + 0.1, z + 0.09)], 0.0, 0.155)
        slab(dark, [(-1.75, -0.55), (-0.6, -0.55), (-0.4, -0.2), (-1.9, -0.2)], 0.0, 0.155)
        slab(dark, rect(-1.24, -1.16, -0.25, 1.0), 0.0, 0.155)
        slab(cream, [(-1.1, -0.1), (-0.5, -0.1), (-0.62, 0.4), (-1.1, 0.95)], 0.0, 0.155)
        slab(red, [(-1.3, -0.1), (-1.3, 0.8), (-1.85, -0.1)], 0.0, 0.155)
        slab(navy, [(1.3, -0.25), (2.28, -0.25), (2.28, 0.7), (2.0, 0.5), (1.7, 0.15)], 0.0, 0.155)
        slab(cream, [(1.5, 0.0), (1.66, 0.0), (1.64, 0.85), (1.52, 0.85)], 0.0, 0.19)
        slab(red, [(1.44, 0.85), (1.72, 0.85), (1.58, 1.12)], 0.0, 0.225)
    # pennants strung under the picture rail along the left wall
    cols = (red, yellow, teal, pink, navy, cream)
    with put(wall("left", 0, 0), weave, *cols):
        pts = []
        xs = [-10.8, -6.9, -3.0, 0.9]
        for a, b in zip(xs, xs[1:]):
            seg = [(lerp(a, b, k / 8), 0.2, 13.2 - 0.6 * math.sin(math.pi * k / 8)) for k in range(9)]
            pts += seg if not pts else seg[1:]
        weave.tube(pts, [0.05] * len(pts), sides=4)
        for a, b in zip(xs, xs[1:]):
            for k in range(6):
                u = (k + 0.5) / 6
                x, z = lerp(a, b, u), 13.2 - 0.6 * math.sin(math.pi * u)
                slope = math.degrees(math.atan2(-0.6 * math.pi * math.cos(math.pi * u), b - a))
                with put(T(x, 0.2, z, rot=(0, -slope, 0)), cols[k % 6]):
                    slab(cols[k % 6], [(-0.25, 0.0), (0.25, 0.0), (0.0, -0.62)], -0.05, 0.05)
    return allp


def room_fairy_lights():
    wire = P("Wire", "Rubber", (60, 74, 58))
    bulbs = P("Bulbs", "Neon", (255, 216, 148), neon_light={"range": 18, "brightness": 0.5})
    caps = P("Sockets", "Metal", BRASS, variant="Gold")

    def string(m, xs, z, sag, out=0.22, per=5):
        with put(m, wire, bulbs, caps):
            pts = []
            for a, b in zip(xs, xs[1:]):
                seg = [(lerp(a, b, k / 6), out, z - sag * math.sin(math.pi * k / 6)) for k in range(7)]
                pts += seg if not pts else seg[1:]
            wire.tube(pts, [0.045] * len(pts), sides=4)
            for x in xs:
                lathe(caps, [(0.07, -0.1), (0.07, out + 0.06)], at=(x, 0, z), rot=(-90, 0, 0), seg=6)
            for a, b in zip(xs, xs[1:]):
                for k in range(per):
                    u = (k + 0.5) / per
                    x, zz = lerp(a, b, u), z - sag * math.sin(math.pi * u)
                    lathe(caps, [(0.06, -0.14), (0.07, 0.04)], at=(x, out, zz), seg=4)
                    lathe(bulbs, [(0.08, -0.13), (0.16, -0.27), (0.13, -0.38)], at=(x, out, zz), seg=5, tip=-0.45)

    step = [-13.4 + k * (26.8 / 6) for k in range(7)]
    string(wall("back", 0), step, 13.1, 0.85)
    string(wall("right", 0), [YB + 0.4 + k * 4.2 for k in range(5)], 13.1, 0.8, per=4)
    string(wall("left", 0), [10.5 - k * 3.6 for k in range(3)], 13.1, 0.75, per=4)
    # two strings swagged across under the ceiling, beam to beam over the bed
    with put(T(0, -7.6, 0), wire, bulbs, caps):
        xs = [-13.0, -7.0, 0.0, 7.0, 13.0]
        pts = []
        for a, b in zip(xs, xs[1:]):
            seg = [(lerp(a, b, k / 8), 0.35 * math.sin(math.pi * k / 8), 15.3 - 1.0 * math.sin(math.pi * k / 8)) for k in range(9)]
            pts += seg if not pts else seg[1:]
        wire.tube(pts, [0.045] * len(pts), sides=4)
        for x in xs[1:-1]:
            lathe(caps, [(0.08, 15.2), (0.08, 15.5)], at=(x, 0, 0), seg=6)
        for a, b in zip(xs, xs[1:]):
            for k in range(6):
                u = (k + 0.5) / 6
                x, zz, yy = lerp(a, b, u), 15.3 - 1.0 * math.sin(math.pi * u), 0.35 * math.sin(math.pi * u)
                lathe(caps, [(0.06, -0.14), (0.07, 0.04)], at=(x, yy, zz), seg=4)
                lathe(bulbs, [(0.08, -0.13), (0.16, -0.27), (0.13, -0.38)], at=(x, yy, zz), seg=5, tip=-0.45)
    return [wire, bulbs, caps]


def room_ceiling_lamp():
    brass = P("Brass", "Metal", BRASS, variant="Gold")
    cane = P("Weave", "Wood", (206, 164, 108))
    shade = P("Shade", "Fabric", (246, 236, 214))
    bulb = P("Bulb", "SmoothPlastic", (226, 222, 210))
    with put(T(0, -2.2, 0), brass, cane, shade, bulb):
        lathe(brass, [(0.36, 15.5), (0.36, 15.36), (0.2, 15.28)], seg=10)
        lathe(brass, [(0.05, 14.9), (0.05, 15.35)], seg=6)
        lathe(shade, [(0.3, 14.86), (0.9, 14.5), (1.2, 14.0), (1.24, 13.6), (1.14, 13.6), (1.1, 14.0), (0.8, 14.42), (0.26, 14.76)], seg=14)
        for r, z in ((0.34, 14.88), (0.94, 14.5), (1.24, 14.0), (1.27, 13.58)):
            torus(cane, r, 0.06, at=(0, 0, z), seg=14, sides=5)
        for k in range(14):
            a = k / 14 * TAU
            c, s = math.cos(a), math.sin(a)
            cane.tube([(c * 0.33, s * 0.33, 14.88), (c * 0.93, s * 0.93, 14.53), (c * 1.23, s * 1.23, 14.0), (c * 1.27, s * 1.27, 13.58)], [0.04] * 4, sides=4)
        lathe(brass, [(0.12, 14.3), (0.12, 14.8)], seg=8)
        bulb.ball(0.28, at=(0, 0, 14.12), subdiv=2)
        for k in range(8):  # fringe
            a = (k + 0.5) / 8 * TAU
            lathe(cane, [(0.07, 13.3), (0.05, 13.56)], at=(math.cos(a) * 1.25, math.sin(a) * 1.25, 0), seg=5)
        brass.tube([(0.4, 0.3, 14.2), (0.4, 0.3, 13.0)], [0.025, 0.025], sides=4)
        brass.ball(0.08, at=(0.4, 0.3, 12.95), subdiv=1)
    return [brass, cane, shade, bulb]


def controller(body, face, accent, m):
    with put(m, body, face, accent):
        rings = []
        for y, w, h in ((-0.2, 0.3, 0.1), (-0.12, 0.4, 0.2), (0.1, 0.42, 0.22), (0.2, 0.36, 0.14)):
            rings.append([(x * w, y, z * h) for x, z in ((-1, 0.2), (-0.8, 0), (0.8, 0), (1, 0.2), (0.9, 0.8), (0.6, 1), (-0.6, 1), (-0.9, 0.8))])
        body.loft(rings)
        for s in (-1, 1):
            body.tube([(s * 0.3, 0.02, 0.1), (s * 0.42, -0.2, 0.09), (s * 0.44, -0.4, 0.08)], [0.12, 0.12, 0.09], sides=6)
            lathe(face, [(0.06, 0.18), (0.06, 0.26), (0.085, 0.28)], at=(s * 0.16, -0.08, 0), seg=8, tip=0.31)
        for k in range(4):
            a = k * math.pi / 2
            accent.ball(0.045, at=(0.28 + math.cos(a) * 0.08, 0.07 + math.sin(a) * 0.08, 0.215), subdiv=1)
        face.box((0.18, 0.06, 0.05), at=(-0.28, 0.07, 0.21))
        face.box((0.06, 0.18, 0.052), at=(-0.28, 0.07, 0.21))


SOCK = [(-0.16, -0.5), (0.16, -0.5), (0.16, 0.06), (0.34, 0.18), (0.5, 0.36), (0.5, 0.52), (0.36, 0.62), (0.16, 0.56), (-0.08, 0.36), (-0.18, 0.16)]


def sock(knit, band, m):
    """A sock lying flat: leg, heel and a round toe, two stripes round its cuff."""
    with put(m, knit, band):
        plate(knit, SOCK, 0.0, 0.15, 0.05)
        for y in (-0.4, -0.22):
            bx(band, -0.175, 0.175, y - 0.05, y + 0.05, 0.03, 0.18)


def room_clutter():
    ginger = P("CatGinger", "Fabric", (236, 152, 70))
    tabby = P("CatStripes", "Fabric", (192, 106, 44))
    cream = P("Cream", "Fabric", (250, 238, 216))
    bedp = P("CatBed", "Fabric", (96, 120, 168))
    bed2 = P("CatBedLining", "Fabric", (240, 226, 196))
    black = P("Black", "SmoothPlastic", BLACK)
    white = P("White", "SmoothPlastic", PETAL)
    card = P("Cardboard", "Cardboard", (196, 152, 102))
    tape = P("Tape", "SmoothPlastic", (226, 196, 140))
    crust = P("Crust", "SmoothPlastic", (222, 158, 82))
    cheese = P("Cheese", "SmoothPlastic", (252, 206, 98))
    red = P("Red", "SmoothPlastic", (208, 62, 54))
    navy = P("Navy", "SmoothPlastic", NAVY)
    green = P("Green", "SmoothPlastic", SLIME)
    pink = P("Pink", "SmoothPlastic", PINK)
    can_m = P("Cans", "Metal", (70, 196, 84))
    tin = P("Tin", "Metal", (204, 208, 216))
    canvas = P("Backpack", "Fabric", (60, 104, 112))
    rug_z = F + 0.05

    # the cat, asleep in a round bed under the window
    with put(T(6.1, 6.9, F, rot=(0, 0, 300)), ginger, tabby, cream, bedp, bed2, black, pink):
        torus(bedp, 1.08, 0.3, at=(0, 0, 0.28), seg=18, sides=7)
        lathe(bed2, [(1.0, 0.0), (1.0, 0.2), (0.6, 0.26)], seg=14)
        for k in range(9):  # stitched welts round the bed
            a = k / 9 * TAU + 0.2
            torus(bed2, 0.31, 0.04, at=(math.cos(a) * 1.08, math.sin(a) * 1.08, 0.28), rot=(90, 0, math.degrees(a)), seg=8, sides=4, arc=(-0.6, math.pi + 0.3))
        # body: a crescent, fattest at the haunch
        pts, rad = [], []
        for k in range(9):
            a = math.radians(-60 + k * 32)
            pts.append((math.cos(a) * 0.46, math.sin(a) * 0.45, 0.5 + 0.04 * math.sin(k)))
            rad.append((0.24, 0.38, 0.45, 0.47, 0.46, 0.44, 0.4, 0.34, 0.24)[k])
        ginger.tube(pts, rad, sides=9)
        for k in (2, 3, 4, 5, 6):
            a = math.radians(-60 + k * 32 + 12)
            r = (0, 0, 0.465, 0.475, 0.46, 0.43, 0.37)[k] + 0.02
            c = Vector((math.cos(a) * 0.46, math.sin(a) * 0.45, 0.5))
            tang = math.degrees(a)
            torus(tabby, r - 0.03, 0.05, at=tuple(c), rot=(90, 0, tang), seg=8, sides=4, arc=(0.25, math.pi * 0.62))
        # head tucked in at the front, chin on paws
        with put(T(0.4, -0.56, 0.8, rot=(8, 0, -150)), ginger, cream, black, pink, tabby):
            ginger.ball(0.4, squash=(1.1, 0.95, 0.88), subdiv=2)
            cream.ball(0.2, at=(0, 0.3, -0.12), squash=(1.25, 0.7, 0.7), subdiv=1)
            pink.ball(0.06, at=(0, 0.43, -0.04), subdiv=1)
            for s in (-1, 1):
                ginger.loft([[(s * 0.1, -0.08, 0.26), (s * 0.38, -0.08, 0.16), (s * 0.36, 0.1, 0.16), (s * 0.12, 0.1, 0.26)]], tip=(s * 0.34, 0.02, 0.6))
                pink.loft([[(s * 0.17, 0.075, 0.28), (s * 0.32, 0.08, 0.22), (s * 0.3, 0.13, 0.22), (s * 0.2, 0.13, 0.28)]], tip=(s * 0.32, 0.06, 0.48))
                black.tube([(s * 0.08, 0.36, 0.06), (s * 0.16, 0.37, 0.01), (s * 0.25, 0.32, 0.06)], [0.035] * 3, sides=4)
                for z in (-0.06, -0.14):
                    cream.tube([(s * 0.2, 0.36, z), (s * 0.52, 0.34, z + 0.03)], [0.018, 0.012], sides=3)
            for x in (-0.12, 0, 0.12):
                tabby.box((0.07, 0.2, 0.06), at=(x, 0.16, 0.315), rot=(-24, 0, 0))
        cream.ball(0.17, at=(0.36, -0.92, 0.56), squash=(1.1, 1.2, 0.7), subdiv=1)
        # tail wrapped round
        tail = spline([(-0.1, 0.62, 0.4), (-0.62, 0.55, 0.42), (-0.86, 0.0, 0.46), (-0.62, -0.56, 0.5), (-0.1, -0.74, 0.5)], 9)
        ginger.tube(tail, [0.2, 0.19, 0.18, 0.18, 0.17, 0.17, 0.16, 0.16, 0.15, 0.12], sides=7)
        cream.ball(0.15, at=tuple(tail[-1]), squash=(1.3, 1, 1), subdiv=1)
    # its ball of wool and a toy mouse
    pink.ball(0.26, at=(4.75, 5.7, F + 0.25), subdiv=2)
    for r in ((0, 0, 0), (60, 20, 0), (110, 60, 40)):
        torus(pink, 0.25, 0.04, at=(4.75, 5.7, F + 0.25), rot=r, seg=12, sides=4)
    pink.tube(spline([(4.75, 5.5, F + 0.05), (4.5, 5.0, F + 0.04), (4.9, 4.7, F + 0.04), (5.3, 5.1, F + 0.04), (5.7, 4.8, F + 0.04)], 10), [0.035] * 11, sides=4)
    # pizza box open on the rug, two slices left
    with put(T(2.15, 7.1, rug_z, rot=(0, 0, 28)), card, crust, cheese, red, white, green):
        bx(card, -0.95, 0.95, -0.95, 0.95, 0.0, 0.07)
        for s in (-1, 1):
            bx(card, *sorted((s * 0.9, s * 0.98)), -0.94, 0.94, 0.02, 0.3)
            bx(card, -0.93, 0.93, *sorted((s * 0.88, s * 0.97)), 0.02, 0.29)
        with put(T(0, 0.96, 0.3, rot=(-108, 0, 0)), card, red, white):
            bx(card, -0.96, 0.96, -1.9, 0.0, 0.0, 0.08)
            for s in (-1, 1):
                bx(card, *sorted((s * 0.87, s * 0.955)), -1.88, -0.02, -0.2, 0.05)
            bx(card, -0.95, 0.95, -1.89, -1.81, -0.19, 0.06)
            plate(red, [(x, -0.95 - z) for x, z in SLIME_LINE], -0.04, 0.05)
            for s in (-1, 1):
                plate(white, ngon(0.09, 8, s * 0.17, -1.25), -0.075, 0.05)
            plate(red, rrect(1.1, 0.14, 0.06, 1, 0, -0.62), -0.04, 0.05)
        plate(white, rrect(1.7, 1.7, 0.2, 2), 0.03, 0.1)
        for a0, a1 in ((10, 52), (62, 104), (200, 242)):
            a0, a1 = math.radians(a0), math.radians(a1)
            c, s = math.cos((a0 + a1) / 2) * 0.06, math.sin((a0 + a1) / 2) * 0.06
            fan = [(c, s)] + [(c + math.cos(lerp(a0, a1, k / 3)) * 0.72, s + math.sin(lerp(a0, a1, k / 3)) * 0.72) for k in range(4)]
            plate(cheese, fan, 0.06, 0.17, 0.03)
            crust.tube([(c + math.cos(lerp(a0, a1, k / 3)) * 0.76, s + math.sin(lerp(a0, a1, k / 3)) * 0.76, 0.15) for k in range(4)], [0.09] * 4, sides=6)
            am = (a0 + a1) / 2
            for r, da in ((0.34, 0.0), (0.56, 0.2), (0.54, -0.2)):
                plate(red, ngon(0.08, 7, c + math.cos(am + da) * r, s + math.sin(am + da) * r), 0.1, 0.2, 0.02)
    # controllers on the rug, a cable back to the desk
    controller(black, tin, red, T(-0.9, 4.6, rug_z, rot=(0, 0, 210)))
    controller(white, black, pink, T(3.0, 4.3, rug_z, rot=(0, 0, 120)))
    # empties
    for m, crushed in ((T(-1.2, 3.1, rug_z + 0.2, rot=(0, 90, 40)), False), (T(-1.75, 2.7, rug_z, rot=(0, 0, 50)), True), (T(0.7, 8.6, rug_z, rot=(0, 0, 10)), False)):
        can(can_m, tin, cheese, m, crushed)
    # a stack of game cases under the window, one open with its disc showing
    for i, (p, a) in enumerate(((navy, 4), (red, -8), (green, 10), (navy, -3))):
        with put(T(3.2, 9.45, rug_z + i * 0.17, rot=(0, 0, a)), p, white):
            soft(p, (0.92, 1.25, 0.17), at=(0, 0, 0.085), c=0.03)
            white.box((0.88, 0.5, 0.05), at=(0.0, 0.1 - 0.3 * (i % 2), 0.16)) if i == 3 else white.box((0.06, 1.1, 0.1), at=(-0.45, 0, 0.085))
    with put(T(1.9, 9.35, rug_z, rot=(0, 0, -24)), red, tin, black):
        red.box((0.92, 1.25, 0.08), at=(-0.48, 0, 0.04))
        red.box((0.92, 1.25, 0.08), at=(0.48, 0, 0.05), rot=(0, -6, 0))
        plate(tin, ngon(0.4, 14, 0.48, 0.0), 0.06, 0.16)
        plate(black, ngon(0.09, 8, 0.48, 0.0), 0.06, 0.2)
    # his socks, where he stepped out of them
    for x, y, a in ((-5.3, 1.1, 30), (-6.3, 0.3, 118)):
        sock(cream, navy, T(x, y, F, rot=(0, 0, a)))
    # a parcel of MoreSkill merch with its flaps open, beside the desk under the poster
    with put(T(-11.0, 9.75, F, rot=(0, 0, -8)), card, tape, red, white, navy, green):
        for s in (-1, 1):
            bx(card, *sorted((s * 1.0, s * 1.1)), -0.85, 0.85, 0.0, 1.3)
            bx(card, -1.08, 1.08, *sorted((s * 0.8, s * 0.9)), 0.0, 1.29)
        bx(card, -1.05, 1.05, -0.85, 0.85, 0.0, 0.08)
        card.box((2.1, 0.08, 0.7), at=(0, -1.12, 1.16), rot=(58, 0, 0))
        card.box((2.1, 0.08, 0.7), at=(0, 1.1, 1.48), rot=(-60, 0, 0))
        card.box((0.08, 1.6, 0.6), at=(1.26, 0, 1.46), rot=(0, 42, 0))
        bx(white, -1.0, 1.0, -0.8, 0.8, 0.1, 0.8)
        for k in range(12):
            a = k * 2.4
            white.ball(0.14, at=(math.cos(a) * 0.25 * math.sqrt(k), math.sin(a) * 0.2 * math.sqrt(k), 0.84 + 0.05 * (k % 3)), squash=(1.5, 1, 0.8), subdiv=1)
        bx(tape, -0.18, 0.18, -0.93, -0.86, 0.02, 1.27)
        with put(T(0.6, -0.9, 0.5, rot=(0, 0, 180)), red):
            slab(red, star(0.3, 0.5, 5), -0.05, 0.05)
        for (x, y, rx, ry, p) in ((-0.5, 0.2, 18, -10, navy), (-0.15, 0.35, -6, 14, red), (0.4, 0.1, 10, 22, green)):
            with put(T(x, y, 0.5, rot=(rx, ry, 0)), p, white):
                lathe(p, [(0.14, 0), (0.14, 1.5)], seg=8)
                lathe(white, [(0.1, 1.45), (0.1, 1.54)], seg=8)
    # his backpack slumped against the left wall
    with put(T(-12.85, 4.6, F, rot=(0, 0, -84)), canvas, black, tin, red):
        with put(T(0, -0.1, 0, rot=(10, 0, 0)), canvas, black, tin, red):
            canvas.loft([rr for rr in ([(x, y, 0.0) for x, y in rrect(1.3, 0.8, 0.25, 2)], [(x, y, 0.5) for x, y in rrect(1.5, 0.95, 0.3, 2)], [(x, y, 1.4) for x, y in rrect(1.36, 0.85, 0.3, 2)], [(x, y - 0.06, 1.85) for x, y in rrect(0.9, 0.55, 0.22, 2)])])
            soft(canvas, (1.0, 0.36, 0.7), at=(0, 0.5, 0.5), c=0.12)
            bx(black, -0.46, 0.46, 0.6, 0.7, 0.72, 0.78)
            tin.box((0.08, 0.06, 0.18), at=(0.4, 0.7, 0.68))
            torus(black, 0.16, 0.05, at=(0, -0.06, 1.88), rot=(90, 0, 0), seg=8, sides=4)
            slab(red, [(x * 0.8, 1.2 + z * 0.8) for x, z in heart(0.5)], 0.2, 0.47)
    return [ginger, tabby, cream, bedp, bed2, black, white, card, tape, crust, cheese, red, navy, green, pink, can_m, tin, canvas]


# =============================================================================== 8. her phone


def room_phone():
    case = P("Case", "SmoothPlastic", (240, 140, 170))
    screen = P("Screen", "Neon", (150, 200, 255), neon_light={"range": 4, "brightness": 0.6})
    dark = P("Glass", "SmoothPlastic", (30, 30, 38))
    white = P("Charm", "SmoothPlastic", PETAL)
    line = rrect(0.5, 0.95, 0.09, 3)
    slab(case, line, -0.04, 0.02, 0.02)
    slab(dark, rrect(0.46, 0.91, 0.07, 3), 0.0, 0.034)
    slab(screen, rrect(0.4, 0.82, 0.03, 2), 0.01, 0.05)
    soft(dark, (0.18, 0.04, 0.18), at=(0.12, -0.042, 0.32), c=0.01)
    for x, z in ((0.08, 0.36), (0.16, 0.28)):
        lathe(white, [(0.03, 0.0), (0.03, 0.078)], at=(x, 0, z), rot=(90, 0, 0), seg=6)
    slab(white, heart(0.2, -0.04, -0.1), -0.06, -0.02)
    return [case, screen, dark, white]


# =============================================================================== 9. outside the window


def puff(piece, at, r, rng, squash=(1, 1, 0.8), n=1):
    v = piece.ball(r, at=at, squash=squash, subdiv=n, rot=(rng.uniform(0, 90), rng.uniform(0, 90), rng.uniform(0, 90)))
    return v


def room_garden():
    rng = rng_for("RoomGarden")
    lawn = P("Lawn", "Grass", (72, 116, 62))
    stone = P("Path", "Slate", (150, 144, 138))
    soil = P("Soil", "Ground", (82, 60, 46))
    fence = P("Fence", "Wood", (236, 230, 216))
    rail = P("FenceRails", "Wood", (206, 198, 182))
    dark = P("LeavesDark", "LeafyGrass", LEAF_DARK)
    green = P("Leaves", "LeafyGrass", LEAF)
    stemp = P("Stems", "SmoothPlastic", LEAF_LIGHT)
    pink = P("FlowersPink", "SmoothPlastic", PINK)
    yellow = P("FlowersYellow", "SmoothPlastic", YELLOW)
    white = P("FlowersWhite", "SmoothPlastic", PETAL)
    violet = P("FlowersViolet", "SmoothPlastic", VIOLET)
    iron = P("Iron", "Metal", IRON)
    glow = P("LampGlow", "Neon", GLOW, neon_light={"range": 20, "brightness": 1.1})
    wood = P("Timber", "Wood", (146, 100, 62))
    shed = P("ShedBoards", "WoodPlanks", (92, 142, 146))
    roof = P("ShedRoof", "RoofShingles", (176, 82, 62))
    trim = fence
    window = P("ShedWindow", "SmoothPlastic", (64, 82, 116))
    red = P("Red", "SmoothPlastic", RED)

    # lawn: gently rolling (the ground's level, 0, plus a little)
    nx, ny = 22, 5
    grid = [[(-60 + 120 * i / nx, 12.3 + 23.7 * j / ny, 0.05 + (0.0 if j in (0, ny) else 0.12 + 0.1 * math.sin(i * 1.3 + j) + 0.08 * math.sin(i * 0.6 - j * 1.7))) for i in range(nx + 1)] for j in range(ny + 1)]
    sheet(lawn, grid, lambda i, j: Vector((0, 0, -0.6 - grid[i][j][2])))
    # stepping stones from the house to the garden gate
    for k in range(13):
        t = k / 12
        y = 13.4 + 19.2 * t
        x = 4.5 - 7.0 * smooth(t) + 1.3 * math.sin(t * 6.5)
        pts = [(x + math.cos(a) * r * 1.15, y + math.sin(a) * r * 0.8) for a, r in [((q + 0.2 * rng.random()) / 7 * TAU + k, rng.uniform(0.72, 0.9)) for q in range(7)]]
        plate(stone, pts, -0.2, 0.42 + rng.uniform(-0.02, 0.04), 0.07)
    # picket fence with a rose arch for a gate
    gx, fy = -2.5, 33.0
    x = -59.5
    i = 0
    while x < 60:
        if abs(x - gx) > 1.9:
            h = 3.0 + 0.25 * math.cos(i * TAU / 8)
            wob = rng.uniform(-0.05, 0.05)
            slab(fence, [(x - 0.3, 0.2), (x + 0.3, 0.2), (x + 0.3 + wob, h - 0.4), (x + wob, h), (x - 0.3 + wob, h - 0.4)], fy - 0.1, fy + 0.1)
        x += 1.08
        i += 1
    for a, b in ((-60, gx - 1.75), (gx + 1.75, 60)):
        n = max(1, round((b - a) / 14))
        for k in range(n):
            p, q_ = lerp(a, b, k / n), lerp(a, b, (k + 1) / n)
            for z in (0.85, 2.15):
                bx(rail, p, q_ - 0.02, fy + 0.06, fy + 0.3, z - 0.17, z + 0.17)
            bx(rail, p - 0.22, p + 0.22, fy + 0.02, fy + 0.46, -0.3, 2.9)
    for s in (-1, 1):
        for dy in (-0.7, 0.7):
            bx(fence, gx + s * 1.75 - 0.17, gx + s * 1.75 + 0.17, fy + dy - 0.17, fy + dy + 0.17, -0.3, 5.6)
        for z in (1.6, 3.0, 4.4):
            bx(fence, gx + s * 1.75 - 0.08, gx + s * 1.75 + 0.08, fy - 0.7, fy + 0.7, z - 0.1, z + 0.1)
    arch = [(gx + 1.9 * math.cos(a), 5.5 + 1.3 * math.sin(a)) for a in [k / 8 * math.pi for k in range(9)]]
    for dy in (-0.7, 0.7):
        fence.loft([[(gx + (x - gx) * k, fy + dy + o, 5.5 + (z - 5.5) * k) for k, o in ((1.0, -0.15), (1.0, 0.15), (0.82, 0.15), (0.82, -0.15))] for x, z in arch])
    for k in range(1, 8):
        a = k / 8 * math.pi
        bx(fence, gx + 1.74 * math.cos(a) - 0.1, gx + 1.74 * math.cos(a) + 0.1, fy - 0.95, fy + 0.95, 5.5 + 1.2 * math.sin(a) - 0.1, 5.5 + 1.2 * math.sin(a) + 0.1)
    for k in range(17):  # roses over it
        a = -0.4 + k / 16 * (math.pi + 0.8)
        zz = 5.5 + 1.35 * math.sin(a) if 0 <= a <= math.pi else 5.5 - (abs(a - math.pi / 2) - math.pi / 2) * 6
        xx = gx + 1.95 * math.cos(a) if 0 <= a <= math.pi else gx + (1.9 if a < 0 else -1.9)
        puff(dark if k % 2 else green, (xx, fy - 0.2 + 0.5 * (-1) ** k, zz), rng.uniform(0.5, 0.75), rng)
        for q_ in range(2):
            puff(pink if (k + q_) % 3 else white, (xx + rng.uniform(-0.4, 0.4), fy - 0.85 - rng.uniform(0, 0.2), zz + rng.uniform(-0.3, 0.4)), 0.2, rng, (1, 1, 1))
    for s in (-1, 1):
        for z in (0.6, 1.6, 2.6, 3.5):
            puff(green if z > 2 else dark, (gx + s * 1.85, fy - 0.5, z), 0.62, rng)
    # flower beds along the fence, edged with stones
    for x0, x1 in ((-26, -6), (1.5, 22)):
        plate(soil, [(x0, 30.4), (x1, 30.4), (x1, 32.7), (x0, 32.7)], -0.1, 0.5, 0.12)
        k = 0
        x = x0
        while x < x1:
            cbox(stone, (1.6, 0.5, 0.55), at=(x + 0.85, 30.3 + 0.05 * math.sin(k * 2), 0.4), rot=(0, 0, rng.uniform(-5, 5)), c=0.1)
            x += 1.72
            k += 1
        x = x0 + 0.9
        k = 0
        while x < x1 - 0.5:
            y = 31.6 + 0.45 * (-1) ** k
            kind = k % 4
            if kind == 0:
                for q_ in range(3):
                    puff(dark if q_ else green, (x + rng.uniform(-0.5, 0.5), y + 0.2, 0.8 + 0.3 * q_), rng.uniform(0.6, 0.8), rng)
                for q_ in range(4):
                    puff(violet, (x + rng.uniform(-0.6, 0.6), y - 0.35, 0.9 + rng.uniform(0, 0.9)), 0.17, rng, (1, 1, 1))
            else:
                p = (pink, yellow, white)[kind - 1]
                for q_ in range(3):
                    fx, fy2, h = x + (q_ - 1) * 0.45, y + rng.uniform(-0.3, 0.3), rng.uniform(1.1, 1.9)
                    stemp.tube([(fx, fy2, 0.4), (fx + 0.06, fy2, 0.4 + h)], [0.07, 0.06], sides=3)
                    if q_ % 2:
                        leaf(stemp, (fx, fy2, 0.5), (0.5, -0.6, 0.7), (0, 0, 1), 0.7, 0.26)
                    lathe(p, [(0.1, 0.3 + h), (0.36, 0.44 + h)], at=(fx + 0.06, fy2, 0), seg=6, spin=q_)
                    yl = yellow if p is not yellow else red
                    lathe(yl, [(0.15, 0.4 + h)], at=(fx + 0.06, fy2, 0), seg=5, tip=0.56 + h)
            x += 1.6
            k += 1
    # two round bushes near the house, so the sill has something below it
    for x, y, r in ((-12.0, 15.5, 1.3), (12.5, 15.0, 1.5), (15.0, 16.0, 1.1), (-30, 20, 1.6), (33, 22, 1.8)):
        for q_ in range(4):
            puff(green if q_ % 2 else dark, (x + rng.uniform(-0.8, 0.8) * r, y + rng.uniform(-0.5, 0.5), 0.5 * r + 0.25 * q_ * r), r * rng.uniform(0.7, 0.9), rng)
    # the garden lamp by the path
    with put(T(4.6, 25.2, 0.1), iron, glow, stone):
        plate(stone, ngon(0.8, 8), -0.2, 0.32, 0.1)
        lathe(iron, [(0.4, 0.3), (0.4, 0.55), (0.2, 0.8), (0.14, 1.2), (0.12, 3.6), (0.2, 3.7), (0.2, 3.85)], seg=8)
        lathe(glow, [(0.3, 3.98), (0.42, 4.75)], seg=6)
        for k in range(6):
            a = k / 6 * TAU
            iron.tube([(math.cos(a) * 0.33, math.sin(a) * 0.33, 3.9), (math.cos(a) * 0.48, math.sin(a) * 0.48, 4.8)], [0.06, 0.06], sides=4)
        lathe(iron, [(0.2, 3.8), (0.4, 3.92), (0.36, 4.0)], seg=6)
        lathe(iron, [(0.62, 4.76), (0.62, 4.86), (0.2, 5.2)], seg=6, tip=5.5)
    # a swing seat for two
    with put(T(13.0, 26.2, 0.1, rot=(0, 0, 190)), wood, iron, red, white):
        for s in (-1, 1):
            for sy in (-1, 1):
                wood.tube([(s * 3.0, sy * 1.7, -0.2), (s * 2.5, sy * 0.1, 6.3)], [0.2, 0.17], sides=6)
            wood.tube([(s * 2.84, -1.1, 1.8), (s * 2.84, 1.1, 1.8)], [0.13, 0.13], sides=5)
        wood.tube([(-3.1, 0, 6.2), (3.1, 0, 6.2)], [0.22, 0.22], sides=6)
        with put(T(0, 0, 6.1, rot=(-7, 0, 0)), wood, iron, red, white):
            for k in range(4):
                bx(wood, -1.7, 1.7, -0.72 + k * 0.38, -0.4 + k * 0.38, -4.5, -4.34, 0.03)
            for k in range(3):
                bx(wood, -1.7, 1.7, -0.86, -0.72, -4.1 + k * 0.45, -3.78 + k * 0.45, 0.03)
            for s in (-1, 1):
                bx(wood, *sorted((s * 1.55, s * 1.75)), -0.85, 0.85, -3.75, -3.6, 0.03)
                for y in (-0.8, 0.75):
                    iron.tube([(s * 1.66, y * 0.25, -0.1), (s * 1.66, y, -4.4)], [0.05, 0.05], sides=4)
            cushion(red, 1.0, 1.0, 0.45, T(-0.9, -0.42, -3.85, rot=(64, 0, 0)), seg=12)
            cushion(white, 0.95, 0.95, 0.45, T(0.75, -0.42, -3.88, rot=(64, 0, 0)), seg=12)
    # the shed, with a wonky door and a pile of logs
    with put(T(-14.5, 26.5, 0.0, rot=(0, 0, 150)), shed, roof, trim, window, wood, iron, stone):
        w, d, h = 3.4, 2.6, 6.2
        bx(stone, -w - 0.25, w + 0.25, -d - 0.25, d + 0.25, -0.2, 0.55, 0.08)
        bx(shed, -w, w, -d, d, 0.4, h)
        for s in (-1, 1):
            shed.poly_yz([(-d, h - 0.1), (d, h - 0.1), (0, h + 2.4)], 0.3, x=s * (w - 0.15))
            for sy in (-1, 1):
                bx(trim, *sorted((s * (w - 0.14), s * (w + 0.1))), *sorted((sy * (d - 0.3), sy * (d + 0.1))), 0.58, h - 0.06)
        for s in (-1, 1):
            for k in range(5):
                t0, t1 = k / 5, min(1.0, (k + 1.3) / 5)

                def pt(t, off):
                    y, z = lerp(d + 0.6, 0, t), lerp(h - 0.55, h + 2.45, t)
                    n = Vector((0, 2.4, d)).normalized()
                    return (s * (y + n.y * off), z + n.z * off)

                roof.poly_yz([pt(t0, 0.36), pt(t1, 0.2), pt(t1, 0.0), pt(t0, 0.0)], 2 * w + 1.0, x=0)
        bx(roof, -w - 0.56, w + 0.56, -0.26, 0.26, h + 2.4, h + 2.82, 0.08)
        with put(T(-0.9, d, 0), shed, trim, wood, iron):
            slab(trim, rect(-1.25, 1.25, 0.5, 5.2), -0.1, 0.12)
            slab(wood, rect(-1.0, 1.0, 0.55, 4.95), -0.1, 0.2, 0.04, 0.0)
            for z in (1.3, 4.1):
                slab(trim, rect(-0.95, 0.95, z - 0.2, z + 0.2), 0.0, 0.27, 0.03)
            with put(T(0, 0, 2.7, rot=(0, 34, 0)), trim):
                slab(trim, rect(-0.16, 0.16, -1.5, 1.5), 0.0, 0.265)
            iron.ball(0.14, at=(0.75, 0.3, 2.7), subdiv=1)
        with put(T(2.0, d, 3.7), trim, window):
            moulding(trim, 1.5, 1.5, 0.22, 0.2, T(), back=-0.1)
            slab(window, rect(-0.78, 0.78, -0.78, 0.78), -0.1, 0.06)
            slab(trim, rect(-0.07, 0.07, -0.76, 0.76), 0.0, 0.13)
            slab(trim, rect(-0.76, 0.76, -0.07, 0.07), 0.0, 0.12)
        for k, (x, z) in enumerate(((1.4, 0.3), (2.1, 0.3), (2.8, 0.3), (1.75, 0.86), (2.45, 0.86), (2.1, 1.42))):
            wood.cyl(0.34, 0.34, 1.8, at=(x, d + 0.3, z + 0.1), rot=(-90, 0, 0), segments=8)
            trim.cyl(0.26, 0.26, 0.08, at=(x, d + 2.04, z + 0.1), rot=(-90, 0, 0), segments=8)
    # a slime garden gnome by the path
    with put(T(-1.9, 21.6, 0.15, rot=(0, 0, 190)), stemp, red, white, iron):
        lathe(stemp, [(0.5, 0), (0.62, 0.2), (0.55, 0.6), (0.3, 0.95)], seg=10, tip=1.05)
        lathe(red, [(0.52, 0.72), (0.34, 1.1), (0.16, 1.6)], seg=8, tip=2.1)
        lathe(white, [(0.4, 0.2), (0.4, 0.4), (0.2, 0.5)], at=(0, 0.32, 0), seg=8, tip=0.55)
        for s in (-1, 1):
            iron.ball(0.08, at=(s * 0.2, 0.5, 0.62), subdiv=1)
    return [lawn, stone, soil, fence, rail, dark, green, stemp, pink, yellow, white, violet, iron, glow, wood, shed, roof, window, red]


def courses(pa, pb, x0, x1, y0, z0, y1, z1, n, thick=0.36):
    """One slope of a roof in overlapping courses, from its eave (y0, z0) to its ridge (y1, z1)."""
    e = Vector((y1 - y0, z1 - z0))
    nrm = Vector((-e.y, e.x)).normalized()
    if nrm.y < 0:
        nrm = -nrm
    for k in range(n):
        t0, t1 = k / n, min(1.02, (k + 1.35) / n)

        def pt(t, off):
            return (y0 + e.x * t + nrm.x * off, z0 + e.y * t + nrm.y * off)

        low = -0.12 - 0.07 * (k % 2)
        (pa if k % 2 else pb).poly_yz([pt(t0, thick), pt(t1, thick * 0.42), pt(t1, low), pt(t0, low)], x1 - x0 - 0.1 * (k % 2), x=(x0 + x1) / 2)


def lit_window(frame, light, m, w, h, shutter=None, box=None, plants=(), bars=(1, 1)):
    """A house window on a +Y face: frame, lit pane, glazing bars, sill; shutters and a window box."""
    with put(m, frame, light, *[p for p in (shutter, box, *plants) if p is not None]):
        moulding(frame, w, h, 0.28, 0.26, T(), back=-0.1)
        slab(light, rect(-w / 2 - 0.02, w / 2 + 0.02, -h / 2 - 0.02, h / 2 + 0.02), -0.1, 0.06)
        for k in range(bars[0]):
            x = -w / 2 + w * (k + 1) / (bars[0] + 1)
            slab(frame, rect(x - 0.09, x + 0.09, -h / 2, h / 2), 0.0, 0.16)
        for k in range(bars[1]):
            z = -h / 2 + h * (k + 1) / (bars[1] + 1)
            slab(frame, rect(-w / 2, w / 2, z - 0.09, z + 0.09), 0.0, 0.145)
        bx(frame, -w / 2 - 0.5, w / 2 + 0.5, -0.05, 0.45, -h / 2 - 0.5, -h / 2 - 0.24)
        slab(frame, [(-w / 2 - 0.4, h / 2 + 0.24), (w / 2 + 0.4, h / 2 + 0.24), (w / 2 + 0.3, h / 2 + 0.62), (-w / 2 - 0.3, h / 2 + 0.62)], -0.05, 0.34)
        if shutter is not None:
            for s in (-1, 1):
                x = s * (w / 2 + 0.78)
                slab(shutter, rect(x - 0.45, x + 0.45, -h / 2 - 0.15, h / 2 + 0.15), -0.05, 0.16, 0.04, 0.0)
                for z in (-h / 4, h / 4):
                    slab(shutter, rect(x - 0.3, x + 0.3, z - h / 5, z + h / 5), 0.0, 0.23, 0.05, 0.0)
        if box is not None:
            bx(box, -w / 2 - 0.2, w / 2 + 0.2, 0.1, 0.85, -h / 2 - 1.1, -h / 2 - 0.52, 0.05)
            k = 0
            x = -w / 2
            while x <= w / 2 + 0.01:
                p = plants[k % len(plants)]
                p.ball(0.34 if k % len(plants) == 0 else 0.22, at=(x, 0.5, -h / 2 - 0.4 + (0.05 if k % len(plants) == 0 else 0.22)), subdiv=1)
                x += 0.42
                k += 1


def room_house_a():
    """A clapboard house with a navy roof and a porch."""
    rng = rng_for("RoomHouseA")
    siding = P("Siding", "Wood", (214, 208, 190))
    board = P("SidingShade", "Wood", (196, 190, 172))
    stone = P("Stone", "Cobblestone", (132, 124, 118))
    trim = P("Trim", "SmoothPlastic", (250, 244, 232))
    ra, rb = P("Roof", "RoofShingles", NAVY), P("RoofDark", "RoofShingles", NAVY_DARK)
    lit = P("WindowsLit", "Neon", (255, 206, 120), neon_light={"range": 18, "brightness": 0.9})
    dim = P("WindowsDark", "SmoothPlastic", (52, 66, 98))
    teal = P("Shutters", "Wood", TEAL)
    door = P("Door", "Wood", (176, 70, 58))
    brick = P("Chimney", "Brick", (150, 84, 70))
    wood = P("Porch", "WoodPlanks", WEATHERED)
    green = P("Bushes", "LeafyGrass", LEAF_DARK)
    pink = P("Flowers", "SmoothPlastic", PINK)
    brass = P("Brass", "Metal", BRASS, variant="Gold")
    hw, d0, d1, h = 13.6, -8.0, 7.0, 12.4
    bx(stone, -hw - 0.3, hw + 0.3, d0 - 0.3, d1 + 0.3, -0.5, 1.5, 0.1)
    bx(board, -hw, hw, d0, d1, 1.0, h)
    for k in range(14):  # clapboards on the front and the ends
        z = 1.5 + k * 0.78
        siding.poly_yz([(d1 - 0.1, z), (d1 + 0.2, z), (d1 + 0.06, z + 0.74), (d1 - 0.1, z + 0.74)], 2 * hw - 0.4)
        for s in (-1, 1):
            with put(T(s * hw, -0.5, 0, rot=(0, 0, -s * 90)), siding):
                siding.poly_yz([(-0.1, z + 0.004), (0.2, z + 0.004), (0.06, z + 0.744), (-0.1, z + 0.744)], d1 - d0 - 0.4)
    for s in (-1, 1):
        for y in (d0, d1):
            bx(trim, *sorted((s * (hw - 0.35), s * (hw + 0.34))), y - 0.36, y + 0.36, 1.2, h + 0.2)
    bx(trim, -hw + 0.1, hw - 0.1, d1 - 0.1, d1 + 0.34, h - 0.55, h + 0.1)
    bx(trim, -hw + 0.1, hw - 0.1, d1 - 0.1, d1 + 0.3, 6.5, 6.9)
    # gable roof, ridge along X, with a little gable dormer in front
    ym, zr = (d0 + d1) / 2, h + 7.2
    for s in (-1, 1):
        board.poly_yz([(d0, h - 0.1), (d1, h - 0.1), (ym, zr - 0.2)], 0.4, x=s * (hw - 0.21))
        trim.poly_yz([(d1 + 1.1, h - 0.9), (d1 + 1.1, h - 0.3), (ym, zr + 0.35), (d0 - 1.1, h - 0.3), (d0 - 1.1, h - 0.9), (ym, zr - 0.5)], 0.4, x=s * (hw + 0.6))
        with put(T(s * hw, ym, h + 2.6, rot=(0, 0, -s * 90)), trim, dim):
            lit_window(trim, dim, T(), 1.8, 2.4)
    courses(ra, rb, -hw - 0.75, hw + 0.75, d1 + 1.1, h - 0.55, ym, zr + 0.1, 9)
    courses(ra, rb, -hw - 0.75, hw + 0.75, d0 - 1.1, h - 0.55, ym, zr + 0.1, 9)
    bx(rb, -hw - 0.88, hw + 0.88, ym - 0.35, ym + 0.35, zr + 0.05, zr + 0.65, 0.1)
    bx(board, 3.6, 8.4, 1.6, 5.6, h - 0.2, h + 4.0)
    slab(board, [(3.6, h + 3.9), (8.4, h + 3.9), (6.0, h + 6.2)], 4.0, 5.58)
    lit_window(trim, lit, T(6.0, 5.6, h + 2.4), 1.9, 2.2)
    for s in (-1, 1):
        for k in range(4):
            t0, t1 = k / 4, min(1.02, (k + 1.35) / 4)
            pts = []
            for t, off in ((t0, 0.3), (t1, 0.14), (t1, -0.1 - 0.08 * (k % 2)), (t0, -0.1 - 0.08 * (k % 2))):
                pts.append((6.0 + s * lerp(3.0, 0, t) + s * off * 0.66, h + lerp(3.35, 6.3, t) + off * 0.75))
            slab(ra if k % 2 else rb, pts, 0.6 - 0.1 * (k % 2), 6.1 - 0.05 * (k % 2))
    # chimney
    bx(brick, -8.6, -6.2, -2.6, -0.4, h + 2, zr + 3.2, 0.08)
    bx(brick, -8.9, -5.9, -2.9, -0.1, zr + 2.5, zr + 3.0, 0.08)
    for x in (-7.95, -6.85):
        lathe(rb, [(0.4, zr + 3.1), (0.45, zr + 4.0), (0.34, zr + 4.0)], at=(x, -1.5, 0), seg=8)
    # windows
    plants = (green, pink)
    lit_window(trim, lit, T(8.0, d1 + 0.12, 4.0), 3.0, 3.0, teal, teal, plants, bars=(1, 1))
    lit_window(trim, dim, T(-9.6, d1 + 0.12, 4.0), 2.6, 3.0, teal, teal, plants)
    lit_window(trim, dim, T(9.2, d1 + 0.12, 9.6), 2.2, 2.8, teal)
    lit_window(trim, lit, T(0.0, d1 + 0.12, 9.6), 2.2, 2.8, teal)
    lit_window(trim, lit, T(-9.2, d1 + 0.12, 9.6), 2.2, 2.8, teal)
    # porch and door
    px0, px1, py1 = -6.2, 3.6, d1 + 4.2
    bx(wood, px0, px1, d1 - 0.5, py1, 0.9, 1.4, 0.06)
    bx(stone, px0 + 0.4, px1 - 0.4, d1, py1 - 0.4, -0.4, 1.0)
    for k in range(3):
        bx(wood, -2.6, 0.4, py1 - 0.3, py1 + 1.5 - k * 0.5, -0.1 + k * 0.33, 0.3 + k * 0.33, 0.04)
    for x in (px0 + 0.4, -2.9, 0.7, px1 - 0.4):
        bx(trim, x - 0.22, x + 0.22, py1 - 0.6, py1 - 0.16, 1.3, 6.0, 0.05)
        bx(trim, x - 0.34, x + 0.34, py1 - 0.72, py1 - 0.04, 1.35, 1.9, 0.05)
    for a, b in ((px0 + 0.4, -2.9), (0.7, px1 - 0.4)):
        for z in (1.75, 2.75):
            bx(trim, a, b, py1 - 0.48, py1 - 0.28, z - 0.1, z + 0.12)
        n = int((b - a) / 0.5)
        for k in range(1, n):
            x = a + (b - a) * k / n
            bx(trim, x - 0.08, x + 0.08, py1 - 0.46, py1 - 0.3, 1.8, 2.7)
    bx(trim, px0 - 0.1, px1 + 0.1, py1 - 0.75, py1 + 0.02, 5.9, 6.4)
    courses(ra, rb, px0 - 0.6, px1 + 0.6, py1 + 0.7, 6.15, d1, 7.6, 4, 0.3)
    with put(T(-1.1, d1 + 0.1, 1.4), trim, door, brass, dim):
        slab(trim, rect(-1.7, 1.7, 0, 5.0), -0.1, 0.18)
        slab(door, rect(-1.2, 1.2, 0.05, 4.5), -0.1, 0.27, 0.05, 0.0)
        for s in (-1, 1):
            slab(door, rect(*sorted((s * 0.2, s * 0.95)), 0.5, 1.9), 0.0, 0.36, 0.08, 0.0)
        slab(dim, [(-0.8, 2.6), (0.8, 2.6), (0.8, 3.5), (0.4, 3.95), (-0.4, 3.95), (-0.8, 3.5)], 0.0, 0.33)
        brass.ball(0.16, at=(0.9, 0.36, 2.2), subdiv=1)
    # porch lantern, bushes
    with put(T(1.4, d1 + 0.2, 4.6), lit, brass):
        bx(lit, -0.25, 0.25, 0.1, 0.6, -0.4, 0.4)
        brass.cyl(0.5, 0.1, 0.35, at=(0, 0.35, 0.38), segments=6)
        bx(brass, -0.32, 0.32, 0.05, 0.66, -0.56, -0.38)
    for x, r in ((-12.4, 1.2), (-10.6, 1.0), (-8.6, 1.1), (5.6, 1.0), (7.6, 1.2), (9.8, 1.0), (12.0, 1.3)):
        puff(green, (x, d1 + 1.4, r * 0.6), r, rng)
        for q_ in range(2):
            puff(pink, (x + rng.uniform(-0.6, 0.6), d1 + 2.1, r * rng.uniform(0.8, 1.2)), 0.2, rng, (1, 1, 1))
    return [siding, board, stone, trim, ra, rb, lit, dim, teal, door, brick, wood, green, pink, brass]


def room_house_b():
    """A half-timbered cottage with a steep terracotta roof and a bay window."""
    rng = rng_for("RoomHouseB")
    plaster = P("Plaster", "Plaster", (232, 218, 192))
    timber = P("Timber", "Wood", OAK)
    brick = P("Brick", "Brick", (156, 92, 76))
    ra, rb = P("Roof", "ClayRoofTiles", TERRACOTTA), P("RoofDark", "ClayRoofTiles", (150, 58, 46))
    lit = P("WindowsLit", "Neon", (255, 206, 120), neon_light={"range": 18, "brightness": 0.9})
    dim = P("WindowsDark", "SmoothPlastic", (52, 66, 98))
    trim = P("Trim", "SmoothPlastic", (240, 230, 208))
    door = P("Door", "Wood", TEAL)
    iron = P("Iron", "Metal", IRON)
    green = P("Ivy", "LeafyGrass", LEAF_DARK)
    pink = P("Roses", "SmoothPlastic", RED)
    stone = P("Steps", "Limestone", (178, 166, 150))
    # the long wing (ridge along X) and the front gable (ridge along Y) at the right
    hw, d0, d1, h = 14.0, -7.5, 5.0, 8.2
    bx(brick, -hw - 0.2, hw - 0.1, d0 - 0.2, d1 + 0.2, -0.5, 4.4, 0.08)
    bx(plaster, -hw, hw - 0.3, d0, d1, 4.0, h)
    ym, zr = (d0 + d1) / 2, h + 7.6
    for s, x in ((-1, -hw + 0.2), (1, hw - 0.5)):
        plaster.poly_yz([(d0, h - 0.1), (d1, h - 0.1), (ym, zr - 0.3)], 0.4, x=x)
        trim.poly_yz([(d1 + 1.0, h - 1.1), (d1 + 1.0, h - 0.5), (ym, zr + 0.2), (d0 - 1.0, h - 0.5), (d0 - 1.0, h - 1.1), (ym, zr - 0.6)], 0.4, x=x + s * 0.55)
    courses(ra, rb, -hw - 0.9, hw + 0.55, d1 + 1.0, h - 0.75, ym, zr, 9)
    courses(ra, rb, -hw - 0.9, hw + 0.55, d0 - 1.0, h - 0.75, ym, zr, 9)
    bx(rb, -hw - 0.98, hw + 0.63, ym - 0.35, ym + 0.35, zr - 0.05, zr + 0.55, 0.1)
    # timbers on the wing's front
    bx(timber, -hw - 0.05, hw - 0.6, d1 - 0.1, d1 + 0.24, 4.3, 4.8)
    bx(timber, -hw - 0.04, hw - 0.6, d1 - 0.1, d1 + 0.22, h - 0.6, h - 0.1)
    for x in (-13.7, -10.6, -7.2, -3.8, -0.6, 2.4):
        bx(timber, x - 0.24, x + 0.24, d1 - 0.1, d1 + 0.2, 4.6, h - 0.3)
    for x0, x1 in ((-13.4, -10.9), (-3.5, -0.9)):
        a, b = (x0, 4.8), (x1, h - 0.6)
        dx, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dz)
        nx, nz = -dz / L * 0.2, dx / L * 0.2
        slab(timber, [(a[0] + nx, a[1] + nz), (a[0] - nx, a[1] - nz), (b[0] - nx, b[1] - nz), (b[0] + nx, b[1] + nz)], d1 - 0.1, d1 + 0.16)
    # front gable block
    gx0, gx1, gd = 4.0, 13.0, 9.0
    gm = (gx0 + gx1) / 2
    bx(brick, gx0 - 0.15, gx1 + 0.15, d0 + 2, gd + 0.15, -0.5, 4.5, 0.08)
    bx(plaster, gx0, gx1, d0 + 2, gd, 4.0, 9.4)
    slab(plaster, [(gx0, 9.3), (gx1, 9.3), (gm, 16.0)], -1.0, gd - 0.02)
    for z, dz in ((4.6, 0.3), (9.4, 0.3)):
        bx(timber, gx0 - 0.1, gx1 + 0.1, gd - 0.1, gd + 0.26, z - dz, z + dz)
    for x in (gx0 + 0.15, gx1 - 0.15, gm - 1.9, gm + 1.9):
        bx(timber, x - 0.25, x + 0.25, gd - 0.1, gd + 0.22, 4.7, 9.3)
    bx(timber, gm - 0.25, gm + 0.25, gd - 0.1, gd + 0.22, 9.5, 15.2)
    for s in (-1, 1):
        a, b = (gm + s * 3.2, 9.6), (gm + s * 0.2, 12.4)
        dx, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dz)
        nx, nz = -dz / L * 0.22, dx / L * 0.22
        slab(timber, [(a[0] + nx, a[1] + nz), (a[0] - nx, a[1] - nz), (b[0] - nx, b[1] - nz), (b[0] + nx, b[1] + nz)], gd - 0.1, gd + 0.16)
        slab(trim, [(gm + s * 5.5, 8.2), (gm + s * 5.5, 8.9), (gm, 16.9), (gm, 15.9)], gd + 0.5, gd + 0.95)
        n = 9
        for k in range(n):
            t0, t1 = k / n, min(1.02, (k + 1.35) / n)
            nv = Vector((8.0, 5.5)).normalized()
            pts = [(gm + s * (lerp(5.5, 0, t) + nv.x * off), lerp(8.4, 16.4, t) + nv.y * off) for t, off in ((t0, 0.36), (t1, 0.15), (t1, -0.12 - 0.08 * (k % 2)), (t0, -0.12 - 0.08 * (k % 2)))]
            slab(ra if k % 2 else rb, pts, -1.4 - 0.1 * (k % 2), gd + 0.85 - 0.06 * (k % 2))
    bx(rb, gm - 0.35, gm + 0.35, -1.3, gd + 1.03, 16.4, 16.95, 0.1)
    # a bay window in the gable, a small round one above, windows along the wing
    with put(T(gm, gd, 0), brick, trim, lit, ra, rb, timber):
        pts = [(-2.4, -0.2), (2.4, -0.2), (1.6, 1.6), (-1.6, 1.6)]
        plate(brick, pts, -0.4, 2.3, 0.06)
        plate(trim, [(x * 1.06, y * 1.1) for x, y in pts], 2.2, 2.55, 0.06)
        plate(lit, [(x * 0.93, y * 0.93) for x, y in pts], 2.4, 5.9)
        plate(trim, [(x * 1.06, y * 1.1) for x, y in pts], 5.7, 6.15, 0.06)
        plate(ra, [(x * 1.18, y * 1.22) for x, y in pts], 6.05, 7.5, 1.0)
        for x, y in ((-2.2, 0.16), (2.2, 0.16), (-1.52, 1.5), (1.52, 1.5), (0.0, 1.5)):
            bx(trim, x - 0.16, x + 0.16, y - 0.16, y + 0.16, 2.4, 5.9)
        bx(trim, -1.5, 1.5, 1.4, 1.62, 4.1, 4.32)
    lit_window(trim, lit, T(gm, gd + 0.1, 7.6), 2.4, 2.0)
    lit_window(trim, dim, T(-9.2, d1 + 0.1, 6.3), 2.2, 2.0, None, timber, (green, pink))
    lit_window(trim, lit, T(-5.95, d1 + 0.1, 6.3), 2.2, 2.0, None, timber, (green, pink))
    lit_window(trim, dim, T(-11.0, d1 + 0.22, 2.2), 2.4, 2.2)
    # door under a little tiled hood
    with put(T(-2.2, d1 + 0.2, 0), trim, door, iron, lit, ra, rb, timber, stone):
        for k in range(2):
            bx(stone, -1.9 + 0.2 * k, 1.9 - 0.2 * k, -0.2, 1.7 - k * 0.7, -0.2 + 0.3 * k, 0.3 + 0.3 * k, 0.05)
        slab(timber, [(-1.5, 0.5), (1.5, 0.5), (1.5, 4.0), (0.9, 4.75), (0, 5.0), (-0.9, 4.75), (-1.5, 4.0)], -0.1, 0.16)
        slab(door, [(-1.15, 0.55), (1.15, 0.55), (1.15, 3.8), (0.7, 4.4), (0, 4.6), (-0.7, 4.4), (-1.15, 3.8)], -0.1, 0.26, 0.05, 0.0)
        for z in (1.2, 2.3):
            slab(iron, [(-1.1, z - 0.1), (0.6, z - 0.06), (0.75, z), (0.6, z + 0.06), (-1.1, z + 0.1)], 0.2, 0.31)
        slab(lit, ngon(0.34, 8, 0, 3.1), 0.2, 0.32)
        for s in (-1, 1):
            timber.poly_yz([(0.0, 4.2), (0.25, 4.2), (1.5, 5.3), (1.5, 5.55), (0.0, 5.55)], 0.28, x=s * 1.6)
        courses(ra, rb, -2.2, 2.2, 1.9, 5.45, -0.1, 6.6, 3, 0.28)
    # chimney with two pots, ivy climbing the brick
    bx(brick, -12.6, -10.0, -2.6, -0.2, h + 1, zr + 2.4, 0.08)
    bx(brick, -12.9, -9.7, -2.9, 0.1, zr + 1.7, zr + 2.2, 0.08)
    for x in (-11.9, -10.7):
        lathe(ra, [(0.42, zr + 2.3), (0.46, zr + 3.1), (0.36, zr + 3.1)], at=(x, -1.4, 0), seg=8)
    for k in range(16):
        z = 0.6 + k * 0.62
        x = gx0 - 0.2 + 0.5 * math.sin(k * 1.9) + 0.02 * k
        puff(green, (x, gd + 0.1 if x > gx0 else gd - 0.2, z), rng.uniform(0.5, 0.85) * (1 - 0.02 * k), rng, (1, 0.6, 1))
    for x, r in ((-13, 1.2), (-8.6, 1.1), (-6.4, 1.0), (0.6, 1.0), (2.4, 1.2)):
        puff(green, (x, d1 + 1.3, r * 0.55), r, rng)
        for q_ in range(3):
            puff(pink, (x + rng.uniform(-0.7, 0.7), d1 + 2.0, r * rng.uniform(0.6, 1.1)), 0.2, rng, (1, 1, 1))
    return [plaster, timber, brick, ra, rb, lit, dim, trim, door, iron, green, pink, stone]


def room_street_lamp():
    iron = P("Iron", "Metal", (54, 58, 66))
    stone = P("Base", "Limestone", (150, 142, 132))
    glow = P("Glow", "Neon", GLOW, neon_light={"range": 24, "brightness": 1.1})
    gold = P("Trim", "Metal", BRASS, variant="Gold")
    plate(stone, ngon(1.1, 8, 0, 0, math.pi / 8), -0.2, 0.5, 0.14)
    lathe(iron, [(0.62, 0.4), (0.62, 0.9), (0.44, 1.2), (0.36, 2.2), (0.46, 2.4), (0.3, 2.6), (0.22, 3.2), (0.18, 9.6), (0.3, 9.8), (0.3, 10.1), (0.16, 10.3)], seg=8, tip=11.6)
    for z, r in ((2.4, 0.5), (9.9, 0.34)):
        lathe(gold, [(r, z - 0.09), (r + 0.06, z), (r, z + 0.09)], seg=8)
    # a curling arm out to the front with the lantern hanging from it
    iron.tube(spline([(0, 0, 9.0), (0, 0.7, 10.4), (0, 1.9, 10.9), (0, 2.7, 10.5), (0, 2.8, 9.9)], 12), [0.14] * 13, sides=6)
    iron.tube(spline([(0, 0.15, 8.2), (0, 0.9, 8.6), (0, 1.2, 9.5), (0, 0.8, 9.9), (0, 0.6, 9.5)], 10), [0.09] * 11, sides=5)
    with put(T(0, 2.8, 0), iron, glow, gold):
        lathe(iron, [(0.16, 9.5), (0.16, 9.95)], seg=6)
        lathe(iron, [(0.95, 8.95), (0.95, 9.1), (0.4, 9.5)], seg=8, tip=9.8)
        lathe(glow, [(0.4, 7.95), (0.6, 8.6), (0.56, 9.0)], seg=8)
        lathe(gold, [(0.3, 7.7), (0.46, 7.86), (0.44, 8.0)], seg=8)
        lathe(gold, [(0.1, 7.5), (0.14, 7.72)], seg=6)
        for k in range(4):
            a = k / 4 * TAU + math.pi / 4
            iron.tube([(math.cos(a) * 0.46, math.sin(a) * 0.46, 7.9), (math.cos(a) * 0.68, math.sin(a) * 0.68, 8.6), (math.cos(a) * 0.66, math.sin(a) * 0.66, 9.05)], [0.06] * 3, sides=4)
    return [iron, stone, glow, gold]


def room_moon():
    moon = P("Moon", "Neon", (228, 222, 190))
    shade = P("Craters", "Neon", (192, 184, 152))
    deep = P("CraterFloors", "Neon", (168, 160, 130))
    rim = P("Rim", "Neon", (246, 242, 218))
    n = 40
    r = 9.0

    def disc(p, rr, y0, y1, c, x=0.0, z=0.0, seg=n):
        slab(p, ngon(rr, seg, x, z), y0, y1, c, c if p is moon else 0.0)

    disc(moon, r, -0.8, 0.8, 0.4)
    hoop(rim, [[(x, y, z) for x, z in ngon(q, n)] for q, y in ((r - 0.35, 0.7), (r - 0.05, 0.55), (r + 0.06, 0.0), (r - 0.05, -0.55), (r - 0.35, -0.7), (r - 0.9, -0.3), (r - 0.9, 0.3))])
    for x, z, cr in ((-3.2, 3.6, 1.9), (2.6, 4.6, 1.1), (4.6, 0.6, 1.5), (-5.2, -1.4, 1.2), (0.4, 0.6, 1.0), (-1.6, -4.4, 1.7), (3.4, -4.4, 1.3), (6.3, -2.4, 0.6), (-6.4, 1.6, 0.6), (0.6, 7.0, 0.7), (1.0, -7.0, 0.6), (-0.6, 4.2, 0.45), (-3.6, -0.2, 0.5)):
        seg = 16 if cr > 1 else 10
        disc(shade, cr, 0.4, 0.92, 0.06, x, z, seg)
        disc(deep, cr * 0.72, 0.4, 0.99, 0.04, x + cr * 0.12, z + cr * 0.1, seg)
    return [moon, shade, deep, rim]


def room_cloud_night():
    rng = rng_for("RoomCloudNight")
    body = P("Cloud", "SmoothPlastic", (78, 92, 138))
    under = P("CloudUnder", "SmoothPlastic", (58, 68, 108))
    light = P("CloudTop", "SmoothPlastic", (138, 152, 196))
    for x, z, r in ((-10.5, 1.6, 2.4), (-7.2, 2.6, 3.4), (-2.8, 3.9, 4.6), (2.6, 4.4, 5.2), (7.0, 3.0, 4.0), (10.6, 1.9, 2.8), (12.8, 1.2, 1.6)):
        body.ball(r, at=(x, rng.uniform(-0.6, 0.6), z), squash=(1.05, 0.62, 0.82), subdiv=2)
        light.ball(r * 0.82, at=(x + 0.25 * r, 0.12 * r, z + r * 0.33), squash=(1.0, 0.62, 0.72), subdiv=2)
    for x, r in ((-9.0, 2.0), (-4.6, 3.0), (0.4, 3.4), (5.4, 3.0), (9.6, 2.2)):
        under.ball(r, at=(x, rng.uniform(-0.3, 0.3), 1.0), squash=(1.5, 0.66, 0.4), subdiv=2)
    return [body, under, light]


MODELS = {
    "RoomShell": room_shell,
    "RoomWindow": room_window,
    "RoomDoor": room_door,
    "RoomBed": room_bed,
    "RoomNightstands": room_nightstands,
    "RoomDesk": room_desk,
    "RoomChair": room_chair,
    "RoomRug": room_rug,
    "RoomDresser": room_dresser,
    "RoomChairReading": room_chair_reading,
    "RoomMirror": room_mirror,
    "RoomChest": room_chest,
    "RoomShelves": room_shelves,
    "RoomPlants": room_plants,
    "RoomLaundry": room_laundry,
    "RoomWallArt": room_wall_art,
    "RoomFairyLights": room_fairy_lights,
    "RoomCeilingLamp": room_ceiling_lamp,
    "RoomClutter": room_clutter,
    "RoomPhone": room_phone,
    "RoomGarden": room_garden,
    "RoomHouseA": room_house_a,
    "RoomHouseB": room_house_b,
    "RoomStreetLamp": room_street_lamp,
    "RoomMoon": room_moon,
    "RoomCloudNight": room_cloud_night,
}

# every model that stands in the room at the room's own origin
IN_ROOM = [n for n in MODELS if n not in ("RoomPhone", "RoomHouseA", "RoomHouseB", "RoomStreetLamp", "RoomMoon", "RoomCloudNight")]

POINTS = {
    "RoomDesk": {"Screen": (-4.5, 10.335, 7.67)},
    "RoomChair": {"SeatTop": (-4.5, 5.11, 4.51)},
    "RoomBed": {"WifeSeat": (0.55, -7.1, 3.9)},
    "RoomWallArt": {"Poster": (-11.0, 11.35, 9.85)},
}
