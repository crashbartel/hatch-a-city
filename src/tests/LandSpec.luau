--!strict
-- Pure tests for ReplicatedStorage.HAC.Shared.Land (+ the land-aware parts of Grid). Runs in Studio Edit mode, no services.
-- Usage: require(LandSpec)(sharedModulesByName) -> { passed, failed, lines }   (needs Shared.Land, Grid, Tuning)
-- Expected numbers come from docs/LAND_NOTES.md (Python map check) and the Tuning.LAND table as shipped:
--   {0,7,0,7} free, {0,7,-2,7} 20000, {0,7,-4,7} 120000, {-1,8,-4,7} 350000, {-1,8,-7,7} 800000 (Suburban pass, Fable:
--   docs/SUBURBAN_PASS.md "Tuning applied"; the themes pass had 2500 / 20000 / 80000 / 250000).
-- Checks that pin those exact numbers are labelled "(shipped Tuning)"; if the lead retunes LAND they are the ones to update.
-- Land.applyPurchase on an invalid purchase RAISES ("Land.applyPurchase refused: <err>") and leaves the profile unchanged.
-- Grid mode (worker 8, docs/GRID_NOTES.md): stud numbers follow Grid.CELL_STUDS (the active Config.GRID_MODE); the
-- "grid modes" block proves the cell maths, the land rectangles, the art factors, the map invariants and the camera
-- tables for EVERY mode (LEGACY / A 8-stud, B 6-stud) without reloading Config, and that saved cells keep their meaning.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Land = Shared.Land
	local Grid = Shared.Grid
	local Tuning = Shared.Tuning

	local lines: { string } = {}
	local passed, failed = 0, 0

	local function check(name: string, ok: boolean, reason: string?)
		if ok then
			passed += 1
			table.insert(lines, "PASS " .. name)
		else
			failed += 1
			table.insert(lines, "FAIL " .. name .. ": " .. (reason or "assertion false"))
		end
	end

	local function eq(name: string, got: any, want: any)
		check(name, got == want, "got " .. tostring(got) .. ", want " .. tostring(want))
	end

	local function run(name: string, fn: () -> ())
		local ok, err = pcall(fn)
		if not ok then
			check(name .. " (raised)", false, tostring(err))
		end
	end

	local function deepCopy(v: any): any
		if type(v) ~= "table" then
			return v
		end
		local t = {}
		for k, x in v do
			t[k] = deepCopy(x)
		end
		return t
	end

	local function deepEqual(a: any, b: any): boolean
		if type(a) ~= "table" or type(b) ~= "table" then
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

	local function bstr(b: any): string
		if type(b) ~= "table" then
			return tostring(b)
		end
		return `{b.x0},{b.x1},{b.z0},{b.z1}`
	end

	local function profileWith(level: any, coins: number): any
		return { coins = coins, lifetimeCoins = 1234, land = if level == nil then nil else { level = level }, storage = { oak_tree = 1 } }
	end

	-- expects applyPurchase to raise `err` and leave the profile deep-equal
	local function refused(name: string, profile: any, level: any, err: string)
		local before = deepCopy(profile)
		local ok, msg = pcall(Land.applyPurchase, profile, level, Tuning)
		check(name .. " raises", not ok, "did not raise")
		check(name .. " error " .. err, (not ok) and string.find(tostring(msg), "Land.applyPurchase refused: " .. err, 1, true) ~= nil, tostring(msg))
		check(name .. " profile unchanged (deep-equal)", deepEqual(before, profile))
		local okB, errB = Land.canBuy(profile, level, Tuning)
		check(name .. " canBuy -> false, " .. err, okB == false and errB == err, tostring(okB) .. " " .. tostring(errB))
	end

	-- M14 P1 (contract 4.3): the new ladder. The M13 ladder (0,7,0,7 / 0,7,-2,7 / 0,7,-4,7 / -1,8,-4,7 / -1,8,-7,7;
	-- 64 / 80 / 96 / 120 / 150 cells) is kept in FreebuildSpec as the compatibility reference (OLD_LAND).
	local SHIPPED = {
		{ price = 0, b = "-1,8,-2,7", cells = 100, gain = 0 },
		{ price = 20000, b = "-2,9,-4,7", cells = 144, gain = 44 },
		{ price = 120000, b = "-2,9,-8,7", cells = 192, gain = 48 },
		{ price = 350000, b = "-3,10,-10,7", cells = 252, gain = 60 },
		{ price = 800000, b = "-4,11,-12,7", cells = 320, gain = 68 },
	}

	-- levels / bounds / cells / gain ------------------------------------------------------------------------------
	run("levels", function()
		local levels = Land.levels(Tuning)
		eq("levels: count = #Tuning.LAND (shipped Tuning)", #levels, #SHIPPED)
		for i, s in SHIPPED do
			eq(`L{i} bounds (shipped Tuning)`, bstr(Land.bounds(i, Tuning)), s.b)
			eq(`L{i} cells (shipped Tuning)`, Land.cells(i, Tuning), s.cells)
			eq(`L{i} gain (shipped Tuning)`, Land.gain(i, Tuning), s.gain)
			if i >= 2 then
				-- M13 B40: land prices are FIT numbers the lead applies (contract D10): read from Tuning.LAND, not pinned
				-- (SHIPPED.price is the pre-M13 value, kept for the record only)
				eq(`L{i} price = Tuning.LAND[{i}].price`, Land.price(i, Tuning), Tuning.LAND[i].price)
			end
		end
		eq("price(1) = nil (free start)", Land.price(1, Tuning), nil)
		eq("gain(99) = 0", Land.gain(99, Tuning), 0)
		eq("bounds(0) clamps to level 1", bstr(Land.bounds(0, Tuning)), "-1,8,-2,7")
		eq("bounds(99) clamps to the top level", bstr(Land.bounds(99, Tuning)), bstr(Land.bounds(#levels, Tuning)))
		eq("maxBounds (shipped Tuning)", bstr(Land.maxBounds(Tuning)), "-4,11,-12,7")
		-- M14 P1: level 1 minus the START 8x8 = the ring BuildWorld grounds as Level1 (36 cells, no overlap with the Floor)
		local ring, ringCells, ringBad = Land.startRing(Tuning), 0, false
		for _, s in ring do
			for _, c in Grid.cellsIn(s) do
				ringCells += 1
				if Grid.inBoundsFor(c.x, c.z, Land.START) or not Land.inBounds(c.x, c.z, 1, Tuning) then
					ringBad = true
				end
			end
		end
		eq("startRing covers level 1 minus the start (shipped Tuning)", ringCells, Land.cells(1, Tuning) - 64)
		check("startRing lies on level 1, off the Floor", not ringBad)
		-- every level symmetric in x about the plot centre and ending at the porch (Walls.layout asserts both)
		for i = 1, #levels do
			local b = levels[i].bounds
			check(`L{i} symmetric in x and ends at the porch row`, b.x0 + b.x1 == Grid.SIZE - 1 and b.z1 == Grid.SIZE - 1, bstr(b))
		end
		-- generic invariants (hold for any valid Tuning.LAND)
		for i = 1, #levels do
			check(`L{i} cells = L{i - 1} cells + gain`, i == 1 or Land.cells(i, Tuning) == Land.cells(i - 1, Tuning) + Land.gain(i, Tuning))
			local stripSum, overlapOld = 0, false
			for _, s in Land.strips(i, Tuning) do
				stripSum += (s.x1 - s.x0 + 1) * (s.z1 - s.z0 + 1)
				for _, c in Grid.cellsIn(s) do
					if i > 1 and Land.inBounds(c.x, c.z, i - 1, Tuning) then
						overlapOld = true
					end
					if not Land.inBounds(c.x, c.z, i, Tuning) then
						overlapOld = true
					end
				end
			end
			eq(`L{i} strips cover exactly the gained cells`, stripSum, if i == 1 then Land.cells(1, Tuning) else Land.gain(i, Tuning))
			check(`L{i} strips lie in the new area only`, not overlapOld)
			-- the bounds returned are fresh copies
			local b = Land.bounds(i, Tuning)
			b.x0 = -999
			check(`L{i} bounds are a fresh copy`, Land.bounds(i, Tuning).x0 ~= -999)
		end
		local s4 = Land.strips(4, Tuning)
		eq("L4 adds a back band and two side columns (shipped Tuning)", #s4, 3)
		eq("L4 strip 1 (shipped Tuning)", bstr(s4[1]), "-3,10,-10,-9")
		eq("L4 strip 2 (shipped Tuning)", bstr(s4[2]), "-3,-3,-8,7")
		eq("L4 strip 3 (shipped Tuning)", bstr(s4[3]), "10,10,-8,7")
		eq("L2 strip (shipped Tuning)", bstr(Land.strips(2, Tuning)[1]), "-2,9,-4,-3")
		eq("L5 strip (shipped Tuning)", bstr(Land.strips(5, Tuning)[1]), "-4,11,-12,-11")
	end)

	-- old 8x8 cells stay valid at every level; outside cells per level -------------------------------------------
	run("start cells", function()
		local bad = 0
		for lv = 1, Land.count(Tuning) do
			for x = 0, 7 do
				for z = 0, 7 do
					if not Land.inBounds(x, z, lv, Tuning) then
						bad += 1
					end
				end
			end
		end
		eq("every 0..7 cell is inside every level", bad, 0)
		check("L1: (-1,-2) / (8,-2) inside, (0,-3) / (-2,0) / (9,0) / (0,8) outside (shipped Tuning)",
			Land.inBounds(-1, -2, 1, Tuning) and Land.inBounds(8, -2, 1, Tuning) and not Land.inBounds(0, -3, 1, Tuning)
				and not Land.inBounds(-2, 0, 1, Tuning) and not Land.inBounds(9, 0, 1, Tuning) and not Land.inBounds(0, 8, 1, Tuning))
		check("L2: (0,-4) inside, (0,-5) outside (shipped Tuning)", Land.inBounds(0, -4, 2, Tuning) and not Land.inBounds(0, -5, 2, Tuning))
		check("L5: (-4,-12) and (11,-12) inside, (12,0) / (0,8) / (0,-13) outside (shipped Tuning)",
			Land.inBounds(-4, -12, 5, Tuning) and Land.inBounds(11, -12, 5, Tuning) and not Land.inBounds(12, 0, 5, Tuning)
				and not Land.inBounds(0, 8, 5, Tuning) and not Land.inBounds(0, -13, 5, Tuning))
		-- M14 P1: every level contains the OLD level of the same number (a save keeps every cell it had)
		local OLD = { { 0, 7, 0, 7 }, { 0, 7, -2, 7 }, { 0, 7, -4, 7 }, { -1, 8, -4, 7 }, { -1, 8, -7, 7 } }
		for i, o in OLD do
			local b = Land.bounds(i, Tuning)
			check(`L{i} contains the M13 level {i}`, b.x0 <= o[1] and b.x1 >= o[2] and b.z0 <= o[3] and b.z1 >= o[4], bstr(b))
		end
		check("non-integer cells are never inside", not Land.inBounds(0.5, 1, 5, Tuning) and not Land.inBounds(1, -0.5, 5, Tuning))
	end)

	-- profile level reading -----------------------------------------------------------------------------------------
	run("level", function()
		local n = Land.count(Tuning)
		eq("missing profile.land -> level 1", Land.level({ coins = 0 }, Tuning), 1)
		eq("profile.land = 'x' -> level 1", Land.level({ land = "x" }, Tuning), 1)
		eq("land.level = 'x' -> level 1", Land.level({ land = { level = "x" } }, Tuning), 1)
		eq("land.level = 0 -> level 1", Land.level({ land = { level = 0 } }, Tuning), 1)
		eq("land.level = 2.5 -> level 1", Land.level({ land = { level = 2.5 } }, Tuning), 1)
		eq("land.level = 0/0 -> level 1", Land.level({ land = { level = 0 / 0 } }, Tuning), 1)
		eq("land.level = 3 -> 3", Land.level({ land = { level = 3 } }, Tuning), 3)
		eq("land.level above the table reads as the top level", Land.level({ land = { level = 99 } }, Tuning), n)
		eq("nil profile -> level 1", Land.level(nil, Tuning), 1)
		eq("boundsFor(missing land) = level 1", bstr(Land.boundsFor({}, Tuning)), "-1,8,-2,7")
		local p: any = {}
		Land.ensure(p)
		eq("ensure: missing -> {level = 1}", p.land and p.land.level, 1)
		local q: any = { land = { level = -3 } }
		Land.ensure(q)
		eq("ensure: bad level -> 1", q.land.level, 1)
		local r: any = { land = { level = 99 } }
		Land.ensure(r)
		eq("ensure: a valid high level is never lowered", r.land.level, 99)
	end)

	-- next / canBuy / applyPurchase ---------------------------------------------------------------------------------
	run("purchase", function()
		local n = Land.count(Tuning)
		local nx = Land.next(profileWith(nil, 0), Tuning)
		check("next(fresh) exists", nx ~= nil)
		if nx then
			eq("next(fresh).level", nx.level, 2)
			eq("next(fresh).price = Land.price(2)", nx.price, Land.price(2, Tuning))
			eq("next(fresh).gain = Land.gain(2)", nx.gain, Land.gain(2, Tuning))
			eq("next(fresh).bounds", bstr(nx.bounds), bstr(Land.bounds(2, Tuning)))
			eq("next(fresh).price = Tuning.LAND[2].price / gain 44 (M13 B40: price read, not pinned)", `{nx.price}/{nx.gain}`, `{Tuning.LAND[2].price}/44`)
		end
		eq("next(top level) = nil", Land.next(profileWith(n, 1e6), Tuning), nil)

		local price2 = Land.price(2, Tuning) :: number
		-- exact coins
		local p = profileWith(nil, price2)
		local ok, err = Land.canBuy(p, 2, Tuning)
		check("canBuy level 2 with exactly the price", ok == true and err == nil, tostring(err))
		local paid = Land.applyPurchase(p, 2, Tuning)
		eq("applyPurchase returns the price", paid, price2)
		eq("coins after an exact-coins purchase = 0", p.coins, 0)
		eq("level set to 2", p.land and p.land.level, 2)
		eq("lifetimeCoins untouched", p.lifetimeCoins, 1234)
		eq("storage untouched", p.storage.oak_tree, 1)
		-- one coin short
		refused("one coin short", profileWith(1, price2 - 1), 2, "not_enough_coins")
		refused("no coins field", { land = { level = 1 } }, 2, "not_enough_coins")
		refused("negative coins", profileWith(1, -50), 2, "not_enough_coins")
		refused("NaN coins", profileWith(1, 0 / 0), 2, "not_enough_coins")
		-- wrong levels
		refused("skip a level (3 at level 1)", profileWith(1, 1e6), 3, "not_next_level")
		refused("re-buy the current level", profileWith(2, 1e6), 2, "not_next_level")
		refused("buy level 1", profileWith(nil, 1e6), 1, "not_next_level")
		refused("lower level", profileWith(3, 1e6), 2, "not_next_level")
		refused("string level", profileWith(1, 1e6), "2", "not_next_level")
		refused("fractional level", profileWith(1, 1e6), 1.5, "not_next_level")
		refused("nil level", profileWith(1, 1e6), nil, "not_next_level")
		refused("at the top level", profileWith(n, 1e6), n + 1, "max_level")
		refused("saved level above the table", profileWith(n + 3, 1e6), n + 4, "max_level")
		-- error priority: max_level before not_next_level before not_enough_coins
		local _, e1 = Land.canBuy(profileWith(n, 0), 2, Tuning)
		eq("priority: max_level first", e1, "max_level")
		local _, e2 = Land.canBuy(profileWith(1, 0), 3, Tuning)
		eq("priority: not_next_level before not_enough_coins", e2, "not_next_level")
		-- missing land table: tolerant, creates it on purchase
		local m: any = { coins = price2 + 5 }
		Land.applyPurchase(m, 2, Tuning)
		eq("purchase on a profile without land creates land.level = 2", m.land and m.land.level, 2)
		eq("charged once", m.coins, 5)

		-- full path to the top: total charged = sum of prices
		local full = profileWith(nil, 1e15) -- above the sum of every level (M13 B40: no wallet cap)
		local total = 0
		for lv = 2, n do
			total += Land.price(lv, Tuning) :: number
			Land.applyPurchase(full, lv, Tuning)
		end
		eq("full path: level = top", full.land.level, n)
		eq("full path: coins = start - sum of prices", full.coins, 1e15 - total)
		local tuned = 0 -- M13 B40: read from Tuning.LAND (the lead applies fitted land prices), was pinned 1290000
		for lv = 2, n do
			tuned += Tuning.LAND[lv].price
		end
		eq("full path: total = sum of Tuning.LAND prices", total, tuned)
		-- M13 B40 (D3): no wallet cap; every level has a finite positive price (a player can always save up for it)
		local capOk = true
		for lv = 2, n do
			local pr = Land.price(lv, Tuning) :: number
			if not (pr > 0 and pr < math.huge) then
				capOk = false
			end
		end
		check("every land price is finite and positive", capOk)
		eq("full path: next = nil", Land.next(full, Tuning), nil)
	end)

	-- level never decreases under any request sequence -------------------------------------------------------------
	run("monotone", function()
		local p = profileWith(nil, (Land.price(2, Tuning) :: number) * 2.5) -- M13 round 2: 2.5 x the level-2 price (was 50000)
		local state = 1
		local seq: { any } = { 3, 2, 1, 2, 0, -1, 5, 3, "4", 3, 2, 4, 4, 5, 6, 1, 5, 99 }
		local lowered, wrongCharge = false, false
		for _, lv in seq do
			local before = Land.level(p, Tuning)
			local coins = p.coins
			local ok = pcall(Land.applyPurchase, p, lv, Tuning)
			local after = Land.level(p, Tuning)
			if after < before then
				lowered = true
			end
			if ok then
				state = after
				if p.coins ~= coins - (Land.price(after, Tuning) :: number) or after ~= before + 1 then
					wrongCharge = true
				end
			elseif p.coins ~= coins or after ~= before then
				wrongCharge = true
			end
		end
		check("level never decreases", not lowered)
		check("each success charges its price once and adds exactly one level; refusals change nothing", not wrongCharge)
		check("sequence reached a level above 1", state > 1)
	end)

	-- Tuning-driven: other tables, bad tables ------------------------------------------------------------------------
	run("table driven", function()
		local T2 = { LAND = { { price = 0, bounds = { 0, 7, 0, 7 } }, { price = 10, bounds = { 0, 7, -1, 7 } } } }
		eq("custom table: 2 levels", Land.count(T2), 2)
		eq("custom table: gain 8", Land.gain(2, T2), 8)
		local T3 = { LAND = { { price = 0, bounds = { 0, 7, 0, 7 } }, { price = 10, bounds = { 0, 7, -1, 7 } }, { price = 5, bounds = { 0, 3, 0, 3 } } } }
		eq("a level that does not contain the one before stops the list", Land.count(T3), 2)
		local T4 = { LAND = { { price = 0, bounds = { 1, 7, 0, 7 } } } }
		eq("level 1 must contain the start 8x8 (else start only)", bstr(Land.bounds(1, T4)), "0,7,0,7")
		local T5 = { LAND = { { price = 0, bounds = { 0, 7, 0, 7 } }, { price = -1, bounds = { 0, 7, -1, 7 } } } }
		eq("negative price stops the list", Land.count(T5), 1)
		local T6 = { LAND = { { price = 0, bounds = { 0, 7, 0, 7 } }, { price = 10, bounds = { 0, 7, 0, 7 } } } }
		eq("a level that adds no cells stops the list", Land.count(T6), 1)
		eq("no LAND -> one level (start)", Land.count({}), 1)
		eq("no LAND -> next = nil", Land.next({ coins = 1e6 }, {}), nil)
		local _, e = Land.canBuy({ coins = 1e6 }, 2, {})
		eq("no LAND -> max_level", e, "max_level")
		local named = { LAND = { { price = 0, bounds = { x0 = 0, x1 = 7, z0 = 0, z1 = 7 } }, { price = 3, bounds = { x0 = 0, x1 = 7, z0 = -1, z1 = 7 } } } }
		eq("named-field bounds accepted", Land.count(named), 2)
		local pv = Land.publicView({ land = { level = 1 }, coins = 0 }, Tuning)
		check("publicView shape", pv.level == 1 and bstr(pv.bounds) == "-1,8,-2,7" and pv.max == Land.count(Tuning) and pv.next ~= nil
			and pv.next.level == 2 and pv.next.price == Land.price(2, Tuning) and pv.next.gain == Land.gain(2, Tuning))
		eq("publicView at the top: next = nil", Land.publicView({ land = { level = 99 } }, Tuning).next, nil)
	end)

	-- Grid: negative cells, keys, neighbours, bounds shapes ---------------------------------------------------------
	run("grid", function()
		local maxB = Land.maxBounds(Tuning)
		local bad, keys, dup, count = {}, {}, 0, 0
		for _, c in Grid.cellsIn(maxB) do
			count += 1
			local v = Grid.cellToLocal(c.x, c.z)
			local cx, cz = Grid.localToCell(v)
			if cx ~= c.x or cz ~= c.z then
				table.insert(bad, `({c.x},{c.z})->({cx},{cz})`)
			end
			-- any point inside the cell (not only its centre) maps back to it
			local e = Grid.CELL_STUDS / 2 - 0.01
			for _, d in { { -e, -e }, { e, e }, { -e, e }, { e, -e } } do
				local ex, ez = Grid.localToCell(v + Vector3.new(d[1], 0, d[2]))
				if ex ~= c.x or ez ~= c.z then
					table.insert(bad, `edge({c.x},{c.z})`)
				end
			end
			local k = Grid.key(c.x, c.z)
			if keys[k] then
				dup += 1
			end
			keys[k] = true
		end
		eq("cellsIn(maxBounds) count = cells of the top level", count, Land.cells(Land.count(Tuning), Tuning))
		check("cellToLocal <-> localToCell round trip on every max-bounds cell (incl. negative)", #bad == 0, table.concat(bad, " "))
		eq("keys unique across the max bounds", dup, 0)
		eq("key(-0, 3) == key(0, 3)", Grid.key(-0, 3), Grid.key(0, 3))
		eq("key(-1, -7)", Grid.key(-1, -7), "-1,-7")
		-- the active mode (8-stud: (0,0) -> (-28, 0, -28), (0,-1) -> (-28, 0, -36), (-1,-7) -> (-36, 0, -84), (8,0) -> (36, 0, -28);
		-- 6-stud: (-21, 0, -21), (-21, 0, -27), (-27, 0, -63), (27, 0, -21))
		local C, H = Grid.CELL_STUDS, Grid.HALF
		local function at(x: number, z: number): Vector3
			return Vector3.new((x + 0.5) * C - H, 0, (z + 0.5) * C - H)
		end
		check(`cellToLocal(0,0) = {at(0, 0)} (cell {C})`, (Grid.cellToLocal(0, 0) - at(0, 0)).Magnitude < 1e-9)
		check(`cellToLocal(7,7) = {at(7, 7)}`, (Grid.cellToLocal(7, 7) - at(7, 7)).Magnitude < 1e-9)
		check(`cellToLocal(0,-1) = {at(0, -1)}`, (Grid.cellToLocal(0, -1) - at(0, -1)).Magnitude < 1e-9)
		check(`cellToLocal(-1,-7) = {at(-1, -7)}`, (Grid.cellToLocal(-1, -7) - at(-1, -7)).Magnitude < 1e-9)
		check(`cellToLocal(8,0) = {at(8, 0)}`, (Grid.cellToLocal(8, 0) - at(8, 0)).Magnitude < 1e-9)
		check("8-stud maths unchanged: cellToLocalAt(0,0,8) = (-28, 0, -28), (0,-1,8) = (-28, 0, -36), (-1,-7,8) = (-36, 0, -84)",
			(Grid.cellToLocalAt(0, 0, 8) - Vector3.new(-28, 0, -28)).Magnitude < 1e-9 and (Grid.cellToLocalAt(0, -1, 8) - Vector3.new(-28, 0, -36)).Magnitude < 1e-9
				and (Grid.cellToLocalAt(-1, -7, 8) - Vector3.new(-36, 0, -84)).Magnitude < 1e-9)
		local lx, lz = Grid.localToCell(Vector3.new(-H - 0.01, 0, -H - 0.01))
		check("localToCell just past the start corner = (-1, -1)", lx == -1 and lz == -1, `{lx},{lz}`)

		-- old meaning of inBounds kept
		check("Grid.inBounds keeps the start 8x8 meaning", Grid.inBounds(0, 0) and Grid.inBounds(7, 7) and not Grid.inBounds(-1, 0) and not Grid.inBounds(0, -1) and not Grid.inBounds(8, 0))
		check("inBoundsFor array and named shapes agree", Grid.inBoundsFor(-1, -7, { -1, 8, -7, 7 }) and Grid.inBoundsFor(-1, -7, { x0 = -1, x1 = 8, z0 = -7, z1 = 7 }))
		check("inBoundsFor bad bounds -> false", not Grid.inBoundsFor(0, 0, nil) and not Grid.inBoundsFor(0, 0, { 3, 1, 0, 7 }) and not Grid.inBoundsFor(0, 0, { 0, 7 }))

		-- neighbours respect bounds
		eq("neighbours(0,0) without bounds = start behaviour (2)", #Grid.neighbours(0, 0), 2)
		eq("neighbours(3,3) without bounds = 4", #Grid.neighbours(3, 3), 4)
		local b2 = Land.bounds(2, Tuning)
		eq("neighbours(-2,0) in L2 = 3 (+x, +z, -z)", #Grid.neighbours(-2, 0, b2), 3)
		eq("neighbours(0,-1) in the start bounds = 1 (only (0,0))", #Grid.neighbours(0, -1), 1)
		eq("neighbours(-4,-12) in max bounds = 2", #Grid.neighbours(-4, -12, maxB), 2)
		local outside = 0
		for lv = 1, Land.count(Tuning) do
			local b = Land.bounds(lv, Tuning)
			for _, c in Grid.cellsIn(b) do
				for _, nb in Grid.neighbours(c.x, c.z, b) do
					if not Grid.inBoundsFor(nb.x, nb.z, b) or math.abs(nb.x - c.x) + math.abs(nb.z - c.z) ~= 1 then
						outside += 1
					end
				end
			end
		end
		eq("every neighbour lies inside the level's bounds and touches the cell", outside, 0)
		eq("neighbours with bad bounds = none", #Grid.neighbours(3, 3, { 9, 1, 0, 0 }), 0)
	end)

	-- camera table ---------------------------------------------------------------------------------------------------
	run("camera", function()
		local c1 = Land.camera(1, Tuning, false)
		if Grid.MODE == "LEGACY" then
			check("LEGACY: L1 landscape keeps the shipped view (0,46,40) -> (0,0,4), FieldOfView 70", c1.offset.x == 0 and c1.offset.y == 46 and c1.offset.z == 40 and c1.target.z == 4 and c1.fov == 70)
		else
			local b1 = Land.bounds(1, Tuning)
			local t1 = Land.CAMERA_DEFAULTS[`{b1.x0},{b1.x1},{b1.z0},{b1.z1}`].landscape -- M14 P1: keyed by the new level 1
			check(`{Grid.MODE}: L1 landscape without fov = the mode's FieldOfView 70 table`, c1.offset.y == t1[2] and c1.offset.z == t1[3] and c1.target.z == t1[6] and c1.fov == 70)
		end
		for lv = 1, Land.count(Tuning) do
			local b = Land.bounds(lv, Tuning)
			local x0, x1, z0, z1 = Land.studRect(b)
			for _, portrait in { false, true } do
				local name = if portrait then "portrait" else "landscape"
				local c = Land.camera(lv, Tuning, portrait)
				local view = if portrait then Land.VIEWS.portrait else Land.VIEWS.landscape
				check(`L{lv} {name} camera frames the whole unlocked area`,
					Land._fits({ c.offset.x, c.offset.y, c.offset.z }, { c.target.x, c.target.y, c.target.z }, { x0, x1, z0, z1 }, view))
				check(`L{lv} {name} camera on the entrance side, above the tallest building (z {c.offset.z} > {Grid.HALF}, y {c.offset.y} > {Grid.TALLEST + 3})`,
					c.offset.z > Grid.HALF and c.offset.y > Grid.TALLEST + 3)
				eq(`L{lv} {name} camera without fov is a FieldOfView 70 camera`, c.fov, 70)
				-- the mode's preferred FieldOfView (Land.FOV): framed at that fov, and still framed (smaller) at 70
				local cp = Land.camera(lv, Tuning, portrait, Land.FOV)
				local narrow = table.clone(view)
				narrow.fov = Land.FOV
				check(`L{lv} {name} camera(fov {Land.FOV}) frames the area at that fov, above the tallest building`,
					cp.fov == Land.FOV and cp.offset.y > Grid.TALLEST + 3 and cp.offset.z > Grid.HALF
						and Land._fits({ cp.offset.x, cp.offset.y, cp.offset.z }, { cp.target.x, cp.target.y, cp.target.z }, { x0, x1, z0, z1 }, narrow))
				check(`L{lv} {name} camera(fov {Land.FOV}) still frames it at FieldOfView 70 (a client that ignores fov)`,
					Land._fits({ cp.offset.x, cp.offset.y, cp.offset.z }, { cp.target.x, cp.target.y, cp.target.z }, { x0, x1, z0, z1 }, view))
				local f = Land.fitCamera(b, portrait)
				check(`L{lv} {name} fitCamera fallback also frames it`,
					Land._fits({ f.offset.x, f.offset.y, f.offset.z }, { f.target.x, f.target.y, f.target.z }, { x0, x1, z0, z1 }, view))
			end
		end
		local L1 = Land.bounds(1, Tuning) -- M14 P1: the shipped level 1 (its key is in the default table)
		local TC = { LAND = { { price = 0, bounds = { L1.x0, L1.x1, L1.z0, L1.z1 }, camera = { landscape = { 1, 2, 3, 4, 5, 6 } } } } }
		local tc = Land.camera(1, TC, false)
		check("Tuning camera override wins", tc.offset.x == 1 and tc.offset.y == 2 and tc.target.z == 6)
		local tp = Land.camera(1, TC, true)
		eq("portrait without an override falls back to the default table", tp.offset.y, Land.CAMERA_DEFAULTS[`{L1.x0},{L1.x1},{L1.z0},{L1.z1}`].portrait[2])
		-- focus window: inside the bounds, at most the configured size, contains the focus cell, framed
		local top = Land.count(Tuning)
		local tb = Land.bounds(top, Tuning)
		for _, portrait in { false, true } do
			local win = Grid.CAMERA.window[if portrait then "portrait" else "landscape"]
			local bad = 0
			for _, cell in Grid.cellsIn(tb) do
				local w = Land.focusWindow(top, Tuning, portrait, cell.x, cell.z)
				local okW = w.x0 >= tb.x0 and w.x1 <= tb.x1 and w.z0 >= tb.z0 and w.z1 <= tb.z1
					and w.x1 - w.x0 + 1 <= math.max(win[1], 1) and w.z1 - w.z0 + 1 <= math.max(win[2], 1)
					and cell.x >= w.x0 and cell.x <= w.x1 and cell.z >= w.z0 and cell.z <= w.z1
				if not okW then
					bad += 1
				end
			end
			eq(`focusWindow ({if portrait then "portrait" else "landscape"}) valid for every cell of the top level`, bad, 0)
			local fc = Land.focusCamera(top, Tuning, portrait, 3, 7)
			local fw = Land.focusWindow(top, Tuning, portrait, 3, 7)
			local a0, a1, b0, b1 = Land.studRect(fw)
			check(`focusCamera frames its window ({if portrait then "portrait" else "landscape"})`,
				Land._fits({ fc.offset.x, fc.offset.y, fc.offset.z }, { fc.target.x, fc.target.y, fc.target.z }, { a0, a1, b0, b1 }, if portrait then Land.VIEWS.portrait else Land.VIEWS.landscape))
		end
		local f1 = Land.focusCamera(1, Tuning, true, 3, 3, Land.FOV)
		check(`focusCamera(fov) carries that fov ({f1.fov})`, f1.fov == Land.FOV)
	end)

	-- phone Build view (free-build pass, worker 05; docs/PLACEMENT_NOTES.md section 13) ------------------------------
	-- Pure projection check of the COMPUTED view (Land.planView): six viewports, every land level, with and without a
	-- 44 px notch on one short side, for the placing bar block (placing and moving use the same block) and, as a
	-- robustness case for the fit, the old single-row bars (343 placing / 414 moving, bottom centre). Fit mode: all four
	-- corners of the unlocked land project inside the free rectangle and outside the bar. Follow mode: for EVERY ghost
	-- cell (a raster drag carrying the window, and fresh), the ghost cell and its in-land neighbours do. Each case line
	-- reports the mode, the pitch and the smallest framed cell in px. Python mirror: docs/PLACEMENT_NOTES.md section 13.
	run("phone build view", function()
		check("Land.planView / placingBar / fitInRect / projectPoint exist", type(Land.planView) == "function" and type(Land.placingBar) == "function"
			and type(Land.fitInRect) == "function" and type(Land.projectPoint) == "function" and type(Land.rectHitsQuad) == "function")
		local F = Land.VIEW_FIT
		local VIEWPORTS = { { 844, 390 }, { 390, 844 }, { 667, 375 }, { 375, 667 }, { 1024, 768 }, { 1920, 1080 } }
		local fov = Land.FOV
		local function uiScale(sw: number, sh: number): number -- UI.scale() on the HUD root (the safe area)
			local dw, dh = if sh > sw then 390 else 844, if sh > sw then 844 else 390
			return math.clamp(math.min(sw / dw, sh / dh), 1, 1.6)
		end
		local function rowBar(w: number, h: number, ins: { number }, sc: number, width: number): { number }
			local sw = w - ins[1] - ins[3]
			local x0 = ins[1] + (sw - width * sc) / 2
			local y1 = h - ins[4] - 8
			return { x0, y1 - 77 * sc, x0 + width * sc, y1 }
		end
		local function inside(cam: any, w: number, h: number, px: number, pz: number, free: { number }, bar: { number }): boolean
			local sx, sy = Land.projectPoint(cam, w, h, px, pz)
			if sx == nil or sy == nil then
				return false
			end
			local e = 1e-6
			if sx < free[1] - e or sx > free[3] + e or sy < free[2] - e or sy > free[4] + e then
				return false
			end
			return not (sx > bar[1] and sx < bar[3] and sy > bar[2] and sy < bar[4])
		end
		local cases, allOk = 0, true
		for _, vp in VIEWPORTS do
			local w, h = vp[1], vp[2]
			for _, notch in { 0, 44 } do
				local ins = if w > h then { notch, 0, 0, 0 } else { 0, notch, 0, 0 }
				local sc = uiScale(w - ins[1] - ins[3], h - ins[2] - ins[4])
				local block, slots = Land.placingBar(w, h, ins, sc)
				local bars = { { "block", block }, { "row343", rowBar(w, h, ins, sc, 343) }, { "row414", rowBar(w, h, ins, sc, 414) } }
				-- the block: inside the safe area, every control >= 44 px drawn
				local okBar = block[1] >= ins[1] and block[2] >= ins[2] and block[3] <= w - ins[3] and block[4] <= h - ins[4]
					and Land.BAR_BLOCK.gemW * sc >= 44 and Land.BAR_BLOCK.placeH * sc >= 44 and slots.w * sc <= block[3] - block[1] + 1e-6
				check(`view {w}x{h} notch {notch}: bar block inside the safe area, controls >= 44 px ({math.floor(Land.BAR_BLOCK.gemW * sc)} px)`, okBar)
				for _, bb in bars do
					local bname, bar = bb[1], bb[2]
					for lv = 1, Land.count(Tuning) do
						local b = Land.bounds(lv, Tuning)
						local view = { w = w, h = h, insets = ins, bar = bar, fov = fov }
						local first = Land.planView(view, b, b.x0, b.z1, nil)
						local bad, minPx, lowY = 0, math.huge, math.huge
						local mode = if first then first.mode else "none"
						if first == nil then
							bad = 1
						elseif first.mode == "fit" then
							local x0, x1, z0, z1 = Land.studRect(b)
							for _, px in { x0, x1 } do
								for _, pz in { z0, z1 } do
									if not inside(first, w, h, px, pz, first.free, bar) then
										bad += 1
									end
								end
							end
							minPx, lowY = first.cellPx, first.offset.y
						else
							for pass = 1, 2 do
								local cur: any = nil
								for gz = b.z1, b.z0, -1 do
									for gx = b.x0, b.x1 do
										local r = Land.planView(view, b, gx, gz, if pass == 1 then cur else nil)
										if r == nil then
											bad += 1
											continue
										end
										cur = r.window
										minPx, lowY = math.min(minPx, r.cellPx), math.min(lowY, r.offset.y)
										for dx = -1, 1 do
											for dz = -1, 1 do
												local cx, cz = gx + dx, gz + dz
												if cx >= b.x0 and cx <= b.x1 and cz >= b.z0 and cz <= b.z1 then
													local a0, a1, c0, c1 = Land.studRect({ x0 = cx, x1 = cx, z0 = cz, z1 = cz })
													for _, px in { a0, a1 } do
														for _, pz in { c0, c1 } do
															if not inside(r, w, h, px, pz, r.free, bar) then
																bad += 1
															end
														end
													end
												end
											end
										end
									end
								end
							end
						end
						cases += 1
						local ok = bad == 0 and minPx >= F.MIN_CELL_PX - 1e-6 and lowY > Grid.TALLEST + 3
						allOk = allOk and ok
						local win = if first and first.window then ` window {first.window.x1 - first.window.x0 + 1}x{first.window.z1 - first.window.z0 + 1}` else ""
						check(`view {w}x{h} notch {notch} {bname} L{lv}: {mode}{win} pitch {if first then first.pitch else "-"}, min cell {string.format("%.1f", minPx)} px, camera y >= {string.format("%.1f", lowY)}`,
							ok, `{bad} corner(s) outside the free rectangle or under the bar`)
					end
				end
			end
		end
		check(`phone build view: {cases} cases, every one framed`, allOk)
		-- the overlap helper Hud uses for the coin readout / toast slot
		local quad = { { x = 100, y = 100 }, { x = 200, y = 100 }, { x = 250, y = 200 }, { x = 50, y = 200 } }
		check("rectHitsQuad: inside / outside / corner gap", Land.rectHitsQuad({ 120, 120, 140, 140 }, quad) and not Land.rectHitsQuad({ 0, 0, 40, 40 }, quad)
			and not Land.rectHitsQuad({ 40, 100, 70, 120 }, quad) and Land.rectHitsQuad({ 0, 0, 10, 10 }, { quad[1], quad[2], nil :: any, quad[4] }))
	end)

	-- every grid mode (LEGACY / A / B): pure maths, no Config reload --------------------------------------------------
	run("grid modes", function()
		local MODES = Grid.MODES
		check("Grid.MODES has LEGACY, A and B", MODES and MODES.LEGACY and MODES.A and MODES.B and true or false)
		eq("active mode cell = Config cell", Grid.CELL_STUDS, MODES[Grid.MODE].cell)
		local maxB = Land.maxBounds(Tuning)
		-- saved cells as the fixtures / old saves hold them: the start 8x8 corners + centre, and bought-land extremes
		local SAVED = { { 0, 0 }, { 7, 7 }, { 0, 7 }, { 7, 0 }, { 3, 4 }, { 0, -1 }, { 0, -2 }, { 7, -4 }, { -1, 0 }, { 8, 7 }, { -1, -7 }, { 8, -7 } }
		for _, name in { "LEGACY", "A", "B" } do
			local m = MODES[name]
			local C = m.cell
			local H = Grid.SIZE * C / 2
			-- round trip on every max-bounds cell, centre and all four inner corners
			local bad = 0
			for _, c in Grid.cellsIn(maxB) do
				local v = Grid.cellToLocalAt(c.x, c.z, C)
				local e = C / 2 - 0.01
				for _, d in { { 0, 0 }, { -e, -e }, { e, e }, { -e, e }, { e, -e } } do
					local x, z = Grid.localToCellAt(v + Vector3.new(d[1], 0, d[2]), C)
					if x ~= c.x or z ~= c.z then
						bad += 1
					end
				end
			end
			eq(`{name}: cellToLocalAt <-> localToCellAt round trip on every max-bounds cell (cell {C})`, bad, 0)
			check(`{name}: cell (0,0) centre = (-{H - C / 2}, 0, -{H - C / 2})`, (Grid.cellToLocalAt(0, 0, C) - Vector3.new(C / 2 - H, 0, C / 2 - H)).Magnitude < 1e-9)
			-- every land level's stud rectangle = cells x cell size, the start Floor is exactly the plot square
			for lv = 1, Land.count(Tuning) do
				local b = Land.bounds(lv, Tuning)
				local x0, x1, z0, z1 = b.x0 * C - H, (b.x1 + 1) * C - H, b.z0 * C - H, (b.z1 + 1) * C - H
				check(`{name} L{lv}: studs x {x0}..{x1}, z {z0}..{z1} = {b.x1 - b.x0 + 1} x {b.z1 - b.z0 + 1} cells of {C}`,
					x1 - x0 == (b.x1 - b.x0 + 1) * C and z1 - z0 == (b.z1 - b.z0 + 1) * C and z1 == H + (b.z1 - (Grid.SIZE - 1)) * C)
			end
			-- saved cells: same validity (cells, not studs), positions inside the level's rectangle, distinct
			local seen, okAll = {}, true
			for _, sc in SAVED do
				local v = Grid.cellToLocalAt(sc[1], sc[2], C)
				local inside5 = Land.inBounds(sc[1], sc[2], Land.count(Tuning), Tuning)
				local b5 = Land.bounds(Land.count(Tuning), Tuning)
				local in5 = v.X > b5.x0 * C - H and v.X < (b5.x1 + 1) * C - H and v.Z > b5.z0 * C - H and v.Z < (b5.z1 + 1) * C - H
				local k = `{v.X},{v.Z}`
				if not inside5 or not in5 or seen[k] then
					okAll = false
				end
				seen[k] = true
			end
			check(`{name}: every saved-cell sample is valid at the top level, lands inside its stud rectangle, no two share a spot`, okAll)
			-- map invariants (BuildWorld / BuildStreet read these through Grid)
			local P = m.porch
			local rowZ = Grid.SIDEWALK_OUTER + P.pathLen + P.depth + H
			eq(`{name}: porch ends at |z| 27 (front paths unchanged)`, rowZ - H - P.depth, 27)
			-- M14 P1: columns / street ends through Grid.layoutFor (mode A derives them from its pitch). The street-map and
			-- camera-table invariants are checked for the ACTIVE mode only: LEGACY and B keep their M13 literal columns and
			-- tables, which do not fit the M14 land ladder (they are rollback / study modes; docs/m14/L1_layout.md)
			local cols, sx0, sx1 = Grid.layoutFor(m.layout)
			local active = name == Grid.MODE
			local width = (maxB.x1 - maxB.x0 + 1) * C
			local minGap = math.huge
			for i = 2, #cols do
				minGap = math.min(minGap, cols[i] - cols[i - 1] - width)
			end
			if active then
				check(`{name}: fully expanded neighbours >= 4 studs apart (got {minGap})`, minGap >= 4 - 1e-9)
			end
			if name == "A" then
				-- M14 P1: gap = pitch - the widest level's width (192 - 128 = 64 at the shipped pitch); level 1: 192 - 80 = 112
				eq("A: fully expanded neighbours pitch - width apart", minGap, m.layout.pitch - width)
				local b1 = Land.bounds(1, Tuning)
				eq("A: level-1 neighbours pitch - level-1 width apart", cols[2] - cols[1] - (b1.x1 - b1.x0 + 1) * C, m.layout.pitch - (b1.x1 - b1.x0 + 1) * C)
			end
			check(`{name}: plot centres on the street grid (columns symmetric, middle at x 0)`, cols[2] == 0 and cols[1] == -cols[3])
			local streetEnd = math.min(-sx0, sx1)
			-- M12 B31: >= 18 (was 20): mode A's columns +-92 put the land edge at 132, 18 inside the street ends
			if active then
				check(`{name}: outer land edge ({cols[3] + (maxB.x1 + 1) * C - H}) inside the street ends ({streetEnd}) with >= 18 to spare`,
					cols[3] + (maxB.x1 + 1) * C - H <= streetEnd - 18)
			end
			check(`{name}: cradles fit the porch ({P.cradleZ} +- 2.3 inside 0..{P.depth}) and do not touch (gap {P.cradleGap} > 4.6)`,
				P.cradleZ - 2.3 >= 0 and P.cradleZ + 2.3 <= P.depth and P.cradleGap > 4.6)
			check(`{name}: arrival between cradles 1 and 2 and on the porch`, P.depth - 1 > P.cradleZ + 2.3)
			-- art factors (Grid.fitFactor with the mode's art table): reach / top from the manifests (docs/GRID_NOTES.md)
			local art = m.art
			local cozy = Grid.fitFactor(3.4, 6.09, "building", 11, art)
			local aurora = Grid.fitFactor(3.6, 25.82, "building", 27, art)
			local lamp = Grid.fitFactor(0.65, 6.05, "decor", nil, art)
			local path = Grid.fitFactor(3.8, 0.15, "decor", nil, art)
			local maxReach = 0
			for _, r in { 3.4, 3.6, 3.65, 3.7, 2.7, 3.0 } do
				maxReach = math.max(maxReach, r * Grid.fitFactor(r, 5, "building", 27, art))
			end
			if art.mode == "fit" then
				check(`{name}: Cozy Cottage fits to reach {art.fit / 2} (f {cozy})`, math.abs(cozy - art.fit / 2 / 3.4) < 1e-6)
				check(`{name}: Aurora Tower capped by its 27-stud band (f {aurora})`, math.abs(aurora - 27 / 25.82) < 1e-6 and 25.82 * aurora <= 27 + 1e-9)
				eq(`{name}: lamp post capped at decorMaxUp`, lamp, art.decorMaxUp)
				check(`{name}: path decor ~fills the cell (f {path})`, math.abs(path - art.decorFit / 2 / 3.8) < 1e-6)
				check(`{name}: no fitted building reaches past fit / 2 = {art.fit / 2} (any rotation stays in its cell)`, maxReach <= art.fit / 2 + 1e-9 and art.fit < C)
				eq(`{name}: never shrinks (reach 3.95 -> 1)`, Grid.fitFactor(3.95, 5, "building", 27, art), 1)
			elseif art.mode == "scale" then
				check(`{name}: every model x{art.scale}`, cozy == art.scale and aurora == art.scale and lamp == art.scale and path == art.scale)
				check(`{name}: largest contract footprint 7.4 x {art.scale} = {7.4 * art.scale} < cell {C}`, 7.4 * art.scale < C)
			else
				check(`{name}: art as authored (f = 1)`, cozy == 1 and aurora == 1 and lamp == 1 and path == 1)
			end
			-- camera tables of the mode (one per FieldOfView): every level, both orientations, framed at that fov (and at
			-- 70), camera on the entrance side above the tallest building. Must hold a 70 table and one for its own fov.
			local byFov = if active then Land.CAMERA_TABLES[name] else nil
			local camOk = not active or (byFov ~= nil and byFov[70] ~= nil and byFov[m.camera.fov] ~= nil)
			local tables = 0
			if byFov then
				for fov, cams in byFov do
					tables += 1
					for lv = 1, Land.count(Tuning) do
						local b = Land.bounds(lv, Tuning)
						local t = cams[`{b.x0},{b.x1},{b.z0},{b.z1}`]
						if not t then
							camOk = false
							continue
						end
						for _, portrait in { false, true } do
							local base = if portrait then Land.VIEWS.portrait else Land.VIEWS.landscape
							local view = table.clone(base)
							view.fov = fov
							local list = if portrait then t.portrait else t.landscape
							local rect = { b.x0 * C - H, (b.x1 + 1) * C - H, b.z0 * C - H, (b.z1 + 1) * C - H }
							if not Land._fits({ list[1], list[2], list[3] }, { list[4], list[5], list[6] }, rect, view)
								or not Land._fits({ list[1], list[2], list[3] }, { list[4], list[5], list[6] }, rect, base) then
								camOk = false
							end
							if not (list[3] > H and list[2] > 27 * (if art.mode == "scale" then art.scale else 1) + 3) then
								camOk = false
							end
						end
					end
				end
			end
			check(`{name}: {tables} camera table(s) frame every level in 844x390 and 390x844, above the tallest building`, camOk)
		end
		-- the art-scale hook exists for every render (server PlotService.prepareModel, client ghost)
		check("Grid.fitModel / artFactor / artBounds exist", type(Grid.fitModel) == "function" and type(Grid.artFactor) == "function" and type(Grid.artBounds) == "function")
		-- an Instance-level check of the hook (Edit mode, no services): a placeholder-like model scaled about its pivot
		local okM, errM = pcall(function()
			local mdl = Instance.new("Model")
			local root = Instance.new("Part")
			root.Name = "Root"
			root.Transparency = 1
			root.Size = Vector3.new(7, 0.2, 7)
			root.CFrame = CFrame.new(0, 0.1, 0)
			root.Parent = mdl
			-- no PrimaryPart: GetPivot must be the WorldPivot on the ground (a PrimaryPart would move the pivot to y 0.1)
			local body = Instance.new("Part")
			body.Name = "Body"
			body.Size = Vector3.new(5, 4, 5)
			body.CFrame = CFrame.new(0, 2, 0)
			body.Parent = mdl
			mdl.WorldPivot = CFrame.new(0, 0, 0)
			local lo, hi = Grid.artBounds(mdl)
			check("artBounds ignores the invisible Root (reach 2.5, top 4)", lo ~= nil and hi ~= nil and math.abs(hi.X - 2.5) < 1e-6 and math.abs(hi.Y - 4) < 1e-6)
			local want = Grid.fitFactor(2.5, 4, "building", 11)
			local f = Grid.fitModel(mdl, "building", 11)
			check(`fitModel returns the mode's factor ({f} = {want}) and sets RenderScale`, math.abs(f - want) < 1e-6 and mdl:GetAttribute("RenderScale") == f)
			check("fitModel scales about the pivot (body stays on the ground)", math.abs(body.Size.Y - 4 * f) < 1e-3 and math.abs(body.Position.Y - 2 * f) < 1e-3)
			mdl:Destroy()
		end)
		check("Instance check of Grid.fitModel ran", okM, tostring(errM))
	end)

	-- M12 B30: nest row centred on the porch, starters on the LEFT seen from the street, in both rows (owner change 1)
	run("M12 B30 nest row", function()
		local X, gap, H = Grid.CRADLE_X, Grid.CRADLE_GAP, Grid.HALF
		local sum, slotsOk = 0, #X == 5
		for i = 1, #X do
			sum += X[i]
			slotsOk = slotsOk and math.abs(X[i] - (i - 3) * gap) < 1e-9
		end
		check(`M12 B30: five nests at x = (i - 3) * {gap} ({table.concat(X, " ")})`, slotsOk)
		check("M12 B30: nest row centred on the porch", math.abs(sum) < 1e-9)
		-- BuildWorld: near row turned 0, far row 180 degrees; eye on the sidewalk in front of the plot, looking in
		for row, rot in { CFrame.Angles(0, 0, 0), CFrame.Angles(0, math.pi, 0) } do
			local pivot = CFrame.new(Grid.COLUMNS[1], 0, (if row == 1 then -1 else 1) * Grid.ROW_Z) * rot
			local eye = pivot * Vector3.new(0, 5, H + Grid.PORCH_DEPTH + Grid.PATH_LEN + 4)
			local view = CFrame.lookAt(eye, pivot.Position)
			local sx = {}
			for i = 1, 5 do
				sx[i] = view:PointToObjectSpace(pivot * Vector3.new(X[i], 1, H + Grid.CRADLE_Z)).X -- + = screen right
			end
			check(`M12 B30: row {row}: from the street nest 1 is leftmost and 1..5 run left to right`,
				sx[1] < 0 and sx[1] < sx[2] and sx[2] < sx[3] and sx[3] < sx[4] and sx[4] < sx[5])
		end
		local A = Grid.ARRIVAL
		check(`M12 B30: arrival x {A.X} between the starters ({X[1]}, {X[2]}) and off the front path (|x| > 2)`,
			A.X > X[1] and A.X < X[2] and math.abs(A.X) > 2 + 1)
		check("M12 B30: sign (x -HALF + 3, board 6 wide) clear of Cradle 1 (radius 2.3)", X[1] - 2.3 > -H + 3 + 3)
	end)

	return { passed = passed, failed = failed, lines = lines }
end
