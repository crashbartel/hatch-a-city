# Saves, migration and onboarding: economy pass (owner: E3)

Worker E3 (claude-opus-5-5), 2026-11-12. Contract: `docs/ECONOMY_PASS.md`. Files: `src/server/Rules.luau`,
`src/server/Profiles.luau`, `src/server/Fixtures.luau`, `src/shared/Wishes.luau`, `src/tests/RulesSpec.luau`,
`src/tests/SharedSpec.luau`. `src/shared/Config.luau` is unchanged (no new locked number was needed).
Files only: nothing here was run in Studio (see "Unverified").

## 1. Profile fields (schema stays v1)

`Rules.migrate(profile, now, ctx?)` runs on every load (through `Rules.onLoad`). It never renames or removes a key,
never takes away anything owned, and running it on its own output changes nothing (RulesSpec 19 runs it twice on
every fixture).

| Field | New profile (`Rules.newProfile(now)`) | Old save (field missing) | Present but garbage |
|---|---|---|---|
| `coins` | 0 | 0 | NaN / inf / negative -> 0 |
| `lifetimeCoins` | 0 | 0 | NaN / inf / negative -> 0 |
| `incomeAt` | `now` | `now` of the first load after the pass (**no back-pay**) | non-finite -> `now` |
| `incomeRemainder` (E1's field: unpaid fraction of a coin, [0, 1)) | 0 | 0 | outside [0, 1) -> 0 |
| `starterGranted` | `true` | `true` (they already had their starters) | left as is |
| `shop` | `{window = 0, bought = {Green=0,Home=0,Shop=0}, count = {Green=0,Home=0,Shop=0}}` | same | missing family counts -> 0, fractions floored, non-table -> zeroed; other keys kept |
| `tutorial.step` | `hatch_cottage` | mapped (section 2) | unknown id -> `hatch_cottage` (catchUp then skips every step real state already meets) |
| `wishes[*].list` | empty | kept; every `visit` wish replaced in place by a fresh `neighbor`/`joy` wish (new uid), or dropped when none is doable (the slot's refill timer is restarted if it was stopped) | - |
| `visits`, `goals.brickPath`, `hatchLog`, `lastSeen` | as before | as before (pre-pass defaults) | - |
| shelf, cradles (incl. an unhatched `starter_market`), plot, storage, owned, stamps, goals, guestbook, settings, hatchLog | - | **kept exactly** | - |

`visits` and wish `visitsAt` stay in old saves (nothing reads them any more; never removed).

## 2. Tutorial step mapping

New list: `hatch_cottage, place_cottage, hatch_tree, place_tree, earn_coins, buy_egg, warm_egg, done`
(`Rules.TUTORIAL_STEPS`). Completion is read from real state after every action AND in `catchUp` (so `earn_coins`
completes on an income tick):

| Step | Complete when |
|---|---|
| hatch_cottage / place_cottage / hatch_tree / place_tree | as before (owned / placed) |
| earn_coins | `coins >= Shop.price("Green", shop.count.Green)` (the Sprout price), or any egg already bought |
| buy_egg | any BuyEgg (`sum(shop.count) > 0`) |
| warm_egg | a random (bought) egg was loaded into a cradle (`firstRandomDone[any] == true`; loading an old `starter_market` does not count) |
| done | `tutorial.done = true`, one wish per family slot, timers start |

`earn_coins` works with the two starters placed anywhere: two commons apart earn 20/min (3 coins from the cottage
while the oak hatches, then 85 s of 5 s ticks; RulesSpec checks 75-90 s). No wish, decor, adjacency or Mayor needed.

Old step -> new step (`Rules.OLD_STEP_MAP`; total over the old ids, no target is also a source, so idempotent):

| Old step (pre-pass save) | Typical state in that save | New step | Eggs held |
|---|---|---|---|
| hatch_cottage, place_cottage, hatch_tree, place_tree | starters / cottage / oak | unchanged | kept (starter eggs stay in their cradles) |
| wish_flowerbed | cottage + oak placed, tutorial flowerbed wish on the board | earn_coins | none; the old tutorial wish stays and pays 15 coins (decor reward) when met, never an egg |
| load_bakery_egg | `starter_market` on the shelf | earn_coins | kept on the shelf; loads (60 s) and hatches the Corner Bakery as before |
| hatch_bakery | `starter_market` warming in a cradle | earn_coins | kept in its cradle with its timer |
| place_bakery | Corner Bakery in storage | earn_coins | none (the bakery stays in storage) |
| done (`tutorial.done == true`) | anything | done | kept |
| any other id | - | hatch_cottage, then real state advances it | kept |

So an old mid-tutorial player continues: earn coins -> buy a Sprout -> warm it -> done, and keeps whatever egg or
bakery they already had. (RulesSpec 20 plays each removed step through to `done`.)

## 3. Where can an egg come from (audit of `Rules.luau`)

Every line that creates an egg table (`{eggUid, eggType}`):

| Place | When | Why it stays |
|---|---|---|
| `Rules.newProfile` (2 eggs: `starter_cozy_1` ready in cradle 1, `starter_sprout_1` 25 s in cradle 2) | only when the store holds no save for the user (`Profiles.loadFor`) or on the Studio-only `Profiles.wipe` | the two free starters; `starterGranted = true` |
| `handlers.BuyEgg` (exactly 1, onto the shelf) | after `Shop.canBuy` passed, the price matched and `Shop.applyPurchase` charged | the only in-game egg source after the starters |
| `Rules.devGrant` (shelf eggs from `spec.shelf`) | `Game.debug.grant`, which exists only in Studio and re-checks `RunService:IsStudio()` | QA only; not an action (`Rules.ACTIONS` has no grant) |

Removed: the tutorial `starter_market` grant (the `wish_flowerbed` step and `Wishes.TUTORIAL` payout) and every wish
egg payout (`ClaimWish` now pays coins). Not egg sources: `LoadCradle` moves a shelf egg into a cradle (same uid);
`Hatch` turns a cradle egg into a building (same uid in `hatchLog`); `migrate`, `catchUp`, `onLoad` never touch shelf or
cradles. `starter_market` stays a valid egg type for old saves and is never granted. RulesSpec tracks every egg uid
through the whole tutorial and through wish claims/refills (only BuyEgg adds one), and reloads every fixture twice,
plus reconnect / long absence / migrate x2 / deepCopy on a profile whose starters hatched (no egg reappears).

## 4. Load order

```
Profiles.loadFor(player)
  Store:load(userId) --fail--> no profile, never saved, player kicked (unchanged)
  data == nil ?  -> Rules.newProfile(now)            (the ONLY starter grant)
  Rules.onLoad(profile, now, makeCtx(player))         (exactly once per load)
     1. Rules.migrate(profile, now, ctx)              fields, step map, visit wishes
     2. lastSeen = profile.lastSeen
     3. Rules.catchUp(profile, now, ctx + {online = false})
          a. Economy.accrue(profile, now, online=false)   offline: >= 60 s away pays 25% for at most 4 h;
                                                          shorter blips pay the online rate; old saves earn 0
                                                          (incomeAt = now from migrate)
          b. tutorial advance from real state (earn_coins can complete here)
          c. wish refills (tutorial done only)
     4. Rules.awaySummary(profile, lastSeen, now, events) -> {eggsReady, newWishes, coins, seconds}
  -> returns (events, away); Profiles keeps `away` (+ id) for the session
```

Online: `Game` calls `Rules.catchUp(profile, now, makeCtx(player))` before every action and on its tick (online rate;
`ctx.online` is nil). Inside `Rules.apply`, `Place`, `Move` and `Store` accrue again at commit time (after validation,
before the layout changes; a refused action changes nothing). `Hatch`, `LoadCradle`, `BlueprintPick` do not change the
placed layout and do not accrue.

## 5. For E4 (client), E5 (Game / world), E6 (QA)

### Actions

- Added `BuyEgg{family, price, nonce?}`. Success: `result = {eggUid, eggType, family, price, coins, events}`,
  `grant = true` (Game saves). Errors, in this order: `bad_family`, `not_in_stock`, `limit_reached`, `shelf_full`,
  `not_enough_coins` (from `Shop.canBuy`), then `price_changed` with `result = {price = <current>, family}` and nothing
  charged (also when `price` is missing or not a number).
- `ClaimWish` now returns `result = {coinsAdded, coins, kind, events}` (no `eggUid`/`eggType`), `grant = true`.
  `shelf_full` is no longer a ClaimWish error. Wallet cap respected; `lifetimeCoins` counts what went in.
- Removed `VisitWave` (now `bad_action`), the `visit` wish kind (generation), `Rules.MAYOR`. `"mayor"` is `bad_target`
  for `Visit` and `React`.
- `Visit{target}` accepts `"home"`, another player in this server (as before) and the places in `Rules.PLACES`:
  `"shop"` (egg shop plaza) and `"plaza"` (leaderboard plaza). Validation only; Game moves the character.
- `Rules.ACTIONS` (still 12): Hatch, LoadCradle, Place, Move, Store, ClaimWish, BlueprintPick, React, BuyEgg, Visit,
  SetSetting, TutorialAck.

### PublicState additions (everything old is still there; `joy.total` and `mapleLane.joy` come from `Rules.cityScore`)

- `coins`, `lifetimeCoins`
- `income = {perMinute, perItem = {[itemIndex] = coins/min}}` (Economy; indices match `items`)
- `shop = Shop.view(profile, now, Tuning)` = `{window, endsAt, offers = {{family, egg, price, stock, bought, left, inStock, state}}}`
- per wish `reward = {coins = n}` (**was an egg-type string**: E4 must read `reward.coins`); old `visit` wishes show 0
- `away` gains `coins` (earned while away)

### E5: what Game must do

1. `Profiles` already calls `Rules.onLoad` (done here). Do not call `catchUp` with `online = false` anywhere else.
2. Keep calling `Rules.catchUp(profile, ctx.now, ctx)` before every action and on the 5 s tick. The returned events now
   include `{kind = "income", earned, seconds, online}` whenever coins were earned, so the existing "push when
   `#events > 0`" tick will push about every 5 s while the city earns (that is the coin visual tick).
3. BuyEgg replay: keep `local buyMemory = Rules.newNonceMemory(10)`. In `handle`, for `action == "BuyEgg"` with a
   string `payload.nonce`: `local first = buyMemory.get(player, payload.nonce)`; if present, return it with
   `repeat = true` (charge nothing, do not call apply); otherwise apply and `buyMemory.put(player, payload.nonce, reply)`.
   `buyMemory.forget(player)` on leave. (Rules cannot do this inside `apply`: a remembered reply is not profile data.)
4. Remove every `Rules.MAYOR` use (`deliverReaction`, Visit branch, `renderMayor`); handle `Visit` results `"shop"` and
   `"plaza"`. The leaderboard reads `Rules.cityScore(profile)` and `profile.lifetimeCoins`.
5. `Game.debug.grant` can now pass `coins = n` (Studio QA). `Game.debug.loadFixture` should call
   `build(Clock.now() - Fixtures.SAVED_AGO, Shop.windowIndex(Clock.now(), Tuning))` so `rich_shop` lands inside the
   current shop window (other builders ignore the 2nd argument).
6. `Rules.init(Shared)` asserts `Shared.Tuning`, `Shared.Economy`, `Shared.Shop`.

### E6: fixtures (`src/server/Fixtures.luau`, `Fixtures.EXPECT`)

Old saves (unchanged tables): `mid_tutorial` (old `wish_flowerbed`), `post_tutorial`, `maple_lane`, `eggs_and_wishes`,
`early_v1`. New: `tut_load_bakery_egg`, `tut_hatch_bakery`, `tut_place_bakery` (the other removed steps, two of them
holding an unhatched `starter_market`), `fresh_economy`, `rich_shop` (shop history inside the load window).
`EXPECT` now lists the mapped step and the egg count after load (`eggs` = shelf + cradle eggs; never more than saved).

## 6. RulesSpec / SharedSpec changes

Kept every still-valid check (sections 2-4, 6-11, 13, 16, 17 unchanged in meaning; most now start from `baseCity()`,
the old post-tutorial city as a current-schema profile, plus a Fruit Stand in storage so wishes stay doable).
New: 18 starters never re-issued, 19 every fixture migrates (eggs/buildings/stamps/goals intact, idempotent,
cityScore = old Joy total, two loads add no egg), 20 old step mapping played through, 21 income (catchUp, accrue before
Place/Move/Store, no double income from rearranging, offline rate/cap/blip, idempotent), 22 BuyEgg (happy path, each
error, price_changed, exact coins, allowance per window across reload, price steps and cap), 23 nonce memory,
24 rich save inside/after a window. Section 1 now walks the new tutorial with the starters apart.

Deleted checks (rule intentionally removed): the old tutorial's flowerbed / starter_market steps (tutorial wish alone on
the board, claim before flowerbed, flowerbed satisfies, claim pays starter_market, load bakery 60 s, bakery hatch 59 s,
hatch/place bakery -> done); `claim: pays one family egg`, `claim: shelf full`; the visit-wish/VisitWave checks
(claim before/after waving, wave at mayor / player / unknown, mayor wave satisfies, -1 wave); the Mayor marker checks
(`visit: mayor ok`, marker is a string / not a Local Server id / case-exact, `react: mayor plot ok`, mayor still ok with
Local Server players); `state wish: reward is the slot family egg`; `save (b) +8 h: wishes refilled to cap` (the board
no longer fills with undoable wishes); `save (a/b/c/d): loaded profile deep-equal to the save` became "equal except the
economy fields (and the mapped step / replaced visit wishes)". SharedSpec: `wishes all four kinds generated` and
`wishes empty plot gives only visit/decor` became "neighbor/joy only, never decor/visit" and "empty plot gives no wish".

## 7. Unverified

- Nothing was run: no Luau runner locally, no Studio. Files were re-read and passed a crude block/bracket balance
  check only. Test counts are estimates (RulesSpec roughly 560-620 checks, SharedSpec about 184).
- Exact-coin expectations (3 coins at the oak, 85 s to 30, 54 / 126 / 1440 coins) assume E1's `Economy.accrue` as
  written today (milli-coin rates, `incomeRemainder`, EPS snap).
- `Wishes.generate` can now return nil (nothing doable); every Rules caller handles it, the client never calls it.
- Price cap: `Shop.price("Green", 15)` is 85 (84 rounded to the nearest 5), slightly above "never exceeds 2.8x base"
  in the contract; RulesSpec allows half a rounding step.
