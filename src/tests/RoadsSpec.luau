--!nonstrict
-- M13P2 B53: player roads (src/shared/Roads.luau, contract M13_PART2 P7). Usage: require(RoadsSpec)(Shared)
-- -> { passed, failed, lines }; HAC_RunSpec({ "RoadsSpec" }) or studio/RunTests.luau (any *Spec in HAC_Tests).
--   1. frame index corners; encode / decode round trip on seeded random sets; empty = nil.
--   2. all 16 neighbour masks give the expected piece and turn (table written by hand, not computed by Roads).
--   3. land-edge rule (M14 R1: the edge is CLOSED, the porch row opens to the porch): lone cells on the edges of levels
--      1 and 5; 3b every edge cell of every level; 3c RoadShape budgets and faces; 3d fixed "1:" / "2:" strings.
--   6k2. M14 R1: RoadView diff redraw == a from-scratch draw; one cell rebuilds <= 9 cells (M14 R2: diagonals).
--   3e. M14 R2: corner squares (continuous inner kerb, one surface inside blocks, porch row).
--   4. malformed input decodes to no roads and never errors.
--   5. Rules: a profile without the field has no roads in publicState, and migrate adds no field.
--   6. M13P2 B54 (contract P8): Footprint road rule (cellBlocked / roadCheck / check "road"), Place / Move onto a road,
--      LayRoad / EraseRoad (every code, all or nothing, 64 / 65, land edges, 200 random strokes, nonce replay / lost reply
--      / stale), BuyLand with roads, migrate (item wins, idempotent, malformed), the roads fixtures (+ JSON round trip).

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Roads, Land, Tuning = Shared.Roads, Shared.Land, Shared.Tuning
	local lines: { string } = {}
	local passed, failed = 0, 0
	local function check(name: string, ok: any, detail: any?)
		if ok then
			passed += 1
			table.insert(lines, "PASS " .. name)
		else
			failed += 1
			table.insert(lines, "FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		end
	end
	if type(Roads) ~= "table" then
		check("Shared.Roads is loaded", false)
		return { passed = passed, failed = failed, lines = lines }
	end
	local function setOf(cells: { { number } }): { [number]: boolean }
		local s = {}
		for _, c in cells do
			s[Roads.index(c[1], c[2])] = true
		end
		return s
	end

	-- 1. frame and round trip
	check("index(-4, -8) = 0", Roads.index(-4, -8) == 0)
	check("index(11, 7) = 255", Roads.index(11, 7) == 255)
	check("index(0, 0) = 132", Roads.index(0, 0) == 132)
	check("outside the frame / non-integer -> nil", Roads.index(-5, 0) == nil and Roads.index(12, 0) == nil
		and Roads.index(0, -13) == nil and Roads.index(0, 8) == nil and Roads.index(0.5, 0) == nil and Roads.index("1", 0) == nil)
	-- M14 P1 (lead ruling on F1): rows -12..-9 take bits 256..319; every v1 cell keeps its v1 bit
	check("v2: index(-4, -12) = 256, index(11, -9) = 319, index(0, -8) = 4 (v1)", Roads.index(-4, -12) == 256 and Roads.index(11, -9) == 319 and Roads.index(0, -8) == 4)
	local inv, seenBits = 0, {}
	for z = Roads.Z0, Roads.Z1 do
		for x = Roads.X0, Roads.X1 do
			local i = Roads.index(x, z)
			local cx, cz = Roads.cell(i)
			if cx ~= x or cz ~= z or seenBits[i] or (z >= -8 and i ~= (z + 8) * 16 + (x + 4)) then
				inv += 1
			end
			seenBits[i] = true
		end
	end
	check("v2: Roads.cell inverts Roads.index on all 320 frame cells, v1 bits unchanged", inv == 0 and Roads.cell(320) == nil and Roads.cell(-1) == nil, inv)
	local wide = Roads.encode(setOf({ { 0, -12 } }))
	check("v2: a cell below z -8 encodes \"2:\" + 80 digits and decodes back", type(wide) == "string" and string.sub(wide, 1, 2) == "2:" and #wide == 82
		and Roads.has(Roads.decode(wide), 0, -12) and Roads.count(Roads.decode(wide)) == 1, wide)
	local narrow = Roads.encode(setOf({ { 0, -8 }, { 11, 7 } }))
	check("v2: no cell below z -8 -> still \"1:\" + 64 digits", type(narrow) == "string" and string.sub(narrow, 1, 2) == "1:" and #narrow == 66, narrow)
	check("v2: valid() accepts nil, 1: + 64 and 2: + 80 only", Roads.valid(nil) and Roads.valid("1:" .. string.rep("0", 64)) and Roads.valid("2:" .. string.rep("a", 80))
		and not Roads.valid("2:" .. string.rep("0", 64)) and not Roads.valid("3:" .. string.rep("0", 80)) and not Roads.valid(5) and not Roads.valid(""))
	local mb = Land.maxBounds(Tuning)
	check("v2: the roads frame holds Land.maxBounds", mb.x0 >= Roads.X0 and mb.x1 <= Roads.X1 and mb.z0 >= Roads.Z0 and mb.z1 <= Roads.Z1)
	check("encode of an empty set is nil", Roads.encode({}) == nil and Roads.encode(nil) == nil)
	local one = Roads.encode(setOf({ { -4, -8 } }))
	check("bit 0 is the low bit of the first digit", one == "1:1" .. string.rep("0", 63), one)
	local rng = Random.new(5301)
	local bad = 0
	for n = 1, 300 do
		local set, want = {}, 0
		local density = rng:NextNumber()
		for z = Roads.Z0, Roads.Z1 do
			for x = Roads.X0, Roads.X1 do
				if rng:NextNumber() < density then
					set[Roads.index(x, z)] = true
					want += 1
				end
			end
		end
		local s = Roads.encode(set)
		local back = Roads.decode(s)
		local same = Roads.count(back) == want and (want == 0) == (s == nil)
		for z = Roads.Z0, Roads.Z1 do
			for x = Roads.X0, Roads.X1 do
				if Roads.has(back, x, z) ~= (set[Roads.index(x, z)] == true) then
					same = false
				end
			end
		end
		local hasWide = false
		for i in set do
			hasWide = hasWide or i >= 256
		end
		local shapeOk = s == nil or (if hasWide then #s == 82 and string.sub(s, 1, 2) == "2:" else #s == 66 and string.sub(s, 1, 2) == "1:")
		if s and (not shapeOk or Roads.encode(back) ~= s) then
			same = false
		end
		if not same then
			bad += 1
		end
	end
	check("300 random sets round-trip (cells, count, canonical string)", bad == 0, bad)
	check("upper-case hex decodes the same", Roads.count(Roads.decode("1:" .. string.rep("F", 64))) == 256)

	-- 2. the 16 neighbour masks (sides: bit 1 = +x, 2 = +z, 4 = -x, 8 = -z), cell (2, 2) inside level-5 land
	local WANT = {
		[0] = { "single", 0 }, { "end", 0 }, { "end", 1 }, { "corner", 0 }, { "end", 2 }, { "straight", 0 },
		{ "corner", 1 }, { "tee", 0 }, { "end", 3 }, { "corner", 3 }, { "straight", 1 }, { "tee", 3 }, { "corner", 2 },
		{ "tee", 2 }, { "tee", 1 }, { "cross", 0 },
	}
	local b5 = Land.bounds(5, Tuning)
	for mask = 0, 15 do
		local cells = { { 2, 2 } }
		for s, d in Roads.SIDES do
			if bit32.btest(mask, 2 ^ (s - 1)) then
				table.insert(cells, { 2 + d[1], 2 + d[2] })
			end
		end
		local piece, turn = Roads.shapeAt(setOf(cells), 2, 2, b5)
		local open = Roads.openSides(piece, turn)
		local back = 0
		for s = 1, 4 do
			back += if open[s] then 2 ^ (s - 1) else 0
		end
		check(`mask {mask} -> {WANT[mask][1]} turn {WANT[mask][2]}`, piece == WANT[mask][1] and turn == WANT[mask][2]
			and back == mask, `{piece} {turn} open {back}`)
	end

	-- 3. land-edge rule on levels 1 and 5. M14 R1 (lead's ruling, M14_PART2 4.3): a side at the land edge is CLOSED now
	-- (these pins said "end" / "corner": the edge used to count as open, which drew arms into the edge). Only the porch
	-- side of a porch-row cell (z 7, x 0..7) stays open, so a lone cell there is still an end facing +z.
	for _, level in { 1, 5 } do
		local b = Land.bounds(level, Tuning)
		local x0, x1, z0, z1 = b.x0 or b[1], b.x1 or b[2], b.z0 or b[3], b.z1 or b[4]
		local mx, mz = 3, (z0 + z1) // 2
		for _, c in {
			{ x0, mz, "single", 0, "-x edge (closed)" }, { x1, mz, "single", 0, "+x edge (closed)" }, { mx, z0, "single", 0, "-z edge (back, closed)" },
			-- M14 P1 (lead ruling on F1): the porch row opens toward the porch only over x 0..7; the land's +x +z corner
			-- (x 8 / 11) ends at the wall's return
			{ mx, z1, "end", 1, "+z edge (porch row, open to the porch)" }, { x0, z0, "single", 0, "-x -z corner (closed)" }, { x1, z1, "single", 0, "+x +z corner (beside the porch, closed)" },
			{ mx, mz, "single", 0, "inside" },
		} do
			local piece, turn = Roads.shapeAt(setOf({ { c[1], c[2] } }), c[1], c[2], b)
			check(`level {level} {c[5]} ({c[1]}, {c[2]}) -> {c[3]} {c[4]}`, piece == c[3] and turn == c[4], `{piece} {turn}`)
		end
	end
	local p, t = Roads.shapeAt(setOf({ { 3, 7 } }), 3, 7, nil)
	check("porch row is open without bounds", p == "end" and t == 1, `{p} {t}`)
	p, t = Roads.shapeAt(setOf({ { 0, 3 } }), 0, 3, nil)
	check("no bounds: no land edge", p == "single" and t == 0, `{p} {t}`)
	local street = setOf({ { 0, 3 }, { 1, 3 }, { 2, 3 }, { 3, 3 }, { 4, 3 }, { 5, 3 }, { 6, 3 }, { 7, 3 }, { 3, 4 }, { 3, 5 }, { 3, 6 }, { 3, 7 } })
	local b1 = Land.bounds(1, Tuning)
	local function shape(x, z)
		local a, r = Roads.shapeAt(street, x, z, b1)
		return a .. r
	end
	-- M14 P1: level 1 is x -1..8 now, so the plan street (x 0..7) ends one cell short of each land edge: dead ends
	check("plan street, level 1: dead ends inside the land, T at (3, 3), lane straight to the porch", shape(0, 3) == "end0"
		and shape(7, 3) == "end2" and shape(3, 3) == "tee0" and shape(3, 5) == "straight1" and shape(3, 7) == "straight1",
		`{shape(0, 3)} {shape(7, 3)} {shape(3, 3)} {shape(3, 5)} {shape(3, 7)}`)

	-- 3b. M14 R1: edge closed / porch open on every edge cell of every land level, also for a run along the edge
	do
		local bad = {}
		for level = 1, #Tuning.LAND do
			local b = Land.bounds(level, Tuning)
			local x0, x1, z0, z1 = b.x0 or b[1], b.x1 or b[2], b.z0 or b[3], b.z1 or b[4]
			for z = z0, z1 do
				for x = x0, x1 do
					if x == x0 or x == x1 or z == z0 or z == z1 then
						local p, t = Roads.shapeAt(setOf({ { x, z } }), x, z, b)
						local porch = z == Roads.PORCH_Z and x >= Roads.PORCH_X0 and x <= Roads.PORCH_X1
						local want = if porch then "end1" else "single0"
						if p .. t ~= want then
							table.insert(bad, `L{level} ({x},{z}) {p}{t}`)
						end
					end
				end
			end
			-- a three-cell run along the -x edge and along the back edge: the middle cell is a straight, no arm outward
			local midZ = (z0 + z1) // 2
			local runX = setOf({ { x0, midZ - 1 }, { x0, midZ }, { x0, midZ + 1 } })
			local runZ = setOf({ { 2, z0 }, { 3, z0 }, { 4, z0 } })
			local a, ta = Roads.shapeAt(runX, x0, midZ, b)
			local c, tc = Roads.shapeAt(runZ, 3, z0, b)
			if a .. ta ~= "straight1" or c .. tc ~= "straight0" then
				table.insert(bad, `L{level} runs {a}{ta} {c}{tc}`)
			end
		end
		check("r1 every land-edge side is closed; only the porch row (x 0..7) opens to the porch", #bad == 0, table.concat(bad, " "))
		-- the porch row across level 1's width: closed ends at x -1 / 8, tees open to the porch at x 0..7
		local row = {}
		for x = -1, 8 do
			table.insert(row, { x, 7 })
		end
		local rs = setOf(row)
		local got = {}
		for _, x in { -1, 0, 3, 7, 8 } do
			local p, t = Roads.shapeAt(rs, x, 7, Land.bounds(1, Tuning))
			table.insert(got, p .. t)
		end
		check("r1 porch row on level 1: ends at x -1 / 8 (closed), tees open to the porch at x 0..7",
			table.concat(got, ",") == "end0,tee0,tee0,tee0,end2", table.concat(got, ","))
		local p1, t1 = Roads.shapeAt(setOf({ { -1, 3 } }), -1, 3, Land.bounds(5, Tuning))
		local p2, t2 = Roads.shapeAt(setOf({ { -1, 3 } }), -1, 3, Land.bounds(1, Tuning))
		check("r1 shape does not depend on the land level (x -1 is level 1's edge, inside level 5)", p1 == p2 and t1 == t2 and p1 == "single", `{p1}{t1} {p2}{t2}`)
	end

	-- 3c. M14 R1: RoadShape (the drawn look): parts per tile, names, inside the cell, no coplanar overlapping faces
	local RoadShape = Shared.RoadShape
	local GridS = Shared.Grid
	if type(RoadShape) ~= "table" or type(GridS) ~= "table" then
		check("r1 Shared.RoadShape is loaded", false)
	else
		local worst, badName, outside, fight = 0, {}, {}, {}
		local function overlap(a0: number, a1: number, b0: number, b1: number): boolean
			return math.min(a1, b1) - math.max(a0, b0) > 1e-6
		end
		local half = GridS.CELL_STUDS / 2
		local combos = 0
		for _, piece in RoadShape.PIECES do
			for turn = 0, 3 do
			for fill = 0, 15 do -- M14 R2: every corner-square fill (bits a piece cannot have are ignored)
				combos += 1
				local parts = RoadShape.parts(piece, turn, fill)
				worst = math.max(worst, #parts)
				for _, p in parts do
					if p.name == "Floor" or p.name == "Tile" or string.match(p.name, "^Strip%d") then
						table.insert(badName, p.name)
					end
					if math.abs(p.cx) + p.sx / 2 > half + 1e-6 or math.abs(p.cz) + p.sz / 2 > half + 1e-6 or p.y0 < -1e-6 then
						table.insert(outside, `{piece}{turn}f{fill} {p.name}`)
					end
				end
				for i = 1, #parts do
					for j = i + 1, #parts do
						local a, b = parts[i], parts[j]
						local ax0, ax1, az0, az1 = a.cx - a.sx / 2, a.cx + a.sx / 2, a.cz - a.sz / 2, a.cz + a.sz / 2
						local bx0, bx1, bz0, bz1 = b.cx - b.sx / 2, b.cx + b.sx / 2, b.cz - b.sz / 2, b.cz + b.sz / 2
						local foot = overlap(ax0, ax1, bx0, bx1) and overlap(az0, az1, bz0, bz1)
						-- tops at the same height over a shared footprint (a disc counted as its square: stricter)
						if foot and math.abs(a.y1 - b.y1) < 1e-6 then
							table.insert(fight, `{piece}{turn}f{fill} {a.name}/{b.name} top`)
						end
						-- box side faces in the same plane, facing the same way, overlapping in height and along the face
						if a.kind == "box" and b.kind == "box" and overlap(a.y0, a.y1, b.y0, b.y1) then
							for _, f in { { ax1, bx1, az0, az1, bz0, bz1 }, { ax0, bx0, az0, az1, bz0, bz1 }, { az1, bz1, ax0, ax1, bx0, bx1 }, { az0, bz0, ax0, ax1, bx0, bx1 } } do
								if math.abs(f[1] - f[2]) < 1e-6 and overlap(f[3], f[4], f[5], f[6]) then
									table.insert(fight, `{piece}{turn}f{fill} {a.name}/{b.name} side`)
								end
							end
						end
					end
				end
			end
			end
		end
		check(`r2 every piece x turn x fill ({combos}) has 7 parts or fewer (worst {worst})`, worst <= 7 and worst >= 1 and combos == 384, worst)
		check("r1 road part names are never Floor / Tile / Strip<n>", #badName == 0, table.concat(badName, " "))
		check("r1 every road part stays inside its 8-stud cell, on or over the floor", #outside == 0, table.concat(outside, " "))
		check("r1 no two parts of a tile have coplanar overlapping tops or same-facing side faces", #fight == 0, table.concat(fight, " "))
		check("r1 asphalt about 6.4 wide, its top 0.25..0.35 over the floor; the kerb lower", math.abs(RoadShape.ASPHALT_W - 6.4) < 1e-6
			and RoadShape.ROAD_TOP >= 0.25 and RoadShape.ROAD_TOP <= 0.35 and RoadShape.KERB_TOP < RoadShape.ROAD_TOP)
		local rounds = true
		for _, piece in { "single", "end" } do
			local hasDisc = false
			for _, p in RoadShape.parts(piece, 0) do
				hasDisc = hasDisc or p.kind == "disc"
			end
			rounds = rounds and hasDisc
		end
		check("r1 a dead end and a single tile end round (disc parts)", rounds)
		-- the turned piece is the canonical one turned: an end's asphalt arm points at its open side for every turn
		local armsOk = true
		for turn = 0, 3 do
			local open = Roads.openSides("end", turn)
			for _, p in RoadShape.parts("end", turn) do
				if p.name == "Asphalt" then
					local s = if p.cx > 0.5 then 1 elseif p.cz > 0.5 then 2 elseif p.cx < -0.5 then 3 else 4
					armsOk = armsOk and open[s] == true
				end
			end
		end
		check("r1 an end's asphalt arm points at its open side at every turn", armsOk)
		-- M15 PB FK3: a dead end's round caps lean so that no 0.01 step (the arm box's end face) stands across the road at
		-- the cap's diameter. From RoadShape.placement (what the server and the drag preview draw): at the cap's centre
		-- line its top is over the arm's top (the arm's end face is buried), it falls under the arm's top within half a
		-- stud toward the open side and stays under it over the arm, and the round tip rises at most 0.03.
		local capsOk, capsBad = true, {}
		for turn = 0, 3 do
			local open = Roads.openSides("end", turn)
			local parts = RoadShape.parts("end", turn)
			local arm: { [string]: any } = {}
			for _, p in parts do
				if p.kind == "box" then
					arm[p.color] = p
				end
			end
			for _, p in parts do
				if p.kind == "disc" then
					local a = arm[p.color]
					local cf, size = RoadShape.placement(p)
					local n = cf.RightVector -- a Cylinder's axis is its X: the top's normal
					local top = cf * Vector3.new(size.X / 2, 0, 0)
					local function heightAt(dx: number, dz: number): number
						return top.Y - (n.X * (p.cx + dx - top.X) + n.Z * (p.cz + dz - top.Z)) / n.Y
					end
					local tx, tz = p.tx or 0, p.tz or 0
					local s = if tx > 0.5 then 1 elseif tz > 0.5 then 2 elseif tx < -0.5 then 3 else 4
					local r = p.sx / 2
					local ok = a ~= nil and open[s] == true and (p.slope or 0) > 0
						and heightAt(0, 0) > a.y1 + 1e-4 -- the centre line: over the arm's top
						and heightAt(tx * 0.5, tz * 0.5) < a.y1 - 1e-4 -- half a stud toward the open side: under it
						and heightAt(tx * r, tz * r) < a.y1 - 1e-4 -- the cap's far edge, over the arm: under it
						and heightAt(-tx * r, -tz * r) - a.y1 < 0.03 -- the round tip: a hair higher only
					if not ok then
						capsOk = false
						table.insert(capsBad, `t{turn} {p.name}`)
					end
				end
			end
		end
		check("fk3 an end's round caps lean: over the arm at the diameter, under it toward the open side, tip under 0.03 higher",
			capsOk, table.concat(capsBad, " "))
	end

	-- 3d. M14 R1: the save format is unchanged: fixed "1:" / "2:" strings round-trip byte for byte
	do
		local FIX = {
			-- the R1 test town (42 cells, "1:") and R1's level-5 grid of 158 cells ("2:")
			{ "1:000000000000000000000000f300f300000008300808ff780908090848080e10", 42 },
			{ "2:49094909ffff4909490949094909ffff4909490949094909ffff4909ffff49094969ffff49494909", 158 },
			{ "1:1" .. string.rep("0", 63), 1 },
		}
		local okAll, detail = true, {}
		for _, f in FIX do
			local back = Roads.encode(Roads.decode(f[1]))
			local n = Roads.count(Roads.decode(f[1]))
			if back ~= f[1] or n ~= f[2] then
				okAll = false
				table.insert(detail, `{string.sub(f[1], 1, 8)} {n}`)
			end
		end
		check("r1 save format: fixed \"1:\" and \"2:\" strings decode to the same cells and re-encode byte-identical", okAll, table.concat(detail, " "))
	end

	-- 3e. M14 R2 (lead's ruling after Q3, finding 4): the corner squares. The surface at a point of a cell = the colour
	-- of the highest part over it (RoadShape.parts with Roads.shapeFill). Expected: the corner square at a grid vertex is
	-- asphalt exactly when all four cells around that vertex join (road, or the porch strip z 8, x 0..7); a side band is
	-- asphalt exactly when that side's neighbour joins. So an L / tee / cross of one-cell roads has kerb in its inner
	-- corners and a block of any size has no kerb inside.
	do
		local RS = Shared.RoadShape
		if type(RS) == "table" and type(Roads.shapeFill) == "function" then
			local function joinsT(set: any, x: number, z: number): boolean
				return Roads.has(set, x, z) or (z == Roads.PORCH_Z + 1 and x >= Roads.PORCH_X0 and x <= Roads.PORCH_X1)
			end
			local function surfaceAt(parts: { any }, px: number, pz: number): string
				local top, col = -1, "floor"
				for _, p in parts do
					local inside = if p.kind == "disc" then (px - p.cx) ^ 2 + (pz - p.cz) ^ 2 <= (p.sx / 2) ^ 2
						else math.abs(px - p.cx) <= p.sx / 2 and math.abs(pz - p.cz) <= p.sz / 2
					if inside and p.y1 > top then
						top, col = p.y1, p.color
					end
				end
				return col
			end
			-- every mismatch of the rule over every road cell of `set`: "x,z@px,pz=<surface>"
			local function audit(set: any): { string }
				local bad = {}
				local q = 3.6 -- the middle of the 0.8 band / square
				for i in set do
					local x, z = Roads.cell(i)
					if x then
						local piece, turn, fill = Roads.shapeFill(set, x :: number, z :: number, nil)
						local parts = RS.parts(piece, turn, fill)
						for sx = -1, 1 do
							for sz = -1, 1 do
								if sx ~= 0 or sz ~= 0 then
									local want = joinsT(set, x + sx, z + sz) and joinsT(set, x + sx, z) and joinsT(set, x, z + sz)
									local got = surfaceAt(parts, sx * q, sz * q)
									if (got == "road") ~= want then
										table.insert(bad, `{x},{z}@{sx},{sz}={got}`)
									end
								end
							end
						end
					end
				end
				return bad
			end
			local function cellsOf(list: { { number } }): any
				return setOf(list)
			end
			local L = cellsOf({ { 0, 0 }, { 1, 0 }, { 2, 0 }, { 0, 1 }, { 0, 2 } })
			local T = cellsOf({ { -1, 0 }, { 0, 0 }, { 1, 0 }, { 0, 1 }, { 0, 2 } })
			local X = cellsOf({ { -1, 0 }, { 0, 0 }, { 1, 0 }, { 0, 1 }, { 0, -1 } })
			local B2 = cellsOf({ { 0, 0 }, { 1, 0 }, { 0, 1 }, { 1, 1 } })
			local b3 = {}
			for x = 0, 2 do
				for z = -2, 0 do
					table.insert(b3, { x, z })
				end
			end
			local B3 = cellsOf(b3)
			local function inner(set: any, x: number, z: number, px: number, pz: number): string
				local piece, turn, fill = Roads.shapeFill(set, x, z, nil)
				return surfaceAt(RS.parts(piece, turn, fill), px, pz)
			end
			check("r2 one-cell L-turn: kerb in the corner cell's inner corner square, asphalt arms",
				inner(L, 0, 0, 3.6, 3.6) == "kerb" and inner(L, 0, 0, 3.6, 0) == "road" and inner(L, 0, 0, 0, 3.6) == "road" and #audit(L) == 0,
				`{inner(L, 0, 0, 3.6, 3.6)} {table.concat(audit(L), " ")}`)
			check("r2 one-cell tee: kerb in both inner corner squares",
				inner(T, 0, 0, 3.6, 3.6) == "kerb" and inner(T, 0, 0, -3.6, 3.6) == "kerb" and #audit(T) == 0, table.concat(audit(T), " "))
			check("r2 one-cell cross: kerb in all four corner squares",
				inner(X, 0, 0, 3.6, 3.6) == "kerb" and inner(X, 0, 0, -3.6, 3.6) == "kerb" and inner(X, 0, 0, -3.6, -3.6) == "kerb"
					and inner(X, 0, 0, 3.6, -3.6) == "kerb" and #audit(X) == 0, table.concat(audit(X), " "))
			local function noKerbInside(set: any, x0: number, x1: number, z0: number, z1: number): boolean
				-- every point strictly inside the block's outline is asphalt (sampled every 0.4 studs)
				local s = 8
				for wx = x0 * s - 4 + 0.9, x1 * s + 4 - 0.9, 0.4 do
					for wz = z0 * s - 4 + 0.9, z1 * s + 4 - 0.9, 0.4 do
						local cx, cz = math.floor((wx + 4) / s), math.floor((wz + 4) / s)
						if inner(set, cx, cz, wx - cx * s, wz - cz * s) ~= "road" then
							return false
						end
					end
				end
				return true
			end
			check("r2 a 2 x 2 block is one asphalt surface (no kerb inside), kerb all round",
				noKerbInside(B2, 0, 1, 0, 1) and #audit(B2) == 0, table.concat(audit(B2), " "))
			check("r2 a 3 x 3 block is one asphalt surface (no kerb inside), kerb all round",
				noKerbInside(B3, 0, 2, -2, 0) and #audit(B3) == 0, table.concat(audit(B3), " "))
			-- porch row: neighbouring porch-row roads open toward the porch read as one surface along the porch edge;
			-- the square toward a porch-row road at x 8 (not open to the porch) stays kerb
			local P = cellsOf({ { 5, 7 }, { 6, 7 }, { 7, 7 }, { 8, 7 } })
			check("r2 porch row: x 5..7 one surface along the porch edge, kerb square between x 7 and x 8",
				inner(P, 6, 7, 3.6, 3.6) == "road" and inner(P, 6, 7, -3.6, 3.6) == "road" and inner(P, 7, 7, 3.6, 3.6) == "kerb" and #audit(P) == 0,
				table.concat(audit(P), " "))
			-- the rule over random sets (both "1:" and "2:" frames, porch row included)
			local rng = Random.new(2211)
			local badR = {}
			for _ = 1, 60 do
				local s = {}
				local d = rng:NextNumber() * 0.8
				for i = 0, Roads.BITS - 1 do
					if rng:NextNumber() < d then
						s[i] = true
					end
				end
				for _, b in audit(s) do
					if #badR < 6 then
						table.insert(badR, b)
					end
				end
			end
			check("r2 60 random sets: every corner square and side band follows the rule", #badR == 0, table.concat(badR, " "))
			-- shapeAt keeps its contract: shapeFill's piece and turn
			local same = true
			for i = 0, Roads.BITS - 1 do
				local x, z = Roads.cell(i)
				local p1, t1 = Roads.shapeAt(B3, x, z, nil)
				local p2, t2 = Roads.shapeFill(B3, x, z, nil)
				same = same and p1 == p2 and t1 == t2
			end
			check("r2 shapeAt == shapeFill's piece and turn", same)
		else
			check("r2 Shared.RoadShape and Roads.shapeFill are loaded", false)
		end
	end

	-- 4. malformed input
	local inputs = table.pack(nil, 5, true, {}, "", "1:", "2:" .. string.rep("0", 64), "1:" .. string.rep("f", 63),
		"1:" .. string.rep("f", 65), "1:" .. string.rep("g", 64), " 1:" .. string.rep("f", 63), "1;" .. string.rep("f", 64),
		"1:" .. string.rep("f", 62) .. "-1")
	local errs, nonEmpty = 0, 0
	for i = 1, inputs.n do
		local ok, set = pcall(Roads.decode, inputs[i])
		if not ok then
			errs += 1
		elseif Roads.count(set) ~= 0 then
			nonEmpty += 1
		end
	end
	check("malformed strings decode to no roads without error", errs == 0 and nonEmpty == 0, `{errs} errors, {nonEmpty} non-empty`)
	local ok = pcall(function()
		Roads.shapeAt(nil, 0, 0, "x")
		Roads.has(nil, 0, 0)
		Roads.count("x")
	end)
	check("has / count / shapeAt accept junk without error", ok)

	-- 5. Rules: old saves look exactly as before
	local okR, Rules = pcall(function()
		return require(game:GetService("ServerScriptService"):WaitForChild("HAC", 2):WaitForChild("Rules", 2) :: any)
	end)
	if not (okR and type(Rules) == "table") then
		check("ServerScriptService.HAC.Rules loads", false, Rules)
	else
		Rules.init(Shared)
		local prof = Rules.newProfile(1000)
		check("a new profile has no roads field", prof.plot.roads == nil)
		Rules.migrate(prof, 1000)
		check("migrate adds no roads field", prof.plot.roads == nil)
		local st = Rules.publicState(prof, 1000)
		check("publicState of a profile without the field: plot.roads nil", type(st.plot) == "table" and st.plot.roads == nil)
		prof.plot.roads = "1:" .. string.rep("z", 64)
		check("publicState of a malformed field: plot.roads nil", Rules.publicState(prof, 1000).plot.roads == nil)
		local s = Roads.encode(street)
		prof.plot.roads = string.upper(s :: string)
		check("publicState gives the canonical string", Rules.publicState(prof, 1000).plot.roads == s)
	end

	-- 6. M13P2 B54 (contract P8): the Footprint road rule, LayRoad / EraseRoad, migrate, the roads fixtures
	local Footprint, Grid = Shared.Footprint, Shared.Grid
	if okR and type(Rules) == "table" and type(Footprint) == "table" and type(Footprint.roadCheck) == "function" then
		local NOW = 100000
		local uidN = 0
		local function ctx(now: number): any
			return { now = now, rand = function()
				return 0.5
			end, newUid = function()
				uidN += 1
				return "rs" .. uidN
			end, extra = { visitTargets = {}, selfUserId = 1 } }
		end
		local deepCopy = Rules.deepCopy
		local function deepEqual(a: any, b: any): boolean
			if type(a) ~= type(b) then
				return false
			end
			if type(a) ~= "table" then
				return a == b or (a ~= a and b ~= b)
			end
			for k, v in a do
				if not deepEqual(v, b[k]) then
					return false
				end
			end
			for k in b do
				if a[k] == nil then
					return false
				end
			end
			return true
		end
		local function city(level: number, items: any?, decor: any?, roads: string?): any
			local p = Rules.newProfile(NOW)
			p.tutorial = { step = "done", done = true }
			p.land = { level = level }
			p.plot.items = items or {}
			p.plot.decor = decor or {}
			p.plot.roads = roads
			return p
		end
		local function stroke(p: any, cells: any, erase: boolean?, extra: any?): any
			local payload = { cells = cells }
			for k, v in extra or {} do
				payload[k] = v
			end
			return Rules.apply(p, if erase then "EraseRoad" else "LayRoad", payload, ctx(NOW))
		end
		local function bounds(level: number): (number, number, number, number)
			local x0, x1, z0, z1 = Grid.unpackBounds(Land.bounds(level, Tuning))
			return x0 :: number, x1 :: number, z0 :: number, z1 :: number
		end
		local function roadsOfCells(cells: { { number } }): string?
			return Roads.encode(setOf(cells))
		end
		local b1 = Land.bounds(1, Tuning)
		local function bld(cx: number, cz: number, rot: number, id: string?): any
			return Footprint.write({ id = id or "cozy_cottage" }, cx, cz, rot)
		end

		-- 6a. Footprint: blocked cells and the road refusal
		local one = { items = { bld(3.5, 3.5, 0) }, decor = {} }
		check("b54 cellBlocked: a building blocks its own cell only", Footprint.cellBlocked(one, 3, 3) and not Footprint.cellBlocked(one, 4, 3)
			and not Footprint.cellBlocked(one, 2, 3) and not Footprint.cellBlocked(one, 3, 4) and not Footprint.cellBlocked(one, 3, 2))
		local codes = {}
		-- M14 P1: (0, -3) and (9, 0) are the first cells off the new level 1 (was (0, -1) and (8, 0))
		for _, c in { { 0.5, 0, false }, { 12, 0, false }, { -5, 0, false }, { 0, 8, false }, { 0, -3, false }, { 9, 0, false }, { 3, 3, false }, { 3, 3, true }, { 2, 3, false } } do
			local ok, code = Footprint.roadCheck(one, c[1], c[2], b1, c[3])
			table.insert(codes, if ok then "ok" else code)
		end
		check("b54 roadCheck codes (frame, land 1, under a building, erase ignores items)", table.concat(codes, ",")
			== "bad_cells,bad_cells,bad_cells,bad_cells,out_of_land,out_of_land,road_blocked,ok,ok", table.concat(codes, ","))
		local road33 = roadsOfCells({ { 3, 3 } })
		-- M15 (W1): the decor here is the path, the one decoration that still fills its cell (0.95 x 0.95); the poses
		-- below are tuned to that size. Small pieces have their own footprints (the bench cases in 6b).
		local function fits(plot: any, cx: number, cz: number, rot: number, kind: string): (boolean, string?)
			return Footprint.check(plot, { cx = cx, cz = cz, rot = rot, id = if kind == "decor" then "path" else "cozy_cottage", kind = kind }, b1, nil, Land.maxBounds(Tuning))
		end
		for _, kind in { "building", "decor" } do
			local onIt = { fits({ items = {}, decor = {}, roads = road33 }, 3.5, 3.5, 0, kind) }
			local next = { fits({ items = {}, decor = {}, roads = road33 }, 4.5, 3.5, 0, kind) }
			local edgeClip = { fits({ items = {}, decor = {}, roads = road33 }, 4.4375, 3.5, 0, kind) }
			local corner = { fits({ items = {}, decor = {}, roads = road33 }, 4.3125, 4.3125, 45, kind) }
			local cornerFree = { fits({ items = {}, decor = {} }, 4.3125, 4.3125, 45, kind) }
			local cornerAway = { fits({ items = {}, decor = {}, roads = road33 }, 4.5, 4.5, 45, kind) }
			check(`b54 {kind} on a road cell -> road`, onIt[1] == false and onIt[2] == "road", onIt[2])
			check(`b54 {kind} on the next cell fits`, next[1] == true, next[2])
			check(`b54 {kind} 1/16 over the road's edge -> road`, edgeClip[1] == false and edgeClip[2] == "road", edgeClip[2])
			check(`b54 {kind} at 45 degrees clipping only the road cell's corner -> road (fits without the road)`,
				corner[1] == false and corner[2] == "road" and cornerFree[1] == true, `{corner[2]} {cornerFree[2]}`)
			check(`b54 {kind} at 45 degrees past the corner fits`, cornerAway[1] == true, cornerAway[2])
		end
		check("b54 Footprint.REASON_TEXT.road", Footprint.REASON_TEXT.road == "Keep the road clear")

		-- 6b. Place / Move onto a road (server), buildings and decor, legacy and free requests
		do
			local p = city(1, { bld(5.5, 5.5, 0) }, { Footprint.write({ id = "bench" }, 6.5, 6.5, 0) }, road33)
			p.storage = { cozy_cottage = 2 }
			p.decorOwned = { bench = 2 }
			local before = deepCopy(p)
			local r1 = Rules.apply(p, "Place", { kind = "building", id = "cozy_cottage", x = 3, z = 3, r = 0 }, ctx(NOW))
			local r2 = Rules.apply(p, "Place", { kind = "building", id = "cozy_cottage", cx = 4.4375, cz = 3.5, rot = 0 }, ctx(NOW))
			-- M15 (W1): a bench is 0.375 x 0.25 cells now; at cx 4.125 its long side reaches 1/16 into road cell (3, 3)
			local r3 = Rules.apply(p, "Place", { kind = "decor", id = "bench", cx = 4.125, cz = 3.5, rot = 0 }, ctx(NOW))
			local r4 = Rules.apply(p, "Move", { fromCx = 5.5, fromCz = 5.5, cx = 3.5, cz = 3.5, rot = 0, id = "cozy_cottage", kind = "building" }, ctx(NOW))
			local r5 = Rules.apply(p, "Move", { fromCx = 6.5, fromCz = 6.5, cx = 3.5, cz = 3.5, id = "bench", kind = "decor" }, ctx(NOW))
			check("b54 Place / Move onto a road are refused `road` (legacy + free, building + decor) and change nothing",
				r1.err == "road" and r2.err == "road" and r3.err == "road" and r4.err == "road" and r5.err == "road" and deepEqual(before, p),
				`{r1.err} {r2.err} {r3.err} {r4.err} {r5.err}`)
			local r6 = Rules.apply(p, "Place", { kind = "building", id = "cozy_cottage", x = 4, z = 3, r = 0 }, ctx(NOW))
			local r7 = Rules.apply(p, "Move", { fromCx = 6.5, fromCz = 6.5, cx = 2.5, cz = 3.5, id = "bench", kind = "decor" }, ctx(NOW))
			check("b54 a building / decor next to a road is fine", r6.ok and r7.ok, `{r6.err} {r7.err}`)
			-- M15 (W1): flush beside the road (the bench spans z 4.0 .. 4.25, road cell (3, 3) ends at z 4.0) is allowed
			local r8 = Rules.apply(p, "Place", { kind = "decor", id = "bench", cx = 3.5, cz = 4.125, rot = 0 }, ctx(NOW))
			check("m15 a bench flush beside a road cell fits (its own 0.375 x 0.25 footprint)", r8.ok, r8.err)
		end

		-- 6c. LayRoad under any part of a free-posed building
		do
			local p = city(1, { bld(4.4375, 3.5, 0), bld(1.3125, 1.3125, 45) }, {})
			local res = {}
			for _, c in { { 3, 3 }, { 4, 3 }, { 5, 3 }, { 0, 1 }, { 1, 0 }, { 1, 1 }, { 2, 2 }, { 0, 0 }, { 6, 6 } } do
				local r = stroke(deepCopy(p), { c })
				table.insert(res, if r.ok then "ok" else r.err)
			end
			check("b54 laying under any part of a free-posed building is refused (edge clip, 45-degree diamond)", table.concat(res, ",")
				== "road_blocked,road_blocked,ok,road_blocked,road_blocked,road_blocked,ok,road_blocked,ok", table.concat(res, ","))
		end

		-- 6d. every refusal code; nothing changes; worst code wins
		do
			local p = city(1, { bld(3.5, 3.5, 0) })
			local before = deepCopy(p)
			local many = {}
			for i = 1, 65 do
				many[i] = { (i - 1) % 8, (i - 1) // 8 }
			end
			local cases = {
				{ "no cells", { nonce = "x" }, "bad_cells" },
				{ "empty", { cells = {} }, "bad_cells" },
				{ "65 cells", { cells = many }, "bad_cells" },
				{ "half cell", { cells = { { 1.5, 0 } } }, "bad_cells" },
				{ "one number", { cells = { { 1 } } }, "bad_cells" },
				{ "not a pair", { cells = { "1,1" } }, "bad_cells" },
				{ "gap", { cells = { [1] = { 0, 0 }, [3] = { 1, 0 } } }, "bad_cells" },
				{ "off the frame", { cells = { { 12, 0 } } }, "bad_cells" },
				{ "NaN", { cells = { { 0 / 0, 0 } } }, "bad_cells" },
				{ "off the land", { cells = { { 0, -3 } } }, "out_of_land" }, -- M14 P1: (0, -3) is off the new level 1
				{ "under a building", { cells = { { 3, 3 } } }, "road_blocked" },
				{ "mixed: good + blocked", { cells = { { 0, 0 }, { 3, 3 } } }, "road_blocked" },
				{ "worst first: blocked, off land, bad", { cells = { { 3, 3 }, { 0, -3 }, { 12, 0 } } }, "bad_cells" },
				{ "worst first: blocked, off land", { cells = { { 3, 3 }, { 0, -3 }, { 0, 0 } } }, "out_of_land" },
				{ "someone else's plot", { cells = { { 0, 0 } }, plotOwner = 999 }, "not_your_plot" },
			}
			for _, cs in cases do
				for _, erase in { false, true } do
					local want = if erase and cs[3] == "road_blocked" then "ok" else cs[3]
					local q = deepCopy(p)
					local r = Rules.apply(q, if erase then "EraseRoad" else "LayRoad", cs[2], ctx(NOW))
					local got = if r.ok then "ok" else r.err
					check(`b54 {if erase then "EraseRoad" else "LayRoad"} {cs[1]} -> {want}{if want ~= "ok" then ", nothing changes" else ""}`,
						got == want and (want == "ok" or deepEqual(before, q)), got)
				end
			end
			check("b54 every new code is a reply code", table.find(Rules.REPLY_CODES, "road") and table.find(Rules.REPLY_CODES, "road_blocked")
				and table.find(Rules.REPLY_CODES, "out_of_land") and table.find(Rules.REPLY_CODES, "bad_cells"))
			check("b54 LayRoad / EraseRoad are actions and nonce actions", table.find(Rules.ACTIONS, "LayRoad") and table.find(Rules.ACTIONS, "EraseRoad")
				and Rules.NONCE_ACTIONS.LayRoad and Rules.NONCE_ACTIONS.EraseRoad and Rules.ROAD_MAX_CELLS == 64)
		end

		-- 6e. lay then erase = the profile before; cells already in the wanted state are fine
		do
			local p = city(1)
			local p0 = deepCopy(p)
			local a = stroke(p, { { 0, 0 }, { 1, 0 }, { 2, 0 }, { 1, 0 } })
			local b = stroke(p, { { 0, 0 }, { 0, 1 } })
			check("b54 lay: changed = the new cells only (a repeat inside the stroke counts once)", a.ok and #a.result.changed == 3 and a.result.count == 3
				and b.ok and #b.result.changed == 1 and b.result.changed[1][1] == 0 and b.result.changed[1][2] == 1 and b.result.count == 4,
				`{a.ok} {b.ok}`)
			local e = stroke(p, { { 0, 0 }, { 1, 0 }, { 2, 0 }, { 0, 1 }, { 5, 5 } }, true)
			check("b54 lay then erase: the profile deep-equals the one before (no roads field left)", e.ok and #e.result.changed == 4
				and p.plot.roads == nil and deepEqual(p0, p), e.err)
		end

		-- 6f. 64 cells pass, 65 are refused (land 5)
		do
			local p = city(5)
			local x0, x1, z0, _ = bounds(5)
			local cells = {}
			for z = z0, z0 + 10 do
				for x = x0, x1 do
					if #cells < 65 then
						table.insert(cells, { x, z })
					end
				end
			end
			local before = deepCopy(p)
			local r65 = stroke(p, cells)
			local unchanged = deepEqual(before, p)
			table.remove(cells)
			local r64 = stroke(p, cells)
			check("b54 a 65-cell stroke is refused bad_cells and changes nothing", r65.err == "bad_cells" and unchanged, r65.err)
			check("b54 a 64-cell stroke lays all 64", r64.ok and r64.result.count == 64 and #r64.result.changed == 64, r64.err)
		end

		-- 6g. cells on each land edge of each land level; one past it is refused
		for level = 1, #Tuning.LAND do
			local x0, x1, z0, z1 = bounds(level)
			local mx, mz = (x0 + x1) // 2, (z0 + z1) // 2
			local res = {}
			for _, c in { { x0, mz }, { x1, mz }, { mx, z0 }, { mx, z1 }, { x0, z0 }, { x1, z1 } } do
				local r = stroke(city(level), { c })
				table.insert(res, if r.ok then "ok" else r.err)
			end
			local out = {}
			for _, c in { { x0 - 1, mz }, { x1 + 1, mz }, { mx, z0 - 1 }, { mx, z1 + 1 } } do
				local r = stroke(city(level), { c })
				local want = if Roads.index(c[1], c[2]) == nil then "bad_cells" else "out_of_land"
				table.insert(out, if r.err == want then "ok" else tostring(r.err) .. "~" .. want)
			end
			check(`b54 land {level}: a cell on each edge and corner lays; one past each edge is refused`,
				table.concat(res, ",") == "ok,ok,ok,ok,ok,ok" and table.concat(out, ",") == "ok,ok,ok,ok", table.concat(res, ",") .. " | " .. table.concat(out, ","))
		end

		-- 6h. 200 random strokes: coins and everything but the roads stay; no road off the land or under an item
		do
			local p = city(3, { bld(2.5, 2.5, 0), bld(5.4375, -1.5, 30) }, { Footprint.write({ id = "path" }, 6.5, 5.5, 0) })
			p.coins, p.lifetimeCoins = 1234, 5678
			p.decorOwned = { path = 1 }
			local keep = deepCopy(p)
			keep.plot.roads = nil
			local rng = Random.new(5402)
			local okN, badN = 0, 0
			for _ = 1, 200 do
				local cells = {}
				for _ = 1, rng:NextInteger(1, 6) do
					table.insert(cells, { rng:NextInteger(-3, 10), rng:NextInteger(-10, 8) }) -- M14 P1: one past level 3 (-2..9, -8..7)
				end
				local r = stroke(p, cells, rng:NextNumber() < 0.35)
				if r.ok then
					okN += 1
				else
					badN += 1
				end
			end
			local cmp = deepCopy(p)
			cmp.plot.roads = nil
			local legal = true
			local set = Roads.decode(p.plot.roads)
			for i in set do
				local cx, cz = Roads.cell(i)
				if not Footprint.roadCheck(p.plot, cx, cz, Land.bounds(3, Tuning), false) then
					legal = false
				end
			end
			check("b54 200 random strokes: coins, income, XP, goals, stamps, items, decor never change", deepEqual(keep, cmp) and p.coins == 1234, `{okN} ok {badN} refused`)
			check("b54 200 random strokes: some applied, some refused, every road cell legal", okN > 10 and badN > 10 and legal, `{okN} ok {badN} refused`)
		end

		-- 6i. nonce: replay, lost reply, stale (Game's sequence: nonceReplay -> nonceStale -> apply -> nonceRemember)
		do
			local mem = Rules.newNonceMemory(64)
			local function serve(p: any, action: string, payload: any): any
				local r = Rules.nonceReplay(mem, "pl", action, payload)
				if r == nil then
					r = Rules.nonceStale(mem, "pl", action, payload)
				end
				if r ~= nil then
					return r
				end
				local res = Rules.apply(p, action, payload, ctx(NOW))
				Rules.nonceRemember(mem, "pl", action, payload, res)
				return res
			end
			local p = city(1)
			local lay = { cells = { { 0, 0 }, { 1, 0 } }, nonce = "1:lay" }
			local first = serve(p, "LayRoad", lay)
			local lost = serve(p, "LayRoad", lay) -- the first reply was lost: the client resends the same nonce
			check("b54 lost reply: the retry replays the first reply (same changed cells), applied once",
				first.ok and lost.ok and lost["repeat"] == true and #lost.result.changed == 2 and Roads.count(Roads.decode(p.plot.roads)) == 2)
			local er = serve(p, "EraseRoad", { cells = { { 0, 0 }, { 1, 0 } }, nonce = "2:erase" })
			local again = serve(p, "LayRoad", lay)
			check("b54 a replayed lay nonce after an erase lays nothing again", er.ok and again["repeat"] == true and p.plot.roads == nil)
			for k = 3, 70 do
				serve(p, "EraseRoad", { cells = { { 5, 5 } }, nonce = k .. ":n" })
			end
			local stale = serve(p, "LayRoad", lay)
			check("b54 a stale nonce (evicted) is refused stale_request and never applied", stale.ok == false and stale.err == "stale_request" and p.plot.roads == nil, stale.err)
		end

		-- 6j. land purchase with roads, then a road on the new strip
		do
			local p = city(1, {}, {}, roadsOfCells({ { 0, 0 }, { 0, 1 } }))
			local price = Land.price(2, Tuning)
			p.coins = price
			local r = Rules.apply(p, "BuyLand", { level = 2, price = price }, ctx(NOW))
			local s = stroke(p, { { 0, -4 }, { 0, -3 } }) -- M14 P1: the first rows level 2 adds (was z -2, -1)
			check("b54 BuyLand with roads keeps them; the new strip takes roads", r.ok and s.ok and Roads.count(Roads.decode(p.plot.roads)) == 4, `{r.err} {s.err}`)
		end

		-- 6k. migrate: the item wins, off-land cells go, malformed is dropped, canonical, idempotent
		do
			local p = city(1, { bld(3.5, 3.5, 0), bld(5.4375, 5.5, 0) }, { Footprint.write({ id = "path" }, 6.5, 0.5, 0) },
				string.upper(roadsOfCells({ { 3, 3 }, { 4, 5 }, { 0, -3 }, { 0, 0 }, { 6, 0 }, { 7, 0 } }) :: string)) -- M14: (0, -3) off level 1
			p.decorOwned = { path = 1 }
			Rules.migrate(p, NOW, ctx(NOW))
			local once = deepCopy(p)
			Rules.migrate(p, NOW, ctx(NOW))
			check("b54 migrate: road cells under items / off land dropped, items all kept, canonical string",
				p.plot.roads == roadsOfCells({ { 0, 0 }, { 7, 0 } }) and #p.plot.items == 2 and #p.plot.decor == 1, p.plot.roads)
			check("b54 migrate twice = once", deepEqual(once, p))
			-- M14 P1 (lead ruling on F1): a value Roads cannot read is left EXACTLY as saved (never re-encoded as "no
			-- roads"), and a stroke on such a save is refused without touching it; an all-zero valid string still goes
			for _, junk in { "1:" .. string.rep("z", 64), "3:" .. string.rep("0", 80), 5, true, {} } do
				local q = city(1, {}, {}, nil)
				q.plot.roads = junk
				local keepJ = deepCopy(junk)
				Rules.migrate(q, NOW, ctx(NOW))
				local st = stroke(q, { { 0, 0 } })
				check(`m14 migrate and LayRoad keep an unreadable roads value as saved ({typeof(junk)})`, deepEqual(q.plot.roads, keepJ) and st.ok == false, st.err)
			end
			for _, empty in { "1:" .. string.rep("0", 64), "2:" .. string.rep("0", 80) } do
				local q = city(1, {}, {}, empty)
				Rules.migrate(q, NOW, ctx(NOW))
				check(`b54 migrate drops an all-zero roads string ({string.sub(empty, 1, 2)})`, q.plot.roads == nil)
			end
			-- v1 -> v2 upgrade on load is lossless: a v1 save keeps every cell; a cell below z -8 on level 5 writes "2:"
			do
				local cells = { { -1, -7 }, { 8, -8 }, { 0, 7 }, { 3, 0 } }
				local q = city(5, {}, {}, roadsOfCells(cells))
				local v1 = q.plot.roads
				Rules.migrate(q, NOW, ctx(NOW))
				check("m14 a v1 string on level 5 loads cell for cell and stays byte-identical", q.plot.roads == v1 and string.sub(v1 :: string, 1, 2) == "1:")
				local s2 = stroke(q, { { -4, -12 } })
				local back = Roads.decode(q.plot.roads)
				local all = Roads.has(back, -4, -12)
				for _, c in cells do
					all = all and Roads.has(back, c[1], c[2])
				end
				check("m14 laying z -12 upgrades to \"2:\" and keeps every v1 cell", s2.ok and string.sub(q.plot.roads, 1, 2) == "2:" and all and Roads.count(back) == 5, s2.err)
				local again = deepCopy(q)
				Rules.migrate(again, NOW, ctx(NOW))
				check("m14 a \"2:\" save reloads unchanged", again.plot.roads == q.plot.roads)
			end
			local q = city(1)
			Rules.migrate(q, NOW, ctx(NOW))
			local hasKey = false
			for k in q.plot do
				hasKey = hasKey or k == "roads"
			end
			check("b54 migrate adds no roads key to a save without one", not hasKey)
		end

		-- 6k2. M14 R1: RoadView redraws per cell; after ANY sequence of changes (one-cell strokes, 64-cell strokes, erases,
		-- land-level changes, a cleared plot, an owner change, a profile load = a whole new string) the folder equals a
		-- from-scratch draw of the same string: every model's name and attributes, every part's name, size, CFrame,
		-- colour, material, shape and flags. A one-cell change rebuilds at most 9 cells (M14 R2, was 5).
		do
			local okV, RoadView = pcall(function()
				return require(game:GetService("ServerScriptService"):WaitForChild("HAC", 2):WaitForChild("RoadView", 2) :: any)
			end)
			if not (okV and type(RoadView) == "table" and type(RoadView.draw) == "function") then
				check("r1 ServerScriptService.HAC.RoadView loads", false, RoadView)
			else
				local function newPlot(): Model
					local m = Instance.new("Model")
					local f = Instance.new("Part")
					f.Name = "Floor"
					f.Size = Vector3.new(64, 1, 64)
					f.CFrame = CFrame.new(100, 0.5, -40) * CFrame.Angles(0, math.pi / 2, 0) -- a turned slot
					f.Parent = m
					return m
				end
				local function fmt(v: number): string
					local s = string.format("%.4f", v)
					return if s == "-0.0000" then "0.0000" else s
				end
				local function snapshot(plot: Model): string
					local folder = plot:FindFirstChild("Roads")
					if not folder then
						return "<none>|" .. tostring(plot:GetAttribute("Roads")) .. "|" .. tostring(plot:GetAttribute("RoadsDrawn"))
					end
					local rows = {}
					for _, m in folder:GetChildren() do
						local parts = {}
						for _, p in m:GetChildren() do
							if p:IsA("BasePart") then
								local c = { p.CFrame:GetComponents() }
								for k, v in c do
									c[k] = fmt(v)
								end
								table.insert(parts, table.concat({ p.Name, p.ClassName, (p :: any).Shape.Name, fmt(p.Size.X), fmt(p.Size.Y), fmt(p.Size.Z), table.concat(c, ","),
									p.Color:ToHex(), p.Material.Name, tostring(p.Transparency), tostring(p.Anchored), tostring(p.CanCollide), tostring(p.CanQuery),
									tostring(p.CanTouch), tostring(p.CastShadow) }, " "))
							else
								table.insert(parts, "child " .. p.ClassName .. " " .. p.Name)
							end
						end
						table.sort(parts)
						table.insert(rows, `{m.Name}|{m.ClassName}|{m:GetAttribute("CellX")}|{m:GetAttribute("CellZ")}|{m:GetAttribute("Piece")}|{m:GetAttribute("Turn")}|{m:GetAttribute("Fill")}|` .. table.concat(parts, ";"))
					end
					table.sort(rows)
					return `{#rows}|{plot:GetAttribute("Roads")}|{plot:GetAttribute("RoadsDrawn")}|` .. table.concat(rows, "\n")
				end
				local function scratch(roads: string?, level: number): string
					local p = newPlot()
					RoadView.draw(p, roads, Land.bounds(level, Tuning), level)
					local s = snapshot(p)
					p:Destroy()
					return s
				end
				local rng = Random.new(1419)
				local live = newPlot()
				local set: { [number]: boolean } = {}
				local level = 5
				local mismatch, worstOne, worstOneRemoved, steps, oneSteps = {}, 0, 0, 0, 0
				local levelOnly = true
				local function randomSet(density: number): { [number]: boolean }
					local s = {}
					for z = Roads.Z0, Roads.Z1 do
						for x = Roads.X0, Roads.X1 do
							if rng:NextNumber() < density then
								s[Roads.index(x, z)] = true
							end
						end
					end
					return s
				end
				set = randomSet(0.45)
				RoadView.draw(live, Roads.encode(set), Land.bounds(level, Tuning), level)
				for step = 1, 160 do -- M14 R2: a longer sequence (fills)
					local kind = step % 8
					local one = false
					if kind == 1 or kind == 2 or kind == 3 then
						-- a one-cell stroke (lay or erase)
						local i = rng:NextInteger(0, Roads.BITS - 1)
						set[i] = if set[i] then nil else true
						one = true
					elseif kind == 4 then
						-- a 64-cell stroke
						for _ = 1, 64 do
							set[rng:NextInteger(0, Roads.BITS - 1)] = true
						end
					elseif kind == 5 then
						-- a land-level change only (same roads)
						-- a different level (the same level returns early and leaves RoadView.last as it was)
						local was = level
						repeat
							level = rng:NextInteger(1, #Tuning.LAND)
						until level ~= was
					elseif kind == 6 then
						-- a profile load / owner change: the plot is cleared, then a new owner's roads drawn
						RoadView.clear(live)
						set = randomSet(rng:NextNumber() * 0.6)
					elseif kind == 7 then
						-- an erase of everything (plot clear), then the next step draws again
						set = {}
					else
						set = randomSet(rng:NextNumber() * 0.6)
					end
					local roads = Roads.encode(set)
					RoadView.draw(live, roads, Land.bounds(level, Tuning), level)
					steps += 1
					if one then
						oneSteps += 1
						worstOne = math.max(worstOne, RoadView.last.built)
						worstOneRemoved = math.max(worstOneRemoved, RoadView.last.removed)
					end
					if kind == 5 and (RoadView.last.built ~= 0 or RoadView.last.removed ~= 0) then
						levelOnly = false
					end
					local a, b = snapshot(live), scratch(roads, level)
					if a ~= b then
						table.insert(mismatch, `step {step} kind {kind}`)
					end
				end
				live:Destroy()
				check(`r1 diff redraw == from-scratch draw after {steps} mixed changes (models, attributes, every part)`, #mismatch == 0, table.concat(mismatch, ", "))
				-- M14 R2: the worst one-cell change by construction: the centre of a 3 x 3 block laid (its 8 neighbours all
				-- change: built 9, removed 8) and erased again (built 8, removed 9)
				local ring = {}
				for dx = -1, 1 do
					for dz = -1, 1 do
						if dx ~= 0 or dz ~= 0 then
							table.insert(ring, { 3 + dx, 2 + dz })
						end
					end
				end
				local rp = newPlot()
				local ringSet = setOf(ring)
				RoadView.draw(rp, Roads.encode(ringSet), Land.bounds(5, Tuning), 5)
				ringSet[Roads.index(3, 2)] = true
				RoadView.draw(rp, Roads.encode(ringSet), Land.bounds(5, Tuning), 5)
				local layB, layR = RoadView.last.built, RoadView.last.removed
				local layOk = snapshot(rp) == scratch(Roads.encode(ringSet), 5)
				ringSet[Roads.index(3, 2)] = nil
				RoadView.draw(rp, Roads.encode(ringSet), Land.bounds(5, Tuning), 5)
				local erB, erR = RoadView.last.built, RoadView.last.removed
				local erOk = snapshot(rp) == scratch(Roads.encode(ringSet), 5)
				rp:Destroy()
				worstOne, worstOneRemoved = math.max(worstOne, layB, erB), math.max(worstOneRemoved, layR, erR)
				check(`r2 the 3 x 3 centre cell: lay rebuilds {layB} / removes {layR}, erase {erB} / {erR}; both equal a fresh draw`,
					layB == 9 and layR == 8 and erB == 8 and erR == 9 and layOk and erOk, `{layB} {layR} {erB} {erR} {layOk} {erOk}`)
				check(`r2 a one-cell change rebuilds 9 cells or fewer ({oneSteps} strokes + the 3 x 3 centre, worst built {worstOne}, removed {worstOneRemoved})`,
					worstOne <= 9 and worstOneRemoved <= 9 and oneSteps >= 10, `{worstOne} {worstOneRemoved}`)
				check("r1 a land-level change alone rebuilds nothing", levelOnly)
				-- the plot attributes keep their meaning for readers
				local p = newPlot()
				local s1 = Roads.encode(setOf({ { 0, 0 }, { 1, 0 } }))
				RoadView.draw(p, s1, Land.bounds(2, Tuning), 2)
				local a1 = p:GetAttribute("Roads") == s1 and p:GetAttribute("RoadsDrawn") == `{s1}@2` and #p.Roads:GetChildren() == 2
				RoadView.draw(p, nil, Land.bounds(2, Tuning), 2)
				local a2 = p:GetAttribute("Roads") == "" and p:GetAttribute("RoadsDrawn") == "@2" and p:FindFirstChild("Roads") == nil
				RoadView.draw(p, s1, Land.bounds(2, Tuning), 2)
				RoadView.clear(p)
				local a3 = p:GetAttribute("Roads") == nil and p:GetAttribute("RoadsDrawn") == nil and p:FindFirstChild("Roads") == nil
				p:Destroy()
				check("r1 plot attributes: Roads = the drawn string, RoadsDrawn = \"<roads>@<level>\", none = no folder, clear removes all", a1 and a2 and a3, `{a1} {a2} {a3}`)
			end
		end

		-- 6l. fixtures: the street and the edge city load with every item and every road cell; JSON round trip
		local okF, Fixtures = pcall(function()
			return require(game:GetService("ServerScriptService"):WaitForChild("HAC", 2):WaitForChild("Fixtures", 2) :: any)
		end)
		if okF and type(Fixtures) == "table" and Fixtures.saves.roads_street and Fixtures.saves.roads_edge then
			check("b54 Fixtures.roadsOf == Roads.encode", Fixtures.roadsOf(Fixtures.ROADS_STREET) == roadsOfCells(Fixtures.ROADS_STREET)
				and Fixtures.roadsOf({ { -4, -8 } }) == roadsOfCells({ { -4, -8 } }) and Fixtures.roadsOf({ { 11, 7 } }) == roadsOfCells({ { 11, 7 } })
				and Fixtures.roadsOf({ { -4, -12 }, { 3, 2 } }) == roadsOfCells({ { -4, -12 }, { 3, 2 } }))
			local HttpService = game:GetService("HttpService")
			for _, name in { "roads_street", "roads_edge" } do
				local saved = Fixtures.saves[name](NOW - 200, 0)
				local p = deepCopy(saved)
				Rules.onLoad(p, NOW, ctx(NOW))
				check(`b54 fixture {name}: every item, decor and road cell kept on load`, p.plot.roads == saved.plot.roads
					and #p.plot.items == #saved.plot.items and #p.plot.decor == #saved.plot.decor and Rules.publicState(p, NOW).plot.roads == saved.plot.roads,
					p.plot.roads)
				local okJ, json = pcall(HttpService.JSONEncode, HttpService, p)
				local back = if okJ then HttpService:JSONDecode(json) else nil
				if back then
					Rules.onLoad(back, NOW + 60, ctx(NOW + 60))
				end
				check(`b54 fixture {name}: a JSON round trip + second load keeps the roads string and every pose`, back ~= nil
					and back.plot.roads == p.plot.roads and deepEqual(back.plot.items, p.plot.items) and deepEqual(back.plot.decor, p.plot.decor),
					if okJ then "decoded, differs" else json)
			end
			-- M14 P1: every fixture with roads (Fixtures + FixturesLegacy) survives onLoad twice with the same road count
			local survive, nRoads = {}, 0
			for name, build in Fixtures.saves do
				local okB, saved = pcall(build, NOW - 200, 0)
				if okB and type(saved) == "table" and type(saved.plot) == "table" and saved.plot.roads ~= nil then
					nRoads += 1
					local want = Roads.count(Roads.decode(saved.plot.roads))
					local p = deepCopy(saved)
					Rules.onLoad(p, NOW, ctx(NOW))
					local c1 = Roads.count(Roads.decode(p.plot.roads))
					Rules.onLoad(p, NOW + 60, ctx(NOW + 60))
					local c2 = Roads.count(Roads.decode(p.plot.roads))
					if not (c1 == want and c2 == want and p.plot.roads == saved.plot.roads) then
						table.insert(survive, `{name} {want}/{c1}/{c2}`)
					end
				end
			end
			check(`m14 every fixture road string ({nRoads} fixtures) survives onLoad twice with the same Roads.count`, #survive == 0 and nRoads >= 3, table.concat(survive, " "))
			local edge = Fixtures.saves.roads_edge(NOW, 0)
			local set = Roads.decode(edge.plot.roads)
			-- M14 P1: roads_edge is an M13 save; it touches the four edges of the M13 land 3 (x 0..7, z -4..7)
			local x0, x1, z0, z1 = 0, 7, -4, 7
			check("b54 roads_edge touches all four edges of the M13 land 3 and has a path beside a road", Roads.has(set, x0, 1) and Roads.has(set, x1, 1)
				and Roads.has(set, 4, z0) and Roads.has(set, 4, z1) and Roads.count(set) == 19 and edge.plot.decor[1].id == "path" and Roads.has(set, 5, 1))
			check("b54 roads_street = the plan's 12 tiles", Roads.count(Roads.decode(Fixtures.saves.roads_street(NOW, 0).plot.roads)) == 12)
		else
			check("b54 Fixtures with roads_street / roads_edge load", false, Fixtures)
		end
	else
		check("b54 Footprint.roadCheck and Rules are loaded", false)
	end
	return { passed = passed, failed = failed, lines = lines }
end
