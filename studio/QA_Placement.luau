--!nonstrict
-- QA for the Classic Suburban pass, assignment 12: placement, old saves on rotated plots, busy-plot performance, phone
-- rotation, and the intermittent Neighbor Likes regression (QA_Regression R1 "2 instead of 4" right after a busy test).
-- Plan + matrix: docs/QA_PLACEMENT.md. Evidence: evidence/2026-11-12/suburban/qa_b/.
--
-- FILES-ONLY when written: nothing here has run. Every call into the game is guarded (pcall), and names owned by other
-- workers are GUESSES (docs/QA_PLACEMENT.md section 7): a missing hook / command is reported as SKIP, never a crash.
--
-- Server recipes (Studio Play, SERVER context, one player unless noted; each OVERWRITES the player's in-memory profile):
--   local QA = require(game.ServerStorage.HAC_Recipes.QA_Placement)
--   print(QA.score({ runs = 5 }))                       -- instrumented R1 copy, N runs (H0 baseline)
--   print(QA.score({ runs = 5, busy = "themes" }))      -- QA_Themes.busy({others = true}) then R1, as in the failing run
--   print(QA.score({ runs = 3, overlap = "burst" }))    -- H1 proof: 3 same-frame requests before the first "back" Move
--   print(QA.score({ runs = 3, overlap = "script" }))   -- H1: a second request source running during R1
--   print(QA.score({ runs = 2, leak = true }))          -- H2 check: since the Suburban pass wipe clears netSim / lastReact / the gate (expect NO leak)
--   print(QA.score({ runs = 2, real = true, busy = "busyplot" })) -- the REAL QA_Regression after QA_BusyPlot
--   print(QA.rotation())                                 -- 100 server Move/rotate round trips: same pivot, no drift
--   print(QA.expanded())                                 -- land 3 + land 5 cities on all six slots (run once per grid mode)
--   print(QA.geometry())                                 -- plot / land / neighbour clearances + tall 1x1 building (Play)
--   print(QA.perf())                                     -- land max full + six plots full; server census + heartbeat
--   print(QA.interrupts())                               -- refused / slow / duplicate / lost-reply placement requests
--   print(QA.twoClient({ step = "setup" }))             -- two real clients (ExecuteMultiplayerTestAsync(2)), server side
--   print(QA.cleanup())                                  -- QA fills, clones, netSim off, wipe
-- Client snippets: print(QA.CLIENT_PLACEINFO) etc. on the server, paste into a CLIENT execute_luau, edit the CONFIG lines.
--
-- Labels written into every line (docs/QA_THEMES.md section 1): server Request, SIMULATED clock / network / busy server,
-- Studio-only fixture, grant, two real clients, simulated phone frame. Nothing here is real touch input.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")

local QA = {}

local okLib, Lib = pcall(function()
	return require(script.Parent:WaitForChild("QA_Lib", 5))
end)
local PACE = if okLib and type(Lib) == "table" and type(Lib.PACE) == "number" then Lib.PACE else 0.1
local QA_OWNER_BASE = -1000 -- PlotService.QA_OWNER_BASE: QA-filled plots have OwnerUserId <= this

----------------------------------------------------------------------------------------------------------- helpers
local function json(v: any): string
	local ok, s = pcall(function()
		return HttpService:JSONEncode(v)
	end)
	return if ok then s else tostring(v)
end

local function shared(name: string): any
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local sh = hac and hac:FindFirstChild("Shared")
	local m = sh and sh:FindFirstChild(name)
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, mod = pcall(require, m)
	return if ok then mod else nil
end

local function recipe(name: string): any
	local folder = script.Parent
	local m = folder and folder:FindFirstChild(name)
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, mod = pcall(require, m)
	return if ok then mod else nil
end

-- logger (same output shape as QA_Lib: "PASS name" / "FAIL name :: detail" / "SKIP ..."; first line = totals)
local Log = {}
Log.__index = Log

function Log:line(s: string)
	table.insert(self.lines, s)
end

function Log:section(s: string)
	self:line("")
	self:line("== " .. s .. " " .. string.rep("=", math.max(3, 100 - #s)))
end

function Log:check(name: string, cond: any, detail: any?): any
	if cond then
		self.passed += 1
		self:line("PASS " .. name)
	else
		self.failed += 1
		self:line("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
	end
	return cond
end

function Log:skip(name: string, why: string)
	self.skipped += 1
	self:line(`SKIP {name}: {why}`)
end

function Log:text(): string
	table.insert(self.lines, 1, `{self.title}: passed={self.passed} failed={self.failed} skipped={self.skipped}`)
	return table.concat(self.lines, "\n")
end

-- needPlay = true: a Studio Play SERVER with a player and ServerStorage.HAC_Debug (returns nil, reason otherwise)
local function start(title: string, needPlay: boolean?): (any, string?)
	local L = setmetatable({ title = "QA_Placement." .. title, lines = {}, passed = 0, failed = 0, skipped = 0 }, Log)
	if not RunService:IsStudio() then
		return nil, L.title .. ": Studio only"
	end
	local hook = ServerStorage:FindFirstChild("HAC_Debug")
	local player = Players:GetPlayers()[1]
	if needPlay then
		if not (RunService:IsServer() and RunService:IsRunning()) then
			return nil, L.title .. ": run on the SERVER during Play (execute_luau server context)"
		end
		if not hook then
			hook = ServerStorage:WaitForChild("HAC_Debug", 10)
		end
		local t0 = os.clock()
		while not player and os.clock() - t0 < 10 do
			task.wait(0.2)
			player = Players:GetPlayers()[1]
		end
		if not (hook and player) then
			return nil, L.title .. ": HAC_Debug or a player missing"
		end
	end
	L.hook, L.player = hook, player
	L:line(`{L.title}  {os.date("!%Y-%m-%d %H:%M:%S")} UTC  place {game.PlaceId}  players {#Players:GetPlayers()}  player {player and player.UserId}`)
	return L, nil
end

-- server Request (HAC_Debug "request" = Game.request, the same handler as the remote). Never raises.
local function rawReq(L: any, action: string, payload: any, who: Player?): any
	local ok, reply = pcall(function()
		return L.hook:Invoke("request", who or L.player, action, payload)
	end)
	if not ok then
		return { ok = false, err = "invoke_error: " .. tostring(reply) }
	end
	if type(reply) ~= "table" then
		return { ok = false, err = "no_reply" }
	end
	return reply
end

local function req(L: any, action: string, payload: any, quiet: boolean?, who: Player?): any
	local r = rawReq(L, action, payload, who)
	if not quiet then
		L:line(`server Request {action} {json(payload)} -> ok={r.ok} err={r.err}`)
	end
	task.wait(PACE)
	return r
end

local LABELS = {
	advanceClock = "SIMULATED clock", reconnect = "SIMULATED reconnect", grant = "grant (Studio-only)",
	loadFixture = "Studio-only fixture", resetProfile = "Studio-only fixture", wipe = "Studio-only fixture",
	assignPlot = "Studio-only fixture", setCoins = "Studio-only fixture", netSim = "SIMULATED network",
	fillPlot = "SIMULATED busy plot", clearPlot = "Studio-only cleanup",
}

-- debug command; never raises. Missing command -> {ok = false, err = "unknown_debug_cmd"}.
local function dbg(L: any, cmd: string, a: any?, b: any?, quiet: boolean?, who: Player?): any
	local ok, res = pcall(function()
		return L.hook:Invoke(cmd, who or L.player, a, b)
	end)
	if not ok then
		res = { ok = false, err = "raised: " .. tostring(res) }
	end
	if not quiet and cmd ~= "getProfile" then
		local s = res
		if type(res) == "table" then
			s = { ok = res.ok, err = res.err, name = res.name, plot = res.plot }
		end
		L:line(`{cmd}({json(a)}{if b ~= nil then ", " .. json(b) else ""}) [{LABELS[cmd] or "debug"}] -> {json(s)}`)
	end
	return res
end

local function missing(res: any): boolean
	return type(res) ~= "table" or res.err == "unknown_debug_cmd"
end

local function profile(L: any, who: Player?): any
	local ok, p = pcall(function()
		return L.hook:Invoke("getProfile", who or L.player)
	end)
	return if ok and type(p) == "table" then p else nil
end

local function plotNumber(p: Instance): number
	return tonumber(p:GetAttribute("PlotNumber")) or tonumber(string.match(p.Name, "%d+")) or math.huge
end

local function plotList(): { Model }
	local root = workspace:FindFirstChild("HAC_World")
	local f = root and root:FindFirstChild("Plots")
	local list = {}
	for _, p in (f and f:GetChildren()) or {} do
		if p:IsA("Model") then
			table.insert(list, p)
		end
	end
	table.sort(list, function(a, b)
		return plotNumber(a) < plotNumber(b)
	end)
	return list
end

local function ownPlot(who: Player?): Model?
	if not who then
		return nil
	end
	for _, p in plotList() do
		if p:GetAttribute("OwnerUserId") == who.UserId then
			return p
		end
	end
	return nil
end

-- plot-local origin exactly as PlotService.cellCFrame builds it (Floor top centre)
local function origin(plot: Instance?): CFrame?
	local floor = plot and plot:FindFirstChild("Floor")
	if not (floor and floor:IsA("BasePart")) then
		return nil
	end
	return floor.CFrame * CFrame.new(0, floor.Size.Y / 2, 0)
end

-- active grid mode, read from Config / Grid (worker 8 adds the switch; names guessed: GRID_MODE / GRID_OPTION)
local function gridInfo(): any
	local Config = shared("Config") or {}
	local Grid = shared("Grid") or {}
	local cell = tonumber(Grid.CELL_STUDS) or tonumber(Config.CELL_STUDS)
	local size = tonumber(Grid.SIZE) or tonumber(Config.GRID_SIZE)
	local half = tonumber(Grid.HALF) or (if cell and size then cell * size / 2 else nil)
	local mode = Grid.MODE or Config.GRID_MODE -- "LEGACY" (pre-pass baseline) | "A" | "B" (worker 8, src/shared/Config.luau)
	local art = Grid.ART or (type(Config.GRID) == "table" and Config.GRID.art) or Grid.ART_SCALE
	art = if type(art) == "table" then json(art) else art
	return {
		ok = cell ~= nil and half ~= nil,
		cell = cell,
		size = size,
		half = half,
		mode = if mode ~= nil then tostring(mode) else `unnamed (cell {cell})`,
		art = art,
		Grid = Grid,
		Config = Config,
	}
end

local function cellLocal(G: any, x: number, z: number): Vector3
	if type(G.Grid.cellToLocal) == "function" then
		local ok, v = pcall(G.Grid.cellToLocal, x, z)
		if ok and typeof(v) == "Vector3" then
			return v
		end
	end
	return Vector3.new((x + 0.5) * G.cell - G.half, 0, (z + 0.5) * G.cell - G.half)
end

local function expectedCF(G: any, plot: Instance?, x: number, z: number, r: number): CFrame?
	local o = origin(plot)
	if not (o and G.ok) then
		return nil
	end
	return o * CFrame.new(cellLocal(G, x, z)) * CFrame.Angles(0, r * math.pi / 2, 0)
end

-- (position error studs, angle error radians) between two CFrames
local function cfErr(a: CFrame, b: CFrame): (number, number)
	local d = a:ToObjectSpace(b)
	local _, ang = d:ToAxisAngle()
	ang = math.abs(ang) % (2 * math.pi)
	return d.Position.Magnitude, math.min(ang, 2 * math.pi - ang)
end

local function itemModels(plot: Instance?): { [string]: Model }
	local out = {}
	local items = plot and plot:FindFirstChild("Items")
	for _, m in (items and items:GetChildren()) or {} do
		if m:IsA("Model") then
			out[`{m:GetAttribute("CellX")},{m:GetAttribute("CellZ")}`] = m
		end
	end
	return out
end

local function itemsText(p: any): string
	local t = {}
	for _, it in (p and p.plot and p.plot.items) or {} do
		table.insert(t, `{it.id}@{it.x},{it.z}r{it.r or 0}`)
	end
	table.sort(t)
	return table.concat(t, " ")
end

local function kvText(t: any): string
	local keys = {}
	for k, v in t or {} do
		table.insert(keys, `{k}={if type(v) == "table" then json(v) else tostring(v)}`)
	end
	table.sort(keys)
	return table.concat(keys, ",")
end

-- what must survive a slot move / reconnect / grid mode unchanged (volatile income fields left out)
local function snapshot(p: any): string
	if not p then
		return "nil"
	end
	return table.concat({
		"items " .. itemsText(p),
		"decor " .. #((p.plot and p.plot.decor) or {}),
		"land " .. tostring(p.land and p.land.level),
		"city xp " .. tostring(p.city and p.city.xp) .. " level " .. tostring(p.city and p.city.level),
		"storage " .. kvText(p.storage),
		"owned " .. kvText(p.owned),
		"shelf " .. #(p.shelf or {}),
		"stamps " .. kvText(p.stamps),
		"cradles " .. tostring(p.cradles and p.cradles.unlocked),
	}, " | ")
end

local function joyOf(r: any, p: any): number?
	if r and type(r.state) == "table" and type(r.state.joy) == "table" then
		return r.state.joy.total
	end
	local Joy = shared("Joy")
	if Joy and p and p.plot then
		local ok, res = pcall(Joy.compute, p.plot.items)
		if ok then
			return res.total
		end
	end
	return nil
end

local function median(list: { number }): number
	if #list == 0 then
		return 0
	end
	local s = table.clone(list)
	table.sort(s)
	return s[math.max(1, math.ceil(#s / 2))]
end

local function heartbeat(seconds: number): any
	local dts = {}
	local conn = RunService.Heartbeat:Connect(function(dt)
		table.insert(dts, dt * 1000)
	end)
	task.wait(seconds)
	conn:Disconnect()
	table.sort(dts)
	return { frames = #dts, median = median(dts), p95 = dts[math.max(1, math.ceil(#dts * 0.95))] or 0, worst = dts[#dts] or 0 }
end

local function census(root: Instance?): any
	local c = { descendants = 0, baseParts = 0, meshParts = 0, models = 0, tris = 0 }
	for _, d in (root and root:GetDescendants()) or {} do
		c.descendants += 1
		if d:IsA("BasePart") then
			c.baseParts += 1
			if d:IsA("MeshPart") then
				c.meshParts += 1
			end
		elseif d:IsA("Model") then
			c.models += 1
			local t = d:GetAttribute("Tris")
			if type(t) == "number" then
				c.tris += t
			end
		end
	end
	return c
end

-- land levels from Shared.Land (nil when missing)
local function landLevels(): { any }
	local Land, Tuning = shared("Land"), shared("Tuning")
	if not (Land and Tuning and type(Land.levels) == "function") then
		return {}
	end
	local ok, lv = pcall(Land.levels, Tuning)
	return if ok and type(lv) == "table" then lv else {}
end

-- buy every land level up to `upto` (server Request BuyLand; setCoins = Studio-only fixture). Returns the level reached.
local function landTo(L: any, upto: number, who: Player?): number
	local levels = landLevels()
	local p = profile(L, who)
	local cur = (p and p.land and p.land.level) or 1
	for lv = cur + 1, math.min(upto, #levels) do
		local price = levels[lv].price
		dbg(L, "setCoins", price + 10, nil, true, who)
		local r = req(L, "BuyLand", { level = lv, price = price, nonce = `qa-pl-land-{lv}-{math.floor(os.clock() * 1000)}` }, true, who)
		if not r.ok then
			L:line(`  BuyLand {lv} -> {r.err}`)
			break
		end
		cur = lv
	end
	return cur
end

local function clearQaPlots(L: any)
	for _, p in plotList() do
		local owner = tonumber(p:GetAttribute("OwnerUserId")) or 0
		if owner <= QA_OWNER_BASE then
			dbg(L, "clearPlot", p.Name, nil, true)
		end
		local clone = p:FindFirstChild("QA_BusyClone")
		if clone then
			clone:Destroy()
		end
	end
end

-- three refused requests in ONE frame (Store far outside every land level: out_of_bounds, applies nothing) to fill the
-- player's rate-gate queue: slots +0, +0.08, +0.16 s, so the next request in this frame needs +0.24 > MAX_QUEUE_WAIT 0.2
local function burst(L: any, n: number)
	for _ = 1, n do
		task.spawn(rawReq, L, "Store", { x = -100000, z = -100000 })
	end
end

------------------------------------------------------------------------------------------------------- QA.score
-- The R1 sequence of studio/QA_Regression.luau (same payloads, same order), with EVERY reply checked and instrumented:
-- items, cells, land level, plot slot, Clock offset, ms since the previous request, ok / err / Likes of each reply.
-- opts: runs (5), busy ("themes" | "busyplot" | "light" | nil), busyEach (false: busy once before run 1; true: before
-- every run), cleanup (false: leave the busy state as the failing run did), overlap ("burst" | "script" | nil),
-- leak (true: set netSim on Move + fill the gate, then wipe), reset ("wipe" default as R1 | "resetProfile"),
-- slot (assignPlot n before each run), clockJump (seconds of advanceClock before each run), real (true: run the REAL
-- QA_Regression after the prelude instead of the copy; reports its R1 lines).
local function busyPrelude(L: any, kind: string?, cleanup: boolean?)
	if not kind then
		return
	end
	L:section(`busy prelude: {kind} (cleanup {cleanup == true})`)
	if kind == "themes" then
		local T = recipe("QA_Themes")
		if not (T and type(T.busy) == "function") then
			L:skip("busy themes", "studio/QA_Themes.luau not in HAC_Recipes")
			return
		end
		local ok, out = pcall(T.busy, { others = true })
		L:line("QA_Themes.busy(others = true) -> " .. (if ok then string.split(tostring(out), "\n")[1] else "raised " .. tostring(out)))
		if cleanup and type(T.cleanup) == "function" then
			pcall(T.cleanup)
		end
	elseif kind == "busyplot" then
		local B = recipe("QA_BusyPlot")
		if not B then
			L:skip("busy busyplot", "studio/QA_BusyPlot.luau not in HAC_Recipes")
			return
		end
		local ok, out = pcall(B, { layout = "busy_64" })
		L:line(`QA_BusyPlot(busy_64) -> {if ok then string.split(tostring(out), "\n")[1] else "raised " .. tostring(out)}`)
		if cleanup and type(B.cleanup) == "function" then
			pcall(B.cleanup)
		end
	else -- "light": the state a busy test leaves (land max, other plots filled) without 150 placements
		dbg(L, "loadFixture", "post_tutorial")
		local reached = landTo(L, math.huge)
		L:line(`land level reached: {reached}`)
		for _, p in plotList() do
			if p ~= ownPlot(L.player) and (tonumber(p:GetAttribute("OwnerUserId")) or 0) == 0 then
				dbg(L, "fillPlot", p.Name, "busy_64", true)
			end
		end
		if cleanup then
			clearQaPlots(L)
		end
	end
end

local function scoreRun(L: any, i: number, opts: any): any
	local res = { run = i, A = nil, B = nil, C = nil, firstFail = nil, fails = 0 }
	local t0 = os.clock()
	local last = t0
	local function snap(tag: string, r: any)
		local p = profile(L)
		local plot = ownPlot(L.player)
		local hac = ReplicatedStorage:FindFirstChild("HAC")
		local now = os.clock()
		L:line(string.format("  [run %d %7.3f s +%5.0f ms] %s -> ok=%s err=%s likes=%s | items %s | land %s | plot %s #%s | clockOffset %s",
			i, now - t0, (now - last) * 1000, tag, tostring(r and r.ok), tostring(r and r.err), tostring(joyOf(r, p)),
			itemsText(p), tostring(p and p.land and p.land.level), plot and plot.Name or "?",
			plot and tostring(plotNumber(plot)) or "?", tostring(hac and hac:GetAttribute("ClockOffset"))))
		last = now
		if r and r.ok ~= true then
			res.fails += 1
			if not res.firstFail then
				res.firstFail = `{tag} -> {r.err}`
			end
		end
		return p
	end
	local function step(action: string, payload: any, noWait: boolean?): (any, any)
		local r = rawReq(L, action, payload)
		local p = snap(`{action} {json(payload)}`, r)
		if not noWait then
			task.wait(PACE)
		end
		return r, p
	end
	local loop = false
	if opts.overlap == "script" then
		loop = true
		task.spawn(function()
			while loop do
				rawReq(L, "Store", { x = -100000, z = -100000 }) -- a second request source at the same pace as QA_Lib
				task.wait(PACE)
			end
		end)
	end
	if opts.leak then
		dbg(L, "netSim", { failNext = "before", action = "Move", err = "qa_netsim_leak" })
		burst(L, 3)
	end
	local reset = opts.reset or "wipe"
	dbg(L, reset)
	if opts.leak then
		local r = rawReq(L, "TutorialAck", {})
		-- only a GATE refusal is a leak: a Rules refusal (bad_step, the tutorial is reset too) proves the gate let it through
		L:line(`  TutorialAck right after the reset (gate leak probe) -> ok={tostring(r and r.ok)} err={tostring(r and r.err)}`)
		L:check(`run {i}: no gate leak after {reset} (probe not too_fast / busy)`, r ~= nil and r.err ~= "too_fast" and r.err ~= "busy", r and r.err)
		task.wait(PACE)
	end
	step("Hatch", { cradle = 1 })
	step("Place", { kind = "building", id = "cozy_cottage", x = 3, z = 4, r = 0 })
	dbg(L, "advanceClock", 30, nil, true)
	step("Hatch", { cradle = 2 })
	local r, p = step("Place", { kind = "building", id = "oak_tree", x = 2, z = 4, r = 0 })
	L:check(`run {i}: oak next to cottage: Likes 2`, joyOf(r, p) == 2, joyOf(r, p))
	dbg(L, "advanceClock", 80, nil, true)
	local p0 = profile(L)
	local Shop, Tuning = shared("Shop"), shared("Tuning")
	-- R1 buys "Green" (30). After the Suburban pass Tuning renames it Garden (150) and the cheapest row is Suburban:
	-- buy the cheapest row (opts.family overrides) so the replay keeps testing the Likes, not the price ladder.
	local fam, famBase = opts.family, math.huge
	if not fam then
		for k, row in (Tuning and Tuning.SHOP) or {} do
			if type(row) == "table" and type(row.base) == "number" and (row.base < famBase or (row.base == famBase and tostring(k) < tostring(fam))) then
				fam, famBase = k, row.base
			end
		end
	end
	fam = fam or "Green"
	local price = nil
	if Shop and Tuning and p0 and p0.shop then
		local ok, v = pcall(Shop.price, fam, (p0.shop.count and p0.shop.count[fam]) or 0, Tuning)
		price = if ok then v else nil
	end
	r = step("BuyEgg", { family = fam, price = price, nonce = `qa-score-{i}-{math.floor(os.clock() * 1000)}` })
	local egg = r.ok and r.result and r.result.eggUid
	step("LoadCradle", { cradle = 1, eggUid = egg })
	dbg(L, "advanceClock", 61, nil, true)
	step("Hatch", { cradle = 1 })
	dbg(L, "grant", { storage = { corner_bakery = 1 } }, nil, true)
	r, p = step("Place", { kind = "building", id = "corner_bakery", x = 4, z = 4, r = 0 })
	res.A = joyOf(r, p)
	L:check(`run {i}: A Tree-Cottage-Bakery: Likes 4`, res.A == 4, `{res.A} (reply ok={r.ok} err={r.err})`)
	for _, mv in { { 3, 4, 1, 4 }, { 2, 4, 3, 4 }, { 1, 4, 2, 4 } } do
		r, p = step("Move", { fromX = mv[1], fromZ = mv[2], x = mv[3], z = mv[4] })
	end
	res.B = joyOf(r, p)
	L:check(`run {i}: B Cottage-Tree-Bakery: Likes 2`, res.B == 2, `{res.B} (last reply ok={r.ok} err={r.err})`)
	if opts.overlap == "burst" then
		L:line(`  burst: 3 refused requests in this frame, then the first "back" Move in the same frame (rate-gate queue full)`)
		burst(L, 3)
	end
	for k, mv in { { 2, 4, 1, 4 }, { 3, 4, 2, 4 }, { 1, 4, 3, 4 } } do
		r, p = step("Move", { fromX = mv[1], fromZ = mv[2], x = mv[3], z = mv[4] })
		if k == 1 and opts.overlap == "burst" then
			L:check(`run {i}: the Move behind a full queue is refused too_fast (H1 mechanism)`, r.ok == false and r.err == "too_fast", r.err)
		end
	end
	res.C = joyOf(r, p)
	L:check(`run {i}: C back to Tree-Cottage-Bakery: Likes 4`, res.C == 4, `{res.C} (last reply ok={r.ok} err={r.err})`)
	loop = false
	if opts.leak then
		dbg(L, "netSim", nil, nil, true)
	end
	L:check(`run {i}: every request of the sequence answered ok`, res.fails == 0, res.firstFail)
	return res
end

function QA.score(opts: any?): string
	opts = opts or {}
	local L, err = start("score", true)
	if not L then
		return err :: string
	end
	local runs = tonumber(opts.runs) or 5
	L:line(`opts {json(opts)}; pace {PACE} s; labels: server Request, SIMULATED clock, grant, Studio-only fixture`)
	L:line("R1 replay: wipe, Hatch c1, Place cottage 3,4, +30 s, Hatch c2, Place oak 2,4, +80 s, BuyEgg <cheapest row> (Suburban), LoadCradle, +61 s,")
	L:line("  Hatch c1, grant bakery, Place bakery 4,4 [A = 4], Move x3 [B = 2], Move x3 back [C = 4]. Every reply is logged.")
	if opts.real then
		local R = recipe("QA_Regression")
		if not R then
			L:skip("score real", "studio/QA_Regression.luau not in HAC_Recipes")
			return L:text()
		end
		for i = 1, runs do
			if i == 1 or opts.busyEach then
				busyPrelude(L, opts.busy, opts.cleanup)
			end
			L:section(`real QA_Regression run {i}`)
			local ok, out = pcall(R)
			local text = tostring(out)
			L:line(`QA_Regression -> {if ok then string.split(text, "\n")[1] else "raised " .. text}`)
			local r1fail = false
			for _, ln in string.split(text, "\n") do
				if string.find(ln, "R1", 1, true) or (r1fail == false and string.find(ln, "server Request", 1, true) and not string.find(ln, "ok=true", 1, true)) then
					L:line("  " .. ln)
				end
				if string.sub(ln, 1, 7) == "FAIL R1" then
					r1fail = true
				end
			end
			L:check(`real run {i}: QA_Regression R1 has no FAIL`, ok and not r1fail)
		end
		return L:text()
	end
	local rows = {}
	for i = 1, runs do
		if i == 1 or opts.busyEach then
			busyPrelude(L, opts.busy, opts.cleanup)
		end
		if type(opts.slot) == "number" then
			dbg(L, "assignPlot", opts.slot)
		end
		if type(opts.clockJump) == "number" then
			dbg(L, "advanceClock", opts.clockJump)
		end
		L:section(`R1 replay run {i}`)
		local ok, res = pcall(scoreRun, L, i, opts)
		if not ok then
			L:check(`run {i} completed`, false, res)
		else
			table.insert(rows, res)
		end
	end
	L:section("summary (A expects 4, B 2, C 4)")
	for _, row in rows do
		L:line(`run {row.run}: A {row.A}  B {row.B}  C {row.C}  refused replies {row.fails}  first refusal: {row.firstFail or "-"}`)
	end
	L:line("Reading a FAIL: C = 2 with the first 'back' Move refused (too_fast / busy / network / error) and the next two refused")
	L:line("  occupied / nothing_there = H1 (a dropped unchecked Move; QA_Regression prints only the Likes). A = 2 with")
	L:line("  'Place bakery -> not_in_storage' = the grant did not land. TutorialAck too_fast or Move qa_netsim_leak after")
	L:line("  'wipe' (leak = true) = H2 (wipe kept netSim and the rate gate before the Suburban pass; Game.debug.wipe now clears both,")
	L:line("  so leak = true must show NEITHER: a leak line now is a regression of that fix).")
	return L:text()
end

----------------------------------------------------------------------------------------------------- QA.rotation
-- Server-side rotate round trips on the rendered model: Move the cottage onto its own cell with r = k % 4, k = 1..n.
-- After every Move the rendered pivot equals the cell CFrame for that r; after n (a multiple of 4) it is EXACTLY the
-- starting pivot. Likes, City XP, storage and the item count never change. Bad r values are refused.
function QA.rotation(opts: any?): string
	opts = opts or {}
	local L, err = start("rotation", true)
	if not L then
		return err :: string
	end
	local G = gridInfo()
	L:line(`grid mode {G.mode}: cell {G.cell} studs, half {G.half}, art scale {tostring(G.art)}`)
	if not G.ok then
		L:skip("rotation", "Shared Grid / Config not readable")
		return L:text()
	end
	local fx = dbg(L, "loadFixture", "post_tutorial")
	if not (fx and fx.ok) then
		L:skip("rotation", "loadFixture post_tutorial failed")
		return L:text()
	end
	local plot = ownPlot(L.player)
	local X, Z = 3, 4
	local key = `{X},{Z}`
	local m0 = itemModels(plot)[key]
	local exp0 = expectedCF(G, plot, X, Z, 0)
	if not (m0 and exp0) then
		L:skip("rotation", `no rendered model at {key} on {plot and plot.Name}`)
		return L:text()
	end
	local base = m0:GetPivot()
	local pe, ae = cfErr(base, exp0)
	L:check(`start pivot = cell CFrame (pos {string.format("%.5f", pe)}, ang {string.format("%.6f", ae)})`, pe < 1e-3 and ae < 1e-4)
	local p0 = profile(L)
	local snap0 = snapshot(p0)
	local joy0 = joyOf(nil, p0)
	local n = tonumber(opts.n) or 100
	n = math.max(4, n - n % 4)
	local worstP, worstA, refused, missingModel = 0, 0, 0, 0
	for k = 1, n do
		local r = rawReq(L, "Move", { fromX = X, fromZ = Z, x = X, z = Z, r = k % 4 })
		if not r.ok then
			refused += 1
		end
		task.wait(PACE)
		local m = itemModels(ownPlot(L.player))[key]
		local exp = expectedCF(G, plot, X, Z, k % 4)
		if m and exp then
			local a, b = cfErr(m:GetPivot(), exp)
			worstP, worstA = math.max(worstP, a), math.max(worstA, b)
			if m:GetAttribute("Rot") ~= k % 4 then
				missingModel += 1
			end
		else
			missingModel += 1
		end
	end
	L:check(`{n} rotate Moves all accepted`, refused == 0, refused)
	L:check(`every step: model present, Rot attribute = r`, missingModel == 0, missingModel)
	L:check(string.format("every step: pivot = cell CFrame for r (worst pos %.5f, ang %.6f)", worstP, worstA), worstP < 1e-3 and worstA < 1e-4)
	local m1 = itemModels(ownPlot(L.player))[key]
	if m1 then
		local a, b = cfErr(m1:GetPivot(), base)
		L:check(string.format("after %d rotations the pivot is the starting pivot (pos %.6f, ang %.7f)", n, a, b), a < 1e-4 and b < 1e-5)
	else
		L:check("model still there after the rotations", false)
	end
	local p1 = profile(L)
	L:check("profile unchanged apart from r (items / storage / City XP / land)", snapshot(p1) == snap0, snapshot(p1))
	L:check("Likes unchanged", joyOf(nil, p1) == joy0, `{joy0} -> {joyOf(nil, p1)}`)
	for _, bad in { 4, -1, 1.5, "1", 1e9 } do
		local r = req(L, "Move", { fromX = X, fromZ = Z, x = X, z = Z, r = bad }, true)
		L:check(`r = {json(bad)} refused (bad_cell)`, r.ok == false and r.err == "bad_cell", r.err)
	end
	-- Place with each r on four free cells: rendered rotation per r
	dbg(L, "grant", { storage = { oak_tree = 4 } }, nil, true)
	for rr = 0, 3 do
		local x, z = rr, 1
		local r = req(L, "Place", { kind = "building", id = "oak_tree", x = x, z = z, r = rr }, true)
		local m = itemModels(ownPlot(L.player))[`{x},{z}`]
		local exp = expectedCF(G, plot, x, z, rr)
		local a, b = 999, 999
		if m and exp then
			a, b = cfErr(m:GetPivot(), exp)
		end
		L:check(string.format("Place r=%d at %d,%d renders that rotation (pos %.5f, ang %.6f)", rr, x, z, a, b), r.ok and a < 1e-3 and b < 1e-4, r.err)
	end
	L:line("Client side (ghost CFrame stability, rotation kept between placements): QA.CLIENT_ROTATION.")
	return L:text()
end

----------------------------------------------------------------------------------------------------- QA.expanded
-- An existing EXPANDED city (land 3 fixture expanded_city; land max built from it by server Requests) on every slot,
-- through assignPlot (Studio-only fixture: saves hold plot-local cells only). Per slot: the save is unchanged (no
-- migration), every item renders at its cell CFrame (same plot-local pivot on every slot), fronts face the entrance,
-- extreme cells stand on the plot's own unlocked land, Stars match Neighbor Likes, City Level and inventory intact.
-- Run once per grid mode (Config switch + fresh Play): the active mode is printed first.
local function buildCity(L: any, name: string): boolean
	local res = dbg(L, "loadFixture", "expanded_city")
	if not (res and res.ok) then
		return false
	end
	if name == "landmax" then
		local Land, Tuning = shared("Land"), shared("Tuning")
		local reached = landTo(L, math.huge)
		L:line(`land level reached: {reached}`)
		if not (Land and Tuning) then
			return false
		end
		local okB, b = pcall(Land.bounds, reached, Tuning)
		if not okB then
			return false
		end
		local cells = { { b.x0, b.z0 }, { b.x1, b.z0 }, { b.x0, b.z1 }, { b.x1, b.z1 }, { b.x0, 0 }, { b.x1, 0 } }
		dbg(L, "grant", { storage = { cozy_cottage = #cells } }, nil, true)
		for k, c in cells do
			req(L, "Place", { kind = "building", id = "cozy_cottage", x = c[1], z = c[2], r = (k - 1) % 4 }, false)
		end
	end
	return true
end

local function checkCityOnPlot(L: any, G: any, tag: string, plot: Model, p: any, localPivots: { [string]: CFrame })
	local Joy = shared("Joy")
	local stars = {}
	if Joy and p then
		local ok, jr = pcall(Joy.compute, p.plot.items)
		stars = if ok then jr.stars else {}
	end
	local models = itemModels(plot)
	local o = origin(plot)
	local spawn = plot:FindFirstChild("Spawn")
	local nModels = 0
	for _ in models do
		nModels += 1
	end
	L:check(`{tag}: one model per item ({#p.plot.items})`, nModels == #p.plot.items, nModels)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	local ground = {}
	for _, nm in { "Floor", "Land" } do
		local g = plot:FindFirstChild(nm)
		if g then
			table.insert(ground, g)
		end
	end
	params.FilterDescendantsInstances = ground
	local bad = {}
	for i, it in p.plot.items do
		local k = `{it.x},{it.z}`
		local m = models[k]
		local exp = expectedCF(G, plot, it.x, it.z, it.r or 0)
		if not (m and exp and o) then
			table.insert(bad, `{k} no model`)
			continue
		end
		local pv = m:GetPivot()
		local a, b = cfErr(pv, exp)
		if a > 1e-3 or b > 1e-4 then
			table.insert(bad, string.format("%s pivot off %.4f / %.5f", k, a, b))
		end
		if m:GetAttribute("BuildingId") ~= it.id or m:GetAttribute("Rot") ~= (it.r or 0) then
			table.insert(bad, `{k} attrs {m:GetAttribute("BuildingId")} r{m:GetAttribute("Rot")}`)
		end
		local lp = o:ToObjectSpace(pv)
		local key = `{it.id}@{k}`
		if localPivots[key] then
			local la, lb = cfErr(lp, localPivots[key])
			if la > 1e-3 or lb > 1e-4 then
				table.insert(bad, string.format("%s plot-local pivot differs from the first slot %.4f / %.5f", k, la, lb))
			end
		else
			localPivots[key] = lp
		end
		-- front: Blender art is modelled front = -Z (PrimaryPart LookVector); placeholders front = +Z of the pivot
		if (it.r or 0) == 0 and spawn and spawn:IsA("BasePart") then
			local front = if m:GetAttribute("Placeholder") == false and m.PrimaryPart then m.PrimaryPart.CFrame.LookVector else -pv.LookVector
			local toEntrance = o:VectorToWorldSpace(Vector3.new(0, 0, 1))
			if front:Dot(toEntrance) < 0.99 then
				table.insert(bad, string.format("%s r0 front not toward the entrance (dot %.2f)", k, front:Dot(toEntrance)))
			end
		end
		local hit = workspace:Raycast(pv.Position + Vector3.new(0, 30, 0), Vector3.new(0, -60, 0), params)
		if not hit then
			table.insert(bad, `{k} no own Floor / Land under it`)
		else
			local lvl = hit.Instance:FindFirstAncestorWhichIsA("Folder")
			if lvl and lvl:GetAttribute("Unlocked") == false then
				table.insert(bad, `{k} stands on LOCKED land ({lvl.Name})`)
			end
		end
		local idx = m:GetAttribute("Index")
		local want = stars[i] or 0
		if type(idx) == "number" and m:GetAttribute("Stars") ~= (stars[idx] or 0) then
			table.insert(bad, `{k} Stars {m:GetAttribute("Stars")} vs Likes {stars[idx] or 0}`)
		elseif type(idx) ~= "number" and m:GetAttribute("Stars") ~= want then
			table.insert(bad, `{k} Stars {m:GetAttribute("Stars")} vs Likes {want}`)
		end
	end
	L:check(`{tag}: every item at its cell CFrame, same plot-local pivot as slot 1, front to the entrance, on own unlocked land, Stars = Likes`,
		#bad == 0, table.concat(bad, "; "))
	L:check(`{tag}: plot LandLevel attribute = save land level {p.land and p.land.level}`, plot:GetAttribute("LandLevel") == (p.land and p.land.level))
end

function QA.expanded(opts: any?): string
	opts = opts or {}
	local L, err = start("expanded", true)
	if not L then
		return err :: string
	end
	local G = gridInfo()
	L:line(`grid mode {G.mode}: cell {G.cell}, half {G.half}, art scale {tostring(G.art)} (run once per mode; no save migration expected)`)
	if not G.ok then
		L:skip("expanded", "Shared Grid / Config not readable")
		return L:text()
	end
	clearQaPlots(L)
	local slots = opts.slots or { 1, 2, 3, 4, 5, 6 }
	for _, city in opts.cities or { "land3", "landmax" } do
		L:section(`city {city}`)
		if not buildCity(L, city) then
			L:skip(city, "fixture / land purchase failed")
			continue
		end
		local base = profile(L)
		local snap0 = snapshot(base)
		L:line(`save: {snap0}`)
		local localPivots = {}
		for _, n in slots do
			local a = dbg(L, "assignPlot", n)
			if missing(a) or not a.ok then
				L:skip(`{city} slot {n}`, `assignPlot -> {a and a.err}`)
				continue
			end
			task.wait(0.3)
			local plot = ownPlot(L.player)
			local p = profile(L)
			if not plot then
				L:check(`{city} slot {n}: own plot`, false)
				continue
			end
			L:check(`{city} slot {n}: save unchanged by the move (no migration)`, snapshot(p) == snap0, snapshot(p))
			checkCityOnPlot(L, G, `{city} slot {n} ({plot.Name})`, plot, p, localPivots)
			if n == 4 or opts.reconnectAll then
				dbg(L, "reconnect")
				task.wait(0.3)
				local q = profile(L)
				L:check(`{city} slot {n}: SIMULATED reconnect keeps the save`, snapshot(q) == snap0, snapshot(q))
				checkCityOnPlot(L, G, `{city} slot {n} after reconnect`, ownPlot(L.player) or plot, q, localPivots)
			end
		end
	end
	dbg(L, "assignPlot", 1, nil, true)
	L:line("Client: QA.CLIENT_EXPANDED on a rotated slot (star stages visible per Stars, nothing culled at the extreme cells).")
	return L:text()
end

----------------------------------------------------------------------------------------------------- QA.geometry
-- Live world (Edit or Play). Per plot: fully expanded land rectangle (Floor + every Land part) in world XZ; gaps between
-- neighbours >= 4 studs in mode A, >= half a cell in mode B (the contract's "equivalent"; 3 studs at 6-stud cells: ask
-- Fable if B keeps 4); the measured land equals Land.maxBounds x cell; nothing of the street / props stands on the land.
-- Play + opts.tall ~= false: the tallest 1x1 building on the far corner cell next to the neighbour, plus a second one
-- beside it: footprint inside its cell, no overlap with its neighbour, clear of the next plot's land.
local function rectOf(parts: { BasePart })
	local x0, x1, z0, z1 = math.huge, -math.huge, math.huge, -math.huge
	for _, p in parts do
		local cf, s = p.CFrame, p.Size / 2
		for _, sx in { -1, 1 } do
			for _, sz in { -1, 1 } do
				local w = cf:PointToWorldSpace(Vector3.new(s.X * sx, 0, s.Z * sz))
				x0, x1, z0, z1 = math.min(x0, w.X), math.max(x1, w.X), math.min(z0, w.Z), math.max(z1, w.Z)
			end
		end
	end
	if x0 == math.huge then
		return nil
	end
	return x0, x1, z0, z1
end

local function sep(a: { number }, b: { number }): number
	local dx = math.max(b[1] - a[2], a[1] - b[2])
	local dz = math.max(b[3] - a[4], a[3] - b[4])
	if dx < 0 and dz < 0 then
		return math.max(dx, dz)
	end
	return math.sqrt(math.max(dx, 0) ^ 2 + math.max(dz, 0) ^ 2)
end

function QA.geometry(opts: any?): string
	opts = opts or {}
	local L, err = start("geometry", false)
	if not L then
		return err :: string
	end
	local G = gridInfo()
	L:line(`grid mode {G.mode}: cell {G.cell}, half {G.half}`)
	if not G.ok then
		L:skip("geometry", "Shared Grid / Config not readable")
		return L:text()
	end
	local Land, Tuning = shared("Land"), shared("Tuning")
	local minGap = math.min(4, 0.5 * G.cell)
	L:line(`neighbour gap required: {minGap} studs (>= 4 in mode A; 0.5 cell in mode B)`)
	local rects = {}
	for _, plot in plotList() do
		local parts = {}
		local floor = plot:FindFirstChild("Floor")
		if floor and floor:IsA("BasePart") then
			table.insert(parts, floor)
		end
		for _, d in ((plot:FindFirstChild("Land") and plot.Land:GetDescendants()) or {}) do
			-- the LandBorder lip (BuildWorld: LIP studs BEHIND the far land edge, by design) is not land
			if d:IsA("BasePart") and d.Name ~= "LandBorder" then
				table.insert(parts, d)
			end
		end
		local x0, x1, z0, z1 = rectOf(parts)
		if not x0 then
			L:check(`{plot.Name}: has Floor / Land`, false)
			continue
		end
		rects[plot] = { x0, x1, z0, z1 }
		L:line(string.format("%s land rect world x %.1f..%.1f z %.1f..%.1f", plot.Name, x0, x1, z0, z1))
		-- measured land vs Land.maxBounds x cell (plot-local)
		if Land and Tuning and type(Land.maxBounds) == "function" then
			local ok, mb = pcall(Land.maxBounds, Tuning)
			local o = origin(plot)
			if ok and o then
				local want = { mb.x0 * G.cell - G.half, (mb.x1 + 1) * G.cell - G.half, mb.z0 * G.cell - G.half, (mb.z1 + 1) * G.cell - G.half }
				local a = o:PointToObjectSpace(Vector3.new(x0, o.Y, z0))
				local b = o:PointToObjectSpace(Vector3.new(x1, o.Y, z1))
				local got = { math.min(a.X, b.X), math.max(a.X, b.X), math.min(a.Z, b.Z), math.max(a.Z, b.Z) }
				local e = 0
				for k = 1, 4 do
					e = math.max(e, math.abs(got[k] - want[k]))
				end
				L:check(string.format("%s: land = maxBounds x cell (plot-local x %.1f..%.1f z %.1f..%.1f, err %.3f)", plot.Name, got[1], got[2], got[3], got[4], e), e < 0.05)
			end
		end
	end
	local list = plotList()
	for i = 1, #list do
		for j = i + 1, #list do
			local a, b = rects[list[i]], rects[list[j]]
			if a and b then
				local s = sep(a, b)
				if s < 40 then -- only neighbours (the far row is ~80 studs away)
					L:check(string.format("%s | %s fully expanded land gap %.2f >= %.2f", list[i].Name, list[j].Name, s, minGap), s >= minGap - 0.01)
				end
			end
		end
	end
	-- nothing standing on any plot's land except the plot itself (flat ground and the baseplate excluded)
	local root = workspace:FindFirstChild("HAC_World")
	local hits = {}
	for _, d in (root and root:GetDescendants()) or {} do
		if d:IsA("BasePart") and not d:FindFirstAncestor("Plots") and d.Transparency < 1 and d.Size.Magnitude < 1500 then
			local top = d.Position.Y + d.Size.Y / 2
			if top > 0.6 then
				local x0, x1, z0, z1 = rectOf({ d })
				for plot, r in rects do
					if x0 and sep({ x0 :: number, x1 :: number, z0 :: number, z1 :: number }, r) < -0.05 then
						table.insert(hits, `{d:GetFullName()} on {plot.Name}`)
					end
				end
			end
		end
	end
	L:check("no street / shop / prop part stands on any plot's land", #hits == 0, table.concat(hits, "; "))
	-- tall 1x1 buildings at the edge (Play only)
	if opts.tall ~= false and RunService:IsRunning() and L.hook and L.player then
		L:section("tall 1x1 buildings at the land edge (server Request + grant + setCoins)")
		local Buildings = shared("Buildings")
		local tallest, h = nil, -1
		for id, d in (Buildings and Buildings.byId) or {} do
			local mh = tonumber(d.maxHeight) or (if d.rarity == "Celestial" then 30 elseif d.rarity == "Mythic" then 20 else 0)
			if mh > h then
				tallest, h = id, mh
			end
		end
		if not tallest then
			L:skip("tall", "no catalogue")
			return L:text()
		end
		dbg(L, "loadFixture", "post_tutorial")
		local lv = landTo(L, math.huge)
		local okB, b = pcall(Land.bounds, lv, Tuning)
		if not okB then
			L:skip("tall", "Land.bounds failed")
			return L:text()
		end
		dbg(L, "grant", { storage = { [tallest] = 2 } })
		local c1, c2 = { b.x1, b.z0 }, { b.x1 - 1, b.z0 }
		req(L, "Place", { kind = "building", id = tallest, x = c1[1], z = c1[2], r = 0 })
		req(L, "Place", { kind = "building", id = tallest, x = c2[1], z = c2[2], r = 1 })
		local plot = ownPlot(L.player)
		local ms = itemModels(plot)
		local m1, m2 = ms[`{c1[1]},{c1[2]}`], ms[`{c2[1]},{c2[2]}`]
		if not (m1 and m2 and plot) then
			L:check("both tall buildings rendered", false)
			return L:text()
		end
		local o = origin(plot) :: CFrame
		local function localRect(m: Model): { number }
			local cf, size = m:GetBoundingBox()
			local pts = {}
			for _, sx in { -1, 1 } do
				for _, sz in { -1, 1 } do
					table.insert(pts, o:PointToObjectSpace(cf:PointToWorldSpace(Vector3.new(size.X / 2 * sx, 0, size.Z / 2 * sz))))
				end
			end
			local r = { math.huge, -math.huge, math.huge, -math.huge }
			for _, pt in pts do
				r[1], r[2], r[3], r[4] = math.min(r[1], pt.X), math.max(r[2], pt.X), math.min(r[3], pt.Z), math.max(r[4], pt.Z)
			end
			return r
		end
		local r1, r2 = localRect(m1), localRect(m2)
		local _, s1 = m1:GetBoundingBox()
		for k, pair in { { m1, r1, c1 }, { m2, r2, c2 } } do
			local cr = { pair[3][1] * G.cell - G.half, (pair[3][1] + 1) * G.cell - G.half, pair[3][2] * G.cell - G.half, (pair[3][2] + 1) * G.cell - G.half }
			local inside = pair[2][1] >= cr[1] - 0.05 and pair[2][2] <= cr[2] + 0.05 and pair[2][3] >= cr[3] - 0.05 and pair[2][4] <= cr[4] + 0.05
			L:check(string.format("tall %d (%s) footprint %.2f x %.2f inside its %s-stud cell", k, tallest, pair[2][2] - pair[2][1], pair[2][4] - pair[2][3], tostring(G.cell)), inside)
		end
		local gap = sep(r1, r2)
		L:check(string.format("the two neighbours do not overlap (gap %.2f studs = the porch gap between buildings)", gap), gap >= -0.01)
		L:line(string.format("tall building height %.1f studs (catalogue maxHeight %s, art scale %s)", s1.Y, tostring(h), tostring(G.art)))
		-- clear of the next plot's land
		local wr = { math.huge, -math.huge, math.huge, -math.huge }
		local cf, size = m1:GetBoundingBox()
		for _, sx in { -1, 1 } do
			for _, sz in { -1, 1 } do
				local w = cf:PointToWorldSpace(Vector3.new(size.X / 2 * sx, 0, size.Z / 2 * sz))
				wr[1], wr[2], wr[3], wr[4] = math.min(wr[1], w.X), math.max(wr[2], w.X), math.min(wr[3], w.Z), math.max(wr[4], w.Z)
			end
		end
		local nearest = math.huge
		for p2, r in rects do
			if p2 ~= plot then
				nearest = math.min(nearest, sep(wr, r))
			end
		end
		L:check(string.format("edge building clear of the next plot's land: %.2f >= %.2f", nearest, minGap), nearest >= minGap - 0.01)
	end
	return L:text()
end

---------------------------------------------------------------------------------------------------------- QA.perf
function QA.perf(opts: any?): string
	opts = opts or {}
	local L, err = start("perf", true)
	if not L then
		return err :: string
	end
	local G = gridInfo()
	L:line(`grid mode {G.mode}: cell {G.cell}`)
	L:section("S0 baseline")
	local hb0 = heartbeat(2)
	L:line(string.format("server Heartbeat 2 s: frames %d median %.2f p95 %.2f worst %.2f ms", hb0.frames, hb0.median, hb0.p95, hb0.worst))
	L:line("HAC_World census: " .. json(census(workspace:FindFirstChild("HAC_World"))))
	L:section("S1 own plot at the largest land, every cell full; six plots full (SIMULATED busy server)")
	local T = recipe("QA_Themes")
	if T and type(T.busy) == "function" then
		local ok, out = pcall(T.busy, { others = opts.others ~= false })
		local first = if ok then string.split(tostring(out), "\n") else { "raised " .. tostring(out) }
		for _, ln in first do
			if string.find(ln, "Place requests", 1, true) or string.find(ln, "census", 1, true) or string.find(ln, "triangles", 1, true)
				or string.find(ln, "FAIL", 1, true) or string.find(ln, "passed=", 1, true) or string.find(ln, "Heartbeat", 1, true) then
				L:line("  QA_Themes.busy: " .. ln)
			end
		end
	else
		L:skip("S1", "studio/QA_Themes.luau missing: run QA_BusyPlot instead")
	end
	local plot = ownPlot(L.player)
	local c = census(plot)
	L:line("own plot census: " .. json(c))
	L:line("HAC_World census: " .. json(census(workspace:FindFirstChild("HAC_World"))))
	local hb1 = heartbeat(5)
	L:line(string.format("server Heartbeat 5 s busy: frames %d median %.2f p95 %.2f worst %.2f ms", hb1.frames, hb1.median, hb1.p95, hb1.worst))
	L:check("server heartbeat median <= 20 ms with every plot full (Studio, this PC)", hb1.median <= 20, string.format("%.2f", hb1.median))
	-- one Mythic Place on the busy plot, timed (the client measures the frame side: CLIENT_FRAMES ACTION = "mythic")
	local Buildings = shared("Buildings")
	local mythic = nil
	for id, d in (Buildings and Buildings.byId) or {} do
		if d.rarity == "Mythic" and (mythic == nil or id < mythic) then
			mythic = id
		end
	end
	if mythic then
		local p = profile(L)
		local free = nil
		for _, it in (p and p.plot.items) or {} do
			free = free or { it.x, it.z }
		end
		if free then
			req(L, "Store", { x = free[1], z = free[2] }, true)
			dbg(L, "grant", { storage = { [mythic] = 1 } }, nil, true)
			local t0 = os.clock()
			local r = req(L, "Place", { kind = "building", id = mythic, x = free[1], z = free[2], r = 0 }, true)
			L:line(string.format("Mythic %s Place on the full plot: ok=%s err=%s, %.2f ms (server incl. render + StateChanged)", mythic, tostring(r.ok), tostring(r.err), (os.clock() - t0 - PACE) * 1000))
		end
	end
	L:line("")
	L:line("NEXT (client, this PC): QA.CLIENT_FRAMES with ACTION = \"idle\", \"mythic\", \"hatch\" (5 s each; reduced motion off and on).")
	L:line("Then QA.cleanup().")
	return L:text()
end

----------------------------------------------------------------------------------------------------- QA.interrupts
-- Refused, slow, duplicate and lost-reply placement requests (server Request + SIMULATED network). The client half
-- (optimistic local place, settle, correction, toast) is QA.CLIENT_INTERRUPT with the same netSim set from here.
function QA.interrupts(opts: any?): string
	opts = opts or {}
	local L, err = start("interrupts", true)
	if not L then
		return err :: string
	end
	if opts.client then
		-- prepare the client half: "slow" = every Place waits 2 s; "refuse" = the next Place is refused before commit
		local spec = if opts.client == "refuse" then { failNext = "before", action = "Place", err = "qa_refused" }
			else { delay = 2, action = "Place" }
		local r = dbg(L, "netSim", spec)
		dbg(L, "grant", { storage = { cozy_cottage = 3, oak_tree = 3 } })
		L:line("client half prepared (" .. tostring(opts.client) .. "); run QA.CLIENT_INTERRUPT now, then QA.interrupts({clear = true})")
		L:check("netSim accepted", r and r.ok)
		return L:text()
	end
	if opts.clear then
		dbg(L, "netSim", nil)
		return L:text()
	end
	dbg(L, "loadFixture", "post_tutorial") -- oak 2,4 / cottage 3,4 / bakery 4,4, flowerbed 3,5
	dbg(L, "grant", { storage = { cozy_cottage = 4 } }, nil, true)
	local function items(): string
		return itemsText(profile(L))
	end
	L:section("I1 refused placements: state comes back, nothing changes")
	local before = items()
	for _, case in {
		{ "occupied", { kind = "building", id = "cozy_cottage", x = 3, z = 4, r = 0 } },
		{ "out_of_bounds", { kind = "building", id = "cozy_cottage", x = 100, z = 0, r = 0 } },
		{ "not_in_storage", { kind = "building", id = "grand_market_hall", x = 6, z = 6, r = 0 } },
		{ "bad_cell", { kind = "building", id = "cozy_cottage", x = 6, z = 6, r = 5 } },
	} do
		local r = req(L, "Place", case[2], true)
		L:check(`Place -> {case[1]} with a state to correct from`, r.ok == false and r.err == case[1] and type(r.state) == "table", `{r.err} state {type(r.state)}`)
	end
	local r = req(L, "Move", { fromX = 6, fromZ = 6, x = 6, z = 5 }, true)
	L:check("Move from an empty cell -> nothing_there", r.ok == false and r.err == "nothing_there", r.err)
	L:check("items unchanged by refusals", items() == before, items())
	L:section("I2 double tap: two identical Place requests in one frame")
	local s0 = (profile(L).storage.cozy_cottage or 0)
	local got = {}
	for k = 1, 2 do
		task.spawn(function()
			got[k] = rawReq(L, "Place", { kind = "building", id = "cozy_cottage", x = 6, z = 6, r = 0 })
		end)
	end
	task.wait(0.6)
	local okN = 0
	for k = 1, 2 do
		if got[k] and got[k].ok then
			okN += 1
		end
	end
	L:line(`replies: {json({ got[1] and got[1].err or "ok", got[2] and got[2].err or "ok" })}`)
	L:check("exactly one placed, storage -1 once", okN == 1 and (profile(L).storage.cozy_cottage or 0) == s0 - 1, okN)
	L:section("I3 slow reply (SIMULATED network: 1.5 s on Place)")
	dbg(L, "netSim", { delay = 1.5, action = "Place" })
	local t0 = os.clock()
	r = rawReq(L, "Place", { kind = "building", id = "cozy_cottage", x = 6, z = 5, r = 0 })
	local dt = os.clock() - t0
	L:check(string.format("slow Place still applies once (%.2f s)", dt), r.ok and dt >= 1.4, r.err)
	dbg(L, "netSim", nil, nil, true)
	task.wait(PACE)
	L:section("I4 lost reply (applied, reply says network), then the client's retry")
	dbg(L, "netSim", { failNext = "after", action = "Place", err = "network" })
	r = rawReq(L, "Place", { kind = "building", id = "cozy_cottage", x = 5, z = 5, r = 0 })
	task.wait(PACE)
	L:check("lost reply: err network", r.ok == false and r.err == "network", r.err)
	L:check("the building IS placed (the client must take the pushed state, not its own guess)", string.find(items(), "cozy_cottage@5,5", 1, true) ~= nil, items())
	r = req(L, "Place", { kind = "building", id = "cozy_cottage", x = 5, z = 5, r = 0 }, true)
	L:check("retry of the same placement -> occupied (no second copy)", r.ok == false and (r.err == "occupied" or r.err == "not_in_storage"), r.err)
	dbg(L, "netSim", nil, nil, true)
	L:section("I5 refused before commit (SIMULATED network): nothing applied")
	dbg(L, "netSim", { failNext = "before", action = "Move", err = "network" })
	before = items()
	r = rawReq(L, "Move", { fromX = 6, fromZ = 6, x = 7, z = 7 })
	task.wait(PACE)
	L:check("Move refused before commit", r.ok == false and r.err == "network", r.err)
	L:check("items unchanged", items() == before, items())
	dbg(L, "netSim", nil, nil, true)
	L:section("I6 two Moves of the same building in one frame")
	got = {}
	for k, dest in { { 7, 6 }, { 7, 5 } } do
		task.spawn(function()
			got[k] = rawReq(L, "Move", { fromX = 6, fromZ = 6, x = dest[1], z = dest[2] })
		end)
	end
	task.wait(0.6)
	local after = items()
	local n66 = select(2, string.gsub(after, "@6,6r", ""))
	local moved = select(2, string.gsub(after, "@7,6r", "")) + select(2, string.gsub(after, "@7,5r", ""))
	L:check("one Move applies, the second finds nothing_there; one building, not two", moved == 1 and n66 == 0,
		`{json({ got[1] and got[1].err or "ok", got[2] and got[2].err or "ok" })} {after}`)
	L:line("Client half: QA.interrupts({client = \"slow\"}) / ({client = \"refuse\"}) then QA.CLIENT_INTERRUPT.")
	return L:text()
end

----------------------------------------------------------------------------------------------------- QA.twoClient
-- Two real clients (StudioTestService:ExecuteMultiplayerTestAsync(2) from Edit), SERVER context.
--   step "setup": both get post_tutorial; Player2 places a cottage at 6,6 (server Request) and the server model's world
--                 pivot is printed for CLIENT_SEE_OTHER on Player1; Player1's save is unchanged.
--   step "visitor": Player1 asks to Place on Player2's plot (plotOwner) -> not_your_plot.
function QA.twoClient(opts: any?): string
	opts = opts or {}
	local L, err = start("twoClient", true)
	if not L then
		return err :: string
	end
	local ps = Players:GetPlayers()
	table.sort(ps, function(a, b)
		return a.UserId > b.UserId -- Studio test ids -1, -2: Player1 first
	end)
	local who = {}
	for _, p in ps do
		local pl = ownPlot(p)
		table.insert(who, p.Name .. " " .. tostring(p.UserId) .. " plot " .. (if pl then pl.Name else "?"))
	end
	L:line("players: " .. #ps .. " (" .. table.concat(who, ", ") .. ")")
	if #ps < 2 then
		L:skip("twoClient", "needs two real clients (ExecuteMultiplayerTestAsync(2))")
		return L:text()
	end
	local P1, P2 = ps[1], ps[2]
	if (opts.step or "setup") == "setup" then
		dbg(L, "loadFixture", "post_tutorial", nil, false, P1)
		dbg(L, "loadFixture", "post_tutorial", nil, false, P2)
		local s1 = snapshot(profile(L, P1))
		dbg(L, "grant", { storage = { cozy_cottage = 1 } }, nil, false, P2)
		local r = req(L, "Place", { kind = "building", id = "cozy_cottage", x = 6, z = 6, r = 1 }, false, P2)
		L:check("Player2 Place 6,6 ok", r.ok, r.err)
		local m = itemModels(ownPlot(P2))["6,6"]
		L:check("server rendered it on Player2's plot", m ~= nil)
		if m then
			local cf = m:GetPivot()
			L:line(string.format("CLIENT_SEE_OTHER CONFIG: OWNER = %d, CELL = {6, 6}, WANT = CFrame.new(%.4f, %.4f, %.4f) (pivot position; Rot 1)",
				P2.UserId, cf.X, cf.Y, cf.Z))
		end
		L:check("Player1's save unchanged", snapshot(profile(L, P1)) == s1)
	else
		local r = req(L, "Place", { kind = "building", id = "oak_tree", x = 1, z = 1, r = 0, plotOwner = P2.UserId }, false, P1)
		L:check("Player1 Place naming Player2's plot -> not_your_plot", r.ok == false and r.err == "not_your_plot", r.err)
	end
	return L:text()
end

------------------------------------------------------------------------------------------------------- QA.cleanup
function QA.cleanup(): string
	local L, err = start("cleanup", true)
	if not L then
		return err :: string
	end
	clearQaPlots(L)
	local T = recipe("QA_Themes")
	if T and type(T.cleanup) == "function" then
		pcall(T.cleanup)
	end
	dbg(L, "netSim", nil)
	dbg(L, "assignPlot", 1)
	dbg(L, "resetProfile")
	return L:text()
end

------------------------------------------------------------------------------------------------- client snippets
-- Each snippet runs in a CLIENT execute_luau (its own require cache: it reaches the RUNNING client only through
-- LocalPlayer.HAC_ClientDebug). Hooks placeInfo / placeAt(id, x, z, r) / beginPlace(id, {x, z, r}) / rotate(+-1) /
-- confirm / pickUp(x, z) / cancelPlace / donePlace / setViewport(w, h) are worker 9's (docs/PLACEMENT_NOTES.md section
-- 9, read while it was being written); every call is guarded and falls back where it can (labelled).
local CLIENT_HEAD = [==[
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")
local me = Players.LocalPlayer
local hook = me:FindFirstChild("HAC_ClientDebug")
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local function enc(v) local ok, s = pcall(function() return HttpService:JSONEncode(v) end); return if ok then s else tostring(v) end
local function call(cmd, ...)
	if not hook then return nil end
	local args = table.pack(...)
	local ok, r = pcall(function() return hook:Invoke(cmd, table.unpack(args, 1, args.n)) end)
	if not ok then add("hook " .. cmd .. " raised: " .. tostring(r)); return nil end
	return r
end
local function own()
	for _, p in workspace.HAC_World.Plots:GetChildren() do if p:GetAttribute("OwnerUserId") == me.UserId then return p end end
end
local function origin(p) local f = p and p:FindFirstChild("Floor"); return f and f.CFrame * CFrame.new(0, f.Size.Y / 2, 0) end
local Grid = require(RS.HAC.Shared.Grid)
local function cellCF(p, x, z, r) return origin(p) * CFrame.new(Grid.cellToLocal(x, z)) * CFrame.Angles(0, (r or 0) * math.pi / 2, 0) end
local function cfErr(a, b) local d = a:ToObjectSpace(b); local _, ang = d:ToAxisAngle(); ang = math.abs(ang) % (2 * math.pi); return d.Position.Magnitude, math.min(ang, 2 * math.pi - ang) end
local function ghost() local fx = workspace:FindFirstChild("HAC_ClientFX"); return (fx and fx:FindFirstChild("HAC_Ghost")) or workspace:FindFirstChild("HAC_Ghost", true) end
-- placement state, flattened: worker 9's placeInfo (Placement.debugInfo: phase, ghost {x, z, r, valid, reason, hint,
-- visual {x, z, angle, atRest}}, jobs, camera, plotView, ...), else the scene (ghost + GhostMark) [fallback labelled]
local function info()
	local i = call("placeInfo")
	if type(i) == "table" then
		local g = type(i.ghost) == "table" and i.ghost or {}
		return { active = i.phase == "ghost" or i.phase == "moving", phase = i.phase, mode = g.mode, id = g.id, x = g.x, z = g.z, r = g.r,
			valid = g.valid, reason = g.reason, hint = g.hint, visual = g.visual, jobs = i.jobs, camera = i.camera,
			plotView = i.plotView, inFlight = i.requestInFlight, raw = i }, "placeInfo"
	end
	local g = ghost()
	local word
	for _, d in me.PlayerGui:GetDescendants() do if d.Name == "Word" and d:IsA("TextLabel") and d.Parent and d.Parent.Parent and d.Parent.Parent.Name == "GhostMark" then word = d.Text end end
	return { active = g ~= nil, word = word }, "scene fallback (no placeInfo hook)"
end
-- SIMULATED phone frame: worker 9's setViewport(w, h) (nil clears; fires the real relayout path), else preview(Vector2)
local function setViewport(size)
	local r = if size then call("setViewport", size.X, size.Y) else call("setViewport")
	if type(r) == "table" then return "setViewport" end
	call("preview", size)
	return "preview fallback (UI.setPreview; fires UI.layoutChanged)"
end
-- wait until the ghost is at rest (placeInfo visual.atRest), at most `limit` s; returns seconds waited or nil
local function untilRest(limit)
	local t0 = os.clock()
	while os.clock() - t0 < (limit or 0.5) do
		local i = info()
		if type(i.visual) == "table" and i.visual.atRest then return os.clock() - t0 end
		RunService.RenderStepped:Wait()
	end
	return nil
end
local function frameRect()
	local hud = me.PlayerGui:FindFirstChild("HAC_Hud")
	local root = hud and hud:FindFirstChild("Root")
	if root then return root.AbsolutePosition, root.AbsoluteSize end
	local v = workspace.CurrentCamera.ViewportSize
	return Vector2.zero, v
end
]==]

QA.CLIENT_PLACEINFO = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_PLACEINFO: start a placement by REAL input first (Inventory -> a building), then run.
-- Readable without colour: a shape (tick / cross) AND a word (Free / Taken) that agree with validity; Confirm bar
-- buttons >= 48 px inside the phone frame; the logical cell is exact; the ghost sits on that cell's CFrame.
-- BEGIN_ID: nil = use the placement started by real input; an id = start one through the beginPlace hook at CELL.
local BEGIN_ID, CELL = nil, nil -- e.g. "sb_porch_bungalow", { 3, 4 } (a taken cell shows the blocked mark)
if BEGIN_ID then call("aim", "top", true) end -- M15 (W8, RV5 F8): the Top view first: a hook start is not refused away from home and its pose holds
if BEGIN_ID then call("beginPlace", BEGIN_ID, CELL and { x = CELL[1], z = CELL[2] } or nil) end
untilRest(0.5)
local i, src = info()
add("placement state (" .. src .. "): " .. enc(i))
check("a placement is active", i.active ~= false and (i.active or ghost() ~= nil))
local p = own()
local g = ghost()
if g and p and i.x and i.z then
	local a, b = cfErr(g:GetPivot(), cellCF(p, i.x, i.z, i.r))
	check(string.format("ghost on its logical cell %d,%d r%d (pos %.4f ang %.5f; after the <= 60 ms ease)", i.x, i.z, i.r or 0, a, b), a < 0.01 and b < 1e-3)
end
local mark
for _, d in me.PlayerGui:GetDescendants() do if d.Name == "GhostMark" then mark = d end end
if mark then
	local plate = mark:FindFirstChildOfClass("Frame")
	local okV = plate and plate:FindFirstChild("Ok") and plate.Ok.Visible
	local noV = plate and plate:FindFirstChild("No") and plate.No.Visible
	local word = plate and plate:FindFirstChild("Word") and plate.Word.Text
	add(string.format("mark: tick %s cross %s word %q", tostring(okV), tostring(noV), tostring(word)))
	local BLOCKED = { Taken = true, ["Locked land"] = true, ["Off plot"] = true }
	check("exactly one shape shown", (okV and not noV) or (noV and not okV))
	check("word agrees with the shape (Fits + tick / Taken, Locked land, Off plot + cross)", (okV and word == "Fits") or (noV and BLOCKED[word] == true), word)
	if i.valid ~= nil then check("word agrees with validity", (i.valid and word == "Fits") or (not i.valid and BLOCKED[word] == true)) end
	local hintL = plate and plate:FindFirstChild("Hint")
	add("mark second line (Likes / income preview): " .. tostring(hintL and hintL.Visible and hintL.Text) .. "; placeInfo hint " .. tostring(i.hint))
else
	add("no GhostMark found (worker 9 may have renamed it): read the capture")
end
-- blocked cells outlined: the footprint plate HAC_GhostPlate carries a SelectionBox (red on a blocked cell)
local plateM = workspace:FindFirstChild("HAC_GhostPlate", true)
local box = plateM and plateM:FindFirstChildWhichIsA("SelectionBox", true)
add("footprint plate " .. tostring(plateM and plateM:GetFullName()) .. " outline " .. tostring(box and box.Visible ~= false and box.Color3))
if i.valid == false then check("blocked cell: outlined plate present", box ~= nil) end
local pos, size = frameRect()
for _, barName in { "ConfirmBar", "SelectBar" } do
	local bar = me.PlayerGui:FindFirstChild(barName, true)
	if bar and bar.Visible then
		for _, b in bar:GetDescendants() do
			if b:IsA("GuiButton") and b.Visible and b.AbsoluteSize.X > 0 then
				local inside = b.AbsolutePosition.X >= pos.X - 1 and b.AbsolutePosition.Y >= pos.Y - 1 and b.AbsolutePosition.X + b.AbsoluteSize.X <= pos.X + size.X + 1 and b.AbsolutePosition.Y + b.AbsoluteSize.Y <= pos.Y + size.Y + 1
				check(string.format("%s %s %.0fx%.0f >= 48 px and inside the frame", barName, b.Name, b.AbsoluteSize.X, b.AbsoluteSize.Y), math.min(b.AbsoluteSize.X, b.AbsoluteSize.Y) >= 48 and inside)
			end
		end
	end
end
local likes = 0
for _, d in me.PlayerGui:GetDescendants() do if (d:IsA("BillboardGui") or d:IsA("Frame")) and string.find(string.lower(d.Name), "ghost") and d.Name ~= "GhostMark" then likes += 1 end end
add("Likes preview objects named *ghost* (besides the mark): " .. likes .. " (contract: Likes preview on the ghost; also the mark's second line)")
return string.format("CLIENT_PLACEINFO passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_SNAP = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_SNAP: placement active (REAL input, or BEGIN_ID through beginPlace). Moves the ghost through the
-- "moveTo" hook (the same function a drag ends in) to each target and samples the ghost every frame: the logical cell is
-- exact at once; the ghost covers 95% of the step within 60 ms (+1 frame; worker 9's spring: 5% left after ~59 ms),
-- never overshoots (no point past the target), and is EXACTLY on the cell CFrame at rest (<= 200 ms).
local BEGIN_ID = nil -- e.g. "sb_porch_bungalow"
local TARGETS = { { 1, 1 }, { 5, 2 }, { 2, 6 }, { 6, 6 } }
if BEGIN_ID then call("aim", "top", true); call("beginPlace", BEGIN_ID) end -- M15 (W8, RV5 F8): Top view first
untilRest(0.5)
local p = own()
for _, t in TARGETS do
	local g0 = ghost()
	local from = g0 and g0:GetPivot().Position
	local a = call("moveTo", t[1], t[2])
	local i = info()
	check(string.format("logical cell = %d,%d immediately", t[1], t[2]), (type(a) == "table" and a.x == t[1] and a.z == t[2]) or (i.x == t[1] and i.z == t[2]), enc(a))
	local want = cellCF(p, t[1], t[2], (i and i.r) or 0)
	local step = from and (from - want.Position).Magnitude or 0
	local t0, near, exact, overshoot = os.clock(), nil, nil, 0
	while os.clock() - t0 < 0.4 do
		RunService.RenderStepped:Wait()
		local g = ghost()
		if g and from then
			local pos = g:GetPivot().Position
			local e = (pos - want.Position).Magnitude
			if not near and e <= 0.05 * step + 1e-3 then near = os.clock() - t0 end
			if not exact and cfErr(g:GetPivot(), want) < 1e-3 then exact = os.clock() - t0 end
			-- overshoot: moved past the target along the step direction
			local dir = (want.Position - from)
			if dir.Magnitude > 0 then overshoot = math.max(overshoot, (pos - want.Position):Dot(dir.Unit)) end
		end
	end
	check(string.format("%d,%d: 95%% of the %.1f-stud step in %.0f ms (<= 60 + 1 frame)", t[1], t[2], step, (near or 9) * 1000), near ~= nil and near <= 0.06 + 1 / 30)
	check(string.format("%d,%d: exactly on the cell CFrame at rest after %.0f ms (<= 200)", t[1], t[2], (exact or 9) * 1000), exact ~= nil and exact <= 0.2)
	check(string.format("%d,%d: no overshoot (%.3f studs past the cell)", t[1], t[2], overshoot), overshoot <= 0.02)
end
return string.format("CLIENT_SNAP passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_ROTATION = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_ROTATION: a ghost out (REAL input, or BEGIN_ID through beginPlace). N turns forward through the
-- "rotate" hook (Placement.rotate(1), the R key's function), then N back (rotate(-1), Shift+R): at rest after every turn
-- the ghost is EXACTLY on the cell CFrame for r and placeInfo visual.angle = r * pi / 2; after each N (a multiple of 4)
-- the ghost CFrame equals the start. STEP "keys": record now, press R N times by REAL keys (user_keyboard_input),
-- then STEP "check" compares (real input path).
local N, STEP, BEGIN_ID = 100, "hook", nil -- STEP "hook" | "keys" | "check"; BEGIN_ID e.g. "sb_porch_bungalow"
if BEGIN_ID then call("aim", "top", true); call("beginPlace", BEGIN_ID) end -- M15 (W8, RV5 F8): Top view first
untilRest(0.5)
local p = own()
local function now() local g = ghost(); local i = info(); return g and g:GetPivot(), i end
local base, i0 = now()
local r0 = i0.r
if not base then return "CLIENT_ROTATION: no ghost out (start a placement first)" end
if STEP == "keys" then
	me:SetAttribute("QA_RotBase", base); me:SetAttribute("QA_RotBaseR", r0 or -1)
	return "CLIENT_ROTATION base recorded: " .. tostring(base) .. " r " .. tostring(r0) .. ". Now press R " .. N .. " times (real keys), then STEP = \"check\"."
end
if STEP == "check" then base = me:GetAttribute("QA_RotBase"); r0 = me:GetAttribute("QA_RotBaseR"); untilRest(0.5) end
if STEP == "hook" then
	N = N - N % 4
	if r0 == nil then add("placeInfo has no r: r checks assume r0 = 0"); r0 = 0 end
	for _, dir in { 1, -1 } do
		local worst, angWorst, notRest, wrongR = 0, 0, 0, 0
		for k = 1, N do
			local ri = call("rotate", dir)
			if type(ri) ~= "table" then add("rotate hook missing: use STEP \"keys\""); break end
			if not untilRest(0.4) then notRest += 1 end
			local cf, i = now()
			local want_r = (r0 + dir * k) % 4
			if i.r ~= nil and i.r ~= want_r then wrongR += 1 end
			if cf and i.x then
				local a, b = cfErr(cf, cellCF(p, i.x, i.z, want_r))
				worst = math.max(worst, a + b)
			end
			if type(i.visual) == "table" and type(i.visual.angle) == "number" then
				angWorst = math.max(angWorst, math.abs(i.visual.angle - want_r * math.pi / 2))
			end
		end
		check(string.format("%d turns (dir %d): r always (r0 %+d k) mod 4 (%d wrong), at rest within 0.4 s (%d not)", N, dir, dir, wrongR, notRest), wrongR == 0 and notRest == 0)
		check(string.format("dir %d: ghost exactly on the cell CFrame for r at rest (worst %.6f), visual.angle = r*pi/2 (worst %.7f)", dir, worst, angWorst), worst < 1e-4 and angWorst < 1e-6)
		local cfEnd = now()
		local a, b = 999, 999
		if cfEnd then a, b = cfErr(cfEnd, base) end
		check(string.format("dir %d: after %d turns the ghost CFrame equals the start (pos %.6f ang %.7f)", dir, N, a, b), a < 1e-4 and b < 1e-5)
	end
end
local cf, i = now()
if STEP == "check" and cf and base then
	local a, b = cfErr(cf, base)
	check(string.format("after %d real R presses the ghost CFrame equals the start (pos %.6f ang %.7f)", N, a, b), a < 1e-4 and b < 1e-5)
end
check("r back to the start", i.r == nil or r0 == nil or i.r == r0, tostring(i.r) .. " vs " .. tostring(r0))
add("lastRotation (kept for the next placement): " .. tostring(i.raw and i.raw.lastRotation) .. ". Place, start the next one: placeInfo ghost.r must equal it.")
return string.format("CLIENT_ROTATION passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_VIEWPORT = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_VIEWPORT: phone rotation while a dialog is open. For DIALOG: open it (hook; Build view needs a
-- placement started by REAL input), setViewport landscape -> measure (before), portrait -> measure (after), landscape ->
-- measure (back). After each turn: dialog still open, every visible part inside the frame, buttons >= 48 px, the layout
-- CHANGED with the orientation (catches "keeps the old layout until reopened"); Plot / Build view: camera re-framed to
-- Land.camera(level, portrait). SIMULATED phone frame only: a real device rotation cannot be tested here.
local DIALOG = "land" -- "land" | "plotview" | "buildview" | "inventory" | "shop" | "reveal"
local STORED_ID, STORED_CELL = nil, { 6, 6 } -- plotview / buildview: a building id the Inventory holds (grant), a free cell
local LAND, PORT = Vector2.new(844, 390), Vector2.new(390, 844)
local Land = require(RS.HAC.Shared.Land)
local Tuning = require(RS.HAC.Shared.Tuning)
local function open()
	if DIALOG == "land" then return call("landConfirm") end
	if DIALOG == "inventory" then return call("openInventory", "buildings") end
	if DIALOG == "shop" then return call("openShop") end
	if DIALOG == "reveal" then return call("reveal", { buildingId = "cozy_cottage", rarity = "Common", family = "Home", theme = "cottage", ["repeat"] = false }) end
	if DIALOG == "plotview" then
		-- Plot view = the Build view without a ghost: after a placement the session rests there (worker 9). Place one
		-- stored building with placeAt (STORED_ID at STORED_CELL), or click the Plot button by REAL input first.
		-- M15 (W8): a placement no longer opens the overhead view; the Top view is opened on request (the avatar must
		-- stand on its own plot for any placement since third person)
		if not info().plotView then call("aim", "top", true); task.wait(1) end
		if not info().plotView then
			for _, b in me.PlayerGui:GetDescendants() do if b:IsA("GuiButton") and string.find(b:GetFullName(), "Plot") and b.Visible then add("REAL CLICK the Plot button: " .. b:GetFullName()) break end end
		end
		return info().plotView
	end
	if not info().active and STORED_ID then call("beginPlace", STORED_ID) end -- buildview: a ghost out
	if not info().plotView then call("aim", "top", true); task.wait(1) end -- M15 (W8): the Top view only on request
	return info().active
end
local function counters()
	local d = call("info")
	return type(d) == "table" and { land = d.land and d.land.relayouts, reveal = d.revealRelayouts } or {}
end
local function dialogRoot()
	if DIALOG == "buildview" then return me.PlayerGui:FindFirstChild("ConfirmBar", true) end
	if DIALOG == "plotview" then return me.PlayerGui:FindFirstChild("DoneBar", true) end
	local modal = me.PlayerGui:FindFirstChild("HAC_Modal")
	local root = modal and modal:FindFirstChild("Root")
	if not root then return nil end
	local rs = root.AbsoluteSize
	local best, area = nil, 0
	for _, d in root:GetDescendants() do
		local s = d:IsA("GuiObject") and d.Visible and d.AbsoluteSize
		-- the dialog = the largest visible object smaller than the root (a full-root scrim is not the dialog)
		if s and s.X * s.Y > area and not (s.X >= rs.X - 2 and s.Y >= rs.Y - 2) and string.find(d.Name, "Scrim") == nil then best, area = d, s.X * s.Y end
	end
	return best
end
local function measure(tag)
	task.wait(0.6)
	local pos, size = frameRect()
	local d = dialogRoot()
	local m = { tag = tag, frame = string.format("%.0fx%.0f", size.X, size.Y) }
	if d then
		m.rect = string.format("%.0f,%.0f %.0fx%.0f", d.AbsolutePosition.X, d.AbsolutePosition.Y, d.AbsoluteSize.X, d.AbsoluteSize.Y)
		local outside, small = {}, {}
		for _, o in d:GetDescendants() do
			if o:IsA("GuiObject") and o.Visible and o.AbsoluteSize.X > 1 then
				local ap, as = o.AbsolutePosition, o.AbsoluteSize
				if ap.X < pos.X - 1 or ap.Y < pos.Y - 1 or ap.X + as.X > pos.X + size.X + 1 or ap.Y + as.Y > pos.Y + size.Y + 1 then table.insert(outside, o.Name) end
				if o:IsA("GuiButton") and math.min(as.X, as.Y) < 48 then table.insert(small, string.format("%s %.0fx%.0f", o.Name, as.X, as.Y)) end
			end
		end
		m.outside, m.small = outside, small
	end
	local cam = workspace.CurrentCamera
	local p = own()
	if p and (DIALOG == "plotview" or DIALOG == "buildview") then
		local lc = origin(p):PointToObjectSpace(cam.CFrame.Position)
		m.cam = lc
		local st = call("state")
		local level = (st and st.land and st.land.level) or 1
		-- W8b (M15): since the free-build pass (2026-11-12) the view is Land.planView fitted to the real free screen
		-- ("fit" = the whole land, "follow" = a window when whole-land cells would be under Land.VIEW_FIT.MIN_CELL_PX);
		-- Land.camera's tables are only its fallback. Expect the plan for the geometry Placement reports (placeInfo.view).
		local pv = call("placeInfo")
		local v = type(pv) == "table" and pv.view or nil
		local b = st and st.land and st.land.bounds
		local ok, c = false, nil
		if type(v) == "table" and type(b) == "table" and type(Land.fitView) == "function" then
			local geom = { w = v.viewport[1], h = v.viewport[2], insets = v.insets, bar = v.bar, fov = v.fov }
			if v.mode == "follow" and type(v.window) == "table" then
				-- the window Placement framed (it follows the ghost): the same closed-form fit Land.planView uses
				ok, c = pcall(Land.fitInRect, { Land.studRect(v.window) }, v.free, geom.w, geom.h, v.fov, v.pitch)
			else
				ok, c = pcall(Land.fitView, geom, { x0 = b.x0, x1 = b.x1, z0 = b.z0, z1 = b.z1 })
			end
			m.planMode = v.mode
		end
		if not (ok and c) then
			ok, c = pcall(Land.camera, level, Tuning, size.Y > size.X, cam.FieldOfView) -- the tables: the fallback only
		end
		if ok and c then m.camErr = (lc - Vector3.new(c.offset.x, c.offset.y, c.offset.z)).Magnitude; m.fov = cam.FieldOfView end
	end
	add(tag .. ": " .. enc({ frame = m.frame, rect = m.rect, outside = m.outside, small = m.small, cam = m.cam and tostring(m.cam), camErr = m.camErr }))
	return m, d
end
local how = setViewport(LAND)
add("viewport via " .. how)
local opened = open()
add("open " .. DIALOG .. " -> " .. tostring(opened))
local before, d0 = measure("before (landscape)")
check("dialog / view open before the turn", d0 ~= nil or before.cam ~= nil)
local c0 = counters()
setViewport(PORT)
local after, d1 = measure("after (portrait)")
local c1 = counters()
add("relayout counters (Hud.land.relayouts, Hud.revealRelayouts) " .. enc(c0) .. " -> " .. enc(c1))
if DIALOG == "land" and c0.land ~= nil then check("land dialog rebuilt while open (land.relayouts +1)", (c1.land or 0) > c0.land) end
if DIALOG == "reveal" and c0.reveal ~= nil then check("reveal card rebuilt while open (revealRelayouts +1)", (c1.reveal or 0) > c0.reveal) end
check("still open after the turn", d1 ~= nil or after.cam ~= nil)
check("nothing outside the portrait frame", after.outside == nil or #after.outside == 0, after.outside and table.concat(after.outside, ","))
check("tap targets >= 48 px", after.small == nil or #after.small == 0, after.small and table.concat(after.small, ","))
check("layout changed with the orientation (not the old landscape layout)", (before.rect ~= after.rect) or (before.cam ~= nil and after.cam ~= nil and (before.cam - after.cam).Magnitude > 1), tostring(before.rect) .. " -> " .. tostring(after.rect))
if after.camErr then check(string.format("camera re-framed to the planned view portrait (%s, err %.2f studs)", tostring(after.planMode), after.camErr), after.camErr < 1) end
setViewport(LAND)
local back, d2 = measure("back (landscape)")
check("back in landscape: nothing outside", back.outside == nil or #back.outside == 0, back.outside and table.concat(back.outside, ","))
if back.camErr then check(string.format("camera back to the planned view landscape (%s, err %.2f)", tostring(back.planMode), back.camErr), back.camErr < 1) end
setViewport(nil)
add("NOT TESTED: a real device rotation (simulated phone frame inside the Studio window only).")
return string.format("CLIENT_VIEWPORT %s passed=%d failed=%d\n", DIALOG, pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_CAMERA = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_CAMERA.
--   MODE "shot": put the camera at a fixed plot-local spot for before/after captures (same city, same camera, grid A,
--     grid B and the pre-pass baseline). SHOTS are plot-local STUDS (not cells) so both grid modes are seen from the same
--     place; paste the positions from docs/GRID_NOTES.md (worker 8) over these when that file exists.
--   MODE "watch": sample the camera every frame for SECONDS while doing pick up / move / confirm / cancel by REAL input;
--     reports per-frame jumps (contract: the camera does not jump).
--   MODE "reset": camera back to Custom.
local MODE, SHOT, SECONDS = "shot", "normal", 8
local SHOTS = {
	normal = { offset = Vector3.new(0, 16, 62), target = Vector3.new(0, 2, 10), fov = 70 }, -- avatar on the porch, default follow distance
	high = { offset = Vector3.new(0, 46, 40), target = Vector3.new(0, 0, 4), fov = 70 },    -- pre-pass Build view (level 1)
	street = { offset = Vector3.new(30, 8, 70), target = Vector3.new(0, 4, 0), fov = 70 },  -- from the sidewalk, three-quarter
}
local cam = workspace.CurrentCamera
local p = own()
if MODE == "reset" then cam.CameraType = Enum.CameraType.Custom; return "camera Custom" end
if MODE == "shot" then
	local s = SHOTS[SHOT]
	local o = origin(p)
	cam.CameraType = Enum.CameraType.Scriptable
	cam.FieldOfView = s.fov
	cam.CFrame = CFrame.lookAt(o:PointToWorldSpace(s.offset), o:PointToWorldSpace(s.target))
	return string.format("CLIENT_CAMERA shot %s on %s: plot-local offset %s target %s fov %d (cell %s studs). Capture now; MODE reset after.", SHOT, p.Name, tostring(s.offset), tostring(s.target), s.fov, tostring(Grid.CELL_STUDS))
end
local last, t0 = cam.CFrame, os.clock()
local jumps, worstP, worstA, frames, typeChanges, lastType = 0, 0, 0, 0, 0, cam.CameraType
while os.clock() - t0 < SECONDS do
	RunService.RenderStepped:Wait()
	frames += 1
	local cf = cam.CFrame
	local a, b = cfErr(last, cf)
	if cam.CameraType ~= lastType then typeChanges += 1; lastType = cam.CameraType
	else
		worstP, worstA = math.max(worstP, a), math.max(worstA, b)
		if a > 2 or b > math.rad(10) then jumps += 1 end
	end
	last = cf
end
check(string.format("no camera jump in %d frames (worst per-frame %.2f studs / %.1f deg; %d mode switches excluded)", frames, worstP, math.deg(worstA), typeChanges), jumps == 0, jumps)
return string.format("CLIENT_CAMERA watch passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_FRAMES = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_FRAMES: frame time over SECONDS (median / p95 / worst), Fx caps incl. the VFX mesh cap of 12
-- (Fx._stats().meshes vs caps.meshes), instance counts. ACTION: "idle" | "mythic" (places
-- MYTHIC_ID at MYTHIC_CELL through placeAt: ghost, confirm, stand-in, request) | "hatch" (cradle 1 via the hook).
local ACTION, SECONDS, MYTHIC_ID, MYTHIC_CELL = "idle", 5, "sb_lantern_estate", { 6, 5 } -- MYTHIC_ID must be in storage (grant)
local MESH_CAP = 12
local dts, peak = {}, { emitters = 0, particles = 0, lights = 0, mesh = 0 }
local meshKey = nil
local conn = RunService.RenderStepped:Connect(function(dt) table.insert(dts, dt) end)
if ACTION == "hatch" then task.spawn(call, "hatch", 1) end
if ACTION == "mythic" then call("aim", "top", true); task.spawn(call, "placeAt", MYTHIC_ID, MYTHIC_CELL[1], MYTHIC_CELL[2], 0) end -- M15 (W8, RV5 F8): Top view first (placeAt is refused away from home)
local t0 = os.clock()
while os.clock() - t0 < SECONDS do
	local s = call("fxStats")
	local fx = type(s) == "table" and s.fx
	if type(fx) == "table" then
		peak.emitters = math.max(peak.emitters, fx.emitters or 0)
		peak.particles = math.max(peak.particles, fx.particles or 0)
		peak.lights = math.max(peak.lights, fx.lights or 0)
		-- worker 10's Fx._stats: meshes = mesh VFX parts alive now, meshPeak, meshPool; caps.meshes = MAX_MESH
		if type(fx.meshes) == "number" then meshKey = "meshes"; peak.mesh = math.max(peak.mesh, fx.meshes) end
		if type(fx.meshPeak) == "number" then peak.meshPeak = math.max(peak.meshPeak or 0, fx.meshPeak) end
		if type(fx.caps) == "table" and type(fx.caps.meshes) == "number" then MESH_CAP = fx.caps.meshes end
	end
	task.wait(0.05)
end
conn:Disconnect()
table.sort(dts)
local n = #dts
local med, p95, worst = n > 0 and dts[math.ceil(n / 2)] * 1000 or 0, n > 0 and dts[math.ceil(n * 0.95)] * 1000 or 0, n > 0 and dts[n] * 1000 or 0
add(string.format("%s %d s: frames %d median %.2f p95 %.2f worst %.2f ms", ACTION, SECONDS, n, med, p95, worst))
add("Fx peak: " .. enc(peak) .. " mesh key " .. tostring(meshKey) .. " cap " .. MESH_CAP)
check("Fx emitters <= 6, particles <= 250, lights <= 2", peak.emitters <= 6 and peak.particles <= 250 and peak.lights <= 2)
if meshKey then check("VFX mesh parts alive <= " .. MESH_CAP, peak.mesh <= MESH_CAP and MESH_CAP <= 12, peak.mesh) else add("no mesh count in Fx._stats yet (worker 10)") end
check(string.format("median frame <= 20 ms on this PC (%.2f)", med), med <= 20)
local p = own()
local c, parts = 0, 0
for _, d in (p and p:GetDescendants()) or {} do c += 1; if d:IsA("BasePart") then parts += 1 end end
local Stats = game:GetService("Stats")
add(string.format("own plot descendants %d BaseParts %d; client InstanceCount %s", c, parts, tostring(select(2, pcall(function() return Stats.InstanceCount end)))))
return string.format("CLIENT_FRAMES passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_EFFECTS = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_EFFECTS: watch Fx / Signature plays for SECONDS while the server does EXPECT_PLAYS-worth of
-- placements. Use: start this, then on the server a reconnect / assignPlot / Move (EXPECT_PLAYS = 0: no replay on rejoin,
-- move or re-render) or one real placement (EXPECT_PLAYS = 1: one place_settle). Also reports how long the reward
-- (the item in the pushed state) took versus the effect: effects never delay the reward.
local SECONDS, EXPECT_PLAYS = 6, 0
local s0 = call("fxStats")
local played0 = s0 and type(s0.fx) == "table" and s0.fx.played or 0
local sig0 = nil
local sh = me:FindFirstChild("HAC_SignatureDebug")
if sh then local ok, r = pcall(function() return sh:Invoke("info") end); sig0 = ok and r or nil end
local st0 = call("state")
local n0 = st0 and #st0.items or 0
local t0, rewardAt = os.clock(), nil
while os.clock() - t0 < SECONDS do
	local st = call("state")
	if not rewardAt and st and #st.items ~= n0 then rewardAt = os.clock() - t0 end
	task.wait(0.05)
end
local s1 = call("fxStats")
local played1 = s1 and type(s1.fx) == "table" and s1.fx.played or 0
local plays = played1 - played0
add("Fx plays in the window: " .. plays .. "; signature info before " .. enc(sig0))
if sh then local ok, r = pcall(function() return sh:Invoke("info") end); add("signature info after " .. enc(ok and r or nil)) end
check(string.format("Fx plays = %d (expected %d)", plays, EXPECT_PLAYS), plays == EXPECT_PLAYS)
if rewardAt then add(string.format("item count changed in the pushed state after %.2f s (reward; the effect runs beside it)", rewardAt)) end
local reduced = false
pcall(function() reduced = require(RS.HAC.Client.UI).Motion.reduced end)
add("reduced motion (separate require cache, may read the default): " .. tostring(reduced) .. "; with reduced motion on, place_settle = none")
return string.format("CLIENT_EFFECTS passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_INTERRUPT = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_INTERRUPT: after QA.interrupts({client = "slow" | "refuse"}) on the server (it grants ID). Places
-- through placeAt (worker 9: ghost, confirm, stand-in, request = the Place button's path) and samples every 0.05 s:
-- the stand-in (HAC_StandIn, the optimistic local place) at the cell within 0.1 s; never more than one building at the
-- cell (server model + stand-in, the ghost not counted); "slow": the server model replaces the stand-in (~2 s) with
-- no gap; "refuse": stand-in gone, nothing at the cell, the ghost back on the cell, storage unchanged, a toast.
-- DOUBLE: two placeAt in one frame (double tap): one placement only.
local CASE, ID, CELL, DOUBLE = "slow", "cozy_cottage", { 6, 6 }, false
local p = own()
local want = cellCF(p, CELL[1], CELL[2], 0)
local st0 = call("state")
local function atCell()
	local n, opt, gh = 0, 0, 0
	for _, m in (p.Items:GetChildren()) do if m:GetAttribute("CellX") == CELL[1] and m:GetAttribute("CellZ") == CELL[2] then n += 1 end end
	for _, m in workspace:GetDescendants() do
		if m:IsA("Model") and (m.Name == "HAC_StandIn" or m.Name == "HAC_Ghost") then
			local d = m:GetPivot().Position - want.Position
			if Vector2.new(d.X, d.Z).Magnitude < 0.5 then if m.Name == "HAC_StandIn" then opt += 1 else gh += 1 end end
		end
	end
	return n, opt, gh
end
local t0 = os.clock()
call("aim", "top", true) -- M15 (W8, RV5 F8): placeAt is refused away from home; the Top view lifts that
task.spawn(call, "placeAt", ID, CELL[1], CELL[2], 0)
if DOUBLE then task.spawn(call, "placeAt", ID, CELL[1], CELL[2], 0) end
local firstSeen, maxTotal, gapAfter, timeline = nil, 0, 0, {}
while os.clock() - t0 < 3.5 do
	local n, opt = atCell()
	if (n + opt) > 0 and not firstSeen then firstSeen = os.clock() - t0 end
	if firstSeen and CASE == "slow" and n + opt == 0 then gapAfter += 1 end
	maxTotal = math.max(maxTotal, n + opt)
	table.insert(timeline, string.format("%.2f:%d+%d", os.clock() - t0, n, opt))
	task.wait(0.05)
end
add("timeline (s: server models + stand-ins): " .. table.concat(timeline, " "))
local i = info()
local jobs = i.jobs or {}
add("last job: " .. enc(jobs[#jobs]) .. "; jobs " .. #jobs)
check(string.format("stand-in at the cell within 0.1 s (optimistic confirm) [first %.2f s]", firstSeen or -1), firstSeen ~= nil and firstSeen <= 0.1 + 1 / 30)
check("never two buildings at the cell", maxTotal <= 1, maxTotal)
local n, opt, gh = atCell()
local st1 = call("state")
if CASE == "slow" then
	check("server model there at the end, stand-in gone, no empty frame in between", n == 1 and opt == 0 and gapAfter == 0, n .. "+" .. opt .. " gaps " .. gapAfter)
	if DOUBLE then check("double tap: one job only", #jobs <= 1 or (jobs[#jobs - 1] and jobs[#jobs - 1].x ~= CELL[1]), #jobs) end
else
	check("refused: nothing left at the cell (ghost back: " .. gh .. ")", n == 0 and opt == 0, n .. "+" .. opt)
	check("storage unchanged after the refusal", st0 and st1 and enc(st0.storage) == enc(st1.storage))
	local toast
	for _, d in me.PlayerGui:GetDescendants() do if d:IsA("TextLabel") and d.Visible and string.find(string.lower(d.Name), "toast") then toast = d.Text end end
	add("toast: " .. tostring(toast))
end
return string.format("CLIENT_INTERRUPT %s passed=%d failed=%d\n", CASE, pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_EXPANDED = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_EXPANDED: after QA.expanded() left the city on a slot. Own plot: every item model has its parts
-- (not culled / streamed out), star-stage nodes shown exactly up to its Stars, LandLevel strips unlocked up to the level.
local p = own()
local bad, n = {}, 0
for _, m in p.Items:GetChildren() do
	n += 1
	local stars = m:GetAttribute("Stars") or 0
	if not m:FindFirstChildWhichIsA("BasePart", true) then table.insert(bad, m.Name .. " no parts") end
	for s, node in { "stage1_lights", "stage2_flowers", "stage3_resident" } do
		local nd = m:FindFirstChild(node, true)
		if nd then
			local shown = false
			for _, d in (if nd:IsA("BasePart") then { nd } else nd:GetDescendants()) do if d:IsA("BasePart") and d.Transparency < 1 and d.LocalTransparencyModifier < 1 then shown = true end end
			if shown ~= (stars >= s) then table.insert(bad, string.format("%s@%s,%s stage %d shown %s stars %d", m.Name, tostring(m:GetAttribute("CellX")), tostring(m:GetAttribute("CellZ")), s, tostring(shown), stars)) end
		end
	end
end
check(string.format("%d models with parts and star stages = Stars", n), #bad == 0, table.concat(bad, "; "))
local lv = p:GetAttribute("LandLevel") or 1
local wrong = {}
for _, f in ((p:FindFirstChild("Land") and p.Land:GetChildren()) or {}) do
	local l = f:GetAttribute("Level")
	if type(l) == "number" and f:GetAttribute("Unlocked") ~= (l <= lv) then table.insert(wrong, f.Name) end
end
check("land strips unlocked exactly up to LandLevel " .. lv, #wrong == 0, table.concat(wrong, ","))
return string.format("CLIENT_EXPANDED %s passed=%d failed=%d\n", p.Name, pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_SEE_OTHER = CLIENT_HEAD .. [==[
-- QA_Placement CLIENT_SEE_OTHER (Player1's client, two real clients): Player2's placement replicated and drawn where
-- the server put it. Paste OWNER / CELL / WANT from QA.twoClient({step = "setup"}).
local OWNER, CELL, WANT = -2, { 6, 6 }, nil
local plot
for _, q in workspace.HAC_World.Plots:GetChildren() do if q:GetAttribute("OwnerUserId") == OWNER then plot = q end end
check("Player2's plot found", plot ~= nil)
local m
for _, x in ((plot and plot.Items:GetChildren()) or {}) do if x:GetAttribute("CellX") == CELL[1] and x:GetAttribute("CellZ") == CELL[2] then m = x end end
check("the placed building is on this client", m ~= nil)
if m and WANT then check(string.format("same position as on the server (%.3f studs)", (m:GetPivot().Position - WANT.Position).Magnitude), (m:GetPivot().Position - WANT.Position).Magnitude < 0.01) end
if m then
	local vis = false
	for _, d in m:GetDescendants() do if d:IsA("BasePart") and d.Transparency < 1 and d.LocalTransparencyModifier < 1 then vis = true end end
	check("drawn (a visible part)", vis)
end
add("Visit: call(\"visit\", OWNER) or a REAL click on Visit -> Player2; the observer path is QA_Themes.twoClient.")
return string.format("CLIENT_SEE_OTHER passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

return QA
