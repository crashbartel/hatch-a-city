--!strict
-- Current-server leaderboard feed (economy pass, docs/ECONOMY_PASS.md, docs/WORLD_SOCIAL.md). No DataStores, no player
-- text input: the only words are the Roblox display names Roblox already shows over avatars.
--
-- Writes ReplicatedStorage.HAC.Leaderboard (Folder). One child Folder per player with a loaded profile, named
-- "u<UserId>" (Studio Local Server ids are negative: "u-1"), with attributes:
--   UserId (number), DisplayName (string), CityLevel (number, Rules.cityScore(profile) = the City Level),
--   CityXP (number, profile.city.xp: the tie-break between equal levels), LifetimeCoins (number, profile.lifetimeCoins),
--   PlotNumber (number, 0 = no plot)
--   M14 P3 S1 (contract M14_PART3 4.2 / 5): Coins (number, profile.coins: the current balance), Gems (number,
--   profile.gems: the earned-gem balance), Rebirths (number, profile.rebirths: Rebirths done). Whole numbers >= 0;
--   missing / garbage reads 0 (Leaderboard.stats). Same cadence as the others (every UPDATE_SECONDS, on join, after debug
--   refreshes); the player list (leaderstats) and the City Level badge read these later (N1).
-- Themes pass: the attribute `Charm` was renamed `CityLevel` (both writer and reader, src/client/Boards.luau, changed
-- together; nothing else reads it). The board is "City Level".
-- Updated every UPDATE_SECONDS and immediately on join (Leaderboard.refresh after the profile is ready) and on leave
-- (Leaderboard.remove). Attributes are written only when they change. The client (src/client/Boards.luau) sorts and
-- draws; this module never ranks.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Leaderboard = {}

local UPDATE_SECONDS = 5
Leaderboard.UPDATE_SECONDS = UPDATE_SECONDS

type Deps = {
	Rules: any, -- Rules.cityScore(profile): number (the City Level)
	Profiles: any, -- Profiles.get(player), Profiles.forEach(fn)
	PlotService: any, -- PlotService.getPlot(player), PlotService.plotNumber(plot)
}

local deps: Deps? = nil
local folder: Folder? = nil
local warnedScore = false

local function root(): Folder
	if folder and folder.Parent then
		return folder
	end
	local hac = ReplicatedStorage:WaitForChild("HAC")
	local f = hac:FindFirstChild("Leaderboard")
	if f and not f:IsA("Folder") then
		f:Destroy()
		f = nil
	end
	if not f then
		f = Instance.new("Folder")
		f.Name = "Leaderboard"
		f.Parent = hac
	end
	folder = f :: Folder
	return f :: Folder
end

local function keyOf(userId: number): string
	return "u" .. tostring(userId)
end

-- The one city-score read (kickoff note: every read goes through Rules.cityScore so the City Level swap is one change).
local function scoreOf(profile: any): number
	local d = deps :: Deps
	local fn = d.Rules and d.Rules.cityScore
	if type(fn) ~= "function" then
		if not warnedScore then
			warnedScore = true
			warn("[HAC] Leaderboard: Rules.cityScore missing; City Level board shows 0")
		end
		return 0
	end
	local ok, v = pcall(fn, profile)
	return if ok and type(v) == "number" and v == v then math.max(0, math.floor(v)) else 0
end

-- M14 P3 S1: the three player-list numbers of a profile (pure): {Coins, Gems, Rebirths}, whole numbers >= 0
local function whole(v: any): number
	return if type(v) == "number" and v == v and v < math.huge and v > 0 then math.floor(v) else 0
end
function Leaderboard.stats(profile: any): { Coins: number, Gems: number, Rebirths: number }
	local p = if type(profile) == "table" then profile else {}
	return { Coins = whole(p.coins), Gems = whole(p.gems), Rebirths = whole(p.rebirths) }
end

-- M14 P3 N1 (contract 4.2): Roblox's own player list, fed through `leaderstats` under each Player (create.roblox.com
-- /docs/players/leaderboards: a Folder named exactly "leaderstats" parented to the Player; IntValue / NumberValue /
-- StringValue children set through .Value; columns in the order they are added, or by a child NumberValue "Priority",
-- higher first). Three IntValue columns, in this order: Coins (current balance), Gems, Rebirth. IntValue holds whole
-- numbers far beyond the 700,000,000 of Rebirth 3; values are clamped to [0, LIST_MAX] so garbage never errors.
-- Created on join (before the profile loads: zeros), checked every LIST_SECONDS and on every refresh(), written only
-- when a value changed; the Folder goes with the Player. The plaza boards (attributes above) are unchanged.
local LIST_SECONDS = 1
Leaderboard.LIST_SECONDS = LIST_SECONDS
local LIST_MAX = 2 ^ 53 - 1 -- exact whole numbers in a Luau number (and inside IntValue's int64)
Leaderboard.LIST_MAX = LIST_MAX
-- { column name (player-facing), stats key, Priority (higher shows first) }
Leaderboard.LIST = {
	{ name = "Coins", key = "Coins", priority = 3 },
	{ name = "Gems", key = "Gems", priority = 2 },
	{ name = "Rebirth", key = "Rebirths", priority = 1 },
}

-- Pure: the three player-list values of a profile (nil / not loaded / garbage -> zeros), whole, 0 .. LIST_MAX.
function Leaderboard.listValues(profile: any): { [string]: number }
	local ok, st = pcall(Leaderboard.stats, profile)
	local out = {}
	for _, col in Leaderboard.LIST do
		local v = if ok and type(st) == "table" then st[col.key] else 0
		out[col.name] = if type(v) == "number" and v == v and v > 0 then math.min(math.floor(v), LIST_MAX) else 0
	end
	return out
end

-- the leaderstats Folder of a player, made (or repaired) with its three IntValues in column order
local function listFolder(player: Player): Folder
	local f = player:FindFirstChild("leaderstats")
	if f and not f:IsA("Folder") then
		f:Destroy()
		f = nil
	end
	if not f then
		f = Instance.new("Folder")
		f.Name = "leaderstats"
		for _, col in Leaderboard.LIST do -- children before the Folder is parented: one replication, in order
			local v = Instance.new("IntValue")
			v.Name = col.name
			v.Value = 0
			local pr = Instance.new("NumberValue")
			pr.Name = "Priority"
			pr.Value = col.priority
			pr.Parent = v
			v.Parent = f
		end
		f.Parent = player
	end
	return f :: Folder
end

-- write one player's list values (only the ones that changed); never throws
local function writeList(player: Player)
	if not player.Parent then
		return
	end
	local d = deps
	local profile = nil
	if d and d.Profiles and type(d.Profiles.get) == "function" then
		local ok, p = pcall(d.Profiles.get, player)
		profile = if ok then p else nil
	end
	local vals = Leaderboard.listValues(profile)
	local f = listFolder(player)
	for _, col in Leaderboard.LIST do
		local v = f:FindFirstChild(col.name)
		if not (v and v:IsA("IntValue")) then
			if v then
				v:Destroy()
			end
			f:Destroy() -- damaged: rebuild whole, in order
			f = listFolder(player)
			v = f:FindFirstChild(col.name)
		end
		local iv = v :: IntValue
		if iv.Value ~= vals[col.name] then
			iv.Value = vals[col.name]
		end
	end
	-- the City Level badge (src/client/Nameplates.luau) reads CityLevel: keep it on the same 1 s check, not the 5 s
	-- board cadence (an existing entry only; written only when it changed)
	if profile ~= nil and deps then
		local entry = root():FindFirstChild(keyOf(player.UserId))
		local level = scoreOf(profile)
		if entry and entry:GetAttribute("CityLevel") ~= level then
			entry:SetAttribute("CityLevel", level)
		end
	end
end

function Leaderboard.refreshList()
	for _, player in Players:GetPlayers() do
		local ok, err = pcall(writeList, player)
		if not ok then
			warn("[HAC] Leaderboard list write failed: " .. tostring(err))
		end
	end
end

local function setAttr(inst: Instance, name: string, value: any)
	if inst:GetAttribute(name) ~= value then
		inst:SetAttribute(name, value)
	end
end

local function writePlayer(player: Player, profile: any)
	local d = deps :: Deps
	local f = root()
	local key = keyOf(player.UserId)
	local entry = f:FindFirstChild(key)
	if not entry then
		entry = Instance.new("Folder")
		entry.Name = key
		entry.Parent = f
	end
	local plot = d.PlotService.getPlot(player)
	local n = if plot then d.PlotService.plotNumber(plot) else 0
	setAttr(entry, "UserId", player.UserId)
	setAttr(entry, "DisplayName", player.DisplayName)
	setAttr(entry, "CityLevel", scoreOf(profile))
	local city = profile.city
	local xp = if type(city) == "table" then city.xp else nil
	setAttr(entry, "CityXP", if type(xp) == "number" and xp == xp and xp < math.huge then math.max(0, math.floor(xp)) else 0)
	local lc = profile.lifetimeCoins
	setAttr(entry, "LifetimeCoins", if type(lc) == "number" and lc == lc then math.max(0, math.floor(lc)) else 0)
	setAttr(entry, "PlotNumber", if type(n) == "number" and n < math.huge then n else 0)
	local st = Leaderboard.stats(profile) -- M14 P3 S1
	setAttr(entry, "Coins", st.Coins)
	setAttr(entry, "Gems", st.Gems)
	setAttr(entry, "Rebirths", st.Rebirths)
end

-- Rewrites every entry now (loaded profiles only) and drops entries of players who are gone.
function Leaderboard.refresh()
	if not deps then
		return
	end
	local d = deps :: Deps
	local f = root()
	local seen: { [string]: boolean } = {}
	d.Profiles.forEach(function(player: Player, profile: any)
		if player.Parent then
			seen[keyOf(player.UserId)] = true
			local ok, err = pcall(writePlayer, player, profile)
			if not ok then
				warn("[HAC] Leaderboard write failed: " .. tostring(err))
			end
		end
	end)
	for _, child in f:GetChildren() do
		if not seen[child.Name] then
			child:Destroy()
		end
	end
	Leaderboard.refreshList() -- M14 P3 N1: the player list follows every refresh at once
end

-- A player left: remove their entry at once (refresh() would also drop it on the next tick).
function Leaderboard.remove(player: Player)
	local f = root()
	local entry = f:FindFirstChild(keyOf(player.UserId))
	if entry then
		entry:Destroy()
	end
end

function Leaderboard.start(d: Deps)
	deps = d
	root():ClearAllChildren() -- current server only: nothing carries over
	Players.PlayerRemoving:Connect(function(player: Player)
		Leaderboard.remove(player)
	end)
	task.spawn(function()
		while true do
			Leaderboard.refresh()
			task.wait(UPDATE_SECONDS)
		end
	end)
	-- M14 P3 N1: leaderstats on join (connected before Profiles.start, so before the first state; zeros until the
	-- profile loads), then a cheap check every LIST_SECONDS (at most 12 players x 3 compares; writes only changes)
	local function added(player: Player)
		local ok, err = pcall(writeList, player)
		if not ok then
			warn("[HAC] Leaderboard list create failed: " .. tostring(err))
		end
	end
	Players.PlayerAdded:Connect(added)
	for _, player in Players:GetPlayers() do
		added(player)
	end
	task.spawn(function()
		while true do
			task.wait(LIST_SECONDS)
			Leaderboard.refreshList()
		end
	end)
end

return Leaderboard
