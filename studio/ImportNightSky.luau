assert(game.PlaceId == 0, "wrong place")
-- M11 B09 kit, adopted by B18 (scenery lane). Edit-mode recipe, idempotent: builds the night sky
-- templates under ReplicatedStorage.HAC.Assets.NightSky from rbxasset://HAC/nightsky_v1/... (the client clones them).
--
-- LOCAL ONLY, like every art set: the lead copies (tools/install_content.py, new set name, nothing replaced)
--   <Studio content>/HAC/nightsky_v1/  <-  art/export/nightsky_v1/rbxmesh/*.mesh + art/export/nightsky_v1/tex/*.png
--
-- Builds, per piece: one anchored Part (CanCollide / CanQuery / CanTouch false, CastShadow false, Transparency 1 in the
-- template: the client fades it) + SpecialMesh FileMesh (Scale 1: authored in studs), TextureId = greyscale texture,
-- VertexColor 1 (the client writes tint x brightness, R-W5: above 1 glows). Attributes keep the colour-baked texture
-- (TextureColor), the tint and the triangle count. Clouds: untextured, SmoothPlastic white, lit (they catch dusk colour).
-- The aurora Beam rigs B09 proposed (AuroraBeam_<x>) were rejected by B18 (mesh curtains carry the aurora); this
-- recipe deletes any left in the place (B25). Result: one template per manifest piece (13).
--
-- Run (command bar, Edit mode), with ImportNightSky and NightSkyManifest as ModuleScripts in ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportNightSky.Source)()(require(R.NightSkyManifest))

return function(M, opts: { colorBaked: boolean?, prefix: string? }?): { string }
	assert(game.PlaceId == 0, "wrong place")
	local RS = game:GetService("ReplicatedStorage")
	local prefix = (opts and opts.prefix) or M.prefix
	local colorBaked = opts and opts.colorBaked == true
	local hac = RS:FindFirstChild("HAC")
	assert(hac, "ReplicatedStorage.HAC missing (run BuildWorld({ assets = false }) first)")
	local assets = hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets missing")
	local folder = assets:FindFirstChild("NightSky")
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "NightSky"
		folder.Parent = assets
	end

	local function clear(name: string)
		local old = folder:FindFirstChild(name)
		while old do
			old:Destroy()
			old = folder:FindFirstChild(name)
		end
	end

	local function basePart(name: string, size: Vector3): Part
		local p = Instance.new("Part")
		p.Name = name
		p.Anchored = true
		p.CanCollide = false -- before CanQuery: CanQuery can only be false on non-colliding parts
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = false
		p.Material = Enum.Material.SmoothPlastic
		p.Color = Color3.new(1, 1, 1)
		p.Size = Vector3.new(math.clamp(size.X, 0.05, 2048), math.clamp(size.Y, 0.05, 2048), math.clamp(size.Z, 0.05, 2048))
		p.CFrame = CFrame.new()
		p.Transparency = 1
		return p
	end

	local out = {}
	for _, d in M.pieces do
		clear(d.name)
		local p = basePart(d.name, Vector3.new(d.size[1], d.size[2], d.size[3]))
		local sm = Instance.new("SpecialMesh")
		sm.MeshType = Enum.MeshType.FileMesh
		sm.MeshId = prefix .. d.mesh
		local tex = if d.texture then prefix .. (if colorBaked and d.textureColor then d.textureColor else d.texture) else ""
		sm.TextureId = tex
		sm.Scale = Vector3.new(1, 1, 1)
		sm.VertexColor = Vector3.new(1, 1, 1)
		sm.Parent = p
		if d.texture == nil then -- clouds: lit, opaque, white; the client fades Transparency 1 -> 0.15
			p.Color = Color3.fromRGB(d.tint[1], d.tint[2], d.tint[3])
		end
		p:SetAttribute("SkyTexture", tex)
		if d.textureColor then
			p:SetAttribute("TextureColor", prefix .. d.textureColor)
		end
		p:SetAttribute("Tint", Color3.fromRGB(d.tint[1], d.tint[2], d.tint[3]))
		p:SetAttribute("Tris", d.tris)
		p:SetAttribute("Front", d.front)
		p:SetAttribute("LocalOnlyMeshes", true)
		p:SetAttribute("ArtSource", "nightsky_v1/" .. d.name)
		p.Parent = folder
		table.insert(out, `NightSky/{d.name}: {d.tris} tris, {if tex ~= "" then "textured" else "untextured"}`)
	end

	-- the AuroraBeam_<x> rigs (Beam carrier, rejected in B18) are gone; a place that still has them loses them here (B25)
	for _, c in folder:GetChildren() do
		if string.match(c.Name, "^AuroraBeam_") then
			c:Destroy()
			table.insert(out, `NightSky/{c.Name}: removed (unused Beam rig)`)
		end
	end

	for _, line in out do
		print("[ImportNightSky] " .. line)
	end
	return out
end
