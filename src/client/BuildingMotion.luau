--!nonstrict
-- M14 Part 4, worker M2: placed animation, layer one (docs/m14/M2_motion_layer_one.md). CLIENT ONLY, cosmetic.
-- Every Legendary / Mythic / Celestial building on sale (MotionPlan.planFor) on ANY plot, within MotionPlan.RANGE of the
-- camera, nearest first under MotionPlan.MAX_MOVING_PARTS / MAX_LIGHT_PARTS:
--   * its stage-1 light parts breathe (Transparency a little above World's value, on a slow cosine), and the night
--     PointLight World made (HAC_WindowLight) dips with them;
--   * its stage3_resident (when shown, Stars >= 3) sways / bobs / turns about its feet; sb_lantern_estate's porch lantern
--     swings from its hook. All moved parts go through ONE Workspace:BulkMoveTo per frame.
--   * layer two (M14 wave 3, MC2): the Parts of its `Motion` model (MotionPlan.LAYER2, from 0 stars) spin / flutter /
--     slide / swing / turn about their PivotOffset, each with its own period and phase shift; a building that starts
--     moving eases in over MotionPlan.EASE_IN seconds (restore stays instant).
-- Rules (contract 5 "Motion"): no Humanoid / Motor6D / Animator, no per-building scripts, no new instances (except the
-- Studio-only debug hook). Phase from server time (os.clock + an offset re-taken from GetServerTimeNow, as RoadCue).
-- World stays the owner of every look: this module only writes Transparency of stage-1 lights (World writes them back
-- to HAC_T0 on every applyStars, which this module then modulates again), the CFrame of moved pieces (kept relative to
-- the building's Root, so a server Move / re-pivot is followed) and the Brightness of HAC_WindowLight (World only sets
-- it once at creation). Restored exactly (lights to HAC_T0, lamp to its value, pieces to Root x rest) when a building
-- leaves range or the cap, its Stars change, it is stored / re-rendered / streamed out, or "Less motion" comes on.
-- Per frame: nothing at all while no building is active (the RenderStepped connection is dropped); decisions run every
-- MotionPlan.REFRESH seconds on a task loop.

local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Plan = require(Shared:WaitForChild("MotionPlan"))
local DayNight = require(Shared:WaitForChild("DayNight"))
local Tuning = require(Shared:WaitForChild("Tuning"))
local UI = require(HAC:WaitForChild("Client"):WaitForChild("UI"))

local BuildingMotion = {}

local recs: { [Model]: any } = {} -- every eligible placed building seen
local active: { any } = {} -- recs being animated now
local restCache = setmetatable({}, { __mode = "k" }) :: { [BasePart]: CFrame } -- part -> rest in its Root's frame
local frameConn: RBXScriptConnection? = nil
local clockOff = 0
local nightBlend, nightTarget = 0, 0
local hold: number? = nil -- Studio debug: a fixed server time
local stats = { frames = 0, sum = 0, max = 0, samples = {} :: { number }, moving = 0, lights = 0, buildings = 0 }
local moveParts: { BasePart } = {}
local moveCFs: { CFrame } = {}
local frameNo = 0

local function reduced(): boolean
	return UI.Motion.reduced == true
end

local function serverTime(): number
	return hold or (os.clock() + clockOff)
end

-- the parts World treats as stage-1 lights (stage1_lights descendants; Anim parts with StarStage 1 or Emissive), Neon
-- only, in a stable order (Mesh attribute, then name) so the Void sweep is the same on every client
local function lightParts(m: Model): { BasePart }
	local out = {}
	local node = m:FindFirstChild("stage1_lights", true)
	if node then
		for _, p in (if node:IsA("BasePart") then { node } else node:GetDescendants()) do
			if p:IsA("BasePart") and p.Material == Enum.Material.Neon then
				table.insert(out, p)
			end
		end
	end
	local anim = m:FindFirstChild("Anim")
	if anim then
		for _, p in anim:GetDescendants() do
			if p:IsA("BasePart") and p.Material == Enum.Material.Neon
				and (p:GetAttribute("StarStage") == 1 or p:GetAttribute("Emissive") == true) then
				table.insert(out, p)
			end
		end
	end
	table.sort(out, function(a, b)
		local ka, kb = tostring(a:GetAttribute("Mesh") or a.Name), tostring(b:GetAttribute("Mesh") or b.Name)
		return ka < kb
	end)
	return out
end

local function firstPart(node: Instance?): BasePart?
	if not node then
		return nil
	end
	if node:IsA("BasePart") then
		return node
	end
	for _, d in node:GetDescendants() do
		if d:IsA("BasePart") then
			return d
		end
	end
	return nil
end

-- the movers this building shows now (a stage piece only at its star stage)
local function movers(rec): { any }
	local m, out = rec.model, {}
	local stars = m:GetAttribute("Stars") or 0
	for _, pc in rec.plan.pieces do
		if stars >= pc.stage then
			local part, pivot
			if pc.node then
				part = firstPart(m:FindFirstChild(pc.node, true))
				local sm = part and part:FindFirstChildOfClass("SpecialMesh")
				if part and sm then -- art space -> the part's own space (Grid.fitModel may have scaled the mesh)
					pivot = pc.pivot * sm.Scale + sm.Offset
				end
			elseif pc.anim then
				local anim = m:FindFirstChild("Anim")
				part = anim and anim:FindFirstChild(pc.anim, true)
				pivot = part and part:IsA("BasePart") and part.PivotOffset.Position
			elseif pc.motion then -- layer two (MC2): a Part of the `Motion` model; not imported yet = skipped
				local f = m:FindFirstChild("Motion")
				part = f and f:FindFirstChild(pc.motion)
				pivot = part and part:IsA("BasePart") and part.PivotOffset.Position
				-- a piece that rides a placement-moment track keeps the track's pivot in PivotOffset (ImportAddOnsM14) and
				-- its own in MotionPivot (art space -> the part's space through its SpecialMesh, as a stage node's pivot)
				local mp = part and part:GetAttribute("MotionPivot")
				local sm = typeof(mp) == "Vector3" and part:FindFirstChildOfClass("SpecialMesh")
				if sm then
					pivot = mp * sm.Scale + sm.Offset
				end
			end
			if part and part:IsA("BasePart") and pivot then
				table.insert(out, { part = part, pivot = pivot, motions = pc.motions, period = pc.period, axis = pc.axis,
					phase = pc.phase, radius = pc.radius })
			end
		end
	end
	return out
end

local function restore(rec)
	if not rec.on then
		return
	end
	rec.on = false
	local root = rec.root
	local parts, cfs = {}, {}
	for _, mv in rec.movers do
		local rest = restCache[mv.part]
		if rest and mv.part.Parent and root.Parent then
			table.insert(parts, mv.part)
			table.insert(cfs, root.CFrame * rest)
		end
	end
	if #parts > 0 then
		pcall(function()
			Workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
		end)
	end
	for _, l in rec.lights do
		if l.part.Parent then
			local t0 = l.part:GetAttribute("HAC_T0")
			l.part.Transparency = if type(t0) == "number" then t0 else l.t0
		end
	end
	if rec.lamp and rec.lamp.light.Parent then
		rec.lamp.light.Brightness = rec.lamp.b0
	end
	rec.movers, rec.lights, rec.lamp = {}, {}, nil
end

local function activate(rec)
	rec.on = true
	rec.since = os.clock() -- the ease-in (MotionPlan.easeIn) counts from here
	rec.movers = movers(rec)
	local t = serverTime()
	for _, mv in rec.movers do
		if not restCache[mv.part] then
			restCache[mv.part] = rec.root.CFrame:ToObjectSpace(mv.part.CFrame)
		end
		mv.pre = restCache[mv.part] * CFrame.new(mv.pivot)
		mv.post = CFrame.new(-mv.pivot)
		-- the piece's phase at the start: a spin eases in by angle from here (MotionPlan.easedOffset; RV3 F2)
		mv.phase0 = if mv.period then Plan.phase(t, mv.period, (rec.seed + (mv.phase or 0)) % 1)
			else Plan.phase(t, rec.plan.period, rec.seed)
	end
	rec.lights = {}
	for _, p in lightParts(rec.model) do
		local t0 = p:GetAttribute("HAC_T0")
		table.insert(rec.lights, { part = p, t0 = if type(t0) == "number" then t0 else p.Transparency })
	end
end

-- the night PointLight appears at the first night World sees this building: picked up at a refresh
local function lampOf(rec)
	if rec.lamp and rec.lamp.light.Parent then
		return
	end
	local box = rec.model:FindFirstChild("CollisionBox")
	local l = box and box:FindFirstChild("HAC_WindowLight")
	rec.lamp = if l and l:IsA("PointLight") then { light = l, b0 = l.Brightness } else nil
end

local function step()
	local t0 = os.clock()
	local t = serverTime()
	nightBlend += math.clamp(nightTarget - nightBlend, -1 / 120, 1 / 120) -- about 2 s from day to night depth at 60 fps
	table.clear(moveParts)
	table.clear(moveCFs)
	frameNo += 1
	local every = Plan.UPDATE_EVERY
	for idx, rec in active do
		-- each building is posed every UPDATE_EVERY-th frame, the active list split evenly across frames
		if (idx + frameNo) % every ~= 0 then
			continue
		end
		local root = rec.root
		if not rec.on or not root.Parent then
			continue
		end
		local plan = rec.plan
		local ph = Plan.phase(t, plan.period, rec.seed)
		local n = #rec.lights
		local k1 = Plan.lightAmount(plan, ph, nightBlend)
		for i, l in rec.lights do
			local k = if plan.sweep and n > 1 then Plan.lightAmount(plan, Plan.lightPhase(plan, ph, i, n), nightBlend) else k1
			local v = Plan.lightTransparency(l.t0, k) -- l.t0 = World's HAC_T0, read once at activation
			l.part.Transparency = v
		end
		if rec.lamp then
			local light = rec.lamp.light
			if light.Parent then
				light.Brightness = Plan.lampBrightness(plan, rec.lamp.b0, k1, nightBlend)
			end
		end
		local rcf = root.CFrame
		local ease = Plan.easeIn(t0 - (rec.since or 0))
		local easeSpin = Plan.easeInSpin(t0 - (rec.since or 0)) -- a spin's catch-up: EASE_IN_SPIN (2.0 s)
		for _, mv in rec.movers do
			if mv.pre and mv.part.Parent then
				table.insert(moveParts, mv.part)
				-- layer two: the piece's own period and phase shift; layer one: the building's
				local mph = if mv.period then Plan.phase(t, mv.period, (rec.seed + (mv.phase or 0)) % 1) else ph
				-- the ease-in: oscillations by Lerp from rest, a spin by angle (MotionPlan.easedOffset; exact plain pose at 1)
				local off = Plan.easedOffset(mv.motions, mph, ease, mv.axis, mv.phase0, easeSpin)
				-- = Plan.pieceCFrame(rcf, rest, pivot, offset) with rest x pivot and its inverse taken once at activation
				table.insert(moveCFs, rcf * mv.pre * off * mv.post)
			end
		end
	end
	if #moveParts > 0 then
		Workspace:BulkMoveTo(moveParts, moveCFs, Enum.BulkMoveMode.FireCFrameChanged)
	end
	local dt = os.clock() - t0
	stats.frames += 1
	stats.sum += dt
	stats.max = math.max(stats.max, dt)
	if #stats.samples < 2000 then
		table.insert(stats.samples, dt)
	end
end

local function setFrame(on: boolean)
	if on and not frameConn then
		frameConn = RunService.RenderStepped:Connect(step)
	elseif not on and frameConn then
		frameConn:Disconnect()
		frameConn = nil
	end
end

local function stopAll()
	for _, rec in active do
		restore(rec)
	end
	table.clear(active)
	setFrame(false)
	stats.moving, stats.lights, stats.buildings = 0, 0, 0
end

local function unregister(m: Model)
	local rec = recs[m]
	if rec then
		restore(rec)
		recs[m] = nil
		for _, c in rec.conns do
			c:Disconnect()
		end
		local i = table.find(active, rec)
		if i then
			table.remove(active, i)
		end
	end
end

local function register(plot: Instance, m: Instance)
	if recs[m] or not m:IsA("Model") then
		return
	end
	local plan = Plan.planFor(m.Name)
	if not plan then
		return
	end
	local rec = { model = m, plan = plan, root = m.PrimaryPart or m:FindFirstChild("Root"), on = false, movers = {},
		lights = {}, conns = {}, plotName = plot.Name, plot = plot }
	rec.seed = Plan.seed(m.Name, plot.Name, m:GetAttribute("PoseCx"), m:GetAttribute("PoseCz"))
	recs[m] = rec
	local function restage()
		-- a star stage change (upgrade, store of a neighbour) or a new pose: back to rest NOW, decided again next refresh
		restore(rec)
		rec.cnt = nil
		rec.seed = Plan.seed(m.Name, plot.Name, m:GetAttribute("PoseCx"), m:GetAttribute("PoseCz"))
	end
	table.insert(rec.conns, m:GetAttributeChangedSignal("Stars"):Connect(restage))
	table.insert(rec.conns, m:GetAttributeChangedSignal("PoseCx"):Connect(restage))
	table.insert(rec.conns, m:GetAttributeChangedSignal("PoseCz"):Connect(restage))
	table.insert(rec.conns, m.DescendantAdded:Connect(function(d)
		if d:IsA("BasePart") then -- a streamed-in / late part: counted and picked up at the next refresh
			restore(rec)
			rec.cnt = nil
		end
	end))
	table.insert(rec.conns, m.AncestryChanged:Connect(function()
		if not m:IsDescendantOf(Workspace) then
			unregister(m)
		end
	end))
end

local itemsHooked: { [Instance]: boolean } = setmetatable({}, { __mode = "k" }) :: any
local function hookItems(plot: Instance, items: Instance)
	if itemsHooked[items] then
		return
	end
	itemsHooked[items] = true
	for _, m in items:GetChildren() do
		register(plot, m)
	end
	items.ChildAdded:Connect(function(m)
		register(plot, m)
	end)
	items.ChildRemoved:Connect(function(m)
		if m:IsA("Model") then
			unregister(m)
		end
	end)
end

local function scanPlots()
	local world = Workspace:FindFirstChild("HAC_World")
	local plots = world and world:FindFirstChild("Plots")
	if not plots then
		return
	end
	for _, p in plots:GetChildren() do
		local items = p:FindFirstChild("Items")
		if items then
			hookItems(p, items)
		end
	end
end

-- FarPlots (M14 P4 L3) draws distant plots as blocks; asked lazily so this module also runs without it
local farPlots: any = nil
local function refresh()
	if farPlots == nil then
		local mod = script.Parent:FindFirstChild("FarPlots")
		local ok, res = pcall(function()
			return mod and require(mod)
		end)
		farPlots = if ok and type(res) == "table" and type(res.isFar) == "function" then res else false
	end
	if reduced() then
		if #active > 0 then
			stopAll()
		end
		return
	end
	local o = Workspace:GetServerTimeNow() - os.clock()
	if math.abs(o - clockOff) > 0.05 then
		clockOff = o
	end
	nightTarget = if DayNight.isNight(Lighting.ClockTime, Tuning.DAYNIGHT) then 1 else 0
	if not frameConn then
		nightBlend = nightTarget -- nothing on screen: no ramp needed
	end
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local camPos = cam.CFrame.Position
	local cands = {}
	local reach = Plan.RANGE + Plan.HYSTERESIS
	for m, rec in recs do
		if not (rec.root and rec.root.Parent) then -- parts can replicate after the model's ChildAdded
			rec.root = m.PrimaryPart or m:FindFirstChild("Root")
			rec.cnt = nil
		end
		local root = rec.root
		if not (root and root.Parent and m.Parent) then
			continue
		end
		if farPlots and farPlots.isFar(rec.plot) then
			continue -- drawn as blocks by FarPlots (hidden for this player): nothing to animate; an active one is restored below
		end
		local d = (root.Position - camPos).Magnitude
		if d <= reach then
			if not rec.cnt then -- part counts, cached until the next star / pose change (restage clears it)
				rec.cnt = { moving = #movers(rec), lights = #lightParts(m) }
			end
			table.insert(cands, { d = d, rec = rec, moving = rec.cnt.moving, lights = rec.cnt.lights,
				range = if rec.on then reach else Plan.RANGE })
		end
	end
	local keep = {}
	for _, i in Plan.admit(cands, Plan.RANGE, Plan.MAX_MOVING_PARTS, Plan.MAX_LIGHT_PARTS) do
		keep[cands[i].rec] = true
	end
	local moving, lights = 0, 0
	for _, rec in active do
		if not keep[rec] then
			restore(rec)
		end
	end
	table.clear(active)
	for _, c in cands do
		local rec = c.rec
		if keep[rec] then
			if not rec.on then
				activate(rec)
			end
			table.insert(active, rec)
			lampOf(rec)
			moving += #rec.movers
			lights += #rec.lights
		end
	end
	stats.moving, stats.lights, stats.buildings = moving, lights, #active
	setFrame(#active > 0)
end

-- Studio-only hook (LocalPlayer.HAC_MotionDebug, like World's HAC_FxDebug): "info" | "reset" | "hold" (a = server time
-- or nil to release) | "sample" (a = building id or nil: every active building; per piece its offset from rest in studs
-- and degrees, per light its Transparency and its rest, the lamp's Brightness) | "now" (the server time this module uses)
local function debugHook()
	if not RunService:IsStudio() then
		return
	end
	local player = Players.LocalPlayer
	local old = player:FindFirstChild("HAC_MotionDebug")
	if old then
		old:Destroy()
	end
	local hook = Instance.new("BindableFunction")
	hook.Name = "HAC_MotionDebug"
	hook.OnInvoke = function(cmd: string, a: any): any
		if cmd == "info" then
			local s = table.clone(stats.samples)
			table.sort(s)
			local function q(p: number): number
				return if #s > 0 then s[math.max(1, math.ceil(#s * p))] * 1e6 else 0
			end
			local n = 0
			for _ in recs do
				n += 1
			end
			return { registered = n, buildings = stats.buildings, moving = stats.moving, lights = stats.lights,
				frames = stats.frames, meanUs = if stats.frames > 0 then stats.sum / stats.frames * 1e6 else 0,
				medianUs = q(0.5), p95Us = q(0.95), maxUs = stats.max * 1e6, connected = frameConn ~= nil,
				reduced = reduced(), night = nightTarget, nightBlend = nightBlend }
		elseif cmd == "reset" then
			stats.frames, stats.sum, stats.max, stats.samples = 0, 0, 0, {}
			return true
		elseif cmd == "hold" then
			hold = if type(a) == "number" then a else nil
			return hold
		elseif cmd == "now" then
			return serverTime()
		elseif cmd == "refresh" then
			refresh()
			return stats.buildings
		elseif cmd == "sample" then
			local out = {}
			for _, rec in active do
				if a == nil or rec.model.Name == a then
					local row = { id = rec.model.Name, plot = rec.plotName, rarity = rec.plan.rarity, stars = rec.model:GetAttribute("Stars"),
						phase = Plan.phase(serverTime(), rec.plan.period, rec.seed), pieces = {}, lights = {} }
					for _, mv in rec.movers do
						local rest = rec.root.CFrame * (restCache[mv.part] or CFrame.identity)
						local rel = rest:ToObjectSpace(mv.part.CFrame)
						local rx, ry, rz = rel:ToEulerAnglesXYZ()
						-- the piece itself, not the part origin (the origin sits at the building's centre): its pivot
						-- (feet / hook) and the resident's head 1.1 above it, or the lantern's bottom 1.8 below its hook
						-- (layer two: the piece's declared tip, radius out from the pivot across its axis)
						local tip = if mv.radius then (if mv.axis and math.abs(mv.axis.X) > 0.5 then Vector3.new(0, -mv.radius, 0)
							else Vector3.new(mv.radius, 0, 0)) else Vector3.new(0, if mv.part.Parent.Name == "Anim" then -1.8 else 1.1, 0)
						local feet, head = mv.pivot, mv.pivot + tip
						table.insert(row.pieces, { name = mv.part.Parent.Name .. "/" .. mv.part.Name,
							pivot = mv.pivot, ease = Plan.easeIn(os.clock() - (rec.since or 0)), phase0 = mv.phase0,
							axis = mv.axis, motions = mv.motions, part = mv.part, rest = rest,
							feetDelta = mv.part.CFrame:PointToWorldSpace(feet) - rest:PointToWorldSpace(feet),
							headMove = (mv.part.CFrame:PointToWorldSpace(head) - rest:PointToWorldSpace(head)).Magnitude,
							degX = math.deg(rx), degY = math.deg(ry), degZ = math.deg(rz) })
					end
					for _, l in rec.lights do
						table.insert(row.lights, { name = tostring(l.part:GetAttribute("Mesh") or l.part.Name),
							t = l.part.Transparency, t0 = l.part:GetAttribute("HAC_T0") or l.t0 })
					end
					if rec.lamp then
						row.lamp = { b = rec.lamp.light.Brightness, b0 = rec.lamp.b0 }
					end
					table.insert(out, row)
				end
			end
			return out
		end
		return nil
	end
	hook.Parent = player
end

function BuildingMotion.start()
	scanPlots()
	UI.Motion.changed:Connect(function(isReduced)
		if isReduced then
			stopAll() -- everything back to rest at once
		else
			refresh()
		end
	end)
	pcall(debugHook)
	task.spawn(function()
		while true do
			local ok, err = pcall(function()
				scanPlots() -- a plot / Items folder that streamed in or was rebuilt (6 FindFirstChild calls)
				refresh()
			end)
			if not ok then
				warn("[HAC] BuildingMotion: " .. tostring(err))
			end
			task.wait(Plan.REFRESH)
		end
	end)
end

return BuildingMotion
