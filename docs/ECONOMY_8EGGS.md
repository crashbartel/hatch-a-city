# Eight shop eggs: economy proposal (assignment 3, Suburban pass)

Owner: claude-opus-5-5, 2026-11-12. Files: `tools/eggs8_sim.py`, this page. Proposes `Tuning`; Fable applies.
**Every number on this page is a TUNING ESTIMATE (SIMULATION)** from `tools/eggs8_sim.py` (Python 3 stdlib, seeded,
20,000 simulated players per scenario). It is not measured play data. Re-running the same command gives the same output.

Run: `python tools/eggs8_sim.py` (about 3 minutes on 22 processes) · `--players 2000` for a quick run · `--only
opening|closed|sessions|unlucky|exploit|sensitivity|luau` · `--tuning contract` runs the contract's starting values.
The sim reads `Tuning.luau` (income, star bonus, offline rule, shop window, rounding, wallet cap), `Config.luau`
(cradles, shelf, stamps, classic pick cost 24), `Buildings.luau` (all 55 buildings, including worker 4's Storybook
and Seaside ids), `Eggs.luau` (current weights and hatch times, used by `--tuning contract`), `CityLevel.luau` (XP, 3rd
cradle at level 3) and `tools/shop_sim.py` (the bit-exact `Shop.luau` hash). The eight-egg table lives in
`EGGS_PROPOSED` / `EGGS_CONTRACT` at the top of the sim, so it can be re-run after tuning.

## 1. Proposed tuning (summary)

| # | Shop key (egg id) | Theme | Base | Repeat rule `base × (1 + step × min(n, stepsMax))` | First 6 prices | Cap | Stock | Hatch / first | Odds per rarity | Mean income per building |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Suburban (`suburban`) | suburban | 30 | step 1.0, stepsMax 60 (+30 per egg) | 30, 60, 90, 120, 150, 180 | 1,830 | always, 2-3 | 300 s / 20 s | C 68 / R 22 / L 9 / M 1 % | 18.1 |
| 2 | Garden (`sprout`) | garden | 150 | step 1.0, stepsMax 40 | 150, 300, 450, 600, 750, 900 | 6,150 | 0.80, 1-2 | 600 s / 45 s | C 30 / U 50 / R 20 % | 19.0 |
| 3 | Cottage (`cozy`) | cottage | 600 | step 1.0, stepsMax 40 | 600, 1.2k, 1.8k, 2.4k, 3.0k, 3.6k | 24,600 | 0.70, 1-2 | 900 s / 60 s | C 24 / U 50 / R 26 % | 20.2 |
| 4 | Market (`market`) | marketstreet | 2,000 | step 0.75, stepsMax 40 | 2.0k, 3.5k, 5.0k, 6.5k, 8.0k, 9.5k | 62,000 | 0.60, 1-2 | 1,200 s / 90 s | C 20 / U 50 / R 30 % | 21.0 |
| 5 | Storybook (`storybook`) | storybook | 10,000 | step 0.5, stepsMax 60 | 10k, 15k, 20k, 25k, 30k, 35k | 310,000 | 0.50, 1-2 | 1,800 s / 180 s | R 80 / L 15 / M 4.4 / Cel 0.6 % | 34.1 |
| 6 | WildWest (`wildwest`) | wildwest | 40,000 | step 0.3, stepsMax 60 | 40k, 52k, 64k, 76k, 88k, 100k | 760,000 | 0.45, 1-2 | 2,700 s / 300 s | R 70 / L 22 / M 7 / Cel 1 % (unchanged) | 36.4 |
| 7 | Modern (`modern`) | modern | 120,000 | step 0.15, stepsMax 40 | 120k, 138k, 156k, 174k, 192k, 210k | 840,000 | 0.40, 1 | 2,700 s / 300 s | R 60 / L 27 / M 10 / Cel 3 % | 39.4 |
| 8 | Seaside (`seaside`) | seaside | 300,000 | step 0.05, stepsMax 40 | 300k, 315k, 330k, 345k, 360k, 375k | 900,000 | 0.30, 1 | 3,600 s / 300 s | R 50 / L 30 / M 15 / Cel 5 % | 42.8 |

Odds per building (the weights add up to exactly 100 % per egg; every building of one rarity in one egg has the same weight):

| Egg | Common (each) | Uncommon (each) | Rare (each) | Legendary (each) | Mythic (each) | Celestial (each) |
|---|---|---|---|---|---|---|
| Suburban (4 C / 4 R / 3 L / 1 M) | 17 % | - | 5.5 % | 3 % | 1 % (Lantern Hill Estate) | - |
| Garden (2 C / 2 U / 1 R) | 15 % | 25 % | 20 % (Rainbow Fountain) | - | - | - |
| Cottage (2 C / 2 U / 1 R) | 12 % | 25 % | 26 % (Clocktower Manor) | - | - | - |
| Market (2 C / 2 U / 1 R) | 10 % | 25 % | 30 % (Grand Market Hall) | - | - | - |
| Storybook (2 each, R..Cel) | - | - | 40 % | 7.5 % | 2.2 % | 0.3 % |
| Wild West (unchanged) | - | - | 35 % | 11 % | 3.5 % | 0.5 % |
| Modern | - | - | 30 % | 13.5 % | 5 % | 1.5 % |
| Seaside | - | - | 25 % | 15 % | 7.5 % | 2.5 % |

Other proposed values:
- **Income per minute by rarity:** Common 10, **Uncommon 20 (was 16)**, Rare 30, Legendary 45, Mythic 65, Celestial 90.
  Star bonus +20 % per star, offline 25 % for up to 4 h, wallet cap 999,999: unchanged.
- **Pick costs** (`THEME_PICK_COST`, stamps of that theme's book): **Common 5 (new; Suburban needs it)**, Rare 10,
  Legendary 25, Mythic 60, Celestial 120. Classic books (Garden/Cottage/Market = Green/Home/Shop) stay at
  `Config.BLUEPRINT_COST` 24 for any building. Stamps: new +1, duplicate +2 (unchanged).
- **Land:** level 2 **40,000** (+16 cells), level 3 **120,000** (+16), level 4 **350,000** (+24), level 5 **800,000** (+30).
  Bounds unchanged. Was 2,500 / 20,000 / 80,000 / 250,000.
- Cradles 2 → 3 at City Level 3 (unchanged; reached at 10:49 of play, median).
- Every price on every ladder stays under the wallet cap (highest: Seaside 900,000). See section 6, edge case 2.

### Why the Suburban odds are 17 / 5.5 / 3 / 1 % per building
The catalogue counts (4/4/3/1) are not the odds. The odds were chosen against the 0.69 N / 2.30 N waits:
- **Commons 68 %.** The first pull is almost always a Common, and a Common already raises income by 58 % (24 → 38/min,
  section 3). All four Commons arrive in about 12 eggs on average (H(4) / 0.17).
- **Rare 22 % in total.** First Rare-or-better (Rare+ 32 %): median 8:27 of play, p90 21 minutes. That is inside the first session.
- **Legendary 9 % (Legendary+ 10 %).** Median 7 eggs, p90 22 eggs (closed form 6.9 / 23.0). The median player gets one
  in the first session (21:24). An unlucky player gets one on day 2.
- **Mythic 1 %.** By luck alone: median 69 eggs, p90 230. Stamps guarantee the Estate by egg 31 (60 stamps), so the
  pick is the real floor. About 30 % of players still get it by luck first, which keeps the hatch exciting. A higher
  rate (worker 4's placeholder 1.6 %) makes it 43 % by luck (contract run). Either works. 1 % keeps the showpiece special.
- Mean income per Suburban building is 18.1/min. That is below Garden/Cottage/Market (19-21), so the cheap egg is not
  also the best building (section 6, exploit 1).

### Why each price jump is worth it (what the extra coins buy)
| Jump | Price ratio | What the player gets |
|---|---|---|
| 1 → 2 Suburban → Garden | 150 / 30 (5×) | Green buildings: each Green next to Suburban homes gives them Neighbor-Like stars. The expected gain at the opening is **+30.6/min vs +23.7/min** for another Suburban. Uncommons appear (20/min). A new 5-building collection. |
| 2 → 3 Garden → Cottage | 600 / 150 (4×) | The best chance of a classic wildcard Rare (Clocktower Manor 26 %; wildcards are liked by every family). 20.2/min per building. The Cottage Lane collection. |
| 3 → 4 Cottage → Market | 2,000 / 600 (3.3×) | The highest classic income per building (21.0) and a 30 % chance of the Grand Market Hall wildcard. Shop family = more stars for homes again. |
| 4 → 5 Market → Storybook | 10,000 / 2,000 (5×) | **Every pull Rare or better.** 34.1/min per building: +62 % per plot cell, which matters once the plot is full. The first chance at Legendary (15 %), Mythic (4.4 %) and Celestial (0.6 %). An 8-building theme. |
| 5 → 6 Storybook → Wild West | 40,000 / 10,000 (4×) | Mythic 7 % (+60 %), Celestial 1 % (+67 %), Legendary 22 %. 36.4/min per building. |
| 6 → 7 Wild West → Modern | 120,000 / 40,000 (3×) | Celestial 3 % (3× Wild West): by luck, median 23 eggs instead of 69. Mythic 10 %. 39.4/min per building. |
| 7 → 8 Modern → Seaside | 300,000 / 120,000 (2.5×) | Half of all pulls are Legendary+. Celestial 5 % (median 14 eggs by luck). The best income per cell (42.8). The top collection. |

Income per coin always favours the cheaper egg (payback table, section 6). The ladder pays off in **income per plot
cell** (plot cells are the scarce resource after 2-4 h of play), in **top rarity**, and in **new collections**.

## 2. Assumptions (all simulation inputs that are not game code)
- **Sessions:** short = 1 × 10 min/day at 19:00; regular = 2 × 20 min/day at 08:00 and 18:00; long = 2 × 90 min/day
  at 10:00 and 18:00; opening = one 60-minute first session. Horizons: short 180 days, regular 90, long 30.
- **Active earnings:** the Economy rule: `INCOME_PER_MIN[rarity] × (1 + 0.20 × stars)` per placed building.
  **Stars are approximated from the family mix, not from a grid:** liked edges `E = min(H·N, 3·min(H, N))`. Home
  buildings share `min(3H, E)` stars and the other buildings `min(3N, E)`. Classic Rares are wildcards and count on
  the smaller side. This models a sensible player who alternates families. An all-Home Suburban city earns no stars.
  The two starters sit side by side (1 star each, 24/min). No wish coin rewards, so real players earn slightly more.
- **Offline earnings:** 25 % of the online rate for at most 4 h per gap (= 60 minutes of online income for any gap of
  4 h or more). Eggs in cradles keep warming offline and are hatched at the start of the next session. Eggs on the shelf
  do not warm. At log-off the player loads the longest eggs. This rule dominates short-session income: a 10-min/day
  player earns 6 times more offline than online.
- **Plot:** capacity = land cells (64 / 80 / 96 / 120 / 150). When full, a new building replaces the lowest-earning
  placed one if it earns more. The old one goes to storage and earns 0.
- **Shop:** real 300-s windows, real hash (`shop_sim.hash32`) for presence and quantity, personal allowance per window,
  lifetime price ladder, rounding to 5. The cheapest key (Suburban) is forced present by `Shop.lineup`. Each player gets
  a random window offset and join phase.
- **Player policy ("sensible climber"):** (1) buys the first egg of a never-bought tier as soon as it is in stock and
  affordable, and saves for it when it is ≤ 10 min of income away. (2) "Rich" rule: buys the highest in-stock egg with
  an unfinished collection when the wallet holds 3× its price. (3) Otherwise it keeps at most cradles + 2 eggs in hand and
  buys the best value per minute of cost. Value = expected income gain + the building's income again if never owned.
  Cost = price ÷ income + hatch minutes ÷ cradles. (4) Land is bought when the plot has ≤ 2 free cells; the player saves
  for it (no eggs) when it is ≤ 60 min of income away. (5) Stamps target the rarest missing building of a book; the pick
  is made as soon as it is affordable. Buying, loading and hatching take no time.
- **Tutorial:** cottage placed 15 s after join, oak tree 40 s (as ECONOMY_SIM.md). City XP mirrors CityLevel (first
  placement, peak, land, theme tiers) for the 3rd cradle.

## 3. The opening (only the two starter buildings)
Real output (`--only opening`, 20,000 players):
```
Starters: Cozy Cottage (Home, Common) + Oak Tree (Green, Common) side by side = 1 star each = 24.0 coins/min.
Egg #1 (Suburban, 30 coins): affordable 105 s after join (65 s after the tree), hatches 20 s later.
A Common pull: 24.0 -> 38.0 coins/min (+58%); expected gain of one Suburban egg here: +23.7/min.

| next move after egg #1 | price | affordable after (min, at 38/min, wallet 0) | expected income gain | payback (min) |
| Suburban egg #2 | 60 | 1.6 | +23.7/min | 2.5 |
| Garden egg (rung 2) | 150 | 3.9 | +30.6/min | 4.9 |
| Cottage egg | 600 | 15.8 | +28.3/min | 21.2 |
| Market egg | 2.0k | 52.6 | +33.4/min | 59.9 |
| Land level 2 (+16 cells) | 40k | 1052.6 | +0.0/min | never (plot has 61 free cells) |

| event | reached in 60 min | median | p90 |
| 1st shop egg (Suburban) bought | 100% | 1:45 | 1:45 |
| 1st Garden egg | 100% | 9:24 | 12:28 |
| 1st Cottage egg | 100% | 24:45 | 33:21 |
| 1st Market egg | 92% | 45:19 | 58:34 |
| 1st Rare or better | 100% | 8:27 | 21:02 |
| 1st Legendary or better | 87% | 21:24 | >60 |
| 3rd cradle (City Level 3) | 100% | 10:49 | 16:12 |
| coins first >= land level 2 price | 0% | >60 | >60 |
First six purchases, most common orders: S S S G S S 54%; S G S S S S 19%; S S S S G S 7%; S S S S S G 6%; S S S S S S 4%
  purchase 2: median 3:27, p90 4:22, median price 60, mix Suburban 75%, Garden 25%
  purchase 4: median 9:03, p90 9:24, median price 150, mix Garden 55%, Suburban 45%
Income (coins/min) at 10 / 30 / 60 min of play: median 76 / 294 / 679; eggs bought by 60 min: median 31
```
**Answer.** Egg #1 is affordable 65 s after the tree is placed (1:45 after join) and hatches 20 s later. Even a Common
lifts income by 58 %. Egg #2 (60 coins) is 1.6 minutes away. **The best next move is another Suburban egg** (payback
2.5 min). The **Garden egg** is the better building (+30.6/min through stars) and becomes affordable about 4 minutes
later. Most players buy it as purchase 2-4 (median 9:24). **Land is the wrong move in the opening**: 61 free cells, so
it adds nothing. Level 2 first becomes affordable at about 1 h of play (regular player: day 2) and is needed when the
plot fills (2 h of play, day 4).

## 4. Player types (20,000 players each; play time = ONLINE minutes; day 1 = the join day)
Real output (`--only sessions`). Cells: reached / play median / p90 / day median / p90.
```
| milestone | short | regular | long |
| 1st shop egg | 100% / 1:45 / 1:45 / 1 / 1 | 100% / 1:45 / 1:45 / 1 / 1 | 100% / 1:45 / 1:45 / 1 / 1 |
| 1st Rare+ | 100% / 8:27 / 16:00 / 1 / 2 | 100% / 8:27 / 20:00 / 1 / 1 | 100% / 8:27 / 21:02 / 1 / 1 |
| 1st Legendary+ | 100% / 20:00 / 50:00 / 3 / 5 | 100% / 20:00 / 1h00 / 1 / 2 | 100% / 21:37 / 1h06 / 1 / 1 |
| 1st Mythic+ (any egg) | 100% / 1h20 / 2h00 / 9 / 13 | 100% / 1h40 / 2h30 / 3 / 4 | 100% / 1h45 / 2h40 / 1 / 1 |
| Lantern Hill Estate (Suburban Mythic) | 100% / 1h30 / 2h15 / 10 / 14 | 100% / 1h50 / 2h45 / 3 / 5 | 100% / 1h48 / 2h43 / 1 / 1 |
| Suburban set 12/12 | 100% / 2h15 / 3h05 / 14 / 19 | 100% / 2h45 / 4h00 / 5 / 7 | 100% / 2h45 / 4h05 / 1 / 2 |
| 1st Celestial (any egg) | 100% / 5h50 / 12h20 / 36 / 75 | 100% / 9h20 / 20h40 / 15 / 32 | 100% / 18h50 / 45h35 / 7 / 16 |
| 1st Garden egg (tier 2, 150) | 100% / 9:24 / 10:00 / 1 / 2 | 100% / 9:24 / 12:28 / 1 / 1 | 100% / 9:24 / 12:28 / 1 / 1 |
| 1st Cottage egg (tier 3, 600) | 100% / 10:00 / 16:54 / 2 / 2 | 100% / 20:00 / 25:04 / 1 / 1 | 100% / 24:47 / 33:19 / 1 / 1 |
| 1st Market egg (tier 4, 2.0k) | 100% / 20:00 / 30:00 / 3 / 4 | 100% / 25:00 / 40:00 / 1 / 1 | 100% / 45:15 / 58:39 / 1 / 1 |
| 1st Storybook egg (tier 5, 10k) | 100% / 35:28 / 59:42 / 4 / 6 | 100% / 46:32 / 1h20 / 2 / 2 | 100% / 1h29 / 1h45 / 1 / 1 |
| 1st WildWest egg (tier 6, 40k) | 100% / 45:26 / 1h10 / 5 / 8 | 100% / 1h04 / 1h40 / 2 / 3 | 100% / 1h42 / 2h27 / 1 / 1 |
| 1st Modern egg (tier 7, 120k) | 100% / 1h10 / 1h30 / 8 / 10 | 100% / 1h40 / 2h11 / 3 / 4 | 100% / 3h51 / 6h03 / 2 / 3 |
| 1st Seaside egg (tier 8, 300k) | 100% / 2h00 / 2h40 / 13 / 17 | 100% / 3h25 / 4h32 / 6 / 7 | 100% / 7h30 / 8h41 / 3 / 3 |
| 3rd cradle | 100% / 10:00 / 15:00 / 2 / 2 | 100% / 10:49 / 16:12 / 1 / 1 | 100% / 10:49 / 16:12 / 1 / 1 |
| plot <= 2 free cells at land level 1 (64 cells) | 100% / 1h35 / 1h50 / 10 / 11 | 100% / 2h00 / 2h20 / 4 / 4 | 100% / 2h20 / 2h45 / 1 / 1 |
| coins first >= land level 2 price | 100% / 34:58 / 40:00 / 4 / 5 | 100% / 1h00 / 1h00 / 2 / 2 | 100% / 1h30 / 1h30 / 1 / 1 |
| land level 2 bought (40k, +16 cells) | 100% / 1h35 / 1h50 / 10 / 11 | 100% / 2h00 / 2h20 / 4 / 4 | 100% / 2h23 / 2h45 / 1 / 1 |
| land level 3 bought (120k, +16 cells) | 100% / 2h00 / 2h20 / 13 / 15 | 100% / 2h40 / 3h00 / 5 / 5 | 100% / 3h00 / 3h57 / 2 / 2 |
| land level 4 bought (350k, +24 cells) | 100% / 2h40 / 2h50 / 16 / 18 | 100% / 3h40 / 4h00 / 6 / 7 | 100% / 5h07 / 5h39 / 2 / 2 |
| plot <= 2 free cells at land level 4 (120 cells) | 100% / 3h20 / 3h40 / 21 / 23 | 100% / 4h40 / 5h00 / 8 / 8 | 100% / 6h05 / 7h10 / 3 / 3 |
| coins first >= land level 5 price | 100% / 3h40 / 4h10 / 23 / 26 | 100% / 5h40 / 6h20 / 9 / 10 | 100% / 9h57 / 11h22 / 4 / 4 |
| land level 5 bought (800k, +30 cells) | 100% / 3h40 / 4h10 / 23 / 26 | 100% / 5h40 / 6h20 / 9 / 10 | 100% / 9h57 / 11h22 / 4 / 4 |

Lantern Hill Estate: by luck 30% / by stamp pick 70% for every player type; Suburban eggs hatched when it arrived: median 35, p90 36

| player | play 10:00 | 30:00 | 1h00 | 2h00 | 5h00 | 10h00 | 20h00 |
| short | 76/min | 405/min | 991/min | 2.2k/min | 5.5k/min (65% reach 5 h) | - | - |
| regular | 76/min | 326/min | 740/min | 1.6k/min | 3.9k/min | 6.8k/min (51%) | - |
| long | 76/min | 294/min | 679/min | 1.4k/min | 3.1k/min | 4.9k/min | 7.7k/min |
| player | end of day 1 | day 3 | day 7 | day 14 | day 30 |
| short | 76/min, land 1, 4 placed | 445/min, land 1, 19 placed | 1.2k/min, land 1, 46 placed | 2.6k/min, land 3, 85 placed | 5.6k/min, land 5, 150 placed |
| regular | 491/min, land 1, 21 placed | 1.7k/min, land 1, 59 placed | 3.7k/min, land 4, 117 placed | 6.6k/min, land 5, 150 placed | - |
| long | 2.1k/min, land 2, 75 placed | 4.7k/min, land 4, 120 placed | 7.7k/min, land 5, 150 placed | 9.7k/min, land 5, 150 placed | - |

What limits the player (share of ONLINE time): coins / cradles / stock-or-nothing-wanted
| player | play 0:00-30:00 | 30:00-2h00 | 2h00-5h00 | 5h00-20h00 | 20h00-end |
| short | 31% / 67% / 2% | 1% / 99% / 0% | 6% / 94% / 0% | 0% / 99% / 0% | 49% / 38% / 13% |
| regular | 54% / 43% / 2% | 1% / 99% / 0% | 6% / 94% / 0% | 3% / 97% / 0% | 14% / 83% / 3% |
| long | 70% / 28% / 2% | 5% / 95% / 0% | 19% / 81% / 0% | 6% / 94% / 0% | 3% / 96% / 1% |
```
(Plot-full and affordability rows for land 3/4 are in the full output; "cradles" = an egg waits on the shelf for a free
cradle, "coins" = the player is saving for an egg or the land it wants.)

Reading it:
- **Ladder pace.** The regular player reaches a new rung (egg tier or land level) about every 1-2 sessions: tiers on
  days 1, 1, 1, 2, 2, 3, 6 and land on days 4, 5, 6, 9. That is the vault's "next unreached tier within 1-2 sessions"
  rule. The short player takes about 2-4× as many calendar days (Seaside day 13, land 5 day 23). The long player has
  everything except Celestials by day 4.
- **Coins vs cradles.** Coins are the limit in the first 30 minutes (31-70 %). After that **cradles are the limit
  81-99 % of online time**: offline income (60 min of income per gap) keeps the wallet ahead of what 3 cradles can hatch.
  Coins still gate every new tier and every land level at the session scale. Late on, the top egg brings coins back
  (short players: 49 % coin-limited after 20 h of play, saving for Seaside eggs). If coins should matter minute to minute
  in the middle game, the levers are more cradles later or shorter classic hatch times (both speed everything up), not prices.
- **Land competes with eggs** at levels 4-5. Levels 2-3 are affordable before they are needed (regular: level 2 affordable
  on day 2, needed on day 4), so they act as a visible goal. Level 5 (800k) is coin-bound: the plot is full at 4h40 of
  play and the player saves until 5h40. Prices are 25-55 minutes of income when needed for levels 2-3 and about 100-200
  for levels 4-5 (the long goals).

## 5. Unlucky players and what the stamps guarantee
Real output (`--only unlucky`, regular player, 20,000):
```
  1st Legendary+: median 20:00 (day 1), p90 1h00 (day 2), p99 1h45 (day 3), worst 3h10 (day 5)
  Lantern Hill Estate: median 1h50 (day 3), p90 2h45 (day 5), p99 3h40 (day 6), worst 5h20 (day 8)
  Suburban set 12/12: median 2h45 (day 5), p90 4h00 (day 7), p99 5h05 (day 8), worst 7h25 (day 12)
  1st Mythic+: median 1h40 (day 3), p90 2h30 (day 4), p99 3h25 (day 6), worst 5h20 (day 8)
  Suburban eggs hatched to complete the set (stamps on): median 41, p90 53, worst 77

Named worst case 'Dupe Dana' (regular player; EVERY hatch is the egg's most common building, so after the first hatches
every pull is a duplicate and nothing above Common/Rare ever comes by luck):
  egg_Suburban play 1:45 day 1 | first_Rare play 43:00 day 2 (luck; Cottage's most common building is its Rare)
  first_Legendary / estate / first_Mythic play 1h45 day 3 (pick) | suburban_set play 6h45 day 11
  egg_Garden 11:34 d1 | egg_Market 40:00 d2 | egg_Storybook 40:00 d2 | egg_WildWest 1h35 d3 | egg_Modern 2h40 d5 | egg_Seaside 4h20 d7 | land_2 2h00 d3
  Suburban eggs hatched when the Estate arrived: 31; set complete at 96

Stamp guarantee, Suburban book (worst case: first hatch new, every later hatch a duplicate; stamps after k eggs = 1 + 2 (k - 1)):
  sb_lantern_estate Mythic 60 -> egg #31 | 3 Legendaries 25 each -> #43, #56, #68 | 4 Rares 10 each -> #73 .. #88 | 3 Commons 5 each -> #91, #93, #96
```
Even with zero luck the Estate comes at Suburban egg 31. Those 31 eggs cost 14,880 coins in total (30 + 60 + ... + 930).
That is day 3 for a regular player, the same day as the median player. The whole set comes at egg 96 (day 11 instead of
day 5). An unlucky player never stops progressing: every hatch adds 2 stamps, and the egg tiers and land levels arrive
within about 1-2 days of the median player (Dana: Seaside day 7 vs 6, Modern day 5 vs 3, land 2 day 3 vs 4), because
they are coin-gated, not luck-gated.

## 6. Exploits and edge cases
1. **Spamming the cheap always-stocked egg vs climbing.** Real output (`--only exploit`, regular player; proposal 5,000
   per policy, contract 1,000 per policy):
   ```
   | policy | income/min at play 1h / 2h / 5h / 10h | end of day 7 / 14 / 30 | 1st Mythic+ day | eggs by day 30 |
   PROPOSAL  climber          | 741 / 1.6k / 3.9k / 6.9k | 3.7k / 6.6k / 9.0k | 3 | 462 |
   PROPOSAL  greedy per coin  | 747 / 1.8k / 4.4k / 7.1k | 4.1k / 6.9k / 8.3k | 3 | 579 |
   PROPOSAL  Suburban only    | 597 / 1.4k / 2.8k / 4.4k | 2.6k / 4.2k / 5.8k | 2 | 729 |
   CONTRACT  climber          | 943 / 1.6k / 3.3k / 6.8k | 3.1k / 6.4k / 8.7k | 2 | 510 |
   CONTRACT  greedy per coin  | 1.1k / 2.4k / 5.0k / 6.9k | 4.8k / 6.8k / 8.6k | 2 | 674 |
   CONTRACT  Suburban only    | 772 / 1.6k / 3.4k / 5.2k | 3.3k / 5.0k / 5.9k | 2 | 748 |
   Per-egg payback (minutes of the egg's own mean income) at 1st / 6th price / cap, and income per cradle-hour:
   PROPOSAL Suburban 18.1/bldg: 2 / 10 / 101, 217 per cradle-hour | Garden 19.0: 8 / 47 / 324 | Cottage 20.2: 30 / 178 / 1218 | Market 21.0: 95 / 452 / 2952
   CONTRACT Suburban 19.8/bldg: 2 / 3 / 4,   396 per cradle-hour | Garden 13.5: 11 / 18 / 31  | Cottage 13.0: 31 / 49 / 86   | Market 13.0: 69 / 111 / 194
   ```
   **With the contract's starting values, spamming is as good as climbing.** Suburban-only matches the climber at 2 h
   and 5 h (1.6k / 3.4k vs 1.6k / 3.3k). The Suburban egg tops out at 85 coins (global 12 % × 15), and its buildings
   (19.8/min) beat the Garden, Cottage and Market buildings (13/min) that cost 2-10× more. Eggs 2-4 are strictly worse.
   **Fix shown:** (a) Suburban repeat price +30 per egg up to 1,830 (payback grows from 2 to 101 min); (b) classic odds
   shifted toward Uncommon/Rare and Uncommon income 16 → 20, so each classic egg beats Suburban per building
   (19.0 / 20.2 / 21.0 vs 18.1). With the proposal, Suburban-only earns **28 % less at 5 h and 36 % less at 10 h**. It
   only reaches its Mythic sooner (day 2, through stamps), which is intended. Climbing also gets the 8 themes.
2. **Wallet cap.** Contract ladders (`step = 2.5`, `stepsMax = 72`) give Modern 1.81M and Seaside 4.53M caps. The 40th
   Modern and the 16th Seaside egg would cost more than 999,999 and **could never be bought** (also found by assignment 1,
   D2). Proposal: every cap ≤ 900,000. ShopSpec should assert `price(key, stepsMax) <= WALLET_CAP` for every key.
3. **Renamed shop keys reset lifetime counts.** `profile.shop.count` is keyed by family (`Green`/`Home`/`Shop`). With
   the keys `Garden`/`Cottage`/`Market`, an existing save's counts read as 0, so old players restart those ladders at the
   base price. Harmless (cheaper), but Rules.migrate can copy Green → Garden, Home → Cottage, Shop → Market. The new keys
   also get new stock rotations (the hash uses the key name). That is fine and is modelled.
4. **"Always stocked" depends on Suburban staying the cheapest base.** `Shop.lineup` forces the lowest-base key present.
   Keep Suburban's base the lowest.
5. **Stamps after a book is complete have no use.** Suburban stamps pile up (median about 390, range 268-469, at day 30 in a
   20-run sample of regular players). Duplicates still place and earn while there is room. Once the plot is full, a Common duplicate goes to
   storage and earns 0, so "never dead" then rests on stamps alone. Open question for the lead: a use for surplus stamps
   (for example, a stamp → decor or a cross-book pick at a premium).
6. **Offline income is the main coin source for short sessions** (60 min of income per gap ≥ 4 h). No exploit: a short
   log-off pays 25 % instead of 100 %. But every price "in minutes" is cheaper than it looks for players who come back
   twice a day.
7. **Greedy beats the novelty climber slightly** (4.4k vs 3.9k/min at 5 h). Buying each new tier at first sight costs a
   little income. Expected for a collection game, not a loop.
8. **Seaside cap 900k is 90 % of the wallet cap.** A player must hold almost a full wallet. Do not raise the cap further.
9. **Early land is not a cheap XP loop.** Level 2 at 40k (25 XP) is not worth buying early (see section 3).

## 7. Sensitivity of the opening (Suburban price and odds; 5,000 players per row; real output)
```
| variant | egg #1 bought | eggs by 10/30/60 min | income 10/30/60 min | 1st Rare+ med/p90 | 1st Legendary+ med/p90 | 1st Garden |
| proposal | 1:45 | 4 / 16 / 31 | 84 / 291 / 678 | 8:27 / 21:02 | 21:32 / >60 | 9:24 |
| Suburban base 20 | 1:20 | 5 / 18 / 33 | 102 / 329 / 712 | 7:30 / 17:30 | 18:42 / 58:47 | 9:15 |
| Suburban base 45 | 2:22 | 3 / 13 / 28 | 94 / 253 / 616 | 9:52 / 23:57 | 27:28 / >60 | 8:48 |
| Suburban base 60 | 3:00 | 3 / 10 / 24 | 70 / 227 / 558 | 14:07 / 29:15 | 33:19 / >60 | 7:04 |
| Suburban step 0.5 (flatter) | 1:45 | 5 / 18 / 34 | 85 / 325 / 708 | 8:03 / 18:03 | 19:00 / 58:40 | 9:45 |
| Suburban step 2.0 (steeper) | 1:45 | 3 / 12 / 26 | 94 / 250 / 593 | 9:14 / 26:29 | 30:09 / >60 | 8:11 |
| odds Common-heavy 20/4/2/0.5 per bldg | 1:45 | 4 / 15 / 30 | 90 / 253 / 602 | 10:49 / 26:18 | 35:17 / >60 | 7:24 |
| odds Rare-heavy 13/8.5/4/1 per bldg | 1:45 | 4 / 17 / 32 | 118 / 353 / 782 | 8:27 / 16:02 | 17:32 / 46:18 | 9:06 |
| Suburban hatch 120 s | 1:45 | 5 / 18 / 38 | 126 / 373 / 844 | 5:27 / 15:48 | 16:54 / 49:34 | 8:15 |
| Suburban qty 1-2 (instead of 2-3) | 1:45 | 4 / 14 / 28 | 84 / 284 / 645 | 8:29 / 22:28 | 26:22 / >60 | 8:25 |
```
(This block uses its own seed, so the proposal's 10-minute income reads 84 here and 76 in section 3. The difference is
whether egg 3 or 4 has hatched by exactly 10:00.)
- **Price:** each +15 coins on the base delays egg #1 by about 40 s and costs about 3 eggs in the first 30 min. At 60
  coins the first egg is 2:20 after the tree, too slow for "soon after". 20-30 is the right range; 30 keeps the number readable.
- **Odds:** the Rare-heavy table gives +21 % income at 30 min but makes Rares ordinary. The Common-heavy table pushes
  the first Legendary past 35 min. The proposal sits between them.
- **Hatch 120 s:** +28 % income at 30 min and the stock (2-3 per window) becomes the limit. It speeds up the whole game
  (more Suburban buildings per hour). Kept at 300 s; the first-egg hatch of 20 s keeps the first purchase snappy.

## 8. Cross-check: simulation vs closed form (real output, `--only closed`)
```
(1) Suburban eggs until the first Legendary-or-better (luck only), p = 0.100, N = 1/p = 10.0:
    closed form median 0.69 N = 6.9 (exact discrete ceil(ln 0.5 / ln(1-p)) = 7), p90 2.30 N = 23.0 (exact 22)
    simulation (20000 draws): median 7, p90 22, mean 9.95 (closed-form mean N = 10.00)
(1b) Lantern Hill Estate by luck alone, p = 0.010: closed form median 69 (exact 69), p90 230 (exact 230); simulation median 70, p90 231
(2) Suburban set 12/12 by luck alone (coupon collector with unequal odds, E[T] = integral of 1 - prod(1 - e^-p_i t)):
    closed form mean 121.5 eggs, median 95, p90 233; simulation (20000 players) mean 122.5, median 96, p90 234
    (equal-odds coupon collector n H(n) for n = 12 would be 37.2: the 1% Mythic dominates the unequal case)
```
By hand: Legendary-or-better per Suburban egg = 3 × 3 % + 1 % = 10 %, so N = 10, median ≈ 0.69 × 10 = 6.9 and p90 ≈
2.30 × 10 = 23. The simulation gives 7 / 22, and the exact discrete values are 7 / 22. The Estate at 1 %: 0.69 × 100 = 69,
2.30 × 100 = 230; the simulation gives 70 / 231. Set completion: equal odds would be 12 × H(12) = 12 × 3.10 = 37.2 eggs.
With the real odds the 1 % Mythic dominates (its own mean is 100 eggs). The Poissonised integral gives a mean of 121.5;
the simulation gives 122.5. **With stamps** the set takes a median of 41 Suburban eggs (p90 53, worst 77, deterministic
floor 96). The stamps cut the luck-only p90 of 234 to 53.

## 9. Ready-to-paste Luau (Fable applies to `Tuning.luau`; worker 4 applies the weights to `Eggs.luau`)
```luau
	INCOME_PER_MIN = { Common = 10, Uncommon = 20, Rare = 30, Legendary = 45, Mythic = 65, Celestial = 90 },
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
	LAND = {
		{ price = 0, bounds = { 0, 7, 0, 7 } },
		{ price = 40000, bounds = { 0, 7, -2, 7 } },
		{ price = 120000, bounds = { 0, 7, -4, 7 } },
		{ price = 350000, bounds = { -1, 8, -4, 7 } },
		{ price = 800000, bounds = { -1, 8, -7, 7 } },
	},
	THEME_PICK_COST = { Common = 5, Rare = 10, Legendary = 25, Mythic = 60, Celestial = 120 },
```
(Keep any `camera` fields worker 8 adds to the LAND rows. `PRICE_STEP` / `PRICE_STEPS_MAX` stay as fallbacks; every key
now sets its own.)

`Eggs.luau` (hatchSeconds / firstHatchSeconds / weights; ids in catalogue order):
```luau
-- suburban: hatchSeconds = 300, firstHatchSeconds = 20 (sum 1000)
{ id = "sb_porch_bungalow", weight = 170 }, { id = "sb_cape_cottage", weight = 170 }, { id = "sb_maple_ranch", weight = 170 },
{ id = "sb_twin_gable", weight = 170 }, { id = "sb_foursquare", weight = 55 }, { id = "sb_stone_cottage", weight = 55 },
{ id = "sb_garden_colonial", weight = 55 }, { id = "sb_dormer_house", weight = 55 }, { id = "sb_wraparound", weight = 30 },
{ id = "sb_turret_house", weight = 30 }, { id = "sb_stonegate_lodge", weight = 30 }, { id = "sb_lantern_estate", weight = 10 },
-- sprout (Garden): hatchSeconds = 600, first 45 (sum 100)
{ id = "oak_tree", weight = 15 }, { id = "flower_garden", weight = 15 }, { id = "lily_pond", weight = 25 },
{ id = "topiary_arch", weight = 25 }, { id = "rainbow_fountain", weight = 20 },
-- cozy (Cottage): hatchSeconds = 900, first 60 (sum 100)
{ id = "cozy_cottage", weight = 12 }, { id = "brick_rowhouse", weight = 12 }, { id = "blue_townhouse", weight = 25 },
{ id = "treehouse_flat", weight = 25 }, { id = "clocktower_manor", weight = 26 },
-- market (Market): hatchSeconds = 1200, first 90 (sum 100)
{ id = "corner_bakery", weight = 10 }, { id = "fruit_stand", weight = 10 }, { id = "book_nook", weight = 25 },
{ id = "ice_cream_parlor", weight = 25 }, { id = "grand_market_hall", weight = 30 },
-- storybook: hatchSeconds = 1800, firstHatchSeconds = 180 (sum 1000)
{ id = "st_toadstool_cottage", weight = 400 }, { id = "st_teapot_tearoom", weight = 400 }, { id = "st_boot_house", weight = 75 },
{ id = "st_wishing_well", weight = 75 }, { id = "st_cuckoo_clock_shop", weight = 22 }, { id = "st_hedge_maze", weight = 22 },
{ id = "st_beanstalk_house", weight = 3 }, { id = "st_starlight_library", weight = 3 },
-- wildwest: UNCHANGED (hatch 2700, first 300; 350/350/110/110/35/35/5/5)
-- modern: hatchSeconds = 2700 (unchanged), firstHatchSeconds = 300 (sum 1000)
{ id = "md_maple_bungalow", weight = 300 }, { id = "md_corner_cafe", weight = 300 }, { id = "md_balcony_row", weight = 135 },
{ id = "md_pocket_park", weight = 135 }, { id = "md_lantern_lofts", weight = 50 }, { id = "md_skylight_market", weight = 50 },
{ id = "md_aurora_tower", weight = 15 }, { id = "md_garden_spire", weight = 15 },
-- seaside: hatchSeconds = 3600, firstHatchSeconds = 300 (sum 1000)
{ id = "ss_beach_hut", weight = 250 }, { id = "ss_shell_shop", weight = 250 }, { id = "ss_boathouse", weight = 150 },
{ id = "ss_tide_pool_park", weight = 150 }, { id = "ss_carousel_pier", weight = 75 }, { id = "ss_kite_dunes", weight = 75 },
{ id = "ss_ferris_wheel", weight = 25 }, { id = "ss_coral_lighthouse", weight = 25 },
```
Classic first-egg hatch: today `Config.FIRST_RANDOM_HATCH_SECONDS` (60) covers all three classic eggs. The proposal's
45 / 60 / 90 s needs per-type `firstHatchSeconds` on sprout/cozy/market. If that is not wanted, use 60 for all three; the
effect is a few seconds.

Differences from assignment 1's recommendations (`RESEARCH_EGG_LOOP.md` D2, D9, D10): D2 is followed (every cap
< wallet cap). D9 is followed for land levels 2-3 (25-55 min of income when needed); levels 4-5 are deliberately longer
goals. D10 asked for the first hatch of every new theme to be 300 s and every hatch ≤ 2,700 s. This proposal keeps the
Suburban first hatch at **20 s**, because it is the first purchase after the tutorial and must feel immediate. Storybook
is 180 s, and Seaside's hatch is 3,600 s, because it warms offline.

## 10. Not verified
- No Luau was run. The proposal was not tested in Studio; the lead applies it and QA (assignments 11/12) re-checks.
- **Stars are a family-mix approximation, not grid geometry.** Real stars depend on where players put buildings, so the
  real Garden/Market star gain may be lower. The opening (two starters side by side) is exact.
- Storybook/Seaside families come from worker 4's current `Buildings.luau` (Home/Shop/Green mix). If they change, the
  star results change a little.
- Player behaviour (the policy), session times, the tutorial timings and instant buying/loading are assumptions. Wish coin
  rewards, moving buildings, decor and churn are not modelled. City XP mirrors CityLevel without Maple Lane.
- The "share of time" classifier counts any moment with an egg waiting on the shelf as cradle-limited. A player who
  buys fewer eggs ahead would show more coin-limited time.
- The contract-baseline numbers quoted (exploit table, Estate luck 43 %) come from `--tuning contract` runs (sessions 5,000 players
  per type, exploit 1,000 per policy, opening 5,000), which use worker 4's current TODO-TUNE Suburban weights (15 / 7.5 / 2.8 / 1.6 %) and hatch 180 s.

---

## 11. As shipped (simulation, tuning estimates)

Added by QA #12 (Suburban-pass reconciliation, 2026-11-12). Sections 1-10 above are worker 3's proposal and stay as
written (history). This section is what the game ships NOW, re-simulated. **Every time below is a SIMULATED ESTIMATE
from `tools/eggs8_sim.py` (a model of a sensible player), not measured play data.** No paid shortcuts exist; every coin
is earned in play.

Source of the numbers: `tools/eggs8_sim.py` now defaults to `--tuning shipped`, which PARSES `src/shared/Tuning.luau`
(SHOP rows in SHOP_LADDER order, INCOME_PER_MIN, LAND, THEME_PICK_COST, WALLET_CAP) and `src/shared/Eggs.luau` (weights,
hatchSeconds, firstHatchSeconds; none given = `Config.FIRST_RANDOM_HATCH_SECONDS` = 60 s). A self-check
(`python tools/eggs8_sim.py --check`, also run before every shipped report) fails if the tables are inconsistent (ladder
vs rows, weights not 100 / 1000, an egg rolling outside its theme, a reachable price above the wallet cap) or if they
DRIFT from `SHIPPED_PIN` in the script, i.e. from the table below. Retune -> update the pin -> re-run -> append a new
section. Commands used: `--only shipped --players 20000` and `--only sessions --players 5000` (seed 20261112).

What differs from the proposal (sections 1 and 9): the five old eggs keep their SHIPPED odds and hatch times (sprout
5 min, cozy 15 min, market 30 min, the first egg of each 60 s; Wild West / Modern 45 min, first 5 min; Modern odds =
Wild West odds). The proposal's new odds and times for sprout, cozy, market and modern were NOT applied. Land level 2
is 20,000 (the proposal had 40,000). Everything else (bases, steps, stepsMax, stock, Uncommon income 20, pick costs,
the three new eggs) is as proposed.

### 11.1 The eight eggs as shipped

Repeat price rule (every row): the next egg of a row costs base x (1 + step x min(n, stepsMax)), n = earlier purchases
of that row (lifetime), rounded to the nearest 5. Stock: one shared lineup per 5-minute window; a row is present with
its chance (Suburban always: it is the cheapest row and `Shop.lineup` forces it), and each player may buy the listed
quantity from it in that window.

| # | theme (row / egg) | base price | repeat price | stock per 5-min window | hatch first / later | odds by rarity | top building to work toward |
|---|---|---|---|---|---|---|---|
| 1 | Classic Suburban (Suburban / suburban) | 30 | +100% of base per earlier purchase, 60 steps max (top 1,830) | always, 2-3 per player | 20 s / 5 min | Common 68%, Rare 22%, Legendary 9%, Mythic 1% | Lantern Hill Estate (Mythic) |
| 2 | Garden Park (Garden / sprout) | 150 | +100%, 40 steps max (top 6,150) | 80% of windows, 1-2 | 1 min / 5 min | Common 60%, Uncommon 32%, Rare 8% | Rainbow Fountain (Rare) |
| 3 | Cottage Lane (Cottage / cozy) | 600 | +100%, 40 steps max (top 24,600) | 70% of windows, 1-2 | 1 min / 15 min | Common 64%, Uncommon 30%, Rare 6% | Clocktower Manor (Rare) |
| 4 | Market Street (Market / market) | 2,000 | +75%, 40 steps max (top 62,000) | 60% of windows, 1-2 | 1 min / 30 min | Common 64%, Uncommon 30%, Rare 6% | Grand Market Hall (Rare) |
| 5 | Storybook Village (Storybook / storybook) | 10,000 | +50%, 60 steps max (top 310,000) | 50% of windows, 1-2 | 3 min / 30 min | Rare 80%, Legendary 15%, Mythic 4.4%, Celestial 0.6% | Beanstalk Sky House (Celestial) |
| 6 | Wild West (WildWest / wildwest) | 40,000 | +30%, 60 steps max (top 760,000) | 45% of windows, 1-2 | 5 min / 45 min | Rare 70%, Legendary 22%, Mythic 7%, Celestial 1% | Starfall Mesa Lodge (Celestial) |
| 7 | Modern (Modern / modern) | 120,000 | +15%, 40 steps max (top 840,000) | 40% of windows, 1 | 5 min / 45 min | Rare 70%, Legendary 22%, Mythic 7%, Celestial 1% | Aurora Tower (Celestial) |
| 8 | Seaside Boardwalk (Seaside / seaside) | 300,000 | +5%, 40 steps max (top 900,000) | 30% of windows, 1 | 5 min / 1 h | Rare 50%, Legendary 30%, Mythic 15%, Celestial 5% | Sunset Ferris Wheel (Celestial) |

Other shipped inputs: income per placed building per minute Common 10, Uncommon 20, Rare 30, Legendary 45, Mythic 65,
Celestial 90 (+20% per Neighbor Likes star); land 20,000 / 120,000 / 350,000 / 800,000; theme pick costs Common 5,
Rare 10, Legendary 25, Mythic 60, Celestial 120 stamps (classic books: 24 stamps for any building); a new building
gives +1 stamp, a duplicate +2. Every reachable price is under the 999,999 wallet cap (top: Seaside 900,000).

### 11.2 Time to the first shop egg, first Legendary, first Mythic (SIMULATED ESTIMATES)

Play = ONLINE minutes since joining (h:mm or m:ss); day 1 = the join day. 20,000 simulated players per scenario
(2,000 for the duplicate-heavy run).

| scenario | 1st shop egg (median / p90) | 1st Legendary or better (median / p90) | 1st Mythic or better (median / p90) |
|---|---|---|---|
| opening session (one 60-min first session) | 1:45 / 1:45 | 21:41 / 58:43 (90% get one inside the hour) | 20% get one inside the first hour (median and p90 lie beyond it) |
| short sessions (1 x 10 min/day) | 1:45, day 1 / 1:45, day 1 | 20:00, day 2 / 45:00, day 5 | 1h20, day 8 / 1h55, day 12 |
| regular sessions (2 x 20 min/day) | 1:45, day 1 / 1:45, day 1 | 20:00, day 1 / 1h00, day 2 | 1h35, day 3 / 2h20, day 4 |
| duplicate-heavy run (regular; EVERY hatch = the egg's most common building) | 1:45, day 1 / 1:45, day 1 | 1h15, day 2 / 1h30, day 3 (stamp pick) | 1h15, day 2 / 1h30, day 3 (stamp pick) |
| unlucky run (regular players, p90 / p99) | 1:45 / 1:50, day 1 | 1h00, day 2 / 1h40, day 3 | 2h20, day 4 / 3h10, day 5 |

How they arrive: the first Legendary comes by luck for 99% of short and regular players; the first Mythic by luck for
about half of them (46-52%) and by a stamp pick for the rest. In the duplicate-heavy run both come only from stamps (the
Suburban book reaches the 60-stamp Mythic pick after about 30 Suburban eggs, and the policy picks the rarest missing
building first, so the first Legendary and the first Mythic are the same pick). The Lantern Hill Estate arrives after
35 Suburban eggs (median and p90) whether by luck or by pick: the stamp guarantee caps the wait.

Opening reference for `QA_Eggs8.opening()`: egg #1 (the first shop egg, Classic Suburban) median 1:45 after join; the
next egg (purchase 2) median 3:27; first land (level 2, 20,000): short players median 1h20 of play (day 9), p90 1h35
(day 10); regular players median 1h45 (day 3), p90 2h05 (day 4).

Other shipped milestones (`--only sessions`, 5,000 players per type; median play / day):

| milestone | short (10 min/day) | regular (2 x 20 min/day) | long (2 x 90 min/day) |
|---|---|---|---|
| 1st Rare+ | 8:27, day 1 | 8:27, day 1 | 8:27, day 1 |
| 3rd cradle (City Level 3) | 10:00, day 2 | 10:49, day 1 | 10:49, day 1 |
| Suburban set 12/12 | 2h05, day 13 | 2h25, day 4 | 2h15, day 1 |
| 1st Garden / Cottage / Market egg | 9:24 / 11:00 / 20:00 | 9:24 / 20:00 / 26:00 | 9:24 / 31:42 / 51:38 |
| 1st Storybook / Wild West / Modern / Seaside egg | 32:14 / 45:20 / 1h10 / 2h10 (day 14) | 45:00 / 1h05 / 1h40 / 3h51 (day 6) | 1h30 / 1h42 / 3h52 / 7h31 (day 3) |
| 1st Celestial (any egg), median / p90 | 6h30 / 16h20 (day 40 / 99) | 10h40 / 27h40 (day 17 / 42) | 22h20 / 58h (day 8 / 20) |
| land max (level 5, 800,000) | 3h40, day 23 | 5h40, day 9 | 11h15, day 4 |

### 11.3 Assumptions (as section 2 unless stated)

- The model player, sessions, offline rule (25% for at most 4 h), star approximation from the family mix (no grid),
  plot capacity, the real shop hash and window offsets, the stamp policy (rarest missing first) and the tutorial timing
  are as in section 2. Wish coin rewards, decor, moving buildings and churn are not modelled.
- Hatch times, odds, prices, stock and incomes are the shipped Luau values above (parsed and self-checked).
- The duplicate-heavy run is a deliberate worst case: every hatch is the most common building of its egg (after the
  first pull everything is a duplicate and nothing rarer ever comes by luck); stamps and picks stay on.
- "Unlucky" = the 90th and 99th percentile of the 20,000 regular players (real random odds).
- Short-session play times sit on session boundaries (20:00, 45:00, 1h20 ...) because eggs warm offline and are
  hatched at the start of the next session: read them as "in the Nth session".

### 11.4 Flags for a cozy all-ages game (numbers that look bad or need a decision)

1. **Celestial tail for short-session players:** median day 40, p90 day 99 (6h30 / 16h20 of play) for a child who plays
   10 minutes a day. No paid shortcut exists, so it is a long but honest goal; the 120-stamp Celestial pick is the
   guarantee. Suggest the shop row / Book shows "about n more eggs" for the Celestial pick (the shop view already has
   the field) so the wait reads as a goal, not as luck.
2. **Cradles are the limit almost all the time after the first 30 minutes** (93-99% of online time for short and
   regular players in the model): coins pile up while eggs warm. Not harmful, but long players with 4 h offline gaps may
   reach the 999,999 wallet cap (the cap drops extra coins silently; the model does not report it: unverified). Worth a
   playtest look: is there always something worth spending on?
3. **Content may run out fast for engaged players:** the Suburban set completes in about 2-2.5 h of play (day 1 for a
   long player) and land max in 4-23 days. A pacing / retention question, not a fairness one.
4. **The Classic Suburban repeat price climbs by its whole base per purchase** (30, 60, 90 ... 1,830 after 60). The
   cheapest always-stocked egg gets expensive fast; the model player moves up the ladder as intended (first Garden egg
   at 9:24). Watch that a younger player never feels "my egg got too expensive" with no cheaper option (every other row
   costs more).
5. **1% Mythic in the cheapest egg** gives 20% of players a Mythic in their first hour. Delightful, but it is luck; the
   reveal must never imply "almost" (the crack glow comes from the server result only, as ruled).
6. Nothing requires real money, and no reachable price exceeds the wallet cap.

Not verified: everything in this section is simulated; no Studio play, no player data. The star model approximates
Neighbor Likes; real cities may earn more (wishes, careful layouts) or less (an all-Home Suburban city earns no stars).
