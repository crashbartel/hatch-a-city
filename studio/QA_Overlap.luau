-- QA simultaneous hatches (W5, egg pass). Studio Play, SERVER context, one player. Studio-only.
--   local QA = require(game.ServerStorage.HAC_Recipes.QA_Overlap)
--   print(QA())                                   -- prepare three ready eggs, hatch all three in one frame, check
--   print(QA({ prepareOnly = true }))             -- only make three eggs ready (then tap them on the client)
--   print(QA({ force = "rainbow_fountain" }))     -- + Studio-only fixture: the next matching hatch is that building
--   print(QA.verify())                            -- after client taps: no cradle stuck, exactly the grants expected
--   print(QA.CLIENT_SNIPPET)                      -- paste into a CLIENT execute_luau (tap all three / reduced motion)
--
-- Prepare: loadFixture maple_lane (Studio-only fixture: 3 cradles), grant one sprout + cozy + market egg (grant),
-- LoadCradle 1..3 (server Requests), advanceClock +1805 s (SIMULATED) so all three are Ready.
-- Same frame: three task.spawn'ed server Requests (Game.request) Hatch {cradle = 1, 2, 3}. The server gate gives them
-- slots +0 / +0.08 / +0.16 s (one action per 0.08 s per player is unchanged); all three must be granted once.
local Lib = require(script.Parent.QA_Lib)

local QA = {}
-- What verify() compares against. Kept as a JSON attribute on ServerStorage because every execute_luau call may get
-- its own require cache (a module-level variable would not survive until QA.verify()).
local ATTR = "HAC_QA_Overlap"
local expected: any = nil
local function saveExpected(e: any)
	expected = e
	game:GetService("ServerStorage"):SetAttribute(ATTR, Lib.json(e))
end
local function loadExpected(): any
	if expected then
		return expected
	end
	local raw = game:GetService("ServerStorage"):GetAttribute(ATTR)
	if type(raw) == "string" then
		local ok, e = pcall(function()
			return game:GetService("HttpService"):JSONDecode(raw)
		end)
		if ok then
			expected = e
		end
	end
	return expected
end

local function prepare(L: any, force: string?): { [number]: string }
	L:section("O1 prepare three ready eggs (Studio-only fixture + grant + SIMULATED clock)")
	L:dbg("loadFixture", "maple_lane")
	L:dbg("grant", { shelf = { "sprout", "cozy", "market" } })
	local uids: { [number]: string } = {}
	local order = { "sprout", "cozy", "market" }
	for i, eggType in order do
		for _, e in L:profile().shelf do
			if e.eggType == eggType then
				uids[i] = e.eggUid
				break
			end
		end
		local r = L:req("LoadCradle", { cradle = i, eggUid = uids[i] })
		L:check(`O1 {eggType} egg in cradle {i}`, r.ok, r.err)
	end
	L:dbg("advanceClock", 1805)
	local p = L:profile()
	local now = Lib.now()
	local ready = 0
	for i = 1, 3 do
		local s = p.cradles.slots[i]
		if s and s.readyAt <= now then
			ready += 1
		end
	end
	L:check("O1 three eggs Ready", ready == 3, ready)
	if force then
		local res = L:dbg("forceNextRoll", force)
		L:check(`O1 Studio-only fixture: next matching hatch forced to {force}`, res and res.ok, res and res.err)
	end
	saveExpected({ uids = uids, storage = Lib.storageTotal(p), log = Lib.count(p.hatchLog), force = force })
	return uids
end

local function cradleAttrs(L: any): string
	local plot = L:plot()
	local out = {}
	for i = 1, 3 do
		local c = plot and plot:FindFirstChild("Cradles") and plot.Cradles:FindFirstChild("Cradle" .. i)
		table.insert(out, `Cradle{i} EggUid="{c and c:GetAttribute("EggUid")}" Unlocked={c and c:GetAttribute("Unlocked")}`)
	end
	return table.concat(out, "; ")
end

-- shared end-state check (server truth + the replicated cradle attributes clients draw from)
local function checkEnd(L: any, grantsExpected: number)
	local p = L:profile()
	local empty = 0
	for i = 1, 3 do
		if p.cradles.slots[i] == false then
			empty += 1
		end
	end
	L:check("no cradle left stuck: all three profile slots empty", empty == 3, empty)
	local plot = L:plot()
	local attrsClear = true
	for i = 1, 3 do
		local c = plot and plot:FindFirstChild("Cradles") and plot.Cradles:FindFirstChild("Cradle" .. i)
		attrsClear = attrsClear and c ~= nil and c:GetAttribute("EggUid") == ""
	end
	L:check("no cradle left stuck: Cradle1..3 EggUid attributes cleared", attrsClear, cradleAttrs(L))
	L:check(`exactly {grantsExpected} buildings granted`, Lib.storageTotal(p) == expected.storage + grantsExpected,
		Lib.storageTotal(p) - expected.storage)
	L:check(`exactly {grantsExpected} new hatchLog entries`, Lib.count(p.hatchLog) == expected.log + grantsExpected,
		Lib.count(p.hatchLog) - expected.log)
end

local function run(_self: any, opts: any?): string
	local o = opts or {}
	local L = Lib.new("QA_Overlap")
	local uids = prepare(L, o.force)
	if o.prepareOnly then
		L:line("")
		L:line("prepareOnly: three Ready eggs are waiting. Use QA.CLIENT_SNIPPET (client) to tap all three, then QA.verify().")
		return L:text()
	end

	L:section("O2 three Hatch requests in ONE frame (task.spawn x3, server Request)")
	local results = {}
	local t0 = os.clock()
	for i = 1, 3 do
		task.spawn(function()
			local s = os.clock()
			local reply = L.hook:Invoke("request", L.player, "Hatch", { cradle = i, eggUid = uids[i] })
			results[i] = { reply = reply, startMs = (s - t0) * 1000, doneMs = (os.clock() - t0) * 1000 }
		end)
	end
	local waited = 0
	while (not results[1] or not results[2] or not results[3]) and waited < 3 do
		waited += task.wait(0.05)
	end
	local allOk, distinct, seen = true, true, {}
	for i = 1, 3 do
		local x = results[i]
		local r = x and x.reply
		local res = r and r.result
		L:line(string.format("  cradle %d: sent +%.1f ms, answered +%.1f ms -> ok=%s err=%s building=%s rarity=%s repeat=%s%s", i,
			x and x.startMs or -1, x and x.doneMs or -1, tostring(r and r.ok), tostring(r and r.err),
			tostring(res and res.buildingId), tostring(res and res.rarity), tostring(res and res["repeat"]),
			if res and res.studioFixture then " [Studio-only fixture]" else ""))
		allOk = allOk and r and r.ok and res["repeat"] == false
		local uid = res and res.eggUid
		distinct = distinct and uid ~= nil and not seen[uid]
		if uid then
			seen[uid] = true
		end
	end
	L:check("O2 all three answered ok, none a repeat, no too_fast", allOk)
	L:check("O2 three different eggs hatched", distinct)
	L:check("O2 answers spaced by the gate (3rd answered after >= 0.15 s, within 1 s)",
		results[3] and results[3].doneMs >= 150 and results[3].doneMs <= 1000, results[3] and results[3].doneMs)
	if expected.force then
		local hit = false
		for i = 1, 3 do
			local res = results[i] and results[i].reply and results[i].reply.result
			hit = hit or (res and res.buildingId == expected.force and res.studioFixture == "forceNextRoll")
		end
		L:check(`O2 Studio-only fixture: {expected.force} came out of its family egg`, hit)
	end
	checkEnd(L, 3)

	L:section("O3 the same triple tap again (retries / impatient taps): repeats only")
	-- integration fix: O2's three slots end at +0.16 s; firing O3 at once put its 3rd request 0.22 s ahead (> the 0.2 s
	-- queue) -> too_fast. Real clients retry that once after 0.15 s; this server-side recipe lets the window drain.
	task.wait(0.3)
	local again = {}
	for i = 1, 3 do
		task.spawn(function()
			again[i] = L.hook:Invoke("request", L.player, "Hatch", { cradle = i, eggUid = uids[i] })
		end)
	end
	waited = 0
	while (not again[1] or not again[2] or not again[3]) and waited < 3 do
		waited += task.wait(0.05)
	end
	local reps = true
	for i = 1, 3 do
		local r = again[i]
		reps = reps and r and r.ok and r.result["repeat"] == true
			and r.result.buildingId == results[i].reply.result.buildingId
	end
	L:check("O3 all three are repeats with the same buildings", reps)
	checkEnd(L, 3)

	L:section("O4 spam bound: 6 requests in one frame (SetSetting, no change) -> 3 admitted, 3 too_fast")
	task.wait(0.5) -- let the gate window drain first
	local reduced = L:profile().settings.reducedMotion == true
	local spam = {}
	for i = 1, 6 do
		task.spawn(function()
			spam[i] = L.hook:Invoke("request", L.player, "SetSetting", { key = "reducedMotion", value = reduced })
		end)
	end
	task.wait(1)
	local okN, fastN = 0, 0
	for i = 1, 6 do
		if spam[i] and spam[i].ok then
			okN += 1
		elseif spam[i] and spam[i].err == "too_fast" then
			fastN += 1
		end
	end
	L:check("O4 3 admitted, 3 too_fast", okN == 3 and fastN == 3, `{okN} ok / {fastN} too_fast`)
	return L:text()
end

-- After client taps (CLIENT_SNIPPET): expects each of the three eggs granted exactly once.
function QA.verify(): string
	local L = Lib.new("QA_Overlap verify")
	loadExpected()
	if not expected then
		L:check("prepare ran in this server session", false, "run QA({prepareOnly = true}) first")
		return L:text()
	end
	local p = L:profile()
	for i = 1, 3 do
		local logged = p.hatchLog[expected.uids[i]]
		L:line(`  egg {i} ({expected.uids[i]}): {logged and logged.id or "NOT HATCHED"}`)
	end
	checkEnd(L, 3)
	return L:text()
end

-- CLIENT companion (paste into a CLIENT execute_luau during Play, after QA({prepareOnly = true})).
-- 1. optional: REDUCED = true/false sends a real SetSetting through the Request remote first.
-- 2. tries the running client's debug hook "hatch" (same function as the button) for cradles 1..3 in ONE frame;
--    if the client has no such command it prints the three Hatch buttons' screen centres for REAL clicks
--    (Studio user_mouse_input, as fast as possible).
-- 3. after WAIT seconds reports per cradle: attribute EggUid, egg models still drawn, reveal/sequence info.
QA.CLIENT_SNIPPET = [==[
local REDUCED = nil -- true / false to switch "Less motion" first (real Request SetSetting), nil to leave it
local WAIT = 6      -- seconds to let the sequences finish (common <= 2.2 s, rare <= 3.2 s, reduced <= 0.5 s)
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local me = Players.LocalPlayer
local Request = RS.HAC.Remotes.Request
local out = {}
if REDUCED ~= nil then
	local r = Request:InvokeServer("SetSetting", { key = "reducedMotion", value = REDUCED })
	table.insert(out, "SetSetting reducedMotion=" .. tostring(REDUCED) .. " -> ok=" .. tostring(r and r.ok))
	task.wait(0.3)
end
local hook = me:FindFirstChild("HAC_ClientDebug")
local tapped = false
if hook then
	local replies = {}
	for i = 1, 3 do
		task.spawn(function()
			local ok, r = pcall(function() return hook:Invoke("hatch", i) end)
			replies[i] = ok and r or ("error: " .. tostring(r))
		end)
	end
	task.wait(0.5)
	for i = 1, 3 do table.insert(out, "hook hatch(" .. i .. ") -> " .. tostring(type(replies[i]) == "table" and (replies[i].ok or replies[i].err) or replies[i])) end
	tapped = type(replies[1]) == "table" and replies[1].err ~= "unknown_cmd"
end
if not tapped then
	local inset = game:GetService("GuiService"):GetGuiInset()
	for _, d in me.PlayerGui:GetDescendants() do
		if d:IsA("GuiButton") and d.Visible and (d.Name == "Hatch" or (d.Parent and d.Parent.Name == "Hatch") or (d:IsA("TextButton") and d.Text == "Hatch")) then
			local c = d.AbsolutePosition + d.AbsoluteSize / 2 + inset
			table.insert(out, string.format("REAL CLICK TARGET %s at (%d, %d) size %dx%d", d:GetFullName(), c.X, c.Y, d.AbsoluteSize.X, d.AbsoluteSize.Y))
		end
	end
	table.insert(out, "no client 'hatch' command: click the targets above with user_mouse_input (real input), then re-run with WAIT only")
end
task.wait(WAIT)
local plots = workspace.HAC_World.Plots
for _, p in plots:GetChildren() do
	if p:GetAttribute("OwnerUserId") == me.UserId then
		for i = 1, 3 do
			local c = p.Cradles:FindFirstChild("Cradle" .. i)
			table.insert(out, string.format("Cradle%d EggUid=%q Unlocked=%s", i, tostring(c and c:GetAttribute("EggUid")), tostring(c and c:GetAttribute("Unlocked"))))
		end
	end
end
local fx = workspace:FindFirstChild("HAC_ClientFX")
local eggParts = 0
for _, d in (fx and fx:GetDescendants()) or {} do
	if d:IsA("BasePart") and d.Transparency < 1 and string.find(string.lower(d:GetFullName()), "egg") then eggParts += 1 end
end
table.insert(out, "visible egg parts left under HAC_ClientFX (expect 0 after the sequences): " .. eggParts)
if hook then
	local ok, info = pcall(function() return hook:Invoke("info") end)
	if ok and type(info) == "table" then
		for k, v in info do table.insert(out, "info." .. tostring(k) .. " = " .. tostring(v)) end
	end
end
return table.concat(out, "\n")
]==]

return setmetatable(QA, { __call = run })
