--!nonstrict
-- M13P2 B54: paint player roads in the Build view (contract docs/M13_PART2_CONTRACT.md P8, P9). Free and cosmetic.
-- These are NOT the shared street's moving lanes (server RoadLanes.luau).
--
-- RoadPaint.begin() (the Inventory's "Roads" row) opens paint mode INSIDE the existing placement mode: the Build / Plot
-- view camera of Placement (togglePlotView), its pointer-to-cell ray (Placement.pointerCell), its Done button, its
-- grid lines, and a small block where the placing bar sits (Erase toggle, live tile count, "free, uses building
-- space"). Press or drag over cells to lay (Erase: remove); every cell is judged with the shared rule
-- Footprint.roadCheck (the server's own); a cell that cannot be laid shows the ghost's "does not fit" look (red plate,
-- cross + the reason words). On release ONE request carries the cells that pass and would change (LayRoad / EraseRoad,
-- at most Rules.ROAD_MAX_CELLS = 64; a nonce action: retries apply once). After a success the existing Undo slot
-- (Placement.showUndo, 8 s) offers the reverse request for exactly the cells that stroke changed; Placement.undo sends
-- it through RoadPaint.send. Paint mode ends with Done, when a ghost is picked up, or on someone else's plot.
-- Mouse: hover shows the cell, press-drag paints. Touch: one-finger drag paints; a second finger cancels the stroke.
-- Studio QA: RoadPaint.debugInfo(); RoadPaint.pointer(phase, x, y) runs the same stroke code the input handlers run.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared")
local Roads = require(Shared:WaitForChild("Roads"))
local Footprint = require(Shared:WaitForChild("Footprint"))
local Grid = require(Shared:WaitForChild("Grid"))
local RoadShape = require(Shared:WaitForChild("RoadShape")) -- M14 R1: the preview draws the real road shape

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))
local World = require(Client:WaitForChild("World"))
local Placement = require(Client:WaitForChild("Placement"))

local RoadPaint = {}
RoadPaint.active = false
RoadPaint.erase = false
RoadPaint.MAX = 64 -- Rules.ROAD_MAX_CELLS
RoadPaint.WORDS = "Free. Each tile uses a building spot."

local VALID, BLOCK = Color3.fromRGB(90, 220, 120), Color3.fromRGB(240, 80, 80) -- Placement's ghost plate colours
local GOES, FAINT = Color3.fromRGB(255, 176, 64), Color3.fromRGB(235, 235, 235) -- M14 R1: erase "will go" / no change
local LINGER = 1.6 -- refused cells stay red this long after the release
local PENDING_MAX = 4 -- M14 R1: a sent stroke's ghosts wait at most this long (s) for the server's road
RoadPaint.OVER_WORDS = "64 tiles at most" -- M14 R1: the card over cells past Rules.ROAD_MAX_CELLS
-- M14 R2: the eight cells around one cell (a laid / erased cell can reshape its diagonals' corner squares)
local NEAR = { { 1, 0 }, { 0, 1 }, { -1, 0 }, { 0, -1 }, { 1, 1 }, { -1, 1 }, { -1, -1 }, { 1, -1 } }

local ui: any = nil -- {frame, mode, count, card}
local plates: { [number]: any } = {} -- bit index -> {sig, inst, x, z, kind, piece, turn} (M14 R1 marks)
local stroke: any = nil -- {input?, mouse, order = {{x, z}}, seen = {[idx] = true}, last = {x, z}?, full, over = {{x, z}}}
local hover: any = nil -- {x, z}
local linger: any = nil -- {cells = {{x, z, code}}, code, untilT}
-- M14 R1: the sent stroke's marks until the server's road for those cells has arrived (or PENDING_MAX):
-- {cells = {{x, z, piece?, turn?, fill?}}, erase, replied, sentAt}
local pending: any = nil
local started = false
local seq = 0
local beat: RBXScriptConnection? = nil
local qa = { strokes = 0, sent = 0, lastReply = false :: any, lastStroke = false :: any }

local function toast(text: string)
	if Placement.toast then
		Placement.toast(text)
	end
end

local function roadsString(): string?
	local s = State.state
	return if type(s) == "table" and type(s.plot) == "table" then s.plot.roads else nil
end

local function plotData(): any
	local s = State.state or {}
	return { items = s.items or {}, decor = s.decor or {}, roads = roadsString() }
end

-- (ok, code?, changes): the shared rule for this cell in the current mode; `changes` = it would flip
local function judge(x: number, z: number, set: any, pd: any, b: any): (boolean, string?, boolean)
	local ok, code = Footprint.roadCheck(pd, x, z, b, RoadPaint.erase)
	return ok, code, ok and Roads.has(set, x, z) == RoadPaint.erase
end

-- M14 R1: the road set as it will be after `cells` are laid (erase false) or erased (a copy; `set` is not touched)
function RoadPaint.afterSet(set: any, cells: { { number } }, erase: boolean): { [number]: boolean }
	local after = table.clone(set)
	for _, c in cells do
		local i = Roads.index(c[1], c[2])
		if i then
			after[i] = if erase then nil else true
		end
	end
	return after
end

local function gridLines(on: boolean)
	local lv = Client:FindFirstChild("LandView")
	local ok, LV = false, nil
	if lv then
		ok, LV = pcall(require, lv)
	end
	if ok and type(LV) == "table" and type(LV.setGridLines) == "function" then
		pcall(LV.setGridLines, on)
	end
end

-- preview marks --------------------------------------------------------------------------------------------------
-- M14 R1 (contract M14_PART2 4.3): one mark per cell, keyed by its bit index: a "ghost" (the cell's real road shape
-- from Shared.RoadShape, see-through, green outline) or a "plate" (flat square: red = will be skipped, amber = will be
-- erased, faint = no change). A mark is rebuilt only when its signature changes, so a drag does not churn instances.
local function newPart(name: string): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	return p
end

local function fxParent(): Instance
	return workspace:FindFirstChild("HAC_ClientFX") or workspace
end

local function buildPlate(plot: Model, x: number, z: number, color: Color3, transparency: number): Instance
	local c = Grid.CELL_STUDS
	local p = newPart("HAC_RoadPlate")
	p.Material = Enum.Material.SmoothPlastic
	p.Size = Vector3.new(c * 0.94, 0.12, c * 0.94)
	p.CFrame = World.plotOrigin(plot) * CFrame.new(Grid.cellToLocal(x, z) + Vector3.new(0, 0.34, 0)) -- over a road top (0.27)
	p.Color = color
	p.Transparency = transparency
	local box = Instance.new("SelectionBox")
	box.Name = "Outline"
	box.Adornee = p
	box.Color3 = color
	box.LineThickness = 0.12
	box.SurfaceTransparency = 1
	box.Parent = p
	return p
end

-- the road this cell will have: RoadShape's parts, lifted GHOST_LIFT so a ghost over a drawn road never z-fights it
local GHOST_LIFT = 0.03
local function buildGhost(plot: Model, x: number, z: number, piece: string, turn: number, fill: number, transparency: number): Instance
	local m = Instance.new("Model")
	m.Name = "HAC_RoadGhost"
	m:SetAttribute("Piece", piece)
	m:SetAttribute("Turn", turn)
	m:SetAttribute("Fill", fill)
	local at = World.plotOrigin(plot) * CFrame.new(Grid.cellToLocal(x, z) + Vector3.new(0, GHOST_LIFT, 0))
	for _, spec in RoadShape.parts(piece, turn, fill) do
		local cf, size = RoadShape.placement(spec)
		local p = newPart(spec.name)
		if spec.kind == "disc" then
			p.Shape = Enum.PartType.Cylinder
		end
		p.Material = Enum.Material.SmoothPlastic
		p.Color = RoadShape.COLORS[spec.color]
		-- the light kerb shows through a see-through asphalt and washed the ghost out: asphalt more solid, kerb fainter
		p.Transparency = if spec.color == "kerb" then math.min(0.9, transparency + 0.25) elseif spec.color == "road" then transparency * 0.6 else transparency
		p.Size = size
		p.CFrame = at * cf
		p.Parent = m
	end
	local box = Instance.new("SelectionBox")
	box.Name = "Outline"
	box.Adornee = m
	box.Color3 = VALID
	box.LineThickness = 0.06
	box.SurfaceTransparency = 1
	box.Parent = m
	return m
end

-- spec = {kind = "ghost", piece, turn, fill, t} | {kind = "plate", color, t}
local function markAt(x: number, z: number, spec: any)
	local plot = World.ownPlot()
	local i = Roads.index(x, z)
	if not (plot and i) then
		return
	end
	local sig = if spec.kind == "ghost" then `g{spec.piece}{spec.turn}f{spec.fill}:{spec.t}` else `p{spec.color:ToHex()}:{spec.t}`
	local cur = plates[i] :: any
	if cur and cur.sig == sig then
		return
	end
	if cur then
		cur.inst:Destroy()
	end
	local inst = if spec.kind == "ghost" then buildGhost(plot, x, z, spec.piece, spec.turn, spec.fill, spec.t) else buildPlate(plot, x, z, spec.color, spec.t)
	inst.Parent = fxParent()
	plates[i] = { sig = sig, inst = inst, x = x, z = z, kind = spec.kind, piece = spec.piece or false, turn = spec.turn or false } :: any
end

local function clearPlates()
	for _, p in plates do
		(p :: any).inst:Destroy()
	end
	plates = {}
end

-- the card (shape + word, never colour alone): pinned over a cell
local cardAt: Vector3? = nil
local function setCard(ok: boolean?, word: string?, x: number?, z: number?)
	if not ui then
		return
	end
	local card = ui.card
	if ok == nil or not word or not x then
		cardAt = nil
		card.Plate.Visible = false
		return
	end
	local plot = World.ownPlot()
	cardAt = if plot then World.plotOrigin(plot):PointToWorldSpace(Grid.cellToLocal(x, z :: number) + Vector3.new(0, 1, 0)) else nil
	local back = card.Plate
	back.Visible = true
	back.Ok.Visible = ok == true
	back.No.Visible = ok ~= true
	back.Word.Text = word
	back.Edge.Color = if ok then VALID else BLOCK
	card.Size = UDim2.fromOffset(math.clamp(56 + #word * 9, 150, 330), 40)
end

-- bar ------------------------------------------------------------------------------------------------------------
local refresh: () -> ()

local function buildBar()
	local hud = UI.guis.Hud
	if not (hud and hud.Root) then
		return
	end
	-- the bar block's column (Land.BAR_BLOCK, bottom-right): Placement's Done is its bottom row and Hud docks the
	-- Inventory button right above it (Hud.placingLayout: bottom at 16 + 59 x scale); these two rows sit above that
	local gemH, rowGap, bw = 55, 8, 188
	local s = UI.scale()
	local frame = UI.new("Frame", { Name = "RoadBar", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.new(1, -8, 1, -(16 + (59 + 55 + 2 * rowGap) * s)), Size = UDim2.fromOffset(bw, 2 * gemH + rowGap), Parent = hud.Root })
	UI.addScale(frame)
	local modeGem, modeCol = UI.iconButtonWithWord({ name = "RoadMode", word = "Erase", family = if RoadPaint.erase then "red" else "slate",
		onClick = function()
			RoadPaint.setErase(not RoadPaint.erase)
		end })
	modeCol.Parent = frame
	modeGem.Root.Name = "EraseBtn"
	local countBox = UI.new("Frame", { Name = "Count", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.2, Position = UDim2.fromOffset(bw - 92, 0),
		Size = UDim2.fromOffset(92, gemH), Active = true, Parent = frame })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = countBox })
	local count = UI.label("", 16, { Name = "N", Size = UDim2.fromScale(1, 1), TextWrapped = true, Parent = countBox })
	local wordsBox = UI.new("Frame", { Name = "Words", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.2, Position = UDim2.fromOffset(0, gemH + rowGap),
		Size = UDim2.fromOffset(bw, gemH), Active = true, Parent = frame })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = wordsBox })
	UI.label(RoadPaint.WORDS, 14, { Name = "W", Position = UDim2.fromOffset(8, 0), Size = UDim2.new(1, -16, 1, 0), TextWrapped = true, Parent = wordsBox })
	-- the card: the ghost mark's look (Placement makeMarkAndPlate), pinned above the cell
	local card = UI.new("Frame", { Name = "RoadMark", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Size = UDim2.fromOffset(176, 40) })
	local back = UI.new("Frame", { Name = "Plate", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.15, Size = UDim2.fromScale(1, 1), Visible = false, Parent = card })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = back })
	UI.new("UIStroke", { Name = "Edge", Thickness = 3, Color = VALID, Parent = back })
	local okShape = UI.shape("check", 26, UI.familyColor("green"))
	okShape.Name = "Ok"
	okShape.Position = UDim2.fromOffset(8, 7)
	okShape.Parent = back
	local noShape = UI.shape("cross", 26, UI.familyColor("red"))
	noShape.Name = "No"
	noShape.Position = UDim2.fromOffset(8, 7)
	noShape.Parent = back
	UI.label("", 18, { Name = "Word", Position = UDim2.fromOffset(40, 0), Size = UDim2.new(1, -46, 0, 40), TextXAlignment = Enum.TextXAlignment.Left, Parent = back })
	local pin = UI.pin(card, function(): Vector3?
		return cardAt
	end, 400, { clamp = true })
	ui = { frame = frame, mode = modeGem, count = count, card = card, pin = pin }
end

local function destroyBar()
	if ui then
		ui.frame:Destroy()
		ui.pin:Destroy()
		ui = nil
	end
	cardAt = nil
end

-- plates, card and count from the stroke / hover / refused cells
refresh = function()
	if not RoadPaint.active then
		return
	end
	local set, pd, b = Roads.decode(roadsString()), plotData(), Placement.ownBounds()
	local base = Roads.count(set)
	-- M14 R1: every cell's wanted mark; a higher priority wins (red skip 4 > stroke change 3 > pending 2 > a reshaped
	-- road 1 > already in the wanted state 0)
	local wanted: { [number]: any } = {}
	local function want(x: number, z: number, spec: any, prio: number)
		local i = Roads.index(x, z)
		if i and not (wanted[i] and wanted[i].prio >= prio) then
			wanted[i] = { x = x, z = z, spec = spec, prio = prio }
		end
	end
	-- the cells that flip, drawn as they will be: laid cells as ghosts in their shape after the stroke, erased cells
	-- as amber plates; every drawn road beside them (M14 R2: diagonals too, for the corner squares) whose shape
	-- changes gets a fainter ghost of its new shape
	local function showChange(changed: { { number } }, erase: boolean, t: number)
		local after = RoadPaint.afterSet(set, changed, erase)
		for _, c in changed do
			if erase then
				want(c[1], c[2], { kind = "plate", color = GOES, t = 0.35 }, 3)
			else
				local p, r, f = Roads.shapeFill(after, c[1], c[2], b)
				want(c[1], c[2], { kind = "ghost", piece = p, turn = r, fill = f, t = t }, 3)
			end
			for _, d in NEAR do
				local nx, nz = c[1] + d[1], c[2] + d[2]
				if Roads.has(after, nx, nz) and Roads.has(set, nx, nz) then
					local p0, r0, f0 = Roads.shapeFill(set, nx, nz, b)
					local p1, r1, f1 = Roads.shapeFill(after, nx, nz, b)
					if p0 ~= p1 or r0 ~= r1 or f0 ~= f1 then
						want(nx, nz, { kind = "ghost", piece = p1, turn = r1, fill = f1, t = 0.55 }, 1)
					end
				end
			end
		end
	end
	local delta, firstBad, last, lastOver = 0, nil, nil, nil
	if pending then
		for _, c in pending.cells do
			want(c[1], c[2], if pending.erase then { kind = "plate", color = GOES, t = 0.35 } else { kind = "ghost", piece = c[3], turn = c[4], fill = c[5], t = 0.35 }, 2)
		end
	end
	if stroke then
		local changed = {}
		for _, c in stroke.order do
			local ok, code, change = judge(c[1], c[2], set, pd, b)
			if ok and change then
				table.insert(changed, c)
				delta += 1
			elseif ok then
				want(c[1], c[2], { kind = "plate", color = FAINT, t = 0.85 }, 0)
			else
				want(c[1], c[2], { kind = "plate", color = BLOCK, t = 0.45 }, 4)
				firstBad = firstBad or { c[1], c[2], code }
			end
			last = c
		end
		showChange(changed, RoadPaint.erase, 0.35)
		for _, c in stroke.over or {} do
			want(c[1], c[2], { kind = "plate", color = BLOCK, t = 0.45 }, 4)
			lastOver = c
		end
	elseif linger and os.clock() < linger.untilT then
		for _, c in linger.cells do
			want(c[1], c[2], { kind = "plate", color = BLOCK, t = 0.45 }, 4)
		end
		firstBad = linger.cells[1]
	elseif hover then
		local ok, code, change = judge(hover[1], hover[2], set, pd, b)
		if not ok then
			want(hover[1], hover[2], { kind = "plate", color = BLOCK, t = 0.55 }, 4)
			firstBad = { hover[1], hover[2], code }
		elseif change then
			showChange({ hover }, RoadPaint.erase, 0.45)
		else
			want(hover[1], hover[2], { kind = "plate", color = FAINT, t = 0.8 }, 0)
		end
	end
	for i, w in wanted do
		markAt(w.x, w.z, w.spec)
	end
	for i, p in plates do
		if not wanted[i] then
			p.inst:Destroy()
			plates[i] = nil
		end
	end
	-- M14 R2 (finding 6): cells past the 64 limit say so, even when the stroke also crosses a building
	if lastOver then
		setCard(false, RoadPaint.OVER_WORDS, lastOver[1], lastOver[2])
	elseif firstBad then
		setCard(false, State.friendly(firstBad[3]), firstBad[1], firstBad[2])
	elseif stroke and last then
		local words = (if RoadPaint.erase then "Erase " else "Lay ") .. delta .. (if delta == 1 then " tile" else " tiles")
		setCard(true, if stroke.full then words .. " (64 at most)" else words, last[1], last[2])
	else
		setCard(nil)
	end
	if ui then
		local text = if stroke and delta > 0 then `{base} {if RoadPaint.erase then "-" else "+"} {delta} tiles` else `{base} {if base == 1 then "tile" else "tiles"}`
		if ui.count.Text ~= text then
			ui.count.Text = text
		end
	end
end

-- stroke ---------------------------------------------------------------------------------------------------------
local function addCell(x: number, z: number)
	local i = Roads.index(x, z)
	if not i or stroke.seen[i] then
		return
	end
	if #stroke.order >= RoadPaint.MAX then
		stroke.full = true
		-- M14 R1: a cell past the limit is never sent (as before); it shows red until the release
		stroke.over = stroke.over or {}
		if #stroke.over < 256 then
			stroke.seen[i] = true
			table.insert(stroke.over, { x, z })
		end
		return
	end
	stroke.seen[i] = true
	table.insert(stroke.order, { x, z })
end

-- every cell on the way from the last one (a fast drag leaves no gap)
local function addAt(pos: Vector3 | Vector2)
	local x, z = Placement.pointerCell(pos)
	if not x then
		return
	end
	local l = stroke.last
	if l and (l[1] ~= x or l[2] ~= z) then
		local n = math.max(math.abs(x - l[1]), math.abs(z - l[2]))
		for k = 1, n do
			addCell(l[1] + math.floor((x - l[1]) * k / n + 0.5), l[2] + math.floor((z - l[2]) * k / n + 0.5))
		end
	else
		addCell(x, z)
	end
	stroke.last = { x, z }
	refresh()
end

-- one request: (ok, code?) after the answer. `isUndo`: Placement.undo's reverse stroke (never fills the slot again)
function RoadPaint.send(action: string, cells: { { number } }, isUndo: boolean?): (boolean, string?)
	local mySeq = Placement.nextLayoutSeq() -- clears the Undo slot first, like every layout request
	local before = Roads.decode(roadsString())
	seq += 1
	qa.sent += 1
	Placement.roadsOut = (Placement.roadsOut or 0) + 1
	local list = {}
	for _, c in cells do
		table.insert(list, { c[1], c[2] })
	end
	local reply = State.request(action, { cells = list }, "road#" .. seq)
	Placement.roadsOut = math.max(0, (Placement.roadsOut or 1) - 1)
	qa.lastReply = { action = action, ok = reply.ok == true, err = reply.err or false, cells = #list, undo = isUndo == true,
		settled = reply.settled == true, changed = false }
	if not reply.ok then
		if not isUndo then
			toast(State.message(reply) or State.friendly(reply.err))
		end
		return false, reply.err
	end
	local changed = type(reply.result) == "table" and type(reply.result.changed) == "table" and reply.result.changed or nil
	if changed == nil then
		-- settled from the state push (lost reply): the cells that were not in the wanted state before the send
		changed = {}
		for _, c in list do
			if Roads.has(before, c[1], c[2]) ~= (action == "LayRoad") then
				table.insert(changed, { c[1], c[2] })
			end
		end
	end
	qa.lastReply.changed = #changed
	if not isUndo and #changed > 0 and Placement.isNewestLayout(mySeq) and not Placement.blocked then
		Placement.showUndo({ action = "road", laid = action == "LayRoad", cells = changed, kind = "road", id = "road", from = {} })
	end
	return true, nil
end

local function finish()
	local s = stroke
	stroke = nil
	if not s then
		return
	end
	qa.strokes += 1
	local set, pd, b = Roads.decode(roadsString()), plotData(), Placement.ownBounds()
	local send, bad = {}, {}
	for _, c in s.order do
		local ok, code, change = judge(c[1], c[2], set, pd, b)
		if not ok then
			table.insert(bad, { c[1], c[2], code })
		elseif change then
			table.insert(send, { c[1], c[2] })
		end
	end
	qa.lastStroke = { cells = #s.order, sent = #send, refused = #bad, erase = RoadPaint.erase, code = if bad[1] then bad[1][3] else false }
	linger = if #bad > 0 then { cells = bad, untilT = os.clock() + LINGER } else nil
	if #send > 0 then
		-- M14 R1: the marks stay (laid cells in their after-stroke shape) until the server's road for them has arrived
		local after = RoadPaint.afterSet(set, send, RoadPaint.erase)
		local cells = {}
		for _, c in send do
			local p, r, f = Roads.shapeFill(after, c[1], c[2], b)
			table.insert(cells, { c[1], c[2], p, r, f })
		end
		local mine = { cells = cells, erase = RoadPaint.erase, replied = false, sentAt = os.clock() }
		pending = mine
		local action = if RoadPaint.erase then "EraseRoad" else "LayRoad"
		task.spawn(function()
			local ok = RoadPaint.send(action, send, false)
			if pending == mine then
				if ok then
					mine.replied = true
				else
					pending = nil
				end
			end
			refresh()
		end)
	end
	refresh()
	if linger then
		task.delay(LINGER + 0.05, refresh)
	end
end

-- the input handlers' steps, also used by the Studio hook: phase "down" | "move" | "up" at GUI px (input.Position)
function RoadPaint.pointer(phase: string, x: number, y: number, input: any?)
	if not RoadPaint.active then
		return
	end
	local pos = Vector2.new(x, y)
	if phase == "down" then
		if stroke or Placement.overControl(pos) then
			return
		end
		linger = nil
		stroke = { input = input, mouse = input == nil or input.UserInputType == Enum.UserInputType.MouseButton1, order = {}, seen = {} }
		addAt(pos)
	elseif phase == "move" then
		if stroke then
			if not Placement.overControl(pos) then
				addAt(pos)
			end
		else
			local cx, cz = Placement.pointerCell(pos)
			hover = if cx and Roads.index(cx, cz) and not Placement.overControl(pos) then { cx, cz } else nil -- off the frame: none
			refresh()
		end
	elseif phase == "up" then
		finish()
	end
end

local function ensureStarted()
	if started then
		return
	end
	started = true
	UserInputService.InputBegan:Connect(function(input, processed)
		local t = input.UserInputType
		if not RoadPaint.active or processed or (t ~= Enum.UserInputType.MouseButton1 and t ~= Enum.UserInputType.Touch) then
			return
		end
		if stroke and t == Enum.UserInputType.Touch and input ~= stroke.input then
			stroke = nil -- a second finger: no stroke (pinch / two-finger gestures never paint)
			refresh()
			return
		end
		RoadPaint.pointer("down", input.Position.X, input.Position.Y, input)
	end)
	UserInputService.InputChanged:Connect(function(input)
		if not RoadPaint.active then
			return
		end
		local t = input.UserInputType
		if stroke then
			if (stroke.mouse and t == Enum.UserInputType.MouseMovement) or input == stroke.input then
				RoadPaint.pointer("move", input.Position.X, input.Position.Y, input)
			end
		elseif t == Enum.UserInputType.MouseMovement then
			RoadPaint.pointer("move", input.Position.X, input.Position.Y, input)
		end
	end)
	UserInputService.InputEnded:Connect(function(input)
		if stroke and (input == stroke.input or (stroke.mouse and input.UserInputType == Enum.UserInputType.MouseButton1)) then
			RoadPaint.pointer("up", input.Position.X, input.Position.Y, input)
		end
	end)
	State.changed:Connect(function()
		refresh()
	end)
end

function RoadPaint.setErase(on: boolean)
	RoadPaint.erase = on == true
	stroke, linger = nil, nil
	if ui then
		destroyBar()
		buildBar()
	end
	refresh()
end

function RoadPaint.begin()
	if Placement.blocked then
		toast("Go home to build")
		return
	end
	if not (World.ownPlot() and State.state) then
		return
	end
	ensureStarted()
	if Placement.active then
		Placement.cancel(true)
	end
	Placement.select(nil)
	Placement.togglePlotView(true)
	if not Placement.plotView then
		return
	end
	RoadPaint.active = true
	stroke, hover, linger, pending = nil, nil, nil, nil
	Placement.suppressTapUntil = math.huge -- a tap paints, it never selects a building
	gridLines(true)
	destroyBar()
	buildBar()
	refresh()
	if beat then
		beat:Disconnect()
	end
	-- paint mode ends with the view (Done), when a ghost is taken up (Inventory) or on another player's plot
	beat = RunService.Heartbeat:Connect(function()
		if RoadPaint.active and (not Placement.plotView or Placement.active ~= nil or Placement.blocked) then
			RoadPaint.stop()
		elseif linger and os.clock() >= linger.untilT then
			linger = nil
			refresh()
		elseif pending and (os.clock() - pending.sentAt > PENDING_MAX or (pending.replied and RoadPaint.arrived(pending))) then
			pending = nil
			refresh()
		end
	end)
end

function RoadPaint.stop()
	if not RoadPaint.active then
		return
	end
	RoadPaint.active = false
	stroke, hover, linger, pending = nil, nil, nil, nil
	if beat then
		beat:Disconnect()
		beat = nil
	end
	clearPlates()
	destroyBar()
	Placement.suppressTapUntil = os.clock() + 0.3
	if not Placement.active then
		gridLines(false)
	end
end

-- M14 R1: true when the server's road for a sent stroke is drawn on this client (laid cells present with parts,
-- erased cells gone)
function RoadPaint.arrived(p: any): boolean
	local plot = World.ownPlot()
	local folder = plot and plot:FindFirstChild("Roads")
	for _, c in p.cells do
		local m = folder and folder:FindFirstChild(Grid.key(c[1], c[2]))
		if p.erase then
			if m then
				return false
			end
		elseif not (m and #m:GetChildren() > 0) then
			return false
		end
	end
	return true
end

function RoadPaint.debugInfo(): any
	local n, ghosts, marks = 0, 0, {}
	for _, p in plates do
		n += 1
		ghosts += if p.kind == "ghost" then 1 else 0
		table.insert(marks, `{p.x},{p.z}:{p.sig}`)
	end
	table.sort(marks)
	return {
		active = RoadPaint.active, erase = RoadPaint.erase, stroke = if stroke then #stroke.order else false, plates = n,
		ghosts = ghosts, marks = marks, over = if stroke and stroke.over then #stroke.over else 0, pending = if pending then #pending.cells else 0,
		count = if ui then ui.count.Text else false, card = if ui and ui.card.Plate.Visible then ui.card.Plate.Word.Text else false,
		roads = roadsString() or false, strokes = qa.strokes, sent = qa.sent, lastReply = qa.lastReply, lastStroke = qa.lastStroke,
		roadsOut = Placement.roadsOut or 0,
	}
end

-- Studio-only QA hook (HOOK label; like Inventory's HAC_InventoryTap): LocalPlayer.HAC_RoadPaint:Invoke(cmd, ...)
--   "begin" | "stop" | "info" | "erase" (on) | "pointer" (phase, x, y: the handlers' own step) | "undo" (the Undo
--   button's handler) | "cellScreen" (x, z) -> GUI px of a cell centre (input.Position space)
if RunService:IsStudio() then
	local hook = Instance.new("BindableFunction")
	hook.Name = "HAC_RoadPaint"
	hook.OnInvoke = function(cmd: any, a: any, b: any, c: any): any
		if cmd == "begin" then
			RoadPaint.begin()
		elseif cmd == "stop" then
			RoadPaint.stop()
		elseif cmd == "erase" then
			RoadPaint.setErase(a == true)
		elseif cmd == "pointer" then
			RoadPaint.pointer(a, b, c)
		elseif cmd == "undo" then
			return Placement.undo()
		elseif cmd == "cellScreen" then
			local plot = World.ownPlot()
			if not plot then
				return false
			end
			local p = World.plotOrigin(plot):PointToWorldSpace(Grid.cellToLocal(a, b))
			local s, on = workspace.CurrentCamera:WorldToScreenPoint(p)
			return { x = s.X, y = s.Y, on = on }
		end
		return RoadPaint.debugInfo()
	end
	hook.Parent = game:GetService("Players").LocalPlayer
end

return RoadPaint
