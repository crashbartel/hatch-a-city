--!strict
-- Pure tests for ReplicatedStorage.HAC.Shared.Shop. Runs in Studio Edit mode, no services.
-- Usage: require(ShopSpec)(sharedModulesByName) -> { passed, failed, lines }
--        (needs Shared.Shop, Tuning, Config, Eggs; Buildings / Blueprint for the view checks)
--
-- Two kinds of checks:
--  1. MECHANICS (hash, lineup, price, allowance, errors) against T_MECH, a FROZEN tuning table in this file. The hash
--     depends on the row NAME, so the parity numbers below (made with tools/shop_sim.py's own functions on T_MECH: see
--     docs/SHOP_NOTES.md) stay valid whatever the lead does to the live Tuning. A FAIL in a "parity" check means Luau
--     and Python disagree: fix before trusting the notes. Raw hash parity still uses the names Green / Home / Shop: those
--     are only hash INPUTS there (the hash is a pure function of any string).
--  2. THE LIVE LADDER (free-build pass, docs/FREEBUILD_PASS.md section 1) against the live Tuning: rows = SHOP_LADDER,
--     contract key -> egg, Celestial rule, presence vs each row's chance over 10,000 windows, purity, every reachable
--     price <= WALLET_CAP, retired keys refused, migrateKeys. Every expectation is computed FROM Tuning (no price, chance,
--     quantity or step literal), so the lead can replace the placeholder numbers without touching this file.
--
-- applyPurchase on an invalid purchase RAISES (error "Shop.applyPurchase refused: <err>") and leaves the profile unchanged.
-- M10 (A25): the live Tuning also has the SEASONAL row Christmas (event = "christmas", Tuning.EVENTS, src/shared/Events.luau):
-- the live ladder checks treat it as the one row after the ladder that is offered only in event windows; section
-- "M11 Santa's row" (B11; was "M10 seasonal row") proves off (stub Tuning without the snowfall line, or {}) -> never
-- offered, on (live: it always snows) -> offered in every window with vendor "santa", Shop.forVendor, the Studio
-- override and that the other rows' lineups are untouched. No check depends on today's date.
-- M12 (B34): section "M12 B34 vendors" pins the Standard / Premium split and proves a new egg = one catalog entry.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Shop = Shared.Shop
	local LiveTuning: any = Shared.Tuning
	local Config = Shared.Config
	local Eggs = Shared.Eggs
	local Buildings = Shared.Buildings
	local Blueprint = Shared.Blueprint
	local Events = Shared.Events -- M10 (A25)

	local lines: { string } = {}
	local passed, failed = 0, 0

	local function check(name: string, ok: boolean, reason: string?)
		if ok then
			passed += 1
			table.insert(lines, "PASS " .. name)
		else
			failed += 1
			table.insert(lines, "FAIL " .. name .. ": " .. (reason or "assertion false"))
		end
	end

	local function eq(name: string, got: any, want: any)
		check(name, got == want, "got " .. tostring(got) .. ", want " .. tostring(want))
	end

	local function run(name: string, fn: () -> ())
		local ok, err = pcall(fn)
		if not ok then
			check(name .. " (raised)", false, tostring(err))
		end
	end

	local function deepCopy(v: any): any
		if type(v) ~= "table" then
			return v
		end
		local t = {}
		for k, x in v do
			t[k] = deepCopy(x)
		end
		return t
	end

	local function deepEqual(a: any, b: any): boolean
		if type(a) ~= "table" or type(b) ~= "table" then
			return a == b or (a ~= a and b ~= b) -- NaN equals NaN here
		end
		for k, v in a do
			if not deepEqual(v, b[k]) then
				return false
			end
		end
		for k in b do
			if a[k] == nil then
				return false
			end
		end
		return true
	end

	local function raises(fn: () -> ()): (boolean, string)
		local ok, err = pcall(fn)
		return not ok, tostring(err)
	end

	local function keysOf(t: any): string
		local out = {}
		for k in (if type(t) == "table" then t else {}) do
			table.insert(out, tostring(k))
		end
		table.sort(out)
		return table.concat(out, ",")
	end

	-- FROZEN mechanics tuning (parity data below was produced with exactly these rows; never edit without re-running
	-- tools/shop_sim.py on it). Same shape as the old themes-pass table, rows renamed to free-build keys.
	local Tuning: any = {
		SHOP_WINDOW_SECONDS = 300,
		SHOP = {
			Suburban = { egg = "suburban", base = 30, chance = 1.00, qty = { 2, 3 } },
			Contemporary = { egg = "contemporary", base = 90, chance = 0.70, qty = { 1, 2 } },
			Cyberpunk = { egg = "cyberpunk", base = 180, chance = 0.40, qty = { 1, 1 } },
			Victorian = { egg = "victorian", base = 1000, chance = 0.50, qty = { 1, 2 }, step = 2.5, stepsMax = 72 },
			ArtDeco = { egg = "artdeco", base = 1000, chance = 0.50, qty = { 1, 2 }, step = 2.5, stepsMax = 72 },
		},
		PRICE_STEP = 0.12,
		PRICE_STEPS_MAX = 15,
		PRICE_ROUND_TO = 5,
		THEME_PICK_COST = { Common = 5, Rare = 10, Legendary = 25, Mythic = 60, Celestial = 120 },
	}
	-- the contract (docs/FREEBUILD_PASS.md section 1): ladder position -> row key, egg type, Celestial
	local CONTRACT = {
		{ key = "Suburban", egg = "suburban", celestial = false },
		{ key = "Contemporary", egg = "contemporary", celestial = false },
		{ key = "Cyberpunk", egg = "cyberpunk", celestial = false },
		{ key = "Victorian", egg = "victorian", celestial = true },
		{ key = "ArtDeco", egg = "artdeco", celestial = true },
		{ key = "Medieval", egg = "medieval", celestial = true },
		{ key = "Japanese", egg = "japanese", celestial = true },
		{ key = "Industrial", egg = "industrial", celestial = true },
	}
	local LADDER: { string } = {}
	for _, c in CONTRACT do
		table.insert(LADDER, c.key)
	end
	local RETIRED = { "Green", "Home", "Shop", "Garden", "Cottage", "Market", "Storybook", "WildWest", "Modern", "Seaside" }

	local W = Tuning.SHOP_WINDOW_SECONDS
	local SPEC_START = 5981472 -- first window of 2026-11-12 00:00:00 UTC (1794441600 / 300)
	local FAMS = { "Suburban", "Contemporary", "Cyberpunk" } -- the cheap rows of T_MECH, first in Shop.families order
	local THEMED = { "ArtDeco", "Victorian" } -- base 1,000 both: sorted by name
	local NFAM = #FAMS + #THEMED

	local function freshProfile(coins: number): any
		return {
			coins = coins,
			lifetimeCoins = 777,
			shop = {
				window = 0,
				bought = { Suburban = 0, Contemporary = 0, Cyberpunk = 0 },
				count = { Suburban = 0, Contemporary = 0, Cyberpunk = 0 },
			},
			shelf = {},
		}
	end

	-- times inside a known window (index SPEC_START + k)
	local function t(k: number, offset: number?): number
		return (SPEC_START + k) * W + (offset or 0)
	end

	local function offerOf(v: any, key: string): any
		for _, o in v.offers do
			if o.key == key then
				return o
			end
		end
		return nil
	end

	-- windows with a known T_MECH lineup, found by scanning (the parity block pins the lineups themselves):
	--   K_ABS   Suburban 3, Contemporary absent, Cyberpunk absent
	--   K_ROLL  Suburban 3 in this window AND the next
	--   K_FULL  Contemporary 2, Cyberpunk 1
	local function findK(pred: (any, any) -> boolean): number
		for k = 0, 2000 do
			if pred(Shop.lineup(SPEC_START + k, Tuning), Shop.lineup(SPEC_START + k + 1, Tuning)) then
				return k
			end
		end
		return -1
	end
	local K_ABS, K_ROLL, K_FULL = -1, -1, -1
	run("windows used below", function()
		K_ABS = findK(function(a, _b)
			return a.Suburban ~= nil and a.Suburban.qty == 3 and a.Contemporary == nil and a.Cyberpunk == nil
		end)
		K_ROLL = findK(function(a, b)
			return a.Suburban ~= nil and a.Suburban.qty == 3 and b.Suburban ~= nil and b.Suburban.qty == 3
		end)
		K_FULL = findK(function(a, _b)
			return a.Contemporary ~= nil and a.Contemporary.qty == 2 and a.Cyberpunk ~= nil and a.Cyberpunk.qty == 1
		end)
		check("found the test windows", K_ABS >= 0 and K_ROLL >= 0 and K_FULL >= 0, string.format("%d %d %d", K_ABS, K_ROLL, K_FULL))
		-- tools/shop_sim.py on T_MECH: K_ABS = 6, K_ROLL = 1, K_FULL = 12
		eq("parity K_ABS", K_ABS, 6)
		eq("parity K_ROLL", K_ROLL, 1)
		eq("parity K_FULL", K_FULL, 12)
	end)

	---------------------------------------------------------------- tuning shape (frozen mechanics rows)
	run("tuning", function()
		local fams = Shop.families(Tuning)
		eq("families count", #fams, NFAM)
		for i, f in THEMED do
			eq("themed family order " .. i, fams[#FAMS + i], f)
		end
		local ladder = {}
		for n = 0, 3 do
			table.insert(ladder, Shop.price("Victorian", n, Tuning))
		end
		eq("themed price ladder 1000 then +2500", table.concat(ladder, ","), "1000,3500,6000,8500")
		eq("themed price cap after 72 steps", Shop.price("ArtDeco", 500, Tuning), 181000)
		for i, f in FAMS do
			eq("families order " .. i, fams[i], f)
			local egg = Tuning.SHOP[f].egg
			check("shop egg " .. egg .. " is a real egg type", Eggs.types[egg] ~= nil)
			check("shop egg " .. egg .. " is an active (sold) egg", Eggs.isActive(egg) == true)
		end
		eq("window seconds", W, 300)
		eq("display rows without SHOP_LADDER follow Shop.LADDER", table.concat(Shop.rows(Tuning), ","), "Suburban,Contemporary,Cyberpunk,Victorian,ArtDeco")
		eq("Shop.LADDER = the contract ladder", table.concat(Shop.LADDER, ","), table.concat(LADDER, ","))
		local T2 = deepCopy(Tuning)
		T2.SHOP_LADDER = { "Cyberpunk", "Suburban", "Nope", "Cyberpunk" }
		eq("rows follow T.SHOP_LADDER (unknown / repeated skipped), the rest by price", table.concat(Shop.rows(T2), ","),
			"Cyberpunk,Suburban,Contemporary,ArtDeco,Victorian")
	end)

	---------------------------------------------------------------- hash parity with tools/shop_sim.py
	run("hash parity", function()
		local want = {
			1123899890, 931153876, 2114324612, 4186284550, 3921207201, 2560221228, -- index 0
			1555885665, 3583353988, 174936184, 2082137994, 478208014, 2618560559, -- index 1
			3727874512, 606340277, 3257303698, 2168257314, 2081341740, 2043101000, -- index SPEC_START
		}
		local n = 0
		local allOk = true
		for _, i in { 0, 1, SPEC_START } do
			for _, f in { "Green", "Home", "Shop" } do -- hash inputs only (never rows)
				for _, salt in { Shop.SALT_PRESENCE, Shop.SALT_QTY } do
					n += 1
					local got = Shop._hash32(i, f, salt)
					if got ~= want[n] then
						allOk = false
						check("hash32(" .. i .. ", " .. f .. ", " .. salt .. ")", false, "got " .. got .. ", want " .. want[n])
					end
				end
			end
		end
		check("hash32 matches Python for 18 inputs", allOk)
		local h1 = Shop._hash32(-1, "Suburban", Shop.SALT_QTY)
		local h2 = Shop._hash32(4294967295, "Suburban", Shop.SALT_QTY)
		eq("hash32 index -1 == index 2^32-1", h1, h2)
		check("hash32 in [0, 2^32)", h1 >= 0 and h1 < 4294967296 and h1 == math.floor(h1))
	end)

	run("lineup parity", function()
		-- qty per row in FAMS order, 0 = not this time (tools/shop_sim.py lineup() on T_MECH)
		local fromSpec = {
			{ 2, 0, 0 }, { 3, 1, 1 }, { 3, 0, 1 }, { 2, 1, 0 }, { 3, 2, 0 },
			{ 3, 0, 1 }, { 3, 0, 0 }, { 2, 0, 0 }, { 3, 1, 1 }, { 3, 0, 1 },
			{ 3, 1, 1 }, { 2, 1, 1 }, { 3, 2, 1 }, { 3, 2, 1 }, { 2, 2, 0 },
			{ 3, 0, 0 }, { 2, 1, 1 }, { 2, 1, 0 }, { 3, 2, 1 }, { 3, 1, 1 },
		}
		local fromZero = {
			{ 3, 0, 1 }, { 3, 0, 0 }, { 3, 0, 0 }, { 2, 1, 0 }, { 3, 1, 1 },
			{ 2, 1, 1 }, { 2, 0, 1 }, { 2, 0, 1 }, { 3, 1, 0 }, { 3, 0, 0 },
		}
		local function compare(tag: string, start: number, rows: { { number } })
			local bad: string? = nil
			for k, row in rows do
				local idx = start + k - 1
				local lu = Shop.lineup(idx, Tuning)
				for j, f in FAMS do
					local got = if lu[f] then lu[f].qty else 0
					if got ~= row[j] and bad == nil then
						bad = string.format("window %d %s got %d want %d", idx, f, got, row[j])
					end
					if lu[f] and lu[f].egg ~= Tuning.SHOP[f].egg and bad == nil then
						bad = string.format("window %d %s egg %s", idx, f, tostring(lu[f].egg))
					end
				end
			end
			check("lineup " .. tag .. " matches tools/shop_sim.py", bad == nil, bad)
		end
		compare("20 windows from SPEC_START", SPEC_START, fromSpec)
		compare("10 windows from 0", 0, fromZero)
	end)

	---------------------------------------------------------------- determinism
	run("determinism", function()
		local a = Shop.lineup(SPEC_START + 3, Tuning)
		local b = Shop.lineup(SPEC_START + 3, deepCopy(Tuning)) -- another server: its own copy of the table
		check("same index -> same lineup (two servers)", deepEqual(a, b))
		check("same index -> same lineup (called twice)", deepEqual(a, Shop.lineup(SPEC_START + 3, Tuning)))
		a.Suburban.qty = 99
		check("returned lineup is a fresh table", Shop.lineup(SPEC_START + 3, Tuning).Suburban.qty ~= 99)
		eq("windowIndex start of window", Shop.windowIndex(t(3, 0), Tuning), SPEC_START + 3)
		eq("windowIndex end of window", Shop.windowIndex(t(3, 299.999), Tuning), SPEC_START + 3)
		local p1, p2 = freshProfile(0), freshProfile(5000)
		p2.shop.count.Cyberpunk = 7
		local v1, v2 = Shop.view(p1, t(3, 1), Tuning), Shop.view(p2, t(3, 250.5), Tuning)
		local same = v1.window == v2.window and v1.endsAt == v2.endsAt
		for i, o in v1.offers do
			if o.stock ~= v2.offers[i].stock or o.family ~= v2.offers[i].family then
				same = false
			end
		end
		check("two players / two servers see the same stock and endsAt", same)
		local differs = false
		for k = 0, 19 do
			if not deepEqual(Shop.lineup(SPEC_START + k, Tuning), Shop.lineup(SPEC_START, Tuning)) then
				differs = true
			end
		end
		check("lineup changes between windows", differs)
	end)

	---------------------------------------------------------------- long run (frozen rows)
	run("10,000 windows", function()
		local N = 10000
		local seen: { [string]: number } = { Suburban = 0, Contemporary = 0, Cyberpunk = 0 }
		local qtyOk, anchorAlways = true, true
		local qtyBad = ""
		for i = SPEC_START, SPEC_START + N - 1 do
			local lu = Shop.lineup(i, Tuning)
			if not lu.Suburban then
				anchorAlways = false
			end
			for f, o in lu do
				seen[f] = (seen[f] or 0) + 1
				local q = Tuning.SHOP[f].qty
				if o.qty < q[1] or o.qty > q[2] or o.qty ~= math.floor(o.qty) then
					qtyOk = false
					qtyBad = string.format("window %d %s qty %s", i, f, tostring(o.qty))
				end
			end
		end
		check("Suburban present in 10,000 consecutive windows", anchorAlways)
		check("every quantity inside its qty range", qtyOk, qtyBad)
		for _, f in FAMS do
			local obs = seen[f] / N
			local want = Tuning.SHOP[f].chance
			check(string.format("presence %s within 3 pp of %.2f", f, want), math.abs(obs - want) <= 0.03, string.format("observed %.3f", obs))
		end
		eq("parity count Suburban", seen.Suburban, 10000)
		eq("parity count Contemporary", seen.Contemporary, 6931)
		eq("parity count Cyberpunk", seen.Cyberpunk, 4023)
	end)

	run("example windows", function()
		for _, k in { 0, 3 } do
			check("rare row absent in window +" .. k, Shop.lineup(SPEC_START + k, Tuning).Cyberpunk == nil)
		end
		for _, k in { 1, 2 } do
			local o = Shop.lineup(SPEC_START + k, Tuning).Cyberpunk
			check("rare row present in window +" .. k, o ~= nil and o.qty == 1)
		end
	end)

	run("anchor, future rows and retired rows", function()
		-- the cheapest row is forced present even if its chance were tuned to 0
		local T2 = deepCopy(Tuning)
		T2.SHOP.Suburban.chance = 0
		local always = true
		for i = SPEC_START, SPEC_START + 999 do
			if not Shop.lineup(i, T2).Suburban then
				always = false
			end
		end
		check("cheapest row present even at chance 0", always)
		-- a made-up row: listed, sorted; garbage, retired keys, retired eggs and starter eggs ignored; existing stock unchanged
		local T3 = deepCopy(Tuning)
		T3.SHOP.Starry = { egg = "starry", base = 400, chance = 0.5, qty = { 1, 1 } }
		T3.SHOP.Broken = { egg = 5, base = "x" }
		T3.SHOP.Garden = { egg = "sprout", base = 1, chance = 1, qty = { 3, 3 } } -- retired key + retired egg, cheapest base
		T3.SHOP.Green = { egg = "suburban", base = 1, chance = 1, qty = { 3, 3 } } -- retired key, active egg
		T3.SHOP.Medieval = { egg = "modern", base = 2, chance = 1, qty = { 3, 3 } } -- new key, RETIRED egg (old Modern)
		T3.SHOP.Freebie = { egg = "starter_cozy", base = 3, chance = 1, qty = { 3, 3 } } -- starter egg
		local fams = Shop.families(T3)
		eq("one more row: only the made-up one", #fams, NFAM + 1)
		eq("anchor is still Suburban (retired / starter rows never anchor)", fams[1], "Suburban")
		eq("made-up row sorted by base", fams[4], "Starry")
		local unchanged, starrySeen, leaked = true, 0, false
		for i = SPEC_START, SPEC_START + 999 do
			local a, b = Shop.lineup(i, Tuning), Shop.lineup(i, T3)
			for _, f in FAMS do
				if not deepEqual(a[f], b[f]) then
					unchanged = false
				end
			end
			if b.Starry then
				starrySeen += 1
			end
			if b.Garden or b.Green or b.Medieval or b.Freebie then
				leaked = true
			end
		end
		check("adding a row leaves existing stock unchanged", unchanged)
		check("made-up row appears about half the time", starrySeen > 400 and starrySeen < 600, tostring(starrySeen))
		check("retired / starter rows never in a lineup", not leaked)
		local v = Shop.view(freshProfile(0), t(0), T3)
		eq("view lists every valid offer incl. the made-up one", #v.offers, NFAM + 1)
		eq("an unknown egg still lists (name Egg, no odds)", offerOf(v, "Starry").name, "Egg")
		eq("unknown keys sort after the ladder", v.offers[#v.offers].key, "Starry")
		check("view never lists a retired / starter row", offerOf(v, "Garden") == nil and offerOf(v, "Green") == nil
			and offerOf(v, "Medieval") == nil and offerOf(v, "Freebie") == nil)
	end)

	---------------------------------------------------------------- prices (frozen rows)
	run("price ladder", function()
		local want: { [string]: { number } } = {
			Suburban = { 30, 35, 35, 40, 45, 50, 50, 55, 60, 60, 65, 70, 75, 75, 80, 85 },
			Contemporary = { 90, 100, 110, 120, 135, 145, 155, 165, 175, 185, 200, 210, 220, 230, 240, 250 },
			Cyberpunk = { 180, 200, 225, 245, 265, 290, 310, 330, 355, 375, 395, 420, 440, 460, 480, 505 },
		}
		for _, f in FAMS do
			local cap = want[f][16]
			local ok, bad = true, ""
			local prev = 0
			for n = 0, 40 do
				local p = Shop.price(f, n, Tuning)
				local expect = if n <= 15 then want[f][n + 1] else cap
				if p ~= expect then
					ok = false
					bad = string.format("count %d got %d want %d", n, p, expect)
				end
				if p < prev or p % Tuning.PRICE_ROUND_TO ~= 0 then
					ok = false
					bad = string.format("count %d price %d not monotonic / not a multiple of 5", n, p)
				end
				prev = p
			end
			check("price " .. f .. " counts 0..40 exact", ok, bad)
		end
		eq("price garbage count -3", Shop.price("Suburban", -3, Tuning), 30)
		eq("price garbage count NaN", Shop.price("Suburban", 0 / 0, Tuning), 30)
		eq("price fractional count 2.7 -> 2", Shop.price("Suburban", 2.7, Tuning), 35)
		eq("price huge count", Shop.price("Cyberpunk", 1e300, Tuning), 505)
		local pf = freshProfile(0)
		pf.shop.count.Contemporary = 4
		eq("priceFor reads lifetime count", Shop.priceFor(pf, "Contemporary", Tuning), 135)
		eq("priceFor garbage shop", Shop.priceFor({ shop = "junk" }, "Suburban", Tuning), 30)
		eq("priceFor equals view price", Shop.priceFor(pf, "Contemporary", Tuning), offerOf(Shop.view(pf, t(3), Tuning), "Contemporary").price)
		eq("view NEXT price = the price after one more", offerOf(Shop.view(pf, t(3), Tuning), "Contemporary").nextPrice, 145)
		check("price unknown family raises", (raises(function()
			Shop.price("Nope", 0, Tuning)
		end)))
		check("price of a retired key raises (never a free 0)", (raises(function()
			Shop.price("Green", 0, Tuning)
		end)))
	end)

	---------------------------------------------------------------- windows
	run("window edges", function()
		local boundary = (SPEC_START + 1) * W
		eq("windowIndex boundary - 1", Shop.windowIndex(boundary - 1, Tuning), SPEC_START)
		eq("windowIndex boundary - 0.001", Shop.windowIndex(boundary - 0.001, Tuning), SPEC_START)
		eq("windowIndex boundary", Shop.windowIndex(boundary, Tuning), SPEC_START + 1)
		eq("windowEndsAt mid window", Shop.windowEndsAt(boundary - 150, Tuning), boundary)
		eq("windowEndsAt at boundary is the next one", Shop.windowEndsAt(boundary, Tuning), boundary + W)
		local v = Shop.view(freshProfile(0), boundary - 1, Tuning)
		eq("view endsAt", v.endsAt, boundary)
		eq("view window", v.window, SPEC_START)
	end)

	---------------------------------------------------------------- canBuy errors and priority
	run("canBuy errors", function()
		local cap = Config.SHELF_CAP
		local p = freshProfile(10000)
		local K = K_ABS
		local function why(prof: any, fam: any, now: number, shelf: any): string
			local ok, err = Shop.canBuy(prof, fam, now, shelf, Tuning, Config)
			return if ok then "ok" else tostring(err)
		end
		eq("ok Suburban", why(p, "Suburban", t(K), 0), "ok")
		eq("bad_family nil", why(p, nil, t(K), 0), "bad_family")
		eq("bad_family number", why(p, 5, t(K), 0), "bad_family")
		eq("bad_family unknown", why(p, "Nope", t(K), 0), "bad_family")
		eq("bad_family empty", why(p, "", t(K), 0), "bad_family")
		for _, k in RETIRED do
			eq("bad_family retired key " .. k, why(p, k, t(K), 0), "bad_family")
		end
		eq("not_in_stock Cyberpunk absent", why(p, "Cyberpunk", t(K), 0), "not_in_stock")
		eq("not_in_stock Contemporary absent", why(p, "Contemporary", t(K), 0), "not_in_stock")
		local lim = freshProfile(10000)
		lim.shop.window = SPEC_START + K
		lim.shop.bought.Suburban = 3
		eq("limit_reached", why(lim, "Suburban", t(K), 0), "limit_reached")
		eq("shelf_full at cap", why(p, "Suburban", t(K), cap), "shelf_full")
		eq("shelf below cap ok", why(p, "Suburban", t(K), cap - 1), "ok")
		eq("shelf garbage count -> full", why(p, "Suburban", t(K), "x"), "shelf_full")
		eq("not_enough_coins 29 < 30", why(freshProfile(29), "Suburban", t(K), 0), "not_enough_coins")
		local all = freshProfile(0)
		all.shop.window = SPEC_START + K
		all.shop.bought.Suburban = 3
		eq("priority bad_family first", why(all, "Nope", t(K), cap), "bad_family")
		eq("priority not_in_stock before limit/shelf/coins", why(all, "Cyberpunk", t(K), cap), "not_in_stock")
		eq("priority limit_reached before shelf/coins", why(all, "Suburban", t(K), cap), "limit_reached")
		all.shop.bought.Suburban = 0
		eq("priority shelf_full before coins", why(all, "Suburban", t(K), cap), "shelf_full")
		eq("then not_enough_coins", why(all, "Suburban", t(K), 0), "not_enough_coins")
		-- M13 B41 (D1): `locked` after bad_family, before not_in_stock; M13P3 B72: M13P2's `coming_soon` is gone
		eq("ERRORS list order", table.concat(Shop.ERRORS, ","), "bad_family,locked,not_in_stock,limit_reached,shelf_full,not_enough_coins,not_enough_gems") -- M14 P3 S1: + not_enough_gems
	end)

	---------------------------------------------------------------- allowance
	run("allowance rollover", function()
		local boundary = (SPEC_START + K_ROLL + 1) * W -- Suburban 3 in window K_ROLL and in K_ROLL + 1
		local p = freshProfile(1000)
		for k = 1, 3 do
			local paid = Shop.applyPurchase(p, "Suburban", boundary - 1, Tuning)
			check("rollover buy " .. k .. " paid", paid > 0)
		end
		eq("bought 3 at boundary - 1", p.shop.bought.Suburban, 3)
		eq("window saved", p.shop.window, SPEC_START + K_ROLL)
		local ok, err = Shop.canBuy(p, "Suburban", boundary - 1, 0, Tuning, Config)
		check("limit_reached at boundary - 1", not ok and err == "limit_reached", tostring(err))
		local before = deepCopy(p)
		local v = Shop.view(p, boundary, Tuning)
		eq("view at boundary: bought 0", v.offers[1].bought, 0)
		eq("view at boundary: left 3", v.offers[1].left, 3)
		check("view did not mutate", deepEqual(before, p))
		check("canBuy at boundary ok", (Shop.canBuy(p, "Suburban", boundary, 0, Tuning, Config)))
		check("canBuy did not mutate", deepEqual(before, p))
		Shop.applyPurchase(p, "Suburban", boundary, Tuning)
		eq("rolled over window", p.shop.window, SPEC_START + K_ROLL + 1)
		eq("rolled over bought", p.shop.bought.Suburban, 1)
		eq("lifetime count keeps growing", p.shop.count.Suburban, 4)
	end)

	run("reconnect inside the window", function()
		local K = K_ABS
		local p = freshProfile(1000)
		Shop.applyPurchase(p, "Suburban", t(K, 10), Tuning)
		Shop.applyPurchase(p, "Suburban", t(K, 20), Tuning)
		local saved = deepCopy(p) -- save, leave, join another server, load
		local v = Shop.view(saved, t(K, 200), Tuning)
		eq("reconnect keeps bought", v.offers[1].bought, 2)
		eq("reconnect left", v.offers[1].left, 1)
		Shop.applyPurchase(saved, "Suburban", t(K, 210), Tuning)
		local ok, err = Shop.canBuy(saved, "Suburban", t(K, 220), 0, Tuning, Config)
		check("reconnect then limit_reached", not ok and err == "limit_reached", tostring(err))
	end)

	run("buy to the limit", function()
		local K = K_FULL -- Contemporary 2, Cyberpunk 1
		local p = freshProfile(10000)
		local paid = {}
		for _ = 1, 2 do
			table.insert(paid, Shop.applyPurchase(p, "Contemporary", t(K), Tuning))
		end
		eq("Contemporary first price", paid[1], 90)
		eq("Contemporary second price (one earlier purchase)", paid[2], 100)
		local ok, err = Shop.canBuy(p, "Contemporary", t(K), 0, Tuning, Config)
		check("Contemporary limit_reached after 2", not ok and err == "limit_reached", tostring(err))
		local v = Shop.view(p, t(K), Tuning)
		local c, cy = offerOf(v, "Contemporary"), offerOf(v, "Cyberpunk")
		eq("Contemporary state sold_out", c.state, "sold_out")
		eq("Contemporary left 0", c.left, 0)
		eq("Cyberpunk state in_stock", cy.state, "in_stock")
		eq("Contemporary next price shown", c.price, 110)
		eq("coins after", p.coins, 10000 - 190)
		eq("lifetimeCoins untouched", p.lifetimeCoins, 777)
		local v0 = Shop.view(p, t(K_ABS), Tuning)
		local cy0 = offerOf(v0, "Cyberpunk")
		eq("absent row state not_this_time", cy0.state, "not_this_time")
		eq("absent row stock 0", cy0.stock, 0)
		check("absent row inStock false", cy0.inStock == false)
		check("absent row still shows its price (the ladder stays visible)", cy0.price == 180)
		eq("view lists every row", #v0.offers, NFAM)
	end)

	run("coins edges", function()
		local K = K_ABS
		local p = freshProfile(30)
		eq("exact coins pays 30", Shop.applyPurchase(p, "Suburban", t(K), Tuning), 30)
		eq("exact coins leaves 0", p.coins, 0)
		local short = freshProfile(34)
		short.shop.count.Suburban = 1 -- next Suburban costs 35
		local before = deepCopy(short)
		local ok, err = Shop.canBuy(short, "Suburban", t(K), 0, Tuning, Config)
		check("one coin short refused", not ok and err == "not_enough_coins", tostring(err))
		local threw, msg = raises(function()
			Shop.applyPurchase(short, "Suburban", t(K), Tuning)
		end)
		check("applyPurchase one coin short raises", threw and string.find(msg, "not_enough_coins", 1, true) ~= nil, msg)
		check("one coin short: profile deep-equal", deepEqual(before, short))
	end)

	run("applyPurchase never trusts the caller", function()
		local K = K_ABS
		local cases: { { any } } = {
			{ "bad_family", "Nope", freshProfile(1000) },
			{ "bad_family", "Green", freshProfile(1000) },
			{ "bad_family", "Seaside", freshProfile(1000) },
			{ "not_in_stock", "Cyberpunk", freshProfile(1000) },
			{ "not_enough_coins", "Suburban", freshProfile(0) },
		}
		local lim = freshProfile(1000)
		lim.shop.window = SPEC_START + K
		lim.shop.bought.Suburban = 3
		table.insert(cases, { "limit_reached", "Suburban", lim })
		table.insert(cases, { "not_enough_coins", "Suburban", freshProfile(-50) })
		for i, c in cases do
			local before = deepCopy(c[3])
			local threw, msg = raises(function()
				Shop.applyPurchase(c[3], c[2], t(K), Tuning)
			end)
			check("applyPurchase case " .. i .. " " .. c[1] .. " (" .. c[2] .. ") raises", threw and string.find(msg, c[1], 1, true) ~= nil, msg)
			check("applyPurchase case " .. i .. " leaves profile unchanged", deepEqual(before, c[3]))
		end
	end)

	run("garbage shop field", function()
		local K = K_ABS
		local garbage: { any } = {
			"junk",
			5,
			{ window = "x", bought = 5, count = "y" },
			{ window = SPEC_START + K, bought = { Suburban = -3, Contemporary = 0 / 0 }, count = { Suburban = math.huge, Cyberpunk = "z" } },
			{ window = SPEC_START + K, bought = { Green = 3 }, count = { Green = 40, Garden = 9 } }, -- un-migrated retired keys
			{},
		}
		for i, g in garbage do
			local p: any = { coins = 100, lifetimeCoins = 5, shop = g }
			if i == #garbage then
				p.shop = nil -- old save before migration: no shop at all
			end
			local before = deepCopy(p)
			local okView, v = pcall(Shop.view, p, t(K), Tuning)
			check("garbage " .. i .. " view works", okView and #v.offers == NFAM, tostring(v))
			local okBuy, can = pcall(Shop.canBuy, p, "Suburban", t(K), 0, Tuning, Config)
			check("garbage " .. i .. " canBuy works", okBuy and can == true, tostring(can))
			check("garbage " .. i .. " read did not mutate", deepEqual(before, p))
			local okPay, paid = pcall(Shop.applyPurchase, p, "Suburban", t(K), Tuning)
			check("garbage " .. i .. " applyPurchase repairs", okPay and paid == 30, tostring(paid))
			local s = p.shop
			check(
				"garbage " .. i .. " shop shape repaired",
				type(s) == "table" and s.window == SPEC_START + K and s.bought.Suburban == 1 and s.bought.Contemporary == 0
					and s.bought.Cyberpunk == 0 and s.count.Suburban == 1 and s.count.Contemporary == 0 and s.count.Cyberpunk == 0,
				"bad shape"
			)
			eq("garbage " .. i .. " coins", p.coins, 70)
			eq("garbage " .. i .. " lifetimeCoins untouched", p.lifetimeCoins, 5)
		end
		local p: any = freshProfile(0)
		p.coins = "lots"
		local ok, err = Shop.canBuy(p, "Suburban", t(K_ABS), 0, Tuning, Config)
		check("garbage coins -> not_enough_coins", not ok and err == "not_enough_coins", tostring(err))
		p.coins = 0 / 0
		ok, err = Shop.canBuy(p, "Suburban", t(K_ABS), 0, Tuning, Config)
		check("NaN coins -> not_enough_coins", not ok and err == "not_enough_coins", tostring(err))
	end)

	---------------------------------------------------------------- the LIVE free-build ladder (numbers from Tuning)
	local function liveReady(): boolean
		return type(LiveTuning) == "table" and type(LiveTuning.SHOP) == "table" and type(LiveTuning.SHOP_LADDER) == "table"
	end

	-- every price a row can ever show: counts 0 .. stepsMax (+ a few past it), with the row / global step rules
	local function stepsMaxOf(key: string): number
		local d = LiveTuning.SHOP[key]
		local s = if type(d.stepsMax) == "number" and d.stepsMax >= 0 then d.stepsMax else LiveTuning.PRICE_STEPS_MAX
		return math.max(0, math.floor(tonumber(s) or 0))
	end

	run("live ladder: rows, eggs, anchor", function()
		if not liveReady() then
			check("live Tuning has SHOP and SHOP_LADDER", false)
			return
		end
		local T = LiveTuning
		eq("SHOP_LADDER = the contract ladder", table.concat(T.SHOP_LADDER, ","), table.concat(LADDER, ","))
		eq("Shop.rows = SHOP_LADDER, then the seasonal row, then the Void row (M13P3 B72)", table.concat(Shop.rows(T), ","),
			table.concat(T.SHOP_LADDER, ",") .. ",Christmas,Void")
		eq("eight ladder rows + one seasonal row + the Void row", #Shop.families(T), #LADDER + 2)
		for _, c in CONTRACT do
			local d = T.SHOP[c.key]
			check("row " .. c.key .. " exists", type(d) == "table")
			if type(d) == "table" then
				eq("row " .. c.key .. " sells " .. c.egg, d.egg, c.egg)
				check("row " .. c.key .. " egg is active, not retired, not a starter",
					Eggs.isActive(d.egg) and not Eggs.isRetired(d.egg) and not Eggs.isStarter(d.egg))
				eq("resolveKey " .. c.key, Shop.resolveKey(c.key, T), c.key)
			end
		end
		for k in T.SHOP do
			check("live Tuning.SHOP has no retired key (" .. tostring(k) .. ")", not table.find(RETIRED, k))
		end
		-- the anchor: cheapest row = Suburban, always in stock, its first purchase the cheapest first price of the ladder
		local anchor = Shop.families(T)[1]
		eq("anchor (always in stock) = Suburban", anchor, "Suburban")
		local first = Shop.price("Suburban", 0, T)
		local cheapest = true
		for _, k in LADDER do
			if Shop.price(k, 0, T) < first then
				cheapest = false
			end
		end
		check("Suburban's first egg is the cheapest first price on the ladder", cheapest, tostring(first))
		check("Suburban's first egg is a positive price", first > 0) -- M13 B40 (D3): no wallet cap
		table.insert(lines, string.format("INFO live first prices: %s", (function()
			local parts = {}
			for _, k in LADDER do
				table.insert(parts, k .. " " .. tostring(Shop.price(k, 0, T)))
			end
			return table.concat(parts, ", ")
		end)()))
	end)

	run("live ladder: presence over 10,000 windows vs chance", function()
		if not liveReady() then
			return
		end
		local T = LiveTuning
		local N = 10000
		local seen: { [string]: number } = {}
		local qtyOk, anchorOk, pure = true, true, true
		local bad = ""
		-- M11 (B11): the snow (and so the Christmas event) is open-ended: the seasonal row is in every window here
		-- (chance 1); the off case is the stub-Tuning section "M11 Santa's row" below
		local evWindows, evPresent, evWrong = 0, 0, 0
		for i = SPEC_START, SPEC_START + N - 1 do
			local lu = Shop.lineup(i, T)
			if not (lu.Suburban and lu.Suburban.qty >= 1) then
				anchorOk = false
			end
			local on = Events ~= nil and Events.active("christmas", i * W, T)
			evWindows += if on then 1 else 0
			if lu.Christmas ~= nil then
				evPresent += 1
				evWrong += if on then 0 else 1
			end
			for f, o in lu do
				seen[f] = (seen[f] or 0) + 1
				local d = T.SHOP[f]
				local seasonal = d ~= nil and d.event ~= nil and Events ~= nil and Events.active(d.event, i * W, T)
				if not (table.find(LADDER, f) or seasonal or f == "Void") or d == nil or o.egg ~= d.egg then -- M13P3 B72: + Void
					pure = false
					bad = "window " .. i .. " row " .. tostring(f)
				else
					local q = d.qty
					local lo = if type(q) == "table" then math.max(1, math.floor(q[1])) else 1
					local hi = if type(q) == "table" then math.max(lo, math.floor(q[2] or lo)) else lo
					if o.qty < lo or o.qty > hi or o.qty ~= math.floor(o.qty) then
						qtyOk = false
						bad = string.format("window %d %s qty %s", i, f, tostring(o.qty))
					end
				end
			end
		end
		check("Suburban in stock in 10,000 consecutive windows", anchorOk)
		check("every lineup holds only ladder rows, the Void row (and the seasonal row inside its event) selling their own egg", pure, bad)
		eq("the Void row is in every window (chance 1)", seen.Void, N)
		check("seasonal row: never outside its event in these windows", evWrong == 0, evWrong)
		check("seasonal row: present in every event window of the range (chance 1)", evWindows > 0 and evPresent == evWindows,
			string.format("%d of %d", evPresent, evWindows))
		check("every quantity inside its row's qty range", qtyOk, bad)
		for _, k in LADDER do
			local obs = (seen[k] or 0) / N
			local want = if k == "Suburban" then 1 else math.clamp(tonumber(T.SHOP[k].chance) or 0, 0, 1)
			-- the hash is deterministic; the tolerance is 4.5 binomial sigma (+0.5 pp), so any chance the lead picks passes
			local tol = 4.5 * math.sqrt(want * (1 - want) / N) + 0.005
			check(string.format("presence %s %.2f%% vs chance %.0f%%", k, obs * 100, want * 100), math.abs(obs - want) <= tol,
				string.format("off by %.2f pp (tolerance %.2f pp)", math.abs(obs - want) * 100, tol * 100))
		end
	end)

	run("live ladder: prices under the wallet cap", function()
		if not liveReady() then
			return
		end
		local T = LiveTuning
		local capW = math.huge -- M13 B40 (D3): no wallet cap
		check("WALLET_CAP is gone (M13 D3)", T.WALLET_CAP == nil)
		for _, k in LADDER do
			local maxN = stepsMaxOf(k)
			local ok, why = true, ""
			local prev = 0
			local top = 0
			for n = 0, maxN + 3 do
				local p = Shop.price(k, n, T)
				if p < prev then
					ok, why = false, string.format("count %d price %d < %d", n, p, prev)
				end
				if p > capW then
					ok, why = false, string.format("count %d price %d > WALLET_CAP %d", n, p, capW)
				end
				if p % (T.PRICE_ROUND_TO or 1) ~= 0 then
					ok, why = false, string.format("count %d price %d not a multiple of PRICE_ROUND_TO", n, p)
				end
				prev = p
				top = math.max(top, p)
			end
			eq("price " .. k .. " constant after stepsMax", Shop.price(k, maxN + 1000, T), Shop.price(k, maxN, T))
			check("every reachable " .. k .. " price is monotonic, rounded and <= WALLET_CAP", ok, why)
			table.insert(lines, string.format("INFO %s: first %d, then %d, top %d after %d buys", k, Shop.price(k, 0, T), Shop.price(k, 1, T), top, maxN))
		end
	end)

	run("live ladder: view, odds purity and the Celestial rule", function()
		if not liveReady() then
			return
		end
		local T = LiveTuning
		-- free-build economy: Suburban sells 1-2 per window; take the first window with 2, so one is left after the 1 bought
		local k0 = 0
		while k0 < 200 and not (Shop.lineup(SPEC_START + k0, T).Suburban and Shop.lineup(SPEC_START + k0, T).Suburban.qty >= 2) do
			k0 += 1
		end
		local now = t(k0)
		local idx = Shop.windowIndex(now, T)
		check("live view window offers at least 2 Suburban eggs (M13 round 2: was exactly 2)", Shop.lineup(idx, T).Suburban.qty >= 2, k0)
		local p: any = {
			coins = 0,
			shop = { window = idx, bought = { Suburban = 1 }, count = { Suburban = 4 } },
			owned = { sb_porch_bungalow = true, sb_cape_cottage = true },
			stamps = { suburban = 3 },
			firstRandomDone = { suburban = false, contemporary = true },
			shelf = {},
		}
		local before = deepCopy(p)
		local v = Shop.view(p, now, T)
		check("view did not mutate", deepEqual(before, p))
		-- M11 (B11): it always snows, so the live view has Santa's row last; M12 (B34): the Egg Shop's two vendors list
		-- the eight between them (4 + 4); M13P2 B50: Standard lists the eight, Premium only the Void row (not for sale)
		eq("ten offers (eight ladder rows + Santa's row + the Void row)", #v.offers, #LADDER + 2)
		eq("eight Standard offers (Shop.forVendor standard)", #Shop.forVendor(v.offers, "standard"), #LADDER)
		eq("one Premium offer (Shop.forVendor premium)", #Shop.forVendor(v.offers, "premium"), 1)
		for i, c in CONTRACT do
			local o = v.offers[i]
			if o == nil then
				check("offer " .. i, false, "missing")
				continue
			end
			eq("offer " .. i .. " key", o.key, c.key)
			eq("offer " .. i .. " ladder position", o.ladder, i)
			eq("offer " .. i .. " egg", o.egg, c.egg)
			check(c.key .. " has name, theme, price, nextPrice, stock, hatch time, top rarity / building, odds, collection, stamps",
				type(o.name) == "string" and o.name == Eggs.nameOf(c.egg) and type(o.theme) == "string" and type(o.themeName) == "string"
					and type(o.price) == "number" and type(o.nextPrice) == "number" and o.nextPrice >= o.price
					and type(o.stock) == "number" and type(o.left) == "number" and type(o.state) == "string"
					and type(o.hatchSeconds) == "number" and type(o.topRarity) == "string" and type(o.topBuilding) == "string"
					and type(o.odds) == "table" and type(o.collection) == "table" and type(o.stamps) == "table")
			eq(c.key .. " hasCelestial (rows 4-8 only)", o.hasCelestial, c.celestial)
			eq(c.key .. " top rarity agrees with hasCelestial", o.topRarity == "Celestial", c.celestial)
			eq(c.key .. " cheapest flag", o.cheapest, c.key == "Suburban")
			-- shown odds = Eggs.displayOdds (the roll table), every building of the row's own theme, none retired
			local d = Eggs.displayOdds(c.egg)
			local same = #d.byBuilding == #o.odds.byBuilding
			local themeOk = true
			for j, b in o.odds.byBuilding do
				local ref = d.byBuilding[j]
				if not (ref and ref.id == b.id and ref.tenths == b.tenths) then
					same = false
				end
				local bd = Buildings and Buildings.byId[b.id]
				if not (bd and bd.theme == o.theme and not bd.retired) then
					themeOk = false
				end
			end
			check(c.key .. " shown odds = Eggs.displayOdds", same)
			check(c.key .. " pool is pure (own theme, no retired building)", themeOk)
			local sum = 0
			for _, r in o.odds.byRarity do
				sum += r.tenths
			end
			eq(c.key .. " odds by rarity add to exactly 100.0 %", sum, 1000)
			eq(c.key .. " collection total = pool size", o.collection.total, #o.odds.byBuilding)
		end
		local sub = offerOf(v, "Suburban")
		eq("Suburban price after 4 earlier", sub.price, Shop.price("Suburban", 4, T))
		eq("Suburban next price", sub.nextPrice, Shop.price("Suburban", 5, T))
		eq("Suburban left = stock - 1 bought", sub.left, sub.stock - 1)
		eq("Suburban first egg: the short time", sub.hatchSeconds, Eggs.hatchSeconds("suburban", false))
		check("Suburban firstEgg flag", sub.firstEgg == true)
		eq("Suburban collection have 2", sub.collection.have, 2)
		local pick = sub.stamps.pick
		check("Suburban stamps: book suburban, 3 stamps, a pick", sub.stamps.book == "suburban" and sub.stamps.have == 3 and pick ~= nil)
		if pick and Blueprint then
			eq("Suburban pick cost from THEME_PICK_COST", pick.cost, T.THEME_PICK_COST[pick.rarity])
			eq("Suburban pick need", pick.need, math.max(0, pick.cost - 3))
			-- "about n more eggs": need / the stamps the next egg gives on average (same odds as the roll), rounded up
			local total, expect = 0, 0
			for _, w in Eggs.types.suburban.weights do
				total += w.weight
			end
			for _, w in Eggs.types.suburban.weights do
				expect += (w.weight / total) * Blueprint.stampsFor(p.owned[w.id] == true, false)
			end
			local want = if pick.need <= 0 then 0 else math.ceil(pick.need / expect - 1e-9)
			eq("Suburban: about n more eggs to the pick", pick.eggs, want)
		end
		local con = offerOf(v, "Contemporary")
		eq("Contemporary later egg: the full time (first egg spent)", con.hatchSeconds, Eggs.hatchSeconds("contemporary", true))
		check("Contemporary firstEgg false", con.firstEgg == false)
		-- a window where some row is not stocked: listed with its price, state not_this_time. M13 round 2: every live row
		-- has chance 1.0, so the rule runs on a spec-local copy of the live table with Contemporary at chance 0.5
		local T2 = deepCopy(T)
		T2.SHOP.Contemporary.chance = 0.5
		local found = false
		for k = 0, 200 do
			local lu = Shop.lineup(SPEC_START + k, T2)
			for _, key in LADDER do
				if lu[key] == nil and not found then
					found = true
					local q = deepCopy(p)
					q.rebirths = 99 -- M13 B41: past every tier, so the row's own stock state shows (a locked row says "locked")
					local o = offerOf(Shop.view(q, (SPEC_START + k) * T2.SHOP_WINDOW_SECONDS + 1, T2), key)
					check("not-today row " .. key .. " listed with its price", o ~= nil and o.state == "not_this_time" and o.stock == 0
						and o.inStock == false and o.price == Shop.priceFor(p, key, T2))
				end
			end
		end
		check("found a not-today window in 200 (spec table: Contemporary chance 0.5)", found)
		-- buying Suburban charges exactly the shown price
		local q = deepCopy(p)
		q.coins = 10 ^ 9 -- M13 B40 (D3): was WALLET_CAP
		local paid = Shop.applyPurchase(q, "Suburban", now, T)
		eq("Suburban purchase charges the shown price", paid, sub.price)
	end)

	---------------------------------------------------------------- retired keys
	run("retired keys refused", function()
		eq("Shop.RETIRED_KEYS = the ten old keys", table.concat(Shop.RETIRED_KEYS, ","), table.concat(RETIRED, ","))
		local T = if liveReady() then LiveTuning else Tuning
		local p = freshProfile(10 ^ 6)
		for _, k in RETIRED do
			check("isRetiredKey " .. k, Shop.isRetiredKey(k) == true)
			eq("resolveKey " .. k .. " (live) = nil", Shop.resolveKey(k, T), nil)
			eq("canBuy " .. k .. " (live) = bad_family", (select(2, Shop.canBuy(p, k, t(0), 0, T, Config))), "bad_family")
		end
		check("isRetiredKey of a new key is false", Shop.isRetiredKey("Suburban") == false and Shop.isRetiredKey(nil) == false)
		-- a STALE Tuning that still lists old rows (even cheap ones, even selling an active egg) sells none of them
		local stale = deepCopy(T)
		local oldEggs = { Green = "sprout", Home = "cozy", Shop = "market", Garden = "sprout", Cottage = "cozy", Market = "market",
			Storybook = "storybook", WildWest = "wildwest", Modern = "modern", Seaside = "seaside" }
		for k, egg in oldEggs do
			stale.SHOP[k] = { egg = egg, base = 1, chance = 1, qty = { 3, 3 } }
		end
		stale.SHOP.Green = { egg = "suburban", base = 1, chance = 1, qty = { 3, 3 } } -- retired key, active egg
		for _, k in RETIRED do
			eq("stale Tuning: resolveKey " .. k .. " = nil", Shop.resolveKey(k, stale), nil)
			eq("stale Tuning: canBuy " .. k .. " = bad_family", (select(2, Shop.canBuy(p, k, t(0), 0, stale, Config))), "bad_family")
			local threw, msg = raises(function()
				Shop.applyPurchase(deepCopy(p), k, t(0), stale)
			end)
			check("stale Tuning: applyPurchase " .. k .. " raises bad_family", threw and string.find(msg, "bad_family", 1, true) ~= nil, msg)
		end
		local leaked = false
		for i = SPEC_START, SPEC_START + 99 do
			for f, o in Shop.lineup(i, stale) do
				if table.find(RETIRED, f) or Eggs.isRetired(o.egg) then
					leaked = true
				end
			end
		end
		check("stale Tuning: no retired row / egg in 100 lineups", not leaked)
		eq("stale Tuning: anchor unchanged", Shop.families(stale)[1], Shop.families(T)[1])
		eq("stale Tuning: view rows unchanged", table.concat(Shop.rows(stale), ","), table.concat(Shop.rows(T), ","))
		-- no live row sells a retired egg, whatever its key
		if liveReady() then
			for k, d in LiveTuning.SHOP do
				check("live row " .. tostring(k) .. " does not sell a retired egg", not Eggs.isRetired(d.egg))
			end
		end
	end)

	---------------------------------------------------------------- migrateKeys (old purchase history -> profile.shopLegacy)
	run("migrateKeys", function()
		local T = if liveReady() then LiveTuning else Tuning
		-- (a) a classic three-key save
		local w = SPEC_START
		local a: any = {
			coins = 5000,
			shop = { window = w, bought = { Green = 1, Home = 1, Shop = 0 }, count = { Green = 5, Home = 2, Shop = 1 } },
			shelf = {},
		}
		check("(a) moved something", Shop.migrateKeys(a, T) == true)
		check("(a) history moved untouched", deepEqual(a.shopLegacy, {
			window = w, count = { Green = 5, Home = 2, Shop = 1 }, bought = { Green = 1, Home = 1, Shop = 0 },
		}))
		eq("(a) shop.count left with no keys", keysOf(a.shop.count), "")
		eq("(a) shop.bought left with no keys", keysOf(a.shop.bought), "")
		eq("(a) window kept", a.shop.window, w)
		for _, c in CONTRACT do
			if Shop.resolveKey(c.key, T) then
				eq("(a) " .. c.key .. " price at its base (nothing carried)", Shop.priceFor(a, c.key, T), Shop.price(c.key, 0, T))
			end
		end
		-- (b) a save with BOTH generations of old keys (Green / Home / Shop and Garden .. Seaside) plus new rows
		local b: any = {
			coins = 100,
			shop = {
				window = w + 7,
				bought = { Green = 2, Garden = 1, Seaside = 1, Suburban = 2, Contemporary = 1 },
				count = { Green = 9, Home = 4, Shop = 3, Garden = 3, Cottage = 2, Market = 1, Storybook = 6, WildWest = 2, Modern = 1,
					Seaside = 9, Suburban = 4, Contemporary = 2 },
			},
		}
		local original = deepCopy(b)
		check("(b) moved something", Shop.migrateKeys(b, T) == true)
		eq("(b) shop.count keeps exactly the new rows", keysOf(b.shop.count), "Contemporary,Suburban")
		eq("(b) Suburban count untouched", b.shop.count.Suburban, 4)
		eq("(b) Contemporary count untouched (old counts never added)", b.shop.count.Contemporary, 2)
		eq("(b) shop.bought keeps exactly the new rows", keysOf(b.shop.bought), "Contemporary,Suburban")
		eq("(b) Suburban allowance untouched", b.shop.bought.Suburban, 2)
		local legacyOk = type(b.shopLegacy) == "table" and b.shopLegacy.window == w + 7
		for _, k in RETIRED do
			if b.shopLegacy.count[k] ~= original.shop.count[k] or b.shopLegacy.bought[k] ~= original.shop.bought[k] then
				legacyOk = false
			end
		end
		check("(b) every old key's count and allowance in shopLegacy, untouched", legacyOk)
		eq("(b) Suburban price = its own 4 earlier buys", Shop.priceFor(b, "Suburban", T), Shop.price("Suburban", 4, T))
		if Shop.resolveKey("Victorian", T) then
			eq("(b) Victorian at its base", Shop.priceFor(b, "Victorian", T), Shop.price("Victorian", 0, T))
		end
		-- idempotent
		local again = deepCopy(b)
		check("(b) twice = once (idempotent)", Shop.migrateKeys(again, T) == false and deepEqual(again, b))
		-- (c) garbage values are history: copied exactly
		local c: any = { shop = { window = "x", bought = "junk", count = { Green = "lots", Home = -4, Garden = 0 / 0, Suburban = 1 } } }
		check("(c) moved", Shop.migrateKeys(c, T) == true)
		check("(c) garbage copied exactly", c.shopLegacy.count.Green == "lots" and c.shopLegacy.count.Home == -4
			and c.shopLegacy.count.Garden ~= c.shopLegacy.count.Garden and c.shopLegacy.window == "x")
		check("(c) non-table bought left as it was", c.shop.bought == "junk" and c.shop.count.Suburban == 1 and c.shop.count.Green == nil)
		-- (d) an existing shopLegacy is never overwritten; a colliding key stays where it is (nothing lost)
		local d: any = { shopLegacy = { count = { Green = 9 } }, shop = { window = 3, count = { Green = 5, Home = 1 }, bought = {} } }
		check("(d) moved the free key", Shop.migrateKeys(d, T) == true)
		check("(d) legacy Green kept 9, Home moved, shop Green 5 kept", d.shopLegacy.count.Green == 9 and d.shopLegacy.count.Home == 1
			and d.shop.count.Green == 5 and d.shop.count.Home == nil)
		local d2 = deepCopy(d)
		check("(d) second run changes nothing", Shop.migrateKeys(d2, T) == false and deepEqual(d2, d))
		-- (e) nothing to do
		local e: any = { shop = { window = 1, bought = { Suburban = 1 }, count = { Suburban = 2 } } }
		local e0 = deepCopy(e)
		check("(e) new keys only: no-op, no shopLegacy created", Shop.migrateKeys(e, T) == false and deepEqual(e, e0) and e.shopLegacy == nil)
		local f: any = { shopLegacy = "junk", shop = { count = { Green = 1 } } }
		check("(f) garbage shopLegacy: nothing moves", Shop.migrateKeys(f, T) == false and f.shopLegacy == "junk" and f.shop.count.Green == 1)
		check("migrateKeys without a shop", Shop.migrateKeys({}, T) == false and Shop.migrateKeys(nil, T) == false)
	end)

	-- M10 (A25) seasonal row, M11 (B11) re-pinned: no dates. ON = the live Tuning (snowfall { { 0, math.huge } },
	-- christmas = "snowfall"); OFF = stub copies with the owner's snowfall line removed or set to {} (and the override).
	run("M11 Santa's row (Christmas: snow alias, vendor)", function()
		if not (liveReady() and Events and LiveTuning.SHOP.Christmas and LiveTuning.EVENTS and LiveTuning.EVENTS.christmas) then
			check("live Tuning has the Christmas row, EVENTS.christmas and Shared.Events", false)
			return
		end
		local T = LiveTuning
		Events.override = {}
		eq("the row is Santa's (vendor)", T.SHOP.Christmas.vendor, "santa")
		local GONE = deepCopy(T)
		GONE.EVENTS.snowfall = nil -- the owner's switch: the snowfall line deleted
		local EMPTY = deepCopy(T)
		EMPTY.EVENTS.snowfall = {}
		local rich = function(): any
			return { coins = 999999, lifetimeCoins = 0, shop = { window = 0, bought = {}, count = {} }, shelf = {} }
		end
		-- 1. off: 2,000 windows each (every 10th through view / canBuy / applyPurchase): never offered, never buyable
		for _, tc in { { GONE, "snowfall line removed" }, { EMPTY, "snowfall = {}" } } do
			local TT = tc[1]
			local inLineup, inView, buyable, badLadder, okRaise = 0, 0, 0, 0, true
			for i = SPEC_START, SPEC_START + 1999 do
				if Shop.lineup(i, TT).Christmas ~= nil then
					inLineup += 1
				end
				if i % 10 == 0 then
					local p = rich()
					local v = Shop.view(p, i * W + 7, TT)
					if offerOf(v, "Christmas") ~= nil then
						inView += 1
					end
					for n, o in v.offers do
						if o.ladder ~= n then
							badLadder += 1
						end
					end
					local ok, err = Shop.canBuy(p, "Christmas", i * W + 7, 0, TT, Config)
					if ok or err ~= "bad_family" then
						buyable += 1
					end
					local before = deepCopy(p)
					local raised = raises(function()
						Shop.applyPurchase(p, "Christmas", i * W + 7, TT)
					end)
					okRaise = okRaise and raised and deepEqual(before, p)
				end
			end
			eq("off (" .. tc[2] .. "): never in a lineup (2,000 windows)", inLineup, 0)
			eq("off (" .. tc[2] .. "): never in a view (200 windows)", inView, 0)
			eq("off (" .. tc[2] .. "): view ladder numbers stay 1..n", badLadder, 0)
			eq("off (" .. tc[2] .. "): canBuy says bad_family every time", buyable, 0)
			check("off (" .. tc[2] .. "): applyPurchase raises and changes nothing", okRaise)
		end
		eq("off: the row is still a valid key (history and price kept)", Shop.resolveKey("Christmas", GONE), "Christmas")
		-- M14 P3 S1: the row is a flat 15-gem row now (was 250 coins + 25 % per purchase)
		eq("off: price is still the flat gem price", Shop.priceFor({ shop = { count = { Christmas = 3 } } }, "Christmas", GONE), 15)
		-- 2. on: every one of 2,000 windows offers it (qty 1..2, both seen); every 10th view lists it last, vendor "santa"
		local present, qtyOk, q1, q2, viewOk, vendorOk = 0, true, 0, 0, 0, true
		for i = SPEC_START, SPEC_START + 1999 do
			local o = Shop.lineup(i, T).Christmas
			if o then
				present += 1
				qtyOk = qtyOk and o.egg == "christmas" and (o.qty == 1 or o.qty == 2)
				q1 += if o.qty == 1 then 1 else 0
				q2 += if o.qty == 2 then 1 else 0
			end
			if i % 10 == 0 then
				local v = Shop.view(rich(), i * W + 7, T)
				-- the Void row (Premium, M13P3 B72) lists after Christmas (higher base, neither in the ladder)
				local last = v.offers[#v.offers - 1]
				if #v.offers == #LADDER + 2 and last.key == "Christmas" and last.vendor == "santa" and v.offers[#v.offers].key == "Void" then
					viewOk += 1
				end
				for _, r in v.offers do
					vendorOk = vendorOk and Shop.atEggShop(r.vendor) == (r.key ~= "Christmas") -- M12 B34
				end
			end
		end
		eq("on: offered in every window (2,000)", present, 2000)
		check("on: quantity always in qty {1, 2}", qtyOk)
		check("on: both quantities occur (1 and 2)", q1 > 0 and q2 > 0, string.format("%d / %d", q1, q2))
		eq("on: every view lists it just before the Void row, with vendor santa (200 views)", viewOk, 200)
		check("on: only the Christmas row is not the Egg Shop's (M12: Shop.atEggShop)", vendorOk)
		-- 3. Shop.forVendor: the Egg Shop's vendors never see Santa's row; Santa sees only his
		local v = Shop.view(rich(), SPEC_START * W + 11, T)
		-- M13P2 B50: Standard alone lists the eight ladder rows (Premium holds only the Void row: its own section)
		local egg, santa = Shop.forVendor(v.offers, "standard"), Shop.forVendor(v.offers, "santa")
		check("forVendor(standard): the eight ladder rows in order, no Christmas", #egg == #LADDER and (function()
			for n, o in egg do
				if o.key ~= LADDER[n] then
					return false
				end
			end
			return true
		end)())
		check("forVendor(\"santa\"): exactly the Christmas row", #santa == 1 and santa[1].key == "Christmas")
		check("forVendor on garbage: empty", #Shop.forVendor(nil, nil) == 0 and #Shop.forVendor({ 1, "x", { vendor = "elf" } }, nil) == 0)
		local off = Shop.view(rich(), SPEC_START * W, GONE).offers
		eq("forVendor(standard) with the snow off: the eight", #Shop.forVendor(off, "standard"), #LADDER)
		eq("forVendor(santa) with the snow off: none", #Shop.forVendor(off, "santa"), 0)
		-- 4. the other rows are untouched: lineup minus Christmas = lineup of a Tuning without the row (or with the snow
		-- off); anchor unchanged
		local T2 = deepCopy(T)
		T2.SHOP.Christmas = nil
		local same = true
		for i = SPEC_START, SPEC_START + 1999 do
			local a, b = Shop.lineup(i, T), Shop.lineup(i, T2)
			a.Christmas = nil
			same = same and deepEqual(a, b) and deepEqual(Shop.lineup(i, GONE), b)
		end
		check("the other rows' lineups are identical with the row on, off and absent (2,000 windows)", same)
		eq("anchor stays Suburban", Shop.families(T)[1], "Suburban")
		-- 5. view and purchase (unchanged numbers)
		local now = (SPEC_START + 3) * W + 11
		local p = rich()
		local o = offerOf(Shop.view(p, now, T), "Christmas")
		check("on: the Christmas row is in the view", o ~= nil)
		if o then
			eq("on: ladder position", o.ladder, #LADDER + 1)
			eq("on: egg", o.egg, "christmas")
			eq("on: name", o.name, "Christmas egg")
			eq("on: theme word", o.themeName, "Christmas")
			eq("on: price (M14 P3: 15 gems, flat)", o.price, 15)
			eq("on: then (flat)", o.nextPrice, 15)
			eq("on: currency", o.currency, "gems")
			eq("on: top rarity", o.topRarity, "Legendary")
			eq("on: no Celestial", o.hasCelestial, false)
			eq("on: collection total", o.collection.total, 8)
			local d = Eggs.displayOdds("christmas")
			local same2 = #o.odds.byBuilding == #d.byBuilding
			for i, row in d.byBuilding do
				same2 = same2 and o.odds.byBuilding[i].id == row.id and o.odds.byBuilding[i].tenths == row.tenths
			end
			check("on: offer odds = Eggs.displayOdds (the roll table)", same2)
		end
		-- M14 P3 S1: bought with 15 earned gems; coins are never read or charged
		p.coins, p.gems = 250, 15
		check("on: canBuy with exactly 15 gems", (Shop.canBuy(p, "Christmas", now, 0, T, Config)))
		eq("on: applyPurchase charges 15", Shop.applyPurchase(p, "Christmas", now, T), 15)
		check("on: gems 0, coins 250 untouched, count 1, bought 1", p.gems == 0 and p.coins == 250 and p.shop.count.Christmas == 1
			and p.shop.bought.Christmas == 1)
		eq("on: next price 15 (flat)", Shop.priceFor(p, "Christmas", T), 15)
		-- 6. Studio override (Events.override), always reset
		local function on(t2: number, TT: any): boolean
			return offerOf(Shop.view(rich(), t2, TT), "Christmas") ~= nil
		end
		local okO = pcall(function()
			Events.override.snowfall = false
			check("override snowfall false: not offered (the alias follows it)", not on(now, T))
			Events.override.snowfall = true
			check("override snowfall true with the line removed: offered", on(now, GONE))
			Events.override.snowfall = nil
			Events.override.christmas = false
			check("override christmas false while snowing: not offered (split for tests)", not on(now, T))
			Events.override.christmas = nil
			check("overrides cleared: live on, removed off", on(now, T) and not on(now, GONE))
		end)
		Events.override = {}
		check("override block ran", okO)
		-- 7. no EVENTS / unknown event: off
		local T3 = deepCopy(Tuning) -- the frozen mechanics table has no EVENTS
		T3.SHOP.Seasonal = { egg = "christmas", base = 40, chance = 1, qty = { 1, 1 }, event = "nope" }
		local seen3 = 0
		for i = SPEC_START, SPEC_START + 999 do
			seen3 += if Shop.lineup(i, T3).Seasonal then 1 else 0
		end
		eq("a row whose event is unknown (no Tuning.EVENTS) is never offered", seen3, 0)
	end)

	-- M12 B34 (owner change 4): two vendors at the Egg Shop. Every row names its seller; Standard sells the first egg;
	-- a NEW EGG IS ONE CATALOG ENTRY: a row added to a copy of the live shop table is listed under its vendor (with its
	-- price, stock and Buy) and nothing else changes: no display, no UI row, no other row's lineup.
	run("M12 B34 vendors: Standard / Premium, a new egg = a catalog entry", function()
		if not (liveReady() and Shop.VENDORS and Shop.EGG_SHOP) then
			check("live Tuning and Shop.VENDORS / Shop.EGG_SHOP", false)
			return
		end
		local T = LiveTuning
		Events.override = {}
		eq("the Egg Shop is two vendors, Standard first", table.concat(Shop.EGG_SHOP, ","), "standard,premium")
		eq("Standard's word", Shop.VENDORS.standard, "Standard Eggs")
		eq("Premium's word", Shop.VENDORS.premium, "Premium Eggs")
		eq("Santa's word unchanged", Shop.VENDORS.santa, "Santa")
		check("atEggShop: standard / premium yes; santa, nil, garbage no", Shop.atEggShop("standard") and Shop.atEggShop("premium")
			and not Shop.atEggShop("santa") and not Shop.atEggShop(nil) and not Shop.atEggShop(7))
		-- M13P2 B50 (P2, P3): the four high rows moved to Standard; Premium has only the Void row
		local want = { Suburban = "standard", Contemporary = "standard", Cyberpunk = "standard", Victorian = "standard",
			ArtDeco = "standard", Medieval = "standard", Japanese = "standard", Industrial = "standard", Christmas = "santa", Void = "premium" }
		local nRows = 0
		for key, row in T.SHOP do
			nRows += 1
			check("row " .. key .. " names a known vendor", Shop.VENDORS[row.vendor] ~= nil, tostring(row.vendor))
			eq("row " .. key .. " vendor", row.vendor, want[key])
		end
		eq("rows checked", nRows, 10)
		local anchor = Shop.families(T)[1]
		eq("the always-stocked first egg is Suburban", anchor, "Suburban")
		eq("the first egg is sold by the first Egg Shop vendor", T.SHOP[anchor].vendor, Shop.EGG_SHOP[1])
		check("first egg price = the lowest base of every row (M13 round 2: was pinned 25)", (function()
			for _, row in T.SHOP do
				if type(row.base) == "number" and row.base < T.SHOP[anchor].base then -- M13P2 B50: the Void row has no base
					return false
				end
			end
			return true
		end)(), T.SHOP[anchor].base)
		local now = (SPEC_START + 5) * W + 3
		local rich = { coins = 999999, lifetimeCoins = 0, shop = { window = 0, bought = {}, count = {} }, shelf = {} }
		local v = Shop.view(rich, now, T)
		local std, prem = Shop.forVendor(v.offers, "standard"), Shop.forVendor(v.offers, "premium")
		local function keys(list: { any }): string
			local out = {}
			for _, o in list do
				table.insert(out, o.key)
			end
			return table.concat(out, ",")
		end
		-- M13P2 B50: was 4 + 4; Standard now lists the eight ladder rows, Premium only the Void row
		eq("Standard lists the eight, ladder order", keys(std), "Suburban,Contemporary,Cyberpunk,Victorian,ArtDeco,Medieval,Japanese,Industrial")
		eq("Premium lists only the Void row", keys(prem), "Void")
		check("Standard's first row is the cheapest (anchor) row", std[1] ~= nil and std[1].cheapest == true)
		-- a new egg: ONE row in a copy of the shop table (a valid, sold egg type under a new key), nothing else
		-- (M13P2 B50: the made-up row now goes to Standard, the vendor that sells; it was "premium")
		local T2 = deepCopy(T)
		T2.SHOP.SpecNewEgg = { egg = "industrial", base = 400000, chance = 1.00, qty = { 1, 1 }, step = 0.5, stepsMax = 4, vendor = "standard" }
		local v2 = Shop.view(rich, now, T2)
		local std2 = Shop.forVendor(v2.offers, "standard")
		eq("the new row is listed under its vendor (after the ladder rows, by price)", keys(std2), keys(std) .. ",SpecNewEgg")
		eq("Premium's list is unchanged", keys(Shop.forVendor(v2.offers, "premium")), keys(prem))
		eq("Santa's list is unchanged", keys(Shop.forVendor(v2.offers, "santa")), keys(Shop.forVendor(v.offers, "santa")))
		local o = offerOf(v2, "SpecNewEgg")
		check("the new row has a price, stock and a buyable state", o ~= nil and o.price == 400000 and o.stock == 1 and o.state == "in_stock"
			and o.name == "Industrial egg" and o.vendor == "standard", if o then (tostring(o.price) .. " " .. tostring(o.state) .. " " .. tostring(o.name)) else "missing")
		local same = true
		for i = SPEC_START, SPEC_START + 499 do
			local a, b = Shop.lineup(i, T2), Shop.lineup(i, T)
			same = same and a.SpecNewEgg ~= nil
			a.SpecNewEgg = nil
			same = same and deepEqual(a, b)
		end
		check("the other rows' lineups are identical with the new row (500 windows; chance 1 = always in)", same)
		local p = deepCopy(rich)
		check("canBuy the new row", (Shop.canBuy(p, "SpecNewEgg", now, 0, T2, Config)))
		eq("applyPurchase charges its base once", Shop.applyPurchase(p, "SpecNewEgg", now, T2), 400000)
		local ok2, err2 = Shop.canBuy(p, "SpecNewEgg", now, 0, T2, Config)
		check("its own purchase limit applies (qty 1: limit_reached)", not ok2 and err2 == "limit_reached", tostring(err2))
		check("the live Tuning never saw it", T.SHOP.SpecNewEgg == nil and offerOf(Shop.view(rich, now, T), "SpecNewEgg") == nil)
	end)

	-- M13 B41 (D1): rows locked behind rebirths. Tiers are read from the live Tuning.SHOP[row].rebirths (missing = 0);
	-- nothing here pins a tier, price or stock. A locked row refuses with `locked` and changes nothing; the same row buys
	-- once profile.rebirths reaches its tier; the view lists it with state "locked" + unlock and every other field filled.
	run("M13 B41 locked rows", function()
		if not liveReady() then
			check("live Tuning", false)
			return
		end
		local T = LiveTuning
		Events.override = {}
		local function tier(key: string): number
			local r = T.SHOP[key].rebirths
			return if type(r) == "number" and r == r and r > 0 then math.floor(r) else 0
		end
		-- M14 P3 S1: gems = coins too, so a gem row (Void) is as affordable as a coin row here
		local function prof(rebirths: any, coins: number): any
			return { coins = coins, gems = coins, lifetimeCoins = 0, rebirths = rebirths, shop = { window = 0, bought = {}, count = {} }, shelf = {} }
		end
		local function why(p: any, key: any, now: number, shelf: number, Tn: any): string
			local ok, err = Shop.canBuy(p, key, now, shelf, Tn or T, Config)
			return if ok then "ok" else tostring(err)
		end
		local function stocked(key: string, Tn: any): number?
			for i = SPEC_START, SPEC_START + 3999 do
				local o = Shop.lineup(i, Tn or T)[key]
				if o and o.qty > 0 then
					return i * W + 7
				end
			end
			return nil
		end
		local rows = Shop.rows(T)
		local nLocked = 0
		for _, key in rows do
			local n = tier(key)
			local now = stocked(key)
			if T.SHOP[key].event ~= nil or now == nil then
				continue -- Santa's seasonal row is covered by its own section (tier read the same way)
			end
			local rich = 1e15
			if n > 0 then
				nLocked += 1
				-- refused, nothing changed
				local p = prof(n - 1, rich)
				p.shop.count[key] = 2
				local before = deepCopy(p)
				eq(key .. " (tier " .. n .. ") at rebirths " .. (n - 1) .. ": locked", why(p, key, now, 0), "locked")
				check(key .. " applyPurchase on a locked row raises", (raises(function()
					Shop.applyPurchase(p, key, now, T)
				end)))
				check(key .. " locked: coins, counts and shelf unchanged", deepEqual(p, before))
				-- the view: locked + unlock, everything else as an unlocked profile sees it
				local lv = offerOf(Shop.view(p, now, T), key)
				local up = deepCopy(before)
				up.rebirths = n
				local uv = offerOf(Shop.view(up, now, T), key)
				check(key .. " view state locked, unlock = tier", lv ~= nil and lv.state == "locked" and lv.unlock == n,
					if lv then tostring(lv.state) .. " " .. tostring(lv.unlock) else "missing")
				check(key .. " locked view still has price, stock and odds", lv ~= nil and lv.price == Shop.price(key, 2, T) and lv.stock > 0
					and type(lv.odds) == "table" and #lv.odds.byBuilding > 0)
				if lv and uv then
					local a, b = deepCopy(lv), deepCopy(uv)
					a.state, a.unlock, b.state = nil, nil, nil
					check(key .. " locked view = unlocked view but for state / unlock", deepEqual(a, b))
				end
			end
			-- at its tier (and above) it buys, once per allowance as before
			local p2 = prof(n, rich)
			eq(key .. " at rebirths " .. n .. ": buyable", why(p2, key, now, 0), "ok")
			local price = Shop.priceFor(p2, key, T)
			eq(key .. " at its tier: charged once", Shop.applyPurchase(p2, key, now, T), price)
			local cur = Shop.currency(key, T) -- M14 P3 S1: the Void row is paid in gems
			eq(key .. " at its tier: " .. cur .. " down by the price", if cur == "gems" then p2.gems else p2.coins, rich - price)
			eq(key .. " at its tier: count 1", p2.shop.count[key], 1)
			eq(key .. " view at its tier is not locked", offerOf(Shop.view(prof(n + 5, rich), now, T), key).state ~= "locked", true)
		end
		check("the live Tuning has locked rows to test", nLocked > 0, tostring(nLocked))
		-- error order with a locked row: bad_family first; locked before stock, allowance, shelf and coins
		local key: string? = nil
		for _, k in rows do
			if key == nil and tier(k) > 0 and T.SHOP[k].event == nil then
				key = k
			end
		end
		if key then
			local n = tier(key)
			local T2 = deepCopy(T)
			T2.SHOP[key].chance = 0 -- never in stock (not the anchor: the anchor is the cheapest row, tier 0)
			check("the test row is not the anchor", Shop.families(T2)[1] ~= key)
			local any = SPEC_START * W + 1
			local poor = prof(0, 0)
			poor.rebirths = n - 1
			eq("order: bad_family before locked", why(poor, "Nope", any, Config.SHELF_CAP, T2), "bad_family")
			eq("order: locked before not_in_stock / shelf / coins", why(poor, key, any, Config.SHELF_CAP, T2), "locked")
			poor.rebirths = n
			eq("order: at the tier, not_in_stock again", why(poor, key, any, Config.SHELF_CAP, T2), "not_in_stock")
			-- garbage / missing profile.rebirths reads 0; a fraction is floored
			for i, g in { "x", -3, 0 / 0, math.huge, {}, false } do
				eq("garbage rebirths " .. i .. " reads 0 (locked)", why(prof(g, 1e15), key, stocked(key) :: number, 0), if n > 0 then "locked" else "ok")
			end
			local noField = prof(nil, 1e15)
			eq("missing profile.rebirths reads 0 (locked)", why(noField, key, stocked(key) :: number, 0), "locked")
			eq("rebirths n - 0.1 is floored (locked)", why(prof(n - 0.1, 1e15), key, stocked(key) :: number, 0), "locked")
			eq("rebirths n + 0.9 is floored to n (ok)", why(prof(n + 0.9, 1e15), key, stocked(key) :: number, 0), "ok")
		end
		-- a row with no `rebirths` field behaves as today; lineup, hash and prices ignore the field
		local T3 = deepCopy(T)
		for _, row in T3.SHOP do
			row.rebirths = nil
		end
		local now = (SPEC_START + 5) * W + 3
		local v0 = Shop.view(prof(0, 1e15), now, T3)
		local anyLocked = false
		for _, o in v0.offers do
			anyLocked = anyLocked or o.state == "locked" or o.unlock ~= nil
		end
		check("no rebirths field: nothing is locked", not anyLocked)
		check("no rebirths field: view = a max-rebirths view of the live Tuning", deepEqual(v0, Shop.view(prof(99, 1e15), now, T)))
		local same = true
		for i = SPEC_START, SPEC_START + 499 do
			same = same and deepEqual(Shop.lineup(i, T3), Shop.lineup(i, T))
		end
		check("the rebirths field changes no lineup (500 windows)", same)
		-- rebirths 0: per Egg Shop vendor, buyable vs locked rows match the tiers
		local v = Shop.view(prof(0, 1e15), now, T)
		for _, vend in Shop.EGG_SHOP do
			local wantLocked, gotLocked, total = 0, 0, 0
			for _, o in Shop.forVendor(v.offers, vend) do
				total += 1
				wantLocked += if tier(o.key) > 0 then 1 else 0
				gotLocked += if o.state == "locked" then 1 else 0
			end
			eq(vend .. " at rebirths 0: locked rows = rows with a tier above 0 (of " .. total .. ")", gotLocked, wantLocked)
		end
		eq("STATES lists locked", table.find(Shop.STATES, "locked") ~= nil, true)
	end)

	-- M13P2 B50 (R13-16, contract P2-P4) + M13P3 B72: Standard = the eight ladder rows in ladder order; Premium = exactly
	-- the Void row, now SOLD (contract 4B): refused `locked` at 0 Charters and changes nothing; sells at 1 for 100,000
	-- (+10 % per purchase, at most 200,000); 1 or 2 per window; Santa = Christmas.
	run("M13P3 B72 vendors: Standard eight, Premium the Void Egg, Santa Christmas", function()
		if not liveReady() then
			check("live Tuning", false)
			return
		end
		local T = LiveTuning
		Events.override = {}
		local function keys(list: { any }): string
			local out = {}
			for _, o in list do
				table.insert(out, tostring(o.key))
			end
			return table.concat(out, ",")
		end
		local function prof(rebirths: number, coins: number): any
			return { coins = coins, lifetimeCoins = 0, rebirths = rebirths, shop = { window = 0, bought = {}, count = {} }, shelf = {} }
		end
		local now = (SPEC_START + 9) * W + 5
		for _, rb in { 0, 1, 4 } do
			local v = Shop.view(prof(rb, 1e300), now, T)
			local tag = " (rebirths " .. rb .. ")"
			eq("standard = the eight ladder rows in ladder order" .. tag, keys(Shop.forVendor(v.offers, "standard")), table.concat(LADDER, ","))
			eq("premium = exactly {Void}" .. tag, keys(Shop.forVendor(v.offers, "premium")), "Void")
			eq("santa = exactly {Christmas}" .. tag, keys(Shop.forVendor(v.offers, "santa")), "Christmas")
			eq("every offer belongs to one of the three" .. tag, #v.offers, #LADDER + 2)
		end
		check("Void is not in SHOP_LADDER but a valid row", table.find(T.SHOP_LADDER, "Void") == nil
			and table.find(Shop.families(T), "Void") ~= nil and Shop.resolveKey("Void", T) == "Void")
		check("no row has the old `soon` flag; STATES / ERRORS have no soon / coming_soon", (function()
			for _, r in T.SHOP do
				if r.soon ~= nil then
					return false
				end
			end
			return true
		end)() and table.find(Shop.STATES, "soon") == nil and table.find(Shop.ERRORS, "coming_soon") == nil)
		-- the offer at 0 and at 1 Charter
		local lo = offerOf(Shop.view(prof(0, 0), now, T), "Void")
		-- M14 P3 S1: priced 60 gems, flat (was 100,000 coins + 10 %)
		check("Void offer at 0 Charters: locked, unlock 1, priced 60 gems, odds shown", lo ~= nil and lo.state == "locked" and lo.unlock == 1
			and lo.price == 60 and lo.nextPrice == 60 and lo.currency == "gems" and lo.egg == "void" and lo.name == "Void egg" and lo.vendor == "premium"
			and type(lo.odds) == "table" and #lo.odds.byBuilding == 7 and lo.topRarity == "Celestial", if lo then tostring(lo.state) else "missing")
		local un = offerOf(Shop.view(prof(1, 0), now, T), "Void")
		check("Void offer at 1 Charter: not locked, no unlock", un ~= nil and un.state ~= "locked" and un.unlock == nil)
		if lo then
			local d = Eggs.displayOdds("void")
			local same = #lo.odds.byBuilding == #d.byBuilding
			for i, row in d.byBuilding do
				same = same and lo.odds.byBuilding[i].id == row.id and lo.odds.byBuilding[i].tenths == row.tenths
			end
			check("Void offer odds = Eggs.displayOdds (the roll table)", same)
			local texts = {}
			for i, b in lo.odds.byBuilding do
				texts[i] = b.text
			end
			eq("Void offer odds texts", table.concat(texts, ","), "22%,22%,22%,12%,12%,5%,5%")
			eq("Void collection total 7", lo.collection.total, 7)
			eq("Void stamps book", lo.stamps.book, "void")
		end
		-- refused `locked` at 0 Charters, every way, profile deep-equal
		local cases = 0
		for _, coins in { 0, 1e9 } do
			for _, shelf in { 0, Config.SHELF_CAP } do
				local p = prof(0, coins)
				local before = deepCopy(p)
				local ok, err = Shop.canBuy(p, "Void", now, shelf, T, Config)
				local threw, msg = raises(function()
					Shop.applyPurchase(p, "Void", now, T)
				end)
				local tag = string.format("coins %g shelf %d", coins, shelf)
				check("canBuy Void at 0 Charters = locked (" .. tag .. ")", ok == false and err == "locked", tostring(err))
				check("applyPurchase Void at 0 Charters raises locked, profile deep-equal (" .. tag .. ")", threw
					and string.find(msg, "locked", 1, true) ~= nil and deepEqual(before, p), msg)
				cases += 1
			end
		end
		eq("Void asked 4 ways at 0 Charters", cases, 4)
		-- sells at 1 Charter: M14 P3 S1: a flat 60 gems per egg (was 10 % per purchase up to 200,000 coins); 1 or 2 per window
		local p = prof(1, 1e12)
		p.gems = 1e6
		local paid = {}
		local k = 0
		local i = SPEC_START
		while #paid < 13 and i < SPEC_START + 100 do
			local t2 = i * W + 1
			local stock = Shop.lineup(i, T).Void.qty
			for _ = 1, math.min(stock, 13 - #paid) do
				k += 1
				local before, coinsBefore = p.gems, p.coins
				local price = Shop.applyPurchase(p, "Void", t2, T)
				check("Void buy " .. k .. " charges exactly the shown gem price, coins untouched", before - p.gems == price
					and price == Shop.price("Void", k - 1, T) and p.coins == coinsBefore)
				table.insert(paid, price)
			end
			if p.shop.bought.Void == stock then
				check("Void window " .. (i - SPEC_START) .. ": stock " .. stock .. " then limit_reached",
					(select(2, Shop.canBuy(p, "Void", t2, 0, T, Config))) == "limit_reached")
			end
			i += 1
		end
		eq("Void prices paid (13 buys)", table.concat(paid, ","),
			"60,60,60,60,60,60,60,60,60,60,60,60,60") -- M14 P3 S1: flat
		local q1, q2, other = 0, 0, 0
		for j = SPEC_START, SPEC_START + 1999 do
			local o = Shop.lineup(j, T).Void
			local q = o and o.qty
			if q == 1 then
				q1 += 1
			elseif q == 2 then
				q2 += 1
			else
				other += 1
			end
		end
		check("Void stock 1 or 2 in every one of 2,000 windows (both occur)", other == 0 and q1 > 0 and q2 > 0, string.format("%d / %d / %d", q1, q2, other))
		local poor = prof(1, 99999)
		poor.gems = 59 -- M14 P3 S1: a gem row: 59 gems (and any coins) is one short
		eq("Void at 1 Charter with 59 gems (and 99,999 coins): not_enough_gems", (select(2, Shop.canBuy(poor, "Void", now, 0, T, Config))), "not_enough_gems")
	end)

	table.insert(lines, string.format("SUMMARY %d passed, %d failed", passed, failed))
	return { passed = passed, failed = failed, lines = lines }
end
