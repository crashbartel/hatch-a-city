assert(game.PlaceId == 0, "wrong place")
-- M10 (A24 art, promoted by A25 for the Christmas Egg; lead-approved set, rulings R-X1 / R-X2): clone of
-- studio/ImportVictorian.luau. Manifest: studio/ChristmasManifest.luau (copied byte for byte from the A24 draft).
-- Imports ONLY Assets.Buildings/<xm_* id>; never calls BuildWorld; idempotent (each id is replaced, nothing else touched).
-- Edit-mode recipe: builds the Christmas set (8 xm_* buildings, Christmas Egg asset study) in ReplicatedStorage.HAC.Assets.Buildings/<id>
-- from the manifest written by art/blender/hac_christmas_v1.py (mode all): art/export/christmas_v1/manifest.json, also
-- generated as studio/ChristmasManifest.luau (a ModuleScript returning the JSON text). Studio cannot read disk, so the
-- manifest text is passed in. Same shape as studio/ImportSeaside.luau; it replaces any placeholder model for these ids
-- (BuildPlaceholders then leaves them alone because Placeholder = false).
--
-- LOCAL ONLY: meshes and the palette are read through rbxasset:// from Studio's content folder. COPY STEP (one flat folder):
--   <Studio content>/HAC/christmas_v1/  <-  art/export/christmas_v1/rbxmesh/*.mesh          (32 files)
--                                           art/export/christmas_v1/hac_christmas_palette.png
-- (Studio caches textures by URL: if an older copy was ever loaded in this session, restart Studio or pass
--  opts.texture = "rbxasset://HAC/christmas_v1/<renamed copy>.png".)
--
-- Refuses to run unless game.PlaceId == 0 (the LOCAL file place/HatchACity_local.rbxlx) and unless
-- ReplicatedStorage.HAC.Assets.Buildings exists. Builds/replaces ONLY Buildings/<id> for the 8 xm_* ids:
--   Model <id>  PrimaryPart Root (invisible 7 x 0.2 x 7, centred y 0.1), WorldPivot = bottom centre, front = -Z
--     CollisionBox  invisible, CanCollide, sized to the building's overall mesh bounds
--     Base, stage1_lights, stage2_extras, stage3_resident   child Models, each holding one mesh Part named "Mesh"
--   NO Anim folder: the Mythic / Celestial ids carry Signature = (none in this set: Common / Rare / Legendary only;
--   parametric themed effect) and export no Anim parts.
--   Every mesh Part: anchored 1x1x1 at CFrame.new(0, 0, 0) relative to the building origin (the mesh vertices carry
--   their own offsets), CanCollide/CanQuery/CanTouch false, SpecialMesh FileMesh MeshId rbxasset://HAC/christmas_v1/<file>.
--   Textured parts: SmoothPlastic, TextureId = palette, Color = the object's first palette colour (shows if the texture
--   fails). Emissive parts (stage1_lights, amber `lit_warm`): Neon, their own colour, NO texture, no shadow.
--   Model attributes: Theme = "christmas", Rarity, Family, Signature (none here), Placeholder = false,
--   LocalOnlyMeshes = true, ArtSource, Tris, Parts, Height.
--
-- Run (command bar, Edit mode, LOCAL place only), with ImportChristmas and ChristmasManifest as ModuleScripts in
-- ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportChristmas.Source)()(require(R.ChristmasManifest))
--   -- options: (json, { texture = "rbxasset://HAC/christmas_v1/hac_christmas_palette_v2.png", only = { "xm_grand_lodge" } })
-- Idempotent. NOT RUN by its author (no Studio access): see docs/ART_VICTORIAN.md "Unverified".

local IDS = {
	"xm_cocoa_stand", "xm_gingerbread_bakery", "xm_tree_lot", "xm_skate_hut",
	"xm_toy_workshop", "xm_post_office", "xm_clock_tower", "xm_grand_lodge",
}
local GROUPS = { "Base", "stage1_lights", "stage2_extras", "stage3_resident" }
local DEFAULT_PREFIX = "rbxasset://HAC/christmas_v1/"

return function(manifestJson: string, opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "ImportChristmas: LOCAL place only (game.PlaceId must be 0)")
	opts = opts or {}
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")

	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	local bFolder = assets and assets:FindFirstChild("Buildings")
	assert(bFolder, "ReplicatedStorage.HAC.Assets.Buildings is missing: refusing (run BuildWorld / restore the place first)")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and type(manifest.buildings) == "table", "not a HAC christmas manifest")
	assert(manifest.format == "hac-christmas-v1/1", "unexpected manifest format " .. tostring(manifest.format))
	local prefix = opts.prefix or manifest.mesh_id_prefix or DEFAULT_PREFIX
	local texture = opts.texture or manifest.texture or (prefix .. "hac_christmas_palette.png")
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
		p.PivotOffset = CFrame.new(v3(o.pivot))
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
		local old = bFolder:FindFirstChild(id)
		while old do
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
			assert(parent, `unexpected group {o.group} for {oname} (christmas has no Anim parts)`)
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
		m:SetAttribute("Theme", "christmas")
		m:SetAttribute("Rarity", b.rarity)
		m:SetAttribute("Family", b.family)
		if b.signature then
			m:SetAttribute("Signature", b.signature)
		end
		m:SetAttribute("Placeholder", false)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("ArtSource", "christmas_v1/" .. id)
		m:SetAttribute("Tris", b.tris)
		m:SetAttribute("Parts", parts)
		m:SetAttribute("Height", hi.Y)
		m.Parent = bFolder
		table.insert(built, `Buildings/{id}: {parts} mesh parts + Root + CollisionBox, {b.tris} tris, {b.rarity}, h {hi.Y}`)
	end

	for _, line in built do
		print("[ImportChristmas] " .. line)
	end
	return built
end
