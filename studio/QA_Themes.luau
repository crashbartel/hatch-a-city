-- QA for the themes pass (T8): inventory, plot expansion, City Level, themed eggs, signature moments, busy plot.
-- Plan, pass criteria and evidence names: docs/QA_THEMES.md. Contract: docs/THEMES_PASS.md. Studio-only.
-- Every recipe returns a text log; save it under evidence/2026-11-12/themes/qa/.
--   local QA = require(game.ServerStorage.HAC_Recipes.QA_Themes)
--   QA.pools({rolls = 10000})  Edit or Play (any context): forced-seed rolls through a module copy of Rules.apply("Hatch")
--                              (deterministic stratified sweep + a seeded Random run) for every themed and classic egg:
--                              theme purity, frequencies vs the weight table, displayed odds, forceNextRoll support
--   QA.onboarding()            Play, SERVER: Studio-only resetProfile -> the two-starter tutorial by server Requests:
--                              exactly two eggs, no decor step, no free decor, no themed egg (real input: QA_THEMES.md 4.1)
--   QA.saves()                 Play, SERVER: every fixture through the real join path: eggs, buildings, placed decor now
--                              owned, stamps, coins, Maple Lane's 3rd cradle, back-filled City Level; idempotent migrate
--                              (module copy); reconnect twice never grants or lowers anything; slots 1 / 4 / 6
--   QA.land()                  Play, SERVER: G = every land level on every slot measured against the LIVE world (overlap
--                              boxes, neighbour gaps, ground); P = BuyLand paths (skip a level, not enough coins,
--                              price_changed, double click, same nonce, lost reply + retry, max level), items at the
--                              extreme cells, reconnect, assignPlot to all six slots
--   QA.cityLevel()             Play, SERVER: no XP from move / store / re-place; storing everything never lowers the level;
--                              commons-only path to the 3rd cradle; leaderboard "City Level" value
--   QA.signatures()            Play, SERVER: signature event exactly once per id on first Place; never on Store / re-Place /
--                              Move / 2nd copy / reconnect / load (module-copy onLoad)
--   QA.purchases()             Play, SERVER: themed egg stock rotation (absent / present), price ladder, allowance, first
--                              themed hatch 300 s then 2700 s, themed hatch stays on theme; tiered blueprint picks
--   QA.busy(opts)              Play, SERVER: largest land filled with the tallest buildings (Celestial first) on the own
--                              plot; census; optional SIMULATED busy server (opts.others = true: model clones on the other
--                              five plots); then QA.CLIENT_PERF_THEMES on the client. QA.cleanup() removes the clones.
--   QA.twoClient(opts)         multiplayer test SERVER: City Level / land per player, leaderboard EXPECT lines; optional
--                              opts.buyLandAs = i, opts.signatureAs = i (observer check on the other client)
--   QA.all()                   pools + onboarding + saves + land + cityLevel + signatures + purchases (one player; overwrites
--                              the in-memory profile)
--   QA.CLIENT_INVENTORY, CLIENT_LAND, CLIENT_BUILDVIEW_LAND, CLIENT_SIGNATURE, CLIENT_TEXTSCAN, CLIENT_PERF_THEMES: source
--                              strings; print one from the server and paste it into a CLIENT execute_luau (CONFIG lines).
-- Fail-soft: a missing debug command, module, field, action or folder gives a SKIP / WARN line, never a crash. Names marked
-- GUESS come from the contract while T1-T7 were still writing; the lead reconciles them (docs/QA_THEMES.md section 7).
-- Labels (docs/QA_THEMES.md section 1): server Request, SIMULATED clock, Studio-only fixture, grant (Studio-only),
-- SIMULATED network, module copy, SIMULATED busy server, two real clients. Recipes OVERWRITE the player's in-memory profile.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")

local Lib = require(script.Parent.QA_Lib)

local QA = {}

---------------------------------------------------------------------------------------------- names (GUESS = reconcile)
local ACT_BUYLAND = "BuyLand" -- contract 5: BuyLand {level, price, nonce?}
local DBG_RESET = "resetProfile" -- exists (economy pass); falls back to "wipe"
local EV_SIGNATURE = "signature" -- contract 8: result.events {kind = "signature", id, x, z}
local LB_LEVEL_ATTRS = { "CityLevel", "Level", "Charm" } -- GUESS: leaderboard entry attribute holding the City Level
local LAND_PART_HINTS = { "Land", "Locked", "Expansion", "Strip" } -- GUESS: T2's land parts under a plot (excluded from overlap)
local THEMES = { "wildwest", "modern" }
local THEME_SHOP = { wildwest = "WildWest", modern = "Modern" } -- Tuning.SHOP keys
local CLASSIC_RANDOM = { "sprout", "cozy", "market" }
local RARITY_PCT = { Rare = 35, Legendary = 11, Mythic = 3.5, Celestial = 0.5 } -- per building, contract 4
local PICK_COST = { Rare = 12, Legendary = 30, Mythic = 80, Celestial = 200 } -- contract 4 (Tuning.THEME_PICK_COST wins)
local COMMONS = { "cozy_cottage", "brick_rowhouse", "oak_tree", "flower_garden", "corner_bakery", "fruit_stand" }
-- contract section 2: id, theme, family, rarity, signature
local CATALOG = {
	{ "ww_adobe_casita", "wildwest", "Home", "Rare" }, { "ww_general_store", "wildwest", "Shop", "Rare" },
	{ "ww_pueblo_tower", "wildwest", "Home", "Legendary" }, { "ww_soda_parlor", "wildwest", "Shop", "Legendary" },
	{ "ww_goldwind_mill", "wildwest", "Green", "Mythic", "mill_unfold" }, { "ww_sunset_depot", "wildwest", "Shop", "Mythic", "depot_lanterns" },
	{ "ww_starfall_lodge", "wildwest", "Home", "Celestial", "lodge_stack" },
	{ "ww_sunstone_observatory", "wildwest", "Green", "Celestial", "observatory_open" },
	{ "md_maple_bungalow", "modern", "Home", "Rare" }, { "md_corner_cafe", "modern", "Shop", "Rare" },
	{ "md_balcony_row", "modern", "Home", "Legendary" }, { "md_pocket_park", "modern", "Green", "Legendary" },
	{ "md_lantern_lofts", "modern", "Home", "Mythic", "lofts_lightup" }, { "md_skylight_market", "modern", "Shop", "Mythic", "market_unfold" },
	{ "md_aurora_tower", "modern", "Home", "Celestial", "tower_rise" }, { "md_garden_spire", "modern", "Green", "Celestial", "spire_bloom" },
}
-- grid mode aware (docs/GRID_NOTES.md): cell / half plot from the shared Grid (LEGACY / A 8 and 32, B 6 and 24)
local GridMod = (function(): any
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local g = hac and hac:FindFirstChild("Shared") and hac.Shared:FindFirstChild("Grid")
	local ok, m = pcall(function()
		return require(g :: ModuleScript)
	end)
	return if ok then m else nil
end)()
assert(GridMod ~= nil, "QA_Themes needs ReplicatedStorage.HAC.Shared.Grid (sync src first)")
local CELL, HALF = GridMod.CELL_STUDS, GridMod.HALF
local NEIGHBOUR_GAP = 4
local ENVELOPE_H = 28 -- Celestial height 27 + margin (overlap box height above the floor)
local OBSERVER_RANGE = 80

local CONTRACT_BY_ID: { [string]: any } = {}
local SIGNATURE_IDS: { string } = {}
for _, c in CATALOG do
	CONTRACT_BY_ID[c[1]] = { id = c[1], theme = c[2], family = c[3], rarity = c[4], signature = c[5] }
	if c[5] then
		table.insert(SIGNATURE_IDS, c[1])
	end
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

local function loadFixture(L: any, name: string): any
	local res = dbg(L, "loadFixture", name, nil, true)
	L:line(`loadFixture({name}) [Studio-only fixture] -> ok={res and res.ok} err={res and res.err}`)
	return res
end

local function grant(L: any, spec: any): boolean
	local res = dbg(L, "grant", spec)
	return type(res) == "table" and res.ok == true
end

-- wallet to exactly n coins: Studio-only setCoins (wallet only), else grant
local function setCoins(L: any, n: number): boolean
	local res = dbg(L, "setCoins", n)
	if type(res) == "table" and res.ok then
		return true
	end
	local p = profile(L)
	local have = (p and p.coins) or 0
	if have < n then
		grant(L, { coins = n - have })
	end
	p = profile(L)
	return p ~= nil and (p.coins or 0) >= n
end

---------------------------------------------------------------------------------------------- pure helpers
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
		return a == b or (a ~= a and b ~= b)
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

-- first differing key path (for FAIL details)
local function firstDiff(a: any, b: any, path: string?): string?
	local p = path or ""
	if type(a) ~= type(b) then
		return `{p}: {typeof(a)} vs {typeof(b)}`
	end
	if type(a) ~= "table" then
		return if a == b then nil else `{p}: {tostring(a)} vs {tostring(b)}`
	end
	for k, v in a do
		local d = firstDiff(v, b[k], p .. "." .. tostring(k))
		if d then
			return d
		end
	end
	for k in b do
		if a[k] == nil then
			return p .. "." .. tostring(k) .. ": missing vs " .. tostring(b[k])
		end
	end
	return nil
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

local function coins(p: any): number
	return (p and tonumber(p.coins)) or 0
end

local function lifetime(p: any): number
	return (p and tonumber(p.lifetimeCoins)) or 0
end

-- coins spent between two snapshots (income earned meanwhile added back)
local function spent(p0: any, p1: any): number
	return coins(p0) + (lifetime(p1) - lifetime(p0)) - coins(p1)
end

local function landLevel(p: any): number
	return (p and type(p.land) == "table" and tonumber(p.land.level)) or 1
end

local function city(p: any): any
	return (p and type(p.city) == "table" and p.city) or {}
end

local function cityLevelOf(M: any, p: any): number
	if M.CityLevel and M.CityLevel.progress then
		local ok, pr = pcall(M.CityLevel.progress, city(p))
		if ok and type(pr) == "table" then
			return pr.level
		end
	end
	return tonumber(city(p).level) or -1
end

local function events(r: any): { any }
	return (r and type(r.result) == "table" and type(r.result.events) == "table" and r.result.events) or {}
end

local function countEvents(evs: { any }, kind: string, id: string?): number
	local n = 0
	for _, e in evs do
		if type(e) == "table" and e.kind == kind and (id == nil or e.id == id) then
			n += 1
		end
	end
	return n
end

local function decorPlaced(p: any): { [string]: number }
	local t = {}
	for _, d in (p and p.plot and p.plot.decor) or {} do
		t[d.id] = (t[d.id] or 0) + 1
	end
	return t
end

-- land levels as {{level, price, bounds = {x0, x1, z0, z1}}}: Land module first, else Tuning.LAND (contract shape)
local function landLevels(M: any): { any }
	if M.Land and M.Land.levels then
		local ok, lv = pcall(M.Land.levels, M.Tuning)
		if ok and type(lv) == "table" and #lv > 0 then
			return lv
		end
	end
	local out = {}
	for i, e in (M.Tuning and M.Tuning.LAND) or {} do
		local b = e.bounds or {}
		table.insert(out, { level = i, price = e.price, bounds = { x0 = b[1], x1 = b[2], z0 = b[3], z1 = b[4] } })
	end
	if #out == 0 then
		out[1] = { level = 1, price = 0, bounds = { x0 = 0, x1 = 7, z0 = 0, z1 = 7 } }
	end
	return out
end

local function boundsText(b: any): string
	return `x {b.x0}..{b.x1} z {b.z0}..{b.z1}`
end

local function cellsOf(b: any): number
	return (b.x1 - b.x0 + 1) * (b.z1 - b.z0 + 1)
end

-- plot-local stud centre of a cell (start-area origin: cell 0,0 -> -28, 0, -28; negative cells continue the grid)
local function localCell(x: number, z: number): Vector3
	return Vector3.new((x + 0.5) * CELL - HALF, 0, (z + 0.5) * CELL - HALF)
end

local function floorOf(plot: Instance?): BasePart?
	local f = plot and plot:FindFirstChild("Floor")
	return if f and f:IsA("BasePart") then f else nil
end

local function cellWorld(plot: Instance, x: number, z: number): Vector3?
	local f = floorOf(plot)
	return f and (f.CFrame * CFrame.new(0, 0.5, 0)):PointToWorldSpace(localCell(x, z))
end

local function findItem(plot: Instance?, x: number, z: number): Model?
	local items = plot and plot:FindFirstChild("Items")
	for _, m in (items and items:GetChildren()) or {} do
		if m:IsA("Model") and m:GetAttribute("CellX") == x and m:GetAttribute("CellZ") == z then
			return m
		end
	end
	return nil
end

local function plotsByNumber(): { [number]: Model }
	local out = {}
	local plots = workspace:FindFirstChild("HAC_World") and workspace.HAC_World:FindFirstChild("Plots")
	for _, p in (plots and plots:GetChildren()) or {} do
		local n = p:GetAttribute("PlotNumber")
		if p:IsA("Model") and type(n) == "number" then
			out[n] = p
		end
	end
	return out
end

local function occupied(p: any): { [string]: boolean }
	local t = {}
	for _, it in (p and p.plot and p.plot.items) or {} do
		t[`{it.x},{it.z}`] = true
	end
	for _, d in (p and p.plot and p.plot.decor) or {} do
		t[`{d.x},{d.z}`] = true
	end
	return t
end

-- free cells inside bounds b, farthest from the street first (low z), then left to right
local function freeCells(p: any, b: any, n: number): { { number } }
	local occ = occupied(p)
	local out = {}
	for z = b.z0, b.z1 do
		for x = b.x0, b.x1 do
			if not occ[`{x},{z}`] then
				table.insert(out, { x, z })
				if #out >= n then
					return out
				end
			end
		end
	end
	return out
end

local function catalogueIds(M: any, theme: string?): { string }
	local out = {}
	local B = M.Buildings
	for _, id in (B and B.order) or {} do
		local b = B.byId[id]
		local th = (b and b.theme) or "classic"
		if theme == nil or th == theme then
			table.insert(out, id)
		end
	end
	return out
end

-- Rules module copy (own require cache), initialised with the copies above. nil when it cannot init yet.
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

local function fixtureNames(L: any): { string }
	local names = {}
	local lst = dbg(L, "loadFixture", "?", nil, true)
	for _, n in (type(lst) == "table" and lst.names) or {} do
		table.insert(names, n)
	end
	if #names == 0 then
		local F = fixturesCopy()
		for n in (F and F.saves) or {} do
			table.insert(names, n)
		end
		table.sort(names)
	end
	return names
end

-- Store everything placed (buildings and decor) by server Requests
local function storeAll(L: any)
	local p = profile(L)
	for _, it in (p and p.plot.items) or {} do
		req(L, "Store", { x = it.x, z = it.z }, true)
	end
	p = profile(L)
	for _, d in (p and p.plot.decor) or {} do
		req(L, "Store", { x = d.x, z = d.z }, true)
	end
end

local function buyLand(L: any, level: number, price: number?, nonce: string?, quiet: boolean?): any
	return req(L, ACT_BUYLAND, { level = level, price = price, nonce = nonce }, quiet)
end

local function priceOf(M: any, level: number): number?
	for _, e in landLevels(M) do
		if e.level == level then
			return e.price
		end
	end
	return nil
end

local function actionExists(L: any, name: string): boolean
	local R = L.R or rulesCopy(L)
	L.R = R
	if R and type(R.ACTIONS) == "table" then
		return table.find(R.ACTIONS, name) ~= nil
	end
	return true -- unknown: try it (the server answers bad_action)
end

-- buy every land level up to `target` through real requests (setCoins = Studio-only fixture). Returns the level reached.
local function landTo(L: any, target: number): number
	for _ = 1, 10 do
		local p = profile(L)
		local cur = landLevel(p)
		if cur >= target then
			return cur
		end
		local price = priceOf(L.M, cur + 1)
		if not price then
			return cur
		end
		setCoins(L, price + 50)
		local r = buyLand(L, cur + 1, price, "qa-landTo-" .. tostring(cur + 1) .. "-" .. tostring(os.clock()), true)
		if not (r and r.ok) then
			L:line(`landTo: BuyLand {cur + 1} refused: {r and r.err}`)
			return cur
		end
	end
	return landLevel(profile(L))
end

---------------------------------------------------------------------------------------------- QA.pools
-- Forced-seed rolls: a module copy of Rules.apply("Hatch") with ctx.rand returning the seed (the roll is the FIRST
-- ctx.rand() call, RulesSpec 16). Sweep: rand = (i - 0.5) / N, i = 1..N (stratified: each id's count is within 1 of
-- N x its weight share). Seeded: Random.new(seed) (statistical: within 4 sigma + 1).
function QA.pools(opts: any?): string
	opts = opts or {}
	local N = opts.rolls or 10000
	local L = pureLog("QA_Themes.pools")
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
	L:line(`label: module copy (Rules.apply Hatch on a plain profile; forced-seed rand), {N} rolls per egg and method`)
	local uidN = 0
	-- N hatches of `egg`; seedOf(k) is the forced seed of hatch k (every ctx.rand() call of that hatch returns it)
	local function roll(egg: string, seedOf: (number) -> number): ({ [string]: number }, number)
		local p = R.newProfile(1000)
		p.tutorial = { step = "done", done = true }
		local seed = 0
		local ctx = {
			now = 1000,
			rand = function(): number
				return seed
			end,
			newUid = function(): string
				uidN += 1
				return "qa_pool_" .. uidN
			end,
			online = true,
			extra = { visitTargets = {}, selfUserId = 1, online = true },
		}
		local counts, errs = {}, 0
		for k = 1, N do
			seed = seedOf(k)
			p.cradles.slots[1] = { eggUid = "qa_egg_" .. k, eggType = egg, startedAt = 0, readyAt = 0 }
			local ok, r = pcall(R.apply, p, "Hatch", { cradle = 1 }, ctx)
			if ok and r and r.ok and r.result and r.result.buildingId then
				counts[r.result.buildingId] = (counts[r.result.buildingId] or 0) + 1
			else
				errs += 1
				if errs <= 3 then
					L:line(`  {egg} roll {k} refused: {if ok then (r and r.err) else r}`)
				end
			end
			if k % 2000 == 0 then
				task.wait()
			end
		end
		return counts, errs
	end

	local eggs = {}
	for _, t in THEMES do
		table.insert(eggs, t)
	end
	for _, e in CLASSIC_RANDOM do
		table.insert(eggs, e)
	end
	for _, egg in eggs do
		local themed = table.find(THEMES, egg) ~= nil
		local want = if themed then egg else "classic"
		L:section(`P {egg} ({if themed then "themed" else "classic"} egg)`)
		local def = M.Eggs.types and M.Eggs.types[egg]
		if not def then
			skip(L, `P {egg}`, "egg type not in Eggs.types yet (T4)")
			continue
		end
		-- expected shares from the weight table
		local total, share = 0, {}
		for _, w in def.weights do
			total += w.weight
		end
		for _, w in def.weights do
			share[w.id] = (share[w.id] or 0) + w.weight / total
		end
		-- allowed ids: the contract's 8 for a themed egg, every classic-theme building for a classic egg
		local allowed: { [string]: boolean } = {}
		if themed then
			for _, c in CATALOG do
				if c[2] == egg then
					allowed[c[1]] = true
				end
			end
		else
			-- Suburban pass: the classic 15 now carry the shop themes garden / cottage / marketstreet (CATALOG_8EGGS.md);
			-- a classic egg may hatch its own theme's classic buildings
			local eggTheme = M.Eggs.themeOf and M.Eggs.themeOf(egg) or nil
			if eggTheme then
				want = `classic ({eggTheme})`
			end
			for _, id in catalogueIds(M, nil) do
				local b = M.Buildings.byId[id]
				if b and (b.theme == nil or b.theme == "classic" or (eggTheme ~= nil and b.theme == eggTheme)) then
					allowed[id] = true
				end
			end
		end
		for id in share do
			L:check(`P {egg} weight table id {id} is {want}`, allowed[id] == true, M.Buildings.byId[id] and M.Buildings.byId[id].theme)
		end
		if themed then
			for id in allowed do
				L:check(`P {egg} can hatch {id}`, (share[id] or 0) > 0)
				local pct = RARITY_PCT[CONTRACT_BY_ID[id].rarity]
				local got = (share[id] or 0) * 100
				if math.abs(got - pct) > 1e-6 then
					warnL(L, `P {egg} {id} table share {got}% vs contract {pct}% (W4 may retune: docs/THEMES_SIM.md)`)
				end
			end
		end
		-- displayed odds = the roll's table
		if M.Eggs.odds then
			local okO, odds = pcall(M.Eggs.odds, egg)
			if okO and type(odds) == "table" then
				local same = true
				for _, o in odds do
					if math.abs(o.percent - (share[o.id] or 0) * 100) > 1e-6 then
						same = false
					end
				end
				L:check(`P {egg} Eggs.odds equals the weight table`, same)
			end
		end

		-- sweep: seed (k - 0.5) / N (stratified); each id's count is within 1 of N x its share
		local counts, errs = roll(egg, function(k: number): number
			return (k - 0.5) / N
		end)
		L:check(`P {egg} sweep: {N} hatches, none refused`, errs == 0, errs)
		local bad, parts = {}, {}
		for id, c in counts do
			table.insert(parts, `{id} {c}`)
			if not allowed[id] then
				table.insert(bad, id)
			end
		end
		table.sort(parts)
		L:line(`  sweep counts: {table.concat(parts, ", ")}`)
		L:check(`P {egg} sweep: only {want} ids`, #bad == 0, table.concat(bad, ", "))
		local off = {}
		for id, s in share do
			local c = counts[id] or 0
			if math.abs(c - N * s) > 1.01 then
				table.insert(off, `{id} {c} vs {N * s}`)
			end
		end
		L:check(`P {egg} sweep: each id within 1 of N x its weight share (the roll follows the table exactly)`, #off == 0, table.concat(off, "; "))

		-- seeded: Random.new(seed); per rarity within 4 sigma (+1) of the table
		local rng = Random.new(opts.seed or 20261112)
		counts, errs = roll(egg, function(_k: number): number
			return rng:NextNumber()
		end)
		L:check(`P {egg} seeded: {N} hatches, none refused`, errs == 0, errs)
		bad, off, parts = {}, {}, {}
		for id in counts do
			if not allowed[id] then
				table.insert(bad, id)
			end
		end
		local byR, expR = {}, {}
		for id, s in share do
			local b = M.Buildings.byId[id]
			local r = (b and b.rarity) or "?"
			expR[r] = (expR[r] or 0) + s
		end
		for id, c in counts do
			local b = M.Buildings.byId[id]
			local r = (b and b.rarity) or "?"
			byR[r] = (byR[r] or 0) + c
		end
		for r, s in expR do
			local c = byR[r] or 0
			local sigma = math.sqrt(N * s * (1 - s))
			table.insert(parts, string.format("%s %.2f%% (table %.2f%%)", r, c * 100 / N, s * 100))
			if math.abs(c - N * s) > 4 * sigma + 1 then
				table.insert(off, `{r} {c} vs {N * s}`)
			end
		end
		table.sort(parts)
		L:line(`  seeded observed by rarity: {table.concat(parts, ", ")}`)
		L:check(`P {egg} seeded: only {want} ids`, #bad == 0, table.concat(bad, ", "))
		L:check(`P {egg} seeded: rarity frequencies within 4 sigma of the table`, #off == 0, table.concat(off, "; "))

		-- forceNextRoll support (Studio-only captures): Rules.rollableEgg(id) must name this egg for themed ids
		if themed and R.rollableEgg then
			local miss = {}
			for id in allowed do
				local okR, e = pcall(R.rollableEgg, id)
				if not (okR and e == egg) then
					table.insert(miss, `{id}->{tostring(e)}`)
				end
			end
			if #miss > 0 then
				warnL(L, `P {egg} forceNextRoll cannot force themed ids (Rules.rollableEgg): {table.concat(miss, ", ")}; rarity captures then need a grant (label it)`)
			else
				L:check(`P {egg} forceNextRoll can force every {egg} id (rollableEgg)`, true)
			end
		end
	end
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.onboarding
-- The two-starter tutorial by server Requests (SIMULATED clock for waits). Real-input run: docs/QA_THEMES.md 4.1.
function QA.onboarding(): string
	local L = newLog("QA_Themes.onboarding")
	L:section("O0 Studio-only resetProfile (the real brand-new-player path)")
	local res = dbg(L, DBG_RESET)
	if missingCmd(res) then
		dbg(L, "wipe")
	end
	local p = profile(L)
	local held = eggUids(p)
	local types = {}
	for _, t in held do
		table.insert(types, t)
	end
	table.sort(types)
	L:check("O0 exactly two eggs: starter_cozy + starter_sprout", table.concat(types, ",") == "starter_cozy,starter_sprout", table.concat(types, ","))
	L:check("O0 no decor owned (decorOwned empty), no decor placed", Lib.count(p.decorOwned) == 0 and #p.plot.decor == 0, Lib.json(p.decorOwned))
	L:check("O0 land level 1", landLevel(p) == 1, landLevel(p))
	L:check("O0 City Level 1, xp 0", cityLevelOf(L.M, p) == 1 and (tonumber(city(p).xp) or 0) == 0, Lib.json(p.city))
	local steps = { p.tutorial.step }
	local function after(label: string)
		local q = profile(L)
		if steps[#steps] ~= q.tutorial.step then
			table.insert(steps, q.tutorial.step)
		end
		local decorWish = 0
		for _, slot in q.wishes or {} do
			for _, w in slot.list or {} do
				if w.kind == "decor" then
					decorWish += 1
				end
			end
		end
		L:check(`O after {label}: no decor granted (decorOwned {Lib.count(q.decorOwned)}), no decor wish ({decorWish}), step {q.tutorial.step}`,
			Lib.count(q.decorOwned) == 0 and decorWish == 0)
		return q
	end
	L:section("O1 tutorial by server Requests")
	local r = req(L, "Hatch", { cradle = 1 })
	L:check("O1 hatch starter cottage", r.ok and r.result and r.result.buildingId == "cozy_cottage", r.err)
	after("hatch cottage")
	r = req(L, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = 4, r = 0 })
	L:check("O1 place cottage", r.ok, r.err)
	after("place cottage")
	dbg(L, "advanceClock", 30)
	r = req(L, "Hatch", { cradle = 2 })
	L:check("O1 hatch starter sprout -> oak", r.ok and r.result and r.result.buildingId == "oak_tree", r.err)
	r = req(L, "Place", { kind = "building", id = "oak_tree", x = 2, z = 4, r = 0 })
	L:check("O1 place oak", r.ok, r.err)
	p = after("place oak")
	-- earn the first Sprout with the SIMULATED clock (no grant)
	-- Suburban pass: the cheapest row (Shop.families(Tuning)[1]: Suburban at 30), not the old key "Green"
	local cheapKey = (L.M.Shop and L.M.Shop.families and L.M.Tuning and L.M.Shop.families(L.M.Tuning)[1]) or "Green"
	local price = (L.M.Shop and select(2, pcall(L.M.Shop.price, cheapKey, 0, L.M.Tuning))) or 30
	if type(price) ~= "number" then
		price = 30
	end
	for _ = 1, 20 do
		if coins(profile(L)) >= price then
			break
		end
		dbg(L, "advanceClock", 15, nil, true)
	end
	p = after("earn coins (SIMULATED clock)")
	local okW = (L.M.Shop and L.M.Shop.lineup) and true or false
	if okW then
		r = req(L, "BuyEgg", { family = cheapKey, price = price, nonce = "qa-onb-1" })
		L:check(`O1 buy the first {cheapKey} egg with earned coins`, r.ok, r.err)
		p = after("buy egg")
		local egg = p.shelf[1]
		if egg then
			r = req(L, "LoadCradle", { cradle = 1, eggUid = egg.eggUid })
			L:check("O1 warm it in cradle 1", r.ok, r.err)
		end
		p = after("warm egg")
	end
	L:line("steps seen: " .. table.concat(steps, " -> "))
	L:check("O2 no decor step in the tutorial", not string.find(table.concat(steps, " "), "decor", 1, true), table.concat(steps, " "))
	L:check("O2 tutorial done", p.tutorial.done == true, p.tutorial.step)
	local themedEggs = 0
	for _, t in eggUids(p) do
		if table.find(THEMES, t) then
			themedEggs += 1
		end
	end
	L:check("O2 no themed egg given", themedEggs == 0, themedEggs)
	L:line("Client side (Inventory button, no tray, real input): QA_THEMES.md 4.1 + QA.CLIENT_INVENTORY.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.saves
function QA.saves(): string
	local L = newLog("QA_Themes.saves")
	local M = L.M
	local F = fixturesCopy()
	local R = rulesCopy(L)
	local names = fixtureNames(L)
	L:line("fixtures: " .. table.concat(names, ", "))
	local thirdLevel = (M.CityLevel and M.CityLevel.CRADLE3_LEVEL) or 3
	for _, name in names do
		L:section(`S {name} (Studio-only fixture through the real join path)`)
		local window = (M.Shop and M.Tuning) and select(2, pcall(M.Shop.windowIndex, Lib.now(), M.Tuning)) or nil
		local src = F and F.saves and F.saves[name] and F.saves[name](Lib.now() - (F.SAVED_AGO or 200), window)
		local res = loadFixture(L, name)
		if not L:check(`S {name}: loads`, res and res.ok, res and res.err) then
			continue
		end
		local p = profile(L)
		if not p then
			skip(L, `S {name}`, "no profile")
			continue
		end
		if src then
			local okE, why = sameKeys(eggUids(src), eggUids(p))
			L:check(`S {name}: eggs kept exactly, none added [{Lib.count(eggUids(src))}]`, okE, why)
			-- expanded_broken (Fixtures (o)): cells outside its land are REPAIRED by migrate: the oak (z -2) and the bakery
			-- (x 8) go back to storage, the hedge (z -1) back to the inventory (owned); the cottage stays. Nothing deleted.
			local broken = name == "expanded_broken"
			local wantItems = if broken then { { id = "cozy_cottage", x = 3, z = 4, r = 0 } } else src.plot.items
			local wantStorage = if broken then { oak_tree = 1, corner_bakery = 1 } else (src.storage or {})
			L:check(`S {name}: placed buildings kept (cells unchanged){if broken then " / out-of-land cells repaired" else ""}`, deepEq(wantItems, p.plot.items), firstDiff(wantItems, p.plot.items))
			L:check(`S {name}: storage kept{if broken then " (+ the 2 repaired buildings)" else ""}`, deepEq(wantStorage, p.storage or {}), firstDiff(wantStorage, p.storage or {}))
			local lostOwned = {}
			for id in src.owned or {} do
				if not p.owned[id] then
					table.insert(lostOwned, id)
				end
			end
			L:check(`S {name}: owned ids kept`, #lostOwned == 0, table.concat(lostOwned, ", "))
			local stampsOk = true
			for k, v in src.stamps or {} do
				if (p.stamps[k] or 0) ~= v then
					stampsOk = false
				end
			end
			L:check(`S {name}: stamps kept (family books)`, stampsOk, Lib.json(p.stamps))
			local wantDecor = if broken then {} else src.plot.decor
			L:check(`S {name}: placed decor kept{if broken then " (out-of-land hedge returned to the inventory)" else ""}`, deepEq(wantDecor, p.plot.decor), firstDiff(wantDecor, p.plot.decor))
			local econ = type(src.coins) == "number"
			if econ then
				L:check(`S {name}: economy-era wallet kept (>= saved)`, coins(p) >= src.coins and lifetime(p) >= (src.lifetimeCoins or 0), `{coins(p)} / {lifetime(p)}`)
			else
				L:check(`S {name}: pre-economy save: coins 0 (no back-pay)`, coins(p) <= 1, coins(p))
			end
			-- decor ownership: placed decor now owned, nothing extra (contract 7)
			-- a themes-era save that already has decorOwned keeps it (owned copies incl. placed, never fewer than placed)
			local placed = decorPlaced(src)
			if type(src.decorOwned) == "table" then
				for id, n in src.decorOwned do
					placed[id] = math.max(placed[id] or 0, n)
				end
			end
			local owned = p.decorOwned
			if type(owned) ~= "table" then
				skip(L, `S {name} decorOwned`, "profile has no decorOwned yet (T3)")
			else
				local okD, detail = true, {}
				for id, n in placed do
					if (owned[id] or 0) ~= n then
						okD = false
						table.insert(detail, `{id} owned {owned[id] or 0} placed {n}`)
					end
				end
				for id, n in owned do
					if (placed[id] or 0) ~= n then
						okD = false
						table.insert(detail, `{id} owned {n} placed {placed[id] or 0}`)
					end
				end
				L:check(`S {name}: decorOwned = placed decor exactly (owned copies incl. placed; no free decor)`, okD, table.concat(detail, "; "))
			end
			-- land
			local srcLand = (type(src.land) == "table" and src.land.level) or 1
			L:check(`S {name}: land level {srcLand} kept`, landLevel(p) == srcLand, landLevel(p))
			-- city
			local c = city(p)
			if type(p.city) ~= "table" then
				skip(L, `S {name} city`, "profile has no city yet (T3)")
			else
				local lv = cityLevelOf(M, p)
				local missing = {}
				for _, it in src.plot.items do
					if not (c.distinct and c.distinct[it.id]) then
						table.insert(missing, it.id)
					end
				end
				L:check(`S {name}: city.distinct holds every placed id (back-filled)`, #missing == 0, table.concat(missing, ", "))
				L:check(`S {name}: city.placedPeak >= placed now ({#p.plot.items})`, (tonumber(c.placedPeak) or 0) >= #p.plot.items, c.placedPeak)
				L:check(`S {name}: stored city.level = computed level {lv} (xp {c.xp})`, tonumber(c.level) == lv, c.level)
				if #src.plot.items > 0 then
					L:check(`S {name}: back-filled XP > 0`, (tonumber(c.xp) or 0) > 0, c.xp)
				end
				if src.goals and src.goals.mapleLane then
					L:check(`S {name}: Maple Lane save keeps the 3rd cradle (unlocked 3)`, p.cradles.unlocked == 3, p.cradles.unlocked)
					L:check(`S {name}: Maple Lane save granted at least City Level {thirdLevel}`, lv >= thirdLevel, lv)
				else
					L:check(`S {name}: cradles {p.cradles.unlocked} (3 only when City Level >= {thirdLevel})`,
						p.cradles.unlocked == (src.cradles.unlocked or 2) or (p.cradles.unlocked == 3 and lv >= thirdLevel), `level {lv}`)
				end
				local unseen = {}
				for _, it in src.plot.items do
					local b = M.Buildings and M.Buildings.byId[it.id]
					if b and b.signature and not (c.signatures and c.signatures[it.id]) then
						table.insert(unseen, it.id)
					end
				end
				L:check(`S {name}: placed signature buildings marked seen (never play on load)`, #unseen == 0, table.concat(unseen, ", "))
			end
			-- idempotent migrate (module copy): migrate(migrate(save)) == migrate(save)
			if R and R.migrate then
				local now = Lib.now()
				local ctx = { now = now, rand = function()
					return 0.5
				end, newUid = function()
					return "qa_mig"
				end }
				local a = deepCopy(src)
				local ok1, e1 = pcall(R.migrate, a, now, ctx)
				local b = deepCopy(a)
				local ok2, e2 = pcall(R.migrate, b, now, ctx)
				L:check(`S {name}: Rules.migrate is idempotent (module copy)`, ok1 and ok2 and deepEq(a, b), (not ok1 and e1) or (not ok2 and e2) or firstDiff(a, b))
				if type(a.city) == "table" and type(p.city) == "table" then
					L:check(`S {name}: module-copy migrate gives the same City Level as the live load`, cityLevelOf(M, a) == cityLevelOf(M, p),
						`{cityLevelOf(M, a)} vs {cityLevelOf(M, p)}`)
				end
			end
		else
			warnL(L, `S {name}: Fixtures module copy unavailable: identity checks skipped`)
		end
		-- reconnect twice: nothing granted, nothing lowered
		local snap = deepCopy(p)
		for k = 1, 2 do
			dbg(L, "reconnect", nil, nil, true)
			local q = profile(L)
			local okE, why = sameKeys(eggUids(snap), eggUids(q))
			L:check(`S {name}: reconnect {k}: same eggs`, okE, why)
			L:check(`S {name}: reconnect {k}: City Level not lower ({cityLevelOf(M, snap)} -> {cityLevelOf(M, q)}), xp not changed`,
				cityLevelOf(M, q) >= cityLevelOf(M, snap) and (tonumber(city(q).xp) or 0) == (tonumber(city(snap).xp) or 0),
				`xp {city(snap).xp} -> {city(q).xp}`)
			L:check(`S {name}: reconnect {k}: land, decorOwned, storage, stamps unchanged`, landLevel(q) == landLevel(snap)
				and deepEq(q.decorOwned or {}, snap.decorOwned or {}) and deepEq(q.storage or {}, snap.storage or {}) and deepEq(q.stamps or {}, snap.stamps or {}))
		end
	end

	L:section("SL slot moves: the same city in plot slots 1, 4, 6 (Studio-only fixture assignPlot)")
	local plot0 = L:plot()
	local home = plot0 and plot0:GetAttribute("PlotNumber")
	for _, fx in { "maple_lane", "post_tutorial" } do
		if not (loadFixture(L, fx) or {}).ok then
			continue
		end
		local p0 = profile(L)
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
			local p = profile(L)
			local plot = L:plot()
			local models = 0
			for _, m in (plot and plot.Items:GetChildren()) or {} do
				if m:IsA("Model") then
					models += 1
				end
			end
			L:check(`SL {fx} slot {n}: same items ({#p0.plot.items} models), City Level {cityLevelOf(M, p0)}, land {landLevel(p0)}, cradles {p0.cradles.unlocked}`,
				deepEq(p.plot.items, p0.plot.items) and models == #p0.plot.items and cityLevelOf(M, p) == cityLevelOf(M, p0)
					and landLevel(p) == landLevel(p0) and p.cradles.unlocked == p0.cradles.unlocked, `models {models} level {cityLevelOf(M, p)}`)
		end
	end
	if type(home) == "number" then
		dbg(L, "assignPlot", home)
	end
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.land
-- G: geometry from the LIVE world (BuildWorld + BuildStreet as built), per plot and land level. The box is the land
-- rectangle from just above the floor to ENVELOPE_H, shrunk 0.05 so touching edges do not count.
local function landBox(plot: Model, b: any): (CFrame?, Vector3?)
	local f = floorOf(plot)
	if not f then
		return nil, nil
	end
	local lx0, lx1 = b.x0 * CELL - HALF, (b.x1 + 1) * CELL - HALF
	local lz0, lz1 = b.z0 * CELL - HALF, (b.z1 + 1) * CELL - HALF
	local centre = Vector3.new((lx0 + lx1) / 2, 0.5 + 0.3 + ENVELOPE_H / 2, (lz0 + lz1) / 2)
	return f.CFrame * CFrame.new(centre), Vector3.new(lx1 - lx0 - 0.1, ENVELOPE_H, lz1 - lz0 - 0.1)
end

-- world XZ rectangle of a land level on a plot: {x0, x1, z0, z1}
local function worldRect(plot: Model, b: any): any?
	local f = floorOf(plot)
	if not f then
		return nil
	end
	local o = f.CFrame
	local a = o:PointToWorldSpace(Vector3.new(b.x0 * CELL - HALF, 0, b.z0 * CELL - HALF))
	local c = o:PointToWorldSpace(Vector3.new((b.x1 + 1) * CELL - HALF, 0, (b.z1 + 1) * CELL - HALF))
	return { x0 = math.min(a.X, c.X), x1 = math.max(a.X, c.X), z0 = math.min(a.Z, c.Z), z1 = math.max(a.Z, c.Z) }
end

local function rectGap(a: any, b: any): number
	local dx = math.max(b.x0 - a.x1, a.x0 - b.x1, 0)
	local dz = math.max(b.z0 - a.z1, a.z0 - b.z1, 0)
	if dx == 0 and dz == 0 then
		return -math.min(math.min(a.x1, b.x1) - math.max(a.x0, b.x0), math.min(a.z1, b.z1) - math.max(a.z0, b.z0))
	end
	return math.sqrt(dx * dx + dz * dz)
end

local function isLandPart(i: Instance): boolean
	for _, h in LAND_PART_HINTS do
		if string.find(i.Name, h, 1, true) then
			return true
		end
	end
	return false
end

local function geometry(L: any, levels: { any })
	local plots = plotsByNumber()
	local maxB = levels[#levels].bounds
	local excludeBase = {}
	for _, pl in Players:GetPlayers() do
		if pl.Character then
			table.insert(excludeBase, pl.Character)
		end
	end
	if workspace:FindFirstChild("HAC_ClientFX") then
		table.insert(excludeBase, workspace.HAC_ClientFX)
	end
	for n = 1, 6 do
		local plot = plots[n]
		if not plot then
			L:check(`G Plot{n} exists`, false)
			continue
		end
		local f = floorOf(plot)
		local rot = f ~= nil and f.CFrame:VectorToWorldSpace(Vector3.new(0, 0, 1)).Z < 0
		for _, lv in levels do
			local b = lv.bounds
			local cf, size = landBox(plot, b)
			if not cf then
				L:check(`G Plot{n} Floor`, false)
				break
			end
			local exclude = table.clone(excludeBase)
			for _, nm in { "Floor", "Tiles", "Items", "Decor", "Border" } do
				local c = plot:FindFirstChild(nm)
				if c then
					table.insert(exclude, c)
				end
			end
			for _, d in plot:GetChildren() do
				if isLandPart(d) or d.Name == "QA_BusyClone" then
					table.insert(exclude, d)
				end
			end
			local params = OverlapParams.new()
			params.FilterType = Enum.RaycastFilterType.Exclude
			params.FilterDescendantsInstances = exclude
			params.RespectCanCollide = false
			local hits = workspace:GetPartBoundsInBox(cf :: CFrame, size :: Vector3, params)
			local names = {}
			for i, h in hits do
				if i > 8 then
					table.insert(names, `+{#hits - 8} more`)
					break
				end
				table.insert(names, h:GetFullName())
			end
			-- neighbours fully expanded
			local mine = worldRect(plot, b)
			local tight = {}
			for m = 1, 6 do
				if m ~= n and plots[m] then
					local other = worldRect(plots[m], maxB)
					local g = rectGap(mine, other)
					if g < NEIGHBOUR_GAP - 0.01 then -- float tolerance (rotated row: 3.99999 = 4)
						table.insert(tight, string.format("Plot%d %.1f", m, g))
					end
				end
			end
			-- ground under the new strips (T2 lays it; a hole is a FAIL once land ships)
			local holes = 0
			local rp = RaycastParams.new()
			rp.FilterType = Enum.RaycastFilterType.Exclude
			rp.FilterDescendantsInstances = excludeBase
			for _, c in { { b.x0, b.z0 }, { b.x1, b.z0 }, { b.x0, b.z1 }, { b.x1, b.z1 } } do
				local w = cellWorld(plot, c[1], c[2])
				local hit = w and workspace:Raycast(w + Vector3.new(0, 5, 0), Vector3.new(0, -12, 0), rp)
				if not hit then
					holes += 1
				end
			end
			local label = `G Plot{n}{if rot then " (rotated row)" else ""} level {lv.level} ({boundsText(b)}; world x {math.floor(mine.x0)}..{math.floor(mine.x1)} z {math.floor(mine.z0)}..{math.floor(mine.z1)})`
			L:check(`{label}: nothing of the world inside the land volume (street, sidewalks, paths, posts, porch, cradles, shop, plaza, props)`,
				#hits == 0, table.concat(names, "; "))
			L:check(`{label}: >= {NEIGHBOUR_GAP} studs from every fully expanded neighbour`, #tight == 0, table.concat(tight, ", "))
			if holes > 0 then
				warnL(L, `{label}: {holes} of 4 corner cells have no ground under them (expected until T2's land ground ships)`)
			end
		end
	end
end

function QA.land(opts: any?): string
	opts = opts or {}
	local L = newLog("QA_Themes.land")
	local M = L.M
	local levels = landLevels(M)
	local maxLevel = #levels
	L:line(`land levels: {maxLevel} ({if M.Land then "Land.levels" else "Tuning.LAND"})`)
	for _, lv in levels do
		L:line(`  level {lv.level}: price {lv.price}, {boundsText(lv.bounds)}, {cellsOf(lv.bounds)} cells`)
	end

	L:section("G every level in every slot vs the live world (measured, not assumed)")
	geometry(L, levels)
	if opts.geometryOnly then
		return finish(L)
	end

	L:section("P0 setup: post_tutorial fixture (land level 1)")
	if not (loadFixture(L, "post_tutorial") or {}).ok then
		skip(L, "land P", "loadFixture failed")
		return finish(L)
	end
	if not actionExists(L, ACT_BUYLAND) then
		skip(L, "land P", `{ACT_BUYLAND} is not in Rules.ACTIONS yet (T3)`)
		return finish(L)
	end
	local p = profile(L)
	L:check("P0 land level 1 after load", landLevel(p) == 1, landLevel(p))
	local b2 = levels[2] and levels[2].bounds
	if not b2 then
		skip(L, "land P", "only one land level")
		return finish(L)
	end
	-- grant first so the refusal can only be about bounds
	grant(L, { storage = { cozy_cottage = 6, oak_tree = 2 } })
	local r = req(L, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = b2.z0, r = 0 })
	L:check(`P1 Place at a level-2 cell (3, {b2.z0}) before buying: out_of_bounds`, not r.ok and r.err == "out_of_bounds", r.err)

	local price2 = levels[2].price
	L:section("P2 skip a level / not enough coins / price_changed (nothing charged)")
	if levels[3] then
		setCoins(L, levels[3].price + 100)
		local p0 = profile(L)
		r = buyLand(L, 3, levels[3].price, "qa-land-skip")
		local p1 = profile(L)
		L:check("P2 BuyLand level 3 from level 1: refused (not the next level)", not r.ok and landLevel(p1) == 1, r.err)
		L:check("P2 nothing charged", spent(p0, p1) == 0, spent(p0, p1))
	end
	setCoins(L, price2 - 1)
	local p0 = profile(L)
	r = buyLand(L, 2, price2, "qa-land-poor")
	local p1 = profile(L)
	L:check(`P2 not enough coins ({price2 - 1} < {price2}): not_enough_coins, level 1, nothing charged`,
		not r.ok and r.err == "not_enough_coins" and landLevel(p1) == 1 and spent(p0, p1) == 0, `{r.err} spent {spent(p0, p1)}`)
	setCoins(L, price2 + 500)
	p0 = profile(L)
	r = buyLand(L, 2, price2 - 5, "qa-land-stale")
	p1 = profile(L)
	L:check("P2 stale price: price_changed with the real price, nothing charged",
		not r.ok and r.err == "price_changed" and r.result and r.result.price == price2 and spent(p0, p1) == 0 and landLevel(p1) == 1,
		`{r.err} price {r.result and r.result.price}`)
	r = buyLand(L, 2, "400", "qa-land-bad")
	L:check("P2 malformed price (string): refused", not r.ok, r.err)
	r = buyLand(L, 0 / 0, price2, "qa-land-nan")
	L:check("P2 malformed level (NaN): refused", not r.ok, r.err)

	L:section("P3 double click: two BuyLand level 2 WITHOUT nonce in one frame")
	p0 = profile(L)
	local replies, done = {}, 0
	for i = 1, 2 do
		task.spawn(function()
			replies[i] = rawReq(L, L.player, ACT_BUYLAND, { level = 2, price = price2 })
			done += 1
		end)
	end
	local t0 = os.clock()
	while done < 2 and os.clock() - t0 < 10 do
		task.wait(0.05)
	end
	task.wait(0.3)
	p1 = profile(L)
	L:line(`replies: 1:{replies[1] and (replies[1].ok and "ok" or replies[1].err)} 2:{replies[2] and (replies[2].ok and "ok" or replies[2].err)}`)
	L:check(`P3 level 2 once, charged once ({price2})`, landLevel(p1) == 2 and spent(p0, p1) == price2, `level {landLevel(p1)} spent {spent(p0, p1)}`)

	if levels[3] then
		L:section("P4 same nonce x5 in one frame (double tap + retry)")
		local price3 = levels[3].price
		setCoins(L, price3 + 500)
		p0 = profile(L)
		replies, done = {}, 0
		for i = 1, 5 do
			task.spawn(function()
				replies[i] = rawReq(L, L.player, ACT_BUYLAND, { level = 3, price = price3, nonce = "qa-land-n3" })
				done += 1
			end)
		end
		t0 = os.clock()
		while done < 5 and os.clock() - t0 < 10 do
			task.wait(0.05)
		end
		task.wait(0.3)
		p1 = profile(L)
		local s, repeats = {}, 0
		for i = 1, 5 do
			local x = replies[i] or {}
			table.insert(s, `{i}:{if x.ok then "ok" else tostring(x.err)}{if x.result and x.result["repeat"] then "(repeat)" else ""}`)
			if x.result and x.result["repeat"] then
				repeats += 1
			end
		end
		L:line("replies: " .. table.concat(s, " "))
		L:check(`P4 level 3 once, charged once ({price3})`, landLevel(p1) == 3 and spent(p0, p1) == price3, `level {landLevel(p1)} spent {spent(p0, p1)}`)
		if repeats == 0 then
			warnL(L, "P4 no reply carried repeat = true: Game's nonce replay does not cover BuyLand yet (safe here because a 2nd level-3 buy is refused; Fable wiring)")
		end
	end

	if levels[4] then
		L:section("P5 lost reply, then retry with the same nonce (SIMULATED network: applied, reply lost)")
		local price4 = levels[4].price
		setCoins(L, price4 + 500)
		local sim = dbg(L, "netSim", { failNext = "after", action = ACT_BUYLAND, err = "network" })
		if missingCmd(sim) or not (sim and sim.ok) then
			skip(L, "P5", "netSim missing or refused")
		else
			p0 = profile(L)
			local ra = buyLand(L, 4, price4, "qa-land-lost")
			local rb = buyLand(L, 4, price4, "qa-land-lost")
			p1 = profile(L)
			L:check("P5 first reply lost (err network)", not ra.ok and ra.err == "network", ra.err)
			L:check(`P5 retry: level 4, charged once ({price4})`, landLevel(p1) == 4 and spent(p0, p1) == price4, `level {landLevel(p1)} spent {spent(p0, p1)} retry {rb.ok} {rb.err}`)
			L:line(`P5 retry reply: ok={rb.ok} err={rb.err} repeat={rb.result and rb.result["repeat"]} (repeat = true expected once BuyLand nonces are replayed)`)
			dbg(L, "netSim", nil, nil, true)
		end
	end

	L:section("P6 buy the rest, then past the top level")
	local reached = landTo(L, maxLevel)
	L:check(`P6 all {maxLevel} levels bought through BuyLand`, reached == maxLevel, reached)
	setCoins(L, 999999)
	p0 = profile(L)
	r = buyLand(L, maxLevel + 1, 1, "qa-land-max")
	p1 = profile(L)
	L:check("P6 BuyLand past the top: refused, nothing charged", not r.ok and spent(p0, p1) == 0, r.err)
	local c = city(p1)
	if type(p1.city) == "table" then
		L:line(`INFO city.landLevel {c.landLevel}, xp {c.xp}, level {cityLevelOf(M, p1)} (each land level credits XP once)`)
	end

	L:section("P7 items at the extreme cells of the full land (and the start corners)")
	local maxB = levels[maxLevel].bounds
	local corners = { { maxB.x0, maxB.z0 }, { maxB.x1, maxB.z0 }, { maxB.x0, maxB.z1 }, { maxB.x1, maxB.z1 }, { maxB.x0, 0 }, { maxB.x1, -1 } }
	grant(L, { storage = { cozy_cottage = #corners } })
	local placedCorners = {}
	local occ = occupied(profile(L))
	for _, cc in corners do
		if not occ[`{cc[1]},{cc[2]}`] then
			r = req(L, "Place", { kind = "building", id = "cozy_cottage", x = cc[1], z = cc[2], r = 0 }, true)
			if L:check(`P7 Place at ({cc[1]}, {cc[2]})`, r.ok, r.err) then
				table.insert(placedCorners, cc)
				occ[`{cc[1]},{cc[2]}`] = true
			end
		end
	end
	r = req(L, "Place", { kind = "building", id = "cozy_cottage", x = maxB.x1 + 1, z = maxB.z0, r = 0 })
	L:check(`P7 Place one cell outside the full land ({maxB.x1 + 1}, {maxB.z0}): out_of_bounds`, not r.ok and r.err == "out_of_bounds", r.err)
	r = req(L, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = maxB.z1 + 1, r = 0 })
	L:check(`P7 Place on the porch row (3, {maxB.z1 + 1}): out_of_bounds`, not r.ok and r.err == "out_of_bounds", r.err)
	local function checkPositions(label: string)
		local plot = L:plot()
		if not plot then
			L:check(label .. " own plot", false)
			return
		end
		local bad = {}
		for _, cc in placedCorners do
			local m = findItem(plot, cc[1], cc[2])
			local want = cellWorld(plot, cc[1], cc[2])
			local got = m and m:GetPivot().Position
			if not (m and want and got and Vector2.new(got.X - want.X, got.Z - want.Z).Magnitude < 0.05) then
				table.insert(bad, `({cc[1]},{cc[2]}) model {m and "yes" or "MISSING"} at {got and string.format("%.1f,%.1f", got.X, got.Z) or "-"} want {want and string.format("%.1f,%.1f", want.X, want.Z) or "-"}`)
			end
		end
		L:check(`{label}: {#placedCorners} extreme-cell items render at floor.CFrame x (cell maths) on {plot.Name}`, #bad == 0, table.concat(bad, "; "))
		if M.Grid and M.Grid.cellToLocal then
			local okG, g = pcall(M.Grid.cellToLocal, maxB.x0, maxB.z0)
			if okG and typeof(g) == "Vector3" then
				L:check(`{label}: Grid.cellToLocal({maxB.x0}, {maxB.z0}) continues the start grid (negative cells)`, (g - localCell(maxB.x0, maxB.z0)).Magnitude < 1e-6, tostring(g))
			end
		end
	end
	checkPositions("P7")

	L:section("P8 reconnect and every slot (SIMULATED reconnect, Studio-only assignPlot)")
	local before = profile(L)
	dbg(L, "reconnect")
	local after = profile(L)
	L:check(`P8 reconnect: land level {landLevel(before)} kept, items kept`, landLevel(after) == landLevel(before) and deepEq(after.plot.items, before.plot.items))
	checkPositions("P8 after reconnect")
	local plot0 = L:plot()
	local home = plot0 and plot0:GetAttribute("PlotNumber")
	for n = 1, 6 do
		local res = dbg(L, "assignPlot", n)
		if missingCmd(res) then
			skip(L, "P8 slots", "assignPlot missing")
			break
		end
		if not (res and res.ok) then
			warnL(L, `P8 slot {n}: assignPlot refused`, res and res.err)
			continue
		end
		task.wait(0.3)
		local q = profile(L)
		L:check(`P8 slot {n}: land level {landLevel(before)} kept (follows the save)`, landLevel(q) == landLevel(before), landLevel(q))
		checkPositions(`P8 slot {n}`)
		local plot = L:plot()
		local landParts = 0
		for _, d in (plot and plot:GetDescendants()) or {} do
			if d:IsA("BasePart") and isLandPart(d) then
				landParts += 1
			end
		end
		L:line(`INFO slot {n}: {landParts} parts named {table.concat(LAND_PART_HINTS, "/")} on the plot (T2 land visuals; GUESS names)`)
	end
	if type(home) == "number" then
		dbg(L, "assignPlot", home)
	end
	L:line("Camera framing per level and orientation: QA.CLIENT_BUILDVIEW_LAND on the client (simulated phone frame).")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.cityLevel
function QA.cityLevel(): string
	local L = newLog("QA_Themes.cityLevel")
	local M = L.M
	L:section("C1 no XP from moving / storing / re-placing (post_tutorial fixture, server Requests)")
	if not (loadFixture(L, "post_tutorial") or {}).ok then
		skip(L, "cityLevel", "loadFixture failed")
		return finish(L)
	end
	local p = profile(L)
	if type(p.city) ~= "table" then
		skip(L, "cityLevel", "profile has no city yet (T3)")
		return finish(L)
	end
	local xp0, lv0 = tonumber(city(p).xp) or 0, cityLevelOf(M, p)
	L:line(`start: xp {xp0}, level {lv0}, placedPeak {city(p).placedPeak}`)
	local cot
	for _, it in p.plot.items do
		if it.id == "cozy_cottage" then
			cot = it
		end
	end
	local free = freeCells(p, { x0 = 0, x1 = 7, z0 = 0, z1 = 1 }, 4)
	if cot and #free >= 2 then
		local a = { cot.x, cot.z }
		local bcell = free[1]
		for k = 1, 6 do
			local from, to = (if k % 2 == 1 then a else bcell), (if k % 2 == 1 then bcell else a)
			req(L, "Move", { fromX = from[1], fromZ = from[2], x = to[1], z = to[2], r = k % 4 }, true)
		end
		for _ = 1, 5 do
			req(L, "Store", { x = cot.x, z = cot.z }, true)
			req(L, "Place", { kind = "building", id = "cozy_cottage", x = cot.x, z = cot.z, r = 0 }, true)
		end
	end
	p = profile(L)
	L:check(`C1 6 moves + 5 store/re-place: xp unchanged ({xp0} -> {city(p).xp})`, (tonumber(city(p).xp) or 0) == xp0)

	L:section("C2 store everything: the level never drops; re-placing gives nothing")
	local layout = deepCopy(p.plot.items)
	storeAll(L)
	p = profile(L)
	L:check(`C2 all stored: level {cityLevelOf(M, p)} >= {lv0}, xp unchanged`, cityLevelOf(M, p) >= lv0 and (tonumber(city(p).xp) or 0) == xp0, `xp {city(p).xp}`)
	for _, it in layout do
		req(L, "Place", { kind = "building", id = it.id, x = it.x, z = it.z, r = it.r or 0 }, true)
	end
	p = profile(L)
	L:check("C2 re-placed the same layout: xp unchanged", (tonumber(city(p).xp) or 0) == xp0, city(p).xp)
	dbg(L, "reconnect", nil, nil, true)
	p = profile(L)
	L:check("C2 reconnect: level and xp unchanged", cityLevelOf(M, p) >= lv0 and (tonumber(city(p).xp) or 0) == xp0, `level {cityLevelOf(M, p)} xp {city(p).xp}`)

	L:section("C3 a new distinct building gives XP once (grant = Studio-only)")
	grant(L, { storage = { brick_rowhouse = 2 } })
	local cells = freeCells(profile(L), { x0 = 0, x1 = 7, z0 = 0, z1 = 2 }, 2)
	if #cells >= 2 then
		local xa = tonumber(city(profile(L)).xp) or 0
		local r = req(L, "Place", { kind = "building", id = "brick_rowhouse", x = cells[1][1], z = cells[1][2], r = 0 })
		local xb = tonumber(city(profile(L)).xp) or 0
		L:check(`C3 first brick_rowhouse: xp +{xb - xa} > 0`, r.ok and xb > xa, r.err)
		req(L, "Store", { x = cells[1][1], z = cells[1][2] }, true)
		req(L, "Place", { kind = "building", id = "brick_rowhouse", x = cells[1][1], z = cells[1][2], r = 0 }, true)
		local xc = tonumber(city(profile(L)).xp) or 0
		L:check("C3 the same copy stored and re-placed: +0", xc == xb, xc - xb)
		r = req(L, "Place", { kind = "building", id = "brick_rowhouse", x = cells[2][1], z = cells[2][2], r = 0 })
		local xd = tonumber(city(profile(L)).xp) or 0
		local peakXp = (M.CityLevel and M.CityLevel.XP and M.CityLevel.XP.PEAK) or nil
		L:line(`INFO 2nd copy (new high-water mark of buildings standing): xp +{xd - xc} (PEAK per building = {tostring(peakXp)}; no collection XP)`)
		if peakXp then
			L:check("C3 2nd copy gives only the peak XP", xd - xc == peakXp, xd - xc)
		end
	end

	L:section("C4 commons-only path to the 3rd cradle (fresh profile; commons by Studio-only grant, no Rare+ anywhere)")
	local res = dbg(L, DBG_RESET)
	if missingCmd(res) then
		dbg(L, "wipe")
	end
	req(L, "Hatch", { cradle = 1 }, true)
	req(L, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = 4, r = 0 }, true)
	dbg(L, "advanceClock", 30, nil, true)
	req(L, "Hatch", { cradle = 2 }, true)
	req(L, "Place", { kind = "building", id = "oak_tree", x = 2, z = 4, r = 0 }, true)
	local spec = {}
	for _, id in COMMONS do
		spec[id] = 10
	end
	grant(L, { storage = spec })
	local third = (M.CityLevel and M.CityLevel.CRADLE3_LEVEL) or 3
	local placedN, unlockedAt, levelAt = 2, nil, nil
	local order = {}
	for _, id in COMMONS do
		table.insert(order, id) -- distinct first
	end
	for _ = 1, 9 do
		for _, id in COMMONS do
			table.insert(order, id)
		end
	end
	local bounds = { x0 = 0, x1 = 7, z0 = 0, z1 = 7 }
	for _, id in order do
		p = profile(L)
		if p.cradles.unlocked >= 3 then
			unlockedAt, levelAt = placedN, cityLevelOf(M, p)
			break
		end
		local c = freeCells(p, bounds, 1)[1]
		if not c then
			break
		end
		local r = req(L, "Place", { kind = "building", id = id, x = c[1], z = c[2], r = 0 }, true)
		if r.ok then
			placedN += 1
		end
	end
	p = profile(L)
	if not unlockedAt and p.cradles.unlocked >= 3 then
		unlockedAt, levelAt = placedN, cityLevelOf(M, p)
	end
	L:line(`commons placed: {placedN}; City Level {cityLevelOf(M, p)} (xp {city(p).xp}); cradles {p.cradles.unlocked}`)
	L:check(`C4 the 3rd cradle unlocks with commons only on the start land (at City Level {third})`, unlockedAt ~= nil and (levelAt or 0) >= third,
		`unlockedAt {tostring(unlockedAt)} level {tostring(levelAt)}`)
	local rares = 0
	for _, it in p.plot.items do
		local b = M.Buildings and M.Buildings.byId[it.id]
		if b and b.rarity ~= "Common" then
			rares += 1
		end
	end
	L:check("C4 no Rare+ (not even Uncommon) on the plot", rares == 0, rares)
	if M.CityLevel and M.CityLevel.LEVELS then
		L:line(`INFO CityLevel.LEVELS {Lib.json(M.CityLevel.LEVELS)}; the time a fresh player needs is docs/CITY_LEVEL.md (T3), compared with Maple Lane there`)
	end

	L:section("C5 leaderboard value = City Level")
	local lb = dbg(L, "leaderboard", nil, nil, true)
	local entry
	for _, row in (type(lb) == "table" and lb.rows) or {} do
		if row.UserId == L.player.UserId then
			entry = row
		end
	end
	if not entry then
		skip(L, "C5", "no leaderboard row for the player")
	else
		local attr, val
		for _, a in LB_LEVEL_ATTRS do
			if entry[a] ~= nil then
				attr, val = a, entry[a]
				break
			end
		end
		L:line(`leaderboard row: {Lib.json(entry)}`)
		L:check(`C5 entry attribute {tostring(attr)} = City Level {cityLevelOf(M, p)}`, val == cityLevelOf(M, p), val)
		if attr == "Charm" then
			warnL(L, "C5 the attribute is still named Charm (internal name; fine if the board title reads \"City Level\")")
		end
	end
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.signatures
function QA.signatures(): string
	local L = newLog("QA_Themes.signatures")
	local M = L.M
	local sigIds = {}
	for _, id in SIGNATURE_IDS do
		local b = M.Buildings and M.Buildings.byId[id]
		if b then
			L:check(`Z0 {id} has signature {CONTRACT_BY_ID[id].signature}`, b.signature == CONTRACT_BY_ID[id].signature, b.signature)
			table.insert(sigIds, id)
		end
	end
	if #sigIds == 0 then
		skip(L, "signatures", "no signature building in the catalogue yet (T4)")
		return finish(L)
	end
	L:section("Z1 first Place of each signature building: exactly one signature event (grant = Studio-only)")
	if not (loadFixture(L, "post_tutorial") or {}).ok then
		skip(L, "signatures", "loadFixture failed")
		return finish(L)
	end
	local spec = {}
	for _, id in sigIds do
		spec[id] = 2
	end
	spec.cozy_cottage = 1
	if not grant(L, { storage = spec }) then
		skip(L, "signatures", "grant of themed buildings refused (devGrant must accept themed ids)")
		return finish(L)
	end
	local cells = freeCells(profile(L), { x0 = 0, x1 = 7, z0 = 0, z1 = 3 }, #sigIds * 2 + 4)
	if #cells < #sigIds * 2 + 2 then
		skip(L, "signatures", "not enough free cells")
		return finish(L)
	end
	local at = {}
	for i, id in sigIds do
		local c = cells[i]
		local r = req(L, "Place", { kind = "building", id = id, x = c[1], z = c[2], r = 0 })
		local evs = events(r)
		local n = countEvents(evs, EV_SIGNATURE, id)
		local e
		for _, x in evs do
			if x.kind == EV_SIGNATURE then
				e = x
			end
		end
		L:check(`Z1 {id}: Place ok, exactly one signature event for it`, r.ok and n == 1 and countEvents(evs, EV_SIGNATURE) == 1, `{r.err} events {Lib.json(evs)}`)
		if e then
			L:check(`Z1 {id}: event carries x, z of the placement`, e.x == c[1] and e.z == c[2], `{e.x},{e.z}`)
		end
		L:check(`Z1 {id}: city.signatures[{id}] set`, city(profile(L)).signatures and city(profile(L)).signatures[id] == true)
		at[id] = c
	end
	L:section("Z2 never again: Store + re-Place, Move, the 2nd copy, a non-signature building")
	local k = #sigIds
	for _, id in sigIds do
		local c = at[id]
		local r1 = req(L, "Store", { x = c[1], z = c[2] }, true)
		local r2 = req(L, "Place", { kind = "building", id = id, x = c[1], z = c[2], r = 1 }, true)
		k += 1
		local mv = cells[k]
		local r3 = req(L, "Move", { fromX = c[1], fromZ = c[2], x = mv[1], z = mv[2] }, true)
		local r4 = req(L, "Move", { fromX = mv[1], fromZ = mv[2], x = c[1], z = c[2] }, true)
		local r5 = req(L, "Place", { kind = "building", id = id, x = mv[1], z = mv[2], r = 0 }, true) -- 2nd copy
		local n = 0
		for _, r in { r1, r2, r3, r4, r5 } do
			n += countEvents(events(r), EV_SIGNATURE)
		end
		L:check(`Z2 {id}: no signature on Store / re-Place / Move x2 / 2nd copy`, n == 0 and r2.ok and r5.ok, `events {n}; place {r2.err} copy {r5.err}`)
	end
	local cc = cells[k + 1]
	local rc = req(L, "Place", { kind = "building", id = "cozy_cottage", x = cc[1], z = cc[2], r = 0 }, true)
	L:check("Z2 a non-signature building: no signature event", countEvents(events(rc), EV_SIGNATURE) == 0, rc.err)
	L:section("Z3 reconnect and load: nothing replays")
	local before = deepCopy(city(profile(L)).signatures or {})
	dbg(L, "reconnect")
	local after = city(profile(L)).signatures or {}
	L:check("Z3 reconnect keeps city.signatures exactly", deepEq(before, after), firstDiff(before, after))
	local id0 = sigIds[1]
	local r = req(L, "Store", { x = at[id0][1], z = at[id0][2] }, true)
	r = req(L, "Place", { kind = "building", id = id0, x = at[id0][1], z = at[id0][2], r = 0 })
	L:check(`Z3 after reconnect, re-placing {id0}: no signature event`, r.ok and countEvents(events(r), EV_SIGNATURE) == 0, r.err)
	-- load path on a module copy: an old save that already has a signature building placed and no city
	local R = rulesCopy(L)
	local F = fixturesCopy()
	if R and R.onLoad and F and F.saves and F.saves.post_tutorial then
		local save = F.saves.post_tutorial(Lib.now() - 200)
		save.plot.items[#save.plot.items + 1] = { id = id0, x = 0, z = 0, r = 0 }
		save.owned[id0] = true
		local okL, evs = pcall(R.onLoad, save, Lib.now(), { now = Lib.now(), rand = function()
			return 0.5
		end, newUid = function()
			return "qa_load"
		end })
		L:check(`Z3 module-copy onLoad of an old save with {id0} placed: no signature event, marked seen`,
			okL and countEvents(evs or {}, EV_SIGNATURE) == 0 and type(save.city) == "table" and save.city.signatures and save.city.signatures[id0] == true,
			if okL then Lib.json(save.city and save.city.signatures) else evs)
	else
		skip(L, "Z3 load path", "Rules / Fixtures module copy unavailable")
	end
	L:line("Client: QA.CLIENT_SIGNATURE (plays once, never on load / reconnect / move; reduced motion; Fx caps; observers).")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.purchases
local function windowWith(M: any, fam: string, present: boolean, from: number): number?
	for i = from, from + 600 do
		local ok, lu = pcall(M.Shop.lineup, i, M.Tuning)
		if ok and (lu[fam] ~= nil) == present then
			return i
		end
	end
	return nil
end

local function goWindow(L: any, idx: number): boolean
	local res = dbg(L, "shopWindow", idx)
	if missingCmd(res) or not (res and res.ok) then
		skip(L, `window {idx}`, "shopWindow missing or refused")
		return false
	end
	local cur = L.M.Shop.windowIndex(Lib.now(), L.M.Tuning)
	return L:check(`now in shop window {idx} (SIMULATED clock)`, cur == idx, cur)
end

function QA.purchases(): string
	local L = newLog("QA_Themes.purchases")
	local M = L.M
	if not (M.Shop and M.Tuning and M.Tuning.SHOP) then
		skip(L, "purchases", "Shop / Tuning missing")
		return finish(L)
	end
	local T = M.Tuning
	L:section("E1 themed price ladder (pure)")
	for _, t in THEMES do
		local fam = THEME_SHOP[t]
		local d = T.SHOP[fam]
		if not d then
			skip(L, `E1 {fam}`, "not in Tuning.SHOP")
			continue
		end
		L:check(`E1 {fam} sells the {t} egg`, d.egg == t, d.egg)
		local prev, ok, row = 0, true, {}
		for k = 0, 17 do
			local okP, price = pcall(M.Shop.price, fam, k, T)
			-- per-family step / stepsMax (Fable's ruling: themed eggs step 2.5, capped after 72 steps) win over the globals
			local step, smax = d.step or T.PRICE_STEP, d.stepsMax or T.PRICE_STEPS_MAX
			local want = math.max(T.PRICE_ROUND_TO, math.floor(d.base * (1 + step * math.min(k, smax)) / T.PRICE_ROUND_TO + 0.5) * T.PRICE_ROUND_TO)
			if not okP or price ~= want or price < prev then
				ok = false
			end
			prev = if okP then price else prev
			table.insert(row, tostring(if okP then price else "err"))
		end
		L:check(`E1 {fam} ladder = base x (1 + step x min(k, max)) rounded, non-decreasing: {table.concat(row, " ")}`, ok)
	end
	L:section("E2 stock rotation: themed egg absent / present (SIMULATED clock), allowance (server Requests)")
	if not (loadFixture(L, "post_tutorial") or {}).ok then
		skip(L, "purchases", "loadFixture failed")
		return finish(L)
	end
	for _, t in THEMES do
		local fam = THEME_SHOP[t]
		if not T.SHOP[fam] then
			continue
		end
		local cur = M.Shop.windowIndex(Lib.now(), T) -- the SIMULATED clock only moves forward from here
		local wOff = windowWith(M, fam, false, cur + 1)
		local wOn = windowWith(M, fam, true, cur + 1)
		L:line(`{fam}: next window without {tostring(wOff)}, with {tostring(wOn)}`)
		if wOff and goWindow(L, wOff) then
			setCoins(L, 5000)
			local p0 = profile(L)
			local price = M.Shop.price(fam, (p0.shop.count and p0.shop.count[fam]) or 0, T)
			local r = req(L, "BuyEgg", { family = fam, price = price, nonce = `qa-th-off-{t}` })
			local p1 = profile(L)
			L:check(`E2 {fam} absent: not_in_stock, nothing charged`, not r.ok and r.err == "not_in_stock" and spent(p0, p1) == 0, r.err)
		end
		if wOn and goWindow(L, wOn) then
			-- Suburban-pass ladder: Wild West 40,000 / Modern 120,000 per egg, so 20,000 no longer covers one
			setCoins(L, (T and T.WALLET_CAP) or 999999)
			local qty = M.Shop.lineup(wOn, T)[fam].qty
			local bought = 0
			for k = 1, qty + 1 do
				local p0 = profile(L)
				if #p0.shelf >= ((M.Config and M.Config.SHELF_CAP) or 6) then
					skip(L, `E2 {fam} buy {k}`, "shelf full")
					break
				end
				local price = M.Shop.price(fam, (p0.shop.count and p0.shop.count[fam]) or 0, T)
				local r = req(L, "BuyEgg", { family = fam, price = price, nonce = `qa-th-on-{t}-{k}` })
				local p1 = profile(L)
				if k <= qty then
					L:check(`E2 {fam} buy {k}/{qty} at {price}: a {t} egg, charged exactly`, r.ok and r.result and r.result.eggType == t and spent(p0, p1) == price,
						`{r.err} {r.result and r.result.eggType} spent {spent(p0, p1)}`)
					if r.ok then
						bought += 1
					end
				else
					L:check(`E2 {fam} buy {k} beyond the allowance: limit_reached, nothing charged`, not r.ok and r.err == "limit_reached" and spent(p0, p1) == 0, r.err)
				end
			end
			-- next window: allowance resets, price keeps climbing
			local wNext = windowWith(M, fam, true, wOn + 1)
			if wNext and goWindow(L, wNext) then
				local p = profile(L)
				local view = M.Shop.view(p, Lib.now(), T)
				local o
				for _, x in view.offers do
					if x.family == fam then
						o = x
					end
				end
				L:check(`E2 {fam} next stock window: bought 0, price at count {(p.shop.count and p.shop.count[fam]) or 0}`, o and o.bought == 0
					and o.price == M.Shop.price(fam, (p.shop.count and p.shop.count[fam]) or 0, T), Lib.json(o))
			end
		end
	end
	L:section("E3 the first themed egg warms 300 s, the next 2700 s; it hatches only its theme")
	local p = profile(L)
	for _, t in THEMES do
		local mine = {}
		for _, e in p.shelf do
			if e.eggType == t then
				table.insert(mine, e.eggUid)
			end
		end
		if #mine == 0 then
			skip(L, `E3 {t}`, "no themed egg bought")
			continue
		end
		local def = M.Eggs and M.Eggs.types[t]
		local expected = { (def and def.firstHatchSeconds) or 300, (def and def.hatchSeconds) or 2700 }
		for k = 1, math.min(2, #mine) do
			local slot = nil
			p = profile(L)
			for i = 1, p.cradles.unlocked do
				if not p.cradles.slots[i] then
					slot = i
					break
				end
			end
			if not slot then
				skip(L, `E3 {t} egg {k}`, "no free cradle")
				break
			end
			local now0 = Lib.now()
			local r = req(L, "LoadCradle", { cradle = slot, eggUid = mine[k] })
			local secs = r.ok and r.result and r.result.readyAt and (r.result.readyAt - now0)
			L:check(`E3 {t} egg {k}: warms {expected[k]} s`, r.ok and secs and math.abs(secs - expected[k]) <= 2, `{r.err} {tostring(secs)}`)
			if r.ok then
				dbg(L, "advanceClock", (secs or 0) + 1, nil, true)
				local h = req(L, "Hatch", { cradle = slot })
				local b = h.ok and M.Buildings and M.Buildings.byId[h.result.buildingId]
				L:check(`E3 {t} egg {k} hatched {h.result and h.result.buildingId}: theme {t}`, b and b.theme == t, h.err)
			end
		end
	end
	L:section("E4 tiered blueprint picks (themed stamps by Studio-only grant)")
	local costT = T.THEME_PICK_COST or PICK_COST
	for _, t in THEMES do
		local g = grant(L, { stamps = { [t] = 400 } })
		if not g then
			skip(L, `E4 {t}`, "grant of theme stamps refused (devGrant must accept theme keys)")
			continue
		end
		for _, rar in { "Rare", "Legendary", "Mythic", "Celestial" } do
			local id
			for _, c in CATALOG do
				if c[2] == t and c[4] == rar then
					id = c[1]
					break
				end
			end
			local p0 = profile(L)
			local have0 = p0.stamps[t] or 0
			local r = req(L, "BlueprintPick", { theme = t, id = id })
			if not r.ok and r.err == "bad_pick" then
				r = req(L, "BlueprintPick", { family = t, id = id }) -- GUESS: payload key
			end
			local p1 = profile(L)
			local cost = costT[rar]
			L:check(`E4 {t} pick {id} ({rar}) costs {cost} stamps, +1 in storage`, r.ok and have0 - (p1.stamps[t] or 0) == cost
				and (p1.storage[id] or 0) == (p0.storage[id] or 0) + 1, `{r.err} stamps {have0} -> {p1.stamps[t]}`)
		end
		local p0 = profile(L)
		local left = p0.stamps[t] or 0
		local cel
		for _, c in CATALOG do
			if c[2] == t and c[4] == "Celestial" then
				cel = c[1]
			end
		end
		if left < costT.Celestial then
			local r = req(L, "BlueprintPick", { theme = t, id = cel })
			L:check(`E4 {t} Celestial pick with {left} stamps: refused, nothing taken`, not r.ok and (profile(L).stamps[t] or 0) == left, r.err)
		end
	end
	local r = req(L, "BlueprintPick", { family = "Home", id = "ww_adobe_casita" })
	L:check("E4 a themed id through a classic family book: refused", not r.ok, r.err)
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.busy
function QA.cleanup(): string
	local n = 0
	for _, p in plotsByNumber() do
		local f = p:FindFirstChild("QA_BusyClone")
		if f then
			f:Destroy()
			n += 1
		end
	end
	return `QA_Themes.cleanup: removed {n} SIMULATED busy clone folders`
end

function QA.busy(opts: any?): string
	opts = opts or {}
	local L = newLog("QA_Themes.busy")
	local M = L.M
	if not (M.Buildings and M.Buildings.byId) then
		skip(L, "busy", "Buildings missing")
		return finish(L)
	end
	L:section("B0 setup: post_tutorial, store all, buy every land level (server Requests; setCoins = Studio-only)")
	if not (loadFixture(L, "post_tutorial") or {}).ok then
		skip(L, "busy", "loadFixture failed")
		return finish(L)
	end
	storeAll(L)
	local levels = landLevels(M)
	local reached = 1
	if actionExists(L, ACT_BUYLAND) then
		reached = landTo(L, #levels)
	end
	local b = levels[math.min(reached, #levels)].bounds
	L:line(`land level {reached}: {boundsText(b)} = {cellsOf(b)} cells`)
	-- tallest first: Celestial, Mythic (maxHeight when the catalogue has it)
	local ids = {}
	for id, d in M.Buildings.byId do
		if d.rarity == "Celestial" or d.rarity == "Mythic" then
			table.insert(ids, id)
		end
	end
	table.sort(ids, function(a, c)
		local ha = M.Buildings.byId[a].maxHeight or (if M.Buildings.byId[a].rarity == "Celestial" then 27 else 19)
		local hc = M.Buildings.byId[c].maxHeight or (if M.Buildings.byId[c].rarity == "Celestial" then 27 else 19)
		if ha ~= hc then
			return ha > hc
		end
		return a < c
	end)
	if #ids == 0 then
		skip(L, "busy", "no Mythic / Celestial in the catalogue yet (T4)")
		return finish(L)
	end
	local n = cellsOf(b)
	local need = {}
	local plan = {}
	local k = 0
	local celest = {}
	for _, id in ids do
		if M.Buildings.byId[id].rarity == "Celestial" then
			table.insert(celest, id)
		end
	end
	for z = b.z0, b.z1 do
		for x = b.x0, b.x1 do
			k += 1
			-- 60% Celestials (the tallest), the rest Mythics
			local id = if #celest > 0 and k % 5 ~= 0 and k % 5 ~= 3 then celest[k % #celest + 1] else ids[k % #ids + 1]
			table.insert(plan, { id = id, x = x, z = z, r = (x + z) % 4 })
			need[id] = (need[id] or 0) + 1
		end
	end
	if not grant(L, { storage = need }) then
		skip(L, "busy", "grant refused")
		return finish(L)
	end
	L:section(`B1 fill {n} cells (server Requests Place, timed)`)
	local times, fails = {}, 0
	for _, e in plan do
		local t0 = os.clock()
		local r = rawReq(L, L.player, "Place", { kind = "building", id = e.id, x = e.x, z = e.z, r = e.r })
		table.insert(times, (os.clock() - t0) * 1000)
		if not r.ok then
			fails += 1
			if fails <= 5 then
				L:line(`  Place {e.id} {e.x},{e.z} -> {r.err}`)
			end
		end
		task.wait(Lib.PACE)
	end
	table.sort(times)
	local sum = 0
	for _, t in times do
		sum += t
	end
	L:line(string.format("%d Place requests: avg %.2f ms, median %.2f, max %.2f (server handling incl. render + StateChanged)",
		#times, sum / math.max(1, #times), times[math.max(1, math.floor(#times / 2))] or 0, times[#times] or 0))
	local p = profile(L)
	L:check(`B1 all {n} cells hold a building`, fails == 0 and #p.plot.items == n, `{#p.plot.items} placed, {fails} refused`)
	local plot = L:plot()
	local c = Lib.census(plot)
	L:line(`own plot census: {Lib.json(c)}`)
	-- triangles: per-model attribute Tris (GUESS) or the art manifests' per-building totals (GUESS schema)
	local tris, trisSrc = 0, "none"
	local manifests = {}
	local recipes = game:GetService("ServerStorage"):FindFirstChild("HAC_Recipes")
	for _, nm in { "WildWestManifest", "ModernManifest" } do
		local mod = recipes and recipes:FindFirstChild(nm)
		if mod and mod:IsA("ModuleScript") then
			local ok, t = pcall(require, mod)
			if ok and type(t) == "string" then -- the generated manifests return the manifest.json text
				ok, t = pcall(function()
					return game:GetService("HttpService"):JSONDecode(t)
				end)
			end
			if ok and type(t) == "table" then
				table.insert(manifests, t)
			end
		end
	end
	local function manifestTris(id: string): number?
		for _, t in manifests do
			local e = (t.buildings and t.buildings[id]) or t[id]
			if type(e) == "table" then
				local s = 0
				for _, o in (e.objects or {}) do
					if type(o) == "table" and type(o.tris) == "number" then
						s += o.tris
					end
				end
				if s > 0 then
					return s
				end
			end
		end
		return nil
	end
	for _, m in (plot and plot.Items:GetChildren()) or {} do
		local a = m:GetAttribute("Tris")
		if type(a) == "number" then
			tris += a
			trisSrc = "model attribute Tris"
		else
			local mt = manifestTris(m:GetAttribute("BuildingId") or m.Name)
			if mt then
				tris += mt
				trisSrc = "art manifest"
			end
		end
	end
	L:line(`triangles on the own plot: {tris} (source: {trisSrc}; Roblox exposes no triangle count at run time)`)
	L:line(`HAC_World census: {Lib.json(Lib.census(workspace:FindFirstChild("HAC_World")))}`)
	if opts.others then
		L:section("B2 SIMULATED busy server: the same models cloned onto the other five plots (no profiles, no remote)")
		local ownFloor = floorOf(plot)
		for num, other in plotsByNumber() do
			if other == plot then
				continue
			end
			local of = floorOf(other)
			if not (of and ownFloor) then
				continue
			end
			local old = other:FindFirstChild("QA_BusyClone")
			if old then
				old:Destroy()
			end
			local folder = Instance.new("Folder")
			folder.Name = "QA_BusyClone"
			local rel = of.CFrame * ownFloor.CFrame:Inverse()
			for _, m in plot.Items:GetChildren() do
				if m:IsA("Model") then
					local cl = m:Clone()
					cl:PivotTo(rel * m:GetPivot())
					cl.Parent = folder
				end
			end
			folder.Parent = other
			L:line(`  Plot{num}: {#folder:GetChildren()} cloned models (SIMULATED busy server)`)
		end
		L:line(`HAC_World census (6 full plots): {Lib.json(Lib.census(workspace:FindFirstChild("HAC_World")))}`)
		L:line("QA.cleanup() removes the clones.")
	end
	local dts = {}
	local conn = RunService.Heartbeat:Connect(function(dt)
		table.insert(dts, dt * 1000)
	end)
	task.wait(3)
	conn:Disconnect()
	table.sort(dts)
	L:line(string.format("server Heartbeat 3 s: frames %d, median %.2f ms, worst %.2f ms", #dts, dts[math.max(1, math.floor(#dts / 2))] or 0, dts[#dts] or 0))
	L:line("Now on the client: QA.CLIENT_PERF_THEMES (MODE = \"idle\", then \"signature\"; reduced motion off and on).")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.twoClient
function QA.twoClient(opts: any?): string
	opts = opts or {}
	local L = newLog("QA_Themes.twoClient")
	local M = L.M
	local ps = Players:GetPlayers()
	table.sort(ps, function(a, b)
		return a.UserId > b.UserId -- -1 first, then -2
	end)
	L:check("TC two players in the server (two real clients)", #ps >= 2, #ps)
	if #ps < 2 then
		return finish(L)
	end
	local function plotOf(pl: Player): Model?
		for _, p in plotsByNumber() do
			if p:GetAttribute("OwnerUserId") == pl.UserId then
				return p
			end
		end
		return nil
	end
	if opts.buyLandAs then
		local pl = ps[opts.buyLandAs]
		local saved = L.player
		L.player = pl
		L:section(`TC0 P{opts.buyLandAs} buys land level 2 (server Request on a real client's player; setCoins = Studio-only)`)
		local reached = landTo(L, 2)
		L:check(`TC0 P{opts.buyLandAs} land level 2`, reached >= 2, reached)
		L.player = saved
	end
	if opts.signatureAs then
		local pl = ps[opts.signatureAs]
		local saved = L.player
		L.player = pl
		local id = SIGNATURE_IDS[#SIGNATURE_IDS]
		L:section(`TC1 P{opts.signatureAs} places {id} (grant = Studio-only; first copy -> signature)`)
		grant(L, { storage = { [id] = 1 } })
		local c = freeCells(profile(L), { x0 = 0, x1 = 7, z0 = 0, z1 = 7 }, 1)[1]
		if c then
			local r = req(L, "Place", { kind = "building", id = id, x = c[1], z = c[2], r = 0 })
			L:check(`TC1 signature event for {id}`, countEvents(events(r), EV_SIGNATURE, id) == 1, r.err)
			L:line(`EXPECT on the other client within {OBSERVER_RANGE} studs: a cheap version plays (CLIENT_SIGNATURE MODE = "watch" started BEFORE this call)`)
		end
		L.player = saved
	end
	L:section("TC2 per player")
	local rows = {}
	local lb = dbg(L, "leaderboard", nil, nil, true)
	for i, pl in ps do
		local p = profileOf(L, pl)
		local plot = plotOf(pl)
		local lv = cityLevelOf(M, p)
		table.insert(rows, { name = pl.DisplayName, level = lv })
		L:line(`P{i} {pl.Name} id {pl.UserId}: {plot and plot.Name}, City Level {lv} (xp {city(p).xp}), land level {landLevel(p)}, coins {coins(p)}`)
		for _, row in (type(lb) == "table" and lb.rows) or {} do
			if row.UserId == pl.UserId then
				local v
				for _, a in LB_LEVEL_ATTRS do
					if row[a] ~= nil then
						v = row[a]
						break
					end
				end
				L:check(`TC2 P{i} leaderboard value = City Level {lv}`, v == lv, v)
			end
		end
		local other = if i == 1 then ps[2] else ps[1]
		local op = plotOf(other)
		L:line(`  EXPECT on P{i}: own plot shows locked land with a price sign (if not fully expanded); {op and op.Name}`
			.. ` (P{if i == 1 then 2 else 1}) shows its unlocked ground ({landLevel(profileOf(L, other))}) and NO price sign`)
	end
	table.sort(rows, function(a, b)
		return a.level > b.level
	end)
	L:line(`EXPECT board "City Level": 1. {rows[1].name} {rows[1].level}  2. {rows[2].name} {rows[2].level} (local row highlighted on each client)`)
	L:line("Run on EACH client: QA.CLIENT_TEXTSCAN (no Charm / Joy), QA.CLIENT_LAND, QA_Economy.CLIENT_BOARDS (title now \"City Level\").")
	return finish(L)
end

---------------------------------------------------------------------------------------------- QA.all
function QA.all(): string
	local out = {}
	for _, name in { "pools", "onboarding", "saves", "land", "cityLevel", "signatures", "purchases" } do
		local ok, res = pcall(QA[name])
		table.insert(out, if ok then res else `QA.{name} CRASHED: {res}`)
	end
	return table.concat(out, "\n\n")
end

---------------------------------------------------------------------------------------------- CLIENT snippets
-- Each returns a text log; CONFIG lines at the top are meant to be edited before pasting. Client hooks:
-- Players.LocalPlayer.HAC_ClientDebug ("state", "preview", "fxStats", "fxWatch" exist; "inventoryInfo", "landInfo",
-- "sigInfo", "sigDebug", "signature" are GUESSES for T1 / T2 / T7: every snippet falls back to scanning the GUI / world).

QA.CLIENT_INVENTORY = [==[
-- QA_Themes CLIENT_INVENTORY (client context). Inventory menu in a simulated phone frame (NOT a device).
-- STEP = "targets": lists the Inventory button / tabs / rows for REAL clicks (user_mouse_input).
-- STEP = "check": with the menu OPEN on TAB: contents vs the client's state, theme + rarity words, tap targets >= 48 px,
-- everything inside the frame, no bottom tray.
local ORIENT = "landscape"   -- "landscape" (844x390) | "portrait" (390x844)
local STEP = "check"         -- "targets" | "check"
local TAB = "Buildings"      -- "Eggs" | "Buildings" | "Decor"
local MINTAP = 48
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
local function textOf(b)
	if b:IsA("TextButton") and b.Text ~= "" then return b.Text end
	local parts = {}
	for _, d in b:GetDescendants() do if d:IsA("TextLabel") and d.Visible and d.Text ~= "" then table.insert(parts, d.Text) end end
	return table.concat(parts, " / ")
end
-- the menu: Inventory.debugInfo() through the hook (GUESS "inventoryInfo"), else the first visible GUI named *Inventory*
local info
if hook then local ok, r = pcall(function() return hook:Invoke("inventoryInfo") end); if ok and type(r) == "table" then info = r end end
local root
for _, d in me.PlayerGui:GetDescendants() do
	if d:IsA("GuiObject") and string.find(d.Name, "Inventory") and visible(d) and d.AbsoluteSize.X > 200 then root = root or d end
end
local button
for _, d in me.PlayerGui:GetDescendants() do
	if d:IsA("GuiButton") and visible(d) and (string.find(d.Name, "Inventory") or textOf(d) == "Inventory") and d.AbsoluteSize.X < 200 then button = button or d end
end
if STEP == "targets" then
	for _, d in me.PlayerGui:GetDescendants() do
		if d:IsA("GuiButton") and visible(d) and (d == button or (root and d:IsDescendantOf(root))) then
			local c = d.AbsolutePosition + d.AbsoluteSize / 2 + inset
			add(string.format("REAL CLICK TARGET %s \"%s\" at (%.0f, %.0f) size %.0fx%.0f", d:GetFullName(), textOf(d), c.X, c.Y, d.AbsoluteSize.X, d.AbsoluteSize.Y))
		end
	end
	return #out > 0 and table.concat(out, "\n") or "no Inventory button / menu found"
end
check("an Inventory button exists and is visible", button ~= nil)
if button then check(string.format("Inventory button tap target %.0fx%.0f >= %d", button.AbsoluteSize.X, button.AbsoluteSize.Y, MINTAP), math.min(button.AbsoluteSize.X, button.AbsoluteSize.Y) >= MINTAP) end
local tray
for _, d in me.PlayerGui:GetDescendants() do if d:IsA("GuiObject") and string.find(d.Name, "Tray") and visible(d) then tray = tray or d end end
check("no bottom tray on screen", tray == nil, tray and tray:GetFullName())
if not root then return string.format("CLIENT_INVENTORY %s passed=%d failed=%d\n", ORIENT, pass, fail) .. table.concat(out, "\n") .. "\nmenu not open: open it by a REAL click (STEP = \"targets\")" end
add("menu: " .. root:GetFullName() .. string.format(" at (%.0f,%.0f) %.0fx%.0f", root.AbsolutePosition.X, root.AbsolutePosition.Y, root.AbsoluteSize.X, root.AbsoluteSize.Y))
local texts, small, outside, rows = {}, {}, {}, 0
local fx0, fy0 = 0, 0
for _, d in root:GetDescendants() do
	if (d:IsA("TextLabel") or d:IsA("TextButton")) and visible(d) and d.Text ~= "" then table.insert(texts, d.Text) end
	if d:IsA("GuiButton") and visible(d) and d.AbsoluteSize.X > 0 then
		rows += 1
		if math.min(d.AbsoluteSize.X, d.AbsoluteSize.Y) < MINTAP then table.insert(small, string.format("%s %.0fx%.0f", d.Name, d.AbsoluteSize.X, d.AbsoluteSize.Y)) end
		local p, s = d.AbsolutePosition, d.AbsoluteSize
		if p.X < fx0 - 1 or p.Y < fy0 - 1 or p.X + s.X > frame.X + 1 or p.Y + s.Y > frame.Y + 1 then table.insert(outside, d.Name) end
	end
end
local joined = table.concat(texts, " | ")
add("menu texts: " .. joined)
for _, t in { "Eggs", "Buildings", "Decor" } do check("tab \"" .. t .. "\"", string.find(joined, t, 1, true) ~= nil) end
check(string.format("%d buttons: every tap target >= %d px", rows, MINTAP), #small == 0, table.concat(small, "; "))
check("every button inside the " .. ORIENT .. " frame (scroll areas may clip: read the list)", #outside == 0, table.concat(outside, ", "))
local st = hook and hook:Invoke("state")
if st and TAB == "Buildings" then
	local Buildings = require(game:GetService("ReplicatedStorage").HAC.Shared.Buildings)
	for id, n in (st.storage or {}) do
		local b = Buildings.byId[id]
		local name = b and b.name or id
		check(string.format("%s x%d listed with its count", name, n), string.find(joined, name, 1, true) ~= nil and string.find(joined, tostring(n), 1, true) ~= nil)
		if b and b.rarity then check(name .. " shows its rarity word " .. b.rarity, string.find(joined, b.rarity, 1, true) ~= nil) end
	end
	for _, w in { "Wild West", "Modern", "Classic" } do add(string.format("theme word \"%s\" shown: %s", w, tostring(string.find(joined, w, 1, true) ~= nil))) end
elseif st and TAB == "Eggs" then
	local n = #(st.shelf or {})
	add(string.format("state: %d eggs on the shelf", n))
	check("egg count shown", n == 0 or string.find(joined, tostring(n), 1, true) ~= nil)
end
if info then add("Inventory.debugInfo: " .. game:GetService("HttpService"):JSONEncode(info)) end
add("Selecting a building must close the menu and start placement; selecting an egg must load a cradle: do it by REAL click, then run STEP = \"check\" again (menu closed) and capture.")
return string.format("CLIENT_INVENTORY %s %s passed=%d failed=%d\n", ORIENT, TAB, pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_LAND = [==[
-- QA_Themes CLIENT_LAND (client context). Locked land in the world (own plot only) and the land confirm dialog.
-- Open the confirm dialog by a REAL click on the price sign / Expand button first (STEP = "targets" lists them).
local STEP = "check" -- "targets" | "check"
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local st = hook and hook:Invoke("state")
local land = st and st.land
local Tuning = require(RS.HAC.Shared.Tuning)
local okL, Land = pcall(require, RS.HAC.Shared.Land)
add("state.land = " .. game:GetService("HttpService"):JSONEncode(land or "missing"))
local level = (land and land.level) or 1
local nextLv = land and land.next
local price = nextLv and nextLv.price or (Tuning.LAND[level + 1] and Tuning.LAND[level + 1].price)
local gain = nextLv and nextLv.gain or (okL and Land.gain and Land.gain(level + 1, Tuning))
local inset = game:GetService("GuiService"):GetGuiInset()
local own
for _, p in workspace.HAC_World.Plots:GetChildren() do if p:GetAttribute("OwnerUserId") == me.UserId then own = p end end
if STEP == "targets" then
	for _, d in me.PlayerGui:GetDescendants() do
		if d:IsA("GuiButton") and d.Visible and (string.find(d.Name, "Land") or string.find(d.Name, "Expand") or string.find(d.Name, "Confirm") or string.find(d.Name, "Buy")) then
			local c = d.AbsolutePosition + d.AbsoluteSize / 2 + inset
			add(string.format("REAL CLICK TARGET %s at (%.0f, %.0f)", d:GetFullName(), c.X, c.Y))
		end
	end
	return #out > 0 and table.concat(out, "\n") or "no land button found (the price sign may be a world prompt: walk to it)"
end
-- world: locked land visible on the OWN plot with its price; no price sign on other plots
local worldTexts, otherSigns = {}, 0
for _, p in workspace.HAC_World.Plots:GetChildren() do
	for _, g in p:GetDescendants() do
		if (g:IsA("SurfaceGui") or g:IsA("BillboardGui")) and g.Enabled then
			for _, t in g:GetDescendants() do
				if t:IsA("TextLabel") and t.Visible and price and string.find(t.Text, tostring(price), 1, true) then
					if p == own then table.insert(worldTexts, t.Text) else otherSigns += 1 end
				end
			end
		end
	end
end
for _, g in me.PlayerGui:GetDescendants() do
	if (g:IsA("SurfaceGui") or g:IsA("BillboardGui")) and g.Enabled and g.Adornee and own and g.Adornee:IsDescendantOf(own) then
		for _, t in g:GetDescendants() do
			if t:IsA("TextLabel") and t.Visible and price and string.find(t.Text, tostring(price), 1, true) then table.insert(worldTexts, t.Text) end
		end
	end
end
if price then
	check(string.format("own plot shows a price sign with %d", price), #worldTexts > 0, "texts: " .. table.concat(worldTexts, " | "))
	check("no price sign on other plots (locked land is owner-only)", otherSigns == 0, otherSigns)
else
	add("fully expanded: no next level")
end
-- dialog
local info
if hook then local ok, r = pcall(function() return hook:Invoke("landInfo") end); if ok and type(r) == "table" then info = r end end
local dlg
for _, d in me.PlayerGui:GetDescendants() do
	if d:IsA("GuiObject") and d.Visible and (string.find(d.Name, "Land") or string.find(d.Name, "Expand")) and d.AbsoluteSize.X > 150 then dlg = dlg or d end
end
if dlg then
	local texts = {}
	for _, t in dlg:GetDescendants() do if (t:IsA("TextLabel") or t:IsA("TextButton")) and t.Visible and t.Text ~= "" then table.insert(texts, t.Text) end end
	local joined = table.concat(texts, " | ")
	add("dialog " .. dlg:GetFullName() .. ": " .. joined)
	check(string.format("dialog shows the price %s", tostring(price)), price ~= nil and string.find(joined, tostring(price), 1, true) ~= nil)
	check(string.format("dialog shows the area gained \"+%s cells\"", tostring(gain)), gain ~= nil and string.find(joined, "+" .. tostring(gain), 1, true) ~= nil)
	for _, w in { "Robux", "R$" } do check("no \"" .. w .. "\"", not string.find(joined, w, 1, true)) end
	for _, b in dlg:GetDescendants() do
		if b:IsA("GuiButton") and b.Visible then check(string.format("button %s tap target %.0fx%.0f >= 48", b.Name, b.AbsoluteSize.X, b.AbsoluteSize.Y), math.min(b.AbsoluteSize.X, b.AbsoluteSize.Y) >= 48) end
	end
else
	add("confirm dialog not open (open it by a REAL click; STEP = \"targets\")")
end
if info then add("landInfo: " .. game:GetService("HttpService"):JSONEncode(info)) end
return string.format("CLIENT_LAND level %d passed=%d failed=%d\n", level, pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_BUILDVIEW_LAND = [==[
-- QA_Themes CLIENT_BUILDVIEW_LAND (client context). Build view framing of the WHOLE unlocked area (current land level) in a
-- simulated phone frame. Open the Top view (My Plot button or T; since M15 starting a placement no longer opens it) first.
-- Run per land level, both orientations,
-- on a top-row and a rotated bottom-row plot (assignPlot on the server).
local ORIENT = "landscape" -- "landscape" | "portrait"
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local frames = { landscape = Vector2.new(844, 390), portrait = Vector2.new(390, 844) }
if hook then pcall(function() hook:Invoke("preview", frames[ORIENT]) end) end
task.wait(0.5)
local st = hook and hook:Invoke("state")
local level = (st and st.land and st.land.level) or 1
local Tuning = require(RS.HAC.Shared.Tuning)
local okL, Land = pcall(require, RS.HAC.Shared.Land)
local b = (st and st.land and st.land.bounds) or (okL and Land.bounds(level, Tuning))
if not b then local t = Tuning.LAND[level].bounds; b = { x0 = t[1], x1 = t[2], z0 = t[3], z1 = t[4] } end
local own
for _, p in workspace.HAC_World.Plots:GetChildren() do if p:GetAttribute("OwnerUserId") == me.UserId then own = p end end
if not own then return "FAIL no own plot" end
local origin = own.Floor.CFrame * CFrame.new(0, 0.5, 0)
local cam = workspace.CurrentCamera
local vp = cam.ViewportSize
add(string.format("plot %s level %d bounds x %d..%d z %d..%d; camera %s; viewport %.0fx%.0f (the 3D view is the Studio window, NOT the phone frame)",
	own.Name, level, b.x0, b.x1, b.z0, b.z1, tostring(cam.CameraType), vp.X, vp.Y))
check("camera Scriptable (Build view open)", cam.CameraType == Enum.CameraType.Scriptable, cam.CameraType)
local Grid = require(RS.HAC.Shared.Grid) -- grid mode aware (LEGACY / A 8-stud cells, B 6)
local function cellPt(x, z) return origin:PointToWorldSpace(Grid.cellToLocal(x, z)) end
local function edgePt(x, z) return origin:PointToWorldSpace(Vector3.new(x * Grid.CELL_STUDS - Grid.HALF, 0, z * Grid.CELL_STUDS - Grid.HALF)) end
-- the phone frame aspect inside the Studio viewport: a centred box of the frame's aspect ratio
local fa = frames[ORIENT].X / frames[ORIENT].Y
local bw, bh = vp.X, vp.X / fa
if bh > vp.Y then bh = vp.Y; bw = vp.Y * fa end
local bx, by = (vp.X - bw) / 2, (vp.Y - bh) / 2
add(string.format("phone-aspect box in the viewport: (%.0f,%.0f) %.0fx%.0f", bx, by, bw, bh))
-- W8b (M15): the view is Land.planView (free-build pass, 2026-11-12): "fit" frames the whole land, "follow" a window of
-- it (whole-land cells would be under Land.VIEW_FIT.MIN_CELL_PX on this screen). Check what the plan framed.
local pv = hook and hook:Invoke("placeInfo")
local view = type(pv) == "table" and pv.view or nil
local land = b
if type(view) == "table" and view.mode == "follow" and type(view.window) == "table" then
	b = view.window
end
add(string.format("planned view: %s, framed x %d..%d z %d..%d of the land x %d..%d z %d..%d", tostring(view and view.mode), b.x0, b.x1, b.z0, b.z1, land.x0, land.x1, land.z0, land.z1))
-- and the box is the plan's own free rectangle (viewport px: the preview frame's safe area minus the placing bar), not a
-- centred box of the frame's aspect (the preview frame is not centred in the Studio viewport); 1 px tolerance
if type(view) == "table" and type(view.free) == "table" then
	bx, by, bw, bh = view.free[1] - 1, view.free[2] - 1, view.free[3] - view.free[1] + 2, view.free[4] - view.free[2] + 2
	add(string.format("box = the plan's free rectangle (%.0f,%.0f) %.0fx%.0f", bx, by, bw, bh))
end
local offs = {}
for _, c in { { b.x0, b.z0 }, { b.x1 + 1, b.z0 }, { b.x0, b.z1 + 1 }, { b.x1 + 1, b.z1 + 1 } } do
	local v, on = cam:WorldToViewportPoint(edgePt(c[1], c[2]))
	local inside = on and v.X >= bx and v.X <= bx + bw and v.Y >= by and v.Y <= by + bh
	add(string.format("  land corner (%d,%d) -> screen (%.0f,%.0f) %s", c[1], c[2], v.X, v.Y, inside and "inside" or "OUTSIDE"))
	if not inside then table.insert(offs, string.format("(%d,%d)", c[1], c[2])) end
end
check("the four outer corners of the framed land are inside the phone-aspect box", #offs == 0, table.concat(offs, " "))
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Include
local ground = { own.Floor }
-- W8b: the bought strips are parts named Strip1..3 INSIDE the plot's Land folder (M14), so take the folder's parts too
local landFolder = own:FindFirstChild("Land")
for _, d in own:GetDescendants() do
	if d:IsA("BasePart") and (string.find(d.Name, "Land") or string.find(d.Name, "Tile") or (landFolder and d:IsDescendantOf(landFolder))) then table.insert(ground, d) end
end
params.FilterDescendantsInstances = ground
local bad, n = {}, 0
for x = b.x0, b.x1 do
	for z = b.z0, b.z1 do
		local v, on = cam:WorldToViewportPoint(cellPt(x, z))
		if on then
			n += 1
			local ray = cam:ViewportPointToRay(v.X, v.Y)
			local hit = workspace:Raycast(ray.Origin, ray.Direction * 2000, params)
			local cx, cz
			if hit then local l = origin:PointToObjectSpace(hit.Position); cx, cz = Grid.localToCell(l) end
			if cx ~= x or cz ~= z then table.insert(bad, string.format("(%d,%d)->%s,%s", x, z, tostring(cx), tostring(cz))) end
		end
	end
end
local total = (b.x1 - b.x0 + 1) * (b.z1 - b.z0 + 1)
check(string.format("all %d cells on screen and a screen ray through each hits that cell (%d on screen)", total, n), n == total and #bad == 0, table.concat(bad, " "))
local lc = origin:PointToObjectSpace(cam.CFrame.Position)
check(string.format("camera on the entrance side (plot-local z %.1f > 0) and high (y %.1f > 30)", lc.Z, lc.Y), lc.Z > 0 and lc.Y > 30)
add("Reset: preview nil; camera Custom after captures.")
return string.format("CLIENT_BUILDVIEW_LAND %s level %d passed=%d failed=%d\n", ORIENT, level, pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_SIGNATURE = [==[
-- QA_Themes CLIENT_SIGNATURE (client context). Signature moments as THIS client sees them.
-- MODE = "watch": start BEFORE the server places a signature building (or before a reconnect / move / re-place); counts
--   signature plays for WATCH seconds (Signature debug hook GUESS "sigInfo", else HAC_ClientFX children named *Signature*),
--   samples Fx._stats() (caps) and checks that placement input stays free (Placement not blocked).
-- MODE = "freeze": captures aid. Freezes the running (or next) signature at MARKER via the GUESS hook "sigDebug"
--   {freezeAt = marker} so screen_capture can take a STILL per marker. A sequence of captures, NOT a video. Until T7 adds
--   freezeAt, "sigDebug" {timeScale = 0} (Signature.debug.timeScale exists) pauses it wherever it is: capture, then 1.
-- MODE = "replay": Studio-only client-side replay of ID on the own model (GUESS hook "signature" {id, reducedMotion}) for
--   captures and the perf run; labelled Studio-only (it does not go through the server event).
local MODE = "watch"     -- "watch" | "freeze" | "replay"
local WATCH = 8
local MARKER = "start"   -- a marker name from SignatureData (e.g. "start", "peak", "end") or seconds
local ID = "md_aurora_tower"
local REDUCED = false
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local function inv(cmd, a) if not hook then return nil end local ok, r = pcall(function() return hook:Invoke(cmd, a) end); return if ok then r else nil end
if MODE == "freeze" then
	local r = inv("sigDebug", { freezeAt = MARKER })
	add("sigDebug -> " .. game:GetService("HttpService"):JSONEncode(r or "hook missing (T7: add sigDebug {freezeAt})"))
	add("Now trigger the moment (server Place of a first copy, or MODE = \"replay\"), wait, screen_capture; repeat per marker; finally sigDebug {freezeAt = false}.")
	return table.concat(out, "\n")
end
if MODE == "replay" then
	local r = inv("signature", { id = ID, reducedMotion = REDUCED })
	add("Studio-only client replay " .. ID .. " -> " .. game:GetService("HttpService"):JSONEncode(r or "hook missing (T7: add signature {id, reducedMotion})"))
	return table.concat(out, "\n")
end
local st = hook and hook:Invoke("state")
local rm = st and st.settings and st.settings.reducedMotion
local plays, names = 0, {}
local conns = {}
local fx = workspace:FindFirstChild("HAC_ClientFX")
local function watchRoot(root)
	table.insert(conns, root.DescendantAdded:Connect(function(d)
		if string.find(d.Name, "Signature") then plays += 1; table.insert(names, d:GetFullName()) end
	end))
end
watchRoot(workspace)
local info0 = inv("sigInfo")
local peak = inv("fxWatch", WATCH) -- yields WATCH seconds, sampling Fx._stats() every frame
for _, c in conns do c:Disconnect() end
local info1 = inv("sigInfo")
local hs = game:GetService("HttpService")
add("sigInfo before: " .. hs:JSONEncode(info0 or "hook missing"))
add("sigInfo after: " .. hs:JSONEncode(info1 or "hook missing"))
add("Fx peaks: " .. hs:JSONEncode(peak or "fxWatch missing"))
add(string.format("instances named *Signature* created: %d (%s)", plays, table.concat(names, "; "):sub(1, 300)))
-- Signature.debugInfo().stats.played (T7) through the GUESS hook "sigInfo"
local function playedOf(i) return type(i) == "table" and type(i.stats) == "table" and tonumber(i.stats.played) or nil end
local played = (playedOf(info1) and playedOf(info0)) and (playedOf(info1) - playedOf(info0)) or nil
add("signature plays counted by the hook: " .. tostring(played))
add("EXPECT: 1 after a FIRST placement; 0 after load / reconnect / move / re-place / 2nd copy (compare with the server log).")
if type(peak) == "table" then
	local fs = inv("fxStats")
	local caps = type(fs) == "table" and type(fs.fx) == "table" and fs.fx.caps
	if caps then
		check(string.format("Fx caps respected (emitters %s/%s, particles %s/%s, lights %s/%s)", tostring(peak.emitters), tostring(caps.emitters), tostring(peak.particles), tostring(caps.particles), tostring(peak.lights), tostring(caps.lights)),
			(peak.emitters or 0) <= caps.emitters and (peak.particles or 0) <= caps.particles and (peak.lights or 0) <= caps.lights)
	end
	if rm then check("reduced motion: no particles during the moment", (peak.particles or 0) == 0, peak.particles) end
end
local cinfo = inv("info")
if type(cinfo) == "table" then add("Placement.blocked = " .. tostring(cinfo.blocked) .. " (must be false/nil while a signature plays; a Place right after a signature must succeed)") end
return string.format("CLIENT_SIGNATURE watch %d s reducedMotion=%s passed=%d failed=%d\n", WATCH, tostring(rm), pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_TEXTSCAN = [==[
-- QA_Themes CLIENT_TEXTSCAN (client context). Every visible text this client draws (PlayerGui + world Surface/Billboard GUIs)
-- scanned for whole-word "Charm", "Joy", "Mayor" (player-facing; internal identifiers are not text) and for "City Level".
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local hits, n, seenLevel = {}, 0, false
local function scan(root)
	for _, d in root:GetDescendants() do
		if d:IsA("TextLabel") or d:IsA("TextButton") then
			local lc = d:FindFirstAncestorWhichIsA("LayerCollector")
			if d.Text ~= "" and (lc == nil or lc.Enabled) then
				n += 1
				local t = " " .. d.Text .. " "
				for _, w in { "Charm", "Joy", "Mayor" } do
					if string.find(string.lower(t), "%f[%a]" .. string.lower(w) .. "%f[%A]") then table.insert(hits, string.format("%s = \"%s\"", d:GetFullName(), d.Text)) end
				end
				if string.find(t, "City Level", 1, true) then seenLevel = true end
			end
		end
	end
end
scan(me.PlayerGui)
scan(workspace)
add(string.format("%d texts scanned (PlayerGui + workspace GUIs)", n))
check("no whole-word Charm / Joy / Mayor in any drawn text", #hits == 0, table.concat(hits, "; "))
check("\"City Level\" appears somewhere (HUD meter or board)", seenLevel)
return string.format("CLIENT_TEXTSCAN passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_PERF_THEMES = [==[
-- QA_Themes CLIENT_PERF_THEMES (client context), after QA.busy() (and QA.busy({others = true}) for the busy server).
-- MODE = "idle": RenderStepped frame time over SECONDS with nothing happening.
-- MODE = "signature": the same while a Celestial signature plays (Studio-only client replay hook "signature", GUESS; else
-- start this, then trigger a first placement from the server within 1 s). Fx peaks from fxWatch.
local MODE = "idle"      -- "idle" | "signature"
local SECONDS = 5
local ID = "md_aurora_tower"
local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local hs = game:GetService("HttpService")
local dts = {}
local conn = RunService.RenderStepped:Connect(function(dt) table.insert(dts, dt * 1000) end)
local peak
if MODE == "signature" and hook then
	pcall(function() hook:Invoke("signature", { id = ID, reducedMotion = false }) end)
end
if hook then local ok, r = pcall(function() return hook:Invoke("fxWatch", SECONDS) end); peak = ok and r or nil else task.wait(SECONDS) end
conn:Disconnect()
table.sort(dts)
local function pct(p) return dts[math.max(1, math.floor(#dts * p))] or 0 end
local function count(r) return r and #r:GetDescendants() or 0 end
local parts, meshes = 0, 0
for _, d in workspace:GetDescendants() do if d:IsA("BasePart") then parts += 1; if d:IsA("MeshPart") then meshes += 1 end end end
local st = hook and hook:Invoke("state")
return string.format("CLIENT_PERF_THEMES %s %d s: frames %d, median %.2f ms, p95 %.2f, worst %.2f; reducedMotion %s; "
	.. "instances workspace %d (BaseParts %d, MeshParts %d), HAC_World %d, HAC_ClientFX %d, PlayerGui %d; Fx peaks %s",
	MODE, SECONDS, #dts, pct(0.5), pct(0.95), dts[#dts] or 0, tostring(st and st.settings and st.settings.reducedMotion),
	count(workspace), parts, meshes, count(workspace:FindFirstChild("HAC_World")), count(workspace:FindFirstChild("HAC_ClientFX")),
	count(me.PlayerGui), peak and hs:JSONEncode(peak) or "fxWatch missing")
]==]

return QA
