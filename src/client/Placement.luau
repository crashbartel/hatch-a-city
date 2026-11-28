--!nonstrict
-- Placement (Suburban pass, worker 9; spec + timings + test script: docs/PLACEMENT_NOTES.md).
--
-- States: idle -> ghost (place | move) -> confirming (a local stand-in sits at the cell, the request is out) ->
-- settled (the real model replaced the stand-in) | refused (the stand-in lifts back into the ghost, reason in words).
-- Several stand-ins may be confirming while the next ghost is already out (continuous placing).
--
-- Ghost: the LOGICAL cell (a.x, a.z) and rotation (a.r 0..3) are exact and change at once; the model eases to them
-- (critically damped, ~60 ms; rotation ~85 ms; instant under reduced motion). At rest its CFrame is recomputed from
-- cell + r (World.cellCFrame), so rotation never drifts. 15% of a cell of hysteresis stops flicker at cell borders.
-- Ghost parts are CanQuery false; the pointer ray hits only the plot Floor and Land strips (else the floor plane).
-- Preview: a footprint plate with an outline on the logical cell, one Highlight on the ghost (real colours kept), and a
-- pinned mark "GhostMark": tick + "Fits" or cross + the Footprint reason word (shape + word + colour; free-build words below), plus a
-- hint line ("+2 stars here  +4/min"). Star-stage add-ons are hidden on the ghost and the stand-in.
-- Confirm is OPTIMISTIC: the ghost turns solid at the cell, settles (0.25 s, Fx "place_settle" if Fx has it), controls
-- return; one request per placement (unique request key); on success World.onPlaceReply(reply, a) + Placement.onPlaced
-- run and the stand-in is removed the frame the real model (same id, cell and Rot) exists; on refusal it lifts back.
-- Lifting a finger never places; on touch only the Place button sends. Desktop: the ghost follows the mouse, left click
-- places, R / Shift+R rotate, X / Backspace / right click cancel (Esc is NOT bound: it opens Roblox's menu). Gamepad: A place, B cancel, R1 / L1 rotate, D-pad step.
-- Camera (milestone 15, Part A, W3): placing happens in the NORMAL third-person camera. Starting a placement no longer
-- opens the overhead view and no longer stops the avatar: walking and the thumbstick stay, only jumping is off while a
-- ghost is out ("walk-only", setControls). The ghost follows the aim point every frame (PlaceAim.step). The overhead
-- view is the opt-in "Top view" (Placement.plotView: the My Plot button, the Top view button, T) and road painting.
-- Placement.session = "continuous placing is going on" (M15 FX1, lead's ruling R15-10 a): set by a placement that
-- leaves copies to place, it keeps the HUD collapsed between two ghosts (with Placement.pendingNext for the 0.15 s
-- gap). It ENDS when the hand is empty: the last copy placed, a cancel, Done, a visit, a reset, walking away from the
-- land. In the walk view the HUD, jumping, prompts and residents are then back at once, with no Done press; in the Top
-- view Placement.plotView keeps the HUD collapsed and Done up until Done or Walk view.
-- Land (themes pass, docs/LAND_NOTES.md): every bounds check uses the OWNER's land bounds (state.land, else Shared.Land
-- from the level), never a constant; the Top view camera comes from Land.camera(level).
--
-- Free-build pass (worker 06; contract docs/FREEBUILD_PASS.md section 2, notes docs/PLACEMENT_NOTES.md section 12):
-- the ghost's LOGICAL pose is (a.cx, a.cz, a.rot): centre in cells (plot-relative, multiples of 1/16) and degrees
-- (multiple of 15). Legacy fields a.x = floor(cx), a.z = floor(cz), a.r = round(rot / 90) % 4 stay in step for old
-- readers. Two pose modes behind one toggle (Placement.poseMode): "snap" (default; 90-degree turns, the centre of the
-- item's SNAP SLOT per axis: 1, 1/2, 1/4 or 1/8 cell from Footprint.snapStep, M15 W6; buildings and the path keep
-- whole cells) and
-- "free" (1/16-cell nudges, 15-degree turns), quantized by Shared.Footprint. Validity = Footprint.check with the
-- owner's bounds and the current items (+ pending stand-ins); the mark shows the oriented footprint rectangle and the
-- reason WORD ("Off your plot" / "Buy this land first" / "Too close to another building"). M15 W6: the verdict is
-- Shared.PlaceCheck.classify (the same code PlacementAgreeSpec runs against the server's Rules), so it also reports the
-- 40-decoration cap and an empty Inventory before a request is sent. Turning never moves the centre, except in Snap
-- for a piece whose two slots differ: the turn swaps them and the centre re-snaps (at most 3/16 cell).
-- Requests use the free form: Place {kind, id, cx, cz, rot}, Move {fromCx, fromCz, cx, cz, rot}.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Buildings = require(Shared:WaitForChild("Buildings"))
local Joy = require(Shared:WaitForChild("Joy"))
local Grid = require(Shared:WaitForChild("Grid"))
local Config = require(Shared:WaitForChild("Config"))
local Tuning = require(Shared:WaitForChild("Tuning"))
-- guarded shared modules: Placement still works without them
local function sharedOptional(name: string): any
	local m = Shared:WaitForChild(name, 5)
	if not m then
		return nil
	end
	local ok, mod = pcall(require, m)
	if ok and type(mod) == "table" then
		return mod
	end
	warn("[HAC] Placement: Shared." .. name .. " failed to load: " .. tostring(mod))
	return nil
end
local Land: any = sharedOptional("Land")
local Economy: any = sharedOptional("Economy")
-- Shared.Footprint (worker 07). REQUIRED for free placement; without it (or with an incomplete API) Placement warns
-- once, hides the Snap / Free toggle, and keeps the legacy behaviour: Snap only, one item per cell, legacy requests.
local Footprint: any = sharedOptional("Footprint")
do
	local missing = {}
	for _, fn in { "pose", "quantize", "valid", "corners", "check", "size", "same" } do
		if not (Footprint and type(Footprint[fn]) == "function") then
			table.insert(missing, fn)
		end
	end
	if not (Footprint and type(Footprint.STEP) == "table") then
		table.insert(missing, "STEP")
	end
	if #missing > 0 then
		warn("[HAC] Placement: Shared.Footprint is " .. (if Footprint then "missing " .. table.concat(missing, ", ") else "missing")
			.. " (worker 07, docs/FREEBUILD_PASS.md section 2). Free placement is OFF: Snap mode with the legacy one-item-per-cell check.")
		Footprint = nil
	end
end
-- M15 W6: the ghost's verdict and layout (Shared.PlaceCheck, W1; the same code PlacementAgreeSpec checks against Rules)
local PlaceCheck: any = if Footprint then sharedOptional("PlaceCheck") else nil

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))
local World = require(Client:WaitForChild("World"))
local Prompts = require(Client:WaitForChild("Prompts"))

local player = Players.LocalPlayer
local Placement = {}

-- timings (seconds) and input thresholds (px); QA reads them through placeInfo
local T = {
	SNAP_OMEGA = 80, -- ghost position spring (critically damped): within 5% of the step in ~59 ms
	ROT_OMEGA = 55, -- ghost rotation spring: within 5% of 90 degrees in ~86 ms
	HYSTERESIS = 0.15, -- fraction of a cell the pointer must pass the current cell's edge before the cell changes
	CAMERA_EASE = 0.25, -- Top view in / out
	SETTLE = 0.25, -- stand-in squash-and-settle (built-in; Fx "place_settle" adds its dust ring)
	SETTLE_DROP = 0.6, -- studs the stand-in drops in the first 40% of the settle
	LIFT = 0.15, -- a refused stand-in lifts back into the ghost
	NEXT_GHOST = 0.15, -- continuous placing: the next ghost appears this long after Place
	ARM = 0.35, -- a fresh continuous ghost ignores Place for this long (a double tap never places twice)
	SWAP_TIMEOUT = 5, -- wait at most this long for the real model before the stand-in goes anyway
	LOST_REPLY_WAIT = 1.5, -- a "network" reply: wait this long for state to show the placement before calling it refused
	UNDO = 8, -- Comfort build R2 (P2): the one Undo slot (Store / Move / turn in place) lasts this long (was 4, Store only)
	TAP_SLOP = 12,
	TAP_TIME = 0.6,
	DRAG_SLOP = 8,
	-- QA 22 bug 1: a pose the mouse-led ghost held at least this long is the AIMED pose; poses the ghost only passed
	-- through while the mouse travelled to the placing bar are dropped when the pointer reaches a control
	REST = 0.25,
	-- Comfort build R1 (P1): selecting a placed building forgives a slow or wobbly press; a second tap on the same spot
	-- within CYCLE_TIME picks the next item under the pointer
	SELECT_TIME = 1.2,
	SELECT_SLOP = 24,
	CYCLE_TIME = 2,
	CONTROL_MARGIN = 48, -- px round the placing block, select tray, Done and Undo where pointer moves never move the ghost
	-- M15 FX1 (RV5 F2, lead's ruling): a CLICK on open ground inside that margin aims the ghost there and places it
	-- when it fits, like a click anywhere else; only a click ON a control (or within CLICK_EDGE px of a control block:
	-- the button's own edge, a slip of a few pixels) is the control's
	CLICK_EDGE = 8,
	DRAG_LIFT = 64, -- px: a touch drag that starts near the ghost carries it at least this far above the finger
	HIGHLIGHT_BUDGET = 12, -- Highlights Placement keeps live at most (engine shows about 31); neighbour outlines go first
	-- QA-A bug 3 (X3 flick): mouse intent. A pointer faster than INTENT_MIN_SPEED px/s whose path over the next
	-- INTENT_LOOKAHEAD s (velocity smoothed over the last 2-3 move events) enters a control rect grown by CONTROL_MARGIN
	-- is "heading for a control": the ghost does not follow it; a pointer with no move event for INTENT_SETTLE s
	-- (it stopped) is followed again at once
	INTENT_LOOKAHEAD = 0.5, -- fix pass B: 0.35 left 1 frame of sweep at 900 px/s from 350 px out (A2 runs)
	INTENT_MIN_SPEED = 500,
	INTENT_SETTLE = 0.12,
}
Placement.TIMING = T

Placement.active = nil :: any -- {mode, kind, id, x, z, r, fromX?, fromZ?, valid, reason, ...}
Placement.selected = nil :: any -- {kind, id, x, z, r} building/decor tapped on the own plot
local changed = Instance.new("BindableEvent")
Placement.changed = changed.Event
Placement.toast = nil :: ((string) -> ())?
Placement.onPlaced = nil :: ((any, any) -> ())? -- (active snapshot, reply) after every successful Place / Move reply
Placement.blocked = false -- true while the character stands on someone else's plot (Hud sets it)
Placement.plotView = false -- the overhead Top view is open (opt-in; road painting needs it)
Placement.session = false -- M15 W3 / FX1: continuous placing is going on (ends when the hand is empty; see the header)
Placement.pendingNext = false -- M15 W3: the next continuous ghost is on its way (nothing flashes back in between)
Placement.suppressTapUntil = 0 -- a double tap on a panel button that hides itself must not select the building behind
Placement.lastRotation = 0 -- remembered for the next placement this session (legacy 0..3; lastRot is the degrees)
Placement.lastRot = 0 -- degrees, multiple of 15
Placement.poseMode = "snap" -- "snap" | "free" (the placing bar toggle, G key, gamepad Y); remembered this session
Placement.freeAvailable = Footprint ~= nil

local ghost: Model? = nil
local ghostHighlight: Highlight? = nil
local ghostMark: Frame? = nil
local ghostPlate: BasePart? = nil
local hiddenModel: Model? = nil
local vis = { px = 0, pz = 0, vx = 0, vz = 0, ang = 0, va = 0, restKey = "" } -- px / pz: plot-local studs
local bar, doneBar, selectBar, undoBar
local savedCamera = nil
local touchWas: boolean? = nil
local viewToken = 0
local viewLevel = 0 -- land level the Top view camera was placed for
local camToken = 0
local camEasing = false
local jobs: { any } = {} -- stand-ins (confirming / settled / refused), newest last; finished ones are trimmed to 8
local jobSeq = 0
-- Comfort build P1: QA readouts (card rect, pose log, hint cost) and the per-ghost caches (layout, base totals, the
-- once-per-frame hint / Likes refresh)
local qa = { mark = false :: any, logOn = false, poseLog = {} :: { any }, lastPose = "", frame = 0, hintMs = 0, hintCount = 0, moveMs = 0, shed = 0,
	-- Comfort build P2 (R2) undo bookkeeping (no new top-level locals; the slot itself lives in `undoBar.rec`):
	-- undoSeq = seq of the NEWEST layout request started (only its success may fill the slot); storesOut = Store
	-- requests not answered yet; undoSent / undoRefused / undoLast / undoCleared = QA readouts (placeInfo.undo)
	undoSeq = 0, storesOut = 0, undoSent = 0, undoRefused = 0, undoLast = false :: any, undoCleared = false :: any,
	greyTaps = 0, dragOff = false :: any }
local cache = { stamp = 0, a = nil :: any, key = "", items = nil :: any, decor = nil :: any, baseKey = "", base = nil :: any,
	heavyA = nil :: any, heavyKey = "", dirty = false }

local function reduced(): boolean
	return UI.Motion.reduced == true
end

local function cellStuds(): number
	return Grid.CELL_STUDS or Config.CELL_STUDS
end

local function fxFolder(): Instance
	return Workspace:FindFirstChild("HAC_ClientFX") or Workspace
end

local function say(text: string)
	if Placement.toast then
		Placement.toast(text)
	end
end

-- optional client modules (Fx, Sfx, Inventory), looked up lazily (no require cycle at runtime)
local optCache: { [string]: any } = {}
local function optional(name: string): any
	local c = optCache[name]
	if c ~= nil then
		return c or nil
	end
	local inst = Client:FindFirstChild(name)
	if not (inst and inst:IsA("ModuleScript")) then
		return nil
	end
	local ok, mod = pcall(require, inst)
	optCache[name] = if ok and type(mod) == "table" then mod else false
	return optCache[name] or nil
end

-- Fx by name, only when Fx says it has the effect (worker 10 adds place_settle / place_first_<rarity>)
local function playFx(name: string, at: any, opts: any?): boolean
	local Fx = optional("Fx")
	if not (Fx and type(Fx.play) == "function") then
		return false
	end
	if type(Fx.has) == "function" then
		local ok, has = pcall(Fx.has, name)
		if not (ok and has) then
			return false
		end
	end
	return (pcall(Fx.play, name, at, opts))
end

-- thin cell lines over the owned land while a ghost is out (LandView.setGridLines, worker 8; docs/GRID_NOTES.md
-- section 2). Guarded: no LandView or no setGridLines = nothing. Only real changes are sent.
-- Free mode asks for FAINT cell lines (second argument {faint = true}; LandView ignores it until its owner adds it).
local gridLinesOn = false
local gridLinesFaint = false
local function gridLines(on: boolean)
	local faint = on and Placement.poseMode == "free"
	if on == gridLinesOn and faint == gridLinesFaint then
		return
	end
	gridLinesOn, gridLinesFaint = on, faint
	local LV = optional("LandView")
	if LV and type(LV.setGridLines) == "function" then
		local ok, err = pcall(LV.setGridLines, on, { faint = faint })
		if not ok then
			warn("[HAC] Placement: LandView.setGridLines: " .. tostring(err))
		end
	end
end

local function playSfx(name: string, opts: any?)
	local Sfx = optional("Sfx")
	if Sfx and type(Sfx.play) == "function" then
		pcall(Sfx.play, name, opts)
	end
end

-- quiet (a ghost out, or the Top view): world prompts hide (the plot is the focus; from above they would sit on the tray)
local function quiet(on: boolean)
	if World.setQuiet then
		World.setQuiet(on)
	end
	Prompts.setSuppressed("build", on)
end

local function setLTM(m: Instance?, v: number)
	if not m then
		return
	end
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = v
		end
	end
end

-- land -----------------------------------------------------------------------------------------------
local function landLevel(): number
	local s = State.state
	local lv = s and type(s.land) == "table" and s.land.level
	if type(lv) ~= "number" then
		local plot = World.ownPlot()
		lv = plot and plot:GetAttribute("LandLevel")
	end
	return if type(lv) == "number" and lv >= 1 then math.floor(lv) else 1
end
Placement.landLevel = landLevel

local function ownBounds(): any
	local s = State.state
	local b = s and type(s.land) == "table" and s.land.bounds
	if b and Grid.unpackBounds(b) ~= nil then
		return b
	end
	if Land then
		return Land.bounds(landLevel(), Tuning)
	end
	return Grid.START_BOUNDS
end
Placement.ownBounds = ownBounds

-- every cell any land level can reach (locked or not); the own bounds without Shared.Land
local function maxBounds(): any
	if Land and type(Land.maxBounds) == "function" then
		local ok, b = pcall(Land.maxBounds, Tuning)
		if ok and Grid.unpackBounds(b) ~= nil then
			return b
		end
	end
	return ownBounds()
end

-- pose maths (docs/FREEBUILD_PASS.md section 2) ------------------------------------------------------------------
local function poseMode(): string
	return if Footprint and Placement.poseMode == "free" then "free" else "snap"
end

-- (position step along x in cells, rotation step in degrees, position step along z in cells) of a pose mode. M15 W6:
-- with an item `a` ({id, kind, rot}) Snap steps by that item's slots (Footprint.snapStep: 1/8 .. 1 cell per axis, the
-- two swapped by a quarter turn); without one, or in Free, both position steps are the mode's (1 cell / 1/16 cell).
local function stepOf(mode: string?, a: any?): (number, number, number)
	local m = mode or poseMode()
	local s = Footprint and Footprint.STEP and Footprint.STEP[m]
	local pos, rot = if m == "free" then 1 / 16 else 1, if m == "free" then 15 else 90
	if type(s) == "table" and type(s.pos) == "number" and type(s.rot) == "number" then
		pos, rot = s.pos, s.rot
	end
	if m == "snap" and a and Footprint and type(Footprint.snapStep) == "function" then
		local ok, sx, sz = pcall(Footprint.snapStep, a.id, a.kind, a.rot)
		if ok and type(sx) == "number" and type(sz) == "number" and sx > 0 and sz > 0 then
			return sx, rot, sz
		end
	end
	return pos, rot, pos
end

-- whole degrees 0..359
local function normRot(rot: number): number
	return math.floor(rot % 360 + 0.5) % 360
end

-- Snap: the centre of the item's slot under the point (M15 W6: Footprint.quantizeFor with the item `a` = {id, kind};
-- a building or the path: the cell centre) and the nearest 90 degrees; without an item the cell centre. Free:
-- Footprint.quantize (1/16 cell, 15 degrees).
local function quantize(cx: number, cz: number, rot: number, mode: string?, a: any?): (number, number, number)
	local m = mode or poseMode()
	if Footprint and (m == "free" or (a and type(Footprint.quantizeFor) == "function")) then
		local ok, qx, qz, qr
		if m == "snap" then
			ok, qx, qz, qr = pcall(Footprint.quantizeFor, (a :: any).id, (a :: any).kind, cx, cz, rot, "snap")
		else
			ok, qx, qz, qr = pcall(Footprint.quantize, cx, cz, rot, "free")
		end
		if ok and type(qx) == "number" and type(qz) == "number" and type(qr) == "number" then
			return qx, qz, normRot(qr)
		end
	end
	return math.floor(cx) + 0.5, math.floor(cz) + 0.5, (math.floor(rot / 90 + 0.5) % 4) * 90
end

-- legacy grid fields of a pose: x = floor(cx), z = floor(cz), r = round(rot / 90) % 4
local function legacyOf(cx: number, cz: number, rot: number): (number, number, number)
	return math.floor(cx), math.floor(cz), math.floor(rot / 90 + 0.5) % 4
end

local function isSnapPose(cx: number, cz: number, rot: number): boolean
	return math.abs(cx - math.floor(cx) - 0.5) < 1e-6 and math.abs(cz - math.floor(cz) - 0.5) < 1e-6 and normRot(rot) % 90 == 0
end

local function samePose(ax: number?, az: number?, bx: number?, bz: number?): boolean
	return ax ~= nil and az ~= nil and bx ~= nil and bz ~= nil and math.abs(ax - bx) < 1e-4 and math.abs(az - bz) < 1e-4
end

-- footprint (w, d) in cells: Footprint.size, else the contract's building default
local function sizeOf(kind: string, id: string): (number, number)
	if Footprint then
		local ok, w, d = pcall(Footprint.size, id, kind)
		if ok and type(w) == "number" and type(d) == "number" and w > 0 and d > 0 then
			return w, d
		end
	end
	return 0.95, 0.95
end

-- plot-local studs of a centre (the same linear maths as Grid.cellToLocal: centre of cell x is x + 0.5)
local function poseLocal(cx: number, cz: number): Vector3
	if type((Grid :: any).poseToLocal) == "function" then
		return (Grid :: any).poseToLocal(cx, cz) -- worker 08: the same maths PlotService pivots with
	end
	local c = cellStuds()
	return Vector3.new(cx * c - Grid.HALF, 0, cz * c - Grid.HALF)
end

-- world CFrame of a pose on a plot: World.poseCFrame (bit-identical to the server's pivot) when World has it
local function poseCFrame(plot: Model, cx: number, cz: number, rot: number?): CFrame
	if type(World.poseCFrame) == "function" then
		return World.poseCFrame(plot, cx, cz, rot or 0)
	end
	return World.plotOrigin(plot) * CFrame.new(poseLocal(cx, cz)) * CFrame.Angles(0, math.rad(rot or 0), 0)
end

-- (cx, cz, rot) of a placed model: its Pose attributes (World.modelPose, worker 08), else its pivot
local function modelPose(plot: Model, m: Model): (number?, number?, number?)
	if type(World.modelPose) == "function" then
		local okA, ax, az, ar = pcall(World.modelPose, m)
		if okA and type(ax) == "number" and type(az) == "number" then
			return ax, az, normRot(tonumber(ar) or 0)
		end
	end
	local okP, pv = pcall(m.GetPivot, m)
	if not okP then
		return nil, nil, nil
	end
	local rel = World.plotOrigin(plot):ToObjectSpace(pv)
	local _, yaw = rel:ToOrientation()
	local c = cellStuds()
	return (rel.Position.X + Grid.HALF) / c, (rel.Position.Z + Grid.HALF) / c, normRot(math.deg(yaw))
end

-- the placed model at a pose on the own plot (pivot within 0.02 cell of the centre; optional id / rotation filters).
-- A cell-centre pose with no pivot match falls back to World.findItem (CellX / CellZ).
local function findModelAt(plot: Model?, cx: number?, cz: number?, id: string?, rot: number?): Model?
	if not (plot and cx and cz) then
		return nil
	end
	local best, bestD = nil, 0.02
	for _, fname in { "Items", "Decor" } do
		local f = plot:FindFirstChild(fname)
		for _, m in (f and f:GetChildren()) or {} do
			if m:IsA("Model") and (id == nil or m:GetAttribute("BuildingId") == id or m:GetAttribute("DecorId") == id) then
				local mx, mz, mr = modelPose(plot, m)
				if mx and mz then
					local dd = math.max(math.abs(mx - cx), math.abs(mz - cz))
					if dd <= bestD and (rot == nil or mr == normRot(rot)) then
						best, bestD = m, dd
					end
				end
			end
		end
	end
	if not best and type(World.findItemAt) == "function" then
		best = World.findItemAt(plot, cx, cz, id)
		if best and rot ~= nil then
			local _, _, mr = modelPose(plot, best)
			if mr ~= normRot(rot) then
				best = nil
			end
		end
	end
	if not best and isSnapPose(cx, cz, 0) then
		local m = World.findItem(plot, math.floor(cx), math.floor(cz))
		if m and (id == nil or m:GetAttribute("BuildingId") == id or m:GetAttribute("DecorId") == id)
			and (rot == nil or normRot((tonumber(m:GetAttribute("Rot")) or 0) * 90) == normRot(rot)) then
			best = m
		end
	end
	return best
end
Placement.findModelAt = function(cx: number, cz: number, id: string?, rot: number?): Model?
	return findModelAt(World.ownPlot(), cx, cz, id, rot)
end

-- helpers ----------------------------------------------------------------------------------------------
-- a stand-in still waiting (confirming / swapping) whose target, or whose Move origin, is this centre
local function pendingAt(cx: number?, cz: number?): any
	for _, j in jobs do
		if (j.state == "confirming" or j.state == "swapping")
			and (samePose(j.cx, j.cz, cx, cz) or (j.action == "Move" and samePose(j.fromCx, j.fromCz, cx, cz))) then
			return j
		end
	end
	return nil
end

local function entryFor(kind: string, id: string, cx: number, cz: number, rot: number): any
	local x, z, r = legacyOf(cx, cz, rot)
	return { kind = kind, id = id, x = x, z = z, r = r, cx = cx, cz = cz, rot = rot }
end

-- the layout as the server will hold it once the pending stand-ins land: (buildings, decor), each entry
-- {kind, id, x, z, r, cx, cz, rot}. State items at a pending Move's origin are left out, pending targets are added
-- (unless state already shows them); the item at (skipCx, skipCz) (the one being moved) is left out.
-- M15 W6: Shared.PlaceCheck.layout (the same entry shape; the job list is passed as it is); the body below is the
-- fallback for a build without that module.
local function layout(skipCx: number?, skipCz: number?): ({ any }, { any })
	if PlaceCheck then
		local ok, items, decor = pcall(PlaceCheck.layout, State.state, jobs, skipCx, skipCz)
		if ok and type(items) == "table" and type(decor) == "table" then
			return items, decor
		end
	end
	local s = State.state
	local items, decor = {}, {}
	local pend = {}
	for _, j in jobs do
		if j.state == "confirming" or j.state == "swapping" then
			table.insert(pend, j)
		end
	end
	local function gone(cx: number, cz: number): boolean
		if samePose(cx, cz, skipCx, skipCz) then
			return true
		end
		for _, j in pend do
			if j.action == "Move" and samePose(cx, cz, j.fromCx, j.fromCz) then
				return true
			end
		end
		return false
	end
	if s then
		for _, kind in { "building", "decor" } do
			for _, it in (if kind == "building" then s.items else s.decor) or {} do
				local cx, cz, rot = State.poseOf(it)
				if cx and cz and rot and not gone(cx, cz) then
					table.insert(if kind == "building" then items else decor, entryFor(kind, it.id, cx, cz, rot))
				end
			end
		end
	end
	for _, j in pend do
		if j.cx and not samePose(j.cx, j.cz, skipCx, skipCz) then
			local list = if j.kind == "building" then items else decor
			local dup = false
			for _, e in list do
				if e.id == j.id and samePose(e.cx, e.cz, j.cx, j.cz) and e.rot == j.rot then
					dup = true
					break
				end
			end
			if not dup then
				table.insert(list, entryFor(j.kind, j.id, j.cx, j.cz, j.rot))
			end
		end
	end
	return items, decor
end

-- buildings (with poses) for Joy / Likes: the layout, the moved one left out, plus `extra`
local function itemsWith(extra: any?, skipCx: number?, skipCz: number?): { any }
	local list = layout(skipCx, skipCz)
	if extra then
		table.insert(list, extra)
	end
	return list
end

-- reason codes (Footprint.check) -> the player's words; the server's refusals use the same words (State.friendly)
Placement.REASON_WORD = if Footprint and type(Footprint.REASON_TEXT) == "table" then Footprint.REASON_TEXT else {
	outside_plot = "Off your plot",
	locked_land = "Buy this land first",
	overlap = "Too close to another building",
	bad_pose = "Not here",
}

-- (valid, reason code or nil, word, blocker) for the ghost `a` at a pose (default: its own). `items` / `decor`: a
-- layout() computed once by a caller that checks many poses, with the item in the hand left out (ghostLayout,
-- suggestPose): the candidate is then PlaceCheck's `held` form. M15 W6: the decision is Shared.PlaceCheck.classify
-- (the server's order and codes: also "decor_full" at Decor.CAP, "not_owned", "not_in_storage"; the words for those
-- are State.friendly, the server's refusal words). `blocker` = Footprint.check's third value ({kind = "building" |
-- "decor", item} or {kind = "road", x, z}; nil unless overlap / road), for the feedback (W5).
local function classify(a: any, cx: number?, cz: number?, rot: number?, items: { any }?, decor: { any }?): (boolean, string?, string, any)
	cx, cz, rot = cx or a.cx, cz or a.cz, rot or a.rot
	local RW = Placement.REASON_WORD
	if not PlaceCheck then
		-- legacy (no Shared.Footprint / PlaceCheck): one item per cell, cell bounds
		if a.mode == "move" and samePose(cx, cz, a.fromCx, a.fromCz) and rot == a.rot0 then
			return true, nil, "Fits", nil -- put back exactly where it was
		end
		if not items then
			items, decor = layout(if a.mode == "move" then a.fromCx else nil, if a.mode == "move" then a.fromCz else nil)
		end
		local x, z = legacyOf(cx :: number, cz :: number, rot :: number)
		if not Grid.inBoundsFor(x, z, ownBounds()) then
			local code = if Grid.inBoundsFor(x, z, maxBounds()) then "locked_land" else "outside_plot"
			return false, code, RW[code], nil
		end
		for _, list in { items, decor or {} } do
			for _, e in list :: { any } do
				if e.x == x and e.z == z then
					return false, "overlap", RW.overlap, nil
				end
			end
		end
		return true, nil, "Fits", nil
	end
	local cand = {
		mode = a.mode, kind = a.kind or "building", id = a.id, cx = cx, cz = cz, rot = rot,
		fromCx = a.fromCx, fromCz = a.fromCz, held = a.mode == "move" and items ~= nil, rot0 = a.rot0,
	}
	local ok, valid, code, word, blocker = pcall(PlaceCheck.classify, State.state, cand, jobs, items, if items then decor or {} else nil)
	if not ok then
		if not Placement.checkWarned then
			Placement.checkWarned = true
			warn("[HAC] Placement: PlaceCheck.classify failed: " .. tostring(valid))
		end
		return false, "bad_pose", RW.bad_pose, nil
	end
	if valid then
		return true, nil, "Fits", nil
	end
	code = if type(code) == "string" then code else "bad_pose"
	return false, code, word or State.friendly(code), blocker
end

-- Suggest a starting centre: the free cell centre with the best Neighbor Likes (buildings) or next to a Home building
-- (decor), nearest the porch-side middle on ties. Purely a convenience; the player drags anywhere.
-- M15 W3: in the third-person camera the tie-break is the cell nearest the PLAYER (PlaceAim.playerCell; the Top view
-- keeps the porch-side middle), and only cells the player can see and reach now count (PlaceAim.cellUsable), so the
-- suggestion never asks for a camera move. When no such cell is free: the free cell nearest the player.
-- M15 FX1 (RV5 F7): "see" means the whole ghost (PlaceAim.cellUsable with the ghost: on screen, under no control,
-- not hidden by the avatar), and the tie-break spot lies ahead of the avatar AND to its side.
-- M15 FX1 (RV5 F5): with a `near` point (an aim point something stands on: the piece just placed, a house under the
-- pointer) the answer is the free spot nearest THAT point the player can see, whatever its Likes; when none can be
-- seen, the nearest free spot.
local function suggestPose(a: any, nearCx: number?, nearCz: number?): (number, number)
	local best, bx, bz = -math.huge, 3.5, 4.5
	local x0, x1, z0, z1 = Grid.unpackBounds(ownBounds())
	if x0 == nil then
		x0, x1, z0, z1 = 0, Config.GRID_SIZE - 1, 0, Config.GRID_SIZE - 1
	end
	local PA = optional("PlaceAim")
	local px, pz = nil, nil
	if PA then
		px, pz = PA.playerCell()
	end
	local wantNear = nearCx ~= nil and nearCz ~= nil
	if wantNear then
		px, pz = nearCx, nearCz
	end
	local nearD, nx, nz = math.huge, nil, nil
	local seenD, sx, sz = math.huge, nil, nil -- near: the nearest free spot the player can see
	local visD, vx, vz = math.huge, nil, nil -- FX3: the nearest free spot on screen at all
	local items, decor = layout(if a.mode == "move" then a.fromCx else nil, if a.mode == "move" then a.fromCz else nil)
	for x = x0 :: number, x1 :: number do
		for z = z0 :: number, z1 :: number do
			-- M15 W6: a candidate is a slot centre of this item (Snap); for a small piece first the slot holding the cell
			-- centre, then the slots holding the four quarter points, so a cell that is partly taken still offers one
			local cx, cz = quantize(x + 0.5, z + 0.5, a.rot, nil, a)
			local free = (classify(a, cx, cz, a.rot, items, decor))
			if not free and poseMode() == "snap" and (cx ~= x + 0.5 or cz ~= z + 0.5) then
				for _, q in { { 0.25, 0.25 }, { 0.75, 0.25 }, { 0.25, 0.75 }, { 0.75, 0.75 } } do
					local qx, qz = quantize(x + q[1], z + q[2], a.rot, nil, a)
					if classify(a, qx, qz, a.rot, items, decor) then
						cx, cz, free = qx, qz, true
						break
					end
				end
			end
			if free and px then
				local dd = (cx - px) ^ 2 + (cz - pz) ^ 2
				if dd < nearD then
					nearD, nx, nz = dd, cx, cz
				end
				-- M15 FX3 (Q7b S2): the nearest free spot the player can see at all (when none is fully clear). M15 FX4
				-- (Q7b N-R1): "see" = its whole box on screen and clear of the controls, the HUD and the touch controls
				-- (PlaceAim.spotSeen; the middle alone let a start lie under the placing block); none: the nearest spot
				if not wantNear and dd < visD and PA and type(PA.spotSeen) == "function" and PA.spotSeen(cx, cz, a) then
					visD, vx, vz = dd, cx, cz
				end
				if wantNear and dd < seenD and (PA == nil or PA.cellUsable(cx, cz, a)) then
					seenD, sx, sz = dd, cx, cz
				end
			end
			if free and not wantNear and (px == nil or PA.cellUsable(cx, cz, a)) then
				local score = 0
				if a.kind == "building" then
					local list = table.clone(items)
					table.insert(list, entryFor(a.kind, a.id, cx, cz, a.rot))
					local okJ, res = pcall(Joy.compute, list)
					score = if okJ and type(res) == "table" and type(res.total) == "number" then res.total * 10 else 0
				else
					for _, it in items do
						if math.sqrt((it.cx - cx) ^ 2 + (it.cz - cz) ^ 2) <= 1.125 then
							local b = Buildings.byId[it.id]
							score = math.max(score, if b and b.family == "Home" then 10 else 5)
						end
					end
				end
				score -= math.sqrt((cx - (px or 4)) ^ 2 + (cz - (pz or 5)) ^ 2)
				if score > best then
					best, bx, bz = score, cx, cz
				end
			end
		end
	end
	if wantNear then
		return sx or nx or nearCx :: number, sz or nz or nearCz :: number -- (nothing is free anywhere: the aim point itself)
	end
	if best == -math.huge and (vx or nx) then
		return vx or nx, vz or nz
	end
	-- M15 W6: the fallback (nothing fits anywhere, e.g. at the decoration cap) is a slot centre of this item too
	local qx, qz = quantize(bx, bz, a.rot, nil, a)
	return qx, qz
end

-- copies of `kind`/`id` still in the inventory, minus Place stand-ins the server has not answered yet
local function remaining(kind: string, id: string): number
	local s = State.state
	if not s then
		return 0
	end
	local n = 0
	local Inv = optional("Inventory")
	local okSrc, _eggs, b, d = false, nil, nil, nil
	if Inv and type(Inv.sources) == "function" then
		okSrc, _eggs, b, d = pcall(Inv.sources, s)
	end
	if okSrc then
		n = tonumber((if kind == "building" then b else d)[id]) or 0
	elseif kind == "building" then
		n = tonumber(s.storage and s.storage[id]) or 0
	else
		n = tonumber(s.decorOwned and s.decorOwned[id]) or 0
		for _, e in s.decor or {} do
			if e.id == id then
				n -= 1
			end
		end
	end
	for _, j in jobs do
		if j.state == "confirming" and j.action == "Place" and j.kind == kind and j.id == id then
			n -= 1
		end
	end
	return math.max(0, n)
end
Placement.remaining = remaining

-- controls ----------------------------------------------------------------------------------------------------
local frozen = nil
-- M15 W3: three states. true = everything on. "walk" = walk-only, while a ghost is out in the normal camera: walking
-- and the thumbstick stay, jumping is off (JumpHeight / JumpPower 0 and the Jumping state disabled: the placing bar
-- block sits bottom-right on the jump zone, and Roblox's touch jump button hides itself then: seen on an emulated
-- phone, W3 report). false = frozen, only in the overhead Top view: no walking, no jumping, touch controls hidden.
local function setControls(mode: any)
	-- Only a FORKED PlayerModule lives in PlayerScripts. This Studio build runs the default one from
	-- StarterPlayer.PlayerModule via its own PlayerScriptsLoader child (a client-context Script), and requiring
	-- that copy from here does not reach the running controls (tested: W still walked 16 studs while placing).
	-- So: talk to a forked module when there is one, and always hold the humanoid still as well.
	local ps = player:FindFirstChild("PlayerScripts")
	local pmod = ps and ps:FindFirstChild("PlayerModule")
	if pmod then
		pcall(function()
			local controls = (require(pmod :: ModuleScript) :: any):GetControls()
			if mode == false then
				controls:Disable()
			else
				controls:Enable()
			end
		end)
	end
	local hum = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
	if frozen and (frozen.mode ~= mode or frozen.hum ~= hum) then
		local h = frozen.hum
		if h.Parent then
			if frozen.mode == false then
				h.WalkSpeed = frozen.walk
			end
			h.JumpHeight, h.JumpPower = frozen.jump, frozen.power
			pcall(h.SetStateEnabled, h, Enum.HumanoidStateType.Jumping, frozen.jumping)
		end
		frozen = nil
	end
	if mode ~= true and hum and not frozen then
		frozen = { hum = hum, mode = mode, walk = hum.WalkSpeed, jump = hum.JumpHeight, power = hum.JumpPower,
			jumping = hum:GetStateEnabled(Enum.HumanoidStateType.Jumping) }
		if mode == false then
			hum.WalkSpeed = 0
		end
		hum.JumpHeight, hum.JumpPower = 0, 0
		pcall(hum.SetStateEnabled, hum, Enum.HumanoidStateType.Jumping, false)
	end
	-- phone: the thumbstick hides only in the Top view (the avatar stands still there); walk-only keeps it
	pcall(function()
		if mode == false and touchWas == nil then
			touchWas = GuiService.TouchControlsEnabled
			GuiService.TouchControlsEnabled = false
		elseif mode ~= false and touchWas ~= nil then
			GuiService.TouchControlsEnabled = touchWas
			touchWas = nil
		end
	end)
end

-- camera ------------------------------------------------------------------------------------------------------
-- fovTo (optional): the FieldOfView eased together with the CFrame (Land.camera's c.fov in, the saved one out)
local function easeCamera(to: CFrame, done: (() -> ())?, fovTo: number?)
	camToken += 1
	local token = camToken
	local cam = Workspace.CurrentCamera
	local fov0 = cam.FieldOfView
	local fov1 = if type(fovTo) == "number" and fovTo > 1 and fovTo < 120 then fovTo else fov0
	if reduced() or ((cam.CFrame.Position - to.Position).Magnitude < 0.05 and math.abs(fov1 - fov0) < 0.05) then
		cam.CFrame = to
		cam.FieldOfView = fov1
		camEasing = false
		if done then
			done()
		end
		return
	end
	local from = cam.CFrame
	local t0 = os.clock()
	camEasing = true
	local conn
	conn = RunService.RenderStepped:Connect(function()
		if token ~= camToken then
			conn:Disconnect()
			return
		end
		local k = math.min(1, (os.clock() - t0) / T.CAMERA_EASE)
		local e = 1 - (1 - k) ^ 3 -- cubic ease-out
		cam.CFrame = from:Lerp(to, e)
		cam.FieldOfView = fov0 + (fov1 - fov0) * e
		if k >= 1 then
			conn:Disconnect()
			camEasing = false
			if done then
				done()
			end
		end
	end)
end

-- computed Top view + placing bar block (free-build pass, worker 05; docs/PLACEMENT_NOTES.md section 13) ----------
-- The view is fitted to the screen that is really free (Land.planView): viewport minus the safe insets minus the bar
-- block. "fit" = the whole unlocked land; "follow" = a window around the ghost (big land on a small phone) that
-- re-centres when the ghost reaches its edge. Re-planned on every Top view (re)entry, viewport / rotation change
-- (UI.layoutChanged, Camera.ViewportSize), land purchase (State.changed) and bar rectangle change (layoutBar).
-- Without Land.planView (or before the HUD has a size) the Land.camera tables are used, exactly as before.
local view = { plan = nil :: any, window = nil :: any, barRect = nil :: { number }?, barKey = "", fx = nil :: number?, fz = nil :: number?, warned = false }

-- viewport size, safe insets {left, top, right, bottom} (px from each viewport edge to the HUD root, which sits inside
-- the device + Roblox safe area; with UI.setPreview it is the simulated phone frame) and the HUD scale
local function viewGeom(): any
	local cam = Workspace.CurrentCamera
	local hud = UI.guis.Hud
	if not (cam and hud and hud.Root) then
		return nil
	end
	local vp = cam.ViewportSize
	local rs = hud.Root.AbsoluteSize
	if vp.X < 50 or vp.Y < 50 or rs.X < 50 or rs.Y < 50 then
		return nil
	end
	-- AbsolutePosition is measured below the top-bar inset; the camera's viewport starts at the very top
	local inset = Vector2.zero
	pcall(function()
		inset = GuiService:GetGuiInset()
	end)
	local rp = hud.Root.AbsolutePosition + inset
	return {
		w = vp.X, h = vp.Y, scale = UI.scale(), inset = inset,
		insets = { math.max(0, rp.X), math.max(0, rp.Y), math.max(0, vp.X - rp.X - rs.X), math.max(0, vp.Y - rp.Y - rs.Y) },
	}
end

-- M15 W4: is the player on touch right now? UI.isTouch (a touch screen with no mouse), or the last pointing device
-- was a finger (PlaceAim.source: a touch laptop, Studio's device emulator). The key lines hide and the card sits above.
function Placement.touchNow(): boolean
	if UI.isTouch() then
		return true
	end
	local PA = optional("PlaceAim")
	return PA ~= nil and PA.source() == "touch"
end

-- M15 W3: the desktop key lines above the placing block: the keys that really work, one group per line. Top view: T
-- works while a ghost is out, while the session rests and in the Top view itself.
function Placement.keyHintText(): string
	local top = if Placement.plotView then "Walk view: T" else "Top view: T"
	if Footprint then
		return "Cancel: X, Backspace or right click\nRotate: R    Snap / Free move: G\n" .. top .. "    One step: arrow keys"
	end
	return "Cancel: X, Backspace or right click\nRotate: R\n" .. top .. "    One step: arrow keys"
end

-- The placing bar as one block, bottom-right of the safe area in every shape (Land.placingBar slots: Cancel / Store,
-- Snap-Free / Rotate, Place). Same block placing and moving. Returns true when it laid the bar out (Shared.Land present).
-- Re-frames an open Top view when the block's rectangle changed (scale / viewport / insets).
local function layoutBar(): boolean
	if not (bar and Land and type(Land.placingBar) == "function") then
		return false
	end
	local f = bar.frame
	local list = f:FindFirstChildOfClass("UIListLayout")
	if list then
		list:Destroy() -- explicit slots from here on
	end
	local _, slots = Land.placingBar(1000, 1000, nil, 1)
	local edge = Land.BAR_BLOCK.edge
	f.AnchorPoint = Vector2.new(1, 1)
	f.Position = UDim2.new(1, -edge, 1, -edge)
	f.Size = UDim2.fromOffset(slots.w, slots.h)
	local function put(obj: Instance?, s: any)
		if obj and obj:IsA("GuiObject") and s then
			obj.Position = UDim2.fromOffset(s.x, s.y)
		end
	end
	put(bar.cancel, slots.cancel)
	put(bar.store, slots.store)
	put(bar.mode, slots.mode)
	put(bar.rotate, slots.rotate)
	put(f:FindFirstChild("Place"), slots.place)
	-- the desktop key line sits right above the block (its own column: never over the gems' captions), one item per line
	local kh = bar.keyHint
	if kh then
		kh.Parent = f
		kh.AnchorPoint = Vector2.new(1, 1)
		kh.Position = UDim2.new(1, 0, 0, -4)
		kh.TextWrapped = true
		kh.TextXAlignment = Enum.TextXAlignment.Right
		kh.TextYAlignment = Enum.TextYAlignment.Bottom
		kh.Text = Placement.keyHintText()
		-- M15 FX3 (Q7b N5): a quiet dark backdrop just the size of the text (it was bare text in a 300 px box over the
		-- world): the lines read on any ground, and what stands beside them is no longer under an invisible box
		local tw = 0
		for _, line in string.split(kh.Text, "\n") do
			local okW, wpx = pcall(UI.textWidth, line, 14)
			tw = math.max(tw, if okW and type(wpx) == "number" then wpx else 8 * #line)
		end
		kh.Size = UDim2.fromOffset(math.ceil(tw) + 20, 58)
		kh.BackgroundColor3 = Color3.fromRGB(16, 22, 34)
		kh.BackgroundTransparency = 0.45
		if not kh:FindFirstChildOfClass("UICorner") then
			UI.new("UICorner", { CornerRadius = UDim.new(0, 8), Parent = kh })
			UI.new("UIPadding", { PaddingLeft = UDim.new(0, 10), PaddingRight = UDim.new(0, 10), PaddingBottom = UDim.new(0, 3), Parent = kh })
		end
	end
	local g = viewGeom()
	if g then
		local rect = Land.placingBar(g.w, g.h, g.insets, g.scale)
		local key = string.format("%.0f,%.0f,%.0f,%.0f", rect[1], rect[2], rect[3], rect[4])
		local changedRect = view.barKey ~= "" and key ~= view.barKey
		view.barRect, view.barKey = rect, key
		if changedRect and savedCamera then
			task.defer(function()
				if savedCamera and (Placement.active or Placement.plotView) then
					Placement.buildView(true)
				end
			end)
		end
	end
	return true
end
Placement.layoutBar = layoutBar

-- the computed plan for the current ghost (or the last ghost cell), nil = use the Land.camera tables
local function planView(): any
	if not (Land and type(Land.planView) == "function") then
		return nil
	end
	local g = viewGeom()
	if not g then
		return nil
	end
	local rect = view.barRect or Land.placingBar(g.w, g.h, g.insets, g.scale)
	local x0, x1, z0, z1 = Grid.unpackBounds(ownBounds())
	if not x0 then
		return nil
	end
	local a = Placement.active
	if a and type(a.cx) == "number" then
		view.fx, view.fz = math.floor(a.cx), math.floor(a.cz)
	end
	local ok, res = pcall(Land.planView, { w = g.w, h = g.h, insets = g.insets, bar = rect, fov = tonumber(Land.FOV) or 70 },
		{ x0 = x0, x1 = x1, z0 = z0, z1 = z1 }, view.fx, view.fz, view.window)
	if not ok then
		if not view.warned then
			view.warned = true
			warn("[HAC] Placement: Land.planView failed, using the camera tables: " .. tostring(res))
		end
		res = nil
	end
	if res then
		view.window = res.window
		res.geom = g
		res.bar = rect
	end
	view.plan = res
	return res
end

local function cameraFromPlan(plot: Model, p: any): (CFrame, number)
	local origin = World.plotOrigin(plot)
	local o, t = p.offset, p.target
	return CFrame.lookAt(origin:PointToWorldSpace(Vector3.new(o.x, o.y, o.z)), origin:PointToWorldSpace(Vector3.new(t.x, t.y, t.z))), p.fov
end

-- the pointer's candidate centre kept where it can be seen and tapped: follow = inside the framed window (the window
-- scrolls when the ghost reaches its edge, followPan); fit = its centre must project inside the free rectangle (never
-- under the bar or a gesture edge), else the ghost stays where it is. Projected with the PLAN's camera (pure maths),
-- so a camera ease in progress never rejects a cell.
local function viewClamp(cx: number, cz: number, a: any): (number, number)
	local p = view.plan
	if not (p and savedCamera) then
		return cx, cz
	end
	if p.mode == "follow" and p.window then
		local w = p.window
		return math.clamp(cx, w.x0 + 0.5, w.x1 + 0.5), math.clamp(cz, w.z0 + 0.5, w.z1 + 0.5)
	end
	local g, fr = p.geom, p.free
	if not (g and fr) then
		return cx, cz
	end
	local lp = poseLocal(cx, cz)
	local sx, sy = Land.projectPoint(p, g.w, g.h, lp.X, lp.Z)
	if sx == nil or sy == nil or sx < fr[1] or sx > fr[3] or sy < fr[2] or sy > fr[4] then
		return a.cx, a.cz
	end
	return cx, cz
end

-- follow mode: the ghost reached a window edge that can still scroll (or left the window by keys / moveTo): the
-- window re-centres on it and the camera eases there. Never moves the camera in fit mode or for an inner cell.
local function followPan()
	local p = view.plan
	if not (p and p.mode == "follow" and p.window and savedCamera and Placement.active) then
		return
	end
	local before = p.window
	local np = planView()
	if np and np.window and (np.window.x0 ~= before.x0 or np.window.z0 ~= before.z0 or np.window.x1 ~= before.x1 or np.window.z1 ~= before.z1) then
		local plot = World.ownPlot()
		if plot then
			local cf, fov = cameraFromPlan(plot, np)
			easeCamera(cf, nil, fov)
		end
	end
end

-- (CFrame, FieldOfView) of the Top view
local function buildViewTarget(plot: Model): (CFrame, number)
	-- plot-local (Floor.CFrame space): the camera hangs over the ENTRANCE side (local +Z = porch / street) and
	-- looks in, for any plot rotation. Land.camera(level, Tuning, portrait, Land.FOV) -> {offset, target, fov}
	-- (docs/GRID_NOTES.md section 4); the caller applies c.fov while the view is open and restores it on exit.
	-- Without Shared.Land: the shipped level-1 FieldOfView 70 offsets.
	local origin = World.plotOrigin(plot)
	local portrait = UI.isPortrait()
	local offset = if portrait then Vector3.new(0, 90, 86) else Vector3.new(0, 46, 40)
	local look = if portrait then Vector3.new(0, 0, 19) else Vector3.new(0, 0, 4)
	local fov = 70
	local level = landLevel()
	if Land then
		local ok, c = pcall(Land.camera, level, Tuning, portrait, Land.FOV)
		if ok and type(c) == "table" and type(c.offset) == "table" and type(c.target) == "table" then
			offset = Vector3.new(c.offset.x, c.offset.y, c.offset.z)
			look = Vector3.new(c.target.x, c.target.y, c.target.z)
			fov = if type(c.fov) == "number" then c.fov else 70
		end
	end
	viewLevel = level
	-- free-build pass: the computed view (real viewport, safe insets, bar block) wins over the tables
	local p = planView()
	if p then
		return cameraFromPlan(plot, p)
	end
	return CFrame.lookAt(origin:PointToWorldSpace(offset), origin:PointToWorldSpace(look)), fov
end

local leaving = nil -- the saved camera while the exit ease runs (re-entering then keeps the ORIGINAL saved camera)
function Placement.buildView(on: boolean)
	local cam = Workspace.CurrentCamera
	local plot = World.ownPlot()
	if on and plot then
		if not savedCamera then
			-- P2: also where the character stood (and which root it had), so the exit can tell it was moved meanwhile
			local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
			root = if root and root:IsA("BasePart") then root else nil
			savedCamera = leaving or { type = cam.CameraType, cf = cam.CFrame, fov = cam.FieldOfView, root = root, at = root and root.Position }
			leaving = nil
		end
		cam.CameraType = Enum.CameraType.Scriptable
		local cf, fov = buildViewTarget(plot)
		easeCamera(cf, nil, fov)
	elseif not on and savedCamera then
		local saved = savedCamera
		savedCamera = nil
		leaving = saved
		view.plan = nil -- the clamp / pan only apply while the view is open (the window is kept for the next entry)
		easeCamera(saved.cf, function()
			if leaving == saved then
				leaving = nil
				cam.CameraType = saved.type
				cam.FieldOfView = saved.fov or 70
				-- Comfort build P2 (X3 / N03 Visit race): the character was teleported (Visit) or respawned while the view
				-- was open or easing out. World's re-aim 0.15 s after the Visit reply found the camera still Scriptable and
				-- skipped, and the saved camera faces the OLD way: aim behind the character now that it is Custom again.
				local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
				if root and root:IsA("BasePart") and saved.type == Enum.CameraType.Custom and World.cameraBehindCharacter
					and (root ~= saved.root or not saved.at or (root.Position - saved.at).Magnitude > 4) then
					pcall(World.cameraBehindCharacter)
				end
			end
		end, saved.fov)
	end
end

local function cameraMode(): string
	if not savedCamera then
		return if camEasing then "leaving" else "normal"
	end
	return (if Placement.active then "build" else "plot") .. (if camEasing then "_easing" else "")
end

-- models -------------------------------------------------------------------------------------------------------
local GHOST_T = 0.35
local VALID_FILL, VALID_LINE = Color3.fromRGB(90, 220, 120), Color3.fromRGB(40, 140, 70)
local BLOCK_FILL, BLOCK_LINE = Color3.fromRGB(240, 80, 80), Color3.fromRGB(150, 30, 30)

-- the art scale the server renders this id at: a placed copy on the own plot, else worker 8's published function
-- (docs/GRID_NOTES.md; guarded: Grid.renderScale(id, kind) / Grid.artScale / Config.renderScale / Config.ART_SCALE), else 1
local function renderScale(kind: string, id: string): number
	local plot = World.ownPlot()
	if plot then
		for _, fname in { "Items", "Decor" } do
			local f = plot:FindFirstChild(fname)
			for _, m in (f and f:GetChildren()) or {} do
				if m:IsA("Model") and (m:GetAttribute("BuildingId") == id or m:GetAttribute("DecorId") == id) then
					local ok, s = pcall(m.GetScale, m)
					if ok and type(s) == "number" and s > 0 then
						return s
					end
				end
			end
		end
	end
	for _, fn in { (Grid :: any).renderScale, (Grid :: any).artScale, (Config :: any).renderScale } do
		if type(fn) == "function" then
			local ok, s = pcall(fn, id, kind)
			if ok and type(s) == "number" and s > 0 then
				return s
			end
		end
	end
	local n = tonumber((Config :: any).ART_SCALE)
	return if n and n > 0 then n else 1
end

-- a solid local copy of the art (Assets, or a placeholder block), turned like PlotService.facePorch, scaled like the
-- server's copy; every part anchored, CanCollide / CanQuery / CanTouch off; star-stage add-ons hidden
local function prepModel(m: Model, keepStages: boolean?)
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			if d:GetAttribute("HAC_T") == nil then
				d:SetAttribute("HAC_T", d.Transparency)
			end
			d.LocalTransparencyModifier = 0
		elseif d:IsA("BillboardGui") or d:IsA("Script") or d:IsA("LocalScript") or d:IsA("ProximityPrompt") or d:IsA("Highlight") then
			d:Destroy()
		end
	end
	-- star-stage add-ons (stage1_lights, stage2_flowers / stage2_extras, stage3_resident, with or without an <id>_ prefix):
	-- a BasePart on placeholders, a Model / Folder of parts on the Blender art. keepStages: a copy of a placed building
	-- (rotate in place) shows what the real one shows now
	if keepStages then
		return
	end
	for _, node in m:GetDescendants() do
		if string.find(string.lower(node.Name), "stage%d") then
			for _, p in (if node:IsA("BasePart") then { node } else node:GetDescendants()) do
				if p:IsA("BasePart") then
					p:SetAttribute("HAC_Stage", true)
					p.Transparency = 1
				end
			end
		end
	end
end

local function assetModel(kind: string, id: string): Model
	local folder = HAC:FindFirstChild("Assets") and HAC.Assets:FindFirstChild(if kind == "building" then "Buildings" else "Decor")
	local src = folder and folder:FindFirstChild(id)
	local m: Model
	if src then
		m = src:Clone()
		-- Blender art is modelled front = -Z; turn its pivot like PlotService.facePorch so the copy matches
		if m:GetAttribute("Placeholder") == false and m.PrimaryPart then
			m.PrimaryPart.PivotOffset = CFrame.Angles(0, math.pi, 0)
		end
	else
		m = Instance.new("Model")
		local p = Instance.new("Part")
		p.Name = "Root"
		p.Size = if kind == "building" then Vector3.new(6, 5, 6) else Vector3.new(3, 1, 3)
		p.Parent = m
		m.PrimaryPart = p
	end
	prepModel(m, kind ~= "building") -- M15 FX2: a decoration keeps its lit parts (always shown when placed; no Light inside)
	-- render scale: THE one hook (docs/GRID_NOTES.md section 4), once per clone, after the facePorch turn above and
	-- before the first PivotTo (callers pivot it). Same call as the server's PlotService.prepareModel, so the ghost /
	-- stand-in matches the real model. Without Grid.fitModel: the older guarded lookups (renderScale).
	if type((Grid :: any).fitModel) == "function" then
		-- (M15 FX1, W2's line: the id goes along as on the server, PlotService.prepareModel, so the factor never depends
		-- on the clone's Name; it matters for the no-template fallback model of an id with its own scale, or of `path`)
		local ok, err = pcall(Grid.fitModel, m, if kind == "building" then "building" else "decor", (Buildings.byId[id] or {} :: any).maxHeight,
			if kind == "building" then nil else id)
		if not ok then
			warn("[HAC] Placement: Grid.fitModel: " .. tostring(err))
		end
	else
		local s = renderScale(kind, id)
		if math.abs(s - 1) > 1e-3 then
			pcall(m.ScaleTo, m, s)
		end
	end
	return m
end

-- ghost look (transparent + one Highlight) on / off; the real colours stay either way
local function setGhostLook(m: Model, on: boolean)
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			local t0 = d:GetAttribute("HAC_T")
			t0 = if type(t0) == "number" then t0 else d.Transparency
			if d:GetAttribute("HAC_Stage") then
				d.Transparency = 1
			elseif on and t0 < 1 then
				d.Transparency = math.max(t0, GHOST_T)
			else
				d.Transparency = t0
			end
		end
	end
	-- QA-A bug 1: the ghost model's own Highlight is dropped. Its parts are at GHOST_T (transparent), so Roblox never
	-- drew it; the footprint companion's outline (seeThrough) now shows where the ghost is through buildings, and the
	-- budget keeps one more slot for neighbour outlines. (ghostHighlight stays nil; an old one is removed.)
	local h = m:FindFirstChild("HAC_GhostHighlight")
	if h then
		h:Destroy()
	end
	if m == ghost then
		ghostHighlight = nil
	end
end

-- Likes reach (free-build pass, lead follow-up): a faint ring of radius Joy.NEIGHBOR_DIST cells around the ghost's
-- logical centre, and an outline on every building Joy.preview lists as a neighbour (green = they like each other,
-- amber = one way, slate = neighbour that does not count it back / no like). Reduced motion: the ring is static; else
-- it breathes slowly (transparency 0.55 .. 0.75). Guarded: without Joy.preview nothing is drawn.
local reach = { ring = nil :: BasePart?, marks = {} :: { Instance }, conn = nil :: RBXScriptConnection? }
-- Highlights Placement has live now: the plate's and the ring's draw-through outlines (on their opaque companions),
-- neighbour marks (the ghost model's own Highlight is gone: QA-A bug 1)
local function liveHighlights(): number
	local n = #reach.marks
	if ghostHighlight and ghostHighlight.Parent then
		n += 1
	end
	for _, p in { ghostPlate, reach.ring } do
		if p and p:FindFirstChild("HAC_SeeThrough", true) then
			n += 1
		end
	end
	return n
end
-- R1: a draw-through outline (AlwaysOnTop) so the plate / ring show through tall buildings; static (no motion).
-- QA-A bug 1: Roblox draws no Highlight on a transparent part, so the Highlight sits on an OPAQUE companion
-- ("HAC_SeeThroughCore", a child of the visible part): same shape, a thin slab sunk inside the 1-stud plot floor (out
-- of sight; AlwaysOnTop still draws its outline over everything). Callers move it with the visible part (updateGhost
-- for the plate, reachShow for the ring), 0.35 studs below the floor top.
local function seeThrough(part: BasePart, fillT: number, outline: Color3): BasePart
	local core = Instance.new("Part")
	core.Name = "HAC_SeeThroughCore"
	core.Shape = part.Shape
	core.Anchored = true
	core.CanCollide = false
	core.CanQuery = false
	core.CanTouch = false
	core.CastShadow = false
	core.Material = Enum.Material.SmoothPlastic
	core.Color = outline
	core.Transparency = 0
	core.Size = part.Size
	core.CFrame = part.CFrame * CFrame.new(0, -1.5, 0) -- placed properly by alignCore (fix pass B)
	local h = Instance.new("Highlight")
	h.Name = "HAC_SeeThrough"
	h.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
	h.FillColor = outline
	h.FillTransparency = fillT
	h.OutlineColor = outline
	h.OutlineTransparency = 0
	h.Adornee = core
	h.Parent = core
	core.Parent = part
	return core
end
-- Fix pass B (A1, seen in Play): two AlwaysOnTop Highlights that overlap on screen share one mask and the NEARER
-- adornee wins per pixel, so the ring's disc (same depth, larger) hid the plate's outline completely. And a core that
-- pokes past the 1-stud floor (edge cells, off land: the ring reaches 1 cell further) showed as an opaque slab. So
-- each core sits `depth` studs below its floor-top pose, UNDER the baseplate (top y 0; floor top 1): plate 1.1, ring
-- 1.4 (deeper, so the plate wins inside the ring). It slides along the camera ray through the floor-top pose and is
-- scaled by the extra distance, so its outline still lands on the footprint on screen. stepGhost re-aligns it every
-- frame (the Build camera eases). cf / depth / size given = a new anchor; none = re-align to the current camera.
local coreAnchor: { [BasePart]: { cf: CFrame, depth: number, size: Vector3 } } = setmetatable({}, { __mode = "k" }) :: any
local function alignCore(core: BasePart, cf: CFrame?, depth: number?, size: Vector3?)
	local an = coreAnchor[core]
	if cf then
		an = { cf = cf, depth = depth or 1.1, size = size or core.Size }
		coreAnchor[core] = an
	end
	if not an then
		return
	end
	local pos, off, s = an.cf.Position, Vector3.new(0, -an.depth, 0), 1
	local cam = workspace.CurrentCamera
	if cam then
		local d = pos - cam.CFrame.Position
		local dist = d.Magnitude
		if dist > 1e-3 then
			-- M15 W3: the exact form. Seen from the camera, the footprint (on the floor top) and the core (depth studs
			-- lower) coincide when the core is the footprint scaled about the CAMERA by s = 1 + depth / h, h = the camera's
			-- height above the footprint. The old slide clamped the pitch at 0.25 (14 degrees): in the third-person camera
			-- the core then stayed inside the 1-stud floor and showed as an opaque slab wherever no floor covers it (a ghost
			-- over the land's edge, the Likes ring). Now it is under the ground at every pitch; with the camera less than
			-- 1.5 studs above the footprint (s would grow without bound) the core and its outline are hidden instead.
			local h = -d.Y
			if h < 1.5 then
				if core.Transparency ~= 1 then
					core.Transparency = 1
				end
				return
			end
			s = 1 + an.depth / h
			off = d * (s - 1)
		end
	end
	if core.Transparency ~= 0 then
		core.Transparency = 0
	end
	core.CFrame = an.cf.Rotation + (pos + off)
	-- the thin axis (the plate's Y, the ring cylinder's X) keeps its thickness, so the scaled core never rises out of
	-- the ground
	local sz = an.size
	local thin = math.min(sz.X, sz.Y, sz.Z)
	core.Size = Vector3.new(if sz.X == thin then sz.X else sz.X * s, if sz.Y == thin then sz.Y else sz.Y * s, if sz.Z == thin then sz.Z else sz.Z * s)
end
-- screen box {x0, y0, x1, y1} of a box (cf, size); nil when a corner is behind the camera
local function screenBox(cam: Camera, cf: CFrame, size: Vector3): { number }?
	local h = size / 2
	local r = nil
	for _, s in { { 1, 1, 1 }, { 1, 1, -1 }, { 1, -1, 1 }, { 1, -1, -1 }, { -1, 1, 1 }, { -1, 1, -1 }, { -1, -1, 1 }, { -1, -1, -1 } } do
		local v = cam:WorldToViewportPoint(cf:PointToWorldSpace(Vector3.new(h.X * s[1], h.Y * s[2], h.Z * s[3])))
		if v.Z <= 0 then
			return nil
		end
		r = if r then { math.min(r[1], v.X), math.min(r[2], v.Y), math.max(r[3], v.X), math.max(r[4], v.Y) } else { v.X, v.Y, v.X, v.Y }
	end
	return r
end
local function reachMarksClear()
	for _, h in reach.marks do
		h:Destroy()
	end
	table.clear(reach.marks)
end
local function reachClear()
	reachMarksClear()
	if reach.conn then
		reach.conn:Disconnect()
		reach.conn = nil
	end
	if reach.ring then
		reach.ring:Destroy()
		reach.ring = nil
	end
end
-- plot: own plot; cf: the ghost's logical pose CFrame; neighbours: Joy.preview(...).neighbors (nil = ring only)
local function reachShow(plot: Model, cf: CFrame, neighbours: { any }?)
	local radius = (tonumber((Joy :: any).NEIGHBOR_DIST) or 1.125) * cellStuds()
	local ring = reach.ring
	if not ring then
		local p = Instance.new("Part")
		p.Name = "HAC_LikesReach"
		p.Shape = Enum.PartType.Cylinder
		p.Anchored = true
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = false
		p.Material = Enum.Material.Neon
		p.Color = Color3.fromRGB(255, 214, 120)
		p.Transparency = 0.7
		p.Parent = fxFolder()
		seeThrough(p, 1, p.Color) -- outline only (QA-A bug 1: on an opaque sunk disc; the breathing stays on `p`)
		ring = p
		reach.ring = p
		if not reduced() then
			reach.conn = RunService.RenderStepped:Connect(function()
				if reach.ring then
					reach.ring.Transparency = 0.65 + 0.1 * math.sin(os.clock() * 2.4)
				end
			end)
		end
	end
	local r = ring :: BasePart
	r.Size = Vector3.new(0.06, radius * 2, radius * 2) -- cylinder axis = local X, laid flat below
	r.CFrame = CFrame.new(cf.Position + Vector3.new(0, 0.08, 0)) * CFrame.Angles(0, 0, math.pi / 2)
	local core = r:FindFirstChild("HAC_SeeThroughCore") :: BasePart?
	if core then
		-- the same disc, opaque, under the baseplate and deeper than the plate's (fix pass B: alignCore)
		alignCore(core, CFrame.new(cf.Position) * CFrame.Angles(0, 0, math.pi / 2), 1.4, r.Size)
	end
	reachMarksClear()
	-- fix pass B (A1, seen in Play): overlapping Highlights share one mask and the nearer adornee wins, so a neighbour
	-- outlined IN FRONT of the footprint cut the ghost's outline there. A neighbour whose screen box overlaps the
	-- footprint's (shrunk 2 px) is not outlined; the ghost's outline is never the one dropped.
	local cam = workspace.CurrentCamera
	local plateBox = if ghostPlate and cam then screenBox(cam, ghostPlate.CFrame, ghostPlate.Size) else nil
	for _, nb in neighbours or {} do
		local m = findModelAt(plot, nb.cx, nb.cz, nb.id)
		local mb = nil
		if m and plateBox and cam then
			if m:IsA("Model") then
				mb = screenBox(cam, m:GetBoundingBox())
			elseif m:IsA("BasePart") then
				mb = screenBox(cam, m.CFrame, m.Size)
			end
		end
		if m and plateBox and (not mb or (mb[1] < plateBox[3] - 2 and mb[3] > plateBox[1] + 2 and mb[2] < plateBox[4] - 2 and mb[4] > plateBox[2] + 2)) then
			qa.shed += 1 -- in front of the footprint on screen: the ghost's outline wins
		elseif m and liveHighlights() >= T.HIGHLIGHT_BUDGET then
			qa.shed += 1 -- over budget: neighbour outlines are shed first, never the ghost's own
		elseif m then
			local h = Instance.new("Highlight")
			h.Name = "HAC_LikesMark"
			h.FillTransparency = 1
			h.OutlineTransparency = 0.15
			h.OutlineColor = if nb.likes and nb.likedBy then Color3.fromRGB(90, 220, 120)
				elseif nb.likes or nb.likedBy then Color3.fromRGB(255, 190, 70)
				else Color3.fromRGB(150, 165, 190)
			h.DepthMode = Enum.HighlightDepthMode.Occluded
			h.Adornee = m
			h.Parent = m
			table.insert(reach.marks, h)
		end
	end
end

-- ghost --------------------------------------------------------------------------------------------------------------
local function closeMark()
	reachClear()
	local _ = optional("PlaceFeedback") and optional("PlaceFeedback").clear() -- M15 W5: rim, blocker tint off
	if ghostMark then
		ghostMark:Destroy() -- the pin goes with its frame (UI.pin drops dead frames)
		ghostMark = nil
	end
	if ghostPlate then
		ghostPlate:Destroy()
		ghostPlate = nil
	end
end

-- removes the ghost; `keepHidden` leaves a moved original hidden (a confirmed Move's job owns it now)
local function clearGhost(keepHidden: boolean?)
	if ghost then
		ghost:Destroy()
		ghost = nil
	end
	ghostHighlight = nil
	closeMark()
	World.hideLikes()
	if hiddenModel and not keepHidden then
		setLTM(hiddenModel, 0)
	end
	hiddenModel = nil
end

-- the control blocks on screen (placing block, select tray, Done, Undo) as viewport px {x0, y0, x1, y1}, grown by
-- `grow` px. AbsolutePosition is below the top-bar inset (also in the IgnoreGuiInset pin layer), so + inset everywhere.
local function controlRects(grow: number): { { number } }
	local out = {}
	local inset = Vector2.zero
	pcall(function()
		inset = GuiService:GetGuiInset()
	end)
	for _, o in { bar and bar.frame, selectBar and selectBar.frame, doneBar and doneBar.frame, undoBar and undoBar.frame,
		bar and bar.view and bar.view.frame } do -- M15 W3: + the Top view / Walk view button
		if o and o.Parent and o.Visible and o.AbsoluteSize.X > 0 then
			local p = o.AbsolutePosition + inset
			table.insert(out, { p.X - grow, p.Y - grow, p.X + o.AbsoluteSize.X + grow, p.Y + o.AbsoluteSize.Y + grow })
		end
	end
	return out
end

-- R1 flick: true when an input position (below the top-bar inset, as input.Position) lies in a control block grown by
-- `grow` px. A pure rect test, so it runs before any pose is applied on every move event.
local function nearControl(pos: Vector3 | Vector2, grow: number): boolean
	local inset = Vector2.zero
	pcall(function()
		inset = GuiService:GetGuiInset()
	end)
	local x, y = pos.X + inset.X, pos.Y + inset.Y
	for _, r in controlRects(grow) do
		if x >= r[1] and x <= r[3] and y >= r[2] and y <= r[4] then
			return true
		end
	end
	return false
end

local function rectsOverlap(r: { number }, x0: number, y0: number, x1: number, y1: number): boolean
	return x0 < r[3] and x1 > r[1] and y0 < r[4] and y1 > r[2]
end

-- R1 reason / "Fits" card: fully inside the safe area, never over the plate or a control. Desktop: below the plate
-- (porch side), flipped above when below does not fit; touch: always above (the thumb is below); neither: docked
-- top-centre of the safe area. Returns the card's top-left in pin-layer px (= viewport px) and keeps the rect for QA.
local function placeCard(plate: BasePart, sz: Vector2, view: Vector2): (number?, number?)
	local cam = Workspace.CurrentCamera
	local g = viewGeom()
	local ins = if g then g.insets else { 0, 0, 0, 0 }
	local F = { ins[1] + 4, ins[2] + 4, view.X - ins[3] - 4, view.Y - ins[4] - 4 }
	-- the plate's screen rect (its top face corners in front of the camera)
	local pr = nil
	local half = plate.Size / 2
	for _, s in { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } } do
		local v = cam:WorldToViewportPoint(plate.CFrame:PointToWorldSpace(Vector3.new(half.X * s[1], half.Y, half.Z * s[2])))
		if v.Z > 0 then
			pr = if pr then { math.min(pr[1], v.X), math.min(pr[2], v.Y), math.max(pr[3], v.X), math.max(pr[4], v.Y) } else { v.X, v.Y, v.X, v.Y }
		end
	end
	-- M15 W3: in the third-person camera the ghost MODEL stands up from the plate on screen, so "above the plate" was
	-- on the ghost itself (seen on the emulated phone: the card hid the building being placed). There the rect to keep
	-- clear is the plate plus the ghost model's screen box; the Top view keeps the plate alone.
	local third = savedCamera == nil
	if third and pr and ghost and ghost.Parent then
		local okB, cf, size = pcall(ghost.GetBoundingBox, ghost)
		local gb = if okB then screenBox(cam, cf, size) else nil
		if gb then
			pr = { math.min(pr[1], gb[1]), math.min(pr[2], gb[2]), math.max(pr[3], gb[3]), math.max(pr[4], gb[4]) }
		end
	end
	local ctl = controlRects(0)
	-- hard: never covered (controls, the ghost itself). M15 FX1 (RV5 N2, W5's open item 1, lead's L3): soft = left
	-- clear whenever another spot near the ghost exists: the tinted item the card NAMES (PlaceFeedback), in the
	-- third-person camera the avatar with the "City Lv" badge over its head, and the HUD's own pieces (the coach /
	-- toast line: UI.keepOutRects). Pass 1 keeps clear of both sets, pass 2 of the hard set only (as before FX1).
	local hard = controlRects(8)
	local khc = bar and bar.keyHint
	if khc and khc.Visible and khc.AbsoluteSize.X > 0 then
		-- M15 FX3 (N5): the desktop key lines now have a backdrop: the card never slides under them
		local ins2 = GuiService:GetGuiInset()
		local p0 = khc.AbsolutePosition + ins2
		table.insert(hard, { p0.X - 6, p0.Y - 6, p0.X + khc.AbsoluteSize.X + 6, p0.Y + khc.AbsoluteSize.Y + 6 })
	end
	if pr then
		table.insert(hard, { pr[1] - 4, pr[2] - 4, pr[3] + 4, pr[4] + 4 })
	end
	local soft: { { number } } = {}
	local PF = optional("PlaceFeedback")
	local bm: any = if PF and type(PF.tinted) == "function" then PF.tinted() else nil
	local blockerBox = nil
	if bm and bm.Parent then
		if bm:IsA("Model") then
			local okM, cf, size = pcall(bm.GetBoundingBox, bm)
			blockerBox = if okM then screenBox(cam, cf, size) else nil
		elseif bm:IsA("BasePart") then
			blockerBox = screenBox(cam, bm.CFrame, bm.Size)
		end
		if blockerBox then
			table.insert(soft, blockerBox)
		end
	end
	local PA = optional("PlaceAim")
	local avatar = if third and PA and type(PA.avatarBox) == "function" then PA.avatarBox(true) else nil
	if avatar then
		table.insert(soft, avatar)
	end
	for _, r in UI.keepOutRects() do
		table.insert(soft, { r[1] - 4, r[2] - 4, r[3] + 4, r[4] + 4 })
	end
	local obs = table.clone(hard)
	table.move(soft, 1, #soft, #obs + 1, obs)
	local function fits(x: number, y: number): boolean
		if x < F[1] or y < F[2] or x + sz.X > F[3] or y + sz.Y > F[4] then
			return false
		end
		for _, r in obs do
			if rectsOverlap(r, x, y, x + sz.X, y + sz.Y) then
				return false
			end
		end
		return true
	end
	local side, px, py, pass = "docked", nil, nil, 0
	for n = 1, (if #soft > 0 then 2 else 1) do
		if px or not pr then
			break
		end
		pass = n
		if n == 2 then
			obs = hard
		end
		local mid = math.clamp((pr[1] + pr[3]) / 2 - sz.X / 2, F[1], math.max(F[1], F[3] - sz.X))
		-- third person: above the ghost (sky and far land), else beside it, else below (the avatar stands there)
		local tries = if third then { "above", "right", "left", "below" } elseif Placement.touchNow() then { "above" } else { "below", "above" }
		for _, s in tries do
			local y = if s == "below" then pr[4] + 6 elseif s == "above" then pr[2] - 6 - sz.Y
				else math.clamp((pr[2] + pr[4]) / 2 - sz.Y / 2, F[2], math.max(F[2], F[4] - sz.Y))
			-- centred on the plate, else stepped left / right of whatever control it would cover
			local xs = { mid }
			if s == "right" then
				xs = { pr[3] + 10 }
			elseif s == "left" then
				xs = { pr[1] - 10 - sz.X }
			end
			if fits(xs[1], y) then
				side, px, py = s, xs[1], y
			end
			if not px and n == 1 and (s == "above" or s == "below") then
				-- FX1: in the ghost's own column the card may step over what is in its way (the house behind the ghost, the
				-- badge over the avatar's head), at most 150 px from the ghost, so it still reads as the ghost's card
				local yy = y
				for _ = 1, 4 do
					local hitR = nil
					for _, r in obs do
						if rectsOverlap(r, mid, yy, mid + sz.X, yy + sz.Y) then
							hitR = r
							break
						end
					end
					if not hitR then
						break
					end
					yy = if s == "above" then hitR[2] - 6 - sz.Y else hitR[4] + 6
				end
				if math.abs(yy - y) <= 150 and fits(mid, yy) then
					side, px, py = s, mid, yy
				end
			end
			if not px then
				-- stepped left / right of whatever it would cover: the step nearest the ghost's column first (FX1: the
				-- list order used to decide, which could carry the card across the screen)
				local more = {}
				for _, r in obs do
					table.insert(more, r[1] - sz.X)
					table.insert(more, r[3])
				end
				table.sort(more, function(p, q)
					return math.abs(p - mid) < math.abs(q - mid)
				end)
				-- (pass 1 keeps the card next to the ghost: a step further than that leaves the choice to the next side)
				local lim = if n == 1 and #soft > 0 then (pr[3] - pr[1]) / 2 + sz.X / 2 + 40 else math.huge
				for _, x in more do
					if math.abs(x - mid) <= lim and fits(x, y) then
						side, px, py = s, x, y
						break
					end
				end
			end
			if px then
				break
			end
		end
	end
	if not px then
		-- last resort: top-centre of the safe area (top-left / top-right when that would cover the plate)
		pass = 3
		local top = F[2]
		for _, x in { (F[1] + F[3]) / 2 - sz.X / 2, F[1], F[3] - sz.X } do
			if fits(x, top) then
				px = x
				break
			end
		end
		px, py = px or math.max(F[1], (F[1] + F[3]) / 2 - sz.X / 2), top
	end
	local x1, y1 = px + sz.X, py + sz.Y
	local overCtl = false
	for _, r in ctl do
		overCtl = overCtl or rectsOverlap(r, px, py, x1, y1)
	end
	qa.mark = {
		rect = { px, py, x1, y1 }, side = side, plate = pr or false, safe = F,
		onScreen = px >= 0 and py >= 0 and x1 <= view.X and y1 <= view.Y,
		inSafeArea = px >= F[1] - 0.5 and py >= F[2] - 0.5 and x1 <= F[3] + 0.5 and y1 <= F[4] + 0.5,
		overPlate = pr ~= nil and rectsOverlap(pr, px, py, x1, y1), overControl = overCtl,
		-- FX1: which pass placed it (1 = clear of the soft set too, 2 = hard set only, 0 = docked without a plate rect),
		-- and whether it covers the item it names or the avatar (with the badge over its head)
		pass = pass, blocker = blockerBox or false, avatar = avatar or false,
		overBlocker = blockerBox ~= nil and rectsOverlap(blockerBox, px, py, x1, y1),
		overAvatar = avatar ~= nil and rectsOverlap(avatar, px, py, x1, y1),
	}
	return px, py
end

-- the plate is the TRUE oriented footprint (Footprint.size w x d cells, turned by rot) on the logical pose
local function makeMarkAndPlate(a: any)
	local c = cellStuds()
	local w, d = sizeOf(a.kind, a.id)
	local plate = Instance.new("Part")
	plate.Name = "HAC_GhostPlate"
	plate.Anchored = true
	plate.CanCollide = false
	plate.CanQuery = false
	plate.CanTouch = false
	plate.CastShadow = false
	plate.Material = Enum.Material.SmoothPlastic
	plate.Transparency = 0.55
	plate.Size = Vector3.new(c * w, 0.12, c * d)
	local box = Instance.new("SelectionBox")
	box.Name = "Outline"
	box.Adornee = plate
	box.LineThickness = 0.14
	box.SurfaceTransparency = 1
	box.Parent = plate
	plate.Parent = fxFolder()
	-- R1: the footprint shows through tall buildings (QA-A bug 1: on the opaque sunk companion; colours follow updateGhost)
	seeThrough(plate, 0.85, VALID_FILL)
	ghostPlate = plate

	-- top-left anchored: placeCard owns the whole rect
	local mark = UI.new("Frame", { Name = "GhostMark", BackgroundTransparency = 1, AnchorPoint = Vector2.zero, Size = UDim2.fromOffset(176, 40) })
	local back = UI.new("Frame", { Name = "Plate", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.15, Size = UDim2.fromScale(1, 1), Parent = mark })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = back })
	UI.new("UIStroke", { Name = "Edge", Thickness = 3, Color = VALID_FILL, Parent = back })
	local okShape = UI.shape("check", 26, UI.familyColor("green"))
	okShape.Name = "Ok"
	okShape.Position = UDim2.fromOffset(8, 7)
	okShape.Parent = back
	local noShape = UI.shape("cross", 26, UI.familyColor("red"))
	noShape.Name = "No"
	noShape.Position = UDim2.fromOffset(8, 7)
	noShape.Visible = false
	noShape.Parent = back
	UI.label("Fits", 18, { Name = "Word", Position = UDim2.fromOffset(40, 0), Size = UDim2.new(1, -46, 0, 40), TextXAlignment = Enum.TextXAlignment.Left, Parent = back })
	UI.label("", 14, { Name = "Hint", Position = UDim2.fromOffset(10, 36), Size = UDim2.new(1, -20, 0, 20), TextXAlignment = Enum.TextXAlignment.Left, Visible = false, Parent = back })
	ghostMark = mark
	-- the mark follows the LOGICAL pose (the plate, never eased); placeCard picks below / above / docked every frame,
	-- also when the plate itself is off screen or under the bar (UI.pin `place`)
	UI.pin(mark, function(): Vector3?
		return if plate.Parent then plate.Position else nil
	end, 300, { group = "likes", priority = 2, place = function(sz: Vector2, view: Vector2): (number?, number?)
		local act = Placement.active
		if not plate.Parent or (act and act.unseen == true) then
			return nil -- (M15 FX4, Q7b N-R6: the ghost off screen in the walk view: no card clamped under the HUD)
		end
		return placeCard(plate, sz, view)
	end }) -- placed before any Likes bubble: neighbour bubbles never cover it
end

local function makeGhost(a: any)
	clearGhost()
	local m = assetModel(a.kind, a.id)
	m.Name = "HAC_Ghost"
	ghost = m
	setGhostLook(m, true)
	m.Parent = fxFolder()
	makeMarkAndPlate(a)
	-- appear at rest on the pose (the easing is for changes, not for the first frame)
	local tgt = poseLocal(a.cx, a.cz)
	vis.px, vis.pz, vis.vx, vis.vz = tgt.X, tgt.Z, 0, 0
	vis.ang, vis.va, vis.restKey = a.angTarget, 0, ""
	local plot = World.ownPlot()
	if plot then
		m:PivotTo(poseCFrame(plot, a.cx, a.cz, a.rot))
	end
	gridLines(true)
end

-- the moved item's origin (left out of layouts while it is in the hand)
local function moveSkip(a: any): (number?, number?)
	if a.mode == "move" then
		return a.fromCx, a.fromCz
	end
	return nil, nil
end

-- indices of the buildings that count as neighbours of items[index]: Footprint.neighbors (centre distance <= 1.125
-- cells, nearest first, at most 4), else the same rule here
local function neighborsOf(items: { any }, index: number): { number }
	if Footprint and type(Footprint.neighbors) == "function" then
		local ok, list = pcall(Footprint.neighbors, items, index)
		if ok and type(list) == "table" then
			return list
		end
	end
	local me = items[index]
	local found = {}
	for i, it in items do
		if i ~= index then
			local dist = math.sqrt((it.cx - me.cx) ^ 2 + (it.cz - me.cz) ^ 2)
			if dist <= 1.125 + 1e-6 then
				table.insert(found, { i = i, d = dist, cx = it.cx, cz = it.cz })
			end
		end
	end
	table.sort(found, function(p, q)
		if math.abs(p.d - q.d) > 1e-9 then
			return p.d < q.d
		elseif p.cx ~= q.cx then
			return p.cx < q.cx
		end
		return p.cz < q.cz
	end)
	local out = {}
	for k = 1, math.min(4, #found) do
		out[k] = found[k].i
	end
	return out
end

-- R1 hint cost: the layout only changes with state or the pending stand-ins, never with the ghost's pose. One stamp
-- names it (bumped on State.changed, plus the pending job seqs and the state table); layouts are cached per stamp.
local function layoutStamp(): string
	local sig = tostring(cache.stamp) .. tostring(State.state)
	for _, j in jobs do
		if j.state == "confirming" or j.state == "swapping" then
			sig ..= "," .. j.seq
		end
	end
	return sig
end

-- the ghost's layout (the moved item left out), computed once per ghost and stamp. Callers never mutate it.
local function ghostLayout(a: any): ({ any }, { any })
	local key = layoutStamp()
	if cache.a ~= a or cache.key ~= key or not cache.items then
		cache.a, cache.key = a, key
		cache.items, cache.decor = layout(moveSkip(a))
	end
	return cache.items, cache.decor
end

-- Neighbor Likes and income of the layout now (the hint's base side), once per stamp
local function baseTotals(): any
	local key = layoutStamp()
	if cache.baseKey ~= key or not cache.base then
		local base = itemsWith(nil)
		local okJ, res = pcall(Joy.compute, base)
		local rate = nil
		if Economy and type(Economy.ratePerMinute) == "function" then
			local okE, r = pcall(Economy.ratePerMinute, base, Buildings, Joy, Tuning)
			rate = if okE and type(r) == "number" then r else nil
		end
		cache.baseKey = key
		cache.base = { joy = if okJ and type(res) == "table" and type(res.total) == "number" then res.total else nil, rate = rate }
	end
	return cache.base
end

-- "+2 stars here  +4/min" for a building ghost on a free pose (Neighbor Likes and income change vs. the layout now).
-- `with`: the ghost's layout plus the ghost entry (built once by refreshHeavy); one Joy.compute serves both numbers.
local function hintFor(a: any, with: { any }?): string?
	if a.kind ~= "building" or not a.valid or not with then
		return nil
	end
	local base = baseTotals()
	local words = {}
	local okR, res = pcall(Joy.compute, with)
	if not (okR and type(res) == "table" and type(res.total) == "number") then
		return nil
	end
	local dj = if base.joy then res.total - base.joy else nil
	if type(dj) == "number" and dj ~= 0 then
		table.insert(words, (if dj > 0 then "+" else "") .. dj .. (if math.abs(dj) == 1 then " star here" else " stars here"))
	end
	if Economy and type(Economy.ratePerMinute) == "function" and base.rate then
		-- Economy computes Joy of `with` itself: hand it the result already computed
		local memo = setmetatable({ compute = function(list: any): any
			return if list == with then res else Joy.compute(list)
		end }, { __index = Joy })
		local okE, di = pcall(function()
			return Economy.ratePerMinute(with, Buildings, memo, Tuning) - base.rate
		end)
		if okE and type(di) == "number" then
			di = math.floor(di + 0.5)
			if di ~= 0 then
				table.insert(words, (if di > 0 then "+" else "-") .. UI.shortNumber(math.abs(di)) .. "/min") -- M13 (D11)
			end
		end
	end
	return if #words > 0 then table.concat(words, "  ") else nil
end

local function refreshBar()
	if not bar then
		return
	end
	local a = Placement.active
	-- M15 W3: the block stays up for the 0.15 s between two continuous ghosts (no flash)
	bar.frame.Visible = a ~= nil or Placement.pendingNext == true
	-- the Snap / Free toggle (hidden without Shared.Footprint); its caption names the CURRENT mode
	bar.mode.Visible = Placement.freeAvailable == true
	-- desktop: the key line and "Cancel (X)" on the cancel caption; touch / gamepad: plain "Cancel"
	local desktop = not Placement.touchNow() and UserInputService.KeyboardEnabled
		and not UserInputService:GetLastInputType().Name:match("^Gamepad")
	if bar.keyHint then
		bar.keyHint.Visible = desktop and (a ~= nil or Placement.pendingNext == true)
	end
	-- one word inside each control (lead ruling, QA 22 bug 13); the desktop keys are on the key line above the block
	-- "Snap" / "Free move" (never a bare "Free": the valid ghost mark says "Fits", so the two words never collide)
	local modeText = if poseMode() == "free" then "Free move" else "Snap"
	local w = bar.mode:FindFirstChild("Label", true)
	if w and w:IsA("TextLabel") and w.Text ~= modeText then
		w.Text = modeText
	end
	if a then
		bar.store.Visible = a.mode == "move"
		-- (M15 FX4, Q7b N-R7: greyed too while the ghost is off screen in the walk view, a.unseen: stepGhost)
		bar.placeOn.Root.Visible = a.valid == true and a.unseen ~= true
		bar.placeOff.Root.Visible = not bar.placeOn.Root.Visible
		-- re-centre: gems (Cancel, Rotate, Snap / Free, + Store when moving) + the Place button, 12 px apart
		if not layoutBar() then
			-- no Shared.Land: the old single row (Hud.layout keeps it bottom centre)
			local gems = 2 + (if bar.mode.Visible then 1 else 0) + (if a.mode == "move" then 1 else 0)
			bar.frame.Size = UDim2.fromOffset(88 * gems + 130 + 12 * gems, 59)
		end
	end
	local building = (Placement.session == true or Placement.plotView == true) and not Placement.blocked
	if doneBar then
		-- M15 W3: Done shows while the session rests (no ghost), in the normal camera and in the Top view alike
		doneBar.frame.Visible = a == nil and building and Placement.pendingNext ~= true
	end
	-- M15 W3: the Top view / Walk view button (the HUD's own My Plot button is hidden while the HUD is collapsed)
	local vb = bar.view
	if vb then
		local show = (a ~= nil or building or Placement.pendingNext == true) and not Placement.blocked
		if vb.frame.Visible ~= show then
			vb.frame.Visible = show
		end
		if show then
			local top = Placement.plotView == true
			if vb.top ~= top then
				vb.top = top
				vb.toTop.Root.Visible = not top
				vb.toWalk.Root.Visible = top
				if bar.keyHint then
					bar.keyHint.Text = Placement.keyHintText()
				end
			end
			Placement.layoutViewBar()
		end
	end
end

-- the card's shape + word + hint line (never colour alone); the hint is the last one refreshHeavy computed
local function markText(a: any)
	local back: any = ghostMark and ghostMark:FindFirstChild("Plate")
	if not back then
		return
	end
	local ok = a.valid == true
	local word = a.reason or "Fits"
	back.Ok.Visible = ok
	back.No.Visible = not ok
	back.Word.Text = word
	back.Edge.Color = if ok then VALID_FILL else BLOCK_FILL
	local hint = if ok then (a.hint or a.note) else a.note
	back.Hint.Text = hint or ""
	back.Hint.Visible = hint ~= nil
	local size = UDim2.fromOffset(math.clamp(56 + #word * 9, 176, 372), if hint then 60 else 40) -- M15 W5: 372 holds the longest blocker sentence (39 chars, 313 px)
	local gm: any = ghostMark
	if gm.Size ~= size then
		gm.Size = size
	end
end

local function updateGhost()
	local a = Placement.active
	local plot = World.ownPlot()
	if not a or not ghost or not plot then
		return
	end
	local t0 = os.clock()
	local ok, code, word, blocker = classify(a, nil, nil, nil, ghostLayout(a))
	-- M15 W6: a.blocker = what stands in the way (PlaceCheck / Footprint.check's third value; nil when it fits or for a
	-- reason without one): {kind = "building" | "decor", item = {id, cx, cz, rot, ...}} or {kind = "road", x, z}.
	-- markText (the card) runs below with it set; W5's feedback reads it from here.
	a.valid, a.reasonCode, a.reason, a.blocker = ok, code, word, blocker
	local fill = if ok then VALID_FILL else BLOCK_FILL
	local line = if ok then VALID_LINE else BLOCK_LINE
	if ghostPlate then
		-- the oriented footprint rectangle on the logical pose (never eased)
		local poseCf = poseCFrame(plot, a.cx, a.cz, a.rot)
		ghostPlate.CFrame = poseCf * CFrame.new(0, 0.07, 0)
		ghostPlate.Color = fill
		local box = ghostPlate:FindFirstChild("Outline")
		if box then
			(box :: SelectionBox).Color3 = line
		end
		-- QA-A bug 1: the opaque companion (true footprint, turned with the pose) sunk inside the floor; its Highlight
		-- outline is the footprint rectangle drawn over every building (bright green / red; the card's tick / cross and
		-- word tell valid from blocked without colour)
		local core: any = ghostPlate:FindFirstChild("HAC_SeeThroughCore")
		if core then
			alignCore(core, poseCf, 1.1, ghostPlate.Size) -- under the baseplate, on the footprint on screen (fix pass B)
			core.Color = fill
			local see: any = core:FindFirstChild("HAC_SeeThrough")
			if see then
				see.FillColor = fill
				see.OutlineColor = fill
			end
		end
		local _ = optional("PlaceFeedback") and optional("PlaceFeedback").update(a, ghostPlate) -- M15 W5: rim + tint on a.blocker
	end
	-- R1 pose log (QA, Studio only): every logical pose change, timestamped, while LocalPlayer.HAC_PoseLog is true
	local pk = a.cx .. "," .. a.cz .. "," .. a.rot
	if qa.logOn and pk ~= qa.lastPose and #qa.poseLog < 4000 then
		table.insert(qa.poseLog, { t = os.clock(), frame = qa.frame, kind = "pose", cx = a.cx, cz = a.cz, rot = a.rot, valid = ok, onControl = a.onControl == true,
			predicted = a.predicted == true })
	end
	qa.lastPose = pk
	markText(a)
	-- the hint, Likes bubbles and the reach ring follow once per frame (stepGhost -> refreshHeavy), only for a new pose
	cache.dirty = true
	qa.moveMs = (os.clock() - t0) * 1000
	refreshBar()
	changed:Fire()
end

-- once per frame at most (stepGhost; debugInfo flushes) and only when the pose, validity or layout changed: the
-- "+stars, +coins/min" hint, Likes bubbles for the ghost and its neighbours, the reach ring and neighbour outlines.
-- One layout (cached per stamp) and one cloned "with" list serve all of them.
local function refreshHeavy(a: any)
	cache.dirty = false
	local plot = World.ownPlot()
	if not (plot and ghost) then
		return
	end
	local key = a.cx .. "," .. a.cz .. "," .. a.rot .. "," .. tostring(a.valid) .. "|" .. layoutStamp()
	if cache.heavyA == a and cache.heavyKey == key then
		return
	end
	cache.heavyA, cache.heavyKey = a, key
	local ok = a.valid == true
	local with = nil
	if a.kind == "building" and ok then
		with = table.clone((ghostLayout(a)))
		table.insert(with, entryFor(a.kind, a.id, a.cx, a.cz, a.rot))
	end
	local h0 = os.clock()
	a.hint = hintFor(a, with)
	if with then
		qa.hintMs = (os.clock() - h0) * 1000 -- only real computes count (a blocked or decor ghost has no hint)
		qa.hintCount += 1
	end
	markText(a)
	-- Likes for the ghost and its neighbours (Footprint.neighbors)
	World.hideLikes()
	if with then
		local items = with
		World.showLikes("ghost", ghost.PrimaryPart or ghost, a.id, a.x, a.z, items, nil, nil, a.cx, a.cz)
		for _, i in neighborsOf(items, #items) do
			local it = items[i]
			local m = it and findModelAt(plot, it.cx, it.cz, it.id)
			if m then
				World.showLikes("nb_" .. i, m.PrimaryPart or m, it.id, it.x, it.z, items, nil, true, it.cx, it.cz)
			end
		end
		-- the reach ring + the neighbours Joy counts (lead follow-up 7)
		local prev = nil
		if type((Joy :: any).preview) == "function" then
			local okP, res = pcall((Joy :: any).preview, items, #items)
			prev = if okP and type(res) == "table" then res.neighbors else nil
		end
		reachShow(plot, poseCFrame(plot, a.cx, a.cz, a.rot), prev)
	elseif a.kind == "building" then
		reachShow(plot, poseCFrame(plot, a.cx, a.cz, a.rot), nil) -- blocked: the ring alone (where Likes would reach)
	else
		reachClear()
	end
	changed:Fire()
end

-- critically damped spring, closed form (no overshoot, frame-rate independent)
local function spring(x: number, v: number, target: number, omega: number, dt: number): (number, number)
	local d = x - target
	local e = math.exp(-omega * dt)
	local k = v + omega * d
	return target + (d + k * dt) * e, (v - omega * k * dt) * e
end

-- M15 FX4 (Q7b N-R7, N-R6): is the ghost's footprint centre (its logical pose, fresh: not last frame's) off the
-- screen in the walk view? Then Place is greyed and refuses (Placement.confirm: button, Enter, click, gamepad A alike)
-- and the ghost's card is hidden instead of clamped under the HUD. Never in the Top view.
function Placement.ghostUnseen(a: any?): boolean
	a = a or Placement.active
	local plot = World.ownPlot()
	local cam = Workspace.CurrentCamera
	if not (a and plot and cam) or savedCamera ~= nil or Placement.plotView == true then
		return false
	end
	local v = cam:WorldToViewportPoint(World.plotOrigin(plot):PointToWorldSpace(poseLocal(a.cx, a.cz)))
	local vp = cam.ViewportSize
	return v.Z <= 0 or v.X < 0 or v.Y < 0 or v.X > vp.X or v.Y > vp.Y
end

local function stepGhost(dt: number)
	qa.frame += 1
	local a = Placement.active
	local g = ghost
	if not (a and g and g.Parent) then
		return
	end
	local plot = World.ownPlot()
	if not plot then
		return
	end
	local unseen = Placement.ghostUnseen(a)
	if (a.unseen == true) ~= unseen then
		a.unseen = unseen -- FX4: Place greys / comes back (refreshBar) as the camera turns
		refreshBar()
	end
	if cache.dirty then
		refreshHeavy(a)
	end
	for core in coreAnchor do -- the see-through companions follow the (easing) camera (fix pass B)
		if core.Parent then
			alignCore(core)
		end
	end
	local tgt = poseLocal(a.cx, a.cz)
	if reduced() then
		vis.px, vis.pz, vis.vx, vis.vz = tgt.X, tgt.Z, 0, 0
		vis.ang, vis.va = a.angTarget, 0
	else
		dt = math.clamp(dt, 0, 0.1)
		vis.px, vis.vx = spring(vis.px, vis.vx, tgt.X, T.SNAP_OMEGA, dt)
		vis.pz, vis.vz = spring(vis.pz, vis.vz, tgt.Z, T.SNAP_OMEGA, dt)
		vis.ang, vis.va = spring(vis.ang, vis.va, a.angTarget, T.ROT_OMEGA, dt)
	end
	local atRest = math.abs(vis.px - tgt.X) < 0.01 and math.abs(vis.pz - tgt.Z) < 0.01 and math.abs(vis.ang - a.angTarget) < 0.002
		and math.abs(vis.vx) + math.abs(vis.vz) < 0.05 and math.abs(vis.va) < 0.02
	if atRest then
		local key = a.cx .. "," .. a.cz .. "," .. a.rot
		if vis.restKey ~= key then
			-- exact pose (no float drift); the eased angle is renormalised to rot degrees
			vis.px, vis.pz, vis.vx, vis.vz, vis.va = tgt.X, tgt.Z, 0, 0, 0
			a.angTarget = math.rad(a.rot)
			vis.ang = a.angTarget
			vis.restKey = key
			g:PivotTo(poseCFrame(plot, a.cx, a.cz, a.rot))
		end
	else
		vis.restKey = ""
		g:PivotTo(World.plotOrigin(plot) * CFrame.new(vis.px, tgt.Y, vis.pz) * CFrame.Angles(0, vis.ang, 0))
		if qa.logOn and #qa.poseLog < 4000 then
			-- the eased model this frame (plot-local studs), so QA sees the visual excursion as well as the logical pose
			table.insert(qa.poseLog, { t = os.clock(), frame = qa.frame, kind = "visual", px = vis.px, pz = vis.pz, angle = vis.ang,
				predicted = a.predicted == true })
		end
	end
end

-- pointer -> pose ------------------------------------------------------------------------------------------------
-- plot-local point under a screen position (input.Position space): the Floor / Land strips, else the floor plane
local function pointerLocal(screenPos: Vector3 | Vector2): Vector3?
	local plot = World.ownPlot()
	local floor = plot and plot:FindFirstChild("Floor")
	if not floor then
		return nil
	end
	local origin = World.plotOrigin(plot)
	local cam = Workspace.CurrentCamera
	local ray = cam:ScreenPointToRay(screenPos.X, screenPos.Y)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	local targets: { Instance } = { floor }
	local land = plot:FindFirstChild("Land")
	if land then
		table.insert(targets, land)
	end
	params.FilterDescendantsInstances = targets
	local hit = Workspace:Raycast(ray.Origin, ray.Direction * 1000, params)
	if hit then
		return origin:PointToObjectSpace(hit.Position)
	end
	local o = origin:PointToObjectSpace(ray.Origin)
	local d = origin:VectorToObjectSpace(ray.Direction)
	if d.Y > -1e-4 then
		return nil
	end
	local t = -o.Y / d.Y
	return if t < 2000 then o + d * t else nil
end

-- centre under a plot-local point in the current pose mode. Snap: the cell under it, with hysteresis (stay on the
-- current cell until 15% of a cell past its edge). Free: the nearest 1/16 lattice point (Footprint.quantize), with
-- hysteresis (stay until 0.15 of a step past the midpoint). Clamped to one cell around everything land can reach.
local function poseFromLocal(lp: Vector3, a: any, hysteresis: boolean): (number, number)
	local c = cellStuds()
	local ux, uz = (lp.X + Grid.HALF) / c, (lp.Z + Grid.HALF) / c
	local cx, cz
	if poseMode() == "snap" then
		-- M15 W6: the item's slot under the point (a building / the path: the cell), hysteresis per slot: stay while the
		-- point is within (0.5 + HYSTERESIS) slots of the current centre (for a whole cell exactly the old rule)
		local sx, _, sz = stepOf("snap", a)
		cx, cz = quantize(ux, uz, a.rot, "snap", a)
		if hysteresis and a.cx and a.cz then
			local h = T.HYSTERESIS
			if math.abs(ux - a.cx) < sx * (0.5 + h) then
				cx = a.cx
			end
			if math.abs(uz - a.cz) < sz * (0.5 + h) then
				cz = a.cz
			end
		end
	else
		cx, cz = quantize(ux, uz, a.rot, "free")
		if hysteresis then
			local band = stepOf("free") * (0.5 + T.HYSTERESIS)
			if math.abs(ux - a.cx) < band then
				cx = a.cx
			end
			if math.abs(uz - a.cz) < band then
				cz = a.cz
			end
		end
	end
	local x0, x1, z0, z1 = Grid.unpackBounds(maxBounds())
	if x0 then
		cx = math.clamp(cx, x0 - 0.5, x1 + 1.5)
		cz = math.clamp(cz, z0 - 0.5, z1 + 1.5)
	end
	return cx, cz
end

-- the ghost's logical centre (rotation untouched: moving never turns, turning never moves). `deliberate` (keys, hooks,
-- the snap back to the aimed pose) counts as rested at once; a pointer-led pose only once held T.REST (aimed pose).
local function setPose(cx: number, cz: number, deliberate: boolean?)
	local a = Placement.active
	if a and not samePose(cx, cz, a.cx, a.cz) then
		local now = os.clock()
		if now - (a.poseAt or 0) >= T.REST then
			a.restCx, a.restCz = a.cx, a.cz -- the pose being left was held: it was aimed
		end
		a.poseAt = if deliberate then 0 else now
		a.cx, a.cz = cx, cz
		a.x, a.z = math.floor(cx), math.floor(cz)
		a.note = nil
		updateGhost()
		followPan() -- follow view: scroll the window when the ghost reaches its edge (no-op in fit mode)
	end
end

-- M13P2 B54 (RoadPaint): the whole cell under a screen position (input.Position space), the same pointer ray
function Placement.pointerCell(screenPos: Vector3 | Vector2): (number?, number?)
	local lp = pointerLocal(screenPos)
	if not lp then
		return nil, nil
	end
	local c = cellStuds()
	return math.floor((lp.X + Grid.HALF) / c), math.floor((lp.Z + Grid.HALF) / c)
end

local function followScreen(pos: Vector3 | Vector2, hysteresis: boolean)
	local a = Placement.active
	if not a then
		return
	end
	local lp = pointerLocal(pos)
	if not savedCamera then
		-- M15 W3: the normal camera: the aim point never lies beyond the reach limit (a grazing ray, or one that misses
		-- the ground, gives the nearest reachable point in its direction: PlaceAim.reachLocal). Not in the Top view.
		local PA = optional("PlaceAim")
		if PA then
			lp = PA.reachLocal(lp, pos)
		end
	end
	if not lp then
		return
	end
	local cx, cz = poseFromLocal(lp, a, hysteresis)
	cx, cz = viewClamp(cx, cz, a) -- never under the bar / off the framed area (free-build pass, worker 05)
	setPose(cx, cz)
end

local function ghostScreenPos(): Vector2?
	if not ghostPlate then
		return nil
	end
	local p, on = Workspace.CurrentCamera:WorldToScreenPoint(ghostPlate.Position)
	return if on then Vector2.new(p.X, p.Y) else nil
end

-- the pointer reached a control (or its margin): the ghost stays; once per visit it goes back to the last AIMED pose
-- when the current one was only swept through (held < T.REST): the safety net behind the margin
local function holdAtControl(a: any)
	if not a.onControl then
		a.onControl = true
		if os.clock() - (a.poseAt or 0) < T.REST and a.restCx then
			setPose(a.restCx, a.restCz, true)
		end
	end
end

-- stand-ins (optimistic confirm) ----------------------------------------------------------------------------------
local function animate(duration: number, step: (number) -> (), done: (() -> ())?)
	local t0 = os.clock()
	local conn
	conn = RunService.RenderStepped:Connect(function()
		local k = math.min(1, (os.clock() - t0) / duration)
		local ok, err = pcall(step, k)
		if not ok then
			warn("[HAC] Placement animate: " .. tostring(err))
			k = 1
		end
		if k >= 1 then
			conn:Disconnect()
			if done then
				done()
			end
		end
	end)
end

local function trimJobs()
	local finished = 0
	for i = #jobs, 1, -1 do
		local s = jobs[i].state
		if s == "settled" or s == "refused" then
			finished += 1
			if finished > 8 then
				table.remove(jobs, i)
			end
		end
	end
end

local function rarityOf(kind: string, id: string): string
	local b = kind == "building" and Buildings.byId[id]
	return if b and b.rarity then b.rarity else "Common"
end

-- squash-and-settle of the stand-in (built in: drop 0.6 studs, then a damped scale pulse; nothing under reduced motion)
-- + Fx "place_settle" (dust ring; worker 10) + a soft landing sound
local function settle(job: any)
	local m = job.model
	local base = job.cf
	m:PivotTo(if reduced() then base else base * CFrame.new(0, T.SETTLE_DROP, 0))
	playSfx("building_land", { family = job.family, rarity = job.rarity, scale = 0.5 })
	playFx("place_settle", base, { model = m, rarity = job.rarity, family = job.family, kind = job.kind, footprint = cellStuds(), squashed = true })
	if reduced() then
		return
	end
	local okS, s0 = pcall(m.GetScale, m)
	job.settling = true
	animate(T.SETTLE, function(k)
		if not m.Parent then
			return
		end
		local y, s = 0, 1
		if k < 0.4 then
			local u = k / 0.4
			y = T.SETTLE_DROP * (1 - u * u)
		else
			local u = (k - 0.4) / 0.6
			s = 1 - 0.06 * math.sin(u * math.pi * 2) * (1 - u) -- squash first, then a small rebound
		end
		if k >= 1 then
			y, s = 0, 1
		end
		if okS then
			m:ScaleTo(s0 * s)
		end
		m:PivotTo(base * CFrame.new(0, y, 0))
	end, function()
		job.settling = false
	end)
end

local function realModelFor(job: any): Model?
	-- same id, same exact pose (pivot centre and rotation)
	local m = findModelAt(World.ownPlot(), job.cx, job.cz, job.id, job.rot)
	if m and m:FindFirstChildWhichIsA("BasePart", true) then
		return m
	end
	return nil
end

-- state already shows the request's result (a lost reply that was applied)
local function occupantMatches(job: any): boolean
	local _, entry = State.itemAt(job.cx, job.cz)
	if not (entry and entry.id == job.id) then
		return false
	end
	local _, _, rot = State.poseOf(entry)
	if normRot(rot or 0) ~= normRot(job.rot) then
		return false
	end
	if job.action == "Move" and not samePose(job.cx, job.cz, job.fromCx, job.fromCz) then
		return State.itemAt(job.fromCx, job.fromCz) == nil
	end
	return true
end

-- first time this id is placed (Common..Legendary; Mythic / Celestial play their signature through World):
-- the server's city_xp event carries `first = true` once worker 4 adds it; until then gained >= the first-place XP
-- for the rarity on an id this session never saw placed counts (docs/PLACEMENT_NOTES.md section 7)
local seenPlaced: { [string]: boolean } = {}
local function firstPlaceFx(job: any, reply: any)
	-- World.onPlaceReply owns the first-placement effect (server `first_place` event); playing it here too doubled it
	if true then
		return
	end
	if job.action ~= "Place" or job.kind ~= "building" then
		return
	end
	local rarity = job.rarity
	if rarity == "Mythic" or rarity == "Celestial" then
		return
	end
	local events = type(reply.result) == "table" and reply.result.events or reply.events
	local first = false
	for _, e in (type(events) == "table" and events) or {} do
		if type(e) == "table" and (e.kind == "first_place" or e.kind == "city_xp") then
			if e.first == true or e.firstPlace == true or e.kind == "first_place" then
				first = true
			elseif e.first == nil and e.firstPlace == nil and not seenPlaced[job.id] then
				local CityLevel = Shared:FindFirstChild("CityLevel")
				local okC, CL = pcall(require, CityLevel)
				local need = okC and type(CL) == "table" and type(CL.XP) == "table" and type(CL.XP.FIRST_PLACE) == "table"
					and tonumber(CL.XP.FIRST_PLACE[rarity]) or 10
				first = (tonumber(e.gained) or 0) >= need
			end
		end
	end
	seenPlaced[job.id] = true
	if not first then
		return
	end
	local key = if rarity == "Uncommon" then "common" else string.lower(rarity)
	local opts = { rarity = rarity, family = job.family, id = job.id }
	if not playFx("place_first_" .. key, job.cf, opts) then
		playFx("place_first_" .. rarity, job.cf, opts)
	end
end

local beginFrom -- forward

-- the stand-in goes the frame the real model exists (held hidden until the settle ends, so nothing pops)
local function swap(job: any)
	job.state = "swapping"
	task.spawn(function()
		local t0 = os.clock()
		local real: Model? = nil
		while os.clock() - t0 < T.SWAP_TIMEOUT do
			real = realModelFor(job)
			if real then
				break
			end
			RunService.Heartbeat:Wait()
		end
		local sig = job.kind == "building" and Buildings.byId[job.id] and Buildings.byId[job.id].signature ~= nil
		if real and job.settling and not sig then
			-- a signature building's real model belongs to Signature (it hides / rebuilds it): never touch its LTM
			if real ~= job.hidden then
				setLTM(real, 1)
			end
			local t1 = os.clock()
			while job.settling and os.clock() - t1 < 0.5 do
				RunService.Heartbeat:Wait()
			end
			if real.Parent and real ~= job.hidden then
				setLTM(real, 0)
			end
		end
		if job.hidden then
			setLTM(job.hidden, 0) -- a rotate in place keeps the same instance; a move's old model is gone anyway
		end
		if job.model then
			job.model:Destroy()
		end
		job.state = "settled"
		job.settledAt = os.clock()
		job.realFound = real ~= nil
		if real and job.kind == "building" and not job.rotateOnly then
			World.flashAt(job.x, job.z, 2.5, job.cx, job.cz)
		end
		trimJobs()
		changed:Fire()
	end)
end

local function refuse(job: any, err: string?)
	job.state = "refused"
	job.err = err or "network"
	job.settledAt = os.clock()
	local words = State.friendly(err)
	if job.undo then
		-- R2: a refused Undo changes nothing (its stand-in goes, the real model shows again) and says so plainly
		local code = job.err
		words = if code == "overlap" or code == "occupied" or code == "road" then Placement.UNDO_WORDS.blocked else Placement.UNDO_WORDS.other
		qa.undoRefused += 1
		qa.undoLast = "refused:" .. tostring(code)
	end
	say(words)
	local function finish()
		if job.model then
			job.model:Destroy()
			job.model = nil
		end
		local act = Placement.active
		local canLift = not job.rotateOnly and not job.store and not job.undo and not Placement.blocked
			and job.err ~= "wrong_item" -- another building stands at the from-pose now: no ghost of it (QA-A bug 2)
			and (act == nil or (act.mode == "place" and not act.touched))
		if canLift then
			-- back into the ghost at the same cell and rotation, the reason on the mark; nothing was spent
			beginFrom(job, words)
		elseif job.hidden then
			setLTM(job.hidden, 0)
		end
		trimJobs()
		changed:Fire()
	end
	local m = job.model
	if m and m.Parent and not reduced() then
		animate(T.LIFT, function(k)
			if m.Parent then
				m:PivotTo(job.cf * CFrame.new(0, 1.2 * (1 - (1 - k) ^ 2), 0))
			end
		end, finish)
	else
		finish()
	end
end

local function send(job: any)
	-- the free form for every pose (a snapped pose is saved as legacy by the server); the legacy cell form only when
	-- Shared.Footprint is missing (then the server most likely has no free-pose handler either)
	local payload
	if not Footprint then
		if job.action == "Move" then
			payload = { fromX = job.fromX, fromZ = job.fromZ, x = job.x, z = job.z, r = job.r }
		else
			payload = { kind = job.kind, id = job.id, x = job.x, z = job.z, r = job.r }
		end
	elseif job.action == "Move" then
		payload = { fromCx = job.fromCx, fromCz = job.fromCz, cx = job.cx, cz = job.cz, rot = job.rot }
	else
		payload = { kind = job.kind, id = job.id, cx = job.cx, cz = job.cz, rot = job.rot }
	end
	if job.action == "Move" then
		-- QA-A bug 2: every Move (move, turn in place, Undo) names the item; the server refuses `wrong_item` when a
		-- different building now stands at the from-pose
		payload.id, payload.kind = job.id, job.kind
	end
	job.sentAt = os.clock()
	-- one request per placement: a unique key, so continuous placing never waits on (or is "busy" for) the last one
	local reply = State.request(job.action, payload, "place#" .. job.seq)
	job.repliedAt = os.clock()
	if not reply.ok and reply.err == "network" then
		-- a lost reply may still have been applied: trust the next state push for a moment
		local t0 = os.clock()
		while os.clock() - t0 < T.LOST_REPLY_WAIT do
			if occupantMatches(job) then
				reply = { ok = true, recovered = true, result = { events = {} } }
				break
			end
			task.wait(0.1)
		end
	end
	job.reply = reply
	if reply.ok then
		pcall(World.onPlaceReply, reply, job.a) -- THE routing call (docs/SIGNATURES.md); duplicates are harmless
		if Placement.onPlaced then
			local ok, e = pcall(Placement.onPlaced, job.a, reply)
			if not ok then
				warn("[HAC] Placement.onPlaced: " .. tostring(e))
			end
		end
		firstPlaceFx(job, reply)
		if job.undo then
			qa.undoLast = "ok"
		elseif job.action == "Move" and job.seq == qa.undoSeq and job.rot0 ~= nil and job.fromCx and job.fromCz then
			-- R2: the NEWEST layout action succeeded: it fills the one Undo slot (an older reply arriving late never does).
			-- Item id + both exact poses only, never a model reference.
			Placement.showUndo({
				action = if job.rotateOnly then "turn" else "move", kind = job.kind, id = job.id,
				from = { cx = job.fromCx, cz = job.fromCz, rot = normRot(job.rot0) },
				to = { cx = job.cx, cz = job.cz, rot = normRot(job.rot) },
			})
		end
		swap(job)
	else
		-- the Footprint reason when the server sent one (legacy codes otherwise); same words as the ghost mark
		local reason = type(reply.result) == "table" and type(reply.result.reason) == "string" and reply.result.reason or nil
		refuse(job, reason or reply.err)
	end
end

local function newJob(fields: any): any
	jobSeq += 1
	local job = fields
	job.seq = jobSeq
	job.state = "confirming"
	job.createdAt = os.clock()
	-- the pose (cx, cz, rot) is the truth; legacy x / z / r (and fromX / fromZ) follow it for old readers
	job.x, job.z, job.r = legacyOf(job.cx, job.cz, job.rot)
	if job.fromCx then
		job.fromX, job.fromZ = math.floor(job.fromCx), math.floor(job.fromCz)
	end
	local b = job.kind == "building" and Buildings.byId[job.id]
	job.rarity = rarityOf(job.kind, job.id)
	job.family = b and b.family or nil
	table.insert(jobs, job)
	-- R2: every layout request (Place, Move, turn, Undo) clears the Undo slot BEFORE it is sent (callers send after
	-- newJob), so a late Undo tap can never act on a stale record; only this newest request may fill it again
	Placement.clearUndo(if job.undo then nil else "newer")
	qa.undoSeq = job.seq
	return job
end

-- input bindings while a ghost is out ------------------------------------------------------------------------------
local ACTIONS = { "HAC_PlaceRotate", "HAC_PlaceCancel", "HAC_PlaceConfirm", "HAC_PlaceStep", "HAC_PlaceMode", "HAC_PlaceTouch" }
local keysBound = false

local function onAction(name: string, st: Enum.UserInputState, input: InputObject): Enum.ContextActionResult
	if name == "HAC_PlaceTouch" then
		-- M15 W4: a touch that begins on the ghost is sunk here (the camera never sees it) and carries the ghost; every
		-- other touch passes on to the camera, the thumbstick and the buttons. Every state of the touch comes here.
		local PA = optional("PlaceAim")
		return if PA then PA.touchAction(st, input) else Enum.ContextActionResult.Pass
	end
	if st ~= Enum.UserInputState.Begin or not Placement.active then
		return Enum.ContextActionResult.Pass
	end
	if name == "HAC_PlaceRotate" then
		local back = input.KeyCode == Enum.KeyCode.ButtonL1 or UserInputService:IsKeyDown(Enum.KeyCode.LeftShift)
			or UserInputService:IsKeyDown(Enum.KeyCode.RightShift)
		Placement.rotate(if back then -1 else 1)
	elseif name == "HAC_PlaceCancel" then
		Placement.cancel()
	elseif name == "HAC_PlaceConfirm" then
		Placement.confirm()
	elseif name == "HAC_PlaceMode" then
		Placement.toggleMode()
	elseif name == "HAC_PlaceStep" then
		-- M15 W3: camera-relative (Placement.nudgeScreen): "up" moves the ghost away from the camera along the nearer
		-- grid axis, "right" to the camera's right. In the Top view (it looks from the porch side inward) that is the old
		-- mapping: screen up = -Z, screen right = +X. One step of the mode: a whole cell (Snap) or a 1/16-cell nudge (Free)
		local k = input.KeyCode
		local sx = if k == Enum.KeyCode.DPadRight or k == Enum.KeyCode.Right then 1 elseif k == Enum.KeyCode.DPadLeft or k == Enum.KeyCode.Left then -1 else 0
		local sy = if k == Enum.KeyCode.DPadUp or k == Enum.KeyCode.Up then 1 elseif k == Enum.KeyCode.DPadDown or k == Enum.KeyCode.Down then -1 else 0
		Placement.nudgeScreen(sx, sy)
	end
	return Enum.ContextActionResult.Sink
end

local function bindKeys(on: boolean)
	if on == keysBound then
		return
	end
	keysBound = on
	if on then
		local prio = Enum.ContextActionPriority.High.Value + 10
		local function bind(name: string, ...)
			local ok, err = pcall(ContextActionService.BindActionAtPriority, ContextActionService, name, onAction, false, prio, ...)
			if not ok then
				warn("[HAC] Placement bind " .. name .. ": " .. tostring(err))
			end
		end
		bind("HAC_PlaceRotate", Enum.KeyCode.R, Enum.KeyCode.ButtonR1, Enum.KeyCode.ButtonL1)
		-- Esc is left to Roblox (it opens the Roblox menu and cannot be taken reliably): X, Backspace, right click and
		-- gamepad B cancel; the bar's key line names them on desktop
		bind("HAC_PlaceCancel", Enum.KeyCode.X, Enum.KeyCode.Backspace, Enum.KeyCode.ButtonB)
		bind("HAC_PlaceConfirm", Enum.KeyCode.Return, Enum.KeyCode.KeypadEnter, Enum.KeyCode.ButtonA)
		bind("HAC_PlaceStep", Enum.KeyCode.DPadUp, Enum.KeyCode.DPadDown, Enum.KeyCode.DPadLeft, Enum.KeyCode.DPadRight,
			Enum.KeyCode.Up, Enum.KeyCode.Down, Enum.KeyCode.Left, Enum.KeyCode.Right)
		if Footprint then
			-- Snap / Free toggle: G on a keyboard, Y on a gamepad
			bind("HAC_PlaceMode", Enum.KeyCode.G, Enum.KeyCode.ButtonY)
		end
		-- M15 W4: touches, above the default controls (the dynamic thumbstick binds Touch at High): PlaceAim.touchAction
		-- sinks only a touch that begins on the ghost. The left stick (Thumbstick1) is bound by none of these, so a
		-- gamepad still walks; ButtonA is Place here (jumping is off while a ghost is out anyway).
		local okT, errT = pcall(ContextActionService.BindActionAtPriority, ContextActionService, "HAC_PlaceTouch", onAction, false, prio + 10, Enum.UserInputType.Touch)
		if not okT then
			warn("[HAC] Placement bind HAC_PlaceTouch: " .. tostring(errT))
		end
	else
		for _, n in ACTIONS do
			ContextActionService:UnbindAction(n)
		end
		local PA = optional("PlaceAim")
		if PA then
			PA.touchReset()
		end
	end
end

-- selection action bar (pinned near the building) ------------------------------------------------------------------
local function closeSelectBar()
	local _ = optional("PlaceFeedback") and optional("PlaceFeedback").select(nil) -- M15 FX3 (S3): the outline goes with the tray
	if selectBar then
		selectBar.frame:Destroy()
		selectBar = nil
		Placement.selectBar = nil
		if undoBar then
			undoBar.frame.Position = Placement.undoPosition() -- FX3 (S4): back above the Inventory button
		end
	end
end

local function openSelectBar()
	closeSelectBar()
	local sel = Placement.selected
	if not sel then
		return
	end
	local frame = UI.new("Frame", { Name = "SelectBar", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Size = UDim2.fromOffset(4 * 88 + 3 * 10, 55) })
	UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, HorizontalAlignment = Enum.HorizontalAlignment.Center, Padding = UDim.new(0, 10), SortOrder = Enum.SortOrder.LayoutOrder, Parent = frame })
	local moveGem, moveCol = UI.iconButtonWithWord({ name = "Move", icon = "hand", word = "Move", family = "cyan", onClick = function()
		local s = Placement.selected
		if s then
			Placement.begin({ mode = "move", kind = s.kind, id = s.id, fromCx = s.cx, fromCz = s.cz, rot = s.rot })
		end
	end })
	moveCol.LayoutOrder = 1
	moveCol.Parent = frame
	moveGem.Root.Name = "MoveBtn"
	UI.tagTarget(moveGem.Root, "move")
	local _, rotCol = UI.iconButtonWithWord({ name = "Rotate", icon = "rotate", word = "Rotate", family = "cyan", onClick = function()
		task.spawn(Placement.rotateSelected, 1)
	end })
	rotCol.LayoutOrder = 2
	rotCol.Parent = frame
	local _, storeCol = UI.iconButtonWithWord({ name = "Store", icon = "box", word = "Store", family = "violet", onClick = function()
		task.spawn(Placement.storeActive)
	end })
	storeCol.LayoutOrder = 3
	storeCol.Parent = frame
	local _, closeCol = UI.iconButtonWithWord({ name = "Close", icon = "cross", word = "Close", family = "slate", onClick = function()
		Placement.select(nil)
	end })
	closeCol.LayoutOrder = 4
	closeCol.Parent = frame
	-- anchored under the building: its top-centre sits on the cell's porch-side edge (the camera side), so the bar is
	-- drawn below the building and never on it; kept inside the screen
	local fw, fd = sizeOf(sel.kind, sel.id)
	local depth = math.max(fw, fd) -- any rotation
	-- M15 FX3 (S4): the Undo bar's rect once it showed. The tray keeps stepping round it after it goes (8 s), so the
	-- tray never jumps back into the spot the Undo button just had (a late tap there hit Store, seen on the emulated phone)
	local undoMemo: { number }? = nil
	local pin = UI.pin(frame, function(): Vector3?
		local plot = World.ownPlot()
		if not plot then
			return nil
		end
		-- (sel.cx / sel.cz read live: FX1's re-snapped turn moves the selected piece by a part of a cell)
		return poseCFrame(plot, sel.cx, sel.cz, 0):PointToWorldSpace(Vector3.new(0, 0, cellStuds() * (depth * 0.5 + 0.145)))
	end, 400, { clamp = true, avoid = function()
		-- QA 22 bug 12: never over the bar block's corner (Done / the docked Inventory button) or the Undo bar
		local out = {}
		local g = viewGeom()
		if g and Land and type(Land.placingBar) == "function" then
			table.insert(out, view.barRect or Land.placingBar(g.w, g.h, g.insets, g.scale))
		end
		local inset = if g then g.inset else Vector2.zero
		-- (M15 FX1, RV5 N2: + the Top view / Walk view button)
		local undoNow = false
		for _, o in { doneBar and doneBar.frame, undoBar and undoBar.frame, bar and bar.view and bar.view.frame } do
			if o and o.Visible and o.AbsoluteSize.X > 0 then
				local p = o.AbsolutePosition + inset
				table.insert(out, { p.X, p.Y, p.X + o.AbsoluteSize.X, p.Y + o.AbsoluteSize.Y })
				if undoBar and o == undoBar.frame then
					undoMemo, undoNow = out[#out], true
				end
			end
		end
		if undoMemo and not undoNow then
			table.insert(out, undoMemo)
		end
		return out
	end })
	selectBar = { frame = frame, pin = pin, move = moveGem }
	Placement.selectBar = selectBar
	if undoBar then
		undoBar.frame.Position = Placement.undoPosition() -- FX3 (S4): docked at the bottom edge while the tray is open
	end
	-- M15 FX3 (Q7b S3): the selected item gets one clear outline (PlaceFeedback's single Highlight); its model is found
	-- again every 0.2 s by its live pose (a turn in place swaps the model). A model held hidden shows no outline.
	local PFs = optional("PlaceFeedback")
	if PFs and type(PFs.select) == "function" then
		PFs.select(function(): Instance?
			local plot = World.ownPlot()
			local m = if plot and Placement.selected == sel then findModelAt(plot, sel.cx, sel.cz, sel.id) else nil
			return m
		end)
	end
end

-- public ------------------------------------------------------------------------------------------------
-- opts: id, kind?, mode? ("place" | "move"), note?, armDelay?
--   pose of the ghost: cx, cz (centre in cells) or x, z (legacy cell), else the origin (move) or a suggestion (place)
--   rotation: rot (degrees) or r (legacy 0..3), else the item's own (move) or Placement.lastRot (place)
--   move origin: fromCx, fromCz (exact pose) or fromX, fromZ (legacy cell: the item saved in that cell)
-- The pose is quantized to the current mode, except a move that starts on its origin (picked up by exact pose; an
-- origin off the snap lattice switches the session to Free so nothing jumps).
function Placement.begin(opts: any)
	if Placement.blocked or not World.ownPlot() or not State.state or type(opts) ~= "table" or type(opts.id) ~= "string" then
		return
	end
	-- M15 FX1 (lead's item 14, from the QA recipes): never under a modal dialog. Its backdrop is a control, so the
	-- pointer could not move a ghost that came out under it (seen with the Welcome Back panel up). The callers that
	-- start from a dialog (the reveal card's Place, an Inventory row) close it first, and Window.isOpen() is false
	-- from that call on; whatever else comes while a dialog is up (a hook, a refused placement on its way back, the
	-- next continuous ghost) starts nothing: the item stays in the Inventory or where it stood.
	local Win = UI.Pack and UI.Pack.Window
	if Win and type(Win.isOpen) == "function" and Win.isOpen() then
		qa.lastNoPlace = "dialog"
		return
	end
	-- M15 W3: placing happens where the avatar is. Away from the own plot (Inventory, a hatch reveal card opened on
	-- the street) nothing starts and the fixed words say why; the item stays where it was (PlaceAim.canBuild).
	local PA = optional("PlaceAim")
	if PA and not PA.canBuild() then
		qa.lastNoPlace = "not_home"
		say("Go home to build")
		return
	end
	local mode = opts.mode or "place"
	local fromCx, fromCz, fromRot
	if mode == "move" then
		local entry
		if type(opts.fromCx) == "number" and type(opts.fromCz) == "number" then
			entry = select(2, State.itemAt(opts.fromCx, opts.fromCz))
		elseif type(opts.fromX) == "number" and type(opts.fromZ) == "number" then
			entry = select(2, State.occupant(opts.fromX, opts.fromZ))
		end
		if entry then
			fromCx, fromCz, fromRot = State.poseOf(entry)
		end
		if not (entry and fromCx and fromCz) or pendingAt(fromCx, fromCz) then
			say("One moment")
			return
		end
	end
	Placement.pendingNext = false
	if Placement.active then
		-- a ghost is already out: drop it and stay as we are (no camera move, the controls keep their state)
		Placement.active = nil
		Placement.dragging = nil
		clearGhost()
	end
	closeSelectBar()
	Placement.selected = nil
	local rot
	if type(opts.rot) == "number" then
		rot = opts.rot
	elseif type(opts.r) == "number" then
		rot = (math.floor(opts.r) % 4) * 90
	elseif mode == "move" then
		rot = fromRot or 0
	else
		rot = Placement.lastRot or 0
	end
	rot = normRot(rot)
	-- M15 FX3 (Q7b N2): a FRESH placement (an Inventory row, the reveal card: no pose given, not the next continuous
	-- ghost, not a refused one coming back) starts in Snap. Free carries on only inside the building session in which
	-- the player chose it (G, the button: the continuous ghosts after it); a Move that switched to Free for an
	-- off-lattice item, a profile reset or a new tutorial never leave it on.
	-- (Placement.buildSeq counts the fresh starts; Placement.modeSeq is the start a Snap / Free choice belongs to:
	-- setMode stamps it, for the ghost that is out or, made with none out, for the next start)
	if not opts.note and not opts.next then
		Placement.buildSeq = (Placement.buildSeq or 0) + 1
	end
	local modeChosen = Placement.modeSeq == Placement.buildSeq
	if mode == "place" and not opts.note and not opts.next and Placement.session ~= true and type(opts.cx) ~= "number"
		and type(opts.x) ~= "number" and Placement.poseMode ~= "snap" and not modeChosen then
		Placement.poseMode = "snap"
	end
	-- M15 W6: the item's own snap slots decide "on the grid" (a bench on a slot centre stays in Snap)
	local item = { id = opts.id, kind = opts.kind or "building" }
	if mode == "move" and Footprint then
		local onLattice = if type(Footprint.onSnap) == "function"
			then Footprint.onSnap(item.id, item.kind, fromCx, fromCz, normRot(fromRot or 0))
			else isSnapPose(fromCx, fromCz, fromRot or 0)
		if not onLattice then
			Placement.poseMode = "free"
		elseif not opts.note and Placement.session ~= true and not modeChosen then
			Placement.poseMode = "snap" -- FX3 (N2): the Free of an earlier off-lattice Move was for that move only
		end
	end
	local cx, cz
	if type(opts.cx) == "number" and type(opts.cz) == "number" then
		cx, cz = opts.cx, opts.cz
	elseif type(opts.x) == "number" and type(opts.z) == "number" then
		cx, cz = math.floor(opts.x) + 0.5, math.floor(opts.z) + 0.5
	elseif mode == "move" then
		cx, cz = fromCx, fromCz
	end
	if cx and cz and mode == "move" and samePose(cx, cz, fromCx, fromCz) and rot == normRot(fromRot or 0) then
		cx, cz = fromCx, fromCz -- exactly where it stands
	elseif cx and cz then
		cx, cz, rot = quantize(cx, cz, rot, nil, item)
	else
		local _, _, qr = quantize(0.5, 0.5, rot)
		rot = qr
	end
	local a = {
		mode = mode,
		kind = opts.kind or "building",
		id = opts.id,
		cx = cx,
		cz = cz,
		rot = rot,
		rot0 = if mode == "move" then normRot(fromRot or 0) else rot,
		angTarget = math.rad(rot),
		fromCx = fromCx,
		fromCz = fromCz,
		fromX = if fromCx then math.floor(fromCx) else nil,
		fromZ = if fromCz then math.floor(fromCz) else nil,
		note = opts.note,
		armedAt = os.clock() + (tonumber(opts.armDelay) or 0),
		startedAt = os.clock(),
	}
	a.r = math.floor(rot / 90 + 0.5) % 4
	a.r0 = math.floor(a.rot0 / 90 + 0.5) % 4
	-- M15 W3 start rule. A pose the caller gave (a hook, an Undo) holds until the player aims elsewhere ("hard" pin).
	-- Else the ghost starts at the AIM POINT when that lies on the player's own land (it then simply follows the aim);
	-- else at the suggestion nearest the player, which holds until the mouse moves or the aim point has moved a cell
	-- ("soft" pin; a picked-up item starts on its own spot the same way). Never a camera move.
	a.pin = { kind = if type(opts.cx) == "number" or type(opts.x) == "number" then "hard" else "soft" }
	if opts.note then
		a.pin.kind = "soft" -- a refused placement that came back: it stays under its reason until the player aims again
	end
	if not (a.cx and a.cz) then
		local sx, sz, hidden = nil, nil, nil
		if PA then
			sx, sz, hidden = PA.startPose(a)
		end
		if sx and sz then
			local okS, codeS = classify(a, sx, sz, a.rot)
			if not hidden and (okS or not (codeS == "overlap" or codeS == "road")) then
				a.cx, a.cz = sx, sz
				a.pin = nil
			else
				-- M15 FX1 (RV5 F5, F7): something stands on the aim point (the piece just placed, a house under the
				-- pointer), or the avatar would hide a ghost there (the pointer rests on the avatar): the ghost starts on
				-- the free spot nearest to it that the player can see and holds it (the soft pin above) until the player
				-- aims again: the mouse moves, or the aim point has moved a cell
				a.cx, a.cz = suggestPose(a, sx, sz)
			end
		elseif type(opts.nearCx) == "number" and type(opts.nearCz) == "number" then
			-- M15 FX3 (Q7b S5): the next continuous ghost with no aim point on the land (the Top view, or touch aimed off
			-- the land): beside the piece just placed, where the player is looking, not on the best-Likes spot anywhere
			a.cx, a.cz = suggestPose(a, opts.nearCx, opts.nearCz)
		else
			a.cx, a.cz = suggestPose(a)
		end
		if not (sx and sz) and PA and not Placement.plotView and a.pin and a.pin.kind == "soft" and not opts.note then
			-- M15 FX3 (Q7b S2, the contract's start rule): the aim point is OFF the land (the camera faces the street or
			-- the cradles). The ghost starts on a free spot of the land the player can see (suggestPose), and stays there
			-- until the player aims on purpose (PlaceAim.step, pin "start"), never carried off by the aim point. When no
			-- part of the land is on screen it starts on the nearest free spot and the coach says which way to look.
			a.pin = { kind = "start" }
			-- (M15 FX4, Q7b N-R1: also when land shows but the chosen spot is not clear to see: under a control block,
			-- off an edge; PlaceAim.spotSeen)
			if (type(PA.landOnScreen) == "function" and not PA.landOnScreen())
				or (type(PA.spotSeen) == "function" and not PA.spotSeen(a.cx, a.cz, a)) then
				say("Turn toward your plot to see it")
			end
		end
	end
	a.x, a.z = math.floor(a.cx), math.floor(a.cz)
	Placement.active = a
	makeGhost(a)
	if mode == "move" then
		local m = findModelAt(World.ownPlot(), fromCx, fromCz, a.id)
		if m then
			hiddenModel = m
			setLTM(m, 1)
		end
	end
	bindKeys(true)
	viewToken += 1
	-- M15 W3: no camera move and no freeze. Normal camera: walk-only (jump off), prompts quiet. Top view already open
	-- (the player opened it): the ghost works there as before (controls frozen; same camera target, re-planned).
	Placement.syncMode()
	if Placement.plotView then
		Placement.buildView(true)
	end
	updateGhost()
end

-- a refused stand-in back into a ghost (same pose, mode)
beginFrom = function(job: any, note: string)
	if Footprint and not (if type(Footprint.onSnap) == "function"
		then Footprint.onSnap(job.id, job.kind, job.cx, job.cz, normRot(job.rot or 0))
		else isSnapPose(job.cx, job.cz, job.rot)) then
		Placement.poseMode = "free" -- keep its exact pose (M15 W6: a slot centre of this item stays in Snap)
	end
	Placement.begin({
		mode = if job.action == "Move" then "move" else "place",
		kind = job.kind, id = job.id, cx = job.cx, cz = job.cz, rot = job.rot,
		fromCx = job.fromCx, fromCz = job.fromCz, note = note,
	})
	if not Placement.active and job.hidden then
		setLTM(job.hidden, 0)
	end
end

-- M15 W3: the one place that sets the prompts and the avatar's controls from the flags.
--   Top view open                      -> prompts quiet, avatar frozen, touch controls hidden (as the old Build view)
--   ghost out (or the next one coming) -> prompts quiet, walk-only (walking and the thumbstick stay, no jumping)
--   else                               -> everything on (M15 FX1: the session no longer rests in the walk view; an
--                                         empty hand there ends it, so jumping and the prompts are back at once)
function Placement.syncMode()
	local top = Placement.plotView == true
	local ghostOut = Placement.active ~= nil or Placement.pendingNext == true
	quiet(top or ghostOut)
	setControls(if top then false elseif ghostOut or Placement.session == true then "walk" else true)
end

-- The "Top view" toggle (M15 W3: opt-in, never entered automatically): the overhead three-quarter camera over the
-- land (the My Plot button, the Top view button next to the placing bar, T on a keyboard; road painting opens it).
-- It really switches both ways while a ghost is out too: the ghost stays in the hand, the camera and the controls
-- change (Top view: avatar frozen; back: walk-only). on = nil toggles the VIEW only (the buttons, T). An explicit
-- `false` with no ghost out also ends the building session (Done, a visit and a reset all come through here).
-- M15 FX1 (RV5 F3): a view change alone no longer stops a continuous ghost that is on its way (T or the view button
-- in the 0.15 s after a placement left the placing block up with no ghost: `pendingNext` was never cleared); only a
-- session END bumps viewToken here. The next ghost then simply comes out in the view the player switched to.
function Placement.togglePlotView(on: boolean?)
	local want = if on == nil then not Placement.plotView else on
	if want and (Placement.blocked or not World.ownPlot()) then
		return
	end
	local a = Placement.active
	local sessionEnds = on == false and a == nil and (Placement.session or Placement.pendingNext)
	if want == Placement.plotView and not sessionEnds then
		if not want and savedCamera then
			-- safety net: the overhead camera is still held with the Top view off: give it back now
			Placement.buildView(false)
			Placement.syncMode()
			refreshBar()
			changed:Fire()
		end
		return
	end
	local was = Placement.plotView
	Placement.plotView = want
	if sessionEnds then
		Placement.session = false
		Placement.pendingNext = false
		viewToken += 1
	elseif not want and a == nil and Placement.pendingNext ~= true then
		Placement.session = false -- FX1: back in the walk view with an empty hand: nothing is being built
	end
	if want then
		if a then
			a.pin = nil -- the Top view frames the land for the pointer; the ghost follows it there
		end
		Placement.syncMode()
		Placement.buildView(true)
	elseif was then
		Placement.buildView(false)
		Placement.syncMode()
		if a then
			-- back in the normal camera with the ghost in the hand: it stays where the Top view left it (the camera's
			-- flight back sweeps the aim point across the land: a soft pin would let go) until the mouse moves, the next
			-- tap or drag, or until it would leave the screen or the reach
			a.pin = { kind = "hard" }
			-- M15 FX4 (Q7b N-R3): a ghost on the bought land keeps it like a fresh start does (pin "start", `back`): it is
			-- never "lost" off screen (the camera may face the street), only a deliberate aim releases it (a tap, a ghost
			-- drag, a real mouse move, the aim point on the land once the camera is back), and the coach says which way
			-- to look when it ends off screen (PlaceAim.step)
			if Grid.inBoundsFor(math.floor(a.cx), math.floor(a.cz), ownBounds()) then
				a.pin = { kind = "start", back = true }
			end
		end
	else
		Placement.syncMode()
	end
	refreshBar()
	changed:Fire()
end

-- M15 W3: one arrow-key / D-pad step in SCREEN terms (sx: right +1, sy: up +1), camera-relative (PlaceAim.nudgeAxes)
function Placement.nudgeScreen(sx: number, sy: number)
	local PA = optional("PlaceAim")
	local dx, dz = sx, -sy
	if PA then
		dx, dz = PA.nudgeAxes(sx, sy)
	end
	Placement.nudge(dx, dz)
end

-- the ghost to centre (cx, cz) in cells, quantized to the current mode (one cell around the land at most)
function Placement.moveToPose(cx: number, cz: number)
	local a = Placement.active
	if not (a and type(cx) == "number" and type(cz) == "number") or cx ~= cx or cz ~= cz then
		return
	end
	local x0, x1, z0, z1 = Grid.unpackBounds(maxBounds())
	if x0 and (cx < x0 - 0.5 or cx > x1 + 1.5 or cz < z0 - 0.5 or cz > z1 + 1.5) then
		return
	end
	local qx, qz = quantize(cx, cz, a.rot, nil, a)
	a.pin = { kind = "hard" } -- M15 W3: a pose set on purpose holds until the player aims again (PlaceAim.step)
	setPose(qx, qz, true)
end

-- legacy test/automation hook: the ghost to the centre of cell x, z (one cell around the land at most)
function Placement.moveTo(x: number, z: number)
	if type(x) == "number" and type(z) == "number" then
		Placement.moveToPose(math.floor(x) + 0.5, math.floor(z) + 0.5)
	end
end

-- arrow keys / D-pad: one step of the mode (in Snap one slot of the item per axis: a whole cell for a building or the
-- path, 1/8 .. 1/2 cell for a small piece, M15 W6; 1/16 cell in Free)
function Placement.nudge(dx: number, dz: number)
	local a = Placement.active
	if not a then
		return
	end
	local sx, _, sz = stepOf(nil, a)
	a.touched = true
	Placement.moveToPose(a.cx + dx * sx, a.cz + dz * sz)
	if a.pin then
		a.pin = { kind = "soft" } -- M15 W3: a nudge holds until the mouse moves or the aim point has moved a cell
	end
end

-- turn by the mode's step (90 Snap, 15 Free) about the centre (the centre never moves); dir -1 turns back. With no
-- ghost but a selection it rotates the selected building in place.
function Placement.rotate(dir: number?)
	local a = Placement.active
	if not a then
		if Placement.selected then
			task.spawn(Placement.rotateSelected, dir)
		end
		return
	end
	local d = if dir == -1 then -1 else 1
	local _, stepR = stepOf()
	a.rot = normRot(a.rot + d * stepR)
	a.r = math.floor(a.rot / 90 + 0.5) % 4
	a.angTarget += d * math.rad(stepR)
	a.touched = true
	if poseMode() == "snap" then
		-- M15 W6: a quarter turn swaps a small piece's two slots, so the centre re-snaps for the new turn (by at most
		-- half the difference of the two slots: 1/8 cell for a bench, 3/16 for a picket fence; a building or a square
		-- piece does not move). Always from the centre the turning began at (a.turnFrom),
		-- so four turns bring it back to where it was instead of walking across the cell.
		local tf = a.turnFrom
		if not (tf and samePose(tf.cx, tf.cz, a.cx, a.cz)) then
			tf = { ax = a.cx, az = a.cz }
		end
		local qx, qz = quantize(tf.ax, tf.az, a.rot, "snap", a)
		tf.cx, tf.cz = qx, qz
		a.turnFrom = tf
		if not samePose(qx, qz, a.cx, a.cz) then
			a.cx, a.cz = qx, qz
			a.x, a.z = math.floor(qx), math.floor(qz)
		end
	end
	if a.mode == "place" then
		Placement.lastRot = a.rot
		Placement.lastRotation = a.r
	end
	if reduced() then
		vis.ang, vis.va = a.angTarget, 0
	end
	updateGhost()
end

-- Snap / Free. Switching to Snap moves the ghost to the centre of the cell under its centre and turns it the short
-- way to the nearest 90 degrees; switching to Free keeps the pose. Returns the mode now in force.
function Placement.setMode(m: string?): string
	if m ~= "snap" and m ~= "free" then
		return poseMode()
	end
	if m == "free" and not Footprint then
		say("Free placing is not ready yet")
		return poseMode()
	end
	Placement.poseMode = m
	-- M15 FX3 (N2): the choice belongs to this building session (the ghost out, the continuous ones after it), or,
	-- made with nothing out (a Studio hook), to the next start; a later fresh start goes back to Snap
	local busyNow = Placement.active ~= nil or Placement.session == true or Placement.pendingNext == true
	Placement.modeSeq = (Placement.buildSeq or 0) + (if busyNow then 0 else 1)
	local a = Placement.active
	if a then
		local qx, qz, qr = quantize(a.cx, a.cz, a.rot, m, a)
		local delta = ((qr - a.rot + 180) % 360) - 180
		a.angTarget += math.rad(delta)
		a.rot = qr
		a.r = math.floor(qr / 90 + 0.5) % 4
		if a.mode == "place" then
			Placement.lastRot = a.rot
			Placement.lastRotation = a.r
		end
		if reduced() then
			vis.ang, vis.va = a.angTarget, 0
		end
		a.cx, a.cz = qx, qz
		a.x, a.z = math.floor(qx), math.floor(qz)
		a.poseAt, a.restCx, a.restCz = 0, qx, qz -- the re-quantized pose is the aimed one (bug 1: no stale rest pose)
		updateGhost()
		gridLines(true) -- faint cell lines in Free
	end
	refreshBar()
	changed:Fire()
	return poseMode()
end

function Placement.toggleMode(): string
	local m = Placement.setMode(if poseMode() == "free" then "snap" else "free")
	say(if m == "free" then "Free: small steps" else "Snap: lines up with the grid") -- M15 W5: small pieces snap to part cells
	return m
end

-- the placed model hidden while it is in the hand (World / Signature: "is this model held by Placement?")
function Placement.heldModel(): Model?
	return hiddenModel
end

-- leave the building session: the ghost goes back, the selection closes, the session ends (HUD back) and an open Top
-- view eases back to the saved camera
function Placement.done()
	Placement.cancel(true)
	Placement.select(nil)
	Placement.togglePlotView(false)
	refreshBar()
	changed:Fire()
end

-- M15 W3: the ghost goes; the camera never moves here. M15 FX1 (RV5 F6, lead's ruling): an empty hand ends the
-- session. In the normal camera the HUD, jumping, the prompts and the residents are back at once; in the Top view
-- Placement.plotView keeps the HUD collapsed and Done up as before. (The old second argument, the Build-view linger,
-- is gone: no caller passed it.)
function Placement.cancel(silent: boolean?)
	local was = Placement.active
	if was or Placement.pendingNext then
		viewToken += 1 -- also stops a continuous ghost that was on its way
	end
	Placement.active = nil
	Placement.dragging = nil
	Placement.pendingNext = false
	Placement.session = false
	clearGhost()
	gridLines(false)
	bindKeys(false)
	Placement.syncMode()
	refreshBar()
	if not silent then
		changed:Fire()
	end
end

-- Place / Move the ghost: optimistic stand-in now, the server answers later
function Placement.confirm()
	local a = Placement.active
	-- (qa.lastNoPlace, FX1: why the last Place press or click placed nothing; false after one that placed. placeInfo)
	if not a or os.clock() < (a.armedAt or 0) then
		qa.lastNoPlace = if a then "armed" else "no_ghost"
		return
	end
	if Placement.ghostUnseen(a) then
		-- M15 FX4 (Q7b N-R7): never a building the player has not seen (walk view, the ghost off screen): the coach line
		-- the start already used, nothing new
		a.unseen = true
		refreshBar()
		qa.lastNoPlace = "off_screen"
		say("Turn toward your plot to see it")
		return
	end
	if not a.valid then
		qa.lastNoPlace = "blocked:" .. tostring(a.reasonCode)
		say(a.reason or Placement.REASON_WORD.bad_pose) -- the same words as the mark
		return
	end
	local plot = World.ownPlot()
	if not plot then
		return
	end
	qa.lastNoPlace = false
	if a.mode == "move" and samePose(a.cx, a.cz, a.fromCx, a.fromCz) and a.rot == a.rot0 then
		Placement.cancel() -- put back where it was: nothing to send
		return
	end
	-- the ghost becomes the stand-in (same instance: no flicker), the moved original stays hidden (the job owns it)
	local model = ghost :: Model
	local hidden = hiddenModel
	ghost, hiddenModel, ghostHighlight = nil, nil, nil
	closeMark()
	World.hideLikes()
	setGhostLook(model, false)
	model.Name = "HAC_StandIn"
	local snapshot = {
		mode = a.mode, kind = a.kind, id = a.id, x = a.x, z = a.z, r = a.r, fromX = a.fromX, fromZ = a.fromZ, valid = true,
		cx = a.cx, cz = a.cz, rot = a.rot, fromCx = a.fromCx, fromCz = a.fromCz, poseMode = poseMode(),
	}
	local job = newJob({
		action = if a.mode == "move" then "Move" else "Place",
		kind = a.kind, id = a.id, cx = a.cx, cz = a.cz, rot = a.rot, fromCx = a.fromCx, fromCz = a.fromCz,
		rot0 = if a.mode == "move" then a.rot0 else nil, -- R2: the turn it had before the Move (the Undo slot's "from")
		model = model, hidden = hidden, a = snapshot,
		cf = poseCFrame(plot, a.cx, a.cz, a.rot),
	})
	if a.mode == "place" then
		Placement.lastRot = a.rot
		Placement.lastRotation = a.r
	end
	settle(job)
	-- M15 W3: the camera never moves here. The ghost is gone; what follows depends on what is left:
	Placement.active = nil
	Placement.dragging = nil
	bindKeys(false)
	local more = job.action == "Place" and remaining(job.kind, job.id) > 0
	local s = State.state
	local tutorial = not (s and s.tutorial and s.tutorial.done == true)
	viewToken += 1
	if more and not tutorial then
		-- continuous placing: the session is on and the next ghost is on its way. Nothing flashes back in the 0.15 s
		-- between the two (HUD collapsed: session; prompts quiet, walk-only and the bars: pendingNext); the grid lines
		-- stay for the next ghost (off if it does not come)
		Placement.session = true
		Placement.pendingNext = true
		local token = viewToken
		task.delay(T.NEXT_GHOST, function()
			if token ~= viewToken then
				return -- cancelled, Done, a visit or another ghost meanwhile
			end
			Placement.pendingNext = false
			if not Placement.active and Placement.session and not Placement.blocked and remaining(job.kind, job.id) > 0 then
				Placement.begin({ kind = job.kind, id = job.id, rot = Placement.lastRot, armDelay = T.ARM, nearCx = job.cx, nearCz = job.cz, next = true })
			end
			if not Placement.active then
				-- nothing came (none left after all, a dialog opened, the avatar walked off): the hand is empty
				Placement.session = false
				gridLines(false)
				Placement.syncMode()
				refreshBar()
				changed:Fire()
			end
		end)
	else
		-- M15 FX1 (RV5 F6, lead's ruling R15-10 a): the hand is empty (the last copy, a Move, a tutorial placement): the
		-- session ends here. Walk view: the HUD, jumping, the prompts and the residents are back at once, no Done press.
		-- Top view: Placement.plotView keeps the HUD collapsed and Done up until Done or Walk view, as before.
		gridLines(false)
		Placement.session = false
	end
	Placement.syncMode()
	refreshBar()
	changed:Fire()
	task.spawn(send, job)
end

-- Store the moving ghost's original or the selected building; optimistic hide, Undo for T.UNDO s (a real Place)
function Placement.storeActive()
	local a = Placement.active
	local kind, id, cx, cz, rot
	if a and a.mode == "move" then
		kind, id, cx, cz, rot = a.kind, a.id, a.fromCx, a.fromCz, a.rot0
	elseif Placement.selected then
		local s = Placement.selected
		kind, id, cx, cz, rot = s.kind, s.id, s.cx, s.cz, s.rot
	else
		return
	end
	if not (cx and cz) or pendingAt(cx, cz) then
		say("One moment")
		return
	end
	local plot = World.ownPlot()
	local m = if a and hiddenModel then hiddenModel else findModelAt(plot, cx, cz, id)
	if a then
		clearGhost(true)
		Placement.cancel(true)
	end
	closeSelectBar()
	Placement.selected = nil
	setLTM(m, 1)
	refreshBar()
	changed:Fire()
	jobSeq += 1
	local seq = jobSeq
	-- R2: the Undo slot is cleared BEFORE the request goes; Undo stays disabled until this Store is answered
	Placement.clearUndo("newer")
	qa.undoSeq = seq
	qa.storesOut += 1
	local x, z, r = legacyOf(cx, cz, rot or 0)
	-- the legacy cell plus the exact centre (the server addresses the item by pose when cx / cz are present)
	local payload = { x = x, z = z, id = id, kind = kind } -- QA-A bug 2: the item it means (server: `wrong_item`)
	if Footprint then
		payload.cx, payload.cz = cx, cz
	end
	local reply = State.request("Store", payload, "store#" .. seq)
	qa.storesOut = math.max(0, qa.storesOut - 1)
	if reply.ok then
		Placement.lastStore = { kind = kind, id = id, x = x, z = z, r = r, cx = cx, cz = cz, rot = rot or 0, at = os.clock() }
		if seq == qa.undoSeq then
			Placement.showUndo({ action = "store", kind = kind, id = id, from = { cx = cx, cz = cz, rot = normRot(rot or 0) }, to = false })
		end
		-- the server removes the model; if it is somehow still there later, show it again
		task.delay(3, function()
			if m and m.Parent and State.itemAt(cx, cz) ~= nil then
				setLTM(m, 0)
			end
		end)
	else
		setLTM(m, 0)
		say(State.friendly(reply.err))
	end
end

-- Undo of a Store: a real server Place of the same building at the same pose (optimistic like any Place)
function Placement.placeStored(rec: any): boolean
	local plot = World.ownPlot()
	if not (plot and rec) or Placement.blocked then
		return false
	end
	local cx = tonumber(rec.cx) or (tonumber(rec.x) or 0) + 0.5
	local cz = tonumber(rec.cz) or (tonumber(rec.z) or 0) + 0.5
	local rot = normRot(tonumber(rec.rot) or (tonumber(rec.r) or 0) * 90)
	-- the stored copy's old spot is checked here first (as before): if it is taken now, nothing is sent
	local ok, code = classify({ mode = "place", kind = rec.kind, id = rec.id }, cx, cz, rot)
	if not ok then
		say(if code == "overlap" or code == "occupied" or code == "road" then Placement.UNDO_WORDS.blocked else Placement.UNDO_WORDS.other)
		qa.undoRefused += 1
		qa.undoLast = "refused_local:" .. tostring(code)
		return false
	end
	local model = assetModel(rec.kind, rec.id)
	model.Name = "HAC_StandIn"
	setGhostLook(model, false)
	model.Parent = fxFolder()
	local x, z, r = legacyOf(cx, cz, rot)
	local job = newJob({
		action = "Place", kind = rec.kind, id = rec.id, cx = cx, cz = cz, rot = rot,
		model = model,
		a = { mode = "place", kind = rec.kind, id = rec.id, x = x, z = z, r = r, cx = cx, cz = cz, rot = rot, valid = true },
		cf = poseCFrame(plot, cx, cz, rot), undo = true,
	})
	settle(job)
	qa.undoSent += 1
	changed:Fire()
	task.spawn(send, job)
	return true
end

-- Comfort build R2 (P2): ONE Undo slot for the player's own last successful layout action (Store, Move, turn in place).
-- The slot is `undoBar.rec` = {action "store" | "move" | "turn", kind, id, from = {cx, cz, rot} (the pose before the
-- action), to = {cx, cz, rot} (the pose the server confirmed; false for a Store)} and lives exactly as long as the bar:
--   set:     the newest Store / Move / turn succeeded (qa.undoSeq: an older reply arriving late never fills it)
--   blocked: any layout request still out (stand-in confirming / swapping, a Store unanswered): the button greys
--   cleared: before ANY newer layout request is sent (newJob, storeActive); Undo itself (no redo); T.UNDO s;
--            a visit to someone's plot (Placement.blocked); a land purchase, a profile reload / fixture load, or the
--            item gone from both poses (State.changed). Done / leaving the Top view keep it.
-- Undo of a Move / turn is an ordinary server Move from `to` back to `from` (exact-pose address, same request path,
-- Footprint decides); undo of a Store is the ordinary Place of before. Refused: "Can't undo..." and nothing changes.
Placement.UNDO_WORDS = { blocked = "Can't undo: something is there now", other = "Can't undo" }

function Placement.clearUndo(why: string?)
	if undoBar then
		-- QA-A bug 6: the bar goes at once, but an invisible input-absorbing button stays on its rect for 0.7 s, so the 2nd /
		-- 3rd click of a fast double / triple click never reaches the land (select / clear) behind it (0.4 s let an
		-- injected triple click 0.29 s apart through at +0.58 s). M13P2 lead (Q21 F1): the same when the slot EXPIRES, so
		-- a press aimed at Undo that lands just too late does nothing (in road paint it laid a tile under the button).
		local f, root = undoBar.frame, undoBar.frame.Parent
		if (why == "used" or why == "expired") and root and root:IsA("GuiBase2d") and f.AbsoluteSize.X > 0 then
			local absorb = Instance.new("TextButton")
			absorb.Name = "UndoAbsorb"
			absorb.Text = ""
			absorb.BackgroundTransparency = 1
			absorb.AutoButtonColor = false
			absorb.ZIndex = 50
			absorb.Position = UDim2.fromOffset(f.AbsolutePosition.X - root.AbsolutePosition.X, f.AbsolutePosition.Y - root.AbsolutePosition.Y)
			absorb.Size = UDim2.fromOffset(f.AbsoluteSize.X, f.AbsoluteSize.Y)
			absorb.Parent = root
			task.delay(0.7, function()
				absorb:Destroy()
			end)
		end
		undoBar.frame:Destroy()
		undoBar = nil
		if why then
			qa.undoCleared = why
		end
	end
end

-- M13P2 B54 (RoadPaint): a road stroke is a layout request like any other: it clears the slot before it is sent and
-- takes the newest seq; only the newest request's success may fill the slot again (isNewestLayout)
function Placement.nextLayoutSeq(): number
	jobSeq += 1
	Placement.clearUndo("newer")
	qa.undoSeq = jobSeq
	return jobSeq
end
function Placement.isNewestLayout(seq: number): boolean
	return seq == qa.undoSeq
end

-- a layout request is still waiting for its answer (Undo waits for it)
function Placement.layoutPending(): boolean
	if qa.storesOut > 0 or (Placement.roadsOut or 0) > 0 then -- M13P2 B54: a road stroke still out counts too
		return true
	end
	for _, j in jobs do
		if j.state == "confirming" or j.state == "swapping" then
			return true
		end
	end
	return false
end

-- the Undo button: spends the slot (cleared first), then the reversing request
function Placement.undo(): boolean
	local u = undoBar
	if not (u and u.rec) then
		return false
	end
	if Placement.layoutPending() then
		say("One moment")
		return false
	end
	local rec = u.rec
	Placement.clearUndo("used") -- no redo; a second tap finds no slot (clearUndo leaves the 0.7 s absorber)
	if Placement.blocked then
		qa.undoLast = "blocked"
		return false
	end
	if Placement.active then
		Placement.cancel(true) -- a ghost in the hand goes back first (nothing is sent for it)
	end
	if rec.action == "road" then
		-- M13P2 B54: the reverse stroke (erase exactly the cells the stroke laid, or lay exactly the ones it erased)
		local RP = optional("RoadPaint")
		if not RP then
			return false
		end
		qa.undoSent += 1
		task.spawn(function()
			local ok, code = RP.send(if rec.laid then "EraseRoad" else "LayRoad", rec.cells, true)
			if ok then
				qa.undoLast = "ok"
			else
				qa.undoRefused += 1
				qa.undoLast = "refused:" .. tostring(code)
				say(if code == "road_blocked" then Placement.UNDO_WORDS.blocked else Placement.UNDO_WORDS.other)
			end
		end)
		return true
	end
	if rec.action == "store" then
		return Placement.placeStored({ kind = rec.kind, id = rec.id, cx = rec.from.cx, cz = rec.from.cz, rot = rec.from.rot })
	end
	local plot = World.ownPlot()
	if not plot then
		qa.undoLast = "no_plot"
		return false
	end
	local f, t = rec.from, rec.to
	local sel = Placement.selected
	if sel and sel.id == rec.id and samePose(sel.cx, sel.cz, t.cx, t.cz) then
		Placement.select(nil)
	end
	-- optimistic like a turn in place: a copy of the real model at the old pose, the real one hidden until the answer
	local m = findModelAt(plot, t.cx, t.cz, rec.id)
	local copy: Model? = nil
	local c = m and m:Clone()
	if m and c then
		prepModel(c, true) -- the copy keeps what the real one shows now (stars included)
		setGhostLook(c, false)
		c.Name = "HAC_StandIn"
		c.Parent = fxFolder()
		copy = c
		setLTM(m, 1)
	end
	local x, z, r = legacyOf(f.cx, f.cz, f.rot)
	local fx, fz = legacyOf(t.cx, t.cz, t.rot)
	local job = newJob({
		action = "Move", kind = rec.kind, id = rec.id, cx = f.cx, cz = f.cz, rot = f.rot, fromCx = t.cx, fromCz = t.cz,
		model = copy, hidden = m, rotateOnly = rec.action == "turn", undo = true,
		a = {
			mode = "move", kind = rec.kind, id = rec.id, x = x, z = z, r = r, fromX = fx, fromZ = fz, valid = true,
			cx = f.cx, cz = f.cz, rot = f.rot, fromCx = t.cx, fromCz = t.cz, undo = true,
		},
		cf = poseCFrame(plot, f.cx, f.cz, f.rot),
	})
	if copy then
		settle(job)
	end
	qa.undoSent += 1
	changed:Fire()
	task.spawn(send, job)
	return true
end

-- M15 FX3 (Q7b S4): where the Undo bar sits. While the action bar of a selection is open (a turn in place keeps it)
-- the Undo bar docks at the bottom edge, where nothing of the HUD is then (the Inventory button hides while something
-- is selected): the action bar no longer has to dodge it (it climbed under the HUD's top rows on a phone) and the
-- income card keeps its spot beside the bar. Else as before: above the Inventory button / the placing block.
function Placement.undoPosition(): UDim2
	if selectBar and Placement.selected then
		-- (portrait on a phone: just above the Jump button's row, seen on the emulated phone at -8 it lay on the Jump button)
		return UDim2.new(0.5, 0, 1, if UI.isPortrait() and Placement.touchNow() then -110 else -8)
	end
	return if UI.isPortrait() then UDim2.new(0.5, 0, 1, -232) else UDim2.new(0.5, 0, 1, -92)
end

function Placement.showUndo(rec: any)
	Placement.clearUndo()
	local hud = UI.guis.Hud
	if not (hud and type(rec) == "table" and type(rec.from) == "table") then
		return
	end
	local Pack = UI.Pack
	local portrait = UI.isPortrait()
	local frame = UI.new("Frame", { Name = "UndoBar", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.15, AnchorPoint = Vector2.new(0.5, 1), Position = Placement.undoPosition(), Size = UDim2.fromOffset(320, 63), Parent = hud.Root })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 14), Parent = frame })
	UI.addScale(frame)
	local what = if rec.action == "move" then "Moved" elseif rec.action == "turn" then "Turned"
		elseif rec.action == "road" then (if rec.laid then "Road laid" else "Road erased") else "In your Inventory" -- M13P2 B54
	UI.label(what, 16, { Name = "What", Position = UDim2.fromOffset(12, 0), Size = UDim2.new(0, 150, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = frame })
	-- the button says what it undoes
	local text = if rec.action == "move" then "Undo move" elseif rec.action == "turn" then "Undo turn" elseif rec.action == "road" then "Undo road" else "Undo store"
	local token = {}
	local on = Pack.Button.new({ text = text, variant = "sm", family = "amber", width = 150, icon = UI.ICON.rotate, parent = frame, onClick = UI.debounce(function()
		if undoBar and undoBar.token == token then
			task.spawn(Placement.undo)
		end
	end, 0.6) })
	UI.guardImage(on.Face:FindFirstChild("Icon"), "rotate")
	on.Root.Name = "UndoBtn"
	on.Root.AnchorPoint = Vector2.new(1, 0.5)
	on.Root.Position = UDim2.new(1, -6, 0.5, 0)
	-- greyed while a layout request is out; a tap on it says why (sends nothing)
	local off = Pack.Button.new({ text = text, variant = "sm", family = "slate", width = 150, disabled = true, parent = frame })
	off.Root.Name = "UndoOff"
	off.Root.AnchorPoint = Vector2.new(1, 0.5)
	off.Root.Position = UDim2.new(1, -6, 0.5, 0)
	off.Root.Visible = false
	local catcher = UI.new("TextButton", { Name = "UndoOffTap", Text = "", BackgroundTransparency = 1, AutoButtonColor = false,
		Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = off.Root })
	catcher.MouseButton1Click:Connect(function()
		say("One moment")
	end)
	undoBar = { frame = frame, token = token, rec = rec, on = on, off = off, expiresAt = os.clock() + T.UNDO }
	task.spawn(function()
		while undoBar and undoBar.token == token do
			if Placement.blocked then
				Placement.clearUndo("visit") -- on someone else's plot
				break
			end
			if os.clock() >= undoBar.expiresAt then
				Placement.clearUndo("expired")
				break
			end
			local busy = Placement.layoutPending()
			on.Root.Visible = not busy
			off.Root.Visible = busy
			task.wait(0.1)
		end
	end)
end

-- QA (placeInfo.undo): the slot, whether Undo would act now, and the counters
function Placement.undoInfo(): any
	local u = undoBar and undoBar.rec
	local function pose(p: any): any
		return if type(p) == "table" then { cx = p.cx, cz = p.cz, rot = p.rot } else false
	end
	return {
		kind = if u then u.action else false, itemKind = if u then u.kind else false, id = if u then u.id else false,
		from = if u then pose(u.from) else false, to = if u then pose(u.to) else false,
		expiresIn = if u then math.max(0, undoBar.expiresAt - os.clock()) else false,
		enabled = u ~= nil and not Placement.layoutPending() and not Placement.blocked,
		lastResult = qa.undoLast, cleared = qa.undoCleared, sent = qa.undoSent, refused = qa.undoRefused, window = T.UNDO,
	}
end

-- A refused rotate-in-place said its reason only in the corner toast: now the reason word also shows AT the building
-- for about 2 s (cross + word, same plate look as the ghost mark), and the model gives a small sideways shake (none
-- under reduced motion). One at a time: a new one replaces the old.
local blockedNote: any = nil
local function showBlockedAt(m: Model, word: string)
	if blockedNote then
		pcall(function()
			blockedNote:Destroy()
		end)
		blockedNote = nil
	end
	local ok, cf, size = pcall(m.GetBoundingBox, m)
	if not ok then
		return
	end
	-- at the building's middle (its top can sit under the HUD when the building stands on the far row of the view)
	local top = cf.Position + Vector3.new(0, math.min(size.Y * 0.15, 2), 0)
	local w = math.clamp(#word * 10 + 60, 120, 340) -- 18 px bold text: about 10 px per character
	local f = UI.new("Frame", { Name = "HAC_RotateBlocked", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(w, 40) })
	local back = UI.new("Frame", { Name = "Plate", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.15, Size = UDim2.fromScale(1, 1), Parent = f })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = back })
	UI.new("UIStroke", { Name = "Edge", Thickness = 3, Color = UI.familyColor("red"), Parent = back })
	local no = UI.shape("cross", 26, UI.familyColor("red"))
	no.Name = "No"
	no.Position = UDim2.fromOffset(8, 7)
	no.Parent = back
	UI.label(word, 18, { Name = "Word", Position = UDim2.fromOffset(40, 0), Size = UDim2.new(1, -46, 0, 40), TextXAlignment = Enum.TextXAlignment.Left, Parent = back })
	local pin = UI.pin(f, function(): Vector3?
		return top
	end, 300, { clamp = true })
	blockedNote = pin
	Placement.lastBlocked = { word = word, at = os.clock() }
	task.delay(2, function()
		if blockedNote == pin then
			blockedNote = nil
			pcall(function()
				pin:Destroy()
			end)
		end
	end)
	if not reduced() then
		local base = m:GetPivot()
		local right = base.RightVector
		animate(0.32, function(k)
			if m.Parent then
				local amp = 0.35 * (1 - k)
				m:PivotTo(if k >= 1 then base else base + right * (amp * math.sin(k * math.pi * 6)))
			end
		end)
	end
end
Placement.showBlockedAt = showBlockedAt

-- the selected building turns in place by the mode's step (90 Snap, 15 Free): a server Move to the same centre with
-- the new rot, optimistic. Checked locally first (a turn can touch a neighbour); refused -> the same words.
function Placement.rotateSelected(dir: number?)
	local sel = Placement.selected
	local plot = World.ownPlot()
	if not (sel and plot) or Placement.active then
		return
	end
	if pendingAt(sel.cx, sel.cz) then
		return
	end
	local m = findModelAt(plot, sel.cx, sel.cz, sel.id)
	if not m then
		return
	end
	local d = if dir == -1 then -1 else 1
	local _, stepR = stepOf()
	local from = sel.rot
	local to = normRot(from + d * stepR)
	local cand = { mode = "move", kind = sel.kind, id = sel.id, fromCx = sel.cx, fromCz = sel.cz, rot0 = from }
	-- M15 FX1 (W6's open item): in Snap a small piece that stands on its own slots ends on its slots after the turn,
	-- like R on a ghost (a quarter turn swaps a bench's two slots: the centre moves by at most 3/16 cell). Always from
	-- the centre the turning began at (sel.turnFrom), so four turns bring it back. Still ONE server Move (from the old
	-- pose to the re-snapped centre with the new turn). A piece placed off its slots (Free), a building or a square
	-- piece keeps its centre; and when the re-snapped pose does not fit, the turn about the centre is tried as before.
	local toCx, toCz = sel.cx, sel.cz
	local tf: any = nil
	if poseMode() == "snap" and Footprint and type(Footprint.onSnap) == "function" then
		local okS, on = pcall(Footprint.onSnap, sel.id, sel.kind, sel.cx, sel.cz, from)
		if okS and on then
			tf = sel.turnFrom
			if not (tf and samePose(tf.cx, tf.cz, sel.cx, sel.cz)) then
				tf = { ax = sel.cx, az = sel.cz }
			end
			local qx, qz = quantize(tf.ax, tf.az, to, "snap", sel)
			if not samePose(qx, qz, sel.cx, sel.cz) and (classify(cand, qx, qz, to)) then
				toCx, toCz = qx, qz
			end
			tf.cx, tf.cz = toCx, toCz
		end
	end
	local ok, _, word = classify(cand, toCx, toCz, to)
	if not ok then
		say(word)
		showBlockedAt(m, word) -- the reason at the building too, with a small shake
		return
	end
	local moved = not samePose(toCx, toCz, sel.cx, sel.cz)
	local copy = m:Clone()
	prepModel(copy, true) -- the copy keeps what the real one shows now (stars included)
	setGhostLook(copy, false)
	copy.Name = "HAC_StandIn"
	copy.Parent = fxFolder()
	setLTM(m, 1)
	local x, z, r = legacyOf(toCx, toCz, to)
	local job = newJob({
		action = "Move", kind = sel.kind, id = sel.id, cx = toCx, cz = toCz, rot = to, fromCx = sel.cx, fromCz = sel.cz,
		model = copy, hidden = m, rotateOnly = true, rot0 = from, -- R2: `from` is the Undo slot's turn to go back to
		a = {
			mode = "move", kind = sel.kind, id = sel.id, x = x, z = z, r = r, fromX = sel.x, fromZ = sel.z, valid = true,
			cx = toCx, cz = toCz, rot = to, fromCx = sel.cx, fromCz = sel.cz,
		},
		cf = poseCFrame(plot, toCx, toCz, to),
	})
	-- the selection follows the item at once (its turn, and its re-snapped centre: the tray's pin reads them live; the
	-- State.changed check below keeps a selection whose pose is a pending stand-in's); a refusal puts both back
	local fromR, fromCx, fromCz, fromX, fromZ = sel.r, sel.cx, sel.cz, sel.x, sel.z
	sel.rot, sel.r = to, r
	sel.cx, sel.cz, sel.x, sel.z = toCx, toCz, x, z
	sel.turnFrom = tf
	-- a rotate in place is a Move too: the same short dust settle (Fx: nothing under reduced motion)
	playFx("place_settle", job.cf, { model = copy, rarity = job.rarity, family = job.family, kind = job.kind, footprint = cellStuds(), squashed = true })
	local base = poseCFrame(plot, fromCx, fromCz, 0)
	local a0 = math.rad(from)
	local a1 = a0 + d * math.rad(stepR)
	if reduced() then
		copy:PivotTo(job.cf)
	else
		animate(0.09, function(k)
			if copy.Parent then
				local e = 1 - (1 - k) ^ 2
				-- (a re-snapped turn slides to its new centre while it turns)
				copy:PivotTo(if k >= 1 then job.cf
					else (if moved then poseCFrame(plot, fromCx + (toCx - fromCx) * e, fromCz + (toCz - fromCz) * e, 0) else base) * CFrame.Angles(0, a0 + (a1 - a0) * e, 0))
			end
		end)
	end
	changed:Fire()
	send(job)
	if job.state == "refused" and Placement.selected == sel then
		sel.rot, sel.r = from, fromR
		sel.cx, sel.cz, sel.x, sel.z = fromCx, fromCz, fromX, fromZ
		sel.turnFrom = nil
	end
end

-- select the building / decor whose centre is exactly (cx, cz) (nil clears): the action bar under it
function Placement.selectPose(cx: number?, cz: number?)
	if Placement.active then
		return
	end
	World.hideLikes()
	closeSelectBar()
	local kind, entry
	if cx ~= nil and cz ~= nil then
		kind, entry = State.itemAt(cx, cz)
	end
	if not kind or pendingAt(cx, cz) then
		Placement.selected = nil
	else
		local px, pz, prot = State.poseOf(entry)
		local x, z, r = legacyOf(px :: number, pz :: number, prot :: number)
		Placement.selected = { kind = kind, id = entry.id, x = x, z = z, r = r, cx = px, cz = pz, rot = prot }
		if kind == "building" then
			local m = findModelAt(World.ownPlot(), px, pz, entry.id)
			if m then
				World.showLikes("selected", m.PrimaryPart or m, entry.id, x, z, itemsWith(nil), nil, nil, px, pz)
			end
		end
		openSelectBar()
	end
	refreshBar()
	changed:Fire()
end

-- legacy: select the item saved in cell (x, z) (the one on the cell centre first); nil clears
function Placement.select(x: number?, z: number?)
	if x == nil or z == nil then
		Placement.selectPose(nil, nil)
		return
	end
	local _, entry = State.occupant(x, z)
	if entry then
		local cx, cz = State.poseOf(entry)
		Placement.selectPose(cx, cz)
	else
		Placement.selectPose(nil, nil)
	end
end

-- QA / automation ---------------------------------------------------------------------------------------------------
-- place `id` through the real path (ghost -> confirm -> stand-in -> request); kind from the catalogue.
--   placeAt(id, cx, cz, rot, mode)  free-pose form when `mode` is "snap" | "free": centre in cells, rot in degrees;
--                                   sets the session's mode, then the pose is quantized to it like the ghost's
--   placeAt(id, x, z, r, kind?)     legacy form (any other 5th argument): cell x, z and r 0..3
function Placement.placeAt(id: string, x: number, z: number, r: number?, kindOrMode: string?): boolean
	local kind = if Buildings.byId[id] then "building" else "decor"
	local opts
	if kindOrMode == "snap" or kindOrMode == "free" then
		Placement.setMode(kindOrMode)
		opts = { kind = kind, id = id, cx = tonumber(x) or 0.5, cz = tonumber(z) or 0.5, rot = tonumber(r) or 0 }
	else
		opts = { kind = kindOrMode or kind, id = id, x = tonumber(x) or 0, z = tonumber(z) or 0, r = tonumber(r) or 0 }
	end
	Placement.begin(opts)
	local a = Placement.active
	if not (a and a.id == id) then
		return false
	end
	Placement.confirm()
	return Placement.active == nil or Placement.active ~= a
end

-- pick up the item whose centre is exactly (cx, cz) (as the action bar's Move does)
function Placement.pickUpPose(cx: number, cz: number): boolean
	local kind, entry = State.itemAt(cx, cz)
	if not kind then
		return false
	end
	Placement.begin({ mode = "move", kind = kind, id = entry.id, fromCx = cx, fromCz = cz })
	return Placement.active ~= nil
end

-- legacy: pick up the item saved in cell (x, z)
function Placement.pickUp(x: number, z: number): boolean
	local _, entry = State.occupant(x, z)
	if not entry then
		return false
	end
	local cx, cz = State.poseOf(entry)
	return Placement.pickUpPose(cx :: number, cz :: number)
end

function Placement.debugInfo(): any
	local a = Placement.active
	if a and cache.dirty then
		refreshHeavy(a) -- a hook call between frames still reads the hint for the pose it just set
	end
	local list = {}
	local inFlight = 0
	for _, j in jobs do
		if j.state == "confirming" then
			inFlight += 1
		end
		table.insert(list, {
			seq = j.seq, action = j.action, kind = j.kind, id = j.id, x = j.x, z = j.z, r = j.r, state = j.state,
			cx = j.cx, cz = j.cz, rot = j.rot, fromCx = j.fromCx or false, fromCz = j.fromCz or false,
			err = j.err or false, settling = j.settling == true, realFound = j.realFound == true, undo = j.undo == true,
			rotateOnly = j.rotateOnly == true,
			replyMs = if j.repliedAt and j.sentAt then math.floor((j.repliedAt - j.sentAt) * 1000) else false,
			swapMs = if j.settledAt and j.createdAt then math.floor((j.settledAt - j.createdAt) * 1000) else false,
		})
	end
	local ghostInfo = false
	if a then
		ghostInfo = {
			mode = a.mode, kind = a.kind, id = a.id, x = a.x, z = a.z, r = a.r, valid = a.valid == true, reason = a.reason or false,
			hint = a.hint or false, note = a.note or false, fromX = a.fromX or false, fromZ = a.fromZ or false,
			armed = os.clock() >= (a.armedAt or 0), visual = { x = vis.px, z = vis.pz, angle = vis.ang, atRest = vis.restKey ~= "" },
			-- free-build pass: the exact pose, the reason code, the footprint (cells) and its four corners
			cx = a.cx, cz = a.cz, rot = a.rot, rot0 = a.rot0, fromCx = a.fromCx or false, fromCz = a.fromCz or false,
			reasonCode = a.reasonCode or false,
		}
		local w, d = sizeOf(a.kind, a.id)
		ghostInfo.footprint = { w = w, d = d }
		if Footprint then
			local okC, corners = pcall(Footprint.corners, a.cx, a.cz, a.rot, w, d)
			ghostInfo.corners = if okC then corners else false
		end
	end
	return {
		phase = if a then (if a.mode == "move" then "moving" else "ghost") elseif inFlight > 0 then "confirming" else "idle",
		ghost = ghostInfo,
		jobs = list,
		requestInFlight = inFlight, -- stand-ins still confirming
		requestsOut = if State.inFlightCount then State.inFlightCount("place#") else false, -- RemoteFunction calls not yet answered
		camera = cameraMode(),
		plotView = Placement.plotView,
		-- M15 W3: session = the player is building; pendingNext = the next continuous ghost is on its way; aim =
		-- PlaceAim.info() (camera "normal" | "top", the aim source, reach, pin, the ghost's pose and verdict, controls)
		session = Placement.session == true,
		pendingNext = Placement.pendingNext == true,
		-- FX1: why the last Place press / click / start placed or started nothing: "armed" | "no_ghost" | "blocked:<code>"
		-- | "on_control" (the press was a control's) | "edge" (within CLICK_EDGE px of a control block) | "dialog" |
		-- "not_home" | "margin_aim" (RV6 B1: a click in the margin round a control block that moved the ghost: it only
		-- aimed); false after a press that placed
		lastNoPlace = qa.lastNoPlace or false,
		zoneTaps = qa.zoneTaps or 0, -- FX3 (S1): taps in the thumbstick zone that put the ghost on the land
		aim = (function(): any
			local PA = optional("PlaceAim")
			return if PA then PA.info() else false
		end)(),
		selected = Placement.selected and {
			kind = Placement.selected.kind, id = Placement.selected.id, x = Placement.selected.x, z = Placement.selected.z, r = Placement.selected.r,
			cx = Placement.selected.cx, cz = Placement.selected.cz, rot = Placement.selected.rot,
		} or false,
		poseMode = poseMode(),
		freeAvailable = Placement.freeAvailable,
		lastRot = Placement.lastRot,
		gridLinesFaint = gridLinesFaint,
		selectBar = selectBar ~= nil,
		doneVisible = doneBar ~= nil and doneBar.frame.Visible,
		undoVisible = undoBar ~= nil,
		-- Comfort build P2 (R2): the Undo slot {kind "store" | "move" | "turn", itemKind, id, from {cx, cz, rot}, to {cx, cz,
		-- rot} | false, expiresIn, enabled, lastResult "ok" | "refused:<code>" | "refused_local:<code>" | ..., cleared (why
		-- the last slot went), sent, refused}; layoutPending = a layout request is still out (Undo waits)
		undo = Placement.undoInfo(),
		layoutPending = Placement.layoutPending(),
		greyTaps = qa.greyTaps, -- taps on the greyed Place button (each says its reason)
		dragOffset = qa.dragOff, -- the touch drag offset applied last {x, y} (P2: eases out near the reachable edges)
		lastRotation = Placement.lastRotation,
		keysBound = keysBound,
		gridLines = gridLinesOn,
		fieldOfView = Workspace.CurrentCamera and Workspace.CurrentCamera.FieldOfView or false,
		touchControlsHidden = touchWas ~= nil,
		reducedMotion = reduced(),
		portrait = UI.isPortrait(),
		blocked = Placement.blocked,
		view = Placement.viewInfo and Placement.viewInfo() or false, -- computed Top view (mode, cellPx, free, bar, window, quad)
		timing = T,
		-- Comfort build P1 (R1) QA readouts. card: the reason / "Fits" card last frame {rect {x0,y0,x1,y1} viewport px,
		-- side "below" | "above" | "docked", onScreen, inSafeArea, overPlate, overControl, plate rect, safe rect}
		card = if a then qa.mark else false,
		cardVisible = ghostMark ~= nil and ghostMark.Visible,
		controlRects = controlRects(0),
		-- live Highlights: Placement's own (ghost, plate, ring, neighbour outlines), all in Workspace, the budget, and
		-- how many neighbour outlines were shed to stay under it this session
		highlights = Placement.highlightInfo(),
		-- pose log (LocalPlayer attribute HAC_PoseLog = true starts a fresh log, false stops): {t, frame, kind "pose"
		-- (logical cx, cz, rot, valid, onControl) | "visual" (eased px, pz plot-local studs, angle) | "pointer" (QA-A bug 3:
		-- every mouse move while a ghost is out: x, y px, speed px/s, onControl)}; every entry carries `predicted` = the
		-- mouse was being treated as heading for a control (the ghost does not follow it)
		poseLogOn = qa.logOn,
		poseLog = qa.poseLog,
		frame = qa.frame,
		-- hint cost: last "+stars, +coins/min" compute (ms) and how many ran; moveMs = the last pose update (classify,
		-- plate, card) without the once-per-frame refresh
		hintMs = qa.hintMs,
		hintCount = qa.hintCount,
		moveMs = qa.moveMs,
		lastTap = if qa.lastTap then { x = qa.lastTap.pos.X, y = qa.lastTap.pos.Y, t = qa.lastTap.t } else false,
	}
end

function Placement.highlightInfo(): any
	local all = 0
	for _, d in Workspace:GetDescendants() do
		if d:IsA("Highlight") then
			all += 1
		end
	end
	-- QA-A bug 1: per draw-through outline, the opaque companion that carries it {transparency (must be 0), position
	-- {x, y, z} world studs, rendersOnOpaque, highlight on, depth "AlwaysOnTop"}; false when that part is not out
	local function core(p: BasePart?): any
		local c = p and p:FindFirstChild("HAC_SeeThroughCore")
		if not (c and c:IsA("BasePart")) then
			return false
		end
		local h = c:FindFirstChild("HAC_SeeThrough")
		return {
			transparency = c.Transparency, position = { x = c.Position.X, y = c.Position.Y, z = c.Position.Z },
			size = { x = c.Size.X, y = c.Size.Y, z = c.Size.Z }, rendersOnOpaque = c.Transparency == 0,
			highlight = h ~= nil and (h :: Highlight).Enabled and (h :: Highlight).Adornee == c,
			depth = if h then (h :: Highlight).DepthMode.Name else false,
		}
	end
	return { own = liveHighlights(), workspace = all, budget = T.HIGHLIGHT_BUDGET, neighbours = #reach.marks, shed = qa.shed,
		plate = core(ghostPlate), ring = core(reach.ring), ghostModel = false }
end

-- UI (in the Hud gui; Hud hides its Inventory button while placing) --------------------------------------------------
local function layoutDone()
	if doneBar then
		-- bottom-right corner of the bar block's reserved area (the Top view keeps that area free in every shape)
		doneBar.frame.Position = if Land and Land.BAR_BLOCK then UDim2.new(1, -Land.BAR_BLOCK.edge, 1, -Land.BAR_BLOCK.edge)
			elseif UI.isPortrait() then UDim2.new(1, -12, 1, -24) else UDim2.new(1, -12, 1, -8)
	end
end

-- what the Top view frames, for Hud (coin readout / toast slot) and QA: nil when the computed view is not in use.
-- quad = the unlocked land's four ground corners in viewport px (behind-camera corners missing).
function Placement.viewInfo(): any
	local p = view.plan
	if not (p and savedCamera and p.geom) then
		return nil
	end
	local g = p.geom
	local quad = {}
	local x0, x1, z0, z1 = Grid.unpackBounds(ownBounds())
	if x0 then
		local a0, a1, b0, b1 = Land.studRect({ x0 = x0, x1 = x1, z0 = z0, z1 = z1 })
		for _, c in { { a0, b0 }, { a1, b0 }, { a1, b1 }, { a0, b1 } } do
			local sx, sy = Land.projectPoint(p, g.w, g.h, c[1], c[2])
			table.insert(quad, if sx and sy then { x = sx, y = sy } else false)
		end
	end
	return {
		mode = p.mode, cellPx = p.cellPx, pitch = p.pitch, fov = p.fov, free = p.free, bar = p.bar, window = p.window or false,
		quad = quad, viewport = { g.w, g.h }, insets = g.insets, guiInset = { g.inset.X, g.inset.Y },
	}
end

-- true when the screen rectangle (viewport px) covers none of the unlocked land in the open Top view
function Placement.rectClearOfLand(x0: number, y0: number, x1: number, y1: number): boolean
	if not savedCamera then
		return true -- M15 W3: the normal camera frames no land: nothing to keep clear (the toast dock, the coin readout)
	end
	local info = Placement.viewInfo()
	if not info or #info.quad < 4 then
		return false
	end
	local q = {}
	for i = 1, 4 do
		local v = info.quad[i]
		q[i] = if v then v else nil
	end
	return not Land.rectHitsQuad({ x0, y0, x1, y1 }, q)
end

local function buildBars()
	local hud = UI.guis.Hud
	local Pack = UI.Pack
	local frame = UI.new("Frame", { Name = "ConfirmBar", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -8), Size = UDim2.fromOffset(272, 77), Visible = false, Parent = hud.Root })
	UI.addScale(frame)
	UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, HorizontalAlignment = Enum.HorizontalAlignment.Center, VerticalAlignment = Enum.VerticalAlignment.Top, Padding = UDim.new(0, 12), SortOrder = Enum.SortOrder.LayoutOrder, Parent = frame })
	local cancelGem, cancelCol = UI.iconButtonWithWord({ name = "Cancel", icon = "cross", word = "Cancel", family = "red", onClick = function() Placement.cancel() end })
	cancelCol.LayoutOrder = 1
	cancelCol.Parent = frame
	if cancelGem and cancelGem.Root then
		cancelGem.Root.Name = "CancelBtn"
		UI.tagTarget(cancelGem.Root, "place_cancel")
	end

	local _, rotCol = UI.iconButtonWithWord({ name = "Rotate", icon = "rotate", word = "Rotate", family = "cyan", onClick = function() Placement.rotate(1) end })
	rotCol.LayoutOrder = 2
	rotCol.Parent = frame
	local _, storeCol = UI.iconButtonWithWord({ name = "Store", icon = "box", word = "Store", family = "violet", onClick = function() task.spawn(Placement.storeActive) end })
	storeCol.LayoutOrder = 4
	storeCol.Parent = frame
	-- Snap / Free toggle (free-build pass): the caption names the current mode; hidden without Shared.Footprint
	local modeGem, modeCol = UI.iconButtonWithWord({ name = "Mode", icon = "diamond", word = "Snap", family = "amber", onClick = function() Placement.toggleMode() end })
	modeCol.LayoutOrder = 3 -- between Rotate and Store
	modeCol.Parent = frame
	modeGem.Root.Name = "ModeBtn"
	UI.tagTarget(modeGem.Root, "place_mode")
	local placeW = if Land and Land.BAR_BLOCK then Land.BAR_BLOCK.placeW else 130
	local placeHolder = UI.new("Frame", { Name = "Place", BackgroundTransparency = 1, Size = UDim2.fromOffset(placeW, 59), LayoutOrder = 5, Parent = frame })
	-- desktop key line just above the bar, right-aligned to the Place button (the bar's right end; it is inside the
	-- Place slot because the bar's own children are laid out as buttons): the cancel keys that really work. Keyboard +
	-- mouse only, never on touch / gamepad (refreshBar).
	local keyLine = UI.label(Placement.keyHintText(), 14, {
		Name = "KeyHint", AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, 0, 0, -10), Size = UDim2.fromOffset(520, 20),
		TextXAlignment = Enum.TextXAlignment.Right, Visible = false, Parent = placeHolder })
	local placeOn = Pack.Button.new({ text = "Place", variant = "sm", family = "green", width = placeW, icon = UI.ICON.check, parent = placeHolder,
		onClick = UI.debounce(Placement.confirm, 0.35) })
	UI.guardImage(placeOn.Face:FindFirstChild("Icon"), "check")
	placeOn.Root.Position = UDim2.fromOffset(0, 2)
	placeOn.Root.Name = "PlaceOn"
	UI.tagTarget(placeOn.Root, "place")
	local placeOff = Pack.Button.new({ text = "Place", variant = "sm", family = "slate", width = placeW, disabled = true, parent = placeHolder })
	placeOff.Root.Position = UDim2.fromOffset(0, 2)
	placeOff.Root.Name = "PlaceOff"
	placeOff.Root.Visible = false
	-- Comfort build P2 (R4): a tap on the greyed Place says why, in the words of M1's one table (State.reasonFor,
	-- looked up guarded), else the card's own word. Nothing is sent from here.
	local offTap = UI.new("TextButton", { Name = "PlaceOffTap", Text = "", BackgroundTransparency = 1, AutoButtonColor = false,
		Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = placeOff.Root })
	offTap.MouseButton1Click:Connect(function()
		local a = Placement.active
		if a and a.valid and a.unseen == true then
			qa.greyTaps += 1
			say("Turn toward your plot to see it") -- M15 L1 (Q7c NEW-3): greyed because the ghost is off screen
			return
		end
		if not a or a.valid then
			return
		end
		qa.greyTaps += 1
		local words: string? = nil
		local rf = (State :: any).reasonFor
		if type(rf) == "function" and a.reasonCode then
			local ok, _, w = pcall(rf, if a.mode == "move" then "Move" else "Place", { reason = a.reasonCode })
			words = if ok and type(w) == "string" then w else nil
		end
		say(words or a.reason or Placement.REASON_WORD.bad_pose)
	end)
	bar = { frame = frame, store = storeCol, placeOn = placeOn, placeOff = placeOff, cancel = cancelCol, rotate = rotCol, mode = modeCol, keyHint = keyLine }
	Placement.bar = bar

	-- Done: leaves the Top view (bottom right, thumb side; shown while resting in the view without a ghost)
	local dframe = UI.new("Frame", { Name = "DoneBar", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -12, 1, -8), Size = UDim2.fromOffset(130, 59), Visible = false, Parent = hud.Root })
	UI.addScale(dframe)
	local done = Pack.Button.new({ text = "Done", variant = "sm", family = "cyan", width = 130, icon = UI.ICON.check, parent = dframe, onClick = UI.debounce(Placement.done, 0.4) })
	UI.guardImage(done.Face:FindFirstChild("Icon"), "check")
	done.Root.Name = "DoneBtn"
	UI.tagTarget(done.Root, "build_done")
	doneBar = { frame = dframe, button = done }
	Placement.doneBar = doneBar

	-- M15 W3: the Top view / Walk view button. The HUD's My Plot button is hidden while the HUD is collapsed (a ghost
	-- out, the session resting, the Top view), so this one is the way into the overhead view and back there; it names
	-- the view it switches TO. Top-right corner of the safe area (Placement.layoutViewBar keeps it off the framed land).
	local vframe = UI.new("Frame", { Name = "ViewBar", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -8, 0, 8), Size = UDim2.fromOffset(130, 59), Visible = false, Parent = hud.Root })
	UI.addScale(vframe)
	local toTop = Pack.Button.new({ text = "Top view", variant = "sm", family = "slate", width = 130, parent = vframe, onClick = UI.debounce(function()
		Placement.togglePlotView(true)
	end, 0.3) })
	toTop.Root.Name = "TopViewBtn"
	UI.tagTarget(toTop.Root, "top_view")
	local toWalk = Pack.Button.new({ text = "Walk view", variant = "sm", family = "slate", width = 130, parent = vframe, onClick = UI.debounce(function()
		Placement.togglePlotView()
	end, 0.3) })
	toWalk.Root.Name = "WalkViewBtn"
	toWalk.Root.Visible = false
	UI.tagTarget(toWalk.Root, "walk_view")
	bar.view = { frame = vframe, toTop = toTop, toWalk = toWalk, top = false }
	Placement.viewBar = bar.view
	layoutDone()
	layoutBar()
end

-- M15 W3: where the Top view / Walk view button sits. Normal camera: the top-right corner of the safe area (the HUD
-- row that lives there is hidden while building). Top view: the same corner unless the framed land lies under it;
-- then bottom, left of the placing block (the thumbstick is hidden in the Top view, so that strip is free).
function Placement.layoutViewBar()
	local vb = bar and bar.view
	if not vb then
		return
	end
	local f = vb.frame
	local edge = if Land and Land.BAR_BLOCK then Land.BAR_BLOCK.edge else 8
	local ap, pos = Vector2.new(1, 0), UDim2.new(1, -edge, 0, edge)
	local g = if savedCamera and view.plan and Land and type(Land.placingBar) == "function" then viewGeom() else nil
	if not savedCamera then
		vb.topSpot = nil -- M15 FX3: the walk view: the corner; the next Top view decides again
	end
	if g then
		-- M15 FX3 (Q7b S5): decided ONCE per stay in the Top view (and again only when the screen turns): the follow
		-- camera re-frames for every continuous ghost, and the button used to hop between the corner and the bottom with
		-- it, so a tap on the old place missed. Bottom when land lay under the corner on entry, else the corner.
		local shape = string.format("%.0fx%.0f", g.w, g.h)
		if vb.topSpot == nil or vb.topShape ~= shape then
			local w, h = f.Size.X.Offset * g.scale, f.Size.Y.Offset * g.scale
			local x1, y0 = g.w - g.insets[3] - edge, g.insets[2] + edge
			vb.topSpot = if Placement.rectClearOfLand(x1 - w, y0, x1, y0 + h) then "corner" else "bottom"
			vb.topShape = shape
		end
		if vb.topSpot == "bottom" then
			local rect = view.barRect or Land.placingBar(g.w, g.h, g.insets, g.scale)
			ap, pos = Vector2.new(1, 1), UDim2.new(1, -(g.w - g.insets[3] - rect[1] + 12), 1, -edge)
		end
	end
	if f.AnchorPoint ~= ap then
		f.AnchorPoint = ap
	end
	if f.Position ~= pos then
		f.Position = pos
	end
end

-- input --------------------------------------------------------------------------------------------------
local tapStart: { [InputObject]: { pos: Vector3, t: number } } = {}
local touches: { [InputObject]: boolean } = {}
local touchCount = 0
local multiTouch = false
local rightDown: any = nil -- M15 W3: {pos, look, t, moved} of a right press while a ghost is out

local function isPointer(input: InputObject): boolean
	return input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch
end

-- QA 22 bug 1: true when the pointer is over a control (any button / active panel / scrim, or anywhere inside the
-- placing bar, select tray, Done or Undo blocks, gaps included). `processed` alone is not enough: mouse MOVEMENT over a
-- button arrives unprocessed (and so did a click in Studio), which dragged the ghost under the bar and placed it there.
-- input.Position and GetGuiObjectsAtPosition share the same (below the top-bar inset) coordinates.
local function overControl(pos: Vector3 | Vector2): boolean
	local pg = player:FindFirstChildOfClass("PlayerGui")
	if not pg then
		return false
	end
	local ok, objs = pcall(pg.GetGuiObjectsAtPosition, pg, pos.X, pos.Y)
	if not ok or type(objs) ~= "table" then
		return false
	end
	local blocks = { bar and bar.frame, selectBar and selectBar.frame, doneBar and doneBar.frame, undoBar and undoBar.frame }
	qa.readout = false
	for _, o in objs do
		-- M15 FX1 (RV5 N1, measured again by the QA recipes): while a ghost is out a button that is NOT Active is a
		-- readout, not a control: the coin readout ("PlacingCoin") and the coach / toast chip are static pack chips
		-- (ImageButtons with Active = false). Land under them can be aimed at and a click there places. Without a ghost
		-- (tap to select) every button still counts, as before. qa.readout = such a readout is under the pointer (the
		-- engine reports a press on it as processed although nothing takes it: the input handlers below let it through)
		local readout = o:IsA("GuiButton") and not o.Active and Placement.active ~= nil
		local hit = o:IsA("TextBox") or o.Active or (o:IsA("GuiButton") and Placement.active == nil)
		if not hit then
			-- M15 W3: the desktop key lines hang above the block (outside its rectangle): text, not a control. In the
			-- third-person camera land lies behind them; the pointer aims and a click places there like anywhere else.
			for _, b in blocks do
				if b and (o == b or o:IsDescendantOf(b)) and o.Name ~= "KeyHint" then
					hit = true
					break
				end
			end
		end
		if hit or readout then
			-- shown for real: every GuiObject up to its ScreenGui visible, and the ScreenGui enabled
			local p: Instance? = o
			local shown = true
			while p and not p:IsA("LayerCollector") do
				if p:IsA("GuiObject") and not p.Visible then
					shown = false
					break
				end
				p = p.Parent
			end
			if shown and p and p:IsA("ScreenGui") and p.Enabled then
				if hit then
					return true
				end
				qa.readout = true
			end
		end
	end
	return false
end
Placement.overControl = overControl

-- free-build pass: a tapped model's saved pose comes from its pivot, then the saved item nearest it (several items can
-- share a cell now); a model whose pivot is off falls back to World.modelPose, then its CellX / CellZ
local function tappedPose(plot: Model, m: Model): (number?, number?)
	local mx, mz = modelPose(plot, m)
	local near = if mx and mz then select(2, State.itemNear(mx, mz, 0.1)) else nil
	if near then
		local nx, nz = State.poseOf(near)
		return nx, nz
	end
	if type(World.modelPose) == "function" then
		local ax, az = World.modelPose(m)
		if type(ax) == "number" and type(az) == "number" then
			return ax, az
		end
	end
	local x, z = m:GetAttribute("CellX"), m:GetAttribute("CellZ")
	if type(x) == "number" and type(z) == "number" then
		local _, entry = State.occupant(x, z)
		if entry then
			local ex, ez = State.poseOf(entry)
			return ex, ez
		end
	end
	return nil, nil
end

-- R1: every placed item under a screen point, nearest first (visible first). The ray continues past each hit: the
-- model it hit leaves the Include list and the ray is cast again (at most 8 items).
local function itemsUnder(plot: Model, pos: Vector3): { any }
	local pool: { Instance } = {}
	for _, fname in { "Items", "Decor" } do
		local f = plot:FindFirstChild(fname)
		for _, m in (f and f:GetChildren()) or {} do
			if m:IsA("Model") then
				table.insert(pool, m)
			end
		end
	end
	local ray = Workspace.CurrentCamera:ScreenPointToRay(pos.X, pos.Y)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	local out = {}
	for _ = 1, 8 do
		if #pool == 0 then
			break
		end
		params.FilterDescendantsInstances = pool
		local hit = Workspace:Raycast(ray.Origin, ray.Direction * 1000, params)
		if not hit then
			break
		end
		local m = hit.Instance
		while m and m.Parent and not table.find(pool, m) do
			m = m.Parent
		end
		local i = m and table.find(pool, m)
		if not i then
			break
		end
		table.remove(pool, i)
		local cx, cz = tappedPose(plot, m :: Model)
		if cx and cz then
			local dup = false
			for _, e in out do
				dup = dup or samePose(e.cx, e.cz, cx, cz)
			end
			if not dup then
				table.insert(out, { cx = cx, cz = cz })
			end
		end
	end
	return out
end

-- qa.lastTap: {pos, t} of the last selecting tap (a second tap on the same spot cycles)
local function tryTapBuilding(pos: Vector3)
	local plot = World.ownPlot()
	if not plot or os.clock() < Placement.suppressTapUntil then
		return
	end
	local list = itemsUnder(plot, pos)
	if #list == 0 then
		qa.lastTap = nil
		if Placement.selected then
			Placement.select(nil) -- empty land clears, as before
		end
		return
	end
	local now = os.clock()
	local here = Vector2.new(pos.X, pos.Y)
	local pick = list[1]
	local sel = Placement.selected
	local last = qa.lastTap
	if last and sel and now - last.t <= T.CYCLE_TIME and (here - last.pos).Magnitude <= T.SELECT_SLOP then
		-- the same spot again: the next item under the pointer after the selected one (the one behind a tower)
		for i, e in list do
			if samePose(e.cx, e.cz, sel.cx, sel.cz) then
				pick = list[i % #list + 1]
				break
			end
		end
	end
	qa.lastTap = { pos = here, t = now }
	-- M15 W3: an item behind the camera or out of reach is not selected (its tray would close at once: PlaceAim.step)
	local PA = optional("PlaceAim")
	if PA and not PA.canSelect(pick.cx, pick.cz) then
		return
	end
	Placement.selectPose(pick.cx, pick.cz)
end

function Placement.start()
	buildBars()
	-- LandView (T2): the next locked strip's price sign + "Expand" prompt on the own plot. Guarded: optional module.
	local lvMod = Client:FindFirstChild("LandView")
	if lvMod then
		local ok, LandView = pcall(require, lvMod)
		if ok and type(LandView) == "table" and type(LandView.start) == "function" then
			local okStart, err = pcall(LandView.start)
			if not okStart then
				warn("[HAC] Placement: LandView.start: " .. tostring(err))
			end
			-- QA 22 bug 9: the "+cells / price" sign hides while a ghost is out, and in the Top view when it would sit
			-- over owned land (the strip's own glow + the Expand prompt still show the next land)
			LandView.signHider = function(rect: any): boolean
				if Placement.active then
					return true
				end
				if Placement.plotView and savedCamera and rect then
					return not Placement.rectClearOfLand(rect[1], rect[2], rect[3], rect[4])
				end
				return false
			end
		else
			warn("[HAC] Placement: LandView failed to load: " .. tostring(LandView))
		end
	end
	-- M15 W3 / W4: PlaceAim (the third-person aim: per-frame re-aim, reach, pins, the touch split, home rules) gets the
	-- internals it needs; it runs right after the camera each frame, before the ghost eases
	local PA = optional("PlaceAim")
	if PA then
		PA.attach(Placement, {
			follow = followScreen, pointerLocal = pointerLocal, poseFromLocal = poseFromLocal,
			nearControl = nearControl, overControl = overControl, holdAtControl = holdAtControl, screenBox = screenBox,
			margin = T.CONTROL_MARGIN,
			top = function(): boolean
				return savedCamera ~= nil
			end,
			leaving = function(): boolean
				return leaving ~= nil -- M15 FX4: the camera is still flying back from the Top view
			end,
			plate = function(): BasePart?
				return ghostPlate
			end,
			ghost = function(): Model?
				return ghost
			end,
			touchCount = function(): number
				return touchCount
			end,
			otherTouches = function(input: InputObject): number
				return touchCount - (if touches[input] then 1 else 0)
			end,
			simPointer = function(): Vector2?
				return qa.simPointer
			end,
			-- M15 FX1: the footprint of an item (cells), reduced motion, and what a START spot keeps clear of on screen
			-- (viewport px, grown 8): the placing block, the key lines above it and the view button, ALSO before they
			-- show (the first ghost of a session comes out before its block does), plus Done / Undo / the tray when shown
			sizeOf = sizeOf, reduced = reduced,
			obstacles = function(): { { number } }
				local out = controlRects(8)
				local inset = Vector2.zero
				pcall(function()
					inset = GuiService:GetGuiInset()
				end)
				local keys = bar and bar.keyHint
				local desktop = not Placement.touchNow() and UserInputService.KeyboardEnabled
				for _, o in { bar and bar.frame, if desktop then keys else nil, bar and bar.view and bar.view.frame } :: { any } do
					if o and o.Parent and o.AbsoluteSize.X > 0 then
						local p, s = o.AbsolutePosition + inset, o.AbsoluteSize
						table.insert(out, { p.X - 8, p.Y - 8, p.X + s.X + 8, p.Y + s.Y + 8 })
					end
				end
				return out
			end,
		})
		-- M15 FX1 (RV5 N2): the control blocks are also what the Likes bubbles keep clear of (UI.keepOut; the ghost's
		-- card already does, placeCard)
		table.insert(UI.keepOut, function(): { { number } }
			return controlRects(0)
		end)
		-- M15 FX4 (Q7b N-R4, N-R1): a neighbour's compact Likes bubble never lies on the ghost (UI.stepPins hides it)
		UI.ghostRect = function(): { number }?
			return if Placement.active and ghost then PA.ghostBox() else nil
		end
		local okB, errB = pcall(function()
			RunService:BindToRenderStep("HAC_PlaceAim", Enum.RenderPriority.Camera.Value + 1, function(dt: number)
				local ok, err = pcall(PA.step, dt)
				if not ok and not qa.aimWarned then
					qa.aimWarned = true
					warn("[HAC] PlaceAim.step: " .. tostring(err))
				end
			end)
		end)
		if not okB then
			warn("[HAC] Placement: PlaceAim render step: " .. tostring(errB))
		end
	else
		warn("[HAC] Placement: PlaceAim is missing: the ghost follows pointer events only")
	end
	-- the ghost eases every frame (cheap when idle: one nil check)
	RunService.RenderStepped:Connect(stepGhost)
	-- seed the "placed before" set for the first-placement effect from the first state of the session
	local seeded = false
	local function seed()
		local s0 = State.state
		if seeded or not s0 then
			return
		end
		seeded = true
		for _, it in s0.items or {} do
			seenPlaced[it.id] = true
		end
	end
	seed()
	-- R1 QA (Studio only): LocalPlayer attribute HAC_PoseLog true = start a fresh per-frame pose log, false = stop
	if RunService:IsStudio() then
		local function poseLogSwitch()
			local on = player:GetAttribute("HAC_PoseLog") == true
			if on and not qa.logOn then
				qa.poseLog = {}
				qa.lastPose = ""
			end
			qa.logOn = on
		end
		player:GetAttributeChangedSignal("HAC_PoseLog"):Connect(poseLogSwitch)
		poseLogSwitch()
	end

	-- Comfort build P2 (touch reach with R1's drag lift): the drag offset (ghost minus finger) eases out over the last
	-- DRAG_LIFT px before the finger reaches the edge it can use: the free area's edge, or (in the finger's column / row)
	-- a control block grown by CONTROL_MARGIN, where the finger stops moving the ghost. At that edge the offset is what
	-- puts the ghost ON the free area's edge, so the porch-side (bottom) row and every edge cell stay reachable by drag
	-- (the card already sits above on touch). Linear in the finger position: the ghost never jumps or turns back.
	local function reachOffset(d: any, pos: Vector3): Vector2
		local off: Vector2 = d.offset
		local g = viewGeom()
		if not g then
			return off
		end
		local p = view.plan
		local fr = if p and type(p.free) == "table" then p.free else { g.insets[1], g.insets[2], g.w - g.insets[3], g.h - g.insets[4] }
		local fx, fy = pos.X + g.inset.X, pos.Y + g.inset.Y -- viewport px, as the free area and the control rects
		local yMax, xMin, xMax = fr[4], fr[1], fr[3]
		for _, r in controlRects(T.CONTROL_MARGIN) do
			if fx >= r[1] and fx <= r[3] and r[2] > fy then
				yMax = math.min(yMax, r[2])
			end
			if fy >= r[2] and fy <= r[4] then
				if r[3] < fx then
					xMin = math.max(xMin, r[3])
				elseif r[1] > fx then
					xMax = math.min(xMax, r[1])
				end
			end
		end
		local L = T.DRAG_LIFT
		local ox, oy = off.X, off.Y
		-- (offset now, finger distance to its limit, offset that lands the ghost on the free edge at the limit)
		local function ease(o: number, dist: number, final: number): number
			local k = math.clamp(1 - dist / L, 0, 1)
			return o + (final - o) * k
		end
		local endY = fr[4] - yMax -- >= 0
		if oy < endY then
			oy = ease(oy, yMax - fy, endY) -- bottom (the porch-side row)
		end
		if off.Y > 0 then
			oy = ease(oy, fy - fr[2], 0) -- top (a drag that started far above the ghost: the ghost hangs below the finger)
		end
		local endL = fr[1] - xMin -- <= 0
		if ox > endL then
			ox = ease(ox, fx - xMin, endL)
		end
		local endR = fr[3] - xMax -- >= 0
		if ox < endR then
			ox = ease(ox, xMax - fx, endR)
		end
		qa.dragOff = { x = ox, y = oy }
		return Vector2.new(ox, oy)
	end

	-- QA-A bug 3 (X3 flick): mouse intent. Tracks the pointer velocity (px/s, smoothed over the last 2-3 move events, kept
	-- per ghost in a.mouse) and answers whether the segment from the pointer to pointer + velocity x INTENT_LOOKAHEAD
	-- enters a control rect grown by CONTROL_MARGIN. The lookahead scales with speed; under INTENT_MIN_SPEED never.
	local function headingForControl(a: any, pos: Vector3): boolean
		local now = os.clock()
		local p = Vector2.new(pos.X, pos.Y)
		local m = a.mouse
		if not m then
			a.mouse = { p = p, t = now, v = Vector2.zero, fresh = true }
			return false
		end
		local dt = now - m.t
		if dt > 0.15 then
			m.v, m.fresh = Vector2.zero, true -- the pointer rested: a new travel starts
		else
			local vi = (p - m.p) / math.max(dt, 1 / 240)
			m.v = if m.fresh then vi else m.v * 0.5 + vi * 0.5
			m.fresh = false
		end
		m.p, m.t = p, now
		if m.v.Magnitude < T.INTENT_MIN_SPEED then
			return false
		end
		local inset = Vector2.zero
		pcall(function()
			inset = GuiService:GetGuiInset()
		end)
		local x0, y0 = p.X + inset.X, p.Y + inset.Y
		local dx, dy = m.v.X * T.INTENT_LOOKAHEAD, m.v.Y * T.INTENT_LOOKAHEAD
		for _, r in controlRects(T.CONTROL_MARGIN) do
			-- Liang-Barsky: the segment (x0, y0) + s (dx, dy), s in [0, 1], against the rect
			local s0, s1, hit = 0, 1, true
			for _, e in { { -dx, x0 - r[1] }, { dx, r[3] - x0 }, { -dy, y0 - r[2] }, { dy, r[4] - y0 } } do
				local pe, q = e[1], e[2]
				if pe == 0 then
					if q < 0 then
						hit = false
						break
					end
				else
					local s = q / pe
					if pe < 0 then
						s0 = math.max(s0, s)
					else
						s1 = math.min(s1, s)
					end
					if s0 > s1 then
						hit = false
						break
					end
				end
			end
			if hit then
				return true
			end
		end
		return false
	end

	-- one mouse move while a ghost is out (InputChanged below; fix pass B: a function so the Studio hook can replay a
	-- 60 fps pointer path through the very same code: the MCP mouse tool sends one move per ~0.3 s)
	local function mouseMoved(a: any, pos: Vector3, processed: boolean)
		-- QA 22 bug 1 + R1 flick: a mouse over or within CONTROL_MARGIN px of the placing block / select tray / Done /
		-- Undo (or any control) never moves the ghost. The rect test runs first, on every move event, before any pose
		-- is applied, so the frames just before the pointer reaches the bar no longer sweep the ghost. Safety net kept:
		-- on reaching a control the ghost goes back to its last AIMED pose (held T.REST).
		local heading = headingForControl(a, pos)
		local over = overControl(pos)
		-- (FX1: a move over a readout arrives processed too; it is not a control: qa.readout, see overControl)
		if (processed and not qa.readout) or nearControl(pos, T.CONTROL_MARGIN) or over then
			a.predicted = false
			holdAtControl(a)
		elseif heading then
			-- QA-A bug 3: on its way to a control: no follow; a pose only swept through on this travel (held < REST)
			-- goes back to the last rested one at once (the margin snap-back then has nothing left to do)
			a.predicted = true
			if a.restCx and os.clock() - (a.poseAt or 0) < T.REST and not samePose(a.cx, a.cz, a.restCx, a.restCz) then
				setPose(a.restCx, a.restCz, true)
			end
		else
			a.predicted = false
			a.onControl = false
			-- M15 W3: in the normal camera the ghost is led once per frame (PlaceAim.step: the same pointer, plus walking,
			-- camera turns, the reach limit and pins); this event only keeps the flick bookkeeping above. Top view: as before.
			if savedCamera or not optional("PlaceAim") then
				followScreen(pos, true)
			end
		end
		if qa.logOn and #qa.poseLog < 4000 then
			-- per mouse event (QA-A bug 3): pointer px, smoothed speed px/s, predicted = treated as heading for a control
			table.insert(qa.poseLog, { t = os.clock(), frame = qa.frame, kind = "pointer", x = pos.X, y = pos.Y,
				speed = a.mouse and a.mouse.v.Magnitude or 0, predicted = a.predicted == true, onControl = a.onControl == true })
		end
	end
	if RunService:IsStudio() then
		-- Studio QA only (HAC_ClientDebug "mouseMove"): x, y in GUI px (below the top-bar inset), like input.Position
		Placement.debugMouseMove = function(x: number, y: number)
			local a = Placement.active
			if a and not Placement.dragging and touchCount == 0 then
				qa.simPointer = Vector2.new(x, y) -- the settle check reads this until a real mouse move
				mouseMoved(a, Vector3.new(x, y, 0), false)
			end
		end
	end

	UserInputService.InputBegan:Connect(function(input, processed)
		local t = input.UserInputType
		local a = Placement.active
		-- M15 W3: T = Top view / Walk view while building (a ghost out, the next one on its way, or the Top view open).
		-- M15 FX1 (RV5 N4): never behind an open dialog (the Inventory opened from the resting Top view)
		if t == Enum.UserInputType.Keyboard and input.KeyCode == Enum.KeyCode.T and not processed and not Placement.blocked
			and (a ~= nil or Placement.session or Placement.pendingNext or Placement.plotView) and UserInputService:GetFocusedTextBox() == nil
			and not (UI.Pack and UI.Pack.Window and UI.Pack.Window.isOpen()) then
			Placement.togglePlotView()
			return
		end
		if t == Enum.UserInputType.Touch then
			-- M15 W4: a touch that begins on Roblox's own touch controls (the thumbstick zone) is theirs: not counted, it
			-- never moves the ghost and never taps. The engine reports its Begin as NOT processed (W3 spike), so it is told
			-- apart by where it begins. (Top view: those controls are hidden.)
			if not savedCamera and PA and PA.inThumbstick(input.Position) then
				-- M15 FX3 (Q7b S1): it walks as before, but a short STILL touch there is a tap on the land: InputEnded puts
				-- the ghost on the tapped ground (a still thumbstick touch walks nothing). A touch PlaceAim claimed (it
				-- began on the ghost) is the ghost's drag, not a tap.
				-- (M15 FX4, Q7b N-R8: with no ghost out too: a short still touch there on a building selects it, InputEnded)
				-- (M15 L1, Q7c NEW-1: a touch that BEGINS on a control is the control's, also after that control hid itself
				-- before the finger lifts: Cancel no longer selects the building behind it, Close closes; `ctl`, InputEnded)
				local dz = Placement.dragging
				if not (dz and dz.input == input) then
					tapStart[input] = { pos = input.Position, t = os.clock(), zone = true, ctl = overControl(input.Position) }
				end
				return
			end
			if not touches[input] then
				touches[input] = true
				touchCount += 1
			end
			if touchCount > 1 then
				multiTouch = true -- pinch / two-finger drag: never moves the ghost, never places
				local d = Placement.dragging
				if d and d.onGhost and a then
					a.pin = { kind = "hard" } -- the ghost stays where the finger had brought it
				end
				Placement.dragging = nil
			end
		end
		if processed and not (a and (t == Enum.UserInputType.MouseButton1 or t == Enum.UserInputType.Touch)
			and Placement.dragging == nil and not overControl(input.Position) and qa.readout) then
			-- (FX1, RV5 N1: a press on a readout, a button that is not Active such as the coin readout or the coach /
			-- toast chip, arrives as processed although nothing takes it; with a ghost out it goes on as a press on the
			-- land behind it. Every other processed press is someone else's.)
			if a and t == Enum.UserInputType.MouseButton1 then
				qa.lastNoPlace = "on_control"
			end
			return -- (a touch PlaceAim.touchAction sank arrives here as processed: its drag was started there)
		end
		if (t == Enum.UserInputType.MouseButton1 or t == Enum.UserInputType.Touch) and overControl(input.Position) then
			if a and t == Enum.UserInputType.MouseButton1 then
				qa.lastNoPlace = "on_control"
			end
			return -- a press on a control is that control's (Place places the ghost where it was aimed)
		end
		if a then
			if t == Enum.UserInputType.Touch then
				if not multiTouch then
					-- Top view: one finger anywhere carries the ghost (the camera is fixed there), as before.
					-- M15 W4, normal camera: this touch did not begin on the ghost (that one is sunk), so its drag is the
					-- camera's; a short tap puts the ghost on the tapped ground (`tap`)
					Placement.dragging = { input = input, start = input.Position, t = os.clock(), moved = false, offset = Vector2.zero,
						tap = savedCamera == nil and PA ~= nil }
				end
			elseif t == Enum.UserInputType.MouseButton1 then
				if nearControl(input.Position, T.CLICK_EDGE) then
					qa.lastNoPlace = "edge"
					return -- the last few px round a control block are the control's (a slip off a button's edge)
				end
				if nearControl(input.Position, T.CONTROL_MARGIN) then
					-- pointer MOVES in the margin never move the ghost (no flick: PlaceAim.step, mouseMoved). M15 FX1 (RV5
					-- F2, lead's ruling; it replaces "a click there only aims"): in the third-person camera land lies
					-- inside the margin (the cells right of the avatar, under the key lines, below the view button), so a
					-- deliberate CLICK on open ground there aims the ghost at that ground and places it when it fits,
					-- like a click anywhere else; when it does not fit the ghost stays there with its reason
					a.pin = nil
					local wasCx, wasCz = a.cx, a.cz
					followScreen(input.Position, true)
					a.poseAt, a.onControl = 0, true -- aimed on purpose: the margin's snap-back (holdAtControl) leaves it
					-- M15 RV6 B1 (lead): it places only when the click is ON the ghost (its pose did not change). A click
					-- that moved the ghost only aims, so a slip off the Place button never commits a building where no
					-- ghost was shown; the next click there places. Top view: aim only (no land lies under the margin).
					if not savedCamera and samePose(a.cx, a.cz, wasCx, wasCz) then
						Placement.confirm()
					else
						qa.lastNoPlace = "margin_aim"
						-- M15 FX4 (Q7b N-R5): the aimed ghost fits but part of it lies under a control block (most of the
						-- margin is next to the placing block): a short line says what the next click does
						local gp = ghostPlate
						local gb = if a.valid and gp and gp.Parent then screenBox(Workspace.CurrentCamera, gp.CFrame, gp.Size) else nil
						-- (M15 L1, Q7c NEW-2: not for a ghost whose centre is off the screen: Place is grey then and the next
						-- click would be refused)
						if gb and not Placement.ghostUnseen(a) then
							for _, r in controlRects(0) do
								if rectsOverlap(r, gb[1], gb[2], gb[3], gb[4]) then
									say("Click again to place")
									break
								end
							end
						end
					end
					return
				end
				-- desktop: the ghost already follows the mouse; a click places what the ghost shows (blocked: the reason)
				if savedCamera or not PA then
					followScreen(input.Position, true)
				else
					-- M15 W3: the per-frame rules, now (a nudged or suggested ghost stays unless the mouse moved). Guarded:
					-- whatever happens in there, the click still places what the ghost shows
					local okS, errS = pcall(PA.step, 0)
					if not okS then
						warn("[HAC] Placement: PlaceAim.step on click: " .. tostring(errS))
						followScreen(input.Position, true)
					end
				end
				Placement.confirm()
			elseif t == Enum.UserInputType.MouseButton2 then
				-- M15 W3: a right click cancels, a right DRAG turns the camera (the pointer is locked in place meanwhile, so
				-- the travel is summed from the move deltas and the camera's turn is compared at the end)
				local cam = Workspace.CurrentCamera
				rightDown = { pos = input.Position, look = cam and cam.CFrame.LookVector, t = os.clock(), moved = 0 }
			end
		elseif isPointer(input) then
			tapStart[input] = { pos = input.Position, t = os.clock() }
		end
	end)
	UserInputService.InputChanged:Connect(function(input, processed)
		local a = Placement.active
		if not a then
			return
		end
		local d = Placement.dragging
		if rightDown and input.UserInputType == Enum.UserInputType.MouseMovement then
			rightDown.moved += math.abs(input.Delta.X) + math.abs(input.Delta.Y)
		end
		if input.UserInputType == Enum.UserInputType.Touch then
			local zt = tapStart[input]
			if zt and zt.zone and not zt.moved and (input.Position - zt.pos).Magnitude > T.TAP_SLOP then
				zt.moved = true -- FX3: a thumbstick-zone touch that travelled is a walk, never a tap
			end
			if multiTouch or not d or input ~= d.input then
				return
			end
			if d.tap then
				-- M15 W4: the camera's drag. Only remember that the finger travelled (a tap needs a still finger)
				if not d.moved and (input.Position - d.start).Magnitude > T.TAP_SLOP then
					d.moved = true
				end
				return
			end
			if not d.moved and (input.Position - d.start).Magnitude > T.DRAG_SLOP then
				-- one-finger drag: the ghost keeps its offset from the finger (the finger never covers it). R1 (Top view
				-- only): a drag that starts within DRAG_LIFT px of the ghost carries it at least DRAG_LIFT px ABOVE the
				-- finger. M15 W4, normal camera: the drag began on the ghost and keeps exactly that offset (64 px up the
				-- screen is many studs away in a perspective view: the ghost would jump).
				d.moved = true
				local gs = ghostScreenPos()
				local off = if gs then gs - Vector2.new(d.start.X, d.start.Y) else Vector2.zero
				if savedCamera and off.Magnitude <= T.DRAG_LIFT then
					off = Vector2.new(off.X, math.min(off.Y, -T.DRAG_LIFT))
				end
				d.offset = off
				a.touched = true
				a.pin = { kind = "hard" }
			end
			if d.moved then
				-- R1: the finger in a control block (+ CONTROL_MARGIN) never moves the ghost (tested before any pose)
				if nearControl(input.Position, T.CONTROL_MARGIN) or overControl(input.Position) then
					holdAtControl(a)
				else
					a.onControl = false
					followScreen(Vector2.new(input.Position.X, input.Position.Y) + reachOffset(d, input.Position), true)
				end
			end
		elseif input.UserInputType == Enum.UserInputType.MouseMovement and not d and touchCount == 0 then
			qa.simPointer = nil -- a real mouse: the settle check reads the real pointer again
			mouseMoved(a, input.Position, processed)
		end
	end)
	-- QA-A bug 3: a heading pointer that stopped (no move event for INTENT_SETTLE s) off the controls is followed again,
	-- so the ghost is never left behind a pointer resting on land
	RunService.RenderStepped:Connect(function()
		local a = Placement.active
		if not (a and a.predicted and a.mouse) or Placement.dragging or touchCount > 0 or os.clock() - a.mouse.t < T.INTENT_SETTLE then
			return
		end
		a.predicted = false
		if not savedCamera and PA then
			return -- M15 W3: the normal camera: PlaceAim.step follows again from the next frame
		end
		local inset = Vector2.zero
		pcall(function()
			inset = GuiService:GetGuiInset()
		end)
		local pos = qa.simPointer or (UserInputService:GetMouseLocation() - inset) -- simPointer: Studio QA replay only
		if not (nearControl(pos, T.CONTROL_MARGIN) or overControl(pos)) then
			a.onControl = false
			followScreen(pos, true)
		end
	end)
	UserInputService.InputEnded:Connect(function(input, processed)
		local t = input.UserInputType
		local d = Placement.dragging
		if d and input == d.input then
			-- finger up never places: a short tap moves the ghost to the tapped cell, a drag just ends
			local act = Placement.active
			if act and d.onGhost then
				-- M15 W4: the ghost drag (or a tap on the ghost itself) ends: it stays where the finger left it
				act.pin = { kind = "hard" }
			elseif not d.moved and not multiTouch and os.clock() - d.t < T.TAP_TIME and act and not overControl(input.Position) then -- a tap in the margin (not on a control) still aims: lead ruling
				act.touched = true
				act.pin = nil
				followScreen(input.Position, false)
				if d.tap then
					-- M15 W4: the tapped spot holds until the next tap or drag, or until the ghost would leave the screen
					-- or the reach (PlaceAim.step: then it returns to the aim point)
					act.pin = { kind = "hard" }
				end
			end
			Placement.dragging = nil
		end
		if t == Enum.UserInputType.MouseButton2 and rightDown then
			-- M15 W3: a right click without a drag cancels; a right drag turned the camera and cancels nothing
			local cam = Workspace.CurrentCamera
			local turned = cam ~= nil and rightDown.look ~= nil and cam.CFrame.LookVector:Dot(rightDown.look) < 0.9998 -- more than about 1 degree
			if Placement.active and not processed and not turned and rightDown.moved < T.TAP_SLOP
				and (input.Position - rightDown.pos).Magnitude < T.TAP_SLOP then
				Placement.cancel()
			end
			rightDown = nil
		end
		if t == Enum.UserInputType.Touch and touches[input] then
			touches[input] = nil
			touchCount = math.max(0, touchCount - 1)
			if touchCount == 0 then
				multiTouch = false
			end
		end
		local st = tapStart[input]
		tapStart[input] = nil
		local za = Placement.active
		if st and st.zone then
			-- M15 FX3 (Q7b S1): a short still touch in the thumbstick zone (walk view, ghost out) puts the ghost on the
			-- tapped ground, like a tap anywhere else (hard pin). One finger only; never a control's; never places.
			if za and not st.ctl and not savedCamera and not st.moved and touchCount == 0 and not multiTouch and os.clock() - st.t < T.TAP_TIME
				and (input.Position - st.pos).Magnitude <= T.TAP_SLOP and not overControl(input.Position)
				and not (d and d.input == input) then
				za.touched = true
				za.pin = nil
				followScreen(input.Position, false)
				za.pin = { kind = "hard" }
				qa.zoneTaps = (qa.zoneTaps or 0) + 1
			elseif not za and not st.ctl and not savedCamera and not Placement.blocked and not st.moved and touchCount == 0 and not multiTouch
				and os.clock() - st.t <= T.SELECT_TIME and (input.Position - st.pos).Magnitude <= T.SELECT_SLOP
				and not overControl(input.Position) then
				-- M15 FX4 (Q7b N-R8): no ghost out: a short still touch in the zone on a building selects it, like a tap
				-- anywhere else (a still thumbstick touch walks nothing)
				qa.zoneSelects = (qa.zoneSelects or 0) + 1
				tryTapBuilding(st.pos)
			end
			st = nil
		end
		if st and not processed and not Placement.active and isPointer(input) and not multiTouch then
			-- R1 tap tolerance: a press of up to SELECT_TIME that moved up to SELECT_SLOP px still selects
			if not Placement.blocked and (input.Position - st.pos).Magnitude <= T.SELECT_SLOP and os.clock() - st.t <= T.SELECT_TIME
				and not overControl(input.Position) then
				-- QA-A bug 4: the ray goes where the press STARTED (a wobble that ends just off the building still picks it)
				tryTapBuilding(st.pos)
			end
		end
	end)
	-- the phone turned (or the simulated frame changed): re-frame the Top view WHILE it is open, re-place
	-- the Done button (the confirm bar is placed by Hud.layout; pins follow by themselves)
	-- the viewport can change without the HUD root changing size (Studio window with the preview frame): re-frame too
	local function watchViewport()
		local cam = Workspace.CurrentCamera
		if cam then
			cam:GetPropertyChangedSignal("ViewportSize"):Connect(function()
				layoutBar()
				if savedCamera and (Placement.active or Placement.plotView) then
					Placement.buildView(true)
				end
			end)
		end
	end
	watchViewport()
	Workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(watchViewport)
	UI.layoutChanged:Connect(function()
		layoutBar()
		layoutDone()
		if savedCamera and (Placement.active or Placement.plotView) then
			Placement.buildView(true)
		end
		if undoBar then
			undoBar.frame.Position = Placement.undoPosition()
		end
	end)
	-- Comfort build P2 (X3 / N15): a reset (Roblox menu) or a fall while the Top view is open
	-- closes it cleanly: the ghost goes back (a moved original shows again), the selection closes, the camera eases back
	-- and is aimed behind the new character, HUD / prompts / walking controls return (the old humanoid's freeze is
	-- dropped). Stand-ins already sent keep going; the Undo slot follows its own rules (a reset alone keeps it).
	player.CharacterAdded:Connect(function()
		touches, touchCount, multiTouch, rightDown = {}, 0, false, nil
		tapStart = {}
		if PA then
			PA.touchReset()
		end
		if Placement.active or Placement.plotView or Placement.session or Placement.pendingNext or savedCamera or Placement.selected then
			Placement.cancel(true)
			Placement.select(nil)
			Placement.togglePlotView(false)
			refreshBar()
			changed:Fire()
		elseif frozen or touchWas ~= nil then
			setControls(true)
		end
	end)
	State.changed:Connect(function(s: any, prev: any)
		cache.stamp += 1 -- the layout may have changed: cached layouts / base totals / the hint refresh are stale
		seed()
		-- R2: the Undo slot goes on a land purchase, a profile reload / fixture load (land level changed, lifetime coins or
		-- City XP went DOWN, the tutorial restarted) or when its item is at neither of its poses (and, for a Store, no
		-- longer in the Inventory). A push that still shows the pose BEFORE the action keeps it (pushes and replies race).
		local u = undoBar and undoBar.rec
		if u and type(s) == "table" and type(prev) == "table" then
			local function num(t: any, k: string): number
				return if type(t) == "table" then tonumber(t[k]) or 0 else 0
			end
			local why: string? = nil
			if num(s.land, "level") ~= num(prev.land, "level") then
				why = "land"
			elseif num(s.away, "id") ~= num(prev.away, "id") then
				-- QA-A bug 5: every profile load (join, reconnect, fixture load) gives a new `away.id` (Profiles.loadFor's
				-- joinN), so a reload with unchanged land / coins / XP clears the slot too
				why = "reload"
			elseif num(s, "lifetimeCoins") < num(prev, "lifetimeCoins") or num(s.city, "xp") < num(prev.city, "xp")
				or (type(prev.tutorial) == "table" and prev.tutorial.done == true and not (type(s.tutorial) == "table" and s.tutorial.done == true)) then
				why = "reload"
			else
				local function holds(p: any): boolean
					if type(p) ~= "table" then
						return false
					end
					local _, e = State.itemAt(p.cx, p.cz, s)
					return type(e) == "table" and e.id == u.id
				end
				if u.action ~= "road" and not (holds(u.from) or holds(u.to) or (u.action == "store" and remaining(u.kind, u.id) > 0)) then
					why = "gone"
				end
			end
			if why then
				Placement.clearUndo(why)
			end
		end
		-- land bought while the Top view is open: re-frame for the new level
		if (Placement.active or Placement.plotView) and savedCamera and landLevel() ~= viewLevel then
			Placement.buildView(true)
		end
		if Placement.active then
			updateGhost()
		elseif Placement.selected then
			-- the selection may have moved or been stored by another path (FX1: a re-snapped turn is on its way to the
			-- selection's pose: a pending stand-in there keeps it)
			local kind = State.itemAt(Placement.selected.cx, Placement.selected.cz)
			if not kind and not pendingAt(Placement.selected.cx, Placement.selected.cz) then
				Placement.select(nil)
			end
		end
		refreshBar()
	end)
end

return Placement
