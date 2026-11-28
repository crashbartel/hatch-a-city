--!strict
-- Decor catalogue (docs/THEMES_PASS.md section 7). `path` is flat but is treated as a normal occupant. Decor never
-- counts toward Neighbor Likes or income (looks only). Nothing may overlap anything (Footprint.check), so a decoration
-- reserves its own footprint rectangle: since M15 that is the size of its art, not a whole cell (see below).
--
-- Placing decor needs an owned copy (profile.decorOwned[id] > 0, Rules/T3), storing a placed decor returns it to
-- decorOwned. The Garden Stall sells decor for earned coins (M13P2 B51: Tuning.DECOR_SHOP, Rules BuyDecor). The five
-- `legacy = true` ids are the old free catalogue (old saves may have them placed; Decor.countPlaced migrates them).
-- Decor.CAP = 40: at most that many decorations stand on one plot (Rules Place refuses "decor_full"; PlaceCheck tells
-- the player before the request is sent).
--
-- M14 P4 DC1 (contract M14_PART4 5a, docs/m14/D3_new_decorations_list.md): 21 new ids (26 kinds). Every decoration has
-- a `group` (Decor.GROUPS, words Decor.GROUP_WORD): the stall's tabs and the Inventory's decor chips. The group is
-- NEVER put in a `theme` field ("garden" is also the retired Garden theme's key). `light = true` marks a piece with a
-- lit part (stage1_lights): ImportDecor's stand-in gets a lit part from it; the client lights it at night through the
-- existing stage1_lights route (World SNOW.landLight / registerLights), so no id list lives in client code.
--
-- FOOTPRINTS (M15 A2, worker W1; docs/m15/W1_footprint_rules.md). Footprint.size reads row.size = { w, d } in CELLS:
-- w along the piece's local X (its long side for a bench or a hedge), d along its local Z (front to back). The numbers
-- are NOT typed by hand. Each row carries `art = { X, Z }`: the authored art's extent in studs, measured
-- SYMMETRICALLY about the piece's pivot (2 x the farthest reach on local X / local Z, the import manifest's own
-- per-piece scale included; the art is not centred on its pivot, e.g. the bench reaches 0.82 forward and 1.395 back, and
-- the footprint rectangle is centred on the pose, so only the symmetric extent covers the art at every turn). The
-- `art` fields are generated from studio/DecorManifest*.luau by `python tools/decor_sizes.py --write` and checked by
-- `--check`; DecorSpec also measures the templates in ReplicatedStorage.HAC.Assets.Decor against them.
-- At load (Decor.resize) every row with `art` gets
--     size = min(ceil(art * factor * 8 / cell - Decor.SLACK) / 8, 0.95)   per axis, at least 1/8 cell
-- where factor = Decor.scaleOf(id) = the draw factor of decoration art (Config GRID art.decorScale, worker W2's
-- Grid.fitModel) x the row's optional `scale`, and cell = Config.CELL_STUDS. With the 8-stud cell one eighth of a cell
-- is one stud: the footprint is the scaled art rounded UP to whole studs, never above the old 0.95 x 0.95 square (so a
-- saved layout can never start to overlap: every new rectangle lies inside the old square at the same pose).
-- `path` has no `art`: it is drawn at full size and tiles per cell, its `size` is the literal 0.95 x 0.95.
-- Change the factor in ONE place (Config); the sizes follow at the next load. DecorSpec pins the table for 0.5: after
-- a factor change it (and FootprintSpec's snap cases) print a SKIP line until the pinned table is regenerated with
-- `python tools/decor_sizes.py --luau --factor F`. Every other check holds for any factor (run at 0.45 and 0.65).
-- Until Config carries art.decorScale (W2's package) the "fit" mode uses Decor.BUILD_SCALE = 0.5 (lead ruling R15-4).
--
-- Decor.isFree is DEPRECATED: it no longer means "free to place". It stays only because Wishes.luau (T3) still reads it
-- to count decor for `decor` wishes of old saves; it returns true for the legacy ids. T3: switch that read to
-- Decor.isLegacy (same answer) and drop isFree.

local Config = require(script.Parent.Config) :: any

export type DecorDef = {
	id: string, name: string, legacy: boolean, flat: boolean, group: string, light: boolean?,
	art: { number }?, -- authored pivot-symmetric extent { X, Z } in studs (generated: tools/decor_sizes.py)
	scale: number?, -- optional per-id draw factor on top of the global one (W2)
	size: { number }?, -- footprint { w, d } in cells: literal on `path`, computed by Decor.resize on every row with `art`
}

local list: { DecorDef } = {
	{ id = "flowerbed", name = "Flowerbed", legacy = true, flat = false, group = "garden", art = { 6.04, 6.04 } },
	{ id = "lamp_post", name = "Lamp Post", legacy = true, flat = false, group = "lights", light = true, art = { 1.5, 1.5 } },
	{ id = "bench", name = "Bench", legacy = true, flat = false, group = "street", art = { 4.5, 2.79 } },
	{ id = "hedge", name = "Hedge", legacy = true, flat = false, group = "garden", art = { 7.9, 2.228 } },
	{ id = "path", name = "Path", legacy = true, flat = true, group = "street", size = { 0.95, 0.95 } },
	-- M14 P4 (contract 5a): garden 6, street 5, lights 5, winter 5
	{ id = "tulip_planter", name = "Tulip Planter", legacy = false, flat = false, group = "garden", art = { 6.4, 1.94 } },
	{ id = "round_shrub", name = "Round Shrub", legacy = false, flat = false, group = "garden", art = { 5.106, 4.839 } },
	{ id = "small_pine", name = "Little Pine", legacy = false, flat = false, group = "garden", art = { 5.546, 6.156 } },
	{ id = "bird_bath", name = "Bird Bath", legacy = false, flat = false, group = "garden", art = { 3.358, 3.104 } },
	{ id = "topiary_ball", name = "Topiary Ball", legacy = false, flat = false, group = "garden", art = { 3.116, 3.188 } },
	{ id = "rose_arch", name = "Rose Arch", legacy = false, flat = false, group = "garden", art = { 6.176, 2.248 } },
	{ id = "picnic_table", name = "Picnic Table", legacy = false, flat = false, group = "street", art = { 5, 4.3 } },
	{ id = "picket_fence", name = "Picket Fence", legacy = false, flat = false, group = "street", art = { 7.6, 0.84 } },
	{ id = "little_fountain", name = "Little Fountain", legacy = false, flat = false, group = "street", art = { 6.376, 6.376 } },
	{ id = "bike_rack", name = "Bike Rack", legacy = false, flat = false, group = "street", art = { 7.1, 2 } },
	{ id = "flower_cart", name = "Flower Cart", legacy = false, flat = false, group = "street", art = { 7.024, 2.84 } },
	{ id = "candy_lamp", name = "Candy Cane Lamp", legacy = false, flat = false, group = "lights", light = true, art = { 3.48, 1.86 } },
	{ id = "fire_bowl", name = "Fire Bowl", legacy = false, flat = false, group = "lights", light = true, art = { 2.368, 2.496 } },
	{ id = "string_lights", name = "String Lights", legacy = false, flat = false, group = "lights", light = true, art = { 7.48, 0.624 } },
	{ id = "lantern_stand", name = "Lantern Stand", legacy = false, flat = false, group = "lights", light = true, art = { 5.9, 1.8 } },
	{ id = "twinkle_bush", name = "Twinkle Bush", legacy = false, flat = false, group = "lights", light = true, art = { 4.456, 4.322 } },
	{ id = "snowman", name = "Snowman", legacy = false, flat = false, group = "winter", art = { 4.984, 2.34 } },
	{ id = "festive_tree", name = "Festive Tree", legacy = false, flat = false, group = "winter", light = true, art = { 4.1, 4.1 } },
	{ id = "gift_pile", name = "Gift Pile", legacy = false, flat = false, group = "winter", art = { 5.506, 3.326 } },
	{ id = "snow_sled", name = "Snow Sled", legacy = false, flat = false, group = "winter", art = { 5.96, 1.828 } },
	{ id = "snow_fort", name = "Snow Fort", legacy = false, flat = false, group = "winter", art = { 6.576, 5.798 } },
}

-- the stall's tabs / the Inventory's decor chips, in this order; one word each (player-facing)
local GROUPS: { string } = { "garden", "street", "lights", "winter" }
local GROUP_WORD: { [string]: string } = { garden = "Garden", street = "Street", lights = "Lights", winter = "Winter" }

local byId: { [string]: DecorDef } = {}
local order: { string } = {}
for _, d in list do
	byId[d.id] = d
	table.insert(order, d.id)
end

local Decor = {
	list = list,
	byId = byId,
	order = order,
	GROUPS = GROUPS,
	GROUP_WORD = GROUP_WORD,
	CAP = 40, -- decorations standing on one plot at most (Rules Place "decor_full", PlaceCheck)
	MAX_SIZE = 0.95, -- no footprint side is ever larger (the old one-cell square)
	SLACK = 0, -- eighths of a cell forgiven when rounding up (0 = the footprint always covers the art)
	BUILD_SCALE = 0.5, -- "fit" mode's factor while Config has no art.decorScale (R15-4); Config wins once it has one
	sizedAt = 0, -- the base factor the rows' sizes were last computed for (Decor.resize)
}

-- footprints (M15 A2; the rule is in the header) ----------------------------------------------------------------------

local function sane(v: any): boolean
	return type(v) == "number" and v == v and v > 0 and v < 1e4
end

-- The draw factor of decoration art in the active grid mode, before a row's own `scale`: art.decorScale when the mode
-- has one (W2), else what the mode's older path draws (a "scale" mode: its uniform factor; "fit": BUILD_SCALE until
-- Config carries the number; anything else: authored size).
function Decor.modeScale(): number
	local art = if type(Config.GRID) == "table" then Config.GRID.art else nil
	if type(art) == "table" then
		if sane(art.decorScale) then
			return art.decorScale
		elseif art.mode == "scale" and sane(art.scale) then
			return art.scale
		elseif art.mode == "fit" then
			return Decor.BUILD_SCALE
		end
	end
	return 1
end

-- The draw factor this module assumes for `id`'s art: `base` (default modeScale()) x the row's optional `scale`.
-- 1 for an id without `art` (the path, unknown ids): they are drawn as authored.
function Decor.scaleOf(id: any, base: number?): number
	local d = if type(id) == "string" then byId[id] else nil
	if d == nil or type(d.art) ~= "table" then
		return 1
	end
	return (if sane(base) then base :: number else Decor.modeScale()) * (if sane(d.scale) then d.scale :: number else 1)
end

-- THE rule (pure): an authored extent in studs at a draw factor -> one footprint side in cells. Whole eighths of a
-- cell (whole studs with the 8-stud cell), rounded up, at least one eighth, never above MAX_SIZE.
function Decor.side(extent: number, factor: number, cell: number?): number
	local c = if sane(cell) then cell :: number else Config.CELL_STUDS
	local n = math.max(1, math.ceil(extent * factor * 8 / c - Decor.SLACK - 1e-9))
	return math.min(n / 8, Decor.MAX_SIZE)
end

-- Footprint (w, d) in cells of a known id at `base` (default: the active mode's factor); nil for an unknown id.
-- A row without `art` gives its literal `size`, else the full square.
function Decor.sizeFor(id: any, base: number?): (number?, number?)
	local d = if type(id) == "string" then byId[id] else nil
	if d == nil then
		return nil, nil
	end
	local art = d.art
	if type(art) == "table" and sane(art[1]) and sane(art[2]) then
		local f = Decor.scaleOf(id, base)
		return Decor.side(art[1], f), Decor.side(art[2], f)
	end
	local s = d.size
	if type(s) == "table" and sane(s[1]) and sane(s[2]) then
		return math.min(s[1], Decor.MAX_SIZE), math.min(s[2], Decor.MAX_SIZE)
	end
	return Decor.MAX_SIZE, Decor.MAX_SIZE
end

-- Fills row.size for every row with `art` (run once at load, below). `base` nil = the active mode's factor. Specs and
-- Studio comparisons may call it again with another factor (and once more without one to restore). Returns the factor.
function Decor.resize(base: number?): number
	local f = if sane(base) then base :: number else Decor.modeScale()
	for _, d in list do
		if type(d.art) == "table" then
			local w, dd = Decor.sizeFor(d.id, f)
			d.size = { w :: number, dd :: number }
		end
	end
	Decor.sizedAt = f
	return f
end

-- the group of a decor id ("garden" | "street" | "lights" | "winter"), nil for an id this catalogue does not know
function Decor.groupOf(id: string): string?
	local d = byId[id]
	return if d then d.group else nil
end

function Decor.isDecor(id: string): boolean
	return byId[id] ~= nil
end

-- One of the ids from the old free catalogue (old saves may have them placed).
function Decor.isLegacy(id: string): boolean
	local d = byId[id]
	return d ~= nil and d.legacy
end

-- DEPRECATED (see the header): same as isLegacy. Does NOT mean the decor can be placed without owning it.
function Decor.isFree(id: string): boolean
	return Decor.isLegacy(id)
end

-- decorOwned[id] read safely (a non-negative integer, else 0). Whether decorOwned counts copies in the inventory only
-- or placed ones too is Rules' choice (T3); canPlace assumes "copies available to place".
function Decor.ownedCount(decorOwned: any, id: string): number
	local n = if type(decorOwned) == "table" then decorOwned[id] else nil
	if type(n) ~= "number" or n ~= n or n < 0 or n == math.huge then
		return 0
	end
	return math.floor(n)
end

-- Placing requires an owned copy (and a known id).
function Decor.canPlace(decorOwned: any, id: string): boolean
	return byId[id] ~= nil and Decor.ownedCount(decorOwned, id) > 0
end

-- Migration helper: {[decorId] = count} of the known decor in a placed-decor list ({ {id, x, z} }). Unknown ids are
-- skipped. Rules decides whether these counts become decorOwned (contract: placed decor stays the player's).
function Decor.countPlaced(placed: any): { [string]: number }
	local out: { [string]: number } = {}
	if type(placed) ~= "table" then
		return out
	end
	for _, d in placed do
		if type(d) == "table" and type(d.id) == "string" and byId[d.id] ~= nil then
			out[d.id] = (out[d.id] or 0) + 1
		end
	end
	return out
end

Decor.resize()

return Decor
