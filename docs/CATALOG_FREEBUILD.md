# Catalog for the free-build pass: eight architecture eggs, theme-only pools, retired themes (worker 09)

Contract: `docs/FREEBUILD_PASS.md` sections 0, 1, 4, 5. Previous catalog: `docs/CATALOG_8EGGS.md` (still true for
everything this file does not change). Files only: nothing here was run in Studio and there is no Luau runner on this
machine. Python was used only to compute the parity rows (a mirror of `Eggs.roll` + the spec's LCG that reproduces the
existing rows exactly: sprout seed 12345 and suburban seed 12350 match to the last count) and to cross-check counts.

Files changed (all mine): `src/shared/Buildings.luau`, `src/shared/Eggs.luau`, `src/shared/Blueprint.luau`,
`src/tests/CatalogSpec.luau`, this doc. Edits are additive; no existing building, egg table, book or id was removed or
changed (diff of the old lines: only comments, the ladder lists, the retired `modern` player names and `Eggs.eggFor`'s
loop changed).

## 1. Shop ladder (exact, price order) and what each piece is called

| # | ShopKey (lead / worker 10) | egg type | theme id | prefix | theme name | egg name | book key | first-egg key | pool | Celestial |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `Suburban` | `suburban` | `suburban` | sb_ | Classic Suburban | Classic Suburban egg | `suburban` | `suburban` | 4 C, 4 R, 3 L, 1 M (unchanged) | never |
| 2 | `Contemporary` | `contemporary` | `contemporary` | ct_ | Modern | Modern egg | `contemporary` | `contemporary` | 3 C, 3 R, 3 L, 1 M | never |
| 3 | `Cyberpunk` | `cyberpunk` | `cyberpunk` | cy_ | Cyberpunk | Cyberpunk egg | `cyberpunk` | `cyberpunk` | 3 C, 3 R, 3 L, 1 M | never |
| 4 | `Victorian` | `victorian` | `victorian` | vc_ | Victorian | Victorian egg | `victorian` | `victorian` | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |
| 5 | `ArtDeco` | `artdeco` | `artdeco` | ad_ | Art Deco | Art Deco egg | `artdeco` | `artdeco` | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |
| 6 | `Medieval` | `medieval` | `medieval` | mv_ | Medieval Fantasy | Medieval Fantasy egg | `medieval` | `medieval` | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |
| 7 | `Japanese` | `japanese` | `japanese` | jp_ | Traditional Japanese | Traditional Japanese egg | `japanese` | `japanese` | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |
| 8 | `Industrial` | `industrial` | `industrial` | in_ | Industrial | Industrial egg | `industrial` | `industrial` | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |

- `Buildings.THEMES` = the eight theme ids above (ladder order). `Eggs.RANDOM_ORDER` = the eight egg types above (the
  only eggs that may be sold or offered). New eggs have no family (`Eggs.familyOf` nil), `firstKey` = theme id, a
  first-egg time (`firstHatchSeconds`), and their stamps go to the theme book (`Blueprint.bookOf(id)` = theme).
- New themes' buildings: `tierTheme` = theme (City Level tier keys `contemporary:Common` ... are new keys; nothing old
  shifts), `wildcard = false`, family like-rules as every other non-classic building.

## 2. The 70 new buildings (ids, themes, rarities: contract; names, families: worker 09)

All 1 x 1 (`footprint = {1, 1}`), `art = "blender"`, `retired = false`. maxHeight = contract section 4 (Common 8,
Rare 11, Legendary 15, Mythic 19, Celestial 27). `#` = position in `Buildings.order` (old positions 1-59 unchanged).
Families: 42 Home / 18 Shop / 10 Green (60 / 25.7 / 14.3 %). Art Deco has no Green (nothing in its id list reads as a
park); every other theme has at least one of each family except Victorian / Contemporary (one Shop each).
Names: <= 24 chars (longest 22: "Sawtooth Factory Lofts"), unique across all 129 buildings, original, all-ages.

| # | id | name | theme | family | rarity | maxHeight | signature |
|---|---|---|---|---|---|---|---|
| 60 | `ct_glass_bungalow` | Glass Bungalow | contemporary | Home | Common | 8 |  |
| 61 | `ct_cube_house` | Cube House | contemporary | Home | Common | 8 |  |
| 62 | `ct_courtyard_home` | Courtyard Home | contemporary | Home | Common | 8 |  |
| 63 | `ct_cantilever_villa` | Cantilever Villa | contemporary | Home | Rare | 11 |  |
| 64 | `ct_skyline_duplex` | Skyline Duplex | contemporary | Home | Rare | 11 |  |
| 65 | `ct_garden_pavilion` | Garden Pavilion | contemporary | Green | Rare | 11 |  |
| 66 | `ct_terrace_tower` | Terrace Tower | contemporary | Home | Legendary | 15 |  |
| 67 | `ct_infinity_residence` | Infinity Residence | contemporary | Home | Legendary | 15 |  |
| 68 | `ct_atrium_lofts` | Atrium Gallery Lofts | contemporary | Shop | Legendary | 15 |  |
| 69 | `ct_skygarden_tower` | Skygarden Tower | contemporary | Green | Mythic | 19 | `contemporary_mythic` |
| 70 | `cy_noodle_bar` | Neon Noodle Bar | cyberpunk | Shop | Common | 8 |  |
| 71 | `cy_capsule_flat` | Capsule Flat | cyberpunk | Home | Common | 8 |  |
| 72 | `cy_arcade_corner` | Pixel Arcade Corner | cyberpunk | Shop | Common | 8 |  |
| 73 | `cy_holo_market` | Holo Market | cyberpunk | Shop | Rare | 11 |  |
| 74 | `cy_stack_apartments` | Stack Apartments | cyberpunk | Home | Rare | 11 |  |
| 75 | `cy_neon_garage` | Neon Garage Loft | cyberpunk | Home | Rare | 11 |  |
| 76 | `cy_data_spire` | Data Spire | cyberpunk | Home | Legendary | 15 |  |
| 77 | `cy_skybridge_block` | Skybridge Block | cyberpunk | Home | Legendary | 15 |  |
| 78 | `cy_synth_club` | Synthwave Dance Hall | cyberpunk | Shop | Legendary | 15 |  |
| 79 | `cy_arcology_core` | Arcology Biodome | cyberpunk | Green | Mythic | 19 | `cyberpunk_mythic` |
| 80 | `vc_painted_cottage` | Painted Lady Cottage | victorian | Home | Common | 8 |  |
| 81 | `vc_row_house` | Gaslight Row House | victorian | Home | Common | 8 |  |
| 82 | `vc_gabled_manor` | Gabled Manor | victorian | Home | Rare | 11 |  |
| 83 | `vc_tea_parlor` | Lace Tea Parlor | victorian | Shop | Rare | 11 |  |
| 84 | `vc_widow_walk_house` | Captain's Walk House | victorian | Home | Rare | 11 |  |
| 85 | `vc_turret_mansion` | Turret Mansion | victorian | Home | Legendary | 15 |  |
| 86 | `vc_clock_conservatory` | Clock Conservatory | victorian | Green | Legendary | 15 |  |
| 87 | `vc_raven_tower_house` | Raven Tower House | victorian | Home | Mythic | 19 | `victorian_mythic` |
| 88 | `vc_moonlit_manor` | Moonlit Manor | victorian | Home | Mythic | 19 | `victorian_mythic` |
| 89 | `vc_star_observatory` | Starglass Observatory | victorian | Green | Celestial | 27 | `victorian_celestial` |
| 90 | `ad_corner_diner` | Chrome Corner Diner | artdeco | Shop | Common | 8 |  |
| 91 | `ad_brass_flats` | Brass Flats | artdeco | Home | Common | 8 |  |
| 92 | `ad_cinema_palace` | Cinema Palace | artdeco | Shop | Rare | 11 |  |
| 93 | `ad_zigzag_apartments` | Zigzag Apartments | artdeco | Home | Rare | 11 |  |
| 94 | `ad_sunburst_bank` | Sunburst Bank | artdeco | Shop | Rare | 11 |  |
| 95 | `ad_stepped_tower` | Stepped Tower | artdeco | Home | Legendary | 15 |  |
| 96 | `ad_grand_hotel` | Grand Deco Hotel | artdeco | Home | Legendary | 15 |  |
| 97 | `ad_sunray_spire` | Sunray Spire | artdeco | Home | Mythic | 19 | `artdeco_mythic` |
| 98 | `ad_golden_terminal` | Golden Terminal | artdeco | Shop | Mythic | 19 | `artdeco_mythic` |
| 99 | `ad_crown_tower` | Crown Tower | artdeco | Home | Celestial | 27 | `artdeco_celestial` |
| 100 | `mv_timber_cottage` | Timber Cottage | medieval | Home | Common | 8 |  |
| 101 | `mv_cobble_bakery` | Cobblestone Bakery | medieval | Shop | Common | 8 |  |
| 102 | `mv_blacksmith_forge` | Blacksmith Forge | medieval | Shop | Rare | 11 |  |
| 103 | `mv_market_hall` | Old Market Hall | medieval | Shop | Rare | 11 |  |
| 104 | `mv_mill_house` | Waterwheel Mill | medieval | Green | Rare | 11 |  |
| 105 | `mv_guild_tower` | Guild Tower | medieval | Home | Legendary | 15 |  |
| 106 | `mv_stone_keep` | Stone Keep | medieval | Home | Legendary | 15 |  |
| 107 | `mv_wizard_spire` | Wizard Spire | medieval | Home | Mythic | 19 | `medieval_mythic` |
| 108 | `mv_gatehouse_castle` | Gatehouse Castle | medieval | Home | Mythic | 19 | `medieval_mythic` |
| 109 | `mv_skyhold_castle` | Skyhold Castle | medieval | Home | Celestial | 27 | `medieval_celestial` |
| 110 | `jp_machiya_house` | Machiya Townhouse | japanese | Home | Common | 8 |  |
| 111 | `jp_tea_stall` | Tea Stall | japanese | Shop | Common | 8 |  |
| 112 | `jp_bamboo_teahouse` | Bamboo Teahouse | japanese | Green | Rare | 11 |  |
| 113 | `jp_ryokan_inn` | Ryokan Inn | japanese | Home | Rare | 11 |  |
| 114 | `jp_lantern_shop` | Lantern Shop | japanese | Shop | Rare | 11 |  |
| 115 | `jp_garden_villa` | Garden Villa | japanese | Home | Legendary | 15 |  |
| 116 | `jp_three_tier_pagoda` | Three-Tier Pagoda | japanese | Home | Legendary | 15 |  |
| 117 | `jp_blossom_castle` | Blossom Castle | japanese | Home | Mythic | 19 | `japanese_mythic` |
| 118 | `jp_lake_pavilion` | Lake Pavilion | japanese | Green | Mythic | 19 | `japanese_mythic` |
| 119 | `jp_sky_pagoda` | Sky Pagoda | japanese | Home | Celestial | 27 | `japanese_celestial` |
| 120 | `in_brick_workshop` | Brick Workshop | industrial | Shop | Common | 8 |  |
| 121 | `in_loading_dock` | Loading Dock Gardens | industrial | Green | Common | 8 |  |
| 122 | `in_sawtooth_factory` | Sawtooth Factory Lofts | industrial | Home | Rare | 11 |  |
| 123 | `in_water_tower_lofts` | Water Tower Lofts | industrial | Home | Rare | 11 |  |
| 124 | `in_boiler_house` | Boiler House | industrial | Home | Rare | 11 |  |
| 125 | `in_gasworks_studio` | Gasworks Studio Lofts | industrial | Home | Legendary | 15 |  |
| 126 | `in_concrete_library` | Concrete Library | industrial | Shop | Legendary | 15 |  |
| 127 | `in_smokestack_foundry` | Smokestack Foundry | industrial | Shop | Mythic | 19 | `industrial_mythic` |
| 128 | `in_crane_yard` | Crane Yard Park | industrial | Green | Mythic | 19 | `industrial_mythic` |
| 129 | `in_monolith_powerhouse` | Monolith Powerhouse | industrial | Home | Celestial | 27 | `industrial_celestial` |

Signatures: `<theme>_mythic` (7 moments, 12 buildings) and `<theme>_celestial` (5 moments, 5 buildings), registered
in `Buildings.THEME_SIGNATURES[sig] = {theme, rarity}` and shared only inside their theme and rarity (worker 21: one
parametric themed effect per entry; `Signature.entryFor` / Fx should treat an unknown `<theme>_mythic` like the
generic `mythic` until then). Named signatures stay one building each (9, incl. `estate_lights`).

## 3. Retired (never deleted)

| retired theme | player name | egg type (`retired = true`) | egg name | book key (still valid, still spendable) | buildings |
|---|---|---|---|---|---|
| `garden` | Garden Park | `sprout` | Garden Park egg | `Green` (alias `garden`) | 5 |
| `cottage` | Cottage Lane | `cozy` | Cottage Lane egg | `Home` (alias `cottage`) | 5 |
| `marketstreet` | Market Street | `market` | Market Street egg | `Shop` (alias `marketstreet`) | 5 |
| `storybook` | Storybook Village | `storybook` | Storybook Village egg | `storybook` | 8 |
| `wildwest` | Wild West | `wildwest` | Wild West egg | `wildwest` | 8 |
| `modern` | **Modern Avenue** (was "Modern") | `modern` | **Modern Avenue egg** (was "Modern egg") | `modern` | 8 |
| `seaside` | Seaside Boardwalk | `seaside` | Seaside Boardwalk egg | `seaside` | 8 |

- `Buildings.RETIRED_THEMES` (this order), `Buildings.THEME_RETIRED[theme]`, `Buildings.isRetiredTheme(theme)`,
  `building.retired` / `Buildings.isRetired(idOrB)` (true for those 47 buildings; false for suburban and the 70 new).
- `Buildings.ALL_THEMES` = THEMES then RETIRED_THEMES (15): use it wherever every OWNED theme must show (collection,
  Inventory filters, Blueprint book list). `THEME_RANK` is now the position in ALL_THEMES (1..8 = shop ladder).
- `byTheme[*]`, `byTheme.classic`, `byFamily`, `byFamilyAll` (grows by the new buildings only), `tierTheme`, ids,
  names, families, rarities, wildcards, maxHeight and order of all 59 existing buildings are unchanged.
- Eggs: `Eggs.RETIRED_ORDER = {sprout, cozy, market, storybook, wildwest, modern, seaside}`, `Eggs.isRetired(type)`,
  `Eggs.isActive(type)` (= in RANDOM_ORDER). The retired tables are the same literal text as before (the flag is set by a
  loop after the tables), so pools, weights, hatch / first-egg times, family and first-egg keys are byte-for-byte
  unchanged; an owned retired egg warms and hatches exactly its old pool (old `modern` still gives its Celestials).
  `Eggs.eggFor(id)` searches the active eggs first, then the retired ones, so `Rules.rollableEgg` keeps working for
  every old building. `Eggs.themeEgg("wildwest")` is still `"wildwest"`.
- Starters (`starter_cozy`, `starter_sprout`, `starter_market`) are unchanged: not retired, not active, never sold.
  Their buildings (cozy_cottage, oak_tree, corner_bakery) carry `retired = true` because their theme is retired; that
  flag means "no shop egg sells it", nothing more.
- Books: `Blueprint.BOOKS` keeps all 8 old books in their old positions and appends the 7 new ones (15).
  `Blueprint.ACTIVE_BOOKS` = the 8 shop themes' books (ladder order), `Blueprint.RETIRED_BOOKS` = Home, Green, Shop,
  storybook, wildwest, modern, seaside, `Blueprint.isRetiredBook(bookOrAlias)`. A retired book is still a book:
  saved stamps stay, picks are priced and paid exactly as before. **Retired eggs still earn stamps**: hatching an owned
  retired egg adds +1 (new) / +2 (duplicate) to its theme's (retired) book, because the stamp rule is per building
  (`Blueprint.stampsFor` / `bookOf`), not per shop row.

## 4. Eggs, odds, hatch times (`src/shared/Eggs.luau`)

New egg entries sit in `THEMED_TYPES` in the same literal format as the others (so `tools/eggs8_sim.py` /
`tools/themes_sim.py` / worker 11's parsers keep working). Each egg has ONE `weights` table, marked
`-- PLACEHOLDER WEIGHTS (worker 09 default ...)`, in catalogue order, sum 1000 (tenths of a percent), so
`Eggs.displayOdds` is exact (by building and by rarity) with no rounding.

Default (contract numbers). The rarity totals are exact; 28 % / 3 and 11 % / 3 are not whole tenths, so inside a
rarity the split is as even as tenths allow (the first ids of the rarity get the extra tenth):

| eggs | Common | Rare | Legendary | Mythic | Celestial |
|---|---|---|---|---|---|
| contemporary, cyberpunk | 60 % (3 x 20 %) | 28 % (9.4 / 9.3 / 9.3) | 11 % (3.7 / 3.7 / 3.6) | 1 % | none (rule) |
| victorian, artdeco, medieval, japanese, industrial | 40 % (2 x 20 %) | 38 % (12.7 / 12.7 / 12.6) | 15 % (2 x 7.5 %) | 6 % (2 x 3 %) | 1 % |

| egg | weights (catalogue order) |
|---|---|
| `contemporary` | ct_glass_bungalow 200, ct_cube_house 200, ct_courtyard_home 200, ct_cantilever_villa 94, ct_skyline_duplex 93, ct_garden_pavilion 93, ct_terrace_tower 37, ct_infinity_residence 37, ct_atrium_lofts 36, ct_skygarden_tower 10 |
| `cyberpunk` | cy_noodle_bar 200, cy_capsule_flat 200, cy_arcade_corner 200, cy_holo_market 94, cy_stack_apartments 93, cy_neon_garage 93, cy_data_spire 37, cy_skybridge_block 37, cy_synth_club 36, cy_arcology_core 10 |
| `victorian` | vc_painted_cottage 200, vc_row_house 200, vc_gabled_manor 127, vc_tea_parlor 127, vc_widow_walk_house 126, vc_turret_mansion 75, vc_clock_conservatory 75, vc_raven_tower_house 30, vc_moonlit_manor 30, vc_star_observatory 10 |
| `artdeco` | ad_corner_diner 200, ad_brass_flats 200, ad_cinema_palace 127, ad_zigzag_apartments 127, ad_sunburst_bank 126, ad_stepped_tower 75, ad_grand_hotel 75, ad_sunray_spire 30, ad_golden_terminal 30, ad_crown_tower 10 |
| `medieval` | mv_timber_cottage 200, mv_cobble_bakery 200, mv_blacksmith_forge 127, mv_market_hall 127, mv_mill_house 126, mv_guild_tower 75, mv_stone_keep 75, mv_wizard_spire 30, mv_gatehouse_castle 30, mv_skyhold_castle 10 |
| `japanese` | jp_machiya_house 200, jp_tea_stall 200, jp_bamboo_teahouse 127, jp_ryokan_inn 127, jp_lantern_shop 126, jp_garden_villa 75, jp_three_tier_pagoda 75, jp_blossom_castle 30, jp_lake_pavilion 30, jp_sky_pagoda 10 |
| `industrial` | in_brick_workshop 200, in_loading_dock 200, in_sawtooth_factory 127, in_water_tower_lofts 127, in_boiler_house 126, in_gasworks_studio 75, in_concrete_library 75, in_smokestack_foundry 30, in_crane_yard 30, in_monolith_powerhouse 10 |

Hatch times (PLACEHOLDERS too, same marker comment block): contemporary 600 s / first 60 s, cyberpunk 1,200 / 90,
victorian 1,800 / 180, artdeco 2,700 / 240, medieval 3,600 / 300, japanese 4,500 / 300, industrial 5,400 / 300.
Worker 11 / the lead replace weights AND times; only the literal numbers change, nothing else in the code.

Hard rule: suburban, contemporary and cyberpunk can never roll a Celestial (their pools have none). CatalogSpec checks
it by table, by `Eggs.topRarity` and over 200,000 rolls each; victorian..industrial must have exactly one Celestial
and reach it within the 200k run. Eggs.nameOf / displayOdds / odds / topRarity / hatchSeconds / firstKey cover all 18
egg types.

## 5. CatalogSpec (what it now proves)

Kept: everything that still applies (classic catalogue, themes-pass rows, Suburban rows, storybook / seaside rules,
classic egg tables `PRE`, Wild West / Modern unchanged weights, odds = roll table, display sums, roll edges, the old
eight parity rows, Blueprint, Decor, Shop ladder override, live Tuning rows). New / changed:
- catalogue 129 ids; the 70 free-build rows exact (id, name, theme, family, rarity, prefix, art, tierTheme, retired,
  wildcard, maxHeight per contract section 4, signature); order 60..129; families 42 / 18 / 10; every name unique
  in the whole catalogue and 3..24 chars; retired flag on all 129.
- views: THEMES = new ladder, RETIRED_THEMES, ALL_THEMES, THEME_NAME / themeName for 15 themes and theme names unique,
  THEME_RANK, isRetiredTheme; exact pool shape per new theme; topRarity; byFamilyAll 72 / 23 / 34.
- `PRE_THEMED`: a FROZEN copy (taken from Eggs.luau before any edit) of suburban, storybook, wildwest, modern, seaside:
  theme, hatch, first, family nil, starter false, every weight row (id, order, value), firstKey, retired flag.
- shop eggs: RANDOM_ORDER = the eight, RETIRED_ORDER, isRetired / isActive, names of all 18 types, exact pool shape
  per active egg by table, Celestial rule, placeholder rarity split (SKIPs with one line once the weights are
  replaced), egg type count 18.
- purity: every building in exactly one random egg (active or retired, its theme's); active eggs never roll a retired
  building; 200,000 deterministic rolls for all 15 random eggs: never leave the theme, frequency within 5 sigma,
  no Celestial for the three no-Celestial eggs, Celestial reached for the five, no retired building from an active egg,
  exact counts = Python mirror.
- Blueprint: 15 BOOKS (old positions kept), ACTIVE_BOOKS, RETIRED_BOOKS, isRetiredBook, new books 10 ids, retired
  books still pick at the same price.
- live shop rows: the eight-row block now expects the FREE-BUILD keys (`Suburban, Contemporary, Cyberpunk, Victorian,
  ArtDeco, Medieval, Japanese, Industrial`), each selling an active egg; until the lead changes Tuning it prints one
  `SKIP eight shop rows` line (the generic per-row checks still run on whatever Tuning has).

## 6. Parity rows ("RECOMPUTE when weights change")

The seven new rows in CatalogSpec `PARITY` (seeds 12353..12359) and their `PARITY_WEIGHTS` signatures were computed for
the placeholder weights. When a weight changes, that egg's exact-count row SKIPs (purity / frequency / Celestial still
run). To recompute, paste the new weights below and copy the output into `PARITY` / `PARITY_WEIGHTS`:

```python
# python recompute_parity.py   (mirror of CatalogSpec makeLcg + Eggs.roll; same IEEE operations)
W = {  # egg: [weights in Eggs.luau order]  (lead-applied economy, docs/ECONOMY_FREEBUILD.md 9.3)
    "suburban":     [170, 170, 170, 170, 63, 63, 63, 63, 21, 21, 21, 5],
    "contemporary": [195, 195, 195, 95, 95, 95, 40, 40, 40, 10],
    "cyberpunk":    [160, 160, 160, 110, 110, 110, 60, 60, 60, 10],
    "victorian":    [215, 215, 110, 110, 110, 60, 60, 40, 40, 40],
    "artdeco":      [180, 180, 120, 120, 120, 80, 80, 40, 40, 40],
    "medieval":     [145, 145, 120, 120, 120, 100, 100, 50, 50, 50],
    "japanese":     [115, 115, 120, 120, 120, 115, 115, 60, 60, 60],
    "industrial":   [95, 95, 120, 120, 120, 120, 120, 70, 70, 70],
}
SEED = {"suburban": 12350, "contemporary": 12353, "cyberpunk": 12354, "victorian": 12355, "artdeco": 12356,
        "medieval": 12357, "japanese": 12358, "industrial": 12359}

def lcg(seed):
    s = seed
    while True:
        s = (1664525 * s + 1013904223) % 4294967296
        yield s / 4294967296

def roll(ws, r):
    total, acc = sum(ws), 0
    r = 0 if (r != r or r < 0) else r
    for i, w in enumerate(ws):
        acc += w
        if r < acc / total:
            return i
    return len(ws) - 1

for egg, ws in W.items():
    g, c = lcg(SEED[egg]), [0] * len(ws)
    for _ in range(200000):
        c[roll(ws, next(g))] += 1
    print('\t\t{ "%s", %d, { %s } }, -- RECOMPUTE when weights change' % (egg, SEED[egg], ", ".join(map(str, c))))
    print('\t\t%s = "%s",' % (egg, ",".join(map(str, ws))))
```

Applied-economy output (what is in the spec now; the placeholder rows are superseded):
```
		{ "suburban", 12350, { 34315, 33872, 33846, 34126, 12522, 12564, 12664, 12561, 4171, 4219, 4159, 981 } },
		{ "contemporary", 12353, { 39197, 39058, 38909, 18945, 19009, 18887, 7893, 8027, 8129, 1946 } },
		{ "cyberpunk", 12354, { 31822, 31984, 31971, 22252, 22068, 22014, 11986, 11925, 11985, 1993 } },
		{ "victorian", 12355, { 42874, 43295, 22222, 22014, 21837, 11963, 12001, 8028, 7961, 7805 } },
		{ "artdeco", 12356, { 36193, 35936, 24020, 23676, 24056, 16167, 15851, 8046, 7986, 8069 } },
		{ "medieval", 12357, { 29021, 29201, 23819, 23888, 23764, 20109, 20193, 10000, 9945, 10060 } },
		{ "japanese", 12358, { 22952, 22944, 23857, 24036, 24124, 23098, 23194, 11834, 11939, 12022 } },
		{ "industrial", 12359, { 19090, 19165, 24078, 23958, 23977, 23706, 23941, 14046, 13981, 14058 } },
```

The other weight-dependent lines in "shop eggs" are `RARITY_SUM` (per-rarity totals per egg) and `ECONOMY_APPLIED`
(exact weights and timers per egg): both pin the applied economy and FAIL on a change, so update them with the weights.

## 7. Decisions (mine; the lead may overrule)

1. Retired `modern` is renamed for players: theme "Modern Avenue", egg "Modern Avenue egg" (ids unchanged), so the
   Inventory / reveal card never shows two different "Modern egg"s. Specs pinned "Modern egg": CatalogSpec updated;
   other pins listed in section 8.
2. `Buildings.THEMES` / `Eggs.RANDOM_ORDER` are ACTIVE only (as the brief says); every caller that must still show
   retired things uses the new `ALL_THEMES` / `RETIRED_ORDER` / `Blueprint.BOOKS` (unchanged meaning: all books).
3. `Eggs.eggFor` falls back to retired eggs (old buildings keep a rollable egg for `Rules.rollableEgg` / QA forcing).
4. Weights: total 1000 with near-even splits instead of a 3000 total with an exact split, so the shown odds always
   equal the roll (the module's core promise) and `displayOdds` needs no rounding.
5. Hatch times for the new eggs are placeholders on a rising ladder (600 s .. 5,400 s); worker 11 sets the real ones.
6. Families: name-driven (diner / bank / forge / tea stall = Shop; conservatory / observatory / pavilion / mill /
   biodome / crane park / dock gardens = Green). Polished names: e.g. `ct_infinity_residence` "Infinity Residence",
   `vc_widow_walk_house` "Captain's Walk House", `cy_synth_club` "Synthwave Dance Hall", `cy_arcology_core`
   "Arcology Biodome", `in_loading_dock` "Loading Dock Gardens", `in_crane_yard` "Crane Yard Park". Art workers may
   polish further (<= 24 chars, unique): update `THEMED_DEFS` and CatalogSpec `FREEBUILD` together.

## 8. Every OTHER file that references the old ladder / shop keys / egg ids (line numbers as of 2026-11-12 on disk;
Rules.luau is being edited concurrently, so its grep anchor is given too)

**Lead (Tuning, Config, Game, CityLevel)**
- `src/shared/Tuning.luau:16-26` `SHOP` rows Garden / Cottage / Market / Storybook / WildWest / Modern / Seaside and
  `SHOP_LADDER`: replace with the eight free-build rows (keys exactly `Suburban, Contemporary, Cyberpunk, Victorian,
  ArtDeco, Medieval, Japanese, Industrial`, eggs = the egg types in section 1, Suburban the cheapest; worker 11's
  numbers). `THEME_PICK_COST` already has Common..Celestial (new books need nothing else). Until then CatalogSpec SKIPs
  one block and the live shop still sells the retired eggs.
- Apply worker 11's weights / hatch times in `src/shared/Eggs.luau` (the seven `PLACEHOLDER WEIGHTS` tables and the
  `hatchSeconds` / `firstHatchSeconds` lines right above each), then recompute section 6.
- `src/server/Game.luau:541` `debug.shopWindow` "rare_present"/"rare_absent" looks for `lineup.Seaside or lineup.Shop`:
  point it at the new top row (`lineup.Industrial`).
- `src/server/Game.luau:471` dev `grant` example uses `shelf = {"sprout"}` (comment only; still works).
- `src/shared/CityLevel.luau:72` already reads `tierTheme`: no change (new tiers `contemporary:*` etc.).

**Worker 10 (Shop, ShopPanel, Boards, ShopSpec, BuildStreet)**
- `src/shared/Shop.luau:45` `Shop.LADDER` -> `{ "Suburban", "Contemporary", "Cyberpunk", "Victorian", "ArtDeco",
  "Medieval", "Japanese", "Industrial" }` (or read `Tuning.SHOP_LADDER`).
- `src/shared/Shop.luau:46` `LEGACY_KEYS = {Green = "Garden", ...}` and `resolveKey` (208) / `migrateKeys` (229): the
  targets Garden / Cottage / Market leave Tuning; an old client key must resolve to nothing (or be refused), never to a
  retired egg. Old counts move to `profile.shopLegacy` (worker 12). Also comment lines 29, 207.
- `src/shared/Shop.luau` `view()`: `topBuilding` / `topRarity` / `odds` / `collection` / `stamps` are generic and work
  for the new eggs; `stamps.pick` uses `Blueprint.cheapestMissing(theme)` (new books OK).
- `src/client/ShopPanel.luau:8-9` (row list comment), `:203`, `:250` (`UI.shape("cottage")` silhouette fallback; fine
  but generic), row icons per theme: needs icons / glyphs for the 7 new themes (see UI below).
- `src/client/Boards.luau:62` `LEGACY_KEYS` fallback `{Green = "Garden", ...}` and `:117-118`: drop or map to nil.
- `studio/BuildStreet.luau:14-17, 99-105, 551`: pedestals `Pedestal_<ShopKey>` for the new eight keys (old
  Garden..Seaside pedestals removed or hidden).
- `src/tests/ShopSpec.luau:80-84, 96-102, 109, 114, 154, 157, 314, 686, 694-745`: old row keys / eggs / ladder.

**Worker 12 (Rules migrate / onLoad, Profiles, FixturesLegacy, LegacySpec)**
- `src/server/Rules.luau:1290` (`collectionView`, grep `for _, th in Buildings.THEMES do`): loops `Buildings.THEMES`,
  which is now ACTIVE only, so retired collections (garden ... seaside) vanish from `publicState.collection`. Use
  `Buildings.ALL_THEMES` (falls back: `Buildings.ALL_THEMES or Buildings.THEMES`). Comment at 1287.
- `src/server/Rules.luau:1266` (`booksView`, grep `for _, book in Blueprint.BOOKS do`): now 15 books (all valid);
  add `retired = Blueprint.isRetiredBook(book)` per book if the UI should group them; order: `Blueprint.ACTIVE_BOOKS`
  first, then `RETIRED_BOOKS`.
- `src/server/Rules.luau:47-49, 84-99` `Rules.THEMES` is built from the catalogue: it now includes the 7 new themes
  automatically (new stamp books / firstRandomDone keys at 0 / false on load via the loops at `:603` and `:1532`).
- `src/server/Rules.luau:1049` `BuyEgg`: `Shop.resolveKey(raw, Tuning) or raw`; with old keys gone from Tuning a stale
  client's "Garden" / "Green" must be refused (`bad_key`), never sell a retired egg. Comment at 1043.
- `src/server/Rules.luau:1667` `rollableEgg` -> `Eggs.eggFor`: unchanged behaviour (retired fallback).
- Hatch path: retired eggs must stay hatchable from shelf / cradle (no RANDOM_ORDER membership check anywhere in
  Hatch / LoadCradle: please keep it that way). Purity check compares egg theme with building theme: still true.
- `src/server/Fixtures.luau:156-161, 325, 411, 433, 499-500`: fixtures hold `sprout` / `cozy` / `market` / `wildwest`
  eggs. They stay valid (retired eggs hatch); a legacy fixture with every retired egg type on the shelf + stamps in
  every retired book belongs in your new `FixturesLegacy.luau`.
- `src/tests/RulesSpec.luau:2490-2496` expects `#s3.books == 8` (now 15); `:2795-2803` expects collection entries for
  garden / cottage / marketstreet / storybook / wildwest / modern / seaside (needs the ALL_THEMES change above);
  `:2671` loops `Eggs.RANDOM_ORDER` (now the 8 new eggs: still correct, but it no longer covers retired eggs: add a
  loop over `Eggs.RETIRED_ORDER`); `:152-155`, `:2387-2412`, `:2594-2609`, `:2703-2704`, `:2749-2777`, `:2813-2872`
  use old row keys / eggs (old ones still work as eggs; anything that BUYS them needs the new keys).
- `src/tests/SharedSpec.luau:227-235, 272-280` (sprout / cozy / market rolls and hatch times): unchanged tables, still
  pass.

**Worker 03 (Inventory) / 01 (UI.luau) / 02, 04 (Hud)**
- `src/client/UI.luau:120-130` `THEME_LOOK` and `:131-135` `THEME_WORD_FALLBACK`: add the 7 new theme ids (icon +
  colour; words come from `Buildings.THEME_NAME`); fallback word for `modern` is "Modern" (now "Modern Avenue").
  `:141-143` `UI.THEME_ORDER` from `Buildings.THEMES` (active only) with an old 8-theme fallback list: use
  `Buildings.ALL_THEMES` where retired owned items must show. `:427-429` icon / colour maps `theme_modern`.
- `src/client/Inventory.luau:47-53` `THEME_ORDER = Buildings.THEMES` (active only: owned retired buildings would have no
  filter chip) -> `Buildings.ALL_THEMES` (or THEMES + retired themes the player owns); `THEME_ICON` needs the 7 new
  themes. Egg names via `Eggs.nameOf` already cover all 18 types.
- `src/client/Hud.luau:1834-1836` `THEMED_BOOKS = Blueprint.THEME_BOOKS or {...5 old...}` (now 12 theme books; fallback
  list stale); `:1878-1881` book order from `Buildings.THEMES` then the rest (retired books still listed after: OK);
  `:2130` `Eggs.themeEgg(...)` for a retired book returns the retired egg (odds view still right; any "buy this egg"
  hint must check `Eggs.isRetired`). `:94-99` `SHORT` names cover only the classic 15 (others fall back to
  `b.name`: fine).
- Reveal card / HatchSequence: `UI.themeWord(result.theme)` needs the new UI.THEME entries above.

**Worker 21 (Signatures)**: 12 new signature names `<theme>_mythic` (contemporary, cyberpunk, victorian, artdeco,
medieval, japanese, industrial) and `<theme>_celestial` (victorian, artdeco, medieval, japanese, industrial); look them
up with `Buildings.THEME_SIGNATURES[sig]` -> `{theme, rarity}`. `tools/signature_to_luau.py:39-61` `THEMES` /
`CATALOG` list the old named ones only.

**Workers 22-24 (QA recipes) and tools**
- `studio/QA_Eggs8.luau:47-70` `SHOP8` (old keys, eggs, "Modern egg"), `:1927` `NAMES` (old egg names), plus
  `:14-19, 617, 642, 1011-1012, 1112-1117, 1299, 1310, 1485, 2012`: an Eggs8-era recipe; fork it for the free-build
  ladder rather than edit.
- `studio/QA_Economy.luau:39-42` comment on the old ladder (code reads `Tuning.SHOP_LADDER`: fine), `:52`, `:1120-1122`.
- `studio/QA_Regression.luau:151-161` grants a `sprout` egg and expects its hatch time: still valid (retired eggs
  keep times).
- `studio/QA_Themes.luau:51-67` `CLASSIC_RANDOM` etc., `:2271` theme word "Modern" (now "Modern Avenue").
- `studio/QA_Overlap.luau:43-45` grants sprout / cozy / market (still valid).
- `tools/qa_eggs8.py:165-184` (old shop rows, `THEME_IDS`), `tools/eggs8_sim.py:87-161` (pinned old rows),
  `tools/themes_sim.py` (wildwest / modern only: unaffected), `tools/economy_sim.py` (classic only: unaffected; the
  classic `types` literal and the 4-string rows are untouched), `tools/freebuild_sim.py:15, 57` (worker 11: reads
  `Eggs.luau`; the new entries use the same literal format).

## 9. Unverified

- Nothing compiled or ran. Proof-read with a Python block / bracket balance pass (function / if / do / repeat vs end,
  if-expressions excluded; () {} []) over the four Luau files: balanced, same checker passes the pre-edit files.
- Parity counts come from the Python mirror (verified against two existing rows); Luau should match, not run.
- Expected CatalogSpec outcome with today's Tuning: all PASS plus `SKIP eight shop rows`; failures expected nowhere
  in CatalogSpec. Elsewhere, until the requests above land: RulesSpec 2490 (15 books) and 2795 (retired collections),
  QA_Eggs8 / QA_Themes name pins ("Modern egg", "Modern").
- `Signature` / Fx for the 12 theme signatures: not implemented here (worker 21).
- Display names were not checked against an art render or a profanity / trademark list beyond my own reading.

## 10. QA 23 fix pass: owned Suburban eggs keep their old odds (lead ruling)

- New retired egg type `suburban_classic` ("Classic Suburban egg", theme `suburban`, Suburban book, first-egg key
  `suburban`, shell art of `suburban` via `Eggs.artOf`). Table = the PRE-retune Suburban egg, copied from
  `checkpoints/2026-11-12_suburban_pass_done/src/shared/Eggs.luau`: Commons 170 each (68 %), Rares 55 each (22 %),
  Legendaries 30 each (9 %), Mythic 10 (1 %); hatch 300 s, first egg 20 s. `retired = true`, never sold, not in
  `RANDOM_ORDER` or `RETIRED_ORDER` (so `eggFor` / `themeEgg` keep pointing sb_ buildings at the active `suburban`).
- `Rules.migrate` (once per save, marker `profile.migrations.freebuildEggs`; `Rules.newProfile` is born with it): every
  `suburban` egg on the shelf and in the cradles is retyped to `suburban_classic`. Only `eggType` changes (uid, slot,
  startedAt / readyAt kept); no other egg, building, stamp, first-egg flag or collection is touched. Eggs bought after the
  marker are the new `suburban`.
- No other owned egg changed odds: the seven other active eggs (`contemporary`, `cyberpunk`, `victorian`, `artdeco`,
  `medieval`, `japanese`, `industrial`) did not exist before this pass (none of these ids appears anywhere under
  `checkpoints/2026-11-12_suburban_pass_done/src`), and the retired eggs (`sprout`, `cozy`, `market`, `storybook`,
  `wildwest`, `modern`, `seaside`) and the starters keep their pre-pass tables (CatalogSpec `PRE` / `PRE_THEMED`,
  LegacySpec `FROZEN`). `suburban` was the only egg type that was both owned before the pass and retuned by it.
- Fixture: `legacy_suburban_eggs` (src/server/FixturesLegacy.luau). Specs: CatalogSpec (frozen table, flags, names,
  odds), LegacySpec "classic suburban eggs" (retype with identical timers, 50,000 seeded hatches at the old odds, new
  purchase is `suburban`, reload idempotent), RulesSpec "sb classic" (fresh profile never retyped, old save retyped once).
