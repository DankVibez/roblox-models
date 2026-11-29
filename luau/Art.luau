--!strict
-- Builds the Blender models (art/blender/models.py) in the game. Each piece of a model is a
-- MeshPart made from its uploaded mesh, with a real Roblox material and colour (see ArtData).
-- Art.build returns nil when a model isn't uploaded yet or a mesh fails to load, so callers keep
-- their graybox parts.

local AssetService = game:GetService("AssetService")

local ArtData = require(script.Parent:WaitForChild("ArtData"))

export type Piece = ArtData.Piece

local Art = {}

local FIDELITY = {
	Box = Enum.CollisionFidelity.Box,
	Hull = Enum.CollisionFidelity.Hull,
	Default = Enum.CollisionFidelity.Default,
	Precise = Enum.CollisionFidelity.PreciseConvexDecomposition, -- ground you walk on (hub_terrain.py)
	None = Enum.CollisionFidelity.Box,
}

-- Roblox's importer brings Blender meshes in turned 180° around the vertical axis (the model's front
-- ends up facing +Z). Turning every piece back makes models face -Z (their LookVector) as designed.
local IMPORT_TURN = CFrame.Angles(0, math.pi, 0)

local templates: { [string]: MeshPart | false } = {}
local loading: { [string]: boolean } = {}

local function createMeshPart(meshId: string, fidelity: Enum.CollisionFidelity): MeshPart
	local options = { CollisionFidelity = fidelity, RenderFidelity = Enum.RenderFidelity.Automatic }
	local ok, part = pcall(function()
		return (AssetService :: any):CreateMeshPartAsync(Content.fromUri(meshId), options)
	end)
	if ok then
		return part
	end
	-- older signature took the id string
	return (AssetService :: any):CreateMeshPartAsync(meshId, options)
end

-- One loaded MeshPart per mesh (and collision setting); every placement clones it.
local function template(piece: Piece): MeshPart?
	local key = piece.MeshId .. "|" .. piece.Collide
	while loading[key] do
		task.wait()
	end
	local cached = templates[key]
	if cached ~= nil then
		return if cached then cached else nil
	end
	loading[key] = true
	local ok, result = pcall(createMeshPart, piece.MeshId, FIDELITY[piece.Collide] or Enum.CollisionFidelity.Box)
	loading[key] = nil
	if ok and result then
		templates[key] = result
		return result
	end
	warn(`[Art] couldn't load {piece.Name} ({piece.MeshId}):`, result)
	templates[key] = false
	return nil
end

function Art.has(name: string): boolean
	return ArtData[name] ~= nil
end

-- Loads every mesh of these models up front, in parallel, so building them later doesn't stall.
function Art.preload(names: { string })
	local pending = 0
	for _, name in names do
		for _, piece in ArtData[name] or {} do
			pending += 1
			task.spawn(function()
				template(piece)
				pending -= 1
			end)
		end
	end
	while pending > 0 do
		task.wait()
	end
end

-- Builds a model with its pivot (bottom centre for props, the grip for weapons) at `pivot`.
-- Pieces come back anchored; weapons unanchor and weld them.
function Art.build(name: string, pivot: CFrame, parent: Instance?, scale: number?): Model?
	local pieces = ArtData[name]
	if not pieces then
		return nil
	end
	local s = scale or 1
	local model = Instance.new("Model")
	model.Name = name
	for _, piece in pieces do
		local t = template(piece)
		if not t then
			model:Destroy()
			return nil
		end
		local part = t:Clone()
		part.Name = piece.Name
		part.Size = piece.Size * s
		part.CFrame = pivot * CFrame.new(piece.Offset * s) * IMPORT_TURN
		part.Anchored = true
		part.Material = piece.Material
		part.Color = piece.Color
		if piece.Variant then
			part.MaterialVariant = piece.Variant
		end
		part.Transparency = piece.Transparency or 0
		part.CanCollide = piece.Collide ~= "None"
		part.CanQuery = piece.Collide ~= "None"
		part.CanTouch = false
		if piece.Material == Enum.Material.Neon then
			part.CastShadow = false
		end
		if piece.Light then
			local light = Instance.new("PointLight")
			light.Range = piece.Light.Range
			light.Brightness = piece.Light.Brightness
			light.Color = piece.Color
			light.Shadows = false
			light.Parent = part
		end
		part.Parent = model
	end
	model.WorldPivot = pivot
	if parent then
		model.Parent = parent
	end
	return model
end

-- Fits an armor model (one item on one body part, see art/blender/armor.py) to a character's body
-- part and welds it on. Each piece is stretched per axis by how this body part's size compares
-- with the standard R15 part it was modelled on, so armor fits small, default and tall avatars.
-- Returns the pieces, or nil when the model isn't imported yet or a mesh fails to load.
function Art.attach(name: string, bodyPart: BasePart, parent: Instance): { MeshPart }?
	local pieces = ArtData[name]
	if not pieces then
		return nil
	end
	local made: { MeshPart } = {}
	for _, piece in pieces do
		local t = template(piece)
		if not t then
			for _, p in made do
				p:Destroy()
			end
			return nil
		end
		local scale = if piece.Ref then bodyPart.Size / piece.Ref else Vector3.one
		local part = t:Clone()
		part.Name = piece.Name
		part.Size = piece.Size * scale
		part.Material = piece.Material
		part.Color = piece.Color
		if piece.Variant then
			part.MaterialVariant = piece.Variant
		end
		part.Transparency = piece.Transparency or 0
		part.Anchored = false
		part.CanCollide = false
		part.CanQuery = false
		part.CanTouch = false
		part.Massless = true
		local offset = CFrame.new(piece.Offset * scale) * IMPORT_TURN
		part.CFrame = bodyPart.CFrame * offset
		local weld = Instance.new("Weld")
		weld.Part0 = bodyPart
		weld.Part1 = part
		weld.C0 = offset
		weld.Parent = part
		part.Parent = parent
		table.insert(made, part)
	end
	return made
end

return Art
