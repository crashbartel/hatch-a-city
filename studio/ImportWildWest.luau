-- Edit-mode recipe: builds the eight Wild West buildings in ReplicatedStorage.HAC.Assets.Buildings/<id> from the
-- manifest written by art/blender/hac_wildwest_v1_convert.py (art/export/wildwest_v1/manifest.json; also generated as
-- studio/WildWestManifest.luau, a ModuleScript returning the JSON text). Studio cannot read disk, so the manifest text
-- is passed in. LOCAL ONLY: meshes and the palette texture are read through rbxasset:// from Studio's content folder:
--   content/HAC/wildwest_v1/  <- art/export/wildwest_v1/rbxmesh/*.mesh + art/export/wildwest_v1/hac_wildwest_palette.png
-- (see docs/ART_WILDWEST.md "Install"). Contract: docs/THEMES_PASS.md sections 2-3.
--
-- Builds, per building id (each Buildings/<id> is replaced if it exists; NOTHING else is touched):
--   Model <id>  PrimaryPart Root (invisible 7 x 0.2 x 7), WorldPivot = bottom centre, front = -Z
--     Root, CollisionBox (invisible, CanCollide, sized to the building bounds incl. all add-ons)
--     Model Base / stage1_lights / stage2_extras / stage3_resident, each holding ONE mesh part of the same name
--     Folder Anim (signature buildings only): one mesh part per animated piece, named <PartName>, attribute
--       AnimPart = "<PartName>", PivotOffset = the authored pivot (the part itself sits at the model origin)
--   Every mesh part: anchored 1x1x1 Part, CanCollide/CanQuery/CanTouch false, SpecialMesh FileMesh
--   MeshId = rbxasset://HAC/wildwest_v1/<file>; textured parts: SmoothPlastic + TextureId = palette;
--   emissive parts (lit windows, lanterns, star, sunstone): Neon, Color = their own colour, no texture, no shadow.
--   Model attributes: Theme, Rarity, Family, Signature (signature buildings), Placeholder = false,
--   LocalOnlyMeshes = true, ArtSource, Tris.
--
-- Run (command bar, Edit mode), with ImportWildWest and WildWestManifest as ModuleScripts in ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportWildWest.Source)()(require(R.WildWestManifest))
-- opts (optional): { ids = { "ww_goldwind_mill", ... } } builds only those ids.
-- NOT RUN by its author (no Studio access in this pass): see docs/ART_WILDWEST.md "Unverified".

local IDS = {
	"ww_adobe_casita", "ww_general_store", "ww_pueblo_tower", "ww_soda_parlor",
	"ww_goldwind_mill", "ww_sunset_depot", "ww_starfall_lodge", "ww_sunstone_observatory",
}
local CHILD_ORDER = { "Base", "stage1_lights", "stage2_extras", "stage3_resident" }
local DEFAULT_PREFIX = "rbxasset://HAC/wildwest_v1/"

return function(manifestJson: string, opts: { ids: { string }? }?): { string }
	assert(game.PlaceId == 0, "wrong place")
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and type(manifest.buildings) == "table", "not a HAC Wild West manifest")
	assert(manifest.format == "hac-wildwest-v1/1", "unexpected manifest format " .. tostring(manifest.format))
	local prefix = manifest.mesh_id_prefix or DEFAULT_PREFIX
	local texture = manifest.texture or (prefix .. "hac_wildwest_palette.png")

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

	-- only the eight known ids, optionally narrowed by opts.ids
	local wanted: { [string]: boolean } = {}
	for _, id in IDS do
		wanted[id] = true
	end
	if opts and opts.ids then
		local only = {}
		for _, id in opts.ids do
			assert(wanted[id], "not a Wild West building id: " .. tostring(id))
			only[id] = true
		end
		wanted = only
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

	local built: { string } = {}
	for _, id in IDS do
		if not wanted[id] then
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

		-- stable order: stage models first, then the Anim folder sorted by part name
		local names = {}
		for oname in b.objects do
			table.insert(names, oname)
		end
		table.sort(names)
		local children: { [string]: Instance } = {}
		for _, childName in CHILD_ORDER do
			local cm = Instance.new("Model")
			cm.Name = childName
			children[childName] = cm
		end
		local animFolder: Folder? = nil
		local counts, parts, missing = {}, 0, {}
		for _, oname in names do
			local o = b.objects[oname]
			if o.role == "anim" then
				if not animFolder then
					animFolder = Instance.new("Folder")
					animFolder.Name = "Anim"
				end
				local p = meshPart(o.animPart, o)
				p:SetAttribute("AnimPart", o.animPart)
				p.Parent = animFolder
				counts.Anim = (counts.Anim or 0) + 1
			else
				local cm = children[o.child]
				assert(cm, `{id}: unexpected object {oname} (child {tostring(o.child)})`)
				meshPart(o.child, o).Parent = cm
				counts[o.child] = (counts[o.child] or 0) + 1
			end
			parts += 1
		end
		for _, childName in CHILD_ORDER do
			local cm = children[childName]
			if counts[childName] then
				cm.WorldPivot = CFrame.new(0, 0, 0)
				cm.Parent = m
			elseif childName == "Base" or childName == "stage1_lights" then
				table.insert(missing, childName)
				cm:Destroy()
			else
				cm:Destroy()
			end
		end
		if animFolder then
			animFolder.Parent = m
		end

		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (bottom centre)
		m:SetAttribute("Theme", b.theme or "wildwest")
		m:SetAttribute("Rarity", b.rarity)
		m:SetAttribute("Family", b.family)
		if b.signature then
			m:SetAttribute("Signature", b.signature)
		end
		m:SetAttribute("Placeholder", false)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("ArtSource", "wildwest_v1/" .. id)
		m:SetAttribute("Tris", b.tris)
		m.Parent = bFolder

		local summary = {}
		for _, k in { "Base", "stage1_lights", "stage2_extras", "stage3_resident", "Anim" } do
			if counts[k] then
				table.insert(summary, `{k} {counts[k]}`)
			end
		end
		local line = `Buildings/{id}: {parts} mesh parts ({table.concat(summary, ", ")}) + Root + CollisionBox, {b.tris} tris`
		if #missing > 0 then
			line ..= " WARNING missing " .. table.concat(missing, ", ")
		end
		table.insert(built, line)
	end

	for _, line in built do
		print("[ImportWildWest] " .. line)
	end
	return built
end
