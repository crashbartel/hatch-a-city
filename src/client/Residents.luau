--!nonstrict
-- Residents (M10 A17, PROTOTYPE; plan docs/m10/A17_residents_plan.md). A tiny villager steps out of a placed Cozy
-- Cottage, walks straight out to the porch edge, strolls a few studs along it, pauses facing the street and walks back
-- in. CLIENT ONLY and cosmetic: no server state, no remote, no profile field, no income, nothing saved; other players
-- see their own (or none).
--   * Figure: 4 anchored Parts in Workspace.HAC_Residents (never under HAC_World, so never in a Placement raycast
--     Include list); CanCollide / CanQuery / CanTouch false, no shadow, no Humanoid, no physics, no prompt, no click.
--   * Route (Residents.route, pure): plot-local studs, so rotated plots work. Door -> the column of the cell in front
--     -> the porch-edge walk line -> STROLL studs along it; the walk strip may not overlap any other item / decor
--     footprint (Footprint.overlaps). No route -> no resident.
--   * Caps: own plot only (R-W3), one per home (active is keyed by the home's model), MAX_ACTIVE per client, homes
--     within RANGE of the camera, none while placing / in the Build or Plot view, none with "Less motion".
--   * Lifetime: tied to the home's replicated model (PlotService renders it; a Store / re-render / stream-out / plot
--     release destroys or unparents it, a Move re-pivots it and rewrites PoseCx / PoseCz / PoseRot). Every end goes
--     through despawn(); the Heartbeat connection exists only while a resident is out.
-- Later: a Blender-authored walk cycle (or a baked 2-frame step) replaces the slide + bob; more home types; a door
-- part in the art instead of the CollisionBox front face.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared")
local Grid = require(Shared:WaitForChild("Grid"))
local Footprint = require(Shared:WaitForChild("Footprint"))

local Residents = {}

local T = {
	HOME_ID = "cozy_cottage", -- the starter home (every new player places one); clear centred front door
	MAX_ACTIVE = 3, -- per client
	RANGE = 120, -- studs, camera -> home, to spawn
	KEEP = 160, -- studs, camera -> resident, else it goes at once
	NEAR = 12, -- studs, character -> own land + porch (World.plotDistance): the sidewalk still counts, a visit does not
	EVERY = { 20, 40 }, -- seconds between spawn tries (random)
	WALK = 13, -- seconds of walking out + back; the speed follows the route length...
	SPEED = { 1.6, 3.5 }, -- ...within these studs / s
	PAUSE = 2, -- seconds at the far end, facing the street
	FADE = 0.5, -- seconds to appear in / vanish into the doorway
	STROLL = 10, -- studs along the porch edge
	MAX_OUT = 3, -- cells between the home's row and the porch, at most (the tutorial cottage at z 4.5 is 3)
	CORRIDOR = 0.2, -- cells: width of the walk strip tested against footprints (the figure is 0.8 studs wide)
	CRADLE_R = 2.3, -- cradle disc radius (studio/BuildWorld.luau ~366, Base Size 4.6)
	EDGE = 2, -- studs kept from the porch's side ends
	IN_DOOR = 0.5, -- studs: the walk starts this far inside the front face (it fades in while stepping out)
	BOB = 0.08, -- studs
	STEP_HZ = 1.6,
}
Residents.T = T

-- cozy_cottage's own baked villager (stage3_resident: wood_dark, shirt_blue, skin, hair_brown; XML Assets)
local PALETTE = {
	legs = Color3.fromRGB(107, 66, 38),
	shirt = Color3.fromRGB(79, 143, 230),
	skin = Color3.fromRGB(255, 201, 160),
	hair = Color3.fromRGB(122, 74, 42),
}
-- name, shape, size, offset from the feet (look = -Z, so the hair sits toward +Z = behind), colour: 2.23 studs tall
local FIGURE = {
	{ "Legs", Enum.PartType.Block, Vector3.new(0.6, 0.8, 0.35), Vector3.new(0, 0.4, 0), "legs" },
	{ "Body", Enum.PartType.Block, Vector3.new(0.8, 0.8, 0.45), Vector3.new(0, 1.2, 0), "shirt" },
	{ "Head", Enum.PartType.Ball, Vector3.new(0.58, 0.58, 0.58), Vector3.new(0, 1.88, 0), "skin" },
	{ "Hair", Enum.PartType.Ball, Vector3.new(0.6, 0.6, 0.6), Vector3.new(0, 1.93, 0.06), "hair" },
}

-- pure route ------------------------------------------------------------------------------------------------------
-- info = {cell, half, walkZ, doorDepth, gap?} (studs; gap = Grid.CRADLE_GAP; doorDepth = home pivot -> where the walk starts, along its front)
-- pose = {cx, cz, rot} of the home (cells, degrees; Grid pose: stud x = cx * cell - half)
-- occupied = Footprint rects {cx, cz, rot, w, d} of every OTHER item / decor on the plot
-- -> { Vector3 } plot-local points at y 0 (door, [front cell], porch, stroll end), or nil + reason
function Residents.route(info: any, pose: any, occupied: { any }): ({ Vector3 }?, string?)
	local rot = pose.rot % 360
	if rot % 90 ~= 0 then
		return nil, "turned" -- free turns: no axis-aligned way out (prototype)
	end
	local a = math.rad(rot)
	local fx, fz = math.floor(math.sin(a) + 0.5), math.floor(math.cos(a) + 0.5) -- front, plot-local (rot 0: +Z, the porch)
	if fz < 0 then
		return nil, "faces_back"
	end
	local cell, half = info.cell, info.half
	local px, pz = pose.cx * cell - half, pose.cz * cell - half
	if (half - pz) / cell - 0.5 > T.MAX_OUT + 1e-6 then
		return nil, "too_deep"
	end
	local colX = px + fx * cell -- the column walked to the porch: the front cell's centre line
	if math.abs(colX) > half - T.EDGE then
		return nil, "off_porch" -- the porch spans only the start floor's width (x -half .. half)
	end
	local pts = { Vector3.new(px + fx * info.doorDepth, 0, pz + fz * info.doorDepth) }
	if fx ~= 0 then
		table.insert(pts, Vector3.new(colX, 0, pz)) -- a side-facing home: out to the front cell first
	end
	table.insert(pts, Vector3.new(colX, 0, info.walkZ))
	-- stroll toward the porch's middle, or the other way when that side is too short
	local lo, hi = -half + T.EDGE, half - T.EDGE
	local dir = if colX > 0 then -1 else 1
	local endX = math.clamp(colX + dir * T.STROLL, lo, hi)
	if math.abs(endX - colX) < T.STROLL / 2 then
		endX = math.clamp(colX - dir * T.STROLL, lo, hi)
	end
	if info.gap then
		-- stop midway between two cradle slots (x = k * gap), never right behind a cradle
		endX = math.clamp((math.floor(endX / info.gap) + 0.5) * info.gap, lo, hi)
	end
	table.insert(pts, Vector3.new(endX, 0, info.walkZ))
	-- each leg as a thin rect (cells) must not overlap another footprint (touching is fine: Footprint.overlaps)
	for i = 1, #pts - 1 do
		local p, q = pts[i], pts[i + 1]
		local len = (q - p).Magnitude / cell
		if len > 1e-6 then
			local alongX = math.abs(q.X - p.X) > math.abs(q.Z - p.Z)
			local strip = {
				cx = ((p.X + q.X) / 2 + half) / cell, cz = ((p.Z + q.Z) / 2 + half) / cell,
				rot = if alongX then 90 else 0, w = T.CORRIDOR, d = len + T.CORRIDOR,
			}
			for _, o in occupied do
				if Footprint.overlaps(strip, o) then
					return nil, "blocked"
				end
			end
		end
	end
	return pts, nil
end

-- the walk line: midway between the floor's front edge (half) and the cradle discs (half + CRADLE_Z - CRADLE_R)
function Residents.walkZ(): number
	return Grid.HALF + (Grid.CRADLE_Z - T.CRADLE_R) / 2
end

-- assert-based self-check of the pure route (Edit mode: require this module and call it; also `residents check`)
function Residents.selfCheck(): string
	local info = { cell = 8, half = 32, walkZ = 32.85, doorDepth = 2.9, gap = 7 }
	local function near(v: Vector3, x: number, z: number): boolean
		return math.abs(v.X - x) < 1e-3 and math.abs(v.Z - z) < 1e-3 and v.Y == 0 -- Vector3 is float32
	end
	local function box(cx: number, cz: number): any
		return { cx = cx, cz = cz, rot = 0, w = 0.95, d = 0.95 }
	end
	-- 1 front row, facing the porch, nothing else: door -> porch -> toward the middle, stopping between cradle slots
	local r, why = Residents.route(info, { cx = 3.5, cz = 7.5, rot = 0 }, {})
	assert(r and #r == 3, "front row: " .. tostring(why))
	assert(near(r[1], -4, 30.9) and near(r[2], -4, 32.85) and near(r[3], 3.5, 32.85), "front row points")
	-- 2 the cell in front taken -> nothing; a diagonal neighbour leaves the column free
	assert(select(2, Residents.route(info, { cx = 3.5, cz = 6.5, rot = 0 }, { box(3.5, 7.5) })) == "blocked", "front cell taken")
	assert(Residents.route(info, { cx = 3.5, cz = 6.5, rot = 0 }, { box(4.5, 7.5), box(2.5, 7.5) }) ~= nil, "diagonal neighbours")
	-- 3 the tutorial cottage spot (3.5, 4.5) is allowed (3 rows out); one row deeper is not
	assert(Residents.route(info, { cx = 3.5, cz = 4.5, rot = 0 }, {}) ~= nil, "tutorial spot")
	assert(select(2, Residents.route(info, { cx = 3.5, cz = 3.5, rot = 0 }, {})) == "too_deep", "too deep")
	-- 4 facing away / free turn
	assert(select(2, Residents.route(info, { cx = 3.5, cz = 7.5, rot = 180 }, {})) == "faces_back", "faces back")
	assert(select(2, Residents.route(info, { cx = 3.5, cz = 7.5, rot = 45 }, {})) == "turned", "free turn")
	-- 5 facing +X: out to the front cell, then to the porch, stroll toward the middle; blocked by an item there
	r = Residents.route(info, { cx = 3.5, cz = 7.5, rot = 90 }, {})
	assert(r and #r == 4 and near(r[1], -1.1, 28) and near(r[2], 4, 28) and near(r[3], 4, 32.85) and near(r[4], -3.5, 32.85), "side door")
	assert(select(2, Residents.route(info, { cx = 3.5, cz = 7.5, rot = 90 }, { box(4.5, 7.5) })) == "blocked", "side cell taken")
	-- 6 the porch ends: a west-facing home in column 0 has no porch under its front cell; column 0 facing the porch
	-- strolls east, column 7 strolls west, clamped inside the porch
	assert(select(2, Residents.route(info, { cx = 0.5, cz = 7.5, rot = 270 }, {})) == "off_porch", "off porch")
	r = Residents.route(info, { cx = 0.5, cz = 7.5, rot = 0 }, {})
	assert(r and near(r[3], -17.5, 32.85), "west column strolls east")
	r = Residents.route(info, { cx = 7.5, cz = 7.5, rot = 0 }, {})
	assert(r and near(r[3], 17.5, 32.85), "east column strolls west")
	-- 7 every point stays on the plot side of the cradles and inside the porch's width
	for _, p in r :: { Vector3 } do
		assert(p.Z <= 32.85 + 1e-3 and math.abs(p.X) <= 30, "inside")
	end
	return "ok"
end

-- runtime ---------------------------------------------------------------------------------------------------------
local World, Placement, UI -- required in start(): they need the LocalPlayer (the pure part above does not)
local player = Players.LocalPlayer
local folder: Folder? = nil
local active: { [Instance]: any } = {} -- [home model] = resident record (so at most one per home)
local count = 0
local hb: RBXScriptConnection? = nil
local rng = Random.new()
local stats = { spawned = 0, despawned = 0, conns = 0, why = {} :: { [string]: number }, lastSkip = "" } -- conns: live

local function blocked(): string?
	if UI and UI.Motion.reduced then
		return "reduced_motion"
	end
	if Placement and (Placement.active ~= nil or Placement.plotView == true or Placement.session == true) or World and World.quiet then -- M15 W3: session = the player is building
		return "build_view" -- placing, the Build / Plot view, or its linger after a placement (World.setQuiet)
	end
	-- the character left its own plot (a visit, a walk down the street); no character (respawning) does not count
	local root = player and player.Character and player.Character:FindFirstChild("HumanoidRootPart")
	local own = World and World.ownPlot()
	if root and own and World.plotDistance(own, root.Position) > T.NEAR then
		return "away"
	end
	return nil
end

local function despawn(rec: any, why: string)
	if active[rec.source] ~= rec then
		return
	end
	active[rec.source] = nil
	count -= 1
	for _, c in rec.conns do
		c:Disconnect()
	end
	stats.conns -= #rec.conns
	rec.model:Destroy()
	stats.despawned += 1
	stats.why[why] = (stats.why[why] or 0) + 1
	if count == 0 and hb then
		hb:Disconnect()
		hb = nil
	end
end

local function despawnAll(why: string)
	for _, rec in active do
		despawn(rec, why)
	end
end

-- front face of the home's CollisionBox along its pivot's +Z (the art front after PlotService.facePorch), scaled
local function doorDepth(m: Model): number
	local cb = m:FindFirstChild("CollisionBox")
	if cb and cb:IsA("BasePart") then
		local z = m:GetPivot():PointToObjectSpace(cb.Position).Z + cb.Size.Z / 2
		return math.clamp(z - T.IN_DOOR, 1, Grid.CELL_STUDS / 2)
	end
	return Grid.CELL_STUDS * 0.4 -- not streamed in yet: about the front face of a fitted model
end

local function routeFor(source: Model, plot: Model): ({ Vector3 }?, string?)
	local cx, cz, rot = World.modelPose(source)
	if not (cx and cz and rot) then
		return nil, "no_pose"
	end
	local occupied = {}
	for _, fname in { "Items", "Decor" } do
		local f = plot:FindFirstChild(fname)
		for _, m in (f and f:GetChildren()) or {} do
			if m ~= source and m:IsA("Model") then
				local ox, oz, orot = World.modelPose(m)
				if ox and oz then
					local w, d = Footprint.size(m:GetAttribute("BuildingId") or m:GetAttribute("DecorId"), if fname == "Decor" then "decor" else "building")
					table.insert(occupied, { cx = ox, cz = oz, rot = orot or 0, w = w, d = d })
				end
			end
		end
	end
	local info = { cell = Grid.CELL_STUDS, half = Grid.HALF, walkZ = Residents.walkZ(), doorDepth = doorDepth(source), gap = Grid.CRADLE_GAP }
	return Residents.route(info, { cx = cx, cz = cz, rot = rot }, occupied)
end

local function buildFigure(): (Model, { BasePart })
	local m = Instance.new("Model")
	m.Name = "Resident"
	local parts = {}
	for _, spec in FIGURE do
		local p = Instance.new("Part")
		p.Name = spec[1]
		p.Shape = spec[2]
		p.Size = spec[3]
		p.CFrame = CFrame.new(spec[4])
		p.Color = PALETTE[spec[5]]
		p.Material = Enum.Material.SmoothPlastic
		p.Anchored = true
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = false
		p.Transparency = 1
		p.Parent = m
		table.insert(parts, p)
	end
	m.WorldPivot = CFrame.new() -- the feet
	return m, parts
end

-- distance along the out path -> position, leg direction
local function sample(rec: any, d: number): (Vector3, Vector3)
	local pts, cum = rec.pts, rec.cum
	for i = 2, #pts do
		if d <= cum[i] or i == #pts then
			local seg = cum[i] - cum[i - 1]
			local u = if seg > 0 then math.clamp((d - cum[i - 1]) / seg, 0, 1) else 1
			return pts[i - 1]:Lerp(pts[i], u), pts[i] - pts[i - 1]
		end
	end
	return pts[1], rec.street
end

-- one frame of one resident; false when the walk is over
local function step(rec: any, now: number): boolean
	local t = rec.hold or now - rec.t0 -- hold: Studio debug freeze for captures
	local walk = rec.len / rec.speed
	local total = 2 * walk + T.PAUSE
	if t >= total then
		return false
	end
	local phase = if t < walk then "out" elseif t < walk + T.PAUSE then "pause" else "back"
	if phase ~= rec.phase then
		rec.phase = phase
		-- something may have been moved onto the route meanwhile (another player's plot): re-check at each turn
		if not routeFor(rec.source, rec.plot) then
			return false
		end
	end
	local d = if phase == "out" then t * rec.speed elseif phase == "pause" then rec.len else rec.len - (t - walk - T.PAUSE) * rec.speed
	local pos, leg = sample(rec, d)
	local look = if phase == "pause" then rec.street elseif phase == "back" then -leg else leg
	look = Vector3.new(look.X, 0, look.Z)
	if look.Magnitude < 1e-3 then
		look = rec.street
	end
	local bob = if phase == "pause" then 0 else T.BOB * math.abs(math.sin(t * math.pi * T.STEP_HZ))
	pos += Vector3.new(0, bob, 0)
	rec.model:PivotTo(CFrame.lookAt(pos, pos + look.Unit))
	local alpha = math.clamp(math.min(t, total - t) / T.FADE, 0, 1)
	if alpha ~= rec.alpha then
		rec.alpha = alpha
		for _, p in rec.parts do
			p.Transparency = 1 - alpha
		end
	end
	return true
end

local function tick()
	local why = blocked()
	if why then
		despawnAll(why)
		return
	end
	local cam = Workspace.CurrentCamera
	local now = os.clock()
	for _, rec in active do
		if not rec.model.Parent then
			despawn(rec, "figure_gone")
		elseif cam and (cam.CFrame.Position - rec.model:GetPivot().Position).Magnitude > T.KEEP then
			despawn(rec, "far")
		elseif not step(rec, now) then
			despawn(rec, "done")
		end
	end
end

local function spawnAt(source: Model, plot: Model): (any?, string?)
	if active[source] then
		return nil, "has_resident"
	end
	if count >= T.MAX_ACTIVE then
		return nil, "cap"
	end
	local why = blocked()
	if why then
		return nil, why
	end
	local route, reason = routeFor(source, plot)
	if not route then
		return nil, reason
	end
	local origin = World.plotOrigin(plot)
	local pts, cum = {}, { 0 }
	for i, p in route do
		pts[i] = origin:PointToWorldSpace(p)
		if i > 1 then
			cum[i] = cum[i - 1] + (pts[i] - pts[i - 1]).Magnitude
		end
	end
	local len = cum[#cum]
	local model, parts = buildFigure()
	local rec = {
		source = source, plot = plot, model = model, parts = parts, pts = pts, cum = cum, len = len,
		speed = math.clamp(2 * len / T.WALK, T.SPEED[1], T.SPEED[2]), street = origin:VectorToWorldSpace(Vector3.zAxis),
		t0 = os.clock(), phase = "out", alpha = -1, conns = {},
	}
	active[source] = rec
	count += 1
	stats.spawned += 1
	local function bye(w: string)
		return function()
			despawn(rec, w)
		end
	end
	local items, decor = plot:FindFirstChild("Items"), plot:FindFirstChild("Decor")
	table.insert(rec.conns, source.AncestryChanged:Connect(function()
		if not (items and source:IsDescendantOf(items)) then
			despawn(rec, "source_gone") -- Store, re-render, stream-out, plot released
		end
	end))
	table.insert(rec.conns, source.Destroying:Connect(bye("source_gone")))
	for _, attr in { "PoseCx", "PoseCz", "PoseRot" } do
		table.insert(rec.conns, source:GetAttributeChangedSignal(attr):Connect(bye("moved")))
	end
	table.insert(rec.conns, plot:GetAttributeChangedSignal("OwnerUserId"):Connect(bye("owner_changed")))
	for _, f in { items, decor } do
		if f then
			table.insert(rec.conns, f.ChildAdded:Connect(bye("plot_changed"))) -- a new item may stand on the route
		end
	end
	stats.conns += #rec.conns
	step(rec, rec.t0)
	model.Parent = folder
	if not hb then
		hb = RunService.Heartbeat:Connect(tick)
	end
	return rec, nil
end

-- homes of HOME_ID on the OWN plot (lead ruling R-W3) within RANGE of the camera, nearest first
local function candidates(): { any }
	local list = {}
	local plot = World.ownPlot()
	local cam = Workspace.CurrentCamera
	local items = plot and plot:FindFirstChild("Items")
	if not (items and cam) then
		return list
	end
	for _, m in items:GetChildren() do
		if m:IsA("Model") and m:GetAttribute("BuildingId") == T.HOME_ID and not active[m] then
			local d = (m:GetPivot().Position - cam.CFrame.Position).Magnitude
			if d <= T.RANGE then
				table.insert(list, { m, plot, d })
			end
		end
	end
	table.sort(list, function(a, b)
		return a[3] < b[3]
	end)
	return list
end

-- one spawn try: the timer picks a random eligible home, the debug command the nearest
local function spawnNear(nearest: boolean): (any?, string)
	local list = candidates()
	if #list == 0 then
		stats.lastSkip = "no_home_in_range"
		return nil, stats.lastSkip
	end
	if not nearest then
		local j = rng:NextInteger(1, #list)
		list[1], list[j] = list[j], list[1]
	end
	local why = ""
	for _, c in list do
		local rec, w = spawnAt(c[1], c[2])
		if rec then
			return rec, "spawned"
		end
		why = w or why
		if w == "cap" or w == "reduced_motion" or w == "build_view" or w == "away" then
			break
		end
	end
	stats.lastSkip = why
	return nil, why
end

function Residents.start()
	if folder then
		return
	end
	local Client = script.Parent
	World = require(Client:WaitForChild("World"))
	Placement = require(Client:WaitForChild("Placement"))
	UI = require(Client:WaitForChild("UI"))
	folder = Instance.new("Folder")
	folder.Name = "HAC_Residents"
	folder.Parent = Workspace
	Placement.changed:Connect(function()
		local why = blocked()
		if why then
			despawnAll(why) -- at once, not on the next frame
		end
	end)
	UI.Motion.changed:Connect(function(reduced)
		if reduced then
			despawnAll("reduced_motion")
		end
	end)
	player.CharacterAdded:Connect(function()
		despawnAll("reset")
	end)
	task.spawn(function()
		while true do
			task.wait(rng:NextNumber(T.EVERY[1], T.EVERY[2]))
			local ok, err = pcall(spawnNear, false)
			if not ok then
				warn("[HAC] Residents: " .. tostring(err))
			end
		end
	end)
end

-- Studio-only (HAC_ClientDebug "residents"): a = "spawn" (nearest eligible home, now) | "clear" | "check" (pure
-- self-check) | seconds (hold every resident at that point of its walk) | "go" (release the hold) | nil; returns counts, the folder's instance count and every resident's phase / position / route.
function Residents.debug(cmd: any): any
	if not RunService:IsStudio() then
		return nil
	end
	if cmd == "check" then
		local ok, res = pcall(Residents.selfCheck)
		return { ok = ok, result = tostring(res) }
	end
	if not folder then
		return { started = false }
	end
	local result: any = nil
	if cmd == "spawn" then
		local _, why = spawnNear(true)
		result = why
	elseif cmd == "clear" then
		despawnAll("debug")
	elseif type(cmd) == "number" or cmd == "go" then
		-- a number: hold every resident at that many seconds into its walk (deterministic captures); "go": resume there
		for _, rec in active do
			if cmd == "go" then
				rec.t0 = os.clock() - (rec.hold or 0)
				rec.hold = nil
			else
				rec.hold = cmd
			end
		end
	end
	local list = {}
	for src, rec in active do
		local p = rec.model:GetPivot().Position
		local route = {}
		for _, q in rec.pts do
			table.insert(route, { q.X, q.Y, q.Z })
		end
		table.insert(list, {
			home = src:GetFullName(), plot = rec.plot.Name, phase = rec.phase, t = rec.hold or os.clock() - rec.t0,
			speed = rec.speed, len = rec.len, pos = { p.X, p.Y, p.Z }, route = route,
		})
	end
	return {
		result = result or false, active = count, folderInstances = if folder then #folder:GetDescendants() else -1,
		heartbeat = hb ~= nil, connections = stats.conns, blocked = blocked() or false, spawned = stats.spawned, despawned = stats.despawned,
		why = table.clone(stats.why), lastSkip = stats.lastSkip, residents = list,
	}
end

return Residents
