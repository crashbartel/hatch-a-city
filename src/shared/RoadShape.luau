--!strict
-- M14 R1 (contract M14_PART2 4.3): the look of one player-road cell, as pure geometry. No Instances, no services:
-- the server draw (server/RoadView.luau) and the client's drag preview (client/RoadPaint.luau) build their Parts from
-- the same list, so the preview is exactly the road that will be drawn.
--
-- RoadShape.parts(piece, turn, fill) -> { { name, kind = "box" | "disc", cx, cz, sx, sz, y0, y1, color, material,
--   tx?, tz?, slope? } } (tx / tz / slope: a tilted disc, M15 PB FK3; RoadShape.placement applies it)
--   fill = Roads.shapeFill's canonical corner bits (M14 R2; nil = 0, no corner square filled).
--   cx, cz = centre offset from the cell centre (plot-local studs, +x / +z as Grid); sx, sz = footprint (a disc: sx = sz
--   = its diameter); y0 .. y1 = heights over the floor top; color = a key of RoadShape.COLORS; material = Enum.Material.
--   piece / turn as Roads.shapeAt (sides 1 = +x, 2 = +z, 3 = -x, 4 = -z; turn t moves canonical side s to side
--   ((s - 1 + t) % 4) + 1). An unknown piece draws as "single".
--
-- The look (lead's default, M14_PART2 4.3): the whole 8-stud cell; a light kerb base (0 .. 0.15) under a darker
-- asphalt top (0.15 .. 0.27, about 6.4 wide), so 0.8 of kerb shows on each closed side. M14 R2: the corner square
-- between two open sides is asphalt only when the diagonal cell is a road too (the fill bits), so the inner kerb of a
-- turn / tee / cross is continuous and a two-cell-wide road or a block is still one surface (no kerb islands). A dead
-- end ("end") and a "single" end round (flat cylinders). A centre dash on straights. At most 4 parts per cell.
-- No two visible faces are coplanar and overlapping: asphalt sits ON the kerb (faces at the same plane only touch, at
-- different heights), a dead end's round caps lean (FK3, see `tilt`) so they cross the arm boxes' tops along their
-- diameter instead of leaving a 0.01 step, the dash stands 0.02 over the asphalt.
local Grid = require(script.Parent.Grid)

local RoadShape = {}

local CELL = Grid.CELL_STUDS
local H = CELL / 2 -- 4: cell centre to edge
local A = CELL * 0.8 / 2 -- 3.2: half the asphalt width (6.4 at 8 studs)
RoadShape.CELL = CELL
RoadShape.ASPHALT_W = 2 * A
RoadShape.KERB_TOP = 0.15
RoadShape.ROAD_TOP = 0.27
RoadShape.LINE_TOP = 0.29
RoadShape.MAX_PARTS = 7

RoadShape.COLORS = {
	road = Color3.fromHex("#4B5162"), -- BuildStreet PALETTE asphalt (the shared street's)
	kerb = Color3.fromHex("#ECE8DE"), -- light stone: reads against the dark asphalt and the green ground at night
	line = Color3.fromHex("#F4F1E6"),
}

local K0, K1, R1, L1 = 0, RoadShape.KERB_TOP, RoadShape.ROAD_TOP, RoadShape.LINE_TOP
local ASPHALT, KERB, LINE = Enum.Material.Asphalt, Enum.Material.SmoothPlastic, Enum.Material.SmoothPlastic

local function box(name: string, cx: number, cz: number, sx: number, sz: number, y0: number, y1: number, color: string, material: Enum.Material): any
	return { name = name, kind = "box", cx = cx, cz = cz, sx = sx, sz = sz, y0 = y0, y1 = y1, color = color, material = material }
end
local function disc(name: string, cx: number, cz: number, d: number, y0: number, y1: number, color: string, material: Enum.Material): any
	return { name = name, kind = "disc", cx = cx, cz = cz, sx = d, sz = d, y0 = y0, y1 = y1, color = color, material = material }
end

-- M15 PB FK3 (the dead end's dashed line, BI2 case 4): the round caps of an "end" used to sit 0.01 under the arm boxes,
-- so the arm box's end face stood 0.01 proud across the road (and the kerb) at the cap's diameter: a sub-pixel dark
-- sliver that the rasterizer draws as crawling dashes (PLAY, docs/m15/FK3_road_seam.md). A cap level with the arm z-fights
-- (two asphalt textures in one plane, PLAY). So an end's caps TILT: the top crosses the arm's top plane along the cap's
-- diameter (CAP_RISE over it, so the arm's end face is buried), rises toward the round tip and dips under the arm on the
-- open side, so no visible face is vertical-and-thin and no two tops share a plane. A tilted disc carries tx, tz (unit
-- vector toward the open side, turned with the piece) and slope (rise per stud toward -t); y1 is the top over its centre.
RoadShape.CAP_SLOPE = 0.005 -- 1.6 % of a stud over the asphalt cap's radius: the tip of the round end is 0.016 higher
RoadShape.CAP_RISE = 0.002
local function tilt(p: any, tx: number, tz: number): any
	p.tx, p.tz, p.slope = tx, tz, RoadShape.CAP_SLOPE
	return p
end

-- canonical (turn 0) pieces: end {+x}, straight {+x, -x}, corner {+x, +z}, tee {+x, +z, -x}, cross all (Roads.CANON)
-- single / end / straight have no corner square (no two neighbouring open sides): fixed lists
local CANON: { [string]: { any } } = {
	single = {
		disc("KerbCap", 0, 0, CELL, K0, K1 - 0.01, "kerb", KERB),
		disc("AsphaltCap", 0, 0, 2 * A, K1 - 0.01, R1 - 0.01, "road", ASPHALT),
	},
	["end"] = {
		box("Kerb", H / 2, 0, H, CELL, K0, K1, "kerb", KERB),
		tilt(disc("KerbCap", 0, 0, CELL, K0, K1 + RoadShape.CAP_RISE, "kerb", KERB), 1, 0),
		box("Asphalt", H / 2, 0, H, 2 * A, K1, R1, "road", ASPHALT),
		tilt(disc("AsphaltCap", 0, 0, 2 * A, K1 - 0.01, R1 + RoadShape.CAP_RISE, "road", ASPHALT), 1, 0),
	},
	straight = {
		box("Kerb", 0, 0, CELL, CELL, K0, K1, "kerb", KERB),
		box("Asphalt", 0, 0, CELL, 2 * A, K1, R1, "road", ASPHALT),
		box("Dash", 0, 0, CELL * 0.3, 0.25, R1, L1, "line", LINE),
	},
}
local OPEN = { -- canonical open sides +x, +z, -x, -z (Roads.CANON)
	corner = { true, true, false, false },
	tee = { true, true, true, false },
	cross = { true, true, true, true },
}

-- M14 R2 (lead's ruling after Q3, finding 4): corner / tee / cross from the canonical fill bits (Roads.shapeFill: bit
-- c-1 = the corner square between canonical sides c and c % 4 + 1 is asphalt; an unfilled square shows kerb).
-- A kerb base under one asphalt bar along x (the centre plus the open x arms) and a stub box on each open z side; a
-- stub reaches over a filled corner square, and a stub as long as the bar merges into it. At most 4 parts; the asphalt
-- boxes only touch. A cross with every square filled shows no kerb: one asphalt box from the floor, as before.
local function junction(piece: string, fill: number): { any }
	local open = OPEN[piece]
	local function f(c: number): boolean
		local s2 = (c % 4) + 1
		return open[c] and open[s2] and bit32.btest(fill, 2 ^ (c - 1))
	end
	local x0, x1 = if open[3] then -H else -A, if open[1] then H else A
	local z0, z1 = -A, A
	local stubs = {}
	for _, side in { { 2, A, H, 2, 1 }, { 4, -H, -A, 3, 4 } } do -- side, z range, its -x corner, its +x corner
		if open[side[1]] then
			local s0, s1 = if f(side[4]) then -H else -A, if f(side[5]) then H else A
			if s0 == x0 and s1 == x1 then
				z0, z1 = math.min(z0, side[2]), math.max(z1, side[3])
			else
				table.insert(stubs, box("AsphaltArm", (s0 + s1) / 2, (side[2] + side[3]) / 2, s1 - s0, side[3] - side[2], K1, R1, "road", ASPHALT))
			end
		end
	end
	if x0 == -H and x1 == H and z0 == -H and z1 == H then
		return { box("Asphalt", 0, 0, CELL, CELL, K0, R1, "road", ASPHALT) }
	end
	local out = {
		box("Kerb", 0, 0, CELL, CELL, K0, K1, "kerb", KERB),
		box("Asphalt", (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0, K1, R1, "road", ASPHALT),
	}
	for _, s in stubs do
		table.insert(out, s)
	end
	return out
end

-- the cell's parts at a turn with the canonical fill bits (nil = 0) (a fresh list; callers may keep it)
function RoadShape.parts(piece: string, turn: number, fill: number?): { any }
	local list = CANON[piece]
	if not list then
		list = if OPEN[piece] then junction(piece, if type(fill) == "number" then math.floor(fill) % 16 else 0) else CANON.single
	end
	local t = (if type(turn) == "number" then math.floor(turn) else 0) % 4
	local out = table.create(#list)
	for _, p in list do
		local cx, cz, sx, sz, tx, tz = p.cx, p.cz, p.sx, p.sz, p.tx, p.tz
		for _ = 1, t do
			cx, cz = -cz, cx -- +x -> +z -> -x -> -z (the turn order of Roads.SIDES)
			sx, sz = sz, sx
			if tx then
				tx, tz = -tz, tx
			end
		end
		table.insert(out, { name = p.name, kind = p.kind, cx = cx, cz = cz, sx = sx, sz = sz, y0 = p.y0, y1 = p.y1, color = p.color, material = p.material,
			tx = tx, tz = tz, slope = p.slope })
	end
	return out
end

-- the CFrame (relative to the cell centre on the floor top) and Size of one part of RoadShape.parts
function RoadShape.placement(p: any): (CFrame, Vector3)
	local mid = (p.y0 + p.y1) / 2
	if p.kind == "disc" then
		-- a Cylinder's axis is its X: turned upright, Size = (height, diameter, diameter)
		local upright = CFrame.Angles(0, 0, math.pi / 2)
		if p.slope and p.tx then
			-- FK3: lean the top's normal toward (tx, tz), so the top falls toward the open side and rises toward the tip
			upright = CFrame.fromAxisAngle(Vector3.new(p.tz, 0, -p.tx), math.atan(p.slope)) * upright
		end
		return CFrame.new(p.cx, mid, p.cz) * upright, Vector3.new(p.y1 - p.y0, p.sx, p.sx)
	end
	return CFrame.new(p.cx, mid, p.cz), Vector3.new(p.sx, p.y1 - p.y0, p.sz)
end

RoadShape.PIECES = { "single", "end", "straight", "corner", "tee", "cross" }

return RoadShape
