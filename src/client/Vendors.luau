--!nonstrict
-- M12 (B34, owner change 4, docs/m12/B34_vendors.md): the Egg Shop's vendor NPCs. One figure + one prompt per
-- Shared.Shop.EGG_SHOP vendor ("standard", "premium"), standing on HAC_World.Shop.VendorStand_<vendor>
-- (studio/BuildStreet.luau) behind the empty counter, above its nameplate. The prompt (chip = the Shop.VENDORS word,
-- button "Shop") opens ShopPanel.open(id, vendor): that seller's rows of the one shop panel (Shop.forVendor), in its
-- scrolling list. Nothing here knows any egg: a new egg is a Tuning.SHOP row and appears in its vendor's list.
-- CLIENT ONLY: cosmetic plus the prompts; nothing saved; buying is the same BuyEgg request as before.
--
-- ART SWITCH (one place): the figure is a clone of ReplicatedStorage.HAC.Assets.Shopkeepers.<vendor> when that template
-- exists (B35's shopkeepers_v1: studio/ImportShopkeepers.luau + ShopkeepersManifest.luau, the ImportSanta pattern: Anim
-- pieces resting at the model origin, front = -Z, attribute Height), else the stand-in built from parts below. The model's
-- attribute Art says which. Either way it is shown T.HEIGHT tall (R12-4 / R12-5: the avatar, about 6.7; shopkeepers_v1
-- is about 5.15, so x1.3): the template by SpecialMesh.Scale = f and its motion pivots / offsets times f (B35 section 3),
-- the stand-in as authored.
-- Motion (template only): ShopkeepersMotionData[vendor] idle (loop) and greet (once when the player walks within
-- T.GREET_IN, re-armed beyond T.GREET_REARM), sampled with HatchSequence.sample and posed with Santa's formula; only
-- while the camera is within T.POSE_RANGE; "Less motion" = the rest pose.
-- Prompt ids: "shop" for the first vendor (Standard Eggs sells the first egg: the tutorial's "shop" target, Hud's guide
-- arrow and every older "shop" reader keep working), "shop_<vendor>" for the others. Kind "shop" (pink) for all.
-- M13P2 B51: plus the Garden Stall's vendor ("garden", prompt "shop_garden"), wearing the Standard figure (T.FIGURE).
-- Started by Boards.start (guarded).
-- M14 P5 (CM1, docs/M14_PART5_CONTRACT.md section 5): the POSER left this file for src/client/CharacterMotion.luau (one
-- poser for every seller; rules in src/shared/CharacterPlan.luau). This file still builds each figure and owns its
-- prompt, then registers the figure there. Which figure (CharacterPlan.choose): the Part 5 art when BOTH
-- ReplicatedStorage.HAC.Assets.Characters.<vendor> and its motion module exist (ShopkeepersV2MotionData ids standard /
-- premium, GardenerMotionData id garden), else EXACTLY today's figure and motion (registered `legacy`: the v1 template
-- and ShopkeepersMotionData, the Garden Stall wearing the Standard figure), else the stand-in (never animated).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local ShopMod = require(HAC:WaitForChild("Shared"):WaitForChild("Shop"))

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local Prompts = require(Client:WaitForChild("Prompts"))
local ShopPanel = require(Client:WaitForChild("ShopPanel"))
local CharacterMotion = require(Client:WaitForChild("CharacterMotion"))
local Plan = CharacterMotion.Plan

local Vendors = {}

local T = {
	HEIGHT = 6.7, -- feet to head top: the avatar (R12-4: Santa and the player are about 6.7)
	GREET_IN = 12, -- studs (flat) from the stand: greet once
	GREET_REARM = 24,
	POSE_RANGE = Plan.RANGE, -- studs camera -> stand: pose only inside (CharacterMotion)
	PHASE = { premium = 2.9, garden = 1.3 }, -- idle clock offset so the vendors never move in step
	-- M13P2 B51: a vendor without its own figure wears another's (template, motion, stand-in colours)
	FIGURE = Plan.V1_FIGURE,
	-- M14 P5: the Part 5 motion module of each vendor (found by name; missing = today's figure)
	V2_MODULE = { standard = "ShopkeepersV2MotionData", premium = "ShopkeepersV2MotionData", garden = "GardenerMotionData" },
	-- M15 PB SK1: the v3 vendor kit (docs/m15/VN1_vendor_kit_standard.md): its motion module per vendor and its art in
	-- ReplicatedStorage.HAC.Assets.CharactersV3.<vendor>; BOTH present = v3, else exactly the v2 / v1 choice above
	-- M15 PB SK2: one index module per seller set (VN2 / VN3 exports, copied unedited; no name shared with the Standard's)
	V3_MODULE = { standard = "VendorsV3MotionData", premium = "VendorsV3MotionDataPremium", garden = "VendorsV3MotionDataGarden" },
	V3_FOLDER = "CharactersV3",
	-- M14 P5 round 2: the v2 gardener's feet in VendorStand_garden's frame (the stand faces the street, +Z in the world).
	-- World today: stand (-264, 0.4, -31.2) -> feet (-265.0, 0.0, -25.9): on the ground (y 0) between the booth's front
	-- (z -26.8; the awning's valance ends at z -27.1, bottom y 6.34) and the sidewalk (z -23), east of Tree6's canopy
	-- (x <= -267.3) and west of the crossing landing's line; her pot stand's front edge at z -23.03. See CM1 report round 2.
	GARDEN_OPEN = CharacterMotion.Pose.GARDEN_OPEN, -- one named constant, in src/shared/CharacterPose.luau
	-- stand-in colours per vendor (shirt, apron, cap); an unknown vendor gets the first
	STANDIN = {
		standard = { "#5E80AE", "#FFF6E8", "#3E5F8C" },
		premium = { "#73407F", "#E8B23A", "#4E2A58" },
	},
}
Vendors.T = T

local folder: Folder? = nil
local Motion: any = nil -- ShopkeepersMotionData (nil: rest pose only)
local built: { [string]: any } = {} -- [vendor] = {model, stand, i, id, feet, f, parts, motion, art}

local function promptId(i: number, vendor: string): string
	return if i == 1 then "shop" else "shop_" .. vendor
end

-- the stand-in: blocky shopkeeper in authored units (6.7 tall, feet at the origin, front = -Z)
local function standIn(vendor: string): Model
	local col = T.STANDIN[T.FIGURE[vendor] or vendor] or T.STANDIN[ShopMod.EGG_SHOP[1]]
	local shirt, apron, cap = Color3.fromHex(col[1]), Color3.fromHex(col[2]), Color3.fromHex(col[3])
	local skin, trousers, dark = Color3.fromHex("#FFC9A0"), Color3.fromHex("#4C505B"), Color3.fromHex("#2A2230")
	local m = Instance.new("Model")
	local function part(name: string, size: Vector3, at: Vector3, color: Color3, shape: Enum.PartType?)
		local p = Instance.new("Part")
		p.Name = name
		if shape then
			p.Shape = shape
		end
		p.Size = size
		p.CFrame = CFrame.new(at)
		p.Color = color
		p.Material = Enum.Material.SmoothPlastic
		p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
		p.Parent = m
	end
	part("LegL", Vector3.new(0.9, 2.6, 0.9), Vector3.new(-0.5, 1.3, 0), trousers)
	part("LegR", Vector3.new(0.9, 2.6, 0.9), Vector3.new(0.5, 1.3, 0), trousers)
	part("Torso", Vector3.new(2.0, 2.3, 1.0), Vector3.new(0, 3.75, 0), shirt)
	part("Apron", Vector3.new(1.6, 2.4, 0.12), Vector3.new(0, 3.3, -0.56), apron)
	part("ArmL", Vector3.new(0.8, 2.2, 0.8), Vector3.new(-1.42, 3.75, 0), shirt)
	part("ArmR", Vector3.new(0.8, 2.2, 0.8), Vector3.new(1.42, 3.75, 0), shirt)
	part("Head", Vector3.new(1.3, 1.3, 1.3), Vector3.new(0, 5.6, 0), skin)
	part("EyeL", Vector3.new(0.18, 0.18, 0.18), Vector3.new(-0.28, 5.7, -0.66), dark, Enum.PartType.Ball)
	part("EyeR", Vector3.new(0.18, 0.18, 0.18), Vector3.new(0.28, 5.7, -0.66), dark, Enum.PartType.Ball)
	part("Cap", Vector3.new(1.45, 0.45, 1.45), Vector3.new(0, 6.475, 0), cap)
	part("Brim", Vector3.new(1.45, 0.12, 0.5), Vector3.new(0, 6.3, -0.9), cap)
	m.WorldPivot = CFrame.identity
	return m
end

-- M14 P5: the v1 template of a figure id (Assets.Shopkeepers.<figure>), nil when missing
local function v1Template(figure: string): Instance?
	local assets = HAC:FindFirstChild("Assets")
	local set = assets and assets:FindFirstChild("Shopkeepers")
	local tpl = set and set:FindFirstChild(figure)
	return if tpl and tpl:IsA("Model") then tpl else nil
end

local function v2Motion(vendor: string): any
	local mod = CharacterMotion.motionModule(T.V2_MODULE[vendor] or "")
	local data = type(mod) == "table" and mod[vendor]
	return if type(data) == "table" and type(data.clips) == "table" then data else nil
end

-- M15 PB SK1: the v3 motion table and art template of a vendor (nil when missing: the v2 / v1 fallback)
local function v3Motion(vendor: string): any
	local name = T.V3_MODULE[vendor]
	local mod = name and CharacterMotion.motionModule(name)
	local data = type(mod) == "table" and mod[vendor]
	return if type(data) == "table" and type(data.clips) == "table" then data else nil
end
local function v3Template(vendor: string): Instance?
	local assets = HAC:FindFirstChild("Assets")
	local set = assets and assets:FindFirstChild(T.V3_FOLDER)
	local m = set and set:FindFirstChild(vendor)
	return if m and m:IsA("Model") then m else nil
end

local function build(i: number, vendor: string, stand: BasePart, force: boolean?)
	local old = built[vendor]
	if not force and old and old.model.Parent and (old.stand == stand or old.stand.CFrame == stand.CFrame) then
		old.stand = stand -- M14P2 W1: the same stand streamed out and back (a new instance at the same spot): keep the figure
		return
	end
	if old then
		CharacterMotion.unregister(vendor, old.model)
		old.model:Destroy()
	end
	-- feet on the stand's bottom face, facing where the stand looks (the plaza)
	local feet = stand.CFrame * CFrame.new(0, -stand.Size.Y / 2, 0)
	-- M14 P5: which figure (CharacterPlan.choose): the Part 5 art + motion, else today's v1 figure, else the stand-in
	local choice = Plan.choose(vendor, function(what: string, fig: string): boolean
		if what == "v3motion" then
			return v3Motion(fig) ~= nil
		elseif what == "v3asset" then
			return v3Template(fig) ~= nil
		elseif what == "v2motion" then
			return v2Motion(fig) ~= nil
		elseif what == "v2asset" then
			return CharacterMotion.asset(fig) ~= nil
		elseif what == "v1asset" then
			return v1Template(fig) ~= nil
		end
		return Motion ~= nil and type(Motion[fig]) == "table"
	end)
	local figure = choice.figure
	if vendor == "garden" and (choice.kind == "v2" or choice.kind == "v3") then
		-- M14 P5 round 2 (director, after RC2): HER OWN figure stands in the open in front of the booth's west part (under
		-- the awning her hat and face hid from street cameras); the fallback keeps today's stand exactly
		-- M15 PB SK2 (RC6 M2): her v3 figure stands there too (else she would stand on the stand inside the booth)
		feet = stand.CFrame * T.GARDEN_OPEN
	end
	local v3 = choice.kind == "v3"
	local tpl = if v3 then v3Template(vendor)
		elseif choice.kind == "v2" then CharacterMotion.asset(vendor)
		elseif choice.kind == "v1" then v1Template(figure)
		else nil
	local b: any = { stand = stand, feet = feet, f = 1, parts = {}, i = i, art = choice.kind }
	local m: Model
	if tpl then
		m = tpl:Clone()
		m:SetAttribute("Art", if v3 then "characters_v3" elseif choice.kind == "v2" then "characters" else "template")
		-- shown T.HEIGHT tall (R12-4); a v2 figure whose manifest gives gameHeight is shown that tall (the gardener: 6.03)
		-- (M15 PB SK1: `Height` is the head top the manifest names, never the bounding box: v3's bun rises above it)
		local h = tonumber(m:GetAttribute("Height"))
		b.shown = tonumber(m:GetAttribute("GameHeight")) or T.HEIGHT
		b.f = if h and h > 0 then CharacterMotion.Pose.scaleFor(h, b.shown) else 1
		-- M15 PB SK1: the model's real top (the manifest's `top`, v3: the bun at 7.19) for the shrug icon and the chip
		local top = tonumber(m:GetAttribute("Top"))
		b.top = if top then top * b.f else nil
		-- M15 PB SK1 (round 2): the idle's busy window from the manifest (attribute IdleBusy, ImportCharacters)
		local busy = m:GetAttribute("IdleBusy")
		b.busy = if typeof(busy) == "NumberRange" then { { t0 = busy.Min, t1 = busy.Max } } else nil
		local anim = m:FindFirstChild("Anim")
		for _, p in (anim and anim:GetChildren()) or {} do
			local mesh = p:FindFirstChildOfClass("SpecialMesh")
			if p:IsA("BasePart") and mesh then
				mesh.Scale *= b.f -- the vertices are in model space: scaling the mesh about the part origin = the feet
				b.parts[p.Name] = p
			end
		end
		b.motion = if v3 then v3Motion(vendor) elseif choice.kind == "v2" then v2Motion(vendor) elseif Motion then Motion[figure] else nil
	else
		m = standIn(vendor)
		m:SetAttribute("Art", "standin")
	end
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored, d.CanCollide, d.CanQuery, d.CanTouch = true, false, false, false
		end
	end
	m.Name = "Vendor_" .. vendor
	m:SetAttribute("Vendor", vendor)
	m:SetAttribute("Scale", b.f)
	m:PivotTo(feet)
	m.Parent = folder
	b.model = m
	b.id = promptId(i, vendor)
	built[vendor] = b
	if b.motion then
		-- M14 P5: posed by CharacterMotion (the v1 figure as `legacy`: exactly today's motion)
		CharacterMotion.register(vendor, {
			model = m, parts = b.parts, data = b.motion, base = feet, f = b.f, legacy = not (v3 or choice.kind == "v2"),
			kind = choice.kind .. ":" .. figure, phase = T.PHASE[vendor] or 0, greetIn = T.GREET_IN, greetRearm = T.GREET_REARM,
			-- r3 (QA Q6 MAJOR 1): `top` = the head / hat top at rest = the model's height as shown (Height x f; the
			-- premium's top hat and the gardener's straw hat are inside it); the icon sits just above it
			-- M15 PB SK1: or the model's `Top` attribute when it has one (v3: the bun above the 6.70 head top)
			center = feet.Position, top = feet.Position + Vector3.new(0, b.top or b.shown or T.HEIGHT, 0),
			iconPart = m.PrimaryPart or b.parts.Body,
			busy = if v3 then b.busy else nil,
		})
	end
	local id, title = b.id, ShopMod.VENDORS[vendor] or vendor
	Prompts.register(id, {
		kind = "shop", -- the Egg Shop's prompt kind (pink button); ShopPanel.open(nil, vendor) finds the last "shop" prompt
		-- the chip (the vendor's word) above the head, the button beside the body (Santa's pattern)
		anchor = function(): Vector3?
			return feet.Position + Vector3.new(0, (b.top or b.shown or T.HEIGHT) + 0.4, 0) -- M15 PB SK1: above the bun
		end,
		sideAnchor = function(): Vector3?
			local cam = Workspace.CurrentCamera
			return if cam then feet.Position + Vector3.new(0, (b.shown or T.HEIGHT) * 0.55, 0) + cam.CFrame.RightVector * 2.2 else nil
		end,
		getState = function(): any
			return { status = title, action = "Shop", icon = "shop", enabled = true, target = id }
		end,
		onActivate = UI.debounce(function()
			local ok, e = pcall(ShopPanel.open, id, vendor)
			if not ok then
				warn("[HAC] Vendors: ShopPanel.open: " .. tostring(e))
			end
		end, 0.5),
	})
end

-- M14P2 W1: fn(child) for `name` under `parent` now (if there) and every time one is added later (stream-in); each
-- (parent, name) pair is listened to once
local listening: { [Instance]: { [string]: boolean } } = setmetatable({}, { __mode = "k" }) :: any
local function whenChild(parent: Instance, name: string, fn: (Instance) -> ())
	local seen = listening[parent] or {}
	listening[parent] = seen
	if seen[name] then
		return
	end
	seen[name] = true
	parent.ChildAdded:Connect(function(c)
		if c.Name == name then
			fn(c)
		end
	end)
	local c = parent:FindFirstChild(name)
	if c then
		fn(c)
	end
end

local started = false
function Vendors.start()
	if started then
		return
	end
	started = true
	local f = Workspace:FindFirstChild("HAC_Vendors")
	if not f then
		f = Instance.new("Folder")
		f.Name = "HAC_Vendors"
		f.Parent = Workspace
	end
	folder = f
	local function optional(name: string): any
		local mod = Client:FindFirstChild(name)
		local ok, v = pcall(function()
			return mod and require(mod)
		end)
		return if ok and type(v) == "table" then v else nil
	end
	Motion = optional("ShopkeepersMotionData") -- (the missing `fade` keys are filled by CharacterMotion.prepare)
	-- M14P2 W1: each stand is found when it arrives (StreamingEnabled: the shop's parts can stream in long after this
	-- client starts, and out and back again); no time limit, no polling. Each vendor builds under its own guard.
	local function guarded(i: number, vendor: string, stand: Instance)
		if stand:IsA("BasePart") then
			local ok, err = pcall(build, i, vendor, stand)
			if not ok then
				warn("[HAC] Vendors: " .. vendor .. ": " .. tostring(err))
			end
		end
	end
	whenChild(Workspace, "HAC_World", function(world)
		whenChild(world, "Shop", function(shop)
			for i, vendor in ShopMod.EGG_SHOP do
				whenChild(shop, "VendorStand_" .. vendor, function(stand)
					guarded(i, vendor, stand)
				end)
			end
		end)
		-- M13P2 B51 (P5): the Garden Stall's vendor (prompt "shop_garden"), on HAC_World.Street.Garden.VendorStand_garden
		-- (studio/BuildStreet.luau); always there. Its prompt opens ShopPanel.open(id, "garden") = the DecorStall panel.
		whenChild(world, "Street", function(street)
			whenChild(street, "Garden", function(garden)
				whenChild(garden, "VendorStand_garden", function(stand)
					guarded(#ShopMod.EGG_SHOP + 1, "garden", stand)
				end)
			end)
		end)
	end)
	-- M14 P5: Studio debug "chars" "rebuild" (after a motion module was injected): every vendor built again on its stand
	CharacterMotion.onRebuild("Vendors", function()
		for vendor, b in table.clone(built) do
			if b.stand and b.stand.Parent then
				build(b.i, vendor, b.stand, true)
			end
		end
	end)
end

-- QA read: per vendor {prompt id, art ("template" / "characters" / "standin"), scale, height, feet, clip}
function Vendors.debugInfo(): any
	local out = {}
	for vendor, b in built do
		local _, size = b.model:GetBoundingBox() -- mesh pieces are 1-stud parts: their height is the authored Height * f
		local h = (tonumber(b.model:GetAttribute("Height")) or size.Y) * b.f
		out[vendor] = { id = b.id, art = b.model:GetAttribute("Art"), f = b.f, height = h, at = tostring(b.feet.Position),
			clip = if b.motion then CharacterMotion.clipOf(vendor) else false, figure = b.art }
	end
	return out
end

return Vendors
