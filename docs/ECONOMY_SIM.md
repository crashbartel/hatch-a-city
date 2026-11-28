# Hatch a City: coin economy (SIMULATION)

Owner: E1. Files: `src/shared/Economy.luau`, `src/tests/EconomySpec.luau`, `tools/economy_sim.py`, this page.
Every number in this page comes from **`tools/economy_sim.py`** (Python 3 stdlib, deterministic, seed 20261112). It is
**simulation output, not measured play data**. The sim reads the live values from `src/shared/Tuning.luau`, `Config.luau`,
`Buildings.luau` and `Eggs.luau` with regexes, so it cannot quietly drift from the tables.

Run: `python tools/economy_sim.py` (about 1 minute) · `python tools/economy_sim.py --check` (mirror of every number in
EconomySpec) · options `--salts --windows --phase-step --long-runs --load-delay --seed --no-variants`.

## Economy.luau design (for E3 and E4)

- `ratePerMinute(items, Buildings, Joy, Tuning)`: sum over `profile.plot.items` of `INCOME_PER_MIN[rarity] × (1 + 0.20 × stars)`,
  stars from `Joy.compute` (0..3). Computed in **whole milli-coins per minute** (`math.round`), so 10 × 1.6 is exactly 16 and
  sums never drift. Non-building ids earn 0; stored buildings (`profile.storage`) and decor (`profile.plot.decor`) are never read.
  A rarity Tuning does not know (a future tier) earns the **highest** known rate (30 today) instead of erroring.
- `perItem(items, ...)`: per-minute figure per item index (0 for non-buildings); sums to `ratePerMinute`.
- `accrue(profile, now, online, Shared)` → `{earned, seconds, offline, capped}`. Uses the layout as it is at the call, so
  **callers accrue BEFORE changing the layout** (Place / Move / Store / Hatch-place).
- `timeToAfford(profile, price, Shared)`: seconds at the current online rate, counted from `incomeAt` (call after accrue);
  counts the carried fraction; `0` when affordable; `math.huge` when the rate is 0 or the price is above `WALLET_CAP`.

**Remainder carry: explicit field, not `incomeAt`.** The fraction of a coin not yet paid lives in a new profile field
**`incomeRemainder`** (number in [0, 1), coins); `incomeAt` is always set to `now`. Reason: a remainder carried as unpaid
*time* in `incomeAt` is re-priced at whatever the next layout earns (a Rare placed in between pays the old fraction at the
new rate) and is lost when the rate drops to 0 (everything stored). The explicit field is exact whatever happens between
calls. This deviates from the contract wording ("carried in `incomeAt`") on purpose.
**E3: add `incomeRemainder = 0` to `Rules.newProfile` and `Rules.migrate`.** If it is missing, `accrue` reads it as 0 and
writes it, so nothing breaks before the migration lands.

Other rules, all covered by EconomySpec:
- Idempotent: a second `accrue` with the same `now` earns 0. Never negative; a missing, NaN, negative or fractional
  wallet is normalised (floored, min 0).
- Clock skew: `incomeAt > now` (or missing) earns 0 and sets `incomeAt = now`; counting restarts from there.
- Offline (`online == false`): a gap of `OFFLINE_GRACE_SECONDS` (60) or more pays `rate × 0.25` for at most 4 h; a shorter
  gap pays the online rate. **Online accrual has no cap**, so E3 must pass `online = false` for the load-time catchUp
  (and should accrue with `online = true` when the player leaves, before the save, so the session's last seconds are
  paid at the online rate).
- Wallet cap 999999: coins above the cap are dropped, and so is the remainder; `lifetimeCoins` grows only by what was
  actually added to the wallet (so the "Coins Earned" board stops while a wallet is full; documented choice).

Mirror check (`python tools/economy_sim.py --check`, real output; the Luau spec asserts these numbers):

```
apart 20.0 [10.0, 10.0]
adjacent 24.0 [12.0, 12.0]
three-star 52.0 [16.0, 12.0, 12.0, 12.0] [3, 1, 1, 1]
four oaks (cap 3) 64.0 [16.0, 12.0, 12.0, 12.0, 12.0]
mixed 83.2 [42.0, 19.2, 12.0, 10.0] [2, 1, 1, 0]
lone lily / clocktower / decor 16.0 30.0 0.0
future rarity fallback 30.0 42.0
ticks apart: first12=[1, 2, 2, 1, 2, 2, 1, 2, 2, 1, 2, 2] sum12=20 blocks={20} after1000=1666 rem=0.666667 one-shot=1666
ticks adj: first12=[2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2] sum12=24 blocks={24} after1000=2000 rem=0.000000 one-shot=2000
ticks three: first12=[4, 4, 5, 4, 4, 5, 4, 4, 5, 4, 4, 5] sum12=52 blocks={52} after1000=4333 rem=0.333333 one-shot=4333
ticks mixed: first12=[6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7] sum12=83 blocks={83, 84} after1000=6933 rem=0.333333 one-shot=6933
offline     30 s: earned 10 offline=False rem=0.0000
offline     59 s: earned 19 offline=False rem=0.6667
offline     60 s: earned 5 offline=True rem=0.0000
offline    600 s: earned 50 offline=True rem=0.0000
offline  14400 s: earned 1200 offline=True rem=0.0000
offline 259200 s: earned 1200 offline=True rem=0.0000
online 600 s: 200
cap: first {'earned': 9.0, 'seconds': 60, 'offline': False, 'capped': True} 999999 9 second {'earned': 0, 'seconds': 60, 'offline': False, 'capped': True}
idempotent: 20 0 20
skew: {'earned': 0, 'seconds': 0, 'offline': False, 'capped': False} 1000 then 20
empty 600 s: 0 1600
then a cottage 60 s: 10
layout change: 20 then 24
remainder survives: 1 (rem 0.6667), stored 0 (rem 0.6667), adjacent 2 (rem 0.6667) total 3
timeToAfford 30: apart 90.0 adj 75.0; coins 10 rem 0.5 apart 58.5
shop prices: {'Green': [30, 35, 35, 40, 45, 50, 50, 55, 60, 60, 65, 70, 75, 75, 80, 85, 85], 'Home': [90, 100, 110, 120, 135, 145, 155, 165, 175, 185, 200, 210, 220, 230, 240, 250, 250], 'Shop': [180, 200, 225, 245, 265, 290, 310, 330, 355, 375, 395, 420, 440, 460, 480, 505, 505]}
```

(The "mixed" layout: Clocktower Manor (3,3) + Lily Pond (4,3) + Corner Bakery (3,4) + Fruit Stand (5,5). The cap case starts
at 999990 coins, so 9 of the 20 due fit.)

## What the sim models

- Contract rules: Tuning income, stars, offline rule, wallet cap (via the Economy mirror); shop windows of 300 s, Green
  always stocked with 2-3, Home 70 % with 1-2, Shop 40 % with 1; the quantity is the personal limit for that window; price
  `base × (1 + 0.12 × min(count, 15))` rounded to the nearest 5; `shelf_full` at 6. The lineup hash is **our own**
  (murmur3 finaliser over window index and a salt): it reproduces the chances, not E2's exact windows.
- Eggs: real weights and hatch times from `Eggs.luau` (sprout 300 s, cozy 900 s, market 1800 s; the first random egg
  of each family 60 s, consumed at load). Cradles 2; Maple Lane (Charm >= 20 and all three families placed) gives the 3rd.
  Stars computed on the real 8x8 grid with the real like rules. A hatched building with no free cell waits in storage
  (earns 0).
- Not modelled: wish coin rewards (so real players earn slightly more), moving buildings after placement, decor.

Assumptions (not in the contract): the tutorial places the cottage at 0:15 and the tree at 0:40 after join (the cottage
earns alone for 25 s, about 4 coins); a bought egg can be loaded 10 s after purchase (walk back to the cradle); hatch taps
take no time; players stay online for the whole run.

Players:
- **careless**: starters apart at (1,1) and (6,6); every later building on a random free cell; buys the first affordable
  offer in panel order (Sprout, Cozy, Market) whenever the shelf has room (hoards up to 6).
- **sensible**: starters side by side; each building on the first free cell touching a building it likes or that likes it;
  buys Sprout first, Cozy then Market only when Sprouts are sold out; keeps at most 2 eggs waiting.
- **optimiser**: starters side by side; each building on the cell that maximises total income; keeps the queue at
  cradles + 1; buys a missing Home/Shop family once it has 6 buildings (for Maple Lane); loads the shortest egg first.
  In the first 10 minutes it behaves exactly like the sensible player.

## Results (SIMULATION, real output of `python tools/economy_sim.py`)

```
## 1. Time to the first three purchases (SIMULATION)
Join times: 5 shop salts x 40 windows x phases 0..290 step 10 s; one hatch seed per run.
Times are m:ss after JOIN (tutorial: cottage placed at 0:15, tree at 0:40) and, in brackets, after the
second starter is placed. load delay (walk back to the cradle) 10 s.

| player | n | 1st median / worst | 2nd median / worst | 3rd median / worst | within 8 min | 1st buy family mix |
|---|---|---|---|---|---|---|
| careless | 6000 | 1:58 / 1:58 (1:18 / 1:18) | 3:31 / 3:31 (2:51 / 2:51) | 4:41 / 6:50 (4:01 / 6:10) | 100.0% | GGG 95%, GGH 5% |
| sensible | 6000 | 1:45 / 1:45 (1:05 / 1:05) | 3:06 / 3:06 (2:26 / 2:26) | 4:02 / 6:40 (3:22 / 6:00) | 100.0% | GGG 88%, GGH 12%, GGS 0% |
| optimiser | 6000 | 1:45 / 1:45 (1:05 / 1:05) | 3:06 / 3:06 (2:26 / 2:26) | 4:02 / 6:40 (3:22 / 6:00) | 100.0% | GGG 88%, GGH 12%, GGS 0% |

(family mix: first letters of the first three purchases, G = Sprout, H = Cozy, S = Market)

## 2. Income, egg throughput and the binding constraint (SIMULATION, 300 runs per player type)

Medians. Income = coins per minute of the layout at that moment; the 0-30 min column is the time-weighted mean.

| player | income 10 min | income 30 min (mean 0-30) | income 2 h | income 5 h | wallet 30 min / 2 h / 5 h | buildings placed 2 h / 5 h | Maple Lane (3rd cradle) | plot full (64) |
|---|---|---|---|---|---|---|---|---|
| careless | 56/min | 165/min (85) | 711/min | 1047/min | 1317 / 34122 / 207005 | 45 / 64 | 88:38 (59% of runs) | 164:38 (100% of runs) |
| sensible | 74/min | 202/min (107) | 779/min | 1019/min | 2428 / 43092 / 216123 | 48 / 64 | 39:14 (15% of runs) | 159:25 (100% of runs) |
| optimiser | 78/min | 217/min (112) | 925/min | 1061/min | 2470 / 49675 / 229645 | 56 / 64 | 35:01 (97% of runs) | 139:15 (100% of runs) |

Eggs per hour (medians). coin-limited = income x 60 / next Sprout price; cradle-limited = cradles x 3600 / 300 s
(all-Sprout best case); allowance = Green 2.5 avg per 5-min window = 30/h. actual = purchases in the next hour.

| player | at | income/min | next Sprout | coin-limited | cradle-limited | actual next hour | binding |
|---|---|---|---|---|---|---|---|
| careless | 10 min | 56 | 50 | 67 | 24 | 24 | cradles |
| careless | 30 min | 165 | 80 | 124 | 24 | 20 | cradles |
| careless | 2 h | 711 | 85 | 502 | 36 | 27 | cradles |
| careless | 5 h | 1047 | 85 | 739 | 36 | 27 | cradles |
| sensible | 10 min | 74 | 50 | 89 | 24 | 24 | cradles |
| sensible | 30 min | 202 | 75 | 161 | 24 | 24 | cradles |
| sensible | 2 h | 779 | 85 | 550 | 24 | 24 | cradles |
| sensible | 5 h | 1019 | 85 | 719 | 24 | 24 | cradles |
| optimiser | 10 min | 78 | 50 | 94 | 24 | 27 | cradles |
| optimiser | 30 min | 217 | 75 | 174 | 24 | 28 | cradles |
| optimiser | 2 h | 925 | 85 | 653 | 36 | 29 | cradles |
| optimiser | 5 h | 1061 | 85 | 749 | 36 | 29 | cradles |

## 3. Price cap (2.8x) and offline income (SIMULATION)

Capped prices (count >= 15): Sprout 85, Cozy 250, Market 505.
Sprout price ladder: 30, 35, 35, 40, 45, 50, 50, 55, 60, 60, 65, 70, 75, 75, 80, 85, 85
- careless: Sprout reaches the cap at 36:18 (median, 100% of runs within 5 h). At the 2 h income (711/min) a capped Sprout takes 7 s, Cozy 21 s, Market 43 s to earn; at 5 h (1047/min): 5 s / 14 s / 29 s.
- sensible: Sprout reaches the cap at 39:15 (median, 100% of runs within 5 h). At the 2 h income (779/min) a capped Sprout takes 7 s, Cozy 19 s, Market 39 s to earn; at 5 h (1019/min): 5 s / 15 s / 30 s.
- optimiser: Sprout reaches the cap at 35:12 (median, 100% of runs within 5 h). At the 2 h income (925/min) a capped Sprout takes 6 s, Cozy 16 s, Market 33 s to earn; at 5 h (1061/min): 5 s / 14 s / 29 s.

8 h away, starting from the 2 h state (online=false: 25% of the rate, capped at 4 h):
- careless: earns 42684 coins offline (= 60 min of online play; online for 8 h would be 341472), about 502.2 Sprouts at the current price 85; the window allowance lets the player buy 2-3 Sprouts on return.
- sensible: earns 46740 coins offline (= 60 min of online play; online for 8 h would be 373920), about 549.9 Sprouts at the current price 85; the window allowance lets the player buy 2-3 Sprouts on return.
- optimiser: earns 55512 coins offline (= 60 min of online play; online for 8 h would be 444096), about 653.1 Sprouts at the current price 85; the window allowance lets the player buy 2-3 Sprouts on return.

## 4. What-if price ladders (SIMULATION; Tuning.luau unchanged)

PRICE_STEP / PRICE_STEPS_MAX overridden in the sim only. 3rd purchase: careless and sensible, 2 salts x 10 windows x
phases step 20 s (300 joins each). Later columns: sensible player, 60 runs, medians.

| step / max | 3rd buy careless med / worst | 3rd buy sensible med / worst | Sprout price at 30 min / 2 h | time to afford next Sprout at 30 min / 2 h | wallet at 2 h | binding at 30 min / 2 h |
|---|---|---|---|---|---|---|
| 0.12 / 15 (cap 2.8x) | 4:41 / 6:40 | 4:02 / 6:40 | 80 / 85 | 0 s / 0 s | 45264 | cradles / cradles |
| 0.12 / 100 (cap 13.0x) | 4:41 / 6:40 | 4:02 / 6:40 | 80 / 210 | 0 s / 0 s | 43179 | cradles / cradles |
| 0.50 / 200 (cap 101.0x) | 5:51 / 6:40 | 4:57 / 6:40 | 240 / 780 | 0 s / 0 s | 28157 | cradles / cradles |
| 1.00 / 400 (cap 401.0x) | 7:21 / 7:21 | 6:08 / 6:40 | 390 / 1440 | 25 s / 0 s | 11607 | cradles / cradles |
| 0.12 / 15 (cap 2.8x) + income-scaled floor (Sprout 1.25 min of income) | 5:01 / 6:40 | 4:49 / 6:40 | 265 / 982 | 0 s / 0 s | 22624 | cradles / cradles |
| 0.12 / 15 (cap 2.8x) + income-scaled floor (Sprout 2.5 min of income) | 8:21 / 8:44 | 8:26 / 8:43 | 445 / 1872 | 74 s / 88 s | 775 | coins / coins |
| 0.12 / 15 (cap 2.8x) + income-scaled floor (Sprout 2.5 min of income, from the 4th purchase of a family) | 4:41 / 6:40 | 4:02 / 6:40 | 500 / 1960 | 44 s / 53 s | 1186 | coins / coins |

(time to afford = seconds of income still needed for the next Sprout at that moment; 0 s = already in the wallet)
```

Notes on reading the tables: the 1st and 2nd purchase show the same median and worst case because Sprouts are always in
stock with at least 2, so the window phase cannot delay them, and the worst hatch (a Common) is also the most frequent.
The 3rd purchase varies with the window: when the current window holds only 2 Sprouts the player waits for the rollover
(or buys a Cozy if one is in stock and affordable). "Sensible" reaches Maple Lane rarely (15 %) only because its simple
placement rule stacks Green next to Green (Green likes only Home); this is a model artefact, not a game finding.

## Verdict (SIMULATION)

**The contract's pacing targets hold.**
- First Sprout: 78 s after both starters are placed when they stand apart (target 75-90 s), 65 s when they are side by
  side (a little under the 75 s floor because the cottage earns about 4 coins alone during the tutorial). 1:58 / 1:45 after join.
- First three purchases: median 4:41 (careless) / 4:02 (sensible), worst 6:50 / 6:40 over 18,000 simulated joins at every
  window phase; 100 % within 8 minutes. The careless player needs no adjacency, no lucky hatch and no Cozy/Market restock
  (95 % of careless runs buy three Sprouts).
- The 2.8x cap keeps eggs affordable: yes, by a wide margin (see the problem below).

**But coins stop mattering after about 10 minutes.** From the 10-minute mark the binding constraint is cradle time,
not coins, for every player type: income reaches about 75/min at 10 min, 200/min at 30 min, 700-900/min at 2 h and plateaus
around 1,000-1,060/min when the 64-cell plot fills (2:20-2:45). Prices hit the 2.8x cap at about 35-39 minutes, after which
a Sprout costs 5-7 seconds of income. Wallets hold 34k-50k coins at 2 h and over 200k at 5 h with nothing to spend them on;
the only throttle is 2 cradles × 300 s = 24 Sprouts per hour (36 with Maple Lane) and the shop allowance. Offline income
(about 60 minutes of online income for 8 h away) adds to a pile that is already unspendable. Every building adds about
13-16 coins/min while eggs come at a fixed cradle pace, so income grows with every hatch while prices grow by at most 2.8x.

**Section 4 shows that no price ladder alone fixes this.** Even +100 % of base per purchase with no practical cap still
leaves 11.6k coins in the wallet at 2 h and cradles binding. Raising prices that way also pushes the 3rd purchase to 7:21.

## Proposal (NOT applied; Tuning.luau unchanged)

1. **No change is needed for the stated targets.** If the 75 s floor for adjacent starters matters, the cheapest fix is
   presentation (the HUD counts from when the tree is placed), not tuning.
2. **For the long-run surplus, the smallest change that works in the sim is an income-scaled price floor from the 4th
   purchase of a family**: `price = max(ladder price, minutes × current income per minute)` with Sprout 2.5 min, Cozy 7.5 min,
   Market 15 min (half the hatch time, so 2 cradles of Sprouts cost about what the city earns while they hatch). In the
   sim it leaves the first three purchases exactly as today (4:41 / 4:02 median, worst 6:40), and makes coins and cradles
   bind together at 30 min and 2 h (next Sprout 44-53 s of income away, wallet about 1.2k at 2 h instead of 45k).
   This is a **contract change, not a table change**: `Shop.price` would need the player's `ratePerMinute`, and the price
   would move whenever the layout changes (more `price_changed` replies; the panel must refresh after each placement).
   Applying the floor from the very first purchase breaks the 8-minute target (3rd buy at 8:21-8:44).
3. The alternative is a design answer rather than a price: give coins a second sink that scales with the city
   (for example buying the 3rd/4th cradle, or City Level upgrades in the next milestone). The sim does not model that.

## Not verified

- No Luau runner exists locally: `Economy.luau` and `EconomySpec.luau` were checked by reading and by the Python mirror
  (`--check`), plus a block/bracket balance script; they have not been run in Studio (E6's RunTests will).
- The shop lineup hash is ours, not E2's; window-level results can differ slightly once `Shop.luau` exists (the chances and
  quantities are the contract's). Rounding to the nearest 5 assumes halves round up (no price in the ladder lands on a half).
- Player behaviour, tutorial timings, the 10 s walk back to a cradle and the placement rules are assumptions. Wish coin
  rewards and moving buildings are not modelled.
