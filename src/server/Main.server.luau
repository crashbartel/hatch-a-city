--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local SharedFolder = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared")
local Shared = {}
-- Economy pass: Rules.init also takes Tuning, Economy and Shop (docs/ECONOMY_PASS.md)
for _, name in { "Config", "Buildings", "Eggs", "Joy", "Blueprint", "Grid", "Decor", "Wishes", "Tuning", "Economy", "Shop", "CityLevel", "Land", "Footprint", "Events", "Roads", "Walls" } do
	local m = SharedFolder:WaitForChild(name, 10)
	if m then
		Shared[name] = require(m :: any)
	else
		warn("[HAC] shared module missing: " .. name) -- Rules.init asserts on the ones it needs
	end
end

require(script.Parent.Rules).init(Shared)
require(script.Parent.Game).start()
-- M12 B32: the two road lanes carry players (guarded: a missing Street leaves the lanes still)
do
	local ok, err = pcall(function()
		require(script.Parent.RoadLanes).start(Shared.Tuning)
	end)
	if not ok then
		warn("[HAC] RoadLanes.start: " .. tostring(err))
	end
end

-- Studio-only test hook. execute_luau gets its own require cache, so tests reach the running Game through this.
if game:GetService("RunService"):IsStudio() then
	local Game = require(script.Parent.Game) :: any
	local hook = Instance.new("BindableFunction")
	hook.Name = "HAC_Debug"
	hook.OnInvoke = function(cmd: string, player: Player, a: any, b: any): any
		if Game.debug and Game.debug.sessionLog and cmd ~= "sessionLog" then
			Game.debug.sessionLog(player, "note", cmd, a) -- A19 playtest log: tags debug help (read-only commands skipped)
		end
		if cmd == "request" then
			return Game.request(player, a, b)
		end
		local fn = Game.debug and Game.debug[cmd]
		if not fn then
			return { ok = false, err = "unknown_debug_cmd" }
		end
		if cmd == "advanceClock" then
			return fn(a)
		end
		if cmd == "fillPlot" or cmd == "clearPlot" then
			return fn(a, b) -- plot-level QA commands take (plotName, layoutName); the player argument is ignored
		end
		if cmd == "incomeTick" or cmd == "leaderboard" then
			return fn() -- server-wide; the player argument is ignored
		end
		-- per-player commands, incl. setCoins(player, n, lifetime?), shopWindow(player, index), resetProfile(player)
		return fn(player, a, b)
	end
	hook.Parent = game:GetService("ServerStorage")
end

-- Playtest console (owner, 2026-11-18): the typed commands of Console.luau, for src/client/PlaytestConsole.luau (F2).
-- Studio, and live servers of the private playtest place; there every line is checked against Console's admin list.
if require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("Playtest")).devPlace() then
	local Game = require(script.Parent.Game) :: any
	local Console = require(script.Parent.Console) :: any
	local Players = game:GetService("Players")
	local consoleRemote = Instance.new("RemoteFunction")
	consoleRemote.Name = "HAC_Console"
	consoleRemote.OnServerInvoke = function(player: Player, line: any): any
		if not Console.allowed(player) then
			return "Not available"
		end
		return Console.run(Game, player, line)
	end
	consoleRemote.Parent = ReplicatedStorage
	local function mark(player: Player) -- the client builds its console only when it sees this
		if Console.allowed(player) then
			player:SetAttribute("HAC_Console", true)
		end
	end
	Players.PlayerAdded:Connect(mark)
	for _, player in Players:GetPlayers() do
		mark(player)
	end
end
