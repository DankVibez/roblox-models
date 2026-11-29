"""Trees, rocks, bushes, grass, fences and signposts: stylized low-poly with real detail.

Organic shapes are sculpted (subdivided, noised, collapsed back to big facets) rather than plain
spheres; trunks and branches are swept tubes with flared roots; foliage uses two or three tones so
it reads with depth; hard-surface wood is bevelled so edges catch the light.
"""

import math

from lowpoly import Piece, rng_for

TAU = math.tau

# colour sets (Roblox RGB)
LEAF_DARK = (52, 106, 50)
LEAF_MID = (82, 148, 62)
LEAF_LIGHT = (132, 192, 82)
BARK = (98, 70, 48)
BARK_DARK = (78, 56, 40)
PINE_DARK = (38, 92, 64)
PINE_MID = (52, 114, 74)
STONE = (128, 126, 132)
MOSS = (92, 132, 64)


def _bumpy(r, lobes, amount, phase=0.0):
    """A radius that bulges `lobes` times around the ring (root buttresses, bark ridges)."""
    return lambda a: r * (1 + amount * max(0.0, math.cos(lobes * a + phase)) ** 2)


def _curve(start, end, bend, steps):
    """Points from start to end bowed sideways by `bend` (a vector), for natural limbs."""
    out = []
    for i in range(steps + 1):
        t = i / steps
        s = math.sin(t * math.pi)
        out.append(tuple(start[k] + (end[k] - start[k]) * t + bend[k] * s for k in range(3)))
    return out


# ------------------------------------------------------------------------------------- trees


def tree_round(seed):
    def make():
        rng = rng_for("TreeRound", seed)
        h = rng.uniform(7.5, 9.5)
        lean = (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 0)
        trunk = Piece("Trunk", "Wood", BARK, collide="Hull")
        path = _curve((0, 0, 0), (lean[0], lean[1], h), (rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0), 6)
        phase = rng.uniform(0, TAU)
        radii = [_bumpy(1.05, 5, 0.55, phase), _bumpy(0.82, 5, 0.25, phase), 0.72, 0.66, 0.6, 0.55, 0.5]
        trunk.tube(path, radii, sides=10)
        # limbs reaching up and out into the canopy
        ends = []
        limbs = rng.randint(4, 5)
        for i in range(limbs):
            a = i / limbs * TAU + rng.uniform(-0.3, 0.3)
            z0 = h * rng.uniform(0.55, 0.8)
            reach = rng.uniform(2.4, 3.6)
            start = (lean[0] * z0 / h, lean[1] * z0 / h, z0)
            end = (start[0] + math.cos(a) * reach, start[1] + math.sin(a) * reach, z0 + rng.uniform(2.0, 3.2))
            trunk.tube(_curve(start, end, (0, 0, 0.5), 3), [0.36, 0.28, 0.2, 0.13], sides=6)
            ends.append(end)
        ends.append((lean[0], lean[1], h + 1.2))
        # canopy: a cluster per limb end, darker underneath, lighter on top
        dark = Piece("Leaves", "LeafyGrass", LEAF_DARK, collide="None")
        mid = Piece("LeavesMid", "LeafyGrass", LEAF_MID, collide="None")
        light = Piece("LeavesLight", "LeafyGrass", LEAF_LIGHT, collide="None")
        for end in ends:
            for _ in range(rng.randint(2, 3)):
                r = rng.uniform(1.9, 2.9)
                at = (end[0] + rng.uniform(-1.2, 1.2), end[1] + rng.uniform(-1.2, 1.2), end[2] + rng.uniform(-0.6, 1.0))
                rel = at[2] - h
                piece = dark if rel < -0.2 else (mid if rel < 1.5 else light)
                piece.ball(r, at=at, squash=(1, 1, 0.86), subdiv=2)
        # a sunlit crown on top
        light.ball(2.3, at=(lean[0] + rng.uniform(-0.5, 0.5), lean[1] + rng.uniform(-0.5, 0.5), h + 3.4), squash=(1, 1, 0.8), subdiv=2)
        for p in (dark, mid, light):
            p.organic(subdiv=1, strength=0.75, scale=1.6, decimate=0.3)
        return [trunk, dark, mid, light]

    return make


def tree_pine(seed):
    def make():
        rng = rng_for("TreePine", seed)
        scale = rng.uniform(0.95, 1.15)
        trunk = Piece("Trunk", "Wood", BARK_DARK, collide="Hull")
        trunk.tube([(0, 0, 0), (0, 0, 2.0 * scale), (0, 0, 5.5 * scale)], [_bumpy(0.75, 4, 0.5), 0.5, 0.35], sides=8)
        dark = Piece("Needles", "LeafyGrass", PINE_DARK, collide="None")
        mid = Piece("NeedlesLight", "LeafyGrass", PINE_MID, collide="None")
        tiers = [(4.6, 2.2, 3.6), (3.9, 4.0, 3.4), (3.1, 5.7, 3.1), (2.3, 7.3, 2.8), (1.5, 8.8, 2.4)]
        for i, (radius, z, height) in enumerate(tiers):
            radius, z, height = radius * scale, z * scale, height * scale
            piece = dark if i % 2 == 0 else mid
            spikes = 9
            twist = rng.uniform(0, TAU)
            outer = []
            for k in range(spikes * 2):
                a = k / (spikes * 2) * TAU + twist
                r = radius * (1.0 if k % 2 == 0 else 0.68) * rng.uniform(0.92, 1.05)
                droop = -0.45 if k % 2 == 0 else 0.0  # spike tips hang lower than the notches
                outer.append((math.cos(a) * r, math.sin(a) * r, z + droop))
            inner = [(math.cos(k / 6 * TAU) * 0.4, math.sin(k / 6 * TAU) * 0.4, z + 0.35) for k in range(6)]
            # skirt: spiky ring -> tip
            piece.loft([outer], tip=(rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), z + height))
            piece.loft([inner], tip=(0, 0, z - 0.1))  # underside so it isn't hollow from below
        dark.organic(subdiv=0, strength=0.25, scale=0.8, decimate=1.0)
        mid.organic(subdiv=0, strength=0.25, scale=0.8, decimate=1.0)
        return [trunk, dark, mid]

    return make


# ------------------------------------------------------------------------------------- stones


def rock(seed):
    def make():
        rng = rng_for("Rock", seed)
        stone = Piece("Rock", "Slate", STONE, collide="Hull")
        moss = Piece("Moss", "Grass", MOSS, collide="None")
        size = rng.uniform(1.9, 2.5)
        sx, sy, sz = rng.uniform(1.15, 1.45), rng.uniform(0.9, 1.1), rng.uniform(0.62, 0.8)
        stone.ball(size, at=(0, 0, size * sz * 0.55), squash=(sx, sy, sz), subdiv=3)
        # a couple of smaller stones tucked against it
        for k in range(2 if seed != 1 else 1):
            a = rng.uniform(0, TAU)
            s2 = size * rng.uniform(0.32, 0.5)
            stone.ball(s2, at=(math.cos(a) * size * 1.15, math.sin(a) * size * 0.9, s2 * 0.45), squash=(1.2, 1, 0.7), subdiv=2)
        stone.organic(subdiv=0, strength=0.9, scale=1.4, decimate=0.28, kind="VORONOI")
        # moss cap: a thin, lumpy blanket over the top
        top = size * sz * 1.55  # roughly the top of the main stone after it's been roughened
        moss.ball(size * 0.95, at=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), top - size * 0.12), squash=(sx * 0.85, sy * 0.85, 0.2), subdiv=2)
        moss.organic(subdiv=0, strength=0.35, scale=0.9, decimate=0.3)
        return [stone, moss]

    return make


def pebbles():
    rng = rng_for("Pebbles")
    stone = Piece("Rock", "Slate", (140, 138, 142), collide="None")
    for _ in range(6):
        a = rng.uniform(0, TAU)
        d = rng.uniform(0, 1.6)
        s = rng.uniform(0.22, 0.45)
        stone.ball(s, at=(math.cos(a) * d, math.sin(a) * d, s * 0.3), squash=(rng.uniform(1, 1.5), 1, 0.6), subdiv=1)
    stone.organic(subdiv=0, strength=0.12, scale=0.5, decimate=1.0)
    return [stone]


# ------------------------------------------------------------------------------------- plants


def bush(seed):
    def make():
        rng = rng_for("Bush", seed)
        dark = Piece("Leaves", "LeafyGrass", LEAF_DARK, collide="None")
        light = Piece("LeavesLight", "LeafyGrass", LEAF_MID, collide="None")
        blobs = rng.randint(5, 6)
        for i in range(blobs):
            a = i / blobs * TAU + rng.uniform(-0.3, 0.3)
            d = rng.uniform(0.6, 1.3)
            r = rng.uniform(1.0, 1.5)
            z = r * 0.75 + (0.5 if i % 3 == 0 else 0)
            (light if z > 1.4 else dark).ball(r, at=(math.cos(a) * d, math.sin(a) * d, z), squash=(1, 1, 0.85), subdiv=2)
        light.ball(1.2, at=(0, 0, 1.9), squash=(1, 1, 0.8), subdiv=2)
        dark.organic(subdiv=1, strength=0.45, scale=1.0, decimate=0.3)
        light.organic(subdiv=1, strength=0.45, scale=1.0, decimate=0.3)
        pieces = [dark, light]
        # flowering bush (pink and white blossoms) or berry bush (red berries)
        if seed == 1:
            pink = Piece("Blossoms", "SmoothPlastic", (238, 128, 172), collide="None")
            white = Piece("BlossomsWhite", "SmoothPlastic", (246, 240, 228), collide="None")
            for k in range(16):
                a = rng.uniform(0, TAU)
                tilt = rng.uniform(0.2, 1.2)
                r = 1.75
                at = (math.cos(a) * math.sin(tilt) * r * 1.1, math.sin(a) * math.sin(tilt) * r * 1.1, 1.1 + math.cos(tilt) * r * 0.85)
                (pink if k % 3 else white).ball(0.17, at=at, subdiv=1)
            pieces += [pink, white]
        else:
            berries = Piece("Berries", "SmoothPlastic", (196, 40, 52), collide="None")
            for _ in range(14):
                a = rng.uniform(0, TAU)
                tilt = rng.uniform(0.3, 1.3)
                r = 1.7
                berries.ball(0.13, at=(math.cos(a) * math.sin(tilt) * r * 1.1, math.sin(a) * math.sin(tilt) * r * 1.1, 1.05 + math.cos(tilt) * r * 0.8), subdiv=1)
            pieces.append(berries)
        return pieces

    return make


def grass_tuft():
    rng = rng_for("GrassTuft")
    grass = Piece("Grass", "Grass", (92, 160, 66), collide="None")
    light = Piece("GrassLight", "Grass", (132, 190, 82), collide="None")
    for i in range(16):
        a = rng.uniform(0, TAU)
        d = rng.uniform(0, 0.45)
        x, y = math.cos(a) * d, math.sin(a) * d
        lean = rng.uniform(0.25, 0.7)
        h = rng.uniform(0.9, 1.7)
        w = rng.uniform(0.07, 0.11)
        out = (math.cos(a), math.sin(a))
        side = (-out[1], out[0])
        rings = []
        for k, t in enumerate((0.0, 0.45, 0.8)):
            cx = x + out[0] * lean * t * t
            cy = y + out[1] * lean * t * t
            z = h * t
            ww = w * (1 - t * 0.6)
            rings.append([(cx + side[0] * ww, cy + side[1] * ww, z), (cx - side[0] * ww, cy - side[1] * ww, z), (cx + out[0] * ww * 0.5, cy + out[1] * ww * 0.5, z)])
        (light if i % 3 == 0 else grass).loft(rings, tip=(x + out[0] * lean, y + out[1] * lean, h))
    return [grass, light]


def flowers():
    rng = rng_for("Flowers")
    stems = Piece("Stems", "Grass", (84, 150, 62), collide="None")
    petals = {
        "PetalsYellow": Piece("PetalsYellow", "SmoothPlastic", (250, 214, 74), collide="None"),
        "PetalsPurple": Piece("PetalsPurple", "SmoothPlastic", (164, 112, 214), collide="None"),
        "PetalsWhite": Piece("PetalsWhite", "SmoothPlastic", (246, 242, 232), collide="None"),
    }
    centre = Piece("Centres", "SmoothPlastic", (236, 164, 52), collide="None")
    names = list(petals)
    for i in range(7):
        a = rng.uniform(0, TAU)
        d = rng.uniform(0, 0.9)
        x, y = math.cos(a) * d, math.sin(a) * d
        h = rng.uniform(0.7, 1.3)
        stems.tube([(x, y, 0), (x + 0.05, y, h * 0.5), (x, y + 0.05, h)], [0.04, 0.035, 0.03], sides=4)
        p = petals[names[i % 3]]
        for k in range(5):
            pa = k / 5 * TAU + rng.uniform(0, 0.3)
            p.ball(0.11, at=(x + math.cos(pa) * 0.13, y + math.sin(pa) * 0.13, h), squash=(1.3, 1.3, 0.45), subdiv=1)
        centre.ball(0.07, at=(x, y, h + 0.03), subdiv=1)
    return [stems, *petals.values(), centre]


# ------------------------------------------------------------------------------------- wood


def fence():
    rng = rng_for("Fence")
    wood = Piece("Wood", "Wood", (138, 98, 60), collide="Box")
    for x in (-4.8, 4.8):
        # squared post with a pointed cap
        wood.loft([[(x - 0.35, -0.35, 0), (x + 0.35, -0.35, 0), (x + 0.35, 0.35, 0), (x - 0.35, 0.35, 0)],
                   [(x - 0.33, -0.33, 3.5), (x + 0.33, -0.33, 3.5), (x + 0.33, 0.33, 3.5), (x - 0.33, 0.33, 3.5)]],
                  tip=(x, 0, 4.1))
    for z in (1.25, 2.75):
        sag = rng.uniform(0.04, 0.1)
        wood.tube([(-5.3, 0.36, z), (0, 0.36, z - sag), (5.3, 0.36, z)], [0.22, 0.22, 0.22], sides=4, twist=0.0)
    wood.bevel(width=0.05, segments=1, angle=40)
    nails = Piece("Nails", "Metal", (70, 70, 76), collide="None")
    for x in (-4.8, 4.8):
        for z in (1.25, 2.75):
            nails.cyl(0.06, 0.06, 0.1, at=(x, 0.58, z), rot=(-90, 0, 0), segments=5)
    return [wood, nails]


def signpost():
    post = Piece("Post", "Wood", (112, 80, 50), collide="Box")
    post.loft([[(-0.3, -0.3, 0), (0.3, -0.3, 0), (0.3, 0.3, 0), (-0.3, 0.3, 0)],
               [(-0.27, -0.27, 4.7), (0.27, -0.27, 4.7), (0.27, 0.27, 4.7), (-0.27, 0.27, 4.7)]], tip=(0, 0, 5.1))
    post.bevel(width=0.05)
    board = Piece("Board", "WoodPlanks", (176, 134, 84), collide="Box")
    # arrow-shaped board, pointing right
    outline = [(-2.4, 2.9), (1.8, 2.9), (2.6, 3.6), (1.8, 4.3), (-2.4, 4.3)]
    bottom = [board.bm.verts.new((x, 0.32, z)) for x, z in outline]
    top = [board.bm.verts.new((x, 0.62, z)) for x, z in outline]
    board.bm.faces.new(bottom)
    board.bm.faces.new(list(reversed(top)))
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        board.bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
    board.bevel(width=0.05)
    nails = Piece("Nails", "Metal", (70, 70, 76), collide="None")
    nails.cyl(0.07, 0.07, 0.08, at=(-1.4, 0.64, 3.6), rot=(-90, 0, 0), segments=5)
    nails.cyl(0.07, 0.07, 0.08, at=(1.2, 0.64, 3.6), rot=(-90, 0, 0), segments=5)
    return [post, board, nails]
