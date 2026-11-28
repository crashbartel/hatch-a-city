--!nonstrict
-- M14 Part 4 (L3, contract 5c): the pure rules of the far-plot saving step (src/shared/FarPlan.luau; drawn by
-- src/client/FarPlots.luau). Usage: require(FarPlotsSpec)(sharedModulesByName) -> { passed, failed, lines }.
--   1. constants: one distance (100), a positive margin, a budget under 2 ms, urgent inside the far distance.
--   2. near / far: the nearer of camera and character decides; within 100 studs always near (from either side of the
--      margin); past 100 + margin far; inside the margin the plot keeps its state (no flicker); a sweep in and out
--      flips exactly twice. FP1: the own plot is far like any other beyond the distance.
--   3. blocks: body keeps the box height and shrinks the footprint, cap sits exactly on top and overhangs, tiny / zero
--      boxes stay valid; colour is softened toward the pale tone (between the two, never the input for a dark colour).
--   4. moved: the move step threshold; nil positions.
--   5. FP1, the full-detail triangle budget (FarPlan.plan), as behaviour: nearest first; the first candidate always in
--      full; a candidate over the budget is blocks and the walk goes on; stickiness (no swapping between equally near
--      plots, a walk past a junction switches each plot once); the own plot first within FAR, far beyond it; the plot
--      stood on before the own plot; with everything fitting the result is the distance rule's, case by case.
--   6-8. M15 PB FK1: the margin of 20 (to and fro at the edge flips once); the order rule (a plot in full, in front,
--      within KEEP_NEAR keeps its place except against the plot stood on and the own plot; the budget still holds);
--      inFront; the block fade (FarPlan.fade) and the switch's state machine (FarPlan.fadePhase), walked by a
--      simulation: never a hidden building behind a see-through block, no jumps, every plot settles.
type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local P = Shared.FarPlan
	local lines: { string } = {}
	local passed, failed = 0, 0
	local function check(name: string, ok: any, detail: any?)
		if ok then
			passed += 1
			table.insert(lines, "PASS " .. name)
		else
			failed += 1
			table.insert(lines, "FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		end
	end
	if P == nil then
		check("Shared.FarPlan is loaded", false, "src/shared/FarPlan.luau not synced")
		return { passed = passed, failed = failed, lines = lines }
	end
	local ok, err = pcall(function()
		-- 1 ---------------------------------------------------------------------------------------------------------
		check("FAR is the contract's 100 studs", P.FAR == 100)
		check("margin is positive and small", P.MARGIN > 0 and P.MARGIN <= 20, P.MARGIN)
		check("budget is under 2 ms a frame", P.BUDGET_MS > 0 and P.BUDGET_MS < 2, P.BUDGET_MS)
		check("urgent distance is inside FAR", P.URGENT > 0 and P.URGENT < P.FAR)
		check("move step is positive and below the margin", P.MOVE_STEP > 0 and P.MOVE_STEP < P.MARGIN)
		-- 2 ---------------------------------------------------------------------------------------------------------
		check("distance: nearer of camera and character", P.distance(150, 40) == 40 and P.distance(30, 400) == 30)
		check("distance: a missing side is ignored", P.distance(nil, 70) == 70 and P.distance(120, nil) == 120)
		check("distance: both missing = infinitely far", P.distance(nil, nil) == math.huge)
		local allNear = true
		for d = 0, P.FAR, 0.5 do
			if P.isFar(false, d) or P.isFar(true, d) then
				allNear = false
			end
		end
		check("within FAR always near, from either state", allNear)
		check("past FAR + margin a near plot turns far", P.isFar(false, P.FAR + P.MARGIN + 0.01))
		check("inside the margin a near plot stays near", not P.isFar(false, P.FAR + P.MARGIN * 0.5))
		check("inside the margin a far plot stays far", P.isFar(true, P.FAR + P.MARGIN * 0.5))
		check("exactly at FAR + margin still near", not P.isFar(false, P.FAR + P.MARGIN))
		check("FP1: the own plot is far beyond the distance like any other", P.isFar(false, 1e6, true) and P.isFar(true, P.FAR + 1, true)
			and not P.isFar(false, P.FAR, true) and not P.isFar(true, P.FAR, true))
		check("NaN distance is near", not P.isFar(true, 0 / 0))
		check("infinite distance (nothing known) is far", P.isFar(false, math.huge))
		do -- a viewer walking away and back with small jitter: exactly two flips
			local far, flips = false, 0
			local path = {}
			for d = 60, 140, 1 do
				table.insert(path, d)
				table.insert(path, d - 3) -- jitter
			end
			for d = 140, 60, -1 do
				table.insert(path, d)
				table.insert(path, d + 3)
			end
			for _, d in path do
				local f = P.isFar(far, d)
				if f ~= far then
					flips += 1
				end
				far = f
			end
			check("walk out and back with jitter flips exactly twice", flips == 2, flips)
		end
		check("urgent at the landing (0) and at URGENT, not beyond", P.urgent(0) and P.urgent(P.URGENT) and not P.urgent(P.URGENT + 1))
		-- 3 ---------------------------------------------------------------------------------------------------------
		local box = Vector3.new(7.7, 18.62, 7.7)
		local body, cap, capY = P.block(box)
		check("body keeps the box height", math.abs(body.Y - box.Y) < 1e-4)
		check("body footprint shrinks by FOOTPRINT", math.abs(body.X - box.X * P.FOOTPRINT) < 1e-4 and math.abs(body.Z - box.Z * P.FOOTPRINT) < 1e-4)
		check("footprint share is between 0.5 and 1", P.FOOTPRINT > 0.5 and P.FOOTPRINT <= 1)
		check("cap sits exactly on top of the body", math.abs((capY - cap.Y / 2) - body.Y / 2) < 1e-4)
		check("cap overhangs on every side", cap.X > body.X and cap.Z > body.Z)
		check("cap thickness clamped", cap.Y >= P.CAP_MIN - 1e-4 and cap.Y <= P.CAP_MAX + 1e-4)
		local tb, tc = P.block(Vector3.new(0, 0, 0))
		check("zero box gives a valid small block", tb.X > 0 and tb.Y > 0 and tb.Z > 0 and tc.Y >= P.CAP_MIN - 1e-4)
		local tall = P.block(Vector3.new(8, 200, 8))
		local _, tallCap = P.block(Vector3.new(8, 200, 8))
		check("a tall box keeps its height, cap stays thin", tall.Y == 200 and math.abs(tallCap.Y - P.CAP_MAX) < 1e-4)
		local dark = Color3.fromRGB(43, 43, 53)
		local soft = P.blockColor(dark)
		check("softened colour moves toward the pale tone", soft.R > dark.R and soft.R < P.PALE.R)
		check("softened colour keeps 65 % of the base", math.abs(soft.R - (dark.R + (P.PALE.R - dark.R) * P.SOFTEN)) < 1e-6)
		check("pale stays pale", P.blockColor(P.PALE) == P.PALE)
		check("stage nodes are the three stage pieces (both stage-2 names)", P.STAGE_NODES.stage1_lights and P.STAGE_NODES.stage2_flowers
			and P.STAGE_NODES.stage2_extras and P.STAGE_NODES.stage3_resident and not P.STAGE_NODES.Base)
		check("skipped parts are the invisible Root and CollisionBox", P.SKIP_PARTS.Root and P.SKIP_PARTS.CollisionBox and not P.SKIP_PARTS.Mesh)
		-- 4 ---------------------------------------------------------------------------------------------------------
		local a = Vector3.new(0, 0, 0)
		check("moved: below the step is not a move", not P.moved(a, Vector3.new(P.MOVE_STEP * 0.9, 0, 0)))
		check("moved: at the step is a move", P.moved(a, Vector3.new(P.MOVE_STEP, 0, 0)))
		check("moved: nil to a position is a move", P.moved(nil, a) and P.moved(a, nil) and not P.moved(nil, nil))
		-- 5 ---------------------------------------------------------------------------------------------------------
		local B = P.FULL_BUDGET
		check("FP1 constants: a positive budget, stick and jump; the grace is not negative", B > 0 and P.STICK > 0 and P.STICK < P.URGENT
			and P.JUMP > P.MOVE_STEP * 4 and P.HOLD_GRACE >= 0)
		check("jumped: a walk step is no jump, JUMP studs is, nil to a position is", not P.jumped(a, Vector3.new(P.JUMP * 0.9, 0, 0))
			and P.jumped(a, Vector3.new(0, 0, P.JUMP)) and P.jumped(nil, a) and not P.jumped(nil, nil))
		local function plot(name: string, d: number, cost: number, wasFar: boolean?, own: boolean?, stand: boolean?)
			return { key = name, name = name, d = d, cost = cost, wasFar = wasFar == true, own = own, stand = stand }
		end
		-- state of a plan as one string "A=full(first) B=blocks(budget) ..." in name order
		local function show(list: { any }, budget: number?): (string, number)
			local far, why, used = P.plan(list, budget)
			local names = {}
			for _, e in list do
				table.insert(names, e.name)
			end
			table.sort(names)
			local out = {}
			for _, n in names do
				table.insert(out, n .. "=" .. (if far[n] then "blocks" else "full") .. "(" .. tostring(why[n]) .. ")")
			end
			return table.concat(out, " "), used
		end
		local st, used = show({ plot("A", 30, B * 0.6), plot("B", 10, B * 0.6), plot("C", 20, B * 0.6) })
		-- (all three count as drawn in full so far, so the stick bonus is the same for each: plain nearest first)
		check("nearest first: of three that cannot share the budget the nearest is drawn in full", st == "A=blocks(budget) B=full(first) C=blocks(budget)", st)
		check("the sum reported is the cost of the plots drawn in full", used == B * 0.6, used)
		st, used = show({ plot("A", 10, B * 3), plot("B", 20, 1) })
		check("the first candidate is always in full, whatever it costs", st == "A=full(first) B=blocks(budget)" and used == B * 3, st)
		st = show({ plot("A", 10, B * 0.6), plot("B", 20, B * 0.6), plot("C", 30, B * 0.3), plot("D", 40, B * 0.2), plot("E", 50, B * 0.1) })
		check("skip and continue: a later, cheaper candidate still fits", st == "A=full(first) B=blocks(budget) C=full(fits) D=blocks(budget) E=full(fits)", st)
		st = show({ plot("A", 10, B * 0.5), plot("B", 20, B * 0.5) })
		check("a sum exactly at the budget fits", st == "A=full(first) B=full(fits)", st)
		st = show({ plot("A", 10, B * 0.5), plot("B", 20, B * 0.5 + 1) })
		check("one triangle over the budget does not", st == "A=full(first) B=blocks(budget)", st)
		st = show({ plot("A", 10, B), plot("B", 20, 0), plot("C", 30, 0) })
		check("an empty plot fits while the sum is at the budget", st == "A=full(first) B=full(fits) C=full(fits)", st)
		st = show({ plot("A", 10, B + 1), plot("B", 20, 0), plot("C", 30, 1) })
		check("a first plot over the budget alone: nothing else is drawn in full (the running sum is over)", st == "A=full(first) B=blocks(budget) C=blocks(budget)", st)
		st = show({ plot("A", 10, B), plot("B", 20, -5), plot("C", 30, 0 / 0), plot("D", 40, nil :: any) })
		check("a missing, negative or NaN cost counts as 0", st == "A=full(first) B=full(fits) C=full(fits) D=full(fits)", st)
		st, used = show({ plot("A", 10, B * 0.5), plot("B", P.FAR + P.MARGIN + 1, B * 0.4), plot("C", 50, B * 0.5) })
		check("a plot beyond the distance is far and costs nothing", st == "A=full(first) B=blocks(far) C=full(fits)" and used == B, st)
		st = show({ plot("A", 10, 400), plot("B", 20, 400), plot("C", 30, 200) }, 700)
		check("the budget can be given (Studio)", st == "A=full(first) B=blocks(budget) C=full(fits)", st)
		st = show({ plot("A", 0 / 0, B * 0.6), plot("B", 20, B * 0.6) })
		check("a NaN distance is a candidate at distance 0", st == "A=full(first) B=blocks(budget)", st)
		-- the margin through the plan: a plot in full inside the margin stays a candidate; one that is blocks does not come back
		st = show({ plot("A", 10, 1), plot("B", P.FAR + P.MARGIN * 0.5, 1, false), plot("C", P.FAR + P.MARGIN * 0.5, 1, true) })
		check("inside the margin the plot keeps its state", st == "A=full(first) B=full(fits) C=blocks(far)", st)
		-- stickiness
		st = show({ plot("A", 30, B * 0.6, false), plot("B", 25, B * 0.6, true) })
		check("stick: a plot in full keeps its place against a slightly nearer challenger", st == "A=full(first) B=blocks(budget)", st)
		st = show({ plot("A", 30, B * 0.6, false), plot("B", 30 - P.STICK, B * 0.6, true) })
		check("stick: nearer by exactly STICK is not enough", st == "A=full(first) B=blocks(budget)", st)
		st = show({ plot("A", 30, B * 0.6, false), plot("B", 30 - P.STICK - 0.1, B * 0.6, true) })
		check("stick: a challenger nearer by more than STICK takes the place", st == "A=blocks(budget) B=full(first)", st)
		st = show({ plot("B", 30, B * 0.6, true), plot("A", 30, B * 0.6, true) })
		check("two equal challengers: decided by name (always the same one)", st == "A=full(first) B=blocks(budget)", st)
		st = show({ plot("A", 30, B * 0.6, true), plot("B", 30, B * 0.6, false) })
		check("two equally near plots: the one in full stays", st == "A=blocks(budget) B=full(first)", st)
		do -- a walk along the street past a junction: four full plots (two behind, two ahead), a jittery walker
			local names = { "P2", "P5", "P3", "P6" }
			local edge = { P2 = 60, P5 = 60, P3 = 132, P6 = 132 } -- the plots' street-side corners (x), 20 studs off the walk
			local wasFar = { P2 = false, P5 = false, P3 = false, P6 = false }
			local flips = 0
			local path = {}
			for x = 0, 192, 1 do
				table.insert(path, x)
				table.insert(path, x - 3) -- jitter back
				table.insert(path, x + 1)
			end
			local worstFull = 0
			for _, x in path do
				local list = {}
				for _, n in names do
					local dx = if n == "P2" or n == "P5" then math.max(x - edge[n], 0) else math.max(edge[n] - x, 0)
					table.insert(list, plot(n, math.sqrt(dx * dx + 20 * 20), B * 0.7, wasFar[n]))
				end
				local far = P.plan(list)
				local nFull = 0
				for _, n in names do
					if far[n] ~= wasFar[n] then
						flips += 1
					end
					wasFar[n] = far[n]
					nFull += if far[n] then 0 else 1
				end
				worstFull = math.max(worstFull, nFull)
			end
			-- start: every plot counts as drawn in full, so the first decision turns three to blocks (3 flips); then ONE swap
			check("junction walk with jitter: one plot in full at a time", worstFull == 1, worstFull)
			check("junction walk with jitter: exactly one swap (5 flips with the 3 of the first decision)", flips == 5, flips)
			check("junction walk ends on a plot ahead", (not wasFar.P3 or not wasFar.P6) and wasFar.P2 and wasFar.P5)
		end
		do -- standing at the junction, turning on the spot (distances change by a stud or two): nothing flips
			local wasFar = { A = true, B = true, C = true, D = true }
			local flips = -1 -- the first decision picks one
			local rng = Random.new(7)
			for _ = 1, 400 do
				local list = {}
				for _, n in { "A", "B", "C", "D" } do
					table.insert(list, plot(n, 36 + rng:NextNumber(-2, 2), B * 0.7, wasFar[n]))
				end
				local far = P.plan(list)
				for n, f in far do
					if f ~= wasFar[n] then
						flips += 1
					end
					wasFar[n] = f
				end
			end
			check("four equally near plots with small jitter: one is picked and kept", flips == 0, flips)
		end
		-- the own plot
		st = show({ plot("Own", 150, 10, false, true), plot("B", 20, 10) })
		check("the own plot beyond the distance is far", st == "B=full(first) Own=blocks(far)", st)
		st = show({ plot("Own", 90, B * 0.6, true, true), plot("B", 5, B * 0.6, false), plot("C", 40, B * 0.6, false) })
		check("the own plot within FAR is the first candidate, ahead of nearer plots", st == "B=blocks(budget) C=blocks(budget) Own=full(first)", st)
		st = show({ plot("Own", P.FAR + P.MARGIN * 0.5, B * 0.6, false, true), plot("B", 5, B * 0.6, false) })
		check("the own plot in full inside the margin is still first", st == "B=blocks(budget) Own=full(first)", st)
		st = show({ plot("Own", P.FAR + P.MARGIN * 0.5, B * 0.6, true, true), plot("B", 5, B * 0.6, false) })
		check("the own plot as blocks inside the margin stays far", st == "B=full(first) Own=blocks(far)", st)
		local keep = P.STAND_FIRST
		P.STAND_FIRST = true
		st = show({ plot("Own", 55, B * 0.6, false, true), plot("V", 0, B * 0.6, true, false, true) })
		check("the plot the character stands on comes before the own plot", st == "Own=blocks(budget) V=full(first)", st)
		st = show({ plot("Own", 0, B * 0.6, true, true, true), plot("V", 0, B * 0.6, false, false, false) })
		check("standing on the own plot: the own plot first (a camera over another plot does not stand)", st == "Own=full(first) V=blocks(budget)", st)
		st = show({ plot("Own", 35, B * 0.6, false, true), plot("V", 2, B * 0.6, true) })
		check("in the street beside a neighbour, not on it: the own plot first", st == "Own=full(first) V=blocks(budget)", st)
		P.STAND_FIRST = false
		st = show({ plot("Own", 55, B * 0.6, false, true), plot("V", 0, B * 0.6, true, false, true) })
		check("STAND_FIRST off: the own plot before the plot stood on", st == "Own=full(first) V=blocks(budget)", st)
		P.STAND_FIRST = keep
		-- everything fits: the result is the old distance rule's, plot by plot (own plot aside: no exemption any more)
		do
			local rng = Random.new(20261120)
			local same, cases, over = true, 0, 0
			for _ = 1, 600 do
				local list, total = {}, 0
				local n = rng:NextInteger(1, 6)
				for i = 1, n do
					local cost = rng:NextInteger(0, math.floor(B / n))
					total += cost
					table.insert(list, plot("P" .. i, rng:NextNumber(0, 220), cost, rng:NextInteger(0, 1) == 1, i == 1, rng:NextInteger(0, 5) == 0))
				end
				local far, why, u = P.plan(list)
				for _, e in list do
					cases += 1
					if far[e.key] ~= P.isFar(e.wasFar, e.d) or why[e.key] == "budget" then
						same = false
					end
				end
				over += if u <= total then 0 else 1
			end
			check("when every candidate fits, the plan equals the distance rule (600 random streets)", same and cases > 1500 and over == 0, cases)
			-- and with costs that do NOT fit: only candidates are ever turned to blocks, never a far plot to full
			local ok2, firstOk = true, true
			for _ = 1, 600 do
				local list = {}
				for i = 1, 6 do
					table.insert(list, plot("P" .. i, rng:NextNumber(0, 220), rng:NextInteger(0, B), rng:NextInteger(0, 1) == 1, i == 1, false))
				end
				local far, why, u = P.plan(list)
				local rest, first, nFirst, nCand = 0, 0, 0, 0
				for _, e in list do
					local byDistance = P.isFar(e.wasFar, e.d)
					if byDistance and not far[e.key] then
						ok2 = false
					end
					nCand += if byDistance then 0 else 1
					if why[e.key] == "first" then
						nFirst += 1
						first = e.cost
					elseif not far[e.key] then
						rest += e.cost
					end
				end
				if nFirst ~= (if nCand > 0 then 1 else 0) then
					firstOk = false
				end
				-- everything in full besides the first fits under the budget together with the first
				if rest > 0 and first + rest > B then
					ok2 = false
				end
				if u ~= first + rest then
					ok2 = false
				end
			end
			check("over budget: no far plot turns full, the full ones fit the budget (600 random streets)", ok2)
			check("exactly one first candidate whenever there is a candidate", firstOk)
		end
		-- 6. M15 PB FK1: the margin (plan 5.1 hysteresis) -------------------------------------------------------------
		check("FK1 margin: 20 studs (a plot that turned full stays full until 120)", P.MARGIN == 20
			and not P.isFar(false, P.FAR + 19.9) and P.isFar(false, P.FAR + 20.1) and not P.isFar(true, P.FAR))
		do -- to and fro between 95 and 118 studs with 3 studs of jitter: one flip (to near) and never back
			local far, flips = true, 0
			for i = 1, 400 do
				local d = 95 + (math.sin(i * 0.37) + 1) * 11.5 + (if i % 2 == 0 then 3 else -3)
				d = math.clamp(d, 95, 118)
				local f = P.isFar(far, d)
				if f ~= far then
					flips += 1
				end
				far = f
			end
			check("FK1 margin: walking to and fro between 95 and 118 studs flips once (to full) and stays", flips == 1 and not far, flips)
		end
		-- 7. M15 PB FK1: the order rule (plan 5.1 item 2) --------------------------------------------------------------
		local function fplot(name: string, d: number, cost: number, wasFar: boolean?, front: boolean?, own: boolean?, stand: boolean?)
			local e = plot(name, d, cost, wasFar, own, stand)
			e.front = front
			return e
		end
		check("FK1 order constants: KEEP_NEAR 70 inside FAR, FRONT_COS a cone under 90 degrees, FADE 0.35 s",
			P.KEEP_NEAR == 70 and P.KEEP_NEAR < P.FAR and P.FRONT_COS > 0 and P.FRONT_COS < 1 and P.FADE == 0.35 and P.FADE_DT > 0)
		st = show({ fplot("A", 60, B * 0.6, false, true), fplot("B", 20, B * 0.6, true) })
		check("FK1 kept: a plot in full, in front, at 60 keeps its place against a challenger at 20", st == "A=full(first) B=blocks(budget)", st)
		st = show({ fplot("A", P.KEEP_NEAR, B * 0.6, false, true), fplot("B", 1, B * 0.6, true) })
		check("FK1 kept: exactly at KEEP_NEAR still kept", st == "A=full(first) B=blocks(budget)", st)
		st = show({ fplot("A", 60, B * 0.6, false, false), fplot("B", 20, B * 0.6, true) })
		check("FK1 not in front: STICK as before (the nearer challenger takes the place)", st == "A=blocks(budget) B=full(first)", st)
		st = show({ fplot("A", 60, B * 0.6, false, nil), fplot("B", 20, B * 0.6, true) })
		check("FK1 front not known counts as not in front", st == "A=blocks(budget) B=full(first)", st)
		st = show({ fplot("A", P.KEEP_NEAR + 0.5, B * 0.6, false, true), fplot("B", P.KEEP_NEAR + 0.5 - P.STICK - 1, B * 0.6, true) })
		check("FK1 beyond KEEP_NEAR: STICK as before", st == "A=blocks(budget) B=full(first)", st)
		-- (M15 PB FX5 replaced this case: a nearer blocks plot in front now DOES take the place of a full plot that is
		-- not in front, see section 7b; what stays true is that only a plot in full is kept against a kept plot)
		st = show({ fplot("A", 30, B * 0.6, true, true), fplot("B", 60, B * 0.6, false, true) })
		check("FK1 only a plot drawn in full is kept (a nearer blocks plot in front does not displace a kept plot)",
			st == "A=blocks(budget) B=full(first)", st)
		st = show({ fplot("A", 60, B * 0.6, false, true), fplot("V", 0, B * 0.6, true, false, false, true) })
		check("FK1 the plot stood on still takes the place of a kept plot", st == "A=blocks(budget) V=full(first)", st)
		st = show({ fplot("A", 60, B * 0.6, false, true), fplot("Own", 30, B * 0.6, true, false, true) })
		check("FK1 the own plot still takes the place of a kept plot", st == "A=blocks(budget) Own=full(first)", st)
		st = show({ fplot("A", 60, B * 0.5, false, true), fplot("C", 40, B * 0.5, false, true), fplot("B", 10, B * 0.5, true) })
		check("FK1 two kept plots: both kept while they fit, the challenger waits", st == "A=full(fits) B=blocks(budget) C=full(first)", st)
		st = show({ fplot("A", 60, B * 0.6, false, true), fplot("C", 40, B * 0.6, false, true) })
		check("FK1 two kept plots that do not fit together: the nearer one", st == "A=blocks(budget) C=full(first)", st)
		do -- BI2's case 2 as a walk: plot A in full and in front recedes from 50 to 90, challenger B nears from 70 to 30
			local wasFar = { A = false, B = true }
			local swapAt = nil
			for i = 0, 40 do
				local dA, dB = 50 + i, 70 - i
				local far = P.plan({ fplot("A", dA, B * 0.6, wasFar.A, true), fplot("B", dB, B * 0.6, wasFar.B, false) })
				if far.A and not wasFar.A and swapAt == nil then
					swapAt = dA
				end
				wasFar.A, wasFar.B = far.A, far.B
			end
			check("FK1 walk-away: the kept plot is not displaced inside KEEP_NEAR, the swap waits until it is beyond",
				swapAt ~= nil and swapAt > P.KEEP_NEAR, swapAt)
		end
		-- 7b. M15 PB FX5: a blocks plot the player looks at (FarPlan.seen) meets a plot in full on equal terms ----------
		check("FX5 seen: blocks, in front, within KEEP_NEAR; not a full plot, not behind, not beyond, not NaN",
			P.seen(fplot("S", 60, 1, true, true)) and P.seen(fplot("S", P.KEEP_NEAR, 1, true, true))
				and not P.seen(fplot("S", 60, 1, false, true)) and not P.seen(fplot("S", 60, 1, true, false))
				and not P.seen(fplot("S", 60, 1, true, nil)) and not P.seen(fplot("S", P.KEEP_NEAR + 0.1, 1, true, true))
				and not P.seen(fplot("S", 0 / 0, 1, true, true)))
		-- clip 4b's numbers (HOOK, FX5 BEFORE walk at char x -115.2): Plot4 blocks in front at 62.9, Plot2 full behind at 68.4
		st = show({ fplot("Plot4", 62.9, 131636, true, true), fplot("Plot2", 68.4, 131636, false, false) }, 183000)
		check("FX5 clip 4b: the nearer plot in front (blocks, 62.9) takes the place of the farther full plot behind (68.4)",
			st == "Plot2=blocks(budget) Plot4=full(first)", st)
		st = show({ fplot("Plot4", 62.9, 131636, true, false), fplot("Plot2", 68.4, 131636, false, false) }, 183000)
		check("FX5 the same blocks plot NOT in front: STICK as before (Plot2 keeps its place)", st == "Plot2=full(first) Plot4=blocks(budget)", st)
		st = show({ fplot("A", 66, B * 0.6, true, true), fplot("C", 65, B * 0.6, false, false) })
		check("FX5 a blocks plot in front but farther than the full plot behind: no swap", st == "A=blocks(budget) C=full(first)", st)
		st = show({ fplot("A", 65, B * 0.6, true, true), fplot("C", 65, B * 0.6, false, false) })
		check("FX5 equal distance: the plot in full keeps its place", st == "A=blocks(budget) C=full(first)", st)
		st = show({ fplot("A", P.KEEP_NEAR + 1, B * 0.6, true, true), fplot("C", P.KEEP_NEAR + 1 - P.STICK + 1, B * 0.6, false, false) })
		check("FX5 beyond KEEP_NEAR the blocks plot in front gets no STICK (as before)", st == "A=blocks(budget) C=full(first)", st)
		st = show({ fplot("A", 40, B * 0.6, true, true), fplot("Own", 60, B * 0.6, false, false, true) })
		check("FX5 the own plot still comes before a seen blocks plot", st == "A=blocks(budget) Own=full(first)", st)
		-- clip 4b as a walk: x from -116 to -84 and back, decisions every 2 studs, a fixed camera that looks at Plot4
		-- (south-west) and never at Plot2 (north-east). Model of the measured distances (HOOK, FX5 walk): Plot2 (camera
		-- decides) = -45.4 - x, Plot4 (character decides) = sqrt((x + 150)^2 + 52^2): 62.1 at -116, 70.1 at -103, 83.4 at -85.
		local function d2(x: number): number
			return -45.4 - x
		end
		local function d4(x: number): number
			return math.sqrt((x + 150) ^ 2 + 52 ^ 2)
		end
		local function walk(xs: { number }, front2: boolean?): (number, { string }, boolean)
			local far2, far4 = true, false -- the clip's start: Plot4 full, Plot2 blocks
			local swaps, at, nearerSeenBlocks = 0, {}, false
			for _, x in xs do
				local a, b = d2(x), d4(x)
				local far = P.plan({ fplot("Plot2", a, 131636, far2, front2 == true and a <= P.KEEP_NEAR),
					fplot("Plot4", b, 131636, far4, b <= P.KEEP_NEAR) }, 183000)
				if far.Plot4 ~= far4 then
					swaps += 1
					table.insert(at, string.format("%s@%.0f", if far.Plot4 then "P2" else "P4", x))
				end
				far2, far4 = far.Plot2, far.Plot4
				-- the defect of clip 4b: the plot the camera looks at is blocks, nearer than the full one behind it by more
				-- than SEEN_MARGIN (second pass: within the margin it waits, on purpose)
				if far4 and not far2 and b < a - P.SEEN_MARGIN - 0.01 then
					nearerSeenBlocks = true
				end
			end
			return swaps, at, nearerSeenBlocks
		end
		local legs = {}
		for leg = 1, 4 do
			local from, to = if leg % 2 == 1 then -116 else -84, if leg % 2 == 1 then -84 else -116
			local s = if to > from then 2 else -2
			for x = from, to, s do
				table.insert(legs, x)
			end
		end
		local swaps, at, bad = walk(legs)
		check("FX5 clip 4b walk (4 legs): one swap per leg, and the plot in front is never left as blocks nearer than the full plot behind by more than SEEN_MARGIN",
			swaps == 4 and not bad, swaps .. " " .. table.concat(at, " "))
		local _, atList = walk(legs)
		-- (second pass, SEEN_MARGIN 4: the west point moved from about -112 to about -114 / -116 in this distance model)
		check("FX5 clip 4b walk: the swap east waits until Plot4 is beyond KEEP_NEAR (kept), the swap back west comes between x -116 and -112",
			atList[1] ~= nil and atList[2] ~= nil and tonumber(atList[1]:match("@(-?%d+)")) >= -104
				and tonumber(atList[2]:match("@(-?%d+)")) <= -112 and tonumber(atList[2]:match("@(-?%d+)")) >= -116,
			table.concat(atList, " "))
		do -- slow to and fro around each hand-over point: 2-stud steps with 3-stud jitter, 400 decisions; a swap needs a
			-- crossing of BOTH hand-over points (east at about -103, west at about -109), so jitter inside one never swaps
			local xs = {}
			for i = 1, 400 do
				table.insert(xs, -103 + math.sin(i * 0.41) * 2.5 + (if i % 2 == 0 then 0.5 else -0.5))
			end
			local s1 = walk(xs)
			xs = {}
			for i = 1, 400 do
				table.insert(xs, -109.5 + math.sin(i * 0.41) * 2.5 + (if i % 2 == 0 then 0.5 else -0.5))
			end
			local s2 = walk(xs)
			check("FX5 to and fro (+-3 studs) around one hand-over point: at most one swap, never back and forth", s1 <= 1 and s2 <= 1,
				s1 .. " " .. s2)
			-- a wide to and fro across both points: swaps == crossings, and every swap alternates direction
			xs = {}
			local crossings, side = 0, 0
			for i = 1, 600 do
				local x = -100 + math.sin(i * 0.05) * 14
				table.insert(xs, x)
			end
			local s3, at3 = walk(xs)
			local alt = true
			for i = 2, #at3 do
				if at3[i]:sub(1, 2) == at3[i - 1]:sub(1, 2) then
					alt = false
				end
			end
			check("FX5 wide to and fro (x -114..-86, 600 decisions): swaps alternate and stay at one per leg (<= 10)",
				alt and s3 >= 2 and s3 <= 10, s3 .. " " .. table.concat(at3, " "))
			-- turning on the spot between the two points: the camera sees Plot2 or Plot4 (never both). Only a swap toward
			-- the nearer plot happens, and the nearer plot stays: at most one swap per position. LIMIT (RB2 SF2): the
			-- distances here are fixed (a camera at the character, zoom about 0). With a real zoom the deciding distance
			-- moves with the camera; that case is 7c (orbit at zoom 25, held hand-over)
			local okTurn = true
			for x = -116, -84, 2 do
				local far2, far4 = true, false
				local n = 0
				for i = 1, 20 do
					local looks2 = i % 2 == 0
					local a, b = d2(x), d4(x)
					local far = P.plan({ fplot("Plot2", a, 131636, far2, looks2 and a <= P.KEEP_NEAR),
						fplot("Plot4", b, 131636, far4, (not looks2) and b <= P.KEEP_NEAR) }, 183000)
					if far.Plot4 ~= far4 then
						n += 1
					end
					far2, far4 = far.Plot2, far.Plot4
				end
				if n > 1 then
					okTurn = false
				end
			end
			check("FX5 turning back and forth 20 times on the spot, fixed distances (x -116..-84): at most one swap per position", okTurn)
		end
		-- 7c. M15 PB FX5 second pass (RB2 SF1 / SF2): a model of the runtime whose distances MOVE with the camera. The
		-- real map (HOOK, lane Studio): plot rects (World.plotDistance: owned land + porch) Plot1 (own) x -232..-152
		-- z -117..-27, Plot2 x -40..40 z -117..-27, Plot4 x -232..-152 z 27..117, Plot5 x -40..40 z 27..117; floors at
		-- (+-192 or 0, 0.5, +-69), 64 wide. Costs as clip 4b's staging (own 19,754; neighbours 131,636; SCALED budget
		-- 183,000: the own plot plus one). Like FarPlots.decide: d = min(camera, character), front within KEEP_NEAR
		-- (inFront on the floor centre and corners 16 out), stand = the character on it, a decision only after a 2-stud
		-- move of camera or character, 30 samples a second, held = a hand-over younger than HAND_HOLD (holdUntil).
		do
			local RECTS = {
				Plot1 = { -232, -152, -117, -27, Vector3.new(-192, 0.5, -69), 19754, true },
				Plot2 = { -40, 40, -117, -27, Vector3.new(0, 0.5, -69), 131636 },
				Plot4 = { -232, -152, 27, 117, Vector3.new(-192, 0.5, 69), 131636 },
				Plot5 = { -40, 40, 27, 117, Vector3.new(0, 0.5, 69), 131636 },
			}
			local NAMES = { "Plot1", "Plot2", "Plot4", "Plot5" }
			local function rdist(r, p: Vector3): number
				local dx = math.max(r[1] - p.X, p.X - r[2], 0)
				local dz = math.max(r[3] - p.Z, p.Z - r[4], 0)
				return math.sqrt(dx * dx + dz * dz)
			end
			local function pts(r)
				local c, h = r[5], 32 + 16
				return { c, c + Vector3.new(h, 0, h), c + Vector3.new(-h, 0, h), c + Vector3.new(h, 0, -h), c + Vector3.new(-h, 0, -h) }
			end
			-- sample(t) -> charPos, camPos, look. hold = use HAND_HOLD. Returns swaps (a neighbour turning full),
			-- fast (a plot's decision changing again within 1 s: a fade reversed mid-way), the start / end state of Plot4,
			-- the most triangles in full, and a list of the swaps
			local function sim(sample, T: number, hold: boolean, noCharSeen: boolean?)
				local st = {}
				for _, n in NAMES do
					st[n] = { far = n ~= "Plot1", why = "budget", at = -1e9, untilT = 0 }
				end
				local lastCam, lastChar
				local swaps, fast, maxSum, ev = 0, 0, 0, {}
				local t, first = 0, true
				while t <= T do
					local ch, cam, look = sample(t)
					if first or P.moved(cam, lastCam) or P.moved(ch, lastChar) then
						lastCam, lastChar = cam, ch
						local list = {}
						for _, n in NAMES do
							local r = RECTS[n]
							local d = P.distance(rdist(r, cam), rdist(r, ch))
							table.insert(list, { key = n, name = n, d = d, cost = r[6], wasFar = st[n].far, own = r[7] == true,
								stand = rdist(r, ch) <= 0, front = d <= P.KEEP_NEAR and P.inFront(cam, look, pts(r)),
								held = hold and not st[n].far and t < st[n].untilT, dChar = if noCharSeen then nil else rdist(r, ch) })
						end
						local far, why, sum = P.plan(list, 183000)
						maxSum = math.max(maxSum, sum)
						for _, n in NAMES do
							local s = st[n]
							local f = far[n] == true
							if f ~= s.far then
								if not first and n ~= "Plot1" then
									if not f then
										swaps += 1
										table.insert(ev, string.format("%s@%.1f(x%.0f)", n, t, ch.X))
									end
									if t - s.at < 1.0 then
										fast += 1
									end
								end
								s.untilT = (if hold then P.holdUntil(t, s.far, f, s.why, first) else nil) or 0
								s.far, s.at = f, t
							end
							s.why = why[n]
						end
						first = false
					end
					t += 1 / 30
				end
				return swaps, fast, maxSum, ev, st
			end
			local function camOf(ch: Vector3, look: Vector3, zoom: number): (Vector3, Vector3, Vector3)
				local u = look.Unit
				return ch, ch + Vector3.new(0, 1.5, 0) - u * zoom, u
			end
			local DIR4B = Vector3.new(-0.45, -0.25, 0.86) -- clip 4b's camera, zoom 12
			-- a triangle wave between a and b at v studs/s
			local function pace(a: number, b: number, v: number, t: number): number
				local span = b - a
				local s = (t * v) % (2 * span)
				return if s <= span then a + s else b - (s - span)
			end
			check("FX5 2nd: SEEN_MARGIN 4 (under 5.5, the most clip 4b allows) and HAND_HOLD 1.5 s",
				P.SEEN_MARGIN == 4 and P.SEEN_MARGIN < 5.5 and P.HAND_HOLD == 1.5)
			check("FX5 2nd holdUntil: only a calm budget hand-over to full is held",
				P.holdUntil(10, true, false, "budget", false) == 10 + P.HAND_HOLD and P.holdUntil(10, true, false, "far", false) == nil
					and P.holdUntil(10, true, false, "budget", true) == nil and P.holdUntil(10, false, true, "fits", false) == nil)
			local sc = fplot("S", 60, 1, true, true)
			sc.dChar = 72
			local sc2 = fplot("S", 75, 1, true, true)
			sc2.dChar = 65
			check("FX5 2nd seen measures KEEP_NEAR from the character when known (camera 60 / character 72: not seen)",
				not P.seen(sc) and P.seen(sc2) and P.seen(fplot("S", 60, 1, true, true)))
			st = show({ fplot("A", 40, B * 0.6, false, false), fplot("C", 10, B * 0.6, true, true) })
			local heldA = fplot("A", 40, B * 0.6, false, false)
			heldA.held = true
			local st2 = show({ heldA, fplot("C", 10, B * 0.6, true, true) })
			check("FX5 2nd a held hand-over keeps its place against a nearer seen challenger (which wins without the hold)",
				st == "A=blocks(budget) C=full(first)" and st2 == "A=full(first) C=blocks(budget)", st .. " / " .. st2)
			local heldF = fplot("A", 130, B * 0.6, false, false)
			heldF.held = true
			local heldO = fplot("A", 40, B * 0.6, false, false)
			heldO.held = true
			check("FX5 2nd a held plot still turns far beyond FAR + MARGIN, and the own plot still comes first",
				show({ heldF, fplot("C", 10, B * 0.6, true, true) }) == "A=blocks(far) C=full(first)"
					and show({ heldO, fplot("Own", 60, B * 0.6, true, false, true) }) == "A=blocks(budget) Own=full(first)")
			local heldB = fplot("A", 40, B * 0.6, true, false)
			heldB.held = true
			check("FX5 2nd held means nothing for a plot drawn as blocks", show({ heldB, fplot("C", 50, B * 0.6, false, false) })
				== "A=blocks(budget) C=full(first)")
			-- clip 4b: 10 legs -116 <-> -84 at 7 studs/s, z -24, clip 4b's camera
			local function walk4b(t)
				return camOf(Vector3.new(pace(-116, -84, 7, t), 3.4, -24), DIR4B, 12)
			end
			local s4, f4, sum4, ev4 = sim(walk4b, 10 * 32 / 7, true)
			check("FX5 2nd clip 4b, camera model: one swap per leg (10), Plot4 back on every westward leg, budget held",
				s4 == 10 and f4 == 0 and sum4 <= 183000, s4 .. " fast " .. f4 .. " " .. table.concat(ev4, " "))
			-- RB2 SF1: pacing over 8, 10 and 12 studs around x -107 (the worst centre) at 8 studs/s for 30 s
			local paceOk, paceInfo = true, {}
			for _, span in { 8, 9, 10, 12 } do
				local c = -107
				local sp = sim(function(t)
					return camOf(Vector3.new(pace(c - span / 2, c + span / 2, 8, t), 3.4, -24), DIR4B, 12)
				end, 30, true)
				table.insert(paceInfo, span .. ":" .. sp)
				if sp > 1 then
					paceOk = false
				end
			end
			check("FX5 2nd pacing 8 to 12 studs at x -107, 8 studs/s, 30 s, clip 4b's camera: at most one swap (FX5 first pass: 20 to 30)",
				paceOk, table.concat(paceInfo, " "))
			local spPlay = sim(function(t)
				return camOf(Vector3.new(pace(-111.5, -102.5, 8, t), 3.4, -24), DIR4B, 12)
			end, 30, true)
			check("FX5 2nd RB2's Play pacing (x -111.5 <-> -102.5): at most one swap", spPlay <= 1, spPlay)
			-- RB2 SF2: standing at (-112, -30), the camera orbits at zoom 25, pitch -15 deg, 12 s a turn, 48 s
			local function orbit(zoom: number)
				return function(t)
					local yaw, pitch = math.rad(30 * t), math.rad(-15)
					local look = Vector3.new(math.cos(pitch) * math.cos(yaw), math.sin(pitch), math.cos(pitch) * math.sin(yaw))
					return camOf(Vector3.new(-112, 3.4, -30), look, zoom)
				end
			end
			-- the first pass (seen from the camera distance, no hold) handed the budget back within 1 s at this pose
			local so, fo = sim(orbit(25), 48, false, true)
			check("FX5 2nd orbit at zoom 25, first-pass rule (camera-distance seen, no hold): reversed within 1 s (the case is real)",
				fo > 0, so .. " fast " .. fo)
			-- each half of the fix alone removes the reversals here; both together are the shipped rule
			local sHold, fHold = sim(orbit(25), 48, true, true)
			local sChar, fChar = sim(orbit(25), 48, false)
			local sh, fh, sumh = sim(orbit(25), 48, true)
			check("FX5 2nd orbit at zoom 25: no hand-over reversed within 1 s with the hold alone, the character-distance seen alone, or both; budget held",
				fHold == 0 and fChar == 0 and fh == 0 and sumh <= 183000,
				"hold " .. sHold .. "/" .. fHold .. " char " .. sChar .. "/" .. fChar .. " both " .. sh .. "/" .. fh)
			local s35, f35 = sim(orbit(35), 48, true)
			local s35n, f35n = sim(orbit(35), 48, false, true)
			check("FX5 2nd orbit at zoom 35: no reversal within 1 s, and no more swaps than the first pass", f35 == 0 and s35 <= s35n,
				s35 .. " fast " .. f35 .. " (first pass " .. s35n .. " fast " .. f35n .. ")")
			-- the orbit with the hold must not cost the plain distance rule anything: an orbit at zoom 12 still swaps 0
			local s12 = sim(orbit(12), 48, true)
			check("FX5 2nd orbit at zoom 12: no swap", s12 == 0, s12)
			-- a plain street walk past the three filled plots (x -250 <-> 250, z -24, 16 studs/s, follow camera, zoom
			-- 12): the hold changes nothing there
			local function street(t)
				local x = pace(-250, 250, 16, t)
				local dir = if (t * 16) % 1000 <= 500 then 1 else -1
				return camOf(Vector3.new(x, 3.4, -24), Vector3.new(dir, -0.25, 0), 12)
			end
			local sNo, fNo = sim(street, 125, false)
			local sYes, fYes = sim(street, 125, true)
			check("FX5 2nd street walk past three filled plots: the same swaps with and without the hold, none reversed",
				sNo == sYes and fYes == 0, sNo .. " / " .. sYes .. " fast " .. fNo .. " / " .. fYes)
		end
		do -- the budget still holds with the order rule: random streets with random "in front"
			local rng = Random.new(1522)
			local okB = true
			for _ = 1, 600 do
				local list = {}
				for i = 1, 6 do
					table.insert(list, fplot("P" .. i, rng:NextNumber(0, 130), rng:NextInteger(0, B), rng:NextInteger(0, 1) == 1,
						rng:NextInteger(0, 1) == 1, i == 1, rng:NextInteger(0, 7) == 0))
				end
				local far, why, u = P.plan(list)
				local first, rest = 0, 0
				for _, e in list do
					if P.isFar(e.wasFar, e.d) and not far[e.key] then
						okB = false
					end
					if why[e.key] == "first" then
						first = e.cost
					elseif not far[e.key] then
						rest += e.cost
					end
				end
				if (rest > 0 and first + rest > B) or u ~= first + rest then
					okB = false
				end
			end
			check("FK1 with the order rule the plots in full still fit the budget (600 random streets)", okB)
		end
		local o0 = Vector3.new(0, 10, 0)
		local fwd = Vector3.new(1, 0, 0)
		check("FK1 inFront: a point ahead is in front, one behind is not", P.inFront(o0, fwd, { Vector3.new(50, 0, 0) })
			and not P.inFront(o0, fwd, { Vector3.new(-50, 0, 5) }))
		check("FK1 inFront: 70 degrees to the side is not in front, 50 degrees is", not P.inFront(o0, fwd, { o0 + Vector3.new(math.cos(math.rad(70)), 0, math.sin(math.rad(70))) * 40 })
			and P.inFront(o0, fwd, { o0 + Vector3.new(math.cos(math.rad(50)), 0, math.sin(math.rad(50))) * 40 }))
		check("FK1 inFront: any one point is enough; no camera or no look is not in front", P.inFront(o0, fwd, { Vector3.new(-50, 0, 0), Vector3.new(60, 0, 3) })
			and not P.inFront(nil, fwd, { Vector3.new(50, 0, 0) }) and not P.inFront(o0, Vector3.zero, { Vector3.new(50, 0, 0) }))
		-- 8. M15 PB FK1: the fade's state machine ---------------------------------------------------------------------
		local f1 = P.fade(0, true, 0.1)
		check("FK1 fade: one frame of 0.1 s moves 0.1 / FADE toward the target", math.abs(f1 - 0.1 / P.FADE) < 1e-9 and math.abs(P.fade(1, false, 0.1) - (1 - 0.1 / P.FADE)) < 1e-9, f1)
		check("FK1 fade: clamped at 0 and 1", P.fade(0.99, true, 0.1) == 1 and P.fade(0.01, false, 0.1) == 0)
		check("FK1 fade: a hitch advances at most FADE_DT; negative or NaN dt does nothing", P.fade(0, true, 5) == P.fade(0, true, P.FADE_DT)
			and P.fade(0.5, true, -1) == 0.5 and P.fade(0.5, false, 0 / 0) == 0.5)
		do
			local o, n = 0, 0
			while o < 1 and n < 100 do
				o = P.fade(o, true, 1 / 60)
				n += 1
			end
			check("FK1 fade: at 60 fps the fade takes FADE seconds (21 frames, 22 with rounding)", n == 21 or n == 22, n)
		end
		check("FK1 fade stride: up to FADE_WRITES writes every block each frame; above it every k-th, under about FADE_WRITES",
			P.fadeStride(P.FADE_WRITES) == 1 and P.fadeStride(64) == 1 and P.fadeStride(640) == 3 and 640 / P.fadeStride(640) <= P.FADE_WRITES
				and P.fadeStride(0 / 0) == 1 and P.fadeStride(P.FADE_WRITES + 1) == 2)
		local ph = P.fadePhase
		check("FK1 phases to far: prep, fadeIn, hide, blocks", ph(true, 0, false, false, false) == "prep" and ph(true, 0.3, false, false, true) == "fadeIn"
			and ph(true, 1, false, false, true) == "hide" and ph(true, 1, true, false, true) == "hide" and ph(true, 1, true, true, true) == "blocks")
		check("FK1 phases to near: show, fadeOut, full", ph(false, 1, true, false, true) == "show" and ph(false, 1, false, false, true) == "fadeOut"
			and ph(false, 0.4, false, true, false) == "fadeOut" and ph(false, 0, false, false, false) == "full")
		check("FK1 a building arriving on a settled far plot only needs its block", ph(true, 1, true, true, false) == "prep")
		check("FK1 turned around mid-fade: the fade reverses from where it is (no hide while see-through)",
			ph(false, 0.5, false, false, true) == "fadeOut" and ph(true, 0.5, false, false, true) == "fadeIn")
		do -- simulate FarPlots' switch on a plot of N buildings: random decisions, arrivals, frame times and work speeds
			local rng = Random.new(20261122)
			local hiddenSeeThrough, jumps, unsettled, steps = 0, 0, 0, 0
			for _ = 1, 200 do
				local s = { far = rng:NextInteger(0, 1) == 1, o = 0, hidden = 0, n = rng:NextInteger(1, 40), hideDone = false, ready = true, hiding = false }
				if s.far then
					s.o, s.hidden, s.hideDone, s.hiding = 1, s.n, true, true
				end
				local function frame(flipChance: number)
					if rng:NextNumber() < flipChance then -- a decision flips (startSwitch)
						s.far = not s.far
						if s.far then
							s.hideDone, s.ready = false, false
						else
							s.hiding = false
						end
					end
					if rng:NextNumber() < 0.02 then -- a building arrives (hidden at once only while the plot hides)
						s.n += 1
						if s.far then
							s.ready = false
						end
						if s.hiding then
							s.hidden += 1
						end
					end
					local before = s.o
					local dt = rng:NextNumber(0.004, 0.25)
					local k = rng:NextInteger(1, 8)
					for _ = 1, 8 do
						local p = ph(s.far, s.o, s.hidden > 0, s.hideDone, s.ready)
						if p == "prep" then
							s.ready = true
						elseif p == "fadeIn" or p == "fadeOut" then
							s.o = P.fade(s.o, s.far, dt)
							break
						elseif p == "hide" then
							s.hiding = true
							s.hidden = math.min(s.n, s.hidden + k)
							if s.hidden == s.n then
								s.hideDone = true
							end
							break
						elseif p == "show" then
							s.hidden = math.max(0, s.hidden - k)
							if s.hidden > 0 then
								break
							end
						else
							break
						end
					end
					steps += 1
					if s.hidden > 0 and s.o < 1 then
						hiddenSeeThrough += 1
					end
					if math.abs(s.o - before) > P.FADE_DT / P.FADE + 1e-9 then
						jumps += 1
					end
				end
				for _ = 1, 120 do
					frame(0.08)
				end
				for _ = 1, 120 do -- then the decision stays: it must settle
					frame(0)
				end
				local p = ph(s.far, s.o, s.hidden > 0, s.hideDone, s.ready)
				if not ((s.far and p == "blocks" and s.o == 1 and s.hidden == s.n) or (not s.far and p == "full" and s.o == 0 and s.hidden == 0)) then
					unsettled += 1
				end
			end
			check("FK1 simulation: a building is never hidden while its block is see-through (48,000 frames)", hiddenSeeThrough == 0 and steps == 48000, hiddenSeeThrough)
			check("FK1 simulation: the blocks never jump (at most FADE_DT / FADE per frame)", jumps == 0, jumps)
			check("FK1 simulation: with the decision kept, every plot settles (blocks over all buildings, or full)", unsettled == 0, unsettled)
		end
		-- 9. M15 PB FK1 fix round 1 (RB1 B1, S1, S2, S3) --------------------------------------------------------------
		check("FK1r1 paintStride: the last frame of a fade (o 0 or 1) repaints every block; mid-fade the stride",
			P.paintStride(0, 640) == 1 and P.paintStride(1, 640) == 1 and P.paintStride(0.5, 640) == P.fadeStride(640) and P.paintStride(0.5, 64) == 1)
		check("FK1r1 showWaits: only a calm, non-priority turn to near waits, and only while a plot turning far still draws",
			P.showWaits(false, false, true) and not P.showWaits(true, false, true) and not P.showWaits(false, true, true)
				and not P.showWaits(false, false, false))
		check("FK1r1 owns: while the hide walk runs or anything kept is still to be given back",
			P.owns(true, false) and P.owns(false, true) and P.owns(true, true) and not P.owns(false, false))
		do -- drawState follows fadePhase on every input; a kept light alone makes a near plot "toFull" (S3)
			local okDS = true
			for _, far in { true, false } do
				for _, o in { 0, 0.4, 1 } do
					for _, kept in { true, false } do
						for _, hd in { true, false } do
							for _, rd in { true, false } do
								local ph2, ds = ph(far, o, kept, hd, rd), P.drawState(far, o, kept, hd, rd)
								local want = if ph2 == "blocks" or ph2 == "full" then ph2 elseif far then "toBlocks" else "toFull"
								if ds ~= want then
									okDS = false
								end
							end
						end
					end
				end
			end
			check("FK1r1 drawState follows fadePhase on all 48 inputs", okDS)
			check("FK1r1 a near plot whose only kept item is a light is not settled (toFull, owned)",
				P.drawState(false, 0, true, false, true) == "toFull" and P.owns(false, true))
		end
		do -- the runtime's step order on 3 to 5 plots: fades first, then near before far; spread work in quanta; the
			-- B1 wait. Every decision's full set fits the budget. Checked every frame: the cost of the plots that draw
			-- any building never exceeds the budget (with the wait), and never a hidden building behind a see-through block.
			local rng = Random.new(1122)
			local function run(useWait: boolean): (number, number, number)
				local over, bad, unsettled = 0, 0, 0
				for _ = 1, 150 do
					local plots = {}
					local np = rng:NextInteger(3, 5)
					for i = 1, np do
						local n = rng:NextInteger(5, 30)
						plots[i] = { far = true, o = 1, hidden = n, n = n, hideDone = true, ready = true, cost = rng:NextNumber(0.2, 0.7) * B }
					end
					local function decideRandom()
						local order = {}
						for i = 1, np do
							order[i] = i
						end
						for i = np, 2, -1 do
							local j = rng:NextInteger(1, i)
							order[i], order[j] = order[j], order[i]
						end
						local sum, full = 0, {}
						for _, i in order do
							if sum + plots[i].cost <= B and rng:NextNumber() < 0.7 then
								full[i] = true
								sum += plots[i].cost
							end
						end
						for i, s in plots do
							local far = not full[i]
							if far ~= s.far then
								s.far = far
								if far then
									s.hideDone, s.ready = false, false
								end
							end
						end
					end
					local function otherFar(me): boolean
						for _, s in plots do
							if s ~= me and s.far and not s.hideDone then
								return true
							end
						end
						return false
					end
					local function frame(flip: number)
						if rng:NextNumber() < flip then
							decideRandom()
						end
						local dt = rng:NextNumber(0.004, 0.12)
						local function phase(s)
							return ph(s.far, s.o, s.hidden > 0, s.hideDone, s.ready)
						end
						for _, s in plots do -- fades first
							local p = phase(s)
							if p == "fadeIn" or p == "fadeOut" then
								s.o = P.fade(s.o, s.far, dt)
								s.faded = true
							else
								s.faded = false
							end
						end
						local work = rng:NextInteger(2, 12) -- this frame's spread-work quantum
						for pass = 1, 2 do -- near first, then far
							for _, s in plots do
								if (pass == 1) == (not s.far) then
									for _ = 1, 8 do
										local p = phase(s)
										if p == "prep" then
											s.ready = true
										elseif p == "fadeIn" or p == "fadeOut" then
											if not s.faded then
												s.o = P.fade(s.o, s.far, dt)
												s.faded = true
											end
											if (s.far and s.o < 1) or (not s.far and s.o > 0) then
												break
											end
										elseif p == "hide" then
											local k = math.min(work, s.n - s.hidden)
											s.hidden += k
											work -= k
											if s.hidden == s.n then
												s.hideDone = true
											else
												break
											end
										elseif p == "show" then
											if useWait and P.showWaits(false, false, otherFar(s)) then
												break
											end
											local k = math.min(work, s.hidden)
											s.hidden -= k
											work -= k
											if s.hidden > 0 then
												break
											end
										else
											break
										end
									end
								end
							end
						end
						local drawn = 0
						for _, s in plots do
							if s.hidden < s.n then
								drawn += s.cost
							end
							if s.hidden > 0 and s.o < 1 then
								bad += 1
							end
						end
						if drawn > B + 1e-6 then
							over += 1
						end
					end
					for _ = 1, 150 do
						frame(0.06)
					end
					for _ = 1, 200 do
						frame(0)
					end
					for _, s in plots do
						local p = ph(s.far, s.o, s.hidden > 0, s.hideDone, s.ready)
						if p ~= "blocks" and p ~= "full" then
							unsettled += 1
						end
					end
				end
				return over, bad, unsettled
			end
			local overW, badW, unsW = run(true)
			check("FK1r1 B1: with the wait, the plots drawing any building never cost more than the budget (52,500 frames, 3-5 plots)", overW == 0, overW)
			check("FK1r1 B1: with the wait, still never hidden behind a see-through block, and every plot settles", badW == 0 and unsW == 0, tostring(badW) .. "/" .. tostring(unsW))
			local overN = run(false)
			check("FK1r1 B1: the same model without the wait does go over the budget (the check can fail)", overN > 0, overN)
		end
		-- Not pinned here (needs a client; Play recipes in docs/m15/FK1_far_plot_fade.md): advance's budget returns,
		-- urgent / snap, hideOne's call order, DescendantAdded hiding only while hiding, ensureBlock painting at o,
		-- isFarModel = ownsPlot (a thin wrapper), and the triangles actually drawn.
	end)
	check("spec ran without error", ok, err)
	return { passed = passed, failed = failed, lines = lines }
end
