--!nonstrict
-- QA_M13_Autopilot (M13 B42, lane m13_qa; ruling R13-8): the owner's "unassisted hour" driver. Studio Play only.
-- Report: docs/m13/B42_hour_harness.md. Never edits source or the place, never calls HAC_Debug from the client, never
-- grants, never touches the clock. The client part plays through LocalPlayer.HAC_ClientDebug commands that run the
-- buttons' own functions, so every request travels through the game's Request remote (session log source = "remote").
--
-- HOW TO RUN (loadstring is off in a Play client, so the file text is pasted into execute_luau; one call each):
--   1. Server call: `_G.HAC_QA_M13_OPTS = { resetLog = true }` + this file. Resets the session log (a read command, not
--      tagged) and starts the rebirth stand-in (contract D2): once a second, coins >= Tuning.REBIRTH_FEES[rebirths + 1]
--      -> HAC_Debug "rebirth" (the only debug command of the run). Without REBIRTH_FEES it notes `no_rebirth_fees` and
--      never calls rebirth. Returns at once.
--   2. Client call: `_G.HAC_QA_M13_OPTS = { pace = 4, minutes = 60, seed = 1 }` + this file. Starts the driver in a
--      task.spawn and returns at once. Stop early: `_G.HAC_QA_M13.stop = true` (client). Progress: `_G.HAC_QA_M13.peek()`.
--   3. Dump (both sides, same tag): client `return _G.HAC_QA_M13.dump("<tag>")`, server
--      `_G.HAC_QA_M13S.stop = true return _G.HAC_QA_M13S.dump("<tag>")`. Each prints JSON in numbered lines
--      `HACQA|<tag>|<stream>|i/n|<chunk>~`; Studio writes print output to its log file, and
--      `python tools/m13_hour_report.py collect <tag> <outdir>` rebuilds the files from it (no copy through the bridge).
--
-- One tick = the first of these that applies (each UI click is one action, followed by `pace` seconds):
--   card open -> its Place (close + Placement.begin, the card's placeNow); ghost out -> aim (next to a liked neighbour
--   when one fits) + Place; a. hatch a ready nest, wait for the card (never skipped); b. a stored building and a free
--   cell -> Inventory, pick (Placement.begin); Build view with nothing to place -> Done; c. shelf egg + empty nest ->
--   Inventory, Eggs-tab row (Hud.warm, server picks the nest); d. Goals, Claim; f (before e since B42 round 2). 8 or
--   fewer free cells and land affordable -> Expand dialog, Buy; e. shop trip (Visit list -> Shop or Santa, vendor
--   panel, Buy while the buyer rule finds a row, Visit -> Home); g. idle for `pace`.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local RS = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")
assert(game.PlaceId == 0, "wrong place")
assert(RunService:IsStudio() and RunService:IsRunning(), "Studio Play only")
local OPTS = _G.HAC_QA_M13_OPTS or {}
_G.HAC_QA_M13_OPTS = nil

local BUYER_RULE = "buy the highest-priced row that is not locked, in stock (left > 0) and affordable now with room on the shelf; never a locked row; otherwise buy nothing"
local function now(): number
	return workspace:GetServerTimeNow()
end

-- print `text` as numbered lines (a log line holds about 1,000 characters); `~` ends each chunk so a trailing space
-- survives. Bytes, not characters: tools/m13_hour_report.py joins the bytes before decoding.
local CHUNK = 800
local function emit(run: string, stream: string, text: string): number
	local n = math.max(1, math.ceil(#text / CHUNK))
	for i = 1, n do
		print(string.format("HACQA|%s|%s|%d/%d|%s~", run, stream, i, n, string.sub(text, (i - 1) * CHUNK + 1, i * CHUNK)))
		if i % 40 == 0 then
			task.wait()
		end
	end
	return n
end
local function json(v: any): string
	local ok, s = pcall(HttpService.JSONEncode, HttpService, v)
	return if ok then s else HttpService:JSONEncode({ jsonError = tostring(s) })
end

-- SERVER: rebirth stand-in + dump ---------------------------------------------------------------------------------------
if RunService:IsServer() then
	local D = game:GetService("ServerStorage"):WaitForChild("HAC_Debug")
	local old = _G.HAC_QA_M13S
	if old then
		old.stop = true
	end
	local okT, Tuning = pcall(require, RS.HAC.Shared.Tuning)
	local S: any = { stop = false, startWall = now(), notes = {}, fees = if okT and type(Tuning.REBIRTH_FEES) == "table" then Tuning.REBIRTH_FEES else nil }
	_G.HAC_QA_M13S = S
	local function note(kind: string, f: any?)
		local row = f or {}
		row.kind, row.wall = kind, now()
		row.t = math.floor((row.wall - S.startWall) * 100 + 0.5) / 100
		table.insert(S.notes, row)
	end
	if OPTS.resetLog ~= false then
		D:Invoke("sessionLog", nil, "reset")
		note("log_reset")
	end
	if not S.fees then
		note("no_rebirth_fees") -- B40's Tuning.REBIRTH_FEES not in this tree: the watcher never calls rebirth
	end
	task.spawn(function()
		while not S.stop do
			task.wait(1)
			local p = Players:GetPlayers()[1]
			if S.fees and p then
				local ok, pr = pcall(D.Invoke, D, "getProfile", p) -- a read: not tagged in the session log
				local n = ok and type(pr) == "table" and (tonumber(pr.rebirths) or 0) or nil
				local fee = n and S.fees[n + 1]
				if type(fee) == "number" and (tonumber(pr.coins) or 0) >= fee then
					note("rebirth_ready", { rebirths = n, fee = fee, coins = pr.coins })
					local ok2, r = pcall(D.Invoke, D, "rebirth", p)
					local good = ok2 and type(r) == "table" and r.ok == true
					note("rebirth", { ok = good, err = if good then nil else tostring(if ok2 and type(r) == "table" then r.err else r), rebirths = if type(r) == "table" then r.rebirths else nil })
					if not good then
						task.wait(10) -- a refusal is noted, not hammered
					end
				end
			end
		end
	end)
	function S.dump(run: string): any
		local lines = 0
		local sum = D:Invoke("sessionLog", nil, "summary")
		lines += emit(run, "summary", json(sum))
		local from, page = 1, 1
		repeat
			local r = D:Invoke("sessionLog", nil, "csv", from)
			lines += emit(run, "csv" .. page, json(if type(r) == "table" then r.csv else ""))
			from += 1000
			page += 1
		until type(r) ~= "table" or from > (r.total or 0)
		local p = Players:GetPlayers()[1]
		local prof = p and D:Invoke("getProfile", p)
		local enc = json(prof)
		if string.find(enc, "jsonError", 1, true) and type(prof) == "table" then
			local stored = 0
			for _, v in prof.storage or {} do
				stored += tonumber(v) or 0
			end
			enc = json({ coins = prof.coins, lifetimeCoins = prof.lifetimeCoins, rebirths = prof.rebirths or 0, land = prof.land, city = prof.city,
				unlocked = prof.cradles and prof.cradles.unlocked, shelf = #(prof.shelf or {}), stored = stored, placed = #((prof.plot and prof.plot.items) or {}) })
		end
		lines += emit(run, "profile", enc)
		lines += emit(run, "rebirths", json({ fees = S.fees or false, startWall = S.startWall, notes = S.notes }))
		return { lines = lines, rows = type(sum) == "table" and sum.rows or false, debugUsed = type(sum) == "table" and sum.debugUsed or false,
			hookRequests = type(sum) == "table" and sum.hookRequests or false, offsetSeen = type(sum) == "table" and sum.offsetSeen or false }
	end
	return { started = true, fees = S.fees or "absent", notes = #S.notes }
end

-- CLIENT: the driver -----------------------------------------------------------------------------------------------
local H = Players.LocalPlayer:WaitForChild("HAC_ClientDebug", 30)
assert(H, "no HAC_ClientDebug")
local Shared = RS:WaitForChild("HAC"):WaitForChild("Shared")
local Buildings = require(Shared:WaitForChild("Buildings")) -- data only (a module copy is fine for reading the catalogue)
local Config = require(Shared:WaitForChild("Config"))
local LIKES = { Home = { Green = true, Shop = true }, Green = { Home = true }, Shop = { Home = true } } -- the brief's rule
local old = _G.HAC_QA_M13
if old then
	old.stop = true
end
local pace = math.max(0.5, tonumber(OPTS.pace) or 4)
local minutes = tonumber(OPTS.minutes) or 60
local seed = math.floor(tonumber(OPTS.seed) or 1)
local rng = Random.new(seed) -- only breaks ties between equally liked cells
local R: any = { stop = false, running = true, pace = pace, minutes = minutes, seed = seed, rule = BUYER_RULE,
	startWall = now(), actions = {}, ticks = {}, counts = {}, errors = {} }
_G.HAC_QA_M13 = R

local function t(): number
	return math.floor((now() - R.startWall) * 100 + 0.5) / 100
end
local function call(cmd: string, ...): any
	R.counts[cmd] = (R.counts[cmd] or 0) + 1
	local ok, r = pcall(H.Invoke, H, cmd, ...)
	if not ok then
		table.insert(R.errors, { t = t(), cmd = cmd, err = tostring(r) })
		return nil
	end
	return r
end
local function okErr(r: any): (boolean, any)
	if type(r) == "table" and r.ok ~= nil then
		return r.ok == true, r.err
	end
	return r ~= nil and r ~= false, nil
end
-- one recorded UI action: its calls (fn) run, the result is logged with the real time, then `pace` seconds pass
local function action(what: string, fn: () -> any, extra: any?): any
	local t0, w0 = t(), now()
	local r = fn()
	local ok, err = okErr(r)
	local row = { t = t0, wall = w0, what = what, ok = ok, err = if err ~= nil then tostring(err) else nil }
	for k, v in extra or {} do
		row[k] = v
	end
	table.insert(R.actions, row)
	task.wait(pace)
	return r
end
local function act(what: string, cmd: string, a: any?, b: any?, c: any?): any
	return action(what, function()
		return call(cmd, a, b, c)
	end)
end

-- reading the state (a copy of State.state from the hook) ------------------------------------------------------------
local function posOf(it: any): (number?, number?)
	local cx = tonumber(it.cx) or (tonumber(it.x) and it.x + 0.5)
	local cz = tonumber(it.cz) or (tonumber(it.z) and it.z + 0.5)
	return cx, cz
end
local function nests(s: any): ({ number }, number, number)
	local ready, warming, empty = {}, 0, 0
	local tn = now()
	for i = 1, (s.cradles and s.cradles.unlocked) or 0 do
		local slot = s.cradles.slots[i]
		if type(slot) == "table" then
			if tn >= (tonumber(slot.readyAt) or math.huge) + 0.3 then
				table.insert(ready, i)
			else
				warming += 1
			end
		else
			empty += 1
		end
	end
	return ready, warming, empty
end
local function stored(s: any): { string }
	local out = {}
	for k, v in (type(s.storage) == "table" and s.storage) or {} do
		if type(k) == "string" and (tonumber(v) or 0) > 0 and Buildings.byId[k] then
			table.insert(out, k)
		elseif type(v) == "table" and type(v.id) == "string" and Buildings.byId[v.id] and (tonumber(v.count) or 1) > 0 then
			table.insert(out, v.id)
		end
	end
	table.sort(out)
	return out
end
local function goals(s: any): (any, number)
	local claim, open = nil, 0
	for fam, slot in (type(s.wishes) == "table" and s.wishes) or {} do
		for _, w in (type(slot) == "table" and slot.list) or {} do
			open += 1
			if w.satisfied and not claim then
				claim = { fam = fam, uid = w.uid }
			end
		end
	end
	return claim, open
end
local function bestOffer(s: any): any
	if #(s.shelf or {}) >= (tonumber(Config.SHELF_CAP) or 6) then
		return nil
	end
	local coins, best = tonumber(s.coins) or 0, nil
	for _, o in (s.shop and s.shop.offers) or {} do
		local left = tonumber(if o.left ~= nil then o.left else o.stock) or 0
		-- M14 P3 S2: gem rows (Void, Christmas; o.currency == "gems") are skipped: this autopilot spends coins, and its
		-- shopBuy hook sends only `price`, which the server refuses for a gem row (price_changed, nothing charged)
		local price = if o.currency == "gems" then nil else tonumber(o.price)
		if type(o.vendor) == "string" and o.state ~= "locked" and o.inStock ~= false and left > 0 and price and price <= coins then
			if not best or price > best.price then
				best = o
			end
		end
	end
	return best
end
local function freeCells(s: any): { { number } }
	local b = s.land and s.land.bounds
	if type(b) ~= "table" then
		return {}
	end
	local occ = {}
	for _, list in { s.items or {}, s.decor or {} } do
		for _, it in list do
			local cx, cz = posOf(it)
			if cx and cz then
				occ[math.floor(cx) .. "," .. math.floor(cz)] = true
			end
		end
	end
	local free = {}
	for x = b.x0, b.x1 do
		for z = b.z0, b.z1 do
			if not occ[x .. "," .. z] then
				table.insert(free, { x + 0.5, z + 0.5 })
			end
		end
	end
	return free
end
local function bookPick(s: any): boolean
	for _, bk in (type(s.books) == "table" and s.books) or {} do
		local c = type(bk) == "table" and bk.cheapestMissing
		if type(c) == "table" and not bk.retired and (tonumber(bk.stamps) or 0) >= (tonumber(c.cost) or math.huge) then
			return true
		end
	end
	return false
end

-- placing: aim next to the most liked neighbours (orthogonal, centre distance 1 <= Joy.NEIGHBOR_DIST 1.125), else the
-- game's suggested ghost pose, else the first free cell that fits; then Place (Placement.confirm, the Place button)
local function aimAndPlace(s: any, pk: any)
	local g = pk.ghost
	local fam = Buildings.byId[g.id] and Buildings.byId[g.id].family
	local likes = LIKES[fam or ""] or {}
	local free = freeCells(s)
	local scored = {}
	for _, c in free do
		local score = 0
		for _, it in s.items or {} do
			local nb = Buildings.byId[it.id]
			local cx, cz = posOf(it)
			if nb and nb.decor ~= true and likes[nb.family] and cx and cz and (cx - c[1]) ^ 2 + (cz - c[2]) ^ 2 <= 1.125 ^ 2 then
				score += 1
			end
		end
		if score > 0 then
			table.insert(scored, { c[1], c[2], score, rng:NextNumber() })
		end
	end
	table.sort(scored, function(p, q)
		if p[3] ~= q[3] then
			return p[3] > q[3]
		end
		return p[4] < q[4]
	end)
	local chosen, tries, how = nil, 0, "none"
	local r = action("aim", function()
		local function try(cx: number, cz: number): boolean
			tries += 1
			call("moveToPose", cx, cz)
			local p2 = call("qaPeek")
			return type(p2) == "table" and type(p2.ghost) == "table" and p2.ghost.valid == true
		end
		for i = 1, math.min(#scored, 6) do
			if try(scored[i][1], scored[i][2]) then
				chosen, how = scored[i], "liked"
				return true
			end
		end
		if g.valid and try(g.cx, g.cz) then
			chosen, how = { g.cx, g.cz, 0 }, "suggested"
			return true
		end
		for i = 1, math.min(#free, 12) do
			if try(free[i][1], free[i][2]) then
				chosen, how = { free[i][1], free[i][2], 0 }, "free"
				return true
			end
		end
		return false
	end)
	local last = R.actions[#R.actions]
	last.id, last.tries, last.how = g.id, tries, how
	last.cx, last.cz, last.likes = chosen and chosen[1], chosen and chosen[2], chosen and chosen[3]
	if r then
		act("Place", "confirm")
	else
		act("cancel ghost", "cancelPlace")
		R.noFitAt = t()
	end
end

-- the shop trip (buyer rule above); Visit list -> Shop / Santa, the vendor's panel, Buy, ..., Visit list -> Home
local function shopTrip()
	local where, vendor = nil, nil
	for _ = 1, 12 do
		if R.stop then
			break
		end
		local s = call("state")
		local o = type(s) == "table" and bestOffer(s) or nil
		if not o then
			break
		end
		local w = if o.vendor == "santa" then "santa" else "shop"
		if w ~= where then
			if vendor then
				act("close shop", "closeShop")
				vendor = nil
			end
			act("Visit", "visitPreview", 0) -- 0 fake rows: the real Visit list
			local ok = okErr(act("Visit " .. w, "visit", w))
			if not ok then
				break
			end
			where = w
		end
		if vendor ~= o.vendor then
			if vendor then
				act("close shop", "closeShop")
			end
			act("talk to " .. o.vendor, "openShop", nil, o.vendor)
			vendor = o.vendor
		end
		local before = tonumber(s.coins) or 0
		local ok = okErr(act("Buy " .. o.key, "shopBuy", o.key))
		R.actions[#R.actions].price, R.actions[#R.actions].coins = o.price, before
		if not ok then
			break
		end
	end
	if vendor then
		act("close shop", "closeShop")
	end
	if where then
		act("Visit", "visitPreview", 0)
		act("Visit home", "visit", "home")
	end
end

local function tick()
	local s = call("state")
	local pk = call("qaPeek")
	if type(s) ~= "table" or type(pk) ~= "table" then
		task.wait(pace)
		return
	end
	local ready, warming, empty = nests(s)
	local store = stored(s)
	local claim, open = goals(s)
	local best = bestOffer(s)
	local free = freeCells(s)
	local ln = s.land and s.land.next
	local landPrice = type(ln) == "table" and tonumber(ln.price) or nil
	local coins = tonumber(s.coins) or 0
	local tk = {
		t = t(), wall = now(), coins = coins, lifetime = s.lifetimeCoins, ready = #ready, warming = warming, empty = empty,
		unlocked = s.cradles and s.cradles.unlocked, shelf = #(s.shelf or {}), stored = #store, claim = claim ~= nil, goals = open,
		best = best and best.key or false, land = landPrice or false, landAfford = landPrice ~= nil and coins >= landPrice,
		book = bookPick(s), free = #free, level = s.city and s.city.level or false, rebirths = s.rebirths or 0,
		tutorial = s.tutorial and (if s.tutorial.done then "done" else s.tutorial.step) or false, did = "idle",
	}
	table.insert(R.ticks, tk)
	-- M15 (W8): placing no longer opens the overhead view; "building" is Placement.session (placeInfo), plotView is
	-- only the opt-in Top view. Without this the autopilot never pressed Done and the HUD stayed collapsed.
	local pi = if pk.placing then nil else call("placeInfo")
	local plot = (pk.plotView or (type(pi) == "table" and pi.session == true)) and not pk.placing
	if pk.revealOpen then
		tk.did = "cardPlace"
		action("card Place", function()
			call("close")
			call("aim", "top", true) -- M15 (W8, RV5 F8): the Top view: no refusal away from home, the chosen pose holds
			return call("beginPlace", pk.revealId)
		end, { id = pk.revealId })
	elseif pk.placing and type(pk.ghost) == "table" then
		tk.did = "place"
		aimAndPlace(s, pk)
	elseif pk.modal then
		tk.did = "closeDialog"
		act("close dialog", "close")
	elseif #store > 0 and #free > 0 and plot then
		tk.did = "pick" -- still in the Build view: keep placing from the Inventory
		act("Inventory", "openInventory", "buildings")
		action("pick " .. store[1], function()
			call("close")
			call("aim", "top", true) -- M15 (W8, RV5 F8): the Top view: no refusal away from home, the chosen pose holds
			return call("beginPlace", store[1])
		end)
	elseif plot then
		tk.did = "done"
		act("Done", "donePlace")
	elseif #ready > 0 then
		tk.did = "hatch"
		local before = pk.revealsShown or 0
		local r = act("Hatch nest " .. ready[1], "hatch", ready[1])
		local waited = 0
		if okErr(r) then
			while waited < 30 and not R.stop do -- the sequence plays to its card; nothing skips it
				local p2 = call("qaPeek")
				if type(p2) == "table" and (p2.revealOpen or (p2.revealsShown or 0) > before) then
					break
				end
				task.wait(0.25)
				waited += 0.25
			end
		end
		R.actions[#R.actions].waitCard = waited
	elseif #store > 0 and #free > 0 then
		tk.did = "pick"
		act("Inventory", "openInventory", "buildings")
		action("pick " .. store[1], function()
			call("close")
			call("aim", "top", true) -- M15 (W8, RV5 F8): the Top view: no refusal away from home, the chosen pose holds
			return call("beginPlace", store[1])
		end)
	elseif #(s.shelf or {}) > 0 and empty > 0 then
		tk.did = "load"
		act("Inventory", "openInventory", "eggs")
		act("egg row " .. tostring(s.shelf[1].eggType), "warmEgg", s.shelf[1].eggType)
		local p2 = call("qaPeek")
		if type(p2) == "table" and p2.modal then
			act("close", "close")
		end
	elseif claim then
		tk.did = "claim"
		act("Goals", "openGoals", claim.fam)
		act("Claim", "claimGoal", claim.fam, claim.uid)
		act("close", "close")
	elseif #free <= 8 and tk.landAfford then
		-- B42 round 2 fix: land before shopping (with shopping first an always-affordable row kept land from ever
		-- being bought: main hour run, plot full at ~41 min with land affordable since ~33 min)
		tk.did = "land"
		act("Expand", "landConfirm")
		act("Buy land", "landBuy")
		local p2 = call("qaPeek")
		if type(p2) == "table" and p2.modal then
			act("close", "close")
		end
	elseif best then
		tk.did = "shop"
		shopTrip()
	else
		task.wait(pace)
	end
end

task.spawn(function()
	local endAt = R.startWall + minutes * 60
	while not R.stop and now() < endAt do
		local ok, err = pcall(tick)
		if not ok then
			table.insert(R.errors, { t = t(), err = tostring(err) })
			task.wait(pace)
		end
	end
	R.running, R.endT = false, t()
end)

function R.peek(): any
	local did = {}
	for _, k in R.ticks do
		did[k.did] = (did[k.did] or 0) + 1
	end
	local last = R.actions[#R.actions]
	return { running = R.running, t = t(), actions = #R.actions, ticks = #R.ticks, did = did, errors = #R.errors,
		last = last and (last.what .. " " .. tostring(last.ok) .. " " .. tostring(last.err)) or false, counts = R.counts }
end
function R.dump(run: string): number
	return emit(run, "autopilot", json({ pace = R.pace, minutes = R.minutes, seed = R.seed, rule = R.rule, startWall = R.startWall,
		endT = R.endT or t(), running = R.running, counts = R.counts, errors = R.errors, noFitAt = R.noFitAt or false,
		actions = R.actions, ticks = R.ticks }))
end
return { started = true, pace = pace, minutes = minutes, seed = seed, rule = BUYER_RULE }
