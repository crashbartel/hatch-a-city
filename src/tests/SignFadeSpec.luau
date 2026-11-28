--!nonstrict
-- M15 Part B (ST3, QB2 F2): the sign fade's pure rule (src/client/SignFade.luau, `SignFade.rule`). Usage:
-- require(SignFadeSpec)(sharedModulesByName) -> { passed, failed, lines }; run by HAC_RunSpec / studio/RunTests.luau like
-- every *Spec. The client module is loaded from ITS SOURCE (ReplicatedStorage.HAC.Client.SignFade; its top level needs
-- only services), nothing in the place is changed.
--   1. The box distance and the segment test (inside, edges, misses, parallel segments, turned boxes).
--   2. QB2's pose (the camera 1.97 studs behind Fingerpost_LeftN_TownBoard, the avatar at the Left crossing ramp) and
--      ST3's (0.8 behind): wanted ("near"); the same arm seen from 6 studs with the avatar beside it: not wanted.
--   3. Hysteresis: a camera between NEAR_ENTER and NEAR_LEAVE keeps a faded unit, never starts one; the segment margins
--      likewise. The hold: HOLD s after the last wanted moment the target stays 1, then 0.
--   4. The curve: 0 -> k, 1 -> k + (1 - k) * FADE_TO, monotone; FADE_TO and FADE_TIME are SeeThrough's.
--   5. The hardware stem (blade "_Board" -> its post and caps; an arm keeps its name for its tip).
--   6. A camera walk along the north sidewalk past the arm (a sweep): the fade turns on and off at most once (no
--      chatter) and only where the camera is near or the arm hides the head.
--   7. (fix round 2, RE1 SF2 / SF3) The fallback grouping: an arm joins its post (the pole fades with its arms), a
--      blade board its stem; colliders and the other side's sign never join.
--   8. (fix round 2, RE1 SF1) Ownership (`SignFade.own`, on plain tables): RE1's repro (the hatch stage saves our faded
--      value, writes 1, gives it back after the fade ended) ends at the real value; a value given back while faded
--      resumes; a new fade over a pending value keeps the real k; another writer's own value is never overwritten; a
--      part that left is dropped; gui values follow the same rules.

type Result = { passed: number, failed: number, lines: { string } }

return function(_Shared: { [string]: any }): Result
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
	local RS = game:GetService("ReplicatedStorage")
	local mod = RS:FindFirstChild("HAC") and RS.HAC:FindFirstChild("Client") and RS.HAC.Client:FindFirstChild("SignFade")
	if not mod then
		check("ReplicatedStorage.HAC.Client.SignFade is synced", false, "src/client/SignFade.luau not synced")
		return { passed = passed, failed = failed, lines = lines }
	end
	local ok, err = pcall(function()
		local fn, cerr = loadstring((mod :: any).Source, "SignFade")
		assert(fn, cerr)
		local SF = fn()
		local R = SF.rule
		local C = R.CONST
		check("the rule is exported (SignFade.rule with CONST)", type(R) == "table" and type(C) == "table")

		-- 1. geometry ------------------------------------------------------------------------------------------------
		local cf, size = CFrame.new(0, 8, 0), Vector3.new(6, 1.6, 0.3)
		check("boxDistance 0 inside", R.boxDistance(cf, size, Vector3.new(1, 8, 0)) == 0)
		check("boxDistance to a face (2 studs behind)", math.abs(R.boxDistance(cf, size, Vector3.new(0, 8, 2.15)) - 2) < 1e-6)
		check("boxDistance to an edge (3-4-5)", math.abs(R.boxDistance(cf, size, Vector3.new(3 + 3, 8.8 + 4, 0)) - 5) < 1e-6)
		check("segment through the board hits", R.segmentHits(cf, size, Vector3.new(0, 8, 5), Vector3.new(0, 8, -5), 0))
		check("segment beside the board misses", not R.segmentHits(cf, size, Vector3.new(4, 8, 5), Vector3.new(4, 8, -5), 0))
		check("the same segment hits with the box grown by 1.1", R.segmentHits(cf, size, Vector3.new(4, 8, 5), Vector3.new(4, 8, -5), 1.1))
		check("segment ending before the board misses", not R.segmentHits(cf, size, Vector3.new(0, 8, 5), Vector3.new(0, 8, 1), 0))
		check("segment parallel to the board, outside, misses", not R.segmentHits(cf, size, Vector3.new(-5, 8, 1), Vector3.new(5, 8, 1), 0))
		check("segment parallel inside the slab hits", R.segmentHits(cf, size, Vector3.new(-9, 8, 0), Vector3.new(9, 8, 0), 0))
		local turned = CFrame.new(0, 8, 0) * CFrame.Angles(0, math.pi / 2, 0) -- long axis now along z
		check("turned box: a segment along x through it hits", R.segmentHits(turned, size, Vector3.new(-5, 8, 2), Vector3.new(5, 8, 2), 0))
		check("turned box: a camera 2 studs off its face is 2 away", math.abs(R.boxDistance(turned, size, Vector3.new(2.15, 8, 0)) - 2) < 1e-6)

		-- 2. the QB2 / ST3 poses (Fingerpost_LeftN_TownBoard: the arm runs +x from the post at x -101.4, z -22.3, its
		-- board 7.2 .. 8.8 above the sidewalk top 0.4, about 6.2 long) --------------------------------------------------
		local armLen = 6.2
		local arm = CFrame.new(-101.4 + armLen / 2, 0.4 + 7.2 + 0.8, -22.3)
		local armSize = Vector3.new(armLen, 1.6, 0.3)
		local w1, why1 = R.wants(arm, armSize, Vector3.new(-99, 7.9, -24.3), Vector3.new(-99, 5.8, -14.5), false)
		check("QB2's pose (camera 1.97 behind the arm) wants the fade, by the near rule", w1 and why1 == "near", why1)
		local w2, why2 = R.wants(arm, armSize, Vector3.new(-99, 8.76, -24.04), Vector3.new(-99, 5.75, -14.5), false)
		check("ST3's pose (camera 1.6 behind the arm) wants the fade, by the near rule", w2 and why2 == "near", why2)
		local w2b = R.wants(arm, armSize, Vector3.new(-99, 8.76, -24.04), nil, false)
		check("the near rule alone (no head known) still fades at ST3's pose", w2b)
		local w3 = R.wants(arm, armSize, Vector3.new(-99, 7.0, -30), Vector3.new(-92, 5.8, -22), false)
		check("6+ studs off with the head beside the arm: no fade", not w3)
		local w4, why4 = R.wants(arm, armSize, Vector3.new(-98, 8.6, -30), Vector3.new(-98, 7.9, -14), false)
		check("the arm between a far camera and the head: fade (between)", w4 and why4 == "between", why4)

		-- 3. hysteresis and hold ----------------------------------------------------------------------------------------
		local mid = (C.NEAR_ENTER + C.NEAR_LEAVE) / 2
		local camMid = Vector3.new(0, 8, 0.15 + mid)
		check("between the margins: a faded unit stays wanted", (R.wants(cf, size, camMid, nil, true)))
		check("between the margins: an unfaded unit is not started", not (R.wants(cf, size, camMid, nil, false)))
		check("beyond NEAR_LEAVE: let go", not (R.wants(cf, size, Vector3.new(0, 8, 0.15 + C.NEAR_LEAVE + 0.1), nil, true)))
		local segMid = (C.SEG_ENTER + C.SEG_LEAVE) / 2
		local a, b = Vector3.new(3 + segMid, 8, 20), Vector3.new(3 + segMid, 8, -20)
		check("segment margins: faded stays, unfaded does not start", R.wants(cf, size, a, b, true) and not R.wants(cf, size, a, b, false))
		check("hold: wanted -> 1", R.target(true, 10, 10) == 1)
		check("hold: within HOLD after the last wanted moment -> 1", R.target(false, 10 + C.HOLD * 0.5, 10) == 1)
		check("hold: after HOLD -> 0", R.target(false, 10 + C.HOLD + 0.01, 10) == 0)
		check("hold: never wanted -> 0", R.target(false, 10, nil) == 0)

		-- 4. the curve ---------------------------------------------------------------------------------------------------
		check("SeeThrough's numbers: FADE_TO 0.95, FADE_TIME 0.25", C.FADE_TO == 0.95 and C.FADE_TIME == 0.25)
		check("value(k, 0) = k", R.value(0, 0) == 0 and R.value(0.3, 0) == 0.3)
		check("value(0, 1) = FADE_TO; value(0.4, 1) = 0.4 + 0.6 * FADE_TO", math.abs(R.value(0, 1) - C.FADE_TO) < 1e-9
			and math.abs(R.value(0.4, 1) - (0.4 + 0.6 * C.FADE_TO)) < 1e-9)
		local mono, prev = true, -1
		for i = 0, 20 do
			local v = R.value(0, i / 20)
			if v < prev then
				mono = false
			end
			prev = v
		end
		check("the curve is monotone and quad-out (half way past half)", mono and R.ease(0.5) > 0.5)

		-- 5. stems -------------------------------------------------------------------------------------------------------
		check("stem: StreetSign_Board -> StreetSign", R.stem("StreetSign_Board") == "StreetSign")
		check("stem: StreetSign2_Board -> StreetSign2", R.stem("StreetSign2_Board") == "StreetSign2")
		check("stem: an arm keeps its name (its _Tip follows)", R.stem("Fingerpost_LeftN_TownBoard") == "Fingerpost_LeftN_TownBoard")

		-- 6. a sidewalk walk past the arm: the follow camera 9 studs behind and 3 above a head walking east at z -19.5
		local changes, faded, lastWanted, onAt = 0, false, nil, {}
		local t = 0
		for x = -130, -70, 0.5 do
			t += 0.15
			local head = Vector3.new(x, 5.9, -19.5)
			local cam = head + Vector3.new(-9, 3, 0)
			local wv = R.wants(arm, armSize, cam, head, faded)
			if wv then
				lastWanted = t
			end
			local now = R.target(wv, t, lastWanted) == 1
			if now ~= faded then
				changes += 1
				table.insert(onAt, string.format("%s@%.1f", if now then "on" else "off", x))
				faded = now
			end
		end
		check("walk along the north sidewalk past the arm: at most one fade on and one off", changes <= 2, table.concat(onAt, " "))

		-- 7. fix round 2 (RE1 SF2 / SF3): the fallback groups ------------------------------------------------------------
		local sib = { Fingerpost_LeftN = true }
		local function has(n)
			return sib[n] == true
		end
		check("group: an arm joins its post (Fingerpost_LeftN_TownBoard -> Fingerpost_LeftN)", R.group("Fingerpost_LeftN_TownBoard", has) == "Fingerpost_LeftN")
		check("group: a blade board -> its stem (StreetSign_Board -> StreetSign)", R.group("StreetSign_Board", has) == "StreetSign")
		check("group: no sibling, no _Board -> the name itself", R.group("Odd_Sign", has) == "Odd_Sign")
		check("member: the post, its arms and tips are in the group", R.member("Fingerpost_LeftN", "Fingerpost_LeftN")
			and R.member("Fingerpost_LeftN_EggShop_Tip", "Fingerpost_LeftN") and R.member("Fingerpost_LeftN_Park", "Fingerpost_LeftN"))
		check("member: never a collider, never the other side's post (LeftS) or blade 2 for blade 1", not R.member("Fingerpost_LeftN_Collider", "Fingerpost_LeftN")
			and not R.member("Fingerpost_LeftS_Park", "Fingerpost_LeftN") and not R.member("StreetSign2_Board", "StreetSign"))

		-- 8. fix round 2 (RE1 SF1): ownership. Plain tables stand for the parts (`Parent` set = still there)
		local O = SF.own
		check("the ownership part is exported (SignFade.own)", type(O) == "table" and type(O.write) == "function")
		local FT = C.FADE_TO
		local function newPart()
			return { Parent = true, LocalTransparencyModifier = 0 }
		end
		-- 8a. RE1's repro: faded -> the stage saves our value and writes 1 -> the unit ends -> the stage writes back
		do
			local st, vals, p = O.new(), {}, newPart()
			O.write(st, vals, p, "LocalTransparencyModifier", 1)
			check("8a fade: the part reads FADE_TO", math.abs(p.LocalTransparencyModifier - FT) < 1e-9)
			local saved = p.LocalTransparencyModifier -- HatchSequence stage: saved once ...
			p.LocalTransparencyModifier = 1 -- ... and set 1
			check("8a a foreign value is skipped, not fought", O.write(st, vals, p, "LocalTransparencyModifier", 0.5) == "foreign" and p.LocalTransparencyModifier == 1)
			local _, pended = O.release(st, vals)
			check("8a the unit ends while the stage holds it: one value pending, the stage's 1 untouched", pended == 1 and p.LocalTransparencyModifier == 1)
			check("8a walk while still held: nothing written", (O.walk(st)) == 0 and p.LocalTransparencyModifier == 1)
			p.LocalTransparencyModifier = saved -- the stage releases: writes back our faded value
			local restored = O.walk(st)
			check("8a the stage gives our value back -> the next walk restores the real value 0 (BEFORE the fix it stayed 0.95)", restored == 1 and p.LocalTransparencyModifier == 0)
			check("8a the pending list is empty afterwards", next(st.pending) == nil)
		end
		-- 8b. the value comes back while the unit is still faded: the record resumes
		do
			local st, vals, p = O.new(), {}, newPart()
			O.write(st, vals, p, "LocalTransparencyModifier", 1)
			local w = p.LocalTransparencyModifier
			p.LocalTransparencyModifier = 1
			O.write(st, vals, p, "LocalTransparencyModifier", 1)
			p.LocalTransparencyModifier = w
			check("8b back while faded: the record writes again", O.write(st, vals, p, "LocalTransparencyModifier", 0.5) == "write")
			O.write(st, vals, p, "LocalTransparencyModifier", 0)
			local restored = O.release(st, vals)
			check("8b and ends at the real value 0", restored == 1 and p.LocalTransparencyModifier == 0 and next(st.pending) == nil)
		end
		-- 8c. a NEW fade meets a pending value: it takes it over with the real k (never k = our old faded value)
		do
			local st, p = O.new(), newPart()
			local v1 = {}
			O.write(st, v1, p, "LocalTransparencyModifier", 1)
			local w = p.LocalTransparencyModifier
			p.LocalTransparencyModifier = 1
			O.release(st, v1)
			p.LocalTransparencyModifier = w -- given back before any walk
			local v2 = {}
			O.write(st, v2, p, "LocalTransparencyModifier", 1)
			O.write(st, v2, p, "LocalTransparencyModifier", 0)
			O.release(st, v2)
			check("8c a second fade over a pending value ends at the real 0, not at 0.95", p.LocalTransparencyModifier == 0 and next(st.pending) == nil)
		end
		-- 8d. the other way round: another writer saved 0 BEFORE our fade and writes 0 back while we are faded
		do
			local st, vals, p = O.new(), {}, newPart()
			O.write(st, vals, p, "LocalTransparencyModifier", 1)
			p.LocalTransparencyModifier = 0 -- the other writer restores its own (pre-fade) value
			O.write(st, vals, p, "LocalTransparencyModifier", 0)
			O.release(st, vals)
			check("8d the part stays at the other writer's 0 (never pushed back to our 0.95)", p.LocalTransparencyModifier == 0)
		end
		-- 8e. a part that left the world is dropped from the pending list; a value hidden at 1 is never touched
		do
			local st, vals, p, h = O.new(), {}, newPart(), { Parent = true, LocalTransparencyModifier = 1 }
			O.write(st, vals, p, "LocalTransparencyModifier", 1)
			check("8e a value already at 1 is never touched", O.write(st, vals, h, "LocalTransparencyModifier", 1) == "hidden" and h.LocalTransparencyModifier == 1)
			p.LocalTransparencyModifier = 1
			O.release(st, vals)
			p.Parent = nil
			O.walk(st)
			check("8e a pending part that left is dropped", next(st.pending) == nil)
		end
		-- 8g. fix round 3 (RE1 RR-1): the OTHER writer first, at a partial value (the hatch stage ghosts the sign at 0.3),
		-- then our fade, then theirs again (0.4), then they give back their own original 0: the next fade must fade
		do
			local st, p = O.new(), newPart()
			p.LocalTransparencyModifier = 0.3 -- the stage first (saved 0)
			local v1 = {}
			O.write(st, v1, p, "LocalTransparencyModifier", 1) -- ours: k learned as 0.3 (unavoidable: it is what reads)
			p.LocalTransparencyModifier = 0.4 -- the stage again
			O.release(st, v1) -- the unit ends while the stage holds it: pending {k 0.3, w}
			p.LocalTransparencyModifier = 0 -- the stage releases: its saved original
			O.walk(st)
			check("8g the stage's own original stays (never pushed to the learned 0.3)", p.LocalTransparencyModifier == 0)
			local v2 = {}
			local r = O.write(st, v2, p, "LocalTransparencyModifier", 1)
			check("8g the NEXT fade fades (the stale pending entry is dropped, a fresh record from 0)", r == "write" and math.abs(p.LocalTransparencyModifier - FT) < 1e-9, p.LocalTransparencyModifier)
			O.write(st, v2, p, "LocalTransparencyModifier", 0)
			O.release(st, v2)
			check("8g and ends at the true 0 with nothing pending", p.LocalTransparencyModifier == 0 and next(st.pending) == nil)
		end
		-- 8h. a pending value still held at 1 by the other writer is taken over (it will give our w back)
		do
			local st, p = O.new(), newPart()
			local v1 = {}
			O.write(st, v1, p, "LocalTransparencyModifier", 1)
			local w = p.LocalTransparencyModifier
			p.LocalTransparencyModifier = 1
			O.release(st, v1)
			local v2 = {}
			check("8h held at 1: the new record takes the entry over (foreign until given back)", O.write(st, v2, p, "LocalTransparencyModifier", 1) == "foreign")
			p.LocalTransparencyModifier = w
			O.write(st, v2, p, "LocalTransparencyModifier", 0)
			O.release(st, v2)
			check("8h ends at the real 0 once given back", p.LocalTransparencyModifier == 0)
		end
		-- 8f. a gui value (TextTransparency) follows the same rules
		do
			local st, vals, t = O.new(), {}, { Parent = true, TextTransparency = 0 }
			O.write(st, vals, t, "TextTransparency", 1)
			t.TextTransparency = 0.5
			O.release(st, vals)
			t.TextTransparency = FT
			O.walk(st)
			check("8f a gui value given back is restored too", t.TextTransparency == 0)
		end
	end)
	if not ok then
		check("SignFadeSpec ran without error", false, err)
	end
	return { passed = passed, failed = failed, lines = lines }
end
