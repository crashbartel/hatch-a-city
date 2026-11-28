-- QA-B Comfort flow recipe (Studio Play, local copy only). Read-only for the game: uses the Studio-only debug hooks
-- (ServerStorage.HAC_Debug, LocalPlayer.HAC_ClientDebug) and Studio-injected mouse input; never edits source or the place.
-- Paste the SERVER block into execute_luau (Server), the CLIENT block into execute_luau (Client); keep each call short.
-- Report: docs/QA_COMFORT_FLOW.md. Bring the Studio window to the foreground before any frame probe (background = 15 FPS).

--[[ SERVER: helpers in _G.QB --------------------------------------------------------------------------------------
local D = game.ServerStorage.HAC_Debug
_G.QB = {}
local Q = _G.QB
Q.p = function() return game.Players:GetPlayers()[1] end
Q.D = function(cmd, a, b) return D:Invoke(cmd, Q.p(), a, b) end
Q.snap = function()
	local pr = Q.D("getProfile")
	local stor, sn, w = 0, 0, 0
	for _, v in pr.storage or {} do stor += v end
	for _, v in pr.stamps or {} do sn += v end
	for _, sl in pr.wishes or {} do w += #((type(sl) == "table" and sl.list) or {}) end
	local cr = {}
	for i, s in (pr.cradles and pr.cradles.slots) or {} do
		cr[#cr + 1] = i .. "=" .. (s and string.sub(s.eggUid or "?", 1, 8) or "-")
	end
	return { coins = pr.coins, stamps = sn, land = pr.land and pr.land.level, shelf = #(pr.shelf or {}), stored = stor, cradles = table.concat(cr, ","), wishes = w }
end
-- before a lost-reply case: counters reset, profile snapshot, reply drop armed (mode "after" = lost reply, "before" = lost request)
Q.pre = function(action, times, mode)
	Q.D("netCounters", true)
	Q.before = Q.snap()
	if times and times > 0 then
		Q.D("netSim", { failNext = mode or "after", action = action, times = times })
	else
		Q.D("netSim", nil)
	end
	return game.HttpService:JSONEncode(Q.before)
end
-- after: snapshot diff + {received, applied, replayed, refused, dropped}. Clear netSim after times = 5 (unused drops stay armed)
Q.post = function(action)
	local c = Q.D("netCounters", false)
	return game.HttpService:JSONEncode({ before = Q.before, after = Q.snap(), counters = c.counters[action] or c.counters })
end
-- hostile: an old nonce after 64 newer nonce requests is applied again (memory holds 64); a nonce shared by two actions
-- answers the second action with the first one's stored reply
--   Q.D("request", "BuyEgg", {key="Suburban", family="Suburban", price=P, nonce="QB-OLD-1"}) ... 65 x ClaimWish {uid="nope",
--   nonce="QB-FILL-i"} ... the same BuyEgg again
]]

--[[ CLIENT: toast / shop logger in _G.QBC ----------------------------------------------------------------------------
local H = game.Players.LocalPlayer:WaitForChild("HAC_ClientDebug")
_G.QBC = { H = H, log = {}, t0 = os.clock(), running = true }
local C = _G.QBC
task.spawn(function()
	local lastT, lastS
	while C.running do
		local ti = H:Invoke("toastInfo")
		local cur = ti and ti.current and ti.current.text or ""
		if cur ~= lastT then
			table.insert(C.log, string.format("%.2f toast[%s]: %s", os.clock() - C.t0, ti.current and ti.current.priority or "-", cur))
			lastT = cur
		end
		local si = H:Invoke("shopInfo")
		local s = si and (tostring(si.checking) .. "|" .. tostring(si.lastErr) .. "|" .. tostring(si.pending) .. "|buys" .. tostring(si.buys)) or ""
		if s ~= lastS then
			table.insert(C.log, string.format("%.2f shop: %s", os.clock() - C.t0, s))
			lastS = s
		end
		task.wait(0.05)
	end
end)
-- per case: H:Invoke("netStats", true); table.clear(C.log); C.t0 = os.clock()  -> injected click (user_mouse_input with
-- instance_path, e.g. LocalPlayer.PlayerGui.HAC_Modal.Root.Shop.Inner.Panel.Frame.Body.Rows.Row_Suburban.BuyBox.BuyOn)
-- -> wait 3-8 s -> return table.concat(C.log, "\n") .. H:Invoke("netStats")
-- Injected wheel does NOT scroll ScrollingFrames: set CanvasPosition by script (label it hook-assisted).
]]

--[[ CLIENT: frame probe with push attribution ------------------------------------------------------------------------
local RS = game:GetService("RunService")
_G.QBC.probe2 = function(label, seconds)
	local pg = game.Players.LocalPlayer.PlayerGui
	local re = game.ReplicatedStorage:FindFirstChild("StateChanged", true)
	local frames, added, pushes = {}, 0, {}
	local t0 = os.clock()
	local c1 = pg.DescendantAdded:Connect(function() added += 1 end)
	local c3 = re and re.OnClientEvent:Connect(function() table.insert(pushes, os.clock() - t0) end)
	local c2 = RS.RenderStepped:Connect(function(dt) table.insert(frames, { os.clock() - t0, dt * 1000 }) end)
	task.wait(seconds)
	c1:Disconnect(); c2:Disconnect(); if c3 then c3:Disconnect() end
	local sorted, worst = {}, 0
	for _, f in frames do table.insert(sorted, f[2]); worst = math.max(worst, f[2]) end
	table.sort(sorted)
	local after = {}
	for _, p in pushes do
		local m = 0
		for _, f in frames do if f[1] >= p and f[1] < p + 0.12 then m = math.max(m, f[2]) end end
		table.insert(after, string.format("%.1f:%.0f", p, m))
	end
	return string.format("%s | median %.1f | max %.1f | GUI added %.0f per 5 s | push frames [%s]", label,
		sorted[math.floor(#sorted / 2)] or 0, worst, added / seconds * 5, table.concat(after, ", "))
end
]]

return nil
