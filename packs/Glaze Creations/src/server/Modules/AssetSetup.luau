--!strict
-- Studio tool (T-110, T-131): turns the meshes of a Blender batch, imported with Home > Import 3D, into templates in
-- ReplicatedStorage.Assets. The game never runs this; you run it in Studio's command bar in edit mode:
--
--   require(game.ServerScriptService.Server.Modules.AssetSetup:Clone()).Run("Floor1MobsA")
--   require(game.ServerScriptService.Server.Modules.AssetSetup:Clone()).ApplyToMap()
--
-- Run(batch) reads AssetManifests/<batch> (written by tools/blender/glazelib.py: what every mesh is, its colour,
-- material and bone, and each rig's joints), finds the imported MeshParts by name anywhere in Workspace, works out how
-- the importer turned and scaled them, and builds every model of the batch:
--   * Enemies and NPCs (Assets.Enemies / Assets.Npcs): a HumanoidRootPart (pivot at the feet), a Humanoid with an
--     Animator, an invisible box Part per bone joined by Motor6Ds named after the bones (CreatureAnimator moves them),
--     and the visible meshes welded to their bones inside a "Visual" folder. Attributes Rig and Height.
--   * Weapons (Assets.Weapons): an invisible Handle at the grip with a Grip attachment, +Y along the blade.
--   * Props (Assets.Props): anchored parts, PrimaryPart "Base" (or the first part), pivot at the bottom.
--   * Buildings and decor (ServerStorage.Assets.Buildings / Decor): anchored meshes that do not collide, invisible
--     collision Parts from the manifest, PrimaryPart "Pivot" at the centre of the footprint at ground level.
--   * Colour variants (Recolors) are copies with some parts recoloured.
-- Templates with the same names are replaced. The imported model is deleted once everything was found.
--
-- ApplyToMap() swaps the grey-box pieces in Workspace for the new models, keeping their tags and attributes:
-- waystones, the Floor gate, NPCs (by NpcId) and training dummies.

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local ServerStorage = game:GetService("ServerStorage")
local Workspace = game:GetService("Workspace")

type Vec = { number }
type PartSpec = {
	Name: string,
	Mesh: string,
	Color: Vec,
	Material: string,
	Center: Vec,
	Size: Vec,
	Bone: string?,
	Transparency: number?,
	Reflectance: number?,
	Collide: boolean?,
	Glow: { range: number?, brightness: number? }?,
}
type BoneSpec = { Name: string, Parent: string, Pivot: Vec }
type ModelSpec = {
	Kind: string,
	Folder: string,
	Origin: Vec,
	Size: Vec,
	Rig: string?,
	HipHeight: number?,
	RootSize: Vec?,
	Bones: { BoneSpec }?,
	Parts: { PartSpec },
	Recolors: { [string]: { Colors: { [string]: Vec } } }?,
	-- "ServerStorage" for buildings and decor (only used to build the map), else ReplicatedStorage.
	Storage: string?,
	Colliders: { { Shape: string, Center: Vec, Size: Vec, Rot: { number } } }?,
	Spots: { [string]: { Position: Vec, Facing: number } }?,
}
type Manifest = { Batch: string, Models: { [string]: ModelSpec } }

local AssetSetup = {}

local function vec(v: Vec): Vector3
	return Vector3.new(v[1], v[2], v[3])
end

local function color(v: Vec): Color3
	return Color3.fromRGB(v[1], v[2], v[3])
end

local function folder(parent: Instance, name: string): Instance
	local existing = parent:FindFirstChild(name)
	if existing then
		return existing
	end
	local made = Instance.new("Folder")
	made.Name = name
	made.Parent = parent
	return made
end

local function manifestFor(batch: string): Manifest
	local modules = ServerScriptService:WaitForChild("Server"):WaitForChild("Modules")
	local manifests = modules:FindFirstChild("AssetManifests")
	local module = if manifests then manifests:FindFirstChild(batch) else nil
	if not module or not module:IsA("ModuleScript") then
		error(`[AssetSetup] No manifest AssetManifests.{batch}. Is Rojo connected, and did the Blender script run?`)
	end
	-- A fresh copy, so a manifest Rojo just updated isn't served from require's cache.
	return require(module:Clone()) :: any
end

-- The 24 ways to turn axes onto axes.
local function axisRotations(): { CFrame }
	local axes = { Vector3.xAxis, -Vector3.xAxis, Vector3.yAxis, -Vector3.yAxis, Vector3.zAxis, -Vector3.zAxis }
	local out = {}
	for _, x in axes do
		for _, y in axes do
			if math.abs(x:Dot(y)) < 0.5 then
				table.insert(out, CFrame.fromMatrix(Vector3.zero, x, y, x:Cross(y)))
			end
		end
	end
	return out
end

-- Which turn and scale take the imported mesh centres onto the manifest's (the importer can bring meshes in lying on
-- their side and at a different scale). Returns the rotation, the scale and the average leftover error in studs.
local function fit(matches: { { imported: Vector3, wanted: Vector3 } }): (CFrame, number, number)
	local ci, cw = Vector3.zero, Vector3.zero
	for _, pair in matches do
		ci += pair.imported
		cw += pair.wanted
	end
	ci /= #matches
	cw /= #matches
	local best, bestScale, bestError = CFrame.identity, 1, math.huge
	for _, rotation in axisRotations() do
		local dot, squared = 0, 0
		for _, pair in matches do
			local p = rotation:VectorToWorldSpace(pair.imported - ci)
			dot += p:Dot(pair.wanted - cw)
			squared += p:Dot(p)
		end
		local scale = if squared > 1e-9 then dot / squared else 1
		local err = 0
		for _, pair in matches do
			local p = rotation:VectorToWorldSpace(pair.imported - ci) * scale
			err += (p - (pair.wanted - cw)).Magnitude
		end
		if scale > 0 and err < bestError then
			best, bestScale, bestError = rotation, scale, err
		end
	end
	return best, bestScale, bestError / #matches
end

local function abs3(v: Vector3): Vector3
	return Vector3.new(math.abs(v.X), math.abs(v.Y), math.abs(v.Z))
end

local function material(name: string): Enum.Material
	local ok, value = pcall(function()
		return (Enum.Material :: any)[name]
	end)
	return if ok and value then value else Enum.Material.SmoothPlastic
end

-- One visible mesh, placed in model space (the model stands on y = 0 with its origin at x = z = 0).
local function placeMesh(source: MeshPart, spec: PartSpec, origin: Vector3, rotation: CFrame): MeshPart
	local mesh = source:Clone()
	for _, child in mesh:GetChildren() do
		child:Destroy() -- importer leftovers (SurfaceAppearance, attachments, welds)
	end
	local turned = rotation * source.CFrame.Rotation
	local worldSize = vec(spec.Size)
	mesh.CFrame = CFrame.new(vec(spec.Center) - origin) * turned
	mesh.Size = abs3(turned:VectorToObjectSpace(worldSize))
	mesh.Name = spec.Name
	mesh.TextureID = ""
	mesh.Color = color(spec.Color)
	mesh.Material = material(spec.Material)
	mesh.Transparency = spec.Transparency or 0
	mesh.Reflectance = spec.Reflectance or 0
	mesh.CanCollide = spec.Collide == true
	mesh.CanQuery = spec.Collide == true
	mesh.CanTouch = false
	mesh.CastShadow = spec.Material ~= "Neon" and spec.Material ~= "ForceField"
	mesh.CollisionFidelity = Enum.CollisionFidelity.Box
	mesh.Anchored = true
	if spec.Glow then
		local light = Instance.new("PointLight")
		light.Color = mesh.Color
		light.Range = spec.Glow.range or 12
		light.Brightness = spec.Glow.brightness or 1.5
		light.Shadows = false
		light.Parent = mesh
	end
	return mesh
end

local function invisiblePart(name: string, size: Vector3, cframe: CFrame): Part
	local part = Instance.new("Part")
	part.Name = name
	part.Size = size
	part.CFrame = cframe
	part.Transparency = 1
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.CastShadow = false
	part.Massless = true
	part.TopSurface = Enum.SurfaceType.Smooth
	part.BottomSurface = Enum.SurfaceType.Smooth
	return part
end

local function weld(part0: BasePart, part1: BasePart)
	local joint = Instance.new("Weld")
	joint.Name = "MeshWeld"
	joint.Part0 = part0
	joint.Part1 = part1
	joint.C0 = part0.CFrame:ToObjectSpace(part1.CFrame)
	joint.Parent = part1
end

-- Rigged models: bones, joints, a root and a Humanoid (T-131).
local function buildRig(model: Model, spec: ModelSpec, meshes: { [string]: { MeshPart } }, origin: Vector3)
	local bones = spec.Bones or {}
	local hip = spec.HipHeight or 1
	local size = vec(spec.Size)
	local rootSize = if spec.RootSize
		then vec(spec.RootSize)
		else Vector3.new(
			math.max(1, size.X * 0.5),
			math.max(1, math.min(2, size.Y - hip)),
			math.max(1, size.Z * 0.5)
		)
	local rootPivot = if bones[1] then vec(bones[1].Pivot) - origin else Vector3.new(0, hip, 0)

	local root = invisiblePart("HumanoidRootPart", rootSize, CFrame.new(rootPivot.X, hip + rootSize.Y / 2, rootPivot.Z))
	root.CanCollide = true
	root.CanQuery = true
	root.Massless = false
	-- The pivot sits at the feet, so PivotTo puts the model on the ground whatever its size.
	root.PivotOffset = CFrame.new(0, -(hip + rootSize.Y / 2), 0)
	root.Parent = model
	model.PrimaryPart = root

	local boneParts: { [string]: BasePart } = {}
	for _, bone in bones do
		local pivot = vec(bone.Pivot) - origin
		local lo, hi = Vector3.one * math.huge, -Vector3.one * math.huge
		for _, mesh in meshes[bone.Name] or {} do
			local half = mesh.CFrame:VectorToWorldSpace(mesh.Size / 2)
			half = abs3(half)
			lo = lo:Min(mesh.Position - half)
			hi = hi:Max(mesh.Position + half)
		end
		local box = if lo.X < math.huge
			then invisiblePart(bone.Name, (hi - lo):Max(Vector3.one * 0.4), CFrame.new((lo + hi) / 2))
			else invisiblePart(bone.Name, Vector3.one * 0.4, CFrame.new(pivot))
		-- Bone boxes are what hitboxes find.
		box.CanQuery = true
		box.Parent = model
		boneParts[bone.Name] = box
	end
	for _, bone in bones do
		local part1 = boneParts[bone.Name]
		local part0 = if bone.Parent ~= "" then boneParts[bone.Parent] else root
		local pivot = CFrame.new(vec(bone.Pivot) - origin)
		local joint = Instance.new("Motor6D")
		joint.Name = bone.Name
		joint.Part0 = part0 or root
		joint.Part1 = part1
		joint.C0 = (part0 or root).CFrame:ToObjectSpace(pivot)
		joint.C1 = part1.CFrame:ToObjectSpace(pivot)
		joint.Parent = part1
		for _, mesh in meshes[bone.Name] or {} do
			weld(part1, mesh)
		end
	end

	local humanoid = Instance.new("Humanoid")
	humanoid.RigType = Enum.HumanoidRigType.R15
	humanoid.HipHeight = hip
	humanoid.AutomaticScalingEnabled = false
	humanoid.BreakJointsOnDeath = false
	humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
	humanoid.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
	Instance.new("Animator").Parent = humanoid
	humanoid.Parent = model

	for _, part in model:GetDescendants() do
		if part:IsA("BasePart") then
			part.Anchored = false
			if part ~= root then
				part.Massless = true
				part.CanCollide = false
			end
		end
	end
	if spec.Kind == "Npc" then
		root.Anchored = true
	end
	model:SetAttribute("Rig", spec.Rig)
	model:SetAttribute("Height", size.Y)
end

local function buildWeapon(model: Model, visual: { MeshPart })
	-- "Handle" is reserved for the grip part below (T-136: a mesh with that name hid the Rusty Knife).
	for _, mesh in visual do
		if mesh.Name == "Handle" then
			mesh.Name = "HandleMesh"
		end
	end
	local handle = invisiblePart("Handle", Vector3.new(0.3, 1, 0.3), CFrame.identity)
	handle.Anchored = true
	local grip = Instance.new("Attachment")
	grip.Name = "Grip"
	grip.Parent = handle
	handle.Parent = model
	model.PrimaryPart = handle
	for _, mesh in visual do
		mesh.Massless = true
		local joint = Instance.new("WeldConstraint")
		joint.Part0 = handle
		joint.Part1 = mesh
		joint.Parent = mesh
	end
end

-- Buildings and decor (T-123..T-125): anchored meshes that don't collide, invisible collision Parts from the
-- manifest's Colliders, and an invisible "Pivot" part at the model's origin (the centre of its footprint at ground
-- level, facing the way its front door faces) as the PrimaryPart, so layout scripts can PivotTo them.
local function buildStatic(model: Model, spec: ModelSpec, origin: Vector3)
	local pivot = invisiblePart("Pivot", Vector3.one, CFrame.identity)
	pivot.Anchored = true
	pivot.Massless = false
	pivot.Parent = model
	model.PrimaryPart = pivot
	-- Named spots (a shopkeeper's place, a counter, a throne) as attachments on the pivot. Facing 0 = the front.
	for name, s in spec.Spots or {} do
		local at = Instance.new("Attachment")
		at.Name = name
		at.CFrame = CFrame.new(vec(s.Position) - origin) * CFrame.Angles(0, math.rad(s.Facing), 0)
		at.Parent = pivot
	end
	for _, col in spec.Colliders or {} do
		local part: BasePart = if col.Shape == "Wedge" then Instance.new("WedgePart") else Instance.new("Part")
		local r = col.Rot
		local c = vec(col.Center) - origin
		part.Name = "Collider"
		part.Size = vec(col.Size)
		part.CFrame = CFrame.new(c.X, c.Y, c.Z, r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9])
		part.Transparency = 1
		part.Anchored = true
		part.CanCollide = true
		part.CanQuery = true
		part.CanTouch = false
		part.CastShadow = false
		part.TopSurface = Enum.SurfaceType.Smooth
		part.BottomSurface = Enum.SurfaceType.Smooth
		part.Parent = model
	end
end

local function buildProp(model: Model, visual: { MeshPart })
	local primary: BasePart? = nil
	for _, mesh in visual do
		if mesh.Name == "Base" then
			primary = mesh
		end
	end
	primary = primary or visual[1]
	if primary then
		model.PrimaryPart = primary
		primary.PivotOffset = primary.CFrame:ToObjectSpace(CFrame.identity)
	end
end

local function recolor(template: Model, name: string, colors: { [string]: Vec }): Model
	local copy = template:Clone()
	copy.Name = name
	for _, part in copy:GetDescendants() do
		local wanted = colors[part.Name]
		if wanted and part:IsA("BasePart") then
			part.Color = color(wanted)
			local light = part:FindFirstChildOfClass("PointLight")
			if light then
				light.Color = part.Color
			end
		end
	end
	return copy
end

-- Builds every model of a batch from its imported meshes. options.keep = true leaves the imported model in Workspace.
function AssetSetup.Run(batch: string, options: { keep: boolean? }?): { string }
	local manifest = manifestFor(batch)
	local wanted: { [string]: boolean } = {}
	for _, spec in manifest.Models do
		for _, part in spec.Parts do
			wanted[part.Mesh] = true
		end
	end

	-- Find the imported meshes (the importer names them after the Blender objects).
	local found: { [string]: MeshPart } = {}
	local containers: { [Instance]: boolean } = {}
	for _, descendant in Workspace:GetDescendants() do
		if descendant:IsA("MeshPart") and wanted[descendant.Name] and not found[descendant.Name] then
			found[descendant.Name] = descendant
			local top: Instance = descendant
			while top.Parent and top.Parent ~= Workspace do
				top = top.Parent
			end
			containers[top] = true
		end
	end

	local matches = {}
	local missing = {}
	for _, spec in manifest.Models do
		for _, part in spec.Parts do
			local mesh = found[part.Mesh]
			if mesh then
				table.insert(matches, { imported = mesh.Position, wanted = vec(part.Center) })
			else
				table.insert(missing, part.Mesh)
			end
		end
	end
	if #matches < 3 then
		error(`[AssetSetup] Found {#matches} of the {batch} meshes in Workspace. Import art/.../{batch}.fbx first.`)
	end
	local rotation, scale, err = fit(matches)
	print(
		string.format(
			"[AssetSetup] %s: %d meshes found, %d missing. Importer turn fixed, scale %.3f, fit error %.3f studs",
			batch,
			#matches,
			#missing,
			scale,
			err
		)
	)
	if err > 0.25 then
		warn("[AssetSetup] The meshes don't line up with the manifest well. Was the FBX re-exported after the import?")
	end

	local assets = folder(ReplicatedStorage, "Assets")
	local built: { string } = {}
	for modelName, spec in manifest.Models do
		local origin = vec(spec.Origin)
		local model = Instance.new("Model")
		model.Name = modelName
		local visualFolder = if spec.Rig then Instance.new("Folder") else nil
		if visualFolder then
			visualFolder.Name = "Visual"
			visualFolder.Parent = model
		end
		local byBone: { [string]: { MeshPart } } = {}
		local visual: { MeshPart } = {}
		for _, part in spec.Parts do
			local source = found[part.Mesh]
			if not source then
				continue
			end
			local mesh = placeMesh(source, part, origin, rotation)
			mesh.Parent = visualFolder or model
			table.insert(visual, mesh)
			if part.Bone then
				byBone[part.Bone] = byBone[part.Bone] or {}
				table.insert(byBone[part.Bone], mesh)
			end
		end
		if #visual == 0 then
			warn(`[AssetSetup] {modelName}: no meshes found, skipped`)
			model:Destroy()
			continue
		end
		if spec.Rig then
			buildRig(model, spec, byBone, origin)
		elseif spec.Kind == "Building" or spec.Kind == "Decor" then
			buildStatic(model, spec, origin)
		elseif spec.Kind == "Weapon" then
			buildWeapon(model, visual)
		else
			buildProp(model, visual)
		end

		local root = if spec.Storage == "ServerStorage" then folder(ServerStorage, "Assets") else assets
		local target = folder(root, spec.Folder)
		local old = target:FindFirstChild(modelName)
		if old then
			old:Destroy()
		end
		-- Simple manifest fields (Role, Tier, Enterable, Kind...) become attributes, so layout scripts can pick
		-- templates by what they are.
		for key, value in spec :: any do
			local kind = type(value)
			if (kind == "string" or kind == "number" or kind == "boolean") and key ~= "Folder" and key ~= "Storage" then
				model:SetAttribute(key, value)
			end
		end
		model.Parent = target
		table.insert(built, modelName)
		for variant, recolorSpec in spec.Recolors or {} do
			local copy = recolor(model, variant, recolorSpec.Colors)
			local previous = target:FindFirstChild(variant)
			if previous then
				previous:Destroy()
			end
			copy.Parent = target
			table.insert(built, variant)
		end
	end

	if #missing == 0 and not (options and options.keep) then
		for container in containers do
			container:Destroy()
		end
	elseif #missing > 0 then
		warn(`[AssetSetup] Missing meshes (left the import in Workspace): {table.concat(missing, ", ")}`)
	end
	table.sort(built)
	print(`[AssetSetup] {batch}: built {#built} templates: {table.concat(built, ", ")}`)
	return built
end

-- Map pieces --------------------------------------------------------------------------------------------------------

-- The bottom centre of a model, facing the way it faces, lifted onto the terrain if the old model was sunk into it
-- (terrain is voxels, so the real surface can sit a stud above where the grey box was put).
local function footing(model: Model): CFrame
	local cf, size = model:GetBoundingBox()
	local pivot = model:GetPivot()
	local look = Vector3.new(pivot.LookVector.X, 0, pivot.LookVector.Z)
	local at = cf.Position - Vector3.new(0, size.Y / 2, 0)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = { Workspace.Terrain }
	local hit = Workspace:Raycast(at + Vector3.new(0, 8, 0), Vector3.new(0, -16, 0), params)
	if hit and hit.Position.Y > at.Y then
		at = Vector3.new(at.X, hit.Position.Y, at.Z)
	end
	return if look.Magnitude > 1e-3 then CFrame.lookAt(at, at + look.Unit) else CFrame.new(at)
end

-- Empties `target` and fills it with a copy of `template`'s contents at `at` (keeping target's tags and attributes).
local function refill(target: Model, template: Model, at: CFrame)
	local copy = template:Clone()
	copy:PivotTo(at)
	for _, child in target:GetChildren() do
		child:Destroy()
	end
	local primaryName = if copy.PrimaryPart then copy.PrimaryPart.Name else nil
	for _, child in copy:GetChildren() do
		child.Parent = target
	end
	for name, value in copy:GetAttributes() do
		if target:GetAttribute(name) == nil then
			target:SetAttribute(name, value)
		end
	end
	if primaryName then
		target.PrimaryPart = target:FindFirstChild(primaryName) :: BasePart?
	end
	copy:Destroy()
end

local NPC_MODELS = { F1_Captain = "CaptainBrann", F1_Merchant = "Mira", F1_Scout = "ScoutPell" }

-- Swaps the grey-box waystones, Floor gate, NPCs and training dummies in Workspace for the Blender models.
function AssetSetup.ApplyToMap(): string
	local assets = ReplicatedStorage:FindFirstChild("Assets")
	local function template(folderName: string, name: string): Model?
		local f = if assets then assets:FindFirstChild(folderName) else nil
		local t = if f then f:FindFirstChild(name) else nil
		return if t and t:IsA("Model") then t else nil
	end
	local counts = { Waystone = 0, FloorGate = 0, Npc = 0, Dummy = 0 }

	local waystone = template("Props", "Waystone")
	for _, model in CollectionService:GetTagged("Waystone") do
		if waystone and model:IsA("Model") and model:IsDescendantOf(Workspace) then
			refill(model, waystone, footing(model))
			counts.Waystone += 1
		end
	end
	local gate = template("Props", "FloorGate")
	for _, model in CollectionService:GetTagged("FloorGate") do
		if gate and model:IsA("Model") and model:IsDescendantOf(Workspace) then
			refill(model, gate, footing(model))
			counts.FloorGate += 1
		end
	end
	for _, model in CollectionService:GetTagged("Npc") do
		local npcId = model:GetAttribute("NpcId")
		local name = if type(npcId) == "string" then (NPC_MODELS :: any)[npcId] else nil
		local npc = if name then template("Npcs", name) else nil
		if npc and model:IsA("Model") and model:IsDescendantOf(Workspace) then
			refill(model, npc, footing(model))
			counts.Npc += 1
		end
	end
	local dummy = template("Enemies", "TrainingDummy")
	local enemies = Workspace:FindFirstChild("Enemies")
	for _, model in if enemies then enemies:GetChildren() else {} do
		if dummy and model:IsA("Model") and model:GetAttribute("EnemyId") == "TrainingDummy" then
			refill(model, dummy, footing(model))
			counts.Dummy += 1
		end
	end
	local summary = string.format(
		"[AssetSetup] Map: %d waystones, %d Floor gates, %d NPCs, %d training dummies replaced",
		counts.Waystone,
		counts.FloorGate,
		counts.Npc,
		counts.Dummy
	)
	print(summary)
	return summary
end

return AssetSetup
