--!nonstrict
-- PlaceFeedback (milestone 15, Part A, A1 "Feedback"; worker W5; report docs/m15/W5_place_feedback.md).
--
-- What the player sees about "does it fit here" while a ghost is out, on top of Placement's own plate and card:
--   * a RIM round the ghost's footprint plate (the item's true rectangle: Footprint.size w x d, turned with the item;
--     the plate itself is Placement's). Four bright Neon strips standing just INSIDE the plate's edge, each with a dark
--     edge line, and the plate's own SelectionBox dark on the footprint's edge, so the edge reads on green or snowy grass
--     from player height (the strips stand 0.3 stud up) and from the Top view (the strip width grows with the camera
--     distance, up to 30 % of the shorter side). Fits: a pale plate with a green rim. Blocked: a red plate, red rim.
--   * the item IN THE WAY tinted: a building, a decoration or the road cell the ghost touches gets one red Highlight
--     (Occluded) while it blocks. The Highlight is never a child of the blocker: it lives in HAC_ClientFX and only its
--     Adornee points at the model, so nothing of the blocker is recoloured, a server redraw or Store of the blocker
--     cannot strand it, and clear() always finds it. Engine facts this follows: a Highlight is not drawn on a
--     transparent part (the art's opaque parts carry it), and two Highlights that overlap on screen share one mask
--     (the nearer adornee wins per pixel): the tint is Occluded and the plate's draw-through outline sits under the
--     ground, so where the blocker stands in front of the footprint the blocker's tint is what shows (both are red).
--   * the card's words naming the blocker come from Placement itself (W6: PlaceCheck.words = Footprint.blockerText:
--     "Too close to the Playground Park", "Too close to the Bench" (FX1: decorations are named too), "Keep the road
--     clear"); this module only reads
--     the blocker Placement stored on the verdict.
--
-- API (Placement.luau calls two of these, one line each):
--   PlaceFeedback.update(a, plate)    a = Placement.active (reads valid, blocker); plate = the ghost plate Part. Restyles
--                                     the plate and rim and moves the tint to a.blocker's model ({kind = "building" |
--                                     "decor", item} or {kind = "road", x, z}, set by updateGhost; nil = nothing tinted)
--   PlaceFeedback.clear()             drops the rim, the tint and the per-frame step (the ghost is gone: Place, Cancel,
--                                     Done, a new ghost); safe to call any number of times
--   PlaceFeedback.blockerOf(a) -> blocker?                 a.blocker while the ghost is blocked, else nil
--   PlaceFeedback.modelOf(blocker) -> Instance?            the model drawn for a blocker on the own plot
--   PlaceFeedback.tinted() -> Instance?                    the model that carries the tint now (FX1: the card keeps it clear)
--   PlaceFeedback.info() -> table                          QA readout (tinted model, blocker, words, rim, counts)
-- While attached a RenderStepped step re-finds the blocker's model every RESOLVE seconds (a blocker the server redrew,
-- moved or stored loses or moves its tint even when no new verdict comes) and sizes the rim for the camera distance.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Grid = require(Shared:WaitForChild("Grid"))
local Footprint = require(Shared:WaitForChild("Footprint"))

local Client = script.Parent
local World = require(Client:WaitForChild("World"))

local PlaceFeedback = {}

PlaceFeedback.TUNING = {
	RIM_H = 0.3, -- studs the rim strips stand above the plate's base (reads at a grazing angle from player height)
	RIM_W = 0.45, -- strip width at player distance (studs)
	RIM_W_PER_STUD = 0.009, -- + this per stud of camera distance (Top view: about 0.9 stud at 100 studs)
	RIM_W_MAX = 1.1,
	RIM_W_SHARE = 0.3, -- never wider than this share of the shorter footprint side (the plate keeps a middle)
	RESOLVE = 0.2, -- s between re-finds of the blocker's model while blocked
	PLATE_T_FITS = 0.6, -- fits: a pale plate (lighter than grass)
	PLATE_T_BLOCKED = 0.45,
	TINT_FILL_T = 0.45,
}
local TN = PlaceFeedback.TUNING

local RIM_FITS = Color3.fromRGB(40, 235, 90) -- Neon: glows lighter than any grass, also at night
local RIM_BLOCKED = Color3.fromRGB(255, 60, 50)
local PLATE_FITS = Color3.fromRGB(235, 255, 235)
local PLATE_BLOCKED = Color3.fromRGB(240, 70, 60)
local EDGE_DARK = Color3.fromRGB(20, 40, 25) -- the plate's SelectionBox: a dark line outside the rim
local EDGE_BLOCKED = Color3.fromRGB(110, 15, 15)
local TINT_FILL = Color3.fromRGB(255, 70, 55)
local TINT_LINE = Color3.fromRGB(255, 35, 35)

local st = {
	plate = nil :: BasePart?,
	rim = {} :: { BasePart },
	tint = nil :: Highlight?,
	blocker = nil :: any,
	model = nil :: Instance?,
	words = nil :: string?,
	ok = true,
	conn = nil :: RBXScriptConnection?,
	lastResolve = 0,
	rimW = 0,
	-- QA counters
	tintsShown = 0,
	tintsCleared = 0,
	resolves = 0,
}

local function fxFolder(): Instance
	return Workspace:FindFirstChild("HAC_ClientFX") or Workspace
end

local function finite(v: any): boolean
	return type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge
end

-- rim --------------------------------------------------------------------------------------------------------------
local function dropRim()
	for _, p in st.rim do
		p:Destroy()
	end
	table.clear(st.rim)
end

local function makeRim(plate: BasePart)
	dropRim()
	for i = 1, 4 do
		local p = Instance.new("Part")
		p.Name = "HAC_GhostRim" .. i
		p.Anchored = true
		p.CanCollide = false
		p.CanQuery = false -- the pointer ray passes through to the floor
		p.CanTouch = false
		p.CastShadow = false
		p.Material = Enum.Material.Neon
		p.TopSurface = Enum.SurfaceType.Smooth
		p.BottomSurface = Enum.SurfaceType.Smooth
		-- a dark edge round each strip: the band stays crisp on pale (snowy, daylight) grass where Neon alone washes out
		local edge = Instance.new("SelectionBox")
		edge.Name = "Edge"
		edge.Adornee = p
		edge.Color3 = EDGE_DARK
		edge.LineThickness = 0.05
		edge.SurfaceTransparency = 1
		edge.Parent = p
		p.Parent = plate -- goes with the plate whatever removes it
		table.insert(st.rim, p)
	end
end

-- strips just inside the plate's edge, standing on the plate's base (plate CFrame = pose + 0.07; plate 0.12 thick)
local function layoutRim(plate: BasePart, color: Color3)
	if #st.rim ~= 4 or st.rim[1].Parent ~= plate then
		makeRim(plate)
	end
	local cam = Workspace.CurrentCamera
	local dist = if cam then (cam.CFrame.Position - plate.Position).Magnitude else 20
	local sx, sz = plate.Size.X, plate.Size.Z
	local w = math.min(TN.RIM_W + TN.RIM_W_PER_STUD * math.max(0, dist - 15), TN.RIM_W_MAX, TN.RIM_W_SHARE * math.min(sx, sz))
	w = math.max(w, 0.08)
	st.rimW = w
	local h = TN.RIM_H
	local y = -plate.Size.Y / 2 + h / 2 -- base on the plate's base (just above the floor), top 0.3 up
	local cf = plate.CFrame
	-- the strips stand INSIDE the footprint (outer edge = the footprint's edge, drawn dark by the plate's SelectionBox):
	-- the frame never reaches past what the item really reserves, so "fits flush beside the path" also LOOKS flush
	-- (an outer rim was tried first: it overlapped the path tile by its width, still W5_13)
	local specs = {
		{ Vector3.new(sx, h, w), Vector3.new(0, y, sz / 2 - w / 2) },
		{ Vector3.new(sx, h, w), Vector3.new(0, y, -sz / 2 + w / 2) },
		{ Vector3.new(w, h, sz - 2 * w), Vector3.new(sx / 2 - w / 2, y, 0) },
		{ Vector3.new(w, h, sz - 2 * w), Vector3.new(-sx / 2 + w / 2, y, 0) },
	}
	for i, s in specs do
		local p = st.rim[i]
		if p.Size ~= s[1] then
			p.Size = s[1]
		end
		p.CFrame = cf * CFrame.new(s[2])
		if p.Color ~= color then
			p.Color = color
			local edge = p:FindFirstChild("Edge")
			if edge then
				(edge :: SelectionBox).Color3 = if color == RIM_FITS then EDGE_DARK else EDGE_BLOCKED
			end
		end
		local edge: any = p:FindFirstChild("Edge")
		if edge then
			edge.LineThickness = math.clamp(w * 0.07, 0.025, 0.08)
		end
		if p.Transparency ~= 0 then
			p.Transparency = 0
		end
	end
end

local function stylePlate(plate: BasePart, ok: boolean)
	local col = if ok then PLATE_FITS else PLATE_BLOCKED
	if plate.Color ~= col then
		plate.Color = col
	end
	local t = if ok then TN.PLATE_T_FITS else TN.PLATE_T_BLOCKED
	if plate.Transparency ~= t then
		plate.Transparency = t
	end
	local box = plate:FindFirstChild("Outline")
	if box and box:IsA("SelectionBox") then
		box.Color3 = if ok then EDGE_DARK else EDGE_BLOCKED
		box.LineThickness = math.max(0.05, st.rimW * 0.15)
	end
	layoutRim(plate, if ok then RIM_FITS else RIM_BLOCKED)
end

-- blocker -----------------------------------------------------------------------------------------------------------
-- the blocker Placement stored on the ghost's verdict (W6: updateGhost sets a.blocker from PlaceCheck); nil while it fits
function PlaceFeedback.blockerOf(a: any): any
	if type(a) ~= "table" or a.valid == true or type(a.blocker) ~= "table" then
		return nil
	end
	return a.blocker
end

local function placement(): any
	local m = Client:FindFirstChild("Placement")
	if not m then
		return nil
	end
	local ok, mod = pcall(require, m)
	return if ok then mod else nil
end

function PlaceFeedback.modelOf(blocker: any): Instance?
	if type(blocker) ~= "table" then
		return nil
	end
	local plot = World.ownPlot()
	if not plot then
		return nil
	end
	if blocker.kind == "road" then
		local f = plot:FindFirstChild("Roads")
		return if f and finite(blocker.x) and finite(blocker.z) then f:FindFirstChild(Grid.key(blocker.x, blocker.z)) else nil
	end
	local it = blocker.item
	if type(it) ~= "table" then
		return nil
	end
	local cx, cz, rot = it.cx, it.cz, it.rot
	if not (finite(cx) and finite(cz)) then
		cx, cz, rot = Footprint.pose(it)
	end
	local P = placement()
	if P and type(P.findModelAt) == "function" and finite(cx) and finite(cz) then
		local ok, m = pcall(P.findModelAt, cx, cz, it.id, rot)
		if ok and typeof(m) == "Instance" then
			return m
		end
	end
	return nil
end

local function blockerKey(b: any): string
	if type(b) ~= "table" then
		return ""
	end
	if b.kind == "road" then
		return "road:" .. tostring(b.x) .. "," .. tostring(b.z)
	end
	local it = b.item
	return tostring(b.kind) .. ":" .. tostring(it and it.id) .. "@" .. tostring(it and it.cx) .. "," .. tostring(it and it.cz)
end

local function dropTint()
	if st.tint then
		st.tint:Destroy()
		st.tint = nil
		st.tintsCleared += 1
	end
	st.model = nil
end

-- the tint follows st.blocker's model (nil model = no tint)
local function applyTint()
	local m = if st.blocker then PlaceFeedback.modelOf(st.blocker) else nil
	if m and not m:IsDescendantOf(Workspace) then
		m = nil
	end
	if m == nil then
		dropTint()
		return
	end
	if st.tint and st.tint.Parent and st.tint.Adornee == m then
		st.model = m
		return
	end
	if not st.tint or not st.tint.Parent then
		local h = Instance.new("Highlight")
		h.Name = "HAC_BlockerTint"
		h.DepthMode = Enum.HighlightDepthMode.Occluded
		h.FillColor = TINT_FILL
		h.FillTransparency = TN.TINT_FILL_T
		h.OutlineColor = TINT_LINE
		h.OutlineTransparency = 0
		h.Parent = fxFolder()
		st.tint = h
		st.tintsShown += 1
	end
	(st.tint :: Highlight).Adornee = m
	st.model = m
end

local function step()
	local plate = st.plate
	if not (plate and plate.Parent) then
		PlaceFeedback.clear()
		return
	end
	layoutRim(plate, if st.ok then RIM_FITS else RIM_BLOCKED)
	local now = os.clock()
	if st.blocker and now - st.lastResolve >= TN.RESOLVE then
		st.lastResolve = now
		st.resolves += 1
		applyTint()
	elseif st.tint and (st.model == nil or not st.model:IsDescendantOf(Workspace)) then
		dropTint()
	end
end

-- API ---------------------------------------------------------------------------------------------------------------
function PlaceFeedback.update(a: any, plate: BasePart?)
	if type(a) ~= "table" or not (plate and plate.Parent) then
		PlaceFeedback.clear()
		return
	end
	if st.plate ~= plate then
		dropTint()
		st.blocker = nil
		st.plate = plate
	end
	st.ok = a.valid == true
	stylePlate(plate, st.ok)
	local b = PlaceFeedback.blockerOf(a)
	if blockerKey(b) ~= blockerKey(st.blocker) then
		st.blocker = b
		st.lastResolve = os.clock()
		applyTint()
	elseif b then
		st.blocker = b -- same thing in the way; the newest entry
		if not (st.model and st.model:IsDescendantOf(Workspace)) then
			applyTint()
		end
	end
	if not b then
		dropTint()
	end
	if not st.conn then
		st.conn = RunService.RenderStepped:Connect(step)
	end
	st.words = if a.valid == true then nil else a.reason -- QA readout: the card's words (Placement's, W6)
end

function PlaceFeedback.clear()
	if st.conn then
		st.conn:Disconnect()
		st.conn = nil
	end
	dropTint()
	dropRim()
	st.blocker = nil
	st.plate = nil
	st.words = nil
	st.ok = true
end

-- M15 FX1: the model (or road cell part) that carries the tint now, nil when nothing is tinted. Placement's card
-- keeps this item's screen box clear, the way it keeps the ghost clear (W5's open item 1).
function PlaceFeedback.tinted(): Instance?
	local m = st.model
	return if m and st.tint ~= nil and m:IsDescendantOf(Workspace) then m else nil
end

-- M15 FX3 (Q7b S3): the SELECTED item's outline. ONE Highlight ("HAC_SelectOutline") in HAC_ClientFX, the pattern of
-- the blocker tint above: only its Adornee points at the item, so nothing of the item is recoloured and a redraw, a turn
-- or a Store cannot strand it. AlwaysOnTop with a bright outline and a faint fill: it reads on grass, at night, small
-- and far, and where the avatar or a nearer house stands in front of it. It never meets the blocker tint (a selection
-- and a ghost are never out together: begin closes the selection). `resolve` returns the item's model now (the model
-- swaps on a turn in place); it is asked every RESOLVE s. PlaceFeedback.select(nil) drops it (Placement calls it on
-- every way out of a selection: closeSelectBar).
local SELECT_LINE = Color3.fromRGB(255, 226, 60)
local SELECT_FILL = Color3.fromRGB(255, 214, 70)
local SELECT_FILL_T = 0.7 -- a warm wash over the whole item (the outline alone is one thin line far away)
local sel = { hl = nil :: Highlight?, resolve = nil :: any, conn = nil :: RBXScriptConnection?, at = 0, shown = 0, cleared = 0 }

local function selApply()
	local m = nil
	if sel.resolve then
		local ok, r = pcall(sel.resolve)
		m = if ok and typeof(r) == "Instance" and r:IsDescendantOf(Workspace) then r else nil
	end
	if not m then
		if sel.hl then
			sel.hl.Adornee = nil
		end
		return
	end
	if not (sel.hl and sel.hl.Parent) then
		local h = Instance.new("Highlight")
		h.Name = "HAC_SelectOutline"
		h.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
		h.FillColor = SELECT_FILL
		h.FillTransparency = SELECT_FILL_T
		h.OutlineColor = SELECT_LINE
		h.OutlineTransparency = 0
		h.Parent = fxFolder()
		sel.hl = h
		sel.shown += 1
	end
	if (sel.hl :: Highlight).Adornee ~= m then
		(sel.hl :: Highlight).Adornee = m
	end
end

function PlaceFeedback.select(resolve: (() -> Instance?)?)
	if sel.conn then
		sel.conn:Disconnect()
		sel.conn = nil
	end
	sel.resolve = resolve
	if not resolve then
		if sel.hl then
			sel.hl:Destroy()
			sel.hl = nil
			sel.cleared += 1
		end
		return
	end
	sel.at = os.clock()
	selApply()
	sel.conn = RunService.RenderStepped:Connect(function()
		if os.clock() - sel.at >= TN.RESOLVE then
			sel.at = os.clock()
			selApply()
		end
	end)
end

function PlaceFeedback.selectInfo(): any
	local n = 0
	for _, d in fxFolder():GetChildren() do
		if d.Name == "HAC_SelectOutline" then
			n += 1
		end
	end
	return { outlines = n, adornee = if sel.hl and sel.hl.Adornee then sel.hl.Adornee:GetFullName() else false,
		on = sel.resolve ~= nil, shown = sel.shown, cleared = sel.cleared }
end

local function pathOf(i: Instance?): any
	return if i then i:GetFullName() else false
end

function PlaceFeedback.info(): any
	local tints = 0
	for _, d in fxFolder():GetChildren() do
		if d.Name == "HAC_BlockerTint" then
			tints += 1
		end
	end
	local b = st.blocker
	return {
		attached = st.plate ~= nil and st.plate.Parent ~= nil,
		ok = st.ok,
		words = st.words or false,
		blocker = if type(b) == "table" then { kind = b.kind, id = b.item and b.item.id or false, cx = b.item and b.item.cx or false,
			cz = b.item and b.item.cz or false, x = b.x or false, z = b.z or false } else false,
		tinted = pathOf(st.model),
		tintAdornee = pathOf(st.tint and st.tint.Adornee),
		tintsInFx = tints,
		rim = #st.rim,
		rimW = st.rimW,
		rimColor = if st.rim[1] then st.rim[1].Color:ToHex() else false,
		plateColor = if st.plate then st.plate.Color:ToHex() else false,
		stepping = st.conn ~= nil,
		tintsShown = st.tintsShown,
		tintsCleared = st.tintsCleared,
		resolves = st.resolves,
	}
end

return PlaceFeedback
