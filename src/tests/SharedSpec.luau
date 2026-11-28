--!strict
-- Pure tests for ReplicatedStorage.HAC.Shared. Runs in Studio Edit mode, no services.
-- Usage: require(SharedSpec)(sharedModulesByName) -> { passed, failed, lines }
-- Expected values were cross-checked with a Python mirror of the rules (see docs/PACING.md notes).

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Config = Shared.Config
	local Buildings = Shared.Buildings
	local Eggs = Shared.Eggs
	local Joy = Shared.Joy
	local Blueprint = Shared.Blueprint
	local Grid = Shared.Grid
	local Decor = Shared.Decor
	local Wishes = Shared.Wishes
	local Tuning = Shared.Tuning
	local CityLevel = Shared.CityLevel

	-- themes pass: the catalogue also holds Wild West / Modern buildings and eggs (T4's CatalogSpec covers them); the
	-- classic checks below look at the classic theme only. Suburban pass: the original 15 are themes garden / cottage /
	-- marketstreet now ("classic" stays the union view, Buildings.isClassicTheme); the catalogue also holds Suburban,
	-- Storybook and Seaside buildings and eggs (CatalogSpec covers them).
	local function isClassicTheme(th: any): boolean
		if type(Buildings.isClassicTheme) == "function" then
			return Buildings.isClassicTheme(th)
		end
		return th == "classic"
	end
	local function isClassic(b: any): boolean
		return b ~= nil and (b.theme == nil or isClassicTheme(b.theme))
	end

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

	local function sortedKeys(t: { [string]: any }): { string }
		local out: { string } = {}
		for k in t do
			table.insert(out, k)
		end
		table.sort(out)
		return out
	end

	-- Deterministic LCG (Numerical Recipes constants). All products stay below 2^53, so exact in doubles.
	local function makeLcg(seed: number): () -> number
		local state = seed
		return function(): number
			state = (1664525 * state + 1013904223) % 4294967296
			return state / 4294967296
		end
	end

	local function joyOf(items: { any }): number
		return Joy.compute(items).total
	end

	local function item(id: string, x: number, z: number): { id: string, x: number, z: number }
		return { id = id, x = x, z = z }
	end

	-- M13 B40 (D5): T was oak_tree, a decoration now (no Likes); a Green Common that still gives / gets Likes keeps these
	-- layout checks about the Likes algorithm. The decoration rule has its own run ("M13 decorations") below.
	local T, C, K = "xm_tree_lot", "cozy_cottage", "corner_bakery"

	---------------------------------------------------------------- Config / catalogue
	run("config", function()
		eq("config GRID_SIZE", Config.GRID_SIZE, 8)
		-- grid mode (docs/GRID_NOTES.md): the cell size comes from the active mode's table, never a literal
		local modes = (Config :: any).GRID_MODES
		local mode = (Config :: any).GRID_MODE
		check("config GRID_MODE names a GRID_MODES entry", type(modes) == "table" and modes[mode] ~= nil, tostring(mode))
		if type(modes) == "table" and modes[mode] then
			eq("config CELL_STUDS = GRID_MODES[GRID_MODE].cell", Config.CELL_STUDS, modes[mode].cell)
		end
		check("config CELL_STUDS is a positive number", type(Config.CELL_STUDS) == "number" and Config.CELL_STUDS > 0, tostring(Config.CELL_STUDS))
		eq("config BLUEPRINT_COST", Config.BLUEPRINT_COST, 24)
		eq("config WISH_REFILL_SECONDS", Config.WISH_REFILL_SECONDS, 1800)
		eq("config WISH_SLOT_CAP", Config.WISH_SLOT_CAP, 2)
		eq("config SHELF_CAP", Config.SHELF_CAP, 6)
		eq("config MAPLE_LANE_JOY", Config.MAPLE_LANE_JOY, 20)
		eq("config FIRST_RANDOM_HATCH_SECONDS", Config.FIRST_RANDOM_HATCH_SECONDS, 60)
		eq("config HATCH_LOG_SIZE", Config.HATCH_LOG_SIZE, 20)
		eq("config CRADLES_START", Config.CRADLES_START, 2)
		eq("config CRADLES_MAX (free-build economy: 5 on the porch)", Config.CRADLES_MAX, 5)
	end)

	run("buildings", function()
		local count = 0
		for _, b in Buildings.byId do
			if isClassic(b) then
				count += 1
			end
		end
		eq("buildings 15 classic in catalogue", count, 15)
		eq("byTheme.classic is still the 15 (union of garden / cottage / marketstreet)", #(Buildings.byTheme.classic or {}), 15)
		for _, f in Buildings.FAMILIES do
			eq("buildings 5 in family " .. f, #Buildings.byFamily[f], 5)
		end
		local rares = 0
		for _, id in sortedKeys(Buildings.byId) do
			local b = Buildings.byId[id]
			if not isClassic(b) then
				check("themed " .. id .. " is never a wildcard and has a classic family", not b.wildcard
					and (b.family == "Home" or b.family == "Green" or b.family == "Shop"))
			elseif b.rarity == "Rare" then
				rares += 1
				check("rare " .. id .. " is wildcard and likes all", b.wildcard and #b.likes == 3)
			else
				check("non-rare " .. id .. " is not wildcard", not b.wildcard)
			end
		end
		eq("buildings 3 classic rares", rares, 3)
	end)

	run("decor", function()
		-- themes pass: no free decor; the old ids stay in the catalogue so placed decor of old saves keeps working
		for _, id in { "flowerbed", "lamp_post", "bench", "hedge", "path" } do
			check("decor " .. id .. " still in the catalogue", Decor.byId[id] ~= nil)
		end
		check("decor ids are not buildings", Buildings.byId["flowerbed"] == nil)
	end)

	run("grid", function()
		check("grid inBounds 0,0 and 7,7", Grid.inBounds(0, 0) and Grid.inBounds(7, 7))
		check("grid out of bounds 8,0 / -1,0 / 0.5,1", not Grid.inBounds(8, 0) and not Grid.inBounds(-1, 0) and not Grid.inBounds(0.5, 1))
		eq("grid key", Grid.key(3, 4), "3,4")
		eq("grid corner has 2 neighbours", #Grid.neighbours(0, 0), 2)
		eq("grid edge has 3 neighbours", #Grid.neighbours(0, 3), 3)
		eq("grid inner has 4 neighbours", #Grid.neighbours(3, 3), 4)
		local roundTrip = true
		for x = 0, 7 do
			for z = 0, 7 do
				local cx, cz = Grid.localToCell(Grid.cellToLocal(x, z))
				if cx ~= x or cz ~= z then
					roundTrip = false
				end
			end
		end
		check("grid cellToLocal/localToCell round trip", roundTrip)
	end)

	---------------------------------------------------------------- Eggs
	run("eggs tables", function()
		for _, eggType in sortedKeys(Eggs.types) do
			local t = Eggs.types[eggType]
			local themed = t.theme ~= nil and not isClassicTheme(t.theme)
			local sum = 0
			local bad: string? = nil
			for _, e in t.weights do
				sum += e.weight
				local b = Buildings.byId[e.id]
				if b == nil or (t.family ~= nil and b.family ~= t.family) then
					bad = e.id
				elseif b.theme ~= t.theme then
					bad = e.id -- every egg hatches ONLY its own theme (classic eggs: their family's classic theme)
				elseif not themed and not isClassic(b) then
					bad = e.id
				end
			end
			if not themed then
				eq("egg " .. eggType .. " weights sum to 100", sum, 100)
			end
			check("egg " .. eggType .. " ids are real buildings of its family / theme", bad == nil, "bad id " .. tostring(bad))

			-- odds table is the roll table: same order, same numbers, and a roll at the middle of each
			-- odds band returns that id.
			local odds = Eggs.odds(eggType)
			local same = #odds == #t.weights
			local cum = 0
			local total = 0
			for _, w in t.weights do
				total += w.weight
			end
			for i, o in odds do
				local e = t.weights[i]
				if e == nil or o.id ~= e.id or math.abs(o.percent - e.weight * 100 / total) > 1e-9 then
					same = false
				end
				if Eggs.roll(eggType, (cum + o.percent / 2) / 100) ~= o.id then
					same = false
				end
				cum += o.percent
			end
			check("egg " .. eggType .. " odds come from the roll table", same)
		end
	end)

	run("eggs contract weights", function()
		local expect: { [string]: { { any } } } = {
			sprout = { { "oak_tree", 30 }, { "flower_garden", 30 }, { "lily_pond", 16 }, { "topiary_arch", 16 }, { "rainbow_fountain", 8 } },
			cozy = { { "cozy_cottage", 32 }, { "brick_rowhouse", 32 }, { "blue_townhouse", 15 }, { "treehouse_flat", 15 }, { "clocktower_manor", 6 } },
			market = { { "corner_bakery", 32 }, { "fruit_stand", 32 }, { "book_nook", 15 }, { "ice_cream_parlor", 15 }, { "grand_market_hall", 6 } },
		}
		for _, eggType in sortedKeys(expect) do
			local w = Eggs.types[eggType].weights
			local ok = #w == #expect[eggType]
			for i, pair in expect[eggType] do
				if w[i] == nil or w[i].id ~= pair[1] or w[i].weight ~= pair[2] then
					ok = false
				end
			end
			check("egg " .. eggType .. " matches ARCHITECTURE weights", ok)
		end
	end)

	run("eggs roll boundaries", function()
		eq("roll sprout 0", Eggs.roll("sprout", 0), "oak_tree")
		eq("roll sprout 0.2999", Eggs.roll("sprout", 0.2999), "oak_tree")
		eq("roll sprout 0.30", Eggs.roll("sprout", 0.30), "flower_garden")
		eq("roll sprout 0.9999", Eggs.roll("sprout", 0.9999), "rainbow_fountain")
		eq("roll cozy 0", Eggs.roll("cozy", 0), "cozy_cottage")
		eq("roll cozy 0.30", Eggs.roll("cozy", 0.30), "cozy_cottage")
		eq("roll cozy 0.9999", Eggs.roll("cozy", 0.9999), "clocktower_manor")
		eq("roll market 0.9399", Eggs.roll("market", 0.9399), "ice_cream_parlor")
		eq("roll market 0.94", Eggs.roll("market", 0.94), "grand_market_hall")
		eq("roll starter_cozy any", Eggs.roll("starter_cozy", 0.75), "cozy_cottage")
	end)

	run("eggs 100k distribution", function()
		local rand = makeLcg(12345)
		local worst = 0
		for _, eggType in { "sprout", "cozy", "market" } do
			local counts: { [string]: number } = {}
			local n = 100000
			for _ = 1, n do
				local id = Eggs.roll(eggType, rand())
				counts[id] = (counts[id] or 0) + 1
			end
			for _, e in Eggs.types[eggType].weights do
				local pct = (counts[e.id] or 0) * 100 / n
				local dev = math.abs(pct - e.weight)
				if dev > worst then
					worst = dev
				end
				check(
					"roll 100k " .. eggType .. " " .. e.id .. " within 1pp",
					dev <= 1,
					string.format("%.3f%% vs %d%%", pct, e.weight)
				)
			end
		end
		table.insert(lines, string.format("INFO roll 100k worst deviation %.3f pp", worst))
	end)

	run("eggs hatch seconds", function()
		for _, done in { false, true } do
			local tag = if done then " (firstRandomDone)" else ""
			eq("hatch starter_cozy" .. tag, Eggs.hatchSeconds("starter_cozy", done), 0)
			eq("hatch starter_sprout" .. tag, Eggs.hatchSeconds("starter_sprout", done), 25)
			eq("hatch starter_market (M13 D7: 25)" .. tag, Eggs.hatchSeconds("starter_market", done), 25)
		end
		eq("hatch first sprout", Eggs.hatchSeconds("sprout", false), 60)
		eq("hatch first cozy", Eggs.hatchSeconds("cozy", false), 60)
		eq("hatch first market", Eggs.hatchSeconds("market", false), 60)
		eq("hatch later sprout", Eggs.hatchSeconds("sprout", true), 300)
		eq("hatch later cozy", Eggs.hatchSeconds("cozy", true), 900)
		eq("hatch later market", Eggs.hatchSeconds("market", true), 1800)
		eq("familyEgg Home", Eggs.familyEgg("Home"), "cozy")
		eq("familyEgg Green", Eggs.familyEgg("Green"), "sprout")
		eq("familyEgg Shop", Eggs.familyEgg("Shop"), "market")
	end)

	---------------------------------------------------------------- Joy
	local grid3: { any } = {}
	do
		local rows = { { T, C, T }, { C, K, C }, { T, C, T } }
		for r = 1, 3 do
			for c = 1, 3 do
				table.insert(grid3, item(rows[r][c], 1 + c, 1 + r))
			end
		end
	end

	run("joy", function()
		eq("joy Tree-Cottage-Bakery row = 4", joyOf({ item(T, 0, 0), item(C, 1, 0), item(K, 2, 0) }), 4)
		eq("joy Cottage-Tree-Bakery row = 2", joyOf({ item(C, 0, 0), item(T, 1, 0), item(K, 2, 0) }), 2)
		eq("joy spread apart = 0", joyOf({ item(T, 0, 0), item(C, 2, 0), item(K, 4, 0) }), 0)
		eq("joy 3x3 commons grid = 23", joyOf(grid3), 23)
		check("joy 3x3 commons grid meets Maple Lane", Joy.mapleLaneMet(grid3))

		local cap = Joy.compute({ item(K, 3, 3), item(C, 2, 3), item(C, 4, 3), item(C, 3, 2), item(C, 3, 4) })
		eq("joy star cap: bakery with 4 cottages = 3", cap.stars[1], 3)
		eq("joy star cap: total = 7", cap.total, 7)

		eq("joy two cottages side by side = 0", joyOf({ item(C, 0, 0), item(C, 1, 0) }), 0)
		local wild = Joy.compute({
			item("clocktower_manor", 1, 1),
			item(C, 0, 1),
			item(C, 2, 1),
			item(T, 1, 0),
			item(K, 1, 2),
		})
		check(
			"joy wildcard liked by every neighbour",
			wild.stars[2] == 1 and wild.stars[3] == 1 and wild.stars[4] == 1 and wild.stars[5] == 1,
			string.format("stars %d %d %d %d", wild.stars[2], wild.stars[3], wild.stars[4], wild.stars[5])
		)
		eq("joy wildcard itself capped at 3", wild.stars[1], 3)
		eq("joy diagonal neighbours give nothing", joyOf({ item(C, 0, 0), item(T, 1, 1) }), 0)
		eq("joy decor ignored (extra decor)", joyOf({ item(T, 0, 0), item(C, 1, 0), item(K, 2, 0), item("flowerbed", 3, 0) }), 4)
		eq("joy decor is not a bridge", joyOf({ item(C, 0, 0), item("flowerbed", 1, 0), item(T, 2, 0) }), 0)
	end)

	-- M13 B40 (D5): the nine decorations give and receive no Likes, are never a neighbour for stars, keep their family
	run("M13 decorations", function()
		local nine = { "oak_tree", "flower_garden", "lily_pond", "topiary_arch", "rainbow_fountain", "st_wishing_well",
			"st_hedge_maze", "ss_tide_pool_park", "ss_kite_dunes" }
		local flagged = 0
		for _, b in Buildings.byId do
			flagged += if b.decor then 1 else 0
		end
		eq("decor: exactly the nine are flagged", flagged, 9)
		for _, id in nine do
			check("decor: " .. id .. " flagged and still a Green building", Buildings.byId[id].decor == true and Buildings.byId[id].family == "Green")
		end
		local row = Joy.compute({ item("oak_tree", 0, 0), item(C, 1, 0), item(K, 2, 0) })
		eq("decor: oak by a cottage gets 0 stars", row.stars[1], 0)
		eq("decor: the cottage gets no star from the oak (bakery only)", row.stars[2], 1)
		local old = Joy.compute({ item("oak_tree", 0, 0), item(C, 1, 0), item(K, 2, 0) }, true)
		eq("decor: old rule (D6 top-up maths) still counts the oak: total 4", old.total, 4)
		local wildDecor = Joy.compute({ item("rainbow_fountain", 1, 1), item(C, 0, 1), item(K, 2, 1) })
		eq("decor: the fountain (classic Rare wildcard) gives and gets nothing", wildDecor.stars[1] + wildDecor.stars[2] + wildDecor.stars[3], 0)
		-- goals: a Home slot with only the oak as a Green partner never asks for a Green by the cottage
		local onlyOak = { items = { item(C, 1, 1), item("oak_tree", 6, 6) }, decor = {}, storage = {} }
		local bad = false
		local r = 0
		local function rnd(): number
			r = (r * 7919 + 13) % 1000
			return r / 1000
		end
		for _ = 1, 60 do
			for _, family in Buildings.FAMILIES do
				local w = Wishes.generate(family, onlyOak, rnd)
				local wp = if w then w.params else {}
				if w and ((w.kind == "neighbor" and (wp.family == "Green" or wp.building == "oak_tree")) or (w.kind == "pair" and (wp.family == "Green" or wp.near == "Green"))) then
					bad = true
				end
			end
		end
		check("decor: no new goal needs the oak as a liked partner", not bad)
		check("decor: an open goal that needs a Green by the cottage is still met by the oak", Wishes.isSatisfied(
			{ kind = "neighbor", params = { building = C, family = "Green" } }, { items = { item(C, 1, 1), item("oak_tree", 2, 1) }, decor = {}, storage = {} }, nil))
	end)

	run("maple lane", function()
		-- 2x4 checkerboard of cottages and trees: Joy 20 but only Home + Green.
		local twoFam: { any } = {}
		for x = 0, 3 do
			for z = 0, 1 do
				table.insert(twoFam, item(if (x + z) % 2 == 0 then C else T, x, z))
			end
		end
		eq("maple 2x4 Home/Green checkerboard Joy = 20", joyOf(twoFam), 20)
		check("maple Joy 20 with two families fails", not Joy.mapleLaneMet(twoFam))

		local threeFam: { any } = {}
		for _, it in twoFam do
			table.insert(threeFam, if it.x == 1 and it.z == 0 then item(K, 1, 0) else it)
		end
		eq("maple 2x4 with one bakery Joy = 20", joyOf(threeFam), 20)
		check("maple Joy 20 with three families passes", Joy.mapleLaneMet(threeFam))

		local nineteen: { any } = {}
		for _, it in grid3 do
			if not (it.x == 2 and it.z == 2) then
				table.insert(nineteen, it)
			end
		end
		eq("maple 3x3 minus a corner Joy = 19", joyOf(nineteen), 19)
		check("maple Joy 19 with three families fails", not Joy.mapleLaneMet(nineteen))
		local fams = Joy.familiesPlaced(twoFam)
		check("familiesPlaced Home+Green only", fams.Home and fams.Green and not fams.Shop)
	end)

	---------------------------------------------------------------- Blueprint
	run("blueprint", function()
		eq("blueprint COST", Blueprint.COST, 24)
		eq("stamps new", Blueprint.stampsFor(false, false), 1)
		eq("stamps duplicate", Blueprint.stampsFor(true, false), 2)
		eq("stamps starter (new)", Blueprint.stampsFor(false, true), 0)
		eq("stamps starter (owned)", Blueprint.stampsFor(true, true), 0)
		check("canPick 23 false", not Blueprint.canPick(23))
		check("canPick 24 true", Blueprint.canPick(24))

		-- Exhaustive search over every hatch sequence (state = owned set x stamps), real rules:
		-- the family's starter building is already owned via its starter egg (0 stamps).
		local starters: { [string]: string } = { Home = "starter_cozy", Green = "starter_sprout", Shop = "starter_market" }
		for _, family in Buildings.FAMILIES do
			local starterEgg = starters[family]
			local starterId = Eggs.types[starterEgg].weights[1].id
			local randomEgg = Eggs.familyEgg(family)
			for _, excludeRare in { false, true } do
				local ids: { string } = {}
				for _, e in Eggs.types[randomEgg].weights do
					if e.weight > 0 and not (excludeRare and Buildings.byId[e.id].wildcard) then
						table.insert(ids, e.id)
					end
				end
				local startMask = 0
				for i, id in ids do
					if id == starterId then
						startMask += 2 ^ (i - 1)
					end
				end
				local startStamps = Blueprint.stampsFor(false, true)
				local memo: { [number]: { number } } = {}
				local function search(mask: number, stamps: number): (number, number)
					if Blueprint.canPick(stamps) then
						return 0, 0
					end
					local key = mask * 1000 + stamps
					local m = memo[key]
					if m ~= nil then
						return m[1], m[2]
					end
					local worst, best = 0, math.huge
					for i = 1, #ids do
						local bit = 2 ^ (i - 1)
						local owned = math.floor(mask / bit) % 2 == 1
						local nextMask = if owned then mask else mask + bit
						local w, b = search(nextMask, stamps + Blueprint.stampsFor(owned, false))
						if w + 1 > worst then
							worst = w + 1
						end
						if b + 1 < best then
							best = b + 1
						end
					end
					memo[key] = { worst, best }
					return worst, best
				end
				local worst, best = search(startMask, startStamps)
				local tag = family .. (if excludeRare then " (rare never hatched)" else "")
				eq("blueprint worst case eggs to 24, " .. tag, worst, 14)
				eq("blueprint best case eggs to 24, " .. tag, best, 12)
			end
		end
	end)

	---------------------------------------------------------------- Wishes
	local function emptyView(): any
		return { items = {}, decor = {}, storage = {} }
	end

	local views: { [string]: any } = {
		empty = emptyView(),
		lone_cottage = { items = { item(C, 3, 4) }, decor = {}, storage = {} },
		after_tutorial = {
			items = { item(C, 3, 4), item(T, 4, 4), item(K, 2, 4) },
			decor = { item("flowerbed", 3, 5) },
			storage = {},
		},
		grid3_plus_storage = {
			items = grid3,
			decor = { item("bench", 0, 0) },
			storage = { brick_rowhouse = 2, lily_pond = 1, clocktower_manor = 1 },
		},
		-- a level-2 city whose storage reaches level 3 when placed (city_level goals)
		level_up = {
			items = { item(C, 1, 1), item(T, 6, 6) },
			decor = {},
			storage = { oak_tree = 8, flower_garden = 1 },
			city = { xp = 40, level = 2, placedPeak = 2, distinct = { cozy_cottage = true, oak_tree = true }, signatures = {}, tiers = {}, landLevel = 1 },
		},
		scattered = {
			items = { item(C, 0, 0), item(T, 7, 7), item(K, 0, 7), item("brick_rowhouse", 7, 0) },
			decor = {},
			storage = { fruit_stand = 1 },
		},
	}

	local function ownedCounts(view: any): { [string]: number }
		local c: { [string]: number } = {}
		for _, it in view.items do
			if Buildings.byId[it.id] ~= nil then
				c[it.id] = (c[it.id] or 0) + 1
			end
		end
		for id, n in view.storage or {} do
			c[id] = (c[id] or 0) + n
		end
		return c
	end

	-- Independent solver: build a view in which the wish is met, using only what the player owns.
	local function storageList(view: any): { string }
		local out: { string } = {}
		for _, id in sortedKeys(view.storage or {}) do
			for _ = 1, view.storage[id] do
				table.insert(out, id)
			end
		end
		return out
	end
	local function freeCellsOf(view: any): { any }
		local used: { [string]: boolean } = {}
		for _, it in view.items do
			used[Grid.key(it.x, it.z)] = true
		end
		for _, d in view.decor do
			used[Grid.key(d.x, d.z)] = true
		end
		local out = {}
		for x = 0, 7 do
			for z = 0, 7 do
				if not used[Grid.key(x, z)] then
					table.insert(out, { x = x, z = z })
				end
			end
		end
		return out
	end

	local function solve(wish: any, view: any): (boolean, string)
		local p = wish.params
		if wish.kind == "place_more" then
			-- place stored buildings on free cells
			local items = table.clone(view.items)
			local stored, free = storageList(view), freeCellsOf(view)
			for i = 1, p.count or 1 do
				if stored[i] == nil or free[i] == nil then
					return false, "not enough stored buildings or free cells"
				end
				table.insert(items, item(stored[i], free[i].x, free[i].z))
			end
			return Wishes.isSatisfied(wish, { items = items, decor = view.decor, storage = {} }, nil), "placed from storage"
		elseif wish.kind == "pair" then
			local owned = ownedCounts(view)
			local a, b
			for _, id in sortedKeys(owned) do
				local bb = Buildings.byId[id]
				if owned[id] > 0 and bb.family == p.family and a == nil then
					a = id
				end
			end
			for _, id in sortedKeys(owned) do
				local bb = Buildings.byId[id]
				if owned[id] > 0 and bb.family == p.near and b == nil then
					b = id
				end
			end
			if a == nil or b == nil then
				return false, "does not own both families"
			end
			return Wishes.isSatisfied(wish, { items = { item(a, 0, 0), item(b, 1, 0) }, decor = {}, storage = {} }, nil), "pair layout"
		elseif wish.kind == "city_level" then
			if CityLevel == nil or view.city == nil then
				return false, "no city"
			end
			local reach = CityLevel.reachableLevel(view.city, view.items, view.storage, #freeCellsOf(view), Shared)
			return reach >= p.level, "placing storage reaches level " .. tostring(reach)
		elseif wish.kind == "visit" then
			return Wishes.isSatisfied(wish, view, { waved = true }), "visit with wave"
		elseif wish.kind == "neighbor" then
			local owned = ownedCounts(view)
			if (owned[p.building] or 0) < 1 then
				return false, "does not own " .. tostring(p.building)
			end
			owned[p.building] -= 1
			local partner: string? = nil
			for _, id in sortedKeys(owned) do
				local b = Buildings.byId[id]
				if owned[id] > 0 and (b.family == p.family or b.wildcard) then
					partner = id
				end
			end
			if partner == nil then
				return false, "no partner of family " .. tostring(p.family)
			end
			local v = { items = { item(p.building, 0, 0), item(partner, 1, 0) }, decor = {}, storage = {} }
			return Wishes.isSatisfied(wish, v, nil), "neighbor layout"
		elseif wish.kind == "decor" then
			local occupied: { [string]: boolean } = {}
			for _, it in view.items do
				occupied[Grid.key(it.x, it.z)] = true
			end
			for _, d in view.decor do
				occupied[Grid.key(d.x, d.z)] = true
			end
			local items = view.items
			local decor = table.clone(view.decor)
			local need = p.count or 1
			local targets: { any } = {}
			if p.building ~= nil then
				-- clear adjacent cells (other occupants would be moved elsewhere) and fill them
				local keep: { any } = {}
				local around: { [string]: boolean } = {}
				for _, it in view.items do
					if it.id == p.building then
						for _, n in Grid.neighbours(it.x, it.z) do
							around[Grid.key(n.x, n.z)] = true
						end
					end
				end
				for _, it in view.items do
					if it.id == p.building or not around[Grid.key(it.x, it.z)] then
						table.insert(keep, it)
					end
				end
				items = keep
				local filled = 0
				for _, d in decor do
					if d.id == p.decor and around[Grid.key(d.x, d.z)] then
						filled += 1
					end
				end
				for _, it in view.items do
					if it.id == p.building then
						for _, n in Grid.neighbours(it.x, it.z) do
							local k = Grid.key(n.x, n.z)
							local isX = false
							for _, o in keep do
								if o.x == n.x and o.z == n.z then
									isX = true
								end
							end
							local hasMatch = false
							for _, d in decor do
								if d.x == n.x and d.z == n.z and d.id == p.decor then
									hasMatch = true
								end
							end
							if filled < need and not isX and not hasMatch and around[k] then
								table.insert(targets, item(p.decor, n.x, n.z))
								around[k] = false
								filled += 1
							end
						end
					end
				end
			else
				local have = 0
				for _, d in decor do
					if d.id == p.decor then
						have += 1
					end
				end
				for x = 0, 7 do
					for z = 0, 7 do
						if have < need and not occupied[Grid.key(x, z)] then
							table.insert(targets, item(p.decor, x, z))
							have += 1
						end
					end
				end
			end
			for _, d in targets do
				table.insert(decor, d)
			end
			return Wishes.isSatisfied(wish, { items = items, decor = decor, storage = view.storage }, nil),
				"decor placement"
		elseif wish.kind == "joy" then
			local layout = Wishes.suggestLayout(view)
			local owned = ownedCounts(view)
			local cells: { [string]: boolean } = {}
			for _, it in layout do
				local k = Grid.key(it.x, it.z)
				if cells[k] or not Grid.inBounds(it.x, it.z) or (owned[it.id] or 0) < 1 then
					return false, "layout invalid at " .. k
				end
				cells[k] = true
				owned[it.id] -= 1
			end
			local v = { items = layout, decor = view.decor, storage = {} }
			return Wishes.isSatisfied(wish, v, nil), "rearranged owned buildings"
		end
		return false, "unknown kind " .. tostring(wish.kind)
	end

	run("wishes generate", function()
		local rand = makeLcg(777)
		local kindsSeen: { [string]: boolean } = {}
		for _, viewName in sortedKeys(views) do
			local view = views[viewName]
			for _, family in Buildings.FAMILIES do
				local allOk = true
				local reason = ""
				for _ = 1, 40 do
					local w = Wishes.generate(family, view, rand)
					if w ~= nil then
						kindsSeen[w.kind] = true
						local d = Wishes.describe(w)
						local text = d.text
						if w.kind ~= "neighbor" and w.kind ~= "place_more" and w.kind ~= "pair" and w.kind ~= "city_level" then
							allOk = false
							reason = "generated a " .. tostring(w.kind) .. " goal (only neighbor / place_more / pair / city_level)"
						end
						local lower = string.lower(text)
						if string.find(lower, "charm", 1, true) or string.find(lower, "joy", 1, true) then
							allOk = false
							reason = "player text names Charm / Joy: " .. text
						end
						if Wishes.isSatisfied(w, view, nil) then
							allOk = false
							reason = "already satisfied: " .. text
						end
						-- solo-doable: solve() only rearranges buildings the player owns (no decor, no second player)
						local ok, how = solve(w, view)
						if not ok then
							allOk = false
							reason = "not doable (" .. how .. "): " .. text
						end
						if #text > 40 then
							allOk = false
							reason = "text too long: " .. text
						end
						if type(d.reward) ~= "table" or d.reward.coins ~= Wishes.reward(w) or d.reward.coins <= 0 then
							allOk = false
							reason = "reward not the coin reward: " .. text
						end
					end
				end
				check("goals " .. viewName .. " " .. family .. " city kinds only, doable solo, unmet, short, no Charm", allOk, reason)
			end
		end
		check("goals generate neighbor, place_more, pair and city_level", kindsSeen.neighbor == true and kindsSeen.place_more == true
			and kindsSeen.pair == true and kindsSeen.city_level == true)
		check("goals never generate joy, decor or visit", kindsSeen.joy == nil and kindsSeen.decor == nil and kindsSeen.visit == nil)
		local none = true
		for _ = 1, 30 do
			if Wishes.generate("Home", views.empty, rand) ~= nil then
				none = false
			end
		end
		check("wishes empty plot gives no wish (nothing doable)", none)
		eq("wishes KINDS are the generated kinds", table.concat(Wishes.KINDS, ","), "neighbor,place_more,pair,city_level")
		eq("wishes RECOGNISED keeps old kinds", table.concat(Wishes.RECOGNISED, ","), "neighbor,place_more,pair,city_level,decor,joy,visit")
		-- city_level only when the view carries a city and placing storage reaches the next level
		local noCity = table.clone(views.level_up)
		noCity.city = nil
		local anyLevel = false
		for _ = 1, 40 do
			local w = Wishes.generate("Home", noCity, rand)
			anyLevel = anyLevel or (w ~= nil and w.kind == "city_level")
		end
		check("goals: no city in the view -> no city_level goal", not anyLevel)
		-- a lone cottage with nothing else: no partner, best layout = 0 -> nothing doable
		check("wishes lone cottage gives no wish", Wishes.generate("Home", views.lone_cottage, rand) == nil)
		-- the two starters placed apart: a solo neighbor or joy wish exists for every family slot
		local starters = { items = { item(C, 1, 1), item(T, 6, 6) }, decor = {}, storage = {} }
		local allHave = true
		for _, family in Buildings.FAMILIES do
			local w = Wishes.generate(family, starters, rand)
			allHave = allHave and w ~= nil and (w.kind == "neighbor" or w.kind == "pair")
		end
		check("wishes two starters apart: every slot gets a goal", allHave)
	end)

	run("wishes coin rewards", function()
		eq("reward neighbor", Wishes.describe({ kind = "neighbor", params = { building = C, family = "Green" } }).reward.coins, Tuning.WISH_COIN_REWARD.neighbor)
		eq("reward joy", Wishes.describe({ kind = "joy", params = { joy = 5 } }).reward.coins, Tuning.WISH_COIN_REWARD.joy)
		eq("reward old decor wish (still claimable)", Wishes.describe({ kind = "decor", params = { decor = "bench", count = 1 } }).reward.coins, Tuning.WISH_COIN_REWARD.decor)
		eq("reward old visit wish is 0", Wishes.describe({ kind = "visit", params = { target = "any" } }).reward.coins, 0)
		for _, k in { "place_more", "pair", "city_level" } do
			check("reward " .. k .. " > 0 coins", Wishes.reward({ kind = k, params = {} }) > 0)
		end
		eq("reward old tutorial wish = decor reward", Wishes.reward(Wishes.tutorialWish()), Tuning.WISH_COIN_REWARD.decor)
		check("old decor / visit kinds still recognised by isSatisfied", Wishes.isSatisfied({ kind = "visit", params = { target = "any" } }, emptyView(), { waved = true })
			and Wishes.isSatisfied({ kind = "decor", params = { decor = "bench", count = 1 } }, { items = {}, decor = { item("bench", 0, 0) }, storage = {} }, nil))
	end)

	run("wishes describe", function()
		local longest = 0
		local longestText = ""
		local function measure(w: any)
			local d = Wishes.describe(w)
			if #d.text > longest then
				longest = #d.text
				longestText = d.text
			end
			if d.icon == nil or d.icon == "" then
				longest = 999
			end
		end
		for _, bid in Buildings.order do
			for _, f in Buildings.FAMILIES do
				measure({ kind = "neighbor", params = { building = bid, family = f } })
			end
			for _, did in Decor.order do
				for n = 1, Wishes.MAX_DECOR_COUNT do
					measure({ kind = "decor", params = { decor = did, count = n, building = bid } })
					measure({ kind = "decor", params = { decor = did, count = n } })
				end
			end
		end
		measure({ kind = "joy", params = { joy = 999 } })
		measure({ kind = "visit", params = { target = "any" } })
		for n = 1, 3 do
			measure({ kind = "place_more", params = { count = n, target = 99 } })
		end
		for _, a in Buildings.FAMILIES do
			for _, b in Buildings.FAMILIES do
				measure({ kind = "pair", params = { family = a, near = b } })
			end
		end
		measure({ kind = "city_level", params = { level = 99 } })
		measure(Wishes.TUTORIAL)
		check("describe every preset text <= 40 chars", longest <= 40, longestText)
		table.insert(lines, "INFO longest wish text " .. tostring(longest) .. ": " .. longestText)
		-- themes pass: no City Charm; an old joy goal (old saves only, replaced on load) reads as Neighbor Likes
		local charm = Wishes.describe({ kind = "joy", params = { joy = 23 } })
		eq("describe old joy goal says Neighbor Likes", charm.text, "Get 23 Neighbor Likes")
		check("describe old joy goal has no player-facing Joy / Charm", string.find(string.lower(charm.text), "joy", 1, true) == nil
			and string.find(string.lower(charm.text), "charm", 1, true) == nil, charm.text)
		eq("describe place_more", Wishes.describe({ kind = "place_more", params = { count = 2, target = 9 } }).text, "Place 2 more buildings")
		eq("describe place_more singular", Wishes.describe({ kind = "place_more", params = { count = 1, target = 9 } }).text, "Place 1 more building")
		eq("describe pair", Wishes.describe({ kind = "pair", params = { family = "Shop", near = "Home" } }).text, "Put a shop next to a home")
		eq("describe city_level", Wishes.describe({ kind = "city_level", params = { level = 4 } }).text, "Reach City Level 4")
		eq("describe joy wish keeps icon key", charm.icon, "wish_joy")
		local charmMax = Wishes.describe({ kind = "joy", params = { joy = 999 } }).text
		check("describe joy wish <= 40 chars at 999", #charmMax <= 40, charmMax)
		table.insert(lines, "INFO joy wish text " .. tostring(#charmMax) .. ": " .. charmMax)
	end)

	run("wishes tutorial", function()
		local tw = Wishes.tutorialWish()
		local items = { item(C, 3, 4), item(T, 4, 4) }
		local base = { items = items, decor = {}, storage = {} }
		check("tutorial not satisfied without decor", not Wishes.isSatisfied(tw, base, nil))
		local good = { items = items, decor = { item("flowerbed", 3, 5) }, storage = {} }
		check("tutorial satisfied by flowerbed edge-adjacent to cottage", Wishes.isSatisfied(tw, good, nil))
		local diag = { items = items, decor = { item("flowerbed", 4, 5) }, storage = {} }
		check("tutorial not satisfied by diagonal flowerbed", not Wishes.isSatisfied(tw, diag, nil))
		local wrong = { items = items, decor = { item("lamp_post", 3, 5) }, storage = {} }
		check("tutorial not satisfied by other decor", not Wishes.isSatisfied(tw, wrong, nil))
		eq("tutorial layout Joy = 2", joyOf(items), 2)
		eq("tutorial flowerbed adds 0 Joy", joyOf({ item(C, 3, 4), item(T, 4, 4), item("flowerbed", 3, 5) }), 2)
		check("tutorial text <= 40", #Wishes.describe(tw).text <= 40)
		check("tutorial template flagged", Wishes.TUTORIAL.tutorial == true)
	end)

	-- M11 (B20): HatchSequence restore list (LIFO, every entry in a pcall, a second run does nothing), the camera
	-- sampler, and Fx.showcase caps (raised while a token is held, back on release). Client modules, read from the place.
	run("M11 restore list / camera sampler / showcase", function()
		local hac = game:GetService("ReplicatedStorage"):FindFirstChild("HAC")
		local client = hac and hac:FindFirstChild("Client")
		local seqMod = client and client:FindFirstChild("HatchSequence")
		local fxMod = client and client:FindFirstChild("Fx")
		if not (seqMod and fxMod) then
			table.insert(lines, "NOTE HatchSequence / Fx not in the place: M11 checks skipped")
			return
		end
		local HS: any = require(seqMod :: any)
		local order = {}
		local seq = { restore = {} }
		table.insert(seq.restore, { kind = "camera", fn = function() table.insert(order, "camera") end })
		table.insert(seq.restore, { kind = "screen", fn = function() error("SharedSpec: deliberate error, expected") end })
		table.insert(seq.restore, { kind = "fx", fn = function() table.insert(order, "fx") end })
		HS.runRestore(seq, "fx")
		eq("restore by kind runs only that kind", table.concat(order, ","), "fx")
		HS.runRestore(seq)
		eq("restore runs the rest LIFO past an erroring entry", table.concat(order, ","), "fx,camera")
		eq("restore list empty afterwards", #seq.restore, 0)
		HS.runRestore(seq)
		eq("second run does nothing", table.concat(order, ","), "fx,camera")
		local keys = {
			{ t = 1, pos = Vector3.new(0, 0, 0), look = Vector3.zero, fov = 60, ease = "linear" },
			{ t = 2, pos = Vector3.new(10, 0, 0), look = Vector3.zero, fov = 70, ease = "linear" },
		}
		local p, _, f = HS.sampleCam(keys, 1.5)
		check("camera sampler interpolates", math.abs(p.X - 5) < 1e-6 and math.abs(f - 65) < 1e-6)
		local p2 = HS.sampleCam(keys, 9)
		eq("camera sampler holds the last key", p2.X, 10)
		eq("Legendary style carries its build-up cue", HS.RARITY_STYLE.Legendary.buildup, "hatch_buildup_legendary")
		eq("Celestial has its own variant name", HS.RARITY_STYLE.Celestial.variant, "celestial")
		local Fx: any = require(fxMod :: any)
		local c0 = Fx._stats().caps
		local token = {}
		Fx.showcase(token, true)
		local c1 = Fx._stats().caps
		check("showcase raises the caps", c1.emitters == 10 and c1.particles == 450 and c1.lights == 3 and c1.meshes == 24)
		Fx.showcase(token, false)
		local c2 = Fx._stats().caps
		check("showcase release restores the caps", c2.emitters == c0.emitters and c2.particles == c0.particles and c2.lights == c0.lights and c2.meshes == c0.meshes)
	end)

	-- M11 (B21): Fx.faced (the outline / constellation redrawn in the plane facing a camera, pulled toward it) and the
	-- generated building silhouettes (tools/outline_data.py)
	run("M11 Fx.faced / outline data", function()
		local hac = game:GetService("ReplicatedStorage"):FindFirstChild("HAC")
		local client = hac and hac:FindFirstChild("Client")
		local fxMod = client and client:FindFirstChild("Fx")
		local olMod = client and client:FindFirstChild("HatchOutlineData")
		if not (fxMod and olMod) then
			table.insert(lines, "NOTE Fx / HatchOutlineData not in the place: B21 checks skipped")
			return
		end
		local Fx: any = require(fxMod :: any)
		local front = Fx.faced({ Vector3.new(1, 2, -3) }, Vector3.new(0, 5, -10))[1]
		check("faced from the front: axis plane, width x1.03", (front - Vector3.new(1.03, 2, 0)).Magnitude < 1e-4)
		local side = Fx.faced({ Vector3.new(1, 2, -3) }, Vector3.new(-10, 0, 0))[1]
		check("faced from the side: turned, height kept", math.abs(side.Y - 2) < 1e-4 and math.abs(side.X) < 1e-4 and math.abs(math.abs(side.Z) - 1.03) < 1e-4)
		local pulled = Fx.faced({ Vector3.new(0, 0, 0) }, Vector3.new(0, 0, -10), 2)[1]
		check("pull slides toward the camera", (pulled - Vector3.new(0, 0, -2)).Magnitude < 1e-4)
		check("no face: points unchanged", Fx.faced({ Vector3.new(4, 5, 6) }, nil)[1] == Vector3.new(4, 5, 6))
		local D: any = require(olMod :: any)
		local n, bad = 0, {}
		for id, e in D do
			n += 1
			local ok = type(e.h) == "number" and e.h > 0 and type(e.eave) == "number"
			for _, l in { e.l, e.r } do
				ok = ok and type(l) == "table" and #l >= 4 and #l <= 12 and #l % 2 == 0 and math.abs(l[#l] - e.h) < 0.05
			end
			if not ok then
				table.insert(bad, id)
			end
		end
		check("outline data: >= 120 buildings", n >= 120)
		local assets = hac:FindFirstChild("Assets") and hac.Assets:FindFirstChild("Buildings")
		local have, missing = 0, {}
		for _, m in (assets and assets:GetChildren() or {}) do
			if m:IsA("Model") then
				if D[m.Name] then have += 1 else table.insert(missing, m.Name) end
			end
		end
		table.insert(lines, string.format("NOTE outline data covers %d building models; house-shape fallback for %d: %s", have, #missing, table.concat(missing, " ")))
		eq("outline data: every entry well formed (base to peak, <= 6 points a side)", table.concat(bad, ","), "")
	end)

	-- M13P3 B61: the Void Legendary "Star-stitch" timeline (contract A6 / section 3) and its cues
	run("M13P3 Void reveal timeline", function()
		local hac = game:GetService("ReplicatedStorage"):FindFirstChild("HAC")
		local client = hac and hac:FindFirstChild("Client")
		local mod = client and client:FindFirstChild("HatchTierVoid")
		if not mod then
			table.insert(lines, "NOTE HatchTierVoid not in the place: B61 check skipped")
			return
		end
		local V: any = require(mod :: any)
		local names = {}
		for _, p in V.PIECES do
			table.insert(names, p.name)
		end
		eq("void: build order", table.concat(names, ","), "foundation,walls,roof,trim,chimney,signature")
		local gaps = true
		for i = 2, #V.PIECES do
			local d = V.PIECES[i].t - V.PIECES[i - 1].t
			gaps = gaps and d >= 0.19 and d <= 0.3
		end
		check("void: pieces 0.2 to 0.3 s apart", gaps)
		local last = V.PIECES[#V.PIECES]
		check("void: telescope lands before `land` (3.60), the sting follows tick 6 and its top note (+0.48) beats the card",
			last.t + last.dur <= 3.6 + 1e-6 and V.STING > last.hit and V.STING + 0.48 < 4.0 and V.beats.sting == V.STING
			and V.beats.stitch_signature == last.hit)
		check("void: own build-up cue, sting not at rise", V.chargeCue == "void_charge" and V.lateSting == true)
		local sfxMod = client:FindFirstChild("Sfx")
		local Sfx: any = sfxMod and require(sfxMod :: any)
		local cues = Sfx and Sfx.has("void_charge") and Sfx.has("void_lid") and Sfx.has("void_sparkle")
		for i = 1, 6 do
			cues = cues and Sfx.has("void_tick_" .. i)
		end
		check("void: every cue name of contract section 3 exists in Sfx", cues == true)
	end)

	-- M11 (B22): the Mythic traces' roof peak is where the real peak is seen from the camera at the meeting time
	run("M11 Mythic trace peak", function()
		local hac = game:GetService("ReplicatedStorage"):FindFirstChild("HAC")
		local mod = hac and hac:FindFirstChild("Client") and hac.Client:FindFirstChild("HatchTierMythic")
		if not mod then
			table.insert(lines, "NOTE HatchTierMythic not in the place: B22 check skipped")
			return
		end
		local M: any = require(mod :: any)
		local function api(cam)
			return { frame = CFrame.identity, building = function()
				return CFrame.identity, 1
			end, cameraAt = function()
				return cam
			end }
		end
		local ol = { peak = Vector3.new(2, 10, -1), left = { Vector3.new(-3, 0, -1), Vector3.new(2, 10, -1) },
			right = { Vector3.new(3, 0, -1), Vector3.new(2, 10, -1) } }
		local lines1, front = M._traceLines(api(Vector3.new(0, 0, -10)), ol, 3.45)
		check("trace peak from the front: the peak itself", (front - Vector3.new(2, 10, 0)).Magnitude < 1e-4)
		check("trace lines end on the peak, walls widened", lines1[1][2] == front and lines1[2][2] == front
			and math.abs(lines1[1][1].X + 3 * 1.35) < 1e-4)
		local _, side = M._traceLines(api(Vector3.new(-10, 0, 0)), ol, 3.45)
		check("trace peak from the side: on the sight line through the axis plane", math.abs(side.X) < 1e-4
			and math.abs(side.Y - 10 * 10 / 12) < 1e-3 and side.Z == 0)
	end)

	-- M13P3 B65 (R11-39): the shared stage for the big hatches: one owner, originals saved once, released by the owner's
	-- restore entry only (fake parts: plain tables with the two properties the stage writes)
	run("M13P3 shared hatch stage", function()
		local hac = game:GetService("ReplicatedStorage"):FindFirstChild("HAC")
		local seqMod = hac and hac:FindFirstChild("Client") and hac.Client:FindFirstChild("HatchSequence")
		if not seqMod then
			table.insert(lines, "NOTE HatchSequence not in the place: B65 checks skipped")
			return
		end
		local HS: any = require(seqMod :: any)
		local S = HS._stage
		local a, b = { restore = {} }, { restore = {} }
		local part = { Parent = true, LocalTransparencyModifier = 0.2 }
		local gui = { Parent = true, Enabled = true }
		check("stage free at start", S.state.owner == nil)
		check("first claim takes the stage", S.claim(a) == true and S.state.owner == a)
		check("owner's claim again is true, adds no second restore entry", S.claim(a) == true and #a.restore == 1)
		check("second sequence refused", S.claim(b) == false and S.state.owner == a and #b.restore == 0)
		S.set(a, part, 1)
		S.set(a, part, 0.5)
		S.set(a, gui, false)
		S.set(b, part, 0.9)
		check("owner writes, non-owner ignored", part.LocalTransparencyModifier == 0.5 and gui.Enabled == false)
		check("original saved once (before the first write)", S.state.saved[part] == 0.2 and S.state.saved[gui] == true)
		check("non-owner release refused", S.release(b) == false and S.state.owner == a and part.LocalTransparencyModifier == 0.5)
		HS.runRestore(a)
		check("owner's restore entry releases and puts originals back", S.state.owner == nil
			and part.LocalTransparencyModifier == 0.2 and gui.Enabled == true and next(S.state.saved) == nil)
		part.LocalTransparencyModifier = 0.7
		check("release twice is a no-op", S.release(a) == false and part.LocalTransparencyModifier == 0.7)
		HS.runRestore(a)
		check("restore list run twice changes nothing", part.LocalTransparencyModifier == 0.7 and S.state.owner == nil)
		check("after release another sequence can claim", S.claim(b) == true and S.state.owner == b)
		local gone = { Parent = nil, LocalTransparencyModifier = 0 }
		S.set(b, gone, 1)
		HS.runRestore(b)
		check("a removed part is skipped on release (respawned avatar)", gone.LocalTransparencyModifier == 1 and S.state.owner == nil)
	end)

	table.insert(lines, string.format("SUMMARY %d passed, %d failed", passed, failed))
	return { passed = passed, failed = failed, lines = lines }
end
