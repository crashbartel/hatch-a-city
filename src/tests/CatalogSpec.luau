--!strict
-- Pure tests for the catalogue: Buildings, Eggs, Blueprint, Decor (+ the Shop per-row ladder override and the live
-- Tuning.SHOP rows). Runs in Studio Edit mode, no services. Owner: worker 4 (Suburban pass; docs/SUBURBAN_PASS.md,
-- docs/CATALOG_8EGGS.md). Themes-pass checks (T4, docs/THEMES_SIM.md) kept.
-- Usage: require(CatalogSpec)(sharedModulesByName) -> { passed, failed, lines }
--   needs Shared.Buildings, Eggs, Blueprint, Decor, Tuning, Config, Shop.
-- Roll counts: a Luau/Python PARITY check (same LCG, same IEEE operations as Eggs.roll). The first five rows were
-- produced by `python tools/themes_sim.py --check`; the suburban / storybook / seaside rows by worker 4's mirror of the
-- same loop over worker 3's proposed weights: when those weights are retuned the parity rows for them are skipped
-- with an INFO line (purity and frequency checks still run on the live table). The classic egg tables are hard-coded
-- from before the themes pass: they must never change.
-- Tuning tolerance: checks that need Tuning keys the lead has not added yet (new SHOP rows, THEME_PICK_COST.Common)
-- are skipped with one "SKIP" line each, never a crash.
-- Free-build pass (worker 09; docs/FREEBUILD_PASS.md section 1, docs/CATALOG_FREEBUILD.md): new ladder of eight shop
-- themes, 70 new buildings (FREEBUILD), seven new eggs with exact pool shapes, purity by table AND by 200,000 rolls
-- each, the Celestial rule (suburban / contemporary / cyberpunk never roll one), retired eggs compared field by field
-- with FROZEN copies taken from Eggs.luau before the pass (PRE + PRE_THEMED). The eight active eggs carry the
-- lead-applied economy (docs/ECONOMY_FREEBUILD.md 9.3, pinned exactly in ECONOMY_APPLIED); their parity rows were
-- recomputed with the docs/CATALOG_FREEBUILD.md section 6 snippet ("RECOMPUTE when weights change").
-- M10 (A25): the seasonal theme `christmas` (Buildings.EVENT_THEMES, 8 xm_ buildings, positions 130..137) and its egg
-- (Eggs.EVENT_ORDER, `event = "christmas"`, A24 weights); section "M10 christmas (seasonal)" at the end.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Buildings = Shared.Buildings
	local Eggs = Shared.Eggs
	local Blueprint = Shared.Blueprint
	local Decor = Shared.Decor
	local Tuning = Shared.Tuning
	local Config = Shared.Config
	local Shop = Shared.Shop

	local lines: { string } = {}
	local passed, failed = 0, 0

	local function check(name: string, ok: boolean, reason: string?)
		if ok then
			passed += 1
			table.insert(lines, "PASS " .. name)
		else
			failed += 1
			table.insert(lines, "FAIL " .. name .. ": " .. (reason or "assertion false"))
		end
	end

	local function eq(name: string, got: any, want: any)
		check(name, got == want, "got " .. tostring(got) .. ", want " .. tostring(want))
	end

	local function skip(name: string, why: string)
		table.insert(lines, "SKIP " .. name .. ": " .. why)
	end

	local function run(name: string, fn: () -> ())
		local ok, err = pcall(fn)
		if not ok then
			check(name .. " (raised)", false, tostring(err))
		end
	end

	-- Deterministic LCG (same as SharedSpec; Numerical Recipes constants). Products stay below 2^53: exact in doubles.
	local function makeLcg(seed: number): () -> number
		local state = seed
		return function(): number
			state = (1664525 * state + 1013904223) % 4294967296
			return state / 4294967296
		end
	end

	local function count(t: { [any]: any }): number
		local n = 0
		for _ in t do
			n += 1
		end
		return n
	end

	local function listEq(name: string, got: { any }, want: { any })
		local ok = #got == #want
		for i = 1, math.max(#got, #want) do
			if got[i] ~= want[i] then
				ok = false
			end
		end
		local g = {}
		for i, v in got do
			g[i] = tostring(v)
		end
		local w = {}
		for i, v in want do
			w[i] = tostring(v)
		end
		check(name, ok, "got {" .. table.concat(g, ",") .. "}, want {" .. table.concat(w, ",") .. "}")
	end

	---------------------------------------------------------------- expected catalogue
	-- themes pass (ids final): id, name, theme, family, rarity, signature ("" = none)
	local THEMED = {
		{ "ww_adobe_casita", "Adobe Casita", "wildwest", "Home", "Rare", "" },
		{ "ww_general_store", "Dusty General Store", "wildwest", "Shop", "Rare", "" },
		{ "ww_pueblo_tower", "Pueblo Tower", "wildwest", "Home", "Legendary", "" },
		{ "ww_soda_parlor", "Sarsaparilla Parlor", "wildwest", "Shop", "Legendary", "" },
		{ "ww_goldwind_mill", "Goldwind Mill", "wildwest", "Green", "Mythic", "mill_unfold" },
		{ "ww_sunset_depot", "Sunset Depot", "wildwest", "Shop", "Mythic", "depot_lanterns" },
		{ "ww_starfall_lodge", "Starfall Mesa Lodge", "wildwest", "Home", "Celestial", "lodge_stack" },
		{ "ww_sunstone_observatory", "Sunstone Observatory", "wildwest", "Green", "Celestial", "observatory_open" },
		{ "md_maple_bungalow", "Maple Bungalow", "modern", "Home", "Rare", "" },
		{ "md_corner_cafe", "Glass Corner Cafe", "modern", "Shop", "Rare", "" },
		{ "md_balcony_row", "Balcony Row", "modern", "Home", "Legendary", "" },
		{ "md_pocket_park", "Rooftop Pocket Park", "modern", "Green", "Legendary", "" },
		{ "md_lantern_lofts", "Lantern Lofts", "modern", "Home", "Mythic", "lofts_lightup" },
		{ "md_skylight_market", "Skylight Market", "modern", "Shop", "Mythic", "market_unfold" },
		{ "md_aurora_tower", "Aurora Tower", "modern", "Home", "Celestial", "tower_rise" },
		{ "md_garden_spire", "Sky Garden Spire", "modern", "Green", "Celestial", "spire_bloom" },
	}
	-- Suburban contract section 2 (ids, names, rarities final; all Home; Blender art)
	local SUBURBAN = {
		{ "sb_porch_bungalow", "Porchlight Bungalow", "Common" },
		{ "sb_cape_cottage", "Cape Cottage", "Common" },
		{ "sb_maple_ranch", "Maple Ranch", "Common" },
		{ "sb_twin_gable", "Twin Gable Duplex", "Common" },
		{ "sb_foursquare", "Craftsman Foursquare", "Rare" },
		{ "sb_stone_cottage", "Stone Chimney Cottage", "Rare" },
		{ "sb_garden_colonial", "Garden Colonial", "Rare" },
		{ "sb_dormer_house", "Blue Dormer House", "Rare" },
		{ "sb_wraparound", "Wraparound Porch House", "Legendary" },
		{ "sb_turret_house", "Turret Corner House", "Legendary" },
		{ "sb_stonegate_lodge", "Stonegate Lodge", "Legendary" },
		{ "sb_lantern_estate", "Lantern Hill Estate", "Mythic" },
	}
	-- the classic catalogue as it was before the themes pass: id, name, family, rarity, art (theme now by family)
	local CLASSIC = {
		{ "cozy_cottage", "Cozy Cottage", "Home", "Common", "blender" },
		{ "brick_rowhouse", "Brick Rowhouse", "Home", "Common", "placeholder" },
		{ "blue_townhouse", "Blue Townhouse", "Home", "Uncommon", "placeholder" },
		{ "treehouse_flat", "Treehouse Flat", "Home", "Uncommon", "placeholder" },
		{ "clocktower_manor", "Clocktower Manor", "Home", "Rare", "placeholder" },
		{ "oak_tree", "Oak Tree", "Green", "Common", "blender" },
		{ "flower_garden", "Flower Garden", "Green", "Common", "placeholder" },
		{ "lily_pond", "Lily Pond", "Green", "Uncommon", "placeholder" },
		{ "topiary_arch", "Topiary Arch", "Green", "Uncommon", "placeholder" },
		{ "rainbow_fountain", "Rainbow Fountain", "Green", "Rare", "placeholder" },
		{ "corner_bakery", "Corner Bakery", "Shop", "Common", "blender" },
		{ "fruit_stand", "Fruit Stand", "Shop", "Common", "placeholder" },
		{ "book_nook", "Book Nook", "Shop", "Uncommon", "placeholder" },
		{ "ice_cream_parlor", "Ice Cream Parlor", "Shop", "Uncommon", "placeholder" },
		{ "grand_market_hall", "Grand Market Hall", "Shop", "Rare", "placeholder" },
	}
	-- free-build pass (docs/FREEBUILD_PASS.md section 1: ids, themes, rarities FINAL; names / families worker 09):
	-- id, name, theme, family, rarity
	local FREEBUILD = {
		{ "ct_glass_bungalow", "Glass Bungalow", "contemporary", "Home", "Common" },
		{ "ct_cube_house", "Cube House", "contemporary", "Home", "Common" },
		{ "ct_courtyard_home", "Courtyard Home", "contemporary", "Home", "Common" },
		{ "ct_cantilever_villa", "Cantilever Villa", "contemporary", "Home", "Rare" },
		{ "ct_skyline_duplex", "Skyline Duplex", "contemporary", "Home", "Rare" },
		{ "ct_garden_pavilion", "Garden Pavilion", "contemporary", "Green", "Rare" },
		{ "ct_terrace_tower", "Terrace Tower", "contemporary", "Home", "Legendary" },
		{ "ct_infinity_residence", "Infinity Residence", "contemporary", "Home", "Legendary" },
		{ "ct_atrium_lofts", "Atrium Gallery Lofts", "contemporary", "Shop", "Legendary" },
		{ "ct_skygarden_tower", "Skygarden Tower", "contemporary", "Green", "Mythic" },
		{ "cy_noodle_bar", "Neon Noodle Bar", "cyberpunk", "Shop", "Common" },
		{ "cy_capsule_flat", "Capsule Flat", "cyberpunk", "Home", "Common" },
		{ "cy_arcade_corner", "Pixel Arcade Corner", "cyberpunk", "Shop", "Common" },
		{ "cy_holo_market", "Holo Market", "cyberpunk", "Shop", "Rare" },
		{ "cy_stack_apartments", "Stack Apartments", "cyberpunk", "Home", "Rare" },
		{ "cy_neon_garage", "Neon Garage Loft", "cyberpunk", "Home", "Rare" },
		{ "cy_data_spire", "Data Spire", "cyberpunk", "Home", "Legendary" },
		{ "cy_skybridge_block", "Skybridge Block", "cyberpunk", "Home", "Legendary" },
		{ "cy_synth_club", "Synthwave Dance Hall", "cyberpunk", "Shop", "Legendary" },
		{ "cy_arcology_core", "Arcology Biodome", "cyberpunk", "Green", "Mythic" },
		{ "vc_painted_cottage", "Painted Lady Cottage", "victorian", "Home", "Common" },
		{ "vc_row_house", "Gaslight Row House", "victorian", "Home", "Common" },
		{ "vc_gabled_manor", "Gabled Manor", "victorian", "Home", "Rare" },
		{ "vc_tea_parlor", "Lace Tea Parlor", "victorian", "Shop", "Rare" },
		{ "vc_widow_walk_house", "Captain's Walk House", "victorian", "Home", "Rare" },
		{ "vc_turret_mansion", "Turret Mansion", "victorian", "Home", "Legendary" },
		{ "vc_clock_conservatory", "Clock Conservatory", "victorian", "Green", "Legendary" },
		{ "vc_raven_tower_house", "Raven Tower House", "victorian", "Home", "Mythic" },
		{ "vc_moonlit_manor", "Moonlit Manor", "victorian", "Home", "Mythic" },
		{ "vc_star_observatory", "Starglass Observatory", "victorian", "Green", "Celestial" },
		{ "ad_corner_diner", "Chrome Corner Diner", "artdeco", "Shop", "Common" },
		{ "ad_brass_flats", "Brass Flats", "artdeco", "Home", "Common" },
		{ "ad_cinema_palace", "Cinema Palace", "artdeco", "Shop", "Rare" },
		{ "ad_zigzag_apartments", "Zigzag Apartments", "artdeco", "Home", "Rare" },
		{ "ad_sunburst_bank", "Sunburst Bank", "artdeco", "Shop", "Rare" },
		{ "ad_stepped_tower", "Stepped Tower", "artdeco", "Home", "Legendary" },
		{ "ad_grand_hotel", "Grand Deco Hotel", "artdeco", "Home", "Legendary" },
		{ "ad_sunray_spire", "Sunray Spire", "artdeco", "Home", "Mythic" },
		{ "ad_golden_terminal", "Golden Terminal", "artdeco", "Shop", "Mythic" },
		{ "ad_crown_tower", "Crown Tower", "artdeco", "Home", "Celestial" },
		{ "mv_timber_cottage", "Timber Cottage", "medieval", "Home", "Common" },
		{ "mv_cobble_bakery", "Cobblestone Bakery", "medieval", "Shop", "Common" },
		{ "mv_blacksmith_forge", "Blacksmith Forge", "medieval", "Shop", "Rare" },
		{ "mv_market_hall", "Old Market Hall", "medieval", "Shop", "Rare" },
		{ "mv_mill_house", "Waterwheel Mill", "medieval", "Green", "Rare" },
		{ "mv_guild_tower", "Guild Tower", "medieval", "Home", "Legendary" },
		{ "mv_stone_keep", "Stone Keep", "medieval", "Home", "Legendary" },
		{ "mv_wizard_spire", "Wizard Spire", "medieval", "Home", "Mythic" },
		{ "mv_gatehouse_castle", "Gatehouse Castle", "medieval", "Home", "Mythic" },
		{ "mv_skyhold_castle", "Skyhold Castle", "medieval", "Home", "Celestial" },
		{ "jp_machiya_house", "Machiya Townhouse", "japanese", "Home", "Common" },
		{ "jp_tea_stall", "Tea Stall", "japanese", "Shop", "Common" },
		{ "jp_bamboo_teahouse", "Bamboo Teahouse", "japanese", "Green", "Rare" },
		{ "jp_ryokan_inn", "Ryokan Inn", "japanese", "Home", "Rare" },
		{ "jp_lantern_shop", "Lantern Shop", "japanese", "Shop", "Rare" },
		{ "jp_garden_villa", "Garden Villa", "japanese", "Home", "Legendary" },
		{ "jp_three_tier_pagoda", "Three-Tier Pagoda", "japanese", "Home", "Legendary" },
		{ "jp_blossom_castle", "Blossom Castle", "japanese", "Home", "Mythic" },
		{ "jp_lake_pavilion", "Lake Pavilion", "japanese", "Green", "Mythic" },
		{ "jp_sky_pagoda", "Sky Pagoda", "japanese", "Home", "Celestial" },
		{ "in_brick_workshop", "Brick Workshop", "industrial", "Shop", "Common" },
		{ "in_loading_dock", "Loading Dock Gardens", "industrial", "Green", "Common" },
		{ "in_sawtooth_factory", "Sawtooth Factory Lofts", "industrial", "Home", "Rare" },
		{ "in_water_tower_lofts", "Water Tower Lofts", "industrial", "Home", "Rare" },
		{ "in_boiler_house", "Boiler House", "industrial", "Home", "Rare" },
		{ "in_gasworks_studio", "Gasworks Studio Lofts", "industrial", "Home", "Legendary" },
		{ "in_concrete_library", "Concrete Library", "industrial", "Shop", "Legendary" },
		{ "in_smokestack_foundry", "Smokestack Foundry", "industrial", "Shop", "Mythic" },
		{ "in_crane_yard", "Crane Yard Park", "industrial", "Green", "Mythic" },
		{ "in_monolith_powerhouse", "Monolith Powerhouse", "industrial", "Home", "Celestial" },
	}
	local CLASSIC_THEME = { Home = "cottage", Green = "garden", Shop = "marketstreet" }
	-- free-build ladder (shop order) and the retired themes (old ladder order)
	local THEME_LADDER = { "suburban", "contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial" }
	local RETIRED_THEMES = { "garden", "cottage", "marketstreet", "storybook", "wildwest", "modern", "seaside" }
	local NEW_THEMES = { "contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial" }
	local IS_NEW_THEME: { [string]: boolean } = {}
	for _, th in NEW_THEMES do
		IS_NEW_THEME[th] = true
	end
	local NEW_PREFIX: { [string]: string } = {
		contemporary = "ct_", cyberpunk = "cy_", victorian = "vc_", artdeco = "ad_", medieval = "mv_", japanese = "jp_",
		industrial = "in_",
	}
	-- exact pool shapes (contract section 1): rarity -> count
	-- M14 Part 4 (K1; D2 section 3): + 2 Common + 2 Rare per shop egg (was C3 R3 L3 M1 / C2 R3 L2 M2 Cel1 / sb C4 R4 L3 M1)
	local SMALL_POOL: { [string]: number } = { Common = 5, Rare = 5, Legendary = 3, Mythic = 1 } -- contemporary, cyberpunk
	local BIG_POOL: { [string]: number } = { Common = 4, Rare = 5, Legendary = 2, Mythic = 2, Celestial = 1 } -- victorian..industrial
	local POOL_SHAPE: { [string]: { [string]: number } } = {
		suburban = { Common = 6, Rare = 6, Legendary = 3, Mythic = 1 },
		contemporary = SMALL_POOL, cyberpunk = SMALL_POOL,
		victorian = BIG_POOL, artdeco = BIG_POOL, medieval = BIG_POOL, japanese = BIG_POOL, industrial = BIG_POOL,
	}
	local NO_CELESTIAL: { [string]: boolean } = { suburban = true, contemporary = true, cyberpunk = true } -- hard rule
	local THEME_NAMES = {
		suburban = "Classic Suburban", contemporary = "Modern", cyberpunk = "Cyberpunk", victorian = "Victorian",
		artdeco = "Art Deco", medieval = "Medieval Fantasy", japanese = "Traditional Japanese", industrial = "Industrial",
		garden = "Garden Park", cottage = "Cottage Lane", marketstreet = "Market Street",
		storybook = "Storybook Village", wildwest = "Wild West", modern = "Modern Avenue", seaside = "Seaside Boardwalk",
		christmas = "Christmas", -- M10 seasonal
		void = "Void", -- M13P3 B72 premium
	}
	local SHOP_EGG = { -- theme -> its egg (active shop egg, or the retired egg that still rolls it)
		suburban = "suburban", contemporary = "contemporary", cyberpunk = "cyberpunk", victorian = "victorian",
		artdeco = "artdeco", medieval = "medieval", japanese = "japanese", industrial = "industrial",
		garden = "sprout", cottage = "cozy", marketstreet = "market",
		storybook = "storybook", wildwest = "wildwest", modern = "modern", seaside = "seaside",
		christmas = "christmas", -- M10 seasonal egg
		void = "void", -- M13P3 B72 premium egg
	}
	-- M13P3 B72 (contract section 4B, binding): the Void set, catalogue order: id, name, family, rarity, weight
	local VOID: { { any } } = {
		{ "void_stargazer_cottage", "Stargazer Cottage", "Home", "Legendary", 220 },
		{ "void_comet_bakery", "Comet Bakery", "Shop", "Legendary", 220 },
		{ "void_moonwell_garden", "Moonwell Garden", "Green", "Legendary", 220 },
		{ "void_orrery_tower", "Orrery Tower", "Home", "Mythic", 120 },
		{ "void_nebula_conservatory", "Nebula Conservatory", "Green", "Mythic", 120 },
		{ "void_eclipse_observatory", "Eclipse Observatory", "Green", "Celestial", 50 },
		{ "void_constellation_palace", "Constellation Palace", "Home", "Celestial", 50 },
	}
	local PREMIUM_THEMES = { "void" }
	-- M14 Part 4 (K1; contract 5b, D2 section 1, FIXED): the 32 new buildings, catalogue order (positions 145..176):
	-- id, name, theme, family, rarity, weight in its egg
	local M14_NEW: { { any } } = {
		{ "sb_pizza_corner", "Pizza Corner", "suburban", "Shop", "Common", 113 },
		{ "sb_playground", "Playground Park", "suburban", "Green", "Common", 113 },
		{ "sb_pet_shop", "Corner Pet Shop", "suburban", "Shop", "Rare", 42 },
		{ "sb_ball_field", "Little Ball Field", "suburban", "Green", "Rare", 42 },
		{ "ct_juice_bar", "Juice Bar", "contemporary", "Shop", "Common", 117 },
		{ "ct_sculpture_lawn", "Sculpture Lawn", "contemporary", "Green", "Common", 117 },
		{ "ct_music_shop", "Music Shop", "contemporary", "Shop", "Rare", 57 },
		{ "ct_skate_park", "Skate Park", "contemporary", "Green", "Rare", 57 },
		{ "cy_vending_nook", "Vending Nook", "cyberpunk", "Shop", "Common", 96 },
		{ "cy_neon_grove", "Neon Grove", "cyberpunk", "Green", "Common", 96 },
		{ "cy_robo_repair", "Robo Repair Shop", "cyberpunk", "Shop", "Rare", 66 },
		{ "cy_glow_garden", "Glow Garden", "cyberpunk", "Green", "Rare", 66 },
		{ "vc_sweet_shop", "Sweet Shop", "victorian", "Shop", "Common", 107 },
		{ "vc_croquet_lawn", "Croquet Lawn", "victorian", "Green", "Common", 107 },
		{ "vc_hat_shop", "Top Hat Shop", "victorian", "Shop", "Rare", 66 },
		{ "vc_bandstand", "Bandstand Green", "victorian", "Green", "Rare", 66 },
		{ "ad_radio_corner", "Radio Corner", "artdeco", "Shop", "Common", 90 },
		{ "ad_palm_court", "Palm Court", "artdeco", "Green", "Common", 90 },
		{ "ad_radiant_garden", "Radiant Garden", "artdeco", "Green", "Rare", 72 },
		{ "ad_aviary", "Aviary Garden", "artdeco", "Green", "Rare", 72 },
		{ "mv_cloth_stall", "Cloth Stall", "medieval", "Shop", "Common", 72 },
		{ "mv_maypole_green", "Maypole Green", "medieval", "Green", "Common", 72 },
		{ "mv_potion_shop", "Potion Shop", "medieval", "Shop", "Rare", 72 },
		{ "mv_apple_orchard", "Apple Orchard", "medieval", "Green", "Rare", 72 },
		{ "jp_pottery_stall", "Pottery Stall", "japanese", "Shop", "Common", 57 },
		{ "jp_rock_garden", "Rock Garden", "japanese", "Green", "Common", 57 },
		{ "jp_umbrella_shop", "Umbrella Shop", "japanese", "Shop", "Rare", 72 },
		{ "jp_wisteria_arbor", "Wisteria Arbor", "japanese", "Green", "Rare", 72 },
		{ "in_food_truck_yard", "Food Truck Yard", "industrial", "Shop", "Common", 47 },
		{ "in_canal_towpath", "Canal Towpath", "industrial", "Green", "Common", 47 },
		{ "in_container_shops", "Container Shops", "industrial", "Shop", "Rare", 72 },
		{ "in_rail_trail", "Rail Trail Park", "industrial", "Green", "Rare", 72 },
	}
	-- M10 (A25): the seasonal set, A24 order: id, name, family, rarity, weight
	local XMAS: { { any } } = {
		{ "xm_cocoa_stand", "Cocoa Stand", "Shop", "Common", 170 },
		{ "xm_gingerbread_bakery", "Gingerbread Bakery", "Shop", "Common", 170 },
		{ "xm_tree_lot", "Tree Lot", "Green", "Common", 170 },
		{ "xm_skate_hut", "Skating Hut", "Green", "Common", 170 },
		{ "xm_toy_workshop", "Toy Workshop", "Shop", "Rare", 84 },
		{ "xm_post_office", "Parcel Post Office", "Shop", "Rare", 84 },
		{ "xm_clock_tower", "Wreath Clock Tower", "Green", "Rare", 84 },
		{ "xm_grand_lodge", "Evergreen Lodge", "Home", "Legendary", 68 },
	}
	local EVENT_THEMES = { "christmas" }
	local LADDER = { "Common", "Uncommon", "Rare", "Legendary", "Mythic", "Celestial" }
	local HEIGHT = { Common = 11, Uncommon = 11, Rare = 11, Legendary = 15, Mythic = 19, Celestial = 27 }
	-- contract section 4 envelopes for the free-build themes (and suburban Commons)
	local NEW_HEIGHT: { [string]: number } = { Common = 8, Rare = 11, Legendary = 15, Mythic = 19, Celestial = 27 }
	local LIKES = { Home = { "Green", "Shop" }, Green = { "Home" }, Shop = { "Home" } }
	local GENERIC_SIG = { Mythic = "mythic", Celestial = "celestial" }

	---------------------------------------------------------------- Buildings
	run("catalogue ids", function()
		eq("176 buildings (59 + 70 free-build + 8 seasonal + 7 Void + 32 M14 Part 4)", count(Buildings.byId), 176)
		eq("order has 176 ids", #Buildings.order, 176)
		-- M14 Part 4 (K1; contract 5b, D2 section 1): the 32 new rows, positions 145..176, exact
		for i, x in M14_NEW do
			local id = x[1]
			local b = Buildings.byId[id]
			eq("order " .. (144 + i) .. " is the M14 order", Buildings.order[144 + i], id)
			check("M14 " .. id .. " exists", b ~= nil)
			if b then
				check("M14 " .. id .. " name/theme/family/rarity exact", b.name == x[2] and b.theme == x[3] and b.family == x[4]
					and b.rarity == x[5], string.format("%s %s %s %s", b.name, b.theme, b.family, b.rarity))
				check("M14 " .. id .. " id prefix", string.sub(id, 1, 3) == (if x[3] == "suburban" then "sb_" else NEW_PREFIX[x[3]]))
				eq("M14 " .. id .. " maxHeight (theme envelope)", b.maxHeight, NEW_HEIGHT[x[5]])
				eq("M14 " .. id .. " no signature", b.signature, nil)
				eq("M14 " .. id .. " not a decoration (gives and gets Likes)", b.decor, false)
				eq("M14 " .. id .. " not retired", b.retired, false)
				eq("M14 " .. id .. " art blender (placeholder until imported)", b.art, "blender")
				eq("M14 " .. id .. " tierTheme = theme", b.tierTheme, x[3])
				check("M14 " .. id .. " name 3..24 chars", #b.name >= 3 and #b.name <= 24)
			end
		end
		local m14Fam: { [string]: number } = {}
		local m14Rar: { [string]: number } = {}
		for _, x in M14_NEW do
			m14Fam[x[4]] = (m14Fam[x[4]] or 0) + 1
			m14Rar[x[5]] = (m14Rar[x[5]] or 0) + 1
		end
		check("M14: 15 Shop, 17 Park (Green), 0 Home", m14Fam.Shop == 15 and m14Fam.Green == 17 and m14Fam.Home == nil)
		check("M14: 16 Common, 16 Rare", m14Rar.Common == 16 and m14Rar.Rare == 16)
		local allNames: { [string]: boolean } = {}
		local dupName = false
		for _, id in Buildings.order do
			dupName = dupName or allNames[Buildings.byId[id].name] == true
			allNames[Buildings.byId[id].name] = true
		end
		check("all 176 names unique", not dupName)
		for i, x in VOID do
			eq("order " .. (137 + i) .. " is the Void order", Buildings.order[137 + i], x[1])
		end
		for i, x in XMAS do
			eq("order " .. (129 + i) .. " is the seasonal order", Buildings.order[129 + i], x[1])
		end
		for i, c in CLASSIC do
			local b = Buildings.byId[c[1]]
			check("classic " .. c[1] .. " exists", b ~= nil)
			if b then
				check(
					"classic " .. c[1] .. " name/family/rarity unchanged, theme by family",
					b.name == c[2] and b.family == c[3] and b.rarity == c[4] and b.theme == CLASSIC_THEME[c[3]],
					string.format("%s %s %s %s", b.name, b.family, b.rarity, tostring(b.theme))
				)
				eq("classic " .. c[1] .. " tierTheme stays classic", b.tierTheme, "classic")
				eq("classic " .. c[1] .. " art", b.art, c[5])
				eq("classic " .. c[1] .. " has no signature", b.signature, nil)
				check("classic " .. c[1] .. " isClassic", Buildings.isClassic(c[1]) and Buildings.isClassic(b))
			end
			eq("order " .. i .. " is the classic order", Buildings.order[i], c[1])
		end
		for i, t in THEMED do
			local b = Buildings.byId[t[1]]
			check("themed " .. t[1] .. " exists", b ~= nil)
			if b then
				check(
					"themed " .. t[1] .. " name/theme/family/rarity exact",
					b.id == t[1] and b.name == t[2] and b.theme == t[3] and b.family == t[4] and b.rarity == t[5],
					string.format("%s %s %s %s", b.name, b.theme, b.family, b.rarity)
				)
				eq("themed " .. t[1] .. " signature", b.signature, if t[6] == "" then nil else t[6])
				eq("themed " .. t[1] .. " art", b.art, "blender")
			end
			eq("order " .. (15 + i) .. " is the themed order", Buildings.order[15 + i], t[1])
		end
		for i, s in SUBURBAN do
			local b = Buildings.byId[s[1]]
			check("suburban " .. s[1] .. " exists", b ~= nil)
			if b then
				check("suburban " .. s[1] .. " name/theme/family/rarity exact (contract)",
					b.name == s[2] and b.theme == "suburban" and b.family == "Home" and b.rarity == s[3],
					string.format("%s %s %s %s", b.name, b.theme, b.family, b.rarity))
				eq("suburban " .. s[1] .. " art blender", b.art, "blender")
				eq("suburban " .. s[1] .. " signature", b.signature, if s[1] == "sb_lantern_estate" then "estate_lights" else nil)
				check("suburban " .. s[1] .. " is not classic", not Buildings.isClassic(s[1]))
			end
			eq("order " .. (31 + i) .. " is the suburban order", Buildings.order[31 + i], s[1])
		end
		for _, th in { "storybook", "seaside" } do
			local prefix = if th == "storybook" then "st_" else "ss_"
			local ids = Buildings.byTheme[th] or {}
			eq(th .. " has 8 buildings", #ids, 8)
			local fams: { [string]: number } = {}
			local names: { [string]: boolean } = {}
			for _, id in ids do
				local b = Buildings.byId[id]
				check(th .. " " .. id .. " id prefix " .. prefix, string.sub(id, 1, 3) == prefix)
				eq(th .. " " .. id .. " art blender", b.art, "blender")
				check(th .. " " .. id .. " has a name", type(b.name) == "string" and #b.name >= 3 and #b.name <= 24, b.name)
				check(th .. " " .. id .. " name unique", not names[b.name])
				names[b.name] = true
				fams[b.family] = (fams[b.family] or 0) + 1
				local want = GENERIC_SIG[b.rarity]
				eq(th .. " " .. id .. " signature from the generic set (or none below Mythic)", b.signature, want)
			end
			for _, f in Buildings.FAMILIES do
				check(th .. " has a " .. f .. " building (families spread)", (fams[f] or 0) >= 1, tostring(fams[f]))
			end
		end
		-- free-build pass: 70 buildings, exact ids / themes / rarities (contract), names and families (worker 09), appended
		eq("FREEBUILD expected table has 70 rows", #FREEBUILD, 70)
		local famTotal: { [string]: number } = {}
		for i, f in FREEBUILD do
			local b = Buildings.byId[f[1]]
			check("free-build " .. f[1] .. " exists", b ~= nil)
			if b then
				check("free-build " .. f[1] .. " name/theme/family/rarity exact",
					b.name == f[2] and b.theme == f[3] and b.family == f[4] and b.rarity == f[5],
					string.format("%s %s %s %s", b.name, b.theme, b.family, b.rarity))
				check("free-build " .. f[1] .. " id prefix", string.sub(f[1], 1, 3) == NEW_PREFIX[f[3]])
				eq("free-build " .. f[1] .. " art blender", b.art, "blender")
				eq("free-build " .. f[1] .. " tierTheme = theme", b.tierTheme, f[3])
				eq("free-build " .. f[1] .. " not retired", b.retired, false)
				check("free-build " .. f[1] .. " is not classic", not Buildings.isClassic(f[1]))
				eq("free-build " .. f[1] .. " not a wildcard", b.wildcard, false)
				eq("free-build " .. f[1] .. " maxHeight (contract section 4)", b.maxHeight, NEW_HEIGHT[f[5]])
				local wantSig = if f[5] == "Mythic" then f[3] .. "_mythic" elseif f[5] == "Celestial" then f[3] .. "_celestial" else nil
				eq("free-build " .. f[1] .. " signature", b.signature, wantSig)
				famTotal[b.family] = (famTotal[b.family] or 0) + 1
			end
			eq("order " .. (59 + i) .. " is the free-build order", Buildings.order[59 + i], f[1])
		end
		-- families about 60 / 25 / 15 % (worker 09: 42 / 18 / 10)
		eq("free-build Home 42", famTotal.Home, 42)
		eq("free-build Shop 18", famTotal.Shop, 18)
		eq("free-build Green 10", famTotal.Green, 10)
		-- display names: unique over the WHOLE catalogue, 3..24 characters
		local seenName: { [string]: string } = {}
		for _, id in Buildings.order do
			local n = Buildings.byId[id].name
			check(id .. " name unique in the catalogue", seenName[n] == nil, tostring(n) .. " also " .. tostring(seenName[n]))
			check(id .. " name 3..24 chars", type(n) == "string" and #n >= 3 and #n <= 24, tostring(n))
			seenName[n] = id
		end
		-- retired flag: every pre-pass building except Classic Suburban is retired; nothing was removed
		for _, id in Buildings.order do
			local b = Buildings.byId[id]
			local wantRetired = table.find(RETIRED_THEMES, b.theme) ~= nil
			eq(id .. " retired flag", b.retired, wantRetired)
			eq(id .. " isRetired", Buildings.isRetired(id), wantRetired)
		end
		check("isRetired garbage", not Buildings.isRetired(nil) and not Buildings.isRetired("flowerbed"))
	end)

	run("catalogue fields and envelopes", function()
		local themes: { [string]: boolean } = {}
		for _, th in THEME_LADDER do
			themes[th] = true
		end
		for _, th in RETIRED_THEMES do
			themes[th] = true
		end
		for _, th in EVENT_THEMES do
			themes[th] = true
		end
		themes.void = true -- M13P3 B72
		local themeSigUsers: { [string]: number } = {}
		local namedSigs: { [string]: string } = {}
		local dupNamed = false
		for _, id in Buildings.order do
			local b = Buildings.byId[id]
			check(id .. " theme valid", themes[b.theme] == true, tostring(b.theme))
			eq(id .. " tierTheme", b.tierTheme, if Buildings.isClassicTheme(b.theme) then "classic" else b.theme)
			check(id .. " family valid", LIKES[b.family] ~= nil, tostring(b.family))
			check(id .. " footprint {1, 1}", type(b.footprint) == "table" and b.footprint[1] == 1 and b.footprint[2] == 1 and #b.footprint == 2)
			eq(id .. " maxHeight", b.maxHeight, if (b.theme == "suburban" or IS_NEW_THEME[b.theme] or b.theme == "christmas") and b.rarity == "Common" then 8 else HEIGHT[b.rarity])
			check(id .. " art is blender|placeholder", b.art == "blender" or b.art == "placeholder", tostring(b.art))
			local top = b.rarity == "Mythic" or b.rarity == "Celestial"
			check(id .. " signature only (and always) on Mythic/Celestial", (b.signature ~= nil) == top, tostring(b.signature))
			if b.signature ~= nil then
				if Buildings.GENERIC_SIGNATURES[b.signature] then
					eq(id .. " generic signature matches its rarity", Buildings.GENERIC_SIGNATURES[b.signature], b.rarity)
				elseif IS_NEW_THEME[b.theme] or b.theme == "void" then -- M13P3 B72: void_mythic / void_celestial
					-- free-build: one parametric moment per theme and rarity, shared inside the theme only
					local info = Buildings.THEME_SIGNATURES and Buildings.THEME_SIGNATURES[b.signature]
					check(id .. " theme signature registered with its theme and rarity", info ~= nil
						and info.theme == b.theme and info.rarity == b.rarity, tostring(b.signature))
					themeSigUsers[b.signature] = (themeSigUsers[b.signature] or 0) + 1
				else
					dupNamed = dupNamed or namedSigs[b.signature] ~= nil
					namedSigs[b.signature] = id
				end
			end
			local classic = Buildings.isClassicTheme(b.theme)
			check(id .. " classic rarity is Common..Rare", not classic or Buildings.rarityRank(b.rarity) <= 3)
			check(id .. " suburban rarity is Common..Mythic, never Uncommon/Celestial", b.theme ~= "suburban"
				or (b.rarity ~= "Uncommon" and b.rarity ~= "Celestial"))
			check(id .. " other themes Rare..Celestial", classic or b.theme == "suburban" or IS_NEW_THEME[b.theme] == true or b.theme == "christmas"
				or Buildings.rarityRank(b.rarity) >= 3)
			check(id .. " free-build themes never Uncommon", not IS_NEW_THEME[b.theme] or b.rarity ~= "Uncommon")
			check(id .. " Celestial rule: no Celestial in suburban / contemporary / cyberpunk",
				not NO_CELESTIAL[b.theme] or b.rarity ~= "Celestial")
			-- likes: classic Rare wildcards like all three; everything else the classic family rules
			local wantWild = classic and b.rarity == "Rare"
			eq(id .. " wildcard", b.wildcard, wantWild)
			listEq(id .. " likes", b.likes, if wantWild then { "Home", "Green", "Shop" } else LIKES[b.family])
		end
		check("named signatures unique (one building each)", not dupNamed)
		eq("9 named signatures (8 themes-pass + estate_lights)", count(namedSigs), 9)
		eq("estate_lights is the Lantern Hill Estate's", namedSigs.estate_lights, "sb_lantern_estate")
		-- 7 Mythic moments + 5 Celestial moments (contemporary / cyberpunk have no Celestial)
		-- M13P3 B72: + void_mythic, void_celestial (was 12)
		eq("14 theme signatures in use", count(themeSigUsers), 14)
		eq("THEME_SIGNATURES has exactly those 14", count(Buildings.THEME_SIGNATURES or {}), 14)
		eq("void_mythic used by both Void Mythics", themeSigUsers.void_mythic, 2)
		eq("void_celestial used by both Void Celestials", themeSigUsers.void_celestial, 2)
		for _, th in NEW_THEMES do
			local shape = POOL_SHAPE[th]
			eq(th .. "_mythic used by every Mythic of the theme", themeSigUsers[th .. "_mythic"], shape.Mythic)
			eq(th .. "_celestial used by every Celestial of the theme", themeSigUsers[th .. "_celestial"], shape.Celestial)
		end
	end)

	run("rarity ladder", function()
		listEq("RARITIES ordered ladder", Buildings.RARITIES, LADDER)
		for i, r in LADDER do
			eq("rarityRank " .. r, Buildings.rarityRank(r), i)
			eq("RARITY_RANK " .. r, Buildings.RARITY_RANK[r], i)
		end
		eq("rarityRank unknown", Buildings.rarityRank("Epic"), 0)
		eq("rarityRank nil", Buildings.rarityRank(nil), 0)
		check("ladder strictly increasing", Buildings.rarityRank("Rare") < Buildings.rarityRank("Legendary")
			and Buildings.rarityRank("Legendary") < Buildings.rarityRank("Mythic")
			and Buildings.rarityRank("Mythic") < Buildings.rarityRank("Celestial"))
	end)

	-- M14 Part 4 fix round (K2, review F4): the Book's "Odds" view (state.odds rows: id + percent, no rarity) and the
	-- Shop's "By building" list (rows with rarity) sort through ONE helper: lowest rarity first, the server's order kept
	-- within a rarity, on a fresh list (the server's roll-table order is never changed).
	run("odds lists sorted by rarity (Book and Shop)", function()
		eq("ShopPanel and Hud share Buildings.sortedByRarity", type(Buildings.sortedByRarity), "function")
		for _, th in Buildings.THEMES do
			local egg = Eggs.themeEgg(th)
			local server = Eggs.odds(egg :: string)
			local before = {}
			for i, o in server do
				before[i] = o.id
			end
			local sorted = Buildings.sortedByRarity(server)
			local ok, why = #sorted == #server and sorted ~= server, ""
			local seen, lastRank, lastIdx, sum = {}, 0, 0, 0
			local idx = {}
			for i, o in server do
				idx[o] = i
			end
			for _, o in sorted do
				local r = Buildings.rarityRank(Buildings.byId[o.id].rarity)
				local i = idx[o]
				if i == nil or seen[o] then
					ok, why = false, "row not from the server list or twice: " .. tostring(o.id)
				elseif r < lastRank or (r == lastRank and i < lastIdx) then
					ok, why = false, "out of order at " .. tostring(o.id)
				end
				seen[o] = true
				lastRank, lastIdx = r, i
				sum += o.percent
			end
			check(th .. ": Book odds rows sorted by rarity, server order within a rarity, same rows", ok, why)
			local same = true
			for i, o in server do
				same = same and o.id == before[i]
			end
			check(th .. ": the server's odds list keeps its roll-table order", same)
			check(th .. ": sorted list starts with a Common and ends with the theme's top rarity",
				#sorted > 0 and Buildings.byId[sorted[1].id].rarity == "Common"
					and Buildings.byId[sorted[#sorted].id].rarity == Buildings.topRarity(th), tostring(sorted[1] and sorted[1].id))
			local total = 0
			for _, o in server do
				total += o.percent
			end
			check(th .. ": the sorted list's percentages add up like the server's", math.abs(sum - total) < 1e-9, tostring(sum))
		end
		-- Shop rows carry their own rarity; an id-only row reads the catalogue; an unknown rarity sorts with the Commons
		local mixed = { { id = "x_rare", rarity = "Rare" }, { id = "y_common", rarity = "Common" }, { id = "sb_pizza_corner" },
			{ id = "z_unknown" }, { id = "w_mythic", rarity = "Mythic" } }
		local out = Buildings.sortedByRarity(mixed)
		local got = {}
		for i, o in out do
			got[i] = o.id
		end
		listEq("mixed rows: rarity field, catalogue lookup, unknown with the Commons (stable)", got,
			{ "y_common", "sb_pizza_corner", "z_unknown", "x_rare", "w_mythic" })
		eq("mixed rows: the input list is untouched", mixed[1].id, "x_rare")
		eq("an empty list gives an empty list", #Buildings.sortedByRarity({}), 0)
	end)

	run("views", function()
		listEq("THEMES in ladder order (free-build shop themes only)", Buildings.THEMES, THEME_LADDER)
		listEq("RETIRED_THEMES", Buildings.RETIRED_THEMES, RETIRED_THEMES)
		local all = table.clone(THEME_LADDER)
		for _, th in RETIRED_THEMES do
			table.insert(all, th)
		end
		for _, th in EVENT_THEMES do
			table.insert(all, th)
		end
		for _, th in PREMIUM_THEMES do
			table.insert(all, th)
		end
		listEq("EVENT_THEMES (M10 seasonal)", Buildings.EVENT_THEMES, EVENT_THEMES)
		listEq("PREMIUM_THEMES (M13P3 B72)", Buildings.PREMIUM_THEMES, PREMIUM_THEMES)
		listEq("ALL_THEMES = THEMES then RETIRED_THEMES then EVENT_THEMES then PREMIUM_THEMES", Buildings.ALL_THEMES, all)
		local themeWords: { [string]: boolean } = {}
		for _, th in all do
			eq("THEME_NAME " .. th, Buildings.THEME_NAME[th], THEME_NAMES[th])
			eq("themeName " .. th, Buildings.themeName(th), THEME_NAMES[th])
			check("theme name unique: " .. th, not themeWords[THEME_NAMES[th]])
			themeWords[THEME_NAMES[th]] = true
			eq("THEME_RANK " .. th, Buildings.THEME_RANK[th], table.find(all, th))
			eq("isRetiredTheme " .. th, Buildings.isRetiredTheme(th), table.find(RETIRED_THEMES, th) ~= nil)
			eq("THEME_RETIRED " .. th, Buildings.THEME_RETIRED[th] == true, table.find(RETIRED_THEMES, th) ~= nil)
		end
		check("isRetiredTheme classic / garbage false", not Buildings.isRetiredTheme("classic") and not Buildings.isRetiredTheme(nil))
		eq("themeName unknown is the id", Buildings.themeName("space"), "space")
		-- the old union view keeps working for old callers and tests
		eq("byTheme classic 15 (union)", #Buildings.byTheme.classic, 15)
		for i, c in CLASSIC do
			eq("byTheme.classic " .. i .. " original order", Buildings.byTheme.classic[i], c[1])
		end
		check("classic is a classic theme", Buildings.isClassicTheme("classic") and Buildings.isClassicTheme("garden")
			and Buildings.isClassicTheme("cottage") and Buildings.isClassicTheme("marketstreet") and not Buildings.isClassicTheme("suburban"))
		eq("byTheme garden 5", #Buildings.byTheme.garden, 5)
		eq("byTheme cottage 5", #Buildings.byTheme.cottage, 5)
		eq("byTheme marketstreet 5", #Buildings.byTheme.marketstreet, 5)
		eq("byTheme suburban 16 (M14 Part 4: was 12)", #Buildings.byTheme.suburban, 16)
		for _, th in { "storybook", "wildwest", "modern", "seaside" } do
			eq("byTheme " .. th .. " 8", #Buildings.byTheme[th], 8)
			for _, r in { "Rare", "Legendary", "Mythic", "Celestial" } do
				eq("2 " .. r .. " in " .. th, #Buildings.byThemeRarity(th, r), 2)
			end
			eq("no Common in " .. th, #Buildings.byThemeRarity(th, "Common"), 0)
			eq("topRarity " .. th, Buildings.topRarity(th), "Celestial")
		end
		-- Suburban: exactly 6 / 6 / 3 / 1 (M14 Part 4: was 4 / 4 / 3 / 1) and no Celestial, no Uncommon
		eq("suburban Common 6", #Buildings.byThemeRarity("suburban", "Common"), 6)
		eq("suburban Rare 6", #Buildings.byThemeRarity("suburban", "Rare"), 6)
		eq("suburban Legendary 3", #Buildings.byThemeRarity("suburban", "Legendary"), 3)
		eq("suburban Mythic 1", #Buildings.byThemeRarity("suburban", "Mythic"), 1)
		eq("suburban Celestial 0", #Buildings.byThemeRarity("suburban", "Celestial"), 0)
		eq("suburban Uncommon 0", #Buildings.byThemeRarity("suburban", "Uncommon"), 0)
		eq("topRarity suburban", Buildings.topRarity("suburban"), "Mythic")
		eq("topBuilding suburban", Buildings.topBuilding("suburban"), "sb_lantern_estate")
		-- free-build themes: exact pool shapes (contract section 1), catalogue order = the FREEBUILD order
		for _, th in NEW_THEMES do
			local shape = POOL_SHAPE[th]
			eq("byTheme " .. th .. " 14 (M14 Part 4: was 10)", #(Buildings.byTheme[th] or {}), 14)
			for _, r in LADDER do
				eq(th .. " " .. r .. " count", #Buildings.byThemeRarity(th, r), shape[r] or 0)
			end
			eq("topRarity " .. th, Buildings.topRarity(th), if NO_CELESTIAL[th] then "Mythic" else "Celestial")
			local i = 0
			for _, f in FREEBUILD do
				if f[3] == th then
					i += 1
					eq("byTheme " .. th .. " " .. i, (Buildings.byTheme[th] or {})[i], f[1])
				end
			end
			-- the showpiece: the Mythic (contemporary / cyberpunk) or the Celestial
			local top = Buildings.topBuilding(th)
			check("topBuilding " .. th, top ~= nil and Buildings.byId[top].rarity == Buildings.topRarity(th), tostring(top))
		end
		eq("topRarity garden", Buildings.topRarity("garden"), "Rare")
		eq("topBuilding garden", Buildings.topBuilding("garden"), "rainbow_fountain")
		eq("topRarity unknown", Buildings.topRarity("space"), nil)
		eq("byThemeRarity unknown theme", #Buildings.byThemeRarity("space", "Rare"), 0)
		-- byFamily stays CLASSIC ONLY (callers: Hud's Blueprint book, SharedSpec)
		for _, f in Buildings.FAMILIES do
			eq("byFamily " .. f .. " classic only, 5", #Buildings.byFamily[f], 5)
			for _, id in Buildings.byFamily[f] do
				check("byFamily " .. f .. " " .. id .. " is classic", Buildings.isClassic(id) and Buildings.byId[id].theme == CLASSIC_THEME[f])
			end
		end
		-- pre-pass 30 / 13 / 16 plus the free-build 42 / 10 / 18 plus the M10 seasonal set 1 / 3 / 4 (A24)
		-- M13P3 B72: + the Void set 3 / 3 / 1; M14 Part 4: + 0 Home / 17 Green / 15 Shop
		eq("byFamilyAll Home", #Buildings.byFamilyAll.Home, 76)
		eq("byFamilyAll Green", #Buildings.byFamilyAll.Green, 46)
		eq("byFamilyAll Shop", #Buildings.byFamilyAll.Shop, 54)
		for _, id in Buildings.order do
			eq("themeOf " .. id, Buildings.themeOf(id), Buildings.byId[id].theme)
		end
		eq("themeOf unknown", Buildings.themeOf("flowerbed"), nil)
		eq("get ww_starfall_lodge", Buildings.get("ww_starfall_lodge"), Buildings.byId.ww_starfall_lodge)
		check("isBuilding themed", Buildings.isBuilding("md_aurora_tower") and Buildings.isBuilding("sb_lantern_estate"))
		check("decor is not a building", not Buildings.isBuilding("flowerbed"))
		check("isClassic garbage", not Buildings.isClassic(nil) and not Buildings.isClassic("flowerbed"))
		-- likes(): a themed Home likes a themed Shop; a themed Green does not like a Shop; a classic Rare is liked by all
		local B = Buildings.byId
		check("likes Home -> Shop (themed)", Buildings.likes(B.md_aurora_tower, B.ww_general_store))
		check("not likes Green -> Shop (themed)", not Buildings.likes(B.md_garden_spire, B.md_skylight_market))
		check("themed Celestial likes classic wildcard", Buildings.likes(B.md_garden_spire, B.clocktower_manor)) -- M13 B40: the fountain is a decoration now
		check("M13 D5: nobody likes the Rainbow Fountain (decoration), it likes nobody", not Buildings.likes(B.md_garden_spire, B.rainbow_fountain)
			and not Buildings.likes(B.rainbow_fountain, B.cozy_cottage))
		check("themed Mythic is not a wildcard for its neighbours", not Buildings.likes(B.ww_goldwind_mill, B.ww_sunset_depot))
		check("suburban Home does not like a suburban Home", not Buildings.likes(B.sb_porch_bungalow, B.sb_cape_cottage))
		check("suburban Home likes a storybook Green", Buildings.likes(B.sb_porch_bungalow, B.md_garden_spire)) -- M13 B40: the wishing well is a decoration
		check("M13 D5: a Home does not like the Wishing Well (decoration)", not Buildings.likes(B.sb_porch_bungalow, B.st_wishing_well))
	end)

	---------------------------------------------------------------- Eggs: classic tables unchanged (pre-pass, hard-coded)
	local PRE = {
		starter_cozy = { family = "Home", hatch = 0, starter = true, w = { { "cozy_cottage", 100 } } },
		starter_sprout = { family = "Green", hatch = 25, starter = true, w = { { "oak_tree", 100 } } },
		starter_market = { family = "Shop", hatch = 25, starter = true, w = { { "corner_bakery", 100 } } }, -- M13 B40 (D7): was 60
		sprout = {
			family = "Green",
			hatch = 300,
			starter = false,
			w = { { "oak_tree", 30 }, { "flower_garden", 30 }, { "lily_pond", 16 }, { "topiary_arch", 16 }, { "rainbow_fountain", 8 } },
		},
		cozy = {
			family = "Home",
			hatch = 900,
			starter = false,
			w = { { "cozy_cottage", 32 }, { "brick_rowhouse", 32 }, { "blue_townhouse", 15 }, { "treehouse_flat", 15 }, { "clocktower_manor", 6 } },
		},
		market = {
			family = "Shop",
			hatch = 1800,
			starter = false,
			w = { { "corner_bakery", 32 }, { "fruit_stand", 32 }, { "book_nook", 15 }, { "ice_cream_parlor", 15 }, { "grand_market_hall", 6 } },
		},
	}
	-- FROZEN copy of the non-classic egg tables taken from Eggs.luau BEFORE the free-build pass (worker 09). Retired
	-- eggs (storybook, wildwest, modern, seaside) must match it field by field, forever. The active suburban egg left
	-- this table when the lead applied the free-build economy (docs/ECONOMY_FREEBUILD.md 9.3): its exact applied
	-- values are pinned in ECONOMY_APPLIED below instead.
	local PRE_THEMED = {
		storybook = {
			theme = "storybook", hatch = 1800, first = 180,
			w = { { "st_toadstool_cottage", 400 }, { "st_teapot_tearoom", 400 }, { "st_boot_house", 75 }, { "st_wishing_well", 75 }, { "st_cuckoo_clock_shop", 22 }, { "st_hedge_maze", 22 }, { "st_beanstalk_house", 3 }, { "st_starlight_library", 3 } },
		},
		wildwest = {
			theme = "wildwest", hatch = 2700, first = 300,
			w = { { "ww_adobe_casita", 350 }, { "ww_general_store", 350 }, { "ww_pueblo_tower", 110 }, { "ww_soda_parlor", 110 }, { "ww_goldwind_mill", 35 }, { "ww_sunset_depot", 35 }, { "ww_starfall_lodge", 5 }, { "ww_sunstone_observatory", 5 } },
		},
		modern = {
			theme = "modern", hatch = 2700, first = 300,
			w = { { "md_maple_bungalow", 350 }, { "md_corner_cafe", 350 }, { "md_balcony_row", 110 }, { "md_pocket_park", 110 }, { "md_lantern_lofts", 35 }, { "md_skylight_market", 35 }, { "md_aurora_tower", 5 }, { "md_garden_spire", 5 } },
		},
		seaside = {
			theme = "seaside", hatch = 3600, first = 300,
			w = { { "ss_beach_hut", 250 }, { "ss_shell_shop", 250 }, { "ss_boathouse", 150 }, { "ss_tide_pool_park", 150 }, { "ss_carousel_pier", 75 }, { "ss_kite_dunes", 75 }, { "ss_ferris_wheel", 25 }, { "ss_coral_lighthouse", 25 } },
		},
		-- QA 23 lead ruling: the PRE-retune Suburban table (suburban-pass checkpoint), kept as the retired egg type
		-- `suburban_classic` for Suburban eggs owned before the free-build pass (Rules.migrate retypes them once)
		suburban_classic = {
			theme = "suburban", hatch = 300, first = 20,
			w = { { "sb_porch_bungalow", 170 }, { "sb_cape_cottage", 170 }, { "sb_maple_ranch", 170 }, { "sb_twin_gable", 170 }, { "sb_foursquare", 55 }, { "sb_stone_cottage", 55 }, { "sb_garden_colonial", 55 }, { "sb_dormer_house", 55 }, { "sb_wraparound", 30 }, { "sb_turret_house", 30 }, { "sb_stonegate_lodge", 30 }, { "sb_lantern_estate", 10 } },
		},
	}
	-- the lead-applied free-build economy (docs/ECONOMY_FREEBUILD.md section 9.3), exact: hatch / first-hatch seconds
	-- and the weights in catalogue order (each table sums to 1000)
	local ECONOMY_APPLIED: { [string]: { hatch: number, first: number, w: { number } } } = {
		-- M14 Part 4 (K1; D2 section 2): old rows re-split, then the 4 new; every rarity total exactly as before
		suburban = { hatch = 120, first = 15, w = { 114, 114, 113, 113, 42, 42, 42, 42, 21, 21, 21, 5, 113, 113, 42, 42 } },
		contemporary = { hatch = 180, first = 30, w = { 117, 117, 117, 57, 57, 57, 40, 40, 40, 10, 117, 117, 57, 57 } },
		cyberpunk = { hatch = 240, first = 45, w = { 96, 96, 96, 66, 66, 66, 60, 60, 60, 10, 96, 96, 66, 66 } },
		victorian = { hatch = 300, first = 60, w = { 108, 108, 66, 66, 66, 60, 60, 40, 40, 40, 107, 107, 66, 66 } },
		artdeco = { hatch = 360, first = 90, w = { 90, 90, 72, 72, 72, 80, 80, 40, 40, 40, 90, 90, 72, 72 } },
		medieval = { hatch = 420, first = 120, w = { 73, 73, 72, 72, 72, 100, 100, 50, 50, 50, 72, 72, 72, 72 } },
		japanese = { hatch = 480, first = 150, w = { 58, 58, 72, 72, 72, 115, 115, 60, 60, 60, 57, 57, 72, 72 } },
		industrial = { hatch = 600, first = 180, w = { 48, 48, 72, 72, 72, 120, 120, 70, 70, 70, 47, 47, 72, 72 } },
	}
	-- M14 Part 4 (K1): the checkpoint-13 weight tables (before the 32 new rows), for the "share per rarity before = after"
	-- proof (M14 pools spec)
	local CP13_WEIGHTS: { [string]: { { any } } } = {
		suburban = { { "sb_porch_bungalow", 170 }, { "sb_cape_cottage", 170 }, { "sb_maple_ranch", 170 }, { "sb_twin_gable", 170 }, { "sb_foursquare", 63 }, { "sb_stone_cottage", 63 }, { "sb_garden_colonial", 63 }, { "sb_dormer_house", 63 }, { "sb_wraparound", 21 }, { "sb_turret_house", 21 }, { "sb_stonegate_lodge", 21 }, { "sb_lantern_estate", 5 } },
		contemporary = { { "ct_glass_bungalow", 195 }, { "ct_cube_house", 195 }, { "ct_courtyard_home", 195 }, { "ct_cantilever_villa", 95 }, { "ct_skyline_duplex", 95 }, { "ct_garden_pavilion", 95 }, { "ct_terrace_tower", 40 }, { "ct_infinity_residence", 40 }, { "ct_atrium_lofts", 40 }, { "ct_skygarden_tower", 10 } },
		cyberpunk = { { "cy_noodle_bar", 160 }, { "cy_capsule_flat", 160 }, { "cy_arcade_corner", 160 }, { "cy_holo_market", 110 }, { "cy_stack_apartments", 110 }, { "cy_neon_garage", 110 }, { "cy_data_spire", 60 }, { "cy_skybridge_block", 60 }, { "cy_synth_club", 60 }, { "cy_arcology_core", 10 } },
		victorian = { { "vc_painted_cottage", 215 }, { "vc_row_house", 215 }, { "vc_gabled_manor", 110 }, { "vc_tea_parlor", 110 }, { "vc_widow_walk_house", 110 }, { "vc_turret_mansion", 60 }, { "vc_clock_conservatory", 60 }, { "vc_raven_tower_house", 40 }, { "vc_moonlit_manor", 40 }, { "vc_star_observatory", 40 } },
		artdeco = { { "ad_corner_diner", 180 }, { "ad_brass_flats", 180 }, { "ad_cinema_palace", 120 }, { "ad_zigzag_apartments", 120 }, { "ad_sunburst_bank", 120 }, { "ad_stepped_tower", 80 }, { "ad_grand_hotel", 80 }, { "ad_sunray_spire", 40 }, { "ad_golden_terminal", 40 }, { "ad_crown_tower", 40 } },
		medieval = { { "mv_timber_cottage", 145 }, { "mv_cobble_bakery", 145 }, { "mv_blacksmith_forge", 120 }, { "mv_market_hall", 120 }, { "mv_mill_house", 120 }, { "mv_guild_tower", 100 }, { "mv_stone_keep", 100 }, { "mv_wizard_spire", 50 }, { "mv_gatehouse_castle", 50 }, { "mv_skyhold_castle", 50 } },
		japanese = { { "jp_machiya_house", 115 }, { "jp_tea_stall", 115 }, { "jp_bamboo_teahouse", 120 }, { "jp_ryokan_inn", 120 }, { "jp_lantern_shop", 120 }, { "jp_garden_villa", 115 }, { "jp_three_tier_pagoda", 115 }, { "jp_blossom_castle", 60 }, { "jp_lake_pavilion", 60 }, { "jp_sky_pagoda", 60 } },
		industrial = { { "in_brick_workshop", 95 }, { "in_loading_dock", 95 }, { "in_sawtooth_factory", 120 }, { "in_water_tower_lofts", 120 }, { "in_boiler_house", 120 }, { "in_gasworks_studio", 120 }, { "in_concrete_library", 120 }, { "in_smokestack_foundry", 70 }, { "in_crane_yard", 70 }, { "in_monolith_powerhouse", 70 } },
	}
	local NON_CLASSIC_EGGS = {
		"suburban", "storybook", "wildwest", "modern", "seaside",
		"contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial",
		"christmas", "void",
	}
	local RANDOM_ORDER = { "suburban", "contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial" }
	local RETIRED_EGGS = { "sprout", "cozy", "market", "storybook", "wildwest", "modern", "seaside" }
	local EGG_NAMES = {
		suburban = "Classic Suburban egg", contemporary = "Modern egg", cyberpunk = "Cyberpunk egg",
		victorian = "Victorian egg", artdeco = "Art Deco egg", medieval = "Medieval Fantasy egg",
		japanese = "Traditional Japanese egg", industrial = "Industrial egg",
		sprout = "Garden Park egg", cozy = "Cottage Lane egg", market = "Market Street egg",
		storybook = "Storybook Village egg", wildwest = "Wild West egg", modern = "Modern Avenue egg", seaside = "Seaside Boardwalk egg",
		christmas = "Christmas egg", void = "Void egg",
		starter_cozy = "Starter Cottage egg", starter_sprout = "Starter Garden egg", starter_market = "Starter Market egg",
	}

	local function sameWeights(t: any, w: { { any } }): boolean
		local same = #t.weights == #w
		for i, x in w do
			local e = t.weights[i]
			if not e or e.id ~= x[1] or e.weight ~= x[2] then
				same = false
			end
		end
		return same
	end

	run("classic eggs unchanged in what they roll", function()
		eq("egg types: 6 classic + 5 pre-pass + 7 free-build + suburban_classic + christmas + void", count(Eggs.types), 21)
		for id, want in PRE do
			local t = Eggs.types[id]
			check("classic egg " .. id .. " exists", t ~= nil)
			if t then
				check(id .. " family/hatch/starter unchanged", t.family == want.family and t.hatchSeconds == want.hatch and t.starter == want.starter)
				eq(id .. " theme = its family's classic theme", t.theme, CLASSIC_THEME[want.family])
				eq(id .. " no firstHatchSeconds", t.firstHatchSeconds, nil)
				check(id .. " weights unchanged", sameWeights(t, want.w))
				-- starters are untouched (never retired, never sold); sprout / cozy / market are retired
				eq(id .. " retired flag", t.retired == true, not want.starter)
			end
		end
		eq("familyEgg Home", Eggs.familyEgg("Home"), "cozy")
		eq("familyEgg Green", Eggs.familyEgg("Green"), "sprout")
		eq("familyEgg Shop", Eggs.familyEgg("Shop"), "market")
		check("familyEgg(theme) errors", not pcall(Eggs.familyEgg, "wildwest"))
	end)

	run("pre-pass themed eggs frozen (retired keep their exact pools)", function()
		for id, want in PRE_THEMED do
			local t = Eggs.types[id]
			check("pre-pass egg " .. id .. " exists", t ~= nil)
			if t then
				eq(id .. " theme frozen", t.theme, want.theme)
				eq(id .. " hatchSeconds frozen", t.hatchSeconds, want.hatch)
				eq(id .. " firstHatchSeconds frozen", t.firstHatchSeconds, want.first)
				eq(id .. " family frozen (nil)", t.family, nil)
				eq(id .. " starter frozen (false)", t.starter, false)
				check(id .. " weights frozen (ids, order, values)", sameWeights(t, want.w))
				eq(id .. " retired flag", t.retired == true, id ~= "suburban")
				eq(id .. " firstKey frozen (theme)", Eggs.firstKey(id), want.theme)
			end
		end
		listEq("RETIRED_ORDER", Eggs.RETIRED_ORDER, RETIRED_EGGS)
		for _, id in RETIRED_EGGS do
			check(id .. " isRetired", Eggs.isRetired(id))
			check(id .. " is not sold (not in RANDOM_ORDER)", table.find(Eggs.RANDOM_ORDER, id) == nil and not Eggs.isActive(id))
		end
		for _, id in RANDOM_ORDER do
			check(id .. " is active, not retired", Eggs.isActive(id) and not Eggs.isRetired(id))
		end
		for _, id in { "starter_cozy", "starter_sprout", "starter_market" } do
			check(id .. " neither retired nor active", not Eggs.isRetired(id) and not Eggs.isActive(id))
		end
		check("isRetired garbage", not Eggs.isRetired(nil) and not Eggs.isRetired("dragon"))
		-- the old modern egg still gives its Celestials
		eq("topRarity modern (retired) still Celestial", Eggs.topRarity("modern"), "Celestial")
		-- suburban_classic: retired, never sold, outside both ladders, the Suburban egg's name and shell; sb_ buildings and
		-- the suburban theme still point at the active `suburban` egg
		check("suburban_classic retired, not active", Eggs.isRetired("suburban_classic") and not Eggs.isActive("suburban_classic"))
		check("suburban_classic in neither RANDOM_ORDER nor RETIRED_ORDER", table.find(Eggs.RANDOM_ORDER, "suburban_classic") == nil
			and table.find(Eggs.RETIRED_ORDER, "suburban_classic") == nil)
		eq("nameOf suburban_classic", Eggs.nameOf("suburban_classic"), "Classic Suburban egg")
		eq("artOf suburban_classic = the suburban shell", Eggs.artOf("suburban_classic"), "suburban")
		eq("artOf suburban (itself)", Eggs.artOf("suburban"), "suburban")
		eq("themeEgg suburban stays the active egg", Eggs.themeEgg("suburban"), "suburban")
		eq("eggFor sb_lantern_estate stays the active egg", Eggs.eggFor("sb_lantern_estate"), "suburban")
		eq("topRarity suburban_classic", Eggs.topRarity("suburban_classic"), "Mythic")
		local dc = Eggs.displayOdds("suburban_classic")
		local dcR: { [string]: number } = {}
		for _, r in dc.byRarity do
			dcR[r.rarity] = r.tenths
		end
		check("suburban_classic odds: Common 68 %, Rare 22 %, Legendary 9 %, Mythic 1 % (pre-retune)", dcR.Common == 680 and dcR.Rare == 220
			and dcR.Legendary == 90 and dcR.Mythic == 10 and dcR.Celestial == nil)
	end)

	run("shop eggs", function()
		listEq("RANDOM_ORDER = ladder", Eggs.RANDOM_ORDER, RANDOM_ORDER)
		for th, egg in SHOP_EGG do
			eq("themeEgg " .. th, Eggs.themeEgg(th), egg)
			eq("themeOf " .. egg, Eggs.themeOf(egg), th)
			eq("nameOf " .. egg, Eggs.nameOf(egg), EGG_NAMES[egg])
			check(egg .. " is not a starter", not Eggs.isStarter(egg))
		end
		eq("nameOf garbage", Eggs.nameOf(nil), "Egg")
		eq("nameOf unknown", Eggs.nameOf("dragon"), "Egg")
		for _, th in NON_CLASSIC_EGGS do
			local t = Eggs.types[th]
			check(th .. " egg exists", t ~= nil)
			if t then
				eq(th .. " family nil", t.family, nil)
				eq(th .. " theme", t.theme, th)
				eq(th .. " not a starter", t.starter, false)
				check(th .. " hatchSeconds from the table (> first)", type(t.hatchSeconds) == "number" and type(t.firstHatchSeconds) == "number"
					and (t.hatchSeconds :: number) > (t.firstHatchSeconds :: number) and (t.firstHatchSeconds :: number) > 0)
				eq(th .. " one weight per building of the theme", #t.weights, #Buildings.byTheme[th])
				local total = 0
				for i, e in t.weights do
					check(th .. " weight " .. i .. " integer", e.weight == math.floor(e.weight) and e.weight > 0)
					total += e.weight
					-- the weight list follows the catalogue order of that theme
					eq(th .. " weight " .. i .. " id", e.id, Buildings.byTheme[th][i])
				end
				eq(th .. " weights total 1000", total, 1000)
			end
			eq("familyOf " .. th .. " is nil", Eggs.familyOf(th), nil)
			eq("firstKey " .. th, Eggs.firstKey(th), th)
			eq("hatch first " .. th, Eggs.hatchSeconds(th, false), Eggs.types[th].firstHatchSeconds)
			eq("hatch later " .. th, Eggs.hatchSeconds(th, true), Eggs.types[th].hatchSeconds)
		end
		-- Wild West / Modern unchanged (themes pass)
		for _, th in { "wildwest", "modern" } do
			local t = Eggs.types[th]
			eq(th .. " hatchSeconds 2700 unchanged", t.hatchSeconds, 2700)
			eq(th .. " firstHatchSeconds 300 unchanged", t.firstHatchSeconds, 300)
			for _, e in t.weights do
				local want = ({ Rare = 350, Legendary = 110, Mythic = 35, Celestial = 5 })[Buildings.byId[e.id].rarity]
				eq(th .. " weight " .. e.id .. " unchanged", e.weight, want)
			end
		end
		eq("themeEgg classic is nil (three eggs)", Eggs.themeEgg("classic"), nil)
		eq("themeOf unknown", Eggs.themeOf("dragon"), nil)
		eq("topRarity suburban", Eggs.topRarity("suburban"), "Mythic")
		eq("topRarity sprout", Eggs.topRarity("sprout"), "Rare")
		eq("topRarity seaside", Eggs.topRarity("seaside"), "Celestial")
		eq("topRarity unknown", Eggs.topRarity("dragon"), nil)
		-- free-build eggs: exact pool shapes by TABLE (rarity counts of the weight rows, every weight > 0), the Celestial
		-- rule, and the applied economy by rarity (exact totals in tenths of a percent, docs/ECONOMY_FREEBUILD.md 9.3)
		local RARITY_SUM: { [string]: { [string]: number } } = {
			suburban = { Common = 680, Rare = 252, Legendary = 63, Mythic = 5 },
			contemporary = { Common = 585, Rare = 285, Legendary = 120, Mythic = 10 },
			cyberpunk = { Common = 480, Rare = 330, Legendary = 180, Mythic = 10 },
			victorian = { Common = 430, Rare = 330, Legendary = 120, Mythic = 80, Celestial = 40 },
			artdeco = { Common = 360, Rare = 360, Legendary = 160, Mythic = 80, Celestial = 40 },
			medieval = { Common = 290, Rare = 360, Legendary = 200, Mythic = 100, Celestial = 50 },
			japanese = { Common = 230, Rare = 360, Legendary = 230, Mythic = 120, Celestial = 60 },
			industrial = { Common = 190, Rare = 360, Legendary = 240, Mythic = 140, Celestial = 70 },
		}
		for _, egg in RANDOM_ORDER do
			local t = Eggs.types[egg]
			local shape = POOL_SHAPE[egg]
			check(egg .. " pool shape known", t ~= nil and shape ~= nil)
			if t and shape then
				local n: { [string]: number } = {}
				local sum: { [string]: number } = {}
				for _, e in t.weights do
					local b = Buildings.byId[e.id]
					local r = if b then b.rarity else "?"
					n[r] = (n[r] or 0) + 1
					sum[r] = (sum[r] or 0) + e.weight
					check(egg .. " " .. e.id .. " weight > 0", e.weight > 0)
				end
				for _, r in LADDER do
					eq(egg .. " pool " .. r .. " count (table)", n[r] or 0, shape[r] or 0)
				end
				eq(egg .. " pool has no unknown rarity", n["?"], nil)
				if NO_CELESTIAL[egg] then
					eq(egg .. " can never roll a Celestial (table)", n.Celestial, nil)
					eq(egg .. " topRarity Mythic", Eggs.topRarity(egg), "Mythic")
				else
					eq(egg .. " has exactly one Celestial", n.Celestial, 1)
					eq(egg .. " topRarity Celestial", Eggs.topRarity(egg), "Celestial")
				end
				local wantSum = RARITY_SUM[egg]
				for _, r in LADDER do
					eq(egg .. " applied rarity total " .. r .. " (per mille)", sum[r] or 0, wantSum[r] or 0)
				end
				local applied = ECONOMY_APPLIED[egg]
				-- M13 B40: the hatch timers are FIT numbers the lead applies (contract D10): read from Eggs, not pinned (the
				-- table's hatch / first fields are the free-build values, kept for the record only)
				check(egg .. " hatchSeconds is a positive number", type(t.hatchSeconds) == "number" and t.hatchSeconds > 0)
				check(egg .. " firstHatchSeconds is positive and not above hatchSeconds", type(t.firstHatchSeconds) == "number"
					and t.firstHatchSeconds > 0 and t.firstHatchSeconds <= t.hatchSeconds)
				eq(egg .. " hatch later via Eggs.hatchSeconds", Eggs.hatchSeconds(egg, true), t.hatchSeconds)
				eq(egg .. " hatch first via Eggs.hatchSeconds", Eggs.hatchSeconds(egg, false), t.firstHatchSeconds)
				local ws: { number } = {}
				local total = 0
				for i, e in t.weights do
					ws[i] = e.weight
					total += e.weight
				end
				listEq(egg .. " weights exact (applied economy, catalogue order)", ws, applied.w)
				eq(egg .. " weights sum 1000", total, 1000)
				-- per building, a Celestial is never more likely than a Mythic of the same egg
				local maxBy: { [string]: number } = {}
				for _, e in t.weights do
					local b = Buildings.byId[e.id]
					if b then
						maxBy[b.rarity] = math.max(maxBy[b.rarity] or 0, e.weight)
					end
				end
				check(egg .. " a Celestial never outweighs a Mythic", (maxBy.Celestial or 0) <= (maxBy.Mythic or math.huge))
				eq(egg .. " not retired", t.retired, nil)
			end
		end
		-- classic first-egg promise unchanged (60 s), keys are the families
		for _, e in { { "sprout", "Green", 300 }, { "cozy", "Home", 900 }, { "market", "Shop", 1800 } } do
			eq("firstKey " .. e[1], Eggs.firstKey(e[1]), e[2])
			eq("familyOf " .. e[1], Eggs.familyOf(e[1]), e[2])
			eq("hatch first " .. e[1], Eggs.hatchSeconds(e[1], false), Config.FIRST_RANDOM_HATCH_SECONDS)
			eq("hatch later " .. e[1], Eggs.hatchSeconds(e[1], true), e[3])
		end
		for _, s in { "starter_cozy", "starter_sprout", "starter_market" } do
			eq("firstKey " .. s .. " nil", Eggs.firstKey(s), nil)
			check(s .. " is a starter", Eggs.isStarter(s))
			check(s .. " is not in RANDOM_ORDER", table.find(Eggs.RANDOM_ORDER, s) == nil)
		end
		eq("firstKey unknown nil", Eggs.firstKey("dragon"), nil)
	end)

	-- M14 Part 4 (K1; contract 4.2-4.3, 5, 5b): bigger pools, the same rarity shares, all three classes in every egg
	run("M14 pools: shares kept, classes in every egg", function()
		local FAM_AFTER: { [string]: { number } } = { -- Home / Park (Green) / Shop (D2 section 2)
			suburban = { 12, 2, 2 }, contemporary = { 7, 4, 3 }, cyberpunk = { 5, 3, 6 }, victorian = { 7, 4, 3 },
			artdeco = { 6, 3, 5 }, medieval = { 6, 3, 5 }, japanese = { 6, 4, 4 }, industrial = { 5, 4, 5 },
		}
		local newByEgg: { [string]: { [string]: number } } = {}
		for _, x in M14_NEW do
			newByEgg[x[3]] = newByEgg[x[3]] or {}
			newByEgg[x[3]][x[1]] = x[6]
		end
		for _, egg in RANDOM_ORDER do
			local t = Eggs.types[egg]
			local before = CP13_WEIGHTS[egg]
			local shareB: { [string]: number } = {}
			local shareA: { [string]: number } = {}
			local oldA: { [string]: number } = {}
			local totalB, totalA = 0, 0
			for _, x in before do
				local r = Buildings.byId[x[1]].rarity
				shareB[r] = (shareB[r] or 0) + x[2]
				totalB += x[2]
			end
			local fam: { [string]: number } = {}
			local minW = math.huge
			local inBefore: { [string]: boolean } = {}
			for _, x in before do
				inBefore[x[1]] = true
			end
			local nNew = 0
			for i, e in t.weights do
				local b = Buildings.byId[e.id]
				shareA[b.rarity] = (shareA[b.rarity] or 0) + e.weight
				totalA += e.weight
				fam[b.family] = (fam[b.family] or 0) + 1
				minW = math.min(minW, e.weight)
				if inBefore[e.id] then
					eq(egg .. " old id " .. e.id .. " keeps its place", before[i] and before[i][1], e.id)
					oldA[b.rarity] = (oldA[b.rarity] or 0) + e.weight
				else
					nNew += 1
					eq(egg .. " new id " .. e.id .. " weight (D2)", e.weight, newByEgg[egg] and newByEgg[egg][e.id])
				end
			end
			eq(egg .. " 4 new rows", nNew, 4)
			eq(egg .. " sum before 1000", totalB, 1000)
			eq(egg .. " sum after 1000", totalA, 1000)
			check(egg .. " every weight a whole number >= 1 (0.1 %)", minW >= 1 and minW == math.floor(minW), tostring(minW))
			for _, r in LADDER do
				eq(egg .. " share " .. r .. " before = after (per mille)", shareA[r] or 0, shareB[r] or 0)
			end
			-- the old ids together still hold their rarity's total minus what the new rows of that rarity took
			for _, r in LADDER do
				local newOf = 0
				for id, w in newByEgg[egg] or {} do
					if Buildings.byId[id].rarity == r then
						newOf += w
					end
				end
				eq(egg .. " old ids' " .. r .. " total + new = the rarity total", (oldA[r] or 0) + newOf, shareB[r] or 0)
			end
			local want = FAM_AFTER[egg]
			check(egg .. " classes Home / Park / Shop = " .. table.concat(want, " / "), (fam.Home or 0) == want[1]
				and (fam.Green or 0) == want[2] and (fam.Shop or 0) == want[3],
				string.format("%d / %d / %d", fam.Home or 0, fam.Green or 0, fam.Shop or 0))
			check(egg .. " carries all three classes", (fam.Home or 0) > 0 and (fam.Green or 0) > 0 and (fam.Shop or 0) > 0)
			if egg ~= "suburban" then
				check(egg .. " at least 3 Shop and 3 Park (contract 5)", (fam.Shop or 0) >= 3 and (fam.Green or 0) >= 3)
			end
			-- the "By rarity" text a player reads is word for word the checkpoint-13 one
			local d = Eggs.displayOdds(egg)
			for _, row in d.byRarity do
				eq(egg .. " By rarity " .. row.rarity .. " text unchanged", row.text, Eggs.percentText(shareB[row.rarity] or -1))
			end
		end
		-- the eggs that keep their pools: Void, Christmas and every retired egg are untouched by the new ids
		for id, t in Eggs.types do
			if table.find(RANDOM_ORDER, id) == nil then
				local hasNew = false
				for _, e in t.weights do
					for _, x in M14_NEW do
						hasNew = hasNew or e.id == x[1]
					end
				end
				check(id .. " egg rolls none of the 32 new ids", not hasNew)
			end
		end
		eq("void egg keeps 7", #Eggs.types.void.weights, 7)
		eq("christmas egg keeps 8", #Eggs.types.christmas.weights, 8)
		eq("suburban_classic keeps its frozen 12", #Eggs.types.suburban_classic.weights, 12)
	end)

	run("odds = roll table, sums", function()
		for id, t in Eggs.types do
			local o = Eggs.odds(id)
			eq(id .. " odds rows = weights", #o, #t.weights)
			local total, sum = 0, 0
			for _, e in t.weights do
				total += e.weight
			end
			for i, row in o do
				eq(id .. " odds row " .. i .. " id", row.id, t.weights[i].id)
				eq(id .. " odds row " .. i .. " percent", row.percent, t.weights[i].weight * 100 / total)
				sum += row.percent
			end
			check(id .. " odds sum 100", math.abs(sum - 100) < 1e-9, tostring(sum))
			-- display odds: whole tenths that add to EXACTLY 1000 (100.0 %), by building and by rarity, same table
			local d = Eggs.displayOdds(id)
			local sb, sr = 0, 0
			local exact = true
			for i, row in d.byBuilding do
				sb += row.tenths
				exact = exact and row.id == t.weights[i].id and row.tenths == t.weights[i].weight * 1000 / total
				exact = exact and row.text == Eggs.percentText(row.tenths) and row.rarity == Buildings.byId[row.id].rarity
			end
			local lastRank = 0
			local ordered = true
			for _, r in d.byRarity do
				sr += r.tenths
				ordered = ordered and Buildings.rarityRank(r.rarity) > lastRank
				lastRank = Buildings.rarityRank(r.rarity)
			end
			eq(id .. " display odds by building sum to exactly 1000 tenths", sb, 1000)
			eq(id .. " display odds by rarity sum to exactly 1000 tenths", sr, 1000)
			check(id .. " display odds = weights x 1000 / total, same order", exact)
			check(id .. " display rarities in ladder order", ordered)
		end
		eq("percentText 75", Eggs.percentText(75), "7.5%")
		eq("percentText 150", Eggs.percentText(150), "15%")
		eq("percentText 5", Eggs.percentText(5), "0.5%")
		eq("percentText 1000", Eggs.percentText(1000), "100%")
		local d = Eggs.displayOdds("suburban")
		local byR: { [string]: number } = {}
		for _, r in d.byRarity do
			byR[r.rarity] = r.count
		end
		check("suburban display rarities 6 / 6 / 3 / 1 (M14 Part 4: was 4 / 4 / 3 / 1)", byR.Common == 6 and byR.Rare == 6 and byR.Legendary == 3 and byR.Mythic == 1
			and byR.Celestial == nil)
	end)

	run("eggFor / theme purity of the tables", function()
		for _, id in Buildings.order do
			local b = Buildings.byId[id]
			eq("eggFor " .. id, Eggs.eggFor(id), SHOP_EGG[b.theme])
		end
		eq("eggFor unknown", Eggs.eggFor("flowerbed"), nil)
		for id, t in Eggs.types do
			for _, e in t.weights do
				local b = Buildings.byId[e.id]
				check(id .. " rolls a real building " .. e.id, b ~= nil)
				if b then
					check(id .. " only rolls its theme: " .. e.id, b.theme == t.theme, tostring(b.theme) .. " in " .. tostring(t.theme))
				end
			end
		end
		-- every building is rollable from exactly one random egg (active or retired): its theme's
		local randomEggs = table.clone(Eggs.RANDOM_ORDER)
		for _, list in { Eggs.RETIRED_ORDER or {}, Eggs.EVENT_ORDER or {}, Eggs.PREMIUM_ORDER or {} } do
			for _, eid in list do
				table.insert(randomEggs, eid)
			end
		end
		for _, id in Buildings.order do
			local th = Buildings.byId[id].theme
			local n = 0
			for _, eid in randomEggs do
				for _, e in Eggs.types[eid].weights do
					if e.id == id then
						n += 1
						eq(id .. " only in egg " .. SHOP_EGG[th], eid, SHOP_EGG[th])
					end
				end
			end
			eq(id .. " in exactly one random egg", n, 1)
		end
		-- the shop (active eggs) never rolls a retired building, and every active-theme building is in the shop
		for _, eid in Eggs.RANDOM_ORDER do
			for _, e in Eggs.types[eid].weights do
				check(eid .. " (active) never rolls a retired building: " .. e.id, not Buildings.isRetired(e.id))
			end
		end
		for _, th in THEME_LADDER do
			for _, id in Buildings.byTheme[th] do
				eq(id .. " eggFor is its active shop egg", Eggs.eggFor(id), th)
			end
		end
	end)

	run("roll edges", function()
		eq("roll wildwest 0.35 -> next band", Eggs.roll("wildwest", 0.35), "ww_general_store")
		eq("roll wildwest 0.3499999", Eggs.roll("wildwest", 0.3499999), "ww_adobe_casita")
		eq("roll wildwest 0.995 -> last", Eggs.roll("wildwest", 0.995), "ww_sunstone_observatory")
		eq("roll wildwest 0.99499999", Eggs.roll("wildwest", 0.99499999), "ww_starfall_lodge")
		eq("roll wildwest 0.9999999", Eggs.roll("wildwest", 0.9999999), "ww_sunstone_observatory")
		eq("roll modern 0", Eggs.roll("modern", 0), "md_maple_bungalow")
		eq("roll modern 0.35", Eggs.roll("modern", 0.35), "md_corner_cafe")
		eq("roll modern 1.5 clamps to last", Eggs.roll("modern", 1.5), "md_garden_spire")
		eq("roll modern -1 clamps to first", Eggs.roll("modern", -1), "md_maple_bungalow")
		eq("roll wildwest NaN reads 0", Eggs.roll("wildwest", 0 / 0), "ww_adobe_casita")
		eq("roll suburban 0", Eggs.roll("suburban", 0), Eggs.types.suburban.weights[1].id)
		eq("roll suburban 0.9999999 -> last (M14: the new Rare sb_ball_field)", Eggs.roll("suburban", 0.9999999), "sb_ball_field")
		eq("roll storybook 1.5 clamps to last", Eggs.roll("storybook", 1.5), Eggs.types.storybook.weights[8].id)
		-- free-build eggs (weight-independent edges: first and last row of the catalogue-ordered table)
		eq("roll contemporary 0", Eggs.roll("contemporary", 0), "ct_glass_bungalow")
		eq("roll contemporary 0.9999999 -> last (M14: ct_skate_park)", Eggs.roll("contemporary", 0.9999999), "ct_skate_park")
		eq("roll cyberpunk 1.5 clamps to last (M14: cy_glow_garden)", Eggs.roll("cyberpunk", 1.5), "cy_glow_garden")
		eq("roll victorian 0.9999999 -> last (M14: vc_bandstand)", Eggs.roll("victorian", 0.9999999), "vc_bandstand")
		-- M14 Part 4: the rarest rows are no longer last; they still roll (weight > 0, a band of their own)
		for _, x in { { "suburban", "sb_lantern_estate" }, { "contemporary", "ct_skygarden_tower" }, { "cyberpunk", "cy_arcology_core" },
			{ "victorian", "vc_star_observatory" } } do
			local t = Eggs.types[x[1]]
			local acc, total = 0, 0
			for _, e in t.weights do
				total += e.weight
			end
			local lo, w = nil, 0
			for _, e in t.weights do
				if e.id == x[2] then
					lo, w = acc, e.weight
				end
				acc += e.weight
			end
			check("the Mythic / Celestial " .. x[2] .. " still rolls (weight > 0)", lo ~= nil and w > 0
				and Eggs.roll(x[1], ((lo :: number) + w / 2) / total) == x[2])
		end
		eq("roll industrial 0 / 0 reads 0", Eggs.roll("industrial", 0 / 0), "in_brick_workshop")
		check("roll unknown egg errors", not pcall(Eggs.roll, "dragon", 0.5))
	end)

	-- 200,000 deterministic rolls per shop egg: never leaves the egg's theme; frequencies within 5 sigma of the shown odds;
	-- exact counts = the Python mirror (parity).
	local ROLLS = 200000
	local PARITY: { { any } } = {
		{ "sprout", 12345, { 60443, 59560, 31957, 32100, 15940 } },
		{ "cozy", 12346, { 63916, 64315, 29966, 29866, 11937 } },
		{ "market", 12347, { 64020, 64277, 29991, 29809, 11903 } },
		{ "wildwest", 12348, { 70019, 70192, 21881, 21988, 6952, 6996, 1003, 969 } },
		{ "modern", 12349, { 70255, 69961, 22018, 21789, 7074, 6947, 976, 980 } },
		{ "suburban", 12350, { 22906, 23085, 22407, 22480, 8322, 8537, 8396, 8401, 4219, 4121, 4275, 1016, 22492, 22654, 8375, 8314 } }, -- M14 Part 4
		{ "storybook", 12351, { 80403, 79750, 14988, 14972, 4263, 4424, 602, 598 } },
		{ "seaside", 12352, { 50030, 50090, 30081, 29908, 14634, 15128, 5075, 5054 } },
		-- free-build eggs, lead-applied economy weights (docs/CATALOG_FREEBUILD.md "Parity" snippet reproduces these):
		-- M14 Part 4 (K1): recomputed for the 14 / 16 pools (K1_scratch/parity.py, which reproduces every checkpoint-13 row)
		{ "contemporary", 12353, { 23575, 23512, 23403, 11397, 11315, 11400, 7904, 8001, 7869, 2013, 23512, 23206, 11450, 11443 } },
		{ "cyberpunk", 12354, { 19018, 19145, 19137, 13258, 13206, 13215, 12199, 11923, 12089, 2056, 19305, 19169, 13075, 13205 } },
		{ "victorian", 12355, { 21254, 21817, 13207, 13398, 13262, 12043, 12144, 8197, 7936, 7925, 21252, 21387, 13170, 13008 } },
		{ "artdeco", 12356, { 18128, 18065, 14401, 14387, 14346, 16018, 15809, 7896, 7997, 8108, 17958, 18020, 14392, 14475 } },
		{ "medieval", 12357, { 14635, 14621, 14409, 14557, 14316, 19824, 19934, 9785, 10061, 10093, 14466, 14451, 14480, 14368 } },
		{ "japanese", 12358, { 11586, 11545, 14371, 14403, 14213, 22971, 23228, 12137, 11990, 12109, 11432, 11293, 14344, 14378 } },
		{ "industrial", 12359, { 9611, 9674, 14512, 14524, 14379, 23981, 23960, 13860, 13894, 14025, 9266, 9527, 14284, 14503 } },
		-- M10 seasonal egg (A25 Python mirror of Eggs.roll, same LCG, A24 weights)
		{ "christmas", 12360, { 33777, 34078, 33946, 33972, 16716, 16765, 16861, 13885 } },
		-- M13P3 B72 premium egg (Python mirror B72_scratch/void_parity.py, same LCG; it also reproduces the christmas row)
		{ "void", 12361, { 44081, 44060, 43874, 23962, 24130, 9827, 10066 } },
	}
	-- the weights the parity rows above were computed with (worker 3's proposal for storybook / seaside; the lead-applied
	-- free-build economy for suburban and the seven new eggs). A row whose live weights differ SKIPs its exact counts.
	local PARITY_WEIGHTS: { [string]: string } = {
		suburban = "114,114,113,113,42,42,42,42,21,21,21,5,113,113,42,42", -- M14 Part 4
		storybook = "400,400,75,75,22,22,3,3",
		seaside = "250,250,150,150,75,75,25,25",
		-- RECOMPUTE when weights change (lead-applied free-build economy):
		contemporary = "117,117,117,57,57,57,40,40,40,10,117,117,57,57",
		cyberpunk = "96,96,96,66,66,66,60,60,60,10,96,96,66,66",
		victorian = "108,108,66,66,66,60,60,40,40,40,107,107,66,66",
		artdeco = "90,90,72,72,72,80,80,40,40,40,90,90,72,72",
		medieval = "73,73,72,72,72,100,100,50,50,50,72,72,72,72",
		japanese = "58,58,72,72,72,115,115,60,60,60,57,57,72,72",
		industrial = "48,48,72,72,72,120,120,70,70,70,47,47,72,72",
		christmas = "170,170,170,170,84,84,84,68",
		void = "220,220,220,120,120,50,50",
	}
	run("200k rolls: purity, frequencies, parity", function()
		local covered: { [string]: boolean } = {}
		for _, row in PARITY do
			local eggType, seed, want = row[1], row[2], row[3]
			covered[eggType] = true
			local t = Eggs.types[eggType]
			local rand = makeLcg(seed)
			local counts: { [string]: number } = {}
			local foreign, celestial, retiredRolls = 0, 0, 0
			for _ = 1, ROLLS do
				local id = Eggs.roll(eggType, rand())
				counts[id] = (counts[id] or 0) + 1
				local b = Buildings.byId[id]
				if b == nil or b.theme ~= t.theme then
					foreign += 1
				end
				if b ~= nil and b.rarity == "Celestial" then
					celestial += 1
				end
				if b ~= nil and b.retired then
					retiredRolls += 1
				end
			end
			eq(eggType .. " 200k rolls never leave theme " .. t.theme, foreign, 0)
			if NO_CELESTIAL[eggType] then
				eq(eggType .. " 200k rolls: never a Celestial", celestial, 0)
			elseif POOL_SHAPE[eggType] then
				check(eggType .. " 200k rolls: Celestial reachable", celestial > 0, tostring(celestial))
			end
			if Eggs.isActive(eggType) then
				eq(eggType .. " 200k rolls (active egg): never a retired building", retiredRolls, 0)
			end
			local got: { number } = {}
			for i, o in Eggs.odds(eggType) do
				local n = counts[o.id] or 0
				got[i] = n
				-- within 5 standard deviations of the displayed odds
				local p = o.percent / 100
				local tol = 5 * math.sqrt(p * (1 - p) / ROLLS) * 100
				local obs = n * 100 / ROLLS
				check(
					string.format("%s %s frequency %.3f%% ~ odds %.3f%%", eggType, o.id, obs, o.percent),
					math.abs(obs - o.percent) <= tol,
					string.format("diff %.4f pp > %.4f", math.abs(obs - o.percent), tol)
				)
			end
			local sig = PARITY_WEIGHTS[eggType]
			local ws = {}
			for i, e in t.weights do
				ws[i] = tostring(e.weight)
			end
			if sig == nil or table.concat(ws, ",") == sig then
				listEq(eggType .. " exact counts = Python mirror (parity)", got, want)
			else
				skip(eggType .. " exact counts parity", "weights retuned (" .. table.concat(ws, ",") .. "); purity and frequency checked above")
			end
		end
		for _, eggType in Eggs.RANDOM_ORDER do
			check("200k purity run covers shop egg " .. eggType, covered[eggType] == true)
		end
		for _, eggType in Eggs.RETIRED_ORDER or {} do
			check("200k purity run covers retired egg " .. eggType, covered[eggType] == true)
		end
		for _, eggType in Eggs.EVENT_ORDER or {} do
			check("200k purity run covers seasonal egg " .. eggType, covered[eggType] == true)
		end
		for _, eggType in Eggs.PREMIUM_ORDER or {} do
			check("200k purity run covers premium egg " .. eggType, covered[eggType] == true)
		end
	end)

	---------------------------------------------------------------- Blueprint
	run("blueprint", function()
		eq("COST unchanged", Blueprint.COST, 24)
		eq("stamps new", Blueprint.stampsFor(false, false), 1)
		eq("stamps duplicate", Blueprint.stampsFor(true, false), 2)
		eq("stamps starter", Blueprint.stampsFor(false, true), 0)
		check("canPick 23/24 classic unchanged", not Blueprint.canPick(23) and Blueprint.canPick(24))
		eq("afterPick classic", Blueprint.afterPick(30), 6)
		listEq("BOOKS (old positions kept, free-build books appended)", Blueprint.BOOKS, {
			"Home", "Green", "Shop", "suburban", "storybook", "wildwest", "modern", "seaside",
			"contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial", "christmas", "void",
		})
		listEq("ACTIVE_BOOKS = the shop ladder's books", Blueprint.ACTIVE_BOOKS, THEME_LADDER)
		listEq("RETIRED_BOOKS", Blueprint.RETIRED_BOOKS, { "Home", "Green", "Shop", "storybook", "wildwest", "modern", "seaside" })
		for _, b in Blueprint.RETIRED_BOOKS or {} do
			check("retired book " .. b .. " is still a book (stamps stay spendable)", Blueprint.isBook(b) and Blueprint.isRetiredBook(b))
		end
		for _, b in THEME_LADDER do
			check("active book " .. b .. " is not retired", Blueprint.isBook(b) and not Blueprint.isRetiredBook(b))
		end
		check("isRetiredBook alias garden", Blueprint.isRetiredBook("garden"))
		check("isRetiredBook garbage", not Blueprint.isRetiredBook(nil) and not Blueprint.isRetiredBook("space"))
		for _, th in NEW_THEMES do
			eq("idsInBook " .. th .. " (M14 Part 4: 14)", #Blueprint.idsInBook(th), 14)
			eq("themeOfBook " .. th, Blueprint.themeOfBook(th), th)
		end
		-- a retired book still pays for a pick with the stamps already in it (same rule as before the pass)
		local Tp = { THEME_PICK_COST = { Common = 5, Rare = 10, Legendary = 25, Mythic = 60, Celestial = 120 } }
		check("retired wildwest Celestial still pickable at 120", Blueprint.canPickBuilding(120, "ww_starfall_lodge", Tp)
			and not Blueprint.canPickBuilding(119, "ww_starfall_lodge", Tp))
		check("retired classic pick still 24", Blueprint.canPickBuilding(24, "rainbow_fountain", Tp))
		eq("new theme Common costs THEME_PICK_COST.Common", Blueprint.costFor("ct_glass_bungalow", Tp), 5)
		eq("new theme Celestial costs THEME_PICK_COST.Celestial", Blueprint.costFor("vc_star_observatory", Tp), 120)
		for _, b in Blueprint.BOOKS do
			check("isBook " .. b, Blueprint.isBook(b))
			eq("canonicalBook " .. b, Blueprint.canonicalBook(b), b)
		end
		-- the classic theme ids are aliases of the old family books (saved stamps keep their keys)
		for th, fam in { garden = "Green", cottage = "Home", marketstreet = "Shop" } do
			check("isBook alias " .. th, Blueprint.isBook(th))
			eq("canonicalBook " .. th, Blueprint.canonicalBook(th), fam)
			eq("themeOfBook " .. fam, Blueprint.themeOfBook(fam), th)
			eq("idsInBook alias " .. th .. " = the family book", #Blueprint.idsInBook(th), 5)
		end
		eq("themeOfBook suburban", Blueprint.themeOfBook("suburban"), "suburban")
		eq("themeOfBook classic nil", Blueprint.themeOfBook("classic"), nil)
		check("classic is not a book", not Blueprint.isBook("classic"))
		check("nil is not a book", not Blueprint.isBook(nil))
		eq("idsInBook Home", #Blueprint.idsInBook("Home"), 5)
		eq("idsInBook suburban (M14 Part 4: 16)", #Blueprint.idsInBook("suburban"), 16)
		for _, th in { "storybook", "wildwest", "modern", "seaside" } do
			eq("idsInBook " .. th, #Blueprint.idsInBook(th), 8)
		end
		eq("idsInBook classic (not a book)", #Blueprint.idsInBook("classic"), 0)
		local costs = Tuning.THEME_PICK_COST
		check("Tuning.THEME_PICK_COST has the four themed rarities", type(costs) == "table"
			and type(costs.Rare) == "number" and type(costs.Legendary) == "number"
			and type(costs.Mythic) == "number" and type(costs.Celestial) == "number")
		local hasCommon = type(costs) == "table" and type(costs.Common) == "number"
		if not hasCommon then
			skip("Suburban Common picks", "Tuning.THEME_PICK_COST.Common not added yet: Suburban Commons are not pickable (never free)")
		end
		for _, id in Buildings.order do
			local b = Buildings.byId[id]
			local book = Blueprint.bookOf(id)
			local classic = Buildings.isClassicTheme(b.theme)
			eq("bookOf " .. id, book, if classic then b.family else b.theme)
			local want: number? = if classic then 24 else costs[b.rarity]
			eq("costFor " .. id, Blueprint.costFor(id, Tuning), want)
			if want ~= nil then
				check("canPickBuilding " .. id .. " at cost", Blueprint.canPickBuilding(want, id, Tuning))
				check("not canPickBuilding " .. id .. " at cost - 1", not Blueprint.canPickBuilding(want - 1, id, Tuning))
			else
				check("not canPickBuilding " .. id .. " without a price (never free)", not Blueprint.canPickBuilding(1e9, id, Tuning))
			end
			local inBook = false
			for _, x in Blueprint.idsInBook(book :: string) do
				inBook = inBook or x == id
			end
			check(id .. " is in its book", inBook)
		end
		eq("bookOf unknown", Blueprint.bookOf("flowerbed"), nil)
		eq("costFor unknown", Blueprint.costFor("flowerbed", Tuning), nil)
		eq("costFor themed without Tuning is nil (never free)", Blueprint.costFor("md_aurora_tower", nil), nil)
		eq("costFor themed with a bad cost is nil", Blueprint.costFor("md_aurora_tower", { THEME_PICK_COST = { Celestial = 0 } }), nil)
		eq("costFor classic ignores Tuning", Blueprint.costFor("clocktower_manor", nil), 24)
		check("pick costs rise with rarity", costs.Rare < costs.Legendary and costs.Legendary < costs.Mythic and costs.Mythic < costs.Celestial)
		-- lead-applied economy (docs/ECONOMY_FREEBUILD.md 9.1): the Celestial pick is the bad-luck cap
		eq("live THEME_PICK_COST.Common", costs.Common, 5)
		eq("live THEME_PICK_COST.Rare", costs.Rare, 10)
		eq("live THEME_PICK_COST.Legendary", costs.Legendary, 25)
		eq("live THEME_PICK_COST.Mythic", costs.Mythic, 40)
		eq("live THEME_PICK_COST.Celestial", costs.Celestial, 50)
		-- cheapest missing pick ("working toward": stamps toward a guaranteed pick)
		local T2 = { THEME_PICK_COST = { Common = 5, Rare = 10, Legendary = 25, Mythic = 60, Celestial = 120 } }
		local cm = Blueprint.cheapestMissing("suburban", {}, T2)
		check("cheapestMissing suburban (none owned) = the first Common", cm ~= nil and cm.id == "sb_porch_bungalow" and cm.cost == 5 and cm.rarity == "Common")
		local allCommons = { sb_porch_bungalow = true, sb_cape_cottage = true, sb_maple_ranch = true, sb_twin_gable = true,
			sb_pizza_corner = true, sb_playground = true } -- M14 Part 4: the two new Commons too
		cm = Blueprint.cheapestMissing("suburban", allCommons, T2)
		check("cheapestMissing suburban (Commons owned) = the first Rare", cm ~= nil and cm.id == "sb_foursquare" and cm.cost == 10)
		local everything: { [string]: boolean } = {}
		for _, id in Buildings.byTheme.suburban do
			everything[id] = true
		end
		eq("cheapestMissing all owned -> nil", Blueprint.cheapestMissing("suburban", everything, T2), nil)
		cm = Blueprint.cheapestMissing("garden", { oak_tree = true }, T2)
		check("cheapestMissing alias garden: 24 stamps, first missing", cm ~= nil and cm.id == "flower_garden" and cm.cost == 24)
		eq("cheapestMissing unknown book -> nil", Blueprint.cheapestMissing("space", {}, T2), nil)
		cm = Blueprint.cheapestMissing("suburban", {}, { THEME_PICK_COST = { Rare = 10 } })
		check("cheapestMissing skips unpriced rarities", cm ~= nil and cm.rarity == "Rare")
	end)

	---------------------------------------------------------------- Decor
	run("decor", function()
		for _, id in { "flowerbed", "lamp_post", "bench", "hedge", "path" } do
			check("decor " .. id .. " kept (old saves render it)", Decor.isDecor(id) and Decor.byId[id] ~= nil)
			check("decor " .. id .. " is legacy", Decor.isLegacy(id))
			check("decor " .. id .. " cannot be placed without owning one", not Decor.canPlace({}, id) and not Decor.canPlace(nil, id))
			check("decor " .. id .. " can be placed with one owned", Decor.canPlace({ [id] = 1 }, id))
		end
		eq("decor 26 ids (M14 P4: 5 legacy + 21 new, DecorSpec checks the rest)", #Decor.order, 26)
		eq("ownedCount garbage", Decor.ownedCount({ bench = -3 }, "bench"), 0)
		eq("ownedCount NaN", Decor.ownedCount({ bench = 0 / 0 }, "bench"), 0)
		eq("ownedCount floors", Decor.ownedCount({ bench = 2.7 }, "bench"), 2)
		check("canPlace unknown id", not Decor.canPlace({ statue = 3 }, "statue"))
		local c = Decor.countPlaced({ { id = "bench", x = 1, z = 1 }, { id = "bench", x = 2, z = 1 }, { id = "path", x = 3, z = 1 }, { id = "statue", x = 4, z = 1 } })
		check("countPlaced", c.bench == 2 and c.path == 1 and c.statue == nil and count(c) == 2)
		eq("countPlaced garbage", count(Decor.countPlaced(nil)), 0)
		for _, d in Decor.list do
			eq("decor " .. d.id .. " has no `free` flag any more", (d :: any).free, nil)
		end
	end)

	---------------------------------------------------------------- Shop per-row ladder override (generic Shop.price fix)
	run("shop ladder override", function()
		local T = {
			SHOP = {
				Plain = { egg = "suburban", base = 30, chance = 1, qty = { 2, 3 } },
				Steep = { egg = "victorian", base = 1000, chance = 0.5, qty = { 1, 2 }, step = 2.5, stepsMax = 72 },
				Half = { egg = "cyberpunk", base = 600, chance = 0.5, qty = { 1, 2 }, step = 0.5 },
				Bad = { egg = "cyberpunk", base = 600, chance = 0.5, qty = { 1, 2 }, step = -1, stepsMax = 0 / 0 },
			},
			PRICE_STEP = 0.12,
			PRICE_STEPS_MAX = 15,
			PRICE_ROUND_TO = 5,
			SHOP_WINDOW_SECONDS = 300,
		}
		-- no override: the classic ladder is untouched
		local green = {}
		for n = 0, 16 do
			green[n + 1] = Shop.price("Plain", n, T)
		end
		listEq("default ladder unchanged", green, { 30, 35, 35, 40, 45, 50, 50, 55, 60, 60, 65, 70, 75, 75, 80, 85, 85 })
		eq("Steep n=0", Shop.price("Steep", 0, T), 1000)
		eq("Steep n=1", Shop.price("Steep", 1, T), 3500)
		eq("Steep n=10", Shop.price("Steep", 10, T), 26000)
		eq("Steep n=72 (cap)", Shop.price("Steep", 72, T), 181000)
		eq("Steep n=500 stays at the cap", Shop.price("Steep", 500, T), 181000)
		eq("Half uses its step with the global cap (n=15)", Shop.price("Half", 15, T), 5100)
		eq("Half n=40 capped at 15 steps", Shop.price("Half", 40, T), 5100)
		eq("Bad override falls back to the global ladder (n=15)", Shop.price("Bad", 15, T), 1680)
	end)

	---------------------------------------------------------------- the live Tuning.SHOP rows
	run("live shop rows", function()
		local shop = Tuning.SHOP
		local soldEggs: { [string]: string } = {}
		for row, d in shop do
			-- M14 P3 S1: a gem row's price is its flat `gems` (no base)
			check("Tuning " .. row .. " price n=0 = base (rounded) / the flat gem price", Shop.price(row, 0, Tuning) >= (d.base or d.gems) - 2)
			check("Tuning " .. row .. " price non-decreasing", Shop.price(row, 200, Tuning) >= Shop.price(row, 1, Tuning))
			check("Tuning " .. row .. " egg is a real non-starter egg (starters are never sold)", Eggs.types[d.egg] ~= nil and not Eggs.types[d.egg].starter)
			check("Tuning " .. row .. " sells an egg no other row sells", soldEggs[d.egg] == nil, tostring(soldEggs[d.egg]))
			-- M13 B40 (D3): no wallet cap; the top of every price ladder is a finite price (was: <= WALLET_CAP)
			local top = Shop.price(row, 1e6, Tuning)
			check("Tuning " .. row .. " highest price " .. top .. " is finite", top < math.huge)
			soldEggs[d.egg] = row
		end
		-- free-build shop (docs/FREEBUILD_PASS.md section 1): ShopKey -> egg, price order
		local SHOP_KEYS = { "Suburban", "Contemporary", "Cyberpunk", "Victorian", "ArtDeco", "Medieval", "Japanese", "Industrial" }
		local want: { [string]: string } = {
			Suburban = "suburban", Contemporary = "contemporary", Cyberpunk = "cyberpunk", Victorian = "victorian",
			ArtDeco = "artdeco", Medieval = "medieval", Japanese = "japanese", Industrial = "industrial",
		}
		local haveAll = true
		for k in want do
			haveAll = haveAll and shop[k] ~= nil
		end
		if not haveAll then
			skip("eight shop rows", "Tuning.SHOP does not have all eight free-build keys yet (docs/CATALOG_FREEBUILD.md \"Requests\")")
			return
		end
		eq("eight ladder rows + the seasonal Christmas row + the Void row (M13P2 B50; was 9)", count(shop), 10)
		for k, egg in want do
			eq("row " .. k .. " sells " .. egg, shop[k].egg, egg)
			check("row " .. k .. " sells an active (not retired) egg", Eggs.isActive(shop[k].egg) and not Eggs.isRetired(shop[k].egg))
		end
		if type(Tuning.SHOP_LADDER) == "table" then
			listEq("Tuning.SHOP_LADDER = free-build ladder", Tuning.SHOP_LADDER, SHOP_KEYS)
		end
		local rowsWant = table.clone(SHOP_KEYS)
		table.insert(rowsWant, "Christmas") -- M10: the seasonal row lists after the ladder
		table.insert(rowsWant, "Void") -- M13P3 B72: then the Premium row (by base price)
		listEq("display order = ladder, then the seasonal row, then the Void row", Shop.rows(Tuning), rowsWant)
		eq("cheapest row is Suburban (always in stock)", Shop.families(Tuning)[1], "Suburban")
		check("Suburban chance 1 (always) and qty >= 1", shop.Suburban.chance >= 1 and shop.Suburban.qty[1] >= 1)
		local prev = 0
		for _, k in SHOP_KEYS do
			check("ladder base rises: " .. k, shop[k].base > prev, tostring(shop[k].base))
			prev = shop[k].base
		end
	end)

	---------------------------------------------------------------- M10 christmas (seasonal; A25)
	run("M10 christmas (seasonal)", function()
		-- buildings
		eq("byTheme christmas has 8", #(Buildings.byTheme.christmas or {}), 8)
		for i, x in XMAS do
			local b = Buildings.byId[x[1]]
			check("xmas " .. x[1] .. " exists", b ~= nil)
			if b then
				check("xmas " .. x[1] .. " name/theme/family/rarity exact (A24)", b.name == x[2] and b.theme == "christmas"
					and b.family == x[3] and b.rarity == x[4], string.format("%s %s %s %s", b.name, b.theme, b.family, b.rarity))
				eq("xmas " .. x[1] .. " byTheme order", Buildings.byTheme.christmas[i], x[1])
				eq("xmas " .. x[1] .. " art blender", b.art, "blender")
				eq("xmas " .. x[1] .. " tierTheme = theme", b.tierTheme, "christmas")
				eq("xmas " .. x[1] .. " not retired (owned ones work all year)", b.retired, false)
				eq("xmas " .. x[1] .. " no signature", b.signature, nil)
				eq("xmas " .. x[1] .. " not a wildcard", b.wildcard, false)
				eq("xmas " .. x[1] .. " maxHeight", b.maxHeight, if x[4] == "Common" then 8 else HEIGHT[x[4]])
				eq("xmas " .. x[1] .. " bookOf", Blueprint.bookOf(x[1]), "christmas")
				eq("xmas " .. x[1] .. " costFor (THEME_PICK_COST)", Blueprint.costFor(x[1], Tuning), Tuning.THEME_PICK_COST[x[4]])
				eq("xmas " .. x[1] .. " eggFor", Eggs.eggFor(x[1]), "christmas")
			end
		end
		check("christmas is neither a shop-ladder nor a retired theme", table.find(Buildings.THEMES, "christmas") == nil
			and not Buildings.isRetiredTheme("christmas"))
		eq("themeName christmas", Buildings.themeName("christmas"), "Christmas")
		eq("topBuilding christmas = the Legendary", Buildings.topBuilding("christmas"), "xm_grand_lodge")
		-- book
		check("christmas book: a book, neither active nor retired", Blueprint.isBook("christmas") and not Blueprint.isRetiredBook("christmas")
			and table.find(Blueprint.ACTIVE_BOOKS, "christmas") == nil and table.find(Blueprint.THEME_BOOKS, "christmas") ~= nil)
		eq("idsInBook christmas", #Blueprint.idsInBook("christmas"), 8)
		-- egg
		local t = Eggs.types.christmas
		check("egg type christmas exists", t ~= nil)
		if not t then
			return
		end
		eq("christmas theme", t.theme, "christmas")
		eq("christmas event", t.event, "christmas")
		check("christmas not retired, not active (not in RANDOM_ORDER), not a starter", not Eggs.isRetired("christmas")
			and not Eggs.isActive("christmas") and not Eggs.isStarter("christmas"))
		listEq("EVENT_ORDER", Eggs.EVENT_ORDER, { "christmas" })
		-- M13 round 2: FIT timers (R13-9), read not pinned (was 180 / 30)
		check("christmas hatchSeconds is a positive number", type(t.hatchSeconds) == "number" and t.hatchSeconds > 0, t.hatchSeconds)
		check("christmas firstHatchSeconds is positive and not above hatchSeconds", type(t.firstHatchSeconds) == "number"
			and t.firstHatchSeconds > 0 and t.firstHatchSeconds <= t.hatchSeconds, t.firstHatchSeconds)
		eq("christmas firstKey", Eggs.firstKey("christmas"), "christmas")
		eq("christmas themeEgg", Eggs.themeEgg("christmas"), "christmas")
		eq("christmas nameOf", Eggs.nameOf("christmas"), "Christmas egg")
		eq("christmas artOf (A23 shell Assets.Eggs.christmas)", Eggs.artOf("christmas"), "christmas")
		eq("christmas topRarity", Eggs.topRarity("christmas"), "Legendary")
		local ws, ids, total = {}, {}, 0
		for i, e in t.weights do
			ws[i], ids[i] = e.weight, e.id
			total += e.weight
		end
		local wantW, wantIds = {}, {}
		for i, x in XMAS do
			wantW[i], wantIds[i] = x[5], x[1]
		end
		listEq("christmas weights exactly A24 (170 x4, 84 x3, 68)", ws, wantW)
		listEq("christmas weight ids = the xm_ set, catalogue order", ids, wantIds)
		eq("christmas weights sum 1000", total, 1000)
		-- displayed odds = roll weights (whole tenths, no rounding)
		local d = Eggs.displayOdds("christmas")
		local tenths, texts = {}, {}
		for i, row in d.byBuilding do
			tenths[i], texts[i] = row.tenths, row.text
		end
		listEq("christmas display odds by building = weights (tenths of a percent)", tenths, wantW)
		listEq("christmas display texts", texts, { "17%", "17%", "17%", "17%", "8.4%", "8.4%", "8.4%", "6.8%" })
		local byR = {}
		for _, r in d.byRarity do
			byR[r.rarity] = r.tenths
		end
		check("christmas display odds by rarity: Common 68 %, Rare 25.2 %, Legendary 6.8 %", byR.Common == 680 and byR.Rare == 252
			and byR.Legendary == 68 and byR.Uncommon == nil and byR.Mythic == nil and byR.Celestial == nil)
		for i, o in Eggs.odds("christmas") do
			eq("christmas odds " .. o.id .. " percent = weight / 10", o.percent, wantW[i] / 10)
		end
		-- roll edges
		eq("roll christmas 0", Eggs.roll("christmas", 0), "xm_cocoa_stand")
		eq("roll christmas 0.9319999 -> last Rare", Eggs.roll("christmas", 0.9319999), "xm_clock_tower")
		eq("roll christmas 0.932 -> the Legendary", Eggs.roll("christmas", 0.932), "xm_grand_lodge")
		eq("roll christmas 1.5 clamps to the Legendary", Eggs.roll("christmas", 1.5), "xm_grand_lodge")
		-- shop row + event window
		local row = Tuning.SHOP and Tuning.SHOP.Christmas
		check("Tuning.SHOP.Christmas sells christmas, event christmas, vendor santa (M11)", type(row) == "table" and row.egg == "christmas"
			and row.event == "christmas" and row.vendor == "santa")
		if type(row) == "table" then
			-- M14 P3 S1 (contract 4.1.4): 15 earned gems, flat; no coin price fields
			check("Christmas row: gems 15, no base / step / stepsMax, chance 1, qty 1-2", row.gems == 15 and row.base == nil and row.chance == 1
				and row.qty[1] == 1 and row.qty[2] == 2 and row.step == nil and row.stepsMax == nil)
			listEq("Christmas price (flat, gems)", { Shop.price("Christmas", 0, Tuning), Shop.price("Christmas", 1, Tuning),
				Shop.price("Christmas", 2, Tuning), Shop.price("Christmas", 20, Tuning), Shop.price("Christmas", 99, Tuning) },
				{ 15, 15, 15, 15, 15 })
		end
		check("Christmas row is not in SHOP_LADDER", table.find(Tuning.SHOP_LADDER or {}, "Christmas") == nil)
		-- M11 (B11, owner R11-1): no dates; it snows until the owner removes the snowfall line, the egg follows the snow
		local sf = Tuning.EVENTS and Tuning.EVENTS.snowfall
		check("Tuning.EVENTS.snowfall = { { 0, math.huge } } (open-ended)", type(sf) == "table" and #sf == 1 and sf[1][1] == 0
			and sf[1][2] == math.huge)
		check("Tuning.EVENTS.christmas = \"snowfall\" (alias)", Tuning.EVENTS and Tuning.EVENTS.christmas == "snowfall")
	end)

	---------------------------------------------------------------- M13P3 B72 Void Egg (contract section 4B)
	run("M13P3 B72 Void Egg", function()
		-- buildings
		eq("byTheme void has 7", #(Buildings.byTheme.void or {}), 7)
		for i, x in VOID do
			local id = x[1]
			local b = Buildings.byId[id]
			check("void " .. id .. " exists", b ~= nil)
			if b then
				check("void " .. id .. " name/theme/family/rarity exact (4B)", b.name == x[2] and b.theme == "void" and b.family == x[3]
					and b.rarity == x[4], string.format("%s %s %s %s", b.name, b.theme, b.family, b.rarity))
				eq("void " .. id .. " byTheme order", Buildings.byTheme.void[i], id)
				eq("void " .. id .. " art blender (void_v1 cottage, void_v2 the rest)", b.art, "blender")
				eq("void " .. id .. " tierTheme", b.tierTheme, "void")
				eq("void " .. id .. " not retired", b.retired, false)
				eq("void " .. id .. " not a wildcard", b.wildcard, false)
				eq("void " .. id .. " signature (theme-signature pattern; none on a Legendary)", b.signature,
					if x[4] == "Mythic" then "void_mythic" elseif x[4] == "Celestial" then "void_celestial" else nil)
				eq("void " .. id .. " maxHeight", b.maxHeight, HEIGHT[x[4]])
				eq("void " .. id .. " bookOf", Blueprint.bookOf(id), "void")
				eq("void " .. id .. " costFor (THEME_PICK_COST)", Blueprint.costFor(id, Tuning), Tuning.THEME_PICK_COST[x[4]])
				eq("void " .. id .. " eggFor", Eggs.eggFor(id), "void")
			end
		end
		check("void is neither a ladder, retired nor seasonal theme", table.find(Buildings.THEMES, "void") == nil
			and not Buildings.isRetiredTheme("void") and table.find(Buildings.EVENT_THEMES, "void") == nil)
		eq("themeName void", Buildings.themeName("void"), "Void")
		eq("topRarity void", Buildings.topRarity("void"), "Celestial")
		for _, r in { "Common", "Uncommon", "Rare" } do
			eq("no " .. r .. " in the Void theme", #Buildings.byThemeRarity("void", r), 0)
		end
		check("THEME_SIGNATURES void_mythic / void_celestial registered", Buildings.THEME_SIGNATURES.void_mythic ~= nil
			and Buildings.THEME_SIGNATURES.void_mythic.rarity == "Mythic" and Buildings.THEME_SIGNATURES.void_celestial ~= nil
			and Buildings.THEME_SIGNATURES.void_celestial.rarity == "Celestial")
		-- book (the existing stamp rules)
		check("void book: a book, in THEME_BOOKS, neither active nor retired", Blueprint.isBook("void") and not Blueprint.isRetiredBook("void")
			and table.find(Blueprint.ACTIVE_BOOKS, "void") == nil and table.find(Blueprint.THEME_BOOKS, "void") ~= nil)
		listEq("idsInBook void = the seven, catalogue order", Blueprint.idsInBook("void"), (function()
			local ids = {}
			for i, x in VOID do
				ids[i] = x[1]
			end
			return ids
		end)())
		-- egg
		local t = Eggs.types.void
		check("egg type void exists", t ~= nil)
		if not t then
			return
		end
		check("void: theme void, 180 s, first one 90 s, no event, not starter", t.theme == "void" and t.hatchSeconds == 180
			and t.firstHatchSeconds == 90 and t.event == nil and t.starter == false)
		eq("void hatch first", Eggs.hatchSeconds("void", false), 90)
		eq("void hatch later", Eggs.hatchSeconds("void", true), 180)
		check("void not retired, not active (not in RANDOM_ORDER), not a starter", not Eggs.isRetired("void")
			and not Eggs.isActive("void") and not Eggs.isStarter("void"))
		listEq("PREMIUM_ORDER", Eggs.PREMIUM_ORDER, { "void" })
		listEq("RANDOM_ORDER unchanged (the eight Standard eggs)", Eggs.RANDOM_ORDER, RANDOM_ORDER)
		eq("void firstKey", Eggs.firstKey("void"), "void")
		eq("void themeEgg", Eggs.themeEgg("void"), "void")
		eq("void nameOf", Eggs.nameOf("void"), "Void egg")
		eq("void topRarity", Eggs.topRarity("void"), "Celestial")
		local ws, ids, total = {}, {}, 0
		for i, e in t.weights do
			ws[i], ids[i] = e.weight, e.id
			total += e.weight
		end
		local wantW, wantIds = {}, {}
		for i, x in VOID do
			wantW[i], wantIds[i] = x[5], x[1]
		end
		listEq("void weights exactly 4B (220 x3, 120 x2, 50 x2)", ws, wantW)
		listEq("void weight ids = the seven, catalogue order", ids, wantIds)
		eq("void weights sum 1000", total, 1000)
		-- displayed odds = the weights
		local d = Eggs.displayOdds("void")
		local tenths, texts = {}, {}
		for i, row in d.byBuilding do
			tenths[i], texts[i] = row.tenths, row.text
		end
		listEq("void display odds by building = weights (tenths of a percent)", tenths, wantW)
		listEq("void display texts 22 / 22 / 22 / 12 / 12 / 5 / 5 %", texts, { "22%", "22%", "22%", "12%", "12%", "5%", "5%" })
		local byR = {}
		for _, r in d.byRarity do
			byR[r.rarity] = r.tenths
		end
		check("void display odds by rarity: Legendary 66 %, Mythic 24 %, Celestial 10 %, nothing below", byR.Legendary == 660
			and byR.Mythic == 240 and byR.Celestial == 100 and byR.Common == nil and byR.Uncommon == nil and byR.Rare == nil)
		-- 200,000 rolls: never below Legendary, never outside the theme
		local rand = makeLcg(72)
		local below, foreign, n = 0, 0, { Legendary = 0, Mythic = 0, Celestial = 0 }
		for _ = 1, ROLLS do
			local b = Buildings.byId[Eggs.roll("void", rand())]
			if b == nil or b.theme ~= "void" then
				foreign += 1
			elseif Buildings.rarityRank(b.rarity) < Buildings.rarityRank("Legendary") then
				below += 1
			else
				n[b.rarity] += 1
			end
		end
		eq("void 200k rolls: nothing below Legendary", below, 0)
		eq("void 200k rolls: never outside the Void theme", foreign, 0)
		check("void 200k rolls: every rarity reached", n.Legendary > 0 and n.Mythic > 0 and n.Celestial > 0)
		table.insert(lines, string.format("INFO void 200k rolls (seed 72): Legendary %d, Mythic %d, Celestial %d", n.Legendary, n.Mythic, n.Celestial))
		eq("roll void 0", Eggs.roll("void", 0), "void_stargazer_cottage")
		eq("roll void 0.9999999 -> the last Celestial", Eggs.roll("void", 0.9999999), "void_constellation_palace")
		-- the shop row, price ladder, income
		local row = Tuning.SHOP.Void
		-- M14 P3 S1 (contract 4.1.4): 60 earned gems, flat; no coin price fields
		check("Tuning.SHOP.Void = egg void, gems 60, no base / step / stepsMax, chance 1, qty 1-2, premium, Charter 1",
			type(row) == "table" and row.egg == "void" and row.gems == 60 and row.base == nil and row.chance == 1 and row.qty[1] == 1
				and row.qty[2] == 2 and row.step == nil and row.stepsMax == nil and row.vendor == "premium" and row.rebirths == 1
				and row.event == nil)
		local ladder = {}
		for k = 0, 12 do
			ladder[k + 1] = Shop.price("Void", k, Tuning)
		end
		listEq("Void price: 60 gems, flat", ladder, { 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60 })
		eq("Void price far out (flat)", Shop.price("Void", 1e6, Tuning), 60)
		check("Void row is not in SHOP_LADDER", table.find(Tuning.SHOP_LADDER, "Void") == nil)
		eq("THEME_INCOME.void", Tuning.THEME_INCOME.void, 60)
		-- the eight Standard rows and eggs exactly as in the lane base (lanes/m13b_void/base/src/shared: Tuning, Eggs)
		local BASE_ROWS = {
			Suburban = { "suburban", 20, 8, 10, 0 }, Contemporary = { "contemporary", 250, 5, 6, 0 },
			Cyberpunk = { "cyberpunk", 2000, 5, 6, 1 }, Victorian = { "victorian", 30000, 4, 6, 1 },
			ArtDeco = { "artdeco", 250000, 4, 5, 2 }, Medieval = { "medieval", 10000000, 3, 4, 2 },
			Japanese = { "japanese", 100000000, 3, 4, 3 }, Industrial = { "industrial", 5000000000, 2, 3, 3 },
		}
		local BASE_TIMES = { suburban = { 10, 5 }, contemporary = { 20, 10 }, cyberpunk = { 30, 15 }, victorian = { 45, 20 },
			artdeco = { 60, 30 }, medieval = { 90, 45 }, japanese = { 120, 60 }, industrial = { 150, 60 } }
		for key, w in BASE_ROWS do
			local r = Tuning.SHOP[key]
			check("Standard row " .. key .. " unchanged (egg, base, chance 1, qty, step 0.1 x 10, standard, tier)", r ~= nil
				and r.egg == w[1] and r.base == w[2] and r.chance == 1 and r.qty[1] == w[3] and r.qty[2] == w[4] and r.step == 0.1
				and r.stepsMax == 10 and r.vendor == "standard" and r.rebirths == w[5])
			local et = Eggs.types[w[1]]
			check("Standard egg " .. w[1] .. " hatch times unchanged", et.hatchSeconds == BASE_TIMES[w[1]][1]
				and et.firstHatchSeconds == BASE_TIMES[w[1]][2])
		end
	end)

	table.insert(lines, string.format("SUMMARY %d passed, %d failed", passed, failed))
	return { passed = passed, failed = failed, lines = lines }
end
