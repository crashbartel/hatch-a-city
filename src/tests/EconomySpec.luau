--!strict
-- Pure tests for ReplicatedStorage.HAC.Shared.Economy. Runs in Studio Edit mode, no services.
-- Usage: require(EconomySpec)(sharedModulesByName) -> { passed, failed, lines }
-- Needs Shared.Economy, Shared.Tuning, Shared.Buildings, Shared.Joy (Joy pulls Config and Grid itself).
-- Every expected number was cross-checked with the Python mirror: `python tools/economy_sim.py --check`.
-- The numbers assume today's Tuning (checked first): Common 10, Uncommon 20 (Suburban pass; was 16), Rare 30 per minute, +20% per star,
-- offline 25% for at most 4 h, grace 60 s, no wallet cap (M13 B40, D3).

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Economy = Shared.Economy
	-- M13 B40: the mechanics below are checked with theme factor 1 (THEME_INCOME removed from a copy of Tuning); the theme
	-- factor, decorations and the old-city top-up have their own run ("M13 income") against the real Tuning.
	local RealTuning = Shared.Tuning
	local Tuning = table.clone(RealTuning)
	Tuning.THEME_INCOME = nil
	local RealShared = Shared
	Shared = table.clone(Shared)
	Shared.Tuning = Tuning
	local Buildings = Shared.Buildings
	local Joy = Shared.Joy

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

	local function near(name: string, got: number, want: number)
		check(name, math.abs(got - want) < 1e-9, "got " .. tostring(got) .. ", want " .. tostring(want))
	end

	local function run(name: string, fn: () -> ())
		local ok, err = pcall(fn)
		if not ok then
			check(name .. " (raised)", false, tostring(err))
		end
	end

	local function item(id: string, x: number, z: number): { id: string, x: number, z: number, r: number }
		return { id = id, x = x, z = z, r = 0 }
	end

	local function profile(items: { any }, coins: number?, at: number?): { [string]: any }
		return {
			coins = coins or 0,
			lifetimeCoins = 0,
			incomeAt = at or 1000,
			incomeRemainder = 0,
			plot = { items = items, decor = {} },
			storage = {},
		}
	end

	local function rate(items: { any }): number
		return Economy.ratePerMinute(items, Buildings, Joy, Tuning)
	end

	local function per(items: { any }): { [number]: number }
		return Economy.perItem(items, Buildings, Joy, Tuning)
	end

	local function accrue(p: { [string]: any }, now: number, online: boolean): any
		return Economy.accrue(p, now, online, Shared)
	end

	-- M13 B40 (D5): T was oak_tree (a decoration now, no Likes): a Green Common that still gives / gets Likes
	local C, T, K, F = "cozy_cottage", "xm_tree_lot", "corner_bakery", "fruit_stand"
	-- the two starters placed apart (no stars) and side by side (cottage likes Green, oak likes Home: 1 star each)
	local function apart(): { any }
		return { item(C, 1, 1), item(T, 5, 5) }
	end
	local function adjacent(): { any }
		return { item(C, 3, 3), item(T, 4, 3) }
	end
	-- cottage with three oaks around it: cottage 3 stars (16/min), each oak 1 star (12/min)
	local function threeStar(): { any }
		return { item(C, 3, 3), item(T, 4, 3), item(T, 2, 3), item(T, 3, 4) }
	end
	-- Clocktower (Rare, wildcard, 2 stars) 42 + Blue Townhouse (Uncommon, 1 star) 24 + Bakery (1 star) 12 + lone Fruit Stand
	-- 10 = 88 (M13 B40: the townhouse replaces the Lily Pond, a decoration now)
	local function mixed(): { any }
		return { item("clocktower_manor", 3, 3), item("blue_townhouse", 4, 3), item(K, 3, 4), item(F, 5, 5) }
	end

	---------------------------------------------------------------- tuning the numbers below assume
	run("tuning", function()
		eq("tuning Common 10/min", Tuning.INCOME_PER_MIN.Common, 10)
		eq("tuning Uncommon 20/min (Suburban pass)", Tuning.INCOME_PER_MIN.Uncommon, 20)
		eq("tuning Rare 30/min", Tuning.INCOME_PER_MIN.Rare, 30)
		eq("tuning star bonus 0.20", Tuning.INCOME_STAR_BONUS, 0.20)
		eq("tuning tick 5 s", Tuning.INCOME_TICK_SECONDS, 5)
		eq("tuning offline rate 0.25", Tuning.OFFLINE_INCOME_RATE, 0.25)
		eq("tuning offline cap 4 h", Tuning.OFFLINE_INCOME_CAP_SECONDS, 14400)
		eq("tuning offline grace 60 s", Tuning.OFFLINE_GRACE_SECONDS, 60)
		eq("tuning: no wallet cap (M13 D3)", Tuning.WALLET_CAP, nil)
	end)

	---------------------------------------------------------------- rates
	run("rates", function()
		eq("two starters apart = 20/min", rate(apart()), 20)
		local pa = per(apart())
		check("apart perItem 10 + 10", pa[1] == 10 and pa[2] == 10, tostring(pa[1]) .. ", " .. tostring(pa[2]))
		eq("two starters adjacent = 24/min", rate(adjacent()), 24)
		local pj = per(adjacent())
		check("adjacent perItem 12 + 12", pj[1] == 12 and pj[2] == 12, tostring(pj[1]) .. ", " .. tostring(pj[2]))
		eq("3-star layout = 52/min", rate(threeStar()), 52)
		local p3 = per(threeStar())
		eq("3-star cottage earns 16/min (10 x 1.6)", p3[1], 16)
		eq("3-star layout oak earns 12/min", p3[2], 12)
		local four = threeStar()
		table.insert(four, item(T, 3, 2))
		eq("4 liked neighbours still 3 stars: 64/min", rate(four), 64)
		eq("4 liked neighbours cottage 16/min", per(four)[1], 16)
		eq("mixed rarities = 88/min", rate(mixed()), 88)
		local pm = per(mixed())
		eq("mixed clocktower (Rare, 2 stars) 42", pm[1], 42)
		eq("mixed lily pond (Uncommon, 1 star) 24", pm[2], 24)
		eq("mixed bakery (1 star) 12", pm[3], 12)
		eq("mixed lone fruit stand 10", pm[4], 10)
		local sum = 0
		for _, v in pm do
			sum += v
		end
		near("perItem sums to ratePerMinute", sum, 88)
		eq("lone lily pond 20", rate({ item("lily_pond", 0, 0) }), 20)
		eq("lone clocktower 30", rate({ item("clocktower_manor", 0, 0) }), 30)
		eq("empty plot 0", rate({}), 0)
		eq("decor id in items earns 0", rate({ item("flowerbed", 0, 0) }), 0)
		eq("decor id perItem 0", per({ item("flowerbed", 0, 0) })[1], 0)
	end)

	run("future rarity fallback", function()
		local FakeBuildings = { byId = { mystery = { id = "mystery", family = "Home", rarity = "Stardust", likes = {}, wildcard = false } } }
		local function fakeJoy(s: number): any
			return {
				compute = function(_items: any): any
					return { total = s, stars = { s } }
				end,
			}
		end
		local items = { item("mystery", 0, 0) }
		eq("unknown rarity earns the highest known rate (90)", Economy.ratePerMinute(items, FakeBuildings, fakeJoy(0), Tuning), 90)
		eq("unknown rarity with 2 stars = 126", Economy.ratePerMinute(items, FakeBuildings, fakeJoy(2), Tuning), 126)
	end)

	---------------------------------------------------------------- ticks, drift
	run("ticks", function()
		local p = profile(apart())
		local seq: { number } = {}
		for k = 1, 1000 do
			table.insert(seq, accrue(p, 1000 + 5 * k, true).earned)
		end
		local first = table.concat(seq, ",", 1, 12)
		eq("apart 5 s ticks 1..12", first, "1,2,2,1,2,2,1,2,2,1,2,2")
		local blocksOk = true
		for b = 0, 82 do
			local s = 0
			for i = b * 12 + 1, b * 12 + 12 do
				s += seq[i]
			end
			if s ~= 20 then
				blocksOk = false
			end
		end
		check("apart: every 60 s of ticks pays exactly 20 (83 blocks)", blocksOk)
		eq("apart 1000 ticks = 1666 coins", p.coins, 1666)
		eq("apart 1000 ticks lifetime 1666", p.lifetimeCoins, 1666)
		near("apart 1000 ticks remainder 2/3", p.incomeRemainder, 2 / 3)
		local one = profile(apart())
		accrue(one, 6000, true)
		eq("apart one accrue over 5000 s = 1666 (same as ticks)", one.coins, 1666)

		local q = profile(apart())
		for k = 1, 12 do
			accrue(q, 1000 + 5 * k, true)
		end
		eq("apart 12 ticks = 20", q.coins, 20)
		eq("apart 12 ticks remainder 0", q.incomeRemainder, 0)

		local a = profile(adjacent())
		local allTwo = true
		for k = 1, 1000 do
			if accrue(a, 1000 + 5 * k, true).earned ~= 2 then
				allTwo = false
			end
		end
		check("adjacent: every 5 s tick pays exactly 2", allTwo)
		eq("adjacent 1000 ticks = 2000", a.coins, 2000)

		local t3 = profile(threeStar())
		for k = 1, 12 do
			accrue(t3, 1000 + 5 * k, true)
		end
		eq("3-star 12 ticks = 52", t3.coins, 52)
		for k = 13, 1000 do
			accrue(t3, 1000 + 5 * k, true)
		end
		eq("3-star 1000 ticks = 4333", t3.coins, 4333)

		local m = profile(mixed())
		for k = 1, 12 do
			accrue(m, 1000 + 5 * k, true)
		end
		eq("mixed 12 ticks = 88 (nothing carried)", m.coins, 88)
		near("mixed 12 ticks remainder 0", m.incomeRemainder, 0)
		for k = 13, 1000 do
			accrue(m, 1000 + 5 * k, true)
		end
		local mOne = profile(mixed())
		accrue(mOne, 6000, true)
		eq("mixed 1000 ticks = 7333", m.coins, 7333)
		eq("mixed one accrue over 5000 s = 7333", mOne.coins, 7333)
	end)

	---------------------------------------------------------------- idempotency, clock skew, missing fields
	run("idempotent and skew", function()
		local p = profile(apart())
		eq("accrue 60 s = 20", accrue(p, 1060, true).earned, 20)
		local again = accrue(p, 1060, true)
		eq("accrue again same now earns 0", again.earned, 0)
		eq("accrue again same now seconds 0", again.seconds, 0)
		eq("wallet still 20", p.coins, 20)

		local s = profile(apart(), 0, 2000)
		local r = accrue(s, 1000, true)
		eq("skew (incomeAt > now) earns 0", r.earned, 0)
		eq("skew resets incomeAt to now", s.incomeAt, 1000)
		eq("skew wallet unchanged", s.coins, 0)
		eq("after skew, 60 s pays 20 from the reset point", accrue(s, 1060, true).earned, 20)

		local n = profile(apart())
		n.incomeAt = nil
		n.incomeRemainder = nil
		eq("missing incomeAt earns 0", accrue(n, 5000, true).earned, 0)
		eq("missing incomeAt set to now", n.incomeAt, 5000)
		eq("missing incomeRemainder written as 0", n.incomeRemainder, 0)
		eq("then 60 s pays 20", accrue(n, 5060, true).earned, 20)

		local neg = profile(apart(), -5)
		accrue(neg, 1060, true)
		eq("negative wallet normalised then paid: 20", neg.coins, 20)
	end)

	---------------------------------------------------------------- no wallet cap (M13 B40, D3)
	run("cap", function()
		local p = profile(apart(), 999990)
		local r = accrue(p, 1060, true)
		eq("no cap: 20 due, 20 paid", r.earned, 20)
		check("no cap: never flagged capped", r.capped == false)
		eq("no cap: wallet past 999999", p.coins, 1000010)
		eq("no cap: lifetime counts the 20", p.lifetimeCoins, 20)
		eq("no cap: remainder 0", p.incomeRemainder, 0)
		local big = profile(apart(), 5e12)
		eq("no cap: a 5e12 wallet still earns 20 a minute", accrue(big, 1060, true).earned, 20)
		eq("no cap: 5e12 + 20", big.coins, 5e12 + 20)
		eq("no cap: incomeAt advances", p.incomeAt, 1060)
	end)

	---------------------------------------------------------------- offline rule (two starters apart = 20/min)
	run("offline", function()
		local function away(seconds: number): (any, { [string]: any })
			local p = profile(apart())
			return accrue(p, 1000 + seconds, false), p
		end
		local r30 = away(30)
		eq("offline 30 s (under grace) pays online rate: 10", r30.earned, 10)
		check("offline 30 s not flagged offline", r30.offline == false)
		local r59, p59 = away(59)
		eq("offline 59 s pays online rate: 19", r59.earned, 19)
		near("offline 59 s remainder 2/3", p59.incomeRemainder, 2 / 3)
		local r60 = away(60)
		eq("offline 60 s pays 25%: 5", r60.earned, 5)
		check("offline 60 s flagged offline", r60.offline == true)
		eq("offline 10 min pays 25%: 50", away(600).earned, 50)
		eq("offline 4 h pays 25%: 1200", away(4 * 3600).earned, 1200)
		local r3d = away(3 * 86400)
		eq("offline 3 days capped at 4 h: 1200", r3d.earned, 1200)
		eq("offline 3 days reports the whole gap", r3d.seconds, 3 * 86400)
		local on = profile(apart())
		eq("online 10 min pays full rate: 200", accrue(on, 1600, true).earned, 200)
	end)

	---------------------------------------------------------------- layout, storage, remainder
	run("layout", function()
		local e = profile({})
		eq("empty plot 10 min earns 0", accrue(e, 1600, true).earned, 0)
		eq("empty plot advances incomeAt", e.incomeAt, 1600)
		table.insert(e.plot.items, item(C, 0, 0))
		eq("first building pays from now, no back-pay: 60 s = 10", accrue(e, 1660, true).earned, 10)

		local st = profile({})
		st.storage = { oak_tree = 2, cozy_cottage = 1 }
		eq("stored buildings earn 0", accrue(st, 1600, true).earned, 0)

		local d = profile(apart())
		d.plot.decor = { item("flowerbed", 1, 2), item("lamp_post", 5, 6) }
		eq("decor next to buildings adds nothing: 60 s = 20", accrue(d, 1060, true).earned, 20)

		local p = profile(apart())
		eq("apart layout 60 s = 20", accrue(p, 1060, true).earned, 20)
		p.plot.items[2].x, p.plot.items[2].z = 4, 1
		p.plot.items[1].x = 3
		eq("after moving side by side, next 60 s = 24", accrue(p, 1120, true).earned, 24)

		local m = profile(apart())
		eq("remainder: 5 s at 20/min pays 1", accrue(m, 1005, true).earned, 1)
		near("remainder 2/3 kept", m.incomeRemainder, 2 / 3)
		m.plot.items = {}
		eq("remainder: everything stored, 100 s pays 0", accrue(m, 1105, true).earned, 0)
		near("remainder survives an empty plot", m.incomeRemainder, 2 / 3)
		m.plot.items = adjacent()
		eq("remainder: 5 s at 24/min pays 2 (2/3 + 2)", accrue(m, 1110, true).earned, 2)
		eq("remainder: wallet 3", m.coins, 3)
	end)

	---------------------------------------------------------------- time to afford
	run("timeToAfford", function()
		-- a 30-coin price (the old Suburban base; plain maths, kept)
		eq("apart: a 30-coin egg in 90 s", Economy.timeToAfford(profile(apart()), 30, Shared), 90)
		eq("adjacent: a 30-coin egg in 75 s", Economy.timeToAfford(profile(adjacent()), 30, Shared), 75)
		-- the live cheapest egg (M13 round 2: base read from Tuning, was pinned 25): price x 60 / 20 apart, / 24 adjacent
		local cheap = Tuning.SHOP.Suburban and Tuning.SHOP.Suburban.base
		local lowest = math.huge
		for _, row in Tuning.SHOP do
			if row.base ~= nil then -- M14 P3 S1: gem rows (Void, Christmas) have no coin base
				lowest = math.min(lowest, row.base)
			end
		end
		check("live cheapest egg is Suburban (lowest base of every coin row)", type(cheap) == "number" and cheap == lowest, cheap)
		eq("apart: the cheapest egg (Suburban) in base x 60 / 20 s", Economy.timeToAfford(profile(apart()), cheap, Shared), cheap * 60 / 20)
		eq("adjacent: the cheapest egg (Suburban) in base x 60 / 24 s", Economy.timeToAfford(profile(adjacent()), cheap, Shared), cheap * 60 / 24)
		eq("already affordable: 0", Economy.timeToAfford(profile(apart(), 30), 30, Shared), 0)
		local p = profile(apart(), 10)
		p.incomeRemainder = 0.5
		eq("counts the remainder: 19.5 coins at 20/min = 58.5 s", Economy.timeToAfford(p, 30, Shared), 58.5)
		eq("empty plot: math.huge", Economy.timeToAfford(profile({}), 30, Shared), math.huge)
		eq("no wallet cap: 2,000,000 coins at 20/min = 6,000,000 s", Economy.timeToAfford(profile(apart()), 2000000, Shared), 6000000)
	end)

	---------------------------------------------------------------- M13 round 2: the fitted live table (R13-6, R13-9)
	run("M13 live table facts", function()
		local T, Shop = RealTuning, Shared.Shop
		local ok, why = true, ""
		for key, row in T.SHOP do
			if row.chance ~= 1.0 then
				ok, why = false, key .. " chance " .. tostring(row.chance)
			end
			local prev = -math.huge
			for n = 0, (row.stepsMax or 0) + 5 do
				local pr = Shop.price(key, n, T)
				if pr < prev then
					ok, why = false, key .. " price falls at " .. n
				end
				prev = pr
			end
		end
		local L = T.SHOP_LADDER
		for i = 2, #L do
			if T.SHOP[L[i]].base < 8 * T.SHOP[L[i - 1]].base then
				ok, why = false, L[i] .. " base < 8 x " .. L[i - 1]
			end
		end
		local tiers = {}
		for i, k in L do
			tiers[i] = tostring(T.SHOP[k].rebirths)
		end
		local fees = T.REBIRTH_FEES
		local feesUp = type(fees) == "table" and #fees >= 3
		for i = 2, if type(fees) == "table" then #fees else 0 do
			feesUp = feesUp and fees[i] > fees[i - 1]
		end
		check("M13 live: every row chance 1.0, prices non-decreasing in count, ladder bases >= 8x apart, rebirth tiers 0,0,1,1,2,2,3,3, "
			.. ">= 3 strictly increasing rebirth fees, no WALLET_CAP", ok and table.concat(tiers, ",") == "0,0,1,1,2,2,3,3" and feesUp
			and T.WALLET_CAP == nil, why .. " tiers " .. table.concat(tiers, ","))
	end)

	---------------------------------------------------------------- M13 B40: theme factor, decorations, old-city top-up
	run("M13 income", function()
		local TI = RealTuning.THEME_INCOME
		check("THEME_INCOME is a table of positive numbers", type(TI) == "table")
		for theme, f in TI do
			check("THEME_INCOME." .. theme .. " > 0", type(f) == "number" and f > 0)
		end
		local function realRate(items: { any }): number
			return Economy.ratePerMinute(items, Buildings, Joy, RealTuning)
		end
		-- one lone Common per theme: rarity rate x factor (a theme not listed reads 1)
		for _, theme in Buildings.ALL_THEMES do
			local id = (Buildings.byTheme[theme] or {})[1]
			local b = id and Buildings.byId[id]
			if b then
				local want = math.round(RealTuning.INCOME_PER_MIN[b.rarity] * (TI[theme] or 1) * 1000) / 1000
				eq("lone " .. id .. " (" .. theme .. ") = rarity x theme factor", realRate({ item(id, 0, 0) }), want)
				eq("baseRate " .. id .. " = the same", Economy.baseRate(b, RealTuning), RealTuning.INCOME_PER_MIN[b.rarity] * (TI[theme] or 1))
			end
		end
		eq("suburban (not listed) reads 1", realRate({ item("sb_porch_bungalow", 0, 0) }), RealTuning.INCOME_PER_MIN[Buildings.byId.sb_porch_bungalow.rarity])
		-- decorations keep base x theme income, get no stars
		eq("oak (decoration) alone earns its rarity rate", realRate({ item("oak_tree", 0, 0) }), RealTuning.INCOME_PER_MIN.Common)
		eq("cottage + oak side by side: no stars under the new rule", realRate({ item(C, 3, 3), item("oak_tree", 4, 3) }), 2 * RealTuning.INCOME_PER_MIN.Common)
		eq("same layout under the old rule: 1 star each", Economy.oldRatePerMinute({ item(C, 3, 3), item("oak_tree", 4, 3) }, Buildings, Joy, RealTuning),
			2 * RealTuning.INCOME_PER_MIN.Common * (1 + RealTuning.INCOME_STAR_BONUS))
		-- the top-up is added everywhere a profile's income is used
		local p = profile({ item(C, 1, 1) })
		p.incomeLegacy = 4
		eq("rateOf = layout + top-up", Economy.rateOf(p, RealShared), RealTuning.INCOME_PER_MIN.Common + 4)
		eq("accrue pays layout + top-up for 60 s", Economy.accrue(p, 1060, true, RealShared).earned, RealTuning.INCOME_PER_MIN.Common + 4)
		eq("timeToAfford uses the top-up", Economy.timeToAfford(p, p.coins + 28, RealShared), 120)
		local e = profile({})
		e.incomeLegacy = 6
		eq("top-up alone pays on an empty plot", Economy.accrue(e, 1060, true, RealShared).earned, 6)
		e.incomeLegacy = -3
		eq("a damaged (negative) top-up reads 0", Economy.rateOf(e, RealShared), 0)
	end)

	---------------------------------------------------------------- M15 A3 (W7): the income card's explanation
	-- The card shows perItem[i] and explains it as baseRate x (1 + INCOME_STAR_BONUS x stars[i]) (stars = Joy.compute,
	-- the server's state.joy.stars). These pin that the explanation IS the payout for representative buildings, that
	-- the cards plus the old-city top-up are the plot's rate, and that 12 ticks of 5 s pay the card's minute.
	run("M15 income card", function()
		local RT = RealTuning
		local function realPer(items: { any }): { [number]: number }
			return Economy.perItem(items, Buildings, Joy, RT)
		end
		local function explained(label: string, items: { any })
			local per = realPer(items)
			local stars = Joy.compute(items).stars
			for i, it in items do
				local b = Buildings.byId[it.id]
				local want = if b then math.round(Economy.baseRate(b, RT) * 1000 * (1 + RT.INCOME_STAR_BONUS * (stars[i] or 0))) / 1000 else 0
				eq(`M15 {label} #{i} {it.id}: base x (1 + bonus x {stars[i] or 0} stars) = perItem`, per[i], want)
			end
		end
		local house = { item("sb_porch_bungalow", 1, 1) }
		local japanese = { item("jp_ryokan_inn", 1, 1) }
		local industrial = { item("in_brick_workshop", 1, 1) }
		local three = { item(C, 3, 3), item(T, 4, 3), item(T, 2, 3), item(T, 3, 4) }
		local decorB = { item("oak_tree", 1, 1) }
		local pair = { item(C, 3, 3), item(T, 4, 3) }
		eq("M15 bungalow is Common suburban", Buildings.byId.sb_porch_bungalow.rarity .. "/" .. Buildings.byId.sb_porch_bungalow.theme, "Common/suburban")
		eq("M15 lone Common house earns 10 / min", realPer(house)[1], RT.INCOME_PER_MIN.Common)
		eq("M15 Rare japanese = 30 x 600000", realPer(japanese)[1], RT.INCOME_PER_MIN.Rare * RT.THEME_INCOME.japanese)
		eq("M15 Common industrial = 10 x 9000000", realPer(industrial)[1], RT.INCOME_PER_MIN.Common * RT.THEME_INCOME.industrial)
		eq("M15 cottage with three liked trees has 3 stars", Joy.compute(three).stars[1], 3)
		eq("M15 3-star cottage earns 10 x 1.6", realPer(three)[1], 16)
		eq("M15 oak is a decoration building", Buildings.byId.oak_tree.decor, true)
		eq("M15 decoration building gets 0 stars beside a cottage", Joy.compute({ item("oak_tree", 1, 1), item(C, 2, 1) }).stars[1] or 0, 0)
		eq("M15 decoration building earns its base", realPer(decorB)[1], Economy.baseRate(Buildings.byId.oak_tree, RT))
		for label, items in { house = house, japanese = japanese, industrial = industrial, three = three, decor = decorB, pair = pair } do
			explained(label, items)
		end
		-- cards + top-up = the plot's rate (compared in whole milli-coins, as Economy sums them)
		for label, set in { house = house, three = three, pair = pair, mixed = mixed() } do
			for _, legacy in { 0, 4, 2.5 } do
				local p = profile(set)
				p.incomeLegacy = if legacy > 0 then legacy else nil
				local sum = 0
				for _, v in realPer(set) do
					sum += v
				end
				eq(`M15 {label} top-up {legacy}: sum(perItem) + incomeLegacy = rateOf`, math.round((sum + legacy) * 1000), math.round(Economy.rateOf(p, RealShared) * 1000))
			end
		end
		-- the wallet: 12 ticks of INCOME_TICK_SECONDS and one 60 s skip each pay the card's per-minute (lone building)
		for label, set in { house = house, japanese = japanese, industrial = industrial, three = three, decor = decorB } do
			local perMin = 0
			for _, v in realPer(set) do
				perMin += v
			end
			local p = profile(set, 0, 1000)
			for k = 1, 12 do
				Economy.accrue(p, 1000 + k * RT.INCOME_TICK_SECONDS, true, RealShared)
			end
			local afterTicks = p.coins
			Economy.accrue(p, 1000 + 12 * RT.INCOME_TICK_SECONDS + 60, true, RealShared)
			local minutes = 12 * RT.INCOME_TICK_SECONDS / 60
			check(`M15 {label}: 12 ticks pay card x {minutes} min within 1 coin`, math.abs(afterTicks - perMin * minutes) < 1, `{afterTicks} vs {perMin * minutes}`)
			check(`M15 {label}: + 60 s pays card x 1 min within 1 coin`, math.abs(p.coins - afterTicks - perMin) < 1, `{p.coins - afterTicks} vs {perMin}`)
		end
	end)

	table.insert(lines, string.format("SUMMARY %d passed, %d failed", passed, failed))
	return { passed = passed, failed = failed, lines = lines }
end
