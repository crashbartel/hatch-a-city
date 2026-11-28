--!nonstrict
-- SnapCheck (M15 Part A, worker W6; docs/m15/W6_client_snap.md). STUDIO ONLY debug checks for the client's Snap slots
-- (Footprint.snapStep / quantizeFor through Placement) and for the ghost's verdict (Shared.PlaceCheck through
-- Placement.classify) against the running server on those fine slots. Nothing here runs in a live game:
-- HAC_ClientDebug "snap", sub, ... (HACClient.client.luau, W6's marked block) calls SnapCheck.debug.
--
--   "invariants", n, seed, ids   n seeded Snap ghosts per id (ids: a list or "a,b,c"; default bench, lamp_post, hedge,
--                                picket_fence, flowerbed, path and the first building in storage): the start pose is the
--                                item's slot centre (Footprint.onSnap), an arrow step moves exactly one slot per axis, a
--                                quarter turn re-snaps onto the turned slots and four turns come back, Free keeps the
--                                pose, Snap again keeps it. Client only: nothing is sent.
--   "near", n, seed, id, moves   n seeded Snap poses on the item's slots within 1.25 cells of what stands on the plot
--                                (items, decor, road cells): the ghost's verdict and reason against the server's answer
--                                to the same Place (placed ones are stored again). With `moves` = true each placed one is
--                                also picked up (Placement.begin move), aimed at a second seeded slot and the ghost's
--                                Move verdict compared with the server's Move answer (then moved back and stored).
--   "fill", id, upTo             places copies of `id` (owned) on free slot centres until upTo decorations stand
--                                (server requests); returns how many stand
--   "clear", id                  stores every placed decoration of `id` (server requests)
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared")
local Footprint = require(Shared:WaitForChild("Footprint"))
local Buildings = require(Shared:WaitForChild("Buildings"))
local Grid = require(Shared:WaitForChild("Grid"))
local Roads = require(Shared:WaitForChild("Roads"))
local Client = script.Parent
local State = require(Client:WaitForChild("State"))

local SnapCheck = {}

local function kindOf(id: string): string
	return if Buildings.byId[id] then "building" else "decor"
end

local function cellCentre(cx: number, cz: number): boolean
	return cx - math.floor(cx) == 0.5 and cz - math.floor(cz) == 0.5
end

local function waitFor(pred: () -> boolean, timeout: number?): boolean
	local t0 = os.clock()
	while os.clock() - t0 < (timeout or 3) do
		if pred() then
			return true
		end
		task.wait(0.05)
	end
	return pred()
end

local function codeOf(reply: any): any
	if reply.ok == true then
		return false
	end
	return type(reply.result) == "table" and reply.result.reason or reply.err or "?"
end

local function storeAt(id: string, cx: number, cz: number): boolean
	local r = State.request("Store", { x = math.floor(cx), z = math.floor(cz), id = id, kind = kindOf(id), cx = cx, cz = cz }, "snapStore")
	if r.ok then
		waitFor(function()
			return State.itemAt(cx, cz) == nil
		end)
	end
	return r.ok == true
end

local function idList(P: any, ids: any): { string }
	if type(ids) == "string" then
		local out = {}
		for s in string.gmatch(ids, "[^,%s]+") do
			table.insert(out, s)
		end
		return out
	elseif type(ids) == "table" then
		return ids
	end
	local out = { "bench", "lamp_post", "hedge", "picket_fence", "flowerbed", "path" }
	for k, c in (State.state and State.state.storage) or {} do
		if (tonumber(c) or 0) > 0 then
			table.insert(out, k)
			break
		end
	end
	return out
end

local function invariants(P: any, n: number, seed: number, ids: any): any
	local rng = Random.new(seed)
	local x0, x1, z0, z1 = Grid.unpackBounds(P.ownBounds())
	local out = { cases = 0, fine = 0, fails = {}, per = {} }
	local function fail(t: any)
		if #out.fails < 30 then
			table.insert(out.fails, t)
		end
	end
	local was = P.poseMode
	for _, id in idList(P, ids) do
		local kind = kindOf(id)
		local per = { cases = 0, fine = 0, slots = {} }
		out.per[id] = per
		for i = 1, n do
			P.cancel(true)
			P.setMode("snap")
			-- inside the land by two cells, so a step never meets the edge clamp
			local cx = (x0 + 2) + rng:NextNumber() * math.max(0, (x1 - x0 - 3))
			local cz = (z0 + 2) + rng:NextNumber() * math.max(0, (z1 - z0 - 3))
			local rot = rng:NextInteger(0, 3) * 90
			P.begin({ kind = kind, id = id, cx = cx, cz = cz, rot = rot })
			local g = P.active
			if not g then
				fail({ id = id, i = i, err = "no ghost" })
				break
			end
			out.cases += 1
			per.cases += 1
			local ex, ez = Footprint.quantizeFor(id, kind, cx, cz, rot, "snap")
			if not (g.cx == ex and g.cz == ez and g.rot == rot and Footprint.onSnap(id, kind, g.cx, g.cz, g.rot)) then
				fail({ id = id, i = i, step = "start", want = { ex, ez, rot }, got = { g.cx, g.cz, g.rot } })
			end
			if not cellCentre(g.cx, g.cz) then
				out.fine += 1
				per.fine += 1
			end
			local sx, sz = Footprint.snapStep(id, kind, g.rot)
			per.slots[tostring(g.rot % 180)] = { sx, sz }
			-- one arrow step along +x, then +z, then back
			local bx, bz = g.cx, g.cz
			P.nudge(1, 0)
			if not (g.cx == bx + sx and g.cz == bz and Footprint.onSnap(id, kind, g.cx, g.cz, g.rot)) then
				fail({ id = id, i = i, step = "nudge x", from = { bx, bz }, slot = { sx, sz }, got = { g.cx, g.cz } })
			end
			P.nudge(0, 1)
			if not (g.cx == bx + sx and g.cz == bz + sz) then
				fail({ id = id, i = i, step = "nudge z", from = { bx, bz }, slot = { sx, sz }, got = { g.cx, g.cz } })
			end
			P.nudge(-1, -1)
			if not (g.cx == bx and g.cz == bz) then
				fail({ id = id, i = i, step = "nudge back", from = { bx, bz }, got = { g.cx, g.cz } })
			end
			-- turns: each lands on the turned slots; four come back
			for t = 1, 4 do
				P.rotate(1)
				-- a turn moves the centre by at most half the difference of the two slots (3/16 cell for a picket fence)
				local lim = math.abs(sx - sz) / 2 + 1e-9
				if not Footprint.onSnap(id, kind, g.cx, g.cz, g.rot) or math.abs(g.cx - bx) > lim or math.abs(g.cz - bz) > lim then
					fail({ id = id, i = i, step = "turn " .. t, from = { bx, bz, rot }, got = { g.cx, g.cz, g.rot } })
				end
			end
			if not (g.cx == bx and g.cz == bz and g.rot == rot) then
				fail({ id = id, i = i, step = "four turns", from = { bx, bz, rot }, got = { g.cx, g.cz, g.rot } })
			end
			P.setMode("free")
			if not (g.cx == bx and g.cz == bz) then
				fail({ id = id, i = i, step = "to free", got = { g.cx, g.cz } })
			end
			P.setMode("snap")
			if not (g.cx == bx and g.cz == bz and g.rot == rot) then
				fail({ id = id, i = i, step = "back to snap", got = { g.cx, g.cz, g.rot } })
			end
		end
	end
	P.cancel(true)
	P.setMode(was)
	out.ok = #out.fails == 0 and out.cases > 0
	return out
end

-- seeded slot poses near what stands on the plot
local function anchors(P: any): { { number } }
	local list = {}
	local s = State.state
	for _, src in { s and s.items or {}, s and s.decor or {} } do
		for _, it in src do
			local cx, cz = State.poseOf(it)
			if cx and cz then
				table.insert(list, { cx, cz })
			end
		end
	end
	local roads = s and type(s.plot) == "table" and s.plot.roads or nil
	local set = Roads.decode(roads)
	if next(set) ~= nil then
		local x0, x1, z0, z1 = Grid.unpackBounds(P.ownBounds())
		for x = x0 - 1, x1 + 1 do
			for z = z0 - 1, z1 + 1 do
				if Roads.has(set, x, z) then
					table.insert(list, { x + 0.5, z + 0.5 })
				end
			end
		end
	end
	return list
end

local function near(P: any, n: number, seed: number, id: string, moves: boolean): any
	local kind = kindOf(id)
	local rng = Random.new(seed)
	local out = { n = 0, agree = 0, placed = 0, refused = 0, fine = 0, codes = {}, blockers = 0, moves = 0, moveAgree = 0, mismatches = {} }
	local was = P.poseMode
	local an = anchors(P)
	if #an == 0 then
		return { ok = false, err = "nothing stands on the plot" }
	end
	local function pick(): (number, number, number)
		local p = an[rng:NextInteger(1, #an)]
		return p[1] + (rng:NextNumber() * 2.5 - 1.25), p[2] + (rng:NextNumber() * 2.5 - 1.25), rng:NextInteger(0, 3) * 90
	end
	for i = 1, n do
		P.cancel(true)
		P.setMode("snap")
		local cx, cz, rot = pick()
		P.begin({ kind = kind, id = id, cx = cx, cz = cz, rot = rot })
		local g = P.active
		if not g then
			table.insert(out.mismatches, { i = i, err = "no ghost" })
			break
		end
		local pose = { cx = g.cx, cz = g.cz, rot = g.rot }
		local valid, code, blocker = g.valid == true, g.reasonCode or false, g.blocker
		if not cellCentre(pose.cx, pose.cz) then
			out.fine += 1
		end
		if (code == "overlap" or code == "road") and blocker ~= nil then
			out.blockers += 1
		end
		P.cancel(true)
		local reply = State.request("Place", { kind = kind, id = id, cx = pose.cx, cz = pose.cz, rot = pose.rot }, "snapNear#" .. i)
		local sOk, sCode = reply.ok == true, codeOf(reply)
		out.n += 1
		local key = if sOk then "ok" else tostring(sCode)
		out.codes[key] = (out.codes[key] or 0) + 1
		if sOk == valid and (sOk or sCode == code) then
			out.agree += 1
		elseif #out.mismatches < 30 then
			table.insert(out.mismatches, { i = i, pose = pose, ghost = { valid = valid, code = code }, server = { ok = sOk, code = sCode } })
		end
		if sOk then
			out.placed += 1
			waitFor(function()
				return State.itemAt(pose.cx, pose.cz) ~= nil
			end)
			task.wait(0.1)
			local at = { cx = pose.cx, cz = pose.cz, rot = pose.rot }
			if moves then
				-- pick it up and aim it at another seeded slot near something
				local tx, tz, trot = pick()
				P.setMode("snap")
				P.begin({ mode = "move", kind = kind, id = id, fromCx = at.cx, fromCz = at.cz, cx = tx, cz = tz, rot = trot })
				local m = P.active
				if m and m.mode == "move" then
					local to = { cx = m.cx, cz = m.cz, rot = m.rot }
					local mValid, mCode = m.valid == true, m.reasonCode or false
					if not cellCentre(to.cx, to.cz) then
						out.fine += 1
					end
					P.cancel(true)
					task.wait(0.05)
					local r2 = State.request("Move", { fromCx = at.cx, fromCz = at.cz, cx = to.cx, cz = to.cz, rot = to.rot, id = id, kind = kind }, "snapMove#" .. i)
					local mOk, mSCode = r2.ok == true, codeOf(r2)
					out.moves += 1
					if mOk == mValid and (mOk or mSCode == mCode) then
						out.moveAgree += 1
					elseif #out.mismatches < 30 then
						table.insert(out.mismatches, { i = i, move = true, from = at, to = to, ghost = { valid = mValid, code = mCode }, server = { ok = mOk, code = mSCode } })
					end
					if mOk then
						waitFor(function()
							return State.itemAt(to.cx, to.cz) ~= nil
						end)
						task.wait(0.1)
						at = to
					end
				else
					P.cancel(true)
					table.insert(out.mismatches, { i = i, move = true, err = "no move ghost" })
				end
			end
			if not storeAt(id, at.cx, at.cz) then
				table.insert(out.mismatches, { i = i, err = "store back failed" })
				break
			end
		else
			out.refused += 1
		end
		task.wait(0.08)
	end
	P.cancel(true)
	P.setMode(was)
	out.ok = out.n == n and out.agree == out.n and out.moveAgree == out.moves
	return out
end

local function fill(P: any, id: string, upTo: number): any
	local x0, x1, z0, z1 = Grid.unpackBounds(P.ownBounds())
	local kind = kindOf(id)
	local sx, sz = Footprint.snapStep(id, kind, 0)
	local placed = 0
	for x = x0, x1 do
		for z = z0, z1 do
			for qx = 0, math.round(1 / sx) - 1 do
				for qz = 0, math.round(1 / sz) - 1 do
					if #((State.state and State.state.decor) or {}) >= upTo then
						return { standing = #State.state.decor, placed = placed }
					end
					local cx, cz = x + qx * sx + sx / 2, z + qz * sz + sz / 2
					local r = State.request("Place", { kind = kind, id = id, cx = cx, cz = cz, rot = 0 }, "snapFill")
					if r.ok then
						placed += 1
						waitFor(function()
							return State.itemAt(cx, cz) ~= nil
						end, 2)
					end
				end
			end
		end
	end
	return { standing = #((State.state and State.state.decor) or {}), placed = placed }
end

local function clear(id: string): any
	local n = 0
	local list = {}
	for _, d in (State.state and State.state.decor) or {} do
		if d.id == id then
			local cx, cz = State.poseOf(d)
			table.insert(list, { cx, cz })
		end
	end
	for _, p in list do
		if storeAt(id, p[1], p[2]) then
			n += 1
		end
	end
	return { stored = n, standing = #((State.state and State.state.decor) or {}) }
end

function SnapCheck.debug(sub: any, a1: any, a2: any, a3: any, a4: any): any
	if not RunService:IsStudio() then
		return nil
	end
	local P = require(Client:WaitForChild("Placement"))
	if sub == "invariants" then
		return invariants(P, math.clamp(math.floor(tonumber(a1) or 10), 1, 200), math.floor(tonumber(a2) or 6), a3)
	elseif sub == "near" then
		return near(P, math.clamp(math.floor(tonumber(a1) or 20), 1, 300), math.floor(tonumber(a2) or 6), if type(a3) == "string" then a3 else "bench", a4 == true)
	elseif sub == "fill" then
		return fill(P, if type(a1) == "string" then a1 else "lamp_post", math.floor(tonumber(a2) or 40))
	elseif sub == "clear" then
		return clear(if type(a1) == "string" then a1 else "lamp_post")
	end
	return nil
end

return SnapCheck
