--!nocheck
-- PB_Clips.luau (M15 Part B, worker BC1). Studio-only clip recipe; the game never loads it.
-- The BEFORE clips of Part B (docs/M15_PART_B_CONTRACT.md, row BC1) and, run again unchanged after the fixes, the AFTER
-- clips. Every clip is fixed staging (fixture, granted + placed buildings at fixed cells, filled neighbour plots, snow,
-- clock, Less motion, HUD) plus a fixed camera (Scriptable keyframes / orbit, or the REAL player camera with a fixed
-- zoom, start direction and scripted avatar walk). Every number lives in PB.CLIPS below; nothing is hand-eye.
--
-- HOW TO RUN ONE CLIP <key> (a key of PB.CLIPS; one execute_luau call per line, Play in the lane Studio):
--   Server: return require(game.ServerStorage.HAC_Recipes.PB_Clips).stage("<key>")
--           (snow switch, fixture, grant + Place requests, neighbour plots filled / cleared, module published to
--            ReplicatedStorage.HAC_QA.PB_Clips for the client)
--   Client: return require(game.ReplicatedStorage.HAC_QA.PB_Clips).prep("<key>")
--           (panels closed, Less motion, clock held, HUD, FarPlots budget, avatar pose, camera at its t = 0 pose)
--   Shell:  powershell -File "<project>\tools\rec.ps1" -Action front -Match HatchACity_m15_rules
--           (BC1 ran BC1_scratch\keepfront.ps1 -Seconds 45 in the background instead: it re-fronts the window through
--            rec.ps1 whenever another Studio takes the foreground during the take; other lanes' Studios did, often)
--   Bridge: video_capture start (Client)
--   Client: return require(game.ReplicatedStorage.HAC_QA.PB_Clips).go("<key>")   (returns at once; runs clip.dur s)
--   wait clip.dur + 1 s (Client: return require(...PB_Clips).wait() blocks until done, max 10 s per call)
--   Bridge: video_capture stop
--   Client: return require(game.ReplicatedStorage.HAC_QA.PB_Clips).restore()  (camera, HUD, clock, avatar, budget back)
-- Bridge quirk (found by BC1): when an execute_luau call returns, the bridge puts Camera.CameraType back to what it was
-- when the call started. So prep() cannot leave the camera type set; go() re-asserts it every frame (Scriptable for the
-- paths, Custom for the real camera). Keep go() in its own call, never in the same call as prep().
-- Labels: HOOK (HAC_Debug / HAC_ClientDebug / HAC_FarPlots attributes), INPUT-LIKE (Humanoid:MoveTo on the real
-- character: the same path the keyboard's walk takes, no key injected), SCRIPTABLE (a camera path, not the player's).
assert(game.PlaceId == 0, "PB_Clips: local place only")

local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")

local NAME = "PB_Clips"
local PB = {}

-- the row BI2 used (docs/m15/BI2_flicker_snow_off.md section 0): Plot1 cells (0.5, i - 0.5), rot 0, i = 1..8, i.e. world
-- x -220, z -97 + 8 (i - 1). The stargazer at (-220, -97), the three-tier pagoda beside it at (-220, -89).
PB.ROW = {
	"void_stargazer_cottage", "jp_three_tier_pagoda", "jp_sky_pagoda", "mv_wizard_spire",
	"void_eclipse_observatory", "sb_porch_bungalow", "sb_playground", "vc_turret_mansion",
}
PB.NEIGHBOURS = { "Plot2", "Plot3", "Plot4", "Plot5", "Plot6" }

-- base staging shared by most clips
local BASE = { fixture = "post_tutorial", row = true, fill = { Plot2 = "busy_new3" } }
local function stageWith(snow, extra)
	local s = table.clone(BASE)
	s.snow = snow
	for k, v in extra or {} do
		s[k] = v
	end
	return s
end

-- vendor schedule: idle forced from t 0 (7 s), then greet / thanks / shrug through the real trigger path (sound, icon),
-- then the action clip forced. Times are clip seconds after go().
local function vendorChars(id, actionAt)
	return {
		{ t = 0.3, "play", id, "idle" },
		{ t = 7.6, "trigger", id, "greet", "coins" },
		{ t = 9.3, "trigger", id, "thanks", "coins" },
		{ t = 11.2, "trigger", id, "shrug", "coins" },
		{ t = actionAt, "play", id, "action" },
	}
end

-- Camera kinds:
--   keys   {kind="keys", keys={{t, pos={x,y,z}, look={x,y,z}}, ...}}: linear between keys (SCRIPTABLE)
--   orbit  {kind="orbit", c={x,z}, r, y, lookY, a0, a1 (degrees; pos = c + r (cos a, sin a): 180 = west, 270 = north
--          (-z)), t0, t1}: constant angular speed (SCRIPTABLE)
--   player {kind="player", zoom, dir={x,y,z} (look direction), orbit={t0, t1, deg}?}: the REAL Custom camera; zoom forced
--          with CameraMin/MaxZoomDistance for 0.4 s, then back; the start direction set once; an orbit turns the
--          direction before the camera module runs (RenderPriority.Camera - 1), so the module still places the camera
-- avatar: {pos={x,y,z} (HumanoidRootPart), face={x,z} (direction), anchor=bool, walk={{t, x, z}, ...} (MoveTo at t)}
PB.CLIPS = {
	-- 1. Standard Eggs seller, customer side. Feet at (-279.8, 0.4, 8) facing +x (BI1 section 2).
	["1a"] = {
		file = "PB_before_1_standard_full_cycle_A_eye5.6_10studs",
		stage = stageWith(true), clock = 13.5, lessMotion = false, hud = true, dur = 19,
		avatar = { pos = { -273.0, 3.4, 19.0 }, face = { -1, 0 }, anchor = true },
		cam = { kind = "keys", keys = { { t = 0, pos = { -269.8, 6.0, 8 }, look = { -279.8, 4.6, 8 } } } },
		chars = vendorChars("standard", 13.2),
	},
	["1b"] = {
		file = "PB_before_1_standard_full_cycle_B_high_phone",
		stage = stageWith(true), clock = 13.5, lessMotion = false, hud = true, dur = 19,
		avatar = { pos = { -274.6, 3.4, 13.2 }, face = { -1, 0 }, anchor = true },
		cam = { kind = "keys", keys = { { t = 0, pos = { -272.0, 10.0, 9.5 }, look = { -279.8, 3.6, 8.0 } } } },
		chars = vendorChars("standard", 13.2),
	},
	-- 2. Premium seller: feet (-279.8, 0.4, -8)
	["2a"] = {
		file = "PB_before_2_premium_full_cycle_A_eye5.6_10studs",
		stage = stageWith(true), clock = 13.5, lessMotion = false, hud = true, dur = 19.5,
		avatar = { pos = { -273.0, 3.4, 3.0 }, face = { -1, 0 }, anchor = true },
		cam = { kind = "keys", keys = { { t = 0, pos = { -269.8, 6.0, -8 }, look = { -279.8, 4.6, -8 } } } },
		chars = vendorChars("premium", 13.2),
	},
	["2b"] = {
		file = "PB_before_2_premium_full_cycle_B_high_phone",
		stage = stageWith(true), clock = 13.5, lessMotion = false, hud = true, dur = 19.5,
		avatar = { pos = { -274.6, 3.4, -2.8 }, face = { -1, 0 }, anchor = true },
		cam = { kind = "keys", keys = { { t = 0, pos = { -272.0, 10.0, -6.5 }, look = { -279.8, 3.6, -8.0 } } } },
		chars = vendorChars("premium", 13.2),
	},
	-- 3. North sidewalk (top 0.4), eye 5.5 above it, z -20 (M15 PB ST2: was -22), x -144 -> -48 in 24 s (4 studs/s), looking along the street
	["3n"] = {
		file = "PB_before_3_night_walk_x-144_to_-48_night_clock0",
		stage = stageWith(true), clock = 0, lessMotion = false, hud = true, dur = 25,
		avatar = { pos = { -152, 3.4, -22 }, face = { 1, 0 }, anchor = true },
		-- M15 PB ST2 (lead, G2): 2 studs toward the kerb so the path clears the north fingerpost (z -22.3); was pos z -22,
		-- look z -16: { t = 0.5, pos = { -144, 5.9, -22 }, look = { -104, 4.9, -16 } }, { t = 24.5, pos = { -48, 5.9, -22 },
		-- look = { -8, 4.9, -16 } }. Same x range, speed and look direction.
		cam = { kind = "keys", keys = {
			{ t = 0.5, pos = { -144, 5.9, -20 }, look = { -104, 4.9, -14 } },
			{ t = 24.5, pos = { -48, 5.9, -20 }, look = { -8, 4.9, -14 } },
		} },
	},
	["3d"] = {
		file = "PB_before_3_night_walk_x-144_to_-48_day_clock13.5",
		stage = stageWith(true), clock = 13.5, lessMotion = false, hud = true, dur = 25,
		avatar = { pos = { -152, 3.4, -22 }, face = { 1, 0 }, anchor = true },
		-- M15 PB ST2 (lead, G2): 2 studs toward the kerb so the path clears the north fingerpost (z -22.3); was pos z -22,
		-- look z -16: { t = 0.5, pos = { -144, 5.9, -22 }, look = { -104, 4.9, -16 } }, { t = 24.5, pos = { -48, 5.9, -22 },
		-- look = { -8, 4.9, -16 } }. Same x range, speed and look direction.
		cam = { kind = "keys", keys = {
			{ t = 0.5, pos = { -144, 5.9, -20 }, look = { -104, 4.9, -14 } },
			{ t = 24.5, pos = { -48, 5.9, -20 }, look = { -8, 4.9, -14 } },
		} },
	},
	-- 4. Far-plot swap, Plot2 (busy_new3) only. Measured in this lane (HOOK HAC_FarPlots Stats): Plot2's nearest edge is
	-- at x -40, so with the character on the north sidewalk (z -24) it turns full at x -140 (d 100) and back to blocks
	-- past x -148 (d 108). The real camera trails 12 studs behind, so the character's distance decides.
	["4"] = {
		file = "PB_before_4_farplot_walk",
		stage = stageWith(false), clock = 13.5, lessMotion = false, hud = true, dur = 24,
		avatar = { pos = { -158, 3.4, -24 }, face = { 1, 0 }, anchor = false, walk = {
			{ t = 1.0, -130, -24 }, { t = 5.5, -158, -24 }, { t = 10.0, -130, -24 }, { t = 14.5, -158, -24 },
			{ t = 19.0, -130, -24 },
		} },
		cam = { kind = "player", zoom = 12, dir = { 0.99, -0.15, 0.02 } },
	},
	-- 4b. Budget swap: Plot2, Plot4, Plot5 busy_new3 (131k triangles each) and the SCALED budget 183,000
	-- (= 780,000 x 131k / 560k, BI2 case 2): a stand-in for a street of real full plots, not the game's budget.
	-- Measured here (HOOK Stats): walking east, Plot4 (south, d 64) turns to blocks ("budget") and Plot2 (north, ahead)
	-- turns full between character x -98 and -94; walking back Plot4 returns near x -112 (STICK 12). The camera looks
	-- south-west at Plot4.
	["4b"] = {
		file = "PB_before_4b_budget_swap_SCALED_budget183k",
		stage = stageWith(false, { fill = { Plot2 = "busy_new3", Plot4 = "busy_new3", Plot5 = "busy_new3" } }),
		clock = 13.5, lessMotion = false, hud = true, dur = 24, budget = 183000,
		avatar = { pos = { -116, 3.4, -24 }, face = { 1, 0 }, anchor = false, walk = {
			{ t = 1.0, -84, -24 }, { t = 5.5, -116, -24 }, { t = 10.0, -84, -24 }, { t = 14.5, -116, -24 },
			{ t = 19.0, -84, -24 },
		} },
		cam = { kind = "player", zoom = 12, dir = { -0.45, -0.25, 0.86 } },
	},
	-- 5. Stargazer portholes (west side, window rims at y 4.5 to 6.5), orbit r 9 around (-220, -97), 270 -> 160 deg
	-- (north, through west, 20 deg toward the street) in 24 s = 4.6 deg/s. Snow off (BI2). HUD hidden: geometry only.
	["5d"] = {
		file = "PB_before_5_stargazer_porthole_orbit_day",
		stage = stageWith(false), clock = 11, lessMotion = false, hud = false, dur = 25,
		avatar = { pos = { -235, 4.2, -115 }, face = { 0, 1 }, anchor = true }, -- out of view for the whole arc
		cam = { kind = "orbit", c = { -220, -97 }, r = 9, y = 5.8, lookY = 5.0, a0 = 270, a1 = 160, t0 = 0.5, t1 = 24.5 },
	},
	["5n"] = {
		file = "PB_before_5_stargazer_porthole_orbit_night",
		stage = stageWith(false), clock = 0, lessMotion = false, hud = false, dur = 25,
		avatar = { pos = { -235, 4.2, -115 }, face = { 0, 1 }, anchor = true }, -- out of view for the whole arc
		cam = { kind = "orbit", c = { -220, -97 }, r = 9, y = 5.8, lookY = 5.0, a0 = 270, a1 = 160, t0 = 0.5, t1 = 24.5 },
	},
	-- 6. On-plot road seam: fixture roads_street (road row z 3 = world z -73, cells x 0..7 = world x -224..-160, seams
	-- every 8 studs at x -216, -208, -200). Road top 1.27; eye 3 above it, grazing, x -223 -> -205 in 21 s (0.86 studs/s),
	-- so each seam passes 4 to 10 studs ahead of the camera. Snow off, HUD hidden.
	["6"] = {
		file = "PB_before_6_road_seam_eye3_grazing",
		stage = { fixture = "roads_street", row = false, fill = { Plot2 = "busy_new3" }, snow = false },
		clock = 11, lessMotion = true, hud = false, dur = 22,
		avatar = { pos = { -230, 4.2, -60 }, face = { 1, 0 }, anchor = true },
		cam = { kind = "keys", keys = {
			{ t = 0.5, pos = { -223, 4.3, -72.2 }, look = { -213, 1.6, -72.8 } },
			{ t = 21.5, pos = { -205, 4.3, -72.2 }, look = { -195, 1.6, -72.8 } },
		} },
	},
	-- 7. The REAL camera inside the stargazer: BI2 pose 6a (avatar's back to the stargazer, zoom 7: the camera lands at
	-- about (-219.5, 6, -97), inside the tower), held 5 s, then the camera orbits the avatar once in 18 s past the
	-- stargazer, the three-tier pagoda and the sky pagoda. Snow off. HUD shown (the player's view).
	["7"] = {
		file = "PB_before_7_camera_inside_stargazer",
		stage = stageWith(false), clock = 11, lessMotion = false, hud = true, dur = 25,
		avatar = { pos = { -212.5, 4.2, -97 }, face = { 1, 0 }, anchor = true },
		cam = { kind = "player", zoom = 7, dir = { 0.99, -0.12, 0 }, orbit = { t0 = 5.5, t1 = 23.5, deg = 360 } },
	},
	-- 8. corner_bakery (Plot1 cell (4, 4), world (-188, -65)) seen from the median (grass top 0.72, z 2: 63 to 72
	-- studs), walking x -214 -> -162 in 24 s, looking at the bakery's windows. Snow off (it takes the snow palette).
	["8"] = {
		file = "PB_before_8_bakery_windows_63_to_72studs",
		stage = stageWith(false), clock = 11, lessMotion = true, hud = false, dur = 25,
		avatar = { pos = { -230, 3.7, 2 }, face = { 1, 0 }, anchor = true },
		cam = { kind = "keys", keys = {
			{ t = 0.5, pos = { -214, 6.2, 2 }, look = { -188, 4.0, -63 } },
			{ t = 24.5, pos = { -162, 6.2, 2 }, look = { -188, 4.0, -63 } },
		} },
	},
}

local function v3(t)
	return Vector3.new(t[1], t[2], t[3])
end

--------------------------------------------------------------------------------------------------------------------
-- SERVER
--------------------------------------------------------------------------------------------------------------------
if RunService:IsServer() then
	local H = game:GetService("ServerStorage"):WaitForChild("HAC_Debug")
	local function player()
		return Players:GetPlayers()[1]
	end
	local function dbg(cmd, a, b)
		return H:Invoke(cmd, player(), a, b)
	end
	local function req(action, payload)
		local r = H:Invoke("request", player(), action, payload)
		task.wait(0.1)
		return r
	end

	function PB.publish()
		local folder = RS:FindFirstChild("HAC_QA") or Instance.new("Folder")
		folder.Name = "HAC_QA"
		folder.Parent = RS
		local old = folder:FindFirstChild(NAME)
		if old then
			old:Destroy()
		end
		script:Clone().Parent = folder
	end

	-- HOOK: the whole staging of one clip, from any earlier state
	function PB.stage(key)
		local clip = assert(PB.CLIPS[key], "unknown clip " .. tostring(key))
		local st = clip.stage
		local out = { "stage " .. key .. " (" .. clip.file .. ")" }
		PB.publish()
		local e = dbg("event", "snowfall", st.snow)
		table.insert(out, `event snowfall {st.snow} -> active {e and e.active}`)
		local f = dbg("loadFixture", st.fixture)
		table.insert(out, `loadFixture {st.fixture} -> {f and f.ok} {f and f.err}`)
		if st.row then
			local storage = {}
			for _, id in PB.ROW do
				storage[id] = 1
			end
			local g = dbg("grant", { storage = storage })
			local placed = 0
			for i, id in PB.ROW do
				local r = req("Place", { kind = "building", id = id, cx = 0.5, cz = i - 0.5, rot = 0 })
				if r and r.ok then
					placed += 1
				else
					table.insert(out, `Place {id} refused: {r and r.err}`)
				end
			end
			table.insert(out, `grant {g and g.ok}; placed {placed} / {#PB.ROW} at cells (0.5, 0.5 .. 7.5) rot 0`)
		end
		for _, name in PB.NEIGHBOURS do
			local layout = st.fill and st.fill[name]
			dbg("clearPlot", name)
			if layout then
				local r = dbg("fillPlot", name, layout)
				table.insert(out, `fillPlot {name} {layout} -> {r and r.ok} items {r and r.items}`)
			end
		end
		return table.concat(out, "\n")
	end

	return PB
end

--------------------------------------------------------------------------------------------------------------------
-- CLIENT
--------------------------------------------------------------------------------------------------------------------
local lp = Players.LocalPlayer
local H = lp:WaitForChild("HAC_ClientDebug")
local StarterGui = game:GetService("StarterGui")
local function inv(...)
	return H:Invoke(...)
end
local BIND = "PB_Clips_cam"
local BIND_DIR = "PB_Clips_dir"

local function lerp(a, b, s)
	return a + (b - a) * s
end

-- the Scriptable camera's CFrame at clip time t
function PB.camAt(cam, t)
	if cam.kind == "keys" then
		local k = cam.keys
		if t <= k[1].t or #k == 1 then
			return CFrame.lookAt(v3(k[1].pos), v3(k[1].look))
		end
		for i = 1, #k - 1 do
			local a, b = k[i], k[i + 1]
			if t <= b.t then
				local s = (t - a.t) / (b.t - a.t)
				return CFrame.lookAt(v3(a.pos):Lerp(v3(b.pos), s), v3(a.look):Lerp(v3(b.look), s))
			end
		end
		local z = k[#k]
		return CFrame.lookAt(v3(z.pos), v3(z.look))
	elseif cam.kind == "orbit" then
		local s = math.clamp((t - cam.t0) / (cam.t1 - cam.t0), 0, 1)
		local a = math.rad(lerp(cam.a0, cam.a1, s))
		local pos = Vector3.new(cam.c[1] + cam.r * math.cos(a), cam.y, cam.c[2] + cam.r * math.sin(a))
		return CFrame.lookAt(pos, Vector3.new(cam.c[1], cam.lookY, cam.c[2]))
	end
	return nil
end

local saved = _G.PB_CLIPS_SAVED or {}
_G.PB_CLIPS_SAVED = saved

local function setHud(on)
	local pg = lp:FindFirstChildOfClass("PlayerGui")
	if not on then
		saved.guis = saved.guis or {}
		for _, g in pg:GetChildren() do
			if g:IsA("ScreenGui") and g.Enabled then
				g.Enabled = false
				table.insert(saved.guis, g)
			end
		end
		pcall(StarterGui.SetCoreGuiEnabled, StarterGui, Enum.CoreGuiType.All, false)
	else
		for _, g in saved.guis or {} do
			if g.Parent then
				g.Enabled = true
			end
		end
		saved.guis = nil
		pcall(StarterGui.SetCoreGuiEnabled, StarterGui, Enum.CoreGuiType.All, true)
	end
end

local function unbind()
	pcall(RunService.UnbindFromRenderStep, RunService, BIND)
	pcall(RunService.UnbindFromRenderStep, RunService, BIND_DIR)
end

-- head point the player camera turns around
local function focus()
	local head = lp.Character and lp.Character:FindFirstChild("Head")
	return head and head.Position or lp.Character:GetPivot().Position + Vector3.new(0, 1.5, 0)
end

-- M15 PB FX5: the real-camera far-plot clips (prep parks the avatar first, see there)
local FAR_CLIPS = { ["4"] = true, ["4b"] = true }
local PARK_WEST, PARK_SECONDS = 50, 1.5

function PB.prep(key)
	local clip = assert(PB.CLIPS[key], "unknown clip " .. tostring(key))
	unbind()
	local out = { "prep " .. key }
	for _ = 1, 4 do
		inv("close")
	end
	pcall(inv, "cancelPlace")
	pcall(inv, "donePlace")
	local m = inv("motion", clip.lessMotion == true)
	table.insert(out, `Less motion {clip.lessMotion == true} -> {m and m.ok}`)
	local c = inv("clock", clip.clock, "clip")
	table.insert(out, `clock held {clip.clock} -> {c and c.clock or c and c.hours or "?"}`)
	local far = workspace:FindFirstChild("HAC_FarPlots")
	if far then
		far:SetAttribute("Budget", clip.budget)
	end
	table.insert(out, `FarPlots Budget {clip.budget or "game default 780000"}`)
	setHud(true)
	if clip.hud == false then
		setHud(false)
	end
	table.insert(out, `HUD {if clip.hud == false then "HIDDEN (geometry clip)" else "shown"}`)
	-- avatar
	local char = lp.Character
	local root = char:FindFirstChild("HumanoidRootPart")
	local hum = char:FindFirstChildOfClass("Humanoid")
	root.Anchored = false
	local a = clip.avatar
	local p = v3(a.pos)
	-- M15 PB FX5 (AC1 problem 3): the real-camera far-plot clips start from a known far-plot state. With MARGIN 20 a
	-- plot keeps at d 118 whatever state the previous run left (a second run of key 4 started with Plot2 full and showed
	-- no switch), so the avatar is parked PARK_WEST studs west first, long enough for FarPlots to decide from there
	if FAR_CLIPS[key] and clip.cam.kind == "player" then
		local park = p - Vector3.new(PARK_WEST, 0, 0)
		char:PivotTo(CFrame.lookAt(park, park + Vector3.new(a.face[1], 0, a.face[2])))
		root.AssemblyLinearVelocity = Vector3.zero
		task.wait(PARK_SECONDS)
		table.insert(out, `parked {PARK_WEST} studs west for {PARK_SECONDS} s (far-plot start state)`)
	end
	char:PivotTo(CFrame.lookAt(p, p + Vector3.new(a.face[1], 0, a.face[2])))
	root.AssemblyLinearVelocity = Vector3.zero
	root.Anchored = a.anchor == true
	if hum then
		hum:Move(Vector3.zero)
		hum:MoveTo(p)
	end
	table.insert(out, `avatar at {a.pos[1]}, {a.pos[2]}, {a.pos[3]} anchored {a.anchor == true}`)
	-- camera at t = 0
	local cam = workspace.CurrentCamera
	if clip.cam.kind == "player" then
		cam.CameraType = Enum.CameraType.Custom
		saved.minZ = saved.minZ or lp.CameraMinZoomDistance
		saved.maxZ = saved.maxZ or lp.CameraMaxZoomDistance
		task.wait(0.2)
		lp.CameraMaxZoomDistance = clip.cam.zoom
		lp.CameraMinZoomDistance = clip.cam.zoom
		local d = v3(clip.cam.dir).Unit
		cam.CFrame = CFrame.lookAt(focus() - d * clip.cam.zoom, focus())
		task.wait(0.5)
		lp.CameraMinZoomDistance = saved.minZ
		lp.CameraMaxZoomDistance = saved.maxZ
		cam.CFrame = CFrame.lookAt(focus() - d * clip.cam.zoom, focus())
		task.wait(0.3)
		table.insert(out, `REAL camera, zoom {clip.cam.zoom}, at {cam.CFrame.Position} (focus {focus()})`)
	else
		cam.CameraType = Enum.CameraType.Scriptable
		cam.CFrame = PB.camAt(clip.cam, 0)
		table.insert(out, `SCRIPTABLE camera at t0 {cam.CFrame.Position}`)
	end
	-- vendors: rest before the schedule
	for _, ev in clip.chars or {} do
		if ev[1] == "play" then
			inv("chars", "hold", ev[2], nil)
			break
		end
	end
	_G.PB_RUN = nil
	return table.concat(out, "\n")
end

function PB.go(key)
	local clip = assert(PB.CLIPS[key], "unknown clip " .. tostring(key))
	local run = { key = key, t0 = os.clock(), done = false, log = {} }
	_G.PB_RUN = run
	local cam = workspace.CurrentCamera
	local function now()
		return os.clock() - run.t0
	end
	if clip.cam.kind ~= "player" then
		cam.CameraType = Enum.CameraType.Scriptable
		-- The bridge puts CameraType back to Custom when the execute_luau call that set it returns; the Custom camera
		-- module then writes its own CFrame every frame, and FarPlots (which reads the camera between that write and
		-- ours) would decide from the follow camera, not from this path. So Scriptable is re-asserted every frame.
		RunService:BindToRenderStep(BIND, Enum.RenderPriority.First.Value, function()
			if cam.CameraType ~= Enum.CameraType.Scriptable then
				cam.CameraType = Enum.CameraType.Scriptable
			end
			cam.CFrame = PB.camAt(clip.cam, now())
		end)
	else
		-- REAL camera. The bridge restores the CameraType a call started with when the call returns, so Custom is
		-- re-asserted every frame, and the zoom is pinned (CameraMin = CameraMax = zoom) for the whole clip.
		local o = clip.cam.orbit
		local d0 = v3(clip.cam.dir).Unit
		local zoom = clip.cam.zoom
		saved.minZ = saved.minZ or lp.CameraMinZoomDistance
		saved.maxZ = saved.maxZ or lp.CameraMaxZoomDistance
		lp.CameraMaxZoomDistance = zoom
		lp.CameraMinZoomDistance = zoom
		cam.CameraType = Enum.CameraType.Custom
		cam.CFrame = CFrame.lookAt(focus() - d0 * zoom, focus())
		RunService:BindToRenderStep(BIND, Enum.RenderPriority.First.Value, function()
			if cam.CameraType ~= Enum.CameraType.Custom then
				cam.CameraType = Enum.CameraType.Custom
			end
		end)
	end
	if clip.cam.kind == "player" and clip.cam.orbit then
		local o = clip.cam.orbit
		local d0 = v3(clip.cam.dir).Unit
		local zoom = clip.cam.zoom
		RunService:BindToRenderStep(BIND_DIR, Enum.RenderPriority.Camera.Value - 1, function()
			local t = now()
			if t < o.t0 then
				return
			end
			local s = math.clamp((t - o.t0) / (o.t1 - o.t0), 0, 1)
			local d = CFrame.Angles(0, math.rad(o.deg * s), 0):VectorToWorldSpace(d0)
			local f = focus()
			cam.CFrame = CFrame.lookAt(f - d * zoom, f)
		end)
	end
	-- chars and walks on one timeline
	local events = {}
	for _, ev in clip.chars or {} do
		table.insert(events, { t = ev.t, fn = function()
			local r = inv("chars", ev[1], ev[2], ev[3], ev[4])
			table.insert(run.log, string.format("%.2f chars %s %s %s -> %s", now(), ev[1], ev[2], ev[3],
				type(r) == "table" and tostring(r.ok) .. " " .. tostring(r.why or r.err or r.dur or "") or tostring(r)))
		end })
	end
	for _, w in (clip.avatar and clip.avatar.walk) or {} do
		table.insert(events, { t = w.t, fn = function()
			local hum = lp.Character and lp.Character:FindFirstChildOfClass("Humanoid")
			local root = lp.Character and lp.Character:FindFirstChild("HumanoidRootPart")
			if hum and root then
				hum:MoveTo(Vector3.new(w[1], root.Position.Y, w[2]))
			end
			table.insert(run.log, string.format("%.2f MoveTo %d, %d (char at %.1f)", now(), w[1], w[2], root and root.Position.X or 0))
		end })
	end
	table.sort(events, function(a, b)
		return a.t < b.t
	end)
	task.spawn(function()
		for _, ev in events do
			local wait = ev.t - now()
			if wait > 0 then
				task.wait(wait)
			end
			ev.fn()
		end
		local left = clip.dur - now()
		if left > 0 then
			task.wait(left)
		end
		run.done = true
		run.elapsed = now()
	end)
	return `go {key}: {clip.dur} s ({#events} timed events); file {clip.file}`
end

-- blocks up to 10 s (bridge limit); call again until it says done
function PB.wait()
	local run = _G.PB_RUN
	local t = os.clock()
	while run and not run.done and os.clock() - t < 10 do
		task.wait(0.1)
	end
	if not run then
		return "no run"
	end
	return (if run.done then "DONE " else "running ") .. string.format("%.2f", os.clock() - run.t0) .. "\n" .. table.concat(run.log, "\n")
end

function PB.restore()
	unbind()
	local cam = workspace.CurrentCamera
	cam.CameraType = Enum.CameraType.Custom
	if saved.minZ then
		lp.CameraMinZoomDistance = saved.minZ
		lp.CameraMaxZoomDistance = saved.maxZ
		saved.minZ, saved.maxZ = nil, nil
	end
	setHud(true)
	inv("clock", "auto", "clip")
	inv("motion", false)
	local far = workspace:FindFirstChild("HAC_FarPlots")
	if far then
		far:SetAttribute("Budget", nil)
	end
	local root = lp.Character and lp.Character:FindFirstChild("HumanoidRootPart")
	if root then
		root.Anchored = false
	end
	for _, id in { "standard", "premium" } do
		pcall(inv, "chars", "hold", id, nil)
	end
	return "restored: Custom camera, HUD on, clock auto, Less motion off, Budget default, avatar free"
end

return PB
