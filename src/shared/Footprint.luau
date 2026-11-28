--!strict
-- Free placement footprints (docs/FREEBUILD_PASS.md section 2; owner: worker 07). Pure: no services, no state.
-- Lives at ReplicatedStorage.HAC.Shared.Footprint. Used by the server (Rules Place / Move / Store), the client preview
-- (Placement), PlotService / Joy (Neighbor Likes) and QA, so the SAME oriented rectangle is tested everywhere.
--
-- Units are CELLS, plot-relative (grid-mode independent): cell (x, z) spans [x, x + 1) x [z, z + 1), its centre is
-- (x + 0.5, z + 0.5); negative cells exist on bought land. A pose is (cx, cz, rot): centre in cells (a multiple of 1/16)
-- and a turn in degrees (a multiple of 15, 0..345).
-- Rotation sense = the render: CFrame.Angles(0, math.rad(rot), 0) in plot-local space (cell x = local X, cell z = local Z),
-- i.e. the rectangle's local X axis (width w) points along (cos rot, -sin rot) and its local Z axis (depth d) along
-- (sin rot, cos rot) in (x, z). Legacy r = 0..3 is rot = r * 90 (World / PlotService turn by r * pi / 2).
--
-- Saved item (plot.items = buildings, plot.decor = decor):
--   { id, x, z, r }                         legacy grid fields, ALWAYS present and consistent
--   { id, x, z, r, cx, cz, rot }            + free pose; absent on old saves and on snapped items
-- Footprint.pose(item) reads either form; Footprint.write(item, cx, cz, rot) writes the contract form.
--
-- Sizes (cells): buildings 0.95 x 0.95. Decor: Decor.byId[id].size = {w, d} (M15 A2: every catalogue row has one, the
-- scaled art rounded up to whole studs, see Decor.luau; w = local X, d = local Z), else Footprint.DECOR_SIZE[id], else
-- 0.95 x 0.95 (ids the catalogue does not know). No side is ever above 0.95, so every decor rectangle lies inside the
-- old one-cell square at the same pose: nothing that fitted before can overlap now. 0.95 keeps the old rule for
-- buildings: two on different cell centres never overlap (0.05 gap), two things on the same centre always do.
-- DECISION (worker 07): buildings and decor never overlap each other (today's rule is one occupant per cell, decor
-- included), so check() tests the candidate against plot.items AND plot.decor.
--
-- API (all pure and deterministic)
--   Footprint.STEP = { snap = { pos = 1, rot = 90 }, free = { pos = 1 / 16, rot = 15 } }
--   Footprint.EPS = 1e-4                                         overlap / bounds tolerance
--   Footprint.NEIGHBOR_DIST = 1.125, Footprint.MAX_NEIGHBORS = 4
--   Footprint.pose(item) -> cx, cz, rot                         cx or x + 0.5, cz or z + 0.5, rot or r * 90 (NaN if unusable)
--   Footprint.quantize(cx, cz, rot, mode, sx?, sz?) -> cx, cz, rot   mode "snap" (cell centres, 90) | "free" (1/16, 15);
--        M15: sx / sz = the snap SLOT along plot x / z (1, 1/2, 1/4 or 1/8 cell; default 1): "snap" gives the centre of
--        the slot holding the point. Slot centres are 1/16-lattice values, so a slot pose is a valid (free) saved pose.
--   Footprint.snapStep(id, kind?, rot?) -> sx, sz                the snap slots of an item for a turn (rot snapped to
--        90): per axis the smallest of 1/8, 1/4, 1/2, 1 cell that holds its side; buildings and the path: 1, 1
--   Footprint.quantizeFor(id, kind, cx, cz, rot, mode) -> cx, cz, rot   quantize with that item's slots (the client's call)
--   Footprint.onSnap(id, kind, cx, cz, rot) -> boolean           the pose is one Snap mode gives this item
--   Footprint.valid(cx, cz, rot) -> boolean                      finite, on the 1/16 lattice, rot in {0, 15, .., 345}
--   Footprint.corners(cx, cz, rot, w, d) -> { {x, z} } x 4       each corner = { x =, z =, [1] = x, [2] = z }
--   Footprint.overlaps(a, b) -> boolean                          a, b = { cx, cz, rot, w, d } (named or 1..5); SAT;
--                                                                touching edges / overlap <= EPS do NOT overlap
--   Footprint.insideBounds(rect, bounds) -> boolean              bounds = inclusive cell ranges {x0, x1, z0, z1} (named or
--                                                                array); all four corners inside [x0, x1 + 1] x [z0, z1 + 1]
--   Footprint.check(plot, candidate, bounds, ignore, maxBounds?) -> ok, reason?, blocker?
--        plot = { items, decor }; candidate = { cx, cz, rot, w?, d?, id?, kind? } (w / d default to size(id, kind));
--        bounds = the owner's bought land; maxBounds = the plot's maximum land rectangle (default bounds.max, else
--        Land.maxBounds(), always widened to contain bounds); ignore = a saved item table (by reference) to skip (Move).
--        reason, in this priority: "bad_pose" | "outside_plot" | "locked_land" | "overlap" | "road"
--        (M13P2 B54: plot.roads = the saved roads string; a candidate overlapping any road cell is "road")
--        M15: blocker = what is in the way, for "overlap" { kind = "building" | "decor", item = <the saved item> } (the
--        first one in list order, buildings before decor), for "road" { kind = "road", x, z } (the road cell); nil otherwise
--   Footprint.blockerText(blocker) -> player text                "Too close to the <building or decoration name>" |
--        "Keep the road clear"; "Too close to a decoration" for an unknown decoration id; REASON_TEXT.overlap when the
--        blocker is unknown
--   Footprint.freeCells(plot, bounds) -> n                       cell centres of `bounds` where a building still fits
--        (exactly the cells Footprint.check accepts for a 0.95 x 0.95 rectangle at rot 0; FootprintSpec compares)
--   M13P2 B54 roads: Footprint.cellBlocked(plot, x, z) -> boolean (a building / decor footprint overlaps the cell),
--        Footprint.roadCheck(plot, x, z, bounds, erase) -> ok, code? ("bad_cells" | "out_of_land" | "road_blocked")
--   Footprint.neighbors(items, index) -> { index }               other BUILDINGS (Buildings.byId) whose centres are
--        <= 1.125 cells from items[index]'s centre, nearest first (tie: cx, then cz, then index), at most 4
--   Footprint.same(item, cx, cz) -> boolean                      exact pose match (addresses an item for Move / Store)
--   Footprint.size(id, kind?) -> w, d                            kind "building" | "decor" (nil: decor if Decor knows it)
--   extras: Footprint.rect(item, kind?) -> rect, Footprint.isSnapped(cx, cz, rot) -> boolean,
--           Footprint.legacy(cx, cz, rot) -> x, z, r, Footprint.write(item, cx, cz, rot) -> item,
--           Footprint.REASON_TEXT[reason] -> player text
-- Saved-pose semantics did NOT change in M15: valid / isSnapped / write / legacy are as they were (isSnapped = a CELL
-- centre; a slot pose of a small piece is saved with its cx / cz / rot like any free pose). The server never quantizes.

local Buildings = require(script.Parent.Buildings)
local Decor = require(script.Parent.Decor)
local Land = require(script.Parent.Land)
local Grid = require(script.Parent.Grid)
local Roads = require(script.Parent.Roads) -- M13P2 B54

export type Rect = { cx: number, cz: number, rot: number, w: number, d: number }

local Footprint = {}

Footprint.STEP = { snap = { pos = 1, rot = 90 }, free = { pos = 1 / 16, rot = 15 } }
Footprint.EPS = 1e-4
Footprint.NEIGHBOR_DIST = 1.125
Footprint.MAX_NEIGHBORS = 4
Footprint.BUILDING_SIZE = { 0.95, 0.95 }
Footprint.DECOR_DEFAULT = { 0.95, 0.95 }
Footprint.DECOR_SIZE = {} :: { [string]: { number } } -- per decor id override {w, d} for ids without Decor.byId[id].size
Footprint.SNAP_SLOTS = { 1 / 8, 1 / 4, 1 / 2, 1 } -- M15: snap slot sizes in cells, smallest first (Footprint.snapStep)
Footprint.REASONS = { "bad_pose", "outside_plot", "locked_land", "overlap", "road" }
Footprint.REASON_TEXT = {
	bad_pose = "Not here",
	outside_plot = "Off your plot",
	locked_land = "Buy this land first",
	overlap = "Too close to another building",
	road = "Keep the road clear", -- M13P2 B54 (contract P8)
}
-- M15: the words that name what is in the way (Footprint.blockerText). Fixed words; a building's name is appended.
Footprint.BLOCKER_TEXT = {
	building = "Too close to the ", -- + Buildings.byId[id].name, or Decor.byId[id].name for a decoration (FX1)
	decor = "Too close to a decoration", -- only the fallback for a decoration id the catalogue does not know
}

local EPS = Footprint.EPS
local NAN = 0 / 0
local LIMIT = 1e5 -- |cx|, |cz| beyond this are never valid (keeps the * 16 test exact)

local function finite(v: any): boolean
	return type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge
end

local function positive(v: any): boolean
	return finite(v) and v > 0 and v <= 64
end

-- floor(v + 0.5): the one rounding rule (half up) used everywhere here
local function roundHalfUp(v: number): number
	return math.floor(v + 0.5)
end

-- rot (degrees) -> cos, sin; exact for multiples of 90 so snapped rectangles carry no float noise
local function cosSin(rot: number): (number, number)
	local q = rot % 360
	if q == 0 then
		return 1, 0
	elseif q == 90 then
		return 0, 1
	elseif q == 180 then
		return -1, 0
	elseif q == 270 then
		return 0, -1
	end
	local a = math.rad(q)
	return math.cos(a), math.sin(a)
end

-- pose ---------------------------------------------------------------------------------------------------------------

-- cx or x + 0.5, cz or z + 0.5, rot or r * 90. Unusable fields give NaN (valid() is then false, nothing matches it).
function Footprint.pose(item: any): (number, number, number)
	if type(item) ~= "table" then
		return NAN, NAN, NAN
	end
	local cx: number = if type(item.cx) == "number" then item.cx elseif type(item.x) == "number" then item.x + 0.5 else NAN
	local cz: number = if type(item.cz) == "number" then item.cz elseif type(item.z) == "number" then item.z + 0.5 else NAN
	local rot: number
	if type(item.rot) == "number" then
		rot = item.rot
	elseif item.r == nil then
		rot = 0
	elseif type(item.r) == "number" then
		rot = item.r * 90
	else
		rot = NAN
	end
	return cx, cz, rot
end

-- a usable snap slot: 1, 1/2, 1/4 or 1/8 cell (anything else counts as the whole cell)
local function slotOf(v: any): number
	return if v == 0.5 or v == 0.25 or v == 0.125 then v else 1
end

-- Nearest lattice pose. "snap": the centre of the cell holding (cx, cz), rot to the nearest 90; with sx / sz (M15,
-- Footprint.snapStep) the centre of the SLOT holding the point: floor(c / s) * s + s / 2 per axis (s = 1 is the cell
-- centre, exactly the old result; every slot centre is a 1/16-lattice value). "free" (default): 1/16 cell, rot to the
-- nearest 15. rot comes back in 0..345. Non-finite input comes back unchanged (valid() refuses).
function Footprint.quantize(cx: number, cz: number, rot: number, mode: string?, sx: number?, sz: number?): (number, number, number)
	if not (finite(cx) and finite(cz) and finite(rot)) then
		return cx, cz, rot
	end
	if mode == "snap" then
		local r = (roundHalfUp(rot / 90) * 90) % 360
		local ax, az = slotOf(sx), slotOf(sz)
		return math.floor(cx / ax) * ax + ax / 2, math.floor(cz / az) * az + az / 2, r + 0
	end
	local r = (roundHalfUp(rot / 15) * 15) % 360
	return roundHalfUp(cx * 16) / 16 + 0, roundHalfUp(cz * 16) / 16 + 0, r + 0
end

-- Finite, centre on the 1/16 lattice, rot one of 0, 15, .., 345. The server never quantizes silently: off-lattice is bad_pose.
function Footprint.valid(cx: any, cz: any, rot: any): boolean
	if not (finite(cx) and finite(cz) and finite(rot)) then
		return false
	end
	if math.abs(cx) > LIMIT or math.abs(cz) > LIMIT then
		return false
	end
	local x16, z16 = cx * 16, cz * 16
	if x16 ~= math.floor(x16) or z16 ~= math.floor(z16) then
		return false
	end
	return rot >= 0 and rot < 360 and rot == math.floor(rot) and rot % 15 == 0
end

-- Snapped = centre on a cell centre and rot a multiple of 90 (saved WITHOUT cx / cz / rot).
function Footprint.isSnapped(cx: number, cz: number, rot: number): boolean
	return cx - math.floor(cx) == 0.5 and cz - math.floor(cz) == 0.5 and rot % 90 == 0
end

-- Legacy grid fields of a pose: x = floor(cx), z = floor(cz), r = round(rot / 90) % 4.
function Footprint.legacy(cx: number, cz: number, rot: number): (number, number, number)
	return math.floor(cx), math.floor(cz), roundHalfUp(rot / 90) % 4
end

-- Writes a pose into a saved item (contract form): legacy fields always; cx / cz / rot only when not snapped (and
-- cleared when snapped, so a move back onto the grid saves the old shape). Returns the item.
function Footprint.write(item: any, cx: number, cz: number, rot: number): any
	local x, z, r = Footprint.legacy(cx, cz, rot)
	item.x, item.z, item.r = x, z, r
	if Footprint.isSnapped(cx, cz, rot) then
		item.cx, item.cz, item.rot = nil, nil, nil
	else
		item.cx, item.cz, item.rot = cx, cz, rot
	end
	return item
end

-- Exact-pose match (no tolerance: poses are lattice values, compared as saved).
function Footprint.same(item: any, cx: number, cz: number): boolean
	local px, pz = Footprint.pose(item)
	return px == cx and pz == cz
end

-- size -----------------------------------------------------------------------------------------------------------------

function Footprint.size(id: any, kind: string?): (number, number)
	local isDecor = kind == "decor"
	if kind == nil and type(id) == "string" then
		isDecor = Decor.byId[id] ~= nil and Buildings.byId[id] == nil
	end
	if isDecor then
		local def: any = if type(id) == "string" then Decor.byId[id] else nil
		local s = def and def.size
		if type(s) == "table" and positive(s[1]) and positive(s[2]) then
			return s[1], s[2]
		end
		local o = if type(id) == "string" then Footprint.DECOR_SIZE[id] else nil
		if type(o) == "table" and positive(o[1]) and positive(o[2]) then
			return o[1], o[2]
		end
		return Footprint.DECOR_DEFAULT[1], Footprint.DECOR_DEFAULT[2]
	end
	return Footprint.BUILDING_SIZE[1], Footprint.BUILDING_SIZE[2]
end

-- The oriented rectangle of a saved item (kind as in size()).
function Footprint.rect(item: any, kind: string?): Rect
	local cx, cz, rot = Footprint.pose(item)
	local w, d = Footprint.size(if type(item) == "table" then item.id else nil, kind)
	return { cx = cx, cz = cz, rot = rot, w = w, d = d }
end

-- snap slots (M15 A2) ----------------------------------------------------------------------------------------------
-- In Snap mode a piece sits in the middle of a SLOT: per axis the smallest of 1/8, 1/4, 1/2, 1 cell that holds its side.
-- Slots divide the cell evenly, so pieces of one kind tile it and line up with the cell edges:
--   a hedge / picket fence (0.5 long): two per cell end to end, edge to edge; rows 1/4 (hedge) or 1/8 (fence) deep,
--   the first and the last row flush with the cell edge;
--   a bench (0.375 x 0.25): two per cell along its length, each centred in its half; four rows deep, so the first row
--   lies flush beside a path tile or a house in the next cell;
--   a building or the path (0.95): the cell centre, as before.
-- A quarter turn swaps the two slots (the width of the piece then runs along z).
function Footprint.snapStep(id: any, kind: string?, rot: number?): (number, number)
	local w, d = Footprint.size(id, kind)
	local function slot(side: number): number
		for _, s in Footprint.SNAP_SLOTS do
			if side <= s + EPS then
				return s
			end
		end
		return 1
	end
	local sw, sd = slot(w), slot(d)
	if finite(rot) and roundHalfUp((rot :: number) / 90) % 2 == 1 then
		return sd, sw
	end
	return sw, sd
end

-- quantize for one item: "snap" uses the slots of that item for the snapped turn, "free" is the plain 1/16 lattice
function Footprint.quantizeFor(id: any, kind: string?, cx: number, cz: number, rot: number, mode: string?): (number, number, number)
	if mode ~= "snap" or not finite(rot) then
		return Footprint.quantize(cx, cz, rot, mode)
	end
	local r = (roundHalfUp(rot / 90) * 90) % 360
	local sx, sz = Footprint.snapStep(id, kind, r)
	return Footprint.quantize(cx, cz, r, "snap", sx, sz)
end

-- Is this pose one that Snap mode gives this item (slot centre, turn a multiple of 90)? For a building this equals
-- isSnapped. The client uses it to decide whether a picked-up item is "on the grid" (isSnapped stays the SAVE rule).
function Footprint.onSnap(id: any, kind: string?, cx: number, cz: number, rot: number): boolean
	if not Footprint.valid(cx, cz, rot) or rot % 90 ~= 0 then
		return false
	end
	local qx, qz = Footprint.quantizeFor(id, kind, cx, cz, rot, "snap")
	return qx == cx and qz == cz
end

-- geometry -------------------------------------------------------------------------------------------------------------

-- {cx, cz, rot, w, d} from a named or array rect
local function unpackRect(r: any): (number, number, number, number, number)
	if r.cx ~= nil then
		return r.cx, r.cz, r.rot or 0, r.w, r.d
	end
	return r[1], r[2], r[3] or 0, r[4], r[5]
end

-- Corners in order local (-w/2, -d/2), (+w/2, -d/2), (+w/2, +d/2), (-w/2, +d/2).
function Footprint.corners(cx: number, cz: number, rot: number, w: number, d: number): { any }
	local c, s = cosSin(rot)
	local hw, hd = w / 2, d / 2
	local out = {}
	for _, uv in { { -hw, -hd }, { hw, -hd }, { hw, hd }, { -hw, hd } } do
		local u, v = uv[1], uv[2]
		local x = cx + u * c + v * s
		local z = cz - u * s + v * c
		table.insert(out, { x = x, z = z, x, z })
	end
	return out
end

-- Separating axis test on two oriented rectangles. Axes: each rectangle's local X (c, -s) and Z (s, c). On an axis n the
-- rectangle's half-projection is hw * |X . n| + hd * |Z . n|. The rectangles overlap only if, on all four axes, the
-- centre distance is below the sum of half-projections by more than EPS (so touching edges never overlap).
function Footprint.overlaps(a: any, b: any): boolean
	local ax, az, arot, aw, ad = unpackRect(a)
	local bx, bz, brot, bw, bd = unpackRect(b)
	if not (finite(ax) and finite(az) and finite(arot) and positive(aw) and positive(ad)) then
		return false
	end
	if not (finite(bx) and finite(bz) and finite(brot) and positive(bw) and positive(bd)) then
		return false
	end
	local ac, as = cosSin(arot)
	local bc, bs = cosSin(brot)
	-- local axes (x, z) of both rectangles
	local aXx, aXz, aZx, aZz = ac, -as, as, ac
	local bXx, bXz, bZx, bZz = bc, -bs, bs, bc
	local dx, dz = bx - ax, bz - az
	local ahw, ahd, bhw, bhd = aw / 2, ad / 2, bw / 2, bd / 2
	for _, n in { { aXx, aXz }, { aZx, aZz }, { bXx, bXz }, { bZx, bZz } } do
		local nx, nz = n[1], n[2]
		local ra = ahw * math.abs(aXx * nx + aXz * nz) + ahd * math.abs(aZx * nx + aZz * nz)
		local rb = bhw * math.abs(bXx * nx + bXz * nz) + bhd * math.abs(bZx * nx + bZz * nz)
		if math.abs(dx * nx + dz * nz) >= ra + rb - EPS then
			return false -- separated (or only touching) on this axis
		end
	end
	return true
end

-- All four corners inside the inclusive cell bounds' area [x0, x1 + 1] x [z0, z1 + 1] (EPS tolerance). Bad bounds or a
-- bad rect -> false (never "everything allowed").
function Footprint.insideBounds(rect: any, bounds: any): boolean
	local x0, x1, z0, z1 = Grid.unpackBounds(bounds)
	if x0 == nil then
		return false
	end
	local cx, cz, rot, w, d = unpackRect(rect)
	if not (finite(cx) and finite(cz) and finite(rot) and positive(w) and positive(d)) then
		return false
	end
	local lo_x, hi_x = (x0 :: number) - EPS, (x1 :: number) + 1 + EPS
	local lo_z, hi_z = (z0 :: number) - EPS, (z1 :: number) + 1 + EPS
	for _, p in Footprint.corners(cx, cz, rot, w, d) do
		if p.x < lo_x or p.x > hi_x or p.z < lo_z or p.z > hi_z then
			return false
		end
	end
	return true
end

local function union(a: any, b: any): any?
	local ax0, ax1, az0, az1 = Grid.unpackBounds(a)
	local bx0, bx1, bz0, bz1 = Grid.unpackBounds(b)
	if ax0 == nil then
		return if bx0 == nil then nil else { x0 = bx0, x1 = bx1, z0 = bz0, z1 = bz1 }
	end
	if bx0 == nil then
		return { x0 = ax0, x1 = ax1, z0 = az0, z1 = az1 }
	end
	return {
		x0 = math.min(ax0 :: number, bx0 :: number),
		x1 = math.max(ax1 :: number, bx1 :: number),
		z0 = math.min(az0 :: number, bz0 :: number),
		z1 = math.max(az1 :: number, bz1 :: number),
	}
end

-- M13P2 B54 (contract P8): road cells. A road cell is the whole cell square [x, x + 1] x [z, z + 1]; a footprint
-- "touches" it when Footprint.overlaps says so (sharing an edge does not count), so a building on the next cell is fine.
local function cellRect(x: number, z: number): Rect
	return { cx = x + 0.5, cz = z + 0.5, rot = 0, w = 1, d = 1 }
end

-- any road cell of `roads` (the saved string) under the oriented rectangle -> (true, x, z) of the first one found
local function onRoad(roads: any, rect: Rect): (boolean, number?, number?)
	local set = Roads.decode(roads)
	if next(set) == nil then
		return false, nil, nil
	end
	local x0, x1, z0, z1 = math.huge, -math.huge, math.huge, -math.huge
	for _, p in Footprint.corners(rect.cx, rect.cz, rect.rot, rect.w, rect.d) do
		x0, x1, z0, z1 = math.min(x0, p.x), math.max(x1, p.x), math.min(z0, p.z), math.max(z1, p.z)
	end
	for z = math.floor(z0), math.floor(z1) do
		for x = math.floor(x0), math.floor(x1) do
			if Roads.has(set, x, z) and Footprint.overlaps(rect, cellRect(x, z)) then
				return true, x, z
			end
		end
	end
	return false, nil, nil
end

-- a placed building or decor footprint of `plot` ({items, decor}) overlaps cell (x, z): no road may be laid there
function Footprint.cellBlocked(plot: any, x: number, z: number): boolean
	local cell = cellRect(x, z)
	if type(plot) == "table" then
		for _, pair in { { plot.items, "building" }, { plot.decor, "decor" } } do
			if type(pair[1]) == "table" then
				for _, it in pair[1] do
					if type(it) == "table" and Footprint.overlaps(cell, Footprint.rect(it, pair[2])) then
						return true
					end
				end
			end
		end
	end
	return false
end

-- The one road-cell rule (server LayRoad / EraseRoad, client paint preview): a whole cell of the Roads frame
-- ("bad_cells"), on the owner's bought land `bounds` ("out_of_land"), and for laying (erase false) under no building /
-- decor footprint ("road_blocked").
function Footprint.roadCheck(plot: any, x: any, z: any, bounds: any, erase: boolean?): (boolean, string?)
	if Roads.index(x, z) == nil then
		return false, "bad_cells"
	end
	local x0, x1, z0, z1 = Grid.unpackBounds(bounds)
	if x0 == nil or x < (x0 :: number) or x > (x1 :: number) or z < (z0 :: number) or z > (z1 :: number) then
		return false, "out_of_land"
	end
	if not erase and Footprint.cellBlocked(plot, x, z) then
		return false, "road_blocked"
	end
	return true, nil
end

-- Placement test of one candidate against the plot. Priority: bad_pose, outside_plot, locked_land, overlap, road.
-- Existing items whose saved pose is unusable are skipped (they cannot be drawn either; Rules.migrate repairs them).
-- M15: the third value names what is in the way (see the header); callers that read two values are unaffected.
function Footprint.check(plot: any, candidate: any, bounds: any, ignore: any?, maxBounds: any?): (boolean, string?, any?)
	if type(candidate) ~= "table" then
		return false, "bad_pose", nil
	end
	local cx, cz, rot = candidate.cx, candidate.cz, candidate.rot
	if rot == nil then
		rot = 0
	end
	if not Footprint.valid(cx, cz, rot) then
		return false, "bad_pose", nil
	end
	local w, d = candidate.w, candidate.d
	if w == nil or d == nil then
		w, d = Footprint.size(candidate.id, candidate.kind)
	end
	if not (positive(w) and positive(d)) then
		return false, "bad_pose", nil
	end
	local rect: Rect = { cx = cx, cz = cz, rot = rot, w = w, d = d }
	local max = maxBounds
	if max == nil and type(bounds) == "table" and type(bounds.max) == "table" then
		max = bounds.max
	end
	if max == nil then
		max = Land.maxBounds()
	end
	max = union(max, bounds)
	if max == nil or not Footprint.insideBounds(rect, max) then
		return false, "outside_plot", nil
	end
	if not Footprint.insideBounds(rect, bounds) then
		return false, "locked_land", nil
	end
	if type(plot) == "table" then
		for _, pair in { { plot.items, "building" }, { plot.decor, "decor" } } do
			local list, kind = pair[1], pair[2]
			if type(list) == "table" then
				for _, it in list do
					if it ~= ignore and type(it) == "table" and Footprint.overlaps(rect, Footprint.rect(it, kind)) then
						return false, "overlap", { kind = kind, item = it }
					end
				end
			end
		end
		if plot.roads ~= nil then
			local hit, rx, rz = onRoad(plot.roads, rect)
			if hit then
				return false, "road", { kind = "road", x = rx, z = rz } -- M13P2 B54
			end
		end
	end
	return true, nil, nil
end

-- The words for what is in the way (M15 A1 feedback). A building is named ("Too close to the Corner Bakery"), and so
-- is a decoration (M15 FX1, lead's call: "Too close to the Bench", "Too close to the Path"; "Too close to a
-- decoration" only for a decoration id the catalogue does not know), a road cell gives the road words; anything else
-- (no blocker, a building id the catalogue does not know) the old sentence REASON_TEXT.overlap.
function Footprint.blockerText(blocker: any): string
	if type(blocker) == "table" then
		if blocker.kind == "road" then
			return Footprint.REASON_TEXT.road
		end
		local id = if type(blocker.item) == "table" then blocker.item.id else nil
		if blocker.kind == "decor" then
			local d = if type(id) == "string" then (Decor.byId :: any)[id] else nil
			if d ~= nil and type(d.name) == "string" and d.name ~= "" then
				return Footprint.BLOCKER_TEXT.building .. d.name
			end
			return Footprint.BLOCKER_TEXT.decor
		elseif blocker.kind == "building" and type(id) == "string" then
			local b = Buildings.byId[id]
			if b ~= nil and type(b.name) == "string" and b.name ~= "" then
				return Footprint.BLOCKER_TEXT.building .. b.name
			end
		end
	end
	return Footprint.REASON_TEXT.overlap
end

-- How many cell centres of `bounds` still take a building (M15: the "is there room" count of Wishes). The answer is
-- exactly the number of cells (x, z) in `bounds` for which Footprint.check(plot, {cx = x + 0.5, cz = z + 0.5, rot = 0,
-- building size}, bounds) is true (FootprintSpec compares the two on every fixture and on random plots), but it is
-- computed the cheap way round: each placed item marks the few cell centres its rectangle reaches (the same
-- Footprint.overlaps test; at most 9 cells for a full-size item, usually 1 to 4), then the unmarked cells are counted.
-- Cost: about (items + decor) x 4 overlap tests plus one pass over the cells, instead of cells x (items + decor).
-- Buildings standing on k different free centres never overlap each other, so k is also how many more buildings fit at
-- once (a lower bound: free poses can pack tighter). plot = { items, decor, roads? }.
function Footprint.freeCells(plot: any, bounds: any): number
	local x0, x1, z0, z1 = Grid.unpackBounds(bounds)
	if x0 == nil or type(plot) ~= "table" then
		return 0
	end
	local bx0, bx1, bz0, bz1 = x0 :: number, x1 :: number, z0 :: number, z1 :: number
	local nx = bx1 - bx0 + 1
	local W, D = Footprint.BUILDING_SIZE[1], Footprint.BUILDING_SIZE[2]
	local blocked: { [number]: boolean } = {}
	local cell: Rect = { cx = 0, cz = 0, rot = 0, w = W, d = D }
	for _, pair in { { plot.items, "building" }, { plot.decor, "decor" } } do
		local list, kind = pair[1], pair[2]
		if type(list) == "table" then
			for _, it in list do
				if type(it) == "table" then
					local r = Footprint.rect(it, kind)
					if finite(r.cx) and finite(r.cz) and finite(r.rot) and positive(r.w) and positive(r.d) then
						local c, s = cosSin(r.rot)
						local hx = (math.abs(c) * r.w + math.abs(s) * r.d) / 2 + W / 2
						local hz = (math.abs(s) * r.w + math.abs(c) * r.d) / 2 + D / 2
						-- only cells whose centre is strictly nearer than the two half extents on both axes can overlap
						for z = math.max(bz0, math.floor(r.cz - hz - 0.5) + 1), math.min(bz1, math.ceil(r.cz + hz - 0.5) - 1) do
							for x = math.max(bx0, math.floor(r.cx - hx - 0.5) + 1), math.min(bx1, math.ceil(r.cx + hx - 0.5) - 1) do
								local k = (z - bz0) * nx + (x - bx0)
								if not blocked[k] then
									cell.cx, cell.cz = x + 0.5, z + 0.5
									if Footprint.overlaps(cell, r) then
										blocked[k] = true
									end
								end
							end
						end
					end
				end
			end
		end
	end
	local set = if plot.roads ~= nil then Roads.decode(plot.roads) else nil
	if set ~= nil and next(set) == nil then
		set = nil
	end
	local free = 0
	for z = bz0, bz1 do
		for x = bx0, bx1 do
			if not blocked[(z - bz0) * nx + (x - bx0)] and not (set ~= nil and Roads.has(set, x, z)) then
				free += 1
			end
		end
	end
	return free
end

-- neighbours -----------------------------------------------------------------------------------------------------------

-- Neighbor Likes adjacency: other buildings with centre distance <= 1.125 cells (compared squared: 1.265625 is exact),
-- nearest first, tie-break cx, then cz, then index; at most 4. On a pure grid layout this is exactly the old orthogonal
-- edge adjacency (distance 1; diagonals are 1.414). Non-buildings (unknown ids) are never neighbours and have none.
function Footprint.neighbors(items: { any }, index: number): { number }
	local out: { number } = {}
	local me = items[index]
	if type(me) ~= "table" or Buildings.byId[me.id] == nil then
		return out
	end
	local mx, mz = Footprint.pose(me)
	if not (finite(mx) and finite(mz)) then
		return out
	end
	local limit = Footprint.NEIGHBOR_DIST * Footprint.NEIGHBOR_DIST
	local found: { { any } } = {}
	for j, it in items do
		if j ~= index and type(it) == "table" and Buildings.byId[it.id] ~= nil then
			local x, z = Footprint.pose(it)
			if finite(x) and finite(z) then
				local d2 = (x - mx) * (x - mx) + (z - mz) * (z - mz)
				if d2 <= limit + 1e-9 then
					table.insert(found, { d2, x, z, j })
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
	for i = 1, math.min(#found, Footprint.MAX_NEIGHBORS) do
		table.insert(out, found[i][4])
	end
	return out
end

return Footprint
