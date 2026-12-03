"""Blender models: code -> FBX -> Roblox meshes -> a game's ArtData.luau.

Run from a game's folder (or pass --game <folder>). The game's models.json says who owns its
uploads and where its ArtData goes; see the README.

  py -3.13 -I <lib>/tools/art.py build [Model ...]     run Blender: export/<Model>.fbx + manifest.json
  py -3.13 -I <lib>/tools/art.py preview               render the previews/ contact sheets
  py -3.13 -I <lib>/tools/art.py readback            after File > Import 3D of export/AllArt.fbx in
                                                       the game's Studio: record the mesh ids, then gen
  py -3.13 -I <lib>/tools/art.py ingest <readback.json>   the same, from a saved readback file
  py -3.13 -I <lib>/tools/art.py upload [Model ...]    upload over Open Cloud instead (needs export/
                                                       approved as an upload folder in Studio)
  py -3.13 -I <lib>/tools/art.py gen                   write the game's ArtData.luau

Mesh ids live in uploads/<owner>.json: Roblox only lets a game use meshes its own owner uploaded,
so each owner (a group, or a person) keeps its own list. Games with the same owner share it.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LIB / "tools"))

EXPORT = LIB / "export"
MANIFEST = EXPORT / "manifest.json"
UPLOADS = LIB / "uploads"
PREVIEWS = LIB / "previews"
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def save(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def game_config(game: Path) -> dict:
    cfg = load(game / "models.json")
    if not cfg:
        raise SystemExit(f"no models.json in {game} (run from a game's folder, or pass --game <folder>)")
    return cfg


def blender(script: str, *args: str) -> str:
    cmd = [str(BLENDER), "-b", "--factory-startup", "--python", str(LIB / "blender" / script), "--", *args]
    out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if out.returncode != 0 or "Traceback" in out.stdout + out.stderr:
        print(out.stdout[-3000:], out.stderr[-3000:])
        raise SystemExit("blender failed")
    return out.stdout


def build(names: list[str]) -> None:
    for line in blender("build.py", str(EXPORT), *names).splitlines():
        if line.startswith("[art]") or "Error" in line:
            print(line)


def categories() -> dict[str, str]:
    """Model name -> category, from CATEGORIES in blender/models.py (armor pieces are "Armor")."""
    import ast

    tree = ast.parse((LIB / "blender" / "models.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CATEGORIES" for t in node.targets):
            raw = ast.literal_eval(node.value)
            return {name: cat for cat, names in raw.items() for name in names}
    return {}


def preview() -> None:
    PREVIEWS.mkdir(exist_ok=True)
    cats = categories()
    by_cat: dict[str, list[str]] = {}
    for name in load(MANIFEST):
        cat = cats.get(name)
        if cat and cat not in ("Hidden", "NPCs"):
            by_cat.setdefault(cat, []).append(name)
    for cat, names in by_cat.items():
        out = PREVIEWS / f"{slug(cat)}.png"
        blender("preview.py", str(out), *names)
        print(f"[preview] {out.relative_to(LIB)} ({len(names)} models)")
    out = PREVIEWS / "armor.png"
    blender("armor_preview.py", str(out))
    print(f"[preview] {out.relative_to(LIB)}")
    out = PREVIEWS / "npcs.png"
    blender("npc_preview.py", str(out))
    print(f"[preview] {out.relative_to(LIB)}")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def parse_body(text: str) -> tuple[int, dict]:
    status = int(m.group(1)) if (m := re.search(r"(\d{3})", text)) else 0
    start = text.find("{")
    body = json.loads(text[start : text.rfind("}") + 1]) if start >= 0 else {}
    return status, body


READ_MESHES = r"""
local HttpService = game:GetService("HttpService")
local ok, container = pcall(function()
	return game:GetService("InsertService"):LoadAsset(%s)
end)
if not ok then
	return HttpService:JSONEncode({ error = tostring(container) })
end
local out = {}
for _, d in container:GetDescendants() do
	if d:IsA("MeshPart") then
		out[d.Name] = { meshId = d.MeshId, size = { d.Size.X, d.Size.Y, d.Size.Z } }
	end
end
container:Destroy()
return HttpService:JSONEncode({ meshes = out })
"""


def upload(cfg: dict, names: list[str]) -> None:
    from studio_client import StudioMCP

    manifest = load(MANIFEST)
    path = UPLOADS / f"{cfg['owner']}.json"
    assets = load(path)
    names = names or list(manifest)
    creator = cfg.get("creator") or {}
    mcp = StudioMCP(timeout=300)

    def invoke(method: str, endpoint: str, body: dict | None = None, files: list | None = None) -> tuple[int, dict]:
        args: dict = {"method": method, "endpoint": endpoint, "scopes": ["asset:read", "asset:write"]}
        if body is not None:
            args["body"] = json.dumps(body)
        if files:
            args["files"] = files
        text = mcp.call_raw("open_cloud_invoke", args)
        try:
            return parse_body(text)
        except (json.JSONDecodeError, ValueError):
            raise RuntimeError(f"unexpected response: {text[:800]}")

    try:
        for name in names:
            fbx = EXPORT / f"{name}.fbx"
            digest = hashlib.sha256(fbx.read_bytes()).hexdigest()[:16]
            known = assets.get(name, {})
            if known.get("hash") == digest and known.get("meshes"):
                continue
            request = {
                "request": {
                    "assetType": "Model",
                    "displayName": f"{name}",
                    "description": "From the roblox-models library",
                    "creationContext": {"creator": creator},
                }
            }
            status, body = invoke("POST", "/assets/v1/assets", request, [{"name": "fileContent", "path": str(fbx)}])
            if status >= 300 or "operationId" not in body and "path" not in body:
                raise RuntimeError(f"{name}: upload failed ({status}): {body}")
            op = body.get("operationId") or body["path"].split("/")[-1]
            asset_id = None
            for _ in range(60):
                status, body = invoke("GET", f"/assets/v1/operations/{op}")
                if body.get("done"):
                    if "error" in body:
                        raise RuntimeError(f"{name}: {body['error']}")
                    asset_id = body["response"]["assetId"]
                    break
                time.sleep(2)
            if not asset_id:
                raise RuntimeError(f"{name}: upload never finished (operation {op})")
            meshes = {}
            for _ in range(20):
                result = json.loads(mcp.luau(READ_MESHES % asset_id))
                meshes = result.get("meshes") or {}
                if meshes:
                    break
                print(f"  {name}: waiting for the asset to load ({result.get('error', 'no meshes yet')})")
                time.sleep(3)
            if not meshes:
                raise RuntimeError(f"{name}: uploaded as {asset_id} but couldn't read its meshes")
            assets[name] = {"hash": digest, "assetId": str(asset_id), "meshes": {k: v["meshId"] for k, v in meshes.items()}, "importedSize": {k: v["size"] for k, v in meshes.items()}}
            save(path, assets)
            print(f"[upload] {name}: asset {asset_id}, {len(meshes)} meshes")
    finally:
        mcp.close()


def ingest(cfg: dict, readback_path: str) -> None:
    """Records mesh ids from a Studio 3D-import of export/AllArt.fbx (pieces named Model__Piece).
    The readback JSON is {"all": {name: {"meshId": ...}}}, read from the imported model in Studio."""
    data = json.loads(Path(readback_path).read_text(encoding="utf-8-sig"))
    path = UPLOADS / f"{cfg['owner']}.json"
    assets = load(path)
    found: dict[str, dict[str, str]] = {}
    for full, info in data["all"].items():
        model, _, piece = full.partition("__")
        found.setdefault(model, {})[piece] = info["meshId"]
    for model, meshes in found.items():
        fbx = EXPORT / f"{model}.fbx"
        digest = hashlib.sha256(fbx.read_bytes()).hexdigest()[:16] if fbx.exists() else ""
        assets[model] = {"hash": digest, "assetId": "studio-import", "meshes": meshes}
    save(path, assets)
    print(f"[ingest] {len(found)} models, {sum(len(m) for m in found.values())} meshes -> uploads/{cfg['owner']}.json")


READBACK = r"""
local HttpService = game:GetService("HttpService")
local root = workspace:FindFirstChild("AllArt")
if not root then
	return HttpService:JSONEncode({ error = "no workspace.AllArt: import export/AllArt.fbx first" })
end
local all = {}
for _, d in root:GetDescendants() do
	if d:IsA("MeshPart") and string.find(d.Name, "__", 1, true) then
		all[d.Name] = { meshId = d.MeshId }
	end
end
return HttpService:JSONEncode({ all = all })
"""


def readback(cfg: dict) -> None:
    from studio_client import StudioMCP

    mcp = StudioMCP()
    try:
        data = json.loads(mcp.luau(READBACK))
    finally:
        mcp.close()
    if "error" in data:
        raise SystemExit(data["error"])
    tmp = EXPORT / "readback.json"
    tmp.write_text(json.dumps(data), encoding="utf-8")
    ingest(cfg, str(tmp))


def luau_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(round(v, 4)) if isinstance(v, float) else str(v)
    if isinstance(v, str):
        return json.dumps(v)
    if v is None:
        return "nil"
    raise TypeError(v)


PART_CHARS = 150_000


def gen(cfg: dict, game: Path) -> None:
    manifest = load(MANIFEST)
    assets = load(UPLOADS / f"{cfg['owner']}.json")
    wanted = cfg.get("models")  # optional list of model names; default: every uploaded model
    out_path = game / cfg.get("artData", "src/ReplicatedStorage/Shared/ArtData.luau")
    lines = [
        "--!strict",
        "-- GENERATED by roblox-models/tools/art.py from its export/manifest.json and",
        f"-- uploads/{cfg['owner']}.json. Don't edit by hand: change the library's blender/ models and",
        "-- run `py -3.13 -I <lib>/tools/art.py build`, import, then `gen`.",
        "--",
        "-- Each model is a list of pieces (one MeshPart each). Offsets are from the model's pivot, which",
        "-- sits at the bottom centre. Sizes are in studs.",
        "",
        "export type Piece = {",
        "\tName: string,",
        "\tMeshId: string,",
        "\tSize: Vector3,",
        "\tOffset: Vector3,",
        "\tMaterial: Enum.Material,",
        "\tColor: Color3,",
        "\tCollide: string,",
        "\tVariant: string?,",
        "\tLight: { Range: number, Brightness: number }?,",
        "\tTransparency: number?,",
        "\tBone: string?, -- armor: the R15 body part it fits (Art.attach)",
        "\tRef: Vector3?, -- armor: the standard size of that body part it was modelled on",
        "}",
        "",
    ]
    models: list[str] = []  # each model's lines, joined
    for name in sorted(manifest):
        if wanted is not None and name not in wanted:
            continue
        meshes = assets.get(name, {}).get("meshes")
        if not meshes:
            continue
        block = [f"\t{name} = {{"]
        for p in manifest[name]["pieces"]:
            mesh_id = meshes.get(p["name"])
            if not mesh_id:
                print(f"warning: {name}.{p['name']} has no uploaded mesh; skipped")
                continue
            sx, sy, sz = p["size"]
            ox, oy, oz = p["offset"]
            r, g, b = p["color"]
            fields = [
                f"Name = {luau_value(p['name'])}",
                f"MeshId = {luau_value(mesh_id)}",
                f"Size = Vector3.new({sx}, {sy}, {sz})",
                f"Offset = Vector3.new({ox}, {oy}, {oz})",
                f"Material = Enum.Material.{p['material']}",
                f"Color = Color3.fromRGB({r}, {g}, {b})",
                f"Collide = {luau_value(p['collide'])}",
            ]
            if p.get("variant"):
                fields.append(f"Variant = {luau_value(p['variant'])}")
            if p.get("transparency"):
                fields.append(f"Transparency = {p['transparency']}")
            if p.get("bone"):
                rx, ry, rz = p["ref"]
                fields.append(f"Bone = {luau_value(p['bone'])}")
                fields.append(f"Ref = Vector3.new({rx}, {ry}, {rz})")
            if p.get("light"):
                fields.append(f"Light = {{ Range = {p['light']['range']}, Brightness = {p['light']['brightness']} }}")
            block.append("\t\t{ " + ", ".join(fields) + " },")
        block.append("\t},")
        models.append("\n".join(block))

    # Studio refuses to set a script's Source past 200,000 characters, so a game with many models gets
    # its data in parts (ArtData1, ArtData2...) next to ArtData, which puts them together.
    parts: list[list[str]] = [[]]
    size = 0
    for block in models:
        if size + len(block) > PART_CHARS and parts[-1]:
            parts.append([])
            size = 0
        parts[-1].append(block)
        size += len(block) + 1
    for old in out_path.parent.glob(f"{out_path.stem}*.luau"):
        if old.stem[len(out_path.stem):].isdigit():
            old.unlink()
    if len(parts) == 1:
        lines += ["return {", *parts[0], "} :: { [string]: { Piece } }"]
    else:
        lines.append("local all: { [string]: { Piece } } = {}")
        for i, blocks in enumerate(parts, 1):
            name = f"{out_path.stem}{i}"
            lines.append(f'for name, pieces in require(script.Parent:WaitForChild("{name}")) :: any do')
            lines += ["\tall[name] = pieces", "end"]
            text = ["--!strict", f"-- GENERATED: part {i} of {len(parts)} of {out_path.stem}, see there.", "", "return {", *blocks, "}"]
            out_path.with_name(f"{name}.luau").write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")
        lines += ["", "return all"]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"[gen] wrote {out_path}" + (f" and {len(parts)} parts" if len(parts) > 1 else ""))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    game = Path.cwd()
    if "--game" in args:
        i = args.index("--game")
        game = Path(args[i + 1]).resolve()
        del args[i : i + 2]
    cmd = args[0] if args else ""
    rest = args[1:]
    if cmd == "build":
        build(rest)
    elif cmd == "preview":
        preview()
    elif cmd == "upload":
        cfg = game_config(game)
        upload(cfg, rest)
        gen(cfg, game)
    elif cmd == "readback":
        cfg = game_config(game)
        readback(cfg)
        gen(cfg, game)
    elif cmd == "ingest":
        cfg = game_config(game)
        ingest(cfg, rest[0])
        gen(cfg, game)
    elif cmd == "gen":
        gen(game_config(game), game)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
