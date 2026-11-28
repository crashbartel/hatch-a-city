--!strict
-- Hatch a City: coin income (docs/ECONOMY_PASS.md). Pure module: no services and no requires; the modules it
-- needs (Buildings, Joy, Tuning) are passed in, so tests can hand it stubs. Lives at ReplicatedStorage.HAC.Shared.Economy.
--
-- Rules:
--  * Every PLACED building (profile.plot.items) earns Tuning.INCOME_PER_MIN[rarity] coins per minute,
--    x Tuning.THEME_INCOME[theme] (M13 B40, D4: a theme not listed reads 1)
--    x (1 + INCOME_STAR_BONUS x stars), stars from Joy.compute (Neighbor Likes, 0..3). Stored buildings
--    (profile.storage) and decor (profile.plot.decor, or any non-building id in items) earn 0.
--  * A rarity Tuning does not know (a future tier) earns the HIGHEST known INCOME_PER_MIN rate instead of erroring.
--  * Rates are computed in whole milli-coins per minute (math.round), so 10 x 1.6 is exactly 16 and sums never drift.
--  * accrue uses the layout as it is at the moment of the call: callers accrue BEFORE changing the layout.
--
-- Remainder design (deliberate, see docs/ECONOMY_SIM.md): the fraction of a coin not yet paid is kept in an
-- explicit profile field `incomeRemainder` (a number in [0, 1), coins), and `incomeAt` is always set to `now`.
-- This is exact whatever the layout does between calls (a remainder carried as unpaid TIME in incomeAt would be
-- re-priced at the next layout's rate, and lost when the rate drops to 0). A missing field reads as 0 and is
-- written by the first accrue, so old saves need no migration (Rules.migrate may still set it to 0).
--
-- Offline rule (online == false): a gap of OFFLINE_GRACE_SECONDS or more pays rate x OFFLINE_INCOME_RATE for at
-- most OFFLINE_INCOME_CAP_SECONDS; a shorter gap (reconnect blip) pays the online rate. Online accrual has no cap.
-- M13 B40 (D3): no wallet cap. (D6): profile.incomeLegacy (old-city top-up, coins per minute, set once by Rules.migrate)
-- is added to the layout's rate everywhere a profile's income is used: Economy.rateOf, accrue, timeToAfford.
-- AccrueResult.capped stays in the type and is always false.

export type AccrueResult = { earned: number, seconds: number, offline: boolean, capped: boolean }

local Economy = {}

-- Snap tolerance in coins: absorbs binary rounding (1.6666... x 3 = 1.9999999999999998) so 5 s ticks sum exactly.
local EPS = 1e-7

local function num(v: any, default: number): number
	if type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge then
		return v
	end
	return default
end

local function highestRate(Tuning: any): number
	local best = 0
	for _, v in Tuning.INCOME_PER_MIN do
		if type(v) == "number" and v > best then
			best = v
		end
	end
	return best
end

local function rarityRate(rarity: any, Tuning: any): number
	local v = Tuning.INCOME_PER_MIN[rarity]
	if type(v) == "number" then
		return v
	end
	return highestRate(Tuning)
end

-- M13 B40 (D4): the theme factor of a building (1 when Tuning has no THEME_INCOME or does not list the theme)
local function themeFactor(b: any, Tuning: any): number
	local t = Tuning.THEME_INCOME
	local v = if type(t) == "table" then t[b.theme] else nil
	return if type(v) == "number" and v > 0 then v else 1
end

-- Coins per minute of one building with 0 stars (rarity x theme): the client card line reads this.
function Economy.baseRate(b: any, Tuning: any): number
	return rarityRate(b.rarity, Tuning) * themeFactor(b, Tuning)
end

-- Whole milli-coins per minute for every index of `items` (0 for anything that is not a building).
-- oldRules (M13 B40, D6 only): the pre-M13 rule (rarity rate, no theme factor, decoration Likes counted).
local function milliPerItem(items: { any }, Buildings: any, Joy: any, Tuning: any, oldRules: boolean?): { [number]: number }
	local out: { [number]: number } = {}
	if #items == 0 then
		return out
	end
	local stars = Joy.compute(items, oldRules).stars
	local bonus = Tuning.INCOME_STAR_BONUS
	for i, it in items do
		local b = Buildings.byId[it.id]
		if b ~= nil then
			local s = num(stars[i], 0)
			local rate = if oldRules then rarityRate(b.rarity, Tuning) else Economy.baseRate(b, Tuning)
			out[i] = math.round(rate * 1000 * (1 + bonus * s))
		else
			out[i] = 0
		end
	end
	return out
end

local function totalMilli(items: { any }, Buildings: any, Joy: any, Tuning: any, oldRules: boolean?): number
	local sum = 0
	for _, m in milliPerItem(items, Buildings, Joy, Tuning, oldRules) do
		sum += m
	end
	return sum
end

local function itemsOf(profile: any): { any }
	local plot = profile.plot
	if type(plot) == "table" and type(plot.items) == "table" then
		return plot.items
	end
	return {}
end

-- Coins per minute of the whole layout (online rate), without a profile's top-up.
function Economy.ratePerMinute(items: { any }, Buildings: any, Joy: any, Tuning: any): number
	return totalMilli(items, Buildings, Joy, Tuning) / 1000
end

-- M13 B40 (D6): the same layout under the pre-M13 rule (Rules.migrate computes the old-city top-up from it).
function Economy.oldRatePerMinute(items: { any }, Buildings: any, Joy: any, Tuning: any): number
	return totalMilli(items, Buildings, Joy, Tuning, true) / 1000
end

-- M13 B40 (D6): the profile's old-city top-up in whole milli-coins per minute (0 when none or damaged).
local function legacyMilli(profile: any): number
	local v = num(profile.incomeLegacy, 0)
	return if v > 0 then math.round(v * 1000) else 0
end

-- THE income of a profile in coins per minute: placed layout + old-city top-up. Every display and goal reward uses it.
function Economy.rateOf(profile: any, Shared: { [string]: any }): number
	return (totalMilli(itemsOf(profile), Shared.Buildings, Shared.Joy, Shared.Tuning) + legacyMilli(profile)) / 1000
end

-- Coins per minute per item index (same indices as `items`; 0 for non-buildings). Sums to ratePerMinute.
function Economy.perItem(items: { any }, Buildings: any, Joy: any, Tuning: any): { [number]: number }
	local out: { [number]: number } = {}
	for i, m in milliPerItem(items, Buildings, Joy, Tuning) do
		out[i] = m / 1000
	end
	return out
end

-- Brings coins / lifetimeCoins / incomeRemainder / incomeAt up to `now`. Idempotent for the same `now`.
-- Shared must hold Buildings, Joy and Tuning.
function Economy.accrue(profile: any, now: number, online: boolean, Shared: { [string]: any }): AccrueResult
	local Tuning, Buildings, Joy = Shared.Tuning, Shared.Buildings, Shared.Joy
	local result: AccrueResult = { earned = 0, seconds = 0, offline = false, capped = false }

	-- normalise the wallet fields (missing, NaN, negative or fractional values from old or damaged saves)
	local coins = math.max(0, math.floor(num(profile.coins, 0)))
	local lifetime = math.max(0, math.floor(num(profile.lifetimeCoins, 0)))
	local rem = num(profile.incomeRemainder, 0)
	if rem < 0 or rem >= 1 then
		rem = 0
	end
	profile.coins, profile.lifetimeCoins, profile.incomeRemainder = coins, lifetime, rem

	if type(now) ~= "number" or now ~= now then
		return result
	end
	local at = profile.incomeAt
	if type(at) ~= "number" or at ~= at or at > now then
		-- first call, or clock skew (incomeAt in the future): count from now, pay nothing
		profile.incomeAt = now
		return result
	end
	local elapsed = now - at
	if elapsed <= 0 then
		return result
	end
	result.seconds = elapsed

	local paidSeconds, factor = elapsed, 1
	if not online and elapsed >= Tuning.OFFLINE_GRACE_SECONDS then
		paidSeconds = math.min(elapsed, Tuning.OFFLINE_INCOME_CAP_SECONDS)
		factor = Tuning.OFFLINE_INCOME_RATE
		result.offline = true
	end

	local milli = totalMilli(itemsOf(profile), Buildings, Joy, Tuning) + legacyMilli(profile)
	local total = rem + milli * factor * paidSeconds / 60000
	local added = math.floor(total + EPS)
	local newRem = total - added
	if newRem < EPS then
		newRem = 0
	end

	profile.coins = coins + added
	profile.lifetimeCoins = lifetime + added
	profile.incomeRemainder = newRem
	profile.incomeAt = now
	result.earned = added
	return result
end

-- Seconds until the wallet holds `price` at the current ONLINE rate, counted from profile.incomeAt (call after
-- accrue). 0 when already affordable; math.huge when the rate is 0.
function Economy.timeToAfford(profile: any, price: number, Shared: { [string]: any }): number
	local coins = math.max(0, math.floor(num(profile.coins, 0)))
	local rem = num(profile.incomeRemainder, 0)
	if rem < 0 or rem >= 1 then
		rem = 0
	end
	local need = price - coins - rem
	if need <= 0 then
		return 0
	end
	local milli = totalMilli(itemsOf(profile), Shared.Buildings, Shared.Joy, Shared.Tuning) + legacyMilli(profile)
	if milli <= 0 then
		return math.huge
	end
	return need * 60000 / milli
end

return Economy
