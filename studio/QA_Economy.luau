-- QA for the economy pass (E6). Plan, pass criteria and evidence names: docs/QA_ECONOMY.md. Contract: docs/ECONOMY_PASS.md.
-- Studio-only. Every recipe returns a text log; save it under evidence/2026-11-12/economy/.
--   local QA = require(game.ServerStorage.HAC_Recipes.QA_Economy)
--   QA.pure()          Edit or Play (any context): Shop / Economy maths only (price ladder, lineups, window edges, rates)
--   QA.fresh()         Play, SERVER: Studio-only resetProfile -> exactly two eggs -> whole tutorial by server Requests with
--                      a SIMULATED clock; egg ledger after every step; SIMULATED pacing to the 1st and 3rd purchase
--   QA.income()        Play, SERVER: placed vs stored, star bonus, rearranging pays nothing, offline cap, reconnect blip,
--                      lifetime vs wallet (post_tutorial fixture)
--   QA.shop(opts)      Play, SERVER: lineups (opts.windows = {with = n, without = m} from docs/SHOP_NOTES.md), every BuyEgg
--                      error, price ladder through purchases, allowance rollover, nonce replay, window-edge purchase
--   QA.saves()         Play, SERVER: every pre-pass fixture through the real join path + slot moves 1 / 4 / 6
--   QA.dupes()         Play, SERVER: same-frame bursts of BuyEgg / Hatch / ClaimWish, lost reply + retry, reconnect
--                      mid-purchase, allowance across a reconnect
--   QA.leaderboard()   Play, SERVER: ReplicatedStorage.HAC.Leaderboard vs profiles; spending keeps LifetimeCoins; Mayor gone
--   QA.fullPlot()      Play, SERVER: 64 placed buildings on the own plot (grant) for the performance capture (CLIENT_PERF)
--   QA.twoClient(opts) multiplayer test SERVER (ExecuteMultiplayerTestAsync): both players' state, what each client
--                      must show (EXPECT lines), optional purchase / kick
--   QA.all()           pure + fresh + income + shop + dupes + saves + leaderboard (one player; overwrites the profile)
--   QA.CLIENT_PROMPTS, QA.CLIENT_SHOP, QA.CLIENT_WALLET, QA.CLIENT_BOARDS, QA.CLIENT_VISIT, QA.CLIENT_PERF: source strings;
--                      print one from the server and paste it into a CLIENT execute_luau (edit the CONFIG lines at the top).
-- Fail-soft: a missing debug command, module, field or folder gives a SKIP / WARN line, never a crash. Names marked
-- GUESS below come from the contract before the other workers reported; the lead reconciles them (docs/QA_ECONOMY.md 7).
-- Labels (docs/QA_ECONOMY.md section 1): server Request, SIMULATED clock, Studio-only fixture, grant (Studio-only),
-- SIMULATED network, fake player, two real clients. Recipes that say so OVERWRITE the player's in-memory profile.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")

local Lib = require(script.Parent.QA_Lib)

local QA = {}

---------------------------------------------------------------------------------------------- names (GUESS = reconcile)
local DBG_RESET = "resetProfile" -- GUESS (E3/E5): Studio-only fresh profile; falls back to the existing "wipe"
local DBG_WINDOW = "shopWindow" -- GUESS (E2/E5): shopWindow(player, n) = SIMULATED clock to the start of window n
local PROMPT_RANGE, PROMPT_FADE = 16, 20 -- contract (Prompts.luau owns the real constants)
local CONTRACT_STEPS = { "hatch_cottage", "place_cottage", "hatch_tree", "place_tree", "earn_coins", "buy_egg", "warm_egg", "done" }
-- Shop rows (Suburban pass): Tuning.SHOP_LADDER (Suburban, Garden, Cottage, Market, Storybook, WildWest, Modern, Seaside).
-- CHEAP = the always-stocked anchor row (Shop.families(Tuning)[1], the lowest base: Suburban), which every economy-pass
-- check that used to buy "Green" now buys. SECOND = the next ladder row (a different key for the nonce-replay check).
-- The old keys Green / Home / Shop are gone from Tuning (an old client's "Green" resolves to Garden: QA_Eggs8 checks it).
local function ladderInfo(): ({ string }, string, string)
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local shared = hac and hac:FindFirstChild("Shared")
	local okT, T = pcall(function()
		return require((shared :: any).Tuning)
	end)
	local okS, S = pcall(function()
		return require((shared :: any).Shop)
	end)
	local fams: { string } = if okT and type(T.SHOP_LADDER) == "table" then table.clone(T.SHOP_LADDER) else { "Green", "Home", "Shop" }
	local cheap = if okS and okT then (S.families(T)[1] or fams[1]) else fams[1]
	local second = fams[1] == cheap and fams[2] or fams[1]
	return fams, cheap, second
end
local FAMILIES, CHEAP, SECOND = ladderInfo()

---------------------------------------------------------------------------------------------- shared modules (pure)
-- execute_luau has its own require cache: these are SEPARATE copies of the pure modules (same source), fine for maths.
local function sharedModules(): any
	local M = {}
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local folder = hac and hac:FindFirstChild("Shared")
	for _, name in { "Tuning", "Economy", "Shop", "Buildings", "Joy", "Config", "Eggs", "Wishes" } do
		local mod = folder and folder:FindFirstChild(name)
		if mod and mod:IsA("ModuleScript") then
			local ok, res = pcall(require, mod)
			if ok then
				M[name] = res
			end
		end
	end
	return M
end

---------------------------------------------------------------------------------------------- log helpers
local function newLog(title: string): any
	local L = Lib.new(title)
	L.warned, L.skipped = 0, 0
	L.M = sharedModules()
	local miss = {}
	for _, n in { "Tuning", "Economy", "Shop", "Buildings", "Joy", "Config" } do
		if not L.M[n] then
			table.insert(miss, n)
		end
	end
	if #miss > 0 then
		L:line("WARN shared modules missing: " .. table.concat(miss, ", ") .. " (checks that need them are SKIPPED)")
		L.warned += 1
	end
	return L
end

-- a hook-less log for QA.pure() (Edit or Play, any context)
local function pureLog(title: string): any
	local L = setmetatable({ title = title, lines = {}, passed = 0, failed = 0, warned = 0, skipped = 0 }, Lib)
	local mode = if RunService:IsRunning() then (if RunService:IsServer() then "Play server" else "Play client") else "Edit"
	L:line(`{title}  {os.date("!%Y-%m-%d %H:%M:%S")} UTC  place {game.PlaceId}  mode {mode}`)
	L.M = sharedModules()
	return L
end

local function warnL(L: any, name: string, detail: any?)
	L.warned = (L.warned or 0) + 1
	L:line("WARN " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
end

local function skip(L: any, name: string, why: string)
	L.skipped = (L.skipped or 0) + 1
	L:line("SKIP " .. name .. " :: " .. why)
end

local function finish(L: any): string
	L:line("")
	L:line(`warnings={L.warned or 0} skipped={L.skipped or 0} (WARN / SKIP lines are not failures; read them)`)
	return L:text()
end

-- HAC_Debug call that never throws. A command the server does not have answers {ok=false, err="unknown_debug_cmd"}.
local function dbg(L: any, cmd: string, a: any?, b: any?, quiet: boolean?): any
	local ok, res = pcall(function()
		return L:dbg(cmd, a, b, quiet)
	end)
	if not ok then
		L:line(`{cmd} raised: {res}`)
		return { ok = false, err = "error: " .. tostring(res) }
	end
	return res
end

local function missingCmd(res: any): boolean
	return type(res) == "table" and (res.err == "unknown_debug_cmd" or res.err == "studio_only")
end

-- server Request that never throws
local function req(L: any, action: string, payload: any, quiet: boolean?): any
	local ok, res = pcall(function()
		return L:req(action, payload, quiet)
	end)
	if not ok then
		L:line(`server Request {action} raised: {res}`)
		return { ok = false, err = "error: " .. tostring(res) }
	end
	return res or { ok = false, err = "nil reply" }
end

-- server Request as a given player (two-client / burst helpers); not paced, not logged
local function rawReq(L: any, player: Player, action: string, payload: any): any
	local ok, res = pcall(function()
		return L.hook:Invoke("request", player, action, payload)
	end)
	return if ok then (res or { ok = false, err = "nil reply" }) else { ok = false, err = "error: " .. tostring(res) }
end

local function profile(L: any): any
	local ok, p = pcall(function()
		return L:profile()
	end)
	return if ok and type(p) == "table" then p else nil
end

local function profileOf(L: any, player: Player): any
	local ok, p = pcall(function()
		return L.hook:Invoke("getProfile", player)
	end)
	return if ok and type(p) == "table" then p else nil
end

-- publicState without changing anything: SetSetting to the value it already has (server Request, no-op)
local function pubState(L: any): any
	local p = profile(L)
	local rm = p and p.settings and p.settings.reducedMotion == true
	local r = req(L, "SetSetting", { key = "reducedMotion", value = rm }, true)
	return r and r.state
end

---------------------------------------------------------------------------------------------- profile maths
local function eggsHeld(p: any): number
	if not p then
		return -1
	end
	local n = #(p.shelf or {})
	for i = 1, 3 do
		if p.cradles and type(p.cradles.slots[i]) == "table" then
			n += 1
		end
	end
	return n
end

local function eggUids(p: any): { [string]: string }
	local t = {}
	for _, e in (p and p.shelf) or {} do
		t[e.eggUid] = e.eggType
	end
	for i = 1, 3 do
		local s = p and p.cradles and p.cradles.slots[i]
		if type(s) == "table" then
			t[s.eggUid] = s.eggType
		end
	end
	return t
end

local function hatched(p: any): number
	return Lib.count(p and p.hatchLog)
end

local function coins(p: any): number
	return (p and tonumber(p.coins)) or 0
end

local function lifetime(p: any): number
	return (p and tonumber(p.lifetimeCoins)) or 0
end

local function shopCount(p: any, fam: string): number
	return (p and p.shop and p.shop.count and p.shop.count[fam]) or 0
end

local function shopBought(p: any, fam: string): number
	return (p and p.shop and p.shop.bought and p.shop.bought[fam]) or 0
end

local function sameSet(a: { [string]: any }, b: { [string]: any }): (boolean, string)
	for k in a do
		if b[k] == nil then
			return false, "missing " .. tostring(k)
		end
	end
	for k in b do
		if a[k] == nil then
			return false, "extra " .. tostring(k)
		end
	end
	return true, ""
end

local function deepEq(a: any, b: any): boolean
	if type(a) ~= type(b) then
		return false
	end
	if type(a) ~= "table" then
		return a == b
	end
	for k, v in a do
		if not deepEq(v, b[k]) then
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

-- independent of Economy.luau: sum over placed buildings of INCOME_PER_MIN[rarity] x (1 + bonus x stars)
local function expectedRate(M: any, items: { any }): (number, { [number]: number })
	local T, B, J = M.Tuning, M.Buildings, M.Joy
	local stars = J.compute(items).stars
	local per, total = {}, 0
	for i, it in items do
		local b = B.byId and B.byId[it.id] or (B.get and B.get(it.id))
		if b then
			local v = (T.INCOME_PER_MIN[b.rarity] or 0) * (1 + T.INCOME_STAR_BONUS * (stars[i] or 0))
			per[i] = v
			total += v
		end
	end
	return total, per
end

local function near(a: number?, b: number?, tol: number): boolean
	return type(a) == "number" and type(b) == "number" and math.abs(a - b) <= tol
end

local function stateOffer(st: any, fam: string): any
	for _, o in (st and st.shop and st.shop.offers) or {} do
		if o.family == fam then
			return o
		end
	end
	return nil
end

local function lineupText(M: any, idx: number): string
	local ok, lu = pcall(M.Shop.lineup, idx, M.Tuning)
	if not ok then
		return "lineup error: " .. tostring(lu)
	end
	local parts = {}
	for _, f in FAMILIES do
		local o = lu[f]
		table.insert(parts, if o then `{f}={o.egg} x{o.qty}` else `{f}=not_this_time`)
	end
	return table.concat(parts, "  ")
end

local function currentWindow(M: any): number
	return M.Shop.windowIndex(Lib.now(), M.Tuning)
end

---------------------------------------------------------------------------------------------- clock / coins helpers
-- SIMULATED clock to window idx: shopWindow (GUESS) first, else advanceClock forward. Never moves the clock back.
local function goWindow(L: any, idx: number): boolean
	local M = L.M
	if currentWindow(M) == idx then
		return true
	end
	local res = dbg(L, DBG_WINDOW, idx)
	if missingCmd(res) or (type(res) == "table" and res.ok == false) then
		local now = Lib.now()
		local target = idx * M.Tuning.SHOP_WINDOW_SECONDS + 1
		if target <= now then
			skip(L, `goWindow {idx}`, `{DBG_WINDOW} missing and window {idx} is in the past (the SIMULATED clock only moves forward)`)
			return false
		end
		dbg(L, "advanceClock", target - now)
	end
	local cur = currentWindow(M)
	return L:check(`now in shop window {idx} (SIMULATED clock)`, cur == idx, cur)
end

-- the sometimes-stocked row the S2 / P3 window checks use: Market (ladder row 4; chance 0.6) when Tuning has it
local SAMPLE = if table.find(FAMILIES, "Market") then "Market" else (FAMILIES[4] or FAMILIES[#FAMILIES])

-- next windows after the current one with / without the SAMPLE (Market) egg
local function findWindows(M: any, from: number): (number?, number?)
	local with, without
	for i = from, from + 400 do
		local lu = M.Shop.lineup(i, M.Tuning)
		if lu[SAMPLE] and not with then
			with = i
		end
		if not lu[SAMPLE] and not without then
			without = i
		end
		if with and without then
			break
		end
	end
	return with, without
end

-- coins for the next n purchases of the CHEAP row (its price climbs by `step` x base per purchase)
local function cheapBudget(L: any, n: number): number
	local c = shopCount(profile(L), CHEAP)
	local sum = 0
	for k = 0, n - 1 do
		sum += L.M.Shop.price(CHEAP, c + k, L.M.Tuning)
	end
	return sum + 50
end

-- make sure the wallet holds `target` coins: Studio-only setCoins (E5; wallet only, lifetime untouched), else grant
-- {coins = n} (devGrant), else the SIMULATED clock with the placed layout earning. NOT used by fresh() (no grants there).
local function earnTo(L: any, target: number): boolean
	local p = profile(L)
	if coins(p) >= target then
		return true
	end
	local res = dbg(L, "setCoins", target)
	L:line("  (setCoins = Studio-only fixture: wallet set, lifetimeCoins unchanged)")
	p = profile(L)
	if coins(p) >= target then
		return true
	end
	res = dbg(L, "grant", { coins = target - coins(p) })
	p = profile(L)
	if coins(p) >= target then
		return true
	end
	if not missingCmd(res) then
		L:line(`grant coins not supported ({Lib.json(res and res.err)}); earning with the SIMULATED clock instead`)
	end
	local rate = expectedRate(L.M, p.plot.items)
	if rate <= 0 then
		warnL(L, "earnTo: no placed building earns; cannot reach " .. target)
		return false
	end
	local secs = math.ceil((target - coins(p)) * 60 / rate) + 6
	dbg(L, "advanceClock", secs)
	p = profile(L)
	return L:check(`wallet reached {target} (SIMULATED clock {secs} s at {rate}/min)`, coins(p) >= target, coins(p))
end

-- free shelf room: load shelf eggs into free cradles, jump the SIMULATED clock to the latest readyAt and hatch them
local function freeShelf(L: any, keep: number)
	for _ = 1, 6 do
		local p = profile(L)
		if not p or #p.shelf <= keep then
			return
		end
		for i = 1, p.cradles.unlocked do
			p = profile(L)
			if #p.shelf > keep and not p.cradles.slots[i] then
				req(L, "LoadCradle", { cradle = i, eggUid = p.shelf[1].eggUid }, true)
			end
		end
		p = profile(L)
		local latest = 0
		for i = 1, 3 do
			local s = p.cradles.slots[i]
			if type(s) == "table" then
				latest = math.max(latest, s.readyAt)
			end
		end
		if latest > Lib.now() then
			dbg(L, "advanceClock", latest - Lib.now() + 1, nil, true)
		end
		for i = 1, 3 do
			if type(profile(L).cradles.slots[i]) == "table" then
				req(L, "Hatch", { cradle = i }, true)
			end
		end
	end
end

local function loadFixture(L: any, name: string): any
	local res = dbg(L, "loadFixture", name, nil, true)
	L:line(`loadFixture({name}) [Studio-only fixture] -> ok={res and res.ok} err={res and res.err}`)
	return res
end

-- BuyEgg with the price the server shows now (what the client would send)
local function buy(L: any, fam: string, nonce: string?, quiet: boolean?): (any, number?)
	local p = profile(L)
	local price = L.M.Shop and select(2, pcall(L.M.Shop.price, fam, shopCount(p, fam), L.M.Tuning))
	if type(price) ~= "number" then
		price = 0
	end
	return req(L, "BuyEgg", { family = fam, price = price, nonce = nonce }, quiet), price
end

-- money ledger between two profile snapshots: spent = (coins0 + earned) - coins1, earned = lifetime1 - lifetime0
local function spent(p0: any, p1: any): number
	return coins(p0) + (lifetime(p1) - lifetime(p0)) - coins(p1)
end

---------------------------------------------------------------------------------------------- QA.pure
function QA.pure(opts: any?): string
	opts = opts or {}
	local L = pureLog("QA_Economy.pure")
	local M = L.M
	if not (M.Tuning and M.Shop) then
		skip(L, "pure", "Tuning or Shop module missing")
		return finish(L)
	end
	local T, Shop = M.Tuning, M.Shop
	local W = T.SHOP_WINDOW_SECONDS

	L:section("P1 price ladder per Tuning.SHOP_LADDER row (Shop.price vs base x (1 + step x min(k, stepsMax)) rounded to the nearest 5; row step / stepsMax override the global PRICE_STEP / PRICE_STEPS_MAX)")
	for _, fam in FAMILIES do
		local def = T.SHOP[fam]
		if not def then
			L:check(`P1 {fam}: row in Tuning.SHOP`, false)
			continue
		end
		local STEP = if type(def.step) == "number" then def.step else T.PRICE_STEP
		local SMAX = if type(def.stepsMax) == "number" then def.stepsMax else T.PRICE_STEPS_MAX
		local row, okAll, prev = {}, true, -1
		for k = 0, SMAX + 2 do
			local raw = def.base * (1 + STEP * math.min(k, SMAX))
			local r = T.PRICE_ROUND_TO or 5
			local want = math.max(r, math.floor(raw / r + 0.5) * r)
			local ok, got = pcall(Shop.price, fam, k, T)
			if k <= 6 or k >= SMAX then
				table.insert(row, tostring(if ok then got else "ERR"))
			end
			if not ok or got ~= want or got < prev then
				okAll = false
			end
			prev = if ok then got else prev
		end
		L:check(`P1 {fam} ladder (k 0..6, {SMAX}..{SMAX + 2}): {table.concat(row, " ")}`, okAll)
		local top = Shop.price(fam, SMAX, T)
		L:check(`P1 {fam} top price {top} <= WALLET_CAP {T.WALLET_CAP}`, top <= (T.WALLET_CAP or 999999), top)
	end
	L:check("P1 unknown family errors (never a free 0)", not pcall(Shop.price, "Rainbow", 0, T))

	L:section("P2 windows (index = floor(now / SHOP_WINDOW_SECONDS); edges)")
	local now = if RunService:IsRunning() then Lib.now() else os.time()
	local idx = Shop.windowIndex(now, T)
	L:check(`P2 windowIndex(now) = floor(now / {W}) = {idx}`, idx == math.floor(now / W))
	L:check("P2 windowEndsAt(now) = (idx + 1) x W", Shop.windowEndsAt(now, T) == (idx + 1) * W, Shop.windowEndsAt(now, T))
	L:check("P2 edge: idx x W is in window idx, idx x W - 0.001 in idx - 1",
		Shop.windowIndex(idx * W, T) == idx and Shop.windowIndex(idx * W - 0.001, T) == idx - 1)

	L:section(`P3 lineups (deterministic, {CHEAP} always, qty in range); 2000 windows from now`)
	local n, bad = 2000, {}
	local present = {}
	for i = idx, idx + n - 1 do
		local a, b = Shop.lineup(i, T), Shop.lineup(i, T)
		if not deepEq(a, b) then
			table.insert(bad, `{i} not deterministic`)
		end
		if not a[CHEAP] then
			table.insert(bad, `{i} no {CHEAP}`)
		end
		for f in a do
			present[f] = (present[f] or 0) + 1
		end
		for f, o in a do
			local d = T.SHOP[f]
			if not d or o.egg ~= d.egg or o.qty < d.qty[1] or o.qty > d.qty[2] then
				table.insert(bad, `{i} {f} {Lib.json(o)}`)
			end
		end
	end
	L:check(`P3 {n} windows: deterministic, {CHEAP} always, egg + qty in range`, #bad == 0, table.concat(bad, "; ", 1, math.min(#bad, 5)))
	for _, f in FAMILIES do
		local d = T.SHOP[f]
		local k = present[f] or 0
		L:line(`INFO {f} present {k}/{n} = {string.format("%.3f", k / n)} (chance {d and d.chance})`)
	end
	local with, without = findWindows(M, idx + 1)
	L:line(`INFO next window WITH the Market egg: {with} -> {with and lineupText(M, with)}`)
	L:line(`INFO next window WITHOUT the Market egg: {without} -> {without and lineupText(M, without)}`)
	for _, w in (opts.windows or {}) do
		L:line(`INFO SHOP_NOTES example window {w}: {lineupText(M, w)}`)
	end

	L:section("P4 income maths (Economy vs an independent sum)")
	if M.Economy and M.Buildings and M.Joy then
		local layouts = {
			apart = { { id = "cozy_cottage", x = 1, z = 1, r = 0 }, { id = "oak_tree", x = 5, z = 5, r = 0 } },
			adjacent = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 2, z = 4, r = 0 } },
			tree_cottage_bakery = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "corner_bakery", x = 4, z = 4, r = 0 } },
		}
		local expectNamed = { apart = 20, adjacent = 24 } -- contract pacing note
		for name, items in layouts do
			local want, per = expectedRate(M, items)
			local ok, got = pcall(M.Economy.ratePerMinute, items, M.Buildings, M.Joy, T)
			local ok2, gotPer = pcall(M.Economy.perItem, items, M.Buildings, M.Joy, T)
			local perOk = ok2 and type(gotPer) == "table"
			if perOk then
				for i, v in per do
					if not near(gotPer[i], v, 1e-6) then
						perOk = false
					end
				end
			end
			local note = if expectNamed[name] then " (contract " .. expectNamed[name] .. ")" else ""
			L:check(`P4 {name}: ratePerMinute {ok and got} = {want}{note}`,
				ok and near(got, want, 1e-6) and (expectNamed[name] == nil or near(got, expectNamed[name], 1e-6)))
			L:check(`P4 {name}: perItem matches per building`, perOk, ok2 and Lib.json(gotPer))
		end
		local sproutPrice = Shop.price(CHEAP, 0, T)
		L:line(`INFO first {CHEAP} egg ({sproutPrice}) at 24/min: {string.format("%.0f", sproutPrice * 60 / 24)} s; at 20/min: {string.format("%.0f", sproutPrice * 60 / 20)} s (contract target 75-90 s)`)
	else
		skip(L, "P4", "Economy / Buildings / Joy missing")
	end
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.fresh
-- Fresh player, whole tutorial by server Requests. NO grants after the reset. SIMULATED clock only for waits.
function QA.fresh(opts: any?): string
	opts = opts or {}
	local L = newLog("QA_Economy.fresh")
	local M = L.M
	if not (M.Tuning and M.Shop and M.Buildings and M.Joy) then
		skip(L, "fresh", "Tuning / Shop / Buildings / Joy missing")
		return finish(L)
	end
	local bought = 0
	local function ledger(step: string, wantHeld: number)
		local p = profile(L)
		L:check(`{step}: eggs held = {wantHeld} (shelf + cradles)`, eggsHeld(p) == wantHeld, eggsHeld(p))
		L:check(`{step}: no free egg (held + hatched = 2 starters + {bought} bought)`, eggsHeld(p) + hatched(p) == 2 + bought,
			`held {eggsHeld(p)} hatched {hatched(p)}`)
		return p
	end
	local function step(want: string)
		local p = profile(L)
		local s = p and p.tutorial and p.tutorial.step
		L:check(`  tutorial step = {want}`, s == want, s)
	end

	L:section("F0 fresh profile (Studio-only " .. DBG_RESET .. "; no debug grants after this line)")
	local res = dbg(L, DBG_RESET)
	if missingCmd(res) then
		L:line(`{DBG_RESET} missing: using the Studio-only "wipe" (Profiles.wipe -> Rules.newProfile), labelled the same`)
		dbg(L, "wipe")
	end
	local p = profile(L)
	if not L:check("F0 profile loaded", p ~= nil) then
		return finish(L)
	end
	local now = Lib.now()
	local s1, s2 = p.cradles.slots[1], p.cradles.slots[2]
	L:check("F0 exactly two eggs, none on the shelf", eggsHeld(p) == 2 and #p.shelf == 0, eggsHeld(p))
	L:check("F0 cradle 1 = starter_cozy, ready now", type(s1) == "table" and s1.eggType == "starter_cozy" and s1.readyAt <= now)
	L:check("F0 cradle 2 = starter_sprout (25 s)", type(s2) == "table" and s2.eggType == "starter_sprout" and near(s2.readyAt - s2.startedAt, 25, 0.01))
	L:check("F0 cradle 3 empty", not p.cradles.slots[3])
	L:check("F0 starterGranted = true", p.starterGranted == true, p.starterGranted)
	L:check("F0 coins 0, lifetimeCoins 0", coins(p) == 0 and lifetime(p) == 0, `{coins(p)} / {lifetime(p)}`)
	L:check("F0 shop allowance zeroed", shopCount(p, CHEAP) == 0 and shopBought(p, CHEAP) == 0)
	L:check("F0 tutorial at hatch_cottage", p.tutorial.step == "hatch_cottage", p.tutorial.step)
	local tSim = 0 -- SIMULATED seconds of play from the first hatch

	L:section("F1 tutorial by server Requests (SIMULATED clock for the waits)")
	local r = req(L, "Hatch", { cradle = 1 })
	L:check("F1 hatch_cottage: starter cozy -> cozy_cottage", r.ok and r.result and r.result.buildingId == "cozy_cottage", r.err)
	ledger("F1 after hatch 1", 1)
	step("place_cottage")
	r = req(L, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = 4, r = 0 })
	L:check("F1 place_cottage at 3,4", r.ok, r.err)
	ledger("F1 after place 1", 1)
	step("hatch_tree")
	local slot2 = profile(L).cradles.slots[2]
	local waitS = (if type(slot2) == "table" then math.max(0, slot2.readyAt - Lib.now()) else 0) + 1
	dbg(L, "advanceClock", waitS)
	tSim += waitS
	r = req(L, "Hatch", { cradle = 2 })
	L:check("F1 hatch_tree: starter sprout -> oak_tree", r.ok and r.result and r.result.buildingId == "oak_tree", r.err)
	ledger("F1 after hatch 2", 0)
	step("place_tree")
	r = req(L, "Place", { kind = "building", id = "oak_tree", x = 2, z = 4, r = 0 })
	L:check("F1 place_tree next to the cottage", r.ok, r.err)
	ledger("F1 after place 2", 0)
	step("earn_coins")
	local st = r.state
	local rate = M.Buildings and M.Joy and M.Tuning and expectedRate(M, profile(L).plot.items) or 0
	L:check(`F1 income {rate}/min for two adjacent starters (contract 24)`, near(rate, 24, 1e-6), rate)
	if st and st.income then
		L:check("F1 publicState income.perMinute = 24", near(st.income.perMinute, 24, 1e-6), st.income.perMinute)
		L:check("F1 publicState income.perItem has 2 entries", Lib.count(st.income.perItem) == 2, Lib.json(st.income.perItem))
	else
		warnL(L, "F1 publicState has no income field yet")
	end
	if st then
		L:check("F1 publicState coins / lifetimeCoins present", type(st.coins) == "number" and type(st.lifetimeCoins) == "number")
		-- themes pass: one offer per Tuning.SHOP row (3 classic + the 2 themed eggs)
		local nShop = 0
		for _ in (L.M.Tuning and L.M.Tuning.SHOP) or {} do
			nShop += 1
		end
		L:check(`F1 publicState shop view present ({nShop} offers)`, st.shop and #(st.shop.offers or {}) == nShop)
	end

	-- earn_coins: SIMULATED clock until the wallet holds the Sprout price
	local price = M.Shop and M.Shop.price(CHEAP, 0, M.Tuning) or 30
	local tPlaced = tSim
	p = profile(L)
	if rate > 0 and coins(p) < price then
		local secs = math.ceil((price - coins(p)) * 60 / rate) + 1
		dbg(L, "advanceClock", secs)
		tSim += secs
	end
	p = profile(L)
	L:check(`F1 wallet reached the {CHEAP} price {price} (SIMULATED clock)`, coins(p) >= price, coins(p))
	L:check("F1 lifetimeCoins >= wallet", lifetime(p) >= coins(p))
	step("buy_egg")
	ledger("F1 after earning", 0)

	-- buy_egg
	local p0 = profile(L)
	r = req(L, "BuyEgg", { family = CHEAP, price = price, nonce = "qa-fresh-1" })
	local res1 = r.result or {}
	if L:check(`F1 buy_egg: BuyEgg {CHEAP} ok`, r.ok, r.err) then
		bought += 1
	end
	L:check(`F1 reply (eggUid, eggType = {M.Tuning.SHOP[CHEAP].egg}, family = {CHEAP}, price, coins)`, res1.eggUid and res1.eggType == M.Tuning.SHOP[CHEAP].egg and res1.family == CHEAP
		and res1.price == price and type(res1.coins) == "number", Lib.json(res1))
	local p1 = profile(L)
	L:check(`F1 charged exactly {price}`, spent(p0, p1) == price, spent(p0, p1))
	L:check("F1 lifetimeCoins not lowered by spending", lifetime(p1) >= lifetime(p0))
	L:check(`F1 allowance {CHEAP} bought = 1, count = 1`, shopBought(p1, CHEAP) == 1 and shopCount(p1, CHEAP) == 1)
	ledger("F1 after buy", 1)
	step("warm_egg")
	local tFirst = tSim - tPlaced

	r = req(L, "LoadCradle", { cradle = 1, eggUid = res1.eggUid })
	L:check("F1 warm_egg: LoadCradle the bought egg", r.ok, r.err)
	ledger("F1 after warm", 1)
	step("done")
	p = profile(L)
	L:check("F1 tutorial.done = true", p.tutorial.done == true)

	L:section("F2 SIMULATED pacing: perfect play, no walking, later purchases kept on the shelf (not hatched)")
	-- keep buying the cheapest row (always stocked) until 3 purchases in total; the clock moves only as far as the wallet needs
	-- the player keeps earning while waiting, so waits use advanceClock (pays online income), never shopWindow (does not)
	local function earnSim(fam: string)
		local q = profile(L)
		local pr = M.Shop.price(fam, shopCount(q, fam), M.Tuning)
		local r2 = expectedRate(M, q.plot.items)
		if coins(q) < pr and r2 > 0 then
			local secs = math.ceil((pr - coins(q)) * 60 / r2) + 1
			dbg(L, "advanceClock", secs, nil, true)
			tSim += secs
		end
	end
	for k = 2, 3 do
		local fam = CHEAP
		earnSim(fam)
		local rb = req(L, "BuyEgg", { family = fam, price = M.Shop.price(fam, shopCount(profile(L), fam), M.Tuning), nonce = "qa-fresh-" .. k })
		if not rb.ok and rb.err == "limit_reached" then
			local waitW = (currentWindow(M) + 1) * M.Tuning.SHOP_WINDOW_SECONDS - Lib.now() + 1 -- until the restock
			dbg(L, "advanceClock", waitW, nil, true)
			tSim += waitW
			earnSim(fam)
			rb = req(L, "BuyEgg", { family = fam, price = M.Shop.price(fam, shopCount(profile(L), fam), M.Tuning), nonce = "qa-fresh-" .. k .. "b" })
		end
		if L:check(`F2 purchase {k} ok`, rb.ok, rb.err) then
			bought += 1
		end
	end
	local tThird = tSim - tPlaced
	ledger("F2 after three purchases", bought)
	L:line(`PACING (SIMULATED, perfect play) first purchase {tFirst} s after placing the oak; three purchases {tThird} s `
		.. `(contract: first 75-90 s; three within ~8 min of ACTIVE play incl. walking / hatching. Wall clock with real input: docs/QA_ECONOMY.md F-real)`)

	L:section("F3 no free egg after the tutorial (wishes, welcome back, reconnect, plot move)")
	local refill = M.Config and M.Config.WISH_REFILL_SECONDS or 1800
	dbg(L, "advanceClock", refill + 5)
	st = pubState(L)
	local nW, eggReward = 0, {}
	for fam, slot in (st and st.wishes) or {} do
		for _, w in slot.list do
			nW += 1
			if type(w.reward) ~= "table" or type(w.reward.coins) ~= "number" or w.reward.egg or w.reward.eggType then
				table.insert(eggReward, `{fam}/{w.kind}:{Lib.json(w.reward)}`)
			end
			if w.kind == "visit" or w.kind == "decor" then
				table.insert(eggReward, `{fam} new wish of kind {w.kind} (this pass: neighbor / joy only)`)
			end
		end
	end
	L:line(`wishes after a SIMULATED {refill + 5} s: {nW}`)
	L:check("F3 every wish reward is {coins = n}; new wishes are neighbor / joy", #eggReward == 0, table.concat(eggReward, "; "))
	ledger("F3 after wish refill", bought)
	dbg(L, "reconnect", 3600)
	p = profile(L)
	L:check("F3 reconnect (SIMULATED 1 h away): starterGranted still true", p.starterGranted == true)
	ledger("F3 after reconnect + welcome back", bought)
	local plot = L:plot()
	local home = plot and plot:GetAttribute("PlotNumber")
	local mv = dbg(L, "assignPlot", 4)
	if missingCmd(mv) then
		skip(L, "F3 plot move", "assignPlot missing")
	else
		ledger("F3 after assignPlot 4 (Studio-only fixture)", bought)
		if type(home) == "number" then
			dbg(L, "assignPlot", home)
		end
	end
	L:line("")
	L:line("End state: fresh profile through the tutorial, 3 cheapest-row eggs bought. Run wipe / resetProfile to start fresh.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.income
function QA.income(): string
	local L = newLog("QA_Economy.income")
	local M = L.M
	if not (M.Tuning and M.Buildings and M.Joy) then
		skip(L, "income", "Tuning / Buildings / Joy missing")
		return finish(L)
	end
	local T = M.Tuning
	L:section("I1 old save loads with an empty wallet (post_tutorial: Tree-Cottage-Bakery)")
	local res = loadFixture(L, "post_tutorial")
	if not (res and res.ok) then
		skip(L, "income", "loadFixture post_tutorial failed")
		return finish(L)
	end
	local p = profile(L)
	L:check("I1 coins 0 and lifetimeCoins 0 after migration (no back-pay)", coins(p) <= 1 and lifetime(p) <= 1, `{coins(p)} / {lifetime(p)}`)

	L:section("I2 rate and star bonus (independent sum vs Economy vs publicState)")
	local want, per = expectedRate(M, p.plot.items)
	local stars = M.Joy.compute(p.plot.items).stars
	for i, it in p.plot.items do
		L:line(`  item {i} {it.id}@{it.x},{it.z} stars {stars[i]} -> {per[i]}/min`)
	end
	L:check("I2 Tree-Cottage-Bakery earns 38/min (12 + 14 + 12)", near(want, 38, 1e-6), want)
	if M.Economy then
		L:check("I2 Economy.ratePerMinute agrees", near(M.Economy.ratePerMinute(p.plot.items, M.Buildings, M.Joy, T), want, 1e-6))
	end
	local st = pubState(L)
	if st and st.income then
		L:check("I2 publicState income.perMinute agrees", near(st.income.perMinute, want, 1e-6), st.income.perMinute)
		local okPer = true
		for i, v in per do
			if not near(st.income.perItem and st.income.perItem[i], v, 1e-6) then
				okPer = false
			end
		end
		L:check("I2 publicState income.perItem per building (coin pops)", okPer, Lib.json(st.income.perItem))
	else
		warnL(L, "I2 publicState.income missing")
	end

	L:section("I3 online accrual (SIMULATED clock 60 s)")
	local function measure(label: string, secs: number, rate: number)
		local q0, c0 = profile(L), os.clock()
		dbg(L, "advanceClock", secs, nil, true)
		local q1 = profile(L)
		local real = os.clock() - c0
		local got = lifetime(q1) - lifetime(q0)
		local exp = rate * secs / 60
		L:check(`{label}: earned {got} for {secs} s at {rate}/min (expect {exp}, +real {string.format("%.1f", real)} s)`,
			got >= math.floor(exp) - 1 and got <= exp + rate * (real + 1) / 60 + 1, got)
		L:check(`{label}: wallet grew by the same amount`, coins(q1) - coins(q0) == got)
	end
	measure("I3 online", 60, want)

	L:section("I4 placed vs stored")
	local r = req(L, "Store", { x = 4, z = 4 })
	L:check("I4 store the bakery", r.ok, r.err)
	p = profile(L)
	local want2 = expectedRate(M, p.plot.items)
	L:check(`I4 rate without the bakery {want2}/min < {want}/min (oak 12 + cottage 12 expected)`, want2 < want and near(want2, 24, 1e-6), want2)
	measure("I4 bakery stored", 60, want2)
	r = req(L, "Place", { kind = "building", id = "corner_bakery", x = 4, z = 4, r = 0 })
	L:check("I4 bakery placed again", r.ok, r.err)

	L:section("I5 rearranging pays nothing extra (6 moves + store/place, real time only)")
	local q0, c0 = profile(L), os.clock()
	for _ = 1, 3 do
		req(L, "Move", { fromX = 4, fromZ = 4, x = 5, z = 6 }, true)
		req(L, "Move", { fromX = 5, fromZ = 6, x = 4, z = 4 }, true)
	end
	req(L, "Store", { x = 2, z = 4 }, true)
	req(L, "Place", { kind = "building", id = "oak_tree", x = 2, z = 4, r = 0 }, true)
	local q1 = profile(L)
	local real = os.clock() - c0
	local got = lifetime(q1) - lifetime(q0)
	L:check(`I5 earned {got} over {string.format("%.1f", real)} s of rearranging (max {string.format("%.1f", want * real / 60 + 1)})`,
		got <= want * real / 60 + 1, got)

	L:section("I6 offline cap and reconnect blip (SIMULATED away time)")
	local function away(label: string, secs: number, expect: number)
		local a0 = profile(L)
		dbg(L, "reconnect", secs)
		local a1 = profile(L)
		local g = lifetime(a1) - lifetime(a0)
		L:check(`{label}: earned {g} (expect {expect} +-{1 + math.ceil(want / 60)})`, math.abs(g - expect) <= 1 + math.ceil(want / 60), g)
	end
	local cap, rateOff = T.OFFLINE_INCOME_CAP_SECONDS, T.OFFLINE_INCOME_RATE
	away(`I6 10 h away: offline {rateOff} x rate for at most {cap} s`, 10 * 3600, math.floor(want * rateOff * cap / 60))
	away("I6 2 h away: offline rate, under the cap", 2 * 3600, math.floor(want * rateOff * 7200 / 60))
	away(`I6 30 s blip (< {T.OFFLINE_GRACE_SECONDS or 60} s): online rate`, 30, math.floor(want * 30 / 60))

	L:section("I7 lifetime vs wallet: spending lowers coins, never lifetimeCoins")
	freeShelf(L, 4)
	if earnTo(L, 200) then
		local b0 = profile(L)
		local rb, price = buy(L, CHEAP, "qa-income-1")
		local b1 = profile(L)
		L:check("I7 BuyEgg (cheapest row) ok", rb.ok, rb.err)
		L:check(`I7 coins down by {price}`, spent(b0, b1) == price, spent(b0, b1))
		L:check("I7 lifetimeCoins not lowered", lifetime(b1) >= lifetime(b0), `{lifetime(b0)} -> {lifetime(b1)}`)
	end

	L:section("I8 wallet cap (needs grant coins; else covered by EconomySpec)")
	local g = dbg(L, "grant", { coins = T.WALLET_CAP })
	if missingCmd(g) or (type(g) == "table" and g.ok == false) then
		skip(L, "I8 wallet cap", "grant {coins} not available; EconomySpec covers the cap")
	else
		dbg(L, "advanceClock", 120, nil, true)
		L:check(`I8 wallet never above {T.WALLET_CAP}`, coins(profile(L)) <= T.WALLET_CAP, coins(profile(L)))
	end
	L:line("")
	L:line("Not checked here (EconomySpec): clock skew (incomeAt > now), fractional remainder over many ticks, decor earns 0.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.shop
function QA.shop(opts: any?): string
	opts = opts or {}
	local L = newLog("QA_Economy.shop")
	local M = L.M
	if not (M.Tuning and M.Shop) then
		skip(L, "shop", "Tuning / Shop missing")
		return finish(L)
	end
	local T, Shop = M.Tuning, M.Shop
	local function noCharge(label: string, p0: any, r: any, wantErr: string)
		local p1 = profile(L)
		L:check(`{label}: refused with {wantErr}`, not r.ok and r.err == wantErr, r.err)
		L:check(`{label}: nothing charged, no egg`, spent(p0, p1) == 0 and #p1.shelf == #p0.shelf, `spent {spent(p0, p1)}`)
	end

	L:section("S0 setup: post_tutorial fixture (Studio-only), wallet 0")
	if not (loadFixture(L, "post_tutorial") or {}).ok then
		skip(L, "shop", "loadFixture failed")
		return finish(L)
	end

	L:section("S1 refusals that need no stock")
	local p0 = profile(L)
	local r = buy(L, CHEAP, nil)
	noCharge("S1 empty wallet", p0, r, "not_enough_coins")
	p0 = profile(L)
	r = req(L, "BuyEgg", { family = "Rainbow", price = 30 })
	noCharge("S1 unknown family", p0, r, "bad_family")
	earnTo(L, 1500)
	L:section("S1b malformed payloads with a full wallet (so only the payload can be the reason)")
	p0 = profile(L)
	r = req(L, "BuyEgg", { family = CHEAP })
	L:check("S1b missing price refused", not r.ok, r.err)
	r = req(L, "BuyEgg", { family = CHEAP, price = "30" })
	L:check("S1b string price refused", not r.ok, r.err)
	r = req(L, "BuyEgg", { family = { CHEAP }, price = 30 })
	L:check("S1b table family refused", not r.ok, r.err)
	r = req(L, "BuyEgg", { family = CHEAP, price = 0 / 0 })
	L:check("S1b NaN price refused", not r.ok, r.err)
	L:check("S1b nothing charged by the bad payloads", spent(p0, profile(L)) == 0 and #profile(L).shelf == #p0.shelf)

	L:section("S2 lineups on the live server (SIMULATED clock to a window without, then with, the Market egg)")
	if opts.windows then
		for k, w in opts.windows do
			L:line(`INFO SHOP_NOTES window {k} = {w}: {lineupText(M, w)}`)
		end
	end
	for _, kind in { "without", "with" } do
		freeShelf(L, 2) -- may move the SIMULATED clock, so the target window is chosen after it
		local with, without = findWindows(M, currentWindow(M) + 1)
		local pick = opts.windows and opts.windows[kind]
		local w = if type(pick) == "number" and pick > currentWindow(M) then pick elseif kind == "with" then with else without
		if not w then
			skip(L, "S2 " .. kind, "no such window in the next 400")
			continue
		end
		if not goWindow(L, w) then
			continue
		end
		local lu = Shop.lineup(w, T)
		L:line(`window {w}: {lineupText(M, w)}`)
		local st = pubState(L)
		for _, fam in FAMILIES do
			local o = stateOffer(st, fam)
			local wantState = if lu[fam] then "in_stock" else "not_this_time"
			L:check(`S2 w{w} {fam}: publicState offer state {wantState}, stock {lu[fam] and lu[fam].qty or 0}`,
				o and o.state == wantState and o.stock == (lu[fam] and lu[fam].qty or 0), o and Lib.json(o))
		end
		L:check(`S2 w{w} publicState shop.window = {w}, endsAt = {(w + 1) * T.SHOP_WINDOW_SECONDS}`,
			st and st.shop and st.shop.window == w and st.shop.endsAt == (w + 1) * T.SHOP_WINDOW_SECONDS)
		if not lu[SAMPLE] then
			p0 = profile(L)
			r = buy(L, SAMPLE, nil)
			noCharge(`S2 w{w} Market egg not today`, p0, r, "not_in_stock")
		else
			earnTo(L, Shop.price(SAMPLE, shopCount(profile(L), SAMPLE), T) + 50)
			p0 = profile(L)
			local rb, price = buy(L, SAMPLE, nil)
			local p1 = profile(L)
			L:check(`S2 w{w} buy the Market egg for {price}`, rb.ok and rb.result and rb.result.eggType == T.SHOP[SAMPLE].egg, rb.err)
			L:check(`S2 w{w} charged {price}, one egg`, spent(p0, p1) == price and #p1.shelf == #p0.shelf + 1)
			-- buy the rest of this window's allowance (qty 1-2), then one more must be refused
			for _ = 2, lu[SAMPLE].qty do
				earnTo(L, Shop.price(SAMPLE, shopCount(profile(L), SAMPLE), T) + 50)
				buy(L, SAMPLE, nil, true)
			end
			earnTo(L, Shop.price(SAMPLE, shopCount(profile(L), SAMPLE), T) + 50)
			p0 = profile(L)
			r = buy(L, SAMPLE, nil)
			noCharge(`S2 w{w} one more Market egg than the stock ({lu[SAMPLE].qty})`, p0, r, "limit_reached")
			local o = stateOffer(pubState(L), SAMPLE)
			L:check(`S2 w{w} Market offer now sold_out, left 0`, o and o.state == "sold_out" and o.left == 0, o and Lib.json(o))
		end
	end

	L:section("S3 price_changed, Green to its limit, price ladder through real purchases")
	freeShelf(L, 0)
	earnTo(L, cheapBudget(L, 4))
	goWindow(L, currentWindow(M) + 1)
	local w = currentWindow(M)
	local qty = Shop.lineup(w, T)[CHEAP].qty
	p0 = profile(L)
	local cur = Shop.price(CHEAP, shopCount(p0, CHEAP), T)
	r = req(L, "BuyEgg", { family = CHEAP, price = cur + 5 })
	noCharge("S3 client price differs", p0, r, "price_changed")
	for k = 1, qty do
		p0 = profile(L)
		local rb, price = buy(L, CHEAP, nil, true)
		local p1 = profile(L)
		L:check(`S3 {CHEAP} {k}/{qty} at {price} (count {shopCount(p0, CHEAP)})`, rb.ok and rb.result and rb.result.price == price
			and spent(p0, p1) == price and #p1.shelf == #p0.shelf + 1, rb.err or spent(p0, p1))
		L:check(`S3 allowance bought {k}, count +1, window {w}`, shopBought(p1, CHEAP) == k and shopCount(p1, CHEAP) == shopCount(p0, CHEAP) + 1
			and p1.shop.window == w)
	end
	p0 = profile(L)
	r = buy(L, CHEAP, nil)
	noCharge(`S3 {CHEAP} {qty + 1}`, p0, r, "limit_reached")
	local o = stateOffer(pubState(L), CHEAP)
	L:check("S3 cheapest row offer sold_out, left 0, next price shown", o and o.state == "sold_out" and o.left == 0
		and o.price == Shop.price(CHEAP, shopCount(profile(L), CHEAP), T), o and Lib.json(o))

	L:section("S4 allowance rollover in the next window (count and price keep climbing)")
	local countBefore = shopCount(profile(L), CHEAP)
	goWindow(L, w + 1)
	o = stateOffer(pubState(L), CHEAP)
	L:check("S4 new window: cheapest row bought 0, left = stock", o and o.bought == 0 and o.left == o.stock, o and Lib.json(o))
	p0 = profile(L)
	local rb, price = buy(L, CHEAP, nil)
	local p1 = profile(L)
	L:check(`S4 buy in the new window at {price} = price(count {countBefore})`, rb.ok and price == Shop.price(CHEAP, countBefore, T), rb.err)
	L:check("S4 profile.shop rolled: window new, bought 1, count +1", p1.shop.window == w + 1 and shopBought(p1, CHEAP) == 1
		and shopCount(p1, CHEAP) == countBefore + 1)

	L:section("S5 nonce replay")
	freeShelf(L, 2)
	earnTo(L, cheapBudget(L, 3))
	goWindow(L, currentWindow(M) + 1)
	p0 = profile(L)
	local ra = buy(L, CHEAP, "qa-nonce-1")
	local pa = profile(L)
	local rb2 = buy(L, CHEAP, "qa-nonce-1")
	local pb = profile(L)
	L:check("S5 first BuyEgg with nonce ok", ra.ok, ra.err)
	L:check("S5 replayed nonce: ok, repeat = true, same eggUid", rb2.ok and rb2.result and rb2.result["repeat"] == true
		and ra.result and rb2.result.eggUid == ra.result.eggUid, Lib.json(rb2.result))
	L:check("S5 replay charged nothing, no second egg", spent(pa, pb) == 0 and #pb.shelf == #pa.shelf, spent(pa, pb))
	local rc = req(L, "BuyEgg", { family = SECOND, price = Shop.price(SECOND, shopCount(profile(L), SECOND), T), nonce = "qa-nonce-1" })
	L:line(`INFO same nonce, other family -> ok={rc.ok} repeat={rc.result and rc.result["repeat"]} err={rc.err} (contract: first result, repeat)`)
	L:check("S5 same nonce with another family charged nothing", spent(pb, profile(L)) == 0)
	for i = 2, 11 do
		buy(L, CHEAP, "qa-nonce-" .. i, true) -- most refused (limit); fills the 10-nonce memory either way
	end
	local pe = profile(L)
	local re = buy(L, CHEAP, "qa-nonce-1")
	L:line(`INFO nonce 1 after 10 newer nonces -> ok={re.ok} repeat={re.result and re.result["repeat"]} err={re.err} (evicted: a NEW purchase or a refusal is allowed)`)
	L:check("S5 evicted nonce: coins and eggs consistent (charge only with an egg)", spent(pe, profile(L)) == (if re.ok and re.result and not re.result["repeat"] then re.result.price else 0))

	L:section("S6 shelf_full (grant fills the shelf, Studio-only)")
	earnTo(L, cheapBudget(L, 1))
	goWindow(L, currentWindow(M) + 1)
	local cap = M.Config and M.Config.SHELF_CAP or 6
	local need = cap - #profile(L).shelf
	if need > 0 then
		local eggs = {}
		for _ = 1, need do
			table.insert(eggs, T.SHOP[CHEAP].egg)
		end
		dbg(L, "grant", { shelf = eggs })
	end
	p0 = profile(L)
	if #p0.shelf >= cap then
		r = buy(L, CHEAP, nil)
		noCharge(`S6 shelf at {cap}`, p0, r, "shelf_full")
	else
		skip(L, "S6", "could not fill the shelf")
	end

	L:section("S7 window-edge purchase (client price from the old window, request lands in the new one)")
	freeShelf(L, 2)
	local edgeW = currentWindow(M) + 1
	local tEnd = edgeW * T.SHOP_WINDOW_SECONDS - 1 -- 1 s before window edgeW starts
	dbg(L, "advanceClock", math.max(1, tEnd - Lib.now()))
	local shownW = currentWindow(M)
	local shownPrice = Shop.price(CHEAP, shopCount(profile(L), CHEAP), T)
	L:line(`client view: window {shownW}, Green {shownPrice}; waiting 1.5 s of REAL time across the edge`)
	task.wait(1.5)
	p0 = profile(L)
	r = req(L, "BuyEgg", { family = CHEAP, price = shownPrice, nonce = "qa-edge-1" })
	p1 = profile(L)
	L:line(`edge purchase in window {currentWindow(M)} -> ok={r.ok} err={r.err}`)
	if r.ok then
		L:check("S7 counted in the NEW window", p1.shop.window == currentWindow(M) and shopBought(p1, CHEAP) == 1, p1.shop.window)
		L:check("S7 charged the shown price once, one egg", spent(p0, p1) == shownPrice and #p1.shelf == #p0.shelf + 1)
	else
		L:check("S7 refused cleanly (price_changed / not_in_stock / limit_reached), nothing charged",
			spent(p0, p1) == 0 and #p1.shelf == #p0.shelf, r.err)
	end
	L:line("")
	L:line("End state: post_tutorial fixture with purchases. Wipe before other recipes.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.saves
function QA.saves(): string
	local L = newLog("QA_Economy.saves")
	local M = L.M
	local Fx: any = nil
	local hac = ServerScriptService:FindFirstChild("HAC")
	local fxMod = hac and hac:FindFirstChild("Fixtures")
	if fxMod then
		local ok, m = pcall(require, fxMod) -- module copy (pure tables)
		Fx = if ok then m else nil
	end
	local names = {}
	local lst = dbg(L, "loadFixture", "?", nil, true)
	for _, n in (type(lst) == "table" and lst.names) or {} do
		table.insert(names, n)
	end
	if #names == 0 then
		names = { "mid_tutorial", "post_tutorial", "maple_lane", "eggs_and_wishes", "early_v1" }
	end
	L:line("fixtures: " .. table.concat(names, ", "))
	local newSteps = {} -- step -> index in the new list
	for i, s in CONTRACT_STEPS do
		newSteps[s] = i
	end

	for _, name in names do
		L:section("L " .. name .. " (Studio-only fixture through the real join path)")
		local src = Fx and Fx.saves and Fx.saves[name] and Fx.saves[name](Lib.now() - (Fx.SAVED_AGO or 200))
		local res = loadFixture(L, name)
		if not L:check(`L {name}: loads`, res and res.ok, res and res.err) then
			continue
		end
		local p = profile(L)
		-- integration (lead's worker): fresh_economy / rich_shop are economy-era saves (they already carry coins and a
		-- shop ledger), so "coins 0 / shop zeroed" applies to pre-pass saves only; economy-era saves must KEEP theirs
		local econ = src ~= nil and type(src.coins) == "number"
		if econ then
			L:check(`L {name}: economy-era save keeps its wallet (coins >= saved, lifetime >= saved)`,
				coins(p) >= (src.coins or 0) and lifetime(p) >= (src.lifetimeCoins or 0), `{coins(p)} / {lifetime(p)} vs saved {src.coins} / {src.lifetimeCoins}`)
		else
			L:check(`L {name}: coins 0, lifetimeCoins 0`, coins(p) <= 1 and lifetime(p) <= 1, `{coins(p)} / {lifetime(p)}`)
		end
		L:check(`L {name}: starterGranted = true`, p.starterGranted == true, p.starterGranted)
		if econ then
			-- Fable's ruling (docs/SUBURBAN_PASS.md "Ruling on old purchase history"): the renamed rows Garden / Cottage /
			-- Market start their repeat count at 0 (old purchases were on a cheaper ladder); every other row keeps its count
			local renamed = { Garden = true, Cottage = true, Market = true }
			local kept, detail = p.shop ~= nil, {}
			for _, f in FAMILIES do
				local want = if renamed[f] then 0 else ((src.shop and src.shop.count and src.shop.count[f]) or 0)
				if shopCount(p, f) ~= want then
					kept = false
					table.insert(detail, `{f} {shopCount(p, f)} (want {want})`)
				end
			end
			L:check(`L {name}: lifetime purchase counts per the ruling (renamed rows 0, others kept)`, kept, table.concat(detail, ", ") .. " " .. Lib.json(p.shop))
		else
			local zero = p.shop ~= nil
			for _, f in FAMILIES do
				zero = zero and shopCount(p, f) == 0 and shopBought(p, f) == 0
			end
			L:check(`L {name}: shop zeroed`, zero, Lib.json(p.shop))
		end
		L:check(`L {name}: incomeAt set (number)`, type(p.incomeAt) == "number")
		if src then
			local ok, why = sameSet(eggUids(src), eggUids(p))
			L:check(`L {name}: eggs kept exactly, none added (no starter re-issued) [{Lib.count(eggUids(src))} eggs]`, ok, why)
			-- themes pass: expanded_broken is DESIGNED to send its out-of-land buildings back to storage (Fixtures (o))
			if name ~= "expanded_broken" then
				L:check(`L {name}: buildings kept (items + storage)`, deepEq(src.plot.items, p.plot.items) and deepEq(src.storage, p.storage))
			end
			-- themes pass: migration adds the theme books (wildwest / modern = 0); every saved family book is kept
			local stampsKept = true
			for k, v in src.stamps or {} do
				if p.stamps[k] ~= v then
					stampsKept = false
				end
			end
			for k, v in p.stamps do
				if (src.stamps or {})[k] == nil and v ~= 0 then
					stampsKept = false
				end
			end
			L:check(`L {name}: stamps and goals kept`, stampsKept and src.goals.mapleLane == p.goals.mapleLane, Lib.json(p.stamps))
			local old, now = src.tutorial.step, p.tutorial.step
			-- a step of the new list; done stays done; an old step that still exists never moves backwards
			L:check(`L {name}: tutorial step {old} -> {now}`, newSteps[now] ~= nil
				and (src.tutorial.done ~= true or p.tutorial.done == true)
				and (newSteps[old] == nil or newSteps[now] >= newSteps[old]))
			local wasW, isW, visit = 0, 0, 0
			for fam, slot in src.wishes do
				wasW += #slot.list
				isW += #(p.wishes[fam] and p.wishes[fam].list or {})
			end
			for _, slot in p.wishes do
				for _, wi in slot.list do
					if wi.kind == "visit" then
						visit += 1
					end
				end
			end
			L:check(`L {name}: no visit wish left`, visit == 0, visit)
			if isW >= wasW then
				L:line(`INFO {name}: wishes {wasW} -> {isW} (visit wishes replaced, refills may add)`)
			else
				warnL(L, `L {name}: fewer wishes after load ({wasW} -> {isW}); fine only if the dropped one was the old tutorial wish`)
			end
		else
			warnL(L, `L {name}: Fixtures module copy not available: egg / building identity not compared`)
		end
		local e = res.expect
		if e and M.Joy and e.joy ~= nil then
			L:check(`L {name}: Neighbor Likes {e.joy}`, M.Joy.compute(p.plot.items).total == e.joy)
		end
		if e and e.level ~= nil then
			L:check(`L {name}: City Level {e.level} (back-filled)`, p.city and p.city.level == e.level, p.city and p.city.level)
		end
		local held = eggUids(p)
		dbg(L, "reconnect", nil, nil, true)
		local p2 = profile(L)
		L:check(`L {name}: reconnect keeps the same eggs, starterGranted`, sameSet(held, eggUids(p2)) and p2.starterGranted == true)
		if name == "eggs_and_wishes" then
			local r = req(L, "Hatch", { cradle = 1, eggUid = "fx_g7" })
			L:check("L eggs_and_wishes: the saved ready egg still hatches", r.ok and r.result and r.result["repeat"] == false, r.err)
		end
	end

	L:section("SL slot moves: the same city in plot slots 1, 4, 6 (Studio-only fixture assignPlot)")
	local plot0 = L:plot()
	local home = plot0 and plot0:GetAttribute("PlotNumber")
	for _, fx in { "maple_lane", "post_tutorial" } do
		if not (loadFixture(L, fx) or {}).ok then
			continue
		end
		local items = profile(L).plot.items
		local score = M.Joy and M.Joy.compute(items).total
		for _, n in { 1, 4, 6 } do
			local res = dbg(L, "assignPlot", n)
			if missingCmd(res) then
				skip(L, "SL", "assignPlot missing")
				break
			end
			if not (res and res.ok) then
				warnL(L, `SL {fx} slot {n}: assignPlot refused`, res and res.err)
				continue
			end
			task.wait(0.3)
			local plot = L:plot()
			local folder = plot and plot:FindFirstChild("Items")
			local models, starSum = 0, 0
			for _, m in (folder and folder:GetChildren()) or {} do
				if m:IsA("Model") then
					models += 1
					starSum += m:GetAttribute("Stars") or 0
				end
			end
			local p = profile(L)
			L:check(`SL {fx} slot {n}: owns Plot{n}, same items, {#items} models, stars sum {score}`,
				plot and plot:GetAttribute("PlotNumber") == n and deepEq(p.plot.items, items) and models == #items
				and (score == nil or starSum == score), `models {models} stars {starSum}`)
		end
	end
	if type(home) == "number" then
		dbg(L, "assignPlot", home)
	end
	L:line("Full per-model geometry for every slot: QA_Neighborhood.slots().")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.dupes
-- n requests started in the same frame (task.spawn), replies collected
local function burst(L: any, n: number, action: string, payloadFn: (number) -> any): { any }
	local replies, done = {}, 0
	for i = 1, n do
		task.spawn(function()
			replies[i] = rawReq(L, L.player, action, payloadFn(i))
			done += 1
		end)
	end
	local t0 = os.clock()
	while done < n and os.clock() - t0 < 10 do
		task.wait(0.05)
	end
	local s = {}
	for i = 1, n do
		local r = replies[i] or {}
		local what = if r.ok then "ok" else tostring(r.err)
		local rep = if r.result and r.result["repeat"] then "(repeat)" else ""
		table.insert(s, tostring(i) .. ":" .. what .. rep)
	end
	L:line(`burst {n} x {action} in one frame -> {table.concat(s, " ")}`)
	task.wait(0.3)
	return replies
end

function QA.dupes(): string
	local L = newLog("QA_Economy.dupes")
	local M = L.M
	if not (M.Tuning and M.Shop) then
		skip(L, "dupes", "Tuning / Shop missing")
		return finish(L)
	end
	local T, Shop = M.Tuning, M.Shop
	L:section("D0 setup: post_tutorial fixture, wallet filled, fresh window")
	if not (loadFixture(L, "post_tutorial") or {}).ok then
		skip(L, "dupes", "loadFixture failed")
		return finish(L)
	end
	earnTo(L, 1200)
	goWindow(L, currentWindow(M) + 1) -- earn first: earning by SIMULATED clock moves the window

	L:section("D1 five BuyEgg with the SAME nonce in one frame (double tap + retry)")
	local p0 = profile(L)
	local price = Shop.price(CHEAP, shopCount(p0, CHEAP), T)
	local rs = burst(L, 5, "BuyEgg", function()
		return { family = CHEAP, price = price, nonce = "qa-burst-1" }
	end)
	local p1 = profile(L)
	local fresh, uids = 0, {}
	for _, r in rs do
		if r.ok and r.result then
			uids[r.result.eggUid] = true
			if not r.result["repeat"] then
				fresh += 1
			end
		end
	end
	L:check("D1 exactly one purchase, every ok reply names the same egg", fresh == 1 and Lib.count(uids) == 1, `fresh {fresh} uids {Lib.count(uids)}`)
	L:check(`D1 charged once ({price}), one egg`, spent(p0, p1) == price and #p1.shelf == #p0.shelf + 1, spent(p0, p1))

	L:section("D2 five BuyEgg WITHOUT nonce in one frame (each is a purchase by design; gate + allowance limit them)")
	freeShelf(L, 1)
	earnTo(L, 600)
	goWindow(L, currentWindow(M) + 1)
	p0 = profile(L)
	local left = Shop.lineup(currentWindow(M), T)[CHEAP].qty - shopBought(p0, CHEAP)
	local cnt0 = shopCount(p0, CHEAP)
	rs = burst(L, 5, "BuyEgg", function(i)
		return { family = CHEAP, price = Shop.price(CHEAP, cnt0, T) }
	end)
	p1 = profile(L)
	local sum, n = 0, 0
	for _, r in rs do
		if r.ok and r.result and not r.result["repeat"] then
			sum += r.result.price
			n += 1
		end
	end
	L:check(`D2 purchases {n} <= allowance left {left}`, n <= left, n)
	L:check("D2 coins spent = sum of the ok replies' prices; one egg per ok reply", spent(p0, p1) == sum and #p1.shelf == #p0.shelf + n,
		`spent {spent(p0, p1)} sum {sum} eggs +{#p1.shelf - #p0.shelf}`)
	L:line("INFO later requests of the burst carry a stale client price: price_changed is the expected refusal (gate: 3 admitted, rest too_fast)")

	L:section("D3 lost reply, then retry with the same nonce (SIMULATED network: applied, reply lost)")
	freeShelf(L, 1)
	earnTo(L, 300)
	goWindow(L, currentWindow(M) + 1)
	local sim = dbg(L, "netSim", { failNext = "after", action = "BuyEgg", err = "network" })
	if missingCmd(sim) or not (sim and sim.ok) then
		skip(L, "D3", "netSim missing or refused")
	else
		p0 = profile(L)
		local ra, pr = buy(L, CHEAP, "qa-lost-1")
		L:check("D3 first reply lost (err network)", not ra.ok and ra.err == "network", ra.err)
		local rb = buy(L, CHEAP, "qa-lost-1")
		p1 = profile(L)
		L:check("D3 retry: ok, repeat = true", rb.ok and rb.result and rb.result["repeat"] == true, Lib.json(rb.result))
		L:check(`D3 charged once ({pr}), one egg`, spent(p0, p1) == pr and #p1.shelf == #p0.shelf + 1, spent(p0, p1))
		dbg(L, "netSim", nil)
	end

	L:section("D4 reconnect while a purchase is in flight (SIMULATED network delay 1.5 s + SIMULATED reconnect)")
	sim = dbg(L, "netSim", { delay = 1.5, action = "BuyEgg" })
	if missingCmd(sim) or not (sim and sim.ok) then
		skip(L, "D4", "netSim missing")
	else
		p0 = profile(L)
		local inflight
		task.spawn(function()
			inflight = rawReq(L, L.player, "BuyEgg", { family = CHEAP, price = Shop.price(CHEAP, shopCount(p0, CHEAP), T), nonce = "qa-recon-1" })
		end)
		task.wait(0.3)
		dbg(L, "reconnect")
		local t0 = os.clock()
		while inflight == nil and os.clock() - t0 < 6 do
			task.wait(0.1)
		end
		dbg(L, "netSim", nil)
		L:line(`in-flight reply -> ok={inflight and inflight.ok} err={inflight and inflight.err}`)
		local rr = buy(L, CHEAP, "qa-recon-1")
		p1 = profile(L)
		L:line(`retry same nonce after reconnect -> ok={rr.ok} repeat={rr.result and rr.result["repeat"]} err={rr.err} `
			.. `(nonces live in server memory: a SIMULATED reconnect keeps the Player, a REAL rejoin does not)`)
		local eggs = #p1.shelf - #p0.shelf
		local charged = spent(p0, p1)
		local okLedger = (eggs == 0 and charged == 0) or (eggs >= 1 and charged == (function()
			local s = 0
			for _, r in { inflight or false, rr } do
				if r and r.ok and r.result and not r.result["repeat"] then
					s += r.result.price
				end
			end
			return s
		end)())
		L:check(`D4 coins and eggs agree (eggs +{eggs}, charged {charged}): never charged without an egg`, okLedger)
		L:check("D4 at most one egg for nonce qa-recon-1 when the retry is a repeat", not (rr.ok and rr.result and rr.result["repeat"]) or eggs == 1, eggs)
	end

	L:section("D5 allowance survives a reconnect inside the window, resets in the next")
	freeShelf(L, 1)
	earnTo(L, 300)
	goWindow(L, currentWindow(M) + 1)
	buy(L, CHEAP, nil)
	local w = currentWindow(M)
	local b0 = shopBought(profile(L), CHEAP)
	dbg(L, "reconnect")
	local p2 = profile(L)
	if currentWindow(M) == w then
		L:check(`D5 same window {w}: bought {b0} kept after reconnect`, shopBought(p2, CHEAP) == b0 and p2.shop.window == w, shopBought(p2, CHEAP))
	else
		warnL(L, "D5 window rolled during the reconnect; rerun")
	end
	goWindow(L, w + 1)
	local o = stateOffer(pubState(L), CHEAP)
	L:check("D5 next window: cheapest row bought 0", o and o.bought == 0, o and Lib.json(o))

	L:section("D6 three Hatch of the same egg in one frame")
	freeShelf(L, 1)
	local p = profile(L)
	local slot = nil
	for i = 1, p.cradles.unlocked do
		if not p.cradles.slots[i] then
			slot = i
			break
		end
	end
	if #p.shelf == 0 then
		local g = buy(L, CHEAP, nil)
		p = profile(L)
		if not g.ok then
			skip(L, "D6", "no egg to hatch")
		end
	end
	if slot and #p.shelf > 0 then
		local uid = p.shelf[1].eggUid
		req(L, "LoadCradle", { cradle = slot, eggUid = uid })
		local ready = profile(L).cradles.slots[slot].readyAt
		dbg(L, "advanceClock", math.max(1, ready - Lib.now() + 1))
		local h0 = profile(L)
		rs = burst(L, 3, "Hatch", function()
			return { cradle = slot, eggUid = uid }
		end)
		local h1 = profile(L)
		local nonRep = 0
		for _, r in rs do
			if r.ok and r.result and r.result["repeat"] == false then
				nonRep += 1
			end
		end
		L:check("D6 one real hatch, the rest repeats / refused", nonRep == 1, nonRep)
		L:check("D6 one building added", Lib.storageTotal(h1) + #h1.plot.items == Lib.storageTotal(h0) + #h0.plot.items + 1)
		L:check("D6 no coins from hatching", spent(h0, h1) == 0)
	else
		skip(L, "D6", "no free cradle or no egg")
	end

	L:section("D7 three ClaimWish of the same wish in one frame (pays coins once, never an egg)")
	local refill = M.Config and M.Config.WISH_REFILL_SECONDS or 1800
	dbg(L, "advanceClock", refill * 2 + 5)
	local st = pubState(L)
	local target = nil
	for fam, s in (st and st.wishes) or {} do
		for _, wi in s.list do
			if wi.satisfied and not target then
				target = { family = fam, uid = wi.uid, kind = wi.kind, reward = wi.reward }
			end
		end
	end
	if not target then
		skip(L, "D7", "no satisfied wish on the board after the SIMULATED refill (layout dependent); claim one by real input instead")
	else
		local c0 = profile(L)
		local t0 = os.clock()
		rs = burst(L, 3, "ClaimWish", function()
			return { family = target.family, uid = target.uid }
		end)
		local c1 = profile(L)
		local real = os.clock() - t0
		local oks = 0
		for _, r in rs do
			if r.ok then
				oks += 1
			end
		end
		local reward = (T.WISH_COIN_REWARD and T.WISH_COIN_REWARD[target.kind]) or (type(target.reward) == "table" and target.reward.coins) or 0
		local gained = lifetime(c1) - lifetime(c0)
		local rate = expectedRate(M, c1.plot.items)
		L:check(`D7 one claim ok ({target.kind}, reward {reward})`, oks == 1, oks)
		L:check(`D7 lifetime +{gained} = reward once (+ income {string.format("%.1f", rate * (real + 1) / 60)} max)`,
			gained >= reward and gained <= reward + rate * (real + 1) / 60 + 1, gained)
		L:check("D7 shelf unchanged (wishes pay no egg)", #c1.shelf == #c0.shelf)
	end
	L:line("")
	L:line("Client-side duplicate checks (real double tap on Buy, button disabled until the reply): CLIENT_SHOP STEP = \"targets\" + real clicks.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.leaderboard
local function lbFolder(): Instance?
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	return hac and hac:FindFirstChild("Leaderboard")
end

local function lbEntry(userId: number): Instance?
	local f = lbFolder()
	for _, c in (f and f:GetChildren()) or {} do
		if c:GetAttribute("UserId") == userId then
			return c
		end
	end
	return nil
end

local function checkEntry(L: any, player: Player, p: any)
	local e = lbEntry(player.UserId)
	if not L:check(`LB entry for {player.Name} ({player.UserId})`, e ~= nil) then
		return
	end
	local M = L.M
	local plotN = nil
	local plots = workspace:FindFirstChild("HAC_World") and workspace.HAC_World:FindFirstChild("Plots")
	for _, pl in (plots and plots:GetChildren()) or {} do
		if pl:GetAttribute("OwnerUserId") == player.UserId then
			plotN = pl:GetAttribute("PlotNumber")
		end
	end
	local rate = M.Buildings and expectedRate(M, p.plot.items) or 0
	local lc = e:GetAttribute("LifetimeCoins")
	L:check(`LB {player.Name}: DisplayName`, e:GetAttribute("DisplayName") == player.DisplayName, e:GetAttribute("DisplayName"))
	L:check(`LB {player.Name}: PlotNumber {plotN}`, e:GetAttribute("PlotNumber") == plotN, e:GetAttribute("PlotNumber"))
	if M.Joy then
		-- themes pass: the board value is the City Level (Rules.cityScore), attribute CityLevel (no Charm attribute)
		L:check(`LB {player.Name}: CityLevel = cityScore`, e:GetAttribute("CityLevel") == (p.city and p.city.level), `{e:GetAttribute("CityLevel")} vs profile city.level {p.city and p.city.level}`)
	end
	L:check(`LB {player.Name}: LifetimeCoins {lc} = profile {lifetime(p)} (5 s lag allowed)`,
		type(lc) == "number" and lc <= lifetime(p) and lc >= lifetime(p) - rate * 6 / 60 - 1, lc)
end

function QA.leaderboard(): string
	local L = newLog("QA_Economy.leaderboard")
	L:section("B1 folder and entries (ReplicatedStorage.HAC.Leaderboard, written every 5 s)")
	local t0 = os.clock()
	while not lbFolder() and os.clock() - t0 < 7 do
		task.wait(0.5)
	end
	if not L:check("B1 ReplicatedStorage.HAC.Leaderboard exists", lbFolder() ~= nil) then
		return finish(L)
	end
	local lb = dbg(L, "leaderboard", nil, nil, true) -- Studio-only: refresh the feed now (E5)
	if missingCmd(lb) then
		task.wait(5.5)
	end
	for _, pl in Players:GetPlayers() do
		local p = profileOf(L, pl)
		if p then
			checkEntry(L, pl, p)
		end
	end
	L:check("B1 one entry per player", #lbFolder():GetChildren() == #Players:GetPlayers(), #lbFolder():GetChildren())

	L:section("B2 spending coins does not lower LifetimeCoins (server Request BuyEgg)")
	freeShelf(L, 4)
	if L.M.Shop and earnTo(L, 200) then
		task.wait(5.5)
		local e = lbEntry(L.player.UserId)
		local before = e and e:GetAttribute("LifetimeCoins")
		local c0 = coins(profile(L))
		local r = buy(L, CHEAP, nil)
		task.wait(5.5)
		local after = e and e:GetAttribute("LifetimeCoins")
		L:check(`B2 BuyEgg ok (wallet {c0} before)`, r.ok, r.err)
		L:check(`B2 LifetimeCoins {before} -> {after} (never lower)`, type(before) == "number" and type(after) == "number" and after >= before)
	end

	L:section("B3 Mayor removed from the world, plaza present")
	local world = workspace:FindFirstChild("HAC_World")
	local mayorBits = {}
	for _, d in (world and world:GetDescendants()) or {} do
		if string.find(string.lower(d.Name), "mayor", 1, true) or d:GetAttribute("IsMayor") ~= nil then
			table.insert(mayorBits, d:GetFullName())
		end
	end
	L:check("B3 nothing named Mayor (or IsMayor) in HAC_World", #mayorBits == 0, table.concat(mayorBits, ", ", 1, math.min(#mayorBits, 5)))
	local plaza = world and world:FindFirstChild("Plaza")
	L:check("B3 Workspace.HAC_World.Plaza exists", plaza ~= nil)
	if plaza then
		local kids = {}
		for _, c in plaza:GetChildren() do
			table.insert(kids, c.Name)
		end
		table.sort(kids)
		L:line("Plaza children: " .. table.concat(kids, ", "))
		local boards = 0
		for _, d in plaza:GetDescendants() do
			if string.find(d.Name, "Board", 1, true) and (d:IsA("Model") or d:IsA("BasePart")) and d.Parent and not string.find(d.Parent.Name, "Board", 1, true) then
				boards += 1
			end
		end
		if boards == 2 then
			L:line("INFO two Board objects in the plaza")
		else
			warnL(L, `B3 expected two boards in the plaza (objects named *Board*: a GUESS at E5's names); found {boards}`)
		end
	end
	L:line("Board rows, local highlight and the empty state are client-drawn: CLIENT_BOARDS.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.fullPlot
function QA.fullPlot(): string
	local L = newLog("QA_Economy.fullPlot")
	L:section("PF 64 placed buildings on the own plot (grant storage, Studio-only; server Requests Place)")
	local p = profile(L)
	for _, it in p.plot.items do
		req(L, "Store", { x = it.x, z = it.z }, true)
	end
	for _, d in p.plot.decor or {} do
		req(L, "Store", { x = d.x, z = d.z }, true)
	end
	p = profile(L)
	local need = { cozy_cottage = math.max(0, 32 - (p.storage.cozy_cottage or 0)), oak_tree = math.max(0, 32 - (p.storage.oak_tree or 0)) }
	dbg(L, "grant", { storage = need })
	local fails = 0
	for x = 0, 7 do
		for z = 0, 7 do
			local id = if (x + z) % 2 == 0 then "cozy_cottage" else "oak_tree"
			local r = req(L, "Place", { kind = "building", id = id, x = x, z = z, r = 0 }, true)
			if not r.ok then
				fails += 1
			end
		end
	end
	p = profile(L)
	L:check("PF 64 buildings placed (checkerboard cottage / oak)", #p.plot.items == 64, `{#p.plot.items} placed, {fails} refused`)
	local rate = L.M.Buildings and expectedRate(L.M, p.plot.items) or 0
	L:line(`income {rate}/min -> one coin pop per building per {L.M.Tuning and L.M.Tuning.INCOME_TICK_SECONDS or 5} s tick`)
	local c = Lib.census(L:plot())
	L:line(`own plot census: {Lib.json(c)}`)
	L:line(`HAC_World census: {Lib.json(Lib.census(workspace:FindFirstChild("HAC_World")))}`)
	L:line("Now run QA.CLIENT_PERF on the client (reduced motion off, then on).")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.twoClient
-- Run on the SERVER of a multiplayer test (StudioTestService:ExecuteMultiplayerTestAsync(2, ...)); players -1 and -2.
-- opts.buyAs = 1 | 2: that player buys a Green egg (server Request; earns first with the SIMULATED clock if needed)
-- opts.kick = 2: kicks player 2 (real PlayerRemoving) and checks the leaderboard entry and Visit target are gone
function QA.twoClient(opts: any?): string
	opts = opts or {}
	local L = newLog("QA_Economy.twoClient")
	local M = L.M
	local ps = Players:GetPlayers()
	table.sort(ps, function(a, b)
		return a.UserId > b.UserId -- -1 first, then -2
	end)
	L:check("TC two players in the server (two real clients)", #ps >= 2, #ps)
	if #ps < 2 then
		return finish(L)
	end
	L:section("TC1 state per player and what each client must show")
	local lineups = {}
	local rows = {}
	for i, pl in ps do
		local p = profileOf(L, pl)
		local plotN
		for _, plot in workspace.HAC_World.Plots:GetChildren() do
			if plot:GetAttribute("OwnerUserId") == pl.UserId then
				plotN = plot:GetAttribute("PlotNumber")
			end
		end
		local view = M.Shop and p and M.Shop.view(p, Lib.now(), M.Tuning)
		local lu = view and (function()
			local t = {}
			for _, o in view.offers do
				table.insert(t, `{o.family}:{o.state}:{o.left}/{o.stock}@{o.price}`)
			end
			return table.concat(t, " ")
		end)() or "?"
		lineups[i] = view and view.window
		local score = (M.Joy and p) and M.Joy.compute(p.plot.items).total or -1
		table.insert(rows, { name = pl.DisplayName, charm = score, life = lifetime(p) })
		L:line(`P{i} {pl.Name} id {pl.UserId}: Plot {plotN}, coins {coins(p)}, lifetime {lifetime(p)}, City Charm {score}`)
		L:line(`  EXPECT CLIENT_SHOP on P{i}: LINEUP window={view and view.window} {lu}`)
		local other = if i == 1 then ps[2] else ps[1]
		L:line(`  EXPECT CLIENT_VISIT on P{i}: rows "Shop", "Plaza", "Plot <n> · {other.DisplayName}"; no "Mayor"`)
	end
	L:check("TC1 both players are in the same shop window (same lineup everywhere)", lineups[1] == lineups[2], Lib.json(lineups))
	table.sort(rows, function(a, b)
		return a.charm > b.charm
	end)
	L:line(`EXPECT board "City Charm": 1. {rows[1].name} {rows[1].charm}  2. {rows[2].name} {rows[2].charm} (local row highlighted on each client)`)
	table.sort(rows, function(a, b)
		return a.life > b.life
	end)
	L:line(`EXPECT board "Coins Earned": 1. {rows[1].name} {rows[1].life}  2. {rows[2].name} {rows[2].life}`)

	L:section("TC2 leaderboard entries")
	task.wait(5.5)
	for _, pl in ps do
		local p = profileOf(L, pl)
		if p then
			checkEntry(L, pl, p)
		end
	end

	if opts.buyAs then
		L:section(`TC3 P{opts.buyAs} buys a Green egg (server Request on a real client's player)`)
		local pl = ps[opts.buyAs]
		local saved = L.player
		L.player = pl
		freeShelf(L, 4)
		if earnTo(L, 200) then
			task.wait(5.5)
			local e = lbEntry(pl.UserId)
			local before = e and e:GetAttribute("LifetimeCoins")
			local r = buy(L, CHEAP, "qa-tc-" .. os.time())
			task.wait(5.5)
			L:check("TC3 bought", r.ok, r.err)
			L:check("TC3 LifetimeCoins not lowered by spending (rank on the other client unchanged by it)",
				e and type(before) == "number" and e:GetAttribute("LifetimeCoins") >= before)
		end
		L.player = saved
	end

	if opts.kick == 2 then
		L:section("TC4 P2 leaves (server Kick = real PlayerRemoving)")
		local pl = ps[2]
		local uid = pl.UserId
		pl:Kick("QA: leave test")
		task.wait(6)
		L:check("TC4 leaderboard entry removed", lbEntry(uid) == nil)
		L:line("EXPECT on P1: Visit list shows only Shop, Plaza and the empty-state line; boards show P1 alone with \"Just you so far\".")
	end
	L:line("")
	L:line("Run on EACH client: QA.CLIENT_SHOP (compare LINEUP lines), QA.CLIENT_BOARDS, QA.CLIENT_VISIT, QA.CLIENT_WALLET.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.all
function QA.all(): string
	local out = {}
	for _, name in { "pure", "fresh", "income", "shop", "dupes", "saves", "leaderboard" } do
		local ok, res = pcall(QA[name])
		table.insert(out, if ok then res else `QA.{name} CRASHED: {res}`)
	end
	return table.concat(out, "\n\n")
end

---------------------------------------------------------------------------------------------- CLIENT snippets
-- Each returns a text log; `CONFIG` lines at the top are meant to be edited before pasting.
-- Client hooks: Players.LocalPlayer.HAC_ClientDebug ("state", "preview"; "prompts" = Prompts.debugInfo() is a GUESS for E4).

QA.CLIENT_PROMPTS = [==[
-- QA_Economy CLIENT_PROMPTS (client context). Compact prompts by distance in a simulated phone frame.
-- CONFIG
local ORIENT = "landscape"          -- "landscape" (844x390) | "portrait" (390x844) | "none" (Studio window)
local TARGET = "cradle1"            -- "cradle1" | "cradle2" | "cradle3" | "shop" | "board"
local DIST = 8                      -- one distance (stay there for a capture) or "all" = 4, 8, 12, 16, 20, 30 (numbers only)
-- Captures: run once per distance with DIST = n, then screen_capture. A SEQUENCE OF CAPTURES, NOT A VIDEO.
local RANGE, FADE, MAXW, MAXH, MINTAP = 16, 20, 120, 52, 48
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local frames = { landscape = Vector2.new(844, 390), portrait = Vector2.new(390, 844) }
if hook then pcall(function() hook:Invoke("preview", frames[ORIENT]) end) end
add("simulated phone frame: " .. ORIENT .. " (UI.setPreview; NOT a device; the 3D viewport stays the Studio window)")
local world = workspace:WaitForChild("HAC_World")
local function own()
	for _, p in world.Plots:GetChildren() do if p:GetAttribute("OwnerUserId") == me.UserId then return p end end
end
local function targetPos()
	if string.sub(TARGET, 1, 6) == "cradle" then
		local p = own(); local c = p and p:FindFirstChild("Cradles") and p.Cradles:FindFirstChild("Cradle" .. string.sub(TARGET, 7))
		local base = c and (c.PrimaryPart or c:FindFirstChild("Base") or c:FindFirstChildWhichIsA("BasePart", true))
		local fl = p and p:FindFirstChild("Floor")
		local dir = fl and fl.CFrame:VectorToWorldSpace(Vector3.new(0, 0, 1)) or Vector3.new(0, 0, 1) -- porch side
		return base and base.Position, dir
	end
	local root = if TARGET == "shop" then world:FindFirstChild("Shop") else world:FindFirstChild("Plaza")
	local part = root and (root:FindFirstChild("Counter", true) or root:FindFirstChild("Board", true) or root:FindFirstChildWhichIsA("BasePart", true))
	if part and part:IsA("Model") then part = part.PrimaryPart or part:FindFirstChildWhichIsA("BasePart", true) end
	-- shop at the west end (approach from the east), plaza at the east end (approach from the west)
	return part and part.Position, if TARGET == "shop" then Vector3.new(1, 0, 0) else Vector3.new(-1, 0, 0)
end
local function rectsOverlap(a, as, b, bs)
	return a.X < b.X + bs.X and b.X < a.X + as.X and a.Y < b.Y + bs.Y and b.Y < a.Y + as.Y
end
-- prompt GUIs: Prompts.debugInfo() through the hook if E4 added it, else every visible Gui named *Prompt*
-- prompt rects: Prompts.debugInfo() through HAC_ClientDebug "promptInfo" (E4) when present (entries {id, kind, dist,
-- shown, interactive, alpha, drawn {x,y,w,h}, button {w,h}}), else every visible Gui named *Prompt*
local function readPrompts()
	local info
	if hook then local ok, r = pcall(function() return hook:Invoke("promptInfo") end); if ok and type(r) == "table" then info = r end end
	local list = {}
	if info and type(info.entries) == "table" then
		for _, e in info.entries do
			if e.shown and (e.alpha == nil or e.alpha > 0.01) and type(e.drawn) == "table" then
				local d = e.drawn
				local b = if type(e.button) == "table" then Vector2.new(e.button.w, e.button.h) else nil
				table.insert(list, { name = tostring(e.id) .. " (" .. tostring(e.kind) .. string.format(", %.1f studs)", tonumber(e.dist) or -1),
					pos = Vector2.new(d.x, d.y), size = b or Vector2.new(d.w, d.h), rect = Vector2.new(d.w, d.h), button = b ~= nil })
			end
		end
		return info, list
	end
	for _, root in { me.PlayerGui, workspace } do
		for _, d in root:GetDescendants() do
			if d:IsA("GuiObject") and string.find(d.Name, "Prompt") and d.Visible then
				local lc = d:FindFirstAncestorWhichIsA("LayerCollector")
				if lc and lc.Enabled then
					table.insert(list, { name = d:GetFullName(), pos = d.AbsolutePosition, size = d.AbsoluteSize, rect = d.AbsoluteSize,
						button = d:IsA("GuiButton") or d:FindFirstChildWhichIsA("GuiButton", true) ~= nil })
				end
			end
		end
	end
	return info, list
end
local hudRects = {}
for _, g in me.PlayerGui:GetChildren() do
	if g:IsA("ScreenGui") and g.Enabled and not string.find(g.Name, "Prompt") then
		for _, b in g:GetDescendants() do
			if b:IsA("GuiButton") and b.Visible and b.AbsoluteSize.X > 0 then table.insert(hudRects, { b:GetFullName(), b.AbsolutePosition, b.AbsoluteSize }) end
		end
	end
end
local pos, dir = targetPos()
if not pos then return "CLIENT_PROMPTS: target " .. TARGET .. " not found" end
local hrp = me.Character and me.Character:FindFirstChild("HumanoidRootPart")
if not hrp then return "CLIENT_PROMPTS: no character" end
local cam = workspace.CurrentCamera
local dists = if DIST == "all" then { 4, 8, 12, 16, 20, 30 } else { DIST }
for _, d in dists do
	local at = pos + Vector3.new(dir.X, 0, dir.Z).Unit * d
	hrp.CFrame = CFrame.lookAt(Vector3.new(at.X, pos.Y + 3, at.Z), Vector3.new(pos.X, pos.Y + 3, pos.Z))
	task.wait(0.8) -- fade
	local info, list = readPrompts()
	local buttons, big, covers, overHud = 0, {}, {}, {}
	local eggPt, onScreen = cam:WorldToViewportPoint(pos + Vector3.new(0, 2, 0))
	for _, e in list do
		if e.button then buttons += 1 end
		if e.button and (e.size.X > MAXW or e.size.Y > MAXH or e.size.Y < MINTAP) then table.insert(big, string.format("%s %.0fx%.0f", e.name, e.size.X, e.size.Y)) end
		if onScreen and eggPt.X >= e.pos.X and eggPt.X <= e.pos.X + e.rect.X and eggPt.Y >= e.pos.Y and eggPt.Y <= e.pos.Y + e.rect.Y then table.insert(covers, e.name) end
		for _, h in hudRects do if rectsOverlap(e.pos, e.rect, h[2], h[3]) then table.insert(overHud, e.name .. " / " .. h[1]) end end
	end
	add(string.format("d=%d %s: %d prompts shown, %d with an action button (source: %s)", d, ORIENT, #list, buttons,
		if info then "Prompts.debugInfo" else "GUI scan"))
	for _, e in list do add(string.format("   %s at (%.0f,%.0f) drawn %.0fx%.0f%s", e.name, e.pos.X, e.pos.Y, e.rect.X, e.rect.Y,
		if e.button then string.format(", button %.0fx%.0f", e.size.X, e.size.Y) else "")) end
	if d <= RANGE then check(string.format("d=%d visible within %d studs", d, RANGE), #list > 0) end
	if d >= FADE then check(string.format("d=%d hidden beyond %d studs", d, FADE), #list == 0, #list) end
	check(string.format("d=%d at most ONE action button (nearest only)", d), buttons <= 1, buttons)
	check(string.format("d=%d button within %dx%d, tap >= %d", d, MAXW, MAXH, MINTAP), #big == 0, table.concat(big, "; "))
	check(string.format("d=%d prompt does not cover the egg / target", d), #covers == 0, table.concat(covers, "; "))
	check(string.format("d=%d prompt does not overlap HUD buttons", d), #overHud == 0, table.concat(overHud, "; "))
end
add("NOTE size limits are for 844x390; the simulated frame scales the GUI roots, world billboards use the Studio viewport. Reset: preview nil.")
return string.format("CLIENT_PROMPTS %s %s passed=%d failed=%d\n", ORIENT, TARGET, pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_SHOP = [==[
-- QA_Economy CLIENT_SHOP (client context). Shop state from the client's own publicState + the shop panel on screen.
-- CONFIG
local STEP = "check" -- "check" | "targets" (lists Buy buttons for REAL clicks with user_mouse_input)
local Players = game:GetService("Players")
local HttpService = game:GetService("HttpService")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local st = hook and hook:Invoke("state")
local shop = st and st.shop
-- the panel: any enabled ScreenGui / Frame whose name contains "Shop" (GUESS: ShopPanel)
local panel
for _, d in me.PlayerGui:GetDescendants() do
	if (d:IsA("ScreenGui") and d.Enabled or d:IsA("Frame") and d.Visible) and string.find(d.Name, "Shop") then panel = panel or d end
end
local inset = game:GetService("GuiService"):GetGuiInset()
if STEP == "targets" then
	for _, d in (panel and panel:GetDescendants()) or {} do
		if d:IsA("GuiButton") and d.Visible then
			local c = d.AbsolutePosition + d.AbsoluteSize / 2 + inset
			local t = d:IsA("TextButton") and d.Text or (d:FindFirstChildWhichIsA("TextLabel", true) and d:FindFirstChildWhichIsA("TextLabel", true).Text) or ""
			add(string.format("REAL CLICK TARGET %s \"%s\" at (%.0f, %.0f) active=%s", d:GetFullName(), t, c.X, c.Y, tostring(d.Active)))
		end
	end
	return #out > 0 and table.concat(out, "\n") or "no shop panel open (walk to the shop and use the Shop prompt)"
end
check("client state has shop view", shop ~= nil and shop.offers ~= nil)
if shop then
	local parts = {}
	for _, o in shop.offers do table.insert(parts, string.format("%s:%s:%d/%d@%d", o.family, o.state or "?", o.left or -1, o.stock or -1, o.price or -1)) end
	add("LINEUP window=" .. tostring(shop.window) .. " " .. table.concat(parts, " "))
	local left = (shop.endsAt or 0) - workspace:GetServerTimeNow()
	check(string.format("refresh countdown %.0f s in (0, 300]", left), left > 0 and left <= 300, left)
	add(string.format("wallet %s, lifetime %s", tostring(st.coins), tostring(st.lifetimeCoins)))
end
if panel then
	add("panel: " .. panel:GetFullName())
	local okI, inf = pcall(function() return hook and hook:Invoke("shopInfo") end) -- ShopPanel.debugInfo() (E4)
	if okI and inf then add("ShopPanel.debugInfo: " .. HttpService:JSONEncode(inf)) end
	local texts = {}
	for _, d in panel:GetDescendants() do
		if (d:IsA("TextLabel") or d:IsA("TextButton")) and d.Visible and d.Text ~= "" then table.insert(texts, d.Text) end
	end
	add("panel texts: " .. table.concat(texts, " | "))
	local joined = table.concat(texts, " ")
	for _, o in (shop and shop.offers) or {} do
		if o.state == "sold_out" then check(o.family .. " row says Sold out", string.find(joined, "Sold out") ~= nil) end
		if o.state == "not_this_time" then check(o.family .. " row says Out for now", string.find(joined, "Out for now") ~= nil) end
		if o.state == "in_stock" then check(o.family .. " row shows price " .. o.price, string.find(joined, tostring(o.price)) ~= nil) end
	end
	local mm = string.match(joined, "(%d+:%d%d)")
	add("countdown text: " .. tostring(mm))
	for _, w in { "Robux", "R$", "Mayor" } do check("no \"" .. w .. "\" in the panel", not string.find(joined, w, 1, true)) end
else
	add("panel not open: only the state part ran")
end
return string.format("CLIENT_SHOP passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_WALLET = [==[
-- QA_Economy CLIENT_WALLET (client context). Coins HUD chip and coin pops for WATCH seconds.
-- CONFIG
local WATCH = 12
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local st = hook and hook:Invoke("state")
check("state has coins + income", st and type(st.coins) == "number" and st.income ~= nil)
local function fmt(n) local s = tostring(math.floor(n)); local r = s:reverse():gsub("(%d%d%d)", "%1,"):reverse(); return (r:gsub("^,", "")) end
local labels = {}
for _, d in me.PlayerGui:GetDescendants() do
	if d:IsA("TextLabel") and d.Visible and d.Text ~= "" and (string.find(d:GetFullName(), "Coin") or string.find(d.Text, "/min")) then
		table.insert(labels, d:GetFullName() .. " = \"" .. d.Text .. "\"")
	end
end
local okW, w = pcall(function() return hook and hook:Invoke("wallet") end) -- E4: {text, rate, coins, pops}
if okW and type(w) == "table" then
	add(string.format("wallet chip (hook): text %s, rate %s, state coins %s", tostring(w.text), tostring(w.rate), tostring(w.coins)))
	if w.text then table.insert(labels, "chip = \"" .. tostring(w.text) .. "\"") end
	if w.rate then table.insert(labels, "rate = \"" .. tostring(w.rate) .. "\"") end
end
add("coin labels: " .. table.concat(labels, " | "))
if st then
	local s = table.concat(labels, " ")
	check("wallet number shown (" .. fmt(st.coins) .. ")", string.find(s, fmt(st.coins), 1, true) or string.find(s, tostring(st.coins), 1, true))
	check("+n/min shown (" .. tostring(st.income and st.income.perMinute) .. ")", st.income and string.find(s, "+" .. tostring(math.floor(st.income.perMinute)), 1, true))
end
local pops, rm = 0, st and st.settings and st.settings.reducedMotion
local conns = {}
for _, root in { me.PlayerGui, workspace } do
	table.insert(conns, root.DescendantAdded:Connect(function(d)
		if string.find(d.Name, "CoinPop") or string.find(d.Name, "Pop") and string.find(d:GetFullName(), "Coin") then pops += 1 end
	end))
end
local c0 = st and st.coins
task.wait(WATCH)
for _, c in conns do c:Disconnect() end
local st2 = hook and hook:Invoke("state")
add(string.format("over %d s: coin pops %d, wallet %s -> %s, reducedMotion %s", WATCH, pops, tostring(c0), tostring(st2 and st2.coins), tostring(rm)))
if rm then check("reduced motion: no coin pops", pops == 0, pops) else check("coin pops appear on ticks", pops > 0, pops) end
check("wallet number still updates", st2 and c0 and st2.coins >= c0)
return string.format("CLIENT_WALLET passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_BOARDS = [==[
-- QA_Economy CLIENT_BOARDS (client context). Leaderboard plaza rows as this client draws them.
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local plaza = workspace:FindFirstChild("HAC_World") and workspace.HAC_World:FindFirstChild("Plaza")
check("Plaza exists", plaza ~= nil)
-- board GUIs: SurfaceGuis under the plaza, or in PlayerGui adorned to a plaza part
local guis = {}
local roots = { me.PlayerGui }
if plaza then table.insert(roots, plaza) end
for _, root in roots do
	for _, d in root:GetDescendants() do
		if d:IsA("SurfaceGui") and (root == plaza or (d.Adornee and plaza and d.Adornee:IsDescendantOf(plaza))) then table.insert(guis, d) end
	end
end
add("board GUIs: " .. #guis)
local titles, all = {}, {}
for _, g in guis do
	local texts = {}
	for _, d in g:GetDescendants() do
		if d:IsA("TextLabel") and d.Visible and d.Text ~= "" then
			table.insert(texts, d.Text)
			if string.find(d.Text, me.DisplayName, 1, true) then
				local row = d.Parent
				add(string.format("local row in %s: %s bg %s attr Local=%s", g:GetFullName(), d.Text, row and row:IsA("GuiObject") and tostring(row.BackgroundColor3) or "?", tostring(row and row:GetAttribute("Local"))))
			end
		end
	end
	add(g:GetFullName() .. ": " .. table.concat(texts, " | "))
	local j = table.concat(texts, " ")
	if string.find(j, "City Charm") then titles.charm = true end
	if string.find(j, "Coins Earned") then titles.coins = true end
	table.insert(all, j)
end
local joined = table.concat(all, " ")
check("board \"City Charm\"", titles.charm)
check("board \"Coins Earned\"", titles.coins)
check("local player listed", string.find(joined, me.DisplayName, 1, true) ~= nil)
if #Players:GetPlayers() == 1 then check("alone: empty-state line \"Just you so far\"", string.find(joined, "Just you so far", 1, true) ~= nil) end
check("no Mayor on the boards", not string.find(joined, "Mayor", 1, true))
return string.format("CLIENT_BOARDS passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_VISIT = [==[
-- QA_Economy CLIENT_VISIT (client context). Visit list rows with the list OPEN (open it by a real click first:
-- QA_Neighborhood.CLIENT_WAYFINDING STEP = "targets" lists the Visit button).
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local texts = {}
for _, d in me.PlayerGui:GetDescendants() do
	if (d:IsA("TextLabel") or d:IsA("TextButton")) and d.Text ~= "" and string.find(d:GetFullName(), "Visit") then
		local vis, a = true, d
		while a and a ~= me.PlayerGui do if a:IsA("GuiObject") and not a.Visible then vis = false break end; a = a.Parent end
		if vis then table.insert(texts, d.Text) end
	end
end
local joined = table.concat(texts, " | ")
add("Visit list texts: " .. joined)
check("\"Shop\" entry", string.find(joined, "Shop", 1, true) ~= nil)
check("\"Plaza\" entry", string.find(joined, "Plaza", 1, true) ~= nil)
check("no Mayor", not string.find(joined, "Mayor", 1, true))
local others = 0
for _, p in Players:GetPlayers() do
	if p ~= me then
		others += 1
		check("row for " .. p.DisplayName .. " (\"Plot n · Name\")", string.find(joined, "· " .. p.DisplayName, 1, true) ~= nil)
	end
end
if others == 0 then check("alone: empty state \"No neighbours yet\"", string.find(joined, "No neighbours yet", 1, true) ~= nil) end
return string.format("CLIENT_VISIT passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_PERF = [==[
-- QA_Economy CLIENT_PERF (client context). Frame time and instance counts while coin pops run (run after QA.fullPlot).
-- CONFIG
local SECONDS = 10
local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local dts, pops, peak = {}, 0, 0
local conn = RunService.RenderStepped:Connect(function(dt) table.insert(dts, dt * 1000) end)
local live = 0
local c2 = workspace.DescendantAdded:Connect(function(d) if string.find(d.Name, "Pop") then pops += 1 end end)
local c3 = me.PlayerGui.DescendantAdded:Connect(function(d) if string.find(d.Name, "Pop") then pops += 1 end end)
local t0 = os.clock()
while os.clock() - t0 < SECONDS do
	task.wait(0.25)
	local n = 0
	local roots = { me.PlayerGui }
	if workspace:FindFirstChild("HAC_ClientFX") then table.insert(roots, workspace.HAC_ClientFX) end
	for _, root in roots do
		for _, d in root:GetDescendants() do if string.find(d.Name, "Pop") then n += 1 end end
	end
	peak = math.max(peak, n)
end
conn:Disconnect(); c2:Disconnect(); c3:Disconnect()
table.sort(dts)
local function pct(p) return dts[math.max(1, math.floor(#dts * p))] or 0 end
local function count(r) return r and #r:GetDescendants() or 0 end
return string.format("CLIENT_PERF %d s: frames %d, median %.2f ms, p95 %.2f, worst %.2f; pops created %d, peak live %d; "
	.. "instances workspace %d, HAC_World %d, HAC_ClientFX %d, PlayerGui %d",
	SECONDS, #dts, pct(0.5), pct(0.95), dts[#dts] or 0, pops, peak, count(workspace), count(workspace:FindFirstChild("HAC_World")),
	count(workspace:FindFirstChild("HAC_ClientFX")), count(me.PlayerGui))
]==]

return QA
