--!strict
-- Playtest console (owner, 2026-11-18): typed commands sent by src/client/PlaytestConsole.luau through the remote
-- Main.server.luau creates where src/shared/Playtest.luau allows (Studio, and the private playtest place). Every command
-- runs through Game.debug (each one re-checks Playtest.devPlace) or the real Game.request. On a live server the remote
-- handler refuses every player who is not in ADMINS below.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared")
local Tuning = require(Shared:WaitForChild("Tuning")) :: any
local Land = require(Shared:WaitForChild("Land")) :: any
local Rules = require(script.Parent.Rules) :: any

local Console = {}

-- Live servers of the playtest place: only these Roblox user ids (the owner). Studio: anyone in the session.
local ADMINS: { [number]: boolean } = { [0] = true } -- public copy: the owner's Roblox user id is left out
function Console.allowed(player: Player): boolean
	return game:GetService("RunService"):IsStudio() or ADMINS[player.UserId] == true
end

local MULT: { [string]: number } = { k = 1e3, m = 1e6, b = 1e9, t = 1e12 }
-- "5000", "5k", "2.5m", "1b" -> number (nil when it is not one)
local function amount(s: string?): number?
	local n, suffix = string.match(string.lower(s or ""), "^([%d%.]+)([kmbt]?)$")
	local v = tonumber(n)
	return if v then v * (MULT[suffix :: string] or 1) else nil
end
local UNIT: { [string]: number } = { s = 1, m = 60, h = 3600 }
-- "90", "90s", "10m", "2h" -> seconds
local function seconds(s: string?): number?
	local n, unit = string.match(string.lower(s or ""), "^([%d%.]+)([smh]?)$")
	local v = tonumber(n)
	return if v then v * (UNIT[unit :: string] or 1) else nil
end
assert(amount("2.5m") == 2500000 and amount("x") == nil and seconds("10m") == 600 and seconds("90") == 90, "Console: number parsing")

-- a shop row name in any case ("void", "ArtDeco") -> its egg type; anything else is taken as an egg type
local function eggType(word: string): string
	for row, def in Tuning.SHOP do
		if string.lower(row) == string.lower(word) and def.egg then
			return def.egg
		end
	end
	return word
end

local function rowNames(): string
	local names = table.clone(Tuning.SHOP_LADDER)
	table.insert(names, "Void")
	table.insert(names, "Christmas")
	return string.lower(table.concat(names, ", "))
end

-- a Game.debug / Game.request reply -> one line
local function said(r: any, done: string): string
	return if type(r) == "table" and r.ok == false then "Refused: " .. tostring(r.err) else done
end

local HELP = table.concat({
	"coins <n>          set your coins (5000, 5k, 2.5m, 1b)",
	"gems <n>           set your gems (60, 1k)",
	"rebirth            do the next Rebirth for free (charter works too)",
	"egg <row> [n]      put eggs in your Inventory: %s",
	"building <id> [n]  put buildings in your Inventory (e.g. void_comet_bakery)",
	"roll <id>          your next egg that can hatch <id> hatches it (roll off = clear)",
	"stamps <book> <n>  give Book stamps (e.g. stamps void 25)",
	"skip <time>        jump the clock forward (90, 10m, 2h): eggs warm, income pays",
	"land <1-%d>         buy land up to this level for free",
	"xp <n>             raise City XP to n (more nests)",
	"wall <0-3>         show a wall tier on your plot without a Rebirth",
	"plot <1-6>         move your city to another plot",
	"city <name>        load a saved test city (city alone lists them)",
	"reset              start over as a brand-new player",
	"time day|night|auto   hold the sky (this screen only)",
	"clear              empty this window",
}, "\n")

local COMMANDS: { [string]: (Game: any, player: Player, a: string?, b: string?) -> string } = {
	help = function(): string
		return string.format(HELP, rowNames(), #Tuning.LAND)
	end,
	coins = function(Game, player, a): string
		local n = amount(a)
		if not n then
			return "coins <n>"
		end
		return said(Game.debug.setCoins(player, n), "Coins set to " .. tostring(n))
	end,
	-- M14 P3 S1: the gem balance, through the Studio-only grant (Rules.devGrant setGems; the same Game.debug gate as coins)
	gems = function(Game, player, a): string
		local n = amount(a)
		if not n then
			return "gems <n>"
		end
		n = math.max(0, math.floor(n))
		return said(Game.debug.grant(player, { setGems = n }), "Gems set to " .. tostring(n))
	end,
	charter = function(Game, player): string
		local plan = Rules.charterPlan(Game.debug.getProfile(player))
		if not plan.next then
			return "Every Rebirth is done."
		end
		Game.debug.setCoins(player, plan.coins + plan.fee) -- free: the fee is added first, so the wallet ends where it was
		return said(Game.debug.rebirth(player), "Rebirth " .. plan.next .. " done.")
	end,
	egg = function(Game, player, a, b): string
		local n = math.clamp(math.floor(tonumber(b) or 1), 1, 20)
		if not a then
			return "egg <row> [n]: " .. rowNames()
		end
		return said(Game.debug.grant(player, { shelf = table.create(n, eggType(a)) }), n .. " x " .. eggType(a) .. " egg in your Inventory")
	end,
	building = function(Game, player, a, b): string
		local n = math.clamp(math.floor(tonumber(b) or 1), 1, 50)
		if not a then
			return "building <id> [n]"
		end
		return said(Game.debug.grant(player, { storage = { [a] = n } }), n .. " x " .. a .. " in your Inventory")
	end,
	roll = function(Game, player, a): string
		if not a then
			return "roll <building id> | roll off"
		end
		return said(Game.debug.forceNextRoll(player, if a == "off" then nil else a), if a == "off" then "Forced roll cleared" else "Next matching egg hatches " .. a)
	end,
	stamps = function(Game, player, a, b): string
		local n = amount(b)
		if not (a and n) then
			return "stamps <book> <n>"
		end
		return said(Game.debug.grant(player, { stamps = { [a] = n } }), n .. " " .. a .. " stamps added")
	end,
	skip = function(Game, _player, a): string
		local s = seconds(a)
		if not s then
			return "skip <time> (90, 10m, 2h)"
		end
		return said(Game.debug.advanceClock(s), "Clock moved forward " .. s .. " s")
	end,
	land = function(Game, player, a): string
		local target = tonumber(a)
		if not target or target % 1 ~= 0 or target < 1 or target > #Tuning.LAND then
			return "land <1-" .. #Tuning.LAND .. ">"
		end
		local profile = Game.debug.getProfile(player)
		local level = type(profile.land) == "table" and profile.land.level or 1
		for lv = level + 1, target do
			local price = Land.price(lv, Tuning)
			Game.debug.setCoins(player, (Game.debug.getProfile(player).coins or 0) + price)
			local r = Game.request(player, "BuyLand", { level = lv, price = price, nonce = "console-land-" .. lv .. "-" .. os.clock() })
			if not (type(r) == "table" and r.ok) then
				return "Refused at land " .. lv .. ": " .. tostring(type(r) == "table" and r.err)
			end
			task.wait(0.6) -- Game's request gate refuses requests sent faster
		end
		return "Land level " .. math.max(level, target) .. (if target < level then " (land only goes up)" else "")
	end,
	xp = function(Game, player, a): string
		local n = amount(a)
		if not n then
			return "xp <n>"
		end
		return said(Game.debug.cityXp(player, n), "City XP is at least " .. n)
	end,
	wall = function(Game, player, a): string
		return said(Game.debug.wall(player, tonumber(a)), "Wall tier " .. tostring(tonumber(a) or 0))
	end,
	plot = function(Game, player, a): string
		return said(Game.debug.assignPlot(player, tonumber(a)), "Moved to plot " .. tostring(a))
	end,
	city = function(Game, player, a): string
		local r = Game.debug.loadFixture(player, a)
		if type(r) == "table" and r.err == "unknown_fixture" then
			return "Saved test cities: " .. table.concat(r.names, ", ")
		end
		return said(r, "Loaded " .. tostring(a))
	end,
	reset = function(Game, player): string
		return said(Game.debug.resetProfile(player), "Started over as a new player")
	end,
}
COMMANDS.rebirth = COMMANDS.charter -- M14 M1: the player word; `charter` stays as the same command

-- one typed line from `player` -> the text the console shows
function Console.run(Game: any, player: Player, line: any): string
	if type(line) ~= "string" or #line > 200 or not Game.debug then
		return "Not available"
	end
	local words = string.split((string.gsub(line, "^%s+", "")), " ")
	local fn = COMMANDS[string.lower(words[1] or "")]
	if not fn then
		return "Unknown command. Type help"
	end
	if Game.debug.sessionLog then
		pcall(Game.debug.sessionLog, player, "note", "console", line) -- playtest log: this session had console help
	end
	local ok, out = pcall(fn, Game, player, if words[2] ~= "" then words[2] else nil, if words[3] ~= "" then words[3] else nil)
	return if ok then out else "Error: " .. tostring(out)
end

return Console
