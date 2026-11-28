--!strict
-- M14 Part 4 (L3, contract 5c; FP1: the full-detail triangle budget): the pure rules of the far-plot saving step
-- (src/client/FarPlots.luau draws them). No Instances: a spec tests every rule (src/tests/FarPlotsSpec.luau).
--   * near / far by distance: a plot is far when its nearest edge (World.plotDistance: floor + owned land + porch) is
--     more than FAR studs from BOTH the camera and the local character; a margin keeps a plot from flickering at the
--     boundary: a near plot turns far only past FAR + MARGIN, a far plot turns near again at FAR or closer.
--   * FP1, the budget (FarPlan.plan): the plots the distance rule would draw in full are the CANDIDATES. They are put in
--     order (the plot the character stands on, then the own plot, then nearest first; a plot drawn in full now keeps
--     its place unless a challenger is nearer by STICK studs) and walked: the first is always drawn in full, each next
--     one only while the running sum of the plots' triangle costs stays at or under FULL_BUDGET; a candidate that does
--     not fit is drawn as blocks exactly like a far plot, and the walk goes on (a later, cheaper one may still fit).
--     When every candidate fits, the result is the distance rule's. The own plot is a plot like any other beyond FAR.
--   * the block of a building: its CollisionBox (the importer's box around the art), footprint shrunk a little so
--     neighbours read as separate blocks, plus a thin snow cap on top (shown only while it snows).
--   * the colour: the Base part's colour softened toward a pale grey-white (L2 still 04: 35 %).
--   * the per-frame work budget of a switch (L2: ~2,000 writes, 2-6 ms per plot; two in one frame 18.6 ms).
--   * M15 PB FK1, the order rule (plan 5.1, item 2): a plot drawn in full that is in front of the camera and within
--     KEEP_NEAR studs keeps its place in the order against any challenger except the plot stood on and the own plot
--     (planClass); otherwise STICK as before. The budget itself is unchanged.
--   * M15 PB FX5 (fix round, clip 4b): a plot drawn as blocks that is in front of the camera within KEEP_NEAR
--     (FarPlan.seen) gets STICK - SEEN_MARGIN, so a clearly nearer plot the player looks at is no longer held as blocks
--     by a farther plot in full that the camera does not see. A plot just handed the budget keeps it HAND_HOLD seconds
--     (FarPlan.holdUntil), so an orbiting camera does not hand it back mid-fade.
--   * M15 PB FK1, the fade (plan 5.1): a switch is a short cross-fade of the BLOCKS only (FarPlan.fade / fadePhase):
--     to far, the blocks fade in over FADE s in front of the still shown buildings, then the buildings are hidden; to
--     near, the buildings are shown at once inside the still opaque blocks, then the blocks fade out. A building is
--     never see-through and never hidden while its block is less than opaque. Kept under "Less motion" (lead: opacity
--     is not motion).
local FarPlan = {}

FarPlan.FAR = 100 -- studs: the contract's one distance (no middle step)
-- studs past FAR before a near plot turns far (hysteresis). M15 PB FK1: 8 -> 20 (plan 5.1): a plot that just turned
-- full stays full until 120 studs, so walking to and fro near the edge no longer flips it; triangles are capped by
-- FULL_BUDGET whatever the distance
FarPlan.MARGIN = 20
FarPlan.MOVE_STEP = 2 -- studs the camera or the character must move before the plots are decided again
FarPlan.BUDGET_MS = 1.25 -- script time per frame for spread work (switches, first blocks); the target is under 2 ms
-- (checked between models, so a frame may run one model past it: measured worst 0.55 ms over at 1.5)
-- studs: a plot that must turn near this close (a teleport: "My Plot", a visit) is finished at once, in the frame before
-- it is drawn (measured: one plot 2.5-4 ms in that one frame). 30 = the landing plot only; the plot across the street
-- (~55 studs, behind the camera on arrival) is spread like any other switch.
FarPlan.URGENT = 30
-- FP1: the most triangles (sum of the buildings' Tris + AddOnTris attributes) the plots drawn in full may hold together;
-- the first candidate is drawn in full whatever it costs. Measured (docs/m14/FP1_far_plot_budget.md, 828 reachable
-- views, Level21): the world with all six full plots drawn as blocks is at most 197k triangles, so
-- FULL_BUDGET + world + blocks stays under the owner's 1,000,000 (780k + 197k = 977k). Director's ruling (contract 5e
-- 19): 780,000, not the 750,000 a 950k margin would give, so that the four plots at a junction of a normally built
-- street (measured 759k and 775k together) are all still drawn in full; a full plot is 558k to 576k, so on a street
-- of completely full plots one plot is in full for any budget from 576k to 1,119k.
FarPlan.FULL_BUDGET = 780000
FarPlan.STICK = 12 -- studs a challenger must be nearer than a plot drawn in full to take its place in the order
-- M15 PB FK1, the order rule: a plot drawn in full, in front of the camera (FarPlan.inFront) and at most KEEP_NEAR studs
-- away (FarPlan.distance) is kept: only the plot stood on and the own plot come before it
FarPlan.KEEP_NEAR = 70
FarPlan.FRONT_COS = 0.5 -- in front: some point of the plot within 60 degrees of the camera's look direction
FarPlan.FADE = 0.35 -- seconds a block fade takes (in or out)
FarPlan.FADE_DT = 0.1 -- the most seconds one frame may advance a fade (a hitch does not skip the fade)
-- the most block writes one plot's fade makes in one frame (measured in Play: 640 writes ~0.55 ms, so a full plot of
-- 320 buildings with snow caps, faded in every frame, plus the other plot of a swap, would cost ~1.1 ms a frame).
-- Above it a fade frame repaints every stride-th block in turn (FarPlan.fadeStride); the last frame paints all
FarPlan.FADE_WRITES = 256
-- the plot the character stands on comes before the own plot (false = the own plot first whenever it is within FAR,
-- so a visited plot across the street from a full own plot is drawn as blocks under the visitor's feet)
FarPlan.STAND_FIRST = true
FarPlan.JUMP = 20 -- studs the character moved between two decisions = a teleport (a budget switch is then urgent too)
FarPlan.HOLD_GRACE = 3 -- seconds the own plot stays drawn in full after the Build view / a layout request ends
FarPlan.FOOTPRINT = 0.86 -- block footprint as a share of the CollisionBox footprint
FarPlan.SOFTEN = 0.35 -- share of the way from the Base colour toward PALE
FarPlan.PALE = Color3.fromRGB(226, 228, 232)
FarPlan.SNOW = Color3.fromRGB(240, 244, 248) -- World's SNOW.white
FarPlan.CAP_MIN, FarPlan.CAP_MAX, FarPlan.CAP_SHARE = 0.4, 1.2, 0.08 -- cap thickness: share of the height, clamped
FarPlan.CAP_OVERHANG = 0.3 -- studs the cap sticks out on every side

-- the distance that decides: the nearer of camera and character (nil = not known, e.g. no character yet)
function FarPlan.distance(camD: number?, charD: number?): number
	local a = if type(camD) == "number" then camD else math.huge
	local b = if type(charD) == "number" then charD else math.huge
	return math.min(a, b)
end

-- is the plot far by DISTANCE now? wasFar = its state so far (drawn as blocks, for either reason). FP1: the own plot
-- is no exception any more (a third argument is ignored)
function FarPlan.isFar(wasFar: boolean, d: number, _own: boolean?): boolean
	if d ~= d then
		return false
	end
	if wasFar then
		return d > FarPlan.FAR
	end
	return d > FarPlan.FAR + FarPlan.MARGIN
end

-- FP1: the budget. One entry per tracked plot:
--   key (anything: the result maps use it), name (a stable tie-break), d (FarPlan.distance), cost (triangles),
--   wasFar (drawn as blocks now), own (the local player's plot), stand (the character stands on it, or it is held:
--   the Build view is open on it), front (M15 PB FK1: in front of the camera, FarPlan.inFront; nil = not known = no).
-- Returns far[key] (true = blocks), why[key] ("far" = beyond the distance, "first" = the first candidate, "fits",
-- "budget" = a candidate over the budget) and the triangle sum of the plots drawn in full.
export type PlanPlot = {
	key: any, name: string?, d: number, cost: number, wasFar: boolean, own: boolean?, stand: boolean?, front: boolean?,
	held: boolean?, dChar: number?,
}

-- M15 PB FK1: is this plot kept by the order rule (drawn in full now, in front of the camera, within KEEP_NEAR)?
function FarPlan.kept(p: PlanPlot): boolean
	return not p.wasFar and p.front == true and p.d == p.d and p.d <= FarPlan.KEEP_NEAR
end

-- M15 PB FX5 second pass (RB2 SF2, lead's ruling): a plot that was just handed the budget by another plot keeps it for
-- HAND_HOLD seconds. Without it an orbiting camera at zoom 18+ (the deciding distance is the nearer of camera and
-- character, so it swings by up to the zoom in one turn) handed the budget over and back within a second, reversing the
-- block fade mid-way (RB2: standing at (-112, -30), zoom 25: Plot2 in at yaw 242, out 0.8 s later, every turn).
-- The hold only ORDERS the plot (class 2, like a kept plot): it still turns far when it leaves the distance range
-- (isFar is tested before the order), the plot stood on and the own plot still come first, and the sum walk still
-- keeps every plot in full inside the budget, so no turn to far the budget needs is ever delayed. FarPlots sets
-- held = (not wasFar) and now < the time FarPlan.holdUntil returned; FK1's "a turn to near waits" is untouched.
FarPlan.HAND_HOLD = 1.5

function FarPlan.holdUntil(now: number, wasFar: boolean, far: boolean, wasWhy: string?, hurried: boolean): number?
	if wasFar and not far and wasWhy == "budget" and not hurried then
		return now + FarPlan.HAND_HOLD
	end
	return nil
end

-- the order classes: the plot stood on (STAND_FIRST), the own plot, a kept plot (FK1) or a held hand-over (FX5), the rest
local function planClass(p: PlanPlot): number
	if p.stand and FarPlan.STAND_FIRST then
		return 0
	end
	if p.own then
		return 1
	end
	return if FarPlan.kept(p) or (p.held == true and not p.wasFar) then 2 else 3
end

-- M15 PB FX5: is this plot drawn as blocks although it is in front of the camera and within KEEP_NEAR (the player sees
-- the blocks)? Such a challenger gets most of the STICK a plot in full gets (STICK - SEEN_MARGIN), so a seen plot that
-- is clearly nearer than a plot in full that is not kept takes its place. Without this a plot in full BEHIND the camera
-- kept the budget against a nearer plot the player looks at for as long as it stayed within STICK (clip 4b: Plot4
-- blocks at 63 studs in front, Plot2 full at 68 behind, for 21 s). Second pass (RB2 SF1): the full STICK (margin 0)
-- left only about 8 studs between the two hand-over points of clip 4b, and pacing 8 to 12 studs there swapped every
-- second. SEEN_MARGIN 4 puts them about 10.5 studs apart (east x -103.3, west x -113.8 in FarPlotsSpec 7c's camera
-- model; RB2 proposed 3, which in that model still swapped 10 times pacing x -113 <-> -101) and still gives the nearer
-- plot back on every leg of clip 4b (62.9 - 8 = 54.9 beats 68.4 - 12 = 56.4; the margin must stay under 5.5 for that).
-- Pacing wider than that gap still swaps once per leg: that is a crossing, not a flap.
-- Limits (not a guarantee of "one swap per crossing"): the deciding distance of the plan stays the nearer of camera and
-- character, so with a far zoom an orbit can hand the budget over during a turn (it already did before FX5: FK1's
-- section 5 note 1). FX5 adds no such swaps (seen is measured from the character, below), and HAND_HOLD keeps every
-- hand-over at least 1.5 s, so no fade is reversed mid-way (FarPlotsSpec 7c, orbits at zoom 25 and 35).
FarPlan.SEEN_MARGIN = 4

-- "within KEEP_NEAR" for seen is measured from the CHARACTER when known (dChar), not from the nearer of camera and
-- character: an orbiting camera at zoom 25 swung Plot2 to 60.7 studs for a moment and made it "seen" (RB2 SF2); from
-- the character it stays at 72. Clip 4b is unchanged (Plot4's distance comes from the character there). Model (7c
-- grid, 115 orbit positions at zoom 25): swaps 29 with the camera distance, 25 with the character's, 25 without seen
function FarPlan.seen(p: PlanPlot): boolean
	local d = if type(p.dChar) == "number" then p.dChar else p.d
	return p.wasFar and p.front == true and d == d and d <= FarPlan.KEEP_NEAR
end

local function planKey(p: PlanPlot): number
	local d = if p.d ~= p.d then 0 else p.d
	if not p.wasFar then
		return d - FarPlan.STICK
	end
	return if FarPlan.seen(p) then d - (FarPlan.STICK - FarPlan.SEEN_MARGIN) else d
end

local function planBefore(a: PlanPlot, b: PlanPlot): boolean
	local ca, cb = planClass(a), planClass(b)
	if ca ~= cb then
		return ca < cb
	end
	local ka, kb = planKey(a), planKey(b)
	if ka ~= kb then
		return ka < kb
	end
	if a.wasFar ~= b.wasFar then
		return not a.wasFar -- equal: the plot drawn in full keeps its place
	end
	return tostring(a.name) < tostring(b.name)
end

function FarPlan.plan(plots: { PlanPlot }, budget: number?): ({ [any]: boolean }, { [any]: string }, number)
	local limit = if type(budget) == "number" then budget else FarPlan.FULL_BUDGET
	local far: { [any]: boolean } = {}
	local why: { [any]: string } = {}
	local cands: { PlanPlot } = {}
	for _, p in plots do
		if FarPlan.isFar(p.wasFar, p.d) then
			far[p.key], why[p.key] = true, "far"
		else
			table.insert(cands, p)
		end
	end
	table.sort(cands, planBefore)
	local sum = 0
	for i, p in cands do
		local cost = if type(p.cost) == "number" and p.cost == p.cost and p.cost > 0 then p.cost else 0
		if i == 1 then
			far[p.key], why[p.key] = false, "first"
			sum += cost
		elseif sum + cost <= limit then
			far[p.key], why[p.key] = false, "fits"
			sum += cost
		else
			far[p.key], why[p.key] = true, "budget"
		end
	end
	return far, why, sum
end

-- FP1: did the character jump (a teleport) between two decisions? Walking never covers JUMP studs in one frame
function FarPlan.jumped(a: Vector3?, b: Vector3?): boolean
	if a == nil or b == nil then
		return a ~= b
	end
	return (a - b).Magnitude >= FarPlan.JUMP
end

-- M15 PB FK1: is some point of a plot in front of the camera? look = the camera's look direction (any length);
-- points = e.g. the plot's floor corners and centre. True when one of them is within acos(FRONT_COS) of the look.
function FarPlan.inFront(camPos: Vector3?, look: Vector3?, points: { Vector3 }): boolean
	if camPos == nil or look == nil or look.Magnitude < 1e-6 then
		return false
	end
	local u = look.Unit
	for _, p in points do
		local v = p - camPos
		if v.Magnitude < 1e-6 or v.Unit:Dot(u) >= FarPlan.FRONT_COS then
			return true
		end
	end
	return false
end

-- M15 PB FK1, the fade. o = how opaque the plot's blocks are (0 = hidden, 1 = opaque; the blocks' modifier is 1 - o).
-- One frame of dt seconds moves o toward 1 (far) or 0 (near) by dt / FADE (dt clamped to FADE_DT, never negative).
function FarPlan.fade(o: number, far: boolean, dt: number): number
	local step = math.clamp(if dt == dt then dt else 0, 0, FarPlan.FADE_DT) / FarPlan.FADE
	if far then
		return math.min(1, o + step)
	end
	return math.max(0, o - step)
end

-- M15 PB FK1: of a plot whose fade would write `writes` block modifiers in one frame, every stride-th block is
-- repainted per frame (in turn), so a frame writes at most about FADE_WRITES
function FarPlan.fadeStride(writes: number): number
	if writes ~= writes or writes <= FarPlan.FADE_WRITES then
		return 1
	end
	return math.ceil(writes / FarPlan.FADE_WRITES)
end

-- M15 PB FK1 (fix round 1, RB1 S2): the stride one fade frame uses at opacity o; the last frame of a fade (o at 0 or 1)
-- always repaints every block, so no block is left at a mid value
function FarPlan.paintStride(o: number, writes: number): number
	if o <= 0 or o >= 1 then
		return 1
	end
	return FarPlan.fadeStride(writes)
end

-- M15 PB FK1 (fix round 1, RB1 B1): does a plot turning near wait before it shows its buildings? A calm switch waits
-- while any other plot turning far still draws its buildings (its hide walk is not done), so a swap never draws the
-- old and the new full set together and FULL_BUDGET holds by construction (outside the frames of one hide walk, where
-- the old set is only partly drawn and the new one not at all). A hurried switch (teleport, Studio controls, the held
-- own plot), an urgent one, the plot stood on and the own plot never wait.
function FarPlan.showWaits(hurried: boolean, priority: boolean, otherFarDrawn: boolean): boolean
	return otherFarDrawn and not hurried and not priority
end

-- M15 PB FK1 (fix round 1, RB1 S1 / S3): who owns the building modifiers of a plot, and how it is drawn. anyKept = some
-- building part OR light still holds a value FarPlots kept (the same test fadePhase gets as anyHidden).
--   owns: the hide walk has started (hiding) or something kept is still to be given back. While true, no other
--   module writes the modifiers (FarPlots.ownsPlot) and no signature moment starts (FarPlots.isFarModel).
function FarPlan.owns(hiding: boolean, anyKept: boolean): boolean
	return hiding or anyKept
end

-- "full" | "toBlocks" | "blocks" | "toFull" (FarPlots.drawState), from the same inputs as fadePhase
function FarPlan.drawState(far: boolean, o: number, anyKept: boolean, hideDone: boolean, ready: boolean): string
	local ph = FarPlan.fadePhase(far, o, anyKept, hideDone, ready)
	if ph == "blocks" or ph == "full" then
		return ph
	end
	return if far then "toBlocks" else "toFull"
end

-- M15 PB FK1: what a plot's switch does next (the state machine FarPlots runs; pure, so the spec walks it).
--   far: the decision (blocks wanted); o: block opacity; anyHidden: some building part is hidden by FarPlots;
--   hideDone: the hide walk since the last far decision finished; ready: every building has its block.
-- To far:  "prep" (make missing blocks, still invisible) -> "fadeIn" -> "hide" (buildings hidden, model by model)
--          -> "blocks" (settled).
-- To near: "show" (every kept value back at once or in chunks, blocks still opaque) -> "fadeOut" -> "full" (settled).
-- So a building is hidden only while its block is opaque (o = 1), and blocks fade only while every building shows.
function FarPlan.fadePhase(far: boolean, o: number, anyHidden: boolean, hideDone: boolean, ready: boolean): string
	if far then
		if not ready then
			return "prep"
		elseif o < 1 then
			return "fadeIn"
		elseif not hideDone then
			return "hide"
		end
		return "blocks"
	end
	if anyHidden then
		return "show"
	elseif o > 0 then
		return "fadeOut"
	end
	return "full"
end

-- must a plot that turns near be finished in this frame (no budget)?
function FarPlan.urgent(d: number): boolean
	return d <= FarPlan.URGENT
end

-- has the viewer moved enough since the last decision? (positions may be nil: no character / camera)
function FarPlan.moved(a: Vector3?, b: Vector3?): boolean
	if a == nil or b == nil then
		return a ~= b
	end
	return (a - b).Magnitude >= FarPlan.MOVE_STEP
end

function FarPlan.blockColor(base: Color3): Color3
	return base:Lerp(FarPlan.PALE, FarPlan.SOFTEN)
end

-- box = the CollisionBox size (its CFrame is the block's centre). Returns the body size, the cap size and the cap
-- centre's height above the box centre. The body keeps the box's height; the cap sits on top of it.
function FarPlan.block(box: Vector3): (Vector3, Vector3, number)
	local sx, sy, sz = math.max(box.X, 0.5), math.max(box.Y, 0.5), math.max(box.Z, 0.5)
	local body = Vector3.new(sx * FarPlan.FOOTPRINT, sy, sz * FarPlan.FOOTPRINT)
	local capH = math.clamp(sy * FarPlan.CAP_SHARE, FarPlan.CAP_MIN, FarPlan.CAP_MAX)
	local o = FarPlan.CAP_OVERHANG * 2
	local cap = Vector3.new(body.X + o, capH, body.Z + o)
	return body, cap, sy / 2 + capH / 2
end

-- stage pieces: the three star-stage nodes of a building (stage 2 has two names: classic / themed art)
FarPlan.STAGE_NODES = { stage1_lights = true, stage2_flowers = true, stage2_extras = true, stage3_resident = true }
-- parts never drawn (always Transparency 1): skipped when hiding, so a far switch writes fewer properties
FarPlan.SKIP_PARTS = { Root = true, CollisionBox = true }

return FarPlan
