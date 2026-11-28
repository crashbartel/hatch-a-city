-- Edit-mode recipe (worker 4, Suburban pass; docs/CATALOG_8EGGS.md "Placeholder models"): builds simple but DISTINCT
-- placeholder Models for the 16 Storybook Village (st_*) and Seaside Boardwalk (ss_*) buildings in
-- ReplicatedStorage.HAC.Assets.Buildings/<id>, so they place, show star stages and read by rarity until real art lands.
-- Nothing for eggs (worker 10 makes the Storybook / Seaside / Suburban egg shells).
--
-- SAFETY: a model is (re)built ONLY when Buildings/<id> is missing or carries attribute Placeholder = true. Any other
-- model under that name (imported Blender art) is never touched, and no other id is ever touched. Safe to re-run.
--
-- Model layout (the same contract as studio/ImportModern.luau, so World / Placement / Signature treat it like art):
--   Model <id>  PrimaryPart Root (invisible 7 x 0.2 x 7, centred y 0.1), WorldPivot = bottom centre, front (door) = -Z
--     CollisionBox  invisible, CanCollide, the bounds of everything built
--     Base, stage1_lights, stage2_extras, stage3_resident   child Models (World.applyStars shows stage n at >= n stars)
--   Attributes: Placeholder = true, Theme, Rarity, Family, Signature (Mythic / Celestial: the generic "mythic" /
--   "celestial"), ArtSource = "placeholder", Parts, Height.
-- Envelope (docs/THEMES_PASS.md section 2): footprint <= 7.4 x 7.4; height Rare <= 11, Legendary <= 15, Mythic <= 19,
-- Celestial <= 27. Each building is taller and busier than the rarity below it; Mythic / Celestial get a glowing crown
-- piece in stage1_lights and a Base silhouette that reads with effects off.
--
-- Run (command bar, Edit mode), with BuildPlaceholders as a ModuleScript in ServerStorage.HAC_Recipes:
--   print(table.concat(loadstring(game.ServerStorage.HAC_Recipes.BuildPlaceholders.Source)()(), "\n"))
-- opts (optional): { only = { "st_hedge_maze", ... } } builds just those ids.
-- NOT RUN by its author (files-only assignment): see docs/CATALOG_8EGGS.md "Unverified".

local DEFS = {
	-- id, theme, family, rarity
	{ "st_toadstool_cottage", "storybook", "Home", "Rare" },
	{ "st_teapot_tearoom", "storybook", "Shop", "Rare" },
	{ "st_boot_house", "storybook", "Home", "Legendary" },
	{ "st_wishing_well", "storybook", "Green", "Legendary" },
	{ "st_cuckoo_clock_shop", "storybook", "Shop", "Mythic" },
	{ "st_hedge_maze", "storybook", "Green", "Mythic" },
	{ "st_beanstalk_house", "storybook", "Home", "Celestial" },
	{ "st_starlight_library", "storybook", "Shop", "Celestial" },
	{ "ss_beach_hut", "seaside", "Home", "Rare" },
	{ "ss_shell_shop", "seaside", "Shop", "Rare" },
	{ "ss_boathouse", "seaside", "Home", "Legendary" },
	{ "ss_tide_pool_park", "seaside", "Green", "Legendary" },
	{ "ss_carousel_pier", "seaside", "Shop", "Mythic" },
	{ "ss_kite_dunes", "seaside", "Green", "Mythic" },
	{ "ss_ferris_wheel", "seaside", "Shop", "Celestial" },
	{ "ss_coral_lighthouse", "seaside", "Home", "Celestial" },
}
local MAX_H = { Common = 8, Uncommon = 11, Rare = 11, Legendary = 15, Mythic = 19, Celestial = 27 }
local SIG = { Mythic = "mythic", Celestial = "celestial" }
local GROUPS = { "Base", "stage1_lights", "stage2_extras", "stage3_resident" }

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

-- theme palettes
local ST = {
	cream = rgb(250, 236, 206), timber = rgb(122, 82, 52), plum = rgb(150, 64, 110), red = rgb(220, 64, 60),
	gold = rgb(240, 196, 70), leaf = rgb(70, 160, 80), dark = rgb(58, 120, 64), stone = rgb(176, 170, 160),
	sky = rgb(120, 150, 230), white = rgb(250, 250, 245), pink = rgb(240, 150, 190),
}
local SS = {
	white = rgb(246, 246, 240), sky = rgb(96, 174, 232), coral = rgb(250, 122, 102), sand = rgb(236, 214, 170),
	navy = rgb(44, 72, 124), sea = rgb(70, 186, 190), yellow = rgb(250, 214, 90), rock = rgb(140, 140, 150),
	wood = rgb(176, 130, 86), pink = rgb(246, 176, 196), grass = rgb(150, 190, 90),
}
local WARM = rgb(255, 221, 120)

return function(opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "wrong place")
	local o = opts or {}
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	assert(hac, "ReplicatedStorage.HAC missing (run BuildWorld first)")
	local assets = hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets missing (run BuildWorld first)")
	local bFolder = assets:FindFirstChild("Buildings")
	if not bFolder then
		bFolder = Instance.new("Folder")
		bFolder.Name = "Buildings"
		bFolder.Parent = assets
	end
	local report: { string } = {}

	-- optional cross-check with the catalogue (read from Source, no require cache)
	local catalogue: any = nil
	pcall(function()
		local src = hac.Shared.Buildings
		local fn = loadstring(src.Source)
		catalogue = fn and fn()
	end)

	local only: { [string]: boolean }? = nil
	if type(o.only) == "table" then
		only = {}
		for _, id in o.only do
			(only :: any)[id] = true
		end
	end

	for _, d in DEFS do
		local id, theme, family, rarity = d[1], d[2], d[3], d[4]
		if only and not only[id] then
			continue
		end
		if catalogue and catalogue.byId then
			local b = catalogue.byId[id]
			if not b then
				table.insert(report, `WARN {id}: not in Shared.Buildings (catalogue not synced?) - built anyway`)
			elseif b.rarity ~= rarity or b.family ~= family or b.theme ~= theme then
				table.insert(report, `WARN {id}: catalogue says {b.theme}/{b.family}/{b.rarity}, recipe {theme}/{family}/{rarity}`)
			end
		end
		-- never touch a non-placeholder model
		local keep = false
		for _, c in bFolder:GetChildren() do
			if c.Name == id and c:GetAttribute("Placeholder") ~= true then
				keep = true
			end
		end
		if keep then
			table.insert(report, `KEPT Buildings/{id}: a non-placeholder model is there (art imported); nothing changed`)
			continue
		end
		for _, c in bFolder:GetChildren() do
			if c.Name == id then
				c:Destroy()
			end
		end

		local m = Instance.new("Model")
		m.Name = id
		local groups: { [string]: Model } = {}
		for _, g in GROUPS do
			local gm = Instance.new("Model")
			gm.Name = g
			gm.Parent = m
			groups[g] = gm
		end
		local count = 0
		-- one part. kind: "box" | "ball" | "cyl" (axis X) | "vcyl" (vertical) | "wedge" | "egg" (SpecialMesh sphere)
		local function add(group: string, name: string, kind: string, size: Vector3, cf: CFrame, color: Color3, neon: boolean?): BasePart
			local p: BasePart
			if kind == "wedge" then
				p = Instance.new("WedgePart")
			else
				p = Instance.new("Part")
			end
			p.Name = name
			p.Anchored = true
			p.CanCollide = false
			p.CanQuery = false
			p.CanTouch = false
			p.TopSurface = Enum.SurfaceType.Smooth
			p.BottomSurface = Enum.SurfaceType.Smooth
			p.Material = if neon then Enum.Material.Neon else Enum.Material.SmoothPlastic
			p.CastShadow = not neon
			p.Color = color
			if kind == "ball" then
				(p :: Part).Shape = Enum.PartType.Ball
				p.Size = Vector3.new(size.X, size.X, size.X)
				p.CFrame = cf
			elseif kind == "cyl" then
				(p :: Part).Shape = Enum.PartType.Cylinder
				p.Size = size
				p.CFrame = cf
			elseif kind == "vcyl" then
				-- size = (diameter, height, diameter); the Cylinder axis (X) turned upright
				(p :: Part).Shape = Enum.PartType.Cylinder
				p.Size = Vector3.new(size.Y, size.X, size.X)
				p.CFrame = cf * CFrame.Angles(0, 0, math.pi / 2)
			elseif kind == "egg" then
				p.Size = size
				p.CFrame = cf
				local sm = Instance.new("SpecialMesh")
				sm.MeshType = Enum.MeshType.Sphere
				sm.Parent = p
			else
				p.Size = size
				p.CFrame = cf
			end
			p.Parent = groups[group]
			count += 1
			return p
		end
		local function at(x: number, y: number, z: number): CFrame
			return CFrame.new(x, y, z)
		end
		-- a gable roof of two wedges over a w x l box whose top is at y (ridge along X), height h
		local function gable(group: string, w: number, l: number, y: number, h: number, color: Color3, z: number?)
			local zc = z or 0
			add(group, "RoofA", "wedge", Vector3.new(w, h, l / 2), at(0, y + h / 2, zc - l / 4), color)
			add(group, "RoofB", "wedge", Vector3.new(w, h, l / 2), at(0, y + h / 2, zc + l / 4) * CFrame.Angles(0, math.pi, 0), color)
		end
		-- a stepped cone: n shrinking vertical cylinders from y0 to y0 + h
		local function cone(group: string, name: string, d0: number, y0: number, h: number, n: number, color: Color3, x: number?, z: number?)
			for i = 1, n do
				local dd = d0 * (1 - (i - 1) / n)
				add(group, name .. i, "vcyl", Vector3.new(dd, h / n, dd), at(x or 0, y0 + (i - 0.5) * h / n, z or 0), color)
			end
		end
		local function window(name: string, x: number, y: number, z: number, w: number?, h: number?)
			add("stage1_lights", name, "box", Vector3.new(w or 0.9, h or 0.9, 0.15), at(x, y, z), WARM, true)
		end

		------------------------------------------------------------------------------------------------ recipes
		if id == "st_toadstool_cottage" then
			-- Rare, h 9: a mushroom house: white stem, red spotted cap, round door and windows
			add("Base", "Stem", "vcyl", Vector3.new(4.6, 4.2, 4.6), at(0, 2.1, 0), ST.cream)
			add("Base", "Cap", "egg", Vector3.new(7.2, 4.4, 7.2), at(0, 5.6, 0), ST.red)
			for i, p in { { -1.8, 7.2, -1.6 }, { 1.6, 7.4, -1.2 }, { 0, 7.7, 1.8 }, { -2.4, 6.4, 1.4 }, { 2.6, 6.3, 1.5 } } do
				add("Base", "Spot" .. i, "ball", Vector3.new(0.9, 0, 0), at(p[1], p[2], p[3]), ST.white)
			end
			add("Base", "Door", "box", Vector3.new(1.2, 2, 0.3), at(0, 1, -2.3), ST.timber)
			add("Base", "Path", "box", Vector3.new(1.4, 0.1, 1.6), at(0, 0.05, -3.2), ST.stone)
			window("WindowL", -1.4, 2.6, -2.15)
			window("WindowR", 1.4, 2.6, -2.15)
			add("stage2_extras", "Flowers", "box", Vector3.new(4.4, 0.4, 0.8), at(0, 0.2, -3.0), ST.pink)
			add("stage3_resident", "Snail", "ball", Vector3.new(0.8, 0, 0), at(2.6, 0.4, -2.6), ST.gold)
		elseif id == "st_teapot_tearoom" then
			-- Rare, h 9: a teapot-shaped tea room: round body, spout, handle, lid with a knob, striped awning
			add("Base", "Body", "egg", Vector3.new(6.2, 5.2, 6.2), at(0, 2.8, 0), ST.sky)
			add("Base", "Spout", "cyl", Vector3.new(3, 0.9, 0.9), at(-3.2, 3.6, 0) * CFrame.Angles(0, 0, math.rad(-40)), ST.sky)
			add("Base", "HandleTop", "box", Vector3.new(1.4, 0.6, 0.6), at(3.4, 4.4, 0), ST.white)
			add("Base", "HandleSide", "box", Vector3.new(0.6, 2.4, 0.6), at(3.9, 3.3, 0), ST.white)
			add("Base", "Lid", "vcyl", Vector3.new(3.6, 0.8, 3.6), at(0, 5.6, 0), ST.white)
			add("Base", "Knob", "ball", Vector3.new(1.1, 0, 0), at(0, 6.5, 0), ST.gold)
			add("Base", "Door", "box", Vector3.new(1.3, 2.1, 0.3), at(0, 1.05, -3.05), ST.timber)
			window("Window", 0, 3.6, -3.0, 1.6, 0.8)
			add("stage2_extras", "Awning", "wedge", Vector3.new(3.4, 0.6, 1.2), at(0, 2.5, -3.5) * CFrame.Angles(0, math.pi, 0), ST.pink)
			add("stage3_resident", "Cup", "vcyl", Vector3.new(0.7, 0.5, 0.7), at(-2.4, 0.25, -3.0), ST.white)
		elseif id == "st_boot_house" then
			-- Legendary, h 13: a giant button boot: toe box, tall shaft with laces, a little roof on top
			add("Base", "Toe", "box", Vector3.new(6.4, 3, 3.6), at(0, 1.5, -1.6), ST.timber)
			add("Base", "ToeCap", "egg", Vector3.new(6.4, 3, 2.2), at(0, 1.5, -3.2), ST.timber)
			add("Base", "Shaft", "vcyl", Vector3.new(5, 9, 5), at(0, 4.5, 1.2), ST.timber)
			add("Base", "Sole", "box", Vector3.new(7, 0.5, 7), at(0, 0.25, -0.2), ST.dark)
			for i = 1, 4 do
				add("Base", "Button" .. i, "ball", Vector3.new(0.6, 0, 0), at(-1.2, 2.8 + i * 1.4, -1.25), ST.gold)
			end
			gable("Base", 5.4, 5.4, 9, 3.4, ST.plum, 1.2)
			add("Base", "Chimney", "box", Vector3.new(0.8, 1.6, 0.8), at(1.6, 12, 2.2), ST.stone)
			add("Base", "Door", "box", Vector3.new(1.4, 2.2, 0.3), at(1.4, 1.6, -3.5), ST.cream)
			window("WindowLow", -1.6, 2.2, -3.45)
			window("WindowHigh", 0.9, 6.6, -1.3)
			window("WindowTop", -0.9, 8.4, -1.3)
			add("stage2_extras", "Laces", "box", Vector3.new(0.3, 3.6, 0.2), at(1.2, 5.6, -1.3), ST.red)
			add("stage3_resident", "Mouse", "ball", Vector3.new(0.7, 0, 0), at(-2.6, 0.85, -3.4), ST.stone)
		elseif id == "st_wishing_well" then
			-- Legendary Green, h 12: a garden with a roofed stone well and a tall hedge arch behind
			add("Base", "Lawn", "box", Vector3.new(7.2, 0.4, 7.2), at(0, 0.2, 0), ST.leaf)
			add("Base", "WellRing", "vcyl", Vector3.new(3.4, 1.6, 3.4), at(0, 1.2, -0.8), ST.stone)
			add("Base", "Water", "vcyl", Vector3.new(2.6, 0.2, 2.6), at(0, 1.9, -0.8), ST.sky)
			add("Base", "PostL", "box", Vector3.new(0.4, 3.4, 0.4), at(-1.6, 3.1, -0.8), ST.timber)
			add("Base", "PostR", "box", Vector3.new(0.4, 3.4, 0.4), at(1.6, 3.1, -0.8), ST.timber)
			add("Base", "Crank", "cyl", Vector3.new(3.2, 0.3, 0.3), at(0, 3.6, -0.8), ST.timber)
			gable("Base", 4.2, 2.6, 4.8, 1.6, ST.plum, -0.8)
			add("Base", "ArchL", "box", Vector3.new(1.2, 10, 1.2), at(-2.8, 5.4, 2.6), ST.dark)
			add("Base", "ArchR", "box", Vector3.new(1.2, 10, 1.2), at(2.8, 5.4, 2.6), ST.dark)
			add("Base", "ArchTop", "egg", Vector3.new(7, 2.6, 1.6), at(0, 10.6, 2.6), ST.dark)
			add("stage1_lights", "LanternL", "ball", Vector3.new(0.7, 0, 0), at(-2.8, 8.2, 1.9), WARM, true)
			add("stage1_lights", "LanternR", "ball", Vector3.new(0.7, 0, 0), at(2.8, 8.2, 1.9), WARM, true)
			add("stage2_extras", "Flowers", "box", Vector3.new(6.6, 0.4, 0.8), at(0, 0.6, -3.1), ST.pink)
			add("stage3_resident", "Frog", "ball", Vector3.new(0.6, 0, 0), at(1.2, 2.3, -0.8), ST.leaf)
		elseif id == "st_cuckoo_clock_shop" then
			-- Mythic Shop, h 17: a tall carved clock tower: steep roof, big clock face, hanging pine-cone weights, balcony
			add("Base", "Plinth", "box", Vector3.new(6.4, 1.2, 5), at(0, 0.6, 0), ST.stone)
			add("Base", "Tower", "box", Vector3.new(5, 10.4, 4), at(0, 6.4, 0.4), ST.timber)
			gable("Base", 5.8, 5, 11.6, 4.6, ST.plum, 0.4)
			add("Base", "ClockFace", "cyl", Vector3.new(0.3, 3.2, 3.2), at(0, 8.6, -1.75) * CFrame.Angles(0, math.pi / 2, 0), ST.cream)
			add("Base", "HandH", "box", Vector3.new(0.2, 1.1, 0.1), at(0, 8.9, -1.95), ST.timber)
			add("Base", "HandM", "box", Vector3.new(1.2, 0.18, 0.1), at(0.5, 8.6, -1.95), ST.timber)
			add("Base", "Balcony", "box", Vector3.new(4.4, 0.4, 1.4), at(0, 5.2, -2.1), ST.cream)
			add("Base", "Door", "box", Vector3.new(1.6, 2.6, 0.3), at(0, 2.5, -1.75), ST.cream)
			for i, x in { -1.4, 0, 1.4 } do
				add("Base", "Chain" .. i, "box", Vector3.new(0.12, 2.6, 0.12), at(x, 3.4, -2.4), ST.gold)
				add("Base", "Weight" .. i, "egg", Vector3.new(0.6, 1.1, 0.6), at(x, 1.7, -2.4), ST.dark)
			end
			add("stage1_lights", "ClockRing", "cyl", Vector3.new(0.2, 3.6, 3.6), at(0, 8.6, -1.7) * CFrame.Angles(0, math.pi / 2, 0), WARM, true)
			add("stage1_lights", "CrownGem", "ball", Vector3.new(1, 0, 0), at(0, 16.6, 0.4), WARM, true)
			add("stage2_extras", "Shutters", "box", Vector3.new(4.6, 0.3, 0.3), at(0, 6.2, -1.75), ST.red)
			add("stage3_resident", "Cuckoo", "ball", Vector3.new(0.8, 0, 0), at(0, 11, -1.9), ST.gold)
		elseif id == "st_hedge_maze" then
			-- Mythic Green, h 16: low maze rings around a stacked topiary tower with a glowing gem on top
			add("Base", "Lawn", "box", Vector3.new(7.2, 0.3, 7.2), at(0, 0.15, 0), ST.leaf)
			for i, w in { { 7, 0.8, 0, -3.2 }, { 7, 0.8, 0, 3.2 }, { 0.8, 5.6, -3.2, 0 }, { 0.8, 5.6, 3.2, 0 } } do
				add("Base", "Outer" .. i, "box", Vector3.new(w[1], 1.4, w[2]), at(w[3], 1, w[4]), ST.dark)
			end
			for i, w in { { 4.2, 0.6, 0, -1.9 }, { 0.6, 3.6, -1.9, 0.3 }, { 0.6, 3.6, 1.9, 0.3 }, { 2.4, 0.6, -0.9, 1.9 } } do
				add("Base", "Inner" .. i, "box", Vector3.new(w[1], 1.2, w[2]), at(w[3], 0.9, w[4]), ST.dark)
			end
			add("Base", "Gap", "box", Vector3.new(1.4, 0.32, 0.9), at(0, 0.16, -3.2), ST.stone) -- the entrance path
			add("Base", "Trunk", "vcyl", Vector3.new(0.6, 9, 0.6), at(0, 5, 0), ST.timber)
			for i, s in { { 3.2, 3.2 }, { 2.6, 6.6 }, { 2.0, 9.6 }, { 1.5, 12.2 } } do
				add("Base", "Topiary" .. i, "ball", Vector3.new(s[1], 0, 0), at(0, s[2], 0), ST.leaf)
			end
			add("stage1_lights", "Gem", "ball", Vector3.new(1.2, 0, 0), at(0, 14.4, 0), ST.gold, true)
			add("stage1_lights", "PathLampL", "ball", Vector3.new(0.5, 0, 0), at(-0.9, 1.9, -3.2), WARM, true)
			add("stage1_lights", "PathLampR", "ball", Vector3.new(0.5, 0, 0), at(0.9, 1.9, -3.2), WARM, true)
			add("stage2_extras", "Roses", "box", Vector3.new(2.4, 0.5, 0.5), at(0, 1.9, 3.2), ST.red)
			add("stage3_resident", "Rabbit", "ball", Vector3.new(0.7, 0, 0), at(1.1, 0.65, -0.9), ST.white)
		elseif id == "st_beanstalk_house" then
			-- Celestial Home, h 26: a twisting beanstalk up to a cloud with a little cottage on top
			add("Base", "Mound", "egg", Vector3.new(6.4, 1.6, 6.4), at(0, 0.5, 0), ST.leaf)
			for i = 1, 9 do
				local y = 1 + (i - 0.5) * 2.1
				local x = math.sin(i * 0.9) * 0.8
				local z = math.cos(i * 0.9) * 0.8
				add("Base", "Stalk" .. i, "vcyl", Vector3.new(1.3 - i * 0.04, 2.3, 1.3 - i * 0.04), at(x, y, z), ST.leaf)
				if i % 2 == 0 then
					add("Base", "Leaf" .. i, "egg", Vector3.new(2.2, 0.3, 1.1), at(x + 1.2 * math.sign(x + 0.01), y, z) * CFrame.Angles(0, i, math.rad(20)), ST.dark)
				end
			end
			for i, c in { { 0, 20.4, 0, 6.4 }, { -1.8, 20.8, 1.2, 3.6 }, { 1.9, 20.7, -1, 3.8 }, { 0.4, 21.2, 1.6, 3 } } do
				add("Base", "Cloud" .. i, "egg", Vector3.new(c[4], 1.8, c[4] * 0.8), at(c[1], c[2], c[3]), ST.white)
			end
			add("Base", "Cottage", "box", Vector3.new(3, 2.2, 2.6), at(0, 22.6, 0), ST.cream)
			gable("Base", 3.4, 3, 23.7, 1.8, ST.red)
			add("Base", "Door", "box", Vector3.new(0.8, 1.3, 0.2), at(0, 22.15, -1.35), ST.timber)
			window("Window", 0.9, 22.9, -1.36, 0.6, 0.6)
			add("stage1_lights", "Star", "ball", Vector3.new(0.9, 0, 0), at(0, 26.1, 0), ST.gold, true)
			add("stage1_lights", "Glow1", "ball", Vector3.new(0.5, 0, 0), at(1.1, 6.6, -0.6), WARM, true)
			add("stage2_extras", "Beans", "ball", Vector3.new(0.7, 0, 0), at(-1.2, 10.4, -0.4), ST.gold)
			add("stage3_resident", "Bird", "ball", Vector3.new(0.6, 0, 0), at(-1.4, 21.9, -0.8), ST.sky)
		elseif id == "st_starlight_library" then
			-- Celestial Shop, h 25: a tower of giant stacked books, a dome reading room and a star on top
			local books = {
				{ 6.8, 1.6, 5.6, ST.plum, 0 }, { 6.2, 1.8, 5.2, ST.sky, 8 }, { 6.4, 1.5, 5.0, ST.leaf, -6 }, { 5.6, 1.9, 4.8, ST.red, 12 },
				{ 5.4, 1.6, 4.6, ST.gold, -4 }, { 4.8, 1.8, 4.2, ST.plum, 7 }, { 4.6, 1.5, 4.0, ST.sky, -10 }, { 4.0, 1.7, 3.6, ST.leaf, 5 },
			}
			local y = 0
			for i, b in books do
				add("Base", "Book" .. i, "box", Vector3.new(b[1], b[2], b[3]), at(0, y + b[2] / 2, 0) * CFrame.Angles(0, math.rad(b[5]), 0), b[4])
				add("Base", "Pages" .. i, "box", Vector3.new(b[1] - 0.3, b[2] - 0.4, 0.12), at(0, y + b[2] / 2, -b[3] / 2 - 0.02) * CFrame.Angles(0, math.rad(b[5]), 0), ST.cream)
				y += b[2]
			end
			add("Base", "Drum", "vcyl", Vector3.new(3.4, 1.6, 3.4), at(0, y + 0.8, 0), ST.cream)
			add("Base", "Dome", "egg", Vector3.new(3.6, 3.4, 3.6), at(0, y + 2.4, 0), ST.sky)
			add("Base", "Spire", "vcyl", Vector3.new(0.3, 2, 0.3), at(0, y + 4.6, 0), ST.gold)
			add("Base", "Door", "box", Vector3.new(1.6, 1.4, 0.3), at(0, 0.8, -2.85), ST.timber)
			window("Window1", -1.6, 2.4, -2.62, 1, 0.8)
			window("Window2", 1.4, 5.8, -2.42, 1, 0.8)
			window("Window3", -1.0, 9.6, -2.12, 1, 0.8)
			add("stage1_lights", "DomeRing", "vcyl", Vector3.new(3.8, 0.3, 3.8), at(0, y + 1.7, 0), WARM, true)
			add("stage1_lights", "Star", "ball", Vector3.new(1.1, 0, 0), at(0, y + 6.1, 0), ST.gold, true)
			add("stage2_extras", "Bookmark", "box", Vector3.new(0.5, 3, 0.1), at(1.8, 6.4, -2.4), ST.red)
			add("stage3_resident", "Owl", "egg", Vector3.new(0.7, 0.9, 0.7), at(-1.3, y + 0.5, -1.4), ST.timber)
		elseif id == "ss_beach_hut" then
			-- Rare Home, h 8: a striped beach hut on short stilts with a deck and a pitched roof
			add("Base", "Deck", "box", Vector3.new(7, 0.4, 7), at(0, 0.9, 0), SS.wood)
			for i, p in { { -3, -3 }, { 3, -3 }, { -3, 3 }, { 3, 3 } } do
				add("Base", "Stilt" .. i, "box", Vector3.new(0.4, 0.9, 0.4), at(p[1], 0.45, p[2]), SS.wood)
			end
			add("Base", "Hut", "box", Vector3.new(5, 4, 4.4), at(0, 3.1, 0.8), SS.white)
			for i = 1, 5 do
				if i % 2 == 1 then
					add("Base", "Stripe" .. i, "box", Vector3.new(1, 4, 0.12), at(-2 + (i - 1), 3.1, -1.45), SS.sky)
				end
			end
			gable("Base", 5.6, 5, 5.1, 2.2, SS.coral, 0.8)
			add("Base", "Door", "box", Vector3.new(1.2, 2.2, 0.2), at(0, 2.2, -1.55), SS.navy)
			window("Window", 1.6, 3.8, -1.55, 0.8, 0.8)
			add("stage2_extras", "Towel", "box", Vector3.new(1.6, 0.1, 2.4), at(-2.4, 1.15, -2.4), SS.yellow)
			add("stage3_resident", "Crab", "ball", Vector3.new(0.6, 0, 0), at(2.6, 1.4, -2.8), SS.coral)
		elseif id == "ss_shell_shop" then
			-- Rare Shop, h 8: a spiral seashell (stacked shrinking rings) with a striped stall at the front
			add("Base", "Sand", "box", Vector3.new(7.2, 0.3, 7.2), at(0, 0.15, 0), SS.sand)
			for i = 1, 6 do
				local dd = 6.2 - i * 0.85
				add("Base", "Whorl" .. i, "egg", Vector3.new(dd, 1.6, dd), at((i - 1) * 0.18, 0.6 + i * 1.05, 0.6 + (i - 1) * 0.12), if i % 2 == 0 then SS.pink else SS.white)
			end
			add("Base", "Counter", "box", Vector3.new(4.2, 1.2, 1), at(0, 0.9, -2.8), SS.wood)
			add("Base", "Opening", "egg", Vector3.new(2.4, 2.6, 0.6), at(0, 2.2, -1.9), SS.coral)
			window("Lamp", 0, 3.7, -2.05, 1.2, 0.5)
			add("stage2_extras", "Awning", "wedge", Vector3.new(4.6, 0.6, 1.4), at(0, 3.0, -3.0) * CFrame.Angles(0, math.pi, 0), SS.sky)
			add("stage3_resident", "Starfish", "box", Vector3.new(0.8, 0.15, 0.8), at(2.4, 0.35, -2.8) * CFrame.Angles(0, math.rad(45), 0), SS.yellow)
		elseif id == "ss_boathouse" then
			-- Legendary Home, h 13: a tall blue boathouse on stilts over water, big gable, a boat in the slip, a flag
			add("Base", "Water", "box", Vector3.new(7.2, 0.3, 7.2), at(0, 0.15, 0), SS.sea)
			for i, p in { { -3.1, -3.1 }, { 3.1, -3.1 }, { -3.1, 3.1 }, { 3.1, 3.1 } } do
				add("Base", "Pile" .. i, "box", Vector3.new(0.5, 2.6, 0.5), at(p[1], 1.3, p[2]), SS.wood)
			end
			add("Base", "Floor", "box", Vector3.new(7, 0.4, 7), at(0, 2.8, 0), SS.wood)
			add("Base", "House", "box", Vector3.new(6, 5, 5.4), at(0, 5.5, 0.4), SS.sky)
			gable("Base", 6.6, 6.2, 8, 3.6, SS.navy, 0.4)
			add("Base", "SlipDoor", "box", Vector3.new(3.4, 3.2, 0.2), at(0, 4.6, -2.35), SS.white)
			add("Base", "Boat", "wedge", Vector3.new(1.6, 0.8, 3), at(0, 0.7, -3.6) * CFrame.Angles(math.pi, 0, 0), SS.coral)
			add("Base", "Pole", "box", Vector3.new(0.2, 2.4, 0.2), at(2.6, 12.4, 1.6), SS.white)
			window("WindowL", -2, 6.6, -2.35, 0.9, 0.9)
			window("WindowR", 2, 6.6, -2.35, 0.9, 0.9)
			window("Gable", 0, 9.4, -2.1, 1, 0.7)
			add("stage2_extras", "Flag", "box", Vector3.new(0.1, 0.8, 1.2), at(2.6, 13.1, 1.0), SS.coral)
			add("stage3_resident", "Gull", "ball", Vector3.new(0.6, 0, 0), at(-2.4, 3.3, -3.2), SS.white)
		elseif id == "ss_tide_pool_park" then
			-- Legendary Green, h 11: sand and rock pools with a tall striped lifeguard tower
			add("Base", "Sand", "box", Vector3.new(7.2, 0.3, 7.2), at(0, 0.15, 0), SS.sand)
			add("Base", "Pool1", "vcyl", Vector3.new(3, 0.2, 3), at(-1.8, 0.35, -1.6), SS.sea)
			add("Base", "Pool2", "vcyl", Vector3.new(2.2, 0.2, 2.2), at(1.8, 0.35, -2.2), SS.sea)
			for i, r in { { -3, 0.5, -0.2, 1.2 }, { -0.4, 0.5, -2.8, 1 }, { 3, 0.5, -0.8, 1.3 }, { 0.6, 0.5, -0.4, 0.9 } } do
				add("Base", "Rock" .. i, "ball", Vector3.new(r[4], 0, 0), at(r[1], r[2], r[3]), SS.rock)
			end
			for i, p in { { 0.8, 1.2 }, { 2.8, 1.2 }, { 0.8, 3.2 }, { 2.8, 3.2 } } do
				add("Base", "Leg" .. i, "box", Vector3.new(0.3, 6.4, 0.3), at(p[1], 3.2, p[2]), SS.white)
			end
			add("Base", "Platform", "box", Vector3.new(2.8, 0.3, 2.8), at(1.8, 6.5, 2.2), SS.wood)
			add("Base", "Cabin", "box", Vector3.new(2.4, 2, 2.4), at(1.8, 7.65, 2.2), SS.coral)
			add("Base", "CabinRoof", "egg", Vector3.new(3, 1.6, 3), at(1.8, 9, 2.2), SS.white)
			add("Base", "Ladder", "box", Vector3.new(0.8, 6.4, 0.12), at(1.8, 3.2, 0.9) * CFrame.Angles(math.rad(-15), 0, 0), SS.wood)
			window("CabinWindow", 1.8, 7.9, 0.95, 1.4, 0.6)
			add("stage1_lights", "PoolGlow", "vcyl", Vector3.new(1, 0.1, 1), at(-1.8, 0.48, -1.6), SS.sky, true)
			add("stage2_extras", "Umbrella", "egg", Vector3.new(2.4, 0.8, 2.4), at(-2.2, 2.6, 2.4), SS.yellow)
			add("stage2_extras", "UmbrellaPole", "box", Vector3.new(0.15, 2.4, 0.15), at(-2.2, 1.3, 2.4), SS.white)
			add("stage3_resident", "Starfish", "box", Vector3.new(0.7, 0.12, 0.7), at(-1.8, 0.5, -1.6) * CFrame.Angles(0, math.rad(30), 0), SS.coral)
		elseif id == "ss_carousel_pier" then
			-- Mythic Shop, h 17: a pier deck with a round carousel, ring of poles, a tall stepped canopy and a flag
			add("Base", "Deck", "box", Vector3.new(7.2, 0.6, 7.2), at(0, 0.6, 0), SS.wood)
			for i, p in { { -3.2, -3.2 }, { 3.2, -3.2 }, { -3.2, 3.2 }, { 3.2, 3.2 } } do
				add("Base", "Pile" .. i, "box", Vector3.new(0.4, 0.3, 0.4), at(p[1], 0.15, p[2]), SS.wood)
			end
			add("Base", "Platform", "vcyl", Vector3.new(6.6, 0.6, 6.6), at(0, 1.2, 0), SS.white)
			add("Base", "Core", "vcyl", Vector3.new(1.6, 6, 1.6), at(0, 4.5, 0), SS.coral)
			for i = 1, 8 do
				local a = (i - 1) / 8 * math.pi * 2
				add("Base", "Pole" .. i, "box", Vector3.new(0.18, 5.2, 0.18), at(math.cos(a) * 2.8, 4.1, math.sin(a) * 2.8), SS.yellow)
				if i % 2 == 1 then
					add("Base", "Horse" .. i, "egg", Vector3.new(0.6, 0.9, 1.4), at(math.cos(a) * 2.8, 2.9, math.sin(a) * 2.8) * CFrame.Angles(0, -a, 0), SS.white)
				end
			end
			cone("Base", "Canopy", 7, 6.7, 6.6, 6, SS.sky)
			add("Base", "FlagPole", "box", Vector3.new(0.18, 2.6, 0.18), at(0, 14.6, 0), SS.white)
			add("stage1_lights", "LightRing", "vcyl", Vector3.new(7.1, 0.25, 7.1), at(0, 6.8, 0), WARM, true)
			add("stage1_lights", "CrownGem", "ball", Vector3.new(0.9, 0, 0), at(0, 16.3, 0), WARM, true)
			add("stage2_extras", "Flag", "box", Vector3.new(0.1, 0.8, 1.4), at(0, 15.4, -0.75), SS.coral)
			add("stage3_resident", "Gull", "ball", Vector3.new(0.6, 0, 0), at(3, 1.2, -3), SS.white)
		elseif id == "ss_kite_dunes" then
			-- Mythic Green, h 18: sand dunes with grass tufts and a tall pole flying a string of kites
			add("Base", "DuneA", "egg", Vector3.new(7.2, 2.4, 4.6), at(0, 0.6, 1.2), SS.sand)
			add("Base", "DuneB", "egg", Vector3.new(4.6, 1.8, 3.8), at(-1.2, 0.5, -1.8), SS.sand)
			for i, t in { { -2.6, 1.6, 1.4 }, { 2.4, 1.5, 0.6 }, { -0.4, 1.1, -2.4 }, { 1.6, 1.9, 2.2 } } do
				add("Base", "Grass" .. i, "box", Vector3.new(0.3, 1.2, 0.3), at(t[1], t[2], t[3]) * CFrame.Angles(0, 0, math.rad(12 * i)), SS.grass)
			end
			add("Base", "Pole", "vcyl", Vector3.new(0.35, 13, 0.35), at(1.8, 7.5, 1.6), SS.white)
			local kites = { { 2.4, 14.6, 0.8, SS.coral }, { 0.2, 16.4, 0.2, SS.yellow }, { -2.2, 13.4, -0.4, SS.sky }, { -0.8, 11.2, 0.6, SS.pink } }
			for i, k in kites do
				add("Base", "Kite" .. i, "box", Vector3.new(1.8, 1.8, 0.12), at(k[1], k[2], k[3]) * CFrame.Angles(0, 0, math.rad(45)), k[4])
				add("Base", "Tail" .. i, "box", Vector3.new(0.12, 1.4, 0.12), at(k[1], k[2] - 1.8, k[3]), SS.white)
			end
			add("stage1_lights", "TopLantern", "ball", Vector3.new(0.8, 0, 0), at(1.8, 14.3, 1.6), WARM, true)
			add("stage1_lights", "CrownGem", "ball", Vector3.new(0.9, 0, 0), at(0.2, 17.6, 0.2), SS.yellow, true)
			add("stage2_extras", "Bucket", "vcyl", Vector3.new(0.7, 0.7, 0.7), at(-2.2, 1.1, -2.6), SS.coral)
			add("stage3_resident", "Crab", "ball", Vector3.new(0.6, 0, 0), at(2.6, 0.6, -2.8), SS.coral)
		elseif id == "ss_ferris_wheel" then
			-- Celestial Shop, h 22: a two-storey striped boardwalk pavilion carrying a Ferris wheel on A-frame legs
			-- (the wheel stays inside the 7.4-stud footprint: radius 3.4), gondolas and a glowing hub
			add("Base", "Deck", "box", Vector3.new(7.2, 0.6, 6.4), at(0, 0.3, 0), SS.wood)
			add("Base", "Pavilion", "box", Vector3.new(6.6, 8, 5.6), at(0, 4.6, 0), SS.white)
			for i = 1, 5 do
				add("Base", "Stripe" .. i, "box", Vector3.new(0.6, 8, 0.12), at(-2.6 + (i - 1) * 1.3, 4.6, -2.85), SS.coral)
			end
			add("Base", "Roof", "box", Vector3.new(7, 0.5, 6), at(0, 8.85, 0), SS.navy)
			add("Base", "Door", "box", Vector3.new(1.6, 2.4, 0.2), at(0, 1.8, -2.95), SS.navy)
			window("WindowL", -1.9, 5.6, -2.9, 1, 1)
			window("WindowR", 1.9, 5.6, -2.9, 1, 1)
			local hubY = 15.2
			for _, side in { -1, 1 } do
				add("Base", "LegA" .. side, "box", Vector3.new(0.4, 6.8, 0.4), at(-1.3, 12.3, side * 1.1) * CFrame.Angles(0, 0, math.rad(-14)), SS.navy)
				add("Base", "LegB" .. side, "box", Vector3.new(0.4, 6.8, 0.4), at(1.3, 12.3, side * 1.1) * CFrame.Angles(0, 0, math.rad(14)), SS.navy)
			end
			add("Base", "Axle", "cyl", Vector3.new(2.6, 0.6, 0.6), at(0, hubY, 0) * CFrame.Angles(0, math.pi / 2, 0), SS.white)
			local R = 3.4
			for i = 1, 8 do
				local a = (i - 1) / 8 * math.pi * 2
				add("Base", "Spoke" .. i, "box", Vector3.new(0.2, R, 0.2), at(math.cos(a) * R / 2, hubY + math.sin(a) * R / 2, 0) * CFrame.Angles(0, 0, a - math.pi / 2), SS.white)
			end
			for i = 1, 16 do
				local a = (i - 0.5) / 16 * math.pi * 2
				local seg = 2 * R * math.sin(math.pi / 16) + 0.1
				add("Base", "Rim" .. i, "box", Vector3.new(seg, 0.3, 0.3), at(math.cos(a) * R, hubY + math.sin(a) * R, 0) * CFrame.Angles(0, 0, a + math.pi / 2), SS.coral)
			end
			for i = 1, 8 do
				local a = (i - 1) / 8 * math.pi * 2 + math.pi / 8
				local col = ({ SS.yellow, SS.sky, SS.pink, SS.sea })[(i - 1) % 4 + 1]
				add("Base", "Gondola" .. i, "egg", Vector3.new(0.9, 0.8, 0.9), at(math.cos(a) * (R - 0.3), hubY + math.sin(a) * (R - 0.3) - 0.5, -0.5), col)
			end
			add("Base", "Mast", "vcyl", Vector3.new(0.25, 2.6, 0.25), at(0, hubY + R + 1.4, 0.6), SS.white)
			add("stage1_lights", "Hub", "ball", Vector3.new(1.0, 0, 0), at(0, hubY, -0.4), WARM, true)
			add("stage1_lights", "RimGlow", "ball", Vector3.new(0.5, 0, 0), at(0, hubY - R, -0.3), WARM, true)
			add("stage1_lights", "TopStar", "ball", Vector3.new(1.0, 0, 0), at(0, hubY + R + 3.1, 0.6), SS.yellow, true)
			add("stage2_extras", "Pennants", "box", Vector3.new(6.6, 0.5, 0.1), at(0, 8.2, -2.95), SS.sky)
			add("stage3_resident", "Balloon", "ball", Vector3.new(0.7, 0, 0), at(3.0, 1.4, -3.0), SS.pink)
		elseif id == "ss_coral_lighthouse" then
			-- Celestial Home, h 27: a tapered striped lighthouse on coral rocks, gallery, lantern room, cone cap
			for i, r in { { -2.4, 0.7, -2, 1.8 }, { 2.4, 0.6, -1.8, 1.6 }, { -2.2, 0.6, 2.4, 1.5 }, { 2.6, 0.8, 2.2, 1.9 } } do
				add("Base", "Rock" .. i, "ball", Vector3.new(r[4], 0, 0), at(r[1], r[2], r[3]), if i % 2 == 0 then SS.coral else SS.rock)
			end
			add("Base", "Plinth", "vcyl", Vector3.new(6.4, 1.2, 6.4), at(0, 0.6, 0), SS.rock)
			local y = 1.2
			for i = 1, 8 do
				local dd = 5.2 - i * 0.32
				add("Base", "Band" .. i, "vcyl", Vector3.new(dd, 2.3, dd), at(0, y + 1.15, 0), if i % 2 == 0 then SS.coral else SS.white)
				y += 2.3
			end
			add("Base", "Gallery", "vcyl", Vector3.new(4.4, 0.4, 4.4), at(0, y + 0.2, 0), SS.navy)
			add("Base", "Rail", "vcyl", Vector3.new(4.2, 0.8, 4.2), at(0, y + 0.8, 0), SS.white)
			add("Base", "LanternFrame", "vcyl", Vector3.new(2.6, 0.3, 2.6), at(0, y + 3.4, 0), SS.navy)
			cone("Base", "Cap", 2.8, y + 3.55, 2.4, 4, SS.coral)
			add("Base", "Door", "box", Vector3.new(1.2, 2, 0.3), at(0, 2.2, -2.55), SS.navy)
			window("Window1", 0, 6.4, -2.2, 0.7, 0.9)
			window("Window2", 0, 11.0, -1.9, 0.7, 0.9)
			add("stage1_lights", "Lantern", "vcyl", Vector3.new(2.2, 2.2, 2.2), at(0, y + 2.2, 0), WARM, true)
			add("stage1_lights", "Star", "ball", Vector3.new(0.8, 0, 0), at(0, y + 6.4, 0), SS.yellow, true)
			add("stage2_extras", "Flags", "box", Vector3.new(3.6, 0.3, 0.1), at(0, 3.6, -2.7), SS.sky)
			add("stage3_resident", "Seal", "egg", Vector3.new(1.2, 0.7, 0.7), at(2.6, 1.9, 2.2), SS.rock)
		end

		-- Root (PrimaryPart) + CollisionBox from what was built, attributes, envelope check
		local okBox, cf, ext = pcall(function()
			return m:GetBoundingBox()
		end)
		local root = Instance.new("Part")
		root.Name = "Root"
		root.Anchored = true
		root.Size = Vector3.new(7, 0.2, 7)
		root.CFrame = CFrame.new(0, 0.1, 0)
		root.Transparency = 1
		root.CanCollide = false
		root.CastShadow = false
		root.Parent = m
		m.PrimaryPart = root
		local height = 0
		if okBox then
			local lo = (cf :: CFrame).Position - (ext :: Vector3) / 2
			local hi = (cf :: CFrame).Position + (ext :: Vector3) / 2
			lo = Vector3.new(lo.X, math.max(0, lo.Y), lo.Z)
			height = hi.Y
			local box = Instance.new("Part")
			box.Name = "CollisionBox"
			box.Anchored = true
			box.Size = hi - lo
			box.CFrame = CFrame.new((lo + hi) / 2)
			box.Transparency = 1
			box.CanCollide = true
			box.CastShadow = false
			box.Parent = m
			local foot = math.max(ext.X, ext.Z)
			if foot > 7.4 + 0.05 then
				table.insert(report, string.format("WARN %s: footprint %.2f > 7.4", id, foot))
			end
		end
		if height > MAX_H[rarity] + 0.05 then
			table.insert(report, string.format("WARN %s: height %.2f > %s envelope %d", id, height, rarity, MAX_H[rarity]))
		end
		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (bottom centre)
		m:SetAttribute("Placeholder", true)
		m:SetAttribute("Theme", theme)
		m:SetAttribute("Rarity", rarity)
		m:SetAttribute("Family", family)
		if SIG[rarity] then
			m:SetAttribute("Signature", SIG[rarity])
		end
		m:SetAttribute("ArtSource", "placeholder")
		m:SetAttribute("Parts", count)
		m:SetAttribute("Height", math.floor(height * 100 + 0.5) / 100)
		m.Parent = bFolder
		table.insert(report, string.format("BUILT Buildings/%s: %s %s %s, %d parts, height %.1f", id, theme, rarity, family, count, height))
	end
	return report
end
