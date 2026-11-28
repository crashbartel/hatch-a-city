# Hatch a City: themed catalogue, eggs, odds and pacing (SIMULATION)

Owner: T4 (claude-opus-5-5). Contract: `docs/THEMES_PASS.md`. Files: `src/shared/Buildings.luau`, `Eggs.luau`,
`Blueprint.luau`, `Decor.luau`, `src/shared/Shop.luau` (one generic fix), `src/tests/CatalogSpec.luau`,
`tools/themes_sim.py`, this page. `src/shared/Tuning.luau` is NOT changed: the proposal below is for Fable to apply.

Every number on this page comes from **`tools/themes_sim.py`** (Python 3 stdlib, deterministic, seed 20261112). It is
**simulation output, not measured play data**. The sim reads `Tuning.luau`, `Config.luau`, `Buildings.luau` and
`Eggs.luau` (regex), reuses `tools/economy_sim.py` (its parsing and its exact mirror of `Economy.accrue`) and
`tools/shop_sim.py` (the bit-exact mirror of the `Shop.luau` lineup hash).

Run: `python tools/themes_sim.py` (about 45 s, both tuning sets) · `--check` (mirror of every number in CatalogSpec) ·
`--ablation` (each proposed change on its own, about 80 s with `--runs 100`) · `--set key=value` to explore
(`themed.base/step/stepsMax/chance`, `land=a,b,c,d`, `pick=r,l,m,c`, `income=l,m,c`, `hatch=s`).

## Answers in one screen

- **Today's tuning does not fix the surplus.** With the contract's starting numbers coins are a constraint only in the
  first 30 minutes of play (37-64 % of that time is spent waiting for coins); from 0:30 on it is 0-8 %, and from 2 h on 0 %.
  Wallets reach the 999,999 cap after 5 h (casual, regular) to 9 h (long) of play: casual day ~14, regular day ~7, long day ~3; 80-90 % of casual and
  regular players are at the cap on day 30. Land (400 / 1,500 / 5,000 / 15,000) is affordable 15-90 minutes into the
  game but only needed hours later (the plot fills at 3:35 / 4:40 / 8:20 of play), so it is never a decision.
  Themed eggs top out at 1,680 coins (after 15 of a theme), under a minute of income by then.
- **Collection is reachable with earned coins** in every run, today and with the proposal: both themes complete at
  day 89 / 41 / 15 (casual / regular / long, median; p90 121 / 55 / 22) today, and 67 / 33 / 15 (p90 86 / 42 / 19)
  with the proposal. First Celestial: day 27 / 12 / 6 today, 29 / 10 / 7 with the proposal.
  In hours of PLAY (median / p90; casual / regular / long), today → proposal: first Mythic-or-better 1:00 / 1:20 / 2:15
  (p90 3:00 / 3:20 / 6:00) → 1:15 / 1:20 / 3:00 (p90 2:45 / 3:40 / 7:30); first Celestial 6:30 / 7:20 / 15:45
  (p90 16:00 / 20:20 / 36:45) → 7:00 / 6:20 / 18:45 (p90 10:45 / 13:40 / 27:45); both themes 22:00 / 26:40 / 45:00 →
  16:30 / 21:20 / 42:00. Casual players need the fewest play hours because their eggs hatch while they are away.
  First themed egg: 0:15-0:23 of play (casual on day 2), about 1,000 coins in, in both tuning sets.
- **Proposal (not applied):** themed eggs 1,000 then +2,500 per earlier egg of that theme, cap 72 steps (181,000);
  land 30,000 / 60,000 / 120,000 / 250,000; picks 10 / 25 / 60 / 120; income Legendary 45, Mythic 65, Celestial 90;
  hatch 2,700 s, chance 0.5, qty 1-2 unchanged. Coins then bind again for everyone through the first 5 hours of play
  (30-60 % of online time waiting for coins between 0:30 and 5:00), wallets stay at 11-20 minutes of income through day 7
  (instead of 150-380 minutes or the cap), land is bought exactly when the plot fills (the player saves for it), and
  collection gets faster for casual/regular players (cheaper picks), unchanged for long-session players.
- **Wildcards:** only the classic Rares. Themed buildings (Mythic and Celestial too) never are.
- **`byFamily` stays classic-only** (unchanged); new `byFamilyAll` / `byTheme`. **`firstRandomDone` key** for themed eggs
  = the theme id (`"wildwest"`, `"modern"`), via `Eggs.firstKey`.

## Module decisions (for T3, T1, T7)

### Buildings.luau

- 31 buildings: the 15 classic (unchanged ids/names/families/rarities, `theme = "classic"`) + the 16 contract ids, exact.
  Every building has `id, name, theme, family, rarity, likes, wildcard, footprint = {1, 1}, maxHeight, signature?, art`.
- `maxHeight` = the envelope by rarity: Rare 11, Legendary 15, Mythic 19, Celestial 27 (contract); classic Common and
  Uncommon share the Rare envelope (11) because the contract gives them none.
- `art`: `"blender"` for cozy_cottage / oak_tree / corner_bakery and all 16 themed ids (their meshes come from T5/T6;
  the client must still fall back to a placeholder while `Assets.Buildings/<id>` is missing); the other 12 classics
  `"placeholder"`.
- `signature` only on the 8 Mythic/Celestial themed buildings (names as in the contract, all unique).
- New: `RARITIES` (the whole ladder, lowest first; it was Common/Uncommon/Rare: no caller read it), `RARITY_RANK`,
  `rarityRank(r)` (1..6, 0 unknown), `THEMES`, `MAX_HEIGHT`, `byTheme[theme]`, `byThemeRarity(theme, rarity)`,
  `themeOf(id)`, `byFamilyAll[family]`. `order` = classic first (same order as before), then wildwest, then modern.
- **`byFamily` stays CLASSIC ONLY (5 ids per family)**. Callers checked by grep: `Hud.luau` Blueprint book (line ~2072,
  with `Eggs.familyEgg(fam)` for its odds) and `SharedSpec` (5 per family, exhaustive blueprint search) both assume the
  five classic buildings of one egg; adding themed ids would have broken both. Wishes and Rules do not read `byFamily`.
  Code that wants "every building of a family" uses `byFamilyAll`; a theme book uses `byTheme` / `Blueprint.idsInBook`.
- **Wildcards: only classic Rares** (unchanged behaviour). Reason: every themed egg result is Rare or better, so
  "Rare+ is a wildcard" would make all 16 themed buildings wildcards and Neighbor Likes would stop meaning anything
  for themed cities; a Mythic/Celestial wildcard would also be a 3-star magnet worth +60 % income on top of the highest
  base rate. Their specialness is income, silhouette and the signature moment. Themed buildings use the classic family
  like-rules (Home likes Green + Shop; Green and Shop like Home).

### Eggs.luau

- `wildwest` / `modern`: `family = nil`, `theme`, `hatchSeconds = 2700`, `firstHatchSeconds = 300`, weights
  **Rare 350 + 350, Legendary 110 + 110, Mythic 35 + 35, Celestial 5 + 5 (sum 1000)**: the contract's percentages x 10
  as integers. `Eggs.odds` returns percentages (`weight x 100 / total`): exactly 35 / 11 / 3.5 / 0.5, sum 100. The roll
  code is scale-free (`r < acc / total`); `Rules.forcedRand` reads the total from the table, so nothing else depends
  on the scale. Classic eggs are byte-for-byte unchanged (CatalogSpec compares them with the pre-pass tables).
- **`firstRandomDone` key = `Eggs.firstKey(eggType)`**: family for classic random eggs (`"Home"`/`"Green"`/`"Shop"`,
  unchanged), the theme id for themed eggs (`"wildwest"`/`"modern"`), nil for starters. `Eggs.hatchSeconds(eggType,
  firstRandomDone[firstKey])` gives 300 s for the first themed egg of a theme, 60 s for the first classic egg of a family.
  Migration: old saves have no theme keys; a missing key reads as false (the first themed egg is then short, as intended).
- `Eggs.familyOf(themedEgg)` returns **nil** (unchanged function; themed eggs hatch Home, Green and Shop buildings).
  New: `themeOf(eggType)`, `firstKey`, `themeEgg(theme)`, `THEME_EGG`, `RANDOM_ORDER` (sprout, cozy, market, wildwest,
  modern), `eggFor(buildingId)` (the non-starter egg that can roll it; replaces `Eggs.familyEgg(b.family)` for "which egg
  hatches this building").
- Theme purity is guaranteed by the tables (CatalogSpec checks every weight row and 200,000 deterministic rolls per
  egg): a themed egg only ever rolls its theme, classic eggs only classic buildings.

Callers that must not assume an egg has a family (grep, today's files):

| File | Code | What happens with a themed egg | Owner |
|---|---|---|---|
| `src/server/Rules.luau` | `eggFamily` (shelf/cradle `family` in PublicState) | already returns nil for themed eggs (T3 updated it) | T3 |
| `src/server/Rules.luau` | Hatch / LoadCradle / shelfView / shopView first-egg flag | must use `Eggs.firstKey` (T3 has switched: `frKey`) ; the shop offer's `o.family` is the SHOP key (`"WildWest"`), never a firstRandomDone key | T3 |
| `src/server/Rules.luau` | Hatch stamps | must add to `profile.stamps[Blueprint.bookOf(id)]`, not `b.family` (T3 has switched) | T3 |
| `src/server/Rules.luau` | `Rules.rollableEgg` (`Eggs.familyEgg(b.family)`) | wrong egg for themed buildings: use `Eggs.eggFor(id)` | T3 |
| `src/client/Hud.luau` | `eggFamily(eggType)` (line ~107; used for shelf chips and the hatch result) | falls back to the first weight's family: a themed egg shows as "Home". Use `Eggs.themeOf` and show the theme | T1 |
| `src/client/Hud.luau` | Blueprint book (`Buildings.byFamily[fam]`, `Eggs.familyEgg(fam)`, `Config.BLUEPRINT_COST`) | classic books keep working; theme books need `Blueprint.idsInBook(theme)`, `Blueprint.costFor(id, Tuning)`, odds from `state.odds[Eggs.themeEgg(theme)]` | T1 |
| `src/client/World.luau` | `eggSource(eggType, family)` falls back to `Eggs.familyEgg(family)` inside `pcall` | safe; needs `Assets.Eggs/wildwest` and `/modern` (Fable's shells) or it uses the generic art | T7 / Fable |
| `src/client/Fx.luau` | `familyColors(opts.family or opts.eggType)` | receives `"wildwest"` / `"modern"` as the key: give themes a colour entry | T7 |
| `src/client/HatchSequence.luau` | `result.family` | the hatch result's `family` is the BUILDING's family (always set); do not use it to pick the egg shell | T7 |

### Blueprint.luau

- Books: `Blueprint.BOOKS = {"Home", "Green", "Shop", "wildwest", "modern"}`; `profile.stamps` is keyed by book id.
- `bookOf(buildingId)` → family (classic) or theme (themed), nil unknown. `costFor(buildingId, Tuning)` → 24 (classic,
  `Config.BLUEPRINT_COST`) or `Tuning.THEME_PICK_COST[rarity]`; nil when unknown or the cost is missing/invalid (never
  free). `canPickBuilding(stamps, id, Tuning)`, `idsInBook(book)`, `isBook(book)`. `stampsFor`, `canPick`, `afterPick`,
  `COST` are unchanged (classic).
- **What T3 must do in `BlueprintPick`** (T3's current Rules already follows this): payload `{book (alias theme or
  family), id}`; `Blueprint.isBook(book)`; `Blueprint.bookOf(id) == book` (a themed Home can never be paid from the classic
  Home book); `cost = Blueprint.costFor(id, Tuning)` (nil → `bad_pick`); `stamps[book] >= cost` else
  `not_enough_stamps`; commit `stamps[book] -= cost`, storage + owned. Hatch adds `Blueprint.stampsFor(...)` to
  `stamps[Blueprint.bookOf(id)]`. New profiles and the migration add `stamps.wildwest = 0`, `stamps.modern = 0`. The
  debug `grant` validates stamp keys with `Blueprint.isBook`. Picks are allowed for owned buildings too (as classic);
  see "Exploits" for why that is harmless.

### Decor.luau

- The five ids and names stay (old saves render placed decor). The `free` flag is gone (now `legacy = true`).
  New: `isLegacy(id)`, `ownedCount(decorOwned, id)`, `canPlace(decorOwned, id)` (needs an owned copy),
  `countPlaced(placedList)` (migration helper: `{[id] = n}` of placed decor).
- `Decor.isFree` is kept only as a DEPRECATED alias of `isLegacy`, because `Wishes.luau` (T3) still reads it for old
  `decor` wishes and `SharedSpec` asserts it. It no longer means "free to place". T3: switch to `isLegacy`, then delete it.

### Shop.luau (generic fix)

`Shop.price` now honours an optional per-entry `step` and `stepsMax` in `Tuning.SHOP[family]` (falls back to the global
`PRICE_STEP` / `PRICE_STEPS_MAX` when absent or invalid; entries without them price exactly as before, so ShopSpec and
the classic ladder are unaffected; CatalogSpec checks both). Needed for the proposal: the classic 12 % x 15 ladder
cannot size a sink for themed eggs. Parity: `1000 x (1 + 2.5 x n)` is exact in doubles for every n (integers), so the
rounding cannot flip. Note for whoever owns `tools/shop_sim.py`: its Tuning regex needs an entry to close right after
`qty`, so it silently skips entries that carry `step`/`stepsMax` (it only reports, nothing breaks); `themes_sim.py`
parses them itself.

## Tests (CatalogSpec)

`src/tests/CatalogSpec.luau` (`function(Shared) -> {passed, failed, lines}`; needs Buildings, Eggs, Blueprint, Decor,
Tuning, Config, Shop). Covers: exact ids/names/themes/families/rarities/signatures/art of all 31; classic order kept;
footprint, envelopes, signatures only and always on Mythic/Celestial; wildcard and likes per building; the ladder and
ranks; 2 per rarity per theme; byFamily classic-only, byFamilyAll 12/9/10; classic eggs equal to the pre-pass tables;
themed weights, totals (1000) and odds (35/11/3.5/0.5), hatch 2700/300, firstKey/themeOf/familyOf/eggFor; odds table =
roll table for every egg; roll edges (band boundaries, 0, 1.5, -1, NaN); 200,000 LCG rolls per random egg with zero
foreign-theme results, every frequency within 5 standard deviations, and the exact counts of the Python mirror
(parity); Blueprint books/costs/bookOf for every building; Decor ownership helpers; the Shop override.
**T8:** add `CatalogSpec` to `studio/RunTests.luau` next to EconomySpec/ShopSpec.

Specs owned by others that the themes pass breaks (not edited by me):
- `SharedSpec` (T3): "buildings 15 in catalogue" (now 31), the Rare-wildcard loop and "buildings 3 rares" (iterate
  `Buildings.byTheme.classic` instead of `byId`).
- `EconomySpec` (no owner this pass): "future rarity fallback" uses rarity `"Mythic"` as the unknown tier and expects 30 /
  42; Mythic is now a known rarity (100, or 65 with the proposal). Use a made-up rarity (e.g. `"Mystery"`) and expect the
  highest rate in Tuning (180 today, 90 with the proposal).
- `ShopSpec` (no owner): "families count" expects 3; Tuning now has 5 (the lead added WildWest/Modern).

## Simulation model

Assumptions (not in a contract):
- Sessions: **casual** 1 x 15 min/day (19:00), **regular** 2 x 20 min/day (08:00, 18:00), **long** 2 x 90 min/day
  (10:00, 18:00). Eggs keep warming offline; hatching needs the player (next session). Offline income through
  `Economy.accrue(online = false)` at the start of each session (25 % for at most 4 h).
- Tutorial as `economy_sim.py` (cottage at 0:15, tree at 0:40, side by side). The 3rd cradle at 40 min of play
  (City Level replaces Maple Lane; the sensible player reached Maple Lane at 39 min in `ECONOMY_SIM.md`).
- Shop: the real lineup hash (each run starts at a random window), per-player allowance, lifetime price ladder per shop
  family, shelf cap 6, 10 s from purchase to loadable. Wish coins not modelled (real players earn a little more).
- Policy ("collector"): buys themed eggs whenever one is in stock, allowance left, shelf room and affordable (theme with
  fewer distinct buildings first); while the plot has room keeps ONE cradle on classic eggs (Sprout, else Cozy, else
  Market) to grow the city; all other cradles and every cradle at log-off get themed eggs. When the plot has <= 2 free
  cells it buys the next land as soon as it can, and saves for it (stops buying eggs) if the price is within 60 minutes
  of income. Placement: the free cell with the largest income gain; on a full plot a new building replaces the
  lowest-rarity placed one if it earns more. Stamp picks: theme book, target = rarest unowned building of that theme,
  picked as soon as affordable.
- "Coin-waiting" = online time during which the player wants something it could buy right now (an in-stock themed egg
  with allowance and shelf room, or the next land on a full plot) but has too few coins for every such thing.
- Runs end when both themes are complete or after 240 / 120 / 60 days (casual / regular / long). 200 runs per type.

## Results (SIMULATION, real output of `python tools/themes_sim.py`)

#### Luck vs stamp pick, one theme (baseline, closed form)

| rarity | chance per egg (one building) | eggs by luck: median / p90 | stamps per pick | eggs to earn the pick (~1.9 stamps/egg) |
|---|---|---|---|---|
| Rare | 35.00% | 2 / 5 | 12 | 6 |
| Legendary | 11.00% | 6 / 20 | 30 | 16 |
| Mythic | 3.50% | 19 / 65 | 80 | 42 |
| Celestial | 0.50% | 138 / 459 | 200 | 105 |

### baseline tuning (SIMULATION, 200 runs per player type, seed 20261112)

Themed shop: WildWest base 600 chance 0.50 qty 1-2 step 0.12 cap 15 steps (top price 1680); Modern base 600 chance 0.50 qty 1-2 step 0.12 cap 15 steps (top price 1680)
Land: 400 / 1.5k / 5.0k / 15k; picks: Rare 12, Legendary 30, Mythic 80, Celestial 200; income Legendary/Mythic/Celestial: 55 / 100 / 180; themed hatch 2700 s (first 300 s)
Max days simulated: casual 240, regular 120, long 60 (unreached = '>' in the percentiles).

#### Milestones

| player | milestone | reached | play time median / p90 (h:mm) | day median / p90 | coins spent by then (median) | by stamp pick |
|---|---|---|---|---|---|---|
| casual | 1st themed egg bought | 100% | 0:15 / 0:20 | 2 / 2 | 835 |  |
| casual | 1st themed hatch | 100% | 0:20 / 0:25 | 2 / 2 | 2.2k |  |
| casual | 1st Legendary or better | 100% | 0:30 / 1:00 | 3 / 5 | 5.1k | 0% |
| casual | 1st Mythic or better | 100% | 1:00 / 3:00 | 5 / 13 | 12k | 0% |
| casual | 1st Celestial | 100% | 6:30 / 16:00 | 27 / 65 | 127k | 18% |
| casual | one theme complete | 100% | 17:00 / 27:00 | 69 / 109 | 355k |  |
| casual | both themes complete | 100% | 22:00 / 30:00 | 89 / 121 | 438k |  |
| regular | 1st themed egg bought | 100% | 0:18 / 0:20 | 1 / 1 | 835 |  |
| regular | 1st themed hatch | 100% | 0:25 / 0:25 | 1 / 1 | 1.6k |  |
| regular | 1st Legendary or better | 100% | 0:40 / 1:00 | 2 / 2 | 4.6k | 0% |
| regular | 1st Mythic or better | 100% | 1:20 / 3:20 | 3 / 6 | 13k | 0% |
| regular | 1st Celestial | 100% | 7:20 / 20:20 | 12 / 31 | 100k | 12% |
| regular | one theme complete | 100% | 22:20 / 29:00 | 34 / 44 | 346k |  |
| regular | both themes complete | 100% | 26:40 / 36:20 | 41 / 55 | 411k |  |
| long | 1st themed egg bought | 100% | 0:18 / 0:20 | 1 / 1 | 835 |  |
| long | 1st themed hatch | 100% | 0:25 / 0:25 | 1 / 1 | 1.5k |  |
| long | 1st Legendary or better | 100% | 1:15 / 1:30 | 1 / 1 | 8.0k | 0% |
| long | 1st Mythic or better | 100% | 2:15 / 6:00 | 1 / 3 | 13k | 0% |
| long | 1st Celestial | 100% | 15:45 / 36:45 | 6 / 13 | 125k | 19% |
| long | one theme complete | 100% | 39:00 / 52:30 | 13 / 18 | 353k |  |
| long | both themes complete | 100% | 45:00 / 63:45 | 15 / 22 | 417k |  |

#### Wallet and income

| player | at | reached | wallet median | income/min median | wallet = minutes of income | land level | buildings placed | themed hatched | coins spent eggs/land (median) |
|---|---|---|---|---|---|---|---|---|---|
| casual | play 0:30 | 100% | 4.0k | 209 | 19 | 1 | 10 | 2 | 3.1k / 0 |
| casual | play 2:00 | 100% | 291k | 1355 | 215 | 1 | 34 | 18 | 28k / 0 |
| casual | play 5:00 | 100% | 1000k | 3760 | 266 | 3 | 82 | 54 | 88k / 1.9k |
| casual | play 20:00 | 57% | 1000k | 10781 | 93 | 5 | 150 | 234 | 391k / 22k |
| casual | end of day 1 | 100% | 429 | 64 | 6 | 1 | 5 | 0 | 185 / 0 |
| casual | end of day 3 | 100% | 16k | 330 | 51 | 1 | 14 | 3 | 8.8k / 0 |
| casual | end of day 7 | 100% | 205k | 1148 | 179 | 1 | 30 | 15 | 23k / 0 |
| casual | end of day 14 | 100% | 1000k | 2585 | 386 | 1 | 58 | 36 | 58k / 0 |
| casual | end of day 30 | 100% | 1000k | 5859 | 171 | 5 | 122 | 84 | 140k / 22k |
| regular | play 0:30 | 100% | 6.0k | 194 | 29 | 1 | 10 | 1 | 3.0k / 0 |
| regular | play 2:00 | 100% | 178k | 1023 | 174 | 1 | 28 | 13 | 21k / 0 |
| regular | play 5:00 | 100% | 1000k | 2827 | 354 | 2 | 63 | 40 | 65k / 400 |
| regular | play 20:00 | 89% | 1000k | 9620 | 104 | 5 | 150 | 175 | 293k / 22k |
| regular | end of day 1 | 100% | 5.0k | 272 | 17 | 1 | 12 | 2 | 7.0k / 0 |
| regular | end of day 3 | 100% | 178k | 1023 | 174 | 1 | 28 | 13 | 21k / 0 |
| regular | end of day 7 | 100% | 1000k | 2648 | 378 | 1 | 60 | 37 | 60k / 0 |
| regular | end of day 14 | 100% | 1000k | 5525 | 181 | 4 | 114 | 79 | 131k / 6.9k |
| regular | end of day 30 | 92% | 1000k | 9620 | 104 | 5 | 150 | 175 | 293k / 22k |
| long | play 0:30 | 100% | 586 | 203 | 3 | 1 | 10 | 1 | 2.2k / 0 |
| long | play 2:00 | 100% | 58k | 639 | 88 | 1 | 22 | 7 | 13k / 0 |
| long | play 5:00 | 100% | 380k | 1546 | 246 | 1 | 40 | 21 | 33k / 0 |
| long | play 20:00 | 100% | 1000k | 6391 | 156 | 5 | 130 | 92 | 153k / 22k |
| long | end of day 1 | 100% | 100k | 941 | 105 | 1 | 28 | 12 | 18k / 0 |
| long | end of day 3 | 100% | 997k | 2840 | 351 | 2 | 64 | 40 | 63k / 400 |
| long | end of day 7 | 100% | 998k | 6686 | 149 | 5 | 136 | 97 | 160k / 22k |
| long | end of day 14 | 78% | 1000k | 10680 | 94 | 5 | 150 | 219 | 365k / 22k |

#### Share of online time the player is waiting for COINS (wants an in-stock themed egg or the next land, cannot afford it)

| player | play 0:00-0:30 | play 0:30-2:00 | play 2:00-5:00 | play 5:00-20:00 | play 20:00-end |
|---|---|---|---|---|---|
| casual | 37% | 0% | 0% | 0% | 0% |
| regular | 47% | 0% | 0% | 0% | 0% |
| long | 64% | 8% | 0% | 0% | 0% |

#### Land

| player | level (price) | plot full (needs it): play median | bought: play median (h:mm) / day median | wait full -> bought (median) | coins first >= price: play median | reached |
|---|---|---|---|---|---|---|
| casual | 2 (400) | 3:35 | 3:35 / 15 | 0:00 | 0:15 | 100% |
| casual | 3 (1.5k) | 4:35 | 4:35 / 19 | 0:00 | 0:15 | 100% |
| casual | 4 (5.0k) | 5:35 | 5:35 / 23 | 0:00 | 0:30 | 100% |
| casual | 5 (15k) | 7:05 | 7:05 / 29 | 0:00 | 0:30 | 100% |
| regular | 2 (400) | 4:40 | 4:40 / 8 | 0:00 | 0:15 | 100% |
| regular | 3 (1.5k) | 6:00 | 6:00 / 10 | 0:00 | 0:20 | 100% |
| regular | 4 (5.0k) | 7:25 | 7:25 / 12 | 0:00 | 0:20 | 100% |
| regular | 5 (15k) | 9:25 | 9:25 / 15 | 0:00 | 0:40 | 100% |
| long | 2 (400) | 8:20 | 8:20 / 3 | 0:00 | 0:15 | 100% |
| long | 3 (1.5k) | 11:15 | 11:15 / 4 | 0:00 | 0:40 | 100% |
| long | 4 (5.0k) | 13:30 | 13:30 / 5 | 0:00 | 1:10 | 100% |
| long | 5 (15k) | 18:00 | 18:00 / 6 | 0:00 | 1:30 | 100% |

Themed eggs hatched until the run ended (median): casual 252, regular 236, long 238; stamp picks per run (mean): casual 2.2, regular 2.1, long 2.2

#### Luck vs stamp pick, one theme (proposed, closed form)

| rarity | chance per egg (one building) | eggs by luck: median / p90 | stamps per pick | eggs to earn the pick (~1.9 stamps/egg) |
|---|---|---|---|---|
| Rare | 35.00% | 2 / 5 | 10 | 5 |
| Legendary | 11.00% | 6 / 20 | 25 | 13 |
| Mythic | 3.50% | 19 / 65 | 60 | 32 |
| Celestial | 0.50% | 138 / 459 | 120 | 63 |

### proposed tuning (SIMULATION, 200 runs per player type, seed 20261112)

Themed shop: WildWest base 1000 chance 0.50 qty 1-2 step 2.5 cap 72 steps (top price 181000); Modern base 1000 chance 0.50 qty 1-2 step 2.5 cap 72 steps (top price 181000)
Land: 30k / 60k / 120k / 250k; picks: Rare 10, Legendary 25, Mythic 60, Celestial 120; income Legendary/Mythic/Celestial: 45 / 65 / 90; themed hatch 2700 s (first 300 s)
Max days simulated: casual 240, regular 120, long 60 (unreached = '>' in the percentiles).

#### Milestones

| player | milestone | reached | play time median / p90 (h:mm) | day median / p90 | coins spent by then (median) | by stamp pick |
|---|---|---|---|---|---|---|
| casual | 1st themed egg bought | 100% | 0:15 / 0:20 | 2 / 2 | 1.2k |  |
| casual | 1st themed hatch | 100% | 0:20 / 0:25 | 2 / 2 | 4.7k |  |
| casual | 1st Legendary or better | 100% | 0:30 / 1:00 | 3 / 5 | 5.9k | 0% |
| casual | 1st Mythic or better | 100% | 1:15 / 2:45 | 6 / 12 | 74k | 0% |
| casual | 1st Celestial | 100% | 7:00 / 10:45 | 29 / 44 | 4439k | 36% |
| casual | one theme complete | 100% | 11:45 / 20:15 | 48 / 82 | 12601k |  |
| casual | both themes complete | 100% | 16:30 / 21:15 | 67 / 86 | 22283k |  |
| regular | 1st themed egg bought | 100% | 0:20 / 0:25 | 1 / 1 | 1.3k |  |
| regular | 1st themed hatch | 100% | 0:25 / 0:30 | 1 / 1 | 5.8k |  |
| regular | 1st Legendary or better | 100% | 0:40 / 1:00 | 2 / 2 | 6.1k | 0% |
| regular | 1st Mythic or better | 100% | 1:20 / 3:40 | 3 / 6 | 64k | 0% |
| regular | 1st Celestial | 100% | 6:20 / 13:40 | 10 / 21 | 2279k | 26% |
| regular | one theme complete | 100% | 15:20 / 25:00 | 24 / 38 | 12426k |  |
| regular | both themes complete | 100% | 21:20 / 27:40 | 33 / 42 | 22490k |  |
| long | 1st themed egg bought | 100% | 0:23 / 0:25 | 1 / 1 | 1.3k |  |
| long | 1st themed hatch | 100% | 0:30 / 0:30 | 1 / 1 | 1.4k |  |
| long | 1st Legendary or better | 100% | 1:26 / 2:15 | 1 / 1 | 17k | 0% |
| long | 1st Mythic or better | 100% | 3:00 / 7:30 | 2 / 3 | 121k | 0% |
| long | 1st Celestial | 100% | 18:45 / 27:45 | 7 / 10 | 4803k | 28% |
| long | one theme complete | 100% | 29:15 / 50:15 | 10 / 17 | 11488k |  |
| long | both themes complete | 100% | 42:00 / 54:45 | 15 / 19 | 21796k |  |

#### Wallet and income

| player | at | reached | wallet median | income/min median | wallet = minutes of income | land level | buildings placed | themed hatched | coins spent eggs/land (median) |
|---|---|---|---|---|---|---|---|---|---|
| casual | play 0:30 | 100% | 1.9k | 208 | 9 | 1 | 10 | 2 | 5.7k / 0 |
| casual | play 2:00 | 100% | 19k | 1254 | 15 | 1 | 40 | 16 | 273k / 0 |
| casual | play 5:00 | 100% | 59k | 3378 | 18 | 3 | 90 | 52 | 2162k / 90k |
| casual | play 20:00 | 25% | 591k | 8846 | 69 | 5 | 150 | 231 | 30123k / 460k |
| casual | end of day 1 | 100% | 456 | 64 | 6 | 1 | 5 | 0 | 185 / 0 |
| casual | end of day 3 | 100% | 4.3k | 320 | 13 | 1 | 14 | 3 | 21k / 0 |
| casual | end of day 7 | 100% | 12k | 1063 | 12 | 1 | 35 | 13 | 200k / 0 |
| casual | end of day 14 | 100% | 26k | 2310 | 12 | 2 | 66 | 34 | 1002k / 30k |
| casual | end of day 30 | 100% | 88k | 5187 | 17 | 5 | 129 | 82 | 4946k / 460k |
| regular | play 0:30 | 100% | 2.9k | 180 | 17 | 1 | 10 | 1 | 5.8k / 0 |
| regular | play 2:00 | 100% | 13k | 1008 | 14 | 1 | 34 | 12 | 178k / 0 |
| regular | play 5:00 | 100% | 64k | 2621 | 24 | 2 | 71 | 39 | 1372k / 30k |
| regular | play 20:00 | 65% | 618k | 8318 | 74 | 5 | 150 | 174 | 19806k / 460k |
| regular | end of day 1 | 100% | 3.1k | 260 | 12 | 1 | 13 | 2 | 9.4k / 0 |
| regular | end of day 3 | 100% | 12k | 1008 | 11 | 1 | 34 | 12 | 183k / 0 |
| regular | end of day 7 | 100% | 45k | 2450 | 19 | 2 | 67 | 36 | 1203k / 30k |
| regular | end of day 14 | 100% | 245k | 4976 | 49 | 5 | 122 | 78 | 4644k / 460k |
| regular | end of day 30 | 66% | 614k | 8318 | 73 | 5 | 150 | 174 | 19806k / 460k |
| long | play 0:30 | 100% | 852 | 164 | 6 | 1 | 10 | 0 | 1.5k / 0 |
| long | play 2:00 | 100% | 8.8k | 703 | 12 | 1 | 32 | 5 | 75k / 0 |
| long | play 5:00 | 100% | 25k | 1428 | 18 | 1 | 50 | 17 | 387k / 0 |
| long | play 20:00 | 100% | 73k | 5528 | 13 | 5 | 145 | 84 | 5159k / 460k |
| long | end of day 1 | 100% | 10k | 903 | 11 | 1 | 37 | 8 | 121k / 0 |
| long | end of day 3 | 100% | 27k | 2538 | 11 | 2 | 74 | 36 | 1049k / 30k |
| long | end of day 7 | 100% | 64k | 5787 | 11 | 5 | 150 | 89 | 5506k / 460k |
| long | end of day 14 | 62% | 111k | 8315 | 13 | 5 | 150 | 184 | 20893k / 460k |

#### Share of online time the player is waiting for COINS (wants an in-stock themed egg or the next land, cannot afford it)

| player | play 0:00-0:30 | play 0:30-2:00 | play 2:00-5:00 | play 5:00-20:00 | play 20:00-end |
|---|---|---|---|---|---|
| casual | 58% | 36% | 30% | 7% | 0% |
| regular | 57% | 44% | 31% | 4% | 0% |
| long | 70% | 60% | 55% | 54% | 49% |

#### Land

| player | level (price) | plot full (needs it): play median | bought: play median (h:mm) / day median | wait full -> bought (median) | coins first >= price: play median | reached |
|---|---|---|---|---|---|---|
| casual | 2 (30k) | 3:12 | 3:15 / 14 | 0:00 | 1:00 | 100% |
| casual | 3 (60k) | 4:05 | 4:11 / 17 | 0:00 | 1:30 | 100% |
| casual | 4 (120k) | 5:05 | 5:15 / 22 | 0:00 | 2:45 | 100% |
| casual | 5 (250k) | 6:35 | 6:45 / 28 | 0:00 | 4:45 | 100% |
| regular | 2 (30k) | 4:00 | 4:00 / 7 | 0:00 | 1:05 | 100% |
| regular | 3 (60k) | 5:20 | 5:20 / 9 | 0:00 | 1:57 | 100% |
| regular | 4 (120k) | 6:45 | 6:45 / 11 | 0:00 | 3:20 | 100% |
| regular | 5 (250k) | 8:45 | 8:45 / 14 | 0:00 | 5:25 | 100% |
| long | 2 (30k) | 6:45 | 6:50 / 3 | 0:00 | 1:30 | 100% |
| long | 3 (60k) | 9:05 | 9:05 / 4 | 0:00 | 3:00 | 100% |
| long | 4 (120k) | 12:00 | 12:00 / 5 | 0:01 | 6:00 | 100% |
| long | 5 (250k) | 15:45 | 16:30 / 6 | 0:29 | 13:30 | 100% |

Themed eggs hatched until the run ended (median): casual 191, regular 190, long 189; stamp picks per run (mean): casual 2.9, regular 2.7, long 2.8

## Each change on its own (SIMULATION, `python tools/themes_sim.py --runs 100 --ablation`)

| variant | player | both themes: day median / p90 | 1st Celestial: day median | coin-waiting 0:30-2:00 / 2-5 h / 5-20 h | wallet in minutes of income, day 7 / day 30 | wallet at cap (999,999) day 30 |
|---|---|---|---|---|---|---|
| baseline (Tuning today) | casual | 95 / 131 | 27 | 0% / 0% / 0% | 179 / 171 | 81% |
| baseline (Tuning today) | regular | 41 / 54 | 13 | 0% / 0% / 0% | 376 / 104 | 89% |
| baseline (Tuning today) | long | 16 / 22 | 6 | 7% / 0% / 0% | 149 / -- | -- |
| + themed ladder only (1000, +2500, 72 steps) | casual | 86 / 130 | 23 | 34% / 11% / 0% | 11 / 124 | 1% |
| + themed ladder only (1000, +2500, 72 steps) | regular | 38 / 54 | 11 | 42% / 15% / 0% | 65 / 68 | 2% |
| + themed ladder only (1000, +2500, 72 steps) | long | 17 / 23 | 7 | 59% / 51% / 15% | 53 / -- | -- |
| + ladder + land 30k/60k/120k/250k | casual | 86 / 127 | 23 | 34% / 14% / 1% | 11 / 96 | 0% |
| + ladder + land 30k/60k/120k/250k | regular | 38 / 53 | 12 | 42% / 16% / 1% | 53 / 68 | 2% |
| + ladder + land 30k/60k/120k/250k | long | 17 / 22 | 6 | 59% / 51% / 32% | 17 / -- | -- |
| + ladder + land + picks 10/25/60/120 | casual | 67 / 85 | 23 | 34% / 14% / 1% | 11 / 96 | 0% |
| + ladder + land + picks 10/25/60/120 | regular | 33 / 42 | 12 | 42% / 16% / 1% | 53 / 64 | 6% |
| + ladder + land + picks 10/25/60/120 | long | 13 / 17 | 6 | 59% / 51% / 32% | 16 / -- | -- |
| proposed (all, income 45/65/90) | casual | 67 / 86 | 26 | 37% / 31% / 7% | 11 / 17 | 0% |
| proposed (all, income 45/65/90) | regular | 33 / 43 | 11 | 45% / 30% / 4% | 20 / 74 | 10% |
| proposed (all, income 45/65/90) | long | 15 / 19 | 7 | 59% / 57% / 54% | 11 / -- | -- |
| proposed but income 55/100/180 | casual | 67 / 85 | 23 | 34% / 14% / 1% | 11 / 96 | 0% |
| proposed but income 55/100/180 | regular | 33 / 42 | 12 | 42% / 16% / 1% | 53 / 64 | 6% |
| proposed but income 55/100/180 | long | 13 / 17 | 6 | 59% / 51% / 32% | 16 / -- | -- |
| proposed with hatch 1800 s | casual | 67 / 86 | 26 | 37% / 31% / 7% | 11 / 17 | 0% |
| proposed with hatch 1800 s | regular | 33 / 43 | 11 | 45% / 30% / 4% | 20 / 74 | 10% |
| proposed with hatch 1800 s | long | 14 / 18 | 5 | 58% / 62% / 59% | 11 / -- | -- |

## Proposal (NOT applied; for Fable to paste into `src/shared/Tuning.luau`)

```lua
	INCOME_PER_MIN = { Common = 10, Uncommon = 16, Rare = 30, Legendary = 45, Mythic = 65, Celestial = 90 },
	SHOP = {
		...
		-- 1,000 then +2,500 per earlier egg of that theme (step 2.5 x base), at most 72 steps = 181,000 (needs the
		-- per-entry step/stepsMax that Shop.price now reads; write them AFTER qty)
		WildWest = { egg = "wildwest", base = 1000, chance = 0.50, qty = { 1, 2 }, step = 2.5, stepsMax = 72 },
		Modern = { egg = "modern", base = 1000, chance = 0.50, qty = { 1, 2 }, step = 2.5, stepsMax = 72 },
	},
	LAND = {
		{ price = 0, bounds = { 0, 7, 0, 7 } },
		{ price = 30000, bounds = { 0, 7, -2, 7 } },
		{ price = 60000, bounds = { 0, 7, -4, 7 } },
		{ price = 120000, bounds = { -1, 8, -4, 7 } },
		{ price = 250000, bounds = { -1, 8, -7, 7 } },
	},
	THEME_PICK_COST = { Rare = 10, Legendary = 25, Mythic = 60, Celestial = 120 },
```

Unchanged: themed hatch 2,700 s (first of a theme 300 s), chance 0.5, qty 1-2, the themed odds, everything classic.
Ladder: 1,000, 3,500, 6,000, 8,500, 11,000, ..., 26,000 at 10 eggs of a theme, 51,000 at 20, 101,000 at 40, 181,000
from 72 on.

Reasoning:
1. **Why the ladder must be steep.** Every player is cradle-bound for themed eggs (45-minute eggs; casual and regular
   players hatch most of them offline), so eggs per day are fixed: about 3 (casual), 6 (regular), 13 (long). Coins per
   day are about 75 / 160 / 300 minutes of income (session time plus about 60 minutes of income per offline gap from the
   25 %-for-4-h rule). So coins only bind when one themed egg costs about 20-25 minutes of the CURRENT income. Income grows
   with the number of buildings (about 45 coins/min each with stars), which grows with the number of eggs hatched, so a
   price that rises linearly per egg of a theme tracks income without needing the income in `Shop.price` (the
   income-scaled floor `ECONOMY_SIM.md` found would be a contract change). +2,500 per egg is about 15-20 minutes of income
   all the way to the full plot; the 72-step cap (181,000) is about 20 minutes of the full 150-cell plot's income
   (8-9k/min). In 10-run exploration runs, steeper (+3,000) binds casual players even late (29 % waiting at 5-20 h) and slows the long player's
   collection to day 18; flatter (+2,000) lets the surplus return after 2 h (see the exploration runs below).
2. **Base 1,000** (instead of 600): the first themed egg still arrives at the same moment (casual day 2 at 0:15 of play,
   regular 0:20, long 0:23: about 1,000 coins of play) and the first price matches the ladder's step.
3. **Land 30k / 60k / 120k / 250k**: the plot fills at 3-7 h of play (income 2-3k/min) and again after each level;
   each level costs about 15-60 minutes of the income at that moment and pays itself back in about 40 minutes (level 2:
   16 cells x ~45/min) to 3 hours (level 5: 30 cells). The player saves for it
   (pauses eggs) and buys it right when it is needed (median wait 0-30 min). The contract prices (400 ... 15,000) are
   affordable from the first hour and never a decision. A classic-only player (plateau about 1,000/min at 64 buildings)
   still affords level 2 in about 30 minutes.
4. **Picks 10 / 25 / 60 / 120**: the stamp route is the pity floor. At ~1.9 stamps per egg a Celestial pick costs about
   63 eggs of that theme, a little under the luck median for ANY Celestial of the theme (69 eggs) and far under the p90
   for a SPECIFIC one (459 eggs). This is what shortens full sets for casual (89 → 67 days) and regular (41 → 33) players;
   36 % / 26 % / 28 % of first Celestials then come from a pick. Mythic picks (60 ≈ 32 eggs) only rescue the unlucky tail
   (luck median 19 eggs for a specific Mythic).
5. **Income 45 / 65 / 90** (1.5x, 1.44x, 1.38x per tier, the vault's 1.25-1.5x rule): rarity should read through looks and
   the signature, not a 6x income jump. With 55/100/180 the same price ladder lets the surplus come back after 2 h
   (casual 14 % / 1 % waiting at 2-5 h / 5-20 h, wallets 96 minutes of income on day 30); with 45/65/90 it stays 31 % / 7 %
   and 17 minutes.
6. **Hatch stays 2,700 s**: for casual and regular players a themed egg finishes offline either way, so 1,800 s changes
   nothing for them (same table rows); it only helps long-session players, who are already coin-bound.

Known cost of the proposal: long-session players wait for coins about half of their online time all game (49-60 %),
because they are the ones who earned the most surplus before; they still complete both themes as fast as today (day 15).
Wallets of regular players creep back toward the cap after about day 20 (74 minutes of income on day 30, 10 % at the cap
in the 100-run exploration) once the ladder is capped and the land is all bought: that is the end game, where coins are
again a score. The prices are large numbers for a young audience: show them shortened ("181k") with the coin icon.

## Exploits and risks

| # | Risk | Today | With the proposal |
|---|---|---|---|
| 1 | Income from Mythic/Celestial makes everything trivial | Yes, indirectly: income reaches 10-11k/min on a full 150-cell plot, nothing costs more than 15,000, wallets sit at 999,999 (the "Coins Earned" board stops growing for capped players, documented E1 behaviour) | Income 8-9k/min at the end; every themed egg 20 min of income; cap only in the late game |
| 2 | Stamp picks cheaper than luck | Celestial pick ≈ 105 eggs vs luck median 138 for a specific one: the pick is the floor for the 2nd Celestial of a theme (by design: "reachable without luck") | ≈ 63 eggs; same role, earlier. Not an exploit: same cost for everyone, no randomness to game |
| 3 | Picking owned buildings for income | Rules allows picks of owned buildings (as classic). Best income per stamp is a Rare (30/min for 12 stamps); a Celestial pick for income (+180/min for 200 stamps ≈ 105 eggs) is a poor trade | Same (Rare 10 stamps for 30/min; Celestial 120 for 90/min): harmless. If the books should stay "collection only", restrict themed picks to unowned ids in BlueprintPick |
| 4 | Buying only one theme to keep its price low | Each shop family has its own lifetime count, so alternating themes is cheaper | Intended: the sim's policy alternates; both themes cost the same in total |
| 5 | Classic eggs as an infinite cheap income source | Sprouts cost at most 85 and fill the plot in about 2.5 h of play | Unchanged (classic is out of scope); income per cell is capped by the plot, and land is now priced against it |
| 6 | Stocking up before a price change | Prices only move by the player's own purchases (no global change) | Same; a Tuning change to the ladder re-prices from the saved lifetime count (players who already bought many themed eggs jump to the new price at once: announce it, or migrate counts) |
| 7 | Server hop / window edge | Unchanged from `SHOP_NOTES.md` (allowance is saved; worst case a few seconds of extra buying at full price) | Same |
| 8 | Wallet cap 999,999 vs prices | Not reached by prices | Highest price 250,000 (land 5) and 181,000 (egg): always below the cap |


## Not verified

- **No Luau runner here.** `Buildings`, `Eggs`, `Blueprint`, `Decor`, the `Shop.price` change and `CatalogSpec` were
  checked by reading, by a block/bracket balance script, and by the Python mirror (`python tools/themes_sim.py --check`
  prints every number the spec asserts: counts, odds, edges). The first Studio run of CatalogSpec is also the Luau/Python
  parity check (roll counts). Strict-mode type analysis has not been run.
- Player behaviour (sessions, the collector policy, the "city cradle", saving for land, placement, the 3rd cradle at
  40 min of play, 10 s load delay) is assumed, not measured; wish coins, moving buildings, decor and City Level rewards
  are not modelled. Trust differences between tuning sets more than absolute days.
- The ablation table uses 100 runs per type, the full tables 200, so the same variant can differ by a few days between
  them (e.g. baseline casual full set 95 vs 89 days).
- `economy_sim.py` and `shop_sim.py` still run with the new Buildings/Eggs files (they read the classic tables only).
  `economy_sim.py --check` matches `ECONOMY_SIM.md` except the "future rarity fallback" line (100 / 140 instead of 30 / 42),
  which comes from the lead's Tuning (Mythic is now a known rarity), the same cause as the EconomySpec failure above.
  `shop_sim.py` will skip themed entries that carry `step`/`stepsMax` (reporting only).
