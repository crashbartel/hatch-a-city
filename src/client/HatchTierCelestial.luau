--!nonstrict
-- HatchTierCelestial (M11): the Celestial "descends from the sky" content (docs/m11/HATCH_TIERS_SPEC.md), called by
-- HatchSequence through the tier registry (contract: the header of HatchSequence.luau). B21's stub made to land by B23
-- (docs/m11/B23_celestial.md). Every effect is an Fx plan played through api.fx (a skip / any exit stops it from the
-- restore list); camera track, dusk ramp and the window flare come from the motion data and run in HatchSequence.
-- The "stage" (started at charge, one RenderStepped binding driven by the SEQUENCE clock, so it freezes / skips with it):
--   * the player's own avatar and the plot's own sign and entrance post fade out while the camera is taken (never in
--     front of the egg / building; Q5 N1), back at the camera hand-back;
--   * the sky answers the dusk: stars and aurora come in even by day (NightSky.hatchSky), and a sky rift opens above
--     the building, which descends out of it (falling motes beneath it), and closes after the touchdown.
-- Everything the stage changes is undone by ONE restore entry of kind "camera": the camera hand-back, "Less motion",
-- going away, respawn, skip, error and the watchdog all run it. The star finial (ruling R11-23) rises and fades as the
-- card arrives and is on the restore list like every other effect.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local M = {}

local WHITE = Color3.new(1, 1, 1)

local function posed(api, p: Vector3, t: number?): Vector3 -- a native-size outline point, posed, in frame space
	local cf, k = api.building(t)
	return api.frame:PointToObjectSpace(cf * (p * k))
end
local function ramp(t: number, a: number, b: number): number
	return math.clamp((t - a) / (b - a), 0, 1)
end
local function smooth(x: number): number
	return x * x * (3 - 2 * x)
end
-- The local dusk falls with the data (3.20 .. 3.70) and lifts in three steps (round 2, docs/m11/B23_celestial.md; the
-- data's linear 5.0 .. 5.8 lift met the camera's swing down to the bright porch: +0.136 mean luminance in 0.133 s in Q3's
-- clip): half of it while the camera still holds on the building (4.60 .. 5.15), none while the camera swings down
-- (5.15 .. 5.70, the porch alone brightens the frame by about 0.4 / s there), the other half 5.70 .. 6.45, partly under
-- the result card's backdrop (6.00 ..). Screen luminance follows about exp(-1.03 x weight) x the undimmed frame (measured).
local LIFT = { 4.6, 5.15, 5.7, 6.45 }
-- 0..1 weight of the local dusk at sequence time t
local function duskW(d, t: number): number
	local k = type(d.screen) == "table" and d.screen.dusk
	if type(k) ~= "table" then
		return 0
	end
	local down = if t < LIFT[2] then 1 - 0.5 * ramp(t, LIFT[1], LIFT[2]) else 0.5 * (1 - ramp(t, LIFT[3], LIFT[4]))
	return math.min(ramp(t, k.t0, k.t1), down)
end
-- the dusk look scaled by w (ColorCorrection values are linear in the sequence's ramp weight)
local function scaled(look, w: number)
	return { brightness = look.brightness * w, contrast = look.contrast * w, saturation = look.saturation * w,
		tint = WHITE:Lerp(look.tint, w) }
end
-- the hatch sky (stars, aurora) and the rift follow the dusk but fade out completely 4.60 .. 5.30 (round 3, Q3r3 clip: by
-- day the whole layer vanished in one frame at +5.20): monotonic (both terms only fall after 4.6), gone before the camera
-- swings down to the porch; at night NightSky keeps its own weights, so this only removes what the hatch added
local SKY_OUT = { 4.6, 5.3 }
local function skyOut(t: number): number
	return 1 - smooth(ramp(t, SKY_OUT[1], SKY_OUT[2]))
end
local function night(): boolean
	local ok, info = pcall(function()
		return require(script.Parent:FindFirstChild("NightSky") :: any).info()
	end)
	return ok and type(info) == "table" and (info.weights.stars or 0) > 0.5
end
local function skyTemplate(name: string): BasePart?
	local a = ReplicatedStorage:FindFirstChild("HAC")
	a = a and a:FindFirstChild("Assets")
	a = a and a:FindFirstChild("NightSky")
	local t = a and a:FindFirstChild(name)
	return if t and t:IsA("BasePart") and t:FindFirstChildOfClass("SpecialMesh") then t else nil
end
local function cloneSky(name: string, tint: Color3, vc: number): (BasePart?, SpecialMesh?)
	local t = skyTemplate(name)
	if not t then
		return nil, nil
	end
	local p = t:Clone()
	p.Name = "HAC_Celestial_" .. name
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
	p.Transparency = 1
	local m = p:FindFirstChildOfClass("SpecialMesh") :: SpecialMesh
	m.VertexColor = Vector3.new(tint.R, tint.G, tint.B) * vc
	m.Scale = Vector3.one * 0.01
	p.Parent = Workspace
	return p, m
end

-- the stage: avatar fade, the day sky and the rift (see the header)
local RIFT_R = 7 -- studs (mesh radius 20 at Scale 1)
local function startStage(api)
	local d = api.data
	local lp = Players.LocalPlayer
	-- M13P3 B65 (R11-39): the avatar, sign and post go through HatchSequence's shared stage (originals saved once there,
	-- put back by its "camera" restore entry); a Celestial that finds the stage held (another big hatch has the camera)
	-- hides nothing
	local fadeAvatar = api.stage()
	local props = {} -- the plot's sign / entrance post parts, decals and SurfaceGuis (their text ignores LocalTransparencyModifier)
	if fadeAvatar then
		-- the plot's own sign and entrance post stand on the porch beside the middle / end cradles and filled a third of
		-- the takeover frame or shortened the camera (Q5 N1): they fade with the avatar (this player's view only)
		local plot = api.cradle and api.cradle.Parent and api.cradle.Parent.Parent
		for _, n in { "Sign", "EntrancePost" } do
			local m = plot and plot:FindFirstChild(n)
			for _, x in (if m then m:GetDescendants() else {}) do
				if x:IsA("BasePart") or x:IsA("Decal") or x:IsA("SurfaceGui") then
					table.insert(props, x)
				end
			end
		end
	end
	-- the rift sits just above the building's top where the descent starts; it opens after the pop, closes after touchdown
	local ol = api.outline()
	local tDesc = (type(d.beats) == "table" and d.beats.descend) or 3.4
	local cfD, kD = api.building(tDesc)
	local topY = api.frame:PointToObjectSpace(cfD.Position).Y + (if ol then ol.h * kD else 6)
	local riftCF = api.frame * CFrame.new(0, topY + 1.2, 0)
	local tint = api.color:Lerp(WHITE, 0.3)
	local rift, riftM = cloneSky("sky_rift", tint, 2.0)
	local riftVC = if riftM then riftM.VertexColor else Vector3.one
	local motes, motesM = cloneSky("falling_motes", tint:Lerp(WHITE, 0.5), 2.4)
	local tLand = d.markers.land
	local undoSky = nil
	local ok, NightSky = pcall(function()
		return require(script.Parent:FindFirstChild("NightSky") :: any)
	end)
	if ok and type(NightSky) == "table" and type(NightSky.hatchSky) == "function" then
		undoSky = NightSky.hatchSky(function()
			local t = api.t()
			return math.min(duskW(d, t), skyOut(t))
		end)
	end
	local bind = "HAC_CelestialStage_" .. tostring(api):sub(-8)
	-- by day the dusk goes deeper so the sky, the star and the window flare read (one-way darkening over 0.5 s); at
	-- night the scene is dark already, so the dusk is shallow (round 2, Q3: the data's night look took the plot down to
	-- 0.044 mean luminance at 3.8)
	local k = type(d.screen) == "table" and d.screen.dusk
	local look = if night() then { brightness = -0.03, contrast = 0.02, saturation = -0.12, tint = Color3.new(0.92, 0.95, 1) }
		else { brightness = -0.2, contrast = 0.08, saturation = -0.2, tint = Color3.new(0.74, 0.8, 1) }
	local held = false
	if type(k) == "table" then
		-- segment 1: full look, lifting linearly from LIFT[1] so that it is at half exactly at LIFT[2]
		api.dusk(k.t0, k.t1, LIFT[1], LIFT[1] + 2 * (LIFT[2] - LIFT[1]), look)
	end
	local function step()
		local t = api.t()
		if type(k) == "table" and not held and t >= LIFT[2] then
			held = true -- segment 2: half the look, held until LIFT[3], then lifting to nothing at LIFT[4]
			api.dusk(k.t0, k.t1, LIFT[3], LIFT[4], scaled(look, 0.5))
		end
		if fadeAvatar then
			-- out at once when the camera is taken (a 0.05 s fade still left 2 covering frames and a camera shortened by the
			-- entrance post in the per-frame check: Q5); back with the camera itself: this entry is of kind "camera", so the
			-- hand-back restores it in the same frame
			local ch = lp and lp.Character
			if ch then
				for _, x in ch:GetDescendants() do
					if x:IsA("BasePart") or x:IsA("Decal") then
						api.stageSet(x, 1)
					end
				end
			end
			for _, x in props do
				if x.Parent then
					api.stageSet(x, if x:IsA("SurfaceGui") then false else 1)
				end
			end
		end
		-- rift: opens 3.15 .. 3.6 (grows, fades in, turns slowly), holds through the descent, widens and fades 0.3 s
		-- after touchdown (0.6 s): every change >= 0.15 s, a ring in the sky, far from 10 % of the screen
		local open = smooth(ramp(t, 3.15, 3.6))
		local close = smooth(ramp(t, tLand + 0.3, tLand + 0.9))
		local vis = open * (1 - close) * skyOut(t)
		if rift and riftM then
			rift.Transparency = 1 - vis * 0.85
			riftM.VertexColor = riftVC * (0.5 + 0.5 * vis) -- the glow dims with it, so no faint bright ring is left at the end
			riftM.Scale = Vector3.one * (RIFT_R / 20) * (0.25 + 0.75 * open + 0.2 * close)
			rift.CFrame = riftCF * CFrame.Angles(0, t * 0.35, 0)
		end
		if motes and motesM then
			-- motes fall from the rift down to the nest through the descent
			local mv = smooth(ramp(t, 3.3, 3.7)) * (1 - smooth(ramp(t, tLand, tLand + 0.5)))
			local h = math.max(topY, 4)
			motes.Transparency = 1 - mv * 0.75
			motesM.Scale = Vector3.new(0.7, h / 29.5, 0.7)
			motes.CFrame = api.frame * CFrame.new(0, h / 2 + 0.6, 0) * CFrame.Angles(0, -t * 0.25, 0)
		end
	end
	step() -- this frame already: the avatar and the sign are gone before the camera's first taken frame
	RunService:BindToRenderStep(bind, Enum.RenderPriority.Camera.Value + 2, step)
	api.restore("camera", function()
		RunService:UnbindFromRenderStep(bind) -- the stage's own entry (added earlier, runs later) puts the avatar / sign / post back
		if undoSky then
			undoSky()
		end
		if rift then
			rift:Destroy()
		end
		if motes then
			motes:Destroy()
		end
	end)
end

-- a glow whose emitted sprites must go AT ONCE on any exit (Fx.stop lets emitted particles fade over their life)
local function glowFx(api, name: string, at, opts)
	local rec = api.fx(name, at, opts)
	local Fx = api.Fx
	if rec and Fx and Fx.clearNow then
		api.restore("fx", function()
			Fx.clearNow(rec)
		end)
	end
	return rec
end

function M.onMarker(api, name: string): boolean?
	if name == "charge" then
		startStage(api)
		-- the egg lifts: a glow under it, shimmer round it, trails behind the three orbiting shards (from 1.00)
		api.fx("halo_glow", api.frame * CFrame.new(0, 0.6, 0), { dur = 2.2, size = 6, color = api.color:Lerp(WHITE, 0.5) })
		api.fx("mote_field", api.frame, { dur = 2.4, radius = 2.4, follow = function()
			local e = api.piece("Egg")
			return if e then CFrame.new(e.Position) else nil, 1
		end })
		api.fx("orbit_trails", api.frame, { delay = 0.4, dur = 2.0, length = 1.8, width = 0.6, targets = function()
			return { api.piece("Shard1"), api.piece("Shard2"), api.piece("Shard3") }
		end })
	elseif name == "pop" then
		-- the egg bursts into light and the light shoots up into the constellation, where a second burst frames the
		-- building as it appears
		local seam = api.seam()
		local cf, k = api.building(api.data.markers.pop)
		local ol = api.outline()
		local mid = api.frame:PointToObjectSpace(cf.Position) + Vector3.new(0, (if ol then ol.h * k else 4) * 0.5, 0)
		api.fx("starburst", seam, { rarity = api.rarity, color = api.color, airy = true, size = 4.5 })
		api.fx("trace_outline", api.frame, { lines = { { api.frame:PointToObjectSpace(seam.Position), mid } }, t = 0.18, hold = 0.3,
			width = 0.5, glint = false, color = api.color:Lerp(WHITE, 0.4) })
		api.fx("starburst", api.frame * CFrame.new(mid), { rarity = api.rarity, color = api.color, airy = true, size = 7 })
		api.sfx("hatch_pop_celestial")
		return true
	elseif name == "rise" then
		return true -- the generic rarity ring would sit at the empty nest (the building is aloft)
	elseif name == "land" then
		local ol = api.outline()
		local t = api.data.markers.land
		local corners, R = nil, 10
		if ol then
			local _, k = api.building(t)
			local hw = ol.w * k * 0.5 + 0.3
			corners = {}
			for _, s in { { -1, -1 }, { 1, -1 }, { -1, 1 }, { 1, 1 } } do
				table.insert(corners, Vector3.new(s[1] * hw, 0.3, s[2] * hw))
			end
			R = math.clamp(ol.w * k * 2.5, 8, 12)
		end
		-- halo 18 again (lead): the plan's sprite now fades to fully clear, so it no longer dies in one frame
		glowFx(api, "touchdown_ring", api.frame, { radius = R, snow = api.snowing(), corners = corners, halo = 18,
			haloY = if ol then ol.h * 0.3 else 2.5, color = api.color:Lerp(WHITE, 0.35) })
		api.fx("shock_rings", api.frame, { n = 2, radius = R * 1.4, stagger = 0.14, dur = 1.0, color = api.color })
		return true -- the sting's hit is the touchdown sound
	end
	return nil
end

function M.onBeat(api, name: string)
	local d = api.data
	local c = d.constellation
	local i = tonumber(string.match(name, "^star_(%d+)$"))
	if i then
		api.sfx("star_tick_" .. math.min(i, 5))
		local ol = api.outline()
		if i == 1 and ol and c then
			-- the building's outline as a constellation, drawn larger than the building will be (it appears inside it):
			-- x 1.7 about its centre, at least half as wide as tall, in the plane facing the authored camera
			local pts, times = {}, {}
			local centre = Vector3.zero
			for j, p in ol.keys do
				pts[j] = posed(api, p, c.pose)
				centre += pts[j]
				times[j] = (c.stars[j] or c.stars[#c.stars]) - c.stars[1]
			end
			centre /= #pts
			local lo, hi, wd = math.huge, -math.huge, 0
			for _, p in pts do
				lo, hi, wd = math.min(lo, p.Y), math.max(hi, p.Y), math.max(wd, math.abs(p.X - centre.X))
			end
			local sy = 1.7
			local sx = math.max(sy, 0.25 * (hi - lo) * sy / math.max(wd, 0.1))
			for j, p in pts do
				local q = p - centre
				pts[j] = centre + Vector3.new(q.X * sx, q.Y * sy, q.Z * sx)
			end
			local cam = api.cameraAt(c.pose) -- drawn in the plane facing the authored camera, not the building's front
			local face = if cam then Vector3.new(cam.X, 0, cam.Z) else nil
			api.fx("celestial_constellation", api.frame, { points = pts, times = times, scatterAt = c.scatter - c.stars[1],
				scatter = 0.7, size = 4.5, width = 0.45, face = face })
			-- a faint night-sky twinkle field around and behind it, until the descent
			api.fx("celestial_twinkles", api.frame, { centre = centre, w = 30, h = 18, n = 18, dur = 2.0, face = face }) -- births 1.8 .. 3.8, life 1.4: all gone by 5.2
		end
	elseif name == "sting" then
		api.raritySound("hatch_sting_celestial") -- its hit is 1,610 ms in: touchdown at 4.21
	elseif name == "descend" then
		local ol = api.outline()
		if ol then
			local function top()
				local cf, k = api.building()
				return { cf * CFrame.new(0, ol.h * k + 0.6, 0) }
			end
			api.fx("orbit_trails", api.frame, { targets = top, dur = d.markers.land - d.beats.descend, length = 3.5, width = 0.6 })
			api.fx("mote_field", api.frame, { dur = 1.2, radius = math.max(ol.w * 0.35, 1.5), follow = function()
				local cf, k = api.building()
				return cf * CFrame.new(0, ol.h * k * 0.5, 0), 1
			end })
		end
	elseif name == "star" and d.star then
		-- ruling R11-23: the star never lingers over an empty nest; it rises and fades as the card arrives and ends with
		-- the sequence (any exit stops it from the restore list)
		local ol = api.outline()
		local dur = d.markers["end"] - d.star.t
		glowFx(api, "celestial_star", api.frame, { dur = dur, riseAt = d.markers.card - 0.45 - d.star.t, riseBy = 3, size = 2.6,
			top = function()
				local cf, k = api.building()
				return cf * CFrame.new(0, (if ol then ol.h * k else 6) + 1.6, 0)
			end })
	end
end

return M
