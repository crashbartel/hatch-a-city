-- Edit-mode recipe: builds the v2 egg art in ReplicatedStorage.HAC.Assets.Eggs/<eggType> from the manifest written by
-- tools/vox_to_rbxmesh.py (art/export/eggs_v2/manifest.json; also generated as studio/EggManifest.luau, a ModuleScript
-- returning the JSON text). Studio cannot read disk, so the manifest text is passed in. LOCAL ONLY: the meshes and
-- the palette texture are read through rbxasset:// from Studio's content folder (see docs/EGG_ART.md):
--   content/HAC/eggs_v2/        <- art/export/eggs_v2/rbxmesh/*.mesh + art/export/eggs_v2/hac_egg_palette_eggs11.png
--   content/HAC/eggs_v2_split/  <- art/export/eggs_v2/rbxmesh_split/*.mesh   (only needed for textured = false)
-- Suburban pass (worker 10): eleven egg types (+ suburban, storybook, seaside). The palette gained a second band of
-- colours (rows 0-63 / 192-255); the first 32 columns and every old egg's UVs are unchanged (the 83 old .mesh files are
-- byte-identical), but because the PNG content changed it has a NEW name, hac_egg_palette_eggs11.png (Studio serves a
-- stale cached file under an old name: docs/THEMES_PASS_RESULTS.md). manifest.texture already names it, so the old
-- `opts.texture` override (hac_egg_palette_themes.png) must NOT be passed any more: the three new eggs would turn grey.
--
-- Builds, per egg type in the manifest (each Eggs/<eggType> is replaced if it exists; Assets.EggArt, Assets.Egg and
-- everything else is left alone):
--   Model <eggType>  PrimaryPart Root (invisible 0.2 cube), pivot = egg bottom centre, front = -Z
--     Snug, Crack, Peek, Ready, ShellTop, ShellBottom, Shard1..3, CrackGlow (Neon), Ring (Neon, starters only)
--   textured (default): each child is ONE anchored 1x1x1 Part + SpecialMesh (MeshId rbxasset://HAC/eggs_v2/<file>,
--     TextureId = the shared palette). textured = false: each child is a Model of coloured parts built from the
--     per-colour fallback meshes (rbxasset://HAC/eggs_v2_split/<file>), same names.
--   All parts sit at CFrame.new(0, 0, 0) relative to the egg pivot (mesh vertices carry their own offsets); every
--   child's pivot is set to the manifest pivot (PivotOffset for a Part, WorldPivot for a Model): ShellTop (0, 1.9, 0),
--   shards their own centre, everything else (0, 0, 0). Only Snug is visible (all other parts Transparency 1).
--
-- Run (command bar, Edit mode), with ImportEggs and EggManifest as ModuleScripts in ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportEggs.Source)()(require(R.EggManifest), { textured = true })
-- NOT RUN by its author (no Studio access): see docs/EGG_ART.md "Unverified".

local ROLES = { "Snug", "Crack", "Peek", "Ready", "ShellTop", "ShellBottom", "Shard1", "Shard2", "Shard3", "CrackGlow", "Ring" }
local DEFAULT_PREFIX = "rbxasset://HAC/eggs_v2/"
local DEFAULT_SPLIT_PREFIX = "rbxasset://HAC/eggs_v2_split/"

return function(manifestJson: string, opts: { textured: boolean }?): { string }
	assert(game.PlaceId == 0, "wrong place")
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local textured = not (opts and opts.textured == false)
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and type(manifest.eggs) == "table", "not a HAC egg v2 manifest")
	assert(manifest.format == "hac-eggs-v2/1", "unexpected manifest format " .. tostring(manifest.format))
	local prefix = manifest.mesh_id_prefix or DEFAULT_PREFIX
	local splitPrefix = manifest.split_mesh_id_prefix or DEFAULT_SPLIT_PREFIX
	-- opts.texture: override (e.g. a renamed copy of the same palette when Studio cached an older file under the old name)
	local texture = (opts and (opts :: any).texture) or manifest.texture or (prefix .. "hac_egg_palette_eggs11.png")
	if string.find(texture, "hac_egg_palette_themes", 1, true) or string.find(texture, "hac_egg_palette.png", 1, true) then
		warn("[ImportEggs] " .. texture .. " has no Suburban-pass colours: suburban / storybook / seaside will be grey")
	end

	local hac = RS:FindFirstChild("HAC")
	assert(hac, "ReplicatedStorage.HAC missing (run BuildWorld first)")
	local assets = hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets missing (run BuildWorld first)")
	local eggsFolder = assets:FindFirstChild("Eggs")
	if not eggsFolder then
		eggsFolder = Instance.new("Folder")
		eggsFolder.Name = "Eggs"
		eggsFolder.Parent = assets
	end

	local built: { string } = {}

	local function v3(t): Vector3
		return Vector3.new(t[1], t[2], t[3])
	end

	local function basePart(name: string): Part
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
		p.Material = Enum.Material.SmoothPlastic
		return p
	end

	local function meshPart(name: string, meshId: string, textureId: string?, color: Color3, neon: boolean, tris: number): Part
		local p = basePart(name)
		p.Color = color
		p.Material = if neon then Enum.Material.Neon else Enum.Material.SmoothPlastic
		p.CastShadow = not neon
		local sm = Instance.new("SpecialMesh")
		sm.MeshType = Enum.MeshType.FileMesh
		sm.MeshId = meshId
		if textureId then
			sm.TextureId = textureId
		end
		sm.Scale = Vector3.new(1, 1, 1)
		sm.Parent = p
		p:SetAttribute("Tris", tris)
		return p
	end

	local function setVisible(inst: Instance, visible: boolean)
		local t = if visible then 0 else 1
		if inst:IsA("BasePart") then
			inst.Transparency = t
		end
		for _, d in inst:GetDescendants() do
			if d:IsA("BasePart") then
				d.Transparency = t
			end
		end
	end

	-- egg types in a stable order
	local eggNames = {}
	for name in manifest.eggs do
		table.insert(eggNames, name)
	end
	table.sort(eggNames)

	for _, eggType in eggNames do
		local egg = manifest.eggs[eggType]
		local old = eggsFolder:FindFirstChild(eggType)
		while old do
			old:Destroy()
			old = eggsFolder:FindFirstChild(eggType)
		end

		local m = Instance.new("Model")
		m.Name = eggType
		local root = basePart("Root")
		root.Size = Vector3.new(0.2, 0.2, 0.2)
		root.CFrame = CFrame.new(0, 0.1, 0)
		root.Transparency = 1
		root.CastShadow = false
		root.Parent = m
		m.PrimaryPart = root

		local parts, missing = 0, {}
		for _, role in ROLES do
			local o = egg.objects[role]
			if not o then
				if role ~= "Ring" then
					table.insert(missing, role)
				end
				continue
			end
			local pivot = CFrame.new(v3(o.pivot))
			local child: Instance
			if textured then
				-- one part per object: colour = its first fallback colour (shows if the texture fails to load)
				local fb = o.fallback[1]
				local c = if fb then Color3.fromRGB(fb.color[1], fb.color[2], fb.color[3]) else Color3.new(1, 1, 1)
				local p = meshPart(role, prefix .. o.mesh, texture, c, o.emissive, o.tris)
				p.PivotOffset = pivot -- part sits at the origin, so its pivot lands on the manifest pivot
				p:SetAttribute("Mesh", o.mesh)
				child = p
				parts += 1
			else
				local cm = Instance.new("Model")
				cm.Name = role
				for _, fb in o.fallback do
					local c = Color3.fromRGB(fb.color[1], fb.color[2], fb.color[3])
					local p = meshPart(fb.material, splitPrefix .. fb.mesh, nil, c, fb.emissive or o.emissive, fb.tris)
					p:SetAttribute("Mesh", fb.mesh)
					p.Parent = cm
					parts += 1
				end
				cm.WorldPivot = pivot
				cm:SetAttribute("Tris", o.tris)
				child = cm
			end
			child:SetAttribute("Emissive", o.emissive)
			setVisible(child, role == "Snug")
			child.Parent = m
		end

		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (bottom centre)
		m:SetAttribute("EggType", eggType)
		m:SetAttribute("Family", egg.family)
		m:SetAttribute("Textured", textured)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("ArtSource", "eggs_v2/" .. eggType)
		m:SetAttribute("Tris", egg.tris)
		m.Parent = eggsFolder
		local line = `Eggs/{eggType}: {parts} mesh parts ({if textured then "textured" else "fallback"}) + Root, {egg.tris} tris`
		if #missing > 0 then
			line ..= " WARNING missing " .. table.concat(missing, ", ")
		end
		table.insert(built, line)
	end

	for _, line in built do
		print("[ImportEggs] " .. line)
	end
	return built
end
