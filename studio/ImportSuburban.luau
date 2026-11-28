-- Edit-mode recipe: builds the Classic Suburban set (12 sb_* buildings) in ReplicatedStorage.HAC.Assets.Buildings/<id>
-- from the MERGED manifest written by `python art/blender/hac_suburban_high_v1.py --merge`
-- (art/export/suburban_v1/manifest.json, also generated as studio/SuburbanManifest.luau, a ModuleScript returning the
-- JSON text). Studio cannot read disk, so the manifest text is passed in.
--
-- LOCAL ONLY: meshes and the palette are read through rbxasset:// from Studio's content folder. COPY STEP (flatten the
-- three subsets into ONE folder; mesh file names are unique across subsets, the merge asserts it):
--   <Studio content>/HAC/suburban_v1/  <-  art/export/suburban_v1/common/rbxmesh/*.mesh
--                                          art/export/suburban_v1/rare/rbxmesh/*.mesh
--                                          art/export/suburban_v1/high/rbxmesh/*.mesh
--                                          art/export/suburban_v1/hac_suburban_palette.png
-- (Studio caches textures by URL: if an older hac_suburban_palette.png was ever loaded in this session, restart Studio
--  or pass opts.texture = "rbxasset://HAC/suburban_v1/<renamed copy>.png", see docs/THEMES_PASS_RESULTS.md fix list.)
--
-- Any place is accepted (the lead may restore into a local copy), but the recipe REFUSES to run unless
-- ReplicatedStorage.HAC.Assets.Buildings already exists. It builds/replaces ONLY Buildings/<id> for the 12 sb_* ids:
--   Model <id>  PrimaryPart Root (invisible 7 x 0.2 x 7, centred y 0.1), WorldPivot = bottom centre, front = -Z
--     CollisionBox  invisible, CanCollide, sized to the building's overall mesh bounds
--     Base, stage1_lights, stage2_extras, stage3_resident   child Models, each holding one mesh Part named "Mesh"
--                                                           (empty ones are dropped: the estate has no stage1/stage2)
--     Anim (Folder, sb_lantern_estate only)                 one Part per animated piece (Level1..3, Windows1..3,
--                                                           PorchLantern, CupolaLight), PivotOffset = authored pivot,
--                                                           attribute AnimPart = name; the lights also carry
--                                                           StarStage = 1, Emissive = true and AlwaysLit = true
--                                                           (lit at every star count, lead ruling R2)
--   Every mesh Part: anchored 1x1x1 at CFrame.new(0, 0, 0) relative to the building origin (the mesh vertices carry
--   their own offsets), CanCollide/CanQuery/CanTouch false, SpecialMesh FileMesh MeshId rbxasset://HAC/suburban_v1/<file>.
--   Textured parts: SmoothPlastic, TextureId = palette, Color = the object's first palette colour (shows if the texture
--   fails). Emissive parts (lit windows, lanterns, the cupola light): Neon, their own colour, NO texture, no shadow.
--   Model attributes: Theme = "suburban", Rarity, Family, Signature (estate only), Placeholder = false,
--   LocalOnlyMeshes = true, ArtSource, Tris, Parts.
--
-- Run (command bar, Edit mode), with ImportSuburban and SuburbanManifest as ModuleScripts in ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportSuburban.Source)()(require(R.SuburbanManifest))
--   -- options: (json, { texture = "rbxasset://HAC/suburban_v1/hac_suburban_palette_v2.png", only = { "sb_lantern_estate" } })
-- Idempotent. NOT RUN by its author (no Studio access this pass): see docs/ART_SUBURBAN_HIGH.md "Unverified".

local IDS = {
	"sb_porch_bungalow", "sb_cape_cottage", "sb_maple_ranch", "sb_twin_gable",
	"sb_foursquare", "sb_stone_cottage", "sb_garden_colonial", "sb_dormer_house",
	"sb_wraparound", "sb_turret_house", "sb_stonegate_lodge", "sb_lantern_estate",
}
local GROUPS = { "Base", "stage1_lights", "stage2_extras", "stage3_resident" }
local DEFAULT_PREFIX = "rbxasset://HAC/suburban_v1/"

return function(manifestJson: string, opts: { [string]: any }?): { string }
	opts = opts or {}
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")

	-- refuse unless the asset tree already exists (any place: the lead may restore into a local copy)
	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	local bFolder = assets and assets:FindFirstChild("Buildings")
	assert(bFolder, "ReplicatedStorage.HAC.Assets.Buildings is missing: refusing (run BuildWorld / restore the place first)")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and type(manifest.buildings) == "table", "not a HAC suburban manifest")
	assert(manifest.format == "hac-suburban-v1/1", "unexpected manifest format " .. tostring(manifest.format))
	local prefix = opts.prefix or manifest.mesh_id_prefix or DEFAULT_PREFIX
	local texture = opts.texture or manifest.texture or (prefix .. "hac_suburban_palette.png")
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
			table.insert(built, `SKIPPED Buildings/{id}: not in manifest (subset missing at merge time?)`)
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

		local parts, animCount = 0, 0
		for _, oname in names do
			local o = b.objects[oname]
			if o.group == "Anim" then
				local anim = m:FindFirstChild("Anim")
				if not anim then
					anim = Instance.new("Folder")
					anim.Name = "Anim"
					anim.Parent = m
				end
				local p = meshPart(o.animPart, o)
				p:SetAttribute("AnimPart", o.animPart)
				if o.starStage then
					p:SetAttribute("StarStage", o.starStage) -- lights: World.applyStars shows them from 1 star
					if id == "sb_lantern_estate" then
						p:SetAttribute("AlwaysLit", true) -- lead ruling R2: the Mythic showpiece stays lit at 0 stars
					end
				end
				p.Parent = anim
				animCount += 1
			else
				local parent = groups[o.group]
				assert(parent, `unknown group {o.group} for {oname}`)
				local p = meshPart("Mesh", o)
				p.Parent = parent
			end
			parts += 1
		end
		for _, g in GROUPS do
			if #groups[g]:GetChildren() == 0 then
				groups[g]:Destroy()
			end
		end

		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (bottom centre)
		m:SetAttribute("Theme", "suburban")
		m:SetAttribute("Rarity", b.rarity)
		m:SetAttribute("Family", b.family)
		if b.signature then
			m:SetAttribute("Signature", b.signature)
		end
		m:SetAttribute("Placeholder", false)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("ArtSource", "suburban_v1/" .. tostring(b.subset or "?") .. "/" .. id)
		m:SetAttribute("Tris", b.tris)
		m:SetAttribute("Parts", parts)
		m.Parent = bFolder
		table.insert(built, `Buildings/{id}: {parts} mesh parts ({animCount} Anim) + Root + CollisionBox, {b.tris} tris, {b.rarity}`)
	end

	for _, line in built do
		print("[ImportSuburban] " .. line)
	end
	return built
end
