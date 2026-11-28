--!nonstrict
-- Free-build pass, worker 08 (docs/FREEBUILD_PASS.md section 2): save shape, Neighbor Likes / goals by distance, item
-- pivots at free poses, rotated slots. Usage: require(FreebuildSpec)(sharedModulesByName) -> { passed, failed, lines }.
-- Run automatically by studio/RunTests.luau (any *Spec in ServerStorage.HAC_Tests). Needs Shared.Footprint, Joy, Wishes,
-- Grid, Land, Tuning, Buildings, Config; Fixtures (ServerScriptService.HAC.Fixtures) for the fixture sections.
-- The OLD cell-map algorithms (Joy.compute and the Wishes adjacency before this pass) are kept HERE as the reference:
--   1. every existing fixture (saves + busy layouts) and 50 seeded random grid layouts: Joy.compute (stars per item and
--      total) and the neighbor / pair / decor goals evaluate exactly as the old code did;
--   2. freebuild_mixed: every pose is the Footprint.write form and passes Footprint.check; Likes / goals by distance;
--   3. Grid pose maths: a legacy r = 0..3 item pivots EXACTLY where the old cellCFrame put it (top-row and turned
--      bottom-row plots); every pose (legacy, free, negative cells) round-trips world -> pose exactly in all six slots and
--      is geometrically identical relative to its plot.
-- The same maths was ported to Python and checked numerically (worker 08 report).

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Footprint = Shared.Footprint
	local Joy = Shared.Joy
	local Wishes = Shared.Wishes
	local Grid = Shared.Grid
	local Land = Shared.Land
	local Tuning = Shared.Tuning
	local Buildings = Shared.Buildings
	local Config = Shared.Config

	local lines: { string } = {}
	local passed, failed = 0, 0
	local function check(name: string, ok: any, reason: any?)
		if ok then
			passed += 1
			table.insert(lines, "PASS " .. name)
		else
			failed += 1
			table.insert(lines, "FAIL " .. name .. (if reason ~= nil then ": " .. tostring(reason) else ""))
		end
	end
	local function run(name: string, fn: () -> ())
		local ok, err = pcall(fn)
		if not ok then
			check(name .. " (raised)", false, err)
		end
	end

	if Footprint == nil or Joy == nil or Grid == nil or type(Grid.poseCFrame) ~= "function" then
		table.insert(lines, "SKIP FreebuildSpec: Shared.Footprint / Joy / Grid (pose helpers) not synced yet")
		return { passed = 0, failed = 0, lines = lines }
	end

	local Fixtures: any = nil
	do
		local ok, res = pcall(function()
			return require(game:GetService("ServerScriptService"):WaitForChild("HAC", 2):WaitForChild("Fixtures", 2) :: any)
		end)
		Fixtures = if ok and type(res) == "table" then res else nil
		if Fixtures == nil then
			table.insert(lines, "NOTE Fixtures not found (ServerScriptService.HAC.Fixtures): fixture sections skipped: " .. tostring(res))
		end
	end

	local seed = 8082026
	local function rand(): number
		seed = (seed * 16807) % 2147483647
		return seed / 2147483647
	end
	local function randInt(lo: number, hi: number): number
		return lo + math.floor(rand() * (hi - lo + 1))
	end

	-- OLD reference algorithms (verbatim logic of Joy.compute / Wishes before the free-build pass) ---------------------
	local DIRS = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } }
	local function isCell(x: any, z: any): boolean
		return type(x) == "number" and type(z) == "number" and x == math.floor(x) and z == math.floor(z)
			and math.abs(x) < 1e6 and math.abs(z) < 1e6
	end
	local function oldJoy(items: { any }): any
		local byCell = {}
		for _, it in items do
			local b = Buildings.byId[it.id]
			if b ~= nil and isCell(it.x, it.z) then
				byCell[Grid.key(it.x, it.z)] = b
			end
		end
		local stars, total = {}, 0
		for i, it in items do
			local s = 0
			local b = Buildings.byId[it.id]
			if b ~= nil and isCell(it.x, it.z) then
				for _, d in DIRS do
					local nb = byCell[Grid.key(it.x + d[1], it.z + d[2])]
					if nb ~= nil and Buildings.likes(b, nb) then
						s += 1
					end
				end
				s = math.min(s, Config.MAX_STARS)
			end
			stars[i] = s
			total += s
		end
		return { total = total, stars = stars }
	end
	local function oldCells(items: { any }): { [string]: string }
		local m = {}
		for _, it in items do
			if Buildings.byId[it.id] ~= nil then
				m[Grid.key(it.x, it.z)] = it.id
			end
		end
		return m
	end
	local function oldNeighbor(items: { any }, bid: string, fam: string): boolean
		local cells = oldCells(items)
		for _, it in items do
			if it.id == bid then
				for _, d in DIRS do
					local nid = cells[Grid.key(it.x + d[1], it.z + d[2])]
					if nid ~= nil then
						local nb = Buildings.byId[nid]
						if nb.family == fam or nb.wildcard then
							return true
						end
					end
				end
			end
		end
		return false
	end
	local function oldPair(items: { any }, a: string, b: string): boolean
		local cells = oldCells(items)
		for _, it in items do
			local ib = Buildings.byId[it.id]
			if ib ~= nil and ib.family == a then
				for _, d in DIRS do
					local nid = cells[Grid.key(it.x + d[1], it.z + d[2])]
					if nid ~= nil and Buildings.byId[nid].family == b then
						return true
					end
				end
			end
		end
		return false
	end
	local function oldDecor(items: { any }, decor: { any }, did: string?, bid: string?): number
		local near = nil
		if bid ~= nil then
			near = {}
			for _, it in items do
				if it.id == bid then
					for _, d in DIRS do
						near[Grid.key(it.x + d[1], it.z + d[2])] = true
					end
				end
			end
		end
		local n = 0
		for _, d in decor do
			if (did == nil or d.id == did) and (near == nil or near[Grid.key(d.x, d.z)] == true) then
				n += 1
			end
		end
		return n
	end

	local FAMS = { "Home", "Green", "Shop" }
	local DECOR_IDS = { "flowerbed", "lamp_post", "bench", "hedge", "path" }

	-- compares Joy + every goal kind on one grid layout; returns nil or a difference description
	local function compareLayout(items: { any }, decor: { any }): string?
		local o, n = oldJoy(items), Joy.compute(items)
		if o.total ~= n.total then
			return `Likes total old {o.total} new {n.total}`
		end
		for i = 1, #items do
			if (o.stars[i] or 0) ~= (n.stars[i] or 0) then
				return `stars of item {i} ({items[i].id}) old {o.stars[i]} new {n.stars[i]}`
			end
		end
		if Wishes == nil then
			return nil
		end
		local view = { items = items, decor = decor, storage = {} }
		local seen = {}
		for _, it in items do
			if Buildings.byId[it.id] ~= nil and not seen[it.id] then
				seen[it.id] = true
				for _, f in FAMS do
					local w = { kind = "neighbor", params = { building = it.id, family = f } }
					if Wishes.isSatisfied(w, view, nil) ~= oldNeighbor(items, it.id, f) then
						return `neighbor goal {it.id}/{f} differs`
					end
				end
				for _, did in DECOR_IDS do
					local want = oldDecor(items, decor, did, it.id)
					for c = 1, 3 do
						local w = { kind = "decor", params = { decor = did, count = c, building = it.id } }
						if Wishes.isSatisfied(w, view, nil) ~= (want >= c) then
							return `decor goal {did} x{c} by {it.id} differs (old count {want})`
						end
					end
				end
			end
		end
		for _, a in FAMS do
			for _, b in FAMS do
				local w = { kind = "pair", params = { family = a, near = b } }
				if Wishes.isSatisfied(w, view, nil) ~= oldPair(items, a, b) then
					return `pair goal {a}/{b} differs`
				end
			end
		end
		local anyDecor = oldDecor(items, decor, nil, nil)
		if Wishes.isSatisfied({ kind = "decor", params = { count = anyDecor } }, view, nil) ~= true
			or (anyDecor < 40 and Wishes.isSatisfied({ kind = "decor", params = { count = anyDecor + 1 } }, view, nil)) then
			return "decor count (no building) differs"
		end
		return nil
	end

	-- 1. old grid cities keep their Neighbor Likes and goals -------------------------------------------------------------
	run("old grid fixtures", function()
		if Fixtures == nil then
			return
		end
		local names = {}
		for name in Fixtures.saves do
			table.insert(names, name)
		end
		table.sort(names)
		local nGrid = 0
		for _, name in names do
			local ok, p = pcall(Fixtures.saves[name], 100000, 3)
			if ok and type(p) == "table" and type(p.plot) == "table" then
				local legacy = true
				for _, list in { p.plot.items or {}, p.plot.decor or {} } do
					for _, it in list do
						if it.cx ~= nil or it.cz ~= nil or it.rot ~= nil then
							legacy = false
						end
					end
				end
				if legacy then
					nGrid += 1
					local diff = compareLayout(p.plot.items or {}, p.plot.decor or {})
					check(`fixture {name}: Likes + goals equal the old cell-map algorithm`, diff == nil, diff)
					local e = Fixtures.EXPECT and Fixtures.EXPECT[name]
					if e and e.joy ~= nil then
						check(`fixture {name}: Neighbor Likes = EXPECT {e.joy}`, Joy.compute(p.plot.items).total == e.joy, Joy.compute(p.plot.items).total)
					end
				end
			else
				check(`fixture {name} builds`, false, p)
			end
		end
		check("fixtures: every legacy save was compared", nGrid >= 16, nGrid)
		for lname, build in Fixtures.layouts do
			local lay = build()
			local diff = compareLayout(lay.items, lay.decor or {})
			check(`busy layout {lname}: Likes + goals equal the old algorithm`, diff == nil, diff)
		end
	end)

	run("50 random grid layouts", function()
		local ids = table.clone(Buildings.order)
		table.insert(ids, "not_a_building")
		table.insert(ids, "flowerbed") -- decor id in the item list: ignored by both
		table.sort(ids)
		local lands = Tuning.LAND
		local firstDiff, nDiff = nil, 0
		for t = 1, 50 do
			local b = lands[(t - 1) % #lands + 1].bounds
			local cells = {}
			for x = b[1], b[2] do
				for z = b[3], b[4] do
					table.insert(cells, { x, z })
				end
			end
			for i = #cells, 2, -1 do -- seeded shuffle: one occupant per cell, like every legal grid save
				local j = randInt(1, i)
				cells[i], cells[j] = cells[j], cells[i]
			end
			local nb = randInt(0, math.min(#cells, 70))
			local nd = randInt(0, math.min(#cells - nb, 25))
			local items, decor = {}, {}
			for k = 1, nb do
				table.insert(items, { id = ids[randInt(1, #ids)], x = cells[k][1], z = cells[k][2], r = randInt(0, 3) })
			end
			for k = nb + 1, nb + nd do
				table.insert(decor, { id = DECOR_IDS[randInt(1, #DECOR_IDS)], x = cells[k][1], z = cells[k][2], r = 0 })
			end
			local diff = compareLayout(items, decor)
			if diff ~= nil then
				nDiff += 1
				firstDiff = firstDiff or `layout {t}: {diff}`
			end
		end
		check("50 seeded random grid layouts (all land levels, decor, unknown ids): Likes + goals == old algorithm", nDiff == 0, firstDiff)
	end)

	run("Joy.neighborLists == Footprint.neighbors", function()
		local ids = table.clone(Buildings.order)
		table.insert(ids, "flowerbed")
		table.insert(ids, "nope")
		local okAll, detail, total = true, nil, 0
		local layouts = {}
		if Fixtures then
			for _, build in Fixtures.saves do
				local okB, p = pcall(build, 100000, 3)
				if okB and type(p) == "table" and type(p.plot) == "table" then
					table.insert(layouts, p.plot.items or {})
				end
			end
		end
		for t = 1, 60 do -- dense random free layouts (overlaps allowed: the neighbour rule does not care), incl. clusters
			local lay = {}
			local spread = if t % 3 == 0 then 2 else 9
			for _ = 1, randInt(0, 60) do
				local it: any = { id = ids[randInt(1, #ids)] }
				if randInt(0, 3) == 0 then
					it.x, it.z, it.r = randInt(-1, spread), randInt(-7, spread), randInt(0, 3)
				else
					Footprint.write(it, randInt(-16, spread * 16) / 16, randInt(-7 * 16, spread * 16) / 16, randInt(0, 23) * 15)
				end
				table.insert(lay, it)
			end
			table.insert(layouts, lay)
		end
		for li, lay in layouts do
			local lists = Joy.neighborLists(lay)
			for i = 1, #lay do
				total += 1
				local want, got = Footprint.neighbors(lay, i), lists[i]
				local same = #want == #got
				for k = 1, #want do
					same = same and want[k] == got[k]
				end
				if not same and okAll then
					okAll = false
					detail = `layout {li} item {i}: want {table.concat(want, ",")} got {table.concat(got, ",")}`
				end
			end
		end
		check(`Joy.neighborLists equals Footprint.neighbors item by item ({#layouts} layouts, {total} items, order included)`, okAll, detail)
	end)

	-- 2. the free-build fixture -------------------------------------------------------------------------------------------
	run("freebuild_mixed", function()
		if Fixtures == nil or Fixtures.saves.freebuild_mixed == nil then
			return
		end
		local p = Fixtures.saves.freebuild_mixed(100000)
		local bounds = Land.bounds(3, Tuning)
		local okWrite, okCheck, okFree, okSnap, bad = true, true, 0, 0, ""
		for _, pair in { { p.plot.items, Fixtures.FREEBUILD_ITEMS, "building" }, { p.plot.decor, Fixtures.FREEBUILD_DECOR, "decor" } } do
			local list, spec, kind = pair[1], pair[2], pair[3]
			for i, it in list do
				local e = spec[i]
				local w = Footprint.write({ id = e[1] }, e[2], e[3], e[4])
				if not (w.x == it.x and w.z == it.z and w.r == it.r and w.cx == it.cx and w.cz == it.cz and w.rot == it.rot) then
					okWrite = false
					bad = `{kind} {i} {e[1]} is not the Footprint.write form`
				end
				local cx, cz, rot = Footprint.pose(it)
				if not (cx == e[2] and cz == e[3] and rot == e[4]) then
					okWrite = false
					bad = `{kind} {i} pose {cx},{cz},{rot}`
				end
				local ok, reason = Footprint.check(p.plot, { cx = cx, cz = cz, rot = rot, id = it.id, kind = kind }, bounds, it)
				if not ok then
					okCheck = false
					bad = `{kind} {i} {it.id}: {reason}`
				end
				if it.cx ~= nil then
					okFree += 1
				else
					okSnap += 1
				end
			end
		end
		check("freebuild_mixed: every entry is the Footprint.write form of its pose", okWrite, bad)
		check("freebuild_mixed: every pose passes Footprint.check on land 3 (no overlap, inside, on the lattice)", okCheck, bad)
		check("freebuild_mixed: mixes free and snapped / old-shaped entries", okFree >= 8 and okSnap >= 4, `{okFree} free {okSnap} snapped`)
		local negative, themes = false, {}
		for _, it in p.plot.items do
			negative = negative or it.z < 0
			themes[Buildings.byId[it.id].theme or "?"] = true
		end
		local nThemes = 0
		for _ in themes do
			nThemes += 1
		end
		check("freebuild_mixed: negative cells and >= 6 themes", negative and nThemes >= 6, nThemes)
		local res = Joy.compute(p.plot.items)
		-- M13 B40 (D5): the oak (8th) is a decoration: it gets no star and gives none to the cottage (9th); was 10
		local want = { 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 0 }
		local same = res.total == 8
		for i, s in want do
			same = same and res.stars[i] == s
		end
		check("freebuild_mixed: Neighbor Likes by distance = 8 (1,1,1,1,0,1,1,0,1,1,0,0)", same and Fixtures.EXPECT.freebuild_mixed.joy == 8, res.total)
		check("freebuild_mixed: 3-4 at exactly 1.125 cells count (edge of the reach)", table.find(Footprint.neighbors(p.plot.items, 3), 4) ~= nil)
		local view = { items = p.plot.items, decor = p.plot.decor, storage = {} }
		check("freebuild_mixed: its neighbor goal (cottage next to a Green) is met", Wishes.isSatisfied(p.wishes.Home.list[1], view, nil))
		check("freebuild_mixed: its decor goal (flowerbed by the bungalow, 1.0625 away) is met", Wishes.isSatisfied(p.wishes.Green.list[1], view, nil))
		local pv = Joy.preview(p.plot.items, 9)
		-- M13 B40 (D5): it still sees the oak (a neighbour by distance) but does not like it (a decoration): 1 star, was 2
		local likedIds = {}
		for _, nb in (pv and pv.neighbors) or {} do
			if nb.likes then
				table.insert(likedIds, nb.id)
			end
		end
		check("Joy.preview: cozy cottage sees oak + bakery, likes only the bakery, radius 1.125", pv ~= nil and pv.stars == 1 and #pv.neighbors == 2
			and #likedIds == 1 and likedIds[1] == "corner_bakery" and pv.radius == 1.125 and pv.neighbors[1].counted)
		check("Joy.preview: nil for decor / unknown", Joy.preview({ { id = "flowerbed", x = 0, z = 0 } }, 1) == nil)
	end)

	-- 3. pose maths: legacy pivots unchanged, slots identical ---------------------------------------------------------------
	local function origins(): { CFrame }
		local out = {}
		for row = 1, 2 do
			for _, colX in Grid.COLUMNS do
				local plotCf = CFrame.new(colX, 0, (if row == 1 then -1 else 1) * Grid.ROW_Z) * CFrame.Angles(0, if row == 1 then 0 else math.pi, 0)
				local floor = plotCf * CFrame.new(0, 0.5, 0) -- BuildWorld: Floor (Y size 1) at pivot * (0, 0.5, 0)
				table.insert(out, floor * CFrame.new(0, 0.5, 0)) -- PlotService / World origin: the Floor's top centre
			end
		end
		return out
	end
	local function sameCf(a: CFrame, b: CFrame): boolean
		local A, B = { a:GetComponents() }, { b:GetComponents() }
		for i = 1, 12 do
			if A[i] ~= B[i] then
				return false
			end
		end
		return true
	end

	run("legacy pivots", function()
		local O = origins()
		local exact, cases, detail = true, 0, nil
		for _, k in { 1, 4 } do -- a top-row plot and a turned bottom-row plot
			local origin = O[k]
			for r = 0, 3 do
				for _, cell in { { 0, 0 }, { 3, 4 }, { 7, 7 }, { -1, -7 }, { 8, -4 } } do
					local item = { id = "cozy_cottage", x = cell[1], z = cell[2], r = r }
					local old = origin * CFrame.new(Grid.cellToLocal(item.x, item.z)) * CFrame.Angles(0, item.r * math.pi / 2, 0)
					local cx, cz, rot = Footprint.pose(item)
					local new = Grid.poseCFrame(origin, cx, cz, rot)
					cases += 1
					if not sameCf(old, new) then
						exact = false
						detail = detail or `slot {k} r {r} cell {cell[1]},{cell[2]}: {old} vs {new}`
					end
				end
			end
		end
		check(`legacy r = 0..3 pivots exactly as the old cellCFrame (top + turned bottom row, {cases} cases)`, exact, detail)
		local ok = true
		for _, cell in { 8, 6 } do
			for _, x in { -1, 0, 5, 8 } do
				ok = ok and Grid.poseToLocalAt(x + 0.5, 3.5, cell) == Grid.cellToLocalAt(x, 3, cell)
			end
		end
		check("poseToLocalAt(x + 0.5, z + 0.5) == cellToLocalAt(x, z) at 8- and 6-stud cells", ok)
		check("poseAngle: multiples of 90 are the old r * pi / 2", Grid.poseAngle(90) == 1 * math.pi / 2 and Grid.poseAngle(270) == 3 * math.pi / 2
			and Grid.poseAngle(0) == 0 and math.abs(Grid.poseAngle(105) - math.rad(105)) < 1e-12)
	end)

	run("rotated slots", function()
		local O = origins()
		local poses = {}
		if Fixtures and Fixtures.saves.freebuild_mixed then
			local p = Fixtures.saves.freebuild_mixed(100000)
			for _, list in { p.plot.items, p.plot.decor } do
				for _, it in list do
					table.insert(poses, { Footprint.pose(it) })
				end
			end
		end
		for _, x in { -1, 0, 7, 8 } do
			for _, z in { -7, -1, 0, 7 } do
				for r = 0, 3 do
					table.insert(poses, { Footprint.pose({ x = x, z = z, r = r }) })
				end
			end
		end
		for _ = 1, 200 do -- random free poses on the largest land
			table.insert(poses, { randInt(-16, 9 * 16) / 16, randInt(-7 * 16, 8 * 16) / 16, randInt(0, 23) * 15 })
		end
		local exact, rel, worst, detail = true, true, 0, nil
		for _, ps in poses do
			local cx, cz, rot = ps[1], ps[2], ps[3]
			local ref: CFrame? = nil
			for k, origin in O do
				local world = Grid.poseCFrame(origin, cx, cz, rot)
				local back = origin:ToObjectSpace(world)
				local qx, qz, qr = Grid.localToPose(back)
				local rx, rz, rr = Grid.localToPose(back, true)
				local dr = math.abs(((rr - rot + 180) % 360) - 180)
				worst = math.max(worst, math.abs(rx - cx), math.abs(rz - cz), dr / 15)
				if not (qx == cx and qz == cz and qr == rot) then
					exact = false
					detail = detail or `slot {k} pose {cx},{cz},{rot} -> {qx},{qz},{qr}`
				end
				if ref == nil then
					ref = back
				elseif (back.Position - (ref :: CFrame).Position).Magnitude > 1e-3 or (back.RightVector - (ref :: CFrame).RightVector).Magnitude > 1e-4 then
					rel = false
					detail = detail or `slot {k} pose {cx},{cz},{rot}: not identical relative to the plot`
				end
			end
		end
		check(`{#poses} poses (legacy, free, negative cells) round-trip world -> pose exactly in all 6 slots`, exact, detail)
		check("every pose is identical relative to its plot in all 6 slots (bottom row turned)", rel, detail)
		check("raw round-trip residual < 0.01 of a lattice step", worst < 0.01 / 16, worst)
		check("poseKey: negative zero shares the key", Grid.poseKey(-0, 1.5) == Grid.poseKey(0, 1.5))
	end)

	return { passed = passed, failed = failed, lines = lines }
end
