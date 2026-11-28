--!nocheck
-- QA_DecorFit.luau (M15 Part A2, worker W8). Studio-only QA recipe; the game never loads it.
-- The owner's A2 words (docs/M15_PART_A_CONTRACT.md section 1): decorations drawn at a smaller scale, footprints that
-- fit the art, the playground still reserving its square, house edges, paths, rotated items, saved layouts. Measured,
-- not assumed: every case below is a real server Request (HAC_Debug "request" = the remote's handler) on a known plot,
-- and the art is measured from the drawn parts of the placed models and of the client's ghost.
-- Geometry used to judge the answers is my own (CFrame corners + separating axes), not Footprint.check.
--
-- HOW TO RUN (one execute_luau call per line):
--   Server: local D = require(game.ServerStorage.HAC_Recipes.QA_DecorFit)
--           return D.prep()          -- freebuild_mixed, land cleared, grants, avatar home, module published
--           return D.run("D1")       -- every decoration placed once: draw scale (RenderScale, measured parts), footprint
--                                    -- data (<= 0.95, whole studs), footprint covers the drawn art
--   Client: local D = require(game.ReplicatedStorage:WaitForChild("HAC_QA"):WaitForChild("QA_DecorFit"))
--           return D.run("C1")       -- the ghost of every decoration has the placed model's size
--   Server: return D.run("D2")       -- clears the land, then the owner's cases: path, house, two benches, bench on the
--                                    -- path, bench into the playground, the playground's square
--           return D.run("D3", 0)    -- a bench at every 15 degree turn flush beside a house (D3, 0 = turns 0..165;
--           return D.run("D3", 180)  --  180 = turns 180..345): flush pose accepted, 1/16 cell closer refused, the
--                                    -- turned footprint covers the drawn art
--   Client: return D.run("C2")       -- the ghost agrees with D2's refusals; PENDING_W5: the card names the blocker
--   Server: return D.run("D4")       -- fills the plot to the 40-decoration cap: the 41st is refused decor_full
--   Client: return D.run("C3")       -- PENDING_W6: the ghost says the cap before a request is sent
--   Server: return D.run("D4clear")
--           return D.run("D5", 1)    -- every fixture / legacy save loads with zero evictions (D5, 1 / 13 / 25: a third
--           return D.run("D5", 13)   --  of the list per call), then D.prep() again before anything else
--           return D.run("D5", 25)
--   Either: return D.summary()
assert(game.PlaceId == 0, "QA_DecorFit: local place only")

local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")

local NAME = "QA_DecorFit"
local D = {}
-- PENDING_FX1 decorBlockerNamed (see QA_ThirdPerson_Placement): false = today's "Too close to a decoration", true = the
-- fix round's "Too close to the <name>". _G.HAC_QA_FX1 = true flips it at run time.
D.FX1 = { decorBlockerNamed = true } -- RV6: ON, FX1 is merged into main
local function fx1(key)
	return _G.HAC_QA_FX1 == true or D.FX1[key] == true
end
local Shared = RS.HAC.Shared
local Grid = require(Shared.Grid)
local Footprint = require(Shared.Footprint)
local Decor = require(Shared.Decor)
local Config = require(Shared.Config)
local Buildings = require(Shared.Buildings)
local CELL = Grid.CELL_STUDS

local function json(v)
	local ok, s = pcall(HttpService.JSONEncode, HttpService, v)
	return if ok then s else tostring(v)
end
local function r3(n)
	return if type(n) == "number" then math.floor(n * 1000 + 0.5) / 1000 else n
end

local function newLog(section)
	local L = { lines = {}, pass = 0, fail = 0, skip = 0 }
	function L.line(s)
		table.insert(L.lines, s)
	end
	function L.check(name, cond, detail)
		if cond then
			L.pass += 1
			L.line("PASS " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		else
			L.fail += 1
			L.line("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		end
		return cond
	end
	-- _G.HAC_QA_FORCE_PENDING = true evaluates them anyway (to see what they would say today)
	function L.pending(tag, present, name, cond, detail)
		if not present and not _G.HAC_QA_FORCE_PENDING then
			L.skip += 1
			L.line("SKIP " .. tag .. " " .. name .. " (not merged)" .. (if detail ~= nil then " :: today " .. tostring(detail) else ""))
			return nil
		end
		return L.check(tag .. " " .. name, cond, detail)
	end
	function L.text()
		_G.HAC_QA_TOTALS = _G.HAC_QA_TOTALS or {}
		_G.HAC_QA_TOTALS[NAME .. ":" .. section] = { pass = L.pass, fail = L.fail, skip = L.skip }
		return `{NAME} {section}: passed={L.pass} failed={L.fail} skipped={L.skip}\n` .. table.concat(L.lines, "\n")
	end
	return L
end
function D.summary()
	local out, p, f, s, keys = {}, 0, 0, 0, {}
	for k in _G.HAC_QA_TOTALS or {} do
		table.insert(keys, k)
	end
	table.sort(keys)
	for _, k in keys do
		local t = _G.HAC_QA_TOTALS[k]
		p, f, s = p + t.pass, f + t.fail, s + t.skip
		table.insert(out, `{k}: {t.pass} / {t.fail} / {t.skip}`)
	end
	return `TOTAL pass {p} fail {f} skip {s}\n` .. table.concat(out, "\n")
end

-- geometry (independent of Footprint.check) -----------------------------------------------------------------------
-- corners of a w x d (cells) rectangle at pose (cx, cz, rot) in plot cells, by the render convention CFrame.Angles
local function corners(cx, cz, rot, w, d)
	local cf = CFrame.new(cx, 0, cz) * CFrame.Angles(0, math.rad(rot), 0)
	local out = {}
	for _, s in { { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, 1 } } do
		local p = cf * Vector3.new(s[1] * w / 2, 0, s[2] * d / 2)
		table.insert(out, { p.X, p.Z })
	end
	return out
end
-- strict overlap (positive area) of two convex polygons by separating axes; touching edges do not overlap
local function overlap(a, b)
	for _, poly in { a, b } do
		for i = 1, #poly do
			local p, q = poly[i], poly[i % #poly + 1]
			local ax, az = -(q[2] - p[2]), q[1] - p[1]
			local amin, amax, bmin, bmax = math.huge, -math.huge, math.huge, -math.huge
			for _, v in a do
				local t = v[1] * ax + v[2] * az
				amin, amax = math.min(amin, t), math.max(amax, t)
			end
			for _, v in b do
				local t = v[1] * ax + v[2] * az
				bmin, bmax = math.min(bmin, t), math.max(bmax, t)
			end
			if amax <= bmin + 1e-7 or bmax <= amin + 1e-7 then
				return false
			end
		end
	end
	return true
end
-- is point p inside the convex polygon (with a tolerance in cells)?
local function inside(poly, p, tol)
	local sign = 0
	for i = 1, #poly do
		local a, b = poly[i], poly[i % #poly + 1]
		local ex, ez = b[1] - a[1], b[2] - a[2]
		local len = math.sqrt(ex * ex + ez * ez)
		local c = (ex * (p[2] - a[2]) - ez * (p[1] - a[1])) / len
		if sign == 0 then
			sign = if c >= 0 then 1 else -1
		end
		if c * sign < -tol then
			return false
		end
	end
	return true
end

-- the drawn parts of a model: every BasePart that is drawn (Transparency < 1), not the tap target Root; Collider
-- separately. Returns the corner points of their boxes (world).
local function partCorners(m, which)
	local pts = {}
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			local isCol = p.Name == "Collider"
			local want = if which == "collider" then isCol else (not isCol and p.Name ~= "Root" and p.Transparency < 1)
			if want then
				local h = p.Size / 2
				for _, sx in { -1, 1 } do
					for _, sy in { -1, 1 } do
						for _, sz in { -1, 1 } do
							table.insert(pts, p.CFrame:PointToWorldSpace(Vector3.new(h.X * sx, h.Y * sy, h.Z * sz)))
						end
					end
				end
			end
		end
	end
	return pts
end
-- symmetric extent about the model's pivot on its own X / Z (2 x the farthest reach), studs
local function extents(m, which)
	local pv = m:GetPivot()
	local ex, ez, n = 0, 0, 0
	for _, w in partCorners(m, which) do
		local l = pv:PointToObjectSpace(w)
		ex, ez, n = math.max(ex, math.abs(l.X)), math.max(ez, math.abs(l.Z)), n + 1
	end
	return 2 * ex, 2 * ez, n
end
local function ownPlotOf(userId)
	for _, p in workspace.HAC_World.Plots:GetChildren() do
		if p:GetAttribute("OwnerUserId") == userId then
			return p
		end
	end
end
local function plotOrigin(plot)
	return plot.Floor.CFrame * CFrame.new(0, 0.5, 0)
end
local function idOf(m)
	return m:GetAttribute("DecorId") or m:GetAttribute("BuildingId") or m.Name
end
local function modelAt(plot, cx, cz, id)
	for _, folder in { plot:FindFirstChild("Items"), plot:FindFirstChild("Decor") } do
		for _, m in folder:GetChildren() do
			if m:IsA("Model") and m:GetAttribute("PoseCx") == cx and m:GetAttribute("PoseCz") == cz and (id == nil or idOf(m) == id) then
				return m
			end
		end
	end
end
-- CLIENT only: the drawn art's points. A decoration's art is a small Part carrying a FileMesh SpecialMesh (the
-- Part's Size says nothing about the mesh), so the mesh's own vertices are read (AssetService EditableMesh, cached per
-- MeshId) and placed by the part's CFrame, the SpecialMesh Scale and Offset, as W2 measured. A MeshPart or a plain
-- part counts by its box. The server has no meshes (LocalOnlyMeshes), so this runs on the client.
local meshCache = {}
local function meshVerts(id)
	if meshCache[id] ~= nil then
		return meshCache[id]
	end
	local ok, em = pcall(function()
		return game:GetService("AssetService"):CreateEditableMeshAsync(Content.fromUri(id))
	end)
	local pts = false
	if ok and em then
		pts = {}
		for _, v in em:GetVertices() do
			table.insert(pts, em:GetPosition(v))
		end
		em:Destroy()
	end
	meshCache[id] = pts
	return pts
end
-- stagePart: count the "stage" parts (attribute HAC_Stage: lit shells the ghost look hides on purpose,
-- Placement.setGhostLook) even when they are hidden, so ghost and placed compare the same geometry
local function artPoints(m, stageToo)
	local pts, missing = {}, 0
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") and p.Name ~= "Root" and p.Name ~= "Collider" and (p.Transparency < 1 or (stageToo and p:GetAttribute("HAC_Stage"))) then
			local sm = p:FindFirstChildOfClass("SpecialMesh")
			if sm and sm.MeshType == Enum.MeshType.FileMesh and sm.MeshId ~= "" then
				local v = meshVerts(sm.MeshId)
				if v then
					for _, q in v do
						table.insert(pts, p.CFrame:PointToWorldSpace(q * sm.Scale + sm.Offset))
					end
				else
					missing += 1
				end
			else
				local h = p.Size / 2
				for _, sx in { -1, 1 } do
					for _, sy in { -1, 1 } do
						for _, sz in { -1, 1 } do
							table.insert(pts, p.CFrame:PointToWorldSpace(Vector3.new(h.X * sx, h.Y * sy, h.Z * sz)))
						end
					end
				end
			end
		end
	end
	return pts, missing
end
local function artExtents(m, stageToo)
	local pv = m:GetPivot()
	local ex, ez = 0, 0
	local pts, missing = artPoints(m, stageToo)
	for _, w in pts do
		local l = pv:PointToObjectSpace(w)
		ex, ez = math.max(ex, math.abs(l.X)), math.max(ez, math.abs(l.Z))
	end
	return 2 * ex, 2 * ez, #pts, missing
end
local function factorFor(id)
	local base = Config.GRID.art.decorScale
	local row = Decor.byId[id]
	return base * ((row and type(row.scale) == "number" and row.scale > 0) and row.scale or 1)
end
-- the poses D1 / C1 use: decoration i at cell (i % 8, 7 - i // 8) centre (land 3: x 0..7, z -4..7), turn 0
local function slot(i)
	return (i - 1) % 8 + 0.5, 7 - (i - 1) // 8 + 0.5 - 1
end

local S = {}

--------------------------------------------------------------------------------------------------------------------
-- SERVER
--------------------------------------------------------------------------------------------------------------------
if RunService:IsServer() then
	local H = game:GetService("ServerStorage"):WaitForChild("HAC_Debug")
	local function player()
		return Players:GetPlayers()[1]
	end
	local function dbg(cmd, a, b)
		return H:Invoke(cmd, player(), a, b)
	end
	local function req(action, payload)
		local r = H:Invoke("request", player(), action, payload)
		task.wait(0.1)
		return r
	end
	local function code(r)
		if r.ok then
			return "ok"
		end
		return (type(r.result) == "table" and r.result.reason) or r.err or "?"
	end
	local function place(kind, id, cx, cz, rot)
		return req("Place", { kind = kind, id = id, cx = cx, cz = cz, rot = rot or 0 })
	end
	local function store(kind, id, cx, cz)
		return req("Store", { kind = kind, id = id, x = math.floor(cx), z = math.floor(cz), cx = cx, cz = cz })
	end
	local function plot()
		return ownPlotOf(player().UserId)
	end

	function D.publish()
		local folder = RS:FindFirstChild("HAC_QA") or Instance.new("Folder")
		folder.Name = "HAC_QA"
		folder.Parent = RS
		local old = folder:FindFirstChild(NAME)
		if old then
			old:Destroy()
		end
		script:Clone().Parent = folder
	end
	function D.clearPlot()
		local pr = dbg("getProfile")
		local bad = 0
		for _, list in { { pr.plot.items, "building" }, { pr.plot.decor, "decor" } } do
			for _, it in table.clone(list[1]) do
				local r = store(list[2], it.id, it.cx or (it.x + 0.5), it.cz or (it.z + 0.5))
				bad += if r.ok then 0 else 1
			end
		end
		local a = dbg("getProfile")
		return #a.plot.items + #a.plot.decor, bad
	end
	function D.home()
		local pl = plot()
		local at = Grid.poseCFrame(plotOrigin(pl), 3.5, 7.5, 0)
		local o = plotOrigin(pl)
		player().Character:PivotTo(CFrame.lookAt(at.Position + Vector3.new(0, 3.5, 0), at.Position + Vector3.new(0, 3.5, 0) + o.LookVector))
	end
	function D.prep()
		local L = newLog("prep")
		D.publish()
		local f = dbg("loadFixture", "freebuild_mixed")
		L.check("prep loadFixture freebuild_mixed (Studio-only fixture)", f and f.ok, f and f.err)
		local left, bad = D.clearPlot()
		L.check("prep land cleared (server Request Store)", left == 0 and bad == 0, `left {left}, refused {bad}`)
		local decor = {}
		for _, id in Decor.order do
			decor[id] = 2
		end
		decor.bench, decor.lamp_post = 12, 45
		local g = dbg("grant", { decor = decor, storage = { cozy_cottage = 3, sb_playground = 2 } })
		L.check("prep grant (Studio-only): 2 of every decoration, 12 benches, 45 lamp posts, cottages, playgrounds", g and g.ok, g and g.err)
		D.home()
		L.line("prep avatar on its own land (cell 3.5, 7.5); module published to ReplicatedStorage.HAC_QA." .. NAME)
		return L.text()
	end

	-- D1: every decoration placed once; draw scale and footprints measured on the server's models
	S.D1 = function(L)
		D.clearPlot()
		local pl = plot()
		local base = Config.GRID.art.decorScale
		L.line(`D1 Config.GRID.art.decorScale = {base}`)
		local okAll, placed = true, {}
		for i, id in Decor.order do
			local cx, cz = slot(i)
			local r = place("decor", id, cx, cz, 0)
			okAll = okAll and r.ok
			placed[id] = { cx, cz, code(r) }
		end
		L.check("D1 every decoration placed (one per cell, server Request Place)", okAll, json(placed))
		task.wait(0.3)
		for i, id in Decor.order do
			local cx, cz = slot(i)
			local m = modelAt(pl, cx, cz, nil)
			local w, d = Footprint.size(id, "decor")
			if not m then
				L.check(`D1 {id}: placed model found`, false, `at {cx}, {cz}`)
				continue
			end
			local rs = m:GetAttribute("RenderScale")
			local vx, vz = extents(m, "visible") -- plain parts only on the server (the meshes are client-side); C1 measures the meshes
			local colx, colz = extents(m, "collider")
			local row = Decor.byId[id]
			if Grid.DECOR_EXEMPT[id] then
				L.check(`D1 {id} (exempt): drawn about one cell, not at decorScale`, type(rs) == "number" and math.abs(rs - base) > 0.2 and vx >= 7 and vz >= 7,
					`RenderScale {r3(rs)}, drawn parts {r3(vx)} x {r3(vz)} studs, footprint {w} x {d} cells`)
				L.check(`D1 {id}: footprint is the full 0.95 cell`, w == 0.95 and d == 0.95, `{w} x {d}`)
				continue
			end
			local want = factorFor(id)
			L.check(`D1 {id}: RenderScale = decorScale x row scale`, type(rs) == "number" and math.abs(rs - want) < 1e-6, `RenderScale {r3(rs)}, want {r3(want)}`)
			-- the Collider is the authored art box: its symmetric extent at the factor is row.art x factor
			if row.art and colx > 0 then
				L.check(`D1 {id}: drawn Collider = authored art x factor (2 %)`, math.abs(colx - row.art[1] * want) <= 0.02 * row.art[1] * want + 0.02 and math.abs(colz - row.art[2] * want) <= 0.02 * row.art[2] * want + 0.02,
					`collider {r3(colx)} x {r3(colz)} studs, art {row.art[1]} x {row.art[2]} x {want} = {r3(row.art[1] * want)} x {r3(row.art[2] * want)}`)
			end
			L.check(`D1 {id}: footprint <= 0.95 cell and whole studs`, w <= 0.95 and d <= 0.95 and math.abs(w * 8 - math.round(w * 8)) < 1e-9 and math.abs(d * 8 - math.round(d * 8)) < 1e-9,
				`{w} x {d} cells = {w * CELL} x {d * CELL} studs`)
			local fx, fz = w * CELL, d * CELL
			L.check(`D1 {id}: footprint covers the drawn Collider`, colx <= fx + 0.01 and colz <= fz + 0.01, `collider {r3(colx)} x {r3(colz)} <= {fx} x {fz}`)
		end
		for _, id in { "cozy_cottage", "sb_playground" } do
			local w, d = Footprint.size(id, "building")
			L.check(`D1 building {id} still 0.95 x 0.95`, w == 0.95 and d == 0.95, `{w} x {d}`)
		end
	end

	-- D2: the owner's cases on an empty land: path, house, playground, benches
	S.D2 = function(L)
		D.clearPlot()
		local bw, bd = Footprint.size("bench", "decor")
		L.line(`D2 bench footprint {bw} x {bd} cells = {bw * CELL} x {bd * CELL} studs; a building {0.95 * CELL} studs square`)
		local results = {}
		local function case(label, kind, id, cx, cz, rot, want, keep)
			local r = place(kind, id, cx, cz, rot)
			local c = code(r)
			table.insert(results, { label = label, kind = kind, id = id, cx = cx, cz = cz, rot = rot, server = c })
			L.check(`D2 {label}: {id} at {cx}, {cz} @ {rot} -> {want}`, c == want, `server {c}`)
			if r.ok and not keep then
				store(kind, id, cx, cz)
			end
			return c
		end
		-- the fixed pieces
		case("setup path tile", "decor", "path", 3.5, 3.5, 0, "ok", true)
		case("setup house", "building", "cozy_cottage", 5.5, 3.5, 0, "ok", true)
		case("setup playground", "building", "sb_playground", 3.5, 5.5, 0, "ok", true)
		-- path: flush on its north edge (the path ends at 3.975; the bench's half depth is 0.125)
		case("bench flush beside the path tile (gap 0.2 stud)", "decor", "bench", 3.5, 4.125, 0, "ok", true)
		case("bench 1/16 cell closer overlaps the path", "decor", "bench", 3.5, 4.0625, 0, "overlap")
		case("bench ON the path tile", "decor", "bench", 3.5, 3.5, 0, "overlap")
		case("bench ON the path tile, turned 45", "decor", "bench", 3.375, 3.375, 45, "overlap")
		-- house: its west edge at 5.025; the bench turned 90 is 0.25 deep along x
		case("bench flush beside the house (turned 90, gap 0.2 stud)", "decor", "bench", 4.875, 3.5, 90, "ok", true)
		case("control: the same x, past the house's z range, fits", "decor", "bench", 4.9375, 2.5, 90, "ok")
		case("bench 1/16 cell closer overlaps the house", "decor", "bench", 4.9375, 3.25, 90, "overlap")
		-- two benches side by side (each 0.375 long: edges touch at 1.4375)
		case("first bench of a pair", "decor", "bench", 1.25, 0.5, 0, "ok", true)
		case("second bench right beside it (edges touch)", "decor", "bench", 1.625, 0.5, 0, "ok", true)
		case("a third bench 1/16 into the second", "decor", "bench", 1.9375, 0.5, 0, "overlap")
		-- playground: its square 3.025..3.975 x 5.025..5.975
		case("bench into the playground's edge", "decor", "bench", 3.5, 5.0, 0, "overlap")
		case("bench inside the playground's corner", "decor", "bench", 3.25, 5.25, 0, "overlap")
		case("bench right below the playground (z 6.0..6.25)", "decor", "bench", 3.5, 6.125, 0, "ok", true)
		case("lamp post inside the playground's square, far from its centre", "decor", "lamp_post", 3.0625, 5.9375, 0, "overlap")
		local pw, pd = Footprint.size("sb_playground", "building")
		L.check("D2 the playground still reserves its full square", pw == 0.95 and pd == 0.95, `{pw} x {pd} cells`)
		-- my own geometry agrees with every answer above
		local pr = dbg("getProfile")
		local rects = {}
		for _, it in pr.plot.items do
			table.insert(rects, { id = it.id, poly = corners(it.cx or it.x + 0.5, it.cz or it.z + 0.5, it.rot or 0, 0.95, 0.95) })
		end
		for _, it in pr.plot.decor do
			local w, d = Footprint.size(it.id, "decor")
			table.insert(rects, { id = it.id, poly = corners(it.cx or it.x + 0.5, it.cz or it.z + 0.5, it.rot or 0, w, d) })
		end
		local disagree = {}
		for _, c in results do
			if string.sub(c.label, 1, 5) ~= "setup" then
				local w, d = Footprint.size(c.id, c.kind)
				local mine = corners(c.cx, c.cz, c.rot, w, d)
				local hit = false
				for _, r in rects do
					if not (math.abs(r.poly[1][1] - mine[1][1]) < 1e-9 and math.abs(r.poly[1][2] - mine[1][2]) < 1e-9) and overlap(mine, r.poly) then
						hit = true
					end
				end
				if (c.server == "overlap") ~= hit then
					table.insert(disagree, c.label .. " server " .. c.server .. " mine " .. tostring(hit))
				end
			end
		end
		L.check("D2 my own separating-axis test gives the same overlap answers", #disagree == 0, table.concat(disagree, "; "))
		RS:SetAttribute("HAC_QA_DecorFit_D2", json(results))
		L.line(`D2 left on the land: {#pr.plot.items} buildings, {#pr.plot.decor} decorations (for C2)`)
	end

	-- D3: a bench at every 15 degree turn beside the house's east edge (x 5.975); flush pose from my own geometry
	S.D3 = function(L, from)
		from = from or 0
		local pr = dbg("getProfile")
		local hasHouse = false
		for _, it in pr.plot.items do
			if it.id == "cozy_cottage" and (it.cx or it.x + 0.5) == 5.5 and (it.cz or it.z + 0.5) == 3.5 then
				hasHouse = true
			end
		end
		if not hasHouse then
			L.line("D3 note: run D2 first (the house at 5.5, 3.5)")
			return
		end
		local pl = plot()
		local house = corners(5.5, 3.5, 0, 0.95, 0.95)
		local bw, bd = Footprint.size("bench", "decor")
		for rot = from, from + 165, 15 do
			-- the nearest 1/16-lattice centre east of the house where the turned bench does not overlap it
			local cx = 5.5
			while overlap(corners(cx, 3.5, rot, bw, bd), house) do
				cx += 1 / 16
			end
			local r = place("decor", "bench", cx, 3.5, rot)
			local c1 = code(r)
			local cover = "-"
			if r.ok then
				task.wait(0.15)
				local m = modelAt(pl, cx, 3.5, "bench")
				if m then
					-- every Collider corner, in plot cells, inside the turned footprint polygon
					local o = plotOrigin(pl)
					local poly = corners(cx, 3.5, rot, bw, bd)
					local worst = 0
					local all = true
					for _, w in partCorners(m, "collider") do
						local l = o:PointToObjectSpace(w)
						local p = { (l.X + Grid.HALF) / CELL, (l.Z + Grid.HALF) / CELL }
						if not inside(poly, p, 0.01 / CELL) then
							all = false
						end
						worst = worst + 0
					end
					cover = tostring(all)
				end
				store("decor", "bench", cx, 3.5)
			end
			local c2 = code(place("decor", "bench", cx - 1 / 16, 3.5, rot))
			L.check(`D3 bench @ {rot} deg: flush at cx {cx} accepted, 1/16 closer refused, footprint covers the drawn Collider`, c1 == "ok" and c2 == "overlap" and cover == "true",
				`flush {c1}, closer {c2}, covered {cover}, gap to the house's edge {r3((function()
					local mn = math.huge
					for _, p in corners(cx, 3.5, rot, bw, bd) do
						mn = math.min(mn, p[1])
					end
					return (mn - 5.975) * CELL
				end)())} studs`)
		end
	end

	-- D4: the 40-decoration cap (lamp posts, 1/8 cell each, 4 to a cell in the back rows)
	S.D4 = function(L)
		local pr = dbg("getProfile")
		local n = #pr.plot.decor
		local spots = {}
		for z = -4, -2 do
			for x = 0, 7 do
				for _, o in { { 0.25, 0.25 }, { 0.75, 0.25 }, { 0.25, 0.75 }, { 0.75, 0.75 } } do
					table.insert(spots, { x + o[1], z + o[2] })
				end
			end
		end
		local k, refused = 1, 0
		while n < Decor.CAP and k <= #spots do
			local r = place("decor", "lamp_post", spots[k][1], spots[k][2], 0)
			if r.ok then
				n += 1
			else
				refused += 1
			end
			k += 1
		end
		L.check("D4 the plot holds exactly 40 decorations", #dbg("getProfile").plot.decor == Decor.CAP, `{#dbg("getProfile").plot.decor} (cap {Decor.CAP}, {refused} spots refused on the way)`)
		local owned = dbg("getProfile").decorOwned.lamp_post or 0
		local r = place("decor", "lamp_post", spots[k][1], spots[k][2], 0)
		L.check("D4 the 41st decoration is refused decor_full (a copy is still owned)", code(r) == "decor_full", `server {code(r)}, lamp posts owned {owned}`)
		RS:SetAttribute("HAC_QA_DecorFit_capSpot", json(spots[k]))
	end
	S.D4clear = function(L)
		local pr = dbg("getProfile")
		local bad = 0
		for _, it in table.clone(pr.plot.decor) do
			if it.id == "lamp_post" then
				bad += if store("decor", it.id, it.cx or it.x + 0.5, it.cz or it.z + 0.5).ok then 0 else 1
			end
		end
		L.check("D4clear lamp posts stored again", bad == 0, `{#dbg("getProfile").plot.decor} decorations left`)
	end

	-- D5: every fixture and legacy save loads with zero evictions (raw save vs the loaded profile)
	S.D5 = function(L, from)
		from = from or 1
		local Fixtures = require(game.ServerScriptService.HAC.Fixtures)
		local names = {}
		for k in Fixtures.saves do
			table.insert(names, k)
		end
		table.sort(names)
		L.line(`D5 {#names} saves in Fixtures.saves (fixtures + FixturesLegacy); this call {from}..{math.min(#names, from + 11)}`)
		local Shop = require(Shared.Shop)
		for i = from, math.min(#names, from + 11) do
			local name = names[i]
			local okW, window = pcall(Shop.windowIndex, os.time() + (RS.HAC:GetAttribute("ClockOffset") or 0), require(Shared.Tuning))
			local raw = Fixtures.saves[name](os.time() - (Fixtures.SAVED_AGO or 200), if okW then window else nil)
			local rawItems = raw.plot and raw.plot.items and #raw.plot.items or 0
			local rawDecor = raw.plot and raw.plot.decor and #raw.plot.decor or 0
			local f = dbg("loadFixture", name)
			local pr = dbg("getProfile")
			local items, decor = #pr.plot.items, #pr.plot.decor
			-- the same things by id (a save may migrate an id: compare counts per id too)
			local function ids(list)
				local t = {}
				for _, it in list or {} do
					t[it.id] = (t[it.id] or 0) + 1
				end
				return t
			end
			-- a thing whose old 0.95 square lies off the save's land is a land repair (by design, e.g. expanded_broken_m14),
			-- not a footprint eviction; every other lost thing is an eviction
			local Land, Tuning = require(Shared.Land), require(Shared.Tuning)
			local okB, b = pcall(Land.bounds, (raw.land and raw.land.level) or 1, Tuning)
			local function offLand(it)
				if not okB or type(b) ~= "table" then
					return false
				end
				for _, p in corners(it.cx or (it.x + 0.5), it.cz or (it.z + 0.5), it.rot or (it.r or 0) * 90, 0.95, 0.95) do
					if p[1] < b.x0 - 1e-6 or p[1] > b.x1 + 1 + 1e-6 or p[2] < b.z0 - 1e-6 or p[2] > b.z1 + 1 + 1e-6 then
						return true
					end
				end
				return false
			end
			-- what the OLD rule (every footprint a 0.95 square) keeps: raw order, buildings then decorations, a thing stays when
			-- its square is on the land and overlaps nothing kept before it (my own geometry; legacy cells as cell centres)
			local oldKept = {}
			local keptPolys = {}
			for _, list in { raw.plot and raw.plot.items or {}, raw.plot and raw.plot.decor or {} } do
				for _, it in list do
					local cx = if type(it.cx) == "number" and type(it.cz) == "number" then it.cx else (math.floor(tonumber(it.x) or 0) + 0.5)
					local cz = if type(it.cx) == "number" and type(it.cz) == "number" then it.cz else (math.floor(tonumber(it.z) or 0) + 0.5)
					local rot = if type(it.rot) == "number" then it.rot else ((math.floor(tonumber(it.r) or 0) % 4) * 90)
					local poly = corners(cx, cz, rot, 0.95, 0.95)
					local ok = not offLand({ cx = cx, cz = cz, rot = rot })
					for _, k in keptPolys do
						ok = ok and not overlap(poly, k)
					end
					if ok then
						table.insert(keptPolys, poly)
						oldKept[it.id] = (oldKept[it.id] or 0) + 1
					end
				end
			end
			local lost, sameAsOld = {}, {}
			for _, pair in { { raw.plot and raw.plot.items, pr.plot.items }, { raw.plot and raw.plot.decor, pr.plot.decor } } do
				local a, bb = ids(pair[1]), ids(pair[2])
				for id, n in a do
					local miss = n - (bb[id] or 0)
					if miss > 0 then
						local oldMiss = n - math.min(n, oldKept[id] or 0)
						if miss <= oldMiss then
							table.insert(sameAsOld, `{id} x{miss}`)
						else
							table.insert(lost, `{id} x{miss - oldMiss}`)
						end
					end
				end
			end
			L.check(`D5 {name}: zero evictions caused by the new footprints`, f.ok and #lost == 0, `raw {rawItems} buildings + {rawDecor} decor, loaded {items} + {decor}`
				.. (if #lost > 0 then ", NEW EVICTIONS " .. table.concat(lost, ", ") else "")
				.. (if #sameAsOld > 0 then "; returned to storage as under the old 0.95 rule (overlap / off the land, by design): " .. table.concat(sameAsOld, ", ") else ""))
		end
	end
end

--------------------------------------------------------------------------------------------------------------------
-- CLIENT
--------------------------------------------------------------------------------------------------------------------
if RunService:IsClient() then
	local lp = Players.LocalPlayer
	local H = lp:WaitForChild("HAC_ClientDebug")
	local function inv(...)
		return H:Invoke(...)
	end
	local function frames(n)
		for _ = 1, n or 1 do
			RunService.RenderStepped:Wait()
		end
	end
	local function ghostModel()
		for _, d in workspace:GetDescendants() do
			if d:IsA("Model") and d.Name == "HAC_Ghost" then
				return d
			end
		end
	end
	local function w5Present()
		return RS.HAC.Client:FindFirstChild("PlaceFeedback") ~= nil
	end
	-- the avatar on its own land 2.5 cells in front of a pose, the follow camera behind it looking at the pose: a ghost
	-- set by a hook at a pose that is off the screen lets go of it at once (pin "lost", M15 A1), so look there first
	local function face(cx, cz)
		local plot = ownPlotOf(lp.UserId)
		local o = plotOrigin(plot)
		local t = Grid.poseCFrame(o, cx, cz, 0).Position
		local at = Grid.poseCFrame(o, cx, math.min(cz + 2.5, 7.5), 0).Position + Vector3.new(0, 3.5, 0)
		local d = Vector3.new(t.X - at.X, 0, t.Z - at.Z)
		d = if d.Magnitude > 1e-3 then d.Unit else -o.LookVector
		lp.Character:PivotTo(CFrame.lookAt(at, at + d))
		workspace.CurrentCamera.CFrame = CFrame.lookAt(at - d * 12 + Vector3.new(0, 9, 0), t)
		frames(3)
	end
	local function w6Present()
		local m = RS.HAC.Client:FindFirstChild("Placement")
		local ok, s = pcall(function()
			return m.Source
		end)
		return ok and type(s) == "string" and (string.find(s, "PlaceCheck.verdict", 1, true) ~= nil or string.find(s, "quantizeFor", 1, true) ~= nil)
	end

	-- C1: the ghost of each decoration has the placed model's drawn size (and RenderScale)
	S.C1 = function(L)
		inv("close") -- FX1 (applied by RV6): no ghost comes out under a dialog; the fixture load opens Welcome Back
		inv("cancelPlace")
		inv("donePlace")
		local plot = ownPlotOf(lp.UserId)
		for i, id in Decor.order do
			local cx, cz = slot(i)
			local placed = modelAt(plot, cx, cz, nil)
			if not placed then
				L.check(`C1 {id}: placed model on the client`, false, "run D1 on the server first")
				continue
			end
			face(3.5, 0.5)
			inv("beginPlace", id, { cx = 3.5, cz = 0.5, rot = 0, mode = "snap" })
			frames(3)
			local g = ghostModel()
			if not g then
				L.check(`C1 {id}: ghost model out`, false, json(inv("placeInfo").ghost))
				inv("cancelPlace")
				continue
			end
			local gx, gz, gn, gmiss = artExtents(g, true)
			local px, pz, pn, pmiss = artExtents(placed, true)
			local gs, ps = g:GetAttribute("RenderScale"), placed:GetAttribute("RenderScale")
			local vx, vz = artExtents(g, false)
			if math.abs(vx - gx) > 0.02 or math.abs(vz - gz) > 0.02 then
				L.line(`C1 INFO {id}: the ghost hides its HAC_Stage (lit) parts on purpose, so the ghost the player sees is {r3(vx)} x {r3(vz)} studs against {r3(px)} x {r3(pz)} placed`)
			end
			L.check(`C1 {id}: ghost size = placed size, drawn mesh (0.02 stud)`, gn > 0 and pn > 0 and gmiss == 0 and pmiss == 0 and math.abs(gx - px) <= 0.02 and math.abs(gz - pz) <= 0.02,
				`ghost {r3(gx)} x {r3(gz)}, placed {r3(px)} x {r3(pz)} studs ({pn} points, {pmiss} meshes unread); RenderScale ghost {r3(gs)} placed {r3(ps)}`)
			local w, d = Footprint.size(id, "decor")
			if not Grid.DECOR_EXEMPT[id] then
				L.check(`C1 {id}: the footprint ({w * CELL} x {d * CELL} studs) covers the drawn mesh, symmetric about the pivot`, pn > 0 and px <= w * CELL + 0.02 and pz <= d * CELL + 0.02,
					`mesh {r3(px)} x {r3(pz)} studs, spare {r3(w * CELL - px)} / {r3(d * CELL - pz)}`)
			end
			inv("cancelPlace")
		end
		inv("donePlace")
	end

	-- C2: the ghost's verdict at D2's refused poses; PENDING_W5: the card names the blocker
	S.C2 = function(L)
		inv("close") -- FX1 (applied by RV6): no ghost comes out under a dialog
		local raw = RS:GetAttribute("HAC_QA_DecorFit_D2")
		if type(raw) ~= "string" then
			L.check("C2 D2's results published", false, "run D2 first")
			return
		end
		local w5 = w5Present()
		for _, c in HttpService:JSONDecode(raw) do
			if c.server ~= "ok" then
				face(c.cx, c.cz)
				inv("beginPlace", c.id, { cx = c.cx, cz = c.cz, rot = c.rot, mode = "free" })
				frames(2)
				local g = inv("placeInfo").ghost
				L.check(`C2 ghost at '{c.label}' says what the server said`, g and g.valid == false and g.reasonCode == c.server,
					g and `ghost {tostring(g.reasonCode)} '{tostring(g.reason)}' at {g.cx}, {g.cz} @ {g.rot}; server {c.server}`)
				if g and c.server == "overlap" then
					-- which piece blocks it, by my own geometry: name it the way the contract words it
					local s = inv("state")
					local want = nil
					local w, d = Footprint.size(c.id, c.kind)
					local mine = corners(c.cx, c.cz, c.rot, w, d)
					for _, it in s.items or {} do
						if overlap(mine, corners(it.cx or it.x + 0.5, it.cz or it.z + 0.5, it.rot or 0, 0.95, 0.95)) then
							want = "Too close to the " .. Buildings.byId[it.id].name
						end
					end
					if not want then
						-- PENDING_FX1 decorBlockerNamed: the fix round names the decoration ("Too close to the Bench")
						if fx1("decorBlockerNamed") then
							for _, it in s.decor or {} do
								local dw, dd = Footprint.size(it.id, "decor")
								if not want and overlap(mine, corners(it.cx or it.x + 0.5, it.cz or it.z + 0.5, it.rot or 0, dw, dd)) then
									want = "Too close to the " .. Decor.byId[it.id].name
								end
							end
						end
						want = want or "Too close to a decoration"
					end
					L.pending("PENDING_W5", w5, `card names the blocker: '{want}'`, g.reason == want, `card '{tostring(g.reason)}'`)
				end
				inv("cancelPlace")
			end
		end
		inv("donePlace")
	end

	-- C3: PENDING_W6: with 40 decorations standing, the ghost says the cap before any request
	S.C3 = function(L)
		inv("close") -- FX1 (applied by RV6): no ghost comes out under a dialog
		local s = inv("state")
		L.line(`C3 decorations on the plot: {#(s.decor or {})}`)
		local spot = RS:GetAttribute("HAC_QA_DecorFit_capSpot")
		local p = if type(spot) == "string" then HttpService:JSONDecode(spot) else { 0.5, 0.5 }
		local before = #(inv("placeInfo").jobs or {})
		face(p[1], p[2])
		inv("beginPlace", "lamp_post", { cx = p[1], cz = p[2], rot = 0, mode = "free" })
		frames(2)
		local i = inv("placeInfo")
		local g = i.ghost
		L.pending("PENDING_W6", w6Present(), "the ghost reports decor_full before the server refuses", g and g.valid == false and g.reasonCode == "decor_full",
			g and `ghost {tostring(g.valid)} {tostring(g.reasonCode)} '{tostring(g.reason)}'`)
		L.check("C3 no request was sent by raising the ghost", #(i.jobs or {}) == before, `{before} -> {#(i.jobs or {})}`)
		local CAP_WORDS = "Too many decorations. Store some first"
		L.pending("PENDING_W6", w6Present(), `the card says '{CAP_WORDS}'`, g and g.reason == CAP_WORDS, g and `card '{tostring(g.reason)}'`)
		local on = lp.PlayerGui:FindFirstChild("PlaceOn", true)
		local off = lp.PlayerGui:FindFirstChild("PlaceOff", true)
		L.pending("PENDING_W6", w6Present(), "Place is greyed (PlaceOff shown, PlaceOn hidden)", off ~= nil and off.Visible and not (on and on.Visible),
			`PlaceOn {tostring(on and on.Visible)}, PlaceOff {tostring(off and off.Visible)}`)
		if g and not g.valid then
			-- Enter / the Place path with a greyed verdict says why and sends nothing (HOOK confirm = Placement.confirm)
			inv("confirm")
			task.wait(0.3)
			local i2 = inv("placeInfo")
			L.check("C3 Place with the cap reached sends nothing and says why", #(i2.jobs or {}) == before and #(inv("state").decor or {}) == Decor.CAP,
				`jobs {before} -> {#(i2.jobs or {})}, toast '{tostring(inv("toastInfo").current and inv("toastInfo").current.text)}'`)
		end
		-- before W6 (or if the ghost says Fits): Place anyway -> the server refuses decor_full and the player is told
		if g and g.valid then
			inv("confirm")
			local j
			local t0 = os.clock()
			repeat
				task.wait(0.05)
				local jobs = inv("placeInfo").jobs
				j = jobs[#jobs]
			until (j and (j.state == "refused" or j.state == "settled")) or os.clock() - t0 > 4
			local t = inv("toastInfo")
			L.check("C3 Place at the cap: the server refuses decor_full and nothing is added", j and j.state == "refused" and j.err == "decor_full" and #(inv("state").decor or {}) == 40,
				`job {j and j.state} {tostring(j and j.err)}, toast '{tostring(t.current and t.current.text)}', ghost back '{tostring(inv("placeInfo").ghost and inv("placeInfo").ghost.reason)}'`)
		end
		inv("cancelPlace")
		inv("donePlace")
	end

	-- C4 (W6, after D2: path tile at 3.5, 3.5, house at 5.5, 3.5): Snap mode puts a bench flush beside the path and the
	-- house on its own slots; a real Place of that pose is accepted. Then W6's two hooks.
	local function snapPlace(L, label, aimCx, aimCz, rot, edgeName, edge, axis)
		face(aimCx, aimCz)
		inv("beginPlace", "bench", { cx = aimCx, cz = aimCz, rot = rot, mode = "snap" })
		frames(2)
		local g = inv("placeInfo").ghost
		local ex, ez = Footprint.quantizeFor("bench", "decor", aimCx, aimCz, rot, "snap")
		local w, d = Footprint.size("bench", "decor")
		local near = math.huge
		for _, p in corners(g and g.cx or ex, g and g.cz or ez, rot, w, d) do
			near = math.min(near, math.abs(p[axis] - edge))
		end
		L.pending("PENDING_W6", w6Present(), `C4 {label}: the Snap ghost sits on the bench's slot and fits`, g and g.cx == ex and g.cz == ez and g.valid == true,
			g and `aimed {aimCx}, {aimCz} @ {rot}: ghost {g.cx}, {g.cz} valid {tostring(g.valid)} '{tostring(g.reason)}', slot {ex}, {ez}, gap to the {edgeName} {r3(near * CELL)} studs`)
		L.pending("PENDING_W6", w6Present(), `C4 {label}: flush (gap to the {edgeName} under one stud)`, near * CELL < 1, `{r3(near * CELL)} studs`)
		if g and g.valid then
			inv("confirm")
			local t0 = os.clock()
			local j
			repeat
				task.wait(0.05)
				local jobs = inv("placeInfo").jobs
				j = jobs[#jobs]
			until (j and (j.state == "settled" or j.state == "refused")) or os.clock() - t0 > 4
			L.pending("PENDING_W6", w6Present(), `C4 {label}: the server accepts the Snap pose`, j and j.state == "settled", j and `{j.state} {tostring(j.err)} at {j.cx}, {j.cz}`)
		end
		inv("cancelPlace")
	end
	S.C4 = function(L)
		for _ = 1, 4 do
			inv("close")
		end
		inv("cancelPlace")
		inv("donePlace")
		-- below the path tile (its south edge z 3.025): aim at 3.3, 2.9 turn 0 (bench 0.375 along x, 0.25 deep)
		snapPlace(L, "bench beside the path tile", 3.3, 2.9, 0, "path's edge", 3.025, 2)
		-- east of the house (its east edge x 5.975), turned 90: aim at 6.1, 3.6
		snapPlace(L, "bench beside the house, turned 90", 6.1, 3.6, 90, "house's edge", 5.975, 1)
		inv("donePlace")
	end
	S.C5 = function(L, n, seed)
		n, seed = n or 6, seed or 7
		local w6 = w6Present()
		local inv1 = w6 and inv("snap", "invariants", n, seed) or nil
		L.pending("PENDING_W6", w6, `C5 HOOK snap invariants {n} x seed {seed}: slot start, one-slot steps, turns, Free / Snap`, inv1 and inv1.ok,
			inv1 and `{inv1.cases} cases, {inv1.fine} off the cell centre, fails {json(inv1.fails)}`)
		local near = w6 and inv("snap", "near", n * 2, seed, "bench", true) or nil
		L.pending("PENDING_W6", w6, `C5 HOOK snap near {n * 2} x seed {seed} bench (+ moves): ghost verdict = server reply`, near and near.ok,
			near and `{near.agree} of {near.n}, moves {near.moveAgree} of {near.moves}, placed {near.placed}, refused {near.refused}, codes {json(near.codes)}, mismatches {json(near.mismatches)}`)
		inv("cancelPlace")
		inv("donePlace")
	end
	-- C6 (after D6: the example road): a bench on a road cell is refused "road", the card says "Keep the road clear",
	-- the road cell is the tinted blocker (W5)
	S.C6 = function(L)
		for _ = 1, 4 do
			inv("close")
		end
		face(1.5, 3.5)
		inv("beginPlace", "bench", { cx = 1.5, cz = 3.5, rot = 0, mode = "free" })
		frames(3)
		local g = inv("placeInfo").ghost
		local fb = inv("feedback") or {}
		L.check("C6 a bench on a road cell is refused (road)", g and g.valid == false and g.reasonCode == "road", g and `{tostring(g.reasonCode)} '{tostring(g.reason)}'`)
		L.pending("PENDING_W5", w5Present(), "C6 the card says 'Keep the road clear'", g and g.reason == "Keep the road clear", g and `'{tostring(g.reason)}'`)
		L.pending("PENDING_W5", w5Present(), "C6 HOOK feedback: the road cell is the blocker and is tinted", type(fb.blocker) == "table" and fb.blocker.kind == "road" and fb.tintsInFx == 1,
			`blocker {json(fb.blocker)}, tinted {tostring(fb.tinted)}, tints {tostring(fb.tintsInFx)}`)
		inv("cancelPlace")
		inv("donePlace")
	end
end

-- D6 / D6clear (server): the plan's example road (row z 3, lane x 3; Studio-only "roads") on a cleared land
if RunService:IsServer() then
	local H = game:GetService("ServerStorage"):WaitForChild("HAC_Debug")
	S.D6 = function(L)
		D.clearPlot()
		local r = H:Invoke("roads", Players:GetPlayers()[1], "example")
		L.check("D6 the example road laid (Studio-only roads)", r and r.ok, r and `{tostring(r.count)} cells`)
	end
	S.D6clear = function(L)
		local r = H:Invoke("roads", Players:GetPlayers()[1], "clear")
		L.check("D6clear roads cleared", r and r.ok)
	end
end

function D.run(section, ...)
	local fn = S[section]
	assert(fn, "unknown or wrong-side section " .. tostring(section) .. " (D* = server, C* = client)")
	local L = newLog(section)
	local ok, err = pcall(fn, L, ...)
	if not ok then
		L.check(section .. " ran to the end", false, err)
	end
	return L.text()
end

return D
