--!nonstrict
-- M15 Part B, FK5 (plan 5 row 6 / 5.2, the owner's answer: FADE): the building the player's camera is inside turns
-- see-through for this player only, and comes back when the camera leaves.
--   * Why: a building's art is non-colliding and its CollisionBox invisible, so Roblox's camera never stops in front of
--     it (studio/ImportBuildingsV2.luau:264-273). Backing up next to a house (third-person building, Part A) puts the
--     camera INSIDE it: back faces vanish and roof slabs cross the view (BI2 case 6, pose 6a).
--   * The rule (one test, every CHECK s, never per frame): a building of a plot within NEAR_PLOT studs of the camera is
--     "entered" when the camera lies inside its shape grown by ENTER studs on every side, and stays entered until
--     the camera is outside the shape grown by LEAVE studs (hysteresis: no chatter at the wall). The shape (FX5 second
--     pass, QB1 F1) is BuildingProfile: K slices of the CollisionBox with the art's bounds per slice; the whole box
--     when an id has no profile. Only the camera inside
--     counts: a house that merely stands between camera and avatar is NOT faded (the owner's sentence is about the
--     camera inside; fading every house in front of the avatar on a dense plot would make half a plot see-through).
--   * The look: LocalTransparencyModifier from each part's own value k to k + (1 - k) * FADE_TO over FADE_TIME s
--     (the front wall fade's numbers, WallView.luau:64-66), back the same way. "Less motion" fades too (opacity is not
--     motion: the lead's call). Buildings (plot.Items) only; decorations (plot.Decor) are small and never faded.
-- Ownership of LocalTransparencyModifier (FarPlots.luau:11-18 lists the other writers):
--   * A building is faded, and stays faded, only while ALL hold (letGoWhy): FarPlots does not own its plot (FK1's
--     FarPlots: ownsPlot false and drawState "full"; today's: isFar false; tested every frame while a record exists,
--     so a far switch lets go in its first frame); it is not held by Placement (moved / stored:
--     Placement.heldModel); no signature moment plays on it (Signature.isPlaying). The selected building and the
--     placement blocker fade like any other (lead's rulings, combined round). A NEW fade also needs: no cooldown, and
--     every part reads exactly 0 or 1 (nobody else is
--     mid-fade on it: e.g. a Mythic hatch's stage ghosting props near its camera). Any camera counts (the player's,
--     a hatch takeover, the Top view): a scripted camera inside a building shows the same slabs.
--   * Every part's value is read before the first write (k) and the value written is read back (w: the engine stores
--     a float). Parts at k = 1 (hidden by someone) are never touched.
--   * Another writer is detected, never fought: a tracked part that no longer reads w was written by someone else; the
--     building is let go at once. EVERY end of a record goes through release (a finished fade-out too): a part that
--     still reads w gets k back; a part someone else now holds becomes a DEBT {k, w}. A keeper (FarPlots, Signature)
--     that saved our w gives w back later; at the next check the part (held by nobody then) fades back to k from the
--     level it reads. A debt ends only when it is paid, when its part leaves the Workspace, or when a new fade takes the
--     part over while it reads k (never "settled" just because it reads k once: a keeper may still hold our w).
--   * Nothing is assumed 0; a part or building that is destroyed is simply forgotten.
-- API: SeeThrough.start(); SeeThrough.release(plotOrModel?) (lets go now; FK1's FarPlots calls it per model before it
-- keeps values); SeeThrough.isFaded(model); SeeThrough.debug(cmd, a) Studio only: "info" | "off" | "on" | "check" |
-- "near" | "audit" | "resetStats".
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Client = script.Parent
local World = require(Client:WaitForChild("World"))
-- M15 PB FX5 second pass (QB1 F1): the building's shape (slices), not its whole bounding box
local BuildingProfile = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared")
	:WaitForChild("BuildingProfile"))

local SeeThrough = {}

local CHECK = 0.15 -- s between camera checks
-- the faded building: this much of the way to invisible. M15 PB FX5: 0.85 -> 0.95. From inside, a building's mesh puts
-- SEVERAL faces between the camera and the avatar (the stargazer: three up-facing slab faces at y 5.88..6.26 across the
-- tower below the camera, FX5 report item A), and every face draws its own (1 - FADE_TO) layer: 0.85 stacked to a
-- strong cream band over the avatar's lower half with a hard edge where the slab ends. At 0.95 three stacked faces
-- leave about 14 % (one face at 0.85 left 15 %), a faint even hint
local FADE_TO = 0.95
local FADE_TIME = 0.25 -- s, in and out
local ENTER = 0.5 -- studs: the camera inside the box grown by this = inside (the near plane is 0.1)
local LEAVE = 1.5 -- studs: a faded building stays faded until the camera is outside the box grown by this
local NEAR_PLOT = 12 -- studs from a plot's land + porch: only these plots' buildings are tested
local COOLDOWN = 1.0 -- s after another writer took a building before it may fade again
SeeThrough.CONST = { CHECK = CHECK, FADE_TO = FADE_TO, FADE_TIME = FADE_TIME, ENTER = ENTER, LEAVE = LEAVE,
	NEAR_PLOT = NEAR_PLOT, COOLDOWN = COOLDOWN }

-- model -> { model, plot, parts = { [BasePart] = {k, w} }, a (0..1 fade), target (0 | 1), why }
local recs: { [Model]: any } = {}
local debts: { [BasePart]: any } = {} -- part -> { k, w, model, plot }
local cool: { [Model]: number } = {}
local enabled = true
-- combined round: the selected building fades too. With the camera inside it the outline is not seen either way
-- (stills 23 / 24: solid shows a slab corner and no outline; faded shows neither), and it comes back the moment the
-- camera leaves. Studio "selected" (true) restores the old exemption for comparisons.
local exemptSelected = false
local nearPlot = NEAR_PLOT -- Studio "near" (cost measurement only: test every plot's buildings)
local fadeTo = FADE_TO -- Studio "fadeTo" (FX5: still comparisons of other values; the game always uses FADE_TO)
local paused: string? = nil
local stepBound = false
local started = false
local last = { refused = {} :: { [string]: string } }
local stats = { checks = 0, checkSec = 0, maxCheckUs = 0, tested = 0, fades = 0, releases = 0, foreign = 0,
	debtsMade = 0, debtsPaid = 0, debtsAbsorbed = 0, debtsDropped = 0, writes = 0, stepSec = 0, steps = 0 }

local optionalMods: { [string]: any } = {}
local function optional(name: string): any
	local m = optionalMods[name]
	if m == nil then
		m = false
		local mod = Client:FindFirstChild(name)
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

local function plotsFolder(): Instance?
	local w = Workspace:FindFirstChild("HAC_World")
	return w and w:FindFirstChild("Plots")
end

local function plotOfModel(m: Instance): Instance?
	local f = m.Parent
	return if f and f.Name == "Items" then f.Parent else nil
end

-- the whole module stands still (everything let go) while one of these holds
local function pauseReason(): string?
	if not enabled then
		return "off"
	end
	local cam = Workspace.CurrentCamera
	if not cam then
		return "nocamera"
	end
	-- NOT paused by a scripted camera (hatch takeover, Top view): FK5's first build let go there and the Mythic hatch's
	-- blend-in then started inside the building with a wall slab across the view (clip 11). A hatch's stage
	-- (HatchSequence._stage, Mythic clearShot) only ghosts parts whose modifier reads exactly 0, so it never saves one
	-- of our values, and a part it ghosts first makes capture refuse the building ("other").
	return nil
end

-- FarPlots owns this plot's modifiers now? FK1's FarPlots: ownsPlot (hiding, hidden or giving back: nobody else
-- writes) and drawState (only "full" is plain); today's FarPlots: isFar. Works with either version.
local function farOwned(plot: Instance): string?
	local F = optional("FarPlots")
	if not F then
		return nil
	end
	if type(F.ownsPlot) == "function" then
		local ok, owned = pcall(F.ownsPlot, plot)
		if ok and owned then
			return "far:owned"
		end
	end
	if type(F.drawState) == "function" then
		local ok, s = pcall(F.drawState, plot)
		if ok and s ~= nil and s ~= "full" then
			return "far:" .. tostring(s)
		end
	end
	if type(F.isFar) == "function" and F.isFar(plot) then
		return "far"
	end
	return nil
end

-- must this building be let go (or never faded)? -> why, nil = it may stay faded. These hold for a fade that runs.
local function letGoWhy(m: Model, plot: Instance): string?
	if m.Parent == nil or plotOfModel(m) ~= plot then
		return "gone"
	end
	local far = farOwned(plot)
	if far then
		return far
	end
	local P = optional("Placement")
	if P then
		if type(P.heldModel) == "function" and P.heldModel() == m then
			return "held"
		end
		-- the selection outline is a Highlight, and a Highlight does not draw on a faded part (FK5 fix round, PLAY stills
		-- 20 / 21, measured at 0.85; FADE_TO is 0.95 since FX5, fainter still). exemptSelected decides (combined round, see FK5's report): true = the selected building
		-- stays solid. The placement blocker is NOT exempt (lead's ruling, combined round): it fades like any building.
		local sel = P.selected
		if exemptSelected and sel and type(P.findModelAt) == "function" and sel.cx and sel.cz then
			local ok, sm = pcall(P.findModelAt, sel.cx, sel.cz, sel.id, sel.rot)
			if ok and sm == m then
				return "selected"
			end
		end
	end
	local S = optional("Signature")
	if S and type(S.isPlaying) == "function" then
		local ok, playing = pcall(S.isPlaying, m)
		if ok and playing then
			return "signature"
		end
	end
	return nil
end

-- may a NEW fade start on this building now? (true) or why not
local function mayTouch(m: Model, plot: Instance): (boolean, string)
	local why = letGoWhy(m, plot)
	if why then
		return false, why
	end
	if (cool[m] or 0) > os.clock() then
		return false, "cooldown"
	end
	return true, "ok"
end

-- value of part p at fade a (0..1, eased) from its own value k
local function faded(k: number, a: number): number
	local e = 1 - (1 - a) * (1 - a) -- quad out
	return k + (1 - k) * fadeTo * e
end

local function write(p: BasePart, v: number): number
	p.LocalTransparencyModifier = v
	stats.writes += 1
	return p.LocalTransparencyModifier -- read back: the engine keeps a float
end

-- let go of one building now: own values back where nobody else wrote, debts where someone did
local function release(rec: any, why: string)
	if recs[rec.model] ~= rec then
		return
	end
	recs[rec.model] = nil
	stats.releases += 1
	for p, e in rec.parts do
		if p.Parent ~= nil then
			if p.LocalTransparencyModifier == e.w then
				if e.w ~= e.k then
					write(p, e.k)
				end
			else
				-- someone else holds the part now (a keeper that may have saved e.w): a debt, kept until our value comes
				-- back or the part leaves (FK5 fix round, RB1 N1: never "settled" because it reads k once)
				debts[p] = { k = e.k, w = e.w, model = rec.model, plot = rec.plot }
				stats.debtsMade += 1
			end
		end
	end
end

local function releaseAll(why: string)
	for _, rec in recs do
		release(rec, why)
	end
end

local step -- forward
local ensureStep -- forward

-- the fade level a (0..1) whose value is w for a part of own value k (inverse of faded)
local function levelOf(k: number, w: number): number
	if k >= 1 then
		return 0
	end
	local e = math.clamp((w - k) / ((1 - k) * fadeTo), 0, 1)
	return 1 - math.sqrt(1 - e)
end

-- debts: a keeper gave our w back -> the part is held by nobody (every keeper writes 1 while it holds), so the real
-- value goes back now, not after the cooldown / selection gates (FK5 fix round, RB1 S1), and by a fade-out from the
-- level it reads (no snap). Only FarPlots' own window is waited for (FK1: ownsPlot; nobody else writes then).
local function payDebts()
	local pay: { [Model]: any } = {}
	for p, d in debts do
		if p.Parent == nil or not p:IsDescendantOf(Workspace) then
			debts[p] = nil
			stats.debtsDropped += 1
		elseif p.LocalTransparencyModifier == d.w and not farOwned(d.plot) then
			debts[p] = nil
			stats.debtsPaid += 1
			local rec = recs[d.model]
			if rec or d.model.Parent == nil then
				write(p, d.k) -- (a record already runs on this building, or it left: no fade to join)
			else
				local r = pay[d.model]
				if not r then
					r = { model = d.model, plot = d.plot, parts = {}, a = 0, target = 0, why = "pay", n = 0, t0 = os.clock() }
					pay[d.model] = r
				end
				r.parts[p] = { k = d.k, w = d.w }
				r.n += 1
				r.a = math.max(r.a, levelOf(d.k, d.w))
			end
		end
	end
	for m, r in pay do
		if r.a <= 0 then
			for p, e in r.parts do
				write(p, e.k)
			end
		else
			recs[m] = r -- an ordinary record fading out; it ends by release("done") like every other
			ensureStep()
		end
	end
end

-- start fading a building: every part's own value first. Refused (nil, why) when someone else is mid-fade on it.
local function capture(m: Model, plot: Instance): (any, string?)
	local parts = {}
	local n = 0
	local absorbed = {}
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") and d.Name ~= "CollisionBox" and d.Name ~= "Root" then
			local v = d.LocalTransparencyModifier
			local debt = debts[d]
			if debt then
				if v ~= debt.k then
					return nil, "debt" -- an older value of ours (or a keeper's 1) is still out there: wait
				end
				-- the part reads its real value again (Placement writes a plain 0 after a move): the debt goes into
				-- the new record, which owns the part from here
				table.insert(absorbed, d)
			elseif v ~= 0 and v ~= 1 then
				return nil, "other" -- another writer is mid-fade on this building
			end
			if v < 1 then
				parts[d] = { k = v, w = v }
				n += 1
			end
		end
	end
	if n == 0 then
		return nil, "hidden"
	end
	for _, d in absorbed do
		debts[d] = nil
		stats.debtsAbsorbed += 1
	end
	return { model = m, plot = plot, parts = parts, a = 0, target = 1, why = "inside", n = n, t0 = os.clock() }, nil
end

-- parts that streamed into a faded building: tracked from their own value
local function adoptNew(rec: any)
	for _, d in rec.model:GetDescendants() do
		if d:IsA("BasePart") and rec.parts[d] == nil and d.Name ~= "CollisionBox" and d.Name ~= "Root" then
			local v = d.LocalTransparencyModifier
			if not debts[d] and (v == 0) then
				rec.parts[d] = { k = v, w = v }
				rec.n += 1
			end
		end
	end
end

-- the camera test: within `margin` studs of the building's SHAPE (BuildingProfile: K horizontal slices of the
-- CollisionBox, each with the bounds of the art in it, generated offline from the meshes), so a camera in the free air
-- of the box's upper corners (beside a tapered roof, QB1 F1) no longer fades the building. An id without a profile
-- falls back to the whole box; a building without a CollisionBox is never faded. Studio "shape false" = the box (the
-- first rounds' rule) for comparisons.
local useShape = true
local function inside(m: Model, cam: Vector3, margin: number): boolean
	local box = m:FindFirstChild("CollisionBox")
	if not (box and box:IsA("BasePart")) then
		return false
	end
	local lp = box.CFrame:PointToObjectSpace(cam)
	if not useShape then
		return BuildingProfile.inBox(lp, box.Size, margin)
	end
	return BuildingProfile.inside(m.Name, lp, box.Size, margin)
end

ensureStep = function()
	if stepBound then
		return
	end
	stepBound = true
	-- after the camera and after FarPlots, Mythic clearShot and PlaceAim (all Camera + 1): the fade is written once the
	-- frame's camera is known
	RunService:BindToRenderStep("HAC_SeeThrough", Enum.RenderPriority.Camera.Value + 2, step)
end

step = function(dt: number)
	local t0 = os.clock()
	local busy = false
	for m, rec in recs do
		-- (combined round) the step stays bound while ANY record exists, not only while one fades (end of step).
		-- Combined round (FK1 + FK5): FarPlots' block fade-in is 0.35 s; at 10 to 15 fps the 0.15 s check could leave
		-- a faded building inside half-opaque blocks for a frame. The far test (2 to 3 calls per record) runs every
		-- frame instead, right after FarPlots' step (Camera + 1), so the release lands in the switch's first frame.
		local far = farOwned(rec.plot)
		if far then
			release(rec, far)
			continue
		end
		if rec.a ~= rec.target then
			busy = true
			local d = math.min(dt, 1 / 15) / FADE_TIME
			rec.a = if rec.target > rec.a then math.min(rec.target, rec.a + d) else math.max(rec.target, rec.a - d)
			for p, e in rec.parts do
				-- a part someone else wrote is left alone here; the next check lets the building go
				if p.Parent ~= nil and p.LocalTransparencyModifier == e.w then
					e.w = write(p, faded(e.k, rec.a))
				end
			end
			if rec.a == 0 and rec.target == 0 then
				-- faded back out: own values back, and a part another writer took in the last frames (a keeper that
				-- saved one of our values: Signature, today's FarPlots) becomes a debt like any release, never
				-- forgotten (FK5 fix round, RB1 B1)
				release(rec, "done")
			end
		end
	end
	if next(recs) then
		busy = true
	end
	stats.steps += 1
	stats.stepSec += os.clock() - t0
	if not busy then
		stepBound = false
		RunService:UnbindFromRenderStep("HAC_SeeThrough")
	end
end

local function check()
	local t0 = os.clock()
	stats.checks += 1
	-- 1. debts first: a value of ours that came back is replaced by the real one before anything new is captured
	if next(debts) then
		payDebts()
	end
	-- 2. paused: let everything go
	paused = pauseReason()
	if paused then
		if next(recs) then
			releaseAll("pause:" .. paused)
		end
		table.clear(cool)
		stats.checkSec += os.clock() - t0
		return
	end
	local cam = (Workspace.CurrentCamera :: Camera).CFrame.Position
	-- 3. integrity of what we hold: a part gone is forgotten; a part written by someone else lets the building go
	for m, rec in recs do
		local foreign = false
		for p, e in rec.parts do
			if p.Parent == nil then
				rec.parts[p] = nil
				rec.n -= 1
			elseif p.LocalTransparencyModifier ~= e.w then
				foreign = true
			end
		end
		local why = letGoWhy(m, rec.plot) -- (the cooldown is a rule for NEW fades only)
		if foreign or why then
			if foreign then
				stats.foreign += 1
				cool[m] = os.clock() + COOLDOWN
			end
			release(rec, if foreign then "foreign" else why :: string)
		elseif rec.target == 1 then
			adoptNew(rec)
		end
	end
	-- 4. the camera test on the near plots
	local want: { [Model]: Instance } = {}
	local plots = plotsFolder()
	if plots then
		for _, plot in plots:GetChildren() do
			local items = plot:FindFirstChild("Items")
			if items and plot:FindFirstChild("Floor") and World.plotDistance(plot, cam) <= nearPlot then
				for _, m in items:GetChildren() do
					if m:IsA("Model") then
						stats.tested += 1
						local rec = recs[m]
						local margin = if rec and rec.target == 1 then LEAVE else ENTER
						if inside(m, cam, margin) then
							want[m] = plot
						end
					end
				end
			end
		end
	end
	table.clear(last.refused)
	for m, plot in want do
		local rec = recs[m]
		if rec then
			rec.target = 1
		else
			local ok, why = mayTouch(m, plot)
			if ok then
				local r, whyNot = capture(m, plot)
				if r then
					recs[m] = r
					stats.fades += 1
				else
					last.refused[m.Name] = whyNot :: string
				end
			else
				last.refused[m.Name] = why
			end
		end
	end
	for m, rec in recs do
		if not want[m] then
			rec.target = 0
		end
	end
	for _, rec in recs do
		if rec.a ~= rec.target then
			ensureStep()
			break
		end
	end
	for m, t in cool do
		if t <= os.clock() then
			cool[m] = nil
		end
	end
	local dt = os.clock() - t0
	stats.checkSec += dt
	stats.maxCheckUs = math.max(stats.maxCheckUs, dt * 1e6)
end

-- let go now (FarPlots' hook before a switch reads any value; see FK5's report): a plot, one building, or everything
-- (FK1's FarPlots passes each model right before it keeps that model's values.) A debt whose part already reads our
-- value again is paid at once too, so the caller keeps the real value, not ours.
function SeeThrough.release(x: Instance?)
	for m, rec in recs do
		if x == nil or x == m or x == rec.plot then
			release(rec, "hook")
		end
	end
	for p, d in debts do
		if (x == nil or x == d.model or x == d.plot) and p.Parent ~= nil and p.LocalTransparencyModifier == d.w then
			write(p, d.k)
			debts[p] = nil
			stats.debtsPaid += 1
		end
	end
end

-- is this building faded by this module right now? (read-only, for other modules)
function SeeThrough.isFaded(m: Instance): boolean
	return recs[m :: Model] ~= nil
end

local function info(): any
	local out = {}
	for m, rec in recs do
		table.insert(out, { name = m.Name, plot = rec.plot.Name, why = rec.why, a = rec.a, target = rec.target, parts = rec.n,
			key = m:GetAttribute("Key"), forS = os.clock() - rec.t0 })
	end
	local nd = 0
	for _ in debts do
		nd += 1
	end
	local cam = Workspace.CurrentCamera
	return { enabled = enabled, paused = paused or false, faded = out, debts = nd, refused = table.clone(last.refused),
		camera = cam and cam.CFrame.Position or false, const = SeeThrough.CONST, fadeTo = fadeTo, shape = useShape,
		stats = { checks = stats.checks, checkMsTotal = stats.checkSec * 1000,
			checkUsMean = if stats.checks > 0 then stats.checkSec * 1e6 / stats.checks else 0, checkUsMax = stats.maxCheckUs,
			tested = stats.tested, fades = stats.fades, releases = stats.releases, foreign = stats.foreign,
			debtsMade = stats.debtsMade, debtsPaid = stats.debtsPaid, debtsAbsorbed = stats.debtsAbsorbed, debtsDropped = stats.debtsDropped,
			writes = stats.writes, stepMsTotal = stats.stepSec * 1000, steps = stats.steps } }
end

-- Studio debug (HAC_ClientDebug "seethrough"): info | off (lets everything go now, no more fades) | on | check (one
-- check now) | near (n: plots within n studs are tested; nil = NEAR_PLOT; cost measurement) | resetStats | audit
-- (info + every building part between 0 and 1 that no record and no debt explains) | selected (true: the selected
-- building stays solid, the old rule; default false)
function SeeThrough.debug(cmd: string?, a: any): any
	if not RunService:IsStudio() then
		return nil
	end
	if cmd == "off" then
		enabled = false
		releaseAll("off")
	elseif cmd == "on" then
		enabled = true
	elseif cmd == "check" then
		check()
	elseif cmd == "selected" then
		exemptSelected = a == true -- true: the selected building stays solid (the first rounds' rule)
	elseif cmd == "shape" then
		-- FX5 second pass: false = test the whole CollisionBox (the old rule) for before / after stills; true = the shape
		useShape = a ~= false
	elseif cmd == "fadeTo" then
		-- FX5: compare another depth (lets everything go first, so no record or debt mixes two curves); nil = FADE_TO
		releaseAll("fadeTo")
		-- clamped to 0.5..0.99 (RB2 N4): at 1 a faded part reads 1 like a keeper's hold, which the debt logic must tell
		-- apart, and at 0 levelOf divides by zero
		fadeTo = math.clamp(tonumber(a) or FADE_TO, 0.5, 0.99)
	elseif cmd == "near" then
		nearPlot = tonumber(a) or NEAR_PLOT -- cost measurement: a large number tests every plot's buildings each check
	elseif cmd == "resetStats" then
		for k in stats do
			stats[k] = 0
		end
	elseif cmd == "audit" then
		-- QA: every building part on every plot whose modifier lies strictly between 0 and 1 and that this module
		-- neither fades now nor holds a debt for (a leaked value, or another writer mid-fade). Reads only.
		local owned: { [BasePart]: boolean } = {}
		for _, rec in recs do
			for p in rec.parts do
				owned[p] = true
			end
		end
		local loose, n = {}, 0
		local plots = plotsFolder()
		for _, plot in (if plots then plots:GetChildren() else {}) do
			local items = plot:FindFirstChild("Items")
			for _, d in (if items then items:GetDescendants() else {}) do
				if d:IsA("BasePart") then
					n += 1
					local v = d.LocalTransparencyModifier
					if v > 0 and v < 1 and not owned[d] and not debts[d] and #loose < 20 then
						table.insert(loose, d:GetFullName() .. " = " .. v)
					end
				end
			end
		end
		local r = info()
		r.audit = { parts = n, loose = loose }
		return r
	end
	return info()
end

function SeeThrough.start()
	if started then
		return
	end
	started = true
	task.spawn(function()
		while true do
			task.wait(CHECK)
			local ok, err = pcall(check)
			if not ok then
				warn("[HAC] SeeThrough: " .. tostring(err))
				pcall(releaseAll, "error")
				task.wait(2)
			end
		end
	end)
	-- respawn, teleport, a visit: nothing to do here; the camera test follows the camera, so a building the camera left
	-- fades back on the next check
end

return SeeThrough
