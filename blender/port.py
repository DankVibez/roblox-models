"""The port kit: pier sections, mooring bollards, a two-masted sailing ship, rowing boats, a striped
lighthouse, a quayside crane, a fishing-net rack, buoys and a telescope for a harbour overlook.

Boats and buoys have their origin at the waterline, midships, with the bow along +Y. A pier section
is 16 long and 8 wide: its origin is on the deck at the shore end and it runs out along +Y, so
sections are laid end to end. Everything else stands on its origin with its front along +Y.
"""

import math

from lowpoly import Piece, rng_for

WOOD = (118, 84, 52)
WOOD_DARK = (92, 66, 44)
PLANKS = (138, 100, 64)
IRON = (52, 54, 60)
ROPE = (176, 146, 98)
GOLD = (226, 180, 72)


def _yaw_to(dx, dy):
    """The Z rotation (degrees) that turns a box's +Y axis to point along (dx, dy)."""
    return math.degrees(math.atan2(-dx, dy))


def _ring(r, z, n=14, wobble=0.0):
    return [(math.cos(a) * r, math.sin(a) * r, z + wobble * math.sin(3 * a)) for a in [k / n * math.tau for k in range(n + 1)]]


# ------------------------------------------------------------------------------- the quay


def pier_section():
    """16 studs of wooden pier, 8 wide, on posts that go 14 below the deck into the water."""
    rng = rng_for("PierSection")
    deck = Piece("Deck", "WoodPlanks", PLANKS, collide="None")
    beams = Piece("Beams", "Wood", WOOD_DARK, collide="None")
    length, width = 16.0, 8.0
    n = 16
    for i in range(n):
        y = (i + 0.5) * length / n
        v = deck.box((width + rng.uniform(-0.1, 0.3), length / n - 0.14, 0.3), at=(rng.uniform(-0.08, 0.08), y, -0.15))
        deck.jitter(v, 0.03, rng)
    for x in (-width / 2 + 0.6, width / 2 - 0.6):
        beams.box((0.6, length, 0.7), at=(x, length / 2, -0.65))  # stringers under the planks
    for y in (0.8, 8.8):
        for sx in (-1, 1):
            beams.cyl(0.45, 0.4, 14.9, at=(sx * 4.25, y, -14.3), segments=7)
        beams.box((8.9, 0.45, 0.5), at=(0, y, -1.25))
        for lean in (-48, 48):
            beams.box((0.3, 0.3, 10.5), at=(0, y, -5.6), rot=(0, lean, 0))  # cross braces
    return [deck, beams]


def bollard():
    """An iron mooring bollard with a loop of rope round its neck."""
    iron = Piece("Iron", "Metal", IRON, collide="Box")
    rope = Piece("Rope", "Fabric", ROPE, collide="None")
    iron.cyl(0.8, 0.8, 0.22, segments=10)
    iron.cyl(0.5, 0.42, 1.35, at=(0, 0, 0.22), segments=10)
    iron.cyl(0.42, 0.66, 0.26, at=(0, 0, 1.57), segments=10)
    iron.cyl(0.66, 0.52, 0.16, at=(0, 0, 1.83), segments=10)
    rope.tube(_ring(0.52, 0.95, n=12, wobble=0.05), [0.11] * 13, sides=5)
    rope.tube([(0.5, 0.0, 0.95), (1.2, 0.5, 0.5), (1.6, 1.4, 0.12)], [0.11, 0.11, 0.11], sides=5)
    return [iron, rope]


def cargo_crane():
    """A wooden quayside crane: a post with a jib reaching out over the water (+Y), and a net of
    crates hanging from it."""
    post = Piece("Post", "Wood", WOOD, collide="Box")
    timber = Piece("Timber", "Wood", WOOD_DARK, collide="None")
    iron = Piece("Iron", "Metal", IRON, collide="None")
    rope = Piece("Rope", "Fabric", ROPE, collide="None")
    crates = Piece("Crates", "WoodPlanks", (164, 124, 80), collide="None")
    net = Piece("Net", "Fabric", (74, 92, 70), collide="None")
    post.box((4.6, 4.6, 1.0), at=(0, 0, 0.5))
    post.box((1.3, 1.3, 15.0), at=(0, 0, 8.0))
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        timber.box((0.5, 0.5, 5.2), at=(sx * 1.3, sy * 1.3, 3.0), rot=(sy * 32, -sx * 32, 0))  # braces
    angle = 22
    length = 15.0
    dy, dz = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    base = (0, 0.4, 12.0)
    timber.box((0.9, length, 0.9), at=(0, base[1] + dy * length / 2, base[2] + dz * length / 2), rot=(angle, 0, 0))
    tip = (0, base[1] + dy * length, base[2] + dz * length)
    timber.box((0.6, 0.6, 6.0), at=(0, -0.9, 15.0), rot=(-30, 0, 0))  # back stay
    rope.tube([(0, 0, 15.6), tip], [0.08, 0.08], sides=4)
    iron.cyl(0.55, 0.55, 0.35, at=(-0.18, tip[1], tip[2] - 0.2), rot=(0, 90, 0), segments=10)  # pulley
    hang = 6.8
    rope.tube([(0, tip[1], tip[2] - 0.4), (0, tip[1], hang + 1.6)], [0.09, 0.09], sides=4)
    iron.box((0.2, 0.2, 0.7), at=(0, tip[1], hang + 1.3))
    for i, (x, y, z, s) in enumerate(((-0.6, -0.4, hang - 0.9, 1.6), (0.7, 0.3, hang - 0.8, 1.7), (0.0, 0.0, hang + 0.45, 1.3))):
        crates.box((s, s, s), at=(x, tip[1] + y, z), rot=(0, 0, 12 * i))
    for a in range(4):
        q = a / 4 * math.tau + 0.4
        net.tube([(math.cos(q) * 1.9, tip[1] + math.sin(q) * 1.9, hang - 1.7), (math.cos(q) * 0.3, tip[1] + math.sin(q) * 0.3, hang + 1.3)], [0.07, 0.07], sides=4)
    net.tube(_ring(1.95, hang - 1.7, n=10), [0.08] * 11, sides=4)
    return [post, timber, iron, rope, crates, net]


def net_rack():
    """Two posts and a bar with a fishing net hung out to dry, floats along its top."""
    rng = rng_for("NetRack")
    wood = Piece("Wood", "Wood", WOOD, collide="None")
    net = Piece("Net", "Fabric", (70, 88, 74), collide="None")
    floats = Piece("Floats", "SmoothPlastic", (232, 120, 52), collide="None")
    rope = Piece("Rope", "Fabric", ROPE, collide="None")
    for x in (-3.8, 3.8):
        wood.box((0.45, 0.45, 5.0), at=(x, 0, 2.5))
        wood.box((0.35, 1.6, 0.35), at=(x, 0, 0.2))
    wood.cyl(0.22, 0.22, 8.4, at=(-4.2, 0, 4.8), rot=(0, 90, 0), segments=6)
    # the net: strips hanging from the bar, sagging between the posts
    strips = 9
    for i in range(strips):
        x = -3.4 + i * 6.8 / (strips - 1)
        drop = 3.4 + 0.5 * math.sin(i * 1.3) + rng.uniform(-0.2, 0.2)
        v = net.box((6.8 / (strips - 1) + 0.05, 0.08, drop), at=(x, rng.uniform(-0.05, 0.05), 4.8 - drop / 2), rot=(rng.uniform(-4, 4), 0, 0))
        net.jitter(v, 0.05, rng)
    for i in range(5):
        floats.ball(0.28, at=(-3 + i * 1.5, 0.12, 4.5), subdiv=1)
    for k in range(3):
        rope.tube(_ring(0.9 - k * 0.12, 0.12 + k * 0.13, n=10), [0.1] * 11, sides=4)
    return [wood, net, floats, rope]


# ------------------------------------------------------------------------------- the boats


def _hull_rings(stations, shape):
    """Rings across a hull: for each (y, half width, sheer height) the shape's (x, z) points,
    with x scaled by the half width."""
    return [[(sx * w, y, top if sz is None else sz) for sx, sz in shape(w, top)] for y, w, top in stations]


def _gunwale(piece, stations, z_off, size, side):
    """Boxes along one side of a hull, following its edge (for paint bands and rails)."""
    for (y0, w0, t0), (y1, w1, t1) in zip(stations, stations[1:]):
        dx, dy = side * (w1 - w0), y1 - y0
        length = math.hypot(dx, dy)
        piece.box((size[0], length + 0.25, size[1]), at=(side * (w0 + w1) / 2 + side * size[0] / 3, (y0 + y1) / 2, (t0 + t1) / 2 + z_off), rot=(0, 0, _yaw_to(dx, dy)))


def sailing_ship():
    """A two-masted trading ship, moored. About 47 long and 13 across; the mainmast stands 33 above
    the water."""
    rng = rng_for("SailingShip")
    hull = Piece("Hull", "WoodPlanks", (88, 60, 40), collide="None")
    band = Piece("Band", "WoodPlanks", (50, 84, 128), collide="None")
    deck = Piece("Deck", "WoodPlanks", (158, 120, 78), collide="None")
    wood = Piece("Wood", "Wood", WOOD, collide="None")
    sail = Piece("Sails", "Fabric", (238, 228, 204), collide="None")
    rigging = Piece("Rigging", "Fabric", (72, 60, 46), collide="None")
    trim = Piece("Trim", "Foil", GOLD, collide="None")
    flag = Piece("Flag", "Fabric", (190, 52, 48), collide="None")
    lamp = Piece("Lamp", "Neon", (255, 208, 140), collide="None", neon_light={"range": 12, "brightness": 1.2})

    stations = [(-21, 5.2, 4.8), (-18, 6.1, 4.2), (-12, 6.6, 3.5), (-4, 6.7, 3.2), (4, 6.6, 3.2), (10, 6.0, 3.4), (15, 4.8, 3.8), (19, 3.0, 4.3), (22, 1.3, 4.8)]

    def shape(w, top):
        return [(-1, None), (-0.98, 1.0), (-0.82, -1.2), (-0.45, -2.6), (0, -3.2), (0.45, -2.6), (0.82, -1.2), (0.98, 1.0), (1, None)]

    hull.loft(_hull_rings(stations, shape), tip=(0, 25.8, 5.1))
    # deck planking over the middle of the ship
    mid = [s for s in stations if -13 <= s[0] <= 16]
    outline = [(-s[1] * 0.93, s[0]) for s in mid] + [(s[1] * 0.93, s[0]) for s in reversed(mid)]
    deck.poly(outline, 0.15, at=(0, 0, 3.2))
    for side in (-1, 1):
        _gunwale(band, stations, -0.55, (0.3, 0.9), side)  # painted band below the rail
        _gunwale(wood, stations, 0.65, (0.3, 1.3), side)  # bulwark
        _gunwale(trim, stations, 1.35, (0.36, 0.14), side)  # rail cap
    # the stern cabin, with lit windows at the back
    wood.box((10.0, 7.5, 3.0), at=(0, -16.8, 5.9))
    wood.box((10.6, 8.1, 0.4), at=(0, -16.8, 7.6))
    for x in (-3.0, 0.0, 3.0):
        lamp.box((1.4, 0.2, 1.1), at=(x, -20.62, 6.0))
    trim.box((10.4, 0.3, 0.35), at=(0, -20.7, 7.1))
    lamp.ball(0.4, at=(0, -21.4, 9.2), subdiv=1)  # stern lantern
    wood.box((0.2, 0.2, 1.4), at=(0, -21.0, 8.5))
    # masts, yards and square sails, a jib to the bowsprit
    masts = ((2.0, 3.2, 30.0, ((12.0, 14.0, 8.0), (22.5, 11.0, 7.0))), (13.0, 3.6, 25.0, ((11.5, 12.0, 7.0), (20.0, 9.0, 6.0))))
    tops = []
    for y, base, height, sails in masts:
        wood.cyl(0.55, 0.3, height, at=(0, y, base), segments=8)
        tops.append((0, y, base + height))
        for z, width, drop in sails:
            wood.cyl(0.22, 0.22, width + 1.5, at=(-(width + 1.5) / 2, y + 0.35, z), rot=(0, 90, 0), segments=6)
            v = sail.box((width, 0.25, drop), at=(0, y + 0.75, z - drop / 2 - 0.2))
            sail.jitter(v, 0.12, rng)
            sail.box((width * 0.7, 0.3, drop * 0.6), at=(0, y + 1.05, z - drop / 2 - 0.2))  # the billow
    sprit_dir = (0, math.sin(math.radians(70)), math.cos(math.radians(70)))
    wood.cyl(0.38, 0.2, 9.5, at=(0, 23.0, 5.0), rot=(-70, 0, 0), segments=6)
    sprit_tip = (0, 23.0 + sprit_dir[1] * 9.5, 5.0 + sprit_dir[2] * 9.5)
    sail.poly_yz([(13.9, 25.5), (14.4, 6.4), (sprit_tip[1] - 0.6, sprit_tip[2] - 0.3)], 0.2)
    # rigging: stays fore and aft, shrouds down to the rails
    lines = [(tops[0], (0, -20.5, 7.8)), (tops[0], tops[1]), (tops[1], sprit_tip)]
    for top, (y, _, _, _) in zip(tops, masts):
        for side in (-1, 1):
            for dy in (-2.5, 1.5):
                lines.append((top, (side * 6.3, y + dy, 4.6)))
    for a, b in lines:
        rigging.tube([a, b], [0.07, 0.07], sides=4)
    flag.box((0.08, 3.0, 1.2), at=(0, tops[0][1] - 1.6, tops[0][2] - 0.4))
    # an anchor hanging at the bow
    iron = Piece("Iron", "Metal", IRON, collide="None")
    iron.box((0.3, 0.3, 2.8), at=(4.0, 19.5, 2.3), rot=(0, 0, 0))
    iron.box((1.8, 0.3, 0.3), at=(4.0, 19.5, 1.0))
    iron.tube(_ring(0.35, 0, n=8), [0.08] * 9, sides=4)
    return [hull, band, deck, wood, sail, rigging, trim, flag, lamp, iron]


def row_boat():
    """A little rowing boat with two seats and its oars shipped."""
    hull = Piece("Hull", "WoodPlanks", (124, 86, 54), collide="None")
    inside = Piece("Inside", "WoodPlanks", (164, 124, 80), collide="None")
    paint = Piece("Paint", "WoodPlanks", (60, 112, 150), collide="None")
    oars = Piece("Oars", "Wood", (178, 142, 94), collide="None")
    stations = [(-4.2, 1.5, 0.9), (-3.0, 1.8, 0.8), (-1.0, 1.9, 0.75), (1.0, 1.85, 0.8), (2.8, 1.4, 0.95), (4.2, 0.6, 1.15)]

    def shape(w, top):
        return [(-1, None), (-0.9, 0.0), (-0.55, -0.7), (0, -0.9), (0.55, -0.7), (0.9, 0.0), (1, None)]

    hull.loft(_hull_rings(stations, shape), tip=(0, 5.2, 1.3))
    inner = [s for s in stations if -3.5 <= s[0] <= 3.5]
    outline = [(-s[1] * 0.85, s[0]) for s in inner] + [(s[1] * 0.85, s[0]) for s in reversed(inner)]
    inside.poly(outline, 0.06, at=(0, 0, 0.8))
    for side in (-1, 1):
        _gunwale(paint, stations, 0.15, (0.18, 0.4), side)
    for y in (-1.6, 1.4):
        oars.box((3.4, 0.7, 0.14), at=(0, y, 1.05))
    for x, lean in ((-0.5, 8), (0.5, -8)):
        oars.box((0.16, 6.6, 0.12), at=(x, 0.2, 1.25), rot=(0, 0, lean))
        oars.box((0.5, 1.2, 0.08), at=(x - math.sin(math.radians(lean)) * 3.2, 0.2 + math.cos(math.radians(lean)) * 3.2, 1.25), rot=(0, 0, lean))
    return [hull, inside, paint, oars]


def buoy():
    """A red and white channel buoy with a little light on top, floating half under."""
    red = Piece("Red", "SmoothPlastic", (196, 56, 48), collide="None")
    white = Piece("White", "SmoothPlastic", (236, 232, 222), collide="None")
    iron = Piece("Iron", "Metal", IRON, collide="None")
    lamp = Piece("Lamp", "Neon", (255, 120, 90), collide="None")
    red.cyl(1.3, 1.5, 1.6, at=(0, 0, -1.3), segments=10)
    white.cyl(1.25, 1.1, 0.7, at=(0, 0, 0.3), segments=10)
    red.cyl(1.1, 0.35, 1.6, at=(0, 0, 1.0), segments=10)
    iron.box((0.18, 0.18, 0.9), at=(0, 0, 3.0))
    lamp.ball(0.3, at=(0, 0, 3.6), subdiv=1)
    return [red, white, iron, lamp]


# ------------------------------------------------------------------------------- landmarks


def lighthouse():
    """A striped stone lighthouse with a gallery and a glowing lantern room, about 41 tall. The door
    faces +Y."""
    white = Piece("White", "Slate", (232, 228, 218), collide="Hull")
    red = Piece("Red", "Slate", (178, 58, 50), collide="Hull")
    dark = Piece("Dark", "Slate", (98, 94, 92), collide="Box")
    iron = Piece("Iron", "Metal", IRON, collide="None")
    glass = Piece("Glass", "Glass", (200, 230, 240), collide="None", transparency=0.55)
    # (a soft light: anything stronger washes out the tower's own white bands)
    lamp = Piece("Lamp", "Neon", (255, 222, 150), collide="None", neon_light={"range": 30, "brightness": 0.8})
    roof = Piece("Roof", "Metal", (150, 52, 46), collide="None")
    door = Piece("Door", "Wood", (96, 64, 40), collide="None")
    dark.cyl(6.0, 5.7, 2.0, segments=12)

    def radius(z):
        return 4.8 - (z - 2.0) / 30.0 * 1.4

    for k in range(6):
        z0 = 2.0 + k * 5.0
        (white if k % 2 == 0 else red).cyl(radius(z0), radius(z0 + 5.0), 5.0, at=(0, 0, z0), segments=12)
    dark.cyl(4.7, 4.7, 0.5, at=(0, 0, 32.0), segments=14)
    for i in range(12):
        a = i / 12 * math.tau
        iron.box((0.15, 0.15, 1.3), at=(math.cos(a) * 4.45, math.sin(a) * 4.45, 33.15))
    iron.tube(_ring(4.45, 33.8, n=14), [0.08] * 15, sides=4)
    glass.cyl(2.6, 2.6, 4.4, at=(0, 0, 32.5), segments=10)
    lamp.cyl(1.2, 1.2, 2.4, at=(0, 0, 33.5), segments=8)
    for i in range(8):
        a = (i + 0.5) / 8 * math.tau
        iron.box((0.15, 0.15, 4.4), at=(math.cos(a) * 2.62, math.sin(a) * 2.62, 34.7))
    roof.cyl(3.3, 0.3, 3.2, at=(0, 0, 36.9), segments=10)
    iron.ball(0.42, at=(0, 0, 40.4), subdiv=1)
    door.box((2.2, 0.6, 3.4), at=(0, radius(3.7) - 0.05, 3.7))
    dark.box((2.8, 0.7, 0.4), at=(0, radius(5.5) + 0.05, 5.6))
    for z in (12.0, 21.0, 28.0):
        iron.box((1.0, 0.4, 1.5), at=(0, radius(z) - 0.08, z))
    return [white, red, dark, iron, glass, lamp, roof, door]


def telescope():
    """A brass telescope on a wooden tripod, looking out along +Y and a little up."""
    brass = Piece("Brass", "Foil", (206, 164, 82), collide="None")
    wood = Piece("Wood", "Wood", WOOD_DARK, collide="Box")
    iron = Piece("Iron", "Metal", IRON, collide="None")
    for i in range(3):
        a = i / 3 * math.tau + math.pi / 2
        wood.box((0.22, 0.22, 3.6), at=(math.cos(a) * 0.62, math.sin(a) * 0.62, 1.7), rot=(math.sin(a) * 12, -math.cos(a) * 12, 0))
    iron.cyl(0.32, 0.32, 0.35, at=(0, 0, 3.35), segments=8)
    lift = 12
    brass.cyl(0.26, 0.2, 3.2, at=(0, -1.4, 3.55), rot=(-(90 - lift), 0, 0), segments=10)
    brass.cyl(0.32, 0.32, 0.5, at=(0, 1.5, 4.15), rot=(-(90 - lift), 0, 0), segments=10)
    iron.cyl(0.14, 0.14, 0.4, at=(0, -1.75, 3.5), rot=(-(90 - lift), 0, 0), segments=6)
    return [brass, wood, iron]


MODELS = {
    "PierSection": pier_section,
    "Bollard": bollard,
    "CargoCrane": cargo_crane,
    "NetRack": net_rack,
    "SailingShip": sailing_ship,
    "RowBoat": row_boat,
    "Buoy": buoy,
    "Lighthouse": lighthouse,
    "Telescope": telescope,
}
