"""What sheathed weapons rest in on a character's back: scabbards for straight swords, katanas and
rapiers, a pad with sprung clips for the big weapons, and the strap a shield rests on.

Same axes as the weapons: the weapon's GRIP is at the origin, the blade runs along +Y (down the back,
when it's worn), the cutting edge faces -Z and the thickness is along X. The game scales each piece
per axis to fit the weapon (length along Y, width along Z, thickness along X), so everything is
straight and centred on the Y axis. Both flats (+X and -X) are finished: either may face the viewer.
"""

import math

from mathutils import Matrix, Vector

from weapons_new import P, jewel, link, loft, mirror_x, mirror_z, plate, put, stand, sym, torus

TAU = math.tau

LEATHER = (132, 82, 46)
LEATHER_DARK = (78, 48, 32)
BLACK_LEATHER = (50, 44, 48)
THREAD = (236, 208, 156)
STEEL = (178, 186, 198)
IRON = (74, 72, 82)
BRASS = (236, 190, 72)
BRASS_DARK = (200, 150, 52)
VOID = (18, 14, 13)
LACQUER = (70, 14, 20)
CORD = (190, 48, 50)
CORD_DARK = (150, 34, 44)


# ================================================================================ shape helpers


def flat(w, t):
    """Half a scabbard's cross-section: flat faces t from the middle, w to each edge (10 points, one of
    them in the middle of each face)."""
    return [(t * 0.3, -w), (t * 0.85, -w * 0.72), (t, 0.0), (t * 0.85, w * 0.72), (t * 0.3, w)]


def plain(w, t):
    """The same with fewer points (8)."""
    return [(t * 0.35, -w), (t, -w * 0.6), (t, w * 0.6), (t * 0.35, w)]


def oval(w, t, n=5):
    """Half an oval cross-section (10 points; its faces are flat in the middle)."""
    return [(0.0, -w)] + [(t * math.cos(a), w * math.sin(a)) for a in (-math.pi / 2 + math.pi * i / n for i in range(1, n))] + [(0.0, w)]


def oval8(w, t):
    return oval(w, t, 4)


def sleeve(piece, stations, sec=flat, mid=None, closed=False, tip1=None):
    """A fitting round the scabbard: [(y, w, t, p)], from the mouth toward the tip. The middle of each
    face reaches p further along +Y than the edges (a pointed rim); `mid(y)` is where the middle line
    lies in Z (for curved scabbards). `closed` joins the last station back to the first: a ring."""
    rings = []
    for s in stations:
        y, w, t = s[:3]
        p = s[3] if len(s) > 3 else 0.0
        rings.append([(x, y + p * (1 - abs(z) / w), z + (mid(y) if mid else 0.0)) for x, z in sym(sec(w, t))])
    loft(piece, rings, tip1=tip1, closed=closed)


def mouth(piece, y, w, t, deep, wall=0.03, sec=plain, mid=None):
    """The dark slot a blade goes into: a liner `w` by `t` (half) inside, its rim at y."""
    sleeve(piece, [(y + deep + 0.1, w + wall * 0.6, t + wall * 0.6), (y, w + wall, t + wall), (y, w, t), (y + deep, w * 0.96, t * 0.9)], sec, mid)


def bead(piece, y, w, t, h=0.1, out=0.03, sec=flat, mid=None, p=0.0):
    """A rounded hoop round the scabbard."""
    sleeve(piece, [(y - h / 2, w - 0.01, t - 0.01, p), (y, w + out, t + out, p), (y + h / 2, w - 0.01, t - 0.01, p)], sec, mid, closed=True)


def band(piece, y, w, t, h=0.16, out=0.04, sec=plain, mid=None, p0=0.0, p1=0.0):
    """A flat band round the scabbard, its edges chamfered."""
    sleeve(piece, [(y - h / 2, w - 0.01, t - 0.01, p0), (y - h / 2 + 0.025, w + out, t + out, p0), (y + h / 2 - 0.025, w + out, t + out, p1), (y + h / 2, w - 0.01, t - 0.01, p1)], sec, mid, closed=True)


def stitch(piece, at, d, length=0.17, width=0.058, h=0.032, sink=0.02, n=(1, 0, 0)):
    """One chunky stitch lying along d on a face that looks along n."""
    n, d = Vector(n).normalized(), Vector(d).normalized()
    s = n.cross(d)
    c = Vector(at)
    bm = piece.bm
    v = [bm.verts.new(c + d * a * length / 2 + s * b * width / 2 - n * sink) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    t = [bm.verts.new(c + d * a * length * 0.3 + n * h) for a in (-1, 1)]
    for f in ((v[3], v[2], v[1], v[0]), (v[0], v[1], t[1], t[0]), (v[2], v[3], t[0], t[1]), (v[1], v[2], t[1]), (v[3], v[0], t[0])):
        bm.faces.new(f)


def strap(piece, stations, x0, c=0.025):
    """A strap lying along Y on the +X face: [(y, half width, top)], c the chamfer along its edges."""
    loft(piece, [[(x0, y, -w), (x - c, y, -w), (x, y, -w + c), (x, y, w - c), (x - c, y, w), (x0, y, w)] for y, w, x in stations])


def lozenge(piece, y, z, hy, hz, x0, x1, c=0.03):
    plate(piece, [(y - hy, z), (y, z + hz), (y + hy, z), (y, z - hz)], x0, x1, c)


def blob(piece, at, r, sq=(1, 1, 1), seg=6):
    """A faceted ball."""
    x, y, z = at
    rings = [[(x + math.cos(k / seg * TAU) * rr * sq[0], y + h * sq[1], z + math.sin(k / seg * TAU) * rr * sq[2]) for k in range(seg)] for h, rr in ((-r * 0.6, r * 0.8), (0, r), (r * 0.6, r * 0.8))]
    loft(piece, rings, (x, y - r * sq[1], z), (x, y + r * sq[1], z))


def frame(piece, y, hy, hz, x, thick=0.034, n=(1, 0, 0)):
    """A square buckle's frame, lying on a face."""
    k = math.sqrt(2)
    torus(piece, 1.0, thick, (x, y, 0), n, seg=4, sides=4, sq=(hy * k, hz * k), spin=math.pi / 4)


def hanger(piece, hold, y, w, s, r=0.1, thick=0.032):
    """A loose ring on the scabbard's edge (s = +-1), in its eye."""
    hold.box((0.12, 0.1, 0.1), at=(0, y, s * (w + 0.02)))
    torus(piece, r, thick, (0, y + r * 0.6, s * (w + r + 0.015)), (1, 0, 0), seg=7, sides=3)


# ==================================================================================== scabbards


def scabbard_sword():
    """A stout leather scabbard: steel locket with a brass lip, a frog with its hanger and buckle, two
    ringed bands, stitched either side of a raised spine, and a steel chape with a ball on the end."""
    body = P("Scabbard", "Leather", LEATHER, variant="GrainLeather")
    dark = P("Frog", "Leather", LEATHER_DARK, variant="GrainLeather")
    thread = P("Stitches", "Fabric", THREAD)
    steel = P("Fittings", "Metal", STEEL, variant="HammeredSteel")
    brass = P("Brass", "Metal", BRASS, variant="Gold")
    void = P("Mouth", "SmoothPlastic", VOID)

    # the body, a raised spine down the middle of each face (it ends under the chape)
    def spine(w, t, k=0.045):
        return [(t * 0.3, -w), (t * 0.85, -w * 0.72), (t, -0.1), (t + k, -0.05), (t + k, 0.05), (t, 0.1), (t * 0.85, w * 0.72), (t * 0.3, w)]

    sleeve(body, [(0.82, 0.335, 0.118), (2.2, 0.325, 0.118), (3.6, 0.296, 0.114), (4.0, 0.274, 0.108)], spine)
    # the locket, pointed toward the tip, and a brass lip round the mouth
    sleeve(steel, [(0.6, 0.35, 0.168), (0.94, 0.35, 0.168, 0.16), (0.99, 0.374, 0.192, 0.16), (1.07, 0.372, 0.19, 0.16), (1.1, 0.33, 0.14, 0.16)], closed=True)
    sleeve(brass, [(0.5, 0.315, 0.125), (0.5, 0.375, 0.172), (0.54, 0.4, 0.2), (0.62, 0.4, 0.2), (0.67, 0.345, 0.16)], plain, closed=True)
    mouth(void, 0.516, 0.3, 0.108, 0.26, 0.03)
    # the frog: a leather cuff, its hanger and buckle
    sleeve(dark, [(1.5, 0.325, 0.14), (1.52, 0.36, 0.188), (1.98, 0.356, 0.188), (2.0, 0.32, 0.14)], plain, closed=True)

    def face():
        lozenge(brass, 0.83, 0.0, 0.13, 0.11, 0.14, 0.212, 0.035)
        strap(dark, [(1.14, 0.115, 0.15), (1.3, 0.115, 0.18), (1.54, 0.115, 0.228), (1.96, 0.115, 0.228), (2.38, 0.115, 0.194), (2.52, 0.03, 0.188)], 0.06)
        frame(brass, 1.75, 0.16, 0.17, 0.23, 0.036)
        brass.box((0.05, 0.32, 0.055), at=(0.25, 1.76, 0.0))
        stand(brass, [(0.052, -0.02), (0.04, 0.034)], (0.2, 2.27, 0.0), (1, 0, 0), 6)
        # stitches: both sides of the spine, slanting toward it, and along the frog
        for y in (2.9, 3.36, 3.58, 3.8):
            for s in (-1, 1):
                stitch(thread, (0.103, y, s * 0.165), (0, 1, s * 0.45))
        for s in (-1, 1):
            stitch(thread, (0.188, 1.75, s * 0.255), (0, 1, 0), 0.3, 0.05, 0.026)
        lozenge(brass, 4.24, 0.0, 0.17, 0.08, 0.12, 0.206, 0.03)  # the chape's inlay

    mirror_x([brass, dark, thread], face)
    for y, w, s in ((2.66, 0.317, 1), (3.12, 0.308, -1)):  # bands, each with a ring hanging off its edge
        band(steel, y, w, 0.146, 0.18, 0.03)
        hanger(brass, steel, y, w, s)
    # the chape, its rim pointing back up the blade, and the ball
    sleeve(steel, [(4.0, 0.272, 0.13, -0.2), (4.0, 0.304, 0.188, -0.2), (4.06, 0.304, 0.188, -0.2), (4.11, 0.284, 0.172, -0.18), (4.4, 0.24, 0.15), (4.62, 0.12, 0.1)])
    bead(brass, 4.6, 0.135, 0.1, 0.1, 0.035, plain)
    blob(brass, (0, 4.69, 0), 0.11)
    return [body, dark, thread, steel, brass, void]


def scabbard_katana():
    """A lacquered saya, bending a little toward the spine: gold-rimmed iron collar and tip, the sageo
    cord wound round and knotted below its knob, a gold crest of petals and three more falling from it."""
    lacquer = P("Saya", "SmoothPlastic", LACQUER)
    iron = P("Fittings", "Metal", IRON, variant="BlackSteel")
    gold = P("Gold", "Metal", BRASS, variant="Gold")
    cord = P("Sageo", "Fabric", CORD)
    void = P("Mouth", "SmoothPlastic", VOID)
    y0, y1 = 0.62, 4.6

    def mid(y):
        f = max(0.0, (y - y0) / (y1 - y0))
        return 0.12 * f * f

    sleeve(lacquer, [(0.9, 0.284, 0.128), (1.8, 0.282, 0.128), (2.6, 0.276, 0.126), (3.3, 0.268, 0.123), (3.9, 0.258, 0.119), (4.4, 0.244, 0.112)], oval, mid)
    # the collar
    sleeve(iron, [(0.62, 0.262, 0.102), (0.62, 0.286, 0.126), (0.65, 0.304, 0.144), (0.94, 0.3, 0.142), (0.96, 0.262, 0.11)], oval, mid, closed=True)
    mouth(void, 0.634, 0.252, 0.088, 0.18, 0.02, oval8, mid)
    bead(gold, 0.98, 0.288, 0.132, 0.09, 0.026, oval, mid)
    # the tip
    sleeve(iron, [(4.2, 0.24, 0.1), (4.2, 0.268, 0.134), (4.42, 0.262, 0.132), (4.55, 0.222, 0.114), (4.6, 0.16, 0.08)], oval, mid)
    bead(gold, 4.19, 0.258, 0.122, 0.09, 0.026, oval, mid)
    # the cord, wound three times round
    rings = []
    for i in range(7):
        f = i / 6
        y = 1.46 + 0.54 * f
        out = 0.05 if i % 2 else 0.02
        lean = 0.0 if i in (0, 6) else 0.06
        rings.append([(x, y + lean * z / 0.3, z + mid(y)) for x, z in sym(oval(0.283 + out, 0.13 + out))])
    loft(cord, rings)

    def face():
        # the knob, and the knot under it
        stand(iron, [(0.09, -0.03), (0.105, 0.03), (0.05, 0.085)], (0.122, 1.26, 0.01), (1, 0, 0), 6, sq=(1.0, 1.4))
        stand(gold, [(0.042, -0.02), (0.03, 0.03)], (0.205, 1.26, 0.01), (1, 0, 0), 5)
        stand(cord, [(0.1, -0.02), (0.12, 0.04), (0.07, 0.085)], (0.15, 1.72, 0.015), (1, 0, 0), 6)
        for s in (-1, 1):  # two loops and two hanging ends
            link(cord, (0.182, 1.78, 0.015 + s * 0.125), (0, 0.5, s), (1, 0, -s * 0.12), 0.23, 0.17, 0.034, 3)
            pts = [(0.175, 1.78, 0.02 + s * 0.02), (0.185, 2.04, 0.02 + s * 0.085), (0.15, 2.32 + s * 0.06, 0.03 + s * 0.085)]
            cord.tube(pts, [0.036, 0.044, 0.04], sides=4)
            x, y, z = pts[-1]
            stand(gold, [(0.052, 0.0), (0.052, 0.07)], (x, y - 0.02, z), (0, 1, 0), 4)
            stand(cord, [(0.04, 0.0), (0.072, 0.16)], (x, y + 0.04, z), (0, 1, 0), 4)
        # the crest: a ring round three petals
        cy = 2.96
        cz = mid(cy)
        n = 10
        outer = [(math.cos(i / n * TAU) * 0.2, math.sin(i / n * TAU) * 0.2) for i in range(n)]
        loft(gold, [[(x, cy + u * k, cz + v * k) for u, v in outer] for k, x in ((1.0, 0.07), (0.95, 0.14), (0.76, 0.14))], closed=True)
        for i in range(3):
            a = i / 3 * TAU + math.pi
            c, s = math.cos(a), math.sin(a)
            pts = [(0.012, 0.0), (0.085, 0.058), (0.135, 0.0), (0.085, -0.058)]
            plate(gold, [(cy + u * c - v * s, cz + u * s + v * c) for u, v in pts], 0.08, 0.144, 0)
        # three more, falling
        for y, off, a, k in ((3.36, -0.08, 0.5, 1.0), (3.66, 0.07, -0.6, 0.86), (3.94, -0.05, 0.35, 0.7)):
            c, u = math.cos(a) * k, math.sin(a) * k
            pts = [(-0.1, 0.0), (0.0, 0.066), (0.09, 0.034), (0.09, -0.034), (0.0, -0.066)]
            plate(gold, [(y + v * c - w * u, mid(y) + off + v * u + w * c) for v, w in pts], 0.06, 0.138, 0)

    mirror_x([iron, gold, cord], face)
    return [lacquer, iron, gold, cord, void]


def scabbard_rapier():
    """A duellist's scabbard: slim black leather with a cord wound down it, a gilt locket with a garnet,
    two hanger rings, and a long stepped chape with a pointed rim."""
    body = P("Scabbard", "Leather", BLACK_LEATHER, variant="GrainLeather")
    cord = P("Cord", "Fabric", CORD_DARK)
    gold = P("Gold", "Metal", BRASS, variant="Gold")
    chased = P("Chased", "Metal", BRASS_DARK, variant="EngravedGold")
    gem = P("Garnets", "Glass", (176, 24, 44))
    void = P("Mouth", "SmoothPlastic", VOID)

    sleeve(body, [(1.0, 0.126, 0.084), (2.6, 0.122, 0.084), (3.9, 0.11, 0.078)])
    # locket: lip, collar, and a pointed rim
    sleeve(gold, [(0.8, 0.12, 0.068), (0.8, 0.15, 0.1), (0.83, 0.17, 0.12), (0.9, 0.17, 0.12), (0.94, 0.142, 0.1), (1.34, 0.138, 0.1, 0.12), (1.38, 0.164, 0.126, 0.12), (1.44, 0.162, 0.124, 0.12), (1.47, 0.11, 0.07, 0.12)], closed=True)
    mouth(void, 0.814, 0.114, 0.054, 0.2, 0.014)
    sleeve(chased, [(0.99, 0.13, 0.09), (1.01, 0.152, 0.114), (1.29, 0.15, 0.113), (1.31, 0.13, 0.09)], closed=True)
    # mid band
    sleeve(chased, [(2.48, 0.11, 0.08, -0.06), (2.5, 0.134, 0.1, -0.06), (2.74, 0.132, 0.1, 0.06), (2.76, 0.11, 0.08, 0.06)], closed=True)
    for y, p in ((2.48, -0.06), (2.76, 0.06)):
        bead(gold, y, 0.128, 0.094, 0.09, 0.026, flat, None, p)
    for y, s in ((1.15, 1), (2.62, 1)):
        hanger(gold, gold, y, 0.13, s, 0.095, 0.028)
    # chape: a long gilt sheath in three steps, and a bud at the end
    sleeve(gold, [(3.78, 0.1, 0.07, -0.3), (3.78, 0.138, 0.114, -0.3), (3.84, 0.138, 0.114, -0.3), (3.89, 0.122, 0.1, -0.28), (4.22, 0.112, 0.092), (4.27, 0.134, 0.11), (4.33, 0.13, 0.108), (4.36, 0.096, 0.08), (4.7, 0.066, 0.062)])
    band(chased, 4.5, 0.088, 0.078, 0.15, 0.022)
    bead(gold, 4.66, 0.07, 0.068, 0.08, 0.036, plain)
    blob(gold, (0, 4.785, 0), 0.085, (1, 1.2, 1), seg=7)
    stand(gold, [(0.04, -0.02), (0, 0.06)], (0, 4.85, 0), (0, 1, 0), 5)
    # the cord, wound down the leather in two lengths
    for a, b in ((1.56, 2.38), (2.86, 3.46)):
        # (two and a half turns, six points to a turn so it just clears the leather's corners; its ends
        # go in through the leather)
        n = 15
        pts = []
        for i in range(n + 1):
            y = a + (b - a) * i / n
            k = (1.0 - 0.1 * (y - 1.0) / 2.9) * (0.7 if i in (0, n) else 1.0)
            u = i / 6 * TAU + math.pi / 2
            pts.append((math.cos(u) * 0.103 * k, y, math.sin(u) * 0.148 * k))
        cord.tube(pts, [0.034] * len(pts), sides=3)

    def face():
        jewel(gem, (0.108, 1.15, 0.0), (1, 0, 0), 0.07, 0.042, 6, 0.04, sq=(1.35, 1.0))
        lozenge(chased, 4.02, 0.0, 0.2, 0.065, 0.07, 0.126, 0.02)
        jewel(gem, (0.1, 2.62, 0.0), (1, 0, 0), 0.056, 0.036, 6, 0.04)

    mirror_x([gem, chased, gold], face)
    return [body, cord, gold, chased, gem, void]


# ============================================================================ what the rest hang on


def rounded(w, h, r, n=2):
    """A rounded rectangle [(y, z)], w along Y and h along Z."""
    out = []
    for cy, cz, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            out.append((cy * (w / 2 - r) + math.cos(a) * r, cz * (h / 2 - r) + math.sin(a) * r))
    return out


def rivet(piece, at, r=0.05, h=0.035, n=(-1, 0, 0), seg=6):
    stand(piece, [(r, -0.03), (r * 0.9, h * 0.4), (r * 0.45, h)], at, n, seg)


def back_hook():
    """A stitched leather pad with two sprung steel clips. The haft runs along Y through the origin;
    the pad is behind it (+X, against the back) and the clips are open toward -X."""
    pad = P("Pad", "Leather", LEATHER, variant="GrainLeather")
    dark = P("Edge", "Leather", LEATHER_DARK, variant="GrainLeather")
    thread = P("Stitches", "Fabric", THREAD)
    steel = P("Clips", "Metal", STEEL, variant="HammeredSteel")
    brass = P("Rivets", "Metal", BRASS, variant="Gold")

    # a dark backing, and the padded face on it
    plate(dark, rounded(1.1, 0.9, 0.18), 0.28, 0.36, 0.025)
    plate(pad, rounded(0.88, 0.68, 0.11), 0.235, 0.32, 0.035)
    # stitched all round its rim, a rivet in each corner
    for s in (-1, 1):
        for y in (-0.28, -0.14, 0.0, 0.14, 0.28):
            stitch(thread, (0.28, y, s * 0.395), (0, 1, 0), 0.1, 0.048, 0.026, n=(-1, 0, 0))
        for z in (-0.17, 0.0, 0.17):
            stitch(thread, (0.28, s * 0.495, z), (0, 0, 1), 0.12, 0.048, 0.026, n=(-1, 0, 0))
        for k in (-1, 1):
            rivet(brass, (0.28, s * 0.455, k * 0.35), 0.05, 0.035)
    # a badge between the clips
    plate(dark, rounded(0.3, 0.36, 0.1, 1), 0.205, 0.26, 0.02)
    lozenge(brass, 0.0, 0.0, 0.1, 0.13, 0.17, 0.225, 0.03)

    # the clips: one strip of steel bent round the haft, its ends flared and rolled
    half = [(0.2, 0.0), (0.2, 0.2), (0.17, 0.285), (0.09, 0.325), (-0.04, 0.325), (-0.14, 0.285), (-0.19, 0.225), (-0.24, 0.245), (-0.285, 0.31)]
    path = [(x, -z) for x, z in half[:0:-1]] + half

    def clip():
        rings = []
        for i, (x, z) in enumerate(path):
            a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
            t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
            n = Vector((t.y, -t.x)) * 0.034  # (across the strip)
            wide = 0.115 - 0.025 * (abs(z) > 0.2 and x < -0.1)
            rings.append([(x + n.x, -wide, z + n.y), (x + n.x, wide, z + n.y), (x - n.x, wide, z - n.y), (x - n.x, -wide, z - n.y)])
        loft(steel, rings)
        steel.box((0.05, 0.28, 0.34), at=(0.212, 0, 0))  # its foot, riveted to the pad
        for z in (-0.1, 0.1):
            rivet(brass, (0.176, 0, z), 0.05, 0.03)
        for s in (-1, 1):
            x, z = path[-1]
            stand(brass, [(0.055, -0.11), (0.055, 0.11)], (x, 0, s * z), (0, 1, 0), 6)  # the rolled end
            # the barrel of the spring that holds the arm shut, on its brass pin
            stand(steel, [(0.04, -0.14), (0.066, -0.11), (0.066, 0.11), (0.04, 0.14)], (0.2, 0, s * 0.29), (0, 1, 0), 6)
            stand(brass, [(0.032, -0.17), (0.032, 0.17)], (0.2, 0, s * 0.29), (0, 1, 0), 5)

    for y in (-0.35, 0.35):
        put(Matrix.Translation((0, y, 0)), [steel, brass], clip)
    return [pad, dark, thread, steel, brass]


def shield_strap():
    """Two crossed straps and a round brass plate where they meet, for a shield to rest on. It lies
    flat, facing -X."""
    leather = P("Straps", "Leather", LEATHER, variant="GrainLeather")
    dark = P("Backing", "Leather", LEATHER_DARK, variant="GrainLeather")
    thread = P("Stitches", "Fabric", THREAD)
    brass = P("Plate", "Metal", BRASS, variant="Gold")
    chased = P("Chased", "Metal", BRASS_DARK, variant="EngravedGold")

    L, w = 0.588, 0.25
    for k, (x0, x1) in enumerate(((0.0, 0.05), (-0.02, 0.026))):
        m = Matrix.Rotation(math.radians(45 if k else -45), 4, "X")

        def belt():
            end = [(L - 0.12, -w / 2), (L - 0.02, -w * 0.27), (L - 0.02, w * 0.27), (L - 0.12, w / 2)]
            plate(leather, end + [(-y, -z) for y, z in end], x0, x1, 0.02)
            for s in (-1, 1):
                rivet(brass, (x0, s * 0.515, 0), 0.045, 0.036)
                dark.box((x1 - x0 + 0.044, 0.06, w + 0.044), at=((x0 + x1) / 2, s * 0.415, 0))  # the keeper loop
                for z in (-0.085, 0.085):
                    stitch(thread, (x0, s * 0.325, z), (0, 1, 0), 0.09, 0.042, 0.022, n=(-1, 0, 0))

        put(m, [leather, dark, thread, brass], belt)
    # the plate: a leather washer, a moulded brass rim, an engraved dish and a star boss
    stand(dark, [(0.3, 0.005), (0.3, 0.026), (0.262, 0.035)], (0.0, 0, 0), (-1, 0, 0), 12)
    stand(brass, [(0.265, 0.02), (0.265, 0.05), (0.24, 0.068), (0.2, 0.068), (0.175, 0.036), (0.0, 0.03)], (0.0, 0, 0), (-1, 0, 0), 14)
    stand(chased, [(0.17, 0.0), (0.16, 0.052)], (0.0, 0, 0), (-1, 0, 0), 12)
    star = [(math.cos(i / 16 * TAU) * (0.15 if i % 4 == 0 else 0.105 if i % 2 == 0 else 0.055), math.sin(i / 16 * TAU) * (0.15 if i % 4 == 0 else 0.105 if i % 2 == 0 else 0.055)) for i in range(16)]
    loft(brass, [[(-0.03, y, z) for y, z in star], [(-0.054, y * 0.94, z * 0.94) for y, z in star]], tip1=(-0.074, 0, 0))
    return [leather, dark, thread, brass, chased]


MODELS = {
    "BackScabbardSword": scabbard_sword,
    "BackScabbardKatana": scabbard_katana,
    "BackScabbardRapier": scabbard_rapier,
    "BackHook": back_hook,
    "BackShieldStrap": shield_strap,
}
