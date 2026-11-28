--!nonstrict
-- M14 Part 4, worker M2: placed animation layer one, the pure rules (src/shared/MotionPlan.luau). Usage:
-- require(MotionSpec)(sharedModulesByName) -> { passed, failed, lines }; run by studio/RunTests.luau / HAC_RunSpec.
--   1. who: exactly the Legendary / Mythic / Celestial buildings on sale (Buildings, not retired), same rarity
--   2. richness: Legendary 1 resident motion, Mythic 2, Celestial 3 with larger amplitude; overrides as listed
--   3. same pose on two clients: phase / light / piece transform depend only on server time and replicated facts
--   4. gentle: smooth (no step between frames), periodic, small (resident top moves <= 0.15 studs, never below its feet),
--      day lights subtler than night, a lamp never below half
--   5. "Less motion": zero light change and the identity transform
--   6. caps: nearest first, range, both part caps; the constants
--   7. layer two (M14 wave 3, MC2): LAYER2 (22 ids, 29 parts, gentle limits, spin whole and >= 5 s a turn, tip speed,
--      Less motion, phase wrap), the new maths, layer one unchanged, planFor counts and order, the ease-in
--      (MC3: the tip at each motion's TRUE fastest moment at the art's real reach, ceiling 0.51; bob up to 0.30)
--   8. the night lamp pools (MotionPlan.LAMP = World.LAMP)
--   9. the eased pose (MC3 after RV3 F2): a spin eases in by angle, never a flick; continuous for an activation at any
--      phase (targets just under / over 180 degrees included); exactly the plain pose once the ease is 1
type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Plan, Buildings = Shared.MotionPlan, Shared.Buildings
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
	if Plan == nil or Buildings == nil then
		check("Shared.MotionPlan and Shared.Buildings are loaded", false, "src/shared/MotionPlan.luau not synced")
		return { passed = passed, failed = failed, lines = lines }
	end
	local ok, err = pcall(function()
		local HIGH = { Legendary = true, Mythic = true, Celestial = true }
		-- 1. who ---------------------------------------------------------------------------------------------------------
		local want, n, counts = {}, 0, { Legendary = 0, Mythic = 0, Celestial = 0 }
		for id, b in Buildings.byId do
			if HIGH[b.rarity] and not b.retired and not b.decor then
				want[id] = b.rarity
			end
		end
		for id, r in Plan.RARITY_OF do
			n += 1
			counts[r] += 1
			check("on sale with the same rarity: " .. id, want[id] == r, tostring(want[id]))
		end
		for id, r in want do
			check("covered: " .. id, Plan.RARITY_OF[id] == r)
		end
		check("45 buildings: 23 Legendary, 15 Mythic, 7 Celestial", n == 45 and counts.Legendary == 23
			and counts.Mythic == 15 and counts.Celestial == 7, string.format("%d %d %d %d", n, counts.Legendary, counts.Mythic, counts.Celestial))
		local retired = 0
		for id, b in Buildings.byId do
			if b.retired and Plan.planFor(id) ~= nil then
				retired += 1
			end
		end
		check("no retired building gets motion", retired == 0, retired)
		check("a Common / Rare gets no motion", Plan.planFor("sb_cape_cottage") == nil and Plan.planFor("cozy_cottage") == nil)
		-- 2. richness ----------------------------------------------------------------------------------------------------
		local function nMotions(p): number
			local c = 0
			for _ in (p.pieces[1] and p.pieces[1].motions or {}) do
				c += 1
			end
			return c
		end
		for id, r in Plan.RARITY_OF do
			local p = Plan.planFor(id)
			local isVoidL = string.sub(id, 1, 5) == "void_" and r == "Legendary"
			if isVoidL then
				check("Void Legendary " .. id .. ": lights only (the art has no stage pieces)", #p.pieces == 0)
			else
				local res = p.pieces[1]
				check(id .. ": the resident moves from stage 3 about its feet", res and res.node == "stage3_resident"
					and res.stage == 3 and typeof(res.pivot) == "Vector3")
				local wantN = if r == "Legendary" then 1 elseif r == "Mythic" then 2 else 3
				check(id .. ": " .. r .. " = " .. wantN .. " resident motion(s)", nMotions(p) == wantN, nMotions(p))
				-- feet centre + half the figure (0.3) + the largest motion (0.15) stays inside its own 8-stud cell (the
				-- art is 7.2, so a neighbour's art starts 0.4 further out)
				check(id .. ": the resident stays inside its own cell", math.abs(res.pivot.X) + 0.45 <= 4.0
					and math.abs(res.pivot.Z) + 0.45 <= 4.0)
			end
			for _, pc in p.pieces do
				check(id .. ": stage2_extras never moves", pc.node ~= "stage2_extras")
			end
		end
		check("Celestial sways further than Mythic", Plan.RARITY.Celestial.resident.sway > Plan.RARITY.Mythic.resident.sway
			and Plan.RARITY.Celestial.resident.bob > Plan.RARITY.Mythic.resident.bob)
		check("night depth grows with rarity", Plan.RARITY.Legendary.lightNight < Plan.RARITY.Mythic.lightNight
			and Plan.RARITY.Mythic.lightNight < Plan.RARITY.Celestial.lightNight)
		local sky = Plan.planFor("ct_skygarden_tower")
		check("override: Skygarden Tower (window resident) has no bob, a turn instead",
			sky.pieces[1].motions.bob == nil and sky.pieces[1].motions.turn ~= nil and sky.pieces[1].motions.sway ~= nil)
		local est = Plan.planFor("sb_lantern_estate")
		check("override: Lantern Hill Estate swings its porch lantern as the second piece",
			#est.pieces == 3 and est.pieces[3].motion == "Vane" -- (wave 3: its layer-two vane follows)
			and est.pieces[2].anim == "PorchLantern" and est.pieces[2].motions.swing ~= nil)
		check("Void buildings sweep their light pieces, others breathe together",
			Plan.planFor("void_orrery_tower").sweep == true and Plan.planFor("ad_crown_tower").sweep == false)
		-- 3. same pose on two clients ------------------------------------------------------------------------------------
		local S = 1797206400.25 -- a server time
		local seedA = Plan.seed("ad_crown_tower", "Plot3", 12.5, -4)
		local seedB = Plan.seed("ad_crown_tower", "Plot3", 12.5, -4)
		check("the seed comes from replicated facts only (same on two clients)", seedA == seedB and seedA >= 0 and seedA < 1)
		check("neighbours are not in lockstep", Plan.seed("ad_crown_tower", "Plot3", 12.5, -4) ~= Plan.seed("ad_crown_tower", "Plot3", 20.5, -4))
		local plan = Plan.planFor("ad_crown_tower")
		-- client 1 started 812.4 s ago, client 2 3.07 s ago: each server time = its os.clock + its own offset
		local c1clock, c2clock = 812.4, 3.07
		local off1, off2 = S - c1clock, S - c2clock
		local samePose, maxDiff = true, 0
		for i = 0, 40 do
			local dt = i * 0.137
			local t1, t2 = (c1clock + dt) + off1, (c2clock + dt) + off2
			local p1, p2 = Plan.phase(t1, plan.period, seedA), Plan.phase(t2, plan.period, seedB)
			local cf1 = Plan.pieceCFrame(CFrame.new(10, 0, 5), CFrame.identity, plan.pieces[1].pivot, Plan.pieceOffset(plan.pieces[1].motions, p1))
			local cf2 = Plan.pieceCFrame(CFrame.new(10, 0, 5), CFrame.identity, plan.pieces[1].pivot, Plan.pieceOffset(plan.pieces[1].motions, p2))
			local d = (cf1.Position - cf2.Position).Magnitude + (cf1.LookVector - cf2.LookVector).Magnitude
			maxDiff = math.max(maxDiff, d, math.abs(Plan.lightAmount(plan, p1, 1) - Plan.lightAmount(plan, p2, 1)))
			if d > 1e-4 then -- double rounding of a 1.8e9 s clock is about 1e-6
				samePose = false
			end
		end
		check("two clients with different clocks at the same server time: the same pose and light within 1e-4 (41 moments)", samePose, maxDiff)
		check("a different server time gives a different pose", Plan.phase(S, plan.period, seedA) ~= Plan.phase(S + 1, plan.period, seedA))
		-- 4. gentle ------------------------------------------------------------------------------------------------------
		for r, R in Plan.RARITY do
			local p = { lightDay = R.lightDay, lightNight = R.lightNight, lampDip = R.lampDip }
			local maxStep, maxTop, minLift, dayMax, nightMax, lampMin = 0, 0, math.huge, 0, 0, math.huge
			local prev: number? = nil
			local top = Vector3.new(0, 1.153, 0) -- the resident's head above its feet
			for i = 0, 600 do
				local ph = i / 600
				local k = Plan.lightAmount(p, ph, 1)
				dayMax = math.max(dayMax, Plan.lightAmount(p, ph, 0))
				nightMax = math.max(nightMax, k)
				lampMin = math.min(lampMin, Plan.lampBrightness(p, 1, k, 1))
				if prev then
					maxStep = math.max(maxStep, math.abs(k - prev))
				end
				prev = k
				local off = Plan.pieceOffset(R.resident, ph)
				maxTop = math.max(maxTop, ((off * CFrame.new(top)).Position - top).Magnitude)
				minLift = math.min(minLift, off.Position.Y)
			end
			-- 600 samples per cycle ~ one 60 fps frame each at a 10 s period: a frame changes the light by under 1 %
			check(r .. ": the breath is smooth (step per sample < 0.01)", maxStep < 0.01, maxStep)
			check(r .. ": by day subtle (<= 0.12), at night <= 0.30", dayMax <= 0.12 + 1e-9 and nightMax <= 0.30 + 1e-9 and dayMax < nightMax,
				string.format("%.3f / %.3f", dayMax, nightMax))
			check(r .. ": the resident's head moves at most 0.15 studs", maxTop <= 0.15, maxTop)
			check(r .. ": the resident never sinks below its feet", minLift >= -1e-9, minLift)
			check(r .. ": the night lamp never dims below half", lampMin >= 0.5, lampMin)
			check(r .. ": the period is slow (>= 4 s)", R.period >= 4)
		end
		check("one cycle later the same phase", math.abs(Plan.phase(S + plan.period, plan.period, seedA) - Plan.phase(S, plan.period, seedA)) < 1e-6)
		check("light is at rest (0) at phase 0", Plan.lightAmount(plan, 0, 1) == 0 and Plan.lightTransparency(0.2, 0) == 0.2)
		local swing = Plan.pieceOffset({ swing = 4 }, 0.25)
		check("the porch lantern swings 4 degrees about its hook", math.abs(select(3, swing:ToEulerAnglesXYZ()) - math.rad(4)) < 1e-6)
		-- 5. Less motion -------------------------------------------------------------------------------------------------
		local still = true
		for i = 0, 20 do
			if Plan.lightAmount(plan, i / 20, 1, true) ~= 0 or Plan.pieceOffset(plan.pieces[1].motions, i / 20, true) ~= CFrame.identity then
				still = false
			end
		end
		check("Less motion: no breathing and the rest transform at every phase", still)
		-- 6. caps --------------------------------------------------------------------------------------------------------
		check("constants: range 150, 64 moving parts, decisions every 0.5 s, posed every 2nd frame", Plan.RANGE == 150
			and Plan.MAX_MOVING_PARTS == 64 and Plan.REFRESH == 0.5 and Plan.UPDATE_EVERY == 2)
		-- the driver's shortcut root x (rest x pivot) x offset x (-pivot) equals Plan.pieceCFrame
		local rcf, rest, pv = CFrame.new(3, 1, -7) * CFrame.Angles(0, 1.1, 0), CFrame.new(0, -0.1, 0), Vector3.new(1.027, 0.2, -2.45)
		local o = Plan.pieceOffset(Plan.RARITY.Celestial.resident, 0.3)
		local a, b = Plan.pieceCFrame(rcf, rest, pv, o), rcf * (rest * CFrame.new(pv)) * o * CFrame.new(-pv)
		check("the driver's precomputed transform equals pieceCFrame", (a.Position - b.Position).Magnitude < 1e-5
			and (a.LookVector - b.LookVector).Magnitude < 1e-5)
		local cands = {
			{ d = 90, moving = 1, lights = 1, tag = "c" }, { d = 10, moving = 1, lights = 1, tag = "a" },
			{ d = 155, moving = 1, lights = 1, tag = "out" }, { d = 155, moving = 1, lights = 1, range = 160, tag = "kept" },
			{ d = 40, moving = 2, lights = 5, tag = "b" },
		}
		local got = {}
		for _, i in Plan.admit(cands, 150, 3, 100) do
			table.insert(got, cands[i].tag)
		end
		check("admit: nearest first, the moving cap skips what does not fit", table.concat(got, ",") == "a,b", table.concat(got, ","))
		got = {}
		for _, i in Plan.admit(cands, 150, 100, 100) do
			table.insert(got, cands[i].tag)
		end
		check("admit: beyond range out, a running building keeps its hysteresis", table.concat(got, ",") == "a,b,c,kept", table.concat(got, ","))
		got = {}
		for _, i in Plan.admit(cands, 150, 100, 2) do
			table.insert(got, cands[i].tag)
		end
		check("admit: the light cap", table.concat(got, ",") == "a,c", table.concat(got, ","))
		check("admit: nothing in range -> nothing", #Plan.admit({ { d = 400, moving = 1, lights = 1 } }, 150, 64, 160) == 0)
		-- 7. layer two (M14 wave 3, MC2; D5 3.4) -------------------------------------------------------------------------
		local function same(a: CFrame, b: CFrame, eps: number?): boolean
			local e = eps or 1e-6
			return (a.Position - b.Position).Magnitude < e and (a.RightVector - b.RightVector).Magnitude < e
				and (a.UpVector - b.UpVector).Magnitude < e and (a.LookVector - b.LookVector).Magnitude < e
		end
		local L2 = Plan.LAYER2
		check("LAYER2 is a table", type(L2) == "table")
		local nIds, nParts, perR = 0, 0, { Mythic = 0, Celestial = 0 }
		local LIMIT = { flutter = 25, turn = 35, swing = 6, slide = 0.8, bob = 0.30 } -- bob 0.30: contract 5e ruling 11
		local KNOWN = { spin = true, flutter = true, slide = true, swing = true, turn = true, bob = true }
		for id, list in L2 do
			nIds += 1
			local r = Plan.RARITY_OF[id]
			local wantN = if r == "Mythic" then 1 elseif r == "Celestial" then 2 else -1
			check("layer two " .. id .. ": a Mythic (1 piece) or Celestial (2 pieces) on sale", #list == wantN, tostring(r) .. " " .. #list)
			if r == "Mythic" or r == "Celestial" then
				perR[r] += 1
			end
			local names = {}
			for i, pc in list do
				nParts += 1
				local tag = id .. "/" .. tostring(pc.part)
				check(tag .. ": a plain part name (not Mesh, not roof*, no stage<n>), unique on the building", type(pc.part) == "string"
					and pc.part ~= "Mesh" and string.lower(string.sub(pc.part, 1, 4)) ~= "roof" and not string.find(pc.part, "stage%d")
					and not names[pc.part])
				names[pc.part] = true
				check(tag .. ": period, radius and phase shift", type(pc.period) == "number" and pc.period > 0
					and type(pc.radius) == "number" and pc.radius > 0 and (pc.phase == nil or (pc.phase >= 0 and pc.phase < 1)))
				check(tag .. ": the second piece of a Celestial is 0.37 out of step", (i == 1 and (pc.phase or 0) == 0)
					or (i == 2 and pc.phase == 0.37))
				check(tag .. ": axis is nil or a unit vector", pc.axis == nil
					or (typeof(pc.axis) == "Vector3" and math.abs(pc.axis.Magnitude - 1) < 1e-6))
				local okM = true
				for k, v in pc.motions do
					if not KNOWN[k] or (LIMIT[k] and v > LIMIT[k] + 1e-9) or v <= 0 then
						okM = false
					end
				end
				check(tag .. ": gentle (flutter <= 25, turn <= 35, swing <= 6 deg, slide <= 0.8, bob <= 0.30)", okM)
				if pc.motions.spin then
					check(tag .. ": spin k is a whole number, one turn takes >= 5 s", pc.motions.spin == math.floor(pc.motions.spin)
						and pc.period / math.abs(pc.motions.spin) >= 5, pc.motions.spin)
				end
				-- every type at rest under Less motion; the same pose across the phase wrap; the tip speed
				local still = true
				local wrap = same(Plan.pieceOffset(pc.motions, 1 - 1e-7, false, pc.axis), Plan.pieceOffset(pc.motions, 0, false, pc.axis), 1e-4)
				local maxV, prev = 0, nil
				local pts = { Vector3.new(pc.radius, 0, 0), Vector3.new(0, pc.radius, 0), Vector3.new(0, 0, pc.radius),
					Vector3.new(0, -pc.radius, 0) }
				local N = 2000
				for s = 0, N do
					local ph = s / N
					if Plan.pieceOffset(pc.motions, ph, true, pc.axis) ~= CFrame.identity then
						still = false
					end
					local o = Plan.pieceOffset(pc.motions, ph, false, pc.axis)
					if prev then
						for _, q in pts do
							maxV = math.max(maxV, ((o * q) - (prev * q)).Magnitude / (pc.period / N))
						end
					end
					prev = o
				end
				check(tag .. ": Less motion = the rest pose at every phase", still)
				check(tag .. ": continuous across the phase wrap", wrap)
				-- contract 5e rulings 7 and 16 (MC3): "about 0.45" art units / s at scale 1, ONE ceiling 0.51, at the motion's
				-- TRUE fastest moment (MotionPlan.fastestTip: the exact derivatives) with radius = the art's real reach
				-- (tools/m14_layer2_reach.py --check holds radius >= reach)
				local tipV = Plan.fastestTip(pc.motions, pc.period, pc.radius, pc.axis)
				check(tag .. ": the tip at its fastest moment is under about 0.45 units/s (ceiling 0.51)", tipV <= 0.51,
					string.format("%.3f", tipV))
				check(tag .. ": the computed fastest moment is never below the sampled motion (2000 steps)", tipV >= maxV - 1e-3,
					string.format("computed %.4f sampled %.4f", tipV, maxV))
			end
		end
		check("layer two: 22 buildings (15 Mythic, 7 Celestial), 29 moving parts", nIds == 22 and nParts == 29
			and perR.Mythic == 15 and perR.Celestial == 7, string.format("%d ids %d parts %d M %d C", nIds, nParts, perR.Mythic, perR.Celestial))
		-- planFor: layer one's pieces first, then layer two's, from 0 stars, with their own fields
		local cntOk, detail = true, ""
		for id, r in Plan.RARITY_OF do
			local p = Plan.planFor(id)
			local below, at3 = 0, 0
			for _, pc in p.pieces do
				if pc.stage <= 0 then
					below += 1
				end
				at3 += 1
			end
			local wantBelow = if r == "Legendary" then 0 elseif r == "Mythic" then (if id == "sb_lantern_estate" then 2 else 1) else 2
			local voidL = string.sub(id, 1, 5) == "void_" and r == "Legendary"
			local wantAt3 = wantBelow + (if voidL then 0 else 1)
			if below ~= wantBelow or at3 ~= wantAt3 then
				cntOk = false
				detail ..= string.format("%s %d/%d ", id, below, at3)
			end
			local seenMotion = false
			for _, pc in p.pieces do
				if pc.motion then
					seenMotion = true
					if not (pc.stage == 0 and pc.period and pc.motions) then
						cntOk = false
						detail ..= id .. " fields "
					end
				elseif seenMotion then
					cntOk = false
					detail ..= id .. " order "
				end
			end
		end
		check("planFor moving parts below 3 stars / at 3: Legendary 0 / 1, Mythic 1 / 2 (estate 2 / 3: its porch lantern), Celestial 2 / 3; layer two last",
			cntOk, detail)
		local ct = Plan.planFor("ad_crown_tower")
		check("Crown Tower: resident, then StarRing (spin) and Searchlight (turn, +0.37)", #ct.pieces == 3
			and ct.pieces[2].motion == "StarRing" and ct.pieces[2].motions.spin == 1 and ct.pieces[3].motion == "Searchlight"
			and ct.pieces[3].phase == 0.37)
		-- layer one unchanged: nil axis and the old vocabulary give exactly the old maths
		local oldSame = true
		for i = 0, 50 do
			local ph = i / 50
			local w = 2 * math.pi * ph
			local want = CFrame.new(0, 0.05 * (0.5 - 0.5 * math.cos(2 * w)), 0) * CFrame.Angles(math.rad(3) * 0.4 * math.sin(w + math.pi / 2),
				math.rad(10) * math.sin(w + math.pi / 3), math.rad(3) * math.sin(w) + math.rad(4) * math.sin(w))
			if Plan.pieceOffset({ sway = 3, bob = 0.05, turn = 10, swing = 4 }, ph) ~= want
				or Plan.pieceOffset({ sway = 3, bob = 0.05, turn = 10, swing = 4 }, ph, false, nil) ~= want then
				oldSame = false
			end
		end
		check("layer one's results are unchanged (no axis: exactly the old maths)", oldSame)
		-- the new types' maths (D5 3.1)
		check("spin: a quarter phase = a quarter turn about Y", same(Plan.pieceOffset({ spin = 1 }, 0.25), CFrame.fromAxisAngle(Vector3.yAxis, math.pi / 2)))
		check("flutter: A (sin w + 0.3 sin(3w + 1.1)) / 1.3 about Y", same(Plan.pieceOffset({ flutter = 18 }, 0.25),
			CFrame.fromAxisAngle(Vector3.yAxis, math.rad(18) * (1 + 0.3 * math.sin(1.5 * math.pi + 1.1)) / 1.3)))
		local maxFl = 0
		for i = 0, 1000 do
			local _, y = Plan.pieceOffset({ flutter = 25 }, i / 1000):ToOrientation()
			maxFl = math.max(maxFl, math.abs(math.deg(y)))
		end
		check("flutter never flips (|angle| <= A)", maxFl <= 25 + 1e-6, maxFl)
		check("slide: half a cycle = D along X, rest at 0", (Plan.pieceOffset({ slide = 0.6 }, 0.5).Position - Vector3.new(0.6, 0, 0)).Magnitude < 1e-9
			and Plan.pieceOffset({ slide = 0.6 }, 0).Position.Magnitude < 1e-9)
		check("slide + bob: both translations", (Plan.pieceOffset({ slide = 0.6, bob = 0.05 }, 0.25).Position
			- Vector3.new(0.3, 0.05, 0)).Magnitude < 1e-9)
		check("swing with an axis: about that axis (the bell, X)", same(Plan.pieceOffset({ swing = 6 }, 0.25, false, Vector3.xAxis),
			CFrame.fromAxisAngle(Vector3.xAxis, math.rad(6))))
		check("spin with an axis: about that axis", same(Plan.pieceOffset({ spin = 1 }, 0.5, false, Vector3.zAxis), CFrame.fromAxisAngle(Vector3.zAxis, math.pi)))
		-- two clients agree on a layer-two piece (each piece's own period and shift on the building's seed)
		local pc2 = ct.pieces[3]
		local agree = true
		for i = 0, 40 do
			local dt = i * 0.137
			local p1 = Plan.phase((c1clock + dt) + off1, pc2.period, (seedA + pc2.phase) % 1)
			local p2 = Plan.phase((c2clock + dt) + off2, pc2.period, (seedB + pc2.phase) % 1)
			if not same(Plan.pieceOffset(pc2.motions, p1, false, pc2.axis), Plan.pieceOffset(pc2.motions, p2, false, pc2.axis), 1e-4) then
				agree = false
			end
		end
		check("two clients agree on a layer-two piece (41 moments)", agree)
		-- the ease-in
		check("ease-in: 0.6 s, 0 at the start, 1 from 0.6 s, smooth and rising", Plan.EASE_IN == 0.6 and Plan.easeIn(0) == 0
			and Plan.easeIn(0.6) == 1 and Plan.easeIn(5) == 1 and Plan.easeIn(-1) == 0 and math.abs(Plan.easeIn(0.3) - 0.5) < 1e-9
			and Plan.easeIn(0.1) < Plan.easeIn(0.2))
		-- the true fastest moment of each motion type (exact derivative, not a guessed factor)
		local unit = 2 * math.pi / 10 -- period 10 s, radius 1
		local fl = Plan.fastestTip({ flutter = 25 }, 10, 1) / (math.rad(25) * unit)
		check("fastest moment: flutter about 1.42 A w (computed)", fl > 1.41 and fl < 1.43, string.format("%.4f", fl))
		-- (Vector3 is single precision: 1e-5)
		local fm = { Plan.fastestTip({ spin = 2 }, 10, 1) - 2 * unit, Plan.fastestTip({ swing = 6 }, 10, 1) - math.rad(6) * unit,
			Plan.fastestTip({ turn = 30 }, 10, 1) - math.rad(30) * unit, Plan.fastestTip({ slide = 0.6 }, 10, 1) - 0.3 * unit,
			Plan.fastestTip({ bob = 0.3 }, 10, 1) - 0.3 * unit }
		local fmOk = true
		for _, d in fm do
			fmOk = fmOk and math.abs(d) < 1e-5
		end
		check("fastest moment: spin 2 pi k / T, swing A w, turn A w, slide D w / 2, bob B w", fmOk,
			string.format("%.2e %.2e %.2e %.2e %.2e", fm[1], fm[2], fm[3], fm[4], fm[5]))
		-- 9. the eased pose (MC3 after RV3 F2) ----------------------------------------------------------------------------
		-- Every LAYER2 piece plus pieces that mix a spin with another motion, activated at 64 phases and at the phases whose
		-- spin target is just under / over 180 degrees at the start or half-way through the ease; posed at the real cadence
		-- (every UPDATE_EVERY-th frame at 60 fps) through the ease and a little past it. The largest step of a tip point
		-- between two consecutive poses must stay within what the piece's own motion allows: its fastest plain tip speed
		-- plus the ease's own catch-up (the fastest oscillation ease rate 1.5 / EASE_IN times the oscillation's largest
		-- displacement from rest, and the fastest spin ease rate 1.5 / EASE_IN_SPIN times half a turn), x 1.05. The spin's
		-- catch-up runs over EASE_IN_SPIN (2.0 s, director's ruling in MC3 phase 2), the oscillations over EASE_IN (0.6 s).
		local dt = Plan.UPDATE_EVERY / 60
		local eRate, eRateSpin = 1.5 / Plan.EASE_IN, 1.5 / Plan.EASE_IN_SPIN
		check("ease-in: a spin catches up over EASE_IN_SPIN = 2.0 s, smooth and rising; oscillations keep 0.6 s",
			Plan.EASE_IN_SPIN == 2.0 and Plan.easeInSpin(0) == 0 and Plan.easeInSpin(2.0) == 1 and Plan.easeInSpin(9) == 1
			and math.abs(Plan.easeInSpin(1.0) - 0.5) < 1e-9 and Plan.easeInSpin(0.5) < Plan.easeInSpin(0.6) and Plan.EASE_IN == 0.6)
		local cases = {}
		for id, list in L2 do
			for _, pc in list do
				table.insert(cases, { tag = id .. "/" .. pc.part, motions = pc.motions, period = pc.period, radius = pc.radius, axis = pc.axis })
			end
		end
		table.insert(cases, { tag = "mix spin 1 + flutter 25", motions = { spin = 1, flutter = 25 }, period = 8, radius = 1 })
		table.insert(cases, { tag = "mix spin 2 + swing 6 about X", motions = { spin = 2, swing = 6 }, period = 10, radius = 1, axis = Vector3.xAxis })
		table.insert(cases, { tag = "mix spin 1 + slide 0.6 + bob 0.3", motions = { spin = 1, slide = 0.6, bob = 0.3 }, period = 12, radius = 1 })
		table.insert(cases, { tag = "mix spin 1 + turn 30 + swing 5", motions = { spin = 1, turn = 30, swing = 5 }, period = 6, radius = 1 })
		local function tipPts(r: number): { Vector3 }
			return { Vector3.new(r, 0, 0), Vector3.new(0, r, 0), Vector3.new(0, 0, r), Vector3.new(-r, 0, 0), Vector3.new(0, 0, -r) }
		end
		local allEnd, allStart, allSmooth, oldCaught = true, true, true, false
		local worstRatio, worstTag = 0, ""
		for _, c in cases do
			local pts = tipPts(c.radius)
			local osc = {}
			for k, v in c.motions do
				if k ~= "spin" then
					osc[k] = v
				end
			end
			local disp = 0 -- the oscillation's largest tip displacement from rest
			if next(osc) then
				for s = 0, 400 do
					local o = Plan.pieceOffset(osc, s / 400, false, c.axis)
					for _, q in pts do
						disp = math.max(disp, ((o * q) - q).Magnitude)
					end
				end
			end
			local spinR = if c.motions.spin then math.pi * c.radius else 0
			local allow = (Plan.fastestTip(c.motions, c.period, c.radius, c.axis) + (eRateSpin * spinR + eRate * disp * 1.1)) * dt * 1.05 + 1e-6
			local starts = {}
			for i = 0, 63 do
				table.insert(starts, i / 64)
			end
			if c.motions.spin then
				local k = c.motions.spin
				for _, target in { math.pi - 0.01, math.pi + 0.01 } do
					table.insert(starts, (target / (2 * math.pi * k)) % 1) -- the angle at the start just under / over 180
					-- the angle half-way through either ease (0.3 s or 1.0 s later) just under / over 180
					table.insert(starts, (target / (2 * math.pi * k) - 0.5 * Plan.EASE_IN / c.period) % 1)
					table.insert(starts, (target / (2 * math.pi * k) - 0.5 * Plan.EASE_IN_SPIN / c.period) % 1)
				end
			end
			local stepMax = 0
			for _, p0 in starts do
				local prev, prevOld = nil, nil
				for f = 0, math.ceil((math.max(Plan.EASE_IN, Plan.EASE_IN_SPIN) + 0.2) / dt) do
					local tt = f * dt
					local ph = (p0 + tt / c.period) % 1
					local e, es = Plan.easeIn(tt), Plan.easeInSpin(tt)
					local o = Plan.easedOffset(c.motions, ph, e, c.axis, p0, es)
					if f == 0 and not same(o, CFrame.identity, 1e-6) then
						allStart = false
					end
					if e >= 1 and es >= 1 and o ~= Plan.pieceOffset(c.motions, ph, nil, c.axis) then
						allEnd = false
					end
					-- the old way (MC2: Lerp of the whole pose), kept here only to show the check would catch it
					local old = if e < 1 then CFrame.identity:Lerp(Plan.pieceOffset(c.motions, ph, nil, c.axis), e)
						else Plan.pieceOffset(c.motions, ph, nil, c.axis)
					if prev then
						for _, q in pts do
							stepMax = math.max(stepMax, ((o * q) - (prev * q)).Magnitude)
							if ((old * q) - (prevOld * q)).Magnitude > allow then
								oldCaught = true
							end
						end
					end
					prev, prevOld = o, old
				end
			end
			if stepMax > allow then
				allSmooth = false
			end
			if stepMax / allow > worstRatio then
				worstRatio, worstTag = stepMax / allow, c.tag
			end
			check("eased pose " .. c.tag .. ": no step between poses beyond its own motion (any start phase, 180 degrees included)",
				stepMax <= allow, string.format("step %.4f allowed %.4f", stepMax, allow))
		end
		check("eased pose: the rest pose at the start (ease 0), every case and start phase", allStart)
		check("eased pose: exactly the plain pose once the ease is 1, every case and start phase", allEnd)
		check("eased pose: no case steps beyond its own motion", allSmooth, string.format("worst %.2f of allowed (%s)", worstRatio, worstTag))
		check("eased pose: the same check catches the old Lerp flick on a spin whose target passes 180 degrees", oldCaught)
		-- just under the end of the ease the pose is already the plain one (no step when the ease reaches 1)
		local endOk = true
		for _, c in cases do
			for i = 0, 15 do
				local ph = i / 16
				if not same(Plan.easedOffset(c.motions, ph, 1 - 1e-7, c.axis, (ph + 0.43) % 1, 1 - 1e-7), Plan.pieceOffset(c.motions, ph, nil, c.axis), 1e-4) then
					endOk = false
				end
			end
		end
		check("eased pose: continuous into the plain pose as the ease reaches 1", endOk)
		-- a spin eased by angle turns the spin's own way or catches up less than half a turn (never a flick across 180)
		local spinOnly = Plan.easedOffset({ spin = 1 }, 0.5 + 2.0 / 20, 1, nil, 0.5, Plan.easeInSpin(2.0 - 1e-3))
		check("eased pose: a spin started at exactly 180 degrees arrives at its target without a jump",
			same(spinOnly, Plan.pieceOffset({ spin = 1 }, 0.5 + 2.0 / 20), 1e-3))
		-- the spin is still catching up after the oscillation ease ends (0.6 .. 2.0 s), and plain from 2.0 s
		local mid = Plan.easedOffset({ spin = 1 }, 0.5 + 1.0 / 20, 1, nil, 0.5, Plan.easeInSpin(1.0))
		check("eased pose: a spin is half-way through its catch-up at 1.0 s (EASE_IN_SPIN), plain from 2.0 s",
			not same(mid, Plan.pieceOffset({ spin = 1 }, 0.5 + 1.0 / 20), 1e-3)
			and Plan.easedOffset({ spin = 1 }, 0.6, 1, nil, 0.5, Plan.easeInSpin(2.0)) == Plan.pieceOffset({ spin = 1 }, 0.6))
		-- 8. the night lamp pools (World.LAMP = MotionPlan.LAMP; D5 2.4) ---------------------------------------------------
		local LP = Plan.LAMP
		check("lamps: Mythic / Celestial as today (shared pool of 2, 0.7, range 14), Legendary own pool of 2 (0.5, range 10)",
			LP.Mythic.pool == "high" and LP.Celestial.pool == "high" and LP.Mythic.cap == 2 and LP.Celestial.cap == 2
			and LP.Mythic.brightness == 0.7 and LP.Mythic.range == 14 and LP.Celestial.brightness == 0.7 and LP.Celestial.range == 14
			and LP.Legendary.pool == "legend" and LP.Legendary.cap == 2 and LP.Legendary.brightness == 0.5 and LP.Legendary.range == 10)
		check("lamps: no Common / Rare lamp", Plan.lampFor("Common", {}) == nil and Plan.lampFor("Rare", {}) == nil and LP.Common == nil)
		check("lamps: a Legendary gets one while its own pool has room, whatever the Mythics hold",
			Plan.lampFor("Legendary", { false, "high" }) == LP.Legendary and Plan.lampFor("Legendary", { "legend" }) == LP.Legendary
			and Plan.lampFor("Legendary", { "legend", "legend" }) == nil)
		check("lamps: Mythic / Celestial exactly as before (two per plot; an old light without LampPool counts as theirs)",
			Plan.lampFor("Mythic", { false }) ~= nil and Plan.lampFor("Celestial", { false, "high" }) == nil
			and Plan.lampFor("Mythic", { "legend", "legend", "high" }) ~= nil)
	end)
	if not ok then
		check("MotionSpec ran without error", false, err)
	end
	return { passed = passed, failed = failed, lines = lines }
end
