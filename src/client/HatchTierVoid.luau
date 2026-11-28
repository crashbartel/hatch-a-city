--!nonstrict
-- HatchTierVoid (M13P3 B61, docs/M13_PART3_CONTRACT.md A6 / A7): the Void Legendary "Star-stitch" reveal, called by
-- HatchSequence through the tier registry key "void:Legendary" (an egg + rarity entry: no camera, no screen effect;
-- Legendary's rules; it holds the Fx showcase budget for its own lights). It runs on the Legendary motion data (charge
-- 0.60-1.80, pop 1.80, land 3.60, card 4.00). Round 2: the charge builds (spiral motes, a contracting ring, violet
-- sparks and light, the egg glowing violet); a short indigo-and-gold pop; the lid hinges back and the shell sinks (the
-- data's tracks); the building assembles at the Legendary presentation height, side-stepped out from behind the avatar,
-- piece by piece: a rising tick and a gold seam ring per piece, the telescope last with the biggest stitch and a
-- squash-and-settle of the whole cottage; the windows light with the trim; the sting; one Void ring with a gold edge,
-- a lilac rim light, a sparkle rising off the telescope.
-- Everything it makes goes on the sequence's restore list (a skip or any exit removes it at once); the building model is
-- local only. "Less motion" never reaches this module (HatchSequence plays the existing short version).
--
-- Art: ReplicatedStorage.HAC.Assets.Void.<buildingId> (studio/ImportVoid.luau + VoidManifest.luau, set void_v1): a Model
-- holding the build pieces (PIECES names, found at any depth: Anim/<piece>), all sharing one origin (base centre on the
-- ground, front -Z), each with attributes Centre / Top; the model's LightsShowWith piece also brings stage1_lights (the
-- window glow). Mesh holders or plain Parts are posed the same way. M13P3 B72: HatchSequence asks M.template(id) first and
-- plays the existing Legendary reveal for a Void Legendary without a template (art not installed yet). Reached by a real
-- hatch of a `void` egg (the Phase A `voidReveal` debug stub is gone; Studio test: HAC_Debug grant + forceNextRoll).
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")
local Lighting = game:GetService("Lighting")

local M = {}
M.chargeCue = "void_charge"

-- colours: night / normal ground, and day on snow (Fx.brightGround < 1: deeper and more saturated, never brighter)
local VOID, VOID_DAY = Color3.fromRGB(150, 120, 255), Color3.fromRGB(64, 34, 190)
local GOLD, GOLD_DAY = Color3.fromRGB(255, 200, 70), Color3.fromRGB(240, 160, 20)
local SINK = 0.2 -- studs into the nest (HatchSequence's MINI_SINK)
local GLOW_TEX = "rbxasset://textures/whiteCircle.png" -- World's night window glow route (a textured FileMesh glows)
-- build order (contract section 3), start time (sequence s), how it arrives (rise from below / drop from above / scale
-- up in place), distance in native studs, duration, seam ring radius (native studs). The stitch (tick + gold ring)
-- fires when the piece first reaches its seat (t + 0.6 dur, the overshoot), 0.2 s apart, rising into the sting.
local PIECES = {
	{ name = "foundation", t = 2.02, how = "rise", dist = 1.5, dur = 0.28, r = 3.6 },
	{ name = "walls", t = 2.22, how = "rise", dist = 3, dur = 0.28, r = 2.6 },
	{ name = "roof", t = 2.42, how = "drop", dist = 3, dur = 0.28, r = 3.1 },
	{ name = "trim", t = 2.62, how = "scale", dist = 0, dur = 0.28, r = 2.7 }, -- + the window lights
	{ name = "chimney", t = 2.82, how = "drop", dist = 2.5, dur = 0.28, r = 0.9 },
	{ name = "signature", t = 3.02, how = "drop", dist = 5, dur = 0.30, r = 1.4 }, -- the telescope: the biggest stitch
}
M.PIECES = PIECES
M.beats = {}
for i, p in PIECES do
	p.index = i
	p.hit = p.t + 0.6 * p.dur
	M.beats["stitch_" .. p.name] = p.hit
end
M.SQUASH = { t = PIECES[#PIECES].hit, dur = 0.3 } -- the whole cottage squashes and settles as the telescope lands
M.STING = PIECES[#PIECES].hit + 0.2 -- the Legendary sting one tick step after tick 6 (B64: D5..Bb5, then C5)
M.beats.sting = M.STING
M.lateSting = true -- HatchSequence: do not play the rarity sound at `rise`

local function backOut(u: number): number
	local v = u - 1
	return 1 + 2.70158 * v * v * v + 1.70158 * v * v
end

local function template(id: string): Model?
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	local folder = assets and assets:FindFirstChild("Void")
	local m = folder and folder:FindFirstChild(id)
	return if m and m:IsA("Model") then m else nil
end
M.template = template

local function colours(api): (Color3, Color3, boolean)
	local dim = api.Fx ~= nil and type(api.Fx.brightGround) == "function" and api.Fx.brightGround() < 1
	return if dim then VOID_DAY else VOID, if dim then GOLD_DAY else GOLD, dim
end

-- the building, cloned, scaled to `height` and split into pieces: { name, parts = {{part, rel (native CFrame from the
-- origin), size, mesh, meshBase, light, c0}}, c (native centre), top, def }
local function build(api, height: number)
	local src = template(api.buildingId)
	if not src then
		return nil
	end
	local m = src:Clone()
	m.Name = "HAC_VoidReveal"
	local origin = src:GetPivot()
	local _, size = src:GetBoundingBox() -- mesh holders are 1 x 1 x 1 at the origin: the importer's Height attribute wins
	local k = height / math.max(tonumber(src:GetAttribute("Height")) or size.Y, 0.1)
	local pieces = {}
	for _, def in PIECES do
		local node = m:FindFirstChild(def.name, true) -- void_v1: Anim/<piece> (one mesh Part); stand-in: a child Model
		if node then
			local list, sum, n = {}, Vector3.zero, 0
			local all = if node:IsA("BasePart") then { node } else {}
			local extra = if def.name == src:GetAttribute("LightsShowWith") then m:FindFirstChild("stage1_lights", true) else nil
			for _, x in { node, extra } do -- the window glow (stage1_lights) appears with the trim (B63)
				for _, d in x:GetDescendants() do
					if d:IsA("BasePart") then
						table.insert(all, d)
					end
				end
			end
			if extra and extra:IsA("BasePart") then
				table.insert(all, extra)
			end
			for _, p in all do
				local mesh = p:FindFirstChildOfClass("SpecialMesh")
				local file = mesh and mesh.MeshType == Enum.MeshType.FileMesh
				p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch = true, false, false, false
				p.LocalTransparencyModifier = 1
				local rel = origin:ToObjectSpace(p.CFrame)
				table.insert(list, { part = p, rel = rel, size = p.Size, mesh = if file then mesh else nil,
					meshBase = if file then mesh.Scale else nil, light = extra ~= nil and p:IsDescendantOf(extra) and p.Material == Enum.Material.Neon,
					c0 = p.Color })
				sum += rel.Position
				n += 1
			end
			if n > 0 then
				local c = node:GetAttribute("Centre")
				local top = node:GetAttribute("Top")
				c = if typeof(c) == "Vector3" then c else sum / n
				top = tonumber(top) or c.Y
				table.insert(pieces, { name = def.name, def = def, parts = list, shown = false, c = c, top = top,
					bottom = math.max(2 * c.Y - top, 0) })
			end
		end
	end
	for _, d in m:GetDescendants() do
		if d:IsA("Script") or d:IsA("LocalScript") then
			d:Destroy()
		end
	end
	return { model = m, pieces = pieces, k = k, h = height, w = math.max(size.X, size.Z) * k }
end

-- the whole-cottage squash at the telescope's landing: (sx, sy), 1 outside it
local function squash(t: number): (number, number)
	local v = (t - M.SQUASH.t) / M.SQUASH.dur
	if v <= 0 or v >= 1 then
		return 1, 1
	end
	local q = math.sin(math.pi * v) * (1 - 0.3 * v)
	return 1 + 0.05 * q, 1 - 0.09 * q
end

-- every piece at sequence time t: hidden before its start, then a rise / drop / scale with a back-out overshoot about
-- its own centre; the squash scales the whole cottage about its base; the window lights glow at night once the trim
-- has landed (whiteCircle texture + VertexColor ramped to 2.8 x their colour over 0.3 s, World's window route)
local function poseAll(b, base: CFrame, t: number, night: boolean, bp, bc)
	local sx, sy = squash(t)
	local sq = sx ~= 1 or b.wasSquash
	b.wasSquash = sx ~= 1
	for _, pc in b.pieces do
		local def = pc.def
		local u = math.clamp((t - def.t) / def.dur, 0, 1)
		local visible = t >= def.t
		if visible ~= pc.shown then
			pc.shown = visible
			for _, x in pc.parts do
				x.part.LocalTransparencyModifier = if visible then 0 else 1
			end
		end
		local lightU = if night and def.name == "trim" then math.clamp((t - def.t - def.dur) / 0.3, 0, 1) else 0
		if visible and (u < 1 or sq or not pc.settled or (lightU > 0 and lightU < 1) or (lightU >= 1 and not pc.lit)) then
			pc.settled = u >= 1
			local e = backOut(u)
			local dy = if def.how == "rise" then -def.dist * (1 - e) elseif def.how == "drop" then def.dist * (1 - e) else 0
			local s = if def.how == "scale" then math.max(e, 0.01) else 0.8 + 0.2 * e
			local k, c = b.k, pc.c
			for _, x in pc.parts do
				local L = (c + (x.rel.Position - c) * s) * k + Vector3.new(0, dy * k, 0)
				table.insert(bp, x.part)
				table.insert(bc, base * CFrame.new(L.X * sx, L.Y * sy, L.Z * sx) * x.rel.Rotation)
				local sv = Vector3.new(sx, sy, sx) * (k * s)
				if x.mesh then
					x.mesh.Scale = x.meshBase * sv
					if x.light and lightU > 0 then
						if x.mesh.TextureId ~= GLOW_TEX then
							x.mesh.VertexColor = Vector3.new(x.c0.R, x.c0.G, x.c0.B) -- from the plain colour: never a white flash
							x.mesh.TextureId = GLOW_TEX
						end
						x.mesh.VertexColor = Vector3.new(x.c0.R, x.c0.G, x.c0.B) * (1 + 1.8 * lightU)
					end
				else
					x.part.Size = x.size * sv
				end
			end
			pc.lit = lightU >= 1
		end
	end
end

-- a piece's seam (where it joins: its bottom; the foundation's top) and its top, world, as assembled
local function seamOf(b, base: CFrame, pc): (CFrame, Vector3)
	local k = b.k
	local y = if pc.name == "foundation" then pc.top else pc.bottom
	local at = base * CFrame.new(pc.c.X * k, y * k, pc.c.Z * k)
	return CFrame.new(at.Position), Vector3.new(0, (pc.top - y) * k, 0)
end

-- the charge: the egg's own meshes (lid, shell, whole egg) brighten toward violet from `charge` to `pop`
local function eggGlow(api)
	local egg = api.egg
	if typeof(egg) ~= "Instance" then
		return nil
	end
	local list = {}
	for _, d in egg:GetDescendants() do
		if d:IsA("SpecialMesh") then
			table.insert(list, { mesh = d, vc0 = d.VertexColor })
		end
	end
	api.restore("fx", function()
		for _, e in list do
			if e.mesh.Parent then
				e.mesh.VertexColor = e.vc0
			end
		end
	end)
	return list
end

function M.onMarker(api, name: string): boolean?
	local col, gold, dim = colours(api)
	local mk = api.data.markers
	if name == "charge" then
		-- the Fx showcase budget for this one sequence (3 lights: charge, rim, window); back on the restore list
		local Fx = api.Fx
		if Fx and type(Fx.showcase) == "function" and Fx.showcase(api, true) ~= nil then
			api.restore("budget", function()
				Fx.showcase(api, false)
			end)
		end
		-- a Void building that also exists as an ordinary building (Phase B) gets a generic miniature: keep it unseen
		local mini = api.mini()
		if mini then
			for _, d in mini:GetDescendants() do
				if d:IsA("BasePart") then
					d.Transparency = 1
				end
			end
		end
		local seam = api.seam()
		api.fx("void_charge", seam, { color = col, gold = gold, dim = dim, dur = mk.pop - mk.charge, radius = 8,
			y = api.frame:PointToObjectSpace(seam.Position).Y * -1 - 0.25, peak = 1.2 })
		local glow = eggGlow(api)
		-- the stage: the Legendary presentation height, side-stepped out from behind the avatar (HatchSequence's rule)
		local height = api.presentHeight()
		local b = build(api, height)
		api._void = b
		local shift = if b then api.sideStep(b.w, 0.2) else 0
		local base = api.frame * CFrame.new(shift, -SINK, 0)
		api._base = base
		M._stage = { height = height, k = b and b.k or false, width = b and b.w or false, shift = shift }
		local bind = "HAC_VoidStitch_" .. tostring(api)
		local bp, bc = {}, {}
		RunService:BindToRenderStep(bind, Enum.RenderPriority.Last.Value, function()
			local t = api.t()
			if glow then
				local u = math.clamp((t - mk.charge) / math.max(mk.pop - mk.charge, 0.1), 0, 1)
				if t >= mk.pop then
					u = 0
				end
				for _, e in glow do
					if e.mesh.Parent then
						e.mesh.VertexColor = e.vc0 * Vector3.new(1 + 0.35 * u, 1 + 0.12 * u, 1 + 0.75 * u)
					end
				end
				if t >= mk.pop then
					glow = nil
				end
			end
			if b then
				table.clear(bp)
				table.clear(bc)
				poseAll(b, base, t, Lighting.Brightness < 1.5, bp, bc)
				if #bp > 0 then
					Workspace:BulkMoveTo(bp, bc, Enum.BulkMoveMode.FireCFrameChanged)
				end
			end
		end)
		if b then
			b.model.Parent = Workspace
		end
		api.restore("fx", function()
			RunService:UnbindFromRenderStep(bind)
			if b then
				b.model:Destroy()
			end
		end)
	elseif name == "pop" then
		api.fx("void_pop", api.seam(), { color = col, gold = gold, dim = dim, size = 3 })
		api.sfx("void_lid")
		return true
	elseif name == "rise" then
		local b = api._void
		if b then -- the rim light behind and above the building while it assembles, out at `land`
			api.fx("void_rim", api._base * CFrame.new(0, b.h * 0.9 + 1.5, 2.5 + b.h * 0.3), { color = VOID, range = b.h + 8,
				up = 0.45, hold = math.max(mk.land - mk.rise - 0.45, 0.2), down = 0.5 })
		end
		return true
	elseif name == "land" then
		local b = api._void
		-- y: 0.3 below the egg anchor (the base already sits SINK below it; lower and the porch hides the ring)
		api.fx("void_ring", api._base or api.frame, { color = col, gold = gold, dim = dim, radius = 10, y = SINK - 0.3 })
		if b then
			for _, pc in b.pieces do
				if pc.name == "signature" then
					local at, top = seamOf(b, api._base, pc)
					api.fx("void_rise", at + top, { color = col, gold = gold, dim = dim, rise = 4, dur = 1.2 })
				end
			end
		end
		api.sfx("void_sparkle")
		return true
	end
	return nil
end

function M.onBeat(api, name: string)
	if name == "sting" then
		api.raritySound("hatch_sting_legendary")
		return
	end
	local pname = string.match(name, "^stitch_(.+)$")
	if not pname then
		return
	end
	local col, gold, dim = colours(api)
	local b = api._void
	for _, def in PIECES do
		if def.name == pname then
			api.sfx("void_tick_" .. def.index)
			for _, pc in (if b then b.pieces else {}) do
				if pc.name == pname then
					local at, top = seamOf(b, api._base, pc)
					local big = pname == "signature"
					api.fx("void_stitch", at, { color = col, gold = gold, dim = dim, radius = def.r * b.k, top = top, big = big })
					if pname == "trim" then -- one soft warm light inside as the windows light (inside the showcase cap)
						api.fx("void_window", api._base * CFrame.new(0, b.h * 0.35, 0), { up = 0.3, hold = 1.2, down = 0.4,
							peak = if Lighting.Brightness < 1.5 then 0.9 else 0.4 })
					end
				end
			end
		end
	end
end

return M
