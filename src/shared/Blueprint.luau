--!strict
-- Blueprint stamps (docs/THEMES_PASS.md section 4; docs/SUBURBAN_PASS.md section 1). New building = +1, duplicate = +2,
-- starter eggs = 0 (they still grant ownership). Stamps go into a BOOK; every theme has exactly one:
--   garden / cottage / marketstreet (the original 15) -> the OLD family books "Green" / "Home" / "Shop" (their saved keys
--                        are kept: profile.stamps.Green IS the Garden Park book). Any building in them costs
--                        Config.BLUEPRINT_COST (24) stamps, unchanged. "garden" / "cottage" / "marketstreet" are accepted
--                        as ALIASES of those books (Blueprint.canonicalBook).
--   suburban, storybook, wildwest, modern, seaside -> their theme book (key = theme id): a pick costs
--                        Tuning.THEME_PICK_COST[rarity] stamps of that theme (Suburban Commons need a `Common` entry:
--                        docs/CATALOG_8EGGS.md "Tuning"; without it a Common is simply not pickable, never free).
-- profile.stamps is keyed by book id, so it holds Home/Green/Shop/suburban/storybook/wildwest/modern/seaside side by side.
--
-- Free-build pass (docs/FREEBUILD_PASS.md section 1; worker 09): seven new theme books contemporary, cyberpunk,
-- victorian, artdeco, medieval, japanese, industrial (key = theme id, priced by Tuning.THEME_PICK_COST like every theme
-- book). The books of retired themes (Home, Green, Shop, storybook, wildwest, modern, seaside: RETIRED_BOOKS) are NOT
-- removed and keep working exactly as before: stamps already earned stay and can still be spent on picks, and a retired
-- egg the player still owns keeps earning stamps into its book when it hatches (the stamp rule is per building, not per
-- shop row). Only the shop stops selling those eggs. ACTIVE_BOOKS = the books of the eight shop themes, ladder order.
-- M10 (A25): the seasonal theme book "christmas" (key = theme id, priced by Tuning.THEME_PICK_COST) is appended to
-- THEME_BOOKS and BOOKS; it is neither active nor retired. Its stamps stay spendable all year; Rules / Hud list it while
-- the event is on or when the player owns one of its buildings (ruling R-X1 follow-up).

local Config = require(script.Parent.Config)
local Buildings = require(script.Parent.Buildings)

local CLASSIC_BOOKS: { string } = { "Home", "Green", "Shop" }
local THEME_BOOKS: { string } = {
	"suburban", "storybook", "wildwest", "modern", "seaside",
	"contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial",
	"christmas",
	"void", -- M13P3 B72: the Void Book (always listed, like an active book; priced by THEME_PICK_COST)
}
-- every book (old positions kept, new books appended)
local BOOKS: { string } = {
	"Home", "Green", "Shop", "suburban", "storybook", "wildwest", "modern", "seaside",
	"contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial",
	"christmas", "void",
}
-- the books of the eight shop themes, shop ladder order
local ACTIVE_BOOKS: { string } = {
	"suburban", "contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial",
}
-- the books of retired themes (still valid, still spendable)
local RETIRED_BOOKS: { string } = { "Home", "Green", "Shop", "storybook", "wildwest", "modern", "seaside" }
local IS_BOOK: { [string]: boolean } = {}
for _, b in BOOKS do
	IS_BOOK[b] = true
end
local IS_RETIRED_BOOK: { [string]: boolean } = {}
for _, b in RETIRED_BOOKS do
	IS_RETIRED_BOOK[b] = true
end
-- theme id -> book key for the three classic themes (aliases)
local ALIAS: { [string]: string } = {}
for theme, fam in Buildings.CLASSIC_FAMILY_BY_THEME do
	ALIAS[theme] = fam
end

local Blueprint = {
	COST = Config.BLUEPRINT_COST, -- classic family books
	BOOKS = BOOKS,
	CLASSIC_BOOKS = CLASSIC_BOOKS,
	THEME_BOOKS = THEME_BOOKS,
	ACTIVE_BOOKS = ACTIVE_BOOKS, -- the eight shop themes' books, ladder order
	RETIRED_BOOKS = RETIRED_BOOKS, -- retired themes' books (still valid and spendable)
	ALIAS = ALIAS, -- garden -> Green, cottage -> Home, marketstreet -> Shop
}

-- A book (or alias) of a retired theme? Still a valid book: its stamps can still be spent.
function Blueprint.isRetiredBook(book: any): boolean
	local key = Blueprint.canonicalBook(book)
	return key ~= nil and IS_RETIRED_BOOK[key] == true
end

function Blueprint.stampsFor(wasOwned: boolean, isStarter: boolean): number
	if isStarter then
		return Config.STAMPS_STARTER
	end
	if wasOwned then
		return Config.STAMPS_DUPLICATE
	end
	return Config.STAMPS_NEW
end

-- Classic books only (unchanged): enough stamps for a classic pick?
function Blueprint.canPick(stamps: number): boolean
	return stamps >= Config.BLUEPRINT_COST
end

-- Classic books only (unchanged): stamps left after a classic pick. Caller must check canPick first.
function Blueprint.afterPick(stamps: number): number
	return stamps - Config.BLUEPRINT_COST
end

-- The saved book key for a book id or alias ("garden" -> "Green", "Green" -> "Green", "wildwest" -> "wildwest"), or nil.
function Blueprint.canonicalBook(book: any): string?
	if type(book) ~= "string" then
		return nil
	end
	if IS_BOOK[book] then
		return book
	end
	return ALIAS[book]
end

-- A book id or an alias of one. "classic" is not a book (it has three).
function Blueprint.isBook(book: any): boolean
	return Blueprint.canonicalBook(book) ~= nil
end

-- The theme a book belongs to ("Green" -> "garden", "suburban" -> "suburban"), or nil.
function Blueprint.themeOfBook(book: any): string?
	local key = Blueprint.canonicalBook(book)
	if key == nil then
		return nil
	end
	return Buildings.CLASSIC_THEME_BY_FAMILY[key] or key
end

-- The book a building's stamps go into and its pick is paid from: "Home"|"Green"|"Shop" for the original 15, the theme
-- id for everything else, nil for an unknown id.
function Blueprint.bookOf(buildingId: string): string?
	local b = Buildings.byId[buildingId]
	if b == nil then
		return nil
	end
	if Buildings.isClassicTheme(b.theme) then
		return b.family
	end
	return b.theme
end

-- Building ids in a book (or alias), catalogue order (a fresh table; empty for an unknown book).
function Blueprint.idsInBook(book: string): { string }
	local key = Blueprint.canonicalBook(book)
	if key == nil then
		return {}
	end
	local src: { string }? = Buildings.byFamily[key] -- classic only
	if src == nil then
		src = Buildings.byTheme[key]
	end
	return if src then table.clone(src) else {}
end

-- Stamps a pick of this building costs, or nil (unknown id, or a rarity Tuning.THEME_PICK_COST does not price: never
-- free). Classic: Config.BLUEPRINT_COST.
function Blueprint.costFor(buildingId: string, Tuning: any): number?
	local b = Buildings.byId[buildingId]
	if b == nil then
		return nil
	end
	if Buildings.isClassicTheme(b.theme) then
		return Config.BLUEPRINT_COST
	end
	local costs = if type(Tuning) == "table" then Tuning.THEME_PICK_COST else nil
	local c = if type(costs) == "table" then costs[b.rarity] else nil
	if type(c) ~= "number" or c ~= c or c < 1 or c == math.huge then
		return nil
	end
	return c
end

-- Can `stamps` (of the building's book) pay for a pick of buildingId?
function Blueprint.canPickBuilding(stamps: number, buildingId: string, Tuning: any): boolean
	local c = Blueprint.costFor(buildingId, Tuning)
	return c ~= nil and type(stamps) == "number" and stamps >= c
end

-- The cheapest pick in a book the player does not own yet: {id, cost, rarity} (lowest cost, then lower rarity, then
-- catalogue order), or nil when everything pickable is owned. owned = profile.owned ({[id] = true}).
function Blueprint.cheapestMissing(book: string, owned: any, Tuning: any): any?
	local best: any = nil
	for _, id in Blueprint.idsInBook(book) do
		local have = type(owned) == "table" and owned[id] == true
		local cost = Blueprint.costFor(id, Tuning)
		if not have and cost ~= nil then
			local rank = Buildings.rarityRank(Buildings.byId[id].rarity)
			if best == nil or cost < best.cost or (cost == best.cost and rank < best.rank) then
				best = { id = id, cost = cost, rarity = Buildings.byId[id].rarity, rank = rank }
			end
		end
	end
	if best then
		best.rank = nil
	end
	return best
end

return Blueprint
