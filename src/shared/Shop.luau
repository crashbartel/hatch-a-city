--!strict
-- Hatch a City egg shop: pure rules (docs/ECONOMY_PASS.md "Pure modules"). NO services, NO math.random, NO Random.
-- Owner: E2. Lives at ReplicatedStorage.HAC.Shared.Shop. Mirror: tools/shop_sim.py (same numbers; see docs/SHOP_NOTES.md).
--
-- Windows: index = floor(now / SHOP_WINDOW_SECONDS), the same everywhere (every server, every player), so the stock is
-- shared and the countdown is literally true. Stock per window comes from a deterministic 32-bit integer hash of
-- (window index, family name, salt). It is completely separate from hatch odds (Eggs.roll) and from the server's ctx.rand.
--
-- Hash (identical in Luau doubles and Python ints):
--   mul32(a, b)  = a * b mod 2^32, computed as ((a * bh) mod 2^16) * 2^16 + a * bl, with b = bh * 2^16 + bl.
--                  a < 2^32, bh, bl < 2^16 -> a * bh < 2^48, a * bl < 2^48, sum < 2^48 + 2^32 < 2^49.
--   fmix32(h)    = murmur3 finaliser: h ^= h >> 16; h = mul32(h, 0x85EBCA6B); h ^= h >> 13; h = mul32(h, 0xC2B2AE35); h ^= h >> 16
--   nameHash(s)  = fold over the UTF-8 bytes: h = (h * 31 + byte) mod 2^32       (h * 31 + 255 < 2^37)
--   hash32(i, f, salt) = fmix32(fmix32(fmix32(SEED ^ (i mod 2^32)) ^ nameHash(f)) ^ salt)
--   Every value handed to bit32 is an integer in [0, 2^32): `i mod 2^32` uses Luau's floored modulo, so a negative
--   index maps into range exactly like Python's %. The largest intermediate anywhere is < 2^49 (exact in doubles).
--
-- Lineup: a family is present when hash32(i, f, SALT_PRESENCE) < chance * 2^32 (chance 1.00 is therefore ALWAYS present:
-- the hash is at most 2^32 - 1). On top of that the cheapest family (lowest base, then name: Suburban) is forced
-- present, so "one affordable egg in every window" holds from the code, not from the tuning or from luck.
-- Quantity = lo + hash32(i, f, SALT_QTY) mod (hi - lo + 1), lo >= 1.
--
-- Profile fields read/written: profile.coins, profile.gems (gem rows, M14 P3), profile.shop = {window, bought = {[family] = n}, count = {[family] = n}}.
-- `bought` is the allowance used inside `shop.window`; when the current window differs it counts as 0 (view and canBuy
-- never mutate; applyPurchase rolls it over). Missing or garbage fields read as 0 (old saves before migration).
--
-- Free-build pass (worker 10, docs/FREEBUILD_PASS.md section 1): "families" below are the Tuning.SHOP keys, i.e. shop
-- ROWS. The rows are Tuning.SHOP_LADDER (Suburban, Contemporary, Cyberpunk, Victorian, ArtDeco, Medieval, Japanese,
-- Industrial); nothing here hard-codes a price, chance, quantity or step. RETIRED row keys (Shop.RETIRED_KEYS: the
-- classic Green / Home / Shop and the Suburban-pass Garden .. Seaside) are never a valid row, even if a stale Tuning
-- still lists one, and no row may sell a retired or starter egg (Eggs.isRetired / isStarter): resolveKey returns nil,
-- canBuy says "bad_family", lineup / view / families skip them. Shop.migrateKeys moves any retired-key history out of
-- profile.shop into profile.shopLegacy, untouched, and never adds it onto a new row (see there).
-- The anchor (always in stock) is "the cheapest valid row" (Suburban), the display order is Shop.rows (Tuning ladder
-- order, unknown keys last by price). Shop.view also describes each row for the panel (egg name, theme, NEXT price,
-- first-egg-aware hatch time, top rarity, hasCelestial, odds by rarity and by building, collection progress, stamps and
-- the cheapest missing pick); those reads need Eggs, Buildings and Blueprint (siblings in Shared) and never touch the
-- hash, lineup or price maths above.
-- M10 (A25, R-X1 / R-X2): a SEASONAL row (Tuning.SHOP[k].event = "<name>", the Christmas egg) is a normal valid row
-- (families, rows, resolveKey, price, lifetime count) that is offered only in a window whose START time the event covers
-- (Events.active(name, idx * SHOP_WINDOW_SECONDS, T)): outside it the row is in no lineup and no view, and canBuy /
-- applyPurchase say "bad_family". Other rows' hashes, the anchor and the order are unchanged.
-- M14 P3 S1 (contract M14_PART3 4.1.4, earned gems): a row is priced EITHER in coins (`base`, optional `step` /
-- `stepsMax`: the climbing price above) OR in earned gems (`gems` = a whole number >= 1, flat: no climb inside a window or
-- over purchases), never both (a row with both, or neither, is not a valid row). Shop.currency(row) says which. A gem row
-- reads and charges profile.gems (never coins; a coin row never touches gems) and is refused "not_enough_gems" when
-- short. Gem rows sort after every coin row (families / rows / the anchor stay coin rows); stock, the Rebirth gate, the
-- event gate, vendors, odds and the per-window allowance work exactly as for coin rows. view rows carry `currency`
-- ("coins" | "gems"): `price` / `nextPrice` are in that currency (a gem row: its flat gem price, both the same).

local Eggs = require(script.Parent.Eggs)
local Buildings = require(script.Parent.Buildings)
local Blueprint = require(script.Parent.Blueprint)
local Events = require(script.Parent.Events)

local Shop = {}

-- The display ladder when a Tuning has no SHOP_LADDER (the live Tuning has one; Shop.rows prefers it).
Shop.LADDER = { "Suburban", "Contemporary", "Cyberpunk", "Victorian", "ArtDeco", "Medieval", "Japanese", "Industrial" }
-- Row keys that are gone for good: the classic rows and the Suburban-pass rows (their eggs are retired, never sold).
Shop.RETIRED_KEYS = { "Green", "Home", "Shop", "Garden", "Cottage", "Market", "Storybook", "WildWest", "Modern", "Seaside" }
local RETIRED_KEY: { [string]: boolean } = {}
for _, k in Shop.RETIRED_KEYS do
	RETIRED_KEY[k] = true
end
-- Kept for older readers (Boards / QA used it to map an old key onto a renamed row): nothing renames any more.
Shop.LEGACY_KEYS = {} :: { [string]: string }

function Shop.isRetiredKey(key: any): boolean
	return type(key) == "string" and RETIRED_KEY[key] == true
end

local TWO32 = 4294967296
local TWO16 = 65536
local SEED = 0x2545F491
local M1 = 0x85EBCA6B
local M2 = 0xC2B2AE35
local SALT_PRESENCE = 0x68E31DA4
local SALT_QTY = 0xB5297A4D

-- canBuy error priority (first failing check wins), exposed for the UI.
-- (M13P3 B72: the M13P2 "coming soon" row state and `coming_soon` error are gone: the Void row is sold.)
-- M14 P3 S1: "not_enough_gems" is the gem row's last check (the same place "not_enough_coins" has for a coin row).
Shop.ERRORS = { "bad_family", "locked", "not_in_stock", "limit_reached", "shelf_full", "not_enough_coins", "not_enough_gems" }
-- Offer states in Shop.view (UI words: "n left" / "Sold out" / "Not today" / "Opens after rebirth n").
Shop.STATES = { "in_stock", "sold_out", "not_this_time", "locked" }

-- hash ---------------------------------------------------------------------------------------

local function mul32(a: number, b: number): number
	local bl = b % TWO16
	local bh = (b - bl) / TWO16
	return ((a * bh) % TWO16 * TWO16 + a * bl) % TWO32
end

local function fmix32(h: number): number
	h = bit32.bxor(h, bit32.rshift(h, 16))
	h = mul32(h, M1)
	h = bit32.bxor(h, bit32.rshift(h, 13))
	h = mul32(h, M2)
	h = bit32.bxor(h, bit32.rshift(h, 16))
	return h
end

local function nameHash(s: string): number
	local h = 0
	for i = 1, #s do
		h = (h * 31 + string.byte(s, i)) % TWO32
	end
	return h
end

local function hash32(idx: number, family: string, salt: number): number
	local h = fmix32(bit32.bxor(SEED, idx % TWO32))
	h = fmix32(bit32.bxor(h, nameHash(family)))
	h = fmix32(bit32.bxor(h, salt))
	return h
end
Shop._hash32 = hash32 -- exposed for the parity test only
Shop.SALT_PRESENCE = SALT_PRESENCE
Shop.SALT_QTY = SALT_QTY

-- helpers ------------------------------------------------------------------------------------

local function finite(v: any): boolean
	return type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge
end

-- a saved counter: finite number, floored, never below 0; anything else is 0
local function counter(v: any): number
	if not finite(v) then
		return 0
	end
	return math.max(0, math.floor(v))
end

local function shopTable(T: any): { [string]: any }
	local s = T and T.SHOP
	return if type(s) == "table" then s else {}
end

-- M14 P3 S1: a row's gem price (a whole number >= 1), or nil when the row has no usable `gems` field
local function gemPrice(d: any): number?
	local g = if type(d) == "table" then d.gems else nil
	return if finite(g) and g >= 1 and g == math.floor(g) then g else nil
end

-- exactly one price: a coin row (positive `base`, no `gems` field) or a gem row (valid `gems`, no `base` field)
local function pricedOnce(d: any): boolean
	if d.gems == nil then
		return finite(d.base) and d.base > 0
	end
	return d.base == nil and gemPrice(d) ~= nil
end
Shop.pricedOnce = function(d: any): boolean
	return type(d) == "table" and pricedOnce(d)
end

-- A sellable row: exactly one price (coins or gems), an egg type string, the key not retired, the egg neither retired
-- nor a starter. (An egg type the catalogue does not know still lists: a future row shows its price and stock with the
-- name "Egg".)
local function validDef(d: any, key: any): boolean
	if not (type(key) == "string" and type(d) == "table" and type(d.egg) == "string" and pricedOnce(d)) then
		return false
	end
	if RETIRED_KEY[key] or Eggs.isRetired(d.egg) or Eggs.isStarter(d.egg) then
		return false
	end
	return true
end

local function defOf(family: any, T: any): any
	if type(family) ~= "string" then
		return nil
	end
	local d = shopTable(T)[family]
	return if validDef(d, family) then d else nil
end

local function qtyRange(d: any): (number, number)
	local q = d.qty
	local lo = if type(q) == "table" and finite(q[1]) then math.floor(q[1]) else 1
	local hi = if type(q) == "table" and finite(q[2]) then math.floor(q[2]) else lo
	lo = math.max(1, lo)
	hi = math.max(lo, hi)
	return lo, hi
end

local function windowSeconds(T: any): number
	local w = T and T.SHOP_WINDOW_SECONDS
	assert(finite(w) and w > 0, "Shop: Tuning.SHOP_WINDOW_SECONDS must be a positive number")
	return w
end

-- a seasonal row whose event is off for window idx (decided at the window's start, so a window never changes mid-way)
local function eventOff(d: any, idx: number, T: any): boolean
	return d.event ~= nil and not Events.active(d.event, idx * windowSeconds(T), T)
end

-- public: windows ------------------------------------------------------------------------------

function Shop.windowIndex(now: number, T: any): number
	local w = windowSeconds(T)
	local idx = math.floor(now / w)
	-- correct a one-off from division rounding right at a boundary, so idx * w <= now < (idx + 1) * w exactly
	if idx * w > now then
		idx -= 1
	elseif (idx + 1) * w <= now then
		idx += 1
	end
	return idx
end

function Shop.windowEndsAt(now: number, T: any): number
	return (Shop.windowIndex(now, T) + 1) * windowSeconds(T)
end

-- Every valid family in Tuning.SHOP, in a stable order: coin rows by base price ascending, then name; then gem rows (M14
-- P3) by gem price, then name. Display order and the "cheapest family" anchor both come from here; nothing assumes
-- exactly three families.
function Shop.families(T: any): { string }
	local shop = shopTable(T)
	local out: { string } = {}
	for f, d in shop do
		if validDef(d, f) then
			table.insert(out, f :: string)
		end
	end
	table.sort(out, function(a: string, b: string): boolean
		local ga, gb = gemPrice(shop[a]), gemPrice(shop[b])
		if (ga ~= nil) ~= (gb ~= nil) then
			return ga == nil -- coin rows first
		end
		local ba, bb = ga or shop[a].base, gb or shop[b].base
		if ba ~= bb then
			return ba < bb
		end
		return a < b
	end)
	return out
end

-- The ladder a Tuning declares: T.SHOP_LADDER (strings) when present, else Shop.LADDER.
local function ladderOf(T: any): { string }
	local l = T and T.SHOP_LADDER
	if type(l) == "table" and #l > 0 then
		local out: { string } = {}
		for _, k in l do
			if type(k) == "string" then
				table.insert(out, k)
			end
		end
		return out
	end
	return Shop.LADDER
end

-- Every valid row in DISPLAY order: exactly the ladder (Tuning.SHOP_LADDER) order for the rows it names, then any other
-- valid key by base price, then name. Retired / invalid keys never appear. The lineup anchor is NOT taken from here
-- (Shop.families()[1] is: the cheapest row).
function Shop.rows(T: any): { string }
	local valid: { [string]: boolean } = {}
	local rest = Shop.families(T) -- base, then name
	for _, f in rest do
		valid[f] = true
	end
	local out: { string } = {}
	local used: { [string]: boolean } = {}
	for _, k in ladderOf(T) do
		if valid[k] and not used[k] then
			used[k] = true
			table.insert(out, k)
		end
	end
	for _, f in rest do
		if not used[f] then
			table.insert(out, f)
		end
	end
	return out
end

-- The row key a client-sent key means: the key itself when it is a valid row of this Tuning, else nil. A retired key
-- (an old client sending "Green" / "Garden" / "Seaside") is ALWAYS nil, even if a stale Tuning still lists it: no old
-- key resolves to a new row and none sells a retired egg (Rules then fails with bad_family via Shop.canBuy).
function Shop.resolveKey(key: any, T: any): string?
	if type(key) ~= "string" or RETIRED_KEY[key] then
		return nil
	end
	if defOf(key, T) ~= nil then
		return key
	end
	return nil
end

-- Save migration (Rules.migrate calls it on every load, with the whole profile). Free-build contract
-- (docs/FREEBUILD_PASS.md section 1): old shop purchase history moves to `profile.shopLegacy` UNTOUCHED and never
-- affects the new rows. For every retired key (Shop.RETIRED_KEYS) found in profile.shop.count / profile.shop.bought:
--   profile.shopLegacy = { window = <shop.window when first moved>, count = {[oldKey] = v}, bought = {[oldKey] = v} }
-- The value is copied exactly as saved (garbage included: it is history, not a counter any more) and the key is removed
-- from profile.shop, so the new rows keep exactly what they had and gain nothing. If shopLegacy already holds that key
-- (should not happen) the saved value is left where it is, so nothing is ever overwritten or lost. A non-table
-- shopLegacy is never replaced (then nothing moves). Retired keys are retired whatever Tuning says, so `T` is unused
-- (kept for the old signature). Idempotent: a second run finds no retired key and changes nothing. Returns true when
-- something moved.
-- Location: profile.shopLegacy (the contract name). It needs no Rules edit: Rules.migrate already passes the profile, and
-- Rules' zeroCounts only repairs shop.bought / shop.count, so a top-level field is never touched by it.
function Shop.migrateKeys(profile: any, T: any): boolean
	local shop = if type(profile) == "table" then profile.shop else nil
	if type(shop) ~= "table" then
		return false
	end
	local function hasRetired(t: any): boolean
		if type(t) ~= "table" then
			return false
		end
		for k in t do
			if RETIRED_KEY[k] then
				return true
			end
		end
		return false
	end
	if not (hasRetired(shop.count) or hasRetired(shop.bought)) then
		return false
	end
	local legacy = profile.shopLegacy
	if legacy == nil then
		legacy = { window = shop.window, count = {}, bought = {} }
		profile.shopLegacy = legacy
	elseif type(legacy) ~= "table" then
		return false
	end
	local changed = false
	for _, field in { "count", "bought" } do
		local src = shop[field]
		if type(src) == "table" then
			local dst = legacy[field]
			if dst == nil then
				dst = {}
				legacy[field] = dst
			end
			if type(dst) == "table" then
				for _, k in Shop.RETIRED_KEYS do
					if src[k] ~= nil and dst[k] == nil then
						dst[k] = src[k]
						src[k] = nil
						changed = true
					end
				end
			end
		end
	end
	if changed and legacy.window == nil then
		legacy.window = shop.window
	end
	return changed
end

-- {[family] = {egg, qty}} for this window; absent families are simply missing.
function Shop.lineup(windowIndex: number, T: any): { [string]: { egg: string, qty: number } }
	local idx = if finite(windowIndex) then math.floor(windowIndex) else 0
	local shop = shopTable(T)
	local fams = Shop.families(T)
	local anchor = fams[1]
	local out: { [string]: { egg: string, qty: number } } = {}
	for _, f in fams do
		local d = shop[f]
		local chance = if finite(d.chance) and d.chance > 0 then d.chance else 0
		local present = not eventOff(d, idx, T) and (f == anchor or hash32(idx, f, SALT_PRESENCE) < chance * TWO32)
		if present then
			local lo, hi = qtyRange(d)
			out[f] = { egg = d.egg, qty = lo + hash32(idx, f, SALT_QTY) % (hi - lo + 1) }
		end
	end
	return out
end

-- public: price --------------------------------------------------------------------------------

-- M14 P3 S1: "gems" for a gem row, "coins" for a coin row (the currency Shop.price is in). Errors on an unknown family.
function Shop.currency(family: string, T: any): string
	local d = defOf(family, T)
	assert(d ~= nil, "Shop.currency: unknown family " .. tostring(family))
	return if gemPrice(d) ~= nil then "gems" else "coins"
end

-- base x (1 + PRICE_STEP x min(count, PRICE_STEPS_MAX)), rounded to the nearest PRICE_ROUND_TO (floor(x / r + 0.5) * r,
-- no banker's rounding), at least one PRICE_ROUND_TO. Non-decreasing in count; constant from PRICE_STEPS_MAX on.
-- Errors on an unknown family (never returns a "free" 0).
-- A Tuning.SHOP entry may override the ladder for its family with its own `step` and/or `stepsMax` (themes pass:
-- expensive themed eggs need a steeper ladder than the classic 12 % x 15); a missing or invalid override falls back to
-- the global PRICE_STEP / PRICE_STEPS_MAX, so entries without them behave exactly as before.
-- M14 P3 S1: a gem row's price is its `gems`, flat (lifetimeCount and every step rule are ignored), in gems.
function Shop.price(family: string, lifetimeCount: number, T: any): number
	local d = defOf(family, T)
	assert(d ~= nil, "Shop.price: unknown family " .. tostring(family))
	local g = gemPrice(d)
	if g ~= nil then
		return g
	end
	local stepsMax = if finite(d.stepsMax) and d.stepsMax >= 0 then counter(d.stepsMax) else counter(T.PRICE_STEPS_MAX)
	local stepSrc = if finite(d.step) and d.step >= 0 then d.step else T.PRICE_STEP
	local step = if finite(stepSrc) and stepSrc > 0 then stepSrc else 0
	local roundTo = if finite(T.PRICE_ROUND_TO) and T.PRICE_ROUND_TO >= 1 then T.PRICE_ROUND_TO else 1
	local n = math.min(counter(lifetimeCount), stepsMax)
	local raw = d.base * (1 + step * n)
	local p = math.floor(raw / roundTo + 0.5) * roundTo
	return math.max(p, roundTo)
end

-- profile reads (never mutate) -------------------------------------------------------------------

local function readCounts(profile: any, family: string, idx: number): (number, number)
	local shop = if type(profile) == "table" then profile.shop else nil
	if type(shop) ~= "table" then
		return 0, 0
	end
	local count = if type(shop.count) == "table" then counter(shop.count[family]) else 0
	local bought = 0
	if shop.window == idx and type(shop.bought) == "table" then
		bought = counter(shop.bought[family])
	end
	return bought, count
end

-- The price this profile pays for its next egg of `family` (the same number view shows and applyPurchase charges).
-- For Rules' `price_changed` check: compare the client's payload.price with this BEFORE applyPurchase. Errors on an
-- unknown family, like Shop.price.
function Shop.priceFor(profile: any, family: string, T: any): number
	local _, count = readCounts(profile, family, -1)
	return Shop.price(family, count, T)
end

local function readCoins(profile: any): number
	local c = if type(profile) == "table" then profile.coins else nil
	return if finite(c) and c > 0 then c else 0
end

-- M14 P3 S1: the gem balance (missing / garbage reads 0, a fraction rounds down: never more than the save holds)
local function readGems(profile: any): number
	local g = if type(profile) == "table" then profile.gems else nil
	return if finite(g) and g > 0 then math.floor(g) else 0
end
Shop.readGems = readGems

-- M13 B41 (D1): rebirths a row needs (Tuning.SHOP[row].rebirths, missing reads 0) and the profile has (missing /
-- garbage reads 0). A row is locked while it needs more than the profile has.
local function unlockOf(d: any): number
	return counter(d.rebirths)
end

local function isLocked(profile: any, d: any): boolean
	return unlockOf(d) > counter(if type(profile) == "table" then profile.rebirths else nil)
end

-- Everything canBuy and applyPurchase decide, in the fixed error order (shelf is skipped when shelfCap is nil).
local function evaluate(profile: any, family: any, now: number, shelfCount: any, shelfCap: number?, T: any): (string?, any)
	local d = defOf(family, T)
	if d == nil then
		return "bad_family", nil
	end
	local idx = Shop.windowIndex(now, T)
	if eventOff(d, idx, T) then
		return "bad_family", nil -- a seasonal row outside its event ("That egg isn't in the shop now")
	end
	if isLocked(profile, d) then
		return "locked", nil -- M13 B41 (D1): needs more rebirths
	end
	local offer = Shop.lineup(idx, T)[family]
	if offer == nil then
		return "not_in_stock", nil
	end
	local bought, count = readCounts(profile, family, idx)
	if bought >= offer.qty then
		return "limit_reached", nil
	end
	if shelfCap ~= nil and not (finite(shelfCount) and shelfCount < shelfCap) then
		return "shelf_full", nil
	end
	local price = Shop.price(family, count, T)
	if gemPrice(d) ~= nil then
		local gems = readGems(profile) -- M14 P3 S1: a gem row reads gems only
		if gems < price then
			return "not_enough_gems", nil
		end
		return nil, { idx = idx, price = price, gems = gems, currency = "gems" }
	end
	local coins = readCoins(profile)
	if coins < price then
		return "not_enough_coins", nil
	end
	return nil, { idx = idx, price = price, coins = coins, currency = "coins" }
end

-- public: view / canBuy / applyPurchase -----------------------------------------------------------

-- What a row's egg is "about" (pure reads of the catalogue and the profile; never mutates). nil fields when the egg is
-- not a known egg type (a garbage / future Tuning row still lists with its price and stock).
local function describe(profile: any, egg: any, T: any): any
	local et = if type(egg) == "string" then Eggs.types[egg] else nil
	if et == nil then
		return { name = "Egg" }
	end
	local p = if type(profile) == "table" then profile else {}
	local owned = if type(p.owned) == "table" then p.owned else {}
	local stamps = if type(p.stamps) == "table" then p.stamps else {}
	-- first-egg-aware hatch time (the same rule as Rules.LoadCradle: the promise key is Eggs.firstKey)
	local key = Eggs.firstKey(egg)
	local frd = if type(p.firstRandomDone) == "table" then p.firstRandomDone else {}
	local firstDone = key == nil or frd[key] == true
	-- the pool: every building the egg can roll
	local pool: { string } = {}
	local have = 0
	local topId: string? = nil
	local celestial = false
	for _, w in et.weights do
		local b = Buildings.byId[w.id]
		if b and w.weight > 0 then
			table.insert(pool, w.id)
			if owned[w.id] == true then
				have += 1
			end
			if b.rarity == "Celestial" then
				celestial = true
			end
			if topId == nil or Buildings.rarityRank(b.rarity) > Buildings.rarityRank(Buildings.byId[topId :: string].rarity) then
				topId = w.id
			end
		end
	end
	local odds = Eggs.displayOdds(egg)
	for _, row in odds.byBuilding do
		local b = Buildings.byId[row.id]
		row.name = if b then b.name else row.id
		row.owned = owned[row.id] == true
	end
	local book = if pool[1] then Blueprint.bookOf(pool[1]) else nil
	local bookHave = if book and type(stamps[book]) == "number" and stamps[book] == stamps[book] then math.max(0, stamps[book]) else 0
	local pick = if book then Blueprint.cheapestMissing(book, owned, T) else nil
	if pick then
		local b = Buildings.byId[pick.id]
		pick.name = if b then b.name else pick.id
		pick.need = math.max(0, pick.cost - bookHave)
		-- "about n more eggs" (docs/RESEARCH_EGG_LOOP.md D3): stamps still needed / the stamps the NEXT egg of this kind
		-- gives on average (new +1, duplicate +2, weighted by the same odds the roll uses), rounded up
		local total, expect = 0, 0
		for _, w in et.weights do
			total += w.weight
		end
		for _, w in et.weights do
			expect += (w.weight / total) * Blueprint.stampsFor(owned[w.id] == true, false)
		end
		pick.eggs = if pick.need <= 0 then 0 elseif expect > 0 then math.ceil(pick.need / expect - 1e-9) else nil
	end
	return {
		name = Eggs.nameOf(egg),
		theme = et.theme,
		themeName = Buildings.themeName(et.theme),
		hatchSeconds = Eggs.hatchSeconds(egg, firstDone),
		firstEgg = not firstDone, -- the short first-egg time applies to the next egg of this kind
		topRarity = Eggs.topRarity(egg),
		hasCelestial = celestial, -- this egg can hatch a Celestial (rows 4-8 of the free-build ladder; never 1-3)
		topBuilding = topId, -- the theme's showpiece (the "working toward" silhouette)
		odds = odds, -- {total = 1000, byBuilding = {{id, name, rarity, tenths, percent, text, owned}}, byRarity = {{rarity, tenths, percent, text, count}}}
		collection = { have = have, total = #pool }, -- distinct buildings of this egg's pool owned
		stamps = { book = book, have = bookHave, pick = pick }, -- pick = {id, name, rarity, cost, need, eggs} or nil (all owned)
	}
end

-- {window, endsAt, offers = {row...}}; every row of Tuning.SHOP listed, in Shop.rows (ladder) order. Per row:
--   key (= family, kept for older callers), egg, name, theme, themeName, price (now), nextPrice (after this purchase),
--   stock, bought, left, inStock, state ("in_stock" | "sold_out" | "not_this_time" | "locked" + unlock = n), cheapest (the always-stocked row),
--   ladder (1-based display position), hatchSeconds (first-egg aware), firstEgg, topRarity, hasCelestial, topBuilding,
--   odds (Eggs.displayOdds: byRarity / byBuilding, + name / owned per building), collection {have, total},
--   stamps {book, have, pick = {id, name, rarity, cost, need, eggs}?} (eggs = about how many more eggs of this kind).
-- A row whose egg type the catalogue does not know has name "Egg" and no odds / theme fields.
-- endsAt is server time: the client counts down to it with the server clock (workspace:GetServerTimeNow()).
function Shop.view(profile: any, now: number, T: any): any
	local idx = Shop.windowIndex(now, T)
	local lineup = Shop.lineup(idx, T)
	local shop = shopTable(T)
	local anchor = Shop.families(T)[1]
	local offers = {}
	for _, f in Shop.rows(T) do
		if eventOff(shop[f], idx, T) then
			continue -- a seasonal row outside its event is not listed at all (no empty row in the panel or on the board)
		end
		local bought, count = readCounts(profile, f, idx)
		local o = lineup[f]
		local stock = if o then o.qty else 0
		local left = math.max(0, stock - bought)
		local row: any = {
			key = f,
			family = f,
			egg = shop[f].egg,
			price = Shop.price(f, count, T),
			nextPrice = Shop.price(f, count + 1, T),
			stock = stock,
			bought = bought,
			left = left,
			inStock = stock > 0,
			state = if stock == 0 then "not_this_time" elseif left == 0 then "sold_out" else "in_stock",
			cheapest = f == anchor,
			ladder = #offers + 1,
			vendor = shop[f].vendor, -- M11 (B11) / M12 (B34): the seller (Shop.VENDORS, Shop.forVendor)
			currency = if gemPrice(shop[f]) ~= nil then "gems" else "coins", -- M14 P3 S1: what price / nextPrice are in
		}
		if isLocked(profile, shop[f]) then
			row.state = "locked" -- M13 B41 (D1): price, stock and odds still filled in
			row.unlock = unlockOf(shop[f])
		end
		for k, v in describe(profile, shop[f].egg, T) do
			row[k] = v
		end
		table.insert(offers, row)
	end
	return { window = idx, endsAt = (idx + 1) * windowSeconds(T), offers = offers }
end

-- M12 (B34, owner change 4): the sellers. Every Tuning.SHOP row names one in `vendor`; the word is the seller's panel
-- title and sign (player text). The Egg Shop is the sellers in EGG_SHOP, its two NPCs left -> right seen from the
-- plaza; Standard holds the affordable first egg. A new egg = one Tuning.SHOP row with one of these vendors.
-- M13P2 B51 (P5): "garden" sells decor (Tuning.DECOR_SHOP, Rules BuyDecor, client DecorStall), never an egg row
Shop.VENDORS = { standard = "Standard Eggs", premium = "Premium Eggs", santa = "Santa", garden = "Garden Stall" }
Shop.EGG_SHOP = { "standard", "premium" }

-- true for a seller at the Egg Shop counter (its board, the session-log `afford` flag, the tutorial's first buy)
function Shop.atEggShop(vendor: any): boolean
	return table.find(Shop.EGG_SHOP, vendor) ~= nil
end

-- M11 (B11): the rows one seller shows, in the given order ("standard", "premium", "santa"; M12: no row is vendor-less,
-- so nil lists nothing). Buying is the same BuyEgg whoever sells it.
function Shop.forVendor(offers: any, vendor: string?): { any }
	local out = {}
	for _, o in (if type(offers) == "table" then offers else {}) do
		if type(o) == "table" and o.vendor == vendor then
			table.insert(out, o)
		end
	end
	return out
end

-- (true) or (false, err) with err from Shop.ERRORS in that priority. shelfCount = eggs on the shelf now.
function Shop.canBuy(profile: any, family: string, now: number, shelfCount: number, T: any, Config: any): (boolean, string?)
	local cap = Config and Config.SHELF_CAP
	assert(finite(cap), "Shop.canBuy: Config.SHELF_CAP missing")
	local err = evaluate(profile, family, now, shelfCount, cap, T)
	if err then
		return false, err
	end
	return true, nil
end

-- Charges and records one purchase; returns the price charged (in Shop.currency: a gem row charges profile.gems and
-- never coins, a coin row coins and never gems; M14 P3 S1). Re-checks family / stock / allowance / coins / gems itself
-- (the shelf is the caller's: Rules pushes the egg and checks SHELF_CAP via canBuy). On any failure it RAISES
-- ("Shop.applyPurchase refused: <err>") before touching the profile, so a buggy caller can never get a free or
-- negative-coin egg. Repairs a missing/garbage profile.shop. Never changes lifetimeCoins.
function Shop.applyPurchase(profile: any, family: string, now: number, T: any): number
	local err, ok = evaluate(profile, family, now, nil, nil, T)
	if err then
		error("Shop.applyPurchase refused: " .. err, 2)
	end
	local idx, price = ok.idx, ok.price
	-- commit (no yields, nothing can fail below)
	local shop = profile.shop
	if type(shop) ~= "table" then
		shop = {}
		profile.shop = shop
	end
	if shop.window ~= idx or type(shop.bought) ~= "table" then
		shop.window = idx
		shop.bought = {}
	end
	if type(shop.count) ~= "table" then
		shop.count = {}
	end
	for _, f in Shop.families(T) do
		shop.bought[f] = counter(shop.bought[f])
		shop.count[f] = counter(shop.count[f])
	end
	shop.bought[family] += 1
	shop.count[family] += 1
	if ok.currency == "gems" then
		profile.gems = ok.gems - price
	else
		profile.coins = ok.coins - price
	end
	return price
end

return Shop
