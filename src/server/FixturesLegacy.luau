--!strict
-- Legacy save fixtures for the free-build pass (worker 12; docs/FREEBUILD_PASS.md section 1 "Retired", section 2).
-- Pure tables, NO services, NO requires: every builder is (S: number, window: number?) -> profile AS SAVED by an older
-- build (S = the time it was saved; window = the shop window index at load time, so purchase history lands inside the
-- load window; builders fall back to floor((S + SAVED_AGO) / 300) without it).
-- Used by src/tests/LegacySpec.luau (the real load path, Rules.onLoad, on every save) and, through the hook at the end
-- of src/server/Fixtures.luau, by the Studio-only Game.debug.loadFixture("legacy_...") like every other fixture.
--
-- One save per era, plus a rich collector and a damaged free-build save:
--   legacy_v1_tutorial     v1 (egg pass) mid-tutorial at the removed step hatch_bakery: no visits / lastSeen / brickPath,
--                          no economy, themes or shop fields; the starter_market warming in cradle 1
--   legacy_economy         economy pass: shop rows Green / Home / Shop (history in the load window), coins, classic eggs
--                          on the shelf and in cradles (one ready), a retired `joy` goal on the board, no city / land
--   legacy_themes          themes pass: rows Green / Home / Shop / WildWest / Modern, land 2, a placed Modern Avenue
--                          Celestial (signature seen) on the bought strip, wildwest / modern eggs (an old modern warming)
--   legacy_suburban        suburban pass: the eight rows Suburban .. Seaside, land 3, Lantern Hill Estate + Coral Star
--                          Lighthouse placed, suburban / storybook / seaside eggs, an old modern egg warming
--   legacy_rich_collector  every retired egg type held (6 on the shelf, a warming AND a ready old `modern` egg and a
--                          storybook egg in the cradles), stamps in every retired book, every retired Celestial /
--                          Mythic set placed, history under EVERY old row key, land 4, one Mythic signature never seen
--   legacy_suburban_eggs   suburban-pass save with Suburban eggs on the shelf, warming and ready in cradles (QA 23 ruling:
--                          they load as `suburban_classic`, old odds and timers)
--   legacy_freepose        free-build-era save with free poses: valid, inconsistent, off-lattice, partial, sticking out,
--                          overlapping, snapped-with-fields, garbage legacy cell, garbage r; decor overlapping / outside;
--                          an existing shopLegacy (must not be touched)
--   xmas_event             M10 (A25): a save made DURING the Christmas event, loaded after it (or during it): a christmas
--                          egg on the shelf, one warming in cradle 1, two xm_ buildings placed + one stored, christmas
--                          stamps and first-egg flag, Christmas row history. Must load the same with the event on or off.
-- EXPECT[name] = what must hold after loading (eggs = shelf + cradle eggs; never more or fewer than saved).
-- POSE_EXPECT = legacy_freepose's placed items after load: [id] = {x, z, r, cx?, cz?, rot?} or "storage".

local Legacy = {}

Legacy.SAVED_AGO = 200 -- same as Fixtures.SAVED_AGO (loadFixture saves "200 s ago")
local SHOP_WINDOW_FALLBACK = 300 -- mirror of Tuning.SHOP_WINDOW_SECONDS, used only without a window argument

local function windowOf(S: number, window: number?): number
	return window or math.floor((S + Legacy.SAVED_AGO) / SHOP_WINDOW_FALLBACK)
end

local function hatchEntry(id: string, wasOwned: boolean, stamps: number, n: number): any
	return { id = id, wasOwned = wasOwned, stamps = stamps, n = n }
end

local function emptyWishes(): any
	return {
		Home = { list = {}, nextRefillAt = 0 },
		Green = { list = {}, nextRefillAt = 0 },
		Shop = { list = {}, nextRefillAt = 0 },
	}
end

local function ownedSet(ids: { string }): { [string]: boolean }
	local out: { [string]: boolean } = {}
	for _, id in ids do
		out[id] = true
	end
	return out
end

local saves: { [string]: (number, number?) -> any } = {}

-- (1) v1 (egg pass) tutorial save at the removed step hatch_bakery, written before build step 2: no `visits`, no
-- `lastSeen`, no goals.brickPath, no coins / shop / starterGranted / city / land / decorOwned. The tutorial flowerbed wish
-- was claimed; the starter_market warms in cradle 1 (ready at S + 30).
saves.legacy_v1_tutorial = function(S: number, _window: number?): any
	return {
		v = 1,
		tutorial = { step = "hatch_bakery", done = false },
		plot = {
			items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 2, z = 4, r = 0 } },
			decor = { { id = "flowerbed", x = 3, z = 5, r = 0 } },
		},
		storage = {},
		owned = { cozy_cottage = true, oak_tree = true },
		cradles = {
			unlocked = 2,
			slots = { { eggUid = "lg_v1_sm", eggType = "starter_market", startedAt = S - 30, readyAt = S + 30 }, false, false },
		},
		shelf = {},
		hatchLog = { starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1), starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2) },
		firstRandomDone = { Home = false, Green = false, Shop = false },
		stamps = { Home = 0, Green = 0, Shop = 0 },
		wishes = emptyWishes(),
		goals = { mapleLane = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
	}
end

-- (2) economy pass: rows Green / Home / Shop (lifetime 9 / 4 / 2, this window 2 / 1 / 0), 640 coins, a Garden Park and
-- a Cottage Lane egg on the shelf, a Market Street egg warming (ready S + 1700) and a Cottage Lane egg READY in cradle 2.
-- All six classic commons + Clocktower Manor + Lily Pond owned (back-fill: 180 XP = City Level 3 -> 3rd cradle).
saves.legacy_economy = function(S: number, window: number?): any
	local w = windowOf(S, window)
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = {
			items = {
				{ id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 },
				{ id = "corner_bakery", x = 4, z = 4, r = 0 }, { id = "clocktower_manor", x = 3, z = 3, r = 2 },
				{ id = "flower_garden", x = 2, z = 3, r = 0 }, { id = "brick_rowhouse", x = 4, z = 3, r = 1 },
			},
			decor = { { id = "flowerbed", x = 3, z = 5, r = 0 }, { id = "bench", x = 5, z = 5, r = 1 } },
		},
		storage = { fruit_stand = 1, lily_pond = 2 },
		owned = ownedSet({ "oak_tree", "cozy_cottage", "corner_bakery", "clocktower_manor", "flower_garden", "brick_rowhouse", "fruit_stand", "lily_pond" }),
		cradles = {
			unlocked = 2,
			slots = {
				{ eggUid = "lg_ec_m1", eggType = "market", startedAt = S - 100, readyAt = S + 1700 },
				{ eggUid = "lg_ec_c1", eggType = "cozy", startedAt = S - 1000, readyAt = S - 100 },
				false,
			},
		},
		shelf = { { eggUid = "lg_ec_s1", eggType = "sprout" }, { eggUid = "lg_ec_c2", eggType = "cozy" } },
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
			lg_ec_h1 = hatchEntry("clocktower_manor", false, 1, 3),
			lg_ec_h2 = hatchEntry("lily_pond", true, 2, 4),
		},
		firstRandomDone = { Home = true, Green = true, Shop = true },
		stamps = { Home = 6, Green = 5, Shop = 2 },
		wishes = {
			Home = { list = { { uid = "lg_ec_w1", kind = "neighbor", params = { building = "cozy_cottage", family = "Green" } } }, nextRefillAt = S + 600 },
			Green = { list = { { uid = "lg_ec_w2", kind = "joy", params = { joy = 12 } } }, nextRefillAt = S + 900 },
			Shop = { list = {}, nextRefillAt = S + 300 },
		},
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 2, cozy = 1, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
		coins = 640,
		lifetimeCoins = 3100,
		incomeAt = S,
		incomeRemainder = 0.25,
		starterGranted = true,
		shop = { window = w, bought = { Green = 2, Home = 1, Shop = 0 }, count = { Green = 9, Home = 4, Shop = 2 } },
	}
end

-- (3) themes pass: rows Green / Home / Shop / WildWest / Modern; land 2; Aurora Tower (old Modern Celestial, signature
-- already seen) placed on the bought strip at z = -1; Sunstone Observatory (Wild West Celestial) never placed, in storage;
-- a Wild West and an old Modern egg on the shelf; an old Modern egg warming (ready S + 2100) and a Wild West egg ready.
-- city: 360 XP = level 5 (stored as saved; load must not change it).
saves.legacy_themes = function(S: number, window: number?): any
	local w = windowOf(S, window)
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = {
			items = {
				{ id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 2, z = 4, r = 0 },
				{ id = "md_corner_cafe", x = 4, z = 4, r = 0 }, { id = "md_balcony_row", x = 4, z = 3, r = 3 },
				{ id = "md_aurora_tower", x = 3, z = -1, r = 2 }, { id = "ww_adobe_casita", x = 1, z = 1, r = 0 },
			},
			decor = { { id = "bench", x = 0, z = 0, r = 0 } },
		},
		storage = { md_maple_bungalow = 1, ww_sunstone_observatory = 1 },
		owned = ownedSet({ "cozy_cottage", "oak_tree", "md_corner_cafe", "md_balcony_row", "md_aurora_tower", "ww_adobe_casita",
			"md_maple_bungalow", "ww_sunstone_observatory" }),
		cradles = {
			unlocked = 3,
			slots = {
				{ eggUid = "lg_th_m1", eggType = "modern", startedAt = S - 600, readyAt = S + 2100 },
				false,
				{ eggUid = "lg_th_w1", eggType = "wildwest", startedAt = S - 3000, readyAt = S - 300 },
			},
		},
		shelf = { { eggUid = "lg_th_w2", eggType = "wildwest" }, { eggUid = "lg_th_m2", eggType = "modern" } },
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
			lg_th_h1 = hatchEntry("md_aurora_tower", false, 1, 3),
		},
		firstRandomDone = { Home = true, Green = true, Shop = true, wildwest = true, modern = true },
		stamps = { Home = 4, Green = 3, Shop = 1, wildwest = 9, modern = 22 },
		wishes = emptyWishes(),
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 1, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
		coins = 4200,
		lifetimeCoins = 61000,
		incomeAt = S,
		incomeRemainder = 0,
		starterGranted = true,
		shop = {
			window = w,
			bought = { Green = 0, Home = 0, Shop = 0, WildWest = 1, Modern = 1 },
			count = { Green = 6, Home = 3, Shop = 1, WildWest = 2, Modern = 3 },
		},
		land = { level = 2 },
		decorOwned = { bench = 2 },
		-- first places 235 (2 commons 20, 3 Rares 75, Legendary 40, Celestial 100) + modern:Rare tier 40 + peak 6 x 10 +
		-- land 2 25 = 360 (level 5: 350..499)
		city = {
			xp = 360, level = 5, placedPeak = 6, landLevel = 2,
			distinct = ownedSet({ "cozy_cottage", "oak_tree", "md_corner_cafe", "md_balcony_row", "md_aurora_tower", "ww_adobe_casita", "md_maple_bungalow" }),
			signatures = { md_aurora_tower = true },
			tiers = { ["modern:Rare"] = true },
		},
	}
end

-- (4) suburban pass: the eight rows (Suburban, Garden, Cottage, Market, Storybook, WildWest, Modern, Seaside), history
-- in the load window for Suburban and Seaside; land 3; Lantern Hill Estate (Mythic, estate_lights seen) and Coral Star
-- Lighthouse (Seaside Celestial, seen) placed on the bought strips; suburban / storybook / seaside eggs on the shelf, an
-- old Modern egg warming (ready S + 2500), a Seaside egg ready. city 360 XP = level 5.
saves.legacy_suburban = function(S: number, window: number?): any
	local w = windowOf(S, window)
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = {
			items = {
				{ id = "sb_lantern_estate", x = 2, z = -3, r = 0 }, { id = "ss_coral_lighthouse", x = 5, z = -2, r = 1 },
				{ id = "sb_porch_bungalow", x = 3, z = 4, r = 0 }, { id = "sb_foursquare", x = 4, z = 4, r = 0 },
				{ id = "st_toadstool_cottage", x = 2, z = 4, r = 3 }, { id = "oak_tree", x = 1, z = 4, r = 0 },
				{ id = "cozy_cottage", x = 0, z = 4, r = 0 },
			},
			decor = { { id = "lamp_post", x = 6, z = 6, r = 0 } },
		},
		storage = { ss_beach_hut = 2, st_hedge_maze = 1 },
		owned = ownedSet({ "sb_lantern_estate", "ss_coral_lighthouse", "sb_porch_bungalow", "sb_foursquare", "st_toadstool_cottage",
			"oak_tree", "cozy_cottage", "ss_beach_hut", "st_hedge_maze" }),
		cradles = {
			unlocked = 3,
			slots = {
				{ eggUid = "lg_sb_m1", eggType = "modern", startedAt = S - 200, readyAt = S + 2500 },
				{ eggUid = "lg_sb_x1", eggType = "seaside", startedAt = S - 4000, readyAt = S - 400 },
				false,
			},
		},
		shelf = {
			{ eggUid = "lg_sb_s1", eggType = "suburban" }, { eggUid = "lg_sb_t1", eggType = "storybook" },
			{ eggUid = "lg_sb_x2", eggType = "seaside" },
		},
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
			lg_sb_h1 = hatchEntry("sb_lantern_estate", false, 1, 3),
			lg_sb_h2 = hatchEntry("ss_beach_hut", true, 2, 4),
		},
		firstRandomDone = {
			Home = true, Green = true, Shop = true, suburban = true, storybook = true, wildwest = false, modern = true, seaside = true,
		},
		stamps = { Home = 2, Green = 1, Shop = 0, suburban = 7, storybook = 3, wildwest = 0, modern = 12, seaside = 18 },
		wishes = emptyWishes(),
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 3 },
		settings = { reducedMotion = true },
		visits = 0,
		lastSeen = S,
		coins = 15000,
		lifetimeCoins = 420000,
		incomeAt = S,
		incomeRemainder = 0.5,
		starterGranted = true,
		shop = {
			window = w,
			bought = { Suburban = 1, Seaside = 1 },
			count = { Suburban = 5, Garden = 2, Cottage = 1, Market = 0, Storybook = 1, WildWest = 0, Modern = 1, Seaside = 1 },
		},
		land = { level = 3 },
		decorOwned = { lamp_post = 1 },
		-- first places 240 + peak 7 x 10 + land 2 and 3 (2 x 25) = 360 (level 5)
		city = {
			xp = 360, level = 5, placedPeak = 7, landLevel = 3,
			distinct = ownedSet({ "sb_lantern_estate", "ss_coral_lighthouse", "sb_porch_bungalow", "sb_foursquare", "st_toadstool_cottage", "oak_tree", "cozy_cottage" }),
			signatures = { sb_lantern_estate = true, ss_coral_lighthouse = true },
			tiers = {},
		},
	}
end

-- (5) rich collector (suburban-pass era, land 4): every retired egg type held: sprout / cozy / market / storybook /
-- wildwest / seaside on the shelf (6 = SHELF_CAP), an old Modern egg WARMING in cradle 1 (ready S + 2200), another READY
-- in cradle 2, a storybook egg warming in cradle 3. Every retired Celestial / Mythic set that sold placed (six Celestials,
-- four Mythics, the three classic Rares, Lantern Hill Estate), duplicates / unplaced showpieces in storage, stamps in every
-- retired book, purchase history under EVERY old row key (and Suburban). Carousel Pier's signature was never marked seen
-- (loading must not play it). city 1530 XP = level 10.
saves.legacy_rich_collector = function(S: number, window: number?): any
	local w = windowOf(S, window)
	local placed = {
		{ id = "md_aurora_tower", x = 0, z = 0, r = 0 }, { id = "md_garden_spire", x = 1, z = 0, r = 1 },
		{ id = "ww_starfall_lodge", x = 2, z = 0, r = 2 }, { id = "ww_sunstone_observatory", x = 3, z = 0, r = 3 },
		{ id = "st_beanstalk_house", x = 4, z = 0, r = 0 }, { id = "ss_ferris_wheel", x = 5, z = 0, r = 0 },
		{ id = "md_lantern_lofts", x = 0, z = 2, r = 0 }, { id = "ww_goldwind_mill", x = 1, z = 2, r = 0 },
		{ id = "st_hedge_maze", x = 2, z = 2, r = 0 }, { id = "ss_carousel_pier", x = 3, z = 2, r = 2 },
		{ id = "clocktower_manor", x = 4, z = 2, r = 0 }, { id = "rainbow_fountain", x = 5, z = 2, r = 0 },
		{ id = "grand_market_hall", x = 6, z = 2, r = 0 }, { id = "sb_lantern_estate", x = -1, z = -4, r = 0 },
		{ id = "cozy_cottage", x = 8, z = 7, r = 0 },
	}
	local ids = {}
	for _, it in placed do
		table.insert(ids, it.id)
	end
	local distinct = ownedSet(ids)
	local signatures = table.clone(distinct)
	signatures.ss_carousel_pier = nil -- never marked seen
	signatures.clocktower_manor, signatures.rainbow_fountain, signatures.grand_market_hall, signatures.cozy_cottage = nil, nil, nil, nil
	local owned = table.clone(distinct)
	for _, id in { "ss_coral_lighthouse", "st_starlight_library", "ww_sunset_depot", "oak_tree", "fruit_stand" } do
		owned[id] = true
	end
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = {
			items = placed,
			decor = { { id = "path", x = 6, z = 6, r = 0 }, { id = "hedge", x = 7, z = 6, r = 1 } },
		},
		storage = { md_aurora_tower = 1, ss_coral_lighthouse = 1, st_starlight_library = 1, ww_sunset_depot = 2, oak_tree = 1, fruit_stand = 1 },
		owned = owned,
		cradles = {
			unlocked = 3,
			slots = {
				{ eggUid = "lg_rc_m1", eggType = "modern", startedAt = S - 500, readyAt = S + 2200 },
				{ eggUid = "lg_rc_m2", eggType = "modern", startedAt = S - 3000, readyAt = S - 300 },
				{ eggUid = "lg_rc_t2", eggType = "storybook", startedAt = S - 60, readyAt = S + 1740 },
			},
		},
		shelf = {
			{ eggUid = "lg_rc_g1", eggType = "sprout" }, { eggUid = "lg_rc_c1", eggType = "cozy" },
			{ eggUid = "lg_rc_k1", eggType = "market" }, { eggUid = "lg_rc_t1", eggType = "storybook" },
			{ eggUid = "lg_rc_w1", eggType = "wildwest" }, { eggUid = "lg_rc_x1", eggType = "seaside" },
		},
		hatchLog = {
			lg_rc_h1 = hatchEntry("md_aurora_tower", true, 2, 18),
			lg_rc_h2 = hatchEntry("ww_sunset_depot", true, 2, 19),
			lg_rc_h3 = hatchEntry("ss_coral_lighthouse", false, 1, 20),
		},
		firstRandomDone = {
			Home = true, Green = true, Shop = true, suburban = true, storybook = true, wildwest = true, modern = true, seaside = true,
		},
		stamps = { Home = 30, Green = 27, Shop = 25, suburban = 14, storybook = 41, wildwest = 66, modern = 133, seaside = 58 },
		wishes = emptyWishes(),
		goals = { mapleLane = true, brickPath = true },
		guestbook = { wave = 12, cozy = 4, wow = 9, love = 6 },
		settings = { reducedMotion = false },
		visits = 3,
		lastSeen = S,
		coins = 812345,
		lifetimeCoins = 9400000,
		incomeAt = S,
		incomeRemainder = 0.75,
		starterGranted = true,
		shop = {
			window = w,
			bought = { Suburban = 2, Modern = 1, Seaside = 1, Green = 1 },
			count = {
				Green = 12, Home = 6, Shop = 3, Garden = 4, Cottage = 3, Market = 2, Storybook = 5, WildWest = 4, Modern = 6, Seaside = 3,
				Suburban = 9,
			},
		},
		land = { level = 4 },
		decorOwned = { path = 1, hedge = 2 },
		-- first places 985 (6 Celestials 600, 5 Mythics 300, 3 classic Rares 75, a common 10) + tiers modern:Celestial,
		-- wildwest:Celestial (140 each), classic:Rare 40 + peak 15 x 10 + land 2..4 (3 x 25) = 1530 (level 10: 1400..1699)
		city = {
			xp = 1530, level = 10, placedPeak = 15, landLevel = 4,
			distinct = distinct,
			signatures = signatures,
			tiers = { ["modern:Celestial"] = true, ["wildwest:Celestial"] = true, ["classic:Rare"] = true },
		},
	}
end

-- (6) free-build-era save with free poses (land 1). See POSE_EXPECT for what each item must become.
saves.legacy_freepose = function(S: number, _window: number?): any
	local items = {
		{ id = "sb_porch_bungalow", x = 0, z = 0, r = 0 }, -- plain legacy item: untouched
		{ id = "sb_foursquare", x = 2, z = 2, r = 0, cx = 2.5625, cz = 2.5, rot = 15 }, -- valid free pose: kept
		{ id = "sb_cape_cottage", x = 5, z = 5, r = 0, cx = 1.5, cz = 1.5, rot = 30 }, -- inconsistent: legacy cell 5,5
		{ id = "ct_cube_house", x = 6, z = 1, r = 1, cx = 6.3, cz = 1.5, rot = 90 }, -- off the 1/16 lattice: legacy 6,1
		{ id = "cy_capsule_flat", x = 0, z = 6, r = 2, cx = 0.5 }, -- partial (no cz): legacy 0,6
		{ id = "vc_row_house", x = 7, z = 3, r = 1, cx = 7.9375, cz = 3.5, rot = 45 }, -- sticks out of x <= 8: legacy 7,3
		{ id = "mv_timber_cottage", x = 2, z = 2, r = 0, cx = 2.75, cz = 2.5, rot = 0 }, -- overlaps sb_foursquare: storage
		{ id = "jp_tea_stall", x = 4, z = 6, r = 2, cx = 4.5, cz = 6.5, rot = 180 }, -- snapped with free fields: fields dropped
		{ id = "in_brick_workshop", x = 1.25, z = 6, r = 0, cx = 1.5625, cz = 6.25, rot = 0 }, -- legacy x garbage: rebuilt x = 1
		{ id = "ad_corner_diner", x = 6, z = 6, r = 7 }, -- garbage r: folded to 3
	}
	local ids = {}
	for _, it in items do
		table.insert(ids, it.id)
	end
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = {
			items = items,
			decor = {
				{ id = "bench", x = 3, z = 1, r = 0, cx = 3.5, cz = 1.0625, rot = 30 }, -- valid free decor: kept
				{ id = "flowerbed", x = 0, z = 0, r = 0 }, -- on the porch bungalow's cell: back to the inventory
				{ id = "hedge", x = 3, z = -1, r = 0 }, -- outside land 1: back to the inventory
			},
		},
		storage = {},
		owned = ownedSet(ids),
		cradles = { unlocked = 3, slots = { false, false, false } },
		shelf = { { eggUid = "lg_fp_c1", eggType = "contemporary" }, { eggUid = "lg_fp_m1", eggType = "modern" } },
		hatchLog = {},
		firstRandomDone = {
			Home = true, Green = true, Shop = true, suburban = true, storybook = false, wildwest = false, modern = true, seaside = false,
			contemporary = true, cyberpunk = true, victorian = true, artdeco = true, medieval = true, japanese = true, industrial = true,
		},
		stamps = {
			Home = 0, Green = 0, Shop = 0, suburban = 3, storybook = 0, wildwest = 0, modern = 4, seaside = 0,
			contemporary = 2, cyberpunk = 1, victorian = 1, artdeco = 1, medieval = 1, japanese = 1, industrial = 1,
		},
		wishes = emptyWishes(),
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
		coins = 900,
		lifetimeCoins = 30000,
		incomeAt = S,
		incomeRemainder = 0,
		starterGranted = true,
		shop = { window = 0, bought = {}, count = { Suburban = 3, Contemporary = 1 } },
		shopLegacy = { window = 5, count = { Green = 4 }, bought = {} }, -- moved by an earlier load: never touched again
		land = { level = 1 },
		decorOwned = { bench = 1, flowerbed = 1, hedge = 1 },
		city = {
			xp = 300, level = 4, placedPeak = 10, landLevel = 1,
			distinct = ownedSet(ids),
			signatures = {}, tiers = {},
		},
	}
end

-- (7) QA 23 lead ruling: a suburban-pass save (BEFORE the free-build retune, no profile.migrations) holding Suburban
-- eggs bought at the old odds: two on the shelf (with a storybook egg between them), one WARMING in cradle 1 (ready
-- S + 250, started at the old 300 s; loaded 200 s later it still warms 50 s), one READY in cradle 2 (ready S - 100), a seaside egg warming in cradle 3.
-- After load every suburban egg is `suburban_classic` (same uid, slot and timers); nothing else changes.
saves.legacy_suburban_eggs = function(S: number, window: number?): any
	local w = windowOf(S, window)
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = { items = { { id = "sb_porch_bungalow", x = 1, z = 1, r = 0 }, { id = "cozy_cottage", x = 3, z = 1, r = 0 } }, decor = {} },
		storage = { sb_cape_cottage = 1 },
		owned = ownedSet({ "sb_porch_bungalow", "sb_cape_cottage", "cozy_cottage", "oak_tree" }),
		cradles = {
			unlocked = 3,
			slots = {
				{ eggUid = "lg_se_w1", eggType = "suburban", startedAt = S - 50, readyAt = S + 250 },
				{ eggUid = "lg_se_r1", eggType = "suburban", startedAt = S - 400, readyAt = S - 100 },
				{ eggUid = "lg_se_x1", eggType = "seaside", startedAt = S - 600, readyAt = S + 3000 },
			},
		},
		shelf = {
			{ eggUid = "lg_se_s1", eggType = "suburban" }, { eggUid = "lg_se_t1", eggType = "storybook" },
			{ eggUid = "lg_se_s2", eggType = "suburban" },
		},
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
			lg_se_h1 = hatchEntry("sb_porch_bungalow", false, 1, 3),
			lg_se_h2 = hatchEntry("sb_cape_cottage", false, 1, 4),
		},
		firstRandomDone = {
			Home = true, Green = true, Shop = true, suburban = true, storybook = true, wildwest = false, modern = false, seaside = true,
		},
		stamps = { Home = 0, Green = 0, Shop = 0, suburban = 2, storybook = 0, wildwest = 0, modern = 0, seaside = 0 },
		wishes = emptyWishes(),
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
		coins = 5000,
		lifetimeCoins = 9000,
		incomeAt = S,
		incomeRemainder = 0,
		starterGranted = true,
		shop = {
			window = w,
			bought = { Suburban = 1 },
			count = { Suburban = 4, Garden = 0, Cottage = 0, Market = 0, Storybook = 1, WildWest = 0, Modern = 0, Seaside = 1 },
		},
		land = { level = 1 },
		decorOwned = {},
		-- first places 2 x 40 = 80 + peak 2 x 10 = 100 XP (stored as saved)
		city = {
			xp = 100, level = 2, placedPeak = 2, landLevel = 1,
			distinct = ownedSet({ "sb_porch_bungalow", "cozy_cottage" }),
			signatures = {}, tiers = {},
		},
	}
end

-- (8) M10 (A25): saved during the Christmas event. Shelf: one christmas egg. Cradle 1: a christmas egg warming (180 s,
-- started S - 10, ready S + 170: loaded SAVED_AGO = 200 s later it is ready; LegacySpec's christmas section also loads it
-- at S + 50, still warm). Placed: Cocoa Stand (Shop, Common) next to Evergreen Lodge (Home, Legendary), plus a cottage
-- and an oak (classic); Tree Lot stored. Three christmas hatches (all new): stamps.christmas = 3,
-- firstRandomDone.christmas. Shop: three Christmas eggs bought in total (one in the load window), Suburban history kept.
-- City: first places 10 + 10 + 10 + 40, peak 4 x 10, tier christmas:Legendary 60 (the theme's only Legendary) = 170 XP,
-- level 3.
saves.xmas_event = function(S: number, window: number?): any
	local w = windowOf(S, window)
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = {
			items = {
				{ id = "xm_cocoa_stand", x = 1, z = 1, r = 0 }, { id = "xm_grand_lodge", x = 2, z = 1, r = 0 },
				{ id = "cozy_cottage", x = 3, z = 1, r = 0 }, { id = "oak_tree", x = 4, z = 1, r = 0 },
			},
			decor = {},
		},
		storage = { xm_tree_lot = 1 },
		owned = ownedSet({ "xm_cocoa_stand", "xm_grand_lodge", "xm_tree_lot", "cozy_cottage", "oak_tree" }),
		cradles = {
			unlocked = 3,
			slots = { { eggUid = "xm_e2", eggType = "christmas", startedAt = S - 10, readyAt = S + 170 }, false, false },
		},
		shelf = { { eggUid = "xm_e1", eggType = "christmas" } },
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
			xm_h1 = hatchEntry("xm_cocoa_stand", false, 1, 3),
			xm_h2 = hatchEntry("xm_grand_lodge", false, 1, 4),
			xm_h3 = hatchEntry("xm_tree_lot", false, 1, 5),
		},
		firstRandomDone = { Home = true, Green = true, Shop = true, suburban = true, christmas = true },
		stamps = { Home = 0, Green = 0, Shop = 0, suburban = 0, christmas = 3 },
		wishes = emptyWishes(),
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
		coins = 400,
		lifetimeCoins = 2600,
		incomeAt = S,
		incomeRemainder = 0,
		starterGranted = true,
		shop = { window = w, bought = { Christmas = 1 }, count = { Suburban = 2, Christmas = 3 } },
		land = { level = 1 },
		decorOwned = {},
		migrations = { freebuildEggs = true },
		city = {
			xp = 170, level = 3, placedPeak = 4, landLevel = 1,
			distinct = ownedSet({ "xm_cocoa_stand", "xm_grand_lodge", "cozy_cottage", "oak_tree" }),
			signatures = {}, tiers = { ["christmas:Legendary"] = true },
		},
	}
end

Legacy.saves = saves
Legacy.ORDER = {
	"legacy_v1_tutorial", "legacy_economy", "legacy_themes", "legacy_suburban", "legacy_rich_collector", "legacy_freepose",
	"legacy_suburban_eggs", "xmas_event",
}

-- After Rules.onLoad. eggs = shelf + cradle eggs (exactly as saved), unlocked = cradles.unlocked, step = tutorial step,
-- land = land level, level = City Level (back-filled for saves without a city; saved level otherwise, never lower).
-- Cradles (free-build economy): 3rd / 4th / 5th at City Level 2 / 4 / 7, granted on load (no XP change, never fewer).
Legacy.EXPECT = {
	legacy_v1_tutorial = { unlocked = 3, mapleLane = false, step = "earn_coins", eggs = 1, level = 2, land = 1 },
	legacy_economy = { unlocked = 3, mapleLane = false, step = "done", eggs = 4, level = 3, land = 1 },
	legacy_themes = { unlocked = 4, mapleLane = false, step = "done", eggs = 4, level = 5, land = 2 },
	legacy_suburban = { unlocked = 4, mapleLane = false, step = "done", eggs = 5, level = 5, land = 3 },
	legacy_rich_collector = { unlocked = 5, mapleLane = true, step = "done", eggs = 9, level = 10, land = 4 },
	legacy_freepose = { unlocked = 4, mapleLane = false, step = "done", eggs = 2, level = 4, land = 1 },
	legacy_suburban_eggs = { mapleLane = false, step = "done", eggs = 6, land = 1 },
	xmas_event = { unlocked = 3, mapleLane = false, step = "done", eggs = 2, level = 3, land = 1 },
}

-- legacy_freepose after load: [building id] = the saved item it must become, or "storage" (+1 copy in storage).
-- Decor: bench kept exactly; flowerbed and hedge leave plot.decor (decorOwned unchanged, so they are in the inventory).
Legacy.POSE_EXPECT = {
	sb_porch_bungalow = { x = 0, z = 0, r = 0 },
	sb_foursquare = { x = 2, z = 2, r = 0, cx = 2.5625, cz = 2.5, rot = 15 },
	sb_cape_cottage = { x = 5, z = 5, r = 0 },
	ct_cube_house = { x = 6, z = 1, r = 1 },
	cy_capsule_flat = { x = 0, z = 6, r = 2 },
	-- M14 P1: the larger level 1 (x -1..8) holds this 45-degree pose (it stuck out of the M13 x <= 7 land): kept as saved
	vc_row_house = { x = 7, z = 3, r = 1, cx = 7.9375, cz = 3.5, rot = 45 },
	mv_timber_cottage = "storage",
	jp_tea_stall = { x = 4, z = 6, r = 2 },
	in_brick_workshop = { x = 1, z = 6, r = 0, cx = 1.5625, cz = 6.25, rot = 0 },
	ad_corner_diner = { x = 6, z = 6, r = 3 },
}
-- M14 P1: the hedge at (3, -1) lies on the larger level 1 (z -2..7) and stays placed; only the flowerbed goes back
Legacy.DECOR_EXPECT = {
	kept = { { id = "bench", x = 3, z = 1, r = 0, cx = 3.5, cz = 1.0625, rot = 30 }, { id = "hedge", x = 3, z = -1, r = 0 } },
	toInventory = { flowerbed = 1 },
}

return Legacy
