-- Edit-mode recipe (Suburban pass, worker 10): builds the mesh VFX templates ReplicatedStorage.HAC.Assets.Vfx/<name>
-- that src/client/Fx.luau clones (docs/VFX_NOTES.md). NOT RUN by its author (files-only phase, no Studio access).
--
-- LOCAL ONLY, like the egg / theme art: Studio reads the files through rbxasset:// from its content folder. Copy first:
--   <Studio content>/HAC/vfx_v1/  <-  art/export/vfx_v1/rbxmesh/*.mesh  +  art/export/vfx_v1/tex/*.png
-- (art/blender/hac_vfx_v1.py writes them; art/export/vfx_v1/manifest.json lists sizes / UV layouts.) A texture that
-- changes gets a NEW file name (the _t1 suffix -> _t2): Studio serves stale cached textures under an old path.
--
-- Each template: one anchored Part (CanCollide / CanQuery / CanTouch false, CastShadow false, SmoothPlastic,
-- Transparency 1 in the template; Fx sets it per frame) + SpecialMesh (FileMesh, Scale 1: the meshes are authored at
-- 1 unit = 1 stud and a FileMesh SpecialMesh ignores Part.Size), TextureId = the painted alpha texture, VertexColor 1
-- (Fx writes the tint x brightness there every frame). Attribute VfxTexture keeps the texture id, so Fx's
-- "geometry" mode (TextureId stripped) can be switched back. Part.Size = the mesh's bounding box (selection only).
--
-- Run (command bar, Edit mode), with ImportVfx as a ModuleScript in ServerStorage.HAC_Recipes:
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportVfx.Source)()({})                       -- textured (default)
--   loadstring(R.ImportVfx.Source)()({ material = "Neon" })    -- try Neon if SmoothPlastic reads too dull (see notes)
--   loadstring(R.ImportVfx.Source)()({ textured = false })     -- geometry-only templates (no TextureId at all)
-- Then check in Play: HAC_FxDebug:Invoke("stats").meshReady == true, and HAC_FxDebug:Invoke("all").

local PREFIX = "rbxasset://HAC/vfx_v1/"

-- from art/export/vfx_v1/manifest.json (tris count both faces: every mesh is double-sided)
local PACK = {
	{ name = "ring_soft", mesh = "vfx_ring_soft.mesh", texture = "vfx_ring_soft_t1.png", tris = 96, size = { 2.0, 0.04, 2.0 } },
	{ name = "ring_stepped", mesh = "vfx_ring_stepped.mesh", texture = "vfx_ring_stepped_t1.png", tris = 48, size = { 2.0, 0.6, 2.0 } },
	{ name = "dust_puff", mesh = "vfx_dust_puff.mesh", texture = "vfx_dust_puff_t1.png", tris = 128, size = { 1.004, 0.858, 0.929 } },
	{ name = "sparkle_star", mesh = "vfx_sparkle_star.mesh", texture = "vfx_sparkle_star_t1.png", tris = 64, size = { 2.0, 2.0, 2.0 } },
	{ name = "light_beam", mesh = "vfx_light_beam.mesh", texture = "vfx_light_beam_t1.png", tris = 144, size = { 2.0, 1.0, 2.0 } },
	{ name = "confetti_sheet", mesh = "vfx_confetti_sheet.mesh", texture = "vfx_confetti_sheet_t1.png", tris = 48, size = { 1.882, 0.768, 2.248 } },
	{ name = "crack_glow_arc", mesh = "vfx_crack_glow_arc.mesh", texture = "vfx_crack_glow_arc_t1.png", tris = 80, size = { 2.0, 0.34, 1.174 } },
}

return function(opts: { textured: boolean?, material: string?, prefix: string? }?): { string }
	assert(game.PlaceId == 0, "wrong place")
	local RS = game:GetService("ReplicatedStorage")
	local textured = not (opts and opts.textured == false)
	local prefix = (opts and opts.prefix) or PREFIX
	local material = if opts and opts.material == "Neon" then Enum.Material.Neon else Enum.Material.SmoothPlastic

	local hac = RS:FindFirstChild("HAC")
	assert(hac, "ReplicatedStorage.HAC missing (run BuildWorld first)")
	local assets = hac:FindFirstChild("Assets")
	assert(assets, "ReplicatedStorage.HAC.Assets missing (run BuildWorld first)")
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
		local tex = prefix .. d.texture
		sm.TextureId = if textured then tex else ""
		sm.Scale = Vector3.new(1, 1, 1)
		sm.VertexColor = Vector3.new(1, 1, 1)
		sm.Parent = p
		p:SetAttribute("VfxTexture", tex)
		p:SetAttribute("Tris", d.tris)
		p:SetAttribute("NativeSize", Vector3.new(d.size[1], d.size[2], d.size[3]))
		p:SetAttribute("LocalOnlyMeshes", true)
		p:SetAttribute("ArtSource", "vfx_v1/" .. d.name)
		p.Parent = folder
		table.insert(out, `Vfx/{d.name}: {d.tris} tris, {if textured then "textured" else "geometry only"}, {p.Material.Name}`)
	end
	for _, line in out do
		print("[ImportVfx] " .. line)
	end
	return out
end
