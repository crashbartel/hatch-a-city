--!nonstrict
-- M10 A26 (docs/m10/A26_snowfall_plan.md, ruling R-X2): the snowfall is cosmetic. Usage: require(SnowfallSpec)(Shared)
-- -> { passed, failed, lines }; run automatically by studio/RunTests.luau (any *Spec in ServerStorage.HAC_Tests).
--   1. No profile change: fixture snow_event runs the same Place / Move / Store / income script twice, once with the
--      snowfall switched on and off between the steps (start, repeat start, end, repeat end, second start: through
--      Shared.Events.override, A25's module) and once without. Replies, the whole profile (deep-equal), wallet, lifetime
--      coins, City XP / level, and a reconnect (Rules.onLoad) in the middle of the event are identical, no event field
--      appears, and items keep {id, x, z, r, cx?, cz?, rot?}. Rules never reads the event: this keeps it so.
--   2. Publish step: Events.changes for the snowfall is one write on start, none on a repeated start, one on end,
--      none on a repeated end.
--   3. Eligibility table vs the place: every id in World's SNOW.ids (read from the World module's Source) is a known
--      building whose Assets model has what the swap needs: a Base SpecialMesh textured with a *_palette.png
--      (themed), or a part named roof* (classic). The PNG side (only roof columns repainted, every eligible building's
--      roof faces land in them) is tools/snow_palettes.py --check (Python, outside Studio).
-- Needs Shared.Events (A25), Shared.Tuning, Shared.Buildings; sections 1 and 3 also ServerScriptService.HAC.Rules /
-- .Fixtures and ReplicatedStorage.HAC.Client.World / Assets (a NOTE line and no checks when one is missing).

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Events, Tuning, Buildings = Shared.Events, Shared.Tuning, Shared.Buildings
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
	if Events == nil or type(Events.override) ~= "table" or type(Events.changes) ~= "function" then
		check("Shared.Events (A25) with override / changes is loaded", false, "src/shared/Events.luau missing or other shape")
		return { passed = passed, failed = failed, lines = lines }
	end
	local saved = Events.override.snowfall

	-- 2. publish step -------------------------------------------------------------------------------------------------
	local pub = { snowfall = false }
	local function step(on: boolean?): number
		Events.override.snowfall = on
		local c = Events.changes(pub, 0, Tuning)
		for name, v in c do
			pub[name] = v
		end
		return if c.snowfall ~= nil then 1 else 0
	end
	check("snowfall start publishes once", step(true) == 1 and pub.snowfall == true)
	check("repeat start publishes nothing", step(true) == 0)
	check("end publishes once", step(false) == 1 and pub.snowfall == false)
	check("repeat end publishes nothing", step(false) == 0)
	Events.override.snowfall = saved

	-- 1. no profile change --------------------------------------------------------------------------------------------
	local SSS = game:GetService("ServerScriptService")
	local okR, Rules = pcall(function()
		return require(SSS:WaitForChild("HAC", 2):WaitForChild("Rules", 2) :: any)
	end)
	local okF, Fixtures = pcall(function()
		return require(SSS:WaitForChild("HAC", 2):WaitForChild("Fixtures", 2) :: any)
	end)
	if not (okR and type(Rules) == "table" and okF and type(Fixtures) == "table" and Fixtures.saves.snow_event) then
		table.insert(lines, "NOTE Rules / Fixtures.snow_event not loadable: section 1 skipped")
	else
		Rules.init(Shared)
		local function dc(v: any): any
			if type(v) ~= "table" then
				return v
			end
			local o = {}
			for k, x in v do
				o[k] = dc(x)
			end
			return o
		end
		local function diff(a: any, b: any, path: string): string?
			if type(a) ~= type(b) then
				return path .. ": " .. type(a) .. " vs " .. type(b)
			end
			if type(a) ~= "table" then
				return if a == b then nil else path .. ": " .. tostring(a) .. " vs " .. tostring(b)
			end
			for k, v in a do
				local d = diff(v, b[k], path .. "." .. tostring(k))
				if d then
					return d
				end
			end
			for k in b do
				if a[k] == nil then
					return path .. "." .. tostring(k) .. ": only on the right"
				end
			end
			return nil
		end
		local S = 100000
		local function run(withEvent: boolean): (any, any, string)
			local uid = 0
			local function ctx(now: number): any
				return { now = now, rand = function(): number
					return 0.5
				end, newUid = function(): string
					uid += 1
					return "sn" .. uid
				end, online = true, extra = { visitTargets = {}, online = true } }
			end
			local function toggle(on: boolean?)
				if withEvent then
					Events.override.snowfall = on
					Events.changes({}, S, Tuning) -- the server's publish step; it never sees a profile
				end
			end
			local p = Fixtures.saves.snow_event(S - 200)
			Rules.onLoad(p, S, ctx(S))
			toggle(true) -- start
			Rules.catchUp(p, S + 60, ctx(S + 60))
			toggle(true) -- repeat start
			local r1 = Rules.apply(p, "Place", { kind = "building", id = "sb_twin_gable", x = 7, z = 1, r = 0 }, ctx(S + 70))
			local r2 = Rules.apply(p, "Move", { fromX = 4, fromZ = 1, x = 7, z = 3 }, ctx(S + 80))
			local r3 = Rules.apply(p, "Store", { x = 4, z = 4 }, ctx(S + 90))
			toggle(false) -- end
			toggle(false) -- repeat end
			Rules.catchUp(p, S + 300, ctx(S + 300))
			toggle(true) -- second start
			local r4 = Rules.apply(p, "Place", { kind = "building", id = "cy_capsule_flat", x = 7, z = 5, r = 0 }, ctx(S + 310))
			Rules.catchUp(p, S + 600, ctx(S + 600))
			local copy = dc(p) -- reconnect in the middle of the event, 120 s later
			Rules.onLoad(copy, S + 720, ctx(S + 720))
			toggle(saved)
			local log = {}
			for _, r in { r1, r2, r3, r4 } do
				table.insert(log, if r.ok then "ok" else tostring(r.err))
			end
			return p, copy, table.concat(log, ",")
		end
		local cLive, cLoad, cLog = run(false)
		local eLive, eLoad, eLog = run(true)
		check("snow_event: Place, Move, Store, Place succeed without the event", cLog == "ok,ok,ok,ok", cLog)
		check("the same replies with the event", eLog == cLog, eLog)
		local d1 = diff(eLive, cLive, "profile")
		check("start / repeat / end / repeat / second start: profile deep-equal to the no-event run", d1 == nil, d1)
		check("wallet and lifetime coins equal", eLive.coins == cLive.coins and eLive.lifetimeCoins == cLive.lifetimeCoins,
			tostring(eLive.coins) .. " vs " .. tostring(cLive.coins))
		check("City XP and level equal", eLive.city.xp == cLive.city.xp and eLive.city.level == cLive.city.level,
			tostring(eLive.city.xp) .. " vs " .. tostring(cLive.city.xp))
		check("income was earned (the script is not vacuous)", (cLive.coins or 0) > 300, cLive.coins)
		local d2 = diff(eLoad, cLoad, "reloaded")
		check("reconnect mid-event: reloaded profile deep-equal to the no-event reconnect", d2 == nil, d2)
		check("no event field in the profile", eLive.events == nil and eLive.snow == nil and eLive.variants == nil)
		local shapeOk = true
		for _, it in eLive.plot.items do
			for k in it do
				if not (k == "id" or k == "x" or k == "z" or k == "r" or k == "cx" or k == "cz" or k == "rot") then
					shapeOk = false
				end
			end
		end
		check("placed items keep {id, x, z, r, cx?, cz?, rot?} (no variant flag)", shapeOk)
	end

	-- 3. eligibility table vs the place -------------------------------------------------------------------------------
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local worldMod = hac and hac:FindFirstChild("Client") and hac.Client:FindFirstChild("World")
	local assets = hac and hac:FindFirstChild("Assets") and hac.Assets:FindFirstChild("Buildings")
	local okS, src = pcall(function()
		return (worldMod :: any).Source
	end)
	local block = okS and type(src) == "string" and string.match(src, "\n\tids = {(.-)\n\t},")
	if not (block and assets) then
		table.insert(lines, "NOTE World SNOW.ids or Assets.Buildings not readable: section 3 skipped")
	else
		local ids = {}
		for id in string.gmatch(block, "([%w_]+) = true") do
			table.insert(ids, id)
		end
		check("SNOW.ids has 53 entries (47 palette + 6 classic, tools/snow_palettes.py)", #ids == 53, #ids)
		local bad = {}
		for _, id in ids do
			local m = assets:FindFirstChild(id)
			local ok = Buildings.byId[id] ~= nil and m ~= nil
			if ok then
				local textured, roofPart = false, false
				for _, d in m:GetDescendants() do
					if d:IsA("SpecialMesh") and d.Parent and d.Parent.Parent and d.Parent.Parent.Name == "Base"
						and string.find(d.TextureId, "_palette%.png$") then
						textured = true
					elseif d:IsA("BasePart") and string.lower(string.sub(d.Name, 1, 4)) == "roof" then
						roofPart = true
					end
				end
				ok = textured or roofPart
			end
			if not ok then
				table.insert(bad, id)
			end
		end
		check("every SNOW id is a building whose Assets model has a palette-textured Base mesh or a roof part",
			#bad == 0, table.concat(bad, ","))
	end
	return { passed = passed, failed = failed, lines = lines }
end
