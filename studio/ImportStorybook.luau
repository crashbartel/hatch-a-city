-- Edit-mode recipe: builds the Storybook Village set (8 st_* buildings) in ReplicatedStorage.HAC.Assets.Buildings/<id>
-- from art/export/storybook_v1/manifest.json (written by art/blender/hac_storybook_v1.py; also generated as
-- studio/StorybookManifest.luau, a ModuleScript returning the JSON text). Studio cannot read disk, so the manifest text
-- is passed in. It REPLACES the placeholder models built by studio/BuildPlaceholders.luau (BuildPlaceholders never
-- touches a model whose Placeholder attribute is not true, so re-running it afterwards keeps this art).
--
-- LOCAL ONLY: meshes and the palette are read through rbxasset:// from Studio's content folder. COPY STEP (one flat folder):
--   <Studio content>/HAC/storybook_v1/  <-  art/export/storybook_v1/rbxmesh/*.mesh          (32 files)
--                                           art/export/storybook_v1/hac_storybook_palette.png
-- (Studio caches textures by URL: if an older hac_storybook_palette.png was loaded this session, restart Studio or pass
--  opts.texture = "rbxasset://HAC/storybook_v1/<renamed copy>.png".)
--
-- Same shape as studio/ImportSuburban.luau. Builds/replaces ONLY Buildings/<id> for the 8 st_* ids:
--   Model <id>  PrimaryPart Root (invisible 7 x 0.2 x 7, centred y 0.1), WorldPivot = bottom centre, front = -Z
--     CollisionBox  invisible, CanCollide, sized to the building's overall mesh bounds
--     Base, stage1_lights, stage2_extras, stage3_resident   child Models, each holding one mesh Part named "Mesh"
--   NO Anim folder: the four Mythic / Celestial buildings use the GENERIC signatures "mythic" / "celestial", and
--   Signature.luau plays the generic whole-model rise only when a model has no Anim parts.
--   Every mesh Part: anchored 1x1x1 at CFrame.new(0, 0, 0) relative to the building origin (the mesh vertices carry
--   their own offsets), CanCollide/CanQuery/CanTouch false, SpecialMesh FileMesh MeshId rbxasset://HAC/storybook_v1/<file>.
--   Textured parts: SmoothPlastic, TextureId = palette, Color = the object's first palette colour (shows if the texture
--   fails). Emissive parts (stage1_lights: lit windows, lanterns, clock ring, gem / star shells): Neon, own colour, NO
--   texture, no shadow.
--   Model attributes: Theme = "storybook", Rarity, Family, Signature (Mythic / Celestial), Placeholder = false,
--   LocalOnlyMeshes = true, ArtSource, Tris, Parts.
--
-- Run (command bar, Edit mode), with ImportStorybook and StorybookManifest as ModuleScripts in ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportStorybook.Source)()(require(R.StorybookManifest))
--   -- options: (json, { texture = "rbxasset://HAC/storybook_v1/hac_storybook_palette_v2.png", only = { "st_hedge_maze" } })
-- Idempotent. NOT RUN by its author (no Studio access): see docs/STORYBOOK_ART.md "Unverified".

local IDS = {
	"st_toadstool_cottage", "st_teapot_tearoom", "st_boot_house", "st_wishing_well",
	"st_cuckoo_clock_shop", "st_hedge_maze", "st_beanstalk_house", "st_starlight_library",
}
local GROUPS = { "Base", "stage1_lights", "stage2_extras", "stage3_resident" }
local DEFAULT_PREFIX = "rbxasset://HAC/storybook_v1/"

return function(manifestJson: string, opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "wrong place")
	opts = opts or {}
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")

	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	local bFolder = assets and assets:FindFirstChild("Buildings")
	assert(bFolder, "ReplicatedStorage.HAC.Assets.Buildings is missing: refusing (run BuildWorld / restore the place first)")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and type(manifest.buildings) == "table", "not a HAC storybook manifest")
	assert(manifest.format == "hac-storybook-v1/1", "unexpected manifest format " .. tostring(manifest.format))
	local prefix = opts.prefix or manifest.mesh_id_prefix or DEFAULT_PREFIX
	local texture = opts.texture or manifest.texture or (prefix .. "hac_storybook_palette.png")
	local only: { [string]: boolean }? = nil
	if opts.only then
		local set: { [string]: boolean } = {}
		for _, id in opts.only do
			set[id] = true
		end
		only = set
	end

	local built: { string } = {}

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

	local function meshPart(name: string, o): Part
		local p = plainPart(name, Vector3.new(1, 1, 1), CFrame.new(0, 0, 0))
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
		p.PivotOffset = CFrame.new(v3(o.pivot)) -- part sits at the origin, so its pivot lands on the authored pivot
		p:SetAttribute("Mesh", o.mesh)
		p:SetAttribute("Tris", o.tris)
		p:SetAttribute("Emissive", o.emissive == true)
		return p
	end

	for _, id in IDS do
		if only and not only[id] then
			continue
		end
		local b = manifest.buildings[id]
		if not b then
			table.insert(built, `SKIPPED Buildings/{id}: not in manifest`)
			continue
		end
		local replaced = "new"
		local old = bFolder:FindFirstChild(id)
		while old do
			replaced = if old:GetAttribute("Placeholder") == true then "replaced placeholder" else "replaced art"
			old:Destroy()
			old = bFolder:FindFirstChild(id)
		end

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
		for _, oname in names do
			local o = b.objects[oname]
			local parent = groups[o.group]
			assert(parent, `unexpected group {o.group} for {oname} (storybook art has no Anim parts)`)
			local p = meshPart("Mesh", o)
			p.Parent = parent
			parts += 1
		end
		for _, g in GROUPS do
			if #groups[g]:GetChildren() == 0 then
				groups[g]:Destroy()
			end
		end

		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (bottom centre)
		m:SetAttribute("Theme", "storybook")
		m:SetAttribute("Rarity", b.rarity)
		m:SetAttribute("Family", b.family)
		if b.signature then
			m:SetAttribute("Signature", b.signature)
		end
		m:SetAttribute("Placeholder", false)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("ArtSource", "storybook_v1/" .. id)
		m:SetAttribute("Tris", b.tris)
		m:SetAttribute("Parts", parts)
		m.Parent = bFolder
		table.insert(built, `Buildings/{id}: {parts} mesh parts + Root + CollisionBox, {b.tris} tris, {b.rarity} ({replaced})`)
	end

	for _, line in built do
		print("[ImportStorybook] " .. line)
	end
	return built
end
