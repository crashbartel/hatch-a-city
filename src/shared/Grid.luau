--!strict
-- Plot grid helpers. Cells are plot-local integers x, z. The START area is 0..GRID_SIZE-1 on both axes (the 8x8 Floor);
-- bought land (themes pass, src/shared/Land.luau) adds cells outside it, including NEGATIVE z (away from the street) and
-- x = -1 / x = 8 (one column each side). Saved cells 0..7 keep exactly the same meaning in every grid mode.
-- Plot-local space: origin at the plot centre (centre of the 8x8 Floor, Y = 0 on its surface), +X/+Z along cell x/z.
-- The maths below is linear, so it holds for any integer cell (negative or beyond 7): cell c spans studs
-- [c * CELL - HALF, (c + 1) * CELL - HALF) and its centre is (c + 0.5) * CELL - HALF, HALF = GRID_SIZE * CELL / 2.
--
-- Grid mode (docs/GRID_NOTES.md): CELL comes from Config.GRID_MODE ("LEGACY" / "A" 8 studs, "B" 6 studs). Everything
-- that needs a plot / porch / street size in studs reads the derived fields below; nothing may write 8 or 64.
--   Grid.CELL_STUDS, Grid.HALF, Grid.PLOT_STUDS        cell, half plot, plot width (studs)
--   Grid.PORCH_DEPTH, Grid.PATH_LEN, Grid.CRADLE_GAP, Grid.CRADLE_Z, Grid.LIP   porch strip (BuildWorld, PlotService)
--   Grid.ROW_Z, Grid.PORCH_END_Z, Grid.COLUMNS, Grid.STREET_X0 / X1             map (BuildWorld, BuildStreet)
--   Grid.ARRIVAL, Grid.CRADLE_X                         plot-local spawn arrival (PlotService.moveToPlot), cradle x
--   Grid.ART_SCALE                                      uniform art scale of the mode (B 0.75, else 1): egg miniatures,
--                                                       anything sized "like a building" that is not fitted per model
--   Grid.TALLEST                                        tallest building envelope after scaling (27 x ART_SCALE)
--   Grid.cellToLocalAt / localToCellAt (pure, any cell size; LandSpec proves both modes)
--   Grid.artFactor(model, kind, maxHeight?) / Grid.fitModel(model, kind, maxHeight?)   render-time art scale (the ONE
--                                                       hook every building / decor render goes through: server
--                                                       PlotService.prepareModel and the client ghost)
--   Grid.decorFactor(id, art?, row?, base?) / Grid.decorIdOf(model) / Grid.refitDecor(model)   M15 A2 decoration
--                                                       scale (art.decorScale x Decor row `scale`; path exempt)
--
-- Bounds: { x0, x1, z0, z1 } (inclusive cell ranges). Accepted as an array {x0, x1, z0, z1} (Tuning.LAND style) or
-- with named fields {x0 = , x1 = , z0 = , z1 = } (Land.bounds style).

local Config = require(script.Parent.Config)

export type Cell = { x: number, z: number }

local G: any = (Config :: any).GRID
local SIZE = Config.GRID_SIZE
local CELL = Config.CELL_STUDS
local HALF = SIZE * CELL / 2
local ART: any = G.art
local ART_SCALE = if ART.mode == "scale" then ART.scale else 1
local SIDEWALK_OUTER = 23 -- |z| of the street's sidewalk outer edge (BuildStreet; the street never changes width)

local DIRS: { { number } } = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } }

-- M14 P1: plot columns and street ends. A mode with layout.pitch derives both: columns -pitch / 0 / pitch; street ends
-- at +-(pitch + the widest land level's half width in studs + streetSpare). The half width comes from Tuning.LAND (pure
-- table, no requires); without it the START half width is used. Modes with literal columns / street keep them.
local function layoutOf(L: any): ({ number }, number, number, number?)
	if type(L.pitch) ~= "number" then
		return table.clone(L.columns), L.street[1], L.street[2], nil
	end
	local reach = HALF
	local ok, T = pcall(function()
		return require((script.Parent :: any).Tuning)
	end)
	if ok and type(T) == "table" and type(T.LAND) == "table" then
		for _, e in T.LAND do
			local b = type(e) == "table" and e.bounds
			if type(b) == "table" and type(b[1]) == "number" and type(b[2]) == "number" then
				reach = math.max(reach, -(b[1] * CELL - HALF), (b[2] + 1) * CELL - HALF)
			end
		end
	end
	local ends = L.pitch + reach + (L.streetSpare or 0)
	return { -L.pitch, 0, L.pitch }, -ends, ends, L.pitch
end
local COLUMNS, STREET_X0, STREET_X1, PITCH = layoutOf(G.layout)

local Grid = {
	MODE = (Config :: any).GRID_MODE,
	SIZE = SIZE,
	CELL_STUDS = CELL,
	HALF = HALF, -- studs from the plot centre to the start Floor's edge
	PLOT_STUDS = SIZE * CELL,
	START_BOUNDS = { x0 = 0, x1 = SIZE - 1, z0 = 0, z1 = SIZE - 1 },
	-- porch strip and map (derived; see Config.GRID_MODES)
	PORCH_DEPTH = G.porch.depth,
	PATH_LEN = G.porch.pathLen,
	CRADLE_GAP = G.porch.cradleGap,
	CRADLE_Z = G.porch.cradleZ,
	LIP = G.porch.lip,
	SIDEWALK_OUTER = SIDEWALK_OUTER,
	ROW_Z = SIDEWALK_OUTER + G.porch.pathLen + G.porch.depth + HALF, -- |z| of every plot centre (both rows)
	PORCH_END_Z = SIDEWALK_OUTER + G.porch.pathLen, -- |z| where the porch ends and the front path starts
	COLUMNS = COLUMNS,
	PITCH = PITCH, -- column centre to centre (nil for modes with literal columns)
	layoutFor = layoutOf, -- (a mode's layout table) -> columns, streetX0, streetX1, pitch? (LandSpec checks every mode)
	STREET_X0 = STREET_X0,
	STREET_X1 = STREET_X1,
	STREET_PROPS = G.layout.streetProps,
	-- M12 B30: cradle i sits at plot-local x CRADLE_X[i] = (i - 3) * gap (mode A -14 -7 0 7 14), centred on the porch.
	-- Local -X is the LEFT of a player on the street looking in, so the starters (1, 2) are far left and 3 / 4 / 5
	-- unlock to the right; the far row is the same model turned 180 degrees. BuildWorld, studio/MoveNests, LandSpec.
	CRADLE_X = { -2 * G.porch.cradleGap, -G.porch.cradleGap, 0, G.porch.cradleGap, 2 * G.porch.cradleGap },
	-- the character's arrival on the porch (plot-local; PlotService.moveToPlot): between the starter Cradles 1 and 2
	-- (x -1.5 gaps: mode A -10.5), one stud inside the porch's street edge, facing the plot
	ARRIVAL = Vector3.new(-1.5 * G.porch.cradleGap, 0, HALF + G.porch.depth - 1),
	ART = ART,
	ART_SCALE = ART_SCALE,
	TALLEST = 27 * ART_SCALE,
	COLORS = G.colors,
	-- M14 P1: the open ground has a checker only when the mode's tile colour differs from its ground colour (BuildWorld
	-- builds no Tile parts otherwise)
	CHECKER = G.colors.tile[1] ~= G.colors.ground[1] or G.colors.tile[2] ~= G.colors.ground[2] or G.colors.tile[3] ~= G.colors.ground[3],
	CAMERA = G.camera,
	MODES = (Config :: any).GRID_MODES, -- every mode's table (tests check all of them)
}

local function isInt(v: any): boolean
	return type(v) == "number" and v == v and v == math.floor(v) and math.abs(v) < 1e6
end

-- (x0, x1, z0, z1) from either bounds shape; nil if it is not a usable bounds table
function Grid.unpackBounds(b: any): (number?, number?, number?, number?)
	if type(b) ~= "table" then
		return nil, nil, nil, nil
	end
	local x0, x1, z0, z1 = b.x0, b.x1, b.z0, b.z1
	if x0 == nil then
		x0, x1, z0, z1 = b[1], b[2], b[3], b[4]
	end
	if not (isInt(x0) and isInt(x1) and isInt(z0) and isInt(z1)) or x0 > x1 or z0 > z1 then
		return nil, nil, nil, nil
	end
	return x0, x1, z0, z1
end

-- OLD meaning kept for existing callers: inside the START 8x8 (0..7). New code passes the owner's bounds to inBoundsFor.
function Grid.inBounds(x: number, z: number): boolean
	return isInt(x) and isInt(z) and x >= 0 and z >= 0 and x < SIZE and z < SIZE
end

-- Inside `bounds` (inclusive). Bad bounds -> false for every cell (never "everything allowed").
function Grid.inBoundsFor(x: number, z: number, bounds: any): boolean
	local x0, x1, z0, z1 = Grid.unpackBounds(bounds)
	if x0 == nil then
		return false
	end
	return isInt(x) and isInt(z) and x >= (x0 :: number) and x <= (x1 :: number) and z >= (z0 :: number) and z <= (z1 :: number)
end

-- "x,z". `+ 0` turns a negative zero into 0 (tostring(-0) is "-0"), so (0, z) and (-0, z) share one key.
-- Non-numbers are stringified as before (never raises).
local function keyPart(v: any): string
	return tostring(if type(v) == "number" then v + 0 else v)
end
function Grid.key(x: number, z: number): string
	return keyPart(x) .. "," .. keyPart(z)
end

-- Pure cell maths at ANY cell size (tests prove both modes without reloading Config). half = GRID_SIZE * cell / 2.
function Grid.cellToLocalAt(x: number, z: number, cell: number): Vector3
	local half = SIZE * cell / 2
	return Vector3.new((x + 0.5) * cell - half, 0, (z + 0.5) * cell - half)
end
function Grid.localToCellAt(v: Vector3, cell: number): (number, number)
	local half = SIZE * cell / 2
	return math.floor((v.X + half) / cell), math.floor((v.Z + half) / cell)
end

-- Cell centre in plot-local studs (any integer cell). 8-stud cells: (0,0) -> (-28, 0, -28), (0,-1) -> (-28, 0, -36);
-- 6-stud cells: (0,0) -> (-21, 0, -21), (0,-1) -> (-21, 0, -27).
function Grid.cellToLocal(x: number, z: number): Vector3
	return Grid.cellToLocalAt(x, z, CELL)
end

-- Plot-local position to cell (floor division, so negative positions give negative cells). The result can be out of
-- bounds; check with Grid.inBoundsFor (or Grid.inBounds for the start area).
function Grid.localToCell(v: Vector3): (number, number)
	return Grid.localToCellAt(v, CELL)
end

-- Free poses (free-build pass, worker 08; docs/FREEBUILD_PASS.md section 2) ------------------------------------------
-- A pose (cx, cz, rot) = centre in cells (1/16 lattice) + turn in degrees (15 lattice); Footprint.pose(item) reads it
-- from a saved item (legacy {x, z, r} -> (x + 0.5, z + 0.5, r * 90)). Every building / decor model (server PlotService,
-- client World / Placement ghost) is pivoted at EXACTLY
--   Grid.poseCFrame(origin, cx, cz, rot) = origin * CFrame.new(Grid.poseToLocal(cx, cz)) * CFrame.Angles(0, Grid.poseAngle(rot), 0)
-- with origin = the plot's Floor top centre (Floor.CFrame * (0, Floor.Size.Y / 2, 0)). For a legacy item this is
-- bit-for-bit the old cellCFrame(x, z, r) (same Vector3, same angle r * pi / 2), so old cities render exactly as before.
-- Everything is plot-relative, so a layout is identical in all six slots (bottom row turned 180 degrees included).
--   Grid.poseToLocalAt(cx, cz, cell) -> Vector3     = cellToLocalAt(cx - 0.5, cz - 0.5, cell) (pure, any cell size)
--   Grid.poseToLocal(cx, cz) -> Vector3              at the active cell size
--   Grid.poseAngle(rot) -> radians                   multiples of 90 exactly as the old r * pi / 2, else math.rad(rot)
--   Grid.poseCFrame(origin, cx, cz, rot) -> CFrame   (pure CFrame maths)
--   Grid.localToPoseAt(cf | v3, cell, raw?) -> cx, cz, rot   inverse (plot-local CFrame or Vector3; a Vector3 has rot 0),
--                                                    snapped to the lattice (1/16 cell, 15 degrees, 0..345) unless raw
--   Grid.localToPose(cf | v3, raw?) -> cx, cz, rot   at the active cell size
--   Grid.poseKey(cx, cz) -> string                   "cx,cz" (exact lattice values; the identity of a placed item)
function Grid.poseToLocalAt(cx: number, cz: number, cell: number): Vector3
	return Grid.cellToLocalAt(cx - 0.5, cz - 0.5, cell)
end
function Grid.poseToLocal(cx: number, cz: number): Vector3
	return Grid.cellToLocalAt(cx - 0.5, cz - 0.5, CELL)
end
function Grid.poseAngle(rot: number): number
	if rot % 90 == 0 then
		return (rot / 90) * math.pi / 2 -- the exact legacy expression r * math.pi / 2
	end
	return math.rad(rot)
end
function Grid.poseCFrame(origin: CFrame, cx: number, cz: number, rot: number): CFrame
	return origin * CFrame.new(Grid.poseToLocal(cx, cz)) * CFrame.Angles(0, Grid.poseAngle(rot), 0)
end
function Grid.localToPoseAt(v: any, cell: number, raw: boolean?): (number, number, number)
	local half = SIZE * cell / 2
	local pos: Vector3 = if typeof(v) == "CFrame" then v.Position else v
	local cx, cz = (pos.X + half) / cell, (pos.Z + half) / cell
	local rot = 0
	if typeof(v) == "CFrame" then
		local r = v.RightVector -- CFrame.Angles(0, a, 0) has RightVector (cos a, 0, -sin a)
		rot = math.deg(math.atan2(-r.Z, r.X))
	end
	if raw then
		return cx, cz, rot
	end
	rot = (math.floor(rot / 15 + 0.5) * 15) % 360
	return math.floor(cx * 16 + 0.5) / 16 + 0, math.floor(cz * 16 + 0.5) / 16 + 0, rot + 0
end
function Grid.localToPose(v: any, raw: boolean?): (number, number, number)
	return Grid.localToPoseAt(v, CELL, raw)
end
function Grid.poseKey(cx: number, cz: number): string
	return keyPart(cx) .. "," .. keyPart(cz)
end

-- Plot-local stud rectangle (x0, x1, z0, z1) of cell bounds at the active cell size.
function Grid.studRect(bounds: any): (number, number, number, number)
	local x0, x1, z0, z1 = Grid.unpackBounds(bounds)
	if x0 == nil then
		x0, x1, z0, z1 = 0, SIZE - 1, 0, SIZE - 1
	end
	return (x0 :: number) * CELL - HALF, ((x1 :: number) + 1) * CELL - HALF, (z0 :: number) * CELL - HALF, ((z1 :: number) + 1) * CELL - HALF
end

-- Edge neighbours (4-neighbourhood) inside `bounds`, order +x, -x, +z, -z.
-- `bounds` omitted = the START 8x8 (the old behaviour, for callers not yet switched to land bounds).
function Grid.neighbours(x: number, z: number, bounds: any?): { Cell }
	local b = if bounds == nil then Grid.START_BOUNDS else bounds
	local out: { Cell } = {}
	for _, d in DIRS do
		local nx, nz = x + d[1], z + d[2]
		if Grid.inBoundsFor(nx, nz, b) then
			table.insert(out, { x = nx, z = nz })
		end
	end
	return out
end

-- Every cell inside `bounds`, row by row (z0 -> z1, then x0 -> x1 inside a row). Empty for bad bounds.
function Grid.cellsIn(bounds: any): { Cell }
	local out: { Cell } = {}
	local x0, x1, z0, z1 = Grid.unpackBounds(bounds)
	if x0 == nil then
		return out
	end
	for z = z0 :: number, z1 :: number do
		for x = x0 :: number, x1 :: number do
			table.insert(out, { x = x, z = z })
		end
	end
	return out
end

-- Render-time art scale -------------------------------------------------------------------------------------------
-- Every building / decor model that appears on a plot goes through Grid.fitModel exactly once, right after it is
-- cloned (and turned with PlotService.facePorch / the ghost's same turn), before it is pivoted to its cell:
--   server: PlotService.prepareModel(model, id, isDecor)   client ghost (worker 9):
--     Grid.fitModel(ghost, if a.kind == "building" then "building" else "decor", (Buildings.byId[a.id] or {} :: any).maxHeight)
-- The model gets attribute RenderScale = the factor (1 = untouched) so effects (Signature offsets, star pops, likes
-- bubbles) can scale their stud offsets: offset * (model:GetAttribute("RenderScale") or 1).

-- Visible art bounds relative to the model's pivot -> (lo, hi) or nil. The CollisionBox (Blender imports: sized to the
-- real mesh bounds) when there is one; else every BasePart except fully transparent ones (the templates' invisible Root, stage-hidden parts) and
-- FileMesh holders (1 x 1 x 1 parts whose Size does not describe their mesh).
function Grid.artBounds(model: Model): (Vector3?, Vector3?)
	local pivot = model:GetPivot()
	local list: { BasePart } = {}
	local box = model:FindFirstChild("CollisionBox")
	if box and box:IsA("BasePart") then
		table.insert(list, box)
	else
		for _, d in model:GetDescendants() do
			if d:IsA("BasePart") and d.Transparency < 1 then -- the asset templates' Root is invisible (Transparency 1)
				local sm = d:FindFirstChildWhichIsA("SpecialMesh")
				if not (sm and sm.MeshType == Enum.MeshType.FileMesh) then
					table.insert(list, d)
				end
			end
		end
	end
	if #list == 0 then
		return nil, nil
	end
	local lo = Vector3.new(math.huge, math.huge, math.huge)
	local hi = -lo
	for _, p in list do
		local rel = pivot:ToObjectSpace(p.CFrame)
		local h = p.Size / 2
		local r, u, b = rel.RightVector, rel.UpVector, rel.LookVector
		local e = Vector3.new(
			math.abs(r.X) * h.X + math.abs(u.X) * h.Y + math.abs(b.X) * h.Z,
			math.abs(r.Y) * h.X + math.abs(u.Y) * h.Y + math.abs(b.Y) * h.Z,
			math.abs(r.Z) * h.X + math.abs(u.Z) * h.Y + math.abs(b.Z) * h.Z
		)
		lo = lo:Min(rel.Position - e)
		hi = hi:Max(rel.Position + e)
	end
	return lo, hi
end

-- The factor for one model in the active mode. "scale": ART.scale. "fit": the widest reach from the pivot in x or z
-- becomes fit / 2 (so the model stays inside a centred fit x fit square at every 90-degree rotation), capped at maxUp,
-- never below 1, and lowered so the top stays <= maxHeight (the rarity height band) when given. "none": 1.
-- Pure function of the reach / top (exposed for tests): Grid.fitFactor(reach, top, kind, maxHeight?, art?) where `art`
-- defaults to the active mode's Config art table (tests pass Grid.MODES.A.art / .B.art).
function Grid.fitFactor(reach: number, top: number, kind: string, maxHeight: number?, art: any?): number
	local A = art or ART
	if A.mode == "scale" then
		return A.scale
	end
	if A.mode ~= "fit" then
		return 1
	end
	local fit = if kind == "decor" then A.decorFit else A.fit
	local up = if kind == "decor" then A.decorMaxUp else A.maxUp
	local f = if reach > 0.05 then math.min(fit / 2 / reach, up) else 1
	f = math.max(f, 1)
	if maxHeight and top > 0 and top * f > maxHeight then
		f = math.max(1, maxHeight / top)
	end
	return f
end

-- M15 A2 (W2): draw-time decoration scale. A decoration is drawn at Config art.decorScale x the optional per-id
-- `scale` on its Decor.byId row (default 1); ids in DECOR_EXEMPT (the path: a flat tile that fills its cell) keep the
-- older path through fitFactor. A mode without decorScale (LEGACY, B) keeps the older path for every decoration.
-- Studio only: a number attribute `DecorScale` on ReplicatedStorage.HAC replaces art.decorScale (the lead's comparison
-- captures; PlotService redraws placed decorations when it changes). Shipped behaviour comes from Config only.
Grid.DECOR_EXEMPT = { path = true } :: { [string]: boolean }
local decorRows: any = false -- Decor.byId, loaded on first use (Decor requires nothing, so no cycle)
local function decorRow(id: string?): any
	if decorRows == false then
		local ok, D = pcall(function()
			return require((script.Parent :: any).Decor)
		end)
		decorRows = if ok and type(D) == "table" and type(D.byId) == "table" then D.byId else nil
	end
	return if id and decorRows then decorRows[id] else nil
end

-- the Studio-only override (nil outside Studio, when unset, or when not a sane number)
function Grid.decorScaleOverride(): number?
	local okS, studio = pcall(function()
		return game:GetService("RunService"):IsStudio()
	end)
	if not (okS and studio) then
		return nil
	end
	local hac = game:GetService("ReplicatedStorage"):FindFirstChild("HAC")
	local v = hac and hac:GetAttribute("DecorScale")
	return if type(v) == "number" and v >= 0.1 and v <= 2 then v else nil
end

-- Pure: the decoration factor for `id`, or nil when the decor branch does not apply (exempt id, or a mode without
-- decorScale). `art` defaults to the active mode's table, `row` to Decor.byId[id], `base` to the Studio override or
-- art.decorScale. Grid.decorFactor(id, art?, row?, base?)
function Grid.decorFactor(id: string?, art: any?, row: any?, base: number?): number?
	local A = art or ART
	if type(A.decorScale) ~= "number" or (id and Grid.DECOR_EXEMPT[id]) then
		return nil
	end
	local r = row or decorRow(id)
	local per = if type(r) == "table" and type(r.scale) == "number" and r.scale > 0 then r.scale else 1
	return (base or (if art then nil else Grid.decorScaleOverride()) or A.decorScale) * per
end

-- the decoration id a model stands for: DecorId (placed, PlotService) > DecorArt (ImportDecor templates, stand-ins
-- included) > the model's Name when it is a Decor id (server makeModel and the ghost's template clone keep it)
function Grid.decorIdOf(model: Instance): string?
	local a = model:GetAttribute("DecorId") or model:GetAttribute("DecorArt")
	if type(a) == "string" and a ~= "" then
		return a
	end
	return if decorRow(model.Name) ~= nil or Grid.DECOR_EXEMPT[model.Name] then model.Name else nil
end

function Grid.artFactor(model: Model, kind: string, maxHeight: number?, id: string?): number
	if kind == "decor" then
		local d = Grid.decorFactor(id or Grid.decorIdOf(model))
		if d then
			return d
		end
	end
	if ART.mode ~= "fit" then
		return Grid.fitFactor(0, 0, kind, maxHeight)
	end
	local lo, hi = Grid.artBounds(model)
	if not (lo and hi) then
		return 1
	end
	local reach = math.max(-lo.X, hi.X, -lo.Z, hi.Z)
	return Grid.fitFactor(reach, hi.Y, kind, maxHeight)
end

-- Scales a freshly cloned model about its pivot. Model:ScaleTo when it works; FileMesh SpecialMeshes it left alone (or
-- the whole model, if ScaleTo is unavailable) are scaled by hand, so the Blender art (1 x 1 x 1 parts carrying a
-- FileMesh whose vertices hold the offsets) scales too.
local function scaleModel(model: Model, f: number)
	-- only FileMesh: its Scale is absolute (the part's Size does not size it); Brick / Sphere / ... meshes follow Size
	local meshes: { [SpecialMesh]: { scale: Vector3, offset: Vector3 } } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("SpecialMesh") and d.MeshType == Enum.MeshType.FileMesh then
			meshes[d] = { scale = d.Scale, offset = d.Offset }
		end
	end
	local ok = pcall(function()
		model:ScaleTo(model:GetScale() * f)
	end)
	if not ok then
		local pivot = model:GetPivot()
		for _, d in model:GetDescendants() do
			if d:IsA("BasePart") then
				local rel = pivot:ToObjectSpace(d.CFrame)
				d.Size = d.Size * f
				d.CFrame = pivot * (rel - rel.Position + rel.Position * f)
				local po = d.PivotOffset
				d.PivotOffset = po - po.Position + po.Position * f
			elseif d:IsA("Attachment") then
				d.Position = d.Position * f
			end
		end
	end
	for m, before in meshes do
		if (m.Scale - before.scale).Magnitude < 1e-4 then
			m.Scale = before.scale * f
			m.Offset = before.offset * f
		end
	end
end

-- Applies the mode's art scale to `model` (a fresh clone, unparented or not) and returns the factor. Sets attribute
-- RenderScale. Call ONCE per clone: a second call scales again.
-- M15 A2 (W2): scales by `f` about the model's GROUND point instead of its pivot, and keeps the pivot where it was.
-- Decor templates pivot on the Root's centre (y 0.1 above the art's base, ImportDecor B51). M15 FX1: the scaled art's
-- base is put ON the pivot plane (W2 kept it 0.1 below, "the same ground contact as factor 1", which was 0.1 inside
-- the floor); the pivot's rotation (facePorch) is untouched, and Root / Collider shrink with the art.
-- Ground point = the bottom centre of the part named Root, else the pivot itself.
local function scaleOnGround(model: Model, f: number)
	local pivot = model:GetPivot()
	local root = model:FindFirstChild("Root")
	local g = if root and root:IsA("BasePart") then pivot:PointToObjectSpace(root.CFrame * Vector3.new(0, -root.Size.Y / 2, 0)) else Vector3.zero
	scaleModel(model, f)
	-- M15 FX1 (FX2's measurement, W2's "0.1 sink"): across, the ground point keeps its offset to the pivot; in height the
	-- art's base (the Root's bottom) lands ON the pivot plane, which the pose puts on the floor top. Before, the base
	-- kept the template's 0.1 below the pivot at every factor, so every decoration stood 0.1 stud inside the floor
	-- (a fifth of a half-size bench's legs). A refit (g.Y = 0 by then) adds no lift.
	local delta = pivot:VectorToWorldSpace(Vector3.new(g.X - g.X * f, -g.Y * f, g.Z - g.Z * f))
	if delta.Magnitude > 1e-6 then
		model:PivotTo(pivot + delta)
		local pp = model.PrimaryPart
		if pp then
			pp.PivotOffset = pp.CFrame:ToObjectSpace(pivot)
		else
			model.WorldPivot = pivot
		end
	end
end

function Grid.fitModel(model: Model, kind: string, maxHeight: number?, id: string?): number
	local f = Grid.artFactor(model, kind, maxHeight, id)
	model:SetAttribute("RenderScale", f)
	if math.abs(f - 1) > 1e-3 then
		if kind == "decor" and Grid.decorFactor(id or Grid.decorIdOf(model)) ~= nil then
			scaleOnGround(model, f)
		else
			scaleModel(model, f)
		end
	end
	return f
end

-- Studio comparison (W2): re-applies the decoration factor to an ALREADY fitted decoration (placed or ghost) by the
-- ratio new / RenderScale, about the same ground point. Returns the new factor (nil: not a decor-branch model).
function Grid.refitDecor(model: Model): number?
	local id = Grid.decorIdOf(model)
	local want = Grid.decorFactor(id)
	local had = tonumber(model:GetAttribute("RenderScale")) or 1
	if not want or had <= 0 then
		return nil
	end
	if math.abs(want / had - 1) > 1e-4 then
		scaleOnGround(model, want / had)
		model:SetAttribute("RenderScale", want)
	end
	return want
end

return Grid
