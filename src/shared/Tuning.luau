--!strict
-- Economy and shop tuning: the ONE place these numbers live. Owner: Fable. Playtest hypotheses.
return {
	-- income
	INCOME_PER_MIN = { Common = 10, Uncommon = 20, Rare = 30, Legendary = 45, Mythic = 65, Celestial = 90 },
	INCOME_STAR_BONUS = 0.20,
	INCOME_TICK_SECONDS = 5,
	OFFLINE_INCOME_RATE = 0.25,
	OFFLINE_INCOME_CAP_SECONDS = 4 * 3600,
	OFFLINE_GRACE_SECONDS = 60,
	-- M13 B40 (owner decision 1, D3): no wallet cap; coins of any size load, save, show and are spent.
	-- M13 B40 (D4): income per placed building = INCOME_PER_MIN[rarity] x THEME_INCOME[theme] x (1 + 0.2 x stars); a
	-- theme not listed reads 1 (suburban and the retired classic themes garden / cottage / marketstreet).
	-- M13 lead (R13-9): every number marked FIT below is the fitted table of docs/m13/S01_fit.md (owner's pacing: 5
	-- bought eggs hatched by 3:00, rebirth 1 at about 10 min, then 20 and 40 min); re-fit with tools/m13_fast_sim.py.
	-- Retired / seasonal themes follow a ladder neighbour: christmas, storybook, seaside, modern = contemporary;
	-- wildwest = cyberpunk.
	THEME_INCOME = { -- FIT
		contemporary = 16, christmas = 16, storybook = 16, seaside = 16, modern = 16, cyberpunk = 45, wildwest = 45,
		victorian = 1000, artdeco = 2500, medieval = 250000, japanese = 600000, industrial = 9000000,
		void = 60, -- M13P3 B72 (owner-approved, HANDOFF_2026-11-18_M13_PART3_MERGED section 2): the Void Egg's income factor
	},
	-- M13P3 B70 (owner-approved Charter fees, docs/HANDOFF_2026-11-18_M13_PART3_MERGED.md section 2): coins for Charter
	-- 1, 2, 3 (profile.rebirths keeps its name). A Charter charges exactly the fee (coins above it stay) and opens the
	-- next shop rows (SHOP[row].rebirths) and wall tier. Three values: there is no fourth Charter.
	REBIRTH_FEES = { 2500, 410000, 700000000 },
	-- M14 P3 S1 (owner-approved, contract M14_PART3 4.1): earned gems. Never sold, traded or bought; kept through every
	-- Rebirth. Sources are goals and Rebirths only. REBIRTH_GEMS[n] = gems paid once for Rebirth n (Rules.payRebirthGems is
	-- the only payer: the Charter action and the load-time back-fill both call it); WISH_GEMS = gems for every claimed goal.
	REBIRTH_GEMS = { 60, 150, 400 },
	WISH_GEMS = 5,
	-- The private playtest place on Roblox (owner, 2026-11-18; group JW Interactive). The Charter is open there as in the
	-- local place; saves are still in memory only. Set to 0 before any public release.
	PLAYTEST_PLACE_ID = 100499091122138,
	-- M13 B40 (D8): coins paid once when the tutorial step completes during play (FIT)
	TUTORIAL_REWARD = { place_cottage = 50, place_tree = 50, buy_egg = 100 },
	-- M13 B40 (D9): an ordinary goal pays max(WISH_REWARD_MIN, WISH_REWARD_MINUTES x current income per minute)
	WISH_REWARD_MIN = 20,
	WISH_REWARD_MINUTES = 2,
	-- shop
	SHOP_WINDOW_SECONDS = 300,
	-- eight shop eggs, cheapest first (Suburban pass). Keys are shop rows; coin price = base * (1 + step * n) for the n-th
	-- earlier purchase of that row, n capped at stepsMax.
	-- M12 (B34, owner change 4): `vendor` = who sells the row (Shop.VENDORS): the Egg Shop's two NPCs "standard" (the
	-- affordable first egg and the lower tiers) and "premium" (the higher tiers). A new egg = one row here; nothing else.
	-- M13P2 B50 (R13-16, P2): "standard" sells all eight ladder rows; "premium" sells only the Void row (M13P3 B72).
	-- M13 (R13-6, R13-9): every row is always in stock (chance 1.0; a row absent for a 5-minute window cannot coexist
	-- with a 10-minute first run), `qty` per window paces buying, `rebirths` = rebirths needed to buy the row (D1).
	SHOP = { -- FIT (docs/m13/S01_fit.md; SIMULATED until the Part 1 hour run)
		Suburban = { egg = "suburban", base = 20, chance = 1.00, qty = { 8, 10 }, step = 0.1, stepsMax = 10, vendor = "standard", rebirths = 0 },
		Contemporary = { egg = "contemporary", base = 250, chance = 1.00, qty = { 5, 6 }, step = 0.1, stepsMax = 10, vendor = "standard", rebirths = 0 },
		Cyberpunk = { egg = "cyberpunk", base = 2000, chance = 1.00, qty = { 5, 6 }, step = 0.1, stepsMax = 10, vendor = "standard", rebirths = 1 },
		Victorian = { egg = "victorian", base = 30000, chance = 1.00, qty = { 4, 6 }, step = 0.1, stepsMax = 10, vendor = "standard", rebirths = 1 },
		ArtDeco = { egg = "artdeco", base = 250000, chance = 1.00, qty = { 4, 5 }, step = 0.1, stepsMax = 10, vendor = "standard", rebirths = 2 },
		Medieval = { egg = "medieval", base = 10000000, chance = 1.00, qty = { 3, 4 }, step = 0.1, stepsMax = 10, vendor = "standard", rebirths = 2 },
		Japanese = { egg = "japanese", base = 100000000, chance = 1.00, qty = { 3, 4 }, step = 0.1, stepsMax = 10, vendor = "standard", rebirths = 3 },
		Industrial = { egg = "industrial", base = 5000000000, chance = 1.00, qty = { 2, 3 }, step = 0.1, stepsMax = 10, vendor = "standard", rebirths = 3 },
		-- M13P3 B72 (owner-approved): the Premium vendor's one row, the Void Egg. Opens with Charter 1 (Rebirth
		-- 1), 1 or 2 per window; not in SHOP_LADDER, so it lists last. (Its M13 coin price, 100,000 +10 %, is gone: M14 P3.)
		-- M14 P3 S1 (owner-approved, contract M14_PART3 4.1.4): a GEM row. `gems` = its flat price in earned gems (no climb
		-- inside a window or over purchases); the coin price fields (base / step / stepsMax) are gone. A row has either `base`
		-- (coins) or `gems`, never both (Shop.validDef; GemsSpec asserts it over every row).
		Void = { egg = "void", gems = 60, chance = 1.00, qty = { 1, 2 }, vendor = "premium", rebirths = 1 },
		-- M10 seasonal row (A25, R-X1): offered ONLY in shop windows that start inside EVENTS.christmas (Shop.luau +
		-- Events.luau); not in SHOP_LADDER, so it lists last. Always in stock while the event is on; earned gems only (M14 P3).
		-- M11 (B11, R11-1): sold by Santa only (vendor "santa"): never by the Egg Shop's two vendors or on its board.
		-- M14 P3 S1 (contract 4.1.4): 15 earned gems, flat (was 250 coins rising to 1,500).
		Christmas = { egg = "christmas", gems = 15, chance = 1.00, qty = { 1, 2 }, event = "christmas", vendor = "santa", rebirths = 0 },
	},
	SHOP_LADDER = { "Suburban", "Contemporary", "Cyberpunk", "Victorian", "ArtDeco", "Medieval", "Japanese", "Industrial" },
	-- M13P2 B51 (R13-16, P5): the Garden Stall (Shop.VENDORS.garden) sells decor (Decor.luau ids) for earned coins, in this
	-- display order, flat prices (provisional), always in stock, no limit. `path` is not sold (old saves keep theirs).
	-- M14 P4 DC1 (contract 5a, D3's ladder 40-400, starting numbers): 25 rows, grouped garden / street / lights / winter
	-- (the group lives in Decor.luau); no Rebirth gate.
	DECOR_SHOP = {
		{ id = "flowerbed", price = 40 },
		{ id = "hedge", price = 60 },
		{ id = "round_shrub", price = 40 },
		{ id = "tulip_planter", price = 50 },
		{ id = "small_pine", price = 80 },
		{ id = "topiary_ball", price = 90 },
		{ id = "bird_bath", price = 120 },
		{ id = "rose_arch", price = 200 },
		{ id = "bench", price = 100 },
		{ id = "picket_fence", price = 60 },
		{ id = "bike_rack", price = 120 },
		{ id = "picnic_table", price = 150 },
		{ id = "flower_cart", price = 250 },
		{ id = "little_fountain", price = 300 },
		{ id = "lamp_post", price = 150 },
		{ id = "fire_bowl", price = 120 },
		{ id = "candy_lamp", price = 150 },
		{ id = "twinkle_bush", price = 180 },
		{ id = "lantern_stand", price = 200 },
		{ id = "string_lights", price = 250 },
		{ id = "snowman", price = 100 },
		{ id = "snow_sled", price = 90 },
		{ id = "gift_pile", price = 120 },
		{ id = "snow_fort", price = 200 },
		{ id = "festive_tree", price = 400 },
	},
	PRICE_STEP = 0.12,
	PRICE_STEPS_MAX = 15,
	PRICE_ROUND_TO = 5,
	-- land (themes pass): bounds = { x0, x1, z0, z1 } in cells, z = 7 is the porch-side row. M14 P1 (owner, "Approve
	-- Part 1", contract 4.3): every level is larger and contains the old level of the same number; the START 8x8 (0..7)
	-- and the meaning of every saved cell are unchanged (level 1 = START plus a ring of its own ground, BuildWorld).
	-- Every level is symmetric in x about the plot centre and ends at the porch (z1 = 7): Walls.layout asserts both.
	-- The roads save frame (Roads.luau, x -4..11, z -12..7) must contain the top level: Roads asserts it on load.
	-- Prices unchanged (economy is Part 3). Old ladder: 0..7/0..7, 0..7/-2..7, 0..7/-4..7, -1..8/-4..7, -1..8/-7..7.
	LAND = {
		{ price = 0, bounds = { -1, 8, -2, 7 } }, -- 10 x 10
		{ price = 300000, bounds = { -2, 9, -4, 7 } }, -- 12 x 12 (M13 FIT price: about 2 to 4 minutes of income at 80 % full)
		{ price = 1000000, bounds = { -2, 9, -8, 7 } }, -- 12 x 16
		{ price = 2500000, bounds = { -3, 10, -10, 7 } }, -- 14 x 18
		{ price = 5000000, bounds = { -4, 11, -12, 7 } }, -- 16 x 20
	},
	-- themed blueprint pick costs (stamps of that theme)
	THEME_PICK_COST = { Common = 5, Rare = 10, Legendary = 25, Mythic = 40, Celestial = 50 },
	-- wishes (optional city goals; never pay eggs). M13 B40 (D9): a kind listed here pays; what it pays is
	-- WISH_REWARD_MIN / WISH_REWARD_MINUTES above (Rules.wishReward), not these numbers
	WISH_COIN_REWARD = { neighbor = 20, decor = 15, joy = 40, place_more = 20, pair = 20, city_level = 40 },
	-- timed events (src/shared/Events.luau; M10 A25 / A26, rulings R-X1 / R-X2): name -> { { startUnix, stopUnix }, ... }
	-- in server time (Clock.now(), UTC), start included, stop excluded; a string is an alias (that event's state).
	-- M11 (owner, R11-1): it snows from now until the owner takes it out. THE OWNER'S SWITCH is the `snowfall` line:
	-- delete it (or set it to {}) and the snow, Santa (and his Visit row) and the Christmas egg sale all stop together;
	-- eggs and buildings already owned stay and still hatch.
	EVENTS = {
		snowfall = { { 0, math.huge } },
		christmas = "snowfall", -- the Christmas egg (Santa's row) is on exactly while it snows
	},
	-- day-night cycle (M11 B10, owner: 12 min, night half as long as day; src/shared/DayNight.luau, src/client/Sky.luau):
	-- seconds per cycle and of day, and the clock hours where night starts / ends (World's window lights use the same)
	DAYNIGHT = { cycle = 720, day = 480, nightFrom = 18, nightTo = 6.5 },
	-- M12 B32: moving road lanes (src/server/RoadLanes.luau): belt speed in studs / s (default walk is 16) and the still
	-- run-out at each street end in studs. M14 S1: speed 6 -> 20 (owner approved "about 20"; 16 makes walking against the
	-- flow stand still, 24 pushes a walker back at 8)
	ROAD = { speed = 20, runOut = 8 },
}
