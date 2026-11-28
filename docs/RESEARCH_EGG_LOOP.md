# Research: egg loop maths and Steal An Egg comparison (assignment 1)

Owner: claude-opus-5-5, 2026-11-12. Files only. Vault read-only; web read-only (public pages and the public Roblox APIs, no sign-in).
Labels: **Vault** (LihFolk vault note), **Measured** (public Roblox API read today), **Press/Guide** (dated article),
**Computed** (my arithmetic, `scratchpad` Python, closed form or 20,000-run Monte Carlo), **Hypothesis** (mine, untested).

## Summary (6 lines)
1. Eight eggs are not visible in the world yet: `Boards.luau` puts eggs only on 3 classic pedestals, so themed eggs exist only in the panel (D1).
2. Bug risk: with `step = 2.5 x base, stepsMax = 72`, the Modern egg's 40th purchase and the Seaside egg's 16th cost more than `WALLET_CAP` (999,999), so they can never be bought (D2).
3. Stamps are our pity. Show them as "n more eggs to pick any Mythic", not only as a number. Duplicates then feel like progress (D3, D4).
4. Plan with the median and p90, never the mean. By luck alone a full 8-building themed set takes a median of 248 eggs (p90 598). A Celestial pick costs about 60 eggs.
5. Steal An Egg's excitement comes from physical risk: a guarded nest, a chase and theft. The cozy parts we can take are a visible egg in the world, a hatch you press yourself, a clear value signal and a collection index.
6. The vault teardown misses two things. The game was taken down on 2026-08-25 (it is live again today), and its treadmill has a built-in video feed. Neither should be copied.

## A. Applicable maths

| # | Formula (source) | What it tells us | Apply this pass |
|---|---|---|---|
| A1 | Waiting for a specific item at chance p: median `0.69/p`, p90 `2.30/p`, p99 `4.61/p` (Vault: Rarity Ladders §1) | The mean understates the tail: the p90 player waits 3.3x the median | Every egg row in `ECONOMY_8EGGS.md` should state the median and p90 eggs (and hours) for its top building. For the themed tables (35/11/3.5/0.5 % per building), a **specific** Rare takes a median of 1.6 eggs (p90 5.3), Legendary 5.9 (19.8), Mythic 19.5 (64.6) and Celestial 138 (459) (Computed) |
| A2 | Next unreached tier should have a median wait of 1-2 sessions (Vault: Rarity Ladders §3) | Too far and players stop hoping; too close and the ladder runs out | Hatch times and prices of eggs 5-8: work out how many sessions the first Mythic and Celestial take at the expected eggs per session |
| A3 | Coupon collector: `n·H(n)` draws for n equally likely items. With unequal weights the rarest item dominates. The last three items take about 2/3 of the effort (Vault: Rarity Ladders §6, Drop Tables §7) | Players feel completion far more slowly than they feel their first rare | Themed set of 8 by luck alone: median 248 eggs, p90 598, mean 302. Suburban 12 with **illustrative** weights 16/6.5/3/1 % per building: median 94 eggs, p90 231 (Computed; worker 3 sets the real weights). Collection rewards at 50/75/100 % instead of only at 100 % (D8) |
| A4 | Hard pity at K: expected `N·(1-(1-p)^K)`, worst case K (Vault: Rarity Ladders §1). A deterministic pick = pity on a **chosen** item (Vault: Drop Tables §9) | Stamps put a ceiling on the worst case and leave early luck alone | With +1 stamp for a new building and +2 for a duplicate (~1.9 per egg, THEMES_SIM), a pick costs about **Rare 5, Legendary 13, Mythic 30, Celestial 60 eggs**. All are below the p90 for that specific item, and the Celestial pick is below its median: the pick is the real floor. Show it in eggs (D3) |
| A6 | Stock: present with chance c per 5-min window. Windows in a row without that egg: P = `(1-c)^n`, p90 `ln 0.1 / ln(1-c)` (Computed from Probability §1) | How long "Not today" can last | p90 time until the egg is in stock: Garden ~7 min, Cottage ~10, Market ~13, Storybook ~17, Wild West ~19, Modern ~23, **Seaside ~32 min**. Expected offered per hour: Suburban 30, Seaside 3.6. Acceptable for a top egg, but the row must say when the next stock arrives (D7) |
| A7 | Price in minutes of current income; ratio between neighbouring eggs. A ladder must stay under the wallet cap (Vault: Pricing Curves §1-3, §8) | A price is only a decision at about 15-60 min of income | Start prices 30→25,000 have ratios 5, 2.7, 2.3, 2.2, 2.3, 2.2, 2.5. With step 2.5 x base: Storybook tops out at 362k and Wild West at 814.5k (OK), **Modern at 1.81M and Seaside at 4.53M (over 999,999)** (Computed, D2) |
| A8 | Land payback = `price / (new cells x income per cell per min)` (Vault: Pricing Curves §3) | A sink is only a decision when payback is longer than a few minutes but shorter than a session | New cells per level: +16, +16, +24, +30. At ~30-45 coins/min per cell, level 2 (2,500) pays back in about 4-5 min. That is a formality, not a decision. THEMES_PASS_RESULTS §G: players only buy land when the plot is full. With 8 eggs the plot fills sooner: worker 3 should re-check (D9) |
| A9 | Round to 3 significant digits **before** choosing the suffix (Vault: Big Numbers) | Readability for young players | Show prices of 10,000 and up as "25K" or "181K" |

## B. Loop comparison

| Step | Steal An Egg (observed) | Hatch a City today | Gap |
|---|---|---|---|
| See | Eggs sit in guarded nests across 9 biomes. Spawns reset every 5 min. The biome tells you the value (better biome = rarer egg, tougher guardian) (Guide: allthings.how, upd. 2026-08-16). Labels above eggs: **not verified** | Storefront pedestals for Green/Home/Shop only, plus the ShopPanel rows (price, next price, stock, odds, "working toward"). One shared 5-min window | **Themed eggs never appear in the world** (`Boards.renderPedestals` loops over the classic families). The value signal is a panel row, not the world |
| Acquire | Press E at the nest. A speed gate decides access. No coins (Guide) | One tap Buy with earned coins; allowance per window | Fine for cozy. Ours is a purchase decision, theirs a skill moment |
| Carry / own | Carried by hand, guardian chase, rivals can take it, banked in the pen (Guides 2026-08-16/29) | Inventory (cap 6), then "Warm" to a cradle | No physical egg. **Hypothesis:** a theft-free "carry home" would add presence. Later pass (E5) |
| Wait | Pen timer; "some rare eggs take hours"; growth 30x at night; the egg does not open itself (Guide 2026-08-29) | 300-2,700 s; visible stages Snug→Crack→Peek→Ready; ready pulse; warms offline; must press Hatch | Equivalent. Ours already has visible stages |
| Open | Return to the pen, press hatch (Guide) | Hatch at the cradle, 2.1-2.9 s, skippable, reduced-motion variant | Equivalent |
| Reveal | **Not documented publicly** (no source describes the animation or the rarity display) | Same anticipation for every rarity until the pop, then rarity-specific rise and the card | We cannot compare honestly. Our first 1.15 s are identical for every rarity by design (see E2) |
| Show off / after | Pet earns money per second (size × mutation); index with a reward per new pet; sell shop, trading, theft (Guides). Who sees pets: **not verified** | Placed on the public plot: coins/min, Likes, first-time City XP, signature moment for a first Mythic/Celestial seen nearby, boards, visits | **Observers see the pop with no building** (HATCH_SEQUENCE); no "New!" vs duplicate on the card; stamps not shown as progress |

Teardown claims checked:

| Claim (vault, 2026-10-29) | Today | Source (read 2026-11-12) |
|---|---|---|
| Created 2026-07-25, Simulation/Tycoon, 7-player servers | Confirmed (created 2026-07-25T07:50Z; Simulation / Tycoon; maxPlayers 7) | games.roblox.com/v1/games?universeIds=10563114921 |
| 950,103 playing | Now **642,502** playing; visits **11,064,035,657**; favourites **9,749,155**; updated 2026-11-12 | same |
| Votes about 91.6 % positive | **4,155,371 up / 391,354 down = 91.4 %** | games.roblox.com/v1/games/votes?universeIds=10563114921 |
| Passes X2 MONEY 399, X2 GROWTH SPEED 467 | Confirmed: "X2 MONEY!" 399 and "X2 GROWTH SPEED!" 467, both for sale | apis.roblox.com/game-passes/v1/universes/10563114921/game-passes |
| Store verb order (steal, hatch, earn, upgrade, train, steal from players, rarer variants) | Matches today's description (summarised, not quoted) | games API description |
| Operator = Misfits Gaming | **Not verified**: the API lists the creator as a Group named "and Collect Rare Pets" | games API |
| Peak CCU 14.3M (2026-09-19), 6B visits in Q3, 16-min sessions, 78 pets | **Not verified** (trackers not opened; 78 pets is guide-only) | - |
| Not in the teardown | Removed from Roblox on 2026-08-25 after reaching #1 (reason not given; the developers said it would return); live again now. The treadmill has a built-in short-video feed | egamers.io/?p=104183 (2026-08-25); dexerto.com/...3401534 (2026-08-24); massivelyop.com 2026-08-29 (403, headline only) |

## C. What makes eggs exciting (observed vs hypothesis)

**Observed:**
- Tells driven by the real result are honest and well liked; tells randomised for drama are not (Vault: Reward Moments §3).
- Each tier adds layers; the strongest channels are kept for the top. The winner sees the full reveal, nearby players a beam, the server a rate-limited, opt-out banner (Vault: Reward Moments §1, §7).
- A shared restock clock turns a shop into an event (Vault: Grow a Garden). Steal An Egg resets spawns every 5 min (Guide).
- An index with a reward per new pet (Guide: games.gg 2026-08-29). Size and mutation make duplicates worth keeping (store description).

**Hypotheses (mine):**
- "Next egg" excitement needs three things: a visible target (silhouette + n/N), a believable path (stamps counted in eggs) and a wait you can watch.
- A reveal reads when shape, word and colour all carry the rarity and the card answers three questions: what it is, whether it is new, and what it moved forward.
- An ordinary result feels good when it visibly moves something forward ("+2 stamps 34/60", "5/12", "+12 coins/min"). The economy is already "every pull useful"; the card does not show it yet.

## D. Recommendations for this pass (ranked)

| # | Change | Owner (§5) | Cost | Risk |
|---|---|---|---|---|
| D1 | **All eight eggs visible in the world.** The storefront gets one pedestal + price plate per stocked egg (8 slots, or 2 shelves); "Not today" shows an empty nest with the word; idle shimmer by top rarity (contract §3) | 4 (`Boards.luau`), 8 (pedestal geometry in `BuildStreet`), 10 (shimmer Fx) | M | Part count on the street; phone readability of 8 plates |
| D2 | **Price ladder invariant: top price < WALLET_CAP.** Use an absolute coin step per egg or a per-egg `stepsMax` (for example, make the cap at most about 50 % of the wallet cap). Add a ShopSpec check that every reachable price ≤ 999,999 | 3 proposes, Fable applies; 4 adds the test | S | None; prevents unbuyable eggs |
| D3 | **Stamps shown as pity in eggs.** Shop row and Book: "About 13 more eggs → pick any Legendary" (stamps left ÷ ~1.9), alongside the "working toward" silhouette | 4 (`ShopPanel`, Book data), 9 (`Hud` card) | S | Must use the same costs as `Blueprint.costFor` |
| D4 | **Reveal card says new vs duplicate.** "New!" + silhouette fills in "Classic Suburban 5/12"; a duplicate shows "+2 stamps" flying into the bar (34→36/60) and its coins/min. Under reduced motion: static | 9 (`Hud`), 10 (small Fx) | S | Card clutter on phone: three lines at most |
| D5 | **Observers see Rare-and-up results.** Pass `ctx.result` to observers for Rare and up (the miniature rise already supports it). A one-line, rate-limited, opt-out server banner for Mythic/Celestial only (display name + building) | Fable (server event), 10 (`HatchSequence` observer), 9 (banner) | M | Banner spam: at most 1 every few seconds, merged; earned only, so no paid-pressure issue |
| D6 | **Rarity layers ladder.** Each hatch variant adds one layer (Common: puff; Rare: ring; Legendary: ring + sparkle; Mythic/Celestial: light beam + nameplate) and keeps the brightest channels for the top. Effects off: rarity still reads by word + shape on the card | 10 | M | Fx caps (≤ 6 emitters, ≤ 12 VFX meshes) |
| D7 | **Honest stock wording.** "2 left for you · new stock in 3:12"; "Not today · new stock in 3:12"; never red urgency, "Only 1!" or hurry timers. "Next price after this one" stays visible | 4 | S | None |
| D8 | **Collection steps at 50/75/100 % per theme** (City XP or a plot decoration), because the last items dominate the time it takes to complete a set (A3) | 3 sizes, 4 (`Rules`/catalog), Fable (XP rule) | S-M | Small XP inflation; check City Level pacing |
| D9 | **Land as the visible goal.** When the plot is ≥ 80 % full, a goal chip shows "Next land: +16 cells · 20K". Worker 3 checks that each level's payback is 15-60 min of income at the moment players need it | 8 (`LandView`), 3 (prices) | S | Grid option B changes cell size, not cell counts; payback maths unchanged |
| D10 | **Hatch-time rule.** Keep `firstHatchSeconds = 300` for every new theme (Suburban, Storybook, Seaside). Hatch time grows with tier but stays ≤ 2,700 s. Suburban is the high-volume egg (short hatch, cheap) | 3 numbers, 4 (`Eggs.luau`) | S | Cradle-bound pacing; re-run sim |

**Out of scope (and why):**
- **Stealing:** the losses land on other children; frustration and exploit pressure (Vault: Viral Anatomy §5).
- **Paid randomness:** contract rule; it would also need odds disclosure and PolicyService.
- **Luck boosts for money:** pay-to-win odds; luck inflation collapses the ladder (Vault: Rarity Ladders §5).
- **Login pressure / streak loss:** contract rule; offline warming already rewards coming back.
- **Fake scarcity:** stock is a pacing throttle shown honestly (D7); no "limited" labels, no countdowns that lie.
- **Trading:** duplication, scams and off-platform sales (Grow a Garden press); needs a safe-trade system.
- Also not to copy: Steal An Egg's video feed on the treadmill (Press 2026-08-24).

## E. Open questions for the lead
1. D2: absolute step or capped `stepsMax` for eggs 6-8? Which top price do you want relative to the 999,999 cap?
2. HATCH_SEQUENCE enforces "nothing before the pop hints at the roll" (`motion_to_luau.py` refuses otherwise). The vault rates a **result-driven** tell (crack glow colour for Legendary+ once the reply is in) as honest and well liked. Allow it for this pass or keep it for later?
3. D5: make Rare-and-up hatch results public to nearby players? This changes the "result only to the hatcher" rule.
4. Is Hud's reveal card (worker 9) the right home for D3/D4, or should worker 4 provide a data helper that worker 9 renders?
5. A theft-free "carry the egg home" moment (B, carry row): worth a later pass?
6. The vault teardown is out of date (removal on 2026-08-25, treadmill video feed, creator group). Note this for the vault owner; I did not edit the vault.
