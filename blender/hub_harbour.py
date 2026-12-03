"""The hub's harbour: the Harbour Steps, the stepped terraces beside them, the quay, the breakwater,
the lighthouse, piers, boats and quayside props.

The big structures (HarbourSteps, HarbourTerrace*, HarbourQuay*, HarbourBreakwater) are drawn in HUB
COORDINATES: their origin is the hub's origin and the game builds them at CFrame.identity. They're
drawn here as (x, Roblox z, height), `hub()` turns that into Blender axes at the end. Every walking
surface and wall stands on Hub.luau's invisible collision (buildSteps, buildQuay), so the numbers at
the top are the same ones as there.

Boats have their origin on the waterline, midships, with the bow along +Y. Everything else stands on
its origin with its front along +Y.
"""

import math
from contextlib import contextmanager

import bmesh
from mathutils import Matrix, Vector

from dungeon_crypt import T, barnacles, cbox, hoop, inset, lathe, link_chain, ngon, plate, rect, ribbon, slab, sweep, torus
from dungeon_hollow import hull, rock, spline
from lowpoly import Piece, rng_for

TAU = math.tau

# ------------------------------------------------------------------------------- Hub.luau's numbers

EDGE = 86  # the overlook's edge
HALF = 7.0  # half the steps' width
CHEEK = 8.2  # where the terraces and the quay's sides begin
FACE = 7.86  # the cheeks' outer faces: clear of the houses' doorsteps and what stands by them (a gutter
# lies between them and the terraces). Nothing of the steps stands further out than 7.9.
NEWEL = 7.3  # the middle of the newels
RUN = 1.6  # each step is 1 down and RUN deep
FLIGHTS = [(86, 0), (116, -10), (146, -20)]  # where each flight starts and its height
LANDINGS = [(-10, 102, 116), (-20, 132, 146)]
PLATFORMS = [(86, 124, -10), (124, 154, -20)]
QUAY = -30
BLOCK = 44
GARDEN = 33.5
SEA = -33

# ------------------------------------------------------------------------------- colours

LIME = (206, 196, 178)
SHADE = (178, 166, 150)
DARK = (118, 112, 106)
MORTAR = (98, 92, 86)
PLASTER = (244, 236, 220)
OAK = (92, 62, 42)
HONEY = (168, 118, 70)
WEATHERED = (138, 112, 86)
TERRA = (176, 74, 56)
TERRA_DARK = (150, 58, 46)
NAVY = (54, 78, 120)
NAVY_DARK = (42, 62, 100)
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
WINDOW = (255, 206, 120)
GLASS = (96, 150, 190)
ROPE = (196, 164, 112)
WEED = (58, 104, 70)

# every piece a kit here can have: attribute -> (piece name, material, colour, extra arguments)
SPEC = {
    "stone": ("Stone", "Limestone", LIME, {}),
    "shade": ("StoneShade", "Limestone", SHADE, {}),
    "dark": ("StoneDark", "Slate", DARK, {}),
    "mortar": ("Mortar", "Slate", MORTAR, {}),
    "flag_a": ("FlagsLight", "Limestone", (200, 188, 168), {}),
    "flag_b": ("FlagsMid", "Slate", (176, 164, 148), {}),
    "flag_c": ("FlagsDark", "Slate", (146, 138, 128), {}),
    "granite": ("Granite", "Granite", (160, 154, 150), {}),
    "wet": ("StoneWet", "Slate", (84, 88, 86), {}),
    "tile": ("Tiles", "CeramicTiles", TEAL, {}),
    "cream": ("Cream", "Limestone", (248, 240, 222), {}),
    "brass": ("Brass", "Metal", GOLD, {"variant": "Gold"}),
    "iron": ("Iron", "Metal", IRON, {}),
    "rust": ("Rust", "CorrodedMetal", (120, 74, 54), {}),
    "oak": ("Oak", "Wood", OAK, {}),
    "honey": ("Honey", "WoodPlanks", HONEY, {}),
    "planks": ("Planks", "WoodPlanks", WEATHERED, {}),
    "planks_b": ("PlanksDark", "WoodPlanks", (116, 92, 70), {}),
    "post": ("Posts", "Wood", (104, 82, 64), {}),
    "terra": ("Terracotta", "ClayRoofTiles", TERRA, {}),
    "pot": ("Pots", "Sandstone", (198, 104, 74), {}),
    "navy": ("Navy", "RoofShingles", NAVY, {}),
    "grass": ("Grass", "Grass", (98, 152, 66), {}),
    "leaf": ("Leaves", "LeafyGrass", LEAF, {}),
    "leaf_d": ("LeavesDark", "LeafyGrass", LEAF_DARK, {}),
    "leaf_l": ("LeavesLight", "LeafyGrass", LEAF_LIGHT, {}),
    "pink": ("FlowersPink", "SmoothPlastic", PINK, {}),
    "yellow": ("FlowersYellow", "SmoothPlastic", YELLOW, {}),
    "white": ("White", "SmoothPlastic", WHITE, {}),
    "orange": ("Orange", "SmoothPlastic", (240, 138, 62), {}),
    "soil": ("Soil", "Ground", (104, 76, 54), {}),
    "hole": ("Hollow", "Slate", (44, 42, 46), {}),
    "rope": ("Rope", "Fabric", ROPE, {}),
    "canvas": ("Canvas", "Fabric", CREAM, {}),
    "red": ("Red", "Fabric", RED, {}),
    "weed": ("Seaweed", "LeafyGrass", WEED, {}),
    "barn": ("Barnacles", "Limestone", (214, 206, 188), {}),
    "glow": ("Glow", "Neon", GLOW, {}),
    "mastw": ("Spars", "Wood", (178, 136, 88), {}),
    "gold2": ("Gold", "Metal", GOLD, {"variant": "Gold"}),
    "lid": ("Lids", "WoodPlanks", (186, 62, 54), {}),
    "grey": ("GullGrey", "SmoothPlastic", (150, 160, 170), {}),
    "teal": ("Teal", "WoodPlanks", TEAL, {}),
    "brickish": ("Chimney", "Brick", (176, 98, 76), {}),
    "net": ("Net", "Fabric", (92, 122, 104), {}),
    "line": ("Lashings", "Fabric", (120, 92, 66), {}),
}


class Kit:
    """The pieces of one model, made the first time they're used: kit.stone, kit.iron... `same` says
    which attribute stands in for another, to keep a model's piece count down."""

    def __init__(self, **same):
        self.__dict__.update(d={}, same=same, depth=0)

    def __getattr__(self, key):
        if key in self.__dict__["same"]:
            return getattr(self, self.__dict__["same"][key])
        d = self.__dict__["d"]
        return d[key] if key in d else self.new(key, *SPEC[key][:3], **SPEC[key][3])

    def new(self, key, name, material, color, **extra):
        p = Piece(name, material, color, collide="None", **extra)
        p.bm.verts.layers.int.new("old")
        self.__dict__["d"][key] = p
        return p

    @contextmanager
    def put(self, m):
        """Everything added to the kit inside the block is moved by the matrix m. (Each vertex
        remembers the depth of the block it's older than: bmesh's own shapes make Python's
        references to older vertices useless, so a set of them can't tell new from old.)"""
        self.__dict__["depth"] += 1
        depth = self.__dict__["depth"]
        for p in self.__dict__["d"].values():
            lay = p.bm.verts.layers.int["old"]
            for v in p.bm.verts:
                if v[lay] == 0:
                    v[lay] = depth
        yield
        for p in self.__dict__["d"].values():
            lay = p.bm.verts.layers.int["old"]
            new = []
            for v in p.bm.verts:
                if v[lay] == 0:
                    new.append(v)
                elif v[lay] == depth:
                    v[lay] = 0
            if new:
                bmesh.ops.transform(p.bm, matrix=m, verts=new)
        self.__dict__["depth"] -= 1

    def pieces(self):
        out = [p for p in self.__dict__["d"].values() if len(p.bm.verts)]
        for p in out:
            p.bm.verts.layers.int.remove(p.bm.verts.layers.int["old"])
        return out

    def hub(self, east=True):
        """Turns a kit drawn in (x, Roblox z, height) into Blender axes (and into the west side)."""
        m = Matrix.Diagonal((1.0 if east else -1.0, -1.0, 1.0, 1.0))
        out = self.pieces()
        for p in out:
            bmesh.ops.transform(p.bm, matrix=m, verts=p.bm.verts)
        return out


def MX(s=1):
    return T(s=(s, 1, 1))


# ------------------------------------------------------------------------------- stonework


def cup(piece, back, front):
    """Two rings joined, only the front one capped: the back of a stone bedded in a wall or a floor
    is never seen (10 triangles for a quad)."""
    bm = piece.bm
    a, b = [bm.verts.new(Vector(p)) for p in back], [bm.verts.new(Vector(p)) for p in front]
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(b)
    return a + b


def flag(piece, pts, z0, z1, c):
    """A flat stone drawn in X/Y from z0 up to z1, its top narrower by c."""
    return cup(piece, [(x, y, z0) for x, y in pts], [(x, y, z1) for x, y in inset(pts, c)])


def block(piece, pts, y0, y1, c, solid=False):
    """A stone drawn in X/Z on a wall, from y0 (in the wall) out to y1, narrower by c there. (`solid`
    closes its back: an open shape's normals can be guessed wrong, see lowpoly.Piece.build.)"""
    back, front = [(x, y0, z) for x, z in pts], [(x, y1, z) for x, z in inset(pts, c)]
    return piece.loft([back, front]) if solid else cup(piece, back, front)


def prism(piece, pts, x0, x1, c=0.0):
    """An outline drawn in Y/Z, from x0 to x1, its x1 end narrower by c."""
    return piece.loft([[(x0, y, z) for y, z in pts], [(x1, y, z) for y, z in (inset(pts, c) if c else pts)]])


def pick(rng, pieces, weights):
    return rng.choices(pieces, weights)[0]


def cuts(rng, a, b, size, wobble=0.3):
    """Splits a..b into pieces of about `size`, their widths uneven by `wobble`."""
    n = max(1, round(abs(b - a) / size))
    w = [1 + rng.uniform(-wobble, wobble) for _ in range(n)]
    total, out, at = sum(w), [a], a
    for v in w[:-1]:
        at += (b - a) * v / total
        out.append(at)
    return out + [b]


def free(a, b, spans):
    """What's left of a..b without these spans."""
    out = [(a, b)]
    for s0, s1 in spans:
        nxt = []
        for p, q in out:
            if s1 <= p or s0 >= q:
                nxt.append((p, q))
                continue
            if s0 > p:
                nxt.append((p, s0))
            if s1 < q:
                nxt.append((s1, q))
        out = nxt
    return [(p, q) for p, q in out if q - p > 0.35]


def pave(rng, pieces, weights, x0, x1, y0, y1, top, row=2.2, ln=3.2, holes=(), gap=0.07, c=0.07, deep=0.16, skew=0.06, chip=0.12, dip=0.022):
    """Flagstones laid in rows over x0..x1, y0..y1 with their tops at `top`, round rectangular holes
    (x0, x1, y0, y1). They stand in a bed whose top is about 0.1 lower."""
    edges = sorted({y0, y1, *[v for h in holes for v in h[2:] if y0 < v < y1]})
    for a, b in zip(edges, edges[1:]):
        rows = cuts(rng, a, b, row, 0.16)
        for r0, r1 in zip(rows, rows[1:]):
            spans = [h[:2] for h in holes if h[2] < r1 - 0.01 and h[3] > r0 + 0.01]
            for u0, u1 in free(x0, x1, spans):
                xs = cuts(rng, u0, u1, ln * rng.uniform(0.9, 1.1), 0.34)
                for p, q in zip(xs, xs[1:]):
                    s = [rng.uniform(0, skew) for _ in range(8)]
                    pts = [(p + gap + s[0], r0 + gap + s[1]), (q - gap - s[2], r0 + gap + s[3]), (q - gap - s[4], r1 - gap - s[5]), (p + gap + s[6], r1 - gap - s[7])]
                    if rng.random() < chip and q - p > 1.6:
                        k = rng.randrange(4)
                        v, nx, pv = Vector(pts[k]), Vector(pts[(k + 1) % 4]), Vector(pts[k - 1])
                        cut = rng.uniform(0.25, 0.5)
                        pts[k : k + 1] = [tuple(v + (pv - v).normalized() * cut), tuple(v + (nx - v).normalized() * cut)]
                    flag(pick(rng, pieces, weights), pts, top - deep, top - rng.uniform(0, dip), c)


def ring_stones(piece, cx, cy, r0, r1, n, top, deep=0.16, gap=0.06, c=0.06, spin=0.0, dip=0.0, rng=None, sub=1):
    """Wedge stones round a circle."""
    pieces = piece if isinstance(piece, (list, tuple)) else [piece]
    for i in range(n):
        a0, a1 = spin + i / n * TAU, spin + (i + 1) / n * TAU
        g0, g1 = gap / r0 if r0 > 0.2 else 0.0, gap / r1
        pts = [(cx + math.cos(a0 + g0) * (r0 + gap), cy + math.sin(a0 + g0) * (r0 + gap))]
        pts += [(cx + math.cos(a0 + g1 + (a1 - a0 - 2 * g1) * j / sub) * (r1 - gap), cy + math.sin(a0 + g1 + (a1 - a0 - 2 * g1) * j / sub) * (r1 - gap)) for j in range(sub + 1)]
        pts.append((cx + math.cos(a1 - g0) * (r0 + gap), cy + math.sin(a1 - g0) * (r0 + gap)))
        if r0 > 0.2 and sub > 1:
            pts += [(cx + math.cos(a1 - g0 - (a1 - a0 - 2 * g0) * j / sub) * (r0 + gap), cy + math.sin(a1 - g0 - (a1 - a0 - 2 * g0) * j / sub) * (r0 + gap)) for j in range(1, sub)]
        flag(pieces[i % len(pieces)], pts, top - deep, top - (rng.uniform(0, dip) if rng else 0), c)


def courses(rng, pieces, weights, x0, x1, z0, z1, row=1.7, ln=3.6, holes=(), y0=-0.14, y1=0.03, c=0.1, gap=0.05, top=None, low=None, proud=0.04):
    """Coursed stonework on a wall drawn in X/Z (its face at y = 0), round rectangular holes
    (x0, x1, z0, z1). `top(x)` / `low(x)` cut the courses off under / over a sloping line."""
    edges = sorted({z0, z1, *[v for h in holes for v in h[2:] if z0 < v < z1]})
    for a, b in zip(edges, edges[1:]):
        rows = cuts(rng, a, b, row, 0.14)
        for r0, r1 in zip(rows, rows[1:]):
            spans = [h[:2] for h in holes if h[2] < r1 - 0.01 and h[3] > r0 + 0.01]
            for u0, u1 in free(x0, x1, spans):
                xs = cuts(rng, u0, u1, ln * rng.uniform(0.85, 1.15), 0.32)
                for p, q in zip(xs, xs[1:]):
                    tl, tr = (min(r1, top(p)), min(r1, top(q))) if top else (r1, r1)
                    bl, br = (max(r0, low(p)), max(r0, low(q))) if low else (r0, r0)
                    if max(tl - bl, tr - br) < 0.45:
                        continue
                    pts = [(p + gap, bl + gap), (q - gap, br + gap), (q - gap, max(tr - gap, br + gap + 0.12)), (p + gap, max(tl - gap, bl + gap + 0.12))]
                    if top and min(tl - bl, tr - br) < 0.3:  # a triangle at the end of a slope
                        if tl > tr:
                            u = p + (q - p) * min(1.0, max(0.2, (tl - bl) / max(0.01, tl - top(q))))
                            pts = [(p + gap, bl + gap), (u - gap, bl + gap), (p + gap, tl - gap)]
                        else:
                            u = q - (q - p) * min(1.0, max(0.2, (tr - br) / max(0.01, tr - top(p))))
                            pts = [(u + gap, br + gap), (q - gap, br + gap), (q - gap, tr - gap)]
                        if tl - bl < 0.3 and tr - br < 0.3:
                            continue
                    if low and min(r1 - low(p), r1 - low(q)) < 0.3:  # and at the foot of one
                        lp, lq = low(p), low(q)
                        u = p + (q - p) * (r1 - gap - lp) / (lq - lp)
                        if lp > lq:
                            pts = [(max(u, p + gap), r1 - gap), (q - gap, max(r0, lq) + gap), (q - gap, r1 - gap)]
                        else:
                            pts = [(p + gap, r1 - gap), (p + gap, max(r0, lp) + gap), (min(u, q - gap), r1 - gap)]
                    block(pick(rng, pieces, weights), pts, y0, y1 + rng.uniform(0, proud), min(c, 0.12))


def strip(rng, pieces, weights, x0, x1, ln, profile, gap=0.04, wobble=0.25):
    """Coping stones or kerbs laid along X: each is `profile` [(y, z)] drawn out along x."""
    xs = cuts(rng, x0, x1, ln, wobble)
    for a, b in zip(xs, xs[1:]):
        pick(rng, pieces, weights).loft([[(x, y, z) for y, z in profile] for x in (a + gap, b - gap)])


def sloped(piece, a, b, profile, gap=0.03):
    """One coping stone from point a to point b (y, z) up or down a slope: profile [(x, dz)]."""
    (y0, z0), (y1, z1) = a, b
    d = Vector((y1 - y0, z1 - z0)).normalized() * gap
    piece.loft([[(x, y0 + d.x, z0 + d.y + dz) for x, dz in profile], [(x, y1 - d.x, z1 - d.y + dz) for x, dz in profile]])


def sq(cx, cy, h, z, hy=None):
    hy = h if hy is None else hy
    return [(cx - h, cy - hy, z), (cx + h, cy - hy, z), (cx + h, cy + hy, z), (cx - h, cy + hy, z)]


# a wave curl, 1 wide and about 1 tall, breaking to the right
CURL = [(0.0, 0.0), (0.18, 0.5), (0.52, 0.94), (0.92, 0.8), (0.98, 0.46), (0.76, 0.6), (0.58, 0.4), (0.7, 0.0)]


def curls(piece, x0, x1, z, h, y0, y1, n, flip=False):
    w = (x1 - x0) / n
    for i in range(n):
        slab(piece, [((x1 - (i + px * 0.96) * w) if flip else (x0 + (i + px * 0.96) * w), z + pz * h) for px, pz in CURL], y0, y1)


def anchor_relief(piece, m, y0=-0.05, y1=0.16, c=0.04):
    """An anchor about 2 wide and 2.6 tall drawn on a +Y face, centred on the origin; m places it."""
    parts = []
    parts.append(slab(piece, [(-0.15, -1.1), (0.15, -1.1), (0.15, 0.95), (-0.15, 0.95)], y0, y1, c))
    parts.append(slab(piece, [(-0.62, 0.5), (0.62, 0.5), (0.62, 0.76), (-0.62, 0.76)], y0, y1 + 0.04, c))
    ring = ngon(0.3, 8, 0, 1.16, TAU / 16)
    parts.append(sweep(piece, ring, [(-0.08, y0), (0.1, y0), (0.1, y1 - 0.02), (-0.08, y1 - 0.02)], closed=True))
    arms = [(-1.0, -0.25), (-0.86, -0.68), (-0.48, -1.04), (0, -1.16), (0.48, -1.04), (0.86, -0.68), (1.0, -0.25)]
    parts.append(sweep(piece, arms, [(-0.13, y0), (0.13, y0), (0.11, y1 - 0.03), (-0.11, y1 - 0.03)]))
    for s in (-1, 1):
        parts.append(slab(piece, [(s * 0.62, -0.36), (s * 1.28, -0.2), (s * 1.04, 0.16)], y0, y1 + 0.03, c))
    for vs in parts:
        bmesh.ops.transform(piece.bm, matrix=m, verts=vs)


# ------------------------------------------------------------------------------- planting


def bump(piece, at, r, h, rng, seg=7, sink=0.15):
    """A cushion of leaves or moss (about 28 triangles)."""
    f = [rng.uniform(0.8, 1.15) for _ in range(seg)]
    a0 = rng.uniform(0, TAU)
    rx, ry = r if isinstance(r, tuple) else (r, r)
    rings = [[(at[0] + math.cos(a0 + i / seg * TAU) * rx * k * f[i], at[1] + math.sin(a0 + i / seg * TAU) * ry * k * f[i], at[2] + z) for i in range(seg)] for k, z in ((1.0, -sink), (0.82, h * 0.62))]
    return piece.loft(rings, tip=(at[0], at[1], at[2] + h))


def shrub(piece, at, r, rng, squash=0.85):
    """A round clipped bush (20-80 triangles)."""
    v = piece.ball(r, at=(at[0], at[1], at[2] + r * squash * 0.75), squash=(1, 1, squash), subdiv=2 if r > 0.75 else 1, rot=(rng.uniform(0, 60), rng.uniform(0, 60), rng.uniform(0, 60)))
    piece.jitter(v, r * 0.07, rng)
    return v


def blade(piece, at, ang, lean, h, w):
    """A leaf or grass blade."""
    o = (math.cos(ang), math.sin(ang))
    s = (-o[1], o[0])
    rings = []
    for t in (0.0, 0.5):
        cx, cy, ww = at[0] + o[0] * lean * t * t, at[1] + o[1] * lean * t * t, w * (1 - t * 0.35)
        z = at[2] + h * t - (0.08 if t == 0 else 0)
        rings.append([(cx + s[0] * ww, cy + s[1] * ww, z), (cx - s[0] * ww, cy - s[1] * ww, z), (cx + o[0] * ww * 0.7, cy + o[1] * ww * 0.7, z)])
    return piece.loft(rings, tip=(at[0] + o[0] * lean, at[1] + o[1] * lean, at[2] + h))


def tuft(piece, at, rng, h=0.6, n=5, w=0.12, spread=0.3):
    a0 = rng.uniform(0, TAU)
    for i in range(n):
        blade(piece, at, a0 + i / n * TAU + rng.uniform(-0.3, 0.3), spread * rng.uniform(0.6, 1.2), h * rng.uniform(0.7, 1.1), w)


def blooms(piece, at, spread, rng, n=4, r=0.16, z=(0.2, 0.45)):
    """Round flower heads scattered over a spot, kept apart from each other."""
    done = []
    sx, sy = spread if isinstance(spread, tuple) else (spread, spread)
    for _ in range(n * 5):
        a, d = rng.uniform(0, TAU), math.sqrt(rng.random())
        x, y = math.cos(a) * d * sx, math.sin(a) * d * sy
        if any(math.hypot(x - p, y - q) < r * 1.7 for p, q in done):
            continue
        done.append((x, y))
        piece.ball(r * rng.uniform(0.85, 1.15), at=(at[0] + x, at[1] + y, at[2] + rng.uniform(*z)), squash=(1, 1, 0.8), subdiv=1, rot=(rng.uniform(0, 90), 0, rng.uniform(0, 90)))
        if len(done) >= n:
            break


def leafy(piece, m, length, width):
    """One ivy leaf hanging on a +Y face: a fat diamond; m puts its stalk at the origin."""
    v = piece.loft([[(0, -0.02, 0), (width / 2, 0.0, -length * 0.4), (0, 0.04, -length), (-width / 2, 0.0, -length * 0.4)]], tip=(0, 0.2, -length * 0.4))
    bmesh.ops.transform(piece.bm, matrix=m, verts=v)


def ivy(k, rng, x, z, w, drop, y=0.06, leaves=14, over=None):
    """Ivy spilling down a +Y wall face from (x, z): cushions that thin out downwards, and leaves."""
    n = max(3, int(drop / 0.9))
    for i in range(n):
        t = i / n
        ww = w * (1 - 0.75 * t) * rng.uniform(0.8, 1.1)
        px, pz = x + math.sin(i * 1.9 + x) * w * 0.22, z - drop * t - 0.4
        v = bump(k.leaf if i % 3 else k.leaf_d, (0, 0, 0), (ww * 0.5, rng.uniform(0.6, 0.85)), rng.uniform(0.2, 0.36), rng, seg=6, sink=0.12)
        bmesh.ops.transform((k.leaf if i % 3 else k.leaf_d).bm, matrix=Matrix.Translation((px, y + 0.03 * (i % 3), pz)) @ Matrix.Rotation(-math.pi / 2, 4, "X"), verts=v)
    for i in range(leaves):
        t = rng.random()
        px = x + rng.uniform(-0.5, 0.5) * w * (1.15 - 0.6 * t)
        leafy(rng.choice((k.leaf, k.leaf_l, k.leaf_d)), T(px, y + rng.uniform(0.1, 0.24), z - drop * t * 1.05, rot=(rng.uniform(-10, 5), rng.uniform(-40, 40), 0)), rng.uniform(0.5, 0.8), rng.uniform(0.4, 0.6))
    if over is not None:  # a cushion spilling over the top edge, back to y = over
        bump(k.leaf_d, (x, (y + over) / 2, z - 0.1), (w * 0.5, abs(y - over) / 2 + 0.2), 0.42, rng, seg=8)


# ------------------------------------------------------------------------------- small fittings


def lantern(iron, glow, at, s=1.0, spin=0.0, seg=6):
    """A lantern standing on `at`, about 1.75 s tall."""
    x, y, z = at
    lathe(iron, [(0.3 * s, 0), (0.46 * s, 0.1 * s), (0.46 * s, 0.2 * s), (0.3 * s, 0.28 * s)], at=at, seg=seg, spin=spin)
    lathe(glow, [(0.27 * s, 0.2 * s), (0.36 * s, 0.95 * s)], at=at, seg=seg, spin=spin)
    for i in range(seg // 2):
        a = spin + (2 * i + 0.0) / seg * TAU
        c, n = math.cos(a), math.sin(a)
        iron.tube([(x + c * 0.36 * s, y + n * 0.36 * s, z + 0.2 * s), (x + c * 0.45 * s, y + n * 0.45 * s, z + 1.0 * s)], [0.07 * s, 0.07 * s], sides=4)
    lathe(iron, [(0.44 * s, 0.92 * s), (0.62 * s, 0.98 * s), (0.34 * s, 1.28 * s), (0.14 * s, 1.4 * s), (0.2 * s, 1.5 * s)], at=at, seg=seg, spin=spin, tip=1.75 * s)


def urn(k, at, rng, s=1.0, flower="pink", seg=6):
    """A stone urn of flowers standing on `at`."""
    x, y, z = at
    lathe(k.stone, [(0.42 * s, -0.05), (0.42 * s, 0.14 * s), (0.2 * s, 0.28 * s), (0.56 * s, 0.75 * s), (0.6 * s, 1.0 * s), (0.72 * s, 1.1 * s), (0.72 * s, 1.22 * s)], at=at, seg=seg)
    bump(k.leaf, (x, y, z + 1.14 * s), 0.6 * s, 0.6 * s, rng, seg=7)
    for i in range(2):
        blade(k.leaf_l, (x, y, z + 1.2 * s), rng.uniform(0, TAU), 0.8 * s, 0.35 * s, 0.14 * s)
    blooms(getattr(k, flower), (x, y, z + 1.14 * s), 0.46 * s, rng, n=4, r=0.21 * s, z=(0.36 * s, 0.6 * s))


def newel(k, x, y, z0, top, wx=0.44, wy=0.63):
    """A stone pier centred on (x, y) from z0 up to `top` (the cap's top), wx and wy half its width
    along X and Y; its cap reaches 0.14 further out in X."""

    def at(dx, dy, z):
        return sq(x, y, wx + dx, z, wy + dy)

    cbox(k.dark, (2 * wx + 0.18, 2 * wy + 0.24, 0.62), at=(x, y, z0 + 0.25), c=0.08)
    k.stone.loft([at(0, 0, z0 + 0.3), at(0, 0, top - 0.3)])
    k.shade.loft([at(0.02, 0.02, top - 0.62), at(0.08, 0.12, top - 0.46), at(0.08, 0.12, top - 0.36), at(0.02, 0.02, top - 0.3)])
    k.stone.loft([at(0.02, 0.02, top - 0.32), at(0.14, 0.22, top - 0.22), at(0.14, 0.22, top - 0.08), at(0.02, 0.06, top)])
    mid = (z0 + 0.6 + top - 0.6) / 2
    for i in range(4):
        a = i * math.pi / 2
        d = (wy if i % 2 else wx) - 0.02
        lathe(k.shade, [(0.28 if i % 2 else 0.36, 0.0)], at=(x + math.cos(a) * d, y + math.sin(a) * d, mid), rot=(0, 90, math.degrees(a)), seg=4, tip=0.1 if i == 0 or i == 2 else 0.2)


# =============================================================================== the Harbour Steps


def _tread(rng, piece, x0, x1, back, nose, top, thick=0.3, round_=0.1):
    """One tread stone from x0 to x1: its top at `top`, a rounded nosing at `nose` (worn unevenly)."""
    w0, w1 = rng.uniform(0, 0.07), rng.uniform(0, 0.07)

    def ring(x, w):
        f = nose - w
        return [(x, back, top - thick), (x, f - 0.1, top - thick), (x, f, top - thick + 0.09), (x, f, top - round_ - w * 0.4), (x, f - round_ - w * 0.5, top), (x, back, top)]

    piece.loft([ring(x0, w0), ring(x1, w1)])


def gutter(k, f, z0, y0, line):
    """The stone gutter between a cheek (at +X) and the terrace beside it: sunk a little below the
    paving, and stepping down with the coping where the terrace's wall stands over the steps."""
    x0, x1 = FACE - 0.14, CHEEK + 0.02
    if f == 0:  # the first flight runs beside the retaining wall's end, then down on the terrace
        cbox(k.dark, (x1 - x0, 0.9, 10.1), at=((x0 + x1) / 2, z0 + 0.55, y0 - 5.2), c=0.04)
        cbox(k.stone, (x1 - x0 + 0.06, 0.96, 0.32), at=((x0 + x1) / 2 + 0.03, z0 + 0.55, y0 - 0.02), c=0.06)
        flats = [(z0 + 1.0, z0 + 16.0, y0 - 10)]
    else:
        steep = z0 + 2.55  # (from here on the paving would stand above the coping)
        flats = [(z0 - 0.02, steep, y0), (z0 + 8.15, z0 + 16.0, y0 - 10)]
        end = z0 + 8.1
        for i in range(3):
            a, b = steep + (end - steep) * i / 3 + 0.02, steep + (end - steep) * (i + 1) / 3 - 0.02
            prism(k.dark, [(a, y0 - 11), (b, y0 - 11), (b, line(b) - 0.3), (a, line(a) - 0.3)], x0, x1 + 0.1)
    for a, b, h in flats:
        k.mortar.box((x1 - x0 + 0.06, b - a - 0.06, 0.8), at=((x0 + x1) / 2 - 0.05, (a + b) / 2, h - 0.56))
        n = max(1, round((b - a) / 2.2))
        for i in range(n):
            p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            flag(k.dark, rect(x0, x1, p + 0.03, q - 0.03), h - 0.4, h - 0.08, 0.03)


def harbour_steps():
    """The three flights, the two landings, the cheeks with their sloping copings, newels, lanterns
    and urns. Hub coordinates."""
    rng = rng_for("HarbourSteps")
    k = Kit()
    k.new("core", "Risers", "Slate", (134, 125, 114))
    k.new("lamp_a", "LampsTop", "Neon", GLOW)
    k.new("lamp_b", "LampsMid", "Neon", GLOW, neon_light={"range": 18, "brightness": 0.9})
    k.new("lamp_c", "LampsLow", "Neon", GLOW, neon_light={"range": 18, "brightness": 0.9})
    # the stone edge at the head of the steps
    for a, b in zip(xs := [-6.96, -4.7, -2.35, 2.35, 4.7, 6.96], xs[1:]):
        p = k.dark if abs(a + b) < 0.1 else k.stone
        g = 0.04
        p.loft([[(x, 85.42, -0.6), (x, 86.3, -0.6), (x, 86.42, -0.5), (x, 86.42, 0.16), (x, 86.28, 0.28), (x, 85.5, 0.28), (x, 85.42, 0.22)] for x in (a + g, b - g)])
    for f, (z0, y0) in enumerate(FLIGHTS):
        # the risers: one stepped block
        lip = y0 - (0.15 if f else 0.3)
        pts = [(z0 - 1.0, lip), (z0 - (0.12 if f else -0.3), lip)]
        for i in range(1, 11):
            s0, s1, top = z0 + (i - 1) * RUN, z0 + i * RUN, y0 - i
            last = (f == 2 and i == 10)
            if i == 1:
                pts.append((pts[-1][0], top - 0.2))
            else:
                pts.append((s0 - 0.12, top - 0.2))
            if last:
                break
            if i < 10:
                pts.append((s1 - 0.12, top - 0.2))
            else:
                pts.append((s1 + 0.4, top - 0.2))
        bottom = y0 - 11.5
        pts += [(pts[-1][0], bottom), (z0 - 1.0, bottom)]
        k.core.poly_yz(pts, 2 * HALF + 0.1)
        for i in range(1, 11 if f < 2 else 10):
            s0, s1, top = z0 + (i - 1) * RUN, z0 + i * RUN, y0 - i
            riser = (z0 + (0.3 if f == 0 else -0.12)) if i == 1 else s0 - 0.12
            back, nose = riser - 0.12, s1 + 0.04 if i < 10 else s1 - 0.05
            g = 0.035
            for s in (-1, 1):
                xs = sorted([2.35, *[2.35 + (HALF - 2.35) * t for t in ((rng.uniform(0.38, 0.62),) if rng.random() < 0.6 else (rng.uniform(0.25, 0.38), rng.uniform(0.62, 0.75)))], HALF])
                for a, b in zip(xs, xs[1:]):
                    a, b = (a + g, b - g) if s > 0 else (-b + g, -a - g)
                    if i < 10:
                        _tread(rng, pick(rng, (k.stone, k.shade), (4, 1)), a, b, back, nose, top - rng.uniform(0, 0.015))
                    else:
                        flag(k.shade, [(a, back), (b, back), (b, nose), (a, nose)], top - 0.3, top, 0.05)
            if i < 10:
                _tread(rng, k.dark, -2.35 + g, 2.35 - g, back, nose, top + 0.015)
            else:
                flag(k.dark, rect(-2.35 + g, 2.35 - g, back, nose), top - 0.3, top + 0.01, 0.05)
            # the runner's risers: glazed tiles, waves and diamonds by turns
            hz = top + 0.62  # (the riser above this tread, between it and the next nosing)
            if i == 1 and f == 0:
                continue
            face = riser
            slab(k.tile, rect(-2.2, 2.2, top + 0.1, top + 0.64), face - 0.1, face + 0.05)
            if i % 2:
                curls(k.cream, -2.1, 2.1, top + 0.13, 0.44, face, face + 0.1, 4, flip=bool(i % 4 == 1))
            else:
                for d in range(5):
                    x = (d - 2) * 0.84
                    block(k.cream if d % 2 else k.brass, [(x - 0.26, top + 0.37), (x, top + 0.17), (x + 0.26, top + 0.37), (x, top + 0.57)], face, face + 0.1, 0.06)
    # the cheeks
    prof = [(6.88, -0.4), (6.88, -0.14), (6.98, 0.0), (FACE - 0.06, 0.0), (FACE + 0.04, -0.14), (FACE + 0.04, -0.4)]
    for f, (z0, y0) in enumerate(FLIGHTS):

        def line(s, z0=z0, y0=y0):
            return y0 + 1.85 - (s - z0) / RUN

        for side in (-1, 1):
            with k.put(MX(side)):
                prism(k.mortar, [(z0 + 0.15, y0 - 11), (z0 + 15.6, y0 - 11), (z0 + 15.6, line(z0 + 15.6) - 0.3), (z0 + 0.15, line(z0 + 0.15) - 0.3)], HALF + 0.07, FACE - 0.14)
                # the inner face: one row of big sloping stones over the steps
                ss = cuts(rng, z0 + 1.3, z0 + 14.7, 2.3, 0.18)
                for a, b in zip(ss, ss[1:]):
                    a, b = a + 0.04, b - 0.04
                    pts = [(a, line(a) - 3.3), (b, line(b) - 3.3), (b, line(b) - 0.3), (a, line(a) - 0.3)]
                    pick(rng, (k.dark, k.shade), (3, 1)).loft([[(HALF + 0.14, y, z) for y, z in pts], [(HALF - 0.0, y, z) for y, z in inset(pts, 0.07)]])
                # the outer face, where it shows above the terrace
                with k.put(T(FACE, 0, 0, rot=(0, 0, -90)) @ MX(-1)):
                    base = y0 - 10.1
                    hidden = [(z0 + 3.4, z0 + 7.9, base - 1, y0 + 2), (z0, z0 + 3.4, base - 1, y0 - 0.2)] if f else []
                    hidden += [(z0, z0 + 1.5, y0 + (-0.02 if f else 0.18), y0 + 3), (z0 + 14.53, z0 + 16, base - 1, y0)]  # the newels
                    courses(rng, (k.dark, k.shade), (3, 1), z0 + 0.1, z0 + 15.9, base, y0 + 1.6, row=1.7, ln=3.2, y0=-0.16, y1=-0.03, proud=0.03, top=lambda s: line(s) - 0.34, holes=hidden)
                ss = cuts(rng, z0 + 1.3, z0 + 14.7, 2.7, 0.12)
                for a, b in zip(ss, ss[1:]):
                    sloped(k.stone, (a, line(a)), (b, line(b)), prof)
                gutter(k, f, z0, y0, line)
                newel(k, NEWEL, z0 + 0.72, y0 + (0.2 if f == 0 else 0), y0 + 3.0)
                newel(k, NEWEL, z0 + 15.3, y0 - 10, y0 - 6.5)
                lantern(k.iron, (k.lamp_a, k.lamp_b, k.lamp_c)[f], (NEWEL, z0 + 0.72, y0 + 2.98), 0.92, spin=0.26)
                urn(k, (NEWEL, z0 + 15.3, y0 - 6.52), rng, 0.74, ("pink", "yellow")[(f + (side > 0)) % 2])
                # moss and little flowers where the cheeks meet the steps
                for i in rng.sample(range(2, 10), 2):
                    s, h = z0 + (i - 1) * RUN, y0 - i
                    bump(k.leaf, (6.72, s + 0.3, h), (0.34, 0.4), 0.26, rng, seg=6)
                    tuft(k.leaf_l, (6.5, s + 0.25, h), rng, h=0.5, n=3, w=0.09)
                    if rng.random() < 0.75:
                        blooms(rng.choice((k.yellow, k.pink)), (6.62, s + 0.36, h), (0.16, 0.3), rng, n=3, r=0.11, z=(0.26, 0.42))
    # the landings
    for n, (h, z0, z1) in enumerate(LANDINGS):
        k.mortar.box((16.3, 13.4, 1.2), at=(0, (z0 + z1) / 2 - 0.1, h - 0.7))
        cy = (z0 + z1) / 2
        # a dark border, flagstones, and a round of waves in the middle
        for y0, y1 in ((z0 + 0.0, z0 + 1.0), (z1 - 1.0, z1 - 0.0)):
            xs = cuts(rng, -8.18, 8.18, 2.7, 0.15)
            for a, b in zip(xs, xs[1:]):
                flag(k.dark, rect(a + 0.05, b - 0.05, y0 + 0.05, y1 - 0.05), h - 0.2, h, 0.06)
        for s in (-1, 1):
            ys = cuts(rng, z0 + 1.0, z1 - 1.0, 2.4, 0.15)
            for a, b in zip(ys, ys[1:]):
                x0, x1 = sorted((s * 7.2, s * 8.18))
                flag(k.dark, rect(x0 + 0.05, x1 - 0.05, a + 0.05, b - 0.05), h - 0.2, h, 0.06)
        R = 4.3
        q = 4.6
        pave(rng, (k.stone, k.shade), (3, 2), -7.2, 7.2, z0 + 1.0, z1 - 1.0, h, row=1.8, ln=2.4, holes=[(-q, q, cy - q, cy + q)], dip=0.012)
        for a in range(4):  # the corners round the medallion
            t = [a * math.pi / 2 + math.pi / 2 * j / 4 for j in range(5)]
            c0 = a * math.pi / 2 + math.pi / 4
            pts = [(math.cos(v) * (R + 0.08), cy + math.sin(v) * (R + 0.08)) for v in t]
            corner = (math.copysign(q - 0.07, math.cos(c0)), cy + math.copysign(q - 0.07, math.sin(c0)))
            e0 = (math.cos(t[0]) * (q - 0.07), cy + math.sin(t[0]) * (q - 0.07))
            e1 = (math.cos(t[-1]) * (q - 0.07), cy + math.sin(t[-1]) * (q - 0.07))
            # two stones each, so the outline stays simple
            mid = pts[2]
            flag(k.shade, [e0, corner, mid, pts[1], pts[0]], h - 0.2, h - 0.004, 0.04)
            g = Vector((corner[0] - mid[0], corner[1] - mid[1])).normalized()
            off = Vector((-g.y, g.x)) * 0.08
            flag(k.shade, [(mid[0] + off.x, mid[1] + off.y), (corner[0] + off.x, corner[1] + off.y), e1, pts[4], pts[3]], h - 0.2, h - 0.004, 0.04)
        ring_stones([k.stone, k.dark], 0, cy, 3.3, R, 20, h + 0.01, spin=0.0, sub=2)
        plate(k.tile, ngon(3.28, 20, 0, cy), h - 0.3, h - 0.015)
        for i in range(9):  # a ring of breaking waves
            a0, w = i / 9 * TAU, TAU / 9
            pts = [(math.cos(a0 + px * w * 0.95) * (1.95 + pz * 1.12), cy + math.sin(a0 + px * w * 0.95) * (1.95 + pz * 1.12)) for px, pz in CURL]
            plate(k.cream, pts, h - 0.2, h + 0.02)
        ring_stones(k.stone, 0, cy, 1.55, 1.98, 12, h + 0.025, gap=0.03, c=0.03)
        if n == 0:  # a compass star
            for j, (r, p) in enumerate(((1.1, k.dark), (1.5, k.brass))):
                for i in range(4):
                    a = i * math.pi / 2 + (math.pi / 4 if j == 0 else 0)
                    sdir, perp = Vector((math.cos(a), math.sin(a))), Vector((-math.sin(a), math.cos(a)))
                    pts = [(0.05 * sdir.x, cy + 0.05 * sdir.y), tuple(Vector((0, cy)) + sdir * 0.32 + perp * 0.28), tuple(Vector((0, cy)) + sdir * r), tuple(Vector((0, cy)) + sdir * 0.32 - perp * 0.28)]
                    plate(p, pts, h - 0.2, h + (0.012 if j == 0 else 0.03))
        else:  # an anchor
            v = []
            for pts in ([(-0.14, -0.9), (0.14, -0.9), (0.14, 0.85), (-0.14, 0.85)],):
                v += plate(k.brass, [(x, cy + y) for x, y in pts], h - 0.2, h + 0.03)
            plate(k.brass, [(x, cy + y) for x, y in [(-0.55, 0.38), (0.55, 0.38), (0.55, 0.6), (-0.55, 0.6)]], h - 0.2, h + 0.034)
            arms = [(-1.1, -0.2), (-0.8, -0.75), (0, -1.12), (0.8, -0.75), (1.1, -0.2), (0.72, -0.45), (0.5, -0.62), (0, -0.8), (-0.5, -0.62), (-0.72, -0.45)]
            plate(k.brass, [(x, cy + y) for x, y in arms], h - 0.2, h + 0.026)
            ring_stones(k.brass, 0, cy + 1.08, 0.12, 0.3, 6, h + 0.03, gap=0.0, c=0.02)
        for sx, sy in ((-1, 0), (1, 1), (-1, 1), (1, 0)):  # moss in the corners
            y = (z0 + 0.55) if sy == 0 else (z1 - 0.4)
            bump(k.leaf_d, (sx * 6.8, y, h), (0.5, 0.36), 0.24, rng)
            tuft(k.leaf_l, (sx * 6.5, y, h), rng, h=0.55, n=4)
    return k.hub()


# =============================================================================== shared props


def barrel(k, at, r=0.85, h=2.2, wood=None, seg=9, rot=(0, 0, 0), lid=True):
    """A barrel standing on `at`: staves, three hoops and a sunk lid."""
    wood = wood or k.honey
    m = Matrix.Translation(at) @ T(rot=rot)
    v = lathe(wood, [(r * 0.8, 0.0), (r * 0.94, h * 0.22), (r, h * 0.5), (r * 0.94, h * 0.78), (r * 0.8, h), (r * 0.7, h), (r * 0.7, h - 0.14)], seg=seg)
    bmesh.ops.transform(wood.bm, matrix=m, verts=v)
    for z0, z1, q0, q1 in ((0.1, 0.2, 0.87, 0.92), (0.8, 0.9, 0.92, 0.87)):
        v = lathe(k.iron, [(r * q0 + 0.05, h * z0), (r * q1 + 0.05, h * z1)], seg=seg)
        bmesh.ops.transform(k.iron.bm, matrix=m, verts=v)


def crate(k, at, s=2.0, rot=(0, 0, 0), wood=None, frame=None, h=None):
    """A plank crate with a frame, standing on `at`."""
    wood, frame = wood or k.honey, frame or k.oak
    h = h or s
    with k.put(Matrix.Translation(at) @ T(rot=rot)):
        wood.box((s - 0.2, s - 0.2, h - 0.12), at=(0, 0, h / 2))
        w = 0.2
        for sx in (-1, 1):
            for sy in (-1, 1):
                frame.box((w * 1.5, w * 1.5, h), at=(sx * (s / 2 - w * 0.75), sy * (s / 2 - w * 0.75), h / 2))
        for z in (w * 0.6 + 0.02, h - w * 0.6 - 0.02):
            for sg in (-1, 1):
                frame.box((s - 0.4, w * 0.9, w * 1.3), at=(0, sg * (s / 2 - w * 0.6), z))
                frame.box((w * 0.9, s - 0.4, w * 1.3), at=(sg * (s / 2 - w * 0.6), 0, z))
        ln = math.hypot(s - 0.6, h - 0.6)
        a = math.degrees(math.atan2(h - 0.6, s - 0.6))
        for sg in (-1, 1):
            frame.box((ln, 0.14, 0.22), at=(0, sg * (s / 2 - 0.13), h / 2), rot=(0, sg * a, 0))


def sack(piece, at, rng, s=1.0, rot=0.0, tie=None):
    """A full sack slumped on `at`, about 1.2 s wide and 1.5 s tall."""
    m = T(*at, rot=(rng.uniform(-6, 6), rng.uniform(-6, 6), rot), s=s)
    v = lathe(piece, [(0.5, 0.0), (0.68, 0.18), (0.66, 0.62), (0.48, 1.04), (0.22, 1.22), (0.3, 1.44)], seg=7, squash=(1.0, 0.78))
    piece.jitter(v, 0.05, rng)
    bmesh.ops.transform(piece.bm, matrix=m, verts=v)
    if tie is not None:
        v = lathe(tie, [(0.27, 1.14), (0.27, 1.28)], seg=6, squash=(1.0, 0.8))
        bmesh.ops.transform(tie.bm, matrix=m, verts=v)


def pot(k, at, rng, s=1.0, flower=None, tall=False):
    """A terracotta pot with something growing in it."""
    x, y, z = at
    lathe(k.pot, [(0.34 * s, 0), (0.5 * s, 0.7 * s), (0.6 * s, 0.7 * s), (0.6 * s, 0.92 * s)], at=at, seg=6)
    if tall:
        k.leaf_d.cyl(0.5 * s, 0.05, 1.9 * s, at=(x, y, z + 0.85 * s), segments=6)
    else:
        bump(k.leaf, (x, y, z + 0.9 * s), 0.5 * s, 0.6 * s, rng, seg=6, sink=0.0)
    if flower:
        blooms(getattr(k, flower), (x, y, z + 0.84 * s), 0.42 * s, rng, n=4, r=0.17 * s, z=(0.36 * s, 0.6 * s))


def coil(piece, at, r=0.8, turns=3, t=0.13, seg=10, grow=0.0):
    """A coil of rope lying on `at`."""
    for i in range(turns):
        torus(piece, r - i * grow, t, at=(at[0] + 0.04 * (i % 2), at[1] - 0.03 * (i % 2), at[2] + t * 0.8 + i * t * 1.55), seg=seg, sides=4)


def bracket_lantern(k, glow, x, z, y=0.0, s=0.9, reach=1.0):
    """A lantern hanging off a +Y wall face on a curled iron bracket; its bracket is at height z."""
    k.iron.box((0.36, 0.14, 0.9), at=(x, y + 0.05, z - 0.1))
    k.iron.tube([(x, y, z), (x, y + reach * 0.6, z + 0.22), (x, y + reach, z + 0.12)], [0.09, 0.09, 0.08], sides=4)
    k.iron.tube([(x, y, z - 0.45), (x, y + reach * 0.5, z - 0.1), (x, y + reach * 0.75, z + 0.14)], [0.07, 0.07, 0.06], sides=4)
    k.iron.box((0.1, 0.1, 0.5), at=(x, y + reach, z - 0.1))
    lantern(k.iron, glow, (x, y + reach, z - 0.3 - 1.75 * s), s)


# =============================================================================== the terraces


def terrain(s):
    """Hub.luau's terrainHeight: the hillside beside the terraces."""
    return -30 * max(0.0, min(1.0, (s - 80) / 84))


def wall_top(s):
    return max(terrain(s), -10 if s < 124 else -20 if s < 154 else -30) + 1.4


def arch_pts(w, z0, spring, n=7):
    return [(-w, z0)] + [(-math.cos(math.pi * i / n) * w, spring + math.sin(math.pi * i / n) * w) for i in range(n + 1)] + [(w, z0)]


def blind_arch(k, rng, x, z0, w, spring, kind, stone=None):
    """An arch on a +Y wall face: jambs, voussoirs and a keystone round what fills it."""
    stone = stone or k.stone
    n = 7
    for s in (-1, 1):  # jambs, long and short stones by turns
        hs = [z0, z0 + (spring - z0) * 0.4, z0 + (spring - z0) * 0.66, spring]
        for i, (a, b) in enumerate(zip(hs, hs[1:])):
            o = 0.95 if i % 2 == 0 else 0.66
            xs = sorted((x + s * w, x + s * (w + o)))
            block(stone if i % 2 == 0 else k.shade, rect(xs[0], xs[1], a + 0.04, b - 0.04), -0.2, 0.3, 0.08)
    for i in range(n):
        a0, a1 = math.pi * (i / n) + 0.02, math.pi * ((i + 1) / n) - 0.02
        key = i == n // 2
        r1 = w + (0.95 if key else 0.7)
        pts = [(x - math.cos(a) * r, spring + math.sin(a) * r) for a, r in ((a0, w - (0.1 if key else 0)), (a0, r1), (a1, r1), (a1, w - (0.1 if key else 0)))]
        block(stone if i % 2 == 0 or key else k.shade, pts, -0.2, 0.46 if key else 0.3, 0.08)
    slab(stone, rect(x - w - 0.35, x + w + 0.35, z0 - 0.34, z0 + 0.02), -0.2, 0.5)
    for s in (-1, 1):  # the corners over the arch
        slab(k.shade, [(x + s * (w + 0.3), spring + w + 0.45), (x + s * (w + 0.3), spring + w * 0.7), (x + s * w * 0.96, spring + w * 0.93), (x + s * w * 0.56, spring + w + 0.45)], -0.14, 0.05)
    inner = [(x + px, pz) for px, pz in arch_pts(w + 0.06, z0 - 0.06, spring, 6)]
    if kind in ("bars", "door", "niche"):
        slab(k.hole, inner, -0.3, -0.02)
    if kind == "bars":
        for i in range(3):
            px = x + (i - 1) * w * 0.56
            top = spring + math.sqrt(max(0.0, w * w - (px - x) ** 2))
            k.iron.box((0.16, 0.16, top - z0 + 0.1), at=(px, 0.12, (top + z0) / 2))
        for z in (z0 + (spring - z0) * 0.45, spring):
            k.iron.box((2 * w + 0.1, 0.12, 0.2), at=(x, 0.1, z))
        tuft(k.leaf, (x + w * 0.6, 0.34, z0), rng, h=0.7, n=4, w=0.12)
    elif kind == "door":
        xs = cuts(rng, x - w + 0.04, x + w - 0.04, 0.72, 0.1)
        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2 - x
            top = spring + math.sqrt(max(0.0, w * w - mid * mid)) - 0.08
            slab(k.oak, rect(a + 0.03, b - 0.03, z0, top), -0.1, 0.12 + rng.uniform(0, 0.03))
        for z in (z0 + 0.8, spring - 0.2):
            slab(k.iron, [(x - w + 0.16, z - 0.16), (x + w * 0.7, z - 0.1), (x + w * 0.85, z), (x + w * 0.7, z + 0.1), (x - w + 0.16, z + 0.16)], 0.05, 0.22)
        torus(k.brass, 0.22, 0.06, at=(x + w * 0.55, 0.24, z0 + (spring - z0) * 0.6), rot=(90, 0, 0), seg=8, sides=4)
    elif kind == "brick":
        slab(k.mortar, inner, -0.3, -0.03)
        rows = cuts(rng, z0, spring + w, 0.62, 0.05)
        for j, (a, b) in enumerate(zip(rows, rows[1:])):
            mid = (a + b) / 2
            hw = w if mid < spring else math.sqrt(max(0.0, w * w - (mid + 0.2 - spring) ** 2))
            xs = cuts(rng, x - hw, x + hw, 1.15, 0.1)
            for p, q in zip(xs, xs[1:]):
                if rng.random() > 0.14:
                    k.brick.loft([[(p + 0.04, -0.2, a + 0.04), (q - 0.04, -0.2, a + 0.04), (q - 0.04, -0.2, b - 0.04), (p + 0.04, -0.2, b - 0.04)], [(p + 0.08, 0.06, a + 0.08), (q - 0.08, 0.06, a + 0.08), (q - 0.08, 0.06, b - 0.08), (p + 0.08, 0.06, b - 0.08)]])
    elif kind == "niche":
        lathe(k.pot, [(0.5, 0), (0.95, 0.5), (1.05, 1.1), (0.7, 1.7), (0.5, 1.95), (0.72, 2.1), (0.72, 2.3)], at=(x, 0.35, z0), seg=8, squash=(1, 0.5))
        bump(k.leaf_l, (x, 0.4, z0 + 2.2), (0.9, 0.5), 0.9, rng)
        blooms(k.pink, (x, 0.5, z0 + 2.3), (0.7, 0.35), rng, n=5, r=0.2, z=(0.5, 0.9))
    elif kind == "spout":
        slab(k.mortar, inner, -0.3, -0.03)
        block(k.shade, [(x + px * 0.96, pz if pz <= spring else spring + (pz - spring) * 0.96) for px, pz in arch_pts(w - 0.05, z0 + 0.04, spring, 6)], -0.2, 0.04, 0.12)
        # a fish's head with a pipe in its mouth, weed where it drips, a basin below
        zf = spring + 0.1
        k.stone.loft([[(x + px, 0.0, zf + pz) for px, pz in ngon(0.85, 8, 0, 0, 0.4, sz=0.9)], [(x + px, 0.45, zf + pz) for px, pz in ngon(0.72, 8, 0, -0.02, 0.4, sz=0.9)], [(x + px, 0.85, zf + pz) for px, pz in ngon(0.42, 8, 0, -0.1, 0.4, sz=0.8)]])
        for s in (-1, 1):
            k.dark.ball(0.17, at=(x + s * 0.5, 0.52, zf + 0.28), subdiv=1)
            block(k.stone, [(x + s * 0.7, zf + 0.35), (x + s * 1.4, zf + 0.75), (x + s * 1.2, zf), (x + s * 1.4, zf - 0.6), (x + s * 0.7, zf - 0.35)], -0.05, 0.22, 0.06)
        block(k.stone, [(x - 0.3, zf + 0.6), (x, zf + 1.25), (x + 0.3, zf + 0.6)], -0.05, 0.3, 0.05)
        lathe(k.hole, [(0.26, 0.6), (0.26, 0.9)], at=(x, 0, zf - 0.1), rot=(-90, 0, 0), seg=7)
        lathe(k.iron, [(0.2, 0.7), (0.2, 1.25)], at=(x, 0, zf - 0.1), rot=(-90, 0, 0), seg=6)
        ribbon(k.weed, [(x, 0.1, zf - 0.5), (x + 0.1, 0.16, zf - 1.3), (x - 0.05, 0.12, zf - 2.2)], [0.3, 0.36, 0.2], (1, 0, 0), 0.06)
        lathe(k.stone, [(0.9, 0.0), (1.3, 0.5), (1.42, 1.0), (1.42, 1.2), (1.1, 1.1)], at=(x, 0.1, z0 - 0.9), seg=8, squash=(1, 0.72))
        bump(k.leaf_l, (x, 0.15, z0 + 0.1), (1.0, 0.6), 0.4, rng, seg=7)


def buttress(k, x, z0, z1, w=0.85, d0=0.95, d1=0.55, step=0.42):
    """A two-stage buttress on a +Y wall face."""
    zm = z0 + (z1 - z0) * step
    cbox(k.dark, (2 * w + 0.44, d0 + 0.5, 1.0), at=(x, d0 / 2 - 0.05, z0 + 0.3), c=0.12)
    prism(k.shade, [(-0.2, z0 + 0.2), (d0, z0 + 0.2), (d0, zm), (d1, zm + 0.5), (d1, z1 - 0.9), (-0.06, z1), (-0.2, z1)], x - w, x + w)
    for a, b in (((d0 + 0.1, zm - 0.06), (d1 - 0.04, zm + 0.6)), ((d1 + 0.1, z1 - 0.98), (-0.06, z1 + 0.08))):
        n = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        q = Vector((n.y, -n.x)) * 0.16
        if q.y < 0:
            q = -q
        prism(k.stone, [a, b, (b[0] + q.x, b[1] + q.y), (a[0] + q.x, a[1] + q.y)], x - w - 0.12, x + w + 0.12)
    for z in (z0 + (zm - z0) * 0.5,):
        prism(k.stone, [(d0 - 0.3, z - 0.28), (d0 + 0.09, z - 0.22), (d0 + 0.09, z + 0.22), (d0 - 0.3, z + 0.28)], x - w - 0.08, x + w + 0.08)


def retaining(k, rng, x0, x1, z0, z1, posts, bays, hw=2.1):
    """A retaining wall on the local X/Z plane, facing +Y: a base course, coursed stone, a string
    course, buttresses at `posts`, and bays [(x, kind)]."""
    H = z1 - z0
    k.mortar.box((x1 - x0, 0.9, H + 0.24), at=((x0 + x1) / 2, -0.53, (z0 + z1) / 2 - 0.28))
    xs = cuts(rng, x0, x1, 3.0, 0.2)
    for a, b in zip(xs, xs[1:]):
        block(k.dark, rect(a + 0.04, b - 0.04, z0 - 0.3, z0 + 0.86), -0.2, 0.24, 0.1)
    spring = z0 + H * 0.4
    holes = [(x - hw - 0.8, x + hw + 0.8, z0 + 0.8, spring + 0.02) for x, kind in bays if kind]
    holes += [(x - hw - 0.35, x + hw + 0.35, spring, spring + hw + 0.5) for x, kind in bays if kind]
    courses(rng, (k.shade, k.stone, k.dark), (6, 2, 1), x0 + 0.02, x1 - 0.02, z0 + 0.9, z1 - 0.95, row=1.95, ln=3.7, holes=holes)
    strip(rng, (k.stone,), (1,), x0, x1, 4.2, [(-0.2, z1 - 0.92), (0.14, z1 - 0.88), (0.3, z1 - 0.72), (0.3, z1 - 0.56), (-0.2, z1 - 0.5)])
    for x, kind in bays:
        if kind:
            blind_arch(k, rng, x, z0 + 1.2, hw, spring, kind)
    for x in posts:
        buttress(k, x, z0, z1 - 1.0)


def parapet(k, rng, x0, x1, z, posts, tops):
    """A low solid parapet 2 tall on the edge (its outer face at y = 0, 1 thick)."""
    strip(rng, (k.stone,), (1,), x0, x1, 4.5, [(-1.06, z - 0.2), (0.1, z - 0.2), (0.1, z + 0.28), (0.02, z + 0.36), (-0.98, z + 0.36), (-1.06, z + 0.28)])
    k.mortar.box((x1 - x0 - 0.3, 0.66, 1.5), at=((x0 + x1) / 2, -0.48, z + 0.95))
    for face in (0, 1):
        with k.put(T(0, -0.96, 0) @ T(s=(1, -1, 1)) if face else T()):
            spans = [(p - 0.62, p + 0.62) for p in posts]
            for a, b in free(x0 + 0.02, x1 - 0.02, spans):
                xs = cuts(rng, a, b, 3.6 if face else 2.6, 0.2)
                for p, q in zip(xs, xs[1:]):
                    block(pick(rng, (k.shade, k.stone), (4, 1)), rect(p + 0.05, q - 0.05, z + 0.4, z + 1.58), -0.3, -0.06, 0.1, solid=True)
    strip(rng, (k.stone,), (1,), x0, x1, 3.4, [(-1.1, z + 1.62), (0.14, z + 1.62), (0.14, z + 1.84), (0.0, z + 2.0), (-0.96, z + 2.0), (-1.1, z + 1.84)])
    for p, top in zip(posts, tops):
        with k.put(T(p, -0.48, z)):
            k.stone.loft([sq(0, 0, 0.64, 0.0), sq(0, 0, 0.64, 2.1)])
            k.stone.loft([sq(0, 0, 0.66, 2.02), sq(0, 0, 0.84, 2.14), sq(0, 0, 0.84, 2.3), sq(0, 0, 0.5, 2.46)])
            for y in (-1, 1):
                lathe(k.shade, [(0.4, 0.0)], at=(0, y * 0.62, 1.0), rot=(-90 * y, 0, 0), seg=4, tip=0.18)
            if top == "ball":
                lathe(k.stone, [(0.2, 2.4), (0.46, 2.62), (0.5, 2.9), (0.32, 3.2)], seg=7, tip=3.34)
            elif top == "pot":
                pot(k, (0, 0, 2.42), rng, 1.0, "pink")
            elif top == "urn":
                urn(k, (0, 0, 2.42), rng, 0.8, "yellow")


def veg_bed(k, rng, w, d, rows):
    """A boarded vegetable bed, w x d, on z = 0: rows of "cabbage", "carrot", "tomato", "flower"."""
    for s in (-1, 1):
        cbox(k.planks, (w, 0.22, 0.62), at=(0, s * (d / 2 - 0.1), 0.22), c=0.05, rot=(0, 0, rng.uniform(-0.8, 0.8)))
        cbox(k.planks, (0.22, d - 0.36, 0.56), at=(s * (w / 2 - 0.1), 0, 0.2), c=0.05)
        for t in (-1, 1):
            k.post.box((0.3, 0.3, 0.9), at=(s * (w / 2 - 0.1), t * (d / 2 - 0.1), 0.3))
    k.soil.box((w - 0.24, d - 0.24, 0.5), at=(0, 0, 0.2))
    n = len(rows)
    for i, kind in enumerate(rows):
        y = -d / 2 + d * (i + 0.5) / n
        if kind == "cabbage":
            m = max(2, int((w - 0.5) / 1.3))
            for j in range(m):
                x = -w / 2 + w * (j + 0.5) / m
                bump(k.leaf_l, (x, y, 0.45), 0.48, 0.3, rng, seg=6)
                k.leaf_l.ball(0.27, at=(x, y, 0.72), subdiv=1, squash=(1, 1, 0.85))
        elif kind == "carrot":
            m = max(3, int((w - 0.4) / 0.95))
            for j in range(m):
                x = -w / 2 + w * (j + 0.5) / m
                k.orange.cyl(0.14, 0.18, 0.24, at=(x, y, 0.36), segments=5)
                tuft(k.leaf, (x, y, 0.55), rng, h=0.62, n=3, w=0.12, spread=0.28)
        elif kind == "tomato":
            m = max(2, int((w - 0.5) / 1.3))
            for j in range(m):
                x = -w / 2 + w * (j + 0.5) / m
                k.post.box((0.12, 0.12, 2.2), at=(x, y, 1.2), rot=(0, rng.uniform(-5, 5), 0))
                for z, r in ((0.75, 0.46), (1.35, 0.4), (1.9, 0.28)):
                    bump(k.leaf, (x, y, z), r, 0.34, rng, seg=5)
                blooms(k.rosso, (x, y, 0.8), 0.46, rng, n=4, r=0.14, z=(0.1, 1.0))
        else:
            m = max(2, int((w - 0.4) / 1.25))
            for j in range(m):
                x = -w / 2 + w * (j + 0.5) / m
                bump(k.leaf, (x, y, 0.45), (0.46, 0.4), 0.4, rng, seg=6)
                blooms(getattr(k, kind), (x, y, 0.6), (0.34, 0.26), rng, n=2, r=0.19, z=(0.16, 0.36))


def shed(k, rng):
    """A garden shed 4.8 wide, 4 deep, 6.4 tall, its door on +Y."""
    w, d, h = 2.3, 1.9, 4.0
    k.planks_b.box((2 * w - 0.1, 2 * d - 0.1, h), at=(0, 0, h / 2 - 0.2))
    ridge = 6.0
    for s in (-1, 1):
        # boards, some longer than others, gable to the front and back
        xs = cuts(rng, -w, w, 0.72, 0.12)
        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2
            top = h + (ridge - h) * (1 - abs(mid) / (w + 0.5)) - 0.25
            if s > 0 and abs(mid) < 0.85:
                slab(k.planks, rect(a + 0.03, b - 0.03, 3.5, top), d - 0.2, d + 0.08)
                continue
            y0, y1 = sorted((s * (d - 0.2), s * (d + 0.06 + rng.uniform(0, 0.05))))
            slab(k.planks, rect(a + 0.03, b - 0.03, 0.06 + rng.uniform(0, 0.12), top), y0, y1)
        ys = cuts(rng, -d - 0.05, d + 0.05, 0.8, 0.12)
        for a, b in zip(ys, ys[1:]):
            k.planks.box((0.2, b - a - 0.06, h - 0.1), at=(s * w, (a + b) / 2, h / 2 + 0.05))
        # the roof: three courses of boards lapping each other
        ang = math.degrees(math.atan2(ridge - h + 0.2, w + 0.4))
        run = math.hypot(w + 0.55, ridge - h + 0.3)
        for i in range(3):
            t = (i + 0.5) / 3
            cbox(k.terra if i % 2 == 0 else k.terra, (run / 3 + 0.22, 2 * d + 0.9, 0.18), at=(s * (w + 0.5) * (1 - t), 0, h - 0.16 + (ridge - h + 0.3) * t + 0.1), rot=(0, s * (ang - 5), 0), c=0.05)
    k.oak.box((0.4, 2 * d + 1.0, 0.36), at=(0, 0, ridge + 0.24))
    # the door, its frame, a heart cut in it, a latch
    for s in (-1, 1):
        k.oak.box((0.26, 0.3, 3.5), at=(s * 1.0, d + 0.04, 1.75))
    k.oak.box((2.4, 0.34, 0.3), at=(0, d + 0.05, 3.5))
    for i in range(3):
        slab(k.honey, rect(-0.84 + i * 0.57, -0.3 + i * 0.57, 0.1, 3.32), d - 0.1, d + 0.1, 0.03)
    for z in (0.8, 2.6):
        k.iron.box((1.3, 0.08, 0.2), at=(-0.2, d + 0.13, z))
    slab(k.hole, [(0, 1.75), (0.3, 2.06), (0.22, 2.26), (0, 2.12), (-0.22, 2.26), (-0.3, 2.06)], d, d + 0.13)
    k.iron.box((0.12, 0.2, 0.36), at=(0.62, d + 0.14, 1.7))
    # a spade and a rake leaning on it
    for x, top in ((1.5, 3.4), (1.95, 3.1)):
        k.post.tube([(x, d + 0.85, 0.5), (x - 0.1, d + 0.2, top)], [0.08, 0.08], sides=5)
    slab(k.iron, [(1.28, 0.0), (1.72, 0.0), (1.74, 0.7), (1.26, 0.7)], d + 0.78, d + 0.92)
    k.iron.box((0.9, 0.12, 0.12), at=(1.95, d + 0.86, 0.5))


def scarecrow(k, rng):
    """A scarecrow about 4.4 tall on z = 0."""
    k.post.box((0.2, 0.2, 4.0), at=(0, 0, 2.0))
    k.post.box((3.0, 0.18, 0.18), at=(0, 0, 2.9), rot=(0, 4, 0))
    k.red.loft([[(-0.75, -0.3, 1.5), (0.75, -0.3, 1.5), (0.75, 0.3, 1.5), (-0.75, 0.3, 1.5)], [(-0.6, -0.26, 3.1), (0.6, -0.26, 3.1), (0.6, 0.26, 3.1), (-0.6, 0.26, 3.1)]])
    for s in (-1, 1):
        k.red.tube([(s * 0.4, 0, 2.9), (s * 1.2, 0, 2.86)], [0.28, 0.32], sides=5)
        tuft(k.straw, (s * 1.36, 0, 2.6), rng, h=0.5, n=3, w=0.1, spread=0.2)
    k.canvas.ball(0.5, at=(0, 0, 3.6), subdiv=2)
    lathe(k.straw, [(0.95, 3.8), (0.95, 3.9), (0.5, 3.98), (0.42, 4.5)], seg=8)
    for s in (-1, 1):
        k.hole.ball(0.09, at=(s * 0.18, 0.46, 3.66), subdiv=1)


def _terrace(east):
    rng = rng_for("HarbourTerrace", 1 if east else 2)
    k = Kit(rosso="red", straw="rope", brick="pot", orange="pot", canvas="rope", brass="iron", planks_b="oak", post="oak", honey="planks", terra="pot", weed="leaf_d", flag_a="stone", flag_c="dark")
    k.new("lamp_a", "LampsUpper", "Neon", GLOW, neon_light={"range": 16, "brightness": 0.9})
    k.new("lamp_b", "LampsLower", "Neon", GLOW, neon_light={"range": 16, "brightness": 0.9})
    WALLX = 43.0
    posts = [17.3, 25.9, 34.5]
    for z0, z1, y in PLATFORMS:
        s0 = z0 + (1.0 if z0 == EDGE else 0.0)
        # paving over its bed, a border along the steps, a kerb, the garden's grass
        k.mortar.box((GARDEN - CHEEK - 0.12, z1 - s0 - 0.2, 0.9), at=((GARDEN + CHEEK + 0.12) / 2, (s0 + z1) / 2 - 0.1, y - 0.57))
        ss = cuts(rng, s0 + 0.2, z1 - 0.02, 2.6, 0.15)
        for a, b in zip(ss, ss[1:]):
            flag(k.dark, rect(CHEEK + 0.06, 9.0, a + 0.05, b - 0.05), y - 0.2, y, 0.06)
        hz = {-10: 109, -20: 139}[y]
        pave(rng, (k.flag_a, k.flag_b, k.flag_c), (6, 4, 1), 9.05, GARDEN - 0.05, s0 + 0.2, z1 - 1.02, y, row=2.1, ln=3.2, holes=[(10.2, 30.8, hz - 10.3, hz + 10.3)])
        ss = cuts(rng, s0 + 0.3, z1 - 1.05, 2.4, 0.2)
        for a, b in zip(ss, ss[1:]):
            flag(k.shade, rect(GARDEN, GARDEN + 0.62, a + 0.04, b - 0.04), y - 0.4, y + 0.08, 0.06)
        k.grass.box((WALLX + 0.4 - GARDEN - 0.55, z1 - s0 - 0.3, 1.0), at=((WALLX + 0.4 + GARDEN + 0.55) / 2, (s0 + z1) / 2 - 0.1, y + 0.05 - 0.5))
        # where the platform stands over the steps
        c0 = {-10: 116, -20: 146}[y]

        def line(s, c0=c0, y=y):
            return y + 1.85 - (s - c0) / RUN - 0.5

        k.mortar.box((1.0, z1 - c0 - 1.2, 10.0), at=(CHEEK + 0.66, (z1 + c0) / 2 - 0.4, y - 5.2))
        with k.put(T(CHEEK, 0, 0, rot=(0, 0, 90))):
            courses(rng, (k.shade, k.dark), (3, 1), c0 + 0.1, z1 - 1.5, y - 8, y - 0.26, row=1.5, ln=2.4, low=line, y0=-0.3, y1=-0.02)
        for i in range(5):  # the corner's quoins
            h = y - 0.28 - i * 1.5
            lx, ly = (1.5, 1.0) if i % 2 else (1.0, 1.5)
            cbox(k.stone, (lx, ly, 1.42), at=(CHEEK + lx / 2 - 0.1, z1 - ly / 2 + 0.13, h - 0.71), c=0.08)
    kinds = [["door", "bars", "spout", "brick"], ["bars", None, None, None], ["spout", "door", "bars", "bars"]]
    if east:
        kinds = [["bars", "door", "niche", None], ["brick", None, None, "bars"], ["bars", "bars", "door", "spout"]]
    walls = [(87, -10, 0.2), (124, -20, -10), (154, -30, -20)]
    for n, (s, z0, z1) in enumerate(walls):
        with k.put(T(0, s, 0)):
            first = 8.3 if n == 0 else 9.4
            bays = [((first + 16.4) / 2 + 0.2, kinds[n][0]), (21.6, kinds[n][1]), (30.2, kinds[n][2]), (38.9, kinds[n][3])]
            retaining(k, rng, 8.3, WALLX + 0.1, z0, z1, posts, bays)
            if n == 0:
                strip(rng, (k.stone, k.shade), (3, 1), 8.32, 45.0, 3.6, [(-0.92, z1 - 0.4), (0.06, z1 - 0.4), (0.14, z1 - 0.3), (0.14, z1 - 0.1), (0.04, z1), (-0.92, z1)])
            else:
                tops = ["ball", "pot", "ball"] if (n + east) % 2 else ["urn", "ball", "pot"]
                parapet(k, rng, 9.02, WALLX - 0.02, z1, posts, tops)
            # lamps on the buttresses, pipes, ivy
            lamp = k.lamp_a if n == 0 else k.lamp_b
            if n in (0, 2):
                bracket_lantern(k, lamp, posts[0], z0 + 7.6, y=0.5)
                if n:
                    bracket_lantern(k, lamp, posts[1], z0 + 7.6, y=0.5)
            ivy(k, rng, (15.4, 28.4)[(n + east) % 2], z1 - 0.5, 2.8, rng.uniform(3.8, 5.0), y=0.16, leaves=9)
            for x in (12.4, 30.2) if n else ():
                lathe(k.iron, [(0.22, -0.1), (0.22, 0.62)], at=(x, 0, z1 - 1.5), rot=(-82, 0, 0), seg=6)
                ribbon(k.weed, [(x, 0.1, z1 - 1.7), (x + 0.06, 0.12, z1 - 2.5), (x, 0.1, z1 - 3.2)], [0.2, 0.26, 0.12], (1, 0, 0), 0.06)
            # what grows along its foot
            for x in (9.4, 33.0):
                x += rng.uniform(-0.5, 0.5)
                bump(k.leaf_d, (x, 0.5, z0), (0.7, 0.34), 0.36, rng, seg=6)
                tuft(k.leaf_l, (x + 0.4, 0.55, z0), rng, h=0.7, n=4)
    # ---- the outer wall
    breaks = [86, 108, 124, 136, 154, 164]
    pts = [(163.6, -34.0), (86.02, -34.0)]
    for a, b in zip(breaks, breaks[1:]):
        back = {86: -0.02, 124: 0.4, 154: 0.4, 164: 0.4}
        pts += [(a - back.get(a, 0), wall_top(a + 0.001) - 0.34), (b - back.get(b, 0), wall_top(b - 0.001) - 0.34)]
    pts = [p for i, p in enumerate(pts) if i == 0 or (abs(p[0] - pts[i - 1][0]) > 1e-3 or abs(p[1] - pts[i - 1][1]) > 1e-3)]
    prism(k.mortar, pts, WALLX + 0.1, 44.9)
    for a, b, base in ((87.1, 124, -10), (124.1, 154, -20), (154.1, 164, -30)):
        with k.put(T(WALLX, 0, 0, rot=(0, 0, 90))):
            courses(rng, (k.dark, k.shade), (4, 1), a, b - 0.1, base - 0.2, wall_top(a) - 0.3, row=1.9, ln=4.0, top=lambda s: wall_top(s) - 0.38, y0=-0.2, y1=0.0)
        with k.put(T(45, 0, 0, rot=(0, 0, -90)) @ MX(-1)):
            courses(rng, (k.dark, k.shade), (4, 1), a, b - 0.1, terrain(b) - 1.2, wall_top(a) - 0.3, row=2.2, ln=4.8, top=lambda s: wall_top(s) - 0.38, low=lambda s: terrain(s) - 1.4, y0=-0.2, y1=0.0)
    cap = [(42.86, -0.4), (42.86, -0.16), (43.04, 0.0), (44.96, 0.0), (45.14, -0.16), (45.14, -0.4)]
    for a, b in zip(breaks, breaks[1:]):
        a2 = a + (1.1 if a == 86 else 0.0)
        ss = cuts(rng, a2, b - (1.7 if b in (124, 154, 164) else 0), 3.2, 0.15)
        for p, q in zip(ss, ss[1:]):
            sloped(k.stone, (p, wall_top(p + 0.001)), (q, wall_top(q - 0.001)), cap)
    for s, lo in ((123.1, -16), (153.1, -27), (163.1, -30.2)):  # a pier at each drop
        top = wall_top(s)
        with k.put(T(44, s, 0)):
            k.shade.loft([sq(0, 0, 1.12, lo, 0.86), sq(0, 0, 1.12, top + 0.35, 0.86)])
            k.stone.loft([sq(0, 0, 1.14, top + 0.2, 0.88), sq(0, 0, 1.34, top + 0.36, 1.08), sq(0, 0, 1.34, top + 0.58, 1.08), sq(0, 0, 0.7, top + 0.86, 0.6)])
            lathe(k.stone, [(0.24, top + 0.8), (0.52, top + 1.04), (0.56, top + 1.34), (0.36, top + 1.66)], seg=7, tip=top + 1.82)
    with k.put(T(WALLX, 0, 0, rot=(0, 0, 90))):
        for s, z, w in ((97, -3.0, 2.8),):
            z = wall_top(s) - 0.1
            ivy(k, rng, s, z, w, 4.0, y=0.12, leaves=14, over=-0.9)
    # ---- the back gardens
    def garden(y, hz, plan):
        for kind, x, s, turn in plan:
            with k.put(T(x, s, y + 0.04, rot=(0, 0, turn))):
                if kind == "shed":
                    shed(k, rng)
                elif kind.startswith("veg"):
                    rows = {"veg1": ["cabbage", "carrot"], "veg2": ["tomato", "cabbage"], "veg3": ["carrot", "pink", "cabbage"], "veg4": ["yellow", "pink"]}[kind]
                    veg_bed(k, rng, 6.4 if kind != "veg4" else 5.2, 1.5 * len(rows) + 0.4, rows)
                elif kind == "crow":
                    scarecrow(k, rng)
                elif kind == "pots":
                    pot(k, (0, 0, 0), rng, 1.1, "pink")
                    pot(k, (1.3, 0.4, 0), rng, 0.85, "yellow")
                    pot(k, (0.5, 1.2, 0), rng, 0.8, None, tall=True)
                elif kind == "hives":
                    cbox(k.planks, (4.2, 1.5, 0.22), at=(0, 0, 1.0), c=0.05)
                    for sx in (-1, 1):
                        k.post.box((0.26, 1.2, 1.0), at=(sx * 1.6, 0, 0.5))
                        lathe(k.straw, [(0.76, 0), (0.84, 0.2), (0.76, 0.42), (0.8, 0.62), (0.62, 0.86), (0.6, 1.06), (0.3, 1.3)], at=(sx * 1.05, 0, 1.08), seg=8, tip=1.46)
                        lathe(k.hole, [(0.2, 0.0), (0.2, 0.14)], at=(sx * 1.05, 0.68, 1.3), rot=(-90, 0, 0), seg=6)
                elif kind == "bench":
                    for i in range(2):
                        cbox(k.honey, (4.4, 0.6, 0.18), at=(0, i * 0.68, 1.5), c=0.04)
                    cbox(k.honey, (4.4, 0.18, 0.7), at=(0, -0.45, 2.5), c=0.04, rot=(8, 0, 0))
                    for sx in (-1, 1):
                        k.oak.box((0.3, 1.4, 0.24), at=(sx * 1.7, 0.3, 1.32))
                        k.oak.box((0.3, 0.3, 1.4), at=(sx * 1.7, 0.85, 0.7))
                        k.oak.box((0.3, 0.3, 2.9), at=(sx * 1.7, -0.42, 1.4), rot=(5, 0, 0))
                elif kind == "logs":
                    for i, (lx, lz) in enumerate(((-0.9, 0.36), (-0.1, 0.36), (0.7, 0.36), (-0.5, 1.02), (0.3, 1.02), (-0.1, 1.66))):
                        k.post.cyl(0.38, 0.38, 3.0, at=(lx, -1.5 + 0.1 * (i % 2), lz), rot=(-90, 0, 0), segments=7)
                        k.honey.cyl(0.3, 0.3, 0.08, at=(lx, 1.47 + 0.1 * (i % 2), lz), rot=(-90, 0, 0), segments=7)
                elif kind == "butt":
                    barrel(k, (0, 0, 0), 0.9, 2.4)
                elif kind == "bush":
                    shrub(k.leaf_d, (0, 0, 0), 1.1, rng)
                    shrub(k.leaf, (1.4, 0.4, 0), 0.8, rng)
        # a ring of stones round the tree's spot, and stepping stones from the paving
        for i in range(11):
            a = i / 11 * TAU
            v = k.shade.ball(0.42, at=(39 + math.cos(a) * 2.3, hz + math.sin(a) * 2.3, y + 0.1), squash=(1, 1, 0.7), subdiv=1, rot=(0, 0, rng.uniform(0, 90)))
            k.shade.jitter(v, 0.06, rng)
        plate(k.soil, ngon(2.1, 12, 39, hz), y - 0.1, y + 0.07)
        for i in range(3):
            flag(k.flag_b, ngon(0.62, 6, 34.9 + i * 1.25, hz + (0.3 if i % 2 else -0.3), rng.uniform(0, 1)), y - 0.2, y + 0.11, 0.08)
        for i in range(4):
            a, d = rng.uniform(0, TAU), rng.uniform(2.9, 3.9)
            tuft(k.leaf_l, (39 + math.cos(a) * d, hz + math.sin(a) * d * 1.3, y + 0.05), rng, h=0.6, n=3)

    if east:
        garden(-10, 109, [("veg3", 38.8, 117.6, 0), ("shed", 39.6, 91.4, 0), ("pots", 35.2, 92.4, 0), ("butt", 36.2, 90.2, 0), ("bush", 41.0, 101.8, 0), ("crow", 41.6, 114.2, 0)])
        garden(-20, 139, [("bench", 41.6, 139, 90), ("veg4", 37.8, 148.4, 0), ("hives", 38.6, 129.6, 0), ("pots", 35.2, 127.6, 0), ("bush", 40.8, 151.0, 0)])
    else:
        garden(-10, 109, [("hives", 39.6, 92.6, 0), ("veg1", 38.6, 99.4, 0), ("veg2", 38.6, 117.6, 0), ("bush", 35.6, 90.0, 0), ("logs", 41.4, 104.2, 0)])
        garden(-20, 139, [("shed", 39.6, 128.0, 0), ("butt", 36.0, 127.4, 0), ("veg3", 38.6, 147.6, 0), ("pots", 35.2, 131.6, 0), ("crow", 41.2, 144.0, 0)])
    return k.hub(east)


def harbour_terrace_west():
    """The two stepped platforms west of the steps (x < 0). Hub coordinates."""
    return _terrace(False)


def harbour_terrace_east():
    """The two stepped platforms east of the steps (x > 0). Hub coordinates."""
    return _terrace(True)


# =============================================================================== the quay


def quay_edge(k, rng, x0, x1, skip=(), weed_skip=()):
    """The granite kerb and the sea wall under it, drawn facing +Y with the wall's face at y = 0.
    `skip` leaves spans of the dressings out (piers, the breakwater)."""
    k.mortar.box((x1 - x0, 1.6, 10.6), at=((x0 + x1) / 2, -0.95, -35.7))
    strip(rng, (k.granite, k.flag_c), (5, 1), x0, x1, 4.4, [(-1.98, -30.5), (0.16, -30.5), (0.16, -29.78), (0.0, -29.6), (-1.86, -29.6), (-1.98, -29.72)], gap=0.045)
    courses(rng, (k.shade, k.granite, k.dark), (4, 2, 1), x0 + 0.02, x1 - 0.02, -33.3, -30.55, row=1.4, ln=4.6, y0=-0.3, y1=-0.02, proud=0.1, c=0.12)
    courses(rng, (k.wet,), (1,), x0 + 0.02, x1 - 0.02, -37.4, -33.3, row=2.0, ln=6.2, y0=-0.3, y1=0.0, proud=0.14, c=0.12)
    x = x0 + rng.uniform(1.5, 3)
    while x < x1 - 1:
        if not any(a < x < b for a, b in weed_skip):
            for j in range(rng.choice((2, 2, 3))):
                px, z, ln = x + j * 0.5 + rng.uniform(-0.1, 0.1), -32.5 + rng.uniform(-0.3, 0.4), rng.uniform(1.4, 2.8)
                ribbon(k.weed, [(px, 0.1, z), (px + rng.uniform(-0.15, 0.15), 0.28, z - ln * 0.5), (px + rng.uniform(-0.2, 0.2), 0.2, z - ln)], [0.24, 0.36, 0.1], (1, 0, 0), 0.08)
        x += rng.uniform(4.2, 8.0)


def quay_ladder(k, x):
    """An iron ladder down the quay wall, its rails hooped over the kerb."""
    for s in (-1, 1):
        k.iron.tube([(x + s * 0.6, -0.9, -29.8), (x + s * 0.6, -0.75, -28.5), (x + s * 0.6, 0.1, -28.1), (x + s * 0.6, 0.5, -29.0), (x + s * 0.6, 0.5, -38.0)], [0.11] * 5, sides=5)
        for z in (-30.6, -34.0):
            k.iron.box((0.16, 0.6, 0.16), at=(x + s * 0.6, 0.2, z))
    for i in range(7):
        k.rust.box((1.2, 0.15, 0.15), at=(x, 0.47, -30.0 - i * 1.15))


def mooring_ring(k, x, z=-31.3, line=False):
    cbox(k.iron, (0.7, 0.16, 0.7), at=(x, 0.1, z + 0.3), c=0.05)
    torus(k.rust, 0.5, 0.1, at=(x, 0.3, z - 0.14), rot=(80, 0, 0), seg=9, sides=4)
    if line:
        k.rope.tube(spline([(x, 0.3, z - 0.5), (x + 0.4, 0.5, z - 1.6), (x + 0.2, 0.4, z - 2.8)], 4), [0.12] * 5, sides=4)


def fender(k, x, top=-30.0):
    """A fat rope fender hanging from the kerb."""
    k.rope.tube([(x, -0.6, -29.56), (x, 0.2, -29.6), (x, 0.55, top - 0.9)], [0.09, 0.09, 0.09], sides=4)
    lathe(k.rope, [(0.2, 0.15), (0.5, -0.15), (0.4, -0.5), (0.53, -0.8), (0.42, -1.15), (0.5, -1.5), (0.2, -1.9)], at=(x, 0.56, top - 0.9), seg=6)
    for s in (-1, 0, 1):
        ribbon(k.rope, [(x + s * 0.16, 0.56, top - 2.7), (x + s * 0.3, 0.6, top - 3.3)], [0.12, 0.1], (1, 0, 0), 0.08)


def drain(k, rng, x0, x1):
    """The drain channel along the quay between two rows of kerbs, with iron gratings."""
    k.hole.box((x1 - x0, 1.0, 0.5), at=((x0 + x1) / 2, 188.0, -30.48))
    for a, b in ((186.75, 187.62), (188.38, 189.25)):
        xs = cuts(rng, x0, x1, 5.0, 0.2)
        for p, q in zip(xs, xs[1:]):
            flag(k.dark, rect(p + 0.05, q - 0.05, a, b), -30.3, -30.0 - rng.uniform(0, 0.015), 0.07)
    n = max(1, round((x1 - x0) / 17))
    for i in range(n):
        x = x0 + (x1 - x0) * (i + 0.5) / n
        for s in (-1, 1):
            k.iron.box((2.2, 0.14, 0.2), at=(x, 188 + s * 0.33, -30.1))
        for j in range(4):
            k.iron.box((0.2, 0.6, 0.18), at=(x - 0.9 + j * 0.6, 188, -30.1))


def _back_wall(k, rng, x0, x1, plants):
    """The low wall along the back of the quay: front face at y = 166, 6 deep, planted on top."""
    top = QUAY + 2.4
    k.mortar.box((x1 - x0 - 0.16, 5.7, 2.6), at=((x0 + x1) / 2, 163.0, top - 1.75))
    with k.put(T(0, 166, 0)):
        xs = cuts(rng, x0 + 0.05, x1 - 0.05, 3.2, 0.2)
        for a, b in zip(xs, xs[1:]):
            block(k.dark, rect(a + 0.04, b - 0.04, QUAY - 0.2, QUAY + 0.75), -0.3, 0.2, 0.1)
        courses(rng, (k.shade, k.stone), (4, 1), x0 + 0.06, x1 - 0.06, QUAY + 0.76, top - 0.5, row=1.2, ln=3.4, y0=-0.3, y1=0.0)
        strip(rng, (k.stone,), (1,), x0 + 0.02, x1 - 0.02, 3.8, [(-1.24, top - 0.5), (0.18, top - 0.5), (0.18, top - 0.16), (0.02, top), (-1.1, top), (-1.24, top - 0.14)])
        n = max(1, round((x1 - x0) / 11))
        for i in range(1, n):  # pilasters with a moulded ball or a pot on them
            x = x0 + (x1 - x0) * i / n
            k.shade.loft([sq(x, -0.5, 0.75, QUAY - 0.2, 0.86), sq(x, -0.5, 0.75, top + 0.3, 0.86)])
            k.stone.loft([sq(x, -0.5, 0.78, top + 0.2, 0.9), sq(x, -0.5, 0.96, top + 0.32, 1.06), sq(x, -0.5, 0.96, top + 0.5, 1.06), sq(x, -0.5, 0.5, top + 0.66, 0.56)])
            if i % 2:
                lathe(k.shade, [(0.34, 0.6), (0.56, 1.1), (0.64, 1.1), (0.64, 1.36)], at=(x, -0.5, top), seg=6)
                bump(k.leaf, (x, -0.5, top + 1.3), 0.56, 0.6, rng, seg=6)
                blooms(k.pink, (x, -0.5, top + 1.4), 0.4, rng, n=3, r=0.22, z=(0.3, 0.5))
            else:
                lathe(k.stone, [(0.2, 0.6), (0.48, 0.86), (0.52, 1.14), (0.34, 1.44)], at=(x, -0.5, top), seg=7, tip=1.58)
    strip(rng, (k.shade,), (1,), x0 + 0.02, x1 - 0.02, 4.4, [(160.0, top - 0.6), (160.0, top - 0.16), (160.14, top - 0.02), (160.9, top - 0.02), (160.9, top - 0.6)])
    with k.put(T(0, 160, 0) @ T(s=(1, -1, 1))):
        courses(rng, (k.dark,), (1,), x0 + 0.1, x1 - 0.1, QUAY - 0.4, top - 0.62, row=2.4, ln=5.0, y0=-0.4, y1=-0.06)
    for x, turn in ((x0, 90), (x1, -90)):  # its ends
        with k.put(T(x, 0, 0, rot=(0, 0, turn)) @ MX(1 if turn > 0 else -1)):
            courses(rng, (k.shade, k.dark), (3, 1), 160.2, 165.8, QUAY - 0.2, top - 0.5, row=1.2, ln=2.6, y0=-0.3, y1=-0.02, proud=0.02)
            strip(rng, (k.stone,), (1,), 160.95, 164.7, 3.8, [(-1.0, top - 0.5), (0.04, top - 0.5), (0.04, top - 0.18), (-0.06, top - 0.04), (-1.0, top - 0.04)])
    k.grass.box((x1 - x0 - 1.2, 4.2, 0.6), at=((x0 + x1) / 2, 162.9, top - 0.38))
    n = int((x1 - x0) / 2.6)
    for i in range(n):
        x, y = x0 + (x1 - x0) * (i + 0.5) / n, rng.uniform(161.8, 163.6)
        kind = (i * 5 + plants) % 7
        if kind in (0, 3):
            bump(k.leaf if kind else k.leaf_d, (x, y, top - 0.1), rng.uniform(0.9, 1.2), rng.uniform(1.0, 1.4), rng, seg=8)
        elif kind in (1, 5):
            bump(k.leaf, (x, y, top - 0.1), (0.9, 0.6), 0.4, rng)
            blooms(k.pink if kind == 1 else k.yellow, (x, y, top), (0.7, 0.45), rng, n=4, r=0.2, z=(0.2, 0.4))
        else:
            tuft(k.leaf, (x, y, top - 0.08), rng, h=0.9, n=4, w=0.14, spread=0.4)


def _cut_walls(k, rng):
    """The warehouse yard (x 88-128, z 124-160): its paving and the stone walls lining the cut."""
    x0, x1, top = 88.0, 128.0, terrain(124) + 1.4
    end = terrain(160) + 1.4

    def line(s):
        return top + (end - top) * (s - 127) / 33

    pave(rng, (k.stone, k.flag_b, k.dark), (4, 4, 2), 91.1, 124.9, 127.3, 160.0, QUAY, row=2.6, ln=3.6, holes=[(94.8, 121.2, 134.8, 170)])
    k.mortar.box((34.2, 33.2, 1.2), at=(108, 143.5, QUAY - 0.7))
    # the back wall
    k.mortar.box((x1 - x0 - 0.3, 2.8, top - QUAY + 0.6), at=(108, 125.5, (top + QUAY) / 2 - 0.5))
    with k.put(T(0, 127, 0)):
        xs = cuts(rng, 91.1, 124.9, 3.8, 0.15)
        for a, b in zip(xs, xs[1:]):
            block(k.dark, rect(a + 0.04, b - 0.04, QUAY - 0.2, QUAY + 1.2), -0.3, 0.24, 0.1)
        courses(rng, (k.shade, k.dark, k.stone), (5, 2, 1), 91.05, 124.95, QUAY + 1.2, top - 0.5, row=2.5, ln=5.4, y0=-0.3, y1=-0.02)
        for x in (99.5, 116.5):
            buttress(k, x, QUAY, top - 1.0, w=0.95, d0=1.1, d1=0.7, step=0.5)
        ivy(k, rng, 108, top - 0.5, 4.2, 5.0, y=0.16, leaves=12)
    strip(rng, (k.stone,), (1,), x0 - 0.12, x1 + 0.12, 4.0, [(123.86, top - 0.5), (127.2, top - 0.5), (127.2, top - 0.16), (127.04, top), (124.0, top), (123.86, top - 0.14)])
    cap = [(-1.66, -0.46), (-1.66, -0.16), (-1.5, 0.0), (1.5, 0.0), (1.66, -0.16), (1.66, -0.46)]
    for side in (-1, 1):
        xc = 108 + side * 18.5
        prism(k.mortar, [(127, QUAY - 1), (159.7, QUAY - 1), (159.7, line(159.7) - 0.4), (127, line(127) - 0.4)], xc - 1.4, xc + 1.4)
        with k.put(T(108 + side * 17, 0, 0, rot=(0, 0, 90 * side)) @ MX(1 if side > 0 else -1)):
            courses(rng, (k.dark, k.shade), (2, 1), 127.1, 159.8, QUAY - 0.2, top - 0.4, row=2.6, ln=5.6, y0=-0.3, y1=-0.02, top=lambda s: line(s) - 0.44)
        ss = cuts(rng, 127.25, 158.4, 4.0, 0.12)
        for p, q in zip(ss, ss[1:]):
            sloped(k.stone, (p, line(p)), (q, line(q)), [(xc + x, z) for x, z in cap])
        # a pier with a lantern at the foot of each
        k.shade.loft([sq(xc, 159.2, 1.6, QUAY - 0.3, 0.84), sq(xc, 159.2, 1.6, end + 0.6, 0.84)])
        cbox(k.dark, (3.5, 2.0, 1.0), at=(xc, 159.2, QUAY + 0.3), c=0.1)
        k.stone.loft([sq(xc, 159.2, 1.62, end + 0.5, 0.86), sq(xc, 159.2, 1.84, end + 0.68, 1.06), sq(xc, 159.2, 1.84, end + 0.9, 1.06), sq(xc, 159.2, 0.9, end + 1.2, 0.6)])
        lantern(k.iron, k.glow, (xc, 159.2, end + 1.16), 1.0)


def _quay_side(east):
    rng = rng_for("HarbourQuay", 1 if east else 2)
    k = Kit(flag_a="stone", flag_c="dark", post="planks", brass="iron", pot="rust")
    pier = 46 if east else 40
    k.new("glow", "YardLamps", "Neon", GLOW, neon_light={"range": 20, "brightness": 0.9})
    hole_house = (10.3, 30.7, 161.8, 182.2)
    hole_ware = (94.8, 121.2, 130, 167.3)
    way = (105.6, 110.4, 168.2, 186.7)
    stones, w = (k.stone, k.flag_b, k.dark), (5, 4, 1)
    pave(rng, stones, w, 8.19, 42.9, 154.4, 166, QUAY, row=2.6, ln=3.8, holes=[hole_house])
    pave(rng, stones, w, 42.9, 45.0, 164.1, 166, QUAY, row=1.9, ln=2.1)
    pave(rng, stones, w, 88.05, 127.95, 160.0, 166, QUAY, row=2.9, ln=3.8, holes=[hole_ware])
    pave(rng, stones, w, 8.19, 149.95, 166.25, 186.7, QUAY, row=2.75, ln=4.3, holes=[hole_house, hole_ware, way])
    pave(rng, stones, w, 8.19, 149.95, 189.3, 191.0, QUAY, row=1.7, ln=3.6)
    for a, b, c, d in ((8.17, 43.2, 154.1, 165.95), (43.2, 45.2, 163.9, 165.95), (88, 128, 160.05, 165.95), (8.17, 150, 165.95, 187.6), (8.17, 150, 188.4, 191.4)):
        k.mortar.box((b - a, d - c, 1.0), at=((a + b) / 2, (c + d) / 2, QUAY - 0.6))
    drain(k, rng, 8.2, 149.95)
    # the cart-way from the warehouse: sleepers and rails
    ss = cuts(rng, way[2] + 0.05, way[3] - 0.05, 1.5, 0.08)
    for a, b in zip(ss, ss[1:]):
        o = rng.uniform(-0.1, 0.1)
        flag(k.planks, rect(105.8 + o, 110.2 + o, a + 0.06, b - 0.06), QUAY - 0.3, QUAY - 0.01 - rng.uniform(0, 0.02), 0.06)
    for x in (106.6, 109.4):
        cbox(k.iron, (0.3, 18.2, 0.3), at=(x, 177.5, QUAY - 0.13), c=0.05)
    # (the kerb and the wall)
    hide = [(pier - 5.2, pier + 5.2)] + ([(122.6, 133.4)] if east else [])
    with k.put(T(0, 193, 0)):
        quay_edge(k, rng, 8.22, 149.95, weed_skip=hide)
        for x in ((20, 68, 112) if east else (18, 66, 120)):
            quay_ladder(k, x)
        for i, x in enumerate((13, 29, 57, 78, 94, 104, 141) if east else (12, 28, 52, 59, 86, 98, 134)):
            mooring_ring(k, x, line=i % 3 == 0)
        for x in ((34, 62, 84, 99) if east else (33, 48, 74, 80, 108)):
            fender(k, x)
        for x in ((24.5, 108) if east else (23, 90)):
            barnacles(k.barn, [((x, 0.08, -32.9), (0, 1, 0))], rng, size=0.36, count=3, spread=0.7)
    _back_wall(k, rng, 45.0, 88.0, 1 if east else 3)
    _back_wall(k, rng, 128.0, 150.0, 2 if east else 5)
    _cut_walls(k, rng)
    # weeds between the flags here and there
    for x, s in ((38.6, 157.0), (33.4, 163.6), (46.4, 166.8), (71, 166.9), (93, 161.2), (123.6, 163.0), (146, 167.0)):
        bump(k.leaf_d, (x, s, QUAY), (0.6, 0.4), 0.26, rng, seg=6)
        tuft(k.leaf, (x + 0.4, s, QUAY), rng, h=0.6, n=4)
    return k.hub(east)


def harbour_quay_west():
    return _quay_side(False)


def harbour_quay_east():
    return _quay_side(True)


def compass_rose(light, dark, north, cx, cy, h, R):
    """A compass rose laid flat: eight points, each half light and half dark."""
    for j, (n, L, sh, w, z) in enumerate(((4, 0.72, 0.3, 0.2, h), (4, 1.0, 0.26, 0.24, h + 0.016))):
        for i in range(n):
            a = i * math.pi / 2 + (math.pi / 4 if j == 0 else 0)
            d, p = Vector((math.cos(a), math.sin(a))), Vector((-math.sin(a), math.cos(a)))
            c = Vector((cx, cy))
            for s, piece in ((1, light), (-1, dark)):
                if j == 1 and abs(a - 3 * math.pi / 2) < 0.1 and s == 1:
                    piece = north
                g = p * s * 0.02
                tri = [c + d * 0.05 * R + g, c + d * R * L * 0.99 + g, c + d * sh * R + p * s * w * R]
                plate(piece, [tuple(v) for v in tri], h - 0.2, z)


def harbour_quay_mid():
    """The quay at the foot of the steps (|x| < 8.2), with a compass rose. Hub coordinates."""
    rng = rng_for("HarbourQuayMid")
    k = Kit(flag_a="stone", flag_c="dark")
    cy, R = 174.0, 5.6
    for a, b, w in ((160.2, 162.03, 13.9), (162.03, 187.6, 16.24), (188.4, 191.4, 16.24)):
        k.mortar.box((w, b - a, 1.0), at=(0, (a + b) / 2, QUAY - 0.6))
    for s0, s1 in ((160.55, 162.1),):
        for a, b in zip(xs := cuts(rng, -6.9, 6.9, 2.8, 0.1), xs[1:]):
            flag(k.shade, rect(a + 0.05, b - 0.05, s0, s1), QUAY - 0.3, QUAY, 0.06)
    q = R + 0.3
    pave(rng, (k.stone, k.flag_b, k.dark), (5, 4, 1), -8.19, 8.19, 162.2, 186.7, QUAY, row=2.6, ln=3.4, holes=[(-q, q, cy - q, cy + q)])
    pave(rng, (k.stone, k.flag_b), (5, 4), -8.19, 8.19, 189.3, 191.0, QUAY, row=1.7, ln=3.4)
    for a in range(4):  # round the rose
        t = [a * math.pi / 2 + math.pi / 2 * j / 6 for j in range(7)]
        e = q - 0.07
        c0 = a * math.pi / 2 + math.pi / 4
        corner = Vector((math.copysign(e, math.cos(c0)), cy + math.copysign(e, math.sin(c0))))
        pts = [(math.cos(v) * (R + 0.08), cy + math.sin(v) * (R + 0.08)) for v in t]
        diag = Vector((-math.sin(c0), math.cos(c0))) * 0.07
        flag(k.flag_b, [(math.cos(t[0]) * e, cy + math.sin(t[0]) * e), tuple(corner - diag), tuple(Vector(pts[3]) - diag), pts[2], pts[1], pts[0]], QUAY - 0.2, QUAY - 0.004, 0.03)
        flag(k.flag_b, [tuple(corner + diag), (math.cos(t[6]) * e, cy + math.sin(t[6]) * e), pts[6], pts[5], pts[4], tuple(Vector(pts[3]) + diag)], QUAY - 0.2, QUAY - 0.004, 0.03)
    ring_stones([k.dark, k.stone], 0, cy, R - 0.95, R, 26, QUAY, sub=2)
    plate(k.tile, ngon(R - 0.98, 24, 0, cy), QUAY - 0.4, QUAY - 0.07)
    for i in range(12):
        a0, w = i / 12 * TAU, TAU / 12
        plate(k.cream, [(math.cos(a0 + px * w * 0.94) * (3.55 + pz * 0.95), cy + math.sin(a0 + px * w * 0.94) * (3.55 + pz * 0.95)) for px, pz in CURL], QUAY - 0.2, QUAY + 0.0)
    ring_stones(k.shade, 0, cy, 3.1, 3.55, 18, QUAY + 0.004, gap=0.03, c=0.03)
    plate(k.granite, ngon(3.08, 18, 0, cy), QUAY - 0.3, QUAY - 0.03)
    compass_rose(k.cream, k.dark, k.brass, 0, cy, QUAY, 4.3)
    plate(k.brass, ngon(0.5, 10, 0, cy), QUAY - 0.1, QUAY + 0.04, 0.03)
    drain(k, rng, -8.2, 8.2)
    with k.put(T(0, 193, 0)):
        quay_edge(k, rng, -8.2, 8.2, weed_skip=[(-3, 3)])
        # an anchor carved on the wall, to be seen from the sea
        block(k.stone, rect(-2.3, 2.3, -33.0, -30.5), -0.2, 0.34, 0.12)
        anchor_relief(k.brass, T(0, 0.34, -31.75, s=0.82), y0=-0.05, y1=0.18)
        for x in (-5.4, 5.4):
            mooring_ring(k, x, line=x > 0)
        fender(k, -7.0)
        fender(k, 7.0)
    for x, s in ((-6.7, 162.6), (6.6, 162.5)):
        bump(k.leaf_d, (x, s, QUAY), (0.5, 0.34), 0.24, rng, seg=6)
        tuft(k.leaf, (x * 0.95, s + 0.2, QUAY), rng, h=0.5, n=4)
    return k.hub()


# =============================================================================== the breakwater


BREAK_LAMPS = (204, 228, 252, 276)


def harbour_breakwater():
    """The stone arm out to the lighthouse: boulders down into the water, a paved top, a low wall on
    the sea side with lamps. Hub coordinates (it's on the east side)."""
    rng = rng_for("HarbourBreakwater")
    k = Kit(flag_c="dark", flag_a="stone")
    X0, X1, TOP = 123.0, 133.0, -28.5
    cx, cs = 128.0, 292.0
    k.mortar.box((9.6, 92.0, 14.0), at=(cx, 238.2, TOP - 7.12))
    # the steps up from the quay, over the kerb
    for a, b, top in ((189.9, 191.1, -29.5), (191.0, 192.3, -29.0)):
        xs = cuts(rng, 123.9, 132.1, 2.7, 0.15)
        for p, q in zip(xs, xs[1:]):
            k.granite.loft([[(x, a, top - 0.7), (x, a, top - 0.1), (x, a + 0.1, top), (x, b, top), (x, b, top - 0.7)] for x in (p + 0.04, q - 0.04)])
    for x in (123.5, 132.5):  # piers either side of them
        k.shade.loft([sq(x, 191.3, 0.62, -30.5, 1.3), sq(x, 191.3, 0.62, TOP + 1.2, 1.3)])
        k.stone.loft([sq(x, 191.3, 0.64, TOP + 1.1, 1.32), sq(x, 191.3, 0.8, TOP + 1.22, 1.48), sq(x, 191.3, 0.8, TOP + 1.4, 1.48), sq(x, 191.3, 0.4, TOP + 1.6, 0.9)])
    with k.put(T(0, 192.2, 0) @ T(s=(1, -1, 1))):
        courses(rng, (k.shade,), (1,), X0 + 0.3, X1 - 0.3, -29.2, TOP - 0.1, row=1.0, ln=3.0, y0=-0.4, y1=0.0)
    pave(rng, (k.stone, k.flag_b, k.dark), (5, 4, 2), 124.25, 131.25, 192.3, 283.0, TOP, row=2.7, ln=2.5)
    # the harbour side's kerb, the sea side's wall
    with k.put(T(0, 0, 0, rot=(0, 0, 90)) @ T(s=(1, -1, 1))):
        strip(rng, (k.granite, k.dark), (4, 1), 192.3, 284.4, 4.2, [(X0 - 0.06, TOP - 0.6), (X0 - 0.06, TOP - 0.1), (X0 + 0.06, TOP + 0.02), (X0 + 1.1, TOP + 0.02), (X0 + 1.2, TOP - 0.1), (X0 + 1.2, TOP - 0.6)])
        strip(rng, (k.shade, k.dark), (3, 1), 192.3, 285.0, 3.4, [(131.36, TOP - 0.3), (131.36, TOP + 1.2), (132.94, TOP + 1.2), (133.06, TOP - 0.8), (132.0, TOP - 0.8)])
        strip(rng, (k.stone,), (1,), 192.3, 285.0, 4.0, [(131.2, TOP + 1.16), (131.2, TOP + 1.46), (131.36, TOP + 1.6), (132.94, TOP + 1.6), (133.1, TOP + 1.46), (133.1, TOP + 1.16)])
    for s in BREAK_LAMPS:
        x = 132.15
        k.shade.loft([sq(x, s, 1.0, TOP - 0.3), sq(x, s, 1.0, TOP + 2.1)])
        k.stone.loft([sq(x, s, 1.04, TOP + 1.9), sq(x, s, 1.24, TOP + 2.06), sq(x, s, 1.24, TOP + 2.28), sq(x, s, 0.6, TOP + 2.5)])
        lathe(k.iron, [(0.4, 0), (0.3, 0.3), (0.17, 0.5), (0.15, 3.4), (0.3, 3.5), (0.2, 3.7)], at=(x, s, TOP + 2.4), seg=7)
        k.iron.tube([(x, s, TOP + 5.2), (x - 0.5, s, TOP + 5.5), (x - 1.0, s, TOP + 5.85), (x - 1.4, s, TOP + 5.9)], [0.1, 0.1, 0.1, 0.08], sides=4)
        k.iron.tube([(x, s, TOP + 4.6), (x - 0.55, s, TOP + 5.0), (x - 0.85, s, TOP + 5.75)], [0.08, 0.08, 0.06], sides=4)
        lamp = k.new(f"lamp{s}", f"Lamp{s}", "Neon", GLOW, neon_light={"range": 18, "brightness": 1.0})
        k.iron.box((0.09, 0.09, 0.4), at=(x - 1.3, s, TOP + 5.75))
        lantern(k.iron, lamp, (x - 1.3, s, TOP + 3.95), 0.95)
        # the opposite side gets a small bollard
        lathe(k.iron, [(0.5, 0), (0.5, 0.14), (0.32, 0.2), (0.27, 0.9), (0.44, 1.06), (0.4, 1.28)], at=(X0 + 0.6, s + 12 if s < 270 else s - 6, TOP), seg=8)
    with k.put(T(132.2, 285.0, 0)):  # the pier where the wall meets the round one
        k.shade.loft([sq(0, 0, 1.06, TOP - 1.0), sq(0, 0, 1.06, TOP + 2.0)])
        k.stone.loft([sq(0, 0, 1.1, TOP + 1.9), sq(0, 0, 1.3, TOP + 2.04), sq(0, 0, 1.3, TOP + 2.24), sq(0, 0, 0.6, TOP + 2.5)])
        lathe(k.stone, [(0.2, 2.4), (0.5, 2.7), (0.54, 3.0), (0.34, 3.3)], at=(0, 0, TOP), seg=7, tip=3.46)
    # the blocks under its edges
    for x, turn, flip, lo in ((X0, 90, -1, -31.7), (X1, -90, 1, -30.6)):
        with k.put(T(x, 0, 0, rot=(0, 0, turn)) @ MX(1 if turn > 0 else -1)):
            courses(rng, (k.shade, k.dark), (3, 1), 193.2, 284.0, lo, TOP - 0.62 - (0.2 if turn < 0 else 0), row=1.25, ln=4.4, y0=-0.5, y1=-0.02, proud=0.06)
    # boulders down both sides
    s = 195.0
    while s < 285:
        for side in (-1, 1):
            x = cx + side * 5.0
            for dx, z, size in ((0.55, -31.2, 3.0), (2.6, -33.0, 3.7), (4.9, -35.0, 4.2)):
                if rng.random() < 0.1 and dx > 1 or (dx > 4 and rng.random() < 0.3):
                    continue
                p = k.wet if z < -34.5 else rng.choice((k.dark, k.dark, k.granite))
                q = size * rng.uniform(0.82, 1.18)
                rock(p, (x + side * dx + rng.uniform(-0.4, 0.4), s + rng.uniform(-0.7, 0.7), z + rng.uniform(-0.35, 0.35)), (q, q * rng.uniform(0.9, 1.25), q * rng.uniform(0.7, 0.95)), rng, n=13, block=0.66, rot=(rng.uniform(-25, 25), rng.uniform(-25, 25), rng.uniform(0, 180)))
        s += rng.uniform(2.9, 3.6)
    for s in (199, 214, 231, 243, 262, 275):
        side = rng.choice((-1, 1))
        for j in range(3):
            px, py = cx + side * (8.0 + rng.uniform(-0.6, 0.8)), s + j * 0.7
            ribbon(k.weed, [(px, py, -32.2), (px + side * 0.5, py, -32.9), (px + side * 1.0, py + 0.2, -33.9)], [0.26, 0.36, 0.1], (0, 1, 0), 0.1)
    # the round base the lighthouse stands on
    lathe(k.mortar, [(8.8, -44), (8.8, TOP - 0.06)], at=(cx, cs, 0), seg=28)
    ring_stones([k.granite, k.dark], cx, cs, 7.9, 9.24, 30, TOP + 0.05, deep=0.6, gap=0.04, c=0.08, sub=1)
    ring_stones([k.stone, k.flag_b], cx, cs, 5.9, 7.86, 22, TOP + 0.045, gap=0.06, rng=rng, dip=0.02)
    ring_stones([k.flag_b, k.stone, k.flag_b], cx, cs, 3.6, 5.86, 15, TOP + 0.045, gap=0.06, rng=rng, dip=0.02)
    for i in range(26):  # the blocks under it
        a0, a1 = i / 26 * TAU + 0.012, (i + 1) / 26 * TAU - 0.012
        for j, (r, zt, zb, p) in enumerate(((9.02, TOP - 0.62, -31.4, k.shade if i % 3 else k.dark), (9.2, -31.5, -34.4, k.wet))):
            off = 0.1 * j
            p.loft([[(cx + math.cos(a + off) * q, cs + math.sin(a + off) * q, z) for a, q in ((a0, r - 0.6), (a0, r), (a1, r), (a1, r - 0.6))] for z in (zb, zt)])
    # its low wall, from the breakwater's wall right round to the harbour side
    A0, A1, n = -math.radians(56), math.radians(196), 18
    for i in range(n):
        a0, a1 = A0 + (A1 - A0) * i / n, A0 + (A1 - A0) * (i + 1) / n
        for p, r0, r1, z0, z1, g in ((k.shade if i % 4 else k.dark, 8.02, 8.86, TOP - 0.2, TOP + 1.2, 0.006), (k.stone, 7.86, 9.02, TOP + 1.16, TOP + 1.6, 0.004)):
            ring = lambda z, e, r0=r0, r1=r1, a0=a0, a1=a1, g=g: [(cx + math.cos(a) * r, cs + math.sin(a) * r, z) for a, r in ((a0 + g, r0 + e), (a0 + g, r1 - e), (a1 - g, r1 - e), (a1 - g, r0 + e))]
            p.loft([ring(z0, 0), ring(z1 - 0.12, 0), ring(z1, 0.12)] if z1 > TOP + 1.4 else [ring(z0, 0), ring(z1, 0)])
    for i in range(24):
        a = i / 24 * TAU
        if -2.2 < (a if a < math.pi else a - TAU) < -0.95:  # (where the breakwater joins)
            continue
        for r, z, size in ((10.2, -31.6, 3.2), (12.4, -33.6, 4.0)):
            q = size * rng.uniform(0.85, 1.2)
            rock(k.dark if z > -32 or rng.random() < 0.4 else k.wet, (cx + math.cos(a) * (r + rng.uniform(-0.3, 0.3)), cs + math.sin(a) * r, z + rng.uniform(-0.4, 0.3)), (q, q * rng.uniform(0.85, 1.2), q * 0.8), rng, n=13, block=0.66, rot=(rng.uniform(-25, 25), rng.uniform(-25, 25), rng.uniform(0, 180)))
    return k.hub()


# =============================================================================== the lighthouse


def lifebuoy(k, m, r=0.95):
    """A red and white lifebuoy on a +Y face; m puts its middle at the origin."""
    v = torus(k.white, r, 0.24, rot=(90, 0, 0), seg=16, sides=5)
    bmesh.ops.transform(k.white.bm, matrix=m, verts=v)
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        v = torus(k.red, r, 0.29, rot=(90, 0, 0), seg=3, sides=5, arc=(a - 0.3, a + 0.3))
        bmesh.ops.transform(k.red.bm, matrix=m, verts=v)


def harbour_lighthouse():
    """A striped lighthouse 46 tall with a gallery, a glowing lantern room and a keeper's lean-to on
    its left (-X). The door faces +Y; everything stays within 7.8 of the middle at the ground, inside
    the breakwater's round wall."""
    rng = rng_for("HarbourLighthouse")
    k = Kit(flag_c="dark")
    k.new("whitewash", "Whitewash", "Plaster", (246, 240, 228))
    k.new("redwash", "Redwash", "Plaster", (198, 66, 58))
    k.new("glass", "Glass", "Glass", (190, 226, 236), transparency=0.6)
    k.new("lamp", "Lamp", "Neon", (255, 226, 150), neon_light={"range": 36, "brightness": 1.2})
    k.new("lit", "LitWindows", "Neon", WINDOW)
    k.new("roof", "Roof", "Metal", (150, 54, 48))

    def radius(z):
        t = max(0.0, min(1.0, (z - 3.2) / 28.4))
        return 3.45 + 1.75 * (1 - t) ** 1.5

    # the footing: a plinth and two courses of blocks
    lathe(k.dark, [(6.1, -0.3), (6.1, 0.6), (5.9, 0.9)], seg=18)
    lathe(k.mortar, [(5.5, 0.5), (5.3, 3.3)], seg=18)
    for j, (z0, z1, r, n) in enumerate(((0.8, 2.0, 5.72, 17), (2.05, 3.2, 5.58, 16))):
        for i in range(n):
            a0, a1 = i / n * TAU + 0.02 + 0.2 * j, (i + 1) / n * TAU - 0.02 + 0.2 * j
            p = pick(rng, (k.shade, k.stone, k.dark), (4, 2, 1))
            p.loft([[(math.cos(a) * q, math.sin(a) * q, z) for a, q in ((a0, r - 0.5), (a0, r - d), (a1, r - d), (a1, r - 0.5))] for z, d in ((z0, 0.0), (z1 - 0.08, 0.04), (z1, 0.1))])
    lathe(k.stone, [(5.2, 3.1), (5.6, 3.2), (5.6, 3.5), (5.25, 3.7)], seg=18)
    # the striped tower
    zs = [3.4, 9.2, 14.8, 20.4, 26.0, 31.6]
    for i, (a, b) in enumerate(zip(zs, zs[1:])):
        p, off = (k.whitewash, 0.0) if i % 2 == 0 else (k.redwash, 0.06)
        lathe(p, [(radius(z) + off, z) for z in (a, (a + b) / 2, b)], seg=18)
    # patches where the plaster has come off the stone
    for ang, z in ((42, 7.6), (-4, 12.6), (205, 8.2), (150, 18.0), (-92, 20.8)):
        for j, (dx, dz, w) in enumerate(((0, 0, 1.5), (0.5, 0.72, 1.1), (-0.95, 0.66, 0.9), (1.3, 0.06, 0.8))[: 3 + (z < 10)]):
            zz = z + dz
            m = T(rot=(0, 0, ang - dx / radius(zz) * 57.3)) @ T(0, radius(zz) - 0.06, zz, rot=(4, 0, 0))
            v = block(k.shade if j % 2 else k.stone, rect(-w / 2, w / 2, -0.3, 0.3), -0.3, 0.2, 0.08)
            bmesh.ops.transform((k.shade if j % 2 else k.stone).bm, matrix=m, verts=v)
    # windows winding up round it
    for ang, z in ((-52, 11.6), (48, 17.2), (-35, 23.0), (160, 13.0), (215, 24.0)):
        with k.put(T(rot=(0, 0, ang)) @ T(0, radius(z) - 0.1, z, rot=(4, 0, 0))):
            slab(k.lit, arch_pts(0.56, -0.98, 0.5, 4), -0.2, 0.18)
            for s in (-1, 1):
                for a, b in ((-1.0, -0.2), (-0.16, 0.52)):
                    block(k.stone, rect(*sorted((s * 0.5, s * (1.0 if a < -0.5 else 0.84))), a + 0.02, b - 0.02), -0.2, 0.36, 0.05)
            for i in range(5):
                a0, a1 = math.pi * i / 5 + 0.03, math.pi * (i + 1) / 5 - 0.03
                block(k.stone if i != 2 else k.shade, [(-math.cos(a) * r, 0.52 + math.sin(a) * r) for a, r in ((a0, 0.5), (a0, 0.98 + 0.14 * (i == 2)), (a1, 0.98 + 0.14 * (i == 2)), (a1, 0.5))], -0.2, 0.36 + 0.08 * (i == 2), 0.05)
            slab(k.stone, rect(-1.05, 1.05, -1.26, -0.96), -0.3, 0.52)
            k.oak.box((0.12, 0.14, 2.0), at=(0, 0.2, 0.0))
            k.oak.box((1.1, 0.14, 0.12), at=(0, 0.2, 0.0))
    # the door
    with k.put(T(0, 5.05, 0)):
        for i, (d, z) in enumerate(((2.2, 0.3), (1.6, 0.62), (1.0, 0.94))):
            cbox(k.stone if i % 2 == 0 else k.shade, (5.6 - i * 0.5, d * 2, 0.4), at=(0, 0.4, z - 0.2), c=0.06)
        slab(k.shade, rect(-2.0, 2.0, 0.6, 5.6), -0.8, 0.5)
        with k.put(T(0, 0.56, 0)):
            blind_arch(k, rng, 0, 1.0, 1.1, 3.3, "door")
        for s in (-1, 1):
            slab(k.stone, rect(*sorted((s * 2.0, s * 2.5)), 0.6, 5.3), -0.6, 0.92)
        slab(k.stone, [(-2.8, 5.2), (2.8, 5.2), (2.8, 5.6), (0, 6.8), (-2.8, 5.6)], -0.9, 1.12)
        anchor_relief(k.brass, T(0, 1.12, 5.86, s=0.34), y1=0.3)
    with k.put(T(rot=(0, 0, 44)) @ T(0, radius(5.2) - 0.05, 0)):
        bracket_lantern(k, k.lit, 0, 5.4, s=0.8, reach=1.1)
    with k.put(T(rot=(0, 0, -46)) @ T(0, radius(5) - 0.05, 0)):
        k.iron.box((0.16, 0.5, 0.16), at=(0, 0.16, 7.0))
        lifebuoy(k, T(0, 0.36, 6.2), 0.9)
        coil(k.rope, (0, 1.0, 0.02), 0.7, 3, 0.12)
    barrel(k, (4.4, 5.6, 0.0), 0.75, 1.9)
    # the gallery
    lathe(k.stone, [(3.4, 30.6), (3.75, 31.4), (4.1, 31.6), (4.1, 31.9), (3.9, 32.0)], seg=18)
    for i in range(12):
        a = i / 12 * 360
        with k.put(T(rot=(0, 0, a))):
            prism(k.shade, [(3.3, 30.4), (3.7, 30.5), (5.0, 32.0), (5.0, 32.4), (3.3, 32.4)], -0.22, 0.22)
    lathe(k.stone, [(5.2, 32.3), (5.5, 32.5), (5.5, 32.85), (5.3, 33.0)], seg=24)
    for i in range(16):
        a = (i + 0.5) / 16 * TAU
        k.iron.box((0.16, 0.16, 1.7), at=(math.cos(a) * 5.1, math.sin(a) * 5.1, 33.7), rot=(0, 0, math.degrees(a)))
        if i % 4 == 0:
            lathe(k.brass, [(0.1, 34.5), (0.22, 34.66), (0.2, 34.86)], at=(math.cos(a) * 5.1, math.sin(a) * 5.1, 0), seg=6, tip=35.04)
    for z, t in ((34.52, 0.11), (33.8, 0.08)):
        torus(k.iron, 5.1, t, at=(0, 0, z), seg=16, sides=4)
    # the lantern room
    lathe(k.redwash, [(2.95, 32.9), (2.85, 34.3)], seg=10)
    lathe(k.stone, [(2.9, 34.2), (3.1, 34.3), (3.1, 34.5), (2.6, 34.6)], seg=10)
    lathe(k.glass, [(2.55, 34.4), (2.55, 38.5)], seg=10)
    for i in range(10):
        a = i / 10 * TAU
        k.iron.box((0.2, 0.2, 4.2), at=(math.cos(a) * 2.58, math.sin(a) * 2.58, 36.5), rot=(0, 0, math.degrees(a)))
    torus(k.iron, 2.6, 0.12, at=(0, 0, 36.5), seg=10, sides=4)
    lathe(k.brass, [(1.5, 34.5), (1.3, 34.9), (0.7, 35.0), (0.6, 35.3)], seg=10)
    lathe(k.lamp, [(0.6, 35.2), (1.15, 35.7), (1.3, 36.5), (1.15, 37.3), (0.6, 37.8)], seg=10)
    for z, r in ((35.5, 1.22), (37.5, 1.22)):
        torus(k.brass, r, 0.14, at=(0, 0, z), seg=10, sides=4)
    lathe(k.roof, [(2.7, 38.4), (3.5, 38.5), (3.5, 38.8), (3.0, 39.3), (2.2, 40.6), (1.0, 41.8), (0.75, 42.0)], seg=10)
    for i in range(10):
        a = (i + 0.0) / 10 * TAU
        k.iron.tube([(math.cos(a) * r, math.sin(a) * r, z) for r, z in ((3.5, 38.7), (3.06, 39.3), (2.26, 40.6), (1.06, 41.8))], [0.09] * 4, sides=3)
    lathe(k.brass, [(0.8, 41.9), (0.95, 42.1), (0.6, 42.4), (0.62, 42.9), (0.2, 43.4), (0.1, 43.6)], seg=8)
    k.iron.box((0.14, 0.14, 3.0), at=(0, 0, 44.4))
    with k.put(T(0, 0, 45.0, rot=(0, 0, 35))):  # a fish for a weathervane
        slab(k.brass, [(-1.3, -0.1), (-0.5, 0.3), (0.5, 0.28), (1.3, 0.0), (0.5, -0.4), (-0.5, -0.36), (-1.3, -0.1), (-1.9, -0.6), (-1.75, 0.0), (-1.9, 0.6)][:6] , -0.09, 0.09)
        slab(k.brass, [(-1.1, -0.06), (-1.9, -0.55), (-1.7, 0.0), (-1.9, 0.5)], -0.08, 0.08)
    k.iron.box((1.5, 0.1, 0.1), at=(0, 0, 44.0))
    k.iron.box((0.1, 1.5, 0.1), at=(0, 0, 44.0))
    # the keeper's lean-to
    x0, x1, hy, h = -7.3, -4.4, 2.1, 4.2
    k.mortar.box((x1 - x0 + 0.5, 2 * hy - 0.2, 4.4), at=((x0 + x1) / 2 + 0.35, 0, 2.2))
    with k.put(T(x0, 0, 0, rot=(0, 0, 90))):
        courses(rng, (k.shade, k.stone, k.dark), (4, 2, 1), -hy, hy, 0.0, h, row=0.95, ln=1.6, y0=-0.3, y1=0.02, holes=[(-0.75, 0.75, 1.5, 3.3)])
        slab(k.lit, rect(-0.62, 0.62, 1.6, 3.2), -0.3, 0.0)
        for x in (-0.68, 0.68):
            k.oak.box((0.2, 0.3, 1.9), at=(x, 0.04, 2.4))
        for z in (1.5, 3.3):
            k.oak.box((1.7, 0.3, 0.2), at=(0, 0.05, z))
        k.oak.box((0.14, 0.2, 1.6), at=(0, 0.04, 2.4))
        for s in (-1, 1):
            slab(k.teal, rect(*sorted((s * 0.86, s * 1.5)), 1.5, 3.3), 0.06, 0.2)
        cbox(k.oak, (1.9, 0.6, 0.45), at=(0, 0.32, 1.2), c=0.05)
        bump(k.leaf, (0, 0.34, 1.4), (0.8, 0.26), 0.3, rng, seg=7)
        blooms(k.pink, (0, 0.36, 1.45), (0.7, 0.18), rng, n=4, r=0.15, z=(0.16, 0.3))
    for s in (-1, 1):
        with k.put(T(0, s * hy, 0, rot=(0, 0, 0 if s > 0 else 180)) @ MX(1 if s > 0 else -1)):
            courses(rng, (k.shade, k.stone, k.dark), (4, 2, 1), x0, x1, 0.0, 6.0, row=0.95, ln=1.6, y0=-0.3, y1=0.02, top=lambda x: h + (x - x0) * 0.62)
    for i in range(4):  # its slates, lapping
        t = i / 4
        xa, xb = x0 - 0.5 + 3.5 * t, x0 - 0.5 + 3.5 * (t + 0.25)
        ys = cuts(rng, -hy - 0.4, hy + 0.4, 0.95, 0.15)
        for a, b in zip(ys, ys[1:]):
            za, zb = 4.06 + 0.64 * 3.5 * t, 4.06 + 0.64 * 3.5 * (t + 0.25)
            k.navy.loft([[(x, y, z) for x, z in ((xa - 0.12, za + 0.12), (xb + 0.15, zb + 0.14), (xb + 0.15, zb + 0.3), (xa - 0.12, za + 0.32))] for y in (a + 0.03, b - 0.03)])
    cbox(k.brickish, (0.9, 0.9, 2.2), at=(-6.4, -1.0, 5.6), c=0.06)
    lathe(k.brickish, [(0.3, 6.6), (0.24, 7.3)], at=(-6.4, -1.0, 0), seg=6)
    return k.pieces()


# =============================================================================== the piers


def nail(piece, x, y, z, a=0.0):
    piece.loft([[(x + math.cos(a + i * TAU / 3) * 0.13, y + math.sin(a + i * TAU / 3) * 0.13, z - 0.04) for i in range(3)]], tip=(x, y, z + 0.06))


def pile(k, rng, x, y, top, r=0.46, bottom=-14.0, cap=True, barn=True, sides=7):
    """A pier pile, tarred where it's wet, with barnacles and weed at the waterline (z = -3)."""
    k.post.tube([(x, y, -2.2), (x + rng.uniform(-0.05, 0.05), y, top - 0.1), (x, y, top)], [r, r * 0.95, r * 0.72], sides=sides)
    k.wetwood.tube([(x, y, bottom), (x, y, -2.1)], [r * 1.06, r * 1.04], sides=sides)
    if barn:
        a = rng.uniform(0, TAU)
        barnacles(k.barn, [((x + math.cos(a) * r, y + math.sin(a) * r, -2.7), (math.cos(a), math.sin(a), 0.1))], rng, size=0.22, count=3, spread=0.3, seg=4)
        a += 2.5
        ribbon(k.weed, [(x + math.cos(a) * r, y + math.sin(a) * r, -2.4), (x + math.cos(a) * (r + 0.1), y + math.sin(a) * (r + 0.1), -3.2), (x + math.cos(a) * (r + 0.06), y + math.sin(a) * (r + 0.06), -4.2)], [0.2, 0.26, 0.08], (-math.sin(a), math.cos(a), 0), 0.07)


def deck_boards(k, rng, x0, x1, y0, y1, n, z=0.0, rough=0.28, split=None, nails=()):
    """Deck planks laid across, from x0 to x1, over y0..y1, with gaps, uneven ends and nails."""
    d = (y1 - y0) / n
    odd = {rng.randrange(1, n - 1), rng.randrange(1, n - 1)}
    for i in range(n):
        ya, yb = y0 + i * d + 0.05, y0 + (i + 1) * d - 0.05
        spans = [(x0, x1)]
        if split:
            m = split * (1 if i % 2 else -1) + rng.uniform(-0.4, 0.4)
            spans = [(x0, m - 0.04), (m + 0.04, x1)]
        for a, b in spans:
            ra = rng.uniform(-rough, rough) if a == x0 else 0
            rb = rng.uniform(-rough, rough) if b == x1 else 0
            sk = rng.uniform(-0.02, 0.02)
            p = k.planks_b if rng.random() < 0.26 else k.planks
            if i in odd:
                p = k.honey
            plate(p, [(a + ra, ya + sk), (b + rb, ya - sk), (b + rb, yb - sk), (a + ra, yb + sk)], z - 0.34, z - rng.uniform(0, 0.025), 0.05)
        for x in nails:
            nail(k.iron, x + rng.uniform(-0.04, 0.04), (ya + yb) / 2 + rng.uniform(-0.2, 0.2), z - 0.01, rng.uniform(0, 2))


def harbour_pier():
    """16 studs of pier running out along +Y from y = 0, 9.4 wide: planks on stringers on piles, a
    rail with a lantern on its left (-X), mooring posts on its right. The deck's top is z = 0, the
    water's surface z = -3."""
    rng = rng_for("HarbourPier")
    k = Kit(flag_c="dark")
    k.new("wetwood", "WetWood", "Wood", (70, 58, 50))
    k.new("lamp", "Lamp", "Neon", GLOW, neon_light={"range": 16, "brightness": 1.0})
    deck_boards(k, rng, -4.2, 4.2, 0.0, 16.0, 17, nails=(-3.5, 3.5))
    for x in (-3.5, 0.0, 3.5):
        k.oak.box((0.55, 15.94, 0.6), at=(x, 8.0, -0.66))
    for y in (4.0, 12.0):
        cbox(k.oak, (10.0, 0.6, 0.66), at=(0, y, -1.28), c=0.08)
        for s in (-1, 1):
            k.oak.box((0.34, 0.3, 8.8), at=(0, y + s * 0.42, -5.2), rot=(0, s * 44, 0))
            k.iron.box((0.5, 1.5, 0.12), at=(s * 4.3, y, -0.9))
    for y in (4.0, 12.0):
        pile(k, rng, -4.3, y, 3.5)
        pile(k, rng, 4.3, y, 2.1 if y < 8 else 1.6)
    # the rail: a post between the piles, two bars, a rope swag
    k.post.box((0.4, 0.4, 3.6), at=(-4.31, 8.0, 1.5))
    k.post.box((0.4, 0.4, 3.6), at=(-4.31, 0.6, 1.5))
    cbox(k.honey, (0.5, 15.92, 0.3), at=(-4.3, 8.0, 3.0), c=0.06)
    k.honey.box((0.24, 15.9, 0.36), at=(-4.3, 8.0, 1.7), rot=(0.4, 0, 0))
    # ropes round the mooring posts, one line coiled on the deck
    for y, z in ((4.0, 0.7), (4.0, 0.98), (12.0, 0.6), (12.0, 0.86), (12.0, 1.1)):
        torus(k.rope, 0.5, 0.13, at=(4.3, y, z), rot=(rng.uniform(-6, 6), rng.uniform(-6, 6), 0), seg=8, sides=4)
    k.rope.tube(spline([(4.2, 12.2, 0.9), (3.8, 12.9, 0.2), (3.4, 13.6, 0.1), (3.0, 14.2, 0.1)], 5), [0.12] * 6, sides=4)
    coil(k.rope, (2.9, 14.6, 0.0), 0.68, 2, 0.12)
    # the lantern
    k.iron.tube([(-4.3, 12.0, 3.3), (-4.3, 12.0, 6.2), (-4.3, 12.0, 6.6)], [0.16, 0.13, 0.1], sides=5)
    lathe(k.iron, [(0.54, 2.9), (0.52, 3.46), (0.24, 3.72)], at=(-4.3, 12.0, 0), seg=7)
    k.iron.tube([(-4.3, 12.0, 6.1), (-3.7, 12.0, 6.6), (-3.2, 12.0, 6.55)], [0.1, 0.1, 0.08], sides=4)
    k.iron.tube([(-4.3, 12.0, 5.5), (-3.8, 12.0, 5.8), (-3.6, 12.0, 6.55)], [0.07, 0.07, 0.06], sides=4)
    k.iron.box((0.09, 0.09, 0.3), at=(-3.3, 12.0, 6.42))
    lantern(k.iron, k.lamp, (-3.3, 12.0, 4.62), 0.96)
    return k.pieces()


def harbour_pier_end():
    """A 16 x 16 T-head for the end of a pier (y 0 to 16, deck |x| <= 8): a hoist, a bench, a ladder
    down to the water, lobster pots and a lifebuoy."""
    rng = rng_for("HarbourPierEnd")
    k = Kit(flag_c="dark", canvas="rope")
    k.new("wetwood", "WetWood", "Wood", (70, 58, 50))
    k.new("lamp", "Lamp", "Neon", GLOW, neon_light={"range": 18, "brightness": 1.0})
    deck_boards(k, rng, -8.0, 8.0, 0.0, 16.0, 17, split=1.6, nails=(-7.3, 0.4, 7.3))
    for x in (-7.2, -3.6, 0.0, 3.6, 7.2):
        k.oak.box((0.55, 15.9, 0.6), at=(x, 8.0, -0.66))
    for y in (3.4, 13.4):
        cbox(k.oak, (17.4, 0.6, 0.66), at=(0, y, -1.28), c=0.08)
        for s in (-1, 1):
            k.oak.box((0.34, 0.3, 9.6), at=(s * 4.2, y + 0.42, -5.2), rot=(0, 46, 0))
            k.oak.box((0.34, 0.3, 9.6), at=(s * 4.2, y - 0.42, -5.2), rot=(0, -46, 0))
    tops = {(-8.2, 3.4): 3.5, (8.2, 3.4): 1.9, (-8.2, 13.4): 3.5, (8.2, 13.4): 2.2, (0.0, 13.4): -0.9, (0.0, 3.4): -0.9}
    for (x, y), top in tops.items():
        pile(k, rng, x, y, top, r=0.5)
    for x in (-5.2, 5.6):  # along the sea edge
        pile(k, rng, x, 16.2, 1.9 if x > 0 else 3.5, r=0.46)
    # rails on the left and across part of the end
    for y in (8.4, 15.6):
        k.post.box((0.42, 0.42, 3.6), at=(-8.2, y, 1.5))
    cbox(k.honey, (0.5, 13.6, 0.3), at=(-8.2, 9.2, 3.0), c=0.06)
    k.honey.box((0.24, 13.4, 0.36), at=(-8.2, 9.2, 1.7))
    k.post.box((0.42, 0.42, 3.6), at=(-1.94, 16.2, 1.5))
    cbox(k.honey, (6.4, 0.5, 0.3), at=(-5.0, 16.2, 3.02), c=0.06)
    k.honey.box((6.2, 0.24, 0.36), at=(-5.0, 16.2, 1.72))
    for x, y, z in ((8.2, 3.4, 0.8), (8.2, 3.4, 1.06), (8.2, 13.4, 0.9), (8.2, 13.4, 1.18), (5.6, 16.2, 0.8), (5.6, 16.2, 1.06)):
        torus(k.rope, 0.54, 0.13, at=(x, y, z), rot=(rng.uniform(-6, 6), rng.uniform(-6, 6), 0), seg=8, sides=4)
    # the ladder
    for s in (-1, 1):
        k.post.box((0.26, 0.26, 10.2), at=(1.4 + s * 0.7, 16.32, -3.4))
    for i in range(8):
        k.post.box((1.4, 0.2, 0.24), at=(1.4, 16.32, 0.9 - i * 1.15))
    # the hoist: a post with braces, a boom, a block and tackle, a net of fish crates
    px, py = 4.6, 10.6
    cbox(k.oak, (2.6, 2.6, 0.5), at=(px, py, 0.22), c=0.08)
    k.oak.loft([sq(px, py, 0.48, 0.2), sq(px, py, 0.4, 8.6)])
    k.oak.loft([sq(px, py, 0.5, 8.4), sq(px, py, 0.62, 8.55), sq(px, py, 0.62, 8.8), sq(px, py, 0.3, 9.1)])
    for dx, dy in ((1, 0), (-1, 0), (0, -1)):
        k.oak.box((0.3, 0.3, 2.6), at=(px + dx * 0.95, py + dy * 0.95, 1.35), rot=(dy * 34, -dx * 34, 0))
    k.oak.tube([(px, py - 1.6, 6.0), (px, py, 6.5), (px, py + 7.6, 8.6)], [0.3, 0.36, 0.26], sides=5)
    k.rope.tube([(px, py, 8.7), (px, py + 7.2, 8.7)], [0.1, 0.1], sides=4)
    k.oak.box((0.26, 0.26, 2.6), at=(px, py + 1.3, 5.7), rot=(-52, 0, 0))
    for s in (-1, 1):
        lathe(k.iron, [(0.42, -0.08), (0.42, 0.08)], at=(px + s * 0.2, py + 7.2, 8.2), rot=(0, 90, 0), seg=8)
    k.iron.box((0.7, 0.2, 0.5), at=(px, py + 7.2, 8.45))
    k.rope.tube([(px, py + 7.2, 8.0), (px, py + 7.2, 4.6)], [0.1, 0.1], sides=4)
    k.iron.box((0.2, 0.2, 0.6), at=(px, py + 7.2, 4.4))
    crate(k, (px, py + 7.2, 1.6), 2.0, rot=(0, 3, 24))
    for sx, sy in ((-0.9, -0.4), (0.9, 0.4), (-0.4, 0.9), (0.4, -0.9)):
        k.rope.tube([(px, py + 7.2, 4.3), (px + sx * 1.15, py + 7.2 + sy * 1.15, 3.55), (px + sx * 1.1, py + 7.2 + sy * 1.1, 1.6)], [0.07, 0.07, 0.07], sides=3)
    lathe(k.oak, [(0.36, -0.9), (0.36, 0.9)], at=(px - 0.62, py, 2.5), rot=(0, 90, 0), seg=7)
    lathe(k.rope, [(0.44, -0.6), (0.44, 0.0)], at=(px - 0.8, py, 2.5), rot=(0, 90, 0), seg=8)
    k.iron.tube([(px - 1.5, py, 2.5), (px - 1.62, py, 2.5), (px - 1.62, py, 3.1), (px - 2.0, py, 3.1)], [0.09] * 4, sides=4)
    # a bench facing the sea
    with k.put(T(-5.0, 11.6, 0)):
        for i in range(2):
            cbox(k.honey, (4.6, 0.62, 0.18), at=(0, i * 0.7, 1.5), c=0.04)
        cbox(k.honey, (4.6, 0.18, 0.8), at=(0, -0.48, 2.55), c=0.04, rot=(8, 0, 0))
        for s in (-1, 1):
            k.oak.box((0.34, 1.5, 0.24), at=(s * 1.8, 0.3, 1.32))
            k.oak.box((0.34, 0.34, 1.4), at=(s * 1.8, 0.9, 0.7))
            k.oak.box((0.34, 0.34, 2.9), at=(s * 1.8, -0.44, 1.45), rot=(5, 0, 0))
    # lobster pots, a coil of rope, a bucket
    pots(k, rng, T(-5.6, 5.4, 0, rot=(0, 0, 14)), 3)
    coil(k.rope, (5.9, 5.0, 0.0), 0.8, 3, 0.14, seg=9)
    lathe(k.honey, [(0.42, 0), (0.56, 0.9), (0.46, 0.9), (0.4, 0.5)], at=(-2.4, 6.2, 0), seg=8)
    # a lamp and a lifebuoy on the corner pile
    k.iron.tube([(-8.2, 13.4, 3.3), (-8.2, 13.4, 6.2), (-8.2, 13.4, 6.6)], [0.16, 0.13, 0.1], sides=5)
    lathe(k.iron, [(0.58, 2.9), (0.56, 3.46), (0.24, 3.72)], at=(-8.2, 13.4, 0), seg=7)
    k.iron.tube([(-8.2, 13.4, 6.1), (-7.6, 13.4, 6.6), (-7.1, 13.4, 6.55)], [0.1, 0.1, 0.08], sides=4)
    k.iron.box((0.09, 0.09, 0.3), at=(-7.2, 13.4, 6.42))
    lantern(k.iron, k.lamp, (-7.2, 13.4, 4.62), 0.96)
    lifebuoy(k, T(-7.7, 8.4, 1.6, rot=(0, 0, -90)) , 0.8)
    return k.pieces()


def pots(k, rng, m, n):
    """Lobster pots: half-round cages of slats and net, stacked; about 2.2 long and 1.3 tall each."""
    spots = [((0, 0, 0), 4), ((1.9, 0.3, 0), -8), ((0.9, 0.1, 1.3), 10)][:n]
    with k.put(m):
        for (x, y, z), turn in spots:
            with k.put(T(x, y, z, rot=(0, 0, turn))):
                k.planks_b.box((1.7, 2.3, 0.16), at=(0, 0, 0.1))
                for yy in (-1.05, 0.0, 1.05):
                    k.planks_b.tube([(-0.78, yy, 0.1), (-0.72, yy, 0.8), (-0.38, yy, 1.22), (0.38, yy, 1.22), (0.72, yy, 0.8), (0.78, yy, 0.1)], [0.1] * 6, sides=4)
                for a in (-0.78, -0.46, 0.0, 0.46, 0.78):
                    zz = {0.78: 0.6, 0.46: 1.12, 0.0: 1.3}[abs(a)]
                    k.planks_b.box((0.18, 2.3, 0.12), at=(a * (1.0 if abs(a) > 0.5 else 1.0), 0, zz))
                k.net.loft([[(px, yy, pz) for px, pz in ((-0.66, 0.2), (-0.62, 0.76), (-0.32, 1.12), (0.32, 1.12), (0.62, 0.76), (0.66, 0.2))] for yy in (-1.0, 1.0)])
                lathe(k.rope, [(0.34, 0.0), (0.2, -0.3)], at=(0, 1.12, 0.62), rot=(-90, 0, 0), seg=7)
        k.rope.tube(spline([(1.6, 1.4, 0.9), (2.2, 1.9, 0.2), (2.8, 1.6, 0.12), (3.0, 1.0, 0.12)], 5), [0.09] * 6, sides=4)
        k.orange.ball(0.3, at=(3.0, 0.8, 0.28), subdiv=1)


# =============================================================================== boats


def between(table, y):
    """A row of `table` [(y, a, b, ...)] interpolated at y."""
    if y <= table[0][0]:
        return table[0][1:]
    for p, q in zip(table, table[1:]):
        if y <= q[0]:
            t = (y - p[0]) / (q[0] - p[0])
            return tuple(a + (b - a) * t for a, b in zip(p[1:], q[1:]))
    return table[-1][1:]


def strake(piece, pts, w, h):
    """A rail or a wale swept along points: w across (x), h tall, its ends square."""
    rings = []
    n = len(pts)
    for i, (x, y, z) in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        d = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        nx, ny = -d.y * w / 2, d.x * w / 2
        rings.append([(x + nx, y + ny, z - h / 2), (x - nx, y - ny, z - h / 2), (x - nx, y - ny, z + h / 2), (x + nx, y + ny, z + h / 2)])
    return piece.loft(rings)


def sheet(piece, f, nu, nv, off):
    """A closed cloth: f(u, v) is its middle (u across, v down, 0..1), `off` half its thickness as a
    vector."""
    off = Vector(off)
    bm = piece.bm
    vs = [[[bm.verts.new(Vector(f(i / nu, j / nv)) + off * s) for i in range(nu + 1)] for j in range(nv + 1)] for s in (1, -1)]
    for g in vs:
        for j in range(nv):
            for i in range(nu):
                bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    edge = [(0, i) for i in range(nu)] + [(j, nu) for j in range(nv)] + [(nv, i) for i in range(nu, 0, -1)] + [(j, 0) for j in range(nv, 0, -1)]
    for (j0, i0), (j1, i1) in zip(edge, edge[1:] + edge[:1]):
        bm.faces.new((vs[0][j0][i0], vs[1][j0][i0], vs[1][j1][i1], vs[0][j1][i1]))


def facets(f, nu, nv):
    """The surface sheet() really makes of f: flat between its nodes. Paint and patches are laid on
    this, so the sail doesn't bulge through them."""

    def g(u, v):
        i, j = min(nu - 1, max(0, int(u * nu))), min(nv - 1, max(0, int(v * nv)))
        a, b = u * nu - i, v * nv - j
        p, q, r, t = (Vector(f((i + x) / nu, (j + y) / nv)) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)))
        return p.lerp(q, a).lerp(r.lerp(t, a), b)

    return g


def on_sail(piece, f, path, half, off, closed=False):
    """A painted line on a sail: path of (u, v), `half` its half-width as (du, dv)."""
    off = Vector(off)
    n = len(path)
    rings = []
    for i, (u, v) in enumerate(path):
        a, b = path[max(0, i - 1)], path[min(n - 1, i + 1)]
        d = Vector((b[0] - a[0], (b[1] - a[1]))).normalized()
        du, dv = -d.y * half[0], d.x * half[1]
        p, q = Vector(f(u + du, v + dv)), Vector(f(u - du, v - dv))
        rings.append([tuple(p + off), tuple(q + off), tuple(q - off), tuple(p - off)])
    piece.loft(rings)


def patch(piece, f, u0, u1, v0, v1, off):
    """A patch sewn over both sides of a sail, following its curve."""
    sheet(piece, lambda u, v: f(u0 + (u1 - u0) * u, v0 + (v1 - v0) * v + 0.02 * (u - 0.5)), 2, 2, off)


def square_sail(y, zt, zb, wt, wb, belly):
    """A square sail's surface: bellied forward, its foot cut in a curve."""

    def f(u, v):
        k = math.sin(math.pi * u) ** 0.8 * math.sin(math.pi * (0.1 + 0.82 * v)) if 0 < u < 1 else 0.0
        x = (2 * u - 1) * (wt + (wb - wt) * v)
        return (x, y + belly * k, zt + (zb - zt) * v + 0.9 * math.sin(math.pi * u) * v * v)

    return f


def furled(sail, rope, y, z, hw, r=0.42):
    """A sail rolled up along its yard, tied every couple of studs."""
    n = 7
    pts = [((2 * i / n - 1) * hw, y, z + (0.1 if i % 2 else -0.08)) for i in range(n + 1)]
    sail.tube(pts, [r * (0.55 if i in (0, n) else 0.85 + 0.3 * (i % 2)) for i in range(n + 1)], sides=6)
    for i in range(1, n):
        torus(rope, r * 1.05, 0.08, at=((2 * i / n - 1) * hw, y, z), rot=(0, 90, 0), seg=6, sides=3)


def line(piece, a, b, r=0.08, sides=3):
    piece.tube([a, b], [r, r], sides=sides)


def shrouds(rope, x0, y0, z0, x1, z1, spread, n=3, rats=4):
    """Shrouds from the rail (x0, y0 +- spread, z0) up to a mast top (x1, y0, z1), with ratlines."""
    for i in range(n):
        y = y0 + spread * (2 * i / (n - 1) - 1)
        line(rope, (x0, y, z0), (x1, y0 + (y - y0) * 0.16, z1), 0.085)
    for j in range(1, rats + 1):
        t = j / (rats + 1.3)
        x, z, k = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t, 1 - 0.84 * t
        line(rope, (x, y0 - spread * k * 1.04, z), (x, y0 + spread * k * 1.04, z), 0.06)


def arch_pts_at(x, w, z0, spring):
    return [(x + px, pz) for px, pz in arch_pts(w, z0, spring, 5)]


def gull(k, m):
    """A sitting seagull, about 1.1 long, looking along +Y."""
    with k.put(m):
        k.white.loft([[(math.cos(a) * w, y, 0.42 + z + math.sin(a) * h) for a in [i / 6 * TAU for i in range(6)]] for y, w, h, z in ((-0.5, 0.08, 0.06, 0.1), (-0.2, 0.26, 0.24, 0.02), (0.14, 0.28, 0.3, 0.0), (0.36, 0.14, 0.2, 0.14))])
        k.white.ball(0.2, at=(0, 0.36, 0.82), subdiv=1)
        for s in (-1, 1):
            k.grey.loft([[(s * 0.26, 0.2, 0.5), (s * 0.32, 0.0, 0.66), (s * 0.3, 0.1, 0.36)]], tip=(s * 0.1, -0.75, 0.5))
            k.orange.box((0.06, 0.06, 0.3), at=(s * 0.1, 0.05, 0.1))
        k.orange.loft([[(-0.06, 0.5, 0.78), (0.06, 0.5, 0.78), (0, 0.5, 0.88)]], tip=(0, 0.74, 0.76))


def fish_body(k, m, s=1.0, color="fish"):
    """A fat fish lying along Y, about 1.1 s long."""
    p = getattr(k, color)
    rings = []
    for y, w, h in ((0.5, 0.06, 0.07), (0.3, 0.16, 0.16), (0.0, 0.2, 0.18), (-0.3, 0.1, 0.1)):
        rings.append([tuple(m @ Vector((x * w * s, y * s, z * h * s))) for x, z in ((-1, 0), (0, 1), (1, 0), (0, -1))])
    p.loft(rings)
    p.loft([[tuple(m @ Vector((x * s, y * s, z * s))) for x, y, z in ((-0.04, -0.28, 0.0), (0.04, -0.28, 0.0), (0.2, -0.56, 0.03), (-0.2, -0.56, 0.03))], [tuple(m @ Vector((x * s, y * s, z * s))) for x, y, z in ((-0.04, -0.28, 0.1), (0.04, -0.28, 0.1), (0.2, -0.56, 0.1), (-0.2, -0.56, 0.1))]])


def fish_crate(k, rng, m, fish=4):
    """An open crate of fish on ice, 1.9 x 1.3 x 0.75."""
    with k.put(m):
        for s in (-1, 1):
            k.planks.box((1.9, 0.12, 0.6), at=(0, s * 0.6, 0.36))
            k.planks.box((0.12, 1.1, 0.6), at=(s * 0.88, 0, 0.36))
        k.planks.box((1.8, 1.2, 0.12), at=(0, 0, 0.1))
        k.white.box((1.66, 1.06, 0.3), at=(0, 0, 0.3))
        for i in range(fish):
            fish_body(k, T(-0.62 + i * 0.42, rng.uniform(-0.08, 0.08), 0.55, rot=(0, 0, rng.uniform(-14, 14) + (180 if i % 2 else 0))), 0.9, "fish" if i % 3 else "orange")


SHIP = [  # y, half-width at the deck, at the wale, at the waterline, at the bilge, keel depth
    (-23.6, 5.0, 5.4, 4.2, 1.6, -1.4),
    (-20.0, 6.1, 6.6, 5.7, 3.0, -2.8),
    (-13.0, 6.9, 7.4, 6.9, 4.6, -3.4),
    (-3.0, 7.1, 7.5, 7.2, 5.0, -3.5),
    (6.0, 6.9, 7.3, 6.8, 4.4, -3.5),
    (12.0, 6.1, 6.3, 5.6, 3.2, -3.2),
    (17.0, 4.4, 4.4, 3.6, 1.8, -2.6),
    (20.6, 2.5, 2.3, 1.7, 0.8, -1.8),
]
DECK = 3.6
QDECK = 7.2
FDECK = 6.3


def ship_side(y, z):
    """The hull's half-width at (y, z), between the waterline and the deck."""
    wd, wm, ww, wb, zk = between(SHIP, y)
    if z >= 1.6:
        return wm + (wd - wm) * (z - 1.6) / (DECK - 1.6)
    return ww + (wm - ww) * max(0.0, z) / 1.6


def _ship_hull(k, rng):
    hull, band = k.hull, k.band
    ys = [s[0] for s in SHIP]
    # the hull, solid up to the deck, with wales and a painted band along its sides
    hull.loft([[(-wd, y, DECK), (-wm, y, 1.6), (-ww, y, -0.1), (-wb, y, zk * 0.66), (0, y + 0.1 * (y < -12), zk), (wb, y, zk * 0.66), (ww, y, -0.1), (wm, y, 1.6), (wd, y, DECK)] for y, wd, wm, ww, wb, zk in SHIP], tip=(0, 23.0, 2.6))
    for s in (-1, 1):
        for z, w, h in ((3.5, 0.5, 0.36), (1.55, 0.44, 0.34), (0.45, 0.36, 0.26)):
            strake(k.oak, [(s * (ship_side(y, z) + 0.06), y, z) for y in ys] + [(s * 0.25, 22.7 + (z - 2.6) * 0.1, z)], w, h)
        rows = [[(s * (ship_side(y, 1.85) + 0.05), y, 1.8), (s * (ship_side(y, 3.2) + 0.05), y, 3.24), (s * (ship_side(y, 3.2) - 0.4), y, 3.24), (s * (ship_side(y, 1.85) - 0.4), y, 1.8)] for y in [-23.56, *ys[1:]]]
        band.loft(rows + [[(s * 0.78, 22.35, 1.8), (s * 0.78, 22.45, 3.2), (s * 0.04, 22.3, 3.2), (s * 0.04, 22.2, 1.8)]])
        for z in (2.5, 1.0):  # planks across the lower stern
            if s > 0:
                k.oak.box((2 * ship_side(-23.6, z) - 0.2, 0.3, 0.26), at=(0, -23.62, z))
    # the sterncastle and the forecastle, each a solid stepped in from the hull, with a painted stripe
    aft = [(-24.2, 4.9, 4.5), (-20.0, 5.9, 5.4), (-13.0, 6.7, 6.2), (-8.6, 6.85, 6.4)]
    fore = [(11.4, 6.05, 5.9), (15.0, 4.95, 4.9), (18.5, 3.3, 3.35), (21.4, 1.6, 1.7)]
    hull.loft([[(-a, y, 3.2), (a, y, 3.2), (b, y, QDECK - 0.1), (-b, y, QDECK - 0.1)] for y, a, b in aft])
    hull.loft([[(-a, y, 3.2), (a, y, 3.2), (b, y, FDECK - 0.1), (-b, y, FDECK - 0.1)] for y, a, b in fore], tip=(0, 23.6, 5.4))
    for tab, z1 in ((aft, QDECK), (fore, FDECK)):
        for s in (-1, 1):
            rows = []
            for y, a, b in tab:
                za, zb = z1 - 1.25, z1 - 0.55
                fa, fb = a + (b - a) * (za - 3.2) / (z1 - 3.2), a + (b - a) * (zb - 3.2) / (z1 - 3.2)
                y += -0.06 if y == tab[0][0] else 0.06 if y == tab[-1][0] else 0.0
                rows.append([(s * (fa + 0.07), y, za), (s * (fb + 0.07), y, zb), (s * (fb - 0.3), y, zb), (s * (fa - 0.3), y, za)])
            band.loft(rows)

    # the decks: long planks laid fore and aft
    def planking(y0, y1, z, width, n):
        m = [y0, y0 + (y1 - y0) / 3, y0 + (y1 - y0) * 2 / 3, y1]
        for i in range(n):
            u0, u1 = 2 * i / n - 1, 2 * (i + 1) / n - 1
            k.deckw.loft([[(width(y) * u0 + 0.03, y, z - 0.2), (width(y) * u1 - 0.03, y, z - 0.2), (width(y) * u1 - 0.03, y, z), (width(y) * u0 + 0.03, y, z)] for y in m])

    planking(-8.6, 11.4, DECK + 0.14, lambda y: ship_side(y, DECK) - 0.35, 11)
    planking(-24.0, -8.7, QDECK, lambda y: between(aft, y)[1] - 0.25, 9)
    planking(11.5, 21.2, FDECK, lambda y: between(fore, y)[1] - 0.2, 7)
    # bulwarks and rails
    for s in (-1, 1):
        rows = []
        for y in [-8.8, -3.0, 2.0, 6.0, 11.6]:
            w = ship_side(y, DECK)
            rows.append([(s * (w - 0.02), y, DECK - 0.2), (s * (w - 0.08), y, 5.1), (s * (w - 0.4), y, 5.1), (s * (w - 0.4), y, DECK - 0.2)])
        hull.loft(rows)
        strake(k.honey, [(s * (ship_side(y, DECK) - 0.24), y, 5.2) for y in (-8.5, -3.0, 2.0, 6.0, 11.4)], 0.66, 0.24)
        for tab, z, h in ((aft, QDECK, 1.5), (fore, FDECK, 1.3)):
            pts = [(s * (b - 0.18), y, z + h) for y, a, b in tab]
            if tab is fore:
                pts.append((s * 0.4, 23.1, z + h + 0.1))
            strake(k.honey, pts, 0.5, 0.24)
            n = 9 if tab is aft else 6
            for i in range(n):
                y = tab[0][0] + 0.3 + (tab[-1][0] - tab[0][0] - 0.6) * i / (n - 1)
                k.honey.box((0.24, 0.24, h + 0.1), at=(s * (between(tab, y)[1] - 0.18), y, z + h / 2 - 0.05))
    # rails across the breaks of the decks, either side of the way up
    for y, z, w, h, gap in ((-8.75, QDECK, 6.1, 1.5, (3.7, 6.1)), (11.74, FDECK, 5.6, 1.3, (3.4, 5.6))):
        a = gap[0]
        k.honey.box((2 * a, 0.34, 0.22), at=(0, y, z + h))
        for i in range(7):
            k.honey.box((0.22, 0.22, h), at=((i / 3 - 1) * (a - 0.15), y, z + h / 2 - 0.08))


def _ship_stern(k):
    """The bulkhead under the quarterdeck, the steps, the transom with its lit windows, the rudder."""
    yb = -8.6
    cbox(k.honey, (13.2, 0.3, 0.4), at=(0, yb + 0.06, QDECK - 0.26), c=0.05)
    slab(k.oak, rect(-1.0, 1.0, DECK + 0.1, DECK + 2.9), yb - 0.1, yb + 0.16)
    slab(k.teal, rect(-0.82, 0.82, DECK + 0.1, DECK + 2.7), yb, yb + 0.24)
    k.gold2.ball(0.12, at=(0.55, yb + 0.3, DECK + 1.3), subdiv=1)
    for s in (-1, 1):
        x = s * 2.4
        slab(k.lit, rect(x - 0.55, x + 0.55, DECK + 1.1, DECK + 2.5), yb - 0.1, yb + 0.12)
        for dx in (-0.6, 0.0, 0.6):
            k.oak.box((0.16, 0.3, 1.7), at=(x + dx, yb + 0.06, DECK + 1.8))
        for z in (DECK + 1.05, DECK + 1.8, DECK + 2.55):
            k.oak.box((1.36, 0.32, 0.16), at=(x, yb + 0.07, z))
        for i in range(4):  # steps
            cbox(k.honey, (1.9, 0.75, 0.26), at=(s * 4.9, yb + 0.45 + i * 0.72, QDECK - 0.75 - i * 0.82), c=0.05)
            cbox(k.honey, (1.7, 0.75, 0.24), at=(s * 4.5, 11.0 - i * 0.66, FDECK - 0.6 - i * 0.62), c=0.05)
        for e in (-1, 1):
            k.oak.box((0.18, 0.5, 4.3), at=(s * 4.9 + e * 1.0, yb + 1.7, QDECK - 2.1), rot=(41, 0, 0))
    with k.put(T(0, -24.2, 0, rot=(0, 0, 180))):
        slab(k.oak, [(-5.3, 3.4), (5.3, 3.4), (4.9, 7.4), (3.0, 8.6), (0, 9.2), (-3.0, 8.6), (-4.9, 7.4)], -0.3, 0.3)
        slab(k.band, [(-4.6, 7.2), (4.6, 7.2), (2.8, 8.3), (0, 8.85), (-2.8, 8.3)], 0.1, 0.42)
        for i in range(5):
            x = (i - 2) * 1.86
            slab(k.lit, arch_pts_at(x, 0.62, 4.5, 5.9), 0.1, 0.38)
            k.oak.box((0.14, 0.2, 2.0), at=(x, 0.38, 5.4))
            k.oak.box((1.2, 0.22, 0.14), at=(x, 0.38, 5.3))
        for i in range(6):
            lathe(k.gold2, [(0.22, 4.1), (0.26, 4.4), (0.16, 4.6), (0.16, 6.2), (0.28, 6.5), (0.28, 6.7)], at=((i - 2.5) * 1.86, 0.36, 0), seg=5)
        for z, w, h in ((3.75, 10.7, 0.34), (6.95, 9.8, 0.34)):
            cbox(k.gold2, (w, 0.4, h), at=(0, 0.36, z), c=0.06)
        anchor_relief(k.gold2, T(0, 0.42, 7.95, s=0.5))
        for s in (-1, 1):  # scrolls
            torus(k.gold2, 0.42, 0.14, at=(s * 2.6, 0.46, 7.75), rot=(90, 0, 0), seg=8, sides=4)
            k.gold2.tube([(s * 2.2, 0.46, 7.6), (s * 1.6, 0.46, 7.7), (s * 1.1, 0.46, 8.1)], [0.16, 0.14, 0.06], sides=4)
            k.gold2.ball(0.5, at=(s * 5.1, 0.1, 7.3), subdiv=1)
    for x in (-2.6, 2.6):
        k.iron.tube([(x, -24.1, 8.2), (x, -24.8, 9.0), (x, -24.8, 9.4)], [0.12, 0.1, 0.1], sides=4)
        lantern(k.iron, k.lamp, (x, -24.8, 9.4), 1.1)
    prism(k.oak, [(-25.0, 4.0), (-24.3, 4.0), (-24.2, -2.6), (-26.2, -2.6), (-26.2, -0.6), (-25.2, 1.0)], -0.3, 0.3)


def _ship_bow(k):
    """Stem, bowsprit, a gilded sea horse for a figurehead, anchors at the catheads."""
    k.oak.loft([[(x * w, y + dy, z) for x, dy in ((-1, 0), (1, 0), (0.7, 1.0), (-0.7, 1.0))] for y, z, w in ((20.4, -2.2, 0.36), (22.2, 0.4, 0.36), (23.1, 3.0, 0.36), (23.6, 5.4, 0.36), (24.4, 6.8, 0.3))])
    k.mast.tube([(0, 18.0, 6.4), (0, 24.0, 8.5), (0, 34.0, 12.2)], [0.5, 0.48, 0.24], sides=7)
    g = k.gold2
    g.tube([(0, 24.0, 2.2), (0, 24.9, 2.6), (0, 25.6, 3.4), (0, 25.7, 4.4), (0, 25.4, 5.4), (0, 25.7, 6.2), (0, 26.3, 6.4)], [0.12, 0.24, 0.42, 0.62, 0.5, 0.46, 0.4], sides=7)
    g.tube([(0, 26.1, 6.4), (0, 26.8, 6.1), (0, 27.4, 5.9)], [0.36, 0.24, 0.22], sides=6)
    g.tube([(0, 24.0, 2.2), (0, 24.0, 1.7), (0, 24.5, 1.5), (0, 24.8, 1.9)], [0.12, 0.14, 0.14, 0.08], sides=5)
    for y, z in ((25.5, 6.75), (25.05, 6.2), (24.85, 5.4), (25.1, 4.5)):  # its crest
        g.loft([[(x, y + dy, z + dz) for x, dy, dz in ((-0.12, 0.3, -0.25), (0.12, 0.3, -0.25), (0.12, 0.45, 0.25), (-0.12, 0.45, 0.25))]], tip=(0, y - 0.5, z + 0.35))
    for s in (-1, 1):
        g.loft([[(s * 0.4, 25.2, 4.2), (s * 0.4, 25.8, 4.8), (s * 0.5, 25.4, 5.0)]], tip=(s * 1.4, 24.6, 5.2))
        k.hole.ball(0.1, at=(s * 0.36, 26.35, 6.6), subdiv=1)
        cbox(k.oak, (0.4, 2.4, 0.4), at=(s * 4.4, 17.6, 5.5), rot=(0, 0, -s * 62), c=0.05)
        line(k.rig, (s * 5.2, 18.0, 5.4), (s * 5.2, 18.0, 4.0), 0.12)
        anchor_relief(k.iron, T(s * 5.2, 18.0, 2.5, rot=(0, 0, -s * 50), s=1.15), y0=-0.12, y1=0.14, c=0.0)


def _ship_guns(k):
    for s in (-1, 1):
        for y in (-6.2, -1.4, 3.4, 8.2):  # gunports: red lids up, muzzles out
            with k.put(T(s * ship_side(y, 2.5), y, 2.52, rot=(0, 0, -90 * s))):
                k.hole.box((1.2, 0.3, 1.1), at=(0, 0.0, 0))
                for zz in (-0.64, 0.64):
                    k.gold2.box((1.6, 0.4, 0.2), at=(0, 0.06, zz))
                for xx in (-0.7, 0.7):
                    k.gold2.box((0.2, 0.36, 1.1), at=(xx, 0.06, 0))
                k.lid.box((1.4, 0.16, 1.2), at=(0, 0.75, 1.0), rot=(62, 0, 0))
                lathe(k.iron, [(0.34, -0.2), (0.28, 0.9), (0.36, 0.96), (0.36, 1.12), (0.2, 1.12)], rot=(-90, 0, 0), seg=7)
    for s, y in ((-1, 6.4), (1, -3.4)):  # two deck cannons
        with k.put(T(s * 5.0, y, DECK + 0.14, rot=(0, 0, -90 * s))):
            cbox(k.oak, (1.0, 2.0, 0.5), at=(0, -0.2, 0.55), c=0.06)
            for x in (-0.6, 0.6):
                for yy in (-0.9, 0.5):
                    lathe(k.oak, [(0.32, -0.1), (0.32, 0.1)], at=(x, yy, 0.32), rot=(0, 90, 0), seg=6)
            lathe(k.iron, [(0.2, -1.5), (0.44, -1.2), (0.36, 0.2), (0.28, 1.2), (0.36, 1.3), (0.36, 1.5), (0.2, 1.5)], at=(0, 0, 1.1), rot=(-88, 0, 0), seg=7)


def _ship_rig(k):
    masts = [(9.0, DECK, 17.0, 31.0), (-1.0, DECK, 20.0, 39.6), (-14.6, QDECK, 18.5, 29.0)]
    for i, (y, z0, zt, z1) in enumerate(masts):
        k.mast.tube([(0, y, z0 - 0.5), (0, y, zt + 1.2)], [0.78 - 0.14 * (i == 2), 0.58], sides=8)
        k.mast.tube([(0, y + 0.75, zt - 1.6), (0, y + 0.75, z1 - 1.2), (0, y + 0.75, z1)], [0.42, 0.26, 0.14], sides=6)
        lathe(k.oak, [(0.9, z0 - 0.1), (1.1, z0 + 0.15), (0.86, z0 + 0.5)], at=(0, y, 0), seg=8)
        for z in (z0 + 3.5, z0 + 7.5):
            lathe(k.iron, [(0.82, z), (0.82, z + 0.3)], at=(0, y, 0), seg=8)
        if i != 1:
            cbox(k.oak, (3.2, 2.8, 0.24), at=(0, y + 0.3, zt - 1.2), c=0.06)
        cbox(k.oak, (1.4, 2.2, 0.34), at=(0, y + 0.4, zt + 1.1), c=0.06)
        k.gold2.ball(0.3, at=(0, y + 0.75, z1 + 0.1), subdiv=1)
    # the crow's nest
    zt = 20.0
    lathe(k.oak, [(0.7, zt - 2.2), (1.7, zt - 1.2), (1.9, zt - 1.2), (2.05, zt + 0.9), (1.8, zt + 0.9), (1.7, zt - 0.9)], at=(0, -0.7, 0), seg=10)
    for z, r in ((zt - 0.7, 1.98), (zt + 0.5, 2.08)):
        lathe(k.iron, [(r, z), (r + 0.02, z + 0.22)], at=(0, -0.7, 0), seg=10)

    def yard(y, z, hw, r=0.3):
        k.mast.tube([(-hw, y, z), (-hw * 0.4, y, z), (hw * 0.4, y, z), (hw, y, z)], [r * 0.5, r, r, r * 0.5], sides=6)
        k.iron.box((0.44, 0.8, 0.44), at=(0, y - 0.45, z))

    # (she lies at a pier: her yards stay within 9 of her keel)
    for y, zt, zb, wt, wb, belly, marks in (
        (0.35, 18.2, 8.6, 7.8, 8.2, 2.5, ((k.patch, 0.06, 0.18, 0.52, 0.72), (k.red, 0.82, 0.94, 0.27, 0.47))),
        (1.35, 31.0, 21.6, 5.6, 7.2, 2.1, ((k.patch, 0.62, 0.78, 0.06, 0.22),)),
        (10.35, 25.6, 17.4, 4.9, 6.4, 1.9, ((k.patch, 0.22, 0.38, 0.05, 0.22),)),
    ):
        yard(y - 0.35, zt + 0.1, wt + 0.6)
        f = square_sail(y, zt - 0.12, zb, wt, wb, belly)
        sheet(k.canvas, f, 5, 4, (0, 0.08, 0))
        f = facets(f, 5, 4)
        for i in range(6):  # lacings round the yard
            u = (i + 0.5) / 6
            k.rig.box((0.14, 0.8, 0.8), at=((2 * u - 1) * wt, y - 0.3, zt + 0.06))
        for u, sgn in ((0.0, -1), (1.0, 1)):  # sheets
            line(k.rig, f(u, 1.0), (sgn * 6.6, y - 4.5, 5.3), 0.07)
        for p, u0, u1, v0, v1 in marks:
            patch(p, f, u0, u1, v0, v1, (0, 0.22, 0))
        if zt > 20:  # a broad red band across each topsail
            sheet(k.red, lambda u, v, f=f: f(0.008 + 0.984 * u, 0.5 + 0.25 * v), 5, 1, (0, 0.15, 0))
        else:  # the merchant's anchor on the main course
            for path, half in (([(0.5, 0.3), (0.5, 0.5), (0.5, 0.75), (0.5, 0.86)], (0.018, 0.02)), ([(0.42, 0.43), (0.58, 0.43)], (0.02, 0.02)), ([(0.33, 0.62), (0.365, 0.74), (0.4, 0.8), (0.5, 0.86), (0.6, 0.8), (0.635, 0.74), (0.67, 0.62)], (0.02, 0.026)), ([(0.5, 0.18), (0.545, 0.21), (0.545, 0.27), (0.5, 0.31), (0.455, 0.27), (0.455, 0.21), (0.5, 0.18)], (0.012, 0.014))):
                on_sail(k.band, f, path, half, (0, 0.2, 0))
            for s, u in ((-1, 0.33), (1, 0.67)):
                k.band.loft([[tuple(Vector(f(u + s * du, v)) + Vector((0, e * 0.2, 0))) for du, v in ((-0.05, 0.68), (0.045, 0.66), (0.0, 0.54))] for e in (-1, 1)])
    yard(9.9, 15.6, 7.6)
    furled(k.canvas, k.rig, 10.15, 15.1, 6.9)
    yard(-13.6, 22.6, 5.0, 0.24)
    furled(k.canvas, k.rig, -13.4, 22.2, 4.5, 0.34)
    # the mizzen's gaff sail
    k.mast.tube([(0, -15.2, 9.2), (0, -25.4, 9.9)], [0.26, 0.18], sides=6)
    k.mast.tube([(0, -15.2, 17.0), (0, -22.4, 20.4)], [0.24, 0.14], sides=6)

    def spanker(u, v):
        p = Vector((0, -15.4, 16.7)).lerp(Vector((0, -22.0, 19.8)), u).lerp(Vector((0, -15.4, 9.6)).lerp(Vector((0, -24.8, 10.2)), u), v)
        p.x = 1.1 * math.sin(math.pi * u) * math.sin(math.pi * v)
        return p

    sheet(k.canvas, spanker, 4, 3, (0.08, 0, 0))
    patch(k.patch, facets(spanker, 4, 3), 0.52, 0.73, 0.36, 0.64, (0.18, 0, 0))

    # jibs: one set, one furled on the bowsprit
    def jib(u, v):
        top, tack, clew = Vector((0, 10.6, 24.0)), Vector((0, 32.0, 11.8)), Vector((0.0, 13.6, 10.2))
        p = top.lerp(tack, v).lerp(top.lerp(clew, v), u)
        p.x = 1.2 * math.sin(math.pi * u) * math.sin(math.pi * min(1.0, v * 0.9 + 0.05))
        return p

    sheet(k.canvas, jib, 3, 4, (0.08, 0, 0))
    patch(k.red, facets(jib, 3, 4), 0.36, 0.64, 0.54, 0.72, (0.2, 0, 0))
    k.canvas.tube([(0, 25.0, 9.5), (0, 27.0, 10.3), (0, 29.0, 10.9), (0, 31.0, 11.6)], [0.16, 0.42, 0.36, 0.14], sides=6)
    for a, b in (((0, 9.75, 30.4), (0, 33.8, 12.2)), ((0, -0.25, 37.6), (0, 9.2, 18.0)), ((0, -13.8, 28.0), (0, -0.6, 19.0)), ((0, 9.0, 17.4), (0, 24.2, 8.8)), ((0, -22.4, 20.4), (0, -14.0, 26.5))):
        line(k.rig, a, b, 0.09)
    for s in (-1, 1):
        line(k.rig, (0, -0.25, 37.6), (s * 6.2, -7.8, 5.3), 0.08)
        line(k.rig, (0, 9.75, 30.0), (s * 6.8, 2.2, 5.3), 0.08)
        shrouds(k.rig, s * 6.5, 8.4, 5.3, s * 0.9, 16.4, 2.2)
        shrouds(k.rig, s * 6.95, -2.4, 5.3, s * 0.9, 19.2, 2.4)
        shrouds(k.rig, s * 5.9, -15.2, 8.7, s * 0.8, 17.4, 1.8, rats=3)
        for y, w in ((8.4, 6.75), (-2.4, 7.2)):  # channels the shrouds are set up to
            k.oak.box((0.8, 5.2, 0.24), at=(s * (w + 0.05), y, 4.3))
    # flags: a long pennant at the main, an ensign at the stern
    pen = [(0, 0.2, 0.0), (0.5, 2.0, 0.2), (-0.3, 4.2, 0.0), (0.4, 6.4, 0.25), (0.0, 8.6, 0.1)]
    k.red.loft([[(x * 0.8, -0.25 - y, 38.8 + z - h), (x * 0.8 + 0.16, -0.25 - y, 38.8 + z - h), (x * 0.8 + 0.16, -0.25 - y, 38.8 + z + h), (x * 0.8, -0.25 - y, 38.8 + z + h)] for (x, y, z), h in zip(pen, (0.75, 0.7, 0.5, 0.34, 0.06))])
    k.mast.tube([(0, -23.8, 8.6), (0, -26.0, 14.2)], [0.16, 0.1], sides=5)
    wave = [0.0, 0.35, 0.1, -0.25, 0.0]
    for p, z0, z1, off in ((k.band, 0.0, 2.6, 0.0), (k.canvas, 0.95, 1.65, 0.06)):
        p.loft([[(wave[i] + sx * (0.09 + off), -25.6 + off * 0.6 - i * (0.95 + off * 0.8), 11.0 + z + 0.1 * i) for sx, z in ((-1, z0), (1, z0), (1, z1), (-1, z1))] for i in range(5)])


def harbour_ship():
    """A merchant sailing ship, 60 long with her bowsprit, 15 wide, mainmast 40 above the water, some
    sails set and some furled. Origin on the waterline, bow +Y. Decks: main z 3.74 (y -8.6 to 11.4),
    quarterdeck 7.2, forecastle 6.3."""
    rng = rng_for("HarbourShip")
    k = Kit(flag_c="dark")
    k.new("hull", "Hull", "WoodPlanks", (122, 82, 52))
    k.new("band", "Band", "WoodPlanks", NAVY)
    k.new("lit", "LitWindows", "Neon", WINDOW, neon_light={"range": 14, "brightness": 0.9})
    k.new("lamp", "Lanterns", "Neon", GLOW)
    k.new("deckw", "Deck", "WoodPlanks", (186, 148, 100))
    k.new("mast", "Spars", "Wood", (150, 106, 66))
    k.new("rig", "Rigging", "Fabric", (84, 68, 52))
    k.new("patch", "Patches", "Fabric", (206, 176, 126))
    _ship_hull(k, rng)
    _ship_stern(k)
    _ship_bow(k)
    _ship_guns(k)
    _ship_rig(k)
    # on deck: the hatch, cargo, the wheel, the bell
    D = DECK + 0.14
    with k.put(T(0, 3.8, D)):
        for s in (-1, 1):
            cbox(k.oak, (3.8, 0.36, 0.7), at=(0, s * 1.8, 0.3), c=0.06)
            cbox(k.oak, (0.36, 3.2, 0.7), at=(s * 1.75, 0, 0.3), c=0.06)
        k.hole.box((3.2, 3.2, 0.3), at=(0, 0, 0.2))
        for i in range(4):
            k.honey.box((3.2, 0.18, 0.18), at=(0, (i - 1.5) * 0.8, 0.5))
            k.honey.box((0.18, 3.2, 0.16), at=((i - 1.5) * 0.8, 0, 0.52))
    crate(k, (-3.4, 2.2, D - 0.02), 1.7, rot=(0, 0, 8))
    barrel(k, (3.7, 6.0, D - 0.02), 0.7, 1.8, seg=8)
    barrel(k, (3.9, 4.2, D - 0.02), 0.7, 1.8, seg=8)
    sack(k.patch, (-3.2, 4.6, D - 0.02), rng, 1.0, 30)
    coil(k.rig, (3.0, -5.6, D), 0.7, 2, 0.13, seg=8)
    with k.put(T(0, -18.6, QDECK)):
        k.oak.box((0.9, 0.9, 1.5), at=(0, 0, 0.7))
        torus(k.honey, 1.05, 0.13, at=(0, -0.62, 1.9), rot=(90, 0, 0), seg=12, sides=4)
        for i in range(4):
            k.honey.box((0.12, 0.12, 2.9), at=(0, -0.62 - 0.02 * i, 1.9), rot=(0, 45 * i, 0))
        k.gold2.ball(0.2, at=(0, -0.7, 1.9), subdiv=1)
    with k.put(T(0, -10.6, QDECK)):
        for s in (-1, 1):
            k.oak.box((0.2, 0.2, 2.2), at=(s * 0.6, 0, 1.0))
        k.oak.box((1.6, 0.3, 0.24), at=(0, 0, 2.1))
        lathe(k.gold2, [(0.42, 1.2), (0.3, 1.5), (0.24, 1.9), (0.1, 2.0)], seg=7)
    return k.pieces()


SLOOP = [  # y, half-width at the rail, at the waterline, rail height, keel depth
    (-12.4, 2.9, 2.2, 2.9, -0.9),
    (-9.0, 3.8, 3.2, 2.5, -1.6),
    (-3.0, 4.3, 3.8, 2.2, -2.0),
    (3.0, 4.1, 3.5, 2.3, -2.0),
    (8.0, 3.0, 2.3, 2.8, -1.6),
    (11.6, 1.5, 0.9, 3.4, -0.9),
    (13.3, 0.4, 0.28, 3.66, -0.1),
]


def harbour_sloop():
    """A fishing sloop, 30 long with her bowsprit: tan mainsail set, jib furled, a wheelhouse with lit
    windows, nets, floats and a catch on deck. Origin on the waterline, bow +Y. Deck z about 1.5."""
    rng = rng_for("HarbourSloop")
    k = Kit(post="mast", canvas="rope", gold2="yellow")
    hull = k.new("hull", "Hull", "WoodPlanks", (52, 118, 122))
    k.new("low", "HullLow", "WoodPlanks", (150, 64, 54))
    k.new("deckw", "Deck", "WoodPlanks", (186, 148, 100))
    k.new("mast", "Spars", "Wood", (150, 106, 66))
    k.new("rig", "Rigging", "Fabric", (84, 68, 52))
    k.new("tan", "Sail", "Fabric", (190, 98, 66))
    k.new("patch", "Patch", "Fabric", (226, 170, 110))
    k.new("lit", "LitWindows", "Neon", WINDOW, neon_light={"range": 12, "brightness": 0.9})
    k.new("fish", "Fish", "SmoothPlastic", (150, 178, 200))
    # below and above the waterline, then the bulwarks round the deck
    k.low.loft([[(-ww, y + 0.1 * (y < -12), 0.3), (-ww * 0.62, y + 0.1 * (y < -12), zk * 0.7), (0, y, zk), (ww * 0.62, y + 0.1 * (y < -12), zk * 0.7), (ww, y + 0.1 * (y < -12), 0.3)] for y, wr, ww, zr, zk in SLOOP], tip=(0, 13.7, 0.4))
    hull.loft([[(-wr, y, zr - 0.9), (-ww - 0.06, y, 0.25), (ww + 0.06, y, 0.25), (wr, y, zr - 0.9)] for y, wr, ww, zr, zk in SLOOP], tip=(0, 13.9, 2.6))
    for s in (-1, 1):
        hull.loft([[(s * wr, y, zr - 1.1), (s * (wr + 0.06), y, zr), (s * (wr - 0.26), y, zr), (s * (wr - 0.26), y, zr - 1.1)] for y, wr, ww, zr, zk in SLOOP] + [[(s * 0.1, 13.8, 2.6), (s * 0.1, 13.8, 3.72), (s * 0.01, 13.5, 3.72), (s * 0.01, 13.5, 2.6)]])
        strake(k.honey, [(s * (wr - 0.08), y, zr + 0.06) for y, wr, ww, zr, zk in SLOOP] + [(s * 0.08, 13.9, 3.8)], 0.56, 0.22)
        strake(k.white, [(s * (wr + 0.02), y, zr - 0.78) for y, wr, ww, zr, zk in SLOOP] + [(s * 0.1, 13.95, 2.96)], 0.3, 0.26)
    slab(hull, [(-2.86, 1.9), (2.86, 1.9), (2.8, 2.95), (-2.8, 2.95)], -12.55, -12.15)
    k.honey.box((5.9, 0.5, 0.2), at=(0, -12.36, 3.0))
    deck = [-12.2, -9.0, -3.0, 3.0, 8.0, 11.2]
    for i in range(7):
        u0, u1 = 2 * i / 7 - 1, 2 * (i + 1) / 7 - 1
        rows = []
        for y in deck:
            w, z = between(SLOOP, y)[0] - 0.3, between(SLOOP, y)[2] - 0.72
            rows.append([(w * u0 + 0.03, y, z - 0.3), (w * u1 - 0.03, y, z - 0.3), (w * u1 - 0.03, y, z), (w * u0 + 0.03, y, z)])
        k.deckw.loft(rows)
    prism(k.oak, [(13.5, -0.4), (14.2, 2.6), (14.5, 4.0), (13.8, 4.0), (13.4, 2.4), (12.7, -0.4)], -0.2, 0.2)
    prism(k.oak, [(-13.4, 2.4), (-12.5, 2.4), (-12.4, -1.4), (-13.7, -1.4), (-13.7, 0.0)], -0.16, 0.16)
    # the wheelhouse
    with k.put(T(0, -6.6, 1.5)):
        k.white.box((4.4, 4.6, 3.7), at=(0, 0, 1.7))
        for s in (-1, 1):
            for yy in (-1.05, 1.05):
                k.lit.box((0.16, 1.3, 1.1), at=(s * 2.2, yy, 2.4))
                for z in (3.04, 1.76):
                    k.honey.box((0.3, 1.62, 0.18), at=(s * 2.2, yy, z))
                for e in (-0.72, 0.72):
                    k.honey.box((0.32, 0.18, 1.3), at=(s * 2.2, yy + e, 2.4))
            k.lit.box((1.2, 0.16, 1.1), at=(s * 1.1, 2.3, 2.4))
            for z in (3.04, 1.76):
                k.honey.box((1.5, 0.3, 0.18), at=(s * 1.1, 2.3, z))
            for e in (-0.66, 0.66):
                k.honey.box((0.18, 0.32, 1.3), at=(s * 1.1 + e, 2.3, 2.4))
        cbox(hull, (5.2, 5.4, 0.34), at=(0, 0, 3.74), c=0.1)
        cbox(k.honey, (4.8, 5.0, 0.26), at=(0, 0, 3.5), c=0.04)
        slab(k.oak, rect(-0.7, 0.7, 0.0, 2.7), -2.5, -2.2)
        lathe(k.iron, [(0.28, 3.8), (0.24, 5.4), (0.4, 5.5), (0.4, 5.8)], at=(1.3, -1.4, 0), seg=7)
        lifebuoy(k, T(0, 2.48, 0.85), 0.6)
    # mast, gaff, boom, sail
    k.mast.tube([(0, 2.4, 1.0), (0, 2.4, 16.0), (0, 2.4, 22.0)], [0.46, 0.36, 0.16], sides=8)
    lathe(k.iron, [(0.58, 2.2), (0.58, 2.6)], at=(0, 2.4, 0), seg=8)
    k.gold2.ball(0.26, at=(0, 2.4, 22.1), subdiv=1)
    k.mast.tube([(0, 1.9, 6.6), (0, -9.6, 7.4)], [0.22, 0.14], sides=6)
    k.mast.tube([(0, 1.9, 14.4), (0, -6.2, 18.6)], [0.2, 0.12], sides=6)

    def main(u, v):
        p = Vector((0, 1.7, 14.1)).lerp(Vector((0, -5.9, 18.1)), u).lerp(Vector((0, 1.7, 7.0)).lerp(Vector((0, -9.2, 7.7)), u), v)
        p.x = 1.2 * math.sin(math.pi * u) * math.sin(math.pi * v)
        return p

    sheet(k.tan, main, 4, 4, (0.08, 0, 0))
    for u0, u1, v0, v1 in ((0.27, 0.48, 0.28, 0.48), (0.54, 0.72, 0.54, 0.73)):
        patch(k.patch, facets(main, 4, 4), u0, u1, v0, v1, (0.2, 0, 0))
    for i in range(5):
        torus(k.mast, 0.5, 0.09, at=(0, 2.2, 7.4 + i * 1.5), seg=7, sides=3)
    k.mast.tube([(0, 10.4, 3.3), (0, 17.2, 4.8)], [0.26, 0.14], sides=6)
    k.tan.tube([(0, 2.4 + 9.2 * t, 16.2 - 12.7 * t) for t in (0.3, 0.5, 0.75, 0.96)], [0.1, 0.3, 0.38, 0.14], sides=6)
    for t in (0.42, 0.56, 0.7, 0.84):
        torus(k.rig, 0.36, 0.08, at=(0, 2.4 + 9.2 * t, 16.2 - 12.7 * t), rot=(-36, 0, 0), seg=6, sides=3)
    for a, b in (((0, 2.4, 20.6), (0, 17.0, 4.8)), ((0, 2.4, 16.2), (0, 11.6, 3.5)), ((0, 2.4, 21.0), (0, -5.8, 18.4)), ((0, -9.4, 7.4), (0, -11.8, 3.1))):
        line(k.rig, a, b, 0.07)
    for s in (-1, 1):
        shrouds(k.rig, s * 4.0, 1.8, 2.4, s * 0.4, 15.6, 1.3)
    k.red.loft([[(x, 2.2 - y, 21.2 - h), (x + 0.14, 2.2 - y, 21.2 - h), (x + 0.14, 2.2 - y, 21.2 + h), (x, 2.2 - y, 21.2 + h)] for x, y, h in ((0, 0, 0.5), (0.3, 1.2, 0.44), (-0.1, 2.4, 0.3), (0.2, 3.6, 0.06))])
    # on deck: a heap of net with floats, crates of fish, a lamp, a coil
    bump(k.net, (-0.9, 6.6, 1.75), (1.5, 1.4), 1.1, rng, seg=8)
    for x, y, z in ((-1.7, 6.0, 2.4), (-0.8, 7.4, 2.6), (-0.1, 5.8, 2.5), (-1.4, 7.4, 2.4)):
        k.orange.ball(0.3, at=(x, y, z), subdiv=1)
    for x, y, turn in ((2.0, 5.0, 8), (2.2, -1.6, -6)):
        fish_crate(k, rng, T(x, y, 1.52 if y < 0 else 1.66, rot=(0, 0, turn)))
    coil(k.rope, (-2.6, -1.4, 1.5), 0.66, 2, 0.13, seg=8)
    k.iron.tube([(0, 2.7, 9.4), (0, 3.5, 9.6), (0, 3.8, 9.4)], [0.07, 0.07, 0.06], sides=4)
    lantern(k.iron, k.lit, (0, 3.8, 7.95), 0.8)
    for s in (-1, 1):  # rope fenders over the side
        line(k.rig, (s * 4.3, -2.0, 2.3), (s * 4.45, -2.0, 1.4), 0.07)
        lathe(k.rope, [(0.2, 0.5), (0.4, 0.3), (0.42, -0.6), (0.2, -0.9)], at=(s * 4.7, -2.0, 0.9), seg=6)
    return k.pieces()


def harbour_rowboat():
    """A rowing boat 10 long: oars, a net, a bucket. Origin on the waterline, bow +Y."""
    rng = rng_for("HarbourRowBoat")
    k = Kit(flag_c="dark")
    hull = k.new("hull", "Hull", "WoodPlanks", (196, 92, 70))
    st = [(-4.6, 1.5, 1.1, 1.0), (-3.0, 1.85, 1.4, 0.85), (-0.6, 2.05, 1.6, 0.8), (1.8, 1.8, 1.35, 0.95), (3.6, 1.1, 0.75, 1.2), (4.7, 0.35, 0.2, 1.5)]
    for s in (-1, 1):  # lapped strakes a side, then a rail
        for za, zb, o, p in ((-0.9, -0.2, 0.0, hull), (-0.28, 0.36, 0.08, hull), (0.28, 0.72, 0.16, hull), (0.64, 1.0, 0.22, k.white)):
            rows = []
            for y, wr, wb, zr in st:

                def w(t, wr=wr, wb=wb):
                    return wb * 0.35 + (wr - wb * 0.35) * max(0.0, (t + 0.9) / 1.9) ** 0.55

                a, b = (z + (zr - 0.9) * (z + 0.9) / 1.9 for z in (za, zb))
                yy = y + 0.07 * za * (y > 4)
                rows.append([(s * (w(za) + o), yy, a), (s * (w(zb) + o), yy, b), (s * (w(zb) + o - 0.2), yy, b), (s * (w(za) + o - 0.2), yy, a)])
            p.loft(rows)
        strake(k.honey, [(s * (wr + 0.12), y, zr + 0.1) for y, wr, wb, zr in st] + [(s * 0.16, 5.0, 1.68)], 0.4, 0.2)
    k.planks.loft([[(-wb * 0.36, y, -0.96), (wb * 0.36, y, -0.96), (wb * 0.62, y, -0.5 + 0.2 * (zr - 0.9)), (-wb * 0.62, y, -0.5 + 0.2 * (zr - 0.9))] for y, wr, wb, zr in st])
    slab(hull, [(-0.6, -0.9), (0.6, -0.9), (1.55, 0.95), (-1.55, 0.95)], -4.75, -4.45)
    prism(k.oak, [(4.6, -1.0), (5.0, 0.2), (5.3, 1.9), (4.6, 1.9), (4.4, 0.6), (4.1, -1.0)], -0.26, 0.26)
    for y, w in ((-3.0, 1.5), (-0.4, 1.74), (2.2, 1.2)):
        cbox(k.honey, (2 * w, 0.8, 0.18), at=(0, y, 0.42), c=0.04)
        k.oak.box((0.3, 0.3, 0.9), at=(0, y, -0.1))
    for s in (-1, 1):  # oars shipped across the thwarts, rowlocks
        k.mastw.tube([(s * 0.62, -3.4, 0.64), (s * 0.4, 2.9, 0.66)], [0.12, 0.12], sides=5)
        plate(k.mastw, [(s * 0.62 - 0.28, -3.2), (s * 0.62 + 0.28, -3.2), (s * 0.66 + 0.24, -4.3), (s * 0.66 - 0.24, -4.3)], 0.56, 0.74)
        k.iron.box((0.14, 0.14, 0.5), at=(s * 2.1, -1.2, 1.0))
        torus(k.iron, 0.2, 0.07, at=(s * 2.1, -1.2, 1.32), rot=(0, 90, 0), seg=6, sides=3)
    bump(k.net, (-0.2, -1.7, -0.4), (0.9, 0.7), 0.95, rng, seg=8)
    for x, y, z in ((-0.6, -1.5, 0.22), (0.4, -1.9, 0.14), (0.1, -1.4, 0.46)):
        k.orange.ball(0.22, at=(x, y, z), subdiv=1)
    lathe(k.honey, [(0.32, -0.52), (0.42, 0.2), (0.34, 0.2), (0.3, -0.1)], at=(0.4, 0.9, 0), seg=8)
    lathe(k.iron, [(0.42, -0.2), (0.45, -0.06)], at=(0.4, 0.9, 0), seg=8)
    torus(k.iron, 0.37, 0.05, at=(0.4, 0.9, 0.18), rot=(90, 0, 20), seg=8, sides=3, arc=(0, math.pi))
    k.rope.tube(spline([(0, 4.8, 1.75), (0.3, 3.9, 1.3), (0.0, 3.4, 0.6), (-0.3, 3.5, -0.3)], 5), [0.09] * 6, sides=4)
    coil(k.rope, (0, 3.5, -0.46), 0.36, 2, 0.1, seg=7)
    return k.pieces()


def harbour_buoy():
    """A channel buoy with a bell and a lamp in its cage, heeling a little, a gull on its deck.
    Origin on the waterline."""
    rng = rng_for("HarbourBuoy")
    k = Kit()
    k.new("rd", "BuoyRed", "Metal", (206, 62, 54))
    k.new("wh", "BuoyWhite", "Metal", (244, 238, 226))
    k.new("lamp", "Lamp", "Neon", (255, 150, 90), neon_light={"range": 14, "brightness": 1.0})
    with k.put(T(rot=(5, -4, 0))):
        lathe(k.rd, [(0.6, -2.0), (1.5, -1.2), (1.75, -0.4), (1.75, 0.5), (1.5, 0.75)], seg=12)
        lathe(k.wh, [(1.46, 0.6), (1.6, 0.66), (1.6, 0.9), (1.3, 1.15), (0.6, 1.25)], seg=12)
        torus(k.rope, 1.82, 0.14, at=(0, 0, 0.3), seg=12, sides=4)
        for i in range(4):
            a = math.pi / 4 + i * math.pi / 2
            c, s = math.cos(a), math.sin(a)
            k.rd.tube([(c * 1.0, s * 1.0, 1.0), (c * 0.45, s * 0.45, 4.4)], [0.13, 0.1], sides=5)
            lathe(k.iron, [(0.16, 0.9), (0.16, 1.24)], at=(c * 1.3, s * 1.3, 0), seg=5)
        torus(k.rd, 0.78, 0.1, at=(0, 0, 2.5), seg=8, sides=4)
        lathe(k.brass, [(0.5, 1.7), (0.44, 1.86), (0.32, 2.3), (0.28, 2.65), (0.12, 2.8)], seg=8)
        k.iron.ball(0.16, at=(0.12, 0, 1.68), subdiv=1)
        for t in (45, 135):
            k.iron.box((1.3, 0.12, 0.12 + 0.02 * (t > 90)), at=(0, 0, 3.05), rot=(0, 0, t))
        k.iron.box((0.1, 0.1, 0.4), at=(0, 0, 2.9))
        lathe(k.rd, [(0.66, 4.3), (0.66, 4.5), (0.4, 4.6)], seg=8)
        lathe(k.lamp, [(0.3, 4.5), (0.34, 5.1)], seg=8)
        for i in range(4):
            a = i * math.pi / 2
            k.iron.box((0.1, 0.1, 0.7), at=(math.cos(a) * 0.4, math.sin(a) * 0.4, 4.86))
        lathe(k.rd, [(0.56, 5.06), (0.56, 5.16), (0.2, 5.5)], seg=8, tip=5.7)
        for i in range(5):
            a = i * 1.3 + 0.4
            ribbon(k.weed, [(math.cos(a) * 1.72, math.sin(a) * 1.72, 0.0), (math.cos(a) * 1.9, math.sin(a) * 1.9, -0.8), (math.cos(a) * 1.8, math.sin(a) * 1.8, -1.6)], [0.22, 0.3, 0.1], (-math.sin(a), math.cos(a), 0), 0.07)
        barnacles(k.barn, [((1.74, 0.2, 0.1), (1, 0, 0.1)), ((-1.2, 1.26, 0.0), (-0.7, 0.7, 0.1))], rng, size=0.2, count=3, spread=0.3, seg=4)
        gull(k, T(-0.1, 1.15, 1.12, rot=(0, 0, 40)))
    return k.pieces()


# =============================================================================== quayside props


def harbour_bollard():
    """An iron mooring bollard on a stone, a line made fast round it and coiled beside it. 2.1 tall."""
    k = Kit()
    lathe(k.dark, [(1.0, -0.1), (1.0, 0.14), (0.86, 0.26)], seg=10)
    lathe(k.iron, [(0.72, 0.2), (0.74, 0.36), (0.5, 0.5), (0.44, 1.3), (0.5, 1.45), (0.72, 1.58), (0.74, 1.78), (0.5, 1.98)], seg=10, tip=2.08)
    for i in range(3):
        torus(k.rope, 0.54, 0.12, at=(0.02 * i, 0, 0.72 + 0.2 * i), rot=(4 - 4 * i, 3 * i - 3, 0), seg=10, sides=4)
    k.rope.tube(spline([(-0.5, -0.1, 0.8), (-0.9, -0.5, 0.6), (-1.1, -0.9, 0.2), (-1.5, -1.2, 0.12)], 5), [0.12] * 6, sides=4)
    coil(k.rope, (-1.5, -0.7, 0.0), 0.55, 2, 0.12, seg=9)
    return k.pieces()


def harbour_rope_coil():
    """A big coil of rope with its end trailing, 2.4 across."""
    k = Kit()
    for i, (r, z) in enumerate(((1.0, 0.16), (1.02, 0.42), (0.96, 0.68), (1.0, 0.94), (0.68, 0.2), (0.66, 0.46))):
        torus(k.rope, r, 0.16, at=(0.05 * math.sin(i * 2.1), 0.05 * math.cos(i * 1.7), z), rot=(2 * math.sin(i), 2 * math.cos(i * 1.3), 0), seg=12, sides=5)
    k.rope.tube(spline([(0.9, 0.4, 1.0), (1.2, 0.8, 0.7), (1.35, 1.1, 0.2), (1.9, 1.5, 0.14), (2.1, 2.2, 0.14)], 7), [0.15] * 8, sides=5)
    lathe(k.rope, [(0.2, -0.16), (0.26, 0.0), (0.2, 0.16)], at=(2.1, 2.24, 0.16), rot=(-90, 0, 0), seg=6)
    for a in (0.9, 2.8, 4.6):  # lashings
        k.line.box((0.46, 0.18, 1.12), at=(math.cos(a) * 1.0, math.sin(a) * 1.0, 0.56), rot=(0, 0, math.degrees(a)))
    return k.pieces()


def harbour_anchor():
    """An old anchor leaning on two stones, about 6 tall, with a length of chain."""
    rng = rng_for("HarbourAnchor")
    k = Kit()
    k.new("ir", "Iron", "CorrodedMetal", (92, 74, 66))
    k.new("chain", "Chain", "CorrodedMetal", (124, 88, 68))
    m = T(0, -0.3, 0.25, rot=(-14, 10, 0))
    with k.put(m):
        k.ir.loft([sq(0, 0, 0.42, 0.0), sq(0, 0, 0.4, 0.9), sq(0, 0, 0.28, 4.6), sq(0, 0, 0.34, 5.0), sq(0, 0, 0.24, 5.3)])
        for s in (-1, 1):
            rings = []
            for x, z, r in ((0.0, 0.35, 0.5), (0.9, 0.5, 0.44), (1.7, 1.05, 0.36), (2.2, 1.9, 0.26)):
                a = math.atan2(z, x + 1.0)
                nx, nz = math.sin(a), -math.cos(a)
                rings.append([(s * (x + nx * u * r), v * r * 0.8, z + nz * u * r) for u, v in ((-1, -0.6), (-0.5, -1), (0.5, -1), (1, -0.6), (1, 0.6), (0.5, 1), (-0.5, 1), (-1, 0.6))])
            k.ir.loft(rings, tip=(s * 2.42, 0, 2.5))
            k.ir.loft([[(s * x, y, z) for x, y, z in ((1.5, 0, 0.95), (1.75, -0.66, 1.3), (2.2, 0, 2.3), (1.75, 0.66, 1.3))], [(s * (x - 0.22), y * 0.8, z + 0.12) for x, y, z in ((1.5, 0, 0.95), (1.75, -0.66, 1.3), (2.2, 0, 2.2), (1.75, 0.66, 1.3))]])
        # the wooden stock, hooped
        k.oak.loft([[(x * w, y, 4.4 + z * w) for x, z in ((-0.3, -0.3), (0.3, -0.3), (0.3, 0.3), (-0.3, 0.3))] for y, w in ((-2.0, 0.7), (-0.4, 1.15), (0.4, 1.15), (2.0, 0.7))])
        for y, h in ((-1.3, 0.3), (1.3, 0.3), (-0.5, 0.38), (0.5, 0.38)):
            cbox(k.chain, (h * 2, 0.22, h * 2), at=(0, y, 4.4), c=0.04)
        torus(k.ir, 0.52, 0.12, at=(0, 0, 5.72), rot=(90, 0, 20), seg=10, sides=4)
    p = m @ Vector((0, 0, 5.72))
    link_chain(k.chain, [(p.x + 0.1, p.y, p.z - 0.4), (p.x + 0.4, p.y - 0.5, p.z - 2.2), (p.x + 0.7, p.y - 0.8, 1.6), (p.x + 0.9, p.y - 0.7, 0.2), (p.x + 1.6, p.y - 0.1, 0.16), (p.x + 2.2, p.y + 0.8, 0.16), (p.x + 1.6, p.y + 1.6, 0.16)], size=0.36, thick=0.085, seg=6, sides=3)
    for x, y, sx, sy in ((-0.9, 0.1, 1.5, 1.6), (1.1, 0.0, 1.3, 1.5)):
        cbox(k.shade, (sx, sy, 0.5), at=(x, y, 0.2), c=0.1, jit=0.04, rng=rng, rot=(0, 0, rng.uniform(-8, 8)))
    tuft(k.leaf, (-1.8, 0.2, 0), rng, h=0.6, n=4)
    tuft(k.leaf, (1.9, -0.3, 0), rng, h=0.5, n=3)
    barnacles(k.barn, [(tuple(m @ Vector((0.36, 0.1, 2.6))), (1, 0, 0.1)), (tuple(m @ Vector((-0.1, 0.4, 0.9))), (0, 1, 0))], rng, size=0.16, count=3, spread=0.26, seg=4)
    return k.pieces()


def harbour_lamp():
    """A harbour lamp post 9.5 tall: a stone foot, an iron post with a scrolled bracket, one big
    lantern hung out over the front (+Y) and a small anchor on the bracket."""
    k = Kit()
    k.new("lamp", "Lamp", "Neon", GLOW, neon_light={"range": 20, "brightness": 1.2})
    k.stone.loft([sq(0, 0, 0.85, -0.1), sq(0, 0, 0.85, 0.35), sq(0, 0, 0.7, 0.5), sq(0, 0, 0.6, 1.3), sq(0, 0, 0.72, 1.45), sq(0, 0, 0.72, 1.62), sq(0, 0, 0.5, 1.75)])
    for i in range(4):
        a = i * math.pi / 2
        lathe(k.shade, [(0.28, 0.0)], at=(math.cos(a) * 0.64, math.sin(a) * 0.64, 0.92), rot=(0, 90, math.degrees(a)), seg=4, tip=0.14)
    lathe(k.iron, [(0.46, 1.7), (0.4, 1.95), (0.24, 2.15), (0.2, 5.2), (0.3, 5.3), (0.3, 5.5), (0.18, 5.62), (0.16, 8.6), (0.3, 8.75), (0.16, 8.95)], seg=8)
    lathe(k.brass, [(0.1, 8.9), (0.26, 9.05), (0.24, 9.22), (0.08, 9.3)], seg=6, tip=9.56)
    k.iron.tube([(0, 0, 8.4), (0, 0.7, 8.75), (0, 1.6, 8.7), (0, 2.1, 8.4)], [0.12, 0.12, 0.11, 0.09], sides=5)
    k.iron.tube([(0, 0.1, 6.6), (0, 0.7, 7.0), (0, 1.1, 7.7), (0, 1.15, 8.6)], [0.1, 0.1, 0.09, 0.08], sides=4)
    k.iron.tube([(0, 0.5, 7.5), (0, 0.75, 7.8), (0, 0.62, 8.1), (0, 0.4, 8.0), (0, 0.45, 7.75)], [0.08] * 5, sides=4)
    k.iron.box((0.12, 0.12, 0.5), at=(0, 1.9, 8.36))
    lantern(k.iron, k.lamp, (0, 1.9, 6.0), 1.2)
    k.iron.box((0.1, 1.5, 0.1), at=(0, -0.75, 5.85))  # a ladder bar, with a lifeline hung on it
    torus(k.rope, 0.5, 0.11, at=(0, -0.9, 5.22), rot=(0, 90, 0), seg=9, sides=4, squash=(1.1, 1))
    torus(k.rope, 0.56, 0.1, at=(0.1, -0.95, 5.26), rot=(6, 84, 0), seg=9, sides=4, squash=(1.1, 1))
    return k.pieces()


def harbour_lobster_pots():
    """A stack of lobster pots with floats and a line; about 4.4 x 3.4, 2.7 tall."""
    rng = rng_for("HarbourLobsterPots")
    k = Kit()
    pots(k, rng, T(-1.2, -0.2, 0), 3)
    pots(k, rng, T(-2.0, 2.0, 0, rot=(0, 0, 82)), 1)
    k.white.ball(0.3, at=(-0.2, 2.6, 0.28), subdiv=1)
    k.orange.ball(0.3, at=(0.4, 2.3, 0.28), subdiv=1)
    # a lobster having second thoughts
    with k.put(T(-1.3, -0.15, 2.66, rot=(0, 0, 25))):
        k.red.loft([[(math.cos(a) * w, y, 0.16 + math.sin(a) * w * 0.7) for a in [i / 6 * TAU for i in range(6)]] for y, w in ((-0.75, 0.08), (-0.4, 0.18), (0.0, 0.22), (0.35, 0.16))], tip=(0, 0.55, 0.2))
        k.red.loft([[(-0.06, -0.7, 0.1), (0.06, -0.7, 0.1), (0.3, -1.05, 0.12), (-0.3, -1.05, 0.12)], [(-0.06, -0.7, 0.2), (0.06, -0.7, 0.2), (0.3, -1.05, 0.2), (-0.3, -1.05, 0.2)]])
        for s in (-1, 1):
            k.red.tube([(s * 0.16, 0.3, 0.16), (s * 0.42, 0.5, 0.2), (s * 0.4, 0.75, 0.24)], [0.07, 0.07, 0.07], sides=4)
            k.red.ball(0.19, at=(s * 0.38, 0.92, 0.28), squash=(0.7, 1.2, 0.8), subdiv=1)
            k.hole.ball(0.06, at=(s * 0.1, 0.46, 0.34), subdiv=1)
            for j in range(2):
                k.red.tube([(s * 0.18, -0.1 + j * 0.2, 0.14), (s * 0.44, -0.16 + j * 0.2, 0.2), (s * 0.54, -0.2 + j * 0.2, 0.0)], [0.05] * 3, sides=3)
    return k.pieces()


def harbour_fish_crates():
    """Crates of fish on ice: three stacked, one tipped with its catch sliding out, a gull on top.
    About 4.6 x 3, 2.6 tall."""
    rng = rng_for("HarbourFishCrates")
    k = Kit()
    k.new("fish", "Fish", "SmoothPlastic", (150, 178, 200))
    for x, y, z, turn in ((-0.9, -0.3, 0.0, 4), (1.1, -0.5, 0.0, -6), (0.0, -0.3, 0.72, 10)):
        fish_crate(k, rng, T(x, y, z, rot=(0, 0, turn)))
    fish_crate(k, rng, T(0.5, 1.2, 0.42, rot=(-34, 0, 12)), fish=3)
    for x, y, turn in ((0.1, 2.1, 30), (0.9, 2.3, -40), (-0.5, 1.9, 100)):
        fish_body(k, T(x, y, 0.16, rot=(0, 0, turn)), 1.0, "fish" if x < 0.5 else "orange")
    gull(k, T(0.15, -0.5, 1.5, rot=(0, 0, -30)))
    lathe(k.honey, [(0.46, 0), (0.6, 0.95), (0.5, 0.95), (0.44, 0.7)], at=(-2.1, 0.7, 0), seg=8)
    lathe(k.iron, [(0.58, 0.55), (0.6, 0.72)], at=(-2.1, 0.7, 0), seg=8)
    for a in (0.3, 2.0, 4.1):
        fish_body(k, T(-2.1 + math.cos(a) * 0.14, 0.7 + math.sin(a) * 0.14, 1.0, rot=(60, 0, math.degrees(a))), 0.8)
    return k.pieces()


def net_drape(k, rng, x0, x1, z, drop, y=0.0, n=9, swag=0.5):
    """A fishing net hung along a bar: a ragged scalloped sheet with rope mesh over it."""
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    low = [z - drop * (0.82 + 0.18 * math.sin(i * 1.7)) - (swag if i % 3 == 1 else 0) for i in range(n + 1)]
    ys = [y + 0.16 * math.sin(i * 2.3) for i in range(n + 1)]
    k.net.loft([[(x, yy - 0.05, b), (x, yy + 0.07, b), (x, y + 0.2 + 0.1 * math.sin(i), z - drop * 0.4), (x, y + 0.14, z), (x, y - 0.14, z), (x, y - 0.1 + 0.1 * math.sin(i), z - drop * 0.4)] for i, (x, yy, b) in enumerate(zip(xs, ys, low))])
    for i in range(1, n, 2):  # mesh lines
        k.rope.tube([(xs[i], y + 0.2, z), (xs[i] + 0.15, y + 0.34, z - drop * 0.42), (xs[i], ys[i] + 0.12, low[i] + 0.1)], [0.05] * 3, sides=3)
    for t in (0.3, 0.6):
        k.rope.tube([(xs[i], y + 0.24 + 0.1 * (1 - t), z + (low[i] - z) * t) for i in range(0, n + 1)], [0.05] * (n + 1), sides=3)


def harbour_net_rack():
    """Nets hung out to dry on a timber rack 9 wide, 5.4 tall, with floats, a starfish and a coil."""
    rng = rng_for("HarbourNetRack")
    k = Kit()
    for x in (-4.0, 4.0):
        k.post.loft([sq(x, 0, 0.3, 0.0), sq(x, 0, 0.24, 5.3)])
        cbox(k.oak, (0.5, 2.6, 0.4), at=(x, 0, 0.16), c=0.06)
        for s in (-1, 1):
            k.oak.box((0.24, 0.24, 2.1), at=(x, s * 0.6, 0.95), rot=(s * 34, 0, 0))
        torus(k.rope, 0.32, 0.1, at=(x, 0, 4.7), seg=7, sides=4)
        torus(k.rope, 0.34, 0.1, at=(x, 0, 4.92), seg=7, sides=4)
    k.post.tube([(-4.7, 0, 5.1), (0, 0, 4.92), (4.7, 0, 5.1)], [0.2, 0.22, 0.2], sides=6)
    k.post.tube([(-4.4, 0, 2.4), (4.4, 0, 2.3)], [0.13, 0.13], sides=5)
    net_drape(k, rng, -3.5, 3.4, 5.1, 3.3)
    for i, x in enumerate((-3.2, -2.0, -0.7, 0.6, 1.9, 3.1)):
        (k.orange if i % 2 else k.white).ball(0.3, at=(x, 0.34, 4.86 - 0.06 * (i % 3)), subdiv=1)
    for i in range(5):  # a starfish caught in it
        a = i / 5 * TAU + 0.3
        k.pink.loft([[(1.2 + math.cos(a + d) * 0.16, 0.36, 3.4 + math.sin(a + d) * 0.16) for d in (-0.6, 0.6)] + [(1.2, 0.5, 3.4)]], tip=(1.2 + math.cos(a) * 0.5, 0.34, 3.4 + math.sin(a) * 0.5))
    bump(k.net, (-2.6, 0.9, 0.0), (1.1, 0.7), 0.7, rng, seg=8)
    k.orange.ball(0.28, at=(-2.0, 1.2, 0.5), subdiv=1)
    coil(k.rope, (2.5, 0.9, 0.0), 0.7, 3, 0.13, seg=9)
    return k.pieces()


def harbour_cargo():
    """Cargo waiting to be loaded, 7 x 6 x 6: crates and barrels with a red tarpaulin roped over the
    back of the pile, sacks in front."""
    rng = rng_for("HarbourCargo")
    k = Kit()
    k.planks.box((6.8, 5.4, 0.22), at=(0, -0.2, 0.36))
    for y in (-2.4, -0.2, 2.0):
        k.oak.box((6.6, 0.5, 0.28), at=(0, y, 0.13))
    z = 0.46
    crate(k, (-2.0, -1.5, z), 2.5, rot=(0, 0, 3))
    crate(k, (0.7, -1.6, z), 2.4, rot=(0, 0, -4), wood=k.planks)
    crate(k, (-0.8, -1.5, z + 2.5), 2.1, rot=(0, 0, 9))
    # the tarpaulin: over the right-hand stack
    k.planks.box((2.6, 2.6, 3.6), at=(2.0, -1.4, z + 1.8))
    tarp = k.red

    def ring(h, gx, gy, jag=0.0):
        pts = []
        for i, (sx, sy) in enumerate(((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))):
            q = 1.0 if i % 2 == 0 else 0.97
            pts.append((2.05 + sx * gx * q, -1.4 + sy * gy * q, h + (jag if i % 2 else -jag) * 0.5))
        return pts

    tarp.loft([ring(z + 1.0, 1.68, 1.72, 0.5), ring(z + 2.4, 1.52, 1.56, 0.1), ring(z + 3.7, 1.42, 1.42, 0.1)], tip=(2.0, -1.4, z + 4.35))
    for y in (-2.2, -0.7):
        k.rope.tube([(0.36, y, z + 1.2), (0.52, y, z + 3.74), (2.0, y * 0.9 - 0.14, z + 4.34), (3.5, y, z + 3.74), (3.72, y, z + 1.2)], [0.09] * 5, sides=4)
    k.rope.tube([(2.05, 0.36, z + 1.0), (2.05, 0.1, z + 3.8), (2.0, -1.4, z + 4.44), (2.05, -2.9, z + 3.8), (2.05, -3.18, z + 1.0)], [0.09] * 5, sides=4)
    barrel(k, (-2.5, 1.3, z), 0.85, 2.2)
    barrel(k, (-0.7, 1.5, z), 0.85, 2.2)
    barrel(k, (-1.6, 1.0, z + 2.2), 0.8, 2.0, rot=(0, 0, 0))
    barrel(k, (2.5, 0.75, z + 0.82), 0.8, 2.1, rot=(-90, 0, 0))
    for x, y, zz, r in ((0.9, 1.5, z, 10), (1.2, 2.3, z, -30), (0.5, 2.4, z, 50)):
        sack(k.canvas, (x, y, zz), rng, 0.95, r, k.rope)
    sack(k.canvas, (0.86, 1.95, z + 1.0), rng, 0.8, 80, k.rope)
    coil(k.rope, (-2.8, 2.9, 0.0), 0.56, 2, 0.12, seg=8)
    return k.pieces()


def cat(k, m):
    """A ginger cat up on its hind legs, paws on a table edge at y = 0.75, z = 2.7; looking along +Y."""
    with k.put(m):
        c = k.orange
        c.tube([(0, -0.5, 0.42), (0, -0.28, 1.0), (0, 0.1, 1.9), (0, 0.22, 2.35)], [0.5, 0.56, 0.42, 0.3], sides=7)
        for s in (-1, 1):
            c.tube([(s * 0.38, -0.4, 0.7), (s * 0.46, -0.1, 0.36), (s * 0.42, 0.12, 0.1)], [0.3, 0.26, 0.2], sides=5)
            k.white.ball(0.2, at=(s * 0.42, 0.2, 0.14), squash=(0.9, 1.4, 0.7), subdiv=1)
            c.tube([(s * 0.26, 0.14, 2.1), (s * 0.32, 0.5, 2.4), (s * 0.28, 0.72, 2.72)], [0.2, 0.15, 0.14], sides=5)
            k.white.ball(0.17, at=(s * 0.28, 0.8, 2.8), subdiv=1)
            c.loft([[(s * 0.12, 0.2, 3.06), (s * 0.44, 0.2, 2.96), (s * 0.28, 0.46, 3.0)]], tip=(s * 0.36, 0.26, 3.5))
            k.hole.ball(0.08, at=(s * 0.2, 0.7, 2.84), subdiv=1)
        c.ball(0.5, at=(0, 0.32, 2.76), squash=(1.05, 0.95, 0.86), subdiv=2)
        k.white.ball(0.22, at=(0, 0.68, 2.6), squash=(1.2, 0.8, 0.8), subdiv=1)
        k.pink.ball(0.07, at=(0, 0.86, 2.68), subdiv=1)
        for zz, yy, r in ((0.8, -0.36, 0.52), (1.15, -0.22, 0.52), (1.5, -0.08, 0.47), (1.85, 0.07, 0.42)):
            k.stripe.tube([(math.sin(a) * r, yy - math.cos(a) * r, zz - 0.1 * math.cos(a)) for a in (-1.0, -0.5, 0.0, 0.5, 1.0)], [0.03, 0.07, 0.08, 0.07, 0.03], sides=4)
        c.tube(spline([(0, -0.75, 0.3), (0.3, -1.3, 0.4), (0.7, -1.4, 0.9), (0.8, -1.1, 1.5)], 5), [0.16, 0.16, 0.15, 0.14, 0.13, 0.1], sides=5)
        k.white.ball(0.14, at=(0.8, -1.08, 1.54), subdiv=1)


def harbour_fish_table():
    """A gutting table 5 x 2.4 with fish, a cleaver, scales and a bucket, and a cat with a plan."""
    rng = rng_for("HarbourFishTable")
    k = Kit()
    k.new("fish", "Fish", "SmoothPlastic", (150, 178, 200))
    k.new("stripe", "Stripes", "SmoothPlastic", (150, 72, 34))
    for i in range(3):
        cbox(k.planks, (5.2, 0.8, 0.24), at=(rng.uniform(-0.06, 0.06), (i - 1) * 0.84, 2.62), c=0.05)
    for x in (-2.1, 2.1):
        for y in (-0.9, 0.9):
            k.oak.box((0.34, 0.34, 2.6), at=(x, y, 1.26), rot=(0, 0, 0))
        k.oak.box((0.26, 1.7, 0.3), at=(x, 0, 0.8))
        k.oak.box((0.3, 2.3, 0.3), at=(x, 0, 2.36))
    k.oak.box((4.2, 0.24, 0.3), at=(0, 0, 0.82))
    k.oak.box((5.0, 0.2, 0.5), at=(0, -1.36, 2.96))
    cbox(k.honey, (1.6, 1.1, 0.18), at=(-0.1, 0.5, 2.82), c=0.04, rot=(0, 0, 6))
    fish_body(k, T(-0.1, 0.5, 3.04, rot=(0, 0, 96)), 1.4)
    slab(k.iron, [(0.5, 2.94), (1.25, 2.94), (1.25, 3.4), (0.62, 3.4)], 0.24, 0.31)
    k.oak.box((0.7, 0.14, 0.16), at=(1.56, 0.28, 3.28))
    for x, y, t in ((1.6, -0.6, 80), (1.7, -0.2, 100), (1.35, -0.9, 70)):
        fish_body(k, T(x, y, 2.9, rot=(0, 0, t)), 1.2, "fish" if y < -0.3 else "orange")
    # scales
    k.iron.box((0.8, 0.6, 0.16), at=(-1.8, -0.5, 2.82))
    k.iron.box((0.16, 0.16, 1.6), at=(-1.8, -0.7, 3.6))
    k.brass.box((1.8, 0.14, 0.16), at=(-1.8, -0.5, 4.34), rot=(0, 8, 0))
    for s in (-1, 1):
        zz = 4.34 - s * 0.12
        line(k.iron, (-1.8 + s * 0.8, -0.5, zz), (-1.8 + s * 0.8, -0.5, 3.4 - s * 0.12), 0.04)
        lathe(k.brass, [(0.2, 0.0), (0.46, 0.16), (0.46, 0.22)], at=(-1.8 + s * 0.8, -0.5, 3.24 - s * 0.12), seg=8)
    # a bucket and a basket of guts for the gulls, a cat after the big one
    lathe(k.honey, [(0.46, 0), (0.6, 0.95), (0.5, 0.95), (0.44, 0.7)], at=(2.9, -1.2, 0), seg=8)
    lathe(k.iron, [(0.58, 0.55), (0.6, 0.72)], at=(2.9, -1.2, 0), seg=8)
    for a in (0.3, 2.4):
        fish_body(k, T(2.9 + math.cos(a) * 0.14, -1.2 + math.sin(a) * 0.14, 1.0, rot=(60, 0, math.degrees(a))), 0.8)
    cat(k, T(0.5, 2.2, 0, rot=(0, 0, 180)))
    return k.pieces()


def harbour_sign():
    """The harbour's sign: a post 9.6 tall with an arm along +X; hung from it, a board with a gold
    anchor on both sides, 4.6 wide, facing +Y, and a lantern at the arm's end."""
    rng = rng_for("HarbourSign")
    k = Kit()
    k.new("board", "Board", "WoodPlanks", NAVY)
    for i in range(7):
        a = i / 7 * TAU
        rock(k.shade, (-2.4 + math.cos(a) * 0.8, math.sin(a) * 0.8, 0.16), (0.8, 0.8, 0.7), rng, n=9)
    k.oak.loft([sq(-2.4, 0, 0.42, -0.2), sq(-2.4, 0, 0.34, 9.0)])
    k.oak.loft([sq(-2.4, 0, 0.4, 8.9), sq(-2.4, 0, 0.5, 9.05), sq(-2.4, 0, 0.5, 9.25), sq(-2.4, 0, 0.16, 9.6)])
    cbox(k.oak, (7.2, 0.5, 0.55), at=(0.8, 0, 8.2), c=0.08)
    k.oak.box((0.36, 0.36, 2.2), at=(-1.75, 0, 7.4), rot=(0, 45, 0))
    for z in (7.2, 2.2):
        cbox(k.iron, (0.94, 0.94, 0.26), at=(-2.4, 0, z), c=0.04)
    for x in (-0.6, 2.0):
        link_chain(k.iron, [(x, 0, 7.9), (x, 0, 6.7)], size=0.3, thick=0.08, seg=6, sides=3)
    # the board: a fish-tailed plaque in a rope frame
    pts = [(-1.6, 6.6), (3.0, 6.6), (2.7, 5.2), (3.0, 3.8), (-1.6, 3.8), (-1.3, 5.2)]
    slab(k.board, pts, -0.16, 0.16, 0.0)
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        k.rope.tube([(a[0], 0, a[1]), (b[0], 0, b[1])], [0.22, 0.22], sides=6)
    for turn in (0, 180):
        with k.put(T(0.7, 0, 5.2, rot=(0, 0, turn))):
            anchor_relief(k.brass, T(0, 0.16, 0, s=0.92), y0=-0.05, y1=0.16)
            for s in (-1, 1):
                for j in range(3):
                    slab(k.white, [(s * (0.16 + (j + px) * 0.6), -1.26 + pz * 0.42) for px, pz in CURL], 0.05, 0.24)
    # a lantern on the end of the arm, a coil on a peg, a net float
    k.new("lamp", "Lamp", "Neon", GLOW, neon_light={"range": 12, "brightness": 0.9})
    k.iron.box((0.1, 0.1, 0.5), at=(3.95, 0, 7.8))
    lantern(k.iron, k.lamp, (3.95, 0, 6.2), 0.8)
    k.iron.box((0.16, 0.7, 0.16), at=(-2.4, 0.6, 4.6))
    torus(k.rope, 0.6, 0.12, at=(-2.4, 0.78, 4.1), rot=(90, 0, 0), seg=9, sides=4)
    torus(k.rope, 0.66, 0.12, at=(-2.4, 0.94, 4.02), rot=(84, 0, 10), seg=9, sides=4)
    k.orange.ball(0.34, at=(-2.0, 0.95, 3.2), subdiv=1)
    tuft(k.leaf, (-3.3, 0.4, 0), rng, h=0.7, n=4)
    tuft(k.leaf, (-1.5, -0.5, 0), rng, h=0.6, n=4)
    return k.pieces()


def harbour_crane():
    """A roofed treadwheel crane, 18 tall: a wheel house on skids, its jib reaching 10 out over the
    water (+Y) with a slung crate. The base is 6.4 x 9 (y -7 to 2)."""
    rng = rng_for("HarbourCrane")
    k = Kit()
    k.new("lamp", "Lamp", "Neon", GLOW, neon_light={"range": 14, "brightness": 1.0})
    W, Y0, Y1, H = 2.7, -6.6, 1.2, 9.4
    for x in (-W, W):  # skids
        cbox(k.oak, (0.9, 9.4, 0.7), at=(x, (Y0 + Y1) / 2, 0.32), c=0.1)
    for y in (Y0 + 0.2, -2.7, Y1 - 0.2):
        k.oak.box((6.2, 0.7, 0.5), at=(0, y, 0.5))
    for i in range(5):  # a plank floor behind the wheel
        cbox(k.planks, (5.0, 0.5, 0.16), at=(0, Y1 - 0.6 - i * 0.56, 0.82), c=0.04)
    for x in (-W, W):
        for y in (Y0 + 0.2, Y1 - 0.2):
            k.oak.loft([sq(x, y, 0.42, 0.4), sq(x, y, 0.36, H + 0.3)])
            cbox(k.iron, (0.98, 0.98, 0.3), at=(x, y, 0.95), c=0.04)
        k.oak.box((0.5, Y1 - Y0 + 0.4, 0.6), at=(x, (Y0 + Y1) / 2, H))
        k.oak.box((0.44, Y1 - Y0 - 0.8, 0.5), at=(x, (Y0 + Y1) / 2, 4.9))  # the axle's bearing beam
        for s, y in ((1, Y0 + 1.5), (-1, Y1 - 1.5)):
            k.oak.box((0.32, 0.36, 3.6), at=(x, y, 7.6), rot=(-s * 40, 0, 0))
            k.oak.box((0.32, 0.36, 4.0), at=(x, y + s * 0.2, 2.4), rot=(s * 40, 0, 0))
    for y in (Y0 + 0.2, Y1 - 0.2):
        k.oak.box((2 * W, 0.5, 0.6), at=(0, y, H - 0.1))
    # the treadwheel
    cy, cz, R = -2.7, 5.3, 3.75
    with k.put(T(0, cy, cz, rot=(0, 0, 0))):
        for x in (-1.15, 1.15):
            ring = [(x, math.cos(a) * R, math.sin(a) * R) for a in [i / 14 * TAU for i in range(14)]]
            rings = []
            for i in range(14):
                a = i / 14 * TAU
                rings.append([(x + dx, math.cos(a) * r, math.sin(a) * r) for dx, r in ((-0.16, R - 0.5), (0.16, R - 0.5), (0.16, R), (-0.16, R))])
            hoop(k.honey, rings)
            for i in range(4):
                k.honey.box((0.22, 2 * R - 0.5, 0.34), at=(x + 0.02 * i, 0, 0), rot=(45 * i + 8, 0, 0))
        for i in range(18):
            a = (i + 0.5) / 18 * TAU
            k.planks.box((2.4, 0.9, 0.16), at=(0, math.cos(a) * (R - 0.14), math.sin(a) * (R - 0.14)), rot=(math.degrees(a) - 90, 0, 0))
        lathe(k.oak, [(0.4, -3.1), (0.4, 3.1)], rot=(0, 90, 0), seg=8)
        for x in (-2.9, 2.9):
            lathe(k.iron, [(0.52, -0.14), (0.52, 0.14)], at=(x, 0, 0), rot=(0, 90, 0), seg=8)
        for x in (1.7, 1.95, 2.2):
            torus(k.rope, 0.46, 0.13, at=(x, 0, 0), rot=(0, 90, 0), seg=8, sides=4)
    # the roof: navy shingles in courses on a gable along Y
    ridge, eave, over = 13.0, H + 0.2, 0.9
    hw = W + over
    for y in (Y0 + 0.2, Y1 - 0.2):
        xs = cuts(rng, -W, W, 0.8, 0.12)
        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2
            top = eave + (ridge - eave) * (1 - abs(mid) / hw) - 0.3
            slab(k.planks, rect(a + 0.03, b - 0.03, H - 0.3, top), y - 0.14, y + 0.14)
    ang = math.degrees(math.atan2(ridge - eave, hw))
    run = math.hypot(hw, ridge - eave)
    for s in (-1, 1):
        for i in range(5):
            t = (i + 0.5) / 5
            ys = cuts(rng, Y0 - 0.7, Y1 + 0.7, 1.15, 0.12)
            for a, b in zip(ys, ys[1:]):
                if i == 1 and s > 0 and abs((a + b) / 2 + 4.6) < 0.6:
                    continue  # a missing shingle
                k.navy.box((run / 5 + 0.2, b - a - 0.05, 0.18), at=(s * hw * (1 - t), (a + b) / 2, eave + (ridge - eave) * t + 0.06), rot=(0, s * (ang - 4), rng.uniform(-0.8, 0.8)))
        k.oak.box((run + 0.2, 0.3, 0.4), at=(s * hw / 2, Y1 + 0.62, (eave + ridge) / 2 - 0.16), rot=(0, s * ang, 0))
        k.oak.box((run + 0.2, 0.3, 0.4), at=(s * hw / 2, Y0 - 0.62, (eave + ridge) / 2 - 0.16), rot=(0, s * ang, 0))
        k.planks.box((run, Y1 - Y0 + 1.0, 0.12), at=(s * hw / 2, (Y0 + Y1) / 2, (eave + ridge) / 2 - 0.14), rot=(0, s * ang, 0))
    cbox(k.oak, (0.6, Y1 - Y0 + 1.8, 0.4), at=(0, (Y0 + Y1) / 2, ridge + 0.14), c=0.08)
    lathe(k.brass, [(0.1, ridge + 0.3), (0.3, ridge + 0.5), (0.26, ridge + 0.8), (0.08, ridge + 0.95)], at=(0, Y1 + 0.6, 0), seg=6, tip=ridge + 1.5)
    # the jib: two legs meeting over the water, a king post, stays, a sheave
    tip = Vector((0, 10.4, 17.2))
    for s in (-1, 1):
        k.mastw.tube([(s * 2.2, 0.6, 6.6), tuple(tip + Vector((s * 0.35, -0.6, -0.4)))], [0.42, 0.3], sides=6)
        k.iron.box((0.5, 0.7, 0.6), at=(s * 2.3, 0.85, 6.6))
        k.rope.tube([(s * 0.5, Y1 + 0.5, ridge + 0.1), tuple(tip + Vector((0, -0.4, 0.3)))], [0.1, 0.1], sides=4)
    for t in (0.35, 0.65):
        p = Vector((0, 0.6, 6.6)).lerp(tip + Vector((0, -0.6, -0.4)), t)
        k.mastw.box((2 * (2.2 + (0.35 - 2.2) * t) + 0.5, 0.3, 0.3), at=tuple(p))
    cbox(k.oak, (1.5, 1.2, 1.0), at=tuple(tip + Vector((0, -0.2, 0))), c=0.1, rot=(45, 0, 0))
    lathe(k.iron, [(0.62, -0.16), (0.62, 0.16)], at=tuple(tip + Vector((0, 0.3, -0.5))), rot=(0, 90, 0), seg=9)
    k.red.loft([[(x, 10.4 - y, 18.1 - h), (x + 0.14, 10.4 - y, 18.1 - h), (x + 0.14, 10.4 - y, 18.1 + h), (x, 10.4 - y, 18.1 + h)] for x, y, h in ((-0.07, 0.0, 0.5), (0.25, 0.8, 0.42), (-0.1, 1.6, 0.3), (0.15, 2.6, 0.05))])
    k.iron.box((0.12, 0.12, 1.2), at=(0, 10.4, 18.1))
    # the fall: from the drum up the jib and down to the load
    k.rope.tube([(1.95, -2.4, 5.7), (0.5, 1.6, 9.2), tuple(tip + Vector((0, -0.5, 0.3)))], [0.1] * 3, sides=4)
    hx, hy = 0.0, 11.3
    k.rope.tube([(hx, hy, 16.8), (hx, hy, 7.6)], [0.1, 0.1], sides=4)
    lathe(k.oak, [(0.3, 6.7), (0.46, 6.9), (0.46, 7.4), (0.2, 7.7)], at=(hx, hy, 0), seg=7)
    k.iron.tube([(hx, hy, 6.7), (hx, hy + 0.25, 6.4), (hx, hy + 0.1, 6.15), (hx, hy - 0.2, 6.25)], [0.1] * 4, sides=4)
    crate(k, (hx, hy, 2.6), 2.4, rot=(0, 2, 18))
    for a in range(4):
        q = math.radians(18 + 45 + 90 * a)
        k.rope.tube([(hx, hy, 6.2), (hx + math.cos(q) * 1.74, hy + math.sin(q) * 1.74, 5.0), (hx + math.cos(q) * 1.72, hy + math.sin(q) * 1.72, 2.6)], [0.08] * 3, sides=3)
    # a lantern under the gable, odds and ends round the base
    k.iron.tube([(0, Y1 + 0.2, 9.0), (0, Y1 + 1.1, 9.1)], [0.1, 0.08], sides=4)
    k.iron.box((0.09, 0.09, 0.3), at=(0, Y1 + 1.0, 8.96))
    lantern(k.iron, k.lamp, (0, Y1 + 1.0, 7.1), 1.0)
    barrel(k, (-3.9, -0.4, 0), 0.8, 2.0)
    coil(k.rope, (3.9, 0.4, 0.0), 0.72, 3, 0.13, seg=9)
    sack(k.canvas, (-3.8, -2.4, 0), rng, 1.1, 20, k.rope)
    return k.pieces()


# =============================================================================== collisions


def _box(x, y, z, sx, sy, sz, yaw=0.0):
    return dict(at=(round(x, 3), round(y, 3), round(z, 3)), size=(round(sx, 3), round(sy, 3), round(sz, 3)), yaw=round(yaw, 2))


def _between(x0, x1, y0, y1, z0, z1):
    return _box((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0)


def _steps_boxes():
    out = []
    for z0, y0 in FLIGHTS:
        for s in (-1, 1):
            # the newels (their outer side a little short, so they clear the doorsteps at |x| > 7.6; the
            # game's own cheek parts are there anyway)
            out.append(_box(s * 7.18, -(z0 + 0.72), y0 + 0.5, 0.8, 1.45, 5.0))
            out.append(_box(s * 7.18, -(z0 + 15.3), y0 - 8.3, 0.8, 1.45, 3.8))
    return out


def _terrace_boxes(east):
    s = 1 if east else -1
    out = []
    for z, h in ((123.52, -10), (153.52, -20)):  # the parapets
        out.append(_box(s * 26, -z, h + 1.0, 34.0, 1.16, 2.0))
    for z, h in ((123.1, wall_top(123.1)), (153.1, wall_top(153.1)), (163.1, wall_top(163.1))):  # the outer wall's piers
        out.append(_box(s * 44, -z, h - 0.6, 2.3, 1.8, 2.6))
    out.append(_box(s * 39.6, -91.4, -7.4, 4.8, 4.0, 5.2) if east else _box(s * 39.6, -128.0, -17.4, 4.8, 4.0, 5.2))  # the shed
    return out


def _breakwater_boxes():
    top = -28.5
    out = [_between(131.36, 133.0, -285.0, -192.3, top, top + 1.6)]
    out += [_between(123.9, 132.1, -191.1, -189.9, -30.2, -29.5), _between(123.9, 132.1, -192.2, -191.0, -30.2, -29.0)]
    out += [_box(x, -191.3, top, 1.3, 2.6, 2.6) for x in (123.5, 132.5)]
    out += [_box(132.15, -s, top + 1.1, 2.0, 2.0, 2.4) for s in BREAK_LAMPS]
    out += [_box(132.2, -285.0, top + 0.6, 2.1, 2.1, 2.8)]
    a0, a1, n = -math.radians(56), math.radians(196), 9
    for i in range(n):
        a = a0 + (a1 - a0) * (i + 0.5) / n
        out.append(_box(128 + math.cos(a) * 8.45, -(292 + math.sin(a) * 8.45), top + 0.8, 1.1, 4.3, 1.6, -math.degrees(a)))
    return out


COLLIDERS = {
    "HarbourSteps": _steps_boxes(),
    "HarbourTerraceWest": _terrace_boxes(False),
    "HarbourTerraceEast": _terrace_boxes(True),
    "HarbourBreakwater": _breakwater_boxes(),
    "HarbourLighthouse": [_box(0, 0, 18, 10.4, 4.3, 29, a) for a in (0, 45, 90, 135)] + [_box(0, 0, 1.6, 11.6, 4.8, 3.6, a) for a in (0, 45, 90, 135)] + [_between(-7.4, -3.5, -2.2, 2.2, 0, 6), _between(-2.6, 2.6, 4.5, 6.9, 0, 6.6), _between(-2.8, 2.8, 4.0, 7.65, -0.3, 0.3), _between(-2.55, 2.55, 4.0, 7.05, -0.3, 0.62), _box(4.4, 5.6, 0.95, 1.5, 1.5, 1.9)],
    "HarbourPier": [_between(-4.55, -4.05, 0, 16, 0, 3.15), _box(4.3, 4, 0.4, 0.9, 0.9, 3.4), _box(4.3, 12, 0.2, 0.9, 0.9, 2.8)],
    "HarbourPierEnd": [_between(-8.2, 8.2, 0, 16.2, -1.0, 0), _between(-8.45, -7.95, 2.4, 16.2, 0, 3.15), _between(-8.2, -1.8, 15.95, 16.45, 0, 3.15), _box(4.6, 10.6, 4.4, 1.2, 1.2, 8.8), _box(4.6, 10.6, 0.23, 2.6, 2.6, 0.5), _between(-7.3, -2.7, 11.0, 12.7, 0, 1.6), _between(-7.3, -2.7, 10.9, 11.3, 1.6, 3.0), _box(-4.7, 5.6, 0.7, 3.8, 2.6, 1.4, 14)]
    + [_box(x, y, 0.5, 1.0, 1.0, 3.0) for x, y in ((8.2, 3.4), (8.2, 13.4), (5.6, 16.2))],
    "HarbourShip": [
        _between(-6.7, 6.7, -8.7, 11.5, -3.0, 3.74),
        _between(-5.6, 5.6, -24.4, -8.6, -2.0, 7.2),
        _between(-5.2, 5.2, 11.4, 15.6, -2.5, 6.3),
        _between(-3.4, 3.4, 15.6, 19.2, -2.5, 6.3),
        _between(-1.6, 1.6, 19.2, 23.0, -2.0, 6.3),
        _between(-5.2, 5.2, -24.4, -23.8, 7.2, 8.8),
        *[_between(*sorted((s * 6.45, s * 7.1)), -8.7, 6.0, 3.7, 5.3) for s in (-1, 1)],
        *[_between(*sorted((s * 6.0, s * 6.75)), 6.0, 11.5, 3.7, 5.3) for s in (-1, 1)],
        *[_between(*sorted((s * 5.5, s * 6.3)), -20.0, -8.7, 7.2, 8.8) for s in (-1, 1)],
        _between(-3.7, 3.7, -8.95, -8.55, 7.2, 8.8),
        *[_between(*sorted((s * 3.95, s * 5.85)), -8.6, -5.4, 3.7, z) for s, z in ((-1, 5.4), (1, 5.4))],
        *[_between(*sorted((s * 3.95, s * 5.85)), -8.6, -7.0, 3.7, z) for s, z in ((-1, 6.5), (1, 6.5))],
        _box(0, 9.0, 11, 1.5, 1.5, 15), _box(0, -1.0, 12, 1.5, 1.5, 17), _box(0, -14.6, 13, 1.3, 1.3, 12),
        _between(-1.95, 1.95, 1.8, 5.8, 3.7, 4.4), _box(0, -18.8, 8.4, 2.2, 1.4, 2.6),
    ],
    "HarbourSloop": [_between(-3.6, 3.6, -12.2, 5.0, -1.8, 1.55), _between(-2.4, 2.4, 5.0, 9.6, -1.4, 1.9), _between(-1.2, 1.2, 9.6, 13.0, -0.8, 2.7), _between(-2.2, 2.2, -8.9, -4.3, 1.5, 5.4), _box(0, 2.4, 9, 0.9, 0.9, 15)],
    "HarbourRowBoat": [_between(-1.8, 1.8, -4.6, 2.6, -0.95, 0.5), _between(-0.9, 0.9, 2.6, 4.6, -0.9, 0.8)],
    "HarbourBuoy": [_box(0, 0, -0.3, 2.8, 2.8, 2.8), _box(0, 0, 2.8, 1.2, 1.2, 4.0)],
    "HarbourBollard": [_box(0, 0, 1.0, 1.5, 1.5, 2.1)],
    "HarbourCrane": [_between(-3.2, 3.2, -7.4, 2.0, 0, 0.7)] + [_box(x, y, 5, 0.9, 0.9, 9.4) for x in (-2.7, 2.7) for y in (-6.4, 1.0)] + [_box(0, -2.7, 5.3, 2.8, 7.4, 7.4), _box(-3.9, -0.4, 1.0, 1.6, 1.6, 2.0), _box(0, 11.3, 3.8, 2.8, 2.8, 2.4, 18)],
    "HarbourNetRack": [_box(x, 0, 2.6, 0.7, 0.9, 5.3) for x in (-4.0, 4.0)] + [_box(0, 0.05, 3.2, 7.6, 0.5, 4.0)],
    "HarbourLobsterPots": [_box(-0.2, 0.1, 1.3, 4.0, 2.6, 2.6), _box(-2.0, 2.0, 0.65, 2.4, 1.8, 1.3, -8)],
    "HarbourFishCrates": [_box(0.1, -0.4, 0.72, 4.0, 1.7, 1.45), _box(0.5, 1.2, 0.45, 2.0, 1.3, 0.9, 12), _box(-2.1, 0.7, 0.5, 1.2, 1.2, 1.0)],
    "HarbourRopeCoil": [_box(0, 0, 0.55, 2.0, 2.0, 1.1)],
    "HarbourAnchor": [_box(0, -0.2, 1.0, 4.6, 1.5, 2.2), _box(0.5, 0.9, 3.6, 1.0, 1.4, 4.4)],
    "HarbourLamp": [_box(0, 0, 0.85, 1.6, 1.6, 1.8), _box(0, 0, 5, 0.6, 0.6, 7)],
    "HarbourCargo": [_between(-3.4, 3.4, -2.9, 2.5, 0, 2.7), _between(-2.0, 3.6, -2.9, 0.3, 2.7, 5.0), _box(-1.6, 1.0, 3.6, 1.6, 1.6, 2.0)],
    "HarbourFishTable": [_between(-2.6, 2.6, -1.4, 1.3, 2.3, 2.75), _between(-2.3, 2.3, -1.1, 1.1, 0, 2.3), _box(0.5, 2.1, 1.4, 1.1, 1.1, 2.8), _box(2.9, -1.2, 0.5, 1.2, 1.2, 1.0)],
    "HarbourSign": [_box(-2.4, 0, 4.8, 0.9, 0.9, 9.6)],
}

# (Blender axes; the hub-coordinate models' points are hub coordinates)
POINTS = {
    "HarbourLighthouse": {"Door": (0.0, 8.6, 0.0), "Light": (0.0, 0.0, 36.5), "Smoke": (-6.4, -1.0, 7.3)},
    "HarbourPierEnd": {"Bench": (-5.0, 12.6, 1.6)},
    "HarbourShip": {"Deck": (0.0, -4.0, 3.74), "Wheel": (0.0, -20.6, 7.2), "Nest": (0.0, -0.7, 20.0)},
    "HarbourCrane": {"Hook": (0.0, 11.3, 6.2), "Wheel": (0.0, -2.7, 5.3)},
    "HarbourFishTable": {"Seller": (0.0, -2.6, 0.0)},
}


MODELS = {
    "HarbourSteps": harbour_steps,
    "HarbourTerraceWest": harbour_terrace_west,
    "HarbourTerraceEast": harbour_terrace_east,
    "HarbourQuayWest": harbour_quay_west,
    "HarbourQuayEast": harbour_quay_east,
    "HarbourQuayMid": harbour_quay_mid,
    "HarbourBreakwater": harbour_breakwater,
    "HarbourLighthouse": harbour_lighthouse,
    "HarbourPier": harbour_pier,
    "HarbourPierEnd": harbour_pier_end,
    "HarbourShip": harbour_ship,
    "HarbourSloop": harbour_sloop,
    "HarbourRowBoat": harbour_rowboat,
    "HarbourBuoy": harbour_buoy,
    "HarbourBollard": harbour_bollard,
    "HarbourCrane": harbour_crane,
    "HarbourNetRack": harbour_net_rack,
    "HarbourLobsterPots": harbour_lobster_pots,
    "HarbourFishCrates": harbour_fish_crates,
    "HarbourRopeCoil": harbour_rope_coil,
    "HarbourAnchor": harbour_anchor,
    "HarbourLamp": harbour_lamp,
    "HarbourCargo": harbour_cargo,
    "HarbourFishTable": harbour_fish_table,
    "HarbourSign": harbour_sign,
}
