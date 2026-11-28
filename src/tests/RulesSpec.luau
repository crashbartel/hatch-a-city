--!strict
-- Pure rule tests. Usage (Edit mode, no services needed):
--   local results = require(RulesSpec)(Shared, Rules)   -- Rules already init-ed with Shared (incl. Tuning, Economy, Shop,
--                                                          CityLevel, Land: themes pass)
--   results = {passed: number, failed: number, lines: {string}}
-- Uses a fake clock, a deterministic rand (Park-Miller, with a "forced" override for rolls) and a counter uid.

return function(Shared: { [string]: any }, Rules: any): { passed: number, failed: number, lines: { string } }
	local Config = Shared.Config
	local Eggs = Shared.Eggs
	local CityLevel = Shared.CityLevel
	local Land = Shared.Land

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

	-- deterministic helpers ---------------------------------------------------------------------
	local seed = 12345
	local forced: number? = nil
	local function rand(): number
		if forced ~= nil then
			return forced
		end
		seed = (seed * 16807) % 2147483647
		return seed / 2147483647
	end
	local uidN = 0
	local function newUid(): string
		uidN += 1
		return "u" .. tostring(uidN)
	end
	local function ctx(now: number, extra: any?): any
		return { now = now, rand = rand, newUid = newUid, extra = extra or { visitTargets = {} } }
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

	-- JSON-like round trip: only strings/numbers/booleans/tables; keys all strings or a 1..n array.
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
			local n, strKeys, intKeys = 0, 0, 0
			for k in v do
				n += 1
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
	local function roundTrip(p: any): any
		local ok, res = pcall(serialCopy, p, "profile")
		check("profile serialisable", ok, res)
		return if ok then res else Rules.deepCopy(p)
	end

	local function act(p: any, action: string, payload: any, now: number, extra: any?): any
		return Rules.apply(p, action, payload, ctx(now, extra))
	end

	-- a failed action must leave the profile deep-equal to before
	local function expectFail(name: string, p: any, action: string, payload: any, now: number, err: string?, extra: any?)
		local before = Rules.deepCopy(p)
		local r = act(p, action, payload, now, extra)
		check(name .. " refused", not r.ok and (err == nil or r.err == err), r.err)
		check(name .. " leaves profile unchanged", deepEqual(before, p))
	end

	local function joyOf(p: any, now: number): number
		return Rules.publicState(p, now).joy.total
	end

	local function stepEvents(r: any): { string }
		local out = {}
		for _, e in (r.result and r.result.events) or {} do
			if e.kind == "tutorial_step" then
				table.insert(out, e.step)
			end
		end
		return out
	end

	-- free-build economy: cradles a City Level grants (3rd / 4th / 5th at Level 2 / 4 / 7), capped by the porch
	local function cradlesGranted(level: number): number
		return math.min(Config.CRADLES_MAX, CityLevel.cradlesAt(level, Config.CRADLES_START))
	end
	-- an old save after load: never fewer cradles than saved, exactly what its City Level grants otherwise, every saved
	-- cradle slot (eggs, timers) identical, the new cradles empty
	local function cradlesKept(saved: any, p: any): boolean
		local want = math.max(saved.cradles.unlocked, cradlesGranted(CityLevel.progress(p.city).level))
		if p.cradles.unlocked ~= want then
			return false
		end
		for i, sl in saved.cradles.slots do
			if not deepEqual(sl, p.cradles.slots[i]) then
				return false
			end
		end
		for i = 1, p.cradles.unlocked do
			if saved.cradles.slots[i] == nil and p.cradles.slots[i] ~= false then
				return false
			end
		end
		return true
	end
	local function count(t: any): number
		local n = 0
		for _ in t do
			n += 1
		end
		return n
	end

	local T0 = 1000000

	local Tuning = Shared.Tuning
	-- M13 B40 (D9): what a paying goal pays right now: max(WISH_REWARD_MIN, WISH_REWARD_MINUTES x income incl. top-up)
	local function goalPay(p: any): number
		return math.max(Tuning.WISH_REWARD_MIN, math.floor(Tuning.WISH_REWARD_MINUTES * Shared.Economy.rateOf(p, Shared)))
	end
	local Shop = Shared.Shop
	local Economy = Shared.Economy
	-- Suburban pass: the shop row keys depend on the lead's Tuning (old Green / Home / Shop or the eight new rows).
	-- CHEAP = the always-stocked cheapest row (Green before, Suburban after); GARDEN / COTTAGE / MARKET = the classic rows
	-- under whichever name Tuning has. Old saves keyed Green / Home / Shop are migrated onto the new names (Shop.migrateKeys).
	local CHEAP = Shop.families(Tuning)[1]
	local CHEAP_EGG = Tuning.SHOP[CHEAP].egg
	local NEW_ROWS = Tuning.SHOP.Suburban ~= nil and Tuning.SHOP.Garden ~= nil and Tuning.SHOP.Cottage ~= nil and Tuning.SHOP.Market ~= nil
	local GARDEN = if Tuning.SHOP.Garden then "Garden" else "Green"
	local COTTAGE = if Tuning.SHOP.Cottage then "Cottage" else "Home"
	local MARKET = if Tuning.SHOP.Market then "Market" else "Shop"
	local function cheapStepsMax(): number
		local d = Tuning.SHOP[CHEAP]
		return if type(d.stepsMax) == "number" and d.stepsMax == d.stepsMax and d.stepsMax >= 0 then math.floor(d.stepsMax) else Tuning.PRICE_STEPS_MAX
	end
	local function cheapStep(): number
		local d = Tuning.SHOP[CHEAP]
		return if type(d.step) == "number" and d.step == d.step and d.step >= 0 then d.step else Tuning.PRICE_STEP
	end
	-- every counter 0 and one key per Tuning row (a new profile / an old save without a shop)
	local function shopZeroed(s: any): boolean
		if type(s) ~= "table" or s.window ~= 0 or type(s.bought) ~= "table" or type(s.count) ~= "table" then
			return false
		end
		for _, f in Shop.families(Tuning) do
			if s.bought[f] ~= 0 or s.count[f] ~= 0 then
				return false
			end
		end
		for _, t in { s.bought, s.count } do
			for _, v in t do
				if v ~= 0 then
					return false
				end
			end
		end
		return true
	end
	-- what a saved shop table must look like after load: the same, with old row keys moved by Shop.migrateKeys
	local function expectedShop(saved: any): any
		local c = { shop = Rules.deepCopy(saved) }
		Shop.migrateKeys(c, Tuning)
		return c.shop
	end
	local function rateOf(p: any): number
		return Economy.ratePerMinute(p.plot.items, Shared.Buildings, Shared.Joy, Tuning)
	end

	-- every egg uid the profile knows about: shelf, cradles, hatched (hatchLog)
	local function eggSet(p: any): { [string]: boolean }
		local out: { [string]: boolean } = {}
		for _, e in p.shelf do
			out[e.eggUid] = true
		end
		for _, sl in p.cradles.slots do
			if sl then
				out[sl.eggUid] = true
			end
		end
		for k in p.hatchLog do
			out[k] = true
		end
		return out
	end
	local function newEggs(before: { [string]: boolean }, p: any): number
		local n = 0
		for k in eggSet(p) do
			if not before[k] then
				n += 1
			end
		end
		return n
	end
	-- unhatched eggs held right now (shelf + cradles)
	local function eggCount(p: any): number
		local n = #p.shelf
		for _, sl in p.cradles.slots do
			if sl then
				n += 1
			end
		end
		return n
	end
	local function countKind(events: { any }, kind: string): number
		local n = 0
		for _, e in events do
			if e.kind == kind then
				n += 1
			end
		end
		return n
	end

	-- runs the whole NEW tutorial (two starters placed APART, earn coins, buy a Sprout, warm it); returns the profile
	-- and the time it finished. Audits every step: a new egg uid may only ever appear through BuyEgg.
	local function runTutorial(log: boolean): (any, number)
		local p = Rules.newProfile(T0)
		local function c(name: string, cond: any, detail: any?)
			if log then
				check(name, cond, detail)
			end
		end
		local freeEggs, boughtEggs = 0, 0
		local function step(action: string, payload: any, now: number): any
			local before = eggSet(p)
			local r = act(p, action, payload, now)
			local n = newEggs(before, p)
			if action == "BuyEgg" then
				boughtEggs += n
			else
				freeEggs += n
			end
			return r
		end
		local function tick(now: number)
			local before = eggSet(p)
			Rules.catchUp(p, now, ctx(now))
			freeEggs += newEggs(before, p)
		end
		c("new profile: cradle 1 ready starter_cozy", p.cradles.slots[1].eggType == "starter_cozy" and p.cradles.slots[1].readyAt == T0)
		-- M13 B40 (D7): the second starter is the Corner Bakery (starter_market), ready after its hatchSeconds (25)
		local MARKET_S = Eggs.types.starter_market.hatchSeconds
		local REWARD = Tuning.TUTORIAL_REWARD
		c("new profile: cradle 2 starter_market ready at +hatchSeconds (25)", p.cradles.slots[2].eggType == "starter_market"
			and p.cradles.slots[2].readyAt == T0 + MARKET_S and MARKET_S == 25)
		c("new profile: rebirths 0, decorLikes marker, no top-up", p.rebirths == 0 and p.migrations.decorLikes == true and p.incomeLegacy == nil)
		c("new profile: exactly two eggs, the two starters, shelf empty", eggCount(p) == 2 and #p.shelf == 0 and count(eggSet(p)) == 2)
		c("new profile: coins 0, lifetime 0, incomeAt now, starterGranted", p.coins == 0 and p.lifetimeCoins == 0 and p.incomeAt == T0
			and p.starterGranted == true)
		c("new profile: shop zeroed (one 0 per Tuning row)", shopZeroed(p.shop))
		c("new profile: wish board empty during tutorial", #p.wishes.Home.list == 0 and #p.wishes.Green.list == 0 and #p.wishes.Shop.list == 0)

		local r = step("Hatch", { cradle = 1 }, T0)
		c("tutorial: hatch cottage", r.ok and r.result.buildingId == "cozy_cottage" and r.result.stampsAdded == 0, r.err)
		c("tutorial: step place_cottage", p.tutorial.step == "place_cottage", p.tutorial.step)
		if log then
			expectFail("tutorial: bakery egg hatch before 25 s", p, "Hatch", { cradle = 2 }, T0 + 10, "not_ready")
		end
		-- M13 B40 (D8): every tutorial_reward event seen along the way, by step
		local rewards: { [string]: number } = {}
		local function noteRewards(res: any)
			for _, e in (res and res.result and res.result.events) or {} do
				if e.kind == "tutorial_reward" then
					rewards[e.step] = (rewards[e.step] or 0) + e.coins
				end
			end
		end
		r = step("Place", { kind = "building", id = "cozy_cottage", x = 1, z = 1, r = 0 }, T0 + 12)
		noteRewards(r)
		c("tutorial: place cottage", r.ok and p.tutorial.step == "hatch_tree", p.tutorial.step)
		c("tutorial: nothing earned before anything stood but the place_cottage reward (M13 D8), saved", p.coins == REWARD.place_cottage
			and rewards.place_cottage == REWARD.place_cottage and r.grant == true, p.coins)
		r = step("Hatch", { cradle = 2 }, T0 + MARKET_S)
		c("tutorial: the bakery egg hatches the Corner Bakery at 25 s", r.ok and r.result.buildingId == "corner_bakery" and r.result.stampsAdded == 0, r.err)
		c("tutorial: step place_tree (met by the bakery)", p.tutorial.step == "place_tree", p.tutorial.step)
		-- the bakery goes far from the cottage: the tutorial must not need adjacency, a wish, decor or the Mayor
		r = step("Place", { kind = "building", id = "corner_bakery", x = 6, z = 6, r = 0 }, T0 + 30)
		noteRewards(r)
		c("tutorial: place bakery apart (Neighbor Likes 0)", r.ok and joyOf(p, T0 + 30) == 0, joyOf(p, T0 + 30))
		local lvEvents = 0
		for _, e in (r.result and r.result.events) or {} do
			if e.kind == "city_level" and e.level == 2 then
				lvEvents += 1
			end
		end
		c("tutorial: the two starters placed -> City Level 2 (one city_level event, saved)", lvEvents == 1 and Rules.cityScore(p) == 2
			and r.grant == true, Rules.cityScore(p))
		local placed = REWARD.place_cottage + 3 + REWARD.place_tree
		c("tutorial: the cottage earned 18 s x 10/min = 3 coins before the bakery went down, + the two place rewards", p.coins == placed
			and p.lifetimeCoins == placed and rewards.place_tree == REWARD.place_tree, p.coins)
		c("tutorial: two starters apart earn 20/min", rateOf(p) == 2 * Tuning.INCOME_PER_MIN.Common, rateOf(p))
		local price = Shop.price(CHEAP, 0, Tuning)
		local t = T0 + 30
		while p.tutorial.step == "earn_coins" and t < T0 + 900 do
			t += Tuning.INCOME_TICK_SECONDS
			tick(t)
		end
		c("tutorial: wallet reaches the cheapest price -> buy_egg", p.tutorial.step == "buy_egg" and p.coins >= price, p.coins)
		-- M13 B40: the rewards may already cover the cheapest price (earn_coins then ends at the Place itself)
		local ideal = math.max(0, (price - placed) * 60 / rateOf(p))
		c("tutorial: earn_coins lasted (price - coins in hand) at 20/min, to the next tick (0 when the rewards cover it)", t - (T0 + 30) >= ideal
			and t - (T0 + 30) < ideal + Tuning.INCOME_TICK_SECONDS + 0.001, t - (T0 + 30))
		c("tutorial: the 3rd cradle came with City Level 2 (both starters placed)", p.cradles.unlocked == 3 and p.cradles.slots[3] == false, p.cradles.unlocked)
		c("tutorial: still no wishes before done", #p.wishes.Home.list == 0 and #p.wishes.Green.list == 0 and #p.wishes.Shop.list == 0)
		local coinsBefore, lifeBefore = p.coins, p.lifetimeCoins
		r = step("BuyEgg", { family = CHEAP, price = price }, t)
		noteRewards(r)
		c("tutorial: buy the cheapest egg (" .. CHEAP_EGG .. ") with earned coins, + the buy_egg reward", r.ok and r.grant == true and r.result.eggType == CHEAP_EGG
			and r.result.price == price and #p.shelf == 1 and p.coins == coinsBefore - price + REWARD.buy_egg, r.err)
		c("tutorial: spending never lowers lifetimeCoins (the reward adds to it)", p.lifetimeCoins == lifeBefore + REWARD.buy_egg)
		c("tutorial: step warm_egg", p.tutorial.step == "warm_egg", p.tutorial.step)
		r = step("LoadCradle", { cradle = 1, eggUid = p.shelf[1].eggUid }, t + 1)
		c("tutorial: load the bought egg, its first-egg time", r.ok and p.cradles.slots[1].readyAt == t + 1 + Eggs.hatchSeconds(CHEAP_EGG, false), r.err)
		c("tutorial: done", p.tutorial.done == true and p.tutorial.step == "done", p.tutorial.step)
		local filled, kindsOk = true, true
		for _, fam in { "Home", "Green", "Shop" } do
			local slot = p.wishes[fam]
			filled = filled and #slot.list == 1 and slot.nextRefillAt == t + 1 + Config.WISH_REFILL_SECONDS
			for _, w in slot.list do
				kindsOk = kindsOk and (w.kind == "neighbor" or w.kind == "place_more" or w.kind == "pair" or w.kind == "city_level")
			end
		end
		c("tutorial: board fills to one wish per family, timers running", filled)
		c("tutorial: new goals are city goals only (never joy / decor / visit)", kindsOk)
		c("tutorial: starters gave 0 stamps", p.stamps.Home == 0 and p.stamps.Green == 0 and p.stamps.Shop == 0)
		c("tutorial: no free egg anywhere along the way, exactly one bought", freeEggs == 0 and boughtEggs == 1, `{freeEggs} {boughtEggs}`)
		local three = 0
		for _, v in rewards do
			three += 1
			c("tutorial: a reward event carries its step's Tuning amount", v == REWARD.place_cottage or v == REWARD.place_tree or v == REWARD.buy_egg, v)
		end
		c("tutorial: the three rewards arrived once each (M13 D8)", three == 3 and rewards.place_cottage == REWARD.place_cottage
			and rewards.place_tree == REWARD.place_tree and rewards.buy_egg == REWARD.buy_egg, three)
		return p, t + 1
	end

	-- The pre-economy post-tutorial city (Tree-Cottage-Bakery in a row, Charm 4, flowerbed by the cottage, a Fruit Stand
	-- in storage, cradles empty,
	-- one wish per family with timers at doneAt + 1800, no random egg loaded yet), as a profile in the current schema.
	-- The rule sections that are not about onboarding start from it.
	local function baseCity(): (any, number)
		local doneAt = T0 + 120
		local p = Rules.newProfile(T0)
		p.cradles.slots = { false, false, false }
		p.plot.items = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "corner_bakery", x = 4, z = 4, r = 0 } }
		p.plot.decor = { { id = "flowerbed", x = 3, z = 5, r = 0 } }
		-- a Fruit Stand waiting in storage keeps neighbor / joy wishes doable (Tree-Cottage-Bakery alone already meets
		-- every Like, and wishes no longer fall back to an always-doable visit wish)
		p.storage = { fruit_stand = 1 }
		p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, fruit_stand = true }
		p.hatchLog = {
			starter_cozy_1 = { id = "cozy_cottage", wasOwned = false, stamps = 0, n = 1 },
			starter_sprout_1 = { id = "oak_tree", wasOwned = false, stamps = 0, n = 2 },
		}
		p.tutorial = { step = "done", done = true }
		for _, fam in { "Home", "Green", "Shop" } do
			p.wishes[fam] = { list = { { uid = "base_" .. fam, kind = "joy", params = { joy = 99 } } }, nextRefillAt = doneAt + Config.WISH_REFILL_SECONDS }
		end
		p.incomeAt = doneAt
		p.lastSeen = doneAt
		p.city = CityLevel.backfill(p, Shared) -- themes pass: City Level consistent with the hand-built city (70 XP, level 2)
		return p, doneAt
	end

	-- 1a. M10 A22: a goal slot whose refill found nothing doable retries every WISH_RETRY_SECONDS, never waits a whole
	-- WISH_REFILL_SECONDS while a goal is doable. Starters SIDE BY SIDE (the coached layout; runTutorial above places them
	-- apart and still expects 3 goals at `done` with the 1800 s timer: the control case, unchanged).
	do
		local RETRY, REFILL = Config.WISH_RETRY_SECONDS, Config.WISH_REFILL_SECONDS
		check("A22: retry 60 s, refill still 1800 s", RETRY == 60 and REFILL == 1800, RETRY)
		local FAMS = { "Home", "Green", "Shop" }
		local function goals(p: any): number
			local n = 0
			for _, fam in FAMS do
				n += #p.wishes[fam].list
			end
			return n
		end
		-- could Wishes.generate fill this slot right now (same view fields Rules.view gives generate)
		local function doable(p: any, fam: string): boolean
			local v = { items = p.plot.items, decor = p.plot.decor, storage = p.storage, city = p.city,
				cells = Land.cells(Land.level(p, Tuning), Tuning) }
			return Shared.Wishes.generate(fam, v, function(): number
				return 0.5
			end) ~= nil
		end
		local p = Rules.newProfile(T0)
		act(p, "Hatch", { cradle = 1 }, T0)
		act(p, "Place", { kind = "building", id = "cozy_cottage", x = 1, z = 1, r = 0 }, T0 + 12)
		act(p, "Hatch", { cradle = 2 }, T0 + 25)
		act(p, "Place", { kind = "building", id = "corner_bakery", x = 2, z = 1, r = 0 }, T0 + 30) -- M13 B40 (D7): the 2nd starter
		local t = T0 + 30
		while p.tutorial.step == "earn_coins" and t < T0 + 900 do
			t += Tuning.INCOME_TICK_SECONDS
			Rules.catchUp(p, t, ctx(t))
		end
		act(p, "BuyEgg", { family = CHEAP, price = Shop.price(CHEAP, 0, Tuning) }, t)
		local doneAt = t + 1
		act(p, "LoadCradle", { cradle = 1, eggUid = p.shelf[1].eggUid }, doneAt)
		local retrying = true
		for _, fam in FAMS do
			retrying = retrying and p.wishes[fam].nextRefillAt == doneAt + RETRY
		end
		check("A22: side by side -> done, board empty (nothing doable), every slot retries in RETRY s", p.tutorial.done == true
			and goals(p) == 0 and retrying, goals(p))
		-- 10 minutes of 5 s catch-ups. The bought egg hatches when ready; its building waits in storage RETRY + 10 s (a
		-- shorter wait can end before the retry fires, and then nothing is doable: lead, M10), then goes
		-- next to the oak. Track, per slot, the longest run of ticks with no goal while generate could have made one.
		local eggs0, maxEggs = eggCount(p), eggCount(p)
		local readyAt = p.cradles.slots[1].readyAt
		local hatchedAt: number?, firstGoalAt: number?, bid: any = nil, nil, nil
		local placeTried = false
		local stretch: { [string]: number }, worst = { Home = 0, Green = 0, Shop = 0 }, 0
		local now = doneAt
		while now < doneAt + 600 do
			now += Tuning.INCOME_TICK_SECONDS
			Rules.catchUp(p, now, ctx(now))
			if hatchedAt == nil and now >= readyAt then
				local r = act(p, "Hatch", { cradle = 1 }, now)
				hatchedAt, bid = now, r.ok and r.result.buildingId
				check("A22: the bought egg hatches", r.ok, r.err)
			elseif hatchedAt ~= nil and not placeTried and now >= hatchedAt + RETRY + 10 then
				local r = act(p, "Place", { kind = "building", id = bid, x = 3, z = 1, r = 0 }, now)
				placeTried = true
				check("A22: its building placed next to the oak", r.ok, r.err)
			end
			if firstGoalAt == nil and goals(p) > 0 then
				firstGoalAt = now
			end
			for _, fam in FAMS do
				if #p.wishes[fam].list == 0 and doable(p, fam) then
					stretch[fam] += Tuning.INCOME_TICK_SECONDS
					worst = math.max(worst, stretch[fam])
				else
					stretch[fam] = 0
				end
			end
			maxEggs = math.max(maxEggs, eggCount(p))
		end
		check("A22: a goal appears within RETRY + 5 s of the hatch", hatchedAt ~= nil and firstGoalAt ~= nil
			and (firstGoalAt :: number) - (hatchedAt :: number) <= RETRY + Tuning.INCOME_TICK_SECONDS, firstGoalAt)
		check("A22: no slot sat empty while a goal was doable for more than RETRY + 5 s (10 min of ticks)",
			worst <= RETRY + Tuning.INCOME_TICK_SECONDS, worst)
		check("A22: retries never make an egg", maxEggs <= eggs0 and #p.shelf == 0, maxEggs)
		-- a claimed slot keeps the 1800 s cadence, the reward is the table's, and a claim pays coins only
		p.wishes.Green.list = { { uid = "a22_a", kind = "place_more", params = { count = 1, target = 1 } },
			{ uid = "a22_b", kind = "place_more", params = { count = 1, target = 1 } } }
		p.wishes.Green.nextRefillAt = 0
		local coins, eggs, pay = p.coins, eggCount(p), goalPay(p)
		local r = act(p, "ClaimWish", { family = "Green", uid = "a22_a" }, now)
		check("A22: claim pays the goal reward (M13 D9), no egg", r.ok and p.coins == coins + pay
			and eggCount(p) == eggs, r.err)
		check("A22: a claim from a full slot restarts the 1800 s refill (unchanged)", p.wishes.Green.nextRefillAt == now + REFILL,
			p.wishes.Green.nextRefillAt)
		Rules.catchUp(p, now + REFILL - 1, ctx(now + REFILL - 1))
		check("A22: no early refill after a claim", #p.wishes.Green.list == 1 and p.wishes.Green.nextRefillAt == now + REFILL,
			#p.wishes.Green.list)
	end

	-- 1. tutorial + Joy checks ---------------------------------------------------------------------
	do
		runTutorial(true)
		local p, now = baseCity()
		-- M13 B40 (D5): the oak is a decoration (no Likes): cottage and bakery 1 star each (was 4)
		check("base city: Tree-Cottage-Bakery Joy 2", joyOf(p, now) == 2, joyOf(p, now))
		-- rearrange into Cottage-Tree-Bakery: cottage (3,4)->(1,4), tree (2,4)->(3,4), cottage (1,4)->(2,4)
		local ok = act(p, "Move", { fromX = 3, fromZ = 4, x = 1, z = 4 }, now).ok
		ok = ok and act(p, "Move", { fromX = 2, fromZ = 4, x = 3, z = 4 }, now).ok
		ok = ok and act(p, "Move", { fromX = 1, fromZ = 4, x = 2, z = 4 }, now).ok
		check("Cottage-Tree-Bakery moves ok", ok)
		check("Cottage-Tree-Bakery Joy 0 (M13 D5: the oak between them likes and is liked by nobody)", joyOf(p, now) == 0, joyOf(p, now))
		local st = Rules.publicState(p, now)
		check("publicState has no hatchLog", st.hatchLog == nil)
		check("publicState odds present", st.odds.sprout ~= nil and #st.odds.sprout == 5)
		local fresh = Rules.publicState(Rules.newProfile(T0), T0)
		check("publicState cradle family for starters", fresh.cradles.slots[1].family == "Home" and fresh.cradles.slots[2].family == "Shop"
			and fresh.cradles.slots[3] == false)
	end

	-- 2. double Hatch ---------------------------------------------------------------------------
	do
		local p = Rules.newProfile(T0)
		local r1 = act(p, "Hatch", { cradle = 1, eggUid = "starter_cozy_1" }, T0)
		check("double hatch: first ok", r1.ok and r1.result["repeat"] == false)
		local r2 = act(p, "Hatch", { cradle = 1, eggUid = "starter_cozy_1" }, T0)
		check("double hatch: repeat returns same building", r2.ok and r2.result["repeat"] == true and r2.result.buildingId == "cozy_cottage")
		check("double hatch: granted once", p.storage.cozy_cottage == 1)
		expectFail("double hatch: no eggUid, empty cradle", p, "Hatch", { cradle = 1 }, T0, "no_egg")
		expectFail("double hatch: unknown eggUid", p, "Hatch", { cradle = 1, eggUid = "nope" }, T0, "no_egg")
		expectFail("hatch: bad cradle", p, "Hatch", { cradle = 3 }, T0, "bad_cradle")
		expectFail("hatch: NaN cradle", p, "Hatch", { cradle = 0 / 0 }, T0, "bad_cradle")
	end

	-- 3. reconnect with an egg loaded before leaving ------------------------------------------------
	do
		local p, now = baseCity()
		table.insert(p.shelf, { eggUid = "r1", eggType = "sprout" })
		local r = act(p, "LoadCradle", { cradle = 1, eggUid = "r1" }, now)
		check("reconnect: egg loaded", r.ok and p.cradles.slots[1].readyAt == now + Config.FIRST_RANDOM_HATCH_SECONDS, r.err)
		local q = roundTrip(p)
		check("reconnect: round trip deep-equal", deepEqual(p, q))
		local later = now + 3600
		Rules.catchUp(q, later, ctx(later))
		check("reconnect: egg still in cradle and ready", q.cradles.slots[1] and q.cradles.slots[1].readyAt <= later)
		local before = q.storage.oak_tree or 0
		forced = 0.15
		r = act(q, "Hatch", { cradle = 1, eggUid = "r1" }, later)
		forced = nil
		check("reconnect: hatch works", r.ok and r.result["repeat"] == false and r.result.buildingId == "oak_tree", r.err)
		local q2 = roundTrip(q)
		r = act(q2, "Hatch", { cradle = 1, eggUid = "r1" }, later + 5)
		check("reconnect: repeat after second reconnect is a repeat", r.ok and r.result["repeat"] == true)
		check("reconnect: hatched exactly once", (q2.storage.oak_tree or 0) == before + 1, q2.storage.oak_tree)
		local q3 = roundTrip(Rules.newProfile(T0))
		check("new profile serialisable", q3 ~= nil)
	end

	-- 4. wish refill maths --------------------------------------------------------------------------
	do
		local p, doneAt = baseCity()
		local cap = Config.WISH_SLOT_CAP
		check("refill: cap is 2", cap == 2)
		local function at(base: any, offset: number): any
			local q = Rules.deepCopy(base)
			Rules.catchUp(q, doneAt + offset, ctx(doneAt + offset))
			return q
		end
		-- one wish in each slot, timer at doneAt + 1800
		local expect = { [0] = 1, [1799] = 1, [1800] = 2, [5400] = 2, [8 * 3600] = 2 }
		for off, n in expect do
			local q = at(p, off)
			check(`refill from 1 wish @{off}s -> {n}`, #q.wishes.Green.list == n, #q.wishes.Green.list)
			if n == cap then
				check(`refill timer stopped at cap @{off}s`, q.wishes.Green.nextRefillAt == 0)
			end
		end
		-- empty slot whose timer started at doneAt (as if claimed from cap at doneAt)
		local e = Rules.deepCopy(p)
		e.wishes.Shop.list = {}
		e.wishes.Shop.nextRefillAt = doneAt + 1800
		local expectE = { [0] = 0, [1799] = 0, [1800] = 1, [5400] = 2, [8 * 3600] = 2 }
		for off, n in expectE do
			local q = at(e, off)
			check(`refill from empty @{off}s -> {n}`, #q.wishes.Shop.list == n, #q.wishes.Shop.list)
		end
		local q = at(e, 1800)
		check("refill: timer advances one interval", q.wishes.Shop.nextRefillAt == doneAt + 3600, q.wishes.Shop.nextRefillAt)
		Rules.catchUp(q, doneAt + 3599, ctx(doneAt + 3599))
		check("refill: still 1 at 3599 s", #q.wishes.Shop.list == 1)
		Rules.catchUp(q, doneAt + 3600, ctx(doneAt + 3600))
		check("refill: 2 at 3600 s, timer stopped", #q.wishes.Shop.list == 2 and q.wishes.Shop.nextRefillAt == 0)
		local uids: { [string]: boolean } = {}
		local unique = true
		for _, w in q.wishes.Shop.list do
			unique = unique and type(w.uid) == "string" and not uids[w.uid]
			uids[w.uid] = true
		end
		check("refill: wishes have unique uids", unique)
		-- no generation while the tutorial is not done
		local t = Rules.newProfile(T0)
		Rules.catchUp(t, T0 + 8 * 3600, ctx(T0 + 8 * 3600))
		check("refill: none during tutorial", #t.wishes.Home.list == 0 and #t.wishes.Green.list == 0 and #t.wishes.Shop.list == 0)
	end

	-- 5. ClaimWish: coins (never an egg), double claim, timer restart, wallet cap -------------------------
	do
		local p, now = baseCity()
		local eggsBefore = eggSet(p)
		-- fixture: a satisfied joy wish so the Home slot is at cap
		table.insert(p.wishes.Home.list, { uid = "jw", kind = "joy", params = { joy = 1 } })
		check("claim: slot at cap", #p.wishes.Home.list == 2)
		local shelfBefore, coinsBefore, lifeBefore = #p.shelf, p.coins, p.lifetimeCoins
		local joyReward = goalPay(p) -- M13 B40 (D9): was Tuning.WISH_COIN_REWARD.joy
		local r = act(p, "ClaimWish", { family = "Home", uid = "jw" }, now + 10)
		check("claim: pays the joy coin reward, no egg", r.ok and r.grant == true and r.result.coinsAdded == joyReward and r.result.eggUid == nil
			and p.coins == coinsBefore + joyReward and #p.shelf == shelfBefore, r.err)
		check("claim: coins count toward lifetime", p.lifetimeCoins == lifeBefore + joyReward)
		check("claim: refill timer starts when slot was at cap", p.wishes.Home.nextRefillAt == now + 10 + Config.WISH_REFILL_SECONDS)
		expectFail("claim: second claim of same uid", p, "ClaimWish", { family = "Home", uid = "jw" }, now + 11, "no_wish")
		check("claim: paid once", p.coins == coinsBefore + joyReward)

		-- a full shelf no longer blocks a claim: wishes never pay eggs
		table.insert(p.wishes.Green.list, { uid = "jw2", kind = "neighbor", params = { building = "oak_tree", family = "Home" } })
		while #p.shelf < Config.SHELF_CAP do
			table.insert(p.shelf, { eggUid = "fill" .. #p.shelf, eggType = "cozy" })
		end
		local c2, pay2 = p.coins, goalPay(p)
		r = act(p, "ClaimWish", { family = "Green", uid = "jw2" }, now + 12)
		check("claim: full shelf still claims, pays the goal reward", r.ok and p.coins == c2 + pay2
			and #p.shelf == Config.SHELF_CAP, r.err)
		expectFail("claim: bad family", p, "ClaimWish", { family = "Nope", uid = "jw2" }, now + 12, "bad_wish")
		-- an old decor wish (pre-economy save) stays claimable: the base city has a flowerbed by the cottage
		table.insert(p.wishes.Shop.list, { uid = "dw", kind = "decor", params = { decor = "flowerbed", count = 1, building = "cozy_cottage" }, visitsAt = 0 })
		local pay3 = goalPay(p)
		r = act(p, "ClaimWish", { family = "Shop", uid = "dw" }, now + 13)
		check("claim: old decor wish pays the goal reward", r.ok and r.result.coinsAdded == pay3, r.err)
		-- an old visit wish can never be met any more (no waves); migrate replaces those on load
		table.insert(p.wishes.Shop.list, { uid = "vw", kind = "visit", params = { target = "any" }, visitsAt = 0 })
		expectFail("claim: old visit wish is never satisfied", p, "ClaimWish", { family = "Shop", uid = "vw" }, now + 14, "not_satisfied")
		check("actions: VisitWave is gone", table.find(Rules.ACTIONS, "VisitWave") == nil)
		expectFail("VisitWave refused as an unknown action", p, "VisitWave", { target = 424242 }, now + 14, "bad_action")
		-- M13 B40 (D3): no wallet cap: a claim on a wallet past 999,999 pays in full, lifetime counts it
		p.wishes.Shop.list = { { uid = "cw", kind = "joy", params = { joy = 1 } } }
		p.coins = 999999 - 5
		local life, pay4 = p.lifetimeCoins, goalPay(p)
		r = act(p, "ClaimWish", { family = "Shop", uid = "cw" }, now + 15)
		check("claim: no wallet cap (M13 D3)", r.ok and p.coins == 999994 + pay4 and r.result.coinsAdded == pay4 and p.lifetimeCoins == life + pay4, p.coins)
		check("claim: no claim ever created an egg", newEggs(eggsBefore, p) == Config.SHELF_CAP) -- only the hand-added shelf fill
	end

	-- 6. Place / Move / Store validation ---------------------------------------------------------------
	do
		local p, now = baseCity()
		p.storage.fruit_stand = 1
		local function place(x: any, z: any, r: any, id: string?): any
			return { kind = "building", id = id or "fruit_stand", x = x, z = z, r = r }
		end
		-- M14 P1: level 1 is x -1..8, z -2..7: the first cells outside are x 9 and z -3 (were 8 and -1)
		expectFail("place: x out of bounds (9)", p, "Place", place(9, 0, 0), now, "out_of_bounds")
		expectFail("place: z out of bounds (-3)", p, "Place", place(0, -3, 0), now, "out_of_bounds")
		expectFail("place: NaN", p, "Place", place(0 / 0, 0, 0), now, "bad_cell")
		expectFail("place: fractional", p, "Place", place(1.5, 0, 0), now, "bad_cell")
		expectFail("place: string coordinate", p, "Place", place("1", 0, 0), now, "bad_cell")
		expectFail("place: rotation 4", p, "Place", place(0, 0, 4), now, "bad_cell")
		expectFail("place: occupied by building", p, "Place", place(3, 4, 0), now, "occupied")
		expectFail("place: occupied by decor", p, "Place", place(3, 5, 0), now, "occupied")
		expectFail("place: not in storage", p, "Place", place(0, 0, 0, "lily_pond"), now, "not_in_storage")
		expectFail("place: unknown id", p, "Place", place(0, 0, 0, "castle"), now, "bad_id")
		expectFail("place: bad kind", p, "Place", { kind = "rocket", id = "fruit_stand", x = 0, z = 0 }, now, "bad_kind")
		expectFail("place: unknown decor", p, "Place", { kind = "decor", id = "fountain", x = 0, z = 0 }, now, "bad_id")
		local r = act(p, "Place", place(0, 0, 1), now)
		check("place: valid placement", r.ok and p.storage.fruit_stand == nil, r.err)
		expectFail("place: storage now empty", p, "Place", place(1, 0, 0), now, "not_in_storage")

		-- moves are free and unlimited (buildings and decor)
		local stampsBefore = Rules.deepCopy(p.stamps)
		local allOk = true
		for i = 1, 50 do
			local from, to = if i % 2 == 1 then 0 else 7, if i % 2 == 1 then 7 else 0
			allOk = allOk and act(p, "Move", { fromX = from, fromZ = 0, x = to, z = 0, r = i % 4 }, now + i).ok
		end
		check("move: 50 building moves all ok", allOk)
		check("move: costs nothing", deepEqual(stampsBefore, p.stamps) and p.storage.fruit_stand == nil)
		check("move: decor moves", act(p, "Move", { fromX = 3, fromZ = 5, x = 3, z = 6 }, now).ok and p.plot.decor[1].z == 6)
		expectFail("move: onto occupied", p, "Move", { fromX = 3, fromZ = 6, x = 3, z = 4 }, now, "occupied")
		expectFail("move: from empty cell", p, "Move", { fromX = 6, fromZ = 6, x = 5, z = 5 }, now, "nothing_there")
		expectFail("move: out of bounds", p, "Move", { fromX = 3, fromZ = 6, x = 3, z = 8 }, now, "out_of_bounds")
		check("move: rotate in place", act(p, "Move", { fromX = 0, fromZ = 0, x = 0, z = 0, r = 3 }, now).ok)

		-- store
		r = act(p, "Store", { x = 0, z = 0 }, now)
		check("store: building returns to storage", r.ok and p.storage.fruit_stand == 1)
		r = act(p, "Store", { x = 3, z = 6 }, now)
		check("store: decor removed", r.ok and #p.plot.decor == 0)
		expectFail("store: empty cell", p, "Store", { x = 0, z = 0 }, now, "nothing_there")

		-- decor cap 40 (themes pass: decor must be owned; enough copies for 40 + one more bench)
		p.decorOwned = { hedge = 24, bench = 9, path = 8 }
		local placedOk = true
		local n = 0
		for x = 0, 7 do
			for z = 0, 2 do
				if n < 40 then
					placedOk = placedOk and act(p, "Place", { kind = "decor", id = "hedge", x = x, z = z }, now).ok
					n += 1
				end
			end
		end
		for x = 0, 7 do
			if n < 40 then
				placedOk = placedOk and act(p, "Place", { kind = "decor", id = "bench", x = x, z = 7 }, now).ok
				n += 1
			end
		end
		for x = 5, 7 do
			for z = 4, 6 do
				if n < 40 then
					placedOk = placedOk and act(p, "Place", { kind = "decor", id = "path", x = x, z = z }, now).ok
					n += 1
				end
			end
		end
		check("decor: 40 pieces placed", placedOk and #p.plot.decor == 40, #p.plot.decor)
		expectFail("decor: 41st refused", p, "Place", { kind = "decor", id = "bench", x = 0, z = 6 }, now, "decor_full")
	end

	-- 7. the 3rd cradle comes from City Level with commons only (Maple Lane unlocks nothing any more) -------------
	do
		local p = Rules.newProfile(T0)
		p.cradles.slots = { false, false, false }
		p.storage = { cozy_cottage = 2, brick_rowhouse = 2, oak_tree = 2, flower_garden = 1, corner_bakery = 1, fruit_stand = 1 }
		-- G H S / H G H / S H G  (Neighbor Likes 23; also Maple Lane's old condition)
		local layout = {
			{ "oak_tree", 2, 2 }, { "cozy_cottage", 3, 2 }, { "corner_bakery", 4, 2 },
			{ "brick_rowhouse", 2, 3 }, { "flower_garden", 3, 3 }, { "cozy_cottage", 4, 3 },
			{ "fruit_stand", 2, 4 }, { "brick_rowhouse", 3, 4 }, { "oak_tree", 4, 4 },
		}
		local cradleUnlocks, mapleEvents, levelEvents = 0, 0, 0
		local function countEvents(r: any)
			for _, e in (r.result and r.result.events) or {} do
				if e.kind == "maple_lane" then
					mapleEvents += 1
				elseif e.kind == "city_level" then
					levelEvents += 1
					for _, u in e.unlocks or {} do
						if u == "cradle_3" then
							cradleUnlocks += 1
						end
					end
				end
			end
		end
		local unlockedAt: number? = nil
		for i, l in layout do
			local r = act(p, "Place", { kind = "building", id = l[1], x = l[2], z = l[3], r = 0 }, T0)
			check("city3: place " .. l[1], r.ok, r.err)
			countEvents(r)
			if unlockedAt == nil and p.cradles.unlocked == 3 then
				unlockedAt = i
			end
		end
		check("city3: Neighbor Likes 8 with commons (M13 D5: oaks give / get none; was 23)", joyOf(p, T0) == 8, joyOf(p, T0))
		check("city3: City Level 3 from nine commons (six distinct), 3 cradles", Rules.cityScore(p) == 3 and p.cradles.unlocked == 3
			and p.cradles.slots[3] == false, Rules.cityScore(p))
		check("city3: the 3rd cradle unlocked at the 2nd building (City Level 2, free-build economy)", unlockedAt == 2, unlockedAt)
		check("city3: levels 2 and 3 announced once each, cradle_3 once", levelEvents == 2 and cradleUnlocks == 1, `{levelEvents} {cradleUnlocks}`)
		check("city3: Maple Lane is not awarded any more (goal flag untouched, no event)", mapleEvents == 0 and p.goals.mapleLane == false)
		local xp = p.city.xp
		for i = 1, 3 do
			countEvents(act(p, "Store", { x = 3, z = 2 }, T0 + i))
			countEvents(act(p, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = 2, r = 0 }, T0 + i))
		end
		countEvents(act(p, "Move", { fromX = 2, fromZ = 2, x = 7, z = 7 }, T0 + 9))
		countEvents(act(p, "Move", { fromX = 7, fromZ = 7, x = 2, z = 2 }, T0 + 9))
		check("city3: store / re-place / move: no XP, no new level event", p.city.xp == xp and levelEvents == 2 and cradleUnlocks == 1, p.city.xp)
		check("city3: never revoked", (function()
			for _, it in table.clone(p.plot.items) do
				act(p, "Store", { x = it.x, z = it.z }, T0 + 20)
			end
			return #p.plot.items == 0 and p.cradles.unlocked == 3 and Rules.cityScore(p) == 3 and p.city.xp == xp
		end)())
		table.insert(p.shelf, { eggUid = "m1", eggType = "cozy" })
		check("city3: third cradle usable", act(p, "LoadCradle", { cradle = 3, eggUid = "m1" }, T0 + 21).ok)
	end

	-- 8. Blueprint ---------------------------------------------------------------------------------
	do
		local function grind(rolls: { number }, label: string)
			local p, now = baseCity()
			local hatches = 0
			local availabilityRight = true
			local i = 0
			while (p.stamps.Green or 0) < Config.BLUEPRINT_COST and hatches < 40 do
				local canNow = act(Rules.deepCopy(p), "BlueprintPick", { family = "Green", id = "rainbow_fountain" }, now).ok
				availabilityRight = availabilityRight and canNow == false
				i += 1
				local uid = "bp" .. i
				table.insert(p.shelf, { eggUid = uid, eggType = "sprout" })
				act(p, "LoadCradle", { cradle = 1, eggUid = uid }, now)
				now = p.cradles.slots[1].readyAt
				forced = rolls[math.min(i, #rolls)]
				local r = act(p, "Hatch", { cradle = 1, eggUid = uid }, now)
				forced = nil
				if r.ok then
					hatches += 1
				end
			end
			check(`blueprint ({label}): pick unavailable below 24`, availabilityRight)
			check(`blueprint ({label}): reached 24 stamps`, p.stamps.Green >= 24, p.stamps.Green)
			local stamps = p.stamps.Green
			expectFail(`blueprint ({label}): wrong family`, p, "BlueprintPick", { family = "Green", id = "grand_market_hall" }, now, "bad_pick")
			local r = act(p, "BlueprintPick", { family = "Green", id = "rainbow_fountain" }, now)
			check(`blueprint ({label}): pick the rare`, r.ok and p.storage.rainbow_fountain == 1 and p.owned.rainbow_fountain == true, r.err)
			check(`blueprint ({label}): spends 24`, p.stamps.Green == stamps - 24, p.stamps.Green)
			return hatches
		end
		-- every roll an oak (already owned from the tutorial): +2 each
		local h1 = grind({ 0.15 }, "all duplicates")
		check("blueprint: all duplicates needs 12 hatches", h1 == 12, h1)
		-- slowest: three new commons/uncommons first (+1 each), then duplicates (+2)
		local h2 = grind({ 0.45, 0.68, 0.84, 0.15 }, "worst case")
		check("blueprint: worst case needs 14 hatches", h2 == 14, h2)
		local p = Rules.newProfile(T0)
		expectFail("blueprint: no stamps", p, "BlueprintPick", { family = "Green", id = "oak_tree" }, T0, "not_enough_stamps")
	end

	-- 9. first random egg 60 s: exactly one egg per family -------------------------------------------
	do
		local p, now = baseCity()
		table.insert(p.shelf, { eggUid = "s1", eggType = "sprout" })
		table.insert(p.shelf, { eggUid = "s2", eggType = "sprout" })
		act(p, "LoadCradle", { cradle = 1, eggUid = "s1" }, now)
		act(p, "LoadCradle", { cradle = 2, eggUid = "s2" }, now)
		check("first random: first sprout 60 s", p.cradles.slots[1].readyAt == now + 60, p.cradles.slots[1].readyAt - now)
		check("first random: second sprout loaded back to back gets 300 s",
			p.cradles.slots[2].readyAt == now + Eggs.types.sprout.hatchSeconds, p.cradles.slots[2].readyAt - now)
		local q = roundTrip(p)
		act(q, "Hatch", { cradle = 1 }, now + 60)
		table.insert(q.shelf, { eggUid = "c1", eggType = "cozy" })
		table.insert(q.shelf, { eggUid = "s3", eggType = "sprout" })
		act(q, "LoadCradle", { cradle = 1, eggUid = "c1" }, now + 61)
		check("first random: first cozy still 60 s", q.cradles.slots[1].readyAt == now + 121)
		act(q, "Hatch", { cradle = 2 }, now + 300)
		act(q, "LoadCradle", { cradle = 2, eggUid = "s3" }, now + 301)
		check("first random: later sprout after reconnect 300 s", q.cradles.slots[2].readyAt == now + 601)
		expectFail("load: cradle busy", q, "LoadCradle", { cradle = 2, eggUid = "nope" }, now + 302, "cradle_busy")
	end

	-- 10. misc failures leave the profile unchanged --------------------------------------------------
	do
		local p, now = baseCity()
		expectFail("apply: unknown action", p, "Teleport", {}, now, "bad_action")
		expectFail("apply: payload not a table", p, "Place", "x", now, "bad_payload")
		expectFail("load: unknown egg", p, "LoadCradle", { cradle = 1, eggUid = "ghost" }, now, "no_egg")
		expectFail("load: locked cradle 3", p, "LoadCradle", { cradle = 3, eggUid = "ghost" }, now, "bad_cradle")
		expectFail("setting: bad key", p, "SetSetting", { key = "coins", value = 1 }, now, "bad_setting")
		expectFail("setting: bad value", p, "SetSetting", { key = "reducedMotion", value = "yes" }, now, "bad_setting")
		expectFail("tutorial ack: nothing to ack", p, "TutorialAck", { step = "done" }, now, "bad_step")
		expectFail("react: bad kind", p, "React", { targetUserId = 1, kind = "boo" }, now, "bad_kind")
		check("setting: reducedMotion", act(p, "SetSetting", { key = "reducedMotion", value = true }, now).ok and p.settings.reducedMotion == true)
		-- M13P3 B61: the Sounds switch (missing reads true on the client: Hud.soundsOn)
		check("setting: sounds missing on a new profile", p.settings.sounds == nil)
		expectFail("setting: sounds bad value", p, "SetSetting", { key = "sounds", value = 0 }, now, "bad_setting")
		check("setting: sounds off", act(p, "SetSetting", { key = "sounds", value = false }, now).ok and p.settings.sounds == false and p.settings.reducedMotion == true)
		check("setting: sounds on", act(p, "SetSetting", { key = "sounds", value = true }, now).ok and p.settings.sounds == true)
		check("react: addReaction counts", Rules.addReaction(p, "love") and p.guestbook.love == 1 and not Rules.addReaction(p, "boo"))
		local q = roundTrip(p)
		check("final profile round-trips", deepEqual(p, q))
		check("hatch log bounded", count(p.hatchLog) <= Config.HATCH_LOG_SIZE)
	end

	-- 11. hatch log is bounded ----------------------------------------------------------------------
	do
		local p, now = baseCity()
		for i = 1, Config.HATCH_LOG_SIZE + 5 do
			local uid = "hl" .. i
			table.insert(p.shelf, { eggUid = uid, eggType = "sprout" })
			act(p, "LoadCradle", { cradle = 1, eggUid = uid }, now)
			now = p.cradles.slots[1].readyAt
			act(p, "Hatch", { cradle = 1, eggUid = uid }, now)
		end
		check("hatch log capped at HATCH_LOG_SIZE", count(p.hatchLog) == Config.HATCH_LOG_SIZE, count(p.hatchLog))
		check("hatch log keeps the newest", p.hatchLog["hl" .. (Config.HATCH_LOG_SIZE + 5)] ~= nil and p.hatchLog.hl1 == nil)
	end

	-- 12. client-facing PublicState fields (solo loop) ------------------------------------------------
	do
		local p, now = baseCity()
		-- structured wish fields
		p.wishes.Green.list = {
			{ uid = "wn", kind = "neighbor", params = { building = "oak_tree", family = "Home" }, visitsAt = 0 },
			{ uid = "wd", kind = "decor", params = { decor = "bench", count = 2, building = "cozy_cottage" }, visitsAt = 0 },
		}
		p.wishes.Shop.list = { { uid = "wj", kind = "joy", params = { joy = 9 }, visitsAt = 0 } }
		local st = Rules.publicState(p, now)
		local wn, wd, wj = st.wishes.Green.list[1], st.wishes.Green.list[2], st.wishes.Shop.list[1]
		check("state wish: neighbor target family + building", wn.family == "Home" and wn.building == "oak_tree" and wn.kind == "neighbor")
		check("state wish: decor id + count + building", wd.decor == "bench" and wd.count == 2 and wd.building == "cozy_cottage")
		check("state wish: joy target", wj.joy == 9 and wj.family == nil)
		check("state wish: reward is the goal pay shown now (M13 D9; never an egg)", type(wn.reward) == "table" and wn.reward.coins == goalPay(p)
			and wd.reward.coins == goalPay(p) and wj.reward.coins == goalPay(p))
		check("state wish: satisfied flag", wn.satisfied == true and wd.satisfied == false and wj.satisfied == false)
		-- shelf hatch times from server rules
		p.shelf = { { eggUid = "e1", eggType = "sprout" }, { eggUid = "e2", eggType = "cozy" } }
		st = Rules.publicState(p, now)
		check("state shelf: first random sprout 60 s", st.shelf[1].hatchSeconds == 60 and st.shelf[1].family == "Green", st.shelf[1].hatchSeconds)
		check("state shelf: first random cozy 60 s", st.shelf[2].hatchSeconds == 60 and st.shelf[2].family == "Home")
		act(p, "LoadCradle", { cradle = 1, eggUid = "e1" }, now)
		table.insert(p.shelf, { eggUid = "e3", eggType = "sprout" })
		st = Rules.publicState(p, now)
		check("state shelf: later sprout 300 s", st.shelf[2].hatchSeconds == Eggs.types.sprout.hatchSeconds, st.shelf[2].hatchSeconds)
		check("state shelf: entries keep uid + type only from profile", p.shelf[1].hatchSeconds == nil)
		-- away summary
		local q = Rules.deepCopy(p) -- cradle 1 ready at now + 60
		local lastSeen = now + 10
		local later = now + 4000
		local events = Rules.catchUp(q, later, ctx(later))
		local away = Rules.awaySummary(q, lastSeen, later, events)
		check("away: egg ready while away counted", away.eggsReady == 1, away.eggsReady)
		check("away: wishes added while away counted", away.newWishes >= 1 and away.newWishes == countKind(events, "wish_added"), away.newWishes)
		local earned = 0
		for _, e in events do
			if e.kind == "income" then
				earned += e.earned
			end
		end
		check("away: coins earned counted from the income events", away.coins == earned and earned > 0, away.coins)
		check("away: seconds", away.seconds == 3990)
		local away2 = Rules.awaySummary(q, later, later + 5, {})
		check("away: egg already ready before leaving not counted as NEWLY ready", away2.eggsReady == 0 and away2.newWishes == 0)
		check("away: ...but counted as ready now (Welcome back never says 0 while one waits)", away2.eggsReadyNow == 1 and away.eggsReadyNow == 1,
			away2.eggsReadyNow)
		local q3 = Rules.deepCopy(q)
		q3.cradles.slots[2] = { eggUid = "w2", eggType = "sprout", startedAt = later, readyAt = later + 300 }
		check("away: a still-warming egg is not ready now", Rules.awaySummary(q3, later, later + 5, {}).eggsReadyNow == 1)
		check("away: shown in publicState only when given", Rules.publicState(q, later).away == nil
			and Rules.publicState(q, later, { away = away }).away.eggsReady == 1)
		-- dev grant
		local g = Rules.newProfile(T0)
		local before = Rules.deepCopy(g)
		check("devGrant: bad family refused", not Rules.devGrant(g, { stamps = { Pets = 3 } }, ctx(T0)).ok and deepEqual(before, g))
		check("devGrant: bad building refused", not Rules.devGrant(g, { storage = { castle = 1 } }, ctx(T0)).ok and deepEqual(before, g))
		check("devGrant: bad egg refused", not Rules.devGrant(g, { stamps = { Home = 2 }, shelf = { "dragon" } }, ctx(T0)).ok and deepEqual(before, g))
		local r = Rules.devGrant(g, { stamps = { Home = 24 }, storage = { oak_tree = 4 }, shelf = { "sprout", "sprout", "sprout", "sprout", "sprout", "sprout", "cozy" } }, ctx(T0))
		check("devGrant: applies", r.ok and g.stamps.Home == 24 and g.storage.oak_tree == 4 and g.owned.oak_tree == true)
		check("devGrant: bad coins refused", not Rules.devGrant(g, { coins = -5 }, ctx(T0)).ok and not Rules.devGrant(g, { coins = 1.5 }, ctx(T0)).ok)
		local gc = Rules.devGrant(g, { coins = 250 }, ctx(T0))
		check("devGrant: coins (Studio QA) add to wallet and lifetime", gc.ok and g.coins == 250 and g.lifetimeCoins == 250 and gc.result.coinsAdded == 250)
		check("devGrant: shelf stops at cap", #g.shelf == Config.SHELF_CAP and r.result.shelfAdded == Config.SHELF_CAP, #g.shelf)
		local pick = act(g, "BlueprintPick", { family = "Home", id = "clocktower_manor" }, T0)
		check("devGrant: granted stamps allow one pick", pick.ok and g.stamps.Home == 0 and g.storage.clocktower_manor == 1)
		expectFail("devGrant: duplicate pick refused", g, "BlueprintPick", { family = "Home", id = "clocktower_manor" }, T0, "not_enough_stamps")
		check("devGrant: profile round-trips", deepEqual(g, roundTrip(g)))
	end

	-- 13. the old Maple Lane 3x3 pattern: Neighbor Likes 23, and City Level 3 from the placements (one unlock) -----
	do
		local p, now = baseCity()
		check("pattern3x3: base city back-fills to City Level 2 (70 XP)", Rules.cityScore(p) == 2 and p.city.xp == 70, p.city.xp)
		-- clear the tutorial layout back to storage, then grant the rest of the commons
		for _, it in table.clone(p.plot.items) do
			act(p, "Store", { x = it.x, z = it.z }, now)
		end
		Rules.devGrant(p, { storage = { oak_tree = 3, cozy_cottage = 3 } }, ctx(now))
		check("pattern3x3: storage 4 oak 4 cottage 1 bakery", p.storage.oak_tree == 4 and p.storage.cozy_cottage == 4 and p.storage.corner_bakery == 1)
		local pattern = {
			{ "oak_tree", "cozy_cottage", "oak_tree" },
			{ "cozy_cottage", "corner_bakery", "cozy_cottage" },
			{ "oak_tree", "cozy_cottage", "oak_tree" },
		}
		local events, maple = 0, 0
		for row = 1, 3 do
			for col = 1, 3 do
				local r = act(p, "Place", { kind = "building", id = pattern[row][col], x = col + 1, z = row + 1 }, now)
				for _, e in (r.result and r.result.events) or {} do
					if e.kind == "city_level" then
						events += 1
					elseif e.kind == "maple_lane" then
						maple += 1
					end
				end
			end
		end
		check("pattern3x3: Neighbor Likes 7 (M13 D5: the corner oaks give / get none; was 23)", joyOf(p, now) == 7, joyOf(p, now))
		check("pattern3x3: peak 9 -> 130 XP = City Level 3 once, 3 cradles, no Maple Lane", Rules.cityScore(p) == 3 and p.city.xp == 130
			and p.cradles.unlocked == 3 and events == 1 and maple == 0, `{p.city.xp} {events}`)
		local q = roundTrip(p)
		act(q, "Store", { x = 3, z = 3 }, now)
		act(q, "Place", { kind = "building", id = "corner_bakery", x = 3, z = 3 }, now)
		check("pattern3x3: never re-awarded after reload", q.cradles.unlocked == 3 and #q.cradles.slots == 3 and q.city.xp == 130)
	end

	-- 14. visits, reactions and plot ownership (build step 3) -------------------------------------------
	do
		local p, now = baseCity()
		local me, other, stranger = 1001, 2002, 3003
		local ex = { visitTargets = { [other] = true }, selfUserId = me }
		-- Visit: validated target, no profile change
		local before = Rules.deepCopy(p)
		local r = act(p, "Visit", { target = "home" }, now, ex)
		check("visit: home ok", r.ok and r.result.target == "home")
		-- the Mayor plot is gone (economy pass): "mayor" is no target any more; the shop and the plaza are places
		check("mayor marker removed", Rules.MAYOR == nil)
		expectFail("visit: mayor refused (Mayor plot removed)", p, "Visit", { target = "mayor" }, now, "bad_target", ex)
		r = act(p, "Visit", { target = "shop" }, now, ex)
		check("visit: the shop is a place", r.ok and r.result.target == "shop")
		r = act(p, "Visit", { target = "plaza" }, now, ex)
		check("visit: the plaza is a place", r.ok and r.result.target == "plaza")
		expectFail("visit: places are case-exact", p, "Visit", { target = "Shop" }, now, "bad_target", ex)
		-- -1 is Local Server Player1: refused unless that player is in this server, then it is that player
		expectFail("visit: -1 refused when no such player is here", p, "Visit", { target = -1 }, now, "bad_target", ex)
		local exLocal = { visitTargets = { [-1] = true, [-2] = true }, selfUserId = -3 }
		r = act(p, "Visit", { target = -1 }, now, exLocal)
		check("visit: Local Server Player1 (-1) is a player target", r.ok and r.result.target == -1)
		r = act(p, "Visit", { target = -2 }, now, exLocal)
		check("visit: Local Server Player2 (-2) is a player target", r.ok and r.result.target == -2)
		expectFail("visit: Local Server self (-3) refused", p, "Visit", { target = -3 }, now, "bad_target", exLocal)
		expectFail("visit: mayor refused with Local Server players present", p, "Visit", { target = "mayor" }, now, "bad_target", exLocal)
		r = act(p, "Visit", { target = other }, now, ex)
		check("visit: player in this server ok", r.ok and r.result.target == other)
		expectFail("visit: player not in this server", p, "Visit", { target = stranger }, now, "bad_target", ex)
		expectFail("visit: self is not a visit target", p, "Visit", { target = me }, now, "bad_target", ex)
		expectFail("visit: no target", p, "Visit", {}, now, "bad_target", ex)
		expectFail("visit: string id", p, "Visit", { target = "2002" }, now, "bad_target", ex)
		expectFail("visit: fractional id", p, "Visit", { target = 2002.5 }, now, "bad_target", ex)
		check("visit: never changes the profile", deepEqual(before, p))
		-- React: target must be another player in this server
		r = act(p, "React", { targetUserId = other, kind = "wave" }, now, ex)
		check("react: other player ok", r.ok and r.result.targetUserId == other)
		expectFail("react: mayor refused (Mayor plot removed)", p, "React", { targetUserId = "mayor", kind = "cozy" }, now, "bad_target", ex)
		expectFail("react: -1 refused when no such player is here", p, "React", { targetUserId = -1, kind = "cozy" }, now, "bad_target", ex)
		r = act(p, "React", { targetUserId = -1, kind = "cozy" }, now, exLocal)
		check("react: Local Server Player1 (-1) is a player target", r.ok and r.result.targetUserId == -1)
		expectFail("react: player not in this server", p, "React", { targetUserId = stranger, kind = "wow" }, now, "bad_target", ex)
		expectFail("react: self refused", p, "React", { targetUserId = me, kind = "love" }, now, "bad_target", ex)
		expectFail("react: free text kind refused", p, "React", { targetUserId = other, kind = "hello there" }, now, "bad_kind", ex)
		check("react: sender profile unchanged", deepEqual(before, p))
		-- the guestbook of the TARGET counts (Game calls addReaction on the target's profile)
		local q = Rules.newProfile(now)
		for _, k in { "wave", "cozy", "wow", "love", "love" } do
			Rules.addReaction(q, k)
		end
		check("guestbook: four counts", q.guestbook.wave == 1 and q.guestbook.cozy == 1 and q.guestbook.wow == 1 and q.guestbook.love == 2)
		-- an old visit wish shows as not satisfied (it can never be met; migrate replaces it on load)
		p.wishes.Green.list = { { uid = "wv", kind = "visit", params = { target = "any" }, visitsAt = p.visits or 0 } }
		local wv = Rules.publicState(p, now).wishes.Green.list[1]
		check("old visit wish: never satisfied, reward 0", wv.satisfied == false and wv.reward.coins == 0)
		-- plot ownership: build actions naming another plot are refused and change nothing
		p.decorOwned = { bench = 1 } -- themes pass: decor must be owned to be placed
		local snap = Rules.deepCopy(p)
		local spot = nil
		for x = 0, 7 do
			for z = 0, 7 do
				local used = false
				for _, it in p.plot.items do
					used = used or (it.x == x and it.z == z)
				end
				for _, d in p.plot.decor do
					used = used or (d.x == x and d.z == z)
				end
				if not used and not spot then
					spot = { x = x, z = z }
				end
			end
		end
		local first = p.plot.items[1]
		expectFail("plot: Place on another plot refused", p, "Place", { kind = "decor", id = "bench", x = spot.x, z = spot.z, plotOwner = other }, now, "not_your_plot", ex)
		expectFail("plot: Place naming player -1's plot refused", p, "Place", { kind = "decor", id = "bench", x = spot.x, z = spot.z, plotOwner = -1 }, now, "not_your_plot", ex)
		expectFail("plot: Move on another plot refused", p, "Move", { fromX = first.x, fromZ = first.z, x = spot.x, z = spot.z, plotOwner = other }, now, "not_your_plot", ex)
		expectFail("plot: Store on another plot refused", p, "Store", { x = first.x, z = first.z, plotOwner = other }, now, "not_your_plot", ex)
		expectFail("plot: bad plotOwner type refused", p, "Store", { x = first.x, z = first.z, plotOwner = "me" }, now, "not_your_plot", ex)
		expectFail("plot: plotOwner without a known sender refused", p, "Store", { x = first.x, z = first.z, plotOwner = me }, now, "not_your_plot", { visitTargets = {} })
		check("plot: refusals change nothing", deepEqual(snap, p))
		r = act(p, "Place", { kind = "decor", id = "bench", x = spot.x, z = spot.z, plotOwner = me }, now, ex)
		check("plot: naming your own plot is fine", r.ok and #p.plot.decor == #snap.plot.decor + 1)
		r = act(p, "Store", { x = spot.x, z = spot.z }, now, ex)
		check("plot: no plotOwner = own plot (as before)", r.ok and #p.plot.decor == #snap.plot.decor)
		check("actions list has Visit", table.find(Rules.ACTIONS, "Visit") ~= nil)
	end

	-- ===== Egg pass (W5): save compatibility, Studio-only roll fixture, simultaneous hatches ==================
	local Joy = Shared.Joy

	-- own deterministic ctx for these sections: rand values come from a list (then Park-Miller), uids "e<n>"
	local function seqCtx(now: number, values: { number }?, extra: any?): any
		local i = 0
		local s = 777
		local en = 0
		return {
			now = now,
			rand = function(): number
				i += 1
				if values and values[i] ~= nil then
					return values[i]
				end
				s = (s * 16807) % 2147483647
				return s / 2147483647
			end,
			newUid = function(): string
				en += 1
				return "e" .. tostring(now) .. "_" .. tostring(en)
			end,
			extra = extra or { visitTargets = {} },
		}
	end
	local function storageTotal(p: any): number
		local n = 0
		for _, c in p.storage do
			n += c
		end
		return n
	end
	local function hasKey(t: any, k: string): boolean
		return type(t) == "table" and t[k] ~= nil
	end

	-- 15. save compatibility: profiles saved BEFORE the egg pass load and show the same totals -----------------
	-- Fixtures in the save format as it stood before this pass (schema v1, current key names, hatchLog entries
	-- as {id, wasOwned, stamps, n}). Same tables as src/server/Fixtures.luau (Studio loadFixture); keep in step.
	-- Each goes deepCopy -> Rules.onLoad -> publicState (the Profiles.loadFor path). "City Charm" is a
	-- display name only: the profile keys and publicState.joy.total must not change.
	do
		local S = T0 + 50000 -- when the fixture was saved
		local function hatchEntry(id: string, wasOwned: boolean, stamps: number, n: number): any
			return { id = id, wasOwned = wasOwned, stamps = stamps, n = n }
		end
		local function emptyWishes(): any
			return { Home = { list = {}, nextRefillAt = 0 }, Green = { list = {}, nextRefillAt = 0 }, Shop = { list = {}, nextRefillAt = 0 } }
		end
		local FIX: { [string]: () -> any } = {}
		-- (a) mid-tutorial: cottage + oak placed (Charm 2), tutorial flowerbed wish, cradles empty
		FIX.mid_tutorial = function(): any
			local wishes = emptyWishes()
			wishes.Home.list = {
				{ uid = "fx_tut", kind = "decor", params = { decor = "flowerbed", count = 1, building = "cozy_cottage" }, tutorial = true, visitsAt = 0 },
			}
			return {
				v = 1,
				tutorial = { step = "wish_flowerbed", done = false },
				plot = { items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 2, z = 4, r = 0 } }, decor = {} },
				storage = {},
				owned = { cozy_cottage = true, oak_tree = true },
				cradles = { unlocked = 2, slots = { false, false, false } },
				shelf = {},
				hatchLog = { starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1), starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2) },
				firstRandomDone = { Home = false, Green = false, Shop = false },
				stamps = { Home = 0, Green = 0, Shop = 0 },
				wishes = wishes,
				goals = { mapleLane = false, brickPath = false },
				guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
				settings = { reducedMotion = false },
				visits = 0,
				lastSeen = S,
			}
		end
		-- (b) post-tutorial: Tree-Cottage-Bakery (Charm 4) + flowerbed, one wish per family, timers running
		FIX.post_tutorial = function(): any
			return {
				v = 1,
				tutorial = { step = "done", done = true },
				plot = {
					items = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "corner_bakery", x = 4, z = 4, r = 0 } },
					decor = { { id = "flowerbed", x = 3, z = 5, r = 0 } },
				},
				storage = {},
				owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true },
				cradles = { unlocked = 2, slots = { false, false, false } },
				shelf = {},
				hatchLog = {
					starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
					starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
					fx_m1 = hatchEntry("corner_bakery", false, 0, 3),
				},
				firstRandomDone = { Home = false, Green = false, Shop = false },
				stamps = { Home = 0, Green = 0, Shop = 0 },
				wishes = {
					Home = { list = { { uid = "fx_w1", kind = "joy", params = { joy = 6 }, visitsAt = 0 } }, nextRefillAt = S + 1200 },
					Green = { list = { { uid = "fx_w2", kind = "decor", params = { decor = "bench", count = 1 }, visitsAt = 0 } }, nextRefillAt = S + 1200 },
					Shop = { list = { { uid = "fx_w3", kind = "visit", params = { target = "any" }, visitsAt = 0 } }, nextRefillAt = S + 1200 },
				},
				goals = { mapleLane = false, brickPath = false },
				guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
				settings = { reducedMotion = false },
				visits = 0,
				lastSeen = S,
			}
		end
		-- (c) Maple Lane: commons 3x3 (Charm 23), goal done, 3 cradles, boards at cap
		FIX.maple_lane = function(): any
			local pattern = {
				{ "oak_tree", "cozy_cottage", "oak_tree" },
				{ "cozy_cottage", "corner_bakery", "cozy_cottage" },
				{ "oak_tree", "cozy_cottage", "oak_tree" },
			}
			local items = {}
			for row = 1, 3 do
				for col = 1, 3 do
					table.insert(items, { id = pattern[row][col], x = col + 1, z = row + 1, r = 0 })
				end
			end
			return {
				v = 1,
				tutorial = { step = "done", done = true },
				plot = { items = items, decor = { { id = "flowerbed", x = 1, z = 3, r = 0 }, { id = "path", x = 3, z = 5, r = 0 } } },
				storage = { fruit_stand = 1 },
				owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, fruit_stand = true },
				cradles = { unlocked = 3, slots = { false, false, false } },
				shelf = {},
				hatchLog = {
					starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
					starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
					fx_m1 = hatchEntry("corner_bakery", false, 0, 3),
					fx_m2 = hatchEntry("fruit_stand", false, 1, 4),
				},
				firstRandomDone = { Home = true, Green = true, Shop = true },
				stamps = { Home = 3, Green = 2, Shop = 1 },
				wishes = {
					Home = {
						list = {
							{ uid = "fx_w4", kind = "joy", params = { joy = 25 }, visitsAt = 2 },
							{ uid = "fx_w5", kind = "visit", params = { target = "any" }, visitsAt = 2 },
						},
						nextRefillAt = 0,
					},
					Green = {
						list = {
							{ uid = "fx_w6", kind = "decor", params = { decor = "bench", count = 1 }, visitsAt = 2 },
							{ uid = "fx_w7", kind = "neighbor", params = { building = "oak_tree", family = "Shop" }, visitsAt = 2 },
						},
						nextRefillAt = 0,
					},
					Shop = { list = { { uid = "fx_w8", kind = "joy", params = { joy = 26 }, visitsAt = 2 } }, nextRefillAt = S + 1500 },
				},
				goals = { mapleLane = true, brickPath = true },
				guestbook = { wave = 1, cozy = 0, wow = 2, love = 0 },
				settings = { reducedMotion = false },
				visits = 2,
				lastSeen = S,
			}
		end
		-- (d) eggs and wishes: cradle 1 READY (cozy), cradle 2 warming (market), a sprout on the shelf, wishes on the
		-- board (one satisfied), stamps, hatchLog in the current table format
		FIX.eggs_and_wishes = function(): any
			return {
				v = 1,
				tutorial = { step = "done", done = true },
				plot = {
					items = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "corner_bakery", x = 4, z = 4, r = 0 } },
					decor = { { id = "flowerbed", x = 3, z = 5, r = 0 } },
				},
				storage = { lily_pond = 1, oak_tree = 1, brick_rowhouse = 1 },
				owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, lily_pond = true, brick_rowhouse = true, fruit_stand = true },
				cradles = {
					unlocked = 2,
					slots = {
						{ eggUid = "fx_g7", eggType = "cozy", startedAt = S - 1000, readyAt = S - 100 },
						{ eggUid = "fx_g8", eggType = "market", startedAt = S - 60, readyAt = S + 1740 },
						false,
					},
				},
				shelf = { { eggUid = "fx_g9", eggType = "sprout" } },
				hatchLog = {
					starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
					starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
					fx_m1 = hatchEntry("corner_bakery", false, 0, 3),
					fx_g4 = hatchEntry("brick_rowhouse", false, 1, 4),
					fx_g5 = hatchEntry("oak_tree", true, 2, 5),
					fx_g6 = hatchEntry("lily_pond", false, 1, 6),
				},
				firstRandomDone = { Home = true, Green = true, Shop = true },
				stamps = { Home = 5, Green = 3, Shop = 2 },
				wishes = {
					Home = {
						list = {
							{ uid = "fx_w1", kind = "neighbor", params = { building = "cozy_cottage", family = "Green" }, visitsAt = 0 },
							{ uid = "fx_w2", kind = "joy", params = { joy = 6 }, visitsAt = 0 },
						},
						nextRefillAt = 0,
					},
					Green = { list = { { uid = "fx_w3", kind = "decor", params = { decor = "bench", count = 1, building = "oak_tree" }, visitsAt = 0 } }, nextRefillAt = S + 900 },
					Shop = { list = {}, nextRefillAt = S + 300 },
				},
				goals = { mapleLane = false, brickPath = false },
				guestbook = { wave = 0, cozy = 1, wow = 0, love = 0 },
				settings = { reducedMotion = true },
				visits = 1,
				lastSeen = S,
			}
		end
		-- (e) early v1 (before build step 2): no `visits`, no goals.brickPath, no lastSeen; sprout starter warming
		FIX.early_v1 = function(): any
			return {
				v = 1,
				tutorial = { step = "hatch_tree", done = false },
				plot = { items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 } }, decor = {} },
				storage = {},
				owned = { cozy_cottage = true },
				cradles = {
					unlocked = 2,
					slots = { false, { eggUid = "starter_sprout_1", eggType = "starter_sprout", startedAt = S - 20, readyAt = S + 5 }, false },
				},
				shelf = {},
				hatchLog = { starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1) },
				firstRandomDone = { Home = false, Green = false, Shop = false },
				stamps = { Home = 0, Green = 0, Shop = 0 },
				wishes = emptyWishes(),
				goals = { mapleLane = false },
				guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
				settings = { reducedMotion = false },
			}
		end

		local LOAD = S + 200 -- loaded 200 s after the save (no wish timer is due yet)
		-- the real load path (Profiles.loadFor -> Rules.onLoad), on a copy of the saved table
		local function load(name: string, now: number): (any, any, any, { any })
			local saved = FIX[name]()
			local p = Rules.deepCopy(saved)
			local events = Rules.onLoad(p, now, seqCtx(now))
			return saved, p, Rules.publicState(p, now), events
		end
		-- the economy pass adds these fields; everything else must be exactly as saved
		-- M14 P3 S1: + the earned-gems fields Rules.migrate adds (gems, gemsEarned, goalsClaimed; the marker is in migrations)
		local ECON_KEYS = { "coins", "lifetimeCoins", "incomeAt", "incomeRemainder", "starterGranted", "shop", "gems", "gemsEarned", "goalsClaimed" }
		-- the themes pass adds these (and one stamp book + one first-egg flag per theme, see stripThemes)
		local THEME_KEYS = { "city", "land", "decorOwned", "migrations", "incomeLegacy" } -- migrations: free-build egg marker (QA 23);
		-- incomeLegacy + migrations.decorLikes: M13 B40 old-city top-up (D6)
		local function stripThemes(c: any): any
			for _, th in Rules.THEMES do
				if type(c.stamps) == "table" then
					c.stamps[th] = nil
				end
				if type(c.firstRandomDone) == "table" then
					c.firstRandomDone[th] = nil
				end
			end
			return c
		end
		local function without(t: any, keys: { string }): any
			local c = Rules.deepCopy(t)
			for _, k in keys do
				c[k] = nil
			end
			for _, k in THEME_KEYS do
				c[k] = nil
			end
			return stripThemes(c)
		end
		-- M13 B40 (D6): the only load event of these saves is the one-time legacy_income (when the top-up is above 0)
		local function onlyLegacyEvent(events: { any }, p: any): boolean
			local want = if (p.incomeLegacy or 0) > 0 then 1 else 0
			return #events == want and (want == 0 or (events[1].kind == "legacy_income" and events[1].perMin == p.incomeLegacy))
		end
		local function econFresh(label: string, p: any, now: number)
			check(label .. ": coins 0, lifetime 0, incomeAt = load time (no back-pay), starterGranted, shop zeroed",
				p.coins == 0 and p.lifetimeCoins == 0 and p.incomeAt == now and p.starterGranted == true and shopZeroed(p.shop), p.coins)
		end
		-- every saved neighbor goal (and every old decor goal already met) kept exactly (same uid, same params); no
		-- visit / joy / unmet decor goal left (themes pass: replaced by a city goal or dropped)
		local function wishesKept(label: string, saved: any, p: any)
			local ok = true
			local v = { items = p.plot.items, decor = p.plot.decor, storage = p.storage }
			for _, fam in { "Home", "Green", "Shop" } do
				local byUid = {}
				for _, w in p.wishes[fam].list do
					ok = ok and w.kind ~= "visit" and w.kind ~= "joy"
						and (w.kind ~= "decor" or Shared.Wishes.isSatisfied(w, v, nil))
					byUid[w.uid] = w
				end
				for _, w in saved.wishes[fam].list do
					if w.kind == "neighbor" or (w.kind == "decor" and Shared.Wishes.isSatisfied(w, v, nil)) then
						ok = ok and deepEqual(w, byUid[w.uid])
					end
				end
				ok = ok and #p.wishes[fam].list <= #saved.wishes[fam].list
			end
			check(label .. ": neighbor / met decor goals kept as saved; visit, joy and unmet decor goals replaced or dropped", ok)
		end
		-- no key renamed / removed; joy.total is still the City Charm key
		local function keysIntact(label: string, saved: any, p: any, st: any)
			local same = true
			for k in saved do
				same = same and p[k] ~= nil
			end
			check(label .. ": every saved top-level key still there", same)
			check(label .. ": plot.items / plot.decor / stamps / goals.mapleLane keep their names",
				hasKey(p.plot, "items") and hasKey(p.plot, "decor") and hasKey(p, "stamps") and type(p.goals.mapleLane) == "boolean"
					and type(p.stamps.Home) == "number" and type(p.stamps.Green) == "number" and type(p.stamps.Shop) == "number")
			check(label .. ": publicState keeps joy.total and joy.stars (Charm is display-only)",
				type(st.joy) == "table" and type(st.joy.total) == "number" and type(st.joy.stars) == "table"
					and st.charm == nil and st.cityCharm == nil and st.joy.charm == nil and st.mapleLane.joy == st.joy.total)
			check(label .. ": publicState still has no hatchLog", st.hatchLog == nil)
		end
		local function sameCore(label: string, saved: any, p: any)
			check(label .. ": items, decor, storage, owned, stamps (+ theme books), cradles, shelf, hatchLog unchanged",
				deepEqual(saved.plot, p.plot) and deepEqual(saved.storage, p.storage) and deepEqual(saved.owned, p.owned)
					and deepEqual(saved.stamps, stripThemes(Rules.deepCopy(p)).stamps) and cradlesKept(saved, p)
					and deepEqual(saved.shelf, p.shelf) and deepEqual(saved.hatchLog, p.hatchLog))
		end

		-- (a) mid-tutorial
		do
			local saved, p, st = load("mid_tutorial", LOAD)
			check("save (a) mid-tutorial: loaded profile equal to the save except economy / themes fields, the mapped step, goals",
				deepEqual(without(saved, { "tutorial", "wishes", "cradles" }), without(p, { "tutorial", "wishes", "cradles", table.unpack(ECON_KEYS) })))
			check("save (a): cradles kept (eggs, timers) + the 3rd the City Level now grants", cradlesKept(saved, p))
			econFresh("save (a)", p, LOAD)
			check("save (a) mid-tutorial: Neighbor Likes 0 (M13 D5, was 2), 3 cradles (level 2), goal false, wish_flowerbed -> earn_coins",
				st.joy.total == 0 and st.cradles.unlocked == 3 and st.goals.mapleLane == false and st.tutorial.step == "earn_coins", st.tutorial.step)
			check("save (a): City Level back-filled to 2 (cottage + oak: 40 XP)", st.city.level == 2 and p.city.xp == 40, p.city.xp)
			keysIntact("save (a)", saved, p, st)
			-- themes pass: the unmet old tutorial decor goal is dropped (no free decor to meet it; the board is empty until done)
			check("save (a): the unmet old tutorial flowerbed goal is dropped", #st.wishes.Home.list == 0)
			-- the tutorial resumes from the loaded save; a flowerbed can no longer be placed without owning one
			local eggsBefore = eggSet(p)
			local r = Rules.apply(p, "Place", { kind = "decor", id = "flowerbed", x = 3, z = 5, r = 0 }, seqCtx(LOAD + 5))
			check("save (a): resume, an unowned flowerbed is refused (not_owned)", not r.ok and r.err == "not_owned" and #p.plot.decor == 0, r.err)
			check("save (a): resume, no egg appeared", newEggs(eggsBefore, p) == 0 and p.tutorial.step == "earn_coins")
			Rules.catchUp(p, LOAD + 80, seqCtx(LOAD + 80))
			check("save (a): income (cottage + oak adjacent, 20/min + 4 top-up) carries the wallet to the Sprout price -> buy_egg",
				p.coins >= Shop.price(if Tuning.SHOP.Suburban then "Suburban" else "Green", 0, Tuning) and p.tutorial.step == "buy_egg", p.coins)
			check("save (a): profile still serialisable", deepEqual(p, roundTrip(p)))
		end

		-- (b) post-tutorial, Tree-Cottage-Bakery
		do
			local saved, p, st, events = load("post_tutorial", LOAD)
			check("save (b) post-tutorial: loaded profile equal to the save except economy / themes fields and goals",
				deepEqual(without(saved, { "wishes", "cradles" }), without(p, { "wishes", "cradles", table.unpack(ECON_KEYS) })) and onlyLegacyEvent(events, p))
			check("save (b): cradles kept + the 3rd the City Level now grants", cradlesKept(saved, p))
			check("save (b): City Level back-filled to 2 (3 commons owned + 3 standing: 60 XP)", st.city.level == 2 and p.city.xp == 60, p.city.xp)
			econFresh("save (b)", p, LOAD)
			wishesKept("save (b)", saved, p)
			check("save (b): Tree-Cottage-Bakery Neighbor Likes 2 (M13 D5, was 4), 3 cradles (level 2), goal false",
				st.joy.total == 2 and st.cradles.unlocked == 3 and st.goals.mapleLane == false, st.joy.total)
			check("save (b): stars per building 0 / 1 / 1 (M13 D5, was 1 / 2 / 1); top-up 38 - 34 = 4", st.joy.stars[1] == 0 and st.joy.stars[2] == 1
				and st.joy.stars[3] == 1 and p.incomeLegacy == 4 and st.incomeLegacy == 4 and st.income.perMinute == 38)
			keysIntact("save (b)", saved, p, st)
			local texts = true
			for _, fam in { "Home", "Green", "Shop" } do
				for _, w in st.wishes[fam].list do
					texts = texts and type(w.text) == "string" and #w.text > 0 and #w.text <= Config.WISH_TEXT_MAX
				end
			end
			check("save (b): wishes describe, text 1..40 chars", texts)
			-- a much later load refills wishes but never changes totals, cradles or goals
			local _, q, qst = load("post_tutorial", S + 8 * 3600)
			-- Tree-Cottage-Bakery is already the best layout, every Like is met and storage is empty: no city goal is doable,
			-- so the old joy / decor / visit goals were dropped and the refills add nothing
			check("save (b) +8 h: no undoable goal added", #q.wishes.Home.list == 0 and #q.wishes.Green.list == 0 and #q.wishes.Shop.list == 0,
				#q.wishes.Home.list)
			check("save (b) +8 h: no back-pay for the 8 hours before the economy existed", q.coins == 0 and q.lifetimeCoins == 0)
			check("save (b) +8 h: Neighbor Likes 2, cradles (3 at level 2) and goals unchanged", qst.joy.total == 2 and qst.cradles.unlocked == 3
				and deepEqual(qst.goals, saved.goals))
			sameCore("save (b) +8 h", saved, q)
			-- Cottage-Tree-Bakery on the loaded save = Charm 2
			local c = seqCtx(LOAD + 10)
			local ok = Rules.apply(p, "Move", { fromX = 3, fromZ = 4, x = 1, z = 4 }, c).ok
			ok = ok and Rules.apply(p, "Move", { fromX = 2, fromZ = 4, x = 3, z = 4 }, c).ok
			ok = ok and Rules.apply(p, "Move", { fromX = 1, fromZ = 4, x = 2, z = 4 }, c).ok
			check("save (b): rearranged Cottage-Tree-Bakery Neighbor Likes 0, City Level unchanged", ok and Rules.publicState(p, LOAD + 10).joy.total == 0
				and p.city.xp == 60)
		end

		-- (c) Maple Lane
		do
			local saved, p, st, events = load("maple_lane", LOAD)
			check("save (c) Maple Lane: loaded profile equal to the save except economy / themes fields and goals",
				deepEqual(without(saved, { "wishes" }), without(p, { "wishes", table.unpack(ECON_KEYS) })) and onlyLegacyEvent(events, p))
			check("save (c): City Level 3 back-filled (4 commons + 9 standing = 130 XP), 3rd cradle kept", st.city.level == 3
				and p.city.xp == 130 and Rules.cityScore(p) == 3, p.city.xp)
			econFresh("save (c)", p, LOAD)
			wishesKept("save (c)", saved, p)
			check("save (c): Neighbor Likes 7 (M13 D5, was 23), 3 cradles, goal true, brick path kept",
				st.joy.total == 7 and st.cradles.unlocked == 3 and #st.cradles.slots == Config.CRADLES_MAX and st.goals.mapleLane == true and st.goals.brickPath == true, st.joy.total)
			check("save (c): Maple Lane card still says need 20 and all three families",
				st.mapleLane.need == 20 and st.mapleLane.families.Home and st.mapleLane.families.Green and st.mapleLane.families.Shop)
			keysIntact("save (c)", saved, p, st)
			local mapleEvents = 0
			for _, step in { { "Store", { x = 3, z = 3 } }, { "Place", { kind = "building", id = "corner_bakery", x = 3, z = 3 } } } do
				local r = Rules.apply(p, step[1], step[2], seqCtx(LOAD + 1))
				for _, e in (r.result and r.result.events) or {} do
					if e.kind == "maple_lane" then
						mapleEvents += 1
					end
				end
			end
			check("save (c): goal never re-awarded after load", mapleEvents == 0 and p.cradles.unlocked == 3 and #p.cradles.slots == 3)
			p.shelf = { { eggUid = "fx_c3", eggType = "cozy" } }
			check("save (c): cradle 3 usable after load", Rules.apply(p, "LoadCradle", { cradle = 3, eggUid = "fx_c3" }, seqCtx(LOAD + 2)).ok)
		end

		-- (d) egg warming + egg ready, wishes, stamps, hatchLog
		do
			local saved, p, st, events = load("eggs_and_wishes", LOAD)
			check("save (d) eggs: loaded profile equal to the save except economy / themes fields and goals",
				deepEqual(without(saved, { "wishes", "cradles" }), without(p, { "wishes", "cradles", table.unpack(ECON_KEYS) })) and onlyLegacyEvent(events, p))
			check("save (d): cradles kept (ready + warming eggs, same timers) + the 3rd", cradlesKept(saved, p))
			check("save (d): City Level 2 (5 commons + Lily Pond owned, 3 standing: 95 XP)", st.city.level == 2 and p.city.xp == 95, p.city.xp)
			econFresh("save (d)", p, LOAD)
			check("save (d): Neighbor Likes 2 (M13 D5, was 4), 3 cradles (level 2), goal false", st.joy.total == 2 and st.cradles.unlocked == 3 and st.goals.mapleLane == false)
			keysIntact("save (d)", saved, p, st)
			local s1, s2 = st.cradles.slots[1], st.cradles.slots[2]
			check("save (d): cradle 1 ready, cradle 2 still warming, cradle 3 empty",
				s1 and s1.eggUid == "fx_g7" and s1.readyAt <= LOAD and s1.family == "Home"
					and s2 and s2.eggUid == "fx_g8" and s2.readyAt == S + 1740 and s2.family == "Shop" and st.cradles.slots[3] == false)
			check("save (d): shelf sprout shows 300 s (first random already spent)", st.shelf[1].eggType == "sprout" and st.shelf[1].hatchSeconds == Eggs.types.sprout.hatchSeconds)
			check("save (d): stamps and settings kept", st.stamps.Home == 5 and st.stamps.Green == 3 and st.stamps.Shop == 2 and st.settings.reducedMotion == true)
			check("save (d): the neighbor goal kept and satisfied; the old joy goal replaced", st.wishes.Home.list[1].uid == "fx_w1"
				and st.wishes.Home.list[1].satisfied == true and (st.wishes.Home.list[2] == nil or st.wishes.Home.list[2].kind ~= "joy"))
			-- the ready egg hatches exactly once; old log entries still answer repeats
			local before = storageTotal(p)
			local r = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "fx_g7" }, seqCtx(LOAD + 1))
			check("save (d): ready egg hatches", r.ok and r.result["repeat"] == false and r.result.family == "Home" and storageTotal(p) == before + 1, r.err)
			r = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "fx_g7" }, seqCtx(LOAD + 2))
			check("save (d): repeat of that hatch grants nothing", r.ok and r.result["repeat"] == true and storageTotal(p) == before + 1)
			r = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "fx_g6" }, seqCtx(LOAD + 3))
			check("save (d): old hatchLog entry replays as a repeat", r.ok and r.result["repeat"] == true and r.result.buildingId == "lily_pond"
				and r.result.stampsAdded == 1 and r.result.rarity == "Uncommon" and storageTotal(p) == before + 1)
			expectFail("save (d): warming egg not ready", p, "Hatch", { cradle = 2, eggUid = "fx_g8" }, LOAD + 4, "not_ready")
			local payD = goalPay(p)
			r = Rules.apply(p, "ClaimWish", { family = "Home", uid = "fx_w1" }, seqCtx(LOAD + 5))
			check("save (d): satisfied wish pays the goal reward, no egg", r.ok and r.result.coinsAdded == payD
				and #p.shelf == 1, r.err)
			check("save (d): hatch log stays bounded and serialisable", count(p.hatchLog) == 7 and deepEqual(p, roundTrip(p)))
		end

		-- (e) early v1 without later fields: migrate fills defaults, renames nothing, the tutorial carries on
		do
			local saved, p, st = load("early_v1", LOAD)
			check("save (e) early v1: migrate adds visits 0, brickPath false, lastSeen", p.visits == 0 and p.goals.brickPath == false
				and p.goals.mapleLane == false and p.lastSeen == LOAD)
			sameCore("save (e)", saved, p)
			keysIntact("save (e)", saved, p, st)
			econFresh("save (e)", p, LOAD)
			check("save (e): Neighbor Likes 0, City Level 1 (one cottage: 20 XP), step hatch_tree", st.joy.total == 0 and st.city.level == 1
				and p.city.xp == 20 and st.tutorial.step == "hatch_tree")
			local r = Rules.apply(p, "Hatch", { cradle = 2 }, seqCtx(LOAD + 1))
			check("save (e): starter sprout hatches the oak, step place_tree", r.ok and r.result.buildingId == "oak_tree" and p.tutorial.step == "place_tree", r.err)
			local again = Rules.deepCopy(p)
			Rules.migrate(again, LOAD + 99)
			check("save (e): migrate is idempotent", deepEqual(again, p))
		end

		-- ===== Economy pass (E3): fixtures for the new state and every removed tutorial step. Same tables as
		-- src/server/Fixtures.luau (Studio loadFixture); keep in step.
		local function oldTutorialBase(step: string): any
			return {
				v = 1,
				tutorial = { step = step, done = false },
				plot = {
					items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 2, z = 4, r = 0 } },
					decor = { { id = "flowerbed", x = 3, z = 5, r = 0 } },
				},
				storage = {},
				owned = { cozy_cottage = true, oak_tree = true },
				cradles = { unlocked = 2, slots = { false, false, false } },
				shelf = {},
				hatchLog = { starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1), starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2) },
				firstRandomDone = { Home = false, Green = false, Shop = false },
				stamps = { Home = 0, Green = 0, Shop = 0 },
				wishes = emptyWishes(),
				goals = { mapleLane = false, brickPath = false },
				guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
				settings = { reducedMotion = false },
				visits = 0,
				lastSeen = S,
			}
		end
		-- (f) old save at load_bakery_egg: the unhatched starter_market on the shelf
		FIX.tut_load_bakery_egg = function(): any
			local p = oldTutorialBase("load_bakery_egg")
			p.shelf = { { eggUid = "fx_sm", eggType = "starter_market" } }
			return p
		end
		-- (g) old save at hatch_bakery: the starter_market warming in cradle 1 (ready at S + 30)
		FIX.tut_hatch_bakery = function(): any
			local p = oldTutorialBase("hatch_bakery")
			p.cradles.slots[1] = { eggUid = "fx_sm", eggType = "starter_market", startedAt = S - 30, readyAt = S + 30 }
			return p
		end
		-- (h) old save at place_bakery: the Corner Bakery in storage
		FIX.tut_place_bakery = function(): any
			local p = oldTutorialBase("place_bakery")
			p.storage = { corner_bakery = 1 }
			p.owned.corner_bakery = true
			p.hatchLog.fx_sm = hatchEntry("corner_bakery", false, 0, 3)
			return p
		end
		-- (i) new save right after the first join
		FIX.fresh_economy = function(): any
			return {
				v = 1,
				tutorial = { step = "hatch_cottage", done = false },
				plot = { items = {}, decor = {} },
				storage = {},
				owned = {},
				cradles = {
					unlocked = 2,
					slots = {
						{ eggUid = "starter_cozy_1", eggType = "starter_cozy", startedAt = S, readyAt = S },
						{ eggUid = "starter_sprout_1", eggType = "starter_sprout", startedAt = S, readyAt = S + 25 },
						false,
					},
				},
				shelf = {},
				hatchLog = {},
				firstRandomDone = { Home = false, Green = false, Shop = false },
				stamps = { Home = 0, Green = 0, Shop = 0 },
				wishes = emptyWishes(),
				goals = { mapleLane = false, brickPath = false },
				guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
				settings = { reducedMotion = false },
				visits = 0,
				lastSeen = S,
				coins = 0,
				lifetimeCoins = 0,
				incomeAt = S,
				incomeRemainder = 0,
				starterGranted = true,
				shop = { window = 0, bought = { Green = 0, Home = 0, Shop = 0 }, count = { Green = 0, Home = 0, Shop = 0 } },
			}
		end
		-- (j) new save, rich, shop history inside the LOAD window (2 Sprouts + 1 Cozy bought; lifetime 7 / 3 / 1)
		local LOAD_WINDOW = Shop.windowIndex(LOAD, Tuning)
		FIX.rich_shop = function(): any
			return {
				v = 1,
				tutorial = { step = "done", done = true },
				plot = {
					items = {
						{ id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 },
						{ id = "corner_bakery", x = 4, z = 4, r = 0 }, { id = "flower_garden", x = 3, z = 3, r = 0 },
						{ id = "brick_rowhouse", x = 6, z = 1, r = 0 },
					},
					decor = {},
				},
				storage = { fruit_stand = 1 },
				owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, flower_garden = true, brick_rowhouse = true, fruit_stand = true },
				cradles = { unlocked = 2, slots = { false, false, false } },
				shelf = { { eggUid = "fx_b1", eggType = "sprout" }, { eggUid = "fx_b2", eggType = "cozy" } },
				hatchLog = {
					starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
					starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
					fx_b0 = hatchEntry("flower_garden", false, 1, 3),
				},
				firstRandomDone = { Home = true, Green = true, Shop = true },
				stamps = { Home = 2, Green = 4, Shop = 1 },
				wishes = {
					Home = { list = { { uid = "fx_r1", kind = "joy", params = { joy = 9 } } }, nextRefillAt = S + 1200 },
					Green = { list = {}, nextRefillAt = S + 600 },
					Shop = { list = {}, nextRefillAt = S + 900 },
				},
				goals = { mapleLane = false, brickPath = false },
				guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
				settings = { reducedMotion = false },
				visits = 0,
				lastSeen = S,
				coins = 5000,
				lifetimeCoins = 9000,
				incomeAt = S,
				incomeRemainder = 0,
				starterGranted = true,
				shop = { window = LOAD_WINDOW, bought = { Green = 2, Home = 1, Shop = 0 }, count = { Green = 7, Home = 3, Shop = 1 } },
			}
		end

		-- 19. every fixture: migrate keeps eggs, buildings, stamps, goals; is idempotent; Neighbor Likes = the old Joy total;
		-- cityScore = the back-filled City Level
		do
			local NAMES = {
				"mid_tutorial", "post_tutorial", "maple_lane", "eggs_and_wishes", "early_v1",
				"tut_load_bakery_egg", "tut_hatch_bakery", "tut_place_bakery", "fresh_economy", "rich_shop",
			}
			-- M13 B40 (D5): the oaks / flower gardens of these saves give and get no Likes now (was 2, 4, 23, 4, 0, 2, 2, 2, 0, 6)
			local OLD_JOY: { [string]: number } = {
				mid_tutorial = 0, post_tutorial = 2, maple_lane = 7, eggs_and_wishes = 2, early_v1 = 0,
				tut_load_bakery_egg = 0, tut_hatch_bakery = 0, tut_place_bakery = 0, fresh_economy = 0, rich_shop = 2,
			}
			-- back-filled City Level (docs/CITY_LEVEL.md migration table); rich_shop owns all six commons: 130 XP = level 3
			local LEVEL: { [string]: number } = {
				mid_tutorial = 2, post_tutorial = 2, maple_lane = 3, eggs_and_wishes = 2, early_v1 = 1,
				tut_load_bakery_egg = 2, tut_hatch_bakery = 2, tut_place_bakery = 2, fresh_economy = 1, rich_shop = 3,
			}
			for _, name in NAMES do
				local saved = FIX[name]()
				local isOld = saved.starterGranted == nil
				local p = Rules.deepCopy(saved)
				Rules.migrate(p, LOAD, seqCtx(LOAD))
				local once = Rules.deepCopy(p)
				Rules.migrate(p, LOAD + 500, seqCtx(LOAD + 500))
				check(name .. ": migrate twice changes nothing", deepEqual(once, p))
				check(name .. ": eggs (shelf + cradle slots), buildings, stamps (+ empty theme books), goal, hatchLog intact",
					deepEqual(saved.shelf, p.shelf) and deepEqual(saved.cradles.slots, p.cradles.slots) and deepEqual(saved.plot, p.plot)
						and deepEqual(saved.storage, p.storage) and deepEqual(saved.owned, p.owned)
						and deepEqual(saved.stamps, stripThemes(Rules.deepCopy(p)).stamps) and p.stamps.wildwest == 0 and p.stamps.modern == 0
						and p.goals.mapleLane == (saved.goals.mapleLane == true) and deepEqual(saved.hatchLog, p.hatchLog))
				local wantCradles = math.max(saved.cradles.unlocked, cradlesGranted(LEVEL[name]),
					if saved.goals.mapleLane == true then 3 else 0)
				check(name .. ": cradles never fewer than saved; exactly what the City Level grants (3 at level 2, Maple Lane 3)",
					p.cradles.unlocked >= saved.cradles.unlocked and p.cradles.unlocked == wantCradles and cradlesKept(saved, p),
					p.cradles.unlocked)
				check(name .. ": Neighbor Likes = the pre-pass Joy total", Joy.compute(p.plot.items).total == OLD_JOY[name]
					and Rules.publicState(p, LOAD).joy.total == OLD_JOY[name], Joy.compute(p.plot.items).total)
				check(name .. ": cityScore = the back-filled City Level", Rules.cityScore(p) == LEVEL[name]
					and Rules.publicState(p, LOAD).city.level == LEVEL[name], Rules.cityScore(p))
				check(name .. ": land level 1, decorOwned = placed decor", p.land.level == 1 and (function()
					for _, d in p.plot.decor do
						if (p.decorOwned[d.id] or 0) < 1 then
							return false
						end
					end
					return true
				end)())
				if isOld then
					econFresh(name, p, LOAD)
				else
					check(name .. ": a new save keeps its wallet, income clock and shop", p.coins == saved.coins and p.lifetimeCoins == saved.lifetimeCoins
						and p.incomeAt == saved.incomeAt and deepEqual(p.shop, expectedShop(saved.shop)) and p.starterGranted == true)
				end
				-- save -> load -> save -> load never adds an egg and never re-issues a starter
				local a = Rules.deepCopy(saved)
				Rules.onLoad(a, LOAD, seqCtx(LOAD))
				local b = roundTrip(a)
				Rules.onLoad(b, LOAD + 30, seqCtx(LOAD + 30))
				check(name .. ": two loads add no egg", newEggs(eggSet(saved), b) == 0 and eggCount(b) == eggCount(saved), eggCount(b))
			end
		end

		-- 20. old tutorial steps map onto the new list; eggs already held are kept and still work
		do
			local MAP: { [string]: string } = {
				mid_tutorial = "earn_coins", tut_load_bakery_egg = "earn_coins", tut_hatch_bakery = "earn_coins", tut_place_bakery = "earn_coins",
				early_v1 = "hatch_tree", post_tutorial = "done", maple_lane = "done", eggs_and_wishes = "done",
			}
			for name, want in MAP do
				local _, p = load(name, LOAD)
				check(`step map: {name} -> {want}`, p.tutorial.step == want and p.tutorial.done == (want == "done"), p.tutorial.step)
			end
			local total = true
			for old, new in Rules.OLD_STEP_MAP do
				total = total and table.find(Rules.TUTORIAL_STEPS, new) ~= nil and table.find(Rules.TUTORIAL_STEPS, old) == nil
			end
			check("step map: every removed step maps into the new list, no chains", total)
			check("step map: the new step list", table.concat(Rules.TUTORIAL_STEPS, ",")
				== "hatch_cottage,place_cottage,hatch_tree,place_tree,earn_coins,buy_egg,warm_egg,done")
			-- an unknown step id restarts the list and real state carries it forward
			do
				local saved = FIX.mid_tutorial()
				saved.tutorial.step = "mystery_step"
				local p = Rules.deepCopy(saved)
				Rules.onLoad(p, LOAD, seqCtx(LOAD))
				check("step map: an unknown step id lands on the first unmet step (earn_coins)", p.tutorial.step == "earn_coins", p.tutorial.step)
			end
			-- load_bakery_egg: the starter_market stays on the shelf, still loads and hatches; the new steps carry on
			do
				local _, p = load("tut_load_bakery_egg", LOAD)
				check("old load_bakery_egg: starter_market kept on the shelf", #p.shelf == 1 and p.shelf[1].eggType == "starter_market"
					and p.shelf[1].eggUid == "fx_sm")
				local r = Rules.apply(p, "LoadCradle", { cradle = 1, eggUid = "fx_sm" }, seqCtx(LOAD + 1))
				local MS = Eggs.types.starter_market.hatchSeconds -- M13 B40 (D7): 25, was 60
				check("old load_bakery_egg: the kept egg loads (its starter time) and does not count as warm_egg", r.ok
					and p.cradles.slots[1].readyAt == LOAD + 1 + MS and p.tutorial.step == "earn_coins", r.err)
				r = Rules.apply(p, "Hatch", { cradle = 1 }, seqCtx(LOAD + 1 + MS))
				check("old load_bakery_egg: it hatches the Corner Bakery, 0 stamps", r.ok and r.result.buildingId == "corner_bakery"
					and r.result.stampsAdded == 0, r.err)
				-- cottage + oak adjacent = 24/min from the load: 30 coins after 75 s
				Rules.catchUp(p, LOAD + 80, seqCtx(LOAD + 80))
				check("old load_bakery_egg: wallet reaches the Sprout price -> buy_egg", p.tutorial.step == "buy_egg" and p.coins == 32, p.coins)
				r = Rules.apply(p, "BuyEgg", { family = CHEAP, price = Shop.price(CHEAP, 0, Tuning) }, seqCtx(LOAD + 80))
				check("old load_bakery_egg: BuyEgg -> warm_egg", r.ok and p.tutorial.step == "warm_egg", r.err)
				r = Rules.apply(p, "LoadCradle", { cradle = 2, eggUid = r.result and r.result.eggUid }, seqCtx(LOAD + 81))
				check("old load_bakery_egg: warming the bought egg finishes the tutorial", r.ok and p.tutorial.done == true, p.tutorial.step)
			end
			-- hatch_bakery: the warming starter_market stays in its cradle with its timer and hatches
			do
				local saved, p = load("tut_hatch_bakery", LOAD)
				check("old hatch_bakery: starter_market still in cradle 1 with the same timer", cradlesKept(saved, p)
					and deepEqual(saved.cradles.slots[1], p.cradles.slots[1]))
				local r = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "fx_sm" }, seqCtx(LOAD + 1))
				check("old hatch_bakery: it hatches the Corner Bakery", r.ok and r.result.buildingId == "corner_bakery" and p.storage.corner_bakery == 1, r.err)
				r = Rules.apply(p, "Place", { kind = "building", id = "corner_bakery", x = 4, z = 4 }, seqCtx(LOAD + 2))
				check("old hatch_bakery: placing it is fine, step stays earn_coins", r.ok and p.tutorial.step == "earn_coins", p.tutorial.step)
			end
			-- place_bakery: the bakery stays in storage and places
			do
				local saved, p = load("tut_place_bakery", LOAD)
				check("old place_bakery: bakery kept in storage", deepEqual(saved.storage, p.storage) and p.owned.corner_bakery == true)
				local r = Rules.apply(p, "Place", { kind = "building", id = "corner_bakery", x = 4, z = 4 }, seqCtx(LOAD + 1))
				check("old place_bakery: placing it works (Tree-Cottage-Bakery, Neighbor Likes 2: M13 D5)", r.ok
					and Rules.publicState(p, LOAD + 1).joy.total == 2, r.err)
			end
		end

		-- 24. shop history inside a window survives a reload; the next window resets the allowance only
		do
			local saved, p, st = load("rich_shop", LOAD)
			check("rich save: wallet kept plus income for the 200 s away", p.coins >= saved.coins and p.lifetimeCoins - saved.lifetimeCoins == p.coins - saved.coins
				and st.coins == p.coins and st.lifetimeCoins == p.lifetimeCoins, p.coins)
			-- free-build pass (worker 12): no classic row is sold any more. The save's Green / Home / Shop history moves to
			-- profile.shopLegacy untouched (Shop.migrateKeys) and an old client's key is refused; the block below is the
			-- Suburban-pass version, still run while Tuning sells a classic row.
			if Shop.resolveKey(GARDEN, Tuning) == nil then
				check("rich save (free-build): old Green / Home / Shop history moved untouched to shopLegacy",
					type(p.shopLegacy) == "table" and p.shopLegacy.count.Green == 7 and p.shopLegacy.count.Home == 3
						and p.shopLegacy.count.Shop == 1 and p.shopLegacy.bought.Green == 2 and p.shopLegacy.bought.Home == 1
						and p.shopLegacy.bought.Shop == 0 and p.shop.count.Green == nil and p.shop.bought.Green == nil)
				check("rich save (free-build): the cheapest row starts at its base price", Shop.priceFor(p, CHEAP, Tuning) == Shop.price(CHEAP, 0, Tuning))
				expectFail("rich save (free-build): an old client's 'Green' is refused", p, "BuyEgg", { family = "Green", price = 30 }, LOAD, "egg_retired")
			else
			-- the save's Green row is GARDEN after the Suburban-pass rename (lead ruling: the old 7 lifetime purchases are
			-- dropped, the new row starts at its base price; the 2 bought this window move over)
			local green
			for _, o in st.shop.offers do
				if o.family == GARDEN then
					green = o
				end
			end
			check("rich save: shop view shows this window's purchases (" .. GARDEN .. ")", green ~= nil and green.bought == 2
				and green.price == Shop.price(GARDEN, 0, Tuning) and p.shop.count[GARDEN] == 0)
			local lu = Shop.lineup(LOAD_WINDOW, Tuning)[GARDEN]
			if lu == nil then
				table.insert(lines, "SKIP rich save: buying the rest of the " .. GARDEN .. " stock: not in stock in the load window under this Tuning")
			else
				local qty = lu.qty
				local okAll, n = true, 0
				while p.shop.bought[GARDEN] < qty and n < 5 do
					n += 1
					okAll = okAll and Rules.apply(p, "BuyEgg", { family = GARDEN, price = Shop.price(GARDEN, p.shop.count[GARDEN], Tuning) }, seqCtx(LOAD + n)).ok
				end
				check("rich save: the rest of the window's " .. GARDEN .. " stock can be bought", okAll and p.shop.bought[GARDEN] == math.max(qty, 2))
				if p.shop.bought[GARDEN] >= qty then
					local q = roundTrip(p)
					Rules.onLoad(q, LOAD + 10, seqCtx(LOAD + 10))
					expectFail("rich save: allowance kept across a reload inside the window", q, "BuyEgg",
						{ family = GARDEN, price = Shop.price(GARDEN, q.shop.count[GARDEN], Tuning) }, LOAD + 10, "limit_reached")
				end
			end
			-- the next window: the allowance resets, the lifetime count keeps pricing (first window that stocks the row)
			do
				local q = roundTrip(p)
				Rules.onLoad(q, LOAD + 10, seqCtx(LOAD + 10))
				local nextW: number? = nil
				for k = LOAD_WINDOW + 1, LOAD_WINDOW + 50 do
					if Shop.lineup(k, Tuning)[GARDEN] then
						nextW = k
						break
					end
				end
				check("rich save: a later window stocks " .. GARDEN, nextW ~= nil)
				if nextW then
					local nextT = nextW * Tuning.SHOP_WINDOW_SECONDS
					Rules.catchUp(q, nextT, seqCtx(nextT))
					q.coins = math.max(q.coins, 100000)
					local before = q.shop.count[GARDEN]
					local r = Rules.apply(q, "BuyEgg", { family = GARDEN, price = Shop.price(GARDEN, before, Tuning) }, seqCtx(nextT))
					check("rich save: next window resets the allowance, lifetime count keeps pricing", r.ok and q.shop.window == nextW
						and q.shop.bought[GARDEN] == 1 and q.shop.count[GARDEN] == before + 1 and r.result.price == Shop.price(GARDEN, before, Tuning), r.err)
				end
			end
			end -- free-build branch
		end

		-- Maple Lane threshold: still 20 and all three families (no drift). M13 B40 (D5): the oak is a decoration now, so the
		-- Green in these layouts is the Tree Lot (a Green Common that still gives / gets Likes)
		do
			check("maple threshold: Config.MAPLE_LANE_JOY is 20", Config.MAPLE_LANE_JOY == 20)
			local function L(t: { any }): { any }
				local out = {}
				for _, e in t do
					table.insert(out, { id = e[1], x = e[2], z = e[3], r = 0 })
				end
				return out
			end
			-- 2x4 checkerboard, Home/Green only: Charm 20, no Shop
			local hg = L({ { "cozy_cottage", 0, 0 }, { "xm_tree_lot", 0, 1 }, { "xm_tree_lot", 1, 0 }, { "cozy_cottage", 1, 1 },
				{ "cozy_cottage", 2, 0 }, { "xm_tree_lot", 2, 1 }, { "xm_tree_lot", 3, 0 }, { "cozy_cottage", 3, 1 } })
			-- same with one Green swapped for a Shop: Charm 20, all three families
			local hgs = L({ { "cozy_cottage", 0, 0 }, { "xm_tree_lot", 0, 1 }, { "corner_bakery", 1, 0 }, { "cozy_cottage", 1, 1 },
				{ "cozy_cottage", 2, 0 }, { "xm_tree_lot", 2, 1 }, { "xm_tree_lot", 3, 0 }, { "cozy_cottage", 3, 1 } })
			-- all three families, Charm 19 (cross-checked in Python)
			local l19 = L({ { "cozy_cottage", 0, 2 }, { "cozy_cottage", 0, 0 }, { "corner_bakery", 1, 2 }, { "xm_tree_lot", 1, 0 },
				{ "cozy_cottage", 1, 1 }, { "corner_bakery", 0, 1 }, { "xm_tree_lot", 2, 1 }, { "cozy_cottage", 2, 2 } })
			check("maple threshold: 20 without a Shop is not enough", Joy.compute(hg).total == 20 and Joy.mapleLaneMet(hg) == false, Joy.compute(hg).total)
			check("maple threshold: 20 with all three families meets it", Joy.compute(hgs).total == 20 and Joy.mapleLaneMet(hgs) == true, Joy.compute(hgs).total)
			local fam = Joy.familiesPlaced(l19)
			check("maple threshold: 19 with all three families does not", Joy.compute(l19).total == 19 and fam.Home and fam.Green and fam.Shop
				and Joy.mapleLaneMet(l19) == false, Joy.compute(l19).total)
			-- through Rules (themes pass): meeting the old Maple Lane condition unlocks nothing; the City Level decides
			local p = Rules.newProfile(T0)
			p.cradles.slots = { false, false, false }
			p.storage = { cozy_cottage = 4, xm_tree_lot = 4, corner_bakery = 1 }
			local okAll = true
			for _, it in hg do
				okAll = okAll and Rules.apply(p, "Place", { kind = "building", id = it.id, x = it.x, z = it.z }, seqCtx(T0)).ok
			end
			check("maple threshold (Rules): Likes 20 Home+Green, City Level 2 (100 XP), 3 cradles (the level's, not Maple Lane's)", okAll
				and joyOf(p, T0) == 20 and Rules.cityScore(p) == 2 and p.city.xp == 100 and p.cradles.unlocked == 3, p.city.xp)
			Rules.apply(p, "Place", { kind = "building", id = "corner_bakery", x = 7, z = 7 }, seqCtx(T0))
			check("maple threshold (Rules): + lone bakery meets the old condition but unlocks nothing (120 XP, level 2)",
				Joy.mapleLaneMet(p.plot.items) and p.goals.mapleLane == false and p.cradles.unlocked == 3 and p.city.xp == 120)
		end
	end

	-- 16. Studio-only rarity fixture support (Game.debug.forceNextRoll) and client-chosen results ---------------
	-- Game.debug.forceNextRoll keeps a per-player buildingId and, for that player's next matching Hatch, passes a
	-- copy of ctx whose FIRST rand() returns Rules.forcedRand(eggType, buildingId). Rules itself only ever reads
	-- ctx.rand; nothing in the payload can choose a result.
	do
		local function readyProfile(eggType: string): any
			local p, now = baseCity()
			p.cradles.slots[1] = { eggUid = "fr1", eggType = eggType, startedAt = now - 5000, readyAt = now - 1 }
			return p, now
		end
		for _, eggType in { "sprout", "cozy", "market" } do
			local allRoll, allHatch = true, true
			for _, w in Eggs.types[eggType].weights do
				local r = Rules.forcedRand(eggType, w.id)
				allRoll = allRoll and r ~= nil and r >= 0 and r < 1 and Eggs.roll(eggType, r :: number) == w.id
				-- through the real Hatch path: the forced value is the first rand() call, later calls are normal
				local p, now = readyProfile(eggType)
				local res = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "fr1" }, seqCtx(now, { r :: number }))
				allHatch = allHatch and res.ok and res.result.buildingId == w.id and (p.storage[w.id] or 0) >= 1
			end
			check(`forcedRand: every {eggType} building has a value Eggs.roll maps back to it`, allRoll)
			check(`forcedRand: Hatch with that value as first rand() returns each {eggType} building`, allHatch)
		end
		check("forcedRand: refused for starter eggs", Rules.forcedRand("starter_cozy", "cozy_cottage") == nil and Rules.forcedRand("starter_market", "corner_bakery") == nil)
		check("forcedRand: refused for another family / unknown id / unknown egg",
			Rules.forcedRand("sprout", "cozy_cottage") == nil and Rules.forcedRand("cozy", "castle") == nil and Rules.forcedRand("dragon", "oak_tree") == nil)
		check("rollableEgg: building -> its family egg, unknown -> nil",
			Rules.rollableEgg("rainbow_fountain") == "sprout" and Rules.rollableEgg("clocktower_manor") == "cozy"
				and Rules.rollableEgg("book_nook") == "market" and Rules.rollableEgg("castle") == nil)
		-- client-supplied fields that try to pick the result are ignored: the profile ends deep-equal to a plain hatch
		local p1, now = readyProfile("sprout")
		local p2 = Rules.deepCopy(p1)
		local plain = Rules.apply(p1, "Hatch", { cradle = 1, eggUid = "fr1" }, seqCtx(now, { 0.01 }))
		local sneaky = Rules.apply(p2, "Hatch", {
			cradle = 1, eggUid = "fr1", buildingId = "rainbow_fountain", result = "rainbow_fountain", id = "rainbow_fountain",
			rarity = "Rare", forced = "rainbow_fountain", forceNextRoll = "rainbow_fountain", roll = 0.99, rand = 0.99,
			rand01 = 0.99, seed = 1, eggType = "starter_sprout", studioFixture = "forceNextRoll",
		}, seqCtx(now, { 0.01 }))
		check("client fields: plain hatch at rand 0.01 is the oak", plain.ok and plain.result.buildingId == "oak_tree")
		check("client fields: payload naming a Rare still gets the oak", sneaky.ok and sneaky.result.buildingId == "oak_tree"
			and p2.storage.rainbow_fountain == nil and sneaky.result.studioFixture == nil)
		check("client fields: profile identical to the plain hatch", deepEqual(p1, p2))
		-- ctx fields other than rand do not steer Rules either
		local p3 = readyProfile("sprout")
		local c3 = seqCtx(now, { 0.01 })
		c3.forced = "rainbow_fountain"
		c3.forceNextRoll = "rainbow_fountain"
		c3.forcedRoll = { buildingId = "rainbow_fountain" }
		check("ctx: only rand decides the roll", Rules.apply(p3, "Hatch", { cradle = 1, eggUid = "fr1" }, c3).result.buildingId == "oak_tree")
		-- the debug commands are not actions
		local p4 = readyProfile("sprout")
		for _, name in { "forceNextRoll", "loadFixture", "fillPlot", "netSim", "grant", "debug", "advanceClock" } do
			expectFail("not an action: " .. name, p4, name, { cradle = 1, buildingId = "rainbow_fountain" }, now, "bad_action")
		end
		local clean = true
		for _, a in Rules.ACTIONS do
			local l = string.lower(a)
			clean = clean and not (string.find(l, "force", 1, true) or string.find(l, "fixture", 1, true)
				or string.find(l, "debug", 1, true) or string.find(l, "grant", 1, true) or string.find(l, "fill", 1, true)
				or string.find(l, "sim", 1, true))
		end
		check("Rules.ACTIONS has no debug / fixture / grant entry (13 with BuyLand, + BuyDecor (M13P2 B51), + LayRoad / EraseRoad (B54), + Charter (M13P3 B70) = 17)", clean and #Rules.ACTIONS == 17, #Rules.ACTIONS)
	end

	-- 17. simultaneous hatches (three cradles in one frame) and the request gate --------------------------------
	do
		local p, now = baseCity()
		p.cradles.unlocked = 3
		p.cradles.slots = {
			{ eggUid = "sim1", eggType = "sprout", startedAt = now - 400, readyAt = now - 1 },
			{ eggUid = "sim2", eggType = "cozy", startedAt = now - 1000, readyAt = now - 1 },
			{ eggUid = "sim3", eggType = "market", startedAt = now - 2000, readyAt = now },
		}
		local before = storageTotal(p)
		local logBefore = count(p.hatchLog)
		local c = seqCtx(now, { 0.05, 0.5, 0.97 })
		local results = {}
		for i = 1, 3 do
			results[i] = Rules.apply(p, "Hatch", { cradle = i, eggUid = "sim" .. i }, c)
		end
		local allOk, fams = true, {}
		for i, r in results do
			allOk = allOk and r.ok and r.result["repeat"] == false and r.result.eggUid == "sim" .. i
			fams[i] = r.ok and r.result.family
		end
		check("triple hatch: three back-to-back hatches all ok, none a repeat", allOk)
		check("triple hatch: each from its own egg family", fams[1] == "Green" and fams[2] == "Home" and fams[3] == "Shop")
		check("triple hatch: exactly three buildings granted", storageTotal(p) == before + 3, storageTotal(p) - before)
		check("triple hatch: all three cradles empty, three log entries", p.cradles.slots[1] == false and p.cradles.slots[2] == false
			and p.cradles.slots[3] == false and count(p.hatchLog) == logBefore + 3)
		local snap = Rules.deepCopy(p)
		local repeats = true
		for i = 1, 3 do
			local r = Rules.apply(p, "Hatch", { cradle = i, eggUid = "sim" .. i }, c)
			repeats = repeats and r.ok and r.result["repeat"] == true and r.result.buildingId == results[i].result.buildingId
		end
		check("triple hatch: a second triple tap returns the same three, as repeats", repeats)
		check("triple hatch: the repeats granted nothing", deepEqual(snap, p))
		expectFail("triple hatch: retry without eggUid on an emptied cradle", p, "Hatch", { cradle = 2 }, now, "no_egg")
		-- crossed retries (eggUid of cradle 1 sent for cradle 3) still replay, never grant
		local r = Rules.apply(p, "Hatch", { cradle = 3, eggUid = "sim1" }, c)
		check("triple hatch: crossed retry replays cradle 1's result", r.ok and r.result["repeat"] == true and r.result.buildingId == results[1].result.buildingId
			and deepEqual(snap, p))

		-- request gate (Game: key = player, minInterval 0.08, maxWait 0.2)
		local g = Rules.newRateGate(0.08, 0.2)
		local a1, w1 = g.admit("p", 10)
		local a2, w2 = g.admit("p", 10)
		local a3, w3 = g.admit("p", 10)
		local a4 = g.admit("p", 10)
		check("gate: triple tap in one frame admitted at +0, +0.08, +0.16 s", a1 and a2 and a3 and w1 == 0
			and math.abs(w2 - 0.08) < 1e-9 and math.abs(w3 - 0.16) < 1e-9, `{w1} {w2} {w3}`)
		check("gate: a 4th request in that frame is too_fast", a4 == false)
		local aq, wq = g.admit("q", 10)
		check("gate: per player (another key is not queued)", aq and wq == 0)
		local a5, w5 = g.admit("p", 10.3)
		check("gate: after the queue drains a request goes at once", a5 and w5 == 0)
		local spam = Rules.newRateGate(0.08, 0.2)
		local admitted = 0
		for _ = 1, 100 do
			if spam.admit("x", 50) then
				admitted += 1
			end
		end
		check("gate: 100 requests in one frame -> 3 admitted, rest too_fast", admitted == 3, admitted)
		local n, tt = 0, 0
		for _ = 1, 200 do
			tt += 0.01
			if spam.admit("y", tt) then
				n += 1
			end
		end
		-- 200 requests over 2 s: admitted slots run 0.01, 0.09, ... up to 2.0 + 0.2 (queue) -> 28 (Python cross-check)
		check("gate: steady spam is still held to one per 0.08 s", n >= 25 and n <= 28, n)
		local old = Rules.newRateGate(0.08, 0)
		local o1 = old.admit("p", 0)
		local o2 = old.admit("p", 0.05)
		local o3 = old.admit("p", 0.08)
		check("gate: maxWait 0 = the old reject-only limit (refusals do not move the window)", o1 and not o2 and o3)
		old.forget("p")
		check("gate: forget clears a player", (old.admit("p", 0.09)))
	end

	-- ===== Economy pass (E3): starters, income, BuyEgg, replay memory ========================================

	-- 18. starter eggs: exactly two for a new profile, never re-issued ----------------------------------------
	do
		local p = Rules.newProfile(T0)
		check("starters: a new profile holds exactly the two starter eggs", eggCount(p) == 2 and p.starterGranted == true
			and p.cradles.slots[1].eggType == "starter_cozy" and p.cradles.slots[2].eggType == "starter_market") -- M13 B40 (D7)
		local first = Rules.deepCopy(p)
		Rules.onLoad(first, T0, seqCtx(T0))
		check("starters: the first-join load adds no egg", eggCount(first) == 2 and count(eggSet(first)) == 2)
		act(p, "Hatch", { cradle = 1 }, T0)
		act(p, "Hatch", { cradle = 2 }, T0 + 25)
		check("starters: both hatched, cradles empty", p.cradles.slots[1] == false and p.cradles.slots[2] == false and eggCount(p) == 0)
		local known = eggSet(p)
		local r1 = roundTrip(p)
		Rules.onLoad(r1, T0 + 60, seqCtx(T0 + 60)) -- reconnect blip
		local r2 = roundTrip(r1)
		Rules.onLoad(r2, T0 + 7200, seqCtx(T0 + 7200)) -- long absence
		Rules.migrate(r2, T0 + 7300, seqCtx(T0 + 7300))
		Rules.migrate(r2, T0 + 7400, seqCtx(T0 + 7400)) -- migrate x2
		local r3 = Rules.deepCopy(r2) -- deepCopy round trip (a plot move keeps the same profile table)
		Rules.onLoad(r3, T0 + 7500, seqCtx(T0 + 7500))
		check("starters: never re-issued after reload / migrate x2 / deepCopy", eggCount(r3) == 0 and newEggs(known, r3) == 0
			and r3.cradles.slots[1] == false and r3.cradles.slots[2] == false and r3.starterGranted == true)
		-- an old save (no starterGranted field) with empty cradles: marked granted, cradles stay empty
		local old = Rules.deepCopy(p)
		old.starterGranted = nil
		Rules.onLoad(old, T0 + 100, seqCtx(T0 + 100))
		check("starters: an old save is marked granted and gets no egg", old.starterGranted == true and eggCount(old) == 0)
		-- the whole tutorial plus wish claims: the egg count only ever rose through BuyEgg (runTutorial audits each step)
		local t, now = runTutorial(false)
		local before = eggSet(t)
		for _, fam in { "Home", "Green", "Shop" } do
			table.insert(t.wishes[fam].list, { uid = "free_" .. fam, kind = "joy", params = { joy = 0 } })
			act(t, "ClaimWish", { family = fam, uid = "free_" .. fam }, now + 1)
		end
		Rules.catchUp(t, now + 8 * 3600, ctx(now + 8 * 3600))
		check("starters: wish claims and refills after the tutorial add no egg", newEggs(before, t) == 0)
	end

	-- 21. income (M13 B40: the bakery stands in for the oak, a decoration now): catchUp accrues; Place / Move / Store accrue BEFORE the layout changes ------------------------
	do
		local p = Rules.newProfile(T0)
		p.cradles.slots = { false, false, false }
		p.storage = { cozy_cottage = 1, corner_bakery = 1 }
		p.owned = { cozy_cottage = true, corner_bakery = true }
		p.tutorial = { step = "done", done = true }
		Rules.catchUp(p, T0 + 100, ctx(T0 + 100))
		check("income: nothing placed earns nothing", p.coins == 0 and p.incomeAt == T0 + 100)
		local r = act(p, "Place", { kind = "building", id = "cozy_cottage", x = 1, z = 1 }, T0 + 100)
		check("income: placed, nothing paid for time before it stood", r.ok and p.coins == 0, r.err)
		r = act(p, "Store", { x = 1, z = 1 }, T0 + 160)
		check("income: Store pays the 60 s it stood first (10 coins)", r.ok and p.coins == 10, p.coins)
		Rules.catchUp(p, T0 + 1000, ctx(T0 + 1000))
		check("income: a stored building earns nothing afterwards", p.coins == 10, p.coins)
		act(p, "Place", { kind = "building", id = "cozy_cottage", x = 1, z = 1 }, T0 + 1000)
		act(p, "Place", { kind = "building", id = "corner_bakery", x = 6, z = 6 }, T0 + 1000)
		check("income: two commons apart 20/min", rateOf(p) == 20, rateOf(p))
		r = act(p, "Move", { fromX = 6, fromZ = 6, x = 2, z = 1 }, T0 + 1060)
		check("income: Move pays the 60 s at the OLD layout's rate first (+20)", r.ok and p.coins == 30, p.coins)
		check("income: adjacent 24/min (one star each, +20%)", rateOf(p) == 24, rateOf(p))
		Rules.catchUp(p, T0 + 1120, ctx(T0 + 1120))
		check("income: 60 s at 24/min (+24)", p.coins == 54 and p.lifetimeCoins == 54, p.coins)
		local st = Rules.publicState(p, T0 + 1120)
		check("income: publicState coins / lifetime / perMinute / perItem", st.coins == 54 and st.lifetimeCoins == 54 and st.income.perMinute == 24
			and st.income.perItem[1] == 12 and st.income.perItem[2] == 12)
		local snap = Rules.deepCopy(p)
		Rules.catchUp(p, T0 + 1120, ctx(T0 + 1120))
		check("income: catchUp twice at the same time changes nothing", deepEqual(snap, p))
		-- rearranging (keeping the same Likes) earns exactly what standing still earns
		local A, B = Rules.deepCopy(p), Rules.deepCopy(p)
		local spots = { { 1, 2 }, { 2, 1 } } -- both next to the cottage at (1,1)
		local cur = { 2, 1 }
		local okMoves = true
		for i = 1, 10 do
			local to = spots[((i + 1) % 2) + 1]
			okMoves = okMoves and act(A, "Move", { fromX = cur[1], fromZ = cur[2], x = to[1], z = to[2] }, T0 + 1120 + i * 7).ok
			cur = to
		end
		Rules.catchUp(A, T0 + 1300, ctx(T0 + 1300))
		Rules.catchUp(B, T0 + 1300, ctx(T0 + 1300))
		check("income: 10 moves do not duplicate income", okMoves and A.coins == B.coins and A.lifetimeCoins == B.lifetimeCoins
			and B.coins == 54 + 72, `{A.coins} {B.coins}`)
		expectFail("income: a refused Place earns nothing", A, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = 3 }, T0 + 5000, "not_in_storage")
		-- offline: Rules.onLoad pays OFFLINE_INCOME_RATE for at most OFFLINE_INCOME_CAP_SECONDS; blips pay the online rate
		local function away(seconds: number): (any, any)
			local q = Rules.deepCopy(B) -- 24/min, incomeAt = T0 + 1300
			q.lastSeen = T0 + 1300
			local _, summary = Rules.onLoad(q, T0 + 1300 + seconds, seqCtx(T0 + 1300 + seconds))
			return q, summary
		end
		local cap = math.floor(24 * Tuning.OFFLINE_INCOME_RATE * Tuning.OFFLINE_INCOME_CAP_SECONDS / 60)
		local q10, a10 = away(10 * 3600)
		check("offline: 10 h away pays the capped offline amount", q10.coins - B.coins == cap and a10.coins == cap, q10.coins - B.coins)
		local q8 = away(8 * 3600)
		check("offline: 8 h pays the same (cap)", q8.coins == q10.coins)
		local q30, a30 = away(30)
		check("offline: a 30 s blip pays the online rate", q30.coins - B.coins == 12 and a30.coins == 12, q30.coins - B.coins)
		local q2 = away(120)
		check("offline: 2 min away pays the reduced rate", q2.coins - B.coins == math.floor(24 * Tuning.OFFLINE_INCOME_RATE * 2), q2.coins - B.coins)
		check("offline: lifetime grows with the offline coins", q10.lifetimeCoins - B.lifetimeCoins == cap)
	end

	-- 22. BuyEgg ----------------------------------------------------------------------------------------------
	do
		local p, now = baseCity()
		-- free-build economy: the cheapest row sells 1-2 per window. The refusal checks below (replay, stale price, one
		-- coin short, ...) need stock left after the first purchase: start in the first window that offers 2.
		do
			local k0 = Shop.windowIndex(now, Tuning)
			local k = k0
			while k < k0 + 500 and not (Shop.lineup(k, Tuning)[CHEAP] and Shop.lineup(k, Tuning)[CHEAP].qty >= 2) do
				k += 1
			end
			if k ~= k0 then
				now = k * Tuning.SHOP_WINDOW_SECONDS + 1
				p.incomeAt, p.lastSeen = now, now
			end
		end
		local W = Shop.windowIndex(now, Tuning)
		check("buy: the test window offers 2 of the cheapest row", (Shop.lineup(W, Tuning)[CHEAP] or { qty = 0 }).qty >= 2)
		-- M13 round 2: prices round to 5, so the live cheapest row's 2nd price can equal its 1st (20, 20, 25, ...). Start at
		-- the first lifetime count c0 whose NEXT price is higher, so "the price rises" and the stale-price refusal still hold.
		local c0 = 0
		while c0 < 100 and Shop.price(CHEAP, c0 + 1, Tuning) <= Shop.price(CHEAP, c0, Tuning) do
			c0 += 1
		end
		p.shop.count[CHEAP] = c0
		local price0 = Shop.price(CHEAP, c0, Tuning)
		p.coins = price0
		local lifeBefore = p.lifetimeCoins
		local eggsBefore = eggSet(p)
		local r = act(p, "BuyEgg", { family = CHEAP, price = price0 }, now)
		check("buy: exact coins buys the cheapest egg", r.ok and r.grant == true and p.coins == 0 and #p.shelf == 1 and p.shelf[1].eggType == CHEAP_EGG, r.err)
		check("buy: result {eggUid, eggType, family, price, coins}", r.ok and r.result.eggUid == p.shelf[1].eggUid and r.result.eggType == CHEAP_EGG
			and r.result.family == CHEAP and r.result.price == price0 and r.result.coins == 0)
		check("buy: exactly one new egg", newEggs(eggsBefore, p) == 1)
		check("buy: spending never lowers lifetimeCoins", p.lifetimeCoins == lifeBefore)
		check("buy: allowance and lifetime count recorded", p.shop.window == W and p.shop.bought[CHEAP] == 1 and p.shop.count[CHEAP] == c0 + 1)
		expectFail("buy: replayed BuyEgg with no coins left refused", p, "BuyEgg", { family = CHEAP, price = price0 }, now, "not_enough_coins")
		local price1 = Shop.price(CHEAP, c0 + 1, Tuning)
		check("buy: price rises after a purchase (from count " .. c0 .. ")", price1 > price0, price1)
		p.coins = 1000
		local before = Rules.deepCopy(p)
		r = act(p, "BuyEgg", { family = CHEAP, price = price0 }, now)
		check("buy: stale price -> price_changed with the current price, nothing charged", not r.ok and r.err == "price_changed"
			and r.result ~= nil and r.result.price == price1 and deepEqual(before, p), r.err)
		expectFail("buy: missing price", p, "BuyEgg", { family = CHEAP }, now, "price_changed")
		expectFail("buy: price sent as a string", p, "BuyEgg", { family = CHEAP, price = tostring(price1) }, now, "price_changed")
		expectFail("buy: unknown family", p, "BuyEgg", { family = "Pets", price = 10 }, now, "bad_family")
		expectFail("buy: family not a string", p, "BuyEgg", { family = 5, price = 10 }, now, "bad_family")
		p.coins = price1 - 1
		expectFail("buy: one coin short", p, "BuyEgg", { family = CHEAP, price = price1 }, now, "not_enough_coins")
		p.coins = 1000
		local full = Rules.deepCopy(p)
		while #full.shelf < Config.SHELF_CAP do
			table.insert(full.shelf, { eggUid = "full" .. #full.shelf, eggType = "cozy" })
		end
		expectFail("buy: shelf full", full, "BuyEgg", { family = CHEAP, price = price1 }, now, "shelf_full")
		-- the whole cheapest-row stock of this window, then limit_reached (also after a reload inside the window)
		local qty = Shop.lineup(W, Tuning)[CHEAP].qty
		local okAll, n = true, 0
		while p.shop.bought[CHEAP] < qty and n < 20 do
			n += 1
			table.clear(p.shelf) -- M13 round 2: the live stock (8-10) is above SHELF_CAP (6); the shelf is emptied between buys
			okAll = okAll and act(p, "BuyEgg", { family = CHEAP, price = Shop.price(CHEAP, p.shop.count[CHEAP], Tuning) }, now).ok
		end
		table.clear(p.shelf)
		check("buy: the window's whole cheapest-row stock can be bought", okAll and p.shop.bought[CHEAP] == qty, p.shop.bought[CHEAP])
		expectFail("buy: limit reached", p, "BuyEgg", { family = CHEAP, price = Shop.price(CHEAP, p.shop.count[CHEAP], Tuning) }, now, "limit_reached")
		local rt = roundTrip(p)
		table.clear(rt.shelf)
		expectFail("buy: limit kept across a reload in the same window", rt, "BuyEgg",
			{ family = CHEAP, price = Shop.price(CHEAP, rt.shop.count[CHEAP], Tuning) }, now + 1, "limit_reached")
		local nextT = Shop.windowEndsAt(now, Tuning)
		local count0 = p.shop.count[CHEAP]
		table.clear(p.shelf)
		r = act(p, "BuyEgg", { family = CHEAP, price = Shop.price(CHEAP, count0, Tuning) }, nextT)
		check("buy: next window resets the allowance, not the lifetime count", r.ok and p.shop.window == W + 1 and p.shop.bought[CHEAP] == 1
			and p.shop.count[CHEAP] == count0 + 1, r.err)
		-- a window where the Market Street egg is not offered (free-build pass: no classic row is sold; use the rarest row)
		-- (M10: the last of Shop.rows is now the seasonal Christmas row, refused bad_family off-season; use the ladder's last)
		-- M13 round 2: every live row has chance 1.0 (always in stock), so the not_in_stock rule runs on a spec-local copy of
		-- the live table with the ladder's last row at chance 0.5, through the same pure Shop.canBuy that BuyEgg calls
		-- (Rules reads the shared Tuning; the BuyEgg path itself is covered by the purchases above)
		local SPARSE = if Shop.resolveKey(MARKET, Tuning) then MARKET else Tuning.SHOP_LADDER[#Tuning.SHOP_LADDER]
		local T2 = Rules.deepCopy(Tuning)
		T2.SHOP[SPARSE].chance = 0.5
		local missT: number? = nil
		for k = W, W + 500 do
			if Shop.lineup(k, T2)[SPARSE] == nil then
				missT = k * T2.SHOP_WINDOW_SECONDS + 1
				break
			end
		end
		check("buy: some window does not offer the " .. SPARSE .. " egg (spec table: chance 0.5)", missT ~= nil)
		if missT then
			local q = Rules.deepCopy(p)
			q.rebirths = 99 -- past every unlock tier (M13 D1: locked is refused before not_in_stock)
			q.coins = 10 ^ 12
			table.clear(q.shelf)
			local okS, errS = Shop.canBuy(q, SPARSE, missT :: number, #q.shelf, T2, Config)
			check("buy: not in stock (Shop.canBuy, spec table)", okS == false and errS == "not_in_stock", errS)
		end
		-- price steps are capped
		local base = Tuning.SHOP[CHEAP].base
		local SM = cheapStepsMax()
		local maxP = Shop.price(CHEAP, SM, Tuning)
		check("buy: price capped after PRICE_STEPS_MAX purchases", Shop.price(CHEAP, SM + 20, Tuning) == maxP
			and maxP <= base * (1 + cheapStep() * SM) + Tuning.PRICE_ROUND_TO / 2, maxP)
		local c = baseCity()
		c.coins = 10000
		c.shop.count[CHEAP] = SM
		local b1 = act(c, "BuyEgg", { family = CHEAP, price = maxP }, now)
		local b2 = act(c, "BuyEgg", { family = CHEAP, price = maxP }, now)
		check("buy: at the cap two purchases cost the same", b1.ok and b2.ok and b1.result.price == maxP and b2.result.price == maxP)
		check("buy: BuyEgg is an action", table.find(Rules.ACTIONS, "BuyEgg") ~= nil)
	end

	-- 23. BuyEgg replay memory (Game keeps one per server; pure) ---------------------------------------------
	do
		local mem = Rules.newNonceMemory(10)
		check("nonce: unknown nonce -> nil", mem.get("p", "n1") == nil)
		mem.put("p", "n1", { ok = true, result = { eggUid = "x" } })
		check("nonce: a repeat returns the first reply", mem.get("p", "n1").result.eggUid == "x")
		check("nonce: per player", mem.get("q", "n1") == nil)
		for i = 2, 11 do
			mem.put("p", "n" .. i, { ok = true })
		end
		check("nonce: keeps the last 10 only", mem.get("p", "n1") == nil and mem.get("p", "n2") ~= nil and mem.get("p", "n11") ~= nil)
		mem.put("p", 5, { ok = true })
		mem.put("p", string.rep("x", 65), { ok = true })
		check("nonce: non-string / oversized nonces are ignored", mem.get("p", 5) == nil and mem.get("p", string.rep("x", 65)) == nil)
		mem.forget("p")
		check("nonce: forget clears a player", mem.get("p", "n11") == nil)
	end

	-- 24. integration fix: shop offers carry the hatch time an egg bought now would take (first random egg: 60 s) --
	do
		local p = Rules.newProfile(T0)
		local function offerSecs(q: any, fam: string): any
			for _, o in Rules.publicState(q, T0).shop.offers do
				if o.family == fam then
					return o.hatchSeconds
				end
			end
			return nil
		end
		if Shop.resolveKey(GARDEN, Tuning) then
			check("shop view: first random Garden Park (sprout) egg is offered at the first-random time",
				offerSecs(p, GARDEN) == Config.FIRST_RANDOM_HATCH_SECONDS, offerSecs(p, GARDEN))
			p.firstRandomDone.Green = true
			check("shop view: later Garden Park eggs at the egg's own time", offerSecs(p, GARDEN) == Eggs.types.sprout.hatchSeconds, offerSecs(p, GARDEN))
			check("shop view: every offer has a hatch time", offerSecs(p, COTTAGE) ~= nil and offerSecs(p, MARKET) ~= nil)
		else
			-- free-build pass: the same promise on the cheapest row's egg (first egg of its key, then its own time)
			local key = Eggs.firstKey(CHEAP_EGG) :: string
			check("shop view: the first " .. CHEAP_EGG .. " egg is offered at its first-egg time",
				offerSecs(p, CHEAP) == Eggs.hatchSeconds(CHEAP_EGG, false), offerSecs(p, CHEAP))
			p.firstRandomDone[key] = true
			check("shop view: later " .. CHEAP_EGG .. " eggs at the egg's own time", offerSecs(p, CHEAP) == Eggs.hatchSeconds(CHEAP_EGG, true), offerSecs(p, CHEAP))
		end
		local all = true
		for _, f in Shop.families(Tuning) do
			-- M10: a seasonal row (event) is not in the view outside its event (ShopSpec / section 42 cover it)
			all = all and (Tuning.SHOP[f].event ~= nil or type(offerSecs(p, f)) == "number")
		end
		check("shop view: every Tuning row (outside a seasonal row's event: every ladder row) has a hatch time", all)
	end

	-- ===== Themes pass (T3, docs/CITY_LEVEL.md): City Level, land, decor ownership, themed eggs and books, signatures ====

	local function eventsOf(r: any, kind: string): { any }
		local out = {}
		for _, e in (r and r.result and r.result.events) or {} do
			if e.kind == kind then
				table.insert(out, e)
			end
		end
		return out
	end
	local function decorCountOf(p: any, id: string): number
		local n = 0
		for _, d in p.plot.decor do
			if d.id == id then
				n += 1
			end
		end
		return n
	end
	-- copies of every building id: storage + placed
	local function copies(p: any): { [string]: number }
		local out: { [string]: number } = {}
		for id, n in p.storage do
			out[id] = (out[id] or 0) + n
		end
		for _, it in p.plot.items do
			out[it.id] = (out[it.id] or 0) + 1
		end
		return out
	end

	-- 25. themes-pass fixtures (same tables as src/server/Fixtures.luau (k)-(o); keep in step) -----------------------
	do
		local S = T0 + 90000
		local LOAD = S + 200
		local function hatchEntry(id: string, wasOwned: boolean, stamps: number, n: number): any
			return { id = id, wasOwned = wasOwned, stamps = stamps, n = n }
		end
		local function econBase(): any
			return {
				v = 1,
				tutorial = { step = "done", done = true },
				plot = { items = {}, decor = {} },
				storage = {},
				owned = {},
				cradles = { unlocked = 2, slots = { false, false, false } },
				shelf = {},
				hatchLog = {
					starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
					starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
				},
				firstRandomDone = { Home = true, Green = true, Shop = true },
				stamps = { Home = 1, Green = 2, Shop = 0 },
				wishes = { Home = { list = {}, nextRefillAt = 0 }, Green = { list = {}, nextRefillAt = 0 }, Shop = { list = {}, nextRefillAt = 0 } },
				goals = { mapleLane = false, brickPath = false },
				guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
				settings = { reducedMotion = false },
				visits = 0,
				lastSeen = S,
				coins = 300,
				lifetimeCoins = 900,
				incomeAt = S,
				incomeRemainder = 0,
				starterGranted = true,
				shop = { window = 0, bought = { Green = 0, Home = 0, Shop = 0 }, count = { Green = 3, Home = 1, Shop = 0 } },
			}
		end
		local FX: { [string]: () -> any } = {}
		FX.decor_placed = function(): any
			local p = econBase()
			p.plot.items = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "corner_bakery", x = 4, z = 4, r = 0 } }
			p.plot.decor = {
				{ id = "flowerbed", x = 3, z = 5, r = 0 }, { id = "flowerbed", x = 1, z = 1, r = 0 },
				{ id = "bench", x = 5, z = 5, r = 1 }, { id = "path", x = 6, z = 6, r = 0 },
			}
			p.storage = { fruit_stand = 1 }
			p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, fruit_stand = true }
			p.wishes.Green.list = { { uid = "fx_d1", kind = "decor", params = { decor = "bench", count = 1 } } }
			p.wishes.Shop.list = { { uid = "fx_d2", kind = "decor", params = { decor = "lamp_post", count = 1 } } }
			p.wishes.Home.list = { { uid = "fx_d3", kind = "joy", params = { joy = 9 } } }
			p.wishes.Home.nextRefillAt, p.wishes.Green.nextRefillAt, p.wishes.Shop.nextRefillAt = S + 900, S + 900, S + 900
			return p
		end
		FX.maple_holder = function(): any
			local p = econBase()
			p.plot.items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 4, z = 4, r = 0 } }
			p.storage = { cozy_cottage = 3, oak_tree = 3, corner_bakery = 1 }
			p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true }
			p.cradles = { unlocked = 3, slots = { false, false, { eggUid = "fx_mh", eggType = "sprout", startedAt = S - 10, readyAt = S + 290 } } }
			p.goals = { mapleLane = true, brickPath = true }
			return p
		end
		FX.themed_collector = function(): any
			local p = econBase()
			p.plot.items = {
				{ id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 2, z = 4, r = 0 },
				{ id = "md_maple_bungalow", x = 4, z = 4, r = 0 }, { id = "md_corner_cafe", x = 4, z = 3, r = 0 },
				{ id = "ww_adobe_casita", x = 1, z = 1, r = 0 }, { id = "md_lantern_lofts", x = 4, z = -1, r = 2 },
			}
			p.plot.decor = { { id = "bench", x = 0, z = 0, r = 0 } }
			p.storage = { md_lantern_lofts = 1, ww_goldwind_mill = 1, flower_garden = 1 }
			p.owned = {
				cozy_cottage = true, oak_tree = true, flower_garden = true, md_maple_bungalow = true, md_corner_cafe = true,
				ww_adobe_casita = true, md_lantern_lofts = true, ww_goldwind_mill = true,
			}
			p.cradles = { unlocked = 3, slots = { false, false, false } }
			p.shelf = { { eggUid = "fx_t1", eggType = "wildwest" } }
			p.firstRandomDone = { Home = true, Green = true, Shop = true, wildwest = true, modern = true }
			p.stamps = { Home = 4, Green = 6, Shop = 2, wildwest = 13, modern = 31 }
			p.coins, p.lifetimeCoins = 2500, 40000
			p.land = { level = 2 }
			p.decorOwned = { bench = 2 }
			p.city = {
				xp = 290, level = 4, placedPeak = 6, landLevel = 2,
				distinct = {
					cozy_cottage = true, oak_tree = true, flower_garden = true, md_maple_bungalow = true, md_corner_cafe = true,
					ww_adobe_casita = true, md_lantern_lofts = true,
				},
				signatures = { md_lantern_lofts = true },
				tiers = { ["modern:Rare"] = true },
			}
			return p
		end
		FX.expanded_city = function(): any
			local p = econBase()
			p.plot.items = {
				{ id = "cozy_cottage", x = 0, z = -4, r = 0 }, { id = "oak_tree", x = 1, z = -4, r = 0 },
				{ id = "corner_bakery", x = 2, z = -4, r = 0 }, { id = "flower_garden", x = 3, z = -3, r = 0 },
				{ id = "cozy_cottage", x = 5, z = 6, r = 0 },
			}
			p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, flower_garden = true }
			p.cradles = { unlocked = 3, slots = { false, false, false } }
			p.firstRandomDone = { Home = true, Green = true, Shop = true, wildwest = false, modern = false }
			p.stamps = { Home = 1, Green = 2, Shop = 0, wildwest = 0, modern = 0 }
			p.land = { level = 3 }
			p.decorOwned = {}
			p.city = {
				xp = 140, level = 3, placedPeak = 5, landLevel = 3,
				distinct = { cozy_cottage = true, oak_tree = true, corner_bakery = true, flower_garden = true },
				signatures = {}, tiers = {},
			}
			return p
		end
		FX.expanded_broken = function(): any
			local p = econBase()
			p.plot.items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 3, z = -2, r = 0 }, { id = "corner_bakery", x = 8, z = 4, r = 0 } }
			p.plot.decor = { { id = "hedge", x = 0, z = -1, r = 0 } }
			p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true }
			p.land = { level = 1 }
			return p
		end
		-- M14 P1 (lead ruling on F1, item 5): expanded_broken's cells now lie on level 1; the repair path keeps a fixture
		-- with cells off the M14 level 1 (x -2, x 9, z -3); same shape as Fixtures.saves.expanded_broken_m14
		FX.expanded_broken_m14 = function(): any
			local p = econBase()
			p.plot.items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = -2, z = 2, r = 0 }, { id = "corner_bakery", x = 9, z = 4, r = 0 } }
			p.plot.decor = { { id = "hedge", x = 0, z = -3, r = 0 } }
			p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true }
			p.land = { level = 1 }
			return p
		end
		local EXPECT: { [string]: { level: number, land: number, unlocked: number, xp: number } } = {
			-- free-build economy: cradles 3 / 4 / 5 at City Level 2 / 4 / 7, granted on load without any XP change; a Maple
			-- Lane holder's XP is raised only to the 3rd-cradle threshold (now LEVELS[2] = 40, its back-fill is already 50)
			decor_placed = { level = 2, land = 1, unlocked = 3, xp = 70 },
			maple_holder = { level = 2, land = 1, unlocked = 3, xp = 50 },
			themed_collector = { level = 4, land = 2, unlocked = 4, xp = 290 },
			expanded_city = { level = 3, land = 3, unlocked = 3, xp = 140 },
			-- M14 P1: all three buildings now stand on level 1: 3 commons 30 + peak 3 x 10 = 60 (was 40 with one kept)
			expanded_broken = { level = 2, land = 1, unlocked = 3, xp = 60 },
		}
		local function load(name: string, now: number): (any, any, any, { any })
			local saved = FX[name]()
			local p = Rules.deepCopy(saved)
			local events = Rules.onLoad(p, now, seqCtx(now))
			return saved, p, Rules.publicState(p, now), events
		end

		for _, name in { "decor_placed", "maple_holder", "themed_collector", "expanded_city", "expanded_broken" } do
			local e = EXPECT[name]
			local saved, p, st = load(name, LOAD)
			check(name .. ": City Level / XP / land / cradles as expected", st.city.level == e.level and p.city.xp == e.xp
				and st.land.level == e.land and p.cradles.unlocked == e.unlocked and Rules.cityScore(p) == e.level,
				`{st.city.level} {p.city.xp} {st.land.level} {p.cradles.unlocked}`)
			local before, after = copies(saved), copies(p)
			check(name .. ": every building copy kept (placed + storage)", deepEqual(before, after))
			check(name .. ": eggs, coins, stamps, shop, hatchLog kept", deepEqual(saved.shelf, p.shelf) and cradlesKept(saved, p)
				and p.coins >= saved.coins and p.lifetimeCoins >= saved.lifetimeCoins and deepEqual(expectedShop(saved.shop), p.shop)
				and deepEqual(saved.hatchLog, p.hatchLog) and (function()
					for k, v in saved.stamps do
						if p.stamps[k] ~= v then
							return false
						end
					end
					return p.stamps.wildwest ~= nil and p.stamps.modern ~= nil
				end)())
			local okDecor = true
			for _, d in p.plot.decor do
				okDecor = okDecor and (p.decorOwned[d.id] or 0) >= 1
			end
			check(name .. ": every placed decor is owned", okDecor)
			local once = Rules.deepCopy(p)
			Rules.migrate(p, LOAD + 50, seqCtx(LOAD + 50))
			check(name .. ": migrate again changes nothing", deepEqual(once, p))
			local q = roundTrip(p)
			Rules.onLoad(q, LOAD + 60, seqCtx(LOAD + 60))
			check(name .. ": save -> load keeps City Level, land, decorOwned, plot", deepEqual(q.city, p.city) and deepEqual(q.land, p.land)
				and deepEqual(q.decorOwned, p.decorOwned) and deepEqual(q.plot, p.plot))
		end

		-- decor_placed: placed decor stays placed and owned; met decor goal kept + claimable; unmet decor / joy goals retired
		do
			local saved, p, st = load("decor_placed", LOAD)
			check("decor_placed: decor still placed exactly as saved", deepEqual(saved.plot.decor, p.plot.decor))
			check("decor_placed: decorOwned = placed counts", deepEqual(p.decorOwned, { flowerbed = 2, bench = 1, path = 1 }))
			local inv = {}
			for _, d in st.inventory.decor do
				inv[d.id] = d
			end
			check("decor_placed: inventory shows owned / placed / 0 available", inv.flowerbed and inv.flowerbed.owned == 2 and inv.flowerbed.placed == 2
				and inv.flowerbed.count == 0 and inv.bench.count == 0)
			local kept, gone = false, true
			for _, fam in { "Home", "Green", "Shop" } do
				for _, w in p.wishes[fam].list do
					kept = kept or w.uid == "fx_d1"
					gone = gone and w.uid ~= "fx_d2" and w.uid ~= "fx_d3" and w.kind ~= "joy"
				end
			end
			check("decor_placed: the met bench goal kept, the unmet lamp goal and the joy goal retired", kept and gone)
			local payDp = goalPay(p)
			local r = Rules.apply(p, "ClaimWish", { family = "Green", uid = "fx_d1" }, seqCtx(LOAD + 1))
			check("decor_placed: the met old decor goal pays its coins", r.ok and r.result.coinsAdded == payDp, r.err)
			-- store a flowerbed: back in the inventory; place it again: consumed; a third flowerbed: not owned
			r = Rules.apply(p, "Store", { x = 1, z = 1 }, seqCtx(LOAD + 2))
			local st2 = Rules.publicState(p, LOAD + 2)
			local fb
			for _, d in st2.inventory.decor do
				if d.id == "flowerbed" then
					fb = d
				end
			end
			check("decor: Store returns a decor to the inventory (owned unchanged)", r.ok and p.decorOwned.flowerbed == 2 and fb and fb.count == 1)
			r = Rules.apply(p, "Place", { kind = "decor", id = "flowerbed", x = 0, z = 7 }, seqCtx(LOAD + 3))
			check("decor: placing an owned copy consumes it from the inventory", r.ok and decorCountOf(p, "flowerbed") == 2)
			expectFail("decor: no copy left -> not_owned", p, "Place", { kind = "decor", id = "flowerbed", x = 1, z = 7 }, LOAD + 4, "not_owned")
			expectFail("decor: never owned -> not_owned", p, "Place", { kind = "decor", id = "lamp_post", x = 1, z = 7 }, LOAD + 4, "not_owned")
			expectFail("decor: unknown id -> bad_id", p, "Place", { kind = "decor", id = "fountain", x = 1, z = 7 }, LOAD + 4, "bad_id")
			check("decor: moving decor is free and keeps ownership", Rules.apply(p, "Move", { fromX = 5, fromZ = 5, x = 5, z = 6 }, seqCtx(LOAD + 5)).ok
				and p.decorOwned.bench == 1)
			local g = Rules.devGrant(p, { decor = { lamp_post = 1 } }, seqCtx(LOAD + 6))
			check("decor: devGrant (Studio QA only) adds owned decor", g.ok and p.decorOwned.lamp_post == 1)
			check("decor: devGrant refuses an unknown decor", not Rules.devGrant(p, { decor = { castle = 1 } }, seqCtx(LOAD + 6)).ok)
			check("decor: the granted lamp places", Rules.apply(p, "Place", { kind = "decor", id = "lamp_post", x = 1, z = 7 }, seqCtx(LOAD + 7)).ok)
		end

		-- maple_holder: keeps 3 cradles and its warming 3rd-cradle egg; level 3 guaranteed
		do
			local _, p = load("maple_holder", LOAD)
			check("maple_holder: goal kept, 3 cradles, egg still warming in cradle 3", p.goals.mapleLane == true and p.cradles.unlocked == 3
				and p.cradles.slots[3] and p.cradles.slots[3].eggUid == "fx_mh")
			check("maple_holder: XP never lowered, at least the 3rd-cradle threshold (back-fill 50 >= LEVELS[2] = 40)", p.city.xp == 50
				and p.city.xp >= CityLevel.LEVELS[CityLevel.CRADLE3_LEVEL], p.city.xp)
			-- an existing city below the threshold with the goal set is raised on load too (damaged / hand-edited save)
			local q = FX.maple_holder()
			q.city = { xp = 10, level = 1, placedPeak = 1, distinct = { cozy_cottage = true }, signatures = {}, tiers = {}, landLevel = 1 }
			Rules.onLoad(q, LOAD, seqCtx(LOAD))
			check("maple_holder: an existing low city is raised to the 3rd-cradle level (2, 40 XP)", q.city.level == CityLevel.CRADLE3_LEVEL
				and q.city.xp == CityLevel.LEVELS[CityLevel.CRADLE3_LEVEL] and q.cradles.unlocked == 3, q.city.xp)
		end

		-- themed_collector: city kept as saved; signature moments once per id; themed hatch; tiered picks
		do
			local saved, p = load("themed_collector", LOAD)
			-- eight-egg pass: load adds the new books / first-egg flags at 0 / false; every saved key must be unchanged
			local function keptKeys(old: any, new: any): boolean
				for k, v in old do
					if not deepEqual(v, new[k]) then
						return false
					end
				end
				return true
			end
			check("themed: city, books, flags, land kept as saved", deepEqual(saved.city, p.city) and keptKeys(saved.stamps, p.stamps)
				and keptKeys(saved.firstRandomDone, p.firstRandomDone) and p.land.level == 2 and p.decorOwned.bench == 2)
			check("themed: the Mythic in the bought strip (4, -1) stays placed", p.plot.items[6].id == "md_lantern_lofts" and p.plot.items[6].z == -1)
			-- signature: first placement of the Goldwind Mill
			local r = Rules.apply(p, "Place", { kind = "building", id = "ww_goldwind_mill", x = 6, z = -2 }, seqCtx(LOAD + 1))
			local sig = eventsOf(r, "signature")
			check("signature: first Place of a signature building -> one event {id, x, z}, saved", r.ok and #sig == 1
				and sig[1].id == "ww_goldwind_mill" and sig[1].x == 6 and sig[1].z == -2 and r.grant == true
				and p.city.signatures.ww_goldwind_mill == true, r.err)
			check("signature: the mill also adds Mythic first-place XP", p.city.distinct.ww_goldwind_mill == true)
			r = Rules.apply(p, "Move", { fromX = 6, fromZ = -2, x = 6, z = -1 }, seqCtx(LOAD + 2))
			check("signature: never on Move", r.ok and #eventsOf(r, "signature") == 0)
			Rules.apply(p, "Store", { x = 6, z = -1 }, seqCtx(LOAD + 3))
			r = Rules.apply(p, "Place", { kind = "building", id = "ww_goldwind_mill", x = 6, z = -2 }, seqCtx(LOAD + 4))
			check("signature: never on re-place of the same building", r.ok and #eventsOf(r, "signature") == 0)
			local q = roundTrip(p)
			local loadEvents = Rules.onLoad(q, LOAD + 100, seqCtx(LOAD + 100))
			check("signature: never on load / reconnect", countKind(loadEvents, "signature") == 0)
			Rules.apply(q, "Store", { x = 6, z = -2 }, seqCtx(LOAD + 101))
			r = Rules.apply(q, "Place", { kind = "building", id = "ww_goldwind_mill", x = 6, z = -2 }, seqCtx(LOAD + 102))
			check("signature: never on re-place after a reconnect", r.ok and #eventsOf(r, "signature") == 0)
			r = Rules.apply(q, "Place", { kind = "building", id = "md_lantern_lofts", x = 5, z = -2 }, seqCtx(LOAD + 103))
			check("signature: a second copy of an already-seen id plays nothing", r.ok and #eventsOf(r, "signature") == 0)
			r = Rules.apply(q, "Place", { kind = "building", id = "flower_garden", x = 0, z = 7 }, seqCtx(LOAD + 104))
			check("signature: a building without a signature never sends one", r.ok and #eventsOf(r, "signature") == 0)

			-- themed hatch: the Wild West egg on the shelf (first themed egg already spent -> full time)
			local secs = Eggs.types.wildwest.hatchSeconds
			r = Rules.apply(q, "LoadCradle", { cradle = 1, eggUid = "fx_t1" }, seqCtx(LOAD + 110))
			check("themed: a second Wild West egg warms for the full time", r.ok and q.cradles.slots[1].readyAt == LOAD + 110 + secs, r.err)
			local fam0 = { Home = q.stamps.Home, Green = q.stamps.Green, Shop = q.stamps.Shop }
			local ww0 = q.stamps.wildwest
			r = Rules.apply(q, "Hatch", { cradle = 1, eggUid = "fx_t1" }, seqCtx(LOAD + 110 + secs, { 0.01 }))
			check("themed: hatch rolls a Wild West building (Adobe Casita at 0.01, owned: +2 wildwest)", r.ok and r.result.buildingId == "ww_adobe_casita"
				and r.result.theme == "wildwest" and q.stamps.wildwest == ww0 + 2 and q.stamps.Home == fam0.Home and q.stamps.Green == fam0.Green
				and q.stamps.Shop == fam0.Shop, r.err)

			-- tiered picks from the theme books (Tuning.THEME_PICK_COST via Blueprint.costFor)
			local c = Tuning.THEME_PICK_COST
			q.stamps.wildwest = c.Rare
			r = Rules.apply(q, "BlueprintPick", { book = "wildwest", id = "ww_general_store" }, seqCtx(LOAD + 5000))
			check("pick: a Wild West Rare costs the Rare price", r.ok and q.stamps.wildwest == 0 and q.storage.ww_general_store == 1
				and r.result.cost == c.Rare, r.err)
			q.stamps.modern = c.Legendary - 1
			expectFail("pick: a Legendary one stamp short", q, "BlueprintPick", { book = "modern", id = "md_balcony_row" }, LOAD + 5001, "not_enough_stamps")
			q.stamps.modern = c.Legendary
			check("pick: the Legendary at its price", Rules.apply(q, "BlueprintPick", { book = "modern", id = "md_balcony_row" }, seqCtx(LOAD + 5002)).ok
				and q.stamps.modern == 0)
			q.stamps.modern = c.Celestial - 1
			expectFail("pick: a Celestial one stamp short", q, "BlueprintPick", { theme = "modern", id = "md_aurora_tower" }, LOAD + 5003, "not_enough_stamps")
			q.stamps.modern = c.Celestial
			check("pick: the Celestial at its price (theme = alias of book)", Rules.apply(q, "BlueprintPick", { theme = "modern", id = "md_aurora_tower" },
				seqCtx(LOAD + 5004)).ok and q.stamps.modern == 0 and q.owned.md_aurora_tower == true)
			q.stamps.wildwest = 500
			q.stamps.Home = 500
			expectFail("pick: a classic building from a theme book", q, "BlueprintPick", { book = "wildwest", id = "cozy_cottage" }, LOAD + 5005, "bad_pick")
			expectFail("pick: a themed Home from the classic Home book", q, "BlueprintPick", { family = "Home", id = "ww_adobe_casita" }, LOAD + 5005, "bad_pick")
			expectFail("pick: a Modern building from the Wild West book", q, "BlueprintPick", { book = "wildwest", id = "md_corner_cafe" }, LOAD + 5005, "bad_pick")
			expectFail("pick: unknown book", q, "BlueprintPick", { book = "space", id = "ww_adobe_casita" }, LOAD + 5005, "bad_pick")
			r = Rules.apply(q, "BlueprintPick", { book = "wildwest", id = "ww_goldwind_mill" }, seqCtx(LOAD + 5006))
			check("pick: a Mythic costs the Mythic price", r.ok and q.stamps.wildwest == 500 - c.Mythic, r.err)
			r = Rules.apply(q, "BlueprintPick", { family = "Home", id = "clocktower_manor" }, seqCtx(LOAD + 5007))
			check("pick: the classic book still costs 24 (old payload shape)", r.ok and q.stamps.Home == 500 - Config.BLUEPRINT_COST, r.err)
		end

		-- expanded_city round-trips; expanded_broken is repaired by returning out-of-bounds things, never deleting
		do
			local saved, p = load("expanded_city", LOAD)
			check("expanded: land 3 city loads unchanged (cells z -4..-3 valid at level 3)", deepEqual(saved.plot, p.plot) and deepEqual(saved.storage, p.storage)
				and deepEqual(saved.city, p.city))
			check("expanded: Neighbor Likes on the bought strips (cottage + oak side by side at z = -4: 0, M13 D5: was 2; top-up 4)",
				Rules.publicState(p, LOAD).joy.total == 0 and p.incomeLegacy == 4, Rules.publicState(p, LOAD).joy.total)
			check("expanded: a move inside level 3 bounds is fine", Rules.apply(p, "Move", { fromX = 5, fromZ = 6, x = 7, z = -4 }, seqCtx(LOAD + 1)).ok)
			-- M14 P1: level 3 is x -2..9, z -8..7 (was 0..7, -4..7)
			expectFail("expanded: z = -9 is outside level 3", p, "Move", { fromX = 7, fromZ = -4, x = 7, z = -9 }, LOAD + 2, "out_of_bounds")
			expectFail("expanded: x = -3 needs level 4", p, "Move", { fromX = 7, fromZ = -4, x = -3, z = 0 }, LOAD + 2, "out_of_bounds")
			-- M14 P1: expanded_broken's cells (x 8, z -2, z -1 on level 1) lie on the NEW level 1: they now load and stay
			local saved1, k = load("expanded_broken", LOAD)
			check("m14 expanded_broken now fits level 1: every item and the hedge stay placed", #k.plot.items == 3 and #k.plot.decor == 1
				and deepEqual(copies(saved1), copies(k)))
			-- the repair path keeps its own fixture: cells off the M14 level 1 (x -2, x 9, z -3)
			local saved2, b = load("expanded_broken_m14", LOAD)
			check("broken: out-of-bounds buildings back in storage, in-bounds one stays", #b.plot.items == 1 and b.plot.items[1].id == "cozy_cottage"
				and b.storage.oak_tree == 1 and b.storage.corner_bakery == 1)
			check("broken: out-of-bounds decor back in the inventory (owned)", #b.plot.decor == 0 and b.decorOwned.hedge == 1)
			check("broken: nothing deleted (every building copy kept)", deepEqual(copies(saved2), copies(b)))
		end
	end

	-- 26. City Level through Rules: the tutorial city, no farming by moves / stores / swaps / reloads ---------------------
	do
		local p, now = baseCity()
		p.storage = { fruit_stand = 1, oak_tree = 2 }
		local start = p.city.xp
		local r = act(p, "Place", { kind = "building", id = "oak_tree", x = 0, z = 0 }, now)
		check("level: a 4th building standing adds the peak only (oak already collected)", r.ok and p.city.xp == start + CityLevel.XP.PEAK
			and #eventsOf(r, "city_xp") == 1, p.city.xp)
		local xp = p.city.xp
		local ok = true
		-- swap two buildings by moves (oak (0,0) <-> cottage (3,4) through a free cell)
		ok = ok and act(p, "Move", { fromX = 0, fromZ = 0, x = 7, z = 7 }, now + 1).ok
		ok = ok and act(p, "Move", { fromX = 3, fromZ = 4, x = 0, z = 0 }, now + 2).ok
		ok = ok and act(p, "Move", { fromX = 7, fromZ = 7, x = 3, z = 4 }, now + 3).ok
		check("level: swapping two buildings never adds XP", ok and p.city.xp == xp)
		for i = 1, 20 do
			act(p, "Store", { x = 0, z = 0 }, now + 10 + i)
			local rr = act(p, "Place", { kind = "building", id = "cozy_cottage", x = 0, z = 0 }, now + 10 + i)
			ok = ok and rr.ok and #eventsOf(rr, "city_xp") == 0 and #eventsOf(rr, "city_level") == 0
		end
		check("level: store + re-place the same copy 20 times: no XP, no event", ok and p.city.xp == xp)
		for _, it in table.clone(p.plot.items) do
			act(p, "Store", { x = it.x, z = it.z }, now + 40)
		end
		check("level: everything stored, level and XP unchanged", #p.plot.items == 0 and p.city.xp == xp and Rules.cityScore(p) == 2)
		local q = roundTrip(p)
		Rules.onLoad(q, now + 5000, seqCtx(now + 5000))
		check("level: reload keeps XP and level (no re-back-fill)", q.city.xp == xp and Rules.cityScore(q) == 2)
		-- refilling to the old peak gives nothing; one more than the peak gives one PEAK
		local placedXp = q.city.xp
		local cells = { { 0, 0 }, { 1, 0 }, { 2, 0 }, { 3, 0 } }
		local ids = { "oak_tree", "cozy_cottage", "corner_bakery", "oak_tree" }
		for i, cxz in cells do
			act(q, "Place", { kind = "building", id = ids[i], x = cxz[1], z = cxz[2] }, now + 5001)
		end
		check("level: refilling up to the old peak (4) adds nothing", q.city.xp == placedXp, q.city.xp - placedXp)
		act(q, "Place", { kind = "building", id = "fruit_stand", x = 4, z = 0 }, now + 5002)
		check("level: a 5th standing building beats the peak (+PEAK)", q.city.xp == placedXp + CityLevel.XP.PEAK, q.city.xp - placedXp)
		check("cityScore = City Level = publicState.city.level", Rules.cityScore(q) == Rules.publicState(q, now + 5002).city.level)
		local st = Rules.publicState(q, now + 5002)
		check("state city: level, xp, xpThis, xpNext, unlocks", st.city.xp == q.city.xp and st.city.xpThis == q.city.xp - CityLevel.LEVELS[2]
			and st.city.xpNext == CityLevel.LEVELS[3] - CityLevel.LEVELS[2] and st.city.unlocks[1].id == "cradle_3" and st.city.unlocks[1].reached == true
			and st.city.unlocks[2].id == "cradle_4" and st.city.unlocks[2].reached == false and st.city.unlocks[3].id == "cradle_5")
		check("state land: level 1, its bounds, next level 2 with price and gain", st.land.level == 1 and st.land.bounds.x0 == -1 and st.land.bounds.z0 == -2
			and st.land.next and st.land.next.level == 2 and st.land.next.price == Tuning.LAND[2].price and st.land.next.gain == 44)
		check("state inventory: buildings with theme / family / rarity", (function()
			q.storage.md_corner_cafe = 2
			local s2 = Rules.publicState(q, now + 5002)
			for _, b in s2.inventory.buildings do
				if b.id == "md_corner_cafe" then
					return b.count == 2 and b.theme == "modern" and b.family == "Shop" and b.rarity == "Rare"
				end
			end
			return false
		end)())
		-- free-build pass (worker 12): the eight active books are always listed (ladder order, first); a retired book
		-- (Home / Green / Shop / storybook / wildwest / modern / seaside) is listed when the player holds anything of it
		check("state books: active books first, held retired books after, theme picks priced", (function()
			local s3 = Rules.publicState(q, now + 5002)
			local byBook = {}
			for i, b in s3.books do
				byBook[b.book] = b
				if i <= #Shared.Blueprint.ACTIVE_BOOKS and b.book ~= Shared.Blueprint.ACTIVE_BOOKS[i] then
					return false
				end
			end
			-- a retired theme book shows exactly when the player has stamps in it or owns / stores / holds an egg of its theme
			for _, book in Shared.Blueprint.RETIRED_BOOKS do
				local th = Shared.Blueprint.themeOfBook(book)
				local held = (q.stamps[book] or 0) > 0
				for _, id in Shared.Buildings.byTheme[th] or {} do
					held = held or q.owned[id] == true or (q.storage[id] or 0) > 0
				end
				for _, e in q.shelf do
					held = held or Eggs.themeOf(e.eggType) == th
				end
				for _, sl in q.cradles.slots do
					held = held or (sl ~= false and sl ~= nil and Eggs.themeOf(sl.eggType) == th)
				end
				if held ~= (byBook[book] ~= nil) then
					return false
				end
			end
			return byBook.Home ~= nil and byBook.Home.kind == "family" and byBook.Home.retired == true
				and byBook.Home.picks[1].cost == Config.BLUEPRINT_COST and byBook.Green.theme == "garden" and byBook.Green.name == "Garden Park"
				and byBook.suburban ~= nil and byBook.suburban.kind == "theme" and #byBook.suburban.picks == 16 and byBook.suburban.retired == false -- M14 Part 4: 16 / 14 (was 12 / 10)
				and byBook.contemporary ~= nil and #byBook.contemporary.picks == 14 and byBook.industrial ~= nil
		end)())
		-- first_place event (Suburban pass): exactly once per building id per save; never on Move / duplicate / re-place / load
		check("first_place: not sent for an already-collected id", #eventsOf(r, "first_place") == 0)
		q.storage.sb_porch_bungalow = 2
		local fr = act(q, "Place", { kind = "building", id = "sb_porch_bungalow", x = 5, z = 0 }, now + 5003)
		local fe = eventsOf(fr, "first_place")
		check("first_place: first Place of a never-placed id -> one event {id, rarity, x, z}", fr.ok and #fe == 1
			and fe[1].id == "sb_porch_bungalow" and fe[1].rarity == "Common" and fe[1].x == 5 and fe[1].z == 0, fr.err)
		fr = act(q, "Move", { fromX = 5, fromZ = 0, x = 6, z = 0 }, now + 5004)
		check("first_place: never on Move", fr.ok and #eventsOf(fr, "first_place") == 0, fr.err)
		fr = act(q, "Place", { kind = "building", id = "sb_porch_bungalow", x = 5, z = 0 }, now + 5005)
		check("first_place: never for a duplicate copy", fr.ok and #eventsOf(fr, "first_place") == 0, fr.err)
		act(q, "Store", { x = 5, z = 0 }, now + 5006)
		fr = act(q, "Place", { kind = "building", id = "sb_porch_bungalow", x = 5, z = 0 }, now + 5007)
		check("first_place: never on store + re-place", fr.ok and #eventsOf(fr, "first_place") == 0, fr.err)
		local q2 = roundTrip(q)
		check("first_place: never on load / reconnect", countKind(Rules.onLoad(q2, now + 9000, seqCtx(now + 9000)), "first_place") == 0)
	end

	-- 27. BuyLand ---------------------------------------------------------------------------------------------------
	do
		local p, now = baseCity()
		local price2 = Land.price(2, Tuning)
		p.coins = price2
		local lifeBefore = p.lifetimeCoins
		-- M14 P1: level 1 reaches z -2; z -3 is the first row of level 2; level 2 ends at z -4; the top level at (-4, -12)
		expectFail("land: z = -3 is outside level 1", p, "Place", { kind = "building", id = "fruit_stand", x = 0, z = -3 }, now, "out_of_bounds")
		local xp = p.city.xp
		local r = act(p, "BuyLand", { level = 2, price = price2 }, now)
		check("land: buy level 2 at its exact price", r.ok and r.grant == true and p.land.level == 2 and p.coins == 0
			and r.result.level == 2 and r.result.price == price2 and r.result.coins == 0 and r.result.gain == Land.gain(2, Tuning), r.err)
		check("land: spending never lowers lifetimeCoins", p.lifetimeCoins == lifeBefore)
		check("land: + City XP for the level, land event", p.city.xp == xp + CityLevel.XP.LAND and #eventsOf(r, "land") == 1
			and p.city.landLevel == 2)
		check("land: the new strip is buildable", act(p, "Place", { kind = "building", id = "fruit_stand", x = 0, z = -3 }, now + 1).ok)
		expectFail("land: z = -5 still outside level 2", p, "Move", { fromX = 0, fromZ = -3, x = 0, z = -5 }, now + 2, "out_of_bounds")
		expectFail("land: replaying the same purchase is not_next_level (never charged twice)", p, "BuyLand", { level = 2, price = price2 }, now + 3, "not_next_level")
		local price3 = Land.price(3, Tuning)
		expectFail("land: skipping a level", p, "BuyLand", { level = 4, price = Land.price(4, Tuning) }, now + 3, "not_next_level")
		expectFail("land: level as a string", p, "BuyLand", { level = "3", price = price3 }, now + 3, "not_next_level")
		expectFail("land: no coins", p, "BuyLand", { level = 3, price = price3 }, now + 3, "not_enough_coins")
		p.coins = price3 + 50
		local before = Rules.deepCopy(p)
		r = act(p, "BuyLand", { level = 3, price = price3 - 5 }, now + 4)
		check("land: stale price -> price_changed with the server price, nothing charged", not r.ok and r.err == "price_changed"
			and r.result.price == price3 and r.result.level == 3 and deepEqual(before, p), r.err)
		expectFail("land: missing price", p, "BuyLand", { level = 3 }, now + 4, "price_changed")
		p.coins = price3 - 1
		expectFail("land: canBuy errors come before the price check", p, "BuyLand", { level = 3, price = 1 }, now + 4, "not_enough_coins")
		for l = 3, Land.count(Tuning) do
			p.coins = Land.price(l, Tuning) -- level prices now add up to more than the wallet cap: fund each level
			check("land: buy level " .. l, act(p, "BuyLand", { level = l, price = Land.price(l, Tuning) }, now + 5).ok)
		end
		expectFail("land: max_level after the last one", p, "BuyLand", { level = Land.count(Tuning) + 1, price = 1 }, now + 6, "max_level")
		check("land: x = -4 and z = -12 valid at the top level", act(p, "Move", { fromX = 0, fromZ = -3, x = -4, z = -12 }, now + 7).ok)
		check("land: each level's XP counted once", p.city.landLevel == Land.count(Tuning)
			and p.city.xp == xp + (Land.count(Tuning) - 1) * CityLevel.XP.LAND + CityLevel.XP.PEAK)
		local q = roundTrip(p)
		Rules.onLoad(q, now + 100, seqCtx(now + 100))
		check("land: reload keeps the land level and the far cell", q.land.level == Land.count(Tuning) and (function()
			for _, it in q.plot.items do
				if it.x == -4 and it.z == -12 then
					return true
				end
			end
			return false
		end)())
		check("land: BuyLand is an action", table.find(Rules.ACTIONS, "BuyLand") ~= nil)
		-- nonce replay (Game keeps the memory; the same helper as BuyEgg)
		local mem = Rules.newNonceMemory(10)
		local c = baseCity()
		c.coins = price2
		local reply = act(c, "BuyLand", { level = 2, price = price2, nonce = "L1" }, now)
		mem.put("p", "L1", reply)
		local again = mem.get("p", "L1")
		check("land nonce: a repeated nonce answers the first reply (Game charges nothing)", again ~= nil and again.ok and c.coins == 0 and c.land.level == 2)
	end

	-- 28. themed eggs: purity over every roll, first themed egg 300 s, stamps per theme --------------------------------
	do
		for _, eggType in { "wildwest", "modern" } do
			local pure = true
			local rr = 0.5
			for i = 1, 1000 do
				rr = (rr * 16807 + i) % 1
				local id = Eggs.roll(eggType, rr)
				pure = pure and Shared.Buildings.byId[id] ~= nil and Shared.Buildings.byId[id].theme == eggType
			end
			check("themed purity: 1000 " .. eggType .. " rolls are all " .. eggType .. " buildings", pure)
			local allRoll = true
			for _, w in Eggs.types[eggType].weights do
				local v = Rules.forcedRand(eggType, w.id)
				allRoll = allRoll and v ~= nil and Eggs.roll(eggType, v :: number) == w.id
			end
			check("forcedRand: every " .. eggType .. " building reachable", allRoll)
		end
		check("rollableEgg: a themed building -> its theme egg", Rules.rollableEgg("ww_sunstone_observatory") == "wildwest"
			and Rules.rollableEgg("md_garden_spire") == "modern")
		local p, now = baseCity()
		p.shelf = { { eggUid = "w1", eggType = "wildwest" }, { eggUid = "w2", eggType = "wildwest" }, { eggUid = "m1", eggType = "modern" } }
		local st = Rules.publicState(p, now)
		check("themed shelf: family nil, theme set, first egg of a theme shows its short time", st.shelf[1].family == nil and st.shelf[1].theme == "wildwest"
			and st.shelf[1].hatchSeconds == Eggs.hatchSeconds("wildwest", false))
		act(p, "LoadCradle", { cradle = 1, eggUid = "w1" }, now)
		act(p, "LoadCradle", { cradle = 2, eggUid = "w2" }, now)
		check("themed first egg: the first Wild West egg gets the short time, the second the full time",
			p.cradles.slots[1].readyAt == now + Eggs.hatchSeconds("wildwest", false) and p.cradles.slots[2].readyAt == now + Eggs.hatchSeconds("wildwest", true)
				and p.firstRandomDone.wildwest == true and p.firstRandomDone.modern == false)
		check("themed first egg: a classic family flag is untouched", p.firstRandomDone.Green == false)
		local fam = { Home = p.stamps.Home, Green = p.stamps.Green, Shop = p.stamps.Shop }
		local r1 = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "w1" }, seqCtx(p.cradles.slots[1].readyAt, { 0.99 }))
		check("themed hatch: new building +1 wildwest stamp, family books untouched", r1.ok and Shared.Buildings.byId[r1.result.buildingId].theme == "wildwest"
			and p.stamps.wildwest == 1 and p.stamps.Home == fam.Home and p.stamps.Green == fam.Green and p.stamps.Shop == fam.Shop, r1.err)
		local r2 = Rules.apply(p, "Hatch", { cradle = 2, eggUid = "w2" }, seqCtx(p.cradles.slots[2].readyAt, { 0.99 }))
		check("themed hatch: duplicate +2 wildwest stamps", r2.ok and r2.result.buildingId == r1.result.buildingId and p.stamps.wildwest == 3, r2.err)
		check("themed hatch: modern book untouched", p.stamps.modern == 0)
	end

	-- 29. two-starter onboarding unchanged; new profile themes-pass fields --------------------------------------------
	do
		local p = Rules.newProfile(T0)
		check("new profile: exactly the two starter eggs", eggCount(p) == 2 and #p.shelf == 0)
		check("new profile: city new, land 1, no decor, theme books 0, theme flags false", p.city.xp == 0 and p.city.level == 1 and p.land.level == 1
			and next(p.decorOwned) == nil and p.stamps.wildwest == 0 and p.stamps.modern == 0 and p.firstRandomDone.wildwest == false
			and p.firstRandomDone.modern == false)
		check("new profile: cityScore 1", Rules.cityScore(p) == 1)
		local q = roundTrip(p)
		Rules.onLoad(q, T0, seqCtx(T0))
		check("new profile: first-join load changes no themes field", deepEqual(q.city, p.city) and deepEqual(q.land, p.land)
			and deepEqual(q.decorOwned, p.decorOwned) and eggCount(q) == 2)
	end

	-- 30. city goals generated from what the player owns (no Charm, no decor, no visit) --------------------------------
	do
		local p, now = baseCity()
		p.wishes.Shop = { list = {}, nextRefillAt = now + 1 }
		local seen: { [string]: boolean } = {}
		for i = 1, 40 do
			local q = Rules.deepCopy(p)
			q.wishes.Shop = { list = {}, nextRefillAt = now + 1 }
			Rules.catchUp(q, now + 1, { now = now + 1, rand = (function()
				local s = i * 7919
				return function(): number
					s = (s * 16807) % 2147483647
					return s / 2147483647
				end
			end)(), newUid = newUid, extra = { visitTargets = {} } })
			for _, w in q.wishes.Shop.list do
				seen[w.kind] = true
				local d = Shared.Wishes.describe(w)
				check("goal text has no Charm / Joy and fits 40: " .. d.text, #d.text <= 40 and string.find(string.lower(d.text), "charm", 1, true) == nil
					and string.find(string.lower(d.text), "joy", 1, true) == nil)
			end
		end
		check("city goals: only the new kinds are generated", seen.joy == nil and seen.decor == nil and seen.visit == nil and next(seen) ~= nil)
		-- place_more is met by placing the stored Fruit Stand
		local w = { uid = "pm", kind = "place_more", params = { count = 1, target = #p.plot.items + 1 } }
		p.wishes.Home.list = { w }
		check("place_more: not met before", Rules.publicState(p, now).wishes.Home.list[1].satisfied == false)
		act(p, "Place", { kind = "building", id = "fruit_stand", x = 0, z = 0 }, now)
		local payPm = goalPay(p)
		local r = act(p, "ClaimWish", { family = "Home", uid = "pm" }, now)
		check("place_more: met by placing, pays coins", r.ok and r.result.coinsAdded == payPm and r.result.coinsAdded > 0, r.err)
	end

	-- ===== Suburban pass (worker 4, docs/SUBURBAN_PASS.md, docs/CATALOG_8EGGS.md): eight eggs, theme books, migration ====
	local Buildings = Shared.Buildings
	local Blueprint = Shared.Blueprint

	-- 31a. every shop egg hatches ONLY its theme through Rules; new = +1 stamp, duplicate = +2, into the theme's book
	do
		local p, now = baseCity()
		local allPure, allStamps, allReach = true, true, true
		local detail = ""
		for _, eggType in Eggs.RANDOM_ORDER do
			local def = Eggs.types[eggType]
			for _, w in def.weights do
				local v = Rules.forcedRand(eggType, w.id)
				allReach = allReach and v ~= nil
				if v ~= nil then
					local book = Blueprint.bookOf(w.id) :: string
					for k = 1, 2 do
						local before = p.stamps[book] or 0
						local wasOwned = p.owned[w.id] == true
						p.cradles.slots[1] = { eggUid = "sb_" .. eggType .. "_" .. w.id .. "_" .. k, eggType = eggType, startedAt = now, readyAt = now }
						local r = Rules.apply(p, "Hatch", { cradle = 1 }, seqCtx(now, { v :: number }))
						local b = Buildings.byId[r.result and r.result.buildingId or ""]
						if not (r.ok and b and r.result.buildingId == w.id and b.theme == def.theme and r.result.theme == def.theme) then
							allPure = false
							detail = eggType .. " " .. w.id .. " " .. tostring(r.err)
						end
						local want = before + (if wasOwned then 2 else 1)
						if p.stamps[book] ~= want then
							allStamps = false
							detail = eggType .. " " .. w.id .. " stamps " .. tostring(p.stamps[book]) .. " want " .. want
						end
					end
				end
			end
		end
		check("eight eggs: every building of every shop egg reachable (forcedRand)", allReach)
		check("eight eggs: every hatch through Rules is a building of the egg's own theme", allPure, detail)
		check("eight eggs: new +1, duplicate +2 stamps into the theme's book", allStamps, detail)
		check("eight eggs: old family books are still the classic ones (Green / Home / Shop)", Blueprint.bookOf("oak_tree") == "Green"
			and Blueprint.bookOf("cozy_cottage") == "Home" and Blueprint.bookOf("corner_bakery") == "Shop" and p.stamps.garden == nil)
		check("eight eggs: rollableEgg for a new theme", Rules.rollableEgg("sb_lantern_estate") == "suburban"
			and Rules.rollableEgg("st_hedge_maze") == "storybook" and Rules.rollableEgg("ss_ferris_wheel") == "seaside"
			and Rules.rollableEgg("oak_tree") == "sprout")
		-- the hatch result carries the reveal card's collection line and book
		p.cradles.slots[1] = { eggUid = "sb_card", eggType = "suburban", startedAt = now, readyAt = now }
		local r = Rules.apply(p, "Hatch", { cradle = 1 }, seqCtx(now, { Rules.forcedRand("suburban", "sb_lantern_estate") :: number }))
		check("hatch result: collection 'Classic Suburban n/16' (M14 Part 4) and the suburban book", r.ok and r.result.collection ~= nil
			and r.result.collection.name == "Classic Suburban" and r.result.collection.total == 16 and r.result.collection.have == 16
			and r.result.book ~= nil and r.result.book.book == "suburban" and r.result.themeName == "Classic Suburban", r.err)
	end

	-- 31b. starters unchanged and never sold; a fresh profile gets exactly two eggs and buys the cheapest egg with earned
	-- coins (runTutorial audits that no egg ever appears except through BuyEgg)
	do
		local p = Rules.newProfile(T0)
		check("fresh: exactly two eggs, the two starters (M13 D7: cozy + market)", eggCount(p) == 2 and p.cradles.slots[1].eggType == "starter_cozy"
			and p.cradles.slots[2].eggType == "starter_market")
		local sold = true
		for _, d in Tuning.SHOP do
			sold = sold and not Eggs.isStarter(d.egg)
		end
		check("starters are never sold", sold)
		check("fresh: the new theme books and first-egg flags start at 0 / false", p.stamps.suburban == 0 and p.stamps.storybook == 0
			and p.stamps.seaside == 0 and p.firstRandomDone.suburban == false and p.firstRandomDone.storybook == false
			and p.firstRandomDone.seaside == false and p.stamps.garden == nil)
		if Tuning.SHOP.Suburban ~= nil then -- Suburban pass and free-build pass alike
			check("fresh: the cheapest (always-stocked) row is Classic Suburban", CHEAP == "Suburban" and CHEAP_EGG == "suburban")
		else
			table.insert(lines, "SKIP fresh: cheapest row is Suburban: Tuning.SHOP has no Suburban row yet (cheapest is " .. CHEAP .. ")")
		end
		local q = runTutorial(false)
		check("fresh: the tutorial bought the cheapest egg with earned coins and nothing else was free", #q.shelf == 0
			and q.cradles.slots[1] ~= false and q.cradles.slots[1].eggType == CHEAP_EGG)
	end

	-- 31c. an old three-row save (Fixtures.three_key_shop, inline copy): old lifetime counts dropped, allowance moves,
	-- books and eggs kept
	do
		local S = T0 + 70000
		local LOAD = S + 200
		local WIN = Shop.windowIndex(LOAD, Tuning)
		local function save(): any
			local p = Rules.newProfile(S)
			p.tutorial = { step = "done", done = true }
			p.plot = { items = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 } }, decor = {} }
			p.owned = { cozy_cottage = true, oak_tree = true, flower_garden = true }
			p.storage = { flower_garden = 1 }
			p.shelf = { { eggUid = "fx_k1", eggType = "sprout" }, { eggUid = "fx_k2", eggType = "market" } }
			p.cradles = { unlocked = 2, slots = { { eggUid = "fx_k3", eggType = "cozy", startedAt = S - 300, readyAt = S + 600 }, false, false } }
			p.stamps = { Home = 3, Green = 5, Shop = 1, wildwest = 0, modern = 0 }
			p.firstRandomDone = { Home = true, Green = true, Shop = true, wildwest = false, modern = false }
			p.coins, p.lifetimeCoins = 1200, 5000
			p.incomeAt, p.lastSeen = S, S
			p.shop = { window = WIN, bought = { Green = 1, Home = 1, Shop = 0 }, count = { Green = 5, Home = 2, Shop = 1 } }
			p.land = { level = 1 }
			p.decorOwned = {}
			p.city = { xp = 50, level = 2, placedPeak = 2, landLevel = 1, distinct = { cozy_cottage = true, oak_tree = true, flower_garden = true }, signatures = {}, tiers = {} }
			return p
		end
		local saved = save()
		local p = Rules.deepCopy(saved)
		Rules.onLoad(p, LOAD, seqCtx(LOAD))
		if NEW_ROWS then
			check("migrate: old lifetime counts Green/Home/Shop dropped (lead ruling), Garden/Cottage/Market start at 0",
				(p.shop.count.Garden or 0) == 0 and (p.shop.count.Cottage or 0) == 0 and (p.shop.count.Market or 0) == 0
				and p.shop.count.Green == nil and p.shop.count.Home == nil and p.shop.count.Shop == nil)
			check("migrate: this window's allowance moved", p.shop.window == WIN and p.shop.bought.Garden == 1 and p.shop.bought.Cottage == 1
				and p.shop.bought.Market == 0 and p.shop.bought.Green == nil)
			check("migrate: repeat price restarts (Garden at its base price)", Shop.priceFor(p, "Garden", Tuning) == Shop.price("Garden", 0, Tuning))
			local garden = nil
			for _, o in Rules.publicState(p, LOAD).shop.offers do
				if o.key == "Garden" then
					garden = o
				end
			end
			check("migrate: the shop view shows the moved allowance and the base price", garden ~= nil and garden.bought == 1 and garden.price == Shop.price("Garden", 0, Tuning))
		elseif Shop.resolveKey("Green", Tuning) == nil then
			-- free-build pass (worker 12): Green / Home / Shop are retired rows; their history moves untouched to shopLegacy
			check("migrate (free-build): old rows moved untouched to shopLegacy, none left in shop", type(p.shopLegacy) == "table"
				and deepEqual(p.shopLegacy.count, saved.shop.count) and deepEqual(p.shopLegacy.bought, saved.shop.bought)
				and p.shopLegacy.window == saved.shop.window and next(p.shop.count) == nil and next(p.shop.bought) == nil)
		else
			check("migrate: old Tuning keeps the three old rows untouched", deepEqual(p.shop, saved.shop))
			table.insert(lines, "SKIP migrate: rename Green/Home/Shop -> Garden/Cottage/Market: Tuning.SHOP has no new keys yet")
		end
		check("migrate: shop history matches Shop.migrateKeys exactly", deepEqual(p.shop, expectedShop(saved.shop)))
		local again = roundTrip(p)
		Rules.migrate(again, LOAD + 1, seqCtx(LOAD + 1))
		check("migrate: twice = once (shop, stamps, flags)", deepEqual(again.shop, p.shop) and deepEqual(again.stamps, p.stamps)
			and deepEqual(again.firstRandomDone, p.firstRandomDone))
		check("migrate: old family books kept as the garden / cottage / marketstreet books", p.stamps.Green == 5 and p.stamps.Home == 3
			and p.stamps.Shop == 1 and p.stamps.garden == nil and p.stamps.cottage == nil and p.stamps.marketstreet == nil)
		check("migrate: new theme books + first-egg flags added (0 / false), old flags kept", p.stamps.suburban == 0 and p.stamps.storybook == 0
			and p.stamps.seaside == 0 and p.firstRandomDone.suburban == false and p.firstRandomDone.seaside == false
			and p.firstRandomDone.Green == true and p.firstRandomDone.Home == true)
		check("migrate: eggs kept exactly (types, uids, timers)", deepEqual(p.shelf, saved.shelf) and deepEqual(p.cradles.slots, saved.cradles.slots))
		check("migrate: nothing owned lost", deepEqual(copies(p), copies(saved)) and deepEqual(p.owned, saved.owned))
		local st = Rules.publicState(p, LOAD)
		-- free-build pass (worker 12): every active theme is listed; a retired theme only when the player holds anything of
		-- it (here garden / cottage / marketstreet: buildings, stamps and eggs), flagged retired
		check("state collection: every active theme + held retired themes, names and pool sizes", (function()
			local want = { suburban = 16, garden = 5, cottage = 5, marketstreet = 5, contemporary = 14, industrial = 14 } -- M14 Part 4
			for th, n in want do
				local c = st.collection and st.collection[th]
				if not (c and c.total == n and c.name == Buildings.themeName(th) and type(c.tiers) == "table"
					and c.retired == (Buildings.isRetiredTheme(th) == true)) then
					return false
				end
			end
			for _, th in { "storybook", "wildwest", "modern", "seaside" } do
				if st.collection[th] ~= nil then
					return false -- nothing of these is held: not listed
				end
			end
			return true
		end)())
		check("state collection: Garden Park 2/5 (oak + flower garden), Common tier 2/2", st.collection.garden.have == 2
			and st.collection.garden.tiers[1].rarity == "Common" and st.collection.garden.tiers[1].have == 2 and st.collection.garden.tiers[1].total == 2)
		check("state collection: Cottage Lane 1/5, Classic Suburban 0/16", st.collection.cottage.have == 1 and st.collection.suburban.have == 0)
		check("state collection: Suburban tiers Common/Rare/Legendary/Mythic only", #st.collection.suburban.tiers == 4
			and st.collection.suburban.tiers[4].rarity == "Mythic" and st.collection.suburban.tiers[4].total == 1)
		check("state books: Green book named Garden Park with its cheapest missing pick", (function()
			for _, b in st.books do
				if b.book == "Green" then
					return b.theme == "garden" and b.name == "Garden Park" and b.cheapestMissing ~= nil and b.cheapestMissing.cost == Config.BLUEPRINT_COST
				end
			end
			return false
		end)())
		-- the old cozy egg in the cradle still hatches its old pool (Cottage Lane), into the Home book
		local r = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "fx_k3" }, seqCtx(S + 600, { 0.99 }))
		check("migrate: the old Cozy egg hatches its old pool (Clocktower Manor at 0.99), Home book +1", r.ok
			and r.result.buildingId == "clocktower_manor" and r.result.theme == "cottage" and p.stamps.Home == 4, r.err)
		-- a shelf Sprout egg: Garden Park pool, Green book
		r = Rules.apply(p, "LoadCradle", { cradle = 1, eggUid = "fx_k1" }, seqCtx(S + 601))
		local ready = p.cradles.slots[1] and p.cradles.slots[1].readyAt
		check("migrate: the old Sprout egg warms for its full time (Green flag spent)", r.ok and ready == S + 601 + Eggs.types.sprout.hatchSeconds, r.err)
		r = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "fx_k1" }, seqCtx(ready or 0, { 0.01 }))
		check("migrate: the old Sprout egg hatches the Garden Park pool (Oak, owned: +2 Green)", r.ok and r.result.buildingId == "oak_tree"
			and r.result.theme == "garden" and p.stamps.Green == 7, r.err)
		-- picks: a classic theme id is an alias of its family book; nothing is ever free
		p.stamps.Green = Config.BLUEPRINT_COST
		r = Rules.apply(p, "BlueprintPick", { book = "garden", id = "lily_pond" }, seqCtx(S + 2000))
		check("pick: book 'garden' pays from the Green book (24)", r.ok and p.stamps.Green == 0 and p.storage.lily_pond == 1
			and p.stamps.garden == nil and r.result.book == "Green", r.err)
		expectFail("pick: a Garden Park building from the Cottage Lane book", p, "BlueprintPick", { book = "cottage", id = "topiary_arch" }, S + 2001, "bad_pick")
		expectFail("pick: a Suburban building from the Home book", p, "BlueprintPick", { book = "Home", id = "sb_cape_cottage" }, S + 2001, "bad_pick")
		local costs = Tuning.THEME_PICK_COST
		p.stamps.suburban = costs.Rare
		r = Rules.apply(p, "BlueprintPick", { book = "suburban", id = "sb_foursquare" }, seqCtx(S + 2002))
		check("pick: a Suburban Rare costs the Rare price", r.ok and p.stamps.suburban == 0 and p.storage.sb_foursquare == 1, r.err)
		p.stamps.suburban = 500
		if type(costs.Common) == "number" then
			r = Rules.apply(p, "BlueprintPick", { book = "suburban", id = "sb_porch_bungalow" }, seqCtx(S + 2003))
			check("pick: a Suburban Common costs THEME_PICK_COST.Common", r.ok and p.stamps.suburban == 500 - costs.Common, r.err)
		else
			expectFail("pick: a Suburban Common without a Tuning price is refused (never free)", p, "BlueprintPick",
				{ book = "suburban", id = "sb_porch_bungalow" }, S + 2003, "bad_pick")
			table.insert(lines, "SKIP pick: Suburban Common price: Tuning.THEME_PICK_COST.Common not added yet")
		end
		-- devGrant (Studio only) with an alias book lands in the family book
		local g = Rules.devGrant(p, { stamps = { garden = 3 } }, seqCtx(S + 2004))
		check("devGrant: alias book 'garden' adds to stamps.Green", g.ok and p.stamps.Green == 3 and p.stamps.garden == nil)
		-- an old client still sending the old row key buys from the renamed row
		if NEW_ROWS then
			local q = Rules.deepCopy(p)
			q.coins = 100000
			q.shelf = {}
			q.shop.window, q.shop.bought = 0, {} -- a fresh allowance in whichever window we buy in
			local winOk: number? = nil
			for k = WIN, WIN + 50 do
				local lu = Shop.lineup(k, Tuning)
				if lu.Garden and lu.Garden.qty >= 2 then
					winOk = k
					break
				end
			end
			if winOk then
				local tt = (winOk :: number) * Tuning.SHOP_WINDOW_SECONDS + 1
				local rr = Rules.apply(q, "BuyEgg", { family = "Green", price = Shop.priceFor(q, "Garden", Tuning) }, seqCtx(tt))
				check("buy: an old client's 'Green' buys the Garden row", rr.ok and rr.result.family == "Garden" and rr.result.eggType == "sprout"
					and q.shop.count.Green == nil, rr.err)
				rr = Rules.apply(q, "BuyEgg", { key = "Garden", price = Shop.priceFor(q, "Garden", Tuning) }, seqCtx(tt + 1))
				check("buy: payload key = row works", rr.ok and rr.result.key == "Garden" and rr.result.nextPrice == Shop.priceFor(q, "Garden", Tuning), rr.err)
			end
		elseif Shop.resolveKey("Green", Tuning) == nil then
			-- free-build pass (worker 12): an old client's row key is refused with egg_retired, nothing charged
			local q = Rules.deepCopy(p)
			q.coins = 100000
			q.shelf = {}
			expectFail("buy (free-build): an old client's 'Green' is refused", q, "BuyEgg", { family = "Green", price = 30 }, S + 3000, "egg_retired")
			expectFail("buy (free-build): an old client's 'Garden' is refused", q, "BuyEgg", { key = "Garden", price = 150 }, S + 3000, "egg_retired")
		else
			table.insert(lines, "SKIP buy: old 'Green' key -> Garden row: Tuning.SHOP has no new keys yet")
		end
	end

	-- 31d. classic union view still answers old callers
	do
		check("classic union: byTheme.classic = the 15 in their old order", #Buildings.byTheme.classic == 15
			and Buildings.byTheme.classic[1] == "cozy_cottage" and Buildings.byTheme.classic[15] == "grand_market_hall")
		-- free-build pass: the seven new themes have their own book too (twelve, sorted)
		check("Rules.THEMES = the themes with their own book", table.concat(Rules.THEMES, ",")
			== "artdeco,christmas,contemporary,cyberpunk,industrial,japanese,medieval,modern,seaside,storybook,suburban,victorian,void,wildwest", -- M13P3 B72: + void
			table.concat(Rules.THEMES, ","))
	end

	-- ===== Free-build pass (worker 07, docs/FREEBUILD_PASS.md section 2): Place / Move / Store with free poses ==========
	-- Appended section. Free requests get the Footprint reasons; legacy requests keep their old codes (+ result.reason).
	-- Poses below were checked numerically (worker 07 Python port of Footprint): the base city's items sit at cell centres
	-- (2.5 / 3.5 / 4.5, 4.5) and the flowerbed at (3.5, 5.5).
	do
		local Footprint = Shared.Footprint
		if Footprint == nil then
			table.insert(lines, "SKIP free-build Rules checks: Shared.Footprint not synced yet")
		else
			local p, now = baseCity()
			p.storage = { fruit_stand = 2, oak_tree = 1 }
			p.decorOwned = { hedge = 2 }
			local function at(list: { any }, cx: number, cz: number): any
				for _, it in list do
					if Footprint.same(it, cx, cz) then
						return it
					end
				end
				return nil
			end
			local function fp(payload: any): any
				payload.kind = payload.kind or "building"
				payload.id = payload.id or "fruit_stand"
				return payload
			end

			-- Place: free pose saved with consistent legacy fields; a snapped pose saved in the old shape
			local r = act(p, "Place", fp({ cx = 1.5625, cz = 1.5, rot = 15 }), now)
			local e = at(p.plot.items, 1.5625, 1.5)
			check("fb place: free pose ok, saved with cx / cz / rot and x = floor(cx), z = floor(cz), r = round(rot / 90) % 4", r.ok and e ~= nil
				and e.cx == 1.5625 and e.cz == 1.5 and e.rot == 15 and e.x == 1 and e.z == 1 and e.r == 0 and p.storage.fruit_stand == 1, r.err)
			r = act(p, "Place", { kind = "building", id = "oak_tree", cx = 6.5, cz = 0.5, rot = 90 }, now)
			local oak = at(p.plot.items, 6.5, 0.5)
			check("fb place: a snapped free pose is saved WITHOUT cx / cz / rot", r.ok and oak ~= nil and oak.cx == nil and oak.cz == nil
				and oak.rot == nil and oak.x == 6 and oak.z == 0 and oak.r == 1, r.err)

			-- Place refusals (each leaves the profile unchanged)
			expectFail("fb place: off-lattice centre", p, "Place", fp({ cx = 2.53, cz = 2.5, rot = 0 }), now, "bad_pose")
			expectFail("fb place: rot 7", p, "Place", fp({ cx = 2.5, cz = 2.5, rot = 7 }), now, "bad_pose")
			expectFail("fb place: rot 360", p, "Place", fp({ cx = 2.5, cz = 2.5, rot = 360 }), now, "bad_pose")
			expectFail("fb place: cx as a string", p, "Place", fp({ cx = "2.5", cz = 2.5, rot = 0 }), now, "bad_pose")
			expectFail("fb place: cz missing", p, "Place", fp({ cx = 2.5, rot = 0 }), now, "bad_pose")
			-- M14 P1: level 1 x -1..8 / z -2..7, maximum land x -4..11 / z -12..7 (cells one past each edge)
			expectFail("fb place: off the plot (past the maximum land)", p, "Place", fp({ cx = -4.5, cz = 2.5, rot = 0 }), now, "outside_plot")
			expectFail("fb place: on land not bought yet (x = 9)", p, "Place", fp({ cx = 9.5, cz = 2.5, rot = 0 }), now, "locked_land")
			expectFail("fb place: on land not bought yet (z = -3)", p, "Place", fp({ cx = 2.5, cz = -2.5, rot = 0 }), now, "locked_land")
			expectFail("fb place: turned 45 in the edge cell sticks out onto locked land", p, "Place", fp({ cx = 8.5, cz = 3.5, rot = 45 }), now, "locked_land")
			expectFail("fb place: 1/16 off a building's centre overlaps", p, "Place", fp({ cx = 3.5625, cz = 4.5, rot = 0 }), now, "overlap")
			expectFail("fb place: next to the 15-degree Fruit Stand, 1 cell away, overlaps", p, "Place", fp({ cx = 2.5625, cz = 1.5, rot = 0 }), now, "overlap")
			check("fb place: 1/16 further it clears (check only)", (Footprint.check(p.plot, { cx = 2.625, cz = 1.5, rot = 0, w = 0.95, d = 0.95 },
				Land.bounds(1, Tuning), nil, Land.maxBounds(Tuning))))
			expectFail("fb place: decor may not overlap a building", p, "Place", { kind = "decor", id = "hedge", cx = 2.5, cz = 4.5, rot = 0 }, now, "overlap")
			expectFail("fb place: a building may not overlap decor", p, "Place", fp({ cx = 3.5, cz = 5.5625, rot = 0 }), now, "overlap")
			expectFail("fb place: an unknown id is still bad_id", p, "Place", fp({ id = "castle", cx = 0.5, cz = 6.5, rot = 0 }), now, "bad_id")
			do
				local before = Rules.deepCopy(p)
				local rr = act(p, "Place", { kind = "building", id = "fruit_stand", x = 3, z = 4 }, now)
				check("fb place legacy: old code 'occupied' + result.reason 'overlap'", not rr.ok and rr.err == "occupied" and rr.result ~= nil
					and rr.result.reason == "overlap" and deepEqual(before, p), rr.err)
				rr = act(p, "Place", { kind = "building", id = "fruit_stand", x = 9, z = 0 }, now)
				check("fb place legacy: old code 'out_of_bounds' + result.reason 'locked_land'", not rr.ok and rr.err == "out_of_bounds"
					and rr.result ~= nil and rr.result.reason == "locked_land" and deepEqual(before, p), rr.err)
				rr = act(p, "Place", { kind = "building", id = "fruit_stand", x = 1, z = 1 }, now)
				check("fb place legacy: a cell holding a free item is occupied", not rr.ok and rr.err == "occupied" and deepEqual(before, p), rr.err)
			end

			-- Move: exact-pose address, no XP / events / ownership change
			local cityBefore = Rules.deepCopy(p.city)
			local storageBefore = Rules.deepCopy(p.storage)
			local ownedBefore = Rules.deepCopy(p.owned)
			local stampsBefore = Rules.deepCopy(p.stamps)
			local nItems, nDecor = #p.plot.items, #p.plot.decor
			local fruit = at(p.plot.items, 1.5625, 1.5)
			local quiet = true
			local function moved(rr: any): boolean
				quiet = quiet and rr.grant ~= true and #eventsOf(rr, "first_place") == 0 and #eventsOf(rr, "signature") == 0
					and #eventsOf(rr, "city_xp") == 0 and #eventsOf(rr, "city_level") == 0
				return rr.ok
			end
			r = act(p, "Move", { fromCx = 1.5625, fromCz = 1.5, cx = 1.5625, cz = 2.5, rot = 30 }, now + 1)
			check("fb move: addressed by exact pose, new free pose saved on the SAME entry", moved(r) and at(p.plot.items, 1.5625, 2.5) == fruit
				and fruit.rot == 30 and fruit.x == 1 and fruit.z == 2 and fruit.r == 0, r.err)
			r = act(p, "Move", { fromCx = 1.5625, fromCz = 2.5, cx = 1.625, cz = 2.5 }, now + 2)
			check("fb move: rot omitted keeps the item's turn", moved(r) and fruit.cx == 1.625 and fruit.rot == 30, r.err)
			r = act(p, "Move", { fromX = 1, fromZ = 2, x = 5, z = 2 }, now + 3)
			check("fb move: legacy fromX / fromZ still finds a free item on that cell (keeps its 30 degrees)", moved(r) and fruit.cx == 5.5
				and fruit.cz == 2.5 and fruit.rot == 30 and fruit.x == 5 and fruit.z == 2, r.err)
			r = act(p, "Move", { fromCx = 5.5, fromCz = 2.5, cx = 5.5, cz = 2.5, rot = 0 }, now + 4)
			check("fb move: turning back onto the grid in place clears cx / cz / rot", moved(r) and fruit.cx == nil and fruit.cz == nil
				and fruit.rot == nil and fruit.x == 5 and fruit.z == 2 and fruit.r == 0, r.err)
			r = act(p, "Move", { fromX = 5, fromZ = 2, x = 5, z = 3, r = 2 }, now + 5)
			check("fb move: a legacy move of a snapped item saves the old shape", moved(r) and fruit.cx == nil and fruit.z == 3 and fruit.r == 2, r.err)
			r = act(p, "Move", { fromCx = 5.5, fromCz = 3.5, cx = 5.5, cz = 2.5, rot = 180 }, now + 6)
			check("fb move: back to (5, 2)", moved(r), r.err)
			check("fb move: never grants XP, never emits first_place / signature / city events", quiet)
			check("fb move: city, storage, ownership and stamps unchanged; nothing added or removed", deepEqual(cityBefore, p.city)
				and deepEqual(storageBefore, p.storage) and deepEqual(ownedBefore, p.owned) and deepEqual(stampsBefore, p.stamps)
				and #p.plot.items == nItems and #p.plot.decor == nDecor and fruit.id == "fruit_stand")
			expectFail("fb move: wrong pose (1/16 off) is nothing_there", p, "Move", { fromCx = 5.5625, fromCz = 2.5, cx = 0.5, cz = 6.5 }, now + 7, "nothing_there")
			expectFail("fb move: a free address does not fall back to the cell", p, "Move", { fromCx = 5.25, fromCz = 2.5, cx = 0.5, cz = 6.5 }, now + 7, "nothing_there")
			expectFail("fb move: bad address", p, "Move", { fromCx = "5.5", fromCz = 2.5, cx = 0.5, cz = 6.5 }, now + 7, "bad_pose")
			expectFail("fb move: off-lattice target", p, "Move", { fromCx = 5.5, fromCz = 2.5, cx = 0.51, cz = 6.5 }, now + 7, "bad_pose")
			expectFail("fb move: onto the Oak's footprint", p, "Move", { fromCx = 5.5, fromCz = 2.5, cx = 6.5, cz = 1.4375 }, now + 7, "overlap")
			expectFail("fb move: onto locked land", p, "Move", { fromCx = 5.5, fromCz = 2.5, cx = 9.5, cz = 2.5 }, now + 7, "locked_land")
			expectFail("fb move: off the plot", p, "Move", { fromCx = 5.5, fromCz = 2.5, cx = 12.5, cz = 2.5 }, now + 7, "outside_plot")
			expectFail("fb move legacy: onto the Oak keeps 'occupied'", p, "Move", { fromX = 5, fromZ = 2, x = 6, z = 0 }, now + 7, "occupied")
			r = act(p, "Move", { fromX = 3, fromZ = 5, cx = 0.625, cz = 6.5, rot = 15 }, now + 8)
			check("fb move: decor moves to a free pose (mixed legacy address + free target)", r.ok and at(p.plot.decor, 0.625, 6.5) ~= nil
				and at(p.plot.decor, 0.625, 6.5).rot == 15, r.err)

			-- signature + first_place on a free Place only; never on Move / re-place
			local sigId: string? = nil
			for _, id in Shared.Buildings.order do
				local b = Shared.Buildings.byId[id]
				if type(b.signature) == "string" and not p.city.signatures[id] and not p.city.distinct[id] then
					sigId = id
					break
				end
			end
			if sigId then
				local sid = sigId :: string
				p.storage[sid] = 1
				r = act(p, "Place", { kind = "building", id = sid, cx = 5.5625, cz = 6.5, rot = 45 }, now + 10)
				local sg, fpl = eventsOf(r, "signature"), eventsOf(r, "first_place")
				check("fb signature: a free Place plays it once, with the pose", r.ok and #sg == 1 and sg[1].cx == 5.5625 and sg[1].rot == 45
					and #fpl == 1 and fpl[1].cx == 5.5625 and fpl[1].x == 5 and fpl[1].z == 6, r.err)
				local xp = p.city.xp
				r = act(p, "Move", { fromCx = 5.5625, fromCz = 6.5, cx = 5.5, cz = 6.5, rot = 60 }, now + 11)
				check("fb signature: never on Move", r.ok and #eventsOf(r, "signature") == 0 and #eventsOf(r, "first_place") == 0 and p.city.xp == xp, r.err)
				r = act(p, "Store", { fromCx = 5.5, fromCz = 6.5 }, now + 12)
				check("fb store: by fromCx / fromCz, back to storage", r.ok and p.storage[sid] == 1 and at(p.plot.items, 5.5, 6.5) == nil, r.err)
				r = act(p, "Place", { kind = "building", id = sid, cx = 5.5625, cz = 6.5, rot = 45 }, now + 13)
				check("fb signature: never on store + re-place", r.ok and #eventsOf(r, "signature") == 0 and #eventsOf(r, "first_place") == 0, r.err)
			else
				table.insert(lines, "SKIP fb signature: no unplaced building with a signature in the catalogue")
			end

			-- Store: free {cx, cz}, legacy cell on a free item, wrong pose
			expectFail("fb store: wrong pose", p, "Store", { cx = 0.5625, cz = 6.5 }, now + 14, "nothing_there")
			expectFail("fb store: bad pose", p, "Store", { cx = 0 / 0, cz = 6.5 }, now + 14, "bad_pose")
			r = act(p, "Store", { cx = 0.625, cz = 6.5 }, now + 14)
			check("fb store: decor by {cx, cz}", r.ok and at(p.plot.decor, 0.625, 6.5) == nil and #p.plot.decor == nDecor - 1, r.err)
			r = act(p, "Place", fp({ cx = 1.5625, cz = 1.5, rot = 15 }), now + 15)
			check("fb store: (setup) free Fruit Stand placed again", r.ok, r.err)
			r = act(p, "Store", { x = 1, z = 1 }, now + 16)
			check("fb store: legacy {x, z} finds a free item on that cell", r.ok and at(p.plot.items, 1.5625, 1.5) == nil and p.storage.fruit_stand == 1, r.err)

			-- a free pose survives save + load unchanged
			r = act(p, "Place", fp({ cx = 1.5625, cz = 1.5, rot = 15 }), now + 17)
			local q = roundTrip(p)
			Rules.onLoad(q, now + 500, seqCtx(now + 500))
			local qe = at(q.plot.items, 1.5625, 1.5)
			check("fb save/load: the free pose and its legacy fields survive", r.ok and qe ~= nil and qe.rot == 15 and qe.x == 1 and qe.z == 1 and qe.r == 0)
		end
	end

	-- QA 23 lead ruling: pre-retune Suburban eggs load as `suburban_classic` once; a fresh profile is never retyped
	do
		local fresh = Rules.newProfile(T0)
		check("sb classic: a fresh profile is born with migrations.freebuildEggs", type(fresh.migrations) == "table"
			and fresh.migrations.freebuildEggs == true)
		fresh.shelf = { { eggUid = "fx_sbn1", eggType = "suburban" } }
		fresh.cradles.slots[2] = { eggUid = "fx_sbn2", eggType = "suburban", startedAt = T0, readyAt = T0 + 120 }
		local q = roundTrip(fresh)
		Rules.onLoad(q, T0 + 30, seqCtx(T0 + 30))
		Rules.onLoad(q, T0 + 60, seqCtx(T0 + 60))
		check("sb classic: a fresh profile's suburban eggs stay suburban (new odds) over two loads", q.shelf[1].eggType == "suburban"
			and q.cradles.slots[2].eggType == "suburban" and q.cradles.slots[2].readyAt == T0 + 120)
		-- an old save (no marker): shelf + warming + ready cradle retyped with identical uid / slot / timers, once
		local old = Rules.newProfile(T0)
		old.migrations = nil
		old.shelf = { { eggUid = "fx_sbo1", eggType = "suburban" }, { eggUid = "fx_sbo2", eggType = "storybook" } }
		old.cradles.slots[1] = { eggUid = "fx_sbo3", eggType = "suburban", startedAt = T0 - 100, readyAt = T0 + 200 }
		old.cradles.slots[2] = { eggUid = "fx_sbo4", eggType = "suburban", startedAt = T0 - 400, readyAt = T0 - 100 }
		local o = roundTrip(old)
		Rules.migrate(o, T0, seqCtx(T0))
		check("sb classic: old save's shelf egg retyped, other egg untouched", o.shelf[1].eggUid == "fx_sbo1" and o.shelf[1].eggType == "suburban_classic"
			and o.shelf[2].eggType == "storybook")
		check("sb classic: warming + ready cradle eggs retyped, uid / startedAt / readyAt identical",
			o.cradles.slots[1].eggType == "suburban_classic" and o.cradles.slots[1].eggUid == "fx_sbo3" and o.cradles.slots[1].startedAt == T0 - 100
			and o.cradles.slots[1].readyAt == T0 + 200 and o.cradles.slots[2].eggType == "suburban_classic"
			and o.cradles.slots[2].eggUid == "fx_sbo4" and o.cradles.slots[2].readyAt == T0 - 100)
		check("sb classic: marker set", o.migrations and o.migrations.freebuildEggs == true)
		local once = Rules.deepCopy(o)
		table.insert(o.shelf, { eggUid = "fx_sbo5", eggType = "suburban" }) -- bought after the marker
		Rules.migrate(o, T0 + 10, seqCtx(T0 + 10))
		check("sb classic: second migrate changes nothing (egg bought after the marker stays suburban)",
			o.shelf[3].eggType == "suburban" and Rules.deepCopy(o.cradles).slots[1].eggType == once.cradles.slots[1].eggType)
		local r = act(o, "Hatch", { cradle = 2, eggUid = "fx_sbo4" }, T0 + 10)
		check("sb classic: a ready classic egg hatches a Suburban building", r.ok and string.sub(r.result.buildingId, 1, 3) == "sb_", r.err)
		r = act(o, "LoadCradle", { cradle = 2, eggUid = "fx_sbo1" }, T0 + 20)
		check("sb classic: a classic shelf egg warms for the old time", r.ok
			and o.cradles.slots[2].readyAt == T0 + 20 + Eggs.hatchSeconds("suburban_classic", o.firstRandomDone.suburban == true)
			and Eggs.types.suburban_classic.hatchSeconds == 300, r.err)
	end

	-- 40. Comfort M1 (docs/COMFORT_BUILD.md R4): one application per nonce, refusal amounts, every reply code listed ----
	-- Seam: Game's request handler (needs services) runs, inside the player's lock, exactly these Rules calls in this
	-- order: Rules.nonceReplay -> (no stored reply) Rules.apply -> Rules.nonceRemember (refusals too). `serve` below is
	-- that sequence with the same memory type Game uses (Rules.newNonceMemory, 64 per player).
	do
		local mem = Rules.newNonceMemory(64)
		local KEY = "player"
		local function serve(p: any, action: string, payload: any, now: number): any
			local again = Rules.nonceReplay(mem, KEY, action, payload)
			if again ~= nil then
				return again
			end
			local res = Rules.apply(p, action, payload, ctx(now))
			Rules.nonceRemember(mem, KEY, action, payload, res)
			return res
		end
		local REPLAYS = 5
		-- apply once, replay the same nonce REPLAYS times: every replay answers the first reply (repeat = true) and the
		-- profile stays deep-equal to its state right after the first application
		local function once(name: string, p: any, action: string, payload: any, now: number): any
			local first = serve(p, action, payload, now)
			check("m1 " .. name .. ": first send applies", first.ok == true, first.err)
			local after = Rules.deepCopy(p)
			local allRepeat = true
			for i = 1, REPLAYS do
				local r = serve(p, action, payload, now + i)
				allRepeat = allRepeat and r.ok == first.ok and r["repeat"] == true and deepEqual(
					(function()
						local x = Rules.deepCopy(r.result or {})
						x["repeat"] = nil
						return x
					end)(),
					(function()
						local x = Rules.deepCopy(first.result or {})
						x["repeat"] = nil
						return x
					end)()
				)
			end
			check("m1 " .. name .. ": " .. REPLAYS .. " replays answer the first reply (repeat = true)", allRepeat)
			check("m1 " .. name .. ": replays apply nothing (profile unchanged after the first)", deepEqual(after, p))
			return first
		end
		check("m1: NONCE_ACTIONS are the six spend / grant actions + BuyDecor (M13P2 B51) + LayRoad / EraseRoad (B54) + Charter (M13P3 B70)", (function()
			local n = 0
			for a in Rules.NONCE_ACTIONS do
				n += 1
				if table.find(Rules.ACTIONS, a) == nil then
					return false
				end
			end
			return n == 10
		end)())
		check("m1: no nonce, a non-nonce action or a bad nonce is never keyed (applied as before)",
			Rules.nonceFor("BuyEgg", {}) == nil and Rules.nonceFor("Place", { nonce = "x" }) == nil
				and Rules.nonceFor("Hatch", { nonce = string.rep("x", 65) }) == nil and Rules.nonceFor("Hatch", { nonce = "h" }) == "h")

		-- BuyEgg: coins charged once, one egg
		do
			local p, now = baseCity()
			local k0 = Shop.windowIndex(now, Tuning)
			local k = k0
			while k < k0 + 500 and not (Shop.lineup(k, Tuning)[CHEAP] and Shop.lineup(k, Tuning)[CHEAP].qty >= 2) do
				k += 1
			end
			if k ~= k0 then
				now = k * Tuning.SHOP_WINDOW_SECONDS + 1
				p.incomeAt, p.lastSeen = now, now
			end
			local price0, price1 = Shop.price(CHEAP, 0, Tuning), Shop.price(CHEAP, 1, Tuning)
			p.coins = price0 + price1
			local shelf0 = #p.shelf
			local r = once("BuyEgg", p, "BuyEgg", { family = CHEAP, price = price0, nonce = "egg-1" }, now)
			check("m1 BuyEgg: charged once, one egg", r.ok and p.coins == price1 and #p.shelf == shelf0 + 1 and p.shop.bought[CHEAP] == 1, p.coins)
			r = serve(p, "BuyEgg", { family = CHEAP, price = price1, nonce = "egg-2" }, now + 10)
			check("m1 BuyEgg: a different nonce is a new purchase", r.ok and r["repeat"] == nil and p.coins == 0 and #p.shelf == shelf0 + 2, r.err)
			-- refusal amounts (a fresh city, nothing bought this window); a refused nonce replays its refusal, so that
			-- intent never buys later
			local q = baseCity()
			q.incomeAt, q.lastSeen = now, now
			q.coins = 3
			local qPrice = Shop.price(CHEAP, (q.shop and q.shop.count and q.shop.count[CHEAP]) or 0, Tuning)
			r = serve(q, "BuyEgg", { family = CHEAP, price = qPrice, nonce = "egg-3" }, now)
			check("m1 BuyEgg: not_enough_coins carries {need, have, price}", not r.ok and r.err == "not_enough_coins" and type(r.result) == "table"
				and r.result.need == qPrice - 3 and r.result.have == 3 and r.result.price == qPrice, r.err)
			q.coins = qPrice + 100
			local before = Rules.deepCopy(q)
			r = serve(q, "BuyEgg", { family = CHEAP, price = qPrice, nonce = "egg-3" }, now + 1)
			check("m1 BuyEgg: a refused nonce replays its refusal and buys nothing", not r.ok and r["repeat"] == true and deepEqual(before, q))
		end

		-- BuyLand: one land level, charged once
		do
			local p, now = baseCity()
			local price2, price3 = Land.price(2, Tuning), Land.price(3, Tuning)
			p.coins = price2
			local r = once("BuyLand", p, "BuyLand", { level = 2, price = price2, nonce = "land-1" }, now)
			check("m1 BuyLand: one level, charged once", r.ok and p.land.level == 2 and p.coins == 0)
			p.coins = price3 - 5
			r = serve(p, "BuyLand", { level = 3, price = price3, nonce = "land-2" }, now + 10)
			check("m1 BuyLand: not_enough_coins carries {need = 5, have}", not r.ok and r.err == "not_enough_coins" and type(r.result) == "table"
				and r.result.need == 5 and r.result.have == price3 - 5 and r.result.level == 3, r.err)
			p.coins = price3
			r = serve(p, "BuyLand", { level = 3, price = price3, nonce = "land-3" }, now + 11)
			check("m1 BuyLand: a different nonce is a new purchase", r.ok and p.land.level == 3 and p.coins == 0, r.err)
		end

		-- BlueprintPick: one stamp spend, one building
		do
			local p, now = baseCity()
			local Blueprint = Shared.Blueprint
			local id = "oak_tree"
			local book = Blueprint.bookOf(id)
			local cost = Blueprint.costFor(id, Tuning)
			p.stamps[book] = cost * 2
			local stored = p.storage[id] or 0
			local r = once("BlueprintPick", p, "BlueprintPick", { book = book, id = id, nonce = "pick-1" }, now)
			check("m1 BlueprintPick: one stamp spend, one building", r.ok and p.stamps[book] == cost and p.storage[id] == stored + 1)
			r = serve(p, "BlueprintPick", { book = book, id = id, nonce = "pick-2" }, now + 10)
			check("m1 BlueprintPick: a different nonce picks again", r.ok and p.stamps[book] == 0 and p.storage[id] == stored + 2, r.err)
			p.stamps[book] = cost - 3
			r = serve(p, "BlueprintPick", { book = book, id = id, nonce = "pick-3" }, now + 11)
			check("m1 BlueprintPick: not_enough_stamps carries {need = 3, have, cost}", not r.ok and r.err == "not_enough_stamps"
				and type(r.result) == "table" and r.result.need == 3 and r.result.have == cost - 3 and r.result.cost == cost, r.err)
		end

		-- ClaimWish: one claim, paid once
		do
			local p, now = baseCity()
			table.insert(p.wishes.Home.list, { uid = "m1w1", kind = "joy", params = { joy = 1 } })
			local coins0 = p.coins
			local reward = goalPay(p) -- M13 B40 (D9)
			local r = once("ClaimWish", p, "ClaimWish", { family = "Home", uid = "m1w1", nonce = "wish-1" }, now)
			check("m1 ClaimWish: one claim, paid once (a lost-reply retry is never no_wish)", r.ok and p.coins == coins0 + reward)
			table.insert(p.wishes.Home.list, { uid = "m1w2", kind = "joy", params = { joy = 1 } })
			r = serve(p, "ClaimWish", { family = "Home", uid = "m1w2", nonce = "wish-2" }, now + 10)
			check("m1 ClaimWish: a different nonce claims the next goal", r.ok and p.coins == coins0 + 2 * reward, r.err)
		end

		-- LoadCradle + Hatch: one egg warmed, one hatch, one stamp grant
		do
			local p, now = baseCity()
			local shelf0 = #p.shelf
			table.insert(p.shelf, { eggUid = "m1e1", eggType = "sprout" })
			table.insert(p.shelf, { eggUid = "m1e2", eggType = "sprout" })
			local r = once("LoadCradle", p, "LoadCradle", { cradle = 1, eggUid = "m1e1", nonce = "warm-1" }, now)
			check("m1 LoadCradle: one egg warmed (a retry is never cradle_busy)", r.ok and type(p.cradles.slots[1]) == "table"
				and p.cradles.slots[1].eggUid == "m1e1" and #p.shelf == shelf0 + 1)
			r = serve(p, "LoadCradle", { cradle = 2, eggUid = "m1e2", nonce = "warm-2" }, now + 10)
			check("m1 LoadCradle: a different nonce warms the next egg", r.ok and type(p.cradles.slots[2]) == "table" and #p.shelf == shelf0, r.err)
			local later = now + 4000
			local storage0 = Rules.deepCopy(p.storage)
			r = once("Hatch", p, "Hatch", { cradle = 1, eggUid = "m1e1", nonce = "hatch-1" }, later)
			local got = r.ok and r.result and r.result.buildingId
			local added = 0
			for bid, nb in p.storage do
				added += nb - (storage0[bid] or 0)
			end
			check("m1 Hatch: one building, cradle emptied once", got ~= nil and added == 1 and p.cradles.slots[1] == false, got)
			r = serve(p, "Hatch", { cradle = 2, eggUid = "m1e2", nonce = "hatch-2" }, later + 10)
			check("m1 Hatch: a different nonce hatches the next egg", r.ok and p.cradles.slots[2] == false and r["repeat"] == nil, r.err)
		end

		-- memory bound: a nonce is kept for 64 newer nonce replies per player, then forgotten (Game: NONCE_KEEP)
		do
			local m = Rules.newNonceMemory(64)
			Rules.nonceRemember(m, KEY, "Hatch", { nonce = "old" }, { ok = true, result = {} })
			for i = 1, 63 do
				Rules.nonceRemember(m, KEY, "Hatch", { nonce = "n" .. i }, { ok = true, result = {} })
			end
			local kept = Rules.nonceReplay(m, KEY, "Hatch", { nonce = "old" }) ~= nil
			Rules.nonceRemember(m, KEY, "Hatch", { nonce = "n64" }, { ok = true, result = {} })
			check("m1: a nonce is kept across 63 newer ones and dropped at the 64th", kept and Rules.nonceReplay(m, KEY, "Hatch", { nonce = "old" }) == nil)
		end

		-- every reply code is listed (the client word table is checked against this list by tools/qa_static.py S8: the
		-- client State module needs Remotes and cannot load here)
		do
			local listed: { [string]: boolean } = {}
			local dup = false
			for _, c in Rules.REPLY_CODES do
				dup = dup or listed[c] == true
				listed[c] = true
			end
			check("m1 codes: REPLY_CODES has no duplicates", not dup)
			local missing: { string } = {}
			local function need(c: any)
				if type(c) == "string" and not listed[c] then
					table.insert(missing, c)
				end
			end
			for _, c in Shop.ERRORS do
				need(c)
			end
			for _, c in Land.ERRORS do
				need(c)
			end
			for _, c in { "bad_pose", "outside_plot", "locked_land", "overlap", "occupied", "out_of_bounds", "bad_cell" } do
				need(c) -- Footprint reasons and their legacy names
			end
			-- refusals produced right here through Rules.apply
			local p, now = baseCity()
			local cases: any = {
				{ "Hatch", { cradle = 99 } }, { "Hatch", { cradle = 1, eggUid = 5 } }, { "Hatch", { cradle = 1 } },
				{ "LoadCradle", { cradle = 1 } }, { "LoadCradle", { cradle = 1, eggUid = "nope" } },
				{ "ClaimWish", { family = "Nope", uid = "x" } }, { "ClaimWish", { family = "Home", uid = "nope" } },
				{ "ClaimWish", { family = "Home", uid = "base_Home" } },
				{ "BlueprintPick", { book = "Nope", id = "oak_tree" } }, { "BlueprintPick", { book = Shared.Blueprint.bookOf("oak_tree"), id = "oak_tree" } },
				{ "BuyEgg", { family = "Pets", price = 1 } }, { "BuyEgg", { family = "Green", price = 1 } }, { "BuyEgg", { family = CHEAP, price = -1 } },
				{ "BuyLand", { level = 9 } }, { "React", { kind = "nope" } }, { "React", { kind = "wave", targetUserId = 1 } },
				{ "Visit", { target = 12345 } }, { "SetSetting", { key = "nope" } }, { "TutorialAck", { step = "nope" } },
				{ "Place", { kind = "nope", id = "x", x = 0, z = 0 } }, { "Store", { cx = 40.5, cz = 40.5 } },
				{ "Nope", {} },
			}
			for _, case in cases do
				local r = Rules.apply(p, case[1], case[2], ctx(now))
				if not r.ok then
					need(r.err)
				end
			end
			check("m1 codes: every code produced here, Shop.ERRORS, Land.ERRORS and the Footprint reasons are in Rules.REPLY_CODES",
				#missing == 0, table.concat(missing, ","))
			table.insert(lines, "NOTE m1 codes: client words for every REPLY_CODES entry are checked by tools/qa_static.py S8")
		end
	end

	-- QA-A bug 2 (Comfort fix pass): Move / Store take an optional id (and kind) naming WHICH item they mean; a different
	-- item now at the from-pose is refused `wrong_item` and nothing changes. No id = the old pose-only address.
	do
		local p, now = baseCity()
		p.storage.oak_tree = 1
		local P = { cx = 4.5, cz = 4.5 } -- the bakery's spot in baseCity
		local Q = { cx = 6.5, cz = 1.5 } -- a free cell
		local r = act(p, "Move", { fromCx = P.cx, fromCz = P.cz, cx = Q.cx, cz = Q.cz, rot = 0, id = "corner_bakery", kind = "building" }, now + 1)
		check("wrong_item: Move with the right id is accepted", r.ok, r.err)
		r = act(p, "Store", { cx = Q.cx, cz = Q.cz, id = "corner_bakery", kind = "building" }, now + 2)
		check("wrong_item: Store with the right id is accepted", r.ok and (p.storage.corner_bakery or 0) == 1, r.err)
		r = act(p, "Place", { kind = "building", id = "oak_tree", cx = Q.cx, cz = Q.cz, rot = 0 }, now + 3)
		check("wrong_item: an oak is placed on the bakery's later spot", r.ok, r.err)
		-- the QA repro: a stale request (the bakery's undo Q -> P) now addresses the oak
		expectFail("wrong_item: stale Move Q -> P naming the bakery (the oak is there now)", p, "Move",
			{ fromCx = Q.cx, fromCz = Q.cz, cx = P.cx, cz = P.cz, rot = 0, id = "corner_bakery", kind = "building" }, now + 4, "wrong_item")
		expectFail("wrong_item: Move with the right id but the wrong kind", p, "Move",
			{ fromCx = Q.cx, fromCz = Q.cz, cx = P.cx, cz = P.cz, rot = 0, id = "oak_tree", kind = "decor" }, now + 4, "wrong_item")
		expectFail("wrong_item: Store naming another building", p, "Store", { cx = Q.cx, cz = Q.cz, id = "corner_bakery", kind = "building" }, now + 4, "wrong_item")
		expectFail("wrong_item: legacy Store naming another building", p, "Store", { x = 6, z = 1, id = "corner_bakery" }, now + 4, "wrong_item")
		local function oakAt(c: any): boolean
			for _, it in p.plot.items do
				local cx, cz = Shared.Footprint.pose(it)
				if it.id == "oak_tree" and cx == c.cx and cz == c.cz then
					return true
				end
			end
			return false
		end
		check("wrong_item: the oak stayed at Q", oakAt(Q))
		r = act(p, "Move", { fromCx = Q.cx, fromCz = Q.cz, cx = P.cx, cz = P.cz, rot = 0, id = "oak_tree", kind = "building" }, now + 5)
		check("wrong_item: the same Move naming the oak is accepted", r.ok and oakAt(P), r.err)
		r = act(p, "Move", { fromCx = P.cx, fromCz = P.cz, cx = Q.cx, cz = Q.cz, rot = 0 }, now + 6)
		check("wrong_item: a Move without id still works (legacy, pose only)", r.ok and oakAt(Q), r.err)
		r = act(p, "Store", { cx = Q.cx, cz = Q.cz }, now + 7)
		check("wrong_item: a Store without id still works (legacy)", r.ok and (p.storage.oak_tree or 0) == 1, r.err)
		local listed = false
		for _, c in Rules.REPLY_CODES do
			listed = listed or c == "wrong_item"
		end
		check("wrong_item: listed in Rules.REPLY_CODES", listed)
	end

	-- 41. Fix pass B (QA-B bug 6, lead ruling): a nonce is never applied twice, however many newer requests came between,
	-- and a stored reply only answers its own action. Seam: Game's request handler runs Rules.nonceReplay -> (nothing
	-- stored) Rules.nonceStale -> (not stale) Rules.apply -> Rules.nonceRemember, with Rules.newNonceMemory(64) per player.
	-- `serve` below is that sequence. Client nonces are "<seq>:<guid>" (State.newNonce).
	do
		local Blueprint = Shared.Blueprint
		local function server(): (any, any)
			local mem = Rules.newNonceMemory(64)
			return function(p: any, action: string, payload: any, now: number): any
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
			end, mem
		end
		check("b6: nonceSeq reads the leading sequence", Rules.nonceSeq("12:ab") == 12 and Rules.nonceSeq("ab") == nil and Rules.nonceSeq(":ab") == nil
			and Rules.nonceSeq(string.rep("9", 16) .. ":x") == nil)
		local id = "oak_tree"
		local book = Blueprint.bookOf(id)
		local cost = Blueprint.costFor(id, Tuning)
		for _, newer in { 65, 200, 1000 } do
			local serve = server()
			local p, now = baseCity()
			p.stamps[book] = cost * 3
			local first = { book = book, id = id, nonce = "1:first" }
			local r = serve(p, "BlueprintPick", first, now)
			local stored = p.storage[id]
			local again = serve(p, "BlueprintPick", first, now + 1)
			check(`b6 ({newer}): the first send applies, an immediate retry replays`, r.ok and again.ok and again["repeat"] == true and p.storage[id] == stored, r.err)
			for k = 2, newer + 1 do
				serve(p, "BlueprintPick", { book = book, id = "no_such_building", nonce = k .. ":n" .. k }, now + k) -- refused, remembered
			end
			local before = Rules.deepCopy(p)
			r = serve(p, "BlueprintPick", first, now + newer + 5)
			check(`b6: the first nonce replayed after {newer} newer requests is refused stale_request, nothing applied`,
				not r.ok and r.err == "stale_request" and deepEqual(before, p) and p.storage[id] == stored, r.err)
			r = serve(p, "BlueprintPick", { book = book, id = id, nonce = "1:never-seen" }, now + newer + 6)
			check(`b6 ({newer}): an unseen nonce at or below the evicted sequence is refused too`, not r.ok and r.err == "stale_request" and deepEqual(before, p), r.err)
			r = serve(p, "BlueprintPick", { book = book, id = id, nonce = (newer + 2) .. ":next" }, now + newer + 7)
			check(`b6 ({newer}): the next new nonce still applies`, r.ok and p.storage[id] == stored + 1, r.err)
		end
		-- a nonce stored for one action never answers (or applies) another
		do
			local serve = server()
			local p, now = baseCity()
			p.stamps[book] = cost * 2
			local r = serve(p, "BlueprintPick", { book = book, id = id, nonce = "5:shared" }, now)
			local before = Rules.deepCopy(p)
			local r2 = serve(p, "ClaimWish", { family = "Home", uid = "nope", nonce = "5:shared" }, now + 1)
			check("b6: a nonce reused for another action is refused bad_payload, nothing changed", r.ok and not r2.ok and r2.err == "bad_payload"
				and r2["repeat"] == nil and deepEqual(before, p), r2.err)
			local r3 = serve(p, "BlueprintPick", { book = book, id = id, nonce = "5:shared" }, now + 2)
			check("b6: the stored reply still answers its own action", r3.ok and r3["repeat"] == true and deepEqual(before, p))
		end
		-- unsequenced (hand-made) nonces: kept as before inside the window, refused once one has been evicted
		do
			local serve, mem = server()
			local p, now = baseCity()
			p.stamps[book] = cost * 3
			local r = serve(p, "BlueprintPick", { book = book, id = id, nonce = "legacy" }, now)
			local stored = p.storage[id]
			check("b6: an unsequenced nonce replays inside the window", r.ok and serve(p, "BlueprintPick", { book = book, id = id, nonce = "legacy" }, now + 1)["repeat"] == true)
			for k = 1, 65 do
				serve(p, "BlueprintPick", { book = book, id = "no_such_building", nonce = "x" .. k }, now + 1 + k)
			end
			r = serve(p, "BlueprintPick", { book = book, id = id, nonce = "legacy" }, now + 100)
			check("b6: an evicted unsequenced nonce is refused stale_request, never applied twice", not r.ok and r.err == "stale_request" and p.storage[id] == stored, r.err)
			mem.forget("player")
			r = serve(p, "BlueprintPick", { book = book, id = id, nonce = "1:after-rejoin" }, now + 101)
			check("b6: forget (leave / reload) starts a new session: sequence 1 applies again", r.ok and p.storage[id] == stored + 1, r.err)
		end
		-- no nonce: applied exactly as before (never keyed)
		do
			local serve = server()
			local p, now = baseCity()
			p.stamps[book] = cost * 2
			local stored = p.storage[id] or 0
			serve(p, "BlueprintPick", { book = book, id = id }, now)
			serve(p, "BlueprintPick", { book = book, id = id }, now + 1)
			check("b6: requests without a nonce apply as before", p.storage[id] == stored + 2)
		end
		local listed = false
		for _, c in Rules.REPLY_CODES do
			listed = listed or c == "stale_request"
		end
		check("b6: stale_request is listed in Rules.REPLY_CODES", listed)
	end

	-- 42. M10 (A25): the seasonal Christmas egg through the real rules. M11 (B11): ON = the live Tuning (it always snows;
	-- christmas = "snowfall"); OFF = Shared.Events.override.snowfall = false (the table the Studio switch writes) or the
	-- snowfall line removed from Tuning.EVENTS for a moment (the owner's switch). Both are always restored.
	do
		local Events = Shared.Events
		local T = Shared.Tuning
		local okX, errX = pcall(function()
			if not (Events and Eggs.types.christmas and T.SHOP and T.SHOP.Christmas) then
				check("m10 xmas: Shared.Events, the christmas egg and the Christmas row exist", false)
				return
			end
			Events.override = {}
			local NOV = 1795000000 -- 2026-11-18 UTC: before the event (dates only)
			local XM: { [string]: boolean } = {}
			for _, id in Shared.Buildings.byTheme.christmas or {} do
				XM[id] = true
			end
			local lcgS = 41008
			local en = 0
			local function xctx(now: number): any
				return { now = now, rand = function(): number
					lcgS = (1664525 * lcgS + 1013904223) % 4294967296
					return lcgS / 4294967296
				end, newUid = function(): string
					en += 1
					return "xm" .. tostring(en)
				end, extra = { visitTargets = {} } }
			end
			local function fresh(): any
				local p = Rules.newProfile(NOV - 600)
				Rules.onLoad(p, NOV, xctx(NOV))
				p.tutorial = { step = "done", done = true }
				p.coins = 5000
				return p
			end
			-- (a) new profiles carry the seasonal book / first-egg keys (derived Rules.THEMES), event on or off
			local p0 = fresh()
			check("m10 xmas: new profile stamps.christmas = 0, firstRandomDone.christmas = false", p0.stamps.christmas == 0
				and p0.firstRandomDone.christmas == false)
			-- (b) event OFF: BuyEgg refused bad_family, nothing changed
			Events.override.snowfall = false
			local p = fresh()
			local before = Rules.deepCopy({ coins = p.coins, shelf = p.shelf, shop = p.shop })
			local r = Rules.apply(p, "BuyEgg", { key = "Christmas", price = 250 }, xctx(NOV))
			check("m10 xmas: event off -> BuyEgg Christmas refused bad_family", not r.ok and r.err == "bad_family", r.err)
			check("m10 xmas: event off -> the refused BuyEgg changed nothing (coins, shelf, shop)",
				deepEqual(before, { coins = p.coins, shelf = p.shelf, shop = p.shop }))
			local st = Rules.publicState(p, NOV)
			local listed = false
			for _, o in st.shop.offers do
				listed = listed or o.key == "Christmas"
			end
			-- M13P2 B50 / M13P3 B72: 8 ladder rows + the Void row = 9 (was 8)
			check("m10 xmas: event off -> no Christmas offer in state.shop", not listed and #st.shop.offers == 9, #st.shop.offers)
			local book = false
			for _, b in st.books do
				book = book or b.book == "christmas"
			end
			check("m10 xmas: event off, no xm_ building owned -> no Christmas book", not book)
			check("m10 xmas: event off, nothing held -> no Christmas collection card", st.collection.christmas == nil)
			-- (c) event ON (the live snow, no override): offered with the shop odds, bought for 250 earned coins
			Events.override.snowfall = nil
			st = Rules.publicState(p, NOV)
			local offer = nil
			for _, o in st.shop.offers do
				offer = if o.key == "Christmas" then o else offer
			end
			-- M13P3 B72: only the Void row (Premium) follows it
			check("m10 xmas: event on -> the Christmas offer is listed just before the Void row", offer ~= nil and st.shop.offers[#st.shop.offers - 1] == offer
				and st.shop.offers[#st.shop.offers].key == "Void")
			check("m11 santa: the offer carries vendor = santa", offer ~= nil and offer.vendor == "santa")
			if offer then
				check("m10 xmas: offer odds = Eggs.displayOdds (the roll table)", deepEqual(offer.odds.byRarity, Eggs.displayOdds("christmas").byRarity))
				check("m10 xmas: offer price = Shop.price(Christmas, 0), first-egg hatch = Eggs first time (M13 round 2: read)",
					offer.price == Shop.price("Christmas", 0, Tuning) and offer.hatchSeconds == Eggs.hatchSeconds("christmas", false), offer.price)
			end
			book = false
			for _, b in st.books do
				book = book or b.book == "christmas"
			end
			check("m10 xmas: event on -> the Christmas book is listed", book)
			-- M14 P3 S1: the Christmas egg costs 15 earned gems, flat (coins untouched)
			p.gems = 15
			local coinsX = p.coins
			r = Rules.apply(p, "BuyEgg", { key = "Christmas", gems = 15 }, xctx(NOV + 1))
			check("m10 xmas: event on -> BuyEgg Christmas ok, 15 gems (coins untouched)", r.ok and r.result.price == 15 and p.gems == 0
				and p.coins == coinsX, r.err)
			local egg = p.shelf[#p.shelf]
			check("m10 xmas: the bought egg is a christmas egg on the shelf", egg ~= nil and egg.eggType == "christmas")
			-- (d) event OFF again: the owned egg still loads, warms (first egg 30 s) and hatches an xm_ building
			Events.override.snowfall = false
			do -- M10 (lead, A28 bug): a held egg alone lists the book off-season, so its odds can be read somewhere
				local held = false
				for _, bk in Rules.publicState(p, NOV + 9).books do
					held = held or bk.theme == "christmas"
				end
				check("m10 xmas: event off, only an egg held -> the Christmas book is listed", held)
			end
			local slot = 1
			p.cradles.slots[1] = false -- the starter cottage egg is not needed here
			local XF = Eggs.hatchSeconds("christmas", false) -- M13 round 2: the first christmas egg's time, read (was 30)
			r = Rules.apply(p, "LoadCradle", { cradle = slot, eggUid = egg.eggUid }, xctx(NOV + 10))
			check("m10 xmas: event off -> the owned egg loads (first christmas egg: Eggs first time)", r.ok and p.cradles.slots[slot]
				and p.cradles.slots[slot].readyAt == NOV + 10 + XF, r.err)
			r = Rules.apply(p, "Hatch", { cradle = slot, eggUid = egg.eggUid }, xctx(NOV + 9 + XF))
			check("m10 xmas: not ready a second early", not r.ok and r.err == "not_ready", r.err)
			r = Rules.apply(p, "Hatch", { cradle = slot, eggUid = egg.eggUid }, xctx(NOV + 10 + XF))
			check("m10 xmas: event off -> it hatches an xm_ building, +1 christmas stamp", r.ok and XM[r.result.buildingId] == true
				and p.stamps.christmas == 1 and p.firstRandomDone.christmas == true, r.ok and r.result.buildingId or r.err)
			st = Rules.publicState(p, NOV + 41)
			book = false
			for _, b in st.books do
				book = book or b.book == "christmas"
			end
			check("m10 xmas: event off, an xm_ building owned -> the Christmas book is listed", book)
			check("m10 xmas: state.odds.christmas = Eggs.odds (shown all year)", deepEqual(st.odds.christmas, Eggs.odds("christmas")))
			check("m10 xmas: the collection card appears once held", st.collection.christmas ~= nil and st.collection.christmas.have == 1
				and st.collection.christmas.total == 8)
			-- (e) 2,000 owned christmas eggs hatched with the event OFF: only xm_, every building reached, frequency ~ odds
			local counts: { [string]: number } = {}
			local foreign = 0
			local q = fresh()
			for i = 1, 2000 do
				q.cradles.slots[1] = { eggUid = "xmh" .. i, eggType = "christmas", startedAt = NOV, readyAt = NOV }
				local h = Rules.apply(q, "Hatch", { cradle = 1, eggUid = "xmh" .. i }, xctx(NOV + 1))
				local id = h.ok and h.result.buildingId or "?"
				counts[id] = (counts[id] or 0) + 1
				foreign += if XM[id] then 0 else 1
			end
			check("m10 xmas: 2,000 hatches (event off) roll only xm_ buildings", foreign == 0, foreign)
			local okF, worst = true, ""
			for _, o in Eggs.odds("christmas") do
				local n = counts[o.id] or 0
				local pr = o.percent / 100
				local tol = 5 * math.sqrt(pr * (1 - pr) / 2000)
				if n == 0 or math.abs(n / 2000 - pr) > tol then
					okF, worst = false, o.id .. " " .. n
				end
			end
			check("m10 xmas: every xm_ building reached, each within 5 sigma of its shown odds", okF, worst)
			-- (f) M11 (B11): Visit "santa" only while it snows; shop / plaza unaffected
			local function visit(target: string): any
				return Rules.apply(fresh(), "Visit", { target = target }, xctx(NOV + 50))
			end
			Events.override = {}
			check("m11 santa: snowing -> Visit santa ok", visit("santa").ok == true)
			Events.override.snowfall = false
			local rv = visit("santa")
			check("m11 santa: override snowfall off -> Visit santa refused bad_target", not rv.ok and rv.err == "bad_target", rv.err)
			check("m11 santa: shop and plaza still ok without snow", visit("shop").ok and visit("plaza").ok)
			Events.override = {}
		end)
		Events.override = {}
		check("m10 xmas: section ran", okX, errX)
		-- (g) M11 (B11): the owner's switch itself: the snowfall line removed from the live Tuning for a moment (restored
		-- below whatever happens): no row, BuyEgg refused, Visit santa refused, the Book only for a holder, owned eggs hatch
		local savedSnow = T.EVENTS and T.EVENTS.snowfall
		local okS, errS = pcall(function()
			if not (Events and T.EVENTS and savedSnow) then
				check("m11 switch: live Tuning.EVENTS.snowfall exists", false)
				return
			end
			Events.override = {}
			T.EVENTS.snowfall = nil
			local NOW = 1795000000
			local ctx = { now = NOW, rand = function(): number
				return 0.5
			end, newUid = (function()
				local n = 0
				return function(): string
					n += 1
					return "sw" .. n
				end
			end)(), extra = { visitTargets = {} } }
			local p = Rules.newProfile(NOW - 600)
			Rules.onLoad(p, NOW, ctx)
			p.tutorial = { step = "done", done = true }
			p.coins = 5000
			check("m11 switch: Events.active christmas and snowfall both off", not Events.active("christmas", NOW, T)
				and not Events.active("snowfall", NOW, T))
			local st = Rules.publicState(p, NOW)
			local listed, book = false, false
			for _, o in st.shop.offers do
				listed = listed or o.key == "Christmas"
			end
			for _, b in st.books do
				book = book or b.book == "christmas"
			end
			check("m11 switch: no Christmas offer, 9 offers (8 ladder + the Void row, M13P2 B50; was 8)", not listed and #st.shop.offers == 9, #st.shop.offers)
			check("m11 switch: no Christmas book for a player holding nothing of it", not book)
			local r = Rules.apply(p, "BuyEgg", { key = "Christmas", price = 250 }, ctx)
			check("m11 switch: BuyEgg Christmas refused bad_family, coins kept", not r.ok and r.err == "bad_family" and p.coins == 5000, r.err)
			r = Rules.apply(p, "Visit", { target = "santa" }, ctx)
			check("m11 switch: Visit santa refused bad_target", not r.ok and r.err == "bad_target", r.err)
			table.insert(p.shelf, { eggUid = "swegg", eggType = "christmas" })
			book = false
			for _, b in Rules.publicState(p, NOW).books do
				book = book or b.book == "christmas"
			end
			check("m11 switch: holding a Christmas egg -> the Book is listed (holds anything)", book)
			p.cradles.slots[1] = false
			r = Rules.apply(p, "LoadCradle", { cradle = 1, eggUid = "swegg" }, ctx)
			check("m11 switch: the owned Christmas egg loads", r.ok == true, r.err)
			ctx.now = NOW + 31
			r = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "swegg" }, ctx)
			check("m11 switch: and hatches an xm_ building", r.ok and string.sub(r.result.buildingId, 1, 3) == "xm_", r.ok and r.result.buildingId or r.err)
		end)
		if T.EVENTS then
			T.EVENTS.snowfall = savedSnow
		end
		Events.override = {}
		check("m11 switch: section ran, snowfall line restored", okS and T.EVENTS.snowfall == savedSnow, errS)
	end

	-- M12 B36 (owner change 6): LoadCradle without `cradle` = the server picks the lowest-index free unlocked nest (first
	-- from the left), refuses all_busy when none is free, and may take `eggType` (one egg of that type) instead of eggUid.
	-- Rapid clicks = separate nonces, applied one by one inside the player's lock (Game): exactly what `serve` runs.
	do
		local p, now = baseCity()
		p.cradles.unlocked = 3
		p.cradles.slots = { { eggUid = "b36_ready", eggType = "sprout", startedAt = now - 999, readyAt = now - 1 }, false, false }
		for i = 1, 3 do
			table.insert(p.shelf, { eggUid = "b36_s" .. i, eggType = "sprout" })
		end
		table.insert(p.shelf, { eggUid = "b36_c1", eggType = "cozy" })
		local r = act(p, "LoadCradle", { eggType = "sprout" }, now)
		check("m12 auto: first free nest (2; the Ready egg in 1 stays)", r.ok and r.result.cradle == 2 and p.cradles.slots[2].eggUid == "b36_s1"
			and p.cradles.slots[1].eggUid == "b36_ready", r.err)
		check("m12 auto: result names the egg, one egg left the shelf", r.ok and r.result.eggUid == "b36_s1" and #p.shelf == 3, #p.shelf)
		r = act(p, "LoadCradle", { eggUid = "b36_c1" }, now + 1)
		check("m12 auto: by eggUid too, next free nest 3", r.ok and r.result.cradle == 3 and p.cradles.slots[3].eggType == "cozy", r.err)
		expectFail("m12 auto: all busy", p, "LoadCradle", { eggType = "sprout" }, now + 2, "all_busy")
		p.cradles.slots[3] = false
		p.cradles.unlocked = 2
		expectFail("m12 auto: a locked nest is never picked", p, "LoadCradle", { eggType = "sprout" }, now + 3, "all_busy")
		p.cradles.unlocked = 3
		expectFail("m12 auto: no egg of that type", p, "LoadCradle", { eggType = "nope" }, now + 4, "no_egg")
		expectFail("m12 auto: no egg named", p, "LoadCradle", {}, now + 4, "bad_egg")
		r = act(p, "LoadCradle", { cradle = 3, eggUid = "b36_s3" }, now + 5)
		check("m12 explicit: cradle + eggUid still loads that nest", r.ok and r.result.cradle == 3 and p.cradles.slots[3].eggUid == "b36_s3", r.err)
		-- the tutorial's warm step advances on the one-click shape (the coach's "Tap your egg")
		local q = Rules.newProfile(now)
		q.tutorial.step = "warm_egg"
		q.cradles.unlocked, q.cradles.slots = 3, { false, false, false }
		table.insert(q.shelf, { eggUid = "b36_tut", eggType = "suburban_classic" })
		r = act(q, "LoadCradle", { eggType = "suburban_classic" }, now)
		check("m12 tutorial: warm_egg -> done on a one-click load (nest 1)", r.ok and r.result.cradle == 1 and q.tutorial.done == true
			and q.tutorial.step == "done", r.err or q.tutorial.step)
	end
	do
		local p, now = baseCity()
		p.cradles.unlocked = 3
		p.cradles.slots = { { eggUid = "b36_w", eggType = "sprout", startedAt = now, readyAt = now + 300 }, false, { eggUid = "b36_r", eggType = "sprout", startedAt = now - 999, readyAt = now - 1 } }
		for i = 1, 10 do
			table.insert(p.shelf, { eggUid = "b36_r" .. i, eggType = "sprout" })
		end
		local shelf0 = #p.shelf
		local mem = Rules.newNonceMemory(64)
		local function serve(payload: any, t: number): any
			local again = Rules.nonceReplay(mem, "player", "LoadCradle", payload)
			if again ~= nil then
				return again
			end
			local res = Rules.apply(p, "LoadCradle", payload, ctx(t))
			Rules.nonceRemember(mem, "player", "LoadCradle", payload, res)
			return res
		end
		local okN, busyN, other = 0, 0, 0
		for i = 1, 10 do
			local r = serve({ eggType = "sprout", nonce = "b36-" .. i }, now)
			if r.ok then
				okN += 1
			elseif r.err == "all_busy" then
				busyN += 1
			else
				other += 1
			end
		end
		check("m12 rapid: 10 clicks, one free nest -> exactly 1 loaded, 9 all_busy", okN == 1 and busyN == 9 and other == 0, `{okN}/{busyN}/{other}`)
		check("m12 rapid: shelf lost exactly one egg, it sits in nest 2", #p.shelf == shelf0 - 1 and type(p.cradles.slots[2]) == "table"
			and p.cradles.slots[2].eggUid == "b36_r1", #p.shelf)
		local seen, uniq = {}, true
		for i = 1, 3 do
			local sl = p.cradles.slots[i]
			if type(sl) == "table" then
				uniq = uniq and not seen[sl.eggUid]
				seen[sl.eggUid] = true
			end
			for _, e in p.shelf do
				uniq = uniq and not (type(sl) == "table" and e.eggUid == sl.eggUid)
			end
		end
		check("m12 rapid: every egg is in exactly one place (no nest holds two, none both shelf and nest)", uniq)
		p.cradles.slots[2] = false
		local r1 = serve({ eggType = "sprout", nonce = "b36-retry" }, now + 1)
		local r2 = serve({ eggType = "sprout", nonce = "b36-retry" }, now + 2)
		check("m12 retry: the same nonce loads once and replays", r1.ok and r2.ok and r2["repeat"] == true and r2.result.cradle == 2
			and #p.shelf == shelf0 - 2, #p.shelf)
		local r3 = serve({ eggType = "sprout", nonce = "b36-1" }, now + 3)
		check("m12 retry: an old nonce replays its first reply, nothing applied", r3["repeat"] == true and #p.shelf == shelf0 - 2)
	end

	-- M13P3 B72 (contract 4B; replaces M13P2 B50's "coming soon" block): the Void Egg through Rules. BuyEgg Void is refused
	-- `locked` at 0 Charters and changes nothing; at 1 Charter it sells for the shown price (100,000 first) and puts a
	-- `void` egg on the shelf; a replayed nonce (the replay memory, the way Game serves it) returns the first reply and
	-- charges once; a stale price charges nothing. The egg warms 90 s (first) then 180 s; each forced rarity hatches, the
	-- stamps go to the Void Book, and publicState lists the Void Book with its seven picks.
	do
		local mem = Rules.newNonceMemory(64)
		local KEY = "b72"
		local function serve(p: any, payload: any, now: number): any
			local again = Rules.nonceReplay(mem, KEY, "BuyEgg", payload)
			if again ~= nil then
				return again
			end
			local res = Rules.apply(p, "BuyEgg", payload, ctx(now))
			Rules.nonceRemember(mem, KEY, "BuyEgg", payload, res)
			return res
		end
		-- 0 Charters: locked, whatever the coins / price / key form; nothing changes
		local allLocked = true
		for _, coins in { 0, 1e12 } do
			for _, payload in { { key = "Void", gems = 60 }, { family = "Void", gems = 60 }, { key = "Void", price = 1 } } do
				local p, now = baseCity()
				p.rebirths, p.coins, p.gems = 0, coins, coins -- M14 P3 S1: gems too (the Void row is a gem row)
				local before = Rules.deepCopy(p)
				local r = Rules.apply(p, "BuyEgg", payload, ctx(now))
				allLocked = allLocked and not r.ok and r.err == "locked" and deepEqual(before, p)
			end
		end
		check("b72 void: BuyEgg Void at 0 Charters = locked (key / family, coins 0 / huge), profile deep-equal", allLocked)
		-- 1 Charter: sells at the shown price; a replayed nonce charges once
		-- M14 P3 S1: the Void row costs 60 earned gems, flat; coins are never charged (was 100,000 coins + 10 %)
		local p, now = baseCity()
		p.rebirths, p.coins, p.gems = 1, 250000, 150
		local st = Rules.publicState(p, now)
		local offer = nil
		for _, o in st.shop.offers do
			offer = if o.key == "Void" then o else offer
		end
		check("b72 void: publicState offers Void (premium, not locked, price 60 gems)", offer ~= nil and offer.vendor == "premium"
			and offer.state ~= "locked" and offer.price == 60 and offer.currency == "gems", offer and offer.state)
		local shelf0 = #p.shelf
		local stale = Rules.apply(p, "BuyEgg", { key = "Void", price = 100000 }, ctx(now))
		check("b72 void: a stale (coin) price is refused price_changed and charges nothing", not stale.ok and stale.err == "price_changed"
			and p.gems == 150 and #p.shelf == shelf0, stale.err)
		local r1 = serve(p, { key = "Void", gems = 60, nonce = "b72:1" }, now + 1)
		local r2 = serve(p, { key = "Void", gems = 60, nonce = "b72:1" }, now + 2)
		check("b72 void: buy at 1 Charter charges 60 gems and shelves one void egg", r1.ok and p.gems == 90 and #p.shelf == shelf0 + 1
			and p.shelf[#p.shelf].eggType == "void" and p.shop.count.Void == 1, r1.err)
		check("b72 void: the same nonce again replays the first reply (repeat), charges nothing more", r2.ok and r2["repeat"] == true
			and p.gems == 90 and #p.shelf == shelf0 + 1 and p.shop.count.Void == 1)
		local nextW = (math.floor(now / Tuning.SHOP_WINDOW_SECONDS) + 1) * Tuning.SHOP_WINDOW_SECONDS + 1 -- stock may be 1 per window
		local r3 = serve(p, { key = "Void", gems = 60, nonce = "b72:2" }, nextW)
		check("b72 void: a new nonce buys the next at 60 (flat)", r3.ok and p.gems == 30 and p.shop.count.Void == 2, r3.err)
		local r4 = serve(p, { key = "Void", gems = 60, nonce = "b72:3" }, nextW)
		check("b72 void: then not_enough_gems (need 30) or limit_reached, nothing charged", not r4.ok
			and (r4.err == "not_enough_gems" or r4.err == "limit_reached") and p.gems == 30, r4.err)
		-- warm and hatch: first one 90 s, then 180 s; every rarity through a forced roll; stamps into the Void Book
		local seen = {}
		local t = now + 10
		for i, id in { "void_stargazer_cottage", "void_orrery_tower", "void_eclipse_observatory", "void_stargazer_cottage" } do
			table.insert(p.shelf, { eggUid = "b72e" .. i, eggType = "void" })
			local l = Rules.apply(p, "LoadCradle", { cradle = 1, eggUid = "b72e" .. i }, ctx(t))
			check("b72 void: LoadCradle egg " .. i .. " warms " .. (if i == 1 then 90 else 180) .. " s", l.ok and l.result.readyAt == t + (if i == 1 then 90 else 180), l.err)
			t = l.result.readyAt
			local rv = Rules.forcedRand("void", id)
			local stamps0 = p.stamps.void or 0
			local h = Rules.apply(p, "Hatch", { cradle = 1, eggUid = "b72e" .. i },
				{ now = t, rand = function() return rv end, newUid = newUid, extra = { visitTargets = {} } })
			local b = Buildings.byId[id]
			check("b72 void: hatch " .. i .. " gives " .. id .. " (" .. b.rarity .. "), +" .. (if seen[id] then 2 else 1) .. " Void stamps",
				h.ok and h.result.buildingId == id and p.storage[id] ~= nil and p.stamps.void == stamps0 + (if seen[id] then 2 else 1), h.err)
			seen[id] = true
			t += 1
		end
		local st2 = Rules.publicState(p, t)
		local book = nil
		for _, b in st2.books do
			book = if b.book == "void" then b else book
		end
		check("b72 void: the Void Book is listed with its seven picks and 5 stamps", book ~= nil and #book.picks == 7 and book.stamps == 5
			and book.name == "Void", book and book.stamps)
		check("b72 void: Void collection card 3 / 7", st2.collection.void ~= nil and st2.collection.void.have == 3 and st2.collection.void.total == 7)
		-- a fresh profile: the Void Book is listed (0 stamps), stamps.void / firstRandomDone.void exist
		local f = Rules.newProfile(T0)
		check("b72 void: new profile has stamps.void = 0 and firstRandomDone.void = false", f.stamps.void == 0 and f.firstRandomDone.void == false)
		check("b72 void: coming_soon is no longer a reply code", table.find(Rules.REPLY_CODES, "coming_soon") == nil)
		check("b72 void: devGrant can shelve a void egg (Studio test path)", (function()
			local g, gnow = baseCity()
			local res = Rules.devGrant(g, { shelf = { "void" } }, ctx(gnow))
			return res.ok and g.shelf[#g.shelf].eggType == "void"
		end)())
	end

	-- M13P2 B51 (R13-16, P5): BuyDecor at the Garden Stall. Known shop id, enough coins, shown price = server price, then
	-- coins -= price and decorOwned[id] += 1, nothing else; refusals change nothing; a replayed nonce or a lost reply
	-- (served through the nonce memory the way Game does) charges once; the bought copy places / moves / stores through
	-- the existing handlers and adds no income and no Likes.
	do
		local Decor, Shop, Economy, Joy = Shared.Decor, Shared.Shop, Shared.Economy, Shared.Joy
		local ROWS = Tuning.DECOR_SHOP
		-- M14 P4 DC1: the stall sells 25 rows now (DecorSpec pins them); the B51 checks below keep the four first ones
		local OLD4 = {}
		for _, row in ROWS do
			if row.id == "flowerbed" or row.id == "hedge" or row.id == "bench" or row.id == "lamp_post" then
				table.insert(OLD4, row)
			end
		end
		local mem = Rules.newNonceMemory(4)
		local seq = 0
		local function serve(p: any, payload: any, now: number): any
			local again = Rules.nonceReplay(mem, "b51", "BuyDecor", payload)
				or Rules.nonceStale(mem, "b51", "BuyDecor", payload)
			if again ~= nil then
				return again
			end
			local res = Rules.apply(p, "BuyDecor", payload, ctx(now))
			Rules.nonceRemember(mem, "b51", "BuyDecor", payload, res)
			return res
		end
		local function fresh(coins: number): (any, number)
			local p, now = baseCity()
			p.decorOwned = { flowerbed = 1 }
			p.coins = coins
			return p, now
		end
		-- deep-equal apart from coins and the one count
		local function sameExcept(before: any, after: any, id: string): boolean
			local a, b = Rules.deepCopy(before), Rules.deepCopy(after)
			a.coins, b.coins = nil, nil
			a.decorOwned[id], b.decorOwned[id] = nil, nil
			return deepEqual(a, b)
		end
		check("b51: DECOR_SHOP keeps flowerbed 40, hedge 60, bench 100, lamp_post 150 in that order (M14 P4: of 25 rows)",
			#ROWS == 25 and #OLD4 == 4 and OLD4[1].id == "flowerbed" and OLD4[1].price == 40 and OLD4[2].id == "hedge" and OLD4[2].price == 60
				and OLD4[3].id == "bench" and OLD4[3].price == 100 and OLD4[4].id == "lamp_post" and OLD4[4].price == 150)
		check("b51: BuyDecor is an action and a nonce action", table.find(Rules.ACTIONS, "BuyDecor") ~= nil and Rules.NONCE_ACTIONS.BuyDecor == true)
		check("b51: Shop.VENDORS.garden = \"Garden Stall\"", Shop.VENDORS.garden == "Garden Stall")
		-- happy path, exact coins, one coin short: every id
		for _, row in ROWS do
			local p, now = fresh(row.price) -- exact
			local before = Rules.deepCopy(p)
			local r = Rules.apply(p, "BuyDecor", { id = row.id, price = row.price }, ctx(now))
			check(`b51 {row.id}: exact coins buys one (coins 0, owned +1, result)`, r.ok and p.coins == 0
				and p.decorOwned[row.id] == (before.decorOwned[row.id] or 0) + 1 and r.result.owned == p.decorOwned[row.id]
				and r.result.price == row.price and r.grant == true, r.err)
			check(`b51 {row.id}: nothing else changed`, sameExcept(before, p, row.id))
			check(`b51 {row.id}: lifetimeCoins not lowered`, p.lifetimeCoins == before.lifetimeCoins)
			local q, qnow = fresh(row.price - 1)
			local qb = Rules.deepCopy(q)
			local s = Rules.apply(q, "BuyDecor", { id = row.id, price = row.price }, ctx(qnow))
			check(`b51 {row.id}: one coin short = not_enough_coins need 1, nothing changed`, not s.ok and s.err == "not_enough_coins"
				and s.result.need == 1 and s.result.price == row.price and deepEqual(qb, q), s.err)
		end
		-- wrong shown price: price_changed with the real one, nothing charged
		for _, shown in { 39, 41, 0, -40, "40", 1e300 } do
			local p, now = fresh(1000)
			local before = Rules.deepCopy(p)
			local r = Rules.apply(p, "BuyDecor", { id = "flowerbed", price = shown }, ctx(now))
			check(`b51: shown price {tostring(shown)} = price_changed (price 40), nothing changed`, not r.ok and r.err == "price_changed"
				and r.result.price == 40 and deepEqual(before, p), r.err)
		end
		-- unknown ids, path, a building id, garbage payloads: bad_id (or the envelope's bad_payload), nothing changed
		for _, id in { "path", "cozy_cottage", "oak_tree", "Flowerbed", "lamp", "", 5, true, false } do
			local p, now = fresh(1000)
			local before = Rules.deepCopy(p)
			local r = Rules.apply(p, "BuyDecor", { id = id, price = 40 }, ctx(now))
			check(`b51: id {tostring(id)} refused bad_id, nothing changed`, not r.ok and r.err == "bad_id" and deepEqual(before, p), r.err)
		end
		for _, payload in { {}, { price = 40 }, { id = { "flowerbed" }, price = 40 }, "flowerbed", 40, true } do
			local p, now = fresh(1000)
			local before = Rules.deepCopy(p)
			local r = Rules.apply(p, "BuyDecor", payload, ctx(now))
			check(`b51: garbage payload {typeof(payload)} refused, nothing changed`, not r.ok and (r.err == "bad_id" or r.err == "bad_payload")
				and deepEqual(before, p), r.err)
		end
		-- a corrupt wallet never buys
		for _, coins in { -100, 0 / 0, math.huge } do
			local p, now = fresh(0)
			p.coins = coins
			local r = Rules.apply(p, "BuyDecor", { id = "hedge", price = 60 }, ctx(now))
			check(`b51: wallet {tostring(coins)} = not_enough_coins`, not r.ok and r.err == "not_enough_coins" and Decor.ownedCount(p.decorOwned, "hedge") == 0, r.err)
		end
		-- a replayed nonce and a lost reply charge once and add one
		do
			local p, now = fresh(1000)
			seq += 1
			local payload = { id = "bench", price = 100, nonce = seq .. ":b51" }
			local r1 = serve(p, payload, now)
			local r2 = serve(p, payload, now + 1) -- the client's retry after a lost reply (same nonce)
			local r3 = serve(p, payload, now + 2)
			check("b51: one nonce sent three times = one bench, 100 coins once", r1.ok and r2.ok and r3.ok and r2["repeat"] == true
				and r3["repeat"] == true and p.coins == 900 and p.decorOwned.bench == 1, p.coins)
			check("b51: the replay answers the first result", r2.result.owned == 1 and r2.result.coins == 900)
			-- a refused nonce replays its refusal; a new nonce then buys
			local q, qnow = fresh(10)
			seq += 1
			local bad = { id = "lamp_post", price = 150, nonce = seq .. ":b51" }
			local a, b = serve(q, bad, qnow), serve(q, bad, qnow + 1)
			check("b51: a refused nonce replays not_enough_coins (repeat), nothing bought", not a.ok and not b.ok and b["repeat"] == true
				and b.err == "not_enough_coins" and q.coins == 10 and Decor.ownedCount(q.decorOwned, "lamp_post") == 0)
			-- a stale nonce (evicted from the 4-reply memory) never applies
			for _ = 1, 6 do
				seq += 1
				serve(p, { id = "flowerbed", price = 40, nonce = seq .. ":b51" }, now + 3)
			end
			local coins, owned = p.coins, p.decorOwned.bench
			local st = serve(p, payload, now + 4)
			check("b51: a stale nonce is refused stale_request, nothing charged", not st.ok and st.err == "stale_request"
				and p.coins == coins and p.decorOwned.bench == owned, st.err)
			check("b51: six more flowerbeds bought with six nonces (owned 1 + 6)", p.decorOwned.flowerbed == 7 and coins == 900 - 6 * 40, p.decorOwned.flowerbed)
		end
		-- any wallet size (no cap): above 2^40 coins
		do
			local big = 2 ^ 40 + 12345
			local p, now = fresh(big)
			local r = Rules.apply(p, "BuyDecor", { id = "lamp_post", price = 150 }, ctx(now))
			check("b51: a wallet above 2^40 buys, exact coins after", r.ok and p.coins == big - 150 and p.decorOwned.lamp_post == 1, r.err)
		end
		-- the view equals Tuning.DECOR_SHOP (+ name, owned); owned = decorOwned (placed included)
		do
			local p, now = fresh(1000)
			p.decorOwned = { flowerbed = 3, hedge = 2 }
			p.plot.decor = { { id = "flowerbed", x = 3, z = 5, r = 0 }, { id = "hedge", x = 5, z = 5, r = 0 } }
			local v = Rules.publicState(p, now).decorShop
			local ok = type(v) == "table" and #v == #ROWS
			for i, row in ROWS do
				local e = v[i] or {}
				ok = ok and e.id == row.id and e.price == row.price and e.name == Decor.byId[row.id].name
					and e.owned == Decor.ownedCount(p.decorOwned, row.id)
			end
			check("b51: publicState.decorShop = Tuning.DECOR_SHOP in order, names from Decor, owned = decorOwned (placed included)", ok)
			check("b51: the view never lists path", (function()
				for _, e in v do
					if e.id == "path" then
						return false
					end
				end
				return true
			end)())
		end
		-- the stall never lists an egg, no egg vendor lists decor (set equality per vendor)
		do
			local view = Shop.view(Rules.newProfile(T0), T0, Tuning, Config)
			local function keys(vendor: string): string
				local out = {}
				for _, o in Shop.forVendor(view.offers, vendor) do
					table.insert(out, o.key or o.family)
				end
				table.sort(out)
				return table.concat(out, ",")
			end
			local ladder = table.clone(Tuning.SHOP_LADDER)
			table.sort(ladder)
			check("b51: standard = the 8 ladder rows", keys("standard") == table.concat(ladder, ","), keys("standard"))
			check("b51: premium = {Void}, santa = {Christmas}", keys("premium") == "Void" and keys("santa") == "Christmas")
			check("b51: garden lists no egg row", keys("garden") == "")
			local ids = {}
			for _, row in ROWS do
				table.insert(ids, row.id)
				check(`b51: {row.id} is decor and no egg row`, Decor.byId[row.id] ~= nil and Tuning.SHOP[row.id] == nil and Eggs.types[row.id] == nil)
			end
			table.sort(ids)
			local want = {}
			for _, row in Tuning.DECOR_SHOP do
				table.insert(want, row.id)
			end
			table.sort(want)
			check("b51: garden = exactly the DECOR_SHOP decor ids (M14 P4: 25)", #ids == 25 and table.concat(ids, ",") == table.concat(want, ","))
		end
		-- bought decor places, moves and stores through the existing handlers; no income, no Likes
		do
			local p, now = fresh(1000)
			local rate0, likes0 = Economy.rateOf(p, Shared), Joy.compute(p.plot.items).total
			for _, row in OLD4 do
				Rules.apply(p, "BuyDecor", { id = row.id, price = row.price }, ctx(now))
			end
			local placed, cells = 0, { { 0, 0 }, { 1, 0 }, { 2, 0 }, { 3, 0 } }
			for i, row in OLD4 do
				local r = Rules.apply(p, "Place", { kind = "decor", id = row.id, x = cells[i][1], z = cells[i][2], r = 0 }, ctx(now + i))
				placed += if r.ok then 1 else 0
			end
			check("b51: the four bought decor place (existing Place)", placed == 4 and #p.plot.decor == 5, placed)
			check("b51: placed decor adds no income and no Likes", Economy.rateOf(p, Shared) == rate0 and Joy.compute(p.plot.items).total == likes0)
			local mv = Rules.apply(p, "Move", { fromX = 0, fromZ = 0, x = 0, z = 1 }, ctx(now + 10))
			check("b51: a bought flowerbed moves (existing Move)", mv.ok, mv.err)
			local owned = p.decorOwned.hedge
			local st = Rules.apply(p, "Store", { x = 1, z = 0 }, ctx(now + 11))
			check("b51: a bought hedge stores (existing Store), stays owned", st.ok and #p.plot.decor == 4 and p.decorOwned.hedge == owned, st.err)
			check("b51: income and Likes still unchanged", Economy.rateOf(p, Shared) == rate0 and Joy.compute(p.plot.items).total == likes0)
		end
	end

	table.insert(lines, 1, `RulesSpec: {passed} passed, {failed} failed`)
	return { passed = passed, failed = failed, lines = lines }
end
