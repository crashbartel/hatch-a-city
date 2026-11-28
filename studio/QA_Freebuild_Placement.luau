--!nocheck
-- QA_Freebuild_Placement.luau (assignment 24, independent QA of free placement / six slots / two clients / busy plot).
-- Recipe only: paste a section into execute_luau of the LOCAL place (game.PlaceId == 0) during Play. Never saved into
-- the place; changes no game code. Results: docs/QA_FREEBUILD_PLACEMENT.md.
--
-- SERVER section: _G.QA24 helpers (real request path = ServerStorage.HAC_Debug "request" = Game.request = the remote's
-- handler). Geometry is INDEPENDENT of Footprint: corners come from CFrame.Angles (the render convention) and overlap is
-- a Sutherland-Hodgman polygon-clip AREA (> 1e-6 cell^2), not SAT.
-- CLIENT section: _G.QA24C2 helpers (pose -> mouse coords, per-frame ghost logger, aim / click / saved analysis).
-- M15 (W8, RV5 F8): since third person a real click aims only inside the reach and at what is on screen, and a
-- placement starts only on the own plot. Open the Top view by INPUT first (C.topButton() prints the My Plot button's
-- px; a hook-opened view is reset by the bridge when the call ends), then aim and click as before.
assert(game.PlaceId == 0, "QA_Freebuild_Placement: local place only")

local SERVER = [==[
local Q = {}
_G.QA24 = Q
local H = game.ServerStorage.HAC_Debug
Q.P = game.Players:GetPlayers()[1]
function Q.req(a, p) return H:Invoke("request", Q.P, a, p) end -- rate gate 0.08 s: space calls >= 0.085 s
function Q.dbg(c, a, b) return H:Invoke(c, Q.P, a, b) end
local function copy(t) if type(t) ~= "table" then return t end local o = {} for k, v in t do o[k] = copy(v) end return o end
Q.copy = copy
function Q.prof() return copy(H:Invoke("getProfile", Q.P)) end
-- income catch-up runs on every request (also refused ones), so these keys are ignored by the "changed nothing" diff
Q.IGN = { coins = true, lifetimeCoins = true, incomeAt = true, incomeRemainder = true, lastSeen = true, savedAt = true }
function Q.diff(a, b, path, out)
	out = out or {} path = path or ""
	if type(a) == "table" and type(b) == "table" then
		local seen = {}
		for k, v in a do seen[k] = true if not (path == "" and Q.IGN[k]) then Q.diff(v, b[k], path .. "." .. tostring(k), out) end end
		for k, v in b do if not seen[k] and not (path == "" and Q.IGN[k]) then Q.diff(nil, v, path .. "." .. tostring(k), out) end end
	elseif a ~= b and not (a ~= a and b ~= b) then table.insert(out, path .. "=" .. tostring(a) .. "->" .. tostring(b)) end
	return out
end
function Q.corners(cx, cz, rot, w, d)
	local cf = CFrame.new(cx, 0, cz) * CFrame.Angles(0, math.rad(rot), 0)
	local o = {}
	for _, s in { { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, 1 } } do local p = cf * Vector3.new(s[1] * w / 2, 0, s[2] * d / 2) table.insert(o, { p.X, p.Z }) end
	return o
end
local function area(poly) local a = 0 for i = 1, #poly do local p, q = poly[i], poly[i % #poly + 1] a += p[1] * q[2] - q[1] * p[2] end return a / 2 end
local function clip(subj, clipP)
	local out = subj
	local ccw = area(clipP) > 0
	for i = 1, #clipP do
		local A, Bp = clipP[i], clipP[i % #clipP + 1]
		local function inside(p) local c = (Bp[1] - A[1]) * (p[2] - A[2]) - (Bp[2] - A[2]) * (p[1] - A[1]) if ccw then return c >= 0 else return c <= 0 end end
		local function inter(p, q)
			local x1, y1, x2, y2, x3, y3, x4, y4 = p[1], p[2], q[1], q[2], A[1], A[2], Bp[1], Bp[2]
			local den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
			local t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
			return { x1 + t * (x2 - x1), y1 + t * (y2 - y1) }
		end
		local inp = out out = {}
		if #inp == 0 then break end
		for j = 1, #inp do local cur, prev = inp[j], inp[(j - 2) % #inp + 1]
			if inside(cur) then if not inside(prev) then table.insert(out, inter(prev, cur)) end table.insert(out, cur)
			elseif inside(prev) then table.insert(out, inter(prev, cur)) end end
	end
	return out
end
function Q.overlapArea(a, b) local c = clip(Q.corners(a[1], a[2], a[3], a[4], a[5]), Q.corners(b[1], b[2], b[3], b[4], b[5])) if #c < 3 then return 0 end return math.abs(area(c)) end
function Q.pose(it) return it.cx or (it.x + 0.5), it.cz or (it.z + 0.5), it.rot or (it.r or 0) * 90 end
Q.LAND = { { 0, 7, 0, 7 }, { 0, 7, -2, 7 }, { 0, 7, -4, 7 }, { -1, 8, -4, 7 }, { -1, 8, -7, 7 } } -- Tuning.LAND copied by hand
-- every overlapping pair and every footprint outside the BOUGHT land. Buildings are 0.95 x 0.95; since M15 A2 each
-- decoration has its own footprint (w along its local X, d along its local Z, cells; the path stays 0.95): the sizes are
-- READ from Footprint.size (the data), the overlap test stays this file's own polygon clip (W8, M15).
local FP = require(game.ReplicatedStorage.HAC.Shared.Footprint)
function Q.audit(pr)
	local b = Q.LAND[(pr.land and pr.land.level) or 1]
	-- W8 (M15): the land from the game's own Land.bounds when it loads (the hand copy above predates M14's larger land)
	local okL, lb = pcall(function() return require(game.ReplicatedStorage.HAC.Shared.Land).bounds((pr.land and pr.land.level) or 1, require(game.ReplicatedStorage.HAC.Shared.Tuning)) end)
	if okL and type(lb) == "table" and lb.x0 then b = { lb.x0, lb.x1, lb.z0, lb.z1 } end
	local rects = {}
	for _, it in pr.plot.items do local cx, cz, r = Q.pose(it) table.insert(rects, { cx, cz, r, 0.95, 0.95, it.id }) end
	for _, it in pr.plot.decor do local cx, cz, r = Q.pose(it) local w, d = FP.size(it.id, "decor") table.insert(rects, { cx, cz, r, w, d, "decor:" .. it.id }) end
	local bad = {}
	for i = 1, #rects do
		for _, p in Q.corners(table.unpack(rects[i], 1, 5)) do
			if p[1] < b[1] - 1e-6 or p[1] > b[2] + 1 + 1e-6 or p[2] < b[3] - 1e-6 or p[2] > b[4] + 1 + 1e-6 then table.insert(bad, "OUT " .. rects[i][6]) break end
		end
		for j = i + 1, #rects do if Q.overlapArea(rects[i], rects[j]) > 1e-6 then table.insert(bad, "OVL " .. rects[i][6] .. " x " .. rects[j][6]) end end
	end
	return bad, #rects
end
-- Neighbor Likes, own implementation: centre distance <= 1.125, 4 nearest (distance, cx, cz, index), Buildings.likes, cap 3
local B = require(game.ReplicatedStorage.HAC.Shared.Buildings)
function Q.myLikes(items)
	local P = {} for i, it in items do if B.byId[it.id] then local cx, cz = Q.pose(it) P[i] = { cx, cz } end end
	local tot, per = 0, {}
	for i, me in P do
		local c = {}
		for j, o in P do if j ~= i then local d = math.sqrt((o[1] - me[1]) ^ 2 + (o[2] - me[2]) ^ 2) if d <= 1.125 + 1e-9 then table.insert(c, { d, o[1], o[2], j }) end end end
		table.sort(c, function(a, b) if a[1] ~= b[1] then return a[1] < b[1] end if a[2] ~= b[2] then return a[2] < b[2] end if a[3] ~= b[3] then return a[3] < b[3] end return a[4] < b[4] end)
		local s = 0 for k = 1, math.min(4, #c) do if B.likes(B.byId[items[i].id], B.byId[items[c[k][4]].id]) then s += 1 end end
		s = math.min(s, 3) per[i] = s tot += s
	end
	return tot, per
end
-- old grid algorithm (orthogonal cells) for legacy saves
function Q.oldLikes(items)
	local at = {} for i, it in items do if B.byId[it.id] then at[it.x .. "," .. it.z] = i end end
	local tot = 0
	for _, it in items do local b = B.byId[it.id] if b then local s = 0
		for _, d in { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } } do local j = at[(it.x + d[1]) .. "," .. (it.z + d[2])] if j and B.likes(b, B.byId[items[j].id]) then s += 1 end end
		tot += math.min(s, 3) end end
	return tot
end
-- plot-relative pose of every rendered model from its pivot and the plot Floor (8-stud cells, half plot 32)
function Q.readPlot(plot)
	local f = plot.Floor local o = f.CFrame * CFrame.new(0, f.Size.Y / 2, 0)
	local out = {}
	for _, m in plot.Items:GetChildren() do if m:IsA("Model") then
		local rel = o:ToObjectSpace(m:GetPivot()) local lv = rel.LookVector
		table.insert(out, { id = m.Name, cx = (rel.X + 32) / 8, cz = (rel.Z + 32) / 8, y = rel.Y, yaw = math.deg(math.atan2(-lv.X, -lv.Z)) % 360 })
	end end
	return out
end
function Q.cmpPlot(plot, items) -- -> models, missing, max pos err (cells), max yaw err (deg), max |y|
	local models = Q.readPlot(plot)
	local used, maxd, maxa, maxy, miss = {}, 0, 0, 0, 0
	for _, it in items do local cx, cz, r = Q.pose(it)
		local best, bd = nil, 1e9 for k, m in models do if not used[k] and m.id == it.id then local d = (m.cx - cx) ^ 2 + (m.cz - cz) ^ 2 if d < bd then best, bd = k, d end end end
		if not best then miss += 1 else used[best] = true local m = models[best]
			maxd = math.max(maxd, math.sqrt(bd)) maxa = math.max(maxa, math.abs(((m.yaw - r) + 180) % 360 - 180)) maxy = math.max(maxy, math.abs(m.y)) end
	end
	return #models, miss, maxd, maxa, maxy
end
]==]

local CLIENT = [==[
local C = {}
_G.QA24C2 = C
local plr = game.Players.LocalPlayer
local H = plr.HAC_ClientDebug
local UIS = game:GetService("UserInputService")
function C.plot() for _, p in workspace.HAC_World.Plots:GetChildren() do if p:GetAttribute("OwnerUserId") == plr.UserId then return p end end end
function C.world(cx, cz) local f = C.plot().Floor local o = f.CFrame * CFrame.new(0, f.Size.Y / 2, 0) return (o * CFrame.new(cx * 8 - 32, 0, cz * 8 - 32)).Position end
-- user_mouse_input x / y = GUI coords = viewport minus the 58 px top inset (measured)
function C.screen(cx, cz) local v, on = workspace.CurrentCamera:WorldToViewportPoint(C.world(cx, cz)) return math.floor(v.X + 0.5), math.floor(v.Y - 58 + 0.5), on end
function C.info() return H:Invoke("placeInfo") end
-- M15 (W8): the My Plot button's GUI px (click it with user_mouse_input to open the Top view before aiming)
function C.topButton()
	for _, d in plr.PlayerGui:GetDescendants() do
		if d:IsA("GuiButton") and d.Visible then
			local txt = d:IsA("TextButton") and d.Text or ""
			for _, c in d:GetDescendants() do if c:IsA("TextLabel") then txt ..= c.Text end end
			if string.find(txt, "My Plot", 1, true) then local p, s = d.AbsolutePosition, d.AbsoluteSize return math.floor(p.X + s.X / 2), math.floor(p.Y + s.Y / 2) end
		end
	end
end
-- per-frame ghost logger (use a fresh table per run; do not index by position after trimming)
C.log = {}
C.conn = game:GetService("RunService").RenderStepped:Connect(function()
	local i = H:Invoke("placeInfo") local g = i.ghost local m = UIS:GetMouseLocation()
	table.insert(C.log, { mx = m.X, my = m.Y - 58, ph = i.phase, cx = g and g.cx, cz = g and g.cz, rot = g and g.rot, valid = g and g.valid, jobs = #(i.jobs or {}) })
end)
-- for each mouse target: the ghost pose while the pointer rested there (aim) and the pose in the last frame before the
-- Place job appeared (at click); compare with the saved items afterwards
function C.analyze(targets, fromIdx)
	local out, L = {}, C.log
	for _, t in targets do
		local ai
		for i = fromIdx or 1, #L do if math.abs(L[i].mx - t[1]) <= 1 and math.abs(L[i].my - t[2]) <= 1 then ai = i end end
		if not ai then table.insert(out, "target never reached") continue end
		local A, Bf = L[ai], nil
		for i = ai + 1, #L do local e = L[i] if e.jobs > A.jobs or e.ph ~= "ghost" then Bf = L[i - 1] break end end
		table.insert(out, string.format("aim %s,%s@%s valid=%s | at click %s,%s@%s", tostring(A.cx), tostring(A.cz), tostring(A.rot), tostring(A.valid),
			Bf and tostring(Bf.cx) or "?", Bf and tostring(Bf.cz) or "?", Bf and tostring(Bf.rot) or "?"))
	end
	return out
end
]==]

return { SERVER = SERVER, CLIENT = CLIENT }
