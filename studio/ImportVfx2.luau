assert(game.PlaceId == 0, "wrong place")
-- Worker B02 (milestone 11), promoted and run by B21 in the hatch lane: Edit-mode recipe that adds the vfx_v2 mesh templates next to v1's in
-- ReplicatedStorage.HAC.Assets.Vfx/<name>, cloned from studio/ImportVfx.luau. It never touches the v1 templates
-- (ring_soft, ring_stepped, dust_puff, sparkle_star, light_beam, confetti_sheet, crack_glow_arc): it only creates or
-- replaces the nine names below, so running it twice gives the same result.
--
-- Content: the lead installs art/export/vfx_v2/rbxmesh/*.mesh to <Studio content>/HAC/vfx_v2/ (tools/install_content.py
-- copies every art/export/<set>/ folder flat, so this needs no tool change). No painted texture: every template uses
-- the engine's built-in rbxasset://textures/whiteCircle.png (as World.luau's night window glow, ruling R-W5); every UV
-- lies inside its opaque white centre, so SpecialMesh.VertexColor alone tints and brightens (values > 1 glow).
--
-- Template = v1's: one anchored Part (no collide / query / touch / shadow, Transparency 1), SpecialMesh FileMesh,
-- Scale 1 (authored 1 unit = 1 stud; a FileMesh SpecialMesh ignores Part.Size), VertexColor 1, attributes VfxTexture,
-- Tris, NativeSize, LocalOnlyMeshes, ArtSource. Pivot / axes per mesh: docs/m11/B02_vfx2.md section 3.
--
-- Run (command bar, Edit mode, local place), with this file as ServerStorage.HAC_Recipes.ImportVfx2:
--   loadstring(game.ServerStorage.HAC_Recipes.ImportVfx2.Source)()({})
--   loadstring(game.ServerStorage.HAC_Recipes.ImportVfx2.Source)()({ material = "Neon" })   -- same switch as v1

local PREFIX = "rbxasset://HAC/vfx_v2/"
local TEXTURE = "rbxasset://textures/whiteCircle.png"

-- from art/export/vfx_v2/manifest.json (tris count both faces of the double-sided meshes)
local PACK = {
	{ name = "trace_line", mesh = "vfx_trace_line.mesh", tris = 42, size = { 0.147, 1.0, 0.17 } },
	{ name = "star_dot", mesh = "vfx_star_dot.mesh", tris = 48, size = { 0.8, 0.8, 0.008 } },
	{ name = "star_finial", mesh = "vfx_star_finial.mesh", tris = 20, size = { 1.331, 1.266, 0.36 } },
	{ name = "ring_thin", mesh = "vfx_ring_thin.mesh", tris = 128, size = { 2.0, 0.0, 2.0 } },
	{ name = "ring_wide", mesh = "vfx_ring_wide.mesh", tris = 384, size = { 2.0, 0.04, 2.0 } },
	{ name = "shard_orbit", mesh = "vfx_shard_orbit.mesh", tris = 12, size = { 0.2, 0.6, 0.163 } },
	{ name = "burst_spikes", mesh = "vfx_burst_spikes.mesh", tris = 96, size = { 1.732, 2.0, 0.0 } },
	{ name = "trail_ribbon", mesh = "vfx_trail_ribbon.mesh", tris = 88, size = { 0.32, 1.08, 0.32 } },
	{ name = "motes", mesh = "vfx_motes.mesh", tris = 80, size = { 1.614, 1.569, 1.658 } },
}

return function(opts: { material: string?, prefix: string? }?): { string }
	assert(game.PlaceId == 0, "wrong place")
	local RS = game:GetService("ReplicatedStorage")
	local prefix = (opts and opts.prefix) or PREFIX
	local material = if opts and opts.material == "Neon" then Enum.Material.Neon else Enum.Material.SmoothPlastic

	local hac = RS:FindFirstChild("HAC")
	assert(hac, "ReplicatedStorage.HAC missing")
	local assets = hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets missing")
	local folder = assets:FindFirstChild("Vfx")
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "Vfx"
		folder.Parent = assets
	end

	local out = {}
	for _, d in PACK do
		local old = folder:FindFirstChild(d.name)
		while old do
			old:Destroy()
			old = folder:FindFirstChild(d.name)
		end
		local p = Instance.new("Part")
		p.Name = d.name
		p.Anchored = true
		p.CanCollide = false -- before CanQuery: CanQuery can only be false on non-colliding parts
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = false
		p.Material = material
		p.Color = Color3.new(1, 1, 1)
		p.TopSurface = Enum.SurfaceType.Smooth
		p.BottomSurface = Enum.SurfaceType.Smooth
		p.Size = Vector3.new(math.max(d.size[1], 0.05), math.max(d.size[2], 0.05), math.max(d.size[3], 0.05))
		p.CFrame = CFrame.new(0, 0, 0)
		p.Transparency = 1
		local sm = Instance.new("SpecialMesh")
		sm.MeshType = Enum.MeshType.FileMesh
		sm.MeshId = prefix .. d.mesh
		sm.TextureId = TEXTURE
		sm.Scale = Vector3.new(1, 1, 1)
		sm.VertexColor = Vector3.new(1, 1, 1)
		sm.Parent = p
		p:SetAttribute("VfxTexture", TEXTURE)
		p:SetAttribute("Tris", d.tris)
		p:SetAttribute("NativeSize", Vector3.new(d.size[1], d.size[2], d.size[3]))
		p:SetAttribute("LocalOnlyMeshes", true)
		p:SetAttribute("ArtSource", "vfx_v2/" .. d.name)
		p.Parent = folder
		table.insert(out, `Vfx/{d.name}: {d.tris} tris, whiteCircle, {p.Material.Name}`)
	end
	for _, line in out do
		print("[ImportVfx2] " .. line)
	end
	return out
end
