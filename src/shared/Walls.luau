--!strict
-- M13P3 B60: city wall layout (contract M13_PART3 A2-A4, section 3). Pure: no Instances, no services.
-- Walls.layout(bounds) -> { Piece } for the BOUGHT land `bounds` (Tuning.LAND style or named, as Grid.unpackBounds) plus
-- the porch strip in front of it. Plot-local studs: origin = the Floor's top centre, +Z = the street (the entrance).
--
-- A piece = { kind, cframe, order, t, group, side, size }:
--   kind   section 3 names: bay_low, bay_high, post_low, post_high, gate_post, arch
--   cframe plot-local; origin = the bottom centre of the piece's INNER face line; ZVector = outward (thickness goes
--          +Z only), XVector = along the run, YVector = up. A model of nominal `size` (X run, Y up, Z thick) sits on
--          cframe * (0, size.Y / 2, size.Z / 2). Art swaps (walls_v1) pivot their model at this origin: no layout change.
--   order  1 gate_posts, 2 front, 3 sides, 4 back, 5 arch (Walls.GROUPS); t = start time (s) in the build sequence
--   side   "L" (-X), "R" (+X) or "C" (on the centre line: gate, arch, back middle)
--
-- Geometry (contract A3; measured in the m13_wall lane, docs/m13/B60_wall_prototype.md section 2):
--   * the enclosed shape = bought land + the porch strip (x -HALF..HALF, z HALF..HALF + PORCH_DEPTH). Inner faces lie on
--     its outline, thickness outward. The front run crosses the porch's street edge, so the five nests are inside.
--   * the front run stays porch-wide at every land level; where the land is wider (levels 4-5) each side steps out
--     along the land's front edge (z = HALF) to the land's side edge (the "return").
--   * the gate is centred on the front path (x 0), clear width GATE_W, gate posts either side; the arch spans the gate
--     posts, top ARCH_TOP, clear walking height ARCH_CLEAR under it.
--   * bays one cell long (Grid.CELL_STUDS); posts at every corner, at the porch / land joint and every second bay joint
--     of the sides and back ("pilasters": centred on the joint, outward of the line); the front's odd remainder (2
--     studs in grid mode A) is one in-line post_low.
-- Order and timing (contract A4, the owner's video): gate posts rise, the front pops from the gate outward, both
-- sides race to the back together, the back closes from both corners to the middle, the arch drops last, one ground
-- ring. Walls.TIMING; Walls.total() = the ring's end.

local Grid = require(script.Parent.Grid)

local Walls = {}

export type Piece = {
	kind: string,
	cframe: CFrame,
	order: number,
	t: number,
	group: string,
	side: string,
	size: Vector3,
}

local CELL = Grid.CELL_STUDS
local HALF = Grid.HALF
local FRONT_Z = HALF + Grid.PORCH_DEPTH -- the porch's street edge: the front run's inner face

Walls.SIZES = {
	bay_low = Vector3.new(CELL, 3, 1),
	bay_high = Vector3.new(CELL, 5, 1),
	post_low = Vector3.new(2, 3.6, 2),
	post_high = Vector3.new(2, 5.6, 2),
	gate_post = Vector3.new(2, 6.5, 2),
}
-- M13P3 B70: wall tier N (plot attribute WallTier = min(rebirths, 3)) draws ReplicatedStorage.HAC.Assets.Walls.<set>
-- (art sets walls_v1, walls_v2, walls_v3); the layout below never changes with the art.
Walls.TIERS = {
	{ name = "Cottage Stone", set = "cottage_stone" },
	{ name = "Town Brick", set = "town_brick" },
	{ name = "Royal Marble", set = "royal_marble" },
}
Walls.GATE_W = 8 -- clear width between the gate posts (the front path is 4 wide)
Walls.ARCH_TOP = 9.5
Walls.ARCH_CLEAR = 7.5 -- the arch's underside over the opening (its ends rest on the gate posts at 6.5)
Walls.SIZES.arch = Vector3.new(Walls.GATE_W + 4, Walls.ARCH_TOP - Walls.SIZES.gate_post.Y, 2)
Walls.FRONT_Z = FRONT_Z
Walls.POP = 0.22 -- one piece's pop (rise with a small overshoot)
Walls.ARCH_DROP = 0.3
Walls.GROUPS = { "gate_posts", "front", "sides", "back", "arch" }
-- group -> { start, duration } (s); ring = the one ground ring after the arch
Walls.TIMING = {
	gate_posts = { 0, 0.25 },
	front = { 0.25, 0.4 },
	sides = { 0.65, 1.1 },
	back = { 1.75, 0.9 },
	arch = { 2.65, 0.3 },
	ring = { 2.95, 0.5 },
}
local ORDER = {}
for i, g in Walls.GROUPS do
	ORDER[g] = i
end

local UP = Vector3.yAxis

local function frame(pos: Vector3, outward: Vector3): CFrame
	return CFrame.fromMatrix(pos, UP:Cross(outward), UP, outward)
end

-- the stud rectangle of the bought land (x0, x1, z0, z1)
function Walls.landRect(bounds: any): (number, number, number, number)
	return Grid.studRect(bounds)
end

-- every piece of the wall around `bounds` (see the header). Deterministic; sorted by t, then side, then position.
function Walls.layout(bounds: any): { Piece }
	local lx0, lx1, lz0, lz1 = Grid.studRect(bounds)
	assert(math.abs(lz1 - HALF) < 1e-6, "Walls: every land level must end at the porch (z1 = HALF)")
	assert(math.abs(lx0 + lx1) < 1e-6, "Walls: land must be symmetric about x 0")
	local pieces: { Piece } = {}
	local function add(kind: string, pos: Vector3, outward: Vector3, group: string, frac: number, side: string)
		local tm = Walls.TIMING[group]
		table.insert(pieces, {
			kind = kind,
			cframe = frame(pos, outward),
			order = ORDER[group],
			t = tm[1] + tm[2] * math.clamp(frac, 0, 1),
			group = group,
			side = side,
			size = Walls.SIZES[kind],
		})
	end
	local gw = Walls.GATE_W / 2
	local post = Walls.SIZES.gate_post.X
	local zOut = Vector3.zAxis
	-- 1. gate posts
	for _, s in { -1, 1 } do
		add("gate_post", Vector3.new(s * (gw + post / 2), 0, FRONT_Z), zOut, "gate_posts", 0, if s < 0 then "L" else "R")
	end
	-- 2. front run: from the gate post outward to the porch corner, then the corner post
	local run = HALF - gw - post
	local nBays = math.floor(run / CELL + 1e-6)
	local rest = run - nBays * CELL
	assert(rest < 1e-6 or math.abs(rest - Walls.SIZES.post_low.X) < 1e-6, "Walls: front run does not fit whole bays")
	local front = {} -- { kind, from (distance from the gate post's outer edge), len }
	local at = 0
	for i = 1, nBays do
		table.insert(front, { "bay_low", at, CELL })
		at += CELL
		if i == 1 and rest > 1e-6 then
			table.insert(front, { "post_low", at, rest })
			at += rest
		end
	end
	local steps = #front + 1 -- + the corner post
	for _, s in { -1, 1 } do
		local side = if s < 0 then "L" else "R"
		for i, f in front do
			local c = gw + post + f[2] + f[3] / 2
			add(f[1], Vector3.new(s * c, 0, FRONT_Z), zOut, "front", (i - 1) / steps, side)
		end
		-- front corner post: outward of both runs (x HALF..HALF + 2, z FRONT_Z..FRONT_Z + 2), on the side's line
		add("post_high", Vector3.new(s * HALF, 0, FRONT_Z + post / 2), Vector3.new(s, 0, 0), "front", (steps - 1) / steps, side)
	end
	-- 3. sides: a path from the front corner to the back corner; frac = distance along it / its length
	local stepOut = lx1 - HALF -- 0 at levels 1-3, one cell at 4-5
	local total = (FRONT_Z - HALF) + stepOut + (HALF - lz0)
	for _, s in { -1, 1 } do
		local side = if s < 0 then "L" else "R"
		local xOut = Vector3.new(s, 0, 0)
		local d = 0
		local function piece(kind: string, pos: Vector3, outward: Vector3, dist: number)
			add(kind, pos, outward, "sides", dist / (total + CELL), side) -- the back corner post ends just before the back
		end
		-- porch side: one bay from the front, then a post over the porch / land joint (z HALF - 2 .. HALF in grid A: the
		-- porch is PORCH_DEPTH = 10 deep = one bay + one post)
		local porchBays = math.floor((FRONT_Z - HALF) / CELL + 1e-6)
		local porchRest = (FRONT_Z - HALF) - porchBays * CELL
		for b = 1, porchBays do
			piece("bay_high", Vector3.new(s * HALF, 0, FRONT_Z - (b - 0.5) * CELL), xOut, d)
			d += CELL
		end
		assert(porchRest < 1e-6 or math.abs(porchRest - post) < 1e-6, "Walls: porch side does not fit")
		-- the joint post: covers the rest (if any) and the porch / land corner
		piece("post_high", Vector3.new(s * HALF, 0, HALF + post / 2), xOut, d)
		d += porchRest
		if stepOut > 1e-6 then
			-- the return along the land's front edge (outward +Z), then the convex corner post
			local nRet = math.floor(stepOut / CELL + 1e-6)
			for b = 1, nRet do
				piece("bay_high", Vector3.new(s * (HALF + (b - 0.5) * CELL), 0, HALF), zOut, d)
				d += CELL
			end
			-- faces the street (the return's outward): its lantern points +Z, away from Santa's corner / the Garden Stall
			piece("post_high", Vector3.new(s * (lx1 + post / 2), 0, HALF), zOut, d)
		end
		-- the land's side edge, from z HALF back to lz0, pilasters every second bay joint, then the back corner post
		local len = HALF - lz0
		local n = math.floor(len / CELL + 1e-6)
		for b = 1, n do
			piece("bay_high", Vector3.new(s * lx1, 0, HALF - (b - 0.5) * CELL), xOut, d)
			if b % 2 == 0 and b < n then
				piece("post_high", Vector3.new(s * lx1, 0, HALF - b * CELL), xOut, d + CELL)
			end
			d += CELL
		end
		piece("post_high", Vector3.new(s * lx1, 0, lz0 - post / 2), xOut, d)
	end
	-- 4. back: from both corners to the middle (outward -Z); pilasters every second joint counted from the corner
	local zBack = Vector3.new(0, 0, -1)
	local width = lx1 - lx0
	local nb = math.floor(width / CELL + 1e-6)
	local halfW = width / 2 + CELL -- the middle piece starts just before the arch
	for b = 1, nb do
		local cx = lx0 + (b - 0.5) * CELL
		local near = math.min(cx - CELL / 2 - lx0, lx1 - (cx + CELL / 2)) -- distance of the bay's corner-side end
		local side = if math.abs(cx) < 1e-6 then "C" elseif cx < 0 then "L" else "R"
		add("bay_high", Vector3.new(cx, 0, lz0), zBack, "back", near / halfW, side)
		local jx = lx0 + b * CELL
		if b < nb then
			local fromCorner = math.min(jx - lx0, lx1 - jx)
			if math.abs(fromCorner % (2 * CELL)) < 1e-6 then
				add("post_high", Vector3.new(jx, 0, lz0), zBack, "back", fromCorner / halfW,
					if math.abs(jx) < 1e-6 then "C" elseif jx < 0 then "L" else "R")
			end
		end
	end
	-- 5. arch: spans the gate posts, resting on their tops
	add("arch", Vector3.new(0, Walls.SIZES.gate_post.Y, FRONT_Z), zOut, "arch", 0, "C")
	table.sort(pieces, function(a, b)
		if a.t ~= b.t then
			return a.t < b.t
		end
		if a.side ~= b.side then
			return a.side < b.side
		end
		local pa, pb = a.cframe.Position, b.cframe.Position
		if pa.X ~= pb.X then
			return pa.X < pb.X
		end
		return pa.Z < pb.Z
	end)
	return pieces
end

-- plot-local ground footprint (x0, x1, z0, z1) of a piece at its nominal size
function Walls.footprint(p: Piece): (number, number, number, number)
	local cf = p.cframe * CFrame.new(0, 0, p.size.Z / 2)
	local hx, hz = p.size.X / 2, p.size.Z / 2
	local a = cf:PointToWorldSpace(Vector3.new(-hx, 0, -hz))
	local b = cf:PointToWorldSpace(Vector3.new(hx, 0, hz))
	return math.min(a.X, b.X), math.max(a.X, b.X), math.min(a.Z, b.Z), math.max(a.Z, b.Z)
end

-- the enclosed outline (bought land + porch) as a closed list of corner points (plot-local x, z), counter-clockwise
-- seen from above starting at the gate's left post; the gate opening is the segment x -GATE_W / 2 .. GATE_W / 2
function Walls.outline(bounds: any): { Vector2 }
	local lx0, lx1, lz0 = Grid.studRect(bounds)
	local pts = { Vector2.new(-HALF, FRONT_Z), Vector2.new(-HALF, HALF) }
	if lx0 < -HALF - 1e-6 then
		table.insert(pts, Vector2.new(lx0, HALF))
	end
	table.insert(pts, Vector2.new(lx0, lz0))
	table.insert(pts, Vector2.new(lx1, lz0))
	if lx1 > HALF + 1e-6 then
		table.insert(pts, Vector2.new(lx1, HALF))
	end
	table.insert(pts, Vector2.new(HALF, HALF))
	table.insert(pts, Vector2.new(HALF, FRONT_Z))
	return pts
end

-- the end of the sequence (the ring's end)
function Walls.total(): number
	local r = Walls.TIMING.ring
	return r[1] + r[2]
end

return Walls
