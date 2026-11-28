assert(game.PlaceId == 0, "wrong place")
-- M14 Part 5 (CM1, docs/M14_PART5_CONTRACT.md section 5 "Art" / "Code"): Edit-mode recipe that builds
-- ReplicatedStorage.HAC.Assets.Characters.<id> from a `hac-characters/1` manifest (the v1 shopkeepers manifest with the
-- block `characters` instead of `vendors`). One call per set:
--   shopkeepers_v2 (ids standard, premium), gardener_v1 (id garden), santa_v2 (id santa, `"extends": "santa_v1"`: its
--   `order` lists all of Santa's pieces but `pieces` only the NEW one; only pieces present are built, and the game adds
--   them to its v1 Santa).
-- The plan (which pieces, parents, transparency, gameHeight) is ReplicatedStorage.HAC.Shared.CharacterPose.importPlan
-- (pure, tested by CharacterPlanSpec); this recipe only builds instances from it.
-- Idempotent: replaces only the ids of this manifest under Assets.Characters (creates the folder when missing); the v1
-- assets (Assets.Shopkeepers, Assets.Santa, Assets.SantaCorner) are never touched. LOCAL place only.
--
-- COPY STEP first (tools/install_content.py picks every art/export/<set> folder up by itself):
--   <Studio content>/HAC/<set>/  <-  art/export/<set>/rbxmesh/*.mesh + the set's palette png
--
-- Model Characters.<id>  (origin = ground between the feet, front = -Z; WorldPivot = CFrame.new(0, 0, 0))
--   Root   invisible footprint PrimaryPart (the character's `size` x / z, else 2 x 2), no collision / query / touch
--   Anim   Folder, one Part per piece: anchored 1 x 1 x 1 at the origin (vertices in MODEL space), CanCollide / CanQuery /
--          CanTouch false, Transparency = the piece's `transparency` (the premium Dome: 0.7), SpecialMesh FileMesh
--          <prefix><mesh>, TextureId = the palette (an emissive piece: Neon, no texture, StarStage 1), PivotOffset =
--          CFrame.new(pivot); attributes AnimPart = Piece = name, PieceParent ("" = none: the piece stands in the model
--          frame, e.g. the gardener's pot), Mesh, Tris, Emissive, Scaled (`"scaled": true`).
--   Attributes ArtSource (manifest set), Character = id, Label, LocalOnlyMeshes true, Tris, Height, GameHeight (the
--          manifest's `gameHeight`: the height the game shows her; none = 6.7), Extends ("" or "santa_v1").
--
-- Run (command bar, Edit mode, LOCAL place only), with ImportCharacters and the three manifest modules as ModuleScripts
-- in ServerStorage.HAC_Recipes (studio/*.luau, synced):
--   local R = game.ServerStorage.HAC_Recipes
--   local imp = loadstring(R.ImportCharacters.Source)()
--   imp(require(R.ShopkeepersV2Manifest)); imp(require(R.GardenerManifest)); imp(require(R.SantaV2Manifest))
-- M15 PB SK1 (v3 vendors, docs/m15/SK1_stall_refit_clearance.md "Phase 2"): their own folder, Assets.CharactersV3,
-- plus the attribute Top (the manifest's `top`, the bun): needs content set vendors_v3
--   imp(require(R.VendorsV3Manifest), { folder = "CharactersV3" })
-- M15 PB SK2: the three seller sets the same way (content sets vendors_v3_premium / _garden / _santa first):
--   imp(require(R.VendorsV3ManifestPremium), { folder = "CharactersV3" })   -- Dome: Transparency 0.7, no shadow; Hat
--                                                                            -- under Head (PieceParent "Head")
--   imp(require(R.VendorsV3ManifestGarden), { folder = "CharactersV3" })    -- Can under ForeR; Flower, Drops Scaled
--   imp(require(R.VendorsV3ManifestSanta), { folder = "CharactersV3" })     -- Gift Scaled; Lamp Emissive (Neon,
--                                                                            -- StarStage 1: World.registerLights)
-- Nothing in this recipe is seller-specific: transparency, scaled, emissive and any parent come from importPlan.

return function(manifestJson: string, opts: { [string]: any }?): Folder
	assert(game.PlaceId == 0, "ImportCharacters: LOCAL place only (game.PlaceId must be 0)")
	opts = opts or {}
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets is missing: refusing (restore the place first)")
	local poseMod = hac:FindFirstChild("Shared") and hac.Shared:FindFirstChild("CharacterPose")
	assert(poseMod, "ReplicatedStorage.HAC.Shared.CharacterPose is missing: sync first")
	local Pose = loadstring(poseMod.Source, "CharacterPose")() -- the synced source, never a stale require cache

	local manifest = HttpService:JSONDecode(manifestJson)
	local plan = Pose.importPlan(manifest)
	assert(#plan.errors == 0, "ImportCharacters: " .. table.concat(plan.errors, "; "))
	local prefix = opts.prefix or plan.prefix
	local texture = opts.texture or plan.texture

	-- M15 PB SK1: opts.folder (default "Characters"): the v3 vendors go to Assets.CharactersV3 so the v2 figures in
	-- Assets.Characters stay as the fallback (Vendors.luau / CharacterPlan.choose)
	local folderName = opts.folder or "Characters"
	local folder = assets:FindFirstChild(folderName)
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = folderName
		folder.Parent = assets
	end

	local report = {}
	for _, c in plan.chars do
		local old = folder:FindFirstChild(c.id)
		while old do
			old:Destroy()
			old = folder:FindFirstChild(c.id)
		end
		local m = Instance.new("Model")
		m.Name = c.id
		local root = Instance.new("Part")
		root.Name = "Root"
		root.Anchored = true
		root.Size = Vector3.new(math.max(1, math.ceil(c.size[1])), 0.2, math.max(1, math.ceil(c.size[3])))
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

		local tris = 0
		for _, name in c.order do
			local o = c.pieces[name]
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
			p.Transparency = o.transparency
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
				p.CastShadow = o.transparency < 0.5
				if texture then
					sm.TextureId = texture
				end
			end
			sm.Parent = p
			p.PivotOffset = CFrame.new(o.pivot[1], o.pivot[2], o.pivot[3]) -- part sits at the origin: pivot = the joint
			p:SetAttribute("AnimPart", name)
			p:SetAttribute("Piece", name)
			p:SetAttribute("PieceParent", o.parent)
			p:SetAttribute("Mesh", o.mesh)
			p:SetAttribute("Tris", o.tris)
			p:SetAttribute("Emissive", o.emissive)
			p:SetAttribute("Scaled", o.scaled)
			p.Parent = anim
			tris += o.tris
		end

		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (between the feet)
		m:SetAttribute("ArtSource", plan.set)
		m:SetAttribute("Character", c.id)
		m:SetAttribute("Label", c.label)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("Tris", c.tris or tris)
		if c.height then
			m:SetAttribute("Height", c.height)
		end
		if c.gameHeight then
			m:SetAttribute("GameHeight", c.gameHeight)
		end
		-- M15 PB SK1: the manifest's `top` (the real model top, e.g. the v3 bun 7.19 above a 6.70 head): the shrug icon
		-- and the prompt chip go above it. `height` stays the head top the game scales by; never the bounding box.
		local raw = type(manifest.characters) == "table" and manifest.characters[c.id]
		local top = type(raw) == "table" and tonumber(raw.top)
		if top then
			m:SetAttribute("Top", top)
		end
		-- M15 PB SK1 (round 2): the idle's `busy` windows (manifest clips.idle.busy) as one NumberRange (their hull)
		local idle = type(raw) == "table" and type(raw.clips) == "table" and raw.clips.idle
		local lo, hi = math.huge, -math.huge
		for _, w in (type(idle) == "table" and type(idle.busy) == "table" and idle.busy) or {} do
			if type(w) == "table" and tonumber(w.t0) and tonumber(w.t1) then
				lo, hi = math.min(lo, tonumber(w.t0)), math.max(hi, tonumber(w.t1))
			end
		end
		if hi > lo then
			m:SetAttribute("IdleBusy", NumberRange.new(lo, hi))
		end
		m:SetAttribute("Extends", c.extends)
		m.Parent = folder
		table.insert(report, `{c.id} {#c.order} pieces {c.tris or tris} tris`)
	end
	print(`[ImportCharacters] {plan.set}: Assets.{folderName} <- ` .. table.concat(report, "; "))
	return folder
end
