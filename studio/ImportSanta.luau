assert(game.PlaceId == 0, "wrong place")
-- DRAFT (M11 B01, NOT RUN: no Studio access). Edit-mode recipe that builds ONE model ReplicatedStorage.HAC.Assets.Santa
-- from the manifest written by art/blender/hac_santa_v1.py (mode all): art/export/santa_v1/manifest.json, also generated
-- as docs/m11/drafts/SantaManifest.luau (a ModuleScript returning the JSON text). Pattern: studio/ImportChristmas.luau and
-- the Anim parts of studio/ImportModern.luau. Idempotent: replaces Assets.Santa only, touches nothing else under Assets.
--
-- LOCAL ONLY. COPY STEP (lead, tools/install_content.py, one flat NEW folder):
--   <Studio content>/HAC/santa_v1/  <-  art/export/santa_v1/rbxmesh/*.mesh (9 files) + art/export/santa_v1/hac_santa_palette.png
--
-- Model Santa  (origin = bottom centre of the 8 x 6 footprint, front = -Z; WorldPivot = CFrame.new(0, 0, 0))
--   Root        invisible 8 x 0.2 x 6 PrimaryPart, no collision / query / touch
--   Anim        Folder, one Part per piece (Body, Head, ArmR, ArmL, Sack, Stall, Eggs, Lantern, LanternLit):
--               anchored 1 x 1 x 1 at CFrame.new(0, 0, 0) (the mesh vertices are in model space), CanCollide /
--               CanQuery / CanTouch false, SpecialMesh FileMesh rbxasset://HAC/santa_v1/<mesh>,
--               PivotOffset = CFrame.new(pivot) = the piece's JOINT, so the game poses each piece about its joint
--               from SantaMotionData (docs/m11/B01_santa.md section 5). Attributes AnimPart = Piece = name,
--               PieceParent = parent name ("" = root), Mesh, Tris, Emissive.
--               Textured pieces: SmoothPlastic, TextureId = palette, Color = first palette colour (fallback).
--               LanternLit: lit like the window parts: Neon, colour lit_warm, no texture, no shadow, attributes
--               Emissive = true and StarStage = 1 (World.applyStars warms Anim parts with StarStage 1; warmPart keys
--               off Material == Neon and stores HAC_C0 itself).
--   Attributes  ArtSource "santa_v1", LocalOnlyMeshes true, Tris, Height (Santa incl. hat), MotionData "SantaMotionData"
--
-- Run (command bar, Edit mode, LOCAL place only), with ImportSanta and SantaManifest as ModuleScripts in
-- ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportSanta.Source)()(require(R.SantaManifest))

local DEFAULT_PREFIX = "rbxasset://HAC/santa_v1/"

return function(manifestJson: string, opts: { [string]: any }?): Model
	assert(game.PlaceId == 0, "ImportSanta: LOCAL place only (game.PlaceId must be 0)")
	opts = opts or {}
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets is missing: refusing (restore the place first)")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and manifest.format == "hac-santa-v1/1", "not a HAC santa manifest")
	local prefix = opts.prefix or manifest.mesh_id_prefix or DEFAULT_PREFIX
	local texture = opts.texture or manifest.texture or (prefix .. "hac_santa_palette.png")

	local old = assets:FindFirstChild("Santa")
	while old do
		old:Destroy()
		old = assets:FindFirstChild("Santa")
	end

	local m = Instance.new("Model")
	m.Name = "Santa"
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Anchored = true
	root.Size = Vector3.new(8, 0.2, 6)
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

	for _, name in manifest.order do
		local o = manifest.pieces[name]
		assert(o, `piece {name} missing from the manifest`)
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
		local sm = Instance.new("SpecialMesh")
		sm.MeshType = Enum.MeshType.FileMesh
		sm.MeshId = prefix .. o.mesh
		sm.Scale = Vector3.new(1, 1, 1)
		if o.emissive then
			p.Material = Enum.Material.Neon
			p.CastShadow = false
			p:SetAttribute("StarStage", 1)
		else
			p.Material = Enum.Material.SmoothPlastic
			p.CastShadow = true
			sm.TextureId = texture
		end
		sm.Parent = p
		p.PivotOffset = CFrame.new(o.pivot[1], o.pivot[2], o.pivot[3]) -- part sits at the origin: pivot = the joint
		p:SetAttribute("AnimPart", name)
		p:SetAttribute("Piece", name)
		p:SetAttribute("PieceParent", o.parent or "")
		p:SetAttribute("Mesh", o.mesh)
		p:SetAttribute("Tris", o.tris)
		p:SetAttribute("Emissive", o.emissive == true)
		p.Parent = anim
	end

	m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (bottom centre)
	m:SetAttribute("ArtSource", "santa_v1")
	m:SetAttribute("LocalOnlyMeshes", true)
	m:SetAttribute("Tris", manifest.tris)
	m:SetAttribute("Height", manifest.santaHeight)
	m:SetAttribute("MotionData", "SantaMotionData")
	m.Parent = assets
	print(`[ImportSanta] Assets.Santa: {#manifest.order} pieces + Root, {manifest.tris} tris, Santa {manifest.santaHeight} studs`)
	return m
end
