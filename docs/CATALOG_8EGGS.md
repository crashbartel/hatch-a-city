# Catalog for eight eggs: buildings, eggs, odds, shop rows, migration (worker 4, Suburban pass)

Contract: `docs/SUBURBAN_PASS.md`. Files only: nothing here was run (no Studio, no Luau runner on this machine). Python was
used only for numbers (roll and lineup parity, via the same maths as `tools/themes_sim.py` / `tools/shop_sim.py`).

Files changed: `src/shared/{Buildings,Eggs,Blueprint,Shop}.luau`, `src/server/{Rules,Fixtures,Profiles}.luau`,
`src/tests/{CatalogSpec,ShopSpec,RulesSpec,SharedSpec}.luau`, `src/client/{ShopPanel,Boards,Inventory}.luau`, new
`studio/BuildPlaceholders.luau`, this doc.

## 1. Themes (ladder order = shop order)

| # | theme id | player name | shop row (`Tuning.SHOP` key) | egg id | egg name | book (stamps key) | first-egg key |
|---|---|---|---|---|---|---|---|
| 1 | `suburban` | Classic Suburban | `Suburban` | `suburban` | Classic Suburban egg | `suburban` | `suburban` |
| 2 | `garden` | Garden Park | `Garden` (was `Green`) | `sprout` | Garden Park egg | `Green` (alias `garden`) | `Green` |
| 3 | `cottage` | Cottage Lane | `Cottage` (was `Home`) | `cozy` | Cottage Lane egg | `Home` (alias `cottage`) | `Home` |
| 4 | `marketstreet` | Market Street | `Market` (was `Shop`) | `market` | Market Street egg | `Shop` (alias `marketstreet`) | `Shop` |
| 5 | `storybook` | Storybook Village | `Storybook` | `storybook` | Storybook Village egg | `storybook` | `storybook` |
| 6 | `wildwest` | Wild West | `WildWest` | `wildwest` | Wild West egg | `wildwest` | `wildwest` |
| 7 | `modern` | Modern | `Modern` | `modern` | Modern egg | `modern` | `modern` |
| 8 | `seaside` | Seaside Boardwalk | `Seaside` | `seaside` | Seaside Boardwalk egg | `seaside` | `seaside` |

- `Buildings.THEMES` is the list above (ids, ladder order); `Buildings.THEME_NAME[theme]` / `Buildings.themeName(theme)`
  give the player names. `"classic"` is no longer any building's theme but stays a VIEW: `Buildings.byTheme.classic` =
  the original 15 in their old order; `Buildings.isClassicTheme("garden" | "cottage" | "marketstreet" | "classic")`,
  `Buildings.isClassic(idOrBuilding)`. `Buildings.byFamily` is still classic-only (5 per family).
- Each building gains `tierTheme`: `"classic"` for the original 15, its theme otherwise (see section 8, CityLevel).
- Wildcards: only the three classic Rares, unchanged. Suburban Commons have `maxHeight = 8` (contract); every other
  envelope is the themes-pass table.
- Starters (`starter_cozy`, `starter_sprout`, `starter_market`) are unchanged, never sold (CatalogSpec checks every
  `Tuning.SHOP` egg is a non-starter), and get the theme of their building (cottage / garden / marketstreet).

## 2. Full catalog (59 buildings)

| # | id | name | theme | family | rarity | art | signature |
|---|---|---|---|---|---|---|---|
| 1 | `sb_porch_bungalow` | Porchlight Bungalow | suburban | Home | Common | blender |  |
| 2 | `sb_cape_cottage` | Cape Cottage | suburban | Home | Common | blender |  |
| 3 | `sb_maple_ranch` | Maple Ranch | suburban | Home | Common | blender |  |
| 4 | `sb_twin_gable` | Twin Gable Duplex | suburban | Home | Common | blender |  |
| 5 | `sb_foursquare` | Craftsman Foursquare | suburban | Home | Rare | blender |  |
| 6 | `sb_stone_cottage` | Stone Chimney Cottage | suburban | Home | Rare | blender |  |
| 7 | `sb_garden_colonial` | Garden Colonial | suburban | Home | Rare | blender |  |
| 8 | `sb_dormer_house` | Blue Dormer House | suburban | Home | Rare | blender |  |
| 9 | `sb_wraparound` | Wraparound Porch House | suburban | Home | Legendary | blender |  |
| 10 | `sb_turret_house` | Turret Corner House | suburban | Home | Legendary | blender |  |
| 11 | `sb_stonegate_lodge` | Stonegate Lodge | suburban | Home | Legendary | blender |  |
| 12 | `sb_lantern_estate` | Lantern Hill Estate | suburban | Home | Mythic | blender | `estate_lights` |
| 13 | `oak_tree` | Oak Tree | garden | Green | Common | blender |  |
| 14 | `flower_garden` | Flower Garden | garden | Green | Common | placeholder |  |
| 15 | `lily_pond` | Lily Pond | garden | Green | Uncommon | placeholder |  |
| 16 | `topiary_arch` | Topiary Arch | garden | Green | Uncommon | placeholder |  |
| 17 | `rainbow_fountain` | Rainbow Fountain | garden | Green | Rare | placeholder |  |
| 18 | `cozy_cottage` | Cozy Cottage | cottage | Home | Common | blender |  |
| 19 | `brick_rowhouse` | Brick Rowhouse | cottage | Home | Common | placeholder |  |
| 20 | `blue_townhouse` | Blue Townhouse | cottage | Home | Uncommon | placeholder |  |
| 21 | `treehouse_flat` | Treehouse Flat | cottage | Home | Uncommon | placeholder |  |
| 22 | `clocktower_manor` | Clocktower Manor | cottage | Home | Rare | placeholder |  |
| 23 | `corner_bakery` | Corner Bakery | marketstreet | Shop | Common | blender |  |
| 24 | `fruit_stand` | Fruit Stand | marketstreet | Shop | Common | placeholder |  |
| 25 | `book_nook` | Book Nook | marketstreet | Shop | Uncommon | placeholder |  |
| 26 | `ice_cream_parlor` | Ice Cream Parlor | marketstreet | Shop | Uncommon | placeholder |  |
| 27 | `grand_market_hall` | Grand Market Hall | marketstreet | Shop | Rare | placeholder |  |
| 28 | `st_toadstool_cottage` | Toadstool Cottage | storybook | Home | Rare | placeholder |  |
| 29 | `st_teapot_tearoom` | Teapot Tea Room | storybook | Shop | Rare | placeholder |  |
| 30 | `st_boot_house` | Button Boot House | storybook | Home | Legendary | placeholder |  |
| 31 | `st_wishing_well` | Wishing Well Green | storybook | Green | Legendary | placeholder |  |
| 32 | `st_cuckoo_clock_shop` | Cuckoo Clock Shop | storybook | Shop | Mythic | placeholder | `mythic` |
| 33 | `st_hedge_maze` | Hedge Maze Garden | storybook | Green | Mythic | placeholder | `mythic` |
| 34 | `st_beanstalk_house` | Beanstalk Sky House | storybook | Home | Celestial | placeholder | `celestial` |
| 35 | `st_starlight_library` | Starlight Library | storybook | Shop | Celestial | placeholder | `celestial` |
| 36 | `ww_adobe_casita` | Adobe Casita | wildwest | Home | Rare | blender |  |
| 37 | `ww_general_store` | Dusty General Store | wildwest | Shop | Rare | blender |  |
| 38 | `ww_pueblo_tower` | Pueblo Tower | wildwest | Home | Legendary | blender |  |
| 39 | `ww_soda_parlor` | Sarsaparilla Parlor | wildwest | Shop | Legendary | blender |  |
| 40 | `ww_goldwind_mill` | Goldwind Mill | wildwest | Green | Mythic | blender | `mill_unfold` |
| 41 | `ww_sunset_depot` | Sunset Depot | wildwest | Shop | Mythic | blender | `depot_lanterns` |
| 42 | `ww_starfall_lodge` | Starfall Mesa Lodge | wildwest | Home | Celestial | blender | `lodge_stack` |
| 43 | `ww_sunstone_observatory` | Sunstone Observatory | wildwest | Green | Celestial | blender | `observatory_open` |
| 44 | `md_maple_bungalow` | Maple Bungalow | modern | Home | Rare | blender |  |
| 45 | `md_corner_cafe` | Glass Corner Cafe | modern | Shop | Rare | blender |  |
| 46 | `md_balcony_row` | Balcony Row | modern | Home | Legendary | blender |  |
| 47 | `md_pocket_park` | Rooftop Pocket Park | modern | Green | Legendary | blender |  |
| 48 | `md_lantern_lofts` | Lantern Lofts | modern | Home | Mythic | blender | `lofts_lightup` |
| 49 | `md_skylight_market` | Skylight Market | modern | Shop | Mythic | blender | `market_unfold` |
| 50 | `md_aurora_tower` | Aurora Tower | modern | Home | Celestial | blender | `tower_rise` |
| 51 | `md_garden_spire` | Sky Garden Spire | modern | Green | Celestial | blender | `spire_bloom` |
| 52 | `ss_beach_hut` | Striped Beach Hut | seaside | Home | Rare | placeholder |  |
| 53 | `ss_shell_shop` | Seashell Shop | seaside | Shop | Rare | placeholder |  |
| 54 | `ss_boathouse` | Blue Boathouse | seaside | Home | Legendary | placeholder |  |
| 55 | `ss_tide_pool_park` | Tide Pool Park | seaside | Green | Legendary | placeholder |  |
| 56 | `ss_carousel_pier` | Carousel Pier | seaside | Shop | Mythic | placeholder | `mythic` |
| 57 | `ss_kite_dunes` | Kite Hill Dunes | seaside | Green | Mythic | placeholder | `mythic` |
| 58 | `ss_ferris_wheel` | Sunset Ferris Wheel | seaside | Shop | Celestial | placeholder | `celestial` |
| 59 | `ss_coral_lighthouse` | Coral Star Lighthouse | seaside | Home | Celestial | placeholder | `celestial` |

`Buildings.order` (stable UI order) keeps the old positions: the 15 classics (1-15), wildwest (16-23), modern (24-31),
then suburban (32-43), storybook (44-51), seaside (52-59). Storybook / Seaside Mythic and Celestial use the GENERIC
signature moments `mythic` / `celestial` (`Buildings.GENERIC_SIGNATURES`; Fx `signature_mythic` / `signature_celestial`
exist; `Signature.entryFor` builds a generic entry from the rarity). The Place event fires once per building id as for
every signature building. Named signatures stay one building each (9 incl. `estate_lights`).

## 3. Placeholder ideas for the 16 new buildings (one line each, for a future art pass)

All 1 x 1 cell, front (door) = -Z, closed shells, no text. `studio/BuildPlaceholders.luau` builds exactly these.

| id | idea (silhouette first) | placeholder height |
|---|---|---|
| `st_toadstool_cottage` | mushroom house: white stem, big red cap with white spots, round door and windows, flower bed | ~8 |
| `st_teapot_tearoom` | teapot-shaped tea room: round blue body, spout, white handle, lid with gold knob, pink awning | ~7 |
| `st_boot_house` | giant button boot: toe box, tall shaft with gold buttons and red laces, plum gable roof and chimney on top | ~13 |
| `st_wishing_well` | lawn with a roofed stone well and crank, tall hedge arch behind with two lanterns | ~12 |
| `st_cuckoo_clock_shop` | tall carved clock tower: steep plum roof, big cream clock face with a lit ring, pine-cone weights, balcony, cuckoo | ~17 |
| `st_hedge_maze` | low hedge maze rings with an entrance path, central four-ball topiary tower, glowing gold gem on top | ~15 |
| `st_beanstalk_house` | twisting beanstalk from a mound up to a cloud with a little red-roofed cottage and a star above | ~26.5 |
| `st_starlight_library` | tower of eight giant stacked books (pages showing), domed reading room, gold spire and star | ~20 |
| `ss_beach_hut` | striped hut on short stilts, wide deck, coral pitched roof, beach towel | ~7.3 |
| `ss_shell_shop` | spiral seashell (shrinking whorls) with a counter and striped awning at the opening | ~7.7 |
| `ss_boathouse` | tall blue boathouse on piles over water, navy gable, slip door with a coral boat, flag pole | ~13.6 |
| `ss_tide_pool_park` | sand with two rock pools and boulders, tall white lifeguard tower with a coral cabin, yellow umbrella | ~9.8 |
| `ss_carousel_pier` | pier deck with a round carousel: ring of poles and horses, stepped blue canopy, lit ring, flag | ~16.8 |
| `ss_kite_dunes` | two sand dunes with grass tufts, tall pole flying four diamond kites with tails, glowing top | ~18 |
| `ss_ferris_wheel` | two-storey striped boardwalk pavilion carrying a small Ferris wheel (radius 3.4) with gondolas and a lit hub | ~22 |
| `ss_coral_lighthouse` | tapered coral/white striped lighthouse on coral rocks, navy gallery, lit lantern room, coral cone cap, star | ~26.4 |

Recipe details: child Models `Base`, `stage1_lights` (Neon warm windows / crown gems), `stage2_extras`, `stage3_resident`
(World shows stage n at >= n stars), PrimaryPart `Root`, `CollisionBox`, attributes `Placeholder = true`, `Theme`,
`Rarity`, `Family`, `Signature` (Mythic/Celestial), `ArtSource = "placeholder"`, `Parts`, `Height`. It never touches a
model under the same name whose `Placeholder` attribute is not true, and no other id. It reports footprint > 7.4 or
height over the rarity envelope as WARN lines. Run:
`print(table.concat(loadstring(game.ServerStorage.HAC_Recipes.BuildPlaceholders.Source)()(), "\n"))`.

## 4. Eggs, odds, hatch times (`src/shared/Eggs.luau`; weights live there, prices/stock in Tuning)

Every egg rolls ONLY its own theme (CatalogSpec: table check + 200,000 deterministic rolls per shop egg, all eight, and
RulesSpec 31a hatches every building of every shop egg through `Rules.apply("Hatch")`). The shown odds are built from
the same `weights` table the roll uses: `Eggs.odds` (percent) and `Eggs.displayOdds` (whole tenths of a percent that add
up to exactly 100.0 % by building and by rarity; largest remainder if a future total does not divide 1000).

| egg | hatch s (later) | first egg s | odds (by rarity; per building) | source |
|---|---|---|---|---|
| `suburban` | 300 | 20 | Common 68% (4 x 17%); Rare 22% (4 x 5.5%); Legendary 9% (3 x 3%); Mythic 1% (Lantern Hill Estate) | worker 3 |
| `sprout` | 300 | 60 | Common 60% (2 x 30%); Uncommon 32% (2 x 16%); Rare 8% | unchanged |
| `cozy` | 900 | 60 | Common 64% (2 x 32%); Uncommon 30% (2 x 15%); Rare 6% | unchanged |
| `market` | 1800 | 60 | Common 64% (2 x 32%); Uncommon 30% (2 x 15%); Rare 6% | unchanged |
| `storybook` | 1800 | 180 | Rare 80% (2 x 40%); Legendary 15% (2 x 7.5%); Mythic 4.4% (2 x 2.2%); Celestial 0.6% (2 x 0.3%) | worker 3 |
| `wildwest` | 2700 | 300 | Rare 70% (2 x 35%); Legendary 22% (2 x 11%); Mythic 7% (2 x 3.5%); Celestial 1% (2 x 0.5%) | unchanged |
| `modern` | 2700 | 300 | same as wildwest | unchanged |
| `seaside` | 3600 | 300 | Rare 50% (2 x 25%); Legendary 30% (2 x 15%); Mythic 15% (2 x 7.5%); Celestial 5% (2 x 2.5%) | worker 3 |

The three new eggs use worker 3's proposal (`docs/ECONOMY_8EGGS.md` section 9; SIMULATION estimates). CatalogSpec's
exact-count parity rows were recomputed for these weights; if they are retuned again those rows SKIP (purity and
frequency checks still run on the live table).

**Not applied (lead's decision):** worker 3 also proposes new odds and hatch times for `sprout` (600 s, first 45 s,
15/15/25/25/20), `cozy` (first 60, 12/12/25/25/26), `market` (1,200 s, first 90 s, 10/10/25/25/30) and `modern`
(30/30/13.5/13.5/5/5/1.5/1.5 %), plus per-type `firstHatchSeconds` on the classic eggs. My brief and the contract keep
the existing five eggs unchanged in what they roll, and CatalogSpec (`PRE`, Wild West / Modern checks, parity rows),
SharedSpec ("eggs contract weights", 100k distribution, exhaustive Blueprint search) and `tools/economy_sim.py` pin those
tables. If you accept them: edit the `types` literal / `THEMED_TYPES` in `Eggs.luau`, then update those spec
expectations (worker 4 can do it on request; new parity counts come from re-running the same LCG over the new weights).
Open question from worker 3 (section 6.5 there): surplus stamps after a book is complete have no use yet.
Worker 3's Suburban first hatch (20 s) and Seaside hatch (3,600 s) differ from `docs/RESEARCH_EGG_LOOP.md` D10 (300 s /
<= 2,700 s); I followed worker 3 (the economy owner) and note it here.

Egg ids `suburban`, `storybook`, `seaside` have no family (`Eggs.familyOf` nil) even though every Suburban building is a
Home: a family would collide with the Cottage Lane first-egg flag. `Eggs.firstKey` = the theme id. `Eggs.RANDOM_ORDER`
is the ladder; `Eggs.NAME` / `Eggs.nameOf` the player names; `Eggs.THEME_EGG[theme]` the egg of every theme
(garden -> sprout, ...); `Eggs.topRarity(egg)`.

## 5. Shop (`src/shared/Shop.luau`)

Mechanics unchanged (hash, lineup, price, allowance, errors; the parity numbers in ShopSpec still hold for the frozen
themes-pass rows). New:
- `Shop.LADDER` (display order), `Shop.rows(T)` (valid rows in ladder order, unknown keys after by price), the lineup
  anchor is still `Shop.families(T)[1]` = the cheapest row: with the contract numbers that is `Suburban`, so it is in
  stock in every window by construction (ShopSpec: 10,000 windows, and still at chance 0).
- `Shop.LEGACY_KEYS = {Green = "Garden", Home = "Cottage", Shop = "Market"}`, `Shop.resolveKey(key, T)` (an old client's
  "Green" buys the Garden row), `Shop.migrateKeys(profile, T)` (section 6).
- `Shop.view(profile, now, T).offers[i]`: `key` (= `family`, kept), `egg`, `name`, `theme`, `themeName`, `price`,
  `nextPrice`, `stock`, `bought`, `left`, `inStock`, `state` (`in_stock` / `sold_out` / `not_this_time`), `cheapest`,
  `hatchSeconds` (first-egg aware), `firstEgg`, `topRarity`, `topBuilding` (silhouette id), `odds = {total, byRarity =
  {{rarity, tenths, percent, text, count}}, byBuilding = {{id, name, rarity, tenths, percent, text, owned}}}`,
  `collection = {have, total}`, `stamps = {book, have, pick = {id, name, rarity, cost, need, eggs}?}` (`eggs` = "about n
  more eggs", stamps needed / expected stamps of the next egg of that kind; `docs/RESEARCH_EGG_LOOP.md` D3).
- `BuyEgg` payload: `{key | family, price, nonce?}`; the result adds `key` and `nextPrice`.

### What the lead must add to `src/shared/Tuning.luau` (exact Luau)

The code needs only these KEYS (any numbers work): the eight `SHOP` rows `Suburban, Garden, Cottage, Market, Storybook,
WildWest, Modern, Seaside` with those eggs, Suburban the lowest `base` (it is the always-stocked anchor), and
`THEME_PICK_COST.Common` (the four Suburban Commons are not pickable without it, never free). Worker 3's numbers
(`docs/ECONOMY_8EGGS.md` section 9), which I recommend pasting as they are:

```lua
	SHOP = {
		Suburban = { egg = "suburban", base = 30, chance = 1.00, qty = { 2, 3 }, step = 1.0, stepsMax = 60 },
		Garden = { egg = "sprout", base = 150, chance = 0.80, qty = { 1, 2 }, step = 1.0, stepsMax = 40 },
		Cottage = { egg = "cozy", base = 600, chance = 0.70, qty = { 1, 2 }, step = 1.0, stepsMax = 40 },
		Market = { egg = "market", base = 2000, chance = 0.60, qty = { 1, 2 }, step = 0.75, stepsMax = 40 },
		Storybook = { egg = "storybook", base = 10000, chance = 0.50, qty = { 1, 2 }, step = 0.5, stepsMax = 60 },
		WildWest = { egg = "wildwest", base = 40000, chance = 0.45, qty = { 1, 2 }, step = 0.3, stepsMax = 60 },
		Modern = { egg = "modern", base = 120000, chance = 0.40, qty = { 1, 1 }, step = 0.15, stepsMax = 40 },
		Seaside = { egg = "seaside", base = 300000, chance = 0.30, qty = { 1, 1 }, step = 0.05, stepsMax = 40 },
	},
	THEME_PICK_COST = { Common = 5, Rare = 10, Legendary = 25, Mythic = 60, Celestial = 120 },
```

(Worker 3's `INCOME_PER_MIN.Uncommon = 20` and `LAND` prices are separate decisions; nothing in my files depends on
them.) The contract's starting numbers (30 / 150 / 400 / 900 / 2,000 / 4,500 / 10,000 / 25,000 with the global ladder)
would also work; ShopSpec tests the eight-row mechanics on that contract table (`T_NEW`) independently of the live
Tuning. Every row's highest price must stay <= `WALLET_CAP`: CatalogSpec now checks it (`RESEARCH_EGG_LOOP.md` D2;
worker 3's top is Seaside 900,000). Until the lead applies a block, everything keeps working on the old five rows:
specs SKIP the eight-row checks with one line each, the migration is a no-op, the tutorial buys the cheapest row (Green).

## 6. Migration (existing saves; `Rules.migrate`, called by `Rules.onLoad` on every load; idempotent)

- Shop rows: `Shop.migrateKeys` moves `shop.count` (lifetime, prices the next egg) and `shop.bought` (this window's
  allowance) from `Green` / `Home` / `Shop` to `Garden` / `Cottage` / `Market`, ADDING onto anything already under the
  new key and removing the old key, only when Tuning has the new row and not the old one. Second run: no change.
  `zeroCounts` now repairs only the keys a save has (it no longer forces Green/Home/Shop back in) and builds one 0 per
  Tuning row for a save without a shop.
- Books: saved `stamps.Home/Green/Shop` ARE the Cottage Lane / Garden Park / Market Street books (no key renamed).
  `BlueprintPick` accepts `book = "garden" | "cottage" | "marketstreet"` as aliases; `devGrant` too. New books
  `suburban`, `storybook`, `seaside` and their first-egg flags are added at 0 / false (the existing per-theme loop;
  `Rules.THEMES` = `modern, seaside, storybook, suburban, wildwest`).
- Eggs: shelf and cradle eggs keep their type, uid and timer; `sprout` / `cozy` / `market` still roll exactly their old
  pools (Rules' purity check compares egg theme with building theme: `garden` = `garden`).
- First-egg flags: classic eggs keep the family keys (`Green` / `Home` / `Shop`), so nobody gets a second short first egg.
- New profiles: exactly the two starters (unchanged); `shop.count/bought` = one 0 per Tuning row.
- Fixture `three_key_shop` (old three-row shop history, eggs of all three old kinds, family books) added to
  `src/server/Fixtures.luau` + `EXPECT`; RulesSpec 31c carries the inline copy.
- `publicState.collection[theme] = {theme, name, have, total, tiers = {{rarity, have, total, done}}}` for all eight
  themes; `publicState.books[i]` gains `theme`, `name`, `cheapestMissing`; hatch results gain `themeName`,
  `collection = {theme, name, have, total}` and `book = {book, stamps, pick}` (reveal card "Classic Suburban 3/12").

## 7. Client (worker 4 files)

- `ShopPanel`: eight rows in the server's ladder order in a scrolling list (landscape 640 x 340 panel, rows 100 px;
  portrait 366 x 640, rows 212 px). Every row always listed; "Not today" rows are greyed and still show their price.
  Row: egg icon + theme glyph, egg name, top-rarity cue (shape + "Up to Mythic"), hatch time ("First egg 1 min"),
  theme word (or the reason Buy is off), price, "then <next>", stock (icon + words), the "working toward" strip (top
  building in a ViewportFrame, dark silhouette until owned, colour once owned; "n/N collected"; "s/c stamps to a pick
  (about n eggs)"), a labelled "Odds" button (view: by rarity with shapes, by building with shapes and "(owned)", Back),
  Buy. Tutorial targets: `shop_buy_<key>`, `shop_odds_<key>`; the cheapest row's Buy box keeps `shop_buy_Green` (Hud
  coach) and its button `shop_buy_cheapest`.
- `Boards`: pedestals by name, any number: `Pedestal_<ShopKey>` (attribute `ShopKey`, else `Family`, else the name),
  plates `PedestalTag_<ShopKey>`, the stock board lists every row (eight lines, text scales). Old pedestals
  `Pedestal_Green/_Home/_Shop` show the renamed rows. The egg model carries `ShopKey`, `TopRarity`, `Pedestal`.
  The shop prompt anchors above the middle pedestal. `debugInfo().pedestals/plates` are keyed by PART name now.
- `Inventory`: theme words from `Buildings.themeName`, egg names from `Eggs.nameOf`, theme chips in ladder order with
  icons for all eight themes.

## 8. Requests to other workers / the lead

**Lead (Fable)**
1. Apply the Tuning block in section 5 (and worker 3's numbers).
2. `src/shared/CityLevel.luau` (owner not listed in the contract; please assign): make tier groups read the new field so
   the classic tiers keep their meaning (saved keys `classic:Common` etc.) and no XP shifts:
   ```lua
   local function themeOf(b: any): string
   	if type(b.tierTheme) == "string" and b.tierTheme ~= "" then
   		return b.tierTheme
   	end
   	return if type(b.theme) == "string" and b.theme ~= "" then b.theme else "classic"
   end
   ```
   Without it: CityLevelSpec's "classic Common tier" checks fail, tiers become per Garden/Cottage/Market (more, smaller
   tiers; extra XP for old saves on their next new placement), and the back-filled level of `eggs_and_wishes` /
   `maple_lane`-like saves rises (Fixtures.EXPECT `eggs_and_wishes` would become level 3 / 3 cradles). If you prefer
   per-theme tiers (also reasonable: "Garden Park Common tier"), drop `tierTheme` and update those expectations instead.
3. `src/server/Game.luau` `debug.shopWindow`: `lineup.Shop` -> `lineup.Market` (or `Shop.LEGACY_KEYS`-aware) once the
   rows are renamed ("rare_present" / "rare_absent" look for the Market Street egg).
4. Optional (research D8): collection milestones at 50 / 75 / 100 % per theme as City XP; `publicState.collection` has
   the numbers.

**Worker 8 (BuildStreet)**: eight pedestals + plates in ladder order, named and attributed exactly:
- `HAC_World.Shop.Pedestal_<ShopKey>` (BasePart, egg stands on its top face, about 2.4 studs across), attribute
  `ShopKey = "<ShopKey>"`, for `Suburban, Garden, Cottage, Market, Storybook, WildWest, Modern, Seaside`.
- `HAC_World.Shop.PedestalTag_<ShopKey>` (BasePart, attribute `ShopKey`), plate on its +X face (NormalId.Right; the
  client draws two text lines at 50 px/stud; ~4.6 x 1.8 studs as today, smaller is fine).
- `StockBoard` (+X face) will show 8 lines plus the refresh line: please make it about 6 studs tall if there is room.
- Keep `ShopCounter` (attribute `Prompt = "shop"`) and `ShopSpawn`. The old `Pedestal_Green/_Home/_Shop` may be removed
  when the eight exist (Boards maps them to Garden / Cottage / Market meanwhile).

**Worker 9 (Hud / UI / State)**
1. CRASH RISK: `Hud.luau` `sproutPrice` falls back to `Tuning.SHOP.Green.base`, which errors once the lead renames the
   rows. Use the offer with `cheapest == true` (or `Shop.families(Tuning)[1]`) and look for it by that flag, not
   `o.family == "Green"`.
2. Blueprint Book: `bookKeyOf` / `bookIds` use `UI.themeKey(b.theme) == "classic"`; classic buildings now have themes
   garden / cottage / marketstreet. Use `Blueprint.bookOf(id)` and `Blueprint.idsInBook(book)` (aliases handled), and
   `Blueprint.THEME_BOOKS` (`suburban, storybook, wildwest, modern, seaside`) instead of the local
   `THEMED_BOOKS = {"wildwest", "modern"}`. `state.books[i].name` is the player name ("Garden Park"). Suburban Commons
   cost `THEME_PICK_COST.Common`.
3. `UI.THEME` / `UI.THEME_ORDER`: add the eight theme ids with words from `Buildings.THEME_NAME` (Inventory and
   ShopPanel no longer depend on it, but HatchSequence / Hud reveal text call `UI.themeWord(result.theme)` and would show
   "garden"). `UI.eggName` should use `Eggs.nameOf` ("Garden Park egg", not "Sprout egg").
4. Reveal card: hatch results now carry `collection = {name, have, total}` and `book = {book, stamps, pick}`.
5. Coach line still targets `shop_buy_Green`; ShopPanel keeps that tag on the cheapest row. `shop_buy_cheapest` is the
   clearer name if you change it.

**Worker 10 (Fx / HatchSequence / eggs)**: egg shells `Assets.Eggs/suburban`, `/storybook`, `/seaside` (World and
Boards look them up by egg type); the storefront egg models carry attribute `TopRarity` for the idle shimmer; Storybook
/ Seaside Mythic + Celestial buildings send the generic signatures `mythic` / `celestial`; `estate_lights` is a new named
signature (Fx falls back to `signature_mythic` if it has no own effect). Hatch rarity variants needed for Suburban:
Common, Rare, Legendary, Mythic (no Uncommon, no Celestial in that egg).

**Workers 11 / 12 (QA)**: `studio/QA_Economy.luau` loops `FAMILIES = {"Green", "Home", "Shop"}` for shop checks and will
break once the rows are renamed; use `Shop.rows(Tuning)`. `Boards.debugInfo()` pedestals / plates are keyed by part name.

## 9. Expected test counts (estimates; nothing was run)

Themes-pass final run: SharedSpec 215/0, RulesSpec 804/0, ShopSpec 166/0, CatalogSpec 1213/0.
Expected now, Tuning NOT yet updated: CatalogSpec ~2,500 (1-2 SKIP lines), ShopSpec ~275 (1 SKIP), SharedSpec 216,
RulesSpec ~850 (4-5 SKIP lines). With the section-5 Tuning applied: a few more PASS lines (the SKIPs turn into checks).
Expected failures only if: CityLevel is not patched (section 8.2: CityLevelSpec ~3, RulesSpec fixture level checks for
`eggs_and_wishes` and possibly 1-2 more), or worker 3 changes the new eggs' weights (exact-count parity SKIPs; fine).

## 10. Unverified (read carefully; no Luau runner, no Studio)

- Nothing compiled or ran. Re-read for typos: especially `Shop.luau` (`describe`, `migrateKeys`, `rows`),
  `Rules.luau` (`collectionOf`, `zeroCounts`, `BuyEgg` key resolution), the new RulesSpec section 31 and ShopSpec's
  eight-row sections.
- Parity numbers for the three new eggs (200k rolls, seeds 12350-12352) and the eight-row lineup (presence over 10,000
  windows, first 8 windows, prices) were computed with Python mirrors that reproduce the existing parity numbers exactly;
  Luau should match, but it was not run.
- ShopPanel / Boards / Inventory layouts were not looked at in any frame (844 x 390, 390 x 844). Row geometry is by
  arithmetic only; the ViewportFrame silhouettes, the generated stock board with eight lines and the Odds view need a
  visual pass.
- `BuildPlaceholders.luau` heights / footprints are hand-computed (it also checks itself and prints WARN lines).
- RulesSpec expectations that depend on the live Tuning (tutorial "earn_coins lasted 75-90 s") assume the cheapest row
  still costs 30.
- `Signature` for the generic `mythic` / `celestial` names relies on `Signature.entryFor`'s generic path and Fx's
  fallback names, read from source, not run.
