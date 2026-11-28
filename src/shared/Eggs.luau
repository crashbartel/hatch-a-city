--!strict
-- Egg types, weights and hatch times (docs/ARCHITECTURE.md, Locked rules; docs/THEMES_PASS.md section 4;
-- docs/SUBURBAN_PASS.md section 1; docs/CATALOG_8EGGS.md). Owner: worker 4 (Suburban pass).
-- `roll`, `odds` and `displayOdds` read the same `weights` table, so displayed odds can never drift from the roll.
--
-- FREE-BUILD PASS (docs/FREEBUILD_PASS.md section 1, docs/CATALOG_FREEBUILD.md; worker 09): the eight SHOP eggs, one
-- theme each, ladder order (RANDOM_ORDER): suburban, contemporary ("Modern egg"), cyberpunk, victorian, artdeco,
-- medieval, japanese, industrial. Every egg rolls ONLY buildings of its own theme (CatalogSpec proves it over 200,000
-- rolls per egg). suburban / contemporary / cyberpunk never roll a Celestial; victorian..industrial can.
-- RETIRED (RETIRED_ORDER, `retired = true`): sprout (garden), cozy (cottage), market (marketstreet), storybook,
-- wildwest, modern ("Modern Avenue egg"), seaside: no longer sold, tables untouched, still hatch their exact pools.
-- The starters (starter_cozy / starter_sprout / starter_market) are unchanged and never sold; their theme is their
-- building's (cottage / garden / marketstreet).
-- M10 SEASONAL (EVENT_ORDER, `event = "<name>"`; A25, R-X1): `christmas` rolls only the eight xm_ buildings (A24 weights).
-- Not retired and not in RANDOM_ORDER: the shop sells it only while Events.active("christmas") (Tuning.SHOP.Christmas);
-- an owned one warms, hatches and shows its odds exactly like any egg, event on or off.
--
-- Weights are integers. Classic eggs (sprout / cozy / market and the starters) sum to 100 and are UNCHANGED.
-- Every other egg sums to 1000 (tenths of a percent, so no weight is fractional). `odds` returns percentages
-- (weight x 100 / total, sum 100); `displayOdds` returns whole tenths of a percent that add up to EXACTLY 1000 (100.0 %)
-- per egg, by building and by rarity, for the shop's "Odds" view.
--
-- Classic eggs keep a family (`family = "Green"` ...). Every other egg has NO family (`family = nil`, even suburban,
-- whose buildings are all Home): Eggs.familyOf returns nil for them; use Eggs.firstKey for the first-egg promise and
-- Eggs.themeOf / Blueprint.bookOf for books.
--
-- First random egg promise (profile.firstRandomDone): the key is Eggs.firstKey(eggType):
--   classic random eggs -> their family ("Home" / "Green" / "Shop", unchanged, so old saves keep their flags),
--   every other egg     -> its theme id ("suburban", "storybook", ..., "contemporary", ..., "industrial"),
--   starter eggs        -> nil (no promise).
-- The first egg of a key hatches in `firstHatchSeconds` when the type sets it, otherwise
-- Config.FIRST_RANDOM_HATCH_SECONDS (classic: 60 s).
--
-- Data note: the classic `types` table literal stays exactly as before (tools/economy_sim.py slices it with a regex up
-- to the FAMILY_EGG table, so do not write that table's declaration in a comment above it); every other egg is added to
-- `types` from THEMED_TYPES below.
--
-- Tuning: the suburban / storybook / seaside weights and hatch times below are worker 3's proposal
-- (docs/ECONOMY_8EGGS.md section 9, SIMULATION estimates). Worker 3 also proposes new odds / hatch times for sprout,
-- cozy, market and modern; those are NOT applied here (the contract keeps the existing eggs unchanged and the specs pin
-- them): that is the lead's call (docs/CATALOG_8EGGS.md section 4).
-- Free-build eggs (and suburban): weights and hatch times are worker 11's economy (docs/ECONOMY_FREEBUILD.md 9.3),
-- applied by the lead; CatalogSpec's parity rows were recomputed (docs/CATALOG_FREEBUILD.md "Parity").

local Config = require(script.Parent.Config)
local Buildings = require(script.Parent.Buildings)

export type Weight = { id: string, weight: number }
export type EggType = {
	id: string,
	family: string?,
	theme: string?,
	hatchSeconds: number,
	firstHatchSeconds: number?,
	weights: { Weight },
	starter: boolean,
	retired: boolean?, -- free-build pass: an old shop egg no longer sold (still warms and hatches its exact pool)
	event: string?, -- M10: a seasonal egg, sold only while this event is on (Events.active); hatches like any egg
}
export type Odds = { id: string, percent: number }

local types: { [string]: EggType } = {
	starter_cozy = {
		id = "starter_cozy",
		family = "Home",
		hatchSeconds = 0,
		starter = true,
		weights = { { id = "cozy_cottage", weight = 100 } },
	},
	starter_sprout = {
		id = "starter_sprout",
		family = "Green",
		hatchSeconds = 25,
		starter = true,
		weights = { { id = "oak_tree", weight = 100 } },
	},
	starter_market = {
		id = "starter_market",
		family = "Shop",
		hatchSeconds = 25, -- M13 B40 (D7): the second starter of a new profile (was 60, not issued since the economy pass)
		starter = true,
		weights = { { id = "corner_bakery", weight = 100 } },
	},
	sprout = {
		id = "sprout",
		family = "Green",
		hatchSeconds = 300,
		starter = false,
		weights = {
			{ id = "oak_tree", weight = 30 },
			{ id = "flower_garden", weight = 30 },
			{ id = "lily_pond", weight = 16 },
			{ id = "topiary_arch", weight = 16 },
			{ id = "rainbow_fountain", weight = 8 },
		},
	},
	cozy = {
		id = "cozy",
		family = "Home",
		hatchSeconds = 900,
		starter = false,
		weights = {
			{ id = "cozy_cottage", weight = 32 },
			{ id = "brick_rowhouse", weight = 32 },
			{ id = "blue_townhouse", weight = 15 },
			{ id = "treehouse_flat", weight = 15 },
			{ id = "clocktower_manor", weight = 6 },
		},
	},
	market = {
		id = "market",
		family = "Shop",
		hatchSeconds = 1800,
		starter = false,
		weights = {
			{ id = "corner_bakery", weight = 32 },
			{ id = "fruit_stand", weight = 32 },
			{ id = "book_nook", weight = 15 },
			{ id = "ice_cream_parlor", weight = 15 },
			{ id = "grand_market_hall", weight = 6 },
		},
	},
}

local FAMILY_EGG: { [string]: string } = {
	Home = "cozy",
	Green = "sprout",
	Shop = "market",
}

-- Every non-classic egg. Weights x10 as integers (sum 1000). Worker 3's proposal:
--   suburban: Common 17 % each (68 %), Rare 5.5 % each (22 %), Legendary 3 % each (9 %), Mythic 1 %; hatch 300 s, first 20 s.
--   storybook: Rare 40 % each (80 %), Legendary 7.5 % each (15 %), Mythic 2.2 % each (4.4 %), Celestial 0.3 % each (0.6 %);
--              hatch 1,800 s, first 180 s.
--   seaside:   Rare 25 % each (50 %), Legendary 15 % each (30 %), Mythic 7.5 % each (15 %), Celestial 2.5 % each (5 %);
--              hatch 3,600 s, first 300 s.
--   wildwest / modern: UNCHANGED (themes pass): same table, hatch 2,700 s (45 min), first egg of the theme 300 s.
local THEMED_TYPES: { EggType } = {
	{
		id = "suburban",
		theme = "suburban",
		hatchSeconds = 10, -- M13 FIT (R13-9)
		firstHatchSeconds = 5, -- free-build economy
		starter = false,
		weights = {
			{ id = "sb_porch_bungalow", weight = 114 },
			{ id = "sb_cape_cottage", weight = 114 },
			{ id = "sb_maple_ranch", weight = 113 },
			{ id = "sb_twin_gable", weight = 113 },
			{ id = "sb_foursquare", weight = 42 },
			{ id = "sb_stone_cottage", weight = 42 },
			{ id = "sb_garden_colonial", weight = 42 },
			{ id = "sb_dormer_house", weight = 42 },
			{ id = "sb_wraparound", weight = 21 },
			{ id = "sb_turret_house", weight = 21 },
			{ id = "sb_stonegate_lodge", weight = 21 },
			{ id = "sb_lantern_estate", weight = 5 },
			-- M14 Part 4 (D2 section 2): +4 new; every rarity keeps its exact total
			{ id = "sb_pizza_corner", weight = 113 },
			{ id = "sb_playground", weight = 113 },
			{ id = "sb_pet_shop", weight = 42 },
			{ id = "sb_ball_field", weight = 42 },
		},
	},
	{
		id = "storybook",
		theme = "storybook",
		hatchSeconds = 1800, -- worker 3 (docs/ECONOMY_8EGGS.md section 9)
		firstHatchSeconds = 180, -- worker 3
		starter = false,
		weights = {
			{ id = "st_toadstool_cottage", weight = 400 },
			{ id = "st_teapot_tearoom", weight = 400 },
			{ id = "st_boot_house", weight = 75 },
			{ id = "st_wishing_well", weight = 75 },
			{ id = "st_cuckoo_clock_shop", weight = 22 },
			{ id = "st_hedge_maze", weight = 22 },
			{ id = "st_beanstalk_house", weight = 3 },
			{ id = "st_starlight_library", weight = 3 },
		},
	},
	{
		id = "wildwest",
		theme = "wildwest",
		hatchSeconds = 2700,
		firstHatchSeconds = 300,
		starter = false,
		weights = {
			{ id = "ww_adobe_casita", weight = 350 },
			{ id = "ww_general_store", weight = 350 },
			{ id = "ww_pueblo_tower", weight = 110 },
			{ id = "ww_soda_parlor", weight = 110 },
			{ id = "ww_goldwind_mill", weight = 35 },
			{ id = "ww_sunset_depot", weight = 35 },
			{ id = "ww_starfall_lodge", weight = 5 },
			{ id = "ww_sunstone_observatory", weight = 5 },
		},
	},
	{
		id = "modern",
		theme = "modern",
		hatchSeconds = 2700,
		firstHatchSeconds = 300,
		starter = false,
		weights = {
			{ id = "md_maple_bungalow", weight = 350 },
			{ id = "md_corner_cafe", weight = 350 },
			{ id = "md_balcony_row", weight = 110 },
			{ id = "md_pocket_park", weight = 110 },
			{ id = "md_lantern_lofts", weight = 35 },
			{ id = "md_skylight_market", weight = 35 },
			{ id = "md_aurora_tower", weight = 5 },
			{ id = "md_garden_spire", weight = 5 },
		},
	},
	{
		id = "seaside",
		theme = "seaside",
		hatchSeconds = 3600, -- worker 3 (docs/ECONOMY_8EGGS.md section 9)
		firstHatchSeconds = 300, -- worker 3
		starter = false,
		weights = {
			{ id = "ss_beach_hut", weight = 250 },
			{ id = "ss_shell_shop", weight = 250 },
			{ id = "ss_boathouse", weight = 150 },
			{ id = "ss_tide_pool_park", weight = 150 },
			{ id = "ss_carousel_pier", weight = 75 },
			{ id = "ss_kite_dunes", weight = 75 },
			{ id = "ss_ferris_wheel", weight = 25 },
			{ id = "ss_coral_lighthouse", weight = 25 },
		},
	},
	-- FREE-BUILD PASS shop eggs (docs/FREEBUILD_PASS.md section 1; worker 09). Each rolls ONLY its own theme.
	-- Weights (one table per egg, sum 1000, catalogue order) and hatchSeconds / firstHatchSeconds: worker 11's economy
	-- (docs/ECONOMY_FREEBUILD.md section 9.3), applied by the lead.
	-- contemporary / cyberpunk have NO Celestial (CatalogSpec enforces it); victorian..industrial have one each.
	-- Rarity totals are exact; inside a rarity the split is as even as whole tenths allow (first ids get the extra tenth).
	{
		id = "contemporary",
		theme = "contemporary",
		hatchSeconds = 20, -- M13 FIT (R13-9)
		firstHatchSeconds = 10,
		starter = false,
		-- weights + timers: lead-applied economy (docs/ECONOMY_FREEBUILD.md section 9.3; simulated tuning estimates)
		weights = {
			{ id = "ct_glass_bungalow", weight = 117 },
			{ id = "ct_cube_house", weight = 117 },
			{ id = "ct_courtyard_home", weight = 117 },
			{ id = "ct_cantilever_villa", weight = 57 },
			{ id = "ct_skyline_duplex", weight = 57 },
			{ id = "ct_garden_pavilion", weight = 57 },
			{ id = "ct_terrace_tower", weight = 40 },
			{ id = "ct_infinity_residence", weight = 40 },
			{ id = "ct_atrium_lofts", weight = 40 },
			{ id = "ct_skygarden_tower", weight = 10 },
			-- M14 Part 4 (D2 section 2): +4 new; every rarity keeps its exact total
			{ id = "ct_juice_bar", weight = 117 },
			{ id = "ct_sculpture_lawn", weight = 117 },
			{ id = "ct_music_shop", weight = 57 },
			{ id = "ct_skate_park", weight = 57 },
		},
	},
	{
		id = "cyberpunk",
		theme = "cyberpunk",
		hatchSeconds = 30, -- M13 FIT (R13-9)
		firstHatchSeconds = 15,
		starter = false,
		-- weights + timers: lead-applied economy (docs/ECONOMY_FREEBUILD.md section 9.3; simulated tuning estimates)
		weights = {
			{ id = "cy_noodle_bar", weight = 96 },
			{ id = "cy_capsule_flat", weight = 96 },
			{ id = "cy_arcade_corner", weight = 96 },
			{ id = "cy_holo_market", weight = 66 },
			{ id = "cy_stack_apartments", weight = 66 },
			{ id = "cy_neon_garage", weight = 66 },
			{ id = "cy_data_spire", weight = 60 },
			{ id = "cy_skybridge_block", weight = 60 },
			{ id = "cy_synth_club", weight = 60 },
			{ id = "cy_arcology_core", weight = 10 },
			-- M14 Part 4 (D2 section 2): +4 new; every rarity keeps its exact total
			{ id = "cy_vending_nook", weight = 96 },
			{ id = "cy_neon_grove", weight = 96 },
			{ id = "cy_robo_repair", weight = 66 },
			{ id = "cy_glow_garden", weight = 66 },
		},
	},
	{
		id = "victorian",
		theme = "victorian",
		hatchSeconds = 45, -- M13 FIT (R13-9)
		firstHatchSeconds = 20,
		starter = false,
		-- weights + timers: lead-applied economy (docs/ECONOMY_FREEBUILD.md section 9.3; simulated tuning estimates)
		weights = {
			{ id = "vc_painted_cottage", weight = 108 },
			{ id = "vc_row_house", weight = 108 },
			{ id = "vc_gabled_manor", weight = 66 },
			{ id = "vc_tea_parlor", weight = 66 },
			{ id = "vc_widow_walk_house", weight = 66 },
			{ id = "vc_turret_mansion", weight = 60 },
			{ id = "vc_clock_conservatory", weight = 60 },
			{ id = "vc_raven_tower_house", weight = 40 },
			{ id = "vc_moonlit_manor", weight = 40 },
			{ id = "vc_star_observatory", weight = 40 },
			-- M14 Part 4 (D2 section 2): +4 new; every rarity keeps its exact total
			{ id = "vc_sweet_shop", weight = 107 },
			{ id = "vc_croquet_lawn", weight = 107 },
			{ id = "vc_hat_shop", weight = 66 },
			{ id = "vc_bandstand", weight = 66 },
		},
	},
	{
		id = "artdeco",
		theme = "artdeco",
		hatchSeconds = 60, -- M13 FIT (R13-9)
		firstHatchSeconds = 30,
		starter = false,
		-- weights + timers: lead-applied economy (docs/ECONOMY_FREEBUILD.md section 9.3; simulated tuning estimates)
		weights = {
			{ id = "ad_corner_diner", weight = 90 },
			{ id = "ad_brass_flats", weight = 90 },
			{ id = "ad_cinema_palace", weight = 72 },
			{ id = "ad_zigzag_apartments", weight = 72 },
			{ id = "ad_sunburst_bank", weight = 72 },
			{ id = "ad_stepped_tower", weight = 80 },
			{ id = "ad_grand_hotel", weight = 80 },
			{ id = "ad_sunray_spire", weight = 40 },
			{ id = "ad_golden_terminal", weight = 40 },
			{ id = "ad_crown_tower", weight = 40 },
			-- M14 Part 4 (D2 section 2): +4 new; every rarity keeps its exact total
			{ id = "ad_radio_corner", weight = 90 },
			{ id = "ad_palm_court", weight = 90 },
			{ id = "ad_radiant_garden", weight = 72 },
			{ id = "ad_aviary", weight = 72 },
		},
	},
	{
		id = "medieval",
		theme = "medieval",
		hatchSeconds = 90, -- M13 FIT (R13-9)
		firstHatchSeconds = 45,
		starter = false,
		-- weights + timers: lead-applied economy (docs/ECONOMY_FREEBUILD.md section 9.3; simulated tuning estimates)
		weights = {
			{ id = "mv_timber_cottage", weight = 73 },
			{ id = "mv_cobble_bakery", weight = 73 },
			{ id = "mv_blacksmith_forge", weight = 72 },
			{ id = "mv_market_hall", weight = 72 },
			{ id = "mv_mill_house", weight = 72 },
			{ id = "mv_guild_tower", weight = 100 },
			{ id = "mv_stone_keep", weight = 100 },
			{ id = "mv_wizard_spire", weight = 50 },
			{ id = "mv_gatehouse_castle", weight = 50 },
			{ id = "mv_skyhold_castle", weight = 50 },
			-- M14 Part 4 (D2 section 2): +4 new; every rarity keeps its exact total
			{ id = "mv_cloth_stall", weight = 72 },
			{ id = "mv_maypole_green", weight = 72 },
			{ id = "mv_potion_shop", weight = 72 },
			{ id = "mv_apple_orchard", weight = 72 },
		},
	},
	{
		id = "japanese",
		theme = "japanese",
		hatchSeconds = 120, -- M13 FIT (R13-9)
		firstHatchSeconds = 60,
		starter = false,
		-- weights + timers: lead-applied economy (docs/ECONOMY_FREEBUILD.md section 9.3; simulated tuning estimates)
		weights = {
			{ id = "jp_machiya_house", weight = 58 },
			{ id = "jp_tea_stall", weight = 58 },
			{ id = "jp_bamboo_teahouse", weight = 72 },
			{ id = "jp_ryokan_inn", weight = 72 },
			{ id = "jp_lantern_shop", weight = 72 },
			{ id = "jp_garden_villa", weight = 115 },
			{ id = "jp_three_tier_pagoda", weight = 115 },
			{ id = "jp_blossom_castle", weight = 60 },
			{ id = "jp_lake_pavilion", weight = 60 },
			{ id = "jp_sky_pagoda", weight = 60 },
			-- M14 Part 4 (D2 section 2): +4 new; every rarity keeps its exact total
			{ id = "jp_pottery_stall", weight = 57 },
			{ id = "jp_rock_garden", weight = 57 },
			{ id = "jp_umbrella_shop", weight = 72 },
			{ id = "jp_wisteria_arbor", weight = 72 },
		},
	},
	{
		id = "industrial",
		theme = "industrial",
		hatchSeconds = 150, -- M13 FIT (R13-9)
		firstHatchSeconds = 60,
		starter = false,
		-- weights + timers: lead-applied economy (docs/ECONOMY_FREEBUILD.md section 9.3; simulated tuning estimates)
		weights = {
			{ id = "in_brick_workshop", weight = 48 },
			{ id = "in_loading_dock", weight = 48 },
			{ id = "in_sawtooth_factory", weight = 72 },
			{ id = "in_water_tower_lofts", weight = 72 },
			{ id = "in_boiler_house", weight = 72 },
			{ id = "in_gasworks_studio", weight = 120 },
			{ id = "in_concrete_library", weight = 120 },
			{ id = "in_smokestack_foundry", weight = 70 },
			{ id = "in_crane_yard", weight = 70 },
			{ id = "in_monolith_powerhouse", weight = 70 },
			-- M14 Part 4 (D2 section 2): +4 new; every rarity keeps its exact total
			{ id = "in_food_truck_yard", weight = 47 },
			{ id = "in_canal_towpath", weight = 47 },
			{ id = "in_container_shops", weight = 72 },
			{ id = "in_rail_trail", weight = 72 },
		},
	},
	-- M10 seasonal egg (A25; pool and weights: A24, docs/m10/A24_christmas_buildings.md section 2): Common 17 % each
	-- (68 %), Rare 8.4 % each (25.2 %), Legendary 6.8 %. Hatch times as Contemporary (the row with the same base price).
	{
		id = "christmas",
		theme = "christmas",
		event = "christmas",
		hatchSeconds = 20, -- M13 FIT: as Contemporary (same base price and theme factor)
		firstHatchSeconds = 10,
		starter = false,
		weights = {
			{ id = "xm_cocoa_stand", weight = 170 },
			{ id = "xm_gingerbread_bakery", weight = 170 },
			{ id = "xm_tree_lot", weight = 170 },
			{ id = "xm_skate_hut", weight = 170 },
			{ id = "xm_toy_workshop", weight = 84 },
			{ id = "xm_post_office", weight = 84 },
			{ id = "xm_clock_tower", weight = 84 },
			{ id = "xm_grand_lodge", weight = 68 },
		},
	},
	-- M13P3 B72 (owner-approved): the Premium Void Egg (PREMIUM_ORDER): Legendary 22 % each, Mythic 12 % each, Celestial
	-- 5 % each, nothing below Legendary. Not in RANDOM_ORDER (the eight Standard eggs are untouched).
	{
		id = "void",
		theme = "void",
		hatchSeconds = 180,
		firstHatchSeconds = 90,
		starter = false,
		weights = {
			{ id = "void_stargazer_cottage", weight = 220 },
			{ id = "void_comet_bakery", weight = 220 },
			{ id = "void_moonwell_garden", weight = 220 },
			{ id = "void_orrery_tower", weight = 120 },
			{ id = "void_nebula_conservatory", weight = 120 },
			{ id = "void_eclipse_observatory", weight = 50 },
			{ id = "void_constellation_palace", weight = 50 },
		},
	},
}

local THEME_EGG: { [string]: string } = {}
for _, t in THEMED_TYPES do
	assert(types[t.id] == nil, "duplicate egg type " .. t.id)
	types[t.id] = t
	THEME_EGG[t.theme :: string] = t.id
end
-- classic eggs (random and starter): the theme of their family (sprout -> garden, cozy -> cottage, market -> marketstreet)
for _, t in types do
	if t.theme == nil then
		local th = Buildings.CLASSIC_THEME_BY_FAMILY[t.family or ""]
		assert(th ~= nil, "classic egg without a family: " .. t.id)
		t.theme = th
	end
end
for fam, egg in FAMILY_EGG do
	THEME_EGG[Buildings.CLASSIC_THEME_BY_FAMILY[fam]] = egg -- garden -> sprout, cottage -> cozy, marketstreet -> market
end

-- Free-build pass: the old shop eggs are RETIRED (never deleted). Their tables above are untouched (same pool, weights,
-- hatch times, family, first-egg key); only the flag is added here, so an owned retired egg still warms and hatches
-- EXACTLY what it always did (the old `modern` egg can still give its Celestials). Old ladder order.
local RETIRED_ORDER: { string } = { "sprout", "cozy", "market", "storybook", "wildwest", "modern", "seaside" }
for _, id in RETIRED_ORDER do
	assert(types[id] ~= nil, "retired egg type missing: " .. id)
	types[id].retired = true
end

-- M10: seasonal eggs (sold only while their event is on; never retired, never in RANDOM_ORDER)
local EVENT_ORDER: { string } = { "christmas" }
for _, id in EVENT_ORDER do
	assert(types[id] ~= nil and type(types[id].event) == "string", "event egg type missing or without event: " .. id)
end
-- M13P3 B72: Premium eggs (sold by the Premium vendor, Tuning.SHOP row with vendor "premium"; never retired, never in
-- RANDOM_ORDER, no event)
local PREMIUM_ORDER: { string } = { "void" }

-- Lead ruling (QA 23 bug 3): `suburban_classic` = the Suburban egg EXACTLY as sold before the free-build retune
-- (checkpoints/2026-11-12_suburban_pass_done/src/shared/Eggs.luau: Common 17 % each, Rare 5.5 % each, Legendary 3 % each,
-- Mythic 1 %; hatch 300 s, first 20 s). Never sold and never rolled for a new purchase; Rules.migrate retypes every
-- `suburban` egg a save owned before the pass to it (once, profile.migrations.freebuildEggs). Same theme (sb_ buildings,
-- Suburban book, first-egg key "suburban") and the same shell art as `suburban`. Not in RETIRED_ORDER (that list is the
-- old shop ladder; eggFor / THEME_EGG keep pointing sb_ buildings at the active `suburban`).
types.suburban_classic = {
	id = "suburban_classic",
	theme = "suburban",
	hatchSeconds = 300,
	firstHatchSeconds = 20,
	starter = false,
	retired = true,
	weights = {
		{ id = "sb_porch_bungalow", weight = 170 },
		{ id = "sb_cape_cottage", weight = 170 },
		{ id = "sb_maple_ranch", weight = 170 },
		{ id = "sb_twin_gable", weight = 170 },
		{ id = "sb_foursquare", weight = 55 },
		{ id = "sb_stone_cottage", weight = 55 },
		{ id = "sb_garden_colonial", weight = 55 },
		{ id = "sb_dormer_house", weight = 55 },
		{ id = "sb_wraparound", weight = 30 },
		{ id = "sb_turret_house", weight = 30 },
		{ id = "sb_stonegate_lodge", weight = 30 },
		{ id = "sb_lantern_estate", weight = 10 },
	},
}

-- egg type whose shell art an egg uses (Assets.Eggs[...] lookups): a legacy retype wears its original shell
local ART_OF: { [string]: string } = { suburban_classic = "suburban" }

-- player names, the same words everywhere (shop rows, storefront plates, Inventory, reveal card)
local NAME: { [string]: string } = {
	suburban = "Classic Suburban egg",
	suburban_classic = "Classic Suburban egg", -- pre-pass Suburban egg (same shop name it was bought under)
	contemporary = "Modern egg", -- theme contemporary, shown as "Modern"
	cyberpunk = "Cyberpunk egg",
	victorian = "Victorian egg",
	artdeco = "Art Deco egg",
	medieval = "Medieval Fantasy egg",
	japanese = "Traditional Japanese egg",
	industrial = "Industrial egg",
	-- retired
	sprout = "Garden Park egg",
	cozy = "Cottage Lane egg",
	market = "Market Street egg",
	storybook = "Storybook Village egg",
	wildwest = "Wild West egg",
	modern = "Modern Avenue egg", -- was "Modern egg": that name now belongs to the new contemporary egg
	seaside = "Seaside Boardwalk egg",
	-- seasonal
	christmas = "Christmas egg",
	void = "Void egg", -- M13P3 B72 (premium)
	starter_cozy = "Starter Cottage egg",
	starter_sprout = "Starter Garden egg",
	starter_market = "Starter Market egg",
}

local Eggs = {
	types = types,
	FAMILY_EGG = FAMILY_EGG,
	THEME_EGG = THEME_EGG, -- [theme] = its egg (garden -> sprout, suburban -> suburban, victorian -> victorian, ...)
	NAME = NAME,
	STARTER_ORDER = { "starter_cozy", "starter_sprout", "starter_market" },
	-- every egg that can be BOUGHT, in shop ladder order (cheapest first): the eight active shop eggs only
	RANDOM_ORDER = { "suburban", "contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial" },
	-- the old shop eggs, no longer sold, still hatchable when owned (old ladder order)
	RETIRED_ORDER = RETIRED_ORDER,
	-- seasonal eggs, sold only while their event is on (the Tuning.SHOP row with `event`)
	EVENT_ORDER = EVENT_ORDER,
	PREMIUM_ORDER = PREMIUM_ORDER, -- M13P3 B72: the Void Egg
}

local function get(eggType: string): EggType
	local t = types[eggType]
	assert(t ~= nil, "unknown egg type " .. tostring(eggType))
	return t
end

local function totalWeight(t: EggType): number
	local total = 0
	for _, e in t.weights do
		total += e.weight
	end
	return total
end

function Eggs.get(eggType: string): EggType?
	return types[eggType]
end

-- Cumulative-weight roll. rand01 in [0, 1). Out-of-range input is clamped; NaN reads as 0.
function Eggs.roll(eggType: string, rand01: number): string
	local t = get(eggType)
	local total = totalWeight(t)
	local r = rand01
	if r ~= r or r < 0 then
		r = 0
	end
	local acc = 0
	for _, e in t.weights do
		acc += e.weight
		if r < acc / total then
			return e.id
		end
	end
	return t.weights[#t.weights].id
end

-- Display odds, built from the same table the roll uses. Percentages (sum 100) whatever the weight scale.
function Eggs.odds(eggType: string): { Odds }
	local t = get(eggType)
	local total = totalWeight(t)
	local out: { Odds } = {}
	for _, e in t.weights do
		table.insert(out, { id = e.id, percent = e.weight * 100 / total })
	end
	return out
end

-- "7.5%", "15%", "0.5%" from whole tenths of a percent
function Eggs.percentText(tenths: number): string
	local whole = tenths // 10
	local frac = tenths % 10
	return if frac == 0 then tostring(whole) .. "%" else tostring(whole) .. "." .. tostring(frac) .. "%"
end

-- Odds for the shop's "Odds" view, from the SAME weights the roll uses, in whole tenths of a percent that add up to
-- exactly 1000 (100.0 %): exact for every egg in this file (totals 100 or 1000); any other total is rounded with the
-- largest-remainder method (ties: table order), so the shown numbers still add up.
-- Returns {total = 1000, byBuilding = {{id, rarity, tenths, percent, text}} (roll-table order),
--          byRarity = {{rarity, tenths, percent, text, count}} (ladder order, only rarities the egg can roll)}.
function Eggs.displayOdds(eggType: string): any
	local t = get(eggType)
	local total = totalWeight(t)
	local rows: { any } = {}
	local used = 0
	local rema: { { i: number, r: number } } = {}
	for i, e in t.weights do
		local exact = e.weight * 1000 / total
		local fl = math.floor(exact + 1e-9)
		used += fl
		table.insert(rows, { id = e.id, tenths = fl })
		table.insert(rema, { i = i, r = exact - fl })
	end
	table.sort(rema, function(a, b)
		if math.abs(a.r - b.r) > 1e-12 then
			return a.r > b.r
		end
		return a.i < b.i
	end)
	local k = 1
	while used < 1000 and #rema > 0 do
		rows[rema[k].i].tenths += 1
		used += 1
		k = k % #rema + 1
	end
	local byRarity: { [string]: any } = {}
	for _, row in rows do
		local b = Buildings.byId[row.id]
		row.rarity = if b then b.rarity else "Common"
		row.percent = row.tenths / 10
		row.text = Eggs.percentText(row.tenths)
		local r = byRarity[row.rarity]
		if not r then
			r = { rarity = row.rarity, tenths = 0, count = 0 }
			byRarity[row.rarity] = r
		end
		r.tenths += row.tenths
		r.count += 1
	end
	local ladder: { any } = {}
	for _, rar in Buildings.RARITIES do
		local r = byRarity[rar]
		if r then
			r.percent = r.tenths / 10
			r.text = Eggs.percentText(r.tenths)
			table.insert(ladder, r)
		end
	end
	return { total = 1000, byBuilding = rows, byRarity = ladder }
end

-- Highest rarity this egg can roll (weight > 0), or nil for an unknown type.
function Eggs.topRarity(eggType: string): string?
	local t = types[eggType]
	if t == nil then
		return nil
	end
	local best: string? = nil
	for _, e in t.weights do
		local b = Buildings.byId[e.id]
		if b and e.weight > 0 and (best == nil or Buildings.rarityRank(b.rarity) > Buildings.rarityRank(best)) then
			best = b.rarity
		end
	end
	return best
end

-- The profile.firstRandomDone key this egg's first-egg promise uses: family (classic), theme (every other egg), nil
-- (starter).
function Eggs.firstKey(eggType: string): string?
	local t = types[eggType]
	if t == nil or t.starter then
		return nil
	end
	if t.family ~= nil then
		return t.family
	end
	return t.theme
end

-- Starter eggs keep their own time. The first random egg of a key (Eggs.firstKey) uses the type's firstHatchSeconds
-- or Config.FIRST_RANDOM_HATCH_SECONDS (classic: 60 s). `firstRandomDone` = that key's flag.
function Eggs.hatchSeconds(eggType: string, firstRandomDone: boolean): number
	local t = get(eggType)
	if t.starter then
		return t.hatchSeconds
	end
	if not firstRandomDone then
		return t.firstHatchSeconds or Config.FIRST_RANDOM_HATCH_SECONDS
	end
	return t.hatchSeconds
end

-- Classic family -> its random egg (Home -> cozy, ...). Errors on anything else, a theme included.
function Eggs.familyEgg(family: string): string
	local e = FAMILY_EGG[family]
	assert(e ~= nil, "unknown family " .. tostring(family))
	return e
end

-- Theme -> its shop egg ("wildwest" -> "wildwest", "garden" -> "sprout"), or nil ("classic" has three eggs: use
-- familyEgg).
function Eggs.themeEgg(theme: string): string?
	return THEME_EGG[theme]
end

function Eggs.isStarter(eggType: string): boolean
	local t = types[eggType]
	return t ~= nil and t.starter
end

-- The egg's family, or nil: nil for unknown types AND for every non-classic egg.
function Eggs.familyOf(eggType: string): string?
	local t = types[eggType]
	if t == nil then
		return nil
	end
	return t.family
end

-- The egg's theme ("garden" for sprout and starter_sprout, "suburban", ...), or nil for an unknown type.
function Eggs.themeOf(eggType: string): string?
	local t = types[eggType]
	if t == nil then
		return nil
	end
	return t.theme
end

-- Player name of an egg ("Garden Park egg"); "<Theme> egg" for a type without a set name; "Egg" for garbage.
function Eggs.nameOf(eggType: any): string
	local n = NAME[eggType]
	if n then
		return n
	end
	local t = if type(eggType) == "string" then types[eggType] else nil
	if t and t.theme then
		return Buildings.themeName(t.theme) .. " egg"
	end
	return "Egg"
end

-- The random (non-starter) egg that can roll buildingId, or nil: an active shop egg first, else the retired egg that
-- still rolls it (every pre-free-build building keeps its old egg), else the seasonal egg (xm_ -> christmas).
function Eggs.eggFor(buildingId: string): string?
	for _, list in { Eggs.RANDOM_ORDER, RETIRED_ORDER, EVENT_ORDER, PREMIUM_ORDER } do
		for _, eggType in list do
			local t = types[eggType]
			if t ~= nil then
				for _, e in t.weights do
					if e.id == buildingId and e.weight > 0 then
						return eggType
					end
				end
			end
		end
	end
	return nil
end

-- A retired (no longer sold) egg type? false for active, starter and unknown types.
function Eggs.isRetired(eggType: any): boolean
	local t = if type(eggType) == "string" then types[eggType] else nil
	return t ~= nil and t.retired == true
end

-- The egg type whose shell art (Assets.Eggs[<it>]) this egg wears: itself, or `suburban` for suburban_classic.
function Eggs.artOf(eggType: any): any
	return ART_OF[eggType] or eggType
end

-- An egg type the shop sells now (one of RANDOM_ORDER)?
function Eggs.isActive(eggType: any): boolean
	return type(eggType) == "string" and table.find(Eggs.RANDOM_ORDER, eggType) ~= nil
end

return Eggs
