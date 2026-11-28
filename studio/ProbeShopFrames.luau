-- Comfort build probe (Studio Play, CLIENT datamodel, read-only: creates one StringValue under PlayerGui, nothing else).
-- Paste into execute_luau (Client). Opens the shop panel through the Studio-only client debug hook, then records
-- every RenderStepped dt for SECONDS and how many GUI instances are added under PlayerGui per second.
-- It returns at once; read the result ~SECONDS + 2 s later with:
--   return game.Players.LocalPlayer.PlayerGui:FindFirstChild("HAC_ProbeResult") and game.Players.LocalPlayer.PlayerGui.HAC_ProbeResult.Value
-- Server set-up used for the before / after numbers (Server datamodel, once per Play session):
--   local D = game.ServerStorage.HAC_Debug; local p = game.Players:GetPlayers()[1]
--   D:Invoke("loadFixture", p, "freebuild_mixed")      -- a 14-building earning city, so income ticks arrive every 5 s
local SECONDS = 22
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local plr = Players.LocalPlayer
local pg = plr.PlayerGui
local old = pg:FindFirstChild("HAC_ProbeResult")
if old then
	old:Destroy()
end
local hook = plr:FindFirstChild("HAC_ClientDebug")
local opened = "no hook"
if hook then
	local ok, err = pcall(function()
		return hook:Invoke("openShop")
	end)
	opened = if ok then "openShop ok" else "openShop error " .. tostring(err)
end
task.spawn(function()
	task.wait(1.5) -- let the open animation finish; it is not part of the measurement
	local frames, added = {}, 0
	local t0 = os.clock()
	local c1 = pg.DescendantAdded:Connect(function()
		added += 1
	end)
	local c2 = RunService.RenderStepped:Connect(function(dt)
		table.insert(frames, { os.clock() - t0, dt * 1000 })
	end)
	task.wait(SECONDS)
	c1:Disconnect()
	c2:Disconnect()
	local sorted, slow, worst = {}, {}, 0
	for _, f in frames do
		table.insert(sorted, f[2])
		if f[2] > worst then
			worst = f[2]
		end
		if f[2] > 25 then
			table.insert(slow, string.format("%.1fs:%.0fms", f[1], f[2]))
		end
	end
	table.sort(sorted)
	local function pct(q)
		return sorted[math.max(1, math.floor(#sorted * q))] or 0
	end
	local v = Instance.new("StringValue")
	v.Name = "HAC_ProbeResult"
	v.Value = string.format(
		"%s | %d frames in %ds | median %.1f ms | p95 %.1f ms | max %.1f ms | frames over 25 ms: %d [%s] | GUI instances added: %d (%.0f per 5 s)",
		opened, #frames, SECONDS, pct(0.5), pct(0.95), worst, #slow, table.concat(slow, ", "), added, added / SECONDS * 5
	)
	v.Parent = pg
end)
return "probe started: " .. opened
