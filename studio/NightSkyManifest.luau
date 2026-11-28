-- M11 B09 kit (adopted by B18). Hand-copied from art/export/nightsky_v1/manifest.json (written by
-- art/blender/hac_nightsky_v1.py, Blender 5.2.2). Roblox axes, studs at SpecialMesh.Scale 1, +Y up, front -Z unless
-- `front` says otherwise. tris count both faces (double-sided pieces carry a reversed copy). Kit total 3,124 tris.
-- Textures: white / greyscale value + straight alpha (tint with SpecialMesh.VertexColor or Beam.Color) unless noted.
return {
	prefix = "rbxasset://HAC/nightsky_v1/",
	texrev = "t1",
	pieces = {
		{ name = "aurora_a", mesh = "ns_aurora_a.mesh", texture = "ns_aurora_a_t1.png", textureColor = "ns_aurora_a_color_t1.png", tris = 288, size = { 600, 139.02, 85.37 }, front = "-Z", pivot = "bottom centre of the curve", tint = { 150, 242, 200 } },
		{ name = "aurora_b", mesh = "ns_aurora_b.mesh", texture = "ns_aurora_b_t1.png", textureColor = "ns_aurora_b_color_t1.png", tris = 288, size = { 600, 126.56, 70.01 }, front = "-Z", pivot = "bottom centre of the curve", tint = { 120, 220, 230 } },
		{ name = "aurora_c", mesh = "ns_aurora_c.mesh", texture = "ns_aurora_a_t1.png", textureColor = "ns_aurora_a_color_t1.png", tris = 288, size = { 600, 151.69, 63.63 }, front = "-Z", pivot = "bottom centre of the curve", tint = { 175, 160, 245 } },
		{ name = "moon", mesh = "ns_moon.mesh", texture = "ns_moon_t1.png", tris = 216, size = { 80, 80, 18 }, front = "-Z (point LookVector at the viewer)", pivot = "disc centre", tint = { 255, 246, 222 } },
		{ name = "moon_halo", mesh = "ns_moon_halo.mesh", texture = "ns_moon_halo_t1.png", tris = 256, size = { 240, 240, 0 }, front = "-Z", pivot = "moon centre (sits 1.5 behind)", tint = { 205, 220, 255 } },
		{ name = "starfield", mesh = "ns_starfield.mesh", texture = "ns_star_atlas_t1.png", tris = 600, size = { 1179.98, 512.57, 471.66 }, front = "inward, toward the pivot", pivot = "dome centre (radius 700)", tint = { 235, 240, 255 } },
		{ name = "shooting_star", mesh = "ns_shooting_star.mesh", texture = "ns_shooting_star_t1.png", tris = 28, size = { 1.06, 0.12, 0.05 }, front = "-Z", pivot = "head; tail along +X (fly toward -X)", tint = { 230, 240, 255 } },
		{ name = "wish_star", mesh = "ns_wish_star.mesh", texture = "ns_wish_star_t1.png", tris = 24, size = { 2.8, 2.8, 0.3 }, front = "-Z", pivot = "star centre", tint = { 255, 236, 170 } },
		{ name = "sky_rift", mesh = "ns_sky_rift.mesh", texture = "ns_sky_rift_t1.png", tris = 320, size = { 40, 0.05, 40 }, front = "-Y (seen from below)", pivot = "disc centre", tint = { 235, 160, 255 } },
		{ name = "falling_motes", mesh = "ns_falling_motes.mesh", texture = "ns_star_atlas_t1.png", tris = 288, size = { 8.89, 29.48, 7.84 }, front = "any (crossed quads)", pivot = "bottom centre", tint = { 255, 225, 250 } },
		{ name = "cloud_a", mesh = "ns_cloud_a.mesh", texture = nil, tris = 192, size = { 145.06, 33, 65.64 }, front = "any (closed, single-sided)", pivot = "base centre (flat bottom at y 0)", tint = { 255, 255, 255 } },
		{ name = "cloud_b", mesh = "ns_cloud_b.mesh", texture = nil, tris = 144, size = { 121.42, 24, 59.04 }, front = "any (closed, single-sided)", pivot = "base centre", tint = { 255, 255, 255 } },
		{ name = "cloud_c", mesh = "ns_cloud_c.mesh", texture = nil, tris = 192, size = { 158.99, 28, 60 }, front = "any (closed, single-sided)", pivot = "base centre", tint = { 255, 255, 255 } },
	},
}
