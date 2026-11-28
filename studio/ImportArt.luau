-- Edit-mode recipe: rebuilds the Blender art (asset set v1) in ReplicatedStorage.HAC.Assets from the split-mesh
-- manifest written by tools/obj_to_rbxmesh_split.py (art/export/rbxmesh_split/manifest.json). Studio cannot read
-- disk, so the manifest JSON text is passed in. The .mesh files must already be in Studio's local content folder
-- (content/HAC/meshes_split/), see docs/ART_PIPELINE.md. LOCAL ONLY: rbxasset:// meshes render on this PC only.
--
-- Builds (each replaced if it exists; every other placeholder asset is left alone):
--   Assets.Buildings.cozy_cottage / oak_tree / corner_bakery  Root + CollisionBox + Model Base + Models stage1_lights,
--                                                              stage2_flowers, stage3_resident (client star stages)
--   Assets.EggArt     Root + Models Snug, Crack, Peek, Ready (Peek/Ready hold a white "RoofTip" part for tinting).
--                     The old Assets.Egg (Shell/Crack1..3/RoofTip/Glow) is NOT touched; the client still uses it.
--   Assets.CradleArt  Root + EggAnchor (egg pivot, y = 0.40) + coloured mesh parts.
-- Every visual part is an anchored 1x1x1 Part with a SpecialMesh (FileMesh) whose MeshId is
-- rbxasset://HAC/meshes_split/<file>; the mesh vertices already carry their offset from the model origin, so all
-- parts sit at CFrame.new(0, 0, 0) relative to the bottom-centre pivot.
--
-- Run with (manifest text stored in a StringValue first, or pasted as a [==[ long string ]==]):
--   loadstring(game.ServerStorage.HAC_Recipes.ImportArt.Source)()(game.ServerStorage.HAC_Recipes.ArtManifest.Value)

-- Flip to true only if Studio turns out to recentre FileMesh geometry on its bounding box (it did not for the
-- calibration cube); parts are then placed at their mesh bbox centre instead of the model origin.
local MESH_RECENTRED = false
local DEFAULT_PREFIX = "rbxasset://HAC/meshes_split/"
local BUILDINGS = { "cozy_cottage", "oak_tree", "corner_bakery" }
local STAGE_NAMES = { stage1_lights = true, stage2_flowers = true, stage3_resident = true }
local EGG_STAGES = { "Snug", "Crack", "Peek", "Ready" }

return function(manifestJson: string): { string }
	assert(game.PlaceId == 0, "wrong place")
	assert(type(manifestJson) == "string" and #manifestJson > 0, "pass the manifest.json text")
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")

	local manifest = HttpService:JSONDecode(manifestJson)
	assert(type(manifest) == "table" and type(manifest.assets) == "table", "not a HAC split-mesh manifest")
	local prefix = manifest.mesh_id_prefix or DEFAULT_PREFIX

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

	-- invisible bottom-centre root: 7 x 0.2 x 7 for buildings, small for egg/cradle
	local function rootPart(size: Vector3): Part
		local r = plainPart("Root", size, CFrame.new(0, size.Y / 2, 0))
		r.Transparency = 1
		r.CanCollide = false
		return r
	end

	-- one coloured mesh part for a manifest mesh entry
	local function meshPart(entry, name: string): Part
		local cf = CFrame.new(0, 0, 0)
		if MESH_RECENTRED then
			cf = CFrame.new((v3(entry.bbox_min) + v3(entry.bbox_max)) / 2)
		end
		local p = plainPart(name, Vector3.new(1, 1, 1), cf)
		p.CanCollide = false -- before CanQuery: CanQuery can only be false on non-colliding parts
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = true
		p.Material = if entry.emissive then Enum.Material.Neon else Enum.Material.SmoothPlastic
		if entry.tint then
			p.Color = Color3.new(1, 1, 1) -- tinted at runtime (egg roof tip family colour)
		else
			local c = entry.color
			p.Color = Color3.fromRGB(c[1], c[2], c[3])
		end
		local sm = Instance.new("SpecialMesh")
		sm.MeshType = Enum.MeshType.FileMesh
		sm.MeshId = prefix .. entry.mesh
		sm.Scale = Vector3.new(1, 1, 1)
		sm.Parent = p
		p:SetAttribute("Mesh", entry.mesh)
		p:SetAttribute("Tris", entry.tris)
		return p
	end

	-- adds one part per mesh of `obj` to `parent`; returns the number of parts
	local function addMeshes(obj, parent: Instance, nameFor: ((any) -> string)?): number
		local n = 0
		for _, entry in obj.meshes do
			local p = meshPart(entry, if nameFor then nameFor(entry) else entry.material)
			p.Parent = parent
			n += 1
		end
		return n
	end

	local function childModel(name: string, parent: Instance): Model
		local m = Instance.new("Model")
		m.Name = name
		m.Parent = parent
		return m
	end

	local function finish(m: Model, parent: Instance, assetName: string)
		m.WorldPivot = CFrame.new(0, 0, 0) -- with PrimaryPart set this writes Root.PivotOffset
		m:SetAttribute("Placeholder", false)
		m:SetAttribute("LocalOnlyMeshes", true)
		m:SetAttribute("ArtSource", "rbxmesh_split/" .. assetName)
		m.Parent = parent
	end

	local function replace(parent: Instance, name: string)
		local old = parent:FindFirstChild(name)
		while old do
			old:Destroy()
			old = parent:FindFirstChild(name)
		end
	end

	------------------------------------------------------------------ buildings
	for _, id in BUILDINGS do
		local a = manifest.assets[id]
		if not a then
			table.insert(built, `SKIPPED Buildings/{id}: not in manifest`)
			continue
		end
		replace(bFolder, id)
		local m = Instance.new("Model")
		m.Name = id
		local root = rootPart(Vector3.new(7, 0.2, 7))
		root.Parent = m
		m.PrimaryPart = root
		local lo, hi = v3(a.bbox_min), v3(a.bbox_max)
		local box = plainPart("CollisionBox", hi - lo, CFrame.new((lo + hi) / 2))
		box.Transparency = 1
		box.CanCollide = true
		box.CastShadow = false
		box.Parent = m
		local counts, total, order = {}, 0, { "Base", "stage1_lights", "stage2_flowers", "stage3_resident" }
		for objName, obj in a.objects do
			local childName = if obj.role == "base" then "Base" else obj.role
			if childName ~= "Base" and not STAGE_NAMES[childName] then
				table.insert(built, `WARNING Buildings/{id}: unexpected object {objName} kept as {childName}`)
				table.insert(order, childName)
			end
			local child = m:FindFirstChild(childName) or childModel(childName, m)
			local n = addMeshes(obj, child)
			counts[childName] = (counts[childName] or 0) + n
			total += n
		end
		finish(m, bFolder, id)
		local parts = {}
		for _, k in order do
			if counts[k] then
				table.insert(parts, `{k} {counts[k]}`)
			end
		end
		table.insert(built, `Buildings/{id}: {total} mesh parts ({table.concat(parts, ", ")}) + Root + CollisionBox, {a.tris} tris`)
	end

	------------------------------------------------------------------ egg (new model next to the untouched Egg)
	local egg = manifest.assets.egg
	if egg then
		replace(assets, "EggArt")
		local m = Instance.new("Model")
		m.Name = "EggArt"
		local root = rootPart(Vector3.new(0.2, 0.2, 0.2))
		root.CanQuery = false
		root.Parent = m
		m.PrimaryPart = root
		local stageModels, counts = {}, {}
		for _, s in EGG_STAGES do
			stageModels[s] = childModel(s, m)
			counts[s] = 0
		end
		for objName, obj in egg.objects do
			-- roles: Snug, Crack, Peek, Peek_rooftip, Ready, Ready_rooftip
			local stage, isTip = obj.role, false
			local base = string.match(obj.role, "^(%a+)_rooftip$")
			if base then
				stage, isTip = base, true
			end
			local sm = stageModels[stage]
			if not sm then
				table.insert(built, `WARNING EggArt: unexpected object {objName} (role {obj.role}) skipped`)
				continue
			end
			counts[stage] += addMeshes(obj, sm, if isTip then function()
				return "RoofTip"
			end else nil)
		end
		-- show Snug in the asset; the client (once changed) picks one stage and hides the others
		for _, s in EGG_STAGES do
			if s ~= "Snug" then
				for _, d in stageModels[s]:GetDescendants() do
					if d:IsA("BasePart") then
						d.Transparency = 1
					end
				end
			end
		end
		finish(m, assets, "egg")
		local total = 0
		local parts = {}
		for _, s in EGG_STAGES do
			total += counts[s]
			table.insert(parts, `{s} {counts[s]}`)
		end
		table.insert(built, `EggArt: {total} mesh parts ({table.concat(parts, ", ")}) + Root, {egg.tris} tris; Egg untouched`)
	else
		table.insert(built, "SKIPPED EggArt: egg not in manifest")
	end

	------------------------------------------------------------------ cradle
	local cradle = manifest.assets.cradle
	if cradle then
		replace(assets, "CradleArt")
		local m = Instance.new("Model")
		m.Name = "CradleArt"
		local root = rootPart(Vector3.new(0.2, 0.2, 0.2))
		root.Parent = m
		m.PrimaryPart = root
		-- egg pivot: the egg's bottom sits 0.40 studs above the cradle pivot (EXPORT_SETTINGS.md)
		local anchor = plainPart("EggAnchor", Vector3.new(0.2, 0.2, 0.2), CFrame.new(0, 0.4, 0))
		anchor.Transparency = 1
		anchor.CanCollide = false
		anchor.CanQuery = false
		anchor.Parent = m
		local total = 0
		for _, obj in cradle.objects do
			total += addMeshes(obj, m)
		end
		finish(m, assets, "cradle")
		table.insert(built, `CradleArt: {total} mesh parts + Root + EggAnchor, {cradle.tris} tris`)
	else
		table.insert(built, "SKIPPED CradleArt: cradle not in manifest")
	end

	for _, line in built do
		print("[ImportArt] " .. line)
	end
	return built
end
