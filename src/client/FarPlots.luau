--!nonstrict
-- M14 Part 4 (L3, contract 4.1 / 5c): the far-plot saving step. A plot whose nearest edge is more than 100 studs from
-- BOTH the camera and the local character is drawn as one plain block per building (the Base colour softened, a snow cap
-- while it snows; anchored, no collisions, shadows or queries); its real buildings and decorations are hidden for this
-- player only (LocalTransparencyModifier = 1) and its window lights are off. Rules (distance, margin, block size and
-- colour, work budget, triangle budget): src/shared/FarPlan.luau (pure, spec).
--   * FP1, the full-detail triangle budget: the closer plots are candidates; FarPlan.plan orders them (the plot the
--     character stands on, the own plot, a kept plot (FK1), then nearest first) and draws in full the first one always and each next one
--     only while the sum of the plots' costs (their buildings' Tris + AddOnTris attributes, kept current as buildings
--     arrive and leave) fits FarPlan.FULL_BUDGET; the others are blocks like a far plot. The own plot is a plot like
--     any other beyond the distance, EXCEPT while the Build / Plot view is open, a building is selected or a layout
--     request is out (Placement writes LocalTransparencyModifier on its buildings): then, and FarPlan.HOLD_GRACE
--     seconds longer, it is held in full, first in the order, finished in that frame.
--   * Who else writes LocalTransparencyModifier on plot buildings: HatchSequence and the tiers (a hatch needs the
--     character within 20 studs of the own cradle: the own plot is then the first candidate), Placement (held, above),
--     Signature (own: held; observers: World skips a plot drawn as blocks; a moment still playing on a building whose
--     plot turns to blocks is ended first, so its values are back before they are kept here). World writes
--     Transparency, colours, textures; these combine with the modifier, so World and FarPlots never fight.
--     Window lights: World's applyStars asks World.farCheck(m) (set here), so a light stays off on a far plot.
--   * A switch is work spread over frames under FarPlan.BUDGET_MS (to far: blocks made, faded in, then the parts hidden
--     model by model; to near: the kept values written back in chunks, then lights, then the blocks fade out). A plot that
--     must turn near within FarPlan.URGENT studs (a teleport: "My Plot", a visit) is finished in the same frame, before
--     it renders. A building or decoration arriving on a far plot is hidden at once (DescendantAdded); its block is made
--     before the next render. Every value the module overwrites is kept and written back exactly when the plot is near.
--   * Blocks: one body + one cap Part per building, made the first time its plot is far, then reused (moved when the
--     building moves); destroyed when the building leaves. Shown / hidden with LocalTransparencyModifier (never
--     re-parented: parenting costs ~15x more per part).
--   * Shadows (contract 5c "separately"): the parts of every building's star-stage pieces stop casting shadows the
--     moment they are seen (any plot, any distance; client only).
--   * Per frame: one camera / character comparison while nothing changes; decisions only after FarPlan.MOVE_STEP studs.
--   * M15 PB FK1, the fade (FarPlan.fadePhase): a switch fades the BLOCKS, never a building. To far: missing blocks are
--     made (invisible), the blocks fade in over FarPlan.FADE s in front of the still shown buildings, then the buildings
--     are hidden model by model (spread). To near: the buildings get their values back (spread; urgent = at once)
--     inside the still opaque blocks, then the blocks fade out. Fix round 1 (RB1 B1): a calm turn to near first waits,
--     blocks opaque, until every plot turning far has hidden its buildings (FarPlan.showWaits), so a swap never draws
--     both full sets; the plot stood on, the own plot and hurried / urgent switches never wait. A switch back mid-fade turns the fade around from where
--     it is. A teleport, the Studio Off / AllFar controls and the held own plot skip the fade (snap). Kept under "Less
--     motion" (lead's ruling: opacity is not motion). The fade writes the two block parts of every building per frame.
--   * M15 PB FK1, the order rule (FarPlan.kept): a plot in full, in front of the camera and within FarPlan.KEEP_NEAR keeps
--     its place against every challenger but the plot stood on and the own plot.
--   * Who owns a building's LocalTransparencyModifier (M15 PB FK1, for SeeThrough and any later writer): FarPlots owns it
--     while FarPlots.ownsPlot(plot) is true (the plot's buildings are being hidden, are hidden, or are being given
--     back); then nobody else writes it. Before FarPlots hides a model it calls SeeThrough.release(m) (if that module
--     exists and exports it), so a fade-through-wall is ended and its values are back before they are kept here.
--     FarPlots.drawState(plot) says "full" | "toBlocks" | "blocks" | "toFull".
-- Public, read-only: FarPlots.isFar(plot) (for BuildingMotion and others). Studio only: attributes on the
-- Workspace.HAC_FarPlots folder: Off (true = every plot full, shadows back, for "today" comparisons), ShadowsOn (true =
-- the shadow change undone), StatsCmd ("reset" | "read" -> attribute Stats, a JSON string), FP1: Budget (a number =
-- the triangle budget for this session, nil = FarPlan.FULL_BUDGET), AllFar (true = every plot as blocks: the world
-- alone), StandFirst (false = the own plot before the plot stood on), NoShowWait (true = the fix-round-1 B1 wait is
-- off, for before / after measurements). No saved data.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local HttpService = game:GetService("HttpService")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local FarPlan = require(HAC:WaitForChild("Shared"):WaitForChild("FarPlan"))
local World = require(script.Parent:WaitForChild("World"))

local player = Players.LocalPlayer
local FarPlots = {}

type Rec = {
	plot: Model,
	far: boolean, -- the decision (target)
	why: string, -- FP1: "first" | "fits" | "budget" | "far" | "off" | "allfar" (the last decision's reason)
	d: number, -- FP1: the distance of the last decision
	cost: number, -- FP1: triangles of its buildings (sum of costs)
	costs: { [Instance]: number }, -- FP1: building -> its triangles (Tris + AddOnTris; -1 = not known)
	unknown: number, -- FP1: buildings whose triangle count is not known (counted as 0, never guessed)
	urgent: boolean,
	blocks: Model,
	caps: Model,
	bmap: { [Model]: any }, -- building -> {body, cap, cf, size, conn}
	hidden: { [BasePart]: number }, -- part -> its LocalTransparencyModifier before hiding
	lights: { [Instance]: boolean }, -- light -> Enabled before hiding
	dirty: { [Model]: boolean }, -- buildings whose block must be made / moved
	scan: any?, -- {list, i}: first shadow pass over the plot's models
	conns: { RBXScriptConnection },
	-- M15 PB FK1, the fade (FarPlan.fadePhase)
	o: number, -- block opacity 0..1 (the blocks' modifier is 1 - o)
	hiding: boolean, -- its buildings are hidden or being hidden (the hide walk started); new parts are hidden at once
	hideDone: boolean, -- the hide walk since the last far decision finished
	walk: any?, -- {list, i}: the hide walk
	calm: boolean, -- this near switch came from a budget swap while walking (spread, not urgent)
	snap: boolean, -- this switch skips the fade (teleport, Studio controls, the held own plot)
	front: boolean, -- in front of the camera at the last decision
	fadedFrame: number, -- the frame of its last fade step
	stripe: number, -- which share of the blocks a strided fade frame repaints
	priority: boolean, -- fix round 1: stood on or the own plot at the last decision (its show never waits)
	heldUntil: number?, -- M15 PB FX5 second pass: os.clock() until which a budget hand-over to this plot is held
}

local recs: { [Model]: Rec } = {}
local root: Folder
local started = false
local studio = RunService:IsStudio()
local off = false -- Studio "Off"
local festive = false
local lastCam: Vector3? = nil
local lastChar: Vector3? = nil
local force = true
local shadowed: { [BasePart]: boolean } = {} -- parts whose CastShadow this module turned off
local shadowsOn = false -- Studio "ShadowsOn": the change undone
local budgetOverride: number? = nil -- Studio "Budget"
local allFar = false -- Studio "AllFar"
local noShowWait = false -- Studio "NoShowWait" (fix round 1: true = a turn to near does not wait, as before; QA only)
local usedTris = 0 -- FP1: the cost sum of the plots drawn in full (last decision)
local ownBeyond = false -- FP1: the own plot was beyond FAR at the last decision (only then the hold is looked at)
local holding = false -- FP1: the own plot is held in full (Build view, selection, layout request, + HOLD_GRACE)
local holdUntil = 0
local optionalMods: { [string]: any } = {}

-- stats (Studio QA: script time of this module per frame)
local ST = {
	n = 0, times = {}, busy = {}, switches = 0, worstSwitchFrame = 0, blocksMade = 0, writes = 0, urgent = 0,
	fadeFrames = 0, fadeWrites = 0, fadeWritesMax = 0, -- M15 PB FK1: frames in which some plot faded, block writes
	fadeUsMax = 0, fadeUsSum = 0, -- M15 PB FK1: script time of the fade writes in one frame
	showWaits = 0, -- fix round 1 (B1): plot-frames a calm turn to near waited for a plot turning far
}
local RING = 6000
local fadeWritesFrame = 0
local fadeUsFrame = 0

local function plotOf(m: Instance): Model?
	local folder = m.Parent
	local plot = folder and folder.Parent
	return if plot and recs[plot :: Model] then plot :: Model else nil
end

-- read-only for other modules: is this plot drawn as blocks (or switching to them)?
function FarPlots.isFar(plot: Instance?): boolean
	local r = plot and recs[plot :: Model]
	return r ~= nil and r.far
end

-- something FarPlots kept (a part's modifier or a light's Enabled) is still to be given back. One test for phaseOf,
-- ownsPlot and drawState (fix round 1, RB1 S3)
local function anyKept(r: Rec): boolean
	return next(r.hidden) ~= nil or next(r.lights) ~= nil
end

-- M15 PB FK1 (for SeeThrough and any other writer of LocalTransparencyModifier on plot buildings): true while FarPlots
-- owns the modifier of this plot's building parts (they are being hidden, are hidden, or are being given back: also
-- in the "show" part of "toFull"). While it is true, nobody else may write it; when it turns false every value is back
-- as it was kept. (FarPlan.owns)
function FarPlots.ownsPlot(plot: Instance?): boolean
	local r = plot and recs[plot :: Model]
	return r ~= nil and FarPlan.owns(r.hiding, anyKept(r))
end

-- World's farCheck (window lights, observer signature moments): true while FarPlots owns the plot's modifiers.
-- Fix round 1 (RB1 S1): this was r.hiding, false during the "show" of a calm turn to near while kept values are still
-- being given back; an observer moment starting then kept FarPlots' 1 and wrote it back after FarPlots had shown the
-- part (a building invisible for good). While the blocks only fade in, the buildings still show and this is false.
function FarPlots.isFarModel(m: Instance): boolean
	local plot = plotOf(m)
	return plot ~= nil and FarPlots.ownsPlot(plot)
end

-- M15 PB FK1: how the plot is drawn: "full", "toBlocks" (blocks fading in or buildings being hidden), "blocks",
-- "toFull" (buildings being given back or blocks fading out). An unknown plot is "full". (FarPlan.drawState)
function FarPlots.drawState(plot: Instance?): string
	local r = plot and recs[plot :: Model]
	if not r then
		return "full"
	end
	return FarPlan.drawState(r.far, r.o, anyKept(r), r.hideDone, next(r.dirty) == nil)
end

local function isOwn(plot: Model): boolean
	return plot:GetAttribute("OwnerUserId") == player.UserId
end

-- a sibling client module, asked for lazily (Placement and Signature also run without this module, and it without them)
local function optional(name: string): any
	local m = optionalMods[name]
	if m == nil then
		m = false
		local mod = script.Parent:FindFirstChild(name)
		if mod and mod:IsA("ModuleScript") then
			local ok, res = pcall(require, mod)
			if ok and type(res) == "table" then
				m = res
			end
		end
		optionalMods[name] = m
	end
	return m
end

-- FP1: the own plot must stay drawn in full while Placement works on it from anywhere (the Build / Plot view sets
-- World.quiet; a selected building; a layout request still out): Placement writes plain 0 / 1 modifiers on its buildings
local function holdWanted(): boolean
	if World.quiet == true then
		return true
	end
	local P = optional("Placement")
	if not P then
		return false
	end
	if P.active ~= nil or P.plotView == true or P.session == true or P.selected ~= nil then -- M15 W3: session = the player is building (third person)
		return true
	end
	if type(P.layoutPending) == "function" then
		local ok, v = pcall(P.layoutPending)
		return ok and v == true
	end
	return false
end

-- FP1: the triangle cost of a plot ------------------------------------------------------------------------------------
-- a building's triangles: the import recipes' Tris (+ AddOnTris, M14 wave 3) attributes, which every clone carries;
-- else its template's (by BuildingId); else unknown (0, counted in the stats: never guessed)
local function costOf(m: Instance): (number, boolean)
	local tris, add = m:GetAttribute("Tris"), m:GetAttribute("AddOnTris")
	if type(tris) ~= "number" then
		local id = m:GetAttribute("BuildingId")
		local assets = HAC:FindFirstChild("Assets")
		local folder = assets and assets:FindFirstChild("Buildings")
		local t = if folder and type(id) == "string" then folder:FindFirstChild(id) else nil
		if t then
			tris, add = t:GetAttribute("Tris"), t:GetAttribute("AddOnTris")
		end
	end
	if type(tris) ~= "number" then
		return 0, false
	end
	return tris + (if type(add) == "number" then add else 0), true
end

local function addCost(r: Rec, m: Instance)
	if r.costs[m] ~= nil or not m:IsA("Model") then
		return
	end
	local c, known = costOf(m)
	r.costs[m] = if known then c else -1
	if known then
		r.cost += c
		if c ~= 0 then
			force = true -- the budget is decided again
		end
	else
		r.unknown += 1
	end
end

local function removeCost(r: Rec, m: Instance)
	local c = r.costs[m]
	if c == nil then
		return
	end
	r.costs[m] = nil
	if c < 0 then
		r.unknown -= 1
	else
		r.cost -= c
		if c ~= 0 then
			force = true
		end
	end
end

-- shadows: stage-piece parts stop casting --------------------------------------------------------------------------
local function inStageNode(p: Instance, stop: Instance): boolean
	local a: Instance? = p
	while a and a ~= stop do
		if FarPlan.STAGE_NODES[a.Name] then
			return true
		end
		a = a.Parent
	end
	return false
end

local function shadowPart(p: BasePart, folder: Instance)
	if folder.Name == "Items" and p.CastShadow and not shadowsOn and inStageNode(p, folder) then
		p.CastShadow = false
		if studio then -- only the Studio "ShadowsOn" control reads this list (a live client would only grow it)
			shadowed[p] = true
		end
	end
end

-- hide / show one model -------------------------------------------------------------------------------------------
local function hidePart(r: Rec, p: BasePart)
	if FarPlan.SKIP_PARTS[p.Name] or r.hidden[p] ~= nil then
		return
	end
	r.hidden[p] = p.LocalTransparencyModifier
	p.LocalTransparencyModifier = 1
	ST.writes += 1
end

local function hideLight(r: Rec, l: Light)
	if r.lights[l] == nil then
		r.lights[l] = l.Enabled
	end
	if l.Enabled then
		l.Enabled = false
		ST.writes += 1
	end
end

local function hideModel(r: Rec, m: Instance)
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			hidePart(r, d)
		elseif d:IsA("Light") then
			hideLight(r, d)
		end
	end
end

local function showPart(r: Rec, p: BasePart)
	local v = r.hidden[p]
	if v ~= nil then
		r.hidden[p] = nil
		if p.LocalTransparencyModifier ~= v then
			p.LocalTransparencyModifier = v
			ST.writes += 1
		end
	end
end

local function showLight(r: Rec, l: Light)
	local v = r.lights[l]
	if v ~= nil then
		r.lights[l] = nil
		-- World's own window light follows the clock (it may have flipped while the plot was far); others: as they were
		local want = if l.Name == "HAC_WindowLight" and type(World.isNight) == "function" then World.isNight() else v
		if l.Enabled ~= want then
			l.Enabled = want
			ST.writes += 1
		end
	end
end

local function showModel(r: Rec, m: Instance)
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			showPart(r, d)
		elseif d:IsA("Light") then
			showLight(r, d)
		end
	end
end

-- blocks ----------------------------------------------------------------------------------------------------------
-- -> the colour, and whether it is final (taken from the Base mesh itself). M14 wave 3 (MC2): never from an appended
-- add-on (M14_Mark): replicated clones neither keep the template's child order nor stream the Base mesh in first (PLAY:
-- marked buildings on a filled plot got gold blocks), so a block coloured before its Base mesh arrived is recoloured
local function baseColor(m: Model, box: BasePart): (Color3, boolean)
	local base = m:FindFirstChild("Base")
	if base then
		local mesh = base:FindFirstChild("Mesh")
		if base:IsA("BasePart") then
			return base.Color, true
		elseif mesh and mesh:IsA("BasePart") then
			return mesh.Color, true
		end
		local p = base:FindFirstChildWhichIsA("BasePart", true)
		if p then
			return p.Color, p:GetAttribute("AddOn") == nil
		end
	end
	return box.Color, false
end

local function newPart(name: string, color: Color3): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
	p.Material = Enum.Material.SmoothPlastic
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.Color = color
	p.LocalTransparencyModifier = 1 -- drawn by paint (FK1: at the plot's block opacity)
	return p
end

-- draw one building's block at the plot's opacity (M15 PB FK1: r.o, 0..1). Blocks stay parented;
-- LocalTransparencyModifier hides them (measured in Play: 320 parent writes 1.5-2 ms, 320 modifier writes 0.1 ms; a
-- hidden part draws nothing). The cap follows the body while it snows, else it stays hidden.
local function paint(r: Rec, e: any)
	if not e.live then
		return
	end
	local bv = 1 - r.o
	local cv = if festive then bv else 1
	if e.body.LocalTransparencyModifier ~= bv then
		e.body.LocalTransparencyModifier = bv
		fadeWritesFrame += 1
	end
	if e.cap.LocalTransparencyModifier ~= cv then
		e.cap.LocalTransparencyModifier = cv
		fadeWritesFrame += 1
	end
end

-- every block of the plot; stride > 1 (a big plot mid-fade, FarPlan.fadeStride): every stride-th block, in turn
local function paintAll(r: Rec, stride: number?)
	local k = stride or 1
	if k <= 1 then
		for _, e in r.bmap do
			paint(r, e)
		end
		return
	end
	r.stripe = (r.stripe + 1) % k
	local i = 0
	for _, e in r.bmap do
		if i % k == r.stripe then
			paint(r, e)
		end
		i += 1
	end
end

local function dropBlock(r: Rec, m: Model)
	local e = r.bmap[m]
	if e then
		r.bmap[m] = nil
		e.conn:Disconnect()
		e.body:Destroy()
		e.cap:Destroy()
	end
	r.dirty[m] = nil
end

-- make or move the block of building m (only when its box changed)
local function ensureBlock(r: Rec, m: Model)
	r.dirty[m] = nil
	if m.Parent == nil then
		return
	end
	local box = m:FindFirstChild("CollisionBox") or m:FindFirstChild("Root")
	if not (box and box:IsA("BasePart")) then
		return -- parts not streamed in yet: DescendantAdded marks it dirty again
	end
	local e = r.bmap[m]
	local cf, size = box.CFrame, box.Size
	if e and e.cf == cf and e.size == size and e.colorFinal then
		return
	end
	local body, cap, capY = FarPlan.block(size)
	local col, final = baseColor(m, box)
	if e and not e.colorFinal then
		e.body.Color = FarPlan.blockColor(col) -- MC2: the Base mesh arrived after the block was made
	end
	if not e then
		e = {
			body = newPart("Block", FarPlan.blockColor(col)),
			cap = newPart("Cap", FarPlan.SNOW),
		}
		e.body.Name = m.Name
		e.conn = m.AttributeChanged:Connect(function(name)
			if name == "PoseCx" or name == "PoseCz" or name == "PoseRot" or name == "Key" then
				r.dirty[m] = true -- a Move: the block follows before the next render
			end
		end)
		r.bmap[m] = e
		ST.blocksMade += 1
	end
	e.cf, e.size, e.colorFinal = cf, size, final
	e.body.Size = body
	e.body.CFrame = cf
	e.cap.Size = cap
	e.cap.CFrame = cf * CFrame.new(0, capY, 0)
	if not e.live then
		e.body.Parent = r.blocks -- parented once, after its size and place are set
		e.cap.Parent = r.caps
		e.live = true
		paint(r, e) -- at the plot's current opacity (a building that arrived mid-fade joins the fade)
	end
end

-- jobs ------------------------------------------------------------------------------------------------------------
local function models(plot: Model): { Instance }
	local list = {}
	for _, f in { "Items", "Decor" } do
		local folder = plot:FindFirstChild(f)
		if folder then
			for _, m in folder:GetChildren() do
				table.insert(list, m)
			end
		end
	end
	return list
end

-- M15 PB FK1: a switch starts (the decision changed). To far: every building's block is (re)checked first ("prep"),
-- and the hide walk starts over. To near: the buildings are no longer hidden as they arrive.
local function startSwitch(r: Rec, far: boolean)
	ST.switches += 1
	if far then
		r.hideDone, r.walk = false, nil
		local items = r.plot:FindFirstChild("Items")
		if items then
			for _, m in items:GetChildren() do
				if m:IsA("Model") then
					r.dirty[m] = true
				end
			end
		end
	else
		r.hiding = false
	end
end

-- the plot's phase now (FarPlan.fadePhase); a kept light counts as hidden
local function phaseOf(r: Rec): string
	return FarPlan.fadePhase(r.far, r.o, anyKept(r), r.hideDone, next(r.dirty) == nil)
end

-- fix round 1 (RB1 B1): another plot is turning far and still draws its buildings (its hide walk is not done)
local function otherFarDrawn(except: Rec): boolean
	for _, o in recs do
		if o ~= except and o.far and not o.hideDone and o.plot.Parent ~= nil then
			return true
		end
	end
	return false
end

-- hide one model of the walk: a signature moment and a see-through fade on it are ended first, so the values kept are
-- the building's own.
-- THE ORDER IS LOAD-BEARING (RB1, pair review): Signature.skip first gives back whatever Signature saved, which can be a
-- value SeeThrough wrote (a SeeThrough "debt"); SeeThrough.release then writes back its own kept values AND pays those
-- debts; only then does hideModel keep each part's value. Swapped, FarPlots could keep SeeThrough's faded value as the
-- building's own and give it back later (a building left see-through).
local function hideOne(r: Rec, m: Instance)
	if m.Parent == nil then
		return
	end
	-- FP1: a signature moment still playing on this building holds its parts at 1 and would write its own kept
	-- values back later (a real building among blocks, then invisible): end it now, so the values kept are the real ones
	local S = optional("Signature")
	if S and type(S.isPlaying) == "function" and S.isPlaying(m) then
		pcall(S.skip, m)
	end
	-- M15 PB FK1: the same for SeeThrough (FK5), the module that fades the building the camera is in
	local T = optional("SeeThrough")
	if T and type(T.release) == "function" then
		pcall(T.release, m)
	end
	hideModel(r, m)
end

-- one frame of a plot's switch (FarPlan.fadePhase). Spread work (prep, hide, show) stops at the frame's script budget
-- (deadline) unless the switch is urgent; the fade steps always run (two modifier writes per building). Returns true
-- while the switch is not settled.
-- show: NEAR_CHUNK hidden parts get their value back per step (measured: ~0.1 ms per 1,300 writes), then the lights.
local NEAR_CHUNK = 64
local frameNo = 0 -- counts step() calls (one fade step per plot per frame)
local function fadeStep(r: Rec, dt: number, hurry: boolean)
	r.fadedFrame = frameNo
	r.o = if r.snap or hurry then (if r.far then 1 else 0) else FarPlan.fade(r.o, r.far, dt)
	local tf = os.clock()
	-- the last step (o at 0 or 1) repaints every block exactly at the end value (FarPlan.paintStride)
	local n = 0
	for _ in r.bmap do
		n += 1
	end
	paintAll(r, FarPlan.paintStride(r.o, n * (if festive then 2 else 1)))
	fadeUsFrame += (os.clock() - tf) * 1e6
end
local function advance(r: Rec, dt: number, t0: number, deadline: number): boolean
	local hurry = r.urgent
	local function canWork(): boolean
		return hurry or os.clock() - t0 <= deadline
	end
	for _ = 1, 8 do -- a few phases may finish in one frame (never loops: each pass ends a phase or returns)
		local ph = phaseOf(r)
		if ph == "prep" then
			for m in r.dirty do
				if not canWork() then
					return true
				end
				ensureBlock(r, m)
			end
		elseif ph == "fadeIn" or ph == "fadeOut" then
			if r.fadedFrame ~= frameNo then -- one fade step per frame (step runs the fades first: fadeStep)
				fadeStep(r, dt, hurry)
			end
			if (r.far and r.o < 1) or (not r.far and r.o > 0) then
				return true
			end
		elseif ph == "hide" then
			r.hiding = true
			if not r.walk then
				r.walk = { list = models(r.plot), i = 1 }
			end
			local w = r.walk
			while w.list[w.i] ~= nil do -- bounded: one model per pass
				if not canWork() then
					return true
				end
				local m = w.list[w.i]
				w.i += 1
				hideOne(r, m)
			end
			r.walk, r.hideDone = nil, true
		elseif ph == "show" then
			-- fix round 1 (RB1 B1, lead's ruling): a calm turn to near waits (blocks stay opaque, nothing shown) until
			-- every plot turning far has hidden its buildings, so a swap never draws both full sets
			if not noShowWait and FarPlan.showWaits(hurry or r.snap, r.priority, otherFarDrawn(r)) then
				ST.showWaits += 1
				return true
			end
			while next(r.hidden) ~= nil do -- bounded: NEAR_CHUNK parts per pass
				if not canWork() then
					return true
				end
				for _ = 1, NEAR_CHUNK do
					local p, v = next(r.hidden)
					if p == nil then
						break
					end
					r.hidden[p] = nil
					if p.LocalTransparencyModifier ~= v then
						p.LocalTransparencyModifier = v
						ST.writes += 1
					end
				end
			end
			for l in r.lights do
				showLight(r, l)
			end
		else -- "blocks" | "full": settled
			r.urgent, r.snap, r.calm = false, false, false
			return false
		end
	end
	return true
end

-- decide ----------------------------------------------------------------------------------------------------------
-- M15 PB FK1: the points of a plot the order rule's "in front of the camera" looks at: the floor's centre and its four
-- corners pushed out by FRONT_PAD studs (bought land and the porch reach past the floor)
local FRONT_PAD = 16
local function plotPoints(plot: Model): { Vector3 }
	local floor = plot:FindFirstChild("Floor")
	if not (floor and floor:IsA("BasePart")) then
		return { plot:GetPivot().Position }
	end
	local cf = floor.CFrame
	local hx, hz = floor.Size.X / 2 + FRONT_PAD, floor.Size.Z / 2 + FRONT_PAD
	return {
		cf.Position, (cf * CFrame.new(hx, 0, hz)).Position, (cf * CFrame.new(-hx, 0, hz)).Position,
		(cf * CFrame.new(hx, 0, -hz)).Position, (cf * CFrame.new(-hx, 0, -hz)).Position,
	}
end

local planList: { any } = {}
local function decide(camPos: Vector3?, camLook: Vector3?, charPos: Vector3?, jumped: boolean)
	table.clear(planList)
	ownBeyond = false
	for plot, r in recs do
		if plot.Parent ~= nil then
			local camD = if camPos then World.plotDistance(plot, camPos) else nil
			local charD = if charPos then World.plotDistance(plot, charPos) else nil
			local d = FarPlan.distance(camD, charD)
			local own = isOwn(plot)
			local stand = charD ~= nil and charD <= 0
			if own then
				ownBeyond = d > FarPlan.FAR
				if holding then
					d, stand = 0, true -- held: the Build view is open on it (first in the order, finished in this frame)
				end
			end
			r.d = d
			-- M15 PB FK1: the order rule needs "in front" only within KEEP_NEAR. M15 PB FX5: for a plot drawn as blocks
			-- too (FarPlan.seen: a blocks plot the player looks at meets a plot in full on equal terms)
			r.front = d <= FarPlan.KEEP_NEAR and FarPlan.inFront(camPos, camLook, plotPoints(plot))
			r.priority = stand or own -- fix round 1: the plot stood on and the own plot never wait to show (B1)
			table.insert(planList, {
				key = r, name = plot.Name, d = d, cost = r.cost, wasFar = r.far, own = own, stand = stand, front = r.front,
				-- M15 PB FX5 second pass: a budget hand-over is held HAND_HOLD s (FarPlan.holdUntil, RB2 SF2)
				held = not r.far and os.clock() < (r.heldUntil or 0),
				dChar = charD, -- FarPlan.seen measures "within KEEP_NEAR" from the character (FX5 second pass)
			})
		end
	end
	local farOf, whyOf, used = FarPlan.plan(planList, budgetOverride)
	usedTris = used
	for plot, r in recs do
		local far, why, calm = false, "gone", false
		local hurry, wasWhy = false, r.why
		if plot.Parent ~= nil then
			far, why = farOf[r] == true, whyOf[r] or "far"
			if off then
				far, why = false, "off"
			elseif allFar then
				far, why = true, "allfar"
			end
			-- urgent: a teleport onto / beside it (finish before this frame renders). FP1: a plot that was blocks only
			-- because of the budget turns full while the viewer walks: that switch is spread like any other ("calm"),
			-- unless the character jumped (a teleport), the Studio Off control is used or the own plot is held
			-- M15 PB FK1: allFar (Studio) hurries too, and every hurried switch skips the fade (snap)
			hurry = jumped or off or allFar or (holding and isOwn(plot))
			if not far and FarPlan.urgent(r.d) then
				if r.far then
					if r.why ~= "budget" or hurry then
						r.urgent = true
					end
				elseif phaseOf(r) ~= "full" and (not r.calm or hurry) then
					r.urgent = true
				end
			end
			calm = r.far and not far and r.why == "budget" and not hurry
			if hurry and far ~= r.far then
				r.snap = true
			end
		end
		r.why = why
		if far ~= r.far then
			r.heldUntil = FarPlan.holdUntil(os.clock(), r.far, far, wasWhy, hurry)
			r.far = far
			r.calm = calm
			startSwitch(r, far)
		end
	end
end

local function charPosition(): Vector3?
	local c = player.Character
	local hrp = c and c:FindFirstChild("HumanoidRootPart")
	return if hrp and hrp:IsA("BasePart") then hrp.Position else nil
end

local function record(us: number, busy: boolean)
	ST.n += 1
	local k = (ST.n - 1) % RING + 1
	ST.times[k] = us
	ST.busy[k] = busy
	if busy and us > ST.worstSwitchFrame then
		ST.worstSwitchFrame = us
	end
end

local order: { Rec } = {}
local function step(dt: number)
	local t0 = os.clock()
	local cam = Workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else nil
	local camLook = if cam then cam.CFrame.LookVector else nil
	local charPos = charPosition()
	if ownBeyond or holding then -- FP1: only while the own plot is beyond the distance (else there is nothing to hold)
		if holdWanted() then
			holdUntil = t0 + FarPlan.HOLD_GRACE
		end
		local h = t0 < holdUntil
		if h ~= holding then
			holding = h
			force = true
		end
	end
	if force or FarPlan.moved(camPos, lastCam) or FarPlan.moved(charPos, lastChar) then
		force = false
		local jumped = FarPlan.jumped(charPos, lastChar)
		lastCam, lastChar = camPos, charPos
		decide(camPos, camLook, charPos, jumped)
	end
	local busy = false
	local budget = FarPlan.BUDGET_MS / 1000
	-- M15 PB FK1: every plot that is not settled advances one frame (FarPlan.fadePhase). Order: urgent near switches
	-- first (all of it, now, before this frame renders), then near, then far (blocks of buildings that arrived or moved
	-- on a far plot are its "prep"). The fades always step; spread work stops at the budget.
	table.clear(order)
	for _, r in recs do
		local ph = phaseOf(r)
		if ph ~= "full" and ph ~= "blocks" then
			table.insert(order, r)
		elseif r.urgent or r.snap or r.calm then
			r.urgent, r.snap, r.calm = false, false, false
		end
	end
	if #order > 0 then
		table.sort(order, function(a, b)
			local ka = if a.urgent and not a.far then 0 elseif not a.far then 1 else 2
			local kb = if b.urgent and not b.far then 0 elseif not b.far then 1 else 2
			if ka ~= kb then
				return ka < kb
			end
			return a.plot.Name < b.plot.Name
		end)
		busy = true
		fadeWritesFrame, fadeUsFrame = 0, 0
		frameNo += 1
		-- the fades first (cheap per plot, but never deferred), so the spread work below gets what is left of the budget
		for _, r in order do
			local ph = phaseOf(r)
			if ph == "fadeIn" or ph == "fadeOut" then
				fadeStep(r, dt, r.urgent)
			end
		end
		for _, r in order do
			if r.urgent and not r.far then
				ST.urgent += 1
			end
			advance(r, dt, t0, budget)
		end
		if fadeWritesFrame > 0 then
			ST.fadeFrames += 1
			ST.fadeWrites += fadeWritesFrame
			ST.fadeWritesMax = math.max(ST.fadeWritesMax, fadeWritesFrame)
			ST.fadeUsMax = math.max(ST.fadeUsMax, fadeUsFrame)
			ST.fadeUsSum += fadeUsFrame
		end
	end
	for _, r in recs do
		local s = r.scan
		if s and os.clock() - t0 <= budget then
			busy = true
			local folder = r.plot:FindFirstChild("Items")
			while os.clock() - t0 <= budget do
				local m = s.list[s.i]
				if m == nil or folder == nil then
					r.scan = nil
					break
				end
				s.i += 1
				for _, d in m:GetDescendants() do
					if d:IsA("BasePart") then
						shadowPart(d, folder)
					end
				end
			end
		end
	end
	if studio then
		record((os.clock() - t0) * 1e6, busy)
	end
end

-- plots -----------------------------------------------------------------------------------------------------------
local function watchFolder(r: Rec, folder: Instance)
	if folder.Name == "Items" then
		for _, m in folder:GetChildren() do
			addCost(r, m) -- FP1: the buildings already there
		end
	end
	table.insert(r.conns, folder.DescendantAdded:Connect(function(d)
		if d:IsA("BasePart") then
			shadowPart(d, folder)
		elseif d.Parent == folder and folder.Name == "Items" then
			addCost(r, d) -- FP1: a building arrived
		end
		if r.far then
			-- arrived on a far plot (placed, re-rendered, streamed in): its block is made (at the plot's opacity, so it
			-- joins a fade); M15 PB FK1: hidden before it is ever drawn only once the plot's buildings are hidden (while
			-- the blocks still fade in, the other buildings show too)
			if r.hiding then
				if d:IsA("BasePart") then
					hidePart(r, d)
				elseif d:IsA("Light") then
					hideLight(r, d)
				end
			end
			local m: Instance? = d
			while m and m.Parent ~= folder do
				m = m.Parent
			end
			if folder.Name == "Items" and m and m:IsA("Model") then
				r.dirty[m :: Model] = true
			end
		elseif d:IsA("BasePart") and r.hidden[d] ~= nil then
			showPart(r, d) -- a part that left while far and came back near
		end
	end))
	table.insert(r.conns, folder.ChildRemoved:Connect(function(m)
		if m:IsA("Model") then
			dropBlock(r, m)
		end
		removeCost(r, m) -- FP1
		showModel(r, m) -- give its values back (it may be re-parented later)
	end))
	-- every part or light that leaves (a building stored, re-rendered, destroyed) is forgotten here: with deferred
	-- signals a destroyed model has no descendants left when ChildRemoved runs, and the kept tables would hold it
	table.insert(r.conns, folder.DescendantRemoving:Connect(function(d)
		if d:IsA("BasePart") then
			showPart(r, d)
			shadowed[d] = nil
		elseif d:IsA("Light") then
			showLight(r, d)
		end
	end))
end

local function track(plot: Instance)
	if not plot:IsA("Model") or recs[plot] then
		return
	end
	local blocks = Instance.new("Model")
	blocks.Name = plot.Name .. "_Blocks"
	blocks.Parent = root
	local caps = Instance.new("Model")
	caps.Name = plot.Name .. "_Caps"
	caps.Parent = root
	local r: Rec = {
		plot = plot, far = false, why = "new", d = 0, cost = 0, costs = {}, unknown = 0, urgent = false,
		blocks = blocks, caps = caps,
		bmap = {}, hidden = {}, lights = {}, dirty = {}, scan = nil, conns = {},
		o = 0, hiding = false, hideDone = false, walk = nil, calm = false, snap = false, front = false, fadedFrame = 0, stripe = 0, priority = false,
	}
	recs[plot] = r
	local list = {}
	for _, f in { "Items", "Decor" } do
		local folder = plot:FindFirstChild(f)
		if folder then
			watchFolder(r, folder)
		end
	end
	local items = plot:FindFirstChild("Items")
	r.scan = { list = if items then items:GetChildren() else list, i = 1 }
	table.insert(r.conns, plot.ChildAdded:Connect(function(c)
		if c.Name == "Items" or c.Name == "Decor" then
			watchFolder(r, c)
		end
		force = true -- e.g. the Floor streamed in: the distance is known now
	end))
	table.insert(r.conns, plot:GetAttributeChangedSignal("OwnerUserId"):Connect(function()
		force = true
	end))
	force = true
end

local function untrack(plot: Instance)
	local r = recs[plot]
	if not r then
		return
	end
	recs[plot] = nil
	for _, c in r.conns do
		c:Disconnect()
	end
	for m in r.bmap do
		dropBlock(r, m)
	end
	for p, v in r.hidden do
		p.LocalTransparencyModifier = v
	end
	for l, v in r.lights do
		l.Enabled = v
	end
	r.blocks:Destroy()
	r.caps:Destroy()
end

local function setFestive(on: boolean)
	festive = on
	for _, r in recs do
		if r.o > 0 then
			paintAll(r) -- caps follow the snowfall (a rare event: done at once)
		end
	end
end

local function setShadowsOn(on: boolean)
	shadowsOn = on
	if on then
		for p in shadowed do
			p.CastShadow = true
		end
		table.clear(shadowed)
	else
		for _, r in recs do
			r.scan = { list = (r.plot:FindFirstChild("Items") or r.plot):GetChildren(), i = 1 }
		end
	end
end

-- Studio QA ----------------------------------------------------------------------------------------------------------
local function pct(list: { number }, q: number): number
	if #list == 0 then
		return 0
	end
	table.sort(list)
	return list[math.max(1, math.ceil(#list * q))]
end

function FarPlots.stats(): any
	local all, rest, busy = {}, {}, {}
	for k = 1, math.min(ST.n, RING) do
		local v = ST.times[k]
		table.insert(all, v)
		table.insert(if ST.busy[k] then busy else rest, v)
	end
	local far, blocks, hidden = 0, 0, 0
	local plots = {} -- FP1: per plot: cost, state, why
	for plot, r in recs do
		local n = 0
		for _ in r.costs do
			n += 1
		end
		plots[plot.Name] = {
			cost = r.cost, state = if r.far then "blocks" else "full", why = r.why, d = math.floor(math.min(r.d, 1e6) * 10 + 0.5) / 10,
			buildings = n, unknown = r.unknown, own = isOwn(plot), phase = phaseOf(r),
			switching = phaseOf(r) ~= "full" and phaseOf(r) ~= "blocks", o = math.floor(r.o * 1000 + 0.5) / 1000,
			front = r.front, hiding = r.hiding, held = os.clock() < (r.heldUntil or 0),
		}
		far += if r.far then 1 else 0
		for _ in r.bmap do
			blocks += 1
		end
		for _ in r.hidden do
			hidden += 1
		end
	end
	local function mx(l)
		local m = 0
		for _, v in l do
			m = math.max(m, v)
		end
		return m
	end
	return {
		frames = #all, busyFrames = #busy, maxUs = mx(all), p95Us = pct(table.clone(all), 0.95),
		restMaxUs = mx(rest), restP95Us = pct(table.clone(rest), 0.95), restMedUs = pct(table.clone(rest), 0.5),
		busyMaxUs = mx(busy), busyP95Us = pct(table.clone(busy), 0.95), busyMedUs = pct(table.clone(busy), 0.5),
		switches = ST.switches, worstSwitchFrameUs = ST.worstSwitchFrame, urgent = ST.urgent, blocksMade = ST.blocksMade,
		blocks = blocks, instancesAdded = 1 + 2 * (function() local n = 0 for _ in recs do n += 1 end return n end)() + 2 * blocks,
		budget = budgetOverride or FarPlan.FULL_BUDGET, fullTris = usedTris, holding = holding, plots = plots,
		farPlots = far, hiddenParts = hidden, writes = ST.writes, shadowed = (function() local n = 0 for _ in shadowed do n += 1 end return n end)(),
		fadeFrames = ST.fadeFrames, fadeWrites = ST.fadeWrites, fadeWritesMax = ST.fadeWritesMax, -- M15 PB FK1
		fadeUsMax = ST.fadeUsMax, fadeUsMean = if ST.fadeFrames > 0 then ST.fadeUsSum / ST.fadeFrames else 0,
		showWaits = ST.showWaits,
	}
end

local function resetStats()
	ST.n, ST.times, ST.busy, ST.switches, ST.worstSwitchFrame, ST.writes, ST.urgent = 0, {}, {}, 0, 0, 0, 0
	ST.fadeFrames, ST.fadeWrites, ST.fadeWritesMax, ST.fadeUsMax, ST.fadeUsSum, ST.showWaits = 0, 0, 0, 0, 0, 0
end

function FarPlots.start()
	if started then
		return
	end
	started = true
	root = Workspace:FindFirstChild("HAC_FarPlots") or Instance.new("Folder")
	root.Name = "HAC_FarPlots"
	root.Parent = Workspace
	World.farCheck = FarPlots.isFarModel
	festive = HAC:GetAttribute("Event_snowfall") == true
	HAC:GetAttributeChangedSignal("Event_snowfall"):Connect(function()
		setFestive(HAC:GetAttribute("Event_snowfall") == true)
	end)
	if studio then
		root:GetAttributeChangedSignal("Off"):Connect(function()
			off = root:GetAttribute("Off") == true
			force = true
		end)
		local function readFP1()
			local b = root:GetAttribute("Budget")
			budgetOverride = if type(b) == "number" then b else nil
			allFar = root:GetAttribute("AllFar") == true
			local sf = root:GetAttribute("StandFirst")
			if type(sf) == "boolean" then
				FarPlan.STAND_FIRST = sf
			end
			noShowWait = root:GetAttribute("NoShowWait") == true -- fix round 1: Studio "before" measurement of B1
			force = true
		end
		for _, name in { "Budget", "AllFar", "StandFirst", "NoShowWait" } do
			root:GetAttributeChangedSignal(name):Connect(readFP1)
		end
		root:GetAttributeChangedSignal("ShadowsOn"):Connect(function()
			setShadowsOn(root:GetAttribute("ShadowsOn") == true)
		end)
		root:GetAttributeChangedSignal("StatsCmd"):Connect(function()
			local cmd = root:GetAttribute("StatsCmd")
			if cmd == "reset" then
				resetStats()
			elseif cmd == "read" then
				root:SetAttribute("Stats", HttpService:JSONEncode(FarPlots.stats()))
			end
			root:SetAttribute("StatsCmd", nil)
		end)
	end
	task.spawn(function()
		local worldRoot = Workspace:WaitForChild("HAC_World")
		local plots = worldRoot:WaitForChild("Plots")
		for _, p in plots:GetChildren() do
			track(p)
		end
		plots.ChildAdded:Connect(track)
		plots.ChildRemoved:Connect(untrack)
		-- after the camera (it has moved for this frame), before the frame renders
		RunService:BindToRenderStep("HAC_FarPlots", Enum.RenderPriority.Camera.Value + 1, step)
	end)
end

return FarPlots
