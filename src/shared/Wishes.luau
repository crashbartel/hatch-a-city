--!strict
-- Wish Board ("City goals") rules: generation (only goals doable right now with what the player owns, and not already
-- met), satisfaction checks, and preset-fragment descriptions (<= WISH_TEXT_MAX chars) with the coin reward.
--
-- Themes pass (docs/CITY_LEVEL.md): no City Charm any more. generate() produces only
--   neighbor   { building = X, family = F }   a placed X has a neighbour building of family F
--                                             (a wildcard neighbour counts as every family)               (unchanged)
--   place_more { count = N, target = T }      at least T buildings stand on the plot (T = placed + N when generated;
--                                             N <= buildings in storage and <= free cells, see freeCells below)
--   pair       { family = A, near = B }       a placed A building has a neighbour of family B (exact families)
--   city_level { level = N }                  City Level >= N (N = current + 1, only when placing what is in storage
--                                             reaches it: CityLevel.reachableLevel)
-- (free-build pass: "neighbour" = Footprint.neighbors, centres <= 1.125 cells apart; see below)
-- Never decor, never visits, never a building the player does not own (so never a Rare they lack).
-- Recognised for OLD saves only (isSatisfied / describe): decor { decor, count, building? }, joy { joy = N }
-- (Neighbor Likes total >= N; Rules.migrate replaces these), visit { target } (never satisfied any more).
-- `uid` is left nil by generate; the server assigns it when the wish enters a slot.
--
-- View (built by Rules): items, decor, storage, bounds? (the owned land rectangle), roads? (the saved roads string),
-- cells? (cells of the plot's land; default 64; only used when the view has no bounds), city? ({level, xp, placedPeak,
-- distinct, tiers, landLevel}: needed for city_level goals).

local Config = require(script.Parent.Config)
local Buildings = require(script.Parent.Buildings)
local Decor = require(script.Parent.Decor)
local Grid = require(script.Parent.Grid)
local Joy = require(script.Parent.Joy)
local Footprint = require(script.Parent.Footprint)
local Tuning = require(script.Parent.Tuning) :: any
local CityLevelModule = script.Parent:FindFirstChild("CityLevel")
local CityLevel: any = if CityLevelModule then require(CityLevelModule :: any) else nil

export type Placed = { id: string, x: number, z: number }
export type ProfileView = {
	items: { Placed }, -- placed buildings (plot.items)
	decor: { Placed }, -- placed decor (plot.decor)
	storage: { [string]: number }?, -- unplaced building counts
	cells: number?, -- cells of the plot's land (default GRID_SIZE^2); freeCells reads it only without `bounds`
	bounds: { x0: number, x1: number, z0: number, z1: number }?, -- owned land (Land.bounds; default the start 8x8)
	roads: any?, -- the saved roads string (plot.roads): a road cell takes no building (optional)
	city: any?, -- profile.city (City Level)
}
export type WishParams = {
	building: string?,
	family: string?,
	decor: string?,
	count: number?,
	joy: number?,
	target: any?,
	near: string?,
	level: number?,
}
export type Wish = { uid: string?, kind: string, params: WishParams, tutorial: boolean? }
export type Extra = { waved: boolean? }
export type Description = { text: string, icon: string, reward: { coins: number } }

local KINDS: { string } = { "neighbor", "place_more", "pair", "city_level" } -- kinds generate() can produce
local RECOGNISED: { string } = { "neighbor", "place_more", "pair", "city_level", "decor", "joy", "visit" }
local OLD_KINDS: { [string]: boolean } = { decor = true, joy = true, visit = true } -- old saves only
local MAX_DECOR_COUNT = 9 -- keeps "x9" a single digit in describe()
local MAX_PLACE_MORE = 3
local DEFAULT_CELLS = Config.GRID_SIZE * Config.GRID_SIZE

-- Coin rewards for the new kinds until Tuning.WISH_COIN_REWARD lists them (proposal for Fable: same numbers there).
local DEFAULT_REWARD: { [string]: number } = { place_more = 20, pair = 20, city_level = 40 }

local ICONS: { [string]: string } = {
	neighbor = "wish_neighbor",
	place_more = "wish_place",
	pair = "wish_pair",
	city_level = "wish_level",
	decor = "wish_decor",
	joy = "wish_joy",
	visit = "wish_visit",
}

-- Preset fragments for family words inside sentences.
local FAMILY_WORD: { [string]: string } = {
	Home = "home",
	Green = "park", -- M14 P4: the class is shown as "Park" everywhere (was "green spot")
	Shop = "shop",
}

-- pair goals per slot family: (A placed next to B); all are Likes, so meeting one also lights windows
local PAIRS: { [string]: { { string } } } = {
	Home = { { "Home", "Green" }, { "Home", "Shop" } },
	Green = { { "Green", "Home" } },
	Shop = { { "Shop", "Home" } },
}

local TUTORIAL_TEXT = "Put a flowerbed by my door"

local Wishes = {
	KINDS = KINDS,
	RECOGNISED = RECOGNISED,
	OLD_KINDS = OLD_KINDS,
	MAX_DECOR_COUNT = MAX_DECOR_COUNT,
	-- The OLD tutorial wish (pre-economy saves may still hold one). Never generated or added any more.
	TUTORIAL = {
		uid = "tutorial",
		kind = "decor",
		params = { decor = "flowerbed", count = 1, building = "cozy_cottage" },
		tutorial = true,
	} :: Wish,
}

function Wishes.tutorialWish(): Wish
	return {
		uid = "tutorial",
		kind = "decor",
		params = { decor = "flowerbed", count = 1, building = "cozy_cottage" },
		tutorial = true,
	}
end

-- Free-build pass (worker 08): "next to" is distance, not cells. A building's neighbours are Footprint.neighbors (the
-- same list Neighbor Likes use: centres <= 1.125 cells apart, 4 nearest), and decor is "by" a building when its centre
-- is <= 1.125 cells from the building's centre. On a grid layout (one item per cell, every item at a cell centre) this is
-- exactly the old edge adjacency, so old goals evaluate identically (src/tests/FreebuildSpec.luau).
-- freeCells (M15 A2, worker W1): the number of cell centres of the owned land where a building still fits
-- (Footprint.freeCells: exactly what Footprint.check accepts for a building-sized rectangle on each cell centre, so the
-- plot's real footprints count: a bench between two houses no longer "uses up" a cell, a free-posed building that
-- straddles two cells blocks both, a road cell takes no building when the view carries `roads`). Buildings on different
-- free centres never overlap, so the number is also how many more buildings fit at once (a lower bound: free poses can
-- pack tighter). It only gates generation ("is there room"), never satisfaction. On a pure grid layout (every item on
-- its own cell centre) it equals the old count, land cells minus placed things. A view WITHOUT `bounds` (old callers,
-- some specs) keeps that old count: cells (default 64) - #items - #decor.
-- Cost: one pass per Wishes.generate call (a slot refill: at most once per WISH_REFILL_SECONDS per family, or per
-- WISH_RETRY_SECONDS while nothing is doable), about 4 rectangle tests per placed thing plus one pass over the cells.
local NEAR2 = Footprint.NEIGHBOR_DIST * Footprint.NEIGHBOR_DIST

-- building ids next to items[index] (Footprint.neighbors)
local function neighbourIds(items: { any }, index: number): { string }
	local out: { string } = {}
	for _, j in Footprint.neighbors(items, index) do
		table.insert(out, items[j].id)
	end
	return out
end

-- All owned buildings as a sorted id list (placed + storage), one entry per copy.
local function ownedIds(view: ProfileView): { string }
	local out: { string } = {}
	for _, it in view.items do
		if Buildings.byId[it.id] ~= nil then
			table.insert(out, it.id)
		end
	end
	local storage = view.storage
	if storage ~= nil then
		for id, n in storage do
			if Buildings.byId[id] ~= nil then
				for _ = 1, n do
					table.insert(out, id)
				end
			end
		end
	end
	table.sort(out)
	return out
end

local function unique(ids: { string }): { string }
	local seen: { [string]: boolean } = {}
	local out: { string } = {}
	for _, id in ids do
		if not seen[id] then
			seen[id] = true
			table.insert(out, id)
		end
	end
	return out
end

local function placedCount(view: ProfileView): number
	local n = 0
	for _, it in view.items do
		if Buildings.byId[it.id] ~= nil then
			n += 1
		end
	end
	return n
end

local function storageCount(view: ProfileView): number
	local n = 0
	for id, c in view.storage or {} do
		if Buildings.byId[id] ~= nil and type(c) == "number" and c > 0 then
			n += math.floor(c)
		end
	end
	return n
end

local function freeCells(view: ProfileView): number
	if type(view.bounds) == "table" and Grid.unpackBounds(view.bounds) ~= nil then
		return Footprint.freeCells({ items = view.items, decor = view.decor, roads = view.roads }, view.bounds)
	end
	local cells = if type(view.cells) == "number" then view.cells else DEFAULT_CELLS
	return math.max(0, cells - #view.items - #view.decor)
end

local function neighborSatisfied(view: ProfileView, buildingId: string, family: string): boolean
	for i, it in view.items do
		if it.id == buildingId then
			for _, nid in neighbourIds(view.items, i) do
				local nb = Buildings.byId[nid]
				if nb.family == family or nb.wildcard then
					return true
				end
			end
		end
	end
	return false
end

local function pairSatisfied(view: ProfileView, a: string, b: string): boolean
	for i, it in view.items do
		local ib = Buildings.byId[it.id]
		if ib ~= nil and ib.family == a then
			for _, nid in neighbourIds(view.items, i) do
				if Buildings.byId[nid].family == b then
					return true
				end
			end
		end
	end
	return false
end

-- Placed decor matching decorId (any decor when nil), by buildingId when set (decor centre <= 1.125 cells from a copy's
-- centre; no 4-nearest cap for decor). Any decor the player has placed counts (decor is owned now, not free; the
-- catalogue may no longer list old ids). Each decor counts once, however many copies it stands by.
local function decorCount(view: ProfileView, decorId: string?, buildingId: string?): number
	local centres: { { number } }? = nil
	if buildingId ~= nil then
		local list: { { number } } = {}
		for _, it in view.items do
			if it.id == buildingId then
				local x, z = Footprint.pose(it)
				if x == x and z == z then
					table.insert(list, { x, z })
				end
			end
		end
		centres = list
	end
	local count = 0
	for _, d in view.decor do
		if decorId == nil or d.id == decorId then
			local near = centres == nil
			if centres ~= nil then
				local x, z = Footprint.pose(d)
				for _, c in centres do
					if (x - c[1]) * (x - c[1]) + (z - c[2]) * (z - c[2]) <= NEAR2 + 1e-9 then
						near = true
						break
					end
				end
			end
			if near then
				count += 1
			end
		end
	end
	return count
end

local function cityLevelOf(view: ProfileView): number
	local c = view.city
	return if type(c) == "table" and type(c.level) == "number" then c.level else 1
end

function Wishes.isSatisfied(wish: Wish, view: ProfileView, extra: Extra?): boolean
	local p = wish.params or {}
	if wish.kind == "neighbor" then
		local b, f = p.building, p.family
		if b == nil or f == nil then
			return false
		end
		return neighborSatisfied(view, b, f)
	elseif wish.kind == "place_more" then
		local target = p.target
		return type(target) == "number" and placedCount(view) >= target
	elseif wish.kind == "pair" then
		if p.family == nil or p.near == nil then
			return false
		end
		return pairSatisfied(view, p.family, p.near)
	elseif wish.kind == "city_level" then
		return type(p.level) == "number" and cityLevelOf(view) >= p.level
	elseif wish.kind == "decor" then
		return decorCount(view, p.decor, p.building) >= (p.count or 1)
	elseif wish.kind == "joy" then
		local target = p.joy
		if target == nil then
			return false
		end
		return Joy.compute(view.items).total >= target
	elseif wish.kind == "visit" then
		return extra ~= nil and extra.waved == true
	end
	return false
end

-- M15: the count generate() gates on, exposed for specs and tools (see the freeCells note above)
function Wishes.freeCells(view: ProfileView): number
	return freeCells(view)
end

-- Cells of a land rectangle ordered from its centre outward (stable tie-break), used by suggestLayout.
local function cellsFor(b: any): { Grid.Cell }
	local x0, x1, z0, z1 = 0, Config.GRID_SIZE - 1, 0, Config.GRID_SIZE - 1
	if type(b) == "table" and type(b.x0) == "number" and type(b.x1) == "number" and type(b.z0) == "number"
		and type(b.z1) == "number" and b.x1 >= b.x0 and b.z1 >= b.z0 and (b.x1 - b.x0 + 1) * (b.z1 - b.z0 + 1) <= 4096 then
		x0, x1, z0, z1 = b.x0, b.x1, b.z0, b.z1
	end
	local out: { Grid.Cell } = {}
	local cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
	for x = x0, x1 do
		for z = z0, z1 do
			table.insert(out, { x = x, z = z })
		end
	end
	table.sort(out, function(a: Grid.Cell, c: Grid.Cell): boolean
		local da = (a.x - cx) ^ 2 + (a.z - cz) ^ 2
		local db = (c.x - cx) ^ 2 + (c.z - cz) ^ 2
		if da ~= db then
			return da < db
		end
		if a.x ~= c.x then
			return a.x < c.x
		end
		return a.z < c.z
	end)
	return out
end

-- A simple compact checkerboard layout of every owned building on the owned land, view.bounds or the 8x8 start area (homes on even cells, the rest
-- on odd cells, wildcards in the nearest leftover cells), leaving room for the placed decor. A constructive lower
-- bound on reachable Neighbor Likes (kept for tests and tools; generate() no longer uses it).
function Wishes.suggestLayout(view: ProfileView): { Placed }
	local homes: { string } = {}
	local others: { string } = {}
	local wild: { string } = {}
	for _, id in ownedIds(view) do
		local b = Buildings.byId[id]
		if b.wildcard then
			table.insert(wild, id)
		elseif b.family == "Home" then
			table.insert(homes, id)
		else
			table.insert(others, id)
		end
	end

	local CELLS = cellsFor(view.bounds)
	local limit = #CELLS - #view.decor
	local out: { Placed } = {}
	local used: { [string]: boolean } = {}
	local hi, oi = 1, 1
	for _, c in CELLS do
		if #out >= limit then
			break
		end
		local even = (c.x + c.z) % 2 == 0
		local id: string? = nil
		if even and hi <= #homes then
			id = homes[hi]
			hi += 1
		elseif not even and oi <= #others then
			id = others[oi]
			oi += 1
		end
		if id ~= nil then
			table.insert(out, { id = id, x = c.x, z = c.z })
			used[Grid.key(c.x, c.z)] = true
		end
	end

	local rest: { string } = table.clone(wild)
	for i = hi, #homes do
		table.insert(rest, homes[i])
	end
	for i = oi, #others do
		table.insert(rest, others[i])
	end
	local ri = 1
	for _, c in CELLS do
		if ri > #rest or #out >= limit then
			break
		end
		local k = Grid.key(c.x, c.z)
		if not used[k] then
			table.insert(out, { id = rest[ri], x = c.x, z = c.z })
			used[k] = true
			ri += 1
		end
	end
	return out
end

local function pick(n: number, rand01Fn: () -> number): number
	local r = rand01Fn()
	local i = math.floor(r * n) + 1
	if i ~= i or i < 1 then
		i = 1
	elseif i > n then
		i = n
	end
	return i
end

-- M13 B40 (D5): generate() never builds a goal around a decoration (no Likes given or received): such ids are skipped as
-- the goal's building and as the partner below. Goals already open are checked by isSatisfied, which is unchanged.
local function likeable(id: string): boolean
	return not Buildings.byId[id].decor
end

-- Is there another owned building (other than one copy of X) that counts as family F? (decorations never count)
local function hasPartner(ids: { string }, x: string, family: string): boolean
	local count = 0
	for _, id in ids do
		local b = Buildings.byId[id]
		if likeable(id) and (b.family == family or b.wildcard) then
			count += 1
		end
	end
	local xb = Buildings.byId[x]
	if likeable(x) and (xb.family == family or xb.wildcard) then
		count -= 1
	end
	return count >= 1
end

local function familyCount(ids: { string }, family: string): number
	local n = 0
	for _, id in ids do
		if likeable(id) and Buildings.byId[id].family == family then
			n += 1
		end
	end
	return n
end

-- One new goal for this family slot, or nil when nothing is doable and unmet right now (e.g. an empty plot); the
-- caller leaves the slot as it is and tries again at the next refill.
function Wishes.generate(family: string, view: ProfileView, rand01Fn: () -> number): Wish?
	local candidates: { [string]: { Wish } } = { neighbor = {}, place_more = {}, pair = {}, city_level = {} }
	local ids = ownedIds(view)
	local free = freeCells(view) -- cell centres that still take a building (computed once per call)
	local hasFreeCell = free > 0

	-- neighbor: X of this slot's family when the player has one, otherwise any owned building.
	local familyIds: { string } = {}
	local anyIds: { string } = {}
	for _, id in unique(ids) do
		if likeable(id) then
			table.insert(anyIds, id)
			if Buildings.byId[id].family == family then
				table.insert(familyIds, id)
			end
		end
	end
	if #familyIds == 0 then
		familyIds = anyIds
	end
	-- A completely full plot skips layout goals: conservative, never undoable.
	if not hasFreeCell then
		familyIds = {}
	end
	for _, x in familyIds do
		for _, f in Buildings.byId[x].likes do
			if hasPartner(ids, x, f) then
				local w: Wish = { kind = "neighbor", params = { building = x, family = f } }
				if not Wishes.isSatisfied(w, view, nil) then
					table.insert(candidates.neighbor, w)
				end
			end
		end
	end

	-- place_more: buildings waiting in storage and room for them
	local placed = placedCount(view)
	local n = math.min(MAX_PLACE_MORE, storageCount(view), free)
	for k = 1, n do
		table.insert(candidates.place_more, { kind = "place_more", params = { count = k, target = placed + k } })
	end

	-- pair: two owned buildings of the two families (exact), room to rearrange, not already side by side
	if hasFreeCell then
		for _, pr in PAIRS[family] or {} do
			local a, b = pr[1], pr[2]
			if familyCount(ids, a) >= 1 and familyCount(ids, b) >= 1 then
				local w: Wish = { kind = "pair", params = { family = a, near = b } }
				if not Wishes.isSatisfied(w, view, nil) then
					table.insert(candidates.pair, w)
				end
			end
		end
	end

	-- city_level: the next level, only when placing what is in storage gets there
	if CityLevel ~= nil and type(view.city) == "table" then
		local level = cityLevelOf(view)
		local reach = CityLevel.reachableLevel(view.city, view.items, view.storage, free, { Buildings = Buildings })
		if reach > level then
			table.insert(candidates.city_level, { kind = "city_level", params = { level = level + 1 } })
		end
	end

	local available: { string } = {}
	for _, k in KINDS do
		if #candidates[k] > 0 then
			table.insert(available, k)
		end
	end
	if #available == 0 then
		return nil
	end
	local kind = available[pick(#available, rand01Fn)]
	local list = candidates[kind]
	return list[pick(#list, rand01Fn)]
end

local function buildingName(id: string?): string
	if id == nil then
		return "a building"
	end
	local b = Buildings.byId[id]
	if b == nil then
		return "a building"
	end
	return b.name
end

local function decorName(id: string?): string
	if id == nil then
		return "Decor"
	end
	local d = Decor.byId and Decor.byId[id]
	if d == nil then
		return "Decor"
	end
	return d.name
end

function Wishes.describe(wish: Wish): Description
	local p = wish.params or {}
	local text: string
	if wish.tutorial == true then
		text = TUTORIAL_TEXT
	elseif wish.kind == "neighbor" then
		local word = FAMILY_WORD[p.family or ""] or "friend"
		text = "Put a " .. word .. " by " .. buildingName(p.building)
	elseif wish.kind == "place_more" then
		local c = p.count or 1
		text = if c == 1 then "Place 1 more building" else "Place " .. tostring(c) .. " more buildings"
	elseif wish.kind == "pair" then
		text = "Put a " .. (FAMILY_WORD[p.family or ""] or "building") .. " next to a " .. (FAMILY_WORD[p.near or ""] or "building")
	elseif wish.kind == "city_level" then
		text = "Reach City Level " .. tostring(p.level or 1)
	elseif wish.kind == "decor" then
		local count = p.count or 1
		local name = decorName(p.decor)
		local what = if count <= 1 then "a " .. name else name .. " x" .. tostring(count)
		if p.building ~= nil then
			text = "Put " .. what .. " by " .. buildingName(p.building)
		else
			text = "Place " .. what
		end
	elseif wish.kind == "joy" then
		-- old saves only (Rules.migrate replaces them); no "Charm" / "Joy" in player text any more
		text = "Get " .. tostring(p.joy or 0) .. " Neighbor Likes"
	else
		text = "Wave at another plot"
	end
	if #text > Config.WISH_TEXT_MAX then
		text = string.sub(text, 1, Config.WISH_TEXT_MAX)
	end
	return { text = text, icon = ICONS[wish.kind] or "wish_visit", reward = { coins = Wishes.reward(wish) } }
end

-- Coins a goal pays when claimed: Tuning.WISH_COIN_REWARD[kind], else this module's default for the new kinds;
-- 0 for kinds without a reward (old `visit`).
function Wishes.reward(wish: Wish): number
	local r = Tuning.WISH_COIN_REWARD and Tuning.WISH_COIN_REWARD[wish.kind]
	if type(r) ~= "number" then
		r = DEFAULT_REWARD[wish.kind]
	end
	return if type(r) == "number" and r > 0 then r else 0
end

return Wishes
