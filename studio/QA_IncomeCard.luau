--!nocheck
-- QA_IncomeCard.luau (M15 Part A3, worker W8). Studio-only QA recipe; the game never loads it.
-- The owner's A3 words (docs/M15_PART_A_CONTRACT.md section 1): "how much a building earns per income tick ... Use the
-- same calculation as the real payout. Verify the display against actual income for representative buildings,
-- including any relevant modifiers." For four plots (a Common building, a high-theme building, a three-star building,
-- an old save with the old-city top-up):
--   SERVER: the wallet's real rise (coins + incomeRemainder, HAC_Debug getProfile) over 12 income ticks
--           (12 x advanceClock 5 s + incomeTick, SIMULATED clock) and over one 60 s clock skip, per game-clock minute,
--           against the server's own Economy.perItem / Economy.rateOf on the saved profile.
--   CLIENT: the card on the selected building (HAC_ClientDebug "incomeCard" after a real selectPose): its big line
--           parsed as a number equals state.income.perItem[index] and the server's perItem; the wallet rise the server
--           measured equals that card (alone on the plot) or the sum of the cards (+ the top-up); that sum equals the
--           HUD chip; one card at a time; a decoration gets none; a building on another plot gets none (INPUT).
--
-- HOW TO RUN (one execute_luau call per line):
--   Server: local I = require(game.ServerStorage.HAC_Recipes.QA_IncomeCard)
--           return I.run("common")          -- builds the plot, measures, publishes to ReplicatedStorage attributes
--   Client: local I = require(game.ReplicatedStorage:WaitForChild("HAC_QA"):WaitForChild("QA_IncomeCard"))
--           return I.run("card", "common")  -- reads the card(s) and compares
--   ... the same pair for "theme", "stars", "topup".
--   Client: return I.run("one")             -- (after "stars") one card at a time; a bench gets no card
--   Server: return I.run("other")           -- SIMULATED busy plot on Plot2 (fillPlot busy_64), avatar at its front
--   Client: return I.run("otherAim")        -- prints the GUI px of a Plot2 building; click it (user_mouse_input), then
--           return I.run("otherCheck")      -- no card, no selection (own plot only)
--   Server: return I.run("otherClear")
--   Either: return I.summary()
assert(game.PlaceId == 0, "QA_IncomeCard: local place only")

local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")

local NAME = "QA_IncomeCard"
local I = {}
local Shared = RS.HAC.Shared
local Grid = require(Shared.Grid)

local function json(v)
	local ok, s = pcall(HttpService.JSONEncode, HttpService, v)
	return if ok then s else tostring(v)
end
local function r3(n)
	return if type(n) == "number" then math.floor(n * 1000 + 0.5) / 1000 else n
end
local function newLog(section)
	local L = { lines = {}, pass = 0, fail = 0, skip = 0 }
	function L.line(s)
		table.insert(L.lines, s)
	end
	function L.check(name, cond, detail)
		if cond then
			L.pass += 1
			L.line("PASS " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		else
			L.fail += 1
			L.line("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		end
		return cond
	end
	function L.text()
		_G.HAC_QA_TOTALS = _G.HAC_QA_TOTALS or {}
		_G.HAC_QA_TOTALS[NAME .. ":" .. section] = { pass = L.pass, fail = L.fail, skip = L.skip }
		return `{NAME} {section}: passed={L.pass} failed={L.fail} skipped={L.skip}\n` .. table.concat(L.lines, "\n")
	end
	return L
end
function I.summary()
	local out, p, f, keys = {}, 0, 0, {}
	for k in _G.HAC_QA_TOTALS or {} do
		table.insert(keys, k)
	end
	table.sort(keys)
	for _, k in keys do
		local t = _G.HAC_QA_TOTALS[k]
		p, f = p + t.pass, f + t.fail
		table.insert(out, `{k}: {t.pass} / {t.fail}`)
	end
	return `TOTAL pass {p} fail {f}\n` .. table.concat(out, "\n")
end

-- the four plots. target = the building whose card is compared alone with the wallet (nil: compare the sum)
I.CASES = {
	common = { label = "Common suburban house alone", fixture = "freebuild_mixed", clear = true,
		place = { { "sb_porch_bungalow", 3.5, 3.5 } }, target = { 3.5, 3.5 } },
	theme = { label = "high-theme building alone (Common industrial, THEME_INCOME 9,000,000)", fixture = "freebuild_mixed", clear = true,
		place = { { "in_brick_workshop", 3.5, 3.5 } }, target = { 3.5, 3.5 } },
	stars = { label = "three-star cottage with three liking tree lots", fixture = "freebuild_mixed", clear = true,
		place = { { "cozy_cottage", 3.5, 3.5 }, { "xm_tree_lot", 2.5, 3.5 }, { "xm_tree_lot", 4.5, 3.5 }, { "xm_tree_lot", 3.5, 2.5 } },
		target = { 3.5, 3.5 }, wantStars = 3 },
	topup = { label = "old save post_tutorial with the old-city top-up (incomeLegacy)", fixture = "post_tutorial", clear = false, place = {} },
}

-- card number text -> number ("+1,250 / min", "+18M / min", "+1.234B / min")
local SUFFIX = { M = 1e6, B = 1e9, T = 1e12, Qa = 1e15, Qi = 1e18, Sx = 1e21, Sp = 1e24, Oc = 1e27, No = 1e30, Dc = 1e33 }
local function parseMoney(s)
	if type(s) ~= "string" then
		return nil
	end
	local num, suf = string.match(s, "([%d,%.]+)(%a*)")
	if not num then
		return nil
	end
	local v = tonumber((string.gsub(num, ",", "")))
	if not v then
		return nil
	end
	if suf ~= "" then
		if not SUFFIX[suf] then
			return nil
		end
		v *= SUFFIX[suf]
	end
	return v
end
-- does a shown number stand for the exact value? Below 1e6 the card rounds to one decimal; from 1e6 it keeps four
-- significant digits rounded DOWN (IncomeCard header)
local function shows(shown, exact)
	if shown == nil or exact == nil then
		return false
	end
	if exact < 1e6 then
		return math.abs(shown - exact) <= 0.05 + 1e-9
	end
	local digits = math.floor(math.log10(exact)) + 1
	local unit = 10 ^ (digits - 4)
	return shown <= exact + 1e-6 and exact - shown < unit + 1e-6
end
I.parseMoney, I.shows = parseMoney, shows

local S = {}

--------------------------------------------------------------------------------------------------------------------
-- SERVER
--------------------------------------------------------------------------------------------------------------------
if RunService:IsServer() then
	local H = game:GetService("ServerStorage"):WaitForChild("HAC_Debug")
	local Economy = require(Shared.Economy)
	local Econ = { Buildings = require(Shared.Buildings), Joy = require(Shared.Joy), Tuning = require(Shared.Tuning) }
	local function player()
		return Players:GetPlayers()[1]
	end
	local function dbg(cmd, a, b)
		return H:Invoke(cmd, player(), a, b)
	end
	local function req(action, payload)
		local r = H:Invoke("request", player(), action, payload)
		task.wait(0.1)
		return r
	end
	local function publish()
		local folder = RS:FindFirstChild("HAC_QA") or Instance.new("Folder")
		folder.Name = "HAC_QA"
		folder.Parent = RS
		local old = folder:FindFirstChild(NAME)
		if old then
			old:Destroy()
		end
		script:Clone().Parent = folder
	end
	local function wallet()
		local p = dbg("getProfile")
		return (p.coins or 0) + (p.incomeRemainder or 0), p.incomeAt
	end
	local function home()
		local p = player()
		local plot
		for _, pl in workspace.HAC_World.Plots:GetChildren() do
			if pl:GetAttribute("OwnerUserId") == p.UserId then
				plot = pl
			end
		end
		local o = plot.Floor.CFrame * CFrame.new(0, 0.5, 0)
		local at = Grid.poseCFrame(o, 3.5, 6.5, 0).Position + Vector3.new(0, 3.5, 0)
		p.Character:PivotTo(CFrame.lookAt(at, at + o.LookVector))
	end

	for key, case in I.CASES do
		S[key] = function(L)
			publish()
			local f = dbg("loadFixture", case.fixture)
			L.check(`{key} loadFixture {case.fixture} (Studio-only fixture)`, f and f.ok, f and f.err)
			if case.clear then
				local pr = dbg("getProfile")
				for _, list in { { pr.plot.items, "building" }, { pr.plot.decor, "decor" } } do
					for _, it in table.clone(list[1]) do
						local cx, cz = it.cx or (it.x + 0.5), it.cz or (it.z + 0.5)
						req("Store", { kind = list[2], id = it.id, x = math.floor(cx), z = math.floor(cz), cx = cx, cz = cz })
					end
				end
				local st = {}
				for _, p in case.place do
					st[p[1]] = (st[p[1]] or 0) + 1
				end
				dbg("grant", { storage = st })
				for _, p in case.place do
					local r = req("Place", { kind = "building", id = p[1], cx = p[2], cz = p[3], rot = 0 })
					L.check(`{key} server Request Place {p[1]} at {p[2]}, {p[3]}`, r.ok, r.err)
				end
			end
			home()
			local pr = dbg("getProfile")
			local items = pr.plot.items
			local per = Economy.perItem(items, Econ.Buildings, Econ.Joy, Econ.Tuning)
			local rate = Economy.rateOf(pr, Econ)
			local legacy = (type(pr.incomeLegacy) == "number" and pr.incomeLegacy > 0) and pr.incomeLegacy or 0
			local sum = 0
			for _, v in per do
				sum += v
			end
			local stars = require(Shared.Joy).compute(items).stars
			local list = {}
			for i, it in items do
				table.insert(list, `{it.id}@{it.cx or it.x + 0.5},{it.cz or it.z + 0.5}: {per[i]}/min, {stars[i] or 0} stars`)
			end
			L.line(`{key} {case.label}: {table.concat(list, "; ")}; top-up {legacy}/min; Economy.rateOf {rate}/min`)
			L.check(`{key} sum(perItem) + top-up = Economy.rateOf (the paid rate)`, math.abs(sum + legacy - rate) < 1e-6, `{sum} + {legacy} vs {rate}`)
			if key == "topup" then
				L.check("topup the save carries an old-city top-up", legacy > 0, legacy)
			end
			-- 12 ticks
			dbg("incomeTick")
			local w0, t0 = wallet()
			for _ = 1, 12 do
				dbg("advanceClock", 5)
				dbg("incomeTick")
			end
			local w1, t1 = wallet()
			local dt12 = t1 - t0
			local rise12 = (w1 - w0) * 60 / dt12
			L.check(`{key} 12 ticks (SIMULATED clock): the wallet rose rate x elapsed`, dt12 >= 60 and dt12 <= 62 and math.abs(rise12 - rate) <= 1e-6 * math.max(1, rate),
				`{r3(w0)} -> {r3(w1)} over {dt12} s = {r3(rise12)}/min, paid rate {rate}/min`)
			-- one 60 s skip
			local w2, t2 = wallet()
			dbg("advanceClock", 60)
			local w3, t3 = wallet()
			local dt60 = t3 - t2
			local rise60 = (w3 - w2) * 60 / dt60
			L.check(`{key} one 60 s clock skip (SIMULATED): the wallet rose rate x elapsed`, dt60 >= 60 and dt60 <= 61 and math.abs(rise60 - rate) <= 1e-6 * math.max(1, rate),
				`{r3(w2)} -> {r3(w3)} over {dt60} s = {r3(rise60)}/min`)
			local tgt
			if case.target then
				for i, it in items do
					if (it.cx or it.x + 0.5) == case.target[1] and (it.cz or it.z + 0.5) == case.target[2] then
						tgt = { index = i, id = it.id, cx = case.target[1], cz = case.target[2], perItem = per[i], stars = stars[i] or 0 }
					end
				end
				if case.wantStars then
					L.check(`{key} the target has {case.wantStars} Like stars`, tgt and tgt.stars == case.wantStars, tgt and tgt.stars)
				end
			end
			local poses = {}
			for i, it in items do
				poses[i] = { id = it.id, cx = it.cx or it.x + 0.5, cz = it.cz or it.z + 0.5, perItem = per[i] }
			end
			RS:SetAttribute("HAC_QA_Income_" .. key, json({
				key = key, label = case.label, perItem = per, items = poses, rate = rate, legacy = legacy, sum = sum,
				rise12 = rise12, rise60 = rise60, dt12 = dt12, dt60 = dt60, target = tgt or false, alone = #items == 1,
			}))
			L.line(`{key} published ReplicatedStorage attribute HAC_QA_Income_{key}; next: the client's run("card", "{key}")`)
		end
	end

	S.other = function(L)
		publish()
		local r = dbg("fillPlot", "Plot2", "busy_64")
		L.check("other SIMULATED busy plot on Plot2 (fillPlot busy_64)", r and r.ok, r and r.err)
		local plot2 = workspace.HAC_World.Plots:FindFirstChild("Plot2")
		local o = plot2.Floor.CFrame * CFrame.new(0, 0.5, 0)
		local at = Grid.poseCFrame(o, 3.5, 8.6, 0).Position + Vector3.new(0, 3.5, 0)
		player().Character:PivotTo(CFrame.lookAt(at, at - o.LookVector))
		L.line("other avatar put in front of Plot2's porch, facing in")
	end
	S.otherClear = function(L)
		local r = dbg("clearPlot", "Plot2")
		L.check("otherClear Plot2 freed", r and r.ok, r and r.err)
		home()
	end
end

--------------------------------------------------------------------------------------------------------------------
-- CLIENT
--------------------------------------------------------------------------------------------------------------------
if RunService:IsClient() then
	local lp = Players.LocalPlayer
	local H = lp:WaitForChild("HAC_ClientDebug")
	local function inv(...)
		return H:Invoke(...)
	end
	local function frames(n)
		for _ = 1, n or 1 do
			RunService.RenderStepped:Wait()
		end
	end
	local function cardFrames()
		local n = 0
		for _, d in lp.PlayerGui:GetDescendants() do
			if d.Name == "IncomeCard" and d:IsA("GuiObject") then
				n += 1
			end
		end
		return n
	end
	-- point the follow camera at a pose before selecting it: a selection behind the camera closes itself (M15 A1)
	local function face(cx, cz)
		local plot
		for _, p in workspace.HAC_World.Plots:GetChildren() do
			if p:GetAttribute("OwnerUserId") == lp.UserId then
				plot = p
			end
		end
		local t = Grid.poseCFrame(plot.Floor.CFrame * CFrame.new(0, 0.5, 0), cx, cz, 0).Position
		local root = lp.Character.HumanoidRootPart.Position
		local d = Vector3.new(t.X - root.X, 0, t.Z - root.Z)
		d = if d.Magnitude > 1e-3 then d.Unit else Vector3.new(0, 0, -1)
		workspace.CurrentCamera.CFrame = CFrame.lookAt(root - d * 12 + Vector3.new(0, 9, 0), t)
		frames(2)
	end
	local function indexAt(s, cx, cz)
		for i, it in s.items or {} do
			if (it.cx or it.x + 0.5) == cx and (it.cz or it.z + 0.5) == cz then
				return i
			end
		end
	end
	local function waitState(key)
		-- the client's state must hold the server's layout (push after the requests)
		local raw = RS:GetAttribute("HAC_QA_Income_" .. key)
		local t1 = os.clock()
		while type(raw) ~= "string" and os.clock() - t1 < 3 do -- the attribute replicates a moment after the server call
			task.wait(0.1)
			raw = RS:GetAttribute("HAC_QA_Income_" .. key)
		end
		if type(raw) ~= "string" then
			return nil
		end
		local d = HttpService:JSONDecode(raw)
		local t0 = os.clock()
		while os.clock() - t0 < 3 do
			local s = inv("state")
			if #(s.items or {}) == #d.items then
				return d, s
			end
			task.wait(0.1)
		end
		return d, inv("state")
	end

	S.card = function(L, key)
		local d, s = waitState(key)
		if not d then
			L.check(`card {key}: the server's measurement is published`, false, `run I.run("{key}") on the server first`)
			return
		end
		for _ = 1, 4 do
			inv("close") -- a fixture load opens the Welcome Back panel
		end
		inv("cancelPlace")
		inv("donePlace")
		L.line(`card {key}: {d.label}; server paid rate {d.rate}/min, wallet rise {r3(d.rise12)}/min (12 ticks, {d.dt12} s) and {r3(d.rise60)}/min (60 s skip)`)
		local cardSum, cardsOk = 0, true
		local shown = {}
		for _, it in d.items do
			if it.perItem and it.perItem >= 0 then
				local i = indexAt(s, it.cx, it.cz)
				face(it.cx, it.cz)
				inv("selectPose", it.cx, it.cz)
				frames(3)
				local c = inv("incomeCard")
				if not c then
					cardsOk = false
					L.check(`card {key} {it.id}: a card opens on selection`, false, json(inv("placeInfo").selected))
					continue
				end
				local big = parseMoney(c.lines[1])
				local statePer = s.income and s.income.perItem and s.income.perItem[i]
				local ok = c.index == i and c.perMin == statePer and statePer == it.perItem and shows(big, it.perItem) and c.visible == true
				cardsOk = cardsOk and ok
				cardSum += c.perMin
				table.insert(shown, `{it.id} '{c.lines[1]}' '{c.lines[2]}' '{c.lines[3]}' '{c.lines[4]}'`)
				L.check(`card {key} {it.id}: card = state.income.perItem[{i}] = server Economy.perItem`, ok,
					`card '{c.lines[1]}' (parsed {big}), perMin {c.perMin}, state {tostring(statePer)}, server {it.perItem}, visible {tostring(c.visible)}, explained {tostring(c.explained)}`)
				-- the per-tick line: about perMin x tick / 60
				local tickShown = parseMoney(string.match(c.lines[2] or "", "about ([%d,%.]+%a*)"))
				local exactTick = it.perItem * 5 / 60
				local tickOk = tickShown ~= nil
					and (if exactTick < 10 then math.abs(tickShown - exactTick) <= 0.05 + 1e-9
						elseif exactTick < 1e6 then math.abs(tickShown - exactTick) <= 0.5 + 1e-9
						else shows(tickShown, exactTick))
				L.check(`card {key} {it.id}: 'about n every 5 s' = perMin x 5 / 60`, tickOk and string.find(c.lines[2], "every 5 s", 1, true) ~= nil,
					`'{c.lines[2]}' vs {r3(exactTick)} (card perTick {r3(c.perTick)})`)
				if d.target and d.target.cx == it.cx and d.target.cz == it.cz then
					if d.alone then
						L.check(`card {key} {it.id}: the wallet's real rise equals this card (12 ticks and the 60 s skip)`, math.abs(d.rise12 - c.perMin) <= 1e-6 * math.max(1, c.perMin) and math.abs(d.rise60 - c.perMin) <= 1e-6 * math.max(1, c.perMin),
							`card {c.perMin}/min, wallet {r3(d.rise12)} / {r3(d.rise60)}/min`)
					end
					if d.target.stars and d.target.stars > 0 then
						L.check(`card {key} {it.id}: the Likes line shows the stars`, string.find(c.lines[4] or "", `{d.target.stars} star`, 1, true) ~= nil, `'{c.lines[4]}'`)
					end
				end
			end
		end
		inv("selectPose", nil, nil)
		frames(2)
		L.line(`card {key} lines: {table.concat(shown, " | ")}`)
		L.check(`card {key}: the wallet's rise equals the sum of the cards + the top-up (12 ticks)`, cardsOk and math.abs(d.rise12 - (cardSum + d.legacy)) <= 1e-6 * math.max(1, d.rate),
			`cards {cardSum} + top-up {d.legacy} = {cardSum + d.legacy}, wallet {r3(d.rise12)}/min`)
		L.check(`card {key}: ... and over the 60 s skip`, cardsOk and math.abs(d.rise60 - (cardSum + d.legacy)) <= 1e-6 * math.max(1, d.rate), `wallet {r3(d.rise60)}/min`)
		local all = inv("incomeCards")
		local w = inv("wallet")
		local chip = parseMoney(all.chip or w.rate)
		L.check(`card {key}: the HUD chip = sum of the cards + the top-up`, chip ~= nil and shows(chip, cardSum + d.legacy) and all.perMinute == d.rate,
			`chip '{tostring(all.chip)}' (wallet rate '{tostring(w.rate)}'), state perMinute {tostring(all.perMinute)}, cards + top-up {cardSum + d.legacy}`)
		L.check(`card {key}: the card closes with the selection`, inv("incomeCard") == nil and cardFrames() == 0, `{cardFrames()} card frames`)
	end

	-- one card at a time, a decoration gets none (on the "stars" plot, plus a bench)
	S.one = function(L)
		local s = inv("state")
		if #(s.items or {}) < 2 then
			L.check("one: two buildings on the plot", false, "run the stars case first")
			return
		end
		local a, b = s.items[1], s.items[2]
		local ax, az = a.cx or a.x + 0.5, a.cz or a.z + 0.5
		local bx, bz = b.cx or b.x + 0.5, b.cz or b.z + 0.5
		face(ax, az)
		inv("selectPose", ax, az)
		frames(3)
		local c1 = inv("incomeCard")
		face(bx, bz)
		inv("selectPose", bx, bz)
		frames(3)
		local c2 = inv("incomeCard")
		L.check("one: selecting a second building swaps the card (one card frame)", c1 and c2 and c1.id == a.id and c2.id == b.id and c2.cx == bx and cardFrames() == 1,
			`first {c1 and c1.id}, then {c2 and c2.id} at {c2 and c2.cx}, {c2 and c2.cz}; frames {cardFrames()}`)
		inv("selectPose", nil, nil)
		frames(2)
		L.check("one: no card without a selection (no always-on labels)", inv("incomeCard") == nil and cardFrames() == 0, `{cardFrames()} frames`)
		-- a bench (a pure decoration): the select bar, no card
		inv("placeAt", "bench", 1.5, 1.5, 0, "free") -- Free: since W6 a Snap bench sits on its own slot, not the cell centre
		local t0 = os.clock()
		repeat
			task.wait(0.1)
			s = inv("state")
			local found = false
			for _, it in s.decor or {} do
				if (it.cx or it.x + 0.5) == 1.5 and (it.cz or it.z + 0.5) == 1.5 then
					found = true
				end
			end
		until found or os.clock() - t0 > 3
		-- a stand-in still settling cannot be selected (Placement.selectPose: pendingAt): wait for the job to settle
		repeat
			task.wait(0.1)
			local jobs = inv("placeInfo").jobs
			local j = jobs[#jobs]
		until (j and j.state == "settled" and not j.settling) or os.clock() - t0 > 5
		inv("cancelPlace")
		inv("donePlace")
		face(1.5, 1.5)
		inv("selectPose", 1.5, 1.5)
		frames(3)
		local p = inv("placeInfo")
		L.check("one: a bench selected opens the select bar and no card", p.selected and p.selected.kind == "decor" and inv("incomeCard") == nil and cardFrames() == 0,
			`selected {json(p.selected)}, card frames {cardFrames()}`)
		inv("selectPose", nil, nil)
	end

	-- own plot only: a click on a building of another (SIMULATED) plot opens nothing
	S.otherAim = function(L)
		local plot2 = workspace.HAC_World.Plots:FindFirstChild("Plot2")
		local cam = workspace.CurrentCamera
		local best, bd
		local root = lp.Character.HumanoidRootPart
		for _, m in plot2.Items:GetChildren() do
			if m:IsA("Model") and m:GetAttribute("BuildingId") then
				local d = (m:GetPivot().Position - root.Position).Magnitude
				if not bd or d < bd then
					best, bd = m, d
				end
			end
		end
		if not best then
			L.check("otherAim a building on Plot2", false, "run I.run('other') on the server first")
			return
		end
		local p = best:GetPivot().Position + Vector3.new(0, 2, 0)
		cam.CFrame = CFrame.lookAt(root.Position + Vector3.new(0, 6, 0) - (p - root.Position).Unit * 10, p)
		frames(3)
		local s, on = cam:WorldToScreenPoint(p)
		_G.HAC_QA_OTHER = best:GetAttribute("BuildingId")
		L.line(`otherAim click (user_mouse_input mouseButtonClick left) at GUI px {math.floor(s.X + 0.5)}, {math.floor(s.Y + 0.5)} on {best:GetAttribute("BuildingId")} ({r3(bd)} studs), then otherCheck`)
		L.check("otherAim the building is on screen", on)
	end
	-- the positive control: a real click on an OWN building opens its card (after otherClear, any case's plot)
	S.ownAim = function(L)
		for _ = 1, 4 do
			inv("close")
		end
		inv("selectPose", nil, nil)
		local s = inv("state")
		local it = (s.items or {})[1]
		if not it then
			L.check("ownAim a building on the own plot", false)
			return
		end
		local cx, cz = it.cx or it.x + 0.5, it.cz or it.z + 0.5
		face(cx, cz)
		-- a point 1.5 studs above the ground centre: on the building, not on the floor beside it
		local plot
		for _, p in workspace.HAC_World.Plots:GetChildren() do
			if p:GetAttribute("OwnerUserId") == lp.UserId then
				plot = p
			end
		end
		local wp = Grid.poseCFrame(plot.Floor.CFrame * CFrame.new(0, 0.5, 0), cx, cz, 0).Position + Vector3.new(0, 1.5, 0)
		local sc, on = workspace.CurrentCamera:WorldToScreenPoint(wp)
		_G.HAC_QA_OWN = { id = it.id, cx = cx, cz = cz }
		L.line(`ownAim click at GUI px {math.floor(sc.X + 0.5)}, {math.floor(sc.Y + 0.5)} on {it.id} at {cx}, {cz}, then ownCheck`)
		L.check("ownAim the building is on screen", on)
	end
	S.ownCheck = function(L)
		frames(3)
		local t = _G.HAC_QA_OWN or {}
		local c = inv("incomeCard")
		L.check("ownCheck INPUT click on an own building: its card opens", c ~= nil and c.id == t.id and c.visible == true, c and `'{c.lines[1]}' on {c.id}` or json(inv("placeInfo").selected))
		inv("selectPose", nil, nil)
	end
	S.otherCheck = function(L)
		frames(3)
		local p = inv("placeInfo")
		L.check("otherCheck INPUT click on another plot's building: no selection, no card", p.selected == false and inv("incomeCard") == nil and cardFrames() == 0,
			`selected {json(p.selected)}, card frames {cardFrames()}, target {tostring(_G.HAC_QA_OTHER)}`)
	end
end

function I.run(section, ...)
	local fn = S[section]
	assert(fn, "unknown or wrong-side section " .. tostring(section))
	local L = newLog(section .. (if select("#", ...) > 0 then ":" .. tostring((...)) else ""))
	local ok, err = pcall(fn, L, ...)
	if not ok then
		L.check(section .. " ran to the end", false, err)
	end
	return L.text()
end

return I
