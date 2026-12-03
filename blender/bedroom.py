"""The intro's bedroom props: your gaming desk setup, the window, and your wife's phone.

Blender axes: +Y is the model's front (Roblox -Z), +Z up, 1 unit = 1 stud. The desk stands with its
back against a wall and its front (+Y) toward you; its origin is on the floor at the centre of its
footprint. The monitor's screen rectangle is listed in DESK_SCREEN so the game can put a live
SurfaceGui exactly on it.
"""

import math

from lowpoly import Piece, rng_for

TAU = math.tau

DESK_TOP = 3.2  # desk surface height
# the monitor's visible screen: centre (Blender x, y, z), width, height
DESK_SCREEN = {"centre": (0.0, -0.88, 5.42), "width": 4.36, "height": 2.42}


def _rounded_rect(w, d, r, z, seg=4, cx=0.0, cy=0.0):
    """A rounded rectangle ring (w x d, corner radius r) at height z."""
    pts = []
    corners = [(w / 2 - r, d / 2 - r, 0), (-(w / 2 - r), d / 2 - r, 90), (-(w / 2 - r), -(d / 2 - r), 180), (w / 2 - r, -(d / 2 - r), 270)]
    for x0, y0, a0 in corners:
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + x0 + math.cos(a) * r, cy + y0 + math.sin(a) * r, z))
    return pts


def _slab(piece, w, d, h, z0, r=0.06, cx=0.0, cy=0.0):
    """A rounded-corner slab from z0 to z0 + h."""
    piece.loft([_rounded_rect(w, d, r, z0, cx=cx, cy=cy), _rounded_rect(w, d, r, z0 + h, cx=cx, cy=cy)])


def gaming_desk():
    rng = rng_for("GamingDesk")
    wood = Piece("Top", "Wood", (92, 62, 44), collide="Box")
    frame = Piece("Frame", "Metal", (34, 34, 40), collide="None")
    plastic = Piece("Plastic", "SmoothPlastic", (26, 26, 32), collide="None")
    rgb_cyan = Piece("GlowCyan", "Neon", (40, 220, 255), collide="None", neon_light={"range": 8, "brightness": 1.2})
    rgb_pink = Piece("GlowPink", "Neon", (255, 60, 200), collide="None")
    keys = Piece("Keys", "SmoothPlastic", (44, 44, 52), collide="None")
    pad = Piece("Pad", "Fabric", (30, 30, 38), collide="None")
    glass = Piece("Glass", "Glass", (120, 130, 150), collide="None", transparency=0.6)
    cans = Piece("Cans", "Metal", (60, 200, 90), collide="None")
    tins = Piece("CanTops", "Metal", (200, 204, 210), collide="None")
    cushion = Piece("Cushions", "Leather", (40, 40, 46), collide="None")
    mug = Piece("Mug", "SmoothPlastic", (230, 226, 214), collide="None")

    w, d = 8.4, 3.8
    # desk: thick wood top with a rounded front, black steel legs and a cross bar
    _slab(wood, w, d, 0.26, DESK_TOP - 0.26, r=0.08)
    for x in (-w / 2 + 0.35, w / 2 - 0.35):
        frame.box((0.24, d - 0.5, 0.2), at=(x, 0, DESK_TOP - 0.36))
        for y in (-d / 2 + 0.35, d / 2 - 0.35):
            frame.box((0.2, 0.2, DESK_TOP - 0.36), at=(x, y, (DESK_TOP - 0.36) / 2))
        frame.box((0.24, d - 0.4, 0.14), at=(x, 0, 0.07))
    frame.box((w - 0.9, 0.16, 0.16), at=(0, -d / 2 + 0.35, 1.0))
    # LED strip under the front edge
    rgb_cyan.box((w - 0.4, 0.05, 0.05), at=(0, d / 2 - 0.12, DESK_TOP - 0.3))

    # monitor: stand foot, neck, a slim panel with a thicker back
    sx, sy, sz = DESK_SCREEN["centre"]
    sw, sh = DESK_SCREEN["width"], DESK_SCREEN["height"]
    _slab(plastic, 1.5, 0.9, 0.08, DESK_TOP, r=0.2, cy=-1.15)
    plastic.box((0.26, 0.14, 1.75), at=(0, -1.28, DESK_TOP + 0.95), rot=(-6, 0, 0))
    plastic.box((sw + 0.16, 0.12, sh + 0.18), at=(sx, sy - 0.07, sz))  # panel with bezel
    # the monitor's bulging back
    plastic.loft([[(sx - 1.3, sy - 0.13, sz - 0.8), (sx + 1.3, sy - 0.13, sz - 0.8), (sx + 1.3, sy - 0.13, sz + 0.8), (sx - 1.3, sy - 0.13, sz + 0.8)],
                  [(sx - 0.9, sy - 0.38, sz - 0.5), (sx + 0.9, sy - 0.38, sz - 0.5), (sx + 0.9, sy - 0.38, sz + 0.5), (sx - 0.9, sy - 0.38, sz + 0.5)]])
    rgb_pink.box((sw - 0.4, 0.04, 0.04), at=(sx, sy - 0.15, sz - sh / 2 + 0.1))  # back glow on the wall

    # keyboard: a slim base, rows of keycaps, a glow strip underneath
    kx, ky = -0.4, 0.55
    _slab(plastic, 2.9, 0.95, 0.12, DESK_TOP, r=0.06, cx=kx, cy=ky)
    rgb_cyan.box((2.8, 0.9, 0.02), at=(kx, ky, DESK_TOP + 0.005))
    for row in range(5):
        y = ky + 0.33 - row * 0.165
        n = 15 if row < 4 else 9
        width = 2.7 if row < 4 else 2.0
        for k in range(n):
            x = kx - width / 2 + width / n * (k + 0.5)
            keys.box((width / n * 0.8, 0.13, 0.07), at=(x, y, DESK_TOP + 0.16), taper=(0.85, 0.85))
    # mouse pad and mouse
    pad.box((6.2, 2.2, 0.03), at=(0.2, 0.55, DESK_TOP + 0.015))
    rgb_pink.box((6.24, 0.03, 0.035), at=(0.2, 0.55 + 1.117, DESK_TOP + 0.025))
    plastic.ball(0.2, at=(2.0, 0.55, DESK_TOP + 0.08), squash=(0.85, 1.4, 0.55), subdiv=2)
    rgb_cyan.box((0.05, 0.12, 0.02), at=(2.0, 0.72, DESK_TOP + 0.17))

    # PC tower on the right end of the desk, glass side toward you, glowing fans inside
    px, py = 3.35, -0.35
    tw, td, th = 1.25, 2.6, 2.9
    plastic.box((tw, td, 0.12), at=(px, py, DESK_TOP + 0.06))
    plastic.box((tw, td, 0.12), at=(px, py, DESK_TOP + th - 0.06))
    plastic.box((0.1, td, th), at=(px + tw / 2 - 0.05, py, DESK_TOP + th / 2))
    plastic.box((tw, 0.12, th), at=(px, py - td / 2 + 0.06, DESK_TOP + th / 2))
    plastic.box((tw, 0.16, th), at=(px, py + td / 2 - 0.08, DESK_TOP + th / 2))
    glass.box((0.04, td - 0.2, th - 0.2), at=(px - tw / 2 + 0.06, py, DESK_TOP + th / 2))
    for i, z in enumerate((0.75, 1.55, 2.35)):
        ring_piece = rgb_pink if i % 2 else rgb_cyan
        fy = py + td / 2 - 0.25
        ring_piece.cyl(0.36, 0.36, 0.05, at=(px, fy, DESK_TOP + z), rot=(-90, 0, 0), segments=16)
        keys.cyl(0.3, 0.3, 0.1, at=(px, fy - 0.025, DESK_TOP + z), rot=(-90, 0, 0), segments=16)
    rgb_cyan.box((0.05, 0.05, 0.5), at=(px + 0.2, py + td / 2 + 0.01, DESK_TOP + 2.65))  # power light
    frame.box((0.8, 1.2, 0.55), at=(px - 0.05, py - 0.2, DESK_TOP + 1.1))  # graphics card inside

    # energy drinks: two standing, one knocked over, plus a mug
    for i, (x, y) in enumerate(((-3.3, 0.9), (-2.85, 1.15))):
        cans.cyl(0.17, 0.17, 0.58, at=(x, y, DESK_TOP), segments=12)
        tins.cyl(0.17, 0.14, 0.06, at=(x, y, DESK_TOP + 0.58), segments=12)
        tins.cyl(0.15, 0.17, 0.05, at=(x, y, DESK_TOP), segments=12)
    cans.cyl(0.17, 0.17, 0.58, at=(-3.6, 0.1, DESK_TOP + 0.17), rot=(0, 90, 28), segments=12)
    mug.cyl(0.24, 0.24, 0.48, at=(-2.4, -0.6, DESK_TOP), segments=12)
    mug.tube([(-2.17, -0.6, DESK_TOP + 0.38), (-2.0, -0.6, DESK_TOP + 0.3), (-2.0, -0.6, DESK_TOP + 0.15), (-2.17, -0.6, DESK_TOP + 0.08)], [0.04] * 4, sides=5)

    # headphones on a stand at the left end
    hx, hy = -3.2, -0.9
    _slab(plastic, 0.7, 0.7, 0.06, DESK_TOP, r=0.2, cx=hx, cy=hy)
    plastic.cyl(0.05, 0.05, 1.5, at=(hx, hy, DESK_TOP + 0.06), segments=6)
    arc = [(hx + 0.55 * math.cos(a), hy, DESK_TOP + 1.25 + 0.5 * math.sin(a)) for a in (math.radians(v) for v in (10, 45, 90, 135, 170))]
    plastic.tube(arc, [0.06] * 5, sides=6)
    for side in (-1, 1):
        cushion.cyl(0.3, 0.3, 0.2, at=(hx + side * 0.56, hy - 0.1, DESK_TOP + 1.25), rot=(0, 90, 0), segments=12)
        rgb_cyan.cyl(0.18, 0.18, 0.02, at=(hx + side * 0.67 + (0.0 if side > 0 else -0.02), hy - 0.1, DESK_TOP + 1.25), rot=(0, 90, 0), segments=10)
    wood.bevel(width=0.04, angle=40)
    return [wood, frame, plastic, rgb_cyan, rgb_pink, keys, pad, glass, cans, tins, cushion, mug]


def bedroom_window():
    """A window for the wall opening 7 wide and 6.5 tall. Origin at the bottom centre of the opening,
    on the wall's inner face; the room is +Y."""
    frame = Piece("Frame", "Wood", (236, 232, 222), collide="Box")
    glass = Piece("Glass", "Glass", (150, 180, 220), collide="None", transparency=0.75)
    curtain = Piece("Curtains", "Fabric", (54, 74, 120), collide="None")
    rod = Piece("Rod", "Metal", (60, 58, 56), collide="None")
    w, h = 7.0, 6.5
    t = 0.32
    # outer frame
    frame.box((w + 0.4, 0.5, t), at=(0, -0.05, h + t / 2))
    frame.box((t, 0.5, h + 0.2), at=(-w / 2 - 0.04, -0.05, h / 2))
    frame.box((t, 0.5, h + 0.2), at=(w / 2 + 0.04, -0.05, h / 2))
    # sill sticking into the room
    frame.box((w + 1.0, 0.95, 0.22), at=(0, 0.25, -0.11))
    frame.box((w + 0.6, 0.2, 0.5), at=(0, 0.6, -0.42), taper=(1.0, 0.6))
    # two sashes, each with a cross of mullions
    for side in (-1, 1):
        cx = side * w / 4
        frame.box((w / 2, 0.22, 0.14), at=(cx, -0.1, h * 0.52))
        frame.box((0.12, 0.22, h), at=(cx, -0.1, h / 2))
    frame.box((0.22, 0.3, h), at=(0, -0.1, h / 2))
    glass.box((w, 0.05, h), at=(0, -0.13, h / 2))
    # curtain rod and two gathered curtains, open to the sides
    rod.cyl(0.06, 0.06, w + 3.2, at=(-(w + 3.2) / 2, 0.55, h + 0.7), rot=(0, 90, 0), segments=8)
    for side in (-1, 1):
        rod.ball(0.14, at=(side * (w / 2 + 1.65), 0.55, h + 0.7), subdiv=1)
        x0 = side * (w / 2 - 0.2)
        x1 = side * (w / 2 + 1.5)
        rings = []
        for k in range(7):
            t_ = k / 6
            z = h + 0.6 - t_ * (h + 0.9)
            # gathered: narrow near the tie-back, wider at the top and bottom
            pinch = 0.55 + 0.45 * abs(t_ - 0.55) / 0.55
            xa = x1 - (x1 - x0) * pinch
            pts = []
            folds = 6
            for f in range(folds + 1):
                u = f / folds
                x = xa + (x1 - xa) * u
                y = 0.55 + 0.14 * math.sin(u * folds * math.pi)
                pts.append((x, y, z))
            back = [(x, y - 0.1, z) for x, y, z in reversed(pts)]
            rings.append(pts + back)
        curtain.loft(rings)
    frame.bevel(width=0.03, angle=40)
    return [frame, glass, curtain, rod]


def phone():
    body = Piece("Body", "SmoothPlastic", (30, 30, 36), collide="None")
    screen = Piece("Screen", "Neon", (150, 200, 255), collide="None", neon_light={"range": 4, "brightness": 0.6})
    _slab(body, 0.36, 0.72, 0.05, 0, r=0.06)
    screen.box((0.31, 0.64, 0.02), at=(0, 0, 0.062))
    return [body, screen]


MODELS = {
    "GamingDesk": gaming_desk,
    "BedroomWindow": bedroom_window,
    "Phone": phone,
}
