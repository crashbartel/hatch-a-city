--!strict
-- M13P2 B53: player roads inside a plot (contract M13_PART2 P7). Pure: no Instances, no services.
-- These are NOT the shared street's moving lanes (server RoadLanes.luau, Tuning.ROAD).
--
-- Saved as profile.plot.roads, a bit mask over the fixed plot-relative cell frame x -4..11, z -12..7 (320 cells).
-- Hex digit k (1-based) holds bits 4(k-1) .. 4(k-1)+3, bit i worth 2^(i % 4) in its digit.
--   bit index: z >= -8: i = (z + 8) * 16 + (x + 4)            (0..255, exactly the M13 "1:" index)
--              z <  -8: i = 256 + (z + 12) * 16 + (x + 4)     (256..319, the rows the M14 land ladder added)
--   "1:<64 hex>" = bits 0..255 (written whenever no bit >= 256 is set, so older code and checkpoint 10 still read it)
--   "2:<80 hex>" = bits 0..319; its first 64 digits are a v1 payload. M14 P1 (lead ruling on F1): a v1 string loads
--                  with every cell unchanged (lossless), and re-encodes byte-identical while it has no new-row cell.
-- Missing = no roads. Roads.decode never errors and reads anything else as no roads; Roads.valid(s) tells a malformed
-- string apart from nil so callers can leave it untouched instead of re-encoding it as empty (Rules.migrate, strokes).
-- A set is a plain table { [bitIndex] = true } (Roads.index gives the key of a cell, Roads.cell the inverse).
--
-- shapeAt(set, x, z, bounds) -> piece, turn: piece from the four neighbours (single, end, straight, corner, tee, cross),
-- turn = quarter turns (0..3) of the canonical piece below. A side counts as connected when the neighbour is a road
-- or is the porch (+z of the porch row z = 7, x 0..7). M14 R1: the land edge is closed (it used to count as open).
-- shapeFill(set, x, z, bounds) -> piece, turn, fill: the same plus the corner squares (M14 R2, see the function).
-- Sides in turn order: 1 = +x, 2 = +z, 3 = -x, 4 = -z; turn t moves side s to side ((s - 1 + t) % 4) + 1.
-- Canonical (turn 0) open sides: end {+x}, straight {+x, -x}, corner {+x, +z}, tee {+x, +z, -x}, cross all.

local Grid = require(script.Parent.Grid)

local Roads = {}

Roads.X0, Roads.X1, Roads.Z0, Roads.Z1 = -4, 11, -12, 7
Roads.V1_Z0 = -8 -- the first row of the "1:" frame (rows below it live in bits 256..319)
Roads.PORCH_Z = 7 -- the porch-side row of every land level (Tuning.LAND: z1 = 7)
-- the porch strip spans the START columns only (Grid.START_BOUNDS x 0..7): a porch-row road opens toward the porch
-- there and nowhere else (M14: land at x -1 / 8 and wider ends at the wall's return, not at the porch)
Roads.PORCH_X0, Roads.PORCH_X1 = Grid.START_BOUNDS.x0, Grid.START_BOUNDS.x1
Roads.SIDES = { { 1, 0 }, { 0, 1 }, { -1, 0 }, { 0, -1 } } -- +x, +z, -x, -z
local W = Roads.X1 - Roads.X0 + 1 -- 16
local V1_BITS = (Roads.Z1 - Roads.V1_Z0 + 1) * W -- 256
local BITS = (Roads.Z1 - Roads.Z0 + 1) * W -- 320
local FORMATS = { ["1:"] = V1_BITS // 4, ["2:"] = BITS // 4 } -- prefix -> hex digits (64, 80)
Roads.BITS = BITS

-- every Tuning.LAND level must lie inside the save frame (a cell outside it could never be saved)
do
	local ok, Land = pcall(require, (script.Parent :: any).Land)
	if ok and type(Land) == "table" and type(Land.maxBounds) == "function" then
		local b = Land.maxBounds()
		assert(b.x0 >= Roads.X0 and b.x1 <= Roads.X1 and b.z0 >= Roads.Z0 and b.z1 <= Roads.Z1,
			`Roads: Land.maxBounds {b.x0},{b.x1},{b.z0},{b.z1} is outside the roads frame`)
	end
end

local CANON: { [string]: { boolean } } = {
	single = { false, false, false, false },
	["end"] = { true, false, false, false },
	straight = { true, false, true, false },
	corner = { true, true, false, false },
	tee = { true, true, true, false },
	cross = { true, true, true, true },
}
Roads.CANON = CANON
local BY_COUNT = { [0] = "single", [1] = "end", [3] = "tee", [4] = "cross" }

local function isInt(v: any): boolean
	return type(v) == "number" and v == v and v == math.floor(v)
end

-- bit index of a frame cell, nil outside the frame or for a non-integer
function Roads.index(x: any, z: any): number?
	if not (isInt(x) and isInt(z)) or x < Roads.X0 or x > Roads.X1 or z < Roads.Z0 or z > Roads.Z1 then
		return nil
	end
	if z >= Roads.V1_Z0 then
		return (z - Roads.V1_Z0) * W + (x - Roads.X0)
	end
	return V1_BITS + (z - Roads.Z0) * W + (x - Roads.X0)
end

-- the cell of a bit index (inverse of Roads.index); nil outside 0..BITS-1
function Roads.cell(i: any): (number?, number?)
	if not isInt(i) or i < 0 or i >= BITS then
		return nil, nil
	end
	if i < V1_BITS then
		return i % W + Roads.X0, i // W + Roads.V1_Z0
	end
	local j = i - V1_BITS
	return j % W + Roads.X0, j // W + Roads.Z0
end

-- true for nil (no roads) and for a string decode understands ("1:" + 64 hex or "2:" + 80 hex)
function Roads.valid(s: any): boolean
	if s == nil then
		return true
	end
	if type(s) ~= "string" then
		return false
	end
	local n = FORMATS[string.sub(s, 1, 2)]
	return n ~= nil and #s == 2 + n and not string.find(string.sub(s, 3), "[^0-9a-fA-F]")
end

function Roads.decode(s: any): { [number]: boolean }
	local set = {}
	if s == nil or not Roads.valid(s) then
		return set
	end
	local hex = string.sub(s, 3)
	for k = 1, #hex do
		local v = tonumber(string.sub(hex, k, k), 16) :: number
		for b = 0, 3 do
			if bit32.btest(v, 2 ^ b) then
				set[(k - 1) * 4 + b] = true
			end
		end
	end
	return set
end

-- nil for an empty set (a profile without roads keeps no field); only frame indices count. "1:" while every set bit
-- is below 256 (byte-identical to the M13 encoding), else "2:".
function Roads.encode(set: any): string?
	if type(set) ~= "table" then
		return nil
	end
	local digits, any, wide = table.create(BITS // 4, 0), false, false
	for i, on in set do
		if on == true and isInt(i) and i >= 0 and i < BITS then
			local k = i // 4 + 1
			digits[k] = bit32.bor(digits[k], 2 ^ (i % 4))
			any = true
			wide = wide or i >= V1_BITS
		end
	end
	if not any then
		return nil
	end
	local n = if wide then BITS // 4 else V1_BITS // 4
	local out = table.create(n)
	for k = 1, n do
		out[k] = string.format("%x", digits[k])
	end
	return (if wide then "2:" else "1:") .. table.concat(out)
end

function Roads.has(set: any, x: any, z: any): boolean
	local i = Roads.index(x, z)
	return i ~= nil and type(set) == "table" and set[i] == true
end

function Roads.count(set: any): number
	local n = 0
	if type(set) == "table" then
		for i, on in set do
			if on == true and isInt(i) and i >= 0 and i < BITS then
				n += 1
			end
		end
	end
	return n
end

-- a road cell, or the porch strip just past the porch row (z = 8, x 0..7): what a side or a corner square joins
local function joins(set: any, x: number, z: number): boolean
	return Roads.has(set, x, z) or (z == Roads.PORCH_Z + 1 and x >= Roads.PORCH_X0 and x <= Roads.PORCH_X1)
end

-- the cell's piece and turn; ("single", 0) also for a cell that is not a road
-- M14 R1 (lead's ruling, contract M14_PART2 4.3): a side at the land edge is CLOSED (kerb / cap); only the porch side
-- of a porch-row cell (z = 7, x 0..7) opens without a road neighbour. Piece and turn come from the four side
-- neighbours only and do not depend on `bounds` (kept in the signature for callers).
function Roads.shapeAt(set: any, x: number, z: number, bounds: any): (string, number)
	local piece, turn = Roads.shapeFill(set, x, z, bounds)
	return piece, turn
end

-- M14 R2 (lead's ruling after Q3, finding 4): (piece, turn, fill). `fill` = 4 bits in the CANONICAL piece's frame:
-- bit c-1 set = the corner square between canonical sides c and c % 4 + 1 is asphalt. A corner square exists only
-- between two open sides and is filled only when the diagonal cell in that corner joins too (a road, or the porch
-- strip: two porch-row roads both open toward the porch read as one surface along the porch edge; the square toward
-- a porch-row road at x -1 / 8 stays kerb). Otherwise it stays kerb, so the inner kerb of a turn / tee / cross is
-- continuous and a wide road is still one slab. With the diagonals one changed cell reshapes at most 9 cells.
function Roads.shapeFill(set: any, x: number, z: number, _bounds: any): (string, number, number)
	local open = table.create(4, false)
	local n = 0
	for s, d in Roads.SIDES do
		if joins(set, x + d[1], z + d[2]) then
			open[s] = true
			n += 1
		end
	end
	local piece = BY_COUNT[n]
	if n == 2 then
		piece = if open[1] == open[3] then "straight" else "corner"
	end
	local canon = CANON[piece :: string]
	local turn = 0 -- every mask is a turn of its canonical piece
	for t = 0, 3 do
		local same = true
		for s = 1, 4 do
			if canon[s] ~= open[((s - 1 + t) % 4) + 1] then
				same = false
				break
			end
		end
		if same then
			turn = t
			break
		end
	end
	local fill = 0
	for c = 1, 4 do
		local s1 = ((c - 1 + turn) % 4) + 1 -- the world side of canonical side c
		local s2 = (s1 % 4) + 1
		if open[s1] and open[s2] then
			local d1, d2 = Roads.SIDES[s1], Roads.SIDES[s2]
			if joins(set, x + d1[1] + d2[1], z + d1[2] + d2[2]) then
				fill += 2 ^ (c - 1)
			end
		end
	end
	return piece :: string, turn, fill
end

-- the open sides (1..4 as above) of a piece at a turn
function Roads.openSides(piece: string, turn: number): { boolean }
	local canon = CANON[piece] or CANON.single
	local open = table.create(4, false)
	for s = 1, 4 do
		open[((s - 1 + turn) % 4) + 1] = canon[s]
	end
	return open
end

return Roads
