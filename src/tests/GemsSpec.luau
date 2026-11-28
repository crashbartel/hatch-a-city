--!nonstrict
-- M14 P3 S1: earned gems on the server (contract docs/M14_PART3_CONTRACT.md 4.1, 5, 5b). Usage: require(GemsSpec)(Shared)
-- -> { passed, failed, lines }; HAC_RunSpec({ "GemsSpec" }) or studio/RunTests.luau (any *Spec in HAC_Tests).
--   1. the approved numbers (Tuning): WISH_GEMS, REBIRTH_GEMS, the Void / Christmas gem prices; every shop row has
--      exactly one price (coins or gems); the odds per rarity of both gem eggs, recomputed from the roll weights.
--   2. saved fields: newProfile, migrate on checkpoint-12-shaped saves (Fixtures charter_0 .. charter_3, charter_old4),
--      migrate twice, every bad input of every new field, the Rebirth-gems marker (missing / above / garbage).
--   3. Rebirth gems through the Charter action: preview == result, paid once, replayed nonce, migrate afterwards.
--   4. goals: +WISH_GEMS and goalsClaimed + 1 on a claim, the goal view's reward.gems, replayed nonce, fresh nonce.
--   5. gem shop rows: exact, short (not_enough_gems need / have), stock limit, before Rebirth 1, event off, stale /
--      coin-denominated price, coin rows untouched by gems and gem rows untouched by coins, replay, gems never negative.
--   6. the state push fields (gems, gemsEarned, goalsClaimed, gemSources, charter.rewardGems, offers' currency), the
--      leaderboard numbers (Leaderboard.stats), devGrant gems / setGems, reply codes.
-- Seam for the nonce: Game runs Rules.nonceReplay -> Rules.nonceStale -> Rules.apply -> Rules.nonceRemember inside the
-- player's lock (RulesSpec section 41); `serve` below is that sequence.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Tuning, Shop, Eggs, Buildings, Config = Shared.Tuning, Shared.Shop, Shared.Eggs, Shared.Buildings, Shared.Config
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
	local SSS = game:GetService("ServerScriptService")
	local function mod(name: string): (boolean, any)
		return pcall(function()
			return require(SSS:WaitForChild("HAC", 2):WaitForChild(name, 2) :: any)
		end)
	end
	local okR, Rules = mod("Rules")
	local okF, Fixtures = mod("Fixtures")
	local okL, Leaderboard = mod("Leaderboard")
	if not (okR and type(Rules) == "table" and okF and type(Fixtures) == "table" and Tuning and Shop and Eggs and Buildings) then
		check("Rules, Fixtures and the shared modules load", false, if okR then Fixtures else Rules)
		return { passed = passed, failed = failed, lines = lines }
	end
	Rules.init(Shared)
	local NOW = 100000
	local uidN = 0
	local function ctx(now: number?): any
		return { now = now or NOW, rand = function()
			return 0.5
		end, newUid = function()
			uidN += 1
			return "gs" .. uidN
		end, extra = { visitTargets = {}, selfUserId = 1 } }
	end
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
	local mem = Rules.newNonceMemory(64)
	local function serve(p: any, action: string, payload: any, now: number?): any
		local r = Rules.nonceReplay(mem, "player", action, payload)
		if r == nil then
			r = Rules.nonceStale(mem, "player", action, payload)
		end
		if r ~= nil then
			return r
		end
		local res = Rules.apply(p, action, payload, ctx(now))
		Rules.nonceRemember(mem, "player", action, payload, res)
		return res
	end
	local RG = Tuning.REBIRTH_GEMS
	local WG = Tuning.WISH_GEMS

	-- 1. approved numbers -------------------------------------------------------------------------------------------
	check("Tuning.WISH_GEMS = 5", WG == 5, WG)
	check("Tuning.REBIRTH_GEMS = { 60, 150, 400 } (no fourth)", type(RG) == "table" and #RG == 3 and RG[1] == 60 and RG[2] == 150
		and RG[3] == 400 and RG[4] == nil)
	local V, X = Tuning.SHOP.Void, Tuning.SHOP.Christmas
	check("Void row: gems = 60, no base / step / stepsMax; egg void, premium, Rebirth 1, qty 1-2", V.gems == 60 and V.base == nil
		and V.step == nil and V.stepsMax == nil and V.egg == "void" and V.vendor == "premium" and V.rebirths == 1
		and V.qty[1] == 1 and V.qty[2] == 2)
	check("Christmas row: gems = 15, no base / step / stepsMax; egg christmas, santa, event christmas, qty 1-2", X.gems == 15
		and X.base == nil and X.step == nil and X.stepsMax == nil and X.egg == "christmas" and X.vendor == "santa"
		and X.event == "christmas" and (X.rebirths or 0) == 0 and X.qty[1] == 1 and X.qty[2] == 2)
	do
		local bad = {}
		local nGems, nCoins = 0, 0
		for k, d in Tuning.SHOP do
			local hasCoins = d.base ~= nil or d.step ~= nil or d.stepsMax ~= nil
			local hasGems = d.gems ~= nil
			if hasCoins == hasGems or not Shop.pricedOnce(d) then
				table.insert(bad, k)
			end
			nGems += if hasGems then 1 else 0
			nCoins += if hasCoins then 1 else 0
		end
		check(`every Tuning.SHOP row has a coin price OR a gem price, never both or neither ({nCoins} coin rows, {nGems} gem rows)`,
			#bad == 0 and nGems == 2 and nCoins == #Tuning.SHOP_LADDER, table.concat(bad, ","))
		local cur = {}
		for _, k in Shop.families(Tuning) do
			table.insert(cur, k .. "=" .. Shop.currency(k, Tuning))
		end
		check("Shop.currency: the eight ladder rows coins, Christmas and Void gems; gem rows sort last", table.concat(cur, ",")
			== "Suburban=coins,Contemporary=coins,Cyberpunk=coins,Victorian=coins,ArtDeco=coins,Medieval=coins,Japanese=coins,Industrial=coins,Christmas=gems,Void=gems",
			table.concat(cur, ","))
		check("the anchor (cheapest, always-stocked row) is still Suburban", Shop.families(Tuning)[1] == "Suburban")
		check("Shop.price: Void 60 and Christmas 15 at every lifetime count (flat)", Shop.price("Void", 0, Tuning) == 60
			and Shop.price("Void", 7, Tuning) == 60 and Shop.price("Void", 1e6, Tuning) == 60 and Shop.price("Christmas", 0, Tuning) == 15
			and Shop.price("Christmas", 25, Tuning) == 15)
		-- a row with both prices (or a bad gem price) is not a valid row: never sold in an ambiguous currency
		local T2 = table.clone(Tuning)
		T2.SHOP = table.clone(Tuning.SHOP)
		T2.SHOP.BothRow = { egg = "void", base = 100, gems = 5, chance = 1, qty = { 1, 1 }, vendor = "premium" }
		T2.SHOP.HalfGem = { egg = "void", gems = 2.5, chance = 1, qty = { 1, 1 }, vendor = "premium" }
		T2.SHOP.ZeroGem = { egg = "void", gems = 0, chance = 1, qty = { 1, 1 }, vendor = "premium" }
		check("a row with both prices, a fractional or a zero gem price is not a valid row", Shop.resolveKey("BothRow", T2) == nil
			and Shop.resolveKey("HalfGem", T2) == nil and Shop.resolveKey("ZeroGem", T2) == nil and Shop.resolveKey("Void", T2) == "Void")
	end
	-- odds per rarity, recomputed here from the roll weights and compared with the shared helper (Eggs.displayOdds)
	for _, case in { { "void", { Legendary = 66, Mythic = 24, Celestial = 10 } }, { "christmas", { Common = 68, Rare = 25.2, Legendary = 6.8 } } } do
		local egg, want = case[1], case[2]
		local t = Eggs.types[egg]
		local total, by = 0, {}
		for _, w in t.weights do
			total += w.weight
		end
		for _, w in t.weights do
			local r = Buildings.byId[w.id].rarity
			by[r] = (by[r] or 0) + w.weight * 100 / total
		end
		local okW, okD = true, true
		local got = {}
		for r, pct in want do
			okW = okW and by[r] ~= nil and math.abs(by[r] - pct) < 1e-9
		end
		for r in by do
			okW = okW and want[r] ~= nil
		end
		local disp = Eggs.displayOdds(egg).byRarity
		for _, row in disp do
			table.insert(got, row.rarity .. " " .. row.text)
			okD = okD and want[row.rarity] ~= nil and math.abs(row.percent - want[row.rarity]) < 1e-9
		end
		okD = okD and #disp == (function()
			local n = 0
			for _ in want do
				n += 1
			end
			return n
		end)()
		check(`{egg} odds per rarity from the weights (total {total})`, okW)
		check(`{egg} Eggs.displayOdds byRarity = the weights: {table.concat(got, ", ")}`, okD, table.concat(got, ", "))
	end

	-- 2. saved fields -----------------------------------------------------------------------------------------------
	do
		local p = Rules.newProfile(NOW)
		check("newProfile: gems 0, gemsEarned 0, goalsClaimed 0, migrations.gemsRebirths 0, rebirths 0", p.gems == 0 and p.gemsEarned == 0
			and p.goalsClaimed == 0 and p.migrations.gemsRebirths == 0 and p.rebirths == 0)
		local q = deepCopy(p)
		Rules.migrate(q, NOW, ctx())
		check("newProfile: migrate changes nothing", deepEqual(p, q))
	end
	local WANT = { charter_0 = 0, charter_1 = 60, charter_2 = 210, charter_3 = 610, charter_old4 = 610 }
	local RB = { charter_0 = 0, charter_1 = 1, charter_2 = 2, charter_3 = 3, charter_old4 = 4 }
	local loaded = {}
	for _, name in { "charter_0", "charter_1", "charter_2", "charter_3", "charter_old4" } do
		local build = Fixtures.saves[name]
		if not build then
			check(`fixture {name} exists`, false)
			continue
		end
		local saved = build(NOW - 200, 0)
		check(`fixture {name} is checkpoint-12 shaped (no gems, gemsEarned, goalsClaimed or marker)`, saved.gems == nil
			and saved.gemsEarned == nil and saved.goalsClaimed == nil and (saved.migrations == nil or saved.migrations.gemsRebirths == nil))
		local p = deepCopy(saved)
		Rules.migrate(p, NOW, ctx())
		check(`migrate {name}: rebirths {RB[name]} -> gems {WANT[name]}, gemsEarned {WANT[name]}, goalsClaimed 0, marker {RB[name]}`,
			p.gems == WANT[name] and p.gemsEarned == WANT[name] and p.goalsClaimed == 0 and p.migrations.gemsRebirths == RB[name]
			and p.rebirths == RB[name], `{p.gems} {p.gemsEarned} {p.goalsClaimed} {p.migrations.gemsRebirths}`)
		check(`migrate {name}: coins, lifetimeCoins, rebirths, stamps, shelf / nest egg count and items as saved`, p.coins == saved.coins
			and p.lifetimeCoins == saved.lifetimeCoins and #p.shelf == #saved.shelf and deepEqual(p.stamps.Green, saved.stamps.Green)
			and #p.plot.items == #saved.plot.items and p.shop.window == saved.shop.window)
		local again = deepCopy(p)
		Rules.migrate(again, NOW + 5000, ctx())
		check(`migrate {name} twice: the second run changes nothing (no second payment)`, deepEqual(again, p))
		-- the full load path (onLoad) pays the same
		local q = deepCopy(saved)
		Rules.onLoad(q, NOW, ctx())
		check(`onLoad {name}: gems {WANT[name]}`, q.gems == WANT[name] and q.migrations.gemsRebirths == RB[name])
		loaded[name] = p
	end
	-- marker above rebirths: left alone, pays nothing
	do
		local p = deepCopy(loaded.charter_1)
		p.migrations.gemsRebirths = 3
		local before = deepCopy(p)
		Rules.migrate(p, NOW, ctx())
		check("marker 3 above rebirths 1: migrate pays nothing and leaves the marker at 3", deepEqual(p, before) and p.migrations.gemsRebirths == 3)
		check("marker 3 above rebirths 1: the next Rebirth preview pays 0", Rules.charterPlan(p).rewardGems == 0)
		-- a profile that went back to checkpoint-12 code and did a Rebirth there: marker 1, rebirths 2 -> pays Rebirth 2 once
		local b = deepCopy(loaded.charter_1)
		b.rebirths = 2
		Rules.migrate(b, NOW, ctx())
		check("marker 1, rebirths 2 (a Rebirth done on older code): migrate pays 150 once, marker 2", b.gems == 210 and b.gemsEarned == 210
			and b.migrations.gemsRebirths == 2)
		local b2 = deepCopy(b)
		Rules.migrate(b2, NOW, ctx())
		check("... and a second migrate pays nothing", deepEqual(b, b2))
	end
	-- every bad input of every new field (rebirths 2 so the marker cases show what they pay)
	do
		local function run(fields: any, migrations: any?): any
			local p = deepCopy(loaded.charter_2)
			p.gems, p.gemsEarned, p.goalsClaimed = nil, nil, nil
			p.migrations = migrations
			for k, v in fields do
				p[k] = v
			end
			Rules.migrate(p, NOW, ctx())
			return p
		end
		local NAN = 0 / 0
		local cases = {
			-- gems (marker 2 = rebirths: nothing paid on top)
			{ "gems missing -> 0", { }, { gemsRebirths = 2 }, 0, 0, 0, 2 },
			{ "gems \"5\" -> 0", { gems = "5" }, { gemsRebirths = 2 }, 0, 0, 0, 2 },
			{ "gems -3 -> 0", { gems = -3 }, { gemsRebirths = 2 }, 0, 0, 0, 2 },
			{ "gems 2.7 -> 2 (down)", { gems = 2.7 }, { gemsRebirths = 2 }, 2, 2, 0, 2 },
			{ "gems NaN -> 0", { gems = NAN }, { gemsRebirths = 2 }, 0, 0, 0, 2 },
			{ "gems inf -> 0", { gems = math.huge }, { gemsRebirths = 2 }, 0, 0, 0, 2 },
			{ "gems true -> 0", { gems = true }, { gemsRebirths = 2 }, 0, 0, 0, 2 },
			-- gemsEarned
			{ "gemsEarned missing -> gems (40)", { gems = 40 }, { gemsRebirths = 2 }, 40, 40, 0, 2 },
			{ "gemsEarned -1 -> gems (40)", { gems = 40, gemsEarned = -1 }, { gemsRebirths = 2 }, 40, 40, 0, 2 },
			{ "gemsEarned NaN -> gems (40)", { gems = 40, gemsEarned = NAN }, { gemsRebirths = 2 }, 40, 40, 0, 2 },
			{ "gemsEarned 99.9 -> 99 (down; kept above gems)", { gems = 40, gemsEarned = 99.9 }, { gemsRebirths = 2 }, 40, 99, 0, 2 },
			{ "gemsEarned 10 below gems 40 -> kept 10 (never guessed up)", { gems = 40, gemsEarned = 10 }, { gemsRebirths = 2 }, 40, 10, 0, 2 },
			-- goalsClaimed
			{ "goalsClaimed -2 -> 0", { goalsClaimed = -2 }, { gemsRebirths = 2 }, 0, 0, 0, 2 },
			{ "goalsClaimed 3.5 -> 3", { goalsClaimed = 3.5 }, { gemsRebirths = 2 }, 0, 0, 3, 2 },
			{ "goalsClaimed \"x\" -> 0", { goalsClaimed = "x" }, { gemsRebirths = 2 }, 0, 0, 0, 2 },
			{ "goalsClaimed NaN -> 0", { goalsClaimed = NAN }, { gemsRebirths = 2 }, 0, 0, 0, 2 },
			-- the marker (rebirths 2)
			{ "marker missing (no migrations) -> pays 60 + 150, marker 2", {}, nil, 210, 210, 0, 2 },
			{ "marker missing (migrations without it) -> pays 210, marker 2", {}, { freebuildEggs = true }, 210, 210, 0, 2 },
			{ "marker 0 -> pays 210, marker 2", {}, { gemsRebirths = 0 }, 210, 210, 0, 2 },
			{ "marker 1 -> pays 150, marker 2", {}, { gemsRebirths = 1 }, 150, 150, 0, 2 },
			{ "marker 0.5 -> read as 1 (up): pays 150, marker 2", {}, { gemsRebirths = 0.5 }, 150, 150, 0, 2 },
			{ "marker true -> paid up to rebirths: pays 0, marker 2", {}, { gemsRebirths = true }, 0, 0, 0, 2 },
			{ "marker -1 -> pays 0, marker 2", {}, { gemsRebirths = -1 }, 0, 0, 0, 2 },
			{ "marker NaN -> pays 0, marker 2", {}, { gemsRebirths = NAN }, 0, 0, 0, 2 },
			{ "marker inf -> pays 0, marker 2", {}, { gemsRebirths = math.huge }, 0, 0, 0, 2 },
			{ "marker \"2\" -> pays 0, marker 2", {}, { gemsRebirths = "2" }, 0, 0, 0, 2 },
			{ "marker 7 (above) -> pays 0, marker stays 7", {}, { gemsRebirths = 7 }, 0, 0, 0, 7 },
			{ "migrations not a table -> replaced, pays 210", {}, "garbage", 210, 210, 0, 2 },
			-- M14 P3 S2 (F2 review F1): gem fields without the marker = a damaged save of this part: Rebirths count as paid
			{ "gems 210 / gemsEarned 210, migrations nil -> pays nothing, marker 2", { gems = 210, gemsEarned = 210 }, nil, 210, 210, 0, 2 },
			{ "gems 210 / gemsEarned 210, migrations \"garbage\" -> pays nothing, marker 2", { gems = 210, gemsEarned = 210 }, "garbage", 210, 210, 0, 2 },
			{ "gems 210 / gemsEarned 210, migrations without the marker -> pays nothing, marker 2", { gems = 210, gemsEarned = 210 }, { freebuildEggs = true }, 210, 210, 0, 2 },
			{ "goalsClaimed 4 only, migrations nil -> pays nothing, marker 2", { goalsClaimed = 4 }, nil, 0, 0, 4, 2 },
			{ "gems \"x\" (garbage but present), migrations nil -> pays nothing, gems 0, marker 2", { gems = "x" }, nil, 0, 0, 0, 2 },
			-- M14 P3 S2 (F2 review gap): a fractional marker above rebirths reads up and pays nothing
			{ "marker 2.5 (above rebirths 2) -> read as 3, pays 0, marker 3", {}, { gemsRebirths = 2.5 }, 0, 0, 0, 3 },
		}
		for _, c in cases do
			local p = run(c[2], if type(c[3]) == "table" then table.clone(c[3]) else c[3])
			check("migrate bad input: " .. c[1], p.gems == c[4] and p.gemsEarned == c[5] and p.goalsClaimed == c[6]
				and p.migrations.gemsRebirths == c[7] and p.rebirths == 2,
				`{p.gems} {p.gemsEarned} {p.goalsClaimed} {p.migrations.gemsRebirths}`)
			local p2 = deepCopy(p)
			Rules.migrate(p2, NOW, ctx())
			check("  ... idempotent: " .. c[1], deepEqual(p, p2))
		end
		-- damaged rebirths (repaired to 0 by the M13 rule) never pay
		local d = run({ rebirths = -4 }, nil)
		check("rebirths -4 (damaged -> 0): pays 0, marker 0", d.rebirths == 0 and d.gems == 0 and d.migrations.gemsRebirths == 0)
		-- M14 P3 S2 (F2 review F1, the other half): a checkpoint-12 save (no gem field, no marker) is still paid 0 / 60 / 210 / 610
		local okOld, gotOld = true, {}
		for rb, want in { [0] = 0, [1] = 60, [2] = 210, [3] = 610 } do
			local o = deepCopy(loaded.charter_2)
			o.gems, o.gemsEarned, o.goalsClaimed, o.migrations, o.rebirths = nil, nil, nil, nil, rb
			Rules.migrate(o, NOW, ctx())
			okOld = okOld and o.gems == want and o.gemsEarned == want and o.migrations.gemsRebirths == rb
			table.insert(gotOld, `{rb}:{o.gems}`)
		end
		check("no gem field and no migrations (checkpoint 12): rebirths 0 / 1 / 2 / 3 pay 0 / 60 / 210 / 610", okOld, table.concat(gotOld, " "))
		-- M14 P3 S2 (F2 review gap): a missing `rebirths` field reads 0, stays missing, and Rebirth 1 later pays 60
		local m = deepCopy(loaded.charter_0)
		m.gems, m.gemsEarned, m.goalsClaimed, m.migrations, m.rebirths = nil, nil, nil, nil, nil
		Rules.migrate(m, NOW, ctx())
		check("rebirths missing: pays 0, marker 0, field stays missing", m.rebirths == nil and m.gems == 0 and m.migrations.gemsRebirths == 0,
			`{m.rebirths} {m.gems} {m.migrations.gemsRebirths}`)
		m.coins = Tuning.REBIRTH_FEES[1]
		local mr = Rules.apply(m, "Charter", { charter = 1 }, ctx())
		check("rebirths missing: Rebirth 1 later pays 60 once, marker 1", mr.ok and mr.result.gemsAdded == 60 and m.gems == 60
			and m.rebirths == 1 and m.migrations.gemsRebirths == 1, mr.err)
	end

	-- 3. Rebirth gems through the Charter action ---------------------------------------------------------------------
	for n = 1, 3 do
		local p = loaded["charter_" .. (n - 1)] and deepCopy(loaded["charter_" .. (n - 1)])
		if not p then
			continue
		end
		local tag = `Rebirth {n}`
		local gems0 = p.gems
		local plan = Rules.charterPlan(p)
		check(`{tag}: the plan shows rewardGems {RG[n]}`, plan.rewardGems == RG[n], plan.rewardGems)
		check(`{tag}: publicState.charter.rewardGems and gemSources.nextRebirthGems = {RG[n]}`, Rules.publicState(p, NOW).charter.rewardGems == RG[n]
			and Rules.publicState(p, NOW).gemSources.nextRebirth == n and Rules.publicState(p, NOW).gemSources.nextRebirthGems == RG[n])
		local res = serve(p, "Charter", { charter = n, nonce = `gs_rb{n}` })
		check(`{tag}: signed; +{RG[n]} gems (reply gemsAdded / gems), gemsEarned too, marker {n}`, res.ok and res.result.gemsAdded == RG[n]
			and res.result.gems == gems0 + RG[n] and p.gems == gems0 + RG[n] and p.gemsEarned == gems0 + RG[n] and p.migrations.gemsRebirths == n,
			`{res.err} {p.gems}`)
		local after = deepCopy(p)
		local rep = serve(p, "Charter", { charter = n, nonce = `gs_rb{n}` })
		check(`{tag}: the same nonce again replays the reply and pays nothing`, rep["repeat"] == true and rep.ok and rep.result.gemsAdded == RG[n]
			and deepEqual(p, after))
		local fresh = serve(p, "Charter", { charter = n, nonce = `gs_rb{n}_again` })
		check(`{tag}: a fresh nonce with the old number is refused and pays nothing`, not fresh.ok and deepEqual(p, after), fresh.err)
		Rules.migrate(p, NOW, ctx())
		check(`{tag}: a migrate after the Rebirth pays nothing`, deepEqual(p, after))
	end
	do
		local p = deepCopy(loaded.charter_3)
		check("after Rebirth 3: no next Rebirth, rewardGems nil, gemSources.nextRebirth nil", Rules.charterPlan(p).rewardGems == nil
			and Rules.publicState(p, NOW).gemSources.nextRebirth == nil and Rules.publicState(p, NOW).gemSources.nextRebirthGems == nil)
		-- the chain on one city: 0 -> 3 pays 610 in total, exactly once each
		local c = deepCopy(loaded.charter_0)
		local okChain = true
		for n = 1, 3 do
			c.coins = Tuning.REBIRTH_FEES[n]
			local r = Rules.apply(c, "Charter", { charter = n }, ctx())
			okChain = okChain and r.ok and r.result.gemsAdded == RG[n]
		end
		check("one city signs Rebirths 1, 2, 3: 60 + 150 + 400 = 610 gems, marker 3", okChain and c.gems == 610 and c.gemsEarned == 610
			and c.migrations.gemsRebirths == 3)
		-- a short wallet pays no gems
		local s = deepCopy(loaded.charter_0)
		s.coins = 1
		local before = deepCopy(s)
		local r = Rules.apply(s, "Charter", { charter = 1 }, ctx())
		check("a refused Rebirth (not_enough_coins) pays no gems and changes nothing", not r.ok and deepEqual(s, before))
	end

	-- 4. goals --------------------------------------------------------------------------------------------------------
	local function goalCity(): any
		local p = Rules.newProfile(NOW)
		p.tutorial = { step = "done", done = true }
		for _, fam in { "Home", "Green", "Shop" } do
			p.wishes[fam] = { list = {}, nextRefillAt = NOW + 600 }
		end
		p.wishes.Home.list = { { uid = "g1", kind = "city_level", params = { level = 1 } }, { uid = "g2", kind = "city_level", params = { level = 1 } } }
		p.wishes.Green.list = { { uid = "g3", kind = "city_level", params = { level = 99 } } }
		p.wishes.Green.nextRefillAt = NOW + 300
		return p
	end
	do
		local p = goalCity()
		local st = Rules.publicState(p, NOW)
		local rw = st.wishes.Home.list[1].reward
		check("goal view: reward = {coins, gems = 5}", type(rw) == "table" and rw.gems == 5 and type(rw.coins) == "number", rw and rw.gems)
		local gs = st.gemSources
		check("gemSources: goalsReady 2 (g3 not met), gemsPerGoal 5, gemsReady 10, nextGoalAt = earliest refill, next Rebirth 1 / 60",
			gs.goalsReady == 2 and gs.gemsPerGoal == 5 and gs.gemsReady == 10 and gs.nextGoalAt == NOW + 300 and gs.nextRebirth == 1
			and gs.nextRebirthGems == 60, `{gs.goalsReady} {gs.gemsReady} {gs.nextGoalAt}`)
		local coins0 = p.coins
		local r = serve(p, "ClaimWish", { family = "Home", uid = "g1", nonce = "gs_claim1" })
		check("claim: +5 gems, gemsEarned 5, goalsClaimed 1, coins paid as before", r.ok and r.result.gemsAdded == 5 and r.result.gems == 5
			and p.gems == 5 and p.gemsEarned == 5 and p.goalsClaimed == 1 and r.result.goalsClaimed == 1 and p.coins == coins0 + r.result.coinsAdded
			and r.result.coinsAdded > 0, r.err)
		local after = deepCopy(p)
		local rep = serve(p, "ClaimWish", { family = "Home", uid = "g1", nonce = "gs_claim1" })
		check("claim: the same nonce again replays and pays nothing", rep["repeat"] == true and rep.ok and rep.result.gemsAdded == 5 and deepEqual(p, after))
		local fresh = serve(p, "ClaimWish", { family = "Home", uid = "g1", nonce = "gs_claim1b" })
		check("claim: a fresh nonce after the goal is gone is refused no_wish and pays nothing", not fresh.ok and fresh.err == "no_wish" and deepEqual(p, after))
		local unmet = serve(p, "ClaimWish", { family = "Green", uid = "g3", nonce = "gs_claim3" })
		check("claim: an unmet goal pays nothing", not unmet.ok and unmet.err == "not_satisfied" and deepEqual(p, after))
		local r2 = serve(p, "ClaimWish", { family = "Home", uid = "g2", nonce = "gs_claim2" })
		check("claim 2: gems 10, goalsClaimed 2", r2.ok and p.gems == 10 and p.goalsClaimed == 2)
		-- a claim on an old save with garbage counters
		local q = goalCity()
		q.gems, q.gemsEarned, q.goalsClaimed = nil, nil, nil
		local r3 = Rules.apply(q, "ClaimWish", { family = "Home", uid = "g1" }, ctx())
		check("claim on a profile without the fields (not migrated): gems 5, gemsEarned 5, goalsClaimed 1", r3.ok and q.gems == 5
			and q.gemsEarned == 5 and q.goalsClaimed == 1)
		-- M14 P3 S2 (F2 review F3): a non-whole balance is read like the shop reads it (2.7 -> 2), never wiped to 0
		local w = goalCity()
		w.gems = 2.7
		local r4 = Rules.apply(w, "ClaimWish", { family = "Home", uid = "g1" }, ctx())
		check("claim on gems 2.7 (not migrated): gems 2 + 5 = 7 (Shop.readGems reading)", r4.ok and w.gems == 7 and r4.result.gems == 7, w.gems)
		-- M14 P3 S2 (F2 review F6): a claim that throws keeps the goal (nothing removed, nothing paid)
		local t = goalCity()
		t.wishes.Home.list = { t.wishes.Home.list[1] }
		t.wishes.Home.nextRefillAt = "damaged" -- comparing it with 0 throws
		local tb = deepCopy(t)
		local okT, rT = pcall(Rules.apply, t, "ClaimWish", { family = "Home", uid = "g1" }, ctx())
		check("claim that throws (damaged nextRefillAt): the goal stays listed, no coins, no gems, profile unchanged",
			(not okT or not rT.ok) and deepEqual(t, tb), if okT then rT.err else rT)
	end
	-- M14 P3 S2 (F2 review gap): gemSources and publicState never change the profile
	do
		local okPure = true
		for _, base in { goalCity(), loaded.charter_2, loaded.charter_3 } do
			if base then
				local p = deepCopy(base)
				local before = deepCopy(p)
				Rules.gemSources(p, NOW)
				Rules.publicState(p, NOW)
				okPure = okPure and deepEqual(p, before)
			end
		end
		check("Rules.gemSources and Rules.publicState leave the profile deep-equal (pure)", okPure)
	end

	-- 5. gem shop rows ------------------------------------------------------------------------------------------------
	local idx = Shop.windowIndex(NOW, Tuning)
	local lineup = Shop.lineup(idx, Tuning)
	local function shopCity(rebirths: number, gems: number, coins: number): any
		local p = Rules.newProfile(NOW)
		p.tutorial = { step = "done", done = true }
		p.rebirths, p.migrations.gemsRebirths, p.gems, p.gemsEarned, p.coins = rebirths, rebirths, gems, gems, coins
		return p
	end
	do
		check("Void and Christmas are in this window's lineup", lineup.Void ~= nil and lineup.Christmas ~= nil)
		local p = shopCity(1, 60, 123456)
		local o = nil
		for _, row in Rules.publicState(p, NOW).shop.offers do
			if row.key == "Void" then
				o = row
			end
		end
		check("shop view Void row: currency gems, price 60, nextPrice 60, vendor premium, odds byRarity", o and o.currency == "gems"
			and o.price == 60 and o.nextPrice == 60 and o.vendor == "premium" and o.odds and #o.odds.byRarity == 3 and o.state == "in_stock")
		local okCoinRows = true
		for _, row in Rules.publicState(p, NOW).shop.offers do
			if row.key ~= "Void" and row.key ~= "Christmas" then
				okCoinRows = okCoinRows and row.currency == "coins" and row.price == Shop.price(row.key, 0, Tuning)
			end
		end
		check("shop view coin rows: currency coins, price = the coin ladder price", okCoinRows)
		-- stale / coin-denominated expectations: refused, nothing charged
		local before = deepCopy(p)
		local okStale = true
		for i, payload in { { key = "Void", price = 100000 }, { key = "Void", price = 60 }, { key = "Void", gems = 59 }, { key = "Void", gems = "60" },
			{ key = "Void" }, { key = "Void", gems = 61, price = 60 } } do
			payload.nonce = "gs_stale" .. i
			local r = serve(p, "BuyEgg", payload)
			okStale = okStale and not r.ok and r.err == "price_changed" and r.result.price == 60 and r.result.currency == "gems"
		end
		check("Void bought with a coin price, without `gems` or with another gem price: price_changed {price 60, currency gems}, nothing charged",
			okStale and deepEqual(p, before))
		-- exact
		local r = serve(p, "BuyEgg", { key = "Void", gems = 60, nonce = "gs_void1" })
		check("Void: gems 60 -> 0, coins unchanged, one void egg on the shelf; reply currency gems, price 60, gems 0", r.ok and p.gems == 0
			and p.coins == 123456 and #p.shelf == 1 and p.shelf[1].eggType == "void" and r.result.currency == "gems" and r.result.price == 60
			and r.result.gems == 0 and r.result.coins == 123456 and p.gemsEarned == 60, r.err)
		local after = deepCopy(p)
		local rep = serve(p, "BuyEgg", { key = "Void", gems = 60, nonce = "gs_void1" })
		check("Void: the same nonce again replays and charges nothing", rep["repeat"] == true and rep.ok and deepEqual(p, after))
		-- short
		local short = serve(p, "BuyEgg", { key = "Void", gems = 60, nonce = "gs_void2" })
		check("Void with 0 gems: not_enough_gems {need 60, have 0, price 60, currency gems, key Void}, nothing charged", not short.ok
			and short.err == "not_enough_gems" and short.result.need == 60 and short.result.have == 0 and short.result.price == 60
			and short.result.currency == "gems" and short.result.key == "Void" and deepEqual(p, after), short.err)
		p.gems = 59
		local short2 = serve(p, "BuyEgg", { key = "Void", gems = 60, nonce = "gs_void3" })
		check("Void with 59 gems and a million coins: not_enough_gems need 1 have 59 (coins never used)", not short2.ok and short2.err == "not_enough_gems"
			and short2.result.need == 1 and short2.result.have == 59 and p.gems == 59 and p.coins == 123456)
		-- the stock limit
		local q = shopCity(1, 1000, 0)
		local stock = lineup.Void.qty
		local bought = 0
		for i = 1, stock do
			local b = Rules.apply(q, "BuyEgg", { key = "Void", gems = 60 }, ctx())
			bought += if b.ok then 1 else 0
		end
		local gemsAt = q.gems
		local lim = Rules.apply(q, "BuyEgg", { key = "Void", gems = 60 }, ctx())
		check(`Void stock {stock} this window: {stock} bought for {60 * stock} gems, then limit_reached and nothing charged`, bought == stock
			and gemsAt == 1000 - 60 * stock and not lim.ok and lim.err == "limit_reached" and q.gems == gemsAt, lim.err)
		-- before Rebirth 1
		local z = shopCity(0, 500, 1e9)
		local zb = deepCopy(z)
		local lk = Rules.apply(z, "BuyEgg", { key = "Void", gems = 60 }, ctx())
		check("Void before Rebirth 1: locked, nothing charged", not lk.ok and lk.err == "locked" and deepEqual(z, zb), lk.err)
		-- shelf full comes before gems (Shop.ERRORS order)
		local f = shopCity(1, 0, 0)
		for i = 1, Config.SHELF_CAP do
			table.insert(f.shelf, { eggUid = "full" .. i, eggType = "suburban" })
		end
		check("Void with a full shelf and 0 gems: shelf_full first", Rules.apply(f, "BuyEgg", { key = "Void", gems = 60 }, ctx()).err == "shelf_full")
		-- Christmas: event on
		local c = shopCity(0, 15, 777)
		local cr = Rules.apply(c, "BuyEgg", { key = "Christmas", gems = 15 }, ctx())
		check("Christmas (event on): gems 15 -> 0, coins 777 unchanged, a christmas egg", cr.ok and c.gems == 0 and c.coins == 777
			and c.shelf[1].eggType == "christmas", cr.err)
		check("Christmas: the old coin price (250) is refused price_changed {15, gems}", (function()
			local c2 = shopCity(0, 15, 5000)
			local r2 = Rules.apply(c2, "BuyEgg", { key = "Christmas", price = 250 }, ctx())
			return not r2.ok and r2.err == "price_changed" and r2.result.price == 15 and c2.gems == 15 and c2.coins == 5000
		end)())
		-- Christmas: event off (the owner's switch emptied)
		local saved = Tuning.EVENTS
		local okOff, offRes, offProf = pcall(function()
			Tuning.EVENTS = { snowfall = {}, christmas = "snowfall" }
			local c3 = shopCity(0, 100, 0)
			return Rules.apply(c3, "BuyEgg", { key = "Christmas", gems = 15 }, ctx()), c3
		end)
		Tuning.EVENTS = saved
		check("Christmas with the event off: bad_family, nothing charged", okOff and not offRes.ok and offRes.err == "bad_family"
			and offProf.gems == 100 and #offProf.shelf == 0, if okOff then offRes.err else offRes)
		-- coin rows untouched by gems
		local k = shopCity(0, 40, 1000)
		local price = Shop.price("Suburban", 0, Tuning)
		local kr = Rules.apply(k, "BuyEgg", { key = "Suburban", price = price }, ctx())
		check(`Suburban (coins): coins 1000 -> {1000 - price}, gems 40 unchanged, reply currency coins`, kr.ok and k.coins == 1000 - price
			and k.gems == 40 and kr.result.currency == "coins" and kr.result.gems == 40, kr.err)
		local k2 = shopCity(0, 1000, 0)
		local kr2 = Rules.apply(k2, "BuyEgg", { key = "Suburban", price = price }, ctx())
		check("Suburban with 0 coins and 1000 gems: not_enough_coins (gems never pay a coin row)", not kr2.ok and kr2.err == "not_enough_coins"
			and k2.gems == 1000)
		local k3 = shopCity(0, 1000, 1000)
		local kr3 = Rules.apply(k3, "BuyEgg", { key = "Suburban", gems = price }, ctx())
		check("Suburban asked with `gems` and no `price`: price_changed, nothing charged", not kr3.ok and kr3.err == "price_changed" and k3.coins == 1000
			and k3.gems == 1000)
		-- Shop level: applyPurchase never makes gems negative
		local n = shopCity(1, 10, 1e9)
		local nb = deepCopy(n)
		local threw = not pcall(Shop.applyPurchase, n, "Void", NOW, Tuning)
		check("Shop.applyPurchase on 10 gems raises before touching the profile (never negative)", threw and deepEqual(n, nb))
		check("Shop.canBuy Void on 10 gems = not_enough_gems", select(2, Shop.canBuy(n, "Void", NOW, 0, Tuning, Config)) == "not_enough_gems")
	end
	-- an egg bought before this part keeps hatching: an owned void / christmas egg is only its type
	check("owned void / christmas eggs still roll their own tables", Eggs.types.void ~= nil and Eggs.types.christmas ~= nil
		and Buildings.byId[Eggs.roll("void", 0.5)] ~= nil and Buildings.byId[Eggs.roll("christmas", 0.5)] ~= nil)

	-- 6. state push, devGrant, leaderboard, codes ----------------------------------------------------------------------
	do
		local p = deepCopy(loaded.charter_2)
		local st = Rules.publicState(p, NOW)
		check("publicState: gems 210, gemsEarned 210, goalsClaimed 0, gemSources table, charter.rewardGems 400", st.gems == 210
			and st.gemsEarned == 210 and st.goalsClaimed == 0 and type(st.gemSources) == "table" and st.charter.rewardGems == 400)
		local g = Rules.newProfile(NOW)
		local r1 = Rules.devGrant(g, { gems = 25 }, ctx())
		check("devGrant gems 25: gems 25, gemsEarned 25", r1.ok and g.gems == 25 and g.gemsEarned == 25 and r1.result.gemsAdded == 25)
		local r2 = Rules.devGrant(g, { setGems = 7 }, ctx())
		check("devGrant setGems 7: gems 7, gemsEarned unchanged (25)", r2.ok and g.gems == 7 and g.gemsEarned == 25 and r2.result.gems == 7)
		local gb = deepCopy(g)
		local okBad = true
		for _, spec in { { gems = -1 }, { gems = 1.5 }, { setGems = -5 }, { setGems = 0 / 0 }, { gems = math.huge }, { setGems = "9" } } do
			local r = Rules.devGrant(g, spec, ctx())
			okBad = okBad and not r.ok and r.err == "bad_grant"
		end
		check("devGrant refuses negative / fractional / NaN / inf / string gems and changes nothing", okBad and deepEqual(g, gb))
		check("not_enough_gems is in Shop.ERRORS and Rules.REPLY_CODES", table.find(Shop.ERRORS, "not_enough_gems") ~= nil
			and table.find(Rules.REPLY_CODES, "not_enough_gems") ~= nil)
		check("ClaimWish, Charter and BuyEgg are nonce actions", Rules.NONCE_ACTIONS.ClaimWish and Rules.NONCE_ACTIONS.Charter and Rules.NONCE_ACTIONS.BuyEgg)
	end
	if okL and type(Leaderboard) == "table" and type(Leaderboard.stats) == "function" then
		local s1 = Leaderboard.stats({ coins = 1234.7, gems = 60, rebirths = 2 })
		check("Leaderboard.stats: Coins 1234 (down), Gems 60, Rebirths 2", s1.Coins == 1234 and s1.Gems == 60 and s1.Rebirths == 2)
		local s2 = Leaderboard.stats({ coins = -5, gems = 0 / 0, rebirths = "3" })
		local s3 = Leaderboard.stats(nil)
		check("Leaderboard.stats: garbage / missing -> 0", s2.Coins == 0 and s2.Gems == 0 and s2.Rebirths == 0 and s3.Coins == 0
			and s3.Gems == 0 and s3.Rebirths == 0)
		local big = Leaderboard.stats({ coins = 5e15, gems = 610, rebirths = 3 })
		check("Leaderboard.stats: a large balance keeps its size", big.Coins == 5e15 and big.Gems == 610 and big.Rebirths == 3)
	else
		check("Leaderboard loads with Leaderboard.stats", false, Leaderboard)
	end

	return { passed = passed, failed = failed, lines = lines }
end
