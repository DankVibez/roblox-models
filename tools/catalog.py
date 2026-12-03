"""The catalog: every model in the library, whatever kind, in catalog.json and CATALOG.md.

  py -3.13 -I tools/catalog.py                     rebuild catalog.json and CATALOG.md
  py -3.13 -I tools/catalog.py link <id or URL> --name <Name> [--category C] [--from <Game>]
                                   [--owner <Owner>] [--tags a,b] [--notes "..."]
                                                   add a model that's already on Roblox (one you
                                                   published, or a package), then rebuild

Kinds of model:
  blender   made in code in blender/ (built by tools/art.py)
  store     a Creator Store pick with its clean-up recipe (store/store.json, tools/store.py)
  linked    a model of yours already on Roblox, by asset id (links/links.json)
  file      a .rbxm / .rbxmx saved out of Studio into studio/<Game>/ (optional <Name>.json next to
            it with {"category", "tags", "notes", "credit"}, and "count" when the file holds a set of
            models; a <Name>.png or .jpg next to it is its picture in the catalog)
  pack      a model from a game's own Blender pipeline, copied whole into packs/<Game>/ (listed in
            its models.json)
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

LIB = Path(__file__).resolve().parent.parent
MANIFEST = LIB / "export" / "manifest.json"
UPLOADS = LIB / "uploads"
STORE = LIB / "store" / "store.json"
LINKS = LIB / "links" / "links.json"
STUDIO = LIB / "studio"
PACKS = LIB / "packs"
PREVIEWS = LIB / "previews"


def load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else default


def save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def blender_categories() -> dict[str, str]:
    tree = ast.parse((LIB / "blender" / "models.py").read_text(encoding="utf-8-sig"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CATEGORIES" for t in node.targets):
            raw = ast.literal_eval(node.value)
            return {name: cat for cat, names in raw.items() for name in names}
    return {}


def bounds(pieces: list[dict]) -> list[float]:
    lo = [min(p["offset"][i] - p["size"][i] / 2 for p in pieces) for i in range(3)]
    hi = [max(p["offset"][i] + p["size"][i] / 2 for p in pieces) for i in range(3)]
    return [round(hi[i] - lo[i], 1) for i in range(3)]


def owners_with(name: str) -> list[str]:
    return sorted(f.stem for f in UPLOADS.glob("*.json") if load(f, {}).get(name, {}).get("meshes"))


def collect() -> list[dict]:
    items: list[dict] = []
    manifest = load(MANIFEST, {})
    cats = blender_categories()
    armor: dict[str, dict] = {}
    chunked: dict[str, dict] = {}
    for name, entry in sorted(manifest.items()):
        pieces = entry["pieces"]
        if m := re.fullmatch(r"(HubTerrain)_(\d+)_(\d+)", name):
            # big ground models are cut into chunks (HubTerrain_3_4): one catalog entry for all of them
            c = chunked.setdefault(m[1], {"name": m[1], "kind": "blender", "category": "Terrain", "chunks": 0, "pieces": 0, "tris": 0, "materials": [], "uploadedFor": owners_with(name)})
            c["chunks"] += 1
            c["pieces"] += len(pieces)
            c["tris"] += sum(p.get("tris", 0) for p in pieces)
            c["materials"] = sorted(set(c["materials"]) | {p["material"] for p in pieces})
            c.setdefault("_pieces", []).extend(pieces)
            continue
        if any(p.get("bone") for p in pieces):
            # armor and the townsfolk's outfits are one model per body part (IronHelm_Head, IronChestplate_UpperTorso, ...)
            item_name, _, part = name.partition("_")
            a = armor.setdefault(item_name, {"name": item_name, "kind": "blender", "category": cats.get(item_name, "Armor"), "parts": [], "tris": 0, "uploadedFor": owners_with(name)})
            a["parts"].append(part)
            a["tris"] += sum(p.get("tris", 0) for p in pieces)
            continue
        cat = cats.get(name, "Other")
        if cat == "Hidden":
            continue
        items.append(
            {
                "name": name,
                "kind": "blender",
                "category": cat,
                "pieces": len(pieces),
                "tris": sum(p.get("tris", 0) for p in pieces),
                "size": bounds(pieces),
                "materials": sorted({p["material"] for p in pieces}),
                "uploadedFor": owners_with(name),
            }
        )
    items += list(armor.values())
    for c in chunked.values():
        c["size"] = bounds(c.pop("_pieces"))
    items += list(chunked.values())
    for name, pick in sorted(load(STORE, {}).items()):
        items.append({"name": name, "kind": "store", **pick, "url": f"https://create.roblox.com/store/asset/{pick['assetId']}"})
    for link in load(LINKS, []):
        items.append({"kind": "linked", **link, "url": f"https://create.roblox.com/store/asset/{link['assetId']}"})
    for f in sorted(STUDIO.rglob("*.rbxm*")):
        meta = load(f.with_suffix(".json"), {})
        rel = f.relative_to(LIB).as_posix()
        item = {"name": f.stem, "kind": "file", "file": rel, "from": f.parent.name, "category": meta.get("category", "Other"), **{k: v for k, v in meta.items() if k != "category"}}
        for ext in (".png", ".jpg"):
            if f.with_suffix(ext).exists():
                item["preview"] = f.with_suffix(ext).relative_to(LIB).as_posix()
                break
        items.append(item)
    for f in sorted(PACKS.glob("*/models.json")):
        pack = load(f, {})
        rel = f.parent.relative_to(LIB).as_posix()
        for model in pack.get("models", []):
            items.append({"kind": "pack", "from": pack.get("game", f.parent.name), "pack": rel, **model})
    return items


def href(path: str) -> str:
    # folder names can have spaces ("studio/Build a Mob Farm/...")
    return quote(path)


def cell(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def write_markdown(items: list[dict]) -> None:
    by_kind: dict[str, list[dict]] = {}
    for it in items:
        by_kind.setdefault(it["kind"], []).append(it)
    files = by_kind.get("file", [])
    in_files = sum(it.get("count", 1) for it in files)
    # A game with a pack can also have its finished templates saved from Studio: the same models, so count them once.
    packed = {it["from"] for it in by_kind.get("pack", [])}
    again = sum(it.get("count", 1) for it in files if it["from"] in packed)
    total = len(items) - len(files) + in_files - again
    from_studio = f"{in_files} in {len(files)} files saved from Studio" if in_files != len(files) else f"{len(files)} saved from Studio"
    also = f" ({again} of the Studio files' models are the game packs' models, ready to drag in)" if again else ""
    out = [
        "# Catalog",
        "",
        "GENERATED by `py -3.13 -I tools/catalog.py`. Every model in the library, grouped by where it",
        "came from. `catalog.json` has the same list for tools.",
        "",
        f"**{total} models:** {len(by_kind.get('blender', []))} made in Blender, {len(by_kind.get('store', []))} Creator Store picks, "
        f"{len(by_kind.get('linked', []))} linked from your games, {from_studio}, "
        f"{len(by_kind.get('pack', []))} in game packs{also}.",
        "",
    ]

    blender = by_kind.get("blender", [])
    if blender:
        out += ["## Made in Blender", "", "Built from code in `blender/`. *Uploaded for* says which owners already have the meshes (see the README).", ""]
        cats: dict[str, list[dict]] = {}
        for it in blender:
            cats.setdefault(it["category"], []).append(it)
        for cat, group in cats.items():
            out += [f"### {cat}", ""]
            img = PREVIEWS / f"{slug(cat)}.png"
            if img.exists():
                out += [f"![{cat}](previews/{img.name})", ""]
            worn = [it for it in group if "parts" in it]
            rest = [it for it in group if "parts" not in it]
            if worn:
                out += ["Fits any R15 avatar: each piece is modelled on the standard body and stretched to the wearer's body parts.", ""]
                out += ["| Name | Body parts | Triangles | Uploaded for |", "|---|---|---|---|"]
                for it in worn:
                    out.append(f"| {it['name']} | {', '.join(it['parts'])} | {it['tris']} | {', '.join(it['uploadedFor']) or '-'} |")
            if worn and rest:
                out.append("")
            if rest:
                out += ["| Name | Size (studs, W x H x D) | Pieces | Triangles | Materials | Uploaded for |", "|---|---|---|---|---|---|"]
                for it in rest:
                    w, h, d = it["size"]
                    out.append(f"| {it['name']} | {w} x {h} x {d} | {it['pieces']} | {it['tris']} | {', '.join(it['materials'])} | {', '.join(it['uploadedFor']) or '-'} |")
            out.append("")

    store = by_kind.get("store", [])
    if store:
        out += ["## Creator Store picks", "", "Other creators' models, saved by asset id with how to clean them up (`store/store.json`). Credit them if a game shows credits.", ""]
        out += ["| Name | What it is | By | Category | Used in | Notes |", "|---|---|---|---|---|---|"]
        for it in store:
            out.append(f"| {it['name']} | [{cell(it['title'])}]({it['url']}) | {cell(it['creator'])} | {it.get('category', '')} | {', '.join(it.get('usedIn', []))} | {cell(it.get('notes', ''))} |")
        out.append("")

    linked = by_kind.get("linked", [])
    out += ["## Linked from your games", ""]
    if linked:
        out += ["| Name | Asset | From | Owner | Category | Tags | Notes |", "|---|---|---|---|---|---|---|"]
        for it in linked:
            out.append(f"| {it['name']} | [{it['assetId']}]({it['url']}) | {cell(it.get('from', ''))} | {cell(it.get('owner', ''))} | {it.get('category', '')} | {', '.join(it.get('tags', []))} | {cell(it.get('notes', ''))} |")
    else:
        out += ["Nothing yet. Add one with `py -3.13 -I tools/catalog.py link <id or URL> --name <Name>` (see the README)."]
    out.append("")

    out += ["## Saved from Studio", ""]
    if files:
        out += ["Drag a file into Studio. A file with more than one model holds a set, laid out side by side in one Model.", ""]
        out += ["| Name | Models | File | From | Category | Notes |", "|---|---|---|---|---|---|"]
        for it in files:
            out.append(f"| {it['name']} | {it.get('count', 1)} | [{it['file']}]({href(it['file'])}) | {cell(it['from'])} | {it['category']} | {cell(it.get('notes', ''))} |")
        out.append("")
        for it in files:
            if it.get("preview"):
                out += [f"### {it['from']}: {it['name']}", "", f"![{it['name']}]({href(it['preview'])})", ""]
    else:
        out += ["Nothing yet. Save a model out of Studio into `studio/<Game>/` (see the README)."]
    out.append("")
    out += pack_markdown(by_kind.get("pack", []))
    (LIB / "CATALOG.md").write_text("\n".join(out), encoding="utf-8", newline="\n")


def pack_markdown(models: list[dict]) -> list[str]:
    out = ["## Game packs", ""]
    if not models:
        return out + ["Nothing yet. A game with its own Blender pipeline can copy its models into `packs/<Game>/` (see the README).", ""]
    packs: dict[str, list[dict]] = {}
    for it in models:
        packs.setdefault(it["pack"], []).append(it)
    for rel, group in packs.items():
        info = load(LIB / rel / "models.json", {})
        link = rel.replace(" ", "%20")
        out += [f"### {group[0]['from']}", "", f"{len(group)} models from [{group[0]['from']}]({info.get('repo', link)}), uploaded for {info.get('owner', '-')}. "
                f"How to use them: [{rel}/README.md]({link}/README.md).", ""]
        cats: dict[str, list[dict]] = {}
        for it in group:
            cats.setdefault(it["category"], []).append(it)
        for cat, items in cats.items():
            out += [f"#### {cat}", ""]
            for batch in dict.fromkeys(it["batch"] for it in items):
                img = info.get("previews", {}).get(batch)
                if img:
                    out += [f"![{batch}]({link}/{img.replace(' ', '%20')})", ""]
            out += ["| Name | Size (studs, W x H x D) | Meshes | Batch | Notes |", "|---|---|---|---|---|"]
            for it in items:
                size = " x ".join(str(v) for v in it["size"]) if it.get("size") else "-"
                notes = []
                if it.get("recolorOf"):
                    notes.append(f"recolour of {it['recolorOf']}")
                if it.get("rig"):
                    notes.append(f"rig: {it['rig']}")
                if it.get("tier"):
                    notes.append(f"tier: {it['tier']}")
                if it.get("interior"):
                    notes.append("enterable, with an interior")
                out.append(f"| {it['name']} | {size} | {it.get('meshes', '-')} | {it['batch']} | {cell(', '.join(notes))} |")
            out.append("")
    return out


def rebuild() -> None:
    items = collect()
    save(LIB / "catalog.json", items)
    write_markdown(items)
    print(f"[catalog] {len(items)} models -> catalog.json, CATALOG.md")


def asset_id(text: str) -> str:
    m = re.search(r"(?:asset|library|catalog|models?)/(\d+)", text) or re.fullmatch(r"\s*(\d+)\s*", text) or re.search(r"(\d{6,})", text)
    if not m:
        raise SystemExit(f"couldn't find an asset id in {text!r}")
    return m.group(1)


def link(args: list[str]) -> None:
    if not args:
        raise SystemExit(__doc__)
    opts: dict[str, str] = {}
    rest = []
    i = 0
    while i < len(args):
        if args[i].startswith("--") and i + 1 < len(args):
            opts[args[i][2:]] = args[i + 1]
            i += 2
        else:
            rest.append(args[i])
            i += 1
    if not rest or "name" not in opts:
        raise SystemExit("usage: catalog.py link <id or URL> --name <Name> [--category C] [--from Game] [--owner Owner] [--tags a,b] [--notes ...]")
    entry = {
        "name": opts["name"],
        "assetId": asset_id(rest[0]),
        "category": opts.get("category", "Other"),
        "from": opts.get("from", ""),
        "owner": opts.get("owner", ""),
        "tags": [t.strip() for t in opts.get("tags", "").split(",") if t.strip()],
        "notes": opts.get("notes", ""),
    }
    links = [x for x in load(LINKS, []) if x["name"] != entry["name"]]
    links.append(entry)
    links.sort(key=lambda x: (x.get("category", ""), x["name"]))
    save(LINKS, links)
    print(f"[link] {entry['name']} -> asset {entry['assetId']}")
    rebuild()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1 and sys.argv[1] == "link":
        link(sys.argv[2:])
    elif len(sys.argv) == 1 or sys.argv[1] == "catalog":
        rebuild()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
