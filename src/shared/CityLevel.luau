--!strict
-- Hatch a City: City Level (themes pass, docs/THEMES_PASS.md section 6, docs/CITY_LEVEL.md). Pure module: no services and
-- no requires; the catalogue is read from the Shared table the caller passes (Shared.Buildings), like Economy.
--
-- XP comes ONLY from persistent building milestones, so it can never be farmed and never goes down:
--   * first placement of each distinct building id (collection; more for higher rarities, commons are enough),
--   * each new high-water mark of simultaneously placed buildings (placedPeak),
--   * each land level bought,
--   * each theme-set tier completed (every building of one theme AND one rarity has been placed at least once,
--     e.g. both Wild West Rares; the classic theme has Common / Uncommon / Rare tiers).
-- Moving, storing, re-placing the same copy and swapping two buildings add nothing: `distinct` only grows and the peak
-- only rises above its old maximum. Rearranging never lowers anything (no field is ever decremented).
-- The level is stored as a high-water mark too: level = max(stored level, levelFor(xp)), so a later curve change can
-- never take a level away (XP is the source of truth, docs/CITY_LEVEL.md "Why XP is stored").
--
-- city = {xp, level, placedPeak, distinct = {[id] = true}, signatures = {[id] = true}, tiers = {["theme:Rarity"] = true},
--         landLevel}  (signatures is owned by Rules: the signature-moment event; CityLevel only creates the table)

export type City = {
	xp: number,
	level: number,
	placedPeak: number,
	distinct: { [string]: boolean },
	signatures: { [string]: boolean },
	tiers: { [string]: boolean },
	landLevel: number,
}
export type Gain = { xpGained: number, leveledTo: number?, unlocks: { string } }
export type Progress = { level: number, xp: number, xpThis: number, xpNext: number, nextLevel: number? }

local CityLevel = {}

-- XP table (playtest hypotheses; docs/CITY_LEVEL.md has the reasoning and the time to each level).
local XP = {
	-- first placement of a building id never placed before, by rarity
	FIRST_PLACE = { Common = 10, Uncommon = 15, Rare = 25, Legendary = 40, Mythic = 60, Celestial = 100 },
	FIRST_PLACE_DEFAULT = 10, -- a rarity this table does not know (a future tier)
	PEAK = 10, -- per building above the previous high-water mark of buildings standing at once
	LAND = 25, -- per land level bought (level 2, 3, ...)
	-- every building of one theme and one rarity placed at least once
	TIER = { Common = 20, Uncommon = 30, Rare = 40, Legendary = 60, Mythic = 90, Celestial = 140 },
	TIER_DEFAULT = 20,
}
CityLevel.XP = XP

-- LEVELS[L] = total XP needed to BE level L (LEVELS[1] = 0). Strictly increasing.
local LEVELS: { number } = { 0, 40, 130, 230, 350, 500, 680, 890, 1130, 1400, 1700, 2030, 2390, 2780, 3200 }
CityLevel.LEVELS = LEVELS
CityLevel.MAX_LEVEL = #LEVELS

-- level -> unlock id reached AT that level. Rules applies them (idempotently) after every level change and on load.
-- Hooks: later levels may unlock nothing yet; add entries here (and the matching apply in Rules.applyCityUnlocks).
-- Cradles (free-build economy, docs/ECONOMY_FREEBUILD.md 9.2): 3rd at Level 2 (both starters placed), 4th at Level 4,
-- 5th at Level 7. Config.CRADLES_MAX = 5 is the porch size.
local UNLOCKS: { [number]: string } = {
	[2] = "cradle_3", -- the 3rd cradle (was Maple Lane; was Level 3 before the free-build economy)
	[4] = "cradle_4",
	[7] = "cradle_5",
}
CityLevel.UNLOCKS = UNLOCKS
CityLevel.CRADLE3_LEVEL = 2
-- cradle number -> City Level that unlocks it (cradles 1 and 2 are there from the start)
CityLevel.CRADLE_LEVELS = { [3] = 2, [4] = 4, [5] = 7 } :: { [number]: number }

-- How many cradles a City Level grants (never below `start`, the two starting cradles).
function CityLevel.cradlesAt(level: number, start: number?): number
	local n = start or 2
	for c, l in CityLevel.CRADLE_LEVELS do
		if level >= l and c > n then
			n = c
		end
	end
	return n
end

local function num(v: any, default: number): number
	if type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge then
		return v
	end
	return default
end

local function catalogue(Shared: any): { [string]: any }
	local B = Shared and Shared.Buildings
	return if type(B) == "table" and type(B.byId) == "table" then B.byId else {}
end

local function themeOf(b: any): string
	if type(b.tierTheme) == "string" and b.tierTheme ~= "" then
		return b.tierTheme
	end
	return if type(b.theme) == "string" and b.theme ~= "" then b.theme else "classic"
end

local function firstPlaceXp(rarity: any): number
	return XP.FIRST_PLACE[rarity] or XP.FIRST_PLACE_DEFAULT
end

local function tierXp(rarity: any): number
	return XP.TIER[rarity] or XP.TIER_DEFAULT
end

function CityLevel.tierKey(theme: string, rarity: string): string
	return theme .. ":" .. rarity
end

function CityLevel.new(): City
	return { xp = 0, level = 1, placedPeak = 0, distinct = {}, signatures = {}, tiers = {}, landLevel = 1 }
end

-- Highest level whose threshold xp has reached (1 for anything below LEVELS[2], also for garbage input).
function CityLevel.levelFor(xp: number): number
	local v = num(xp, 0)
	local level = 1
	for l = 2, #LEVELS do
		if v >= LEVELS[l] then
			level = l
		else
			break
		end
	end
	return level
end

-- Unlock ids reached when going from level `from` (exclusive) to `to` (inclusive), in level order.
function CityLevel.unlocksBetween(from: number, to: number): { string }
	local out: { string } = {}
	for l = math.max(1, math.floor(from) + 1), math.floor(to) do
		local u = UNLOCKS[l]
		if u then
			table.insert(out, u)
		end
	end
	return out
end

-- Every unlock with the level it comes at, sorted (for the HUD: "Level 2: 3rd cradle").
function CityLevel.unlockList(level: number): { { level: number, id: string, reached: boolean } }
	local out = {}
	for l, id in UNLOCKS do
		table.insert(out, { level = l, id = id, reached = level >= l })
	end
	table.sort(out, function(a, b)
		return a.level < b.level
	end)
	return out
end

-- Repairs a city table in place (missing / garbage fields from damaged saves). Never lowers xp, level or the peak.
function CityLevel.sanitize(city: any): City
	city.xp = math.max(0, math.floor(num(city.xp, 0)))
	city.placedPeak = math.max(0, math.floor(num(city.placedPeak, 0)))
	city.landLevel = math.max(1, math.floor(num(city.landLevel, 1)))
	for _, k in { "distinct", "signatures", "tiers" } do
		if type(city[k]) ~= "table" then
			city[k] = {}
		end
	end
	local lv = math.max(1, math.floor(num(city.level, 1)))
	city.level = math.max(lv, CityLevel.levelFor(city.xp))
	return city :: City
end

-- XP for the tier of (theme, rarity) when every building of that group is in `distinct` and the tier is new.
-- Marks the tier. Returns the XP added (0 when not complete or already counted).
local function creditTier(city: City, byId: { [string]: any }, theme: string, rarity: string): number
	local key = CityLevel.tierKey(theme, rarity)
	if city.tiers[key] then
		return 0
	end
	local members = 0
	for id, b in byId do
		if type(b) == "table" and themeOf(b) == theme and b.rarity == rarity then
			members += 1
			if not city.distinct[id] then
				return 0
			end
		end
	end
	if members == 0 then
		return 0
	end
	city.tiers[key] = true
	return tierXp(rarity)
end

local function countBuildings(items: { any }, byId: { [string]: any }): number
	local n = 0
	for _, it in items do
		if type(it) == "table" and byId[it.id] ~= nil then
			n += 1
		end
	end
	return n
end

-- adds xp, raises the level high-water mark; returns the Gain record
local function finish(city: City, gained: number): Gain
	local before = city.level
	city.xp += gained
	local after = math.max(before, CityLevel.levelFor(city.xp))
	city.level = after
	local g: Gain = { xpGained = gained, leveledTo = nil, unlocks = {} }
	if after > before then
		g.leveledTo = after
		g.unlocks = CityLevel.unlocksBetween(before, after)
	end
	return g
end

-- Call AFTER a successful Place of a building (items = profile.plot.items, already containing it).
-- Idempotent for moves / re-places / swaps: only a never-placed id and a new peak add XP.
function CityLevel.onPlaced(city: City, items: { any }, buildingId: string, Shared: any): Gain
	CityLevel.sanitize(city)
	local byId = catalogue(Shared)
	local gained = 0
	local b = byId[buildingId]
	if b ~= nil and not city.distinct[buildingId] then
		city.distinct[buildingId] = true
		gained += firstPlaceXp(b.rarity)
		gained += creditTier(city, byId, themeOf(b), b.rarity)
	end
	local standing = countBuildings(items, byId)
	if standing > city.placedPeak then
		gained += (standing - city.placedPeak) * XP.PEAK
		city.placedPeak = standing
	end
	return finish(city, gained)
end

-- Call after a land purchase reached `level` (2, 3, ...). Each level is credited once, ever.
function CityLevel.onLand(city: City, level: number): Gain
	CityLevel.sanitize(city)
	local lv = math.floor(num(level, 1))
	local gained = 0
	if lv > city.landLevel then
		gained = (lv - city.landLevel) * XP.LAND
		city.landLevel = lv
	end
	return finish(city, gained)
end

function CityLevel.progress(city: any): Progress
	local xp = math.max(0, num(city and city.xp, 0))
	local level = math.max(1, math.floor(num(city and city.level, 1)), CityLevel.levelFor(xp))
	level = math.min(level, #LEVELS)
	local base = LEVELS[level]
	local nextLevel: number? = if level < #LEVELS then level + 1 else nil
	local need = if nextLevel then LEVELS[nextLevel] - base else 0
	local this = math.clamp(xp - base, 0, if need > 0 then need else math.huge)
	return { level = level, xp = xp, xpThis = if need > 0 then this else 0, xpNext = need, nextLevel = nextLevel }
end

-- Highest level the player could reach right now by placing what is in storage (at most `freeCells` of it), without
-- buying anything. For "Reach City Level n" city goals (Wishes): never asks for a level that needs a new egg.
-- storage = {[buildingId] = count}; pure: works on a copy.
function CityLevel.reachableLevel(city: any, items: { any }, storage: { [string]: number }?, freeCells: number, Shared: any): number
	local byId = catalogue(Shared)
	local c = CityLevel.sanitize({
		xp = city and city.xp, level = city and city.level, placedPeak = city and city.placedPeak,
		landLevel = city and city.landLevel, signatures = {},
		distinct = table.clone(if city and type(city.distinct) == "table" then city.distinct else {}),
		tiers = table.clone(if city and type(city.tiers) == "table" then city.tiers else {}),
	})
	local ids: { string } = {}
	local total = 0
	for id, n in storage or {} do
		if byId[id] ~= nil and type(n) == "number" and n > 0 then
			table.insert(ids, id)
			total += math.floor(n)
		end
	end
	table.sort(ids)
	local room = math.max(0, math.floor(num(freeCells, 0)))
	local placeable = math.min(room, total)
	local gained = 0
	-- new ids first (one copy each), as far as the free cells allow
	local used = 0
	for _, id in ids do
		if used >= placeable then
			break
		end
		if not c.distinct[id] then
			local b = byId[id]
			c.distinct[id] = true
			gained += firstPlaceXp(b.rarity)
			gained += creditTier(c, byId, themeOf(b), b.rarity)
			used += 1
		end
	end
	local standing = countBuildings(items, byId) + placeable
	if standing > c.placedPeak then
		gained += (standing - c.placedPeak) * XP.PEAK
	end
	return math.max(c.level, CityLevel.levelFor(c.xp + gained))
end

-- Migration (Rules.migrate, only when the save has no `city` yet). Old saves know `owned` (every id ever hatched or
-- picked; buildings are never destroyed, so each owned id still has a copy) and `plot.items` (placed now):
--   distinct = owned ids + placed ids  (exactly what placing everything owned would give: generous, never more)
--   placedPeak = buildings placed now  (storage is not counted: the peak is "standing at once")
--   tiers = every tier complete in that distinct set; landLevel = profile.land.level (1 for old saves)
--   signatures = signature buildings already placed (marked seen: a moment never plays on load)
-- A Maple Lane holder (goals.mapleLane) gets at least CRADLE3_LEVEL (xp raised to that threshold if needed).
function CityLevel.backfill(profile: any, Shared: any): City
	local byId = catalogue(Shared)
	local city = CityLevel.new()
	local items = if type(profile.plot) == "table" and type(profile.plot.items) == "table" then profile.plot.items else {}
	local xp = 0
	local function addDistinct(id: any)
		if type(id) == "string" and byId[id] ~= nil and not city.distinct[id] then
			city.distinct[id] = true
			xp += firstPlaceXp(byId[id].rarity)
		end
	end
	for _, it in items do
		if type(it) == "table" then
			addDistinct(it.id)
			local b = byId[it.id]
			if b ~= nil and type(b.signature) == "string" then
				city.signatures[it.id] = true
			end
		end
	end
	if type(profile.owned) == "table" then
		for id, v in profile.owned do
			if v == true then
				addDistinct(id)
			end
		end
	end
	-- tiers: each (theme, rarity) group once
	local seen: { [string]: boolean } = {}
	for _, b in byId do
		if type(b) == "table" then
			local key = CityLevel.tierKey(themeOf(b), b.rarity)
			if not seen[key] then
				seen[key] = true
				xp += creditTier(city, byId, themeOf(b), b.rarity)
			end
		end
	end
	city.placedPeak = countBuildings(items, byId)
	xp += city.placedPeak * XP.PEAK
	local land = if type(profile.land) == "table" then math.max(1, math.floor(num(profile.land.level, 1))) else 1
	city.landLevel = land
	xp += (land - 1) * XP.LAND
	if type(profile.goals) == "table" and profile.goals.mapleLane == true then
		xp = math.max(xp, LEVELS[CityLevel.CRADLE3_LEVEL])
	end
	city.xp = xp
	city.level = CityLevel.levelFor(xp)
	return city
end

return CityLevel
