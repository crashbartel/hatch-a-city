--!nocheck
-- QA_ThirdPerson_Placement.luau (M15 Part A1, worker W8). Studio-only QA recipe; the game never loads it.
-- Checks the owner's A1 words (docs/M15_PART_A_CONTRACT.md section 1 and 3, A1) in a LOCAL Play session (PlaceId 0):
-- placing never changes the camera type or stops walking; no jumping while a ghost is out, back after; the ghost
-- follows the aim every frame; the start rule ("Go home to build" off the own plot); place, rotate, Snap / Free, move,
-- cancel, store and the 8 s Undo, continuous placing and Done; the Top view only on request and for road painting; a
-- selection behind the camera or far away closes itself; the ghost's verdict equals the server's reply (aim agree).
-- Every check prints one PASS / FAIL / SKIP line with the measured numbers. Labels in the lines: HOOK (HAC_ClientDebug
-- / HAC_Debug), PLAY (the running game read directly), INPUT (a step the orchestrator does with injected input).
--
-- HOW TO RUN (one execute_luau call per line; keep calls short, the bridge times out near 12 s):
--   Server: return require(game.ServerStorage.HAC_Recipes.QA_ThirdPerson_Placement).prep()
--           (fixture freebuild_mixed, every item stored, grants, the avatar ON ITS OWN PLOT, and this module copied to
--            ReplicatedStorage.HAC_QA so the client can require it. Since third person a placement started away from
--            the plot is refused, so prep always brings the avatar home first.)
--   Client: local Q = require(game.ReplicatedStorage:WaitForChild("HAC_QA"):WaitForChild("QA_ThirdPerson_Placement"))
--           return Q.run("T1")      -- then T2, T3, T4, T5, T6, T7, T8, T9, T10 (FX3) (each a separate call)
--   INPUT steps (desktop mouse, optional, labelled INPUT): Q.run("I1") prints the GUI px of two land cells; move the
--           mouse there with user_mouse_input, then Q.run("I1check"). Q.run("I2") prints the Roads button px in the Top
--           view (opened in the same call); click it, then Q.run("I2check"). Q.run("I3") selects a building and prints
--           the select bar's Store button px; click it, then Q.run("I3check") (store + Undo bar), wait 9 s, Q.run("I3expire").
--   Client: return Q.summary()      -- totals of every section run so far (kept in _G between calls)
-- PENDING_W5 / PENDING_W6 checks report "SKIP ... (not merged)" until the feature is in the client; the lead turns them
-- on by merging, nothing in this file changes.
assert(game.PlaceId == 0, "QA_ThirdPerson_Placement: local place only")

local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")

local NAME = "QA_ThirdPerson_Placement"
local Q = {}

local function json(v)
	local ok, s = pcall(HttpService.JSONEncode, HttpService, v)
	return if ok then s else tostring(v)
end
local function r3(n)
	return if type(n) == "number" then math.floor(n * 1000 + 0.5) / 1000 else n
end

-- tiny report: PASS / FAIL / SKIP lines, totals kept in _G across calls ---------------------------------------------
local function newLog(section)
	local L = { lines = {}, pass = 0, fail = 0, skip = 0, section = section }
	function L.line(s)
		table.insert(L.lines, s)
	end
	function L.check(name, cond, detail)
		if cond then
			L.pass += 1
			L.line("PASS " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		else
			L.fail += 1
			L.line("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		end
		return cond
	end
	-- a check for a feature another worker has not merged yet: SKIP (not counted as FAIL) while `present` is false
	-- _G.HAC_QA_FORCE_PENDING = true evaluates them anyway (to see what they would say today)
	function L.pending(tag, present, name, cond, detail)
		if not present and not _G.HAC_QA_FORCE_PENDING then
			L.skip += 1
			L.line("SKIP " .. tag .. " " .. name .. " (not merged)")
			return nil
		end
		return L.check(tag .. " " .. name, cond, detail)
	end
	function L.text()
		_G.HAC_QA_TOTALS = _G.HAC_QA_TOTALS or {}
		_G.HAC_QA_TOTALS[NAME .. ":" .. section] = { pass = L.pass, fail = L.fail, skip = L.skip }
		return `{NAME} {section}: passed={L.pass} failed={L.fail} skipped={L.skip}\n` .. table.concat(L.lines, "\n")
	end
	return L
end

function Q.summary()
	local out, p, f, s = {}, 0, 0, 0
	local keys = {}
	for k in _G.HAC_QA_TOTALS or {} do
		table.insert(keys, k)
	end
	table.sort(keys)
	for _, k in keys do
		local t = _G.HAC_QA_TOTALS[k]
		p += t.pass
		f += t.fail
		s += t.skip
		table.insert(out, `{k}: {t.pass} / {t.fail} / {t.skip}`)
	end
	return `TOTAL pass {p} fail {f} skip {s}\n` .. table.concat(out, "\n")
end

-- PENDING_FX1: three player-facing behaviours the fix round FX1 changes. Each check that depends on one tests TODAY's
-- behaviour while its switch is false and FX1's while it is true; the line says which. Flip one here, or all three at
-- run time with _G.HAC_QA_FX1 = true (client).
--   sessionEndsWhenEmpty  no ghost in the hand outside the Top view ends the session (HUD back, jumping back, no Done)
--   decorBlockerNamed     a blocking decoration is named on the card ("Too close to the Bench", not "... a decoration")
--   startFromFrontPath    a placement may start with the avatar on the plot's front path
Q.FX1 = { sessionEndsWhenEmpty = true, decorBlockerNamed = true, startFromFrontPath = true } -- RV6: ON, FX1 is merged into main
local function fx1(key)
	return _G.HAC_QA_FX1 == true or Q.FX1[key] == true
end
Q.fx1 = fx1

-- the land and the starting storage this recipe builds on (freebuild_mixed, land 3; cells used lie in x 0..7, z -4..7)
Q.GRANT = { storage = { cozy_cottage = 6, sb_porch_bungalow = 2 }, decor = { bench = 6 } }
Q.HOME = { 3.5, 6.0 } -- the avatar's spot (cells) on its own land, near the porch
Q.A, Q.B, Q.C = { 2.5, 2.5 }, { 5.5, 2.5 }, { 2.5, -1.5 } -- free cell centres used by T4 / T6

--------------------------------------------------------------------------------------------------------------------
-- SERVER: prep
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
		task.wait(0.1) -- one request per 0.08 s per player is the server's rule
		return r
	end
	Q.dbg, Q.req = dbg, req

	-- copy this module where the client can require it (ReplicatedStorage.HAC_QA.<name>)
	function Q.publish()
		local folder = RS:FindFirstChild("HAC_QA") or Instance.new("Folder")
		folder.Name = "HAC_QA"
		folder.Parent = RS
		local old = folder:FindFirstChild(NAME)
		if old then
			old:Destroy()
		end
		script:Clone().Parent = folder
		return folder
	end

	-- every placed item and decoration back to storage (real requests), so the land is empty and known
	function Q.clearPlot()
		local pr = dbg("getProfile")
		local bad = 0
		for _, list in { { pr.plot.items, "building" }, { pr.plot.decor, "decor" } } do
			local copy = table.clone(list[1])
			for _, it in copy do
				local cx, cz = it.cx or (it.x + 0.5), it.cz or (it.z + 0.5)
				local r = req("Store", { kind = list[2], id = it.id, x = math.floor(cx), z = math.floor(cz), cx = cx, cz = cz })
				if not r.ok then
					bad += 1
				end
			end
		end
		local after = dbg("getProfile")
		return #after.plot.items + #after.plot.decor, bad
	end

	-- the avatar on its own land at pose (cx, cz), facing the back of the plot
	function Q.home(cx, cz)
		local p = player()
		local plot
		for _, pl in workspace.HAC_World.Plots:GetChildren() do
			if pl:GetAttribute("OwnerUserId") == p.UserId then
				plot = pl
			end
		end
		local Grid = require(RS.HAC.Shared.Grid)
		local origin = plot.Floor.CFrame * CFrame.new(0, 0.5, 0)
		local at = Grid.poseCFrame(origin, cx or Q.HOME[1], cz or Q.HOME[2], 0)
		local char = p.Character or p.CharacterAdded:Wait()
		char:PivotTo(CFrame.lookAt(at.Position + Vector3.new(0, 3.5, 0), at.Position + Vector3.new(0, 3.5, 0) + origin.LookVector))
		return plot.Name
	end

	function Q.prep(fixture)
		local L = newLog("prep")
		Q.publish()
		local f = dbg("loadFixture", fixture or "freebuild_mixed")
		L.check("prep loadFixture " .. tostring(fixture or "freebuild_mixed") .. " (Studio-only fixture)", f and f.ok, f and f.err)
		local left, bad = Q.clearPlot()
		L.check("prep every placed thing stored (server Request Store)", left == 0 and bad == 0, `left {left}, refused {bad}`)
		local g = dbg("grant", Q.GRANT)
		L.check("prep grant (Studio-only) " .. json(Q.GRANT), g and g.ok, g and g.err)
		local pr = dbg("getProfile")
		L.check("prep tutorial done (continuous placing and the session need it)", pr.tutorial and pr.tutorial.done == true)
		L.check("prep land level 3", pr.land and pr.land.level == 3, pr.land and pr.land.level)
		local plot = Q.home()
		L.line(`prep avatar put on its own plot {plot} at cell {Q.HOME[1]}, {Q.HOME[2]} (server PivotTo)`)
		L.line("prep module published to ReplicatedStorage.HAC_QA." .. NAME)
		return L.text()
	end

	return Q
end

--------------------------------------------------------------------------------------------------------------------
-- CLIENT
--------------------------------------------------------------------------------------------------------------------
local lp = Players.LocalPlayer
local H = lp:WaitForChild("HAC_ClientDebug")
local Grid = require(RS.HAC.Shared.Grid)
local Footprint = require(RS.HAC.Shared.Footprint)
local Buildings = require(RS.HAC.Shared.Buildings)
local ClientFolder = RS.HAC.Client
local function inv(...)
	return H:Invoke(...)
end
local function frames(n)
	for _ = 1, n or 1 do
		RunService.RenderStepped:Wait()
	end
end
local function waitFor(pred, t)
	local t0 = os.clock()
	while os.clock() - t0 < (t or 3) do
		if pred() then
			return true
		end
		task.wait(0.03)
	end
	return pred() and true or false
end
local function pinfo()
	return inv("placeInfo")
end
local function ainfo()
	return inv("aim", "info")
end
local function state()
	return inv("state")
end
local function hum()
	return lp.Character and lp.Character:FindFirstChildOfClass("Humanoid")
end
local function root()
	return lp.Character and lp.Character:FindFirstChild("HumanoidRootPart")
end
local function ownPlot()
	for _, p in workspace.HAC_World.Plots:GetChildren() do
		if p:GetAttribute("OwnerUserId") == lp.UserId then
			return p
		end
	end
end
local function origin()
	return ownPlot().Floor.CFrame * CFrame.new(0, 0.5, 0)
end
local function poseWorld(cx, cz)
	return origin() * Grid.poseToLocal(cx, cz)
end
local function itemAt(cx, cz)
	local s = state()
	for i, it in s.items or {} do
		local x, z = it.cx or (it.x + 0.5), it.cz or (it.z + 0.5)
		if math.abs(x - cx) < 1e-4 and math.abs(z - cz) < 1e-4 then
			return it, i, "building"
		end
	end
	for i, it in s.decor or {} do
		local x, z = it.cx or (it.x + 0.5), it.cz or (it.z + 0.5)
		if math.abs(x - cx) < 1e-4 and math.abs(z - cz) < 1e-4 then
			return it, i, "decor"
		end
	end
	return nil
end
local function stored(id)
	local s = state()
	return (s.storage and s.storage[id]) or 0
end
local function toastHas(text)
	local t = inv("toastInfo")
	if t.current and t.current.text == text then
		return true
	end
	for _, q in t.queue or {} do
		if q.text == text then
			return true
		end
	end
	return false
end
-- the avatar at pose (cx, cz) facing pose (tx, tz), the follow camera behind it (14 studs back, 10 up) looking at the
-- target. The Custom camera keeps a CFrame set from a script as its new look.
local function stand(cx, cz, tx, tz)
	local p, t = poseWorld(cx, cz), poseWorld(tx, tz)
	local d = Vector3.new(t.X - p.X, 0, t.Z - p.Z)
	d = if d.Magnitude > 1e-3 then d.Unit else origin().LookVector * -1
	local hip = p + Vector3.new(0, 3.5, 0)
	lp.Character:PivotTo(CFrame.lookAt(hip, hip + d))
	local cam = workspace.CurrentCamera
	cam.CFrame = CFrame.lookAt(hip - d * 14 + Vector3.new(0, 10, 0), t)
	frames(4)
end
local function goHome()
	stand(Q.HOME[1], Q.HOME[2], Q.HOME[1], 0)
end
local function clean()
	-- a fixture load opens the Welcome Back panel: its scrim counts as a control, so the mouse would not aim (I1)
	for _ = 1, 4 do
		inv("close")
	end
	inv("aim", "source", nil)
	inv("cancelPlace")
	inv("donePlace")
	inv("setMode", "snap")
	frames(2)
end
local function camCounter()
	local cam = workspace.CurrentCamera
	local c = { n = 0, types = {} }
	c.conn = cam:GetPropertyChangedSignal("CameraType"):Connect(function()
		c.n += 1
		table.insert(c.types, cam.CameraType.Name)
	end)
	return c
end
local function moduleSource(name)
	local m = ClientFolder:FindFirstChild(name)
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, s = pcall(function()
		return m.Source
	end)
	return if ok then s else nil
end
-- feature detection for the two packages not merged yet
local function w6Present()
	local s = moduleSource("Placement")
	return s ~= nil and (string.find(s, "PlaceCheck.verdict", 1, true) ~= nil or string.find(s, "quantizeFor", 1, true) ~= nil)
end
local function w5Present()
	return ClientFolder:FindFirstChild("PlaceFeedback") ~= nil
end

local S = {}

-- T1: the camera type never changes, walking stays, jumping off while a ghost is out and back after -------------------
S.T1 = function(L)
	clean()
	goHome()
	local h = hum()
	local cam = workspace.CurrentCamera
	local j0, w0, type0 = h.JumpHeight, h.WalkSpeed, cam.CameraType.Name
	L.line(`T1 before: CameraType {type0}, WalkSpeed {w0}, JumpHeight {j0}, Jumping enabled {h:GetStateEnabled(Enum.HumanoidStateType.Jumping)}`)
	local cc = camCounter()
	local info = inv("beginPlace", "cozy_cottage")
	frames(3)
	local a = ainfo()
	L.check("T1 a ghost is out after begin (HOOK beginPlace, no pose)", info.ghost ~= false, info.ghost and `{info.ghost.id} at {info.ghost.cx}, {info.ghost.cz}`)
	L.check("T1 CameraType unchanged by begin", cam.CameraType.Name == type0 and a.cameraType == type0, `{type0} -> {cam.CameraType.Name}`)
	L.check("T1 no overhead view opened (plotView false, camera normal)", info.plotView == false and a.camera == "normal", `plotView {tostring(info.plotView)}, camera {a.camera}`)
	L.check("T1 walking not stopped (WalkSpeed unchanged, > 0)", h.WalkSpeed == w0 and w0 > 0, `WalkSpeed {h.WalkSpeed}`)
	L.check("T1 jumping off while the ghost is out", h.JumpHeight == 0 and not h:GetStateEnabled(Enum.HumanoidStateType.Jumping),
		`JumpHeight {h.JumpHeight}, Jumping enabled {h:GetStateEnabled(Enum.HumanoidStateType.Jumping)}`)
	-- walk with the ghost out (Humanoid:MoveTo: the same Humanoid the keys drive)
	local p0 = root().Position
	local goal = poseWorld(Q.HOME[1] + 2, Q.HOME[2] - 1)
	h:MoveTo(goal)
	task.wait(1.0)
	local walked = Vector3.new(root().Position.X - p0.X, 0, root().Position.Z - p0.Z).Magnitude
	L.check("T1 the avatar walks with the ghost out (MoveTo 1 s)", walked > 5, `walked {r3(walked)} studs, ghost still out {tostring(pinfo().ghost ~= false)}`)
	local y0 = root().Position.Y
	h.Jump = true
	local maxY = y0
	for _ = 1, 30 do
		frames(1)
		maxY = math.max(maxY, root().Position.Y)
	end
	L.check("T1 a jump request does nothing while the ghost is out", maxY - y0 < 0.5, `rise {r3(maxY - y0)} studs`)
	inv("cancelPlace")
	frames(3)
	local p1 = pinfo()
	L.check("T1 cancel (no placement yet): no session", p1.session == false, `session {tostring(p1.session)}`)
	L.check("T1 jumping back after cancel", h.JumpHeight == j0 and h:GetStateEnabled(Enum.HumanoidStateType.Jumping), `JumpHeight {h.JumpHeight}`)
	L.check("T1 CameraType never changed through begin, walk and cancel", cc.n == 0 and cam.CameraType.Name == type0, `{cc.n} changes {json(cc.types)}`)
	cc.conn:Disconnect()
	goHome()
end

-- T2: the ghost follows the aim point every frame while the camera turns (aim source forced to "gamepad": the screen
-- point 45 % down; the mouse cannot be moved per frame by the bridge) ------------------------------------------------
S.T2 = function(L)
	clean()
	goHome()
	inv("aim", "source", "gamepad")
	inv("setMode", "free")
	inv("beginPlace", "cozy_cottage")
	task.wait(0.6) -- FX1 (applied by RV6): with a centre-aimed source the camera rises for about 0.3 s and the ghost waits meanwhile
	local cam = workspace.CurrentCamera
	local n, follow, skipped, maxErr, moved = 0, 0, 0, 0, 0
	local first, last
	local ownN, ownOk, ownMax = 0, 0, 0
	local band =(1 / 16) * (1.0 + 0.5) + 1e-6 -- Free: 1/16 step, hysteresis half a step + margin
	local yaw = 0
	for _ = 1, 90 do
		-- turn the camera 0.6 degrees about the avatar, then read the ghost and the aim point of this frame
		local focus = root().Position
		local rel = cam.CFrame.Position - focus
		cam.CFrame = CFrame.lookAt(focus + CFrame.Angles(0, math.rad(0.6), 0) * rel, focus + (CFrame.Angles(0, math.rad(0.6), 0) * cam.CFrame.LookVector) * 20)
		yaw += 0.6
		frames(1)
		local a = ainfo()
		if a.ghost and a.aimLocal and a.pin == false then
			n += 1
			local ex = (a.aimLocal.x + Grid.HALF) / Grid.CELL_STUDS
			local ez = (a.aimLocal.z + Grid.HALF) / Grid.CELL_STUDS
			local e = math.max(math.abs(a.ghost.cx - ex), math.abs(a.ghost.cz - ez))
			maxErr = math.max(maxErr, e)
			if e <= band then
				follow += 1
			end
			-- independent: my own ray from the aim's screen point to the floor plane (when the reach did not clamp it)
			if a.aimScreen and not a.clamped then
				local ray = cam:ScreenPointToRay(a.aimScreen.x, a.aimScreen.y)
				local o = origin()
				local lo, ld = o:PointToObjectSpace(ray.Origin), o:VectorToObjectSpace(ray.Direction)
				if ld.Y < -1e-4 then
					local hit = lo + ld * (-lo.Y / ld.Y)
					local d = math.max(math.abs(hit.X - a.aimLocal.x), math.abs(hit.Z - a.aimLocal.z))
					ownN += 1
					ownMax = math.max(ownMax, d)
					if d <= 0.25 then
						ownOk += 1
					end
				end
			end
			if last and (math.abs(last[1] - a.ghost.cx) > 1e-6 or math.abs(last[2] - a.ghost.cz) > 1e-6) then
				moved += 1
			end
			first = first or { a.ghost.cx, a.ghost.cz }
			last = { a.ghost.cx, a.ghost.cz }
		else
			skipped += 1
		end
	end
	local span = if first and last then math.max(math.abs(first[1] - last[1]), math.abs(first[2] - last[2])) else 0
	L.check("T2 frames measured with the ghost following (no pin)", n >= 60, `{n} of 90 (skipped {skipped}: pinned, clamped off the aim or no ray)`)
	L.check("T2 the ghost sits on this frame's aim point (Free, within 1.5 x 1/16 cell)", n > 0 and follow == n, `{follow} of {n} frames, max error {r3(maxErr)} cell`)
	L.check("T2 the aim point is where my own ray from the aim's screen point meets the floor (within 0.25 stud)", ownN >= 30 and ownOk == ownN,
		`{ownOk} of {ownN} unclamped frames, max {r3(ownMax)} studs`)
	L.check("T2 the ghost really travelled while the camera turned", moved >= 10 and span >= 1, `{moved} frames with a new pose, span {r3(span)} cells over {r3(yaw)} deg`)
	L.check("T2 camera stayed the follow camera", cam.CameraType == Enum.CameraType.Custom, cam.CameraType.Name)
	clean()
	goHome()
end

-- T3: start rule and home rule -----------------------------------------------------------------------------------------
S.T3 = function(L)
	clean()
	goHome()
	inv("aim", "source", "gamepad")
	inv("setMode", "free")
	local before = stored("cozy_cottage")
	local info = inv("beginPlace", "cozy_cottage")
	task.wait(0.6) -- FX1 (applied by RV6): with a centre-aimed source the camera rises for about 0.3 s and the ghost waits meanwhile
	local a = ainfo()
	local ok = a.ghost and a.aimLocal and a.pin == false
	local e = if ok then math.max(math.abs(a.ghost.cx - (a.aimLocal.x + Grid.HALF) / Grid.CELL_STUDS), math.abs(a.ghost.cz - (a.aimLocal.z + Grid.HALF) / Grid.CELL_STUDS)) else -1
	L.check("T3 on the own plot, aim on the land: the ghost starts AT the aim point (no pin)", ok and e <= 0.1, `pin {tostring(a.pin)}, error {r3(e)} cell, ghost {a.ghost and a.ghost.cx}, {a.ghost and a.ghost.cz}`)
	clean()
	-- off the plot: 45 studs in front of the porch (5.6 cells past the land's front edge)
	local o = origin()
	local hip = poseWorld(Q.HOME[1], 8 + 45 / Grid.CELL_STUDS) + Vector3.new(0, 3.5, 0)
	lp.Character:PivotTo(CFrame.lookAt(hip, hip - o.LookVector))
	frames(4)
	local away = ainfo().home
	info = inv("beginPlace", "cozy_cottage")
	frames(2)
	L.check("T3 off the own plot: no ghost", info.ghost == false, `home distance {r3(away.distance)} studs, atHome {tostring(away.atHome)}, canBuild {tostring(away.canBuild)}`)
	L.check("T3 off the own plot: the words 'Go home to build'", toastHas("Go home to build"), json(inv("toastInfo").current))
	L.check("T3 off the own plot: the item stays in the Inventory", stored("cozy_cottage") == before, `{before} -> {stored("cozy_cottage")}`)
	-- the plot's front path (between the porch and the pavement): PENDING_FX1 startFromFrontPath
	clean()
	local floor = ownPlot().Floor
	local pathZ = floor.Size.Z / 2 + Grid.PORCH_DEPTH + Grid.PATH_LEN * 0.5
	local fp = (floor.CFrame * CFrame.new(0, floor.Size.Y / 2 + 3.5, pathZ)).Position
	-- face the land (floor -Z = its LookVector), the camera behind the avatar on the pavement side
	lp.Character:PivotTo(CFrame.lookAt(fp, fp + floor.CFrame.LookVector))
	workspace.CurrentCamera.CFrame = CFrame.lookAt(fp - floor.CFrame.LookVector * 12 + Vector3.new(0, 8, 0), fp + floor.CFrame.LookVector * 20)
	frames(4)
	local onPath = ainfo().home
	info = inv("beginPlace", "cozy_cottage")
	frames(2)
	local pathDetail = `front path {r3(pathZ)} studs from the floor centre, home distance {r3(onPath.distance)}, atHome {tostring(onPath.atHome)}, canBuild {tostring(onPath.canBuild)}, ghost {tostring(info.ghost ~= false)}`
	-- Measured 2026-11-21 (W8, PLAY): this already holds BEFORE FX1 in the middle of the front path (World.plotAtCharacter
	-- counts floor + porch + front path, the whole floor wide), so both settings of the switch expect a start here.
	L.check(`T3 PENDING_FX1 ({if fx1("startFromFrontPath") then "new" else "today"}) standing on the front path: a placement starts`, info.ghost ~= false, pathDetail)
	clean()
	-- walking away with a ghost out: past 24 studs from the land the ghost goes
	goHome()
	inv("beginPlace", "cozy_cottage")
	frames(2)
	local had = pinfo().ghost ~= false
	hip = poseWorld(Q.HOME[1], 8 + 40 / Grid.CELL_STUDS) + Vector3.new(0, 3.5, 0)
	lp.Character:PivotTo(CFrame.lookAt(hip, hip - o.LookVector))
	local gone = waitFor(function()
		return pinfo().ghost == false
	end, 2)
	local p = pinfo()
	L.check("T3 walking 40 studs off the land with a ghost out cancels it", had and gone, `distance {r3(ainfo().home.distance)} studs, ghost {tostring(p.ghost ~= false)}`)
	L.check("T3 ... the session ends and 'Go home to build' is said", p.session == false and toastHas("Go home to build"), `session {tostring(p.session)}`)
	L.check("T3 ... nothing left the Inventory", stored("cozy_cottage") == before, `{before} -> {stored("cozy_cottage")}`)
	clean()
	goHome()
end

-- T4: place, rotate, Snap / Free, continuous placing, Done; move, cancel a move ----------------------------------------
local function waitJob(after)
	local j
	waitFor(function()
		local jobs = pinfo().jobs
		j = jobs[#jobs]
		return j ~= nil and j.seq > after and (j.state == "settled" or j.state == "refused")
	end, 6)
	return j
end
local function lastSeq()
	local jobs = pinfo().jobs
	return if #jobs > 0 then jobs[#jobs].seq else 0
end
S.T4 = function(L)
	clean()
	goHome()
	local cam = workspace.CurrentCamera
	local cc = camCounter()
	local A, B = Q.A, Q.B
	local before = stored("cozy_cottage")
	inv("beginPlace", "cozy_cottage", { cx = A[1], cz = A[2], rot = 0, mode = "snap" })
	local g = pinfo().ghost
	L.check("T4 ghost at the asked Snap pose", g and g.cx == A[1] and g.cz == A[2] and g.rot == 0, g and `{g.cx}, {g.cz} @ {g.rot}`)
	g = inv("rotate", 1).ghost
	local r1 = g.rot
	g = inv("rotate", -1).ghost
	L.check("T4 rotate in Snap: +90, then back", r1 == 90 and g.rot == 0, `{r1}, then {g.rot}`)
	inv("setMode", "free")
	g = inv("rotate", 1).ghost
	L.check("T4 rotate in Free: 15 degree steps", g.rot == 15, g.rot)
	g = inv("moveToPose", A[1] + 0.3, A[2] + 0.3).ghost
	L.check("T4 Free pose on the 1/16 lattice", math.abs(g.cx * 16 - math.floor(g.cx * 16 + 0.5)) < 1e-9 and math.abs(g.cx - (A[1] + 0.3)) <= 1 / 32 + 1e-9,
		`asked {A[1] + 0.3}, got {g.cx}, {g.cz} @ {g.rot}`)
	g = inv("setMode", "snap").ghost
	L.check("T4 back to Snap: cell centre, nearest quarter turn", g.cx == math.floor(g.cx) + 0.5 and g.cz == math.floor(g.cz) + 0.5 and g.rot % 90 == 0, `{g.cx}, {g.cz} @ {g.rot}`)
	g = inv("moveToPose", A[1], A[2]).ghost
	L.check("T4 the spot fits (verdict before Place)", g.valid == true, g.reason)
	local seq = lastSeq()
	inv("confirm")
	local j = waitJob(seq)
	L.check("T4 Place settled by the server", j and j.state == "settled", j and `{j.state} {tostring(j.err)} reply {tostring(j.replyMs)} ms`)
	waitFor(function()
		return itemAt(A[1], A[2]) ~= nil
	end, 2)
	L.check("T4 the cottage is saved at the pose", itemAt(A[1], A[2]) ~= nil, `storage {before} -> {stored("cozy_cottage")}`)
	-- continuous placing: the next ghost of the same id comes by itself, the session is on, Done is up
	local nextG = waitFor(function()
		local p = pinfo()
		return p.ghost ~= false and p.ghost.id == "cozy_cottage"
	end, 1.5)
	local p = pinfo()
	L.check("T4 continuous placing: the next cottage ghost is out by itself", nextG, `phase {p.phase}, pendingNext {tostring(p.pendingNext)}`)
	L.check("T4 the session is on while the next ghost is out", p.session == true, `session {tostring(p.session)}, Done shown {tostring(p.doneVisible)}`)
	inv("cancelPlace")
	frames(3)
	p = pinfo()
	local detail = `ghost {tostring(p.ghost ~= false)}, session {tostring(p.session)}, Done {tostring(p.doneVisible)}, JumpHeight {hum().JumpHeight}`
	if fx1("sessionEndsWhenEmpty") then
		L.check("T4 PENDING_FX1 (new) cancel with an empty hand: the session ends (no Done, jumping back)",
			p.ghost == false and p.session == false and p.doneVisible == false and hum().JumpHeight > 0, detail)
	else
		L.check("T4 PENDING_FX1 (today) cancel in a session: the session rests (no ghost, Done shown, no jumping)",
			p.ghost == false and p.session == true and p.doneVisible == true and hum().JumpHeight == 0, detail)
	end
	-- the G words (W5): HOOK setMode toggle = Placement.toggleMode, the same function as the G key and the button
	inv("beginPlace", "cozy_cottage", { cx = B[1], cz = B[2], rot = 0, mode = "snap" })
	inv("setMode", "toggle")
	local tFree = toastHas("Free: small steps")
	inv("setMode", "toggle")
	L.check("T4 the Snap / Free toggle says 'Free: small steps' and 'Snap: lines up with the grid'", tFree and toastHas("Snap: lines up with the grid"),
		json(inv("toastInfo").current))
	inv("beginPlace", "cozy_cottage", { cx = B[1], cz = B[2], rot = 0 })
	inv("moveToPose", B[1], B[2])
	seq = lastSeq()
	inv("confirm")
	j = waitJob(seq)
	L.check("T4 a second Place in the same session settles", j and j.state == "settled", j and j.state)
	waitFor(function()
		return pinfo().ghost ~= false
	end, 1.5)
	inv("donePlace")
	frames(3)
	p = pinfo()
	local h = hum()
	L.check("T4 Done: no ghost, session off, Done bar gone", p.ghost == false and p.session == false and p.doneVisible == false,
		`ghost {tostring(p.ghost ~= false)}, session {tostring(p.session)}, Done {tostring(p.doneVisible)}`)
	L.check("T4 Done: jumping back", h.JumpHeight > 0 and h:GetStateEnabled(Enum.HumanoidStateType.Jumping), `JumpHeight {h.JumpHeight}`)
	-- move an existing item: pick up A, put it on C
	local C = Q.C
	p = inv("pickUpPose", A[1], A[2])
	L.check("T4 pick up: the moving ghost starts on the item's own spot", p.phase == "moving" and p.ghost and p.ghost.cx == A[1] and p.ghost.cz == A[2],
		p.ghost and `{p.phase} at {p.ghost.cx}, {p.ghost.cz}`)
	inv("moveToPose", C[1], C[2])
	seq = lastSeq()
	inv("confirm")
	j = waitJob(seq)
	waitFor(function()
		return itemAt(C[1], C[2]) ~= nil and itemAt(A[1], A[2]) == nil
	end, 2)
	L.check("T4 Move settled: the item stands on the new spot, none on the old", j and j.state == "settled" and itemAt(C[1], C[2]) ~= nil and itemAt(A[1], A[2]) == nil,
		j and `{j.action} {j.state}`)
	-- cancel a move: the item stays and is drawn again
	inv("pickUpPose", C[1], C[2])
	frames(2)
	inv("cancelPlace")
	frames(3)
	local m
	for _, c in ownPlot().Items:GetChildren() do
		if c:GetAttribute("PoseCx") == C[1] and c:GetAttribute("PoseCz") == C[2] then
			m = c
		end
	end
	local ltm = 0
	if m then
		for _, d in m:GetDescendants() do
			if d:IsA("BasePart") then
				ltm = math.max(ltm, d.LocalTransparencyModifier)
			end
		end
	end
	L.check("T4 cancel a move: the item is still there and drawn (LocalTransparencyModifier 0)", itemAt(C[1], C[2]) ~= nil and m ~= nil and ltm == 0, `model {tostring(m ~= nil)}, max LTM {ltm}`)
	L.check("T4 CameraType never changed through place, continuous, Done, move, cancel", cc.n == 0 and cam.CameraType == Enum.CameraType.Custom, `{cc.n} changes`)
	cc.conn:Disconnect()
	clean()
end

-- T5: the whole store / Undo round trip through the real paths (HOOK aim roundTrip: place from the Inventory, move,
-- store, Undo inside 8 s), and the Undo bar's 8 s -------------------------------------------------------------------
S.T5 = function(L)
	clean()
	goHome()
	local r = inv("aim", "roundTrip", "sb_porch_bungalow", true)
	for _, e in r.log or {} do
		local extra = e.server and `server {e.server.state or ""} {tostring(e.server.err)}` or (e.undo and `undo {json(e.undo)}` or (e.err or ""))
		L.check(`T5 roundTrip {e.step} (camera {e.view and e.view.camera}, {e.view and e.view.cameraType})`, e.ok and e.view and e.view.camera == "normal" and e.view.cameraType == "Custom", extra)
	end
	L.check("T5 roundTrip complete", r.ok == true, json({ id = r.id, n = #(r.log or {}) }))
	local u
	for _, e in r.log or {} do
		if e.step == "store" then
			u = e.undo
		end
	end
	L.check("T5 the Undo slot after Store offers about 8 s", u and type(u.expiresIn) == "number" and u.expiresIn > 6 and u.expiresIn <= 8.05, u and `expiresIn {r3(u.expiresIn)} s, kind {tostring(u.kind)}`)
	clean()
end

-- T6: the Top view only on request (and it really switches with a ghost out); the camera after it --------------------
S.T6 = function(L)
	clean()
	goHome()
	local cam = workspace.CurrentCamera
	inv("beginPlace", "cozy_cottage")
	frames(3)
	local a0 = ainfo()
	L.check("T6 a ghost out does not open the Top view", a0.camera == "normal" and a0.plotView == false and cam.CameraType == Enum.CameraType.Custom, `{a0.camera} / {a0.cameraType}`)
	-- measured inside this call: the bridge puts the CameraType back after an execute_luau that changed it
	local a1 = inv("aim", "top", true)
	task.wait(0.6)
	local h = hum()
	local p1 = pinfo()
	L.check("T6 Top view on request (aim top true): overhead camera, ghost still in the hand", a1.plotView == true and a1.camera == "top" and p1.ghost ~= false,
		`camera {a1.camera}, CameraType {cam.CameraType.Name}, ghost {tostring(p1.ghost ~= false)}`)
	L.check("T6 Top view: CameraType Scriptable, avatar frozen", cam.CameraType == Enum.CameraType.Scriptable and h.WalkSpeed == 0, `WalkSpeed {h.WalkSpeed}`)
	local a2 = inv("aim", "top", false)
	task.wait(0.8)
	local p2 = pinfo()
	L.check("T6 Walk view again: follow camera, ghost still out, walk-only", a2.camera == "normal" and cam.CameraType == Enum.CameraType.Custom and p2.ghost ~= false and h.WalkSpeed > 0 and h.JumpHeight == 0,
		`CameraType {cam.CameraType.Name}, WalkSpeed {h.WalkSpeed}, JumpHeight {h.JumpHeight}`)
	clean()
	frames(3)
	L.check("T6 after Done the camera is the follow camera", cam.CameraType == Enum.CameraType.Custom and pinfo().plotView == false, cam.CameraType.Name)
end

-- T7: a selection behind the camera, or farther than 68 studs, closes itself -----------------------------------------
S.T7 = function(L)
	clean()
	local C = Q.C
	if not itemAt(C[1], C[2]) then
		L.line("T7 note: no item on C; run T4 first")
	end
	stand(C[1], C[2] + 3, C[1], C[2])
	local p = inv("selectPose", C[1], C[2])
	frames(3)
	L.check("T7 the item in front of the camera is selected", pinfo().selected ~= false, json(p.selected))
	-- turn the camera half round: the item is now behind it
	local cam = workspace.CurrentCamera
	local focus = root().Position
	cam.CFrame = CFrame.lookAt(poseWorld(C[1], C[2] - 2) + Vector3.new(0, 10, 0), focus + (focus - poseWorld(C[1], C[2])) * 2)
	local closed = waitFor(function()
		return pinfo().selected == false
	end, 1.5)
	local depth = cam:WorldToViewportPoint(poseWorld(C[1], C[2]) + Vector3.new(0, 2, 0)).Z
	L.check("T7 behind the camera: the selection closes by itself", closed, `item depth {r3(depth)} studs (negative = behind)`)
	-- far: select from near, then stand on the far end of the own land, looking at it
	stand(C[1], C[2] + 3, C[1], C[2])
	inv("selectPose", C[1], C[2])
	frames(2)
	local wasSel = pinfo().selected ~= false
	stand(C[1], 7.5, C[1], C[2])
	local far = waitFor(function()
		return pinfo().selected == false
	end, 1.5)
	local d = (root().Position - poseWorld(C[1], C[2])) * Vector3.new(1, 0, 1)
	L.check("T7 farther than 68 studs (still on the own land): the selection closes", wasSel and far,
		`distance {r3(d.Magnitude)} studs, on the plot {tostring(ainfo().home.atHome)}, in front {tostring(cam:WorldToViewportPoint(poseWorld(C[1], C[2])).Z > 0)}`)
	stand(C[1], C[2] + 3, C[1], C[2])
	inv("selectPose", C[1], C[2])
	frames(2)
	stand(C[1], C[2] + 5, C[1], C[2])
	frames(10)
	L.check("T7 control: a selection in front and 40 studs away stays", pinfo().selected ~= false, `distance {r3(((root().Position - poseWorld(C[1], C[2])) * Vector3.new(1, 0, 1)).Magnitude)} studs`)
	inv("selectPose", nil, nil)
	goHome()
end

-- T8: the ghost's verdict against the server's reply for N seeded poses (HOOK aim agree: real Place requests) ---------
S.T8 = function(L, n, seed)
	clean()
	goHome()
	n = n or 12
	for _, c in { { "cozy_cottage", seed or 15 }, { "bench", (seed or 15) + 1 } } do
		local r = inv("aim", "agree", n, c[2], c[1])
		local mm = {}
		for _, m in r.mismatches or {} do
			table.insert(mm, json(m))
		end
		L.check(`T8 agree {c[1]} seed {c[2]}: same verdict and reason as the server`, r.ok == true and r.reasonAgree == n,
			`{r.reasonAgree} of {r.n} (ok agree {r.okAgree}), placed {r.placed}, refused {r.refused}, views {json(r.views)} {table.concat(mm, "; ")}`)
	end
	clean()
end

-- T9: the two packages not merged yet (W6 snap slots / cap / PlaceCheck, W5 rim, tint, blocker words) ---------------
S.T9 = function(L)
	clean()
	goHome()
	local w6, w5 = w6Present(), w5Present()
	L.line(`T9 W6 in the client: {tostring(w6)} (Placement.luau mentions PlaceCheck.verdict / quantizeFor); W5: {tostring(w5)} (Client.PlaceFeedback exists)`)
	-- W6: the bench's Snap slot (0.5 x 0.25 cells), not the cell centre
	stand(2.3, 4.8, 2.3, 2.3)
	inv("beginPlace", "bench", { cx = 2.3, cz = 2.3, rot = 0, mode = "snap" })
	local g = pinfo().ghost
	local ex, ez = Footprint.quantizeFor("bench", "decor", 2.3, 2.3, 0, "snap")
	L.pending("PENDING_W6", w6, "bench in Snap sits in its own slot (Footprint.quantizeFor)", g and math.abs(g.cx - ex) < 1e-9 and math.abs(g.cz - ez) < 1e-9,
		g and `ghost {g.cx}, {g.cz}; slot {ex}, {ez}; old cell centre 2.5, 2.5`)
	inv("rotate", 1)
	g = pinfo().ghost
	local qx, qz = Footprint.quantizeFor("bench", "decor", g.cx, g.cz, 90, "snap")
	L.pending("PENDING_W6", w6, "a quarter turn re-snaps to the swapped slots", g and g.rot == 90 and math.abs(g.cx - qx) < 1e-9 and math.abs(g.cz - qz) < 1e-9, g and `{g.cx}, {g.cz} @ {g.rot}`)
	inv("cancelPlace")
	-- W5: a ghost touching a building: the card names it, the building is tinted, a rim is drawn
	local B = Q.B
	if itemAt(B[1], B[2]) then
		stand(B[1] - 0.5, B[2] + 2.5, B[1] - 0.5, B[2]) -- a hook pose off the screen would let go at once (pin "lost")
		inv("beginPlace", "bench", { cx = B[1] - 0.5, cz = B[2], rot = 90, mode = "free" })
		frames(3)
		g = pinfo().ghost
		local want = "Too close to the " .. (Buildings.byId.cozy_cottage and Buildings.byId.cozy_cottage.name or "?")
		L.check("T9 control: the bench over the cottage's edge is refused (overlap)", g and g.valid == false and g.reasonCode == "overlap", g and `{tostring(g.reasonCode)} '{tostring(g.reason)}'`)
		L.pending("PENDING_W5", w5, "the card names the blocker ('" .. want .. "')", g and g.reason == want, g and `card '{tostring(g.reason)}'`)
		local tinted = false
		local target
		for _, c in ownPlot().Items:GetChildren() do
			if c:GetAttribute("PoseCx") == B[1] and c:GetAttribute("PoseCz") == B[2] then
				target = c
			end
		end
		for _, d in workspace:GetDescendants() do
			if (d:IsA("Highlight") or d:IsA("SelectionBox")) and target and d.Adornee and (d.Adornee == target or d.Adornee:IsDescendantOf(target)) and (not d:IsA("Highlight") or d.Enabled) then
				tinted = true
			end
		end
		L.pending("PENDING_W5", w5, "the blocking building is tinted (my own search: an enabled Highlight / SelectionBox adorning it)", tinted, `blocker model {tostring(target and target.Name)}`)
		local fb = inv("feedback") or {}
		L.pending("PENDING_W5", w5, "HOOK feedback: blocked = red rim on the plate, the blocker named and tinted",
			fb.rim and fb.rim > 0 and fb.ok == false and type(fb.blocker) == "table" and fb.blocker.id == "cozy_cottage" and fb.tinted ~= false and fb.tintsInFx == 1,
			`rim {tostring(fb.rim)} strips {tostring(fb.rimColor)}, plate {tostring(fb.plateColor)}, blocker {json(fb.blocker)}, tinted {tostring(fb.tinted)}, tints {tostring(fb.tintsInFx)}, words '{tostring(fb.words)}'`)
		local redRim = fb.rimColor
		-- move to a spot that fits: the rim changes colour, the tint goes
		inv("moveToPose", B[1] - 1.5, B[2])
		frames(3)
		fb = inv("feedback") or {}
		g = pinfo().ghost
		L.pending("PENDING_W5", w5, "HOOK feedback: fits = a rim of another colour, no tint left", g and g.valid and fb.rim and fb.rim > 0 and fb.rimColor ~= redRim and fb.tinted == false and fb.tintsInFx == 0,
			`valid {tostring(g and g.valid)}, rim {tostring(fb.rimColor)} (blocked {tostring(redRim)}), tinted {tostring(fb.tinted)}, tints {tostring(fb.tintsInFx)}`)
		inv("cancelPlace")
		frames(2)
		fb = inv("feedback") or {}
		L.pending("PENDING_W5", w5, "HOOK feedback: cancel drops the rim and the tint", fb.attached == false and fb.tintsInFx == 0 and (fb.rim or 0) == 0,
			`attached {tostring(fb.attached)}, rim {tostring(fb.rim)}, tints {tostring(fb.tintsInFx)}`)
		-- a decoration in the way: PENDING_FX1 decorBlockerNamed
		local Decor = require(RS.HAC.Shared.Decor)
		inv("beginPlace", "bench", { cx = B[1] - 1.5, cz = B[2], rot = 0, mode = "free" })
		inv("confirm")
		waitFor(function()
			return itemAt(B[1] - 1.5, B[2]) ~= nil
		end, 3)
		inv("cancelPlace")
		inv("beginPlace", "bench", { cx = B[1] - 1.5 + 1 / 16, cz = B[2], rot = 0, mode = "free" })
		frames(3)
		g = pinfo().ghost
		local wantDecor = if fx1("decorBlockerNamed") then "Too close to the " .. Decor.byId.bench.name else "Too close to a decoration"
		L.check(`T9 PENDING_FX1 ({if fx1("decorBlockerNamed") then "new" else "today"}) a bench into a bench: '{wantDecor}'`, g and g.valid == false and g.reason == wantDecor,
			g and `card '{tostring(g.reason)}' ({tostring(g.reasonCode)})`)
		inv("cancelPlace")
		local it = itemAt(B[1] - 1.5, B[2])
		if it then
			-- store it again through the select bar's own path is INPUT; the server copy goes back with the next prep
			L.line(`T9 note: a bench was left at {B[1] - 1.5}, {B[2]} (prep clears it)`)
		end
	else
		L.line("T9 note: no cottage on B (run T4 first): the W5 checks were not run")
	end
	clean()
end

-- T10: M15 FX3 (fix round 2, docs/m15/FX3_fix_round_2.md): Free does not stick (N2), the selection outline (S3), the
-- Undo bar and the income card apart (S4), the desktop key lines' backdrop (N5). HOOK + PLAY; the touch items (S1, S2,
-- S5) are INPUT on the emulated phone and are in the report, not here. Needs prep (free cells A and C).
S.T10 = function(L)
	clean()
	goHome()
	local fx3 = function()
		return inv("fx3") or {}
	end
	-- N2: Free chosen with G (the same function: setMode toggle) holds for the next continuous ghost, not for a fresh start
	inv("beginPlace", "bench")
	frames(2)
	inv("setMode", "toggle")
	local chosen = fx3().poseMode
	local seq0 = #(pinfo().jobs or {})
	inv("moveToPose", Q.A[1], Q.A[2])
	inv("confirm")
	local next = waitFor(function()
		local p = pinfo()
		return p.ghost ~= false and #(p.jobs or {}) > seq0
	end, 3)
	L.check("T10 N2 Free chosen with G holds for the next continuous ghost (same session)", chosen == "free" and next and fx3().poseMode == "free",
		`chosen {tostring(chosen)}, next ghost {tostring(next)}, mode {tostring(fx3().poseMode)}`)
	inv("cancelPlace")
	frames(2)
	inv("beginPlace", "bench")
	frames(2)
	L.check("T10 N2 a fresh start after that session is Snap", fx3().poseMode == "snap", tostring(fx3().poseMode))
	-- N5: the desktop key lines have a backdrop the size of the text
	local kh = lp.PlayerGui:FindFirstChild("KeyHint", true)
	L.check("T10 N5 the key lines have a quiet dark backdrop", kh ~= nil and kh.BackgroundTransparency < 1 and kh.AbsoluteSize.X < 420,
		kh and `transparency {r3(kh.BackgroundTransparency)}, width {math.floor(kh.AbsoluteSize.X)}, shown {tostring(kh.Visible)}` or "no KeyHint")
	inv("cancelPlace")
	-- the bench just placed on A (Snap slot: look it up near A)
	local b = itemAt(Q.A[1], Q.A[2])
	if not b then
		for _, it in (state().decor or {}) do
			local x, z = it.cx or (it.x + 0.5), it.cz or (it.z + 0.5)
			if math.abs(x - Q.A[1]) <= 0.5 and math.abs(z - Q.A[2]) <= 0.5 then
				b = it
			end
		end
	end
	if b then
		local bx, bz = b.cx or (b.x + 0.5), b.cz or (b.z + 0.5) -- (a pose on a cell centre is saved as x, z only)
		-- (a pose with a stand-in still on its way cannot be selected, "One moment": wait for the job to settle)
		waitFor(function()
			for _, j in pinfo().jobs or {} do
				if j.state ~= "settled" and j.state ~= "refused" then
					return false
				end
			end
			return true
		end, 5)
		inv("selectPose", bx, bz)
		frames(2)
		-- S3: exactly one outline, on the selected item; none after Close
		local s = fx3().select or {}
		L.check("T10 S3 a selected decoration gets one outline (HAC_SelectOutline)", s.outlines == 1 and s.adornee ~= false, json(s))
		inv("select", nil)
		frames(2)
		s = fx3().select or {}
		L.check("T10 S3 ... and none after the selection closes", s.outlines == 0, json(s))
		L.line(`T10 note: a bench was left at {Q.A[1]}, {Q.A[2]} (the next prep clears it)`)
	end
	clean()
	-- S4: a cottage on C, selected, turned in place: the Undo bar docks at the bottom and does not cover the income card
	stand(Q.C[1], Q.C[2] + 3, Q.C[1], Q.C[2])
	if not itemAt(Q.C[1], Q.C[2]) then
		inv("placeAt", "cozy_cottage", Q.C[1], Q.C[2], 0, "snap")
		waitFor(function()
			return itemAt(Q.C[1], Q.C[2]) ~= nil
		end, 3)
		inv("cancelPlace")
	end
	inv("selectPose", Q.C[1], Q.C[2])
	frames(3)
	local s = fx3().select or {}
	L.check("T10 S3 a selected building gets one outline", s.outlines == 1 and s.adornee ~= false, json(s))
	inv("rotate", 1)
	local up = waitFor(function()
		return fx3().undoRect ~= false
	end, 3)
	frames(4)
	local f = fx3()
	local ins = game:GetService("GuiService"):GetGuiInset()
	local c, u = f.card, f.undoRect
	local cr = if c and c.pos then { c.pos[1] + ins.X, c.pos[2] + ins.Y, c.pos[1] + c.size[1] + ins.X, c.pos[2] + c.size[2] + ins.Y } else nil
	local overlap = cr ~= nil and u ~= false and cr[1] < u[3] and cr[3] > u[1] and cr[2] < u[4] and cr[4] > u[2]
	L.check("T10 S4 after a turn in place the Undo bar does not cover the income card", up and cr ~= nil and not overlap,
		`undo {json(u)}, card {json(cr)}, pass {tostring(c and c.pass)}`)
	L.check("T10 S4 ... and the card still shows the income", c and type(c.lines) == "table" and string.find(c.lines[1] or "", "/ min", 1, true) ~= nil, c and tostring(c.lines[1]))
	local vp = workspace.CurrentCamera.ViewportSize
	L.check("T10 S4 the Undo bar docks at the bottom edge while the action bar is open", u ~= false and u[4] >= vp.Y - 20, `undo bottom {u and math.floor(u[4])}, viewport {math.floor(vp.Y)}`)
	inv("undo")
	task.wait(0.6)
	clean()
end

-- INPUT helpers --------------------------------------------------------------------------------------------------------
-- I1: the GUI px of two land cells for the desktop mouse (move there with user_mouse_input, then I1check)
S.I1 = function(L)
	clean()
	goHome()
	inv("setMode", "snap")
	inv("beginPlace", "cozy_cottage")
	frames(3)
	local out = {}
	for _, c in { { 2.5, 2.5 }, { 5.5, 1.5 } } do
		local s = inv("aim", "screenOf", c[1], c[2])
		table.insert(out, { cx = c[1], cz = c[2], x = math.floor(s.x + 0.5), y = math.floor(s.y + 0.5), on = s.on })
	end
	_G.HAC_QA_I1 = out
	L.line("I1 move the mouse (user_mouse_input moveTo) to " .. json(out) .. " in turn; after each, run I1check with the index")
	L.check("I1 both cells on screen", out[1].on and out[2].on)
end
S.I1check = function(L, i)
	local t = (_G.HAC_QA_I1 or {})[i or 1]
	frames(3)
	local a = ainfo()
	local g = a.ghost
	L.check(`I1 INPUT desktop mouse over cell {t and t.cx}, {t and t.cz}: the ghost is there`, t and g and math.abs(g.cx - t.cx) < 1e-6 and math.abs(g.cz - t.cz) < 1e-6,
		g and `ghost {g.cx}, {g.cz}, source {a.source}, pin {tostring(a.pin)}`)
end
-- I1placed: after a real left click at target 2 (user_mouse_input mouseButtonClick there)
S.I1placed = function(L)
	local t = (_G.HAC_QA_I1 or {})[2]
	waitFor(function()
		return t ~= nil and itemAt(t.cx, t.cz) ~= nil
	end, 3)
	L.check("I1 INPUT a left click places the cottage under the pointer", t and itemAt(t.cx, t.cz) ~= nil, t and `{t.cx}, {t.cz}`)
	local g = pinfo().ghost
	-- measured, not judged (W3 risk 3): where the next continuous ghost starts with the mouse still on the new building
	L.line(`I1 INFO the next continuous ghost starts at {g and g.cx}, {g and g.cz}, valid {tostring(g and g.valid)}, '{tostring(g and g.reason)}' (mouse not moved)`)
	clean()
end
-- I2: the Roads button in the Top view (road painting keeps the overhead camera)
-- Open the Top view by INPUT first (user_keyboard_input keyPress T): an execute_luau that changes the CameraType gets
-- it put back by the bridge when the call ends, so a hook-opened Top view would not survive until the click.
-- a GuiButton whose own or child text contains `word` and that is really drawn (every ancestor visible, GUI enabled)
local function shownButton(word, root)
	local best
	for _, d in (root or lp.PlayerGui):GetDescendants() do
		if d:IsA("GuiButton") then
			local txt = if d:IsA("TextButton") then d.Text else ""
			for _, c in d:GetDescendants() do
				if c:IsA("TextLabel") then
					txt ..= c.Text
				end
			end
			if string.find(txt, word, 1, true) then
				local shown, o = true, d
				while o and o ~= lp.PlayerGui do
					if (o:IsA("GuiObject") and not o.Visible) or (o:IsA("LayerCollector") and not o.Enabled) then
						shown = false
					end
					o = o.Parent
				end
				if shown and d.AbsoluteSize.X > 0 then
					best = d
				end
			end
		end
	end
	return best
end
local function px(btn)
	local p, s = btn.AbsolutePosition, btn.AbsoluteSize
	return math.floor(p.X + s.X / 2), math.floor(p.Y + s.Y / 2)
end
S.I2prep = function(L)
	clean()
	goHome()
	local b = shownButton("My Plot")
	if b then
		local x, y = px(b)
		L.line(`I2prep click My Plot at GUI px {x}, {y} (user_mouse_input), wait 1.5 s, then I2`)
	end
	L.check("I2prep the My Plot button is shown", b ~= nil)
end
S.I2 = function(L)
	local cam = workspace.CurrentCamera
	L.check("I2 INPUT My Plot opened the Top view", pinfo().plotView == true and cam.CameraType == Enum.CameraType.Scriptable, `plotView {tostring(pinfo().plotView)}, CameraType {cam.CameraType.Name}`)
	local btn = shownButton("Roads")
	if btn then
		local x, y = px(btn)
		L.line(`I2 click the Roads button at GUI px {x}, {y} (user_mouse_input), then I2check`)
	end
	L.check("I2 a Roads button is shown in the Top view", btn ~= nil)
end
S.I2check = function(L)
	local cam = workspace.CurrentCamera
	local p = pinfo()
	local bar = lp.PlayerGui:FindFirstChild("RoadBar", true)
	L.check("I2 INPUT road painting: the paint bar is up and the Top view stays (plotView, CameraType Scriptable)",
		bar ~= nil and bar.Visible and p.plotView == true and cam.CameraType == Enum.CameraType.Scriptable, `RoadBar {tostring(bar ~= nil and bar.Visible)}, plotView {tostring(p.plotView)}, CameraType {cam.CameraType.Name}`)
	inv("donePlace")
	task.wait(1.0)
	L.check("I2 Done after road painting: the follow camera is back", cam.CameraType == Enum.CameraType.Custom and pinfo().plotView == false, cam.CameraType.Name)
end
-- I3: Store from the select bar by a real click, the Undo bar, and its 8 s
S.I3 = function(L)
	clean()
	local C = Q.C
	stand(C[1], C[2] + 3, C[1], C[2])
	inv("selectPose", C[1], C[2])
	frames(3)
	local bar = lp.PlayerGui:FindFirstChild("HAC_Pins") and lp.PlayerGui.HAC_Pins:FindFirstChild("SelectBar")
	local btn = bar and shownButton("Store", bar)
	_G.HAC_QA_I3 = { id = itemAt(C[1], C[2]) and itemAt(C[1], C[2]).id, n = 0 }
	if btn then
		local x, y = px(btn)
		L.line(`I3 click Store at GUI px {x}, {y}, then I3check`)
	end
	L.check("I3 the select bar shows a Store button", btn ~= nil)
end
S.I3check = function(L)
	local C = Q.C
	local gone = waitFor(function()
		return itemAt(C[1], C[2]) == nil
	end, 3)
	local u = pinfo().undo
	_G.HAC_QA_I3.t = os.clock()
	L.check("I3 INPUT Store: the item left the land", gone)
	L.check("I3 the Undo bar is up with about 8 s", pinfo().undoVisible == true and u.enabled == true and u.expiresIn > 6 and u.expiresIn <= 8.05, `expiresIn {r3(u.expiresIn)} s, kind {tostring(u.kind)}`)
end
-- I3undo: right after I3check (inside the 8 s): prints the Undo button's px; click it, then I3undone
S.I3undo = function(L)
	local b = shownButton("Undo")
	if b then
		local x, y = px(b)
		L.line(`I3undo click Undo at GUI px {x}, {y} within {r3(pinfo().undo.expiresIn)} s, then I3undone`)
	end
	L.check("I3undo the Undo button is shown", b ~= nil)
end
S.I3undone = function(L)
	local C = Q.C
	local back = waitFor(function()
		return itemAt(C[1], C[2]) ~= nil
	end, 3)
	L.check("I3undone INPUT Undo: the stored item is back on its spot", back, json(pinfo().undo.lastResult))
end
S.I3expire = function(L)
	local C = Q.C
	local waited = os.clock() - ((_G.HAC_QA_I3 and _G.HAC_QA_I3.t) or os.clock())
	if waited < 8.3 then
		task.wait(8.3 - waited)
		waited = 8.3
	end
	local u = pinfo().undo
	L.check("I3 after 8 s the Undo is gone", pinfo().undoVisible == false and u.enabled ~= true, `waited {r3(waited)} s, undo {json({ enabled = u.enabled, cleared = u.cleared })}`)
	local sent = inv("undo")
	task.wait(0.5)
	L.check("I3 ... and an Undo press then changes nothing", itemAt(C[1], C[2]) == nil, json(sent.undo and sent.undo.lastResult))
	-- put it back for later sections (real Place through the ghost)
	local id = _G.HAC_QA_I3.id or "cozy_cottage"
	inv("placeAt", id, C[1], C[2], 0, "snap")
	waitFor(function()
		return itemAt(C[1], C[2]) ~= nil
	end, 3)
	clean()
end

function Q.run(section, ...)
	assert(RunService:IsClient(), "Q.run: client only")
	local fn = S[section]
	assert(fn, "unknown section " .. tostring(section))
	local L = newLog(section)
	local ok, err = pcall(fn, L, ...)
	if not ok then
		L.check(section .. " ran to the end", false, err)
	end
	return L.text()
end

return Q
