-- Edit-mode recipe (A09, milestone 10, docs/m10/A09_landscape_study.md; lead ruling R-W2; M11 B17 winter kit swap,
-- docs/m11/B17_winter_landscape.md): builds Workspace.HAC_World.Landscape = the lane out of town, snowy verge hedges,
-- pine groves, walkable snow hills, a ring of mountains, a distant town and the neighbourhood gate where Maple Lane
-- leaves town (east end, behind the leaderboard plaza). Every piece except the lane is a clone of the Blender winter kit
-- (ReplicatedStorage.HAC.Assets.Winter/<id>, made by studio/ImportWinter.luau from studio/WinterManifest.luau; PC-local
-- rbxasset://HAC/winter_v1 meshes), placed as docs/m11/drafts/B08_landscape_swap.md says. Preset text only ("Maple Lane",
-- the street's own name on BuildStreet's sign) on the gate's SignFace.
-- Outside the folder it changes exactly two things (R-W2), each recorded as Orig_* attributes on the Landscape folder so it
-- can be undone ({ remove = true } restores them and deletes the folder): the Baseplate colour + its grid Texture
-- (meadow green, grid hidden), and Lighting.Atmosphere Density / Haze / Color (a mild haze). Nothing else in Lighting.
-- (While it snows the client tints the Baseplate toward snow: World.luau SNOW.ground; nothing here.)
-- Idempotent: destroys and rebuilds ONLY HAC_World.Landscape (carrying the recorded originals over). Never touches Plots,
-- Street, Shop, Plaza, Assets (read and cloned only) or Terrain, and never calls BuildWorld. Deterministic: one seeded
-- Random (T.seed) drives every size / yaw / jitter choice, so two runs build identical instances.
-- Undo:     loadstring(game.ServerStorage.HAC_Recipes.BuildLandscape.Source)()({ remove = true })
-- Every position is derived from the MEASURED world (axis-aligned bounds of HAC_World.Plots.Plot1..6 incl. their Land,
-- .Street, .Shop, .Plaza, the moved stock SpawnLocation) and from Grid / Land (the Build / Plot view camera envelope).
-- The T table below holds distances, sizes and offsets from those measured edges, never a world coordinate.
-- Run order: BuildWorld({ assets = false }) -> BuildStreet() -> ImportWinter -> BuildLandscape()
-- Run with: loadstring(game.ServerStorage.HAC_Recipes.BuildLandscape.Source)()()
-- Dry run:  loadstring(game.ServerStorage.HAC_Recipes.BuildLandscape.Source)()({ dryRun = true })  -- plan + self-check only
-- +X = east (the leaderboard plaza end), +Z = south (bottom row), ground top Y = 0 (Baseplate).
-- M14 D1: group "Gaps" = a small winter park in each band between neighbouring plot columns (T.gaps): tree clusters,
-- a hedge, a snowman, an accent and two knee-high bollard lamps (BuildStreet's lamp parts and colours; one PointLight per
-- gap) at the opening behind each inner crossing.
-- Collision: kit meshes collide as boxes, so every mesh part is CanCollide / CanQuery / CanTouch false; only the walkable
-- hills' invisible Ball colliders (and the lane slab) collide. Players walk through trees, hedges and the gate posts.

local T = {
	budget = 780, -- BaseParts under Landscape; the self-check fails above it (M14 D1: 600 -> 780 for the Gaps group)
	seed = 1117, -- the one Random every choice comes from (determinism)
	eps = 0.01,
	ground = { top = 0.05, thick = 1, extent = 1020, maxTop = 0.4 },
	-- height envelope (study section 2): XZ distance d from the nearest keep-clear rectangle -> highest allowed top Y.
	-- d < raised: ground only (top <= ground.maxTop); verge: hedges; near: trees; beyond: rising by `slope` per stud
	envelope = { raised = 4, verge = 12, near = 40, hVerge = 3, hNear = 18, slope = 0.3, cap = 150 },
	hedge = { dist = 6, len = 14, gap = 2, depth = 2, sideStart = 8, driftChance = 0.55, driftOff = 2.4 },
	-- groves: cluster edge `dist` + canopy from the keep-clear; kit trees scaled 0.85..1.12, jittered +-1.5
	grove = { dist = 12, radius = 10, canopy = 5, sideTrees = 6, backTrees = 4, westZ = 60, jitter = 1.5,
		scale = { 0.85, 1.12 }, bushChance = 0.7,
		mix = { "wn_pine_m", "wn_pine_s", "wn_pine_m", "wn_tree_bare", "wn_pine_m", "wn_bush", "wn_pine_s" },
		tallMix = { "wn_pine_l", "wn_pine_m", "wn_pine_l", "wn_pine_s" }, tallRadius = 14, tallTrees = 5,
		-- tall groves (pine_l needs d >= 58): { x edge, dx, z edge, dz } offsets from measured edges (B08 SIM layout)
		tall = { { "W", -20.6, "N", -47 }, { "0", -40, "N", -82 }, { "0", 60, "N", -78 }, { "E", 23, "N", -22 },
			{ "W", -55.6, "S", 27 }, { "0", -30, "S", 78 }, { "0", 70, "S", 74 }, { "E", 28, "S", 17 },
			{ "W", -88.6, "0", -30 }, { "W", -82.6, "0", 32 } } },
	lane = { half = 8, top = 0.4, len = 410 }, -- Maple Lane leaving town, from the plaza's east edge
	vista = { half = 30, len = 430, maxTop = 3 }, -- keep-low corridor along the lane (the view out of town)
	gate = { dx = 22, half = 18, text = "Maple Lane", minDist = 12, maxTop = 22 },
	-- near hills { side, along, r, kit, out? }: centre = core edge + dist + r + out; scale = r / 50 (hill_100) or r / 30
	-- (hill_60). M11 B18: the six N / S hills behind the plots at 0.7 x r (tops <= 18) and 10 further out: the camera
	-- swung low behind a land-5 back edge ended inside them (B17 94 / 3,456; ruling R11-19 c)
	nearHills = { dist = 40, list = {
		{ "N", -120, 38, "wn_hill_100", 10 }, { "N", -10, 42, "wn_hill_60", 10 }, { "N", 105, 38, "wn_hill_100", 10 },
		{ "S", -95, 38, "wn_hill_60", 10 }, { "S", 15, 42, "wn_hill_100", 10 }, { "S", 120, 38, "wn_hill_60", 10 },
		{ "W", -90, 60, "wn_hill_100" }, { "W", 40, 60, "wn_hill_60" },
		-- flank the lane; +-98 (blockout 94): the kit hills are ~9 % wider than the caps, inner rims now outside the vista
		{ "E", -98, 60, "wn_hill_100" }, { "E", 98, 60, "wn_hill_60" },
	} },
	midHills = { dist = 110, list = {
		{ "N", -300, 120 }, { "N", -60, 140 }, { "N", 200, 120 }, { "N", 420, 110 },
		{ "S", -380, 110 }, { "S", -140, 130 }, { "S", 110, 140 }, { "S", 340, 120 },
		{ "W", -180, 120 }, { "W", 150, 120 },
		{ "E", -200, 110 }, { "E", 200, 110 },
	} },
	-- knolls { x edge, dx, z edge, dz, scale } and ridges { degrees round midX, radius, scale } (B08 SIM layout)
	knolls = { { "W", -20.6, "N", 18, 1.0 }, { "W", -25.6, "S", -28, 1.1 }, { "E", 40, "0", -95, 0.9 }, { "E", 48, "0", 100, 1.0 } },
	ridges = { { 60, 470, 2.2 }, { 115, 500, 2.4 }, { 160, 455, 2.0 }, { 205, 490, 2.3 }, { 250, 470, 2.2 },
		{ 300, 495, 2.4 }, { 30, 520, 2.0 }, { -30, 520, 2.0 } },
	-- mountains: every `step` degrees from `first`, none within gapDeg of east (the vista); radius + (i % 3) * jitter;
	-- kit a / b / c in turn at their base scales x 0.94..1.0 (a stays under the envelope at d ~413); every other
	-- one of each kind mirrored (SpecialMesh Scale.X < 0) so the ring does not read as copies
	far = { radius = 600, jitter = 40, step = 18, first = 9, gapDeg = 22, kits = { "wn_mtn_a", "wn_mtn_b", "wn_mtn_c" },
		scales = { 0.87, 1.1, 1.2 }, yawJitter = 8 }, -- a: 0.9 (B08) failed the cell check by 3.5 at d 413
	skyline = { dx = 528, scale = 1.25 }, -- distant town beyond the end of Maple Lane (east), front toward the town
	dressing = {
		laneDrifts = { from = 80, every = 36, count = 9, jitter = 6, chance = 0.7, off = 1.6 }, -- lane edge + off
		laneFences = { from = 90, every = 12.2, count = 6, off = 5.5 },
		-- the south-west pile sits 10 further west than B08's (-162, 36): that spot is Santa's corner now
		piles = { { "E", -24, "St", 8 }, { "E", -24, "St", -8 }, { "W", 7.4, "St", 9 }, { "W", 17.4, "St", -9 } },
		snowmen = { { "E", 14, "St", -15, 200, 1 }, { "W", -20.6, "St", 15, 30, 1 }, { "W", -5.6, "0", -96, 160, 0.9 } },
		pond = { "W", -20.6, "0", -108 },
		pondFence = { "W", -6.6, "0", -124, 30 },
	},
	-- Santa's corner (lead, M11; the world lane fixed Santa at CFrame.new(-146, 0, 27.5), facing the street, players arrive
	-- at (-146, 0.5, 19.5) on the sidewalk): reindeer, sleigh, tree, arch and lamps need ~20 x 14 studs centred on
	-- (-146, 30), 10 high, reaching the sidewalk. A world coordinate set by that lane (no part to measure yet): a core
	-- keep-clear rectangle, so the envelope keeps everything low around it and hedge runs leave a gap there.
	-- M12 (lead, R12-7): B33 scaled the corner x1.2 (span x -156.16..-134.99, z 23.14..37.51, about 12 high): box widened
	santa = { x = -145.5, z = 30.5, w = 24, d = 16, h = 12 },
	persistent = { Ground = true, Hills = true, Far = true, Skyline = true, Gate = true }, -- ModelStreamingMode
	-- M14 D1 (owner: "a much larger gap between neighbouring plots"; lead's art direction): a small winter park in each
	-- band between neighbouring plot columns, both rows. Measured from Grid / Land.maxBounds and the street: nothing
	-- within (largest land half-width + `post` + `margin`) of a column centre (72 at pitch 192), trees only where the
	-- height envelope allows them (E.verge clear of the plots' keep-clear) and nothing closer than `minDepth` to the
	-- street's keep-clear. Depths are studs from the street keep-clear edge on that row's side; u is across the gap (studs
	-- from its centre line), mirrored per gap (`mirror`). Kit pieces collide with nothing (like every Landscape mesh) and
	-- are placed as their bare mesh Part (no Model wrapper: half the instances).
	-- Round 2 (lead): a footpath from the crossing's kerb landing (measured: its outer edge and top, the sidewalk lift)
	-- straight into the gap, ending in a round clearing (the snowman, or the pond); flat walkable slabs, the sidewalk
	-- colour with the kerb colour as a slightly lower edge. Low snowy hedge runs (plain parts: hedge green + snow cap)
	-- along both long sides at the keep-clear edge, broken by openings. Five tree clusters over the whole depth, bushes
	-- beside the path near the street.
	gaps = {
		post = 2, margin = 6, minDepth = 8, minBand = 8,
		mirror = { 1, -1, -1, 1 }, -- per gap: north-left, north-right, south-left, south-right
		trees = { "wn_pine_m", "wn_pine_s", "wn_tree_bare", "wn_pine_m", "wn_pine_s" },
		treeScale = { 0.85, 1.15 }, jitter = 1.0, -- pine_m at 1.15 tops out at 16.8 (envelope 18 - 0.5 margin)
		-- bollard lamps (the street lamp's parts and colours, knee high so they fit the low verge envelope) flanking the
		-- opening; M15 PB ST2 (plan 3.1): EVERY bollard carries a PointLight (was the first of each pair), night only
		bollard = { u = 6, depth = 9, base = 1.2, baseTop = 0.4, poleDia = 0.4, poleTop = 1.85, glowDia = 0.9, glowY = 1.95,
			light = { brightness = 1.2, range = 16 } },
		-- path: `half` = half the paved width, `edge` = the kerb-coloured rim each side; tops below the landing's top
		-- (distinct heights, so no two faces are coplanar): main = landing top, clearing -0.03, path rim -0.06, clearing rim -0.09
		-- keepOff: kit pieces stay half + edge + keepOff = 5 from the path's centre line (a 10-wide opening)
		path = { half = 3, edge = 0.6, clearingR = 8, keepOff = 1.4, drop = { clearing = 0.03, rim = 0.06, clearingRim = 0.09 } },
		hedge = { width = 1.8, cap = 2.2, top = 1.9, capTop = 2.35, run = { 22, 30 }, gap = { 8, 12 }, color = "#2F6E50", snow = "#F2F6FC" },
		bush = { u = 10, depth = 11, scale = { 0.9, 1.05 } },
		variants = {
			-- clearing { depth, radius?, centre kit }; snowman { u, depth } when it is not the centre; clusters { u, depth,
			-- trees, radius }; extra { kit, u, depth }
			{ clearing = { 72, 14, "wn_pond" }, snowman = { 7, 50 },
				clusters = { { 13, 22, 3, 5 }, { -13, 40, 3, 5 }, { -13, 104, 4, 5 }, { 13, 122, 3, 5 }, { 0, 150, 4, 6 } } },
			{ clearing = { 60 }, extra = { "wn_snow_pile", 7, 80 },
				clusters = { { -13, 20, 3, 5 }, { 13, 44, 4, 5 }, { -12, 92, 3, 5 }, { 12, 120, 4, 5 }, { -4, 148, 3, 5 } } },
			{ clearing = { 78 }, extra = { "wn_snow_pile", -7, 98 },
				clusters = { { 13, 22, 4, 5 }, { -13, 48, 3, 5 }, { 12, 106, 3, 5 }, { -12, 130, 4, 5 }, { 5, 158, 3, 5 } } },
			{ clearing = { 66 }, extra = { "wn_snow_pile", 8, 88 },
				clusters = { { -13, 26, 3, 5 }, { 13, 44, 3, 5 }, { 12, 92, 4, 5 }, { -12, 108, 3, 5 }, { -2, 150, 4, 5 } } },
		},
	},
	baseplateColor = "#6DB25A",
	design = { coreHalf = 185.5, plotZ = 158 }, -- M14 P1: the B08 core the ring / ridge radii were laid out for
	atmosphere = { Density = 0.33, Haze = 1.2, Color = "#CBD8E3" },
}

local PALETTE = {
	lane = "#E2C496", -- BuildStreet frontPath
	signText = "#FFF6E0",
	pole = "#3A3F4B", -- BuildStreet lamp pole / base
	warm = "#FFDD78", -- BuildStreet lamp glow
	sidewalk = "#D9D2C5", -- BuildStreet sidewalk (the Gaps footpath)
	kerb = "#B8B2A7", -- BuildStreet kerb (the footpath's rim)
	hedge = "#2F6E50", -- the winter kit's hedge green (Gaps hedge runs)
	snow = "#F2F6FC", -- snow cap on the Gaps hedge runs
}

local GROUPS = { "Ground", "Verge", "Groves", "Hills", "Far", "Skyline", "Gate", "Gaps" }

-- Baseplate + Atmosphere (R-W2). Originals live as Orig_* attributes on the Landscape folder, recorded once (the first
-- build) and carried over on every rebuild, so a second run never records the already-changed values.
local ORIG = { "Orig_BaseplateColor", "Orig_BaseplateTextureTransparency", "Orig_AtmosDensity", "Orig_AtmosHaze", "Orig_AtmosColor" }
local function envTargets(): (BasePart?, Texture?, Atmosphere?)
	local bp = workspace:FindFirstChild("Baseplate")
	local tex = bp and bp:FindFirstChildWhichIsA("Texture")
	local atmo = game:GetService("Lighting"):FindFirstChildWhichIsA("Atmosphere")
	return (if bp and bp:IsA("BasePart") then bp else nil), tex, atmo
end
local function recordOriginals(folder: Instance, old: Instance?)
	local bp, tex, atmo = envTargets()
	for _, k in ORIG do
		local v = old and old:GetAttribute(k)
		if v == nil then
			if k == "Orig_BaseplateColor" then
				v = bp and bp.Color
			elseif k == "Orig_BaseplateTextureTransparency" then
				v = tex and tex.Transparency
			elseif k == "Orig_AtmosDensity" then
				v = atmo and atmo.Density
			elseif k == "Orig_AtmosHaze" then
				v = atmo and atmo.Haze
			else
				v = atmo and atmo.Color
			end
		end
		folder:SetAttribute(k, v)
	end
end
local function applyEnv()
	local bp, tex, atmo = envTargets()
	if bp then
		bp.Color = Color3.fromHex(T.baseplateColor)
	end
	if tex then
		tex.Transparency = 1
	end
	if atmo then
		atmo.Density = T.atmosphere.Density
		atmo.Haze = T.atmosphere.Haze
		atmo.Color = Color3.fromHex(T.atmosphere.Color)
	end
end
local function restoreEnv(folder: Instance)
	local bp, tex, atmo = envTargets()
	local a = folder:GetAttributes()
	if bp and a.Orig_BaseplateColor then
		bp.Color = a.Orig_BaseplateColor
	end
	if tex and a.Orig_BaseplateTextureTransparency then
		tex.Transparency = a.Orig_BaseplateTextureTransparency
	end
	if atmo then
		if a.Orig_AtmosDensity then
			atmo.Density = a.Orig_AtmosDensity
		end
		if a.Orig_AtmosHaze then
			atmo.Haze = a.Orig_AtmosHaze
		end
		if a.Orig_AtmosColor then
			atmo.Color = a.Orig_AtmosColor
		end
	end
end

return function(opts: { dryRun: boolean?, remove: boolean? }?)
	assert(game.PlaceId == 0, "wrong place")
	local dry = (opts or {}).dryRun == true
	if (opts or {}).remove == true then
		local w = workspace:FindFirstChild("HAC_World")
		local old = w and w:FindFirstChild("Landscape")
		if old then
			restoreEnv(old)
			old:Destroy()
		end
		return { removed = old ~= nil }
	end
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local shared = hac and hac:FindFirstChild("Shared")
	assert(shared and shared:FindFirstChild("Grid") and shared:FindFirstChild("Land") and shared:FindFirstChild("Tuning"),
		"ReplicatedStorage.HAC.Shared.Grid / Land / Tuning missing: sync src first")
	local Grid = require(shared.Grid) :: any
	local Land = require(shared.Land) :: any
	local Tuning = require(shared.Tuning) :: any
	local world = workspace:FindFirstChild("HAC_World")
	assert(world, "Workspace.HAC_World missing: run BuildWorld({ assets = false }) and BuildStreet first")
	local assets = hac:FindFirstChild("Assets")
	local winter = assets and assets:FindFirstChild("Winter")
	assert(winter, "ReplicatedStorage.HAC.Assets.Winter missing: run studio/ImportWinter.luau first (PLACE_STEPS.md)")
	local recipes = game:GetService("ServerStorage"):FindFirstChild("HAC_Recipes")
	local hm = recipes and recipes:FindFirstChild("WinterHeights")
	assert(hm, "ServerStorage.HAC_Recipes.WinterHeights missing: sync studio first")
	local HEIGHTS = require(hm) :: any
	local C = {}
	for k, hex in PALETTE do
		C[k] = Color3.fromHex(hex)
	end
	local E = T.envelope
	local rng = Random.new(T.seed)

	------------------------------------------------------------------ measure (read only)
	-- world AABB {x0, x1, y0, y1, z0, z1} of a part / of every BasePart under an instance
	local function partBox(cf: CFrame, size: Vector3)
		local r, u, b = cf.RightVector, cf.UpVector, cf.LookVector
		local h = size / 2
		local e = Vector3.new(
			math.abs(r.X) * h.X + math.abs(u.X) * h.Y + math.abs(b.X) * h.Z,
			math.abs(r.Y) * h.X + math.abs(u.Y) * h.Y + math.abs(b.Y) * h.Z,
			math.abs(r.Z) * h.X + math.abs(u.Z) * h.Y + math.abs(b.Z) * h.Z
		)
		local p = cf.Position
		return { x0 = p.X - e.X, x1 = p.X + e.X, y0 = p.Y - e.Y, y1 = p.Y + e.Y, z0 = p.Z - e.Z, z1 = p.Z + e.Z }
	end
	local function boundsOf(inst: Instance)
		local out = nil
		local list = inst:GetDescendants()
		table.insert(list, inst)
		for _, d in list do
			if d:IsA("BasePart") then
				local b = partBox(d.CFrame, d.Size)
				if out then
					out = { x0 = math.min(out.x0, b.x0), x1 = math.max(out.x1, b.x1), y0 = math.min(out.y0, b.y0), y1 = math.max(out.y1, b.y1),
						z0 = math.min(out.z0, b.z0), z1 = math.max(out.z1, b.z1) }
				else
					out = b
				end
			end
		end
		return out
	end

	-- keep-clear rectangles (XZ; y1 for the record). kind "core" = defines the height envelope and may not be covered by
	-- anything raised; "spot" = may not be covered by anything raised (ground may pass under it)
	local keep = {}
	local function keepRect(name: string, kind: string, b, groundOk: boolean?)
		table.insert(keep, { name = name, kind = kind, x0 = b.x0, x1 = b.x1, z0 = b.z0, z1 = b.z1, y1 = b.y1, groundOk = groundOk == true })
	end

	-- plots at MAXIMUM land (BuildWorld builds every level's strips for every plot, locked or not)
	local plotsFolder = world:FindFirstChild("Plots")
	assert(plotsFolder, "HAC_World.Plots missing")
	local maxB = Land.maxBounds(Tuning)
	local lx0, lx1, lz0, lz1 = Land.studRect(maxB) -- plot-local studs of the largest land
	local LIP = Grid.LIP
	local plots = {}
	for n = 1, #Grid.COLUMNS * 2 do
		local plot = plotsFolder:FindFirstChild("Plot" .. n)
		assert(plot and plot:FindFirstChild("Floor") and plot:FindFirstChild("Land"), `Plot{n} or its Floor / Land missing: run BuildWorld`)
		local b = boundsOf(plot)
		-- the measured box must agree with Grid / Land (guards against a stale world or a changed Tuning.LAND)
		local origin = plot.Floor.CFrame * CFrame.new(0, 0.5, 0) -- == World.plotOrigin
		local far = origin:PointToWorldSpace(Vector3.new(0, 0, lz0 - LIP))
		local sideA = origin:PointToWorldSpace(Vector3.new(lx0, 0, 0))
		local sideB = origin:PointToWorldSpace(Vector3.new(lx1, 0, 0))
		assert(math.abs(math.min(sideA.X, sideB.X) - b.x0) < 0.6 and math.abs(math.max(sideA.X, sideB.X) - b.x1) < 0.6
			and (math.abs(far.Z - b.z0) < 0.6 or math.abs(far.Z - b.z1) < 0.6), `Plot{n} bounds disagree with Land.maxBounds: re-run BuildWorld`)
		keepRect("Plot" .. n, "core", b)
		table.insert(plots, { plot = plot, origin = origin, box = b })
	end

	-- Build / Plot view camera envelope (plot-local): every Land.CAMERA_TABLES entry of this grid mode (any FieldOfView,
	-- landscape and portrait) plus Land.planView over four screens x every level x five ghost cells (the computed view)
	local cam = { x0 = 0, x1 = 0, y1 = 0, z1 = -math.huge }
	local function addCam(o)
		cam.x0 = math.min(cam.x0, o.x)
		cam.x1 = math.max(cam.x1, o.x)
		cam.y1 = math.max(cam.y1, o.y)
		cam.z1 = math.max(cam.z1, o.z)
	end
	for _, byBounds in (Land.CAMERA_TABLES or {})[Grid.MODE] or {} do
		for _, e in byBounds do
			for _, l in { e.landscape, e.portrait } do
				addCam({ x = l[1], y = l[2], z = l[3] })
			end
		end
	end
	for _, wh in { { 844, 390 }, { 390, 844 }, { 1024, 768 }, { 1920, 1080 } } do
		local w, h = wh[1], wh[2]
		local ins = { 0, 0, 0, 0 }
		local view = { w = w, h = h, insets = ins, bar = (Land.placingBar(w, h, ins, 1)), fov = Land.FOV }
		for lv = 1, Land.count(Tuning) do
			local b = Land.bounds(lv, Tuning)
			for _, c in { { b.x0, b.z0 }, { b.x1, b.z0 }, { b.x0, b.z1 }, { b.x1, b.z1 }, { (b.x0 + b.x1) // 2, (b.z0 + b.z1) // 2 } } do
				local ok, p = pcall(Land.planView, view, b, c[1], c[2], nil)
				if ok and type(p) == "table" and type(p.offset) == "table" then
					addCam(p.offset)
				end
			end
		end
	end
	assert(cam.z1 > 0, "no Build view camera found (Land.CAMERA_TABLES / Land.planView)")
	-- each plot's camera column: the hull of its land and every camera position, ground to the highest camera
	for n, P in plots do
		local cx0, cx1 = math.min(lx0, cam.x0), math.max(lx1, cam.x1)
		local czFar, czNear = lz0 - LIP, cam.z1
		local a = P.origin:PointToWorldSpace(Vector3.new(cx0, 0, czFar))
		local b = P.origin:PointToWorldSpace(Vector3.new(cx1, 0, czNear))
		keepRect("BuildCam_Plot" .. n, "core", { x0 = math.min(a.X, b.X), x1 = math.max(a.X, b.X), z0 = math.min(a.Z, b.Z), z1 = math.max(a.Z, b.Z),
			y1 = P.origin.Y + cam.y1 })
	end

	-- street, shop, plazas (BuildStreet), and the stock SpawnLocation BuildWorld moved out of the way
	local streetB, shopB, plazaB
	for _, nm in { "Street", "Shop", "Plaza" } do
		local inst = world:FindFirstChild(nm)
		assert(inst, `HAC_World.{nm} missing: run BuildStreet`)
		local b = boundsOf(inst)
		keepRect(nm, "core", b)
		if nm == "Street" then
			streetB = b
		elseif nm == "Shop" then
			shopB = b
		else
			plazaB = b
		end
	end
	-- M14 D1 round 2: the Gaps footpath starts at a crossing's kerb landing, inside the Street box (that box is one
	-- rectangle over the whole street incl. the Garden Stall). A walk slab may lie in it only where no real Street part is:
	-- it is checked against every Street BasePart's own box instead (touching is fine).
	local streetParts = {}
	for _, d in world.Street:GetDescendants() do
		if d:IsA("BasePart") then
			local b = partBox(d.CFrame, d.Size)
			b.name = d.Name
			table.insert(streetParts, b)
		end
	end
	local function walkHitsStreet(b): string?
		for _, p in streetParts do
			if b.x0 < p.x1 - T.eps and b.x1 > p.x0 + T.eps and b.z0 < p.z1 - T.eps and b.z1 > p.z0 + T.eps and b.y0 < p.y1 - T.eps and b.y1 > p.y0 + T.eps then
				return p.name
			end
		end
		return nil
	end
	local stock = workspace:FindFirstChild("SpawnLocation")
	if stock and stock:IsA("BasePart") then
		keepRect("StockSpawn", "spot", partBox(stock.CFrame, stock.Size), true)
	end
	local SC = table.clone(T.santa)
	-- M14 P1: measured, like everything else: Santa's stand (BuildStreet's SantaSpawn attribute SantaStand) + the corner's
	-- offset from it (T.santa was measured with the stand at (-146, 27.5): centre +0.5 / +3)
	do
		local sp = world:FindFirstChild("Street") and world.Street:FindFirstChild("Santa") and world.Street.Santa:FindFirstChild("SantaSpawn")
		local stand = sp and sp:GetAttribute("SantaStand")
		if typeof(stand) == "CFrame" then
			SC.x, SC.z = stand.Position.X + 0.5, stand.Position.Z + 3
		end
	end
	local santaRect = { x0 = SC.x - SC.w / 2, x1 = SC.x + SC.w / 2, z0 = SC.z - SC.d / 2, z1 = SC.z + SC.d / 2, y1 = SC.h }
	keepRect("SantaCorner", "core", santaRect)

	-- derived layout numbers (all measured)
	local plotX0, plotX1, plotZ0, plotZ1 = math.huge, -math.huge, math.huge, -math.huge
	for _, P in plots do
		plotX0, plotX1 = math.min(plotX0, P.box.x0), math.max(plotX1, P.box.x1)
		plotZ0, plotZ1 = math.min(plotZ0, P.box.z0), math.max(plotZ1, P.box.z1)
	end
	local coreW = math.min(shopB.x0, streetB.x0, plotX0) -- west edge (shop back)
	local coreE = math.max(plazaB.x1, streetB.x1, plotX1) -- east edge (leaderboard plaza)
	local streetHalf = math.max(-streetB.z0, streetB.z1) -- street envelope |z| (front paths)
	local midX = (coreW + coreE) / 2
	-- M14 P1: the far ring and the ridges were laid out round the B08 core (half width 185.5, plots to |z| 158, measured
	-- at columns +-92 with the old land ladder); a larger town pushes them out by how much the core grew
	local grow = math.max(0, (coreE - coreW) / 2 - T.design.coreHalf, math.max(-plotZ0, plotZ1) - T.design.plotZ)
	local vista = { x0 = coreE, x1 = coreE + T.vista.len, z0 = -T.vista.half, z1 = T.vista.half }
	-- a T-table offset from a measured edge: "W" / "E" = coreW / coreE, "N" / "S" = plotZ0 / plotZ1, "St" = the street
	-- envelope on the offset's side (+-streetHalf), "0" = the axis
	local EDGE = { W = coreW, E = coreE, N = plotZ0, S = plotZ1, ["0"] = 0 }
	local function at(xe: string, dx: number, ze: string, dz: number): (number, number)
		local z = if ze == "St" then (if dz < 0 then -streetHalf else streetHalf) + dz else EDGE[ze] + dz
		return EDGE[xe] + dx, z
	end

	------------------------------------------------------------------ plan (pure: specs only)
	local specs = {}
	local function add(group: string, class: string, name: string, size: Vector3, cf: CFrame, color: Color3, flags, extra)
		local s = { group = group, class = class, name = name, size = size, cframe = cf, color = color }
		for k, v in flags do
			s[k] = v
		end
		for k, v in extra or {} do
			s[k] = v
		end
		table.insert(specs, s)
		return s
	end
	local function box(group, name, x0, x1, y0, y1, z0, z1, color, flags)
		return add(group, "Part", name, Vector3.new(x1 - x0, y1 - y0, z1 - z0), CFrame.new((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), color, flags)
	end
	local GROUND = { kind = "ground", shadow = false }
	local G0 = T.ground.top

	-- a kit clone: pivot = base centre on the ground, yaw in degrees, uniform scale, optional mirror (local X flipped)
	local tmplInfo: { [string]: { parts: number, colliders: { { y: number, r: number } } } } = {}
	for _, m in winter:GetChildren() do
		local info = { parts = 0, colliders = {} }
		for _, d in m:GetDescendants() do
			if d:IsA("BasePart") then
				info.parts += 1
				if d.Name == "Collider" then
					table.insert(info.colliders, { y = d.Position.Y, r = d.Size.X / 2 })
				end
			end
		end
		tmplInfo[m.Name] = info
	end
	local kitCount: { [string]: number } = {}
	local function kit(group: string, id: string, x: number, z: number, yaw: number, s: number, mirror: boolean?)
		assert(winter:FindFirstChild(id) and HEIGHTS[id], `Winter/{id} missing: re-run ImportWinter / winter_heights.py`)
		kitCount[id] = (kitCount[id] or 0) + 1
		local name = `{id}_{kitCount[id]}`
		return add(group, "Kit", name, Vector3.one, CFrame.new(x, 0, z) * CFrame.Angles(0, math.rad(yaw), 0), Color3.new(),
			{ kind = "raised" }, { id = id, scale = s, mirror = mirror == true, parts = tmplInfo[id].parts })
	end
	local function yaw360(): number
		return rng:NextNumber(0, 360)
	end

	--------------------------------------------------- Ground: the meadow is the recoloured Baseplate (R-W2); only the lane is a part
	box("Ground", "Lane", coreE, coreE + T.lane.len, T.lane.top - 1, T.lane.top, -T.lane.half, T.lane.half, C.lane, GROUND)

	--------------------------------------------------- Verge: snowy hedges on the blockout's hedge runs, drifts at their outer feet
	local H = T.hedge
	rng = Random.new(T.seed + 1) -- one stream per group, so a change in one group never reshuffles another
	local function hedgeRun(axis: string, fixed: number, from: number, to: number)
		local a = from
		while a + H.len <= to + T.eps do
			local c = a + H.len / 2
			-- a gap where the run meets Santa's corner (segment + its foot drift, kept E.raised clear)
			local reach = H.len / 2 + T.envelope.raised + H.driftOff + 2
			local sx0, sx1, sz0, sz1 = fixed - reach, fixed + reach, c - reach, c + reach
			if axis == "x" then
				sx0, sx1, sz0, sz1 = c - reach, c + reach, fixed - reach, fixed + reach
			end
			if sx1 > santaRect.x0 and sx0 < santaRect.x1 and sz1 > santaRect.z0 and sz0 < santaRect.z1 then
				a += H.len + H.gap
				continue
			end
			local flip = rng:NextNumber() < 0.5
			if axis == "x" then
				kit("Verge", "wn_hedge", c, fixed, if flip then 0 else 180, 1)
			else
				kit("Verge", "wn_hedge", fixed, c, if flip then 90 else 270, 1)
			end
			if rng:NextNumber() < H.driftChance then
				local kinds = { "wn_drift_4", "wn_drift_7", "wn_drift_2" }
				local k = kinds[rng:NextInteger(1, 3)]
				local off = H.driftOff * (if fixed > 0 then 1 else -1)
				local along = c + rng:NextNumber(-4, 4)
				if axis == "x" then
					kit("Verge", k, along, fixed + off, if fixed > 0 then 0 else 180, 1)
				else
					kit("Verge", k, fixed + off, along, if fixed < 0 then 90 else 270, 1)
				end
			end
			a += H.len + H.gap
		end
	end
	local hz = H.dist + H.depth / 2
	hedgeRun("x", plotZ0 - hz, plotX0, plotX1)
	hedgeRun("x", plotZ1 + hz, plotX0, plotX1)
	for _, xs in { plotX0 - hz, plotX1 + hz } do
		hedgeRun("z", xs, plotZ0, -streetHalf - H.sideStart)
		hedgeRun("z", xs, streetHalf + H.sideStart, plotZ1)
	end
	local laneFrom, laneTo = coreE + H.dist, coreE + T.gate.dx + 3 * (H.len + H.gap)
	hedgeRun("x", -(T.lane.half + 3), laneFrom, laneTo)
	hedgeRun("x", T.lane.half + 3, laneFrom, laneTo)

	--------------------------------------------------- Hills: walkable snow hills (Ball colliders) on the blockout's caps, knolls, ridges
	local function ringPos(side: string, along: number, off: number): (number, number)
		if side == "N" then
			return along, plotZ0 - off
		elseif side == "S" then
			return along, plotZ1 + off
		elseif side == "W" then
			return coreW - off, along
		end
		return coreE + off, along
	end
	rng = Random.new(T.seed + 2)
	for _, hd in T.nearHills.list do
		local x, z = ringPos(hd[1], hd[2], T.nearHills.dist + hd[3] + (hd[5] or 0))
		kit("Hills", hd[4], x, z, yaw360(), hd[3] / (if hd[4] == "wn_hill_100" then 50 else 30))
	end
	for _, hd in T.midHills.list do
		local x, z = ringPos(hd[1], hd[2], T.midHills.dist + hd[3])
		kit("Hills", "wn_hill_100", x, z, yaw360(), hd[3] / 50)
	end
	for _, k in T.knolls do
		local x, z = at(k[1], k[2], k[3], k[4])
		kit("Hills", "wn_knoll_30", x, z, yaw360(), k[5])
	end
	for _, r in T.ridges do
		local a = math.rad(r[1])
		-- long axis tangential to the ring (B08: 90 - phi + 90 +- 15)
		kit("Hills", "wn_ridge_160", midX + (r[2] + grow) * math.cos(a), (r[2] + grow) * math.sin(a), 180 - r[1] + rng:NextNumber(-15, 15), r[3])
	end

	--------------------------------------------------- Groves: mixed kit trees on the blockout's grove discs, tall pines further out
	local G = T.grove
	rng = Random.new(T.seed + 3)
	local function grove(cx: number, cz: number, n: number, kinds: { string }, radius: number)
		local o = rng:NextInteger(0, #kinds - 1)
		for i = 1, n do -- golden-angle disc, jittered
			local a, r = i * 2.399963, radius * math.sqrt((i - 0.5) / n)
			kit("Groves", kinds[(i + o) % #kinds + 1], cx + r * math.cos(a) + rng:NextNumber(-G.jitter, G.jitter),
				cz + r * math.sin(a) + rng:NextNumber(-G.jitter, G.jitter), yaw360(), rng:NextNumber(G.scale[1], G.scale[2]))
		end
		if rng:NextNumber() < G.bushChance then
			kit("Groves", "wn_bush", cx + rng:NextNumber(-radius, radius), cz + radius + 2, yaw360(), rng:NextNumber(0.8, 1.1))
		end
	end
	local gEdge = G.dist + G.radius + G.canopy -- cluster centre distance from the keep-clear edge
	for _, sz in { -1, 1 } do
		local cz = sz * (streetHalf + plotZ1) / 2 -- side lots, halfway between the street envelope and the row's far edge
		grove(plotX0 - gEdge, cz, G.sideTrees, G.mix, G.radius)
		grove(plotX1 + gEdge, cz, G.sideTrees, G.mix, G.radius)
		grove(coreW - gEdge, sz * G.westZ, G.sideTrees, G.mix, G.radius) -- west of the shop, clear of the stock spawn
		local zb = (if sz < 0 then plotZ0 else plotZ1) + sz * gEdge
		local cols = Grid.COLUMNS
		for k = 0, #cols do
			local x = if k == 0 then plotX0 + G.radius elseif k == #cols then plotX1 - G.radius else (cols[k] + cols[k + 1]) / 2
			grove(x, zb, G.backTrees, G.mix, G.radius)
		end
	end
	for _, t in G.tall do
		local x, z = at(t[1], t[2], t[3], t[4])
		grove(x, z, G.tallTrees, G.tallMix, G.tallRadius)
	end

	--------------------------------------------------- Far: three mountain silhouettes on a ring, varied in scale, yaw and mirror
	local F = T.far
	rng = Random.new(T.seed + 4)
	local k = 0
	for i = 0, math.floor(360 / F.step) - 1 do
		local deg = i * F.step + F.first
		local wrapped = (deg + 180) % 360 - 180
		if math.abs(wrapped) >= F.gapDeg then
			local a = math.rad(deg)
			local rad = F.radius + grow + (i % 3) * F.jitter
			local kind = k % 3 + 1
			local s = F.scales[kind] * rng:NextNumber(0.94, 1.0)
			-- front (-Z) faces the town: yaw = 90 - phi
			kit("Far", F.kits[kind], midX + rad * math.cos(a), rad * math.sin(a), 90 - deg + rng:NextNumber(-F.yawJitter, F.yawJitter), s,
				(k // 3) % 2 == 1)
			k += 1
		end
	end

	--------------------------------------------------- Skyline: the distant town beyond the end of Maple Lane (front -X, toward the town)
	kit("Skyline", "wn_skyline", coreE + T.skyline.dx, 0, 90, T.skyline.scale)

	--------------------------------------------------- Gate: the kit gate across the lane, the street's name on its SignFace (both faces)
	local gateSpec = kit("Gate", "wn_gate", coreE + T.gate.dx, 0, 0, 1)
	gateSpec.labels = { { face = Enum.NormalId.Left, text = T.gate.text }, { face = Enum.NormalId.Right, text = T.gate.text } }

	--------------------------------------------------- dressing: lane drifts and fences, snow piles, snowmen, the pond (sparingly)
	local D = T.dressing
	rng = Random.new(T.seed + 5)
	for i = 0, D.laneDrifts.count - 1 do
		local x = coreE + D.laneDrifts.from + i * D.laneDrifts.every + rng:NextNumber(-D.laneDrifts.jitter, D.laneDrifts.jitter)
		for _, sz in { -1, 1 } do
			if rng:NextNumber() < D.laneDrifts.chance then
				local kinds = { "wn_drift_4", "wn_drift_7", "wn_drift_2" }
				kit("Verge", kinds[rng:NextInteger(1, 3)], x, sz * (T.lane.half + D.laneDrifts.off), if sz > 0 then 0 else 180, 1)
			end
		end
	end
	for i = 0, D.laneFences.count - 1 do
		for _, sz in { -1, 1 } do
			kit("Verge", "wn_fence", coreE + D.laneFences.from + i * D.laneFences.every, sz * (T.lane.half + D.laneFences.off),
				if sz < 0 then 0 else 180, 1)
		end
	end
	for _, p in D.piles do
		local x, z = at(p[1], p[2], p[3], p[4])
		kit("Verge", "wn_snow_pile", x, z, yaw360(), 1)
	end
	for _, p in D.snowmen do
		local x, z = at(p[1], p[2], p[3], p[4])
		kit("Groves", "wn_snowman", x, z, p[5], p[6])
	end
	do
		local x, z = at(D.pond[1], D.pond[2], D.pond[3], D.pond[4])
		kit("Groves", "wn_pond", x, z, yaw360(), 1)
		x, z = at(D.pondFence[1], D.pondFence[2], D.pondFence[3], D.pondFence[4])
		kit("Verge", "wn_fence", x, z, D.pondFence[5], 1)
	end

	--------------------------------------------------- Gaps (M14 D1): a winter park strip between neighbouring plots, see T.gaps
	local fails: { string } = {}
	local gapInfo = {}
	do
		local GP = T.gaps
		rng = Random.new(T.seed + 6)
		local nCols = #Grid.COLUMNS
		local landHalf = math.max(math.abs(lx0), math.abs(lx1))
		-- footprint radius of a kit clone (its height grid's farthest corner from the pivot, scaled)
		local function kitR(id: string, s: number): number
			local g = HEIGHTS[id]
			local r = 0
			for _, c in { { g.x0, g.z0 }, { g.x0 + g.cw * #g.h[1], g.z0 }, { g.x0, g.z0 + g.cd * #g.h }, { g.x0 + g.cw * #g.h[1], g.z0 + g.cd * #g.h } } do
				r = math.max(r, math.sqrt(c[1] * c[1] + c[2] * c[2]))
			end
			return r * s
		end
		local function topOf(id: string, s: number): number
			local mx = 0
			for _, row in HEIGHTS[id].h do
				for _, t in row do
					if t and t > mx then
						mx = t
					end
				end
			end
			return mx * s
		end
		local gi = 0
		for row = 1, 2 do
			local rs = if row == 1 then -1 else 1 -- north row z < 0
			local edge = if row == 1 then streetB.z0 else streetB.z1 -- the street's keep-clear edge on this side
			local farZ = if row == 1 then plotZ0 else plotZ1
			local length = math.abs(farZ - edge)
			for k = 1, nCols - 1 do
				gi += 1
				local A, B = plots[(row - 1) * nCols + k], plots[(row - 1) * nCols + k + 1]
				local colA, colB = Grid.COLUMNS[k], Grid.COLUMNS[k + 1]
				local gc = (colA + colB) / 2
				-- low band: from Grid / Land (column pitch, largest land, wall posts, margin), and never wider than the
				-- measured plot boxes allow; tall band: E.verge clear of the measured plot keep-clear (height envelope)
				local lowHW = math.min((colB - colA) / 2 - (landHalf + GP.post + GP.margin), (B.box.x0 - A.box.x1) / 2 - GP.post - GP.margin)
				local tallHW = (B.box.x0 - A.box.x1) / 2 - E.verge
				local info = { gap = gi, row = row, x = gc, lowHalfWidth = lowHW, tallHalfWidth = tallHW, length = length, pieces = 0, skipped = false }
				table.insert(gapInfo, info)
				if lowHW < GP.minBand then
					info.skipped = true
					continue
				end
				local m = GP.mirror[(gi - 1) % #GP.mirror + 1]
				local V = GP.variants[(gi - 1) % #GP.variants + 1]
				local PA = GP.path
				local function wpos(u: number, depth: number): (number, number)
					return gc + m * u, edge + rs * depth
				end
				-- the crossing's kerb landing on this side (BuildStreet: Crossings.<name>_Landing<side>): the path starts at its
				-- outer edge, flush with its top (the sidewalk lift)
				local landing
				local cr = world:FindFirstChild("Street") and world.Street:FindFirstChild("Crossings")
				for _, p in (if cr then cr:GetChildren() else {}) do
					if p:IsA("BasePart") and string.find(p.Name, "_Landing", 1, true) and math.abs(p.Position.X - gc) < lowHW
						and p.Position.Z * rs > 0 then
						landing = partBox(p.CFrame, p.Size)
					end
				end
				local cDepth, cR, cKit = V.clearing[1], V.clearing[2] or PA.clearingR, V.clearing[3] or "wn_snowman"
				local corridor = PA.half + PA.edge + PA.keepOff -- kit pieces keep this far from the path's centre line
				local dStart = math.huge
				if landing then
					local top = landing.y1
					dStart = ((if rs < 0 then landing.z0 else landing.z1) - edge) * rs
					local chord = cDepth - math.sqrt(cR * cR - PA.half * PA.half)
					local WALK = { kind = "ground", walk = true, shadow = false }
					local function slab(name, hw, d0, d1, y1, color)
						local xa, za = wpos(-hw, d0)
						local xb, zb = wpos(hw, d1)
						box("Gaps", name, math.min(xa, xb), math.max(xa, xb), 0, y1, math.min(za, zb), math.max(za, zb), color, WALK)
					end
					local function disc(name, r, y1, color)
						local x, z = wpos(0, cDepth)
						add("Gaps", "Part", name, Vector3.new(y1, 2 * r, 2 * r), CFrame.new(x, y1 / 2, z) * CFrame.Angles(0, 0, math.pi / 2), color, WALK,
							{ shape = Enum.PartType.Cylinder })
					end
					slab(`Path{gi}_Walk`, PA.half, dStart, chord, top, C.sidewalk)
					slab(`Path{gi}_Rim`, PA.half + PA.edge, dStart, cDepth, top - PA.drop.rim, C.kerb)
					disc(`Path{gi}_Clearing`, cR, top - PA.drop.clearing, C.sidewalk)
					disc(`Path{gi}_ClearingRim`, cR + PA.edge, top - PA.drop.clearingRim, C.kerb)
					info.pieces += 4
					info.path = { fromDepth = dStart, clearingDepth = cDepth, clearingR = cR, top = top }
				else
					info.path = false
				end
				-- does a piece of radius rr at (u, depth) touch the path corridor or the clearing (with its keep-off)?
				local function onPath(u: number, depth: number, rr: number): boolean
					if depth + rr > dStart and depth - rr < cDepth and math.abs(u) - rr < corridor then
						return true
					end
					return math.sqrt(u * u + (depth - cDepth) ^ 2) - rr < cR + PA.edge + PA.keepOff
				end
				-- clamp a piece into the band (tall pieces into the tree band, low ones into the low band) and off the path:
				-- pushed sideways off the path corridor when that keeps it in the band, else dropped
				local function place(id: string, u: number, depth: number, yaw: number, s: number, free: boolean?)
					local rr = kitR(id, s)
					local tall = topOf(id, s) > E.hVerge - 0.5
					local hw = (if tall then tallHW else lowHW) - rr
					local dMin = (if tall then E.verge else GP.minDepth) + rr
					if hw < 0 or length - rr < dMin then
						return
					end
					u = math.clamp(u, -hw, hw)
					depth = math.clamp(depth, dMin, length - rr)
					if not free and landing and onPath(u, depth, rr) then
						local pushed = (if u < 0 then -1 else 1) * (corridor + rr)
						if math.abs(pushed) > hw or onPath(pushed, depth, rr) then
							info.dropped = (info.dropped or 0) + 1
							return
						end
						u = pushed
					end
					local x, z = wpos(u, depth)
					kit("Gaps", id, x, z, yaw, s)
					info.pieces += 1
				end
				-- the clearing's centre piece (the snowman faces the street; the pond any way), then a roaming snowman if any
				place(cKit, 0, cDepth, if cKit == "wn_snowman" then (if row == 1 then 180 else 0) + rng:NextNumber(-25, 25) else yaw360(), 1, true)
				if V.snowman then
					place("wn_snowman", V.snowman[1], V.snowman[2], (if row == 1 then 180 else 0) + rng:NextNumber(-25, 25), 1)
				end
				-- tree clusters over the whole depth: golden-angle discs, mixed kinds and sizes
				for _, c in V.clusters do
					local o = rng:NextInteger(0, #GP.trees - 1)
					for i = 1, c[3] do
						local a, r = i * 2.399963 + rng:NextNumber(0, 0.6), c[4] * math.sqrt((i - 0.5) / c[3])
						local id = GP.trees[(i + o) % #GP.trees + 1]
						local s = if i == 1 then GP.treeScale[2] else rng:NextNumber(GP.treeScale[1], GP.treeScale[2])
						place(id, c[1] + r * math.cos(a) + rng:NextNumber(-GP.jitter, GP.jitter), c[2] + r * math.sin(a) + rng:NextNumber(-GP.jitter, GP.jitter), yaw360(), s)
					end
				end
				-- bushes beside the path near the street, one extra accent
				for _, side in { -1, 1 } do
					place("wn_bush", side * GP.bush.u, GP.bush.depth + rng:NextNumber(-1, 1), yaw360(), rng:NextNumber(GP.bush.scale[1], GP.bush.scale[2]))
				end
				if V.extra then
					place(V.extra[1], V.extra[2], V.extra[3], yaw360(), 1)
				end
				-- low snowy hedge runs along both long sides at the keep-clear edge, broken by openings
				local HG = GP.hedge
				local HEDGE = { kind = "prop", shadow = false }
				for j, side in { -1, 1 } do
					local uc = side * (lowHW - HG.cap / 2)
					local d, n = GP.minDepth, 0
					while d < length - 8 do
						local len = math.min(rng:NextNumber(HG.run[1], HG.run[2]), length - d)
						if len < 8 then
							break
						end
						n += 1
						local tag = string.format("Hedge%d_%d_%d", gi, j, n)
						local xa, za = wpos(uc - HG.width / 2, d)
						local xb, zb = wpos(uc + HG.width / 2, d + len)
						box("Gaps", tag .. "_Body", math.min(xa, xb), math.max(xa, xb), 0, HG.top, math.min(za, zb), math.max(za, zb), C.hedge, HEDGE)
						xa, za = wpos(uc - HG.cap / 2, d - 0.1)
						xb, zb = wpos(uc + HG.cap / 2, d + len + 0.1)
						box("Gaps", tag .. "_Snow", math.min(xa, xb), math.max(xa, xb), HG.top - 0.05, HG.capTop, math.min(za, zb), math.max(za, zb), C.snow, HEDGE)
						info.pieces += 2
						d += len + rng:NextNumber(HG.gap[1], HG.gap[2])
					end
				end
				-- two bollard lamps flanking the opening; the first carries the gap's PointLight
				local BL = GP.bollard
				for j, side in { -1, 1 } do
					local x, z = wpos(side * BL.u, BL.depth)
					local tag = string.format("Bollard%d_%d", gi, j)
					local LAMP = { kind = "prop", shadow = false }
					box("Gaps", tag .. "_Base", x - BL.base / 2, x + BL.base / 2, 0, BL.baseTop, z - BL.base / 2, z + BL.base / 2, C.pole, LAMP)
					add("Gaps", "Part", tag .. "_Pole", Vector3.new(BL.poleTop - BL.baseTop, BL.poleDia, BL.poleDia),
						CFrame.new(x, (BL.baseTop + BL.poleTop) / 2, z) * CFrame.Angles(0, 0, math.pi / 2), C.pole, LAMP, { shape = Enum.PartType.Cylinder })
					add("Gaps", "Part", tag .. "_Glow", Vector3.new(BL.glowDia, BL.glowDia, BL.glowDia), CFrame.new(x, BL.glowY, z), C.warm, LAMP,
						{ shape = Enum.PartType.Ball, material = Enum.Material.Neon, light = BL.light }) -- M15 PB ST2: both lit (plan 3.1)
					info.pieces += 3
				end
			end
		end
	end

	------------------------------------------------------------------ self-check (pure, on the plan)
	local function rectSep(x0, x1, z0, z1, r): number -- > 0 gap (Euclidean), <= 0 overlap depth
		local sep = math.max(r.x0 - x1, x0 - r.x1, r.z0 - z1, z0 - r.z1)
		if sep <= 0 then
			return sep
		end
		local dx = math.max(r.x0 - x1, x0 - r.x1, 0)
		local dz = math.max(r.z0 - z1, z0 - r.z1, 0)
		return math.sqrt(dx * dx + dz * dz)
	end
	local function distCore(x0, x1, z0, z1): number
		local d = math.huge
		for _, r in keep do
			if r.kind == "core" then
				d = math.min(d, rectSep(x0, x1, z0, z1, r))
			end
		end
		return d
	end
	local function allowedTop(d: number): number
		if d < E.verge then
			return E.hVerge
		elseif d < E.near then
			return E.hNear
		end
		return math.min(E.hNear + (d - E.near) * E.slope, E.cap)
	end
	local function inVista(x0, x1, z0, z1): boolean
		return x0 < vista.x1 and x1 > vista.x0 and z0 < vista.z1 and z1 > vista.z0
	end
	-- a kit clone, cell by cell of its height grid (WinterHeights: the highest triangle over each 1/16 x 1/16 of its XZ
	-- bbox, from the real meshes): each cell's world XZ box (its four corners turned, scaled, mirrored) and its top Y
	local function eachCell(s, fn)
		local g = HEIGHTS[s.id]
		local mx = if s.mirror then -1 else 1
		for j, row in g.h do
			for i, top in row do
				if top then
					local ax, az = g.x0 + (i - 1) * g.cw, g.z0 + (j - 1) * g.cd
					local x0, x1, z0, z1 = math.huge, -math.huge, math.huge, -math.huge
					for _, c in { { ax, az }, { ax + g.cw, az }, { ax, az + g.cd }, { ax + g.cw, az + g.cd } } do
						local w = s.cframe:PointToWorldSpace(Vector3.new(c[1] * mx * s.scale, 0, c[2] * s.scale))
						x0, x1, z0, z1 = math.min(x0, w.X), math.max(x1, w.X), math.min(z0, w.Z), math.max(z1, w.Z)
					end
					fn(x0, x1, z0, z1, s.cframe.Y + top * s.scale)
				end
			end
		end
	end

	local parts = 0
	local worst = { gap = math.huge, margin = math.huge }
	for ix, s in specs do
		parts += s.parts or 1
		if s.class == "Kit" then
			local nf = #fails
			local isGate = s.group == "Gate"
			eachCell(s, function(x0, x1, z0, z1, top)
				if #fails > nf then
					return -- one failure line per piece is enough
				end
				if top <= T.eps then
					return -- sunk below the ground: invisible
				end
				local d = math.huge
				for _, r in keep do
					local gap = rectSep(x0, x1, z0, z1, r)
					if gap < E.raised - T.eps then
						table.insert(fails, `{s.name} within {E.raised} studs of {r.name} (gap {string.format("%.2f", gap)})`)
						return
					end
					if r.kind == "core" then
						d = math.min(d, gap)
					end
				end
				worst.gap = math.min(worst.gap, d)
				if isGate then
					if d < T.gate.minDist - T.eps or top > T.gate.maxTop + T.eps then
						table.insert(fails, `{s.name} gate piece outside its allowance (d {math.floor(d)}, top {string.format("%.1f", top)})`)
					end
					return
				end
				worst.margin = math.min(worst.margin, allowedTop(d) - top)
				if top > allowedTop(d) + T.eps then
					table.insert(fails, `{s.name} top {string.format("%.1f", top)} above the envelope {string.format("%.1f", allowedTop(d))} at d {math.floor(d)}`)
				elseif top > T.vista.maxTop + T.eps and inVista(x0, x1, z0, z1) then
					table.insert(fails, `{s.name} rises into the east vista (top {string.format("%.1f", top)})`)
				end
			end)
			-- walkable hills: the visible footprint of every Ball collider keeps E.raised from every keep-clear rectangle
			for _, c in tmplInfo[s.id].colliders do
				local cy, R = c.y * s.scale, c.r * s.scale
				if cy + R > T.eps then
					local fr = if cy >= 0 then R else math.sqrt(R * R - cy * cy)
					local p = s.cframe.Position
					for _, r in keep do
						if rectSep(p.X - fr, p.X + fr, p.Z - fr, p.Z + fr, r) < E.raised - T.eps then
							table.insert(fails, `{s.name} collider within {E.raised} studs of {r.name}`)
							break
						end
					end
				end
			end
		else
			local b = partBox(s.cframe, s.size)
			if s.kind == "prop" then
				-- M14 D1: a raised plain part (the Gaps bollards): the same rules as a kit cell
				local d = math.huge
				for _, r in keep do
					local gap = rectSep(b.x0, b.x1, b.z0, b.z1, r)
					if gap < E.raised - T.eps then
						table.insert(fails, `{s.name} within {E.raised} studs of {r.name} (gap {string.format("%.2f", gap)})`)
					end
					if r.kind == "core" then
						d = math.min(d, gap)
					end
				end
				worst.gap = math.min(worst.gap, d)
				worst.margin = math.min(worst.margin, allowedTop(d) - b.y1)
				if b.y1 > allowedTop(d) + T.eps then
					table.insert(fails, `{s.name} top {string.format("%.1f", b.y1)} above the envelope {string.format("%.1f", allowedTop(d))} at d {math.floor(d)}`)
				end
			else
				for _, r in keep do
					if rectSep(b.x0, b.x1, b.z0, b.z1, r) < -T.eps and not r.groundOk and not (s.walk and r.name == "Street") then
						table.insert(fails, `{s.name} covers {r.name}`)
					end
				end
				local hit = s.walk and walkHitsStreet(b)
				if hit then
					table.insert(fails, `{s.name} overlaps Street part {hit}`)
				end
				if b.y1 > T.ground.maxTop + T.eps then
					table.insert(fails, `{s.name} ground top {b.y1} > {T.ground.maxTop}`)
				end
			end
		end
		if ix % 40 == 0 then
			task.wait()
		end
	end
	if parts > T.budget then
		table.insert(fails, `part budget: {parts} > {T.budget}`)
	end

	local groups: { [string]: number } = {}
	for _, s in specs do
		groups[s.group] = (groups[s.group] or 0) + (s.parts or 1)
	end
	local result = {
		dryRun = dry,
		parts = parts,
		pieces = #specs,
		groups = groups,
		kits = kitCount,
		failures = fails,
		closestRaisedGap = worst.gap, -- studs from the nearest core keep-clear rectangle (verge hedges: 6)
		tightestEnvelopeMargin = worst.margin, -- studs under the allowed top, worst cell
		cameraEnvelope = cam, -- plot-local
		core = { west = coreW, east = coreE, plotX = { plotX0, plotX1 }, plotZ = { plotZ0, plotZ1 }, streetHalf = streetHalf },
		keepClear = keep,
		gaps = gapInfo, -- M14 D1: per gap { gap, row, x, lowHalfWidth, tallHalfWidth, length, pieces, skipped }
	}
	if dry then
		return result
	end
	assert(#fails == 0, "BuildLandscape self-check failed (nothing built): " .. table.concat(fails, "; ", 1, math.min(#fails, 8)))

	------------------------------------------------------------------ build (replaces only HAC_World.Landscape)
	local old = world:FindFirstChild("Landscape")
	local root = Instance.new("Folder")
	root.Name = "Landscape"
	root:SetAttribute("HAC_Kit", "winter_v1")
	recordOriginals(root, old) -- before applyEnv; carried over from the old folder when there is one
	if old then
		old:Destroy()
	end
	applyEnv()
	local holders: { [string]: Model } = {}
	for _, g in GROUPS do
		local m = Instance.new("Model")
		m.Name = g
		if T.persistent[g] then
			pcall(function()
				m.ModelStreamingMode = Enum.ModelStreamingMode.Persistent
			end)
		end
		holders[g] = m
	end
	local function label(p: BasePart, lab)
		-- M15 PB SG1: the street-name style of the one sign kit (src/shared/SignKit.luau): 2.0-stud text on its own
		-- green board, drawn and lit by the same SurfaceGui (the gate's SignFace is 13.6 x 2.6: "Maple Lane" needs 10.5 x 2.6)
		local kit = game:GetService("ReplicatedStorage"):FindFirstChild("HAC")
		kit = kit and kit:FindFirstChild("Shared")
		kit = kit and kit:FindFirstChild("SignKit")
		assert(kit, "ReplicatedStorage.HAC.Shared.SignKit missing: sync src before running BuildLandscape")
		-- M15 PB ST3 fix round 3 (R15-57, RE1 RR-2): a camera following a player out east through the gate sat 2.15 studs
		-- behind the board and it filled half the view. The sign unit is the gate Model (`unit = p.Parent`), but its ONLY
		-- tested board is the SignFace (the one part with a SurfaceGui): the arch fades only while the camera is within
		-- 2.5 of the board or the board hides the head. Why not the SignFace alone (the lead's first choice): the green
		-- plate and the brown bar the words sit on are drawn by the arch's own single mesh (Base.Mesh, 6.4 x 22.4 x 45),
		-- so fading the SignFace faded the words and left a blank green plate over the top half (ST3 fix round 3 stills)
		require(kit :: ModuleScript).apply(p, lab.face, "street", lab.text, { unit = p.Parent or p })
	end
	local made, tris, lights = 0, 0, 0
	local trisByGroup: { [string]: number } = {}
	for ix, s in specs do
		if s.class == "Kit" then
			local m = (winter:FindFirstChild(s.id) :: Model):Clone()
			m.Name = s.name
			local sc, mx = s.scale, if s.mirror then -1 else 1
			for _, d in m:GetDescendants() do
				if d:IsA("BasePart") then
					-- template parts are axis-aligned around the origin pivot: scale (and mirror) size, offset and mesh
					local p = d.Position
					d.Size *= sc
					d.CFrame = CFrame.new(p.X * mx * sc, p.Y * sc, p.Z * sc)
					d.Anchored = true
					d.CanTouch = false
					local sm = d:FindFirstChildOfClass("SpecialMesh")
					if sm then
						sm.Scale = Vector3.new(mx * sc, sc, sc)
						sm.Offset = Vector3.new(sm.Offset.X * mx * sc, sm.Offset.Y * sc, sm.Offset.Z * sc)
						tris += d:GetAttribute("Tris") or 0
						trisByGroup[s.group] = (trisByGroup[s.group] or 0) + (d:GetAttribute("Tris") or 0)
					end
					made += 1
				end
			end
			m.WorldPivot = CFrame.new()
			m:PivotTo(s.cframe)
			m:SetAttribute("Scale", sc)
			m:SetAttribute("Mirror", s.mirror)
			local face = m:FindFirstChild("SignFace")
			for _, lab in s.labels or {} do
				label(face :: BasePart, lab)
			end
			if s.group == "Gaps" then
				-- M14 D1 round 2: a Gaps piece is its bare mesh Part(s) (Part + SpecialMesh), without the template's Model
				-- wrappers: half the instances for the same look (nothing reads the wrappers of a Landscape piece)
				for _, d in m:GetDescendants() do
					if d:IsA("BasePart") then
						d.Name = s.name
						d:SetAttribute("Scale", sc)
						d.Parent = holders.Gaps
					end
				end
				m:Destroy()
			else
				m.Parent = holders[s.group]
			end
		else
			local p = Instance.new("Part")
			p.Name = s.name
			if s.shape then
				p.Shape = s.shape -- before Size, so a Ball / Cylinder keeps the planned size
			end
			p.Material = s.material or Enum.Material.SmoothPlastic
			p.TopSurface = Enum.SurfaceType.Smooth
			p.BottomSurface = Enum.SurfaceType.Smooth
			p.Size = s.size
			p.CFrame = s.cframe
			p.Color = s.color
			p.Anchored = true
			p.CanTouch = false
			p.CastShadow = false
			if s.kind == "prop" then
				-- M14 D1: like every Landscape mesh, players walk through the bollards (nothing to get stuck on)
				p.CanCollide = false
				p.CanQuery = false
			end
			if s.walk then
				p:SetAttribute("HAC_Walk", true) -- M14 D1: the Gaps footpath, walked on (collides, like the lane)
			end
			if s.light then
				local l = Instance.new("PointLight")
				l.Name = "Light"
				l.Color = C.warm
				l.Brightness = s.light.brightness
				l.Range = s.light.range
				l.Shadows = false
				l.Parent = p
				-- M15 PB ST2: registered by the client (World SNOW.landLight -> registerLights): soft by day, full at night,
				-- and its Light enabled at night only
				p:SetAttribute("Emissive", true)
				-- M15 PB ST3 (QB2 N1): a Neon ball reads lit by day even at the soft colour; by day the client draws the
				-- head in this material (an unlit amber globe), Neon again at night (World registerLights / relightAll)
				p:SetAttribute("DayMaterial", "SmoothPlastic")
				lights += 1
			end
			p.Parent = holders[s.group]
			made += 1
		end
		if ix % 60 == 0 then
			task.wait()
		end
	end
	for _, g in GROUPS do
		holders[g].Parent = root
		task.wait()
	end
	root:SetAttribute("Parts", made)
	root:SetAttribute("Tris", tris)
	root.Parent = world

	------------------------------------------------------------------ self-check (live, on what was built)
	-- Every built BasePart's real bounds against every keep-clear rectangle: mesh parts by their Part box (= the mesh
	-- bounds, ImportWinter), Ball colliders by their visible footprint (the cap above Y 0), the lane may touch. Flags:
	-- everything anchored and untouchable; mesh parts never collide or take queries; only hill colliders and the lane collide.
	local function obbSep(d: BasePart, r): number -- 2D separating-axis gap between d's turned box (XZ) and rect r
		local h = d.Size / 2
		local ax = { Vector2.new(d.CFrame.RightVector.X, d.CFrame.RightVector.Z), Vector2.new(d.CFrame.LookVector.X, d.CFrame.LookVector.Z) }
		local corners = {}
		for _, sx in { -1, 1 } do
			for _, sz in { -1, 1 } do
				local w = d.CFrame:PointToWorldSpace(Vector3.new(sx * h.X, 0, sz * h.Z))
				table.insert(corners, Vector2.new(w.X, w.Z))
			end
		end
		local rc = { Vector2.new(r.x0, r.z0), Vector2.new(r.x1, r.z0), Vector2.new(r.x0, r.z1), Vector2.new(r.x1, r.z1) }
		local best = -math.huge
		for _, a in { Vector2.new(1, 0), Vector2.new(0, 1), ax[1].Unit, ax[2].Unit } do
			local a0, a1, b0, b1 = math.huge, -math.huge, math.huge, -math.huge
			for _, c in corners do
				a0, a1 = math.min(a0, c:Dot(a)), math.max(a1, c:Dot(a))
			end
			for _, c in rc do
				b0, b1 = math.min(b0, c:Dot(a)), math.max(b1, c:Dot(a))
			end
			best = math.max(best, b0 - a1, a0 - b1)
		end
		return best
	end
	local live: { string } = {}
	local count = 0
	for _, d in root:GetDescendants() do
		if d:IsA("BasePart") then
			count += 1
			local isCollider = d.Name == "Collider"
			local isWalk = d:GetAttribute("HAC_Walk") == true -- M14 D1: the Gaps footpath slabs (walkable, like the lane)
			local isLane = d.Parent == holders.Ground or isWalk
			if not d.Anchored or d.CanTouch or (not isCollider and not isLane and (d.CanCollide or d.CanQuery))
				or (isCollider and not (d.CanCollide and d.CanQuery and d.Transparency == 1)) then
				table.insert(live, `{d:GetFullName()} flags`)
			end
			local b
			local model = d:FindFirstAncestorWhichIsA("Model")
			while model and model.Parent and model.Parent:IsA("Model") and model.Parent.Parent ~= root do
				model = model.Parent :: Model -- the kit clone (its Base / stage1_lights sub-models sit under it)
			end
			local round = model and model:FindFirstChild("Collider") ~= nil -- walkable hills / knolls: round in plan
			if not isCollider and round and model then
				-- a round hill mesh: its visible footprint is the circle through its bbox's farthest XZ extent (a turned
				-- square Part box would claim empty corners)
				local p, h = model:GetPivot().Position, d.Size / 2
				local o = d.Position - p
				local fr = math.max(math.abs(o.X) + h.X, math.abs(o.Z) + h.Z, math.abs(o.X) + h.Z, math.abs(o.Z) + h.X)
				b = { x0 = p.X - fr, x1 = p.X + fr, z0 = p.Z - fr, z1 = p.Z + fr }
			elseif isCollider then
				local R, cy = d.Size.X / 2, d.Position.Y
				if cy + R > T.eps then
					local fr = if cy >= 0 then R else math.sqrt(R * R - cy * cy)
					b = { x0 = d.Position.X - fr, x1 = d.Position.X + fr, z0 = d.Position.Z - fr, z1 = d.Position.Z + fr }
				end
			elseif d.Transparency < 1 then
				b = partBox(d.CFrame, d.Size)
				b.obb = d -- a turned box: separation by the separating axes of the real oriented box (a lower bound
				-- of the true distance, so conservative), not by its world AABB
			end
			if b then
				for _, r in keep do
					local gap = if b.obb then obbSep(b.obb, r) else rectSep(b.x0, b.x1, b.z0, b.z1, r)
					if (isLane and gap < -T.eps and not r.groundOk and not (isWalk and r.name == "Street")) or (not isLane and gap < E.raised - T.eps) then
						table.insert(live, `{d:GetFullName()} vs {r.name} (gap {string.format("%.2f", gap)})`)
					end
				end
				local hit = isWalk and walkHitsStreet(partBox(d.CFrame, d.Size))
				if hit then
					table.insert(live, `{d:GetFullName()} overlaps Street part {hit}`)
				end
			end
		end
	end
	if count ~= made or count > T.budget then
		table.insert(live, `built {count} BaseParts, planned {made}, budget {T.budget}`)
	end
	result.parts = made
	result.tris = tris
	result.trisByGroup = trisByGroup
	result.pointLights = lights -- M14 D1: the Gaps bollards' lights (nothing else under Landscape carries one)
	result.failures = live
	result.env = root:GetAttributes()
	print(`[BuildLandscape] {made} BaseParts, {#specs} pieces, {tris} kit triangles (manifest Tris), self-checks 0 failures`)
	assert(#live == 0, "BuildLandscape live self-check failed: " .. table.concat(live, "; ", 1, math.min(#live, 8)))
	return result
end
