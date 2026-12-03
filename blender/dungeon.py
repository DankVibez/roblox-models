"""The dungeon kit: ruined stone walls and pillars, a gateway arch with double doors, wall torches,
a treasure chest with a lid that opens, the exit portal, flagstone paths and the spawn circle.

Sized for 18-stud walls on a 4-stud line and 18-stud doorways. A wall panel is 13 long and is laid
between pillars 8 to 17 studs apart: its ends tuck into the pillars, so one panel fits any spacing
in that range. Mossy grey stone suits a meadow ruin; other dungeons can get their own sets.

Hinged models have their origin on the hinge: GateDoor on its left edge (the leaf runs along +X),
TreasureChestLid on the chest's back top edge (the lid runs along +Y, the chest's front).
WallTorch's origin is on the wall it hangs from; it sticks out along +Y.
"""

import math

from lowpoly import Piece, rng_for

STONE = (126, 130, 142)
STONE_DARK = (100, 104, 118)
MORTAR = (66, 68, 78)
MOSS = (92, 136, 62)
IRON = (58, 58, 66)
WOOD = (124, 86, 52)
WOOD_DARK = (100, 68, 42)
GOLD = (226, 180, 72)
PORTAL = (110, 220, 255)

WALL_H = 18.0


def _moss_cap(moss, rng, x, y, z, w, d, hang=0.5):
    """A clump of moss lying on a top surface at height z, sometimes trailing down one face."""
    v = moss.box((w * rng.uniform(0.5, 0.95), d * rng.uniform(0.75, 1.05), rng.uniform(0.22, 0.4)), at=(x + rng.uniform(-0.3, 0.3), y, z + 0.08))
    moss.jitter(v, 0.08, rng)
    if rng.random() < hang:
        side = rng.choice((-1, 1))
        drop = rng.uniform(0.6, 1.7)
        v = moss.box((w * rng.uniform(0.25, 0.5), 0.18, drop), at=(x + rng.uniform(-0.4, 0.4), y + side * (d / 2 + 0.06), z - drop / 2 + 0.15))
        moss.jitter(v, 0.05, rng)


# ------------------------------------------------------------------------------- walls


def ruin_wall(seed):
    def make():
        rng = rng_for("RuinWall", seed)
        light = Piece("Stone", "Slate", STONE, collide="Box")
        dark = Piece("StoneDark", "Slate", STONE_DARK, collide="Box")
        mortar = Piece("Mortar", "Slate", MORTAR, collide="None")
        moss = Piece("Moss", "Grass", MOSS, collide="None")
        length, thick = 13.0, 3.6
        half = length / 2
        # dark core, so the joints between blocks read as mortar instead of daylight
        mortar.box((length - 0.1, thick - 0.5, WALL_H - 1.6), at=(0, 0, (WALL_H - 1.6) / 2))
        # courses: a footing of big blocks, then rows of 1.5 to 2.1 up to the top
        rows = [(0.0, 1.4)]
        z = 1.4
        while z < WALL_H - 0.05:
            h = rng.uniform(1.5, 2.1)
            if WALL_H - z - h < 1.2:
                h = WALL_H - z
            rows.append((z, h))
            z += h
        for r, (z0, h) in enumerate(rows):
            top_row = r == len(rows) - 1
            footing = r == 0
            x = -half - rng.uniform(0, 1.6)  # running bond: each row starts somewhere else
            dropped_last = False
            while x < half:
                w = rng.uniform(2.6, 3.8) if footing else rng.uniform(2.0, 3.4)
                x0, x1 = max(x, -half), min(x + w, half)
                x += w
                if x1 - x0 < 0.6:
                    continue
                cx = (x0 + x1) / 2
                if top_row and not dropped_last and rng.random() < 0.22:
                    # a fallen block: the wall top is ragged, with moss where it was
                    dropped_last = True
                    _moss_cap(moss, rng, cx, 0, z0, x1 - x0, thick, hang=0.3)
                    continue
                dropped_last = False
                hh = h + (rng.uniform(-0.35, 0.3) if top_row else 0)
                p = dark if rng.random() < 0.35 else light
                depth = (thick + 0.4) if footing else thick - rng.uniform(0, 0.22)
                v = p.box((x1 - x0 - 0.16, depth, hh - 0.16), at=(cx, rng.uniform(-0.06, 0.06), z0 + hh / 2), rot=(0, rng.uniform(-1.2, 1.2), 0))
                p.jitter(v, 0.06, rng)
                if top_row and rng.random() < 0.6:
                    _moss_cap(moss, rng, cx, 0, z0 + hh - 0.08, x1 - x0, thick)
        # grass along the foot
        for side in (-1, 1):
            v = moss.box((length, 0.6, 0.45), at=(0, side * (thick / 2 + 0.42), 0.18))
            moss.jitter(v, 0.12, rng)
        return [light, dark, mortar, moss]

    return make


def ruin_pillar(broken=False):
    def make():
        rng = rng_for("RuinPillar", int(broken))
        collide = "Hull" if broken else "Box"
        light = Piece("Stone", "Slate", STONE, collide=collide)
        dark = Piece("StoneDark", "Slate", STONE_DARK, collide=collide)
        rubble = Piece("Rubble", "Slate", STONE_DARK, collide="None")
        moss = Piece("Moss", "Grass", MOSS, collide="None")
        dark.jitter(dark.box((5.8, 5.8, 1.3), at=(0, 0, 0.65)), 0.07, rng)  # plinth
        top = 9.4 if broken else WALL_H - 0.4
        z, i = 1.3, 0
        while z < top - 0.3:
            h = min(rng.uniform(2.0, 2.6), top - z)
            if top - z - h < 1.0:
                h = top - z
            p = dark if i % 2 else light
            w = rng.uniform(4.4, 4.7)
            v = p.box((w, w, h - 0.12), at=(rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), z + h / 2), rot=(0, 0, rng.uniform(-4, 4)))
            p.jitter(v, 0.07, rng)
            z += h
            i += 1
        if broken:
            # the snapped-off drum, tipped over on top, and the rest of the column at its foot
            v = light.box((4.4, 4.4, 1.6), at=(0.4, 0.2, z + 0.55), rot=(rng.uniform(10, 16), rng.uniform(-8, 8), 20))
            light.jitter(v, 0.2, rng)
            for _ in range(6):
                a = rng.uniform(0, math.tau)
                r = rng.uniform(3.4, 4.8)
                s = rng.uniform(0.8, 1.7)
                v = rubble.box((s, s * rng.uniform(0.7, 1.1), s * 0.7), at=(math.cos(a) * r, math.sin(a) * r, s * 0.3), rot=(rng.uniform(-15, 15), rng.uniform(-15, 15), rng.uniform(0, 90)))
                rubble.jitter(v, 0.12, rng)
            _moss_cap(moss, rng, 0, 0, z - 0.1, 4.0, 4.0)
        else:
            light.jitter(light.box((5.8, 5.8, 0.9), at=(0, 0, z + 0.45)), 0.06, rng)  # capital
            dark.jitter(dark.box((5.0, 5.0, 0.6), at=(0, 0, z + 1.2)), 0.05, rng)
            _moss_cap(moss, rng, rng.uniform(-0.6, 0.6), 0, z + 1.45, 4.2, 4.4, hang=0.8)
        for k in range(4):
            a = k * math.pi / 2
            v = moss.box((5.6, 0.6, 0.4), at=(math.cos(a) * 3.1, math.sin(a) * 3.1, 0.15), rot=(0, 0, math.degrees(a) + 90))
            moss.jitter(v, 0.12, rng)
        return [light, dark, rubble, moss]

    return make


# ------------------------------------------------------------------------------- gateway


def gate_arch():
    """The lintel over an 18-stud doorway, resting on the doorway's two pillars."""
    rng = rng_for("GateArch")
    light = Piece("Stone", "Slate", STONE, collide="None")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="None")
    moss = Piece("Moss", "Grass", MOSS, collide="None")
    span, bottom, height, thick = 26.0, 15.6, 3.0, 4.0
    blocks = 7
    w = span / blocks
    for i in range(blocks):
        x = -span / 2 + w * (i + 0.5)
        if i == blocks // 2:
            # the keystone stands proud, wider at the top
            v = dark.box((w - 0.1, thick + 0.5, height + 1.3), at=(x, 0, bottom - 0.3 + (height + 1.3) / 2), taper=(1.25, 1.0))
            dark.jitter(v, 0.05, rng)
            _moss_cap(moss, rng, x, 0, bottom + height + 1.0, w, thick, hang=0.0)
            continue
        p = light if i % 2 == 0 else dark
        v = p.box((w - 0.14, thick - rng.uniform(0, 0.2), height - rng.uniform(0, 0.25)), at=(x, rng.uniform(-0.05, 0.05), bottom + height / 2), rot=(0, rng.uniform(-1.5, 1.5), 0))
        p.jitter(v, 0.06, rng)
        if rng.random() < 0.55:
            _moss_cap(moss, rng, x, 0, bottom + height - 0.1, w, thick)
    return [light, dark, moss]


def gate_door():
    """One leaf of the double doors, hinged at the origin and running 8.5 studs along +X. Both faces
    are the same, so the other leaf is this one turned around."""
    rng = rng_for("GateDoor")
    planks = Piece("Planks", "WoodPlanks", WOOD, collide="None")
    dark = Piece("PlanksDark", "WoodPlanks", WOOD_DARK, collide="None")
    iron = Piece("Iron", "Metal", IRON, collide="None")
    length, height, thick = 8.5, 15.4, 0.8
    boards = 5
    w = length / boards
    for i in range(boards):
        p = dark if i % 2 else planks
        h = height - rng.uniform(0, 0.2)
        p.jitter(p.box((w - 0.08, thick, h), at=(w * (i + 0.5), 0, h / 2)), 0.03, rng)
    # Z braces on both faces, between the straps
    for z0, z1 in ((2.4, 7.7), (7.7, 13.0)):
        rise = z1 - z0
        run = length - 1.2
        angle = math.degrees(math.atan2(rise, run))
        for side in (-1, 1):
            dark.box((math.hypot(rise, run), 0.2, 0.7), at=(length / 2, side * (thick / 2 + 0.1), (z0 + z1) / 2), rot=(0, -angle, 0))
    # iron straps right through the leaf, hinge knuckles and rivets
    for z in (2.4, 7.7, 13.0):
        iron.box((length - 0.15, thick + 0.36, 0.7), at=(length / 2 - 0.05, 0, z))
        iron.cyl(0.38, 0.38, 1.2, at=(0, 0, z - 0.6), segments=8)
        for k in range(6):
            x = 0.9 + k * (length - 1.6) / 5
            for side in (-1, 1):
                iron.box((0.24, 0.12, 0.24), at=(x, side * (thick / 2 + 0.22), z))
    # ring pulls by the free edge
    for side in (-1, 1):
        y = side * (thick / 2 + 0.3)
        cx, cz, r = length - 1.3, 6.7, 0.6
        pts = [(cx + r * math.sin(a), y, cz - r + r * math.cos(a)) for a in [k / 12 * math.tau for k in range(12)]]
        iron.tube(pts + [pts[0]], [0.09] * 13, sides=4)
        iron.box((0.7, 0.14, 0.7), at=(cx, side * (thick / 2 + 0.08), cz))
    return [planks, dark, iron]


# ------------------------------------------------------------------------------- props


def wall_torch():
    iron = Piece("Iron", "Metal", IRON, collide="None")
    handle = Piece("Handle", "Wood", WOOD_DARK, collide="None")
    wrap = Piece("Wrap", "Fabric", (96, 74, 54), collide="None")
    flame = Piece("Flame", "Neon", (255, 140, 50), collide="None", neon_light={"range": 18, "brightness": 1.4}, transparency=0.2)
    core = Piece("FlameCore", "Neon", (255, 224, 132), collide="None")
    iron.box((1.0, 0.24, 1.8), at=(0, 0.12, -0.2))  # wall plate
    iron.tube([(0, 0.2, -0.7), (0, 0.9, -0.55), (0, 1.3, 0.05)], [0.13, 0.13, 0.13], sides=4)
    iron.cyl(0.42, 0.46, 0.3, at=(0, 1.3, 0.05), segments=8)  # the ring holding the torch
    tilt = 18
    axis = (0, math.sin(math.radians(tilt)), math.cos(math.radians(tilt)))

    def along(t, base=(0, 0.91, -1.0)):
        return tuple(base[k] + axis[k] * t for k in range(3))

    handle.cyl(0.18, 0.26, 2.4, at=along(0), rot=(-tilt, 0, 0), segments=6)
    wrap.cyl(0.34, 0.4, 0.62, at=along(1.85), rot=(-tilt, 0, 0), segments=7)
    top = along(2.4)
    fy, fz = top[1], top[2] + 0.1
    flame.ball(0.46, at=(0, fy, fz), squash=(1, 1, 0.85), subdiv=1)
    # three licking tongues of fire, leaning different ways
    for (dx, dy, h, r, lean) in ((0.0, 0.0, 1.25, 0.34, (6, 0, 0)), (0.2, -0.12, 0.85, 0.24, (-10, 18, 0)), (-0.2, 0.1, 0.75, 0.22, (12, -16, 0))):
        flame.cyl(r, 0.0, h, at=(dx, fy + dy, fz + 0.1), rot=lean, segments=5)
    core.ball(0.3, at=(0, fy + 0.04, fz - 0.02), subdiv=1)
    core.cyl(0.22, 0.0, 0.6, at=(0, fy + 0.04, fz + 0.1), segments=5)
    return [iron, handle, wrap, flame, core]


def treasure_chest():
    """The chest without its lid (TreasureChestLid goes on the hinge at (0, -1.7, 2.6)). A heap of
    gold sits inside, out of sight until the lid opens.

    No two pieces of different colour share a face's plane (that flickers): the wood top sits under
    the gold rims, the posts stop under the rims' tops and the lock plate stops under the front rim.
    The gold is Metal with the "Gold" MaterialVariant (plain gold Metal where a game has none)."""
    rng = rng_for("TreasureChest")
    wood = Piece("Wood", "WoodPlanks", (136, 88, 48), collide="None")
    trim = Piece("Trim", "Metal", GOLD, collide="None", variant="Gold")
    iron = Piece("Iron", "Metal", IRON, collide="None")
    gold = Piece("Gold", "Metal", (246, 204, 86), collide="None", variant="Gold")
    width, depth, height = 5.0, 3.4, 2.6
    top = height - 0.2  # the wood's top, under the rims
    wood.box((width - 0.2, depth - 0.2, top - 0.3), at=(0, 0, 0.3 + (top - 0.3) / 2))
    for sx in (-1, 1):
        for sy in (-1, 1):
            trim.box((0.36, 0.36, height - 0.3), at=(sx * (width / 2 - 0.16), sy * (depth / 2 - 0.16), 0.2 + (height - 0.3) / 2))
            iron.box((0.6, 0.6, 0.3), at=(sx * (width / 2 - 0.3), sy * (depth / 2 - 0.3), 0.15))  # feet
    for sy in (-1, 1):
        trim.box((width, 0.28, 0.28), at=(0, sy * (depth / 2 - 0.08), height - 0.14))
    for sx in (-1, 1):
        trim.box((0.28, depth, 0.28), at=(sx * (width / 2 - 0.08), 0, height - 0.14))
    for x in (-1.4, 1.4):
        # bands wrap the front and back, from under the wood to under the rims
        iron.box((0.42, depth + 0.04, 2.06), at=(x, 0, 0.26 + 2.06 / 2))
    trim.box((0.9, 0.18, 0.9), at=(0, depth / 2 - 0.01, 1.85))  # lock plate, under the front rim
    iron.box((0.18, 0.06, 0.42), at=(0, depth / 2 + 0.1, 1.82))  # keyhole
    # the heap: a mound of gold, with coins lying on it at odd angles
    cz, rx, ry, rz = top + 0.15, 2.05, 1.3, 0.48
    gold.ball(1.0, at=(0, 0, cz), squash=(rx, ry, rz), subdiv=3)
    for _ in range(16):
        a = rng.uniform(0, math.tau)
        k = math.sqrt(rng.uniform(0.0, 0.8))
        x, y = math.cos(a) * rx * k, math.sin(a) * ry * k
        z = cz + rz * math.sqrt(max(0.0, 1 - k * k)) - 0.03
        gold.cyl(0.3, 0.3, 0.07, at=(x, y, z), rot=(rng.uniform(-30, 30), rng.uniform(-30, 30), 0), segments=10)
    return [wood, trim, iron, gold]


def treasure_chest_lid():
    """The rounded lid, with its hinge at the origin; it covers y = 0 to 3.4 (the chest's depth).
    Its underside shows when it opens, so only the gold rims and side arches reach down to z = 0:
    the wood stops 0.1 above them and the iron bands 0.05 above."""
    wood = Piece("Wood", "WoodPlanks", (136, 88, 48), collide="None")
    trim = Piece("Trim", "Metal", GOLD, collide="None", variant="Gold")
    iron = Piece("Iron", "Metal", IRON, collide="None")
    width, depth, rise = 5.0, 3.4, 1.4

    def arch(grow=0.0, floor=0.0, steps=8):
        """The lid's profile (y, z), `grow` bigger all round, cut off below `floor` (the same
        curve, so it stays inside the bigger arches round it)."""
        r = depth / 2 + grow
        h = rise + grow
        t0 = math.asin(floor / h)
        ts = [k / steps * math.pi for k in range(steps + 1)]
        ts[0], ts[-1] = t0, math.pi - t0  # the ends slide up the curve to the floor
        return [(depth / 2 - r * math.cos(t), h * math.sin(t)) for t in ts]

    wood.poly_yz(arch(floor=0.1), width - 0.1)
    for x in (-1.4, 1.4):
        iron.poly_yz(arch(0.07, floor=0.05), 0.42, x=x)
    for x in (-(width / 2 - 0.12), width / 2 - 0.12):
        trim.poly_yz(arch(0.06), 0.3, x=x)
    trim.box((width, 0.28, 0.26), at=(0, depth - 0.08, 0.13))  # front rim
    trim.box((width, 0.28, 0.26), at=(0, 0.08, 0.13))  # back rim
    trim.box((0.62, 0.16, 0.8), at=(0, depth + 0.07, 0.02))  # hasp, over the lock plate
    return [wood, trim, iron]


def exit_portal():
    """A standing ring of stones round a glowing disc, on a low dais."""
    rng = rng_for("ExitPortal")
    light = Piece("Stone", "Slate", STONE, collide="None")
    dark = Piece("StoneDark", "Slate", STONE_DARK, collide="None")
    moss = Piece("Moss", "Grass", MOSS, collide="None")
    runes = Piece("Runes", "Neon", PORTAL, collide="None")
    swirl = Piece("Swirl", "Neon", (206, 248, 255), collide="None")
    disc = Piece("Disc", "Neon", PORTAL, collide="None", neon_light={"range": 26, "brightness": 2}, transparency=0.35)
    cz, r_in, r_out = 8.6, 6.0, 7.8
    dark.jitter(dark.box((13.0, 6.0, 0.6), at=(0, 0, 0.3)), 0.06, rng)
    light.jitter(light.box((10.5, 4.6, 0.5), at=(0, 0, 0.85)), 0.05, rng)
    n = 16
    r = (r_in + r_out) / 2
    arc = math.tau * r / n
    for i in range(n):
        a = (i + 0.5) / n * math.tau  # measured from the top, clockwise seen from the front
        x, z = math.sin(a) * r, cz + math.cos(a) * r
        key = i in (0, n - 1)
        p = dark if i % 2 else light
        size = (arc + (0.25 if key else -0.12), 2.2 + (0.4 if key else 0), r_out - r_in + (0.5 if key else 0))
        v = p.box(size, at=(x, rng.uniform(-0.05, 0.05), z), rot=(0, math.degrees(a), 0))
        p.jitter(v, 0.06, rng)
        if i % 2 == 0:
            for side in (-1, 1):
                runes.box((0.26, 0.1, 0.8), at=(x, side * (size[1] / 2 + 0.03), z), rot=(0, math.degrees(a) + 90, 0))
        if math.cos(a) > 0.75 and rng.random() < 0.7:
            _moss_cap(moss, rng, x, 0, z + size[2] / 2 - 0.1, arc * 0.8, 2.2, hang=0.4)
    disc.cyl(r_in + 0.1, r_in + 0.1, 0.25, at=(0, 0.125, cz), rot=(90, 0, 0), segments=18)
    # three spiral arms, each a chain of touching strips that thicken outwards
    steps = 16
    for arm in range(3):
        pts = []
        for k in range(steps + 1):
            t = k / steps
            ang = arm * math.tau / 3 + t * 3.4
            rad = 0.5 + t * 5.0
            pts.append((math.sin(ang) * rad, cz + math.cos(ang) * rad))
        for k in range(steps):
            (x0, z0), (x1, z1) = pts[k], pts[k + 1]
            seg = math.dist((x0, z0), (x1, z1))
            tilt = math.degrees(math.atan2(z1 - z0, x1 - x0))
            for side in (-1, 1):
                swirl.box((seg + 0.12, 0.08, 0.2 + 0.25 * k / steps), at=((x0 + x1) / 2, side * 0.18, (z0 + z1) / 2), rot=(0, -tilt, 0))
    return [light, dark, moss, runes, swirl, disc]


def flagstone_path():
    """A 12 x 12 stretch of worn flagstones, flush with the ground (top at 0.22)."""
    rng = rng_for("FlagstonePath")
    light = Piece("Stone", "Slate", (144, 148, 158), collide="None")
    dark = Piece("StoneDark", "Slate", (116, 120, 130), collide="None")
    cells, cell = 4, 3.0
    for j in range(cells):
        shift = 0.75 if j % 2 else -0.75
        for i in range(cells):
            if rng.random() < 0.1:
                continue  # a missing stone, grass showing through
            cx = -6 + cell * (i + 0.5) + shift * (0 if i in (0, cells - 1) else 1) + rng.uniform(-0.25, 0.25)
            cy = -6 + cell * (j + 0.5) + rng.uniform(-0.25, 0.25)
            w, d = rng.uniform(2.2, 2.8), rng.uniform(2.2, 2.8)
            p = dark if rng.random() < 0.35 else light
            v = p.box((w, d, 0.32), at=(cx, cy, 0.06), rot=(0, 0, rng.uniform(-12, 12)), taper=(0.92, 0.92))
            p.jitter(v, 0.07, rng)
    return [light, dark]


def spawn_circle():
    """Where a dungeon run starts: a round stone pad with a ring of glowing runes."""
    rng = rng_for("SpawnCircle")
    light = Piece("Stone", "Slate", (156, 148, 132), collide="None")
    dark = Piece("StoneDark", "Slate", (118, 110, 100), collide="None")
    runes = Piece("Runes", "Neon", PORTAL, collide="None")
    light.cyl(4.7, 4.5, 0.3, at=(0, 0, -0.05), segments=14)
    n = 12
    for i in range(n):
        a = (i + 0.5) / n * math.tau
        v = dark.box((2.5, 1.1, 0.45), at=(math.sin(a) * 5.1, math.cos(a) * 5.1, 0.1), rot=(0, 0, -math.degrees(a)))
        dark.jitter(v, 0.06, rng)
    for i in range(8):
        a = i / 8 * math.tau
        runes.box((1.2, 0.22, 0.06), at=(math.sin(a) * 3.3, math.cos(a) * 3.3, 0.27), rot=(0, 0, -math.degrees(a)))
        runes.box((0.22, 0.22, 0.06), at=(math.sin(a + math.pi / 8) * 3.3, math.cos(a + math.pi / 8) * 3.3, 0.27), rot=(0, 0, 45))
    runes.box((0.9, 0.9, 0.06), at=(0, 0, 0.27), rot=(0, 0, 45))
    runes.box((0.5, 0.5, 0.08), at=(0, 0, 0.28))
    return [light, dark, runes]


MODELS = {
    "RuinWall1": ruin_wall(1),
    "RuinWall2": ruin_wall(2),
    "RuinPillar": ruin_pillar(),
    "RuinPillarBroken": ruin_pillar(broken=True),
    "GateArch": gate_arch,
    "GateDoor": gate_door,
    "WallTorch": wall_torch,
    "TreasureChest": treasure_chest,
    "TreasureChestLid": treasure_chest_lid,
    "ExitPortal": exit_portal,
    "FlagstonePath": flagstone_path,
    "SpawnCircle": spawn_circle,
}
