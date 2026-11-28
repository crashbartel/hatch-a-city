--!nonstrict
-- M10 timed events (owner A25; sections 1-2 adopted from A26's draft, docs/m10/drafts/A26_events_shared.diff / A26_specs.diff,
-- rulings R-X1 / R-X2). Usage: require(EventsSpec)(sharedModulesByName) -> { passed, failed, lines }; run automatically
-- by studio/RunTests.luau (any *Spec in ServerStorage.HAC_Tests).
--   1. Events.active window maths: before / at start / inside / last second / at stop / after, two windows and the gap,
--      bad windows ignored, unknown names off, no Tuning off, Studio override on / off / cleared.
--   2. Events.changes = the server's publish step (Game refreshEvents writes exactly these): start, repeat start (no-op),
--      end, repeat end (no-op), a second window later, override start / end / repeat (no-op).
--   3. M11 (B11): the live Tuning.EVENTS (snowfall open-ended, christmas = "snowfall", no dates), the publish step for
--      both names, the alias under every override combination with the snowfall line live / {} / removed (stubs), and
--      string entries never read as window lists.
-- A26 appends its snowfall section (no profile change, fixture snow_event) after these.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Events = Shared.Events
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
	if Events == nil then
		check("Shared.Events is loaded", false, "src/shared/Events.luau not synced")
		return { passed = passed, failed = failed, lines = lines }
	end
	local function count(t: any): number
		local n = 0
		for _ in t do
			n += 1
		end
		return n
	end
	local ok, err = pcall(function()
		-- 1. window maths -----------------------------------------------------------------------------------------------
		local T = { EVENTS = { snowfall = { { 1000, 2000 }, { 5000, 6000 } }, empty = {}, broken = { { "a", 9 }, 7, { 3000 } } } }
		Events.override = {}
		check("before the first window: off", not Events.active("snowfall", 999, T))
		check("at start (inclusive): on", Events.active("snowfall", 1000, T))
		check("inside: on", Events.active("snowfall", 1500, T))
		check("last second: on", Events.active("snowfall", 1999, T))
		check("at stop (exclusive): off", not Events.active("snowfall", 2000, T))
		check("between the windows: off", not Events.active("snowfall", 3500, T))
		check("second window: on", Events.active("snowfall", 5000, T) and Events.active("snowfall", 5999.5, T))
		check("after the last window: off", not Events.active("snowfall", 6000, T))
		check("empty list: off", not Events.active("empty", 1500, T))
		check("malformed windows are ignored", not Events.active("broken", 3000, T) and not Events.active("broken", 5, T))
		check("unknown event: off", not Events.active("nope", 1500, T))
		check("no Tuning / no EVENTS: off", not Events.active("snowfall", 1500, nil) and not Events.active("snowfall", 1500, {}))
		check("a non-number time: off", not Events.active("snowfall", nil :: any, T))
		Events.override.snowfall = true
		check("override true outside a window: on", Events.active("snowfall", 3500, T))
		Events.override.snowfall = false
		check("override false inside a window: off", not Events.active("snowfall", 1500, T))
		Events.override.snowfall = nil
		check("override cleared: windows again", Events.active("snowfall", 1500, T) and not Events.active("snowfall", 3500, T))

		-- 2. publish step ---------------------------------------------------------------------------------------------
		local pub: { [string]: boolean } = {}
		local writes = 0
		local function step(now: number, tuning: any?): { [string]: boolean }
			local c = Events.changes(pub, now, tuning or T)
			for name, on in c do
				pub[name] = on
				writes += 1
			end
			return c
		end
		check("before: nothing to publish", count(step(500)) == 0)
		local c1 = step(1000)
		check("start: snowfall -> true, once", c1.snowfall == true and count(c1) == 1)
		check("repeat start (still inside): no-op", count(step(1001)) == 0 and count(step(1999)) == 0)
		local c2 = step(2000)
		check("end: snowfall -> false", c2.snowfall == false and count(c2) == 1)
		check("repeat end: no-op", count(step(2001)) == 0 and count(step(4999)) == 0)
		local c3 = step(5000)
		check("a second window later: on again", c3.snowfall == true)
		step(6000)
		check("second end: off; 4 writes in all", pub.snowfall == false and writes == 4, writes)
		Events.override.snowfall = true
		check("override start: on", step(7000).snowfall == true)
		check("override repeat start: no-op", count(step(7001)) == 0)
		Events.override.snowfall = false
		check("override end: off", step(7002).snowfall == false)
		check("override repeat end: no-op", count(step(7003)) == 0)
		Events.override.snowfall = nil
		check("override cleared outside a window: no-op", count(step(7004)) == 0)

		-- 3. M11 (B11, owner R11-1): open-ended snow, the egg an alias of it. No date in here: "off" comes from stub Tunings
		-- (the snowfall line removed / set to {}) and from Events.override, restored at the end.
		local LT = Shared.Tuning
		check("live: snowfall = { { 0, math.huge } } (the owner's switch)", type(LT.EVENTS.snowfall) == "table" and #LT.EVENTS.snowfall == 1
			and LT.EVENTS.snowfall[1][1] == 0 and LT.EVENTS.snowfall[1][2] == math.huge)
		check("live: christmas = \"snowfall\" (an alias, never its own windows)", LT.EVENTS.christmas == "snowfall")
		Events.override = {}
		for _, t in { 0, 1794787200, 1799107200, 4102444800, 9e15 } do
			check("live: snowing and christmas on at t = " .. t, Events.active("snowfall", t, LT) and Events.active("christmas", t, LT))
		end
		pub, writes = {}, 0
		local first = step(1794787200, LT)
		check("live publish: both names on in the first step", first.snowfall == true and first.christmas == true and count(first) == 2)
		check("live publish: no later write (a year of 5 s ticks sampled)", (function()
			for t = 1794787205, 1794787205 + 365 * 86400, 86400 / 7 do
				if count(step(t, LT)) ~= 0 then
					return false
				end
			end
			return writes == 2
		end)(), writes)
		Events.override.snowfall = false
		local off = step(1794787300, LT)
		check("override snowfall false: snowfall AND christmas off in one step", off.snowfall == false and off.christmas == false and count(off) == 2)
		Events.override.snowfall = nil
		local back = step(1794787305, LT)
		check("override cleared: both back on in one step", back.snowfall == true and back.christmas == true and count(back) == 2)
		-- alias equality: every override combination x {live, snowfall {}, snowfall removed}
		local OFF = { EVENTS = { snowfall = {}, christmas = "snowfall" } }
		local GONE = { EVENTS = { christmas = "snowfall" } }
		local combos = 0
		for _, tc in { { LT, true, "live" }, { OFF, false, "snowfall {}" }, { GONE, false, "snowfall removed" } } do
			for _, so in { true, false, "nil" } do
				for _, co in { true, false, "nil" } do
					Events.override = {}
					if so ~= "nil" then
						Events.override.snowfall = so
					end
					if co ~= "nil" then
						Events.override.christmas = co
					end
					local s0 = if so == "nil" then tc[2] else so
					local c0 = if co == "nil" then s0 else co
					local sa, ca = Events.active("snowfall", 1794787200, tc[1]), Events.active("christmas", 1794787200, tc[1])
					local cp = Events.changes({}, 1794787200, tc[1])
					local ok = sa == s0 and ca == c0 and (cp.christmas == true) == c0
					if co == "nil" then
						ok = ok and ca == sa -- the alias equals its target whenever the alias itself is not overridden
					end
					combos += 1
					check(`alias ({tc[3]}; snowfall override {tostring(so)}, christmas override {tostring(co)})`, ok, `{sa} {ca}`)
				end
			end
		end
		Events.override = {}
		check("27 alias combinations checked", combos == 27, combos)
		-- a string entry is never read as a window list (one level, no loops, no errors)
		local A = { EVENTS = { a = "b", b = "c", c = { { 0, 10 } }, self = "self", dangling = "nope" } }
		check("alias of an alias: off (one level only)", not Events.active("a", 5, A) and Events.active("b", 5, A))
		check("self alias / alias to an unknown name: off", not Events.active("self", 5, A) and not Events.active("dangling", 5, A))
		local ch = Events.changes({}, 5, A)
		check("changes over string entries: only real changes, no error", ch.b == true and ch.c == true and ch.a == nil and ch.self == nil, count(ch))
	end)
	Events.override = {}
	check("EventsSpec ran (override reset)", ok, err)
	return { passed = passed, failed = failed, lines = lines }
end
