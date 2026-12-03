"""Finds visual clipping (z-fighting) in models: two surfaces in the same place facing the same way,
which flicker in the game.

    blender -b --factory-startup --python blender/clipcheck.py -- [--module NAME] [--kit KIT] [Model ...]

  Model ...        check these models (default: every model of the modules given)
  --module NAME    take the models from blender/NAME.py's MODELS (may repeat; default: models.py)
  --kit KIT        also check a dungeon kit put together the way the game builds rooms: wall panels
                   between pillars at every spacing the game uses, corners, a doorway with its arch,
                   doors shut and open, lamps on pillars, the path and spawn circle on the floor.
                   KIT is a name in KITS below.

A pair is reported when the faces are within GAP studs and 1.5 degrees of each other, face the same
way, overlap by more than MIN_AREA square studs, and the overlap isn't buried inside something solid.
Pairs inside one piece share a material and colour, so they don't show in game: they're listed as
"same piece" and don't count. Exit code 1 when anything else is found.
"""

import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import lowpoly  # noqa: E402

GAP = 0.012
MIN_AREA = 0.02
COS = math.cos(math.radians(1.5))

# which models play which part in a kit (the game's Server/DungeonKits has the same roles)
KITS = {
    "Ruin": {"walls": ["RuinWall1", "RuinWall2"], "pillar": "RuinPillar", "broken": "RuinPillarBroken", "arch": "GateArch", "door": "GateDoor", "lamp": "WallTorch", "path": "FlagstonePath", "spawn": "SpawnCircle", "portal": "ExitPortal", "chest": "TreasureChest", "lid": "TreasureChestLid"},
    "Hollow": {"walls": ["HollowWall1", "HollowWall2"], "pillar": "HollowPillar", "broken": "HollowPillarBroken", "arch": "HollowArch", "door": "HollowDoor", "lamp": "HollowLamp", "path": "HollowPath", "spawn": "HollowSpawn", "portal": "HollowPortal", "chest": "TreasureChest", "lid": "TreasureChestLid"},
    "Crypt": {"walls": ["CryptWall1", "CryptWall2"], "pillar": "CryptPillar", "broken": "CryptPillarBroken", "arch": "CryptArch", "door": "CryptDoor", "lamp": "CryptSconce", "path": "CryptPath", "spawn": "CryptSpawn", "portal": "CryptPortal", "chest": "TreasureChest", "lid": "TreasureChestLid"},
}


def triangles(pieces):
    """(label, component id, 3x3 vertices) for every triangle of these built pieces."""
    out = []
    for piece in pieces:
        obj = piece.build()
        mesh = obj.data
        mesh.calc_loop_triangles()
        # connected components: each is a closed shape of its own
        parent = list(range(len(mesh.vertices)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for poly in mesh.polygons:
            vs = list(poly.vertices)
            for v in vs[1:]:
                parent[find(v)] = find(vs[0])
        for t in mesh.loop_triangles:
            co = np.array([tuple(obj.matrix_world @ mesh.vertices[i].co) for i in t.vertices])
            out.append((piece.name, find(t.vertices[0]), co))
        import bpy

        bpy.data.objects.remove(obj, do_unlink=True)
    return out


def clip_area(a, b):
    """Area of the overlap of two 2D triangles (Sutherland-Hodgman), and its centroid."""

    def signed(p):
        x, y = p[:, 0], p[:, 1]
        return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))

    if signed(b) < 0:
        b = b[::-1]
    poly = [tuple(p) for p in (a if signed(a) > 0 else a[::-1])]
    for i in range(3):
        if not poly:
            break
        ax, ay = b[i]
        bx, by = b[(i + 1) % 3]
        out = []
        for k in range(len(poly)):
            p, q = poly[k], poly[(k + 1) % len(poly)]
            dp = (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)
            dq = (bx - ax) * (q[1] - ay) - (by - ay) * (q[0] - ax)
            if dp >= 0:
                out.append(p)
            if (dp >= 0) != (dq >= 0):
                t = dp / (dp - dq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        poly = out
    if len(poly) < 3:
        return 0.0, None
    arr = np.array(poly)
    return abs(signed(arr)), arr.mean(axis=0)


class Solids:
    """Point-in-solid tests against closed components (parity of ray crossings)."""

    def __init__(self, tris):
        groups = defaultdict(list)
        for label, comp, co in tris:
            groups[(label, comp)].append(co)
        self.groups = {}
        for key, cos in groups.items():
            arr = np.array(cos)
            self.groups[key] = (arr, arr.reshape(-1, 3).min(axis=0), arr.reshape(-1, 3).max(axis=0))

    def buried(self, p, skip):
        d = np.array([0.5377, 0.3129, 0.7829])
        for key, (arr, lo, hi) in self.groups.items():
            if key in skip or np.any(p < lo) or np.any(p > hi):
                continue
            v0, e1, e2 = arr[:, 0], arr[:, 1] - arr[:, 0], arr[:, 2] - arr[:, 0]
            h = np.cross(d, e2)
            det = np.einsum("ij,ij->i", e1, h)
            ok = np.abs(det) > 1e-9
            inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
            s = p - v0
            u = inv * np.einsum("ij,ij->i", s, h)
            q = np.cross(s, e1)
            v = inv * (q @ d)
            t = inv * np.einsum("ij,ij->i", e2, q)
            hits = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6)
            if int(hits.sum()) % 2 == 1:
                return True
        return False


def check(tris, limit=12):
    """Returns a list of (label a, label b, total overlap area, spot) for flickering pairs."""
    if not tris:
        return []
    solids = Solids(tris)
    buckets = defaultdict(list)
    info = []
    for i, (label, comp, co) in enumerate(tris):
        n = np.cross(co[1] - co[0], co[2] - co[0])
        area2 = float(np.linalg.norm(n))
        if area2 < 2e-4:
            info.append(None)
            continue
        n = n / area2
        d = float(n @ co[0])
        info.append((n, d))
        kn = tuple(np.round(n * 8).astype(int))
        kd = int(round(d * 4))
        for ox in (-1, 0, 1):
            buckets[(kn, kd + ox)].append(i)
    seen = set()
    found = defaultdict(lambda: [0.0, None])
    for members in buckets.values():
        for x in range(len(members)):
            i = members[x]
            ni, di = info[i]
            lo_i, hi_i = tris[i][2].min(axis=0) - GAP, tris[i][2].max(axis=0) + GAP
            for y in range(x + 1, len(members)):
                j = members[y]
                if (i, j) in seen or (tris[i][0], tris[i][1]) == (tris[j][0], tris[j][1]):
                    continue
                nj, dj = info[j]
                if ni @ nj < COS:
                    continue
                cj = tris[j][2]
                if np.any(cj.max(axis=0) < lo_i) or np.any(cj.min(axis=0) > hi_i):
                    continue
                if np.abs(cj @ ni - di).max() > GAP:
                    continue
                seen.add((i, j))
                ax = np.array([1.0, 0, 0]) if abs(ni[0]) < 0.8 else np.array([0, 1.0, 0])
                u = np.cross(ni, ax)
                u /= np.linalg.norm(u)
                v = np.cross(ni, u)
                a2 = np.stack([tris[i][2] @ u, tris[i][2] @ v], axis=1)
                b2 = np.stack([cj @ u, cj @ v], axis=1)
                area, c = clip_area(a2, b2)
                if area < MIN_AREA * 0.1:
                    continue
                spot = u * c[0] + v * c[1] + ni * di
                if solids.buried(spot + ni * 0.03, {(tris[i][0], tris[i][1]), (tris[j][0], tris[j][1])}):
                    continue
                key = tuple(sorted((tris[i][0], tris[j][0])))
                found[key][0] += area
                found[key][1] = tuple(round(float(s), 2) for s in spot)
    out = [(a, b, round(area, 3), spot) for (a, b), (area, spot) in found.items() if area >= MIN_AREA]
    out.sort(key=lambda r: -r[2])
    return out[:limit]


def placed(models, name, matrix, tag=None):
    tris = []
    for label, comp, co in triangles(models[name]()):
        m = np.array(matrix)
        world = co @ m[:3, :3].T + m[:3, 3]
        tris.append((f"{tag or name}.{label}", comp, world))
    return tris


def at(x=0, y=0, z=0, turn=0, scale=1.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Scale(scale, 4)


def floor(x0, x1, y0, y1):
    """The floor part's top, as two triangles in a closed box (top at z = 0)."""
    import bpy  # noqa: F401

    p = lowpoly.Piece("Floor", "Grass", (90, 140, 70))
    p.box((x1 - x0, y1 - y0, 4), at=((x0 + x1) / 2, (y0 + y1) / 2, -2))
    return triangles([p])


def assemblies(models, kit):
    """(name, triangles) for the ways the game puts a kit together."""
    k = KITS[kit]
    for gap in (10.0, 12.0, 14.2, 16.0):
        for turn in (0, 90):
            tris = floor(-4, gap * 2 + 4, -8, 8)
            for i in range(3):
                tris += placed(models, k["pillar"], at(i * gap, 0, 0, turn + i * 90), f"pillar{i}")
            for i, name in enumerate(k["walls"][:2]):
                tris += placed(models, name, at((i + 0.5) * gap, 0, 0, 180 * (turn // 90)), f"wall{i}")
            tris += placed(models, k["lamp"], at(gap, 2.35, 10, 0), "lamp")
            yield f"wall run, pillars {gap} apart, turned {turn}", tris
    # a corner: two walls meeting at a pillar
    tris = floor(-4, 20, -20, 4)
    tris += placed(models, k["pillar"], at(0, 0), "corner")
    tris += placed(models, k["walls"][0], at(8, 0), "wallA")
    tris += placed(models, k["walls"][-1], at(0, -8, 0, 90), "wallB")
    tris += placed(models, k["pillar"], at(16, 0, 0, 90), "pillarA")
    tris += placed(models, k["pillar"], at(0, -16, 0, 180), "pillarB")
    yield "corner", tris
    # a doorway: pillars at +-11.5, the arch over, doors shut then open, a lamp on each pillar, floors
    for open_deg in (0, 90):
        tris = floor(-30, 30, -30, 2)
        for s in (-1, 1):
            tris += placed(models, k["pillar"], at(s * 11.5, 0, 0, 90 * s), f"jamb{s}")
            tris += placed(models, k["walls"][0], at(s * (11.5 + 7), 0), f"wall{s}")
            tris += placed(models, k["lamp"], at(s * 11.5, -2.35, 10, 180), f"lamp{s}")
        tris += placed(models, k["arch"], at(0, 0), "arch")
        tris += placed(models, k["door"], at(-8.55, 0, 0, open_deg), "doorL")
        tris += placed(models, k["door"], at(8.55, 0, 0, 180 - open_deg), "doorR")
        tris += placed(models, k["path"], at(0, -6, 0, 0, 0.75), "path1")
        tris += placed(models, k["path"], at(0, -15, 0, 90, 0.75), "path2")
        yield f"doorway, doors turned {open_deg}", tris
    tris = floor(-20, 20, -20, 20)
    tris += placed(models, k["spawn"], at(0, 0), "spawn")
    tris += placed(models, k["path"], at(0, 9, 0, 0, 0.75), "path")
    yield "spawn circle on the floor", tris
    tris = floor(-20, 20, -20, 20)
    tris += placed(models, k["portal"], at(0, 0), "portal")
    tris += placed(models, k["path"], at(0, 9, 0, 0, 0.75), "path")
    yield "exit portal on the floor", tris
    tris = floor(-20, 20, -20, 20)
    tris += placed(models, k["broken"], at(0, 0), "broken")
    yield "broken pillar on the floor", tris


def main():
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    modules, kits, names = [], [], []
    while args:
        a = args.pop(0)
        if a == "--module":
            modules.append(args.pop(0))
        elif a == "--kit":
            kits.append(args.pop(0))
        else:
            names.append(a)
    models = {}
    import importlib

    for m in modules or ["models"]:
        models.update(importlib.import_module(m).MODELS)
    if modules and kits:
        # a kit may use models from other files (the chest)
        for m in ("dungeon",):
            for key, fn in importlib.import_module(m).MODELS.items():
                models.setdefault(key, fn)
    own = set()
    for m in modules or ["models"]:
        own |= set(importlib.import_module(m).MODELS)
    bad = 0
    for name in names or sorted(own):
        lowpoly.reset()
        hits = check(triangles(models[name]()))
        if hits:
            real = [h for h in hits if h[0] != h[1]]
            bad += 1 if real else 0
            print(f"[clip] {name}:" if real else f"[clip] {name} (same piece only, harmless):")
            for a, b, area, spot in hits:
                print(f"         {a} / {b}: {area} sq studs near {spot}")
    for kit in kits:
        for label, tris in assemblies(models, kit):
            hits = check(tris)
            # pairs inside one model were reported above
            hits = [h for h in hits if h[0].split(".")[0] != h[1].split(".")[0]]
            if hits:
                bad += 1
                print(f"[clip] {kit}, {label}:")
                for a, b, area, spot in hits:
                    print(f"         {a} / {b}: {area} sq studs near {spot}")
    print(f"[clip] done: {bad} with flickering faces" if bad else "[clip] done: clean")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
