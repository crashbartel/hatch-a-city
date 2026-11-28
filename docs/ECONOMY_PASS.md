# Economy, egg shop, compact prompts and east plaza: shared contract (owner: Fable)

New loop: hatch two starter eggs → place buildings → earn coins → buy eggs at the shop → grow the city.
Kept: City Charm (internal `joy`), Neighbor Likes, the six-plot layout, offline egg growth, Blueprint stamps, Maple Lane (20 Charm +
three families → 3rd cradle), hatch showpiece, chat-free play. Earned coins only: no Robux shop, no paid coins, refreshes or luck.
No publishing, uploads or spending. Vault read-only. One Studio writer at a time (assigned by Fable); until then files only.

## Tuning (single table: `src/shared/Tuning.luau`, owned by Fable; workers read it, never hard-code these numbers)

```lua
return {
  -- income
  INCOME_PER_MIN = { Common = 10, Uncommon = 16, Rare = 30 },   -- coins per minute per PLACED building (stored buildings earn 0)
  INCOME_STAR_BONUS = 0.20,          -- +20% per star on that building (0..3 stars) → Neighbor Likes pays
  INCOME_TICK_SECONDS = 5,           -- online accrual/visual tick
  OFFLINE_INCOME_RATE = 0.25,        -- offline coins accrue at 25% of the online rate ...
  OFFLINE_INCOME_CAP_SECONDS = 4 * 3600,  -- ... for at most 4 hours; absences under 60 s pay at the online rate (reconnect blips)
  WALLET_CAP = 999999,
  -- shop
  SHOP_WINDOW_SECONDS = 300,         -- stock rotates every 5 minutes, same window index everywhere: floor(now / 300)
  SHOP = {                           -- family → base price, chance to be in a window, quantity range (= personal limit that window)
    Green = { egg = "sprout", base = 30,  chance = 1.00, qty = {2, 3} },   -- always in stock: the affordable egg
    Home  = { egg = "cozy",   base = 90,  chance = 0.70, qty = {1, 2} },
    Shop  = { egg = "market", base = 180, chance = 0.40, qty = {1, 1} },
  },
  PRICE_STEP = 0.12,                 -- each earlier purchase of that family adds 12% of base ...
  PRICE_STEPS_MAX = 15,              -- ... for at most 15 steps (price never exceeds 2.8x base); prices round to the nearest 5
  -- wishes (optional city goals; never pay eggs)
  WISH_COIN_REWARD = { neighbor = 20, decor = 15, joy = 40 },
}
```

Pacing targets (to be simulated and reported, not assumed): two starters placed apart earn 20/min, adjacent 24/min →
first Sprout (30) in 75-90 s; first three purchases within roughly 8 minutes of active play without perfect placement,
lucky hatches or a rare restock (Sprout is always stocked). If the simulation disagrees, propose numbers; do not change the table yourself.

## Profile additions (schema stays v1; `Rules.migrate` fills missing fields; nothing existing is renamed or removed)

```lua
coins = 0,                       -- wallet
lifetimeCoins = 0,               -- only ever increases; leaderboards read this
incomeAt = <now>,                -- server time the wallet was last brought up to date
starterGranted = true,           -- the two free starter eggs were issued for this save (never issued again)
shop = { window = 0, bought = { Green = 0, Home = 0, Shop = 0 },      -- purchases inside the current window (allowance)
         count  = { Green = 0, Home = 0, Shop = 0 } },                -- lifetime purchases per family (price steps)
```

Migration of existing saves: `starterGranted = true` (they already had theirs; NEVER re-issue), `coins = 0`, `lifetimeCoins = 0`,
`incomeAt = now` at first load (no back-pay), `shop` zeroed. Existing eggs (shelf, cradles, including an unhatched
`starter_market`), buildings, stamps, goals and wishes are kept; `visit` wishes are replaced by a fresh non-visit wish.
A brand-new profile gets exactly two eggs: `starter_cozy` ready in cradle 1 and `starter_sprout` (25 s) in cradle 2. No other code
path grants an egg for free: the tutorial Market egg and wish egg payouts are removed. `starter_market` stays a valid egg type
(old saves) but is never granted again.

## Pure modules and their interfaces

- `src/shared/Economy.luau` (E1), no services:
  `Economy.ratePerMinute(items, Buildings, Joy, Tuning): number` (sum over placed items of base × (1 + bonus × stars));
  `Economy.perItem(items, ...): {[index]: number}` (for coin pops);
  `Economy.accrue(profile, now, online: boolean, Shared): {earned: number, seconds: number}` (brings `coins`/`lifetimeCoins`/`incomeAt`
  up to date using the layout as it is now; fractional remainder carried in `incomeAt` so nothing is lost or double-counted;
  wallet cap; offline rule) — idempotent for the same `now`; never negative; safe if `incomeAt > now` (clock skew → earns 0, resets).
- `src/shared/Shop.luau` (E2), no services:
  `Shop.windowIndex(now, Tuning)`, `Shop.windowEndsAt(now, Tuning)`,
  `Shop.lineup(windowIndex, Tuning): {[family]: {egg, qty}}` (deterministic from the index with an integer hash; Green always
  present; absent families simply missing; independent of hatch odds and of `ctx.rand`),
  `Shop.price(family, lifetimeCount, Tuning): number`,
  `Shop.view(profile, now, Tuning): {window, endsAt, offers = {{family, egg, price, stock, bought, left, inStock}}}` (all three
  families always listed so "sold out"/"not this time" can be shown),
  `Shop.canBuy(profile, family, now, shelfCount, Tuning, Config): (boolean, err?)` with errors `not_in_stock`, `limit_reached`,
  `not_enough_coins`, `shelf_full`, `bad_family`,
  `Shop.applyPurchase(profile, family, now, Tuning): price` (rolls the allowance over when `profile.shop.window ~= current`).
- `Rules` (E3 integrates): `catchUp` calls `Economy.accrue` (online flag from ctx) before anything else; every placement change
  accrues first (so income always uses the layout that was actually standing); new action `BuyEgg{family, price}` → validates with
  `Shop.canBuy`, checks the client-shown `price` equals the server price (else `price_changed`, nothing charged), charges, pushes
  exactly one egg `{eggUid, eggType}` onto the shelf, returns `{eggUid, eggType, family, price, coins}` and `grant = true`;
  `ClaimWish` pays `WISH_COIN_REWARD[kind]` coins (counts toward lifetime) instead of an egg; `VisitWave` and the `visit` wish kind
  and `Rules.MAYOR` are removed; `React` to real players stays. PublicState adds `coins`, `lifetimeCoins`, `income = {perMinute,
  perItem = {[index]: number}}`, `shop = Shop.view(...)`, and per-wish `reward = {coins = n}`.
  Tutorial steps become: `hatch_cottage`, `place_cottage`, `hatch_tree`, `place_tree`, `earn_coins` (wallet reaches the Sprout
  price), `buy_egg` (first BuyEgg), `warm_egg` (LoadCradle), `done`. Old saves mid-tutorial map to the nearest new step; saves
  already `done` stay done.
- Idempotency: a repeated `BuyEgg` is a new purchase by design, so double clicks are stopped by (a) the per-player request gate,
  (b) the client disabling the button until the reply, and (c) an optional `payload.nonce` (client-generated id): the server keeps
  the last 10 nonces in memory per player and answers a repeated nonce with the first result and `repeat = true`, charging nothing.
- `src/server/Leaderboard.luau` (E5): every 5 s writes `ReplicatedStorage.HAC.Leaderboard` (Folder) children per player
  (attributes `UserId`, `DisplayName`, `Charm`, `LifetimeCoins`, `PlotNumber`); removed on leave. Current server only.

## Client / world interfaces

- Coins HUD chip next to the City Charm meter (icon + number + "+n/min"), coin pops over earning buildings on each tick
  (capped, one focal number per building, none under reduced motion; the wallet number still updates).
- Shop: the storefront at the west end opens (shutter up, counter, three egg pedestals showing this window's eggs, "sold out" /
  "not today" states visible in the world too). Walking up shows ONE compact prompt "Shop"; it opens the shop panel (UI pack):
  three offer rows (egg art/icon, family word, exact price, "n left" / "Sold out" / "Not today", Buy button), wallet, refresh
  countdown. Buy is disabled when it would fail, with the reason in words. A HUD "Shop" entry in the Visit list teleports to the
  shop plaza (buying only happens at the shop). No purchase prompt ever opens by itself.
- Compact world prompts (cradles, shop, boards): visible only within `PROMPT_RANGE = 16` studs, fade by 20; only the nearest
  interactable shows its action button (others show a small status chip or nothing); on-screen size clamped (max ~120 x 52 px
  at 844x390 for the button, tap target >= 48 px, never covering the egg: anchored above it); hidden while placing/in dialogs.
- East end: Mayor plot removed; `Workspace.HAC_World.Plaza` (leaderboard plaza: two boards "City Charm" and "Coins Earned",
  benches/planters, front path from the east landing). Boards list up to 6 players (rank, display name, value), highlight the
  local player, and show an empty-state line when alone ("Just you so far"). Visit list: other players as "Plot n · Name", the
  Shop and Plaza as places, and a useful empty state when nobody else is here ("No neighbours yet. They appear here when they join.").

## File ownership

| Worker | Owns |
|---|---|
| E1 Economy | `src/shared/Economy.luau`, `src/tests/EconomySpec.luau`, `tools/economy_sim.py`, `docs/ECONOMY_SIM.md` |
| E2 Egg shop | `src/shared/Shop.luau`, `src/tests/ShopSpec.luau`, `tools/shop_sim.py`, `docs/SHOP_NOTES.md` |
| E3 Onboarding and saves | `src/server/Rules.luau`, `src/server/Profiles.luau`, `src/server/Fixtures.luau`, `src/shared/Wishes.luau`, `src/shared/Config.luau`, `src/tests/RulesSpec.luau`, `src/tests/SharedSpec.luau`, `docs/SAVES_MIGRATION.md` |
| E4 UI | `src/client/Hud.luau`, `src/client/UI.luau`, `src/client/State.luau`, `src/client/Placement.luau`, `src/client/HACClient.client.luau`, new `src/client/Prompts.luau`, new `src/client/ShopPanel.luau`, `tools/icons.txt`, `docs/UI_ECONOMY.md` |
| E5 World and social | `studio/BuildWorld.luau`, `studio/BuildStreet.luau`, `src/server/PlotService.luau`, `src/server/Game.luau`, `src/server/Main.server.luau`, new `src/server/Leaderboard.luau`, `src/client/World.luau`, new `src/client/Boards.luau`, `docs/WORLD_SOCIAL.md` |
| E6 QA | `studio/QA_Economy.luau`, `tools/qa_economy.py`, `studio/RunTests.luau`, `docs/QA_ECONOMY.md`, `evidence/<date>/economy/**` |
| Fable | `src/shared/Tuning.luau`, this contract, integration, review |

## Notes added at kickoff (Fable)

- The NEXT milestone replaces City Charm with City Level. Keep every read of the city score behind ONE function,
  `Rules.cityScore(profile): number` (today it returns `Joy.compute(items).total`), used by PublicState, the leaderboard and the HUD
  meter, so the swap is one change. Do not spread `joy.total` reads into new code.
- The next milestone also removes free decorations and the bottom tray. Do NOT build new tutorial steps or wishes that depend on decor
  in this pass: the `decor` wish kind stays only for old saves; new wishes generated in this pass are `neighbor` and `joy` only,
  and the tutorial has no flowerbed step (see the tutorial step list above).
- Carried-forward map defects for E5: D4 the "Your plot" tag is hidden under the coach chip when seen from across the street
  (layer order); D5 entrance post numbers are too small / edge-on from the street (make the number board larger and readable from
  both street directions without hiding Cradle 3 on join); D6 two tree trunks stand on the sidewalk centre line at the street ends.
- Two real clients ARE possible in this Studio: from Edit mode, `game:GetService("StudioTestService"):ExecuteMultiplayerTestAsync(2, {...})`
  opens a server and two clients (UserIds -1 and -2) that the MCP tools can drive; the call itself never returns, and the test is
  ended with `StudioTestService:EndTest` from the test server. The test windows' 3D view captures black, so read values instead.
  Details: docs/QA_NEIGHBORHOOD_RESULTS.md.
- `src/shared/Tuning.luau` exists now (Fable). `studio/RunTests.luau` must also run `EconomySpec` and `ShopSpec` (E6).
- Price cap ruling (Fable): the cap is "base x 2.8 before rounding". After rounding to the nearest 5 the top prices are
  Green 85, Home 250, Shop 505 (2.83x / 2.78x / 2.81x). That is accepted; do not round the cap down.
- Economy rulings (Fable, after E1's simulation): (1) profile gains `incomeRemainder = 0` (E1's fractional carry; `incomeAt` is
  always set to `now`); load-time accrue uses `online = false`; accrue with `online = true` on leave before the save and before
  every Place/Move/Store. (2) Pacing targets hold with the table as written (first Sprout ~65-78 s after the second starter is
  placed; third purchase within 8 minutes in every simulated run). (3) Known and accepted for THIS pass: coins stop being the
  constraint after ~10 minutes (cradle time is). No income-scaled price floor now; the next milestone adds the growing coin sinks
  (plot expansion, themed eggs). Do not add other sinks in this pass.
