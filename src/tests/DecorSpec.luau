--!nonstrict
-- M14 P4 DC1 (contract M14_PART4 5a, docs/m14/D3_new_decorations_list.md): the 26 decorations. Usage:
-- require(DecorSpec)(Shared) -> { passed, failed, lines }; run by HAC_RunSpec / studio/RunTests.luau like every *Spec.
-- Rules / Fixtures come from ServerScriptService.HAC (under RunTests: its Source loader). Pure: fake clock, seeded rolls.
--   1. data: four groups (Decor.GROUPS, GROUP_WORD) cover every id exactly once, no `theme` field, 26 ids (21 new, not
--      legacy), names <= 15 characters, no id is a building id, every id has a footprint of whole eighths of a cell
--      between 1/8 and 0.95 (M15; it was one cell for every id), `light` only on lit pieces;
--   2. prices: Tuning.DECOR_SHOP = 25 rows, every sold id known and unique, whole positive prices, no Rebirth gate, path
--      not sold, every other id sold;
--   3. the stall view (Rules.publicState.decorShop) carries `group` = Decor's group on every row, in DECOR_SHOP order;
--   4. new ids: BuyDecor (one copy, coins down by the price), Place, the cap of 40 filled with new ids (41st refused
--      "decor_full"), a save / load round trip keeps them;
--   5. an unknown decor id in a saved profile (owned and placed) loads without error and is not lost;
--   6. a checkpoint-13 profile (every Fixtures save; no new ids) loads to exactly the same profile under the new
--      catalogue as under the checkpoint-13 one (the five old ids and four old shop rows, rebuilt here).
-- M15 A2 (worker W1, docs/m15/W1_footprint_rules.md):
--   7. footprint data: every row but the path has `art`, the path the literal full square; the sizes at load are the
--      rule applied to the active factor; the table for factor 0.5 is pinned (tools/decor_sizes.py --luau); the rule
--      holds for every factor from 0.45 to 0.65 and for 1.0 (whole eighths, 1/8 .. 0.95, covers the art, never shrinks
--      when the factor grows); Decor.resize switches and restores; the templates in ReplicatedStorage.HAC.Assets.Decor
--      measure what `art` says, and the footprint covers the scaled Collider at every 15-degree turn (axis check);
--   8. saved layouts: every fixture and legacy save loads (Rules.onLoad) under the new sizes with every item the old
--      0.95 sizes kept, at the same pose; plus dense plots that are legal under the OLD sizes at every land level
--      (free poses, roads) load with no item moved, stored or returned;
--   9. the cap: Decor.CAP = 40 is the number Rules Place enforces (lowering it lowers the server's limit).

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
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
	local function run(label: string, f: () -> ())
		local ok, err = pcall(f)
		check(label .. " ran without error", ok, err)
	end

	local Decor, Tuning, Buildings, Footprint = Shared.Decor, Shared.Tuning, Shared.Buildings, Shared.Footprint
	if not (Decor and Tuning and Buildings and Footprint) then
		check("DecorSpec: Shared.Decor / Tuning / Buildings / Footprint loaded", false)
		return { passed = passed, failed = failed, lines = lines }
	end

	local NEW = { "tulip_planter", "round_shrub", "small_pine", "bird_bath", "topiary_ball", "rose_arch", "picnic_table",
		"picket_fence", "little_fountain", "bike_rack", "flower_cart", "candy_lamp", "fire_bowl", "string_lights",
		"lantern_stand", "twinkle_bush", "snowman", "festive_tree", "gift_pile", "snow_sled", "snow_fort" }
	local OLD = { "flowerbed", "lamp_post", "bench", "hedge", "path" }
	local GROUP_COUNT = { garden = 8, street = 7, lights = 6, winter = 5 } -- 21 new + the five old ones

	---------------------------------------------------------------- 1. data
	run("data", function()
		check("26 decor ids", #Decor.list == 26 and #Decor.order == 26, #Decor.list)
		check("GROUPS = garden, street, lights, winter", type(Decor.GROUPS) == "table" and #Decor.GROUPS == 4
			and Decor.GROUPS[1] == "garden" and Decor.GROUPS[2] == "street" and Decor.GROUPS[3] == "lights" and Decor.GROUPS[4] == "winter")
		for _, g in Decor.GROUPS do
			local w = Decor.GROUP_WORD and Decor.GROUP_WORD[g]
			check("group " .. g .. " has a one-word name", type(w) == "string" and #w > 0 and not string.find(w, " "), w)
		end
		local inGroup, seen = {}, {}
		local covered = 0
		for _, d in Decor.list do
			check("decor " .. d.id .. " listed once", not seen[d.id])
			seen[d.id] = true
			check("decor " .. d.id .. " has a known group", type(d.group) == "string" and table.find(Decor.GROUPS, d.group) ~= nil, d.group)
			check("decor " .. d.id .. " has no theme field (the group is never a theme)", (d :: any).theme == nil)
			check("decor " .. d.id .. " groupOf", Decor.groupOf(d.id) == d.group)
			inGroup[d.group] = (inGroup[d.group] or 0) + 1
			covered += 1
			check("decor " .. d.id .. " name 1..15 characters", type(d.name) == "string" and #d.name >= 1 and #d.name <= 15, d.name)
			check("decor " .. d.id .. " is not a building id", Buildings.byId[d.id] == nil)
			-- M15 A2: an item-appropriate footprint (was one cell, 0.95 x 0.95, for every id): whole eighths of a cell
			-- (whole studs), at least 1/8, never above 0.95 (so it lies inside the old square); section 7 pins the numbers
			local w, dd = Footprint.size(d.id, "decor")
			local w2, d2 = Footprint.size(d.id)
			local function side(v: number): boolean
				return v >= 1 / 8 and v <= 0.95 and (v * 8 == math.floor(v * 8) or v == 0.95)
			end
			check("decor " .. d.id .. " footprint: whole eighths of a cell, 1/8 .. 0.95 on both sides", side(w) and side(dd)
				and w2 == w and d2 == dd, `{w} x {dd}`)
			check("decor " .. d.id .. " light flag only on a lights piece or the festive tree", d.light == nil or (d.light == true
				and (d.group == "lights" or d.id == "festive_tree")))
		end
		local sum = 0
		for g, n in GROUP_COUNT do
			check("group " .. g .. " holds " .. n, inGroup[g] == n, inGroup[g])
			sum += inGroup[g] or 0
		end
		check("the groups cover every id exactly once", sum == #Decor.list and covered == #Decor.list)
		for _, id in NEW do
			local d = Decor.byId[id]
			check("new " .. id .. " known, not legacy, not flat", d ~= nil and d.legacy == false and d.flat == false)
		end
		for _, id in OLD do
			check("old " .. id .. " still legacy", Decor.isLegacy(id))
		end
		check("lamp_post keeps its light", Decor.byId.lamp_post.light == true)
	end)

	---------------------------------------------------------------- 2. prices
	run("prices", function()
		local rows = Tuning.DECOR_SHOP
		check("25 shop rows", #rows == 25, #rows)
		local sold = {}
		for _, r in rows do
			check("shop " .. tostring(r.id) .. " is a known decor id", Decor.byId[r.id] ~= nil)
			check("shop " .. tostring(r.id) .. " once", not sold[r.id])
			sold[r.id] = true
			check("shop " .. tostring(r.id) .. " price is whole and positive", type(r.price) == "number" and r.price > 0
				and r.price == math.floor(r.price) and r.price <= 400, r.price)
			check("shop " .. tostring(r.id) .. " has no Rebirth gate", r.rebirths == nil)
		end
		check("path is not sold", not sold.path)
		for _, d in Decor.list do
			if d.id ~= "path" then
				check("decor " .. d.id .. " is sold", sold[d.id] == true)
			end
		end
		-- D3's ladder for the new pieces (contract 5a)
		local want = { round_shrub = 40, tulip_planter = 50, small_pine = 80, topiary_ball = 90, bird_bath = 120, rose_arch = 200,
			picket_fence = 60, bike_rack = 120, picnic_table = 150, flower_cart = 250, little_fountain = 300, fire_bowl = 120,
			candy_lamp = 150, twinkle_bush = 180, lantern_stand = 200, string_lights = 250, snowman = 100, snow_sled = 90,
			gift_pile = 120, snow_fort = 200, festive_tree = 400, flowerbed = 40, hedge = 60, bench = 100, lamp_post = 150 }
		for _, r in rows do
			check("price " .. r.id .. " = " .. tostring(want[r.id]), r.price == want[r.id], r.price)
		end
	end)

	---------------------------------------------------------------- Rules
	local Rules: any, Fx: any = nil, nil
	pcall(function()
		local hac: any = game:GetService("ServerScriptService"):FindFirstChild("HAC")
		Rules = require(hac.Rules) :: any
		Fx = require(hac.Fixtures) :: any
	end)
	if type(Rules) ~= "table" then
		check("DecorSpec: ServerScriptService.HAC.Rules available", false)
		return { passed = passed, failed = failed, lines = lines }
	end
	Rules.init(Shared)
	local deepCopy = Rules.deepCopy
	local function deepEqual(a: any, b: any): boolean
		if type(a) ~= type(b) then
			return false
		end
		if type(a) ~= "table" then
			return a == b or (a ~= a and b ~= b)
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
	local uidN = 0
	local function lcg(seed: number): () -> number
		local s = seed
		return function(): number
			s = (1664525 * s + 1013904223) % 4294967296
			return s / 4294967296
		end
	end
	local function ctx(now: number, seed: number?): any
		return { now = now, rand = lcg(seed or 7), newUid = function()
			uidN += 1
			return "d" .. uidN
		end, extra = { visitTargets = {} } }
	end
	local T0 = 50000

	---------------------------------------------------------------- 3. stall view
	run("stall view", function()
		local p = Rules.newProfile(T0)
		local view = Rules.publicState(p, T0).decorShop
		check("view has 25 rows", #view == 25, #view)
		local ok = true
		for i, r in view do
			ok = ok and r.id == Tuning.DECOR_SHOP[i].id and r.group == Decor.byId[r.id].group and r.price == Tuning.DECOR_SHOP[i].price
				and r.name == Decor.byId[r.id].name and r.owned == 0
		end
		check("every row carries id, name, price, owned and Decor's group, in DECOR_SHOP order", ok)
	end)

	---------------------------------------------------------------- 4. buy, place, cap, save
	run("new ids: buy, place, cap, save", function()
		local p = Rules.newProfile(T0)
		local now = T0 + 10
		for _, id in { "tulip_planter", "festive_tree", "string_lights" } do
			local price = 0
			for _, r in Tuning.DECOR_SHOP do
				if r.id == id then
					price = r.price
				end
			end
			p.coins = price + 5
			local r = Rules.apply(p, "BuyDecor", { id = id, price = price }, ctx(now))
			check("buy " .. id .. ": ok, coins -" .. price .. ", one owned", r.ok and p.coins == 5 and p.decorOwned[id] == 1, r.err)
			local again = Rules.apply(p, "BuyDecor", { id = id, price = price }, ctx(now))
			check("buy " .. id .. " with 5 coins refused (not_enough_coins), nothing changed", not again.ok and again.err == "not_enough_coins"
				and p.coins == 5 and p.decorOwned[id] == 1, again.err)
			local wrong = Rules.apply(p, "BuyDecor", { id = id, price = price + 1 }, ctx(now))
			check("buy " .. id .. " at a stale price refused", not wrong.ok)
		end
		local placed = 0
		for i, id in { "tulip_planter", "festive_tree", "string_lights" } do
			local r = Rules.apply(p, "Place", { kind = "decor", id = id, x = i, z = 0 }, ctx(now))
			check("place " .. id, r.ok, r.err)
			if r.ok then
				placed += 1
			end
			local r2 = Rules.apply(p, "Place", { kind = "decor", id = id, x = i, z = 2 }, ctx(now))
			check("a second " .. id .. " without a second copy refused", not r2.ok, r2.err)
		end
		check("three new ids on the plot", #p.plot.decor == 3 and placed == 3)
		-- the cap of 40 with new ids only
		p.decorOwned = { snowman = 14, gift_pile = 14, candy_lamp = 14 }
		p.plot.decor = {}
		local ok, n = true, 0
		local ids = { "snowman", "gift_pile", "candy_lamp" }
		for x = 0, 7 do
			for z = 0, 4 do
				n += 1
				local r = Rules.apply(p, "Place", { kind = "decor", id = ids[(n - 1) % 3 + 1], x = x, z = z }, ctx(now))
				ok = ok and r.ok
			end
		end
		check("cap: 40 new pieces placed", ok and #p.plot.decor == 40, #p.plot.decor)
		local r41 = Rules.apply(p, "Place", { kind = "decor", id = "candy_lamp", x = 0, z = 6 }, ctx(now))
		check("cap: the 41st refused (decor_full)", not r41.ok and r41.err == "decor_full", r41.err)
		local st = Rules.apply(p, "Store", { x = 0, z = 0 }, ctx(now))
		check("store a new piece: back to the inventory", st.ok and #p.plot.decor == 39 and p.decorOwned.snowman == 14, st.err)
		-- save / load
		local saved = deepCopy(p)
		local back = deepCopy(saved)
		local okL, err = pcall(Rules.onLoad, back, now + 60, ctx(now + 60))
		check("load with new ids: no error", okL, err)
		check("load with new ids: owned and placed the same", deepEqual(back.decorOwned, saved.decorOwned) and deepEqual(back.plot.decor, saved.plot.decor))
		local inv = Rules.publicState(back, now + 61).inventory.decor
		local invOk = false
		for _, e in inv do
			if e.id == "snowman" and e.owned == 14 and e.placed == 13 and e.count == 1 then
				invOk = true
			end
		end
		check("inventory view counts a new id (owned 14, placed 13, 1 to place)", invOk)
	end)

	---------------------------------------------------------------- 5. unknown id in a saved profile
	run("unknown id", function()
		local p = Rules.newProfile(T0)
		p.decorOwned = { statue_of_tomorrow = 2, bench = 1 }
		p.plot.decor = { { id = "statue_of_tomorrow", x = 2, z = 2 }, { id = "bench", x = 3, z = 2 } }
		local saved = deepCopy(p)
		local okL, err = pcall(Rules.onLoad, p, T0 + 5, ctx(T0 + 5))
		check("unknown placed id: load without error", okL, err)
		check("unknown placed id: still owned (2)", type(p.decorOwned) == "table" and p.decorOwned.statue_of_tomorrow == 2, p.decorOwned and p.decorOwned.statue_of_tomorrow)
		local found = false
		for _, d in p.plot.decor do
			found = found or d.id == "statue_of_tomorrow"
		end
		check("unknown placed id: still placed", found)
		check("unknown placed id: the save is otherwise the same decor", deepEqual(saved.plot.decor, p.plot.decor))
		local okS, st = pcall(Rules.publicState, p, T0 + 6)
		check("unknown placed id: the state view builds", okS and type(st) == "table" and #st.decorShop == 25, st)
		local mv = Rules.apply(p, "Store", { x = 2, z = 2 }, ctx(T0 + 7))
		check("unknown placed id: can be stored (stays owned)", mv.ok and p.decorOwned.statue_of_tomorrow == 2, mv.err)
	end)

	---------------------------------------------------------------- 6. a checkpoint-13 profile loads unchanged
	run("checkpoint-13 profiles", function()
		if type(Fx) ~= "table" or type(Fx.saves) ~= "table" then
			check("Fixtures available", false)
			return
		end
		-- the checkpoint-13 catalogue: the five old ids, the four old shop rows (same tables Rules reads, swapped in place)
		local list0, byId0, order0, shop0 = table.clone(Decor.list), table.clone(Decor.byId), table.clone(Decor.order), Tuning.DECOR_SHOP
		local function useOld()
			table.clear(Decor.list)
			table.clear(Decor.byId)
			table.clear(Decor.order)
			for _, d in list0 do
				if d.legacy then
					table.insert(Decor.list, d)
					Decor.byId[d.id] = d
					table.insert(Decor.order, d.id)
				end
			end
			Tuning.DECOR_SHOP = { { id = "flowerbed", price = 40 }, { id = "hedge", price = 60 }, { id = "bench", price = 100 }, { id = "lamp_post", price = 150 } }
		end
		local function useNew()
			table.clear(Decor.list)
			table.clear(Decor.byId)
			table.clear(Decor.order)
			for _, d in list0 do
				table.insert(Decor.list, d)
			end
			for k, v in byId0 do
				Decor.byId[k] = v
			end
			for _, id in order0 do
				table.insert(Decor.order, id)
			end
			Tuning.DECOR_SHOP = shop0
		end
		local names = {}
		for k in Fx.saves do
			table.insert(names, k)
		end
		table.sort(names)
		local NOW = 100000
		local window = Shared.Shop and Shared.Shop.windowIndex and Shared.Shop.windowIndex(NOW, Tuning) or 0
		local same, total = 0, 0
		local okAll, err = pcall(function()
			for _, name in names do
				local saved = Fx.saves[name](NOW - 200, window)
				local hasNew = false
				for id in (type(saved.decorOwned) == "table" and saved.decorOwned or {}) do
					hasNew = hasNew or not (byId0[id] and byId0[id].legacy)
				end
				for _, d in (saved.plot and saved.plot.decor or {}) do
					hasNew = hasNew or not (type(d) == "table" and byId0[d.id] and byId0[d.id].legacy)
				end
				if hasNew then
					continue
				end
				total += 1
				useOld()
				local a = deepCopy(saved)
				uidN = 0
				Rules.onLoad(a, NOW, ctx(NOW, 11))
				useNew()
				local b = deepCopy(saved)
				uidN = 0
				Rules.onLoad(b, NOW, ctx(NOW, 11))
				if deepEqual(a, b) then
					same += 1
				else
					check("checkpoint-13 save " .. name .. " loads the same under both catalogues", false)
				end
			end
		end)
		useNew()
		check("checkpoint-13 compare ran", okAll, err)
		check(`checkpoint-13 saves load to the same profile under the new catalogue ({same} / {total})`, total > 0 and same == total)
		check("catalogue restored", #Decor.list == 26 and #Tuning.DECOR_SHOP == 25)
	end)


	---------------------------------------------------------------- 7. M15 footprint data
	-- python tools/decor_sizes.py --luau --factor 0.5  (eighths of a cell: w, d)
	local PINNED_FACTOR = 0.5
	local PINNED: { [string]: { number } } = {
		flowerbed = { 4, 4 }, lamp_post = { 1, 1 }, bench = { 3, 2 }, hedge = { 4, 2 }, tulip_planter = { 4, 1 },
		round_shrub = { 3, 3 }, small_pine = { 3, 4 }, bird_bath = { 2, 2 }, topiary_ball = { 2, 2 }, rose_arch = { 4, 2 },
		picnic_table = { 3, 3 }, picket_fence = { 4, 1 }, little_fountain = { 4, 4 }, bike_rack = { 4, 1 }, flower_cart = { 4, 2 },
		candy_lamp = { 2, 1 }, fire_bowl = { 2, 2 }, string_lights = { 4, 1 }, lantern_stand = { 3, 1 }, twinkle_bush = { 3, 3 },
		snowman = { 3, 2 }, festive_tree = { 3, 3 }, gift_pile = { 3, 2 }, snow_sled = { 3, 1 }, snow_fort = { 4, 3 },
	}
	local CELL = Shared.Config and Shared.Config.CELL_STUDS or 8
	run("m15 footprint data", function()
		local active = Decor.modeScale()
		table.insert(lines, `INFO m15 decoration draw factor in this tree: {active} (sizes computed at {Decor.sizedAt})`)
		check("m15 the rows were sized at the active factor", Decor.sizedAt == active, Decor.sizedAt)
		local n = 0
		for _, d in Decor.list do
			if d.id == "path" then
				check("m15 path: no art, literal size 0.95 x 0.95, draw factor 1", d.art == nil and type(d.size) == "table" and d.size[1] == 0.95 and d.size[2] == 0.95
					and Decor.scaleOf("path") == 1)
				continue
			end
			n += 1
			local art = d.art
			check("m15 " .. d.id .. " has art = { X, Z } in studs", type(art) == "table" and type(art[1]) == "number" and type(art[2]) == "number"
				and art[1] > 0 and art[1] <= 8 and art[2] > 0 and art[2] <= 8, art and `{art[1]}, {art[2]}`)
			local w, dd = Decor.sizeFor(d.id)
			local fw, fd = Footprint.size(d.id, "decor")
			check("m15 " .. d.id .. " size at load = the rule at the active factor = Footprint.size", type(d.size) == "table" and d.size[1] == w and d.size[2] == dd
				and fw == w and fd == dd, `{fw} x {fd}`)
			local pw, pd = Decor.sizeFor(d.id, PINNED_FACTOR)
			local pin = PINNED[d.id]
			check(`m15 {d.id} at factor {PINNED_FACTOR}: {pin and pin[1]} x {pin and pin[2]} studs`, pin ~= nil and pw ~= nil and pw * 8 == pin[1] and pd * 8 == pin[2], `{pw and pw * 8} x {pd and pd * 8}`)
		end
		check("m15 25 rows carry art (every id but the path)", n == 25, n)
		local nw, nd = Decor.sizeFor("statue_of_tomorrow")
		check("m15 an unknown id has no size here (Footprint falls back to 0.95)", nw == nil and nd == nil)
		if active == PINNED_FACTOR then
			local okAll = true
			for id, pin in PINNED do
				local w, dd = Footprint.size(id, "decor")
				okAll = okAll and w * 8 == pin[1] and dd * 8 == pin[2]
			end
			check("m15 the live footprints are the pinned factor-0.5 table", okAll)
		else
			-- SKIP (shown by HAC_RunSpec): the factor changed on purpose; regenerate PINNED (tools/decor_sizes.py --luau)
			table.insert(lines, `SKIP m15 the active decoration factor is {active}, not {PINNED_FACTOR}: the live footprints are not the pinned table. Regenerate PINNED with python tools/decor_sizes.py --luau --factor {active}`)
		end

		-- the rule for every factor the owner may pick, and for 1.0
		local factors = { 0.45, 0.5, 0.55, 0.6, 0.65, 1 }
		for fi, f in factors do
			local shape, covers, grows, bad = true, true, true, ""
			for _, d in Decor.list do
				if d.art then
					local w, dd = Decor.sizeFor(d.id, f)
					for k, v in { w :: number, dd :: number } do
						local whole = v * 8 == math.floor(v * 8)
						if not (v >= 1 / 8 and v <= 0.95 and (whole or v == 0.95)) then
							shape, bad = false, `{d.id} {w} x {dd}`
						end
						-- covers the scaled art (in studs), unless the art is wider than the cap allows
						local need = d.art[k] * f * (d.scale or 1)
						if v < 0.95 and v * CELL < need - 1e-6 then
							covers, bad = false, `{d.id} side {k}: {v * CELL} studs < art {need}`
						end
						-- and is not a whole eighth too big
						if v * CELL - need >= CELL / 8 + 1e-6 and v > 1 / 8 then
							covers, bad = false, `{d.id} side {k}: {v * CELL} studs is more than a stud above {need}`
						end
						if fi > 1 then
							local pw, pd = Decor.sizeFor(d.id, factors[fi - 1])
							local before = if k == 1 then pw else pd
							grows = grows and v >= (before :: number)
						end
					end
				end
			end
			check(`m15 factor {f}: every side a whole eighth of a cell, 1/8 .. 0.95`, shape, bad)
			check(`m15 factor {f}: the footprint covers the scaled art and is less than one stud larger (0.95 cap aside)`, covers, bad)
			check(`m15 factor {f}: no side is smaller than at the factor before`, grows)
		end
		check("m15 Decor.side: the rounding rule (3.02 studs -> 4, 3.0 -> 3, 0.3 -> 1, 9 -> 0.95 cell)", Decor.side(6.04, 0.5, 8) == 0.5 and Decor.side(6, 0.5, 8) == 0.375
			and Decor.side(0.6, 0.5, 8) == 0.125 and Decor.side(9, 1, 8) == 0.95)

		-- resize switches every row and restores
		local before = {}
		for _, d in Decor.list do
			before[d.id] = d.size and { d.size[1], d.size[2] }
		end
		local okSwitch = pcall(function()
			Decor.resize(1)
			local hw = Footprint.size("hedge", "decor")
			local bw, bd = Footprint.size("bench", "decor")
			check("m15 Decor.resize(1): hedge 0.95 long (7.9 studs capped), bench 5 x 3 studs, path unchanged", hw == 0.95 and bw * 8 == 5 and bd * 8 == 3
				and Decor.byId.path.size[1] == 0.95 and Decor.sizedAt == 1, `{hw} {bw} {bd}`)
		end)
		Decor.resize()
		local restored = okSwitch and Decor.sizedAt == active
		for _, d in Decor.list do
			restored = restored and (d.size == nil) == (before[d.id] == nil) and (d.size == nil or (d.size[1] == before[d.id][1] and d.size[2] == before[d.id][2]))
		end
		check("m15 Decor.resize() restores the active sizes", restored)
	end)

	-- the imported templates (when this runs inside the place): `art` is what the Collider measures about the pivot, and
	-- the footprint covers the drawn (scaled) Collider at every 15-degree turn, with the art's X along the rectangle's w
	run("m15 templates", function()
		local folder: any = nil
		pcall(function()
			folder = game:GetService("ReplicatedStorage").HAC.Assets.Decor
		end)
		if not folder then
			table.insert(lines, "NOTE m15 templates: ReplicatedStorage.HAC.Assets.Decor not found, template checks skipped")
			return
		end
		local measured, covered, turns = 0, 0, 0
		for _, d in Decor.list do
			if d.art == nil then
				continue
			end
			local m = folder:FindFirstChild(d.id)
			local col = m and m:FindFirstChild("Collider")
			if not (m and col and col:IsA("BasePart")) then
				check("m15 template " .. d.id .. " has a Collider", false)
				continue
			end
			local rel = m:GetPivot():ToObjectSpace(col.CFrame)
			local hx, hz = col.Size.X / 2, col.Size.Z / 2
			local x0, x1, z0, z1 = rel.Position.X - hx, rel.Position.X + hx, rel.Position.Z - hz, rel.Position.Z + hz
			local ax, az = 2 * math.max(math.abs(x0), math.abs(x1)), 2 * math.max(math.abs(z0), math.abs(z1))
			measured += 1
			check(`m15 template {d.id}: art = 2 x the Collider's reach from the pivot ({d.art[1]}, {d.art[2]})`, math.abs(ax - d.art[1]) < 0.01 and math.abs(az - d.art[2]) < 0.01,
				string.format("measured %.3f, %.3f", ax, az))
			-- coverage: the Collider's corners, scaled as drawn, turned by the same CFrame the render uses, inside the
			-- polygon Footprint.corners gives (cross-product test, both ways round the pivot: PlotService.facePorch
			-- turns the art half a turn)
			local w, dd = Footprint.size(d.id, "decor")
			local f = Decor.scaleOf(d.id)
			local okId, worst = true, ""
			if w < 0.95 and dd < 0.95 then
				for step = 0, 23 do
					local rot = step * 15
					local poly = Footprint.corners(0, 0, rot, w + 1e-6, dd + 1e-6)
					local turn = CFrame.Angles(0, math.rad(rot), 0)
					for _, flip in { 1, -1 } do
						for _, c in { { x0, z0 }, { x1, z0 }, { x1, z1 }, { x0, z1 } } do
							local v = turn * Vector3.new(c[1] * flip * f / CELL, 0, c[2] * flip * f / CELL)
							local sign = 0
							for i = 1, 4 do
								local a, b = poly[i], poly[i % 4 + 1]
								local cross = (b.x - a.x) * (v.Z - a.z) - (b.z - a.z) * (v.X - a.x)
								if math.abs(cross) > 1e-9 then
									if sign == 0 then
										sign = if cross > 0 then 1 else -1
									elseif (cross > 0) ~= (sign > 0) and okId then
										okId, worst = false, `rot {rot}: corner ({v.X}, {v.Z}) outside`
									end
								end
							end
							turns += 1
						end
					end
				end
				covered += 1
				check(`m15 template {d.id}: its {w * 8} x {dd * 8} stud footprint covers the drawn Collider at every 15-degree turn`, okId, worst)
			end
		end
		check("m15 templates: all 25 measured", measured == 25, measured)
		table.insert(lines, `INFO m15 templates: {measured} measured, {covered} coverage checks, {turns} corner tests`)
	end)

	---------------------------------------------------------------- 8. saved layouts under the new sizes
	-- "old sizes" = no row has a size, so Footprint.size gives its 0.95 x 0.95 default for every decoration
	local function withOldSizes(f: () -> ())
		local keep = {}
		for _, d in Decor.list do
			keep[d] = d.size
			d.size = nil
		end
		local ok, err = pcall(f)
		for _, d in Decor.list do
			d.size = keep[d]
		end
		if not ok then
			error(err, 0)
		end
	end
	local function poseKey(it: any): string
		return `{it.id}|{it.x}|{it.z}|{it.r}|{it.cx}|{it.cz}|{it.rot}`
	end
	run("m15 saved layouts", function()
		if type(Fx) ~= "table" or type(Fx.saves) ~= "table" then
			check("Fixtures available", false)
			return
		end
		local names = {}
		for k in Fx.saves do
			table.insert(names, k)
		end
		table.sort(names)
		local NOW = 100000
		local window = Shared.Shop and Shared.Shop.windowIndex and Shared.Shop.windowIndex(NOW, Tuning) or 0
		local saves, identical, itemsSeen, keptOld, keptNew, lost, moved, extra = 0, 0, 0, 0, 0, 0, 0, 0
		local detail = ""
		for _, name in names do
			local saved = Fx.saves[name](NOW - 200, window)
			if type(saved) ~= "table" or type(saved.plot) ~= "table" then
				continue
			end
			saves += 1
			-- tag every placed thing so it can be followed through the load (an extra field the rules never read)
			local tags = {}
			for _, pair in { { saved.plot.items, "i" }, { saved.plot.decor, "d" } } do
				for k, it in (if type(pair[1]) == "table" then pair[1] else {}) do
					if type(it) == "table" then
						it.__tag = pair[2] .. k
						tags[it.__tag] = poseKey(it)
						itemsSeen += 1
					end
				end
			end
			local a, b = deepCopy(saved), deepCopy(saved)
			withOldSizes(function()
				uidN = 0
				Rules.onLoad(a, NOW, ctx(NOW, 11))
			end)
			uidN = 0
			Rules.onLoad(b, NOW, ctx(NOW, 11))
			local function index(prof: any): { [string]: string }
				local out = {}
				for _, list in { prof.plot.items, prof.plot.decor } do
					for _, it in list do
						if type(it) == "table" and it.__tag then
							out[it.__tag] = poseKey(it)
						end
					end
				end
				return out
			end
			local ia, ib = index(a), index(b)
			for tag, was in tags do
				if ia[tag] ~= nil then
					keptOld += 1
					if ib[tag] == nil then
						lost += 1
						detail = detail .. ` {name}:{tag} lost`
					elseif ib[tag] ~= ia[tag] then
						moved += 1
						detail = detail .. ` {name}:{tag} {ia[tag]} -> {ib[tag]}`
					end
				end
				if ib[tag] ~= nil then
					keptNew += 1
					if ia[tag] == nil then
						extra += 1
					end
				end
				local _ = was
			end
			if deepEqual(a, b) then
				identical += 1
			else
				detail = detail .. ` [{name} differs]`
			end
		end
		check(`m15 fixtures: {saves} saves, {itemsSeen} placed things followed through Rules.onLoad`, saves >= 30 and itemsSeen >= 100, `{saves} / {itemsSeen}`)
		check(`m15 fixtures: nothing the old 0.95 sizes kept is stored or returned under the new sizes ({keptOld} kept before, {lost} lost)`, lost == 0 and keptOld > 0, detail)
		check(`m15 fixtures: nothing the old sizes kept changes its pose under the new sizes ({moved} moved)`, moved == 0, detail)
		check(`m15 fixtures: the new sizes keep at least as much ({keptNew} kept now, {extra} more than before)`, keptNew >= keptOld)
		check(`m15 fixtures: every save loads to exactly the same profile under both sizes ({identical} / {saves})`, identical == saves, detail)

		-- dense plots that are legal under the OLD sizes (built here with 0.95 squares for everything): free poses, every
		-- turn, every decoration id, roads, at every land level. Under the new sizes they must load untouched.
		local Land, Roads = Shared.Land, Shared.Roads
		local rnd = lcg(20261121)
		local function ri(lo: number, hi: number): number
			return lo + math.floor(rnd() * (hi - lo + 1))
		end
		local plots, untouched, things, why = 0, 0, 0, ""
		local allIds = Buildings.order
		for level = 1, Land.count(Tuning) do
			for round = 1, 2 do
				local b = Land.bounds(level, Tuning)
				local max = Land.maxBounds(Tuning)
				local p = Fx.econBase(NOW - 200)
				p.land = { level = level }
				p.decorOwned = {}
				local set = {}
				for x = b.x0, b.x1 do
					if rnd() < 0.7 then
						set[Roads.index(x, b.z1 - 2 * round) :: number] = true
					end
				end
				for z = b.z0, b.z1 do
					if rnd() < 0.4 then
						set[Roads.index(b.x0 + 3 * round, z) :: number] = true
					end
				end
				p.plot.roads = Roads.encode(set)
				local tries = (b.x1 - b.x0 + 1) * (b.z1 - b.z0 + 1) * 2
				withOldSizes(function()
					for i = 1, tries do
						local cx, cz, rot = ri(b.x0 * 16, (b.x1 + 1) * 16) / 16, ri(b.z0 * 16, (b.z1 + 1) * 16) / 16, ri(0, 23) * 15
						local decor = i % 3 == 0 and #p.plot.decor < Decor.CAP
						local id = if decor then Decor.order[ri(1, #Decor.order)] else allIds[ri(1, #allIds)]
						if i % 4 == 0 then
							cx, cz, rot = math.floor(cx) + 0.5, math.floor(cz) + 0.5, ri(0, 3) * 90
						end
						if Footprint.check(p.plot, { cx = cx, cz = cz, rot = rot, w = 0.95, d = 0.95 }, b, nil, max) then
							local it = Footprint.write({ id = id }, cx, cz, rot)
							if decor then
								table.insert(p.plot.decor, it)
								p.decorOwned[id] = (p.decorOwned[id] or 0) + 1
							else
								table.insert(p.plot.items, it)
								p.owned[id] = true
							end
						end
					end
				end)
				plots += 1
				things += #p.plot.items + #p.plot.decor
				local saved = deepCopy(p)
				uidN = 0
				local okL, err = pcall(Rules.onLoad, p, NOW, ctx(NOW, 11))
				if okL and deepEqual(saved.plot.items, p.plot.items) and deepEqual(saved.plot.decor, p.plot.decor) and saved.plot.roads == p.plot.roads
					and deepEqual(saved.storage, p.storage) and deepEqual(saved.decorOwned, p.decorOwned) then
					untouched += 1
				elseif why == "" then
					why = `level {level} round {round}: {tostring(err)} items {#saved.plot.items} -> {#p.plot.items}, decor {#saved.plot.decor} -> {#p.plot.decor}`
				end
			end
		end
		check(`m15 old-rule plots: {plots} dense plots ({things} placed things, free poses, roads, every land level) load with nothing moved, stored or returned`,
			untouched == plots and plots == Land.count(Tuning) * 2 and things > 300, why)
	end)

	---------------------------------------------------------------- 9. the cap comes from Decor.CAP
	run("m15 cap", function()
		check("m15 Decor.CAP is 40", Decor.CAP == 40, Decor.CAP)
		check("m15 PlaceCheck reads the same cap", Shared.PlaceCheck ~= nil and Shared.PlaceCheck.DECOR_CAP == Decor.CAP)
		local p = Rules.newProfile(T0)
		p.decorOwned = { lamp_post = 10 }
		local keep = Decor.CAP
		local errs = {}
		local okRun, err = pcall(function()
			Decor.CAP = 3
			for x = 0, 3 do
				local r = Rules.apply(p, "Place", { kind = "decor", id = "lamp_post", cx = x + 0.0625, cz = 0.0625, rot = 0 }, ctx(T0 + 10))
				table.insert(errs, if r.ok then "ok" else tostring(r.err))
			end
		end)
		Decor.CAP = keep
		check("m15 the server's limit is Decor.CAP (set to 3: the 4th decoration is refused decor_full)", okRun and table.concat(errs, ",") == "ok,ok,ok,decor_full", tostring(err) .. " " .. table.concat(errs, ","))
		local r = Rules.apply(p, "Place", { kind = "decor", id = "lamp_post", cx = 3.0625, cz = 0.0625, rot = 0 }, ctx(T0 + 11))
		check("m15 with the cap back at 40 the same request is accepted", r.ok and #p.plot.decor == 4, r.err)
	end)

	return { passed = passed, failed = failed, lines = lines }
end
