assert(game.PlaceId == 0, "wrong place")
-- M14 Part 5 (CM1 round 2): Edit-mode PREVIEW of the seller characters, LOCAL place only, never in Play. It poses a
-- character exactly as the game does: the same pose maths (ReplicatedStorage.HAC.Shared.CharacterPose, loaded from its
-- synced Source), the same motion modules (ReplicatedStorage.HAC.Client.<module>), the same assembly (Santa = his v1
-- model + the v2 piece of Assets.Characters.santa, Stall / Eggs dropped, x1.2 about his corner) and the same stands
-- (VendorStand_<id>; the v2 gardener at CharacterPose.GARDEN_OPEN; Santa at the street's SantaStand).
-- Everything it makes lives in Workspace.HAC_Preview; clear() removes it. Changes nothing else; never save with it.
--
--   local R = game.ServerStorage.HAC_Recipes
--   local P = loadstring(R.PreviewCharacters.Source)()
--   P.preview(id, clip, t, cframe?) -> Model   id = standard | premium | garden | santa; clip nil = rest (idle at 0);
--                                               cframe = the feet frame to use instead of the real stand
--   P.reindeer(id, clip, t, cframe?) -> Model  id = reindeer_a | reindeer_b, clip "nod" (SantaV2MotionData) or "idle"
--   P.info(model) -> { [piece] = {cf, scale, hidden, transparency} }
--   P.feet(id) -> CFrame                       the frame the game stands that character on
--   P.clear()

local RS = game:GetService("ReplicatedStorage")
local HAC = RS:WaitForChild("HAC")
local Pose = loadstring(HAC.Shared.CharacterPose.Source, "CharacterPose")()
local MODULE = { standard = "ShopkeepersV2MotionData", premium = "ShopkeepersV2MotionData", garden = "GardenerMotionData",
	santa = "SantaV2MotionData", reindeer_a = "SantaV2MotionData", reindeer_b = "SantaV2MotionData" }

local P = {}

-- a ModuleScript from its synced Source (no stale require cache); its own `require(script.Parent.X)` (the split
-- ShopkeepersV2MotionData index) loads the sibling the same way
local function loadModule(inst: Instance): any
	local fn = assert(loadstring((inst :: any).Source, inst.Name))
	setfenv(fn, setmetatable({ script = inst, require = loadModule }, { __index = getfenv() }))
	return fn()
end

local function data(name: string): any
	local m = HAC.Client:FindFirstChild(name)
	assert(m, "motion module " .. name .. " is not synced")
	return loadModule(m)
end

local function folder(): Folder
	local f = workspace:FindFirstChild("HAC_Preview")
	if not f then
		f = Instance.new("Folder")
		f.Name = "HAC_Preview"
		f.Parent = workspace
	end
	return f
end

function P.clear()
	local f = workspace:FindFirstChild("HAC_Preview")
	while f do
		f:Destroy()
		f = workspace:FindFirstChild("HAC_Preview")
	end
end

local function santaStand(): CFrame
	local spawn = workspace.HAC_World.Street.Santa.SantaSpawn
	return Pose.santaStand(spawn:GetAttribute("SantaStand"))
end

function P.feet(id: string): CFrame
	if id == "santa" then
		return santaStand()
	end
	if id == "garden" then
		local stand = workspace.HAC_World.Street.Garden.VendorStand_garden
		return stand.CFrame * Pose.GARDEN_OPEN -- the v2 gardener (the fallback copy stands on the stand itself)
	end
	local stand = workspace.HAC_World.Shop["VendorStand_" .. id]
	return stand.CFrame * CFrame.new(0, -stand.Size.Y / 2, 0)
end

local function quiet(m: Instance)
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch = true, false, false, false
		end
	end
end

-- pose `m`'s Anim parts: vals of clip at t, solved with opts; scaled pieces get mesh scale and hiding as in the game
local function apply(m: Model, d: any, clip: string?, t: number, opts: any, meshBase: { [string]: Vector3 })
	local vals, cfs, scales = {}, {}, {}
	Pose.values(d, clip, t, vals)
	Pose.solve(d, vals, opts, cfs, scales)
	local anim = m:FindFirstChild("Anim")
	for name, cf in cfs do
		local part = anim and anim:FindFirstChild(name)
		if part then
			part.CFrame = cf
			local mesh = part:FindFirstChildOfClass("SpecialMesh")
			if mesh then
				mesh.Scale = meshBase[name] * scales[name]
			end
			part.LocalTransparencyModifier = if Pose.hidden(scales[name]) then 1 else 0
			part:SetAttribute("PreviewScale", scales[name])
		end
	end
end

function P.preview(id: string, clip: string?, t: number?, cframe: CFrame?): Model
	local assets = HAC.Assets
	local mod = data(MODULE[id])
	local m: Model
	local d, opts
	local meshBase = {}
	if id == "santa" then
		m = assets.Santa:Clone()
		local into = m.Anim
		for _, p in assets.Characters.santa.Anim:GetChildren() do
			if not into:FindFirstChild(p.Name) then
				p:Clone().Parent = into
			end
		end
		for _, n in { "Stall", "Eggs" } do -- the default layout drops the display stall (Santa.luau)
			local p = into:FindFirstChild(n)
			if p then
				p:Destroy()
			end
		end
		local S = Pose.SANTA.SCALE
		for _, p in m:GetDescendants() do
			if p:IsA("BasePart") then
				p.Size *= S
			elseif p:IsA("SpecialMesh") then
				p.Scale *= S
				p.Offset *= S
			end
		end
		d = Pose.mergeSanta(data("SantaMotionData"), mod.santa)
		local stand = cframe or santaStand()
		opts = { base = stand * CFrame.new(Pose.SANTA.AT * S), f = S, roots = { Stall = stand * CFrame.new(Pose.SANTA.AT * S) } }
		m.Name = "Preview_santa"
	else
		m = assets.Characters[id]:Clone()
		local f = Pose.scaleFor(m:GetAttribute("Height"), m:GetAttribute("GameHeight"))
		for _, p in m.Anim:GetChildren() do
			local mesh = p:FindFirstChildOfClass("SpecialMesh")
			if mesh then
				mesh.Scale *= f
			end
		end
		d = mod[id]
		opts = { base = cframe or P.feet(id), f = f }
		m.Name = "Preview_" .. id
		m:SetAttribute("Scale", f)
	end
	for _, p in m.Anim:GetChildren() do
		local mesh = p:FindFirstChildOfClass("SpecialMesh")
		if mesh then
			meshBase[p.Name] = mesh.Scale
		end
	end
	quiet(m)
	if m.PrimaryPart then
		m.PrimaryPart.CFrame = opts.base * CFrame.new(0, 0.1, 0)
	end
	apply(m, d, if clip then clip elseif d.clips.idle then "idle" else nil, t or 0, opts, meshBase)
	m:SetAttribute("Clip", clip or "rest")
	m:SetAttribute("T", t or 0)
	m.Parent = folder()
	return m
end

-- M15 PB SK2: the v3 vendor kit (Assets.CharactersV3.<id> + its own motion index, as Vendors.luau / Santa.luau use them):
-- P.previewV3(id, clip, t, cframe?) -> Model, id = standard | premium | garden | santa. The figure is shown at f =
-- GameHeight / Height (1.0 for all four); the gardener at GARDEN_OPEN, Santa at his standing point (no x1.2: his v3 model
-- is authored at 6.70), the Egg Shop pair on their stands.
local V3_MODULE = { standard = "VendorsV3MotionData", premium = "VendorsV3MotionDataPremium",
	garden = "VendorsV3MotionDataGarden", santa = "VendorsV3MotionDataSanta" }
function P.previewV3(id: string, clip: string?, t: number?, cframe: CFrame?): Model
	local set = HAC.Assets:FindFirstChild("CharactersV3")
	local tpl = set and set:FindFirstChild(id)
	assert(tpl, "Assets.CharactersV3." .. id .. " is not imported")
	local d = data(assert(V3_MODULE[id], "no v3 module for " .. id))[id]
	local m = tpl:Clone()
	local f = Pose.scaleFor(m:GetAttribute("Height"), m:GetAttribute("GameHeight") or 6.7)
	local meshBase = {}
	for _, p in m.Anim:GetChildren() do
		local mesh = p:FindFirstChildOfClass("SpecialMesh")
		if mesh then
			mesh.Scale *= f
			meshBase[p.Name] = mesh.Scale
		end
	end
	local opts = { base = cframe or P.feet(id), f = f }
	m.Name = "PreviewV3_" .. id
	m:SetAttribute("Scale", f)
	quiet(m)
	if m.PrimaryPart then
		m.PrimaryPart.CFrame = opts.base * CFrame.new(0, 0.1, 0)
	end
	apply(m, d, if clip then clip elseif d.clips.idle then "idle" else nil, t or 0, opts, meshBase)
	m:SetAttribute("Clip", clip or "rest")
	m:SetAttribute("T", t or 0)
	m.Parent = folder()
	return m
end

function P.reindeer(id: string, clip: string?, t: number?, cframe: CFrame?): Model
	local row = Pose.REINDEER[id]
	local object = row[1]
	local tpl = HAC.Assets.SantaCorner[object]
	local m = tpl:Clone()
	m.Name = "Preview_" .. id
	local S = Pose.SANTA.SCALE
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Size *= S
		elseif p:IsA("SpecialMesh") then
			p.Scale *= S
			p.Offset *= S
		end
	end
	quiet(m)
	local corner = data("SantaCornerMotionData")
	local pieces = corner.pieces[object]
	local idle = corner.clips[object].idle
	local tracks, tt = idle, t or 0
	if clip == "nod" then
		local nod = data("SantaV2MotionData")[id].clips.nod
		-- the same conversion Santa.luau makes (offset keys -> the corner's absolute convention)
		local Plan = loadstring(HAC.Shared.CharacterPlan.Source, "CharacterPlan")()
		tracks = if Plan.isAbsoluteKeys(nod.tracks, pieces) then nod.tracks else Plan.toAbsolute(nod.tracks, pieces)
	end
	local stand = cframe or santaStand()
	local ocf = CFrame.new(row[2], 0, row[3]) * CFrame.Angles(0, math.rad(row[4]), 0)
	-- every part of the clone as placed (template parts in object space)
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.CFrame = Pose.place(stand, ocf * p.CFrame) -- the clone still holds the template's object-space CFrame
		end
	end
	local cfs, scales = {}, {}
	Pose.cornerSolve(pieces, tracks, tt, if clip == "nod" then idle else nil, cfs, scales)
	for name, cf in cfs do
		local part = m.Anim:FindFirstChild(name)
		if part then
			part.CFrame = Pose.place(stand, ocf * cf)
			local mesh = part:FindFirstChildOfClass("SpecialMesh")
			if mesh then
				mesh.Scale = scales[name] * S
			end
		end
	end
	m.Parent = folder()
	return m
end

function P.info(m: Model): any
	local out = {}
	for _, p in m.Anim:GetChildren() do
		if p:IsA("BasePart") then
			out[p.Name] = { cf = p.CFrame, scale = p:GetAttribute("PreviewScale"), hidden = p.LocalTransparencyModifier >= 1,
				transparency = p.Transparency }
		end
	end
	return out
end

return P
