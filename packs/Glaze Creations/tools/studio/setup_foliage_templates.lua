-- Turns the imported Floor 1 foliage (T-122) into templates in ReplicatedStorage.Assets.Foliage: OakTree, PineTree,
-- BirchTree and Bush. Run it right after importing art/Foliage/Floor1Foliage.fbx with Home > Import (the importer
-- puts a model called Floor1Foliage in Workspace; this script removes it when it's done). With no imported model it
-- rebuilds the existing templates instead, so it can also repair them.
--
-- Each template gets its colours, its target height and a pivot at the bottom centre. The importer can bring the
-- meshes in lying on their side (Blender is Z-up, Roblox is Y-up), so the script finds "up" from where the oak's
-- leaves sit relative to its trunk, snaps it to the nearest axis and stands everything upright. Trunks are solid with
-- box collisions; leaves don't collide and don't block aiming.
local RS = game:GetService("ReplicatedStorage")
local imported = workspace:FindFirstChild("Floor1Foliage")
local assets = RS:FindFirstChild("Assets") or Instance.new("Folder")
assets.Name = "Assets"
assets.Parent = RS
local folder = assets:FindFirstChild("Foliage") or Instance.new("Folder")
folder.Name = "Foliage"
folder.Parent = assets
local SPECS = {
	OakTree = { height = 26, trunk = Color3.fromRGB(104, 76, 52), leaves = Color3.fromRGB(86, 148, 60) },
	PineTree = { height = 32, trunk = Color3.fromRGB(92, 66, 46), leaves = Color3.fromRGB(50, 106, 64) },
	BirchTree = { height = 24, trunk = Color3.fromRGB(224, 220, 208), leaves = Color3.fromRGB(124, 174, 74) },
	Bush = { height = 4.5, leaves = Color3.fromRGB(78, 138, 58) },
}
-- Copies of the meshes for one model, named "Trunk" / "Leaves".
local function collect(name)
	local parts = {}
	if imported then
		for _, source in imported:GetDescendants() do
			if source:IsA("MeshPart") and string.sub(source.Name, 1, #name + 1) == name .. "_" then
				local p = source:Clone()
				p.Name = string.sub(source.Name, #name + 2)
				table.insert(parts, p)
			end
		end
	else
		local old = folder:FindFirstChild(name)
		for _, source in if old then old:GetChildren() else {} do
			if source:IsA("MeshPart") then
				table.insert(parts, source:Clone())
			end
		end
	end
	return parts
end
local sources = {}
for name in SPECS do
	sources[name] = collect(name)
end
-- Which way is up: from the oak's trunk to its leaves, snapped to the nearest axis.
local trunk, leaves
for _, p in sources.OakTree do
	if p.Name == "Trunk" then trunk = p elseif p.Name == "Leaves" then leaves = p end
end
if not trunk or not leaves then
	error("Need OakTree_Trunk and OakTree_Leaves: import art/Foliage/Floor1Foliage.fbx (Home > Import), then run this again")
end
local dir = leaves.Position - trunk.Position
local up = Vector3.yAxis
local best = -math.huge
for _, axis in { Vector3.xAxis, -Vector3.xAxis, Vector3.yAxis, -Vector3.yAxis, Vector3.zAxis, -Vector3.zAxis } do
	if dir:Dot(axis) > best then best, up = dir:Dot(axis), axis end
end
local fix = CFrame.new()
if up == -Vector3.yAxis then
	fix = CFrame.Angles(math.pi, 0, 0)
elseif up ~= Vector3.yAxis then
	fix = CFrame.fromAxisAngle(up:Cross(Vector3.yAxis).Unit, math.pi / 2)
end
local made = {}
for name, spec in SPECS do
	local parts = sources[name]
	if #parts == 0 then
		warn("[Foliage] no meshes for " .. name)
		continue
	end
	local old = folder:FindFirstChild(name)
	if old then old:Destroy() end
	local model = Instance.new("Model")
	model.Name = name
	for _, p in parts do
		local isTrunk = p.Name == "Trunk"
		for _, child in p:GetChildren() do
			child:Destroy() -- importer leftovers (SurfaceAppearance, attachments)
		end
		p.CFrame = fix * p.CFrame
		p.Anchored = true
		p.Color = if isTrunk then spec.trunk else spec.leaves
		p.Material = if isTrunk then Enum.Material.Wood else Enum.Material.SmoothPlastic
		p.CanCollide = isTrunk
		p.CanQuery = isTrunk
		p.CanTouch = false
		p.CollisionFidelity = Enum.CollisionFidelity.Box
		p.Parent = model
	end
	model.WorldPivot = CFrame.new() -- so the bounding box below lines up with the world axes
	local cf, size = model:GetBoundingBox()
	-- With a PrimaryPart, a model's pivot is that part's CFrame * PivotOffset (WorldPivot is ignored). The mesh's own
	-- axes are sideways, so the offset has to turn the pivot upright, or placing the tree tips it over again.
	local primary = model:FindFirstChild("Trunk") or model:FindFirstChild("Leaves")
	model.PrimaryPart = primary
	primary.PivotOffset = primary.CFrame:ToObjectSpace(CFrame.new(cf.Position - Vector3.new(0, size.Y / 2, 0)))
	model:ScaleTo(spec.height / size.Y)
	model:PivotTo(CFrame.new())
	model.Parent = folder
	local t, l = model:FindFirstChild("Trunk"), model:FindFirstChild("Leaves")
	local upright = not t or not l or l.Position.Y > t.Position.Y + 1
	table.insert(made, string.format("%s (%.1f tall%s)", name, spec.height, if upright then ", upright" else ", NOT UPRIGHT"))
end
if imported then
	imported:Destroy()
end
print(string.format("[Foliage] up was %s, fixed. Templates: %s", tostring(up), table.concat(made, ", ")))
