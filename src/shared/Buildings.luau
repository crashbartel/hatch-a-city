--!strict
-- Building catalogue and Neighbor Likes preferences (docs/ARCHITECTURE.md, Locked rules; docs/THEMES_PASS.md sections 1-2;
-- docs/SUBURBAN_PASS.md sections 1-3; docs/CATALOG_8EGGS.md has the full table). Owner: worker 4 (Suburban pass).
-- Every building is 1x1 (`footprint` exists so multi-cell can come later as data).
--
-- Suburban-pass themes (the ladder BEFORE the free-build pass; all but suburban are retired now, see below):
--   suburban      Classic Suburban   12 (4 Common, 4 Rare, 3 Legendary, 1 Mythic), all Home, Blender art
--   garden        Garden Park         the 5 classic Green buildings   (was theme "classic")
--   cottage       Cottage Lane        the 5 classic Home buildings    (was theme "classic")
--   marketstreet  Market Street       the 5 classic Shop buildings    (was theme "classic")
--   storybook     Storybook Village   8 (2 each Rare..Celestial), placeholder art this pass
--   wildwest      Wild West           8 (2 each Rare..Celestial)
--   modern        Modern              8 (2 each Rare..Celestial)
--   seaside       Seaside Boardwalk   8 (2 each Rare..Celestial), placeholder art this pass
-- "classic" is no longer a building's theme but stays a VIEW: byTheme.classic = the 15 original buildings (garden +
-- cottage + marketstreet, original catalogue order), isClassic(...) / isClassicTheme(...) answer "one of the original 15".
-- `tierTheme` is "classic" for those 15 (the City Level tier group they always had, so saved tier keys "classic:Common"
-- keep their meaning; docs/CATALOG_8EGGS.md "CityLevel") and the theme for everything else.
--
-- FREE-BUILD PASS (docs/FREEBUILD_PASS.md section 1, docs/CATALOG_FREEBUILD.md; worker 09): the shop ladder is now
--   suburban, contemporary ("Modern"), cyberpunk, victorian, artdeco, medieval, japanese, industrial  (Buildings.THEMES)
-- 70 new buildings (10 per new theme), 1x1, Blender art, signature "<theme>_mythic" / "<theme>_celestial" (one
-- parametric effect per theme: Buildings.THEME_SIGNATURES). The old shop themes garden, cottage, marketstreet,
-- storybook, wildwest, modern, seaside are RETIRED (Buildings.RETIRED_THEMES, THEME_RETIRED[theme], building.retired):
-- nothing is removed, ids / names / families / rarities / tierTheme / byTheme / byFamily of every existing building are
-- unchanged, they are simply no longer sold. Buildings.ALL_THEMES = THEMES then RETIRED_THEMES (every theme a building
-- can have). The retired `modern` theme is shown as "Modern Avenue" so it never reads the same as the new "Modern".
--
-- M10 SEASONAL theme (A25; models A24): christmas, 8 buildings xm_* (4 Common, 3 Rare, 1 Legendary), 1x1, Blender
-- art, no signature, order positions 130..137. Buildings.EVENT_THEMES; NOT retired (building.retired = false) and NOT in
-- THEMES (the shop ladder): its egg is sold only while the event of the same name is on. ALL_THEMES = THEMES, then
-- RETIRED_THEMES, then EVENT_THEMES. An EVENT_THEMES id is also its event name (Tuning.EVENTS) and its book key.
--
-- One rarity ladder: Common < Uncommon < Rare < Legendary < Mythic < Celestial.
-- Neighbor Likes: every building has a family (Home/Green/Shop) and uses the classic family like-rules
-- (Home likes Green + Shop; Green likes Home; Shop likes Home). WILDCARDS: only the classic Rares (clocktower_manor,
-- rainbow_fountain, grand_market_hall) are wildcards; nothing from any other theme ever is (docs/THEMES_SIM.md, "Wildcards").
--
-- Views (callers must pick the right one):
--   byFamily[family]   CLASSIC ONLY (5 ids each, unchanged): the classic Blueprint books, the classic eggs, Hud's book.
--   byFamilyAll[family] every building of that family, all themes (Neighbor Likes counts, wishes about families).
--   byTheme[theme]      ids of one theme in catalogue order (+ byTheme.classic = the union of the three classic themes);
--                       byThemeRarity(theme, rarity) -> ids.
--   order               every id: the 15 classics first (original order), then wildwest, modern, suburban, storybook,
--                       seaside, then the free-build themes in ladder order (positions 60..129) (stable UI lists;
--                       appended, so old positions never move).
--
-- Data note: classic rows keep the 4-string form `{ id, name, family, rarity }` because tools/economy_sim.py reads them
-- with a regex (it models the classic economy only); every other row is 6 strings (tools/themes_sim.py reads those).
-- Do not add a 4-string row for anything that is not one of the original 15.

export type Building = {
	id: string,
	name: string,
	theme: string,
	tierTheme: string,
	family: string,
	rarity: string,
	likes: { string },
	wildcard: boolean,
	footprint: { number },
	maxHeight: number,
	signature: string?,
	art: string, -- "blender" | "placeholder"
	retired: boolean, -- true when its theme is in RETIRED_THEMES (no longer sold; still owned, placed, hatched, picked)
	decor: boolean, -- M13 B40 (D5): a decoration (no Neighbor Likes given or received)
}

local FAMILIES: { string } = { "Home", "Green", "Shop" }
-- the one rarity ladder, lowest first; RARITY_RANK[r] = position (1..6)
local RARITIES: { string } = { "Common", "Uncommon", "Rare", "Legendary", "Mythic", "Celestial" }
local RARITY_RANK: { [string]: number } = {}
for i, r in RARITIES do
	RARITY_RANK[r] = i
end

-- shop ladder order (cheapest egg first; free-build pass, docs/FREEBUILD_PASS.md section 1); player names
local THEMES: { string } = { "suburban", "contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial" }
-- retired shop themes (old ladder order); never deleted, only no longer sold
local RETIRED_THEMES: { string } = { "garden", "cottage", "marketstreet", "storybook", "wildwest", "modern", "seaside" }
-- seasonal themes (M10): the egg is sold only while the event is on; owned buildings work all year
local EVENT_THEMES: { string } = { "christmas" }
-- M13P3 B72: premium themes (the Void Egg at the Premium vendor, after Charter 1): not the ladder, not retired, no event
local PREMIUM_THEMES: { string } = { "void" }
local ALL_THEMES: { string } = table.clone(THEMES)
for _, list in { RETIRED_THEMES, EVENT_THEMES, PREMIUM_THEMES } do
	for _, th in list do
		table.insert(ALL_THEMES, th)
	end
end
local THEME_RETIRED: { [string]: boolean } = {}
for _, th in RETIRED_THEMES do
	THEME_RETIRED[th] = true
end
local THEME_NAME: { [string]: string } = {
	suburban = "Classic Suburban",
	contemporary = "Modern",
	cyberpunk = "Cyberpunk",
	victorian = "Victorian",
	artdeco = "Art Deco",
	medieval = "Medieval Fantasy",
	japanese = "Traditional Japanese",
	industrial = "Industrial",
	-- retired
	garden = "Garden Park",
	cottage = "Cottage Lane",
	marketstreet = "Market Street",
	storybook = "Storybook Village",
	wildwest = "Wild West",
	modern = "Modern Avenue", -- was "Modern"; renamed so it never collides with the new contemporary theme
	seaside = "Seaside Boardwalk",
	-- seasonal
	christmas = "Christmas",
	-- premium
	void = "Void",
	classic = "Classic", -- the union view (old saves / old callers)
}
-- [theme] = position in ALL_THEMES (shop ladder 1..8, then the retired themes 9..15, then seasonal 16..)
local THEME_RANK: { [string]: number } = {}
for i, th in ALL_THEMES do
	THEME_RANK[th] = i
end
-- the original 15 buildings: classic family -> its theme (and back)
local CLASSIC_THEME_BY_FAMILY: { [string]: string } = { Green = "garden", Home = "cottage", Shop = "marketstreet" }
local CLASSIC_FAMILY_BY_THEME: { [string]: string } = { garden = "Green", cottage = "Home", marketstreet = "Shop" }
local CLASSIC_THEMES: { string } = { "garden", "cottage", "marketstreet" }

local FAMILY_LIKES: { [string]: { string } } = {
	Home = { "Green", "Shop" },
	Green = { "Home" },
	Shop = { "Home" },
}

-- Model envelope height in studs (themes contract: Rare <= 11, Legendary <= 15, Mythic <= 19, Celestial <= 27).
-- The themes contract set no Common/Uncommon limit; classic Common/Uncommon share the Rare envelope (11).
local MAX_HEIGHT: { [string]: number } = {
	Common = 11,
	Uncommon = 11,
	Rare = 11,
	Legendary = 15,
	Mythic = 19,
	Celestial = 27,
}
-- per-theme overrides (Suburban contract section 2: Common <= 8; free-build contract section 4: Common 8 for every new
-- theme, the other rarities equal MAX_HEIGHT above: Rare 11, Legendary 15, Mythic 19, Celestial 27)
local MAX_HEIGHT_BY_THEME: { [string]: { [string]: number } } = {
	suburban = { Common = 8 },
	contemporary = { Common = 8 },
	cyberpunk = { Common = 8 },
	victorian = { Common = 8 },
	artdeco = { Common = 8 },
	medieval = { Common = 8 },
	japanese = { Common = 8 },
	industrial = { Common = 8 },
	christmas = { Common = 8 },
}

-- classic: id, display name, family, rarity
local DEFS: { { string } } = {
	{ "cozy_cottage", "Cozy Cottage", "Home", "Common" },
	{ "brick_rowhouse", "Brick Rowhouse", "Home", "Common" },
	{ "blue_townhouse", "Blue Townhouse", "Home", "Uncommon" },
	{ "treehouse_flat", "Treehouse Flat", "Home", "Uncommon" },
	{ "clocktower_manor", "Clocktower Manor", "Home", "Rare" },

	{ "oak_tree", "Oak Tree", "Green", "Common" },
	{ "flower_garden", "Flower Garden", "Green", "Common" },
	{ "lily_pond", "Lily Pond", "Green", "Uncommon" },
	{ "topiary_arch", "Topiary Arch", "Green", "Uncommon" },
	{ "rainbow_fountain", "Rainbow Fountain", "Green", "Rare" },

	{ "corner_bakery", "Corner Bakery", "Shop", "Common" },
	{ "fruit_stand", "Fruit Stand", "Shop", "Common" },
	{ "book_nook", "Book Nook", "Shop", "Uncommon" },
	{ "ice_cream_parlor", "Ice Cream Parlor", "Shop", "Uncommon" },
	{ "grand_market_hall", "Grand Market Hall", "Shop", "Rare" },
}

-- classic buildings that already have Blender art (the rest are placeholders until their art lands)
local CLASSIC_BLENDER: { [string]: boolean } = {
	cozy_cottage = true,
	oak_tree = true,
	corner_bakery = true,
}

-- M13 B40 (D5): decorations. They give and receive no Neighbor Likes (Buildings.likes), keep their income (rarity x
-- theme), and stay buildings everywhere else (placing, storing, City XP, families). New goals never need one as the
-- liked partner (Wishes.generate).
local DECOR_IDS: { [string]: boolean } = {
	oak_tree = true, flower_garden = true, lily_pond = true, topiary_arch = true, rainbow_fountain = true,
	st_wishing_well = true, st_hedge_maze = true, ss_tide_pool_park = true, ss_kite_dunes = true,
}

-- art per (non-classic) theme
local ART_BY_THEME: { [string]: string } = {
	wildwest = "blender",
	modern = "blender",
	suburban = "blender",
	storybook = "blender",
	seaside = "blender",
	contemporary = "blender",
	cyberpunk = "blender",
	victorian = "blender",
	artdeco = "blender",
	medieval = "blender",
	japanese = "blender",
	industrial = "blender",
	christmas = "blender",
	void = "blender", -- M13P3 B72: void_v1 (cottage) + void_v2 (the other six), studio/ImportVoid.luau
}

-- themed (ids final): id, display name, theme, family, rarity, signature ("" = none).
-- Storybook / Seaside Mythic and Celestial use the generic signature moments "mythic" / "celestial" (Fx fallbacks
-- signature_mythic / signature_celestial; Signature.entryFor builds a generic entry from the rarity).
local THEMED_DEFS: { { string } } = {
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

	{ "sb_porch_bungalow", "Porchlight Bungalow", "suburban", "Home", "Common", "" },
	{ "sb_cape_cottage", "Cape Cottage", "suburban", "Home", "Common", "" },
	{ "sb_maple_ranch", "Maple Ranch", "suburban", "Home", "Common", "" },
	{ "sb_twin_gable", "Twin Gable Duplex", "suburban", "Home", "Common", "" },
	{ "sb_foursquare", "Craftsman Foursquare", "suburban", "Home", "Rare", "" },
	{ "sb_stone_cottage", "Stone Chimney Cottage", "suburban", "Home", "Rare", "" },
	{ "sb_garden_colonial", "Garden Colonial", "suburban", "Home", "Rare", "" },
	{ "sb_dormer_house", "Blue Dormer House", "suburban", "Home", "Rare", "" },
	{ "sb_wraparound", "Wraparound Porch House", "suburban", "Home", "Legendary", "" },
	{ "sb_turret_house", "Turret Corner House", "suburban", "Home", "Legendary", "" },
	{ "sb_stonegate_lodge", "Stonegate Lodge", "suburban", "Home", "Legendary", "" },
	{ "sb_lantern_estate", "Lantern Hill Estate", "suburban", "Home", "Mythic", "estate_lights" },

	{ "st_toadstool_cottage", "Toadstool Cottage", "storybook", "Home", "Rare", "" },
	{ "st_teapot_tearoom", "Teapot Tea Room", "storybook", "Shop", "Rare", "" },
	{ "st_boot_house", "Button Boot House", "storybook", "Home", "Legendary", "" },
	{ "st_wishing_well", "Wishing Well Green", "storybook", "Green", "Legendary", "" },
	{ "st_cuckoo_clock_shop", "Cuckoo Clock Shop", "storybook", "Shop", "Mythic", "mythic" },
	{ "st_hedge_maze", "Hedge Maze Garden", "storybook", "Green", "Mythic", "mythic" },
	{ "st_beanstalk_house", "Beanstalk Sky House", "storybook", "Home", "Celestial", "celestial" },
	{ "st_starlight_library", "Starlight Library", "storybook", "Shop", "Celestial", "celestial" },

	{ "ss_beach_hut", "Striped Beach Hut", "seaside", "Home", "Rare", "" },
	{ "ss_shell_shop", "Seashell Shop", "seaside", "Shop", "Rare", "" },
	{ "ss_boathouse", "Blue Boathouse", "seaside", "Home", "Legendary", "" },
	{ "ss_tide_pool_park", "Tide Pool Park", "seaside", "Green", "Legendary", "" },
	{ "ss_carousel_pier", "Carousel Pier", "seaside", "Shop", "Mythic", "mythic" },
	{ "ss_kite_dunes", "Kite Hill Dunes", "seaside", "Green", "Mythic", "mythic" },
	{ "ss_ferris_wheel", "Sunset Ferris Wheel", "seaside", "Shop", "Celestial", "celestial" },
	{ "ss_coral_lighthouse", "Coral Star Lighthouse", "seaside", "Home", "Celestial", "celestial" },

	-- free-build pass (docs/FREEBUILD_PASS.md section 1; ids and rarities final, names polishable <= 24 chars):
	-- signature "<theme>_mythic" / "<theme>_celestial" = one parametric themed effect (THEME_SIGNATURES)
	{ "ct_glass_bungalow", "Glass Bungalow", "contemporary", "Home", "Common", "" },
	{ "ct_cube_house", "Cube House", "contemporary", "Home", "Common", "" },
	{ "ct_courtyard_home", "Courtyard Home", "contemporary", "Home", "Common", "" },
	{ "ct_cantilever_villa", "Cantilever Villa", "contemporary", "Home", "Rare", "" },
	{ "ct_skyline_duplex", "Skyline Duplex", "contemporary", "Home", "Rare", "" },
	{ "ct_garden_pavilion", "Garden Pavilion", "contemporary", "Green", "Rare", "" },
	{ "ct_terrace_tower", "Terrace Tower", "contemporary", "Home", "Legendary", "" },
	{ "ct_infinity_residence", "Infinity Residence", "contemporary", "Home", "Legendary", "" },
	{ "ct_atrium_lofts", "Atrium Gallery Lofts", "contemporary", "Shop", "Legendary", "" },
	{ "ct_skygarden_tower", "Skygarden Tower", "contemporary", "Green", "Mythic", "contemporary_mythic" },

	{ "cy_noodle_bar", "Neon Noodle Bar", "cyberpunk", "Shop", "Common", "" },
	{ "cy_capsule_flat", "Capsule Flat", "cyberpunk", "Home", "Common", "" },
	{ "cy_arcade_corner", "Pixel Arcade Corner", "cyberpunk", "Shop", "Common", "" },
	{ "cy_holo_market", "Holo Market", "cyberpunk", "Shop", "Rare", "" },
	{ "cy_stack_apartments", "Stack Apartments", "cyberpunk", "Home", "Rare", "" },
	{ "cy_neon_garage", "Neon Garage Loft", "cyberpunk", "Home", "Rare", "" },
	{ "cy_data_spire", "Data Spire", "cyberpunk", "Home", "Legendary", "" },
	{ "cy_skybridge_block", "Skybridge Block", "cyberpunk", "Home", "Legendary", "" },
	{ "cy_synth_club", "Synthwave Dance Hall", "cyberpunk", "Shop", "Legendary", "" },
	{ "cy_arcology_core", "Arcology Biodome", "cyberpunk", "Green", "Mythic", "cyberpunk_mythic" },

	{ "vc_painted_cottage", "Painted Lady Cottage", "victorian", "Home", "Common", "" },
	{ "vc_row_house", "Gaslight Row House", "victorian", "Home", "Common", "" },
	{ "vc_gabled_manor", "Gabled Manor", "victorian", "Home", "Rare", "" },
	{ "vc_tea_parlor", "Lace Tea Parlor", "victorian", "Shop", "Rare", "" },
	{ "vc_widow_walk_house", "Captain's Walk House", "victorian", "Home", "Rare", "" },
	{ "vc_turret_mansion", "Turret Mansion", "victorian", "Home", "Legendary", "" },
	{ "vc_clock_conservatory", "Clock Conservatory", "victorian", "Green", "Legendary", "" },
	{ "vc_raven_tower_house", "Raven Tower House", "victorian", "Home", "Mythic", "victorian_mythic" },
	{ "vc_moonlit_manor", "Moonlit Manor", "victorian", "Home", "Mythic", "victorian_mythic" },
	{ "vc_star_observatory", "Starglass Observatory", "victorian", "Green", "Celestial", "victorian_celestial" },

	{ "ad_corner_diner", "Chrome Corner Diner", "artdeco", "Shop", "Common", "" },
	{ "ad_brass_flats", "Brass Flats", "artdeco", "Home", "Common", "" },
	{ "ad_cinema_palace", "Cinema Palace", "artdeco", "Shop", "Rare", "" },
	{ "ad_zigzag_apartments", "Zigzag Apartments", "artdeco", "Home", "Rare", "" },
	{ "ad_sunburst_bank", "Sunburst Bank", "artdeco", "Shop", "Rare", "" },
	{ "ad_stepped_tower", "Stepped Tower", "artdeco", "Home", "Legendary", "" },
	{ "ad_grand_hotel", "Grand Deco Hotel", "artdeco", "Home", "Legendary", "" },
	{ "ad_sunray_spire", "Sunray Spire", "artdeco", "Home", "Mythic", "artdeco_mythic" },
	{ "ad_golden_terminal", "Golden Terminal", "artdeco", "Shop", "Mythic", "artdeco_mythic" },
	{ "ad_crown_tower", "Crown Tower", "artdeco", "Home", "Celestial", "artdeco_celestial" },

	{ "mv_timber_cottage", "Timber Cottage", "medieval", "Home", "Common", "" },
	{ "mv_cobble_bakery", "Cobblestone Bakery", "medieval", "Shop", "Common", "" },
	{ "mv_blacksmith_forge", "Blacksmith Forge", "medieval", "Shop", "Rare", "" },
	{ "mv_market_hall", "Old Market Hall", "medieval", "Shop", "Rare", "" },
	{ "mv_mill_house", "Waterwheel Mill", "medieval", "Green", "Rare", "" },
	{ "mv_guild_tower", "Guild Tower", "medieval", "Home", "Legendary", "" },
	{ "mv_stone_keep", "Stone Keep", "medieval", "Home", "Legendary", "" },
	{ "mv_wizard_spire", "Wizard Spire", "medieval", "Home", "Mythic", "medieval_mythic" },
	{ "mv_gatehouse_castle", "Gatehouse Castle", "medieval", "Home", "Mythic", "medieval_mythic" },
	{ "mv_skyhold_castle", "Skyhold Castle", "medieval", "Home", "Celestial", "medieval_celestial" },

	{ "jp_machiya_house", "Machiya Townhouse", "japanese", "Home", "Common", "" },
	{ "jp_tea_stall", "Tea Stall", "japanese", "Shop", "Common", "" },
	{ "jp_bamboo_teahouse", "Bamboo Teahouse", "japanese", "Green", "Rare", "" },
	{ "jp_ryokan_inn", "Ryokan Inn", "japanese", "Home", "Rare", "" },
	{ "jp_lantern_shop", "Lantern Shop", "japanese", "Shop", "Rare", "" },
	{ "jp_garden_villa", "Garden Villa", "japanese", "Home", "Legendary", "" },
	{ "jp_three_tier_pagoda", "Three-Tier Pagoda", "japanese", "Home", "Legendary", "" },
	{ "jp_blossom_castle", "Blossom Castle", "japanese", "Home", "Mythic", "japanese_mythic" },
	{ "jp_lake_pavilion", "Lake Pavilion", "japanese", "Green", "Mythic", "japanese_mythic" },
	{ "jp_sky_pagoda", "Sky Pagoda", "japanese", "Home", "Celestial", "japanese_celestial" },

	{ "in_brick_workshop", "Brick Workshop", "industrial", "Shop", "Common", "" },
	{ "in_loading_dock", "Loading Dock Gardens", "industrial", "Green", "Common", "" },
	{ "in_sawtooth_factory", "Sawtooth Factory Lofts", "industrial", "Home", "Rare", "" },
	{ "in_water_tower_lofts", "Water Tower Lofts", "industrial", "Home", "Rare", "" },
	{ "in_boiler_house", "Boiler House", "industrial", "Home", "Rare", "" },
	{ "in_gasworks_studio", "Gasworks Studio Lofts", "industrial", "Home", "Legendary", "" },
	{ "in_concrete_library", "Concrete Library", "industrial", "Shop", "Legendary", "" },
	{ "in_smokestack_foundry", "Smokestack Foundry", "industrial", "Shop", "Mythic", "industrial_mythic" },
	{ "in_crane_yard", "Crane Yard Park", "industrial", "Green", "Mythic", "industrial_mythic" },
	{ "in_monolith_powerhouse", "Monolith Powerhouse", "industrial", "Home", "Celestial", "industrial_celestial" },

	-- M10 seasonal (A24 models, art/export/christmas_v1; ids, names, families, rarities: A24 section 2): no signature
	{ "xm_cocoa_stand", "Cocoa Stand", "christmas", "Shop", "Common", "" },
	{ "xm_gingerbread_bakery", "Gingerbread Bakery", "christmas", "Shop", "Common", "" },
	{ "xm_tree_lot", "Tree Lot", "christmas", "Green", "Common", "" },
	{ "xm_skate_hut", "Skating Hut", "christmas", "Green", "Common", "" },
	{ "xm_toy_workshop", "Toy Workshop", "christmas", "Shop", "Rare", "" },
	{ "xm_post_office", "Parcel Post Office", "christmas", "Shop", "Rare", "" },
	{ "xm_clock_tower", "Wreath Clock Tower", "christmas", "Green", "Rare", "" },
	{ "xm_grand_lodge", "Evergreen Lodge", "christmas", "Home", "Legendary", "" },

	-- M13P3 B72 Void Egg (contract section 4B; owner-approved): Legendary / Mythic / Celestial only. Void Legendaries
	-- reveal with HatchTierVoid (build pieces); Mythic / Celestial use the theme-signature pattern (no SignatureData
	-- entry: Signature plays the generic moment of the rarity)
	{ "void_stargazer_cottage", "Stargazer Cottage", "void", "Home", "Legendary", "" },
	{ "void_comet_bakery", "Comet Bakery", "void", "Shop", "Legendary", "" },
	{ "void_moonwell_garden", "Moonwell Garden", "void", "Green", "Legendary", "" },
	{ "void_orrery_tower", "Orrery Tower", "void", "Home", "Mythic", "void_mythic" },
	{ "void_nebula_conservatory", "Nebula Conservatory", "void", "Green", "Mythic", "void_mythic" },
	{ "void_eclipse_observatory", "Eclipse Observatory", "void", "Green", "Celestial", "void_celestial" },
	{ "void_constellation_palace", "Constellation Palace", "void", "Home", "Celestial", "void_celestial" },

	-- M14 Part 4 (contract section 5b, docs/m14/D2_new_buildings_list.md): 4 new per shop egg (2 Common, 2 Rare; Shop
	-- and Green only), catalogue positions 145..176. Art: art/export/<theme>_v2, imported by studio/ImportBuildingsV2.luau
	-- with studio/<Theme>ManifestV2.luau; until a model is imported the client falls back to a placeholder.
	{ "sb_pizza_corner", "Pizza Corner", "suburban", "Shop", "Common", "" },
	{ "sb_playground", "Playground Park", "suburban", "Green", "Common", "" },
	{ "sb_pet_shop", "Corner Pet Shop", "suburban", "Shop", "Rare", "" },
	{ "sb_ball_field", "Little Ball Field", "suburban", "Green", "Rare", "" },

	{ "ct_juice_bar", "Juice Bar", "contemporary", "Shop", "Common", "" },
	{ "ct_sculpture_lawn", "Sculpture Lawn", "contemporary", "Green", "Common", "" },
	{ "ct_music_shop", "Music Shop", "contemporary", "Shop", "Rare", "" },
	{ "ct_skate_park", "Skate Park", "contemporary", "Green", "Rare", "" },

	{ "cy_vending_nook", "Vending Nook", "cyberpunk", "Shop", "Common", "" },
	{ "cy_neon_grove", "Neon Grove", "cyberpunk", "Green", "Common", "" },
	{ "cy_robo_repair", "Robo Repair Shop", "cyberpunk", "Shop", "Rare", "" },
	{ "cy_glow_garden", "Glow Garden", "cyberpunk", "Green", "Rare", "" },

	{ "vc_sweet_shop", "Sweet Shop", "victorian", "Shop", "Common", "" },
	{ "vc_croquet_lawn", "Croquet Lawn", "victorian", "Green", "Common", "" },
	{ "vc_hat_shop", "Top Hat Shop", "victorian", "Shop", "Rare", "" },
	{ "vc_bandstand", "Bandstand Green", "victorian", "Green", "Rare", "" },

	{ "ad_radio_corner", "Radio Corner", "artdeco", "Shop", "Common", "" },
	{ "ad_palm_court", "Palm Court", "artdeco", "Green", "Common", "" },
	{ "ad_radiant_garden", "Radiant Garden", "artdeco", "Green", "Rare", "" },
	{ "ad_aviary", "Aviary Garden", "artdeco", "Green", "Rare", "" },

	{ "mv_cloth_stall", "Cloth Stall", "medieval", "Shop", "Common", "" },
	{ "mv_maypole_green", "Maypole Green", "medieval", "Green", "Common", "" },
	{ "mv_potion_shop", "Potion Shop", "medieval", "Shop", "Rare", "" },
	{ "mv_apple_orchard", "Apple Orchard", "medieval", "Green", "Rare", "" },

	{ "jp_pottery_stall", "Pottery Stall", "japanese", "Shop", "Common", "" },
	{ "jp_rock_garden", "Rock Garden", "japanese", "Green", "Common", "" },
	{ "jp_umbrella_shop", "Umbrella Shop", "japanese", "Shop", "Rare", "" },
	{ "jp_wisteria_arbor", "Wisteria Arbor", "japanese", "Green", "Rare", "" },

	{ "in_food_truck_yard", "Food Truck Yard", "industrial", "Shop", "Common", "" },
	{ "in_canal_towpath", "Canal Towpath", "industrial", "Green", "Common", "" },
	{ "in_container_shops", "Container Shops", "industrial", "Shop", "Rare", "" },
	{ "in_rail_trail", "Rail Trail Park", "industrial", "Green", "Rare", "" },
}

-- the shared fallback signature moments (several buildings may use them; every other signature name is one building's)
local GENERIC_SIGNATURES: { [string]: string } = { mythic = "Mythic", celestial = "Celestial" }
-- the per-theme parametric moments of the free-build themes: [signature] = {theme, rarity}; shared by every building of
-- that theme and rarity (worker 21 renders one themed effect per entry). Filled from THEMED_DEFS below.
local THEME_SIGNATURES: { [string]: { theme: string, rarity: string } } = {}

local byId: { [string]: Building } = {}
local byFamily: { [string]: { string } } = {} -- classic only
local byFamilyAll: { [string]: { string } } = {}
local byTheme: { [string]: { string } } = {}
local order: { string } = {}

for _, family in FAMILIES do
	byFamily[family] = {}
	byFamilyAll[family] = {}
end
for _, theme in ALL_THEMES do
	byTheme[theme] = {}
end
byTheme.classic = {} -- union view of garden + cottage + marketstreet (original catalogue order)

local function isClassicTheme(theme: any): boolean
	return theme == "classic" or (type(theme) == "string" and CLASSIC_FAMILY_BY_THEME[theme] ~= nil)
end

local function add(id: string, name: string, theme: string, family: string, rarity: string, signature: string?, art: string)
	assert(byId[id] == nil, "duplicate building id " .. id)
	assert(FAMILY_LIKES[family] ~= nil, "bad family for " .. id)
	assert(RARITY_RANK[rarity] ~= nil, "bad rarity for " .. id)
	assert(byTheme[theme] ~= nil and theme ~= "classic", "bad theme for " .. id)
	local classic = isClassicTheme(theme)
	-- classic Rares are wildcards; nothing else is (see the header)
	local wildcard = classic and rarity == "Rare"
	local likes: { string } = table.clone(if wildcard then FAMILIES else FAMILY_LIKES[family])
	local over = MAX_HEIGHT_BY_THEME[theme]
	byId[id] = {
		id = id,
		name = name,
		theme = theme,
		tierTheme = if classic then "classic" else theme,
		family = family,
		rarity = rarity,
		likes = likes,
		wildcard = wildcard,
		footprint = { 1, 1 },
		maxHeight = (over and over[rarity]) or MAX_HEIGHT[rarity],
		signature = signature,
		art = art,
		retired = THEME_RETIRED[theme] == true,
		decor = DECOR_IDS[id] == true, -- M13 B40 (D5)
	}
	if classic then
		table.insert(byFamily[family], id)
		table.insert(byTheme.classic, id)
	end
	table.insert(byFamilyAll[family], id)
	table.insert(byTheme[theme], id)
	table.insert(order, id)
end

for _, d in DEFS do
	add(d[1], d[2], CLASSIC_THEME_BY_FAMILY[d[3]], d[3], d[4], nil, if CLASSIC_BLENDER[d[1]] then "blender" else "placeholder")
end
for _, d in THEMED_DEFS do
	local sig: string? = if d[6] ~= "" then d[6] else nil
	-- art: "blender" for wildwest / modern / suburban (meshes from art/blender/hac_<theme>_v1*); "placeholder" for
	-- storybook / seaside (studio/BuildPlaceholders.luau). Until a model is imported the client must still fall back to
	-- a placeholder when Assets.Buildings/<id> is missing.
	local art = ART_BY_THEME[d[3]]
	assert(art ~= nil, "no art kind for theme " .. d[3])
	add(d[1], d[2], d[3], d[4], d[5], sig, art)
	-- "<theme>_mythic" / "<theme>_celestial": the theme's parametric signature moment
	if sig ~= nil and sig == d[3] .. "_" .. string.lower(d[5]) then
		THEME_SIGNATURES[sig] = { theme = d[3], rarity = d[5] }
	end
end

local Buildings = {
	FAMILIES = FAMILIES,
	RARITIES = RARITIES, -- ordered ladder, lowest first
	RARITY_RANK = RARITY_RANK,
	THEMES = THEMES, -- ACTIVE shop ladder order, 8 (no "classic": that is a view, byTheme.classic)
	RETIRED_THEMES = RETIRED_THEMES, -- the 7 old shop themes, no longer sold (old ladder order)
	EVENT_THEMES = EVENT_THEMES, -- M10 seasonal themes (christmas): egg sold only while the event is on
	PREMIUM_THEMES = PREMIUM_THEMES, -- M13P3 B72: { "void" }, sold by the Premium vendor
	ALL_THEMES = ALL_THEMES, -- THEMES, RETIRED_THEMES, EVENT_THEMES: every theme a building can have (collection / books views)
	THEME_RETIRED = THEME_RETIRED, -- [theme] = true for a retired theme
	THEME_NAME = THEME_NAME, -- [theme] = player name ("Garden Park")
	THEME_RANK = THEME_RANK, -- [theme] = position in ALL_THEMES (1..8 = shop ladder)
	THEME_SIGNATURES = THEME_SIGNATURES, -- [signature] = {theme, rarity} for "<theme>_mythic" / "<theme>_celestial"
	CLASSIC_THEMES = CLASSIC_THEMES, -- { "garden", "cottage", "marketstreet" }
	CLASSIC_THEME_BY_FAMILY = CLASSIC_THEME_BY_FAMILY, -- Green -> garden, Home -> cottage, Shop -> marketstreet
	CLASSIC_FAMILY_BY_THEME = CLASSIC_FAMILY_BY_THEME, -- garden -> Green, ...
	GENERIC_SIGNATURES = GENERIC_SIGNATURES, -- [signature] = the rarity it belongs to
	MAX_HEIGHT = MAX_HEIGHT,
	MAX_HEIGHT_BY_THEME = MAX_HEIGHT_BY_THEME,
	byId = byId,
	byFamily = byFamily, -- CLASSIC ONLY, unchanged
	byFamilyAll = byFamilyAll,
	byTheme = byTheme, -- + byTheme.classic (union of the three classic themes)
	order = order, -- catalogue order, for stable UI lists
}

function Buildings.get(id: string): Building?
	return byId[id]
end

function Buildings.isBuilding(id: string): boolean
	return byId[id] ~= nil
end

-- 1 (Common) .. 6 (Celestial); 0 for anything else.
function Buildings.rarityRank(rarity: string?): number
	return if type(rarity) == "string" then (RARITY_RANK[rarity] or 0) else 0
end

-- M14 Part 4 (contract 5b, review F4): an odds list in rarity order (lowest first), then the given order within a
-- rarity. Entries are tables with `rarity` (the Shop's byBuilding rows) or only `id` (state.odds rows: the rarity is
-- read from the catalogue). An unknown rarity sorts with the Commons. Returns a FRESH list: the server's list (roll-table
-- order) is never reordered in place. Used by the Shop's "By building" list and the Book's "Odds" view.
function Buildings.sortedByRarity(list: { any }): { any }
	local out = {}
	for i, e in list do
		local r = if type(e) == "table" then (e.rarity or (byId[e.id] and byId[e.id].rarity)) else nil
		table.insert(out, { e = e, i = i, r = math.max(1, Buildings.rarityRank(r)) })
	end
	table.sort(out, function(x, y)
		if x.r ~= y.r then
			return x.r < y.r
		end
		return x.i < y.i
	end)
	for k, x in out do
		out[k] = x.e
	end
	return out
end

-- The building's theme ("garden", "suburban", ...), or nil for an unknown id.
function Buildings.themeOf(id: string): string?
	local b = byId[id]
	return if b then b.theme else nil
end

-- "classic" (the old union name) or one of garden / cottage / marketstreet.
function Buildings.isClassicTheme(theme: any): boolean
	return isClassicTheme(theme)
end

-- One of the original 15 buildings? Takes an id or a Building.
function Buildings.isClassic(idOrB: any): boolean
	local b = if type(idOrB) == "string" then byId[idOrB] else idOrB
	return type(b) == "table" and isClassicTheme(b.theme)
end

-- A retired (no longer sold) theme? Takes a theme id; false for active, unknown and "classic".
function Buildings.isRetiredTheme(theme: any): boolean
	return type(theme) == "string" and THEME_RETIRED[theme] == true
end

-- A building of a retired theme? Takes an id or a Building; false for unknown ids.
function Buildings.isRetired(idOrB: any): boolean
	local b = if type(idOrB) == "string" then byId[idOrB] else idOrB
	return type(b) == "table" and b.retired == true
end

-- Player name of a theme ("Garden Park"); the id itself for an unknown theme.
function Buildings.themeName(theme: any): string
	return THEME_NAME[theme] or tostring(theme)
end

-- Ids of one theme and rarity, catalogue order (a fresh table; empty when none).
function Buildings.byThemeRarity(theme: string, rarity: string): { string }
	local out: { string } = {}
	for _, id in byTheme[theme] or {} do
		if byId[id].rarity == rarity then
			table.insert(out, id)
		end
	end
	return out
end

-- Highest rarity in a theme ("Mythic" for suburban), or nil for an unknown / empty theme.
function Buildings.topRarity(theme: string): string?
	local best: string? = nil
	for _, id in byTheme[theme] or {} do
		local r = byId[id].rarity
		if best == nil or RARITY_RANK[r] > RARITY_RANK[best :: string] then
			best = r
		end
	end
	return best
end

-- The theme's showpiece: its highest-rarity building (first in catalogue order), for the "working toward" silhouette.
function Buildings.topBuilding(theme: string): string?
	local bestId: string? = nil
	for _, id in byTheme[theme] or {} do
		if bestId == nil or RARITY_RANK[byId[id].rarity] > RARITY_RANK[byId[bestId :: string].rarity] then
			bestId = id
		end
	end
	return bestId
end

function Buildings.likesFamily(b: Building, family: string): boolean
	for _, f in b.likes do
		if f == family then
			return true
		end
	end
	return false
end

-- Does building `b` like neighbour `other`? A wildcard neighbour is liked by everyone.
function Buildings.likes(b: Building, other: Building): boolean
	if b.decor or other.decor then
		return false -- M13 B40 (D5): a decoration gives and receives no Likes
	end
	return other.wildcard or Buildings.likesFamily(b, other.family)
end

return Buildings
