--!nonstrict
-- M11 B10 day-night cycle (src/shared/DayNight.luau, Tuning.DAYNIGHT). Usage: require(DayNightSpec)(sharedModulesByName)
-- -> { passed, failed, lines }; run automatically by studio/RunTests.luau (any *Spec in ServerStorage.HAC_Tests).
--   1. Tuning.DAYNIGHT: 720 s cycle, 480 day, night 18:00 -> 06:30 (the owner's 8 + 4 minutes).
--   2. clockAt: endpoints, wrap, monotonic inside each segment, continuity (no step larger than one second's worth,
--      except the 24 -> 0 wrap), exactly one third of the sampled seconds are night, isNight flips at p = 480 and p = 0.
--   3. look: day returns the input exactly, night values stay within the stated bounds, blends move one way only.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local DayNight, Tuning = Shared.DayNight, Shared.Tuning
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
	if DayNight == nil or Tuning == nil then
		check("Shared.DayNight and Shared.Tuning are loaded", false, "src/shared/DayNight.luau not synced")
		return { passed = passed, failed = failed, lines = lines }
	end
	local ok, err = pcall(function()
		-- 1. tuning ------------------------------------------------------------------------------------------------------
		local T = Tuning.DAYNIGHT
		check("Tuning.DAYNIGHT = 720 / 480 / 18 / 6.5",
			T and T.cycle == 720 and T.day == 480 and T.nightFrom == 18 and T.nightTo == 6.5)
		local function near(a: number, b: number, eps: number?): boolean
			return math.abs(a - b) <= (eps or 1e-9)
		end
		-- 2. clock -------------------------------------------------------------------------------------------------------
		local E = 1797206400 -- any epoch: a multiple of 720 (phase 0)
		check("epoch is phase 0", E % 720 == 0)
		check("p = 0 -> 06:30", near(DayNight.clockAt(E, T), 6.5), DayNight.clockAt(E, T))
		check("p = 240 -> 12:15 (mid day)", near(DayNight.clockAt(E + 240, T), 12.25), DayNight.clockAt(E + 240, T))
		check("p = 480 -> 18:00", near(DayNight.clockAt(E + 480, T), 18), DayNight.clockAt(E + 480, T))
		check("p = 600 -> 00:15", near(DayNight.clockAt(E + 600, T), 0.25), DayNight.clockAt(E + 600, T))
		check("p = 720 wraps to 06:30", near(DayNight.clockAt(E + 720, T), 6.5), DayNight.clockAt(E + 720, T))
		check("p = 719.999 just before 06:30", DayNight.clockAt(E + 719.999, T) < 6.5 and DayNight.clockAt(E + 719.999, T) > 6.49)
		check("a fractional server time works", near(DayNight.clockAt(E + 0.5, T), 6.5 + 11.5 / 960))
		check("clock is always in [0, 24)", (function()
			for s = 0, 1440, 0.25 do
				local h = DayNight.clockAt(E + s, T)
				if h < 0 or h >= 24 then
					return false
				end
			end
			return true
		end)())
		local dayStep, nightStep = 11.5 / 480, 12.5 / 240 -- clock hours per real second
		local mono, cont, wraps, nights, flipsAt = true, true, 0, 0, {}
		local prevH, prevN = DayNight.clockAt(E - 1, T), DayNight.isNight(DayNight.clockAt(E - 1, T), T)
		for s = 0, 719 do
			local h = DayNight.clockAt(E + s, T)
			local n = DayNight.isNight(h, T)
			if n then
				nights += 1
			end
			if n ~= prevN then
				table.insert(flipsAt, s)
			end
			local d = h - prevH
			if d < -12 then
				wraps += 1
				d += 24
			end
			if d <= 0 then
				mono = false
			end
			if d > nightStep + 1e-9 then
				cont = false
			end
			prevH, prevN = h, n
		end
		check("monotonic inside each segment (every second moves forward)", mono)
		check("continuity: no step larger than one night second, wraps only at midnight", cont and wraps == 1, wraps)
		check("exactly one third of the 720 sampled seconds are night", nights == 240, nights)
		check("isNight flips exactly at p = 0 and p = 480", #flipsAt == 2 and flipsAt[1] == 0 and flipsAt[2] == 480,
			table.concat(flipsAt, ","))
		check("isNight just before / at dusk", not DayNight.isNight(DayNight.clockAt(E + 479.99, T), T)
			and DayNight.isNight(DayNight.clockAt(E + 480, T), T))
		check("isNight just before / at dawn", DayNight.isNight(DayNight.clockAt(E + 719.99, T), T)
			and not DayNight.isNight(DayNight.clockAt(E + 720, T), T))
		check("day rate 11.5 h in 480 s, night rate 12.5 h in 240 s",
			near(DayNight.clockAt(E + 101, T) - DayNight.clockAt(E + 100, T), dayStep)
				and near((DayNight.clockAt(E + 541, T) - DayNight.clockAt(E + 540, T)) % 24, nightStep))
		check("isNight edges: 18 night, 6.5 day, 17.999 day, 6.499 night", DayNight.isNight(18, T)
			and not DayNight.isNight(6.5, T) and not DayNight.isNight(17.999, T) and DayNight.isNight(6.499, T))
		-- 3. look --------------------------------------------------------------------------------------------------------
		local day = { Brightness = 3, OutdoorAmbient = Color3.fromRGB(70, 70, 70), Ambient = Color3.fromRGB(70, 70, 70),
			ColorShift_Top = Color3.new(0, 0, 0), Untouched = 7 }
		local function same(a, b)
			for k, v in a do
				if b[k] ~= v then
					return false, k
				end
			end
			return true
		end
		local allDay = true
		for _, h in { 7.5, 9, 12, 14.5, 16, 17 } do
			local v, w, warm = DayNight.look(h, T, day)
			if not (same(day, v) and same(v, day) and w == 0 and warm == 0) then
				allDay = false
			end
		end
		check("day (07:30 .. 17:00): look returns the input exactly", allDay)
		check("look never edits its input", day.OutdoorAmbient == Color3.fromRGB(70, 70, 70) and day.Untouched == 7)
		local N = DayNight.NIGHT
		local deep = true
		for _, h in { 20, 21, 0, 0.5, 3, 4.5 } do
			local v, w, warm = DayNight.look(h, T, day)
			if not (w == 1 and warm == 0 and same(N, v) and v.Untouched == 7) then
				deep = false
			end
		end
		check("deep night (20:00 .. 04:30): exactly the NIGHT values", deep)
		local function lum(c: Color3): number
			return 0.2126 * c.R + 0.7152 * c.G + 0.0722 * c.B
		end
		check("night floor is blue-tinted (B > G > R) and readable: OutdoorAmbient luminance 0.3 .. 0.55",
			N.OutdoorAmbient.B > N.OutdoorAmbient.G and N.OutdoorAmbient.G > N.OutdoorAmbient.R
				and lum(N.OutdoorAmbient) >= 0.3 and lum(N.OutdoorAmbient) <= 0.55, lum(N.OutdoorAmbient))
		check("night Brightness 0.3 .. 1 (moonlight tamed, never black)", N.Brightness >= 0.3 and N.Brightness <= 1, N.Brightness)
		check("night Ambient <= OutdoorAmbient per channel (no indoor leak)", N.Ambient.R <= N.OutdoorAmbient.R
			and N.Ambient.G <= N.OutdoorAmbient.G and N.Ambient.B <= N.OutdoorAmbient.B)
		local shoulderOk, peak = true, 0
		for s = -40, 40 do
			local _, w, warm = DayNight.look(DayNight.clockAt(E + 480 + s, T), T, day)
			local _, w2, warm2 = DayNight.look(DayNight.clockAt(E + 720 - s, T), T, day)
			if w < 0 or w > 1 or warm < 0 or warm > DayNight.WARM_MIX + 1e-9 or math.abs(w - w2) > 1e-6
				or math.abs(warm - warm2) > 1e-6 then
				shoulderOk = false
			end
			if math.abs(s) >= 2 * DayNight.SHOULDER and warm > 0 then
				shoulderOk = false
			end
			peak = math.max(peak, warm)
		end
		check("dusk and dawn blend alike, weights in bounds, warm only within 30 s of the boundary", shoulderOk)
		check("warm tint peaks at the boundary", near(peak, DayNight.WARM_MIX, 1e-6), peak)
		local up = true
		local last = -1
		for s = -20, 20 do
			local _, w = DayNight.look(DayNight.clockAt(E + 480 + s, T), T, day)
			if w < last then
				up = false
			end
			last = w
		end
		check("dusk: night weight never goes back", up and last == 1)
	end)
	-- 4. M11 B13 window pulse timing (DayNight.pulseLevel, World.windowPulse) ------------------------------------------
	local ok4, err4 = pcall(function()
		local L = DayNight.pulseLevel
		local function near(a: number, b: number): boolean
			return math.abs(a - b) <= 1e-6
		end
		local W = { kind = "wave", t0 = 3.45, t1 = 4.30, t2 = 5.25 } -- Mythic (schema 3.10)
		check("pulse: legs are >= 0.15 s", DayNight.PULSE_UP >= 0.15 and DayNight.PULSE_DOWN >= 0.15)
		check("wave: nothing before t0, the nearest window is fully up 0.25 s after t0",
			L(W, 0, 40, 3.44) == 0 and near((L(W, 0, 40, 3.70)), 1) and L(W, 0, 40, 3.55) > 0)
		local l0, over0 = L(W, 0, 40, 5.251)
		check("wave: the nearest window is back to 0 and over at t2", near(l0, 0) and over0)
		check("wave: the farthest window starts at t1 and is over by t1 + 0.6",
			L(W, 40, 40, 4.29) == 0 and near((L(W, 40, 40, 4.55)), 1) and select(2, L(W, 40, 40, 4.901)))
		check("wave: halfway out the front reaches d = 20 at 3.875", L(W, 20, 40, 3.87) == 0 and L(W, 20, 40, 3.90) > 0)
		check("wave: d beyond dmax is clamped, dmax 0 gives no NaN",
			L(W, 60, 40, 4.4) == L(W, 40, 40, 4.4) and L(W, 0, 0, 3.6) == L(W, 0, 0, 3.6))
		-- every window: level in [0, 1], rises once then falls once (one flash per window), never a rise faster than 0.15 s
		local shape = true
		for d = 0, 40, 5 do
			local last, falling, firstUp, full = 0, false, nil, nil
			for i = 0, 300 do
				local s = 3.3 + i * 0.01
				local l = L(W, d, 40, s)
				if l < 0 or l > 1 or (falling and l > last + 1e-9) then
					shape = false
				end
				if l < last - 1e-9 then
					falling = true
				end
				if l > 0 and not firstUp then
					firstUp = s
				end
				if l >= 0.999 and not full then
					full = s
				end
				last = l
			end
			if not (firstUp and full and full - firstUp >= 0.15 - 0.011 and last == 0) then
				shape = false
			end
		end
		check("wave: every distance rises once (>= 0.15 s) and falls once, within [0, 1], ends at 0", shape)
		local F = { kind = "flare", t = 4.21, ramp = 0.2, hold = 0.59, fade = 0.8 } -- Celestial (schema 3.10)
		check("flare: 0 at t, full after ramp, still full at the end of hold, 0 and over after fade",
			L(F, 5, 40, 4.21) == 0 and near((L(F, 5, 40, 4.41)), 1) and near((L(F, 30, 40, 5.0)), 1)
				and near((L(F, 30, 40, 5.801)), 0) and select(2, L(F, 30, 40, 5.801)) and not select(2, L(F, 30, 40, 5.7)))
		check("flare: the same level at every distance", L(F, 0, 40, 4.3) == L(F, 40, 40, 4.3))
		local G = { kind = "flare", t = 1, ramp = 0.02, hold = 0.1, fade = 0.01 }
		check("flare: a ramp or fade under 0.15 s is stretched to 0.15 s",
			L(G, 0, 1, 1.14) < 1 and near((L(G, 0, 1, 1.151)), 1) and not select(2, L(G, 0, 1, 1.39)) and select(2, L(G, 0, 1, 1.401)))
	end)
	check("DayNightSpec section 4 ran", ok4, err4)
	check("DayNightSpec ran", ok, err)
	return { passed = passed, failed = failed, lines = lines }
end
