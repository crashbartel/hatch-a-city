--!nonstrict
-- HatchTierMythic (M11): the Mythic "false start" content (docs/m11/HATCH_TIERS_SPEC.md), called by HatchSequence through
-- the tier registry (contract: the header of HatchSequence.luau). B21 stub, made to land by B22 (docs/m11/B22_mythic.md).
-- Every effect is an Fx plan played through api.fx (a skip / any exit stops it from the restore list); camera, window
-- wave and silhouette come from the motion data and run in HatchSequence. Sounds at the spec's hit points.
--   build-up 0.60-1.60: swirl round the egg, a crack glow + rim dust on each knock; the player's own avatar fades out
--     (it stands between the porch camera and the nest) and props right at the camera are ghosted (clearShot)
--   false pop 1.60: a real burst, a porch-wide ring, sparks that hang until the slam (1.825) drops them; then stillness
--   real pop 2.45: the biggest frame: starburst, light, spark spray, 3 shock rings across the plot, shard trails, and a
--     short saturation / contrast swell (a ColorCorrection under the camera, via api.dusk; not on bright ground)
--   traces 2.45-3.45: drawn in a plane turned to the LIVE camera every frame, meeting at the roof peak with a spark
--   windows 3.45: window_wave + an ember rising from every building as the wave front passes it; land 4.60: heavy
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local M = {}
local WHITE = Color3.new(1, 1, 1)
local FADE_BIND = "HAC_MythicAvatarFade"
local TRACE_PULL = 0.5 -- x the building width: the traces slide this far toward the camera (in front of the walls)
local TRACE_WIDE = 1.35 -- the front outline widened to the silhouette of a 40..66 degree view

-- Nothing of the player's own may stand in the shot (R11-24, Q5): from the takeover the player's avatar fades out over
-- 0.2 s and comes back only in the last 0.2 s of the hand-back; small props within NEAR_R studs of the camera (lamps,
-- nests) and the plot's sign and entrance post within PROP_R are ghosted while the camera is near them. Ground (tops
-- below the nest + 1 stud), big parts, avatars, the Fx folder, this cradle and parts already hidden by others are never
-- touched. Local only (LocalTransparencyModifier).
-- M13P3 B65 (R11-39): every fade goes through HatchSequence's shared stage (api.stage / api.stageSet), which saves each
-- original once and puts it back on its "camera" restore entry (the hand-back and every exit: "Less motion", away,
-- death, respawn, skip, watchdog). A Mythic that finds the stage held (another big hatch has the camera) fades nothing.
local NEAR_R, NEAR_FADE, PROP_R = 6, 0.85, 16
local PLOT_PROPS = { "Sign", "EntrancePost" }
local function clearShot(api)
	local tk = api.data.takeover
	if type(tk) ~= "table" or not api.stage() then
		return
	end
	local lp = Players.LocalPlayer
	local groundY = api.frame.Position.Y + 1
	local plot = api.cradle and api.cradle.Parent and api.cradle.Parent.Parent -- Plots.PlotN.Cradles.CradleK
	local ghosted: { [BasePart]: boolean } = {}
	local params = OverlapParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local function apply(v: number)
		local ch = lp and lp.Character
		if ch then
			for _, d in ch:GetDescendants() do
				if d:IsA("BasePart") or d:IsA("Decal") then
					api.stageSet(d, v)
				end
			end
		end
	end
	local function props(v: number)
		local cam = Workspace.CurrentCamera
		local near: { [BasePart]: boolean } = {}
		if v > 0 and cam then
			local excl = { api.cradle }
			for _, pl in Players:GetPlayers() do
				if pl.Character then
					table.insert(excl, pl.Character)
				end
			end
			local fx = Workspace:FindFirstChild("HAC_Fx")
			if fx then
				table.insert(excl, fx)
			end
			local m = api.mini()
			if m then
				table.insert(excl, m)
			end
			params.FilterDescendantsInstances = excl
			local cp = cam.CFrame.Position
			for _, p in Workspace:GetPartBoundsInRadius(cp, NEAR_R, params) do
				if not p:IsA("Terrain") and p.Transparency < 0.95 and p.Size.Magnitude < 40
					and p.Position.Y + p.Size.Y / 2 > groundY then
					near[p] = true
				end
			end
			-- the plot's sign and entrance post frame a third of the shot from the end cradles (Q5): ghosted while close
			for _, name in PLOT_PROPS do
				local prop = plot and plot:FindFirstChild(name)
				if prop and (prop:GetPivot().Position - cp).Magnitude < PROP_R then
					for _, d in prop:GetDescendants() do
						if d:IsA("BasePart") then
							near[d] = true
						end
					end
				end
			end
			for p in near do
				if ghosted[p] or p.LocalTransparencyModifier == 0 then -- never a part someone else already hides (cradle art)
					api.stageSet(p, NEAR_FADE * v)
				else
					near[p] = nil
				end
			end
		end
		for p in ghosted do
			if not near[p] then
				api.stageSet(p, 0)
			end
		end
		ghosted = near
	end
	local fin = tk.t1 + math.max(tk.blendOut, 0.15)
	pcall(RunService.UnbindFromRenderStep, RunService, FADE_BIND)
	RunService:BindToRenderStep(FADE_BIND, Enum.RenderPriority.Camera.Value + 1, function()
		local t = api.t()
		local v = math.clamp((t - tk.t0) / 0.2, 0, 1) * (1 - math.clamp((t - (fin - 0.2)) / 0.2, 0, 1))
		apply(v)
		props(v)
	end)
	api.restore("camera", function() -- runs before the stage's own entry (last in, first out), which puts the originals back
		RunService:UnbindFromRenderStep(FADE_BIND)
	end)
end

-- The traces are drawn in a vertical plane through the building's axis, turned to the LIVE camera every frame, then slid
-- toward the camera along the sight lines (a uniform scale about the camera: same place on screen, in front of the walls),
-- so they read from the orbiting camera at every frame. -> (frame, k): a plane point p (native size, z 0) is at f * (p * k).
local function traceFrame(api, pull: number): (CFrame, number)
	local cf, k = api.building()
	local cam = Workspace.CurrentCamera
	if not cam then
		return cf, k
	end
	local c = cf:PointToObjectSpace(cam.CFrame.Position)
	local dir = Vector3.new(c.X, 0, c.Z)
	if dir.Magnitude < 1e-3 then
		return cf, k
	end
	local f = cf * CFrame.lookAt(Vector3.zero, dir.Unit)
	local cr = f:PointToObjectSpace(cam.CFrame.Position) -- cr.Z < 0: the camera is in front of the plane
	local s = math.clamp((-cr.Z - pull * k) / math.max(-cr.Z, 1e-3), 0.3, 1)
	return f * CFrame.new(cr * (1 - s)), k * s
end

-- the outline as the plane shows it: walls widened by TRACE_WIDE (a 40..66 degree view of a square footprint, the orbit
-- range of the traces), and the roof peak where the real peak (front x, height, centre depth) is seen from the authored
-- camera at the meeting time, so the two traces meet on the spire the player sees
local function traceLines(api, ol, t1: number)
	local peak = Vector3.new(ol.peak.X * TRACE_WIDE, ol.peak.Y, 0)
	local cf, k = api.building(t1)
	local cpos = api.cameraAt(t1)
	if cpos then
		local c = cf:PointToObjectSpace(api.frame * cpos) / math.max(k, 0.01)
		local dir = Vector3.new(c.X, 0, c.Z)
		if dir.Magnitude > 1e-3 then
			local R = CFrame.lookAt(Vector3.zero, dir.Unit)
			local cr, P = R:PointToObjectSpace(c), R:PointToObjectSpace(Vector3.new(ol.peak.X, ol.peak.Y, 0))
			if math.abs(P.Z - cr.Z) > 1e-3 then
				local q = cr + (P - cr) * (-cr.Z / (P.Z - cr.Z))
				peak = Vector3.new(q.X, q.Y, 0)
			end
		end
	end
	local lines = {}
	for i, side in { ol.left, ol.right } do
		lines[i] = {}
		for j, p in side do
			lines[i][j] = if j == #side then peak else Vector3.new(p.X * TRACE_WIDE, p.Y, 0)
		end
	end
	return lines, peak
end
M._traceLines = traceLines -- SharedSpec

-- effects stopped at the slam, so the silent beat after it is still (api._cut: this sequence's own list)
local function cutAtSlam(api, rec)
	if rec then
		api._cut = api._cut or {}
		table.insert(api._cut, rec)
	end
end

local function dust(api, radius: number, n: number, chips: number?)
	api.fx("mythic_dust", api.frame, { radius = radius, n = n, chips = chips, snow = api.snowing() })
end

-- the generic markers this module takes over: pop (the big pop), rise (no generic ring: Fx's ring is not the game's
-- Mythic colour), land (heavy landing)
function M.onMarker(api, name: string): boolean?
	local col = api.color
	if name == "charge" then
		clearShot(api)
		api.fx("mythic_swirl", api.seam(), { color = col, times = { 0, 0.4 }, size = 3 })
	elseif name == "pop" then
		local seam = api.seam()
		-- on bright ground (day + snow) the glowing rings and sparks clip to near-white: deeper green, no white-hot sparks
		local dim = api.Fx.brightGround() < 1
		local rc = if dim then col:Lerp(Color3.new(0, 0, 0), 0.35) else col
		api.fx("starburst", seam, { rarity = api.rarity, color = if dim then rc else col, size = if dim then 4.8 else 5.2 })
		api.fx("mythic_flash", seam, { color = col, n = 40, range = 14, peak = 0.8, up = 0.7, dim = dim }) -- slow light: rise margin at night (Q3) -- light scaled by Fx.brightGround
		api.fx("shock_rings", api.frame, { color = rc, n = 3, stagger = 0.12, radius = 16, dur = 1.1 })
		api.fx("orbit_trails", api.frame, { color = col:Lerp(WHITE, 0.3), dur = 0.5, length = 1.4, width = 0.45,
			targets = function()
				return { api.piece("ShellTop"), api.piece("Shard1"), api.piece("Shard2"), api.piece("Shard3") }
			end })
		-- screen accent: saturation / contrast swell (no brightness), up 0.3 s, held, down 0.5 s; destroyed by the list
		-- on bright ground (day + snow, Fx.brightGround) no swell at all: any contrast or saturation lift whitens the snow
		if api.Fx.brightGround() >= 1 then
			api.dusk(2.45, 2.75, 2.9, 3.4, { brightness = 0, contrast = 0.1, saturation = 0.35, tint = WHITE }) -- 0.3 s up: night margin (Q3)
		end
		api.sfx("hatch_pop") -- under the sting's hit (the sting started at the slam)
		return true
	elseif name == "rise" then
		return true
	elseif name == "land" then
		local ol = api.outline()
		local corners = nil
		if ol then
			local cf, k = api.building(api.data.markers.land)
			corners = {}
			for _, p in { ol.baseL, ol.baseR } do
				table.insert(corners, api.frame:PointToObjectSpace(cf * (p * k)))
			end
		end
		api.fx("land_heavy", api.frame, { color = col, radius = 5, snow = api.snowing(), corners = corners })
		api.fx("shock_rings", api.frame, { color = col, n = 2, stagger = 0.1, radius = 11, dur = 0.8 })
		dust(api, 4.5, 12, 30)
		api.sfx("hatch_land_heavy")
		return true
	end
	return nil
end

-- the window wave's ember glints: one per building on the player's plot, timed to when the wave front reaches it
local function windowEmbers(api)
	local ok, W = pcall(function()
		return require(script.Parent:FindFirstChild("World") :: any)
	end)
	local plot = ok and type(W) == "table" and type(W.ownPlot) == "function" and W.ownPlot()
	local items = plot and plot:FindFirstChild("Items")
	if not items then
		return
	end
	local o = api.frame.Position
	local list, dmax = {}, 0
	for _, m in items:GetChildren() do
		if m:IsA("Model") then
			local bb, size = m:GetBoundingBox()
			local d = Vector3.new(bb.X - o.X, 0, bb.Z - o.Z).Magnitude
			dmax = math.max(dmax, d)
			table.insert(list, { p = bb.Position + Vector3.new(0, size.Y * 0.5 + 0.5, 0), d = d }) -- off the roof: never hidden inside
		end
	end
	local w = api.data.windows
	local pts, times = {}, {}
	for i, e in list do
		if i > 30 then
			break -- shortcut: the first 30 buildings only; a bigger plot needs a nearest-first sort
		end
		table.insert(pts, api.frame:PointToObjectSpace(e.p))
		table.insert(times, (w.t1 - w.t0) * (if dmax > 0 then e.d / dmax else 0) + 0.12)
	end
	api.fx("window_embers", api.frame, { points = pts, times = times })
end

function M.onBeat(api, name: string)
	local d = api.data
	local col = api.color
	if name == "knock1" or name == "knock2" then
		local big = name == "knock2"
		local seam = api.seam()
		api.fx("crack_light", seam, { step = 3, scale = if big then 1.5 else 1.2 }) -- glints out of the crack
		cutAtSlam(api, api.fx("halo_glow", seam, { color = col:Lerp(WHITE, 0.35), size = if big then 4.5 else 3.5, dur = 0.1 }))
		dust(api, 2.2, if big then 8 else 6, if big then 10 else 6) -- dust at the nest rim
	elseif name == "falsePop_open" then
		api.sfx("hatch_false_pop")
		local seam = api.seam()
		-- the burst and its ring are cut at the slam (the lid snuffs the light); the hanging sparks fall on their own
		-- on bright ground (day + snow) deeper colours and no white-hot sparks: the false pop clipped to near-white (B22 r2)
		local dim = api.Fx.brightGround() < 1
		local fc = if dim then col:Lerp(Color3.new(0, 0, 0), 0.3) else col:Lerp(WHITE, 0.2)
		cutAtSlam(api, api.fx("starburst", seam, { rarity = api.rarity, color = fc, size = if dim then 3 else 3.4 }))
		cutAtSlam(api, api.fx("shock_rings", api.frame, { color = fc, n = 1, radius = 6.5, dur = 0.45 }))
		api.fx("hang_sparks", seam, { color = col, dim = dim, n = 8, radius = 2.6, drop = d.falsePop.slam - d.falsePop.open })
	elseif name == "falsePop_slam" then
		api.sfx("hatch_slam")
		for _, rec in api._cut or {} do
			api.Fx.stop(rec)
		end
		-- short-lived (0.35 s): the silent beat after it must be still
		api.fx("mythic_dust", api.frame, { radius = 2.8, n = 8, chips = 10, life = 0.35, snow = api.snowing() })
		api.raritySound("hatch_sting_mythic") -- its hit is 625 ms in: the real pop at 2.45
	elseif name == "traces" then
		local ol = api.outline()
		if ol then
			local pull = ol.w * TRACE_PULL
			local lines, peak = traceLines(api, ol, d.traces.t1)
			api._peak = peak
			api.fx("trace_outline", api.frame, { color = col:Lerp(WHITE, 0.15), lines = lines, width = 0.55,
				t = d.traces.t1 - d.traces.t0, hold = 0.6, follow = function()
					return traceFrame(api, pull)
				end })
		end
	elseif name == "traces_meet" then
		local ol = api.outline()
		if ol and api._peak then
			local f, k = traceFrame(api, ol.w * TRACE_PULL)
			api.fx("starburst", CFrame.new(f * (api._peak * k)), { rarity = api.rarity, color = col, size = 2.8, swirl = true })
		end
	elseif name == "windows" then
		api.sfx("window_wave") -- the wave itself is the data's `windows` (World.windowPulse)
		windowEmbers(api)
	end
end

return M
