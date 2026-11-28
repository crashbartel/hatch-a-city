assert(game.PlaceId == 0, "wrong place")
-- M13P2 B51 (from B52's draft, run in the m13_shop lane Studio). Edit-mode recipe for the decor art sets, a clone of
-- the shape of studio/ImportSantaCorner.luau (Santa corner) and studio/ImportWinter.luau (winter kit).
-- M14 P4 DC1 (contract M14_PART4 5a, docs/m14/D3_new_decorations_list.md section 5): the recipe now
--   * reads the pieces from the manifest's `order` (no hard-coded id list), formats "hac-decor-v1/1", "hac-decor-v2/1" (DA1) and "hac-decor-m14b/1" (DA2);
--   * honours, per piece: `scale` (number or {x, y, z}: SpecialMesh.Scale, the pivot offset, Collider, ArtSize and
--     Height follow), `prefix` and `texture`; per object: `prefix`, `texture` (a full rbxasset:// id, or a file name
--     under the prefix) and `light` (true: the part goes to stage1_lights, lit at night like the lamp post's lantern);
--     an object whose `group` is not Base / stage1_lights (e.g. a reused set's "Anim") goes to stage1_lights when it is
--     emissive or `light`, else to Base (placed decor never moves);
--   * builds STAND-INS: after the manifests, every Decor.luau id (ReplicatedStorage.HAC.Shared.Decor) that still has no
--     template in Assets.Decor gets a simple group-coloured stand-in of one cell (a light piece gets a lit part in
--     stage1_lights), attribute StandIn = true. A later import of real art replaces it (same name, destroyed first);
--     opts.standIns = false skips this step.
--
-- LOCAL ONLY: meshes and palettes are read through rbxasset:// from Studio's content folder. COPY STEP: run
-- `python tools/install_content.py` from the project root (it copies every art/export/<set>/**/rbxmesh/*.mesh and the
-- set's PNGs to <Studio content>/HAC/<set>/ by itself: decor_v1, decor_m14_a, decor_m14_b need no entry).
--
-- Builds / replaces ONLY the templates its manifests name, plus missing stand-ins (creates a missing folder, touches
-- nothing else). Idempotent: each one is destroyed and rebuilt.
--   decor_v1: Assets.Decor/flowerbed, hedge, bench, lamp_post; Assets.GardenStall/garden_stall (placed by BuildStreet)
--   DecorManifestM14A (hac-decor-v2/1, DA1): the 11 garden + street pieces (per object a full `meshId`)
--   DecorManifestM14B (hac-decor-m14b/1, DA2): the 10 lights + winter pieces (per object `prefix` + `texture`)
-- BuildWorld({ assets = true }) destroys the whole Assets folder: re-run this recipe after it (like every Import*).
--
--   Model <name>  PrimaryPart Root (invisible; 7 x 0.2 x 7 for decor = BuildWorld's decor Root, 1 x 0.2 x 1
--                 for the stall = Santa corner), WorldPivot = base centre at ground level, front = -Z
--     Base, stage1_lights        child Models holding mesh Parts named "Mesh" (the lit-window convention:
--                                World.registerLights treats stage1_lights parts and Emissive parts as window lights;
--                                placed decor registers through SNOW.landLight: Plots.<plot>.Decor.<id>.stage1_lights)
--     CollisionBox               ONLY on the stall: invisible, CanCollide, deck + counter + back wall volume
--     Collider                   ONLY on decor (B51): invisible, CanCollide / CanQuery / CanTouch true, sized to the
--                                mesh bounds x scale. NOT named CollisionBox on purpose: Grid.artBounds would then measure
--                                it and Grid.fitModel would scale the decor; with no measurable part every drawing path
--                                keeps factor 1 = the authored size.
--     SignFace / VendorSpot      ONLY on the stall
--   Every mesh Part: anchored 1x1x1 at CFrame.new(0, 0, 0) relative to the model origin (vertices carry their own
--   offsets), CanCollide / CanQuery / CanTouch false, SpecialMesh FileMesh (Scale = the piece's scale).
--   Textured parts: SmoothPlastic, TextureId = palette, Color = first palette colour.
--   Emissive parts (lit_warm): Neon, own colour, no texture, no shadow, attribute Emissive = true.
--   Decor templates carry Placeholder = false (PlotService.facePorch turns them half a turn, front to the porch).
--
-- Run (command bar, Edit mode, LOCAL place only), with ImportDecor and the manifests as ModuleScripts in
-- ServerStorage.HAC_Recipes (python tools/sync.py puts every studio/*.luau there):
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportDecor.Source)()(require(R.DecorManifest))                       -- decor_v1 + stand-ins
--   loadstring(R.ImportDecor.Source)()({ require(R.DecorManifest), require(R.DecorManifestM14A), require(R.DecorManifestM14B) })
--   loadstring(R.ImportDecor.Source)()(nil)                                            -- stand-ins only
-- The first argument is one manifest JSON text, a list of them, or nil.

local GROUPS = { "Base", "stage1_lights" }
local DEFAULT_PREFIX = "rbxasset://HAC/decor_v1/"
local FORMATS = { ["hac-decor-v1/1"] = true, ["hac-decor-v2/1"] = true, ["hac-decor-m14b/1"] = true }
-- stand-in colours per Decor group (body, plinth)
local STAND_IN = {
	garden = { Color3.fromRGB(110, 180, 96), Color3.fromRGB(150, 118, 84) },
	street = { Color3.fromRGB(184, 150, 214), Color3.fromRGB(196, 188, 176) },
	lights = { Color3.fromRGB(226, 178, 92), Color3.fromRGB(86, 90, 104) },
	winter = { Color3.fromRGB(176, 220, 240), Color3.fromRGB(240, 246, 252) },
}

return function(manifests: any, opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "ImportDecor: LOCAL place only (game.PlaceId must be 0)")
	opts = opts or {}
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets is missing: refusing")
	local list: { string } = {}
	if type(manifests) == "string" then
		list = { manifests }
	elseif type(manifests) == "table" then
		list = manifests
	else
		assert(manifests == nil, "pass a manifest.json text, a list of them, or nil")
	end
	local built: { string } = {}

	local function v3(t): Vector3
		return Vector3.new(t[1], t[2], t[3])
	end
	local function scaleOf(x: any): Vector3
		if type(x) == "number" then
			return Vector3.new(x, x, x)
		elseif type(x) == "table" and #x == 3 then
			return v3(x)
		end
		return Vector3.new(1, 1, 1)
	end
	local function under(prefix: string, file: string): string
		return if string.find(file, "://", 1, true) then file else prefix .. file
	end

	local function folderOf(name: string): Folder
		local f = assets:FindFirstChild(name)
		if not f then
			f = Instance.new("Folder")
			f.Name = name
			f.Parent = assets
		end
		return f :: Folder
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

	local function hidden(p: Part)
		p.Transparency = 1
		p.CastShadow = false
	end

	local function clearOld(folder: Instance, name: string)
		local old = folder:FindFirstChild(name)
		while old do
			old:Destroy()
			old = folder:FindFirstChild(name)
		end
	end

	-- a decor model's Root (B51: CanQuery as the old decor Root: a tap on the cell picks the decor in Build mode)
	local function newModel(name: string, isDecor: boolean): (Model, Part)
		local m = Instance.new("Model")
		m.Name = name
		local rootSize = if isDecor then Vector3.new(7, 0.2, 7) else Vector3.new(1, 0.2, 1)
		local root = plainPart("Root", rootSize, CFrame.new(0, 0.1, 0))
		hidden(root)
		root.CanCollide = false
		root.CanQuery = isDecor
		root.CanTouch = false
		root.Parent = m
		m.PrimaryPart = root
		return m, root
	end

	local function collider(m: Model, size: Vector3, centre: Vector3)
		local col = plainPart("Collider", size, CFrame.new(centre))
		hidden(col)
		col.CanCollide, col.CanQuery, col.CanTouch = true, true, true
		col.Parent = m
		m:SetAttribute("ArtSize", size)
	end

	---------------------------------------------------------------------------------------------- manifests
	for mi, manifestJson in list do
		assert(type(manifestJson) == "string" and #manifestJson > 0, `manifest {mi}: pass the manifest.json text`)
		local manifest = HttpService:JSONDecode(manifestJson)
		assert(type(manifest) == "table" and type(manifest.pieces) == "table", `manifest {mi}: not a HAC decor manifest`)
		assert(FORMATS[manifest.format], `manifest {mi}: unexpected format {manifest.format}`)
		local mPrefix = opts.prefix or manifest.mesh_id_prefix or DEFAULT_PREFIX
		local mTexture = opts.texture or manifest.texture or (mPrefix .. "hac_decor_palette.png")
		local ids = {}
		if type(manifest.order) == "table" then
			ids = manifest.order
		else
			for k in manifest.pieces do
				table.insert(ids, k)
			end
			table.sort(ids)
		end
		for _, id in ids do
			local b = manifest.pieces[id]
			if not b then
				table.insert(built, `SKIPPED {id}: in order but not in pieces`)
				continue
			end
			local isDecor = b.decorId ~= nil
			local folder = folderOf(b.folder or (if isDecor then "Decor" else "GardenStall"))
			local name = b.template or b.decorId or id
			clearOld(folder, name)
			local m, root = newModel(name, isDecor)
			local sc = scaleOf(b.scale)
			local pPrefix = b.prefix or mPrefix
			local pTexture = if b.texture then under(pPrefix, b.texture) else mTexture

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
				local g = o.group
				if o.light == true then
					g = "stage1_lights"
				elseif g ~= "Base" and g ~= "stage1_lights" then
					g = if o.emissive then "stage1_lights" else "Base"
				end
				local prefix = o.prefix or pPrefix
				local p = plainPart("Mesh", Vector3.new(1, 1, 1), CFrame.new(0, 0, 0))
				p.CanCollide = false -- before CanQuery: CanQuery can only be false on non-colliding parts
				p.CanQuery = false
				p.CanTouch = false
				local c = o.color or { 200, 200, 200 }
				p.Color = Color3.fromRGB(c[1], c[2], c[3])
				local sm = Instance.new("SpecialMesh")
				sm.MeshType = Enum.MeshType.FileMesh
				sm.MeshId = if type(o.meshId) == "string" then o.meshId else under(prefix, o.mesh)
				sm.Scale = sc
				if o.emissive then
					p.Material = Enum.Material.Neon
					p.CastShadow = false
				else
					p.CastShadow = b.castShadow == true
					sm.TextureId = if o.texture then under(prefix, o.texture) else pTexture
				end
				sm.Parent = p
				p.PivotOffset = CFrame.new(v3(o.pivot or { 0, 0, 0 }) * sc)
				p:SetAttribute("Mesh", o.mesh)
				p:SetAttribute("Tris", o.tris)
				p:SetAttribute("Emissive", o.emissive == true)
				p.Parent = groups[g]
				parts += 1
			end
			for _, g in GROUPS do
				if #groups[g]:GetChildren() == 0 then
					groups[g]:Destroy()
				end
			end
			if b.collisionBox then
				local box = plainPart("CollisionBox", v3(b.collisionBox.size) * sc, CFrame.new(v3(b.collisionBox.centre) * sc))
				hidden(box)
				box.CanCollide = true -- stays CanQuery true (a colliding part cannot be CanQuery false)
				box.Parent = m
			end
			local lo, hi = v3(b.bbox[1]) * sc, v3(b.bbox[2]) * sc
			if isDecor then
				-- B51: the old templates' collision and tap target, without a CollisionBox (see the header). M14: the bottom
				-- is clamped to the ground (two reused winter meshes sit slightly below y 0); ArtSize = the manifest's
				-- scaled size when it gives one (artSize / scaledSize), else bbox x scale
				local cLo = Vector3.new(lo.X, math.max(lo.Y, 0), lo.Z)
				collider(m, hi - cLo, (cLo + hi) / 2)
				local art = b.artSize or b.scaledSize
				if type(art) == "table" and #art == 3 then
					m:SetAttribute("ArtSize", v3(art))
				end
			end
			if b.signFace then
				local face = plainPart("SignFace", v3(b.signFace.size), CFrame.new(v3(b.signFace.centre)))
				hidden(face)
				face.CanCollide = false
				face.CanQuery = false
				face.CanTouch = false
				face.Parent = m
			end
			if b.vendorSpot then
				local a = Instance.new("Attachment")
				a.Name = "VendorSpot"
				a.Position = v3(b.vendorSpot.position) - root.Position -- Attachment space = Root's (identity rotation)
				a.Parent = root
			end
			-- B51 (RUN): decor KEEP the Root-centre pivot (y 0.1, the old templates' pivot); the stall gets its base centre
			if not isDecor then
				root.PivotOffset = CFrame.new(0, -0.1, 0)
			end
			m:SetAttribute("Theme", "decor")
			if isDecor then
				m:SetAttribute("Placeholder", false)
				m:SetAttribute("DecorArt", b.decorId)
			end
			m:SetAttribute("LocalOnlyMeshes", true)
			m:SetAttribute("ArtSource", tostring(manifest.set or string.match(pPrefix, "([^/]+)/$") or "decor") .. "/" .. id)
			m:SetAttribute("Tris", b.tris)
			m:SetAttribute("Parts", parts)
			m:SetAttribute("Height", hi.Y)
			m.Parent = folder
			table.insert(built, `{folder.Name}/{name} <- {id}: {parts} mesh parts, {b.tris} tris, h {math.floor(hi.Y * 100 + 0.5) / 100}`)
		end
	end

	---------------------------------------------------------------------------------------------- stand-ins
	if opts.standIns ~= false then
		local okD, Decor = pcall(function()
			return require(hac:WaitForChild("Shared"):WaitForChild("Decor") :: any)
		end)
		assert(okD and type(Decor) == "table", "ImportDecor: ReplicatedStorage.HAC.Shared.Decor is missing")
		local folder = folderOf("Decor")
		local n = 0
		for _, d in Decor.list do
			local old = folder:FindFirstChild(d.id)
			if old and old:GetAttribute("StandIn") ~= true then
				continue -- real art (or BuildWorld's own template, e.g. path): left alone
			end
			clearOld(folder, d.id)
			local col = STAND_IN[d.group] or STAND_IN.garden
			local m = newModel(d.id, true)
			local base = Instance.new("Model")
			base.Name = "Base"
			base.Parent = m
			-- one cell: a 5.6 x 0.4 x 5.6 plinth, a rounded body, a lit globe on light pieces (Placeholder = true: no turn)
			local plinth = plainPart("Plinth", Vector3.new(5.6, 0.4, 5.6), CFrame.new(0, 0.2, 0))
			plinth.Color = col[2]
			plinth.Parent = base
			local h = if d.light then 4.2 else 2.6
			local body = plainPart("Body", Vector3.new(2.4, h, 2.4), CFrame.new(0, 0.4 + h / 2, 0))
			body.Color = col[1]
			body.Parent = base
			local top = plainPart("Top", Vector3.new(3.2, 3.2, 3.2), CFrame.new(0, 0.4 + h, 0))
			top.Shape = Enum.PartType.Ball
			top.Color = col[1]
			top.Parent = base
			local height = 0.4 + h + 1.6
			if d.light then
				local lights = Instance.new("Model")
				lights.Name = "stage1_lights"
				lights.Parent = m
				local glow = plainPart("Glow", Vector3.new(1.6, 1.6, 1.6), CFrame.new(0, 0.4 + h + 1.9, 0))
				glow.Shape = Enum.PartType.Ball
				glow.Material = Enum.Material.Neon
				glow.Color = Color3.fromRGB(255, 170, 74)
				glow.CastShadow = false
				glow.CanCollide, glow.CanQuery, glow.CanTouch = false, false, false
				glow:SetAttribute("Emissive", true)
				glow.Parent = lights
				height += 1.2
			end
			for _, p in m:GetDescendants() do
				if p:IsA("BasePart") and p.Name ~= "Root" and p.Name ~= "Glow" then
					p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
				end
			end
			collider(m, Vector3.new(5.6, height, 5.6), Vector3.new(0, height / 2, 0))
			m:SetAttribute("Theme", "decor")
			m:SetAttribute("Placeholder", true)
			m:SetAttribute("StandIn", true)
			m:SetAttribute("DecorArt", d.id)
			m:SetAttribute("Height", height)
			m.Parent = folder
			n += 1
		end
		table.insert(built, `stand-ins: {n} Decor ids without imported art`)
	end
	for _, line in built do
		print("[ImportDecor] " .. line)
	end
	return built
end
