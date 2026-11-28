assert(game.PlaceId == 0, "wrong place")
-- M13P3 B63 draft, reviewed and run by B61 in lane m13_void (B61 added the Centre / Top attributes on every mesh part,
-- read by src/client/HatchTierVoid.luau). M13P3 B72: manifest-driven (set void_v1 now, void_v2 when its manifests
-- arrive), and it now also writes what the catalogue needs: Assets.Buildings/<id> (the placed / miniature model) and
-- Assets.Eggs.void (the nest / shop egg). Same shape as studio/ImportDecor.luau (holders, palette texture, Neon lights),
-- studio/ImportModern.luau (named Anim pieces) and studio/ImportIndustrial.luau (ordinary building templates).
--
-- LOCAL ONLY: meshes and the palette are read through rbxasset:// from Studio's content folder. COPY STEP (lead only;
-- tools/install_content.py walks art/export/<set>/, skips obj / fbx, copies *.mesh + *.png into HAC/<set>/):
--   <Studio content>/HAC/void_v1/  <-  art/export/void_v1/rbxmesh/*.mesh (11 files) + hac_void_palette.png
--   <Studio content>/HAC/void_v2/  <-  art/export/void_v2/rbxmesh/*.mesh + both void_v2 palette PNGs (round 2)
--
-- Manifests (formats "hac-void-v1/1" and "hac-void-v2/1", the same shape; one or several per call): every entry of
-- manifest.assets is built, in manifest.order. Per entry (key = its id):
--   folder "Void" (default)   -> Assets.Void/<template>, replaced. Holds:
--     a REVEAL model (objects in group "Anim"): Root (invisible 7 x 0.2 x 7 PrimaryPart, pivot = ground centre, front -Z),
--       Anim/<six pieces> (one mesh Part each, ALL SHARING THE MODEL ORIGIN), stage1_lights. A piece's Part is named by
--       its buildIndex 1..6 = foundation, walls, roof, trim, chimney, signature (HatchTierVoid's names, the last one
--       drops in last); the manifest's own piece name is kept as attribute AnimPart. Exactly six, indices 1..6.
--     the egg shell (group "Shell": `lid` with PivotOffset = hinge, `shell`) and the closed egg (`egg_void`).
--   folder "Buildings"        -> Assets.Buildings/<template> (= the catalogue id), replaced: an ordinary building in the
--       ImportIndustrial shape (Root, CollisionBox from bbox, Base / stage1_lights / stage2_extras / stage3_resident
--       child Models with one "Mesh" Part each). Theme / Rarity / Family / Signature come from the catalogue
--       (ReplicatedStorage.HAC.Shared.Buildings), so sync the code first.
--   v1 only: `void_stargazer_cottage_full` (folder Void, kept as before) is ALSO copied to Buildings/void_stargazer_cottage.
-- Then, when Void/void_egg_shell and Void/egg_void exist: Assets.Eggs.void (v2 egg shape, like Assets.Eggs.christmas):
--   Root, Snug / Crack / Peek / Ready = the closed egg (Snug shown), ShellTop = lid (hinge pivot), ShellBottom = shell.
--
-- Every mesh Part: anchored 1 x 1 x 1 at CFrame.new(0, 0, 0) relative to the model origin (the vertices carry their own
-- offsets), CanCollide / CanQuery / CanTouch false, SpecialMesh FileMesh (local meshes cannot become MeshParts without
-- an upload). Textured: SmoothPlastic + TextureId = palette, Color = first colour. Emissive: Neon, no texture, no shadow.
--
-- Run (command bar, Edit mode, LOCAL place only), ImportVoid + VoidManifest as ModuleScripts in ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportVoid.Source)()(require(R.VoidManifest))
--   -- round 2 (void_v2): loadstring(R.ImportVoid.Source)()({ require(R.VoidManifest), require(R.VoidManifestV2Legendary),
--   --   require(R.VoidManifestV2High) })
-- Idempotent. BuildWorld({ assets = true }) destroys Assets: re-run this after it (like every Import*).

local PIECES = { "foundation", "walls", "roof", "trim", "chimney", "signature" }
local FORMATS = { ["hac-void-v1/1"] = "void_v1", ["hac-void-v2/1"] = "void_v2" }
local V1_PLACED = { void_stargazer_cottage_full = "void_stargazer_cottage" }
local GROUPS = { "Base", "stage1_lights", "stage2_extras", "stage3_resident" }

return function(manifests: any, opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "ImportVoid: LOCAL place only (game.PlaceId must be 0)")
	opts = opts or {}
	local list = if type(manifests) == "string" then { manifests } else manifests
	assert(type(list) == "table" and #list > 0, "pass the manifest.json text (or a list of them)")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets is missing: refusing")
	local bFolder = assets:FindFirstChild("Buildings")
	assert(bFolder, "ReplicatedStorage.HAC.Assets.Buildings is missing: refusing")
	local catalog = require(hac:WaitForChild("Shared"):WaitForChild("Buildings") :: any)
	local built: { string } = {}

	local folder = assets:FindFirstChild("Void")
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "Void"
		folder.Parent = assets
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

	local function hidden(p: Part)
		p.Transparency = 1
		p.CastShadow = false
	end

	local function replace(parent: Instance, name: string)
		local old = parent:FindFirstChild(name)
		while old do
			old:Destroy()
			old = parent:FindFirstChild(name)
		end
	end

	-- the catalogue fields of a building template (Theme, Rarity, Family, Signature, BuildingId)
	local function tagBuilding(m: Model, id: string)
		local b = catalog.byId[id]
		assert(b and b.theme == "void", `{id} is not a void building in the catalogue (sync the code first)`)
		m:SetAttribute("Theme", "void")
		m:SetAttribute("Rarity", b.rarity)
		m:SetAttribute("Family", b.family)
		m:SetAttribute("BuildingId", id)
		if b.signature then
			m:SetAttribute("Signature", b.signature)
		end
	end

	for _, json in list do
		assert(type(json) == "string" and #json > 0, "a manifest is not JSON text")
		local manifest = HttpService:JSONDecode(json)
		assert(type(manifest) == "table" and type(manifest.assets) == "table", "not a HAC void manifest")
		local set = FORMATS[manifest.format]
		assert(set, "unexpected manifest format " .. tostring(manifest.format))
		local prefix = opts.prefix or manifest.mesh_id_prefix or ("rbxasset://HAC/" .. set .. "/")
		local texture = opts.texture or manifest.texture or (prefix .. "hac_void_palette.png")

		local function meshPart(name: string, o, castShadow: boolean): Part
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
				p.CastShadow = castShadow
				sm.TextureId = o.texture or texture -- void_v2: one palette per script, named per object if they differ
			end
			sm.Parent = p
			p.PivotOffset = CFrame.new(v3(o.pivot))
			p:SetAttribute("Mesh", o.mesh)
			p:SetAttribute("Tris", o.tris)
			p:SetAttribute("Emissive", o.emissive == true)
			if o.bbox then -- M13P3 B61: the mesh's own centre and top (native, from the origin): HatchTierVoid pops a piece
				-- about its centre and puts the stitch sparkle on its top (a holder part at the origin says neither)
				local lo, hi = v3(o.bbox[1]), v3(o.bbox[2])
				p:SetAttribute("Centre", (lo + hi) / 2)
				p:SetAttribute("Top", hi.Y)
			end
			return p
		end

		local order = manifest.order
		if type(order) ~= "table" then
			order = {}
			for id in manifest.assets do
				table.insert(order, id)
			end
			table.sort(order)
		end
		for _, id in order do
			local b = manifest.assets[id]
			if not b then
				table.insert(built, `SKIPPED {id}: not in manifest`)
				continue
			end
			local name = b.template or id
			local toBuildings = b.folder == "Buildings"
			local parent = if toBuildings then bFolder else folder
			replace(parent, name)
			local m = Instance.new("Model")
			m.Name = name
			local isEgg = string.find(name, "egg", 1, true) ~= nil
			local root = plainPart("Root", if isEgg then Vector3.new(0.2, 0.2, 0.2) else Vector3.new(7, 0.2, 7), CFrame.new(0, 0.1, 0))
			hidden(root)
			root.CanCollide = false
			root.Parent = m
			m.PrimaryPart = root

			local names = {}
			for oname in b.objects do
				table.insert(names, oname)
			end
			table.sort(names)
			local parts, anim = 0, 0
			for _, oname in names do
				local o = b.objects[oname]
				if o.group == "Anim" then
					local folderA = m:FindFirstChild("Anim")
					if not folderA then
						folderA = Instance.new("Folder")
						folderA.Name = "Anim"
						folderA.Parent = m
					end
					local std = PIECES[o.buildIndex]
					assert(std, `{id}: piece {o.piece} has buildIndex {tostring(o.buildIndex)} (must be 1..6)`)
					assert(not folderA:FindFirstChild(std), `{id}: two pieces with buildIndex {o.buildIndex}`)
					local p = meshPart(std, o, b.castShadow == true)
					p:SetAttribute("AnimPart", o.piece)
					p:SetAttribute("BuildIndex", o.buildIndex)
					p.Parent = folderA
					anim += 1
				elseif o.group == "Shell" then
					meshPart(o.piece, o, b.castShadow == true).Parent = m -- `lid` / `shell`
				else
					local g = m:FindFirstChild(o.group)
					if not g then
						assert(not toBuildings or table.find(GROUPS, o.group), `{id}: unexpected group {o.group}`)
						g = Instance.new("Model")
						g.Name = o.group
						g.Parent = m
					end
					meshPart("Mesh", o, b.castShadow == true).Parent = g -- Base / stage1_lights / ...
				end
				parts += 1
			end
			if anim > 0 then
				assert(anim == #PIECES, `{id}: {anim} build pieces, need exactly {#PIECES}`)
				m:SetAttribute("BuildOrder", table.concat(PIECES, ","))
				m:SetAttribute("LightsShowWith", b.lightsShowWith or "trim")
			end
			if toBuildings or V1_PLACED[id] then
				local lo, hi = v3(b.bbox[1]), v3(b.bbox[2])
				local box = plainPart("CollisionBox", hi - lo, CFrame.new((lo + hi) / 2))
				hidden(box)
				box.CanCollide = true
				box.Parent = m
			end
			if b.hinge then
				m:SetAttribute("HingePoint", v3(b.hinge.point))
				m:SetAttribute("HingeAxis", v3(b.hinge.axis))
				m:SetAttribute("LidOpenDeg", b.hinge.openAngleDeg)
			end
			m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset (ground / egg bottom centre)
			if root.PivotOffset.Position.Y > -0.05 then
				root.PivotOffset = CFrame.new(0, -0.1, 0) -- (ImportDecor B51 note: the WorldPivot write may not move it)
			end
			m:SetAttribute("Theme", "void")
			if b.buildingId and not toBuildings then
				m:SetAttribute("Rarity", b.rarity)
				m:SetAttribute("Family", b.family)
				m:SetAttribute("BuildingId", b.buildingId)
			end
			if toBuildings then
				tagBuilding(m, name)
			end
			m:SetAttribute("Placeholder", false)
			m:SetAttribute("LocalOnlyMeshes", true)
			m:SetAttribute("ArtSource", set .. "/" .. id)
			m:SetAttribute("Tris", b.tris)
			m:SetAttribute("Parts", parts)
			m:SetAttribute("Height", b.bbox[2][2])
			m.Parent = parent
			table.insert(built, `{parent.Name}/{name} <- {set}/{id}: {parts} mesh parts, {b.tris} tris, h {b.bbox[2][2]}`)
			local placed = V1_PLACED[id]
			if placed then -- the v1 merged cottage is also the catalogue building's model
				replace(bFolder, placed)
				local c = m:Clone()
				c.Name = placed
				tagBuilding(c, placed)
				c.Parent = bFolder
				table.insert(built, `Buildings/{placed} <- {set}/{id} (copy)`)
			end
		end
	end

	-- the Void egg for nests, shelf and shop (World.eggSource / Preview.egg read Assets.Eggs/<eggType>)
	local shellM, closed = folder:FindFirstChild("void_egg_shell"), folder:FindFirstChild("egg_void")
	local eggs = assets:FindFirstChild("Eggs")
	if shellM and closed and eggs then
		replace(eggs, "void")
		local e = shellM:Clone()
		e.Name = "void"
		local base = closed:FindFirstChild("Base")
		local mesh = base and base:FindFirstChild("Mesh")
		assert(mesh and mesh:IsA("BasePart") and e:FindFirstChild("lid") and e:FindFirstChild("shell"), "void egg: lid / shell / closed mesh missing")
		e.lid.Name, e.shell.Name = "ShellTop", "ShellBottom"
		e.ShellTop.Transparency, e.ShellBottom.Transparency = 1, 1 -- World shows them through LocalTransparencyModifier
		for _, stage in { "Snug", "Crack", "Peek", "Ready" } do
			local p = mesh:Clone()
			p.Name = stage
			p.Transparency = if stage == "Snug" then 0 else 1
			p.Parent = e
		end
		e:SetAttribute("ArtSource", "void_v1/void_egg + egg_void")
		e.Parent = eggs
		table.insert(built, "Eggs/void <- Void/void_egg_shell + Void/egg_void (Snug, Crack, Peek, Ready, ShellTop, ShellBottom)")
	end
	for _, line in built do
		print("[ImportVoid] " .. line)
	end
	return built
end
