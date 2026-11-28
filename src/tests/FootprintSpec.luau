--!strict
-- Pure tests for ReplicatedStorage.HAC.Shared.Footprint (free-build pass, worker 07, docs/FREEBUILD_PASS.md section 2).
-- Usage: require(FootprintSpec)(sharedModulesByName) -> { passed, failed, lines }   (needs Shared.Footprint, Land, Grid,
-- Tuning, Buildings, Joy). Run automatically by studio/RunTests.luau (any *Spec in ServerStorage.HAC_Tests).
-- The SAT / bounds / neighbour maths was also checked numerically against an exact polygon-clipping reference in
-- Python (worker 07 report): 20000 random lattice pairs, 0 disagreements.
-- Randomised checks use a fixed-seed Park-Miller generator, so every run tests the same cases.
-- M15 A2 (worker W1, docs/m15/W1_footprint_rules.md), sections 10 to 13:
--   10. per-decoration sizes: whole eighths of a cell, 1/8 .. 0.95; THE INVARIANT (every new rectangle lies inside the
--       old 0.95 square at the same pose, every id, every 15-degree turn) and what follows from it (whatever fitted or
--       did not overlap with the old squares still does with the new rectangles);
--   11. snap slots: Footprint.snapStep / quantize(.., sx, sz) / quantizeFor / onSnap; the bench beside a path, hedges
--       and fences end to end; saved-pose semantics unchanged;
--   12. the blocker: check()'s third value and Footprint.blockerText;
--   13. Footprint.freeCells == the cell centres Footprint.check accepts (land levels, fixtures, dense random plots);
--   14. Wishes.freeCells: the real count, the old count without bounds, and what it changes for city goals.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Footprint = Shared.Footprint
	local Land = Shared.Land
	local Grid = Shared.Grid
	local Tuning = Shared.Tuning
	local Buildings = Shared.Buildings
	local Joy = Shared.Joy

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

	if Footprint == nil then
		table.insert(lines, "SKIP FootprintSpec: Shared.Footprint not synced yet")
		return { passed = 0, failed = 0, lines = lines }
	end

	-- deterministic generator (Park-Miller; products stay below 2^53)
	local seed = 20261112
	local function rand(): number
		seed = (seed * 16807) % 2147483647
		return seed / 2147483647
	end
	local function randInt(lo: number, hi: number): number
		return lo + math.floor(rand() * (hi - lo + 1))
	end

	local W = 0.95
	local function rect(cx: number, cz: number, rot: number, w: number?, d: number?): any
		return { cx = cx, cz = cz, rot = rot, w = w or W, d = d or W }
	end
	local function isNan(v: any): boolean
		return v ~= v
	end
	local function same(a: { number }, b: { number }): boolean
		if #a ~= #b then
			return false
		end
		for i = 1, #a do
			if a[i] ~= b[i] then
				return false
			end
		end
		return true
	end
	local function setOf(t: { number }): { [number]: boolean }
		local s = {}
		for _, v in t do
			s[v] = true
		end
		return s
	end

	-- 1. lattice and quantize -----------------------------------------------------------------------------------------
	run("lattice", function()
		local S = Footprint.STEP
		check("STEP: snap 1 cell / 90, free 1/16 cell / 15", S.snap.pos == 1 and S.snap.rot == 90 and S.free.pos == 1 / 16 and S.free.rot == 15)
		local a, b, c = Footprint.quantize(3.55, 4.47, 101, "free")
		check("quantize free (3.55, 4.47, 101) -> (3.5625, 4.5, 105)", a == 3.5625 and b == 4.5 and c == 105, `{a},{b},{c}`)
		a, b, c = Footprint.quantize(3.9, -0.2, 130, "snap")
		check("quantize snap (3.9, -0.2, 130) -> cell centre (3.5, -0.5), 90", a == 3.5 and b == -0.5 and c == 90, `{a},{b},{c}`)
		a, b, c = Footprint.quantize(-1.01, -6.97, -15, "free")
		check("quantize free negatives: (-1.01, -6.97, -15) -> (-1, -7, 345)", a == -1 and b == -7 and c == 345, `{a},{b},{c}`)
		a, b = Footprint.quantize(-1.04, -6.95, 0, "free")
		check("quantize free negatives: (-1.04, -6.95) -> (-1.0625, -6.9375)", a == -1.0625 and b == -6.9375, `{a},{b}`)
		a, b, c = Footprint.quantize(0, 0, 358, "free")
		check("quantize free rot 358 -> 0", c == 0, c)
		a, b, c = Footprint.quantize(0, 0, -50, "snap")
		check("quantize snap rot -50 -> 270", c == 270, c)
		check("valid: lattice pose", Footprint.valid(3.5625, 4.5, 105))
		check("valid: negative lattice pose", Footprint.valid(-0.9375, -6.5, 345))
		check("valid: off-lattice centre refused", not Footprint.valid(3.53, 4.5, 0))
		check("valid: rot 7 refused", not Footprint.valid(3.5, 4.5, 7))
		check("valid: rot 360 refused", not Footprint.valid(3.5, 4.5, 360))
		check("valid: rot -15 refused", not Footprint.valid(3.5, 4.5, -15))
		check("valid: rot 15.5 refused", not Footprint.valid(3.5, 4.5, 15.5))
		check("valid: NaN / inf / string refused", not Footprint.valid(0 / 0, 0, 0) and not Footprint.valid(math.huge, 0, 0)
			and not Footprint.valid(0, 0, 0 / 0) and not Footprint.valid("1" :: any, 0, 0) and not Footprint.valid(nil :: any, 0, 0))
		check("isSnapped: cell centre + multiple of 90", Footprint.isSnapped(3.5, -0.5, 270) and not Footprint.isSnapped(3.5625, 4.5, 0)
			and not Footprint.isSnapped(3.5, 4.5, 105))
		local x, z, r = Footprint.legacy(3.5625, 4.5, 105)
		check("legacy(3.5625, 4.5, 105) = (3, 4, 1)", x == 3 and z == 4 and r == 1, `{x},{z},{r}`)
		x, z, r = Footprint.legacy(-0.0625, -6.5, 315)
		check("legacy(-0.0625, -6.5, 315) = (-1, -7, 0)", x == -1 and z == -7 and r == 0, `{x},{z},{r}`)
		x, z, r = Footprint.legacy(0.5, 0.5, 45)
		check("legacy rot 45 rounds half up to r = 1", r == 1, r)
	end)

	-- 2. pose / write / same (saved item form) ---------------------------------------------------------------------------
	run("pose", function()
		local cx, cz, rot = Footprint.pose({ id = "cozy_cottage", x = 3, z = 4, r = 1 })
		check("pose of a legacy item = cell centre, r * 90", cx == 3.5 and cz == 4.5 and rot == 90)
		cx, cz, rot = Footprint.pose({ id = "cozy_cottage", x = -1, z = -7 })
		check("pose of a legacy item without r: rot 0; negative cells", cx == -0.5 and cz == -6.5 and rot == 0)
		cx, cz, rot = Footprint.pose({ id = "cozy_cottage", x = 3, z = 4, r = 1, cx = 3.5625, cz = 4.5, rot = 105 })
		check("pose of a free item = its free fields", cx == 3.5625 and cz == 4.5 and rot == 105)
		cx, cz, rot = Footprint.pose({ id = "cozy_cottage" })
		check("pose of a broken item is NaN (never valid, never matches)", isNan(cx) and isNan(cz) and not Footprint.valid(cx, cz, rot))
		local it = Footprint.write({ id = "a" }, 3.5625, 4.5, 105)
		check("write free: legacy fields + cx / cz / rot", it.x == 3 and it.z == 4 and it.r == 1 and it.cx == 3.5625 and it.cz == 4.5 and it.rot == 105)
		Footprint.write(it, 5.5, 2.5, 180)
		check("write snapped: free fields cleared, legacy = cell", it.x == 5 and it.z == 2 and it.r == 2 and it.cx == nil and it.cz == nil and it.rot == nil)
		local n = 0
		for _ in it do
			n += 1
		end
		check("write snapped: exactly {id, x, z, r} (old save shape)", n == 4, n)
		check("same: legacy item matches its cell centre", Footprint.same({ x = 3, z = 4 }, 3.5, 4.5))
		check("same: exact only (1/16 off does not match)", not Footprint.same({ x = 3, z = 4 }, 3.5625, 4.5))
		check("same: free item matches its free centre, not its cell centre", Footprint.same(Footprint.write({}, 3.5625, 4.5, 15), 3.5625, 4.5)
			and not Footprint.same(Footprint.write({}, 3.5625, 4.5, 15), 3.5, 4.5))
	end)

	-- 3. sizes ----------------------------------------------------------------------------------------------------------
	run("size", function()
		local w, d = Footprint.size("cozy_cottage", "building")
		check("size: building 0.95 x 0.95", w == 0.95 and d == 0.95)
		w, d = Footprint.size("not_a_building", "building")
		check("size: unknown building id -> default", w == 0.95 and d == 0.95)
		w, d = Footprint.size("hedge", "decor")
		local w2, d2 = Footprint.size("hedge")
		check("size: decor from Decor / defaults (kind inferred for a decor id)", w > 0 and d > 0 and w == w2 and d == d2)
		-- M15: a decoration has its own rectangle (Decor.byId[id].size), never above the old square
		check("size: a hedge is smaller than a cell and not above 0.95 on either side", w <= 0.95 and d <= 0.95 and d < w, `{w} x {d}`)
		w, d = Footprint.size("path", "decor")
		check("size: the path keeps the full square 0.95 x 0.95", w == 0.95 and d == 0.95, `{w} x {d}`)
		w, d = Footprint.size("statue_of_tomorrow", "decor")
		check("size: a decor id the catalogue does not know -> 0.95 x 0.95", w == 0.95 and d == 0.95, `{w} x {d}`)
		local rr = Footprint.rect({ id = "cozy_cottage", x = 1, z = 2, r = 3 }, "building")
		check("rect: pose + size", rr.cx == 1.5 and rr.cz == 2.5 and rr.rot == 270 and rr.w == 0.95 and rr.d == 0.95)
	end)

	-- 4. corners --------------------------------------------------------------------------------------------------------
	run("corners", function()
		local c = Footprint.corners(0.5, 0.5, 0, 1, 1)
		check("corners rot 0: the unit cell, order (-,-) (+,-) (+,+) (-,+)", #c == 4 and c[1].x == 0 and c[1].z == 0 and c[2].x == 1 and c[2].z == 0
			and c[3].x == 1 and c[3].z == 1 and c[4].x == 0 and c[4].z == 1 and c[1][1] == c[1].x and c[1][2] == c[1].z)
		c = Footprint.corners(0, 0, 90, 2, 1)
		local minX, maxX, minZ, maxZ = math.huge, -math.huge, math.huge, -math.huge
		for _, p in c do
			minX, maxX = math.min(minX, p.x), math.max(maxX, p.x)
			minZ, maxZ = math.min(minZ, p.z), math.max(maxZ, p.z)
		end
		check("corners rot 90: a 2 x 1 rect becomes 1 x 2 (exact)", minX == -0.5 and maxX == 0.5 and minZ == -1 and maxZ == 1, `{minX},{maxX},{minZ},{maxZ}`)
		-- render sense: CFrame.Angles(0, rot, 0) turns local +X to (cos, -sin)
		check("corners rot 90: local +X end lies at -z (CFrame.Angles sense)", c[2].z == -1 and c[3].z == -1)
		c = Footprint.corners(0, 0, 45, 1, 1)
		local h = math.sqrt(0.5)
		local far = 0
		for _, p in c do
			far = math.max(far, math.abs(p.x), math.abs(p.z))
		end
		check("corners rot 45: a unit square reaches sqrt(0.5) on the axes", math.abs(far - h) < 1e-9, far)
	end)

	-- 5. SAT overlaps ----------------------------------------------------------------------------------------------------
	run("overlaps", function()
		local O = Footprint.overlaps
		check("same centre overlaps", O(rect(3.5, 4.5, 0), rect(3.5, 4.5, 0)))
		check("adjacent cells (0.05 gap) do not overlap", not O(rect(3.5, 4.5, 0), rect(4.5, 4.5, 0)) and not O(rect(3.5, 4.5, 90), rect(3.5, 5.5, 270)))
		check("diagonal cells do not overlap", not O(rect(3.5, 4.5, 0), rect(4.5, 5.5, 0)))
		check("touching 1 x 1 squares do NOT overlap", not O(rect(0.5, 0.5, 0, 1, 1), rect(1.5, 0.5, 0, 1, 1)))
		check("touching on z, both turned 90 / 270, do NOT overlap", not O(rect(0.5, 0.5, 90, 1, 1), rect(0.5, 1.5, 270, 1, 1)))
		check("tiny overlap 1/1024 overlaps", O(rect(0.5, 0.5, 0, 1, 1), rect(1.5 - 1 / 1024, 0.5, 0, 1, 1)))
		check("overlap below EPS (5e-5) is touching", not O(rect(0.5, 0.5, 0, 1, 1), rect(1.49995, 0.5, 0, 1, 1)))
		local h = W * math.sqrt(2) / 2 -- a 0.95 square turned 45 reaches this far on the axes
		check("rotated 45 vs square: just touching (corner on edge) does not overlap", not O(rect(0, 0, 45), rect(h + W / 2, 0, 0)))
		check("rotated 45 vs square: 0.001 closer overlaps", O(rect(0, 0, 45), rect(h + W / 2 - 0.001, 0, 0)))
		check("rotated 45 next to a grid neighbour overlaps (turning costs room)", O(rect(0.5, 0.5, 45), rect(1.5, 0.5, 0)))
		check("rotated 45 diamonds on a diagonal: corner gap separates them", not O(rect(0, 0, 45), rect(1, 1, 45)))
		check("two 45 squares on the same row, 1 apart, overlap", O(rect(0, 0, 45), rect(1, 0, 45)))
		check("long thin rect turned 90 reaches across", O(rect(0, 0, 90, 2, 0.5), rect(0, 0.9, 0, 0.5, 0.5)) and not O(rect(0, 0, 0, 2, 0.5), rect(0, 0.6, 0, 0.5, 0.5)))
		check("array rect form accepted", O({ 3.5, 4.5, 0, 0.95, 0.95 }, { 3.5, 4.5, 15, 0.95, 0.95 }))
		check("bad rect never overlaps", not O(rect(0 / 0, 0, 0), rect(0, 0, 0)) and not O(rect(0, 0, 0, 0, 1), rect(0, 0, 0)))
	end)

	-- 6. bounds: every land level, negative cells -------------------------------------------------------------------------
	run("bounds", function()
		local levels = Land.levels(Tuning)
		local max = Land.maxBounds(Tuning)
		check("land levels present", #levels >= 1, #levels)
		for _, l in levels do
			local b = l.bounds
			local tag = `level {l.level} ({b.x0},{b.x1},{b.z0},{b.z1})`
			local ok = true
			for _, cell in { { b.x0, b.z0 }, { b.x1, b.z0 }, { b.x0, b.z1 }, { b.x1, b.z1 } } do
				ok = ok and Footprint.insideBounds(rect(cell[1] + 0.5, cell[2] + 0.5, 0), b) and Footprint.insideBounds(rect(cell[1] + 0.5, cell[2] + 0.5, 90), b)
			end
			check(tag .. ": the four corner cells are inside", ok)
			check(tag .. ": one cell past each edge is outside", not Footprint.insideBounds(rect(b.x0 - 0.5, b.z0 + 0.5, 0), b)
				and not Footprint.insideBounds(rect(b.x1 + 1.5, b.z0 + 0.5, 0), b) and not Footprint.insideBounds(rect(b.x0 + 0.5, b.z0 - 0.5, 0), b)
				and not Footprint.insideBounds(rect(b.x0 + 0.5, b.z1 + 1.5, 0), b))
			check(tag .. ": a 1 x 1 rect flush with the corner is inside (edge touching allowed)",
				Footprint.insideBounds(rect(b.x0 + 0.5, b.z0 + 0.5, 0, 1, 1), b) and Footprint.insideBounds(rect(b.x1 + 0.5, b.z1 + 0.5, 0, 1, 1), b))
			check(tag .. ": a 1/16 nudge past the edge is outside", not Footprint.insideBounds(rect(b.x0 + 0.5 - 1 / 16, b.z0 + 0.5, 0, 1, 1), b))
			check(tag .. ": turned 45 in a corner cell sticks out", not Footprint.insideBounds(rect(b.x0 + 0.5, b.z0 + 0.5, 45), b))
			-- check() reasons at this level
			local plot = { items = {}, decor = {} }
			check(tag .. ": check ok in the corner cell", (Footprint.check(plot, rect(b.x0 + 0.5, b.z0 + 0.5, 0), b, nil, max)))
			local inMaxNotHere: any = nil
			for _, c in { { b.x0 - 0.5, b.z0 + 0.5 }, { b.x1 + 1.5, b.z0 + 0.5 }, { b.x0 + 0.5, b.z0 - 0.5 } } do
				if Footprint.insideBounds(rect(c[1], c[2], 0), max) then
					inMaxNotHere = c
					break
				end
			end
			if inMaxNotHere then
				local okk, why = Footprint.check(plot, rect(inMaxNotHere[1], inMaxNotHere[2], 0), b, nil, max)
				check(tag .. ": next to the bought land, inside the plot -> locked_land", not okk and why == "locked_land", why)
			else
				check(tag .. ": (top level) everything around is off the plot", l.level == #levels)
			end
			local okk, why = Footprint.check(plot, rect(max.x1 + 1.5, b.z0 + 0.5, 0), b, nil, max)
			check(tag .. ": past the plot's maximum land -> outside_plot", not okk and why == "outside_plot", why)
		end
		local top = levels[#levels].bounds
		check("negative cells: the far corner of the top level is inside", Footprint.insideBounds(rect(top.x0 + 0.5, top.z0 + 0.5, 0), top))
		check("negative cells: (-0.5, -0.5) needs x0 <= -1 and z0 <= -1", Footprint.insideBounds(rect(-0.5, -0.5, 0), top) == (top.x0 <= -1 and top.z0 <= -1))
		check("bounds: array shape {x0, x1, z0, z1} accepted", Footprint.insideBounds(rect(0.5, 0.5, 0), { 0, 7, 0, 7 }))
		check("bounds: bad bounds -> false (never everything)", not Footprint.insideBounds(rect(0.5, 0.5, 0), nil) and not Footprint.insideBounds(rect(0.5, 0.5, 0), { 0, 7 }))
		local ok1 = Footprint.check({ items = {}, decor = {} }, rect(0.5, 0.5, 0), levels[1].bounds)
		check("check: maxBounds defaults to Land.maxBounds()", ok1 == true)
		local okx, whyx = Footprint.check({ items = {}, decor = {} }, rect(max.x1 + 1.5, 0.5, 0), levels[1].bounds)
		check("check: default maxBounds still gives outside_plot", not okx and whyx == "outside_plot", whyx)
	end)

	-- 7. check priority, ignore, decor ------------------------------------------------------------------------------------
	run("check", function()
		local b1 = Land.bounds(1, Tuning)
		local max = Land.maxBounds(Tuning)
		local plot = { items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 } }, decor = { { id = "hedge", x = 5, z = 5, r = 0 } } }
		local function why(c: any): string?
			local ok, reason = Footprint.check(plot, c, b1, nil, max)
			return if ok then "ok" else reason
		end
		check("priority: bad_pose before outside_plot", why(rect(max.x1 + 9.53, 4.5, 0)) == "bad_pose")
		check("priority: bad_pose for rot 7", why(rect(3.5, 4.5, 7)) == "bad_pose")
		check("priority: outside_plot before locked_land / overlap", why(rect(max.x1 + 1.5, 4.5, 0)) == "outside_plot")
		check("priority: locked_land before overlap", why(rect(b1.x1 + 1.5, 4.5, 0)) == "locked_land")
		check("overlap with a building", why(rect(3.5625, 4.5, 0)) == "overlap")
		check("overlap with decor (decision: nothing overlaps anything)", why(rect(5.5, 5.5, 0)) == "overlap")
		check("the next cell over is fine", why(rect(4.5, 4.5, 0)) == "ok" and why(rect(5.5, 4.5, 0)) == "ok")
		check("candidate without w / d uses size(id, kind)", why({ cx = 3.5, cz = 4.5, rot = 0, id = "oak_tree", kind = "building" }) == "overlap"
			and why({ cx = 4.5, cz = 4.5, id = "oak_tree", kind = "building" }) == "ok")
		local okI = Footprint.check(plot, rect(3.5625, 4.5, 15), b1, plot.items[1], max)
		check("ignore: the moved item does not block itself", okI == true)
		local okL = Footprint.check(plot, rect(4.5, 4.5, 45), b1, nil, max)
		check("a turned 45 rect next to a building overlaps it", okL == false)
		check("a broken saved item is skipped", (Footprint.check({ items = { { id = "x" } }, decor = {} }, rect(0.5, 0.5, 0), b1, nil, max)))
	end)

	-- 8. neighbours ------------------------------------------------------------------------------------------------------
	run("neighbors", function()
		local max = Land.maxBounds(Tuning)
		local ids = { "cozy_cottage", "oak_tree", "corner_bakery", "fruit_stand" }
		-- a FULL grid over the whole plot: neighbours must equal the old orthogonal adjacency (Grid.neighbours)
		local items = {}
		local index: { [string]: number } = {}
		for _, c in Grid.cellsIn(max) do
			table.insert(items, { id = ids[(#items % #ids) + 1], x = c.x, z = c.z, r = 0 })
			index[Grid.key(c.x, c.z)] = #items
		end
		local allSame, detail = true, ""
		for i, it in items do
			local want = {}
			for _, n in Grid.neighbours(it.x, it.z, max) do
				table.insert(want, index[Grid.key(n.x, n.z)])
			end
			local got = Footprint.neighbors(items, i)
			local gs, ws = setOf(got), setOf(want)
			local eq = #got == #want
			for _, v in want do
				eq = eq and gs[v] == true
			end
			for _, v in got do
				eq = eq and ws[v] == true
			end
			if not eq and allSame then
				allSame = false
				detail = `cell {it.x},{it.z}: got {#got} want {#want}`
			end
		end
		check(`full grid ({#items} cells, negative included): neighbours == orthogonal adjacency`, allSame, detail)
		-- Neighbor Likes on random grid layouts: a Footprint-based count equals Joy.compute (old cities keep their scores)
		local joyOk, jd = true, ""
		for t = 1, 20 do
			local lay = {}
			local used: { [string]: boolean } = {}
			local n = randInt(4, 40)
			for _ = 1, n do
				local x, z = randInt(max.x0, max.x1), randInt(max.z0, max.z1)
				if not used[Grid.key(x, z)] then
					used[Grid.key(x, z)] = true
					local all = Buildings.order
					table.insert(lay, { id = all[randInt(1, #all)], x = x, z = z, r = randInt(0, 3) })
				end
			end
			local total = 0
			for i, it in lay do
				local s = 0
				local b = Buildings.byId[it.id]
				for _, j in Footprint.neighbors(lay, i) do
					if Buildings.likes(b, Buildings.byId[lay[j].id]) then
						s += 1
					end
				end
				total += math.min(s, Shared.Config.MAX_STARS)
			end
			local jt = Joy.compute(lay).total
			if total ~= jt and joyOk then
				joyOk = false
				jd = `layout {t}: footprint {total} vs Joy {jt}`
			end
		end
		check("20 random grid layouts: Footprint-neighbour Likes == Joy.compute", joyOk, jd)
		local L = { { id = "cozy_cottage", cx = 0, cz = 0 }, { id = "cozy_cottage", cx = 1.125, cz = 0 }, { id = "cozy_cottage", cx = 0, cz = 1.1875 } }
		check("distance exactly 1.125 counts, 1.1875 does not", same(Footprint.neighbors(L, 1), { 2 }))
		local T = {
			{ id = "cozy_cottage", cx = 0, cz = 0 }, { id = "oak_tree", cx = 0, cz = 1 }, { id = "oak_tree", cx = 1, cz = 0 },
			{ id = "oak_tree", cx = -1, cz = 0 }, { id = "oak_tree", cx = 0, cz = -1 }, { id = "oak_tree", cx = 0.5, cz = 0.5 },
		}
		local got = Footprint.neighbors(T, 1)
		check("nearest first, ties by cx then cz, max 4", same(got, { 6, 4, 5, 2 }), table.concat(got, ","))
		local U = { { id = "cozy_cottage", x = 0, z = 0 }, { id = "flowerbed", x = 1, z = 0 }, { id = "nope", x = 0, z = 1 }, { id = "oak_tree", x = -1, z = 0 } }
		check("only buildings are neighbours (decor / unknown ids skipped)", same(Footprint.neighbors(U, 1), { 4 }))
		check("a non-building has no neighbours", #Footprint.neighbors(U, 2) == 0 and #Footprint.neighbors(U, 3) == 0)
		local V = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 3, z = 4, r = 0, cx = 4.5625, cz = 4.5, rot = 30 } }
		check("legacy item pose meets a free item (distance 1.0625)", same(Footprint.neighbors(V, 1), { 2 }) and same(Footprint.neighbors(V, 2), { 1 }))
	end)

	-- 9. seeded property checks -----------------------------------------------------------------------------------------
	run("properties", function()
		local N = 300
		local function randPose(): (number, number, number)
			return randInt(-40, 160) / 16, randInt(-120, 130) / 16, randInt(0, 23) * 15
		end
		local function randSize(): number
			local s = { 0.95, 0.5, 1, 0.3, 0.75 }
			return s[randInt(1, #s)]
		end
		local function randRect(): any
			local cx, cz, rot = randPose()
			return rect(cx, cz, rot, randSize(), randSize())
		end
		local P = {} -- [name] = ok
		local order = {}
		local function prop(name: string, ok: boolean)
			if P[name] == nil then
				P[name] = true
				table.insert(order, name)
			end
			P[name] = P[name] and ok
		end
		for i = 1, N do
			local x, z, r = rand() * 20 - 5, rand() * 20 - 12, rand() * 900 - 450
			local fx, fz, fr = Footprint.quantize(x, z, r, "free")
			local sx, sz, sr = Footprint.quantize(x, z, r, "snap")
			prop("P1 quantize (free and snap) always gives a valid pose", Footprint.valid(fx, fz, fr) and Footprint.valid(sx, sz, sr))
			local fx2, fz2, fr2 = Footprint.quantize(fx, fz, fr, "free")
			local sx2, sz2, sr2 = Footprint.quantize(sx, sz, sr, "snap")
			prop("P2 quantize is idempotent", fx2 == fx and fz2 == fz and fr2 == fr and sx2 == sx and sz2 == sz and sr2 == sr)
			prop("P3 snap gives a snapped pose in the cell holding the point", Footprint.isSnapped(sx, sz, sr) and sx == math.floor(x) + 0.5 and sz == math.floor(z) + 0.5)
			prop("P4 free quantize moves at most half a step", math.abs(fx - x) <= 1 / 32 + 1e-12 and math.abs(fz - z) <= 1 / 32 + 1e-12)
			local a, b = randRect(), randRect()
			if i % 2 == 0 then
				-- every other pair is a close one (so the near-contact properties below are exercised)
				b.cx, b.cz = a.cx + randInt(-20, 20) / 16, a.cz + randInt(-20, 20) / 16
			end
			local ab = Footprint.overlaps(a, b)
			prop("P5 overlaps is symmetric", ab == Footprint.overlaps(b, a))
			local k, m = randInt(-5, 5), randInt(-5, 5)
			prop("P6 overlaps is invariant under whole-cell translation", ab == Footprint.overlaps(rect(a.cx + k, a.cz + m, a.rot, a.w, a.d), rect(b.cx + k, b.cz + m, b.rot, b.w, b.d)))
			prop("P7 a rect always overlaps itself", Footprint.overlaps(a, a))
			local dist = math.sqrt((a.cx - b.cx) ^ 2 + (a.cz - b.cz) ^ 2)
			local outer = math.sqrt(a.w * a.w + a.d * a.d) / 2 + math.sqrt(b.w * b.w + b.d * b.d) / 2
			local inner = math.min(a.w, a.d) / 2 + math.min(b.w, b.d) / 2
			if dist >= outer then
				prop("P8 circumscribed circles apart -> never overlap", not ab)
			end
			if dist < inner - 1e-3 then
				prop("P9 inscribed circles overlapping -> always overlap", ab)
			end
			-- a corner of b strictly inside a (by 1e-3 in a's frame) -> overlap
			local cs = math.cos(math.rad(a.rot))
			local sn = math.sin(math.rad(a.rot))
			local cornerIn = false
			for _, c in Footprint.corners(b.cx, b.cz, b.rot, b.w, b.d) do
				local dx, dz = c.x - a.cx, c.z - a.cz
				local u = dx * cs - dz * sn -- along a's local X (cos, -sin)
				local v = dx * sn + dz * cs -- along a's local Z (sin, cos)
				if math.abs(u) < a.w / 2 - 1e-3 and math.abs(v) < a.d / 2 - 1e-3 then
					cornerIn = true
				end
			end
			if cornerIn then
				prop("P10 a corner deep inside the other rect -> overlap", ab)
			end
			local px, pz, pr = randPose()
			local item = Footprint.write({ id = "cozy_cottage" }, px, pz, pr)
			local qx, qz, qr = Footprint.pose(item)
			prop("P11 write -> pose round trip; legacy fields consistent", qx == px and qz == pz and qr == pr and item.x == math.floor(px)
				and item.z == math.floor(pz) and item.r == math.floor(pr / 90 + 0.5) % 4 and (item.cx == nil) == Footprint.isSnapped(px, pz, pr))
			local bb = Land.maxBounds(Tuning)
			if Footprint.insideBounds(rect(px, pz, pr), bb) then
				prop("P12 inside bounds -> centre inside bounds", px >= bb.x0 and px <= bb.x1 + 1 and pz >= bb.z0 and pz <= bb.z1 + 1)
			end
		end
		-- P13: filling a plot through check() never produces two overlapping items or anything off the bought land
		local b3 = Land.bounds(math.min(3, Land.count(Tuning)), Tuning)
		local max = Land.maxBounds(Tuning)
		local plot = { items = {}, decor = {} }
		for i = 1, 400 do
			local cx, cz, rot = randInt(b3.x0 * 16, (b3.x1 + 1) * 16) / 16, randInt(b3.z0 * 16, (b3.z1 + 1) * 16) / 16, randInt(0, 23) * 15
			local kind = if i % 4 == 0 then "decor" else "building"
			local id = if kind == "decor" then "hedge" else "cozy_cottage"
			if Footprint.check(plot, { cx = cx, cz = cz, rot = rot, id = id, kind = kind }, b3, nil, max) then
				local list = if kind == "decor" then plot.decor else plot.items
				table.insert(list, Footprint.write({ id = id }, cx, cz, rot))
			end
		end
		local all = {}
		for _, it in plot.items do
			table.insert(all, Footprint.rect(it, "building"))
		end
		for _, d in plot.decor do
			table.insert(all, Footprint.rect(d, "decor"))
		end
		local clean, inside = true, true
		for i = 1, #all do
			inside = inside and Footprint.insideBounds(all[i], b3)
			for j = i + 1, #all do
				clean = clean and not Footprint.overlaps(all[i], all[j])
			end
		end
		prop("P13 a plot filled through check() has no overlaps", clean and #all > 10)
		prop("P14 ... and everything on it lies on the bought land", inside)
		-- P15: neighbours are deterministic, within 1.125, sorted, at most 4; a skipped close building means the list is full
		local ok15 = true
		for i = 1, #plot.items do
			local n1 = Footprint.neighbors(plot.items, i)
			local n2 = Footprint.neighbors(plot.items, i)
			ok15 = ok15 and same(n1, n2) and #n1 <= 4
			local mx, mz = Footprint.pose(plot.items[i])
			local last = -1
			local inList = setOf(n1)
			for _, j in n1 do
				local x, z = Footprint.pose(plot.items[j])
				local d2 = (x - mx) ^ 2 + (z - mz) ^ 2
				ok15 = ok15 and d2 <= 1.125 * 1.125 and d2 >= last and j ~= i
				last = d2
			end
			for j, it in plot.items do
				local x, z = Footprint.pose(it)
				if j ~= i and not inList[j] and (x - mx) ^ 2 + (z - mz) ^ 2 <= 1.125 * 1.125 then
					ok15 = ok15 and #n1 == 4
				end
			end
		end
		prop("P15 neighbours: deterministic, sorted, <= 1.125, at most 4, none skipped below the cap", ok15)
		for _, name in order do
			check(name, P[name])
		end
		check("at least 12 property checks ran", #order >= 12, #order)
	end)


	-- M15 helpers -----------------------------------------------------------------------------------------------------
	local Decor = Shared.Decor
	local Roads = Shared.Roads
	local OLD = 0.95
	-- one representative decor id per distinct footprint size (plus the reverse lookup for messages)
	local sizeIds: { string } = {}
	do
		local seen: { [string]: boolean } = {}
		for _, id in (Decor and Decor.order) or {} do
			local w, d = Footprint.size(id, "decor")
			local k = `{w}x{d}`
			if not seen[k] then
				seen[k] = true
				table.insert(sizeIds, id)
			end
		end
	end

	-- 10. per-decoration sizes and the invariant ------------------------------------------------------------------------
	run("m15 sizes", function()
		check("m15: Shared.Decor loaded and has sizes to test", Decor ~= nil and #sizeIds >= 2, #sizeIds)
		local shapeOk, shapeBad = true, ""
		for _, id in Decor.order do
			local w, d = Footprint.size(id, "decor")
			for _, v in { w, d } do
				local eighths = v * 8
				local whole = eighths == math.floor(eighths)
				if not (v >= 1 / 8 and v <= OLD and (whole or v == OLD)) and shapeOk then
					shapeOk, shapeBad = false, `{id}: {w} x {d}`
				end
			end
		end
		check(`m15 every decoration side is a whole eighth of a cell (a whole stud) from 1/8 up, or 0.95, never more ({#Decor.order} ids)`, shapeOk, shapeBad)
		local bw, bd = Footprint.size("cozy_cottage", "building")
		check("m15 buildings keep 0.95 x 0.95", bw == OLD and bd == OLD)

		-- THE INVARIANT: at the same pose every corner of the new rectangle lies inside the old square (measured in the
		-- square's own frame, so it holds for every turn), for every id and every 15-degree step
		local inside, worst, n = true, "", 0
		for _, id in Decor.order do
			local w, d = Footprint.size(id, "decor")
			for step = 0, 23 do
				local rot = step * 15
				local cx, cz = randInt(-80, 200) / 16, randInt(-200, 130) / 16
				local cs, sn = math.cos(math.rad(rot)), math.sin(math.rad(rot))
				for _, c in Footprint.corners(cx, cz, rot, w, d) do
					local dx, dz = c.x - cx, c.z - cz
					local u = dx * cs - dz * sn
					local v = dx * sn + dz * cs
					n += 1
					if (math.abs(u) > OLD / 2 + 1e-9 or math.abs(v) > OLD / 2 + 1e-9) and inside then
						inside, worst = false, `{id} rot {rot}: corner ({u}, {v})`
					end
				end
			end
		end
		check(`m15 INVARIANT: every new rectangle lies inside the old 0.95 square at the same pose ({n} corners, every id, every 15 degrees)`, inside, worst)

		-- what follows: no overlap before -> no overlap now; inside the land before -> inside now (seeded pairs, half of
		-- them close together so the contact cases are exercised)
		local b = Land.bounds(2, Tuning)
		local okPairs, pairs, apart, badPair = true, 0, 0, ""
		local okIn, wasIn = true, 0
		for i = 1, 1500 do
			local idA, idB = sizeIds[randInt(1, #sizeIds)], sizeIds[randInt(1, #sizeIds)]
			local aw, ad = Footprint.size(idA, "decor")
			local bw2, bd2 = Footprint.size(idB, "decor")
			local ax, az, ar = randInt(b.x0 * 16, (b.x1 + 1) * 16) / 16, randInt(b.z0 * 16, (b.z1 + 1) * 16) / 16, randInt(0, 23) * 15
			local bx, bz, br = ax + randInt(-24, 24) / 16, az + randInt(-24, 24) / 16, randInt(0, 23) * 15
			if i % 3 == 0 then
				bw2, bd2 = OLD, OLD -- against a building
			end
			pairs += 1
			local oldHit = Footprint.overlaps(rect(ax, az, ar), rect(bx, bz, br))
			local newHit = Footprint.overlaps(rect(ax, az, ar, aw, ad), rect(bx, bz, br, bw2, bd2))
			if not oldHit then
				apart += 1
			end
			if newHit and not oldHit and okPairs then
				okPairs, badPair = false, `{idA} ({ax},{az},{ar}) vs {idB} ({bx},{bz},{br})`
			end
			if Footprint.insideBounds(rect(ax, az, ar), b) then
				wasIn += 1
				okIn = okIn and Footprint.insideBounds(rect(ax, az, ar, aw, ad), b)
			end
		end
		check(`m15 two things that did not overlap as 0.95 squares never overlap with their own sizes ({pairs} pairs, {apart} apart before)`, okPairs and apart > 100, badPair)
		check(`m15 a pose that was on the land as a 0.95 square still is with its own size ({wasIn} poses)`, okIn and wasIn > 100)
	end)

	-- 11. snap slots ----------------------------------------------------------------------------------------------------
	run("m15 snap", function()
		local function step(id: string, kind: string, rot: number?): string
			local sx, sz = Footprint.snapStep(id, kind, rot)
			return `{sx},{sz}`
		end
		check("m15 snapStep: a building snaps to the cell", step("cozy_cottage", "building") == "1,1" and step("cozy_cottage", "building", 90) == "1,1")
		check("m15 snapStep: the path snaps to the cell", step("path", "decor") == "1,1")
		check("m15 snapStep: an unknown id snaps to the cell", step("statue_of_tomorrow", "decor") == "1,1")
		-- every decoration: per axis the smallest slot that holds its side; a quarter turn swaps the two
		local slotsOk, slotsBad = true, ""
		for _, id in Decor.order do
			local w, d = Footprint.size(id, "decor")
			local sx, sz = Footprint.snapStep(id, "decor", 0)
			local tx, tz = Footprint.snapStep(id, "decor", 90)
			local ux, uz = Footprint.snapStep(id, "decor", 180)
			local vx, vz = Footprint.snapStep(id, "decor", 270)
			local function isSlot(v: number): boolean
				return v == 1 or v == 0.5 or v == 0.25 or v == 0.125
			end
			local good = isSlot(sx) and isSlot(sz) and sx >= w - 1e-9 and sz >= d - 1e-9 and (sx == 0.125 or sx / 2 < w) and (sz == 0.125 or sz / 2 < d)
				and tx == sz and tz == sx and ux == sx and uz == sz and vx == sz and vz == sx
			if w > 0.5 then
				good = good and sx == 1
			end
			if not good and slotsOk then
				slotsOk, slotsBad = false, `{id} {w} x {d}: slots {sx}, {sz} / turned {tx}, {tz}`
			end
		end
		check("m15 snapStep: every decoration gets the smallest slot that holds each side; a quarter turn swaps them", slotsOk, slotsBad)

		-- quantize without slots is exactly the old result (cell centre); with slots: the middle of the slot under the point
		local a, b, c = Footprint.quantize(3.9, -0.2, 130, "snap", 1, 1)
		check("m15 quantize snap with slots 1, 1 == the old cell centre", a == 3.5 and b == -0.5 and c == 90, `{a},{b},{c}`)
		a, b, c = Footprint.quantize(3.9, -0.2, 130, "snap", 0.5, 0.25)
		check("m15 quantize snap slots 1/2, 1/4: (3.9, -0.2) -> (3.75, -0.125)", a == 3.75 and b == -0.125 and c == 90, `{a},{b},{c}`)
		a, b = Footprint.quantize(3.9, -0.2, 0, "snap", 0.125, 0.125)
		check("m15 quantize snap slots 1/8, 1/8: (3.9, -0.2) -> (3.9375, -0.1875)", a == 3.9375 and b == -0.1875, `{a},{b}`)
		a, b = Footprint.quantize(3.9, -0.2, 0, "snap", 0.3, 7)
		check("m15 quantize snap: a slot that is not 1, 1/2, 1/4, 1/8 counts as the cell", a == 3.5 and b == -0.5, `{a},{b}`)
		a, b, c = Footprint.quantize(3.55, 4.47, 101, "free", 0.25, 0.25)
		check("m15 quantize free ignores slots", a == 3.5625 and b == 4.5 and c == 105, `{a},{b},{c}`)

		-- properties over every size, the four snapped turns and random points (negative cells included)
		local P: { [string]: boolean } = {}
		local order: { string } = {}
		local function prop(name: string, ok: boolean)
			if P[name] == nil then
				P[name] = true
				table.insert(order, name)
			end
			P[name] = P[name] and ok
		end
		local cases = 0
		for _, id in sizeIds do
			local w, d = Footprint.size(id, "decor")
			for q = 0, 3 do
				for _ = 1, 40 do
					cases += 1
					local x, z = rand() * 20 - 6, rand() * 22 - 14
					local rawRot = q * 90 + (rand() * 80 - 40)
					local qx, qz, qr = Footprint.quantizeFor(id, "decor", x, z, rawRot, "snap")
					local sx, sz = Footprint.snapStep(id, "decor", qr)
					prop("S1 a snapped pose is a valid saved pose (1/16 lattice, turn a multiple of 90)", Footprint.valid(qx, qz, qr) and qr % 90 == 0 and qr == (q * 90) % 360)
					prop("S2 it is the middle of the slot that holds the point", qx == math.floor(x / sx) * sx + sx / 2 and qz == math.floor(z / sz) * sz + sz / 2
						and math.abs(qx - x) <= sx / 2 and math.abs(qz - z) <= sz / 2)
					local rx, rz, rr = Footprint.quantizeFor(id, "decor", qx, qz, qr, "snap")
					prop("S3 quantizeFor is idempotent", rx == qx and rz == qz and rr == qr)
					prop("S4 onSnap agrees", Footprint.onSnap(id, "decor", qx, qz, qr))
					-- the rectangle stays inside its slot (so inside its cell, so inside any land the cell is on)
					local ex = if qr % 180 == 0 then w else d
					local ez = if qr % 180 == 0 then d else w
					local lowX, lowZ = math.floor(x / sx) * sx, math.floor(z / sz) * sz
					prop("S5 the piece lies inside its slot", qx - ex / 2 >= lowX - 1e-9 and qx + ex / 2 <= lowX + sx + 1e-9 and qz - ez / 2 >= lowZ - 1e-9 and qz + ez / 2 <= lowZ + sz + 1e-9)
					prop("S6 the slot lies inside the cell of the point", lowX >= math.floor(x) and lowX + sx <= math.floor(x) + 1 and lowZ >= math.floor(z) and lowZ + sz <= math.floor(z) + 1)
					-- the same piece in the next slot (either axis) never overlaps: slots tile
					local me = rect(qx, qz, qr, w, d)
					prop("S7 the same piece in the next slot does not overlap (slots tile)", not Footprint.overlaps(me, rect(qx + sx, qz, qr, w, d)) and not Footprint.overlaps(me, rect(qx, qz + sz, qr, w, d)))
					local fx, fz, fr = Footprint.quantizeFor(id, "decor", x, z, rawRot, "free")
					local gx, gz, gr = Footprint.quantize(x, z, rawRot, "free")
					prop("S8 quantizeFor in Free mode is the plain 1/16 lattice", fx == gx and fz == gz and fr == gr)
					-- saved-pose semantics: a slot pose that is not a cell centre is saved as a free pose, read back exactly
					local it = Footprint.write({ id = id }, qx, qz, qr)
					local px, pz, pr = Footprint.pose(it)
					prop("S9 write / pose round trip; cx / cz saved exactly when the pose is not a cell centre", px == qx and pz == qz and pr == qr
						and (it.cx == nil) == Footprint.isSnapped(qx, qz, qr) and it.x == math.floor(qx) and it.z == math.floor(qz))
				end
			end
		end
		for _, name in order do
			check("m15 " .. name, P[name])
		end
		check(`m15 snap properties ran on every distinct size ({#sizeIds} sizes, {cases} cases)`, #order == 9 and cases == #sizeIds * 160, `{#order} / {cases}`)
		local bx, bz, br = Footprint.quantizeFor("cozy_cottage", "building", 3.9, -0.2, 130, "snap")
		check("m15 quantizeFor: a building still snaps to the cell centre", bx == 3.5 and bz == -0.5 and br == 90 and Footprint.isSnapped(bx, bz, br))
		check("m15 onSnap: building = isSnapped; a bench slot pose is on its snap but is not a cell centre", Footprint.onSnap("cozy_cottage", "building", 3.5, 4.5, 90)
			and not Footprint.onSnap("cozy_cottage", "building", 3.25, 4.5, 0) and not Footprint.onSnap("cozy_cottage", "building", 3.5, 4.5, 45)
			and not Footprint.onSnap("bench", "decor", 3.25, 4.125, 15))

		-- the cases the lattice was chosen for. These use the footprints of the build factor 0.5 (R15-4); with another
		-- factor the sizes differ and the cases are skipped with a SKIP line (DecorSpec reports the factor).
		local hw, hd = Footprint.size("hedge", "decor")
		local fw, fd = Footprint.size("picket_fence", "decor")
		local bw, bd = Footprint.size("bench", "decor")
		if hw == 0.5 and hd == 0.25 and fw == 0.5 and fd == 0.125 and bw == 0.375 and bd == 0.25 then
			local b1 = Land.bounds(1, Tuning)
			local max = Land.maxBounds(Tuning)
			-- a path tile on cell (3, 3); benches snapped in the cell in front of it, (3, 4), with the pointer near the path
			local plot = { items = {}, decor = { { id = "path", x = 3, z = 3, r = 0 } } }
			local q1x, q1z, q1r = Footprint.quantizeFor("bench", "decor", 3.2, 4.05, 0, "snap")
			local q2x, q2z = Footprint.quantizeFor("bench", "decor", 3.8, 4.05, 0, "snap")
			check("m15 bench by a path: snaps to the half-cell slots of the first quarter row (3.25 / 3.75, 4.125)", q1x == 3.25 and q1z == 4.125 and q1r == 0 and q2x == 3.75 and q2z == 4.125, `{q1x},{q1z} {q2x},{q2z}`)
			check("m15 bench by a path: its back edge is exactly the cell edge the path tile ends on (z 4.0)", q1z - bd / 2 == 4)
			local ok1 = Footprint.check(plot, { cx = q1x, cz = q1z, rot = 0, id = "bench", kind = "decor" }, b1, nil, max)
			table.insert(plot.decor, Footprint.write({ id = "bench" }, q1x, q1z, 0))
			local ok2 = Footprint.check(plot, { cx = q2x, cz = q2z, rot = 0, id = "bench", kind = "decor" }, b1, nil, max)
			check("m15 bench by a path: two benches fit side by side along one path tile, flush beside it", ok1 == true and ok2 == true)
			local onPath, why = Footprint.check(plot, { cx = 3.25, cz = 3.875, rot = 0, id = "bench", kind = "decor" }, b1, nil, max)
			check("m15 bench by a path: one quarter row further it stands on the path tile -> overlap", onPath == false and why == "overlap", why)
			-- the same beside a path that runs along z: the bench turned a quarter
			local t1x, t1z, t1r = Footprint.quantizeFor("bench", "decor", 4.05, 3.2, 90, "snap")
			check("m15 bench turned 90 beside the path: slots swap (quarter column 4.125, half slot 3.25)", t1x == 4.125 and t1z == 3.25 and t1r == 90, `{t1x},{t1z},{t1r}`)
			check("m15 bench turned 90 beside the path: fits, edge on the cell edge x 4.0", (Footprint.check(plot, { cx = t1x, cz = t1z, rot = 90, id = "bench", kind = "decor" }, b1, nil, max)) == true and t1x - bd / 2 == 4)
			-- a house on cell (5, 5): a bench in the first quarter row of the next cell fits (0.025 cell from the house)
			local town = { items = { { id = "cozy_cottage", x = 5, z = 5, r = 0 } }, decor = {} }
			local hx, hz = Footprint.quantizeFor("bench", "decor", 5.3, 6.1, 0, "snap")
			check("m15 bench by a house: the first quarter row of the next cell fits", hx == 5.25 and hz == 6.125
				and (Footprint.check(town, { cx = hx, cz = hz, rot = 0, id = "bench", kind = "decor" }, b1, nil, max)) == true)
			-- hedges end to end: both half slots of one cell and the first of the next, same quarter row
			local row = { items = {}, decor = {} }
			local xs = {}
			local all = true
			for i, px in { 2.1, 2.6, 3.4 } do
				local x, z, r = Footprint.quantizeFor("hedge", "decor", px, 5.3, 0, "snap")
				xs[i] = x
				all = all and z == 5.375 and r == 0 and (Footprint.check(row, { cx = x, cz = z, rot = 0, id = "hedge", kind = "decor" }, b1, nil, max)) == true
				table.insert(row.decor, Footprint.write({ id = "hedge" }, x, z, 0))
			end
			check("m15 hedges end to end: three in a row at 2.25, 2.75, 3.25 all fit", all and xs[1] == 2.25 and xs[2] == 2.75 and xs[3] == 3.25, table.concat(xs, ","))
			check("m15 hedges end to end: each one ends exactly where the next begins (and on the cell edge at 3.0)", xs[1] + hw / 2 == xs[2] - hw / 2 and xs[2] + hw / 2 == 3 and xs[3] - hw / 2 == 3)
			-- picket fences: 1/8 rows; the first and the last row of a cell are flush with its two edges
			local f1x, f1z = Footprint.quantizeFor("picket_fence", "decor", 6.2, 2.02, 0, "snap")
			local f2x, f2z = Footprint.quantizeFor("picket_fence", "decor", 6.7, 2.98, 0, "snap")
			check("m15 picket fence: the first row starts on the cell edge (z 2.0), the last row ends on the other (z 3.0)", f1x == 6.25 and f1z - fd / 2 == 2 and f2x == 6.75 and f2z + fd / 2 == 3, `{f1z} {f2z}`)
			local fence = { items = {}, decor = { Footprint.write({ id = "picket_fence" }, 6.25, f1z, 0) } }
			check("m15 picket fences end to end fit; the same slot again is an overlap", (Footprint.check(fence, { cx = 6.75, cz = f1z, rot = 0, id = "picket_fence", kind = "decor" }, b1, nil, max)) == true
				and (Footprint.check(fence, { cx = 6.25, cz = f1z, rot = 0, id = "picket_fence", kind = "decor" }, b1, nil, max)) == false)
		else
			-- SKIP (shown by HAC_RunSpec): the decoration factor is not 0.5 any more; rewrite these cases for the new sizes
			table.insert(lines, `SKIP m15 snap cases (bench by a path, hedges and fences end to end): hedge {hw} x {hd}, fence {fw} x {fd}, bench {bw} x {bd} are not the factor-0.5 sizes`)
		end
	end)

	-- 12. the blocker ---------------------------------------------------------------------------------------------------
	run("m15 blocker", function()
		local b1 = Land.bounds(1, Tuning)
		local max = Land.maxBounds(Tuning)
		local house = { id = "cozy_cottage", x = 3, z = 4, r = 0 }
		local oak = { id = "oak_tree", x = 4, z = 4, r = 0 }
		local hedge = Footprint.write({ id = "hedge" }, 5.25, 5.125, 0)
		local roads = if Roads then Roads.encode({ [Roads.index(6, 6) :: number] = true }) else nil
		local plot = { items = { house, oak }, decor = { hedge }, roads = roads }
		local ok, why, blk = Footprint.check(plot, rect(3.5625, 4.5, 0), b1, nil, max)
		check("m15 blocker: overlap with a building names that saved item (by reference)", ok == false and why == "overlap" and type(blk) == "table" and blk.kind == "building" and blk.item == house)
		ok, why, blk = Footprint.check(plot, rect(4, 4.5, 0), b1, nil, max)
		check("m15 blocker: between two buildings the first in list order is named", ok == false and why == "overlap" and blk.item == house)
		ok, why, blk = Footprint.check(plot, rect(4, 4.5, 0), b1, house, max)
		check("m15 blocker: the ignored item is never the blocker (the next one is)", ok == false and why == "overlap" and blk.item == oak)
		ok, why, blk = Footprint.check(plot, { cx = 5.25, cz = 5.25, rot = 0, id = "bench", kind = "decor" }, b1, nil, max)
		check("m15 blocker: overlap with a decoration names it", ok == false and why == "overlap" and blk.kind == "decor" and blk.item == hedge)
		if roads then
			ok, why, blk = Footprint.check(plot, rect(6.5, 6.5, 0), b1, nil, max)
			check("m15 blocker: a road gives { kind = road, x, z }", ok == false and why == "road" and type(blk) == "table" and blk.kind == "road" and blk.x == 6 and blk.z == 6)
			check("m15 blockerText: road -> the road words", Footprint.blockerText(blk) == Footprint.REASON_TEXT.road)
		end
		local r3 = { Footprint.check(plot, rect(1.5, 1.5, 0), b1, nil, max) }
		check("m15 blocker: a pose that fits returns true and nothing else", r3[1] == true and r3[2] == nil and r3[3] == nil)
		local r4 = { Footprint.check(plot, rect(b1.x1 + 1.5, 4.5, 0), b1, nil, max) }
		check("m15 blocker: bounds reasons carry no blocker", r4[1] == false and r4[2] == "locked_land" and r4[3] == nil)
		local two = { Footprint.check(plot, rect(3.5625, 4.5, 0), b1, nil, max) }
		check("m15 blocker: old callers still read (ok, reason) first", two[1] == false and two[2] == "overlap")
		check("m15 blockerText: building -> Too close to the <name>", Footprint.blockerText({ kind = "building", item = house }) == "Too close to the " .. Buildings.byId.cozy_cottage.name)
		-- M15 FX1 (lead's call): a decoration is named like a building; the old sentence is only the unknown-id fallback
		check("m15 blockerText: decoration -> Too close to the <name>", Footprint.blockerText({ kind = "decor", item = hedge }) == "Too close to the Hedge"
			and Footprint.blockerText({ kind = "decor", item = { id = "bench" } }) == "Too close to the Bench"
			and Footprint.blockerText({ kind = "decor", item = { id = "path" } }) == "Too close to the Path")
		check("m15 blockerText: unknown decoration id -> Too close to a decoration", Footprint.blockerText({ kind = "decor", item = { id = "nope" } }) == "Too close to a decoration"
			and Footprint.blockerText({ kind = "decor" }) == "Too close to a decoration")
		check("m15 blockerText: unknown building id / no blocker -> the old sentence", Footprint.blockerText({ kind = "building", item = { id = "nope" } }) == Footprint.REASON_TEXT.overlap
			and Footprint.blockerText(nil) == Footprint.REASON_TEXT.overlap and Footprint.blockerText({}) == Footprint.REASON_TEXT.overlap)
		check("m15 REASON_TEXT.overlap is still the fallback sentence", Footprint.REASON_TEXT.overlap == "Too close to another building")
		local longest = 0
		for _, bld in Buildings.byId do
			longest = math.max(longest, #Footprint.blockerText({ kind = "building", item = { id = bld.id } }))
		end
		check("m15 blockerText: the longest sentence is at most 40 characters", longest > 17 and longest <= 40, longest)
	end)

	-- 13. freeCells -----------------------------------------------------------------------------------------------------
	run("m15 freeCells", function()
		local max = Land.maxBounds(Tuning)
		-- the reference: Footprint.check on every cell centre of the land
		local function brute(plot: any, b: any): number
			local n = 0
			for _, c in Grid.cellsIn(b) do
				if Footprint.check(plot, { cx = c.x + 0.5, cz = c.z + 0.5, rot = 0, w = OLD, d = OLD }, b, nil, max) then
					n += 1
				end
			end
			return n
		end
		local levels = Land.levels(Tuning)
		local emptyOk = true
		for _, l in levels do
			local b = l.bounds
			local cells = (b.x1 - b.x0 + 1) * (b.z1 - b.z0 + 1)
			emptyOk = emptyOk and Footprint.freeCells({ items = {}, decor = {} }, b) == cells and brute({ items = {}, decor = {} }, b) == cells
		end
		check(`m15 freeCells: an empty plot has every cell free at each of the {#levels} land levels`, emptyOk)
		check("m15 freeCells: bad bounds / no plot -> 0", Footprint.freeCells({ items = {}, decor = {} }, nil) == 0 and Footprint.freeCells(nil, levels[1].bounds) == 0)
		local b1 = levels[1].bounds
		local total1 = (b1.x1 - b1.x0 + 1) * (b1.z1 - b1.z0 + 1)
		local grid = { items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 4, z = 4, r = 1 } }, decor = { { id = "path", x = 0, z = 0, r = 0 } } }
		check("m15 freeCells: on a grid layout it is the old count (cells - things)", Footprint.freeCells(grid, b1) == total1 - 3, Footprint.freeCells(grid, b1))
		local bench = { items = {}, decor = { Footprint.write({ id = "bench" }, 3.25, 4.125, 0) } }
		check("m15 freeCells: a small decoration inside a cell still takes that cell centre (and only that one)", Footprint.freeCells(bench, b1) == total1 - 1, Footprint.freeCells(bench, b1))
		local corner = { items = { Footprint.write({ id = "cozy_cottage" }, 3, 4, 0) }, decor = {} }
		check("m15 freeCells: a building on a cell corner blocks the four centres around it", Footprint.freeCells(corner, b1) == total1 - 4, Footprint.freeCells(corner, b1))
		if Roads then
			local set = {}
			for x = b1.x0, b1.x1 do
				set[Roads.index(x, 3) :: number] = true
			end
			local withRoad = { items = {}, decor = {}, roads = Roads.encode(set) }
			check("m15 freeCells: a road cell takes no building", Footprint.freeCells(withRoad, b1) == total1 - (b1.x1 - b1.x0 + 1), Footprint.freeCells(withRoad, b1))
		end

		-- dense random plots with roads at every land level: free poses, every turn, every decoration size
		local same, plots, diff = 0, 0, ""
		local t0 = os.clock()
		for _, l in levels do
			for _ = 1, 4 do
				local b = l.bounds
				local plot: any = { items = {}, decor = {} }
				if Roads then
					local set = {}
					local rowZ, colX = randInt(b.z0, b.z1), randInt(b.x0, b.x1)
					for x = b.x0, b.x1 do
						if Roads.index(x, rowZ) and rand() < 0.8 then
							set[Roads.index(x, rowZ) :: number] = true
						end
					end
					for z = b.z0, b.z1 do
						if Roads.index(colX, z) and rand() < 0.5 then
							set[Roads.index(colX, z) :: number] = true
						end
					end
					plot.roads = Roads.encode(set)
				end
				local tries = (b.x1 - b.x0 + 1) * (b.z1 - b.z0 + 1) * 2
				for i = 1, tries do
					local cx, cz, rot = randInt(b.x0 * 16, (b.x1 + 1) * 16) / 16, randInt(b.z0 * 16, (b.z1 + 1) * 16) / 16, randInt(0, 23) * 15
					local kind = if i % 3 == 0 then "decor" else "building"
					local id = if kind == "decor" then sizeIds[randInt(1, #sizeIds)] else "cozy_cottage"
					if i % 5 == 0 then
						cx, cz, rot = math.floor(cx) + 0.5, math.floor(cz) + 0.5, randInt(0, 3) * 90 -- some on the grid
					end
					if Footprint.check(plot, { cx = cx, cz = cz, rot = rot, id = id, kind = kind }, b, nil, max) then
						table.insert(if kind == "decor" then plot.decor else plot.items, Footprint.write({ id = id }, cx, cz, rot))
					end
				end
				plots += 1
				local want, got = brute(plot, b), Footprint.freeCells(plot, b)
				if want == got then
					same += 1
				elseif diff == "" then
					diff = `level {l.level}: brute {want}, freeCells {got} ({#plot.items} buildings, {#plot.decor} decor)`
				end
			end
		end
		check(`m15 freeCells == Footprint.check on every cell centre, {plots} dense random plots with roads over {#levels} land levels`, same == plots and plots == #levels * 4, diff)
		table.insert(lines, string.format("INFO m15 freeCells random plots built and compared in %.2f s", os.clock() - t0))

		-- every fixture save as saved (not migrated: also the damaged ones)
		local Fx: any = nil
		pcall(function()
			Fx = require(game:GetService("ServerScriptService"):WaitForChild("HAC", 2):WaitForChild("Fixtures", 2) :: any)
		end)
		if type(Fx) == "table" and type(Fx.saves) == "table" then
			local names = {}
			for k in Fx.saves do
				table.insert(names, k)
			end
			table.sort(names)
			local okAll, bad, n = true, "", 0
			for _, name in names do
				local saved = Fx.saves[name](1000, 0)
				if type(saved) == "table" and type(saved.plot) == "table" then
					n += 1
					local b = Land.bounds(Land.level(saved, Tuning), Tuning)
					local want, got = brute(saved.plot, b), Footprint.freeCells(saved.plot, b)
					if want ~= got and okAll then
						okAll, bad = false, `{name}: brute {want}, freeCells {got}`
					end
				end
			end
			check(`m15 freeCells == Footprint.check on every cell centre for every fixture save ({n} saves)`, okAll and n >= 20, bad)
		else
			table.insert(lines, "NOTE m15 freeCells: Fixtures not found, fixture comparison skipped")
		end

		-- cost on a full top-level plot (16 x 20 cells = 128 x 160 studs): every cell holds a building
		local top = levels[#levels].bounds
		local full: any = { items = {}, decor = {} }
		for _, c in Grid.cellsIn(top) do
			table.insert(full.items, { id = "cozy_cottage", x = c.x, z = c.z, r = 0 })
		end
		local t1 = os.clock()
		local reps, got = 20, -1
		for _ = 1, reps do
			got = Footprint.freeCells(full, top)
		end
		local ms = (os.clock() - t1) / reps * 1000
		check(`m15 freeCells: a full top-level plot ({#full.items} buildings) has no free cell`, got == 0, got)
		table.insert(lines, string.format("INFO m15 freeCells on a full level-%d plot (%d buildings): %.2f ms per call", #levels, #full.items, ms))
		check("m15 freeCells: a full top-level plot costs well under 50 ms per call", ms < 50, ms)
	end)

	-- 14. Wishes.freeCells: the count city goals gate on -----------------------------------------------------------------
	run("m15 Wishes.freeCells", function()
		local Wishes = Shared.Wishes
		if not (Wishes and type(Wishes.freeCells) == "function") then
			check("m15 Wishes.freeCells exists", false)
			return
		end
		local b1 = Land.bounds(1, Tuning)
		local max = Land.maxBounds(Tuning)
		local cells = Grid.cellsIn(b1)
		local total = #cells
		-- 60 houses on cell centres and 40 picket fences packed into as few cells as their snap slots allow
		local items, decor = {}, {}
		for i = 1, 60 do
			items[i] = { id = "cozy_cottage", x = cells[i].x, z = cells[i].z, r = 0 }
		end
		local sx, sz = Footprint.snapStep("picket_fence", "decor", 0)
		local perCell = math.floor(1 / sx + 0.5) * math.floor(1 / sz + 0.5)
		local touched = math.ceil(40 / perCell)
		local legal, placed = true, 0
		local plot = { items = items, decor = decor }
		for c = 61, 60 + touched do
			for row = 0, math.floor(1 / sz + 0.5) - 1 do
				for col = 0, math.floor(1 / sx + 0.5) - 1 do
					if placed < 40 then
						local cx, cz = cells[c].x + sx / 2 + col * sx, cells[c].z + sz / 2 + row * sz
						legal = legal and (Footprint.check(plot, { cx = cx, cz = cz, rot = 0, id = "picket_fence", kind = "decor" }, b1, nil, max)) == true
						table.insert(decor, Footprint.write({ id = "picket_fence" }, cx, cz, 0))
						placed += 1
					end
				end
			end
		end
		check(`m15 goals: a legal plot of {total} cells with 60 houses and 40 fences in {touched} cells`, legal and placed == 40 and total == 100, `{placed} / {total}`)
		local withBounds = { items = items, decor = decor, storage = { oak_tree = 2 }, bounds = b1, cells = total }
		local countOnly = { items = items, decor = decor, storage = { oak_tree = 2 }, cells = total }
		check("m15 goals: the old count (a view without bounds) calls this plot full: 100 - 60 - 40 = 0", Wishes.freeCells(countOnly) == 0, Wishes.freeCells(countOnly))
		check(`m15 goals: the real count is {total - 60 - touched}: every cell the fences do not touch still takes a building`, Wishes.freeCells(withBounds) == total - 60 - touched
			and Wishes.freeCells(withBounds) == Footprint.freeCells(plot, b1), Wishes.freeCells(withBounds))
		local function anyGoal(view: any): boolean
			for _, r in { 0.01, 0.3, 0.6, 0.99 } do
				if Wishes.generate("Home", view, function(): number
					return r
				end) ~= nil then
					return true
				end
			end
			return false
		end
		check("m15 goals: with the old count this plot got no new city goal (the cause in open decision 6)", not anyGoal(countOnly))
		check("m15 goals: with the real count it gets one (two oaks wait in storage and there is room)", anyGoal(withBounds))
		local roadsStr = nil
		if Roads then
			local set = {}
			for i = 61 + touched, total do
				set[Roads.index(cells[i].x, cells[i].z) :: number] = true
			end
			roadsStr = Roads.encode(set)
		end
		if roadsStr then
			local paved = { items = items, decor = decor, storage = { oak_tree = 2 }, bounds = b1, cells = total, roads = roadsStr }
			check("m15 goals: when the view carries roads, road cells take no building (every other cell paved -> 0 free, no goal)", Wishes.freeCells(paved) == 0 and not anyGoal(paved), Wishes.freeCells(paved))
		end
		local grid = { items = { { id = "cozy_cottage", x = 1, z = 1 }, { id = "oak_tree", x = 2, z = 1 } }, decor = { { id = "path", x = 0, z = 0 } }, storage = {}, bounds = b1 }
		check("m15 goals: on a grid layout the real count equals the old one (cells - things)", Wishes.freeCells(grid) == total - 3, Wishes.freeCells(grid))
		check("m15 goals: a view with neither bounds nor cells keeps the old default (64 cells)", Wishes.freeCells({ items = {}, decor = {} }) == 64)
	end)

	table.insert(lines, 1, `FootprintSpec: {passed} passed, {failed} failed`)
	return { passed = passed, failed = failed, lines = lines }
end
