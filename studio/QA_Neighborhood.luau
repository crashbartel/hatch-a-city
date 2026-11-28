-- QA for the neighbourhood blockout (N3). Plan and pass criteria: docs/QA_NEIGHBORHOOD.md. Studio-only.
-- Every recipe returns a text log (save it under evidence/2026-11-12/neighborhood/).
--   local QA = require(game.ServerStorage.HAC_Recipes.QA_Neighborhood)
--   QA.geometry()        Edit, or Play (server context): static world checks (plots, porches, street, crossings, clearance)
--   QA.reachability({walk = {from = 2, to = 5}})   Play, SERVER: PathfindingService between every porch, the Mayor and the
--                        shop plaza; optional server-driven Humanoid:MoveTo walk of the local character
--   QA.slots()           Play, SERVER: the same saved city (fixtures) in EVERY slot 1..6 via Game.debug.assignPlot (N2);
--                        fails soft if assignPlot is missing. Overwrites the player's in-memory profile.
--   QA.ownership()       Play, SERVER: assignment / refusal / release with fake owners; Mayor sentinel
--   QA.visit()           Play, SERVER: landing on every porch, Visit "shop"/"plaza"/"home" (economy pass: no Mayor), reactions
--   QA.cleanup()         Play, SERVER: releases any QA fake owner this module left behind
--   QA.CLIENT_BUILDVIEW, QA.CLIENT_GHOST, QA.CLIENT_WAYFINDING, QA.CLIENT_WALK: source strings; paste one into a CLIENT
--                        execute_luau (print it from the server, or copy it from this file).
-- Labels used in the logs (docs/QA_NEIGHBORHOOD.md section 1):
--   server Request      = HAC_Debug "request" = Game.request, the same handler as the Request remote
--   Studio-only fixture = loadFixture (a saved profile loaded through the real join path) / assignPlot (N2)
--   SIMULATED           = SIMULATED clock / SIMULATED second sender (fakeReact)
--   fake player         = a plain table {UserId, Name} given to a SECOND copy of PlotService (module copy below). The copy
--                         runs the same code and writes the same world attributes as the game's copy, but keeps its own
--                         plotOf table. Fake ids are <= -1100 (never a real user, inside the QA band of PlotService).
--   module copy         = ServerScriptService.HAC.PlotService required from execute_luau (own require cache)
local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")

local Lib = require(script.Parent.QA_Lib)

local QA = {}

---------------------------------------------------------------------------------------------- contract (NEIGHBORHOOD.md)
-- Grid mode (docs/GRID_NOTES.md, Suburban pass): every stud number below comes from the shared Grid / Config modules
-- (ReplicatedStorage.HAC.Shared), never a literal, so LEGACY / A / B all check against their own layout.
-- LEGACY: cell 8, half 32, porch 14, rows z +-73, columns +-84; A: porch 10, rows +-69; B: cell 6, half 24, porch 9, rows +-60.
local function sharedModule(name: string): any
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local shared = hac and hac:FindFirstChild("Shared")
	local m = shared and shared:FindFirstChild(name)
	if m then
		local ok, r = pcall(require, m)
		if ok then
			return r
		end
	end
	return nil
end
local Grid = sharedModule("Grid")
assert(Grid ~= nil, "QA_Neighborhood needs ReplicatedStorage.HAC.Shared.Grid (sync src first)")
local CELL, N = Grid.CELL_STUDS, Grid.SIZE
local HALF = Grid.HALF -- plot centre -> start Floor edge
local PORCH_DEPTH = Grid.PORCH_DEPTH -- porch strip: plot-local z HALF..HALF + PORCH_DEPTH
local PATH_LEN = Grid.PATH_LEN -- front path after the porch
local TOL = 1
local COLS, ROW_Z = Grid.COLUMNS, Grid.ROW_Z
local LAYOUT = {
	[1] = { x = COLS[1], z = -ROW_Z, porch = Vector3.new(0, 0, 1) },
	[2] = { x = COLS[2], z = -ROW_Z, porch = Vector3.new(0, 0, 1) },
	[3] = { x = COLS[3], z = -ROW_Z, porch = Vector3.new(0, 0, 1) },
	[4] = { x = COLS[1], z = ROW_Z, porch = Vector3.new(0, 0, -1) },
	[5] = { x = COLS[2], z = ROW_Z, porch = Vector3.new(0, 0, -1) },
	[6] = { x = COLS[3], z = ROW_Z, porch = Vector3.new(0, 0, -1) },
}
local MAYOR = { x = 215, z = 0, porch = Vector3.new(-1, 0, 0), mayor = true }
local STREET_X0, STREET_X1 = Grid.STREET_X0, Grid.STREET_X1
local SIDEWALK_N, SIDEWALK_S = -19, 19 -- band centres (north -23..-15, south 15..23)
local CROSSINGS = { (COLS[1] + COLS[2]) / 2, (COLS[2] + COLS[3]) / 2, STREET_X0 + 12 } -- BuildStreet: halfway between columns + West (LEGACY / A: -42, 42, -138)
local CROSS_HALF = 4
local SHOP = { x = -168, z = 0 }
local PLAZA_DEFAULT = Vector3.new(-150, 3, 0) -- ASSUMED until N1 names a Shop "Plaza" part
local MAX_NEW_PARTS = 600
local KERB_MAX = 0.6
-- keep in step with the code they copy:
local ARRIVAL = CFrame.new(4.5, 3, 5) -- PlotService.moveToPlot: spawnPart.CFrame * CFrame.new(4.5, 3, 5) (Spawn-relative in every mode)
-- Build view, plot-relative: Land.camera(level 1, Tuning, portrait, Land.FOV) (what Placement opens), offset + target
local function buildViews(): { [string]: { off: Vector3, target: Vector3 } }
	local Land, Tuning = sharedModule("Land"), sharedModule("Tuning")
	local out = {}
	for _, mode in { "landscape", "portrait" } do
		local c = if Land and Tuning then Land.camera(1, Tuning, mode == "portrait", Land.FOV) else nil
		if c then
			out[mode] = { off = Vector3.new(c.offset.x, c.offset.y, c.offset.z), target = Vector3.new(c.target.x, c.target.y, c.target.z) }
		end
	end
	return out
end
local BUILD_VIEW = buildViews()
local FAKE_BASE = -1100

---------------------------------------------------------------------------------------------- helpers
local function r1(v: number): string
	local s = string.format("%.1f", v)
	return if s == "-0.0" then "0.0" else s
end
local function r2(v: number): string
	local s = string.format("%.2f", v)
	return if s == "-0.00" then "0.00" else s
end
local function fmtv(v: Vector3): string
	return `({r1(v.X)}, {r1(v.Y)}, {r1(v.Z)})`
end
local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end
local function unit(v: Vector3): Vector3
	return if v.Magnitude > 1e-6 then v.Unit else Vector3.zero
end

-- cell maths: the shared Grid (geometry() also checks it against the linear formula at the active cell size)
local function cellToLocal(x: number, z: number): Vector3
	return Grid.cellToLocal(x, z)
end
local function localToCell(v: Vector3): (number, number)
	return Grid.localToCell(v)
end
local function inBounds(x: number, z: number): boolean
	return x >= 0 and z >= 0 and x < N and z < N
end

local function world(): Instance?
	return workspace:FindFirstChild("HAC_World")
end
local function plotNumber(p: Instance): number?
	local n = p:GetAttribute("PlotNumber")
	if type(n) == "number" then
		return n
	end
	return tonumber(string.match(p.Name, "^Plot(%d+)$"))
end
-- {[n] = plot}
local function plotMap(): { [number]: Model }
	local m = {}
	local w = world()
	local plots = w and w:FindFirstChild("Plots")
	for _, p in (plots and plots:GetChildren()) or {} do
		local n = p:IsA("Model") and plotNumber(p)
		if n then
			m[n] = p :: Model
		end
	end
	return m
end
local function mayorPlot(): Model?
	local w = world()
	local m = w and w:FindFirstChild("MayorPlot")
	return if m and m:IsA("Model") then m else nil
end
local function floorOf(plot: Instance): BasePart?
	local f = plot:FindFirstChild("Floor")
	return if f and f:IsA("BasePart") then f else nil
end
local function originOf(floor: BasePart): CFrame
	return floor.CFrame * CFrame.new(0, 0.5, 0) -- plot centre, top surface (world contract)
end
local function porchDir(floor: BasePart): Vector3
	return floor.CFrame:VectorToWorldSpace(Vector3.new(0, 0, 1))
end
local function cellCF(plot: Instance, x: number, z: number, r: number): CFrame
	local floor = floorOf(plot) :: BasePart
	return originOf(floor) * CFrame.new(cellToLocal(x, z)) * CFrame.Angles(0, r * math.pi / 2, 0)
end
local function cradleCentroid(plot: Instance): Vector3?
	local cr = plot:FindFirstChild("Cradles")
	local sum, k = Vector3.zero, 0
	for i = 1, 3 do
		local c = cr and cr:FindFirstChild("Cradle" .. i)
		local base = c and ((c :: any).PrimaryPart or c:FindFirstChild("Base"))
		if base and base:IsA("BasePart") then
			sum += base.Position
			k += 1
		end
	end
	return if k > 0 then sum / k else nil
end
local function characters(): { Instance }
	local t = {}
	for _, p in Players:GetPlayers() do
		if p.Character then
			table.insert(t, p.Character)
		end
	end
	return t
end
local function excludeList(extra: { Instance }?): { Instance }
	local t = characters()
	if workspace.Terrain then
		table.insert(t, workspace.Terrain)
	end
	local fx = workspace:FindFirstChild("HAC_ClientFX")
	if fx then
		table.insert(t, fx)
	end
	for _, i in extra or {} do
		table.insert(t, i)
	end
	return t
end
local function rayParams(list: { Instance }, include: boolean?, respectCollide: boolean?): RaycastParams
	local p = RaycastParams.new()
	p.FilterType = if include then Enum.RaycastFilterType.Include else Enum.RaycastFilterType.Exclude
	p.FilterDescendantsInstances = list
	p.RespectCanCollide = respectCollide == true
	return p
end
local function overlap(cf: CFrame, size: Vector3, exclude: { Instance }, respectCollide: boolean?): { BasePart }
	local op = OverlapParams.new()
	op.FilterType = Enum.RaycastFilterType.Exclude
	op.FilterDescendantsInstances = exclude
	op.RespectCanCollide = respectCollide == true
	return workspace:GetPartBoundsInBox(cf, size, op)
end
local function shortName(i: Instance): string
	return (string.gsub(i:GetFullName(), "^Workspace%.HAC_World%.", ""))
end
local function names(parts: { Instance }, max: number?): string
	local seen, out = {}, {}
	for _, p in parts do
		local s = shortName(p)
		if not seen[s] then
			seen[s] = true
			table.insert(out, s)
		end
	end
	local k = #out
	if k > (max or 6) then
		out = { table.unpack(out, 1, max or 6) }
		table.insert(out, `+{k - (max or 6)} more`)
	end
	return table.concat(out, ", ")
end
-- top of whatever stands at (x, z) (CanCollide parts only), or nil for a hole
local function groundY(x: number, z: number, exclude: { Instance }): (number?, Instance?)
	local hit = workspace:Raycast(Vector3.new(x, 40, z), Vector3.new(0, -60, 0), rayParams(exclude, false, true))
	if hit then
		return hit.Position.Y, hit.Instance
	end
	return nil, nil
end
-- walks a straight line in 0.5-stud steps; returns max single rise/fall, holes, and the highest point
local function stepProfile(a: Vector3, b: Vector3, exclude: { Instance }): any
	local d = flat(b - a)
	local steps = math.max(1, math.floor(d.Magnitude / 0.5))
	local prev, maxStep, holes, top, where = nil, 0, 0, -math.huge, ""
	for i = 0, steps do
		local p = a + d * (i / steps)
		local y, inst = groundY(p.X, p.Z, exclude)
		if not y then
			holes += 1
		else
			if prev and math.abs(y - prev) > maxStep then
				maxStep = math.abs(y - prev)
				where = `{fmtv(Vector3.new(p.X, y, p.Z))} on {inst and shortName(inst) or "?"}`
			end
			if y > top then
				top = y
			end
			prev = y
		end
	end
	return { maxStep = maxStep, holes = holes, top = top, where = where }
end
local function isPossibleUserId(v: any): boolean
	-- real users are > 0; Studio Local Server test players are -1, -2, ... (up to 8 clients)
	return type(v) == "number" and (v > 0 or (v <= -1 and v >= -8))
end

-- log objects: Lib's for Play recipes; a hook-less one for geometry() (Edit or Play)
local function noteWarn(L: any, name: string, detail: any?)
	L.warned = (L.warned or 0) + 1
	L:line("WARN " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
end
local function newLog(title: string): any
	local L = setmetatable({ title = title, lines = {}, passed = 0, failed = 0, warned = 0 }, Lib)
	local mode = if RunService:IsRunning() then (if RunService:IsServer() then "Play server" else "Play client") else "Edit"
	L:line(`{title}  {os.date("!%Y-%m-%d %H:%M:%S")} UTC  place {game.PlaceId}  mode {mode}`)
	return L
end
local function finish(L: any): string
	L:line("")
	L:line(`warnings={L.warned or 0} (WARN lines do not count as failures; read them)`)
	return L:text()
end
local function playLog(title: string): any
	local L = Lib.new(title)
	L.warned = 0
	return L
end
-- HAC_Debug call that never throws; a missing command comes back as {ok=false, err="unknown_debug_cmd"}
local function dbg(L: any, cmd: string, a: any?, b: any?, quiet: boolean?): any
	local ok, res = pcall(function()
		return L:dbg(cmd, a, b, quiet)
	end)
	if not ok then
		L:line(`{cmd} raised: {res}`)
		return { ok = false, err = "error: " .. tostring(res) }
	end
	return res
end
local function ownPlot(L: any): Model?
	return L:plot()
end
local function plotServiceCopy(L: any): any
	local hac = ServerScriptService:FindFirstChild("HAC")
	local mod = hac and hac:FindFirstChild("PlotService")
	if not mod then
		L:check("module copy: ServerScriptService.HAC.PlotService found", false)
		return nil
	end
	local ok, PS = pcall(require, mod)
	if not ok then
		L:check("module copy: PlotService loads", false, PS)
		return nil
	end
	L:line("module copy: ServerScriptService.HAC.PlotService required from execute_luau (same code, own plotOf table)")
	return PS
end
local function hrpOf(player: Player): BasePart?
	local c = player.Character
	local h = c and c:FindFirstChild("HumanoidRootPart")
	return if h and h:IsA("BasePart") then h else nil
end
local function arrivalCF(plot: Instance): CFrame?
	local sp = plot:FindFirstChild("Spawn")
	return if sp and sp:IsA("BasePart") then sp.CFrame * ARRIVAL else nil
end
-- where the character stands after a Visit / spawn on this plot: checks distance, side and facing
local function checkArrival(L: any, plot: Instance, label: string)
	task.wait(0.4)
	local hrp = hrpOf(L.player)
	local floor = floorOf(plot)
	local want = arrivalCF(plot)
	if not (hrp and floor and want) then
		L:check(`{label}: character, Floor and Spawn present`, false)
		return
	end
	local d = flat(hrp.Position - want.Position).Magnitude
	L:check(`{label}: landed on the arrival point Spawn * (4.5, 3, 5) (flat distance {r1(d)} <= 3)`, d <= 3, fmtv(hrp.Position))
	local lp = floor.CFrame:PointToObjectSpace(hrp.Position)
	L:check(`{label}: landed on the entrance side (plot-local x {r1(lp.X)}, z {r1(lp.Z)} in porch/path {HALF}..{HALF + PORCH_DEPTH + PATH_LEN + 2})`,
		lp.Z >= HALF and lp.Z <= HALF + PORCH_DEPTH + PATH_LEN + 2 and math.abs(lp.X) <= HALF + 2)
	local c = cradleCentroid(plot)
	if c then
		local dot = flat(hrp.CFrame.LookVector).Unit:Dot(unit(flat(c - hrp.Position)))
		L:check(`{label}: facing the cradles (dot {r2(dot)} > 0.7)`, dot > 0.7)
	end
end

---------------------------------------------------------------------------------------------- geometry()
local function checkPlot(L: any, plot: Model, label: string, expect: any)
	local floor = floorOf(plot)
	if not L:check(`{label} Floor part`, floor ~= nil) then
		return
	end
	local f = floor :: BasePart
	local fcf = f.CFrame
	local org = originOf(f)
	local exclude = excludeList({ plot })
	local PS = Grid.PLOT_STUDS
	L:check(`{label} Floor {PS} x 1 x {PS} ({N}x{N} cells of {CELL} studs, grid mode {Grid.MODE})`, (f.Size - Vector3.new(PS, 1, PS)).Magnitude < 0.01, fmtv(f.Size))
	L:check(`{label} Floor anchored`, f.Anchored)
	L:check(`{label} Floor upright (turned about Y only)`, fcf.UpVector.Y > 0.999, fmtv(fcf.UpVector))
	local pd = porchDir(f)
	L:check(`{label} entrance (Floor local +Z) faces {fmtv(expect.porch)}`, pd:Dot(expect.porch) > 0.999, fmtv(pd))
	local c = f.Position
	L:check(`{label} centre at x {expect.x}, z {expect.z} (+-{TOL})`, math.abs(c.X - expect.x) <= TOL and math.abs(c.Z - expect.z) <= TOL, fmtv(c))
	-- the street is on the porch side, measured through Floor.CFrame (street centre line z = 0; Mayor: street end x = 150)
	local streetPt = if expect.mayor then Vector3.new(STREET_X1, c.Y, c.Z) else Vector3.new(c.X, c.Y, 0)
	local sl = fcf:PointToObjectSpace(streetPt)
	L:check(`{label} street lies beyond the porch in plot-local space (street point local z {r1(sl.Z)} > {HALF + PORCH_DEPTH}, |x| {r1(math.abs(sl.X))} <= {HALF})`,
		sl.Z > HALF + PORCH_DEPTH and math.abs(sl.X) <= HALF)
	local porch = plot:FindFirstChild("Porch")
	if porch and porch:IsA("BasePart") then
		local lp = fcf:PointToObjectSpace(porch.Position)
		L:check(`{label} Porch part on the street side (local z {r1(lp.Z)} in {HALF}..{HALF + PORCH_DEPTH})`, lp.Z > HALF and lp.Z < HALF + PORCH_DEPTH)
		if not expect.mayor then
			L:check(`{label} Porch nearer the street line z = 0 than the Floor (|{r1(porch.Position.Z)}| < |{r1(c.Z)}|)`,
				math.abs(porch.Position.Z) < math.abs(c.Z))
		end
	else
		L:check(`{label} Porch part`, false)
	end
	-- grid: shared Grid agrees with the contract, tiles sit on cells, corner cells round-trip through Floor.CFrame
	do
		local g = Grid.cellToLocal(0, 0)
		local want = 0.5 * CELL - HALF
		L:check(`{label} shared Grid.cellToLocal(0, 0) = ({want}, 0, {want}) (centre origin)`, (g - Vector3.new(want, 0, want)).Magnitude < 1e-6, fmtv(g))
	end
	local tiles = plot:FindFirstChild("Tiles")
	if tiles then
		local seen, bad, k = {}, 0, 0
		for _, t in tiles:GetChildren() do
			if t:IsA("BasePart") then
				k += 1
				local lp = org:PointToObjectSpace(t.Position)
				local x, z = localToCell(lp)
				local cl = cellToLocal(x, z)
				local key = `{x},{z}`
				if not inBounds(x, z) or (x + z) % 2 ~= 0 or seen[key] or flat(lp - cl).Magnitude > 0.1 then
					bad += 1
				end
				seen[key] = true
			end
		end
		L:check(`{label} 32 checker tiles, one per even cell`, k == 32 and bad == 0, `tiles {k}, off-cell {bad}`)
	else
		noteWarn(L, `{label} no Tiles folder (the checker pattern is the visible grid)`)
	end
	local okCorners, detail = true, {}
	for _, cell in { { 0, 0 }, { 7, 0 }, { 0, 7 }, { 7, 7 } } do
		local w = org * cellToLocal(cell[1], cell[2])
		local hit = workspace:Raycast(w + Vector3.new(0, 10, 0), Vector3.new(0, -20, 0), rayParams({ f }, true))
		local bx, bz = nil, nil
		if hit then
			bx, bz = localToCell(org:PointToObjectSpace(hit.Position))
		end
		if bx ~= cell[1] or bz ~= cell[2] then
			okCorners = false
		end
		table.insert(detail, `({cell[1]},{cell[2]})->{fmtv(w)}`)
	end
	L:check(`{label} corner cells map onto the Floor and back (cell -> Floor.CFrame -> cell)`, okCorners, table.concat(detail, " "))
	L:line(`  {label} cells: {table.concat(detail, " ")}`)
	local rowFront = (org * cellToLocal(3, 7)) - (org * cellToLocal(3, 0))
	L:check(`{label} cell row z = 7 is the porch row (cell z grows toward the entrance)`, rowFront:Dot(expect.porch) > 0)
	for _, fname in { "Items", "Decor", "Cradles" } do
		L:check(`{label} {fname} folder`, plot:FindFirstChild(fname) ~= nil)
	end
	-- cradles, sign, spawn
	local cr = plot:FindFirstChild("Cradles")
	for i = 1, 3 do
		local cm = cr and cr:FindFirstChild("Cradle" .. i)
		local base = cm and ((cm :: any).PrimaryPart or cm:FindFirstChild("Base"))
		if L:check(`{label} Cradle{i} with a Base`, base and base:IsA("BasePart")) then
			local lp = fcf:PointToObjectSpace(base.Position)
			L:check(`{label} Cradle{i} on the porch strip (local z {r1(lp.Z)})`, lp.Z > HALF and lp.Z < HALF + PORCH_DEPTH)
			-- room above the cradle for its timer panel / egg (cradle billboards; the Wish Board itself is a screen modal)
			local above = overlap(CFrame.new(base.Position + Vector3.new(0, 7.5, 0)), Vector3.new(6, 11, 6), exclude)
			if #above > 0 then
				noteWarn(L, `{label} Cradle{i}: parts in the 6 x 11 x 6 space above the cradle (panel / egg view)`, names(above))
			end
		end
	end
	local sign = plot:FindFirstChild("Sign")
	local board = sign and (sign:FindFirstChild("Board") or ((sign :: any).PrimaryPart))
	if L:check(`{label} Sign with a Board`, board and board:IsA("BasePart")) then
		local lp = fcf:PointToObjectSpace(board.Position)
		L:check(`{label} Sign on the entrance side (local z {r1(lp.Z)} > {HALF})`, lp.Z > HALF)
	end
	local centroid = cradleCentroid(plot)
	local sp = plot:FindFirstChild("Spawn")
	if L:check(`{label} Spawn part`, sp and sp:IsA("BasePart")) then
		local s = sp :: BasePart
		local lp = fcf:PointToObjectSpace(s.Position)
		L:check(`{label} Spawn on the porch strip (local z {r1(lp.Z)} in {HALF}..{HALF + PORCH_DEPTH})`, lp.Z > HALF and lp.Z < HALF + PORCH_DEPTH)
		local look = unit(flat(s.CFrame.LookVector))
		L:check(`{label} Spawn looks into the plot (away from the street)`, look:Dot(-pd) > 0.9, fmtv(look))
		if centroid then
			-- measured from where the character ARRIVES (Spawn * ARRIVAL = Grid.ARRIVAL, PlotService.moveToPlot): in grid
			-- mode A the Spawn part itself sits level with the cradle row (local z 36), the arrival 5 studs behind it
			local arr = arrivalCF(plot)
			local from = if arr then arr.Position else s.Position
			local dot = look:Dot(unit(flat(centroid - from)))
			L:check(`{label} cradles in front of the Spawn (dot {r2(dot)} > 0.3)`, dot > 0.3)
			local arr = s.CFrame * ARRIVAL
			local adot = unit(flat(arr.LookVector)):Dot(unit(flat(centroid - arr.Position)))
			L:check(`{label} arrival point Spawn * (4.5, 3, 5) faces the cradles (dot {r2(adot)} > 0.7)`, adot > 0.7)
			local gy, gi = groundY(arr.Position.X, arr.Position.Z, excludeList())
			L:check(`{label} ground under the arrival point {fmtv(arr.Position)}`, gy ~= nil and gy < arr.Position.Y,
				gi and `{shortName(gi)} top {r1(gy :: number)}` or "hole")
		end
	end
	-- clearance: nothing that is not part of the plot inside the grid + sky box (Build view, placement, tiles) ...
	local zoneA = overlap(org * CFrame.new(0, 60.1, -1), Vector3.new(2 * HALF + 4, 119.8, 2 * HALF + 2), exclude)
	L:check(`{label} clearance: no street/shop/prop part over the {N}x{N} start grid up to 120 studs`, #zoneA == 0, names(zoneA))
	-- ... and on the porch strip (cradles, spawn, visitors); WARN only
	local zoneB = overlap(org * CFrame.new(0, 10.1, HALF + PORCH_DEPTH / 2), Vector3.new(2 * HALF + 4, 19.8, PORCH_DEPTH), exclude)
	if #zoneB > 0 then
		noteWarn(L, `{label} clearance: non-plot parts on the porch strip`, names(zoneB))
	end
	-- Build view camera (plot-relative, as the contract requires) sees the plot centre and corners unblocked
	if next(BUILD_VIEW) == nil then
		noteWarn(L, `{label} Build view: Shared.Land / Tuning not loadable, camera checks skipped`)
	end
	for mode, view in BUILD_VIEW do
		local camPos = org * view.off
		local target = org * view.target
		local hit = workspace:Raycast(camPos, target - camPos, rayParams(exclude))
		L:check(`{label} Build view {mode} camera {fmtv(camPos)} -> plot centre unblocked`, hit == nil, hit and shortName(hit.Instance))
		local inside = overlap(CFrame.new(camPos), Vector3.new(4, 4, 4), exclude)
		L:check(`{label} Build view {mode} camera position is in clear air`, #inside == 0, names(inside))
		local blocked = {}
		for _, cc in { { -HALF, -HALF }, { HALF, -HALF }, { -HALF, HALF }, { HALF, HALF } } do
			local p = org * Vector3.new(cc[1], 0.05, cc[2])
			local h = workspace:Raycast(camPos, (p - camPos) * 0.98, rayParams(exclude))
			if h then
				table.insert(blocked, h.Instance)
			end
		end
		if #blocked > 0 then
			noteWarn(L, `{label} Build view {mode}: a floor corner is hidden from the camera by`, names(blocked))
		end
	end
	-- entrance -> path -> sidewalk: 3-stud columns (three parallel lines, 1 stud apart) from the porch (local z 44) to the
	-- sidewalk (local z 54) with no hole and no step above the kerb limit. Step profiles, not bounding boxes: a sloped
	-- front-path wedge has a bounding box up to the porch top but is walkable. Expect the column at the front path
	-- (STREET_NOTES: 4 wide, centred on the plot, local x 0) to be walkable.
	local clearCols = {}
	local pathOk = false
	for lx = -(HALF - 4), HALF - 4, 4 do
		local ok = true
		for _, dx in { -1, 0, 1 } do
			local pa = fcf * Vector3.new(lx + dx, 0, HALF + PORCH_DEPTH - 2)
			local pb = fcf * Vector3.new(lx + dx, 0, HALF + PORCH_DEPTH + PATH_LEN + 4)
			local pr = stepProfile(pa, pb, excludeList())
			if pr.holes > 0 or pr.maxStep > KERB_MAX + 0.05 then
				ok = false
			end
		end
		if ok then
			table.insert(clearCols, lx)
			if lx == 0 then
				pathOk = true
			end
		end
	end
	L:check(`{label} porch -> front path -> sidewalk walkable in a 3-stud column at the centre (front path, local x 0); walkable columns at local x: {table.concat(clearCols, ",")}`,
		pathOk)
	-- step profile from the porch (local z 40) along the arrival column to the sidewalk (local z 54)
	local ax = if sp and sp:IsA("BasePart") then fcf:PointToObjectSpace((sp.CFrame * ARRIVAL).Position).X else 0
	local a = fcf * Vector3.new(ax, 0, HALF + PORCH_DEPTH - 6)
	local b = fcf * Vector3.new(ax, 0, HALF + PORCH_DEPTH + PATH_LEN + 4)
	local prof = stepProfile(a, b, excludeList())
	-- the arrival point (local x -4.5) is beside the 4-wide front path: whoever lands there must be able to walk off
	L:check(`{label} from the arrival column (local x {r1(ax)}) to the sidewalk: no hole, largest single step {r2(prof.maxStep)} <= {KERB_MAX} (+0.05)`,
		prof.holes == 0 and prof.maxStep <= KERB_MAX + 0.05, prof.where)
end

function QA.geometry(): string
	assert(RunService:IsStudio(), "QA scripts are Studio-only")
	local L = newLog("QA_Neighborhood geometry")
	local w = world()
	if not L:check("G0 Workspace.HAC_World", w ~= nil) then
		return finish(L)
	end
	local plotsFolder = (w :: Instance):FindFirstChild("Plots")
	local list = {}
	for _, p in (plotsFolder and plotsFolder:GetChildren()) or {} do
		if p:IsA("Model") then
			table.insert(list, p)
		end
	end
	L:check("G1 exactly six plot Models under HAC_World.Plots", #list == 6, #list)
	local byN, dupes = {}, {}
	for _, p in list do
		local attr = p:GetAttribute("PlotNumber")
		local nameN = tonumber(string.match(p.Name, "^Plot(%d+)$"))
		L:check(`G1 {p.Name} has PlotNumber {tostring(attr)} matching its name`, type(attr) == "number" and attr == nameN)
		local n = plotNumber(p)
		if n then
			if byN[n] then
				table.insert(dupes, n)
			end
			byN[n] = p
		end
		if RunService:IsRunning() then
			L:line(`  {p.Name} OwnerUserId={tostring(p:GetAttribute("OwnerUserId"))}`)
		else
			L:check(`G1 {p.Name} OwnerUserId = 0 in Edit`, p:GetAttribute("OwnerUserId") == 0, p:GetAttribute("OwnerUserId"))
		end
	end
	L:check("G1 plot numbers 1..6 each once", #dupes == 0 and byN[1] and byN[2] and byN[3] and byN[4] and byN[5] and byN[6], #dupes)
	for n = 1, 6 do
		local p = byN[n]
		if p then
			L:section(`G2 Plot{n} (expected centre x {LAYOUT[n].x}, z {LAYOUT[n].z}, entrance {fmtv(LAYOUT[n].porch)})`)
			checkPlot(L, p, `Plot{n}`, LAYOUT[n])
		end
	end
	-- Economy pass: the Mayor plot is gone (its absence is the pass); the east end is the leaderboard plaza
	L:section("G3 no Mayor plot; leaderboard plaza at the east end")
	L:check("G3 HAC_World.MayorPlot absent (Mayor removed)", mayorPlot() == nil)
	local mayorBits = {}
	for _, d in (w :: Instance):GetDescendants() do
		if string.find(d.Name, "Mayor") or d:GetAttribute("IsMayor") ~= nil then
			table.insert(mayorBits, d)
		end
	end
	L:check("G3 nothing named Mayor / with IsMayor anywhere in HAC_World", #mayorBits == 0, names(mayorBits))
	local plaza = (w :: Instance):FindFirstChild("Plaza")
	if L:check("G3 HAC_World.Plaza", plaza ~= nil) then
		local pad = (plaza :: Instance):FindFirstChild("PlazaPad")
		L:check("G3 PlazaPad spans x 158..192 (east of the street end, flush top 0.4)", pad and pad:IsA("BasePart")
			and math.abs(pad.Position.X - pad.Size.X / 2 - 158) < 0.6 and math.abs(pad.Position.X + pad.Size.X / 2 - 192) < 0.6
			and math.abs(pad.Position.Y + pad.Size.Y / 2 - 0.4) < 0.05, pad and fmtv(pad.Position))
		for _, bn in { "Board_Charm", "Board_Coins" } do
			local b = (plaza :: Instance):FindFirstChild(bn)
			local panel = b and b:FindFirstChild("Panel")
			-- the board's Front face looks WEST (-X), towards the street
			L:check(`G3 {bn}.Panel front faces west (-X)`, panel and panel:IsA("BasePart") and panel.CFrame.LookVector.X < -0.99,
				panel and fmtv(panel.CFrame.LookVector))
		end
		L:check("G3 PlazaSpawn present", (plaza :: Instance):FindFirstChild("PlazaSpawn") ~= nil)
	end

	L:section("G4 gaps between neighbouring plots (Floor edges; contract >= 20)")
	for _, row in { { 1, 2, 3 }, { 4, 5, 6 } } do
		for i = 1, 2 do
			local a, b = byN[row[i]], byN[row[i + 1]]
			local fa, fb = a and floorOf(a), b and floorOf(b)
			if fa and fb then
				local gap = (fb.Position.X - fb.Size.X / 2) - (fa.Position.X + fa.Size.X / 2)
				L:check(`G4 Plot{row[i]} -> Plot{row[i + 1]} gap {r1(gap)} >= 20`, gap >= 20 - 0.01)
			end
		end
	end

	L:section("G5 street and shop containers")
	local street = (w :: Instance):FindFirstChild("Street")
	local shop = (w :: Instance):FindFirstChild("Shop")
	local plazaC = (w :: Instance):FindFirstChild("Plaza")
	L:check("G5 HAC_World.Street", street ~= nil)
	L:check("G5 HAC_World.Shop", shop ~= nil)
	for _, child in { "Road", "Lanes", "Median", "Sidewalks", "Crossings", "Arrows", "Props" } do
		local found = street and street:FindFirstChild(child)
		if child == "Crossings" or child == "Sidewalks" or child == "Road" then
			L:check(`G5 Street.{child}`, found ~= nil)
		elseif not found then
			noteWarn(L, `G5 Street.{child} missing (contract names it)`)
		end
	end
	local newParts, unanchored, invisible, forbidden, texts = 0, {}, {}, {}, {}
	for _, root in { street, shop, plazaC } do
		for _, d in (root and root:GetDescendants()) or {} do
			if d:IsA("BasePart") then
				newParts += 1
				if not d.Anchored then
					table.insert(unanchored, d)
				end
				-- M15 PB ST2: "<piece>_Collider" = the deliberate invisible post / trunk of a street_v1 lamp, tree or sign
				-- post (the meshes collide with nothing): not an invisible wall
				-- M15 PB SK2 (R15-58, added by the lead at the merge): attribute Guard = true marks the deliberate
				-- invisible guards that keep players out of the sellers' strip (Shop.CounterGuard*, Garden.BoothGuard)
				if d.CanCollide and d.Transparency >= 0.9 and string.sub(d.Name, -9) ~= "_Collider" and d:GetAttribute("Guard") ~= true then
					table.insert(invisible, d)
				end
			elseif d:IsA("ProximityPrompt") or d:IsA("ClickDetector") or d:IsA("TextBox") then
				table.insert(forbidden, d)
			elseif d:IsA("TextLabel") or d:IsA("TextButton") then
				table.insert(texts, `"{d.Text}"`)
			end
		end
	end
	L:check(`G5 Street + Shop + Plaza parts {newParts} <= {MAX_NEW_PARTS}`, newParts <= MAX_NEW_PARTS)
	L:check("G5 every Street/Shop/Plaza part anchored", #unanchored == 0, names(unanchored))
	L:check("G5 no ProximityPrompt / ClickDetector / TextBox in Street, Shop or Plaza (prompts are client-drawn, no free text)", #forbidden == 0, names(forbidden))
	if #invisible > 0 then
		noteWarn(L, "G5 invisible colliding parts (possible invisible walls)", names(invisible, 10))
	end
	L:line(`  texts: {table.concat(texts, " ")}`)
	local allText = table.concat(texts, " ")
	L:check("G5 street-name sign reads \"Maple Lane\"", string.find(allText, "Maple Lane", 1, true) ~= nil)
	-- economy pass: the shop is OPEN ("Egg Shop" sign, "Today's eggs" board); the "Closed" sign is gone
	L:check("G5 shop shows a preset \"Egg Shop\" sign", string.find(allText, "Egg Shop", 1, true) ~= nil)
	L:check("G5 shop shows the \"In stock now\" stock board header", string.find(allText, "In stock now", 1, true) ~= nil)
	L:check("G5 no \"Closed\" sign any more", string.find(allText, "Closed", 1, true) == nil)
	-- themes pass: the progress board is "City Level" (City Charm is gone from every player-facing text)
	L:check("G5 plaza titles \"City Level\" / \"Coins Earned\" / \"Town Board\"", string.find(allText, "City Level", 1, true) ~= nil
		and string.find(allText, "City Charm", 1, true) == nil
		and string.find(allText, "Coins Earned", 1, true) ~= nil and string.find(allText, "Town Board", 1, true) ~= nil)
	-- M15 PB ST2 (plan 3.1): the lamp table: 14 mirrored pairs (28 posts), each with one PointLight "Light" in its
	-- lantern, no shadows; no doubled post; the 8 gap-park bollards all lit (was 20 posts / 4 lights and 4 of 8 bollards)
	local posts, lit = {}, 0
	for _, root in { street, plazaC } do
		for _, d in (root and root:GetDescendants()) or {} do
			if d:IsA("Model") and string.match(d.Name, "Lamp%d%d_[NS]$") then
				local x, z = d:GetPivot().Position.X, d:GetPivot().Position.Z
				table.insert(posts, { name = d.Name, x = x, z = z })
				local l = d:FindFirstChild("Light", true)
				if l and l:IsA("PointLight") and not l.Shadows then
					lit += 1
				end
			end
		end
	end
	local untwinned, close = {}, {}
	for i, a in posts do
		local twin = false
		for j, b in posts do
			if i ~= j and math.abs(a.x - b.x) < 0.05 and math.abs(a.z + b.z) < 0.05 then
				twin = true
			end
			if j > i and math.sqrt((a.x - b.x) ^ 2 + (a.z - b.z) ^ 2) < 12 then
				table.insert(close, a.name .. "/" .. b.name)
			end
		end
		if not twin then
			table.insert(untwinned, a.name)
		end
	end
	L:check(`G5 street lamps: {#posts} posts = 28 (14 mirrored pairs)`, #posts == 28)
	L:check(`G5 street lamps: {lit} of {#posts} carry one shadowless PointLight "Light"`, lit == #posts and #posts > 0)
	L:check("G5 street lamps: every post has its twin at the same x across the street", #untwinned == 0, table.concat(untwinned, ", "))
	L:check("G5 street lamps: no two posts within 12 studs (no doubled posts)", #close == 0, table.concat(close, ", "))
	local land = (w :: Instance):FindFirstChild("Landscape")
	local gaps = land and land:FindFirstChild("Gaps", true)
	local bollards, bollardLit = 0, 0
	for _, d in (gaps and gaps:GetChildren()) or {} do
		if string.match(d.Name, "^Bollard%d+_%d+_Glow$") then
			bollards += 1
			bollardLit += if d:FindFirstChildOfClass("PointLight") then 1 else 0
		end
	end
	if gaps then
		L:check(`G5 gap-park bollards: {bollardLit} of {bollards} lit (8 of 8)`, bollards == 8 and bollardLit == 8)
	end
	-- M15 PB ST3 (QB2 F1; fix round 2, RE1 N-f): every LOW median piece (hedge, planter, nose planter, accent) has its
	-- invisible box collider standing on the piece's foot, NO TALLER THAN THE PIECE (its attribute PieceHeight, the
	-- manifest height BuildStreet writes: the meshes are SpecialMeshes, so their size is not readable here) and centred
	-- within 3 studs of the piece
	local props = street and street:FindFirstChild("Props")
	local low, boxed, bad = 0, 0, {}
	for _, d in (props and props:GetChildren()) or {} do
		local kind = d:IsA("Model") and string.match(d.Name, "^Median(%a+)%d+$")
		if kind and kind ~= "Tree" then
			low += 1
			local c = (props :: Instance):FindFirstChild(d.Name .. "_Collider")
			local foot = (d :: Model):GetPivot().Position
			local ph = d:GetAttribute("PieceHeight")
			local ok = false
			if c and c:IsA("BasePart") and c.CanCollide and c.Transparency >= 1 and type(ph) == "number" then
				local bottom, top = c.Position.Y - c.Size.Y / 2, c.Position.Y + c.Size.Y / 2
				ok = math.abs(bottom - foot.Y) < 0.05 and top <= foot.Y + ph + 0.01 and flat(c.Position - foot).Magnitude <= 3
			end
			if ok then
				boxed += 1
			else
				table.insert(bad, d.Name)
			end
		end
	end
	L:check(`G5 median low pieces: {boxed} of {low} have an invisible box collider no taller than the piece`, low > 0 and boxed == low, table.concat(bad, ", "))
	-- M15 PB ST3 fix round 2 (R15-53: crossing bollards ON): 8 lit crossing bollards; street + plaza PointLights = 28 posts
	-- + 8 blade lights + 4 fingerpost lights + 8 crossing bollards = 48 (56 at night with the 8 gap-park bollards)
	local cb, cbLit, streetLights = 0, 0, 0
	for _, d in (props and props:GetChildren()) or {} do
		if d:IsA("Model") and string.match(d.Name, "^CrossingBollard_%a+$") then
			cb += 1
			cbLit += if d:FindFirstChild("Light", true) then 1 else 0
		end
	end
	for _, root in { street, plazaC } do
		for _, d in (root and root:GetDescendants()) or {} do
			if d:IsA("PointLight") then
				streetLights += 1
			end
		end
	end
	L:check(`G5 crossing bollards: {cbLit} of {cb} lit (8 of 8)`, cb == 8 and cbLit == 8)
	L:check(`G5 street + plaza PointLights: {streetLights} = 48 (28 posts, 8 blade, 4 fingerpost, 8 crossing bollards)`, streetLights == 48)
	local wholeWorldParts = 0
	for _, d in (w :: Instance):GetDescendants() do
		if d:IsA("BasePart") then
			wholeWorldParts += 1
		end
	end
	L:line(`  HAC_World BaseParts total {wholeWorldParts} (plots incl. rendered items + street + shop)`)

	L:section(`G6 crossings (x {table.concat(CROSSINGS, ", ")}): floored, flush, no walls, kerbs <= 0.6`)
	local ex = excludeList()
	for _, cx in CROSSINGS do
		local prof = stepProfile(Vector3.new(cx, 0, SIDEWALK_N), Vector3.new(cx, 0, SIDEWALK_S), ex)
		L:check(`G6 crossing x={cx}: sidewalk -> lanes -> median gap -> lanes -> sidewalk, no hole, largest step {r2(prof.maxStep)} <= {KERB_MAX}`,
			prof.holes == 0 and prof.maxStep <= KERB_MAX + 0.05, prof.where)
		local mid, midInst = groundY(cx, 0, ex)
		L:check(`G6 crossing x={cx}: median gap flush at z = 0 (top {mid and r2(mid) or "hole"} <= 0.65)`, mid ~= nil and (mid :: number) <= 0.65,
			midInst and shortName(midInst))
		for _, side in { -1, 1 } do
			local walk, lane = groundY(cx, side * 19, ex), groundY(cx, side * 9, ex)
			if walk and lane then
				L:check(`G6 crossing x={cx} kerb {if side < 0 then "north" else "south"}: sidewalk {r2(walk)} - lane {r2(lane)} <= {KERB_MAX}`,
					walk - lane <= KERB_MAX + 0.05)
			end
		end
		local wall = overlap(CFrame.new(cx, 4.35, 0), Vector3.new(6, 7.3, 46), ex, true)
		L:check(`G6 crossing x={cx}: nothing colliding from 0.7 to 8 studs up across the 6-wide corridor z -23..23`, #wall == 0, names(wall))
		local stripes = 0
		local cross = street and street:FindFirstChild("Crossings")
		for _, d in (cross and cross:GetDescendants()) or {} do
			if d:IsA("BasePart") and math.abs(d.Position.X - cx) <= CROSS_HALF + 1 and math.abs(d.Position.Z) <= 16 then
				stripes += 1
			end
		end
		L:check(`G6 crossing x={cx}: Street.Crossings has parts there ({stripes})`, stripes > 0)
	end
	local medY = groundY(0, 0, ex)
	L:line(`  median top at x 0, z 0 (between crossings): {medY and r2(medY) or "hole"} (contract: raised 0.6)`)

	L:section("G7 shop (centre near x -168, z 0, storefront facing +X), plaza, wayfinding posts")
	if shop then
		local pv = if shop:IsA("Model") then shop:GetPivot() else nil
		local cf, size
		local okBB = pcall(function()
			if shop:IsA("Model") then
				cf, size = shop:GetBoundingBox()
			end
		end)
		local centre = (cf and cf.Position) or (pv and pv.Position)
		if not centre then
			local sum, k = Vector3.zero, 0
			for _, d in shop:GetDescendants() do
				if d:IsA("BasePart") then
					sum += d.Position
					k += 1
				end
			end
			centre = if k > 0 then sum / k else nil
		end
		if centre then
			local near = math.abs(centre.X - SHOP.x) <= 12 and math.abs(centre.Z - SHOP.z) <= 12
			if near then
				L:check(`G7 shop centre {fmtv(centre)} within 12 studs of (-168, 0)`, true)
			else
				noteWarn(L, `G7 shop centre {fmtv(centre)} is more than 12 studs from (-168, 0)`, if okBB then size and fmtv(size) else "no bounding box")
			end
			local front = nil
			for _, d in shop:GetDescendants() do
				if d:IsA("BasePart") and (string.find(d.Name, "Storefront") or string.find(d.Name, "Shutter")) then
					front = d
					break
				end
			end
			if front then
				L:check(`G7 storefront ({front.Name}) on the +X side of the shop centre`, front.Position.X > centre.X, fmtv(front.Position))
			else
				noteWarn(L, "G7 no Shop part named *Storefront* or *Shutter*: storefront side not checked automatically")
			end
		end
	end
	local plaza = shop and shop:FindFirstChild("Plaza", true)
	if plaza and plaza:IsA("BasePart") then
		L:line(`  shop plaza part {shortName(plaza)} at {fmtv(plaza.Position)} (used by reachability())`)
	else
		noteWarn(L, `G7 no Shop.Plaza part: reachability() uses the ASSUMED plaza point {fmtv(PLAZA_DEFAULT)}`)
	end
	-- numbered entrance posts: a text "n" / "Plot n" near plot n's entrance
	local posts = {}
	for _, d in (w :: Instance):GetDescendants() do
		if d:IsA("TextLabel") then
			local num = tonumber(string.match(d.Text, "^%s*(%d+)%s*$") or string.match(d.Text, "^%s*Plot%s*(%d+)"))
			local gui = d:FindFirstAncestorWhichIsA("LayerCollector")
			local part = gui and ((gui :: any).Adornee or gui.Parent)
			if num and part and part:IsA("BasePart") then
				table.insert(posts, { n = num, pos = part.Position, name = shortName(part) })
			end
		end
	end
	for n = 1, 6 do
		local p = byN[n]
		local f = p and floorOf(p)
		local found = nil
		if f then
			for _, post in posts do
				local lp = f.CFrame:PointToObjectSpace(post.pos)
				if post.n == n and math.abs(lp.X) <= HALF + 6 and lp.Z >= HALF and lp.Z <= HALF + PORCH_DEPTH + PATH_LEN + 8 then
					found = post
				end
			end
		end
		L:check(`G7 Plot{n}: numbered post "{n}" at its entrance`, found ~= nil, `{#posts} numbered texts in HAC_World`)
	end
	-- M15 PB SG2 fix round 1 (lead R15-50 A / E): the plot sign hangs on a street lamp (no pole of its own), the number is
	-- a blade, and the sign sizes / places the roll-out relies on are still there (a revert of BuildWorld / BuildStreet
	-- fails these lines)
	local lampAt = {}
	local props = w:FindFirstChild("Street") and w.Street:FindFirstChild("Props")
	for _, c in (props and props:GetChildren()) or {} do
		if c:IsA("Model") and string.match(c.Name, "^Lamp%d+_[NS]$") then
			table.insert(lampAt, c:GetPivot().Position)
		end
	end
	for n = 1, 6 do
		local p = byN[n]
		local post = p and p:FindFirstChild("EntrancePost")
		local collar = post and post:FindFirstChild("LampCollar")
		local best = math.huge
		if collar and collar:IsA("BasePart") then
			for _, l in lampAt do
				best = math.min(best, Vector2.new(l.X - collar.Position.X, l.Z - collar.Position.Z).Magnitude)
			end
		end
		L:check(`G7 Plot{n}: plot sign hangs on a street lamp (collar within 0.2 of a lamp post)`, best <= 0.2,
			if collar then string.format("nearest lamp %.2f of %d", best, #lampAt) else "no EntrancePost.LampCollar")
		local np = post and post:FindFirstChild("NamePlate")
		L:check(`G7 Plot{n}: name plate above heads (lower edge at world y 7.5 or higher, SG2 fix round 2)`, np and np:IsA("BasePart")
			and np.Position.Y - np.Size.Y / 2 >= 7.49, np and string.format("lower edge %.2f", np.Position.Y - np.Size.Y / 2))
		local nb = post and post:FindFirstChild("NumberBoard")
		L:check(`G7 Plot{n}: number on a blade (NumberBoard 0.3 thick), no pole of its own`, nb and nb:IsA("BasePart")
			and math.abs(nb.Size.X - 0.3) < 0.01 and post:FindFirstChild("Pole") == nil, nb and tostring(nb.Size))
	end
	local shopM = w:FindFirstChild("Shop")
	local stockB = shopM and shopM:FindFirstChild("StockBoard")
	L:check("G7 stock board is the 12 x 9.4 notice board at z -19 on two legs (SG2 fix round 1)", stockB and stockB:IsA("BasePart")
		and stockB.Size.Z >= 11.99 and stockB.Size.Y >= 9.39 and math.abs(stockB.Position.Z + 19) < 0.05
		and shopM:FindFirstChild("StockBoardLegW") ~= nil and shopM:FindFirstChild("StockBoardLegE") ~= nil, stockB and `{stockB.Size} at {stockB.Position}`)
	local gs = w:FindFirstChild("GardenSign", true)
	L:check("G7 Garden Stall board on the booth's top bar (lower edge >= 8.6)", gs and gs:IsA("BasePart") and gs.Position.Y - gs.Size.Y / 2 >= 8.6,
		gs and tostring(gs.Position))
	return finish(L)
end

---------------------------------------------------------------------------------------------- reachability()
local AGENT = { AgentRadius = 2, AgentHeight = 5, AgentCanJump = false, AgentCanClimb = false, WaypointSpacing = 4 }
local AGENT_CLEAR = AGENT.AgentHeight + 1 -- free air needed above a probe point

-- The plaza probe must stand ON the plaza, clear of anything above it: the shop awning (CanCollide, Y ~9.6) overhangs the
-- plaza centre, so a downward ray from there lands on the awning roof (old defect: 14 false FAILs). Scan the plaza top on a
-- 1-stud grid and take the sample nearest the plaza centre whose downward ray hits the plaza part itself and that has
-- AgentHeight + 1 of free air above it. Nothing is relaxed: if no such sample exists the probe falls back to the centre
-- (and the routes fail as before).
-- M15 PB ST3 (QB2 N8): the scan below went stale when SK1 moved the counter out (its point x -276.5 lies 0.6 from the
-- counter top, inside the agent's 2-stud radius: 14 NoPath FAILs while the shop was reached by real input). The target is
-- now where a shopper really stands: Shop.ShopSpawn, the Visit "shop" arrival in front of the counter (it moves with the
-- shop recipe); the scan stays as the fallback when a shop has no ShopSpawn.
local function plazaPoint(): (Vector3, string)
	local w = world()
	local shop = w and w:FindFirstChild("Shop")
	local spawn = shop and shop:FindFirstChild("ShopSpawn")
	if spawn and spawn:IsA("BasePart") then
		return spawn.Position + Vector3.new(0, 3, 0), "Shop.ShopSpawn (the Visit shop arrival in front of the counter)"
	end
	local plaza = shop and shop:FindFirstChild("Plaza", true)
	if plaza and plaza:IsA("BasePart") then
		local cf, size = plaza.CFrame, plaza.Size
		local best, bestD = nil, math.huge
		local ex = excludeList()
		for lx = -size.X / 2 + 2.5, size.X / 2 - 2.5, 1 do
			for lz = -size.Z / 2 + 2.5, size.Z / 2 - 2.5, 1 do
				local p = cf:PointToWorldSpace(Vector3.new(lx, size.Y / 2, lz))
				local y, inst = groundY(p.X, p.Z, ex)
				if inst == plaza and y and math.abs(y - p.Y) < 0.2 then
					local above = workspace:Raycast(Vector3.new(p.X, y + 0.05, p.Z), Vector3.new(0, AGENT_CLEAR, 0), rayParams(ex, false, true))
					local d = flat(p - plaza.Position).Magnitude
					if not above and d < bestD then
						best, bestD = Vector3.new(p.X, y + 3, p.Z), d
					end
				end
			end
		end
		if best then
			local top = plaza.Position + Vector3.new(0, size.Y / 2 + 0.05, 0)
			local cover = workspace:Raycast(top, Vector3.new(0, 40, 0), rayParams(ex, false, true))
			local what = if cover then `{shortName(cover.Instance)} at Y {r1(cover.Position.Y)}` else "open sky"
			return best, `Shop.Plaza, nearest clear sample to the centre ({r1(bestD)} studs off; above the centre: {what})`
		end
		return plaza.Position + Vector3.new(0, 3, 0), "Shop.Plaza centre (NO clear sample found)"
	end
	for _, d in (shop and shop:GetDescendants()) or {} do
		if d:IsA("BasePart") and (string.find(d.Name, "Storefront") or string.find(d.Name, "Shutter")) then
			return Vector3.new(d.Position.X + 8, 3, d.Position.Z), `8 studs +X of {d.Name}`
		end
	end
	return PLAZA_DEFAULT, "ASSUMED default"
end

local function groundPoint(p: Vector3): Vector3
	local y = groundY(p.X, p.Z, excludeList())
	return if y then Vector3.new(p.X, y + 3, p.Z) else p
end

local function computePath(a: Vector3, b: Vector3, agent: any): any
	local PFS = game:GetService("PathfindingService")
	local path = PFS:CreatePath(agent)
	local ok, err = pcall(function()
		path:ComputeAsync(a, b)
	end)
	if not ok then
		return { status = "error " .. tostring(err), wps = {}, len = 0, jumps = 0, cross = {}, endGap = math.huge }
	end
	local wps = path:GetWaypoints()
	local len, jumps, cross = 0, 0, {}
	for k, wp in wps do
		if wp.Action == Enum.PathWaypointAction.Jump then
			jumps += 1
		end
		if k > 1 then
			local p0, p1 = wps[k - 1].Position, wp.Position
			len += (p1 - p0).Magnitude
			if k > 2 and k < #wps - 1 and (p0.Z < 0) ~= (p1.Z < 0) then
				local t = p0.Z / (p0.Z - p1.Z)
				local x = p0.X + (p1.X - p0.X) * t
				if x >= STREET_X0 and x <= STREET_X1 then
					table.insert(cross, x)
				end
			end
		end
	end
	local endGap = if #wps > 0 then flat(wps[#wps].Position - b).Magnitude else math.huge
	return { status = path.Status.Name, wps = wps, len = len, jumps = jumps, cross = cross, endGap = endGap }
end

local function waitMove(hum: Humanoid, timeout: number): boolean
	local done, reached = false, false
	local conn = hum.MoveToFinished:Connect(function(r)
		done, reached = true, r
	end)
	local t0 = os.clock()
	while not done and os.clock() - t0 < timeout do
		task.wait(0.05)
	end
	conn:Disconnect()
	return reached
end

function QA.reachability(opts: any?): string
	local o = opts or {}
	local L = playLog("QA_Neighborhood reachability")
	local plots = plotMap()
	local points = {}
	for n = 1, 6 do
		local p = plots[n]
		local arr = p and arrivalCF(p)
		if L:check(`R0 Plot{n} has a Spawn (arrival point)`, arr ~= nil) then
			table.insert(points, { label = `Plot{n} porch`, pos = groundPoint((arr :: CFrame).Position) })
		end
	end
	-- economy pass: no Mayor plot; the east point is the leaderboard plaza (PlazaSpawn on PlazaPad)
	local plazaM = world() and (world() :: Instance):FindFirstChild("Plaza")
	local pspawn = plazaM and plazaM:FindFirstChild("PlazaSpawn")
	local marr: CFrame? = if pspawn and pspawn:IsA("BasePart") then pspawn.CFrame else nil
	if L:check("R0 leaderboard plaza has a PlazaSpawn", marr ~= nil) then
		table.insert(points, { label = "Leaderboard plaza", pos = groundPoint((marr :: CFrame).Position) })
	end
	local pz, how = plazaPoint()
	table.insert(points, { label = "Shop plaza", pos = groundPoint(pz) })
	L:line(`shop plaza point {fmtv(pz)} ({how})`)
	for _, pt in points do
		L:line(`  {pt.label}: {fmtv(pt.pos)}`)
	end

	L:section("R1 PathfindingService, every ordered pair (both directions), agent radius 2, height 5, NO jumping")
	local failures = 0
	for i, a in points do
		for j, b in points do
			if i ~= j then
				local res = computePath(a.pos, b.pos, AGENT)
				local crossTxt = {}
				local jay = {}
				for _, x in res.cross do
					table.insert(crossTxt, r1(x))
					local nearX = false
					for _, c in CROSSINGS do
						if math.abs(x - c) <= CROSS_HALF + 2 then
							nearX = true
						end
					end
					if not nearX then
						table.insert(jay, r1(x))
					end
				end
				local straight = flat(b.pos - a.pos).Magnitude
				local ok = res.status == "Success" and res.endGap <= 4
				if not ok then
					failures += 1
					-- diagnose: does it work when jumping is allowed? (then a step is above walkable height)
					local agentJ = table.clone(AGENT)
					agentJ.AgentCanJump = true
					local rj = computePath(a.pos, b.pos, agentJ)
					L:line(`  retry with jumping allowed: {rj.status}, jumps {rj.jumps}`)
				end
				L:check(`R1 {a.label} -> {b.label}: {res.status} len {r1(res.len)} (straight {r1(straight)}) wps {#res.wps} median-crossings x [{table.concat(crossTxt, ", ")}]`, ok,
					`end gap {r1(res.endGap)}`)
				if #jay > 0 then
					noteWarn(L, `R1 {a.label} -> {b.label} crosses the median away from a crosswalk at x {table.concat(jay, ", ")}`)
				end
				task.wait()
			end
		end
	end
	L:line(`paths failed: {failures}`)

	if o.walk then
		L:section("R2 walk: server-driven Humanoid:MoveTo along a computed path (scripted, NOT real input)")
		local char = L.player.Character
		local hum = char and char:FindFirstChildOfClass("Humanoid")
		local hrp = hrpOf(L.player)
		local from = plots[o.walk.from or 2]
		local target: Vector3? = nil
		local tlabel = ""
		if o.walk.to == "shop" then
			target, tlabel = groundPoint(pz), "Shop plaza"
		elseif o.walk.to == "plaza" or o.walk.to == "mayor" then
			target, tlabel = marr and groundPoint((marr :: CFrame).Position), "Leaderboard plaza"
		else
			local tp = plots[o.walk.to or 5]
			local ta = tp and arrivalCF(tp)
			target, tlabel = ta and groundPoint(ta.Position), `Plot{o.walk.to or 5} porch`
		end
		if L:check("R2 character, start plot and target present", hum and hrp and from and arrivalCF(from) and target) then
			local h = hum :: Humanoid
			L:check(`R2 WalkSpeed {h.WalkSpeed} > 0 (Build view / Plot view closed on the client)`, h.WalkSpeed > 0)
			char:PivotTo(arrivalCF(from) :: CFrame)
			task.wait(1)
			local res = computePath((hrp :: BasePart).Position, target :: Vector3, AGENT)
			L:line(`path Plot{o.walk.from or 2} -> {tlabel}: {res.status}, {#res.wps} waypoints, len {r1(res.len)}`)
			local t0, stuck = os.clock(), nil
			local timeout = o.walk.timeout or 120
			for k, wp in res.wps do
				if k > 1 then
					h:MoveTo(wp.Position)
					if not waitMove(h, 3) then
						h:MoveTo(wp.Position) -- one retry
						if not waitMove(h, 3) then
							stuck = `waypoint {k}/{#res.wps} {fmtv(wp.Position)}; character at {fmtv((hrp :: BasePart).Position)}`
							break
						end
					end
				end
				if os.clock() - t0 > timeout then
					stuck = `timeout {timeout} s at waypoint {k}`
					break
				end
			end
			local gap = flat((hrp :: BasePart).Position - (target :: Vector3)).Magnitude
			L:check(`R2 walked Plot{o.walk.from or 2} -> {tlabel} in {r1(os.clock() - t0)} s, ends {r1(gap)} studs from the target (<= 6), never stuck`,
				stuck == nil and gap <= 6, stuck)
			L:line("If the default controls cancel a server MoveTo (character never moves), run QA.CLIENT_WALK in the client context instead.")
			L:req("Visit", { target = "home" })
		end
	end
	return finish(L)
end

---------------------------------------------------------------------------------------------- slots()
local function findItem(plot: Instance, x: number, z: number): Model?
	local items = plot:FindFirstChild("Items")
	for _, m in (items and items:GetChildren()) or {} do
		if m:IsA("Model") and m:GetAttribute("CellX") == x and m:GetAttribute("CellZ") == z then
			return m
		end
	end
	return nil
end

-- every rendered model: world pivot vs Floor.CFrame maths; plot-local signature (must match across slots)
local function renderSig(plot: Model): any
	local floor = floorOf(plot) :: BasePart
	local org = originOf(floor)
	local pd = porchDir(floor)
	local entries, mism, starSum, rot0Front, firstWorldLook, models = {}, {}, 0, 0, nil, 0
	for _, fname in { "Items", "Decor" } do
		local folder = plot:FindFirstChild(fname)
		for _, m in (folder and folder:GetChildren()) or {} do
			if m:IsA("Model") then
				models += 1
				local id = m:GetAttribute("BuildingId") or m:GetAttribute("DecorId") or m.Name
				local x, z, r = m:GetAttribute("CellX"), m:GetAttribute("CellZ"), m:GetAttribute("Rot") or 0
				local pv = m:GetPivot()
				if type(x) == "number" and type(z) == "number" then
					local want = org * CFrame.new(cellToLocal(x, z)) * CFrame.Angles(0, r * math.pi / 2, 0)
					local dp = (pv.Position - want.Position).Magnitude
					local dl = pv.LookVector:Dot(want.LookVector)
					if dp > 0.05 or dl < 0.999 then
						table.insert(mism, `{id}@{x},{z} off {r2(dp)} look {r2(dl)}`)
					end
					-- Rot 0: the model's front (pivot local +Z, the placeholder door side / turned art) faces the porch
					if r == 0 and pv:VectorToWorldSpace(Vector3.new(0, 0, 1)):Dot(pd) < 0.99 then
						rot0Front += 1
					end
				end
				if fname == "Items" then
					starSum += m:GetAttribute("Stars") or 0
					firstWorldLook = firstWorldLook or pv.LookVector
				end
				local l = org:ToObjectSpace(pv)
				table.insert(entries, `{fname} {id}@{tostring(x)},{tostring(z)} r{r} stars={tostring(m:GetAttribute("Stars"))} `
					.. `local=({r2(l.X)},{r2(l.Y)},{r2(l.Z)}) look=({r2(l.LookVector.X)},{r2(l.LookVector.Z)})`)
			end
		end
	end
	local cr = plot:FindFirstChild("Cradles")
	for i = 1, 3 do
		local c = cr and cr:FindFirstChild("Cradle" .. i)
		local base = c and ((c :: any).PrimaryPart or c:FindFirstChild("Base"))
		if base and base:IsA("BasePart") then
			local l = org:PointToObjectSpace(base.Position)
			table.insert(entries, `Cradle{i} local=({r2(l.X)},{r2(l.Y)},{r2(l.Z)}) unlocked={tostring(c:GetAttribute("Unlocked"))}`)
		end
	end
	table.sort(entries)
	return { text = table.concat(entries, "\n"), list = entries, mism = mism, stars = starSum, rot0Front = rot0Front, worldLook = firstWorldLook, models = models }
end

local function firstDiff(a: { string }, b: { string }): string
	for i = 1, math.max(#a, #b) do
		if a[i] ~= b[i] then
			return `#{i}: slot1 [{a[i] or "-"}] vs [{b[i] or "-"}]`
		end
	end
	return ""
end

local function checkModelAt(L: any, plot: Model, x: number, z: number, label: string)
	local m = findItem(plot, x, z)
	if not L:check(`{label}: model at cell ({x},{z})`, m ~= nil) then
		return
	end
	local r = (m :: Model):GetAttribute("Rot") or 0
	local want = cellCF(plot, x, z, r)
	local pv = (m :: Model):GetPivot()
	L:check(`{label}: pivot = Floor.CFrame * (0, 0.5, 0) * cellToLocal({x},{z}) * rot {r}`,
		(pv.Position - want.Position).Magnitude < 0.05 and pv.LookVector:Dot(want.LookVector) > 0.999, fmtv(pv.Position))
end

function QA.slots(opts: any?): string
	local o = opts or {}
	local L = playLog("QA_Neighborhood slots")
	local plots = plotMap()
	local start = ownPlot(L)
	local startN = start and plotNumber(start)
	L:line(`player {L.player.UserId} starts on {start and start.Name or "no plot"}`)
	for n = 1, 6 do
		local p = plots[n]
		local owner = p and p:GetAttribute("OwnerUserId")
		if p and owner ~= 0 and owner ~= L.player.UserId then
			noteWarn(L, `Plot{n} is owned by {tostring(owner)}: assignPlot({n}) may be refused (run QA.cleanup / clearPlot first)`)
		end
	end
	local probe = dbg(L, "assignPlot", 1)
	if type(probe) == "table" and probe.err == "unknown_debug_cmd" then
		L:line("SKIP slots(): Game.debug.assignPlot is not there yet (worker N2 adds it). Nothing was changed.")
		return finish(L)
	end
	local fixtures = o.fixtures or { "post_tutorial", "maple_lane" }
	local sigs = {}
	for n = 1, 6 do
		L:section(`S{n} slot {n} ({if n <= 3 then "top row, entrance +Z" else "bottom row, rotated 180, entrance -Z"})`)
		local res = if n == 1 then probe else dbg(L, "assignPlot", n)
		task.wait(0.2)
		local own = ownPlot(L)
		local owners = 0
		for _, p in plots do
			if p:GetAttribute("OwnerUserId") == L.player.UserId then
				owners += 1
			end
		end
		if not L:check(`S{n} assignPlot({n}) [Studio-only fixture] -> the player owns Plot{n} and only that plot`,
			own ~= nil and plotNumber(own :: Model) == n and owners == 1, Lib.json(res)) then
			continue
		end
		local plot = own :: Model
		L:req("Visit", { target = "home" })
		checkArrival(L, plot, `S{n} spawn/home`)
		for _, fx in fixtures do
			local lr = dbg(L, "loadFixture", fx)
			local e, s = lr and lr.expect, lr and lr.state
			if not L:check(`S{n} {fx} loads [Studio-only fixture]`, lr and lr.ok and e and s, lr and lr.err) then
				continue
			end
			task.wait(0.2)
			L:check(`S{n} {fx}: City Charm {e.joy} (state.joy.total {s.joy.total}), {e.unlocked} cradles`, s.joy.total == e.joy and s.cradles.unlocked == e.unlocked)
			local sig = renderSig(plot)
			local prof = L:profile()
			local want = #(prof.plot.items or {}) + #(prof.plot.decor or {})
			L:check(`S{n} {fx}: {want} models rendered at Floor.CFrame maths (world positions + rotation)`, #sig.mism == 0 and sig.models == want,
				`{#sig.mism} off: {table.concat(sig.mism, "; ")}`)
			L:check(`S{n} {fx}: Stars attributes sum to City Charm {e.joy}`, sig.stars == e.joy, sig.stars)
			L:check(`S{n} {fx}: every Rot-0 model shows its front to the porch (street side)`, sig.rot0Front == 0, sig.rot0Front)
			local cr = plot:FindFirstChild("Cradles")
			local unl = 0
			for i = 1, 3 do
				local c = cr and cr:FindFirstChild("Cradle" .. i)
				if c and c:GetAttribute("Unlocked") == true then
					unl += 1
				end
			end
			L:check(`S{n} {fx}: {e.unlocked} cradles show Unlocked`, unl == e.unlocked, unl)
			if sig.worldLook then
				L:line(`  first building world LookVector {fmtv(sig.worldLook)} (bottom row differs in WORLD, must match in plot-local)`)
			end
			sigs[fx] = sigs[fx] or {}
			sigs[fx][n] = sig
			local base = sigs[fx][1] or sigs[fx][n]
			L:check(`S{n} {fx}: plot-local render identical to slot {if sigs[fx][1] then 1 else n} (cells, local pivots, facing, stars, cradles)`,
				base.text == sig.text, firstDiff(base.list, sig.list))
		end
		-- hatching + Place / Move / Store on this slot
		local lr = dbg(L, "loadFixture", "eggs_and_wishes")
		if lr and lr.ok then
			local c1 = plot:FindFirstChild("Cradles") and plot.Cradles:FindFirstChild("Cradle1")
			L:check(`S{n} eggs_and_wishes: Cradle1.EggUid = fx_g7 (ready egg rendered on this slot)`, c1 and c1:GetAttribute("EggUid") == "fx_g7")
			local r = L:req("Hatch", { cradle = 1, eggUid = "fx_g7" })
			L:check(`S{n} hatch the saved ready egg`, r.ok and r.result["repeat"] == false, r.err)
			L:check(`S{n} Cradle1.EggUid cleared after the hatch`, c1 and c1:GetAttribute("EggUid") == "")
			local bid = r.ok and r.result.buildingId
			if bid then
				r = L:req("Place", { kind = "building", id = bid, x = 6, z = 6, r = 1 })
				if L:check(`S{n} Place {bid} at (6,6) r1`, r.ok, r.err) then
					checkModelAt(L, plot, 6, 6, `S{n} placed`)
				end
				r = L:req("Move", { fromX = 6, fromZ = 6, x = 6, z = 1, r = 2 })
				if L:check(`S{n} Move (6,6) -> (6,1) r2`, r.ok, r.err) then
					checkModelAt(L, plot, 6, 1, `S{n} moved`)
					L:check(`S{n} nothing left at (6,6)`, findItem(plot, 6, 6) == nil)
				end
				local before = Lib.storageTotal(L:profile())
				r = L:req("Store", { x = 6, z = 1 })
				L:check(`S{n} Store (6,1): model gone, storage +1`, r.ok and findItem(plot, 6, 1) == nil and Lib.storageTotal(L:profile()) == before + 1, r.err)
			end
		else
			L:check(`S{n} eggs_and_wishes loads`, false, lr and lr.err)
		end
	end
	L:section("S7 summary")
	for _, fx in fixtures do
		local same, have = 0, 0
		local base = sigs[fx] and sigs[fx][1]
		for n = 1, 6 do
			local s = sigs[fx] and sigs[fx][n]
			if s then
				have += 1
				if base and s.text == base.text then
					same += 1
				end
			end
		end
		L:check(`S7 {fx}: identical plot-local render in {same}/{have} slots (need 6/6)`, have == 6 and same == 6)
	end
	if startN then
		dbg(L, "assignPlot", startN)
		L:line(`restored the player to Plot{startN}`)
	end
	L:line("End state: the player holds the eggs_and_wishes fixture (after one hatch). Run wipe to start fresh.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- ownership()
local leftover: { any } = {} -- fakes this module assigned (released by QA.cleanup)

local function forget(f: any)
	local i = table.find(leftover, f)
	if i then
		table.remove(leftover, i)
	end
end

local function releaseFakes(L: any, PS: any)
	for _, f in leftover do
		pcall(PS.release, f)
	end
	table.clear(leftover)
	-- attribute sweep (a later execute_luau may hold a fresh module copy with an empty plotOf): any plot still carrying
	-- a fake id from this module, or the fake Local Server Player1 (-1) while no real player has that id, goes back to free
	for _, p in plotMap() do
		local o = p:GetAttribute("OwnerUserId")
		local fake = type(o) == "number" and ((o <= FAKE_BASE and o > FAKE_BASE - 200) or (o == -1 and not Players:GetPlayerByUserId(-1)))
		if fake then
			p:SetAttribute("OwnerUserId", 0)
			L:line(`  swept leftover fake owner {o} from {p.Name}`)
		end
	end
end

function QA.ownership(opts: any?): string
	local o = opts or {}
	local L = playLog("QA_Neighborhood ownership")
	local PS = plotServiceCopy(L)
	if not PS then
		return finish(L)
	end
	local plots = plotMap()
	local own = ownPlot(L)
	local ownN = own and plotNumber(own)
	local mine = 0
	for _, p in plots do
		if p:GetAttribute("OwnerUserId") == L.player.UserId then
			mine += 1
		end
	end
	L:section("O1 the real player")
	L:check(`O1 the player owns exactly one plot (Plot{tostring(ownN)})`, mine == 1)
	if o.freshJoin then
		L:check("O1 fresh Play with one player: first join gets Plot1 (lowest free)", ownN == 1, ownN)
	else
		L:line("  first-join slot is Plot1 only on a fresh Play with one player (call QA.ownership with freshJoin = true right after Play starts)")
	end
	local body = function()
		L:section("O2 assignment skips taken plots (fake players on the module copy)")
		local free = {}
		for n = 1, 6 do
			local p = plots[n]
			if p and (p:GetAttribute("OwnerUserId") or 0) == 0 then
				table.insert(free, n)
			end
		end
		L:line(`  free before: Plot{table.concat(free, ", Plot")}`)
		local fakes = {}
		for k = 1, #free do
			local fake = { UserId = FAKE_BASE - k, Name = `QA_FakeOwner{k}`, DisplayName = `QA Fake {k}` }
			local ok, plot = pcall(PS.assign, fake)
			if ok and plot then
				table.insert(leftover, fake)
			end
			table.insert(fakes, { fake = fake, plot = if ok then plot else nil })
			L:check(`O2 fake player {k} (id {fake.UserId}) gets the first free plot Plot{free[k]}`,
				ok and plot and plotNumber(plot) == free[k] and plot:GetAttribute("OwnerUserId") == fake.UserId,
				if ok then (plot and plot.Name or "nil") else plot)
		end
		local seen, distinct = {}, true
		for _, f in fakes do
			if f.plot then
				if seen[f.plot] or f.plot == own then
					distinct = false
				end
				seen[f.plot] = true
			end
		end
		L:check("O2 every fake got a distinct plot, never the real player's", distinct)
		local full = { UserId = FAKE_BASE - 99, Name = "QA_FakeOwnerFull" }
		local okF, pF = pcall(PS.assign, full)
		L:check("O2 all six taken: one more fake gets no plot (assign returns nil)", okF and pF == nil, pF)
		if okF and pF then
			table.insert(leftover, full)
		end
		L:check("O2 the real player's plot still belongs to the real player", own and own:GetAttribute("OwnerUserId") == L.player.UserId)

		L:section("O3 build actions naming another plot are refused (server Request)")
		local other = fakes[1] and fakes[1].fake
		local otherPlot = fakes[1] and fakes[1].plot
		if other and otherPlot then
			local profBefore = Lib.json(L:profile().plot)
			local itemsBefore = #otherPlot.Items:GetChildren() + #otherPlot.Decor:GetChildren()
			local r = L:req("Place", { kind = "decor", id = "flowerbed", x = 0, z = 0, r = 0, plotOwner = other.UserId })
			L:check("O3 Place with plotOwner = another owner -> not_your_plot", not r.ok and r.err == "not_your_plot", r.err)
			r = L:req("Move", { fromX = 0, fromZ = 0, x = 1, z = 0, plotOwner = other.UserId })
			L:check("O3 Move with plotOwner = another owner -> not_your_plot", not r.ok and r.err == "not_your_plot", r.err)
			r = L:req("Store", { x = 0, z = 0, plotOwner = other.UserId })
			L:check("O3 Store with plotOwner = another owner -> not_your_plot", not r.ok and r.err == "not_your_plot", r.err)
			r = L:req("Place", { kind = "decor", id = "flowerbed", x = 0, z = 0, r = 0, plotOwner = otherPlot.Name })
			L:check("O3 Place with plotOwner = a plot name -> not_your_plot", not r.ok and r.err == "not_your_plot", r.err)
			L:check("O3 the player's own saved plot is unchanged", Lib.json(L:profile().plot) == profBefore)
			L:check("O3 the other plot's Items/Decor are unchanged",
				#otherPlot.Items:GetChildren() + #otherPlot.Decor:GetChildren() == itemsBefore)
			-- positive control: naming one's own plot is allowed
			local occ = {}
			local prof = L:profile()
			for _, e in prof.plot.items or {} do
				occ[`{e.x},{e.z}`] = true
			end
			for _, e in prof.plot.decor or {} do
				occ[`{e.x},{e.z}`] = true
			end
			local fx_, fz_ = nil, nil
			for z = 7, 0, -1 do
				for x = 7, 0, -1 do
					if not fx_ and not occ[`{x},{z}`] then
						fx_, fz_ = x, z
					end
				end
			end
			if fx_ then
				-- themes pass: decor is no longer free (placing needs an owned copy), so the control places a granted building
				L:dbg("grant", { storage = { cozy_cottage = 1 } })
				r = L:req("Place", { kind = "building", id = "cozy_cottage", x = fx_, z = fz_, r = 0, plotOwner = L.player.UserId })
				L:check(`O3 control: Place naming the player's OWN id at ({fx_},{fz_}) is accepted`, r.ok, r.err)
				if r.ok then
					L:req("Store", { x = fx_, z = fz_ })
				end
			end
			r = L:req("Visit", { target = other.UserId })
			L:check("O3 Visit to a fake owner -> bad_target (cross-visit needs a REAL second player: two-client check M2)", not r.ok and r.err == "bad_target", r.err)
		end

		L:section("O4 release frees the plot (module copy release = the function Game's onRemoving calls)")
		local last = fakes[#fakes]
		if last and last.plot then
			local ok = pcall(PS.release, last.fake)
			local p = last.plot
			local c1 = p:FindFirstChild("Cradles") and p.Cradles:FindFirstChild("Cradle1")
			L:check(`O4 release fake {last.fake.UserId}: {p.Name} OwnerUserId back to 0, Items/Decor empty, cradles reset`,
				ok and p:GetAttribute("OwnerUserId") == 0 and #p.Items:GetChildren() == 0 and #p.Decor:GetChildren() == 0
					and c1 and c1:GetAttribute("EggUid") == "")
			forget(last.fake)
		end

		-- economy pass: no Mayor plot and no "mayor" target any more; negative Local Server ids are still plain players
		L:section("O5 Local Server ids (no Mayor sentinel any more)")
		L:check("O5 MayorPlot absent", mayorPlot() == nil)
		if L.player.UserId < 0 then
			noteWarn(L, "O5 the player itself has a negative id (Local Server?): the fake Player1 (-1) step is skipped")
		else
			local p1 = { UserId = -1, Name = "QA_FakeLocalServerPlayer1" }
			local okA, plotA = pcall(PS.assign, p1)
			if okA and plotA then
				table.insert(leftover, p1)
				L:line(`  fake Local Server Player1 (id -1) owns {plotA.Name}`)
				local r = L:req("Visit", { target = "mayor" })
				L:check("O5 Visit \"mayor\" refused (the Mayor is gone)", not r.ok, `ok={r.ok} err={r.err}`)
				task.wait(3.1)
				r = L:req("React", { targetUserId = -1, kind = "wave" })
				L:check("O5 React to id -1 refused (fake owner, no real Player1 in this server)", not r.ok and r.err == "bad_target",
					`ok={r.ok} err={r.err}`)
				r = L:req("Visit", { target = -1 })
				L:check("O5 Visit to id -1 refused (bad_target)", not r.ok and r.err == "bad_target", `ok={r.ok} err={r.err}`)
				pcall(PS.release, p1)
				forget(p1)
				L:check("O5 fake Player1 released", plotA:GetAttribute("OwnerUserId") == 0)
			else
				L:check("O5 fake Player1 could be assigned a plot", false, plotA)
			end
		end

		L:section("O6 owner name / marker on the right plot (server-visible part; the client marker: CLIENT_WAYFINDING)")
		local dn = L.player.DisplayName
		local hits, wrong = 0, {}
		local w = world()
		for _, d in ((w :: Instance):GetDescendants()) do
			if (d:IsA("TextLabel") or d:IsA("TextButton")) and string.find(d.Text, dn, 1, true) then
				local gui = d:FindFirstAncestorWhichIsA("LayerCollector")
				local part = gui and ((gui :: any).Adornee or gui.Parent)
				if part and part:IsA("BasePart") then
					hits += 1
					local f = own and floorOf(own)
					local lp = f and f.CFrame:PointToObjectSpace(part.Position)
					if not (lp and math.abs(lp.X) <= HALF + 8 and lp.Z >= -HALF - 4 and lp.Z <= HALF + PORCH_DEPTH + PATH_LEN + 10) then
						table.insert(wrong, shortName(part))
					end
				end
			end
		end
		if hits == 0 then
			noteWarn(L, `O6 no server-side text with the display name "{dn}" in HAC_World (fine if the entrance-post name is client-drawn: run CLIENT_WAYFINDING)`)
		else
			L:check(`O6 the display name appears {hits}x, only at the player's own plot entrance`, #wrong == 0, table.concat(wrong, ", "))
		end
	end
	local ok, err = pcall(body)
	L:check("O9 recipe ran to the end", ok, err)
	releaseFakes(L, PS)
	local still = {}
	for _, p in plotMap() do
		local ow = p:GetAttribute("OwnerUserId")
		table.insert(still, `{p.Name}={tostring(ow)}`)
	end
	L:line(`owners after cleanup: {table.concat(still, " ")}`)
	return finish(L)
end

function QA.cleanup(): string
	local L = playLog("QA_Neighborhood cleanup")
	local PS = plotServiceCopy(L)
	if PS then
		releaseFakes(L, PS)
	end
	return finish(L)
end

---------------------------------------------------------------------------------------------- visit()
function QA.visit(): string
	local L = playLog("QA_Neighborhood visit")
	local PS = plotServiceCopy(L)
	local plots = plotMap()
	if PS then
		L:section("V1 landing on every porch: PlotService.moveToPlot (module copy; the function the Visit action calls)")
		for n = 1, 6 do
			local p = plots[n]
			if p then
				local ok, moved = pcall(PS.moveToPlot, L.player, p)
				if L:check(`V1 moveToPlot Plot{n}`, ok and moved, moved) then
					checkArrival(L, p, `V1 Plot{n}`)
				end
			end
		end
		-- economy pass: the places (Shop, Plaza) replace the Mayor plot
		for _, place in { "shop", "plaza" } do
			if PS.moveToPlace then
				local ok, moved = pcall(PS.moveToPlace, L.player, place)
				task.wait(0.5)
				local sp = PS.placeSpawn and PS.placeSpawn(place)
				local hrp = hrpOf(L.player)
				local d = (sp and hrp) and flat(hrp.Position - (if typeof(sp) == "CFrame" then sp.Position elseif typeof(sp) == "Instance" then (sp :: BasePart).Position else sp)).Magnitude or nil
				L:check(`V1 moveToPlace {place}: lands within 4 studs of its spawn ({d and r1(d) or "?"})`, ok and moved ~= false and d ~= nil and d <= 4, moved)
			end
		end
	end
	L:section("V2 Visit action (server Request)")
	for _, place in { "shop", "plaza" } do
		local r = L:req("Visit", { target = place })
		local w = world()
		local spawnName = if place == "shop" then "ShopSpawn" else "PlazaSpawn"
		local sp = w and (w :: Instance):FindFirstChild(spawnName, true)
		local hrp = hrpOf(L.player)
		task.wait(0.3)
		local d = (sp and hrp) and flat(hrp.Position - sp.Position).Magnitude or nil
		L:check(`V2 Visit "{place}" ok, character at {spawnName} ({d and r1(d) or "?"} studs)`, r.ok and d ~= nil and d <= 4, r.err)
	end
	local r = L:req("Visit", { target = "mayor" })
	L:check("V2 Visit \"mayor\" refused (the Mayor is gone)", not r.ok, r.err)
	r = L:req("Visit", { target = "home" })
	local own = ownPlot(L)
	if L:check("V2 Visit \"home\" ok", r.ok, r.err) and own then
		checkArrival(L, own, `V2 Visit home ({own.Name})`)
	end
	r = L:req("Visit", { target = L.player.UserId })
	L:check("V2 Visit to self by id refused (bad_target)", not r.ok and r.err == "bad_target", r.err)
	r = L:req("Visit", { target = 123456789 })
	L:check("V2 Visit to a user not in this server refused (bad_target)", not r.ok and r.err == "bad_target", r.err)

	L:section("V3 visit wishes and VisitWave are gone (Studio-only fixture post_tutorial: its old Shop 'visit' wish)")
	local lr = dbg(L, "loadFixture", "post_tutorial")
	if L:check("V3 post_tutorial loads", lr and lr.ok, lr and lr.err) then
		local kinds = {}
		for fam, slot in L:profile().wishes do
			for _, wsh in slot.list do
				table.insert(kinds, `{fam}:{wsh.kind}`)
			end
		end
		L:check("V3 no `visit` wish after the migration (replaced or dropped)", not string.find(table.concat(kinds, " "), "visit", 1, true), table.concat(kinds, " "))
		local wv = L:req("VisitWave", { target = "plaza" }, true)
		L:check("V3 VisitWave is no longer an action (refused)", not wv.ok, wv.err)
	end

	L:section("V4 reactions: owner side with a SIMULATED second sender (fakeReact, sender id 0 'Test Pal' since N2; never a UserId)")
	local before = L:profile().guestbook.cozy or 0
	local fr = dbg(L, "fakeReact", "cozy")
	L:check("V4 fakeReact cozy -> the player's guestbook cozy +1", fr and fr.ok and (L:profile().guestbook.cozy or 0) == before + 1, fr and fr.err)
	L:line("  the owner's toast and the emote over the sender are client-side: CLIENT check + two-client M4")
	L:req("Visit", { target = "home" })
	L:line("End state: the player holds the post_tutorial fixture (wish claimed). Run wipe to start fresh.")
	return finish(L)
end

---------------------------------------------------------------------------------------------- client snippets
-- Paste into a CLIENT execute_luau during Play. Each returns a text log. Set STEP at the top as described.
QA.CLIENT_BUILDVIEW = [==[
-- QA_Neighborhood CLIENT_BUILDVIEW (client context). STEP = "targets": lists the Plot button for a REAL click
-- (user_mouse_input). Then STEP = "check" with the Plot view (the Top view) open: the My Plot button or T. M15 (W8, RV5
-- F8): starting a placement no longer opens it, so "Build view" here means the Top view with a ghost out. Run it once on a top-row plot and once on a
-- bottom-row plot (rotated 180; use the server's assignPlot to move the player).
local STEP = "check"
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local me = Players.LocalPlayer
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local inset = game:GetService("GuiService"):GetGuiInset()
if STEP == "targets" then
	for _, d in me.PlayerGui:GetDescendants() do
		if d:IsA("GuiButton") and d.Visible then
			local a, hit = d, false
			while a and a ~= me.PlayerGui do
				if string.find(a.Name, "PlotView", 1, true) then hit = true break end
				a = a.Parent
			end
			if hit then
				local c = d.AbsolutePosition + d.AbsoluteSize / 2 + inset
				add(string.format("REAL CLICK TARGET %s at (%d, %d)", d:GetFullName(), c.X, c.Y))
			end
		end
	end
	if #out == 0 then add("no PlotView button found") end
	return table.concat(out, "\n")
end
local own
for _, p in workspace.HAC_World.Plots:GetChildren() do
	if p:GetAttribute("OwnerUserId") == me.UserId then own = p end
end
if not own then return "FAIL no own plot (OwnerUserId = LocalPlayer.UserId)" end
local floor = own.Floor
local origin = floor.CFrame * CFrame.new(0, 0.5, 0)
local Grid = require(RS.HAC.Shared.Grid)
local cam = workspace.CurrentCamera
add(string.format("own plot %s PlotNumber=%s entrance(world)=%s camera=%s", own.Name, tostring(own:GetAttribute("PlotNumber")),
	tostring(floor.CFrame:VectorToWorldSpace(Vector3.new(0, 0, 1))), tostring(cam.CFrame.Position)))
check("C1 camera is Scriptable (Plot view / Build view open)", cam.CameraType == Enum.CameraType.Scriptable, cam.CameraType)
local cl = origin:PointToObjectSpace(cam.CFrame.Position)
check(string.format("C2 camera on the ENTRANCE side of the plot (plot-local z %.1f > 0)", cl.Z), cl.Z > 0)
check(string.format("C3 camera high over the plot (plot-local y %.1f > 30)", cl.Y), cl.Y > 30)
-- themes pass: above land level 1 the view aims at the centre of the owned land (Land.camera), not the 8x8 centre
local landLevel = tonumber(own:GetAttribute("LandLevel")) or 1
local aim = origin.Position
if landLevel > 1 then
	local okL, Land = pcall(require, RS.HAC.Shared.Land)
	if okL then
		local b = Land.bounds(landLevel, require(RS.HAC.Shared.Tuning))
		-- W8b (M15): in the planned view's "follow" mode (Land.planView: whole-land cells under MIN_CELL_PX) the camera
		-- frames a window of the land, not all of it: aim at the window's centre then
		local pv = me:FindFirstChild("HAC_ClientDebug") and me.HAC_ClientDebug:Invoke("placeInfo")
		if type(pv) == "table" and type(pv.view) == "table" and pv.view.mode == "follow" and type(pv.view.window) == "table" then
			b = pv.view.window
		end
		local sx0, sx1, sz0, sz1 = Grid.studRect(b)
			aim = origin:PointToWorldSpace(Vector3.new((sx0 + sx1) / 2, 0, (sz0 + sz1) / 2))
	end
end
local toC = (aim - cam.CFrame.Position).Unit
check(string.format("C4 camera looks at the owned land centre (land level %d, within 10 deg)", landLevel), cam.CFrame.LookVector:Dot(toC) > math.cos(math.rad(10)), cam.CFrame.LookVector:Dot(toC))
local function vp(x, z)
	local v, on = cam:WorldToViewportPoint(origin * Grid.cellToLocal(x, z))
	return v, on
end
local allOn = true
for _, c in { { 0, 0 }, { 7, 0 }, { 0, 7 }, { 7, 7 } } do
	local _, on = vp(c[1], c[2])
	allOn = allOn and on
end
check("C5 the four corner cells are on screen", allOn)
local back, front = vp(3, 0), vp(3, 7)
check(string.format("C6 porch row z=7 (screen y %d) drawn below the back row z=0 (screen y %d)", front.Y, back.Y), front.Y > back.Y)
local left, right = vp(0, 4), vp(7, 4)
check("C7 cell x=7 drawn right of x=0 (same handedness on every plot)", right.X > left.X)
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Include
params.FilterDescendantsInstances = { floor }
local bad, n = {}, 0
for x = 0, 7 do
	for z = 0, 7 do
		local v, on = vp(x, z)
		if on then
			n += 1
			local ray = cam:ViewportPointToRay(v.X, v.Y)
			local hit = workspace:Raycast(ray.Origin, ray.Direction * 1000, params)
			local cx, cz
			if hit then cx, cz = Grid.localToCell(origin:PointToObjectSpace(hit.Position)) end
			if cx ~= x or cz ~= z then table.insert(bad, string.format("(%d,%d)->%s,%s", x, z, tostring(cx), tostring(cz))) end
		end
	end
end
check(string.format("C8 the screen ray through each of %d visible cells hits that same cell (Placement floorCell maths)", n), n == 64 and #bad == 0, table.concat(bad, " "))
local ip = RaycastParams.new()
ip.FilterType = Enum.RaycastFilterType.Include
ip.FilterDescendantsInstances = { own.Items, own.Decor }
local tapBad, tapN = {}, 0
for _, m in own.Items:GetChildren() do
	if m:IsA("Model") then
		local cf = m:GetBoundingBox()
		local v, on = cam:WorldToViewportPoint(cf.Position)
		if on then
			tapN += 1
			local ray = cam:ViewportPointToRay(v.X, v.Y)
			local hit = workspace:Raycast(ray.Origin, ray.Direction * 1000, ip)
			local hm = hit and hit.Instance:FindFirstAncestorWhichIsA("Model")
			while hm and hm.Parent and hm.Parent.Name ~= "Items" and hm.Parent.Name ~= "Decor" do hm = hm.Parent:FindFirstAncestorWhichIsA("Model") end
			if not (hm and hm:GetAttribute("CellX") == m:GetAttribute("CellX") and hm:GetAttribute("CellZ") == m:GetAttribute("CellZ")) then
				table.insert(tapBad, string.format("%s@%s,%s->%s", m.Name, tostring(m:GetAttribute("CellX")), tostring(m:GetAttribute("CellZ")),
					hm and (tostring(hm:GetAttribute("CellX")) .. "," .. tostring(hm:GetAttribute("CellZ"))) or "nothing"))
			end
		end
	end
end
check(string.format("C9 tap-to-select: a tap on each of %d buildings selects that building (tryTapBuilding maths; a taller building in front may legitimately win: read the list)", tapN), #tapBad == 0, table.concat(tapBad, " "))
local exl = { own }
if me.Character then table.insert(exl, me.Character) end
if workspace:FindFirstChild("HAC_ClientFX") then table.insert(exl, workspace.HAC_ClientFX) end
local ex = RaycastParams.new()
ex.FilterType = Enum.RaycastFilterType.Exclude
ex.FilterDescendantsInstances = exl
local block = workspace:Raycast(cam.CFrame.Position, origin.Position - cam.CFrame.Position, ex)
check("C10 no prop between the camera and the plot centre", block == nil, block and block.Instance:GetFullName())
return string.format("CLIENT_BUILDVIEW passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_GHOST = [==[
-- QA_Neighborhood CLIENT_GHOST (client context). Placement ghost on the own plot (run on a ROTATED bottom-row plot too).
-- STEP = "targets": lists storage-tray buttons for a REAL click (user_mouse_input) that starts placement.
-- STEP = "check": with placement active, moves the ghost via HAC_ClientDebug moveTo (the same Placement.moveTo the drag
--   calls) and checks its pivot against Floor.CFrame maths; prints REAL TAP targets (viewport coords) for two cells.
-- STEP = "afterTap": after a REAL tap/drag on one printed target, reports which cell the ghost is on.
local STEP = "check"
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local me = Players.LocalPlayer
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local inset = game:GetService("GuiService"):GetGuiInset()
if STEP == "targets" then
	for _, d in me.PlayerGui:GetDescendants() do
		if d:IsA("GuiButton") and d.Visible and (d:FindFirstAncestor("InventoryBtn") or d:FindFirstAncestor("Inventory")) then -- themes pass: no tray
			local c = d.AbsolutePosition + d.AbsoluteSize / 2 + inset
			add(string.format("REAL CLICK TARGET %s at (%d, %d)", d:GetFullName(), c.X, c.Y))
		end
	end
	if #out == 0 then add("no Inventory buttons found") end
	return table.concat(out, "\n")
end
local hook = me:FindFirstChild("HAC_ClientDebug")
if not hook then return "FAIL HAC_ClientDebug missing" end
local own
for _, p in workspace.HAC_World.Plots:GetChildren() do
	if p:GetAttribute("OwnerUserId") == me.UserId then own = p end
end
if not own then return "FAIL no own plot" end
local origin = own.Floor.CFrame * CFrame.new(0, 0.5, 0)
local porch = own.Floor.CFrame:VectorToWorldSpace(Vector3.new(0, 0, 1))
local Grid = require(RS.HAC.Shared.Grid)
local active = hook:Invoke("moveTo", -1, -1) -- out of bounds: no move; returns Placement.active
if STEP == "afterTap" then
	return active and string.format("ghost on cell (%d,%d) r%d valid=%s", active.x, active.z, active.r or 0, tostring(active.valid)) or "placement not active"
end
if not active then return "FAIL placement not active: REAL click a tray item first (STEP = \"targets\")" end
local function ghost()
	local fx = workspace:FindFirstChild("HAC_ClientFX")
	return (fx and fx:FindFirstChild("HAC_Ghost")) or workspace:FindFirstChild("HAC_Ghost", true)
end
for _, c in { { 0, 0 }, { 7, 0 }, { 0, 7 }, { 7, 7 }, { 3, 4 } } do
	local a = hook:Invoke("moveTo", c[1], c[2])
	if not a then check("G0 placement still active", false) break end
	task.wait()
	local g = ghost()
	if not g then check("G0 ghost model present", false) break end
	local want = origin * CFrame.new(Grid.cellToLocal(c[1], c[2])) * CFrame.Angles(0, (a.r or 0) * math.pi / 2, 0)
	local pv = g:GetPivot()
	check(string.format("G1 ghost on cell (%d,%d) at Floor.CFrame maths", c[1], c[2]),
		(pv.Position - want.Position).Magnitude < 0.05 and pv.LookVector:Dot(want.LookVector) > 0.999, tostring(pv.Position))
	if (a.r or 0) == 0 then
		check(string.format("G2 ghost Rot 0 on (%d,%d) shows its front to the porch", c[1], c[2]), pv:VectorToWorldSpace(Vector3.new(0, 0, 1)):Dot(porch) > 0.99)
	end
end
local cam = workspace.CurrentCamera
for _, c in { { 5, 2 }, { 2, 6 } } do
	local v, on = cam:WorldToViewportPoint(origin * Grid.cellToLocal(c[1], c[2]))
	add(string.format("REAL TAP TARGET cell (%d,%d) at (%d, %d) on screen=%s -> then STEP = \"afterTap\" must report (%d,%d)", c[1], c[2], v.X, v.Y, tostring(on), c[1], c[2]))
end
return string.format("CLIENT_GHOST passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_WAYFINDING = [==[
-- QA_Neighborhood CLIENT_WAYFINDING (client context). "Which plot is mine" and the Visit list.
-- STEP = "targets": lists the Visit button for a REAL click. STEP = "check": with the Visit list open (or closed: the
-- marker/name part still runs).
local STEP = "check"
local Players = game:GetService("Players")
local me = Players.LocalPlayer
local out, pass, fail = {}, 0, 0
local function add(s) table.insert(out, s) end
local function check(name, cond, detail)
	if cond then pass += 1; add("PASS " .. name) else fail += 1; add("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else "")) end
end
local inset = game:GetService("GuiService"):GetGuiInset()
if STEP == "targets" then
	for _, d in me.PlayerGui:GetDescendants() do
		if d:IsA("GuiButton") and d.Visible then
			local a, hit = d, false
			while a and a ~= me.PlayerGui do
				if a.Name == "Visit" then hit = true break end
				a = a.Parent
			end
			if hit then
				local c = d.AbsolutePosition + d.AbsoluteSize / 2 + inset
				add(string.format("REAL CLICK TARGET %s at (%d, %d)", d:GetFullName(), c.X, c.Y))
			end
		end
	end
	return #out > 0 and table.concat(out, "\n") or "no Visit button found"
end
local plots = {}
for _, p in workspace.HAC_World.Plots:GetChildren() do table.insert(plots, p) end
local mayor = workspace.HAC_World:FindFirstChild("MayorPlot")
if mayor then table.insert(plots, mayor) end
local G = require(game:GetService("ReplicatedStorage").HAC.Shared.Grid)
local function plotAt(pos)
	for _, p in plots do
		local f = p:FindFirstChild("Floor")
		if f then
			local lp = f.CFrame:PointToObjectSpace(pos)
			if math.abs(lp.X) <= G.HALF + 8 and lp.Z >= -G.HALF - 8 and lp.Z <= G.HALF + G.PORCH_DEPTH + G.PATH_LEN + 12 then return p end
		end
	end
	return nil
end
local own
for _, p in workspace.HAC_World.Plots:GetChildren() do
	if p:GetAttribute("OwnerUserId") == me.UserId then own = p end
end
check("W1 own plot found", own ~= nil)
-- the owner's name on the entrance post (any text with the display name in the world)
local nameHits, wrong = 0, {}
for _, root in { workspace.HAC_World, workspace:FindFirstChild("HAC_ClientFX") } do
	for _, d in (root and root:GetDescendants()) or {} do
		if (d:IsA("TextLabel") or d:IsA("TextButton")) and string.find(d.Text, me.DisplayName, 1, true) then
			local gui = d:FindFirstAncestorWhichIsA("LayerCollector")
			local part = gui and (gui.Adornee or gui.Parent)
			if part and part:IsA("BasePart") then
				nameHits += 1
				if plotAt(part.Position) ~= own then table.insert(wrong, part:GetFullName()) end
			end
		end
	end
end
check(string.format("W2 the display name shows in the world (%d) and only at the own plot", nameHits), nameHits > 0 and #wrong == 0, table.concat(wrong, ", "))
-- "Your plot" marker: any client object named like a marker/beacon
local markers = {}
for _, root in { workspace, me.PlayerGui } do
	for _, d in root:GetDescendants() do
		local n = string.lower(d.Name)
		if (string.find(n, "yourplot") or string.find(n, "beacon") or string.find(n, "homemarker") or string.find(n, "plotmarker")) then
			local pos
			if d:IsA("BasePart") then pos = d.Position
			elseif d:IsA("Model") then pos = d:GetPivot().Position
			elseif d:IsA("BillboardGui") and d.Adornee and d.Adornee:IsA("BasePart") then pos = d.Adornee.Position
			elseif d:IsA("BillboardGui") and d.Parent and d.Parent:IsA("BasePart") then pos = d.Parent.Position end
			if pos then table.insert(markers, { name = d:GetFullName(), plot = plotAt(pos) }) end
		end
	end
end
if #markers == 0 then
	add("NOTE no object named *YourPlot* / *Beacon* / *HomeMarker* / *PlotMarker*: the marker may be off right now (shown for the first seconds and when away) or named differently; capture it with screen_capture")
else
	local okAll = true
	for _, m in markers do
		add(string.format("  marker %s over %s", m.name, m.plot and m.plot.Name or "no plot"))
		if m.plot ~= own then okAll = false end
	end
	check("W3 every 'Your plot' marker sits over the own plot", okAll)
end
-- Visit list rows (open the Visit list with a REAL click first)
local rows = {}
for _, d in me.PlayerGui:GetDescendants() do
	if d:IsA("Frame") and string.sub(d.Name, 1, 3) == "Go_" then
		local txt = ""
		for _, t in d:GetDescendants() do
			if (t:IsA("TextLabel") or t:IsA("TextButton")) and t.Text ~= "" then txt = t.Text break end
		end
		table.insert(rows, { key = string.sub(d.Name, 4), text = txt })
	end
end
if #rows == 0 then
	add("NOTE Visit list not open: REAL click the Visit button (STEP = \"targets\") and re-run")
else
	local shopRow, plazaRow, mayorRow, fmtBad = false, false, false, {}
	for _, r in rows do
		add(string.format("  Visit row %s: \"%s\"", r.key, r.text))
		if r.key == "shop" then shopRow = true
		elseif r.key == "plaza" then plazaRow = true
		elseif r.key == "mayor" then mayorRow = true
		elseif r.key ~= "home" then
			local num = tonumber(string.match(r.text, "^Plot (%d+) \u{00B7} "))
			local owner = tonumber(r.key)
			local ownerPlot
			for _, p in workspace.HAC_World.Plots:GetChildren() do
				if p:GetAttribute("OwnerUserId") == owner then ownerPlot = p end
			end
			local pl = Players:GetPlayerByUserId(owner or 0)
			if not (num and ownerPlot and ownerPlot:GetAttribute("PlotNumber") == num and pl and string.find(r.text, pl.DisplayName, 1, true)) then
				table.insert(fmtBad, r.text)
			end
		end
	end
	check("W4 Visit list has the Shop and Plaza places and no Mayor row (economy pass)", shopRow and plazaRow and not mayorRow)
	check("W5 every player row reads \"Plot n \u{00B7} DisplayName\" with the right n and the full name", #fmtBad == 0, table.concat(fmtBad, " | "))
end
return string.format("CLIENT_WAYFINDING passed=%d failed=%d\n", pass, fail) .. table.concat(out, "\n")
]==]

QA.CLIENT_WALK = [==[
-- QA_Neighborhood CLIENT_WALK (client context): client-driven Humanoid:MoveTo along a PathfindingService path from where
-- the character stands to TARGET's porch arrival point (scripted walk, NOT real input). TARGET = plot number, "mayor" or
-- "shop". Keep it under ~60 s per call (execute_luau time limit); walk in legs if needed.
local TARGET = 5
local Players = game:GetService("Players")
local PFS = game:GetService("PathfindingService")
local me = Players.LocalPlayer
local char = me.Character
local hum = char and char:FindFirstChildOfClass("Humanoid")
local hrp = char and char:FindFirstChild("HumanoidRootPart")
if not (hum and hrp) then return "FAIL no character" end
if hum.WalkSpeed <= 0 then return "FAIL WalkSpeed 0: close Build view / Plot view first" end
local w = workspace.HAC_World
local goal
if TARGET == "shop" then
	local plaza = w:FindFirstChild("Shop") and w.Shop:FindFirstChild("Plaza", true)
	goal = plaza and plaza.Position or Vector3.new(-150, 3, 0)
else
	local plot
	if TARGET == "mayor" then plot = w:FindFirstChild("MayorPlot") else
		for _, p in w.Plots:GetChildren() do if p:GetAttribute("PlotNumber") == TARGET or p.Name == "Plot" .. tostring(TARGET) then plot = p end end
	end
	if not (plot and plot:FindFirstChild("Spawn")) then return "FAIL target plot/Spawn not found" end
	goal = (plot.Spawn.CFrame * CFrame.new(4.5, 3, 5)).Position
end
local path = PFS:CreatePath({ AgentRadius = 2, AgentHeight = 5, AgentCanJump = false, WaypointSpacing = 4 })
path:ComputeAsync(hrp.Position, goal)
if path.Status ~= Enum.PathStatus.Success then return "FAIL path " .. path.Status.Name end
local wps = path:GetWaypoints()
local t0, stuck = os.clock(), nil
for k = 2, #wps do
	hum:MoveTo(wps[k].Position)
	local done, reached = false, false
	local conn = hum.MoveToFinished:Connect(function(r) done, reached = true, r end)
	local t1 = os.clock()
	while not done and os.clock() - t1 < 3 do task.wait(0.05) end
	conn:Disconnect()
	if not reached then stuck = string.format("waypoint %d/%d %s; at %s", k, #wps, tostring(wps[k].Position), tostring(hrp.Position)) break end
	if os.clock() - t0 > 55 then stuck = "time budget at waypoint " .. k break end
end
local gap = (Vector3.new(hrp.Position.X, 0, hrp.Position.Z) - Vector3.new(goal.X, 0, goal.Z)).Magnitude
return string.format("CLIENT_WALK to %s: %s in %.1f s, %d waypoints, ends %.1f studs from the goal%s", tostring(TARGET),
	(stuck == nil and gap <= 6) and "PASS" or "FAIL", os.clock() - t0, #wps, gap, stuck and (" :: stuck " .. stuck) or "")
]==]

return QA
