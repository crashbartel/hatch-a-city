--!strict
-- Thin service wrapper around Rules: remotes, validation of the envelope, rate limits, saving, plots, income tick,
-- nonce replay protection (spend / grant actions: Rules.NONCE_ACTIONS), the current-server leaderboard feed, public
-- places (shop / plaza).
-- Economy pass (E5, docs/WORLD_SOCIAL.md): no Mayor plot, no VisitWave; Visit targets are "home", "shop", "plaza" or
-- another player in this server.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")

local Rules = require(script.Parent.Rules) :: any
local Clock = require(script.Parent.Clock) :: any
local Store = require(script.Parent.Store) :: any
local Profiles = require(script.Parent.Profiles) :: any
local PlotService = require(script.Parent.PlotService) :: any
local Fixtures = require(script.Parent.Fixtures) :: any
local Leaderboard = require(script.Parent.Leaderboard) :: any

local Game = {}

-- shared modules this file reads directly (guarded: a missing one never stops the server)
local function sharedModule(name: string): any
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local shared = hac and hac:FindFirstChild("Shared")
	local m = shared and shared:FindFirstChild(name)
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, mod = pcall(require, m)
	return if ok then mod else nil
end
local Tuning = sharedModule("Tuning") or {}
local Events = sharedModule("Events") -- M10 (A25, R-X2): timed events (nil = none: the server runs without them)

local MIN_INTERVAL = 0.08 -- Config.ACTION_MIN_INTERVAL: at most one action per 0.08 s per player
-- Egg pass (W5): a request inside the interval WAITS for the next free slot (at most this far ahead) instead of
-- being refused, so a legitimate triple tap (three cradles at once: slots +0, +0.08, +0.16 s) all succeed.
-- A 4th request in that window, or spam, still gets "too_fast". Throughput per player is unchanged.
local MAX_QUEUE_WAIT = 0.2
-- If a previous request still holds this player's lock across a yield (only a DataStore save does that), wait up
-- to this long for it instead of answering "busy".
local LOCK_WAIT = 2
local REACT_INTERVAL = 3
-- online income + wish refills: one catch-up per player every Tuning.INCOME_TICK_SECONDS (contract: 5)
local INCOME_TICK = if type(Tuning.INCOME_TICK_SECONDS) == "number" and Tuning.INCOME_TICK_SECONDS > 0 then Tuning.INCOME_TICK_SECONDS else 5
-- Nonce replay (comfort M1): the last NONCE_KEEP nonce replies per player (Rules.NONCE_ACTIONS: BuyEgg, BuyLand,
-- BlueprintPick, ClaimWish, LoadCradle, Hatch), in memory only, forgotten on leave. A client retries the same nonce
-- within about 3 s of the tap (State.request); the gate admits at most one request per MIN_INTERVAL, so at most ~40
-- newer entries can arrive inside that window and 64 always covers it. Bound: 64 small replies per player.
local NONCE_KEEP = 64

local allowed: { [string]: boolean } = {}
for _, a in Rules.ACTIONS do
	allowed[a] = true
end
allowed.VisitWave = nil -- removed in the economy pass (closed here even if an older Rules still lists it)

-- Fixed public places a Visit may name (Rules.PLACES when Rules has it; Game moves the character, never Rules)
local PLACE_TARGETS: { [string]: boolean } = { shop = true, plaza = true, santa = true } -- santa: M11 B11 (Rules refuses it without snow)

local rng = Random.new()
local gate = Rules.newRateGate(MIN_INTERVAL, MAX_QUEUE_WAIT)
local lastReact: { [Player]: number } = {}
-- Studio-only rarity preview: buildingId the player's NEXT matching random-egg hatch returns. Written ONLY by
-- Game.debug.forceNextRoll (which exists only in Studio); cleared after one use and on leave.
local forcedRoll: { [Player]: string } = {}
-- Studio-only SIMULATED network trouble for the interruption tests (Game.debug.netSim): {delay, failNext, action, err}.
-- Written ONLY by Game.debug.netSim; cleared on leave.
local netSim: { [Player]: any } = {}
-- Studio-only per-action request counters for QA (Game.debug.netCounters): [player][action] = {received, applied,
-- replayed, refused, dropped}. Not kept outside Studio; cleared on leave.
local COUNT_REQUESTS = RunService:IsStudio()
local netCounts: { [Player]: { [string]: { [string]: number } } } = {}
local function bump(player: Player, action: any, field: string)
	if not COUNT_REQUESTS or type(action) ~= "string" then
		return
	end
	local per = netCounts[player]
	if not per then
		per = {}
		netCounts[player] = per
	end
	local c = per[action]
	if not c then
		c = { received = 0, applied = 0, replayed = 0, refused = 0, dropped = 0 }
		per[action] = c
	end
	c[field] = (c[field] or 0) + 1
end
-- Studio-only playtest session log (A19, docs/m10/A19_economy_playtest_plan.md section 3). Memory only: never written
-- to a profile or a store, never sent to a client, gone when Play stops; read with Game.debug.sessionLog. nil outside
-- Studio, so every logging line below is skipped in a live server. Times per row: t = real seconds since the log
-- started (os.clock), wall = workspace:GetServerTimeNow() (real), clock = Clock.now() (game clock, holds any debug
-- offset), offset = Clock.getOffset() at that moment.
local playLog: any = if RunService:IsStudio()
	then { t0 = os.clock(), rows = {}, debug = {}, hookRequests = 0, offsetSeen = false, per = {} }
	else nil
local PLAY_LOG_MAX = 20000
local PLAY_LOG_COLUMNS = {
	"t", "wall", "clock", "offset", "user", "kind", "action", "source", "ok", "err", "repeat", "what", "price",
	"walletBefore", "walletAfter", "cradle", "egg", "building", "rarity", "fixture", "target", "coinsAdded", "cmd", "arg",
	"coins", "lifetime", "rate", "placed", "shelf", "unlocked", "busy", "ready", "level", "land", "afford", "busyAll",
	"cradleIdle", "readyWait", "noAfford", "dead", "online", "santa", "rebirths",
	"currency", "gemsAdded", -- M14 P3 S2 (F2 review F2)
}
-- debug commands that only read; everything else HAC_Debug runs tags the session as debug-assisted
local PLAY_LOG_READS = { request = true, sessionLog = true, getProfile = true, netCounters = true, leaderboard = true }
local function logRow(player: Player?, kind: string, fields: { [string]: any }?)
	if playLog == nil or #playLog.rows >= PLAY_LOG_MAX then
		return
	end
	local offset = Clock.getOffset()
	playLog.offsetSeen = playLog.offsetSeen or offset ~= 0
	local row: { [string]: any } = {
		t = math.floor((os.clock() - playLog.t0) * 100 + 0.5) / 100,
		wall = workspace:GetServerTimeNow(),
		clock = Clock.now(),
		offset = offset,
		user = if player then player.UserId else 0,
		kind = kind,
	}
	for k, v in fields or {} do
		row[k] = v
	end
	table.insert(playLog.rows, row)
end
-- Pure parts of the log (checked by the asserts just below, every time a Studio server starts).
-- addTickSeconds: one tick of `dt` real seconds into the per-player totals. busy = cradles still warming, ready = eggs
-- ready but not hatched, afford = some Egg Shop row (Shop.atEggShop: not Santa's) or the next land can be bought now.
local function addTickSeconds(per: any, dt: number, unlocked: number, busy: number, ready: number, afford: boolean)
	per.online += dt
	per.busyAll += if busy >= unlocked then dt else 0
	per.cradleIdle += if busy + ready < unlocked then dt else 0
	per.readyWait += if ready > 0 then dt else 0
	per.noAfford += if afford then 0 else dt
	per.dead += if busy >= unlocked and not afford then dt else 0
end
-- M13 B40: stall = a run of real seconds in which no unlocked nest holds a ready egg AND nothing is affordable (`afford`
-- above). One tick of `dt` ending at log time `t`: extends the current run (it began at t - dt when it is new) or ends it;
-- per.stallMax = the longest run so far, per.stallAt = the log time that run began.
local function addStall(per: any, dt: number, t: number, ready: number, afford: boolean)
	if ready > 0 or afford then
		per.stallRun = 0
		return
	end
	if per.stallRun == 0 then
		per.stallStart = t - dt
	end
	per.stallRun += dt
	if per.stallRun > per.stallMax then
		per.stallMax, per.stallAt = per.stallRun, per.stallStart
	end
end
-- A run counts as real input and real time only with no state-changing debug command, no hook request, no clock offset.
local function realTimeOnly(debugUsed: { [string]: number }, hookRequests: number, offsetSeen: boolean): boolean
	return next(debugUsed) == nil and hookRequests == 0 and not offsetSeen
end
if playLog then
	local p = { online = 0, busyAll = 0, cradleIdle = 0, readyWait = 0, noAfford = 0, dead = 0 }
	addTickSeconds(p, 5, 2, 2, 0, false) -- both warming, nothing affordable: busy + dead
	addTickSeconds(p, 5, 3, 1, 1, true) -- one warming, one ready, one empty, can buy
	addTickSeconds(p, 5, 2, 0, 0, false) -- both empty, short of coins: idle, not dead
	assert(p.online == 15 and p.busyAll == 5 and p.dead == 5 and p.cradleIdle == 10, "A19 log: busy / idle seconds")
	assert(p.readyWait == 5 and p.noAfford == 10, "A19 log: ready / nothing-affordable seconds")
	assert(realTimeOnly({}, 0, false) and not realTimeOnly({ setCoins = 1 }, 0, false), "A19 log: debug flag")
	assert(not realTimeOnly({}, 1, false) and not realTimeOnly({}, 0, true), "A19 log: hook / clock flag")
	local q = { stallRun = 0, stallMax = 0 }
	addStall(q, 5, 5, 0, false); addStall(q, 5, 10, 0, false); addStall(q, 5, 15, 1, false); addStall(q, 5, 20, 0, false)
	assert(q.stallMax == 10 and q.stallAt == 0 and q.stallRun == 5, "M13 log: stall run maths")
end
local stateChanged: RemoteEvent
local store: any = nil

-- BuyEgg replay memory: Rules.newNonceMemory (E3) when present, else the same behaviour here.
local nonces: any = nil
if type(Rules.newNonceMemory) == "function" then
	nonces = Rules.newNonceMemory(NONCE_KEEP)
else
	local byKey: { [any]: { any } } = {}
	local function valid(n: any): boolean
		return type(n) == "string" and #n > 0 and #n <= 64
	end
	nonces = {
		get = function(key: any, n: any): any?
			if not valid(n) then
				return nil
			end
			for _, e in byKey[key] or {} do
				if e.nonce == n then
					return e.reply
				end
			end
			return nil
		end,
		put = function(key: any, n: any, reply: any)
			if not valid(n) then
				return
			end
			local list = byKey[key] or {}
			byKey[key] = list
			table.insert(list, { nonce = n, reply = reply })
			while #list > NONCE_KEEP do
				table.remove(list, 1)
			end
		end,
		forget = function(key: any)
			byKey[key] = nil
		end,
	}
end

local function remotesFolder(): Instance
	local hac = ReplicatedStorage:WaitForChild("HAC")
	local remotes = hac:FindFirstChild("Remotes")
	if not remotes then
		remotes = Instance.new("Folder")
		remotes.Name = "Remotes"
		remotes.Parent = hac
	end
	return remotes :: Instance
end

local function ensure(parent: Instance, className: string, name: string): Instance
	local r = parent:FindFirstChild(name)
	if r and r.ClassName ~= className then
		r:Destroy()
		r = nil
	end
	if not r then
		r = Instance.new(className)
		r.Name = name
		r.Parent = parent
	end
	return r :: Instance
end

-- other players in this server whose profile is loaded (valid Visit / React targets)
local function visitTargets(except: Player): { [number]: boolean }
	local t = {}
	for _, p in Players:GetPlayers() do
		if p ~= except and Profiles.get(p) then
			t[p.UserId] = true
		end
	end
	return t
end

-- online = true (default) for live requests and the income tick. The load path (Profiles -> Rules.onLoad) forces
-- offline semantics itself (ctx.online = false), so the same makeCtx is handed to Profiles.
local function makeCtx(player: Player, online: boolean?): any
	local on = online ~= false
	return {
		now = Clock.now(),
		rand = function(): number
			return rng:NextNumber()
		end,
		newUid = function(): string
			return HttpService:GenerateGUID(false)
		end,
		online = on,
		extra = { visitTargets = visitTargets(player), selfUserId = player.UserId, online = on },
	}
end

-- Studio-only fixture (forceNextRoll): a copy of ctx whose FIRST rand() returns a value that makes the egg in the
-- named cradle roll `buildingId` (Rules.forcedRand). Rules is unchanged and never sees anything but a number from
-- ctx.rand; the payload cannot reach this. In handlers.Hatch the roll is the first ctx.rand() call (RulesSpec 16).
-- nil when the cradle holds no random egg that can roll that building (the override then waits for a later hatch).
local function forcedCtx(profile: any, payload: any, ctx: any, buildingId: string): any?
	if type(payload.cradle) ~= "number" then
		return nil
	end
	local slot = profile.cradles.slots[payload.cradle]
	if type(slot) ~= "table" then
		return nil
	end
	local r = Rules.forcedRand(slot.eggType, buildingId)
	if r == nil then
		return nil
	end
	local used = false
	local c = table.clone(ctx)
	c.rand = function(): number
		if not used then
			used = true
			return r :: number
		end
		return ctx.rand()
	end
	return c
end

local reacted: RemoteEvent
local push: (Player) -> ()

-- One reaction delivered: the target's guestbook count goes up (saved with their profile), the target gets a fresh
-- state, and every client gets {from, fromName, target, kind} for the emote pop over the sender's head (nearby
-- clients) and the owner's toast. Real reactions and the Studio-only fakeReact both run exactly this.
local function deliverReaction(fromUserId: number, fromName: string, target: Player?, kind: string)
	if target then
		local targetProfile = Profiles.get(target)
		if targetProfile and Rules.addReaction(targetProfile, kind) then
			task.defer(push, target)
		end
	end
	if reacted then
		-- target 0 = nobody (never a UserId); only happens if the target left between validation and delivery
		reacted:FireAllClients({ from = fromUserId, fromName = fromName, target = if target then target.UserId else 0, kind = kind })
	end
end

-- M13P3 B70: the plot attribute WallTier (WallView draws it). setWallTier is B60's debug pattern: when the plot changes
-- owner (leave, assignPlot) the attribute is cleared, so the next owner never inherits it. syncWall sets
-- WallTier = Rules.wallTier(profile) (min(rebirths, 3), nil at 0) whenever the profile, the plot or the tier differs from
-- what this player's plot was last given (plot claim, every profile load, after a Charter); a debug `wall` override
-- stays until one of those changes.
-- lead (Q30 F7): WallBuild = the tier whose build sequence WallView may play, set BEFORE WallTier (clients listen to
-- WallTier); only a tier earned live (a Charter, the debug command) has it, so a claim, load or reconnect draws the
-- finished wall at once.
local function setWallTier(plot: Instance, t: number?, build: boolean?)
	plot:SetAttribute("WallBuild", if build then t else nil)
	plot:SetAttribute("WallTier", t)
	if t and not plot:GetAttribute("HAC_WallWatch") then
		plot:SetAttribute("HAC_WallWatch", true)
		local owner = plot:GetAttribute("OwnerUserId")
		local conn
		conn = plot:GetAttributeChangedSignal("OwnerUserId"):Connect(function()
			if plot:GetAttribute("OwnerUserId") ~= owner then
				conn:Disconnect()
				plot:SetAttribute("WallBuild", nil)
				plot:SetAttribute("WallTier", nil)
				plot:SetAttribute("HAC_WallWatch", nil)
			end
		end)
	end
end
local wallSeen: { [Player]: { profile: any, plot: Instance, tier: number } } = {}
local function syncWall(player: Player)
	local profile, plot = Profiles.get(player), PlotService.getPlot(player)
	if not (profile and plot) then
		return
	end
	local t = Rules.wallTier(profile)
	local seen = wallSeen[player]
	if seen and seen.profile == profile and seen.plot == plot and seen.tier == (t or 0) then
		return
	end
	local live = seen ~= nil and seen.profile == profile and seen.plot == plot and (t or 0) > seen.tier -- same city, tier grew
	wallSeen[player] = { profile = profile, plot = plot, tier = t or 0 }
	setWallTier(plot, t, live)
end

local function stateFor(player: Player): any?
	local profile = Profiles.get(player)
	if not profile then
		return nil
	end
	return Rules.publicState(profile, Clock.now(), { visitTargets = visitTargets(player), away = Profiles.away(player) })
end

function push(player: Player)
	local state = stateFor(player)
	if state then
		PlotService.render(player, state)
		syncWall(player) -- M13P3 B70
		stateChanged:FireClient(player, state)
	end
end

local function handle(player: Player, action: any, payload: any): any
	if type(action) ~= "string" or not allowed[action] then
		return { ok = false, err = "bad_action" }
	end
	if type(payload) ~= "table" then
		return { ok = false, err = "bad_payload" }
	end
	bump(player, action, "received")
	local admitted, waitFor = gate.admit(player, os.clock())
	if not admitted then
		bump(player, action, "refused")
		return { ok = false, err = "too_fast" }
	end
	if waitFor > 0 then
		task.wait(waitFor) -- queued behind this player's previous request (bounded by MAX_QUEUE_WAIT)
	end
	local sim = netSim[player]
	local simHit = sim ~= nil and (sim.action == nil or sim.action == action)
	if simHit and sim.delay > 0 then
		task.wait(sim.delay) -- SIMULATED slow server reply (Studio only)
	end
	if simHit and sim.failNext == "before" then
		sim.times -= 1 -- netSim `times`: this many matching requests in a row (default 1)
		if sim.times <= 0 then
			sim.failNext = nil
		end
		bump(player, action, "dropped")
		return { ok = false, err = sim.err } -- SIMULATED failure before anything is applied
	end
	local waited = 0
	while Profiles.isBusy(player) and waited < LOCK_WAIT do
		waited += task.wait()
	end
	local t = os.clock()
	local profile = Profiles.get(player)
	if not profile or not player.Parent then
		return { ok = false, err = "not_loaded" }
	end

	local lockOk, reply = Profiles.withLock(player, function()
		local ctx = makeCtx(player, true)
		Rules.catchUp(profile, ctx.now, ctx)

		if action == "React" and lastReact[player] and t - lastReact[player] < REACT_INTERVAL then
			return { ok = false, err = "react_wait" } -- 1 reaction per 3 s per sender
		end

		-- Nonce replay (M1: every Rules.NONCE_ACTIONS action): a nonce seen in the last NONCE_KEEP replies answers with
		-- the FIRST reply (repeat = true); nothing is applied, granted or charged again
		local nonce = Rules.nonceFor(action, payload)
		if nonce ~= nil then
			local r = Rules.nonceReplay(nonces, player, action, payload)
			if r == nil and type(Rules.nonceStale) == "function" then
				r = Rules.nonceStale(nonces, player, action, payload) -- fix pass B: an evicted old nonce never applies again
			end
			if r ~= nil then
				bump(player, action, if r.nonceRefused then "refused" else "replayed")
				r.nonceRefused = nil
				r.state = stateFor(player)
				return r
			end
		end

		-- Rules validates React / Visit targets against ctx.extra.visitTargets (players in THIS server with a loaded
		-- profile; any id sign) and the fixed places (Rules.PLACES: "shop", "plaza")
		local res: any
		local forced = forcedRoll[player]
		local fctx = if forced and action == "Hatch" then forcedCtx(profile, payload, ctx, forced) else nil
		if fctx then
			res = Rules.apply(profile, action, payload, fctx)
			if res.ok and res.result and res.result["repeat"] == false and res.result.buildingId == forced then
				forcedRoll[player] = nil -- one use only
				res.result.studioFixture = "forceNextRoll"
				print(`[HAC] Studio-only fixture: forced roll {forced} for {player.UserId} (cleared)`)
			end
		elseif action == "Visit" and type(Rules.PLACES) ~= "table" and type(payload.target) == "string" and PLACE_TARGETS[payload.target] then
			res = { ok = true, result = { target = payload.target } } -- an older Rules without PLACES: same validation here
		else
			res = Rules.apply(profile, action, payload, ctx)
		end
		if not res.ok then
			local out = { ok = false, err = res.err, result = res.result, state = stateFor(player) }
			if nonce ~= nil then
				Rules.nonceRemember(nonces, player, action, payload, res)
			end
			bump(player, action, "refused")
			return out
		end
		-- remembered at once (before the save below can yield), so a retry of this nonce can only ever replay it
		if nonce ~= nil then
			Rules.nonceRemember(nonces, player, action, payload, res)
		end
		bump(player, action, "applied")
		if action == "React" then
			lastReact[player] = t
			local target = if type(payload.targetUserId) == "number" then Players:GetPlayerByUserId(payload.targetUserId) else nil
			deliverReaction(player.UserId, player.DisplayName, target, payload.kind)
		elseif action == "Visit" then
			local target = res.result.target
			local moved: boolean = false
			if target == "home" then
				moved = PlotService.moveToPlot(player, PlotService.getPlot(player))
			elseif type(target) == "string" and PLACE_TARGETS[target] then
				moved = PlotService.moveToPlace(player, target)
			else
				local other = if type(target) == "number" then Players:GetPlayerByUserId(target) else nil
				moved = other ~= nil and PlotService.moveToPlot(player, PlotService.getPlot(other))
			end
			if not moved then
				return { ok = false, err = "no_plot", state = stateFor(player) }
			end
		end
		if res.grant or action == "BuyEgg" or action == "BuyLand" or action == "Charter" then
			Profiles.save(player) -- every purchase is saved at once
		end
		local state = stateFor(player)
		PlotService.render(player, state)
		syncWall(player) -- M13P3 B70: a Charter raises WallTier
		if action == "Place" and type(res.result) == "table" and type(res.result.events) == "table" then
			for _, ev in res.result.events do
				if type(ev) == "table" and ev.kind == "signature" then
					pcall(PlotService.markSignature, player, ev.id, ev.x, ev.z, ev.cx, ev.cz)
				end
			end
		end
		stateChanged:FireClient(player, state)
		return { ok = true, state = state, result = res.result }
	end)
	if not lockOk then
		bump(player, action, "refused") -- "busy" (lock held) or "error" (the handler threw)
		return { ok = false, err = reply }
	end
	if simHit and sim.failNext == "after" then
		sim.times -= 1
		if sim.times <= 0 then
			sim.failNext = nil
		end
		bump(player, action, "dropped")
		return { ok = false, err = sim.err } -- SIMULATED lost reply: the action WAS applied (or replayed) and saved
	end
	return reply
end

-- A19 session log: one row per request at the single choke point (handle). source = "remote" (a client: real input
-- and bridge-injected mouse / keys alike, the server cannot tell them apart) or "hook" (HAC_Debug "request").
-- Reads only the reply and, for Hatch, the cradle's egg type before the call. Without playLog it is just handle.
local function handleLogged(player: Player, action: any, payload: any, source: string): any
	if playLog == nil then
		return handle(player, action, payload)
	end
	local p = if type(payload) == "table" then payload else {}
	local profile = Profiles.get(player)
	local slot = if profile and action == "Hatch" and type(p.cradle) == "number" then profile.cradles.slots[p.cradle] else nil
	local reply = handle(player, action, payload)
	local r = if type(reply) == "table" then reply else {}
	local res = if type(r.result) == "table" then r.result else {}
	if source == "hook" then
		playLog.hookRequests += 1
	end
	local f: { [string]: any } = { action = tostring(action), source = source, ok = r.ok == true, err = r.err, ["repeat"] = r["repeat"] == true }
	if action == "BuyEgg" or action == "BuyLand" then
		f.what = if action == "BuyEgg" then tostring(res.key or p.key) else "land" .. tostring(res.level or p.level)
		f.price = res.price
		f.egg = if action == "BuyEgg" then res.eggType else nil -- M13 B40: the egg type bought
		f.currency = res.currency -- M14 P3 S2 (F2 review F2): "coins" / "gems" (nil for land)
		if f.ok and res.currency ~= "gems" and type(res.coins) == "number" and type(res.price) == "number" then -- a gem price never enters the coin wallet line
			f.walletAfter, f.walletBefore = res.coins, res.coins + res.price
		end
	elseif action == "Charter" then -- M13P3 B70
		f.what, f.price = "charter" .. tostring(res.charter or p.charter), res.fee
		f.gemsAdded = res.gemsAdded -- M14 P3 S2: the Rebirth's gems
		if f.ok and type(res.coins) == "number" and type(res.fee) == "number" then
			f.walletAfter, f.walletBefore = res.coins, res.coins + res.fee
		end
	elseif action == "Hatch" or action == "LoadCradle" then
		f.cradle = if action == "LoadCradle" and res.cradle ~= nil then res.cradle else p.cradle -- M12 B36: the nest the server picked
		f.egg = if type(slot) == "table" then slot.eggType else nil
		f.building = res.buildingId
		local Buildings = sharedModule("Buildings")
		local b = if Buildings and res.buildingId then Buildings.byId[res.buildingId] else nil
		f.rarity = if b then b.rarity else nil
		f.fixture = res.studioFixture
	elseif action == "Place" or action == "Move" or action == "Store" then
		f.building = p.id
	elseif action == "Visit" or action == "React" then
		f.target = tostring(p.target or p.targetUserId)
	elseif action == "ClaimWish" then
		f.coinsAdded = res.coinsAdded
		f.gemsAdded = res.gemsAdded -- M14 P3 S2: the goal's gems
	end
	logRow(player, "action", f)
	return reply
end

-- Same path as the remote, for server-side integration tests.
function Game.request(player: Player, action: string, payload: any): any
	return handleLogged(player, action, payload, "hook")
end

-- One online catch-up for every loaded player: income (online rate) + wish refills. Pushes a state only when coins
-- changed or something arrived. A player whose request holds the lock is skipped this tick (the request itself
-- caught up). Returns how many players were pushed.
-- Shop window last pushed per player: a player whose wallet does not move (nothing placed yet) got no push at a stock
-- rollover, so the shop panel kept the old allowance and "New stock soon" (seen with two real clients). Integration fix:
-- the tick also pushes once when the 5-minute window index changed since that player's last tick push.
local SHOP_W = if type(Tuning.SHOP_WINDOW_SECONDS) == "number" and Tuning.SHOP_WINDOW_SECONDS > 0 then Tuning.SHOP_WINDOW_SECONDS else 300
local tickWindow: { [Player]: number } = {}

-- A19 session log, on every income tick (5 s): seconds per player (real, os.clock) with busyAll = every unlocked cradle
-- warming, cradleIdle = some unlocked cradle empty, readyWait = an egg ready but not hatched, noAfford = no Egg Shop row can
-- be bought now (coins, stock, allowance or shelf) and the next land is not affordable, dead = busyAll and noAfford;
-- a "first_coin" row once, and a "sample" row a minute. Only called while playLog exists (Studio).
local function logTick(player: Player, profile: any)
	local Shop, Land, Economy = sharedModule("Shop"), sharedModule("Land"), sharedModule("Economy")
	local Config, Buildings, Joy = sharedModule("Config"), sharedModule("Buildings"), sharedModule("Joy")
	if not (Shop and Land and Economy and Config and Buildings and Joy) then
		return
	end
	local real = os.clock()
	local per = playLog.per[player.UserId]
	if per == nil then
		per = { last = real, nextSample = real, busyAll = 0, cradleIdle = 0, readyWait = 0, noAfford = 0, dead = 0, online = 0,
			stallRun = 0, stallMax = 0 }
		playLog.per[player.UserId] = per
	end
	local dt = math.min(real - per.last, 30) -- a stalled tick never counts more than 30 s
	per.last = real
	local now = Clock.now()
	local unlocked, busy, ready = profile.cradles.unlocked, 0, 0
	for i = 1, unlocked do
		local s = profile.cradles.slots[i]
		if s and now < s.readyAt then
			busy += 1
		elseif s then
			ready += 1
		end
	end
	-- afford = an Egg Shop row (M11 B13: vendor rows such as Santa's Christmas row excluded; M12 B34: the Egg Shop is its
	-- two vendors, Shop.atEggShop) or the next land; santa = another seller's row can be bought now (its own column)
	local afford, santa = false, false
	for _, key in Shop.rows(Tuning) do
		local can = Shop.canBuy(profile, key, now, #profile.shelf, Tuning, Config)
		if Tuning.SHOP[key] and not Shop.atEggShop(Tuning.SHOP[key].vendor) then
			santa = santa or can
		else
			afford = afford or can
		end
	end
	local land = Land.next(profile, Tuning)
	afford = afford or (land ~= nil and (profile.coins or 0) >= land.price)
	addTickSeconds(per, dt, unlocked, busy, ready, afford)
	addStall(per, dt, math.floor((real - playLog.t0) * 100 + 0.5) / 100, ready, afford) -- M13 B40
	-- M13 B40: one rebirth_ready row the first tick the wallet holds the next fee; re-armed by each rebirth
	local rebirths = if type(profile.rebirths) == "number" then profile.rebirths else 0
	local fee = type(Tuning.REBIRTH_FEES) == "table" and Tuning.REBIRTH_FEES[rebirths + 1] or nil
	if per.rebirthLogged ~= rebirths and type(fee) == "number" and (profile.coins or 0) >= fee then
		per.rebirthLogged = rebirths
		logRow(player, "rebirth_ready", { coins = profile.coins, rebirths = rebirths })
	end
	if per.firstCoin == nil and (profile.lifetimeCoins or 0) > 0 then
		per.firstCoin = true
		logRow(player, "first_coin", { coins = profile.coins, lifetime = profile.lifetimeCoins })
	end
	if real >= per.nextSample then
		per.nextSample = real + 60
		logRow(player, "sample", {
			coins = profile.coins, lifetime = profile.lifetimeCoins,
			rate = Economy.rateOf(profile, { Buildings = Buildings, Joy = Joy, Tuning = Tuning }), -- incl. the old-city top-up
			placed = #profile.plot.items, shelf = #profile.shelf, unlocked = unlocked, busy = busy, ready = ready,
			level = profile.city and profile.city.level, land = profile.land and profile.land.level, afford = afford, santa = santa,
			busyAll = per.busyAll, cradleIdle = per.cradleIdle, readyWait = per.readyWait, noAfford = per.noAfford,
			dead = per.dead, online = per.online,
		})
	end
end

local function tickAll(): number
	local pushed = 0
	local window = math.floor(Clock.now() / SHOP_W)
	for pl in tickWindow do
		if pl.Parent == nil then
			tickWindow[pl] = nil
		end
	end
	Profiles.forEach(function(player: Player, profile: any)
		if Profiles.isBusy(player) then
			return
		end
		local before = profile.coins
		local ok, events = Profiles.withLock(player, function()
			local ctx = makeCtx(player, true)
			return Rules.catchUp(profile, ctx.now, ctx)
		end)
		local rolled = tickWindow[player] ~= nil and tickWindow[player] ~= window
		tickWindow[player] = window
		if ok and ((type(events) == "table" and #events > 0) or profile.coins ~= before or rolled) then
			pushed += 1
			push(player)
		end
		if playLog and ok then
			pcall(logTick, player, profile) -- the log may never break the income tick
		end
	end)
	return pushed
end

-- M10 (A25 for A26 too, ruling R-X2): every event in Tuning.EVENTS is published as the boolean attribute
-- ReplicatedStorage.HAC.Event_<name>, written only when it changes (a repeated start or end writes nothing). Clients
-- read only that attribute. Runs at start, after every income tick (so at most INCOME_TICK late), after a Studio clock
-- jump and after the debug override. On a change every player's state is pushed once, so the shop row (Christmas
-- egg) and the Book tab appear / go at once. No profile is read or written here.
local function refreshEvents()
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	if not (Events and hac and type(Tuning.EVENTS) == "table") then
		return
	end
	local current = {}
	for name in Tuning.EVENTS do
		current[name] = hac:GetAttribute("Event_" .. name) == true
	end
	local changed = false
	for name, on in Events.changes(current, Clock.now(), Tuning) do
		hac:SetAttribute("Event_" .. name, on)
		changed = true
	end
	if changed then
		Profiles.forEach(function(player: Player, _profile: any)
			push(player)
		end)
	end
end

function Game.start()
	-- lead (Q30 F1): the Charter exists in the local place and the private playtest place only (in-memory saves)
	Rules.CHARTER_OPEN = game.PlaceId == 0 or game.PlaceId == Tuning.PLAYTEST_PLACE_ID
	local remotes = remotesFolder()
	local request = ensure(remotes, "RemoteFunction", "Request") :: RemoteFunction
	stateChanged = ensure(remotes, "RemoteEvent", "StateChanged") :: RemoteEvent
	reacted = ensure(remotes, "RemoteEvent", "Reacted") :: RemoteEvent
	request.OnServerInvoke = function(player: Player, action: any, payload: any): any
		return handleLogged(player, action, payload, "remote")
	end
	store = Store.new()

	Leaderboard.start({ Rules = Rules, Profiles = Profiles, PlotService = PlotService })
	refreshEvents() -- before the first player: a join mid-event already sees the attribute

	Profiles.start({ Rules = Rules, Store = store, Clock = Clock, makeCtx = makeCtx }, {
		onReady = function(player: Player, _profile: any)
			PlotService.assign(player)
			PlotService.bindSpawn(player)
			push(player)
			Leaderboard.refresh() -- show the new player at once
			logRow(player, "join") -- A19 session log (Studio only; also after a debug reload)
		end,
		onRemoving = function(player: Player)
			PlotService.release(player) -- the OwnerUserId watcher clears WallTier (setWallTier)
			wallSeen[player] = nil
			gate.forget(player)
			lastReact[player] = nil
			forcedRoll[player] = nil
			netSim[player] = nil
			netCounts[player] = nil
			nonces.forget(player)
			Leaderboard.remove(player)
			logRow(player, "leave") -- A19 session log (Studio only)
		end,
	})

	-- online income + wish refills every INCOME_TICK seconds
	task.spawn(function()
		while true do
			task.wait(INCOME_TICK)
			tickAll()
			refreshEvents()
		end
	end)
end

-- Studio-only debug layer. Game.debug does not exist outside Studio, and every command re-checks IsStudio (so a
-- copy of the table can never act in a live server). None of these is an action: Rules.ACTIONS (the only names the
-- Request remote accepts) has no debug entry, and they are reachable only through ServerStorage.HAC_Debug.
-- owner, 2026-11-18: Studio, or a live server of the private playtest place (src/shared/Playtest.luau). There the only
-- way in is the console remote, which checks the admin list on every line (Main.server.luau, Console.allowed).
local Playtest = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("Playtest")) :: any
local function studioOnly(): boolean
	return Playtest.devPlace()
end
local REFUSED = { ok = false, err = "studio_only" }
-- fakeReact's sender id: 0 is never a UserId (real ids are positive, Studio Local Server ids are -1, -2, ...), so no
-- client takes the fake reaction for a real player's.
local SIMULATED_SENDER = 0

if Playtest.devPlace() then
	Game.debug = {
		-- SIMULATED time: Clock offset jump (Clock.setOffset refuses outside Studio too). The catch-up after the jump
		-- pays online income for the jumped seconds (as if the player stayed online).
		advanceClock = function(seconds: number): any
			if not studioOnly() then
				return REFUSED
			end
			Clock.setOffset(Clock.getOffset() + seconds)
			refreshEvents() -- a jump into or out of an event window shows at once
			Profiles.forEach(function(player: Player, profile: any)
				local ctx = makeCtx(player, true)
				Rules.catchUp(profile, ctx.now, ctx)
				push(player)
			end)
			Leaderboard.refresh()
			return Clock.now()
		end,
		-- awaySeconds (optional): SIMULATED time offline between the save and the load (clock offset jump); the load
		-- runs Rules.onLoad (offline income semantics)
		reconnect = function(player: Player, awaySeconds: number?): any
			if not studioOnly() then
				return REFUSED
			end
			local profile = Profiles.reload(player, if type(awaySeconds) == "number" and awaySeconds > 0
				then function()
					Clock.setOffset(Clock.getOffset() + awaySeconds)
				end
				else nil)
			push(player)
			Leaderboard.refresh()
			return profile
		end,
		-- rebirth(player): M13 B40 (D2), M13P3 B70: Studio only. Signs the next Charter through the real action
		-- (Game.request "Charter" with the plan's own number: same catch-up, charge, save, push and WallTier as a player).
		-- -> {ok, rebirths, err?, fee?, reply}
		rebirth = function(player: Player): any
			if not studioOnly() then
				return REFUSED
			end
			local profile = Profiles.get(player)
			if not profile then
				return { ok = false, err = "not_loaded" }
			end
			local reply = Game.request(player, "Charter", { charter = Rules.charterPlan(profile).next })
			local r = if type(reply.result) == "table" then reply.result else {}
			local now = Profiles.get(player)
			logRow(player, "rebirth", { ok = reply.ok == true, err = reply.err, rebirths = now and now.rebirths, price = r.fee, coins = now and now.coins })
			if reply.ok then
				Leaderboard.refresh()
			end
			return { ok = reply.ok == true, rebirths = now and now.rebirths, err = reply.err, fee = r.fee, reply = reply, label = "Studio-only" }
		end,
		-- M13P2 B53: roads(player, "example" | "clear" | "1:<64 hex>"), Studio only. Sets profile.plot.roads (coins never
		-- change). "example" = the plan's street (row z 3, x 0..7, plus x 3, z 4..7), cells off the owner's land skipped.
		-- A malformed string is refused (bad_roads). -> {ok, roads, count}
		roads = function(player: Player, arg: any): any
			if not studioOnly() then
				return REFUSED
			end
			local profile = Profiles.get(player)
			local Roads, Land, Grid = sharedModule("Roads"), sharedModule("Land"), sharedModule("Grid")
			if not (profile and Roads and Land and Grid) then
				return { ok = false, err = "not_loaded" }
			end
			local s: string? = nil
			if arg == "example" then
				local bounds, set = Land.boundsFor(profile, Tuning), {}
				for _, c in { { 0, 3 }, { 1, 3 }, { 2, 3 }, { 3, 3 }, { 4, 3 }, { 5, 3 }, { 6, 3 }, { 7, 3 }, { 3, 4 }, { 3, 5 }, { 3, 6 }, { 3, 7 } } do
					if Grid.inBoundsFor(c[1], c[2], bounds) then
						set[Roads.index(c[1], c[2])] = true
					end
				end
				s = Roads.encode(set)
			elseif type(arg) == "string" and arg ~= "clear" then
				s = Roads.encode(Roads.decode(arg))
				if s == nil and not (#arg == 66 and string.match(arg, "^1:0+$")) then -- all zeros = a valid "none"
					return { ok = false, err = "bad_roads" }
				end
			elseif arg ~= "clear" then
				return { ok = false, err = "bad_roads" }
			end
			local ok, err = Profiles.withLock(player, function()
				profile.plot.roads = s
				return true
			end)
			if not ok then
				return { ok = false, err = err }
			end
			Profiles.save(player)
			push(player)
			return { ok = true, roads = s, count = Roads.count(Roads.decode(s)), label = "Studio-only" }
		end,
		-- M13P3 B60: wall(player, tier), Studio only (contract M13_PART3 A2). Sets the attribute WallTier on the player's
		-- plot (0 / nil clears it); no profile field, coins never change. Every client draws it (WallView). When the plot
		-- changes owner (leave, assignPlot) the attribute is cleared, so the next owner never inherits it. -> {ok, plot, tier}
		wall = function(player: Player, tier: any): any
			if not studioOnly() then
				return REFUSED
			end
			local plot = PlotService.getPlot(player)
			if not plot then
				return { ok = false, err = "no_plot" }
			end
			local t = if type(tier) == "number" and tier >= 1 and tier == math.floor(tier) then tier else nil
			if tier ~= nil and tier ~= 0 and t == nil then
				return { ok = false, err = "bad_tier" }
			end
			setWallTier(plot, t, true) -- M13P3 B70: shared with the server wiring (syncWall); the debug command builds
			return { ok = true, plot = plot.Name, tier = t or 0, label = "Studio-only" }
		end,
		-- grant(player, {stamps = {Home = 24}, storage = {oak_tree = 4}, shelf = {"sprout"}, coins = n}): Studio only
		grant = function(player: Player, spec: any): any
			if not studioOnly() then
				return REFUSED
			end
			local profile = Profiles.get(player)
			if not profile then
				return { ok = false, err = "not_loaded" }
			end
			local res = Rules.devGrant(profile, spec, makeCtx(player, true))
			if res.ok then
				Profiles.save(player)
				push(player)
				if type(spec) == "table" and (spec.gems ~= nil or spec.setGems ~= nil) then
					Leaderboard.refresh() -- M14 P3 S2 (F2 review F5): the Gems attribute now, like setCoins (console `gems <n>`)
				end
			end
			return { ok = res.ok, err = res.err, result = res.result }
		end,
		-- setCoins(player, n, lifetime?): Studio-only fixture. Brings income up to date first (so the set value is not
		-- topped up with income from before the call), then sets the wallet to n (>= 0, no cap: M13 B40). lifetime
		-- (optional) raises lifetimeCoins to at least that value (it never goes down), e.g. to fill the Coins board.
		setCoins = function(player: Player, n: any, lifetime: any): any
			if not studioOnly() then
				return REFUSED
			end
			local profile = Profiles.get(player)
			if not profile then
				return { ok = false, err = "not_loaded" }
			end
			if type(n) ~= "number" or n ~= n or (lifetime ~= nil and (type(lifetime) ~= "number" or lifetime ~= lifetime)) then
				return { ok = false, err = "bad_amount" }
			end
			local ok, err = Profiles.withLock(player, function()
				local ctx = makeCtx(player, true)
				Rules.catchUp(profile, ctx.now, ctx)
				profile.coins = math.max(0, math.floor(n))
				if type(lifetime) == "number" then
					profile.lifetimeCoins = math.max(profile.lifetimeCoins or 0, math.floor(lifetime))
				end
				return true
			end)
			if not ok then
				return { ok = false, err = err }
			end
			Profiles.save(player)
			push(player)
			Leaderboard.refresh()
			return { ok = true, coins = profile.coins, lifetimeCoins = profile.lifetimeCoins, label = "Studio-only fixture" }
		end,
		-- shopWindow(player, index): SIMULATED clock (Studio only). Moves the Clock offset so Clock.now() is the START of
		-- shop window `index` (Shop.windowIndex = floor(now / SHOP_WINDOW_SECONDS)). index may also be "rare_present" /
		-- "rare_absent": the next window after the current one whose lineup has / lacks the Shop family (Market egg).
		-- Income is NOT paid for the jumped time: every loaded profile's incomeAt is re-based to the new now (a clock
		-- moved backwards would otherwise read as skew). The player argument is only for the reply's shop view.
		shopWindow = function(player: Player, index: any): any
			if not studioOnly() then
				return REFUSED
			end
			local Shop = sharedModule("Shop")
			local W = if type(Tuning.SHOP_WINDOW_SECONDS) == "number" and Tuning.SHOP_WINDOW_SECONDS > 0 then Tuning.SHOP_WINDOW_SECONDS else 300
			local target: number? = nil
			if type(index) == "number" and index == index and math.abs(index) < 1e8 then
				target = math.floor(index)
			elseif index == "rare_present" or index == "rare_absent" then
				if not Shop then
					return { ok = false, err = "no_shop_module" }
				end
				local want = index == "rare_present"
				local cur = math.floor(Clock.now() / W)
				for i = cur + 1, cur + 500 do
					local ok, lineup = pcall(Shop.lineup, i, Tuning)
					if ok and type(lineup) == "table" and ((lineup.Industrial or lineup.Seaside) ~= nil) == want then
						target = i
						break
					end
				end
				if not target then
					return { ok = false, err = "window_not_found" }
				end
			else
				return { ok = false, err = "bad_window" }
			end
			local start = (target :: number) * W
			if not Clock.setOffset(start - os.time()) then
				return { ok = false, err = "clock_refused" }
			end
			local now = Clock.now()
			Profiles.forEach(function(p: Player, profile: any)
				if type(profile.incomeAt) == "number" then
					profile.incomeAt = now -- no pay for SIMULATED time
				end
				local ctx = makeCtx(p, true)
				Rules.catchUp(profile, ctx.now, ctx)
				push(p)
			end)
			local lineup = nil
			if Shop then
				local ok, lu = pcall(Shop.lineup, target, Tuning)
				lineup = if ok then lu else nil
			end
			local st = if player then stateFor(player) else nil
			return {
				ok = true,
				window = target,
				startsAt = start,
				endsAt = start + W,
				offset = Clock.getOffset(),
				lineup = lineup,
				shop = st and st.shop or nil,
				label = "SIMULATED clock (Studio only)",
			}
		end,
		-- resetProfile(player): Studio-only fixture, in-memory store only. Erases this player's save and loads them
		-- through the real brand-new-player path (Store has nothing -> Rules.newProfile -> Rules.onLoad), so the result
		-- is exactly what a first join gets (two starter eggs). Clears this session's per-player memory too (nonces,
		-- forced roll, network sim, react timer, rate gate).
		resetProfile = function(player: Player): any
			if not studioOnly() then
				return REFUSED
			end
			if not Profiles.get(player) then
				return { ok = false, err = "not_loaded" }
			end
			if not store or store.kind ~= "memory" then
				return { ok = false, err = "memory_store_only" }
			end
			forcedRoll[player] = nil
			netSim[player] = nil
			lastReact[player] = nil
			nonces.forget(player)
			gate.forget(player)
			local profile = Profiles.reload(player, function()
				store:save(player.UserId, nil) -- erase: MemoryStore keeps deepCopy(nil) = nothing
			end)
			if not profile then
				return { ok = false, err = "load_refused" }
			end
			push(player)
			Leaderboard.refresh()
			local eggs = #(profile.shelf or {})
			for _, s in (profile.cradles and profile.cradles.slots) or {} do
				if s then
					eggs += 1
				end
			end
			print(`[HAC] Studio-only fixture: resetProfile {player.UserId} (fresh profile, {eggs} eggs)`)
			return { ok = true, eggs = eggs, label = "Studio-only fixture", state = stateFor(player) }
		end,
		-- fakeReact(targetPlayer, kind): a SIMULATED second sender (id SIMULATED_SENDER = 0, "Test Pal") reacting to targetPlayer,
		-- through the same guestbook + push + Reacted path as a real reaction. Studio only; for the owner side of the
		-- reaction flow when no real second client is available.
		fakeReact = function(target: Player, kind: any): any
			if not studioOnly() then
				return REFUSED
			end
			if type(kind) ~= "string" or not Rules.REACTIONS[kind] or not Profiles.get(target) then
				return { ok = false, err = "bad_react" }
			end
			deliverReaction(SIMULATED_SENDER, "Test Pal", target, kind)
			return { ok = true, guestbook = Profiles.get(target).guestbook }
		end,
		-- forceNextRoll(player, buildingId | nil): Studio-only fixture for rarity captures. The player's NEXT hatch of a
		-- random egg that can roll buildingId (its family egg) returns it; cleared after that one hatch. nil clears.
		-- Starter eggs, other families, repeats and refused hatches leave it waiting. Evidence made with it must be
		-- labelled "Studio-only fixture" (the hatch reply carries result.studioFixture = "forceNextRoll").
		forceNextRoll = function(player: Player, buildingId: any): any
			if not studioOnly() then
				return REFUSED
			end
			if buildingId == nil then
				forcedRoll[player] = nil
				return { ok = true, cleared = true }
			end
			local eggType = Rules.rollableEgg(buildingId)
			if not eggType or not Profiles.get(player) then
				return { ok = false, err = "bad_building" }
			end
			forcedRoll[player] = buildingId
			return { ok = true, buildingId = buildingId, eggType = eggType, label = "Studio-only fixture" }
		end,
		-- netSim(player, {delay = s, failNext = "before" | "after", action = "Hatch", err = "network"} | nil): SIMULATED
		-- network trouble for this player's requests (Studio only). delay: every matching request waits that long
		-- (max 10 s) before it is handled. failNext (one shot): "before" = refused before anything is applied;
		-- "after" = applied and saved, but the reply says failed (a lost reply). action: only that action (default
		-- "Hatch"; "*" = all). times (comfort M1, default 1, max 20): failNext applies to that many matching requests in a
		-- row, so {failNext = "after", action = "BuyEgg", times = 3} loses the first reply AND both client retries (the
		-- retries are replayed from the nonce memory, then dropped too): the client must settle from the state push.
		-- nil clears.
		netSim = function(player: Player, spec: any): any
			if not studioOnly() then
				return REFUSED
			end
			if spec == nil then
				netSim[player] = nil
				return { ok = true, cleared = true }
			end
			if type(spec) ~= "table" or (spec.failNext ~= nil and spec.failNext ~= "before" and spec.failNext ~= "after") then
				return { ok = false, err = "bad_sim" }
			end
			local action = if spec.action == "*" then nil elseif type(spec.action) == "string" then spec.action else "Hatch"
			netSim[player] = {
				delay = math.clamp(tonumber(spec.delay) or 0, 0, 10),
				failNext = spec.failNext,
				times = math.clamp(math.floor(tonumber(spec.times) or 1), 1, 20),
				action = action,
				err = if type(spec.err) == "string" then spec.err else "network",
			}
			return { ok = true, sim = netSim[player], label = "SIMULATED network" }
		end,
		-- netCounters(player, reset?): Studio-only per-action request counters for this player since the last reset:
		-- {[action] = {received, applied, replayed, refused, dropped}} ("dropped" = replies a netSim failNext swallowed).
		-- One charge after a lost reply reads applied = 1, replayed = n retries. reset = true clears after reading.
		netCounters = function(player: Player, reset: any): any
			if not studioOnly() then
				return REFUSED
			end
			local out = Rules.deepCopy(netCounts[player] or {})
			if reset == true then
				netCounts[player] = nil
			end
			return { ok = true, counters = out, label = "Studio-only QA counters" }
		end,
		-- loadFixture(player, name): Studio-only fixture. Writes a profile saved BEFORE the egg pass (src/server/
		-- Fixtures.luau, saved 200 s ago) as this player's save and loads it through the real join path
		-- (Profiles.loadSaved -> Rules.onLoad). In-memory store only.
		loadFixture = function(player: Player, name: any): any
			if not studioOnly() then
				return REFUSED
			end
			local build = type(name) == "string" and Fixtures.saves[name]
			if not build then
				local names = {}
				for k in Fixtures.saves do
					table.insert(names, k)
				end
				table.sort(names)
				return { ok = false, err = "unknown_fixture", names = names }
			end
			-- 2nd argument: the current shop window, so a fixture with shop history (rich_shop) lands inside it
			-- (docs/SAVES_MIGRATION.md 5; other builders ignore it)
			local ShopMod = sharedModule("Shop")
			local window = nil
			if ShopMod and type(ShopMod.windowIndex) == "function" then
				local okW, w = pcall(ShopMod.windowIndex, Clock.now(), Tuning)
				window = if okW then w else nil
			end
			local profile = Profiles.loadSaved(player, build(Clock.now() - Fixtures.SAVED_AGO, window))
			if not profile then
				return { ok = false, err = "load_refused" }
			end
			forcedRoll[player] = nil
			nonces.forget(player)
			push(player)
			Leaderboard.refresh()
			return { ok = true, name = name, expect = Fixtures.EXPECT and Fixtures.EXPECT[name], label = "Studio-only fixture", state = stateFor(player) }
		end,
		-- fillPlot(plotName, layoutName): Studio-only busy-server SIMULATION. Renders a Fixtures layout onto a plot no
		-- player owns (SIMULATED owner id <= -1000); no profile, no remote. clearPlot(plotName) frees it again.
		fillPlot = function(plotName: any, layoutName: any): any
			if not studioOnly() then
				return REFUSED
			end
			local plot = type(plotName) == "string" and PlotService.qaPlot(plotName)
			local layoutFn = type(layoutName) == "string" and Fixtures.layouts and Fixtures.layouts[layoutName]
			if not plot or not layoutFn then
				return { ok = false, err = "bad_fill" }
			end
			local layout = layoutFn()
			PlotService.renderLayout(plot, layout, require(ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("Joy") :: any))
			plot:SetAttribute("OwnerUserId", PlotService.QA_OWNER_BASE - (tonumber(string.match(plotName, "%d+")) or 0))
			return { ok = true, items = #layout.items, decor = #(layout.decor or {}), label = "SIMULATED busy plot" }
		end,
		clearPlot = function(plotName: any): any
			if not studioOnly() then
				return REFUSED
			end
			local plot = type(plotName) == "string" and PlotService.qaPlot(plotName)
			if not plot then
				return { ok = false, err = "bad_plot" }
			end
			PlotService.clearQaPlot(plot)
			return { ok = true }
		end,
		-- assignPlot(player, n): Studio-only fixture for slot-independence tests. Moves the player's ownership to Plot n
		-- (PlotNumber; refused if someone else owns it), re-renders their saved city there and puts the character on
		-- that porch. The profile is untouched: saves hold plot-local cells only, never a plot number.
		assignPlot = function(player: Player, n: any): any
			if not studioOnly() then
				return REFUSED
			end
			if not Profiles.get(player) then
				return { ok = false, err = "not_loaded" }
			end
			local plot = if type(n) == "number" then PlotService.plotByNumber(n) else nil
			if not plot then
				return { ok = false, err = "bad_plot" }
			end
			local ok, err = PlotService.moveOwnership(player, plot)
			if not ok then
				return { ok = false, err = err }
			end
			push(player)
			PlotService.moveToSpawn(player)
			Leaderboard.refresh()
			print(`[HAC] Studio-only fixture: assignPlot {player.UserId} -> {plot.Name}`)
			return { ok = true, plot = plot.Name, plotNumber = n, label = "Studio-only fixture" }
		end,
		-- incomeTick(): run one online income / wish catch-up for every player now (same as the 5 s loop)
		incomeTick = function(): any
			if not studioOnly() then
				return REFUSED
			end
			return { ok = true, pushed = tickAll() }
		end,
		-- leaderboard(): refresh the feed now and return its rows (server read for QA)
		leaderboard = function(): any
			if not studioOnly() then
				return REFUSED
			end
			Leaderboard.refresh()
			local rows = {}
			local f = ReplicatedStorage:FindFirstChild("HAC") and ReplicatedStorage.HAC:FindFirstChild("Leaderboard")
			for _, c in (f and f:GetChildren()) or {} do
				table.insert(rows, c:GetAttributes())
			end
			return { ok = true, rows = rows }
		end,
		getProfile = function(player: Player): any
			if not studioOnly() then
				return REFUSED
			end
			return Profiles.get(player)
		end,
		-- cityXp(player, xp): Studio-only fixture. Raises City XP to at least `xp` (never lowers it), sets the level from
		-- it and applies the City Level unlocks (cradles 3..5) exactly as a real level-up does, then saves and pushes.
		-- For checking the 4th / 5th cradles without placing a whole city; evidence made with it is "debug-assisted".
		cityXp = function(player: Player, xp: any): any
			if not studioOnly() then
				return REFUSED
			end
			local profile = Profiles.get(player)
			if not profile or type(xp) ~= "number" or xp ~= xp or xp < 0 then
				return { ok = false, err = "bad_xp" }
			end
			local CityLevel = sharedModule("CityLevel")
			local ok, err = Profiles.withLock(player, function()
				profile.city.xp = math.max(profile.city.xp or 0, math.floor(xp))
				if CityLevel then
					profile.city.level = math.max(profile.city.level or 1, CityLevel.levelFor(profile.city.xp))
				end
				Rules.applyCityUnlocks(profile)
				return true
			end)
			if not ok then
				return { ok = false, err = err }
			end
			Profiles.save(player)
			push(player)
			return { ok = true, xp = profile.city.xp, level = profile.city.level, cradles = profile.cradles.unlocked, label = "Studio-only fixture" }
		end,
		wipe = function(player: Player): any
			if not studioOnly() then
				return REFUSED
			end
			forcedRoll[player] = nil
			netSim[player] = nil
			lastReact[player] = nil
			nonces.forget(player)
			gate.forget(player)
			local profile = Profiles.wipe(player)
			push(player)
			Leaderboard.refresh()
			return profile
		end,
		-- event(player, name, on): Studio-only override of a timed event (M10 A25 / A26, src/shared/Events.luau). on = true /
		-- false forces it, nil follows Tuning.EVENTS again. Same publish path as the real windows (refreshEvents, which
		-- pushes every player on a change). The player argument is ignored (server-wide). Not in PLAY_LOG_READS, so
		-- Main.server's dispatcher tags it as a state-changing debug command in the A19 session log.
		event = function(_player: Player, name: any, on: any): any
			if not studioOnly() then
				return REFUSED
			end
			if not (Events and type(name) == "string" and type(Tuning.EVENTS) == "table" and Tuning.EVENTS[name] ~= nil) then
				return { ok = false, err = "unknown_event" }
			end
			if on ~= nil and type(on) ~= "boolean" then
				return { ok = false, err = "bad_value" }
			end
			Events.override[name] = on
			refreshEvents()
			local hac = ReplicatedStorage:FindFirstChild("HAC")
			return { ok = true, name = name, active = hac ~= nil and hac:GetAttribute("Event_" .. name) == true, override = on,
				label = "Studio-only event switch" }
		end,
		-- sessionLog(_, mode, a, b): Studio-only A19 playtest log (memory only, see logRow). Server-wide; the player
		-- argument is ignored. mode "summary" (default): totals, first-event times per player and realTimeOnly (false
		-- once any state-changing debug command, a hook request or a clock offset was seen); "csv" / "json": rows a .. a+999
		-- (a default 1); "reset": empty the log and restart its clock; "note": Main.server records debug command a (arg b).
		sessionLog = function(player: Player?, mode: any, a: any, b: any): any
			if not studioOnly() or playLog == nil then
				return REFUSED
			end
			if mode == "note" then
				if type(a) == "string" and not PLAY_LOG_READS[a] then
					playLog.debug[a] = (playLog.debug[a] or 0) + 1
					logRow(player, "debug", { cmd = a, arg = if type(b) == "string" or type(b) == "number" then b else nil })
				end
				return { ok = true }
			elseif mode == "reset" then
				playLog.t0, playLog.rows, playLog.debug, playLog.hookRequests, playLog.per = os.clock(), {}, {}, 0, {}
				playLog.offsetSeen = Clock.getOffset() ~= 0
				return { ok = true }
			elseif mode == "csv" or mode == "json" then
				local from = if type(a) == "number" then math.max(1, math.floor(a)) else 1
				local rows = table.move(playLog.rows, from, math.min(#playLog.rows, from + 999), 1, {})
				if mode == "json" then
					return { ok = true, from = from, total = #playLog.rows, json = HttpService:JSONEncode(rows) }
				end
				local lines = { table.concat(PLAY_LOG_COLUMNS, ",") }
				for _, r in rows do
					local cells = {}
					for i, c in PLAY_LOG_COLUMNS do
						cells[i] = if r[c] == nil then "" else (string.gsub(tostring(r[c]), "[,\r\n]", ";"))
					end
					table.insert(lines, table.concat(cells, ","))
				end
				return { ok = true, from = from, total = #playLog.rows, csv = table.concat(lines, "\n") }
			end
			local firsts = {} -- per user id: first join / coin / hatch / place / bought egg / land (t), counts
			for _, r in playLog.rows do
				local u = tostring(r.user)
				local s = firsts[u] or { eggs = 0, land = 0, hatches = {} }
				firsts[u] = s
				if r.kind == "join" or r.kind == "first_coin" then
					s[r.kind] = s[r.kind] or r.t
				elseif r.kind == "action" and r.ok and not r["repeat"] then
					local k = if r.action == "Hatch" then "hatch" elseif r.action == "Place" then "place"
						elseif r.action == "BuyEgg" then "egg" elseif r.action == "BuyLand" then "landBuy" else nil
					if k then
						s[k] = s[k] or r.t
					end
					if r.action == "Hatch" then
						s.hatches[r.rarity or "?"] = (s.hatches[r.rarity or "?"] or 0) + 1
					end
					s.eggs += if r.action == "BuyEgg" then 1 else 0
					s.land += if r.action == "BuyLand" then 1 else 0
				end
			end
			local totals = {}
			for userId, per in playLog.per do
				totals[tostring(userId)] = { online = per.online, busyAll = per.busyAll, cradleIdle = per.cradleIdle,
					readyWait = per.readyWait, noAfford = per.noAfford, dead = per.dead,
					stallMax = per.stallMax, stallAt = per.stallAt } -- M13 B40
			end
			return {
				ok = true, label = "Studio-only playtest log (memory only)", rows = #playLog.rows,
				full = #playLog.rows >= PLAY_LOG_MAX, seconds = os.clock() - playLog.t0, offsetNow = Clock.getOffset(),
				offsetSeen = playLog.offsetSeen, hookRequests = playLog.hookRequests, debugUsed = playLog.debug,
				realTimeOnly = realTimeOnly(playLog.debug, playLog.hookRequests, playLog.offsetSeen),
				firsts = firsts, totals = totals,
			}
		end,
	}
end

return Game
