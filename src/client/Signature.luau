--!nonstrict
-- Signature (T7): the one-time placement moment of a Mythic / Celestial building (docs/THEMES_PASS.md section 8,
-- design + interruption matrix in docs/SIGNATURES.md). Pure presentation, all local, never grants anything.
--
--   Signature.init({ Fx = Fx?, Sfx = Sfx?, reducedMotion = (() -> boolean)?, isHeld = ((Model) -> boolean)? })
--   Signature.play(model, buildingId, { observer = boolean?, onDone = ((reason: string) -> ())?, reducedMotion = boolean? })
--     -> handle? ({ skip(), isActive(), id, mode }); nil = nothing to play (not a signature building, bad model, or an
--     observer request while busy)
--   Signature.skip(model)  Signature.skipAll()  Signature.debugInfo()  Signature.isPlaying(model)
--
-- How it works: the server-owned item model is NEVER moved. At the start a local clone of it is made (scripts and GUIs
-- stripped, no collision / query), the real model is hidden with LocalTransparencyModifier (a local-only property),
-- and the clone's `Anim` parts (attribute `AnimPart`, or anything inside a child named `Anim`) are driven from
-- SignatureData by ONE RenderStepped evaluator, each part about its own pivot (PivotOffset) relative to its rest
-- CFrame, in the building's art axes. A model with no Anim parts (placeholder art) plays a whole-model rise instead.
-- At the end (or on skip, error, re-render, destroy) the clone is destroyed and the real model's
-- LocalTransparencyModifier is put back, so the building is exactly the freshly rendered one: its CFrames, sizes,
-- colours and transparencies were never written. Star stages (World.applyStars) and the Likes bubble act on the real
-- model as usual; the clone mirrors the real parts' Transparency every frame.
-- One signature plays at a time; up to 2 more queue (their real model stays hidden while waiting, max 5 s), any
-- further request snaps to the finished building with the reduced accent. Observers get a cheap rise + one effect.
-- Fx / Sfx calls are guarded; with neither present the motion still plays. No camera moves, no input is taken.
--
-- Free-build pass (worker 21): the 12 theme signatures ("<theme>_mythic" / "<theme>_celestial", SignatureData.themes)
-- are ONE parametric moment: the whole-model rise, the clone's stage1_lights switched on bottom to top (height bands
-- from each lights part's pivot, else one stepped ramp; LocalTransparencyModifier + a colour warm-up, every ramp
-- >= 0.15 s), Fx stage "accent" = sweep rings climbing the CollisionBox height in step, stage "crown" = the themed crown,
-- Sfx cue "signature_<sig>". Variants full / reduced (no movement, lights on, one static ring) / observer (shorter).
-- Signature.preview(sigId, id?, opts?) and Players.LocalPlayer.HAC_SignaturePreview (Studio) for captures.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local GuiService = game:GetService("GuiService")

local Signature = {}
Signature.MAX_QUEUE = 2 -- waiting behind the one that plays; more requests snap to finished
Signature.QUEUE_MAX_WAIT = 5 -- seconds a queued building may stay hidden before it snaps to finished
Signature.OBSERVER_RANGE = 80 -- other players' signatures farther than this from the camera are not animated
Signature.SOUND_RANGE = 60 -- observer sound only within this distance (Sfx also enforces it)
Signature.MAX_DT = 1 / 15 -- a hitch slows the motion instead of jumping over it
Signature.SOUND_LEAD = { Mythic = 0.6, Celestial = 2.0 } -- the cue's top note lands on the crown marker
local EMISSIVE_RAMP = 0.15 -- seconds: shortest fade-in of a light part (Emissive / StarStage attribute)
local LIGHTS_RAMP = 0.25 -- seconds: the clone's star-stage lights fade in from the `settle` marker
local LIGHT_DIM = 0.45 -- theme signatures: a lights part starts at 45 % of its colour (and hidden) and warms to full
local STAGE_NODE = { stage1_lights = true, stage2_flowers = true, stage2_extras = true, stage3_resident = true }

local IS_STUDIO = RunService:IsStudio()
Signature.debug = { timeScale = 1 } -- Studio-only capture aid

local Data = { buildings = {} }
do
	local m = script.Parent:FindFirstChild("SignatureData")
	if m and m:IsA("ModuleScript") then
		local ok, d = pcall(require, m)
		if ok and type(d) == "table" and type(d.buildings) == "table" then
			Data = d
		else
			warn("[HAC] Signature: SignatureData failed to load: " .. tostring(d))
		end
	end
end

-- catalog (rarity / signature of ids that have no motion data yet): optional
local Catalog = nil
pcall(function()
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local shared = hac and hac:FindFirstChild("Shared")
	local b = shared and shared:FindFirstChild("Buildings")
	if b then
		Catalog = require(b)
	end
end)

-- free-build pass (worker 21): the 12 parametric theme signatures, SignatureData.themes[sig] (sig = "<theme>_mythic" /
-- "<theme>_celestial", Buildings.THEME_SIGNATURES), and the building ids the generator lists for them (no-catalog fallback)
local Themes = if type(Data.themes) == "table" then Data.themes else {}
local THEME_OF_ID = {}
for sig, t in Themes do
	if type(t) == "table" and type(t.ids) == "table" then
		for _, bid in t.ids do
			THEME_OF_ID[bid] = sig
		end
	end
end

local mods = { Fx = nil, Sfx = nil }
local reducedFn = nil
local isHeldFn = nil

-- evaluator (same maths as HatchSequence.luau and tools/signature_to_luau.py) -----------------------------------------
local C1 = 1.70158
local EASE = {
	linear = function(u)
		return u
	end,
	constant = function(_)
		return 0
	end,
	sine_in = function(u)
		return 1 - math.cos(u * math.pi / 2)
	end,
	sine_out = function(u)
		return math.sin(u * math.pi / 2)
	end,
	sine_inout = function(u)
		return -(math.cos(math.pi * u) - 1) / 2
	end,
	quad_in = function(u)
		return u * u
	end,
	quad_out = function(u)
		return 1 - (1 - u) * (1 - u)
	end,
	quad_inout = function(u)
		if u < 0.5 then
			return 2 * u * u
		end
		return 1 - (-2 * u + 2) ^ 2 / 2
	end,
	cubic_out = function(u)
		return 1 - (1 - u) ^ 3
	end,
	back_out = function(u)
		local v = u - 1
		return 1 + (C1 + 1) * v * v * v + C1 * v * v
	end,
}
Signature.EASE = EASE

-- one track at time t -> px, py, pz, rx, ry, rz (deg), sx, sy, sz, fade, glow (values clamp outside the keys)
local function sample(keys, t: number)
	local a = keys[1]
	local n = #keys
	if t > a.t then
		local last = keys[n]
		if t >= last.t then
			a = last
		else
			for i = 1, n - 1 do
				local b = keys[i + 1]
				if t < b.t then
					a = keys[i]
					local e = (EASE[a.ease] or EASE.linear)((t - a.t) / (b.t - a.t))
					local ap, bp, ar, br, as, bs = a.pos, b.pos, a.rotDeg, b.rotDeg, a.scale, b.scale
					local af, ag = a.fade or 0, a.glow or 1
					return ap[1] + (bp[1] - ap[1]) * e, ap[2] + (bp[2] - ap[2]) * e, ap[3] + (bp[3] - ap[3]) * e,
						ar[1] + (br[1] - ar[1]) * e, ar[2] + (br[2] - ar[2]) * e, ar[3] + (br[3] - ar[3]) * e,
						as[1] + (bs[1] - as[1]) * e, as[2] + (bs[2] - as[2]) * e, as[3] + (bs[3] - as[3]) * e,
						af + ((b.fade or 0) - af) * e, ag + ((b.glow or 1) - ag) * e
				end
			end
		end
	end
	local p, r, s = a.pos, a.rotDeg, a.scale
	return p[1], p[2], p[3], r[1], r[2], r[3], s[1], s[2], s[3], a.fade or 0, a.glow or 1
end
Signature.sample = sample

-- helpers ---------------------------------------------------------------------------------------------------------------
local function call(modName: string, fnName: string, ...)
	local m = mods[modName]
	local f = m and m[fnName]
	if type(f) ~= "function" then
		return nil
	end
	local ok, res = pcall(f, ...)
	if not ok then
		warn("[HAC] Signature:", modName .. "." .. fnName, res)
		return nil
	end
	return res
end

local function isReduced(): boolean
	if reducedFn then
		local ok, v = pcall(reducedFn)
		if ok then
			return v == true
		end
	end
	local ok, v = pcall(function()
		return (GuiService :: any).ReducedMotionEnabled == true
	end)
	return ok and v == true
end

local function cameraDistance(pos: Vector3): number
	local cam = Workspace.CurrentCamera
	return if cam then (cam.CFrame.Position - pos).Magnitude else 0
end

local function partsOf(inst: Instance): { BasePart }
	local list = {}
	if inst:IsA("BasePart") then
		table.insert(list, inst)
	end
	for _, d in inst:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(list, d)
		end
	end
	return list
end

local function axisScale(a: Vector3, sx: number, sy: number, sz: number): number
	return Vector3.new(a.X * sx, a.Y * sy, a.Z * sz).Magnitude
end

-- what to play for a building id: its data entry, or a generic one from the catalog's rarity (Mythic / Celestial only)
local GENERIC_MODEL = {
	Mythic = {
		{ t = 0, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 0.8, 0.05, 0.8 }, fade = 1, glow = 1, ease = "sine_out" },
		{ t = 0.18, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 0.85, 0.3, 0.85 }, fade = 0, glow = 1, ease = "back_out" },
		{ t = 0.8, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 0.95, 1.12, 0.95 }, fade = 0, glow = 1, ease = "sine_inout" },
		{ t = 1.05, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 1.06, 0.93, 1.06 }, fade = 0, glow = 1, ease = "sine_inout" },
		{ t = 1.3, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 0.99, 1.02, 0.99 }, fade = 0, glow = 1, ease = "sine_out" },
		{ t = 1.5, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 1, 1, 1 }, fade = 0, glow = 1, ease = "linear" },
	},
	Reduced = {
		{ t = 0, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 0.97, 0.97, 0.97 }, fade = 1, glow = 1, ease = "sine_out" },
		{ t = 0.3, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 1, 1, 1 }, fade = 0, glow = 1, ease = "linear" },
	},
}

-- a theme signature entry (one per signature id, shared by every building of that theme and rarity)
local themeCache = {}
local function themeEntry(sig: string): any
	local e = themeCache[sig]
	if e then
		return e
	end
	local t = Themes[sig]
	e = {
		signature = sig, rarity = t.rarity, theme = t.theme, fx = t.fx or ("signature_" .. sig), sfx = t.sfx,
		lights = t.lights or "sweep", source = "theme", themeSig = sig, variants = t.variants,
	}
	themeCache[sig] = e
	return e
end

local function entryFor(id: string): any
	local e = Data.buildings[id] -- named signatures first (sb_lantern_estate keeps estate_lights, retired themes theirs)
	if e then
		return e
	end
	local b = Catalog and Catalog.byId and Catalog.byId[id]
	-- free-build pass: "<theme>_mythic" / "<theme>_celestial" -> the parametric theme moment (also a signature id itself,
	-- for debug previews on a placeholder, and the generator's id list when the catalog is not loaded)
	local sig = if type(Themes[id]) == "table" then id else nil
	if not sig and b and type(b.signature) == "string" and type(Themes[b.signature]) == "table" then
		sig = b.signature
	end
	if not sig and not b then
		sig = THEME_OF_ID[id]
	end
	if sig then
		return themeEntry(sig)
	end
	if not (b and type(b.signature) == "string" and b.signature ~= "" and (b.rarity == "Mythic" or b.rarity == "Celestial")) then
		return nil
	end
	local celestial = b.rarity == "Celestial"
	return {
		signature = b.signature, rarity = b.rarity, theme = b.theme, fx = "signature_" .. b.signature, source = "generic",
		variants = {
			full = {
				duration = if celestial then 3 else 2.4,
				markers = if celestial then { start = 0, accent = 1.0, crown = 1.6, ["end"] = 3 } else { start = 0, crown = 0.85, ["end"] = 2.4 },
				tracks = {},
				model = GENERIC_MODEL.Mythic,
			},
			reduced = { duration = 0.5, markers = { start = 0, crown = 0.3, ["end"] = 0.5 }, tracks = {}, model = GENERIC_MODEL.Reduced },
		},
	}
end
Signature.entryFor = entryFor

-- the Fx name: the building's own effect when Fx has it, else the rarity fallback
local function fxName(entry): string
	local own = entry.fx
	local has = mods.Fx and mods.Fx.has
	if type(own) == "string" and type(has) == "function" then
		local ok, yes = pcall(has, own)
		if ok and yes then
			return own
		end
	end
	return if entry.rarity == "Celestial" then "signature_celestial" else "signature_mythic"
end

local function sfxName(entry): string
	local own = entry.sfx -- theme signatures: their own cue when Sfx has it
	local has = mods.Sfx and mods.Sfx.has
	if type(own) == "string" and type(has) == "function" then
		local ok, yes = pcall(has, own)
		if ok and yes then
			return own
		end
	end
	return if entry.rarity == "Celestial" then "signature_celestial" else "signature_mythic"
end

-- Anim parts: attribute AnimPart (string = the track name; true = use the name) or anything inside a child named Anim.
-- Track name from a part name: "<id>_anim_<PartName>" -> PartName.
local function trackName(inst: Instance): string
	local attr = inst:GetAttribute("AnimPart")
	if type(attr) == "string" and attr ~= "" then
		return attr
	end
	return string.match(inst.Name, "_anim_(.+)$") or inst.Name
end

local function findAnim(model: Model): { Instance }
	local out, seen = {}, {}
	for _, d in model:GetDescendants() do
		if (d:IsA("BasePart") or d:IsA("Model")) and d:GetAttribute("AnimPart") ~= nil and d:GetAttribute("AnimPart") ~= false then
			-- an AnimPart inside another AnimPart Model moves with its parent
			local inside = false
			local a = d.Parent
			while a and a ~= model do
				if seen[a] then
					inside = true
					break
				end
				a = a.Parent
			end
			if not inside then
				seen[d] = true
				table.insert(out, d)
			end
		end
	end
	if #out == 0 then
		local folder = model:FindFirstChild("Anim")
		if folder then
			for _, c in folder:GetChildren() do
				if c:IsA("BasePart") or c:IsA("Model") then
					table.insert(out, c)
				end
			end
		end
	end
	return out
end
Signature.findAnim = findAnim

-- state -------------------------------------------------------------------------------------------------------------
local current = nil -- the playing record
local queue = {} -- waiting records (max MAX_QUEUE)
local stepConn: RBXScriptConnection? = nil
local stats = { played = 0, finished = 0, skipped = 0, snapped = 0, dropped = 0, interrupted = 0, errors = 0, repaired = 0, observer = 0 }
local lastResult = nil
local ownPlayed = {} -- building id -> true: own moments started this session (see Signature.play)

local finish -- forward
local previewHook -- forward (Studio QA hook, defined after Signature.preview)
local startRecord -- forward

-- real model: hide (LocalTransparencyModifier only) and give back ----------------------------------------------------
local function hideReal(rec)
	if rec.hidden then
		return
	end
	rec.hidden = true
	rec.ltm0 = rec.ltm0 or {}
	for _, p in partsOf(rec.model) do
		if rec.ltm0[p] == nil then
			rec.ltm0[p] = p.LocalTransparencyModifier
		end
		p.LocalTransparencyModifier = 1
	end
	-- parts that stream in while hidden are hidden too (and given back at the end)
	table.insert(rec.conns, rec.model.DescendantAdded:Connect(function(d)
		if rec.hidden and d:IsA("BasePart") then
			if rec.ltm0[d] == nil then
				rec.ltm0[d] = d.LocalTransparencyModifier
			end
			d.LocalTransparencyModifier = 1
		end
	end))
end

local function held(model: Model): boolean
	if not isHeldFn then
		return false
	end
	local ok, v = pcall(isHeldFn, model)
	return ok and v == true
end

-- give the real model back exactly as rendered; returns the number of parts that needed a repair
local function showReal(rec): number
	if not rec.hidden then
		return 0
	end
	rec.hidden = false
	if held(rec.model) then
		return 0 -- Placement is moving this building: it hides / restores the model itself
	end
	local repaired = 0
	for p, v in rec.ltm0 do
		if p.Parent then
			p.LocalTransparencyModifier = v
		end
	end
	-- assert / repair: every part we touched is back to its own value
	for p, v in rec.ltm0 do
		if p.Parent and p.LocalTransparencyModifier ~= v then
			p.LocalTransparencyModifier = v
			repaired += 1
		end
	end
	stats.repaired += repaired
	return repaired
end

-- the attributes the server sets when it (re)renders this item: a change means the plot was re-rendered under us
-- Free-build pass (worker 08): placed models carry the exact pose (PoseCx / PoseCz / PoseRot, Key = "<id>@cx,cz") and a
-- server Move now KEEPS the model and re-pivots it. Any pose attribute change, or the pivot itself moving / turning
-- (a re-pivot without attribute changes), ends the moment cleanly ("rerender"): clone removed, the real building shown
-- where the server put it. Nothing restarts it: only a server signature event starts a moment, and a Move has none.
local WATCH = { "BuildingId", "CellX", "CellZ", "Rot", "Key", "PoseCx", "PoseCz", "PoseRot" }
local function snapshot(model: Model)
	local s = {}
	for _, a in WATCH do
		s[a] = model:GetAttribute(a)
	end
	local ok, pv = pcall(model.GetPivot, model)
	s.__pivot = if ok then pv else nil
	return s
end

local function rerendered(rec): boolean
	for _, a in WATCH do
		if rec.model:GetAttribute(a) ~= rec.attrs[a] then
			return true
		end
	end
	local p0 = rec.attrs.__pivot
	if p0 then
		local ok, pv = pcall(rec.model.GetPivot, rec.model)
		if ok and ((pv.Position - p0.Position).Magnitude > 0.05 or pv.LookVector:Dot(p0.LookVector) < 0.9995) then
			return true -- re-pivoted in place (a Move that kept the model)
		end
	end
	return false
end

-- focal point (crown): the focus part's rest pivot, else the top centre of the building's bounding box
-- the CollisionBox (Blender imports: sized to the real mesh bounds, already scaled by RenderScale on the plot)
local function collisionBox(model: Model): BasePart?
	local box = model:FindFirstChild("CollisionBox")
	return if box and box:IsA("BasePart") then box else nil
end

local function crownOf(rec): (CFrame, number)
	local model = rec.model
	local box = if rec.entry.themeSig then collisionBox(model) else nil
	if box then
		-- theme signatures: the art's own top (no Anim parts, no focus part), centred on the box
		local p = box.Position
		return CFrame.new(p.X, p.Y + box.Size.Y / 2 + 0.3, p.Z), box.Size.Y
	end
	local ok, cf, size = pcall(model.GetBoundingBox, model)
	if not ok then
		local p = model:GetPivot().Position
		local k = rec.renderScale or 1
		return CFrame.new(p + Vector3.new(0, 4 * k, 0)), 8 * k
	end
	local top = Vector3.new(cf.Position.X, cf.Position.Y + size.Y / 2 + 0.3, cf.Position.Z)
	local focus = rec.entry.focus
	if type(focus) == "string" then
		for _, a in findAnim(model) do
			if trackName(a) == focus then
				local p = (a :: any):GetPivot().Position
				return CFrame.new(p), size.Y
			end
		end
	end
	return CFrame.new(top), size.Y
end

-- the clone ---------------------------------------------------------------------------------------------------------
local function fxFolder(): Instance
	return Workspace:FindFirstChild("HAC_ClientFX") or Workspace
end

-- clone the real model with a 1:1 part map (real <-> clone); scripts, GUIs, sounds and effects stripped
local function makeClone(rec): boolean
	local model = rec.model
	local real = partsOf(model)
	for i, p in real do
		p:SetAttribute("HAC_SigIdx", i)
	end
	local ok, clone = pcall(function()
		local was = model.Archivable
		model.Archivable = true
		local c = model:Clone()
		model.Archivable = was
		return c
	end)
	for _, p in real do
		if p.Parent then
			p:SetAttribute("HAC_SigIdx", nil) -- leave the real model exactly as rendered
		end
	end
	if not (ok and clone) then
		return false
	end
	clone.Name = "HAC_Signature_" .. rec.id
	rec.map = {} -- clone part -> real part
	for _, d in clone:GetDescendants() do
		if d:IsA("BasePart") then
			local i = d:GetAttribute("HAC_SigIdx")
			d:SetAttribute("HAC_SigIdx", nil)
			if i and real[i] then
				rec.map[d] = real[i]
			end
			d.Anchored, d.CanCollide, d.CanQuery, d.CanTouch = true, false, false, false
			d.LocalTransparencyModifier = 0
		elseif d:IsA("LuaSourceContainer") or d:IsA("LayerCollector") or d:IsA("Sound") or d:IsA("ParticleEmitter")
			or d:IsA("ProximityPrompt") or d:IsA("ClickDetector") or d:IsA("Highlight") then
			d:Destroy()
		end
	end
	clone:SetAttribute("HAC_SignatureClone", true)
	rec.clone = clone
	return true
end

-- pieces: one per Anim part (or one for the whole model), each about its pivot in the building's art axes
local function newPiece(rec, parts: { BasePart }, pivot: Vector3, keys, offset: number)
	local artRot = rec.artRot
	local pivotCF = CFrame.new(pivot) * artRot
	local piece = { keys = keys, offset = offset, pivot = pivot, parts = {}, sx = 1, sy = 1, sz = 1, fade = nil, glow = nil }
	for _, p in parts do
		local rel = pivotCF:ToObjectSpace(p.CFrame)
		local rot = rel - rel.Position
		local mesh = p:FindFirstChildOfClass("SpecialMesh")
		table.insert(piece.parts, {
			part = p,
			relPos = rel.Position,
			relRot = rot,
			ax = rot.XVector,
			ay = rot.YVector,
			az = rot.ZVector,
			mesh = mesh,
			meshBase = mesh and mesh.Scale,
			vc0 = mesh and mesh.VertexColor,
			sizeBase = (not mesh) and p.Size or nil,
			emissive = p:GetAttribute("Emissive") == true or p:GetAttribute("StarStage") ~= nil, -- lights: fade in >= EMISSIVE_RAMP
			-- theme signature lights: their LocalTransparencyModifier is written by poseLights (band sweep x the piece fade)
			themeLight = rec.themeLightSet ~= nil and rec.themeLightSet[p] == true,
			ltm = nil,
		})
		rec.animated[p] = true
	end
	table.insert(rec.pieces, piece)
	return piece
end

local function orderKey(rec, pivot: Vector3, order: string, name: string): any
	local l = rec.artRot:PointToObjectSpace(pivot - rec.center)
	if order == "-y" then
		return -l.Y
	elseif order == "x" then
		return l.X
	elseif order == "-x" then
		return -l.X
	elseif order == "radial" then
		return Vector2.new(l.X, l.Z).Magnitude
	elseif order == "name" then
		return name
	end
	return l.Y
end

local function buildPieces(rec)
	local clone = rec.clone
	local root = clone.PrimaryPart or clone:FindFirstChild("Root")
	rec.artRot = if root and root:IsA("BasePart") then root.CFrame.Rotation else clone:GetPivot().Rotation
	local bbCF, bbSize = clone:GetBoundingBox()
	rec.center = bbCF.Position
	rec.pieces, rec.animated = {}, {}
	local v = rec.variant
	local anim = if rec.observer then {} else findAnim(clone) -- observers: the cheap whole-model rise
	-- free-build theme signatures: always the whole-model rise (the data has no tracks); the clone's stage1_lights parts
	-- are the moment's own lights, swept bottom to top by poseLights
	rec.themeLightSet = nil
	if rec.entry.themeSig then
		anim = {}
		local set = {}
		for _, node in clone:GetDescendants() do
			if node.Name == "stage1_lights" then
				for _, p in partsOf(node) do
					set[p] = true
				end
			end
		end
		rec.themeLightSet = set
	end
	local generic = {}
	for _, a in anim do
		local name = trackName(a)
		local keys = v.tracks and v.tracks[name]
		local pivot = (a :: any):GetPivot().Position
		if keys then
			newPiece(rec, partsOf(a), pivot, keys, 0)
		elseif v.generic and v.generic.keys then
			table.insert(generic, { inst = a, name = name, pivot = pivot })
		end
		-- an Anim part with neither stays at rest (visible as authored)
	end
	if #generic > 0 then
		local order = v.generic.order or "y"
		for _, g in generic do
			g.k = orderKey(rec, g.pivot, order, g.name)
		end
		table.sort(generic, function(x, y)
			if x.k == y.k then
				return x.name < y.name
			end
			return x.k < y.k
		end)
		local span = tonumber(v.generic.span) or 0
		local n = #generic
		for i, g in generic do
			local off = if n > 1 then span * (i - 1) / (n - 1) else 0
			newPiece(rec, partsOf(g.inst), g.pivot, v.generic.keys, off)
		end
	end
	if #rec.pieces == 0 and #anim == 0 then
		-- no Anim parts (placeholder art) or an observer: the whole model rises from its bottom centre
		local keys = v.model or (if rec.reduced then GENERIC_MODEL.Reduced else GENERIC_MODEL.Mythic)
		local bottom = Vector3.new(bbCF.Position.X, bbCF.Position.Y - bbSize.Y / 2, bbCF.Position.Z)
		local list = {}
		for _, p in partsOf(clone) do
			table.insert(list, p)
		end
		newPiece(rec, list, bottom, keys, 0)
		rec.mode = if rec.observer then "observer" else "model"
	else
		rec.mode = "anim"
	end
	-- non-animated clone parts mirror the real model (star stages may change mid-play)
	rec.mirror = {}
	for c, r in rec.map do
		local mesh = c:FindFirstChildOfClass("SpecialMesh")
		local rmesh = r:FindFirstChildOfClass("SpecialMesh")
		-- QA fix: an ANIMATED light (e.g. the estate's Windows1-3 / PorchLantern / CupolaLight, StarStage 1) is the
		-- signature's own subject: in the clone it shows at its authored transparency (HAC_T0) and is driven by the
		-- track's fade, instead of mirroring the real model's star state (0 stars = hidden = the windows never lit).
		local ownLight = (rec.animated[c] == true and (c:GetAttribute("Emissive") == true or c:GetAttribute("StarStage") ~= nil))
			or (rec.themeLightSet ~= nil and rec.themeLightSet[c] == true)
		if ownLight then
			local t0 = c:GetAttribute("HAC_T0")
			c.Transparency = if type(t0) == "number" then t0 else 0
		end
		table.insert(rec.mirror, { c = c, r = r, anim = rec.animated[c] == true, mesh = mesh, rmesh = rmesh, ownLight = ownLight })
	end
	-- the static star-stage lights would float in mid-air while the tiers below still rise: in the clone they stay
	-- hidden until the `settle` marker (else `crown`) and then fade in over LIGHTS_RAMP (the real model is unaffected)
	rec.stageParts = {}
	if rec.mode == "anim" then
		for _, p in partsOf(clone) do
			if not rec.animated[p] then
				local a = p.Parent
				while a and a ~= clone do
					if STAGE_NODE[a.Name] then
						table.insert(rec.stageParts, p)
						break
					end
					a = a.Parent
				end
			end
		end
	end
	local m = v.markers or {}
	rec.lightsAt = m.settle or m.crown or 0
	rec.stageLtm = nil
	-- theme signatures: each lights part gets a height band from its own pivot when that says something; a FileMesh
	-- holder at the model origin (the Blender import: 1 x 1 x 1 at the bottom centre, the vertices carry the offsets)
	-- does not, and with fewer than two distinct bands every lights part takes ONE stepped ramp, band by band, in step
	-- with the sweep rings (Fx `bands` rise: band i climbs during [(i - 1) / N, i / N] of the span, sine in-out)
	rec.lights = nil
	if rec.themeLightSet and rec.sweep then
		local bottom = bbCF.Position.Y - bbSize.Y / 2
		local H = math.max(bbSize.Y, 0.5)
		local N = rec.sweep.bands
		local list, seen, distinct = {}, {}, 0
		for c in rec.themeLightSet do
			local sm = c:FindFirstChildOfClass("SpecialMesh")
			local y = c:GetPivot().Position.Y
			local band = nil
			if not (sm and sm.MeshType == Enum.MeshType.FileMesh and math.abs(y - bottom) < 0.05) then
				band = math.clamp(math.floor((y - bottom) / H * N) + 1, 1, N)
				if not seen[band] then
					seen[band] = true
					distinct += 1
				end
			end
			local c0 = c:GetAttribute("HAC_C0") -- M10 A14: the real model's lights may be soft; warm to the authored colour
			c0 = if typeof(c0) == "Color3" then c0 else c.Color
			table.insert(list, { part = c, real = rec.map[c], band = band, c0 = c0,
				dim = c0:Lerp(Color3.new(0, 0, 0), 1 - LIGHT_DIM), k = -1, fade = -1 })
		end
		if distinct < 2 then
			for _, L in list do
				L.band = nil
			end
		end
		rec.lights = list
		rec.lightsBanded = distinct >= 2
	end
end

-- theme signature lights: 0 (off) .. 1 (full) for one lights part at time t
local function lightLevel(rec, L, t: number): number
	local sw = rec.sweep
	if sw.pattern == "on" or sw.span <= 0 then
		return if t >= sw.start then 1 else 0 -- reduced: lights simply on
	end
	local N = sw.bands
	local p = (t - sw.start) / sw.span * N -- progress in bands
	local k
	if L.band then
		k = 0.5 - 0.5 * math.cos(math.pi * math.clamp(p - (L.band - 1), 0, 1)) -- its own band, one band long (>= 0.15 s)
	else
		local pc = math.clamp(p, 0, N)
		local i = math.min(math.floor(pc), N - 1)
		k = (i + 0.5 - 0.5 * math.cos(math.pi * math.min(pc - i, 1))) / N -- steps up band by band
	end
	if sw.pattern == "flicker" then
		-- cyberpunk boot-up: two soft dips while the lights come on (0.35 s and 0.3 s long, each half >= 0.15 s:
		-- a flicker you can follow, never a strobe, never brighter than full)
		local u = t - sw.start
		local dip = 0
		if u > 0.15 and u < 0.5 then
			dip = 0.6 * math.sin(math.pi * (u - 0.15) / 0.35)
		elseif u > 0.6 and u < 0.9 then
			dip = 0.3 * math.sin(math.pi * (u - 0.6) / 0.3)
		end
		k *= 1 - dip
	end
	return k
end

-- write the lights: LocalTransparencyModifier = the piece fade combined with the light level, colour warms from dim
local function poseLights(rec)
	local lights = rec.lights
	if not lights then
		return
	end
	local t = rec.t
	local dur = rec.variant.duration
	local fade = math.clamp(rec.pieceFade or 0, 0, 1)
	for _, L in lights do
		local k = lightLevel(rec, L, t)
		local r = L.real
		if r and r.Parent and r.Transparency >= 0.99 then
			-- the real lights are off (fewer stars than stage 1): a preview that settles back off over the last 0.4 s
			-- (reduced: they simply follow the real model), so removing the clone never switches anything in one frame
			k *= if rec.sweep.pattern == "on" then 0 else math.clamp((dur - 0.05 - t) / 0.4, 0, 1)
		end
		k = math.clamp(k, 0, 1)
		if k ~= L.k or fade ~= L.fade then
			L.k, L.fade = k, fade
			local c = L.part
			c.LocalTransparencyModifier = 1 - (1 - fade) * k
			c.Color = L.dim:Lerp(L.c0, k)
		end
	end
end

-- pose one frame (dt: seconds since the last pose, for the light ramps)
local function posePieces(rec, dt: number)
	local bp, bc = rec.bulkParts, rec.bulkCFs
	table.clear(bp)
	table.clear(bc)
	local t = rec.t
	local k = rec.renderScale or 1 -- key `pos` offsets are template studs; the plot model is scaled by RenderScale
	for _, piece in rec.pieces do
		local px, py, pz, rx, ry, rz, sx, sy, sz, fade, glow = sample(piece.keys, t - piece.offset)
		local pivot = CFrame.new(piece.pivot) * rec.artRot * CFrame.new(px * k, py * k, pz * k)
			* CFrame.Angles(math.rad(rx), math.rad(ry), math.rad(rz))
		local rescale = sx ~= piece.sx or sy ~= piece.sy or sz ~= piece.sz
		local refade = fade ~= piece.fade
		local reglow = glow ~= piece.glow
		piece.sx, piece.sy, piece.sz, piece.fade, piece.glow = sx, sy, sz, fade, glow
		rec.pieceFade = fade -- theme signatures: one whole-model piece; poseLights combines it with the light level
		for _, e in piece.parts do
			local p = e.part
			local r = e.relPos
			table.insert(bp, p)
			table.insert(bc, pivot * CFrame.new(r.X * sx, r.Y * sy, r.Z * sz) * e.relRot)
			if rescale then
				local lx, ly, lz = axisScale(e.ax, sx, sy, sz), axisScale(e.ay, sx, sy, sz), axisScale(e.az, sx, sy, sz)
				if e.mesh then
					local b = e.meshBase
					e.mesh.Scale = Vector3.new(b.X * lx, b.Y * ly, b.Z * lz)
				elseif e.sizeBase then
					local b = e.sizeBase
					p.Size = Vector3.new(math.max(b.X * lx, 0.001), math.max(b.Y * ly, 0.001), math.max(b.Z * lz, 0.001))
				end
			end
			if e.themeLight then
				-- written by poseLights below
			elseif e.emissive then
				-- a light never switches on in one frame: its fade-in is slew-limited to EMISSIVE_RAMP (fading out is free)
				local want = math.clamp(fade, 0, 1)
				local cur = e.ltm or want
				if want < cur then
					cur = math.max(want, cur - dt / EMISSIVE_RAMP)
				else
					cur = want
				end
				if cur ~= e.ltm then
					e.ltm = cur
					p.LocalTransparencyModifier = cur
				end
			elseif refade then
				p.LocalTransparencyModifier = math.clamp(fade, 0, 1)
			end
			if reglow and e.mesh and e.vc0 then
				e.mesh.VertexColor = e.vc0 * math.max(glow, 0)
			end
		end
	end
	if #bp > 0 then
		Workspace:BulkMoveTo(bp, bc, Enum.BulkMoveMode.FireCFrameChanged)
	end
	poseLights(rec)
	if #rec.stageParts > 0 then
		local k = 1 - math.clamp((t - rec.lightsAt) / LIGHTS_RAMP, 0, 1)
		if k ~= rec.stageLtm then
			rec.stageLtm = k
			for _, p in rec.stageParts do
				p.LocalTransparencyModifier = k
			end
		end
	end
	-- mirror the real model's own (star stage) state onto the clone: Transparency always, mesh scale for static parts
	for _, m in rec.mirror do
		local c, r = m.c, m.r
		if r.Parent then
			if not m.ownLight and c.Transparency ~= r.Transparency then
				c.Transparency = r.Transparency
			end
			if not m.anim and m.mesh and m.rmesh and m.mesh.Scale ~= m.rmesh.Scale then
				m.mesh.Scale = m.rmesh.Scale
			end
		end
	end
end

-- markers -------------------------------------------------------------------------------------------------------------
local function playFx(rec, stage: string, accentOnly: boolean?)
	local crown, height = rec.crownCF, rec.height
	if not crown then
		crown, height = crownOf(rec)
	end
	-- Suburban pass: how far the focal point sits above the model's bottom (the estate's level motes climb from there;
	-- with focus = CupolaLight the crown is below the bounding-box top, so `height` alone would start them underground)
	local aboveBase = height
	local okb, bcf, bsize = pcall(rec.model.GetBoundingBox, rec.model)
	if okb then
		aboveBase = math.max(crown.Position.Y - (bcf.Position.Y - bsize.Y / 2), 1)
	end
	local fxOpts = {
		stage = stage,
		rarity = rec.entry.rarity,
		theme = rec.entry.theme,
		height = height,
		aboveBase = aboveBase,
		reduced = (rec.reduced or accentOnly) == true,
		observer = rec.observer == true,
		scale = if rec.observer then 0.8 else 1,
	}
	if rec.entry.themeSig then
		-- theme signatures: world-stud geometry from the CollisionBox (RenderScale included), the sweep timing
		local box = collisionBox(rec.model)
		if box then
			fxOpts.footprint = math.max(box.Size.X, box.Size.Z)
			fxOpts.aboveBase = math.max(crown.Position.Y - (box.Position.Y - box.Size.Y / 2), 1)
		elseif okb then
			fxOpts.footprint = math.max(bsize.X, bsize.Z)
		end
		local sw = rec.sweep
		fxOpts.span = if sw and sw.span > 0 then sw.span else nil
		fxOpts.bands = if sw then sw.bands else nil
		fxOpts.signature = rec.entry.themeSig
	end
	call("Fx", "play", fxName(rec.entry), crown, fxOpts)
end

local function playSound(rec)
	if rec.soundDone then
		return
	end
	rec.soundDone = true
	local opts = { rarity = rec.entry.rarity }
	if rec.observer then
		local p = rec.crownCF and rec.crownCF.Position
		if not p or cameraDistance(p) > Signature.SOUND_RANGE then
			return -- no sound beyond 60 studs
		end
		opts.at = p
	end
	call("Sfx", "play", sfxName(rec.entry), opts)
end

local function fireMarkers(rec)
	local m = rec.variant.markers
	local t = rec.t
	if not rec.soundDone and t >= rec.soundAt then
		playSound(rec)
	end
	if m.accent and not rec.fired.accent and t >= m.accent then
		rec.fired.accent = true
		if not rec.observer and not rec.reduced then
			playFx(rec, "accent")
		end
	end
	if m.crown and not rec.fired.crown and t >= m.crown then
		rec.fired.crown = true
		playFx(rec, "crown")
	end
end

-- loop ------------------------------------------------------------------------------------------------------------------
local function anyWork(): boolean
	return current ~= nil or #queue > 0
end

local function stepRecord(rec, dt: number)
	if rec.done then
		return
	end
	local model = rec.model
	if not model.Parent then
		finish(rec, "destroyed")
		return
	end
	if rerendered(rec) then
		finish(rec, "rerender")
		return
	end
	if rec.clone and not rec.clone.Parent then
		finish(rec, "destroyed")
		return
	end
	if IS_STUDIO then
		dt *= math.clamp(tonumber(Signature.debug.timeScale) or 1, 0, 4)
	end
	rec.t += dt
	fireMarkers(rec)
	if rec.done then
		return
	end
	posePieces(rec, dt)
	if rec.t >= rec.variant.duration then
		finish(rec, "done")
	end
end

local function ensureLoop()
	if stepConn or not anyWork() then
		return
	end
	stepConn = RunService.RenderStepped:Connect(function(dt)
		dt = math.min(dt, Signature.MAX_DT)
		local rec = current
		if rec then
			local ok, err = pcall(stepRecord, rec, dt)
			if not ok then
				warn("[HAC] Signature step error:", err)
				stats.errors += 1
				pcall(finish, rec, "error")
			end
		end
		-- queued buildings must not stay hidden for long: snap the stale ones to finished
		local now = os.clock()
		for i = #queue, 1, -1 do
			local q = queue[i]
			if not q.model.Parent then
				table.remove(queue, i)
				pcall(finish, q, "destroyed")
			elseif rerendered(q) then
				table.remove(queue, i)
				pcall(finish, q, "rerender") -- moved / re-rendered while waiting: shown as it is now, no accent
			elseif now - q.queuedAt > Signature.QUEUE_MAX_WAIT then
				table.remove(queue, i)
				pcall(finish, q, "snap")
			end
		end
		if not current and #queue > 0 then
			local nextRec = table.remove(queue, 1)
			local ok, err = pcall(startRecord, nextRec)
			if not ok then
				warn("[HAC] Signature start error:", err)
				stats.errors += 1
				pcall(finish, nextRec, "error")
			end
		end
		if not anyWork() and stepConn then
			stepConn:Disconnect()
			stepConn = nil
		end
	end)
end

-- finish: always gives the real model back, destroys the clone, reports, starts the next queued one -----------------------
function finish(rec, reason: string)
	if rec.done then
		return
	end
	rec.done = true
	rec.reason = reason
	if current == rec then
		current = nil
	end
	local qi = table.find(queue, rec)
	if qi then
		table.remove(queue, qi)
	end
	if rec.clone then
		pcall(function()
			rec.clone:Destroy()
		end)
		rec.clone = nil
	end
	for _, c in rec.conns do
		c:Disconnect()
	end
	local repaired = 0
	pcall(function()
		repaired = showReal(rec)
	end)
	-- a snapped / skipped building still gets its moment: the reduced accent at the crown (once)
	if (reason == "snap" or reason == "skip") and not rec.fired.crown and rec.model.Parent then
		rec.fired.crown = true
		pcall(playFx, rec, "crown", true)
	end
	if reason == "done" then
		stats.finished += 1
	elseif reason == "skip" then
		stats.skipped += 1
	elseif reason == "snap" then
		stats.snapped += 1
	else
		stats.interrupted += 1
	end
	lastResult = { id = rec.id, reason = reason, t = rec.t, mode = rec.mode, repaired = repaired, observer = rec.observer }
	local cb = rec.opts.onDone
	if type(cb) == "function" then
		task.spawn(function()
			local ok, err = pcall(cb, reason)
			if not ok then
				warn("[HAC] Signature onDone:", err)
			end
		end)
	end
	ensureLoop()
end

function startRecord(rec)
	if rec.done then
		return
	end
	if not rec.model.Parent then
		finish(rec, "destroyed")
		return
	end
	current = rec
	rec.started = os.clock()
	rec.t = 0
	rec.reduced = if rec.opts.reducedMotion ~= nil then rec.opts.reducedMotion == true else isReduced()
	-- theme signatures carry a shorter `observer` variant (rise + lights on + crown only); others play `full` cheaply
	local vname = if rec.reduced then "reduced" elseif rec.observer and rec.entry.variants.observer then "observer" else "full"
	rec.variant = rec.entry.variants[vname] or rec.entry.variants.full
	rec.variantName = vname
	if rec.entry.themeSig then
		local sw = rec.variant.sweep or {}
		rec.sweep = {
			start = tonumber(sw.start) or 0,
			span = math.max(tonumber(sw.span) or 0, 0),
			bands = math.clamp(math.floor(tonumber(sw.bands) or 1), 1, 6),
			pattern = sw.pattern or rec.entry.lights or "sweep",
		}
	end
	rec.crownCF, rec.height = crownOf(rec)
	-- clone first (the real model is still as rendered), then hide the real one
	if not makeClone(rec) then
		-- cannot clone (Archivable locked): no motion, the moment is the effect + sound at the crown
		rec.mode = "fx_only"
		rec.pieces, rec.mirror, rec.stageParts = {}, {}, {}
	else
		buildPieces(rec) -- reads the clone's rest pose (unparented, untouched)
		rec.clone.Parent = fxFolder()
		posePieces(rec, 0) -- same frame, before any render: the finished clone never flashes
	end
	if rec.mode ~= "fx_only" then
		hideReal(rec)
	end
	local lead = Signature.SOUND_LEAD[rec.entry.rarity] or 0.6
	rec.soundAt = if rec.reduced then 0 else math.max(0, (rec.variant.markers.crown or 0) - lead)
	stats.played += 1
	if rec.observer then
		stats.observer += 1
	end
	table.insert(rec.conns, rec.model.Destroying:Connect(function()
		task.defer(function()
			pcall(finish, rec, "destroyed")
		end)
	end))
	ensureLoop()
end

-- API -------------------------------------------------------------------------------------------------------------------
local Handle = {}
Handle.__index = Handle

function Handle:isActive(): boolean
	return not self._rec.done
end

function Handle:skip()
	local rec = self._rec
	if not rec.done then
		finish(rec, "skip")
	end
end

function Signature.init(cfg: any?)
	if type(cfg) ~= "table" then
		return
	end
	for _, k in { "Fx", "Sfx" } do
		if cfg[k] ~= nil then
			mods[k] = cfg[k]
		end
	end
	if type(cfg.reducedMotion) == "function" then
		reducedFn = cfg.reducedMotion
	end
	if type(cfg.isHeld) == "function" then
		isHeldFn = cfg.isHeld
	end
	pcall(previewHook) -- Studio only: HAC_SignaturePreview (theme signature captures)
end

function Signature.isPlaying(model: Instance): boolean
	if current and current.model == model then
		return true
	end
	for _, q in queue do
		if q.model == model then
			return true
		end
	end
	return false
end

function Signature.play(model: Model, buildingId: string, opts: any?): any
	opts = if type(opts) == "table" then opts else {}
	if not (typeof(model) == "Instance" and model:IsA("Model") and model.Parent) then
		return nil
	end
	if model:GetAttribute("HAC_Miniature") == true or model:GetAttribute("HAC_SignatureClone") == true then
		return nil -- never on the hatch miniature or on our own clone
	end
	local entry = entryFor(buildingId)
	if not entry then
		return nil
	end
	if Signature.isPlaying(model) then
		return nil -- already playing / queued for this model
	end
	local observer = opts.observer == true
	if observer then
		local ok, pos = pcall(function()
			return model:GetPivot().Position
		end)
		-- World already checked "within OBSERVER_RANGE of the plot" (opts.plotChecked); bought land puts a building up to
		-- ~130 studs from the plot's porch side, so the camera allowance then doubles (still a cheap sanity cap)
		local range = if opts.plotChecked == true then 2 * Signature.OBSERVER_RANGE else Signature.OBSERVER_RANGE
		if not ok or cameraDistance(pos) > range then
			stats.dropped += 1
			return nil
		end
		if current or #queue > 0 then
			stats.dropped += 1
			return nil -- observers never wait and never displace anything
		end
	end
	-- one own moment per building id per session (the server already sends the event once per save per id; this also
	-- covers a second copy or a duplicated route). Studio is exempt so QA can replay `event` / `play` / previews.
	if not observer and opts.preview ~= true and not IS_STUDIO then
		if ownPlayed[buildingId] then
			stats.dropped += 1
			return nil
		end
		ownPlayed[buildingId] = true
	end
	local rec = {
		model = model, id = buildingId, entry = entry, opts = opts, observer = observer,
		attrs = snapshot(model), conns = {}, fired = {}, bulkParts = {}, bulkCFs = {}, t = 0, queuedAt = os.clock(),
		mode = "pending",
		-- Grid.fitModel's render scale (PlotService.prepareModel): SignatureData `pos` offsets are in template studs
		renderScale = math.clamp(tonumber(model:GetAttribute("RenderScale")) or 1, 0.3, 2),
	}
	local handle = setmetatable({ _rec = rec, id = buildingId }, Handle)
	rec.handle = handle
	-- own request while an observer plays: the observer gives way at once
	if not observer and current and current.observer then
		pcall(finish, current, "shed")
	end
	if current then
		if #queue >= Signature.MAX_QUEUE then
			-- third in line: snap to the finished building (it was never hidden) with the reduced accent
			rec.mode = "snap"
			rec.reduced = true
			pcall(function()
				rec.crownCF, rec.height = crownOf(rec)
			end)
			finish(rec, "snap")
			return handle
		end
		rec.mode = "queued"
		hideReal(rec) -- do not show it finished and then rebuild it: it appears when its turn comes (<= 5 s)
		table.insert(queue, rec)
		ensureLoop()
		return handle
	end
	local ok, err = pcall(startRecord, rec)
	if not ok then
		warn("[HAC] Signature start error:", err)
		stats.errors += 1
		pcall(finish, rec, "error")
	end
	return handle
end

function Signature.skip(model: Instance)
	if current and current.model == model then
		pcall(finish, current, "skip")
	end
	for _, q in table.clone(queue) do
		if q.model == model then
			pcall(finish, q, "skip")
		end
	end
end

function Signature.skipAll()
	for _, q in table.clone(queue) do
		pcall(finish, q, "skip")
	end
	if current then
		pcall(finish, current, "skip")
	end
end

function Signature.debugInfo(): any
	local function info(rec)
		return {
			id = rec.id, t = rec.t, mode = rec.mode, observer = rec.observer, reduced = rec.reduced == true,
			variant = rec.variant and (if rec.reduced then "reduced" else "full") or false,
			duration = rec.variant and rec.variant.duration or false, pieces = rec.pieces and #rec.pieces or 0,
			source = rec.entry.source, fx = fxName(rec.entry), sfx = sfxName(rec.entry), model = rec.model:GetFullName(),
			themeSig = rec.entry.themeSig or false, variantName = rec.variantName or false,
			lights = rec.lights and #rec.lights or 0, lightsBanded = rec.lightsBanded == true,
			sweep = rec.sweep or false,
		}
	end
	local q = {}
	for _, r in queue do
		table.insert(q, info(r))
	end
	local ids = {}
	for id, e in Data.buildings do
		ids[id] = e.source
	end
	local themes = {}
	for sig, t in Themes do
		themes[sig] = { rarity = t.rarity, ids = t.ids, full = t.variants and t.variants.full and t.variants.full.duration }
	end
	return {
		current = if current then info(current) else false,
		queue = q,
		stats = table.clone(stats),
		last = lastResult or false,
		data = ids,
		themes = themes,
		loop = stepConn ~= nil,
	}
end

-- Studio-only QA: preview a theme signature on a local copy of one of its buildings (Assets.Buildings/<id>, else a
-- placeholder with three lit window strips, so the band sweep shows even without art), standing 30 studs in front of
-- the camera, removed 1.5 s after the moment. sigId = "<theme>_mythic" | "<theme>_celestial" (any building id works too);
-- id = which building (default: the first of the signature's ids whose asset exists); popts = { reduced = true,
-- observer = true, scale = n (sets RenderScale, as Grid.fitModel would) }. Returns true when a moment started.
-- Also exposed as Players.LocalPlayer.HAC_SignaturePreview:Invoke(sigId, id?, popts?) ("list" -> ids, "all" -> every
-- theme signature 4.5 s apart), because World's HAC_SignatureDebug hook belongs to worker 08.
function Signature.preview(sigId: string, id: string?, popts: any?): boolean
	if not IS_STUDIO then
		return false
	end
	popts = if type(popts) == "table" then popts else {}
	local t = Themes[sigId]
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	local folder = assets and assets:FindFirstChild("Buildings")
	local pick = id
	if not pick and type(t) == "table" and type(t.ids) == "table" then
		for _, bid in t.ids do
			if folder and folder:FindFirstChild(bid) then
				pick = bid
				break
			end
		end
		pick = pick or t.ids[1]
	end
	pick = pick or sigId
	local src = folder and folder:FindFirstChild(pick)
	local preview: Model
	if src and src:IsA("Model") then
		preview = src:Clone()
	else
		-- placeholder: Root + CollisionBox + a body + stage1_lights with three window strips at three heights
		local celestial = type(t) == "table" and t.rarity == "Celestial"
		local h = if celestial then 24 else 18
		preview = Instance.new("Model")
		local function block(name: string, size: Vector3, y: number, parent: Instance): Part
			local p = Instance.new("Part")
			p.Name = name
			p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch = true, false, false, false
			p.Size = size
			p.CFrame = CFrame.new(0, y, 0)
			p.Parent = parent
			return p
		end
		local root = block("Root", Vector3.new(7, 0.2, 7), 0.1, preview)
		root.Transparency = 1
		preview.PrimaryPart = root
		block("CollisionBox", Vector3.new(7.2, h, 7.2), h / 2, preview).Transparency = 1
		local body = block("Body", Vector3.new(6, h, 6), h / 2, preview)
		body.Color = Color3.fromRGB(205, 190, 170)
		local lights = Instance.new("Model")
		lights.Name = "stage1_lights"
		lights.Parent = preview
		for i = 1, 3 do
			local w = block("Window" .. i, Vector3.new(6.1, 0.8, 6.1), h * (0.2 + 0.27 * (i - 1)), lights)
			w.Material = Enum.Material.Neon
			w.Color = Color3.fromRGB(255, 206, 120)
			w:SetAttribute("Emissive", true)
		end
	end
	for _, d in preview:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored, d.CanCollide = true, false
		end
	end
	local s = tonumber(popts.scale)
	if s and math.abs(s - 1) > 1e-3 then
		pcall(function()
			preview:ScaleTo(preview:GetScale() * s)
		end)
		preview:SetAttribute("RenderScale", s)
	end
	local cam = Workspace.CurrentCamera
	local look = if cam then Vector3.new(cam.CFrame.LookVector.X, 0, cam.CFrame.LookVector.Z) else Vector3.new(0, 0, -1)
	look = if look.Magnitude > 0.01 then look.Unit else Vector3.new(0, 0, -1)
	local spot = (if cam then cam.CFrame.Position else Vector3.zero) + look * 30 - Vector3.new(0, 6, 0)
	preview:PivotTo(CFrame.lookAt(spot, spot - look)) -- the art's front (-Z) toward the camera
	local bb, size = preview:GetBoundingBox()
	preview:PivotTo(preview:GetPivot() + Vector3.new(0, spot.Y - (bb.Position.Y - size.Y / 2), 0))
	preview.Name = "HAC_SignaturePreview_" .. pick
	preview.Parent = fxFolder()
	local h = Signature.play(preview, pick, {
		preview = true,
		observer = popts.observer == true,
		plotChecked = true,
		reducedMotion = if popts.reduced ~= nil then popts.reduced == true else nil,
		onDone = function()
			task.delay(1.5, function()
				preview:Destroy()
			end)
		end,
	})
	if not h then
		preview:Destroy()
		return false
	end
	return true
end

function previewHook()
	if not (IS_STUDIO and RunService:IsRunning() and RunService:IsClient()) then
		return
	end
	local player = game:GetService("Players").LocalPlayer
	if not player or player:FindFirstChild("HAC_SignaturePreview") then
		return
	end
	local hook = Instance.new("BindableFunction")
	hook.Name = "HAC_SignaturePreview"
	hook.OnInvoke = function(sigId: any, id: any, popts: any): any
		if sigId == "list" then
			local out = {}
			for sig, t in Themes do
				out[sig] = t.ids
			end
			return out
		elseif sigId == "all" then
			local sigs = {}
			for sig in Themes do
				table.insert(sigs, sig)
			end
			table.sort(sigs)
			task.spawn(function()
				for _, sig in sigs do
					Signature.preview(sig, nil, if type(id) == "table" then id else nil)
					task.wait(4.5)
				end
			end)
			return sigs
		end
		return Signature.preview(tostring(sigId), if type(id) == "string" then id else nil,
			if type(id) == "table" then id else popts)
	end
	hook.Parent = player
end

-- leaving / resetting everything: no clone left, every real model given back
function Signature.stopAll()
	Signature.skipAll()
end

return Signature
