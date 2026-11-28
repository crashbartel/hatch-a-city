--!nonstrict
-- M13P3 B60: city wall layout (src/shared/Walls.luau, contract M13_PART3 A2-A4, section 3). Usage:
-- require(WallsSpec)(Shared) -> { passed, failed, lines }; HAC_RunSpec({ "WallsSpec" }) or studio/RunTests.luau.
-- For every Tuning.LAND level: kinds and nominal sizes; nothing on the bought land, the porch or the gate opening; the
-- outline closed except the gate; gate clear width and height; heights per run; order groups gate_posts < front <
-- sides < back < arch; sides mirror each other; total time; reach (never the neighbour's fully expanded land or the
-- sidewalk); nests inside; piece count; deterministic. M14 T1: the "My Plot" landing point clear of nests and walls.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Walls, Land, Tuning, Grid = Shared.Walls, Shared.Land, Shared.Tuning, Shared.Grid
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
	if type(Walls) ~= "table" then
		check("Shared.Walls is loaded", false)
		return { passed = passed, failed = failed, lines = lines }
	end
	local EPS = 1e-4
	local HALF, FZ = Grid.HALF, Walls.FRONT_Z
	local GW = Walls.GATE_W / 2
	local FRONT_PATH_W = 4 -- BuildStreet frontPath.width (measured: FrontPath_Plot<n> is 4 studs wide)
	local SIDEWALK_Z = Grid.ROW_Z - Grid.SIDEWALK_OUTER -- plot-local z of the sidewalk's outer edge (46)
	local columns = Grid.COLUMNS
	local spacing = math.huge
	for i = 2, #columns do
		spacing = math.min(spacing, math.abs(columns[i] - columns[i - 1]))
	end
	local maxHalfX = 0
	for lv = 1, Land.count(Tuning) do
		local x0, x1 = Grid.studRect(Land.bounds(lv, Tuning))
		maxHalfX = math.max(maxHalfX, -x0, x1)
	end
	local neighbourEdge = spacing - maxHalfX -- |x| where a fully expanded neighbour's land starts
	local function overlap(a0, a1, b0, b1)
		return math.min(a1, b1) - math.max(a0, b0)
	end
	local KIND_SIZE = {
		bay_low = Vector3.new(Grid.CELL_STUDS, 3, 1), bay_high = Vector3.new(Grid.CELL_STUDS, 5, 1),
		post_low = Vector3.new(2, 3.6, 2), post_high = Vector3.new(2, 5.6, 2), gate_post = Vector3.new(2, 6.5, 2),
	}

	for lv = 1, Land.count(Tuning) do
		local tag = `land {lv}: `
		local bounds = Land.bounds(lv, Tuning)
		local pieces = Walls.layout(bounds)
		local lx0, lx1, lz0, lz1 = Grid.studRect(bounds)
		-- M14 P1: 40..120 (was 40..100): the larger land ladder needs up to 110 pieces at level 5
		check(tag .. "piece count " .. #pieces .. " within 40..120", #pieces >= 40 and #pieces <= 120, #pieces)
		-- kinds and sizes
		local badKind = nil
		for _, p in pieces do
			local want = KIND_SIZE[p.kind]
			if p.kind == "arch" then
				want = Vector3.new(Walls.GATE_W + 4, 9.5 - 6.5, 2)
			end
			if not want or (p.size - want).Magnitude > EPS then
				badKind = p.kind
			end
		end
		check(tag .. "every kind is a section 3 kind at its nominal size", badKind == nil, badKind)
		-- frames: Y up, Z horizontal, quarter turns only
		local badFrame = 0
		for _, p in pieces do
			local cf = p.cframe
			if (cf.UpVector - Vector3.yAxis).Magnitude > EPS or math.abs(cf.ZVector.Y) > EPS
				or math.abs(math.abs(cf.ZVector.X) + math.abs(cf.ZVector.Z) - 1) > EPS then
				badFrame += 1
			end
		end
		check(tag .. "frames upright, quarter turns", badFrame == 0, badFrame)
		-- nothing on the bought land, the porch or the gate opening; nothing at or past the sidewalk / neighbour land
		local inLand, inPorch, inGate, reach = 0, 0, 0, 0
		local maxX, maxZ = 0, -math.huge
		for _, p in pieces do
			local fx0, fx1, fz0, fz1 = Walls.footprint(p)
			maxX = math.max(maxX, math.abs(fx0), math.abs(fx1))
			maxZ = math.max(maxZ, fz1)
			if p.kind ~= "arch" then
				if overlap(fx0, fx1, lx0, lx1) > EPS and overlap(fz0, fz1, lz0, lz1) > EPS then
					inLand += 1
				end
				if overlap(fx0, fx1, -HALF, HALF) > EPS and overlap(fz0, fz1, HALF, FZ) > EPS then
					inPorch += 1
				end
				if overlap(fx0, fx1, -GW, GW) > EPS and fz1 > FZ - EPS then
					inGate += 1
				end
			end
		end
		check(tag .. "no piece on the bought land", inLand == 0, inLand)
		check(tag .. "no piece on the porch", inPorch == 0, inPorch)
		check(tag .. "no piece in the gate opening", inGate == 0, inGate)
		check(tag .. `outer reach |x| {maxX} < neighbour land {neighbourEdge}`, maxX < neighbourEdge - EPS)
		check(tag .. `front reach z {maxZ} < sidewalk {SIDEWALK_Z}`, maxZ < SIDEWALK_Z - EPS)
		-- closed outline except the gate
		local outline = Walls.outline(bounds)
		local gaps, covered = {}, 0
		local function coveredAt(x: number, z: number): boolean
			for _, p in pieces do
				if p.kind ~= "arch" then
					local fx0, fx1, fz0, fz1 = Walls.footprint(p)
					if x >= fx0 - 1e-3 and x <= fx1 + 1e-3 and z >= fz0 - 1e-3 and z <= fz1 + 1e-3 then
						return true
					end
				end
			end
			return false
		end
		for i = 1, #outline do
			local a, b = outline[i], outline[(i % #outline) + 1]
			local len = (b - a).Magnitude
			local n = math.ceil(len / 0.25)
			for k = 0, n do
				local q = a + (b - a) * (k / n)
				local inOpening = math.abs(q.Y - FZ) < EPS and math.abs(q.X) < GW - EPS
				local c = coveredAt(q.X, q.Y)
				if inOpening then
					if c then
						table.insert(gaps, `gate blocked at x {q.X}`)
					else
						covered += 1
					end
				elseif not c then
					if #gaps < 5 then
						table.insert(gaps, `gap at ({q.X}, {q.Y})`)
					end
				end
			end
		end
		check(tag .. "outline closed except the gate opening", #gaps == 0 and covered > 0, table.concat(gaps, "; "))
		check(tag .. "outline starts and ends at the porch front", outline[1].Y == FZ and outline[#outline].Y == FZ)
		-- gate
		local gp, arch = {}, nil
		for _, p in pieces do
			if p.kind == "gate_post" then
				table.insert(gp, p)
			elseif p.kind == "arch" then
				arch = p
			end
		end
		check(tag .. "two gate posts, one arch", #gp == 2 and arch ~= nil)
		if #gp == 2 and arch then
			local a0, a1 = Walls.footprint(gp[1])
			local b0, b1 = Walls.footprint(gp[2])
			local clear = math.max(b0, a0) - math.min(a1, b1)
			check(tag .. `gate clear width {clear} >= front path {FRONT_PATH_W}`, clear >= FRONT_PATH_W and math.abs(clear - Walls.GATE_W) < EPS)
			check(tag .. "gate centred on the front path (x 0)", math.abs((math.min(a1, b1) + math.max(a0, b0)) / 2) < EPS)
			local ax0, ax1 = Walls.footprint(arch)
			check(tag .. "arch spans both gate posts", math.abs(ax0 - math.min(a0, b0)) < EPS and math.abs(ax1 - math.max(a1, b1)) < EPS)
			local top = arch.cframe.Position.Y + arch.size.Y
			check(tag .. `arch top {top} = 9.5, rests on the posts at 6.5`, math.abs(top - 9.5) < EPS
				and math.abs(arch.cframe.Position.Y - gp[1].size.Y) < EPS)
			check(tag .. `clear walking height {Walls.ARCH_CLEAR} >= 7.5 and below the top`, Walls.ARCH_CLEAR >= 7.5 and Walls.ARCH_CLEAR < top)
		end
		-- heights per run
		local badH = 0
		for _, p in pieces do
			local z = p.cframe.Position.Z
			if p.kind == "bay_low" and math.abs(z - FZ) > EPS then
				badH += 1 -- low bays only on the front
			elseif p.kind == "bay_high" and math.abs(z - FZ) < EPS then
				badH += 1
			end
		end
		check(tag .. "front run low (3), sides and back high (5)", badH == 0, badH)
		-- order groups and timing
		local minT, maxT = {}, {}
		for _, p in pieces do
			minT[p.order] = math.min(minT[p.order] or math.huge, p.t)
			maxT[p.order] = math.max(maxT[p.order] or -math.huge, p.t)
		end
		local ordered = true
		for o = 1, #Walls.GROUPS - 1 do
			if not (minT[o] and minT[o + 1] and maxT[o] < minT[o + 1]) then
				ordered = false
			end
		end
		check(tag .. "groups in order gate_posts < front < sides < back < arch", ordered)
		local frontOk, prevD, prevT = true, -1, -1
		local fronts = {}
		for _, p in pieces do
			if p.group == "front" and p.cframe.Position.X > 0 then
				table.insert(fronts, p)
			end
		end
		table.sort(fronts, function(a, b)
			return a.cframe.Position.X < b.cframe.Position.X
		end)
		for _, p in fronts do
			if p.t < prevT - EPS then
				frontOk = false
			end
			prevT = p.t
			prevD = p.cframe.Position.X
		end
		check(tag .. "front pops from the gate outward", frontOk and #fronts >= 3 and prevD > 0)
		local backOk = true
		for _, p in pieces do
			if p.group == "back" then
				for _, q in pieces do
					if q.group == "back" and math.abs(q.cframe.Position.X) < math.abs(p.cframe.Position.X) - EPS and q.t < p.t - EPS then
						backOk = false
					end
				end
			end
		end
		check(tag .. "back closes from the corners to the middle", backOk)
		local total = Walls.total()
		check(tag .. `total {total} s about 3.5`, total >= 3.3 and total <= 3.7)
		check(tag .. "the arch lands when the ring starts", math.abs(maxT[5] + Walls.ARCH_DROP - Walls.TIMING.ring[1]) < EPS)
		-- symmetry
		local unmatched = 0
		for _, p in pieces do
			if p.side == "L" then
				local pp = p.cframe.Position
				local found = false
				for _, q in pieces do
					local qp = q.cframe.Position
					if q.side == "R" and q.kind == p.kind and math.abs(q.t - p.t) < EPS and math.abs(qp.X + pp.X) < EPS
						and math.abs(qp.Z - pp.Z) < EPS and math.abs(qp.Y - pp.Y) < EPS then
						found = true
						break
					end
				end
				if not found then
					unmatched += 1
				end
			elseif p.side == "C" and math.abs(p.cframe.Position.X) > EPS then
				unmatched += 1
			end
		end
		local nl, nr = 0, 0
		for _, p in pieces do
			nl += if p.side == "L" then 1 else 0
			nr += if p.side == "R" then 1 else 0
		end
		check(tag .. "left and right mirror each other", unmatched == 0 and nl == nr, `{unmatched} unmatched, L {nl} R {nr}`)
		-- nests inside the wall (porch strip, inside the front run)
		local nestsIn = true
		for _, cx in Grid.CRADLE_X do
			local z = HALF + Grid.CRADLE_Z
			if not (math.abs(cx) < HALF and z > HALF and z < FZ) then
				nestsIn = false
			end
		end
		check(tag .. "the five nests stand inside the wall", nestsIn)
		-- deterministic
		local again = Walls.layout(bounds)
		local same = #again == #pieces
		for i = 1, math.min(#again, #pieces) do
			if again[i].kind ~= pieces[i].kind or again[i].t ~= pieces[i].t or again[i].cframe ~= pieces[i].cframe then
				same = false
			end
		end
		check(tag .. "deterministic", same)
	end
	-- M14 T1: the "My Plot" landing point (PlotService.landingCFrame = Grid.ARRIVAL on the Floor top, facing local -Z)
	-- keeps clear of the nests and of every wall piece, for every wall tier and every land level. The avatar is a box
	-- AV_X either side (R15 arms out) and AV_Z front / back (torso depth 1); a nest is its Base cylinder (BuildWorld:
	-- radius 2.3) at (Grid.CRADLE_X[i], HALF + CRADLE_Z). The wall layout is the same for every tier (only the art set
	-- changes, Walls.TIERS), so each tier is checked against Walls.layout of each level.
	do
		local AV_X, AV_Z, NEST_R, MIN_GAP = 2, 0.5, 2.3, 0.25
		local A = Grid.ARRIVAL
		local ax0, ax1, az0, az1 = A.X - AV_X, A.X + AV_X, A.Z - AV_Z, A.Z + AV_Z
		local function rectGap(x0, x1, z0, z1) -- gap between the avatar box and a rect (<= 0: they touch / overlap)
			local dx = math.max(x0 - ax1, ax0 - x1, 0)
			local dz = math.max(z0 - az1, az0 - z1, 0)
			if dx == 0 and dz == 0 then
				return -math.min(ax1 - x0, x1 - ax0, az1 - z0, z1 - az0)
			end
			return math.sqrt(dx * dx + dz * dz)
		end
		local nestGap = math.huge
		for _, cx in Grid.CRADLE_X do
			local cz = HALF + Grid.CRADLE_Z
			local px, pz = math.clamp(cx, ax0, ax1), math.clamp(cz, az0, az1)
			nestGap = math.min(nestGap, math.sqrt((cx - px) ^ 2 + (cz - pz) ^ 2) - NEST_R)
		end
		check(`landing: clear of the five nests (gap {string.format("%.2f", nestGap)} >= {MIN_GAP})`, nestGap >= MIN_GAP, nestGap)
		check("landing: on the porch, inside the wall line (between the land edge and the porch's street edge)",
			ax0 > -HALF and ax1 < HALF and az0 > HALF and az1 < FZ, `{ax0} {ax1} {az0} {az1}`)
		for tier = 1, #Walls.TIERS do
			for lv = 1, Land.count(Tuning) do
				local minGap, worst = math.huge, nil
				for _, p in Walls.layout(Land.bounds(lv, Tuning)) do
					local g = rectGap(Walls.footprint(p))
					if g < minGap then
						minGap, worst = g, p.kind
					end
				end
				check(`landing: wall tier {tier} land {lv}: clear of every wall piece (gap {string.format("%.2f", minGap)} to {worst} >= {MIN_GAP})`,
					minGap >= MIN_GAP, minGap)
			end
		end
	end
	-- array and named bounds give the same wall
	local a = Walls.layout({ 0, 7, 0, 7 })
	local b = Walls.layout({ x0 = 0, x1 = 7, z0 = 0, z1 = 7 })
	check("array and named bounds agree", #a == #b and #a > 0)
	return { passed = passed, failed = failed, lines = lines }
end
