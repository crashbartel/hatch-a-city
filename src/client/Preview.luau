--!nonstrict
-- Preview: a small 3D look at catalog art inside any 2D screen (ViewportFrame). Used by the hatch reveal card
-- (Hud.luau); Inventory, ShopPanel and the Blueprint Book may adopt it (assignment 04, docs/FREEBUILD_PASS.md section 3).
--
-- API (size = number (square px) | Vector2 | UDim2; every function returns a transparent Frame named "Preview")
--   Preview.building(id, size, opts?)    ReplicatedStorage.HAC.Assets.Buildings[id]
--   Preview.egg(eggType, size, opts?)    ReplicatedStorage.HAC.Assets.Eggs[eggType], else the family's egg
--   Preview.decor(id, size, opts?)       ReplicatedStorage.HAC.Assets.Decor[id] (M14 P4 DC1; leaf tile as fallback)
--   Preview.model(template, size, opts?) any Model / BasePart (cloned; the template is never changed)
--   Preview.tile(size, opts?)            the 2D stand-in on its own
-- opts (all optional):
--   stars = 0..3     show the light stages up to n (stage1_lights, stage2_flowers / stage2_extras, stage3_resident and
--                    Anim parts with StarStage); nil = the art as authored
--   turn = false     no slow sway (+-22 deg every 9 s around the 3/4 view); reduced motion always stops it
--   yaw, pitch, fov  camera (deg; default 30 / 20 / 30): 3/4 view from the front (-Z), framed to the model bounds
--   zIndex           of the Frame and the view
--   rarity, theme, family, color (UI family key), glyph (UI.shape kind)   the tile look; building / egg fill these in
--   onSettled(ok)    called once the mesh / texture check is done (ok = the 3D model still shows)
-- Frame attributes: PreviewKind ("model" | "tile"), PreviewOk (true while the 3D model shows), PreviewSettled, PreviewId.
-- Clean-up: destroy the Frame (or any ancestor); the clone, the camera and every connection go with it.
--
-- Rendering notes. Blender art = 1x1x1 Parts carrying a SpecialMesh (FileMesh, rbxasset:// mesh + palette texture);
-- placeholders = plain Parts. A ViewportFrame draws BaseParts with their SpecialMesh FileMesh and its TextureId, with
-- its own simple lighting (Ambient + one LightDirection; no shadows, no post effects; Neon draws as a flat bright
-- colour). Meshes / textures are checked with ContentProvider:PreloadAsync: a texture that failed is removed so the
-- part's own Color shows (the import recipes set Color = the first palette colour); if every mesh failed (rbxasset art
-- missing, e.g. after a Studio update, or for a real player) the 2D tile replaces the view. The tile is a theme-coloured
-- rounded square, rarity-coloured outline, a drawn silhouette (house / egg): never a word.
-- Bounds: a FileMesh part's 1x1x1 Size says nothing about its mesh, so the model's CollisionBox (every themed import
-- has one, sized to the mesh bounds) is used first; else the visible plain parts; else 7 x Height x 7 (eggs 2.6 x 3.6).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ContentProvider = game:GetService("ContentProvider")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local okB, Buildings = pcall(require, Shared:WaitForChild("Buildings"))
local okE, Eggs = pcall(require, Shared:WaitForChild("Eggs"))
if not okB then
	Buildings = nil
end
if not okE then
	Eggs = nil
end
local UI = require(script.Parent:WaitForChild("UI"))

local Preview = {}

local YAW, PITCH, FOV = 30, 20, 30
local MARGIN = 0.86 -- the model fills 86 % of the view at most
local SWAY_DEG, SWAY_PERIOD = 22, 9
local EGG_BOUNDS = Vector3.new(2.6, 3.6, 2.6)
local STAGE_PARTS = { { "stage1_lights" }, { "stage2_flowers", "stage2_extras" }, { "stage3_resident" } }
-- egg pieces that only a hatch shows (v2 / v3 eggs ship them hidden already; hidden again in case)
local EGG_HIDE = { Crack = true, Peek = true, Ready = true, ShellTop = true, ShellBottom = true, Shard1 = true, Shard2 = true, Shard3 = true, CrackGlow = true }
local AMBIENT = Color3.fromRGB(170, 172, 186)
local LIGHT_COLOR = Color3.fromRGB(255, 242, 222)
local LIGHT_DIR = Vector3.new(0.35, -1, 0.55) -- from the upper front (the camera side), slightly from one side

local function toUDim2(size: any): UDim2
	if typeof(size) == "UDim2" then
		return size
	elseif typeof(size) == "Vector2" then
		return UDim2.fromOffset(size.X, size.Y)
	end
	local n = tonumber(size) or 96
	return UDim2.fromOffset(n, n)
end

-- px size when known (offset part), for the tile glyph and the first framing before layout
local function toPx(size: any): Vector2
	if typeof(size) == "UDim2" then
		return Vector2.new(if size.X.Offset > 0 then size.X.Offset else 96, if size.Y.Offset > 0 then size.Y.Offset else 96)
	elseif typeof(size) == "Vector2" then
		return size
	end
	local n = tonumber(size) or 96
	return Vector2.new(n, n)
end

local function newFrame(size: any, opts: any): Frame
	local frame = UI.new("Frame", { Name = "Preview", BackgroundTransparency = 1, Size = toUDim2(size), ZIndex = opts.zIndex or 1 })
	frame:SetAttribute("PreviewSettled", false)
	frame:SetAttribute("PreviewOk", false)
	return frame
end

-- 2D stand-in: theme (or family) coloured rounded square, rarity outline, drawn silhouette. No text.
local function mountTile(frame: Frame, opts: any, px: Vector2)
	local colorKey = opts.color
	if not colorKey and opts.theme then
		local t = UI.THEME[UI.themeKey(opts.theme)]
		colorKey = t and t.color
	end
	if not colorKey and opts.family then
		local f = UI.FAMILY[opts.family]
		colorKey = f and f.color
	end
	local z = frame.ZIndex
	local tile = UI.new("Frame", { Name = "Tile", BackgroundColor3 = UI.familyColor(colorKey or "slate"), BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, -8, 1, -8), ZIndex = z, Parent = frame })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 14), Parent = tile })
	local r = opts.rarity and UI.RARITY[opts.rarity]
	UI.new("UIStroke", { Thickness = 4, Color = if r then UI.familyColor(r.color) else UI.LINE, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = tile })
	UI.new("UIGradient", { Rotation = 90, Color = ColorSequence.new(Color3.new(1, 1, 1), Color3.fromRGB(196, 198, 210)), Parent = tile })
	local g = UI.shape(opts.glyph or "cottage", math.max(16, math.floor(math.min(px.X, px.Y) * 0.5)), Color3.fromRGB(255, 246, 228))
	g.Name = "Glyph"
	g.AnchorPoint = Vector2.new(0.5, 0.5)
	g.Position = UDim2.fromScale(0.5, 0.5)
	UI.raiseZ(g, z + 1)
	g.Parent = tile
	frame:SetAttribute("PreviewKind", "tile")
	frame:SetAttribute("PreviewOk", false)
end

function Preview.tile(size: any, opts: any?): Frame
	local o = opts or {}
	local frame = newFrame(size, o)
	mountTile(frame, o, toPx(size))
	frame:SetAttribute("PreviewSettled", true)
	return frame
end

local function isFileMesh(p: BasePart): boolean
	local m = p:FindFirstChildOfClass("SpecialMesh")
	return m ~= nil and m.MeshType == Enum.MeshType.FileMesh
end

local function partsOf(root: Instance): { BasePart }
	local out = {}
	if root:IsA("BasePart") then
		table.insert(out, root)
	end
	for _, d in root:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(out, d)
		end
	end
	return out
end

-- (centre CFrame, size) of what is drawn, or nil
local function boundsOf(root: Instance, fallbackSize: Vector3?): (CFrame?, Vector3?)
	local box = root:FindFirstChild("CollisionBox")
	if box and box:IsA("BasePart") then
		return box.CFrame, box.Size
	end
	local lo, hi = nil, nil
	for _, p in partsOf(root) do
		if p.Transparency < 1 and not isFileMesh(p) then
			local cf, h = p.CFrame, p.Size / 2
			local x, y, z = cf.XVector, cf.YVector, cf.ZVector
			local ext = Vector3.new(
				math.abs(x.X) * h.X + math.abs(y.X) * h.Y + math.abs(z.X) * h.Z,
				math.abs(x.Y) * h.X + math.abs(y.Y) * h.Y + math.abs(z.Y) * h.Z,
				math.abs(x.Z) * h.X + math.abs(y.Z) * h.Y + math.abs(z.Z) * h.Z
			)
			local a, b = cf.Position - ext, cf.Position + ext
			lo = if lo then lo:Min(a) else a
			hi = if hi then hi:Max(b) else b
		end
	end
	if lo and hi then
		return CFrame.new((lo + hi) / 2), hi - lo
	end
	if fallbackSize then
		return (root :: any):GetPivot() * CFrame.new(0, fallbackSize.Y / 2, 0), fallbackSize
	end
	return nil, nil
end

-- camera rotation: from the front (-Z of the model pivot) turned `yaw` to the side and looking `pitch` down
local function camRot(base: CFrame, yaw: number, pitch: number): CFrame
	return base * CFrame.Angles(0, math.rad(180 + yaw), 0) * CFrame.Angles(math.rad(-pitch), 0, 0)
end

-- distance along rot.ZVector from the box centre at which every box corner is inside the view
local function fitDistance(rot: CFrame, cf: CFrame, size: Vector3, tanV: number, tanH: number): number
	local h = size / 2
	local centre = cf.Position
	local d = 0
	for _, sx in { -1, 1 } do
		for _, sy in { -1, 1 } do
			for _, sz in { -1, 1 } do
				local rel = cf:PointToWorldSpace(Vector3.new(sx * h.X, sy * h.Y, sz * h.Z)) - centre
				local x, y, z = math.abs(rel:Dot(rot.XVector)), math.abs(rel:Dot(rot.YVector)), rel:Dot(rot.ZVector)
				d = math.max(d, z + x / tanH, z + y / tanV)
			end
		end
	end
	return math.max(d, 0.5)
end

-- the placed-model rule (World.applyStars): Mythic / Celestial buildings of World.ALWAYS_LIT_THEMES keep stage1_lights
-- lit at any star level, and parts flagged AlwaysLit (Lantern Hill Estate) stay lit too. World is looked up at call
-- time (no require cycle); the fallback list is the same seven themes.
local FALLBACK_LIT = { contemporary = true, cyberpunk = true, victorian = true, artdeco = true, medieval = true, japanese = true, industrial = true }
local function litThemes(): { [string]: boolean }
	local w = script.Parent:FindFirstChild("World")
	if w and w:IsA("ModuleScript") then
		local ok, World = pcall(require, w)
		if ok and type(World) == "table" and type(World.ALWAYS_LIT_THEMES) == "table" then
			return World.ALWAYS_LIT_THEMES
		end
	end
	return FALLBACK_LIT
end
function Preview.alwaysLit(id: string?): boolean
	local b = Buildings and Buildings.byId and id and Buildings.byId[id]
	return b ~= nil and (b.rarity == "Mythic" or b.rarity == "Celestial") and litThemes()[b.theme] == true
end

local function applyStars(m: Instance, stars: number)
	local lit1 = Preview.alwaysLit(m.Name)
	local function hide(node: Instance, n: number)
		for _, p in partsOf(node) do
			if not (n == 1 and (lit1 or p:GetAttribute("AlwaysLit") == true)) then
				p.Transparency = 1
			end
		end
	end
	for n, names in STAGE_PARTS do
		if n > stars then
			for _, name in names do
				local node = m:FindFirstChild(name, true)
				if node then
					hide(node, n)
				end
			end
		end
	end
	for _, p in partsOf(m) do
		local n = p:GetAttribute("StarStage")
		if type(n) == "number" and n > stars and p:GetAttribute("AlwaysLit") ~= true then
			p.Transparency = 1
		end
	end
end

-- PreloadAsync every mesh / texture id; cb(meshOk, failedTextures) after (deferred, never on the caller's stack)
local function checkAssets(clone: Instance, cb: (boolean, { [string]: boolean }) -> ())
	-- the SpecialMeshes themselves are preloaded, not their id strings: a bare string is fetched as an image, so an
	-- uploaded mesh id (the published copy) would always report Failure and every preview would fall back to a tile
	local meshes, textures, insts = {}, {}, {}
	for _, d in clone:GetDescendants() do
		if d:IsA("SpecialMesh") and d.MeshType == Enum.MeshType.FileMesh then
			table.insert(insts, d)
			if d.MeshId ~= "" then
				meshes[d.MeshId] = true
			end
			if d.TextureId ~= "" then
				textures[d.TextureId] = true
			end
		end
	end
	task.defer(function()
		local status: { [string]: Enum.AssetFetchStatus } = {}
		if #insts > 0 then
			pcall(function()
				ContentProvider:PreloadAsync(insts, function(id, st)
					status[id] = st
				end)
			end)
		end
		-- a mesh with no answer counts as fine (the view shows whatever did load)
		local anyMesh, meshOk = false, false
		for id in meshes do
			anyMesh = true
			-- rbxasset:// (local) files always report Failure to PreloadAsync even though they render: trust them
			if status[id] ~= Enum.AssetFetchStatus.Failure or string.sub(id, 1, 11) == "rbxasset://" then
				meshOk = true
			end
		end
		local failed = {}
		for id in textures do
			if status[id] == Enum.AssetFetchStatus.Failure and string.sub(id, 1, 11) ~= "rbxasset://" then
				failed[id] = true
			end
		end
		cb(meshOk or not anyMesh, failed)
	end)
end

function Preview.model(template: Instance?, size: any, opts: any?): Frame
	local o = opts or {}
	local frame = newFrame(size, o)
	local px = toPx(size)
	local function asTile(): Frame
		mountTile(frame, o, px)
		frame:SetAttribute("PreviewSettled", true)
		if o.onSettled then
			task.defer(o.onSettled, false)
		end
		return frame
	end
	if not (template and (template:IsA("Model") or template:IsA("BasePart"))) then
		return asTile()
	end
	local okC, clone = pcall(function()
		return (template :: Instance):Clone()
	end)
	if not okC or not clone then
		return asTile()
	end
	for _, d in clone:GetDescendants() do
		if d:IsA("LuaSourceContainer") or d:IsA("Sound") or d:IsA("ParticleEmitter") or d:IsA("Beam") or d:IsA("Trail")
			or d:IsA("Light") or d:IsA("LayerCollector") or d:IsA("ProximityPrompt") or d:IsA("ClickDetector") then
			d:Destroy()
		end
	end
	for _, p in partsOf(clone) do
		p.Anchored = true
		p.CanCollide = false
	end
	if o.hideKeys then
		for _, child in clone:GetChildren() do
			local key = string.match(child.Name, "([^_]+)$") or child.Name
			if o.hideKeys[key] then
				for _, p in partsOf(child) do
					p.Transparency = 1
				end
			end
		end
	end
	if type(o.stars) == "number" then
		applyStars(clone, o.stars)
	end
	local cf, bsize = boundsOf(clone, o.boundsSize)
	if not (cf and bsize) then
		clone:Destroy()
		return asTile()
	end

	local vp = UI.new("ViewportFrame", {
		Name = "View",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		Ambient = AMBIENT,
		LightColor = LIGHT_COLOR,
		LightDirection = LIGHT_DIR,
		ZIndex = frame.ZIndex,
		Parent = frame,
	})
	local cam = Instance.new("Camera")
	cam.FieldOfView = o.fov or FOV
	cam.Parent = vp
	vp.CurrentCamera = cam
	clone.Parent = vp

	local base = (clone :: any):GetPivot().Rotation
	local yaw0, pitch = o.yaw or YAW, o.pitch or PITCH
	local turnWanted = o.turn ~= false
	local dist = 1
	local function refit()
		local s = vp.AbsoluteSize
		local aspect = if s.X > 0 and s.Y > 0 then s.X / s.Y else px.X / math.max(1, px.Y)
		local tanV = math.tan(math.rad(cam.FieldOfView / 2)) * MARGIN
		local tanH = tanV * aspect
		dist = 0
		for _, dy in (if turnWanted then { -SWAY_DEG, 0, SWAY_DEG } else { 0 }) do
			dist = math.max(dist, fitDistance(camRot(base, yaw0 + dy, pitch), cf, bsize, tanV, tanH))
		end
	end
	local function place(yaw: number)
		local rot = camRot(base, yaw, pitch)
		cam.CFrame = CFrame.new(cf.Position + rot.ZVector * dist) * rot
	end

	local t0 = os.clock()
	local turnConn: RBXScriptConnection? = nil
	local conns: { RBXScriptConnection } = {}
	local stopped = false
	local function step()
		place(yaw0 + SWAY_DEG * math.sin((os.clock() - t0) * 2 * math.pi / SWAY_PERIOD))
	end
	local function sync()
		local live = turnWanted and not stopped and not UI.Motion.reduced and frame:IsDescendantOf(game)
		if live and not turnConn then
			turnConn = RunService.Heartbeat:Connect(step)
		elseif not live and turnConn then
			turnConn:Disconnect()
			turnConn = nil
			if not stopped then
				place(yaw0)
			end
		end
	end
	local function stop()
		stopped = true
		if turnConn then
			turnConn:Disconnect()
			turnConn = nil
		end
		for _, c in conns do
			c:Disconnect()
		end
		table.clear(conns)
	end
	refit()
	place(yaw0)
	table.insert(conns, frame.AncestryChanged:Connect(sync))
	table.insert(conns, UI.Motion.changed:Connect(sync))
	table.insert(conns, vp:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		refit()
		if not turnConn then
			place(yaw0)
		end
	end))
	frame.Destroying:Connect(stop)
	frame:SetAttribute("PreviewKind", "model")
	frame:SetAttribute("PreviewOk", true)
	sync()

	checkAssets(clone, function(meshOk: boolean, failed: { [string]: boolean })
		if stopped then
			return
		end
		if not meshOk then
			-- nothing would draw: the 2D tile instead
			stop()
			vp:Destroy()
			mountTile(frame, o, px)
		else
			for _, d in clone:GetDescendants() do
				if d:IsA("SpecialMesh") and failed[d.TextureId] then
					d.TextureId = "" -- the part's own Color shows
				end
			end
		end
		frame:SetAttribute("PreviewSettled", true)
		if o.onSettled then
			task.spawn(o.onSettled, meshOk)
		end
	end)
	return frame
end

local function assetFolder(name: string): Instance?
	local a = HAC:FindFirstChild("Assets")
	return a and a:FindFirstChild(name)
end

function Preview.building(id: string, size: any, opts: any?): Frame
	local o = table.clone(opts or {})
	local b = Buildings and Buildings.byId and Buildings.byId[id]
	o.rarity = o.rarity or (b and b.rarity)
	o.theme = o.theme or (b and b.theme)
	o.family = o.family or (b and b.family)
	o.glyph = o.glyph or "cottage"
	local folder = assetFolder("Buildings")
	local template = if folder and type(id) == "string" then folder:FindFirstChild(id) else nil
	if template and not o.boundsSize then
		o.boundsSize = Vector3.new(7, tonumber(template:GetAttribute("Height")) or 8, 7)
	end
	local frame = Preview.model(template, size, o)
	frame:SetAttribute("PreviewId", tostring(id))
	return frame
end

-- M14 P4 DC1 (contract 5a): one decoration's own 3D preview, shared by the Garden Stall and the Inventory. Template
-- Assets.Decor[id] (ImportDecor: the real art, or its coloured stand-in while the art is not imported), framed by its
-- ArtSize attribute (mesh holders have no measurable plain part); no template / meshes that fail -> the group-coloured
-- 2D tile with the leaf glyph (never a word).
local okD, Decor = pcall(require, Shared:WaitForChild("Decor"))
if not okD then
	Decor = nil
end
local DECOR_COLOR = { garden = "green", street = "violet", lights = "amber", winter = "cyan" }
function Preview.decor(id: string, size: any, opts: any?): Frame
	local o = table.clone(opts or {})
	local d = Decor and Decor.byId and type(id) == "string" and Decor.byId[id]
	o.color = o.color or DECOR_COLOR[d and d.group or ""] or "green"
	o.glyph = o.glyph or "leaf"
	local folder = assetFolder("Decor")
	local template = if folder and type(id) == "string" then folder:FindFirstChild(id) else nil
	if template and not template:IsA("Model") then
		template = nil
	end
	local art = template and template:GetAttribute("ArtSize")
	if not o.boundsSize and typeof(art) == "Vector3" then
		o.boundsSize = art
	end
	local frame = Preview.model(template, size, o)
	frame:SetAttribute("PreviewId", tostring(id))
	return frame
end

function Preview.egg(eggType: string, size: any, opts: any?): Frame
	local o = table.clone(opts or {})
	local t = Eggs and Eggs.types and Eggs.types[eggType]
	-- the shell this egg wears (suburban_classic -> suburban; everything else itself)
	local art = if okE and type(Eggs.artOf) == "function" then Eggs.artOf(eggType) else eggType
	o.family = o.family or (t and t.family)
	if not o.theme and UI.THEME[art] then
		o.theme = art
	end
	o.glyph = o.glyph or "egg"
	o.boundsSize = o.boundsSize or EGG_BOUNDS
	o.hideKeys = o.hideKeys or EGG_HIDE
	local folder = assetFolder("Eggs")
	local template = if folder and type(art) == "string" then folder:FindFirstChild(art) else nil
	if not template and folder and o.family and Eggs and type(Eggs.familyEgg) == "function" then
		local ok, famEgg = pcall(Eggs.familyEgg, o.family)
		template = if ok and type(famEgg) == "string" then folder:FindFirstChild(famEgg) else nil
	end
	if template and not template:IsA("Model") then
		template = nil
	end
	local frame = Preview.model(template, size, o)
	frame:SetAttribute("PreviewId", tostring(eggType))
	return frame
end

return Preview
