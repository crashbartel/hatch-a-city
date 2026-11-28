--!nocheck
-- QA_Freebuild_UI.luau (assignment 22, independent UI QA). Read-only recipe: paste into execute_luau on the CLIENT
-- datamodel of the LOCAL place (game.PlaceId == 0) during Play. Changes nothing in the place.
--   QA.texts()      -> every visible text in our ScreenGuis (gui, text, rect, TextFits) + fallback-word hits
--   QA.edge()       -> Build view edge check: every buildable EDGE cell (land bounds) projected with the REAL camera
--                      (Camera:WorldToViewportPoint of the cell's 4 ground corners) vs every visible control rect
--                      (M15, W8: a placement no longer opens the overhead view; open the Top view first: My Plot, T,
--                      or HAC_ClientDebug "aim" "top" true in the same call)
--   QA.rects(names) -> AbsolutePosition / AbsoluteSize of named HUD blocks in viewport px
assert(game.PlaceId == 0, "QA_Freebuild_UI: local place only")
local QA = {}
local lp = game:GetService("Players").LocalPlayer
local pg = lp.PlayerGui
local GuiService = game:GetService("GuiService")
local OURS = { "HAC_Hud", "HAC_Modal", "HAC_Coach", "HAC_Prompts", "HAC_Pins" }
local FALLBACK = { Wish = true, Set = true, Bag = true, Pal = true, Love = true }

local function shown(i)
	local p = i
	while p and not p:IsA("LayerCollector") do
		if p:IsA("GuiObject") and not p.Visible then
			return false
		end
		p = p.Parent
	end
	return p ~= nil and p.Enabled
end
QA.shown = shown

-- viewport-space rect of a GuiObject. Measured in Studio Play (2026-11-12): AbsolutePosition is reported below the
-- 58 px top inset for EVERY ScreenGui here, including IgnoreGuiInset ones (checked against captures and
-- GetGuiObjectsAtPosition), so the inset is always added. user_mouse_input x/y = AbsolutePosition.
local function vrect(o)
	local dy = GuiService:GetGuiInset().Y
	return o.AbsolutePosition.X, o.AbsolutePosition.Y + dy, o.AbsolutePosition.X + o.AbsoluteSize.X, o.AbsolutePosition.Y + o.AbsoluteSize.Y + dy
end
QA.vrect = vrect

function QA.texts()
	local out, hits = {}, {}
	for _, n in OURS do
		local g = pg:FindFirstChild(n)
		if g then
			for _, d in g:GetDescendants() do
				if (d:IsA("TextLabel") or d:IsA("TextButton")) and d.Text ~= "" and shown(d) and d.TextTransparency < 0.95 then
					local x0, y0, x1, y1 = vrect(d)
					table.insert(out, string.format("[%s] '%s' %d,%d-%d,%d fits=%s", n, d.Text, x0, y0, x1, y1, tostring(d.TextFits)))
					if FALLBACK[d.Text] then
						table.insert(hits, d:GetFullName())
					end
				end
			end
		end
	end
	return out, hits
end

local function inQuad(px, py, q)
	local sign = nil
	for i = 1, 4 do
		local a, b = q[i], q[i % 4 + 1]
		local c = (b.X - a.X) * (py - a.Y) - (b.Y - a.Y) * (px - a.X)
		if c ~= 0 then
			local s = c > 0
			if sign == nil then
				sign = s
			elseif sign ~= s then
				return false
			end
		end
	end
	return true
end

local function quadHitsRect(q, x0, y0, x1, y1)
	for _, p in q do
		if p.X >= x0 and p.X <= x1 and p.Y >= y0 and p.Y <= y1 then
			return true
		end
	end
	-- edge midpoints and centre
	local cx, cy = 0, 0
	for i = 1, 4 do
		local a, b = q[i], q[i % 4 + 1]
		local mx, my = (a.X + b.X) / 2, (a.Y + b.Y) / 2
		if mx >= x0 and mx <= x1 and my >= y0 and my <= y1 then
			return true
		end
		cx += a.X / 4
		cy += a.Y / 4
	end
	if cx >= x0 and cx <= x1 and cy >= y0 and cy <= y1 then
		return true
	end
	for _, c in { { x0, y0 }, { x1, y0 }, { x0, y1 }, { x1, y1 } } do
		if inQuad(c[1], c[2], q) then
			return true
		end
	end
	return false
end

function QA.controls()
	local list = {}
	for _, n in OURS do
		local g = pg:FindFirstChild(n)
		if g and g:IsA("ScreenGui") then
			for _, d in g:GetDescendants() do
				if d:IsA("GuiButton") and shown(d) and d.AbsoluteSize.X > 2 then
					local x0, y0, x1, y1 = vrect(d)
					table.insert(list, { name = d:GetFullName():gsub("^.-PlayerGui%.", ""), r = { x0, y0, x1, y1 } })
				end
			end
		end
	end
	return list
end

function QA.edge()
	local Grid = require(game:GetService("ReplicatedStorage").HAC.Shared.Grid)
	local plot
	for _, p in workspace.HAC_World.Plots:GetChildren() do
		if p:GetAttribute("OwnerUserId") == lp.UserId then
			plot = p
		end
	end
	local st = lp.HAC_ClientDebug:Invoke("state")
	local b = st.land.bounds
	local origin = plot.Floor.CFrame * CFrame.new(0, 0.5, 0)
	local C, H = Grid.CELL_STUDS, Grid.HALF
	local cam = workspace.CurrentCamera
	local vp = cam.ViewportSize
	local inset = GuiService:GetGuiInset().Y
	local controls = QA.controls()
	-- SIMULATED phone (HAC_ClientDebug setViewport): the "screen" is the HUD Root's preview rect, not the Studio viewport
	local sx0, sy0, sx1, sy1 = 0, inset, vp.X, vp.Y
	local root = pg.HAC_Hud.Root
	if root:FindFirstChild("PreviewFrame") then
		sx0, sy0, sx1, sy1 = vrect(root)
	end
	local res = { bounds = { b.x0, b.x1, b.z0, b.z1 }, vp = { vp.X, vp.Y }, screen = { sx0, sy0, sx1, sy1 }, edgeCells = 0, offscreen = {}, underInset = {}, hits = {}, minCellPx = math.huge }
	local function cellQuad(x, z)
		local q = {}
		for _, c in { { x, z }, { x + 1, z }, { x + 1, z + 1 }, { x, z + 1 } } do
			local w = origin * Vector3.new(c[1] * C - H, 0, c[2] * C - H)
			local s, on = cam:WorldToViewportPoint(w)
			table.insert(q, { X = s.X, Y = s.Y, on = on and s.Z > 0 })
		end
		return q
	end
	local seen = {}
	local function check(x, z)
		local k = x .. "," .. z
		if seen[k] then
			return
		end
		seen[k] = true
		res.edgeCells += 1
		local q = cellQuad(x, z)
		local w = math.max(math.abs(q[2].X - q[1].X), math.abs(q[3].X - q[4].X))
		res.minCellPx = math.min(res.minCellPx, w)
		for _, p in q do
			if not p.on or p.X < sx0 or p.X > sx1 or p.Y < sy0 or p.Y > sy1 then
				table.insert(res.offscreen, k)
				break
			end
		end
		for _, c in controls do
			if quadHitsRect(q, c.r[1], c.r[2], c.r[3], c.r[4]) then
				table.insert(res.hits, k .. " <- " .. c.name)
			end
		end
	end
	for x = b.x0, b.x1 do
		check(x, b.z0)
		check(x, b.z1)
	end
	for z = b.z0, b.z1 do
		check(b.x0, z)
		check(b.x1, z)
	end
	res.controlCount = #controls
	return res
end

return QA
