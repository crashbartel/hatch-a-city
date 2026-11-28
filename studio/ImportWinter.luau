assert(game.PlaceId == 0, "wrong place")
-- DRAFT (M11 B08, never compiled or run: the author has no Studio). Edit-mode recipe, LOCAL place only.
-- Builds the winter landscape kit (art/blender/hac_winter_v1.py, set winter_v1) as template Models under
-- ReplicatedStorage.HAC.Assets.Winter/<id>, from the manifest written by the generator (mode all):
-- art/export/winter_v1/manifest.json, also generated as docs/m11/drafts/WinterManifest.luau (a ModuleScript returning the
-- JSON text; move it to studio/WinterManifest.luau when approved). Touches NOTHING else: no Workspace, no Lighting, no
-- other Assets folder; studio/BuildLandscape.luau places clones of these templates (docs/m11/drafts/B08_landscape_swap.md).
-- Idempotent: each Winter/<id> is destroyed and rebuilt; ids not in the manifest are left alone.
--
-- LOCAL ONLY: meshes and the palette are read through rbxasset:// from Studio's content folder. COPY STEP (lead only,
-- NEW set name, one flat folder):
--   <Studio content>/HAC/winter_v1/  <-  art/export/winter_v1/rbxmesh/*.mesh             (24 files)
--                                        art/export/winter_v1/hac_winter_palette.png
--                                        art/export/winter_v1/hac_winter_palette_thaw.png (optional: snow switched off)
--
-- Per piece: Model <id>, WorldPivot = base centre at ground level (Y 0), front = -Z.
--   Base / stage1_lights    child Models (the set convention), each holding ONE Part "Mesh":
--     Part.Size = the object's mesh bounds and Part.CFrame = their centre, so the Part's bounds ARE the visible bounds
--     (frustum culling, streaming and BuildLandscape's keep-clear self-check measure Part bounds); the SpecialMesh
--     (FileMesh, Scale 1) is pulled back to the origin with Offset = -centre. CanCollide / CanQuery / CanTouch false.
--     Textured: SmoothPlastic, TextureId = palette, Color = first palette colour (shows if the texture fails).
--     Emissive (stage1_lights, `lit_warm`): Neon, own colour, no texture, no shadow (World.luau's warmPart can drive it).
--   Collider (walkable hills only)   invisible Ball Parts: the sphere caps the hill mesh is built on (CanCollide +
--     CanQuery, so the Humanoid walks on them and Poppercam pulls the camera in front of them).
--   SignFace (gate only)   invisible Part on the flat sign panel for the street-name SurfaceGuis (faces Left / Right).
--   Attributes: Kit = "winter_v1", LandscapeGroup, Tris, Parts, Size (Vector3), Walkable, LocalOnlyMeshes = true.
--
-- Run (command bar, Edit mode), with ImportWinter and WinterManifest as ModuleScripts in ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportWinter.Source)()(require(R.WinterManifest))
--   -- options: { texture = "rbxasset://HAC/winter_v1/hac_winter_palette_thaw.png", only = { "wn_gate" } }

return function(manifestJson: string, opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "ImportWinter: LOCAL place only (game.PlaceId must be 0)")
	opts = opts or {}
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets is missing: refusing (restore the place first)")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and type(manifest.pieces) == "table", "not a HAC winter manifest")
	assert(manifest.format == "hac-winter-v1/1", "unexpected manifest format " .. tostring(manifest.format))
	local prefix = opts.prefix or manifest.mesh_id_prefix
	local texture = opts.texture or manifest.texture
	local only: { [string]: boolean }? = nil
	if opts.only then
		local set: { [string]: boolean } = {}
		for _, id in opts.only do
			set[id] = true
		end
		only = set
	end

	local folder = assets:FindFirstChild("Winter")
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "Winter"
		folder.Parent = assets
	end

	local function v3(t): Vector3
		return Vector3.new(t[1], t[2], t[3])
	end

	local function plain(name: string, size: Vector3, cf: CFrame): Part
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

	local function meshPart(o, castShadow: boolean): Part
		local lo, hi = v3(o.bbox[1]), v3(o.bbox[2])
		local size = Vector3.new(math.max(hi.X - lo.X, 0.05), math.max(hi.Y - lo.Y, 0.05), math.max(hi.Z - lo.Z, 0.05))
		local centre = (lo + hi) / 2
		local p = plain("Mesh", size, CFrame.new(centre))
		p.CanCollide = false -- before CanQuery: CanQuery can only be false on non-colliding parts
		p.CanQuery = false
		p.CanTouch = false
		p.Color = Color3.fromRGB(o.color[1], o.color[2], o.color[3])
		local sm = Instance.new("SpecialMesh")
		sm.MeshType = Enum.MeshType.FileMesh
		sm.MeshId = prefix .. o.mesh
		sm.Scale = Vector3.one
		sm.Offset = -centre
		if o.emissive then
			p.Material = Enum.Material.Neon
			p.CastShadow = false
		else
			p.Material = Enum.Material.SmoothPlastic
			p.CastShadow = castShadow
			sm.TextureId = texture
		end
		sm.Parent = p
		p:SetAttribute("Mesh", o.mesh)
		p:SetAttribute("Tris", o.tris)
		p:SetAttribute("Emissive", o.emissive == true)
		return p
	end

	local built: { string } = {}
	for _, id in manifest.order do
		if only and not only[id] then
			continue
		end
		local b = manifest.pieces[id]
		if not b then
			table.insert(built, `SKIPPED Winter/{id}: not in manifest`)
			continue
		end
		local old = folder:FindFirstChild(id)
		while old do
			old:Destroy()
			old = folder:FindFirstChild(id)
		end

		local m = Instance.new("Model")
		m.Name = id
		local groups: { [string]: Model } = {}
		local names = {}
		for oname in b.objects do
			table.insert(names, oname)
		end
		table.sort(names)
		local parts = 0
		for _, oname in names do
			local o = b.objects[oname]
			assert(o.group == "Base" or o.group == "stage1_lights", `unexpected group {o.group} for {oname}`)
			local g = groups[o.group]
			if not g then
				g = Instance.new("Model")
				g.Name = o.group
				g.Parent = m
				groups[o.group] = g
			end
			meshPart(o, b.castShadow == true).Parent = g
			parts += 1
		end
		for i, c in b.colliders or {} do
			local ball = plain("Collider", Vector3.one * c.diameter, CFrame.new(v3(c.centre)))
			ball.Shape = Enum.PartType.Ball
			ball.Transparency = 1
			ball.CanCollide = true
			ball.CanQuery = true
			ball.CanTouch = false
			ball.CastShadow = false
			ball:SetAttribute("Cap", i)
			ball.Parent = m
		end
		if b.signFace then
			local f = plain("SignFace", v3(b.signFace.size), CFrame.new(v3(b.signFace.centre)))
			f.Transparency = 1
			f.CanCollide = false
			f.CanQuery = false
			f.CanTouch = false
			f.CastShadow = false
			f.Parent = m
		end

		m.WorldPivot = CFrame.new(0, 0, 0)
		local lo, hi = v3(b.bbox[1]), v3(b.bbox[2])
		m:SetAttribute("Kit", "winter_v1")
		m:SetAttribute("LandscapeGroup", b.landscapeGroup)
		m:SetAttribute("Tris", b.tris)
		m:SetAttribute("Parts", parts)
		m:SetAttribute("Size", hi - lo)
		m:SetAttribute("Walkable", b.walkable == true)
		m:SetAttribute("LocalOnlyMeshes", true)
		m.Parent = folder
		table.insert(built, `Winter/{id}: {parts} mesh parts, {#(b.colliders or {})} colliders, {b.tris} tris, top {hi.Y}`)
	end

	for _, line in built do
		print("[ImportWinter] " .. line)
	end
	return built
end
