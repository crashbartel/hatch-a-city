-- Edit-mode recipe (M14 Part 4, K1; K2 fix round for review F5): imports ONE theme's `<theme>_v2` building set (the new
-- Shop / Park buildings of docs/m14/D2_new_buildings_list.md, contract section 5b) into
-- ReplicatedStorage.HAC.Assets.Buildings/<id>, from the manifest its art worker writes: art/export/<theme>_v2/manifest.json,
-- also generated as studio/<Theme>ManifestV2.luau (a ModuleScript returning the JSON text). One recipe for all eight
-- themes: the theme, the ids and the mesh prefix come from the manifest, so a theme's art can land in any round (two
-- buildings first, the rest later) with no code change. Same model shape as the v1 recipes (studio/ImportContemporary.luau
-- and siblings).
--
-- LOCAL ONLY: meshes are read through rbxasset:// from Studio's content folder.
-- RUN THIS FIRST, every time a theme's v2 art changes (from the project root):
--   python tools/install_content.py   (copies art/export/<theme>_v2/**/rbxmesh/*.mesh and the set's palette PNGs to
--                                      <Studio content>/HAC/<theme>_v2/)
-- Luau cannot check that a mesh file exists, so a mesh that was not installed would leave an invisible building (and the
-- placeholder block no longer shows once Buildings/<id> exists). The result therefore ends with one "MESHES <id>: ..."
-- line per built id listing every mesh path it uses: compare it with <Studio content>/HAC/<theme>_v2/.
-- Every `<theme>_v2` set owns its palette PNG (and, for snow themes, the snowy twin that tools/snow_palettes.py writes;
-- docs/m14/RV2_k1_review.md section 9), so the default texture is rbxasset://HAC/<theme>_v2/hac_<theme>_palette.png unless
-- the manifest names its own `texture`.
--
-- Refuses unless game.PlaceId == 0 and ReplicatedStorage.HAC.Assets.Buildings exists. Every manifest entry is VALIDATED
-- before anything is deleted: an entry that is malformed or misses a field ("INVALID" line), an id that is not a catalogue
-- building of the manifest's theme, an id of `buildings` that is not in `order`, or an id of `order` with no entry
-- ("SKIPPED" lines) leaves the existing Buildings/<id> untouched. A new model is built completely before the old one is
-- removed. Builds / replaces ONLY Buildings/<id> for valid ids, and never replaces a model imported from another set
-- (ArtSource not "<theme>_v2/...", e.g. a shipped v1 model) unless opts.force. A catalogue id with no model keeps the
-- placeholder route (PlotService / Placement / Preview build a block), so importing is never required for a building to
-- hatch, show or place.
--   Model <id>  PrimaryPart Root (invisible 7 x 0.2 x 7), WorldPivot = bottom centre, front = -Z
--     CollisionBox  invisible, CanCollide, sized to the manifest bbox
--     Base, stage1_lights, stage2_extras, stage3_resident   child Models, each holding mesh Parts named "Mesh"
--   Emissive parts: Neon, own colour, no texture, no shadow. Model attributes: Theme, Rarity, Family, Placeholder = false,
--   LocalOnlyMeshes = true, ArtSource = "<theme>_v2/<id>", Tris, Parts, Height.
--
-- Run (command bar, Edit mode), e.g. for Suburban once studio/SuburbanManifestV2.luau is synced:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportBuildingsV2.Source)()(require(R.SuburbanManifestV2))
--   -- options: (json, { only = { "sb_pizza_corner" }, prefix = "rbxasset://HAC/suburban_v2/", texture = "...", force = false })
-- Idempotent. Result lines: "Buildings/<id>: ..." (built), "SKIPPED ...", "INVALID ...", "MESHES <id>: ...".

local GROUPS = { "Base", "stage1_lights", "stage2_extras", "stage3_resident" }

-- "" when t is a list of n numbers, else a reason
local function numList(t: any, n: number, what: string): string
	if type(t) ~= "table" or #t ~= n then
		return `{what} is not a list of {n} numbers`
	end
	for i = 1, n do
		if type(t[i]) ~= "number" or t[i] ~= t[i] then
			return `{what}[{i}] is not a number`
		end
	end
	return ""
end

-- nil when the manifest entry can be built, else the first problem found (nothing is touched for it)
local function entryProblem(b: any): string?
	if type(b) ~= "table" then
		return "the entry is not a table"
	end
	if type(b.bbox) ~= "table" then
		return "bbox is missing"
	end
	local e = numList(b.bbox[1], 3, "bbox[1]")
	if e == "" then
		e = numList(b.bbox[2], 3, "bbox[2]")
	end
	if e ~= "" then
		return e
	end
	for k = 1, 3 do
		if b.bbox[2][k] <= b.bbox[1][k] then
			return "bbox is empty or inverted on axis " .. k
		end
	end
	if b.tris ~= nil and type(b.tris) ~= "number" then
		return "tris is not a number"
	end
	if type(b.objects) ~= "table" or next(b.objects) == nil then
		return "objects is missing or empty"
	end
	local hasBase = false
	for oname, o in b.objects do
		if type(o) ~= "table" then
			return `object {oname} is not a table`
		end
		if type(o.mesh) ~= "string" or #o.mesh == 0 or string.find(o.mesh, "..", 1, true) or string.find(o.mesh, "[/\\]") then
			return `object {oname}: mesh is missing or not a plain file name`
		end
		if not table.find(GROUPS, o.group) then
			return `object {oname}: group {tostring(o.group)} is not Base / stage1_lights / stage2_extras / stage3_resident`
		end
		hasBase = hasBase or o.group == "Base"
		e = numList(o.color, 3, `object {oname}: color`)
		if e ~= "" then
			return e
		end
		for k = 1, 3 do
			if o.color[k] < 0 or o.color[k] > 255 then
				return `object {oname}: color[{k}] is outside 0..255`
			end
		end
		if o.pivot ~= nil then
			e = numList(o.pivot, 3, `object {oname}: pivot`)
			if e ~= "" then
				return e
			end
		end
		if o.tris ~= nil and type(o.tris) ~= "number" then
			return `object {oname}: tris is not a number`
		end
	end
	if not hasBase then
		return "no object in the Base group"
	end
	return nil
end

return function(manifestJson: string, opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "ImportBuildingsV2: LOCAL place only (PlaceId 0)")
	opts = opts or {}
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")

	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	local bFolder = assets and assets:FindFirstChild("Buildings")
	assert(bFolder, "ReplicatedStorage.HAC.Assets.Buildings is missing: refusing (run BuildWorld / restore the place first)")
	local Buildings = require(hac:WaitForChild("Shared"):WaitForChild("Buildings") :: ModuleScript) :: any

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and type(manifest.buildings) == "table", "not a HAC building manifest")
	local theme = opts.theme or manifest.theme
	assert(type(theme) == "string" and Buildings.byTheme[theme] ~= nil, "unknown manifest theme " .. tostring(theme))
	assert(type(manifest.format) == "string" and string.find(manifest.format, "^hac%-") ~= nil,
		"unexpected manifest format " .. tostring(manifest.format))
	local set = theme .. "_v2"
	local prefix = opts.prefix or manifest.mesh_id_prefix or ("rbxasset://HAC/" .. set .. "/")
	assert(type(prefix) == "string" and string.find(prefix, "^rbxasset://") ~= nil, "mesh_id_prefix is not an rbxasset:// path")
	local texture = opts.texture or manifest.texture or `rbxasset://HAC/{set}/hac_{theme}_palette.png`
	assert(type(texture) == "string", "texture is not a string")
	local only: { [string]: boolean }? = nil
	if opts.only then
		local s: { [string]: boolean } = {}
		for _, id in opts.only do
			s[id] = true
		end
		only = s
	end

	local built: { string } = {}
	local meshLines: { string } = {}

	-- 1. the id list: manifest order when given (each id of `buildings` missing from it is reported), else sorted ids
	local ids: { string } = {}
	if type(manifest.order) == "table" then
		local inOrder: { [string]: boolean } = {}
		for _, id in manifest.order do
			if type(id) ~= "string" then
				table.insert(built, `INVALID order entry {tostring(id)}: not an id`)
			elseif inOrder[id] then
				table.insert(built, `SKIPPED {id}: listed twice in order (built once)`)
			else
				inOrder[id] = true
				if manifest.buildings[id] ~= nil then
					table.insert(ids, id)
				elseif not only or only[id] then
					table.insert(built, `SKIPPED {id}: in order but has no entry in buildings`)
				end
			end
		end
		local extra: { string } = {}
		for id in manifest.buildings do
			if not inOrder[id] and (not only or only[id]) then
				table.insert(extra, tostring(id))
			end
		end
		table.sort(extra)
		for _, id in extra do
			table.insert(built, `SKIPPED {id}: in buildings but not in order (add it to the manifest's order)`)
		end
	else
		for id in manifest.buildings do
			table.insert(ids, tostring(id))
		end
		table.sort(ids)
	end

	-- 2. validate EVERYTHING before any model is touched
	local todo: { string } = {}
	for _, id in ids do
		if only and not only[id] then
			continue
		end
		local def = Buildings.byId[id]
		if not def or def.theme ~= theme then
			table.insert(built, `SKIPPED {id}: not a {theme} building in Buildings.luau`)
			continue
		end
		local problem = entryProblem(manifest.buildings[id])
		if problem then
			table.insert(built, `INVALID {id}: {problem}; Buildings/{id} left untouched`)
			continue
		end
		local old = bFolder:FindFirstChild(id)
		local src = old and old:GetAttribute("ArtSource")
		if old and type(src) == "string" and string.sub(src, 1, #set + 1) ~= set .. "/" and not opts.force then
			table.insert(built, `SKIPPED {id}: Buildings/{id} comes from {src} (pass force = true to replace it)`)
			continue
		end
		table.insert(todo, id)
	end

	local function v3(t): Vector3
		return Vector3.new(t[1], t[2], t[3])
	end

	local function plainPart(name: string, size: Vector3, cf: CFrame): Part
		local p = Instance.new("Part")
		p.Name = name
		p.Anchored = true
		p.Size = size
		p.CFrame = cf
		p.TopSurface = Enum.SurfaceType.Smooth
		p.BottomSurface = Enum.SurfaceType.Smooth
		p.Material = Enum.Material.SmoothPlastic
		return p
	end

	local function meshPart(o): Part
		local p = plainPart("Mesh", Vector3.new(1, 1, 1), CFrame.new(0, 0, 0))
		p.CanCollide = false -- before CanQuery: CanQuery can only be false on non-colliding parts
		p.CanQuery = false
		p.CanTouch = false
		p.Color = Color3.fromRGB(o.color[1], o.color[2], o.color[3])
		local sm = Instance.new("SpecialMesh")
		sm.MeshType = Enum.MeshType.FileMesh
		sm.MeshId = prefix .. o.mesh
		sm.Scale = Vector3.new(1, 1, 1)
		if o.emissive then
			p.Material = Enum.Material.Neon
			p.CastShadow = false
		else
			p.Material = Enum.Material.SmoothPlastic
			p.CastShadow = true
			sm.TextureId = texture
		end
		sm.Parent = p
		p.PivotOffset = CFrame.new(v3(o.pivot or { 0, 0, 0 }))
		p:SetAttribute("Mesh", o.mesh)
		p:SetAttribute("Tris", o.tris)
		p:SetAttribute("Emissive", o.emissive == true)
		return p
	end

	-- 3. build each valid id completely, THEN swap it in for the old model
	for _, id in todo do
		local def = Buildings.byId[id]
		local b = manifest.buildings[id]

		local m = Instance.new("Model")
		m.Name = id
		local root = plainPart("Root", Vector3.new(7, 0.2, 7), CFrame.new(0, 0.1, 0))
		root.Transparency = 1
		root.CanCollide = false
		root.CastShadow = false
		root.Parent = m
		m.PrimaryPart = root
		local lo, hi = v3(b.bbox[1]), v3(b.bbox[2])
		local box = plainPart("CollisionBox", hi - lo, CFrame.new((lo + hi) / 2))
		box.Transparency = 1
		box.CanCollide = true
		box.CastShadow = false
		box.Parent = m

		local groups: { [string]: Instance } = {}
		for _, g in GROUPS do
			local gm = Instance.new("Model")
			gm.Name = g
			gm.Parent = m
			groups[g] = gm
		end
		local names = {}
		for oname in b.objects do
			table.insert(names, oname)
		end
		table.sort(names)
		local parts = 0
		local meshes: { string } = {}
		for _, oname in names do
			local o = b.objects[oname]
			meshPart(o).Parent = groups[o.group]
			table.insert(meshes, o.mesh)
			parts += 1
		end
		for _, g in GROUPS do
			if #groups[g]:GetChildren() == 0 then
				groups[g]:Destroy()
			end
		end

		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (bottom centre)
		m:SetAttribute("Theme", theme)
		m:SetAttribute("Rarity", b.rarity or def.rarity)
		m:SetAttribute("Family", b.family or def.family)
		m:SetAttribute("Placeholder", false)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("ArtSource", set .. "/" .. id)
		m:SetAttribute("Tris", b.tris)
		m:SetAttribute("Parts", parts)
		m:SetAttribute("Height", hi.Y)

		local old = bFolder:FindFirstChild(id)
		while old do
			old:Destroy()
			old = bFolder:FindFirstChild(id)
		end
		m.Parent = bFolder
		table.insert(built, `Buildings/{id}: {parts} mesh parts + Root + CollisionBox, {b.tris} tris, {def.rarity}, h {hi.Y}`)
		table.insert(meshLines, `MESHES {id}: {prefix} + [{table.concat(meshes, ", ")}], texture {texture}`)
	end

	if #todo > 0 then
		table.insert(meshLines, `MESHES: Luau cannot see the files; each path above must exist under <Studio content>/HAC/{set}/ (python tools/install_content.py)`)
	end
	for _, line in meshLines do
		table.insert(built, line)
	end
	for _, line in built do
		print("[ImportBuildingsV2] " .. line)
	end
	return built
end
