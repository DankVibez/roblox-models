"""The harbour hub's ground (Bot in an RPG's Hub.luau, PLAN.md section 8.1): wooded hills round the
back of the town, the grass slope from the overlook down to the quay, two headlands that close the
bay, sandy shores and the sea bed. It replaces Roblox terrain, which kept bulging through paving
and lumping the hills into domes; only the sea's water stays terrain (one flat block).

Unlike the other models this is built in world coordinates: every chunk's origin is the hub's
origin (the middle of the spawn plaza, at the town's ground level), so the game builds each one at
CFrame.identity. Roblox axes are used below (x east, y up, z south); `_v` turns them into Blender's.

The ground is one height field on a grid that's 8 studs fine round the hub and coarser further out,
cut into 256-stud chunks HubTerrain_<col>_<row> (col 0 starts at x = -1024, row 0 at z = -1024).
Each chunk has up to four pieces, one per material: Grass, Rock (steep faces), Sand (shores and the
sea bed) and Stones (outcrops). Every chunk shares its edge vertices with its neighbours, so there
are no cracks. No UVs: Roblox projects materials onto UV-less meshes at the same scale as parts,
so the grass matches the town's Grass baseplate.

Where the town's stonework meets the ground the heights are exact (see `ground`):
- the town is the baseplate at y = 0; the ground under it sits at -1 and is left out
- beside the stepped blocks (|x| > 44) the slope runs half a stud under Hub.terrainHeight, the line
  the walls were built along, so the walls always stand above the grass
- holes for the stepped blocks, the quay and the two warehouse cuts, whose edges hide inside walls
- the quay top is y = -30 and the sea's surface y = -33

The meshes are only for looking at: they have no collision. Roblox's convex decomposition of a big
open sheet fills its valleys (tested: 30-47 studs over the grass in places), so the game builds the
ground you walk on itself, from the same heights: `write_heights` writes the grid round the hub as a
Luau module (the game's HubGroundData), and the game's HubGround turns it into invisible wedges and
plates, and plants the trees on it. Rerun it whenever the shape changes:
    blender -b --factory-startup --python-expr "import sys; sys.path.insert(0, r'<lib>/blender');
        import hub_terrain; hub_terrain.write_heights(r'<game>/src/ServerScriptService/Server/HubGroundData.luau')"
"""

import math

import bmesh
from mathutils import Vector, noise

from lowpoly import Piece, rng_for

GRASS = (98, 152, 66)  # the hub's GRASS, the baseplate's colour
ROCK = (128, 122, 114)
SAND = (214, 196, 148)
STONE = (140, 134, 126)

SPAN = 1024  # the ground covers x and z from -SPAN to SPAN
CHUNK = 256
EDGE_Z = 86  # the overlook: the baseplate (town level, y = 0) ends here
BLOCK_X = 44  # the stepped blocks fill |x| < 44 south of the overlook
QUAY_Y = -30
QUAY_X = 150  # the quay's ends
QUAY_BACK = 164  # the hillside meets the quay (inside its back wall, z 160-166)
QUAY_EDGE = 192  # the quay's sea edge
CUT_X = (88, 128)  # the warehouse cuts: |x| between these, from z = 124 to the quay
CUT_Z = 124
TOWN_R = 132  # the hills start this far from the plaza
SEA_Y = -33

# the part of the grid the game gets as numbers (HubGroundData): the town's bounds (x +-150,
# z -126..330) and where its trees grow (x +-260, z -330..175), with a margin
DATA_X = (-264, 264)
DATA_Z = (-336, 336)


def _clamp(t, a=0.0, b=1.0):
    return a if t < a else b if t > b else t


def _smooth(a, b, t):
    t = _clamp((t - a) / (b - a))
    return t * t * (3 - 2 * t)


def _fbm(x, z, scale, octaves=4, seed=0):
    total, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
    for i in range(octaves):
        p = Vector((x * freq / scale + seed * 31.7 + i * 7.13, z * freq / scale - seed * 12.9 + i * 3.71, seed * 4.3 + i * 1.37))
        total += amp * noise.noise(p, noise_basis="PERLIN_NEW")
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return total / norm


def terrain_height(z):
    """Hub.luau's terrainHeight: the line the walls beside the steps were built along."""
    return QUAY_Y * _clamp((z - 80) / 84)


def _low(x, z):
    """The ground the hills stand on: under the town, the slope to the quay, quay level, the shore
    and the sea bed."""
    ax = abs(x)
    if z < EDGE_Z - 0.01:
        return -1.0  # under the baseplate
    if z < QUAY_EDGE:
        slope = terrain_height(z) - 0.5
        # away from the walls the top of the slope rounds over to meet the overlook's edge (by the
        # walls it stays under their tops, which run 1.4 over terrainHeight)
        meet = _smooth(52, 68, ax) * (1 - _smooth(EDGE_Z, 106, z))
        y = slope * (1 - meet)
        # a little unevenness, none within a few studs of the walls and the quay
        calm = _smooth(BLOCK_X + 2, BLOCK_X + 10, ax) * (1 - _smooth(150, 162, z)) * _smooth(EDGE_Z + 2, EDGE_Z + 12, z)
        lo, hi = CUT_X
        calm *= 1 - _smooth(lo - 10, lo - 2, ax) * (1 - _smooth(hi + 2, hi + 10, ax)) * _smooth(CUT_Z - 10, CUT_Z - 2, z)
        y += calm * 0.8 * _fbm(x, z, 40, 3, seed=7)
        return max(y, QUAY_Y - 0.4)
    # the sea: a sandy shore beyond the quay's ends, deep water right off the quay wall
    shore = QUAY_EDGE + 8 + 10 * _fbm(x, 0, 120, 3, seed=3)
    beach = QUAY_Y - 0.4 + (-54 + QUAY_Y + 0.4) * _smooth(shore, shore + 120, z)
    off_quay = -40 + (-54 + 40) * _smooth(QUAY_EDGE, 300, z)
    w = _smooth(QUAY_X, QUAY_X + 80, ax)
    y = off_quay + (beach - off_quay) * w
    return y + 2.0 * _fbm(x, z, 90, 3, seed=5) * _smooth(QUAY_EDGE, QUAY_EDGE + 40, z)


def _hills(x, z):
    """The hills round the back of the town and along the coast. None within the town or beside
    the harbour slope; they come down to the shore south of z = 90."""
    d = _outside(x, z)
    if d <= 0:
        return 0.0
    rise = 116 * (1 - math.exp(-d / 220)) * _smooth(0, 160, d)
    rise *= 1 + 0.35 * _fbm(x, z, 360, 3, seed=1)
    rise += 11 * _fbm(x, z, 130, 4, seed=2) * _smooth(20, 160, d)
    for px, pz, ph, pr in PEAKS:
        g = math.exp(-((x - px) ** 2 + (z - pz) ** 2) / (pr * pr))
        rise += ph * g * _smooth(10, 90, d)
    rise = max(rise, 0.0)
    # down to the sea along a coastline that wanders
    wander = 50 * _fbm(x, 0, 260, 2, seed=21)
    return rise * (1 - _smooth(60 + wander, 320 + wander, z))


# peaks behind the town, so the hills have a skyline: (x, z, extra height, radius)
PEAKS = [(70, -310, 30, 80), (-160, -300, 26, 75), (-280, -190, 30, 85), (290, -180, 32, 90), (0, -470, 70, 170), (-330, -330, 55, 150), (350, -360, 62, 160), (-560, -120, 48, 170), (590, -100, 52, 170), (-160, -620, 60, 200), (220, -640, 66, 200)]


# the headlands' spines, (x, z, height) from where they leave the hills to their tips in the sea
SPINE = [(272, 40, 52), (332, 200, 38), (370, 330, 24), (394, 420, 4)]
WIDTH = [175, 155, 125, 85]


def _headland(x, z):
    """The two arms of land closing the bay: a ridge falling toward the sea, with a rocky tip."""
    best = -1e9
    for s in (-1, 1):
        px = s * x
        for (x0, z0, h0), (x1, z1, h1), w0, w1 in zip(SPINE, SPINE[1:], WIDTH, WIDTH[1:]):
            dx, dz = x1 - x0, z1 - z0
            t = _clamp(((px - x0) * dx + (z - z0) * dz) / (dx * dx + dz * dz))
            cx, cz = x0 + dx * t, z0 + dz * t
            dist = math.hypot(px - cx, z - cz)
            if dist > max(w0, w1) * 1.6:
                continue
            # a wobbly coastline rather than a straight one
            width = (w0 + (w1 - w0) * t) * (1 + 0.22 * _fbm(x, z, 70, 3, seed=11))
            u = dist / width
            if u >= 1.25:
                continue
            top = h0 + (h1 - h0) * t + 10 * _fbm(x, z, 70, 3, seed=13)
            fall = (1 - min(u, 1.0) ** 2) ** 1.4  # a rounded back that drops off toward the sea
            y = -50 + (top + 50) * fall - 30 * _clamp(u - 1.0) / 0.25
            best = max(best, y)
    return best


def _outside(x, z):
    """How far (x, z) is outside the town and the harbour slope, where no hill may rise."""
    if z <= 0:
        return math.hypot(x, z) - TOWN_R
    return abs(x) - (TOWN_R + 38 * _smooth(0, 70, z))


def ground(x, z):
    """The height of the ground at (x, z), in Roblox studs."""
    low = _low(x, z)
    y = low + _hills(x, z)
    head = _headland(x, z)
    if head > low:
        y = max(y, low + (head - low) * _smooth(-20, 140, _outside(x, z)))
    return y


def _removed(cx, cz):
    """Cells left out: they're under the stepped blocks, the quay or the warehouse cuts."""
    ax = abs(cx)
    if EDGE_Z <= cz < QUAY_EDGE and ax < BLOCK_X:
        return True  # the stepped blocks and the quay between them
    if QUAY_BACK <= cz < QUAY_EDGE and ax < QUAY_X:
        return True  # the quay
    if CUT_Z <= cz < QUAY_EDGE and CUT_X[0] <= ax <= CUT_X[1]:
        return True  # the warehouse cuts
    return False


def _spacing(v):
    if -400 <= v < 400:
        return 8
    if -704 <= v < 704:
        return 16
    return 32


def _lines(forced):
    pts = set(forced)
    v = -SPAN
    while v < SPAN:
        pts.add(v)
        v += _spacing(v)
    pts.add(SPAN)
    return sorted(pts)


XS = _lines([-QUAY_X, -BLOCK_X, BLOCK_X, QUAY_X])
ZS = _lines([EDGE_Z, CUT_Z, QUAY_BACK])


def _v(x, y, z):
    """Roblox (x, y, z) -> Blender (x, y, z)."""
    return (x, -z, y)


class TerrainPiece(Piece):
    """A height-field piece: its faces always face up (recalculating normals on an open sheet can
    flip it)."""

    def build(self):
        import bpy

        for f in self.bm.faces:
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()

        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for poly in mesh.polygons:
            poly.use_smooth = False
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


_HEIGHTS = None


def _heights():
    """Every grid vertex's height, worked out once per Blender run."""
    global _HEIGHTS
    if _HEIGHTS is None:
        _HEIGHTS = [[ground(x, z) for x in XS] for z in ZS]
    return _HEIGHTS


def _material(a, b, c):
    """Grass, Rock or Sand for a triangle (Roblox points)."""
    cy = (a[1] + b[1] + c[1]) / 3
    cx = (a[0] + b[0] + c[0]) / 3
    cz = (a[2] + b[2] + c[2]) / 3
    u = Vector(b) - Vector(a)
    v = Vector(c) - Vector(a)
    n = u.cross(v)
    steep = math.degrees(math.acos(_clamp(abs(n.y) / max(n.length, 1e-9))))
    if cy < SEA_Y + 3.6 and (cz > QUAY_EDGE or abs(cx) > QUAY_X):
        return "Sand"
    if steep > 50:
        return "Rock"
    return "Grass"


_OUTCROPS = None


def _outcrops():
    """Rocky outcrops on the hills and the headlands: (x, z, size, seed), worked out once."""
    global _OUTCROPS
    if _OUTCROPS is None:
        _OUTCROPS = _place_outcrops()
    return _OUTCROPS


def _place_outcrops():
    rng = rng_for("HubTerrainRocks")
    out = []
    tries = 0
    while len(out) < 34 and tries < 4000:
        tries += 1
        x = rng.uniform(-700, 700)
        z = rng.uniform(-700, 440)
        h = _hills(x, z)
        y = ground(x, z)
        near_bay = _headland(x, z) > _low(x, z) + h + 4
        if (h < 14 and not near_bay) or y < SEA_Y + 2:
            continue
        if math.hypot(x, z) < 210 and z < 0:  # keep them off the slopes you can walk up
            continue
        if abs(x) < 170 and z > -140:
            continue
        if any(math.hypot(x - ox, z - oz) < 60 for ox, oz, _, _ in out):
            continue
        out.append((x, z, rng.uniform(5, 11), rng.randrange(10**6)))
    return out


def _stone(piece, x, z, size, seed):
    """A lumpy, faceted lump of rock sunk into the ground, with a smaller one beside it."""
    rng = rng_for("HubStone", seed)
    for k in range(2):
        s = size * (1.0 if k == 0 else rng.uniform(0.4, 0.6))
        ox = 0 if k == 0 else rng.uniform(0.9, 1.3) * size * math.cos(rng.uniform(0, math.tau))
        oz = 0 if k == 0 else rng.uniform(0.9, 1.3) * size * math.sin(rng.uniform(0, math.tau))
        px, pz = x + ox, z + oz
        y = ground(px, pz) - s * 0.35
        squash = (rng.uniform(1.0, 1.5), rng.uniform(0.9, 1.3), rng.uniform(0.55, 0.8))
        verts = piece.ball(s, at=_v(px, y, pz), squash=squash, subdiv=1, rot=(0, 0, rng.uniform(0, 360)))
        piece.jitter(verts, s * 0.16, rng)


def chunk(col, row):
    """The pieces of one 256-stud chunk."""
    x0, z0 = -SPAN + col * CHUNK, -SPAN + row * CHUNK
    collide = "None"  # see the module's docstring: the game builds the collision
    pieces = {
        "Grass": TerrainPiece("Grass", "Grass", GRASS, collide=collide),
        "Rock": TerrainPiece("Rock", "Slate", ROCK, collide=collide),
        "Sand": TerrainPiece("Sand", "Sand", SAND, collide=collide),
    }
    verts = {name: {} for name in pieces}
    heights = _heights()
    xi = [i for i, x in enumerate(XS) if x0 <= x <= x0 + CHUNK]
    zi = [j for j, z in enumerate(ZS) if z0 <= z <= z0 + CHUNK]

    def vert(name, i, j):
        key = (i, j)
        cache = verts[name]
        if key not in cache:
            cache[key] = pieces[name].bm.verts.new(_v(XS[i], heights[j][i], ZS[j]))
        return cache[key]

    for j in zi[:-1]:
        for i in xi[:-1]:
            xa, xb, za, zb = XS[i], XS[i + 1], ZS[j], ZS[j + 1]
            if _removed((xa + xb) / 2, (za + zb) / 2):
                continue
            corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            ys = [heights[b][a] for a, b in corners]
            hidden = zb <= EDGE_Z  # north of the overlook, ground below y = 0 is inside the baseplate
            if hidden and max(ys) < -0.25:
                continue
            # split along the diagonal whose ends are closer in height, so ridges stay sharp
            if abs(ys[0] - ys[2]) <= abs(ys[1] - ys[3]):
                tris = [(0, 1, 2), (0, 2, 3)]
            else:
                tris = [(0, 1, 3), (1, 2, 3)]
            for tri in tris:
                pts = [(XS[corners[k][0]], ys[k], ZS[corners[k][1]]) for k in tri]
                if hidden and max(p[1] for p in pts) < -0.25:
                    continue
                name = _material(*pts)
                bm_verts = [vert(name, *corners[k]) for k in tri]
                try:
                    pieces[name].bm.faces.new(bm_verts)
                except ValueError:
                    pass
    out = [p for p in pieces.values()]
    stones = Piece("Stones", "Slate", STONE, collide=collide)
    for x, z, size, seed in _outcrops():
        if x0 <= x < x0 + CHUNK and z0 <= z < z0 + CHUNK:
            _stone(stones, x, z, size, seed)
    out.append(stones)
    return out


COLS = SPAN * 2 // CHUNK


def _maker(c, r):
    return lambda: chunk(c, r)


MODELS = {f"HubTerrain_{c}_{r}": _maker(c, r) for c in range(COLS) for r in range(COLS)}


def write_heights(path):
    """Writes the grid's heights round the hub (DATA_X, DATA_Z) as a Luau module for the game."""
    heights = _heights()
    xi = [i for i, x in enumerate(XS) if DATA_X[0] <= x <= DATA_X[1]]
    zi = [j for j, z in enumerate(ZS) if DATA_Z[0] <= z <= DATA_Z[1]]
    num = lambda v: (f"{v:.3f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v)))
    lines = [
        "--!strict",
        "-- GENERATED by roblox-models/blender/hub_terrain.py (write_heights). Don't edit by hand.",
        "-- The hub's Blender ground round the town, as numbers: grid lines along x and z, and the",
        "-- height at every crossing (h[j][i] is at xs[i], zs[j]). HubGround reads it.",
        "",
        "return {",
        "\txs = { " + ", ".join(num(XS[i]) for i in xi) + " },",
        "\tzs = { " + ", ".join(num(ZS[j]) for j in zi) + " },",
        "\th = {",
    ]
    for j in zi:
        lines.append("\t\t{ " + ", ".join(num(round(heights[j][i], 3)) for i in xi) + " },")
    lines += ["\t},", "}", ""]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(f"[heights] {len(xi)} x {len(zi)} -> {path}")
