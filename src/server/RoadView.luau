--!strict
-- M13P2 B53: draws a plot's player roads (contract P10) from Parts, server-side like placed decor (PlotService), so
-- every client sees every plot's roads. Folder `Roads` under the plot, one Model per road cell named Grid.key(x, z)
-- with the attributes CellX / CellZ / Piece / Turn (/ Fill, M14 R2). Plot-relative (Grid.cellToLocal from the Floor's top centre), so a
-- rotated slot draws the same city. NOT the shared street (RoadLanes.luau / BuildStreet.luau).
-- Plot attributes (kept for readers, M14 R1): `Roads` = the drawn string ("" = none), `RoadsDrawn` = "<roads>@<level>"
-- (the last input drawn; a draw with the same input does nothing).
-- M14 R1 (contract M14_PART2 4.3): the look comes from Shared.RoadShape (the client's drag preview builds the same
-- parts), and a change redraws ONLY the cells whose piece / turn changed: each cell's signature is compared with the
-- Model already drawn; changed cells are rebuilt, cells that are gone removed, new cells added. M14 R2: the signature
-- is piece + turn + fill (Roads.shapeFill; attribute `Fill`): the corner squares depend on the diagonal cells, so one
-- laid or erased cell rebuilds at most 9 cells (lead's ruling after Q3). A land-level change (no shape change: the
-- land edge is closed) only rewrites the attributes.
-- Every part: Anchored, CanCollide / CanQuery / CanTouch false (avatars walk on the floor, the Build view's pointer ray
-- and placement rays pass through to the Floor), CastShadow false. Names are never Floor / Tile / Strip<n>, so the
-- client's snow tint (World SNOW.groundStage) never recolours them.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local SharedFolder = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared")
local Grid = require(SharedFolder:WaitForChild("Grid")) :: any
local Roads = require(SharedFolder:WaitForChild("Roads")) :: any
local RoadShape = require(SharedFolder:WaitForChild("RoadShape")) :: any

local RoadView = {}

-- QA (HOOK / SPEC): what the last draw did
RoadView.last = { built = 0, removed = 0, kept = 0, ms = 0 }

-- one road cell as a Model (not parented): the parts of RoadShape.parts(piece, turn, fill)
local function buildCell(origin: CFrame, x: number, z: number, piece: string, turn: number, fill: number?): Model
	local m = Instance.new("Model")
	m.Name = Grid.key(x, z)
	m:SetAttribute("CellX", x)
	m:SetAttribute("CellZ", z)
	m:SetAttribute("Piece", piece)
	m:SetAttribute("Turn", turn)
	m:SetAttribute("Fill", fill or 0)
	local at = origin * CFrame.new(Grid.cellToLocal(x, z))
	for _, spec in RoadShape.parts(piece, turn, fill) do
		local cf, size = RoadShape.placement(spec)
		local p = Instance.new("Part")
		p.Name = spec.name
		if spec.kind == "disc" then
			p.Shape = Enum.PartType.Cylinder
		end
		p.Anchored = true
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = false
		p.TopSurface = Enum.SurfaceType.Smooth
		p.BottomSurface = Enum.SurfaceType.Smooth
		p.Material = spec.material
		p.Color = RoadShape.COLORS[spec.color]
		p.Size = size
		p.CFrame = at * cf
		p.Parent = m
	end
	return m
end
RoadView.buildCell = buildCell

-- roads = the saved string (nil / malformed = none); bounds = the owner's land bounds (Land.publicView().bounds)
function RoadView.draw(plot: Model, roads: string?, bounds: any, level: number)
	local key = `{roads or ""}@{level}`
	local folder = plot:FindFirstChild("Roads")
	if folder and plot:GetAttribute("RoadsDrawn") == key then
		return
	end
	local t0 = os.clock()
	plot:SetAttribute("RoadsDrawn", key)
	plot:SetAttribute("Roads", roads or "")
	local set = Roads.decode(roads)
	local floor = plot:FindFirstChild("Floor") :: any
	if Roads.count(set) == 0 or not floor then
		local n = if folder then #folder:GetChildren() else 0
		if folder then
			folder:Destroy()
		end
		RoadView.last = { built = 0, removed = n, kept = 0, ms = (os.clock() - t0) * 1000 }
		return
	end
	local origin = floor.CFrame * CFrame.new(0, floor.Size.Y / 2, 0) -- PlotService.plotOrigin
	-- the wanted cells, in frame order (deterministic child order)
	local want: { [string]: any } = {}
	local order: { any } = {}
	for z = Roads.Z0, Roads.Z1 do
		for x = Roads.X0, Roads.X1 do
			if Roads.has(set, x, z) then
				local piece, turn, fill = Roads.shapeFill(set, x, z, bounds)
				local w = { x = x, z = z, piece = piece, turn = turn, fill = fill, keep = false }
				want[Grid.key(x, z)] = w
				table.insert(order, w)
			end
		end
	end
	local created = folder == nil
	local f: Instance = folder or Instance.new("Folder")
	f.Name = "Roads"
	local removed, kept, built = 0, 0, 0
	for _, m in f:GetChildren() do
		local w = want[m.Name]
		if w and not w.keep and m:IsA("Model") and m:GetAttribute("Piece") == w.piece and m:GetAttribute("Turn") == w.turn
			and m:GetAttribute("Fill") == w.fill then
			w.keep = true
			kept += 1
		else
			m:Destroy()
			removed += 1
		end
	end
	for _, w in order do
		if not w.keep then
			buildCell(origin, w.x, w.z, w.piece, w.turn, w.fill).Parent = f
			built += 1
		end
	end
	if created then
		f.Parent = plot
	end
	RoadView.last = { built = built, removed = removed, kept = kept, ms = (os.clock() - t0) * 1000 }
end

function RoadView.clear(plot: Model)
	local folder = plot:FindFirstChild("Roads")
	if folder then
		folder:Destroy()
	end
	plot:SetAttribute("RoadsDrawn", nil)
	plot:SetAttribute("Roads", nil)
end

return RoadView
