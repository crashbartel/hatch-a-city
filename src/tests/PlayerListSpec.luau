--!nonstrict
-- M14 P3 N1: the player list values (Leaderboard.listValues / LIST) and the City Level badge words
-- (Nameplates.badgeText / keyOf). Usage: require(PlayerListSpec)(Shared) -> { passed, failed, lines }.

type Result = { passed: number, failed: number, lines: { string } }

return function(_Shared: { [string]: any }): Result
	local lines: { string } = {}
	local passed, failed = 0, 0
	local function check(name: string, ok: any, detail: any?)
		if ok then
			passed += 1
			table.insert(lines, "PASS " .. name)
		else
			failed += 1
			table.insert(lines, "FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		end
	end
	local okL, Leaderboard = pcall(function()
		return require(game:GetService("ServerScriptService"):WaitForChild("HAC", 2):WaitForChild("Leaderboard", 2) :: any)
	end)
	local okN, Nameplates = pcall(function()
		return require(game:GetService("ReplicatedStorage"):WaitForChild("HAC", 2):WaitForChild("Client", 2):WaitForChild("Nameplates", 2) :: any)
	end)
	check("Leaderboard module loads", okL, Leaderboard)
	check("Nameplates module loads", okN, Nameplates)
	if not (okL and okN) then
		return { passed = passed, failed = failed, lines = lines }
	end

	-- 1. columns: names, order, keys, priorities (higher first)
	local L = Leaderboard.LIST
	check("three columns", #L == 3)
	check("column names in order", L[1].name == "Coins" and L[2].name == "Gems" and L[3].name == "Rebirth")
	check("column keys", L[1].key == "Coins" and L[2].key == "Gems" and L[3].key == "Rebirths")
	check("priorities descend", L[1].priority > L[2].priority and L[2].priority > L[3].priority)
	check("one second cadence", Leaderboard.LIST_SECONDS == 1)

	-- 2. values from a profile
	local v = Leaderboard.listValues({ coins = 12450, gems = 65, rebirths = 2 })
	check("values", v.Coins == 12450 and v.Gems == 65 and v.Rebirth == 2)
	v = Leaderboard.listValues({ coins = 2500000000, gems = 0, rebirths = 3 })
	check("billions kept exact", v.Coins == 2500000000 and v.Rebirth == 3)
	v = Leaderboard.listValues({ coins = 12.9, gems = 5.5, rebirths = 1.2 })
	check("whole numbers (floor)", v.Coins == 12 and v.Gems == 5 and v.Rebirth == 1)
	local cases = { { "nil", nil }, { "number", 5 }, { "string", "x" }, { "empty", {} } }
	for _, c in cases do
		local z = Leaderboard.listValues(c[2])
		check("not loaded / garbage -> zeros (" .. c[1] .. ")", z.Coins == 0 and z.Gems == 0 and z.Rebirth == 0)
	end
	local bad = Leaderboard.listValues({ coins = 0 / 0, gems = -4, rebirths = "3" })
	check("NaN / negative / string -> 0", bad.Coins == 0 and bad.Gems == 0 and bad.Rebirth == 0)
	local inf = Leaderboard.listValues({ coins = math.huge, gems = 1e300, rebirths = 0 })
	check("inf -> 0, huge -> clamped", inf.Coins == 0 and inf.Gems == Leaderboard.LIST_MAX)
	check("clamp is exact whole", Leaderboard.LIST_MAX == 2 ^ 53 - 1)

	-- 3. badge words
	local B = Nameplates.badgeText
	check("level 1", B(1) == "City Lv 1")
	check("level 37", B(37) == "City Lv 37")
	check("level 7.9 floors", B(7.9) == "City Lv 7")
	check("no entry -> no badge", B(nil) == nil)
	check("level 0 -> no badge", B(0) == nil)
	check("negative -> no badge", B(-3) == nil)
	check("NaN -> no badge", B(0 / 0) == nil)
	check("inf -> no badge", B(math.huge) == nil)
	check("string -> no badge", B("5") == nil)
	check("only digits after 'City Lv '", string.match(B(123) :: string, "^City Lv %d+$") ~= nil)
	check("keyOf", Nameplates.keyOf(42) == "u42" and Nameplates.keyOf(-1) == "u-1" and Nameplates.keyOf("x") == nil)

	return { passed = passed, failed = failed, lines = lines }
end
