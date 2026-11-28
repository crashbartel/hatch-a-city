--!strict
-- Plot assignment and rendering. The server only parents/removes models and sets attributes;
-- clients draw egg stages, star stages, Likes bubbles and motion from those attributes.
-- Rendering is incremental: models are matched by "<id>@cx,cz" (exact pose centre, free-build pass); a Move reuses
-- the same model (re-pivoted), unmatched ones are destroyed, new ones cloned, the rest only get their attributes
-- refreshed. Every item model is pivoted at Grid.poseCFrame(plot origin, Footprint pose) and carries PoseCx / PoseCz /
-- PoseRot (exact pose) plus the old CellX / CellZ / Rot (legacy fields), Key, BuildingId or DecorId, Index, Stars.
-- No effect is ever triggered here (SignatureAt is only set by markSignature on a real first placement).
-- Land (themes pass, docs/LAND_NOTES.md): every plot carries its expansion ground under `Land` (BuildWorld: folders
-- Level2..LevelN of `Strip*` + `Tile` parts, each part with OpenColor / LockedColor attributes). The server shows the
-- owner's unlocked levels as normal ground and the rest dimmed, for every player, and sets the plot attribute
-- `LandLevel`. Items on extra / negative cells use the same cellCFrame maths (Grid.cellToLocal is linear).
-- Grid mode (docs/GRID_NOTES.md): cell size, porch and art scale come from Config.GRID_MODE through Grid. Every
-- building / decor model goes through PlotService.prepareModel (face the porch + Grid.fitModel: the mode's render-time
-- art scale) exactly once when it is cloned; the client ghost calls the same Grid.fitModel.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local SharedFolder = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared")
local Grid = require(SharedFolder:WaitForChild("Grid")) :: any
-- building height bands (maxHeight) for the art fit; optional so a missing catalogue never stops rendering
local Buildings: any = nil
do
	local m = SharedFolder:FindFirstChild("Buildings")
	if m then
		local ok, mod = pcall(require, m)
		Buildings = if ok and type(mod) == "table" then mod else nil
	end
end

local PlotService = {}
local RoadView = require(script.Parent.RoadView) :: any -- M13P2 B53: player roads (server-drawn like decor)

local plotOf: { [Player]: Model } = {}

local function world(): Instance
	return Workspace:WaitForChild("HAC_World")
end

local function assets(kind: string): Instance?
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local a = hac and hac:FindFirstChild("Assets")
	return a and a:FindFirstChild(kind)
end

local function placeholder(id: string, isDecor: boolean): Model
	local m = Instance.new("Model")
	local p = Instance.new("Part")
	p.Name = "Root"
	p.Anchored = true
	p.Size = if isDecor then Vector3.new(3, 1, 3) else Vector3.new(6, 5, 6)
	p.Color = if isDecor then Color3.fromRGB(150, 200, 120) else Color3.fromRGB(240, 200, 150)
	p.Parent = m
	m.PrimaryPart = p
	local gui = Instance.new("BillboardGui")
	gui.Size = UDim2.fromOffset(160, 30)
	gui.StudsOffset = Vector3.new(0, 4, 0)
	gui.AlwaysOnTop = false
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(1, 1)
	label.BackgroundTransparency = 1
	label.TextScaled = true
	-- RV2 F1: a player never sees a raw id: the catalogue name when there is one (art not imported yet)
	local def = Buildings and type(Buildings.byId) == "table" and Buildings.byId[id]
	label.Text = if type(def) == "table" and type(def.name) == "string" then def.name else (if isDecor then "Decoration" else "Building")
	label.Parent = gui
	gui.Parent = p
	m:SetAttribute("Placeholder", true)
	return m
end

-- Blender art (Placeholder = false) is modelled front = -Z; the placeholders, the porch, the spawn and the Build
-- view all look at a building's +Z side. Turn the art's pivot half a turn so Rot 0 shows its front to the porch
-- (same as the placeholders). The client ghost does the same.
function PlotService.facePorch(m: Model)
	if m:GetAttribute("Placeholder") == false and m.PrimaryPart then
		m.PrimaryPart.PivotOffset = CFrame.Angles(0, math.pi, 0)
	end
end

-- THE render hook: every building / decor model placed on a plot passes through here once, right after it is cloned
-- and before it is pivoted to its cell. Faces the porch, then applies the grid mode's art scale (Grid.fitModel: A fits
-- the art to its cell, B scales by 0.75, LEGACY leaves it). Sets attribute RenderScale. Returns the factor.
-- Client ghost (worker 9) equivalent, after its own facePorch turn:
--   Grid.fitModel(ghost, if a.kind == "building" then "building" else "decor", (Buildings.byId[a.id] or {} :: any).maxHeight)
function PlotService.prepareModel(m: Model, id: string, isDecor: boolean): number
	PlotService.facePorch(m)
	local b = if not isDecor and Buildings and Buildings.byId then Buildings.byId[id] else nil
	-- M15 A2 (W2): the id goes along so the decoration scale (Grid.decorFactor) never depends on the model's name
	local ok, f = pcall(Grid.fitModel, m, if isDecor then "decor" else "building", b and b.maxHeight, if isDecor then id else nil)
	if not ok then
		warn(`[HAC] PlotService.prepareModel {id}: {f}`)
		return 1
	end
	return f
end

-- M15 A2 (W2), Studio only: setting ReplicatedStorage.HAC's number attribute `DecorScale` (Grid.decorScaleOverride)
-- redraws every placed decoration at the new factor in place (Grid.refitDecor), so the lead can compare 0.45 / 0.5 /
-- 0.55 / 0.65 without a sync. New models and the client ghost read the same attribute. Shipped: Config only.
do
	local RunService = game:GetService("RunService")
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	if hac and RunService:IsStudio() and RunService:IsServer() then
		hac:GetAttributeChangedSignal("DecorScale"):Connect(function()
			for _, plot in plotOf do
				local folder = plot:FindFirstChild("Decor")
				for _, m in (if folder then folder:GetChildren() else {}) do
					if m:IsA("Model") then
						pcall(Grid.refitDecor, m)
					end
				end
			end
		end)
	end
end

local function makeModel(id: string, isDecor: boolean): Model
	local folder = assets(if isDecor then "Decor" else "Buildings")
	local src = folder and folder:FindFirstChild(id)
	local m: Model
	if src and src:IsA("Model") then
		m = src:Clone()
	else
		m = placeholder(id, isDecor)
	end
	m.Name = id
	PlotService.prepareModel(m, id, isDecor)
	return m
end

-- Valid for every integer cell, not only 0..7: Grid.cellToLocal is linear (8-stud cells: cell (0,-1) -> (-28, 0, -36),
-- (-1,-7) -> (-36, 0, -84), (8, 0) -> (36, 0, -28); 6-stud cells: (0,-1) -> (-21, 0, -27)), so items on bought land
-- sit on the Land strips, on rotated plots too. Origin = the Floor's top centre (Grid's plot-local space).
local function plotOrigin(plot: Model): CFrame
	local floor = plot:FindFirstChild("Floor") :: any
	return floor.CFrame * CFrame.new(0, floor.Size.Y / 2, 0)
end

local function cellCFrame(plot: Model, x: number, z: number, r: number): CFrame
	return plotOrigin(plot) * CFrame.new(Grid.cellToLocal(x, z)) * CFrame.Angles(0, r * math.pi / 2, 0)
end

-- Free-build pass (worker 08): THE item pivot. A pose (cx, cz, rot) from Footprint.pose(item) -> world CFrame
-- (Grid.poseCFrame: plot-relative, so identical in every slot; a legacy item gives exactly cellCFrame(x, z, r)).
local function poseCFrame(plot: Model, cx: number, cz: number, rot: number): CFrame
	return Grid.poseCFrame(plotOrigin(plot), cx, cz, rot)
end

PlotService.cellCFrame = cellCFrame
PlotService.poseCFrame = poseCFrame
PlotService.plotOrigin = plotOrigin

-- land ------------------------------------------------------------------------------------------------------------
local function landLevelOf(state: any): number
	local land = if type(state) == "table" then state.land else nil
	local lv = if type(land) == "table" then land.level else nil
	if type(lv) ~= "number" or lv ~= lv or lv < 1 then
		return 1
	end
	return math.floor(lv)
end

-- Level shown on a plot (attribute LandLevel; 1 when unset).
function PlotService.landLevel(plot: Instance): number
	local lv = plot:GetAttribute("LandLevel")
	return if type(lv) == "number" and lv >= 1 then lv else 1
end

-- Shows land levels 2..`level` as normal ground and the rest as dimmed "locked" ground (server-side: every player
-- sees it), and sets `LandLevel`. Colours come from each part's OpenColor / LockedColor attributes (BuildWorld), so
-- the look is data, not code. Level folders also get `Unlocked` (boolean) for clients (LandView, QA).
-- Cheap to call on every render: only changed properties are written.
function PlotService.applyLand(plot: Model, level: number)
	local lv = if type(level) == "number" and level >= 1 then math.floor(level) else 1
	if plot:GetAttribute("LandLevel") ~= lv then
		plot:SetAttribute("LandLevel", lv)
	end
	local land = plot:FindFirstChild("Land")
	if not land then
		return
	end
	for _, f in land:GetChildren() do
		local n = f:GetAttribute("Level")
		if type(n) == "number" then
			local open = n <= lv
			if f:GetAttribute("Unlocked") ~= open then
				f:SetAttribute("Unlocked", open)
			end
			for _, p in f:GetDescendants() do
				if p:IsA("BasePart") then
					local c = p:GetAttribute(if open then "OpenColor" else "LockedColor")
					if typeof(c) == "Color3" and p.Color ~= c then
						p.Color = c
					end
				end
			end
		end
	end
end

-- Pose of a saved entry (the Footprint.pose rule, inlined so PlotService needs no extra module): cx or x + 0.5,
-- cz or z + 0.5, rot or r * 90. nil when unusable (such an entry is not drawn; Rules.migrate repairs it).
local function poseOf(e: any): (number?, number?, number?)
	local function num(v: any): number?
		return if type(v) == "number" and v == v and math.abs(v) < 1e6 then v else nil
	end
	local x, z = num(e.x), num(e.z)
	local cx = num(e.cx) or (x and x + 0.5)
	local cz = num(e.cz) or (z and z + 0.5)
	local rot: number? = num(e.rot)
	if rot == nil then
		rot = if e.r == nil then 0 else (num(e.r) and (e.r :: number) * 90)
	end
	return cx, cz, rot
end
PlotService.poseOf = poseOf

-- Model identity = id + EXACT pose centre ("<id>@cx,cz", lattice values), never the floor cell: two free items whose
-- centres share a floor cell can never collide. (Old keys were "<id>@x,z"; a server restart rebuilds every model.)
local function key(id: string, cx: number, cz: number): string
	return `{id}@{Grid.poseKey(cx, cz)}`
end
PlotService.modelKey = key

local warnedBad: { [string]: boolean } = {}

-- entries: array of saved items {id, x, z, r, cx?, cz?, rot?}; setAttrs(model, entry, index) adds the kind's own
-- attributes. sync itself sets Key, PoseCx / PoseCz / PoseRot (exact pose: what clients key on) and the old CellX /
-- CellZ / Rot (legacy fields, kept for old readers), and pivots every model at Grid.poseCFrame of its pose.
-- Incremental: an exact match (same id + centre) keeps its model (re-pivoted only if the turn changed); then every
-- entry still without a model REUSES a leftover model of the same id (a Move: same model, new pivot, no destroy /
-- clone, so clients see no ChildAdded and replay nothing); only what is still left is cloned / destroyed.
local function sync(plot: Model, folder: Instance, entries: { any }, isDecor: boolean, setAttrs: (Model, any, number) -> ())
	local existing: { [string]: Model } = {}
	for _, m in folder:GetChildren() do
		if m:IsA("Model") then
			local k = m:GetAttribute("Key")
			if type(k) == "string" and not existing[k] then
				existing[k] = m
			else
				m:Destroy()
			end
		else
			m:Destroy()
		end
	end
	local function place(m: Model, e: any, k: string, cx: number, cz: number, rot: number)
		if m:GetAttribute("PoseCx") ~= cx or m:GetAttribute("PoseCz") ~= cz or m:GetAttribute("PoseRot") ~= rot then
			m:PivotTo(poseCFrame(plot, cx, cz, rot))
		end
		m:SetAttribute("Key", k)
		m:SetAttribute("PoseCx", cx)
		m:SetAttribute("PoseCz", cz)
		m:SetAttribute("PoseRot", rot)
		m:SetAttribute("CellX", e.x)
		m:SetAttribute("CellZ", e.z)
		m:SetAttribute("Rot", e.r or 0)
	end
	-- pass 1: exact matches
	local pending: { { any } } = {}
	for i, e in entries do
		local cx, cz, rot = poseOf(e)
		if type(e.id) ~= "string" or cx == nil or cz == nil or rot == nil then
			local w = `{tostring(e.id)}@{tostring(e.x)},{tostring(e.z)}`
			if not warnedBad[w] then
				warnedBad[w] = true
				warn(`[HAC] PlotService: unusable pose, not drawn: {w}`)
			end
			continue
		end
		local k = key(e.id, cx :: number, cz :: number)
		local m = existing[k]
		if m then
			existing[k] = nil
			place(m, e, k, cx :: number, cz :: number, rot :: number)
			setAttrs(m, e, i)
		else
			table.insert(pending, { i, e, k, cx, cz, rot })
		end
	end
	-- leftovers by id (several of one id: the nearest old pose first, so a Move keeps its own model)
	local spare: { [string]: { Model } } = {}
	for _, m in existing do
		local id = m.Name
		spare[id] = spare[id] or {}
		table.insert(spare[id], m)
	end
	-- pass 2: reuse (Move) or clone
	for _, p in pending do
		local i, e, k, cx, cz, rot = p[1], p[2], p[3], p[4], p[5], p[6]
		local list = spare[e.id]
		local m: Model? = nil
		if list and #list > 0 then
			local best, bestD = 1, math.huge
			for j, cand in list do
				local ox, oz = cand:GetAttribute("PoseCx"), cand:GetAttribute("PoseCz")
				local d = if type(ox) == "number" and type(oz) == "number" then (ox - cx) ^ 2 + (oz - cz) ^ 2 else math.huge
				if d < bestD then
					best, bestD = j, d
				end
			end
			m = table.remove(list, best)
			existing[(m :: Model):GetAttribute("Key")] = nil
		end
		if m == nil then
			local fresh = makeModel(e.id, isDecor)
			place(fresh, e, k, cx, cz, rot)
			fresh.Parent = folder
			m = fresh
		else
			place(m :: Model, e, k, cx, cz, rot)
		end
		setAttrs(m :: Model, e, i)
	end
	for _, m in existing do
		m:Destroy()
	end
end

function PlotService.getPlot(player: Player): Model?
	return plotOf[player]
end

-- The contract's plot number (attribute PlotNumber, 1..6); falls back to the digits in "PlotN".
function PlotService.plotNumber(plot: Instance): number
	local n = plot:GetAttribute("PlotNumber")
	if type(n) == "number" then
		return n
	end
	return tonumber(string.match(plot.Name, "%d+")) or math.huge
end

-- player plots (Workspace.HAC_World.Plots), ordered by PlotNumber
function PlotService.plots(): { Model }
	local list = {}
	for _, plot in world():WaitForChild("Plots"):GetChildren() do
		if plot:IsA("Model") then
			table.insert(list, plot)
		end
	end
	table.sort(list, function(a, b)
		return PlotService.plotNumber(a) < PlotService.plotNumber(b)
	end)
	return list
end

function PlotService.plotByNumber(n: number): Model?
	for _, plot in PlotService.plots() do
		if PlotService.plotNumber(plot) == n then
			return plot
		end
	end
	return nil
end

-- Assignment = the first free plot by PlotNumber. Saves hold plot-local cells only (no plot number), so whichever slot a
-- returning player gets renders the same city (docs/PLOTS_NOTES.md).
function PlotService.assign(player: Player): Model?
	if plotOf[player] then
		return plotOf[player]
	end
	for _, plot in PlotService.plots() do
		if (plot:GetAttribute("OwnerUserId") or 0) == 0 then
			plot:SetAttribute("OwnerUserId", player.UserId)
			plotOf[player] = plot
			return plot
		end
	end
	warn(`[HAC] no free plot for {player.UserId}`)
	return nil
end

local function resetCradles(plot: Model)
	local cradles = plot:FindFirstChild("Cradles")
	if not cradles then
		return
	end
	for i = 1, 5 do -- M10: was 3; a released plot kept cradles 4 and 5 unlocked
		local c = cradles:FindFirstChild("Cradle" .. i)
		if c then
			c:SetAttribute("Unlocked", i <= 2)
			c:SetAttribute("EggUid", "")
			c:SetAttribute("EggType", "")
			c:SetAttribute("Family", "")
			c:SetAttribute("StartedAt", 0)
			c:SetAttribute("ReadyAt", 0)
		end
	end
end

function PlotService.release(player: Player)
	local plot = plotOf[player]
	plotOf[player] = nil
	if not plot then
		return
	end
	for _, f in { "Items", "Decor" } do
		local folder = plot:FindFirstChild(f)
		if folder then
			folder:ClearAllChildren()
		end
	end
	resetCradles(plot)
	RoadView.clear(plot) -- M13P2 B53
	local sign = plot:FindFirstChild("Sign")
	if sign then
		sign:SetAttribute("MapleLane", false)
	end
	PlotService.applyLand(plot, 1) -- the next owner starts from their own level
	plot:SetAttribute("OwnerUserId", 0)
end

-- state = Rules.publicState(profile, now)
function PlotService.render(player: Player, state: any)
	local plot = plotOf[player]
	if not plot then
		return
	end
	local stars = state.joy and state.joy.stars or {}
	-- land first, so a building on a newly unlocked cell never stands on dimmed ground (state.land from Rules'
	-- PublicState: {level, bounds, next}; missing = level 1)
	PlotService.applyLand(plot, landLevelOf(state))
	-- M13P2 B53: roads (state.plot.roads; nil = none), redrawn only when the string or the land level changes
	RoadView.draw(plot, if type(state.plot) == "table" then state.plot.roads else nil, state.land and state.land.bounds, landLevelOf(state))
	local items = plot:FindFirstChild("Items")
	if items then
		sync(plot, items, state.items, false, function(m, e, i)
			m:SetAttribute("BuildingId", e.id)
			m:SetAttribute("Index", i)
			m:SetAttribute("Stars", stars[i] or 0)
		end)
	end
	local decor = plot:FindFirstChild("Decor")
	if decor then
		sync(plot, decor, state.decor, true, function(m, e, _i)
			m:SetAttribute("DecorId", e.id)
		end)
	end
	local cradles = plot:FindFirstChild("Cradles")
	if cradles then
		for i = 1, 5 do -- Config.CRADLES_MAX (porch has Cradle1..Cradle5; missing models are skipped)
			local c = cradles:FindFirstChild("Cradle" .. i)
			if c then
				local s = state.cradles.slots[i]
				c:SetAttribute("Unlocked", i <= state.cradles.unlocked)
				-- M10: EggType / Family before EggUid. The client renders the egg on the EggUid change, and with the old
				-- order it saw an empty EggType and drew the generic egg (no shell pieces, no CrackGlow) for loaded eggs.
				c:SetAttribute("EggType", if s then s.eggType else "")
				c:SetAttribute("Family", if s then (s.family or "") else "")
				c:SetAttribute("EggUid", if s then s.eggUid else "")
				c:SetAttribute("StartedAt", if s then s.startedAt else 0)
				c:SetAttribute("ReadyAt", if s then s.readyAt else 0)
			end
		end
	end
	local sign = plot:FindFirstChild("Sign")
	if sign then
		sign:SetAttribute("MapleLane", state.goals.mapleLane == true)
	end
end

-- Signature observers (docs/SIGNATURES.md section 7): stamp the freshly rendered item model of a first placement so
-- nearby clients (not the owner) can play the cheap version. Old stamps are ignored by clients (<= 3 s).
-- Free-build pass: pass the event's exact pose (ev.cx, ev.cz) when it has one; without it the cell (x, z) is used
-- (preferring the model whose pose is that cell's centre, then any model in that floor cell: the old behaviour).
function PlotService.markSignature(player: Player, id: string, x: number, z: number, cx: number?, cz: number?)
	local plot = plotOf[player]
	local items = plot and plot:FindFirstChild("Items")
	if not items then
		return
	end
	local px, pz = cx, cz
	if type(px) ~= "number" or type(pz) ~= "number" then
		px, pz = (tonumber(x) or 0) + 0.5, (tonumber(z) or 0) + 0.5
	end
	local fallback: Model? = nil
	for _, m in items:GetChildren() do
		if m:IsA("Model") and m:GetAttribute("BuildingId") == id then
			if m:GetAttribute("PoseCx") == px and m:GetAttribute("PoseCz") == pz then
				m:SetAttribute("SignatureAt", workspace:GetServerTimeNow())
				return
			elseif fallback == nil and cx == nil and m:GetAttribute("CellX") == x and m:GetAttribute("CellZ") == z then
				fallback = m
			end
		end
	end
	if fallback then
		fallback:SetAttribute("SignatureAt", workspace:GetServerTimeNow())
	end
end

-- The porch landing point of a plot: Grid.ARRIVAL = half a cradle-gap to the side (between Cradles 1 and 2), one stud
-- inside the porch's street edge (M12 B30: mode A (-10.5, z 41)), facing into the plot (the Floor's -Z; the far row's
-- Floor is turned 180 degrees). M14 T1: read from the Floor and Grid, not from the place's Spawn part, so it follows
-- Grid when the layout changes; 3.6 above the Floor top = exactly the old Spawn * (4.5, 3, 5) height. WallsSpec proves
-- it clear of the nests and of every wall piece at every land level.
PlotService.LANDING_LIFT = 3.6
function PlotService.landingCFrame(plot: Instance?): CFrame?
	local floor = plot and plot:FindFirstChild("Floor")
	if not (floor and floor:IsA("BasePart")) then
		return nil
	end
	local a = Grid.ARRIVAL
	return floor.CFrame * CFrame.new(a.X, floor.Size.Y / 2 + PlotService.LANDING_LIFT, a.Z)
end

local function alive(player: Player, character: Model?): boolean
	local hum = character and character:FindFirstChildOfClass("Humanoid")
	return character ~= nil and character == player.Character and character.Parent ~= nil and hum ~= nil and hum.Health > 0
		and character:FindFirstChild("HumanoidRootPart") ~= nil
end

-- Moves the character to a plot's landing point (own plot or someone else's). Returns true if moved. A missing, dead
-- or replaced character is never moved (the respawn puts the new one on the own plot). Asks streaming for the spot
-- first, as moveToPlace does (no-op when StreamingEnabled is off; never blocks longer than ~2 s).
function PlotService.moveToPlot(player: Player, plot: Instance?): boolean
	local character = player.Character
	local target = PlotService.landingCFrame(plot)
	if not (target and alive(player, character)) then
		return false
	end
	pcall(function()
		player:RequestStreamAroundAsync(target.Position, 2)
	end)
	if not alive(player, character) then
		return false
	end
	(character :: Model):PivotTo(target)
	return true
end

function PlotService.moveToSpawn(player: Player)
	PlotService.moveToPlot(player, plotOf[player])
end

-- Public places that are not plots (economy pass, docs/WORLD_SOCIAL.md): "shop" = the egg shop's plaza in front of the
-- counter (HAC_World.Shop.ShopSpawn), "plaza" = the leaderboard plaza facing the boards (HAC_World.Plaza.PlazaSpawn).
-- Anyone may go there; it is never a plot visit (build controls stay off simply because the player is not on their plot).
local PLACES: { [string]: { container: string, spawn: string } } = {
	shop = { container = "Shop", spawn = "ShopSpawn" },
	plaza = { container = "Plaza", spawn = "PlazaSpawn" },
	santa = { container = "Street", spawn = "SantaSpawn" }, -- M11 (B11): in front of Santa, facing him (HAC_World.Street.Santa)
}
PlotService.PLACES = PLACES

function PlotService.placeSpawn(place: string): BasePart?
	local def = PLACES[place]
	local root = Workspace:FindFirstChild("HAC_World")
	local container = def and root and root:FindFirstChild(def.container)
	local sp = container and container:FindFirstChild(def.spawn, true)
	return if sp and sp:IsA("BasePart") then sp else nil
end

-- Moves the character onto a public place's spawn, facing what is there (the counter / the boards). Returns true if
-- moved. Asks streaming for the spot first (no-op when StreamingEnabled is off; never blocks longer than ~2 s).
function PlotService.moveToPlace(player: Player, place: string): boolean
	local character = player.Character
	local sp = PlotService.placeSpawn(place)
	if not (character and sp) then
		return false
	end
	local target = sp.CFrame * CFrame.new(0, 3, 0)
	pcall(function()
		player:RequestStreamAroundAsync(target.Position, 2)
	end)
	if not character.Parent then
		return false
	end
	character:PivotTo(target)
	return true
end

-- Renders a fixed layout {items, decor} onto a plot that no player owns (same incremental sync and attributes as a
-- player's plot). Used in Studio only for QA busy-server fills (Game.debug.fillPlot).
-- layout.landLevel (optional, default 1) sets the plot's land level the same way render does.
function PlotService.renderLayout(plot: Model, layout: any, Joy: any)
	PlotService.applyLand(plot, if type(layout.landLevel) == "number" then layout.landLevel else 1)
	local stars = Joy.compute(layout.items).stars
	local items, decor = plot:FindFirstChild("Items"), plot:FindFirstChild("Decor")
	if items then
		sync(plot, items, layout.items, false, function(m, e, i)
			m:SetAttribute("BuildingId", e.id)
			m:SetAttribute("Index", i)
			m:SetAttribute("Stars", stars[i] or 0)
		end)
	end
	if decor then
		sync(plot, decor, layout.decor or {}, true, function(m, e, _i)
			m:SetAttribute("DecorId", e.id)
		end)
	end
end

-- Plots a QA fill may use: free (OwnerUserId 0) or already QA-filled (OwnerUserId <= QA_OWNER_BASE).
PlotService.QA_OWNER_BASE = -1000

-- Studio-only QA helpers (Game.debug.fillPlot / clearPlot re-check IsStudio). A filled plot gets a SIMULATED owner
-- id (QA_OWNER_BASE - n: never a real user, never a Local Server id -1..-8) so no joining player is assigned it meanwhile.
function PlotService.qaPlot(name: string): Model?
	local plots = world():FindFirstChild("Plots")
	local plot = plots and plots:FindFirstChild(name)
	if not (plot and plot:IsA("Model")) then
		return nil
	end
	local owner = plot:GetAttribute("OwnerUserId") or 0
	if type(owner) ~= "number" or (owner ~= 0 and owner > PlotService.QA_OWNER_BASE) then
		return nil -- a real player owns it
	end
	return plot
end

function PlotService.clearQaPlot(plot: Model)
	for _, f in { "Items", "Decor" } do
		local folder = plot:FindFirstChild(f)
		if folder then
			folder:ClearAllChildren()
		end
	end
	resetCradles(plot)
	RoadView.clear(plot) -- M13P2 B53
	PlotService.applyLand(plot, 1)
	plot:SetAttribute("OwnerUserId", 0)
end

-- Studio-only (Game.debug.assignPlot re-checks IsStudio): move the player's ownership to `plot`. The old plot is
-- released (emptied, cradles reset, owner 0) and the new one claimed; Game then re-renders the saved city there.
-- Refused if another player (or a QA fill) owns `plot`.
function PlotService.moveOwnership(player: Player, plot: Model): (boolean, string?)
	if plotOf[player] == plot then
		return true
	end
	local owner = plot:GetAttribute("OwnerUserId") or 0
	if owner ~= 0 then
		return false, "plot_taken"
	end
	PlotService.release(player)
	plot:SetAttribute("OwnerUserId", player.UserId)
	plotOf[player] = plot
	return true
end

-- moves the character now (if spawned) and on every respawn while the player owns a plot
function PlotService.bindSpawn(player: Player)
	player.CharacterAdded:Connect(function(character)
		character:WaitForChild("HumanoidRootPart", 5)
		task.wait()
		PlotService.moveToSpawn(player) -- moveToPlot skips a character that was replaced or died meanwhile
	end)
	task.spawn(PlotService.moveToSpawn, player) -- the streaming request may yield; the join (push) does not wait for it
end

return PlotService
