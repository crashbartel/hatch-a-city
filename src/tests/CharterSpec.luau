--!nonstrict
-- M13P3 B70: the Charter (contract M13_PART3 4B, owner's list item 4). Usage: require(CharterSpec)(Shared)
-- -> { passed, failed, lines }; HAC_RunSpec({ "CharterSpec" }) or studio/RunTests.luau (any *Spec in HAC_Tests).
--   1. the approved numbers: REBIRTH_FEES (three values), Walls.TIERS, unlock rows per Charter.
--   2. the fixtures charter_0 .. charter_3 / charter_old4 load through Rules.onLoad unchanged (rebirths, wall tier,
--      every item); publicState.charter == Rules.charterPlan.
--   3. for Charter 1, 2, 3: the preview (charterPlan / publicState.charter) equals the result (coins, rebirths, rows
--      unlocked, wall tier); every other profile field deep-equal; repeat egg prices unchanged; a replayed nonce
--      charges once; stale numbers charge nothing.
--   4. not_enough_coins {need, have}; rebirths >= 3 (old saves at 4 too) has no next Charter; Rules.wallTier.
-- Seam for the nonce: Game's request handler runs Rules.nonceReplay -> Rules.nonceStale -> Rules.apply ->
-- Rules.nonceRemember (RulesSpec section 41); `serve` below is that sequence. The plot attribute itself (Game) is
-- checked in Play (docs/m13/B70_charter_rules.md).

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Tuning, Walls = Shared.Tuning, Shared.Walls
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
	local okR, Rules = pcall(function()
		return require(SSS:WaitForChild("HAC", 2):WaitForChild("Rules", 2) :: any)
	end)
	local okF, Fixtures = pcall(function()
		return require(SSS:WaitForChild("HAC", 2):WaitForChild("Fixtures", 2) :: any)
	end)
	if not (okR and type(Rules) == "table" and okF and type(Fixtures) == "table" and type(Walls) == "table") then
		check("Rules, Fixtures and Shared.Walls load", false, if okR then Fixtures else Rules)
		return { passed = passed, failed = failed, lines = lines }
	end
	Rules.init(Shared)
	local NOW = 100000
	local uidN = 0
	local function ctx(now: number): any
		return { now = now, rand = function()
			return 0.5
		end, newUid = function()
			uidN += 1
			return "cs" .. uidN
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
	local fees = Tuning.REBIRTH_FEES

	-- 1. approved numbers ------------------------------------------------------------------------------------------
	check("REBIRTH_FEES = { 2500, 410000, 700000000 } (no fourth)", type(fees) == "table" and #fees == 3 and fees[1] == 2500
		and fees[2] == 410000 and fees[3] == 700000000 and fees[4] == nil)
	check("Walls.TIERS = Cottage Stone / Town Brick / Royal Marble (cottage_stone, town_brick, royal_marble)", #Walls.TIERS == 3
		and Walls.TIERS[1].name == "Cottage Stone" and Walls.TIERS[1].set == "cottage_stone"
		and Walls.TIERS[2].name == "Town Brick" and Walls.TIERS[2].set == "town_brick"
		and Walls.TIERS[3].name == "Royal Marble" and Walls.TIERS[3].set == "royal_marble")
	local voidAt = Tuning.SHOP.Void and Tuning.SHOP.Void.rebirths
	local WANT_ROWS = { { "Cyberpunk", "Victorian" }, { "ArtDeco", "Medieval" }, { "Japanese", "Industrial" } }
	for n = 1, 3 do
		local want = table.clone(WANT_ROWS[n])
		if voidAt == n then
			table.insert(want, "Void")
		end
		local plan = Rules.charterPlan({ rebirths = n - 1, coins = 0 })
		check(`Charter {n} unlocks {table.concat(want, ", ")} and wall tier {n} ({Walls.TIERS[n].name}); fee {fees[n]}`,
			plan.next == n and plan.fee == fees[n] and deepEqual(plan.unlocks.rows, want) and plan.unlocks.wallTier == n
			and plan.unlocks.wallName == Walls.TIERS[n].name and plan.canAfford == false and plan.coinsAfter == nil,
			table.concat(plan.unlocks.rows, ","))
	end

	-- 2. fixtures ----------------------------------------------------------------------------------------------------
	local loaded = {}
	for _, name in { "charter_0", "charter_1", "charter_2", "charter_3", "charter_old4" } do
		local build = Fixtures.saves[name]
		local e = Fixtures.EXPECT[name]
		if not (build and e) then
			check(`fixture {name} exists with EXPECT`, false)
			continue
		end
		local saved = build(NOW - 200, 0)
		local p = deepCopy(saved)
		Rules.onLoad(p, NOW, ctx(NOW))
		loaded[name] = p
		local st = Rules.publicState(p, NOW)
		local eggs = #p.shelf
		for _, s in p.cradles.slots do
			eggs += if s then 1 else 0
		end
		check(`fixture {name}: loads with rebirths {e.rebirths}, wall tier {e.wallTier}, land {e.land}, {e.eggs} eggs, every item / decor / road`,
			p.rebirths == e.rebirths and Rules.wallTier(p) == e.wallTier and p.land.level == e.land and eggs == e.eggs
			and #p.plot.items == #saved.plot.items and #p.plot.decor == #saved.plot.decor and p.plot.roads == saved.plot.roads
			and st.rebirths == e.rebirths, `{p.rebirths} {Rules.wallTier(p)} {p.land.level} {eggs} {#p.plot.items}`)
		check(`fixture {name}: publicState.charter == Rules.charterPlan`, deepEqual(st.charter, Rules.charterPlan(p)))
		local plan = st.charter
		if e.rebirths < 3 then
			check(`fixture {name}: Charter {e.rebirths + 1} can be signed now (coins a little above the fee)`, plan.next == e.rebirths + 1
				and plan.canAfford == true and plan.coins - plan.fee < plan.fee, `{plan.coins} / {plan.fee}`)
		else
			check(`fixture {name}: no next Charter (next / fee / coinsAfter / wall nil, no rows, canAfford false)`, plan.next == nil
				and plan.fee == nil and plan.coinsAfter == nil and plan.canAfford == false and #plan.unlocks.rows == 0
				and plan.unlocks.wallTier == nil and plan.unlocks.wallName == nil and plan.coins == p.coins)
		end
	end

	-- 3. preview == result, nothing else changes, prices, nonce replay, stale ------------------------------------------
	local mem = Rules.newNonceMemory(64)
	local function serve(p: any, payload: any, now: number): any
		local r = Rules.nonceReplay(mem, "player", "Charter", payload)
		if r == nil then
			r = Rules.nonceStale(mem, "player", "Charter", payload)
		end
		if r ~= nil then
			return r
		end
		local res = Rules.apply(p, "Charter", payload, ctx(now))
		Rules.nonceRemember(mem, "player", "Charter", payload, res)
		return res
	end
	local function offers(p: any): { [string]: any }
		local out = {}
		for _, o in Rules.publicState(p, NOW).shop.offers or {} do
			out[o.key or o.family] = o
		end
		return out
	end
	local FIELDS = { "plot", "land", "storage", "owned", "shelf", "cradles", "stamps", "hatchLog", "city", "decorOwned", "wishes",
		"goals", "settings", "tutorial", "shop", "lifetimeCoins", "incomeAt", "incomeRemainder", "firstRandomDone" }
	local chain = loaded.charter_0 and deepCopy(loaded.charter_0)
	for n = 1, 3 do
		local p = loaded["charter_" .. (n - 1)] and deepCopy(loaded["charter_" .. (n - 1)])
		if not p then
			continue
		end
		local tag = `Charter {n}`
		local plan = Rules.charterPlan(p)
		local before = deepCopy(p)
		local offBefore = offers(p)
		-- stale numbers first: nothing charged, nothing changed
		local staleOk = true
		for i, bad in { n - 1, n + 1, 0, 99, tostring(n), n + 0.5, -1 } do
			local r = serve(p, { charter = bad, nonce = `stale{n}_{i}` }, NOW)
			staleOk = staleOk and not r.ok and r.err == "charter_stale" and deepEqual(p, before)
		end
		local r0 = serve(p, { nonce = `stale{n}_nil` }, NOW)
		check(`{tag}: stale numbers (n - 1, n + 1, 0, 99, "n", n + 0.5, -1, missing) refused charter_stale, nothing charged`,
			staleOk and not r0.ok and r0.err == "charter_stale" and deepEqual(p, before))
		-- sign it
		local res = serve(p, { charter = plan.next, nonce = `sign{n}` }, NOW)
		check(`{tag}: signed; reply {"{"}charter, fee, coins{"}"} = the plan's next / fee / coinsAfter`, res.ok and res.result.charter == plan.next
			and res.result.fee == plan.fee and res.result.coins == plan.coinsAfter, res.err)
		check(`{tag}: preview == result: coins {plan.coins} -> {plan.coinsAfter} (exactly the fee), rebirths {n}`,
			p.coins == plan.coinsAfter and p.coins == before.coins - fees[n] and p.rebirths == plan.next and p.rebirths == n, `{p.coins} {p.rebirths}`)
		check(`{tag}: wall tier = the plan's {plan.unlocks.wallTier} ({plan.unlocks.wallName})`, Rules.wallTier(p) == plan.unlocks.wallTier
			and Walls.TIERS[Rules.wallTier(p)].name == plan.unlocks.wallName)
		local offAfter = offers(p)
		local unlockOk, priceOk = true, true
		for _, row in plan.unlocks.rows do
			local b, a = offBefore[row], offAfter[row]
			if row == "Void" and b and b.state == "soon" then
				continue -- not for sale yet in this tree (B72): nothing to unlock
			end
			unlockOk = unlockOk and b ~= nil and a ~= nil and b.state == "locked" and a.state ~= "locked"
		end
		for key, b in offBefore do
			local a = offAfter[key]
			priceOk = priceOk and a ~= nil and a.price == b.price
		end
		check(`{tag}: the plan's rows were locked before and are not after ({table.concat(plan.unlocks.rows, ", ")})`, unlockOk)
		check(`{tag}: every shop row's repeat price is unchanged (no price reset)`, priceOk)
		local same = deepCopy(p)
		same.coins, same.rebirths = before.coins, before.rebirths
		-- M14 P3 S1: the Rebirth also pays its gems once (gems, gemsEarned, the marker: GemsSpec checks the amounts)
		same.gems, same.gemsEarned = before.gems, before.gemsEarned
		same.migrations.gemsRebirths = before.migrations.gemsRebirths
		check(`{tag}: nothing else in the profile changed (deep-equal apart from coins, rebirths and the Rebirth's gems)`, deepEqual(same, before))
		for _, f in FIELDS do
			check(`{tag}: {f} untouched`, deepEqual(p[f], before[f]))
		end
		-- replay the same nonce: the first reply, nothing charged again
		local after = deepCopy(p)
		local replayOk = true
		for i = 1, 5 do
			local r = serve(p, { charter = plan.next, nonce = `sign{n}` }, NOW + i)
			replayOk = replayOk and r.ok and r["repeat"] == true and r.result.fee == plan.fee and r.result.coins == plan.coinsAfter
		end
		check(`{tag}: a replayed nonce (x5) returns the first reply and charges once`, replayOk and deepEqual(p, after))
		-- the old number with a new nonce: stale (or none left after Charter 3)
		local again = serve(p, { charter = plan.next, nonce = `again{n}` }, NOW + 9)
		check(`{tag}: the same number again with a new nonce is refused ({if n < 3 then "charter_stale" else "charter_max"}), nothing charged`,
			not again.ok and again.err == (if n < 3 then "charter_stale" else "charter_max") and deepEqual(p, after), again.err)
		-- publicState after = the next plan
		check(`{tag}: publicState.charter after = the next plan`, deepEqual(Rules.publicState(p, NOW).charter, Rules.charterPlan(p)))
		-- chain: the same city signs 1, 2, 3 in a row
		if chain then
			chain.coins = fees[n] + 1000 * n
			local c = Rules.apply(chain, "Charter", { charter = n }, ctx(NOW))
			check(`chain: charter_0's city signs Charter {n}, keeps {1000 * n} coins`, c.ok and chain.rebirths == n and chain.coins == 1000 * n, c.err)
		end
	end

	-- 4. refusals, no next Charter, wall tiers ------------------------------------------------------------------------
	local base = loaded.charter_0 and deepCopy(loaded.charter_0)
	if base then
		base.coins = fees[1] - 1
		local before = deepCopy(base)
		local r = Rules.apply(base, "Charter", { charter = 1, nonce = "short" }, ctx(NOW))
		check("not_enough_coins carries {need = 1, have = fee - 1, fee, charter}, nothing charged", not r.ok and r.err == "not_enough_coins"
			and r.result.need == 1 and r.result.have == fees[1] - 1 and r.result.fee == fees[1] and r.result.charter == 1
			and deepEqual(base, before), r.err)
		local plan = Rules.charterPlan(base)
		check("short wallet: plan canAfford false, coinsAfter nil, next 1", plan.canAfford == false and plan.coinsAfter == nil and plan.next == 1)
		base.coins = fees[1]
		r = Rules.apply(base, "Charter", { charter = 1 }, ctx(NOW))
		check("exactly the fee: coins 0 after", r.ok and base.coins == 0 and base.rebirths == 1, r.err)
		check("a stale number is refused before the wallet (charter_stale with no coins)", Rules.apply(base, "Charter", { charter = 3 }, ctx(NOW)).err == "charter_stale")
	end
	for _, rb in { 3, 4, 7 } do
		local q = loaded.charter_3 and deepCopy(loaded.charter_3)
		if q then
			q.rebirths, q.coins = rb, 1e12
			local before = deepCopy(q)
			local ok = true
			for _, n in { rb, rb + 1, 4, 1, nil } do
				local r = Rules.apply(q, "Charter", { charter = n }, ctx(NOW))
				ok = ok and not r.ok and r.err == "charter_max"
			end
			check(`rebirths {rb}: no next Charter; every request charter_max, nothing charged; wall tier 3`, ok and deepEqual(q, before)
				and Rules.charterPlan(q).next == nil and Rules.wallTier(q) == 3)
		end
	end
	local wt = {}
	for _, v in { 0, 1, 2, 3, 4, 99 } do
		table.insert(wt, tostring(Rules.wallTier({ rebirths = v })))
	end
	check("Rules.wallTier: rebirths 0,1,2,3,4,99 -> nil,1,2,3,3,3", table.concat(wt, ",") == "nil,1,2,3,3,3", table.concat(wt, ","))
	check("Rules.wallTier: missing / garbage rebirths -> nil", Rules.wallTier({}) == nil and Rules.wallTier({ rebirths = -1 }) == nil
		and Rules.wallTier({ rebirths = "2" }) == nil and Rules.wallTier({ rebirths = 0 / 0 }) == nil)
	check("Charter is an action and a nonce action; charter_stale / charter_max are reply codes", table.find(Rules.ACTIONS, "Charter") ~= nil
		and Rules.NONCE_ACTIONS.Charter == true and table.find(Rules.REPLY_CODES, "charter_stale") ~= nil
		and table.find(Rules.REPLY_CODES, "charter_max") ~= nil)
	check("Rules.rebirth is gone (the debug command sends the Charter action)", Rules.rebirth == nil)

	-- M13P3 B71: the panel's words (Client.CharterText, pure) are built only from the plan; fmt = a plain integer stand-in
	-- for UI.shortNumber (up = round up). State.luau cannot load here (Remotes): its Charter settle branch is proven in
	-- Play with netSim (docs/m13/B71_charter_panel.md).
	do
		local mod = game:GetService("ReplicatedStorage").HAC:FindFirstChild("Client")
		mod = mod and mod:FindFirstChild("CharterText")
		if not mod then
			table.insert(lines, "NOTE Client.CharterText not in the place: B71 checks skipped")
			return { passed = passed, failed = failed, lines = lines }
		end
		local CT: any = require(mod :: any)
		local Eggs = Shared.Eggs
		local function fmt(n: number, up: boolean?): string
			return tostring(if up then math.ceil(n) else math.floor(n))
		end
		-- M14 M1: the player word is "Rebirth"; no view string says "Charter" (was: no "rebirth")
		local function noRebirth(v: any): boolean
			for _, s in v do
				if type(s) == "string" and string.find(string.lower(s), "charter") then
					return false
				end
			end
			return true
		end
		for n = 1, #fees do
			local p = loaded["charter_" .. (n - 1)] and deepCopy(loaded["charter_" .. (n - 1)])
			if p then
				p.coins = fees[n] + 144
				local plan = Rules.charterPlan(p)
				local v = CT.view(plan, fmt)
				local opensOk = true
				for _, k in plan.unlocks.rows do
					local want = if Tuning.SHOP[k].egg then Eggs.nameOf(Tuning.SHOP[k].egg) else Tuning.SHOP[k].name
					opensOk = opensOk and string.find(v.opens, want, 1, true) ~= nil
				end
				check(`B71 Charter {n} view = the plan: title, fee, have, left after 144, canSign, keep, opens rows + wall`,
					v.done == false and v.title == "Rebirth" and v.n == n and v.fee == fees[n] .. " coins" and v.have == (fees[n] + 144) .. " coins"
					and v.afterLabel == "Left after" and v.after == "144 coins" and v.canSign == true and v.keep == CT.KEEP and opensOk
					and #plan.unlocks.rows >= 2 and string.find(v.opens, "the " .. Walls.TIERS[n].name .. " city wall", 1, true) ~= nil
					and noRebirth(v), v.opens)
				check(`B71 Charter {n} strip`, CT.strip(plan, fmt) == "Rebirth " .. n .. ": " .. fees[n] .. " coins", CT.strip(plan, fmt))
				p.coins = fees[n] - 1
				local short = CT.view(Rules.charterPlan(p), fmt)
				check(`B71 Charter {n} one coin short: no sign, "Still needed" 1 coin`, short.canSign == false and short.afterLabel == "Still needed"
					and short.after == "1 coin" and short.fee == v.fee, short.after)
				p.coins = 0 / 0
				check(`B71 Charter {n} garbage wallet: no sign`, CT.view(Rules.charterPlan(p), fmt).canSign == false)
			end
		end
		local done = loaded.charter_3 and CT.view(Rules.charterPlan(loaded.charter_3), fmt)
		check("B71 no Charter left: done view, 'Every Rebirth is done!', no strip", done and done.done == true and done.line == "Every Rebirth is done!"
			and CT.strip(Rules.charterPlan(loaded.charter_3), fmt) == nil)
		check("B71 garbage plans read as done", CT.view(nil, fmt).done == true and CT.view({ next = 1 }, fmt).done == true and CT.strip("x", fmt) == nil)
		check("B71 success words from the reply", CT.signed({ charter = 1, fee = 2500, coins = 144 }, 1, fmt) == "Rebirth 1 done! 144 coins left.")
		check("B71 success words, one coin left", CT.signed({ charter = 2, fee = 1, coins = 1 }, 2, fmt) == "Rebirth 2 done! 1 coin left.")
		check("B71 settled lost reply (no numbers): the shown Charter", CT.signed({ settled = true }, 3, fmt) == "Rebirth 3 done!")
		check("B71 ready toast", CT.ready(2) == "Rebirth 2 is ready! Tap Rebirth to see it.")
		check("B71 the Void row names its seller", CT.rowName("Void") == "the Void egg at Premium Eggs", CT.rowName("Void"))
		check("B71 a ladder row uses the shop's egg name", CT.rowName("Cyberpunk") == Eggs.nameOf("cyberpunk"))
		-- M14 M1: the Rebirth menu's ladder, level line, progress and HUD button come from the plan + the shared tables
		do
			local lad = CT.ladder(1, 2, fmt)
			local ok = #lad == #fees
			for n, step in lad do
				local plan = Rules.charterPlan({ rebirths = n - 1, coins = 0 })
				ok = ok and step.n == n and step.fee == fees[n] and step.feeText == fees[n] .. " coins" and step.title == "Rebirth " .. n
					and step.wallName == plan.unlocks.wallName and step.wallSet == Walls.TIERS[n].set
					and table.concat(step.rows, ",") == table.concat(plan.unlocks.rows, ",")
			end
			check("M1 ladder = Rules.charterPlan for every step (fee, rows, wall name / set)", ok)
			check("M1 ladder status at level 1, next 2: done / next / later", lad[1].status == "done" and lad[2].status == "next" and lad[3].status == "later")
			local all = CT.ladder(3, nil, fmt)
			check("M1 ladder at level 3: all done", all[1].status == "done" and all[2].status == "done" and all[3].status == "done")
			check("M1 level line", CT.levelLine(0) == "Rebirth level 0 of 3" and CT.levelLine(2) == "Rebirth level 2 of 3" and CT.levelLine(9) == "Rebirth level 3 of 3"
				and CT.levelLine("x") == "Rebirth level 0 of 3")
			local p0 = loaded.charter_0 and deepCopy(loaded.charter_0)
			if p0 then
				p0.coins = 1000
				local v = CT.view(Rules.charterPlan(p0), fmt, 0)
				check("M1 view at level 0, 1000 / 2500: level line, progress 0.4, still needed 1500", v.level == "Rebirth level 0 of 3" and math.abs(v.frac - 0.4) < 1e-9
					and v.progress == "Still needed: 1500 coins" and v.canSign == false and v.wallSet == "cottage_stone" and #v.rows == #Rules.charterPlan(p0).unlocks.rows, v.progress)
				local vis, ready = CT.button(Rules.charterPlan(p0), 0)
				check("M1 HUD button at level 0, short: shown, no badge", vis == true and ready == false)
				p0.coins = 2600
				local v2 = CT.view(Rules.charterPlan(p0), fmt, 0)
				check("M1 view affordable: Ready, bar full", v2.frac == 1 and v2.progress == "Ready! 100 coins left after" and v2.canSign == true, v2.progress)
				vis, ready = CT.button(Rules.charterPlan(p0), 0)
				check("M1 HUD button affordable: shown with the Ready badge", vis == true and ready == true)
			end
			local vis3, ready3 = CT.button(loaded.charter_3 and Rules.charterPlan(loaded.charter_3), 3)
			check("M1 HUD button after the last Rebirth: shown (opens the finished menu), no badge", vis3 == true and ready3 == false)
			local visC, readyC = CT.button({ coins = 5, canAfford = false, unlocks = { rows = {} } }, 1)
			check("M1 HUD button when none is offered and some are left (gate closed): hidden", visC == false and readyC == false)
			local d = CT.view(nil, fmt, 3)
			check("M1 finished view: level 3 of 3", d.done == true and d.level == "Rebirth level 3 of 3")
		end
	end
	-- lead (Q30 F1): the gate Game.start closes outside the local place
	if loaded.charter_0 then
		local p = deepCopy(loaded.charter_0)
		p.coins = 1e12
		Rules.CHARTER_OPEN = false
		local plan = Rules.charterPlan(p)
		local ok, r = pcall(Rules.apply, p, "Charter", { charter = 1 }, ctx(NOW))
		Rules.CHARTER_OPEN = true
		check("gate closed: no next Charter, nothing affordable", plan.next == nil and plan.fee == nil and plan.canAfford == false and #plan.unlocks.rows == 0)
		check("gate closed: the action refuses charter_max and charges nothing", ok and type(r) == "table" and r.ok == false and r.err == "charter_max" and p.coins == 1e12 and (p.rebirths or 0) == 0, tostring(ok and r.err or r))
		check("gate open again: Charter 1 is offered", Rules.charterPlan(p).next == 1)
	end
	return { passed = passed, failed = failed, lines = lines }
end
