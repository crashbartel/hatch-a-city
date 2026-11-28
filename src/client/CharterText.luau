--!nonstrict
-- M13P3 B71 / M14 M1 (contract M14_PART2 4.2; docs/m14/M1_rebirth_menu.md): PURE words of the Rebirth menu (file and
-- module keep the internal name "Charter"), the Egg Shop's Rebirth strip, the HUD button and the "ready" toast, built
-- ONLY from the server's plan (state.charter = Rules.charterPlan: {next, fee, coins, coinsAfter, canAfford, unlocks =
-- {rows, wallTier, wallName}}), state.rebirths, a reply, and the shared tables the server's plan reads (Tuning.REBIRTH_FEES,
-- Tuning.SHOP[row].rebirths, Walls.TIERS) for the three-step ladder. The one client sum is "coins still needed" = fee -
-- coins. fmt(n, up) = the coin formatter (UI.shortNumber; up = round up, used for the fee and the need). Requires only
-- Shared modules, so a spec can load it in Edit mode (State / UI cannot).
-- Player word: "Rebirth" (noun, and on the button). Internal names stay: the Charter action, state.charter, reply codes.
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared")
local Tuning = require(Shared:WaitForChild("Tuning"))
local Eggs = require(Shared:WaitForChild("Eggs"))
local Shop = require(Shared:WaitForChild("Shop"))
local Walls = require(Shared:WaitForChild("Walls"))

local CharterText = {}

CharterText.WORD = "Rebirth"
CharterText.TITLE = "Rebirth"
-- what Rules' Charter handler leaves untouched (it changes only coins and rebirths; CharterSpec pins every other field)
CharterText.KEEP = "your city, buildings, land, eggs, Books, stamps, City Level, roads and decorations."
-- what it changes: coins = coins - fee (Rules.handlers.Charter); nothing else resets
CharterText.PAY = "only the fee is spent." -- (shown as "Coins: only the fee is spent.")
CharterText.ALL_SIGNED = "Every Rebirth is done!"
CharterText.HOLD = "Hold to Rebirth"
CharterText.FOOTER = "Hold the button for a second to Rebirth."

local function coins(fmt: (number, boolean?) -> string, n: number, up: boolean?): string
	return fmt(n, up) .. (if n == 1 then " coin" else " coins")
end

function CharterText.steps(): number
	return #(Tuning.REBIRTH_FEES or {})
end

-- a Tuning.SHOP row key -> the egg's shop name ("Cyberpunk egg"); the Void row also names its seller
function CharterText.rowName(key: string): string
	local row = Tuning.SHOP[key]
	local name = if row and type(row.egg) == "string" then Eggs.nameOf(row.egg) elseif row and type(row.name) == "string" then row.name else key
	if row and row.vendor == "premium" then
		return "the " .. name .. " at " .. (Shop.VENDORS.premium or "Premium")
	end
	return name
end

-- the short tile caption: the egg's name only ("Cyberpunk egg", "Void egg")
function CharterText.eggName(key: string): string
	local row = Tuning.SHOP[key]
	return if row and type(row.egg) == "string" then Eggs.nameOf(row.egg) else key
end

function CharterText.eggType(key: string): string?
	local row = Tuning.SHOP[key]
	return if row and type(row.egg) == "string" then row.egg else nil
end

-- the rows Rebirth n opens: exactly Rules.charterPlan's rule (SHOP_LADDER order, then Void)
function CharterText.rowsFor(n: number): { string }
	local rows = {}
	for _, k in Tuning.SHOP_LADDER or {} do
		if Tuning.SHOP[k] and Tuning.SHOP[k].rebirths == n then
			table.insert(rows, k)
		end
	end
	if Tuning.SHOP.Void and Tuning.SHOP.Void.rebirths == n then
		table.insert(rows, "Void")
	end
	return rows
end

-- the three-step ladder: { n, fee, feeText, rows, wallName, wallSet, status = "done" | "next" | "later" }.
-- `done` = Rebirths done (state.rebirths); `nxt` = state.charter.next (nil: none offered).
function CharterText.ladder(done: any, nxt: any, fmt: (number, boolean?) -> string): { any }
	local d = tonumber(done) or 0
	local out = {}
	for n, fee in Tuning.REBIRTH_FEES or {} do
		local wt = math.min(n, #Walls.TIERS)
		local tier = Walls.TIERS[wt]
		table.insert(out, {
			n = n,
			title = CharterText.WORD .. " " .. n,
			fee = fee,
			feeText = coins(fmt, fee, true),
			rows = CharterText.rowsFor(n),
			wallName = tier and tier.name or "",
			wallSet = tier and tier.set or nil,
			status = if n <= d then "done" elseif n == nxt then "next" else "later",
		})
	end
	return out
end

CharterText.STATUS = { done = "Done", next = "Next", later = "Later" }

-- "Rebirth level 1 of 3"
function CharterText.levelLine(done: any): string
	local total = CharterText.steps()
	return CharterText.WORD .. " level " .. math.clamp(math.floor(tonumber(done) or 0), 0, total) .. " of " .. total
end

-- every line the menu shows, or { done = true, title, line, level } when no Rebirth is left.
-- rebirths = state.rebirths (the level); missing: plan.next - 1.
function CharterText.view(plan: any, fmt: (number, boolean?) -> string, rebirths: any?): any
	if type(plan) ~= "table" or type(plan.next) ~= "number" or type(plan.fee) ~= "number" then
		local lv = tonumber(rebirths) or CharterText.steps()
		return { done = true, title = CharterText.TITLE, line = CharterText.ALL_SIGNED, level = CharterText.levelLine(lv), done_n = lv }
	end
	local have = tonumber(plan.coins) or 0
	local unlocks = type(plan.unlocks) == "table" and plan.unlocks or {}
	local rows, names = {}, {}
	for _, k in unlocks.rows or {} do
		table.insert(rows, k)
		table.insert(names, CharterText.rowName(k))
	end
	local wall = unlocks.wallName
	local opens = table.clone(names)
	if type(wall) == "string" then
		table.insert(opens, "the " .. wall .. " city wall")
	end
	local tier = type(unlocks.wallTier) == "number" and Walls.TIERS[unlocks.wallTier] or nil
	local lv = tonumber(rebirths) or (plan.next - 1)
	local v = {
		done = false,
		title = CharterText.TITLE,
		n = plan.next,
		level = CharterText.levelLine(lv),
		done_n = lv,
		fee = coins(fmt, plan.fee, true),
		have = coins(fmt, have),
		frac = math.clamp(have / math.max(1, plan.fee), 0, 1),
		canSign = plan.canAfford == true,
		keep = CharterText.KEEP,
		pay = CharterText.PAY,
		rows = rows,
		wallName = if type(wall) == "string" then wall else nil,
		wallSet = tier and tier.set or nil,
		opens = if #opens > 1 then table.concat(opens, ", ", 1, #opens - 1) .. " and " .. opens[#opens] else opens[1] or "",
	}
	-- M14 Part 3 C2 (contract 4.1.3): the gems this Rebirth pays (plan.rewardGems); no line when 0 or missing
	local g = tonumber(plan.rewardGems)
	if g and g > 0 then
		v.gems = math.floor(g)
		v.gemsText = CharterText.gemsWords(v.gems)
	end
	if v.canSign and type(plan.coinsAfter) == "number" then
		v.afterLabel, v.after = "Left after", coins(fmt, plan.coinsAfter)
		v.progress = "Ready! " .. v.after .. " left after"
		v.frac = 1
	else
		v.canSign = false
		v.afterLabel, v.after = "Still needed", coins(fmt, math.max(1, plan.fee - have), true)
		v.progress = "Still needed: " .. v.after
	end
	return v
end

-- the Egg Shop strip: "Rebirth 1: 2.5K coins" (nil when no Rebirth is left)
function CharterText.strip(plan: any, fmt: (number, boolean?) -> string): string?
	if type(plan) ~= "table" or type(plan.next) ~= "number" or type(plan.fee) ~= "number" then
		return nil
	end
	return CharterText.WORD .. " " .. plan.next .. ": " .. coins(fmt, plan.fee, true)
end

-- M14 Part 3 C2: "You earn 60 gems" (the menu's gems line)
function CharterText.gemsWords(n: number): string
	return "You earn " .. tostring(math.floor(n)) .. (if n == 1 then " gem" else " gems")
end

-- after an ok reply: the reply's own numbers ("Rebirth 1 done! 144 coins left."); a settled lost reply has none.
-- M14 Part 3 C2: `gems` = the gems the menu SHOWED for this Rebirth (plan.rewardGems before the hold), never the reply's
-- gemsAdded (nil on a settled reply): "Rebirth 1 done! You earned 60 gems. 144 coins left."
function CharterText.signed(result: any, shown: number, fmt: (number, boolean?) -> string, gems: any?): string
	local n = type(result) == "table" and tonumber(result.charter) or shown
	local left = type(result) == "table" and tonumber(result.coins)
	local g = tonumber(gems)
	local earned = if g and g > 0 then " You earned " .. math.floor(g) .. " gems." else ""
	return CharterText.WORD .. " " .. n .. " done!" .. earned .. (if left then " " .. coins(fmt, left) .. " left." else "")
end

function CharterText.ready(n: number): string
	return CharterText.WORD .. " " .. n .. " is ready! Tap Rebirth to see it."
end

-- the HUD button: visible while a Rebirth is offered or all are done (then it opens the finished menu); hidden only
-- when none is offered and some are left (a place where Rules.CHARTER_OPEN is false). ready = the badge "Ready".
function CharterText.button(plan: any, rebirths: any): (boolean, boolean)
	local offered = type(plan) == "table" and type(plan.next) == "number"
	local allDone = (tonumber(rebirths) or 0) >= CharterText.steps()
	return offered or allDone, offered and plan.canAfford == true
end

return CharterText
