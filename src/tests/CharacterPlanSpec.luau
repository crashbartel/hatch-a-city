--!nonstrict
-- M14 Part 5 (CM1): the seller characters' pure rules (src/shared/CharacterPlan.luau). Usage:
-- require(CharacterPlanSpec)(sharedModulesByName) -> { passed, failed, lines }; run by studio/RunTests.luau.
--   1. priorities: thanks = shrug > greet > action > idle; a one-shot never restarts while it plays; only a strictly
--      higher one cuts it; after it ends anything may start; a missing clip is skipped silently; an alias stands in
--   2. the shared timeline: action slots on the server clock, one per character every 24 to 30 s, never two Egg Shop
--      characters at once (checked over 24 hours at 0.25 s steps, with 5 s actions); same answer for the same server
--      time (two clients); a slot cut by a one-shot is not resumed; idle on the server clock (with phase)
--   3. the head turn: toward the point, clamped to 30 degrees, 0 beyond 14 studs, eased (no overshoot, converges)
--   4. "Less motion": the rest pose (idle at 0), no action, even with a one-shot or a slot due
--   5. FALLBACK (binding): which figure (v2 needs art AND motion; else v1 exactly as today, garden = the Standard figure;
--      else the stand-in); the legacy timeline = today's (local clock, idle restarted at rest after a one-shot, no action);
--      legacy sounds = today's (vendors none; Santa bells + sold only)
--   6. greet distance (12 / 24, as today); the blend weight; cost stats; the corner key conventions
--   7. FIXTURE clips: start and end at rest, thanks <= 1.4 s, shrug <= 1.6 s, action 3..5 s, none for Santa's action
type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Plan = Shared.CharacterPlan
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
	if Plan == nil then
		check("Shared.CharacterPlan is loaded", false, "src/shared/CharacterPlan.luau not synced")
		return { passed = passed, failed = failed, lines = lines }
	end
	local ok, err = pcall(function()
		local function clipOf(dur: number): any
			return { duration = dur, tracks = {} }
		end
		local clips = { idle = clipOf(6), greet = clipOf(1.2), thanks = clipOf(1.2), shrug = clipOf(1.4), action = clipOf(4) }

		-- 1. priorities ----------------------------------------------------------------------------------------------
		-- M15 PB SK2 fix round 1 (R15-54): thanks > shrug (was equal)
		check("priority order thanks > shrug > greet > action > idle", Plan.PRIORITY.thanks > Plan.PRIORITY.shrug
			and Plan.PRIORITY.shrug > Plan.PRIORITY.greet and Plan.PRIORITY.greet > Plan.PRIORITY.action
			and Plan.PRIORITY.action > Plan.PRIORITY.idle)
		local st = Plan.newState(0)
		local s1, w1 = Plan.request(st, "greet", 10, clips)
		check("greet starts", s1 and w1 == "started", w1)
		local s2, w2 = Plan.request(st, "greet", 10.5, clips)
		check("greet does not restart while it plays", not s2 and w2 == "playing" and st.one.t0 == 10, w2)
		local s3, w3 = Plan.request(st, "thanks", 10.6, clips)
		check("thanks cuts greet (higher)", s3 and st.one.kind == "thanks" and st.one.t0 == 10.6, w3)
		local s4, w4 = Plan.request(st, "greet", 10.7, clips)
		check("greet does not cut thanks (lower)", not s4 and w4 == "busy" and st.one.kind == "thanks", w4)
		local s5, w5 = Plan.request(st, "shrug", 10.8, clips)
		check("shrug does not cut thanks (lower)", not s5 and w5 == "busy", w5)
		-- M15 PB SK2 fix round 1 (R15-54, QC1 S3): Plan.decide, the one-shot rule before the carry gate
		do
			local D = Plan.decide
			local cl = { idle = clipOf(7), greet = clipOf(1.2), thanks = clipOf(1.4), shrug = clipOf(1.5), action = clipOf(4) }
			local function stWith(kind, t0, dur)
				local s = Plan.newState(0)
				s.one = { kind = kind, clip = kind, t0 = t0, dur = dur }
				return s
			end
			check("decide: nothing running = start", (D(Plan.newState(0), "greet", 5)) == "start")
			check("decide: a purchase during the refusal shrug = thanks starts (takes over)", (D(stWith("shrug", 10, 1.5), "thanks", 10.4)) == "start")
			check("decide: a purchase during the greet = thanks starts", (D(stWith("greet", 10, 1.2), "thanks", 10.4)) == "start")
			local d1, l1 = D(stWith("thanks", 10, 1.4), "shrug", 10.4)
			check("decide: a refusal during a 1.4 s thanks (1.0 s left) = queued 1.0 s", d1 == "queue" and math.abs(l1 - 1.0) < 1e-9, tostring(d1) .. " " .. tostring(l1))
			local d2 = D(stWith("thanks", 10, 3.0), "shrug", 10.4)
			check("decide: a refusal during Santa's 3.0 s gift with 2.6 s left = dropped (> 1.5 s)", d2 == "drop", d2)
			local d3, l3 = D(stWith("thanks", 10, 3.0), "shrug", 11.6)
			check("decide: ... and with 1.4 s left = queued", d3 == "queue" and math.abs(l3 - 1.4) < 1e-9, d3)
			check("decide: greet during thanks = dropped", (D(stWith("thanks", 10, 1.4), "greet", 10.4)) == "drop")
			check("decide: greet during shrug = dropped", (D(stWith("shrug", 10, 1.5), "greet", 10.4)) == "drop")
			check("decide: shrug during greet = start (higher)", (D(stWith("greet", 10, 1.2), "shrug", 10.4)) == "start")
			check("decide: the same one-shot again = playing", (D(stWith("thanks", 10, 1.4), "thanks", 10.4)) == "playing")
			check("decide: after the one-shot ended = start", (D(stWith("thanks", 10, 1.4), "shrug", 11.5)) == "start")
			check("decide: a greet while a thanks is carry-deferred = dropped", (D(Plan.newState(0), "greet", 5, "thanks")) == "drop")
			check("decide: a shrug while a thanks is carry-deferred = dropped", (D(Plan.newState(0), "shrug", 5, "thanks")) == "drop")
			check("decide: a thanks while a greet is carry-deferred = start (replaces it)", (D(Plan.newState(0), "thanks", 5, "greet")) == "start")
			check("decide: a greet while a greet is carry-deferred = start (equal replaces)", (D(Plan.newState(0), "greet", 5, "greet")) == "start")
			-- and the old request rule agrees for what decide lets start
			local stQ = Plan.newState(0)
			Plan.request(stQ, "shrug", 10, cl)
			local okQ = Plan.request(stQ, "thanks", 10.4, cl)
			check("request: thanks cuts a running shrug", okQ and stQ.one.kind == "thanks")
		end
		local s6 = Plan.request(st, "thanks", 11.0, clips)
		check("thanks does not restart while it plays", not s6 and st.one.t0 == 10.6)
		local s7, w7 = Plan.request(st, "thanks", 10.6 + 1.2 + 0.01, clips)
		check("after it ends the same one-shot may start again", s7 and w7 == "started", w7)
		local stM = Plan.newState(0)
		local s8, w8 = Plan.request(stM, "thanks", 1, { idle = clipOf(6) })
		check("a missing clip is skipped silently", not s8 and w8 == "missing" and stM.one == nil, w8)
		local s9 = Plan.request(stM, "thanks", 1, { idle = clipOf(6), sold = clipOf(1) }, { thanks = "sold" })
		check("an alias stands in (Santa v1: sold for thanks)", s9 and stM.one.clip == "sold" and stM.one.kind == "thanks")
		check("clipFor: missing everything = nil", Plan.clipFor({}, "shrug", { thanks = "sold" }) == nil and Plan.clipFor(nil, "idle") == nil)

		-- 2. shared timeline -----------------------------------------------------------------------------------------
		for id, a in Plan.ACTION do
			check("action period 24..30 s: " .. id, a.period >= 24 and a.period <= 30, a.period)
		end
		-- M15 PB SK2 (RC7 C5 / S5, R15-40 b): Santa's HO HO HO has a slot, { period = 27, offset = 6.75 }
		check("Santa's action slot: period 27, offset 6.75 (between the Standard and the Premium)", Plan.ACTION.santa ~= nil
			and Plan.ACTION.santa.period == 27 and Plan.ACTION.santa.offset == 6.75 and Plan.actionSlot("santa", 100) ~= nil)
		local overlap, slotsS, slotsP = 0, {}, {}
		local overlapSanta = 0
		local maxDur = Plan.ACTION_MAX
		for i = 0, 24 * 3600 * 4 do
			local T = 1.7e9 + i * 0.25
			local ks, ts = Plan.actionSlot("standard", T)
			local kp, tp = Plan.actionSlot("premium", T)
			local _, tz = Plan.actionSlot("santa", T)
			if ts < maxDur and tp < maxDur then
				overlap += 1
			end
			if tz < maxDur and (ts < maxDur or tp < maxDur) then
				overlapSanta += 1
			end
			slotsS[ks] = true
			slotsP[kp] = true
		end
		check("never two Egg Shop characters at once (24 h, 5 s actions)", overlap == 0, overlap)
		check("Santa's action never plays at once with an Egg Shop seller's (24 h, 5 s actions)", overlapSanta == 0, overlapSanta)
		local nS = 0
		for _ in slotsS do
			nS += 1
		end
		check("one action per Standard cycle (about 3,200 a day)", nS >= 86400 / 30 and nS <= 86400 / 24 + 2, nS)
		local k1, t1 = Plan.actionSlot("garden", 12345.6)
		local k2, t2 = Plan.actionSlot("garden", 12345.6)
		check("same server time = same slot (two clients)", k1 == k2 and t1 == t2)
		check("slot time inside 0..period", t1 >= 0 and t1 < Plan.ACTION.garden.period, t1)
		-- action plays in its slot and is not resumed after a one-shot cut it
		local a = Plan.ACTION.standard
		local Ts = 1e6 * a.period + a.offset -- a slot start
		local stA = Plan.newState(0)
		local c1, tA, kind1 = Plan.current(stA, 50, Ts + 1, clips, { id = "standard" })
		check("action plays in its slot", c1 == "action" and math.abs(tA - 1) < 1e-6 and kind1 == "action", tostring(c1) .. " " .. tostring(tA))
		Plan.request(stA, "greet", 50, clips)
		local c2 = Plan.current(stA, 50.2, Ts + 1.2, clips, { id = "standard" })
		check("greet cuts the action", c2 == "greet", c2)
		local c3 = Plan.current(stA, 51.5, Ts + 2.5, clips, { id = "standard" })
		check("the cut action is not resumed (idle)", c3 == "idle", c3)
		local c4 = Plan.current(stA, 51.5 + a.period, Ts + 2.5 + a.period, clips, { id = "standard" })
		check("the next slot plays again", c4 == "action", c4)
		local stI = Plan.newState(0)
		local ci, ti = Plan.current(stI, 3, 100.5, { idle = clipOf(6) }, { id = "premium", phase = 2.9 })
		check("idle on the server clock with the phase", ci == "idle" and math.abs(ti - (103.4 % 6)) < 1e-9, ti)
		local _, tiB = Plan.current(Plan.newState(77), 999, 100.5, { idle = clipOf(6) }, { id = "premium", phase = 2.9 })
		check("idle is the same on two clients (local clocks differ)", math.abs(ti - tiB) < 1e-9)
		local cNo = Plan.current(Plan.newState(0), 1, Ts + 1, { idle = clipOf(6) }, { id = "standard" })
		check("no action clip = no action (idle)", cNo == "idle", cNo)

		-- 3. head turn -------------------------------------------------------------------------------------------------
		check("straight ahead = 0", math.abs(Plan.headTarget(0, -5, 5)) < 1e-9)
		check("to the figure's left (-X) = positive yaw", Plan.headTarget(-3, -5, 5.8) > 0)
		check("to the right (+X) = negative yaw", Plan.headTarget(3, -5, 5.8) < 0)
		check("clamped to 30 degrees", Plan.headTarget(-10, -1, 10.05) == 30 and Plan.headTarget(10, -1, 10.05) == -30)
		check("beyond 14 studs = back to front", Plan.headTarget(-3, -14.5, 14.8) == 0)
		check("small angle exact (atan)", math.abs(Plan.headTarget(-1, -1, 1.414) - 30) < 1e-9 and math.abs(Plan.headTarget(-0.5, -1, 1.12) - math.deg(math.atan2(0.5, 1))) < 1e-9)
		local y, over = 0, false
		for _ = 1, 120 do
			y = Plan.easeToward(y, 30, 1 / 60)
			if y > 30 then
				over = true
			end
		end
		check("eased: no overshoot, reaches the target within 2 s", not over and y > 29.9, y)
		check("eased: one frame moves only a little", Plan.easeToward(0, 30, 1 / 60) < 4)

		-- 4. Less motion -----------------------------------------------------------------------------------------------
		local stR = Plan.newState(0)
		Plan.request(stR, "thanks", 1, clips)
		local cr, tr, kr = Plan.current(stR, 1.2, Ts + 1, clips, { id = "standard", still = true })
		check("Less motion: the rest pose (idle at 0) even with a one-shot and a slot due", cr == "idle" and tr == 0 and kr == "rest", tostring(cr) .. tostring(tr) .. kr)
		check("Less motion: no clips at all = no pose", (Plan.current(Plan.newState(0), 1, 1, nil, { id = "standard", still = true })) == nil)

		-- 5. FALLBACK ------------------------------------------------------------------------------------------------------
		local function has(set: { [string]: boolean })
			return function(what: string, fig: string): boolean
				return set[what .. ":" .. fig] == true
			end
		end
		local ch = Plan.choose("standard", has({ ["v2motion:standard"] = true, ["v2asset:standard"] = true, ["v1asset:standard"] = true }))
		check("v2 art + motion = v2", ch.kind == "v2" and ch.figure == "standard")
		ch = Plan.choose("standard", has({ ["v2motion:standard"] = true, ["v1asset:standard"] = true, ["v1motion:standard"] = true }))
		check("v2 motion without its art (cloud place) = v1", ch.kind == "v1" and ch.motion)
		ch = Plan.choose("premium", has({ ["v2asset:premium"] = true, ["v1asset:premium"] = true, ["v1motion:premium"] = true }))
		check("v2 art without its motion module = v1", ch.kind == "v1" and ch.figure == "premium")
		ch = Plan.choose("garden", has({ ["v1asset:standard"] = true, ["v1motion:standard"] = true }))
		check("garden without its art wears the Standard figure (as today)", ch.kind == "v1" and ch.figure == "standard" and ch.motion)
		ch = Plan.choose("garden", has({ ["v2motion:garden"] = true, ["v2asset:garden"] = true }))
		check("garden with its art = her own figure", ch.kind == "v2" and ch.figure == "garden")
		ch = Plan.choose("premium", has({}))
		check("nothing at all = the stand-in", ch.kind == "standin" and not ch.motion)
		ch = Plan.choose("premium", has({ ["v1asset:premium"] = true }))
		check("v1 art without v1 motion = v1 at rest (as today)", ch.kind == "v1" and not ch.motion)
		-- M15 PB SK1: the v3 tier (both its art and its motion), else exactly today's choice
		local all = { ["v3motion:standard"] = true, ["v3asset:standard"] = true, ["v2motion:standard"] = true,
			["v2asset:standard"] = true, ["v1asset:standard"] = true, ["v1motion:standard"] = true }
		ch = Plan.choose("standard", has(all))
		check("v3 art + motion = v3", ch.kind == "v3" and ch.figure == "standard" and ch.motion)
		local noArt = table.clone(all)
		noArt["v3asset:standard"] = nil
		ch = Plan.choose("standard", has(noArt))
		check("v3 motion without its art = v2 exactly as today", ch.kind == "v2" and ch.figure == "standard")
		local noMotion = table.clone(all)
		noMotion["v3motion:standard"] = nil
		ch = Plan.choose("standard", has(noMotion))
		check("v3 art without its motion = v2 exactly as today", ch.kind == "v2" and ch.figure == "standard")
		ch = Plan.choose("standard", has({ ["v3asset:standard"] = true, ["v1asset:standard"] = true, ["v1motion:standard"] = true }))
		check("v3 art only, no v2 = v1 (as today)", ch.kind == "v1" and ch.motion)
		ch = Plan.choose("premium", has({ ["v3motion:standard"] = true, ["v3asset:standard"] = true, ["v2motion:premium"] = true, ["v2asset:premium"] = true }))
		check("Standard's v3 never reaches Premium (v2 as today)", ch.kind == "v2" and ch.figure == "premium")
		ch = Plan.choose("garden", has({ ["v3motion:standard"] = true, ["v3asset:standard"] = true, ["v1asset:standard"] = true, ["v1motion:standard"] = true }))
		check("the gardener never wears Standard's v3 (v1 Standard figure as today)", ch.kind == "v1" and ch.figure == "standard")
		-- M15 PB SK2 (RC6 S5): her OWN v3 art and motion = v3, figure garden; without either = her v2 exactly as today
		local gAll = { ["v3motion:garden"] = true, ["v3asset:garden"] = true, ["v2motion:garden"] = true, ["v2asset:garden"] = true,
			["v1asset:standard"] = true, ["v1motion:standard"] = true }
		ch = Plan.choose("garden", has(gAll))
		check("garden with its own v3 art and motion = v3, figure garden", ch.kind == "v3" and ch.figure == "garden" and ch.motion)
		local gNoArt = table.clone(gAll)
		gNoArt["v3asset:garden"] = nil
		ch = Plan.choose("garden", has(gNoArt))
		check("garden: v3 motion without its art = her v2 (as today)", ch.kind == "v2" and ch.figure == "garden")
		for _, id in { "premium", "santa" } do
			local a3 = { ["v3motion:" .. id] = true, ["v3asset:" .. id] = true, ["v2motion:" .. id] = true, ["v2asset:" .. id] = true }
			ch = Plan.choose(id, has(a3))
			check(id .. " with its own v3 art and motion = v3", ch.kind == "v3" and ch.figure == id)
			a3["v3motion:" .. id] = nil
			ch = Plan.choose(id, has(a3))
			check(id .. ": v3 art without its motion = v2 (as today)", ch.kind == "v2" and ch.figure == id)
		end
		-- M15 PB SK1, R15-23: carry windows
		do
			local carryIdle = { duration = 7, loop = true, tracks = {}, carry = { { piece = "Egg", t0 = 2.75, t1 = 4.95 } } }
			local g, x = Plan.carryGate(carryIdle, 1.0)
			check("carry: outside every window = go", g == "go" and x == nil)
			g, x = Plan.carryGate(carryIdle, 4.0)
			check("carry: 0.95 s left (<= 1.2) = wait 0.95", g == "wait" and math.abs(x - 0.95) < 1e-9)
			g, x = Plan.carryGate(carryIdle, 3.0)
			check("carry: 1.95 s left (> 1.2) = snap the Egg", g == "snap" and type(x) == "table" and x.Egg == true)
			g = Plan.carryGate(carryIdle, 4.95)
			check("carry: at t1 the window is over = go", g == "go")
			g = Plan.carryGate({ duration = 7, tracks = {} }, 3.0)
			check("carry: a clip without carry data = go (exactly as before)", g == "go")
			g = Plan.carryGate(nil, 3.0)
			check("carry: no running clip = go", g == "go")
			local short = { carry = { { "Egg", 1.0, 2.0 } } }
			g, x = Plan.carryGate(short, 1.5)
			check("carry: the array form { piece, t0, t1 } is read too", g == "wait" and math.abs(x - 0.5) < 1e-9)
			-- the action slot (standard: period 27, offset 0)
			local clipsC = { idle = carryIdle, action = { duration = 4.6, tracks = {} } }
			local st = Plan.newState(0, 0)
			local c, t, kind = Plan.current(st, 0, 27.05, clipsC, { id = "standard", carryClip = carryIdle, carryT = 4.0 })
			check("carry: the slot waits while the idle carries the egg (0.95 s)", c == "idle" and kind == "idle")
			c, t, kind = Plan.current(st, 0, 28.10, clipsC, { id = "standard", carryClip = carryIdle, carryT = 5.05 })
			check("carry: then the action starts from its own 0", c == "action" and kind == "action" and math.abs(t - (1.10 - 0.95)) < 1e-6)
			c, t = Plan.current(st, 0, 27 + 4.6 + 0.5, clipsC, { id = "standard" })
			check("carry: the delayed action still plays to its end", c == "action" and math.abs(t - (4.6 + 0.5 - 0.95)) < 1e-6)
			local st2 = Plan.newState(0, 0)
			c, t = Plan.current(st2, 0, 27.05, clipsC, { id = "standard", carryClip = carryIdle, carryT = 3.0 })
			check("carry: a long window = the action starts at once and the Egg snaps", c == "action" and math.abs(t - 0.05) < 1e-6 and st2.snapNext and st2.snapNext.Egg == true)
			-- without carry data: identical to the rule before R15-23
			local plainClips = { idle = { duration = 7, tracks = {} }, action = { duration = 4.6, tracks = {} } }
			local stA, stB = Plan.newState(0, 0), Plan.newState(0, 0)
			local same = true
			for T = 26, 33, 0.05 do
				local a1, a2, a3, a4 = Plan.current(stA, 0, T, plainClips, { id = "standard", carryClip = plainClips.idle, carryT = 3.0 })
				local b1, b2, b3, b4 = Plan.current(stB, 0, T, plainClips, { id = "standard" })
				if a1 ~= b1 or math.abs(a2 - b2) > 1e-9 or a3 ~= b3 or a4 ~= b4 then
					same = false
				end
			end
			check("carry: figures without carry data pick the same clip and time as before (26..33 s)", same and stA.snapNext == nil)
			-- round 2: `by` (the holder). In the hand: wait; on a prop (the pan): snap at once
			local action = { duration = 4.6, carry = { { piece = "Egg", by = "ForeR", t0 = 0.55, t1 = 1.65 },
				{ piece = "Egg", by = "Pan", t0 = 1.65, t1 = 3.3 }, { piece = "Egg", by = "ForeR", t0 = 3.3, t1 = 4.1 } } }
			g, x = Plan.carryGate(action, 1.0)
			check("carry: egg in the hand (by ForeR), 0.65 s left = wait", g == "wait" and math.abs(x - 0.65) < 1e-9)
			g, x = Plan.carryGate(action, 3.0)
			check("carry: egg on the pan (by Pan), even 0.3 s left = snap at once", g == "snap" and x.Egg == true)
			g, x = Plan.carryGate(action, 1.70)
			check("carry: the moment the hand window ends the pan window snaps", g == "snap" and x.Egg == true)
			g, x = Plan.carryGate(action, 3.5)
			check("carry: second hand window, 0.6 s left = wait", g == "wait" and math.abs(x - 0.6) < 1e-9)
			g = Plan.carryGate(action, 4.2)
			check("carry: after the last window = go", g == "go")
			-- M15 PB SK2, RC5 M1: Premium's left-hand windows (VN2 fix round 1: idle 2.40-3.58, action 0.06-1.24) WAIT over
			-- their whole span; a cut at once would put his hand 0.35 into the glass. Pinned so nobody lowers CARRY_WAIT unseen
			local pIdle = { carry = { { piece = "Dome", by = "ForeL", t0 = 2.4, t1 = 3.58 } } }
			local pAct = { carry = { { piece = "Dome", by = "ForeL", t0 = 0.06, t1 = 1.24 } } }
			g = Plan.carryGate(pIdle, 2.41)
			check("Premium (RC5 M1): idle Dome by ForeL at 2.41 = wait", g == "wait")
			g = Plan.carryGate(pIdle, 3.57)
			check("Premium (RC5 M1): idle Dome by ForeL at 3.57 = wait", g == "wait")
			g = Plan.carryGate(pIdle, 2.4)
			check("Premium: at the window's very start (2.40) = wait, never snap (1.18 s < CARRY_WAIT)", g == "wait")
			g = Plan.carryGate(pAct, 0.07)
			check("Premium (RC5 M1): action Dome by ForeL at 0.07 = wait", g == "wait")
			g = Plan.carryGate(pAct, 1.23)
			check("Premium (RC5 M1): action Dome by ForeL at 1.23 = wait", g == "wait")
			check("CARRY_WAIT covers every v3 hand window (Premium 1.18, gardener 1.18, Santa 1.15; the Standard's 1.20 only with the gate's 1e-9 tolerance)", Plan.CARRY_WAIT >= 1.2)
			g = Plan.carryGate({ carry = { { piece = "Egg", by = "ForeR", t0 = 2.75, t1 = 3.95 } } }, 2.75)
			check("the Standard's idle window (3.95 - 2.75 = 1.2000000000000002 in doubles) waits at exactly 2.75 (RD1 note 3)", g == "wait", g)
			-- M15 PB SK2: a HAND window decides when a prop window is active at the same time (the gardener's pour: Can by
			-- ForeR 0.66-1.84 with Drops by Body 0.90-1.76): the gesture WAITS for the hand (before: it snapped at once)
			local gPour = { carry = { { piece = "Can", by = "ForeR", t0 = 0.66, t1 = 1.84 }, { piece = "Drops", by = "Body", t0 = 0.9, t1 = 1.76 } } }
			g, x = Plan.carryGate(gPour, 0.7)
			check("gardener: can in the hand before the drops = wait 1.14", g == "wait" and math.abs(x - 1.14) < 1e-9, x)
			g, x = Plan.carryGate(gPour, 1.0)
			check("gardener: can in the hand AND drops falling = wait for the hand window (0.84)", g == "wait" and math.abs(x - 0.84) < 1e-9, tostring(g) .. " " .. tostring(x))
			g, x = Plan.carryGate(gPour, 1.8)
			check("gardener: after the drops, can still in the hand = wait 0.04", g == "wait" and math.abs(x - 0.04) < 1e-9)
			g = Plan.carryGate(gPour, 1.9)
			check("gardener: after the pour = go", g == "go")
			g, x = Plan.carryGate({ carry = { { piece = "Drops", by = "Body", t0 = 0.9, t1 = 1.76 } } }, 1.0)
			check("a prop window alone still snaps at once", g == "snap" and x.Drops == true)
			g, x = Plan.carryGate({ carry = { { piece = "Can", by = "ForeR", t0 = 0, t1 = 3 }, { piece = "Drops", by = "Body", t0 = 0.9, t1 = 1.76 } } }, 1.0)
			check("a hand window longer than CARRY_WAIT with a prop window = snap both", g == "snap" and x.Can and x.Drops)
			-- Santa (VN4 fix round 1, RC7 S1): the pat window Gift by ForeL 2.35-3.50 waits
			g, x = Plan.carryGate({ carry = { { piece = "Gift", by = "ForeL", t0 = 2.35, t1 = 3.5 } } }, 2.36)
			check("Santa: the pat (Gift by ForeL 2.35-3.50) at 2.36 = wait 1.14", g == "wait" and math.abs(x - 1.14) < 1e-9)
			-- the REAL exported windows when the motion modules are synced (ReplicatedStorage.HAC.Client): every hand window of
			-- every clip of the three new sellers waits at its start and its end
			do
				local hac = game:GetService("ReplicatedStorage"):FindFirstChild("HAC")
				local client = hac and hac:FindFirstChild("Client")
				for _, set in { { "VendorsV3MotionData", "standard" }, { "VendorsV3MotionDataPremium", "premium" }, { "VendorsV3MotionDataGarden", "garden" }, { "VendorsV3MotionDataSanta", "santa" } } do
					local mod = client and client:FindFirstChild(set[1])
					if not mod then
						table.insert(lines, "NOTE " .. set[1] .. " not synced: its real windows not checked")
						continue
					end
					local okM, data = pcall(require, mod)
					local d = okM and type(data) == "table" and data[set[2]]
					check(set[1] .. " loads with clips", d and type(d.clips) == "table", okM and "" or data)
					local nHand, bad = 0, {}
					for cn, clip in (d and d.clips) or {} do
						for _, w in Plan.carryWindows(clip) do
							if w.by == nil or Plan.HANDS[w.by] then
								nHand += 1
								-- (fix round 1, RD1 finding 1: + the window's midpoint, 1.25 in the gardener's Can window, which lies
								-- inside her Drops prop window: the real data now pins the hand-over-prop rule)
								for _, t in { w.t0, w.t0 + 0.01, (w.t0 + w.t1) / 2, w.t1 - 0.01 } do
									if Plan.carryGate(clip, t) ~= "wait" then
										table.insert(bad, string.format("%s %s %.2f", cn, w.piece, t))
									end
								end
							end
						end
					end
					check(set[2] .. ": every exported hand window waits at its start, middle and end (" .. nHand .. " windows)", #bad == 0 and nHand > 0, table.concat(bad, ", "))
				end
			end
			-- busy windows: rest after a one-shot that ends inside the fidget
			local clipsB = { idle = { duration = 7, tracks = {} }, greet = { duration = 1.2, tracks = {} } }
			local busy = { { piece = "ForeR", t0 = 2.35, t1 = 4.35 } }
			local stB2 = Plan.newState(100, 0)
			local o = { id = "garden", busy = busy } -- (garden: an id with a slot far away from these times)
			Plan.current(stB2, 100, 1.0, clipsB, o) -- idle at 1.0
			Plan.request(stB2, "greet", 100, clipsB)
			local cg, _, kg = Plan.current(stB2, 100.5, 1.5, clipsB, o)
			check("busy: the greet plays", cg == "greet" and kg == "greet")
			local c1, t1, k1 = Plan.current(stB2, 102.0, 3.0, clipsB, o) -- greet over; idle at 3.0 is inside 2.35..4.35
			check("busy: a one-shot ending inside the busy window holds rest (idle at 0, kind rest)", c1 == "idle" and t1 == 0 and k1 == "rest")
			local c2, t2, k2 = Plan.current(stB2, 103.0, 4.0, clipsB, o)
			check("busy: still rest at 4.0", k2 == "rest" and t2 == 0)
			local c3, t3, k3 = Plan.current(stB2, 103.4, 4.4, clipsB, o)
			check("busy: after the window the idle goes on at its own clock", c3 == "idle" and k3 == "idle" and math.abs(t3 - 4.4) < 1e-9)
			local stB3 = Plan.newState(100, 0)
			local _, t4, k4 = Plan.current(stB3, 100, 3.0, clipsB, o)
			check("busy: the idle running INTO the window is not held (only a clip that ends there)", k4 == "idle" and math.abs(t4 - 3.0) < 1e-9)
			local stB4 = Plan.newState(100, 0)
			Plan.current(stB4, 100, 1.0, clipsB, { id = "garden" })
			Plan.request(stB4, "greet", 100, clipsB)
			Plan.current(stB4, 100.5, 1.5, clipsB, { id = "garden" })
			local _, t5, k5 = Plan.current(stB4, 102.0, 3.0, clipsB, { id = "garden" })
			check("busy: a figure without busy data goes straight back to its idle (as before)", k5 == "idle" and math.abs(t5 - 3.0) < 1e-9)
			c1, t1, k1 = Plan.current(Plan.newState(100, 0), 102.0, 3.0, clipsB, { id = "garden", busy = busy, legacy = true })
			check("busy: legacy figures never hold", k1 == "idle")
		end
		-- legacy timeline = today's Vendors / Santa step
		local stL = Plan.newState(100, 2.9)
		local _, tl0 = Plan.current(stL, 100, 5000, clips, { id = "premium", legacy = true, phase = 2.9 })
		check("legacy idle on the local clock with today's phase", math.abs(tl0 - 2.9) < 1e-9, tl0)
		local cl1 = Plan.current(stL, 100, Ts + 1, clips, { id = "standard", legacy = true })
		check("legacy: no action even in a slot with an action clip", cl1 == "idle", cl1)
		Plan.request(stL, "greet", 103, clips)
		local cg, tg = Plan.current(stL, 103.5, 0, clips, { id = "premium", legacy = true })
		check("legacy greet plays from 0", cg == "greet" and math.abs(tg - 0.5) < 1e-9)
		local ce, te = Plan.current(stL, 104.3, 0, clips, { id = "premium", legacy = true })
		check("legacy: after the greet idle restarts at its rest pose (t = 0)", ce == "idle" and math.abs(te - 0) < 1e-9, te)
		local _, te2 = Plan.current(stL, 105.3, 0, clips, { id = "premium", legacy = true })
		check("legacy: then runs on from there", math.abs(te2 - 1.0) < 1e-9, te2)
		local sv = Plan.soundsFor("standard", true)
		check("legacy vendors: no sounds (as today)", next(sv) == nil)
		local ss = Plan.soundsFor("santa", true)
		check("legacy Santa: bells on greet, sold chime on thanks, nothing else", ss.greet == "santa_bells" and ss.thanks == "santa_sold" and ss.shrug == nil and ss.action == nil)
		local s2v = Plan.soundsFor("premium", false)
		check("v2 premium: ting with thanks and action, the shared shrug note", s2v.thanks == "char_ting" and s2v.action == "char_ting" and s2v.shrug == "char_shrug")
		check("v2 standard pip, garden plip", Plan.soundsFor("standard", false).thanks == "char_pip" and Plan.soundsFor("garden", false).thanks == "char_plip")
		check("v2 Santa keeps bells / sold, adds the shrug note", Plan.soundsFor("santa", false).greet == "santa_bells" and Plan.soundsFor("santa", false).shrug == "char_shrug")
		check("non-legacy Santa: the HO HO HO action rings santa_bells (R15-40 b)", Plan.soundsFor("santa", false).action == "santa_bells")
		-- the slot never starts an action for a Santa without an `action` clip (v1 / v2: exactly as before)
		do
			local aS = Plan.ACTION.santa
			local TsS = 1e6 * aS.period + aS.offset + 1
			local cS = Plan.current(Plan.newState(0), 1, TsS, { idle = clipOf(7), greet = clipOf(1.2), thanks = clipOf(3) }, { id = "santa" })
			check("Santa without an action clip stays in idle in his slot", cS == "idle", cS)
			local cS3, tS3 = Plan.current(Plan.newState(0), 1, TsS, { idle = clipOf(7), action = clipOf(4.2) }, { id = "santa" })
			check("Santa with the v3 action plays it in his slot", cS3 == "action" and math.abs(tS3 - 1) < 1e-6, cS3)
		end

		-- 6. greet / blend / cost / conventions --------------------------------------------------------------------------
		local stG = Plan.newState(0)
		check("greet inside 12", Plan.greetCheck(stG, 11.9, 12, 24))
		check("no second greet until re-armed", not Plan.greetCheck(stG, 5, 12, 24) and not Plan.greetCheck(stG, 23, 12, 24) and not Plan.greetCheck(stG, 11, 12, 24))
		Plan.greetCheck(stG, 24.5, 12, 24)
		check("re-armed beyond 24: greets again", Plan.greetCheck(stG, 12, 12, 24))
		check("blend 0 at the switch, 1 after 0.15 s, monotone", Plan.blendWeight(0) == 0 and Plan.blendWeight(0.15) == 1
			and Plan.blendWeight(0.05) < Plan.blendWeight(0.1) and Plan.BLEND == 0.15)
		local cs = Plan.costStats({ 0.0001, 0.0003, 0.0002 })
		check("cost: median and worst in ms", math.abs(cs.median - 0.2) < 1e-9 and math.abs(cs.worst - 0.3) < 1e-9 and cs.n == 3)
		check("cost: empty", Plan.costStats({}).n == 0)
		local pieces = { Head = { pivot = { 0, 2.1, -0.95 } }, Body = { pivot = { 0, 1.85, 0 } } }
		local function k(p)
			return { { t = 0, pos = p, rotDeg = { 0, 0, 0 }, scale = { 1, 1, 1 } } }
		end
		check("corner keys (absolute) recognised", Plan.isAbsoluteKeys({ Head = k({ 0, 2.1, -0.95 }), Body = k({ 0, 1.85, 0 }) }, pieces))
		check("offset keys recognised", not Plan.isAbsoluteKeys({ Head = k({ 0, 0, 0 }) }, pieces))
		local abs = Plan.toAbsolute({ Head = k({ 0, 0.1, 0 }) }, pieces)
		check("offset -> absolute = pivot + offset", math.abs(abs.Head[1].pos[2] - 2.2) < 1e-9 and math.abs(abs.Head[1].pos[3] + 0.95) < 1e-9)

		-- 7. FIXTURE -------------------------------------------------------------------------------------------------------
		local v1 = { order = { "Body", "Head", "ArmR", "ArmL" }, pieces = {}, clips = { idle = clipOf(6), greet = clipOf(1.2) } }
		local fx = Plan.fixtureClips(v1)
		local fs = Plan.fixtureClips(v1, true)
		check("fixture: thanks, shrug, action added; v1 clips kept; source untouched", fx.clips.thanks and fx.clips.shrug and fx.clips.action
			and fx.clips.idle == v1.clips.idle and v1.clips.thanks == nil)
		check("fixture lengths: thanks <= 1.4, shrug <= 1.6, action 3..5", fx.clips.thanks.duration <= 1.4 and fx.clips.shrug.duration <= 1.6
			and fx.clips.action.duration >= 3 and fx.clips.action.duration <= 5)
		check("fixture for Santa: no action", fs.clips.action == nil and fs.clips.shrug ~= nil)
		local atRest = true
		for name, c in fx.clips do
			if name ~= "idle" and name ~= "greet" then
				for piece, keys in c.tracks do
					for _, kk in { keys[1], keys[#keys] } do
						for i = 1, 3 do
							if kk.pos[i] ~= 0 or kk.rotDeg[i] ~= 0 or kk.scale[i] ~= 1 then
								atRest = false
							end
						end
					end
					if keys[#keys].t ~= c.duration then
						atRest = false
					end
					check("fixture " .. name .. "." .. piece .. " keys in time order", (function()
						for i = 2, #keys do
							if keys[i].t <= keys[i - 1].t then
								return false
							end
						end
						return true
					end)())
				end
			end
		end
		check("fixture clips start and end exactly at rest", atRest)
	end)
	if not ok then
		check("CharacterPlanSpec ran without error", false, err)
	end
	return { passed = passed, failed = failed, lines = lines }
end
