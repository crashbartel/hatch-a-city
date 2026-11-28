-- Edit-mode recipe: builds Workspace.HAC_World (6 player plots Plot1..Plot6; docs/NEIGHBORHOOD.md, docs/WORLD_SOCIAL.md) and the
-- placeholder assets in ReplicatedStorage.HAC.Assets. Safe to re-run: it replaces only HAC containers it owns.
-- Economy pass (E5): no Mayor plot any more (the east end is the leaderboard plaza that BuildStreet builds); entrance
-- posts carry a larger four-sided number block at the street corner of the front path (D5).
-- Themes pass (T2, docs/LAND_NOTES.md): each plot also gets `Land` (Folder): the expansion ground of every land level in
-- ReplicatedStorage.HAC.Shared.Tuning.LAND (via Shared.Land), as folders Level2..LevelN of `Strip<i>` parts (Grid
-- cells, Floor height) plus checker `Tile`s, and a `LandBorder` lip behind them. Built dimmed ("locked") for everyone;
-- PlotService shows the owner's unlocked levels as normal ground. The `Floor` (Grid.PLOT_STUDS square) and every
-- part name and attribute are unchanged. Land is the same model turned with the plot, so rotated plots need nothing special.
-- Grid mode (worker 8, docs/GRID_NOTES.md): every plot size, porch, cradle, border, row and column number comes from
-- ReplicatedStorage.HAC.Shared.Grid (Config.GRID_MODE "LEGACY" / "A" / "B"); this recipe holds no cell size. Changing
-- the mode = sync src, then BuildWorld({assets = false}) and BuildStreet again (both read the same Grid).
-- Run order: BuildWorld({assets = false}) THEN BuildStreet (this recipe destroys the whole HAC_World).
-- Run with: loadstring(game.ServerStorage.HAC_Recipes.BuildWorld.Source)()()
return function(opts: { assets: boolean?, world: boolean? }?)
	assert(game.PlaceId == 0, "wrong place")
	local o = opts or {}
	local doAssets = o.assets ~= false
	local doWorld = o.world ~= false

	local RS = game:GetService("ReplicatedStorage")
	-- the grid (required: `require` caches modules per Studio session, so after editing Config restart / re-sync first)
	local hacFolder = RS:FindFirstChild("HAC")
	local sharedFolder = hacFolder and hacFolder:FindFirstChild("Shared")
	local gridModule = sharedFolder and sharedFolder:FindFirstChild("Grid")
	assert(gridModule, "ReplicatedStorage.HAC.Shared.Grid missing: sync src before running BuildWorld")
	local Grid = require(gridModule) :: any
	local CELL, N = Grid.CELL_STUDS, Grid.SIZE
	local SIZE = CELL * N
	local PORCH, LIP = Grid.PORCH_DEPTH, Grid.LIP
	local function col(c: { number }): Color3
		return Color3.fromRGB(c[1], c[2], c[3])
	end

	local function part(props: { [string]: any }): Part
		local p = Instance.new("Part")
		p.Anchored = true
		p.TopSurface = Enum.SurfaceType.Smooth
		p.BottomSurface = Enum.SurfaceType.Smooth
		p.Material = Enum.Material.SmoothPlastic
		for k, v in props do
			(p :: any)[k] = v
		end
		return p
	end
	local function rgb(r, g, b)
		return Color3.fromRGB(r, g, b)
	end

	local hac = RS:FindFirstChild("HAC")
	if not hac then
		hac = Instance.new("Folder")
		hac.Name = "HAC"
		hac.Parent = RS
	end
	if hac:GetAttribute("ClockOffset") == nil then
		hac:SetAttribute("ClockOffset", 0)
	end

	----------------------------------------------------------------- assets
	if doAssets then
		local old = hac:FindFirstChild("Assets")
		if old then
			old:Destroy()
		end
		local assets = Instance.new("Folder")
		assets.Name = "Assets"
		local bFolder = Instance.new("Folder")
		bFolder.Name = "Buildings"
		bFolder.Parent = assets
		local dFolder = Instance.new("Folder")
		dFolder.Name = "Decor"
		dFolder.Parent = assets

		-- A model whose pivot is bottom centre. `build(add)` adds parts positioned relative to that origin.
		local function model(name: string, parent: Instance, build: (add: (string, { [string]: any }) -> Part, m: Model) -> ())
			local m = Instance.new("Model")
			m.Name = name
			local root = part({ Name = "Root", Size = Vector3.new(7, 0.2, 7), Transparency = 1, CanCollide = false, CFrame = CFrame.new(0, 0.1, 0) })
			root.Parent = m
			m.PrimaryPart = root
			build(function(pname, props)
				local p = part(props)
				p.Name = pname
				p.Parent = m
				return p
			end, m)
			m.WorldPivot = CFrame.new(0, 0, 0)
			m:SetAttribute("Placeholder", true)
			m.Parent = parent
			return m
		end
		local WARM = rgb(255, 221, 120)

		local function home(id, wall, roof, h, w)
			model(id, bFolder, function(add, m)
				add("Body", { Size = Vector3.new(w, h, w), Color = wall, CFrame = CFrame.new(0, h / 2, 0) })
				for _, side in { 1, -1 } do
					local wdg = Instance.new("WedgePart")
					wdg.Name = "Roof"
					wdg.Anchored = true
					wdg.Material = Enum.Material.SmoothPlastic
					wdg.Size = Vector3.new(w + 0.6, 2.4, (w + 0.6) / 2)
					wdg.Color = roof
					wdg.CFrame = CFrame.new(0, h + 1.2, side * (w + 0.6) / 4) * CFrame.Angles(0, side == 1 and math.pi or 0, 0)
					wdg.Parent = m
				end
				add("Door", { Size = Vector3.new(1.2, 2.2, 0.2), Color = rgb(120, 72, 40), CFrame = CFrame.new(0, 1.1, w / 2 + 0.05) })
				add("stage1_lights", { Size = Vector3.new(1.1, 1.1, 0.2), Color = WARM, Material = Enum.Material.Neon, CFrame = CFrame.new(-w / 4 - 0.3, h * 0.62, w / 2 + 0.06) })
				add("stage2_flowers", { Size = Vector3.new(1.5, 0.45, 0.6), Color = rgb(255, 92, 160), CFrame = CFrame.new(-w / 4 - 0.3, h * 0.62 - 0.85, w / 2 + 0.3) })
				add("stage3_resident", { Size = Vector3.new(0.7, 0.9, 0.3), Color = rgb(255, 204, 153), CFrame = CFrame.new(w / 4 + 0.3, h * 0.62, w / 2 + 0.12) })
			end)
		end
		local function green(id, leaf, trunkH, crown, accent)
			model(id, bFolder, function(add)
				add("Trunk", { Size = Vector3.new(1.2, trunkH, 1.2), Color = rgb(124, 82, 46), CFrame = CFrame.new(0, trunkH / 2, 0) })
				add("Crown", { Shape = Enum.PartType.Ball, Size = Vector3.new(crown, crown, crown), Color = leaf, CFrame = CFrame.new(0, trunkH + crown * 0.38, 0) })
				add("stage1_lights", { Shape = Enum.PartType.Ball, Size = Vector3.new(0.8, 0.8, 0.8), Color = WARM, Material = Enum.Material.Neon, CFrame = CFrame.new(1.3, trunkH * 0.8, 1.3) })
				add("stage2_flowers", { Size = Vector3.new(3.4, 0.4, 3.4), Color = accent, CFrame = CFrame.new(0, 0.2, 0) })
				add("stage3_resident", { Shape = Enum.PartType.Ball, Size = Vector3.new(0.7, 0.7, 0.7), Color = rgb(64, 156, 255), CFrame = CFrame.new(-1.2, trunkH + crown * 0.85, 0.6) })
			end)
		end
		local function shop(id, wall, awning, h, w)
			model(id, bFolder, function(add)
				add("Body", { Size = Vector3.new(w, h, w - 1), Color = wall, CFrame = CFrame.new(0, h / 2, -0.5) })
				add("Top", { Size = Vector3.new(w + 0.4, 0.5, w - 0.6), Color = awning, CFrame = CFrame.new(0, h + 0.25, -0.5) })
				add("Window", { Size = Vector3.new(w * 0.6, h * 0.4, 0.2), Color = rgb(170, 225, 255), CFrame = CFrame.new(0, h * 0.5, w / 2 - 0.95) })
				add("stage1_lights", { Size = Vector3.new(w * 0.6, 0.3, 0.25), Color = WARM, Material = Enum.Material.Neon, CFrame = CFrame.new(0, h * 0.74, w / 2 - 0.92) })
				add("stage2_flowers", { Size = Vector3.new(w + 0.2, 0.3, 1.6), Color = awning, CFrame = CFrame.new(0, h * 0.82, w / 2 - 0.2) * CFrame.Angles(math.rad(18), 0, 0) })
				add("stage3_resident", { Size = Vector3.new(0.8, 1.6, 0.5), Color = rgb(255, 204, 153), CFrame = CFrame.new(w / 4 + 0.6, 0.8, w / 2 - 0.3) })
			end)
		end
		local function crownStar(id)
			local m = bFolder:FindFirstChild(id) :: Model
			local size = m:GetExtentsSize()
			local star = part({ Name = "RareTopper", Shape = Enum.PartType.Ball, Size = Vector3.new(1.4, 1.4, 1.4), Color = rgb(255, 196, 0), Material = Enum.Material.Neon, CFrame = CFrame.new(0, size.Y + 0.9, 0) })
			star.Parent = m
		end

		home("cozy_cottage", rgb(255, 236, 196), rgb(226, 74, 60), 4, 5)
		home("brick_rowhouse", rgb(204, 96, 72), rgb(84, 84, 96), 5.5, 4.6)
		home("blue_townhouse", rgb(92, 160, 255), rgb(40, 60, 120), 6.5, 4.4)
		home("treehouse_flat", rgb(176, 124, 72), rgb(60, 170, 80), 5, 5)
		home("clocktower_manor", rgb(250, 240, 220), rgb(120, 60, 160), 8, 5)
		crownStar("clocktower_manor")
		green("oak_tree", rgb(64, 176, 72), 3, 5.4, rgb(255, 224, 72))
		green("flower_garden", rgb(255, 120, 180), 1, 3.6, rgb(255, 255, 255))
		green("lily_pond", rgb(80, 190, 230), 0.6, 4.4, rgb(255, 170, 210))
		green("topiary_arch", rgb(40, 140, 70), 2.4, 4.6, rgb(255, 150, 60))
		green("rainbow_fountain", rgb(120, 220, 255), 2.2, 5, rgb(190, 120, 255))
		crownStar("rainbow_fountain")
		shop("corner_bakery", rgb(255, 214, 150), rgb(236, 92, 120), 4.2, 6)
		shop("fruit_stand", rgb(255, 250, 230), rgb(60, 180, 90), 3.4, 6)
		shop("book_nook", rgb(150, 110, 200), rgb(90, 60, 150), 5, 5.4)
		shop("ice_cream_parlor", rgb(255, 200, 225), rgb(110, 210, 220), 4.6, 6)
		shop("grand_market_hall", rgb(255, 236, 190), rgb(220, 60, 60), 7, 6.4)
		crownStar("grand_market_hall")

		model("flowerbed", dFolder, function(add)
			add("Soil", { Size = Vector3.new(5, 0.6, 3), Color = rgb(112, 76, 48), CFrame = CFrame.new(0, 0.3, 0) })
			for i, c in { rgb(255, 92, 160), rgb(255, 214, 64), rgb(255, 255, 255) } do
				add("Bloom", { Shape = Enum.PartType.Ball, Size = Vector3.new(1.2, 1.2, 1.2), Color = c, CFrame = CFrame.new((i - 2) * 1.5, 1.1, 0) })
			end
		end)
		model("lamp_post", dFolder, function(add)
			add("Pole", { Size = Vector3.new(0.5, 5, 0.5), Color = rgb(50, 50, 60), CFrame = CFrame.new(0, 2.5, 0) })
			add("Lamp", { Shape = Enum.PartType.Ball, Size = Vector3.new(1.3, 1.3, 1.3), Color = WARM, Material = Enum.Material.Neon, CFrame = CFrame.new(0, 5.4, 0) })
		end)
		model("bench", dFolder, function(add)
			add("Seat", { Size = Vector3.new(4, 0.4, 1.4), Color = rgb(176, 124, 72), CFrame = CFrame.new(0, 1.2, 0) })
			add("Back", { Size = Vector3.new(4, 1.4, 0.3), Color = rgb(176, 124, 72), CFrame = CFrame.new(0, 2.1, -0.55) })
			add("LegA", { Size = Vector3.new(0.4, 1, 1.2), Color = rgb(50, 50, 60), CFrame = CFrame.new(-1.6, 0.5, 0) })
			add("LegB", { Size = Vector3.new(0.4, 1, 1.2), Color = rgb(50, 50, 60), CFrame = CFrame.new(1.6, 0.5, 0) })
		end)
		model("hedge", dFolder, function(add)
			add("Hedge", { Size = Vector3.new(6.5, 2.4, 2), Color = rgb(40, 140, 70), CFrame = CFrame.new(0, 1.2, 0) })
		end)
		model("path", dFolder, function(add)
			add("Stones", { Size = Vector3.new(7.6, 0.15, 7.6), Color = rgb(214, 204, 186), CFrame = CFrame.new(0, 0.08, 0) })
		end)

		-- Egg: Shell is always visible. Client shows Crack parts from stage Crack, RoofTip from Peek, Glow at Ready.
		local egg = Instance.new("Model")
		egg.Name = "Egg"
		local shell = part({ Name = "Shell", Shape = Enum.PartType.Ball, Size = Vector3.new(2.4, 2.4, 2.4), Color = rgb(255, 246, 226), CanCollide = false, CFrame = CFrame.new(0, 1.5, 0) })
		local sm = Instance.new("SpecialMesh")
		sm.MeshType = Enum.MeshType.Sphere
		sm.Scale = Vector3.new(1, 1.28, 1)
		sm.Parent = shell
		shell.Parent = egg
		egg.PrimaryPart = shell
		for i, a in { 20, -35, 70 } do
			local c = part({ Name = "Crack" .. i, Size = Vector3.new(0.12, 1.1, 0.12), Color = rgb(70, 50, 40), CanCollide = false, Transparency = 1,
				CFrame = CFrame.new(0, 1.7, 0) * CFrame.Angles(0, math.rad(i * 110), 0) * CFrame.new(0, 0, 1.16) * CFrame.Angles(0, 0, math.rad(a)) })
			c.Parent = egg
		end
		local tip = Instance.new("WedgePart")
		tip.Name = "RoofTip"
		tip.Anchored = true
		tip.CanCollide = false
		tip.Material = Enum.Material.SmoothPlastic
		tip.Size = Vector3.new(1.3, 0.9, 1.3)
		tip.Color = rgb(226, 74, 60)
		tip.Transparency = 1
		tip.CFrame = CFrame.new(0, 3.25, 0)
		tip.Parent = egg
		local glow = part({ Name = "Glow", Shape = Enum.PartType.Ball, Size = Vector3.new(3.6, 3.6, 3.6), Color = WARM, Material = Enum.Material.ForceField, CanCollide = false, Transparency = 1, CFrame = CFrame.new(0, 1.6, 0) })
		glow.Parent = egg
		egg.WorldPivot = CFrame.new(0, 0, 0)
		egg:SetAttribute("Placeholder", true)
		egg.Parent = assets

		assets.Parent = hac
	end

	----------------------------------------------------------------- world
	local landParts = 0 -- parts under every plot's Land folder (returned as counts.landParts)
	if doWorld then
		local oldWorld = workspace:FindFirstChild("HAC_World")
		if oldWorld then
			oldWorld:Destroy()
		end
		local world = Instance.new("Folder")
		world.Name = "HAC_World"
		local plots = Instance.new("Folder")
		plots.Name = "Plots"
		plots.Parent = world

		-- land levels from the shared tables (table-driven: sizes come from Tuning.LAND, never from this recipe)
		local Land: any, LandTuning: any = nil, nil
		do
			local shared = hac:FindFirstChild("Shared")
			local lm = shared and shared:FindFirstChild("Land")
			local tm = shared and shared:FindFirstChild("Tuning")
			if lm and tm then
				local ok1, l = pcall(require, lm)
				local ok2, t = pcall(require, tm)
				if ok1 and ok2 then
					Land, LandTuning = l, t
				end
			end
			if not Land then
				warn("[HAC] BuildWorld: ReplicatedStorage.HAC.Shared.Land / Tuning missing: plots built WITHOUT land strips")
			end
		end
		-- open = the start Floor / Tiles colours; locked = the same greens, greyed and darker (reads as "not yours yet"
		-- without colour alone: the price sign and the Expand prompt carry the meaning, LandView)
		-- colours from the grid mode (A / B: a quieter checker than LEGACY's; Config.GRID_MODES[mode].colors)
		local OPEN_GROUND, OPEN_TILE = col(Grid.COLORS.ground), col(Grid.COLORS.tile)
		local LOCKED_GROUND, LOCKED_TILE = col(Grid.COLORS.lockedGround), col(Grid.COLORS.lockedTile)

		-- Land strips for one plot (docs/LAND_NOTES.md). Cell maths = Grid.cellToLocal: cell c spans plot-local studs
		-- [c * CELL - SIZE / 2, (c + 1) * CELL - SIZE / 2); level 1 is the Floor itself and is not rebuilt here.
		local function buildLand(plot: Model, floor: BasePart)
			plot:SetAttribute("LandLevel", 1)
			if not Land then
				return
			end
			local folder = Instance.new("Folder")
			folder.Name = "Land"
			local maxB = Land.maxBounds(LandTuning)
			folder:SetAttribute("X0", maxB.x0)
			folder:SetAttribute("X1", maxB.x1)
			folder:SetAttribute("Z0", maxB.z0)
			folder:SetAttribute("Z1", maxB.z1)
			local function sx(c: number): number
				return c * CELL - SIZE / 2
			end
			-- M14 P1: level 1 may be larger than the START 8x8. The Floor stays the 8x8 on the same centre (every saved
			-- cell is placed from its top centre); the rest of level 1 (Land.startRing) is folder Level1, always open
			-- (PlotService.applyLand opens every level <= the owner's, and every owner has level 1).
			for lv = 1, Land.count(LandTuning) do
				local rects = if lv == 1 then Land.startRing(LandTuning) else Land.strips(lv, LandTuning)
				if #rects == 0 then
					continue
				end
				local lf = Instance.new("Folder")
				lf.Name = "Level" .. lv
				lf:SetAttribute("Level", lv)
				lf:SetAttribute("Cells", if lv == 1 then Land.cells(1, LandTuning) - N * N else Land.gain(lv, LandTuning))
				lf:SetAttribute("Unlocked", lv == 1)
				for i, r in rects do
					local x0, x1, z0, z1 = sx(r.x0), sx(r.x1 + 1), sx(r.z0), sx(r.z1 + 1)
					-- same height as the Floor (Y 0 .. 1 in plot space), queryable so the placement ray hits it
					local strip = part({ Name = "Strip" .. i, Size = Vector3.new(x1 - x0, 1, z1 - z0), Color = if lv == 1 then OPEN_GROUND else LOCKED_GROUND,
						CFrame = floor.CFrame * CFrame.new((x0 + x1) / 2, 0, (z0 + z1) / 2) })
					strip:SetAttribute("Level", lv)
					strip:SetAttribute("X0", r.x0)
					strip:SetAttribute("X1", r.x1)
					strip:SetAttribute("Z0", r.z0)
					strip:SetAttribute("Z1", r.z1)
					strip:SetAttribute("OpenColor", OPEN_GROUND)
					strip:SetAttribute("LockedColor", LOCKED_GROUND)
					strip.Parent = lf
					landParts += 1
					-- checker tiles continue the Floor's pattern ((x + z) even), negative cells included. M14 P1: none when the
					-- mode's tile colour equals its ground colour (no checker: Grid.CHECKER false)
					for x = r.x0, if Grid.CHECKER then r.x1 else r.x0 - 1 do
						for z = r.z0, r.z1 do
							if (x + z) % 2 == 0 then
								local t = part({ Name = "Tile", Size = Vector3.new(CELL, 0.06, CELL), Color = if lv == 1 then OPEN_TILE else LOCKED_TILE, CanCollide = false, CanQuery = false,
									CFrame = floor.CFrame * CFrame.new(sx(x) + CELL / 2, 0.52, sx(z) + CELL / 2) })
								t:SetAttribute("OpenColor", OPEN_TILE)
								t:SetAttribute("LockedColor", LOCKED_TILE)
								t.Parent = lf
								landParts += 1
							end
						end
					end
				end
				lf.Parent = folder
			end
			-- white lip behind the land like the plot's Border (Y -0.1 .. 0.5), only where the land passes the Border
			-- (local z -SIZE / 2 - LIP). Flush with the land on the x sides so fully expanded neighbours keep their 4-stud gap.
			local x0, x1, z0 = sx(maxB.x0), sx(maxB.x1 + 1), sx(maxB.z0) - LIP
			local zEnd = -SIZE / 2 - LIP
			if z0 < zEnd then
				local lip = part({ Name = "LandBorder", Size = Vector3.new(x1 - x0, 0.6, zEnd - z0), Color = rgb(255, 255, 255),
					CFrame = floor.CFrame * CFrame.new((x0 + x1) / 2, -0.3, (z0 + zEnd) / 2) })
				lip.Parent = folder
				landParts += 1
			end
			folder.Parent = plot
		end

		-- `pivot`: plot centre on the ground (Y 0) turned about Y so that plot-local +Z points at the street (the entrance).
		-- Everything below is placed through floor.CFrame, so a rotated plot is the same model turned (docs/NEIGHBORHOOD.md).
		local function buildPlot(name: string, pivot: CFrame, owner: number): Model
			local plot = Instance.new("Model")
			plot.Name = name
			plot:SetAttribute("OwnerUserId", owner)
			local floor = part({ Name = "Floor", Size = Vector3.new(SIZE, 1, SIZE), Color = col(Grid.COLORS.ground), CFrame = pivot * CFrame.new(0, 0.5, 0) })
			floor.Parent = plot
			plot.PrimaryPart = floor
			local tiles = Instance.new("Folder")
			tiles.Name = "Tiles"
			tiles.Parent = plot
			for x = 0, if Grid.CHECKER then N - 1 else -1 do
				for z = 0, N - 1 do
					if (x + z) % 2 == 0 then
						local t = part({ Name = "Tile", Size = Vector3.new(CELL, 0.06, CELL), Color = col(Grid.COLORS.tile), CanCollide = false, CanQuery = false,
							CFrame = floor.CFrame * CFrame.new(-SIZE / 2 + (x + 0.5) * CELL, 0.52, -SIZE / 2 + (z + 0.5) * CELL) })
						t.Parent = tiles
					end
				end
			end
			-- porch along the local +Z (entrance) edge: cradles and spawn live here, outside the 8x8 grid.
			-- Top at Y 1.0, PORCH deep, ends at local z SIZE / 2 + PORCH = world |z| Grid.PORCH_END_Z (BuildStreet's porch end)
			local porch = part({ Name = "Porch", Size = Vector3.new(SIZE, 1, PORCH), Color = rgb(236, 214, 170), CFrame = floor.CFrame * CFrame.new(0, 0, SIZE / 2 + PORCH / 2) })
			porch.Parent = plot
			-- white lip LIP wide around floor + porch (same height as before: floor-space -0.3, world Y -0.1 .. 0.5)
			local border = part({ Name = "Border", Size = Vector3.new(SIZE + 2 * LIP, 0.6, SIZE + PORCH + 2 * LIP), Color = rgb(255, 255, 255), CFrame = floor.CFrame * CFrame.new(0, -0.3, PORCH / 2) })
			border.Parent = plot
			for _, f in { "Items", "Decor" } do
				local folder = Instance.new("Folder")
				folder.Name = f
				folder.Parent = plot
			end
			local cradles = Instance.new("Folder")
			cradles.Name = "Cradles"
			cradles.Parent = plot
			-- five cradles (free-build economy: 3rd / 4th / 5th at City Level 2 / 4 / 7), CRADLE_GAP apart. M12 B30 (owner
			-- change 1): the row is centred on the porch, x = Grid.CRADLE_X[i] = (i - 3) gaps (mode A -14 .. 14), so from
			-- the street the starters 1 and 2 are far left and later cradles unlock to the right. The sign (x -29) stays
			-- 15 studs from Cradle 1 (mode A). studio/MoveNests moves the cradles of an existing world to the same spots.
			local CRADLE_SLOT = Grid.CRADLE_X
			for i = 1, 5 do
				local c = Instance.new("Model")
				c.Name = "Cradle" .. i
				local base = part({ Name = "Base", Shape = Enum.PartType.Cylinder, Size = Vector3.new(1.2, 4.6, 4.6), Color = rgb(196, 148, 92),
					CFrame = floor.CFrame * CFrame.new(CRADLE_SLOT[i], 1.1, SIZE / 2 + Grid.CRADLE_Z) * CFrame.Angles(0, 0, math.pi / 2) })
				base.Parent = c
				local rim = part({ Name = "Nest", Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.5, 3.6, 3.6), Color = rgb(255, 232, 170), CanCollide = false,
					CFrame = base.CFrame * CFrame.new(0.65, 0, 0) })
				rim.Parent = c
				local anchor = part({ Name = "EggAnchor", Size = Vector3.new(0.2, 0.2, 0.2), Transparency = 1, CanCollide = false, CanQuery = false,
					CFrame = floor.CFrame * CFrame.new(CRADLE_SLOT[i], 1.95, SIZE / 2 + Grid.CRADLE_Z) })
				anchor.Parent = c
				c.PrimaryPart = base
				c:SetAttribute("Unlocked", i <= 2)
				c:SetAttribute("EggUid", "")
				c:SetAttribute("EggType", "")
				c:SetAttribute("Family", "")
				c:SetAttribute("StartedAt", 0)
				c:SetAttribute("ReadyAt", 0)
				c.Parent = cradles
			end
			local sign = Instance.new("Model")
			sign.Name = "Sign"
			-- left porch corner, 3 studs inside the porch's street edge (LEGACY local (-29, z 43))
			local post = part({ Name = "Post", Size = Vector3.new(0.6, 5, 0.6), Color = rgb(124, 82, 46), CFrame = floor.CFrame * CFrame.new(-SIZE / 2 + 3, 3, SIZE / 2 + PORCH - 3) })
			post.Parent = sign
			local board = part({ Name = "Board", Size = Vector3.new(6, 2.4, 0.4), Color = rgb(255, 250, 235), CFrame = floor.CFrame * CFrame.new(-SIZE / 2 + 3, 5.4, SIZE / 2 + PORCH - 3) })
			board.Parent = sign
			sign.PrimaryPart = board
			sign:SetAttribute("MapleLane", false)
			sign.Parent = plot
			-- Spawn on the porch, looking toward the cradles and the plot (local -Z). PlotService.moveToPlot puts the
			-- character at Spawn * (4.5, 3, 5) = Grid.ARRIVAL: ON the porch, between Cradles 1 and 2 (A (-10.5, z 41)).
			local arrival = Grid.ARRIVAL
			local spawnPart = part({ Name = "Spawn", Size = Vector3.new(4, 0.2, 4), Transparency = 1, CanCollide = false, CanQuery = false,
				CFrame = floor.CFrame * CFrame.new(arrival.X - 4.5, 1.1, arrival.Z - 5) })
			spawnPart.Parent = plot
			buildLand(plot, floor)
			return plot
		end

		-- The plot's sign (model EntrancePost): the number on a two-sided blade read along both sidewalks and the owner's
		-- name plate facing the street, both hung on the street lamp at the plot's +x corner (M15 PB SG2 fix round 1).
		-- Name plate: blank; every client writes the owner's display name into it (src/client/World.luau).
		local function entrancePost(plot: Model, label: string)
			local floor = plot:FindFirstChild("Floor") :: BasePart
			local m = Instance.new("Model")
			m.Name = "EntrancePost"
			-- (History: M12 B30 stood a pole on the ground at porch edge + 3, x CRADLE_X[5] + gap = 21; at x 5 its plate had
			-- hidden Cradle 4. Since M15 PB SG2 fix round 1 there is no pole: see below.)
			-- M15 PB SG2 fix round 1 (lead's ruling R15-50 A): ONE post. At x 21 the plot's own pole stood 3 studs from a
			-- street lamp (a doubled post, QB2 F3); at x 12 its plate hid Cradle 5 (QS1 SF1). The number blade and the name
			-- plate now hang ON that street lamp, on small brackets, and the plot has no pole of its own. The lamp is not
			-- built here: its position is BuildStreet's lamp table (studio/BuildStreet.luau `lampTable`: regular pairs every
			-- 48 studs at x +-24, +-72, ... and z +-16.5, foot on the sidewalk top 0.4; street_v1 st1_lamp, lantern centre 8.0
			-- above the foot, art half-depth 0.76), which puts one at plot-local x +24 of every plot in both rows (columns at
			-- x 0 / +-192), at plot-local z ROW_Z - 16.5. QA_Neighborhood G7 fails when a plot's LampCollar is more than 0.2
			-- from a lamp post. Parts keep their names (World.applyPlate finds EntrancePost.NamePlate; the big-hatch fades
			-- find EntrancePost). studio/MoveNests.luau (an M12 one-off, in no rebuild) still names the old x 21.
			local LAMP_LOCAL_X, LAMP_ABS_Z, LAMP_FOOT_Y = 24, 16.5, 0.4
			local at = floor.CFrame * CFrame.new(LAMP_LOCAL_X, LAMP_FOOT_Y - floor.Position.Y, Grid.ROW_Z - LAMP_ABS_Z) -- the lamp's foot
			-- collar round the lamp's pole at 6.9, below the lantern; the bracket arm runs from it toward the plot (local -Z)
			-- over the sidewalk; the blade stands on the arm's outer part, its inner edge 0.9 from the pole's axis (the
			-- lantern's art reaches 0.76), lower edge 7.05 (6.65 over the sidewalk: above heads and hats)
			local collar = part({ Name = "LampCollar", Size = Vector3.new(0.6, 0.3, 0.6), Color = rgb(255, 246, 224), CanCollide = false, CFrame = at * CFrame.new(0, 6.9, 0) })
			collar.Parent = m
			m.PrimaryPart = collar
			part({ Name = "SignBracket", Size = Vector3.new(0.15, 0.15, 2.75), Color = rgb(30, 90, 64), CanCollide = false, CFrame = at * CFrame.new(0, 6.95, -1.375) }).Parent = m
			-- fix round 2 (R15-54 1): the plate's bracket comes off the lantern's floor plate (7.2 .. 7.34 over the foot,
			-- radius 0.58: st1_lamp in art/blender/hac_street_v1.py b_lamp)
			part({ Name = "PlateBracket", Size = Vector3.new(0.15, 0.15, 0.3), Color = rgb(30, 90, 64), CanCollide = false, CFrame = at * CFrame.new(0, 7.27, 0.65) }).Parent = m
			-- M15 PB SG1: the plot styles of the one sign kit (src/shared/SignKit.luau): number 2.0 studs on the cube's
			-- green, owner name 0.9 studs (live text: a long display name may get smaller, never larger). `color` is
			-- the kit's now. The TextLabel keeps its name ("Number" / "OwnerName": src/client/World.luau writes the name).
			local function face(p: BasePart, faceId: Enum.NormalId, text: string, color: Color3, name: string)
				local SignKit = require(sharedFolder:FindFirstChild("SignKit") :: ModuleScript)
				SignKit.apply(p, faceId, if name == "OwnerName" then "plotOwner" else "plotNumber", text, { name = name })
			end
			-- M15 PB SG2 (G2 roll-out): the number is a two-sided BLADE of the sign family at right angles to the street
			-- (thin along local X, its two faces Left / Right read along the sidewalk both ways), so from any angle only
			-- one number shows (the cube read "5 5" from a corner, SG1 plot1_post_45deg_20_day). Same height as the cube
			-- (the kit's 2.6 board for 2.0-stud text), one width for all six numbers (SignKit.plotBladeSize), a slim cream
			-- cap as the street blade's end posts. The kit's gui
			-- draws the whole face (board, edge band, number), self-lit, so at night it reads as one lit sign.
			local SignKitMod = require(sharedFolder:FindFirstChild("SignKit") :: ModuleScript)
			local bs = SignKitMod.plotBladeSize()
			-- fix round 1: on the lamp's bracket (see above), not centred on a pole of its own
			local bladeZ = -(0.9 + bs.X / 2)
			local numberBoard = part({ Name = "NumberBoard", Size = Vector3.new(0.3, bs.Y, bs.X), Color = rgb(46, 125, 91), CanCollide = false, CFrame = at * CFrame.new(0, 7.05 + bs.Y / 2, bladeZ) })
			numberBoard.Parent = m
			local cap = part({ Name = "NumberCap", Size = Vector3.new(0.5, 0.2, bs.X + 0.3), Color = rgb(255, 246, 224), CanCollide = false, CFrame = at * CFrame.new(0, 7.05 + bs.Y + 0.1, bladeZ) })
			cap.Parent = m
			-- the name plate hangs on the lamp's STREET side, its faces to the street and to the plot; over the kerb, far
			-- above the sight lines from across the street to the nests (they pass the kerb at about y 3.2).
			-- Fix round 2 (R15-54 1): at 5.5 .. 6.8 over the foot a walking avatar's head (top 6.95) went through it; now
			-- its lower edge is 7.1 over the foot (world 7.5), top 8.4, beside the lantern glass (7.34 .. 8.66) and under its
			-- roof plate and cap (8.66 / 8.8+, radius 0.76 at 8.8): its back face 0.75 out from the axis clears the glass
			-- (0.5), the floor plate (0.58) and the roof plate (0.64). Lit by the lantern right behind it; gui self-lit.
			local plate = part({ Name = "NamePlate", Size = Vector3.new(5.2, 1.3, 0.2), Color = rgb(255, 250, 235), CanCollide = false, CFrame = at * CFrame.new(0, 7.75, 0.85) })
			plate.Parent = m
			-- Back = local +Z = the street side; Front = the porch side; Left / Right = along the street (both directions).
			-- Each SurfaceGui reads unmirrored from its own face. M15 PB SG2: the blade's number on Left / Right only.
			for _, f in { Enum.NormalId.Left, Enum.NormalId.Right } do
				face(numberBoard, f, label, rgb(255, 246, 224), "Number")
			end
			for _, f in { Enum.NormalId.Back, Enum.NormalId.Front } do
				face(plate, f, "", rgb(70, 50, 40), "OwnerName")
			end
			m:SetAttribute("PlotLabel", label)
			m.Parent = plot
		end

		-- docs/NEIGHBORHOOD.md layout: top row (1-3) entrances face +Z; bottom row (4-6) turned 180 degrees (entrance -Z).
		-- Columns and the row distance from Grid (LEGACY / A: x -84 / 0 / 84; rows z -+73 (LEGACY) / -+69 (A);
		-- B: x -64 / 0 / 64, z -+60): every porch ends at |z| Grid.PORCH_END_Z, where BuildStreet's front paths start.
		local TOP, BOTTOM = CFrame.Angles(0, 0, 0), CFrame.Angles(0, math.pi, 0)
		local LAYOUT = {}
		for row, rot in { TOP, BOTTOM } do
			for _, cx in Grid.COLUMNS do
				table.insert(LAYOUT, { x = cx, z = (if row == 1 then -1 else 1) * Grid.ROW_Z, rot = rot })
			end
		end
		for n, c in LAYOUT do
			local plot = buildPlot("Plot" .. n, CFrame.new(c.x, 0, c.z) * c.rot, 0)
			plot:SetAttribute("PlotNumber", n)
			entrancePost(plot, tostring(n))
			plot.Parent = plots
			task.wait()
		end
		-- No Mayor plot (economy pass): the east end of the street is the leaderboard plaza (HAC_World.Plaza, BuildStreet).
		world.Parent = workspace

		-- keep the stock spawn out of the way (behind the shop, off every path): players are moved to their plot's Spawn on join
		local stock = workspace:FindFirstChild("SpawnLocation")
		if stock and stock:IsA("SpawnLocation") then
			stock.Transparency = 1
			stock.CanCollide = false
			stock.CFrame = CFrame.new(Grid.STREET_X0 - 50, 0.5, 0) -- behind the shop (M14 P1: follows the street end; -200 at +-150)
			stock:SetAttribute("HAC_Moved", true)
			for _, d in stock:GetChildren() do
				if d:IsA("Decal") then
					d.Transparency = 1
				end
			end
		end
	end

	local counts = { assets = #hac:GetDescendants(), world = workspace:FindFirstChild("HAC_World") and #workspace.HAC_World:GetDescendants() or 0, landParts = landParts,
		gridMode = Grid.MODE, cell = CELL, rowZ = Grid.ROW_Z }
	return counts
end
