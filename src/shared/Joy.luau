--!strict
-- Neighbor Likes scoring. A building gets +1 star per neighbour building it likes, max 3.
-- Joy = sum of stars. Anything that is not a building (decor, unknown ids) is ignored entirely:
-- it scores nothing and is never a neighbour.
-- Themes pass: stars are local feedback (lit windows, income bonus); the progress number is City Level now
-- (src/shared/CityLevel.luau). The plot's land bounds are enforced by Rules on Place / Move, not by the scoring.
-- Themed buildings score by their family like every other building (Buildings.likes).
--
-- Free-build pass (worker 08, docs/FREEBUILD_PASS.md section 2): "neighbour" = Footprint.neighbors(items, i): the other
-- buildings whose CENTRES are at most 1.125 cells from this building's centre (Footprint.NEIGHBOR_DIST), the 4 nearest
-- (tie-break: distance, cx, cz, index). On a pure grid layout (every item at a cell centre) that is exactly the old
-- edge adjacency (edge neighbours are 1.0 apart, diagonals 1.414), so old cities keep their scores
-- (src/tests/FreebuildSpec.luau proves it against the old cell-map algorithm on every fixture + 50 random layouts).
--
-- How it behaves for players (free poses):
--   * clearly adjacent (edge to edge, centres <= 1.0 apart; two 0.95 footprints can never be closer than 0.95)
--     -> counts, with 0.125 cell (2 nudges of 1/16, 1 stud at 8-stud cells) to spare;
--   * clearly apart (diagonal 1.414, or a gap of more than ~0.18 cell between footprints) -> never counts;
--   * the ONLY place a single 1/16 nudge flips a pair is the band right at 1.125 (9 studs centre to centre at 8-stud
--     cells). Rotation never matters (distance is centre to centre).
--   * a building counts at most its 4 nearest; on a crowded free layout a 5th one inside the ring does not count for it
--     (it may still count the other way round).
-- So the client preview SHOULD show the reach while placing (Joy.preview gives the ring radius and the exact list:
-- which buildings count, which of them this one likes and which like it back); a faint ring of radius
-- Joy.NEIGHBOR_DIST cells around the ghost's centre makes the band visible.

local Config = require(script.Parent.Config)
local Buildings = require(script.Parent.Buildings)
local Footprint = require(script.Parent.Footprint)

export type Item = { id: string, x: number, z: number }
export type JoyResult = { total: number, stars: { [number]: number } }

local Joy = {}

Joy.NEIGHBOR_DIST = Footprint.NEIGHBOR_DIST -- cells, centre to centre
Joy.MAX_NEIGHBORS = Footprint.MAX_NEIGHBORS

local function isCell(x: any, z: any): boolean
	return type(x) == "number" and type(z) == "number" and x == math.floor(x) and z == math.floor(z)
		and math.abs(x) < 1e6 and math.abs(z) < 1e6
end

local function finite(v: any): boolean
	return type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge
end

-- Neighbour index lists of every item (empty for non-buildings): EXACTLY Footprint.neighbors(items, i) for every i
-- (same pose rule, same squared limit + 1e-9, same order: distance, cx, cz, index; at most 4), computed in one pass
-- with a floor-cell bucket map (a centre within 1.125 lies at most 2 floor cells away on each axis), so Joy.compute is
-- O(n) instead of O(n^2) (the client calls it per candidate pose). FreebuildSpec proves the equality on every fixture
-- and on seeded random free layouts.
local LIMIT2 = Footprint.NEIGHBOR_DIST * Footprint.NEIGHBOR_DIST + 1e-9
function Joy.neighborLists(items: { any }): { [number]: { number } }
	local out: { [number]: { number } } = {}
	local px: { [number]: number }, pz: { [number]: number } = {}, {}
	local buckets: { [string]: { number } } = {}
	for i, it in items do
		out[i] = {}
		if type(it) == "table" and Buildings.byId[it.id] ~= nil then
			local x, z = Footprint.pose(it)
			if finite(x) and finite(z) then
				px[i], pz[i] = x, z
				local k = tostring(math.floor(x) + 0) .. "," .. tostring(math.floor(z) + 0)
				local b = buckets[k]
				if b == nil then
					b = {}
					buckets[k] = b
				end
				table.insert(b, i)
			end
		end
	end
	for i, mx in px do
		local mz = pz[i]
		local fx, fz = math.floor(mx), math.floor(mz)
		local found: { { number } } = {}
		for dx = -2, 2 do
			for dz = -2, 2 do
				local b = buckets[tostring(fx + dx + 0) .. "," .. tostring(fz + dz + 0)]
				if b ~= nil then
					for _, j in b do
						if j ~= i then
							local x, z = px[j], pz[j]
							local d2 = (x - mx) * (x - mx) + (z - mz) * (z - mz)
							if d2 <= LIMIT2 then
								table.insert(found, { d2, x, z, j })
							end
						end
					end
				end
			end
		end
		table.sort(found, function(a, b)
			if a[1] ~= b[1] then
				return a[1] < b[1]
			end
			if a[2] ~= b[2] then
				return a[2] < b[2]
			end
			if a[3] ~= b[3] then
				return a[3] < b[3]
			end
			return a[4] < b[4]
		end)
		local list = out[i]
		for n = 1, math.min(#found, Footprint.MAX_NEIGHBORS) do
			table.insert(list, found[n][4])
		end
	end
	return out
end

-- M13 B40 (D5): a decoration-flagged building (Buildings decor = true) gives and receives no Likes (Buildings.likes);
-- it still counts in the 4-nearest neighbour list, so on a crowded free layout it can take one of a building's four
-- slots. oldRules (Economy.oldRatePerMinute only, for the D6 top-up): the pre-M13 rule, decoration Likes counted.
function Joy.compute(items: { Item }, oldRules: boolean?): JoyResult
	local stars: { [number]: number } = {}
	local total = 0
	local lists = Joy.neighborLists(items)
	for i, it in items do
		local s = 0
		local b = Buildings.byId[it.id]
		if b ~= nil then
			for _, j in lists[i] do
				local nb = Buildings.byId[items[j].id]
				if nb ~= nil and (if oldRules then nb.wildcard or Buildings.likesFamily(b, nb.family) else Buildings.likes(b, nb)) then
					s += 1
				end
			end
			if s > Config.MAX_STARS then
				s = Config.MAX_STARS
			end
		end
		stars[i] = s
		total += s
	end
	return { total = total, stars = stars }
end

-- Pure preview for the client (ghost or a selected building). `items` is the layout INCLUDING the building at `index`
-- (Placement: layout + the ghost entry appended). Returns
--   { radius = 1.125, stars = n (0..3), total = Neighbor Likes of the whole layout,
--     neighbors = { { index, id, cx, cz, dist, likes = this building likes it, likedBy = it likes this one,
--                     counted = it counts this one back (it is among ITS 4 nearest) } } nearest first }
-- or nil when items[index] is not a building.
function Joy.preview(items: { any }, index: number): any
	local me = items[index]
	local b = if type(me) == "table" then Buildings.byId[me.id] else nil
	if b == nil then
		return nil
	end
	local res = Joy.compute(items)
	local mx, mz = Footprint.pose(me)
	local list = {}
	for _, j in Footprint.neighbors(items, index) do
		local it = items[j]
		local nb = Buildings.byId[it.id]
		local x, z = Footprint.pose(it)
		table.insert(list, {
			index = j,
			id = it.id,
			cx = x,
			cz = z,
			dist = math.sqrt((x - mx) ^ 2 + (z - mz) ^ 2),
			likes = Buildings.likes(b, nb),
			likedBy = Buildings.likes(nb, b),
			counted = table.find(Footprint.neighbors(items, j), index) ~= nil,
		})
	end
	return { radius = Joy.NEIGHBOR_DIST, stars = res.stars[index] or 0, total = res.total, neighbors = list }
end

-- The three classic families (every building, themed or not, has one of them).
local FAMILIES: { string } = { "Home", "Green", "Shop" }

function Joy.familiesPlaced(items: { Item }): { [string]: boolean }
	local out: { [string]: boolean } = {}
	for _, f in FAMILIES do
		out[f] = false
	end
	for _, it in items do
		local b = Buildings.byId[it.id]
		if b ~= nil and isCell(it.x, it.z) and out[b.family] ~= nil then
			out[b.family] = true
		end
	end
	return out
end

-- Maple Lane: Joy >= MAPLE_LANE_JOY and at least one placed building of each family.
-- Themes pass: kept for old saves and tests only; nothing unlocks from it any more (the 3rd cradle is a City Level unlock).
function Joy.mapleLaneMet(items: { Item }): boolean
	if Joy.compute(items).total < Config.MAPLE_LANE_JOY then
		return false
	end
	local placed = Joy.familiesPlaced(items)
	for _, f in FAMILIES do
		if not placed[f] then
			return false
		end
	end
	return true
end

return Joy
