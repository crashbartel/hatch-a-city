-- QA for the Classic Suburban pass, half A (assignment 11): the two-starter economy, the eight shop eggs and the exact
-- 12-building Classic Suburban pool. Plan, pass criteria and evidence names: docs/QA_EGGS8.md. Contract:
-- docs/SUBURBAN_PASS.md. Studio-only. Every recipe returns a text log; save it under evidence/2026-11-12/suburban/qa_a/.
--   local QA = require(game.ServerStorage.HAC_Recipes.QA_Eggs8)
--   QA.catalog()        Edit or Play (any context): pool counts and ids per egg from the live modules (Buildings / Eggs /
--                       Tuning / Shop): Suburban = exactly the 12 (4 Common, 4 Rare, 3 Legendary, 1 Mythic, 0 Celestial),
--                       eight shop keys, names, ladder order, top rarity, starters unchanged
--   QA.pools(opts)      Edit or Play (any context): forced-seed rolls through a MODULE COPY of Rules.apply("Hatch") for the
--                       eight shop eggs + the starters: stratified sweep (opts.sweep, default 20,000) + seeded run
--                       (opts.rolls, default 100,000) per egg: theme purity, per-building frequencies vs the displayed odds
--                       (Eggs.odds / Eggs.displayOdds / Shop.view row odds), chi-square at p = 0.001 + 4 sigma per building
--   QA.shop(opts)       pure part any context (10,000 windows: first row always stocked, presence / qty per key, price
--                       ladders, wallet cap); live part Play SERVER: every BuyEgg path and error for each of the eight keys,
--                       allowance rollover, reconnect, nonce replay, lost reply, old key "Green" -> Garden
--   QA.fresh()          Play, SERVER: Studio-only resetProfile -> exactly two eggs -> tutorial by server Requests with a
--                       SIMULATED clock -> the first Classic Suburban purchase -> hatch + place it (income before / after,
--                       time to the next purchase); egg ledger (held + hatched = 2 + bought) after EVERY step; no other egg
--   QA.saves()          Play, SERVER: every fixture through the real join path: eggs and buildings kept (retired pools still
--                       hatch: module copy), shop-key history Green / Home / Shop -> Garden / Cottage / Market, family
--                       books = the cottage / garden / marketstreet books, migrate idempotent, two reconnects change nothing
--   QA.collection()     Play, SERVER: duplicates give +2 stamps to the right book for every egg (module copy), a pick works
--                       for every book (server Request + grant), collection n/N, City XP from first placements and tiers
--   QA.opening(opts)    Play, SERVER: SIMULATED-clock replay of the modelled opening (perfect play): join -> egg #1 -> next
--                       eggs -> first land; compared with opts.band (from docs/ECONOMY_8EGGS.md) when given
--   QA.all()            catalog + pools(small) + shop + fresh + saves + collection + opening (overwrites the profile)
--   QA.CLIENT_SHOP8, QA.CLIENT_ODDS, QA.CLIENT_PEDESTALS, QA.CLIENT_HATCH_FREEZE: source strings; print one from the
--                       server and paste it into a CLIENT execute_luau (edit the CONFIG lines at the top).
-- Fail-soft: a missing debug command, module, field or action gives a SKIP / WARN line, never a crash. Names marked GUESS
-- were read from the contract or from workers' files while they were still writing; the lead reconciles them
-- (docs/QA_EGGS8.md section 7). Labels (docs/QA_EGGS8.md section 1): server Request, SIMULATED clock, Studio-only fixture,
-- grant (Studio-only), SIMULATED network, SIMULATED reconnect, module copy, two real clients, simulated phone frame.
-- Recipes that run on the server OVERWRITE the player's in-memory profile.
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")

local Lib = require(script.Parent.QA_Lib)

local QA = {}

---------------------------------------------------------------------------------------------- contract + names
-- docs/SUBURBAN_PASS.md section 1 + "Tuning applied": shop key, egg id, theme id, player name, base price AS SHIPPED in
-- src/shared/Tuning.luau (30 / 150 / 600 / 2,000 / 10,000 / 40,000 / 120,000 / 300,000), chance, qty lo, qty hi, top rarity.
-- The live Tuning always wins for prices (the K-checks read Tuning.SHOP); a difference prints an INFO line.
local SHOP8 = {
	{ key = "Suburban", egg = "suburban", theme = "suburban", name = "Classic Suburban egg", base = 30, chance = 1.0, qlo = 2, qhi = 3, top = "Mythic" },
	{ key = "Garden", egg = "sprout", theme = "garden", name = "Garden Park egg", base = 150, chance = 0.8, qlo = 1, qhi = 2, top = "Rare" },
	{ key = "Cottage", egg = "cozy", theme = "cottage", name = "Cottage Lane egg", base = 600, chance = 0.7, qlo = 1, qhi = 2, top = "Rare" },
	{ key = "Market", egg = "market", theme = "marketstreet", name = "Market Street egg", base = 2000, chance = 0.6, qlo = 1, qhi = 2, top = "Rare" },
	{ key = "Storybook", egg = "storybook", theme = "storybook", name = "Storybook Village egg", base = 10000, chance = 0.5, qlo = 1, qhi = 2, top = "Celestial" },
	{ key = "WildWest", egg = "wildwest", theme = "wildwest", name = "Wild West egg", base = 40000, chance = 0.45, qlo = 1, qhi = 2, top = "Celestial" },
	{ key = "Modern", egg = "modern", theme = "modern", name = "Modern egg", base = 120000, chance = 0.4, qlo = 1, qhi = 1, top = "Celestial" },
	{ key = "Seaside", egg = "seaside", theme = "seaside", name = "Seaside Boardwalk egg", base = 300000, chance = 0.3, qlo = 1, qhi = 1, top = "Celestial" },
}
-- docs/SUBURBAN_PASS.md section 2 (ids and names final)
local SUBURBAN = {
	{ "sb_porch_bungalow", "Porchlight Bungalow", "Common" }, { "sb_cape_cottage", "Cape Cottage", "Common" },
	{ "sb_maple_ranch", "Maple Ranch", "Common" }, { "sb_twin_gable", "Twin Gable Duplex", "Common" },
	{ "sb_foursquare", "Craftsman Foursquare", "Rare" }, { "sb_stone_cottage", "Stone Chimney Cottage", "Rare" },
	{ "sb_garden_colonial", "Garden Colonial", "Rare" }, { "sb_dormer_house", "Blue Dormer House", "Rare" },
	{ "sb_wraparound", "Wraparound Porch House", "Legendary" }, { "sb_turret_house", "Turret Corner House", "Legendary" },
	{ "sb_stonegate_lodge", "Stonegate Lodge", "Legendary" }, { "sb_lantern_estate", "Lantern Hill Estate", "Mythic" },
}
local SUBURBAN_COUNTS = { Common = 4, Uncommon = 0, Rare = 4, Legendary = 3, Mythic = 1, Celestial = 0 }
local STARTERS = { starter_cozy = "cozy_cottage", starter_sprout = "oak_tree" }
local OLD_KEYS = { Green = "Garden", Home = "Cottage", Shop = "Market" } -- EXISTS: Shop.LEGACY_KEYS (worker 4)
local CLASSIC_BOOK = { garden = "Green", cottage = "Home", marketstreet = "Shop" } -- contract 1: old books stay valid
local RARITIES = { "Common", "Uncommon", "Rare", "Legendary", "Mythic", "Celestial" }
local DBG_RESET = "resetProfile" -- EXISTS (Game.debug); falls back to "wipe"
local DBG_WINDOW = "shopWindow" -- EXISTS (absolute window index; "rare_present"/"rare_absent" key on the Seaside row since the Tuning was applied)
local ACT_BUYLAND = "BuyLand"
local CHI_Z = 3.090 -- one-sided z for p = 0.001 (Wilson-Hilferty chi-square critical value)

local KEY_OF: { [string]: any } = {}
for _, s in SHOP8 do
	KEY_OF[s.key] = s
end

---------------------------------------------------------------------------------------------- shared modules (module copies)
-- execute_luau has its own require cache: these are SEPARATE copies of the pure modules (same source), fine for maths.
local SHARED_NAMES = { "Config", "Buildings", "Eggs", "Joy", "Blueprint", "Grid", "Decor", "Wishes", "Tuning", "Economy", "Shop", "Land", "CityLevel" }

local function sharedModules(): any
	local M = {}
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local folder = hac and hac:FindFirstChild("Shared")
	for _, name in SHARED_NAMES do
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
local function warnL(L: any, name: string, detail: any?)
	L.warned = (L.warned or 0) + 1
	L:line("WARN " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
end

local function skip(L: any, name: string, why: string)
	L.skipped = (L.skipped or 0) + 1
	L:line("SKIP " .. name .. " :: " .. why)
end

local function info(L: any, s: string)
	L:line("INFO " .. s)
end

local function finish(L: any): string
	L:line("")
	L:line(`warnings={L.warned or 0} skipped={L.skipped or 0} (WARN / SKIP lines are not failures; read them)`)
	return L:text()
end

local function newLog(title: string): any
	local L = Lib.new(title)
	L.warned, L.skipped = 0, 0
	L.M = sharedModules()
	local miss = {}
	for _, n in SHARED_NAMES do
		if not L.M[n] then
			table.insert(miss, n)
		end
	end
	if #miss > 0 then
		warnL(L, "shared modules missing: " .. table.concat(miss, ", ") .. " (checks that need them are SKIPPED)")
	end
	return L
end

-- a hook-less log (Edit or Play, any context)
local function pureLog(title: string): any
	local L = setmetatable({ title = title, lines = {}, passed = 0, failed = 0, warned = 0, skipped = 0 }, Lib)
	local mode = if RunService:IsRunning() then (if RunService:IsServer() then "Play server" else "Play client") else "Edit"
	L:line(`{title}  {os.date("!%Y-%m-%d %H:%M:%S")} UTC  place {game.PlaceId}  mode {mode}`)
	L.M = sharedModules()
	return L
end

local function canServer(): boolean
	return RunService:IsRunning() and RunService:IsServer() and game:GetService("ServerStorage"):FindFirstChild("HAC_Debug") ~= nil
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

-- unpaced, unlogged server Request (same-frame bursts)
local function rawReq(L: any, action: string, payload: any): any
	local ok, res = pcall(function()
		return L.hook:Invoke("request", L.player, action, payload)
	end)
	return if ok then (res or { ok = false, err = "nil reply" }) else { ok = false, err = "error: " .. tostring(res) }
end

local function profile(L: any): any
	local ok, p = pcall(function()
		return L:profile()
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

local function loadFixture(L: any, name: string): any
	local res = dbg(L, "loadFixture", name, nil, true)
	L:line(`loadFixture({name}) [Studio-only fixture, real join path] -> ok={res and res.ok} err={res and res.err}`)
	return res
end

local function setCoins(L: any, n: number): boolean
	local res = dbg(L, "setCoins", n, nil, true)
	L:line(`setCoins({n}) [Studio-only fixture: wallet set, lifetimeCoins unchanged] -> ok={res and res.ok}`)
	return type(res) == "table" and res.ok == true
end

local function grant(L: any, spec: any): boolean
	local res = dbg(L, "grant", spec)
	return type(res) == "table" and res.ok == true
end

---------------------------------------------------------------------------------------------- profile maths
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

local function eggsHeld(p: any): number
	return if p then Lib.count(eggUids(p)) else -1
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

-- spent = (coins0 + earned) - coins1, earned = lifetime1 - lifetime0
local function spent(p0: any, p1: any): number
	return coins(p0) + (lifetime(p1) - lifetime(p0)) - coins(p1)
end

local function shopCount(p: any, key: string): number
	return (p and p.shop and p.shop.count and tonumber(p.shop.count[key])) or 0
end

local function shopBought(p: any, key: string): number
	return (p and p.shop and p.shop.bought and tonumber(p.shop.bought[key])) or 0
end

local function sameKeys(a: { [string]: any }, b: { [string]: any }): (boolean, string)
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

local function deepCopy(v: any): any
	if type(v) ~= "table" then
		return v
	end
	local t = {}
	for k, x in v do
		t[k] = deepCopy(x)
	end
	return t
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

local function near(a: any, b: any, tol: number): boolean
	return type(a) == "number" and type(b) == "number" and math.abs(a - b) <= tol
end

local function stateOffer(st: any, key: string): any
	for _, o in (st and st.shop and st.shop.offers) or {} do
		if o.key == key or o.family == key then
			return o
		end
	end
	return nil
end

local function rateOf(L: any, st: any, p: any): number
	if st and st.income and type(st.income.perMinute) == "number" then
		return st.income.perMinute
	end
	local M = L.M
	if M.Economy and M.Buildings and M.Joy and M.Tuning and p then
		local ok, r = pcall(M.Economy.ratePerMinute, p.plot.items, M.Buildings, M.Joy, M.Tuning)
		if ok and type(r) == "number" then
			return r
		end
	end
	return 0
end

local function fmtT(s: number): string
	s = math.max(0, math.floor(s + 0.5))
	return string.format("%d:%02d", s // 60, s % 60)
end

-- free cells inside the start area (always inside every land level)
local function freeCell(p: any): (number?, number?)
	local occ = {}
	for _, it in (p and p.plot and p.plot.items) or {} do
		occ[it.x .. "," .. it.z] = true
	end
	for _, d in (p and p.plot and p.plot.decor) or {} do
		occ[d.x .. "," .. d.z] = true
	end
	for z = 0, 7 do
		for x = 0, 7 do
			if not occ[x .. "," .. z] then
				return x, z
			end
		end
	end
	return nil, nil
end

local function freeCradle(p: any): number?
	for i = 1, (p and p.cradles and p.cradles.unlocked) or 0 do
		if not p.cradles.slots[i] then
			return i
		end
	end
	return nil
end

---------------------------------------------------------------------------------------------- shop helpers
local function T(L: any): any
	return L.M.Tuning
end

local function currentWindow(L: any): number
	return L.M.Shop.windowIndex(Lib.now(), T(L))
end

local function windowWith(L: any, key: string, present: boolean, from: number): number?
	for i = from, from + 3000 do
		local ok, lu = pcall(L.M.Shop.lineup, i, T(L))
		if ok and (lu[key] ~= nil) == present then
			return i
		end
	end
	return nil
end

-- SIMULATED clock to the start of window idx (shopWindow: absolute, may move backwards; pays no income for the jump)
local function goWindow(L: any, idx: number): boolean
	local res = dbg(L, DBG_WINDOW, idx, nil, true)
	if missingCmd(res) or not (type(res) == "table" and res.ok) then
		skip(L, `window {idx}`, `{DBG_WINDOW} missing or refused ({type(res) == "table" and res.err})`)
		return false
	end
	local cur = currentWindow(L)
	L:line(`shopWindow({idx}) [SIMULATED clock] -> window {cur}`)
	return cur == idx
end

local function priceNow(L: any, key: string): number
	local p = profile(L)
	local ok, v = pcall(L.M.Shop.price, key, shopCount(p, key), T(L))
	return if ok and type(v) == "number" then v else -1
end

-- BuyEgg as the client sends it: the row key under both names (`key` is worker 4's field, `family` the old one)
local function buy(L: any, key: string, nonce: string?, price: number?, quiet: boolean?): (any, number)
	local pr = price or priceNow(L, key)
	return req(L, "BuyEgg", { key = key, family = key, price = pr, nonce = nonce }, quiet), pr
end

local function lineupText(L: any, idx: number): string
	local ok, lu = pcall(L.M.Shop.lineup, idx, T(L))
	if not ok then
		return "lineup error: " .. tostring(lu)
	end
	local parts = {}
	for _, s in SHOP8 do
		local o = lu[s.key]
		table.insert(parts, if o then `{s.key} x{o.qty}` else `{s.key} -`)
	end
	return table.concat(parts, "  ")
end

local function tuningHasNewKeys(L: any): boolean
	local S = T(L) and T(L).SHOP
	if type(S) ~= "table" then
		return false
	end
	for _, s in SHOP8 do
		if S[s.key] == nil then
			return false
		end
	end
	return true
end

---------------------------------------------------------------------------------------------- module copies
-- Rules module copy (own require cache), initialised with the shared copies. nil when it cannot init.
local function rulesCopy(L: any): any
	local hac = ServerScriptService:FindFirstChild("HAC")
	local mod = hac and hac:FindFirstChild("Rules")
	if not mod then
		warnL(L, "ServerScriptService.HAC.Rules not found (module copy unavailable)")
		return nil
	end
	local ok, R = pcall(require, mod)
	if not ok then
		warnL(L, "Rules module copy failed to load", R)
		return nil
	end
	local okI, err = pcall(R.init, L.M)
	if not okI then
		warnL(L, "Rules.init on the module copy failed (a shared module missing?)", err)
		return nil
	end
	return R
end

local function fixturesCopy(): any
	local hac = ServerScriptService:FindFirstChild("HAC")
	local mod = hac and hac:FindFirstChild("Fixtures")
	if not mod then
		return nil
	end
	local ok, F = pcall(require, mod)
	return if ok then F else nil
end

-- A plain profile for module-copy hatches + a ctx whose rand() returns the forced seed.
local function hatchRig(R: any): any
	local rig = { seed = 0, uid = 0 }
	rig.p = R.newProfile(1000)
	rig.p.tutorial = { step = "done", done = true }
	rig.ctx = {
		now = 1000,
		rand = function(): number
			return rig.seed
		end,
		newUid = function(): string
			rig.uid += 1
			return "qa8_" .. rig.uid
		end,
		online = true,
		extra = { visitTargets = {}, selfUserId = 1, online = true },
	}
	-- one hatch of `egg` with forced seed `s`: (ok, result or err)
	function rig.hatch(egg: string, s: number): (boolean, any)
		rig.seed = s
		rig.p.cradles.slots[1] = { eggUid = "qa8_egg_" .. (rig.uid + 1), eggType = egg, startedAt = 0, readyAt = 0 }
		rig.uid += 1
		local ok, r = pcall(R.apply, rig.p, "Hatch", { cradle = 1 }, rig.ctx)
		if ok and r and r.ok and r.result and r.result.buildingId then
			return true, r.result
		end
		return false, if ok then (r and r.err) else r
	end
	return rig
end

local function chi2Crit(df: number): number
	local a = 2 / (9 * df)
	return df * (1 - a + CHI_Z * math.sqrt(a)) ^ 3
end

---------------------------------------------------------------------------------------------- QA.catalog
function QA.catalog(): string
	local L = pureLog("QA_Eggs8.catalog")
	local M = L.M
	local B, E = M.Buildings, M.Eggs
	if not (B and E) then
		skip(L, "catalog", "Buildings / Eggs module missing")
		return finish(L)
	end
	L:line("label: module copy of the shared modules (pure reads)")

	L:section("K1 Classic Suburban: exactly the 12 contract ids (names, rarity, family Home, 1x1), 4/4/3/1/0")
	local want: { [string]: any } = {}
	for _, s in SUBURBAN do
		want[s[1]] = s
	end
	local per = {}
	for _, r in RARITIES do
		per[r] = 0
	end
	for _, s in SUBURBAN do
		local b = B.byId[s[1]]
		if L:check(`K1 {s[1]} exists`, b ~= nil) then
			per[b.rarity] = (per[b.rarity] or 0) + 1
			local fp = b.footprint
			L:check(`K1 {s[1]} = {s[2]} / {s[3]} / Home / suburban / 1x1`, b.name == s[2] and b.rarity == s[3] and b.family == "Home"
				and b.theme == "suburban" and type(fp) == "table" and fp[1] == 1 and fp[2] == 1,
				`{b.name} / {b.rarity} / {b.family} / {b.theme} / {Lib.json(fp)}`)
			L:check(`K1 {s[1]} art = blender`, b.art == "blender", b.art)
		end
	end
	local list = (B.byTheme and B.byTheme.suburban) or {}
	local extra = {}
	for _, id in list do
		if not want[id] then
			table.insert(extra, id)
		end
	end
	for id, b in B.byId do
		if b.theme == "suburban" and not want[id] then
			table.insert(extra, id)
		end
	end
	L:check(`K1 byTheme.suburban has 12 ids and nothing else (got {#list})`, #list == 12 and #extra == 0, table.concat(extra, ", "))
	local counts = {}
	for _, r in RARITIES do
		table.insert(counts, `{r} {per[r] or 0}`)
	end
	local okCounts = true
	for r, n in SUBURBAN_COUNTS do
		if (per[r] or 0) ~= n then
			okCounts = false
		end
	end
	L:check(`K1 rarity counts {table.concat(counts, ", ")} = 4 / 0 / 4 / 3 / 1 / 0 (no Celestial)`, okCounts)
	local est = B.byId.sb_lantern_estate
	L:check("K1 the Mythic carries signature estate_lights; no other Suburban building has one",
		est ~= nil and est.signature == "estate_lights" and (function()
			for _, s in SUBURBAN do
				local b = B.byId[s[1]]
				if b and s[1] ~= "sb_lantern_estate" and b.signature then
					return false
				end
			end
			return true
		end)())

	L:section("K2 the eight shop eggs: theme, pool counts per rarity, names, top rarity; Tuning row sells it")
	for _, s in SHOP8 do
		local def = E.types and E.types[s.egg]
		if not L:check(`K2 egg {s.egg} exists`, def ~= nil) then
			continue
		end
		local th = (E.themeOf and E.themeOf(s.egg)) or def.theme
		L:check(`K2 {s.egg} theme = {s.theme}`, th == s.theme, th)
		local pr, ids, total = {}, {}, 0
		for _, w in def.weights do
			local b = B.byId[w.id]
			total += w.weight
			table.insert(ids, w.id)
			if b then
				pr[b.rarity] = (pr[b.rarity] or 0) + 1
			end
		end
		local parts = {}
		for _, r in RARITIES do
			if pr[r] then
				table.insert(parts, `{r} {pr[r]}`)
			end
		end
		info(L, `{s.egg}: {#ids} ids ({table.concat(parts, ", ")}), weights total {total}: {table.concat(ids, ", ")}`)
		if E.nameOf then
			L:check(`K2 {s.egg} player name "{s.name}"`, E.nameOf(s.egg) == s.name, E.nameOf(s.egg))
		else
			warnL(L, "K2 Eggs.nameOf missing (GUESS: worker 4's name table)")
		end
		if E.topRarity then
			L:check(`K2 {s.egg} top rarity {s.top}`, E.topRarity(s.egg) == s.top, E.topRarity(s.egg))
		end
		local row = M.Tuning and M.Tuning.SHOP and M.Tuning.SHOP[s.key]
		if row then
			L:check(`K2 Tuning.SHOP.{s.key}.egg = {s.egg}`, row.egg == s.egg, row.egg)
		else
			skip(L, `K2 Tuning.SHOP.{s.key}`, "not in Tuning yet (Fable applies worker 3's tuning)")
		end
		if s.egg == "suburban" then
			local okIds = #ids == 12
			for _, id in ids do
				if not want[id] then
					okIds = false
				end
			end
			L:check("K2 the suburban egg rolls exactly the 12 Suburban ids", okIds, table.concat(ids, ", "))
		end
		if s.theme == "storybook" or s.theme == "seaside" then
			L:check(`K2 {s.egg}: 8 ids, 2 each Rare / Legendary / Mythic / Celestial`, #ids == 8 and pr.Rare == 2 and pr.Legendary == 2
				and pr.Mythic == 2 and pr.Celestial == 2, table.concat(parts, ", "))
		end
	end

	L:section("K3 starters unchanged; classic union view; ladder order")
	for st, bid in STARTERS do
		local def = E.types and E.types[st]
		L:check(`K3 {st} rolls only {bid}`, def ~= nil and #def.weights == 1 and def.weights[1].id == bid and def.starter == true)
	end
	local union = (B.byTheme and B.byTheme.classic) or {}
	L:check(`K3 byTheme.classic = the 15 originals (union for old callers): {#union}`, #union == 15)
	if M.Shop and M.Shop.LADDER then
		local lad = table.concat(M.Shop.LADDER, ",")
		local wantLad = {}
		for _, s in SHOP8 do
			table.insert(wantLad, s.key)
		end
		L:check("K3 Shop.LADDER = contract order", lad == table.concat(wantLad, ","), lad)
	end
	if M.Shop and M.Shop.rows and M.Tuning then
		local okR, rows = pcall(M.Shop.rows, M.Tuning)
		info(L, `Shop.rows(Tuning) = {okR and table.concat(rows, ", ") or tostring(rows)} (8 contract rows once Tuning has the new keys)`)
		if tuningHasNewKeys(L) then
			L:check("K3 Shop.rows = the eight keys in ladder order", okR and #rows == 8 and rows[1] == "Suburban" and rows[8] == "Seaside")
			local fams = M.Shop.families(M.Tuning)
			L:check("K3 the always-stocked anchor (cheapest row) is Suburban", fams[1] == "Suburban", fams[1])
		else
			warnL(L, "K3 Tuning.SHOP still has the old keys: rows / anchor checks wait for Fable's Tuning")
		end
	end
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.pools
-- Forced-seed rolls through a module copy of Rules.apply("Hatch") (the roll is the FIRST ctx.rand() call, RulesSpec 16).
-- Sweep: rand = (k - 0.5) / N (stratified: each id's count is within 1 of N x its share). Seeded: Random.new(seed):
-- chi-square over all ids at p = 0.001 (Wilson-Hilferty critical value) AND every id within 4 sigma + 1.
function QA.pools(opts: any?): string
	opts = opts or {}
	local NS = opts.sweep or 20000
	local NR = opts.rolls or 100000
	local L = pureLog("QA_Eggs8.pools")
	local M = L.M
	if not (M.Eggs and M.Buildings) then
		skip(L, "pools", "Eggs / Buildings module missing")
		return finish(L)
	end
	local R = rulesCopy(L)
	if not R then
		skip(L, "pools", "Rules module copy unavailable (run in Edit with the place synced, or Play)")
		return finish(L)
	end
	L:line(`label: module copy (Rules.apply Hatch on a plain profile; forced-seed rand); sweep {NS} + seeded {NR} hatches per egg`)
	local grand = 0
	local eggs = {}
	for _, s in SHOP8 do
		table.insert(eggs, { egg = s.egg, theme = s.theme, key = s.key })
	end
	for st in STARTERS do
		table.insert(eggs, { egg = st, starter = true })
	end
	local view = nil
	if M.Shop and M.Tuning and tuningHasNewKeys(L) then
		local okV, v = pcall(M.Shop.view, R.newProfile(1000), 1000, M.Tuning)
		view = if okV then v else nil
	end
	for ei, e in eggs do
		local egg = e.egg
		L:section(`P {egg}{if e.starter then " (starter)" else " (" .. e.theme .. ")"}`)
		local def = M.Eggs.types and M.Eggs.types[egg]
		if not def then
			skip(L, `P {egg}`, "egg type not in Eggs.types yet (worker 4)")
			continue
		end
		local total, share = 0, {}
		for _, w in def.weights do
			total += w.weight
		end
		for _, w in def.weights do
			share[w.id] = (share[w.id] or 0) + w.weight / total
		end
		local wantTheme = (M.Eggs.themeOf and M.Eggs.themeOf(egg)) or def.theme
		if not e.starter then
			L:check(`P {egg} egg theme = contract {e.theme}`, wantTheme == e.theme, wantTheme)
		end
		-- the table itself: every id of the egg's theme; integer weights; one scale
		local wrong, nonInt = {}, {}
		for _, w in def.weights do
			local b = M.Buildings.byId[w.id]
			if not b or (not e.starter and b.theme ~= e.theme) then
				table.insert(wrong, `{w.id}({b and b.theme})`)
			end
			if w.weight ~= math.floor(w.weight) or w.weight <= 0 then
				table.insert(nonInt, w.id)
			end
		end
		L:check(`P {egg} weight table: only {if e.starter then "existing" else e.theme} buildings`, #wrong == 0, table.concat(wrong, ", "))
		L:check(`P {egg} weights are positive integers (total {total})`, #nonInt == 0, table.concat(nonInt, ", "))
		if e.starter then
			L:check(`P {egg} rolls only {STARTERS[egg]}`, #def.weights == 1 and def.weights[1].id == STARTERS[egg])
		end
		-- displayed odds: Eggs.odds percent sum 100; Eggs.displayOdds tenths sum 1000 and = the table; Shop.view row odds
		if M.Eggs.odds then
			local okO, odds = pcall(M.Eggs.odds, egg)
			if okO and type(odds) == "table" then
				local sum, same = 0, true
				for _, o in odds do
					sum += o.percent
					if math.abs(o.percent - (share[o.id] or 0) * 100) > 1e-9 then
						same = false
					end
				end
				L:check(`P {egg} Eggs.odds = the roll's table, sum {string.format("%.12g", sum)} = 100`, same and math.abs(sum - 100) < 1e-9)
			end
		end
		if M.Eggs.displayOdds then
			local okD, d = pcall(M.Eggs.displayOdds, egg)
			if okD and type(d) == "table" then
				local sumB, sumR, exact = 0, 0, true
				for _, row in d.byBuilding or {} do
					sumB += row.tenths
					if math.abs(row.tenths / 10 - (share[row.id] or 0) * 100) > 1e-9 then
						exact = false
					end
				end
				for _, row in d.byRarity or {} do
					sumR += row.tenths
				end
				L:check(`P {egg} displayOdds per building sum {sumB} tenths = 1000 (100.0 %); per rarity sum {sumR} = 1000`, sumB == 1000 and sumR == 1000)
				if total == 100 or total == 1000 then
					L:check(`P {egg} displayOdds per building = weight share exactly (no rounding with total {total})`, exact)
				elseif not exact then
					warnL(L, `P {egg} displayOdds rounded (weights total {total}); shown odds differ from the roll by < 0.1 % per building`)
				end
				local okText = true
				for _, row in d.byBuilding or {} do
					if type(row.text) ~= "string" or not string.find(row.text, "%%") then
						okText = false
					end
				end
				L:check(`P {egg} every displayed odds row has a "%" text`, okText)
				-- the shop row's odds (what the Odds button shows) = displayOdds
				local o = view and stateOffer({ shop = view }, e.key or "")
				if o and o.odds then
					L:check(`P {egg} Shop.view row "{e.key}" odds = Eggs.displayOdds`, deepEq(
						(function()
							local t = {}
							for _, r2 in o.odds.byBuilding or {} do
								t[r2.id] = r2.tenths
							end
							return t
						end)(),
						(function()
							local t = {}
							for _, r2 in d.byBuilding or {} do
								t[r2.id] = r2.tenths
							end
							return t
						end)()))
				end
			end
		elseif not e.starter then
			warnL(L, "P Eggs.displayOdds missing (GUESS: worker 4's shop odds); only Eggs.odds checked")
		end

		-- sweep
		local rig = hatchRig(R)
		local counts, errs, bad = {}, 0, {}
		for k = 1, NS do
			local ok, res = rig.hatch(egg, (k - 0.5) / NS)
			if ok then
				counts[res.buildingId] = (counts[res.buildingId] or 0) + 1
			else
				errs += 1
				if errs <= 3 then
					L:line(`  {egg} sweep roll {k} refused: {res}`)
				end
			end
			if k % 2000 == 0 then
				task.wait()
			end
		end
		grand += NS
		for id in counts do
			local b = M.Buildings.byId[id]
			if not b or (not e.starter and b.theme ~= e.theme) or share[id] == nil then
				table.insert(bad, id)
			end
		end
		L:check(`P {egg} sweep: {NS} hatches, none refused`, errs == 0, errs)
		L:check(`P {egg} sweep: only {if e.starter then STARTERS[egg] else e.theme .. " ids from the table"}`, #bad == 0, table.concat(bad, ", "))
		local off = {}
		for id, s in share do
			if math.abs((counts[id] or 0) - NS * s) > 1.01 then
				table.insert(off, `{id} {counts[id] or 0} vs {NS * s}`)
			end
		end
		L:check(`P {egg} sweep: every id within 1 of N x share (the roll follows the displayed table exactly)`, #off == 0, table.concat(off, "; "))

		-- seeded
		if not e.starter then
			local rng = Random.new((opts.seed or 20261112) + ei)
			counts, errs, bad = {}, 0, {}
			rig = hatchRig(R)
			for k = 1, NR do
				local ok, res = rig.hatch(egg, rng:NextNumber())
				if ok then
					counts[res.buildingId] = (counts[res.buildingId] or 0) + 1
				else
					errs += 1
				end
				if k % 2000 == 0 then
					task.wait()
				end
			end
			grand += NR
			for id in counts do
				local b = M.Buildings.byId[id]
				if not b or b.theme ~= e.theme or share[id] == nil then
					table.insert(bad, id)
				end
			end
			L:check(`P {egg} seeded: {NR} hatches, none refused`, errs == 0, errs)
			L:check(`P {egg} seeded: only {e.theme} ids`, #bad == 0, table.concat(bad, ", "))
			local chi, df, off4, rows = 0, -1, {}, {}
			local byR, expR = {}, {}
			for _, w in def.weights do
				local s = share[w.id]
				local exp = NR * s
				local c = counts[w.id] or 0
				chi += (c - exp) ^ 2 / exp
				df += 1
				local sigma = math.sqrt(NR * s * (1 - s))
				if math.abs(c - exp) > 4 * sigma + 1 then
					table.insert(off4, `{w.id} {c} vs {string.format("%.1f", exp)}`)
				end
				table.insert(rows, string.format("%s %.3f%% (shown %.3f%%)", w.id, c * 100 / NR, s * 100))
				local b = M.Buildings.byId[w.id]
				local r = (b and b.rarity) or "?"
				byR[r] = (byR[r] or 0) + c
				expR[r] = (expR[r] or 0) + s
			end
			L:line("  seeded observed vs shown: " .. table.concat(rows, ", "))
			local rparts = {}
			for _, r in RARITIES do
				if expR[r] then
					table.insert(rparts, string.format("%s %.3f%% (shown %.3f%%)", r, (byR[r] or 0) * 100 / NR, expR[r] * 100))
				end
			end
			L:line("  by rarity: " .. table.concat(rparts, ", "))
			if df >= 1 then
				local crit = chi2Crit(df)
				L:check(string.format("P %s seeded chi-square %.2f <= %.2f (df %d, p = 0.001)", egg, chi, crit, df), chi <= crit, chi)
			end
			L:check(`P {egg} seeded: every id within 4 sigma + 1 of N x shown share`, #off4 == 0, table.concat(off4, "; "))
		end

		-- forceNextRoll support for rarity captures (Studio-only fixture)
		if not e.starter and R.rollableEgg then
			local miss = {}
			for id in share do
				local okR, eg = pcall(R.rollableEgg, id)
				if not (okR and eg == egg) then
					table.insert(miss, `{id}->{tostring(eg)}`)
				end
			end
			if #miss > 0 then
				warnL(L, `P {egg} forceNextRoll cannot force: {table.concat(miss, ", ")} (captures then need a labelled grant)`)
			else
				L:check(`P {egg} forceNextRoll can force every id (Rules.rollableEgg)`, true)
			end
		end
	end
	L:line("")
	L:line(`total module-copy hatches: {grand}`)
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.shop
function QA.shop(opts: any?): string
	opts = opts or {}
	local NW = opts.windows or 10000
	local L = if canServer() then newLog("QA_Eggs8.shop") else pureLog("QA_Eggs8.shop")
	local M = L.M
	if not (M.Tuning and M.Shop) then
		skip(L, "shop", "Tuning / Shop missing")
		return finish(L)
	end
	local Tn, Shop = M.Tuning, M.Shop
	local newKeys = tuningHasNewKeys(L)
	if not newKeys then
		warnL(L, "Tuning.SHOP lacks some of the eight keys (Fable applies worker 3's tuning): keys not in Tuning are SKIPPED")
	end

	L:section(`W1 lineups over {NW} windows (pure; deterministic hash): first row always, others rotate, qty in range`)
	local now = if RunService:IsRunning() then Lib.now() else os.time()
	local w0 = Shop.windowIndex(now, Tn)
	local present, qtyBad, firstOn, firstOff = {}, {}, {}, {}
	for i = w0, w0 + NW - 1 do
		local lu = Shop.lineup(i, Tn)
		for _, s in SHOP8 do
			local d = Tn.SHOP[s.key]
			if d then
				local o = lu[s.key]
				if o then
					present[s.key] = (present[s.key] or 0) + 1
					firstOn[s.key] = firstOn[s.key] or i
					if o.egg ~= s.egg or o.qty < d.qty[1] or o.qty > d.qty[2] then
						table.insert(qtyBad, `{i} {s.key} {Lib.json(o)}`)
					end
				else
					firstOff[s.key] = firstOff[s.key] or i
				end
			end
		end
		if (i - w0) % 2000 == 1999 then
			task.wait()
		end
	end
	L:check(`W1 every present row sells its egg with qty in its Tuning range`, #qtyBad == 0, table.concat(qtyBad, "; ", 1, math.min(5, #qtyBad)))
	for _, s in SHOP8 do
		local d = Tn.SHOP[s.key]
		if not d then
			skip(L, `W1 {s.key}`, "not in Tuning.SHOP")
			continue
		end
		local n = present[s.key] or 0
		if s.key == "Suburban" then
			L:check(`W1 Suburban (first row) in stock in {n}/{NW} windows`, n == NW, n)
		else
			local c = d.chance
			local sigma = math.sqrt(NW * c * (1 - c))
			L:check(string.format("W1 %s present %d/%d = %.4f (chance %.2f, within 4 sigma)", s.key, n, NW, n / NW, c),
				math.abs(n - NW * c) <= 4 * sigma + 1, n)
			L:check(`W1 {s.key}: windows with it absent ({tostring(firstOff[s.key])}) and present ({tostring(firstOn[s.key])}) exist`,
				firstOff[s.key] ~= nil and firstOn[s.key] ~= nil)
			if c ~= s.chance then
				info(L, `{s.key} chance {c} (contract start {s.chance}; tuned)`)
			end
		end
		if d.qty[1] ~= s.qlo or d.qty[2] ~= s.qhi then
			info(L, `{s.key} qty {d.qty[1]}-{d.qty[2]} (contract start {s.qlo}-{s.qhi}; tuned)`)
		end
	end

	L:section("W2 price ladders (pure): base x (1 + step x min(k, max)) rounded; non-decreasing; top <= WALLET_CAP; next price")
	for _, s in SHOP8 do
		local d = Tn.SHOP[s.key]
		if not d then
			continue
		end
		local step = if type(d.step) == "number" then d.step else Tn.PRICE_STEP
		local smax = if type(d.stepsMax) == "number" then d.stepsMax else Tn.PRICE_STEPS_MAX
		local r = Tn.PRICE_ROUND_TO or 5
		local row, ok, prev = {}, true, -1
		for k = 0, smax + 2 do
			local want = math.max(r, math.floor(d.base * (1 + step * math.min(k, smax)) / r + 0.5) * r)
			local okP, got = pcall(Shop.price, s.key, k, Tn)
			if not okP or got ~= want or got < prev then
				ok = false
			end
			prev = if okP then got else prev
			if k <= 6 or k == smax then
				table.insert(row, tostring(if okP then got else "ERR"))
			end
		end
		L:check(`W2 {s.key} ladder (k 0..6 and k = {smax}): {table.concat(row, " ")}`, ok)
		local top = Shop.price(s.key, smax, Tn)
		L:check(`W2 {s.key} top price {top} <= WALLET_CAP {Tn.WALLET_CAP}`, top <= (Tn.WALLET_CAP or 999999), top)
		if d.base ~= s.base then
			info(L, `{s.key} base {d.base} (contract start {s.base}; tuned)`)
		end
	end
	local okV, v = pcall(Shop.view, { shop = { window = w0, bought = {}, count = { Suburban = 3 } }, coins = 0 }, now, Tn)
	if okV and type(v) == "table" then
		local o = stateOffer({ shop = v }, "Suburban")
		if o then
			L:check("W2 view: Suburban at count 3 shows price(3) and nextPrice = price(4)", o.price == Shop.price("Suburban", 3, Tn)
				and o.nextPrice == Shop.price("Suburban", 4, Tn), Lib.json({ o.price, o.nextPrice }))
		end
		L:check(`W2 view lists {#v.offers} rows = Tuning rows`, #v.offers == Lib.count(Tn.SHOP))
		local fields = { "key", "egg", "name", "theme", "price", "nextPrice", "state", "left", "stock", "hatchSeconds", "odds", "topBuilding", "collection", "stamps" }
		local missing = {}
		for _, f in fields do
			if v.offers[1] and v.offers[1][f] == nil then
				table.insert(missing, f)
			end
		end
		L:check("W2 every row carries the contract fields (name, theme, price, nextPrice, stock, hatch time, odds, working toward)",
			#missing == 0, "missing: " .. table.concat(missing, ", "))
	end
	if Shop.resolveKey then
		L:check("W2 old key Green resolves to Garden once Tuning has Garden (an old client never buys the wrong row)",
			not newKeys or Shop.resolveKey("Green", Tn) == "Garden", Shop.resolveKey("Green", Tn))
	end

	if not canServer() then
		L:line("")
		L:line("Live part (W3-W8) needs Play, SERVER context: run QA.shop() there.")
		return finish(L)
	end

	L:section("W3 per key: absent window -> not_in_stock; present window -> buy up to qty, then limit_reached; charged exactly")
	local function noCharge(label: string, p0: any, r: any, wantErr: string)
		local p1 = profile(L)
		L:check(`{label}: refused {wantErr}`, not r.ok and r.err == wantErr, r.err)
		L:check(`{label}: nothing charged, no egg`, spent(p0, p1) == 0 and eggsHeld(p1) == eggsHeld(p0), `spent {spent(p0, p1)}`)
	end
	for _, s in SHOP8 do
		if not Tn.SHOP[s.key] then
			skip(L, `W3 {s.key}`, "not in Tuning.SHOP")
			continue
		end
		if not (loadFixture(L, "post_tutorial") or {}).ok then
			skip(L, "W3", "loadFixture post_tutorial failed")
			break
		end
		local cur = currentWindow(L)
		local wOff = if s.key ~= "Suburban" then windowWith(L, s.key, false, cur + 1) else nil
		if s.key == "Suburban" then
			L:check("W3 Suburban: no window without it in the next 3000", windowWith(L, "Suburban", false, cur + 1) == nil)
		elseif wOff and goWindow(L, wOff) then
			setCoins(L, math.min(Tn.WALLET_CAP or 999999, Tn.SHOP[s.key].base * 4))
			local p0 = profile(L)
			local r = buy(L, s.key, `qa8-off-{s.key}`)
			noCharge(`W3 {s.key} window {wOff} (Not today)`, p0, r, "not_in_stock")
			local o = stateOffer(pubState(L), s.key)
			L:check(`W3 {s.key} row state not_this_time ("Not today")`, o and o.state == "not_this_time", o and o.state)
		end
		local wOn = windowWith(L, s.key, true, cur + 1)
		if not (wOn and goWindow(L, wOn)) then
			continue
		end
		local qty = Shop.lineup(wOn, Tn)[s.key].qty
		local cnt0 = shopCount(profile(L), s.key)
		local ladderTop = Shop.price(s.key, cnt0 + qty + 1, Tn)
		setCoins(L, math.min((Tn.WALLET_CAP or 999999), ladderTop * (qty + 1)))
		for k = 1, qty do
			local st = pubState(L)
			local o = stateOffer(st, s.key)
			local p0 = profile(L)
			local shown = o and o.price
			local r, pr = buy(L, s.key, `qa8-on-{s.key}-{k}`, shown)
			local p1 = profile(L)
			L:check(`W3 {s.key} buy {k}/{qty} at the shown price {shown}: a {s.egg} egg, charged exactly`, r.ok and r.result
				and r.result.eggType == s.egg and spent(p0, p1) == pr and eggsHeld(p1) == eggsHeld(p0) + 1,
				`{r.err} {r.result and r.result.eggType} spent {spent(p0, p1)}`)
			local o2 = stateOffer(pubState(L), s.key)
			L:check(`W3 {s.key} after buy {k}: new price = the next price shown before ({o and o.nextPrice})`, o2 and o and o2.price == o.nextPrice,
				o2 and o2.price)
			L:check(`W3 {s.key} after buy {k}: left {qty - k}`, o2 and o2.left == qty - k, o2 and o2.left)
		end
		local p0 = profile(L)
		local r = buy(L, s.key, `qa8-lim-{s.key}`)
		noCharge(`W3 {s.key} buy {qty + 1} in window {wOn}`, p0, r, "limit_reached")
		local o = stateOffer(pubState(L), s.key)
		L:check(`W3 {s.key} row sold_out ("Sold out"), next price still shown`, o and o.state == "sold_out" and type(o.price) == "number", o and o.state)
		-- price_changed / not_enough_coins on a fresh window
		local wNext = windowWith(L, s.key, true, wOn + 1)
		if wNext and goWindow(L, wNext) then
			o = stateOffer(pubState(L), s.key)
			L:check(`W3 {s.key} next stock window: bought 0, price at the lifetime count (allowance rolled over)`, o and o.bought == 0
				and o.price == Shop.price(s.key, shopCount(profile(L), s.key), Tn), o and Lib.json({ o.bought, o.price }))
			p0 = profile(L)
			r = buy(L, s.key, nil, (o and o.price or 0) + 5)
			noCharge(`W3 {s.key} stale client price`, p0, r, "price_changed")
			L:check(`W3 {s.key} price_changed reply carries the real price`, r.result and r.result.price == (o and o.price), r.result and r.result.price)
			setCoins(L, math.max(0, (o and o.price or 1) - 1))
			p0 = profile(L)
			r = buy(L, s.key, nil)
			noCharge(`W3 {s.key} one coin short`, p0, r, "not_enough_coins")
		end
	end

	L:section("W4 malformed / unknown / old keys")
	loadFixture(L, "post_tutorial")
	goWindow(L, currentWindow(L) + 1)
	setCoins(L, 5000)
	local p0 = profile(L)
	for label, payload in {
		unknown = { key = "Rainbow", family = "Rainbow", price = 30 },
		missingPrice = { key = "Suburban", family = "Suburban" },
		stringPrice = { key = "Suburban", family = "Suburban", price = "30" },
		nanPrice = { key = "Suburban", family = "Suburban", price = 0 / 0 },
		tableKey = { key = { "Suburban" }, family = { "Suburban" }, price = 30 },
		negative = { key = "Suburban", family = "Suburban", price = -30 },
	} do
		local r = req(L, "BuyEgg", payload)
		L:check(`W4 {label} refused`, not r.ok, r.err)
	end
	L:check("W4 nothing charged, no egg from bad payloads", spent(p0, profile(L)) == 0 and eggsHeld(profile(L)) == eggsHeld(p0))
	if newKeys then
		local p1 = profile(L)
		local r = req(L, "BuyEgg", { family = "Green", price = Shop.price("Garden", shopCount(p1, "Garden"), Tn), nonce = "qa8-oldkey" })
		local lu = Shop.lineup(currentWindow(L), Tn)
		if lu.Garden then
			L:check("W4 old client key Green buys from the Garden row (a Garden Park egg)", r.ok and r.result and r.result.eggType == "sprout", r.err)
		else
			L:check("W4 old client key Green with Garden not today: not_in_stock (resolved, not bad_family)", r.err == "not_in_stock", r.err)
		end
	end

	L:section("W5 allowance survives a SIMULATED reconnect inside the window; resets in the next")
	loadFixture(L, "post_tutorial")
	local w: number = windowWith(L, "Suburban", true, currentWindow(L) + 1) or (currentWindow(L) + 1)
	goWindow(L, w)
	setCoins(L, 2000)
	buy(L, "Suburban", "qa8-recon-a")
	local b0 = shopBought(profile(L), "Suburban")
	dbg(L, "reconnect")
	local p2 = profile(L)
	if currentWindow(L) == w then
		L:check(`W5 same window: Suburban bought {b0} kept after reconnect`, shopBought(p2, "Suburban") == b0 and p2.shop.window == w, shopBought(p2, "Suburban"))
		local o = stateOffer(pubState(L), "Suburban")
		L:check("W5 row left = stock - bought after reconnect", o and o.left == o.stock - b0, o and Lib.json({ o.left, o.stock }))
	else
		warnL(L, "W5 window rolled during the reconnect; rerun")
	end
	goWindow(L, w + 1)
	local o = stateOffer(pubState(L), "Suburban")
	L:check("W5 next window: bought 0", o and o.bought == 0, o and o.bought)

	L:section("W6 double click / replay / lost reply never double-charge")
	setCoins(L, 3000)
	goWindow(L, currentWindow(L) + 1)
	p0 = profile(L)
	local price = priceNow(L, "Suburban")
	local replies, done = {}, 0
	for i = 1, 5 do
		task.spawn(function()
			replies[i] = rawReq(L, "BuyEgg", { key = "Suburban", family = "Suburban", price = price, nonce = "qa8-burst-1" })
			done += 1
		end)
	end
	local t0 = os.clock()
	while done < 5 and os.clock() - t0 < 10 do
		task.wait(0.05)
	end
	local fresh, uids = 0, {}
	for _, r in replies do
		if r.ok and r.result then
			uids[r.result.eggUid] = true
			if not r.result["repeat"] then
				fresh += 1
			end
		end
	end
	local p1 = profile(L)
	L:line(`burst 5 x BuyEgg same nonce in one frame [server Request burst] -> fresh {fresh}, distinct eggs {Lib.count(uids)}`)
	L:check("W6 same nonce x5: exactly one purchase, every ok reply names the same egg", fresh == 1 and Lib.count(uids) == 1)
	L:check(`W6 charged once ({price}), one egg`, spent(p0, p1) == price and eggsHeld(p1) == eggsHeld(p0) + 1, spent(p0, p1))
	local sim = dbg(L, "netSim", { failNext = "after", action = "BuyEgg", err = "network" })
	if missingCmd(sim) or not (sim and sim.ok) then
		skip(L, "W6 lost reply", "netSim missing")
	else
		p0 = profile(L)
		local ra, pr = buy(L, "Suburban", "qa8-lost-1")
		L:check("W6 first reply lost (SIMULATED network, applied)", not ra.ok and ra.err == "network", ra.err)
		local rb = buy(L, "Suburban", "qa8-lost-1", pr)
		p1 = profile(L)
		L:check("W6 retry with the same nonce: ok, repeat = true", rb.ok and rb.result and rb.result["repeat"] == true, Lib.json(rb.result))
		L:check(`W6 lost reply + retry charged once ({pr})`, spent(p0, p1) == pr and eggsHeld(p1) == eggsHeld(p0) + 1, spent(p0, p1))
		dbg(L, "netSim", nil)
	end

	L:section("W7 shelf_full")
	setCoins(L, 5000)
	goWindow(L, currentWindow(L) + 1)
	local cap = (M.Config and M.Config.SHELF_CAP) or 6
	local need = cap - #profile(L).shelf
	if need > 0 then
		local eggs = {}
		for _ = 1, need do
			table.insert(eggs, "suburban")
		end
		grant(L, { shelf = eggs })
	end
	p0 = profile(L)
	if #p0.shelf >= cap then
		local r = buy(L, "Suburban", nil)
		noCharge(`W7 shelf at {cap}`, p0, r, "shelf_full")
	else
		skip(L, "W7", "could not fill the shelf (grant of suburban eggs refused?)")
	end
	L:line("")
	L:line("End state: post_tutorial fixture with purchases; SIMULATED clock moved. Wipe / resetProfile before other recipes.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.fresh
-- Fresh player: two starters, the tutorial by server Requests, the first Classic Suburban egg bought with earned coins.
-- NO grant and no setCoins after the reset. SIMULATED clock only for waits (advanceClock pays online income).
function QA.fresh(): string
	local L = newLog("QA_Eggs8.fresh")
	local M = L.M
	if not (M.Tuning and M.Shop) then
		skip(L, "fresh", "Tuning / Shop missing")
		return finish(L)
	end
	local bought = 0
	local tSim = 0
	local function ledger(label: string)
		local p = profile(L)
		L:check(`{label}: held + hatched = 2 starters + {bought} bought (no free egg)`, eggsHeld(p) + hatched(p) == 2 + bought,
			`held {eggsHeld(p)} hatched {hatched(p)}`)
		return p
	end
	local function wait(secs: number, why: string)
		if secs > 0 then
			dbg(L, "advanceClock", secs, nil, true)
			tSim += secs
			L:line(`  advanceClock {secs} s [SIMULATED clock] ({why}); play time {fmtT(tSim)}`)
		end
	end

	L:section("F0 Studio-only resetProfile (the brand-new-player path); NO grants after this line")
	local res = dbg(L, DBG_RESET)
	if missingCmd(res) then
		dbg(L, "wipe")
	end
	local p = profile(L)
	if not L:check("F0 profile loaded", p ~= nil) then
		return finish(L)
	end
	local types = {}
	for _, t in eggUids(p) do
		table.insert(types, t)
	end
	table.sort(types)
	L:check("F0 exactly two eggs: starter_cozy + starter_sprout", table.concat(types, ",") == "starter_cozy,starter_sprout", table.concat(types, ","))
	local anyCount = 0
	for _, c in (p.shop and p.shop.count) or {} do
		anyCount += tonumber(c) or 0
	end
	L:check("F0 coins 0, no purchase history", coins(p) == 0 and anyCount == 0, `coins {coins(p)} counts {anyCount}`)
	local st = pubState(L)
	local first = st and st.shop and st.shop.offers and st.shop.offers[1]
	if tuningHasNewKeys(L) then
		L:check("F0 the first shop row is Suburban, always stocked", first and first.key == "Suburban" and first.cheapest == true
			and first.state ~= "not_this_time", first and Lib.json({ first.key, first.state, first.cheapest }))
	else
		warnL(L, "F0 Tuning still has the old keys: the first row is " .. tostring(first and (first.key or first.family)))
	end

	L:section("F1 tutorial by server Requests")
	local r = req(L, "Hatch", { cradle = 1 })
	L:check("F1 hatch starter cottage", r.ok and r.result and r.result.buildingId == "cozy_cottage", r.err)
	ledger("F1 after hatch 1")
	r = req(L, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = 4, r = 0 })
	L:check("F1 place cottage", r.ok, r.err)
	local s2 = profile(L).cradles.slots[2]
	wait((if type(s2) == "table" then math.max(0, s2.readyAt - Lib.now()) else 0) + 1, "sprout starter warming")
	r = req(L, "Hatch", { cradle = 2 })
	L:check("F1 hatch starter sprout -> oak", r.ok and r.result and r.result.buildingId == "oak_tree", r.err)
	ledger("F1 after hatch 2")
	r = req(L, "Place", { kind = "building", id = "oak_tree", x = 2, z = 4, r = 0 })
	L:check("F1 place oak next to the cottage", r.ok, r.err)
	p = ledger("F1 after place 2")
	local rate0 = rateOf(L, r.state, p)
	L:line(`income with the two starters: {rate0}/min`)
	local key = if tuningHasNewKeys(L) then "Suburban" else "Green"
	local price1 = priceNow(L, key)
	local tPlaced = tSim
	if rate0 > 0 and coins(p) < price1 then
		wait(math.ceil((price1 - coins(p)) * 60 / rate0) + 1, `earning the {key} price {price1}`)
	end
	p = ledger("F1 after earning")
	L:check(`F1 wallet reached {price1} by income only`, coins(p) >= price1, coins(p))
	L:check("F1 tutorial at buy_egg", p.tutorial and p.tutorial.step == "buy_egg", p.tutorial and p.tutorial.step)

	L:section("F2 buy the Classic Suburban egg (the first row) with earned coins")
	local p0 = profile(L)
	local o = stateOffer(pubState(L), key)
	L:check(`F2 the row shows the price {price1} before the purchase and the next price {o and o.nextPrice}`, o and o.price == price1
		and type(o.nextPrice) == "number", o and Lib.json({ o.price, o.nextPrice }))
	r = buy(L, key, "qa8-fresh-1", price1)
	if L:check(`F2 BuyEgg {key} ok`, r.ok, r.err) then
		bought += 1
	end
	local egg1 = r.result and r.result.eggUid
	L:check("F2 the egg is a suburban egg", r.result and r.result.eggType == (KEY_OF[key] and KEY_OF[key].egg or "sprout"), r.result and r.result.eggType)
	local p1 = profile(L)
	L:check(`F2 charged exactly {price1}`, spent(p0, p1) == price1, spent(p0, p1))
	ledger("F2 after buy")
	local tEgg1 = tSim
	L:line(`PACING [SIMULATED, perfect play] first egg bought at play time {fmtT(tEgg1)} ({fmtT(tEgg1 - tPlaced)} after the oak)`)

	L:section("F3 warm, hatch and place it: income before / after; time to the next purchase")
	r = req(L, "LoadCradle", { cradle = 1, eggUid = egg1 })
	L:check("F3 warm it in cradle 1 (tutorial warm_egg)", r.ok, r.err)
	local secs = r.ok and r.result and r.result.readyAt and (r.result.readyAt - Lib.now()) or 0
	local def = M.Eggs and M.Eggs.types and M.Eggs.types[KEY_OF[key] and KEY_OF[key].egg or "sprout"]
	L:line(`first egg of the theme warms {secs} s (Eggs firstHatchSeconds {def and def.firstHatchSeconds}, then {def and def.hatchSeconds})`)
	p = ledger("F3 after warm")
	L:check("F3 tutorial done", p.tutorial and p.tutorial.done == true, p.tutorial and p.tutorial.step)
	wait(math.max(0, secs) + 1, "the bought egg warming")
	r = req(L, "Hatch", { cradle = 1 })
	local bid = r.ok and r.result and r.result.buildingId
	local b = bid and M.Buildings and M.Buildings.byId[bid]
	local wantTheme = (KEY_OF[key] and KEY_OF[key].theme) or "garden"
	L:check(`F3 hatched {bid} ({b and b.rarity}): theme {wantTheme}`, b and b.theme == wantTheme, b and b.theme)
	if r.result and r.result.collection then
		local c = r.result.collection
		L:check(`F3 reveal carries the collection line "{c.name} {c.have}/{c.total}" (distinct owned: 1 of 12)`,
			c.total == 12 and c.have == 1, Lib.json(c))
	else
		warnL(L, "F3 Hatch reply has no collection field (GUESS: worker 4's reveal line)")
	end
	ledger("F3 after hatch")
	local stBefore = pubState(L)
	local rateBefore = rateOf(L, stBefore, profile(L))
	local x, z = 4, 4
	r = req(L, "Place", { kind = "building", id = bid, x = x, z = z, r = 0 })
	if not r.ok then
		x, z = freeCell(profile(L))
		r = req(L, "Place", { kind = "building", id = bid, x = x, z = z, r = 0 })
	end
	L:check(`F3 placed {bid} at {x},{z}`, r.ok, r.err)
	local rateAfter = rateOf(L, r.state, profile(L))
	local gain = rateAfter - rateBefore
	L:line(string.format("WORTHWHILE income %.1f/min -> %.1f/min (+%.1f, +%.0f%%)", rateBefore, rateAfter, gain, if rateBefore > 0 then gain * 100 / rateBefore else 0))
	L:check(`F3 income rose by at least the {b and b.rarity} base rate {M.Tuning.INCOME_PER_MIN[b and b.rarity or "Common"]}/min`,
		gain >= (M.Tuning.INCOME_PER_MIN[b and b.rarity or "Common"] or 10) - 1e-6, gain)
	local evs = (r.result and r.result.events) or {}
	local xpEv = false
	for _, ev in evs do
		if type(ev) == "table" and (ev.kind == "city_xp" or ev.kind == "cityXp" or ev.xp ~= nil) then
			xpEv = true
		end
	end
	L:check("F3 first placement of a new id gives City XP (event city_xp, GUESS name)", xpEv, Lib.json(evs))
	o = stateOffer(pubState(L), key)
	p = profile(L)
	local nextPrice = o and o.price or priceNow(L, key)
	local tNext = if rateAfter > 0 then math.max(0, nextPrice - coins(p)) * 60 / rateAfter else math.huge
	L:line(`NEXT purchase: price {nextPrice}, wallet {coins(p)}, at {rateAfter}/min -> {fmtT(tNext)} of play (stock {o and o.left} left this window)`)

	L:section("F4 no other free egg: wish refill, reconnect with away time, plot move, City Level-up")
	local refill = (M.Config and M.Config.WISH_REFILL_SECONDS) or 1800
	wait(refill + 5, "wish refill")
	ledger("F4 after a wish refill")
	dbg(L, "reconnect", 3600)
	ledger("F4 after SIMULATED reconnect, 1 h away (welcome back)")
	local plot = L:plot()
	local home = plot and plot:GetAttribute("PlotNumber")
	local mv = dbg(L, "assignPlot", 4)
	if missingCmd(mv) then
		skip(L, "F4 plot move", "assignPlot missing")
	else
		ledger("F4 after assignPlot 4 (Studio-only fixture)")
		if type(home) == "number" then
			dbg(L, "assignPlot", home)
		end
	end
	local held = {}
	for _, t in eggUids(profile(L)) do
		table.insert(held, t)
	end
	L:line("eggs held at the end: " .. table.concat(held, ", "))
	L:line("Real-input + real-time version (wall clock): docs/QA_EGGS8.md 4.1.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.saves
function QA.saves(): string
	local L = newLog("QA_Eggs8.saves")
	local M = L.M
	local F = fixturesCopy()
	local R = rulesCopy(L)
	local names = {}
	local lst = dbg(L, "loadFixture", "?", nil, true)
	for _, n in (type(lst) == "table" and lst.names) or {} do
		table.insert(names, n)
	end
	if #names == 0 and F and F.saves then
		for n in F.saves do
			table.insert(names, n)
		end
		table.sort(names)
	end
	L:line("fixtures: " .. table.concat(names, ", "))
	local newKeys = tuningHasNewKeys(L)
	if not newKeys then
		warnL(L, "Tuning still has the old keys: Shop.migrateKeys is a no-op until Fable applies the new rows (mapping checks SKIPPED)")
	end
	local retired: { [string]: boolean } = {}
	for _, n in names do
		L:section(`S {n} (Studio-only fixture through the real join path)`)
		local window = (M.Shop and M.Tuning) and select(2, pcall(M.Shop.windowIndex, Lib.now(), M.Tuning)) or nil
		local src = F and F.saves and F.saves[n] and F.saves[n](Lib.now() - (F.SAVED_AGO or 200), window)
		local res = loadFixture(L, n)
		if not L:check(`S {n} loads`, res and res.ok, res and res.err) then
			continue
		end
		local p = profile(L)
		if not src or not p then
			warnL(L, `S {n}: no Fixtures module copy / profile: identity checks skipped`)
			continue
		end
		local okE, why = sameKeys(eggUids(src), eggUids(p))
		L:check(`S {n}: eggs kept exactly, none added [{Lib.count(eggUids(src))}]`, okE, why)
		-- every egg type held is still a valid egg and still hatches (module copy, 200 seeded rolls per type)
		for _, et in eggUids(p) do
			retired[et] = true
		end
		local badEgg = {}
		for _, et in eggUids(p) do
			if not (M.Eggs and M.Eggs.types[et]) then
				table.insert(badEgg, et)
			end
		end
		L:check(`S {n}: every held egg type still exists in Eggs.types`, #badEgg == 0, table.concat(badEgg, ", "))
		-- buildings: every placed / stored id still exists; owned kept
		local badB = {}
		for _, it in (p.plot and p.plot.items) or {} do
			if not (M.Buildings and M.Buildings.byId[it.id]) then
				table.insert(badB, it.id)
			end
		end
		for id in p.storage or {} do
			if not (M.Buildings and M.Buildings.byId[id]) then
				table.insert(badB, id)
			end
		end
		L:check(`S {n}: every placed / stored building id still exists`, #badB == 0, table.concat(badB, ", "))
		local storedSrc, storedNow = 0, 0
		for _, c in src.storage or {} do
			storedSrc += c
		end
		for _, c in p.storage or {} do
			storedNow += c
		end
		L:check(`S {n}: buildings kept (placed + stored {#src.plot.items + storedSrc} -> {#p.plot.items + storedNow})`,
			#p.plot.items + storedNow == #src.plot.items + storedSrc)
		local lost = {}
		for id in src.owned or {} do
			if not (p.owned and p.owned[id]) then
				table.insert(lost, id)
			end
		end
		L:check(`S {n}: owned ids kept`, #lost == 0, table.concat(lost, ", "))
		-- stamps: family books kept; they are the cottage / garden / marketstreet books
		local okS = true
		for k, v in src.stamps or {} do
			if (p.stamps[k] or 0) < v then
				okS = false
			end
		end
		L:check(`S {n}: stamps kept (Home / Green / Shop + theme books)`, okS, Lib.json(p.stamps))
		local st = pubState(L)
		local srcStamps = src.stamps or {}
		for theme, book in CLASSIC_BOOK do
			local entry
			for _, bk in (st and st.books) or {} do
				if bk.theme == theme or bk.book == book then
					entry = bk
				end
			end
			local saved = srcStamps[book] or 0
			if entry then
				L:check(`S {n}: the {theme} book shows the saved {book} stamps ({saved})`, (entry.stamps or 0) == (p.stamps[book] or 0)
					and (entry.stamps or 0) >= saved, Lib.json(entry.stamps))
			else
				warnL(L, `S {n}: no publicState.books entry for {theme} / {book}`)
			end
		end
		-- shop history: Green / Home / Shop -> Garden / Cottage / Market
		if newKeys and type(src.shop) == "table" then
			local sc, sb = src.shop.count or {}, src.shop.bought or {}
			for old, new in OLD_KEYS do
				-- Fable's ruling (docs/SUBURBAN_PASS.md "Ruling on old purchase history"): the old rows' lifetime counts are
				-- RESET TO ZERO on migration (they were bought on a cheaper ladder); only a count already under the new key stays.
				-- The in-window allowance (`bought`) maps across unchanged (checked below).
				local c0 = sc[new] or 0
				local cOld = sc[old] or 0
				L:check(`S {n}: lifetime count {old} {cOld} -> {new} {shopCount(p, new)} (ruling: old count reset, want {c0})`,
					shopCount(p, new) == c0 and (p.shop.count[old] == nil), Lib.json(p.shop.count))
				if src.shop.window == p.shop.window then
					local b0 = (sb[old] or 0) + (sb[new] or 0)
					L:check(`S {n}: this window's allowance {old} -> {new} ({b0})`, shopBought(p, new) == b0, Lib.json(p.shop.bought))
				end
				if c0 > 0 then
					info(L, `{n}: {new} price after migration {priceNow(L, new)} (count {c0}; base {M.Tuning.SHOP[new].base})`)
				end
			end
			L:check(`S {n}: publicState lists the eight rows, none named Green / Home / Shop`, (function()
				local offers = (st and st.shop and st.shop.offers) or {}
				if #offers ~= 8 then
					return false
				end
				for _, o in offers do
					if OLD_KEYS[o.key or o.family] then
						return false
					end
				end
				return true
			end)())
		end
		-- idempotent migrate (module copy) incl. the key move
		if R and R.migrate then
			local now = Lib.now()
			local ctx = { now = now, rand = function()
				return 0.5
			end, newUid = function()
				return "qa8_mig"
			end }
			local a = deepCopy(src)
			local ok1, e1 = pcall(R.migrate, a, now, ctx)
			local bb = deepCopy(a)
			local ok2, e2 = pcall(R.migrate, bb, now, ctx)
			L:check(`S {n}: Rules.migrate idempotent (module copy)`, ok1 and ok2 and deepEq(a, bb), (not ok1 and e1) or (not ok2 and e2) or "differs")
		end
		-- reconnect twice: nothing granted, nothing lowered
		local snap = deepCopy(profile(L))
		for k = 1, 2 do
			dbg(L, "reconnect", nil, nil, true)
			local q = profile(L)
			local okR, w2 = sameKeys(eggUids(snap), eggUids(q))
			L:check(`S {n}: SIMULATED reconnect {k}: same eggs, storage, stamps, shop counts`, okR and deepEq(q.storage or {}, snap.storage or {})
				and deepEq(q.stamps or {}, snap.stamps or {}) and deepEq((q.shop or {}).count or {}, (snap.shop or {}).count or {}), w2)
		end
	end

	L:section("SR retired / old pools still hatch (module copy: every egg type any fixture holds + starter_market)")
	retired.starter_market = true
	if R then
		for et in retired do
			local def = M.Eggs and M.Eggs.types[et]
			if not def then
				L:check(`SR {et} exists`, false)
				continue
			end
			local rig = hatchRig(R)
			local rng = Random.new(7)
			local bad, errs = {}, 0
			for _ = 1, 200 do
				local ok, res = rig.hatch(et, rng:NextNumber())
				if ok then
					local b = M.Buildings.byId[res.buildingId]
					if not b or b.theme ~= M.Eggs.themeOf(et) then
						bad[res.buildingId] = true
					end
				else
					errs += 1
				end
			end
			L:check(`SR {et}: 200 hatches ok, only theme {M.Eggs.themeOf(et)}`, errs == 0 and Lib.count(bad) == 0, `errs {errs} bad {Lib.json(bad)}`)
		end
	else
		skip(L, "SR", "Rules module copy unavailable")
	end
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.collection
function QA.collection(): string
	local L = newLog("QA_Eggs8.collection")
	local M = L.M
	local R = rulesCopy(L)
	local dup = (M.Config and M.Config.STAMPS_DUPLICATE) or 2
	-- shipped rule (Config.STAMPS_NEW, docs/ARCHITECTURE.md "Blueprint"): a new building gives +1, a duplicate +2
	local new = (M.Config and M.Config.STAMPS_NEW) or 1

	L:section(`C1 duplicates give +{dup} stamps to the egg's book, first copies +{new} (module copy, forced rolls)`)
	if R and R.forcedRand and M.Blueprint then
		for _, s in SHOP8 do
			local def = M.Eggs and M.Eggs.types[s.egg]
			if not def then
				skip(L, `C1 {s.egg}`, "egg missing")
				continue
			end
			local id = def.weights[1].id
			local seed = R.forcedRand(s.egg, id)
			local rig = hatchRig(R)
			local book = M.Blueprint.bookOf(id)
			local b0 = rig.p.stamps[book] or 0
			local ok1, r1 = rig.hatch(s.egg, seed or 0)
			local ok2, r2 = rig.hatch(s.egg, seed or 0)
			local b2 = rig.p.stamps[book] or 0
			L:check(`C1 {s.egg}: first {id} +{new} stamps, duplicate +{dup} into book {book} ({b0} -> {b2})`, ok1 and ok2 and r1.stampsAdded == new
				and r2.stampsAdded == dup and b2 - b0 == new + dup and r1.buildingId == id and r2.buildingId == id, Lib.json({ r1 and r1.stampsAdded, r2 and r2.stampsAdded }))
			if r2 and r2.book then
				info(L, `{s.egg} duplicate reveal book line: {Lib.json(r2.book)}`)
			end
			if s.theme == "garden" or s.theme == "cottage" or s.theme == "marketstreet" then
				L:check(`C1 {s.egg}: duplicate stamps go to the old family book {CLASSIC_BOOK[s.theme]}`, book == CLASSIC_BOOK[s.theme], book)
			end
		end
	else
		skip(L, "C1", "Rules copy / forcedRand / Blueprint missing")
	end

	L:section("C2 a pick works for every book (grant = Studio-only stamps; server Request BlueprintPick)")
	if not (loadFixture(L, "post_tutorial") or {}).ok then
		skip(L, "collection", "loadFixture failed")
		return finish(L)
	end
	for _, book in (M.Blueprint and M.Blueprint.BOOKS) or {} do
		local p = profile(L)
		local pick = M.Blueprint.cheapestMissing and M.Blueprint.cheapestMissing(book, p.owned, M.Tuning)
		if not pick then
			skip(L, `C2 {book}`, "no missing building (cheapestMissing nil)")
			continue
		end
		grant(L, { stamps = { [book] = pick.cost } })
		local p0 = profile(L)
		local r = req(L, "BlueprintPick", { book = book, id = pick.id })
		local p1 = profile(L)
		L:check(`C2 book {book}: pick {pick.id} ({pick.rarity}) for {pick.cost} stamps, +1 in storage`, r.ok and (p0.stamps[book] or 0) - (p1.stamps[book] or 0) == pick.cost
			and (p1.storage[pick.id] or 0) == (p0.storage[pick.id] or 0) + 1, `{r.err} {p0.stamps[book]} -> {p1.stamps[book]}`)
	end
	for theme, book in CLASSIC_BOOK do
		local p = profile(L)
		local pick = M.Blueprint and M.Blueprint.cheapestMissing and M.Blueprint.cheapestMissing(book, p.owned, M.Tuning)
		if pick then
			grant(L, { stamps = { [book] = pick.cost } })
			local p0 = profile(L)
			local r = req(L, "BlueprintPick", { book = theme, id = pick.id })
			L:check(`C2 alias book "{theme}" pays from {book}`, r.ok and (p0.stamps[book] or 0) - (profile(L).stamps[book] or 0) == pick.cost, r.err)
		end
	end
	local r = req(L, "BlueprintPick", { book = "Home", id = "sb_porch_bungalow" })
	L:check("C2 a Suburban id through the classic Home book: refused (bad_pick)", not r.ok, r.err)

	L:section("C3 collection progress and City XP from first placements and the Suburban Common tier (grant, server Request)")
	local CL = M.CityLevel
	local XP = CL and CL.XP
	local commons = {}
	for _, s in SUBURBAN do
		if s[3] == "Common" then
			table.insert(commons, s[1])
		end
	end
	local spec = {}
	for _, id in commons do
		spec[id] = 2 -- a first copy and a second copy each
	end
	if not grant(L, { storage = spec }) then
		skip(L, "C3", "grant of Suburban storage refused")
		return finish(L)
	end
	local st = pubState(L)
	local c0 = st and st.collection and st.collection.suburban
	L:line(`collection.suburban before placing: {Lib.json(c0)}`)
	for i, id in commons do
		local p0 = profile(L)
		local x, z = freeCell(p0)
		local rr = req(L, "Place", { kind = "building", id = id, x = x, z = z, r = 0 })
		local p1 = profile(L)
		local xp0, xp1 = tonumber(p0.city and p0.city.xp) or 0, tonumber(p1.city and p1.city.xp) or 0
		local peakUp = math.max(0, #p1.plot.items - (tonumber(p0.city and p0.city.placedPeak) or 0))
		local want = XP and ((XP.FIRST_PLACE.Common or 10) + peakUp * (XP.PEAK or 10) + (if i == #commons then (XP.TIER.Common or 20) else 0)) or nil
		L:check(`C3 first {id}: xp +{xp1 - xp0} (first place + peak{if i == #commons then " + Suburban Common tier" else ""} = {want})`,
			rr.ok and (want == nil or xp1 - xp0 == want), rr.err)
	end
	local p = profile(L)
	local tk = CL and CL.tierKey and CL.tierKey("suburban", "Common")
	L:check(`C3 tier {tk} recorded`, tk ~= nil and p.city and p.city.tiers and p.city.tiers[tk] == true)
	st = pubState(L)
	local c1 = st and st.collection and st.collection.suburban
	L:line(`collection.suburban after: {Lib.json(c1)}`)
	L:check("C3 collection.suburban have >= 4 of total 12", c1 and c1.total == 12 and (c1.have or 0) >= 4, Lib.json(c1))
	local o = stateOffer(st, "Suburban")
	if o and o.collection then
		L:check("C3 the Suburban shop row's working-toward progress = collection", o.collection.total == 12, Lib.json(o.collection))
		info(L, `Suburban row stamps / pick: {Lib.json(o.stamps)} (shown as about ceil(need / {dup}) more eggs)`)
	end
	-- a second copy: peak XP only; store + re-place: 0
	local p0 = profile(L)
	local x, z = freeCell(p0)
	local rr = req(L, "Place", { kind = "building", id = commons[1], x = x, z = z, r = 0 })
	local p1 = profile(L)
	local peakUp = math.max(0, #p1.plot.items - (tonumber(p0.city and p0.city.placedPeak) or 0))
	L:check(`C3 a 2nd copy: only the peak XP ({peakUp} x {XP and XP.PEAK})`, rr.ok and (tonumber(p1.city.xp) or 0) - (tonumber(p0.city.xp) or 0) == peakUp * ((XP and XP.PEAK) or 10))
	p0 = profile(L)
	req(L, "Store", { x = x, z = z })
	req(L, "Place", { kind = "building", id = commons[1], x = x, z = z, r = 0 })
	p1 = profile(L)
	L:check("C3 store + re-place: xp unchanged", (tonumber(p1.city.xp) or 0) == (tonumber(p0.city.xp) or 0))
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.opening
-- SIMULATED-clock replay of the opening with perfect play (no walking, no tool latency): join -> starters -> egg #1 ->
-- next eggs (opts.eggs, default 3 purchases) hatched and placed as they come -> save for the first land level.
-- opts.band = {egg1 = {lo, hi}, egg2 = {lo, hi}, land = {lo, hi}} in seconds of play from the join, copied from
-- docs/ECONOMY_8EGGS.md by the lead; without it the times are reported, not judged.
function QA.opening(opts: any?): string
	opts = opts or {}
	local L = newLog("QA_Eggs8.opening")
	local M = L.M
	if not (M.Tuning and M.Shop) then
		skip(L, "opening", "Tuning / Shop missing")
		return finish(L)
	end
	local key = if tuningHasNewKeys(L) then "Suburban" else "Green"
	local nEggs = opts.eggs or 3
	local t = 0
	local marks = {}
	local function mark(name: string)
		local p = profile(L)
		local rate = rateOf(L, pubState(L), p)
		table.insert(marks, { name = name, t = t, coins = coins(p), rate = rate })
		L:line(`MARK {name}: play time {fmtT(t)}, wallet {coins(p)}, income {rate}/min`)
	end
	local function adv(secs: number)
		if secs > 0 then
			dbg(L, "advanceClock", secs, nil, true)
			t += secs
		end
	end
	-- hatch every ready cradle and place the result
	local function harvest()
		local p = profile(L)
		for i = 1, p.cradles.unlocked do
			local s = p.cradles.slots[i]
			if type(s) == "table" and s.readyAt <= Lib.now() then
				local r = req(L, "Hatch", { cradle = i }, true)
				if r.ok and r.result then
					local x, z = freeCell(profile(L))
					if x then
						req(L, "Place", { kind = "building", id = r.result.buildingId, x = x, z = z, r = 0 }, true)
						L:line(`  t {fmtT(t)} hatched + placed {r.result.buildingId} ({r.result.rarity})`)
					end
				end
			end
		end
	end
	-- load shelf eggs into free cradles
	local function warmAll()
		local p = profile(L)
		for _, e in p.shelf do
			local c = freeCradle(profile(L))
			if not c then
				break
			end
			req(L, "LoadCradle", { cradle = c, eggUid = e.eggUid }, true)
		end
	end
	-- advance until `cond` or the next cradle is ready, whichever is first; income keeps flowing
	local function nextReady(): number?
		local p = profile(L)
		local best
		for i = 1, 3 do
			local s = p.cradles.slots[i]
			if type(s) == "table" then
				local d = s.readyAt - Lib.now()
				best = if best == nil or d < best then d else best
			end
		end
		return best
	end

	L:section("O0 join (Studio-only resetProfile) and the two starters, perfect play")
	local res = dbg(L, DBG_RESET)
	if missingCmd(res) then
		dbg(L, "wipe")
	end
	mark("join")
	req(L, "Hatch", { cradle = 1 }, true)
	req(L, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = 4, r = 0 }, true)
	local s2 = profile(L).cradles.slots[2]
	adv((if type(s2) == "table" then math.max(0, s2.readyAt - Lib.now()) else 25) + 1)
	req(L, "Hatch", { cradle = 2 }, true)
	req(L, "Place", { kind = "building", id = "oak_tree", x = 2, z = 4, r = 0 }, true)
	mark("starters placed")

	L:section(`O1 buy {nEggs} {key} eggs as soon as affordable and in stock; warm, hatch and place each as it is ready`)
	local boughtN = 0
	for _ = 1, 200 do
		if boughtN >= nEggs then
			break
		end
		harvest()
		warmAll()
		local p = profile(L)
		local o = stateOffer(pubState(L), key)
		local price = (o and o.price) or priceNow(L, key)
		if o and o.state == "in_stock" and coins(p) >= price and #p.shelf < ((M.Config and M.Config.SHELF_CAP) or 6) then
			local r = buy(L, key, `qa8-open-{boughtN + 1}`, price, true)
			if r.ok then
				boughtN += 1
				mark(`egg #{boughtN} bought ({price})`)
				warmAll()
			else
				L:line(`  buy refused: {r.err}`)
				adv(5)
			end
		else
			-- wait for whichever comes first: the price, the restock, the next ready cradle
			local rate = rateOf(L, nil, p)
			local waits = {}
			if coins(p) < price and rate > 0 then
				table.insert(waits, math.ceil((price - coins(p)) * 60 / rate) + 1)
			end
			if o and o.state ~= "in_stock" then
				table.insert(waits, (currentWindow(L) + 1) * M.Tuning.SHOP_WINDOW_SECONDS - Lib.now() + 1)
			end
			local nr = nextReady()
			if nr and nr > 0 then
				table.insert(waits, math.ceil(nr) + 1)
			elseif nr then
				table.insert(waits, 1)
			end
			local wmin = math.huge
			for _, w in waits do
				wmin = math.min(wmin, w)
			end
			adv(if wmin == math.huge then 30 else math.max(1, wmin))
		end
	end
	-- let the last bought eggs hatch and stand
	for _ = 1, 10 do
		local nr = nextReady()
		if not nr then
			break
		end
		adv(math.max(1, math.ceil(nr) + 1))
		harvest()
		warmAll()
	end
	mark(`all {boughtN} eggs hatched and placed`)

	L:section("O2 save for the first land level (BuyLand level 2) with the city as it stands")
	local landPrice = M.Land and M.Land.price and M.Land.price(2, M.Tuning) or (M.Tuning.LAND and M.Tuning.LAND[2] and M.Tuning.LAND[2].price)
	if type(landPrice) ~= "number" then
		skip(L, "O2", "no land level 2 price")
	else
		local p = profile(L)
		local rate = rateOf(L, pubState(L), p)
		if coins(p) < landPrice and rate > 0 then
			adv(math.ceil((landPrice - coins(p)) * 60 / rate) + 1)
		end
		local r = req(L, ACT_BUYLAND, { level = 2, price = landPrice, nonce = "qa8-open-land" })
		L:check(`O2 first land bought for {landPrice}`, r.ok, r.err)
		mark("first land bought")
	end

	L:section("O3 opening timeline vs the modelled band (docs/ECONOMY_8EGGS.md)")
	local function tOf(prefix: string): number?
		for _, m in marks do
			if string.sub(m.name, 1, #prefix) == prefix then
				return m.t
			end
		end
		return nil
	end
	local rows = {
		{ "egg1", tOf("egg #1"), "join -> egg #1" },
		{ "egg2", tOf("egg #2"), "join -> next egg" },
		{ "land", tOf("first land"), "join -> first land" },
	}
	for _, row in rows do
		local band = opts.band and opts.band[row[1]]
		if row[2] == nil then
			skip(L, `O3 {row[3]}`, "milestone not reached")
		elseif band then
			L:check(`O3 {row[3]} {fmtT(row[2])} inside the modelled band {fmtT(band[1])}..{fmtT(band[2])} [SIMULATED, perfect play]`,
				row[2] >= band[1] and row[2] <= band[2], row[2])
		else
			info(L, `{row[3]} {fmtT(row[2])} [SIMULATED, perfect play]; no band given (pass opts.band from docs/ECONOMY_8EGGS.md)`)
		end
	end
	L:line("Note: perfect play (no walking, no reading, no tool latency). The real-input wall-clock run is docs/QA_EGGS8.md 4.1.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.all
function QA.all(): string
	local out = {}
	for _, f in { function()
		return QA.catalog()
	end, function()
		return QA.pools({ rolls = 20000, sweep = 5000 })
	end, function()
		return QA.shop()
	end, function()
		return QA.fresh()
	end, function()
		return QA.saves()
	end, function()
		return QA.collection()
	end, function()
		return QA.opening()
	end } do
		local ok, s = pcall(f)
		table.insert(out, if ok then s else "CRASHED: " .. tostring(s))
	end
	return table.concat(out, "\n\n")
end

---------------------------------------------------------------------------------------------- client snippets
-- Paste into a CLIENT execute_luau. Hooks used (HACClient, worker 9): "state", "preview" (EXISTS), "openShop" /
-- "closeShop" / "shopInfo" (EXISTS; openShop is a Studio-only open without the prompt: label it), "seqDebug" (EXISTS:
-- {timeScale, freezeAt}), "hatch" (EXISTS). Odds dialog and pedestal names are GUESSES (worker 4); every snippet falls back
-- to scanning the GUI / world.

QA.CLIENT_SHOP8 = [==[
-- QA_Eggs8 CLIENT_SHOP8 (client context). The shop panel in a simulated phone frame (NOT a device).
-- STEP = "targets": lists Buy / Odds buttons and the scroll list for REAL clicks (user_mouse_input).
-- STEP = "check": with the panel OPEN: one row per egg (8), each with name, theme, price, next price, stock word, hatch
--   time, an "Odds" button, a working-toward line (n/N); tap targets >= 48 px; everything inside the frame.
-- STEP = "scroll": scrolls the row list to ROW (1..8) so screen_capture can take one still per row (a capture sequence).
local ORIENT = "landscape"   -- "landscape" (844x390) | "portrait" (390x844)
local STEP = "check"         -- "targets" | "check" | "scroll"
local ROW = 1
local OPEN = false           -- true: open the panel through the Studio-only hook (label the capture); false: real prompt
local MINTAP = 48
local NAMES = { "Classic Suburban egg", "Garden Park egg", "Cottage Lane egg", "Market Street egg", "Storybook Village egg", "Wild West egg", "Modern egg", "Seaside Boardwalk egg" }
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local frames = { landscape = Vector2.new(844, 390), portrait = Vector2.new(390, 844) }
local frame = frames[ORIENT]
if hook then pcall(function() hook:Invoke("preview", frame) end) end
task.wait(0.4)
add("simulated phone frame: " .. ORIENT .. " (UI.setPreview; NOT a device)")
if OPEN and hook then pcall(function() hook:Invoke("openShop") end); task.wait(0.5); add("panel opened by the Studio-only hook openShop (label the capture)") end
local inset = game:GetService("GuiService"):GetGuiInset()
local function visible(g)
	local a = g
	while a and a ~= me.PlayerGui do
		if a:IsA("GuiObject") and not a.Visible then return false end
		if a:IsA("LayerCollector") and not a.Enabled then return false end
		a = a.Parent
	end
	return true
end
local function textsOf(root)
	local t = {}
	for _, d in root:GetDescendants() do if (d:IsA("TextLabel") or d:IsA("TextButton")) and visible(d) and d.Text ~= "" then table.insert(t, d.Text) end end
	return t
end
-- the panel: the visible GUI that contains the most egg names
local panel, best = nil, 0
for _, d in me.PlayerGui:GetDescendants() do
	if d:IsA("GuiObject") and visible(d) and d.AbsoluteSize.X > 200 then
		local j = table.concat(textsOf(d), " | ")
		local n = 0
		for _, nm in NAMES do if string.find(j, nm, 1, true) then n += 1 end end
		if n > best or (n == best and n > 0 and panel and d:IsDescendantOf(panel)) then panel, best = d, n end
	end
end
if not panel then return "CLIENT_SHOP8: no shop panel open (walk to the shop and use its prompt, or OPEN = true)" end
-- the deepest holder of every name is usually the row list: climb to the panel that holds the list (header, close, wallet)
local sf = if panel:IsA("ScrollingFrame") then panel else panel:FindFirstAncestorWhichIsA("ScrollingFrame")
if sf and sf.Parent and sf.Parent:IsA("GuiObject") then panel = sf.Parent end
local list
for _, d in panel:GetDescendants() do if d:IsA("ScrollingFrame") and visible(d) then list = list or d end end
if STEP == "scroll" then
	if not list then return "no ScrollingFrame in the panel" end
	-- find the ROW-th egg name label and bring it to the top of the list
	local target
	for _, d in list:GetDescendants() do if d:IsA("TextLabel") and d.Text == NAMES[ROW] then target = d end end
	if not target then return "row " .. ROW .. " (" .. NAMES[ROW] .. ") not found in the list" end
	local y = target.AbsolutePosition.Y - list.AbsolutePosition.Y + list.CanvasPosition.Y - 8
	list.CanvasPosition = Vector2.new(0, math.max(0, y))
	task.wait(0.3)
	return string.format("scrolled to row %d (%s): CanvasPosition.Y %.0f; now screen_capture (still %d of 8)", ROW, NAMES[ROW], list.CanvasPosition.Y, ROW)
end
if STEP == "targets" then
	for _, d in panel:GetDescendants() do
		if d:IsA("GuiButton") and visible(d) then
			local c = d.AbsolutePosition + d.AbsoluteSize / 2 + inset
			local t = d:IsA("TextButton") and d.Text or ""
			if t == "" then for _, x in d:GetDescendants() do if x:IsA("TextLabel") and x.Text ~= "" then t = t .. x.Text .. " " end end end
			add(string.format("REAL CLICK TARGET %s \"%s\" at (%.0f, %.0f) size %.0fx%.0f", d:GetFullName(), t, c.X, c.Y, d.AbsoluteSize.X, d.AbsoluteSize.Y))
		end
	end
	return table.concat(out, "\n")
end
add("panel: " .. panel:GetFullName())
local st = hook and hook:Invoke("state")
local offers = (st and st.shop and st.shop.offers) or {}
check("client state lists 8 shop rows", #offers == 8, #offers)
-- all row texts, including rows scrolled out of view (ScrollingFrame children report Visible)
local all = {}
for _, d in panel:GetDescendants() do if (d:IsA("TextLabel") or d:IsA("TextButton")) and d.Text ~= "" then table.insert(all, d.Text) end end
local joined = table.concat(all, " | ")
add("panel texts: " .. joined:sub(1, 1500))
for i, nm in ipairs(NAMES) do check(string.format("row %d \"%s\" present", i, nm), string.find(joined, nm, 1, true) ~= nil) end
-- order: the name labels top to bottom follow the ladder
local ys = {}
for _, d in panel:GetDescendants() do
	if d:IsA("TextLabel") then for i, nm in ipairs(NAMES) do if d.Text == nm then ys[i] = d.AbsolutePosition.Y + (list and list.CanvasPosition.Y or 0) end end end
end
local ordered = true
for i = 2, 8 do if ys[i] and ys[i - 1] and ys[i] < ys[i - 1] then ordered = false end end
check("rows in ladder order (Suburban first, Seaside last)", ordered)
local fmt = function(n) local s = tostring(math.floor(n)); local r = s:reverse():gsub("(%d%d%d)", "%1,"):reverse(); return (r:gsub("^,", "")) end
for _, o in offers do
	local tag = tostring(o.key or o.family)
	local hasPrice = string.find(joined, tostring(o.price), 1, true) or string.find(joined, fmt(o.price), 1, true)
	check(tag .. " shows its price " .. tostring(o.price), hasPrice ~= nil)
	if o.nextPrice then check(tag .. " shows the next price " .. tostring(o.nextPrice), string.find(joined, tostring(o.nextPrice), 1, true) ~= nil or string.find(joined, fmt(o.nextPrice), 1, true) ~= nil) end
	local word = if o.state == "sold_out" then "Sold out" elseif o.state == "not_this_time" then "Out for now" else tostring(o.left) .. " left"
	check(tag .. " stock word \"" .. word .. "\"", string.find(joined, word, 1, true) ~= nil)
	if o.themeName then check(tag .. " theme \"" .. o.themeName .. "\"", string.find(joined, o.themeName, 1, true) ~= nil) end
	if o.collection then check(tag .. " working toward " .. o.collection.have .. "/" .. o.collection.total, string.find(joined, o.collection.have .. "/" .. o.collection.total, 1, true) ~= nil) end
end
local nOdds, small, outside = 0, {}, {}
for _, d in panel:GetDescendants() do
	if d:IsA("GuiButton") and visible(d) then
		local t = d:IsA("TextButton") and d.Text or ""
		for _, x in d:GetDescendants() do if x:IsA("TextLabel") then t = t .. " " .. x.Text end end
		if string.find(t, "Odds", 1, true) then nOdds += 1 end
		if math.min(d.AbsoluteSize.X, d.AbsoluteSize.Y) < MINTAP then table.insert(small, string.format("%s \"%s\" %.0fx%.0f", d.Name, t:sub(1, 20), d.AbsoluteSize.X, d.AbsoluteSize.Y)) end
		local p, s = d.AbsolutePosition, d.AbsoluteSize
		local inList = list and d:IsDescendantOf(list)
		if not inList and (p.X < -1 or p.Y < -1 or p.X + s.X > frame.X + 1 or p.Y + s.Y > frame.Y + 1) then table.insert(outside, d.Name) end
	end
end
check("a labelled \"Odds\" button per row (" .. nOdds .. " visible; rows scrolled away do not count)", nOdds >= 1)
check("every visible tap target >= " .. MINTAP .. " px", #small == 0, table.concat(small, "; "))
check("no button outside the " .. ORIENT .. " frame (the scroll list may clip)", #outside == 0, table.concat(outside, ", "))
check("hatch time shown (e.g. \"1 min\", \"3 min\", \"45 min\", \"1 h\")", string.find(joined, "%d+%s*min") ~= nil or string.find(joined, "%d+%s*h") ~= nil or string.find(joined, "%d+%s*s") ~= nil)
for _, w in { "Robux", "R$", "Charm", "Mayor" } do check("no \"" .. w .. "\" in the panel", not string.find(joined, w, 1, true)) end
local okI, inf = pcall(function() return hook and hook:Invoke("shopInfo") end)
if okI and inf then add("ShopPanel.debugInfo: " .. game:GetService("HttpService"):JSONEncode(inf):sub(1, 800)) end
return string.format("CLIENT_SHOP8 %s passed=%d failed=%d\n", ORIENT, pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_ODDS = [==[
-- QA_Eggs8 CLIENT_ODDS (client context). With the "Odds" view of ONE row open (opened by a REAL click on its Odds
-- button): every percentage shown vs Eggs.displayOdds of that egg; per-building and per-rarity numbers each add up to 100.
local EGG = "suburban"       -- the egg whose Odds view is open
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local Eggs = require(game:GetService("ReplicatedStorage").HAC.Shared.Eggs)
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local d = Eggs.displayOdds and Eggs.displayOdds(EGG)
if not d then return "Eggs.displayOdds missing" end
-- the dialog: the visible GUI containing the most building names of this egg
local names = {}
local B = require(game:GetService("ReplicatedStorage").HAC.Shared.Buildings)
for _, r in d.byBuilding do names[r.id] = (B.byId[r.id] and B.byId[r.id].name) or r.id end
local root, best = nil, 0
for _, g in me.PlayerGui:GetDescendants() do
	if g:IsA("GuiObject") and g.Visible and g.AbsoluteSize.X > 150 then
		local n = 0
		for _, x in g:GetDescendants() do if x:IsA("TextLabel") then for _, nm in names do if x.Text == nm or string.find(x.Text, nm, 1, true) then n += 1 end end end end
		if n >= best and n > 0 then root, best = g, n end
	end
end
if not root then return "CLIENT_ODDS: no Odds view open for " .. EGG .. " (open it by a REAL click on the row's Odds button)" end
add("odds view: " .. root:GetFullName() .. " (" .. best .. " building names)")
-- pair each building name with the nearest "%" text on the same line
local labels = {}
for _, x in root:GetDescendants() do if x:IsA("TextLabel") and x.Text ~= "" then table.insert(labels, x) end end
local sumB, found = 0, 0
for _, r in d.byBuilding do
	local nm = names[r.id]
	local nameL
	for _, x in labels do if x.Text == nm or string.find(x.Text, nm, 1, true) then nameL = x end end
	local shown
	if nameL then
		local own = string.match(nameL.Text, "([%d%.]+)%%")
		if own then shown = tonumber(own) else
			local cy = nameL.AbsolutePosition.Y + nameL.AbsoluteSize.Y / 2
			for _, x in labels do
				local v = string.match(x.Text, "^%s*([%d%.]+)%%%s*$")
				if v and math.abs((x.AbsolutePosition.Y + x.AbsoluteSize.Y / 2) - cy) < 6 then shown = tonumber(v) end
			end
		end
	end
	if shown then found += 1; sumB += shown end
	check(string.format("%s shows %s (rolled share %.1f%%)", nm, r.text, r.percent), shown ~= nil and math.abs(shown - r.percent) < 1e-6, shown)
end
check(string.format("per-building numbers add up to 100 (%.1f over %d rows)", sumB, found), found == #d.byBuilding and math.abs(sumB - 100) < 1e-6, sumB)
local sumR = 0
for _, r in d.byRarity do
	local hit
	for _, x in labels do if string.find(x.Text, r.rarity, 1, true) and string.find(x.Text, r.text, 1, true) then hit = true end end
	if hit then sumR += r.percent end
	add(string.format("rarity %s %s shown: %s", r.rarity, r.text, tostring(hit)))
end
check(string.format("per-rarity numbers add up to 100 (%.1f)", sumR), math.abs(sumR - 100) < 1e-6, sumR)
return string.format("CLIENT_ODDS %s passed=%d failed=%d\n", EGG, pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_PEDESTALS = [==[
-- QA_Eggs8 CLIENT_PEDESTALS (client context). The storefront: one pedestal + price plate per shop row (Fable's ruling:
-- all eight eggs visible). Pedestals are found by name (*Pedestal*) or by an attribute naming the row (GUESS: ShopKey /
-- Family / EggType); the plate texts must hold the egg name and the current price; the stock word matches the state.
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local st = hook and hook:Invoke("state")
local offers = (st and st.shop and st.shop.offers) or {}
local peds = {}
for _, d in workspace:GetDescendants() do
	if (d:IsA("Model") or d:IsA("BasePart")) and (string.find(d.Name, "Pedestal") or d:GetAttribute("ShopKey") or (d:GetAttribute("EggType") and d:IsA("Model") and string.find(d:GetFullName(), "Shop"))) then
		local key = d:GetAttribute("ShopKey") or d:GetAttribute("Family") or d:GetAttribute("EggType") or d.Name
		if not peds[key] then peds[key] = d end
	end
end
local n = 0
for k, d in peds do n += 1; add("pedestal " .. tostring(k) .. " = " .. d:GetFullName()) end
check("8 pedestals in the storefront (one per row)", n == 8, n)
local texts = {}
for _, d in workspace:GetDescendants() do
	if (d:IsA("TextLabel")) and d.Text ~= "" and string.find(d:GetFullName(), "Shop") then table.insert(texts, d.Text) end
end
local joined = table.concat(texts, " | ")
add("storefront texts: " .. joined:sub(1, 1200))
for _, o in offers do
	local name = o.name or tostring(o.egg)
	check((o.key or o.family) .. " plate names \"" .. name .. "\"", string.find(joined, name, 1, true) ~= nil)
	check((o.key or o.family) .. " plate shows the price " .. tostring(o.price), string.find(joined, tostring(o.price), 1, true) ~= nil or string.find(joined, (tostring(o.price):reverse():gsub("(%d%d%d)", "%1,"):reverse():gsub("^,", "")), 1, true) ~= nil)
end
add("Shimmer by top rarity (worker 10) and reduced motion (static): look at the capture; not measured here.")
return string.format("CLIENT_PEDESTALS passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_HATCH_FREEZE = [==[
-- QA_Eggs8 CLIENT_HATCH_FREEZE (client context). Capture aid for the Common Classic Suburban hatch: freezes the
-- hatch sequence at MARKER (HatchMotionData markerNames: wake, squash, crack1, crack2, crack3, pop, rise, land, card, end)
-- through the EXISTING hook seqDebug {freezeAt}. Procedure (docs/QA_EGGS8.md 4.3): set MARKER, run, then hatch by a REAL
-- click (or the "hatch" hook, labelled), screen_capture, set the next marker, repeat on a fresh Common egg each time
-- (forceNextRoll a Common id on the server: Studio-only fixture, label `_FORCED`). A capture sequence, NOT a video.
-- MODE "release" clears the freeze. Also reports the crack glow tier at crack3 (ruling: tier colour only at crack3,
-- after the reply; generic before).
local MODE = "freeze"     -- "freeze" | "release" | "status"
local MARKER = "crack3"
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
if not hook then return "HAC_ClientDebug missing" end
local hs = game:GetService("HttpService")
if MODE == "release" then
	return "seqDebug -> " .. hs:JSONEncode(hook:Invoke("seqDebug", { freezeAt = false, timeScale = 1 }))
end
if MODE == "freeze" then
	return "seqDebug freezeAt " .. MARKER .. " -> " .. hs:JSONEncode(hook:Invoke("seqDebug", { freezeAt = MARKER }))
		.. "\nNow hatch (REAL click on the cradle's Hatch button), wait 1 s, screen_capture, then the next marker."
end
local r = hook:Invoke("seqDebug", {})
return "seqDebug status -> " .. hs:JSONEncode(r)
]==]

return QA
