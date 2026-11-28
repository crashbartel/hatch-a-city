--!nonstrict
-- Client mirror of the server's PublicState. Never trusts itself: every change comes from a server reply or a
-- StateChanged push. request() yields (RemoteFunction) and guards against double sends of the same action key.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Remotes = HAC:WaitForChild("Remotes")
local RequestRF = Remotes:WaitForChild("Request") :: RemoteFunction
local StateChangedRE = Remotes:WaitForChild("StateChanged") :: RemoteEvent

local State = {}
State.state = nil :: any
State.first = true

-- (state, previous). Fix pass B (QA-B bug 7, the income-tick hitch): a plain Lua signal, not a BindableEvent.
-- BindableEvent:Fire deep-copies its table arguments for EVERY listener in engine code (measured in Play: Fire(state,
-- state) of the ~42 KB state = 1.3 ms with 1 listener, 5.4 ms with 8; six listeners here = ~4 ms on every push, the
-- part of the 22-25 ms tick frame the Lua profiler could not see). Listeners still run deferred (task.defer, the
-- timing the deferred BindableEvent had) and now get the SAME tables: read-only by contract, like State.state.
-- Same surface: State.changed:Connect(fn) -> connection with :Disconnect() and .Connected.
local listeners: { (any, any) -> () } = {}
local changed = {}
function changed:Fire(s: any, prev: any)
	for _, fn in table.clone(listeners) do
		task.defer(fn, s, prev)
	end
end
changed.Event = {
	Connect = function(_self: any, fn: (any, any) -> ()): any
		table.insert(listeners, fn)
		local c = { Connected = true }
		function c:Disconnect()
			local i = table.find(listeners, fn)
			if i and c.Connected then
				table.remove(listeners, i)
			end
			c.Connected = false
		end
		return c
	end,
}
State.changed = changed.Event
local lastJson = ""

-- Server time as the server's Clock sees it (includes the Studio-only test offset).
function State.now(): number
	return Workspace:GetServerTimeNow() + (HAC:GetAttribute("ClockOffset") or 0)
end

function State.set(s: any)
	if type(s) ~= "table" then
		return
	end
	local ok, json = pcall(HttpService.JSONEncode, HttpService, s)
	-- `now` changes every push; ignore it for the dedupe
	if ok then
		json = string.gsub(json, '"now":[%d%.e%+%-]+', "")
		if json == lastJson then
			return
		end
		lastJson = json
	end
	local prev = State.state
	State.state = s
	changed:Fire(s, prev)
end

local inFlight: { [string]: boolean } = {}
local checkingKeys: { [string]: string } = {} -- [key] = action, while a lost reply is being settled ("Checking...")
local checkingEvent = Instance.new("BindableEvent")
-- (action, key, on): fires true when a spend / grant request lost its reply after every retry and the client starts
-- settling it from the next state push ("Checking..."), and false when that request has settled
State.checking = checkingEvent.Event

-- Comfort pass (M1, docs/COMFORT_BUILD.md R4). Spend / grant actions (the server's Rules.NONCE_ACTIONS): ONE nonce per
-- player intent (one State.request call = one tap), made here unless the caller passes payload.nonce; every retry
-- re-sends the SAME nonce, and the server answers a repeated nonce with the stored reply without applying it again.
State.NONCE_ACTIONS = { BuyEgg = true, BuyLand = true, BlueprintPick = true, ClaimWish = true, LoadCradle = true, Hatch = true, BuyDecor = true,
	LayRoad = true, EraseRoad = true, Charter = true } -- M13P2 B51 (BuyDecor), B54 (roads), M13P3 B70 (Charter)
State.RETRY_WAITS = { 0.4, 1.2 } -- after a lost reply: two retries (same nonce), ~1.6 s plus the round trips
State.SETTLE_WAIT = 6 -- then "Checking...": wait this long at most for a state push that shows what happened
State.SETTLE_MIN = 2 -- a push that shows nothing happened only settles "not applied" once this long has passed
State.CHECKING_WORDS = "Checking..."
State.BUSY_WORDS = "One moment, saving..."
State.NOT_APPLIED_WORDS = "That didn't go through. Nothing was spent."

-- fix pass B (QA-B bug 6): every spend / grant nonce is "<seq>:<guid>", seq increasing per client session; the server
-- refuses a nonce whose seq it has already evicted from its memory (stale_request), so no nonce ever applies twice
local nonceSeq = 0
function State.newNonce(): string
	nonceSeq += 1
	return nonceSeq .. ":" .. HttpService:GenerateGUID(false)
end

-- client counters for QA (HAC_ClientDebug "netStats"): [action] = {sent, retried, replayed, lost, settledDone, settledNot}
State.netStats = {} :: { [string]: { [string]: number } }
local function stat(action: string, field: string)
	local t = State.netStats[action]
	if not t then
		t = { sent = 0, retried = 0, replayed = 0, lost = 0, settledDone = 0, settledNot = 0 }
		State.netStats[action] = t
	end
	t[field] = (t[field] or 0) + 1
end

-- one InvokeServer: (true, reply table) or (false, why)
local function invoke(action: string, body: any): (boolean, any)
	local ok, reply = pcall(RequestRF.InvokeServer, RequestRF, action, body)
	if ok and type(reply) ~= "table" then
		return false, "no reply"
	end
	if ok and reply.err == "too_fast" then
		task.wait(0.15) -- the server's per-player gate: resend once (nothing was applied)
		ok, reply = pcall(RequestRF.InvokeServer, RequestRF, action, body)
		if ok and type(reply) ~= "table" then
			return false, "no reply"
		end
	end
	return ok, reply
end

-- No usable answer to a nonce request. "network" also arrives as a reply (Studio netSim). After the first send,
-- "busy" / "too_fast" are not answers either: the first send may have been applied.
local function noAnswer(ok: boolean, reply: any, tries: number): boolean
	if not ok then
		return true
	end
	local e = reply.err
	return e == "network" or (tries > 0 and (e == "busy" or e == "too_fast"))
end

local function uidSet(s: any): { [string]: boolean }
	local out = {}
	if type(s) ~= "table" then
		return out
	end
	for _, e in s.shelf or {} do
		if type(e) == "table" and type(e.eggUid) == "string" then
			out[e.eggUid] = true
		end
	end
	for _, sl in (type(s.cradles) == "table" and s.cradles.slots) or {} do
		if type(sl) == "table" and type(sl.eggUid) == "string" then
			out[sl.eggUid] = true
		end
	end
	return out
end

local function wishListed(s: any, fam: any, uid: any): boolean
	local slot = type(s) == "table" and type(s.wishes) == "table" and s.wishes[fam] or nil
	for _, w in (type(slot) == "table" and slot.list) or {} do
		if type(w) == "table" and w.uid == uid then
			return true
		end
	end
	return false
end

-- PURE: does `after` show that this spend / grant request was applied (compared with `before`, the state when the
-- tap was sent)? Egg on the shelf / in the cradle, land level up, building in storage, wish gone, egg left the cradle.
function State.settledApplied(action: string, p: any, before: any, after: any): boolean
	if type(after) ~= "table" or type(before) ~= "table" or type(p) ~= "table" then
		return false
	end
	if action == "BuyEgg" then
		local had = uidSet(before)
		for _, e in after.shelf or {} do
			if type(e) == "table" and type(e.eggUid) == "string" and not had[e.eggUid] then
				return true
			end
		end
		return false
	elseif action == "BuyDecor" then
		-- M13P2 B51: one more copy of p.id in the Garden Stall's view
		local function owned(s: any): number
			for _, r in (type(s.decorShop) == "table" and s.decorShop) or {} do
				if type(r) == "table" and r.id == p.id then
					return tonumber(r.owned) or 0
				end
			end
			return 0
		end
		return owned(after) > owned(before)
	elseif action == "BuyLand" then
		local b = type(before.land) == "table" and tonumber(before.land.level) or nil
		local a = type(after.land) == "table" and tonumber(after.land.level) or nil
		return a ~= nil and b ~= nil and a > b
	elseif action == "BlueprintPick" then
		local b = type(before.storage) == "table" and tonumber(before.storage[p.id]) or 0
		local a = type(after.storage) == "table" and tonumber(after.storage[p.id]) or 0
		return (a or 0) > (b or 0)
	elseif action == "ClaimWish" then
		return wishListed(before, p.family, p.uid) and not wishListed(after, p.family, p.uid)
	elseif action == "LoadCradle" then
		if p.cradle == nil then
			-- M12 B36: the server picked the nest: applied when some nest now holds an egg (of p.eggType / p.eggUid)
			-- that was on the shelf before the tap
			local was: { [string]: boolean } = {}
			for _, e in before.shelf or {} do
				if type(e) == "table" and type(e.eggUid) == "string" then
					was[e.eggUid] = true
				end
			end
			for _, sl in (type(after.cradles) == "table" and type(after.cradles.slots) == "table" and after.cradles.slots) or {} do
				if type(sl) == "table" and was[sl.eggUid] and (if p.eggUid ~= nil then sl.eggUid == p.eggUid else sl.eggType == p.eggType) then
					return true
				end
			end
			return false
		end
		local sl = type(after.cradles) == "table" and type(after.cradles.slots) == "table" and after.cradles.slots[p.cradle] or nil
		return type(sl) == "table" and sl.eggUid == p.eggUid
	elseif action == "Hatch" then
		local function slotOf(s: any): any
			return type(s.cradles) == "table" and type(s.cradles.slots) == "table" and s.cradles.slots[p.cradle] or nil
		end
		local b, a = slotOf(before), slotOf(after)
		if type(b) ~= "table" or (p.eggUid ~= nil and b.eggUid ~= p.eggUid) then
			return false
		end
		return type(a) ~= "table" or a.eggUid ~= b.eggUid
	elseif action == "Charter" then
		-- M13P3 B71: applied when the state's Charter count passed from below p.charter to at least p.charter
		local b, a = tonumber(before.rebirths) or 0, tonumber(after.rebirths) or 0
		return type(p.charter) == "number" and b < p.charter and a >= p.charter
	elseif action == "LayRoad" or action == "EraseRoad" then
		-- M13P2 B54: applied when every cell of the stroke is now in the wanted state (a road / no road)
		local Roads = require(HAC:WaitForChild("Shared"):WaitForChild("Roads"))
		local set = Roads.decode(type(after.plot) == "table" and after.plot.roads or nil)
		for _, c in (type(p.cells) == "table" and p.cells) or {} do
			if type(c) ~= "table" or Roads.has(set, c[1], c[2]) ~= (action == "LayRoad") then
				return false
			end
		end
		return type(p.cells) == "table" and #p.cells > 0
	end
	return false
end

-- No reply after every retry: say "Checking..." (State.checking) and settle from the state pushes. Game pushes the
-- new state BEFORE it replies, so a push that arrived already counts; otherwise wait for the next one.
local function settle(action: string, body: any, k: string, before: any): any
	stat(action, "lost")
	checkingKeys[k] = action
	checkingEvent:Fire(action, k, true)
	local start = os.clock()
	local applied = State.settledApplied(action, body, before, State.state)
	if not applied then
		local pushed = false
		local conn = changed.Event:Connect(function()
			pushed = true
		end)
		while os.clock() - start < State.SETTLE_WAIT do
			task.wait(0.1)
			if pushed then
				pushed = false
				if State.settledApplied(action, body, before, State.state) then
					applied = true
					break
				elseif os.clock() - start >= State.SETTLE_MIN then
					break -- a fresh push shows nothing changed
				end
			end
		end
		conn:Disconnect()
		applied = applied or State.settledApplied(action, body, before, State.state)
	end
	local out: any
	if applied then
		stat(action, "settledDone")
		out = { ok = true, settled = true, state = State.state, result = { settled = true } }
		if action == "Hatch" then
			-- the reveal card needs the server's result: one more send of the SAME nonce replays the stored hatch
			-- (nothing is granted again; the hatch log answers too). Without an answer the egg is in the Inventory.
			local ok2, r2 = invoke(action, body)
			if ok2 and r2.ok and type(r2.result) == "table" then
				if r2.state then
					State.set(r2.state)
				end
				r2.result = table.clone(r2.result)
				r2.result["repeat"] = false
				r2.result.resent = true
				r2.settled = true
				out = r2
			else
				-- fix pass B (B1): no answer again: rebuild the reveal from the state (the one building that grew in
				-- storage since the tap), so the card still shows; only if that is unclear: "Your egg hatched! ..."
				local after, grew = State.state, nil
				local bs = type(before.storage) == "table" and before.storage or {}
				for id, n in (type(after) == "table" and type(after.storage) == "table" and after.storage) or {} do
					if (tonumber(n) or 0) > (tonumber(bs[id]) or 0) then
						grew = if grew == nil then id else false -- two grew: unclear
					end
				end
				if type(grew) == "string" then
					local had = type(before.owned) == "table" and before.owned[grew] ~= nil
					out = { ok = true, settled = true, state = after, result = { buildingId = grew, wasOwned = had, rebuilt = true, resent = true } }
				else
					out = { ok = false, err = "hatched_unseen", settled = true, state = State.state }
				end
			end
		end
	else
		stat(action, "settledNot")
		out = { ok = false, err = "not_applied", settled = true, state = State.state }
	end
	return out
end

local function send(action: string, payload: any, k: string): any
	local spend = State.NONCE_ACTIONS[action] == true
	local body = payload
	if spend and (type(payload.nonce) ~= "string" or payload.nonce == "") then
		body = table.clone(payload)
		body.nonce = State.newNonce() -- one nonce for this tap, reused by every retry below
	end
	local before = State.state
	stat(action, "sent")
	local ok, reply = invoke(action, body)
	if not spend then
		if not ok then
			warn("[HAC] request failed", action, reply)
			return { ok = false, err = "network" }
		end
		if reply.state then
			State.set(reply.state)
		end
		return reply
	end
	local tries = 0
	while noAnswer(ok, reply, tries) and tries < #State.RETRY_WAITS do
		tries += 1
		stat(action, "retried")
		if tries == 1 and action == "Hatch" and not checkingKeys[k] then
			-- fix pass B (B1): the hatch motion runs on while the retries wait: say "Checking..." now, not after ~8 s of
			-- silence (State.request fires the matching `false` when this request settles, which withdraws it)
			checkingKeys[k] = action
			checkingEvent:Fire(action, k, true)
		end
		task.wait(State.RETRY_WAITS[tries])
		ok, reply = invoke(action, body)
	end
	if noAnswer(ok, reply, tries) then
		warn("[HAC] no reply after retries, settling from state", action)
		return settle(action, body, k, before)
	end
	if reply.state then
		State.set(reply.state)
	end
	if tries > 0 and reply["repeat"] == true then
		-- the server replayed OUR earlier send of this nonce (its reply was lost): for this tap it is the fresh result
		stat(action, "replayed")
		if type(reply.result) == "table" then
			reply.result = table.clone(reply.result)
			reply.result["repeat"] = false
			reply.result.resent = true
		end
	end
	return reply
end

-- Returns the reply table {ok, err, state, result}. key defaults to the action name; a second call with the same key
-- while one is in flight (or "Checking...") returns {ok=false, err="busy", inFlight=true, checking=bool} without
-- sending (State.message gives no words for it, or "Checking..."). Spend / grant actions (State.NONCE_ACTIONS) are
-- retried with the same nonce and never come back as "network": a lost reply settles to the normal reply shape with
-- settled = true ({ok=true} / err "not_applied" / Hatch: the replayed result or err "hatched_unseen").
function State.request(action: string, payload: any, key: string?): any
	local k = key or action
	if inFlight[k] then
		return { ok = false, err = "busy", inFlight = true, checking = checkingKeys[k] ~= nil }
	end
	inFlight[k] = true
	local ok, reply = pcall(send, action, if type(payload) == "table" then payload else {}, k)
	inFlight[k] = nil
	local wasChecking = checkingKeys[k] ~= nil
	checkingKeys[k] = nil
	if wasChecking or State.NONCE_ACTIONS[action] then
		-- fix pass B (QA-B bug 1): `false` at the end of EVERY spend / grant request (not only a lost one), before the
		-- caller shows its result, so the HUD withdraws "Checking..." / "Buying..." first
		checkingEvent:Fire(action, k, false)
	end
	if not ok or type(reply) ~= "table" then
		warn("[HAC] request wrapper failed", action, reply)
		return { ok = false, err = if State.NONCE_ACTIONS[action] then "error" else "network" }
	end
	return reply
end

-- true while this key's lost reply is being settled ("Checking...")
function State.isChecking(key: string): boolean
	return checkingKeys[key] ~= nil
end

-- requests waiting for a reply right now (all keys, or those whose key starts with `prefix`, e.g. "place#")
function State.inFlightCount(prefix: string?): number
	local n = 0
	for k in inFlight do
		if prefix == nil or string.sub(k, 1, #prefix) == prefix then
			n += 1
		end
	end
	return n
end

function State.start()
	StateChangedRE.OnClientEvent:Connect(State.set)
end

-- Player words for EVERY code a Request reply can carry (server: Rules.REPLY_CODES) plus the client's own codes
-- (State.CLIENT_CODES). Never shown raw; each names the next step in a few plain words. Coin / stamp / price refusals
-- carry amounts in reply.result (need, have, price) and read "Need 94 more coins" / "Need 3 more stamps" through
-- State.friendly(err, reply). tools/qa_static.py S8 fails when a server code has no entry or an entry has no code.
local FRIENDLY = {
	-- Hatch / LoadCradle
	bad_cradle = "That cradle is locked for now",
	bad_egg = "Something's off with that egg. Rejoin if it stays",
	no_egg = "That egg isn't here now. Check your Inventory",
	not_ready = "Egg is still warming",
	bad_roll = "Something's off with that egg. Rejoin if it stays",
	cradle_busy = "That cradle has an egg. Use an empty one",
	all_busy = "All nests are busy", -- M12 B36 (owner's words)
	-- Place / Move / Store (legacy codes) and the Footprint reasons (the ghost card uses the same words)
	not_your_plot = "Build on your own plot",
	bad_cell = "Can't build there. Pick another spot",
	bad_id = "Pick it again from your Inventory",
	not_in_storage = "None left in your Inventory",
	not_owned = "Not in your Inventory yet",
	decor_full = "Too many decorations. Store some first", -- M15 W5 (lead): plain words
	bad_kind = "Something went wrong. Pick it again",
	nothing_there = "Nothing there now",
	out_of_bounds = "Off your plot. Move it onto your land",
	occupied = "Spot taken. Move it to a free spot",
	bad_pose = "Can't go there. Move it a little",
	outside_plot = "Off your plot. Move it onto your land",
	locked_land = "Buy this land first",
	overlap = "Too close to another building. Move it a little", -- fix pass B (QA-B bug 8): names the next step
	wrong_item = "That building moved. Try again",
	-- ClaimWish
	bad_wish = "That goal changed. Look again",
	no_wish = "That goal changed. Look again",
	not_satisfied = "Not done yet. Finish the goal first",
	-- BuyEgg
	egg_retired = "This egg isn't sold any more",
	price_changed = "Price changed. Check it and tap Buy again",
	bad_family = "That egg isn't in the shop now",
	locked = "Opens after a Rebirth", -- M13 B41 (D1); with the row known: "Opens after Rebirth 2" (State.lockedWords; M14 M1 words)
	-- M13P2 B54 (P8): player roads (the ghost card of a building over a road uses the same words)
	road = "Keep the road clear",
	road_blocked = "Something is in the way",
	out_of_land = "Buy this land first",
	bad_cells = "Can't put a road there",
	not_in_stock = "Out for now. Check after the restock",
	limit_reached = "You bought them all. More after the restock",
	shelf_full = "Inventory full: warm an egg first",
	not_enough_coins = "Need more coins. Place buildings to earn",
	-- M14 Part 3 C2: a gem row (Void, Christmas) without enough gems; gems are always earned (goals and Rebirths)
	not_enough_gems = "Need more gems. Claim goals and Rebirth to earn them",
	-- BlueprintPick
	bad_pick = "Can't pick that one. Choose another",
	not_enough_stamps = "Need more stamps. Hatch eggs to earn them",
	-- BuyLand
	max_level = "Your plot is as big as it gets",
	not_next_level = "Land changed. Look again",
	-- M13P3 B70 / B71: Charter (the panel refreshes to the new plan when it shows charter_stale; nothing was charged)
	-- M14 M1: player word "Rebirth" (the codes keep their internal names)
	charter_stale = "Your Rebirth was updated. Nothing was spent. Check it and hold again",
	charter_max = "Every Rebirth is done",
	-- React / Visit / SetSetting / TutorialAck / envelope
	bad_target = "Not here now. Pick another place",
	bad_setting = "Couldn't change that. Tap it again",
	bad_step = "Already done. Keep going",
	bad_action = "Something went wrong. Rejoin if it stays",
	bad_payload = "Something went wrong. Rejoin if it stays",
	-- Game.luau + Profiles.withLock (busy = the server still holds this player's save lock)
	too_fast = "One moment",
	not_loaded = "Loading...",
	react_wait = "One moment. You can react again soon",
	no_plot = "Can't go there now",
	busy = State.BUSY_WORDS,
	error = "Something went wrong. Tap it again",
	-- nonce memory (fix pass B): an old request the server can no longer match (never applied)
	stale_request = "That took too long. Please try again.",
	-- client-made codes (State.CLIENT_CODES)
	network = "Slow connection. Tap again if nothing changed",
	not_applied = State.NOT_APPLIED_WORDS,
	hatched_unseen = "Your egg hatched! Find it in your Inventory",
	cradles_full = "Cradles are full: hatch an egg first",
	no_eggs = "No eggs yet. Buy one at the Shop",
	one_at_a_time = "One egg at a time. One moment",
}
-- codes only the client makes: network (a non-spend request got no reply), not_applied / hatched_unseen (a lost reply
-- settled from the state), and the greyed-button reasons State.reasonFor adds
State.CLIENT_CODES = { "network", "not_applied", "hatched_unseen", "cradles_full", "no_eggs", "one_at_a_time" }
State.FALLBACK_WORDS = "Something went wrong. Tap it again"

-- every code -> words (QA: HAC_ClientDebug "words")
function State.wordTable(): { [string]: string }
	return table.clone(FRIENDLY)
end

local function minutesWord(seconds: number): string
	if seconds < 60 then
		return "under a minute"
	elseif seconds >= 2 * 86400 then
		return "about " .. math.ceil(seconds / 86400) .. " days"
	elseif seconds > 90 * 60 then
		return "about " .. math.ceil(seconds / 3600) .. " hours"
	end
	return "about " .. math.ceil(seconds / 60) .. " min"
end

-- Shared.Config.SHELF_CAP, looked up lazily (State never waits for Shared)
local shelfCapValue: number? = nil
local function shelfCap(): number
	if shelfCapValue then
		return shelfCapValue
	end
	local sh = HAC:FindFirstChild("Shared")
	local m = sh and sh:FindFirstChild("Config")
	if m and m:IsA("ModuleScript") then
		local ok, cfg = pcall(require, m)
		if ok and type(cfg) == "table" and type(cfg.SHELF_CAP) == "number" then
			shelfCapValue = cfg.SHELF_CAP
			return cfg.SHELF_CAP
		end
	end
	return math.huge -- unknown: never claim the shelf is full (the server decides)
end

-- fix pass B (QA-B bug 8): amounts in words are grouped, "328,195"
function State.groupNumber(n: number): string
	local s = tostring(math.floor(n + 0.5))
	local k = 0
	repeat
		s, k = string.gsub(s, "^(-?%d+)(%d%d%d)", "%1,%2")
	until k == 0
	return s
end

-- M13 B41 (D11): coin amounts in words use the one formatter (UI.shortNumber; required lazily, UI never needs State).
-- A need or a price rounds UP ("Need 1.01K more coins"), never below the real amount.
local function coinWords(n: number): string
	return require(script.Parent:WaitForChild("UI")).shortNumber(n, true)
end

-- M13 B41 (D1): a shop row that needs more Rebirths ("Opens after Rebirth 2"; no number known: FRIENDLY.locked)
function State.lockedWords(n: any): string
	local k = tonumber(n)
	return if k and k >= 1 then "Opens after Rebirth " .. math.floor(k) else FRIENDLY.locked
end

-- "Need 94 more coins, about 3 min" (income known) / "Need 94 more coins. Place buildings to earn"
function State.coinNeedWords(need: number, s: any?): string
	s = s or State.state
	local n = math.max(1, math.ceil(need))
	local rate = type(s) == "table" and type(s.income) == "table" and tonumber(s.income.perMinute) or 0
	if rate and rate > 0 then
		return "Need " .. coinWords(n) .. " more coins, " .. minutesWord(n / rate * 60)
	end
	return "Need " .. coinWords(n) .. " more coins. Place buildings to earn"
end

-- M14 Part 3 C2: "Need 45 more gems from goals" (gems are earned only: goals and Rebirths; short enough for the
-- portrait shop row's reason line, the card says the rest)
function State.gemNeedWords(need: number): string
	local n = math.max(1, math.ceil(need))
	return "Need " .. State.groupNumber(n) .. " more " .. (if n == 1 then "gem" else "gems") .. " from goals"
end

-- a shop row priced in gems (Shop.view: currency = "gems"; every other row is coins)
function State.isGemRow(offer: any): boolean
	return type(offer) == "table" and offer.currency == "gems"
end

function State.stampNeedWords(need: number): string
	local n = math.max(1, math.ceil(need))
	return "Need " .. State.groupNumber(n) .. " more " .. (if n == 1 then "stamp" else "stamps")
end

-- Words for a code. friendly(err) as before, or friendly(err, reply) / friendly(reply): a refusal that carries
-- result.need (not_enough_coins / not_enough_stamps) or result.price (price_changed) names the amount.
function State.friendly(err: any, reply: any?): string
	if type(err) == "table" then
		reply, err = err, err.err
	end
	local result = type(reply) == "table" and type(reply.result) == "table" and reply.result or nil
	if result then
		local need = tonumber(result.need)
		if need and need > 0 and err == "not_enough_coins" then
			return State.coinNeedWords(need)
		elseif need and need > 0 and err == "not_enough_stamps" then
			return State.stampNeedWords(need)
		elseif need and need > 0 and err == "not_enough_gems" then
			return State.gemNeedWords(need)
		elseif err == "locked" and tonumber(result.unlock) then
			return State.lockedWords(result.unlock)
		elseif err == "price_changed" and tonumber(result.price) and result.currency == "gems" then
			return "Price is now " .. State.groupNumber(tonumber(result.price) :: number) .. " gems. Tap Buy again"
		elseif err == "price_changed" and tonumber(result.price) then
			return "Price is now " .. coinWords(tonumber(result.price) :: number) .. ". Tap Buy again"
		end
	end
	return FRIENDLY[if type(err) == "string" then err else ""] or State.FALLBACK_WORDS
end

-- The words to show for a reply, or nil when nothing should be said: a success, or the player's own second tap while
-- the first is still out (State.request's inFlight busy; "Checking..." while that tap is being settled). A server
-- `busy` (save lock held) is NEVER silent: "One moment, saving...".
function State.message(reply: any): string?
	if type(reply) ~= "table" or reply.ok then
		return nil
	end
	if reply.err == "busy" and reply.inFlight then
		return if reply.checking then State.CHECKING_WORDS else nil
	end
	return State.friendly(reply.err, reply)
end

-- true for the server's `busy` (the player's lock is held, nothing was applied); false for the client's own double tap
function State.isServerBusy(reply: any): boolean
	return type(reply) == "table" and reply.ok ~= true and reply.err == "busy" and reply.inFlight ~= true
end

-- Why a greyed button would be refused right now, from what the client already knows: (code?, words?); nil = it would
-- be sent. The words are the same ones a server refusal of that code shows. ctx fields (all optional):
--   state (default State.state); offer: BuyEgg = a state.shop.offers row, BuyLand = {level, price, maxed?};
--   BlueprintPick: cost, have (stamps); ClaimWish: wish (a state wish row, {satisfied}); Hatch: cradle (index);
--   LoadCradle: cradle (index; nil = any), eggs (count waiting); Place: reason (a Footprint / placement code);
--   key: the request key (a tap while that key is "Checking..." says so); pending: another request of this kind is out.
function State.reasonFor(action: string, ctx: any?): (string?, string?)
	local c = if type(ctx) == "table" then ctx else {}
	local s = c.state or State.state
	if type(c.key) == "string" and checkingKeys[c.key] then
		return "checking", State.CHECKING_WORDS
	end
	if c.pending then
		return "one_at_a_time", FRIENDLY.one_at_a_time
	end
	local function coded(code: string): (string, string)
		return code, FRIENDLY[code] or State.FALLBACK_WORDS
	end
	local coins = type(s) == "table" and tonumber(s.coins) or 0
	if action == "BuyEgg" then
		-- same order as the server (Shop.canBuy): stock, allowance, shelf, coins
		local o = c.offer
		if type(o) == "table" and o.state == "locked" then
			return "locked", State.lockedWords(o.unlock) -- M13 B41 (D1): before stock, as Shop.ERRORS
		end
		if type(o) ~= "table" or o.inStock == false then
			return coded("not_in_stock")
		end
		if (tonumber(o.left) or 0) <= 0 then
			return coded("limit_reached")
		end
		if type(s) == "table" and #(s.shelf or {}) >= shelfCap() then
			return coded("shelf_full")
		end
		local price = tonumber(o.price) or 0
		if State.isGemRow(o) then
			-- M14 Part 3 C2: a gem row compares GEMS (the server's order: ... shelf, then not_enough_gems)
			local gems = type(s) == "table" and tonumber(s.gems) or 0
			if (gems or 0) < price then
				return "not_enough_gems", State.gemNeedWords(price - (gems or 0))
			end
			return nil, nil
		end
		if (coins or 0) < price then
			return "not_enough_coins", State.coinNeedWords(price - (coins or 0), s)
		end
		return nil, nil
	elseif action == "BuyDecor" then
		-- M13P2 B51: offer = a state.decorShop row {id, price}; the server's order: known id, then coins
		local o = c.offer
		if type(o) ~= "table" or type(o.price) ~= "number" then
			return coded("bad_id")
		end
		if (coins or 0) < o.price then
			return "not_enough_coins", State.coinNeedWords(o.price - (coins or 0), s)
		end
		return nil, nil
	elseif action == "BuyLand" then
		local o = c.offer
		if type(o) ~= "table" or o.maxed or o.level == nil then
			return coded("max_level")
		end
		local price = tonumber(o.price) or 0
		if (coins or 0) < price then
			return "not_enough_coins", State.coinNeedWords(price - (coins or 0), s)
		end
		return nil, nil
	elseif action == "BlueprintPick" then
		local cost, have = tonumber(c.cost), tonumber(c.have) or 0
		if cost and have < cost then
			return "not_enough_stamps", State.stampNeedWords(cost - have)
		end
		return nil, nil
	elseif action == "ClaimWish" then
		if type(c.wish) ~= "table" then
			return coded("no_wish")
		end
		if c.wish.satisfied == false then
			return coded("not_satisfied")
		end
		return nil, nil
	elseif action == "Hatch" then
		local slot = type(s) == "table" and type(c.cradle) == "number" and s.cradles and s.cradles.slots[c.cradle] or nil
		if type(slot) ~= "table" then
			return coded("no_egg")
		end
		if State.now() < (tonumber(slot.readyAt) or 0) then
			return coded("not_ready")
		end
		return nil, nil
	elseif action == "LoadCradle" then
		if type(s) ~= "table" or type(s.cradles) ~= "table" then
			return nil, nil
		end
		if type(c.cradle) == "number" then
			if c.cradle > (s.cradles.unlocked or 0) then
				return coded("bad_cradle")
			end
			if s.cradles.slots[c.cradle] then
				return coded("cradle_busy")
			end
		else
			local free = false
			for i = 1, s.cradles.unlocked or 0 do
				if not s.cradles.slots[i] then
					free = true
				end
			end
			if not free then
				return coded("cradles_full")
			end
		end
		local eggs = if c.eggs ~= nil then tonumber(c.eggs) else #(s.shelf or {})
		if (eggs or 0) <= 0 then
			return coded("no_eggs")
		end
		return nil, nil
	elseif action == "Place" or action == "Move" then
		if type(c.reason) == "string" then
			return coded(c.reason)
		end
		return nil, nil
	end
	if type(c.code) == "string" then
		return coded(c.code)
	end
	return nil, nil
end

-- helpers over the current state ----------------------------------------------------------------
-- Shared.Footprint (worker 07; docs/FREEBUILD_PASS.md section 2), looked up lazily so State never waits for it.
-- Without it every helper below falls back to the contract's own formulas (pose = cx or x + 0.5, ...).
local footprintMod: any = nil
local footprintWarned = false
function State.footprint(): any
	if footprintMod then
		return footprintMod
	end
	local sh = HAC:FindFirstChild("Shared")
	local m = sh and sh:FindFirstChild("Footprint")
	if m and m:IsA("ModuleScript") then
		local ok, mod = pcall(require, m)
		if ok and type(mod) == "table" then
			footprintMod = mod
			return mod
		end
		if not footprintWarned then
			footprintWarned = true
			warn("[HAC] State: Shared.Footprint failed to load: " .. tostring(mod))
		end
	end
	return nil
end

-- (cx, cz, rot) of a saved item: free pose when present, else the cell centre and r * 90 (old saves load as placed)
function State.poseOf(item: any): (number?, number?, number?)
	if type(item) ~= "table" then
		return nil, nil, nil
	end
	local F = State.footprint()
	if F and type(F.pose) == "function" then
		local ok, cx, cz, rot = pcall(F.pose, item)
		if ok and type(cx) == "number" and type(cz) == "number" and type(rot) == "number" then
			return cx, cz, rot
		end
	end
	local x, z = tonumber(item.x) or 0, tonumber(item.z) or 0
	return tonumber(item.cx) or x + 0.5, tonumber(item.cz) or z + 0.5, tonumber(item.rot) or ((tonumber(item.r) or 0) % 4) * 90
end

-- exact-pose match (Footprint.same; else centre within 1e-4 cell)
function State.samePose(item: any, cx: number, cz: number): boolean
	if type(item) ~= "table" or type(cx) ~= "number" or type(cz) ~= "number" then
		return false
	end
	local F = State.footprint()
	if F and type(F.same) == "function" then
		local ok, same = pcall(F.same, item, cx, cz)
		if ok then
			return same == true
		end
	end
	local px, pz = State.poseOf(item)
	return px ~= nil and math.abs(px - cx) < 1e-4 and math.abs((pz :: number) - cz) < 1e-4
end

-- the building / decor whose centre is exactly (cx, cz): ("building" | "decor", item, index) or nil
function State.itemAt(cx: number, cz: number, s: any?): (string?, any, number?)
	s = s or State.state
	if not s then
		return nil
	end
	for i, it in s.items or {} do
		if State.samePose(it, cx, cz) then
			return "building", it, i
		end
	end
	for i, d in s.decor or {} do
		if State.samePose(d, cx, cz) then
			return "decor", d, i
		end
	end
	return nil
end

-- the item whose centre is nearest (cx, cz) within maxDist cells (default 0.5): (kind, item, index, distance)
function State.itemNear(cx: number, cz: number, maxDist: number?, s: any?): (string?, any, number?, number?)
	s = s or State.state
	if not s or type(cx) ~= "number" or type(cz) ~= "number" then
		return nil
	end
	local best, bk, bi, bt = maxDist or 0.5, nil, nil, nil
	for _, kind in { "building", "decor" } do
		for i, it in (if kind == "building" then s.items else s.decor) or {} do
			local px, pz = State.poseOf(it)
			if px then
				local dist = math.sqrt((px - cx) ^ 2 + ((pz :: number) - cz) ^ 2)
				if dist <= best then
					best, bk, bi, bt = dist, kind, i, it
				end
			end
		end
	end
	if bk then
		return bk, bt, bi, best
	end
	return nil
end

-- every item whose legacy cell (x, z) is this cell (several can share one now): { {kind, item, index} }
function State.itemsInCell(x: number, z: number, s: any?): { any }
	s = s or State.state
	local out = {}
	if not s then
		return out
	end
	for i, it in s.items or {} do
		if it.x == x and it.z == z then
			table.insert(out, { kind = "building", item = it, index = i })
		end
	end
	for i, d in s.decor or {} do
		if d.x == x and d.z == z then
			table.insert(out, { kind = "decor", item = d, index = i })
		end
	end
	return out
end

-- OLD helper (legacy integer cell): the item whose saved cell is (x, z). Kept for old callers; with free placement
-- several items can share a cell, so the one sitting on the cell centre wins, else the first. New code: itemAt / poseOf.
function State.occupant(x: number, z: number, s: any?): (string?, any)
	s = s or State.state
	if s and type(x) == "number" and type(z) == "number" then
		local kind, item, i = State.itemAt(x + 0.5, z + 0.5, s)
		if kind and item.x == x and item.z == z then
			return kind, item, i
		end
	end
	return State.occupantAny(x, z, s)
end

function State.occupantAny(x: number, z: number, s: any?): (string?, any)
	s = s or State.state
	if not s then
		return nil
	end
	for i, it in s.items do
		if it.x == x and it.z == z then
			return "building", it, i
		end
	end
	for i, d in s.decor or {} do
		if d.x == x and d.z == z then
			return "decor", d, i
		end
	end
	return nil
end

-- City Level view over state.city (docs/THEMES_PASS.md section 6; T3 owns the server shape, see docs/CITY_LEVEL.md).
-- Every field is guarded: a state without `city` reads as level 1 with no progress (known = false).
-- Returns {level, xp, into, need, frac, maxed, known}: `into`/`need` = progress inside this level when the server
-- sends the level's start and the next level's XP (else total XP against the next threshold).
local function n(v: any): number?
	local x = tonumber(v)
	return if x and x == x then x else nil
end
function State.cityLevel(s: any?): any
	s = s or State.state
	local c = type(s) == "table" and s.city or nil
	if type(c) ~= "table" then
		return { level = 1, xp = 0, into = 0, need = 0, frac = 0, maxed = false, known = false }
	end
	local level = math.max(1, math.floor(n(c.level) or 1))
	local xp = n(c.xp) or 0
	local into, need, maxed
	if n(c.xpThis) ~= nil or n(c.xpNext) ~= nil then
		-- T3's shape (Rules.publicState via CityLevel.progress): xpThis = XP inside this level, xpNext = XP this level
		-- needs (0 at the top), nextLevel = nil at the top
		into, need = n(c.xpThis) or 0, n(c.xpNext) or 0
		maxed = c.nextLevel == nil and need <= 0
	else
		local start = n(c.levelXp or c.levelStartXp or c.thisLevelXp or c.prevXp)
		local nextXp = n(c.nextXp or c.nextLevelXp or c.xpForNext or c.next)
		maxed = c.maxed == true or c.max == true or c.isMax == true or (n(c.maxLevel) ~= nil and level >= (n(c.maxLevel) :: number))
		into, need = xp, nextXp or 0
		if start and nextXp then
			into, need = xp - start, nextXp - start
		end
	end
	local frac = n(c.progress)
	if not frac then
		frac = if need > 0 then into / need else (if maxed then 1 else 0)
	end
	return {
		level = level,
		xp = xp,
		into = math.max(0, math.floor(into)),
		need = math.max(0, math.floor(need)),
		frac = math.clamp(frac, 0, 1),
		maxed = maxed and true or false,
		known = true,
	}
end

-- The City Level that unlocks `id` (e.g. "cradle_3"), from state.city.unlocks = {{level, id, reached}}; nil if unknown.
function State.unlockLevel(id: string, s: any?): number?
	s = s or State.state
	local c = type(s) == "table" and s.city or nil
	for _, u in (type(c) == "table" and type(c.unlocks) == "table" and c.unlocks) or {} do
		if type(u) == "table" and u.id == id then
			return n(u.level)
		end
	end
	return nil
end

function State.cradleStatus(i: number, s: any?): (string, any)
	s = s or State.state
	if not s then
		return "none", nil
	end
	if i > s.cradles.unlocked then
		return "locked", nil
	end
	local slot = s.cradles.slots[i]
	if not slot then
		return "empty", nil
	end
	if State.now() >= slot.readyAt then
		return "ready", slot
	end
	return "warming", slot
end

return State
