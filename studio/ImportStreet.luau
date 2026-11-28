assert(game.PlaceId == 0, "wrong place")
-- M15 PB ST2 (docs/M15_PART_B_PLAN.md 3.2, docs/m15/ST1_street_set.md): Edit-mode recipe for ST1's street set
-- `street_v1` (manifest format "hac-street-v1/1", studio/StreetManifest.luau = art/export/street_v1/manifest.json copied
-- unchanged). Same shape as studio/ImportDecor.luau. Builds / replaces ONLY ReplicatedStorage.HAC.Assets.Street.<id> for
-- the 14 pieces of the manifest's `order` (creates the Street folder if missing, touches nothing else). Idempotent.
--
-- LOCAL ONLY: meshes and the palette are read through rbxasset://HAC/street_v1/ (the running Studio's content folder;
-- copy art/export/street_v1/rbxmesh/*.mesh and the two PNGs to <Studio content>/HAC/street_v1/ first).
--
--   Model <id>  (no PrimaryPart; WorldPivot = the piece's base point, front = -Z; studio/BuildStreet.luau clones it and
--               calls PivotTo)
--     Base            Model holding the textured mesh Part "Mesh" (SmoothPlastic, TextureId = palette, Color = the
--                     object's first colour, CastShadow = the piece's castShadow)
--     stage1_lights   Model holding the lit mesh Part "Mesh" (Neon, no texture, no shadow, attribute Emissive = true:
--                     World.registerLights gives it the window-light look, soft by day, full + night glow at night).
--                     A piece with a `light` point (lamp, bollard) has this part AT that point (CFrame (0, y, 0)) with
--                     SpecialMesh.Offset = -point, so a PointLight parented to the part sits in the lantern.
--   Every mesh Part: anchored, 1 x 1 x 1, CanCollide / CanQuery / CanTouch false (BuildStreet adds its own colliders).
--   Model attributes: ArtSource "street_v1/<id>", LocalOnlyMeshes, Tris, Parts, Height, ArtSize (bbox size),
--   BBoxMin / BBoxMax (Vector3, relative to the base point), LightPos (Vector3) on lit pieces.
--
-- Run (command bar, Edit, LOCAL place only):
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportStreet.Source)()(require(R.StreetManifest))
-- BuildWorld({ assets = true }) destroys the whole Assets folder: re-run this recipe after it (like every Import*).

return function(manifestJson: string, opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "ImportStreet: LOCAL place only (game.PlaceId must be 0)")
	opts = opts or {}
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text (require(R.StreetManifest))")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets is missing: refusing")
	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and manifest.format == "hac-street-v1/1", "not a hac-street-v1/1 manifest")
	local prefix = opts.prefix or manifest.mesh_id_prefix
	local texture = opts.texture or manifest.texture
	assert(type(prefix) == "string" and type(texture) == "string", "manifest has no mesh_id_prefix / texture")

	local folder = assets:FindFirstChild("Street")
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "Street"
		folder.Parent = assets
	end
	local function v3(t): Vector3
		return Vector3.new(t[1], t[2], t[3])
	end

	local built: { string } = {}
	for _, id in manifest.order do
		local b = manifest.pieces[id]
		assert(b, `{id}: in order but not in pieces`)
		local old = folder:FindFirstChild(id)
		while old do
			old:Destroy()
			old = folder:FindFirstChild(id)
		end
		local m = Instance.new("Model")
		m.Name = id
		local groups: { [string]: Model } = {}
		for _, g in { "Base", "stage1_lights" } do
			local gm = Instance.new("Model")
			gm.Name = g
			gm.Parent = m
			groups[g] = gm
		end
		local lightPos = if type(b.light) == "table" then v3(b.light.position) else nil
		local names = {}
		for oname in b.objects do
			table.insert(names, oname)
		end
		table.sort(names)
		local parts = 0
		for _, oname in names do
			local o = b.objects[oname]
			local lit = o.emissive == true or o.group == "stage1_lights"
			local at = if lit and lightPos then lightPos else Vector3.zero
			local p = Instance.new("Part")
			p.Name = "Mesh"
			p.Anchored = true
			p.Size = Vector3.new(1, 1, 1)
			p.CFrame = CFrame.new(at)
			p.TopSurface = Enum.SurfaceType.Smooth
			p.BottomSurface = Enum.SurfaceType.Smooth
			p.CanCollide = false -- before CanQuery: CanQuery can only be false on non-colliding parts
			p.CanQuery = false
			p.CanTouch = false
			local c = o.color or { 200, 200, 200 }
			p.Color = Color3.fromRGB(c[1], c[2], c[3])
			local sm = Instance.new("SpecialMesh")
			sm.MeshType = Enum.MeshType.FileMesh
			sm.MeshId = prefix .. o.mesh
			sm.Offset = -at
			if lit then
				p.Material = Enum.Material.Neon
				p.CastShadow = false
			else
				p.Material = Enum.Material.SmoothPlastic
				p.CastShadow = b.castShadow == true
				sm.TextureId = texture
			end
			sm.Parent = p
			p:SetAttribute("Mesh", o.mesh)
			p:SetAttribute("Tris", o.tris)
			p:SetAttribute("Emissive", lit)
			p.Parent = groups[if lit then "stage1_lights" else "Base"]
			parts += 1
		end
		for _, g in groups do
			if #g:GetChildren() == 0 then
				g:Destroy()
			end
		end
		local lo, hi = v3(b.bbox[1]), v3(b.bbox[2])
		m:SetAttribute("ArtSource", "street_v1/" .. id)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("Tris", b.tris)
		m:SetAttribute("Parts", parts)
		m:SetAttribute("Height", hi.Y)
		m:SetAttribute("ArtSize", hi - lo)
		m:SetAttribute("BBoxMin", lo)
		m:SetAttribute("BBoxMax", hi)
		if lightPos then
			m:SetAttribute("LightPos", lightPos)
		end
		m.WorldPivot = CFrame.new()
		m.Parent = folder
		table.insert(built, `Street/{id}: {parts} mesh parts, {b.tris} tris, h {math.floor(hi.Y * 100 + 0.5) / 100}`)
	end
	for _, line in built do
		print("[ImportStreet] " .. line)
	end
	return built
end
