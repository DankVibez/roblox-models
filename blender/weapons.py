"""Weapons, built around the grip: the blade runs along +Y, its edge along Z (so in the hand the edge,
not the flat, leads the overhead chop), and its thickness along X.
"""

import math

from lowpoly import Piece

TAU = math.tau


def _grip(piece, length=1.1, radius=0.16, ridges=7):
    """A wrapped grip: rings alternate thick and thin so the wrap reads as ridges."""
    pts, radii = [], []
    n = ridges * 2
    for i in range(n + 1):
        y = -length / 2 + length * i / n
        pts.append((0, y, 0))
        radii.append(radius * (1.08 if i % 2 else 0.97))
    piece.tube(pts, radii, sides=8)


def _section(y, width, thick, fuller=0.0):
    """Blade cross-section at `y`: bevelled edges top and bottom, flat faces, and an optional
    fuller (groove) down the middle (0 = none, 1 = deepest). Always 12 points."""
    w, t = width / 2, thick / 2
    g = t * (1 - 0.55 * fuller)
    right = [(0, w), (t, w * 0.62), (t, w * 0.24), (g, 0), (t, -w * 0.24), (t, -w * 0.62)]
    left = [(0, -w), (-t, -w * 0.62), (-t, -w * 0.24), (-g, 0), (-t, w * 0.24), (-t, w * 0.62)]
    return [(x, y, z) for x, z in right + left]


def wooden_sword():
    blade = Piece("Blade", "WoodPlanks", (198, 160, 110), collide="None")
    blade.loft([_section(0.78, 0.52, 0.2), _section(2.6, 0.5, 0.19), _section(3.75, 0.46, 0.18), _section(4.08, 0.3, 0.16)], tip=(0, 4.25, 0))
    blade.bevel(width=0.02, angle=30)
    hilt = Piece("Hilt", "Wood", (106, 70, 42), collide="None")
    hilt.box((0.32, 0.3, 1.25), at=(0, 0.64, 0))
    hilt.ball(0.17, at=(0, 0.64, 0.66), squash=(1, 1.1, 0.8), subdiv=1)
    hilt.ball(0.17, at=(0, 0.64, -0.66), squash=(1, 1.1, 0.8), subdiv=1)
    hilt.ball(0.23, at=(0, -0.72, 0), squash=(1, 0.85, 1), subdiv=2)
    hilt.bevel(width=0.03)
    grip = Piece("Grip", "Fabric", (150, 116, 78), collide="None")
    _grip(grip, radius=0.155, ridges=6)
    return [blade, hilt, grip]


def iron_sword():
    blade = Piece("Blade", "Metal", (206, 210, 220), collide="None")
    blade.loft(
        [
            _section(0.76, 0.46, 0.15),
            _section(1.0, 0.45, 0.14, fuller=0.2),
            _section(1.25, 0.44, 0.14, fuller=1),
            _section(3.4, 0.38, 0.13, fuller=1),
            _section(3.75, 0.34, 0.12, fuller=0.1),
            _section(4.2, 0.22, 0.1),
        ],
        tip=(0, 4.7, 0),
    )
    blade.bevel(width=0.012, angle=25)
    guard = Piece("Guard", "Metal", (172, 138, 74), collide="None")
    # curved crossguard sweeping slightly toward the blade, with knobbed ends
    arc = [(0, 0.74, -0.86), (0, 0.66, -0.5), (0, 0.63, 0), (0, 0.66, 0.5), (0, 0.74, 0.86)]
    guard.tube(arc, [0.08, 0.1, 0.12, 0.1, 0.08], sides=8)
    guard.ball(0.11, at=(0, 0.75, 0.9), subdiv=1)
    guard.ball(0.11, at=(0, 0.75, -0.9), subdiv=1)
    guard.box((0.3, 0.34, 0.38), at=(0, 0.64, 0))
    # wheel pommel
    guard.cyl(0.26, 0.26, 0.18, at=(-0.09, -0.72, 0), rot=(0, 90, 0), segments=12)
    guard.ball(0.08, at=(0, -0.94, 0), subdiv=1)
    guard.bevel(width=0.025, angle=30)
    grip = Piece("Grip", "Leather", (72, 48, 32), collide="None")
    _grip(grip, radius=0.15, ridges=7)
    return [blade, guard, grip]


def meadow_cleaver():
    # the edge is the bottom (-Z) side, which leads the downward chop
    stations = [0.72, 1.6, 2.6, 3.5, 4.0]
    edge_z = [-0.2, -0.34, -0.44, -0.4, -0.12]
    mid_z = [z + 0.26 for z in edge_z]
    top_z = 0.86
    body = Piece("Blade", "Metal", (146, 204, 116), collide="None")
    outline = [(stations[0], mid_z[0])] + list(zip(stations[1:], mid_z[1:])) + [(4.12, 0.3), (3.95, top_z), (0.72, top_z * 0.92)]
    body.poly_yz(outline, 0.24)
    body.cut(lambda c: c.cyl(0.19, 0.19, 1.0, at=(-0.5, 3.45, 0.52), rot=(0, 90, 0), segments=10))
    body.bevel(width=0.02, angle=30)
    # sharpened edge: tapers from the body's thickness to a thin edge
    edge = Piece("Edge", "Metal", (226, 230, 236), collide="None")
    rings = [[(0.12, y, zm), (0.012, y, ze), (-0.012, y, ze), (-0.12, y, zm)] for y, zm, ze in zip(stations, mid_z, edge_z)]
    edge.loft(rings)
    spine = Piece("Spine", "Metal", (96, 140, 82), collide="None")
    spine.box((0.3, 3.3, 0.14), at=(0, 2.33, top_z * 0.96), rot=(-1.5, 0, 0))
    handle = Piece("Handle", "Wood", (86, 58, 36), collide="None")
    handle.box((0.3, 0.16, 0.72), at=(0, 0.64, 0.3))  # bolster
    _grip(handle, radius=0.17, ridges=5)
    handle.ball(0.21, at=(0, -0.68, 0), squash=(1, 0.8, 1), subdiv=1)
    handle.bevel(width=0.025)
    rivets = Piece("Rivets", "Metal", (196, 198, 204), collide="None")
    for y in (-0.32, 0.0, 0.32):
        rivets.ball(0.06, at=(0.165, y, 0), subdiv=1)
        rivets.ball(0.06, at=(-0.165, y, 0), subdiv=1)
    return [body, edge, spine, handle, rivets]
