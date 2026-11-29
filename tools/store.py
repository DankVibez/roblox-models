"""Creator Store models: inserts the picks in store/store.json into a game's Studio, cleaned and
normalised, under ServerStorage.<folder> with the names the game uses.

  py -3.13 -I <lib>/tools/store.py      (from a game's folder, Studio in Edit mode)

The game's models.json lists them: "store": {"folder": "HubArt", "slots": {"Portal": "StonePortal"}},
where a slot can also be {"model": "StonePortal", "scale": 0.8} to override the scale.

Each model: every script removed, seats disabled, package links dropped, all parts anchored and
untouchable, scaled, and given a pivot at its bottom centre whose LookVector is the model's front.
Attributes: Size, AssetId, Credit, and DoorOffset for anything with beams (a portal's middle).
"fixes" in store.json turn on the per-model touch-ups below (blacksmithNoScenery, dimLights,
groundOnFloor, purpleGold).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LIB / "tools"))
from studio_client import StudioMCP  # noqa: E402

STORE = LIB / "store" / "store.json"


PREP = """
local FOLDER = ...
local holder = game.ServerStorage:FindFirstChild(FOLDER)
if holder then holder:Destroy() end
holder = Instance.new("Folder")
holder.Name = FOLDER
holder:SetAttribute("Note", "Creator Store models from the roblox-models library. Rebuilt by its tools/store.py.")
holder.Parent = game.ServerStorage
local raw = game.ServerStorage:FindFirstChild(FOLDER .. "Raw")
if raw then raw:Destroy() end
raw = Instance.new("Folder")
raw.Name = FOLDER .. "Raw"
raw.Parent = game.ServerStorage
return "ok"
"""

NORMALISE = r"""
local HttpService = game:GetService("HttpService")
local name, assetId, credit, fx, fy, fz, scale, fixList, FOLDER = ...
local fixes = {}
for _, f in fixList do fixes[f] = true end
local raw = game.ServerStorage[FOLDER .. "Raw"]:FindFirstChild(name)
-- straighten the asset's own pivot (as the staging row did), so "front" means what it looked like there
raw:PivotTo(CFrame.new(raw:GetPivot().Position))
local m = Instance.new("Model")
m.Name = name
for _, c in raw:GetChildren() do
	if not c:IsA("PackageLink") then
		c.Parent = m
	end
end
raw:Destroy()
local removed = {}
for _, d in m:GetDescendants() do
	if d:IsA("LuaSourceContainer") or d:IsA("Camera") or d:IsA("ProximityPrompt") or d:IsA("ClickDetector") then
		removed[d.ClassName] = (removed[d.ClassName] or 0) + 1
		d:Destroy()
	end
end
-- per-model touch-ups
for _, d in m:GetDescendants() do
	if d.Name == "AdGuiAdornee" then
		-- the portal template's blank ad screen
		d:Destroy()
	elseif fixes.blacksmithNoScenery and d:IsA("Model") and d.Parent and d.Parent.Parent == m then
		-- the smithy scene ships with its own trees (two big meshes) and fences (20 studs long);
		-- whatever game it goes in has its own
		local n = 0
		for _, x in d:GetDescendants() do
			if x:IsA("BasePart") then n += 1 end
		end
		local _, s = d:GetBoundingBox()
		if (n == 2 and s.Y > 20) or (n == 10 and math.max(s.X, s.Z) >= 19) then
			d:Destroy()
		end
	elseif fixes.purpleGold and d:IsA("BasePart") then
		-- an appraiser's pavilion: purple fabric canopy, gold finials, dark wooden poles
		local s = d.Size
		if s.X > 15 and s.Y > 10 then
			d.Color = Color3.fromRGB(104, 72, 150)
			d.Material = Enum.Material.Fabric
		elseif d.Name == "Meshes/dome" or (d.Material == Enum.Material.Sand and s.X < 1 and s.Y < 1.5) then
			d.Color = Color3.fromRGB(214, 172, 70)
			d.Material = Enum.Material.Foil
		elseif d.Material == Enum.Material.WoodPlanks and s.Y > 10 then
			d.Color = Color3.fromRGB(92, 64, 44)
			d.Material = Enum.Material.Wood
		end
	end
end
for _, d in m:GetDescendants() do
	if d:IsA("Seat") or d:IsA("VehicleSeat") then
		d.Disabled = true
	end
	if d:IsA("BasePart") then
		d.Anchored = true
		d.CanTouch = false
	end
	if d:IsA("Light") then
		d.Shadows = false
		if fixes.dimLights then
			-- the smithy's furnace lights wash the whole plaza out; keep the glow close to it
			d.Brightness *= 0.3
			if d:IsA("PointLight") or d:IsA("SpotLight") then
				d.Range = math.min(d.Range, 14)
			end
		end
	end
end
-- pivot at the bottom centre, facing the model's front
local cf, size = m:GetBoundingBox()
local bottom = cf.Position - Vector3.new(0, size.Y / 2, 0)
if fixes.groundOnFloor then
	-- some of the smithy hangs below its floor, so stand it on the floor itself: the biggest level
	-- slab in its lower half (level, so the flat roof panels don't count)
	local floor, best = nil, 0
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") and d.Size.Y < 1.2 and d.Position.Y < cf.Position.Y and math.abs(d.CFrame.UpVector.Y) > 0.98 then
			local area = d.Size.X * d.Size.Z
			if area > best then
				floor, best = d, area
			end
		end
	end
	if floor then
		bottom = Vector3.new(bottom.X, floor.Position.Y - floor.Size.Y / 2, bottom.Z)
		m:SetAttribute("GroundedOn", floor:GetFullName() .. " " .. tostring(floor.Size))
	end
end
local front = Vector3.new(fx, fy, fz)
m.WorldPivot = CFrame.lookAt(bottom, bottom + front)
if scale ~= 1 then
	m:ScaleTo(scale)
end
m:PivotTo(CFrame.new(0, 0, 0))
local cf2, size2 = m:GetBoundingBox()
m:SetAttribute("Size", size2)
m:SetAttribute("AssetId", assetId)
m:SetAttribute("Credit", credit)
-- where the doorway is (for the portal: the centre of its beam effects), relative to the pivot
local sum, n = Vector3.zero, 0
for _, d in m:GetDescendants() do
	if d:IsA("Beam") and d.Attachment0 and d.Attachment1 then
		sum += (d.Attachment0.WorldPosition + d.Attachment1.WorldPosition) / 2
		n += 1
	end
end
if n > 0 then
	m:SetAttribute("DoorOffset", sum / n)
end
m.Parent = game.ServerStorage[FOLDER]
local r = {}
for k, v in removed do table.insert(r, k .. "=" .. v) end
return HttpService:JSONEncode({ name = name, size = string.format("%.1f x %.1f x %.1f", size2.X, size2.Y, size2.Z), removed = table.concat(r, ","), door = n > 0 and tostring(sum / n) or nil })
"""


def lua_args(*values) -> str:
    return ", ".join(json.dumps(v) if not isinstance(v, list) else "{" + ", ".join(json.dumps(x) for x in v) + "}" for v in values)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    game = Path(sys.argv[sys.argv.index("--game") + 1]).resolve() if "--game" in sys.argv else Path.cwd()
    cfg = json.loads((game / "models.json").read_text(encoding="utf-8-sig"))["store"]
    store = json.loads(STORE.read_text(encoding="utf-8-sig"))
    folder = cfg.get("folder", "StoreArt")
    mcp = StudioMCP(timeout=300)
    try:
        mcp.luau(PREP.replace("local FOLDER = ...", f"local FOLDER = {json.dumps(folder)}"))
        for slot, spec in cfg["slots"].items():
            spec = {"model": spec} if isinstance(spec, str) else spec
            pick = store[spec["model"]]
            scale = spec.get("scale", pick["scale"])
            credit = f"{pick['creator']} ({pick['title']})"
            mcp.call_raw("insert_asset", {"assetId": pick["assetId"], "assetName": slot, "assetType": "Model", "parentPath": f"game.ServerStorage.{folder}Raw"})
            fx, fy, fz = pick["front"]
            code = NORMALISE.replace(
                "local name, assetId, credit, fx, fy, fz, scale, fixList, FOLDER = ...",
                f"local name, assetId, credit, fx, fy, fz, scale, fixList, FOLDER = {lua_args(slot, pick['assetId'], credit)}, {fx}, {fy}, {fz}, {scale}, {lua_args(pick['fixes'])}, {json.dumps(folder)}",
            )
            print(json.loads(mcp.luau(code)))
        mcp.luau(f'local raw = game.ServerStorage:FindFirstChild({json.dumps(folder + "Raw")}) if raw then raw:Destroy() end return "ok"')
    finally:
        mcp.close()


if __name__ == "__main__":
    main()
