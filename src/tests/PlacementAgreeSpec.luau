--!nonstrict
-- M15 A1 / A2 (worker W1, docs/m15/W1_footprint_rules.md): the ghost and the server give the same verdict and the same
-- reason. Usage: require(PlacementAgreeSpec)(Shared) -> { passed, failed, lines }; run by HAC_RunSpec / studio/RunTests.luau
-- like every *Spec. Rules / Fixtures come from ServerScriptService.HAC. Pure: fake clock, seeded Park-Miller generator
-- (every run tests the same cases).
--
-- For every case the CLIENT side is Shared.PlaceCheck.verdict(view, candidate[, pending]) with view =
-- Rules.publicState(profile) (what the client holds), and the SERVER side is Rules.apply(profile, "Place" | "Move",
-- payload) on that profile (a copy when the request is expected to succeed, so every case sees the same plot). The case
-- AGREES when ok is the same and, for a refusal, PlaceCheck's reason is the server's reply code.
--
-- Plots:
--   every save in Fixtures.saves (FixturesLegacy included) after Rules.onLoad, i.e. as the server holds it;
--   one dense plot per land level, built THROUGH the server (Rules.apply Place of buildings and of every decoration
--   size at free poses, every turn, and at snap-slot poses) on land with a road row and a road column.
-- Cases per plot:
--   1. place sweep: every distinct decoration footprint size (12 with the path) + a building, every turn in 15-degree
--      steps, two seeded poses each: one near something that stands there (or near the land's edge), one alternating
--      between the 1/16 lattice over the maximum land +- one cell and the edge of the owned land;
--   2. ownership and shape: no copy left, never owned, not in storage, unknown ids, a wrong kind, off-lattice poses;
--   3. move sweep (up to 8 things per plot): back to the origin (turn given and omitted), rotate in place through all
--      24 turns, six seeded targets, another id at that pose (wrong_item), a pose nothing stands on (nothing_there).
-- Plus: 4. the cap (39 / 40 decorations, and what is reported first); 5. pending stand-ins (PlaceCheck.layout against
-- the server that already applied the pending requests; a request the view already shows is not counted twice);
-- 6. PlaceCheck.words / classify. A refused request must leave the profile exactly as it was (checked per plot).
-- Every move case of sweep 3 with the right id is also asked in the client's cached form (candidate.held, layouts
-- without the held item): the answer must be the plain one.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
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
	local function run(label: string, f: () -> ())
		local ok, err = pcall(f)
		check(label .. " ran without error", ok, err)
	end

	local Footprint, Decor, Buildings, Land, Tuning, Roads, PlaceCheck = Shared.Footprint, Shared.Decor, Shared.Buildings, Shared.Land, Shared.Tuning, Shared.Roads, Shared.PlaceCheck
	if not (Footprint and Decor and Buildings and Land and Tuning and Roads and PlaceCheck) then
		check("PlacementAgreeSpec: Shared.Footprint / Decor / Buildings / Land / Tuning / Roads / PlaceCheck loaded", false)
		return { passed = passed, failed = failed, lines = lines }
	end
	local Rules: any, Fx: any = nil, nil
	pcall(function()
		local hac: any = game:GetService("ServerScriptService"):FindFirstChild("HAC")
		Rules = require(hac.Rules) :: any
		Fx = require(hac.Fixtures) :: any
	end)
	if type(Rules) ~= "table" or type(Fx) ~= "table" or type(Fx.saves) ~= "table" then
		check("PlacementAgreeSpec: ServerScriptService.HAC.Rules and Fixtures available", false)
		return { passed = passed, failed = failed, lines = lines }
	end
	Rules.init(Shared)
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

	-- deterministic generator (Park-Miller; products stay below 2^53)
	local seed = 20261121
	local function rand(): number
		seed = (seed * 16807) % 2147483647
		return seed / 2147483647
	end
	local function randInt(lo: number, hi: number): number
		return lo + math.floor(rand() * (hi - lo + 1))
	end
	local uidN = 0
	local function ctx(now: number): any
		return { now = now, rand = rand, newUid = function()
			uidN += 1
			return "pa" .. uidN
		end, extra = { visitTargets = {} } }
	end
	local NOW = 100000
	local T_START = os.clock()

	-- one decoration id per distinct footprint size (the path's full square is one of them)
	local sizeIds: { string } = {}
	do
		local seen: { [string]: boolean } = {}
		for _, id in Decor.order do
			local w, d = Footprint.size(id, "decor")
			if not seen[`{w}x{d}`] then
				seen[`{w}x{d}`] = true
				table.insert(sizeIds, id)
			end
		end
	end
	local isSizeId: { [string]: boolean } = {}
	for _, id in sizeIds do
		isSizeId[id] = true
	end
	local BUILD = "cozy_cottage" -- always in storage for the sweeps
	local BUILD2 = "oak_tree" -- in storage too (pending cases)
	local BUILD_NONE = "corner_bakery" -- never in storage in the sweeps (it may stand on the plot)
	local DECOR_NONE = "rose_arch" -- a catalogue id the player never owned
	local DECOR_USED = "topiary_ball" -- owned, every copy placed (or none owned)
	local MAX = Land.maxBounds(Tuning)

	-- tallies ----------------------------------------------------------------------------------------------------------
	local cases, agreed = 0, 0
	local byReason: { [string]: number } = {} -- the server's answers
	local rotSeen: { [string]: { [number]: boolean } } = {} -- [id][rot] in the place sweep
	local firstDiffs: { string } = {}
	local function tally(tag: string, cOk: boolean, cWhy: string?, res: any): boolean
		cases += 1
		local sKey = if res.ok then "ok" else tostring(res.err)
		byReason[sKey] = (byReason[sKey] or 0) + 1
		local same = cOk == (res.ok == true) and (cOk or cWhy == res.err)
		if same then
			agreed += 1
		elseif #firstDiffs < 12 then
			table.insert(firstDiffs, `{tag}: ghost {if cOk then "ok" else tostring(cWhy)}, server {sKey}`)
		end
		return same
	end

	-- one plot under test: the server profile, its pristine copy and the client's view of it
	local function scene(profile: any): any
		return { work = profile, pristine = deepCopy(profile), view = Rules.publicState(profile, NOW), dirty = 0 }
	end
	-- the server's answer; a request the ghost accepts runs on a copy (it would change the plot)
	local function ask(sc: any, action: string, payload: any, expectOk: boolean): any
		if expectOk then
			return Rules.apply(deepCopy(sc.pristine), action, payload, ctx(NOW))
		end
		local res = Rules.apply(sc.work, action, payload, ctx(NOW))
		if res.ok then
			sc.dirty += 1 -- the server accepted what the ghost refused: put the plot back
			sc.work = deepCopy(sc.pristine)
		end
		return res
	end
	local function placeCase(sc: any, tag: string, kind: any, id: any, cx: any, cz: any, rot: any, items: any?, decor: any?): boolean
		local cOk, cWhy = PlaceCheck.verdict(sc.view, { mode = "place", kind = kind, id = id, cx = cx, cz = cz, rot = rot }, nil, items, decor)
		local res = ask(sc, "Place", { kind = kind, id = id, cx = cx, cz = cz, rot = rot }, cOk)
		return tally(`{tag} place {tostring(kind)} {tostring(id)} ({tostring(cx)}, {tostring(cz)}, {tostring(rot)})`, cOk, cWhy, res)
	end
	-- `held` = { items, decor, rot0 }: layouts with the moved item left out (the client's cached form); the verdict with
	-- candidate.held must be the plain verdict
	local heldCases, heldSame = 0, 0
	local function moveCase(sc: any, tag: string, kind: any, id: any, fromCx: number, fromCz: number, cx: any, cz: any, rot: any, items: any?, decor: any?, held: any?): boolean
		local cOk, cWhy = PlaceCheck.verdict(sc.view, { mode = "move", kind = kind, id = id, cx = cx, cz = cz, rot = rot, fromCx = fromCx, fromCz = fromCz }, nil, items, decor)
		if held then
			local hOk, hWhy = PlaceCheck.verdict(sc.view, { mode = "move", kind = kind, id = id, cx = cx, cz = cz, rot = rot, fromCx = fromCx, fromCz = fromCz,
				held = true, rot0 = held.rot0 }, nil, held.items, held.decor)
			heldCases += 1
			if hOk == cOk and hWhy == cWhy then
				heldSame += 1
			end
		end
		local res = ask(sc, "Move", { fromCx = fromCx, fromCz = fromCz, cx = cx, cz = cz, rot = rot, id = id, kind = kind }, cOk)
		return tally(`{tag} move {tostring(id)} ({fromCx}, {fromCz}) -> ({tostring(cx)}, {tostring(cz)}, {tostring(rot)})`, cOk, cWhy, res)
	end

	-- poses ------------------------------------------------------------------------------------------------------------
	local function things(profile: any): { any }
		local out = {}
		for _, pair in { { profile.plot.items, "building" }, { profile.plot.decor, "decor" } } do
			for _, it in pair[1] do
				if type(it) == "table" and type(it.id) == "string" then
					local cx, cz, rot = Footprint.pose(it)
					if Footprint.valid(cx, cz, rot) then
						table.insert(out, { kind = pair[2], id = it.id, cx = cx, cz = cz, rot = rot })
					end
				end
			end
		end
		return out
	end
	local function uniformPose(): (number, number)
		return randInt((MAX.x0 - 1) * 16, (MAX.x1 + 2) * 16) / 16, randInt((MAX.z0 - 1) * 16, (MAX.z1 + 2) * 16) / 16
	end
	local function edgePose(b: any): (number, number)
		local side = randInt(1, 4)
		local along = if side <= 2 then randInt(b.z0 * 16, (b.z1 + 1) * 16) / 16 else randInt(b.x0 * 16, (b.x1 + 1) * 16) / 16
		local off = randInt(-12, 12) / 16
		if side == 1 then
			return b.x0 + off, along
		elseif side == 2 then
			return b.x1 + 1 + off, along
		elseif side == 3 then
			return along, b.z0 + off
		end
		return along, b.z1 + 1 + off
	end
	local function nearPose(list: { any }, b: any): (number, number)
		if #list == 0 then
			return edgePose(b)
		end
		local t = list[randInt(1, #list)]
		return t.cx + randInt(-20, 20) / 16, t.cz + randInt(-20, 20) / 16
	end

	-- give the plot what the sweeps place: copies of every decoration size and of BUILD / BUILD2, none of the *_NONE ids
	local function equip(p: any)
		p.storage[BUILD] = (p.storage[BUILD] or 0) + 3
		p.storage[BUILD2] = (p.storage[BUILD2] or 0) + 3
		p.storage[BUILD_NONE] = nil
		local placed: { [string]: number } = {}
		for _, d in p.plot.decor do
			if type(d) == "table" and type(d.id) == "string" then
				placed[d.id] = (placed[d.id] or 0) + 1
			end
		end
		for _, id in sizeIds do
			p.decorOwned[id] = (placed[id] or 0) + 2
		end
		p.decorOwned[DECOR_NONE] = nil
		p.decorOwned[DECOR_USED] = placed[DECOR_USED] -- every copy placed (nil when none is)
	end

	-- the three sweeps on one plot --------------------------------------------------------------------------------------
	local function sweep(name: string, profile: any)
		equip(profile)
		local sc = scene(profile)
		local b = Land.bounds(Land.level(profile, Tuning), Tuning)
		local list = things(profile)
		local items, decor = PlaceCheck.layout(sc.view)
		local before, beforeAgreed = cases, agreed

		-- 1. place sweep
		local ids: { { any } } = { { "building", BUILD } }
		for _, id in sizeIds do
			table.insert(ids, { "decor", id })
		end
		for _, e in ids do
			local kind, id = e[1], e[2]
			rotSeen[id] = rotSeen[id] or {}
			for step = 0, 23 do
				local rot = step * 15
				rotSeen[id][rot] = true
				local nx, nz = nearPose(list, b)
				placeCase(sc, name, kind, id, nx, nz, rot, items, decor)
				local ux, uz
				if step % 2 == 0 then
					ux, uz = uniformPose()
				else
					ux, uz = edgePose(b)
				end
				placeCase(sc, name, kind, id, ux, uz, rot, items, decor)
			end
		end
		local placeCases = cases - before

		-- 2. ownership and shape, at poses that are sometimes on the land and sometimes not (what is reported first)
		for _ = 1, 4 do
			local x, z = nearPose(list, b)
			local rot = randInt(0, 23) * 15
			placeCase(sc, name, "decor", DECOR_NONE, x, z, rot, items, decor)
			placeCase(sc, name, "decor", DECOR_USED, x, z, rot, items, decor)
			placeCase(sc, name, "building", BUILD_NONE, x, z, rot, items, decor)
			placeCase(sc, name, "building", "no_such_building", x, z, rot, items, decor)
			placeCase(sc, name, "decor", "no_such_decor", x, z, rot, items, decor)
			placeCase(sc, name, "building", sizeIds[1], x, z, rot, items, decor) -- a decor id asked as a building
			placeCase(sc, name, "decor", BUILD, x, z, rot, items, decor) -- a building id asked as decor
			placeCase(sc, name, "tree", BUILD, x, z, rot, items, decor)
			placeCase(sc, name, nil, BUILD, x, z, rot, items, decor)
			placeCase(sc, name, "building", 5, x, z, rot, items, decor)
			placeCase(sc, name, "decor", sizeIds[randInt(1, #sizeIds)], x + 1 / 32, z, rot, items, decor) -- off the lattice
			placeCase(sc, name, "building", BUILD, x, z, rot + 7, items, decor) -- not a 15-degree step
			placeCase(sc, name, "building", BUILD, x, z, 360, items, decor)
			placeCase(sc, name, "building", BUILD, x, z, nil, items, decor) -- turn omitted = 0
		end
		do
			local x, z = nearPose(list, b)
			placeCase(sc, name, "building", BUILD, 0 / 0, z, 0, items, decor)
			placeCase(sc, name, "building", BUILD, x, math.huge, 0, items, decor)
			placeCase(sc, name, "decor", sizeIds[1], "3.5", z, 0, items, decor)
		end

		-- 3. move sweep
		local picks = {}
		local pool = table.clone(list)
		while #picks < 8 and #pool > 0 do
			table.insert(picks, table.remove(pool, randInt(1, #pool)))
		end
		local moveBefore = cases
		for _, t in picks do
			local hi, hd = PlaceCheck.layout(sc.view, nil, t.cx, t.cz)
			local held = { items = hi, decor = hd, rot0 = t.rot }
			moveCase(sc, name, t.kind, t.id, t.cx, t.cz, t.cx, t.cz, t.rot, items, decor, held) -- back exactly where it stands
			moveCase(sc, name, t.kind, t.id, t.cx, t.cz, t.cx, t.cz, nil, items, decor, held) -- the same, turn omitted
			for step = 0, 23 do
				moveCase(sc, name, t.kind, t.id, t.cx, t.cz, t.cx, t.cz, step * 15, items, decor, held) -- rotate in place
			end
			for k = 1, 6 do
				local x, z
				if k <= 3 then
					x, z = nearPose(list, b)
				elseif k <= 5 then
					x, z = uniformPose()
				else
					x, z = edgePose(b)
				end
				moveCase(sc, name, t.kind, t.id, t.cx, t.cz, x, z, randInt(0, 23) * 15, items, decor, held)
			end
			moveCase(sc, name, t.kind, t.id, t.cx, t.cz, t.cx + 1 / 16, t.cz, nil, items, decor, held) -- a nudge, turn kept
			moveCase(sc, name, t.kind, t.id, t.cx, t.cz, t.cx + 1 / 32, t.cz, t.rot, items, decor, held) -- off the lattice
			moveCase(sc, name, t.kind, t.id, t.cx, t.cz, t.cx, t.cz, t.rot + 5, items, decor, held) -- not a 15-degree step
			moveCase(sc, name, t.kind, "not_" .. t.id, t.cx, t.cz, t.cx, t.cz, t.rot, items, decor) -- wrong_item
			moveCase(sc, name, if t.kind == "decor" then "building" else "decor", t.id, t.cx, t.cz, t.cx, t.cz, t.rot, items, decor) -- wrong_item
			moveCase(sc, name, nil, nil, t.cx, t.cz, t.cx, t.cz, t.rot, items, decor) -- no id / kind given
		end
		do
			local x, z = uniformPose()
			moveCase(sc, name, "building", BUILD, x + 1 / 32, z, 3.5, 3.5, 0, items, decor) -- nothing_there (off-lattice origin)
			moveCase(sc, name, "building", BUILD, MAX.x1 + 3.5, MAX.z1 + 3.5, 3.5, 3.5, 0, items, decor) -- nothing_there
		end

		local n = cases - before
		check(`{name}: {n} cases agree ({placeCases} place sweep, {cases - moveBefore} move, {#list} things on the plot)`, agreed - beforeAgreed == n, `{n - (agreed - beforeAgreed)} differ`)
		check(`{name}: every refused request left the profile exactly as it was`, sc.dirty == 0 and deepEqual(sc.work, sc.pristine), `{sc.dirty} accepted by the server only`)
	end

	---------------------------------------------------------------- A. fixture plots
	local names = {}
	for k in Fx.saves do
		table.insert(names, k)
	end
	table.sort(names)
	local window = Shared.Shop and Shared.Shop.windowIndex and Shared.Shop.windowIndex(NOW, Tuning) or 0
	local fixtureCount = 0
	run("fixtures", function()
		for _, name in names do
			local saved = Fx.saves[name](NOW - 200, window)
			if type(saved) ~= "table" or type(saved.plot) ~= "table" then
				continue
			end
			local p = deepCopy(saved)
			uidN = 0
			Rules.onLoad(p, NOW, ctx(NOW))
			fixtureCount += 1
			sweep("fixture " .. name, p)
		end
	end)
	check(`fixtures: {fixtureCount} saves swept`, fixtureCount >= 30, fixtureCount)
	local T_FIXTURES = os.clock()

	---------------------------------------------------------------- B. dense plots built through the server
	local function basePlot(level: number, roads: boolean): any
		local p = deepCopy(Fx.econBase(NOW - 200))
		p.land = { level = level }
		Rules.onLoad(p, NOW, ctx(NOW))
		p.storage = {}
		p.decorOwned = {}
		if roads then
			local b = Land.bounds(level, Tuning)
			local set = {}
			local rowZ, colX = randInt(b.z0 + 1, b.z1 - 1), randInt(b.x0 + 1, b.x1 - 1)
			for x = b.x0, b.x1 do
				set[Roads.index(x, rowZ) :: number] = true
			end
			for z = b.z0, b.z1 do
				if rand() < 0.6 then
					set[Roads.index(colX, z) :: number] = true
				end
			end
			p.plot.roads = Roads.encode(set)
		end
		return p
	end
	-- `fill` = placement attempts per land cell (1.6: close to as full as random poses get; 0.5: room left)
	local function densePlot(level: number, fill: number?): any
		local p = basePlot(level, true)
		local b = Land.bounds(level, Tuning)
		local allIds = Buildings.order
		local tries = math.floor((b.x1 - b.x0 + 1) * (b.z1 - b.z0 + 1) * (fill or 1.6))
		for i = 1, tries do
			local decor = i % 3 == 0 and #p.plot.decor < 30
			local id = if decor then sizeIds[randInt(1, #sizeIds)] else allIds[randInt(1, #allIds)]
			local kind = if decor then "decor" else "building"
			local cx, cz, rot = randInt(b.x0 * 16, (b.x1 + 1) * 16) / 16, randInt(b.z0 * 16, (b.z1 + 1) * 16) / 16, randInt(0, 23) * 15
			if i % 2 == 0 then
				cx, cz, rot = Footprint.quantizeFor(id, kind, cx, cz, rot, "snap") -- half of them where Snap mode puts them
			end
			if decor then
				p.decorOwned[id] = (p.decorOwned[id] or 0) + 1
			else
				p.storage[id] = (p.storage[id] or 0) + 1
			end
			local r = Rules.apply(p, "Place", { kind = kind, id = id, cx = cx, cz = cz, rot = rot }, ctx(NOW))
			if not r.ok then
				if decor then
					p.decorOwned[id] -= 1
				else
					p.storage[id] = if p.storage[id] > 1 then p.storage[id] - 1 else nil
				end
			end
		end
		return p
	end
	local denseCount, denseThings = 0, 0
	run("dense plots", function()
		for level = 1, Land.count(Tuning) do
			local p = densePlot(level)
			denseCount += 1
			denseThings += #p.plot.items + #p.plot.decor
			check(`dense level {level}: the server placed {#p.plot.items} buildings and {#p.plot.decor} decorations around its roads`, #p.plot.items >= 20 and #p.plot.decor >= 10 and p.plot.roads ~= nil,
				`{#p.plot.items} / {#p.plot.decor}`)
			sweep("dense level " .. level, p)
		end
	end)
	check(`dense plots: one per land level ({denseCount}), {denseThings} things placed by the server`, denseCount == Land.count(Tuning))
	local T_DENSE = os.clock()

	---------------------------------------------------------------- C. the cap
	run("cap", function()
		local p = basePlot(2, false)
		local b = Land.bounds(2, Tuning)
		p.decorOwned = { lamp_post = 60, bench = 5 }
		p.storage = { [BUILD] = 2 }
		-- 39 lamp posts on their snap slots along the first rows
		local n = 0
		for z = b.z0, b.z0 + 3 do
			for x = b.x0, b.x1 do
				if n < 39 then
					local cx, cz = Footprint.quantizeFor("lamp_post", "decor", x + 0.3, z + 0.3, 0, "snap")
					local r = Rules.apply(p, "Place", { kind = "decor", id = "lamp_post", cx = cx, cz = cz, rot = 0 }, ctx(NOW))
					if r.ok then
						n += 1
					end
				end
			end
		end
		check("cap: 39 decorations stand", #p.plot.decor == 39, #p.plot.decor)
		local free = { cx = 3.25, cz = 5.125 }
		local sc = scene(p)
		local before, beforeAgreed = cases, agreed
		local ok39 = { PlaceCheck.verdict(sc.view, { mode = "place", kind = "decor", id = "bench", cx = free.cx, cz = free.cz, rot = 0 }) }
		check("cap: with 39 the ghost says a 40th fits", ok39[1] == true, ok39[2])
		placeCase(sc, "cap 39", "decor", "bench", free.cx, free.cz, 0)
		-- the 40th lands; now the plot is full
		local r40 = Rules.apply(p, "Place", { kind = "decor", id = "bench", cx = free.cx, cz = free.cz, rot = 0 }, ctx(NOW))
		check("cap: the 40th is placed", r40.ok and #p.plot.decor == 40, r40.err)
		sc = scene(p)
		local full = { PlaceCheck.verdict(sc.view, { mode = "place", kind = "decor", id = "bench", cx = 5.25, cz = 5.125, rot = 0 }) }
		check("cap: with 40 the ghost says decor_full BEFORE the request is sent", full[1] == false and full[2] == "decor_full", full[2])
		placeCase(sc, "cap 40", "decor", "bench", 5.25, 5.125, 0) -- decor_full
		placeCase(sc, "cap 40", "decor", "lamp_post", 5.0625, 6.0625, 0) -- decor_full
		placeCase(sc, "cap 40", "decor", "bench", free.cx, free.cz, 0) -- on the 40th: decor_full comes before overlap
		placeCase(sc, "cap 40", "decor", "bench", MAX.x1 + 3.5, 5.5, 0) -- outside_plot comes first
		placeCase(sc, "cap 40", "decor", "bench", b.x1 + 2.5, 5.5, 0) -- locked_land comes first
		placeCase(sc, "cap 40", "decor", "bench", 5.25, 5.13, 0) -- bad_pose comes first
		placeCase(sc, "cap 40", "decor", DECOR_NONE, 5.25, 5.125, 0) -- not_owned comes first
		placeCase(sc, "cap 40", "decor", "no_such_decor", 5.25, 5.125, 0) -- bad_id comes first
		placeCase(sc, "cap 40", "building", BUILD, 5.5, 5.5, 0) -- buildings are not capped
		moveCase(sc, "cap 40", "decor", "bench", free.cx, free.cz, 5.25, 5.125, 90) -- moving a decoration is not capped
		moveCase(sc, "cap 40", "decor", "bench", free.cx, free.cz, free.cx, free.cz, 90) -- nor is turning it in place
		for _ = 1, 60 do
			local x, z = nearPose(things(p), b)
			placeCase(sc, "cap 40", "decor", if rand() < 0.5 then "bench" else "lamp_post", x, z, randInt(0, 23) * 15)
		end
		check(`cap: {cases - before} cases around the cap agree`, agreed - beforeAgreed == cases - before, `{(cases - before) - (agreed - beforeAgreed)} differ`)
		check("cap: every refused request left the profile exactly as it was", sc.dirty == 0 and deepEqual(sc.work, sc.pristine))
		check("cap: decor_full was answered by the server in these cases", (byReason.decor_full or 0) >= 10, byReason.decor_full)
	end)

	---------------------------------------------------------------- D. pending stand-ins
	-- The client checks against the layout as it WILL be once the requests it already sent are answered. Here the view
	-- is the plot before those requests, `pending` holds them, and the server is asked on a profile that has applied them.
	run("pending", function()
		local before, beforeAgreed = cases, agreed
		local rounds, built = 0, 0
		for level = 1, 3 do
			local p0 = densePlot(level, 0.5)
			p0.storage = { [BUILD] = 1, [BUILD2] = 6 }
			for _, id in sizeIds do
				p0.decorOwned[id] = (p0.decorOwned[id] or 0) + 3
			end
			local view0 = Rules.publicState(p0, NOW)
			local b = Land.bounds(level, Tuning)
			local list = things(p0)
			local onceOk, ignoredOk, roundsHere = true, true, 0
			for _ = 1, 8 do
				rounds += 1
				local server = deepCopy(p0)
				local pending = {}
				-- job 1: place the only copy of BUILD somewhere the ghost accepts
				local j1: any = nil
				for _ = 1, 80 do
					local x, z = randInt(b.x0 * 16, (b.x1 + 1) * 16) / 16, randInt(b.z0 * 16, (b.z1 + 1) * 16) / 16
					local rot = randInt(0, 23) * 15
					if PlaceCheck.verdict(view0, { mode = "place", kind = "building", id = BUILD, cx = x, cz = z, rot = rot }, pending) then
						j1 = { action = "Place", kind = "building", id = BUILD, cx = x, cz = z, rot = rot, state = "confirming" }
						break
					end
				end
				if not j1 then
					continue
				end
				local r1 = Rules.apply(server, "Place", { kind = j1.kind, id = j1.id, cx = j1.cx, cz = j1.cz, rot = j1.rot }, ctx(NOW))
				table.insert(pending, j1)
				-- job 2: move something that stands there to a pose the ghost accepts with job 1 pending
				local t = list[randInt(1, #list)]
				local j2: any = nil
				for _ = 1, 80 do
					local x, z = randInt(b.x0 * 16, (b.x1 + 1) * 16) / 16, randInt(b.z0 * 16, (b.z1 + 1) * 16) / 16
					local rot = randInt(0, 23) * 15
					if PlaceCheck.verdict(view0, { mode = "move", kind = t.kind, id = t.id, cx = x, cz = z, rot = rot, fromCx = t.cx, fromCz = t.cz }, pending) then
						j2 = { action = "Move", kind = t.kind, id = t.id, cx = x, cz = z, rot = rot, fromCx = t.cx, fromCz = t.cz, state = "confirming" }
						break
					end
				end
				local r2: any = { ok = true }
				if j2 then
					r2 = Rules.apply(server, "Move", { fromCx = j2.fromCx, fromCz = j2.fromCz, cx = j2.cx, cz = j2.cz, rot = j2.rot, id = j2.id, kind = j2.kind }, ctx(NOW))
					table.insert(pending, j2)
				end
				if not (r1.ok and r2.ok) then
					check(`pending level {level}: the server accepted what the ghost accepted with requests pending`, false, `{tostring(r1.err)} {tostring(r2.err)}`)
					continue
				end
				built += 1
				local pristine = deepCopy(server)
				local items, decor = PlaceCheck.layout(view0, pending)
				local function both(tag: string, cand: any, action: string, payload: any)
					local cOk, cWhy = PlaceCheck.verdict(view0, cand, pending, items, decor)
					local res = Rules.apply(if cOk then deepCopy(pristine) else server, action, payload, ctx(NOW))
					if not cOk and res.ok then
						server = deepCopy(pristine)
					end
					tally(`pending level {level} {tag}`, cOk, cWhy, res)
				end
				local spots = { { j1.cx, j1.cz }, { j1.cx + 0.5, j1.cz } }
				if j2 then
					table.insert(spots, { j2.cx, j2.cz }) -- the pending Move's target: taken
					table.insert(spots, { j2.fromCx, j2.fromCz }) -- its origin: free again
					table.insert(spots, { j2.fromCx + 0.25, j2.fromCz + 0.25 })
				end
				for _ = 1, 5 do
					table.insert(spots, { randInt(b.x0 * 16, (b.x1 + 1) * 16) / 16, randInt(b.z0 * 16, (b.z1 + 1) * 16) / 16 })
				end
				for _, s in spots do
					local rot = randInt(0, 23) * 15
					local did = sizeIds[randInt(1, #sizeIds)]
					both("place decor", { mode = "place", kind = "decor", id = did, cx = s[1], cz = s[2], rot = rot }, "Place", { kind = "decor", id = did, cx = s[1], cz = s[2], rot = rot })
					both("place 2nd building", { mode = "place", kind = "building", id = BUILD2, cx = s[1], cz = s[2], rot = rot }, "Place", { kind = "building", id = BUILD2, cx = s[1], cz = s[2], rot = rot })
					-- the only copy of BUILD is in the pending request: none left
					both("place the spent copy", { mode = "place", kind = "building", id = BUILD, cx = s[1], cz = s[2], rot = rot }, "Place", { kind = "building", id = BUILD, cx = s[1], cz = s[2], rot = rot })
					-- move the building that is still a stand-in
					both("move the stand-in", { mode = "move", kind = "building", id = BUILD, cx = s[1], cz = s[2], rot = rot, fromCx = j1.cx, fromCz = j1.cz },
						"Move", { fromCx = j1.cx, fromCz = j1.cz, cx = s[1], cz = s[2], rot = rot, id = BUILD, kind = "building" })
					if j2 then
						-- the moved thing is addressed at its NEW pose; its old pose holds nothing
						both("move the moved thing", { mode = "move", kind = j2.kind, id = j2.id, cx = s[1], cz = s[2], rot = rot, fromCx = j2.cx, fromCz = j2.cz },
							"Move", { fromCx = j2.cx, fromCz = j2.cz, cx = s[1], cz = s[2], rot = rot, id = j2.id, kind = j2.kind })
						both("move from the old pose", { mode = "move", kind = j2.kind, id = j2.id, cx = s[1], cz = s[2], rot = rot, fromCx = j2.fromCx, fromCz = j2.fromCz },
							"Move", { fromCx = j2.fromCx, fromCz = j2.fromCz, cx = s[1], cz = s[2], rot = rot, id = j2.id, kind = j2.kind })
					end
				end
				-- "swapping": the view already shows the pending requests; they must not be counted twice
				local view1 = Rules.publicState(pristine, NOW)
				local swapping = {}
				for _, j in pending do
					local c = table.clone(j)
					c.state = "swapping"
					table.insert(swapping, c)
				end
				local i1, d1 = PlaceCheck.layout(view1, swapping)
				local i0, d0 = PlaceCheck.layout(view1)
				onceOk = onceOk and #i1 == #i0 and #d1 == #d0 and #i1 == #pristine.plot.items and #d1 == #pristine.plot.decor
				-- a finished or refused job (any other state) is ignored
				local done = table.clone(j1)
				done.state = "done"
				local i2 = PlaceCheck.layout(view0, { done })
				ignoredOk = ignoredOk and #i2 == #p0.plot.items
				roundsHere += 1
			end
			check(`pending level {level}: a request the view already shows is not counted twice ({roundsHere} rounds)`, onceOk and roundsHere > 0)
			check(`pending level {level}: a job that is not waiting any more is ignored`, ignoredOk and roundsHere > 0)
		end
		check(`pending: {built} of {rounds} rounds built two pending requests; {cases - before} cases agree with the server that applied them`,
			built >= 12 and agreed - beforeAgreed == cases - before, `{(cases - before) - (agreed - beforeAgreed)} differ`)
		-- available(): pending Place requests use up copies
		local v = { storage = { [BUILD] = 2 }, inventory = { decor = { { id = "bench", count = 1, owned = 3, placed = 2 } } }, items = {}, decor = {} }
		check("pending: available counts storage / inventory minus pending Place requests", PlaceCheck.available(v, "building", BUILD) == 2
			and PlaceCheck.available(v, "building", BUILD, { { action = "Place", kind = "building", id = BUILD, state = "confirming" } }) == 1
			and PlaceCheck.available(v, "building", BUILD, { { action = "Move", kind = "building", id = BUILD, state = "confirming" } }) == 2
			and PlaceCheck.available(v, "decor", "bench") == 1
			and PlaceCheck.available(v, "decor", "bench", { { action = "Place", kind = "decor", id = "bench" } }) == 0
			and PlaceCheck.available(v, "decor", "hedge") == 0 and PlaceCheck.available(v, "building", "oak_tree") == 0)
		-- layout(skip): the caller's own item left out
		local p = basePlot(1, false)
		p.plot.items = { { id = BUILD, x = 3, z = 4, r = 0 }, Footprint.write({ id = BUILD2 }, 5.25, 5.5, 30) }
		local vw = Rules.publicState(p, NOW)
		local li = PlaceCheck.layout(vw, nil, 5.25, 5.5)
		local la = PlaceCheck.layout(vw)
		check("pending: layout entries carry an explicit pose and kind; skip leaves one item out", #la == 2 and #li == 1 and li[1].id == BUILD and li[1].cx == 3.5
			and li[1].cz == 4.5 and li[1].rot == 0 and li[1].kind == "building" and la[2].rot == 30 and la[2].x == 5 and la[2].z == 5)
	end)

	---------------------------------------------------------------- E. words
	run("words", function()
		local p = basePlot(1, false)
		p.plot.roads = Roads.encode({ [Roads.index(0, 2) :: number] = true })
		p.plot.items = { { id = BUILD, x = 3, z = 4, r = 0 } }
		p.plot.decor = { Footprint.write({ id = "hedge" }, 6.25, 6.125, 0) }
		p.decorOwned = { hedge = 1, bench = 2 }
		p.storage = { [BUILD2] = 1 }
		local view = Rules.publicState(p, NOW)
		local function say(cand: any): (boolean, string?, string?, any)
			return PlaceCheck.classify(view, cand)
		end
		local ok, why, words, blk = say({ mode = "place", kind = "decor", id = "bench", cx = 3.5, cz = 4.5, rot = 0 })
		check("words: a bench on a building -> overlap, Too close to the <name>, blocker = that building", ok == false and why == "overlap"
			and words == "Too close to the " .. Buildings.byId[BUILD].name and type(blk) == "table" and blk.kind == "building" and blk.item.id == BUILD and blk.item.cx == 3.5, words)
		ok, why, words, blk = say({ mode = "place", kind = "decor", id = "bench", cx = 6.25, cz = 6.25, rot = 0 })
		check("words: a bench on a hedge -> Too close to the Hedge", ok == false and why == "overlap" and words == "Too close to the Hedge" and blk.kind == "decor" and blk.item.id == "hedge", words) -- M15 FX1: decorations are named
		ok, why, words = say({ mode = "place", kind = "decor", id = "bench", cx = 1.25, cz = 6.125, rot = 0 })
		check("words: a free spot -> Fits", ok == true and why == nil and words == "Fits", words)
		ok, why, words = say({ mode = "place", kind = "building", id = BUILD2, cx = MAX.x1 + 3.5, cz = 4.5, rot = 0 })
		check("words: off the plot -> Off your plot", ok == false and why == "outside_plot" and words == Footprint.REASON_TEXT.outside_plot, words)
		ok, why, words = say({ mode = "place", kind = "building", id = BUILD2, cx = MAX.x1 + 0.5, cz = 4.5, rot = 0 })
		check("words: land not bought -> Buy this land first", ok == false and why == "locked_land" and words == Footprint.REASON_TEXT.locked_land, words)
		ok, why, words = say({ mode = "place", kind = "decor", id = "hedge", cx = 1.25, cz = 6.125, rot = 0 })
		check("words: no copy left -> not_owned, no words here (the client uses the server refusal's words)", ok == false and why == "not_owned" and words == nil, words)
		ok, why, words = say({ mode = "place", kind = "building", id = BUILD, cx = 1.5, cz = 6.5, rot = 0 })
		check("words: not in storage -> not_in_storage, no words here", ok == false and why == "not_in_storage" and words == nil, words)
		-- the road cell (0, 2) of this plot
		ok, why, words, blk = say({ mode = "place", kind = "decor", id = "bench", cx = 0.25, cz = 2.125, rot = 0 })
		check("words: on a road -> road, Keep the road clear, blocker = the road cell", ok == false and why == "road" and words == Footprint.REASON_TEXT.road and blk.kind == "road", words)
		check("words: verdict refuses a candidate that is not a table", (PlaceCheck.verdict(view, nil)) == false)
	end)

	---------------------------------------------------------------- totals
	local elapsed = os.clock() - T_START
	check(`total: {cases} cases, ghost and server agree on all of them`, agreed == cases and cases >= 20000, `{cases - agreed} differ: ` .. table.concat(firstDiffs, " | "))
	check(`held: a move checked against layouts that leave the held item out gives the plain verdict ({heldCases} cases)`, heldSame == heldCases and heldCases >= 5000, heldCases - heldSame)
	local turnsOk, turnsBad = true, ""
	for _, id in sizeIds do
		for step = 0, 23 do
			if not (rotSeen[id] and rotSeen[id][step * 15]) then
				turnsOk, turnsBad = false, `{id} {step * 15}`
			end
		end
	end
	check(`coverage: every distinct decoration size ({#sizeIds}) and a building at every 15-degree turn`, turnsOk and #sizeIds >= 5 and rotSeen[BUILD] ~= nil, turnsBad)
	local want = { "ok", "bad_pose", "outside_plot", "locked_land", "overlap", "road", "bad_id", "not_in_storage", "not_owned", "decor_full", "bad_kind", "nothing_there", "wrong_item" }
	local tallyLine = {}
	for _, r in want do
		check(`coverage: the server answered "{r}" in at least 20 cases`, (byReason[r] or 0) >= 20, byReason[r])
		table.insert(tallyLine, `{r} {byReason[r] or 0}`)
	end
	local others = {}
	for r in byReason do
		if not table.find(want, r) then
			table.insert(others, r)
		end
	end
	check("coverage: the server answered with no other code", #others == 0, table.concat(others, ", "))
	table.insert(lines, "INFO server answers: " .. table.concat(tallyLine, ", "))
	table.insert(lines, string.format("INFO %d cases in %.2f s (fixtures %.2f s, dense plots %.2f s, cap + pending + words %.2f s)", cases, elapsed,
		T_FIXTURES - T_START, T_DENSE - T_FIXTURES, os.clock() - T_DENSE))
	check("run time under 20 s", elapsed < 20, elapsed)

	table.insert(lines, 1, `PlacementAgreeSpec: {passed} passed, {failed} failed`)
	return { passed = passed, failed = failed, lines = lines }
end
