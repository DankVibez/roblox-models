# Floor 1 enemies, batch A: slimes, boar, spider, crabs, training dummy, golems and spirits (AGENTS.md > Models).
#
#   blender --background --factory-startup --python tools/blender/build_floor1_mobs_a.py -- [--preview <folder>]
#                                                                                        [--only Name1,Name2]
#
# Writes art/Enemies/Floor1MobsA.{blend,fbx} and src/server/Modules/AssetManifests/Floor1MobsA.luau
# (see tools/blender/README.md). Every model faces +Y and stands on z = 0; floaters hover.
import math
import os
import random
import sys

import bmesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glazelib as G  # noqa: E402
from glazelib import V  # noqa: E402

G.reset()


# ----------------------------------------------------------------------------------------------------------------------
# Small helpers shared by the models below


def lerp(a, b, t):
    return a + (b - a) * t


def frame(n, lx=0.0, ly=0.0, lz=0.0, roll=0.0):
    """A point in the local frame of a surface normal n: local z = along n, local x ~ world X, local y ~ world -Z."""
    return G.aim(n, roll).to_3x3() @ V(lx, ly, lz)


def prof_r(profile, z):
    """Radius of a lathe profile [(r, z), ...] (z ascending) at height z."""
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if z0 <= z <= z1:
            return lerp(r0, r1, (z - z0) / max(z1 - z0, 1e-6))
    return profile[-1][0] if z > profile[-1][1] else profile[0][0]


def prof_surface(profile, z, az, base=(0, 0, 0)):
    """Point and normal on a lathe surface at height z and azimuth az (degrees, 0 = +Y, 90 = +X)."""
    r = prof_r(profile, z)
    dz = 0.02
    slope = (prof_r(profile, z + dz) - prof_r(profile, z - dz)) / (2 * dz)
    a = math.radians(az)
    radial = V(math.sin(a), math.cos(a), 0)
    p = V(base) + radial * r + V(0, 0, z)
    n = (radial - V(0, 0, slope)).normalized()
    return p, n


def ell_surface(c, r, az, el):
    """Point and normal on an ellipsoid (centre c, radii r) at azimuth az (0 = +Y, 90 = +X) and elevation el (deg)."""
    a, e = math.radians(az), math.radians(el)
    d = V(math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))
    p = V(c) + V(r[0] * d.x, r[1] * d.y, r[2] * d.z)
    n = V(d.x / r[0], d.y / r[1], d.z / r[2]).normalized()
    return p, n


def ring(center, rx, rz_top, rz_bot, n=16, axis="y", y_shift=0.0):
    """Cross-section ring in the XZ plane (for lofting along Y): an ellipse with different top and bottom heights."""
    pts = []
    c = V(center)
    for i in range(n):
        a = 2 * math.pi * i / n
        s, co = math.sin(a), math.cos(a)
        rz = rz_top if s >= 0 else rz_bot
        pts.append(c + V(co * rx, 0, s * rz))
    return pts


def leaf(part, base, direction, length, width, thick=0.035, lift=0.0, steps=7):
    """A pointed leaf / petal / fin: a lens-shaped blade from base along direction, its tip curling up by lift."""
    d = V(direction).normalized()
    pts, radii = [], []
    for i in range(steps + 1):
        t = i / steps
        pts.append(V(base) + d * length * t + V(0, 0, lift * t * t))
        radii.append(width * math.sin(math.pi * min(max(t, 0.0), 1.0)) ** 0.8)
    radii[0] = radii[-1] = 0.0
    prof = [(math.cos(2 * math.pi * k / 8), math.sin(2 * math.pi * k / 8) * thick / width) for k in range(8)]
    return part.tube(pts, radii, profile=prof)


def ico(part, radius, at=(0, 0, 0), r=None, subdivisions=2):
    """Like Part.ico, but returns only the new vertices. (Part.ico with subdivisions >= 2 hands back every vertex
    already in the Part, so jittering its result would also move the shapes made before it.) Builds the icosphere
    in a scratch bmesh and copies it in."""
    if isinstance(radius, (int, float)):
        radius = (radius, radius, radius)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdivisions, radius=1.0, matrix=G.place(at, r, radius))
    tmp.verts.index_update()
    new = [part.bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        part.bm.faces.new([new[v.index] for v in f.verts])
    tmp.free()
    return new


def rock(part, radius, at, seed, amount=0.12, r=None, subdivisions=1):
    """A faceted boulder: a jittered icosphere."""
    verts = ico(part, radius, at, r=r, subdivisions=subdivisions)
    size = radius if isinstance(radius, (int, float)) else min(radius)
    part.jitter(verts, size * amount, seed=seed)
    return verts


def star(part, at, size, n=(0, 1, 0), thick=0.02):
    """A four-pointed sparkle: two crossed thin diamonds facing along n."""
    m = G.aim(n)
    out = []
    for roll in (0, 90):
        r = m @ G.rot(0, 0, roll) @ G.rot(-90, 0, 0)
        out += part.plate([(0, size), (size * 0.22, 0), (0, -size), (-size * 0.22, 0)], thick, at=at, r=r)
    return out


# ----------------------------------------------------------------------------------------------------------------------
# 1-3. Slimes (rig Slime): one function, three looks.

SLIME_SHAPE = [(0.0, 0.0), (0.72, 0.0), (0.9, 0.025), (0.985, 0.09), (1.0, 0.19), (0.985, 0.31), (0.94, 0.44),
               (0.86, 0.57), (0.74, 0.69), (0.58, 0.8), (0.39, 0.89), (0.19, 0.96), (0.0, 1.0)]


def slime(name, look):
    m = G.Model(name, "Enemy", rig="Slime", hip=0.3)
    w, h = look["w"], look["h"]
    m.bone("Body", (0, 0, 0.9 * h / 2.2))
    prof = [(r * w, t * h) for r, t in SLIME_SHAPE]
    if look.get("peak"):
        # Pull the top into a soft droplet tip.
        prof = [(r * (1 - 0.35 * max(0.0, (z / h - 0.7) / 0.3)), z + look["peak"] * max(0.0, (z / h - 0.75) / 0.25) ** 2)
                for r, z in prof]
    color = look["color"]
    body = m.part("Body", color, bone="Body", subdiv=1, transparency=look.get("alpha", 0.2), reflectance=0.12)
    verts = body.lathe(prof, (0, 0, 0), segments=24)
    # Goopy, wavy base: the jelly sags into soft lobes where it meets the ground.
    for v in verts:
        k = max(0.0, 1 - v.co.z / (0.3 * h)) ** 1.5
        if k > 0 and (v.co.x or v.co.y):
            a = math.atan2(v.co.x, v.co.y)
            f = 1 + 0.07 * k * math.cos(7 * a + 0.4)
            v.co.x *= f
            v.co.y *= f

    # Darker core floating inside the jelly.
    if look.get("heart"):
        heart = m.part("Core", look["heart"], "Neon", bone="Body", glow={"range": 8, "brightness": 1.2})
        hc = V(0, 0.25, h * 0.45)
        for sx in (-1, 1):
            heart.ball((0.3, 0.22, 0.3), hc + V(sx * 0.21, 0, 0.1), segments=14, rings=10)
        heart.lathe([(0.0, 0.0), (0.12, 0.12), (0.3, 0.36), (0.44, 0.58), (0.4, 0.66), (0.0, 0.7)],
                    hc - V(0, 0, 0.6), segments=14, scale=(1, 0.66))
    else:
        core = m.part("Core", look["core"], bone="Body", subdiv=1)
        core.ball((0.62 * w / 1.4, 0.55 * w / 1.4, 0.5 * h / 2.2), (0.12, -0.15, h * 0.36), segments=12, rings=8)
    if look.get("bubbles"):
        bub = m.part("Bubbles", look["bubbles"], bone="Body", transparency=0.25)
        rng = random.Random(3)
        for i in range(8):
            az = rng.uniform(0, 360)
            z = rng.uniform(0.2, 0.6) * h
            rad = prof_r(prof, z) * rng.uniform(0.25, 0.6)
            br = rng.uniform(0.07, 0.14)
            bub.ball(br, (math.sin(math.radians(az)) * rad, math.cos(math.radians(az)) * rad, z), segments=8, rings=6)

    # Big shiny eyes: dark oval, coloured lower iris, two highlights.
    eye_z, eye_az = h * look.get("eye_z", 0.44), look.get("eye_az", 21)
    ew, eh, ed = 0.2 * w / 1.4, 0.29 * h / 2.2, 0.08
    eyes = m.part("Eyes", (26, 24, 36), bone="Body")
    iris = m.part("Iris", look["iris"], bone="Body")
    shine = m.part("EyeShine", "Eye", bone="Body")
    for sx in (-1, 1):
        p, n = prof_surface(prof, eye_z, sx * eye_az)
        c = p - n * 0.03
        eyes.ball((ew, eh, ed), c, r=G.aim(n), segments=16, rings=10)
        iris.ball((ew * 0.72, eh * 0.48, ed * 0.6), c + frame(n, 0, eh * 0.42, ed * 0.62), r=G.aim(n),
                  segments=12, rings=8)
        shine.ball((ew * 0.36, ew * 0.36, 0.03), c + frame(n, ew * 0.32, -eh * 0.42, ed * 0.78), r=G.aim(n),
                   segments=10, rings=6)
        shine.ball((ew * 0.17, ew * 0.17, 0.02), c + frame(n, -ew * 0.4, eh * 0.38, ed * 0.75), r=G.aim(n),
                   segments=8, rings=6)

    # Mouth.
    mouth_z = h * look.get("mouth_z", 0.3)
    mouth = m.part("Mouth", look["mouth_color"], bone="Body")
    style = look.get("mouth", "smile")
    if style == "open":
        p, n = prof_surface(prof, mouth_z, 0)
        mouth.ball((0.16, 0.12, 0.06), p - n * 0.01, r=G.aim(n), segments=12, rings=8)
        tongue = m.part("Tongue", "Tongue", bone="Body")
        tongue.ball((0.09, 0.05, 0.04), p + frame(n, 0, 0.06, 0.035), r=G.aim(n), segments=10, rings=6)
    else:
        pts = []
        span = 0.2 if style == "smile" else 0.24
        for i in range(9):
            t = i / 8
            x = lerp(-span, span, t)
            if style == "smile":
                dz = -0.07 * (1 - (x / span) ** 2)
            else:  # cat mouth: two little arcs
                u = abs(x) / span
                dz = -0.06 * math.sin(math.pi * u)
            z = mouth_z + dz
            r = prof_r(prof, z)
            pts.append(V(x, math.sqrt(max(r * r - x * x, 0)) + 0.005, z))
        mouth.tube(pts, [0.03] + [0.04] * 7 + [0.03], segments=6)

    if look.get("blush"):
        blush = m.part("Blush", look["blush"], bone="Body")
        for sx in (-1, 1):
            p, n = prof_surface(prof, eye_z - eh * 1.25, sx * (eye_az + 13))
            blush.ball((0.17, 0.09, 0.03), p - n * 0.005, r=G.aim(n), segments=12, rings=6)

    # Glossy highlight on the dome (reads as wet jelly in any lighting).
    gloss = m.part("Gloss", (255, 255, 255), bone="Body")
    pts, radii = [], []
    for i in range(9):
        t = i / 8
        p, n = prof_surface(prof, h * lerp(0.62, 0.84, t), lerp(62, 24, t))
        pts.append(p - n * 0.02)
        radii.append(0.075 * math.sin(math.pi * t) ** 0.7)
    gloss.tube(pts, radii, segments=8)
    p, n = prof_surface(prof, h * 0.53, 66)
    gloss.ball((0.07, 0.07, 0.04), p - n * 0.015, r=G.aim(n), segments=8, rings=6)

    top = V(0, 0, prof[-1][1])
    if look.get("sprout"):
        stem = m.part("Stem", (96, 140, 56), bone="Body")
        stem.tube([top - V(0, 0, 0.12), top + V(0.0, 0.0, 0.14), top + V(0.04, 0.02, 0.3), top + V(0.1, 0.04, 0.38)],
                  [0.06, 0.055, 0.045, 0.035], segments=8)
        leaves = m.part("Leaves", (128, 200, 70), bone="Body")
        tip = top + V(0.09, 0.04, 0.37)
        leaf(leaves, tip, (1, 0.3, 0.25), 0.55, 0.17, thick=0.035, lift=0.16)
        leaf(leaves, tip, (-1, -0.15, 0.35), 0.4, 0.13, thick=0.035, lift=0.12)
    if look.get("antenna"):
        stalk = m.part("Antenna", G.shade(color, 0.85), bone="Body")
        pts = [top - V(0, 0, 0.15), top + V(0, 0.0, 0.1), top + V(0, 0.06, 0.3), top + V(0, 0.18, 0.44),
               top + V(0, 0.3, 0.48)]
        stalk.tube(pts, [0.06, 0.055, 0.045, 0.04, 0.035], segments=8)
        drop = m.part("Droplet", look["antenna"], "Neon", bone="Body", glow={"range": 6, "brightness": 1})
        tip = top + V(0, 0.38, 0.46)
        drop.lathe([(0.0, 0.0), (0.11, 0.03), (0.17, 0.1), (0.175, 0.18), (0.13, 0.27), (0.06, 0.36), (0.0, 0.44)],
                   tip - V(0, 0, 0.3), segments=12)
    if look.get("sparkles"):
        sp = m.part("Sparkles", look["sparkles"], "Neon", bone="Body")
        for az, z, s in ((-50, 0.8, 0.2), (58, 0.52, 0.15), (-75, 0.34, 0.13), (95, 0.82, 0.12), (175, 0.6, 0.16),
                         (-130, 0.75, 0.13)):
            p, n = prof_surface(prof, h * z, az)
            star(sp, p + n * 0.16, s, (n + V(0, 0.8, 0.3)).normalized(), thick=0.03)
    if look.get("crown"):
        crown = m.part("Crown", "Gold", "Metal", bone="Body", sharp=40)
        cc = top + V(0.14, 0.06, -0.1)
        tilt = G.rot(-10, 16, 0).to_3x3()
        n_spk = 5
        rc = 0.36
        band = [(rc - 0.03, 0.0), (rc + 0.035, 0.0), (rc + 0.055, 0.04), (rc + 0.055, 0.16), (rc + 0.03, 0.21),
                (rc - 0.03, 0.21)]
        crown.loft([[cc + tilt @ V(math.cos(2 * math.pi * k / 24) * r, math.sin(2 * math.pi * k / 24) * r, z)
                     for k in range(24)] for r, z in band + band[:1]], cap_start=False, cap_end=False)
        gems = m.part("CrownGems", "Ruby", bone="Body")
        for i in range(n_spk):
            a = 2 * math.pi * i / n_spk + math.pi / 2
            out = V(math.cos(a), math.sin(a), 0)
            base = cc + tilt @ (out * (rc + 0.01) + V(0, 0, 0.16))
            d = tilt @ (out * 0.12 + V(0, 0, 1)).normalized()
            crown.horn(base, d, 0.3, 0.1, segments=6, steps=3)
            crown.ball(0.05, base + d * 0.31, segments=8, rings=6)
            gems.ball((0.06, 0.06, 0.06), cc + tilt @ (out * (rc + 0.05) + V(0, 0, 0.1)), segments=8, rings=6)
    return m


def green_slime():
    m = slime("GreenSlime", {
        "w": 1.4, "h": 2.15, "color": (120, 222, 104), "core": (54, 140, 58), "iris": (60, 120, 70),
        "mouth_color": (36, 70, 40), "mouth": "smile", "sprout": True,
    })
    return m


def blue_slime():
    return slime("BlueSlime", {
        "w": 1.4, "h": 2.05, "peak": 0.25, "color": (96, 176, 255), "core": (40, 96, 210), "iris": (60, 110, 200),
        "mouth_color": (30, 40, 80), "mouth": "open", "bubbles": (220, 244, 255), "antenna": (150, 230, 255),
        "sparkles": (230, 250, 255),
    })


def pink_slime():
    return slime("PinkSlime", {
        "w": 1.55, "h": 2.45, "color": (255, 150, 200), "heart": (255, 60, 140), "iris": (200, 70, 130),
        "mouth_color": (110, 40, 70), "mouth": "cat", "blush": (255, 100, 150), "crown": True, "alpha": 0.3,
        "sparkles": (255, 236, 160),
    })


# ----------------------------------------------------------------------------------------------------------------------
# 4. Boar (Quadruped): a fast, angry charger.


def yloft(part, stations, n=16, x=0.0):
    """Lofts cross-section rings along +Y. stations: [(y, centre z, half width, top height, bottom height), ...];
    a station with half width 0 makes a pointed (rounded after subdiv) end."""
    return part.loft([ring((x, y, cz), rx, top, bot, n) for y, cz, rx, top, bot in stations])


def station_at(stations, y):
    """Interpolated (cz, rx, top, bot) of a yloft at y."""
    for a, b in zip(stations, stations[1:]):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / max(b[0] - a[0], 1e-6)
            return tuple(lerp(a[i], b[i], t) for i in range(1, 5))
    return stations[-1][1:]


def boar():
    m = G.Model("Boar", "Enemy", rig="Quadruped", hip=1.55)
    hide, dark, belly_c = (128, 86, 58), (58, 40, 32), (176, 136, 100)
    snout_c, hoof_c, eye_c = (196, 132, 118), (48, 40, 40), (255, 70, 40)
    m.bone("Body", (0, -0.2, 1.95))
    m.bone("Head", (0, 1.3, 2.1))
    m.bone("Jaw", (0, 1.7, 1.62))
    m.bone("Tail", (0, -2.32, 2.2))

    # Body: heavy shoulders with a hump, sloping down to a smaller rump.
    st = [(-2.42, 1.9, 0.0, 0.0, 0.0), (-2.3, 1.9, 0.42, 0.4, 0.4), (-2.05, 1.9, 0.72, 0.62, 0.6),
          (-1.55, 1.92, 0.86, 0.72, 0.72), (-0.8, 1.94, 0.94, 0.78, 0.8), (0.0, 1.97, 1.0, 0.86, 0.84),
          (0.55, 2.0, 1.04, 0.96, 0.82), (1.05, 2.0, 0.94, 0.9, 0.76), (1.42, 1.98, 0.72, 0.7, 0.6),
          (1.66, 1.98, 0.0, 0.0, 0.0)]
    body = m.part("Body", hide, bone="Body", subdiv=1)
    yloft(body, st, n=16)
    belly = m.part("Belly", belly_c, bone="Body")
    belly.ball((0.74, 1.5, 0.46), (0, -0.3, 1.52), segments=16, rings=9)
    belly.ball((0.6, 0.55, 0.5), (0, 0.95, 1.62), segments=12, rings=8)  # chest

    # Spiky dark mane down the spine, longest and shaggiest over the shoulders.
    mane = m.part("Mane", dark, bone="Body")
    y = 1.38
    i = 0
    while y > -1.35:
        cz, rx, top, bot = station_at(st, y)
        hump = math.exp(-((y - 0.55) / 0.9) ** 2)
        for x in ((0.0,) if i % 2 == 0 else (-0.15, 0.15)):
            length = 0.32 + 0.42 * hump + (0.05 if x == 0 else 0)
            mane.horn((x, y, cz + top - 0.14), (x * 2.2, -0.75, 1.0), length, 0.12 if x == 0 else 0.1,
                      curve=(0, -0.12, 0), segments=5, steps=3)
        if 1.3 > y > -0.2 and i % 2 == 0:  # shaggy side bristles over the shoulders
            for side in (-1, 1):
                x = side * (0.36 + 0.06 * (i % 2))
                z = cz + top * math.sqrt(max(0.0, 1 - (x / rx) ** 2)) - 0.08
                mane.horn((x, y, z), (side * 1.0, -0.9, 0.55), 0.2 + 0.18 * hump, 0.08, curve=(0, -0.05, -0.04),
                          segments=5, steps=2)
        y -= 0.17
        i += 1

    # Head: a heavy wedge sloping down to the snout disc.
    hst = [(1.0, 2.16, 0.0, 0.0, 0.0), (1.15, 2.16, 0.42, 0.46, 0.46), (1.4, 2.15, 0.62, 0.6, 0.6),
           (1.7, 2.07, 0.66, 0.6, 0.58), (2.0, 1.92, 0.56, 0.5, 0.48), (2.28, 1.76, 0.42, 0.38, 0.36),
           (2.5, 1.63, 0.33, 0.3, 0.28), (2.64, 1.57, 0.3, 0.28, 0.26), (2.69, 1.57, 0.0, 0.0, 0.0)]
    head = m.part("Head", hide, bone="Head", subdiv=1)
    yloft(head, hst, n=16)
    snout = m.part("Snout", snout_c, bone="Head", sharp=50)
    snout.lathe([(0.0, 0.0), (0.27, 0.0), (0.31, 0.25), (0.31, 0.7), (0.27, 1.0), (0.0, 1.0)],
                (0, 2.58, 1.57), (0, 2.78, 1.57), segments=16, scale=(1, 0.82))
    nostrils = m.part("Nostrils", (52, 30, 30), bone="Head")
    for sx in (-1, 1):
        nostrils.ball((0.07, 0.04, 0.095), (sx * 0.1, 2.775, 1.56), r=(0, sx * 15, 0), segments=10, rings=6)
    eyes = m.part("Eyes", eye_c, "Neon", bone="Head")
    pupils = m.part("Pupils", "Black", bone="Head")
    for sx in (-1, 1):
        eyes.ball((0.05, 0.1, 0.075), (sx * 0.555, 1.83, 2.27), r=(0, 0, sx * 25), segments=10, rings=6)
        pupils.ball((0.03, 0.04, 0.05), (sx * 0.585, 1.87, 2.27), r=(0, 0, sx * 25), segments=8, rings=6)
    brows = m.part("HeadBristles", dark, bone="Head")
    for sx in (-1, 1):
        brows.tube([(sx * 0.5, 1.66, 2.46), (sx * 0.55, 1.82, 2.4), (sx * 0.5, 1.98, 2.27)], [0.07, 0.075, 0.05],
                   segments=8)
        # Sideburn bristles swept back along the cheeks.
        for k in range(4):
            brows.horn((sx * 0.56, 1.5 + k * 0.1, 1.92 - k * 0.05), (sx * 0.55, -1.0, -0.3), 0.36 - k * 0.04, 0.075,
                       curve=(0, -0.04, -0.08), segments=5, steps=2)
    # Forelock: the mane carries on over the head.
    for k in range(5):
        yy = 1.08 + k * 0.1
        cz, rx, top, bot = station_at(hst, yy)
        for x in ((0.0,) if k % 2 == 0 else (-0.12, 0.12)):
            brows.horn((x, yy, cz + top - 0.12), (x * 2, -0.9, 1.0), 0.3 - k * 0.03, 0.1, curve=(0, -0.1, 0),
                       segments=5, steps=3)
    ears = m.part("Ears", G.shade(hide, 0.78), bone="Head", subdiv=0)
    for sx in (-1, 1):
        leaf(ears, (sx * 0.36, 1.32, 2.62), (sx * 0.65, -0.55, 0.65), 0.58, 0.2, thick=0.07, lift=0.06)

    # Jaw with the big curved tusks.
    jaw = m.part("Jaw", G.shade(hide, 0.92), bone="Jaw")
    jaw.ball((0.3, 0.48, 0.15), (0, 2.12, 1.34), r=(-11, 0, 0), segments=14, rings=8)
    tusks = m.part("Tusks", "Bone", bone="Jaw")
    for sx in (-1, 1):
        tusks.horn((sx * 0.25, 2.38, 1.36), (sx * 0.32, 0.32, 1.0), 0.8, 0.095, curve=(sx * 0.14, -0.32, 0.0),
                   segments=8, steps=6)
        tusks.horn((sx * 0.16, 2.5, 1.36), (sx * 0.2, 0.2, 1.0), 0.26, 0.045, curve=(0, -0.06, 0), segments=6,
                   steps=3)

    # Legs: shoulder/ham pivots, a knee joint and split hooves.
    for front, ly in ((True, 0.85), (False, -1.52)):
        for side in (-1, 1):
            n = ("Front" if front else "Back") + ("Left" if side < 0 else "Right")
            x = side * 0.56
            pivot = V(x, ly, 1.6)
            knee = V(x * 1.04, ly + (0.07 if front else 0.12), 0.8)
            ankle = V(x * 1.04, ly + (0.1 if front else 0.02), 0.27)
            m.bone(n + "Leg", pivot)
            m.bone(n + "Lower", knee)
            upper = m.part(n + "Leg", hide, bone=n + "Leg")
            upper.cylinder(0.3 if front else 0.34, 0.2, pivot, knee, segments=10, caps=False)
            upper.ball(0.2, knee, segments=10, rings=6)
            if front:
                upper.ball((0.34, 0.46, 0.5), pivot + V(-side * 0.04, -0.05, -0.02), segments=10, rings=7)
            else:
                upper.ball((0.37, 0.52, 0.55), pivot + V(-side * 0.06, -0.04, 0.0), segments=10, rings=7)
            lower = m.part(n + "Lower", G.shade(dark, 1.2), bone=n + "Lower")
            lower.cylinder(0.19, 0.13, knee, ankle, segments=10, caps=False)
            lower.ball((0.15, 0.16, 0.12), ankle + V(0, 0.0, 0.02), segments=10, rings=6)
            hoof = m.part(n + "Hoof", hoof_c, bone=n + "Lower", sharp=45)
            for t in (-1, 1):
                hoof.lathe([(0.0, 0.0), (0.085, 0.0), (0.08, 0.6), (0.06, 1.0), (0.0, 1.0)],
                           ankle + V(t * 0.07, 0.06, -0.27), ankle + V(t * 0.07, 0.02, -0.02), segments=8,
                           scale=(0.85, 1.15))
            hoof.horn(ankle + V(0, -0.1, 0.0), (0, -0.6, -1), 0.14, 0.05, segments=5, steps=2)  # dewclaw

    # Curly tail with a dark tuft.
    tail = m.part("Tail", hide, bone="Tail")
    c, r = V(0, -2.62, 2.42), 0.2
    pts = [V(0, -2.25, 2.2), V(0, -2.48, 2.24)]
    for k in range(13):
        th = k / 12 * 1.7 * math.pi
        rr = r * (1 - 0.35 * k / 12)
        pts.append(c + V(0.12 * k / 12, -math.sin(th) * rr, -math.cos(th) * rr))
    tail.tube(pts, [0.09 - 0.04 * i / (len(pts) - 1) for i in range(len(pts))], segments=8)
    tuft = m.part("TailTuft", dark, bone="Tail")
    end, prev = pts[-1], pts[-2]
    d = (end - prev).normalized()
    for k in range(5):
        a = 2 * math.pi * k / 5
        tuft.horn(end - d * 0.03, d + V(math.cos(a), 0, math.sin(a)) * 0.6, 0.2, 0.05, segments=5, steps=2)
    return m


# ----------------------------------------------------------------------------------------------------------------------
# 5. ForestSpider (Spider): hairy, eight red eyes, a warning pattern on the abdomen.


def smooth_path(points, per=3):
    """Catmull-Rom through the points, `per` samples per span (keeps the end points)."""
    pts = [V(p) for p in points]
    out = []
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[-1])
    return out


def interp_radii(radii, n_out):
    """Spreads key radii evenly over n_out samples."""
    out = []
    for i in range(n_out):
        t = i / (n_out - 1) * (len(radii) - 1)
        k = min(int(t), len(radii) - 2)
        out.append(lerp(radii[k], radii[k + 1], t - k))
    return out


def ell_point(c, r, rotm, az, el):
    """Point and normal on a rotated ellipsoid."""
    p, n = ell_surface((0, 0, 0), r, az, el)
    return V(c) + rotm @ p, (rotm @ n).normalized()


def forest_spider():
    m = G.Model("ForestSpider", "Enemy", rig="Spider", hip=0.95)
    chit, hair_c, mark_c = (66, 48, 38), (124, 92, 64), (255, 112, 28)
    rng = random.Random(11)
    m.bone("Body", (0, 0.35, 1.0))
    m.bone("Abdomen", (0, -0.25, 1.05))
    m.bone("Fangs", (0, 1.05, 0.95))

    # Cephalothorax with a raised head.
    body = m.part("Body", chit, bone="Body")
    bc, br = V(0, 0.4, 1.02), (0.6, 0.7, 0.42)
    body.ball(br, bc, segments=16, rings=10)
    hc, hr = V(0, 0.82, 1.16), (0.44, 0.4, 0.36)
    body.ball(hr, hc, segments=14, rings=9)
    hairs = m.part("BodyHair", hair_c, bone="Body")
    for i in range(44):
        az, el = rng.uniform(-160, 160), rng.uniform(0, 75)
        if abs(az) < 70 and el < 50:
            continue  # keep the face clear for the eyes
        p, n = ell_surface(bc, br, az, el)
        hairs.horn(p - n * 0.02, n * 0.7 + V(0, -0.6, 0.2), rng.uniform(0.12, 0.2), 0.04, segments=3, steps=1)

    # Eight eyes: two big, two medium, four small.
    eyes = m.part("Eyes", (255, 40, 40), "Neon", bone="Body", glow={"range": 5, "brightness": 0.8})
    for az, el, rad in ((15, 8, 0.11), (31, 34, 0.07), (44, 6, 0.06), (52, 28, 0.05)):
        for sx in (-1, 1):
            p, n = ell_surface(hc, hr, sx * az, el)
            eyes.ball(rad, p - n * rad * 0.35, segments=10 if rad > 0.08 else 8, rings=6)

    # Pedipalps and chelicerae with curved fangs.
    palps = m.part("Palps", chit, bone="Fangs")
    for sx in (-1, 1):
        palps.tube(smooth_path([(sx * 0.3, 1.0, 0.95), (sx * 0.42, 1.3, 1.02), (sx * 0.4, 1.5, 0.75),
                                (sx * 0.36, 1.58, 0.55)], 3), interp_radii([0.08, 0.07, 0.06, 0.04], 10), segments=8)
        palps.limb((sx * 0.14, 1.05, 0.95), (sx * 0.13, 1.26, 0.64), 0.15, 0.1, segments=10)
    fangs = m.part("Fangs", (226, 208, 176), bone="Fangs")
    for sx in (-1, 1):
        fangs.horn((sx * 0.13, 1.28, 0.62), (-sx * 0.2, 0.35, -1), 0.42, 0.075, curve=(-sx * 0.14, -0.12, 0),
                   segments=8, steps=5)

    # Abdomen: big and tilted, with an orange warning pattern and spinnerets.
    ab = m.part("Abdomen", chit, bone="Abdomen")
    ac, ar, arot = V(0, -1.3, 1.18), (0.92, 1.12, 0.74), G.rot(-14, 0, 0).to_3x3()
    ab.ball((1, 1, 1), (0, 0, 0), segments=20, rings=13)
    ab.transform(list(ab.bm.verts), G.Matrix.Translation(ac) @ arot.to_4x4() @ G.Matrix.Diagonal((*ar, 1)))
    ab.cylinder(0.16, 0.2, (0, -0.15, 1.05), (0, -0.4, 1.1), segments=10)  # waist
    for sx in (-0.12, 0.12, 0.0):
        p, n = ell_point(ac, ar, arot, 180 + sx * 60, -28 if sx == 0.0 else -22)
        ab.ball((0.1, 0.1, 0.16), p + n * 0.02, r=G.aim(n), segments=8, rings=6)
    marks = m.part("Markings", mark_c, bone="Abdomen")
    # (azimuth, elevation, half width, half length, roll): a row of diamonds down the back, chevrons beside them
    # and dots along the flanks.
    pattern = [(180, 76, 0.24, 0.27, 0), (180, 54, 0.17, 0.2, 0), (180, 34, 0.13, 0.16, 0), (180, 15, 0.09, 0.12, 0)]
    for sx in (-1, 1):
        for el, size in ((60, 0.24), (40, 0.2), (21, 0.15)):
            pattern.append((180 + sx * 30, el, 0.06, size, sx * 38))
        for el in (45, 25, 5):
            pattern.append((180 + sx * 58, el, 0.07, 0.07, 0))
    for az, el, a, b, roll in pattern:
        p, n = ell_point(ac, ar, arot, az, el)
        marks.ball((a, b, 0.035), p - n * 0.012, r=G.aim(n, roll), segments=10, rings=6)
    ahair = m.part("AbdomenHair", hair_c, bone="Abdomen")
    for i in range(130):
        az, el = rng.uniform(0, 360), rng.uniform(-35, 85)
        p, n = ell_point(ac, ar, arot, az, el)
        ahair.horn(p - n * 0.02, n * 0.8 + V(0, -0.5, 0), rng.uniform(0.12, 0.22), 0.04, segments=3, steps=1)

    # Legs: up to a high knee, then down and out to thin tips. Leg1 is the front pair.
    for idx, (root_az, dir_az, reach) in enumerate(((32, 36, 1.08), (62, 70, 0.98), (98, 110, 0.96),
                                                    (132, 150, 1.06))):
        for sx in (-1, 1):
            name = f"Leg{idx + 1}{'L' if sx < 0 else 'R'}"
            ra = math.radians(root_az)
            root = bc + V(sx * math.sin(ra) * br[0] * 0.8, math.cos(ra) * br[1] * 0.8, -0.04)
            m.bone(name, root)
            da = math.radians(dir_az)
            d = V(sx * math.sin(da), math.cos(da), 0) * reach
            key = [root, root + d * 0.5 + V(0, 0, 0.45), root + d * 1.05 + V(0, 0, 0.88),
                   root + d * 1.5 + V(0, 0, 0.66), root + d * 1.98 + V(0, 0, 0.06),
                   root + d * 2.32 + V(0, 0, -0.62), V(root.x + d.x * 2.5, root.y + d.y * 2.5, 0.0)]
            path = smooth_path(key, 3)
            radii = interp_radii([0.13, 0.13, 0.11, 0.095, 0.08, 0.055, 0.012], len(path))
            leg = m.part(name, chit, bone=name)
            leg.tube(path, radii, segments=7)
            for j in range(3, len(path) - 4, 2):  # bristles along the leg
                t = (path[j + 1] - path[j - 1]).normalized()
                out = t.cross(V(0, 0, 1)).normalized() * (1 if j % 4 == 1 else -1) + V(0, 0, 0.6)
                leg.horn(path[j], (out + t * 0.8).normalized(), 0.16, 0.03, segments=3, steps=1)
            bands = m.part(name + "Bands", mark_c, bone=name)
            for j in (6, 12):
                t = (path[j + 1] - path[j - 1]).normalized()
                bands.cylinder(radii[j] + 0.025, radii[j] + 0.02, path[j] - t * 0.07, path[j] + t * 0.07, segments=8)
    return m


# ----------------------------------------------------------------------------------------------------------------------
# 6-7. Crabs (Crab rig): ShoreCrab and the KingCrab elite share one builder.


def finger(main, tip, base, d, length, radius, curve=(0, 0, 0), split=0.62, steps=8, segments=10):
    """A curved claw finger / spike as a tube, with the last part (from `split`) in a second Part (a coloured tip)."""
    base, d, curve = V(base), V(d).normalized(), V(curve)
    pts = [base + d * length * (i / steps) + curve * (i / steps) ** 2 for i in range(steps + 1)]
    radii = [radius * (1 - i / steps) ** 0.9 + 0.001 for i in range(steps + 1)]
    radii[-1] = 0.0
    k = max(1, min(steps - 1, round(split * steps)))
    main.tube(pts[: k + 1], radii[: k + 1], segments=segments)
    (tip or main).tube(pts[k:], radii[k:], segments=segments)


def barnacle(part, at, n, size):
    """A little volcano-shaped barnacle standing on a surface (normal n)."""
    a = V(at) - V(n) * 0.25 * size
    part.lathe([(0.0, 0.0), (1.0, 0.0), (0.98, 0.3), (0.75, 0.85), (0.45, 1.0), (0.38, 0.7), (0.0, 0.62)],
               a, a + V(n) * 0.95 * size, segments=8, scale=(size, size))


def coral(part, base, up, size, seed):
    """A branching coral growth with rounded tips."""
    rng = random.Random(seed)
    base, up = V(base), V(up).normalized()
    side = up.cross(V(0.3, 0.2, 1) if abs(up.z) < 0.9 else V(1, 0, 0)).normalized()
    side2 = up.cross(side).normalized()
    tips = []
    trunk_top = base + up * size * 0.35
    part.tube([base - up * 0.08 * size, base + up * size * 0.15, trunk_top], [0.17 * size, 0.15 * size, 0.13 * size],
              segments=8)
    for k in range(4):
        a = 2 * math.pi * k / 4 + rng.uniform(-0.4, 0.4)
        out = side * math.cos(a) + side2 * math.sin(a)
        mid = trunk_top + out * size * 0.25 + up * size * 0.12
        end = mid + out * size * 0.1 + up * size * rng.uniform(0.2, 0.38)
        part.tube([trunk_top - up * 0.05 * size, mid, end], [0.12 * size, 0.1 * size, 0.09 * size], segments=7)
        part.ball(0.11 * size, end, segments=8, rings=5)
        tips.append(end)
    return tips


def crab(name, s, look):
    king = look.get("king", False)
    m = G.Model(name, "Enemy", rig="Crab", hip=0.92 * s, meta=look.get("meta"))

    def S(x, y, z):
        return V(x, y, z) * s

    shell_c, belly_c = look["shell"], look["belly"]
    m.bone("Body", S(0, 0, 1.0))
    m.bone("Eyes", S(0, 0.72, 1.42))

    # Carapace: wide, flat underneath, broader at the front, domed on top.
    shell = m.part("Shell", shell_c, bone="Body", subdiv=1)
    sc, sr = S(0, 0, 1.22), (1.2 * s, 0.95 * s, 0.52 * s)
    verts = shell.ball(sr, sc, segments=18, rings=11)
    for v in verts:
        if v.co.z < sc.z - 0.06 * s:
            v.co.z = sc.z - 0.06 * s + (v.co.z - (sc.z - 0.06 * s)) * 0.45
        v.co.x *= 1 + 0.1 * (v.co.y / sr[1])
        v.co.z += 0.1 * s * math.exp(-(v.co.x ** 2 + v.co.y ** 2) / (0.5 * s * s))

    def shell_point(az, el):
        p, n = ell_surface(sc, sr, az, el)
        p.x *= 1 + 0.1 * (p.y / sr[1])
        if el > 0:
            p.z += 0.1 * s * math.exp(-(p.x ** 2 + p.y ** 2) / (0.5 * s * s))
        return p, n

    belly = m.part("Belly", belly_c, bone="Body")
    belly.ball((1.02 * s, 0.8 * s, 0.26 * s), S(0, -0.05, 1.0), segments=22, rings=9)
    belly.plate([(-0.32, 0), (0.32, 0), (0.18, -0.55), (0.0, -0.62), (-0.18, -0.55)], 0.06 * s,
                at=S(0, -0.1, 0.8), r=(90, 0, 0), bevel=0.02 * s)  # tucked abdomen flap
    mouth = m.part("Mouth", G.shade(belly_c, 0.78), bone="Body")
    for sx in (-1, 1):
        mouth.ball(S(0.1, 0.05, 0.15), S(sx * 0.1, 0.9, 1.05), r=(14, 0, sx * -8), segments=10, rings=6)

    # Rim: bumps on the ShoreCrab, saw teeth and spikes on the King.
    rim = m.part("Rim", G.shade(shell_c, 0.82), bone="Body")
    for k in range(-9, 10):
        az = k * 15.5
        p, n = shell_point(az, 2)
        if king and abs(az) < 80:
            rim.horn(p - n * 0.05 * s, n + V(0, 0.3, 0.25), 0.36 * s * (1.2 - abs(az) / 160), 0.1 * s,
                     segments=6, steps=3)
        else:
            rim.ball(0.1 * s * (1.1 if abs(az) < 80 else 0.9), p - n * 0.03 * s, segments=7, rings=4)
    spots = m.part("Spots", G.shade(shell_c, 0.72) if not king else G.shade(shell_c, 1.18), bone="Body")
    if king:
        # Raised armour plates.
        for az, el, a, b, roll in ((0, 62, 0.42, 0.24, 0), (-46, 40, 0.3, 0.2, 30), (46, 40, 0.3, 0.2, -30),
                                   (180, 52, 0.36, 0.22, 0), (-125, 34, 0.26, 0.2, -30), (125, 34, 0.26, 0.2, 30),
                                   (-88, 30, 0.24, 0.18, 0), (88, 30, 0.24, 0.18, 0)):
            p, n = shell_point(az, el)
            spots.ball((a * s, b * s, 0.07 * s), p - n * 0.02 * s, r=G.aim(n, roll), segments=12, rings=6)
    else:
        for az, el, rr in ((20, 55, 0.1), (-25, 50, 0.08), (150, 45, 0.11), (-140, 40, 0.09), (70, 30, 0.07),
                           (-75, 32, 0.08), (180, 65, 0.07), (100, 55, 0.06)):
            p, n = shell_point(az, el)
            spots.ball((rr * s, rr * s * 0.8, 0.03 * s), p - n * 0.012 * s, r=G.aim(n, az), segments=8, rings=4)

    # Eye stalks.
    stalks = m.part("EyeStalks", shell_c, bone="Eyes")
    eye_glow = look.get("eye_glow")
    eyeballs = m.part("EyeBalls", eye_glow or (24, 22, 30), "Neon" if eye_glow else "SmoothPlastic", bone="Eyes",
                      glow={"range": 6 * s, "brightness": 1} if eye_glow else None)
    shine = None if eye_glow else m.part("EyeShine", "Eye", bone="Eyes")
    for sx in (-1, 1):
        a, b = S(sx * 0.24, 0.72, 1.4), S(sx * 0.34, 0.86, 1.98)
        stalks.tube([a, (a + b) / 2 + S(sx * 0.02, 0, 0), b], [0.08 * s, 0.07 * s, 0.075 * s], segments=8)
        stalks.ball(0.09 * s, b - S(0, 0, 0.04), segments=8, rings=6)
        eyeballs.ball((0.14 * s, 0.14 * s, 0.16 * s), b + S(0, 0.02, 0.1), segments=12, rings=8)
        if shine:
            shine.ball(0.045 * s, b + S(sx * 0.04, 0.15, 0.18), segments=8, rings=6)
        if king:
            stalks.horn(b + S(sx * 0.06, -0.05, 0.12), (sx * 0.4, -0.5, 1), 0.3 * s, 0.05 * s, segments=6, steps=3)

    # Claws: arm to a big hand with a fixed finger; the pincer (moving finger) on top.
    for sx, side in ((-1, "Left"), (1, "Right")):
        cs = look["claw_scale"][0 if sx < 0 else 1]
        k = s * cs
        p0 = S(sx * 0.9, 0.5, 1.05)
        p1 = S(sx * (1.15 + 0.32 * cs), 0.82 + 0.12 * cs, 1.16)
        p2 = S(sx * (1.0 + 0.32 * cs), 1.25 + 0.12 * cs, 1.26)
        d = V(-sx * 0.5, 1, 0.1).normalized()
        upv = (V(0, 0, 1) - d * d.z).normalized()
        lat = d.cross(upv).normalized() * sx  # points away from the body's centre line
        m.bone(side + "Claw", p0)
        claw = m.part(side + "Claw", shell_c, bone=side + "Claw")
        arm = smooth_path([p0, p1, p2], 3)
        claw.tube(arm, interp_radii([0.14 * s, 0.16 * k, 0.15 * k], len(arm)), segments=10)
        claw.ball(0.165 * k, p1, segments=10, rings=6)
        # The hand (propodus): tall and flattened, bulging in the middle.
        hl = 0.82 * k
        ht = [0.0, 0.12, 0.35, 0.65, 0.9, 1.0]
        hr = [0.15, 0.25, 0.33, 0.34, 0.29, 0.2]
        claw.tube([p2 + d * hl * t for t in ht], [r * k for r in hr], segments=12,
                  profile=[(math.cos(2 * math.pi * j / 12) * 0.68, math.sin(2 * math.pi * j / 12)) for j in range(12)])
        end = p2 + d * hl
        tip_c, tip_m = look["tip"]
        tips = m.part(side + "ClawTip", tip_c, tip_m, bone=side + "Claw")
        fbase = end - upv * 0.1 * k - d * 0.05 * k
        finger(claw, tips, fbase, d + upv * 0.08 - lat * 0.08, 0.62 * k, 0.16 * k, curve=upv * 0.1 * k,
               segments=10)
        hinge = end + upv * 0.14 * k - d * 0.1 * k
        m.bone(side + "Pincer", hinge)
        pin = m.part(side + "Pincer", G.shade(shell_c, 1.08), bone=side + "Pincer")
        ptips = m.part(side + "PincerTip", tip_c, tip_m, bone=side + "Pincer")
        pin.ball(0.13 * k, hinge, segments=10, rings=6)
        finger(pin, ptips, hinge, d + upv * 0.12 - lat * 0.08, 0.72 * k, 0.14 * k, curve=-upv * 0.2 * k,
               segments=10)
        if king:
            # Spiky knuckles along the arm and the top of the hand, teeth inside the fixed finger.
            for t in (0.3, 0.6):
                q = arm[int(t * (len(arm) - 1))]
                claw.horn(q + S(0, 0, 0.12 * cs), (sx * 0.3, -0.3, 1), 0.22 * k, 0.06 * k, segments=5, steps=2)
            for j, t in enumerate((0.2, 0.42, 0.64, 0.84)):
                q = p2 + d * hl * t + upv * 0.3 * k
                claw.horn(q, (upv + lat * 0.5 - d * 0.3).normalized(), (0.26 - 0.03 * j) * k, 0.07 * k,
                          segments=5, steps=2)
            for j in range(3):
                q = fbase + d * (0.14 + 0.14 * j) * k + upv * 0.09 * k
                claw.horn(q, upv, 0.1 * k, 0.04 * k, segments=5, steps=2)
        if king and sx > 0:
            bar = m.part("ClawBarnacles", "Pearl", bone=side + "Claw")
            for t, th, sz in ((0.35, 20, 0.16), (0.6, -15, 0.13), (0.5, 40, 0.1), (0.75, 10, 0.11)):
                nrm = (lat * math.cos(math.radians(th)) + upv * math.sin(math.radians(th))).normalized()
                q = p2 + d * hl * t + (lat * math.cos(math.radians(th)) * 0.68
                                       + upv * math.sin(math.radians(th))) * 0.33 * k
                barnacle(bar, q, nrm, sz * s)

    # Six walking legs, pointed, with darker tips.
    for i, az in enumerate((62, 95, 128)):
        for sx in (-1, 1):
            nm = f"Leg{i + 1}{'L' if sx < 0 else 'R'}"
            root = S(sx * 0.9, 0.3 - 0.38 * i, 1.0)
            m.bone(nm, root)
            a = math.radians(az)
            d = V(sx * math.sin(a), math.cos(a), 0) * s
            key = [root, root + d * 0.5 + S(0, 0, 0.3), root + d * 0.95 + S(0, 0, 0.4), root + d * 1.25 + S(0, 0, -0.18),
                   root + d * 1.38 + S(0, 0, -0.62), V(root.x + d.x * 1.46, root.y + d.y * 1.46, 0.0)]
            path = smooth_path(key, 3)
            radii = interp_radii([0.11 * s, 0.14 * s, 0.12 * s, 0.11 * s, 0.075 * s, 0.0], len(path))
            prof = [(math.cos(2 * math.pi * k / 8) * 0.7, math.sin(2 * math.pi * k / 8)) for k in range(8)]
            leg = m.part(nm, shell_c, bone=nm)
            leg.tube(path[:13], radii[:13], profile=prof)
            for j in (3, 6, 9):  # joint knobs
                leg.ball(radii[j] * 1.12, path[j], segments=8, rings=5)
            tip = m.part(nm + "Tip", look["leg_tip"], bone=nm)
            tip.tube(path[12:], radii[12:], profile=prof)
            if king:
                for j in (2, 4, 7, 10):
                    t = (path[j + 1] - path[j - 1]).normalized()
                    leg.horn(path[j] + S(0, 0, radii[j] / s * 0.6), (t * 0.6 + V(0, 0, 1)).normalized(), 0.2 * s,
                             0.045 * s, segments=5, steps=2)

    if look.get("bubbles"):
        bub = m.part("Bubbles", (236, 248, 255), bone="Body", transparency=0.3)
        for x, y, z, r in ((0.05, 1.0, 1.08, 0.07), (-0.08, 1.06, 1.18, 0.05), (0.1, 1.04, 1.25, 0.04),
                           (-0.02, 1.1, 1.32, 0.06)):
            bub.ball(r * s, S(x, y, z), segments=8, rings=6)

    if king:
        # A crown-like ridge of spikes across the brow, barnacles, coral and trailing seaweed.
        crown = m.part("Crown", G.mix(shell_c, "Bone", 0.3), bone="Body")
        crown_tips = m.part("CrownTips", "Gold", "Metal", bone="Body")
        pts = []
        for k in range(9):
            p, n = shell_point(-52 + k * 13, 56)
            pts.append(p)
        crown.tube(pts, 0.11 * s, segments=8)
        for k, p in enumerate(pts):
            h = (0.62 if k % 2 == 0 else 0.4) - abs(k - 4) * 0.05
            lean = V(math.copysign(min(abs(k - 4), 3) * 0.12, k - 4) if k != 4 else 0, 0.15, 1)
            finger(crown, crown_tips, p - S(0, 0, 0.06), lean, h * s, (0.15 if k % 2 == 0 else 0.11) * s,
                   curve=S(0, -0.06, 0), split=0.55, steps=6, segments=7)
        gems = m.part("CrownGems", "Topaz", "Neon", bone="Body", glow={"range": 8, "brightness": 0.8})
        for k in (2, 4, 6):
            gems.gem(0.1 * s, pts[k] + S(0, 0.1, 0.03), r=G.aim((0, 1, 0.25)), facets=6)
        bar = m.part("Barnacles", "Pearl", bone="Body")
        stone = m.part("BarnaclesStone", "Stone", "Slate", bone="Body")
        rng = random.Random(5)
        for k in range(15):
            az, el = rng.uniform(95, 265), rng.uniform(10, 55)
            p, n = shell_point(az, el)
            barnacle(bar if k % 3 else stone, p, n, rng.uniform(0.09, 0.16) * s)
        red = m.part("CoralRed", "Ruby", bone="Body")
        gold = m.part("CoralGold", "Topaz", bone="Body")
        for k, (az, el, sz) in enumerate(((-148, 42, 0.75), (150, 38, 0.65), (-112, 22, 0.5), (182, 55, 0.55),
                                          (118, 20, 0.45))):
            p, n = shell_point(az, el)
            coral(red if k % 2 == 0 else gold, p - n * 0.05 * s, (n * 1.4 + V(0, 0, 1)).normalized(), sz * s, k + 2)
        weed = m.part("Seaweed", (74, 132, 66), bone="Body")
        flat = [(math.cos(2 * math.pi * j / 6), math.sin(2 * math.pi * j / 6) * 0.3) for j in range(6)]
        for az in (-172, -150, -128, 135, 160, -98, 102):
            pts = []
            for el in (32, 18, 4):
                p, n = shell_point(az, el)
                pts.append(p + n * 0.03 * s)
            p, n = shell_point(az, -4)
            for j in range(1, 4):
                pts.append(p + n * (0.08 + 0.05 * j) * s + S(0.05 * math.sin(j * 2.1 + az), 0, -0.2 * j))
            weed.tube(pts, [0.06 * s, 0.075 * s, 0.075 * s, 0.07 * s, 0.06 * s, 0.045 * s, 0.0], segments=6,
                      profile=flat)
    return m


def shore_crab():
    return crab("ShoreCrab", 1.0, {
        "shell": (226, 92, 52), "belly": (248, 206, 158), "claw_scale": (1.0, 1.0), "tip": ((60, 40, 40), "SmoothPlastic"),
        "leg_tip": (150, 56, 36), "bubbles": True,
    })


def king_crab():
    return crab("KingCrab", 2.2, {
        "shell": (132, 36, 74), "belly": (232, 190, 176), "claw_scale": (0.85, 1.35), "tip": ((240, 190, 80), "Metal"),
        "leg_tip": (60, 26, 44), "king": True, "eye_glow": (120, 240, 255),
    })


# ----------------------------------------------------------------------------------------------------------------------
# 8. TrainingDummy (Post): a straw-stuffed burlap dummy on a wooden post, with a painted target.


def curved_disc(part, surf, cx, cz, radius, front, back, n=20, rings=3, phase=0.0):
    """A thin disc (or n-gon) lying on a curved surface: surf(x, z) -> (point, normal). Good for painted marks
    and patches that follow the body instead of floating off it."""
    rads = [0.0] + [radius * k / rings for k in range(1, rings + 1)]
    out = []
    for rr, off in [(r_, front) for r_ in rads] + [(radius, back), (0.0, back)]:
        ring_pts = []
        for i in range(n):
            a = 2 * math.pi * i / n + phase
            p, nn = surf(cx + math.cos(a) * rr, cz + math.sin(a) * rr)
            ring_pts.append(p + nn * off)
        out.append(ring_pts)
    return part.loft(out)


def training_dummy():
    m = G.Model("TrainingDummy", "Enemy", rig="Post", hip=0.3)
    m.bone("Body", (0, 0, 0.3))
    burlap, burlap_dark, rope_c = (204, 170, 116), (150, 116, 78), (166, 132, 82)
    straw_c, thread = (236, 204, 112), (70, 48, 34)
    rng = random.Random(8)

    # Stand: crossed feet with braces, the post and the arm bar.
    base = m.part("Stand", "DarkWood", "Wood", sharp=35)
    base.box((2.5, 0.44, 0.32), (0, 0, 0.16), bevel=0.05)
    base.box((0.44, 2.5, 0.32), (0, 0, 0.16), bevel=0.05)
    for a in range(4):
        ang = math.radians(45 + 90 * a) - math.radians(45)
        foot = V(math.sin(ang) * 0.85, math.cos(ang) * 0.85, 0.3)
        top = V(math.sin(ang) * 0.2, math.cos(ang) * 0.2, 1.15)
        base.box((0.15, 0.15, (top - foot).length + 0.1), (foot + top) / 2, r=G.aim(top - foot, 45), bevel=0.03)
        base.box((0.22, 0.22, 0.06), (math.sin(ang) * 1.12, math.cos(ang) * 1.12, 0.34), r=(0, 0, -math.degrees(ang)),
                 bevel=0.02)
    wood = m.part("Post", "Wood", "Wood", sharp=35)
    post = wood.cylinder(0.2, 0.18, (0, 0, 0.2), (0, 0, 4.5), segments=10)
    wood.jitter(post, 0.012, seed=3)
    wood.box((3.3, 0.24, 0.24), (0, 0, 3.55), bevel=0.05)
    nails = m.part("Nails", "Iron", "Metal")
    for x in (-1.58, 1.58):
        nails.cylinder(0.05, 0.05, (x, 0.1, 3.55), (x, 0.14, 3.55), segments=8)
    for a in range(4):
        ang = math.radians(90 * a)
        nails.cylinder(0.04, 0.04, V(math.sin(ang) * 0.8, math.cos(ang) * 0.8, 0.32),
                       V(math.sin(ang) * 0.8, math.cos(ang) * 0.8, 0.35), segments=6)

    # Stuffed burlap body.
    tprof = [(0.0, 0.0), (0.5, 0.0), (0.66, 0.08), (0.76, 0.35), (0.8, 0.7), (0.77, 1.05), (0.82, 1.4),
             (0.8, 1.62), (0.66, 1.85), (0.42, 1.98), (0.2, 2.04), (0.0, 2.06)]
    z0, sy = 2.0, 0.72
    tz = [(r, t + z0) for r, t in tprof]
    sack = m.part("Sack", burlap, "Fabric", subdiv=1)
    v = sack.lathe(tprof, (0, 0, z0), segments=18, scale=(1, sy))
    sack.jitter([q for q in v if 2.1 < q.co.z < 3.95], 0.035, seed=4)

    def torso(x, z):
        r = prof_r(tz, z)
        y = sy * math.sqrt(max(r * r - x * x, 1e-4))
        dr = (prof_r(tz, z + 0.02) - prof_r(tz, z - 0.02)) / 0.04
        return V(x, y, z), V(x, y / (sy * sy), -r * dr).normalized()

    # Sleeves stuffed over the arm bar.
    for sx in (-1, 1):
        pts = [V(sx * x, 0, 3.55 + dz) for x, dz in ((0.45, 0.05), (0.75, 0.02), (1.05, 0.0), (1.3, -0.01),
                                                     (1.46, -0.02))]
        sv = sack.tube(pts, [0.3, 0.31, 0.29, 0.3, 0.27], segments=10)
        sack.jitter(sv, 0.025, seed=5 + sx)
    head = m.part("Head", burlap, "Fabric", subdiv=1)
    hc, hr = V(0, 0.02, 4.56), (0.52, 0.48, 0.55)
    hv = head.ball(hr, hc, segments=14, rings=9)
    head.jitter(hv, 0.025, seed=6)

    # Painted target on the chest.
    red = m.part("TargetRed", (214, 44, 44), "SmoothPlastic")
    white = m.part("TargetWhite", (244, 238, 226), "SmoothPlastic")
    tcx, tcz = 0.05, 3.05
    curved_disc(red, torso, tcx, tcz, 0.5, 0.045, -0.06, n=22)
    curved_disc(white, torso, tcx, tcz, 0.35, 0.06, 0.0, n=20)
    curved_disc(red, torso, tcx, tcz, 0.18, 0.075, 0.02, n=16)

    def torso_back(x, z):
        p, n = torso(x, z)
        return V(p.x, -p.y, p.z), V(n.x, -n.y, n.z)

    # A darned patch on the back, a stitched face.
    patch = m.part("Patch", burlap_dark, "Fabric")
    pcx, pcz, prad, ph = 0.2, 3.2, 0.32, math.pi / 4 + 0.15
    curved_disc(patch, torso_back, pcx, pcz, prad, 0.03, -0.05, n=4, rings=2, phase=ph)
    stitches = m.part("Stitches", thread, "Fabric")
    for k in range(4):
        a = ph + k * math.pi / 2
        c1 = V(pcx + math.cos(a) * prad, 0, pcz + math.sin(a) * prad)
        c2 = V(pcx + math.cos(a + math.pi / 2) * prad, 0, pcz + math.sin(a + math.pi / 2) * prad)
        for j in range(3):
            q = c1 + (c2 - c1) * ((j + 0.5) / 3)
            p, n = torso_back(q.x, q.z)
            stitches.box((0.03, 0.03, 0.15), p + n * 0.035,
                         r=G.aim(n) @ G.rot(0, 0, math.degrees(a) + 45) @ G.rot(0, 90, 0))
    for sx in (-1, 1):  # X eyes
        p, n = ell_surface(hc, hr, sx * 25, 4)
        for roll in (45, -45):
            stitches.box((0.27, 0.055, 0.05), p + n * 0.01, r=G.aim(n, roll), bevel=0.012, segments=1)
    mouth_pts = []
    for k in range(9):
        p, n = ell_surface(hc, hr, -26 + k * 6.5, -27 + 3 * math.sin(k * 1.3))
        mouth_pts.append(p + n * 0.005)
    stitches.tube(mouth_pts, 0.025, segments=6)
    for k in range(1, 8, 2):
        p, n = ell_surface(hc, hr, -26 + k * 6.5, -27)
        stitches.box((0.03, 0.15, 0.03), p + n * 0.01, r=G.aim(n))

    # Rope bindings: waist, neck, sleeves.
    rope = m.part("Rope", rope_c, "Fabric")
    for z, rr, mr in ((2.45, 0.79, 0.06), (4.02, 0.3, 0.075)):
        rv = rope.torus(rr, mr, (0, 0, z), segments=24, sides=5)
        rope.transform(rv, G.Matrix.Translation(V(0, 0, z)) @ G.Matrix.Diagonal((1, sy if rr > 0.5 else 1, 1, 1))
                       @ G.Matrix.Translation(V(0, 0, -z)))
    rope.tube([(0.35, 0.5, 2.43), (0.42, 0.62, 2.3), (0.4, 0.66, 2.05)], [0.05, 0.05, 0.035], segments=6)  # knot end
    rope.ball(0.09, (0.33, 0.52, 2.45), segments=8, rings=6)
    for sx in (-1, 1):
        for x in (0.62, 1.3):
            rope.torus(0.3 if x < 1 else 0.29, 0.055, (sx * x, 0, 3.55), r=(0, 90, 0), segments=14, sides=5)

    # Straw poking out of every opening.
    straw = m.part("Straw", straw_c, "SmoothPlastic")

    def tuft(base, d, count, spread, length, seed):
        r2 = random.Random(seed)
        d = V(d).normalized()
        for _ in range(count):
            off = V(r2.uniform(-1, 1), r2.uniform(-1, 1), r2.uniform(-1, 1)) * spread
            dd = (d + V(r2.uniform(-0.5, 0.5), r2.uniform(-0.5, 0.5), r2.uniform(-0.5, 0.5))).normalized()
            straw.horn(V(base) + off, dd, length * r2.uniform(0.6, 1.1), 0.03, segments=3, steps=1)

    for k in range(12):  # under the skirt
        a = 2 * math.pi * k / 12
        tuft((math.cos(a) * 0.5, math.sin(a) * 0.36, 2.06), (math.cos(a), math.sin(a), -1.2), 2, 0.05, 0.45, k)
    for sx in (-1, 1):
        tuft((sx * 1.5, 0, 3.55), (sx, 0, 0), 14, 0.12, 0.42, 20 + sx)
    tuft((0, 0, 4.1), (0, 0, 1), 10, 0.18, 0.3, 30)
    tuft((0.5, 0.35, 3.6), (1, 0.6, 0.6), 4, 0.03, 0.3, 32)
    for sx in (-1, 1):  # straw hair poking out under the bucket
        tuft((sx * 0.44, -0.12, 4.72), (sx, -0.4, -0.2), 6, 0.06, 0.32, 33 + sx)

    # A dented bucket for a helmet and an arrow from the last trainee.
    bucket = m.part("Bucket", "DarkSteel", "Metal", sharp=50)
    bb = hc + V(0.02, -0.02, 0.13)
    tilt = G.Matrix.Translation(bb) @ G.rot(14, 11, 0) @ G.Matrix.Translation(-bb)
    bv = bucket.lathe([(0.45, 0.0), (0.54, 0.0), (0.54, 0.06), (0.49, 0.08), (0.43, 0.55), (0.45, 0.58),
                       (0.43, 0.62), (0.0, 0.62)], bb, segments=18)
    for q in bv:  # dent
        d = (q.co - (bb + V(-0.45, 0.25, 0.32))).length
        if d < 0.3:
            q.co += V(0.12, -0.06, 0) * (1 - d / 0.3)
    bucket.transform(bv, tilt)
    lugs = m.part("BucketBand", "Iron", "Metal")
    for sx in (-1, 1):
        lugs.ball((0.06, 0.1, 0.1), tilt @ (bb + V(sx * 0.48, 0, 0.3)), segments=8, rings=6)
    lugs.transform(lugs.torus(0.465, 0.03, bb + V(0, 0, 0.35), segments=18, sides=4), tilt)
    arrow = m.part("Arrow", "LightWood", "Wood")
    a0, ad = V(-0.32, 0.32, 2.78), V(-0.55, 0.75, 0.35).normalized()
    arrow.cylinder(0.035, 0.035, a0, a0 + ad * 1.15, segments=6)
    fletch = m.part("Fletching", (236, 236, 236), "Fabric")
    for k in range(3):
        fletch.plate([(0.0, 0.0), (0.09, 0.05), (0.1, 0.32), (0.0, 0.36)], 0.012, at=a0 + ad * 0.8,
                     r=G.aim(ad, 120 * k))
    return m


# ----------------------------------------------------------------------------------------------------------------------
# 9. EarthGolem (Biped) and its elemental recolours: a hulking pile of faceted boulders round a glowing core.


def crystal(part, base, direction, length, radius):
    """A hexagonal crystal with a pointed tip."""
    base, d = V(base), V(direction).normalized()
    return part.lathe([(0.0, 0.0), (radius * 0.8, 0.0), (radius, 0.12), (radius, 0.72), (0.0, 1.0)],
                      base - d * 0.1, base + d * length, segments=6)


def golem_rock(part, radius, at, seed, amount=0.08, subdivisions=2, r=None, floor=None, cuts=6, depth=0.16):
    """A chiselled boulder: a jittered icosphere with a few flat planes cut into it (reads as carved stone with
    flat shading). radius may be (x, y, z)."""
    if isinstance(radius, (int, float)):
        radius = (radius, radius, radius)
    at = V(at)
    verts = ico(part, radius, at, r=r, subdivisions=subdivisions)
    rng = random.Random(seed)
    for v in verts:
        v.co += V(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)) * min(radius) * amount
    for _ in range(cuts):
        d = V(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 1)).normalized()
        plane = 1 - depth * rng.uniform(0.5, 1.0)
        for v in verts:
            u = V((v.co.x - at.x) / radius[0], (v.co.y - at.y) / radius[1], (v.co.z - at.z) / radius[2])
            over = u.dot(d) - plane
            if over > 0:
                u -= d * over
                v.co = V(at.x + u.x * radius[0], at.y + u.y * radius[1], at.z + u.z * radius[2])
    if floor is not None:
        for v in verts:
            if v.co.z < floor + 0.06:
                v.co.z = floor
    return verts


def moss_patch(part, at, radius, seed, height=0.2):
    """A lumpy cushion of moss sitting on a rock."""
    verts = ico(part, (radius[0], radius[1], height), at, subdivisions=2)
    part.jitter(verts, height * 0.35, seed=seed)
    return verts


def earth_golem():
    m = G.Model("EarthGolem", "Enemy", rig="Biped", hip=2.55)
    light, dark, moss_c, glow_c = (150, 138, 122), (100, 92, 84), (98, 146, 66), (255, 168, 48)
    m.bone("Hips", (0, 0, 2.7))
    m.bone("Torso", (0, 0.05, 3.2))
    m.bone("Head", (0, 0.65, 5.95))
    m.bone("Jaw", (0, 0.9, 5.88))
    for sx, side in ((-1, "Left"), (1, "Right")):
        m.bone(side + "Arm", (sx * 2.1, 0.05, 5.95))
        m.bone(side + "Forearm", (sx * 2.62, 0.3, 4.05))
        m.bone(side + "Leg", (sx * 0.95, 0, 2.5))
        m.bone(side + "Shin", (sx * 1.1, 0.12, 1.4))

    pelvis = m.part("Pelvis", light, "Slate", bone="Hips", smooth=False)
    golem_rock(pelvis, (1.2, 0.85, 0.6), (0, -0.05, 2.6), 1)
    golem_rock(pelvis, (0.62, 0.45, 0.42), (0, 0.6, 2.45), 2, cuts=4)

    # Torso: segmented dark abdomen stones, a huge chest slab, pecs, shoulder humps and a back ridge.
    belly = m.part("Abdomen", dark, "Rock", bone="Torso", smooth=False)
    golem_rock(belly, (0.88, 0.72, 0.42), (0, 0.12, 3.22), 3)
    golem_rock(belly, (0.62, 0.52, 0.36), (-0.38, 0.52, 3.62), 4)
    golem_rock(belly, (0.6, 0.5, 0.36), (0.4, 0.5, 3.6), 5)
    chest = m.part("Chest", light, "Slate", bone="Torso", smooth=False)
    golem_rock(chest, (1.75, 1.15, 1.25), (0, 0.1, 4.8), 6, subdivisions=3, amount=0.03, cuts=9, depth=0.12)
    for sx in (-1, 1):
        golem_rock(chest, (0.86, 0.6, 0.72), (sx * 0.8, 0.68, 5.12), 7 + sx)
        golem_rock(chest, (0.96, 0.9, 0.8), (sx * 1.12, -0.15, 5.92), 9 + sx)
        golem_rock(chest, (0.66, 0.6, 0.55), (sx * 1.12, 0.28, 3.95), 11 + sx)
    golem_rock(chest, (1.28, 0.82, 1.05), (0, -0.78, 5.45), 14)

    # Glowing core set in a socket of dark stones.
    core = m.part("Core", glow_c, "Neon", bone="Torso", glow={"range": 14, "brightness": 2})
    cp = V(0, 1.22, 4.7)
    core.gem(0.44, cp, r=G.aim((0, 1, 0)), facets=6, height=0.95)
    for k in range(8):
        a = 2 * math.pi * k / 8 + 0.2
        golem_rock(belly, (0.22, 0.2, 0.22), cp + V(math.cos(a) * 0.56, -0.04, math.sin(a) * 0.52), 20 + k,
                   subdivisions=1, amount=0.12, cuts=0)

    crystals = m.part("Crystals", glow_c, "Neon", bone="Torso")
    clusters = [((0, -1.32, 5.75), (0, -0.55, 1), 6, 2.1), ((-1.6, -0.5, 6.45), (-0.65, -0.3, 1), 5, 1.5),
                ((1.62, -0.45, 6.42), (0.55, -0.35, 1), 4, 1.2), ((0.68, -1.22, 6.1), (0.35, -0.6, 1), 3, 1.0)]
    for k, (base, d, count, size) in enumerate(clusters):
        r2 = random.Random(40 + k)
        d = V(d).normalized()
        for j in range(count):
            dd = (d + V(r2.uniform(-0.45, 0.45), r2.uniform(-0.45, 0.45), r2.uniform(-0.1, 0.2))).normalized()
            ln = size * (1.0 if j == 0 else r2.uniform(0.45, 0.8))
            crystal(crystals, V(base) + V(r2.uniform(-0.18, 0.18), r2.uniform(-0.18, 0.18), 0), dd, ln,
                    0.18 * size if j == 0 else 0.13 * size)
    moss = m.part("Moss", moss_c, "Grass", bone="Torso")
    for k, (pos, rad, h) in enumerate((((-1.12, -0.1, 6.62), (0.62, 0.55), 0.2), ((1.1, -0.25, 6.64), (0.55, 0.6), 0.2),
                                       ((0, -0.78, 6.42), (0.75, 0.45), 0.2), ((-0.75, 0.62, 5.78), (0.45, 0.35), 0.15),
                                       ((0.95, 0.75, 5.7), (0.3, 0.25), 0.12))):
        moss_patch(moss, pos, rad, 60 + k, height=h)

    # Small head sunk between the shoulders, heavy brow, glowing eyes, a jaw.
    head = m.part("Head", light, "Slate", bone="Head", smooth=False)
    golem_rock(head, (0.56, 0.52, 0.5), (0, 1.02, 6.02), 30)
    golem_rock(head, (0.7, 0.32, 0.22), (0, 1.34, 6.32), 31, cuts=3)
    eyes = m.part("Eyes", glow_c, "Neon", bone="Head", glow={"range": 6, "brightness": 1})
    for sx in (-1, 1):
        eyes.ball((0.17, 0.08, 0.08), (sx * 0.23, 1.5, 6.12), r=(0, -sx * 14, 0), segments=8, rings=5)
    head_moss = m.part("HeadMoss", moss_c, "Grass", bone="Head")
    moss_patch(head_moss, (0.05, 0.95, 6.48), (0.42, 0.36), 32, height=0.14)
    jaw = m.part("Jaw", dark, "Rock", bone="Jaw", smooth=False)
    golem_rock(jaw, (0.48, 0.42, 0.25), (0, 1.16, 5.7), 33, cuts=4)

    # Arms: boulder shoulders, dark stone limbs, enormous fists.
    for sx, side in ((-1, "Left"), (1, "Right")):
        sh = m.part(side + "Shoulder", light, "Slate", bone=side + "Arm", smooth=False)
        golem_rock(sh, (1.12, 1.05, 1.0), (sx * 2.32, 0.0, 6.2), 70 + sx, subdivisions=3, amount=0.03, cuts=8)
        golem_rock(sh, (0.55, 0.5, 0.45), (sx * 2.9, 0.62, 5.62), 72 + sx)
        upper = m.part(side + "UpperArm", dark, "Rock", bone=side + "Arm", smooth=False)
        golem_rock(upper, (0.62, 0.62, 0.95), (sx * 2.5, 0.15, 4.95), 74 + sx)
        golem_rock(sh, (0.48, 0.45, 0.42), (sx * 2.66, -0.22, 4.15), 73 + sx, cuts=4)  # elbow cap
        smoss = m.part(side + "ShoulderMoss", moss_c, "Grass", bone=side + "Arm")
        moss_patch(smoss, (sx * 2.28, -0.08, 7.12), (0.72, 0.62), 76 + sx, height=0.22)
        for k, ang in enumerate((-30, 20, 65)):  # moss trailing down the boulder
            a = math.radians(ang)
            out = V(sx * math.cos(a), math.sin(a), 0)
            c0 = V(sx * 2.32, 0.0, 6.2)
            pts = [c0 + out * 0.7 + V(0, 0, 0.8), c0 + out * 0.95 + V(0, 0, 0.45), c0 + out * 1.02 + V(0, 0, 0.0),
                   c0 + out * 0.98 + V(0, 0, -0.38 - 0.12 * k)]
            smoss.tube(pts, [0.15, 0.13, 0.1, 0.0], segments=6,
                       profile=[(math.cos(2 * math.pi * j / 6), math.sin(2 * math.pi * j / 6) * 0.5) for j in range(6)])
        fore = m.part(side + "Forearm", dark, "Rock", bone=side + "Forearm", smooth=False)
        golem_rock(fore, (0.8, 0.82, 1.0), (sx * 2.72, 0.48, 3.25), 78 + sx, r=(12, sx * -6, 0))
        fist = m.part(side + "Fist", light, "Slate", bone=side + "Forearm", smooth=False)
        fc = V(sx * 2.88, 0.75, 1.75)
        golem_rock(fist, (1.05, 1.05, 0.95), fc, 80 + sx, subdivisions=3, amount=0.03, cuts=8)
        for k in range(4):
            golem_rock(fist, 0.33, fc + V((k - 1.5) * 0.4, 0.88, -0.2 + 0.06 * (k % 2)), 82 + k + sx * 10, cuts=3)
        golem_rock(fist, 0.36, fc + V(-sx * 0.92, 0.45, 0.28), 90 + sx, cuts=3)  # thumb

    # Legs: short and thick, flat-footed.
    for sx, side in ((-1, "Left"), (1, "Right")):
        thigh = m.part(side + "Thigh", dark, "Rock", bone=side + "Leg", smooth=False)
        golem_rock(thigh, (0.66, 0.66, 0.72), (sx * 1.0, 0.0, 2.0), 100 + sx)
        shin = m.part(side + "Shin", light, "Slate", bone=side + "Shin", smooth=False)
        golem_rock(shin, (0.68, 0.68, 0.68), (sx * 1.12, 0.12, 1.05), 102 + sx)
        foot = m.part(side + "Foot", dark, "Rock", bone=side + "Shin", smooth=False)
        golem_rock(foot, (0.76, 0.92, 0.42), (sx * 1.15, 0.35, 0.3), 104 + sx, floor=0.0, cuts=3)
        for k in range(3):
            golem_rock(foot, 0.27, (sx * 1.15 + (k - 1) * 0.4, 1.18, 0.2), 106 + k + sx * 10, floor=0.0, cuts=2)

    rocks_light = ["Pelvis", "Chest", "Head", "LeftShoulder", "RightShoulder", "LeftFist", "RightFist", "LeftShin",
                   "RightShin"]
    rocks_dark = ["Abdomen", "Jaw", "LeftUpperArm", "RightUpperArm", "LeftForearm", "RightForearm", "LeftThigh",
                  "RightThigh", "LeftFoot", "RightFoot"]
    mosses = ["Moss", "HeadMoss", "LeftShoulderMoss", "RightShoulderMoss"]
    glows = ["Core", "Eyes", "Crystals"]

    def variant(name, li, da, mo, gl):
        colors = {p: li for p in rocks_light}
        colors.update({p: da for p in rocks_dark})
        colors.update({p: mo for p in mosses})
        colors.update({p: gl for p in glows})
        m.recolor(name, colors)

    variant("FireGolem", (60, 52, 54), (36, 31, 34), (150, 50, 22), (255, 106, 28))
    variant("FrostGolem", (150, 170, 192), (104, 122, 146), (236, 246, 255), (140, 224, 255))
    variant("StormGolem", (76, 82, 98), (50, 54, 68), (78, 112, 118), (255, 236, 90))
    return m


# ----------------------------------------------------------------------------------------------------------------------
# 10-11. Spirits (Floater): the gentle LightSpirit and the hostile ShadowSpirit.


def shell(part, stations, n=16, cap_top=True, cap_bottom=True, ripple=0.0, folds=False):
    """Lofts horizontal rings, stations [(cx, cy, z, rx, ry), ...] from top to bottom (rx = 0 makes a point).
    ripple adds flowing folds that grow towards the bottom; folds=True makes them sharp and ragged instead."""
    rings = []
    last = max(len(stations) - 1, 1)
    for i, (cx, cy, z, rx, ry) in enumerate(stations):
        pts = []
        for k in range(n):
            th = 2 * math.pi * k / n
            w = (1.0 if (k + i // 2) % 2 else -0.75) if folds else math.sin(5 * th + i * 0.9)
            f = 1 + ripple * w * (i / last)
            pts.append(V(cx + math.cos(th) * rx * f, cy + math.sin(th) * ry * f, z))
        rings.append(pts)
    return part.loft(rings, cap_start=cap_top, cap_end=cap_bottom)


def ribbon(part, pts, width, thick=0.35, segments=8):
    """A flat, tapering streamer along pts (pointed at the end)."""
    radii = [width * (1 - i / (len(pts) - 1)) ** 0.7 for i in range(len(pts))]
    radii[-1] = 0.0
    prof = [(math.cos(2 * math.pi * j / segments), math.sin(2 * math.pi * j / segments) * thick)
            for j in range(segments)]
    return part.tube(pts, radii, profile=prof)


# Upper body (neck to waist) and lower body (waist to the tail tip) share the waist ring, so the two translucent
# meshes meet without overlapping.
LIGHT_UPPER = [(0, 0.0, 3.3, 0.0, 0.0), (0, 0.0, 3.27, 0.15, 0.13), (0, 0.0, 3.19, 0.3, 0.24),
               (0, 0.0, 3.05, 0.48, 0.33), (0, 0.0, 2.88, 0.55, 0.37), (0, 0.02, 2.64, 0.5, 0.37),
               (0, 0.02, 2.36, 0.41, 0.32), (0, 0.0, 2.06, 0.35, 0.28)]
LIGHT_TAIL = [(0, 0.0, 2.06, 0.35, 0.28), (0, -0.04, 1.8, 0.48, 0.4), (0.02, -0.12, 1.5, 0.52, 0.42),
              (0.06, -0.26, 1.2, 0.44, 0.36), (0.11, -0.42, 0.95, 0.32, 0.27), (0.13, -0.6, 0.74, 0.2, 0.17),
              (0.08, -0.8, 0.58, 0.11, 0.09), (-0.05, -0.98, 0.5, 0.05, 0.04), (-0.2, -1.12, 0.5, 0.0, 0.0)]
SHADOW_UPPER = [(0, 0.02, 3.28, 0.0, 0.0), (0, 0.02, 3.25, 0.17, 0.15), (0, 0.0, 3.16, 0.38, 0.28),
                (0, -0.02, 3.0, 0.62, 0.39), (0, -0.02, 2.82, 0.7, 0.43), (0, 0.0, 2.58, 0.58, 0.4),
                (0, 0.0, 2.32, 0.45, 0.34), (0, 0.0, 2.06, 0.36, 0.29)]
SHADOW_TAIL = [(0, 0.0, 2.06, 0.36, 0.29), (0, -0.04, 1.8, 0.52, 0.43), (0.02, -0.1, 1.52, 0.58, 0.47),
               (0.05, -0.2, 1.24, 0.52, 0.42), (0.08, -0.34, 0.98, 0.4, 0.33), (0.08, -0.5, 0.76, 0.26, 0.22),
               (0.02, -0.66, 0.58, 0.13, 0.11), (-0.08, -0.8, 0.48, 0.0, 0.0)]


def spirit_arm(m, sx, side, color, material, alpha, shoulder, elbow, hand):
    """Floating upper arm and forearm, each a single smooth surface; the forearm swells into a hand."""
    arm = m.part(side + "Arm", color, material, bone=side + "Arm", transparency=alpha)
    arm.lathe([(0.0, 0.0), (0.1, 0.06), (0.15, 0.25), (0.13, 0.7), (0.09, 0.93), (0.0, 1.0)], shoulder, elbow,
              segments=12)
    fore = m.part(side + "Forearm", color, material, bone=side + "Forearm", transparency=alpha)
    fore.lathe([(0.0, 0.0), (0.08, 0.05), (0.11, 0.28), (0.085, 0.6), (0.13, 0.76), (0.145, 0.87), (0.08, 0.97),
                (0.0, 1.0)], elbow - (hand - elbow).normalized() * 0.04, hand, segments=12)
    return arm, fore


def light_spirit():
    m = G.Model("LightSpirit", "Enemy", rig="Floater", hip=1.5)
    body_c, glow_c, mask_c, line_c = (255, 238, 196), (255, 240, 170), (252, 248, 238), (255, 206, 110)
    ribbon_c = (255, 222, 150)
    m.bone("Body", (0, 0, 2.4))
    m.bone("Head", (0, 0.02, 3.22))
    m.bone("Tail", (0, 0, 2.0))
    for sx, side in ((-1, "Left"), (1, "Right")):
        m.bone(side + "Arm", (sx * 0.74, 0.0, 2.96))
        m.bone(side + "Forearm", (sx * 0.93, 0.1, 2.42))

    body = m.part("Body", body_c, "Glass", bone="Body", subdiv=1, transparency=0.45)
    shell(body, LIGHT_UPPER, cap_bottom=False)
    tail = m.part("Tail", body_c, "Glass", bone="Tail", subdiv=1, transparency=0.45)
    shell(tail, LIGHT_TAIL, cap_top=False, ripple=0.12)

    core = m.part("Core", glow_c, "Neon", bone="Body", glow={"range": 12, "brightness": 2})
    core.ball(0.24, (0, 0.04, 2.62), segments=16, rings=10)
    halo_glow = m.part("CoreGlow", glow_c, "Neon", bone="Body", transparency=0.65)
    halo_glow.ball(0.34, (0, 0.04, 2.62), segments=16, rings=10)
    motes = m.part("Motes", glow_c, "Neon", bone="Body")
    for x, y, z, r in ((0.95, 0.3, 3.35, 0.07), (-1.1, -0.2, 3.15, 0.06), (0.8, -0.5, 1.5, 0.08),
                       (-0.75, 0.4, 1.25, 0.05), (0.35, 0.6, 0.95, 0.05), (-0.45, -0.75, 2.3, 0.06)):
        motes.ball(r, (x, y, z), segments=8, rings=6)
        star(motes, V(x, y, z), r * 2.6, (0.3, 1, 0.2), thick=0.015)
    # A long stole of light draped over the shoulders, trailing behind.
    rib = m.part("Ribbons", ribbon_c, "Glass", bone="Body", transparency=0.25)
    for sx in (-1, 1):
        ribbon(rib, [V(sx * 0.28, -0.18, 3.18), V(sx * 0.52, -0.34, 3.02), V(sx * 0.68, -0.52, 2.62),
                     V(sx * 0.76, -0.72, 2.12), V(sx * 0.72, -0.92, 1.62), V(sx * 0.58, -1.1, 1.2),
                     V(sx * 0.4, -1.25, 0.9)], 0.15, thick=0.3)

    # Head: translucent, with a serene porcelain mask, hair flowing back like light, and a halo.
    head = m.part("Head", body_c, "Glass", bone="Head", transparency=0.45)
    hc = V(0, 0.03, 3.6)
    head.ball((0.36, 0.34, 0.4), hc, segments=16, rings=12)
    hair = m.part("Hair", ribbon_c, "Glass", bone="Head", transparency=0.3)
    for sx, drop in ((-0.2, 0.0), (0.0, 0.1), (0.2, 0.05)):
        ribbon(hair, [hc + V(sx * 0.6, -0.1, 0.33), hc + V(sx * 1.1, -0.45, 0.3), hc + V(sx * 1.5, -0.75, 0.08 - drop),
                      hc + V(sx * 1.6, -0.95, -0.25 - drop), hc + V(sx * 1.3, -1.05, -0.55 - drop)], 0.16, thick=0.55)
    mask = m.part("Mask", mask_c, bone="Head")
    mc = V(0, 0.3, 3.57)
    mv = mask.ball((0.27, 0.34, 0.1), mc, r=G.aim((0, 1, 0)), segments=16, rings=10)
    mask.bend(mv, lambda co: V(0, -0.5 * co.x * co.x, 0))

    def mask_front(x, z):
        u = 1 - (x / 0.27) ** 2 - ((z - mc.z) / 0.34) ** 2
        return V(x, mc.y + 0.1 * math.sqrt(max(u, 0.0)) - 0.5 * x * x, z)

    lines = m.part("Eyes", line_c, "Neon", bone="Head")
    for sx in (-1, 1):
        pts = []
        for k in range(7):
            u = k / 6
            pts.append(mask_front(sx * lerp(0.05, 0.19, u), 3.62 - 0.035 * math.sin(math.pi * u) + 0.01 * u)
                       + V(0, 0.004, 0))
        lines.tube(pts, [0.012, 0.018, 0.02, 0.02, 0.02, 0.018, 0.012], segments=6)
        lines.horn(mask_front(sx * 0.2, 3.625), (sx * 1, 0.3, 0.35), 0.06, 0.015, segments=4, steps=2)
    lines.gem(0.045, mask_front(0, 3.79) + V(0, 0.015, 0), r=G.aim((0, 1, 0)), facets=4, height=1.6)
    mouth = mask_front(0, 3.4)
    lines.tube([mouth + V(-0.035, 0.004, 0.003), mouth + V(0, 0.006, -0.004), mouth + V(0.035, 0.004, 0.003)],
               0.01, segments=5)
    halo = m.part("Halo", (255, 220, 120), "Neon", bone="Head", glow={"range": 8, "brightness": 1})
    hr = G.rot(-24, 0, 0)
    halo_c = hc + V(0, -0.2, 0.58)
    halo.torus(0.42, 0.04, halo_c, r=hr, segments=28, sides=6)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        p = halo_c + hr.to_3x3() @ V(math.cos(a) * 0.42, math.sin(a) * 0.42, 0)
        halo.gem(0.06, p, r=hr @ G.rot(0, 0, math.degrees(a)) @ G.rot(0, 90, 0), facets=4, height=1.8)

    # Floating arm wisps that end in soft glowing hands, with streamers trailing off them.
    for sx, side in ((-1, "Left"), (1, "Right")):
        hand = V(sx * 1.02, 0.4, 1.8)
        arm, fore = spirit_arm(m, sx, side, body_c, "Glass", 0.45, V(sx * 0.76, 0.0, 2.99), V(sx * 0.93, 0.1, 2.42),
                               hand)
        ribbon(fore, [V(sx * 0.98, 0.18, 2.26), V(sx * 1.12, -0.12, 2.08), V(sx * 1.2, -0.4, 1.75),
                      V(sx * 1.14, -0.6, 1.38)], 0.08)
        glow = m.part(side + "HandGlow", glow_c, "Neon", bone=side + "Forearm")
        glow.ball(0.075, hand - (hand - V(sx * 0.93, 0.1, 2.42)).normalized() * 0.14 + V(0, 0.06, 0), segments=10,
                  rings=6)

    pale = (196, 250, 226)
    m.recolor("WindSpirit", {
        "Body": pale, "Tail": pale, "Head": pale, "LeftArm": pale, "RightArm": pale, "LeftForearm": pale,
        "RightForearm": pale, "Ribbons": (150, 236, 206), "Hair": (150, 236, 206), "Core": (140, 255, 214),
        "CoreGlow": (140, 255, 214), "Motes": (170, 255, 226), "LeftHandGlow": (140, 255, 214),
        "RightHandGlow": (140, 255, 214), "Halo": (190, 255, 236), "Eyes": (60, 210, 190), "Mask": (238, 255, 250),
    })
    return m


def shadow_spirit():
    m = G.Model("ShadowSpirit", "Enemy", rig="Floater", hip=1.5)
    body_c, hood_c, face_c, horn_c, glow_c = (74, 38, 108), (40, 26, 58), (10, 6, 16), (52, 42, 68), (226, 84, 255)
    m.bone("Body", (0, 0, 2.4))
    m.bone("Head", (0, 0.04, 3.22))
    m.bone("Tail", (0, 0, 2.0))
    m.bone("Cape", (0, -0.36, 3.12))
    for sx, side in ((-1, "Left"), (1, "Right")):
        m.bone(side + "Arm", (sx * 0.8, 0.0, 2.98))
        m.bone(side + "Forearm", (sx * 1.03, 0.12, 2.4))

    # Hunched, broad-shouldered body; a torn, ragged tail with strips peeling off it.
    body = m.part("Body", body_c, "Glass", bone="Body", subdiv=1, transparency=0.3)
    shell(body, SHADOW_UPPER, cap_bottom=False)
    tail = m.part("Tail", body_c, "Glass", bone="Tail", subdiv=1, transparency=0.3)
    shell(tail, SHADOW_TAIL, cap_top=False, ripple=0.24, folds=True)
    tatters = m.part("Tatters", G.shade(body_c, 0.8), "Glass", bone="Tail", transparency=0.3)
    rng = random.Random(17)
    for k in range(8):
        a = 2 * math.pi * k / 8 + 0.25
        base = V(math.cos(a) * 0.48, math.sin(a) * 0.38 - 0.12, 1.6 - 0.12 * (k % 3))
        out = V(math.cos(a), math.sin(a) * 0.8, 0)
        ln = rng.uniform(0.8, 1.3)
        sway = rng.uniform(-0.15, 0.15)
        ribbon(tatters, [base, base + out * 0.25 + V(0, -0.12, -0.32 * ln), base + out * 0.36 + V(sway, -0.3, -0.68 * ln),
                         base + out * 0.34 + V(sway * 1.6, -0.48, -0.98 * ln), base + out * 0.28 + V(sway * 2, -0.62, -1.18 * ln)],
               0.21, thick=0.25, segments=6)
    spikes = m.part("Spikes", horn_c, bone="Body")
    for sx in (-1, 1):
        for k, (dx, dz, ln) in enumerate(((0.5, 0.8, 0.6), (0.7, 0.45, 0.45), (0.25, 1.0, 0.4))):
            spikes.horn(V(sx * (0.44 + 0.1 * k), -0.12 - 0.05 * k, 2.98 - 0.06 * k), (sx * dx, -0.45, dz), ln, 0.1,
                        curve=(sx * 0.06, -0.1, 0.05), segments=6, steps=4)
    core = m.part("Core", glow_c, "Neon", bone="Body", glow={"range": 10, "brightness": 1.5})
    core.gem(0.2, (0, 0.06, 2.62), r=G.aim((0, 1, 0)), facets=6, height=1.4)
    core.ball(0.13, (0, 0.06, 2.62), segments=10, rings=6)

    # Aura shards circling the body.
    aura = m.part("Aura", glow_c, "Neon", bone="Body")
    for k in range(10):
        a = 2 * math.pi * k / 10 + 0.2
        z = 0.9 + 2.5 * ((k * 3) % 10) / 10
        rr = 1.2 + 0.22 * math.sin(k * 1.7)
        p = V(math.cos(a) * rr, math.sin(a) * rr * 0.85 - 0.1, z)
        d = (V(math.cos(a), math.sin(a), 0) * 0.6 + V(0, 0, 1)).normalized()
        aura.gem(0.07 + 0.025 * (k % 3), p, r=G.aim(d, k * 40), facets=4, height=3.2 + (k % 2))

    # Head: a peaked hood round a black void, slit eyes, a jagged grin and big jagged horns.
    hc = V(0, 0.0, 3.6)
    hood = m.part("Hood", hood_c, bone="Head", sharp=55)
    hv = hood.ball((0.46, 0.44, 0.48), hc, segments=18, rings=12)
    for v in hv:
        if v.co.y > hc.y + 0.2:
            v.co.y = hc.y + 0.2 + (v.co.y - hc.y - 0.2) * 0.15  # open front
        top = v.co.z - (hc.z + 0.2)
        if top > 0 and v.co.y < hc.y + 0.1:
            v.co.y -= 0.9 * top * top / 0.28 * (1 - max(0.0, v.co.y - hc.y) / 0.3)  # peak swept back
            v.co.z += 0.25 * top
    face = m.part("Face", face_c, bone="Head")
    fc, fr = hc + V(0, 0.1, -0.03), (0.33, 0.3, 0.36)
    face.ball(fr, fc, segments=16, rings=10)
    eyes = m.part("Eyes", glow_c, "Neon", bone="Head", glow={"range": 6, "brightness": 1})
    for sx in (-1, 1):
        p, n = ell_surface(fc, fr, sx * 27, 10)
        eyes.ball((0.12, 0.035, 0.03), p + n * 0.004, r=G.aim(n, -sx * 20), segments=10, rings=6)
    grin = []
    for k in range(11):
        u = k / 10
        p, n = ell_surface(fc, fr, lerp(-32, 32, u), -24 + (5 if k % 2 else -5) - 6 * math.sin(math.pi * u) * 0)
        grin.append(p + n * 0.006)
    eyes.tube(grin, [0.012] + [0.02] * 9 + [0.012], segments=5)
    horns = m.part("Horns", horn_c, bone="Head")
    for sx in (-1, 1):
        base = hc + V(sx * 0.28, -0.04, 0.3)
        d, cv = V(sx * 0.55, -0.35, 1).normalized(), V(sx * 0.35, -0.35, -0.1)
        horns.horn(base, d, 1.05, 0.14, curve=cv, segments=8, steps=8)
        for t in (0.3, 0.55):  # jagged notches along the horn
            q = base + d * 1.05 * t + cv * t * t
            horns.horn(q, (sx * 0.9, 0.3, 0.6), 0.22 * (1 - t), 0.06, segments=5, steps=2)
        horns.horn(hc + V(sx * 0.3, 0.12, 0.18), (sx * 0.6, 0.5, 0.6), 0.32, 0.07, curve=(0, 0.05, 0.08),
                   segments=6, steps=4)

    # Tattered cape off the shoulders: a thin sheet with a ragged hem.
    cape = m.part("Cape", G.shade(hood_c, 0.85), bone="Cape")
    cols, rows = 13, 7
    front = []
    for i in range(rows):
        t = i / (rows - 1)
        row = []
        for j in range(cols):
            u = j / (cols - 1)
            x = lerp(-0.5, 0.5, u) * (1 + 0.75 * t)
            # Wraps round the shoulders at the top, hangs in deep folds lower down.
            y = (-0.3 - 0.4 * t - 0.2 * math.cos(math.pi * (u - 0.5)) * (1 - 0.5 * t)
                 - 0.08 * t * math.sin(u * 4 * math.pi))
            z = 3.15 - 2.0 * t
            if i == rows - 1:  # torn hem: long ragged points
                z -= (0.55, 0.0, 0.35, 0.05, 0.6)[j % 5]
            elif i == rows - 2:
                z -= (0.2, 0.0, 0.1, 0.0, 0.25)[j % 5]
            row.append(V(x, y, z))
        front.append(row)
    cape.loft([row + [p + V(0, -0.05, 0) for p in reversed(row)] for row in front])
    collar = m.part("Collar", horn_c, bone="Cape")
    for sx in (-1, 1):
        for k in range(3):
            collar.horn(V(sx * (0.2 + 0.14 * k), -0.38 - 0.02 * k, 3.12 - 0.03 * k), (sx * 0.4, -0.5, 1),
                        0.42 - 0.08 * k, 0.07, curve=(0, -0.08, 0), segments=5, steps=3)

    # Arms: wispy, ending in long curved claws.
    for sx, side in ((-1, "Left"), (1, "Right")):
        hand = V(sx * 1.14, 0.44, 1.82)
        arm, fore = spirit_arm(m, sx, side, body_c, "Glass", 0.3, V(sx * 0.82, 0.0, 3.0), V(sx * 1.03, 0.12, 2.4),
                               hand)
        ribbon(fore, [V(sx * 1.06, 0.2, 2.26), V(sx * 1.22, -0.1, 2.08), V(sx * 1.34, -0.38, 1.78),
                      V(sx * 1.3, -0.55, 1.4)], 0.09, segments=6)
        claws = m.part(side + "Claws", horn_c, bone=side + "Forearm")
        for k in range(4):
            off = V(sx * (-0.09 + 0.06 * k), 0.06, -0.03 * k)
            claws.horn(hand + off, (sx * (0.12 - 0.12 * k), 0.75, -0.8), 0.52 - 0.05 * abs(k - 1.5), 0.05,
                       curve=(0, 0.12, 0.2), segments=6, steps=5)

    ember = (118, 38, 22)
    m.recolor("EmberSpirit", {
        "Body": ember, "Tail": ember, "Tatters": (94, 30, 18), "LeftArm": ember, "RightArm": ember,
        "LeftForearm": ember, "RightForearm": ember, "Hood": (54, 24, 16), "Face": (16, 6, 4), "Cape": (46, 20, 14),
        "Horns": (58, 32, 24), "Spikes": (58, 32, 24), "Collar": (58, 32, 24), "LeftClaws": (58, 32, 24), "RightClaws": (58, 32, 24),
        "Eyes": (255, 124, 40), "Aura": (255, 124, 40), "Core": (255, 150, 50),
    })
    return m


# ----------------------------------------------------------------------------------------------------------------------

BUILDERS = [
    ("GreenSlime", green_slime),
    ("BlueSlime", blue_slime),
    ("PinkSlime", pink_slime),
    ("Boar", boar),
    ("ForestSpider", forest_spider),
    ("ShoreCrab", shore_crab),
    ("KingCrab", king_crab),
    ("TrainingDummy", training_dummy),
    ("EarthGolem", earth_golem),
    ("LightSpirit", light_spirit),
    ("ShadowSpirit", shadow_spirit),
]

models = [fn() for name, fn in BUILDERS if G.wanted(name)]
G.save_batch("Floor1MobsA", models, "Enemies")
