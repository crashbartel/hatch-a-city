-- QA regression for the egg pass (W5), R1-R3 updated for the economy pass (new tutorial, no tutorial Market egg) and the
-- Suburban pass (eight shop rows: the tutorial buys the CHEAPEST row, found by the offer flagged `cheapest`, today the
-- Classic Suburban egg at 30; every request reply is checked and a refusal prints its reason).
-- Studio Play, SERVER context, one player. Returns a text log.
--   return require(game.ServerStorage.HAC_Recipes.QA_Regression)()
-- Covers (docs/QA_EGG_PASS.md rows R1-R6): fresh profile through the economy tutorial, then City Charm 4
-- (Tree-Cottage-Bakery) and 2 (Cottage-Tree-Bakery); duplicate Hatch / ClaimWish / BlueprintPick; reconnect with an egg
-- ready; Maple Lane with commons; existing-save load of fixtures saved before the pass (Studio-only fixture, real load
-- path). RESETS the player's in-memory profile first (resetProfile; falls back to wipe, which since the Suburban pass also
-- clears netSim, lastReact and the rate gate). Labels: see studio/QA_Lib.luau.
-- Every request: its reply is checked ("<step> -> ok"); a refusal prints `err`, and a rate-gate refusal (too_fast / busy)
-- prints a loud "!!! GATE" line (QA_Lib) plus "GATE_REFUSALS=n" on the summary line: a run with one is NOT a valid run
-- (a second request source was active; docs/QA_PLACEMENT.md section 1, H1). Run one recipe at a time.
local Lib = require(script.Parent.QA_Lib)

return function(): string
	local L = Lib.new("QA_Regression")
	local Shared = game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared")
	local Shop = require(Shared:WaitForChild("Shop"))
	local Tuning = require(Shared:WaitForChild("Tuning"))
	local Eggs = require(Shared:WaitForChild("Eggs"))
	local Buildings = require(Shared:WaitForChild("Buildings"))

	-- the reason of a refused reply, loud for the rate gate
	local function why(r: any): string
		if type(r) ~= "table" then
			return "no reply (" .. tostring(r) .. ")"
		end
		if r.err and Lib.GATE_ERRORS[r.err] then
			return `{r.err} (RATE GATE / LOCK: request NOT applied; a second request source is running. This run is invalid.)`
		end
		return tostring(r.err)
	end
	-- check that a request was accepted; returns the reply
	local function must(label: string, r: any): any
		L:check(label .. " -> ok", type(r) == "table" and r.ok == true, why(r))
		return r
	end
	local function items(): string
		local out = {}
		for _, it in (L:profile().plot or {}).items or {} do
			table.insert(out, `{it.id}@{it.x},{it.z}r{it.r}`)
		end
		return table.concat(out, " ")
	end
	local function likes(r: any): string
		return `likes={r and r.state and r.state.joy and r.state.joy.total} err={why(r)} items: {items()}`
	end
	local function cheapestOffer(state: any): any
		for _, o in (state and state.shop and state.shop.offers) or {} do
			if o.cheapest then
				return o
			end
		end
		return nil
	end

	-- R1 fresh profile through the economy tutorial, then Tree-Cottage-Bakery ---------------------------------------
	-- Economy pass: the tutorial no longer pays a Market egg (the flowerbed wish and the starter_market claim are gone).
	-- Steps: hatch_cottage, place_cottage, hatch_tree, place_tree, earn_coins, buy_egg, warm_egg, done. The bakery for
	-- the City Charm checks comes from a Studio-only grant (labelled) instead of the old tutorial egg.
	L:section("R1 fresh profile through the economy tutorial (server Requests; SIMULATED waits), then Tree-Cottage-Bakery")
	local reset = L:dbg("resetProfile")
	if type(reset) ~= "table" or reset.ok == false then
		L:line("resetProfile unavailable -> Studio-only wipe (clears netSim, lastReact and the rate gate since the Suburban pass)")
		L:dbg("wipe")
	end
	local r = must("R1 Hatch cradle 1", L:req("Hatch", { cradle = 1 }))
	L:check("R1 hatch starter cottage", r.ok and r.result.buildingId == "cozy_cottage" and r.result.stampsAdded == 0, why(r))
	must("R1 place cottage 3,4", L:req("Place", { kind = "building", id = "cozy_cottage", x = 3, z = 4, r = 0 }))
	L:dbg("advanceClock", 30)
	r = must("R1 Hatch cradle 2", L:req("Hatch", { cradle = 2 }))
	L:check("R1 hatch starter sprout -> oak", r.ok and r.result.buildingId == "oak_tree", why(r))
	r = must("R1 place oak 2,4", L:req("Place", { kind = "building", id = "oak_tree", x = 2, z = 4, r = 0 }))
	L:check("R1 oak next to cottage: City Charm 2 (state.joy.total)", r.ok and r.state.joy.total == 2, likes(r))
	L:check("R1 tutorial at earn_coins, no egg held", r.state and r.state.tutorial.step == "earn_coins" and #L:profile().shelf == 0,
		r.state and r.state.tutorial.step)
	local offer = cheapestOffer(r.state)
	if not L:check("R1 publicState shop has an offer flagged cheapest", offer ~= nil, r.state and r.state.shop and Lib.json(r.state.shop.offers)) then
		return L:text()
	end
	L:line(`cheapest row: key {offer.key} egg {offer.egg} price {offer.price} (Shop.families(Tuning)[1] = {Shop.families(Tuning)[1]})`)
	L:check("R1 the cheapest offer is Shop.families(Tuning)[1] and in stock", offer.key == Shop.families(Tuning)[1] and offer.inStock == true,
		Lib.json({ key = offer.key, state = offer.state }))
	-- 24/min (two adjacent starters): SIMULATED seconds until the wallet holds the cheapest price, + 5 s margin
	local waitS = math.ceil(offer.price * 60 / 24) + 5
	L:dbg("advanceClock", waitS)
	local p0 = L:profile()
	local price = Shop.price(offer.key, (p0.shop and p0.shop.count and p0.shop.count[offer.key]) or 0, Tuning)
	L:check(`R1 earned coins (SIMULATED {waitS} s at 24/min) >= cheapest price {price}`, (p0.coins or 0) >= price, p0.coins)
	L:check("R1 tutorial at buy_egg", p0.tutorial.step == "buy_egg", p0.tutorial.step)
	r = must(`R1 BuyEgg {offer.key} at {price}`, L:req("BuyEgg", { key = offer.key, family = offer.key, price = price, nonce = "qa-reg-1" }))
	L:check(`R1 BuyEgg bought the {offer.egg} egg with earned coins`, r.ok and r.result.eggType == offer.egg, why(r))
	local boughtEgg = r.ok and r.result.eggUid
	r = must("R1 LoadCradle the bought egg", L:req("LoadCradle", { cradle = 1, eggUid = boughtEgg }))
	L:check("R1 warm the bought egg -> tutorial done", r.ok and r.state.tutorial.done == true, why(r))
	-- first egg of its key: Eggs.hatchSeconds(egg, false) (suburban 20 s; classic 60 s)
	local firstS = Eggs.hatchSeconds(offer.egg, false)
	L:dbg("advanceClock", firstS + 1)
	r = must("R1 Hatch the bought egg", L:req("Hatch", { cradle = 1 }))
	L:check(`R1 hatch the bought {offer.egg} egg (first egg {firstS} s): a building of its own theme, not a repeat`,
		r.ok and r.result["repeat"] == false and Buildings.themeOf(r.result.buildingId) == Eggs.themeOf(offer.egg), why(r))
	local hatchedId = r.ok and r.result.buildingId
	L:dbg("grant", { storage = { corner_bakery = 1 } }) -- Studio-only grant: the tutorial no longer pays a Market egg
	r = must("R1 place bakery 4,4", L:req("Place", { kind = "building", id = "corner_bakery", x = 4, z = 4, r = 0 }))
	L:check("R1 Tree-Cottage-Bakery: City Charm 4, tutorial done", r.ok and r.state.joy.total == 4 and r.state.tutorial.done == true, likes(r))
	L:check("R1 publicState key is still joy.total (City Charm is display-only)", r.state and type(r.state.joy.total) == "number" and r.state.cityCharm == nil)
	-- Cottage-Tree-Bakery: cottage 3,4 -> 1,4; oak 2,4 -> 3,4; cottage 1,4 -> 2,4 (every Move checked: a dropped Move
	-- cascades into a wrong Likes value, the intermittent "2 instead of 4")
	must("R1 move cottage 3,4 -> 1,4", L:req("Move", { fromX = 3, fromZ = 4, x = 1, z = 4 }))
	must("R1 move oak 2,4 -> 3,4", L:req("Move", { fromX = 2, fromZ = 4, x = 3, z = 4 }))
	r = must("R1 move cottage 1,4 -> 2,4", L:req("Move", { fromX = 1, fromZ = 4, x = 2, z = 4 }))
	L:check("R1 Cottage-Tree-Bakery: City Charm 2", r.ok and r.state.joy.total == 2, likes(r))
	-- and back to Tree-Cottage-Bakery
	must("R1 move cottage 2,4 -> 1,4", L:req("Move", { fromX = 2, fromZ = 4, x = 1, z = 4 }))
	must("R1 move oak 3,4 -> 2,4", L:req("Move", { fromX = 3, fromZ = 4, x = 2, z = 4 }))
	r = must("R1 move cottage 1,4 -> 3,4", L:req("Move", { fromX = 1, fromZ = 4, x = 3, z = 4 }))
	L:check("R1 back to Tree-Cottage-Bakery: City Charm 4", r.ok and r.state.joy.total == 4, likes(r))

	-- R2 duplicates ----------------------------------------------------------------------------------------------
	L:section("R2 duplicate Hatch / ClaimWish / BlueprintPick")
	local before = L:profile()
	r = must("R2 duplicate Hatch", L:req("Hatch", { cradle = 1, eggUid = boughtEgg }))
	L:check("R2 duplicate Hatch returns the logged building as a repeat", r.ok and r.result["repeat"] == true and r.result.buildingId == hatchedId, why(r))
	local twice = {}
	for i = 1, 2 do
		task.spawn(function()
			twice[i] = L.hook:Invoke("request", L.player, "Hatch", { cradle = 1, eggUid = boughtEgg })
		end)
	end
	task.wait(0.5)
	L:line(`same-frame duplicate pair -> {Lib.json({ twice[1] and twice[1].ok, twice[2] and twice[2].ok })} err {why(twice[1])} / {why(twice[2])}`)
	L:check("R2 same-frame duplicate pair both repeats", twice[1] and twice[2] and twice[1].ok and twice[2].ok
		and twice[1].result["repeat"] == true and twice[2].result["repeat"] == true, `{why(twice[1])} / {why(twice[2])}`)
	local after = L:profile()
	L:check("R2 duplicates granted nothing", Lib.storageTotal(after) == Lib.storageTotal(before) and Lib.count(after.hatchLog) == Lib.count(before.hatchLog))
	local shelfBefore, lifeBefore = #L:profile().shelf, L:profile().lifetimeCoins
	r = L:req("ClaimWish", { family = "Home", uid = "qa-no-such-wish" })
	L:check("R2 claim of a wish that is not on the board refused (no_wish)", type(r) == "table" and not r.ok and r.err == "no_wish", why(r))
	L:check("R2 shelf unchanged and no coins paid by the refused claim", #L:profile().shelf == shelfBefore
		and L:profile().lifetimeCoins - lifeBefore < 20) -- income may tick; a wish would pay >= 15
	L:dbg("grant", { stamps = { Home = 24 } })
	r = must("R2 BlueprintPick clocktower_manor", L:req("BlueprintPick", { family = "Home", id = "clocktower_manor" }))
	L:check("R2 blueprint pick with 24 stamps", r.ok and r.state.stamps.Home == 0, why(r))
	r = L:req("BlueprintPick", { family = "Home", id = "clocktower_manor" })
	L:check("R2 second pick refused (not_enough_stamps)", type(r) == "table" and not r.ok and r.err == "not_enough_stamps", why(r))
	L:check("R2 one Manor only", (L:profile().storage.clocktower_manor or 0) == 1)

	-- R3 reconnect with an egg ready -----------------------------------------------------------------------------
	L:section("R3 reconnect with an egg ready (grant + SIMULATED 400 s away)")
	L:dbg("grant", { shelf = { "sprout" } })
	local sproutUid = nil
	for _, e in L:profile().shelf do
		if e.eggType == "sprout" then
			sproutUid = e.eggUid
		end
	end
	-- the hatch time this load must take: first random Green egg 60 s (R1 bought the Suburban egg now), else 300 s
	local frd = L:profile().firstRandomDone
	local greenDone = type(frd) == "table" and frd[Eggs.firstKey("sprout") or "Green"] == true
	local wantS = Eggs.hatchSeconds("sprout", greenDone)
	r = must("R3 LoadCradle sprout in cradle 2", L:req("LoadCradle", { cradle = 2, eggUid = sproutUid }))
	local slot2 = L:profile().cradles.slots[2]
	L:check(`R3 sprout loaded in cradle 2 ({if greenDone then "later" else "first"} random Green egg: {wantS} s)`,
		r.ok and slot2 and slot2.readyAt - slot2.startedAt == wantS, slot2 and (slot2.readyAt - slot2.startedAt))
	L:dbg("reconnect", 400)
	local prof = L:profile()
	local nowAfter = Lib.now()
	L:check("R3 after reconnect the egg is in cradle 2 and ready", prof.cradles.slots[2] and prof.cradles.slots[2].eggUid == sproutUid
		and prof.cradles.slots[2].readyAt <= nowAfter)
	local total0 = Lib.storageTotal(prof)
	r = must("R3 Hatch cradle 2", L:req("Hatch", { cradle = 2, eggUid = sproutUid }))
	L:check("R3 hatch after reconnect", r.ok and r.result["repeat"] == false and r.result.family == "Green", why(r))
	L:dbg("reconnect")
	r = must("R3 Hatch retry", L:req("Hatch", { cradle = 2, eggUid = sproutUid }))
	L:check("R3 retry after a second reconnect is a repeat", r.ok and r.result["repeat"] == true, why(r))
	L:check("R3 granted exactly once", Lib.storageTotal(L:profile()) == total0 + 1)

	-- R4 Maple Lane with commons -----------------------------------------------------------------------------------
	L:section("R4 Maple Lane with commons only (grant), 3rd cradle once")
	for _, it in L:profile().plot.items do
		must(`R4 Store {it.id} at {it.x},{it.z}`, L:req("Store", { x = it.x, z = it.z }, true))
	end
	local storage = L:profile().storage
	local need = { oak_tree = 4 - (storage.oak_tree or 0), cozy_cottage = 4 - (storage.cozy_cottage or 0), corner_bakery = 1 - (storage.corner_bakery or 0) }
	local grantSpec = {}
	for id, n in need do
		if n > 0 then
			grantSpec[id] = n
		end
	end
	L:dbg("grant", { storage = grantSpec })
	local pattern = {
		{ "oak_tree", "cozy_cottage", "oak_tree" },
		{ "cozy_cottage", "corner_bakery", "cozy_cottage" },
		{ "oak_tree", "cozy_cottage", "oak_tree" },
	}
	local mapleEvents = 0
	local function countMaple(reply: any)
		for _, e in (reply and reply.result and reply.result.events) or {} do
			if e.kind == "maple_lane" then
				mapleEvents += 1
			end
		end
	end
	for row = 1, 3 do
		for col = 1, 3 do
			r = must(`R4 place {pattern[row][col]} at {col + 1},{row + 1}`,
				L:req("Place", { kind = "building", id = pattern[row][col], x = col + 1, z = row + 1, r = 0 }, true))
			countMaple(r)
		end
	end
	L:line(`placed the commons 3x3 at x 2..4, z 2..4 -> Charm {r.state and r.state.joy.total}`)
	-- themes pass: Maple Lane no longer unlocks anything; the 3rd cradle comes from City Level (CityLevel unlock
	-- "cradle_3"). Neighbor Likes 23 is still computed; cradles = 3 exactly when the City Level reached that unlock.
	local unlockLv = 3
	for _, u in (r.state and r.state.city and r.state.city.unlocks) or {} do
		if u.id == "cradle_3" then
			unlockLv = u.level
		end
	end
	local lvNow = r.state and r.state.city and r.state.city.level or 0
	-- free-build economy: 3rd / 4th / 5th cradle at City Level 2 (unlockLv) / 4 / 7
	local wantCradles = if lvNow >= 7 then 5 elseif lvNow >= 4 then 4 elseif lvNow >= unlockLv then 3 else 2
	L:check(`R4 Neighbor Likes 23; City Level {lvNow} -> {wantCradles} cradles (3rd at City Level {unlockLv})`, r.state and r.state.joy.total == 23 and r.state.cradles.unlocked == wantCradles, likes(r))
	L:check("R4 Maple Lane card: need 20, all families", r.state and r.state.mapleLane.need == 20 and r.state.mapleLane.families.Shop == true)
	countMaple(must("R4 Store bakery 3,3", L:req("Store", { x = 3, z = 3 })))
	countMaple(must("R4 place bakery 3,3 again", L:req("Place", { kind = "building", id = "corner_bakery", x = 3, z = 3, r = 0 })))
	L:check("R4 no maple_lane event (the Maple Lane goal is retired; old saves keep its cradle)", mapleEvents == 0, mapleEvents)
	L:dbg("reconnect")
	L:check(`R4 after reconnect still {wantCradles} cradles`, L:profile().cradles.unlocked == wantCradles)
	local plot = L:plot()
	local c3 = plot and plot:FindFirstChild("Cradles") and plot.Cradles:FindFirstChild("Cradle3")
	L:check("R4 Cradle3.Unlocked attribute matches", c3 and c3:GetAttribute("Unlocked") == (wantCradles >= 3))

	-- R5 existing-save load ---------------------------------------------------------------------------------------
	L:section("R5 existing-save load (Studio-only fixture: pre-pass saves through the real join path)")
	for _, name in { "mid_tutorial", "post_tutorial", "maple_lane", "eggs_and_wishes", "early_v1" } do
		local res = L:dbg("loadFixture", name)
		local e = res and res.expect
		local s = res and res.state
		L:check(`R5 {name}: loads`, res and res.ok and e and s, res and res.err)
		if res and res.ok and e and s then
			L:check(`R5 {name}: City Charm {e.joy} (joy.total), {e.unlocked} cradles, goal {e.mapleLane}, step {e.step}`,
				s.joy.total == e.joy and s.cradles.unlocked == e.unlocked and s.goals.mapleLane == e.mapleLane and s.tutorial.step == e.step,
				`joy {s.joy.total} cradles {s.cradles.unlocked} goal {s.goals.mapleLane} step {s.tutorial.step}`)
			local p = L:profile()
			L:check(`R5 {name}: keys plot.items, stamps, goals.mapleLane present`, p.plot and p.plot.items and p.stamps and type(p.goals.mapleLane) == "boolean"
				and p.visits ~= nil and p.goals.brickPath ~= nil)
			L:line(`  away card: {Lib.json(s.away)}`)
		end
		if name == "eggs_and_wishes" and res and res.ok then
			local before2 = Lib.storageTotal(L:profile())
			r = must("R5 eggs_and_wishes Hatch fx_g7", L:req("Hatch", { cradle = 1, eggUid = "fx_g7" }))
			L:check("R5 eggs_and_wishes: the saved ready egg hatches", r.ok and r.result["repeat"] == false and r.result.family == "Home", why(r))
			r = must("R5 eggs_and_wishes Hatch fx_g6 (replay)", L:req("Hatch", { cradle = 1, eggUid = "fx_g6" }))
			L:check("R5 eggs_and_wishes: an old hatchLog entry replays (lily_pond, repeat)", r.ok and r.result["repeat"] == true and r.result.buildingId == "lily_pond", why(r))
			r = L:req("Hatch", { cradle = 2 })
			L:check("R5 eggs_and_wishes: the warming egg is not ready", type(r) == "table" and not r.ok and r.err == "not_ready", why(r))
			L:check("R5 eggs_and_wishes: exactly one building granted", Lib.storageTotal(L:profile()) == before2 + 1)
		end
	end
	L:line("")
	L:check("R0 no request was refused by the rate gate / lock during this run (else the run is invalid)", (L.gateRefusals or 0) == 0,
		`{L.gateRefusals or 0} gate refusals`)
	L:line("End state: the player holds the early_v1 fixture profile (tutorial at hatch_tree). Run resetProfile to start fresh.")
	return L:text()
end
