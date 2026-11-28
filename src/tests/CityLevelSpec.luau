--!strict
-- Pure tests for ReplicatedStorage.HAC.Shared.CityLevel (themes pass, docs/CITY_LEVEL.md). No services.
-- Usage: require(CityLevelSpec)(Shared) -> {passed, failed, lines}. Shared must hold CityLevel and Buildings.

return function(Shared: { [string]: any }): { passed: number, failed: number, lines: { string } }
	local CityLevel = Shared.CityLevel
	local Buildings = Shared.Buildings
	local passed, failed = 0, 0
	local lines: { string } = {}

	local function check(name: string, cond: any, detail: any?)
		if cond then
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
	local function lcg(seed: number): () -> number
		local s = seed
		return function(): number
			s = (1664525 * s + 1013904223) % 4294967296
			return s / 4294967296
		end
	end
	local function count(t: any): number
		local n = 0
		for _ in t do
			n += 1
		end
		return n
	end
	local function copy(v: any): any
		if type(v) ~= "table" then
			return v
		end
		local t = {}
		for k, x in v do
			t[k] = copy(x)
		end
		return t
	end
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

	local XP, LEVELS = CityLevel.XP, CityLevel.LEVELS
	local C3 = CityLevel.CRADLE3_LEVEL

	-- places id at (x, z) into items and reports to CityLevel (what Rules.Place does)
	local function place(city: any, items: { any }, id: string, x: number, z: number): any
		table.insert(items, { id = id, x = x, z = z, r = 0 })
		return CityLevel.onPlaced(city, items, id, Shared)
	end

	run("table", function()
		check("LEVELS[1] = 0", LEVELS[1] == 0)
		local inc = true
		for i = 2, #LEVELS do
			inc = inc and LEVELS[i] > LEVELS[i - 1]
		end
		check("LEVELS strictly increasing", inc)
		check("3rd cradle unlock at CRADLE3_LEVEL", CityLevel.UNLOCKS[C3] == "cradle_3", CityLevel.UNLOCKS[C3])
		-- free-build economy (docs/ECONOMY_FREEBUILD.md 9.2): cradles 3 / 4 / 5 at City Level 2 / 4 / 7
		check("3rd cradle level is 2 (both starters placed)", C3 == 2, C3)
		check("UNLOCKS = cradle_3 @2, cradle_4 @4, cradle_5 @7, nothing else", CityLevel.UNLOCKS[2] == "cradle_3"
			and CityLevel.UNLOCKS[4] == "cradle_4" and CityLevel.UNLOCKS[7] == "cradle_5" and count(CityLevel.UNLOCKS) == 3)
		check("CRADLE_LEVELS 3 -> 2, 4 -> 4, 5 -> 7", CityLevel.CRADLE_LEVELS[3] == 2 and CityLevel.CRADLE_LEVELS[4] == 4
			and CityLevel.CRADLE_LEVELS[5] == 7)
		local want = { 2, 3, 3, 4, 4, 4, 5, 5, 5, 5 }
		local ok = true
		for l = 1, 10 do
			ok = ok and CityLevel.cradlesAt(l, 2) == want[l]
		end
		check("cradlesAt(level 1..10) = 2,3,3,4,4,4,5,5,5,5", ok)
		check("cradlesAt never below the start count", CityLevel.cradlesAt(1, 3) == 3 and CityLevel.cradlesAt(0 / 0, 2) == 2)
		check("CRADLES_MAX = 5 (the porch)", (Shared.Config or {}).CRADLES_MAX == 5, (Shared.Config or {}).CRADLES_MAX)
		check("levelFor(0) = 1, garbage = 1", CityLevel.levelFor(0) == 1 and CityLevel.levelFor(0 / 0) == 1
			and CityLevel.levelFor(-5) == 1 and CityLevel.levelFor((nil :: any)) == 1)
		local edges = true
		for l = 2, #LEVELS do
			edges = edges and CityLevel.levelFor(LEVELS[l]) == l and CityLevel.levelFor(LEVELS[l] - 1) == l - 1
		end
		check("levelFor exact at every threshold", edges)
		check("levelFor beyond the table = MAX_LEVEL", CityLevel.levelFor(LEVELS[#LEVELS] * 10) == CityLevel.MAX_LEVEL)
		check("every rarity of the catalogue has first-place XP, commons > 0",
			XP.FIRST_PLACE.Common > 0 and XP.FIRST_PLACE.Uncommon and XP.FIRST_PLACE.Rare and XP.FIRST_PLACE.Legendary
				and XP.FIRST_PLACE.Mythic and XP.FIRST_PLACE.Celestial)
		local rising = true
		local prev = 0
		for _, r in Buildings.RARITIES do
			local v = XP.FIRST_PLACE[r]
			rising = rising and type(v) == "number" and v >= prev
			prev = v or prev
		end
		check("first-place XP never falls with rarity", rising)
		local u = CityLevel.unlocksBetween(1, 5)
		check("unlocksBetween(1, 5) lists cradle_3 then cradle_4, once each", #u == 2 and u[1] == "cradle_3" and u[2] == "cradle_4")
		local u35 = CityLevel.unlocksBetween(3, 5)
		check("unlocksBetween(3, 5) = cradle_4 only (cradle_3 not repeated)", #u35 == 1 and u35[1] == "cradle_4")
		local u7 = CityLevel.unlocksBetween(5, 9)
		check("unlocksBetween(5, 9) = cradle_5 only", #u7 == 1 and u7[1] == "cradle_5")
		local ul = CityLevel.unlockList(1)
		check("unlockList sorted by level, nothing reached at 1", #ul == 3 and ul[1].level == C3 and ul[2].level == 4
			and ul[3].level == 7 and not ul[1].reached and not ul[3].reached)
		local ul4 = CityLevel.unlockList(4)
		check("unlockList marks reached (level 4: cradles 3 and 4, not 5)", ul4[1].reached and ul4[2].reached and not ul4[3].reached)
	end)

	run("new / progress", function()
		local c = CityLevel.new()
		check("new city: xp 0, level 1, peak 0, empty sets, land 1", c.xp == 0 and c.level == 1 and c.placedPeak == 0
			and next(c.distinct) == nil and next(c.signatures) == nil and next(c.tiers) == nil and c.landLevel == 1)
		local p = CityLevel.progress(c)
		check("progress new: level 1, xpThis 0, xpNext = LEVELS[2], nextLevel 2", p.level == 1 and p.xpThis == 0
			and p.xpNext == LEVELS[2] and p.nextLevel == 2)
		c.xp = LEVELS[2] + 7
		c.level = 2
		p = CityLevel.progress(c)
		check("progress mid-level", p.level == 2 and p.xpThis == 7 and p.xpNext == LEVELS[3] - LEVELS[2])
		local top = CityLevel.progress({ xp = LEVELS[#LEVELS] + 999, level = 1 })
		check("progress at max: no next level, full bar", top.level == CityLevel.MAX_LEVEL and top.nextLevel == nil and top.xpNext == 0)
		check("progress(nil) is level 1", CityLevel.progress(nil).level == 1)
		local hi = CityLevel.progress({ xp = 0, level = 3 })
		check("progress keeps a stored level above levelFor(xp) (never drops)", hi.level == 3 and hi.xpThis == 0)
	end)

	run("onPlaced", function()
		local c = CityLevel.new()
		local items = {}
		local g = place(c, items, "cozy_cottage", 1, 1)
		check("first cottage: first-place + 1 peak", g.xpGained == XP.FIRST_PLACE.Common + XP.PEAK and c.placedPeak == 1, g.xpGained)
		g = place(c, items, "oak_tree", 6, 6)
		check("the two starters placed -> level 2, unlocks the 3rd cradle", c.level == 2 and g.leveledTo == 2 and #g.unlocks == 1
			and g.unlocks[1] == "cradle_3", c.xp)
		g = place(c, items, "oak_tree", 5, 5)
		check("a second oak: peak only", g.xpGained == XP.PEAK and c.distinct.oak_tree == true)
		-- store the oak (Rules removes the item; CityLevel is not called) and re-place the same copy
		table.remove(items, #items)
		local before = c.xp
		g = place(c, items, "oak_tree", 0, 0)
		check("re-placing the same copy adds nothing", g.xpGained == 0 and c.xp == before)
		local r = place(c, items, "rainbow_fountain", 2, 2)
		check("a classic Rare gives its rarity's XP", r.xpGained == XP.FIRST_PLACE.Rare + XP.PEAK, r.xpGained)
		local u = CityLevel.onPlaced(c, items, "castle", Shared)
		check("an unknown id adds nothing", u.xpGained == 0 and c.distinct.castle == nil)
		-- tier: every classic Common once
		local c2 = CityLevel.new()
		local it2 = {}
		local tierSeen = 0
		for i, id in { "cozy_cottage", "brick_rowhouse", "oak_tree", "flower_garden", "corner_bakery", "fruit_stand" } do
			local gg = place(c2, it2, id, i, 0)
			if c2.tiers["classic:Common"] then
				tierSeen += 1
			end
			if i < 6 then
				check("classic Common tier not complete before the 6th (" .. id .. ")", c2.tiers["classic:Common"] == nil)
			else
				check("classic Common tier completes on the 6th: + tier XP", gg.xpGained == XP.FIRST_PLACE.Common + XP.PEAK + XP.TIER.Common, gg.xpGained)
			end
		end
		check("six commons: XP 6 x (10 + 10) + 20 = 140 -> level 3", c2.xp == 140 and c2.level == 3, c2.xp)
		-- themed tier: both Wild West Rares
		local c3 = CityLevel.new()
		local it3 = {}
		place(c3, it3, "ww_adobe_casita", 0, 0)
		check("one Wild West Rare: tier open", c3.tiers["wildwest:Rare"] == nil)
		local gt = place(c3, it3, "ww_general_store", 1, 0)
		check("both Wild West Rares: tier complete, + tier XP", c3.tiers["wildwest:Rare"] == true
			and gt.xpGained == XP.FIRST_PLACE.Rare + XP.PEAK + XP.TIER.Rare, gt.xpGained)
		local gc = place(c3, it3, "md_aurora_tower", 2, 0)
		check("a Celestial gives the most first-place XP", gc.xpGained == XP.FIRST_PLACE.Celestial + XP.PEAK, gc.xpGained)
	end)

	-- Suburban pass: the original 15 are themes garden / cottage / marketstreet now, but their City Level tier group stays
	-- "classic" (Buildings tierTheme; saved keys "classic:Common" keep their meaning, no XP shift). Every other building's
	-- tier group is its theme: the four Suburban Commons are their own tier.
	run("tier groups (tierTheme)", function()
		local cot = Buildings.byId.cozy_cottage
		check("cozy_cottage: theme cottage, tierTheme classic", cot and cot.theme == "cottage" and cot.tierTheme == "classic",
			cot and `{cot.theme} / {cot.tierTheme}`)
		local sb = Buildings.byId.sb_porch_bungalow
		check("sb_porch_bungalow: tierTheme suburban", sb and sb.tierTheme == "suburban", sb and sb.tierTheme)
		local c = CityLevel.new()
		local items = {}
		local subs = Buildings.byThemeRarity("suburban", "Common")
		check("six Suburban Commons (M14 Part 4: was four)", #subs == 6, #subs)
		local last: any = nil
		for i, id in subs do
			last = place(c, items, id, i, 0)
		end
		check("all six Suburban Commons: tier suburban:Common complete (+ tier XP on the 6th)", c.tiers["suburban:Common"] == true
			and last and last.xpGained == XP.FIRST_PLACE.Common + XP.PEAK + XP.TIER.Common, last and last.xpGained)
		check("Suburban Commons never complete the classic Common tier", c.tiers["classic:Common"] == nil)
		check("no per-theme classic tiers (garden / cottage / marketstreet keys never used)", c.tiers["cottage:Common"] == nil
			and c.tiers["garden:Common"] == nil and c.tiers["marketstreet:Common"] == nil)
	end)

	run("onLand", function()
		local c = CityLevel.new()
		local g = CityLevel.onLand(c, 2)
		check("land 2: + LAND XP once", g.xpGained == XP.LAND and c.landLevel == 2)
		check("land 2 again: nothing", CityLevel.onLand(c, 2).xpGained == 0 and c.xp == XP.LAND)
		check("land 1 / lower: nothing, never lowers", CityLevel.onLand(c, 1).xpGained == 0 and c.landLevel == 2)
		check("land 4 (skipping 3 cannot happen in Rules, still counted per level)", CityLevel.onLand(c, 4).xpGained == 2 * XP.LAND)
	end)

	-- No farming: a city where every copy has stood once; 1,000 random moves / stores / re-places / swaps never change
	-- XP, level, peak or the distinct set.
	run("no farming", function()
		local rand = lcg(4242)
		local c = CityLevel.new()
		local items: { any } = {}
		local ids = { "cozy_cottage", "oak_tree", "brick_rowhouse", "flower_garden", "corner_bakery", "oak_tree", "lily_pond", "md_corner_cafe" }
		for i, id in ids do
			place(c, items, id, i - 1, 0)
		end
		local snap = copy(c)
		local stored: { string } = {}
		local cells: { [string]: boolean } = {}
		local function key(x: number, z: number): string
			return x .. "," .. z
		end
		for _, it in items do
			cells[key(it.x, it.z)] = true
		end
		local function freeCell(): (number, number)
			for _ = 1, 200 do
				local x, z = math.floor(rand() * 8), math.floor(rand() * 8)
				if not cells[key(x, z)] then
					return x, z
				end
			end
			return -1, -1
		end
		local ok = true
		local maxGain = 0
		for _ = 1, 1000 do
			local op = rand()
			if op < 0.3 and #items > 0 then
				-- store
				local i = math.floor(rand() * #items) + 1
				local it = table.remove(items, i)
				cells[key(it.x, it.z)] = nil
				table.insert(stored, it.id)
			elseif op < 0.6 and #stored > 0 then
				-- re-place a stored copy (the only op Rules reports to CityLevel)
				local i = math.floor(rand() * #stored) + 1
				local id = table.remove(stored, i) :: string
				local x, z = freeCell()
				if x >= 0 then
					cells[key(x, z)] = true
					local g = place(c, items, id, x, z)
					maxGain = math.max(maxGain, g.xpGained)
				else
					table.insert(stored, id)
				end
			elseif op < 0.85 and #items > 0 then
				-- move
				local i = math.floor(rand() * #items) + 1
				local x, z = freeCell()
				if x >= 0 then
					cells[key(items[i].x, items[i].z)] = nil
					items[i].x, items[i].z = x, z
					cells[key(x, z)] = true
				end
			elseif #items >= 2 then
				-- swap two buildings
				local a, b = items[1], items[#items]
				a.x, b.x = b.x, a.x
				a.z, b.z = b.z, a.z
			end
			ok = ok and c.xp == snap.xp and c.level == snap.level and c.placedPeak == snap.placedPeak
		end
		check("1,000 random move / store / re-place / swap ops never change XP, level or peak", ok and maxGain == 0, maxGain)
		check("distinct set unchanged", deepEqual(c.distinct, snap.distinct))
		-- everything stored: nothing drops
		local before = CityLevel.progress(c)
		for _ = 1, #items do
			table.insert(stored, table.remove(items).id)
		end
		local after = CityLevel.progress(c)
		check("storing everything never lowers the level or XP", after.level == before.level and after.xp == before.xp and c.placedPeak == snap.placedPeak)
	end)

	-- Commons + land only reach the 3rd-cradle level (no Rare+, no luck), and how many buildings it takes.
	run("reachable with commons", function()
		local function placedToLevel(seq: { string }, land: number?, target: number?): number
			local c = CityLevel.new()
			local items = {}
			if land then
				for l = 2, land do
					CityLevel.onLand(c, l)
				end
			end
			for i = 1, 200 do
				local id = seq[math.min(i, #seq)]
				place(c, items, id, i % 15, i // 15)
				if c.level >= (target or 3) then
					return i
				end
			end
			return math.huge
		end
		local worst = placedToLevel({ "cozy_cottage", "oak_tree", "oak_tree" }) -- every hatch a duplicate oak
		check("worst luck (only duplicate oaks): level 3 at 11 buildings", worst == 11, worst)
		local typical = placedToLevel({ "cozy_cottage", "oak_tree", "flower_garden", "lily_pond", "oak_tree" })
		check("typical (4 distinct, one Uncommon): level 3 at 9 buildings", typical == 9, typical)
		local good = placedToLevel({ "cozy_cottage", "oak_tree", "flower_garden", "brick_rowhouse", "corner_bakery", "oak_tree" })
		check("five distinct commons: level 3 at 8 buildings", good == 8, good)
		local land = placedToLevel({ "cozy_cottage", "oak_tree", "oak_tree" }, 2)
		check("duplicates + land level 2: level 3 sooner (9 buildings)", land == 9, land)
		-- the cradle levels with commons only (free-build economy: 3rd cradle = the two starters)
		check("3rd cradle (level 2) at the two starters", placedToLevel({ "cozy_cottage", "oak_tree", "oak_tree" }, nil, C3) == 2)
		local c4 = placedToLevel({ "cozy_cottage", "oak_tree", "oak_tree" }, nil, 4)
		local c5 = placedToLevel({ "cozy_cottage", "oak_tree", "oak_tree" }, nil, 7)
		check("4th / 5th cradle reachable with duplicate commons only", c4 < math.huge and c5 < math.huge and c4 < c5, `{c4} {c5}`)
		-- the whole ladder with classic commons and land only: level 10 (no Rare+ ever needed for the core unlocks)
		local c = CityLevel.new()
		local items = {}
		local commons = { "cozy_cottage", "brick_rowhouse", "oak_tree", "flower_garden", "corner_bakery", "fruit_stand" }
		for l = 2, 5 do
			CityLevel.onLand(c, l)
		end
		for i = 1, 150 do
			place(c, items, commons[(i - 1) % 6 + 1], i % 10, i // 10)
		end
		check("commons + all land (150 standing): every unlock reached", c.level >= C3 and c.level >= 10, c.level)
	end)

	run("reachableLevel", function()
		local c = CityLevel.new()
		local items = {}
		place(c, items, "cozy_cottage", 0, 0)
		place(c, items, "oak_tree", 1, 0)
		local r = CityLevel.reachableLevel(c, items, { flower_garden = 1, oak_tree = 8 }, 62, Shared)
		check("reachable: 2 standing + 9 in storage -> level 3", r == 3, r)
		check("reachable: no free cell -> stays", CityLevel.reachableLevel(c, items, { oak_tree = 9 }, 0, Shared) == c.level)
		check("reachable: pure (city unchanged)", c.xp == 40 and c.distinct.flower_garden == nil and c.placedPeak == 2)
	end)

	run("backfill", function()
		local function prof(t: any): any
			t.plot = t.plot or { items = {}, decor = {} }
			t.owned = t.owned or {}
			t.goals = t.goals or { mapleLane = false }
			return t
		end
		local empty = CityLevel.backfill(prof({}), Shared)
		check("backfill empty save: level 1, xp 0", empty.level == 1 and empty.xp == 0)
		local p = prof({
			plot = { items = { { id = "cozy_cottage", x = 3, z = 4 }, { id = "oak_tree", x = 2, z = 4 } }, decor = {} },
			owned = { cozy_cottage = true, oak_tree = true, lily_pond = true },
		})
		local c = CityLevel.backfill(p, Shared)
		check("backfill: distinct = placed + owned, peak = placed", c.distinct.cozy_cottage and c.distinct.oak_tree and c.distinct.lily_pond
			and c.placedPeak == 2 and c.xp == 10 + 10 + 15 + 20, c.xp)
		-- never more than placing everything owned would give
		local sim = CityLevel.new()
		local items = {}
		place(sim, items, "cozy_cottage", 0, 0)
		place(sim, items, "oak_tree", 1, 0)
		place(sim, items, "lily_pond", 2, 0)
		check("backfill <= placing everything owned", c.xp <= sim.xp, `{c.xp} {sim.xp}`)
		local again = CityLevel.backfill(p, Shared)
		check("backfill is deterministic", deepEqual(c, again))
		local maple = prof({
			plot = { items = { { id = "cozy_cottage", x = 3, z = 4 } }, decor = {} },
			owned = { cozy_cottage = true }, goals = { mapleLane = true },
		})
		local m = CityLevel.backfill(maple, Shared)
		check("backfill: a Maple Lane holder gets at least the 3rd-cradle level", m.level >= C3 and m.xp >= LEVELS[C3], m.level)
		local landed = CityLevel.backfill(prof({ land = { level = 3 } }), Shared)
		check("backfill: land level counted", landed.xp == 2 * XP.LAND and landed.landLevel == 3)
		local sig = CityLevel.backfill(prof({ plot = { items = { { id = "md_aurora_tower", x = 0, z = 0 } }, decor = {} } }), Shared)
		check("backfill: a placed signature building is marked seen (no moment on load)", sig.signatures.md_aurora_tower == true)
	end)

	run("sanitize", function()
		local c = CityLevel.sanitize({ xp = 0 / 0, level = "x", placedPeak = -3, distinct = 5 })
		check("sanitize garbage", c.xp == 0 and c.level == 1 and c.placedPeak == 0 and type(c.distinct) == "table"
			and type(c.signatures) == "table" and type(c.tiers) == "table" and c.landLevel == 1)
		local k = CityLevel.sanitize({ xp = 500, level = 2, placedPeak = 4 })
		check("sanitize raises a stale level to levelFor(xp)", k.level == CityLevel.levelFor(500))
		local h = CityLevel.sanitize({ xp = 10, level = 5 })
		check("sanitize keeps a higher stored level (never drops)", h.level == 5)
	end)

	table.insert(lines, 1, `CityLevelSpec: {passed} passed, {failed} failed`)
	return { passed = passed, failed = failed, lines = lines }
end
