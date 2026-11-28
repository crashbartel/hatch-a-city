--!nonstrict
-- Economy pass (E5): own cradles use E4's compact prompts (Prompts.register; the old always-on cradle panels remain
-- only as the fallback when Prompts is absent), no Mayor plot, the "Your plot" tag stays below the coach chip (D4),
-- and World.start starts Boards (storefront eggs, shop prompt, leaderboards).
-- World visuals, all local: eggs in cradles (4 stages), cradle prompts (own plot), star-stage add-ons on every
-- plot's buildings (so visitors see them too), Likes bubbles. Keyed off names/attributes only, so Blender art can
-- replace the placeholders. Egg pass (W2, docs/HATCH_SEQUENCE.md): v2 eggs from Assets.Eggs/<eggType>, the egg is
-- handed to HatchSequence while one plays (host claim/release), other players' hatches play a cheap observer
-- sequence, Fx/Sfx hooks for "became Ready" and star-stage gains.
-- Themes pass (T7, docs/SIGNATURES.md): the signature placement moment. World.onPlaceReply(reply) (hooked onto
-- Placement.onPlaced in World.start) finds the {kind = "signature", id, x, z} event of the own Place reply, waits for the
-- item model at that cell and calls Signature.play on it; an optional observer hook plays the cheap version for other
-- players' plots when the server sets the item attribute `SignatureAt`. Star stage 2 may be named `stage2_flowers`
-- (classic art) or `stage2_extras` (themed art); every stage is optional.
-- Suburban pass (worker 10, docs/VFX_NOTES.md): World.onPlaceReply also plays the first-placement moment
-- (place_first_<rarity>, from the server's first-placement / city_xp event; never on load / move / re-render); the
-- Lantern Hill Estate signature routes like the others; land rectangles use Grid's cell size (no hard-coded 8);
-- Studio-only Fx QA hook HAC_FxDebug (preview / all / freeze / timeScale / mode / stats / first).
-- Free-build pass (worker 08): items are found by their EXACT pose (attributes PoseCx / PoseCz / PoseRot that PlotService
-- sets beside the old CellX / CellZ / Rot; World.findItemAt / World.modelPose / World.poseCFrame), events carry cx / cz,
-- Likes use Footprint.neighbors (Joy.preview). World never pivots item models; PlotService does (Grid.poseCFrame).
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Buildings = require(Shared:WaitForChild("Buildings"))
local Joy = require(Shared:WaitForChild("Joy"))
local Grid = require(Shared:WaitForChild("Grid"))
local Eggs = require(Shared:WaitForChild("Eggs"))
local MotionPlan = require(Shared:WaitForChild("MotionPlan")) -- M14 wave 3: the night-lamp pools (MotionPlan.LAMP)
local LandOk, Land = pcall(require, Shared:WaitForChild("Land", 5))
local TuningOk, TuningMod = pcall(require, Shared:WaitForChild("Tuning", 5))

-- plot-local stud rectangle of a plot's OWNED land (its LandLevel attribute; the start 8x8 without Land):
-- cells c span [c*CELL - HALF, (c+1)*CELL - HALF) in Floor space (Grid; 8 / 32 today, worker 8 may change the cell), so
-- Land bounds {x0=, x1=, z0=, z1=} -> x0*CELL - HALF .. (x1+1)*CELL - HALF. (Suburban pass: no hard-coded 8.)
local function landRect(plot: Instance): (number, number, number, number)
	local b = nil
	if LandOk and type(Land) == "table" and type(Land.bounds) == "function" then
		local ok, res = pcall(Land.bounds, tonumber(plot:GetAttribute("LandLevel")) or 1, if TuningOk then TuningMod else nil)
		if ok and type(res) == "table" then
			b = res
		end
	end
	-- Grid.studRect falls back to the start area for bad / missing bounds
	return Grid.studRect(b or Grid.START_BOUNDS)
end


local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))

-- the City Level that unlocks cradle `index` (3..5), as player-facing text ("City Level 4"); never "Maple Lane"
local function cradleLockText(index: number?): string
	local ok, lv = pcall(State.unlockLevel, "cradle_" .. tostring(index or 3))
	return if ok and lv then "City Level " .. tostring(lv) else "City Level"
end

-- optional egg-pass modules (W2 HatchSequence, W3 Fx / Sfx): looked up once, every call guarded, so World works
-- without them. HatchSequence does not require World (no cycle).
local function optionalModule(name: string): any
	local m = Client:FindFirstChild(name)
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, mod = pcall(require, m)
	if not ok then
		warn("[HAC] World: " .. name .. " failed to load: " .. tostring(mod))
	end
	return if ok and type(mod) == "table" then mod else nil
end
local HatchSequence = optionalModule("HatchSequence")
-- Economy pass (E4's compact prompts, docs/ECONOMY_PASS.md): own cradles register with Prompts. Without the module
-- (or if register fails) the old always-on cradle panels are built instead, so nothing breaks.
local Prompts = optionalModule("Prompts")
-- Themes pass (T7): the signature placement moment (optional; requires only SignatureData + Shared)
local Signature = optionalModule("Signature")
local fxMods: { [string]: any } = {}

-- fxCall("Fx", name, at, opts) / fxCall("Sfx", name, opts): guarded play on the optional module
local function fxCall(modName: string, ...)
	local m = fxMods[modName]
	if m == nil then
		m = optionalModule(modName) or false
		fxMods[modName] = m
	end
	local f = m and m.play
	if type(f) == "function" then
		local ok, err = pcall(f, ...)
		if not ok then
			warn("[HAC] World " .. modName .. ".play: " .. tostring(err))
		end
	end
end

local player = Players.LocalPlayer
local World = {}

World.onHatch = nil :: ((number, string) -> ())?
World.onWarm = nil :: ((number) -> ())?
World.hatching = {} :: { [number]: boolean }
World.readyChimes = {} :: { number } -- os.clock() of the egg-ready chimes played (last 5 s; Comfort H1 QA)

local READY_MARGIN = 1 -- server time is whole seconds; show Ready a moment late rather than early

local fx: Folder
local worldRoot: Instance

local STAGE_WORD = { snug = "Snug", crack = "Crack", peek = "Peek", ready = "Ready" }
local STAGE_KEY = { Snug = true, Crack = true, Peek = true, Ready = true }
local SHELL_KEY = { ShellTop = true, ShellBottom = true, Shard1 = true, Shard2 = true, Shard3 = true }

-- "sprout_ShellTop" / "ShellTop" -> "ShellTop" (v2 egg children may carry the egg-type prefix)
local function pieceKey(name: string): string
	return string.match(name, "([^_]+)$") or name
end

-- egg art, best first: Assets.Eggs/<eggType> (v2: stage children + shell pieces + glow + ring), the family's egg
-- in Assets.Eggs, Assets.EggArt (four stage Models), Assets.Egg (placeholder parts). -> (template?, kind)
local function eggSource(eggType: string, family: string): (Instance?, string)
	local assets = HAC:FindFirstChild("Assets")
	local eggs = assets and assets:FindFirstChild("Eggs")
	if eggs then
		local m = if eggType ~= "" then eggs:FindFirstChild(Eggs.artOf(eggType)) else nil -- suburban_classic wears suburban
		if not m and family ~= "" then
			local ok, famEgg = pcall(Eggs.familyEgg, family)
			m = if ok and famEgg then eggs:FindFirstChild(famEgg) else nil
		end
		if m and m:IsA("Model") then
			return m, "v2"
		end
	end
	local art = assets and assets:FindFirstChild("EggArt")
	if art then
		return art, "art"
	end
	return assets and assets:FindFirstChild("Egg"), "old"
end

-- authored transparency of a (cloned) part, remembered on its first visit
local function baseT(p: BasePart): number
	local t0 = p:GetAttribute("HAC_T0")
	if t0 == nil then
		t0 = p.Transparency
		p:SetAttribute("HAC_T0", t0)
	end
	return t0
end

-- plot helpers --------------------------------------------------------------------------------------
function World.ownPlot(): Model?
	local plots = worldRoot and worldRoot:FindFirstChild("Plots")
	if not plots then
		return nil
	end
	for _, p in plots:GetChildren() do
		if p:GetAttribute("OwnerUserId") == player.UserId then
			return p
		end
	end
	return nil
end

function World.plotOrigin(plot: Model): CFrame
	return (plot :: any).Floor.CFrame * CFrame.new(0, 0.5, 0)
end

function World.cellCFrame(plot: Model, x: number, z: number, r: number?): CFrame
	return World.plotOrigin(plot) * CFrame.new(Grid.cellToLocal(x, z)) * CFrame.Angles(0, (r or 0) * math.pi / 2, 0)
end

-- Free-build pass (worker 08): the pivot of a placed item at pose (cx, cz, rot) = what PlotService pivots every model
-- to (Grid.poseCFrame; a snapped pose equals cellCFrame(floor cx, floor cz, rot / 90) exactly).
function World.poseCFrame(plot: Model, cx: number, cz: number, rot: number?): CFrame
	return Grid.poseCFrame(World.plotOrigin(plot), cx, cz, rot or 0)
end

-- (cx, cz, rot) of a placed item model from its attributes (PoseCx / PoseCz / PoseRot; an older server without them:
-- CellX + 0.5, CellZ + 0.5, Rot * 90)
function World.modelPose(m: Instance): (number?, number?, number?)
	local cx, cz, rot = m:GetAttribute("PoseCx"), m:GetAttribute("PoseCz"), m:GetAttribute("PoseRot")
	if type(cx) == "number" and type(cz) == "number" then
		return cx, cz, if type(rot) == "number" then rot else 0
	end
	local x, z = m:GetAttribute("CellX"), m:GetAttribute("CellZ")
	if type(x) == "number" and type(z) == "number" then
		return x + 0.5, z + 0.5, (tonumber(m:GetAttribute("Rot")) or 0) * 90
	end
	return nil, nil, nil
end

-- The item / decor model at an EXACT pose centre (cx, cz) on a plot (optional id filter). Free items whose centres share
-- a floor cell never collide.
function World.findItemAt(plot: Model, cx: number, cz: number, id: string?): Model?
	for _, folderName in { "Items", "Decor" } do
		local f = plot:FindFirstChild(folderName)
		if f then
			for _, m in f:GetChildren() do
				if id == nil or m:GetAttribute("BuildingId") == id or m:GetAttribute("DecorId") == id then
					local px, pz = World.modelPose(m)
					if px == cx and pz == cz then
						return m
					end
				end
			end
		end
	end
	return nil
end

-- The model in cell (x, z): the one whose pose is that cell's centre, else (old behaviour) any model whose legacy cell
-- is (x, z). Prefer findItemAt with the exact pose.
function World.findItem(plot: Model, x: number, z: number): Model?
	if type(x) == "number" and type(z) == "number" then
		local exact = World.findItemAt(plot, x + 0.5, z + 0.5)
		if exact then
			return exact
		end
	end
	for _, folderName in { "Items", "Decor" } do
		local f = plot:FindFirstChild(folderName)
		if f then
			for _, m in f:GetChildren() do
				if m:GetAttribute("CellX") == x and m:GetAttribute("CellZ") == z then
					return m
				end
			end
		end
	end
	return nil
end

-- lookup used by the event / debug paths: exact pose when given, else the cell
local function itemFor(plot: Model, x: number?, z: number?, cx: number?, cz: number?, id: string?): Model?
	if type(cx) == "number" and type(cz) == "number" then
		return World.findItemAt(plot, cx, cz, id)
	end
	if type(x) == "number" and type(z) == "number" then
		return World.findItem(plot, x, z)
	end
	return nil
end

-- {id, x, z, r, cx, cz, rot} list read from a plot's Items folder (works for any player's plot)
function World.itemsOf(plot: Model): { any }
	local list = {}
	local f = plot:FindFirstChild("Items")
	if f then
		for _, m in f:GetChildren() do
			local id = m:GetAttribute("BuildingId")
			if id then
				local cx, cz, rot = World.modelPose(m)
				table.insert(list, {
					id = id, x = m:GetAttribute("CellX"), z = m:GetAttribute("CellZ"), r = m:GetAttribute("Rot"),
					cx = cx, cz = cz, rot = rot,
				})
			end
		end
	end
	return list
end

-- eggs -------------------------------------------------------------------------------------------
local function stageOf(progress: number, ready: boolean): string
	if ready then
		return "ready"
	elseif progress < 1 / 3 then
		return "snug"
	elseif progress < 2 / 3 then
		return "crack"
	end
	return "peek"
end
World.stageOf = stageOf

local cradles = {} -- [Model] = record

local function familyTint(fam: string): Color3
	local f = UI.FAMILY[fam]
	return UI.familyColor(f and f.color or "slate")
end

local function setPart(model: Model, name: string, visible: boolean, transparency: number?)
	local p = model:FindFirstChild(name)
	if p and p:IsA("BasePart") then
		p.Transparency = if visible then (transparency or 0) else 1
	end
end

-- egg pose + authored motions (art/export/egg_motions.json, docs/ART_PIPELINE.md) ------------------------
-- Pose = rotation about the egg's own Z (deg), lift (studs) and a non-uniform scale on every SpecialMesh, all about
-- the egg's bottom centre (EggArt mesh origin), which sits on the cradle's EggAnchor.
local FACE_PORCH = CFrame.Angles(0, math.pi, 0)
local function poseEgg(rec, rot: number, lift: number, sx: number, sy: number, sz: number)
	local egg = rec.egg
	if not (egg and egg.Parent and rec.anchorCF) then
		return
	end
	-- v2 eggs are modelled front = -Z (like all Blender art); every porch looks at the cradles from +Z, so turn them
	-- 180 degrees about Y (the window / sign / Peek hole / crack glow then face the player)
	local yaw = if rec.kind == "v2" then FACE_PORCH else CFrame.identity
	egg:PivotTo(rec.anchorCF * CFrame.new(0, lift, 0) * CFrame.Angles(0, 0, math.rad(rot)) * yaw * rec.pivotOff)
	local key = sx .. "," .. sy .. "," .. sz
	if rec.scaleKey ~= key then
		rec.scaleKey = key
		for mesh, base in rec.meshBase do
			mesh.Scale = Vector3.new(base.X * sx, base.Y * sy, base.Z * sz)
		end
	end
end

-- {duration, rotZ, lift, sx, sy, sz}; every step tweens from the previous key with Sine InOut (Bezier auto-clamped)
local IDLE_KEYS = { { 0.5, -4, 0, 1, 1, 1 }, { 0.5, 0, 0, 1, 1, 1 }, { 0.5, 4, 0, 1, 1, 1 }, { 0.5, 0, 0, 1, 1, 1 } }
local HATCH_KEYS = {
	{ 0.267, -3, 0, 1, 1, 1 }, { 0.267, 3, 0, 1, 1, 1 }, { 0.233, -5, 0, 1, 1, 1 }, { 0.233, 5, 0, 1, 1, 1 },
	{ 0.2, -8, 0, 1, 1, 1 }, { 0.2, 8, 0, 1, 1, 1 }, { 0.167, -11, 0, 1, 1, 1 }, { 0.167, 11, 0, 1, 1, 1 },
	{ 0.133, -14, 0, 1, 1, 1 }, { 0.033, -7, 0, 1, 1, 1 }, { 0.1, 14, 0, 1.075, 0.9, 1.075 },
	{ 0.1, 0, 0, 1.15, 0.8, 1.15 }, -- squash
	{ 0.2, 0, 0.6, 1.3, 1.35, 1.3 }, -- pop peak (t = 2.3 s): the building appears here
	{ 0.2, 0, 0.9, 0, 0, 0 }, -- gone (t = 2.5 s)
}
local HATCH_PEAK_STEP = 13
World.HATCH_KEYS = HATCH_KEYS

-- Plays keys from `from` (a key) as a chain of TweenService tweens on one NumberValue. Stops early when
-- rec.motionToken changes. onStep(i) after each step. Yields until done; returns false if cancelled.
local function playKeys(rec, keys, from, onStep: ((number) -> ())?): boolean
	local token = rec.motionToken
	local prev = from
	for i, k in keys do
		if rec.motionToken ~= token or not rec.egg then
			return false
		end
		local v = Instance.new("NumberValue")
		local a, b = prev, k
		local conn = v.Changed:Connect(function(t)
			poseEgg(rec, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t, a[4] + (b[4] - a[4]) * t, a[5] + (b[5] - a[5]) * t, a[6] + (b[6] - a[6]) * t)
		end)
		local tw = TweenService:Create(v, TweenInfo.new(k[1], Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), { Value = 1 })
		rec.tween = tw
		tw:Play()
		tw.Completed:Wait()
		conn:Disconnect()
		v:Destroy()
		if rec.motionToken ~= token then
			return false
		end
		prev = k
		if onStep then
			onStep(i)
		end
	end
	return true
end

local REST = { 0, 0, 0, 1, 1, 1 }

local function stopWobble(rec)
	rec.motionToken = (rec.motionToken or 0) + 1
	rec.idle = false
	if rec.tween then
		rec.tween:Cancel()
		rec.tween = nil
	end
	if rec.egg and rec.anchorCF and not rec.playing then
		poseEgg(rec, 0, 0, 1, 1, 1)
	end
end

-- idle rock for a Ready egg (egg_idle: -4, 0, +4, 0 deg, 0.5 s each, loop). Never with reduced motion.
local function startWobble(rec)
	if rec.idle or rec.playing or UI.Motion.reduced or not rec.egg then
		return
	end
	stopWobble(rec)
	rec.idle = true
	local token = rec.motionToken
	task.spawn(function()
		while rec.motionToken == token and rec.egg and rec.egg.Parent do
			if not playKeys(rec, IDLE_KEYS, REST) then
				break
			end
		end
	end)
end

-- M10 A01: a locked cradle is drawn faded (local only), so it never reads as an empty unlocked one beside it. Also
-- (re)hides the placeholder Base / Nest under the art: with streaming a part can arrive after the art was made.
local function applyLockLook(rec)
	local art = rec.cradleArt
	if not (art and art.Parent) then
		return
	end
	for _, n in { "Base", "Nest" } do
		local p = rec.model:FindFirstChild(n)
		if p and p:IsA("BasePart") then
			p.LocalTransparencyModifier = 1
		end
	end
	local v = if rec.model:GetAttribute("Unlocked") == true then 0 else 0.6
	for _, d in art:GetDescendants() do
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = v
		end
	end
end

-- Cradle art: a local CradleArt clone sits on the porch where the placeholder cradle stands; the placeholder's
-- Base / Nest are hidden locally (LocalTransparencyModifier, Base keeps its collision). The egg then sits on the
-- art's EggAnchor (egg bottom 0.40 above the cradle pivot). Without CradleArt the placeholder and its EggAnchor stay.
local function ensureCradleArt(rec)
	if rec.cradleArt and rec.cradleArt.Parent then
		return
	end
	local assets = HAC:FindFirstChild("Assets")
	local src = assets and assets:FindFirstChild("CradleArt")
	local c = rec.model
	local base = c:FindFirstChild("Base")
	if not (src and base and base:IsA("BasePart")) then
		return
	end
	local art = src:Clone()
	for _, d in art:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored, d.CanCollide, d.CanQuery, d.CanTouch = true, false, false, false
		end
	end
	-- the placeholder base is a cylinder lying on its side (axis X turned up): its height is Size.X
	local bottom = base.Position - Vector3.new(0, base.Size.X / 2, 0)
	local pivotOff = src:GetPivot() -- asset space: mesh origin is (0,0,0)
	art:PivotTo(CFrame.new(bottom) * pivotOff)
	art.Name = "CradleArt_" .. c:GetFullName():gsub("%.", "_")
	art.Parent = fx
	rec.cradleArt = art
	local ea = art:FindFirstChild("EggAnchor")
	rec.artAnchor = if ea and ea:IsA("BasePart") then CFrame.new(ea.Position) else nil
	c.Destroying:Connect(function()
		art:Destroy()
	end)
	applyLockLook(rec)
end

local function renderEgg(rec)
	local c = rec.model
	local uid = c:GetAttribute("EggUid") or ""
	if rec.playing then
		return -- the hatch motion owns the egg until it ends (then renderEgg runs again)
	end
	if uid == "" or uid == rec.hatchedUid then
		-- no egg, or the one a hatch sequence just finished (the server's clear may still be on its way)
		stopWobble(rec)
		if rec.egg then
			rec.egg:Destroy()
			rec.egg = nil
		end
		rec.stage = nil
		return
	end
	-- StreamingEnabled: the cradle's parts may arrive after the model; wait for the anchor
	ensureCradleArt(rec)
	local anchorPart = c:FindFirstChild("EggAnchor") or c.PrimaryPart
	if not anchorPart and not rec.artAnchor then
		return
	end
	local anchorCF = rec.artAnchor or (anchorPart :: BasePart).CFrame
	if rec.egg and rec.anchorCF ~= anchorCF then
		rec.anchorCF = anchorCF
		if not rec.idle then
			poseEgg(rec, 0, 0, 1, 1, 1)
		end
	end
	-- M10 (A31): the art follows EggType / Family as well as EggUid (an egg drawn while EggType was still "" is the
	-- generic EggArt; when the type arrives, the egg is drawn again with its own art)
	local src, kind = eggSource(c:GetAttribute("EggType") or "", c:GetAttribute("Family") or "")
	if not rec.egg or rec.eggUid ~= uid or rec.eggSrc ~= src then
		if rec.egg then
			stopWobble(rec)
			rec.egg:Destroy()
		end
		rec.eggSrc = src
		rec.kind = kind
		rec.art = kind ~= "old"
		-- v2 / EggArt: mesh origin = egg bottom centre, so pivot the model by its own pivot's offset from that
		-- origin. Old placeholder Egg: keep the old behaviour (its pivot goes on the anchor).
		rec.pivotOff = if src and kind ~= "old" then src:GetPivot() else CFrame.identity
		local egg: Model
		if src then
			egg = src:Clone()
		else
			egg = Instance.new("Model")
			local p = Instance.new("Part")
			p.Name = "Shell"
			p.Shape = Enum.PartType.Ball
			p.Size = Vector3.new(2.4, 2.4, 2.4)
			p.Parent = egg
		end
		for _, d in egg:GetDescendants() do
			if d:IsA("BasePart") then
				d.Anchored = true
				d.CanCollide = false
				d.CanQuery = false
				d.CanTouch = false
			end
		end
		rec.anchorCF = anchorCF
		rec.meshBase = {}
		rec.scaleKey = nil
		for _, d in egg:GetDescendants() do
			if d:IsA("SpecialMesh") then
				rec.meshBase[d] = d.Scale
			end
		end
		egg.Name = "Egg_" .. c.Name
		egg.Parent = fx
		rec.egg = egg
		rec.eggUid = uid
		rec.stage = nil
		poseEgg(rec, 0, 0, 1, 1, 1)
	end
	local startedAt = c:GetAttribute("StartedAt") or 0
	local readyAt = c:GetAttribute("ReadyAt") or 0
	local now = State.now()
	local total = math.max(readyAt - startedAt, 0)
	local progress = if total <= 0 then 1 else math.clamp((now - startedAt) / total, 0, 1)
	local ready = now >= readyAt + (if total <= 0 then 0 else READY_MARGIN)
	local stage = stageOf(progress, ready)
	rec.progress, rec.ready, rec.remaining = progress, ready, math.max(0, readyAt + READY_MARGIN - now)
	if stage == rec.stage then
		return
	end
	local prevStage = rec.stage
	rec.stage = stage
	local egg = rec.egg
	-- one soft pulse when an egg turns Ready while the player is here (not on join: then prevStage is nil)
	if stage == "ready" and prevStage ~= nil and prevStage ~= "ready" and rec.own and rec.anchorCF then
		local fam = c:GetAttribute("Family") or ""
		fxCall("Fx", "egg_ready_pulse", rec.anchorCF * CFrame.new(0, 3.2, 0), { family = fam })
		-- Comfort H1: several eggs turning Ready together play ONE chime (each still pulses at its cradle). 1.5 s, not
		-- 1: the 1 Hz stage pass can split one second's eggs over two passes.
		local t = os.clock()
		local chimes = World.readyChimes
		local last = chimes[#chimes]
		if last == nil or t - last >= 1.5 then
			fxCall("Sfx", "egg_ready_pulse", { family = fam })
			table.insert(chimes, t)
			while #chimes > 0 and t - chimes[1] > 5 do
				table.remove(chimes, 1)
			end
		end
	end
	if rec.kind == "v2" then
		-- v2 egg: one stage child visible (+ CrackGlow only when Ready, Ring always); shell pieces stay hidden until a
		-- hatch sequence shows them (LocalTransparencyModifier, which the sequence drives); Root untouched
		local word = STAGE_WORD[stage]
		local tint = familyTint(c:GetAttribute("Family") or "")
		for _, child in egg:GetChildren() do
			local key = pieceKey(child.Name)
			local parts = if child:IsA("BasePart") then { child } else {}
			for _, d in child:GetDescendants() do
				if d:IsA("BasePart") then
					table.insert(parts, d)
				end
			end
			for _, d in parts do
				if STAGE_KEY[key] then
					local t0 = baseT(d)
					d.Transparency = if key == word then (if t0 < 1 then t0 else 0) else 1
					if d.Name == "RoofTip" then
						d.Color = tint
					end
				elseif key == "CrackGlow" then
					local t0 = baseT(d)
					d.Transparency = if stage == "ready" then (if t0 < 1 then t0 else 0) else 1
				elseif key == "Ring" then
					local t0 = baseT(d) -- starters' glow ring: shown in every stage (ImportEggs ships it hidden)
					d.Transparency = if t0 < 1 then t0 else 0
				elseif SHELL_KEY[key] then
					-- ImportEggs ships every non-Snug child at Transparency 1: make the shell pieces "visible" and keep
					-- them hidden through LocalTransparencyModifier, which HatchSequence fades at the pop
					d.Transparency = 0
					d.LocalTransparencyModifier = 1
				end
			end
		end
		if stage == "ready" then
			startWobble(rec)
		else
			stopWobble(rec)
		end
		return
	end
	if rec.art then
		-- EggArt: show the child Model of this stage, hide the other three; tint every RoofTip by family
		local word = STAGE_WORD[stage]
		local tint = familyTint(c:GetAttribute("Family") or "")
		for _, w in STAGE_WORD do
			local node = egg:FindFirstChild(w)
			if node then
				for _, d in node:GetDescendants() do
					if d:IsA("BasePart") then
						d.Transparency = if w == word then 0 else 1
						if d.Name == "RoofTip" then
							d.Color = tint
						end
					end
				end
			end
		end
		if stage == "ready" then
			startWobble(rec)
		else
			stopWobble(rec)
		end
		return
	end
	local n = ({ snug = 0, crack = 2, peek = 3, ready = 3 })[stage]
	for i = 1, 3 do
		setPart(egg, "Crack" .. i, i <= n)
	end
	local tip = egg:FindFirstChild("RoofTip")
	if tip and tip:IsA("BasePart") then
		tip.Transparency = if stage == "peek" or stage == "ready" then 0 else 1
		tip.Color = familyTint(c:GetAttribute("Family") or "")
	end
	setPart(egg, "Glow", stage == "ready", 0.75)
	if stage == "ready" then
		startWobble(rec)
	else
		stopWobble(rec)
	end
end

-- cradle status (one place for both the compact prompt and the fallback panel) ---------------------------------
-- -> (show, word, mode); mode: "lock" | "warm" (Add egg) | "hatch" | "chip" (stage + timer) | "none" (word only)
local function cradleMode(rec, index: number): (boolean, string, string)
	local c = rec.model
	local unlocked = c:GetAttribute("Unlocked") == true
	local uid = c:GetAttribute("EggUid") or ""
	local s = State.state
	local shelfCount = s and s.shelf and #s.shelf or 0
	local fresh = rec.openedAt ~= nil and os.clock() - rec.openedAt < 8
	if not unlocked then
		-- only the NEXT locked cradle shows its lock chip (five cradles on one porch must not pile up prompts)
		local nextLocked = (s and s.cradles and tonumber(s.cradles.unlocked) or 2) + 1
		return index == nextLocked, "Locked", "lock"
	elseif uid == "" then
		if shelfCount > 0 then
			return true, if fresh then "New cradle!" else "Empty", "warm"
		elseif fresh then
			return true, "New cradle!", "none"
		end
		return false, "", "none"
	elseif World.hatching[index] then
		return true, "Hatching", "none"
	elseif rec.ready then
		return true, "Ready", "hatch"
	end
	return true, STAGE_WORD[rec.stage or "snug"], "chip"
end

local function activateCradle(rec, index: number)
	local _, _, mode = cradleMode(rec, index)
	if mode == "hatch" then
		local uid = rec.model:GetAttribute("EggUid")
		if World.onHatch and uid and uid ~= "" then
			World.onHatch(index, uid)
		end
	elseif mode == "warm" then
		if World.onWarm then
			World.onWarm(index)
		end
	end
end

-- compact prompt per own cradle (E4's Prompts.register(id, opts); getState fields: status, action, icon, enabled,
-- timer, target). Prompt ids "cradle1".."cradle5": one owner per id (the record that registered it), so a plot
-- change can never unregister the new plot's prompt.
local promptOwner: { [string]: any } = {}
local function registerCradlePrompt(rec, index: number): boolean
	if not (Prompts and type(Prompts.register) == "function") then
		return false
	end
	local id = "cradle" .. index
	local activate = UI.debounce(function()
		activateCradle(rec, index)
	end, 0.4)
	local ok, err = pcall(Prompts.register, id, {
		kind = "cradle",
		owner = player.UserId,
		range = Prompts.CRADLE_RANGE, -- the whole porch row is in reach from its middle (Prompts.luau)
		anchor = function(): Vector3?
			local base = rec.model.PrimaryPart or rec.model:FindFirstChild("Base")
			-- M10: with no egg the chip (lock, "New cradle!", "Empty") sits on its own cradle; the old egg-height lift
			-- floated it up between two cradles, so it read as belonging to the neighbour
			local lift = 1.2
			-- fix pass B (QA-B bug 9): with an egg, just above the egg's own top (the fixed lift floated chips ~130 px
			-- above a ready egg, over the next cradle)
			local egg = rec.egg
			if egg and egg.Parent and egg:IsA("Model") then
				-- M10: v2 / v3 egg parts are 1-stud proxies with file meshes, so the bounding box is not the art; the
				-- art height above the egg's bottom-centre pivot is the `Height` attribute (studio/SetEggHeights.luau)
				local h = egg:GetAttribute("Height")
				if type(h) == "number" then
					return egg:GetPivot().Position + Vector3.new(0, h + 0.4, 0)
				end
				local ok, cf, size = pcall(egg.GetBoundingBox, egg)
				if ok then
					return cf.Position + Vector3.new(0, size.Y / 2 + 0.4, 0)
				end
			end
			return if base and base:IsA("BasePart") then base.Position + Vector3.new(0, lift, 0) else nil
		end,
		-- fix pass B (QA-B bug 9): the ACTION button sits beside its own egg (the screen-right side of the egg's box,
		-- at its middle), not ~1 cradle above it over the next cradle; nil (no egg) = above, as before
		sideAnchor = function(): Vector3?
			local egg = rec.egg
			local cam = workspace.CurrentCamera
			if not (egg and egg.Parent and cam) then
				return nil
			end
			local ok, cf, size = pcall(function()
				if egg:IsA("Model") then
					return egg:GetBoundingBox()
				end
				return (egg :: BasePart).CFrame, (egg :: BasePart).Size
			end)
			if not ok then
				return nil
			end
			local r = math.max(size.X, size.Z) / 2 + 0.2
			return cf.Position + cam.CFrame.RightVector * r
		end,
		getState = function(): any
			if not rec.own or World.quiet or (rec.playing and rec.seqCtx ~= nil) then
				return nil -- placing, or a hatch sequence owns this cradle (the egg is already cleared server-side)
			end
			local show, word, mode = cradleMode(rec, index)
			if not show then
				return nil
			elseif mode == "hatch" then
				-- priority 1: a Ready cradle in reach takes the one button ahead of an empty one (Comfort H1)
				return { status = word, action = "Hatch", icon = "egg", enabled = true, target = "hatch" .. index, priority = 1 }
			elseif mode == "warm" then
				return { status = word, action = "Add egg", enabled = true, target = "warm" .. index }
			elseif mode == "chip" then
				return { status = word, icon = "clock", enabled = false, timer = rec.remaining or 0 }
			elseif mode == "lock" then
				return { status = cradleLockText(index), icon = "lock", enabled = false }
			end
			return { status = word, enabled = false }
		end,
		onActivate = activate,
	})
	if not ok then
		warn("[HAC] World: Prompts.register failed, using cradle panels: " .. tostring(err))
		return false
	end
	promptOwner[id] = rec
	rec.promptId = id
	return true
end

local function unregisterCradlePrompt(rec)
	local id = rec.promptId
	rec.promptId = nil
	if id and promptOwner[id] == rec then
		promptOwner[id] = nil
		if Prompts and type(Prompts.unregister) == "function" then
			pcall(Prompts.unregister, id)
		end
	end
end

-- FALLBACK cradle billboards (own plot only: they hold buttons), used only when Prompts is absent ----------------
local function buildBillboard(rec, index: number)
	local Pack = UI.Pack
	local bb = UI.new("Frame", { Name = "Cradle" .. index, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Size = UDim2.fromOffset(260, 130) })
	local col = UI.new("Frame", { Name = "Col", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, 0), Size = UDim2.fromOffset(150, 110), Parent = bb })
	local badge = Pack.Badge.new({ text = "Opens in:", variant = "md", family = "slate", static = true, shine = false, width = 120, parent = col })
	badge.Root.AnchorPoint = Vector2.new(0.5, 0)
	badge.Root.Position = UDim2.new(0.5, 0, 0, 0)
	local chip = Pack.Chip.new({ text = "0:00", icon = UI.ICON.clock, variant = "sm", family = "slate", static = true, shine = false, width = 120, parent = col })
	chip.Root.AnchorPoint = Vector2.new(0.5, 0)
	chip.Root.Position = UDim2.new(0.5, 0, 0, 49)
	UI.guardImage(chip.Face:FindFirstChild("Icon"), "clock")
	local hatch = Pack.Button.new({
		text = "Hatch",
		variant = "sm",
		family = "green",
		width = 130,
		icon = UI.ICON.egg,
		parent = col,
		onClick = UI.debounce(function()
			local uid = rec.model:GetAttribute("EggUid")
			if World.onHatch and uid and uid ~= "" then
				World.onHatch(index, uid)
			end
		end, 0.4),
	})
	hatch.Root.AnchorPoint = Vector2.new(0.5, 0)
	hatch.Root.Position = UDim2.new(0.5, 0, 0, 49)
	UI.guardImage(hatch.Face:FindFirstChild("Icon"), "egg")
	hatch.Root.Name = "Hatch"
	UI.tagTarget(hatch.Root, "hatch" .. index)
	local warm = Pack.Button.new({
		text = "Add egg",
		variant = "sm",
		family = "amber",
		width = 130,
		parent = col,
		onClick = UI.debounce(function()
			if World.onWarm then
				World.onWarm(index)
			end
		end, 0.4),
	})
	warm.Root.AnchorPoint = Vector2.new(0.5, 0)
	warm.Root.Position = UDim2.new(0.5, 0, 0, 49)
	warm.Root.Name = "Warm"
	UI.tagTarget(warm.Root, "warm" .. index)
	local lock = UI.new("Frame", { Name = "Lock", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 49), Size = UDim2.fromOffset(150, 50), Parent = col })
	local lockIcon = UI.icon("lock", 36)
	lockIcon.Position = UDim2.fromOffset(0, 7)
	lockIcon.Parent = lock
	UI.label(cradleLockText(index), 16, { Name = "LockText", Position = UDim2.fromOffset(38, 0), Size = UDim2.new(1, -38, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = lock })
	-- world pointer slot (Hud's coach shows a hand here during the tutorial)
	local hand = UI.icon("hand", 48)
	hand.Name = "Pointer"
	hand.AnchorPoint = Vector2.new(0, 0.5)
	hand.Position = UDim2.new(0.5, 66, 0, 76)
	hand.Rotation = 0
	hand.Visible = false
	hand.Parent = bb
	local pin = UI.pin(bb, function()
		local base = rec.model.PrimaryPart or rec.model:FindFirstChild("Base")
		-- above the egg top (EggArt is 3.6 tall on a 0.4 anchor; the old egg ended about 2.4 above the base)
		local lift = if rec.cradleArt then 4.6 else 2.5
		return if base and base:IsA("BasePart") then base.Position + Vector3.new(0, lift, 0) else nil
	end, 140, { clamp = true })
	rec.bb = { gui = bb, pin = pin, badge = badge, chip = chip, hatch = hatch, warm = warm, lock = lock, pointer = hand }
end

local function refreshBillboard(rec, index: number)
	local b = rec.bb
	if not b then
		return
	end
	local show, word, mode = cradleMode(rec, index)
	-- while a hatch sequence owns this cradle the panel hides: the server has already cleared the egg (it would say
	-- "Empty / Add egg") and the panel sits right where the building rises
	b.pin.show = show and not World.quiet and not (rec.playing and rec.seqCtx ~= nil)
	-- M12 B36 (owner change 5): a warming nest reads "Opens in:" over its m:ss chip, never a stage name ("Snug", "Peek");
	-- at ready the mode is "hatch" (Hatch button), so the chip (and "Opens in: 0:00") is never shown then
	local badgeText = if mode == "chip" then "Opens in:" else word
	if b.badge.Label.Text ~= badgeText then
		b.badge.Label.Text = badgeText
	end
	b.chip.Root.Visible = mode == "chip"
	b.hatch.Root.Visible = mode == "hatch"
	b.warm.Root.Visible = mode == "warm"
	b.lock.Visible = mode == "lock"
	if mode == "lock" then
		local lt = b.lock:FindFirstChild("LockText")
		local want = cradleLockText(index)
		if lt and lt.Text ~= want then
			lt.Text = want
		end
	end
	if mode == "chip" then
		local t = UI.mmss(rec.remaining or 0)
		if b.chip.Label.Text ~= t then
			b.chip.Label.Text = t
		end
	end
end

World.quiet = false
-- hide cradle panels / prompts while placing (the plot is the focus)
function World.setQuiet(on: boolean)
	World.quiet = on
	if Prompts and type(Prompts.setSuppressed) == "function" then
		pcall(Prompts.setSuppressed, "world_quiet", on == true)
	end
	for _, rec in cradles do
		refreshBillboard(rec, rec.index)
	end
end

function World.setPointer(index: number?)
	for c, rec in cradles do
		if rec.bb then
			rec.bb.pointer.Visible = (index ~= nil and rec.index == index)
		end
	end
end

-- a cradle just unlocked (Maple Lane): "New cradle!" on its panel for 8 s and, with motion on, one soft ring.
-- Called by Hud on the goal's false -> true state change only (never from attributes: a rejoin resets them).
function World.celebrateCradle(rec)
	rec.openedAt = os.clock()
	if rec.bb then
		local b = rec.bb.badge
		b.Root.Size = UDim2.fromOffset(150, b.Root.Size.Y.Offset)
	end
	refreshBillboard(rec, rec.index)
	task.delay(8.1, function()
		if rec.bb then
			rec.bb.badge.Root.Size = UDim2.fromOffset(120, rec.bb.badge.Root.Size.Y.Offset)
		end
		refreshBillboard(rec, rec.index)
	end)
	local base = rec.model.PrimaryPart or rec.model:FindFirstChild("Base")
	if UI.Motion.reduced or not (base and base:IsA("BasePart")) then
		return
	end
	local ring = Instance.new("Part")
	ring.Name = "CradleRing"
	ring.Shape = Enum.PartType.Cylinder
	ring.Anchored, ring.CanCollide, ring.CanQuery, ring.CanTouch = true, false, false, false
	ring.Material = Enum.Material.Neon
	ring.Color = UI.familyColor("amber")
	ring.Transparency = 0.3
	ring.Size = Vector3.new(0.3, 4, 4)
	ring.CFrame = CFrame.new(base.Position + Vector3.new(0, 0.4, 0)) * CFrame.Angles(0, 0, math.pi / 2)
	ring.Parent = fx
	local t = TweenService:Create(ring, TweenInfo.new(1.2, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Size = Vector3.new(0.3, 14, 14), Transparency = 1 })
	t.Completed:Connect(function()
		ring:Destroy()
	end)
	t:Play()
end

-- Maple Lane sign: the server sets Sign.MapleLane; the client adds a maple-coloured plank with the street name
-- (parts only, so every capture and device shows it) on the own plot's sign and on every other plot too.
local function applySign(plot: Model)
	local sign = plot:FindFirstChild("Sign")
	if not sign then
		return
	end
	local key = "MapleSign_" .. plot.Name
	local old = fx:FindFirstChild(key)
	local on = sign:GetAttribute("MapleLane") == true
	if not on then
		if old then
			old:Destroy()
		end
		return
	end
	if old then
		return
	end
	local board = sign:FindFirstChild("Board")
	if not (board and board:IsA("BasePart")) then
		return
	end
	local m = Instance.new("Model")
	m.Name = key
	local function part(name, size, cf, color)
		local p = Instance.new("Part")
		p.Name = name
		p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch = true, false, false, false
		p.Size = size
		p.CFrame = cf
		p.Color = color
		p.Material = Enum.Material.SmoothPlastic
		p.Parent = m
		return p
	end
	-- M15 PB SG1: the plank is the kit's street-name board (src/shared/SignKit.luau), sized from the word, both faces
	local SignKit = require(Shared:WaitForChild("SignKit"))
	local bs = board.Size
	local need = SignKit.boardSize("street", "Maple Lane")
	local plank = part("Plank", Vector3.new(need.X, need.Y, 0.4), board.CFrame * CFrame.new(0, bs.Y * 0.5 + need.Y * 0.5 + 0.2, 0), Color3.fromHex(SignKit.STYLES.street.board))
	for i = -1, 1 do
		-- three maple "leaves" (rotated squares) on top of the plank
		part("Leaf", Vector3.new(0.9, 0.9, 0.3), plank.CFrame * CFrame.new(i * (need.X * 0.3), need.Y * 0.5 + 0.5, 0) * CFrame.Angles(0, 0, math.rad(45)), Color3.fromRGB(200, 60, 40))
	end
	for _, face in { Enum.NormalId.Front, Enum.NormalId.Back } do
		SignKit.apply(plank, face, "street", "Maple Lane")
	end
	m.Parent = fx
end
World.applySign = applySign

-- Built-in (legacy) hatch moment, used by Hud only when HatchSequence is absent or refuses to play:
-- the authored egg_hatch motion (2.5 s; pop peak at 2.3 s, when the caller shows the building).
-- Reduced motion: only the squash / pop / vanish steps (0.4 s, peak at 0.3 s). Does not yield.
-- Returns the seconds from now to the pop peak (0 when there is no egg to animate).
local function endPlaying(rec)
	rec.playing = false
	rec.scaleKey = nil
	if rec.egg and (rec.model:GetAttribute("EggUid") or "") ~= rec.eggUid then
		rec.egg:Destroy()
		rec.egg = nil
		rec.stage = nil
	elseif rec.egg then
		poseEgg(rec, 0, 0, 1, 1, 1)
		rec.stage = nil
	end
	renderEgg(rec)
end

function World.playHatch(index: number): number
	for _, rec in cradles do
		if rec.index == index and rec.own and rec.egg then
			stopWobble(rec)
			rec.playing = true
			local keys = HATCH_KEYS
			local peakStep = HATCH_PEAK_STEP
			if UI.Motion.reduced then
				keys = table.move(HATCH_KEYS, 12, 14, 1, {})
				peakStep = 2
			end
			local peak = 0
			for i = 1, peakStep do
				peak += keys[i][1]
			end
			local token = rec.motionToken
			task.spawn(function()
				playKeys(rec, keys, REST)
				if rec.motionToken == token then
					endPlaying(rec)
				end
			end)
			return peak
		end
	end
	return 0
end

-- the Hatch request failed: stop the motion and put the egg back
function World.cancelHatch(index: number)
	for _, rec in cradles do
		if rec.index == index and rec.own and rec.playing then
			stopWobble(rec)
			endPlaying(rec)
		end
	end
end

-- HatchSequence host (W2): whoever starts a sequence (Hud's Hatch flow, or the observer below), World hands the egg
-- over for its duration: the idle rock stops, renderEgg leaves the egg alone (rec.playing), and the sequence gets the
-- egg's anchor + the local cradle art. On release: success = the egg hatched (drop it, and do not show this uid again
-- even if the server's clear arrives later); otherwise the sequence already put the egg back, so re-render it.
local function claimForSequence(ctx): boolean?
	local rec = ctx and cradles[ctx.cradle]
	if not rec then
		return nil -- not a cradle World knows: let the sequence run on its own data
	end
	if rec.playing then
		return false -- the built-in motion (World.playHatch) or another sequence owns this egg
	end
	stopWobble(rec)
	rec.playing = true
	rec.seqCtx = ctx
	refreshBillboard(rec, rec.index)
	ctx.anchorCF = ctx.anchorCF or rec.anchorCF
	ctx.eggOriginCF = ctx.eggOriginCF or rec.anchorCF
	ctx.cradleArt = ctx.cradleArt or rec.cradleArt
	if ctx.onSkip == nil and rec.own then
		ctx.onSkip = function()
			-- the skip tap must not also select the building behind the egg
			local Placement = optionalModule("Placement") -- loaded long before any tap (no require cycle at runtime)
			if Placement then
				Placement.suppressTapUntil = math.max(Placement.suppressTapUntil or 0, os.clock() + 0.6)
			end
		end
	end
	return true
end

local function releaseFromSequence(ctx, _reason: string, success: boolean)
	local rec = ctx and cradles[ctx.cradle]
	if not (rec and rec.seqCtx == ctx) then
		return
	end
	rec.seqCtx = nil
	rec.playing = false
	rec.scaleKey = nil
	if success then
		rec.hatchedUid = rec.eggUid
		if rec.egg then
			rec.egg:Destroy()
		end
		rec.egg = nil
		rec.eggUid = nil
	elseif rec.egg then
		poseEgg(rec, 0, 0, 1, 1, 1)
	end
	rec.stage = nil
	renderEgg(rec)
	refreshBillboard(rec, rec.index)
end

-- another player's egg just hatched (its Ready egg's uid cleared while its owner is still here): cheap pop + rise,
-- no card, quiet beyond 60 studs. The rolled building is not public, so no miniature unless a result is known.
local function observeHatch(plot: Model, rec)
	if not (HatchSequence and rec.egg and rec.egg.Parent and rec.ready and not rec.playing) then
		return false
	end
	local owner = plot:GetAttribute("OwnerUserId")
	if not (type(owner) == "number" and owner ~= 0 and Players:GetPlayerByUserId(owner)) then
		return false -- the plot is being reset (owner left), not hatched
	end
	local c = rec.model
	local ok, handle = pcall(HatchSequence.play, {
		cradle = c,
		eggModel = rec.egg,
		eggType = c:GetAttribute("EggType"),
		family = c:GetAttribute("Family"),
		reducedMotion = UI.Motion.reduced,
		observer = true,
	})
	if not ok then
		warn("[HAC] World observer hatch: " .. tostring(handle))
	end
	return ok and handle ~= nil
end

local function trackCradle(plot: Model, c: Model, own: boolean)
	if cradles[c] then
		cradles[c].own = own
		return
	end
	local index = tonumber(string.match(c.Name, "%d+")) or 0
	local rec = { model = c, index = index, own = own }
	cradles[c] = rec
	for _, a in { "EggUid", "EggType", "ReadyAt", "StartedAt", "Family", "Unlocked" } do
		c:GetAttributeChangedSignal(a):Connect(function()
			if a == "Unlocked" then
				applyLockLook(rec)
			elseif a == "EggUid" then
				World.hatching[index] = nil
				if not rec.own and (c:GetAttribute("EggUid") or "") == "" then
					observeHatch(plot, rec) -- if it starts, renderEgg below leaves the egg to the sequence
				end
			end
			renderEgg(rec)
			refreshBillboard(rec, index)
		end)
	end
	c.ChildAdded:Connect(function()
		ensureCradleArt(rec)
		applyLockLook(rec) -- a streamed-in Base / Nest under existing art
		renderEgg(rec)
		refreshBillboard(rec, index)
	end)
	ensureCradleArt(rec)
	renderEgg(rec)
end

-- star stages --------------------------------------------------------------------------------------
-- stage n is shown at >= n stars. Stage 2 is `stage2_flowers` (classic art) or `stage2_extras` (themed art); any
-- stage may be missing (themed buildings may ship only stage1_lights).
local STAGE_PARTS = { { "stage1_lights" }, { "stage2_flowers", "stage2_extras" }, { "stage3_resident" } }
local ALWAYS_LIT_THEMES = { contemporary = true, cyberpunk = true, victorian = true, artdeco = true, medieval = true, japanese = true, industrial = true, void = true }
World.ALWAYS_LIT_THEMES = ALWAYS_LIT_THEMES -- Preview (hatch card, Inventory thumbnails) follows the same rule

local function stageNodes(m: Model, n: number): { Instance }
	local out = {}
	for _, name in STAGE_PARTS[n] or {} do
		local node = m:FindFirstChild(name, true)
		if node then
			table.insert(out, node)
		end
	end
	return out
end

-- Window lights (M10 A14, ruling R-W1, docs/m10/A14_window_lights.md). applyStars(m, ramp?) is THE function that
-- decides a rendered building's look; every render path calls it (trackItem on join / place / Move / Store-then-Place /
-- streamed parts / any plot, the Stars signal, popStage, the day / night crossing). Stage-1 lights (stage1_lights
-- nodes, Anim parts with StarStage 1, Emissive Anim parts) are never hidden and stay Neon; only their colour changes:
-- full (the authored colour, attribute HAC_C0) when World.windowWarm(...) says so, else soft (40 % toward a deep amber,
-- so by day it reads as a dim warm glow, not dark glass; tuned from A14 captures).
-- WIN.festive = the snowfall event (M10 A26, set in World.start from HAC.Event_snowfall; its roof swap is SNOW.look,
-- called at the end of applyStars). Real lights: at night only, one PointLight in a Legendary / Mythic / Celestial
-- building, at most World.LAMP[rarity].cap per plot in that rarity's pool (MotionPlan.LAMP). Event-driven only: no
-- per-frame work. Lighting itself is never touched here.
local WIN = { soft = 0.4, dim = Color3.fromRGB(140, 60, 20), coolSoft = 0.62, ramp = 0.6,
	glow = 2.8, glowTex = "rbxasset://textures/whiteCircle.png",
	-- M11 B13 World.windowPulse peak (round 2, tuned from captures): VertexColor = pulseGold x pulseDay | pulseNight for
	-- warm lights (gold: the renderer's tone curve lifts G steeply, so G and B start low; measured peak pixels about
	-- (244, 188, 45) by day, (237, 166, 26) at night, never clipped white), the light's own hue (c0 / its largest
	-- channel) for cool ones. At night the idle window is already near white, so the extra brightness there is one
	-- PointLight per building (pulseLight x level, range pulseRange): a gold glow on the walls and the snow around it
	pulseGold = Vector3.new(1, 0.46, 0.09), pulseDay = 2.4, pulseNight = 2.8, pulseLight = 0.8, pulseRange = 10,
	night = false, festive = false, models = setmetatable({}, { __mode = "k" }) :: { [Model]: boolean },
	tweens = {} :: { [Instance]: Tween } } -- the running ramp per light / mesh: a direct write cancels it (M11 B13)

-- M14 wave 3 (MC2, contract 5d, D5 2.4): the night PointLight per rarity (which per-plot pool, its cap, the light) and
-- the pool rule live, pure and spec-checked, in MotionPlan (MotionPlan.LAMP / lampFor). Mythic / Celestial share today's
-- pool of two (exactly as before wave 3); Legendaries get their own, dimmer pool of two.
World.LAMP = MotionPlan.LAMP

World.farCheck = nil :: ((Model) -> boolean)? -- M14 L3: set by FarPlots.start (is this building on a far plot?)
function World.isNight(): boolean -- M14 L3: FarPlots gives a window light back in the current day / night state
	return WIN.night
end

-- one light property: ramped (the tween is kept so a later direct write can cancel it) or set at once, cancelling a ramp
-- still running on it (Tween:Cancel leaves the current value, so the value is written explicitly after it)
local function lightSet(inst: Instance, prop: string, value: any, ramp: boolean)
	local running = WIN.tweens[inst]
	if ramp then
		local tw = TweenService:Create(inst, TweenInfo.new(WIN.ramp, Enum.EasingStyle.Quad), { [prop] = value })
		WIN.tweens[inst] = tw
		tw.Completed:Once(function()
			if WIN.tweens[inst] == tw then
				WIN.tweens[inst] = nil
			end
		end)
		tw:Play()
		return
	end
	if running then
		WIN.tweens[inst] = nil
		running:Cancel()
	end
	if (inst :: any)[prop] ~= value then
		(inst :: any)[prop] = value
	end
end

-- the rule, pure: fully warm at >= 1 Like star, on an always-lit building, at night, or during a festive event
function World.windowWarm(stars: number, alwaysLit: boolean, night: boolean, festive: boolean): boolean
	return stars >= 1 or alwaysLit or night or festive
end
assert(World.windowWarm(0, false, false, false) == false and World.windowWarm(1, false, false, false)
	and World.windowWarm(0, true, false, false) and World.windowWarm(0, false, true, false)
	and World.windowWarm(0, false, false, true), "World.windowWarm self-check")

-- Snowfall (M10 A26, ruling R-X2, docs/m10/A26_snowfall_plan.md). The server publishes the boolean attribute
-- ReplicatedStorage.HAC.Event_snowfall (Events.luau, A25); World.start mirrors it into WIN.festive. While it is true:
--  * windows: World.windowWarm(..., festive) makes every building's stage-1 lights fully warm (holiday lights);
--  * roofs: applyStars ends with SNOW.look(m): an eligible building (SNOW.ids) has its Base mesh sample the set's snowy
--    palette (<palette>_snow.png from tools/snow_palettes.py: only the roof colour columns differ), and classic art's
--    `roof*` parts take SNOW.white. Originals are kept in HAC_Tex0 / HAC_SnowC0 and come back exactly at the end;
--  * weather: SNOW.weather() runs ONE ParticleEmitter on an invisible part ahead of the camera (own cap, see SNOW.rate;
--    the Fx pool is for bursts with priorities, a continuous emitter there would hold 1 of its 6 emitters and most of
--    its 250 particles while it snows). Less motion: no snow at all. Lighting is never touched.
-- Same function on every render path (place, load, Move, Store-then-Place, stream-in, Stars, other plots), so visitors
-- see the same. Previews (Preview.luau) and the placing ghost clone Assets and keep the base look. Nothing is saved.
local SNOW: any = {
	white = Color3.fromRGB(240, 244, 248),
	rate = 24, -- flakes per second on every device; lifetime 8-9 s -> at most ~216 alive; one emitter
	-- tools/snow_palettes.py ELIGIBLE (roof colours cover >= 30 % of the roof, <= 5 sq studs of wall) + CLASSIC (a roof
	-- part); `python tools/snow_palettes.py --check` asserts this table equals those lists
	ids = {
		blue_townhouse = true, brick_rowhouse = true, clocktower_manor = true, corner_bakery = true,
		cozy_cottage = true, treehouse_flat = true, in_boiler_house = true, in_brick_workshop = true,
		in_sawtooth_factory = true, jp_bamboo_teahouse = true, jp_garden_villa = true, jp_lake_pavilion = true,
		jp_lantern_shop = true, jp_machiya_house = true, jp_ryokan_inn = true, jp_sky_pagoda = true,
		jp_tea_stall = true, jp_three_tier_pagoda = true, md_maple_bungalow = true, mv_blacksmith_forge = true,
		mv_cobble_bakery = true, mv_guild_tower = true, mv_market_hall = true, mv_mill_house = true,
		mv_timber_cottage = true, sb_cape_cottage = true, sb_dormer_house = true, sb_foursquare = true,
		sb_maple_ranch = true, sb_porch_bungalow = true, sb_stone_cottage = true, sb_stonegate_lodge = true,
		sb_turret_house = true, sb_twin_gable = true, sb_wraparound = true, ss_boathouse = true,
		st_cuckoo_clock_shop = true, vc_gabled_manor = true, vc_painted_cottage = true, vc_raven_tower_house = true,
		vc_turret_mansion = true, ww_general_store = true, ww_goldwind_mill = true, ww_sunset_depot = true,
		jp_pottery_stall = true, jp_umbrella_shop = true, mv_cloth_stall = true, mv_potion_shop = true, sb_pet_shop = true, sb_playground = true, vc_bandstand = true, vc_hat_shop = true, vc_sweet_shop = true,
	},
}

-- published copy (PB1): PublishSwap baked the uploaded id into TextureId, so the "_palette.png" -> "_palette_snow.png"
-- swap works on the local path (AssetMap reversed) and resolves the twin; a twin with no upload keeps the plain palette
local AssetMap = require(Shared:WaitForChild("AssetMap"))
local localPathOf: { [string]: string }? = nil
function SNOW.twin(t0: string): string
	local path = t0
	if string.sub(t0, 1, 15) ~= "rbxasset://HAC/" then
		if not localPathOf then
			local rev = {}
			for p, id in AssetMap.MAP do
				if string.find(p, "_palette%.png$") then
					rev[id] = "rbxasset://HAC/" .. p
				end
			end
			localPathOf = rev
		end
		path = (localPathOf :: any)[t0] or t0
	end
	local snow = AssetMap.resolve((string.gsub(path, "_palette%.png$", "_palette_snow.png")))
	if game.PlaceId ~= 0 and string.sub(snow, 1, 15) == "rbxasset://HAC/" then
		return t0
	end
	return if snow == path then t0 else snow
end

-- the snowy-roof half of the look (WIN.festive = snowing); called by applyStars only
function SNOW.look(m: Model)
	if not SNOW.ids[m.Name] then
		return
	end
	for _, d in m:GetDescendants() do
		if d:IsA("SpecialMesh") and d.Parent and d.Parent.Parent and d.Parent.Parent.Name == "Base" then
			local t0 = d:GetAttribute("HAC_Tex0")
			if t0 == nil then
				if d.TextureId == "" then
					continue -- classic per-material parts carry no texture (their roof part is coloured below)
				end
				t0 = d.TextureId
				d:SetAttribute("HAC_Tex0", t0)
			end
			local want = if WIN.festive then SNOW.twin(t0) else t0
			if d.TextureId ~= want then
				d.TextureId = want
			end
		end
		if d:IsA("BasePart") and string.lower(string.sub(d.Name, 1, 4)) == "roof" then
			local c0 = d:GetAttribute("HAC_SnowC0")
			if typeof(c0) ~= "Color3" then
				c0 = d.Color
				d:SetAttribute("HAC_SnowC0", c0)
			end
			local want = if WIN.festive then SNOW.white else c0
			if d.Color ~= want then
				d.Color = want
			end
		end
	end
end

-- Night glow (A14 fix 2, measured in Play): a Neon part with a FileMesh SpecialMesh and no texture is SHADED like
-- plastic in this renderer, so at night it reads as matte ochre paint. A textured FileMesh multiplies its texture by
-- SpecialMesh.VertexColor, which may exceed 1 (the egg CrackGlow route): at night a fully warm light mesh gets a white
-- texture (the engine's built-in whiteCircle.png; every light mesh UV lies inside its opaque disc: themed meshes sit at
-- the palette's lit column, the classic ones within radius 0.46) and VertexColor = authored colour x WIN.glow. Day
-- keeps the untextured Neon look. Plain Neon Parts (classic primitives) already glow and are left as they are.
-- lift (0..1, World.windowPulse only): brighter than this state; a FileMesh light takes the glow texture with VertexColor
-- from the state's own level up to the gold peak (WIN.pulseGold) (all 144 building lights are FileMesh; a plain Neon part
-- has no channel above its colour and keeps its look). lift 0 = the normal look.
local function warmPart(p: BasePart, full: boolean, ramp: boolean?, lift: number?)
	if p.Material ~= Enum.Material.Neon then
		return -- a plain part inside a lights node (e.g. oak_tree's lamp post metal) keeps its colour
	end
	local c0 = p:GetAttribute("HAC_C0")
	if typeof(c0) ~= "Color3" then
		c0 = p.Color
		p:SetAttribute("HAC_C0", c0)
	end
	-- soft: warm hues dim toward a deep amber; cool hues (cyberpunk cyan) dim in their own hue, never to grey
	local soft = if c0.B > c0.R then Color3.new(c0.R * WIN.coolSoft, c0.G * WIN.coolSoft, c0.B * WIN.coolSoft)
		else c0:Lerp(WIN.dim, WIN.soft)
	local want = if full then c0 else soft
	local k = lift or 0
	local tween = ramp and not UI.Motion.reduced -- a visible warmth change ramps (Fx MIN_RAMP); Less motion: instant
	local sm = p:FindFirstChildOfClass("SpecialMesh")
	if p.Color ~= want or not tween then
		lightSet(p, "Color", want, tween)
	end
	if sm and sm.MeshType == Enum.MeshType.FileMesh then
		local tex0 = sm:GetAttribute("HAC_WinTex0")
		if tex0 == nil then
			tex0 = sm.TextureId
			sm:SetAttribute("HAC_WinTex0", tex0)
		end
		local glow = full and WIN.night
		local vc = if glow then Vector3.new(c0.R, c0.G, c0.B) * WIN.glow else Vector3.one
		if k > 0 then -- from the state's own look (night glow, or the plain colour on the texture) up to the pulse peak
			local from = if glow then vc else Vector3.new(want.R, want.G, want.B)
			local peak = if c0.B > c0.R then Vector3.new(c0.R, c0.G, c0.B) / math.max(c0.R, c0.G, c0.B, 1e-3) else WIN.pulseGold
			vc = from:Lerp(peak * (if WIN.night then WIN.pulseNight else WIN.pulseDay), k)
			glow, tween = true, false
		end
		if glow and sm.TextureId ~= WIN.glowTex then
			sm.VertexColor = Vector3.new(c0.R, c0.G, c0.B) -- start at the plain colour, never a white flash
			sm.TextureId = WIN.glowTex
		elseif not glow and sm.TextureId ~= tex0 then
			sm.TextureId = tex0
		end
		if sm.VertexColor ~= vc or not (tween and glow) then
			lightSet(sm, "VertexColor", vc, tween and glow)
		end
	end
end

local function applyStars(m: Model, ramp: boolean?, lift: number?)
	WIN.models[m] = true
	-- M13 B40 (D5): a decoration-flagged building (no Likes, so 0 stars) always shows its full stage
	local stars = if (Buildings.byId[m.Name] or {} :: any).decor then #STAGE_PARTS else (m:GetAttribute("Stars") or 0)
	local function apply(p: BasePart, n: number)
		if p:GetAttribute("HAC_T0") == nil then
			p:SetAttribute("HAC_T0", p.Transparency)
		end
		p.Transparency = if stars >= n then p:GetAttribute("HAC_T0") else 1
	end
	-- lead ruling (integration pass): Mythic / Celestial buildings of the seven free-build themes keep stage1_lights
	-- lit at any star level, like Lantern Hill Estate (AlwaysLit, ruling R2); decided by rarity, no re-import needed
	local b = Buildings.byId[m.Name]
	local lit1 = b ~= nil and (b.rarity == "Mythic" or b.rarity == "Celestial") and ALWAYS_LIT_THEMES[b.theme] == true
	local warm = World.windowWarm(stars, lit1, WIN.night, WIN.festive)
	for n in STAGE_PARTS do
		for _, node in stageNodes(m, n) do
			local parts = if node:IsA("BasePart") then { node } else node:GetDescendants()
			for _, p in parts do
				if p:IsA("BasePart") then
					if n == 1 then
						apply(p, 0) -- stage-1 lights are always shown; only their warmth changes
						warmPart(p, warm or p:GetAttribute("AlwaysLit") == true, ramp, lift)
					else
						apply(p, n)
					end
				end
			end
		end
	end
	-- themed art: lit Anim parts (windows, lanterns, ribbons) carry attribute StarStage = n instead of living in a stage node
	-- (M14 wave 3: the layer-two `Motion` model too, so a lit moving piece takes the window look; it has no StarStage)
	for _, anim in { m:FindFirstChild("Anim") or false, m:FindFirstChild("Motion") or false } do
		if not anim then
			continue
		end
		for _, p in (anim :: Instance):GetDescendants() do
			local n = p:GetAttribute("StarStage")
			if type(n) == "number" and p:IsA("BasePart") then
				if n == 1 then
					apply(p, 0)
					warmPart(p, warm or p:GetAttribute("AlwaysLit") == true, ramp, lift) -- AlwaysLit (estate lights, ruling R2)
				else
					apply(p, n)
				end
			elseif p:IsA("BasePart") and p:GetAttribute("Emissive") == true then
				-- structural lights (Wild West lanterns, star lantern, sunstone): always there, Neon, soft when not warm
				warmPart(p, warm, ramp, lift)
			end
		end
	end
	-- night only: one soft PointLight inside a Mythic / Celestial / Legendary building, at most World.LAMP[rarity].cap
	-- per plot in that rarity's pool (created once at the first night it is seen, then only Enabled flips). Never by day,
	-- never on Common / Rare.
	local light = m:FindFirstChild("HAC_WindowLight", true)
	if not light and WIN.night and b ~= nil and World.LAMP[b.rarity] then
		local pools, box = {}, m:FindFirstChild("CollisionBox")
		for _, other in (if m.Parent then m.Parent:GetChildren() else {}) do
			local l = if other ~= m then other:FindFirstChild("HAC_WindowLight", true) else nil
			if l then
				table.insert(pools, l:GetAttribute("LampPool") or false) -- none = a light made before wave 3 ("high")
			end
		end
		local spec = MotionPlan.lampFor(b.rarity, pools)
		if spec and box and box:IsA("BasePart") then
			light = Instance.new("PointLight")
			light.Name = "HAC_WindowLight"
			light.Color = Color3.fromRGB(255, 196, 120)
			light.Brightness = spec.brightness
			light.Range = spec.range
			light.Shadows = false
			light:SetAttribute("LampPool", spec.pool)
			light.Parent = box
		end
	end
	if light then -- M14 L3: off on a plot FarPlots draws as blocks (World.farCheck)
		(light :: PointLight).Enabled = WIN.night and not (World.farCheck ~= nil and World.farCheck(m))
	end
	SNOW.look(m) -- snowfall roofs, decided here with the windows so every render path gets both
end

-- M15 PB ST3 (QB2 N1): a registered landscape light with attribute DayMaterial (the gap-park bollard heads, Neon balls
-- that read lit at noon even at the soft colour) is drawn in that material by day and Neon at night; everything else
-- takes warmPart unchanged. A field of WIN, not a new local (World is near the 200-local limit).
function WIN.lightLook(p: BasePart, night: boolean, ramp: boolean?)
	local dm = p:GetAttribute("DayMaterial")
	local day = if type(dm) == "string" then (Enum.Material :: any)[dm] else nil
	if day and night and p.Material ~= Enum.Material.Neon then
		p.Material = Enum.Material.Neon -- before warmPart, which only touches Neon parts
	end
	warmPart(p, night, ramp)
	if day and not night and p.Material ~= day then
		if ramp and not UI.Motion.reduced then
			-- fix round 2 (RE1 N-h): switch the material when warmPart's colour ramp (WIN.ramp s) has ended, not at its start
			task.delay(WIN.ramp, function()
				if not WIN.night and p.Parent then
					p.Material = day
				end
			end)
		else
			p.Material = day
		end
	end
end

-- re-decide every tracked building's look with a ramp (the day / night crossing today; a festive event later)
local function relightAll()
	for m in WIN.models do
		if m.Parent then
			applyStars(m, true)
		end
	end
	for p in WIN.land or {} do -- landscape lights (SNOW.landLight, defined below)
		if p.Parent then
			WIN.lightLook(p, WIN.night, true) -- M15 PB ST3: warmPart + the DayMaterial rule
			-- M15 PB ST2 (plan 3.1): a registered part's own PointLight "Light" (street lamps, gap-park bollards) shines at
			-- night only
			local l = p:FindFirstChild("Light")
			if l and l:IsA("PointLight") then
				l.Enabled = WIN.night
			end
		else
			WIN.land[p] = nil -- the Landscape was rebuilt / streamed out
		end
	end
end

-- M11 B13 (docs/m11/HATCH_DATA_SCHEMA.md 3.10; HatchSequence calls it for the Mythic "wave" and Celestial "flare").
-- opts = { kind = "wave", t0, t1, t2 } | { kind = "flare", t, ramp, hold, fade } (sequence seconds) + origin (Vector3,
-- the nest; default the plot origin) + now (the sequence time at the call) + token (the sequence: its number field t,
-- when present, is the clock, so a skip / freeze / time scale is followed; else now + real seconds since the call).
-- Every placed building on the local player's OWN plot (never other plots, the landscape or Santa's corner) gets
-- applyStars(..., lift) with DayNight.pulseLevel at its flat distance from the origin: brighter than whatever day / night
-- / snow / Likes look it has. Returns the undo: applyStars without lift, i.e. that look as it is NOW, at once.
-- Each lit building also gets one PointLight (HAC_PulseLight, on its CollisionBox, no shadows) at pulseLight x level for
-- the glow around it (at night the window itself is already near its brightest); the undo destroys them.
-- On its own it ends when the nearest and farthest levels are over (or after 60 real seconds) and leaves nothing: one
-- RenderStepped connection and at most one light per building while running, no attribute. A second call replaces a
-- running pulse (the old one is restored first) and the old undo then does nothing.
function World.windowPulse(opts: any): () -> ()
	local DayNight = require(Shared:WaitForChild("DayNight"))
	local plot = World.ownPlot()
	local items = plot and plot:FindFirstChild("Items")
	if WIN.pulseStop then
		WIN.pulseStop()
	end
	if type(opts) ~= "table" or not (plot and items) then
		return function() end
	end
	local origin = if typeof(opts.origin) == "Vector3" then opts.origin else World.plotOrigin(plot).Position
	local function dist(m: Model): number
		local p = m:GetPivot().Position
		return Vector3.new(p.X - origin.X, 0, p.Z - origin.Z).Magnitude
	end
	local dmax = 0
	for _, m in items:GetChildren() do
		if m:IsA("Model") then
			dmax = math.max(dmax, dist(m))
		end
	end
	local tok, s0, c0 = opts.token, tonumber(opts.now) or tonumber(opts.t0) or tonumber(opts.t) or 0, os.clock()
	local touched: { [Model]: PointLight | boolean } = {}
	local conn: RBXScriptConnection
	local function stop()
		if WIN.pulseStop ~= stop then
			return
		end
		WIN.pulseStop = nil
		conn:Disconnect()
		for m, light in touched do
			if typeof(light) == "Instance" then
				light:Destroy()
			end
			if m.Parent then
				applyStars(m)
			end
		end
		table.clear(touched)
	end
	conn = RunService.RenderStepped:Connect(function()
		local s = if type(tok) == "table" and type(tok.t) == "number" then tok.t else s0 + os.clock() - c0
		local _, nearOver = DayNight.pulseLevel(opts, 0, dmax, s)
		local _, farOver = DayNight.pulseLevel(opts, dmax, dmax, s)
		if (nearOver and farOver) or os.clock() - c0 > 60 or not items.Parent then
			stop()
			return
		end
		for _, m in items:GetChildren() do
			if m:IsA("Model") and WIN.models[m] then
				local l = DayNight.pulseLevel(opts, dist(m), dmax, s)
				if l > 0 or touched[m] then
					local light = touched[m]
					if (not light or light == true) and WIN.night then -- night only: by day a light floods the snow
						local box = m:FindFirstChild("CollisionBox")
						light = if box and box:IsA("BasePart") then Instance.new("PointLight") else true
						if typeof(light) == "Instance" then
							light.Name, light.Color, light.Range, light.Shadows = "HAC_PulseLight", Color3.fromRGB(255, 196, 120), WIN.pulseRange, false
							light.Parent = box
						end
						touched[m] = light
					end
					touched[m] = touched[m] or true
					if typeof(light) == "Instance" then
						(light :: PointLight).Brightness = WIN.pulseLight * l
						light.Enabled = WIN.night
					end
					applyStars(m, false, l)
				end
			end
		end
	end)
	WIN.pulseStop = stop
	return stop
end

-- day / night from Lighting.ClockTime (read only; src/client/Sky.luau drives it, DayNight.isNight / Tuning.DAYNIGHT
-- say where night is). Re-lights only when day / night flips: one comparison per ClockTime change.
local function watchClock()
	local Lighting = game:GetService("Lighting")
	local DayNight = require(Shared:WaitForChild("DayNight"))
	local function check()
		local night = DayNight.isNight(Lighting.ClockTime, TuningMod.DAYNIGHT)
		if night ~= WIN.night then
			WIN.night = night
			relightAll()
		end
	end
	Lighting:GetPropertyChangedSignal("ClockTime"):Connect(check)
	check()
end

-- the falling snow (WIN.festive and not Less motion); also called when Less motion changes
function SNOW.weather()
	local fall = WIN.festive and not UI.Motion.reduced
	if fall and not SNOW.emitter then
		local p = Instance.new("Part")
		p.Name = "HAC_Snowfall"
		p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
		p.Transparency = 1
		p.Size = Vector3.new(110, 1, 60) -- across x along: turned to the camera's heading (follow below)
		local e = Instance.new("ParticleEmitter")
		-- built-in round white dot (A14's night-glow texture); smoke_main.dds read as cloud puffs near the camera (A26 Play)
		e.Texture = "rbxasset://textures/whiteCircle.png"
		e.Color = ColorSequence.new(Color3.new(1, 1, 1))
		e.LightEmission = 0 -- no self-glow: at night flakes are lit by the scene, not bright dots
		e.Size = NumberSequence.new(0.28)
		e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.1, 0.15),
			NumberSequenceKeypoint.new(0.85, 0.15), NumberSequenceKeypoint.new(1, 1) })
		e.EmissionDirection = Enum.NormalId.Bottom
		e.Speed = NumberRange.new(3.5, 5)
		e.SpreadAngle = Vector2.new(12, 12)
		e.Acceleration = Vector3.new(0.6, 0, 0.3) -- a slight drift, no gusts
		e.Lifetime = NumberRange.new(8, 9)
		e.Rotation = NumberRange.new(0, 360)
		e.RotSpeed = NumberRange.new(-40, 40)
		e.Rate = SNOW.rate
		e.Enabled = false
		e.Parent = p
		p.Parent = fx
		SNOW.emitter = e
	end
	local e = SNOW.emitter
	if not e then
		return
	end
	if fall and not SNOW.follow then
		-- the box sits 45 studs along the view and 20 up, turned to the camera's heading: in the street view flakes start
		-- about 15 studs in front of the lens, in the Build / Plot views the box is below the camera so flakes fall away
		-- from it (no big dots on the screen). One CFrame write per frame, only while it snows.
		SNOW.follow = RunService.Heartbeat:Connect(function()
			local cam = Workspace.CurrentCamera
			if cam and e.Parent then
				local look = cam.CFrame.LookVector
				local flat = Vector3.new(look.X, 0, look.Z)
				flat = if flat.Magnitude > 0.01 then flat.Unit else Vector3.new(0, 0, -1)
				local at = cam.CFrame.Position + look * 45 + Vector3.new(0, 20, 0)
				local box = e.Parent :: BasePart
				box.CFrame = CFrame.lookAt(at, at + flat)
			end
		end)
	elseif not fall then
		-- event end or Less motion: the flakes go at once (nothing left hanging or moving), and the part, the emitter
		-- and the camera connection are removed, so nothing of the snowfall stays behind (made again on the next start)
		if SNOW.follow then
			SNOW.follow:Disconnect()
			SNOW.follow = nil
		end
		SNOW.emitter = nil
		if e.Parent then
			e.Parent:Destroy()
		end
		return
	end
	e.Enabled = true
end

-- Snowy ground (M11 B17, owner "Snowfall ground: yes", docs/m11/B17_winter_landscape.md): while WIN.festive, ground
-- parts lerp toward SNOW.groundColor. Stage 1 (the open ground: Baseplate, the street's MedianGrass_*) by groundMix[1];
-- stage 2 (the Landscape lane; every plot's Floor, its Tile parts and its Land strips / tiles, open or locked) by the smaller
-- groundMix[2], the same for all of them, so every colour difference on the plot scales by the same factor and the
-- checker, locked land and land sign keep their order; ghost, plate, grid lines and rings are never touched. The kit's
-- own snow is never tinted. Originals: HAC_GroundC0 on each part (its colour when first touched); HAC_GroundT = what
-- this client wrote. A part whose colour is neither (the server recoloured land on a purchase or a plot release) takes
-- its new colour as the original. Event end writes HAC_GroundC0 back: exact. Called on the event change, on a plot's
-- LandLevel change and for a part streaming in. Lighting is never touched; nothing is saved.
-- soft snow with a blue shadow tint (B08 render ground #E4EBF3), a touch below white so midday is not a glare; from
-- the captures: 0.88 left the meadow faintly green at noon, 0.92 reads as snow by day, blue-grey at dusk and night
SNOW.groundColor = Color3.fromRGB(224, 232, 244)
SNOW.groundMix = { 0.92, 0.3, 0.6 } -- stage 1 (open ground), stage 2 (lane, plot floor, tiles, land), stage 3 (frost)
function World.groundTint(c0: Color3, stage: number, on: boolean): Color3
	return if on then c0:Lerp(SNOW.groundColor, SNOW.groundMix[stage]) else c0
end
do -- self-check: off is the identity; stage 2 scales every on-plot colour difference by (1 - mix) and keeps its sign
	local floor, tile = Color3.fromRGB(126, 204, 96), Color3.fromRGB(110, 190, 84)
	local a, b = World.groundTint(floor, 2, true), World.groundTint(tile, 2, true)
	assert(World.groundTint(floor, 1, false) == floor and SNOW.groundMix[2] < SNOW.groundMix[1]
		and math.abs((a.G - b.G) - (floor.G - tile.G) * (1 - SNOW.groundMix[2])) < 1e-6, "World.groundTint self-check")
end
-- the stage of a ground part, or nil
function SNOW.groundStage(p: Instance): number?
	if not p:IsA("BasePart") then
		return nil
	end
	local n, parent = p.Name, p.Parent
	if p == Workspace:FindFirstChild("Baseplate") or string.sub(n, 1, 12) == "MedianGrass_" then
		return 1
	end
	if n == "Lane" and parent and parent.Name == "Ground" and parent.Parent and parent.Parent.Name == "Landscape" then
		return 2 -- the sandy lane only pales, so it still reads as a path through the snow (gate capture)
	end
	-- M14 P1 (contract 4.4, ONE snow rule for plot ground and lawns): the plot Floor, its Tiles and the Land strips are no
	-- longer tinted. The lawn under every building is a palette texture that snow never touched, so the ground now
	-- matches it in every season (before: the Floor paled by groundMix[2] and the lawns did not, a visible seam).
	-- stage 3 (M11 B18, R11-19 a): the street's and plazas' own round trees and planter bushes frost while it snows
	-- (BuildStreet Tree<i>_Canopy / _Top, [Plaza]Planter<i>_Bush); nothing on a plot (placed buildings, decor) is touched
	if (string.match(n, "^Tree%d+_Canopy$") or string.match(n, "^Tree%d+_Top$") or string.match(n, "Planter%d+_Bush$"))
		and (p:FindFirstAncestor("Street") or p:FindFirstAncestor("Plaza")) and not p:FindFirstAncestor("Plots") then
		return 3
	end
	return nil
end
function SNOW.groundPart(p: BasePart, stage: number)
	local c0, t = p:GetAttribute("HAC_GroundC0"), p:GetAttribute("HAC_GroundT")
	if typeof(c0) ~= "Color3" or (p.Color ~= c0 and p.Color ~= t) then
		c0 = p.Color -- first touch, or recoloured by the server since (LandLevel)
		p:SetAttribute("HAC_GroundC0", c0)
	end
	local want = World.groundTint(c0, stage, WIN.festive)
	if p.Color ~= want then
		p.Color = want
	end
	if p:GetAttribute("HAC_GroundT") ~= p.Color then
		p:SetAttribute("HAC_GroundT", p.Color) -- the value read back (Color is stored as 8-bit per channel)
	end
end
function SNOW.ground()
	local list: { Instance } = { Workspace:FindFirstChild("Baseplate") or Workspace }
	for _, path in { { "Landscape", "Ground" }, { "Street", "Median" }, { "Street", "Props" }, { "Plaza" } } do
		local f = worldRoot and worldRoot:FindFirstChild(path[1])
		f = f and (if path[2] then f:FindFirstChild(path[2]) else f)
		for _, d in (if f then f:GetChildren() else {}) do
			table.insert(list, d)
		end
	end
	local plots = worldRoot and worldRoot:FindFirstChild("Plots")
	for _, plot in (if plots then plots:GetChildren() else {}) do
		for _, nm in { "Floor", "Tiles", "Land" } do
			local f = plot:FindFirstChild(nm)
			if f and f:IsA("BasePart") then
				table.insert(list, f)
			end
			for _, d in (if f then f:GetDescendants() else {}) do
				table.insert(list, d)
			end
		end
	end
	for _, p in list do
		local stage = SNOW.groundStage(p)
		if stage then
			SNOW.groundPart(p :: BasePart, stage)
		end
	end
	-- M15 PB ST2: the street_v1 meshes' snow palette (SNOW.street, defined below; called at run time)
	for _, n in { "Street", "Plaza" } do
		local f = worldRoot and worldRoot:FindFirstChild(n)
		for _, d in (if f then f:GetDescendants() else {}) do
			SNOW.street(d)
		end
	end
end

-- Landscape lights (M11 B17): the winter kit's gate lanterns / garland and the distant town's windows are stage1_lights
-- Neon meshes like a building's window lights, so they take the same warmPart look: soft by day, full with the night
-- glow texture at night (WIN.night only; the festive "holiday lights" rule is for buildings). Registered through
-- World.registerLights when a light part appears (World.start: existing ones + DescendantAdded) and re-lit by
-- relightAll on the day / night flip only.
-- a strong table: a weak-keyed one loses Instance keys whose Lua proxy is collected (measured: the lights never flipped)
WIN.land = {} :: { [BasePart]: boolean }
WIN.landModels = {} :: { [Instance]: boolean }
-- PUBLIC (lead, M11): lights that are not on placed buildings (the landscape's gate and distant town, Santa's corner in
-- the world lane). Registers every lit part under `model` (descendants of a stage1_lights node, or parts marked
-- Emissive = true / StarStage = 1) with the window-light look (warmPart: soft by day, full + night glow at night) and
-- applies the current state at once; relightAll re-lights them on the day / night flip. Idempotent (call again when
-- more parts streamed in). Unregisters itself when the model is destroyed.
function World.registerLights(model: Instance)
	for _, p in model:GetDescendants() do
		local node = p:FindFirstAncestor("stage1_lights")
		if p:IsA("BasePart") and ((node and node:IsDescendantOf(model)) or p:GetAttribute("Emissive") == true
			or p:GetAttribute("StarStage") == 1) then
			WIN.land[p] = true
			WIN.lightLook(p, WIN.night) -- M15 PB ST3: warmPart + the DayMaterial rule
			-- M15 PB ST2 (plan 3.1): the Light under a registered part is enabled only at night (relightAll flips it)
			local l = p:FindFirstChild("Light")
			if l and l:IsA("PointLight") then
				l.Enabled = WIN.night
			end
		end
	end
	if not WIN.landModels[model] then
		WIN.landModels[model] = true
		model.Destroying:Connect(function()
			WIN.landModels[model] = nil
			for p in WIN.land do
				if p:IsDescendantOf(model) then
					WIN.land[p] = nil
				end
			end
		end)
	end
end
-- the landscape's lit kit pieces (wn_gate, wn_skyline): a light part appearing (join or stream-in) registers its piece
function SNOW.landLight(d: Instance)
	-- M15 FX2: a light part's SpecialMesh replicates AFTER the part (measured in Play: DescendantAdded fires for the
	-- stage1_lights part with no mesh child yet), so the registration's warmPart found no mesh and the night glow texture
	-- waited for the next day / night flip. The mesh's own arrival now re-applies its registered part's look.
	if d:IsA("SpecialMesh") then
		local part = d.Parent
		if part and part:IsA("BasePart") and WIN.land[part] then
			warmPart(part, WIN.night)
		end
		return
	end
	-- M15 PB ST2: likewise a registered part's PointLight "Light" replicates after the part (measured in Play: lamps lit
	-- at noon when the Light arrived after the registration); it takes the night-only rule on arrival
	if d:IsA("PointLight") and d.Name == "Light" then
		local part = d.Parent
		if part and part:IsA("BasePart") and WIN.land[part] then
			d.Enabled = WIN.night
		end
		return
	end
	-- M13P2 B51 (P6): a placed decor's lights too (the lamp post's lantern: Plots.<plot>.Decor.<decor>.stage1_lights)
	local piece = d.Parent and d.Parent.Parent
	-- M15 PB ST2: the street's own lanterns too (BuildStreet's street_v1 lamps: HAC_World.Street.Props.Lamp<row>_<N|S>
	-- .stage1_lights, the plaza pair under HAC_World.Plaza)
	if d:IsA("BasePart") and d.Parent and d.Parent.Name == "stage1_lights" and (d:FindFirstAncestor("Landscape")
		or (piece and piece.Parent and piece.Parent.Name == "Decor")
		or (piece and piece:GetAttribute("StreetPiece") ~= nil)) then
		if piece then
			World.registerLights(piece)
		end
	elseif d:IsA("BasePart") and d:GetAttribute("Emissive") == true and d.Parent and d.Parent.Name == "Gaps"
		and d:FindFirstAncestor("Landscape") then
		-- M15 PB ST2: the gap-park bollard glows (BuildLandscape, Emissive, each with its PointLight "Light")
		World.registerLights(d.Parent)
	end
end

-- M15 PB ST2: the street_v1 meshes (BuildStreet's clones, attribute StreetPiece on the piece) are textured, so the
-- stage-3 frost by part name does nothing for them: while it snows their Base mesh samples the set's snowy palette
-- twin (hac_street_palette_snow.png, only the top colour columns differ), through SNOW.twin as a building's Base mesh in
-- SNOW.look; the original is kept in HAC_Tex0 and comes back exactly. Lit meshes (stage1_lights) are warmPart's.
function SNOW.street(d: Instance)
	if not d:IsA("SpecialMesh") then
		return
	end
	local part = d.Parent
	local node = part and part.Parent
	local piece = node and node.Parent
	if not (piece and node.Name == "Base" and piece:GetAttribute("StreetPiece") ~= nil) then
		return
	end
	local t0 = d:GetAttribute("HAC_Tex0")
	if t0 == nil then
		if d.TextureId == "" then
			return
		end
		t0 = d.TextureId
		d:SetAttribute("HAC_Tex0", t0)
	end
	local want = if WIN.festive then SNOW.twin(t0) else t0
	if d.TextureId ~= want then
		d.TextureId = want
	end
end

-- Studio QA (HAC_ClientDebug "snow"): what the snowfall shows on this client now
function World.snowInfo(): any
	local tracked, eligible, snowyMeshes, roofParts, warmLights, lights = 0, 0, 0, 0, 0, 0
	for m in WIN.models do
		if m.Parent then
			tracked += 1
			eligible += if SNOW.ids[m.Name] then 1 else 0
			for _, d in m:GetDescendants() do
				if d:IsA("SpecialMesh") and (string.find(d.TextureId, "_palette_snow.png", 1, true)
					or (d:GetAttribute("HAC_Tex0") ~= nil and d:GetAttribute("HAC_Tex0") ~= d.TextureId)) then -- published: an id
					snowyMeshes += 1
				elseif d:IsA("BasePart") and d:GetAttribute("HAC_SnowC0") ~= nil and d.Color == SNOW.white then
					roofParts += 1
				end
			end
			for _, node in stageNodes(m, 1) do
				for _, p in (if node:IsA("BasePart") then { node } else node:GetDescendants()) do
					if p:IsA("BasePart") and p.Material == Enum.Material.Neon then
						lights += 1
						warmLights += if p:GetAttribute("HAC_C0") == p.Color then 1 else 0
					end
				end
			end
		end
	end
	local e = SNOW.emitter
	return { festive = WIN.festive, attribute = HAC:GetAttribute("Event_snowfall") == true, reduced = UI.Motion.reduced,
		emitting = e ~= nil and e.Enabled, rate = if e then e.Rate else 0, tracked = tracked, eligible = eligible,
		snowyMeshes = snowyMeshes, snowyRoofParts = roofParts, stage1Lights = lights, stage1Warm = warmLights }
end

local likesBubbles: { [string]: any } = {}

-- a star stage just appeared: its parts fade in (0.3 s) while their meshes grow from 85% (Back out, 0.35 s).
-- Cheap (a few tweens on one add-on), local, skipped with reduced motion.
World.pops = 0
local function popStage(m: Model, n: number)
	if UI.Motion.reduced then
		return
	end
	-- stage 1 (lights) is always shown since M10 A14: gaining it is a warmth ramp in applyStars, not a fade-in pop
	local nodes = if n == 1 then {} else stageNodes(m, n)
	if #nodes == 0 then
		return
	end
	World.pops += 1
	local parts = {}
	for _, node in nodes do
		if node:IsA("BasePart") then
			table.insert(parts, node)
		end
		for _, d in node:GetDescendants() do
			table.insert(parts, d)
		end
	end
	for _, p in parts do
		if p:IsA("BasePart") then
			local t0 = p:GetAttribute("HAC_T0") or 0
			p.Transparency = 1
			local tw = TweenService:Create(p, TweenInfo.new(0.3, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Transparency = t0 })
			tw.Completed:Connect(function()
				if p.Parent then
					applyStars(m) -- the star count may have dropped meanwhile
				end
			end)
			tw:Play()
			local mesh = p:FindFirstChildOfClass("SpecialMesh")
			if mesh then
				local base = mesh:GetAttribute("HAC_S0") or mesh.Scale
				mesh:SetAttribute("HAC_S0", base)
				mesh.Scale = base * 0.85
				TweenService:Create(mesh, TweenInfo.new(0.35, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = base }):Play()
			end
		end
	end
end

-- star stage gained: one Fx `star_pop` per building at its top; when several buildings gain stars together (a
-- neighbour bonus), at most 3 play, nearest to the camera first, plus one sound if the nearest is within 60 studs.
-- Fx itself handles reduced motion and its own caps.
local starQueue: { [Model]: boolean } = {}
local starFlushAt: number? = nil
local function flushStarPops()
	starFlushAt = nil
	local cam = Workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	local list = {}
	for m in starQueue do
		if m.Parent then
			local ok, cf, size = pcall(m.GetBoundingBox, m)
			if ok then
				local top = cf.Position + Vector3.new(0, size.Y / 2 + 0.3, 0)
				local b = Buildings.byId[m:GetAttribute("BuildingId") or ""]
				table.insert(list, { at = CFrame.new(top), d = (top - camPos).Magnitude, family = b and b.family })
			end
		end
	end
	table.clear(starQueue)
	table.sort(list, function(x, y)
		return x.d < y.d
	end)
	for i = 1, math.min(3, #list) do
		fxCall("Fx", "star_pop", list[i].at, { family = list[i].family })
	end
	if list[1] and list[1].d <= 60 then
		fxCall("Sfx", "star_pop", { at = list[1].at })
	end
end

local function queueStarPop(m: Model)
	starQueue[m] = true
	if not starFlushAt then
		starFlushAt = os.clock()
		task.delay(0.05, flushStarPops) -- the attribute changes of one bonus arrive together: batch them
	end
end

-- signature moments (T7) ----------------------------------------------------------------------------
-- Own plot: ONLY the server's {kind = "signature", id, x, z} event in a Place reply starts one (World.onPlaceReply);
-- nothing plays on load, reconnect, move, store / re-place or re-render.
-- Other plots (optional, needs the server step in docs/SIGNATURES.md): PlotService sets the item attribute
-- `SignatureAt = Workspace:GetServerTimeNow()` when it emits the event; a client within 80 studs of that plot plays the
-- cheap observer version if the stamp is fresh (<= 3 s old, so a join or a later re-render never replays it).
World.SIGNATURE_WAIT = 3 -- seconds to wait for the placed item model to replicate
World.SIGNATURE_OBSERVERS = true -- guard for the observer hook (inactive anyway until the server sets SignatureAt)
World.SIGNATURE_FRESH = 3
World.SIGNATURE_OBSERVER_RANGE = 80
local signatureSeen: { [string]: boolean } = {}

-- cx / cz (free-build pass): the event's exact pose; without them the cell x, z is used
function World.playSignature(id: string, x: number?, z: number?, cx: number?, cz: number?): boolean
	if not (Signature and type(Signature.play) == "function") or type(id) ~= "string" or not ((x and z) or (cx and cz)) then
		return false
	end
	local key = if cx and cz then id .. "@p" .. Grid.poseKey(cx, cz) else id .. "@" .. tostring(x) .. "," .. tostring(z)
	if signatureSeen[key] then
		return false -- the same event routed twice (Placement hook + an explicit call): play once
	end
	signatureSeen[key] = true
	task.spawn(function()
		local t0 = os.clock()
		local model: Model? = nil
		while os.clock() - t0 < World.SIGNATURE_WAIT do
			local plot = World.ownPlot()
			local m = plot and itemFor(plot, x, z, cx, cz, id)
			if m and m:IsA("Model") and m:GetAttribute("BuildingId") == id and m:FindFirstChildWhichIsA("BasePart", true) then
				model = m
				break
			end
			RunService.Heartbeat:Wait()
		end
		if not model then
			return -- never replicated (plot reset, left the server): quietly nothing
		end
		RunService.Heartbeat:Wait() -- let its remaining parts and World's star-stage pass land first
		if model.Parent then
			local ok, err = pcall(Signature.play, model, id, {})
			if not ok then
				warn("[HAC] World signature: " .. tostring(err))
			end
		end
	end)
	return true
end

-- first placement (Suburban pass, worker 10, docs/VFX_NOTES.md) --------------------------------------------------------
-- The first time a building id is ever placed: `place_first_<rarity>` at the building's top (Common / Uncommon / Rare a
-- small star puff, Legendary a ring + sparkles; Mythic / Celestial = the signature path, or the Legendary effect when the
-- building has no signature). ONLY a Place reply starts it: never a load, rejoin, move, store / re-place or re-render.
-- Source, in order: an explicit event {kind = "first_place", id, rarity?, x?, z?}; a `city_xp` event carrying
-- first = true (+ id / rarity); else inferred from today's `city_xp` {gained, xp, level}: a never-placed id earns
-- CityLevel.XP.FIRST_PLACE[rarity] (>= 10) and a re-place earns at most XP.PEAK (10) for a new high-water mark, so
-- `gained > PEAK` (or gained >= FIRST > PEAK) means first. The one ambiguous case (a first Common placed while the plot
-- is below its old peak: gained = 10) is treated as NOT first: it never plays wrongly, it can only be missed.
World.FIRST_PLACE_DELAY = 0.25 -- seconds after the reply: lets Placement's settle (<= 0.35 s) read first
World.INFER_FIRST_FROM_XP = false -- Rules sends {kind = "first_place", id, rarity, x, z}; inference is the old-server fallback
local firstSeen: { [string]: boolean } = {}
local CityXp = nil
do
	local cl = Shared:FindFirstChild("CityLevel")
	if cl and cl:IsA("ModuleScript") then
		local ok, m = pcall(require, cl)
		CityXp = if ok and type(m) == "table" and type(m.XP) == "table" then m.XP else nil
	end
end

local function inferredFirst(e: any, rarity: string?): boolean
	if e.first == true or e.firstPlace == true or e.firstPlacement == true then
		return true
	end
	if e.first == false then
		return false
	end
	local gained = tonumber(e.gained) or 0
	local peak = (CityXp and tonumber(CityXp.PEAK)) or 10
	local firstTable = CityXp and CityXp.FIRST_PLACE
	local f = (type(firstTable) == "table" and tonumber(firstTable[rarity or ""])) or 10
	return gained > peak or (f > peak and gained >= f)
end

-- top of the item model at cell x, z (waits for it to replicate), then Fx + Sfx
-- cx / cz (free-build pass): the event's exact pose; without them the cell x, z is used
function World.playFirstPlacement(id: string, x: number?, z: number?, rarity: string?, cx: number?, cz: number?): boolean
	local key = tostring(id)
	if firstSeen[key] then
		return false -- the same first placement routed twice (or the server sent it twice): once per session
	end
	firstSeen[key] = true
	local r = string.lower(tostring(rarity or "common"))
	if r ~= "common" and r ~= "uncommon" and r ~= "rare" and r ~= "legendary" and r ~= "mythic" and r ~= "celestial" then
		r = "common"
	end
	task.delay(World.FIRST_PLACE_DELAY, function()
		local t0 = os.clock()
		local model: Model? = nil
		while os.clock() - t0 < World.SIGNATURE_WAIT do
			local plot = World.ownPlot()
			local m = plot and itemFor(plot, x, z, cx, cz, id)
			if m and m:IsA("Model") and m:GetAttribute("BuildingId") == id and m:FindFirstChildWhichIsA("BasePart", true) then
				model = m
				break
			end
			RunService.Heartbeat:Wait()
		end
		if not (model and model.Parent) then
			return
		end
		local ok, cf, size = pcall(model.GetBoundingBox, model)
		if not ok then
			return
		end
		local top = CFrame.new(cf.Position + Vector3.new(0, size.Y / 2, 0))
		fxCall("Fx", "place_first_" .. r, top, {
			rarity = r, height = size.Y, footprint = math.max(size.X, size.Z), family = model:GetAttribute("Family"),
		})
		fxCall("Sfx", "place_first", { rarity = r })
	end)
	return true
end

-- THE routing call: give it every successful Place reply ({ok, result = {events}}). Placement.onPlaced is hooked to it
-- in World.start; calling it again for the same reply is harmless.
function World.onPlaceReply(reply: any, a: any?)
	if type(reply) ~= "table" or reply.ok ~= true then
		return
	end
	local events = if type(reply.result) == "table" then reply.result.events else nil
	if type(events) ~= "table" then
		events = reply.events
	end
	if type(events) ~= "table" then
		return
	end
	local signed: { [string]: boolean } = {}
	local firstEv, xpEv = nil, nil
	for _, e in events do
		if type(e) == "table" and e.kind == "signature" and type(e.id) == "string" then
			signed[e.id] = true
			local x, z = tonumber(e.x), tonumber(e.z)
			local cx, cz = tonumber(e.cx), tonumber(e.cz)
			if (x and z) or (cx and cz) then
				World.playSignature(e.id, x, z, cx, cz)
			end
		elseif type(e) == "table" and e.kind == "first_place" then
			firstEv = e
		elseif type(e) == "table" and e.kind == "city_xp" then
			xpEv = e
		end
	end
	-- the placed building: from the event when the server names it, else from Placement's active (a Place, not a Move)
	local fromActive = type(a) == "table" and a.mode ~= "move" and (a.kind == nil or a.kind == "building")
	-- Rules (Suburban pass) sends {kind = "first_place"} on every first placement, so a city_xp without it is NOT first;
	-- the inference below only runs if World.INFER_FIRST_FROM_XP is switched back on (an older server)
	local src = firstEv or (if World.INFER_FIRST_FROM_XP then xpEv else nil)
	if not src then
		return
	end
	local id = if type(src.id) == "string" then src.id elseif fromActive and type(a.id) == "string" then a.id else nil
	local x = tonumber(src.x) or (fromActive and tonumber(a.x)) or nil
	local z = tonumber(src.z) or (fromActive and tonumber(a.z)) or nil
	-- free-build pass: the exact pose (event first, else the placing ghost's), so free items sharing a floor cell never mix
	local cx = tonumber(src.cx) or (fromActive and tonumber(a.cx)) or nil
	local cz = tonumber(src.cz) or (fromActive and tonumber(a.cz)) or nil
	if not (id and ((x and z) or (cx and cz))) then
		return
	end
	local def = Buildings.byId and Buildings.byId[id]
	local rarity = if type(src.rarity) == "string" then src.rarity elseif def then def.rarity else nil
	if not (firstEv or inferredFirst(src, rarity)) then
		return
	end
	if signed[id] then
		firstSeen[id] = true -- Mythic / Celestial with a signature: the signature IS the first-placement moment
		return
	end
	World.playFirstPlacement(id, x, z, rarity, cx, cz)
end

local function maybeObserveSignature(plot: Model, m: Model)
	if not (Signature and World.SIGNATURE_OBSERVERS) then
		return
	end
	if plot:GetAttribute("OwnerUserId") == player.UserId then
		return -- own plot: the Place reply drives it
	end
	local at = m:GetAttribute("SignatureAt")
	local id = m:GetAttribute("BuildingId")
	if type(at) ~= "number" or type(id) ~= "string" then
		return
	end
	if math.abs(Workspace:GetServerTimeNow() - at) > World.SIGNATURE_FRESH then
		return -- an old stamp (joined later, streamed in, re-rendered): never replay
	end
	local key = "obs:" .. tostring(m:GetAttribute("Key") or id) .. ":" .. tostring(at)
	if signatureSeen[key] then
		return
	end
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	local cam = Workspace.CurrentCamera
	local d = math.huge
	if hrp and hrp:IsA("BasePart") then
		d = World.plotDistance(plot, hrp.Position)
	elseif cam then
		d = (cam.CFrame.Position - m:GetPivot().Position).Magnitude
	end
	if d > World.SIGNATURE_OBSERVER_RANGE then
		return
	end
	if World.farCheck ~= nil and World.farCheck(m) then return end -- FP1: its plot is drawn as blocks (over the triangle budget): no moment over a block
	signatureSeen[key] = true
	task.defer(function()
		if m.Parent then
			pcall(Signature.play, m, id, { observer = true, plotChecked = true })
		end
	end)
end

local function trackItem(plot: Model, m: Instance)
	if not m:IsA("Model") then
		return
	end
	applyStars(m)
	maybeObserveSignature(plot, m)
	m:GetAttributeChangedSignal("SignatureAt"):Connect(function()
		maybeObserveSignature(plot, m)
	end)
	m.DescendantAdded:Connect(function(d)
		-- streamed-in parts, and their SpecialMesh, which can replicate after its part (M10 A26 Play: a freshly placed
		-- building's Base mesh arrived after the part, so the snowy-roof texture swap had nothing to swap)
		if d:IsA("BasePart") or d:IsA("SpecialMesh") then
			applyStars(m)
		end
	end)
	local last = m:GetAttribute("Stars") or 0
	m:GetAttributeChangedSignal("Stars"):Connect(function()
		applyStars(m, true) -- 0 <-> 1 star: the windows ramp between soft and full warmth
		local now = m:GetAttribute("Stars") or 0
		for n = last + 1, math.min(now, 3) do
			popStage(m, n)
		end
		if now > last then
			queueStarPop(m)
		end
		if plot == World.ownPlot() and now ~= last then
			World.flashLikes(m, 2.5, true) -- neighbours: compact, so bubbles do not pile up
		end
		last = now
	end)
end

-- Likes bubble ---------------------------------------------------------------------------------------
-- Free-build pass (worker 08): neighbours are Footprint.neighbors (centres <= 1.125 cells apart, 4 nearest), the same
-- list Neighbor Likes use (Joy.preview). The building is found in `items` by its EXACT pose when cx / cz are given,
-- else by id + legacy cell x, z (the LAST such entry: Placement appends its ghost last). Items may be {id, x, z} (old)
-- or carry cx / cz / rot (Footprint.pose reads both).
local function indexIn(items: { any }, id: string, x: number?, z: number?, cx: number?, cz: number?): number?
	local found: number? = nil
	for i, it in items do
		if it.id == id then
			if cx ~= nil and cz ~= nil then
				local px = if type(it.cx) == "number" then it.cx elseif type(it.x) == "number" then it.x + 0.5 else nil
				local pz = if type(it.cz) == "number" then it.cz elseif type(it.z) == "number" then it.z + 0.5 else nil
				if px == cx and pz == cz then
					return i
				end
			elseif it.x == x and it.z == z then
				found = i
			end
		end
	end
	return found
end

-- info for building `id` at cell x,z (or exact pose cx, cz) among `items`; the building itself must be in items.
-- -> { families = {{family, ok}}, stars, wildcard, total, radius, neighbors (Joy.preview list) } or nil
function World.likesInfo(id: string, x: number?, z: number?, items: { any }, cx: number?, cz: number?): any
	local b = Buildings.byId[id]
	if not b then
		return nil
	end
	local index = indexIn(items, id, x, z, cx, cz)
	local preview = if index and type(Joy.preview) == "function" then Joy.preview(items, index) else nil
	local fams = {}
	local neighbourFam: { [string]: boolean } = {}
	local wildNeighbour = false
	for _, n in (preview and preview.neighbors) or {} do
		local nb = Buildings.byId[n.id]
		if nb then
			neighbourFam[nb.family] = true
			wildNeighbour = wildNeighbour or nb.wildcard
		end
	end
	for _, f in b.likes do
		table.insert(fams, { family = f, ok = neighbourFam[f] == true or wildNeighbour })
	end
	local total = if preview then preview.total else Joy.compute(items).total
	return {
		families = fams, stars = if preview then preview.stars else 0, wildcard = b.wildcard, total = total,
		radius = Joy.NEIGHBOR_DIST, neighbors = if preview then preview.neighbors else {},
	}
end

-- cx / cz (optional, free-build pass): the building's exact pose in `items` (see likesInfo)
function World.showLikes(key: string, adornee: Instance, id: string, x: number?, z: number?, items: { any }, duration: number?, compact: boolean?, cx: number?, cz: number?)
	World.hideLikes(key)
	local info = World.likesInfo(id, x, z, items, cx, cz)
	if not info then
		return
	end
	local n = if compact then 0 else #info.families
	local width = 16 + n * 34 + 3 * 24 + 22
	local bb = UI.new("Frame", { Name = "Likes_" .. key, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Size = UDim2.fromOffset(width, 48) })
	local plate = UI.new("Frame", { BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.2, Size = UDim2.fromScale(1, 1), Parent = bb })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = plate })
	UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, VerticalAlignment = Enum.VerticalAlignment.Center, Padding = UDim.new(0, 6), SortOrder = Enum.SortOrder.LayoutOrder, Parent = plate })
	UI.new("UIPadding", { PaddingLeft = UDim.new(0, 8), PaddingRight = UDim.new(0, 8), Parent = plate })
	if compact then
		-- neighbours during placement: just the star count, so bubbles do not pile up
	elseif info.wildcard then
		local s = UI.shape("star", 26, UI.familyColor("amber"))
		s.LayoutOrder = 0
		s.Parent = plate
		UI.label("All", 16, { LayoutOrder = 1, Size = UDim2.fromOffset(28, 30), Parent = plate })
	else
		for i, f in info.families do
			local slot = UI.new("Frame", { Name = f.family, BackgroundTransparency = 1, Size = UDim2.fromOffset(28, 28), LayoutOrder = i, Parent = plate })
			local ic = UI.icon(UI.FAMILY[f.family].icon, 28)
			ic.Parent = slot
			if f.ok then
				local chk = UI.shape("check", 16, UI.familyColor("green"))
				chk.Position = UDim2.fromOffset(16, 14)
				chk.ZIndex = 5
				chk.Parent = slot
			else
				for _, d in ic:GetDescendants() do
					if d:IsA("ImageLabel") then
						d.ImageTransparency = 0.5
					elseif d:IsA("TextLabel") then
						d.TextTransparency = 0.5
					elseif d:IsA("Frame") and d.BackgroundTransparency < 1 then
						d.BackgroundTransparency = 0.5 -- comfort F1: the drawn family glyph (icon failed) fades the same way
					elseif d:IsA("UIStroke") then
						d.Transparency = 0.5
					end
				end
			end
		end
	end
	-- star count as shapes (filled amber / empty dark, never colour alone: empty ones are also hollow-looking and
	-- smaller) plus the number, so the stars read without the art
	local row = UI.new("Frame", { Name = "Stars", BackgroundTransparency = 1, Size = UDim2.fromOffset(3 * 24 - 6, 30), LayoutOrder = 10, Parent = plate })
	for i = 1, 3 do
		local on = i <= info.stars
		local s = UI.shape("star", if on then 22 else 16, if on then UI.familyColor("amber") else Color3.fromRGB(70, 78, 96))
		s.Name = if on then "StarOn" else "StarOff"
		s.AnchorPoint = Vector2.new(0.5, 0.5)
		s.Position = UDim2.fromOffset((i - 1) * 22 + 11, 15)
		s.Parent = row
	end
	UI.label(tostring(info.stars), 18, { Name = "Count", LayoutOrder = 11, Size = UDim2.fromOffset(16, 30), Parent = plate })
	-- the ghost's own bubble goes first; compact neighbour bubbles never stack up over it (they hide on overlap)
	local pin = UI.pin(bb, UI.partPos(adornee, Vector3.new(0, if compact then 3 else 9, 0)), 110,
		{ group = "likes", priority = if key == "ghost" then 1 else 0, noStack = compact == true })
	likesBubbles[key] = pin
	if key == "selected" then
		-- M15 A3 (W7): the selected own building's income card, docked beside the select bar (IncomeCard.luau)
		local card = optionalModule("IncomeCard")
		if card then
			card.show(adornee, id, cx, cz)
		end
	end
	if duration then
		task.delay(duration, function()
			if likesBubbles[key] == pin then
				World.hideLikes(key)
			end
		end)
	end
	return bb
end

function World.hideLikes(key: string?)
	if key == nil or key == "selected" then
		local card = optionalModule("IncomeCard") -- M15 A3 (W7): the card closes with the selected bubble
		if card then
			card.hide()
		end
	end
	if key == nil then
		for k in likesBubbles do
			World.hideLikes(k)
		end
		return
	end
	local bb = likesBubbles[key]
	if bb then
		bb:Destroy()
		likesBubbles[key] = nil
	end
end

-- 2 s bubble over a building of the own plot (after a star change or a placement)
function World.flashLikes(m: Model, seconds: number?, compact: boolean?)
	local plot = World.ownPlot()
	if not plot or not m:GetAttribute("BuildingId") then
		return
	end
	local x, z = m:GetAttribute("CellX"), m:GetAttribute("CellZ")
	local cx, cz = World.modelPose(m)
	if cx == nil or cz == nil then
		return
	end
	World.showLikes("flash_" .. Grid.poseKey(cx, cz), m.PrimaryPart or m, m:GetAttribute("BuildingId"), x, z, World.itemsOf(plot),
		seconds or 2.5, compact, cx, cz)
end

-- (x, z) = a cell (old callers: Placement passes job.x, job.z); pass cx, cz for the exact pose of a free item
function World.flashAt(x: number?, z: number?, seconds: number?, cx: number?, cz: number?)
	local plot = World.ownPlot()
	local m = plot and itemFor(plot, x, z, cx, cz)
	if m then
		World.flashLikes(m, seconds)
	end
end

-- reaction emote: a preset emoji image (word fallback) popping over the reactor's head for 2 s, for every client
-- within 120 studs. Reduced motion: it simply appears and disappears.
World.REACT = {
	wave = { icon = "react_wave", word = "Wave", toast = "waved" },
	cozy = { icon = "react_cozy", word = "Cozy!", toast = "says Cozy!" },
	wow = { icon = "react_wow", word = "Wow!", toast = "says Wow!" },
	love = { icon = "heart", word = "Love it", toast = "loves it" },
}
World.REACT_ORDER = { "wave", "cozy", "wow", "love" }
World.emotes = 0
function World.emote(fromUserId: number, kind: string)
	local meta = World.REACT[kind]
	local p = Players:GetPlayerByUserId(fromUserId)
	local head = p and p.Character and p.Character:FindFirstChild("Head")
	if not (meta and head) then
		return
	end
	World.emotes += 1
	local f = UI.new("Frame", { Name = "Emote_" .. kind, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Size = UDim2.fromOffset(64, 64) })
	local plate = UI.new("Frame", { BackgroundColor3 = Color3.new(1, 1, 1), BackgroundTransparency = 0.1, Size = UDim2.fromScale(1, 1), Parent = f })
	UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = plate })
	UI.new("UIStroke", { Thickness = 3, Color = UI.LINE, Parent = plate })
	local ic = UI.icon(meta.icon, 48)
	ic.AnchorPoint = Vector2.new(0.5, 0.5)
	ic.Position = UDim2.fromScale(0.5, 0.5)
	ic.Parent = plate
	local pin = UI.pin(f, UI.partPos(head, Vector3.new(0, 2.6, 0)), 120)
	if not UI.Motion.reduced then
		local target = pin.scale.Scale
		pin.scale.Scale = target * 0.5
		TweenService:Create(pin.scale, TweenInfo.new(0.3, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = target }):Play()
	end
	task.delay(2, function()
		pin:Destroy()
	end)
end

-- which plot the local character stands on (floor + porch area): returns the plot Model or nil
function World.plotAtCharacter(): Model?
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	if not (hrp and worldRoot) then
		return nil
	end
	local list = {}
	local plots = worldRoot:FindFirstChild("Plots")
	if plots then
		for _, p in plots:GetChildren() do
			table.insert(list, p)
		end
	end
	for _, plot in list do
		local floor = plot:FindFirstChild("Floor")
		if floor and floor:IsA("BasePart") then
			-- plot-local (rotation-safe): floor + porch (z up to h + PORCH_DEPTH) + the front path, not the sidewalk
			local lp = floor.CFrame:PointToObjectSpace(hrp.Position)
			local h = floor.Size.X / 2
			local x0, x1, z0 = landRect(plot)
			if lp.X >= math.min(x0, -h) - 2 and lp.X <= math.max(x1, h) + 2 and lp.Z >= math.min(z0, -h) - 2
				and lp.Z <= h + Grid.PORCH_DEPTH + Grid.PATH_LEN then
				return plot
			end
		end
	end
	return nil
end

-- wayfinding: owner names on entrance posts + the "Your plot" beacon ------------------------------------
-- Display names are cut by characters (utf8), never by bytes, with an ellipsis only past MAX_NAME characters.
local MAX_NAME = 20
function World.shortName(name: string, max: number?): string
	local limit = max or MAX_NAME
	local n = utf8.len(name)
	if not n then
		return name -- not valid UTF-8: leave it alone rather than cut a character in half
	end
	if n <= limit then
		return name
	end
	local cut = utf8.offset(name, limit) -- byte where character `limit` starts: keep limit - 1 characters + "…"
	return string.sub(name, 1, (cut or #name + 1) - 1) .. "\u{2026}"
end

-- the owner's display name on every plot's entrance post, for everyone
local function applyPlate(plot: Model)
	local post = plot:FindFirstChild("EntrancePost")
	local plate = post and post:FindFirstChild("NamePlate")
	if not plate then
		return
	end
	local owner = plot:GetAttribute("OwnerUserId")
	local p = if type(owner) == "number" and owner ~= 0 then Players:GetPlayerByUserId(owner) else nil
	local text = if p then World.shortName(p.DisplayName) else ""
	-- M15 PB L2 (QF2's finding 2, R15-62): a plot nobody owns showed a blank cream plate on its lamp, lit at night, which
	-- read as an unfinished sign. No owner: the plate and its faces are hidden; the number blade stays. Written through
	-- the part's Transparency and the Visible of each face's top-level gui objects (the kit's board frame and label):
	-- SignFade writes LocalTransparencyModifier and the gui objects' own transparencies, the big-hatch stage writes
	-- LocalTransparencyModifier and SurfaceGui.Enabled, so neither can leave a value of this switch behind or take one
	-- of theirs from it. Stateless: this runs once a second and writes only on change.
	local shown = text ~= ""
	if plate:IsA("BasePart") then
		local t = if shown then 0 else 1
		if plate.Transparency ~= t then
			plate.Transparency = t
		end
	end
	for _, d in plate:GetDescendants() do
		if d:IsA("TextLabel") and d.Name == "OwnerName" and d.Text ~= text then
			d.Text = text
		end
		if d:IsA("GuiObject") and d.Parent and d.Parent:IsA("SurfaceGui") and d.Visible ~= shown then
			d.Visible = shown
		end
	end
end

-- "Your plot" beacon: a soft column of light over the own porch with a "Your plot" tag, shown only to the owner for
-- the first seconds after the plot is assigned and whenever the character is more than AWAY studs from the plot.
-- Hidden while the camera is scripted (Build / Plot view sits right above the porch). Reduced motion: no bob.
local MARKER_FIRST_SECONDS = 10
local MARKER_AWAY = 40
-- QA fix (beacon covered the avatar / screen centre when the camera stood on the porch next to it): a slim, mostly
-- transparent beam that starts above head height and fades out completely while the camera is within BEAM_NEAR
-- (horizontal studs) of it; reduced motion: no beam at all, only the static "Your plot" tag.
local BEAM_WIDTH = 0.5
local BEAM_T_FAR = 0.72
local BEAM_NEAR, BEAM_CLEAR = 14, 30 -- camera closer than NEAR: hidden; NEAR..CLEAR: fades in
local BEAM_START = 8 -- studs above the porch top (above an avatar's head)
local marker = { plot = nil :: Model?, shownUntil = 0, beam = nil :: BasePart?, tag = nil :: Frame?, gui = nil :: ScreenGui?, tagPos = nil :: Vector3?, visible = false, screenY = nil :: number?, coachBottom = 0 }
World.marker = marker

-- Bottom edge (viewport px) of the coach chip's visible content near the top of the screen, 0 when there is none.
-- Read from PlayerGui.HAC_Coach (Hud's coach layer): its visible pieces that are not full-screen roots and start in
-- the top 40% of the screen. Cached for 0.25 s (a handful of frames).
local coachCache = { at = -1, bottom = 0 }
local function coachBottom(): number
	local t = os.clock()
	if t - coachCache.at < 0.25 then
		return coachCache.bottom
	end
	coachCache.at = t
	local bottom = 0
	local pg = player:FindFirstChild("PlayerGui")
	-- free-build pass (worker 05, QA note "Your plot tag under the level card in portrait"): the HUD cards layer
	-- (HAC_Hud: level card, coin card, shortcut row, Goals / Settings) counts too, so the tag stays below them
	for _, layerName in { "HAC_Coach", "HAC_Hud" } do
	local coach = pg and pg:FindFirstChild(layerName)
	if coach and coach:IsA("ScreenGui") and coach.Enabled then
		local view = coach.AbsoluteSize
		-- the coach layer may respect the top-bar inset while this marker's layer ignores it
		local insetY = if coach.IgnoreGuiInset then 0 else GuiService:GetGuiInset().Y
		for _, d in coach:GetDescendants() do
			if d:IsA("GuiObject") and d.Visible then
				local s, p = d.AbsoluteSize, d.AbsolutePosition
				if s.Y > 0 and s.X > 0 and s.Y < view.Y * 0.5 and s.X < view.X * 0.9 and p.Y < view.Y * 0.4 then
					-- every ancestor up to the layer must be visible too
					local shown = true
					local a = d.Parent
					while a and a ~= coach do
						if a:IsA("GuiObject") and not a.Visible then
							shown = false
							break
						end
						a = a.Parent
					end
					if shown then
						bottom = math.max(bottom, p.Y + s.Y + insetY)
					end
				end
			end
		end
	end
	end
	coachCache.bottom = bottom
	return bottom
end

-- every frame after the camera: project the tag point, then keep the tag below the coach chip and on screen
local function placeMarkerTag()
	local tag = marker.tag
	if not tag then
		return
	end
	local cam = Workspace.CurrentCamera
	local pos = marker.tagPos
	if not (marker.visible and pos and cam) then
		if tag.Visible then
			tag.Visible = false
		end
		marker.screenY = nil
		return
	end
	local v, onScreen = cam:WorldToViewportPoint(pos)
	if not onScreen or v.Z <= 0 or v.Z > 2000 then
		if tag.Visible then
			tag.Visible = false
		end
		marker.screenY = nil
		return
	end
	local view = cam.ViewportSize
	local sz = tag.AbsoluteSize -- includes the phone UIScale
	local cb = coachBottom()
	marker.coachBottom = cb
	-- AnchorPoint (0.5, 1): Position.Y is the tag's bottom edge
	local minY = sz.Y + 4 + (if cb > 0 then cb + 8 else 0)
	local x = math.clamp(v.X, sz.X / 2 + 4, math.max(sz.X / 2 + 4, view.X - sz.X / 2 - 4))
	local y = math.clamp(v.Y, minY, math.max(minY, view.Y - 4))
	tag.Position = UDim2.fromOffset(math.floor(x + 0.5), math.floor(y + 0.5))
	marker.screenY = y
	if not tag.Visible then
		tag.Visible = true
	end
end

local function plotDistance(plot: Model, pos: Vector3): number
	local floor = plot:FindFirstChild("Floor")
	if not (floor and floor:IsA("BasePart")) then
		return 0
	end
	local lp = floor.CFrame:PointToObjectSpace(pos)
	local h = floor.Size.X / 2
	local x0, x1, z0 = landRect(plot) -- owned land (bought strips count as the plot)
	x0, x1, z0 = math.min(x0, -h), math.max(x1, h), math.min(z0, -h)
	local dx = math.max(x0 - lp.X, lp.X - x1, 0)
	local dz = math.max(lp.Z - (h + Grid.PORCH_DEPTH), z0 - lp.Z, 0) -- land + porch: plot-local z z0 .. h + PORCH_DEPTH
	return math.sqrt(dx * dx + dz * dz)
end
World.plotDistance = plotDistance

local function buildMarker()
	local beam = Instance.new("Part")
	beam.Name = "YourPlotBeacon"
	beam.Shape = Enum.PartType.Cylinder
	beam.Size = Vector3.new(16, BEAM_WIDTH, BEAM_WIDTH) -- cylinder axis = local X, stood upright below
	beam.Anchored = true
	beam.CanCollide = false
	beam.CanQuery = false
	beam.CanTouch = false
	beam.CastShadow = false
	beam.Material = Enum.Material.Neon
	beam.Color = Color3.fromRGB(255, 221, 120)
	beam.Transparency = BEAM_T_FAR
	-- the tag is a screen pin (like every other world-anchored panel here), drawn above the cradle panels
	local tag = UI.new("Frame", { Name = "YourPlotMarker", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Size = UDim2.fromOffset(170, 58), ZIndex = 6 })
	local plate = UI.new("Frame", { Name = "Plate", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.2, Size = UDim2.fromScale(1, 1), ZIndex = 6, Parent = tag })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 14), Parent = plate })
	UI.new("UIStroke", { Thickness = 3, Color = Color3.fromRGB(255, 221, 120), Parent = plate })
	local ic = UI.icon("home", 40)
	ic.Position = UDim2.fromOffset(9, 9)
	ic.Parent = plate
	UI.label("Your plot", 22, { Name = "Word", Position = UDim2.fromOffset(54, 0), Size = UDim2.new(1, -60, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = plate })
	for _, d in tag:GetDescendants() do
		if d:IsA("GuiObject") then
			d.ZIndex = math.max(d.ZIndex, 6)
		end
	end
	-- D4: the tag used to be a pin in HAC_Pins (DisplayOrder 5) and the coach chip (HAC_Coach, DisplayOrder 30) drew
	-- over it when the own plot was seen from across the street (pin near the screen top). It now lives in its own
	-- layer and is positioned every frame (placeMarkerTag), kept BELOW the coach chip's bottom edge (never under it,
	-- never covering it) and inside the screen.
	local pg = player:WaitForChild("PlayerGui")
	local old = pg:FindFirstChild("HAC_YourPlot")
	if old then
		old:Destroy()
	end
	local gui = Instance.new("ScreenGui")
	gui.Name = "HAC_YourPlot"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true -- viewport coordinates, like Camera:WorldToViewportPoint
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.DisplayOrder = 6 -- above the world pins (5), below the coach (30) and dialogs
	gui.Parent = pg
	tag.Visible = false
	tag.Parent = gui
	UI.addScale(tag)
	marker.beam, marker.tag, marker.gui = beam, tag, gui
	RunService:BindToRenderStep("HAC_YourPlotMarker", Enum.RenderPriority.Camera.Value + 1, placeMarkerTag)
end

local function updateMarker(now: number)
	local own = World.ownPlot()
	if own ~= marker.plot then
		marker.plot = own
		marker.shownUntil = now + MARKER_FIRST_SECONDS -- on join, and again whenever the own plot changes
	end
	local show = false
	local dist = 0
	local floor = own and own:FindFirstChild("Floor")
	if own and floor and floor:IsA("BasePart") then
		local cam = Workspace.CurrentCamera
		local scripted = cam ~= nil and cam.CameraType == Enum.CameraType.Scriptable
		local char = player.Character
		local hrp = char and char:FindFirstChild("HumanoidRootPart")
		dist = if hrp then plotDistance(own, (hrp :: BasePart).Position) else 0
		-- free-build pass (worker 05, lead's Play check): never within 20 studs of the own land + porch, where the
		-- tag sat on the cradle prompts ("Hatch", "Snug 0:20"); the first-seconds hint only shows from farther away
		show = not scripted and dist > 20 and (now < marker.shownUntil or dist > MARKER_AWAY)
	end
	if show and not marker.beam then
		buildMarker()
	end
	local beam, tag = marker.beam, marker.tag
	if not (beam and tag) then
		return
	end
	if show then
		-- above the porch, between the cradles and the entrance (plot-local z = HALF + PORCH_DEPTH - 5: 41 LEGACY, 37 A,
		-- 28 B), standing on the porch top
		local base = (floor :: BasePart).CFrame * CFrame.new(0, 0.5, Grid.HALF + Grid.PORCH_DEPTH - 5)
		-- The column starts 3 studs above the porch. Up close it is 16 tall and the tag hangs at porch + 10 (on screen
		-- above the cradle panels, below the coach chip, seen from the porch). Away from the plot the column grows (up
		-- to 60) and the tag rides on top of it, so both clear the own cradle panels, which stay pinned over the porch
		-- (and are big on screen) from far away.
		local h = 16 + math.clamp(dist - 30, 0, 44)
		local t = math.clamp((dist - 10) / 40, 0, 1)
		beam.Size = Vector3.new(h, BEAM_WIDTH, BEAM_WIDTH)
		beam.CFrame = CFrame.new(base.Position + Vector3.new(0, BEAM_START + h / 2, 0)) * CFrame.Angles(0, 0, math.pi / 2)
		local bob = if UI.Motion.reduced then 0 else math.sin(now * 2.2) * 0.6
		local tagY = 10 + t * (h + 3 - 10) -- above the porch top (unchanged by the slimmer beam)
		marker.tagPos = base.Position + Vector3.new(0, tagY + bob, 0)
		local cam = Workspace.CurrentCamera
		local near = 0
		if cam then
			local d = cam.CFrame.Position - base.Position
			near = math.clamp((Vector2.new(d.X, d.Z).Magnitude - BEAM_NEAR) / (BEAM_CLEAR - BEAM_NEAR), 0, 1)
		end
		if near > 0 and not UI.Motion.reduced then
			beam.Transparency = 1 - (1 - BEAM_T_FAR) * near
			if beam.Parent ~= fx then
				beam.Parent = fx
			end
		elseif beam.Parent then
			beam.Parent = nil
		end
	elseif beam.Parent then
		beam.Parent = nil
	end
	marker.visible = show
end
World.updateMarker = updateMarker

-- After a Visit teleport the default camera keeps its old yaw, so on a plot that faces another way (the bottom row is
-- turned 180 degrees; the shop and plaza spawns face -X / +X) it would look the wrong way. Put it behind the
-- character, looking the way the character faces (the server turns it toward the cradles / counter / boards).
-- Custom camera only.
function World.cameraBehindCharacter()
	local cam = Workspace.CurrentCamera
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	if not (cam and hrp and hrp:IsA("BasePart") and cam.CameraType == Enum.CameraType.Custom) then
		return
	end
	local look = Vector3.new(hrp.CFrame.LookVector.X, 0, hrp.CFrame.LookVector.Z)
	if look.Magnitude < 0.01 then
		return
	end
	look = look.Unit
	local focus = hrp.Position + Vector3.new(0, 1.5, 0)
	-- the camera module takes its new yaw from the camera's CFrame when it is handed back
	cam.CameraType = Enum.CameraType.Scriptable
	cam.CFrame = CFrame.lookAt(focus - look * 12 + Vector3.new(0, 5, 0), focus + look * 4)
	cam.CameraType = Enum.CameraType.Custom
end

-- start ----------------------------------------------------------------------------------------------
local function trackPlot(plot: Model)
	applyPlate(plot)
	local own = plot:GetAttribute("OwnerUserId") == player.UserId
	local cf = plot:FindFirstChild("Cradles")
	if cf then
		for _, c in cf:GetChildren() do
			if c:IsA("Model") then
				trackCradle(plot, c, own)
				local rec = cradles[c]
				if own then
					-- compact prompt first; the old always-on panel only when Prompts is absent or refused
					if not rec.promptId and not rec.bb and not registerCradlePrompt(rec, rec.index) then
						buildBillboard(rec, rec.index)
					end
				else
					unregisterCradlePrompt(rec)
					if rec.bb then
						rec.bb.pin:Destroy()
						rec.bb = nil
					end
				end
			end
		end
	end
	local sign = plot:FindFirstChild("Sign")
	if sign and not sign:GetAttribute("HAC_Tracked") then
		sign:SetAttribute("HAC_Tracked", true)
		sign:GetAttributeChangedSignal("MapleLane"):Connect(function()
			applySign(plot)
		end)
		sign.ChildAdded:Connect(function()
			applySign(plot)
		end)
	end
	applySign(plot)
	local items = plot:FindFirstChild("Items")
	if items and not items:GetAttribute("HAC_Tracked") then
		items:SetAttribute("HAC_Tracked", true)
		for _, m in items:GetChildren() do
			trackItem(plot, m)
		end
		items.ChildAdded:Connect(function(m)
			trackItem(plot, m)
		end)
	end
end

function World.start()
	if HatchSequence and type(HatchSequence.setHost) == "function" then
		HatchSequence.setHost({ claim = claimForSequence, release = releaseFromSequence })
	end
	worldRoot = Workspace:WaitForChild("HAC_World")
	fx = Workspace:FindFirstChild("HAC_ClientFX") or Instance.new("Folder")
	fx.Name = "HAC_ClientFX"
	fx.Parent = Workspace
	local pg = player:WaitForChild("PlayerGui")

	local function scan()
		local plots = worldRoot:FindFirstChild("Plots")
		if plots then
			for _, p in plots:GetChildren() do
				if p:IsA("Model") then
					trackPlot(p)
				end
			end
		end
	end
	-- snowfall (M10 A26): WIN.festive mirrors the server attribute, known before the first applyStars so a join or a
	-- reconnect mid-event renders snowy at once; a change re-decides every building with a ramp (relightAll)
	WIN.festive = HAC:GetAttribute("Event_snowfall") == true
	HAC:GetAttributeChangedSignal("Event_snowfall"):Connect(function()
		local on = HAC:GetAttribute("Event_snowfall") == true
		if on ~= WIN.festive then
			WIN.festive = on
			relightAll()
			SNOW.weather()
			SNOW.ground()
		end
	end)
	SNOW.weather()
	watchClock() -- before scan(): the first applyStars already knows day / night
	scan()
	-- snowy ground + landscape lights (M11 B17): now, then per part as it streams in, and per plot on a LandLevel change
	-- (the server has recoloured that plot's land: deferred so the colours of the same update have landed)
	SNOW.ground()
	for _, d in worldRoot:GetDescendants() do
		SNOW.landLight(d)
	end
	worldRoot.DescendantAdded:Connect(function(d)
		SNOW.landLight(d)
		SNOW.street(d) -- M15 PB ST2: a street_v1 mesh streaming in takes the snow palette while it snows
		local stage = SNOW.groundStage(d)
		if stage then
			SNOW.groundPart(d :: BasePart, stage)
		end
	end)
	Workspace.ChildAdded:Connect(function(d)
		if d.Name == "Baseplate" then
			task.defer(SNOW.ground)
		end
	end)
	for _, p in worldRoot:WaitForChild("Plots"):GetChildren() do
		p:GetAttributeChangedSignal("LandLevel"):Connect(function()
			task.defer(SNOW.ground)
		end)
	end
	-- a name plate waits for its owner's Player object if the attribute arrives first
	Players.PlayerAdded:Connect(scan)
	RunService.Heartbeat:Connect(function()
		updateMarker(os.clock())
	end)
	-- storefront eggs, shop prompt and the two leaderboards (src/client/Boards.luau; optional, guarded). Required
	-- here, after World has returned, so Boards may require World without a cycle.
	task.spawn(function()
		local Boards = optionalModule("Boards")
		if Boards and type(Boards.start) == "function" then
			local ok, err = pcall(Boards.start)
			if not ok then
				warn("[HAC] Boards.start: " .. tostring(err))
			end
		end
	end)
	local plots = worldRoot:WaitForChild("Plots")
	for _, p in plots:GetChildren() do
		p:GetAttributeChangedSignal("OwnerUserId"):Connect(scan)
	end
	World.startSignatures()
	if RunService:IsStudio() then
		pcall(World.fxDebugHook)
	end
	State.changed:Connect(function()
		for _, rec in cradles do
			refreshBillboard(rec, rec.index)
		end
	end)
	UI.Motion.changed:Connect(function(reduced)
		SNOW.weather() -- Less motion: the falling snow stops (roofs and lights stay)
		for _, rec in cradles do
			if reduced then
				stopWobble(rec)
			elseif rec.stage == "ready" then
				startWobble(rec)
			end
		end
	end)
	-- 1 Hz: egg stages and timers, entrance-post names (writes only on change; a post that replicates after its owner
	-- attribute is caught here too)
	task.spawn(function()
		while true do
			for _, rec in cradles do
				if rec.egg then
					renderEgg(rec)
				end
				refreshBillboard(rec, rec.index)
			end
			for _, p in plots:GetChildren() do
				if p:IsA("Model") then
					applyPlate(p)
				end
			end
			task.wait(1)
		end
	end)
end

-- Signature wiring (T7): init (idempotent; HACClient may init it too), the Place-reply hook, Placement interplay, the
-- Studio-only debug hook. Placement is required here, at start (it requires World, which has returned by now).
function World.startSignatures()
	if not Signature then
		return
	end
	local Placement = optionalModule("Placement")
	local function heldByPlacement(model: Model): boolean
		local a = Placement and Placement.active
		if not (a ~= nil and a.mode == "move") then
			return false
		end
		-- free-build pass: the model Placement is holding (exact pose), never "whatever shares its floor cell"
		if type(Placement.heldModel) == "function" then
			local ok, held = pcall(Placement.heldModel)
			return ok and held == model
		end
		local cx, cz = World.modelPose(model)
		return cx ~= nil and cx == a.fromCx and cz == a.fromCz
	end
	pcall(Signature.init, {
		Fx = optionalModule("Fx"),
		Sfx = optionalModule("Sfx"),
		reducedMotion = function()
			return UI.Motion.reduced
		end,
		isHeld = heldByPlacement,
	})
	if Placement then
		-- route every Place reply's events here, keeping whatever handler was set before
		local prev = Placement.onPlaced
		Placement.onPlaced = function(a, reply)
			pcall(World.onPlaceReply, reply, a)
			if prev then
				prev(a, reply)
			end
		end
		-- picking the building up to move it ends its signature at once (Placement hides / restores the model itself)
		if Placement.changed then
			Placement.changed:Connect(function()
				local a = Placement.active
				if a and a.mode == "move" and type(Signature.isPlaying) == "function" then
					local m: Model? = nil
					if type(Placement.heldModel) == "function" then
						local ok, held = pcall(Placement.heldModel)
						m = if ok then held else nil
					end
					if m == nil then
						local plot = World.ownPlot()
						m = plot and itemFor(plot, a.fromX, a.fromZ, a.fromCx, a.fromCz)
					end
					if m and Signature.isPlaying(m) then
						Signature.skip(m)
					end
				end
			end)
		end
	end
	-- the own plot changed (plot reset / reassigned): nothing of the old plot may stay hidden or keep playing
	local lastOwn = World.ownPlot()
	RunService.Heartbeat:Connect(function()
		local own = World.ownPlot()
		if own ~= lastOwn then
			lastOwn = own
			pcall(Signature.skipAll)
		end
	end)
	if RunService:IsStudio() then
		World.signatureDebugHook()
	end
end

-- Studio-only QA (Suburban pass, docs/VFX_NOTES.md): Players.LocalPlayer.HAC_FxDebug:Invoke(cmd, a, b)
--   "preview", name, rarity   fxPreview: play an effect 24 studs in front of the camera (Fx.preview), e.g.
--                             ("preview", "rarity_ring", "Legendary"), ("preview", "place_first_rare"), ("preview",
--                             "signature_estate_lights", nil) -> accent; pass b = {stage = "crown"} for the crown
--   "all", rarity             every mesh effect once, 1.2 s apart (a capture walk)
--   "freeze", true|false      time scale 0 / 1 for every running effect (Fx.debugTimeScale)
--   "timeScale", n            0..1 slow motion
--   "mode", "alpha"|"geometry"|"off"   Fx.setMeshMode (the texture-alpha fallback switch)
--   "stats"                   Fx._stats() (meshes / meshPool / meshPeak / meshMode / meshReady + the old caps)
--   "first", id, x, z         the first-placement path for an own item at cell x, z (World.playFirstPlacement);
--   "first", id, {cx, cz}     the same for the item at an exact free pose
function World.fxDebugHook()
	local Fx = optionalModule("Fx")
	if not (Fx and RunService:IsStudio()) then
		return
	end
	local old = player:FindFirstChild("HAC_FxDebug")
	if old then
		old:Destroy()
	end
	local hook = Instance.new("BindableFunction")
	hook.Name = "HAC_FxDebug"
	hook.OnInvoke = function(cmd: string, a: any, b: any, c: any): any
		if cmd == "preview" then
			local rarity = if b ~= nil and type(b) ~= "table" then tostring(b) else nil
			local extra = if type(b) == "table" then b elseif type(c) == "table" then c else nil
			return Fx.preview(tostring(a), rarity, extra)
		elseif cmd == "all" then
			task.spawn(function()
				for _, n in { "place_settle", "place_first_common", "place_first_rare", "place_first_legendary", "crack_light",
					"hatch_pop", "rarity_ring", "building_land", "egg_ready_pulse", "shop_egg_idle", "signature_estate_lights" } do
					Fx.preview(n, if type(a) == "string" then a else "Rare")
					task.wait(1.2)
				end
			end)
			return true
		elseif cmd == "freeze" then
			Fx.debugTimeScale(if a then 0 else 1)
			return a == true
		elseif cmd == "timeScale" then
			Fx.debugTimeScale(tonumber(a) or 1)
			return tonumber(a) or 1
		elseif cmd == "mode" then
			Fx.setMeshMode(tostring(a))
			return Fx.MESH_MODE
		elseif cmd == "stats" then
			return Fx._stats()
		elseif cmd == "first" then
			firstSeen[tostring(a)] = nil
			local def = Buildings.byId and Buildings.byId[tostring(a)]
			if type(b) == "table" then -- pose form: ("first", id, {cx = , cz = })
				return World.playFirstPlacement(tostring(a), nil, nil, def and def.rarity, tonumber(b.cx), tonumber(b.cz))
			end
			return World.playFirstPlacement(tostring(a), tonumber(b) or 0, tonumber(c) or 0, def and def.rarity)
		end
		return nil
	end
	hook.Parent = player
end

-- Studio-only: Players.LocalPlayer.HAC_SignatureDebug:Invoke(cmd, a, b, c)
--   "play", id, x?, z?   preview: on the own item at cell x,z if given (and it is that id), else on a local copy of
--                        Assets.Buildings/<id> (or a placeholder block) 30 studs in front of the camera, removed after
--   "event", id, x, z    the real path: as if a Place reply carried {kind = "signature", id, x, z}
--   "event", id, {cx, cz, rot} / "play", id, {cx, cz}   the same at an exact free pose
--   "info"               Signature.debugInfo()
--   "skip"               Signature.skipAll()
--   "timeScale", n       slow motion for captures (0..4)
function World.signatureDebugHook()
	if not (Signature and RunService:IsStudio()) then
		return
	end
	local old = player:FindFirstChild("HAC_SignatureDebug")
	if old then
		old:Destroy()
	end
	local hook = Instance.new("BindableFunction")
	hook.Name = "HAC_SignatureDebug"
	hook.OnInvoke = function(cmd: string, a: any, b: any, c: any): any
		if cmd == "info" then
			return Signature.debugInfo()
		elseif cmd == "skip" then
			Signature.skipAll()
			return true
		elseif cmd == "timeScale" then
			Signature.debug.timeScale = tonumber(a) or 1
			return Signature.debug.timeScale
		elseif cmd == "event" then
			if type(b) == "table" then -- pose form: ("event", id, {cx = , cz = , rot = })
				World.onPlaceReply({ ok = true, result = { events = { { kind = "signature", id = a, cx = b.cx, cz = b.cz, rot = b.rot } } } })
			else
				World.onPlaceReply({ ok = true, result = { events = { { kind = "signature", id = a, x = b, z = c } } } })
			end
			return true
		elseif cmd == "play" then
			local id = tostring(a)
			local plot = World.ownPlot()
			local m = nil
			if plot and type(b) == "table" then -- pose form: ("play", id, {cx = , cz = })
				m = World.findItemAt(plot, tonumber(b.cx) or 0, tonumber(b.cz) or 0, id)
			elseif plot and b ~= nil and c ~= nil then
				m = World.findItem(plot, b, c)
			end
			if m and m:GetAttribute("BuildingId") == id then
				return Signature.play(m, id, {}) ~= nil
			end
			-- a local preview copy, standing on the ground 30 studs in front of the camera, front toward the camera
			local assets = HAC:FindFirstChild("Assets")
			local folder = assets and assets:FindFirstChild("Buildings")
			local src = folder and folder:FindFirstChild(id)
			local preview: Model
			if src and src:IsA("Model") then
				preview = src:Clone()
			else
				preview = Instance.new("Model")
				local p = Instance.new("Part")
				p.Name = "Root"
				p.Size = Vector3.new(6, 9, 6)
				p.Color = Color3.fromRGB(240, 200, 150)
				p.Parent = preview
				preview.PrimaryPart = p
			end
			for _, d in preview:GetDescendants() do
				if d:IsA("BasePart") then
					d.Anchored, d.CanCollide = true, false
				end
			end
			local cam = Workspace.CurrentCamera
			local look = if cam then Vector3.new(cam.CFrame.LookVector.X, 0, cam.CFrame.LookVector.Z) else Vector3.new(0, 0, -1)
			look = if look.Magnitude > 0.01 then look.Unit else Vector3.new(0, 0, -1)
			local spot = (if cam then cam.CFrame.Position else Vector3.zero) + look * 30 - Vector3.new(0, 6, 0)
			-- Blender art faces -Z: pointing its -Z at the camera = looking from the spot toward the camera
			preview:PivotTo(CFrame.lookAt(spot, spot - look))
			local bb, size = preview:GetBoundingBox()
			preview:PivotTo(preview:GetPivot() + Vector3.new(0, spot.Y - (bb.Position.Y - size.Y / 2), 0))
			preview.Name = "HAC_SignaturePreview_" .. id
			preview.Parent = fx
			local h = Signature.play(preview, id, {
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
		return nil
	end
	hook.Parent = player
end

function World.cradleRecord(index: number): any
	for _, rec in cradles do
		if rec.own and rec.index == index then
			return rec
		end
	end
	return nil
end

-- Comfort H1: how many of the player's eggs are Ready now (the HUD's Plot badge). The state's slots say which cradles
-- hold an egg (a hatched one leaves at once); the cradle record applies the world prompt's own rule (cradleMode: the
-- same READY_MARGIN, the 1 Hz client timer between state pushes). A cradle not streamed in: the slot's readyAt.
function World.readyCount(): number
	local s = State.state
	local cr = s and s.cradles
	if type(cr) ~= "table" or type(cr.slots) ~= "table" then
		return 0
	end
	local n = 0
	for i = 1, tonumber(cr.unlocked) or 0 do
		local slot = cr.slots[i]
		if type(slot) == "table" and not World.hatching[i] then
			local rec = World.cradleRecord(i)
			if rec and rec.model and rec.model.Parent then
				local _, _, mode = cradleMode(rec, i)
				if mode == "hatch" and not (rec.playing and rec.seqCtx ~= nil) then
					n += 1
				end
			elseif tonumber(slot.readyAt) and State.now() >= slot.readyAt + READY_MARGIN then
				n += 1
			end
		end
	end
	return n
end

World.plotBadge = 0 -- the number the HUD's Plot badge shows (Hud writes it; 0 = hidden)

-- Comfort H1 QA readout (Studio debug "promptInfo" -> .hatchFlow): the focused prompt (cradle index + its mode), the own
-- cradles in reach, the Ready count, the Plot badge and the egg-ready chimes of the last 5 s
function World.promptInfo(): any
	local focus = if Prompts and type(Prompts.focused) == "function" then Prompts.focused() else nil
	local idx = if type(focus) == "string" then tonumber(string.match(focus, "^cradle(%d+)$")) else nil
	local range = (Prompts and Prompts.CRADLE_RANGE) or 16
	local out = { focus = focus or false, cradle = idx or false, state = false, word = false, inReach = {}, ready = World.readyCount(), badge = World.plotBadge, chimes5s = 0, range = range }
	local rec = idx and World.cradleRecord(idx)
	if rec then
		local _, word, mode = cradleMode(rec, idx :: number)
		out.state, out.word = mode, word
	end
	for i = 1, 5 do
		local r = World.cradleRecord(i)
		local d = if Prompts and type(Prompts.distance) == "function" then Prompts.distance("cradle" .. i) else nil
		if r and d and d <= range then
			local _, word, mode = cradleMode(r, i)
			table.insert(out.inReach, { index = i, dist = math.floor(d * 10 + 0.5) / 10, state = mode, word = word })
		end
	end
	local t = os.clock()
	for _, at in World.readyChimes do
		if t - at <= 5 then
			out.chimes5s += 1
		end
	end
	return out
end

return World
