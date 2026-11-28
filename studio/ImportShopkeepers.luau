assert(game.PlaceId == 0, "wrong place")
-- DRAFT (M12 B35, NOT RUN: no Studio access). Copy of studio/ImportSanta.luau for the two Egg Shop vendors. Edit-mode
-- recipe that builds ReplicatedStorage.HAC.Assets.Shopkeepers.<vendor> (vendor = "standard" / "premium", the
-- Tuning.SHOP[key].vendor values) from the manifest written by art/blender/hac_shopkeepers_v1.py (mode all):
-- art/export/shopkeepers_v1/manifest.json, also generated as docs/m12/drafts/ShopkeepersManifest.luau.
-- Idempotent: replaces Assets.Shopkeepers only, touches nothing else under Assets.
--
-- LOCAL ONLY. COPY STEP (lead, tools/install_content.py, picks the folder up by itself):
--   <Studio content>/HAC/shopkeepers_v1/  <-  art/export/shopkeepers_v1/rbxmesh/*.mesh (8 files) + hac_shopkeepers_palette.png
--
-- Model Shopkeepers.<vendor>  (origin = ground between the feet, front = -Z; WorldPivot = CFrame.new(0, 0, 0))
--   Root        invisible footprint PrimaryPart (manifest size x / z), no collision / query / touch
--   Anim        Folder, one Part per piece (Body, Head, ArmR, ArmL): anchored 1 x 1 x 1 at CFrame.new(0, 0, 0) (mesh
--               vertices are in model space), CanCollide / CanQuery / CanTouch false, SpecialMesh FileMesh, TextureId =
--               palette, PivotOffset = CFrame.new(pivot) = the joint; attributes AnimPart = Piece = name,
--               PieceParent, Mesh, Tris (the SantaMotionData pose recipe works unchanged on ShopkeepersMotionData[vendor]).
--   Attributes  ArtSource "shopkeepers_v1", Vendor, Label ("Standard Eggs" / "Premium Eggs"), LocalOnlyMeshes true,
--               Tris, Height, MotionData "ShopkeepersMotionData"
--
-- Run (command bar, Edit mode, LOCAL place only), with ImportShopkeepers and ShopkeepersManifest as ModuleScripts in
-- ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportShopkeepers.Source)()(require(R.ShopkeepersManifest))

local DEFAULT_PREFIX = "rbxasset://HAC/shopkeepers_v1/"
local VENDORS = { "standard", "premium" }

return function(manifestJson: string, opts: { [string]: any }?): Folder
	assert(game.PlaceId == 0, "ImportShopkeepers: LOCAL place only (game.PlaceId must be 0)")
	opts = opts or {}
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets is missing: refusing (restore the place first)")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and manifest.format == "hac-shopkeepers-v1/1", "not a HAC shopkeepers manifest")
	local prefix = opts.prefix or manifest.mesh_id_prefix or DEFAULT_PREFIX
	local texture = opts.texture or manifest.texture or (prefix .. "hac_shopkeepers_palette.png")

	local old = assets:FindFirstChild("Shopkeepers")
	while old do
		old:Destroy()
		old = assets:FindFirstChild("Shopkeepers")
	end
	local folder = Instance.new("Folder")
	folder.Name = "Shopkeepers"

	for _, vendor in VENDORS do
		local v = manifest.vendors[vendor]
		assert(v, `vendor {vendor} missing from the manifest`)
		local m = Instance.new("Model")
		m.Name = vendor
		local root = Instance.new("Part")
		root.Name = "Root"
		root.Anchored = true
		root.Size = Vector3.new(math.ceil(v.size[1]), 0.2, math.ceil(v.size[3]))
		root.CFrame = CFrame.new(0, 0.1, 0)
		root.Transparency = 1
		root.CanCollide = false
		root.CanQuery = false
		root.CanTouch = false
		root.CastShadow = false
		root.Parent = m
		m.PrimaryPart = root
		local anim = Instance.new("Folder")
		anim.Name = "Anim"
		anim.Parent = m

		for _, name in v.order do
			local o = v.pieces[name]
			assert(o, `piece {vendor}.{name} missing from the manifest`)
			local p = Instance.new("Part")
			p.Name = name
			p.Anchored = true
			p.Size = Vector3.new(1, 1, 1)
			p.CFrame = CFrame.new(0, 0, 0)
			p.TopSurface = Enum.SurfaceType.Smooth
			p.BottomSurface = Enum.SurfaceType.Smooth
			p.CanCollide = false -- before CanQuery: CanQuery can only be false on non-colliding parts
			p.CanQuery = false
			p.CanTouch = false
			p.Color = Color3.fromRGB(o.color[1], o.color[2], o.color[3])
			p.Material = Enum.Material.SmoothPlastic
			p.CastShadow = true
			local sm = Instance.new("SpecialMesh")
			sm.MeshType = Enum.MeshType.FileMesh
			sm.MeshId = prefix .. o.mesh
			sm.TextureId = texture
			sm.Scale = Vector3.new(1, 1, 1)
			sm.Parent = p
			p.PivotOffset = CFrame.new(o.pivot[1], o.pivot[2], o.pivot[3]) -- part sits at the origin: pivot = the joint
			p:SetAttribute("AnimPart", name)
			p:SetAttribute("Piece", name)
			p:SetAttribute("PieceParent", o.parent or "")
			p:SetAttribute("Mesh", o.mesh)
			p:SetAttribute("Tris", o.tris)
			p.Parent = anim
		end

		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (between the feet)
		m:SetAttribute("ArtSource", "shopkeepers_v1")
		m:SetAttribute("Vendor", vendor)
		m:SetAttribute("Label", v.label)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("Tris", v.tris)
		m:SetAttribute("Height", v.height)
		m:SetAttribute("MotionData", "ShopkeepersMotionData")
		m.Parent = folder
	end

	folder.Parent = assets
	print(`[ImportShopkeepers] Assets.Shopkeepers: standard {manifest.vendors.standard.tris} + premium {manifest.vendors.premium.tris} tris`)
	return folder
end
