--!strict
-- PlaceCheck (M15 A1 / A2, worker W1; docs/m15/W1_footprint_rules.md). Pure: no services, no state, no instances.
-- Lives at ReplicatedStorage.HAC.Shared.PlaceCheck.
--
-- What the ghost says about a candidate pose, decided from plain data, in the SAME order and with the SAME reason
-- codes as the server's Rules Place / Move handlers. src/tests/PlacementAgreeSpec.luau runs both on the same cases
-- (PlaceCheck on Rules.publicState(profile), then Rules.apply on a copy of the profile) and asserts the same ok and
-- the same reason. Until M15 this decision lived in the client (Placement.classify); it knew the footprint reasons
-- only, so the ghost said "Fits" for a 41st decoration and the server answered "decor_full".
--
-- view      = the table Rules.publicState gives the client (State.state). Read here: items, decor, storage,
--             inventory.decor ({id, count, owned, placed}), land.bounds, plot.roads. Nothing is written.
-- candidate = { mode = "place" | "move", kind = "building" | "decor", id, cx, cz, rot,
--               fromCx, fromCz,              (move: the pose the item stands on now; rot nil = keep its turn)
--               held, rot0 }                 (move, optional: see "held" below)
-- pending   = optional list of requests the server has not answered yet (the client's stand-ins):
--             { action = "Place" | "Move", kind, id, cx, cz, rot, fromCx?, fromCz?, state? }. An entry with a `state`
--             other than "confirming" / "swapping" is ignored, so the client may pass its job list as it is.
--
-- API
--   PlaceCheck.DECOR_CAP                                   = Decor.CAP (40)
--   PlaceCheck.layout(view, pending?, skipCx?, skipCz?) -> items, decor
--        the layout as the server will hold it once the pending requests land: view items at a pending Move's origin
--        are left out, pending targets are added (unless the view already shows them); the item at (skipCx, skipCz)
--        is left out too (callers that want "everything but the one in my hand"). Every entry is a fresh table
--        { kind, id, x, z, r, cx, cz, rot } (explicit pose).
--   PlaceCheck.available(view, kind, id, pending?) -> n    copies still to place: storage[id] (building) or
--        inventory.decor[id].count = owned - placed (decor), minus pending Place requests for the same kind and id
--   PlaceCheck.verdict(view, candidate, pending?, items?, decor?) -> ok, reason?, blocker?
--        `items` / `decor`: a PlaceCheck.layout computed once by a caller that checks many poses.
--        Place, in the server's order:
--          "bad_pose"                           the pose is not on the lattice (Footprint.valid)
--          "outside_plot" | "locked_land"       the rectangle against the land (no overlap test yet)
--          "bad_id" | "not_in_storage"          building: unknown id | no copy left in storage
--          "bad_id" | "not_owned" | "decor_full"   decor: unknown id | no copy left | DECOR_CAP decorations stand
--          "bad_kind"                           kind is neither
--          "overlap" | "road"                   Footprint.check against the layout (+ blocker, see Footprint)
--        Move, in the server's order:
--          "bad_pose"                           from / to not finite numbers
--          "nothing_there"                      no item stands at (fromCx, fromCz)
--          "wrong_item"                         another id / kind stands there (candidate.id / kind given)
--          "bad_pose"                           the target is not on the lattice
--          the Footprint.check reasons          with the moved item ignored (rotate / nudge in place)
--        held: a caller that passes `items` / `decor` with the moved item already LEFT OUT (PlaceCheck.layout with
--        skipCx / skipCz: the client caches that layout for its Likes hint) sets candidate.held = true and
--        candidate.rot0 = the turn the item stands at; the item is then taken from the candidate (kind, id) instead
--        of being looked up. Same answers as the plain form (the spec compares the two on every move case).
--        A Move back to exactly where the item stands (same centre, same turn) is ok at once, as in the client before.
--        The server has no such shortcut; on any layout the server itself accepts it gives the same answer (the spec
--        proves it on every fixture), because an item that stands somewhere already passed the same check there.
--   PlaceCheck.words(reason, blocker?) -> string?
--        the ghost card's words: "Fits" (reason nil), Footprint.blockerText(blocker) for "overlap", Footprint.REASON_TEXT
--        for the other footprint reasons; nil for a code this module has no words for (the client then uses
--        State.friendly(code), the words of the server's refusal, e.g. "decor_full").
--   PlaceCheck.classify(view, candidate, pending?, items?, decor?) -> ok, reason?, words?, blocker?
--
-- NOT decided here (they need things a view does not hold): "not_your_plot" (the ghost only exists on the own plot)
-- and the legacy cell request forms ({x, z, r}; the client always sends free poses).

local Buildings = require(script.Parent.Buildings)
local Decor = require(script.Parent.Decor)
local Footprint = require(script.Parent.Footprint)
local Land = require(script.Parent.Land)
local Grid = require(script.Parent.Grid)

local PlaceCheck = {}

PlaceCheck.DECOR_CAP = (Decor :: any).CAP or 40

local function finite(v: any): boolean
	return type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge
end

local function live(j: any): boolean
	return type(j) == "table" and (j.state == nil or j.state == "confirming" or j.state == "swapping")
end

local function samePose(ax: any, az: any, bx: any, bz: any): boolean
	return finite(ax) and finite(az) and finite(bx) and finite(bz) and math.abs(ax - bx) < 1e-4 and math.abs(az - bz) < 1e-4
end

local function entry(kind: string, id: any, cx: number, cz: number, rot: number): any
	local x, z, r = Footprint.legacy(cx, cz, rot)
	return { kind = kind, id = id, x = x, z = z, r = r, cx = cx, cz = cz, rot = rot }
end

function PlaceCheck.layout(view: any, pending: any?, skipCx: number?, skipCz: number?): ({ any }, { any })
	local items: { any }, decor: { any } = {}, {}
	local pend: { any } = {}
	if type(pending) == "table" then
		for _, j in pending do
			if live(j) then
				table.insert(pend, j)
			end
		end
	end
	local function gone(cx: number, cz: number): boolean
		if samePose(cx, cz, skipCx, skipCz) then
			return true
		end
		for _, j in pend do
			if j.action == "Move" and samePose(cx, cz, j.fromCx, j.fromCz) then
				return true
			end
		end
		return false
	end
	if type(view) == "table" then
		for _, kind in { "building", "decor" } do
			local src = if kind == "building" then view.items else view.decor
			if type(src) == "table" then
				for _, it in src do
					local cx, cz, rot = Footprint.pose(it)
					if finite(cx) and finite(cz) and finite(rot) and not gone(cx, cz) then
						table.insert(if kind == "building" then items else decor, entry(kind, it.id, cx, cz, rot))
					end
				end
			end
		end
	end
	for _, j in pend do
		if finite(j.cx) and finite(j.cz) and not samePose(j.cx, j.cz, skipCx, skipCz) then
			local list = if j.kind == "building" then items else decor
			local rot = if finite(j.rot) then j.rot else 0
			local dup = false
			for _, e in list do
				if e.id == j.id and samePose(e.cx, e.cz, j.cx, j.cz) and e.rot == rot then
					dup = true
					break
				end
			end
			if not dup then
				table.insert(list, entry(if j.kind == "building" then "building" else "decor", j.id, j.cx, j.cz, rot))
			end
		end
	end
	return items, decor
end

-- the inventory row of a decor id ({id, count, owned, placed}) or nil
local function decorRow(view: any, id: any): any
	local inv = if type(view) == "table" and type(view.inventory) == "table" then view.inventory.decor else nil
	if type(inv) == "table" then
		for _, e in inv do
			if type(e) == "table" and e.id == id then
				return e
			end
		end
	end
	return nil
end

function PlaceCheck.available(view: any, kind: any, id: any, pending: any?): number
	local n = 0
	if type(view) == "table" then
		if kind == "building" then
			local s = if type(view.storage) == "table" then view.storage[id] else nil
			n = if finite(s) then s else 0
		elseif kind == "decor" then
			local row = decorRow(view, id)
			if row ~= nil and finite(row.count) then
				n = row.count
			elseif row == nil and type(view.decorOwned) == "table" and finite(view.decorOwned[id]) then
				-- a view without the inventory rows (not publicState): owned minus placed
				n = view.decorOwned[id]
				for _, d in (if type(view.decor) == "table" then view.decor else {}) do
					if type(d) == "table" and d.id == id then
						n -= 1
					end
				end
			end
		end
	end
	if type(pending) == "table" then
		for _, j in pending do
			if type(j) == "table" and (j.state == nil or j.state == "confirming") and j.action == "Place" and j.kind == kind and j.id == id then
				n -= 1
			end
		end
	end
	return math.max(0, n)
end

-- a decor id the player may hold: in the catalogue, or owned (Rules.isDecorId)
local function isDecorId(view: any, id: any): boolean
	if type(id) ~= "string" then
		return false
	end
	if Decor.byId[id] ~= nil then
		return true
	end
	local row = decorRow(view, id)
	if row ~= nil then
		return finite(row.owned) and row.owned > 0
	end
	return type(view) == "table" and type(view.decorOwned) == "table" and finite(view.decorOwned[id]) and view.decorOwned[id] > 0
end

local EMPTY_PLOT = table.freeze({ items = table.freeze({}), decor = table.freeze({}) })

-- the owner's land as named bounds (view.land.bounds; the start land of level 1 when the view has none)
local function ownBounds(view: any): any
	local land = if type(view) == "table" then view.land else nil
	local b = if type(land) == "table" then land.bounds else nil
	local x0, x1, z0, z1 = Grid.unpackBounds(b)
	if x0 ~= nil then
		return { x0 = x0, x1 = x1, z0 = z0, z1 = z1 }
	end
	return Land.bounds(if type(land) == "table" and finite(land.level) then land.level else 1)
end

function PlaceCheck.verdict(view: any, cand: any, pending: any?, items: { any }?, decor: { any }?): (boolean, string?, any?)
	if type(cand) ~= "table" then
		return false, "bad_pose", nil
	end
	local its, dec = items, decor
	if its == nil or dec == nil then
		its, dec = PlaceCheck.layout(view, pending)
	end
	local bounds = ownBounds(view)
	local max = Land.maxBounds()
	local roads = if type(view) == "table" and type(view.plot) == "table" then view.plot.roads else nil
	local plot = { items = its, decor = dec, roads = roads }

	if cand.mode == "move" then
		local fromCx, fromCz, cx, cz = cand.fromCx, cand.fromCz, cand.cx, cand.cz
		if not (finite(fromCx) and finite(fromCz) and finite(cx) and finite(cz)) then
			return false, "bad_pose", nil
		end
		local found: any, foundKind: string? = nil, nil
		for _, pair in { { its, "building" }, { dec, "decor" } } do
			for _, e in pair[1] :: { any } do
				if Footprint.same(e, fromCx, fromCz) then
					found, foundKind = e, pair[2] :: string
					break
				end
			end
			if found then
				break
			end
		end
		local keepRot: any
		if found then
			if (cand.id ~= nil and cand.id ~= found.id) or (cand.kind ~= nil and cand.kind ~= foundKind) then
				return false, "wrong_item", nil
			end
			local _, _, r0 = Footprint.pose(found)
			keepRot = r0
		elseif cand.held == true and items ~= nil and decor ~= nil then
			-- the caller's layouts leave the item in the hand out: it is described by the candidate itself
			found = { id = cand.id }
			foundKind = if cand.kind == "decor" then "decor" else "building"
			keepRot = if cand.rot0 == nil then cand.rot else cand.rot0
		else
			return false, "nothing_there", nil
		end
		local rot = if cand.rot == nil then keepRot else cand.rot
		if not Footprint.valid(cx, cz, rot) then
			return false, "bad_pose", nil
		end
		if cx == fromCx and cz == fromCz and rot == keepRot then
			return true, nil, nil -- put back exactly where it stands
		end
		local w, d = Footprint.size(found.id, if foundKind == "decor" then "decor" else "building")
		return Footprint.check(plot, { cx = cx, cz = cz, rot = rot, w = w, d = d }, bounds, found, max)
	end

	-- place
	local kind, id = cand.kind, cand.id
	local cx, cz = cand.cx, cand.cz
	local rot = if cand.rot == nil then 0 else cand.rot
	if not Footprint.valid(cx, cz, rot) then
		return false, "bad_pose", nil
	end
	local w, d = Footprint.size(id, if kind == "decor" then "decor" else "building")
	local rect = { cx = cx, cz = cz, rot = rot, w = w, d = d }
	local inside, why = Footprint.check(EMPTY_PLOT, rect, bounds, nil, max)
	if not inside then
		return false, why or "bad_pose", nil
	end
	if kind == "building" then
		if type(id) ~= "string" or Buildings.byId[id] == nil then
			return false, "bad_id", nil
		end
		if PlaceCheck.available(view, kind, id, pending) <= 0 then
			return false, "not_in_storage", nil
		end
	elseif kind == "decor" then
		if not isDecorId(view, id) then
			return false, "bad_id", nil
		end
		if PlaceCheck.available(view, kind, id, pending) <= 0 then
			return false, "not_owned", nil
		end
		-- the server counts every saved entry (#plot.decor), also one the layout cannot pose (a damaged save)
		local standing = #dec
		for _, e in (if type(view) == "table" and type(view.decor) == "table" then view.decor else {}) do
			local px, pz, pr = Footprint.pose(e)
			if not (finite(px) and finite(pz) and finite(pr)) then
				standing += 1
			end
		end
		if standing >= PlaceCheck.DECOR_CAP then
			return false, "decor_full", nil
		end
	else
		return false, "bad_kind", nil
	end
	local ok, reason, blocker = Footprint.check(plot, rect, bounds, nil, max)
	if not ok then
		return false, reason or "overlap", blocker
	end
	return true, nil, nil
end

function PlaceCheck.words(reason: string?, blocker: any?): string?
	if reason == nil then
		return "Fits"
	end
	if reason == "overlap" then
		return Footprint.blockerText(blocker)
	end
	return (Footprint.REASON_TEXT :: any)[reason]
end

function PlaceCheck.classify(view: any, cand: any, pending: any?, items: { any }?, decor: { any }?): (boolean, string?, string?, any?)
	local ok, reason, blocker = PlaceCheck.verdict(view, cand, pending, items, decor)
	return ok, reason, PlaceCheck.words(reason, blocker), blocker
end

return PlaceCheck
