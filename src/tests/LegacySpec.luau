--!strict
-- Legacy saves through the free-build pass (worker 12; docs/FREEBUILD_PASS.md section 1 "Retired" and section 2).
-- Usage: require(LegacySpec)(Shared, Rules?, FixturesLegacy?) -> { passed, failed, lines }
--   Shared = the shared modules by name (Config, Buildings, Eggs, Blueprint, Shop, Tuning, CityLevel, Land, Footprint, ...).
--   Rules / FixturesLegacy: pass them when you have them (studio/RunTests.luau can, like RulesSpec); when they are nil the
--   spec loads ServerScriptService.HAC.Rules / .FixturesLegacy with `require` (under RunTests that is its Source loader,
--   so the same Rules table RulesSpec used) and calls Rules.init(Shared). Pure otherwise: fake clock, seeded rolls.
-- What it proves, for every save in FixturesLegacy (one per historical era + a rich collector + a damaged free-pose save):
--   * load (Rules.onLoad, the real join path) loses nothing: eggs by uid / type (shelf + cradles, timers), buildings by id
--     (placed + storage), owned, stamps in every book, first-egg flags, placed poses (identical, except the designed
--     repairs of legacy_freepose), decor ownership; new theme books / flags at 0 / false
--   * old shop history moves untouched to shopLegacy, active rows keep theirs, new rows gain nothing
--   * City Level never drops, XP never changes on load (no farming), no first_place / signature / city_xp event on load
--   * a second load and migrate x2 change nothing; publicState builds and lists retired themes / books the player holds
--   * every held egg (shelf and cradle) warms for its own time and hatches its own pool
-- and, separately: every retired egg type hatched 2,000 times through Rules.Hatch with a seeded LCG gives ONLY its frozen
-- old pool with the exact counts of a Python mirror (old `modern` reaches both Celestials); 200,000 `contemporary` rolls
-- never give a Celestial or a Modern Avenue building; BuyEgg refuses every retired / stale row key with "egg_retired"
-- and changes nothing; unknown egg types / building ids never break publicState and are never deleted.
-- M10 (A25): FixturesLegacy.xmas_event (a save made during the Christmas event) runs through the same load loop (S is in
-- 1970, so the event is OFF by its dates), and section "M10 xmas_event: event on / off" loads it with the Studio
-- override on and off: same profile, odds shown, the shop row only while on, the warm cradle egg hatches xm_; every
-- other legacy save shows no Christmas collection and gets the Christmas book only while the event is on.
-- Parity rows: python tools mirror (same LCG as CatalogSpec: s = (1664525 s + 1013904223) mod 2^32, r = s / 2^32;
-- Eggs.roll cumulative weights), computed by worker 12 for the frozen tables below.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }, RulesArg: any?, LegacyArg: any?): Result
	local Config = Shared.Config
	local Eggs = Shared.Eggs
	local Buildings = Shared.Buildings
	local Blueprint = Shared.Blueprint
	local Shop = Shared.Shop
	local Tuning = Shared.Tuning
	local CityLevel = Shared.CityLevel
	local Land = Shared.Land
	local Footprint = Shared.Footprint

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

	local function run(name: string, fn: () -> ())
		local ok, err = pcall(fn)
		if not ok then
			check(name .. " (raised)", false, err)
		end
	end

	-- Rules / FixturesLegacy ----------------------------------------------------------------------------------------
	local Rules: any, Legacy: any = RulesArg, LegacyArg
	if Rules == nil or Legacy == nil then
		pcall(function()
			local hac: any = game:GetService("ServerScriptService"):FindFirstChild("HAC")
			if hac then
				if Rules == nil and hac:FindFirstChild("Rules") then
					Rules = require(hac.Rules) :: any
				end
				if Legacy == nil and hac:FindFirstChild("FixturesLegacy") then
					Legacy = require(hac.FixturesLegacy) :: any
				end
			end
		end)
	end
	if type(Rules) ~= "table" or type(Legacy) ~= "table" or not (Eggs and Buildings and Blueprint and Shop and Tuning and CityLevel and Land and Footprint) then
		check("LegacySpec: Rules, FixturesLegacy and the shared modules are available", false,
			"pass (Shared, Rules, FixturesLegacy) or sync src/server/Rules.luau + FixturesLegacy.luau")
		return { passed = passed, failed = failed, lines = lines }
	end
	Rules.init(Shared)

	-- helpers -------------------------------------------------------------------------------------------------------
	local deepCopy = Rules.deepCopy

	local function deepEqual(a: any, b: any): boolean
		if type(a) ~= type(b) then
			return false
		end
		if type(a) ~= "table" then
			return a == b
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

	-- JSON-like round trip (what a DataStore keeps): strings / numbers / booleans / tables with string keys or 1..n arrays
	local function serialCopy(v: any, path: string): any
		local t = type(v)
		if t == "string" or t == "boolean" then
			return v
		elseif t == "number" then
			if v ~= v or v == math.huge or v == -math.huge then
				error("non-finite number at " .. path)
			end
			return v
		elseif t == "table" then
			local strKeys, intKeys = 0, 0
			for k in v do
				if type(k) == "string" then
					strKeys += 1
				elseif type(k) == "number" and k >= 1 and k == math.floor(k) then
					intKeys += 1
				else
					error("bad key type at " .. path)
				end
			end
			if strKeys > 0 and intKeys > 0 then
				error("mixed keys at " .. path)
			end
			if intKeys > 0 and intKeys ~= #v then
				error("sparse array at " .. path)
			end
			local out = {}
			for k, x in v do
				out[k] = serialCopy(x, path .. "." .. tostring(k))
			end
			return out
		end
		error("unserialisable " .. t .. " at " .. path)
	end
	local function roundTrip(label: string, p: any): any
		local ok, res = pcall(serialCopy, p, "profile")
		check(label .. ": profile is DataStore-serialisable", ok, res)
		return if ok then res else deepCopy(p)
	end

	local function makeLcg(seed: number): () -> number
		local s = seed
		return function(): number
			s = (1664525 * s + 1013904223) % 4294967296
			return s / 4294967296
		end
	end
	local pmSeed = 777
	local function pmRand(): number
		pmSeed = (pmSeed * 16807) % 2147483647
		return pmSeed / 2147483647
	end
	local uidN = 0
	local function newUid(): string
		uidN += 1
		return "lgu" .. tostring(uidN)
	end
	local function ctx(now: number, rand: (() -> number)?): any
		return { now = now, rand = rand or pmRand, newUid = newUid, extra = { visitTargets = {} } }
	end

	local function count(t: any): number
		local n = 0
		for _ in t or {} do
			n += 1
		end
		return n
	end

	-- uid -> egg type, shelf and cradles
	local function eggsByUid(p: any): { [string]: string }
		local out: { [string]: string } = {}
		for _, e in p.shelf do
			out[e.eggUid] = e.eggType
		end
		for _, s in p.cradles.slots do
			if s then
				out[s.eggUid] = s.eggType
			end
		end
		return out
	end
	local function eggTypeCounts(p: any): { [string]: number }
		local out: { [string]: number } = {}
		for _, t in eggsByUid(p) do
			out[t] = (out[t] or 0) + 1
		end
		return out
	end
	-- building id -> copies held (placed + storage)
	local function buildingCounts(p: any): { [string]: number }
		local out: { [string]: number } = {}
		for _, it in p.plot.items do
			if type(it) == "table" and type(it.id) == "string" then
				out[it.id] = (out[it.id] or 0) + 1
			end
		end
		for id, n in p.storage do
			if type(n) == "number" and n > 0 then
				out[id] = (out[id] or 0) + n
			end
		end
		return out
	end

	-- independent statement of the publicState rule: a retired theme / book shows when the player holds anything of it
	local function holds(p: any, theme: string): boolean
		for _, id in Buildings.byTheme[theme] or {} do
			if p.owned[id] == true or (type(p.storage[id]) == "number" and p.storage[id] > 0) then
				return true
			end
		end
		for _, it in p.plot.items do
			local b = Buildings.byId[it.id]
			if b and b.theme == theme then
				return true
			end
		end
		local book = Blueprint.canonicalBook(theme)
		if book and type(p.stamps[book]) == "number" and p.stamps[book] > 0 then
			return true
		end
		for _, t in eggsByUid(p) do
			if Eggs.themeOf(t) == theme then
				return true
			end
		end
		return false
	end

	local RETIRED_KEYS: { string } = Shop.RETIRED_KEYS
		or { "Green", "Home", "Shop", "Garden", "Cottage", "Market", "Storybook", "WildWest", "Modern", "Seaside" }
	local IS_RETIRED_KEY: { [string]: boolean } = {}
	for _, k in RETIRED_KEYS do
		IS_RETIRED_KEY[k] = true
	end
	local NEW_THEMES = { "contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial" }
	local LOAD_EVENTS_FORBIDDEN = { first_place = true, signature = true, city_xp = true, city_level = true }

	-- The retired egg tables as they were before the free-build pass (copied from Eggs.luau at the suburban-pass
	-- checkpoint): pool in roll order with weights, hatch seconds, first-egg seconds (nil = Config's 60 s), theme, book,
	-- first-egg key. Rolls below must stay inside these pools.
	local FROZEN: { [string]: any } = {
		sprout = { theme = "garden", book = "Green", key = "Green", hatch = 300, first = nil, w = {
			{ "oak_tree", 30 }, { "flower_garden", 30 }, { "lily_pond", 16 }, { "topiary_arch", 16 }, { "rainbow_fountain", 8 } } },
		cozy = { theme = "cottage", book = "Home", key = "Home", hatch = 900, first = nil, w = {
			{ "cozy_cottage", 32 }, { "brick_rowhouse", 32 }, { "blue_townhouse", 15 }, { "treehouse_flat", 15 }, { "clocktower_manor", 6 } } },
		market = { theme = "marketstreet", book = "Shop", key = "Shop", hatch = 1800, first = nil, w = {
			{ "corner_bakery", 32 }, { "fruit_stand", 32 }, { "book_nook", 15 }, { "ice_cream_parlor", 15 }, { "grand_market_hall", 6 } } },
		storybook = { theme = "storybook", book = "storybook", key = "storybook", hatch = 1800, first = 180, w = {
			{ "st_toadstool_cottage", 400 }, { "st_teapot_tearoom", 400 }, { "st_boot_house", 75 }, { "st_wishing_well", 75 },
			{ "st_cuckoo_clock_shop", 22 }, { "st_hedge_maze", 22 }, { "st_beanstalk_house", 3 }, { "st_starlight_library", 3 } } },
		wildwest = { theme = "wildwest", book = "wildwest", key = "wildwest", hatch = 2700, first = 300, w = {
			{ "ww_adobe_casita", 350 }, { "ww_general_store", 350 }, { "ww_pueblo_tower", 110 }, { "ww_soda_parlor", 110 },
			{ "ww_goldwind_mill", 35 }, { "ww_sunset_depot", 35 }, { "ww_starfall_lodge", 5 }, { "ww_sunstone_observatory", 5 } } },
		modern = { theme = "modern", book = "modern", key = "modern", hatch = 2700, first = 300, w = {
			{ "md_maple_bungalow", 350 }, { "md_corner_cafe", 350 }, { "md_balcony_row", 110 }, { "md_pocket_park", 110 },
			{ "md_lantern_lofts", 35 }, { "md_skylight_market", 35 }, { "md_aurora_tower", 5 }, { "md_garden_spire", 5 } } },
		seaside = { theme = "seaside", book = "seaside", key = "seaside", hatch = 3600, first = 300, w = {
			{ "ss_beach_hut", 250 }, { "ss_shell_shop", 250 }, { "ss_boathouse", 150 }, { "ss_tide_pool_park", 150 },
			{ "ss_carousel_pier", 75 }, { "ss_kite_dunes", 75 }, { "ss_ferris_wheel", 25 }, { "ss_coral_lighthouse", 25 } } },
		-- QA 23 lead ruling: the Suburban egg as sold before the free-build retune (suburban-pass checkpoint Eggs.luau),
		-- kept for eggs owned before the pass as egg type `suburban_classic`
		suburban_classic = { theme = "suburban", book = "suburban", key = "suburban", hatch = 300, first = 20, w = {
			{ "sb_porch_bungalow", 170 }, { "sb_cape_cottage", 170 }, { "sb_maple_ranch", 170 }, { "sb_twin_gable", 170 },
			{ "sb_foursquare", 55 }, { "sb_stone_cottage", 55 }, { "sb_garden_colonial", 55 }, { "sb_dormer_house", 55 },
			{ "sb_wraparound", 30 }, { "sb_turret_house", 30 }, { "sb_stonegate_lodge", 30 }, { "sb_lantern_estate", 10 } } },
	}
	-- the eggs a save must hold after load: exactly as saved, except that a save written before the free-build retune
	-- (no profile.migrations.freebuildEggs) has every `suburban` egg (shelf and cradles) as `suburban_classic`
	local function expectedEggs(saved: any): any
		local want = deepCopy(saved)
		if type(saved.migrations) == "table" and saved.migrations.freebuildEggs == true then
			return want
		end
		for _, e in want.shelf do
			if e.eggType == "suburban" then
				e.eggType = "suburban_classic"
			end
		end
		for _, s in want.cradles.slots do
			if s and s.eggType == "suburban" then
				s.eggType = "suburban_classic"
			end
		end
		return want
	end
	local RETIRED_EGGS = { "sprout", "cozy", "market", "storybook", "wildwest", "modern", "seaside" }
	-- 2,000 seeded hatches through Rules.Hatch: seed and exact counts per pool position (Python mirror)
	local PARITY: { [string]: { seed: number, counts: { number } } } = {
		sprout = { seed = 41001, counts = { 622, 569, 346, 306, 157 } },
		cozy = { seed = 41002, counts = { 664, 626, 306, 301, 103 } },
		market = { seed = 41003, counts = { 661, 636, 294, 287, 122 } },
		storybook = { seed = 41004, counts = { 748, 836, 166, 140, 41, 56, 3, 10 } },
		wildwest = { seed = 41005, counts = { 692, 656, 233, 243, 87, 72, 10, 7 } },
		modern = { seed = 41006, counts = { 703, 688, 212, 226, 82, 73, 10, 6 } },
		seaside = { seed = 41007, counts = { 506, 480, 292, 297, 159, 157, 54, 55 } },
	}
	local HATCHES = 2000

	local function poolSet(eggType: string): { [string]: boolean }
		local out: { [string]: boolean } = {}
		local f = FROZEN[eggType]
		if f then
			for _, w in f.w do
				out[w[1]] = true
			end
		else
			for _, w in (Eggs.types[eggType] and Eggs.types[eggType].weights) or {} do
				if w.weight > 0 then
					out[w.id] = true
				end
			end
		end
		return out
	end

	local S = 2000000
	local LOAD = S + (Legacy.SAVED_AGO or 200)
	local W = Shop.windowIndex(LOAD, Tuning)

	-- 0. the retired tables are byte-for-byte the frozen ones ------------------------------------------------------------
	run("frozen retired egg tables", function()
		for _, egg in RETIRED_EGGS do
			local t = Eggs.types[egg]
			local f = FROZEN[egg]
			local same = t ~= nil and #t.weights == #f.w and t.hatchSeconds == f.hatch and t.firstHatchSeconds == f.first
				and Eggs.themeOf(egg) == f.theme and Eggs.firstKey(egg) == f.key and t.starter == false
			if same then
				for i, w in f.w do
					same = same and t.weights[i].id == w[1] and t.weights[i].weight == w[2] and Blueprint.bookOf(w[1]) == f.book
				end
			end
			check("frozen: " .. egg .. " keeps its old pool, weights, order, times, theme, book, first-egg key", same)
			check("frozen: " .. egg .. " is retired and not sold", Eggs.isRetired(egg) and not Eggs.isActive(egg) and (function()
				for _, d in Tuning.SHOP do
					if type(d) == "table" and d.egg == egg then
						return false
					end
				end
				return true
			end)())
		end
		check("frozen: old modern has its two Celestials", Buildings.byId.md_aurora_tower.rarity == "Celestial"
			and Buildings.byId.md_garden_spire.rarity == "Celestial" and Eggs.topRarity("modern") == "Celestial")
		check("frozen: contemporary has no Celestial and no Modern Avenue building", Eggs.topRarity("contemporary") ~= "Celestial" and (function()
			for _, w in Eggs.types.contemporary.weights do
				local b = Buildings.byId[w.id]
				if not b or b.theme ~= "contemporary" or b.rarity == "Celestial" then
					return false
				end
			end
			return true
		end)())
		check("names: old modern and new contemporary never share a player name", Eggs.nameOf("modern") ~= Eggs.nameOf("contemporary")
			and Buildings.themeName("modern") ~= Buildings.themeName("contemporary") and Eggs.themeOf("modern") == "modern"
			and Eggs.themeOf("contemporary") == "contemporary", Eggs.nameOf("modern") .. " / " .. Eggs.nameOf("contemporary"))
		check("lookups: old buildings still map to their retired egg", Eggs.eggFor("md_aurora_tower") == "modern"
			and Rules.rollableEgg("md_garden_spire") == "modern" and Rules.rollableEgg("ww_starfall_lodge") == "wildwest"
			and Rules.rollableEgg("oak_tree") == "sprout")
	end)

	-- 1. every legacy save through the real load path ---------------------------------------------------------------------
	local loaded: { [string]: any } = {}
	for _, name in Legacy.ORDER do
		run("load " .. name, function()
			local build = Legacy.saves[name]
			local saved = build(S, W)
			local p = roundTrip(name .. " (saved)", deepCopy(saved))
			local events, away = Rules.onLoad(p, LOAD, ctx(LOAD))
			loaded[name] = p
			local e = Legacy.EXPECT[name] or {}

			-- eggs (as saved; pre-retune Suburban eggs as suburban_classic, QA 23 ruling)
			local wantEggs = expectedEggs(saved)
			check(name .. ": eggs by uid and type exactly as saved", deepEqual(eggsByUid(wantEggs), eggsByUid(p)))
			check(name .. ": eggs by type (deep count)", deepEqual(eggTypeCounts(wantEggs), eggTypeCounts(p)))
			check(name .. ": shelf exactly as saved (order, uids, types)", deepEqual(wantEggs.shelf, p.shelf))
			check(name .. ": free-build egg marker set on load", type(p.migrations) == "table" and p.migrations.freebuildEggs == true)
			check(name .. ": cradle eggs keep slot, type and timers", (function()
				for i = 1, 3 do
					local s = wantEggs.cradles.slots[i]
					if s then
						if not deepEqual(s, p.cradles.slots[i]) then
							return false
						end
					elseif p.cradles.slots[i] then
						return false
					end
				end
				return true
			end)())
			check(name .. ": egg count " .. tostring(e.eggs), e.eggs == nil or count(eggsByUid(p)) == e.eggs, count(eggsByUid(p)))
			-- buildings
			check(name .. ": buildings by id, placed + storage (deep count)", deepEqual(buildingCounts(saved), buildingCounts(p)))
			check(name .. ": owned exactly as saved", deepEqual(saved.owned, p.owned))
			-- stamps and first-egg flags: every saved book / flag kept, new ones 0 / false
			check(name .. ": every saved stamp book kept, new books 0", (function()
				for k, v in saved.stamps do
					if p.stamps[k] ~= v then
						return false
					end
				end
				for k, v in p.stamps do
					if saved.stamps[k] == nil and v ~= 0 then
						return false
					end
				end
				for _, th in NEW_THEMES do
					if saved.stamps[th] == nil and p.stamps[th] ~= 0 then
						return false
					end
				end
				return true
			end)())
			check(name .. ": first-egg flags kept, new themes false", (function()
				for k, v in saved.firstRandomDone do
					if p.firstRandomDone[k] ~= v then
						return false
					end
				end
				for _, th in NEW_THEMES do
					if saved.firstRandomDone[th] == nil and p.firstRandomDone[th] ~= false then
						return false
					end
				end
				return true
			end)())
			check(name .. ": hatchLog kept", deepEqual(saved.hatchLog, p.hatchLog))
			-- placed items
			if name ~= "legacy_freepose" then
				check(name .. ": placed buildings and decor with identical poses", deepEqual(saved.plot, p.plot))
			end
			check(name .. ": decor ownership never lower than saved (placed + owned)", (function()
				local want: { [string]: number } = {}
				for id, n in (saved.decorOwned or {}) :: any do
					want[id] = n
				end
				for _, d in saved.plot.decor do
					local placed = 0
					for _, d2 in saved.plot.decor do
						if d2.id == d.id then
							placed += 1
						end
					end
					want[d.id] = math.max(want[d.id] or 0, placed)
				end
				for id, n in want do
					if (p.decorOwned[id] or 0) < n then
						return false
					end
				end
				return true
			end)())
			-- every placed item that stays is valid, consistent, inside the land and overlaps nothing
			check(name .. ": every placed item has a valid, consistent pose inside its land and overlaps nothing", (function()
				local bounds = Land.bounds(Land.level(p, Tuning), Tuning)
				local rects = {}
				for _, pair in { { p.plot.items, "building" }, { p.plot.decor, "decor" } } do
					for _, it in pair[1] do
						local cx, cz, rot = Footprint.pose(it)
						if not Footprint.valid(cx, cz, rot) then
							return false
						end
						local lx, lz, lr = Footprint.legacy(cx, cz, rot)
						if it.x ~= lx or it.z ~= lz or (it.r or 0) ~= lr then
							return false
						end
						local rect = Footprint.rect(it, pair[2])
						if not Footprint.insideBounds(rect, bounds) then
							return false
						end
						for _, other in rects do
							if Footprint.overlaps(rect, other) then
								return false
							end
						end
						table.insert(rects, rect)
					end
				end
				return true
			end)())

			-- shop history
			if type(saved.shop) == "table" then
				check(name .. ": retired row history moved untouched to shopLegacy, active rows kept", (function()
					local moved = false
					for _, field in { "count", "bought" } do
						for k, v in saved.shop[field] or {} do
							if IS_RETIRED_KEY[k] then
								moved = true
								local had = saved.shopLegacy and saved.shopLegacy[field] and saved.shopLegacy[field][k]
								if type(p.shopLegacy) ~= "table" or p.shopLegacy[field][k] ~= (if had ~= nil then had else v) then
									return false
								end
								if had == nil and p.shop[field][k] ~= nil then
									return false
								end
							elseif p.shop[field][k] ~= v then
								return false
							end
						end
					end
					if moved and p.shopLegacy.window ~= (if saved.shopLegacy then saved.shopLegacy.window else saved.shop.window) then
						return false
					end
					if not moved and not deepEqual(saved.shopLegacy, p.shopLegacy) then
						return false
					end
					return p.shop.window == saved.shop.window
				end)(), p.shopLegacy and "legacy keys " .. count(p.shopLegacy.count) or "no shopLegacy")
				check(name .. ": new rows gain nothing from old history", (function()
					for _, row in Shop.families(Tuning) do
						if (p.shop.count[row] or 0) ~= ((saved.shop.count or {})[row] or 0) then
							return false
						end
						if (p.shop.bought[row] or 0) ~= ((saved.shop.bought or {})[row] or 0) then
							return false
						end
					end
					return Shop.priceFor(p, "Contemporary", Tuning) == Shop.price("Contemporary", (saved.shop.count or {}).Contemporary or 0, Tuning)
				end)())
			else
				check(name .. ": a save without a shop gets no shopLegacy", p.shopLegacy == nil)
			end

			-- City Level: never drops, XP never changes on load; back-filled once for saves without a city
			if type(saved.city) == "table" then
				check(name .. ": City XP unchanged by load (no farming)", p.city.xp == saved.city.xp, p.city.xp)
				check(name .. ": City Level kept (never lower)", p.city.level >= saved.city.level
					and p.city.level == math.max(saved.city.level, CityLevel.levelFor(saved.city.xp)), p.city.level)
				check(name .. ": distinct / tiers / signatures exactly as saved", deepEqual(saved.city.distinct, p.city.distinct)
					and deepEqual(saved.city.tiers, p.city.tiers) and deepEqual(saved.city.signatures, p.city.signatures))
			end
			check(name .. ": City Level " .. tostring(e.level), e.level == nil or Rules.cityScore(p) == e.level, Rules.cityScore(p))
			-- load events
			check(name .. ": loading fires no first_place / signature / city_xp / city_level", (function()
				for _, ev in events do
					if LOAD_EVENTS_FORBIDDEN[ev.kind] then
						return false
					end
				end
				return true
			end)())
			check(name .. ": away summary built", type(away) == "table" and type(away.eggsReady) == "number")
			-- expectations
			check(name .. ": tutorial step " .. tostring(e.step), e.step == nil or p.tutorial.step == e.step, p.tutorial.step)
			check(name .. ": cradles unlocked " .. tostring(e.unlocked), e.unlocked == nil or p.cradles.unlocked == e.unlocked, p.cradles.unlocked)
			check(name .. ": land level " .. tostring(e.land), e.land == nil or p.land.level == e.land, p.land.level)
			check(name .. ": Maple Lane flag kept", e.mapleLane == nil or p.goals.mapleLane == e.mapleLane)

			-- a second load (reconnect) changes nothing owned and adds no XP; migrate twice = once
			local q = roundTrip(name .. " (reloaded)", deepCopy(p))
			local events2 = Rules.onLoad(q, LOAD + 60, ctx(LOAD + 60))
			check(name .. ": second load keeps everything (plot, storage, owned, eggs, stamps, flags, shop, shopLegacy, decor, city)",
				deepEqual(q.plot, p.plot) and deepEqual(q.storage, p.storage) and deepEqual(q.owned, p.owned)
					and deepEqual(q.shelf, p.shelf) and deepEqual(q.cradles, p.cradles) and deepEqual(q.stamps, p.stamps)
					and deepEqual(q.firstRandomDone, p.firstRandomDone) and deepEqual(q.shop, p.shop)
					and deepEqual(q.shopLegacy, p.shopLegacy) and deepEqual(q.decorOwned, p.decorOwned) and deepEqual(q.city, p.city))
			check(name .. ": second load fires no City / placement event", (function()
				for _, ev in events2 do
					if LOAD_EVENTS_FORBIDDEN[ev.kind] then
						return false
					end
				end
				return true
			end)())
			local a = deepCopy(saved)
			Rules.migrate(a, LOAD, ctx(LOAD))
			local once = deepCopy(a)
			Rules.migrate(a, LOAD + 500, ctx(LOAD + 500))
			check(name .. ": migrate twice = once", deepEqual(once, a))

			-- publicState
			local okS, st = pcall(Rules.publicState, p, LOAD)
			check(name .. ": publicState builds", okS, st)
			if okS then
				check(name .. ": collection lists the active eight first (ladder order), then held retired themes", (function()
					local order = st.collectionOrder
					if type(order) ~= "table" then
						return false
					end
					for i, th in Buildings.THEMES do
						if order[i] ~= th or not st.collection[th] or st.collection[th].retired ~= false then
							return false
						end
					end
					for _, th in Buildings.RETIRED_THEMES do
						local c = st.collection[th]
						if holds(p, th) ~= (c ~= nil) then
							return false
						end
						if c and (c.retired ~= true or c.name ~= Buildings.themeName(th) or c.total ~= #Buildings.byTheme[th]) then
							return false
						end
					end
					return #order == count(st.collection)
				end)(), st.collectionOrder and table.concat(st.collectionOrder, ","))
				check(name .. ": books: active eight first, retired books the player holds (stamps intact)", (function()
					local listed: { [string]: any } = {}
					for i, bk in st.books do
						listed[bk.book] = bk
						if i <= #Blueprint.ACTIVE_BOOKS and bk.book ~= Blueprint.ACTIVE_BOOKS[i] then
							return false
						end
					end
					for _, book in Blueprint.RETIRED_BOOKS do
						local th = Blueprint.themeOfBook(book) :: string
						local bk = listed[book]
						if holds(p, th) ~= (bk ~= nil) then
							return false
						end
						if bk and (bk.retired ~= true or bk.stamps ~= (p.stamps[book] or 0)) then
							return false
						end
						if (saved.stamps[book] or 0) > 0 and bk == nil then
							return false -- saved stamps are always visible
						end
					end
					return true
				end)())
				check(name .. ": shelf view keeps each egg's own type, name and retired flag", (function()
					for i, ev in st.shelf do
						local e0 = p.shelf[i]
						if ev.eggType ~= e0.eggType or ev.retired ~= Eggs.isRetired(e0.eggType) or ev.name ~= Eggs.nameOf(e0.eggType) then
							return false
						end
					end
					return #st.shelf == #p.shelf
				end)())
			end

			-- every held egg warms for its own time and hatches its own pool (on a copy)
			do
				local h = deepCopy(p)
				local ok, detail = true, ""
				for i = 1, h.cradles.unlocked do
					local s = h.cradles.slots[i]
					if s then
						local before = Rules.deepCopy(h)
						local early = Rules.apply(h, "Hatch", { cradle = i, eggUid = s.eggUid }, ctx(s.readyAt - 1))
						if s.readyAt - 1 >= LOAD and (early.ok or early.err ~= "not_ready" or not deepEqual(before, h)) then
							ok, detail = false, "early hatch of " .. s.eggUid
						end
						local r = Rules.apply(h, "Hatch", { cradle = i, eggUid = s.eggUid }, ctx(math.max(LOAD, s.readyAt)))
						local b = r.ok and Buildings.byId[r.result.buildingId]
						if not (b and poolSet(s.eggType)[b.id] and b.theme == Eggs.themeOf(s.eggType)) then
							ok, detail = false, s.eggType .. " -> " .. tostring(r.ok and r.result.buildingId or r.err)
						end
					end
				end
				local shelfEggs = table.clone(h.shelf)
				for _, egg in shelfEggs do
					local key = Eggs.firstKey(egg.eggType)
					local spent = key == nil or h.firstRandomDone[key] == true
					local t0 = LOAD + 10
					local r = Rules.apply(h, "LoadCradle", { cradle = 1, eggUid = egg.eggUid }, ctx(t0))
					local f = FROZEN[egg.eggType]
					local want = Eggs.hatchSeconds(egg.eggType, spent)
					if f then
						want = if spent then f.hatch else (f.first or Config.FIRST_RANDOM_HATCH_SECONDS)
					end
					if not (r.ok and h.cradles.slots[1] and h.cradles.slots[1].readyAt == t0 + want and h.cradles.slots[1].eggType == egg.eggType) then
						ok, detail = false, "load " .. egg.eggType .. " " .. tostring(r.err)
						break
					end
					local hr = Rules.apply(h, "Hatch", { cradle = 1, eggUid = egg.eggUid }, ctx(t0 + want))
					local b = hr.ok and Buildings.byId[hr.result.buildingId]
					if not (b and poolSet(egg.eggType)[b.id] and b.theme == Eggs.themeOf(egg.eggType)) then
						ok, detail = false, egg.eggType .. " -> " .. tostring(hr.ok and hr.result.buildingId or hr.err)
						break
					end
				end
				check(name .. ": every held egg warms for its own time and hatches its own pool", ok, detail)
			end
		end)
	end

	-- 2. legacy_freepose: the designed pose repairs ----------------------------------------------------------------------
	run("free-pose repair", function()
		local saved = Legacy.saves.legacy_freepose(S, W)
		local p = loaded.legacy_freepose
		if not p then
			check("free-pose: loaded", false)
			return
		end
		local byId: { [string]: any } = {}
		for _, it in p.plot.items do
			byId[it.id] = it
		end
		for id, want in Legacy.POSE_EXPECT do
			if want == "storage" then
				check("free-pose: " .. id .. " (overlapping, no free legacy cell) went back to storage, not deleted", byId[id] == nil
					and p.storage[id] == ((saved.storage[id] or 0) + 1) and p.owned[id] == true, p.storage[id])
			else
				local w = table.clone(want)
				w.id = id
				check("free-pose: " .. id .. " -> " .. (if want.cx then "free pose kept" else "legacy cell"), deepEqual(w, byId[id]),
					byId[id] and string.format("x=%s z=%s r=%s cx=%s cz=%s rot=%s", tostring(byId[id].x), tostring(byId[id].z),
						tostring(byId[id].r), tostring(byId[id].cx), tostring(byId[id].cz), tostring(byId[id].rot)) or "missing")
			end
		end
		check("free-pose: decor kept / back to the inventory", deepEqual(p.plot.decor, Legacy.DECOR_EXPECT.kept)
			and deepEqual(p.decorOwned, saved.decorOwned))
		local st = Rules.publicState(p, LOAD)
		local inv: { [string]: number } = {}
		for _, d in st.inventory.decor do
			inv[d.id] = d.count
		end
		-- M14 P1: the hedge (3, -1) now lies on level 1 and stays placed; only the flowerbed is in the inventory
		check("free-pose: the moved decor is in the inventory", inv.flowerbed == 1 and (inv.hedge or 0) == 0 and (inv.bench or 0) == 0)
		check("free-pose: the old modern and the new contemporary egg stay two different eggs", p.shelf[1].eggType == "contemporary"
			and p.shelf[2].eggType == "modern" and st.shelf[2].name ~= st.shelf[1].name)
		check("free-pose: an existing shopLegacy is never touched", deepEqual(p.shopLegacy, saved.shopLegacy))
	end)

	-- 3. 2,000 seeded hatches per retired egg type through Rules.Hatch -------------------------------------------------------
	run("seeded retired hatches", function()
		local base = loaded.legacy_rich_collector
		if not base then
			check("hatches: rich collector loaded", false)
			return
		end
		for _, egg in RETIRED_EGGS do
			local p = deepCopy(base)
			local rand = makeLcg(PARITY[egg].seed)
			local counts: { [string]: number } = {}
			local pool = poolSet(egg)
			local stampsBefore = deepCopy(p.stamps)
			local okAll, detail = true, ""
			for i = 1, HATCHES do
				p.cradles.slots[1] = { eggUid = "lg_roll_" .. egg .. "_" .. i, eggType = egg, startedAt = LOAD, readyAt = LOAD }
				local r = Rules.apply(p, "Hatch", { cradle = 1 }, ctx(LOAD, rand))
				if not r.ok then
					okAll, detail = false, tostring(r.err)
					break
				end
				local id = r.result.buildingId
				counts[id] = (counts[id] or 0) + 1
				if not pool[id] then
					okAll, detail = false, "foreign " .. tostring(id)
				end
			end
			check("hatch x" .. HATCHES .. " " .. egg .. ": only its old pool", okAll, detail)
			local exact, got = true, {}
			for i, w in FROZEN[egg].w do
				table.insert(got, tostring(counts[w[1]] or 0))
				exact = exact and (counts[w[1]] or 0) == PARITY[egg].counts[i]
			end
			check("hatch x" .. HATCHES .. " " .. egg .. ": exact counts = Python mirror (every pool building reached)", exact, table.concat(got, ","))
			local book = FROZEN[egg].book
			check("hatch x" .. HATCHES .. " " .. egg .. ": stamps only into its own (retired) book", (function()
				for k, v in p.stamps do
					if k ~= book and v ~= stampsBefore[k] then
						return false
					end
				end
				return p.stamps[book] > (stampsBefore[book] or 0)
			end)())
			if egg == "modern" then
				check("hatch: the OLD modern egg can still give its Celestials (Aurora Tower and Sky Garden Spire)",
					(counts.md_aurora_tower or 0) > 0 and (counts.md_garden_spire or 0) > 0,
					tostring(counts.md_aurora_tower) .. " / " .. tostring(counts.md_garden_spire))
			end
		end
		-- the new contemporary egg through Rules too (placeholder weights: no exact counts), and 200,000 raw rolls
		do
			local p = deepCopy(base)
			local rand = makeLcg(41008)
			local bad = 0
			for i = 1, HATCHES do
				p.cradles.slots[1] = { eggUid = "lg_roll_ct_" .. i, eggType = "contemporary", startedAt = LOAD, readyAt = LOAD }
				local r = Rules.apply(p, "Hatch", { cradle = 1 }, ctx(LOAD, rand))
				local b = r.ok and Buildings.byId[r.result.buildingId]
				if not (b and b.theme == "contemporary" and b.rarity ~= "Celestial") then
					bad += 1
				end
			end
			check("hatch x" .. HATCHES .. " contemporary: only Modern (contemporary) buildings, never a Celestial", bad == 0, bad)
		end
		local rand = makeLcg(41108)
		local cel, foreign = 0, 0
		for _ = 1, 200000 do
			local b = Buildings.byId[Eggs.roll("contemporary", rand())]
			if not b or b.theme ~= "contemporary" then
				foreign += 1
			elseif b.rarity == "Celestial" then
				cel += 1
			end
		end
		check("200,000 contemporary rolls: no Celestial, no Modern Avenue (md_) building", cel == 0 and foreign == 0, cel .. " / " .. foreign)
	end)

	-- 4. the rich collector's own eggs: types survive, warming / ready modern eggs hatch the old pool ------------------------
	run("rich collector eggs", function()
		local p = deepCopy(loaded.legacy_rich_collector)
		check("rich: cradle eggs are still the OLD modern / storybook types", p.cradles.slots[1].eggType == "modern"
			and p.cradles.slots[2].eggType == "modern" and p.cradles.slots[3].eggType == "storybook")
		local before = deepCopy(p)
		local r = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "lg_rc_m1" }, ctx(LOAD))
		check("rich: the warming modern egg is not ready yet (refused, nothing changed)", not r.ok and r.err == "not_ready" and deepEqual(before, p), r.err)
		r = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "lg_rc_m1" }, ctx(S + 2200, function(): number
			return 0.999 -- the top of the old modern table: Sky Garden Spire (Celestial)
		end))
		check("rich: the warming modern egg, once ready, can hatch an old Modern Avenue Celestial", r.ok
			and r.result.buildingId == "md_garden_spire" and r.result.theme == "modern" and r.result.rarity == "Celestial", r.ok and r.result.buildingId or r.err)
		-- retired books keep working: picks are paid from the stamps already earned, at the old prices
		local pk = deepCopy(loaded.legacy_rich_collector)
		local cost = Blueprint.costFor("md_pocket_park", Tuning)
		r = Rules.apply(pk, "BlueprintPick", { book = "modern", id = "md_pocket_park" }, ctx(LOAD))
		check("pick: the retired modern book still buys a Modern Avenue building with saved stamps", r.ok and cost ~= nil
			and pk.stamps.modern == 133 - (cost :: number) and pk.storage.md_pocket_park == 1, r.err)
		r = Rules.apply(pk, "BlueprintPick", { book = "garden", id = "lily_pond" }, ctx(LOAD))
		check("pick: the retired Garden Park book (alias of Green) still pays 24 from saved stamps", r.ok
			and pk.stamps.Green == 27 - Config.BLUEPRINT_COST and pk.storage.lily_pond == 1, r.err)
		-- a retired egg whose first-egg promise was never spent keeps its short first time
		local q = deepCopy(loaded.legacy_suburban)
		table.insert(q.shelf, { eggUid = "lg_ww_first", eggType = "wildwest" }) -- test copy only
		local free = if not q.cradles.slots[3] then 3 else nil
		if free then
			r = Rules.apply(q, "LoadCradle", { cradle = free, eggUid = "lg_ww_first" }, ctx(LOAD))
			check("first egg: an unspent retired key (wildwest) still gets its old first time (300 s)", r.ok
				and q.cradles.slots[free].readyAt == LOAD + FROZEN.wildwest.first and q.firstRandomDone.wildwest == true, r.err)
		end
	end)

	-- 4b. QA 23 lead ruling: Suburban eggs owned before the free-build retune keep their old odds and timers ---------------
	run("classic suburban eggs", function()
		local saved = Legacy.saves.legacy_suburban_eggs(S, W)
		local p = loaded.legacy_suburban_eggs
		if not p then
			check("classic suburban: fixture loaded", false)
			return
		end
		local f = FROZEN.suburban_classic
		-- the table: exactly the pre-retune one, retired, never sold, same theme / book / first-egg key / name / shell
		local t = Eggs.types.suburban_classic
		local same = t ~= nil and #t.weights == #f.w and t.hatchSeconds == f.hatch and t.firstHatchSeconds == f.first
			and Eggs.themeOf("suburban_classic") == f.theme and Eggs.firstKey("suburban_classic") == f.key and t.starter == false
		if same then
			for i, w in f.w do
				same = same and t.weights[i].id == w[1] and t.weights[i].weight == w[2] and Blueprint.bookOf(w[1]) == f.book
			end
		end
		check("classic suburban: table = pre-retune Suburban (weights, order, 300 s / first 20 s, theme, book, key)", same)
		check("classic suburban: retired, never sold, not in the shop ladder", Eggs.isRetired("suburban_classic") and not Eggs.isActive("suburban_classic")
			and table.find(Eggs.RANDOM_ORDER, "suburban_classic") == nil and (function()
				for _, d in Tuning.SHOP do
					if type(d) == "table" and d.egg == "suburban_classic" then
						return false
					end
				end
				return true
			end)())
		check("classic suburban: player name and shell", Eggs.nameOf("suburban_classic") == "Classic Suburban egg"
			and Eggs.artOf("suburban_classic") == "suburban" and Eggs.artOf("contemporary") == "contemporary")
		check("classic suburban: sb_ buildings still map to the active suburban egg", Eggs.eggFor("sb_lantern_estate") == "suburban"
			and Eggs.themeEgg("suburban") == "suburban")
		-- the load: shelf + warming + ready cradle retyped, uid / slot / timers identical; other eggs untouched
		check("classic suburban: shelf eggs retyped in place (uids, order), storybook untouched",
			p.shelf[1].eggUid == "lg_se_s1" and p.shelf[1].eggType == "suburban_classic"
				and p.shelf[2].eggUid == "lg_se_t1" and p.shelf[2].eggType == "storybook"
				and p.shelf[3].eggUid == "lg_se_s2" and p.shelf[3].eggType == "suburban_classic" and #p.shelf == 3)
		for i, uid in { "lg_se_w1", "lg_se_r1" } do
			local a, b = saved.cradles.slots[i], p.cradles.slots[i]
			check("classic suburban: cradle " .. i .. " (" .. uid .. ") same uid, slot and timers, now suburban_classic",
				b and b.eggUid == uid and b.eggType == "suburban_classic" and b.startedAt == a.startedAt and b.readyAt == a.readyAt)
		end
		check("classic suburban: the seaside egg in cradle 3 untouched", deepEqual(saved.cradles.slots[3], p.cradles.slots[3]))
		check("classic suburban: stamps, first-egg flags, buildings unchanged by the retype", p.stamps.suburban == saved.stamps.suburban
			and p.firstRandomDone.suburban == true and deepEqual(saved.owned, p.owned) and deepEqual(buildingCounts(saved), buildingCounts(p)))
		-- double load / migrate idempotent (the marker stops a second retype; an egg already classic stays classic)
		local q = roundTrip("classic suburban reload", deepCopy(p))
		table.insert(q.shelf, { eggUid = "lg_se_new", eggType = "suburban" }) -- bought after the marker (test copy)
		Rules.onLoad(q, LOAD + 30, ctx(LOAD + 30))
		Rules.onLoad(q, LOAD + 60, ctx(LOAD + 60))
		check("classic suburban: reloads keep the classic eggs and never retype an egg bought after the marker",
			q.shelf[1].eggType == "suburban_classic" and q.shelf[4].eggType == "suburban" and deepEqual(q.cradles, p.cradles))
		-- hatch: the warming one is not ready before its old readyAt; the ready one hatches now (stamps -> Suburban book)
		local h = deepCopy(p)
		local before = deepCopy(h)
		local r = Rules.apply(h, "Hatch", { cradle = 1, eggUid = "lg_se_w1" }, ctx(S + 249))
		check("classic suburban: the warming egg keeps its old timer (not ready at S + 249)", not r.ok and r.err == "not_ready" and deepEqual(before, h), r.err)
		local stampsBefore = h.stamps.suburban
		r = Rules.apply(h, "Hatch", { cradle = 2, eggUid = "lg_se_r1" }, ctx(LOAD, function(): number
			return 0.992 -- inside the top 1 % of the OLD table = Lantern Hill Estate (new table: top 0.5 % only)
		end))
		check("classic suburban: the ready egg hatches its old table (0.992 -> the Mythic), stamps into the Suburban book",
			r.ok and r.result.buildingId == "sb_lantern_estate" and h.stamps.suburban > stampsBefore, r.ok and r.result.buildingId or r.err)
		check("classic suburban: the same roll on a NEW suburban egg is not the Mythic (new odds)", Eggs.roll("suburban", 0.992) ~= "sb_lantern_estate")
		-- a shelf classic egg warms for the old 300 s (Suburban first egg already spent) and 20 s when it was not
		-- (on h: cradle 2 is free after the hatch above)
		local k = deepCopy(h)
		r = Rules.apply(k, "LoadCradle", { cradle = 2, eggUid = "lg_se_s1" }, ctx(LOAD))
		check("classic suburban: a shelf egg warms for the old 300 s", r.ok and k.cradles.slots[2].readyAt == LOAD + 300
			and k.cradles.slots[2].eggType == "suburban_classic", r.err)
		local k2 = deepCopy(h)
		k2.firstRandomDone.suburban = false -- test copy: promise unspent
		r = Rules.apply(k2, "LoadCradle", { cradle = 2, eggUid = "lg_se_s1" }, ctx(LOAD))
		check("classic suburban: unspent first egg gets the old 20 s", r.ok and k2.cradles.slots[2].readyAt == LOAD + 20, r.err)
		-- 50,000 seeded hatches through Rules.Hatch: only sb_ buildings, old distribution (incl. 1 % Mythic) within 5 sigma
		local N = 50000
		local hp = deepCopy(p)
		local rand = makeLcg(41009)
		local counts: { [string]: number } = {}
		local byRarity: { [string]: number } = {}
		local foreign = 0
		for i = 1, N do
			hp.cradles.slots[1] = { eggUid = "lg_roll_sbc_" .. i, eggType = "suburban_classic", startedAt = LOAD, readyAt = LOAD }
			local rr = Rules.apply(hp, "Hatch", { cradle = 1 }, ctx(LOAD, rand))
			local b = rr.ok and Buildings.byId[rr.result.buildingId]
			if not b or b.theme ~= "suburban" or string.sub(b.id, 1, 3) ~= "sb_" then
				foreign += 1
			else
				counts[b.id] = (counts[b.id] or 0) + 1
				byRarity[b.rarity] = (byRarity[b.rarity] or 0) + 1
			end
		end
		check("classic suburban x50,000: only sb_ (Suburban) buildings", foreign == 0, foreign)
		local total = 0
		for _, w in f.w do
			total += w[2]
		end
		local wantR: { [string]: number } = {}
		local okB, detailB = true, ""
		for _, w in f.w do
			local pr = w[2] / total
			local rar = Buildings.byId[w[1]].rarity
			wantR[rar] = (wantR[rar] or 0) + pr
			local obs = (counts[w[1]] or 0) / N
			if math.abs(obs - pr) > 5 * math.sqrt(pr * (1 - pr) / N) then
				okB, detailB = false, string.format("%s %.4f vs %.4f", w[1], obs, pr)
			end
		end
		check("classic suburban x50,000: every building within 5 sigma of the OLD odds", okB, detailB)
		for rar, pr in wantR do
			local obs = (byRarity[rar] or 0) / N
			check(string.format("classic suburban x50,000: %s %.2f%% ~ old %.1f%%", rar, obs * 100, pr * 100),
				math.abs(obs - pr) <= 5 * math.sqrt(pr * (1 - pr) / N))
		end
		check("classic suburban x50,000: Mythic near 1 % (old), clearly above the new 0.5 %",
			((byRarity.Mythic or 0) / N) > 0.008 and ((byRarity.Mythic or 0) / N) < 0.012, byRarity.Mythic)
		-- a new purchase is the new `suburban` egg (new odds), never suburban_classic
		local bp = deepCopy(p)
		bp.coins = 900000
		local tt = (W + 1) * Tuning.SHOP_WINDOW_SECONDS + 1
		local price = Shop.priceFor(bp, "Suburban", Tuning)
		r = Rules.apply(bp, "BuyEgg", { key = "Suburban", price = price }, ctx(tt))
		-- M13 round 2: the new egg's hatch time is a FIT number (R13-9): read, not pinned (was 120); its Mythic is still rarer
		-- than the classic table's (the 0.992 roll above)
		check("classic suburban: buying Suburban now gives the NEW suburban egg (its own hatch time, not the classic one)", r.ok
			and r.result.eggType == "suburban" and bp.shelf[#bp.shelf].eggType == "suburban"
			and type(Eggs.types.suburban.hatchSeconds) == "number" and Eggs.types.suburban.hatchSeconds > 0, r.err)
		local before2 = deepCopy(bp)
		r = Rules.apply(bp, "BuyEgg", { key = "suburban_classic", price = price }, ctx(tt))
		check("classic suburban: suburban_classic can not be bought", not r.ok and deepEqual(before2, bp), r.err)
	end)

	-- 5. BuyEgg: every retired / stale row key refused, nothing charged; active rows keep their history ------------------
	run("BuyEgg retired keys", function()
		local p = deepCopy(loaded.legacy_rich_collector)
		p.coins = 900000
		p.shelf = {} -- room on the shelf (test copy)
		for _, key in RETIRED_KEYS do
			for _, field in { "key", "family" } do
				local payload: any = { price = 1000 }
				payload[field] = key
				local before = deepCopy(p)
				local r = Rules.apply(p, "BuyEgg", payload, ctx(LOAD))
				check("buy: retired row '" .. key .. "' (" .. field .. ") refused egg_retired, nothing charged", not r.ok and r.err == "egg_retired"
					and r.result and r.result.retired == true and deepEqual(before, p), r.err)
			end
		end
		for _, key in { "modern", "wildwest", "sprout", "contemporary", "Pets", "" } do
			local before = deepCopy(p)
			local r = Rules.apply(p, "BuyEgg", { key = key, price = 1000 }, ctx(LOAD))
			check("buy: egg id / unknown key '" .. key .. "' refused, nothing charged", not r.ok and deepEqual(before, p), r.err)
		end
		local before = deepCopy(p)
		local r = Rules.apply(p, "BuyEgg", { price = 1000 }, ctx(LOAD))
		check("buy: no key refused, nothing charged", not r.ok and deepEqual(before, p), r.err)
		-- the retired refusal wins over shelf / coin errors (a stale client always hears the real reason)
		local full = deepCopy(loaded.legacy_rich_collector)
		full.coins = 0
		r = Rules.apply(full, "BuyEgg", { key = "Modern", price = 1 }, ctx(LOAD))
		check("buy: 'Modern' with a full shelf and no coins still says egg_retired", not r.ok and r.err == "egg_retired", r.err)
		-- the active Suburban row keeps its history (lifetime 9) and still sells; Contemporary starts at its base price
		local tt = (W + 1) * Tuning.SHOP_WINDOW_SECONDS + 1
		local price = Shop.priceFor(p, "Suburban", Tuning)
		check("buy: Suburban price comes from its own saved history (9 earlier purchases)", price == Shop.price("Suburban", 9, Tuning), price)
		local legacyBefore = deepCopy(p.shopLegacy)
		r = Rules.apply(p, "BuyEgg", { key = "Suburban", price = price }, ctx(tt))
		check("buy: Suburban still sells the suburban egg, count 9 -> 10, shopLegacy untouched", r.ok and r.result.eggType == "suburban"
			and p.shop.count.Suburban == 10 and deepEqual(legacyBefore, p.shopLegacy), r.err)
		check("buy: Contemporary is not priced from the old Modern history", Shop.priceFor(p, "Contemporary", Tuning) == Shop.price("Contemporary", 0, Tuning))
	end)

	-- 6. unknown / future ids never break publicState and are never deleted ------------------------------------------------
	run("unknown ids", function()
		local p = deepCopy(loaded.legacy_freepose)
		p.storage.zz_future_tower = 1
		p.owned.zz_future_tower = true
		table.insert(p.shelf, { eggUid = "lg_zz1", eggType = "zz_future_egg" })
		local okS, st = pcall(Rules.publicState, p, LOAD)
		check("unknown: publicState builds with an unknown building id and egg type", okS, st)
		if okS then
			local found = false
			for _, b in st.inventory.buildings do
				if b.id == "zz_future_tower" then
					found = b.count == 1 and b.theme == nil
				end
			end
			check("unknown: the unknown building is listed in the inventory (no theme)", found)
			local last = st.shelf[#st.shelf]
			check("unknown: the unknown egg is listed (name 'Egg', not retired)", last.eggType == "zz_future_egg" and last.retired == false
				and type(last.name) == "string")
			for th in st.collection do
				check("unknown: collection theme '" .. tostring(th) .. "' is a known theme", table.find(Buildings.ALL_THEMES, th) ~= nil)
			end
		end
		local before = deepCopy(p)
		local r = Rules.apply(p, "LoadCradle", { cradle = 1, eggUid = "lg_zz1" }, ctx(LOAD))
		check("unknown: an unknown egg type cannot be warmed and is not removed", not r.ok and r.err == "bad_egg" and deepEqual(before, p), r.err)
		local q = roundTrip("unknown ids", p)
		Rules.onLoad(q, LOAD + 10, ctx(LOAD + 10))
		check("unknown: a reload keeps the unknown egg and building", eggsByUid(q).lg_zz1 == "zz_future_egg" and q.storage.zz_future_tower == 1)
	end)

	-- M10 (A25): the Christmas event switched on and off around a load ---------------------------------------------------
	run("M10 xmas_event: event on / off", function()
		local Events = Shared.Events
		if not (Events and Legacy.saves.xmas_event) then
			check("xmas: Shared.Events and FixturesLegacy.xmas_event exist", false)
			return
		end
		local function loadWith(on: boolean?, at: number): any
			Events.override.christmas = on
			local p = roundTrip("xmas_event (saved, event " .. tostring(on) .. ")", deepCopy(Legacy.saves.xmas_event(S, W)))
			Rules.onLoad(p, at, ctx(at, makeLcg(9)))
			return p
		end
		local function hasBook(st: any): boolean
			for _, b in st.books do
				if b.book == "christmas" then
					return true
				end
			end
			return false
		end
		local function offer(st: any): any
			for _, o in st.shop.offers do
				if o.key == "Christmas" then
					return o
				end
			end
			return nil
		end
		local ok, err = pcall(function()
			Events.override = {}
			local off = loadWith(false, LOAD)
			local on = loadWith(true, LOAD)
			local same = true
			for _, k in { "plot", "storage", "owned", "shelf", "cradles", "stamps", "firstRandomDone", "shop", "shopLegacy", "city", "coins", "hatchLog" } do
				same = same and deepEqual(off[k], on[k])
			end
			check("xmas: the loaded save is the same with the event on and off (eggs, buildings, stamps, shop, city, coins)", same)
			for _, case in { { false, off }, { true, on } } do
				Events.override.christmas = case[1]
				local tag = if case[1] then "on" else "off"
				local st = Rules.publicState(case[2], LOAD)
				local c = st.collection.christmas
				check("xmas (" .. tag .. "): collection card 3 / 8", c ~= nil and c.have == 3 and c.total == 8, c and c.have)
				check("xmas (" .. tag .. "): Christmas book listed (xm_ owned), 3 stamps", hasBook(st) and case[2].stamps.christmas == 3)
				check("xmas (" .. tag .. "): odds shown = the roll table", deepEqual(st.odds.christmas, Eggs.odds("christmas")))
				local o = offer(st)
				if case[1] then
					-- M13P2 B50 / M13P3 B72: the Void row follows it; off: 8 ladder + Void = 9 (was 8)
					-- M14 P3 S1: a flat 15-gem row now (was 440 coins after three purchases)
					check("xmas (on): the Christmas row is offered, last, bought 1 this window, price 15 gems", o ~= nil
						and st.shop.offers[#st.shop.offers - 1] == o and o.bought == 1 and o.price == 15 and o.currency == "gems", o and o.price)
				else
					check("xmas (off): no Christmas row in the shop (no empty row)", o == nil and #st.shop.offers == 9, #st.shop.offers)
				end
			end
			-- the cradle egg, loaded 50 s after the save, is still warm; it hatches an xm_ building at readyAt (event off)
			Events.override.christmas = false
			local early = loadWith(false, S + 50)
			local before = deepCopy(early.cradles)
			local r = Rules.apply(early, "Hatch", { cradle = 1, eggUid = "xm_e2" }, ctx(S + 169))
			check("xmas: the warm cradle egg is not ready a second early, nothing changed", not r.ok and r.err == "not_ready"
				and deepEqual(before, early.cradles), r.err)
			local stamps0 = early.stamps.christmas
			r = Rules.apply(early, "Hatch", { cradle = 1, eggUid = "xm_e2" }, ctx(S + 170, makeLcg(3)))
			local b = r.ok and Buildings.byId[r.result.buildingId]
			check("xmas: event off, it hatches an xm_ building into the christmas book", b and b.theme == "christmas"
				and early.stamps.christmas > stamps0, r.ok and r.result.buildingId or r.err)
			-- every other legacy save: no Christmas card; the Christmas book only while the event is on; stamps 0
			for _, name in Legacy.ORDER do
				local p = loaded[name]
				if name ~= "xmas_event" and p then
					for _, onNow in { false, true } do
						Events.override.christmas = onNow
						local st = Rules.publicState(p, LOAD)
						check(name .. ": event " .. tostring(onNow) .. " -> Christmas book " .. tostring(onNow) .. ", no Christmas card, 0 stamps",
							hasBook(st) == onNow and st.collection.christmas == nil and p.stamps.christmas == 0)
					end
				end
			end
		end)
		Events.override = {}
		check("xmas: section ran (override reset)", ok, err)
	end)


	-- M13 B40 (contract docs/M13_PART1_CONTRACT.md D2, D3, D6, D7, D8, D9) ------------------------------------------------
	-- Every fixture of src/server/Fixtures.luau (it merges FixturesLegacy): the old-city top-up never lowers income, is 0
	-- when the theme factor alone covers the loss, is set once (migrate twice = once) and announced once; every save still
	-- in the tutorial finishes it (old starter_sprout eggs hatch the oak), and tutorial rewards are paid only for steps the
	-- save had not passed when it loaded. Then rebirth (D2), no wallet cap (D3) and the goal reward (D9).
	run("M13 B40 economy (D2 D3 D6 D7 D8 D9)", function()
		local Economy = Shared.Economy
		local Fx: any = nil
		pcall(function()
			Fx = require((game:GetService("ServerScriptService") :: any).HAC.Fixtures)
		end)
		check("M13: Fixtures available", type(Fx) == "table" and type(Fx.saves) == "table")
		if type(Fx) ~= "table" then
			return
		end
		local NOW = 100000
		local CHEAP_ROW = Shop.families(Tuning)[1] -- the cheapest (always-stocked) row
		local window = Shop.windowIndex(NOW, Tuning)
		-- income per minute of each fixture on the build BEFORE M13 (lead measurement, re-measured by B40 on the lane before
		-- any change: RUN, identical). Economy.oldRatePerMinute must reproduce it exactly (it reads INCOME_PER_MIN and the
		-- star bonus only, not the fitted numbers).
		local BEFORE: { [string]: number } = {
			-- M14 P1: expanded_broken's three buildings all stand on the larger level 1 now (was 10: the cottage only);
			-- expanded_broken_m14 is the old repair case (the cottage only)
			decor_placed = 38, early_v1 = 10, eggs_and_wishes = 38, expanded_broken = 30, expanded_broken_m14 = 10, expanded_city = 54, freebuild_mixed = 164,
			fresh_economy = 0, legacy_economy = 116, legacy_freepose = 114, legacy_rich_collector = 1214, legacy_suburban = 257,
			legacy_suburban_eggs = 20, legacy_themes = 242, legacy_v1_tutorial = 24, maple_holder = 24, maple_lane = 136,
			mid_tutorial = 24, post_tutorial = 38, rich_shop = 62, snow_event = 290, themed_collector = 191, three_key_shop = 24,
			tut_hatch_bakery = 24, tut_load_bakery_egg = 24, tut_place_bakery = 24, xmas_event = 90,
		}
		local names = {}
		for k in Fx.saves do
			if k ~= "roads_street" and k ~= "roads_edge" and string.sub(k, 1, 8) ~= "charter_" then -- M13P2 B54 / M13P3 B70: made after M13, no pre-M13 measurement (RoadsSpec, CharterSpec)
				table.insert(names, k)
			end
		end
		table.sort(names)
		local STEPS = Rules.TUTORIAL_STEPS
		local function stepIdx(st: string): number
			return table.find(STEPS, st) or #STEPS
		end
		local mid = 0
		for _, name in names do
			local saved = Fx.saves[name](NOW - 200, window)
			local p = deepCopy(saved)
			local events = Rules.onLoad(p, NOW, ctx(NOW))
			local items = p.plot.items
			local old = Economy.oldRatePerMinute(items, Buildings, Shared.Joy, Tuning)
			local new = Economy.ratePerMinute(items, Buildings, Shared.Joy, Tuning)
			local after = Economy.rateOf(p, Shared)
			check(`M13 {name}: old-rule income = the pre-M13 measurement {BEFORE[name]}`, BEFORE[name] ~= nil and math.abs(old - BEFORE[name]) < 1e-9, old)
			check(`M13 {name}: income after (new rule + top-up) >= before`, after >= old - 1e-9, `{after} < {old}`)
			check(`M13 {name}: top-up = max(0, old - new); 0 (none) when the theme factor covers the loss`,
				if new >= old then p.incomeLegacy == nil else math.abs((p.incomeLegacy or 0) - (old - new)) < 1e-9, p.incomeLegacy)
			check(`M13 {name}: marker set`, p.migrations.decorLikes == true)
			local legacyEvents, rewardOnLoad = 0, 0
			for _, e in events do
				legacyEvents += if e.kind == "legacy_income" then 1 else 0
				rewardOnLoad += if e.kind == "tutorial_reward" then 1 else 0
			end
			check(`M13 {name}: legacy_income once exactly when a top-up was set; no tutorial reward on load`,
				legacyEvents == (if (p.incomeLegacy or 0) > 0 then 1 else 0) and rewardOnLoad == 0, legacyEvents)
			local once = deepCopy(p)
			Rules.migrate(p, NOW + 10, ctx(NOW + 10))
			check(`M13 {name}: migrate twice = once (top-up unchanged)`, deepEqual(once, p))
			local again = roundTrip(`M13 {name}`, p)
			local ev2 = Rules.onLoad(again, NOW + 20, ctx(NOW + 20))
			local l2 = 0
			for _, e in ev2 do
				l2 += if e.kind == "legacy_income" then 1 else 0
			end
			check(`M13 {name}: a second load keeps the top-up, no second legacy_income`, l2 == 0 and again.incomeLegacy == p.incomeLegacy)
			table.insert(lines, `INFO M13 {name}: before {old}, new rule {new}, top-up {p.incomeLegacy or 0}, after {after}`)

			-- D7 / D8: a save still in the tutorial finishes it with real actions
			if not p.tutorial.done then
				mid += 1
				local q = deepCopy(p)
				local loadedAt = stepIdx(q.tutorial.step)
				local now = NOW + 30
				local paid: { [string]: number } = {}
				local hatched: { string } = {}
				local function act(action: string, payload: any): any
					local r = Rules.apply(q, action, payload, ctx(now))
					for _, e in (r.ok and r.result and r.result.events) or {} do
						if e.kind == "tutorial_reward" then
							paid[e.step] = (paid[e.step] or 0) + e.coins
						end
					end
					return r
				end
				local function placeFirst(ids: { string }): boolean
					for _, id in ids do
						if (q.storage[id] or 0) > 0 then
							for x = 0, 7 do
								for z = 0, 7 do
									if act("Place", { kind = "building", id = id, x = x, z = z }).ok then
										return true
									end
								end
							end
						end
					end
					return false
				end
				local guard = 0
				while not q.tutorial.done and guard < 200 do
					guard += 1
					local st = q.tutorial.step
					local acted = false
					-- hatch every ready egg, warm a shelf egg into a free nest
					for i = 1, q.cradles.unlocked do
						local sl = q.cradles.slots[i]
						if sl and sl.readyAt <= now then
							local r = act("Hatch", { cradle = i })
							if r.ok then
								table.insert(hatched, r.result.buildingId)
								acted = true
							end
						end
					end
					if not acted and (st == "place_cottage" or st == "place_tree") then
						acted = placeFirst(if st == "place_cottage" then { "cozy_cottage" } else { "oak_tree", "corner_bakery" })
					end
					if not acted and st == "buy_egg" then
						local price = Shop.priceFor(q, CHEAP_ROW, Tuning)
						acted = act("BuyEgg", { key = CHEAP_ROW, price = price }).ok
					end
					if not acted and #q.shelf > 0 and (st == "warm_egg" or st == "hatch_cottage" or st == "hatch_tree") then
						acted = act("LoadCradle", { eggType = q.shelf[1].eggType }).ok
					end
					if not acted then
						now += Tuning.INCOME_TICK_SECONDS * 6
						Rules.catchUp(q, now, ctx(now))
					end
				end
				check(`M13 {name}: the tutorial finishes from {p.tutorial.step}`, q.tutorial.done == true, q.tutorial.step)
				local want = 0
				local got = 0
				for step, coins in Tuning.TUTORIAL_REWARD do
					if stepIdx(step) >= loadedAt then
						want += coins
					end
				end
				for _, c in paid do
					got += c
				end
				check(`M13 {name}: rewards only for steps not passed at load ({want})`, got == want, got)
				if table.find(hatched, "oak_tree") then
					table.insert(lines, `INFO M13 {name}: an old starter_sprout egg hatched the oak and the tutorial went on`)
				end
				for _, sl in saved.cradles.slots do
					if type(sl) == "table" and sl.eggType == "starter_sprout" then
						check(`M13 {name}: its starter_sprout egg hatched the oak`, table.find(hatched, "oak_tree") ~= nil)
					end
				end
			end
		end
		check("M13: at least six fixtures were mid-tutorial (old and current)", mid >= 6, mid)

		-- D8 on a new profile: three rewards, once each (RulesSpec runTutorial walks the same path step by step)
		-- D2: rebirth = the Charter action since M13P3 B70 (Game.debug.rebirth sends it; CharterSpec has the full matrix)
		local fees = Tuning.REBIRTH_FEES
		local r0 = Rules.newProfile(NOW)
		check("M13 D2: new profile rebirths 0, publicState rebirths 0 / incomeLegacy 0",
			r0.rebirths == 0 and Rules.publicState(r0, NOW).rebirths == 0 and Rules.publicState(r0, NOW).incomeLegacy == 0)
		r0.coins = fees[1] - 1
		local before = deepCopy(r0)
		local res = Rules.apply(r0, "Charter", { charter = 1 }, ctx(NOW))
		check("M13 D2: below the fee refused, nothing changes", not res.ok and res.err == "not_enough_coins" and deepEqual(before, r0), res.err)
		r0.coins = fees[1] + 7
		before = deepCopy(r0)
		res = Rules.apply(r0, "Charter", { charter = 1 }, ctx(NOW))
		before.coins, before.rebirths = 7, 1
		-- M14 P3 S1: Rebirth 1 also pays its 60 earned gems once (marker 1)
		before.gems, before.gemsEarned, before.migrations.gemsRebirths = 60, 60, 1
		check("M13P3 D2: at the fee + 7: coins 7 (only the fee is charged), rebirths 1, +60 gems, nothing else", res.ok and res.result.charter == 1 and deepEqual(before, r0))
		r0.coins = fees[#fees] * 10
		r0.rebirths = #fees
		res = Rules.apply(r0, "Charter", { charter = #fees + 1 }, ctx(NOW))
		check("M13P3 D2: past the last fee refused charter_max (no fee to pay)", not res.ok and res.err == "charter_max" and r0.rebirths == #fees and r0.coins == fees[#fees] * 10)
		local old0 = deepCopy(r0)
		old0.rebirths = nil
		check("M13 D2: a save without rebirths reads 0", Rules.publicState(old0, NOW).rebirths == 0)

		-- D3: coins of any size load, save, show and are spent
		local big = Rules.newProfile(NOW)
		big.coins = 5e9
		local g = Rules.devGrant(big, { coins = 2000000 }, ctx(NOW))
		check("M13 D3: devGrant takes 2,000,000 coins (no 1e6 limit)", g.ok and big.coins == 5e9 + 2000000, g.err)
		local bigRt = roundTrip("M13 D3 big wallet", big)
		Rules.onLoad(bigRt, NOW + 30, ctx(NOW + 30))
		check("M13 D3: a 5,002,000,000 wallet survives a save / load and shows", bigRt.coins == 5e9 + 2000000
			and Rules.publicState(bigRt, NOW + 30).coins == 5e9 + 2000000, bigRt.coins)
		check("M13 D3: no WALLET_CAP in Tuning", Tuning.WALLET_CAP == nil)

		-- D9: a goal pays max(WISH_REWARD_MIN, WISH_REWARD_MINUTES x income incl. top-up); the board shows the same number
		local w = deepCopy(Fx.saves.legacy_rich_collector(NOW - 200, window))
		Rules.onLoad(w, NOW, ctx(NOW))
		w.wishes.Home.list = { { uid = "m13pm", kind = "place_more", params = { count = 1, target = 0 } } }
		local want = math.max(Tuning.WISH_REWARD_MIN, math.floor(Tuning.WISH_REWARD_MINUTES * Economy.rateOf(w, Shared)))
		local shown = Rules.publicState(w, NOW).wishes.Home.list[1].reward.coins
		local c0 = w.coins
		local claim = Rules.apply(w, "ClaimWish", { family = "Home", uid = "m13pm" }, ctx(NOW))
		check("M13 D9: board number = claim pay = 2 minutes of income (rich city)", claim.ok and shown == want and w.coins - c0 == want
			and want > Tuning.WISH_REWARD_MIN, `{shown} {want} {w.coins - c0}`)
		local poor = Rules.newProfile(NOW)
		poor.tutorial = { step = "done", done = true }
		poor.wishes.Home.list = { { uid = "m13p0", kind = "place_more", params = { count = 1, target = 0 } } }
		check("M13 D9: an empty city's goal pays the floor", Rules.publicState(poor, NOW).wishes.Home.list[1].reward.coins == Tuning.WISH_REWARD_MIN)
	end)

	-- M13P2 B51 (P5, the owner: "Preserve previously owned ... decorations, and stamps"). Every fixture that owns or has
	-- placed decor loads with decorOwned[id] = max(saved owned, placed copies) for every id, its placed decor deep-equal
	-- at the saved poses (the two damaged saves, which move off-land items to the inventory, keep every copy owned), and
	-- every saved stamp count unchanged (load only adds 0 books). Then a BuyDecor changes coins and that one count and
	-- nothing else (deep compare), the stall view shows the new count, and a second load is the same profile.
	run("M13P2 B51 decor shop on old saves", function()
		local Fx: any = nil
		pcall(function()
			Fx = require((game:GetService("ServerScriptService") :: any).HAC.Fixtures)
		end)
		if type(Fx) ~= "table" then
			check("b51: Fixtures available", false)
			return
		end
		local Decor = Shared.Decor
		local NOW = 100000
		local window = Shop.windowIndex(NOW, Tuning)
		-- M14 P1: expanded_broken fits the larger level 1 now (checked as intact); its repair case is expanded_broken_m14
		local DAMAGED = { expanded_broken_m14 = true, legacy_freepose = true }
		local names = {}
		for k in Fx.saves do
			table.insert(names, k)
		end
		table.sort(names)
		local proved = 0
		for _, name in names do
			local saved = Fx.saves[name](NOW - 200, window)
			local placedN = Decor.countPlaced(saved.plot and saved.plot.decor)
			local savedOwned = if type(saved.decorOwned) == "table" then saved.decorOwned else {}
			if next(placedN) == nil and next(savedOwned) == nil then
				continue
			end
			proved += 1
			local p = deepCopy(saved)
			Rules.onLoad(p, NOW, ctx(NOW))
			local want: { [string]: number } = {}
			for id, n in savedOwned do
				want[id] = math.max(want[id] or 0, Decor.ownedCount(savedOwned, id))
			end
			for id, n in placedN do
				want[id] = math.max(want[id] or 0, n)
			end
			local ownedOk = true
			for id, n in want do
				ownedOk = ownedOk and Decor.ownedCount(p.decorOwned, id) == n
			end
			for id, n in p.decorOwned do
				ownedOk = ownedOk and (n == 0 or want[id] == n)
			end
			check(`b51 {name}: decorOwned = max(saved owned, placed) for every id`, ownedOk)
			if not DAMAGED[name] then
				check(`b51 {name}: placed decor deep-equal at the saved poses`, deepEqual(saved.plot.decor, p.plot.decor))
			end
			local stampsOk = true
			for book, n in saved.stamps or {} do
				stampsOk = stampsOk and p.stamps[book] == n
			end
			for book, n in p.stamps do
				stampsOk = stampsOk and (saved.stamps[book] == n or (saved.stamps[book] == nil and n == 0))
			end
			check(`b51 {name}: every saved stamp count unchanged (only 0 books added)`, stampsOk)
			-- then buy one more of each shop decor
			for _, row in Tuning.DECOR_SHOP do
				p.coins = row.price + 3
				local before = deepCopy(p)
				local r = Rules.apply(p, "BuyDecor", { id = row.id, price = row.price }, ctx(NOW + 1))
				local a, b = deepCopy(before), deepCopy(p)
				a.coins, b.coins = nil, nil
				local n0 = Decor.ownedCount(before.decorOwned, row.id)
				a.decorOwned[row.id], b.decorOwned[row.id] = nil, nil
				check(`b51 {name}: buys a {row.id}: coins -{row.price}, owned {n0} -> {n0 + 1}, nothing else changed`, r.ok and p.coins == 3
					and p.decorOwned[row.id] == n0 + 1 and deepEqual(a, b), r.err)
			end
			local view = Rules.publicState(p, NOW + 2).decorShop
			local vok = true
			for _, e in view do
				vok = vok and e.owned == Decor.ownedCount(p.decorOwned, e.id)
			end
			check(`b51 {name}: the stall view shows the new counts`, vok and #view == #Tuning.DECOR_SHOP)
			local again = roundTrip(`b51 {name}`, p)
			Rules.onLoad(again, NOW + 30, ctx(NOW + 30))
			check(`b51 {name}: after a save / load the decor and stamps are the same`, deepEqual(again.decorOwned, p.decorOwned)
				and deepEqual(again.plot.decor, p.plot.decor) and deepEqual(again.stamps, p.stamps))
		end
		check("b51: at least two fixtures with old decor were proved", proved >= 2, proved)
		table.insert(lines, `INFO b51: {proved} fixtures with owned / placed decor proved`)
	end)

	-- M14 Part 4 (K1; contract section 5 rulings): the 32 new buildings live in the existing containers. A checkpoint-13
	-- profile (every Fixtures save is one: no saved field changed since) loads unchanged; Books read n/16 and n/14; an
	-- egg owned before the change rolls the pool as it is at hatch time (the bigger pool: ruling accepted).
	run("M14 Part 4 pools on checkpoint-13 saves", function()
		local Fx: any = nil
		pcall(function()
			Fx = require((game:GetService("ServerScriptService") :: any).HAC.Fixtures)
		end)
		if type(Fx) ~= "table" then
			check("M14 pools: Fixtures available", false)
			return
		end
		local NOW = 300000
		local names = {}
		for k in Fx.saves do
			table.insert(names, k)
		end
		table.sort(names)
		local bad = {}
		local n = 0
		for _, name in names do
			local okL, err = pcall(function()
				local saved = deepCopy(Fx.saves[name](NOW - 200, 0))
				local p = deepCopy(saved)
				Rules.onLoad(p, NOW, ctx(NOW))
				if not deepEqual(saved.owned, p.owned) then
					table.insert(bad, name .. " owned")
				end
				if not deepEqual(buildingCounts(saved), buildingCounts(p)) then
					table.insert(bad, name .. " buildings")
				end
				for k, v in saved.stamps or {} do
					if p.stamps[k] ~= v then
						table.insert(bad, name .. " stamps." .. k)
					end
				end
				-- the same egg uids (an old Suburban egg may be retyped to suburban_classic by the free-build migration)
				local uA, uB = {}, {}
				for uid in eggsByUid(saved) do
					uA[uid] = true
				end
				for uid in eggsByUid(p) do
					uB[uid] = true
				end
				if not deepEqual(uA, uB) then
					table.insert(bad, name .. " eggs")
				end
				local st = Rules.publicState(p, NOW)
				local col = st.collection or {}
				if not (col.suburban and col.suburban.total == 16) then
					table.insert(bad, name .. " suburban total " .. tostring(col.suburban and col.suburban.total))
				end
				for _, th in Buildings.THEMES do
					if th ~= "suburban" and not (col[th] and col[th].total == 14) then
						table.insert(bad, name .. " " .. th .. " total " .. tostring(col[th] and col[th].total))
					end
				end
				if col.void and col.void.total ~= 7 then
					table.insert(bad, name .. " void total " .. tostring(col.void.total))
				end
			end)
			if okL then
				n += 1
			else
				table.insert(bad, name .. " raised " .. tostring(err))
			end
		end
		check("M14 pools: every checkpoint-13 fixture loads with owned / buildings / stamps / eggs unchanged and Books n/16, n/14 ("
			.. n .. " saves)", #bad == 0 and n == #names, table.concat(bad, "; "))
		-- an egg owned before the change (bought at checkpoint 13, in a cradle, ready) rolls today's 14 / 16 pool
		local saved = deepCopy(Fx.saves.freebuild_mixed(NOW - 200, 0))
		local p = deepCopy(saved)
		Rules.onLoad(p, NOW, ctx(NOW))
		for _, x in { { "suburban", "sb_pizza_corner" }, { "contemporary", "ct_skate_park" }, { "industrial", "in_rail_trail" } } do
			local q = deepCopy(p)
			q.cradles.slots[1] = { eggUid = "cp13_" .. x[1], eggType = x[1], startedAt = NOW - 5000, readyAt = NOW - 10 }
			local v = Rules.forcedRand(x[1], x[2])
			local r = Rules.apply(q, "Hatch", { cradle = 1, eggUid = "cp13_" .. x[1] }, ctx(NOW, function(): number
				return v :: number
			end))
			check("M14 pools: a checkpoint-13 " .. x[1] .. " egg can hatch the new " .. x[2], r.ok and r.result.buildingId == x[2]
				and (q.storage[x[2]] or 0) >= 1, if r.ok then r.result.buildingId else r.err)
		end
		-- the top of the roll now lands on a new Rare (the old table's last row was the Mythic): the owned egg uses the new table
		local q = deepCopy(p)
		q.cradles.slots[1] = { eggUid = "cp13_top", eggType = "suburban", startedAt = NOW - 5000, readyAt = NOW - 10 }
		local r = Rules.apply(q, "Hatch", { cradle = 1, eggUid = "cp13_top" }, ctx(NOW, function(): number
			return 0.9999
		end))
		check("M14 pools: an owned suburban egg at roll 0.9999 hatches sb_ball_field (today's table, not the checkpoint-13 Mythic)",
			r.ok and r.result.buildingId == "sb_ball_field", r.ok and r.result.buildingId or r.err)
	end)

	-- M14 P1 (contract 4.3, brief 2f): the land ladder grew. Every fixture (Fixtures.saves, which merges FixturesLegacy)
	-- is loaded twice, once with the M13 land table (OLD_LAND, the reference) and once with the shipped one. With the new
	-- table migrate drops NOTHING the old table kept (every building / decor / road cell that stood still stands, at the
	-- same land level), and every item kept by both stands at exactly the same plot-local CFrame (Grid.poseCFrame from the
	-- Floor's top centre; the maths never reads the land table, so this proves the saved-cell meaning is unchanged).
	run("M14 land ladder compatibility", function()
		local OLD_LAND = {
			{ price = 0, bounds = { 0, 7, 0, 7 } }, { price = Tuning.LAND[2].price, bounds = { 0, 7, -2, 7 } },
			{ price = Tuning.LAND[3].price, bounds = { 0, 7, -4, 7 } }, { price = Tuning.LAND[4].price, bounds = { -1, 8, -4, 7 } },
			{ price = Tuning.LAND[5].price, bounds = { -1, 8, -7, 7 } },
		}
		local Fx: any = nil
		pcall(function()
			Fx = require((game:GetService("ServerScriptService") :: any).HAC.Fixtures)
		end)
		if type(Fx) ~= "table" then
			check("M14: Fixtures available", false)
			return
		end
		local Grid, Footprint, Roads = Shared.Grid, Shared.Footprint, Shared.Roads
		local oldTuning = table.clone(Tuning)
		oldTuning.LAND = OLD_LAND
		local oldShared = table.clone(Shared)
		oldShared.Tuning = oldTuning
		local NOW = 200000
		local function loadWith(sh: any, name: string): any
			Rules.init(sh)
			local okL, p = pcall(function()
				local q = deepCopy(Fx.saves[name](NOW - 200, 0))
				Rules.onLoad(q, NOW, ctx(NOW))
				return q
			end)
			Rules.init(Shared)
			return if okL then p else nil
		end
		local function poses(list: { any }): { [string]: CFrame }
			local out = {}
			for _, it in list or {} do
				if type(it) == "table" and type(it.id) == "string" then
					local cx, cz, rot = Footprint.pose(it)
					if cx then
						out[it.id .. "@" .. Grid.poseKey(cx, cz)] = Grid.poseCFrame(CFrame.new(), cx, cz, rot)
					end
				end
			end
			return out
		end
		local names = {}
		for k in Fx.saves do
			table.insert(names, k)
		end
		table.sort(names)
		local n, dropped, moved, kept, gained, restored = 0, {}, {}, 0, 0, 0
		for _, name in names do
			local a, b = loadWith(oldShared, name), loadWith(Shared, name)
			if not (a and b) then
				table.insert(dropped, name .. " (load failed)")
				continue
			end
			n += 1
			local saved = Fx.saves[name](NOW - 200, 0)
			for _, kind in { "items", "decor" } do
				local pa, pb = poses(a.plot[kind]), poses(b.plot[kind])
				local ps = poses(saved.plot and saved.plot[kind] or {})
				for k, cf in pa do
					if pb[k] == nil then
						-- the M13 table REPAIRED this item onto its legacy cell (it stuck out of the old land); the new table
						-- keeps it at its saved pose instead: kept, not dropped
						local id = string.match(k, "^(.-)@")
						local back = false
						for sk in ps do
							back = back or (string.match(sk, "^(.-)@") == id and pb[sk] ~= nil and pa[sk] == nil)
						end
						if back then
							restored += 1
						else
							table.insert(dropped, `{name} {kind} {k}`)
						end
					else
						kept += 1
						if (pb[k].Position - cf.Position).Magnitude > 1e-9 or (pb[k].LookVector - cf.LookVector).Magnitude > 1e-9 then
							table.insert(moved, `{name} {k}`)
						end
					end
				end
				for k in pb do
					if pa[k] == nil then
						gained += 1
					end
				end
			end
			local ra, rb = Roads.decode(a.plot.roads), Roads.decode(b.plot.roads)
			for i in ra do
				if not rb[i] then
					table.insert(dropped, `{name} road bit {i}`)
				end
			end
			if (a.land and a.land.level) ~= (b.land and b.land.level) then
				table.insert(dropped, `{name} land level {a.land and a.land.level} -> {b.land and b.land.level}`)
			end
		end
		check(`M14: every fixture ({n}) loads on the new land table with nothing dropped that the M13 table kept`, #dropped == 0 and n >= 30,
			table.concat(dropped, "; "))
		check(`M14: every kept item ({kept}) stands at the same plot-local CFrame as with the M13 table`, #moved == 0 and kept > 100, table.concat(moved, "; "))
		table.insert(lines, `INFO M14 compatibility: {n} fixtures, {kept} placed items / decor compared, {gained} more kept with the new table, {restored} kept at the saved pose instead of the M13 repair`)
		-- the old table's spot checks: a level-3 save is still level 3 and its far cell (0, -4) is still on its land
		check("M14: a saved level means the same level (3 -> 3) and its old cells stay inside", Land.inBounds(0, -4, 3, Tuning)
			and Land.inBounds(-1, -7, 5, Tuning) and Land.inBounds(8, -4, 4, Tuning))
	end)

	return { passed = passed, failed = failed, lines = lines }
end
