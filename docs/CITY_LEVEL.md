# City Level, saves and the Rules integration: themes pass (owner: T3)

Worker T3 (claude-opus-5-5), 2026-11-12. Contract: `docs/THEMES_PASS.md` sections 1, 4-8. Files only: nothing here was
run (no Luau runner locally, no Studio). Same discipline as `docs/SAVES_MIGRATION.md`: the migration is additive, never
takes anything owned away, and running it on its own output changes nothing.

Files: new `src/shared/CityLevel.luau` (pure), new `src/tests/CityLevelSpec.luau`; changed `src/server/Rules.luau`,
`src/server/Profiles.luau` (comments only), `src/server/Fixtures.luau`, `src/shared/Wishes.luau`, `src/shared/Joy.luau`,
`src/shared/Config.luau` (comments only), `src/tests/RulesSpec.luau`, `src/tests/SharedSpec.luau`,
`src/server/Leaderboard.luau`, `src/client/Boards.luau`.

## 1. City Level: the XP table

All numbers are in `CityLevel.XP` / `CityLevel.LEVELS` inside the module (table-driven; they can move to `Tuning.CITY`
later if Fable wants them there: nothing else reads them). Save stores **total XP** (the source of truth) plus the level
as a high-water mark (`level = max(stored, levelFor(xp))`), so a later curve change can never take a level away.

XP comes ONLY from persistent building milestones:

| Source | XP | When |
|---|---|---|
| First placement of a building id never placed before | Common 10, Uncommon 15, Rare 25, Legendary 40, Mythic 60, Celestial 100 (unknown rarity 10) | `Place` of a building whose id is not in `city.distinct` |
| New high-water mark of buildings standing at once | 10 per building above `city.placedPeak` | `Place` when the standing count beats the peak |
| Land level bought | 25 per level (2..5) | `BuyLand` (each level once, `city.landLevel`) |
| Theme-set tier completed | Common 20, Uncommon 30, Rare 40, Legendary 60, Mythic 90, Celestial 140 | every building of one theme AND one rarity is in `distinct` (classic: Common 6 / Uncommon 6 / Rare 3; each theme: 2 per rarity) |

Moving, storing, re-placing the same copy, swapping two buildings, reloading: nothing (the distinct set only grows, the
peak only rises, nothing is ever decremented). Storing everything never lowers XP or the level.

Thresholds (`LEVELS[L]` = total XP to BE level L):

| Level | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| XP | 0 | 40 | 130 | 230 | 350 | 500 | 680 | 890 | 1130 | 1400 | 1700 | 2030 | 2390 | 2780 | 3200 |

Reachable with commons and land only: the six classic commons (60 + Common tier 20), 150 standing buildings at land 5
(1,500), land 2..5 (100) = 1,680 XP = level 10. Every unlock today (level 3) needs no Rare and no luck. Max with
everything (all 31 ids, every tier, 150 standing, all land) is about 3,400 XP = level 15.

### Time to each level (fresh player; cross-checked with `docs/ECONOMY_SIM.md`)

`ECONOMY_SIM.md`: the "sensible" player earns ~74/min at 10 min, ~202/min at 30 min, 700-900/min at 2 h; a placed common
earns 10-14/min, so "income / 12.5" is roughly the number of buildings standing (~6 at 10 min, ~15 at 30 min, ~48 at 2 h,
64 = plot full at 2:20-2:45 on the start area).

| Level | Typical route | Buildings standing | Fresh player (sensible, from join) |
|---|---|---|---|
| 2 | the two starters (2 x 20 XP) | 2 | 0:40 (end of `place_tree`; first `city_level` event in the tutorial) |
| 3 (3rd cradle) | 4-5 distinct commons incl. one Uncommon + peak | 8-9 (worst luck, only duplicate oaks: 11; with land 2: one or two fewer) | ~13-17 min |
| 4 | + first land (2,500 coins) or ~16 standing | ~15-16 | ~30-35 min |
| 5 | ~25 standing, ~9 distinct | ~25 | ~1 h |
| 6-7 | Uncommon tier, more land, ~35-48 standing | 35-48 | 1.5-2 h |
| 8 | plot full on land 1 (64), classic set mostly done | 64 | ~3 h |
| 9-15 | land 3-5 (more cells), themed eggs (Rare+ first placements and tiers) | 64-150 | many sessions |

**The 3rd cradle (level 3).** The lead's target was "about the time Maple Lane took: around 8-9 common buildings placed".
Those two anchors disagree in the simulation: `ECONOMY_SIM.md` has Maple Lane at 39 min (sensible, only 15 % of runs),
35 min (optimiser, 97 %) and 88 min (careless, 59 % of runs), when about 15-17 buildings stand; 8-9 buildings stand at
about 15 min. I followed the explicit building count (level 3 = 130 XP: 8-9 buildings typical, 11 worst case; tested in
CityLevelSpec "reachable with commons"). Unlike Maple Lane it needs no adjacency, no Shop family and no luck, so 100 % of
players get it. **One-number change if the lead wants the old ~35-40 min:** `LEVELS[3] = 230` (about 16 buildings) and
shift levels 4+ up by ~100. **T4's `docs/THEMES_SIM.md` assumed the 3rd cradle at 40 min of play**; with level 3 at ~15
min its themed-egg timings are slightly pessimistic (3 cradles 25 min earlier).

## 2. Unlocks (`CityLevel.UNLOCKS`)

| Level | Unlock id | Effect (applied by `Rules.applyCityUnlocks`, idempotent, never revoked) |
|---|---|---|
| 3 | `cradle_3` | `cradles.unlocked = 3` (slot 3 created empty) |
| others | (none yet) | hooks: add `[level] = "id"` in `CityLevel.UNLOCKS` and its effect in `Rules.applyCityUnlocks` |

Maple Lane unlocks nothing any more. `goals.mapleLane` / `goals.brickPath` stay in saves untouched; a Maple Lane holder
keeps 3 cradles and gets at least level 3. `Joy.mapleLaneMet` stays (tests, old saves) but no rule calls it.

## 3. Migration (`Rules.migrate`, run by `Rules.onLoad` on every load)

Order: economy-pass fields (unchanged) -> tutorial step map (unchanged) -> land -> decorOwned -> theme keys ->
out-of-bounds repair -> City Level -> unlocks -> retired goals. Every step is idempotent (RulesSpec runs migrate twice on
all 15 fixtures and onLoad twice through a serialise round trip).

| Field | New profile (`Rules.newProfile`) | Old / economy-era save (field missing) | Present (themes-era save) |
|---|---|---|---|
| `land` | `{level = 1}` | `{level = 1}` (`Land.ensure`) | kept; garbage level -> 1; a level above the table is never lowered (read as the top level) |
| `decorOwned` | `{}` | counts of decor **currently placed** (they stay placed and owned) | each count floored / garbage -> 0, then raised to the placed count if lower (a placed decor is always owned); never lowered |
| `stamps.wildwest`, `stamps.modern` | 0 | 0 (family books untouched) | kept |
| `firstRandomDone.wildwest`, `.modern` | false | false (so the first themed egg of a theme is short) | kept |
| plot cells outside the save's land bounds | - | never (old saves are all in 0..7) | **repair**: the building goes back to storage (+1), the decor back to the inventory (still in decorOwned). Nothing is deleted. RulesSpec "broken" fixture |
| `city` | `CityLevel.new()` | `CityLevel.backfill(profile)`: see below | kept; `CityLevel.sanitize` repairs garbage (never lowers); a Maple Lane holder below the level-3 XP is raised to it |
| `cradles.unlocked` | 2 | kept; 3 when the back-filled level is >= 3 (`applyCityUnlocks`) | same |
| wishes | - | retired kinds replaced (see below) | same |
| everything else (eggs, shelf, cradle slots, storage, owned, coins, lifetimeCoins, shop, goals, hatchLog, guestbook, settings) | - | **kept exactly** | kept |

**City Level back-fill** (`CityLevel.backfill`, only when the save has no `city`): old saves only know `owned` (every id
ever hatched or picked; buildings are never destroyed, so each owned id still has a copy) and `plot.items`.

- `distinct` = owned ids + placed ids. This is exactly what placing everything owned would give for the collection part,
  so it is the generous choice that can never exceed "place everything you own" (CityLevelSpec checks `<=`). Trade-off: a
  player loses the small first-placement XP for an owned-but-never-placed id (it already counts).
- `placedPeak` = buildings placed now (not storage: the peak means "standing at once").
- tiers from that distinct set; `landLevel` = land level; signatures = signature buildings already placed (marked seen, so
  a moment can never play on load).
- `goals.mapleLane == true` -> XP raised to `LEVELS[3]` if below (level 3, 3rd cradle kept).

Back-filled results for every fixture (`Fixtures.EXPECT.level`):

| Fixture | XP | Level | Cradles after load |
|---|---|---|---|
| mid_tutorial, tut_load_bakery_egg, tut_hatch_bakery | 40 | 2 | 2 |
| tut_place_bakery | 50 | 2 | 2 |
| post_tutorial | 60 | 2 | 2 |
| maple_lane (4 commons owned, 9 standing) | 130 | 3 | 3 (kept) |
| eggs_and_wishes | 95 | 2 | 2 |
| early_v1 | 20 | 1 | 2 |
| fresh_economy | 0 | 1 | 2 |
| rich_shop (all six commons owned: + Common tier) | 130 | 3 | **3 (was 2)**: the City Level unlock |
| decor_placed (new) | 70 | 2 | 2 |
| maple_holder (new: Maple Lane, only 2 standing) | 50 -> 130 | 3 | 3 (kept, egg in cradle 3 kept) |
| themed_collector (new, themes-era: city saved) | 290 | 4 | 3 |
| expanded_city (new, themes-era, land 3) | 140 | 3 | 3 |
| expanded_broken (new: land 1, cells at z -2 / x 8) | 40 (after repair) | 2 | 2 |

**Goals ("wishes") on old saves.** Retired: `visit` (no waves), `joy` (no City Charm), and `decor` goals NOT met by decor
already placed (free decor is gone). A `decor` goal that is met stays and pays its 15 coins when claimed (decided: the
player did the work; it costs nothing). When the tutorial is done each retired goal is replaced in place by a fresh city
goal (new uid), or dropped when nothing is doable right now (the refill timer is restarted if it was stopped); during
the tutorial retired goals are dropped (the board is empty until `done`). This drops the old tutorial flowerbed goal of
pre-economy mid-tutorial saves (it could only be met with free decor).

Two-starter onboarding is unchanged: a new profile has exactly the two starter eggs; `starterGranted` logic untouched.

## 4. Rules changes (surgical; each one)

- `Rules.init` also takes `Shared.CityLevel` and `Shared.Land` (asserted) and builds `Rules.THEMES` (non-classic theme
  ids from the catalogue: `{"modern", "wildwest"}`).
- Bounds: Place / Move / Store use `Land.inBounds(x, z, Land.level(profile, Tuning), Tuning)` (was a constant 8).
- `Rules.cityScore(profile)` = the City Level (`CityLevel.progress(profile.city).level`). Neighbor Likes total is computed
  separately (`publicState.joy.total`, the same number as before).
- `Place` (building): after the commit, `CityLevel.onPlaced` -> events `city_xp` / `city_level` (+ unlocks applied, grant);
  signature check -> `signature` event (+ grant). `Move` never touches City XP or signatures. `Store` changes nothing in
  the city.
- `Place` (decor): needs `decorOwned[id] - placed copies of id > 0`, else `not_owned` (checked after `bad_id`, before
  `decor_full`). A decor id is valid when it is in the Decor catalogue OR already owned. `Store` of a decor removes it
  from the plot; `decorOwned` is unchanged, so it is back in the inventory.
- Maple Lane check removed from placement (`checkMapleLane` gone; the `maple_lane` event is never sent).
- `Hatch`: refuses (`bad_roll`) a roll whose theme differs from the egg's theme (the tables guarantee purity; this turns a
  broken table into an error, never a wrong grant); stamps go to `stamps[Blueprint.bookOf(id)]`; the first-egg flag is
  `Eggs.firstKey(eggType)` (family or theme). `LoadCradle`, shelf view and shop offers use the same key.
- `BlueprintPick{book | theme | family, id}`: `Blueprint.isBook`, `Blueprint.bookOf(id) == book`, cost
  `Blueprint.costFor(id, Tuning)` (nil -> `bad_pick`), `not_enough_stamps` below it. A themed Home can never be bought
  from the classic Home book. Result gains `book`, `cost`.
- New action `BuyLand{level, price, nonce?}` (below). `Rules.ACTIONS` has 13 entries.
- `ClaimWish` pays `Wishes.reward(wish)` (Tuning.WISH_COIN_REWARD, else Wishes' defaults for the new kinds).
- `Rules.rollableEgg` uses `Eggs.eggFor(id)` (themed buildings -> their theme egg).
- `Rules.devGrant` (Studio only): stamp keys may be themes; new `decor = {[decorId] = n}` adds owned decor (QA only; there
  is no decor source in the game).
- `Rules.applyCityUnlocks(profile)` is public (migrate and level-ups call it).
- Every other rule (income accrual points, tutorial, BuyEgg, wish refills, nonce memory, rate gate) is unchanged.

## 5. Actions, events, errors (for T1, T7, T8)

### `BuyLand{level, price, nonce?}`

Errors in order: `max_level`, `not_next_level` (anything but current + 1, including a non-number), `not_enough_coins`
(from `Land.canBuy`), then `price_changed` with `result = {price, level}` (the client-shown price is not the server price
or is missing; nothing charged). Success: `result = {level, price, coins, gain, bounds = {x0, x1, z0, z1}, events}`,
`grant = true`. Coins charged once (`Land.applyPurchase`); `lifetimeCoins` never lowered; City XP +25 for the level.
Replaying the same purchase without a nonce is `not_next_level` (never charged twice). Nonce replay: Game, as BuyEgg.

### New / changed errors

| Action | Error | When |
|---|---|---|
| Place (decor) | `not_owned` | no owned copy left to place (owned - placed <= 0) |
| Place / Move / Store | `out_of_bounds` | now relative to the profile's land level |
| BuyLand | `max_level`, `not_next_level`, `not_enough_coins`, `price_changed` | above |
| BlueprintPick | `bad_pick` | also: unknown book, building not in that book, unpriced rarity |
| Hatch | `bad_roll` | also: a roll outside the egg's theme (should never happen) |

### Events in `result.events`

| Event | Fields | Sent by |
|---|---|---|
| `city_xp` | `gained, xp, level` | Place (building) or BuyLand when XP was added |
| `city_level` | `level, unlocks = {id...}` | when the level rose (unlocks reached on the way, e.g. `{"cradle_3"}`) |
| `signature` | `id, signature, x, z` | first Place of a signature building id in this save (never on Move, load, reconnect, re-place, a second copy) |
| `land` | `level, gain` | BuyLand |
| `joy_changed` | `from, to` | unchanged (Neighbor Likes total) |
| `maple_lane` | - | **removed** (never sent) |

`grant = true` (Game saves at once) on: hatch, BuyEgg, BuyLand, ClaimWish, BlueprintPick, a City Level up, a signature.

### PublicState

Added:

- `city = {level, xp, xpThis, xpNext, nextLevel?, unlocks = {{level, id, reached}}}` (HUD meter "City Level n": `xpThis` of
  `xpNext`; at max level `xpNext = 0`, `nextLevel = nil`).
- `land = {level, bounds = {x0, x1, z0, z1}, max, next = {level, price, gain}?}` (`Land.publicView`; `next` nil when fully
  expanded).
- `inventory = {eggs = <shelf>, buildings = {{id, count, theme, family, rarity}}, decor = {{id, count, owned, placed}}}`
  (`count` = how many can be placed now; buildings in catalogue order).
- `books = {{book, kind = "family" | "theme", stamps, picks = {{id, rarity, cost}}}}` (the five Blueprint books).
- shelf entries, cradle slots and shop offers gain `theme`; shelf / cradle `family` is nil for themed eggs.
- wishes gain `near` (pair), `level` (city_level), `target` (place_more); `count` is also place_more's count.

Kept, meaning unchanged: `joy = {total, stars}` (`total` is the Neighbor Likes sum: the same number it always was; it is
no longer the city score), `stamps` (now also `wildwest` / `modern`), every other field.

Deprecated (still sent so an older client does not break; T1 should stop reading them): `mapleLane = {joy, need,
families}` (Maple Lane is no longer a goal), `goals.mapleLane` / `goals.brickPath` (save compatibility only).

Removed: nothing.

## 6. City goals (`src/shared/Wishes.luau`)

Generated kinds (each only when doable with what the player owns right now and not already met; never decor, never a
visit, never a building the player does not have, so never a Rare they lack; texts <= 40 characters, no "Charm"/"Joy"):

| Kind | Params | Text | Met when | Reward (coins) |
|---|---|---|---|---|
| `neighbor` | building, family | "Put a green spot by Cozy Cottage" | unchanged | 20 (Tuning) |
| `place_more` | count (1-3), target | "Place 2 more buildings" | buildings standing >= target (= standing + count when made); needs that many in storage and free cells | 20 (default) |
| `pair` | family, near | "Put a shop next to a home" | a placed `family` building edge-touches a `near` building (exact families; only Like pairs: Home-Green, Home-Shop, Green-Home, Shop-Home) | 20 (default) |
| `city_level` | level | "Reach City Level 4" | City Level >= level; only offered when placing what is in storage reaches it (`CityLevel.reachableLevel`) | 40 (default) |

Old kinds `decor`, `joy`, `visit` are still understood by `isSatisfied` / `describe` (old saves); an old joy goal reads
"Get 23 Neighbor Likes" (migrate replaces them anyway). Decor goals count any placed decor of that id.
**Proposal for Fable:** add `place_more = 20, pair = 20, city_level = 40` to `Tuning.WISH_COIN_REWARD` (Wishes uses these
defaults until Tuning lists them). Neighbour checks no longer stop at 0..7 (bought cells count). `Wishes.suggestLayout`
still uses the 8x8 start area; nothing in the game calls it any more (tests only).

`src/shared/Joy.luau`: star maths unchanged; any whole-number cell counts (negative / beyond 7 after land), neighbours
are found without the start-area bound; `familiesPlaced` / `mapleLaneMet` only know the three classic families, and
themed buildings score by their family.

## 7. Leaderboard

`src/server/Leaderboard.luau` writes `CityLevel` (= `Rules.cityScore`) and `CityXP` (tie-break) instead of `Charm`;
`src/client/Boards.luau` reads them: board "City Level" ranks by level, then XP, then plot number, then name. The
attribute `Charm` is **renamed** (no compatibility copy: in the game only these two files read it; the stale QA recipe
line is listed in section 8). The world part keeps its name `Board_Charm`; Boards relabels a preset title plate that
still says "City Charm" to "City Level" locally until the plaza is rebuilt. "Coins Earned" is unchanged.

## 8. What the lead must wire (Game.luau / Main.server.luau / others)

1. `Main.server.luau`: add `"CityLevel"` and `"Land"` to the Shared name list before `Rules.init(Shared)` (Rules asserts
   both). Both live in `ReplicatedStorage.HAC.Shared`.
2. `Game.luau` `handle`: the nonce replay must cover BuyLand:
   `local nonce = if action == "BuyEgg" or action == "BuyLand" then payload.nonce else nil` (same memory, `NONCE_KEEP`).
   Save: `res.grant` is true on BuyLand, so the existing `if res.grant or action == "BuyEgg"` saves it. `allowed` comes
   from `Rules.ACTIONS`, so BuyLand is accepted automatically.
3. Plot render: nothing extra in Game: `PlotService.render(player, state)` already applies `state.land.level` (T2,
   `PlotService.applyLand` sets the plot attribute `LandLevel`). `Game.debug.fillPlot` layouts may pass `landLevel`.
4. Leaderboard: no change in Game (`Leaderboard.start{Rules, Profiles, PlotService}` as before; it now writes
   `CityLevel` / `CityXP`).
5. `studio/BuildStreet.luau`: its board title already says "City Level" in the current tree (a plaza built before that
   still says "City Charm"; Boards relabels it at runtime). `studio/QA_Economy.luau:1440` still checks the attribute
   `Charm` = Joy total: stale (T8 / lead: read `CityLevel` = `Rules.cityScore`). `studio/QA_Themes.luau` already tries
   `CityLevel` first. `tools/check_player_text.py` passes on the changed files (run here: 0 hits).
6. `studio/RunTests.luau` (T8): run `CityLevelSpec` (`require(CityLevelSpec)(Shared)`; needs Shared.CityLevel +
   Buildings), plus T4's `CatalogSpec` and T2's `LandSpec`. RulesSpec needs `Rules.init(Shared)` with CityLevel and Land.
7. `Tuning` (Fable): optional `WISH_COIN_REWARD.place_more / pair / city_level` (section 6).
8. `Game.debug.grant` can pass `decor = {[id] = n}` for Studio QA of decor placement; `Game.debug.loadFixture` works for the
   five new fixtures unchanged (they take S only).

## 9. Reconciliation with T4 and T2 (their files read at the end; none edited)

Used as written: `Blueprint.bookOf / costFor / isBook / idsInBook / BOOKS / stampsFor`, `Eggs.firstKey / themeOf / eggFor /
hatchSeconds` (themed first egg 300 s via `firstHatchSeconds`), `Buildings.byId[*].theme / signature / rarity`, `order`,
`RARITIES`, `Decor.byId`, `Land.level / inBounds / canBuy / price / applyPurchase / gain / bounds / cells / ensure /
publicView / count`, `Grid.key`.

Mismatches / notes:

- **3rd-cradle timing:** T4's `THEMES_SIM.md` assumes the 3rd cradle at 40 min of play; it comes at ~15 min here (8-9
  buildings, section 1). Lead decision; one number.
- **Decor model:** `Decor.canPlace(decorOwned, id)` assumes decorOwned = "copies available"; Rules uses "copies owned,
  placed included" (available = owned - placed), as the brief asked. Rules does not call `Decor.canPlace`; T1 must read
  `inventory.decor[i].count` for "available", not `decorOwned`.
- `Decor.isFree`: no longer read by Wishes or SharedSpec (Wishes counts any placed decor of the id). T4 can delete it.
- `Wishes.suggestLayout` (T2's list): still loops the start 8x8; generate() no longer uses it, so no change needed.
- `Grid.neighbours(x, z, bounds?)`: Joy and Wishes no longer call it (own unbounded 4-neighbourhood).
- Tuning moved under my feet (Fable's rulings: land 2,500 / 20,000 / 80,000 / 250,000, pick costs 10 / 25 / 60 / 120):
  every test reads `Land.price` / `Tuning.THEME_PICK_COST`, nothing is hard-coded.
- T4's "Exploits" note: themed picks of already-owned ids are allowed (as classic picks). Kept.
- Other specs broken by the pass that I do not own: `EconomySpec` "future rarity fallback" (Mythic is now known),
  `ShopSpec` family count 3 (now 5): T4 / lead.

## 10. Tests

New `src/tests/CityLevelSpec.luau` (about 60 checks): table shape, levelFor at every threshold, progress, first-place /
peak / tier XP, land XP once per level, **1,000 random move / store / re-place / swap operations never change XP, level,
peak or the distinct set**, storing everything never lowers anything, commons-only routes to level 3 (worst 11
buildings, typical 9, five distinct 8, with land 9) and commons + land to level 10, `reachableLevel`, back-fill (<= placing
everything owned, Maple Lane guarantee, land, signatures marked), sanitize.

`src/tests/RulesSpec.luau` (was 566; now roughly 800-840, depending on how many goals section 30 sees): new sections
25 (five new fixtures: level / XP / land / cradles, nothing lost, eggs / coins / stamps / shop kept, placed decor owned,
idempotent, round trip; decor ownership: store returns, place consumes, `not_owned`, unknown id, devGrant decor; Maple
holder; signature exactly once (place, never on Move / re-place / load / reconnect / second copy / non-signature);
themed hatch stamps; tiered picks Rare / Legendary / Mythic / Celestial and wrong-book refusals; expanded city round trip
and bounds; broken save repaired to storage), 26 (City Level through Rules: no XP from swaps / 20 store+re-place /
reload; refill to the old peak gives nothing; PublicState city / land / inventory / books), 27 (BuyLand happy path,
every error, order, price_changed, replay, all levels, max_level, far cell valid, reload keeps land, nonce memory),
28 (themed purity over 1,000 rolls per egg, forcedRand, rollableEgg, first themed egg short then full, stamps per
theme), 29 (new profile fields, two starters), 30 (city goals: kinds, texts, place_more met and paid). Sections 7 and 13
became City Level tests; 15 / 19 / 20 updated for the new fields.

`src/tests/SharedSpec.luau` (was 184; now about 215): catalogue checks look at the classic theme (themed: never a
wildcard), decor ids still in the catalogue, egg tables check theme purity (classic sums 100), city-goal generation with
a solver for each new kind, describe texts and rewards for the new kinds, no Charm / Joy in goal text.

### Deleted checks (rule intentionally removed)

RulesSpec: `maple: goal set, 3 cradles`, `maple: granted exactly once`, `maple: never revoked`, `maple: Joy >= 20 with
commons` and the `maple3x3: goal met once` / `never re-awarded` pair (replaced by the City Level versions in 7 / 13);
`maple threshold (Rules): Charm 20 Home+Green only, goal not met` and `+ lone bakery meets it, 3 cradles` (replaced:
meeting the old condition unlocks nothing); `save (a): tutorial wish still on the board, not yet satisfied`, `save (a):
resume, flowerbed placed, Charm still 2`, `save (a): resume, the old tutorial wish pays decor coins` (free decor is gone:
the goal is dropped, the flowerbed refused as `not_owned`); `save (b) +8 h: no undoable wish added` with Home = 1
(now 0: the old joy goal is retired); `save (d): wish flags (neighbor satisfied, joy 6 not)` (the joy goal is retired);
`<fixture>: cityScore = the pre-pass Joy total` (now: Neighbor Likes = old Joy total, cityScore = back-filled level);
`<fixture>: ... cradles ... intact` (now slots intact, unlocked never fewer; rich_shop gains its 3rd cradle);
`tutorial: new wishes are neighbor / joy only`. SharedSpec: `buildings 15 in catalogue` (now classic only), `decor <id> in
catalogue and free`, `egg <type> weights sum to 100` for themed eggs (they sum 1000; T4's CatalogSpec), `wishes generate
neighbor and joy`, `describe joy wish says City Charm`.

## 11. Unverified

- Nothing was run: no Luau runner here, no Studio. Files were re-read and passed a crude block / bracket balance check
  only (all eleven changed Luau files). Test counts are estimates.
- Strict-mode type warnings are possible (`any`-heavy code like the rest of Rules).
- Time-to-level figures are derived from `ECONOMY_SIM.md` incomes (buildings ~ income / 12.5), not simulated with the new
  XP table.
- `Boards` title relabel and the leaderboard tie-break were code-read only.
- T1 (Inventory / HUD) and T7 (signature playback) have not been checked against the new PublicState in a running client.
