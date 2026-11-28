--!strict
-- QA fixtures (egg pass, W5). Pure tables, NO services, nothing here runs in a live game:
--  * `saves`: profiles as SAVED (schema v1, current key names), used by the Studio-only Game.debug.loadFixture to
--    test the real load path (Profiles.loadSaved -> Rules.onLoad). The first five are pre-economy saves (old saves);
--    the economy-pass ones follow them.
--    RulesSpec section 15 carries its own inline copies of the same tables; keep the two in step.
--  * `layouts`: busy-plot layouts for studio/QA_BusyPlot.luau (Game.debug.fillPlot and own-plot fills).
-- Every save builder takes S = the time the profile was saved; loadFixture passes S = now - 200, so cradle and
-- wish timers sit where these comments say.

local Fixtures = {}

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

-- each builder is (S: number, ...) -> profile; rich_shop also takes the shop window index
local saves: { [string]: any } = {}

-- (a) mid-tutorial: cottage + oak placed (City Charm 2), tutorial flowerbed wish on the board, cradles empty
saves.mid_tutorial = function(S: number): any
	local wishes = emptyWishes()
	wishes.Home.list = {
		{ uid = "fx_tut", kind = "decor", params = { decor = "flowerbed", count = 1, building = "cozy_cottage" }, tutorial = true, visitsAt = 0 },
	}
	return {
		v = 1,
		tutorial = { step = "wish_flowerbed", done = false },
		plot = { items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 2, z = 4, r = 0 } }, decor = {} },
		storage = {},
		owned = { cozy_cottage = true, oak_tree = true },
		cradles = { unlocked = 2, slots = { false, false, false } },
		shelf = {},
		hatchLog = { starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1), starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2) },
		firstRandomDone = { Home = false, Green = false, Shop = false },
		stamps = { Home = 0, Green = 0, Shop = 0 },
		wishes = wishes,
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
	}
end

-- (b) post-tutorial: Tree-Cottage-Bakery in a row (City Charm 4) + flowerbed, one wish per family, timers running
saves.post_tutorial = function(S: number): any
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = {
			items = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "corner_bakery", x = 4, z = 4, r = 0 } },
			decor = { { id = "flowerbed", x = 3, z = 5, r = 0 } },
		},
		storage = {},
		owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true },
		cradles = { unlocked = 2, slots = { false, false, false } },
		shelf = {},
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
			fx_m1 = hatchEntry("corner_bakery", false, 0, 3),
		},
		firstRandomDone = { Home = false, Green = false, Shop = false },
		stamps = { Home = 0, Green = 0, Shop = 0 },
		wishes = {
			Home = { list = { { uid = "fx_w1", kind = "joy", params = { joy = 6 }, visitsAt = 0 } }, nextRefillAt = S + 1200 },
			Green = { list = { { uid = "fx_w2", kind = "decor", params = { decor = "bench", count = 1 }, visitsAt = 0 } }, nextRefillAt = S + 1200 },
			Shop = { list = { { uid = "fx_w3", kind = "visit", params = { target = "any" }, visitsAt = 0 } }, nextRefillAt = S + 1200 },
		},
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
	}
end

-- (c) Maple Lane: commons 3x3 (City Charm 23), goal done, 3 cradles, brick path, boards at cap
saves.maple_lane = function(S: number): any
	local pattern = {
		{ "oak_tree", "cozy_cottage", "oak_tree" },
		{ "cozy_cottage", "corner_bakery", "cozy_cottage" },
		{ "oak_tree", "cozy_cottage", "oak_tree" },
	}
	local items = {}
	for row = 1, 3 do
		for col = 1, 3 do
			table.insert(items, { id = pattern[row][col], x = col + 1, z = row + 1, r = 0 })
		end
	end
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = { items = items, decor = { { id = "flowerbed", x = 1, z = 3, r = 0 }, { id = "path", x = 3, z = 5, r = 0 } } },
		storage = { fruit_stand = 1 },
		owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, fruit_stand = true },
		cradles = { unlocked = 3, slots = { false, false, false } },
		shelf = {},
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
			fx_m1 = hatchEntry("corner_bakery", false, 0, 3),
			fx_m2 = hatchEntry("fruit_stand", false, 1, 4),
		},
		firstRandomDone = { Home = true, Green = true, Shop = true },
		stamps = { Home = 3, Green = 2, Shop = 1 },
		wishes = {
			Home = {
				list = {
					{ uid = "fx_w4", kind = "joy", params = { joy = 25 }, visitsAt = 2 },
					{ uid = "fx_w5", kind = "visit", params = { target = "any" }, visitsAt = 2 },
				},
				nextRefillAt = 0,
			},
			Green = {
				list = {
					{ uid = "fx_w6", kind = "decor", params = { decor = "bench", count = 1 }, visitsAt = 2 },
					{ uid = "fx_w7", kind = "neighbor", params = { building = "oak_tree", family = "Shop" }, visitsAt = 2 },
				},
				nextRefillAt = 0,
			},
			Shop = { list = { { uid = "fx_w8", kind = "joy", params = { joy = 26 }, visitsAt = 2 } }, nextRefillAt = S + 1500 },
		},
		goals = { mapleLane = true, brickPath = true },
		guestbook = { wave = 1, cozy = 0, wow = 2, love = 0 },
		settings = { reducedMotion = false },
		visits = 2,
		lastSeen = S,
	}
end

-- (d) eggs and wishes: cradle 1 READY (cozy), cradle 2 warming (market, ready at S + 1740), a sprout on the shelf,
-- wishes on the board (one satisfied), stamps, hatchLog in the current table format
saves.eggs_and_wishes = function(S: number): any
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = {
			items = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "corner_bakery", x = 4, z = 4, r = 0 } },
			decor = { { id = "flowerbed", x = 3, z = 5, r = 0 } },
		},
		storage = { lily_pond = 1, oak_tree = 1, brick_rowhouse = 1 },
		owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, lily_pond = true, brick_rowhouse = true, fruit_stand = true },
		cradles = {
			unlocked = 2,
			slots = {
				{ eggUid = "fx_g7", eggType = "cozy", startedAt = S - 1000, readyAt = S - 100 },
				{ eggUid = "fx_g8", eggType = "market", startedAt = S - 60, readyAt = S + 1740 },
				false,
			},
		},
		shelf = { { eggUid = "fx_g9", eggType = "sprout" } },
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
			fx_m1 = hatchEntry("corner_bakery", false, 0, 3),
			fx_g4 = hatchEntry("brick_rowhouse", false, 1, 4),
			fx_g5 = hatchEntry("oak_tree", true, 2, 5),
			fx_g6 = hatchEntry("lily_pond", false, 1, 6),
		},
		firstRandomDone = { Home = true, Green = true, Shop = true },
		stamps = { Home = 5, Green = 3, Shop = 2 },
		wishes = {
			Home = {
				list = {
					{ uid = "fx_w1", kind = "neighbor", params = { building = "cozy_cottage", family = "Green" }, visitsAt = 0 },
					{ uid = "fx_w2", kind = "joy", params = { joy = 6 }, visitsAt = 0 },
				},
				nextRefillAt = 0,
			},
			Green = { list = { { uid = "fx_w3", kind = "decor", params = { decor = "bench", count = 1, building = "oak_tree" }, visitsAt = 0 } }, nextRefillAt = S + 900 },
			Shop = { list = {}, nextRefillAt = S + 300 },
		},
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 1, wow = 0, love = 0 },
		settings = { reducedMotion = true },
		visits = 1,
		lastSeen = S,
	}
end

-- (e) early v1 (before build step 2): no `visits`, no goals.brickPath, no lastSeen; tutorial at hatch_tree with
-- the sprout starter warming in cradle 2 (ready at S + 5)
saves.early_v1 = function(S: number): any
	return {
		v = 1,
		tutorial = { step = "hatch_tree", done = false },
		plot = { items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 } }, decor = {} },
		storage = {},
		owned = { cozy_cottage = true },
		cradles = {
			unlocked = 2,
			slots = { false, { eggUid = "starter_sprout_1", eggType = "starter_sprout", startedAt = S - 20, readyAt = S + 5 }, false },
		},
		shelf = {},
		hatchLog = { starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1) },
		firstRandomDone = { Home = false, Green = false, Shop = false },
		stamps = { Home = 0, Green = 0, Shop = 0 },
		wishes = emptyWishes(),
		goals = { mapleLane = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
	}
end

-- ===== Economy pass (E3). The five saves above are the "old saves" (no coins / shop / starterGranted) and stay as
-- they were. The ones below cover the new state and every removed tutorial step. RulesSpec section 15 (19, 20, 24) carries inline
-- copies; keep the two in step.

Fixtures.SAVED_AGO = 200 -- loadFixture saves "200 s ago"
-- Mirror of Tuning.SHOP_WINDOW_SECONDS, used ONLY when a caller does not pass the shop window index (Fixtures has no
-- requires and no services). Game.debug.loadFixture should pass Shop.windowIndex(Clock.now(), Tuning) as 2nd argument.
local SHOP_WINDOW_FALLBACK = 300

local function oldTutorialBase(S: number, step: string): any
	return {
		v = 1,
		tutorial = { step = step, done = false },
		plot = {
			items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 2, z = 4, r = 0 } },
			decor = { { id = "flowerbed", x = 3, z = 5, r = 0 } },
		},
		storage = {},
		owned = { cozy_cottage = true, oak_tree = true },
		cradles = { unlocked = 2, slots = { false, false, false } },
		shelf = {},
		hatchLog = { starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1), starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2) },
		firstRandomDone = { Home = false, Green = false, Shop = false },
		stamps = { Home = 0, Green = 0, Shop = 0 },
		wishes = emptyWishes(),
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
	}
end

-- (f) OLD save at the removed step load_bakery_egg: flowerbed wish claimed, the unhatched starter_market on the shelf
saves.tut_load_bakery_egg = function(S: number): any
	local p = oldTutorialBase(S, "load_bakery_egg")
	p.shelf = { { eggUid = "fx_sm", eggType = "starter_market" } }
	return p
end

-- (g) OLD save at the removed step hatch_bakery: the starter_market warming in cradle 1 (ready at S + 30)
saves.tut_hatch_bakery = function(S: number): any
	local p = oldTutorialBase(S, "hatch_bakery")
	p.cradles.slots[1] = { eggUid = "fx_sm", eggType = "starter_market", startedAt = S - 30, readyAt = S + 30 }
	return p
end

-- (h) OLD save at the removed step place_bakery: the Corner Bakery hatched, waiting in storage
saves.tut_place_bakery = function(S: number): any
	local p = oldTutorialBase(S, "place_bakery")
	p.storage = { corner_bakery = 1 }
	p.owned.corner_bakery = true
	p.hatchLog.fx_sm = hatchEntry("corner_bakery", false, 0, 3)
	return p
end
-- (the removed step wish_flowerbed is saves.mid_tutorial above)

-- (i) NEW save right after the first join: the two starters, nothing else, wallet empty
saves.fresh_economy = function(S: number): any
	return {
		v = 1,
		tutorial = { step = "hatch_cottage", done = false },
		plot = { items = {}, decor = {} },
		storage = {},
		owned = {},
		cradles = {
			unlocked = 2,
			slots = {
				{ eggUid = "starter_cozy_1", eggType = "starter_cozy", startedAt = S, readyAt = S },
				{ eggUid = "starter_sprout_1", eggType = "starter_sprout", startedAt = S, readyAt = S + 25 },
				false,
			},
		},
		shelf = {},
		hatchLog = {},
		firstRandomDone = { Home = false, Green = false, Shop = false },
		stamps = { Home = 0, Green = 0, Shop = 0 },
		wishes = emptyWishes(),
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
		coins = 0,
		lifetimeCoins = 0,
		incomeAt = S,
		incomeRemainder = 0,
		starterGranted = true,
		shop = { window = 0, bought = { Green = 0, Home = 0, Shop = 0 }, count = { Green = 0, Home = 0, Shop = 0 } },
	}
end

-- (j) NEW save, rich, with shop history INSIDE the load window: 2 Sprouts + 1 Cozy bought this window, lifetime
-- counts 7 / 3 / 1, 5000 coins, two bought eggs on the shelf. `window` = the shop window index at load time.
saves.rich_shop = function(S: number, window: number?): any
	local w = window or math.floor((S + Fixtures.SAVED_AGO) / SHOP_WINDOW_FALLBACK)
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = {
			items = {
				{ id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 },
				{ id = "corner_bakery", x = 4, z = 4, r = 0 }, { id = "flower_garden", x = 3, z = 3, r = 0 },
				{ id = "brick_rowhouse", x = 6, z = 1, r = 0 },
			},
			decor = {},
		},
		storage = { fruit_stand = 1 },
		owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, flower_garden = true, brick_rowhouse = true, fruit_stand = true },
		cradles = { unlocked = 2, slots = { false, false, false } },
		shelf = { { eggUid = "fx_b1", eggType = "sprout" }, { eggUid = "fx_b2", eggType = "cozy" } },
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
			fx_b0 = hatchEntry("flower_garden", false, 1, 3),
		},
		firstRandomDone = { Home = true, Green = true, Shop = true },
		stamps = { Home = 2, Green = 4, Shop = 1 },
		wishes = {
			Home = { list = { { uid = "fx_r1", kind = "joy", params = { joy = 9 } } }, nextRefillAt = S + 1200 },
			Green = { list = {}, nextRefillAt = S + 600 },
			Shop = { list = {}, nextRefillAt = S + 900 },
		},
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
		shop = { window = w, bought = { Green = 2, Home = 1, Shop = 0 }, count = { Green = 7, Home = 3, Shop = 1 } },
	}
end

-- ===== Themes pass (T3, docs/CITY_LEVEL.md). Economy-era saves (no city / land / decorOwned) and themes-era saves.
-- RulesSpec section 25 carries inline copies; keep the two in step.

local function econBase(S: number): any
	return {
		v = 1,
		tutorial = { step = "done", done = true },
		plot = { items = {}, decor = {} },
		storage = {},
		owned = {},
		cradles = { unlocked = 2, slots = { false, false, false } },
		shelf = {},
		hatchLog = {
			starter_cozy_1 = hatchEntry("cozy_cottage", false, 0, 1),
			starter_sprout_1 = hatchEntry("oak_tree", false, 0, 2),
		},
		firstRandomDone = { Home = true, Green = true, Shop = true },
		stamps = { Home = 1, Green = 2, Shop = 0 },
		wishes = emptyWishes(),
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = S,
		coins = 300,
		lifetimeCoins = 900,
		incomeAt = S,
		incomeRemainder = 0,
		starterGranted = true,
		shop = { window = 0, bought = { Green = 0, Home = 0, Shop = 0 }, count = { Green = 3, Home = 1, Shop = 0 } },
	}
end
Fixtures.econBase = econBase

-- (r) M10 A26 snowfall test city (docs/m10/A26_snowfall_plan.md): six buildings with a snowy-roof variant and five
-- without on the free 8x8 start (legacy cells, so FreebuildSpec also compares it with the old Likes algorithm), plus
-- three in storage to Place during an event. Snowy roofs (World SNOW.ids): cozy_cottage (classic roof part, 1 star),
-- sb_maple_ranch (alone: 0 stars, so its holiday-warm windows show the event), vc_painted_cottage (1 star), jp_tea_stall,
-- mv_market_hall, ww_sunset_depot (retired Mythic, Emissive lanterns); stored sb_twin_gable. No snowy roof: oak_tree,
-- sb_lantern_estate (AlwaysLit), vc_clock_conservatory (glass roof), ct_cube_house (flat), in_loading_dock; stored
-- cy_capsule_flat and a second cozy_cottage. Column x = 7 stays free for Move tests. Likes: cozy-oak and
-- painted-conservatory are Home-Green pairs = 4. Nothing here is event-specific: the snowfall changes no profile field.
saves.snow_event = function(S: number): any
	local p = econBase(S)
	p.plot.items = {
		{ id = "cozy_cottage", x = 1, z = 1, r = 0 }, { id = "oak_tree", x = 2, z = 1, r = 0 },
		{ id = "sb_maple_ranch", x = 4, z = 1, r = 0 }, { id = "sb_lantern_estate", x = 6, z = 1, r = 0 },
		{ id = "vc_painted_cottage", x = 1, z = 4, r = 0 }, { id = "vc_clock_conservatory", x = 2, z = 4, r = 0 },
		{ id = "jp_tea_stall", x = 4, z = 4, r = 0 }, { id = "ct_cube_house", x = 6, z = 4, r = 0 },
		{ id = "mv_market_hall", x = 1, z = 6, r = 0 }, { id = "in_loading_dock", x = 3, z = 6, r = 0 },
		{ id = "ww_sunset_depot", x = 5, z = 6, r = 0 },
	}
	p.storage = { sb_twin_gable = 1, cy_capsule_flat = 1, cozy_cottage = 1 }
	p.owned = {}
	for _, it in p.plot.items do
		p.owned[it.id] = true
	end
	for id in p.storage do
		p.owned[id] = true
	end
	return p
end

-- (k) economy-era save with PLACED decor (two flowerbeds, a bench, a path) and decor / joy goals on the board:
-- the met bench goal stays claimable, the unmet lamp goal and the joy goal are replaced.
saves.decor_placed = function(S: number): any
	local p = econBase(S)
	p.plot.items = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "corner_bakery", x = 4, z = 4, r = 0 } }
	p.plot.decor = {
		{ id = "flowerbed", x = 3, z = 5, r = 0 }, { id = "flowerbed", x = 1, z = 1, r = 0 },
		{ id = "bench", x = 5, z = 5, r = 1 }, { id = "path", x = 6, z = 6, r = 0 },
	}
	p.storage = { fruit_stand = 1 }
	p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, fruit_stand = true }
	p.wishes.Green.list = { { uid = "fx_d1", kind = "decor", params = { decor = "bench", count = 1 } } }
	p.wishes.Shop.list = { { uid = "fx_d2", kind = "decor", params = { decor = "lamp_post", count = 1 } } }
	p.wishes.Home.list = { { uid = "fx_d3", kind = "joy", params = { joy = 9 } } }
	p.wishes.Home.nextRefillAt, p.wishes.Green.nextRefillAt, p.wishes.Shop.nextRefillAt = S + 900, S + 900, S + 900
	return p
end

-- (l) economy-era Maple Lane holder who stored most of the city before the pass: only 2 placed, 3 cradles (an egg
-- warming in the 3rd), goal true. The back-filled XP (50) is below level 3 (130); the goal guarantees level 3.
saves.maple_holder = function(S: number): any
	local p = econBase(S)
	p.plot.items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 4, z = 4, r = 0 } }
	p.storage = { cozy_cottage = 3, oak_tree = 3, corner_bakery = 1 }
	p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true }
	p.cradles = { unlocked = 3, slots = { false, false, { eggUid = "fx_mh", eggType = "sprout", startedAt = S - 10, readyAt = S + 290 } } }
	p.goals = { mapleLane = true, brickPath = true }
	return p
end

-- (m) themes-era themed collector: land 2, Wild West + Modern buildings (a Mythic placed in the new strip), the Lantern
-- Lofts signature already seen, a second Lofts and a Goldwind Mill (signature not seen yet) in storage, theme books,
-- a Wild West egg on the shelf, two benches owned (one placed, one in the inventory).
saves.themed_collector = function(S: number): any
	local p = econBase(S)
	p.plot.items = {
		{ id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 2, z = 4, r = 0 },
		{ id = "md_maple_bungalow", x = 4, z = 4, r = 0 }, { id = "md_corner_cafe", x = 4, z = 3, r = 0 },
		{ id = "ww_adobe_casita", x = 1, z = 1, r = 0 }, { id = "md_lantern_lofts", x = 4, z = -1, r = 2 },
	}
	p.plot.decor = { { id = "bench", x = 0, z = 0, r = 0 } }
	p.storage = { md_lantern_lofts = 1, ww_goldwind_mill = 1, flower_garden = 1 }
	p.owned = {
		cozy_cottage = true, oak_tree = true, flower_garden = true, md_maple_bungalow = true, md_corner_cafe = true,
		ww_adobe_casita = true, md_lantern_lofts = true, ww_goldwind_mill = true,
	}
	p.cradles = { unlocked = 3, slots = { false, false, false } }
	p.shelf = { { eggUid = "fx_t1", eggType = "wildwest" } }
	p.firstRandomDone = { Home = true, Green = true, Shop = true, wildwest = true, modern = true }
	p.stamps = { Home = 4, Green = 6, Shop = 2, wildwest = 13, modern = 31 }
	p.coins, p.lifetimeCoins = 2500, 40000
	p.land = { level = 2 }
	p.decorOwned = { bench = 2 }
	-- xp: 3 Rares 75 + Mythic 60 + 3 commons 30 + modern Rare tier 40 + peak 6 x 10 + land 2 25 = 290 (level 4: 230..349)
	p.city = {
		xp = 290, level = 4, placedPeak = 6, landLevel = 2,
		distinct = {
			cozy_cottage = true, oak_tree = true, flower_garden = true, md_maple_bungalow = true, md_corner_cafe = true,
			ww_adobe_casita = true, md_lantern_lofts = true,
		},
		signatures = { md_lantern_lofts = true },
		tiers = { ["modern:Rare"] = true },
	}
	return p
end

-- (n) themes-era expanded city: land 3 (z -4..7), a row standing on the bought strips. Must round-trip unchanged.
saves.expanded_city = function(S: number): any
	local p = econBase(S)
	p.plot.items = {
		{ id = "cozy_cottage", x = 0, z = -4, r = 0 }, { id = "oak_tree", x = 1, z = -4, r = 0 },
		{ id = "corner_bakery", x = 2, z = -4, r = 0 }, { id = "flower_garden", x = 3, z = -3, r = 0 },
		{ id = "cozy_cottage", x = 5, z = 6, r = 0 },
	}
	p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, flower_garden = true }
	p.cradles = { unlocked = 3, slots = { false, false, false } }
	p.firstRandomDone = { Home = true, Green = true, Shop = true, wildwest = false, modern = false }
	p.stamps = { Home = 1, Green = 2, Shop = 0, wildwest = 0, modern = 0 }
	p.land = { level = 3 }
	p.decorOwned = {}
	-- xp: 4 commons 40 + peak 5 x 10 + land levels 2 and 3 (2 x 25) = 140 (level 3)
	p.city = {
		xp = 140, level = 3, placedPeak = 5, landLevel = 3,
		distinct = { cozy_cottage = true, oak_tree = true, corner_bakery = true, flower_garden = true },
		signatures = {}, tiers = {},
	}
	return p
end

-- (o) damaged save: land level 1 but cells outside 0..7 (an oak at z = -2, a bakery at x = 8, a hedge at z = -1).
-- Migrate returns the two buildings to storage and the hedge to the inventory (owned), deleting nothing.
saves.expanded_broken = function(S: number): any
	local p = econBase(S)
	p.plot.items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = 3, z = -2, r = 0 }, { id = "corner_bakery", x = 8, z = 4, r = 0 } }
	p.plot.decor = { { id = "hedge", x = 0, z = -1, r = 0 } }
	p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true }
	p.land = { level = 1 }
	return p
end

-- (o2) M14 P1 (lead ruling on F1, item 5): with the larger level 1 (x -1..8, z -2..7) expanded_broken now FITS (it
-- loads unchanged). This one keeps the repair path tested: an oak at x -2, a bakery at x 9 and a hedge at z -3 lie off
-- the M14 level 1; migrate returns the two buildings to storage and the hedge to the inventory, deleting nothing.
saves.expanded_broken_m14 = function(S: number): any
	local p = econBase(S)
	p.plot.items = { { id = "cozy_cottage", x = 3, z = 4, r = 0 }, { id = "oak_tree", x = -2, z = 2, r = 0 }, { id = "corner_bakery", x = 9, z = 4, r = 0 } }
	p.plot.decor = { { id = "hedge", x = 0, z = -3, r = 0 } }
	p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true }
	p.land = { level = 1 }
	return p
end

-- ===== Suburban pass (worker 4, docs/CATALOG_8EGGS.md "Migration"). RulesSpec section 31 carries an inline copy.

-- (p) themes-era save with the OLD three shop rows (Green / Home / Shop): lifetime counts 5 / 2 / 1, this window 1 / 1 / 0,
-- a Garden Park (sprout) and a Market Street (market) egg on the shelf, a Cottage Lane (cozy) egg warming in cradle 1
-- (ready at S + 600), family books 5 / 3 / 1. Once Tuning has Garden / Cottage / Market the old lifetime counts are
-- dropped (lead ruling: the new rows start at their base price) and this window's allowance moves there; the eggs keep
-- their type and hatch their old pools.
saves.three_key_shop = function(S: number, window: number?): any
	local w = window or math.floor((S + Fixtures.SAVED_AGO) / SHOP_WINDOW_FALLBACK)
	local p = econBase(S)
	p.plot.items = { { id = "oak_tree", x = 2, z = 4, r = 0 }, { id = "cozy_cottage", x = 3, z = 4, r = 0 } }
	p.owned = { cozy_cottage = true, oak_tree = true, flower_garden = true }
	p.storage = { flower_garden = 1 }
	p.shelf = { { eggUid = "fx_k1", eggType = "sprout" }, { eggUid = "fx_k2", eggType = "market" } }
	p.cradles = { unlocked = 2, slots = { { eggUid = "fx_k3", eggType = "cozy", startedAt = S - 300, readyAt = S + 600 }, false, false } }
	p.stamps = { Home = 3, Green = 5, Shop = 1, wildwest = 0, modern = 0 }
	p.firstRandomDone = { Home = true, Green = true, Shop = true, wildwest = false, modern = false }
	p.coins, p.lifetimeCoins = 1200, 5000
	p.shop = { window = w, bought = { Green = 1, Home = 1, Shop = 0 }, count = { Green = 5, Home = 2, Shop = 1 } }
	p.land = { level = 1 }
	p.decorOwned = {}
	-- xp: oak + cottage + flower garden 3 x 10 + peak 2 x 10 = 50 (level 2); no tier (the classic Common tier needs all six)
	p.city = {
		xp = 50, level = 2, placedPeak = 2, landLevel = 1,
		distinct = { cozy_cottage = true, oak_tree = true, flower_garden = true },
		signatures = {}, tiers = {},
	}
	return p
end

-- ===== Free-build pass (worker 08, docs/FREEBUILD_PASS.md section 2). A pure-legacy expanded city already exists
-- (expanded_city, land 3 with negative cells), so there is no separate old_grid_city.

-- Contract form of a pose, the same rule as Footprint.write (Fixtures has no requires; FreebuildSpec proves every entry
-- equals Footprint.write(copy, pose) and passes Footprint.check): legacy x = floor(cx), z = floor(cz),
-- r = round(rot / 90) % 4 always; cx / cz / rot only when the pose is not snapped (cell centre AND multiple of 90).
local function posed(id: string, cx: number, cz: number, rot: number): any
	local it: any = { id = id, x = math.floor(cx), z = math.floor(cz), r = math.floor(rot / 90 + 0.5) % 4 }
	if not (cx - math.floor(cx) == 0.5 and cz - math.floor(cz) == 0.5 and rot % 90 == 0) then
		it.cx, it.cz, it.rot = cx, cz, rot
	end
	return it
end
Fixtures.posed = posed

-- Every pose of the free-build city (FreebuildSpec checks them; poses checked numerically with a Python port of
-- Footprint: smallest gap between two footprints 0.0011 cell, all inside land 3 = x 0..7, z -4..7).
-- Neighbours (Footprint.neighbors): 1-2 (1.0625 apart), 3-4 (exactly 1.125: the edge of the reach, counts),
-- 6-7 (1.0), 8-9 (1.0), 9-10 (1.0625); 5, 11, 12 alone. Neighbor Likes: 1+1+1+1+0+1+1+1+2+1+0+0 = 10.
Fixtures.FREEBUILD_ITEMS = {
	{ "ct_glass_bungalow", 1.5625, -3.375, 15 }, -- 1 Home, free, negative cell, 15-degree step
	{ "jp_bamboo_teahouse", 2.625, -3.375, 0 }, -- 2 Green, off-grid centre, rot 0
	{ "cy_noodle_bar", 4.5, -2.5, 90 }, -- 3 Shop, snapped (saved as the OLD shape x 4, z -3, r 1)
	{ "vc_row_house", 4.5, -1.375, 30 }, -- 4 Home, 30 degrees, centre 1.125 from 3
	{ "ad_corner_diner", 6.5, -0.5, 345 }, -- 5 Shop, cell centre but 345 degrees (free)
	{ "mv_timber_cottage", 2, 1, 90 }, -- 6 Home, centre on a cell corner (x 2, z 1)
	{ "in_loading_dock", 3, 1, 270 }, -- 7 Green, centre on a cell corner
	{ "oak_tree", 5.5, 4.5, 0 }, -- 8 Green, snapped (old shape)
	{ "cozy_cottage", 5.5, 5.5, 180 }, -- 9 Home, snapped, r 2
	{ "corner_bakery", 6.5625, 5.5, 0 }, -- 10 Shop, 1/16 off the cell centre
	{ "cy_capsule_flat", 0.5, 6.5, 0 }, -- 11 Home, snapped
	{ "jp_tea_stall", 7.375, 7.375, 75 }, -- 12 Shop, 75 degrees in the far corner
} :: { { any } }
Fixtures.FREEBUILD_DECOR = {
	{ "flowerbed", 1.5625, -2.3125, 0 }, -- by 1 (1.0625 from its centre)
	{ "bench", 3.5, 2.5, 120 },
	{ "lamp_post", 7.5, -3.5, 0 }, -- snapped (old shape)
	{ "hedge", 4.375, 4.5, 15 },
} :: { { any } }

-- (q) free-build city: mixed classic + new themes, land 3, free / snapped / legacy-shaped poses, decor, two goals that a
-- free layout meets (timber cottage next to a Green; a flowerbed by the glass bungalow).
saves.freebuild_mixed = function(S: number): any
	local p = econBase(S)
	p.plot.items, p.plot.decor = {}, {}
	local owned: { [string]: boolean }, distinct: { [string]: boolean } = {}, {}
	for _, e in Fixtures.FREEBUILD_ITEMS do
		table.insert(p.plot.items, posed(e[1], e[2], e[3], e[4]))
		owned[e[1]] = true
		distinct[e[1]] = true
	end
	local decorOwned: { [string]: number } = {}
	for _, e in Fixtures.FREEBUILD_DECOR do
		table.insert(p.plot.decor, posed(e[1], e[2], e[3], e[4]))
		decorOwned[e[1]] = (decorOwned[e[1]] or 0) + 1
	end
	p.owned = owned
	p.decorOwned = decorOwned
	p.cradles = { unlocked = 3, slots = { false, false, false } }
	p.firstRandomDone = { Home = true, Green = true, Shop = true, wildwest = false, modern = false }
	p.stamps = { Home = 1, Green = 2, Shop = 0, wildwest = 0, modern = 0 }
	p.land = { level = 3 }
	p.wishes.Home.list = { { uid = "fx_fb1", kind = "neighbor", params = { building = "mv_timber_cottage", family = "Green" } } }
	p.wishes.Green.list = { { uid = "fx_fb2", kind = "decor", params = { decor = "flowerbed", count = 1, building = "ct_glass_bungalow" } } }
	p.wishes.Home.nextRefillAt, p.wishes.Green.nextRefillAt, p.wishes.Shop.nextRefillAt = S + 900, S + 900, S + 900
	-- xp: 11 Commons 110 + 1 Rare (jp_bamboo_teahouse) 25 + peak 12 x 10 + land levels 2 and 3 (2 x 25) = 305 (level 4)
	p.city = { xp = 305, level = 4, placedPeak = 12, landLevel = 3, distinct = distinct, signatures = {}, tiers = {} }
	return p
end

-- ===== M13P2 B54: player roads (contract M13_PART2 P7, P8). A roads string from cells by the Roads.encode rule
-- (Fixtures has no requires; RoadsSpec proves roadsOf == Roads.encode): bit (z + 8) * 16 + (x + 4) for z -8..7 and
-- (M14 P1) 256 + (z + 12) * 16 + (x + 4) for z -12..-9, x -4..11; hex digit k holds bits 4(k-1) .. 4(k-1)+3.
-- "1:" + 64 digits while no cell lies below z -8, else "2:" + 80 digits.
local function roadsOf(cells: { { number } }): string
	local digits = table.create(80, 0)
	local wide = false
	for _, c in cells do
		local i = if c[2] >= -8 then (c[2] + 8) * 16 + (c[1] + 4) else 256 + (c[2] + 12) * 16 + (c[1] + 4)
		wide = wide or i >= 256
		digits[i // 4 + 1] = bit32.bor(digits[i // 4 + 1], 2 ^ (i % 4))
	end
	local n = if wide then 80 else 64
	local out = {}
	for k = 1, n do
		out[k] = string.format("%x", digits[k])
	end
	return (if wide then "2:" else "1:") .. table.concat(out)
end
Fixtures.roadsOf = roadsOf
-- the plan's example street (contract section 3): row z 3 across x 0..7 plus a lane x 3, z 4..7 (12 tiles)
Fixtures.ROADS_STREET = {
	{ 0, 3 }, { 1, 3 }, { 2, 3 }, { 3, 3 }, { 4, 3 }, { 5, 3 }, { 6, 3 }, { 7, 3 }, { 3, 4 }, { 3, 5 }, { 3, 6 }, { 3, 7 },
} :: { { number } }

-- (s) the example street on the free start (land 1) with buildings on both kerbs: row z 2 facing the street (r 0),
-- row z 4 facing it (r 2) on both sides of the lane
saves.roads_street = function(S: number): any
	local p = econBase(S)
	local north = { "sb_porch_bungalow", "sb_cape_cottage", "sb_maple_ranch", "sb_twin_gable", "sb_foursquare", "sb_stone_cottage", "sb_dormer_house", "sb_garden_colonial" }
	local south = { [0] = "st_toadstool_cottage", [1] = "ss_beach_hut", [2] = "ss_shell_shop", [4] = "st_teapot_tearoom", [5] = "st_boot_house", [6] = "ss_boathouse", [7] = "sb_wraparound" }
	p.plot.items = {}
	p.owned = {}
	for x = 0, 7 do
		table.insert(p.plot.items, { id = north[x + 1], x = x, z = 2, r = 0 })
		p.owned[north[x + 1]] = true
		if south[x] then
			table.insert(p.plot.items, { id = south[x], x = x, z = 4, r = 2 })
			p.owned[south[x]] = true
		end
	end
	p.plot.roads = roadsOf(Fixtures.ROADS_STREET)
	p.cradles = { unlocked = 3, slots = { false, false, false } }
	p.land = { level = 1 }
	p.decorOwned = {}
	return p
end

-- (t) land 3 (x 0..7, z -4..7) with roads touching every land edge (row z 1 across x 0..7, lane x 4 from z -4 to the
-- porch row 7), a legacy `path` decor beside the road at (5, 0) and four buildings off the road
saves.roads_edge = function(S: number): any
	local p = econBase(S)
	local cells = {}
	for x = 0, 7 do
		table.insert(cells, { x, 1 })
	end
	for z = -4, 7 do
		if z ~= 1 then
			table.insert(cells, { 4, z })
		end
	end
	p.plot.items = {
		{ id = "cozy_cottage", x = 2, z = 0, r = 0 }, { id = "corner_bakery", x = 6, z = 2, r = 2 },
		{ id = "brick_rowhouse", x = 2, z = 2, r = 2 }, { id = "oak_tree", x = 6, z = -2, r = 0 },
	}
	p.plot.decor = { { id = "path", x = 5, z = 0, r = 0 } }
	p.owned = { cozy_cottage = true, corner_bakery = true, brick_rowhouse = true, oak_tree = true }
	p.decorOwned = { path = 1 }
	p.plot.roads = roadsOf(cells)
	p.cradles = { unlocked = 3, slots = { false, false, false } }
	p.land = { level = 3 }
	return p
end

-- ===== M13P3 B70: Charter cities (contract M13_PART3 4B). A small city (four buildings, a placed bench, storage, a shelf
-- egg, a warming nest egg, a stamped book, land 2, a road) at rebirths 0 / 1 / 2 with coins a little above the next fee
-- (Tuning.REBIRTH_FEES 2500 / 410000 / 700000000: the Charter can be signed at once), at 3 (none left), and an old
-- debug-era save at 4 (loads unchanged, no next Charter, wall tier 3).
local function charterCity(S: number, rebirths: number, coins: number): any
	local p = econBase(S)
	p.plot.items = {
		{ id = "cozy_cottage", x = 2, z = 4, r = 0 }, { id = "oak_tree", x = 3, z = 4, r = 0 },
		{ id = "corner_bakery", x = 5, z = 4, r = 2 }, { id = "sb_porch_bungalow", x = 1, z = 1, r = 0 },
	}
	p.plot.decor = { { id = "bench", x = 4, z = 6, r = 1 } }
	p.plot.roads = roadsOf({ { 4, 2 }, { 4, 3 } })
	p.storage = { fruit_stand = 1 }
	p.owned = { cozy_cottage = true, oak_tree = true, corner_bakery = true, sb_porch_bungalow = true, fruit_stand = true }
	p.decorOwned = { bench = 1 }
	p.shelf = { { eggUid = "fx_ch_shelf", eggType = "suburban" } }
	p.cradles = { unlocked = 3, slots = { { eggUid = "fx_ch_nest", eggType = "suburban", startedAt = S - 10, readyAt = S + 3000 }, false, false } }
	p.land = { level = 2 }
	p.rebirths = rebirths
	p.coins = coins
	p.lifetimeCoins = coins + 5000
	return p
end
saves.charter_0 = function(S: number): any
	return charterCity(S, 0, 2600)
end
saves.charter_1 = function(S: number): any
	return charterCity(S, 1, 420000)
end
saves.charter_2 = function(S: number): any
	return charterCity(S, 2, 701000000)
end
saves.charter_3 = function(S: number): any
	return charterCity(S, 3, 50000)
end
saves.charter_old4 = function(S: number): any
	return charterCity(S, 4, 50000)
end

Fixtures.saves = saves

-- What each save must show after loading (publicState): joy.total (Neighbor Likes), cradles.unlocked, goals.mapleLane,
-- tutorial step (old steps mapped, docs/SAVES_MIGRATION.md), eggs = shelf + cradle eggs (never more than saved).
-- Old saves load with coins 0 (no back-pay); new saves keep their wallet (plus up to 200 s of income).
-- Themes pass: `joy` is the Neighbor Likes total (publicState.joy.total, unchanged), `level` the back-filled City Level
-- (publicState.city.level = Rules.cityScore), `land` the land level. rich_shop owns all six classic commons (XP 130):
-- it back-fills to level 3 (exactly the 130 threshold), so it now has 3 cradles (the City Level unlock), one more than it saved.
-- Free-build economy: cradles 3 / 4 / 5 at City Level 2 / 4 / 7 (granted on load, never fewer, no XP change); maple_holder's
-- XP is raised only to the 3rd-cradle threshold (LEVELS[2] = 40; its back-fill is already 50), so it stays level 2.
-- M13 B40 (D5): the nine decorations (oak, flower garden, ...) give and get no Neighbor Likes, so every `joy` below that
-- had one next to a Like dropped (mid_tutorial 2 -> 0, post_tutorial 4 -> 2, maple_lane 23 -> 7, eggs_and_wishes 4 -> 2,
-- tut_* 2 -> 0, rich_shop 6 -> 2, decor_placed 4 -> 2, maple_holder 2 -> 0, three_key_shop 2 -> 0, freebuild_mixed 10 -> 8,
-- snow_event 4 -> 2). Income lost by it is paid back by the old-city top-up (Rules.migrate, D6).
Fixtures.EXPECT = {
	mid_tutorial = { joy = 0, unlocked = 3, mapleLane = false, step = "earn_coins", eggs = 0, level = 2, land = 1 },
	post_tutorial = { joy = 2, unlocked = 3, mapleLane = false, step = "done", eggs = 0, level = 2, land = 1 },
	maple_lane = { joy = 7, unlocked = 3, mapleLane = true, step = "done", eggs = 0, level = 3, land = 1 },
	eggs_and_wishes = { joy = 2, unlocked = 3, mapleLane = false, step = "done", readyCradle = 1, warmingCradle = 2, eggs = 3, level = 2, land = 1 },
	early_v1 = { joy = 0, unlocked = 2, mapleLane = false, step = "hatch_tree", eggs = 1, level = 1, land = 1 },
	tut_load_bakery_egg = { joy = 0, unlocked = 3, mapleLane = false, step = "earn_coins", eggs = 1, level = 2, land = 1 },
	tut_hatch_bakery = { joy = 0, unlocked = 3, mapleLane = false, step = "earn_coins", eggs = 1, level = 2, land = 1 },
	tut_place_bakery = { joy = 0, unlocked = 3, mapleLane = false, step = "earn_coins", eggs = 0, level = 2, land = 1 },
	fresh_economy = { joy = 0, unlocked = 2, mapleLane = false, step = "hatch_cottage", eggs = 2, level = 1, land = 1 },
	rich_shop = { joy = 2, unlocked = 3, mapleLane = false, step = "done", eggs = 2, level = 3, land = 1 },
	decor_placed = { joy = 2, unlocked = 3, mapleLane = false, step = "done", eggs = 0, level = 2, land = 1 },
	maple_holder = { joy = 0, unlocked = 3, mapleLane = true, step = "done", eggs = 1, level = 2, land = 1 },
	themed_collector = { unlocked = 4, mapleLane = false, step = "done", eggs = 1, level = 4, land = 2 },
	expanded_city = { unlocked = 3, mapleLane = false, step = "done", eggs = 0, level = 3, land = 3 },
	expanded_broken = { joy = 0, unlocked = 3, mapleLane = false, step = "done", eggs = 0, level = 2, land = 1 },
	expanded_broken_m14 = { joy = 0, unlocked = 3, mapleLane = false, step = "done", eggs = 0, level = 2, land = 1 },
	three_key_shop = { joy = 0, unlocked = 3, mapleLane = false, step = "done", eggs = 3, level = 2, land = 1 },
	-- free-build pass: Neighbor Likes by distance (Footprint.neighbors); poses render / round-trip unchanged in every slot
	freebuild_mixed = { joy = 8, unlocked = 4, mapleLane = false, step = "done", eggs = 0, level = 4, land = 3 },
}

-- busy-plot layouts ----------------------------------------------------------------------------------------
local BUILDING_IDS = {
	"cozy_cottage", "brick_rowhouse", "blue_townhouse", "treehouse_flat", "clocktower_manor",
	"oak_tree", "flower_garden", "lily_pond", "topiary_arch", "rainbow_fountain",
	"corner_bakery", "fruit_stand", "book_nook", "ice_cream_parlor", "grand_market_hall",
}
local DECOR_IDS = { "flowerbed", "lamp_post", "bench", "hedge", "path" }

-- returns {items = {{id,x,z,r}}, decor = {{id,x,z,r}}, storage = {[id] = count}}
local layouts: { [string]: () -> any } = {}

-- every one of the 64 cells holds a building (all 15 kinds, rares included, so every star stage shows)
layouts.busy_64 = function(): any
	local items, storage = {}, {}
	for x = 0, 7 do
		for z = 0, 7 do
			local id = BUILDING_IDS[(x * 8 + z) % #BUILDING_IDS + 1]
			table.insert(items, { id = id, x = x, z = z, r = (x + z) % 4 })
			storage[id] = (storage[id] or 0) + 1
		end
	end
	return { items = items, decor = {}, storage = storage }
end

-- the decor cap (40) plus buildings on every remaining cell: 40 decor (z 0..4) + 24 buildings (z 5..7) = 64 cells
layouts.busy_decor = function(): any
	local items, decor, storage = {}, {}, {}
	for x = 0, 7 do
		for z = 0, 7 do
			if z <= 4 then
				table.insert(decor, { id = DECOR_IDS[(x + z) % #DECOR_IDS + 1], x = x, z = z, r = 0 })
			else
				local id = BUILDING_IDS[(x * 3 + z) % #BUILDING_IDS + 1]
				table.insert(items, { id = id, x = x, z = z, r = 0 })
				storage[id] = (storage[id] or 0) + 1
			end
		end
	end
	return { items = items, decor = decor, storage = storage }
end

-- every cell holds one of the Suburban / Storybook / Seaside buildings (the three newest art sets, Mythic and
-- Celestial included) for the busy-neighbourhood performance check
local NEW3_IDS = {
	"sb_porch_bungalow", "sb_cape_cottage", "sb_maple_ranch", "sb_twin_gable", "sb_foursquare", "sb_stone_cottage",
	"sb_garden_colonial", "sb_dormer_house", "sb_wraparound", "sb_turret_house", "sb_stonegate_lodge", "sb_lantern_estate",
	"st_toadstool_cottage", "st_teapot_tearoom", "st_boot_house", "st_wishing_well", "st_cuckoo_clock_shop", "st_hedge_maze",
	"st_beanstalk_house", "st_starlight_library", "ss_beach_hut", "ss_shell_shop", "ss_boathouse", "ss_tide_pool_park",
	"ss_carousel_pier", "ss_kite_dunes", "ss_ferris_wheel", "ss_coral_lighthouse",
}
layouts.busy_new3 = function(): any
	local items, storage = {}, {}
	for x = 0, 7 do
		for z = 0, 7 do
			local id = NEW3_IDS[(x * 8 + z) % #NEW3_IDS + 1]
			table.insert(items, { id = id, x = x, z = z, r = 0 })
			storage[id] = (storage[id] or 0) + 1
		end
	end
	return { items = items, decor = {}, storage = storage }
end

Fixtures.layouts = layouts
Fixtures.BUILDING_IDS = BUILDING_IDS
Fixtures.DECOR_IDS = DECOR_IDS
-- M10 A26: Likes by hand (two Home-Green pairs, FreebuildSpec checks it); level / cradles come from the back-fill
Fixtures.EXPECT.snow_event = { joy = 2, mapleLane = false, step = "done", eggs = 0, land = 1 }
-- M13P2 B54: the roads cities keep every item and every road cell (RoadsSpec)
Fixtures.EXPECT.roads_street = { mapleLane = false, step = "done", eggs = 0, land = 1 }
Fixtures.EXPECT.roads_edge = { mapleLane = false, step = "done", eggs = 0, land = 3 }
-- M13P3 B70: the Charter cities keep everything; `rebirths` and the plot's WallTier (nil = no wall) after loading
for name, rb in { charter_0 = 0, charter_1 = 1, charter_2 = 2, charter_3 = 3, charter_old4 = 4 } do
	Fixtures.EXPECT[name] = { mapleLane = false, step = "done", eggs = 2, land = 2, rebirths = rb, wallTier = if rb > 0 then math.min(rb, 3) else nil }
end

-- Free-build pass (worker 12, appended): the legacy-era saves in src/server/FixturesLegacy.luau join `saves` / `EXPECT`
-- under their own "legacy_" names, so Game.debug.loadFixture("legacy_rich_collector") works with no Game change.
-- Optional: without that module (not synced) nothing changes here. Existing names are never overwritten.
do
	local mod: any = script.Parent and script.Parent:FindFirstChild("FixturesLegacy")
	local ok, L = false, nil
	if mod then
		ok, L = pcall(require, mod)
	end
	if ok and type(L) == "table" and type(L.saves) == "table" then
		for name, build in L.saves do
			if Fixtures.saves[name] == nil then
				Fixtures.saves[name] = build
				Fixtures.EXPECT[name] = if type(L.EXPECT) == "table" then L.EXPECT[name] else nil
			end
		end
		Fixtures.legacy = L
	end
end

return Fixtures
