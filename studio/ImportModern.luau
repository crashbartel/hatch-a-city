-- Edit-mode recipe: builds the Modern building set (T6) in ReplicatedStorage.HAC.Assets.Buildings/<id> from the
-- manifest written by art/blender/hac_modern_v1.py (art/export/modern_v1/manifest.json; also generated as
-- studio/ModernManifest.luau, a ModuleScript returning the JSON text). Studio cannot read disk, so the manifest text
-- is passed in. LOCAL ONLY: meshes and the palette texture are read through rbxasset:// from Studio's content folder:
--   content/HAC/modern_v1/  <- art/export/modern_v1/rbxmesh/*.mesh + art/export/modern_v1/hac_modern_palette.png
--
-- Builds/replaces ONLY Buildings/<id> for the eight md_* ids in the manifest (contract docs/THEMES_PASS.md section 3):
--   Model <id>  PrimaryPart Root (invisible 7 x 0.2 x 7, centred y 0.1), WorldPivot = bottom centre, front = -Z
--     CollisionBox  invisible, CanCollide, sized to the building's overall mesh bounds
--     Base, stage1_lights, stage2_extras, stage3_resident   child Models, each holding one mesh Part named "Mesh"
--     Anim (Folder, signature buildings only)               one Part per animated piece, named after the piece
--                                                           (Floor1, RoofPanel2, Section3, Crown, Terrace4, ...),
--                                                           PivotOffset = authored pivot, attribute AnimPart = name
--   Every mesh Part: anchored 1x1x1 at CFrame.new(0, 0, 0) relative to the building origin (the mesh vertices carry
--   their own offsets), CanCollide/CanQuery/CanTouch false, SpecialMesh FileMesh MeshId rbxasset://HAC/modern_v1/<file>.
--   Textured parts: SmoothPlastic, TextureId = palette, Color = the object's first palette colour (shows if the
--   texture fails). Emissive parts (lit windows, aurora, ribbon): Neon, their own colour, NO texture, no shadow;
--   emissive Anim parts carry attribute StarStage = 1 (they are lights; World.applyStars only knows stage1_lights).
--   Model attributes: Theme = "modern", Rarity, Family, Signature (signature buildings), Placeholder = false,
--   LocalOnlyMeshes = true, ArtSource, Tris, Parts.
--
-- Run (command bar, Edit mode), with ImportModern and ModernManifest as ModuleScripts in ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportModern.Source)()(require(R.ModernManifest))
-- Idempotent. NOT RUN by its author (no Studio access): see docs/ART_MODERN.md "Unverified".

local IDS = {
	"md_maple_bungalow", "md_corner_cafe", "md_balcony_row", "md_pocket_park",
	"md_lantern_lofts", "md_skylight_market", "md_aurora_tower", "md_garden_spire",
}
local GROUPS = { "Base", "stage1_lights", "stage2_extras", "stage3_resident" }
local DEFAULT_PREFIX = "rbxasset://HAC/modern_v1/"

return function(manifestJson: string, opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "wrong place")
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and type(manifest.buildings) == "table", "not a HAC modern manifest")
	assert(manifest.format == "hac-modern-v1/1", "unexpected manifest format " .. tostring(manifest.format))
	local prefix = manifest.mesh_id_prefix or DEFAULT_PREFIX
	local texture = manifest.texture or (prefix .. "hac_modern_palette.png")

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
		p:SetAttribute("Emissive", o.emissive)
		return p
	end

	for _, id in IDS do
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

		-- objects in a stable order (Base, stages, then Anim by piece name)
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
					p:SetAttribute("StarStage", o.starStage)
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
		-- drop empty stage models (a building may have no stage2/stage3)
		for _, g in GROUPS do
			if #groups[g]:GetChildren() == 0 then
				groups[g]:Destroy()
			end
		end

		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (bottom centre)
		m:SetAttribute("Theme", "modern")
		m:SetAttribute("Rarity", b.rarity)
		m:SetAttribute("Family", b.family)
		if b.signature then
			m:SetAttribute("Signature", b.signature)
		end
		m:SetAttribute("Placeholder", false)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("ArtSource", "modern_v1/" .. id)
		m:SetAttribute("Tris", b.tris)
		m:SetAttribute("Parts", parts)
		m.Parent = bFolder
		table.insert(built, `Buildings/{id}: {parts} mesh parts ({animCount} Anim) + Root + CollisionBox, {b.tris} tris, {b.rarity}`)
	end

	for _, line in built do
		print("[ImportModern] " .. line)
	end
	return built
end
