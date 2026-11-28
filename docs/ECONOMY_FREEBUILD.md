# Free-build economy: eight architecture eggs and cradle pacing (assignment 11)

Owner: claude-opus-5-5, 2026-11-12. Files: `tools/freebuild_sim.py` (new), this page (new). Files only, no Studio.
This page PROPOSES numbers; the lead (Fable) applies them to `Tuning.luau`, `Eggs.luau`, `CityLevel.luau`, `Config.luau`.

**Every time, share and count on this page is a SIMULATED TUNING ESTIMATE** from `tools/freebuild_sim.py` (Python 3
stdlib, seed 20261112, 5,000 simulated players per scenario, 2,500 per lever variant). It is a model of a sensible
player, not measured play data. The same command gives the same output.

Run: `python tools/freebuild_sim.py` (full report, about 7 min on 22 processes) · `--players 1000` quick · `--only
table|closed|compare|levers|luau` · `--check` (proposal self-check: pool shapes as contract section 1, weights sum 1000,
Celestials only in eggs 4-8, no rarer building outweighs a commoner one from Rare up, every reachable price <= 999,999,
egg 1 forced in stock; since the lead applied section 9 it ALSO parses Tuning / Eggs / CityLevel on disk and fails if
they differ from the proposal: "applied files ok ...").

What was run: the full report above (shipped vs proposal, 6 scenarios x 5,000 players; 10 lever variants x 2 scenarios
x 2,500 players), plus about 30 smaller tuning runs (300-600 players) in a scratch harness while searching. What was
only read: the Luau modules, docs and vault notes listed in section 8.

"As shipped" below means `Tuning.luau` / `Eggs.luau` as they are on disk today: the free-build ladder with the lead's
PLACEHOLDER prices (Suburban 30 / +100 %, ... Industrial 450,000) and worker 09's placeholder weights and hatch times
(Celestial 1 %, later hatches 10-90 min). The sim parses them, so the baseline is the real current table. The same
model also reproduces the last report's problems on the OLD eight rows (96-97 % cradle waiting, Celestial for a
10-min player near day 40-44, Suburban set 2-2.5 h), which is a sanity check of the model.

---

## 1. What changes and why (one screen)

The problem was one mechanism: **cradle throughput, not coins, set the pace**. Hatches of 10-90 minutes on 3 cradles
let a player hatch a handful of eggs per hour, while income (and 60 minutes of income from every offline gap) kept the
wallet far ahead. So eggs piled up on the shelf (96-98 % of online time after the first half hour), and anything that
needs many eggs of one kind (a Celestial at 1 %) took weeks of calendar time for a short-session player.

The proposal turns the throughput up and lets prices do the gating:

1. **Short, flat-ish hatch timers (2-10 min) and five cradles.** Throughput is no longer the wall, so the next egg is
   limited by coins. Expensive eggs no longer cost an hour of cradle time, so climbing the ladder is worth it.
2. **Gentle repeat price everywhere (+25 % of base for Suburban, +50 % for the others), long caps.** Each row climbs
   slowly with lifetime purchases, which keeps cheap rows from being a free filler, without the "+100 % per egg" jump.
   No daily reset, no decay: nothing rewards logging in on a given day.
3. **Smaller stock of the cheap rows (1-2 per 5-minute window)**, so a rich player's coins go to the higher rows.
4. **Celestial 4-7 % in eggs 4-8, and the Celestial blueprint pick at 50 stamps** (was 1 % and 120). Luck brings 85 %
   of first Celestials; the stamp pick caps the bad-luck tail.

Result (10 min/day player, medians): waiting on cradles after the first 30 min **98 % -> 34 %**; first Celestial
**day 56 -> day 11** (p90 day 22, p99 day 25, against "more than 150 days" for the p90 today); Suburban set 1h25 -> 1h39
of play. For 2 x 20 min/day: waiting **96 % -> 17 %**, first Celestial day 22 -> day 5.

Recommended levers, lowest implementation risk first:

| # | lever | needs code? | effect alone (sim) | recommend |
|---|---|---|---|---|
| 1 | prices, repeat steps / caps, stock, weights, hatch times, pick costs | no, numbers in `Tuning.SHOP`, `THEME_PICK_COST`, `Eggs.luau` | most of the Celestial gain (day 13 vs 56 for 10 min/day); waiting still 85 % / 63 % with 3 cradles | **yes** |
| 2 | 3rd cradle at City Level 2 (reached when the two starters are placed) | no: `CityLevel.CRADLE3_LEVEL = 2`, `UNLOCKS[2] = "cradle_3"` | same after 30 min as today's level 3 (it only changes the first ~10 minutes) | yes |
| 3 | 4th cradle at City Level 4, 5th at City Level 7 | **yes** (see section 6) | waiting 85 % -> 61 % (4 cradles) -> 35 % (5 cradles) for 10 min/day; 63 % -> 33 % -> 17 % for 2 x 20 | **yes: this is what gets waiting well under 50 %** |
| 4 | shelf keeps warming while offline | yes (Rules load-time catch-up) | no measurable change once 5 cradles exist (34 % vs 35 %) | no |
| 5 | repeat count resets daily | yes (Shop) | waiting UP to 79 % / 68 %, 6 % of coins lost to the cap, and it rewards logging in daily | **no** (also against the cozy rules) |
| 6 | longer timers at the same prices (x3) | no | waiting 90-94 %, Celestial day 15 | no (this is what shipped does) |
| 7 | offline cap 2 h instead of 4 h | no | waiting 18 % / 10 % but Celestial day 16 (p90 32) for 10 min/day | no: it cuts short players the most |
| 8 | batch warming (one cradle warms several eggs) | yes | not simulated; same effect as more cradles with more UI work | no, use 3 |

---

## 2. The proposal (eight rows)

Repeat rule (unchanged `Shop.price`): next price = base x (1 + step x min(n, stepsMax)), n = LIFETIME purchases of that
row, rounded to the nearest 5. Lifetime counts never decay and never reset (recommended: see lever 5).

| # | row / egg | base | step / stepsMax | prices at n = 0, 1, 5, 10, 20 | top price | stock per 5-min window | hatch first / later | odds C / R / L / M / Cel | mean income per building |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Suburban / suburban | 25 | 0.25 / 40 | 25, 30, 55, 90, 150 | 275 | always, 1-2 | 15 s / 2 min | 68 / 25.2 / 6.3 / 0.5 / - | 17.5 |
| 2 | Contemporary / contemporary | 250 | 0.50 / 40 | 250, 375, 875, 1.5k, 2.8k | 5,250 | 85 %, 1-2 | 30 s / 3 min | 58.5 / 28.5 / 12 / 1 / - | 20.4 |
| 3 | Cyberpunk / cyberpunk | 1,500 | 0.50 / 40 | 1.5k, 2.2k, 5.2k, 9k, 16k | 31,500 | 75 %, 1-2 | 45 s / 4 min | 48 / 33 / 18 / 1 / - | 23.4 |
| 4 | Victorian / victorian | 5,000 | 0.50 / 40 | 5k, 7.5k, 18k, 30k, 55k | 105,000 | 75 %, 1-3 | 1 min / 5 min | 43 / 33 / 12 / 8 / 4 | 28.4 |
| 5 | ArtDeco / artdeco | 20,000 | 0.50 / 40 | 20k, 30k, 70k, 120k, 220k | 420,000 | 55 %, 1-2 | 90 s / 6 min | 36 / 36 / 16 / 8 / 4 | 30.4 |
| 6 | Medieval / medieval | 60,000 | 0.50 / 30 | 60k, 90k, 210k, 360k, 660k | 960,000 | 50 %, 1-2 | 2 min / 7 min | 29 / 36 / 20 / 10 / 5 | 33.7 |
| 7 | Japanese / japanese | 150,000 | 0.50 / 10 | 150k, 225k, 525k, 900k, 900k | 900,000 | 45 %, 1 | 150 s / 8 min | 23 / 36 / 23 / 12 / 6 | 36.6 |
| 8 | Industrial / industrial | 300,000 | 0.50 / 4 | 300k, 450k, 900k, 900k, 900k | 900,000 | 40 %, 1 | 3 min / 10 min | 19 / 36 / 24 / 14 / 7 | 38.9 |

Every reachable price is <= 960,000 < WALLET_CAP 999,999 (checked by `--check`). Egg 1 is the cheapest row, so
`Shop.lineup` forces it into every window; first purchase is affordable at **1:32** after join for every simulated
player (starters 24 coins/min from 0:40).

Other numbers:

| setting | as shipped | proposal | note |
|---|---|---|---|
| `INCOME_PER_MIN` | C 10, U 20, R 30, L 45, M 65, Cel 90 | unchanged | |
| `OFFLINE_INCOME_RATE` / cap | 0.25 / 4 h | unchanged | lever 7 shows why not lower |
| `THEME_PICK_COST` | C 5, R 10, L 25, M 60, Cel 120 | **C 5, R 10, L 25, M 40, Cel 50** | Celestial pick = bad-luck cap |
| cradles | 2, 3rd at City Level 3 | **2, 3rd at Level 2, 4th at Level 4, 5th at Level 7** | 4th/5th need code |
| `LAND` prices | 20k / 120k / 350k / 800k | unchanged | land 2-4 now arrive as the plot fills (table 3.1) |
| stamps | new +1, duplicate +2 | unchanged | |

City Level 2 = 40 XP = both starters placed; Level 4 (230 XP) median 15 min of play, Level 7 (680 XP) median 38 min
(2 x 20 min/day; 10 min/day: day 2 and day 3).

### Why these shapes

- **Hatch time is nearly flat (2 -> 10 min) and grows slower than price (25 -> 300,000).** With the shipped 30-90 min
  timers, a top egg cost far more cradle time than coins, and the cheapest egg was the best use of a cradle. Now a
  higher egg is better per cradle-minute AND per plot cell; it is only worse per coin, which is exactly what makes
  coins the decision.
- **Repeat steps +25 / +50 % of base with long caps.** The first Suburban repeats are 25, 30, 30, 40, 45, 55 instead of
  30, 60, 90, 120, 150, 180. The cap keeps the cheapest row cheap forever (275), so a younger player always has an egg
  they can buy. Top rows hit their cap early (Japanese after 10, Industrial after 4) so they stay under the wallet cap.
  The `old_repeat` lever shows the +100 % Suburban step changes nothing measurable in the model: the gentler step costs
  nothing.
- **Celestial odds rise with the ladder (4, 4, 5, 6, 7 %), and per building a Celestial is never more likely than a
  Mythic** (weights 40/40 ... 70/70). Commons in the top eggs are weighted below their Rares on purpose (the pool shape
  forces two Commons into eggs 4-8).

---

## 3. Before / after pacing (simulated estimates)

Cells: median ACTIVE play time (h:mm or m:ss of online play), calendar day (day 1 = join day). `>hz` = fewer than half
of the players reached it inside the horizon (10 min/day 150 days, 2 x 20 90 days, 60 min/day 60 days).
"Duplicate-heavy" = every hatch is the egg's most common building (nothing rare ever comes by luck; stamps only).

### 3.1 Medians, as shipped -> proposal

| milestone | opening (first 60 min) | 10 min/day | 2 x 20 min/day | 60 min/day | duplicate-heavy 2 x 20 | duplicate-heavy 10 min |
|---|---|---|---|---|---|---|
| first shop egg | 1:45 -> **1:32** | 1:45 d1 -> 1:32 d1 | 1:45 d1 -> 1:32 d1 | 1:45 d1 -> 1:32 d1 | same | same |
| first Legendary+ | 19:42 -> **17:58** | 15:00 d2 -> 12:45 d2 | 20:00 d1 -> 18:22 d1 | 19:55 d1 -> 18:21 d1 | 1h10 d2 -> 57:49 d2 | 59:00 d6 -> 48:14 d5 |
| first Mythic+ | (under half) -> (under half) | 1h00 d7 -> 39:00 d4 | 1h15 d2 -> 52:43 d2 | 1h25 d2 -> 1h07 d2 | 1h10 d2 -> 57:49 d2 | 59:00 d6 -> 48:14 d5 |
| first Celestial | - | 9h10 **d56** -> 1h47 **d11** | 14h20 d22 -> 3h07 d5 | 24h00 d25 -> 6h06 d7 | >hz (45 % by d90) -> 9h45 d15 | >hz -> 5h15 d32 |
| Suburban set | - | 1h25 d9 -> 1h39 d10 | 1h45 d3 -> 2h00 d4 | 1h55 d2 -> 2h26 d3 | 4h25 d7 -> 4h16 d7 | 3h20 d21 -> 3h25 d21 |
| Contemporary set | - | 6h50 d41 -> 1h43 d11 | 9h50 d15 -> 2h07 d4 | 13h00 d14 -> 2h38 d3 | 16h30 d25 -> 5h07 d8 | 11h50 d72 -> 3h59 d24 |
| Cyberpunk set | - | 10h20 d63 -> 2h28 d15 | 15h20 d24 -> 3h35 d6 | 23h40 d24 -> 5h58 d6 | 49h40 d75 -> 13h08 d20 | >hz -> 7h34 d46 |
| Victorian set | - | 23h30 d142 -> 3h45 d23 | 36h40 d56 -> 6h05 d10 | 56h30 d57 -> 12h08 d13 | >hz -> 56h45 d86 | >hz -> 24h45 d149 |
| ArtDeco set | - | >hz -> >hz | >hz -> 18h06 d28 | >hz -> >hz | >hz | >hz |
| Medieval / Japanese / Industrial sets | - | >hz both | >hz both | >hz both | >hz | >hz |
| all eight eggs affordable (wallet >= top base) | - | 3h00 d19 -> 1h50 d12 | 4h40 d8 -> 2h40 d5 | 9h00 d10 -> 4h28 d5 | 12h20 d19 -> 50h d76 | 5h50 d36 -> 11h20 d69 |
| land 2 (20k) | - | 1h25 d9 -> 1h00 d7 | 1h45 d3 -> 1h20 d3 | 2h00 d3 -> 1h41 d2 | 1h45 d3 -> 1h25 d3 | 1h20 d9 -> 1h04 d7 |
| land 3 (120k) | - | 1h50 d12 -> 1h10 d8 | 2h20 d4 -> 1h40 d3 | 3h00 d4 -> 2h11 d3 | 2h20 d4 -> 2h20 d4 | 1h50 d12 -> 1h30 d10 |
| land 4 (350k) | - | 2h20 d15 -> 1h50 d12 | 3h24 d6 -> 2h40 d5 | 5h32 d6 -> 4h43 d5 | 6h40 d11 -> 50h d76 | 3h30 d22 -> 11h20 d69 |
| land 5 (800k) | - | 4h30 d28 -> 4h30 d28 | 7h20 d12 -> 7h20 d12 | 12h48 d13 -> 12h52 d13 | >hz | >hz |

Reading it:
- **The ladder now has a set every few days** for a 2 x 20 player (Suburban d4, Contemporary d4, Cyberpunk d6,
  Victorian d10, Art Deco d28) instead of one early set and then weeks of nothing. Medieval, Japanese and Industrial
  sets (each needs its Celestial and two Mythics) remain long goals beyond 30-90 days: plenty of content left.
- **Suburban set is NOT slower in play time** (2h00 vs 1h45 for 2 x 20). I could not slow it without hurting the
  Mythic pity of the Celestial themes (the Estate is a 40-stamp Mythic pick). It is now one of three early sets rather
  than the only reachable one, which is what made "2-2.5 h" a problem. If the lead wants it slower anyway: Suburban
  qty `{ 1, 1 }` is the safest knob (not simulated in the final run; in a 300-player search run, cutting Suburban
  stock from 2-2 to 1-2 moved it from 1h47 to 2h25).
- "All eight affordable" for duplicate-heavy players is late because they spend everything on eggs and land; their
  wallet rarely sits above 300k. Every row is still bought.
- **Land:** prices unchanged. Land 2-4 are bought 10-30 % sooner because income is higher; land 5 (800k) is the same
  day. Land stays a coin sink competing with eggs; no change needed.

### 3.2 Bad luck: p90 and p99 of all players (proposal; shipped p90 in brackets)

| milestone | 10 min/day median / p90 / p99 | 2 x 20 min/day | 60 min/day |
|---|---|---|---|
| first Legendary+ | d2 / d3 / d5 (shipped p90 d4) | d1 / d1 / d2 (d2) | d1 / d1 / d2 (d1) |
| first Mythic+ | d4 / d6 / d7 (d8) | d2 / d2 / d3 (d3) | d2 / d2 / d2 (d2) |
| **first Celestial** | **d11 / d22 / d25** (shipped p90 beyond day 150) | d5 / d9 / d11 (d59) | d7 / d12 / d15 (beyond day 60) |
| Suburban set | d10 / d14 / d17 | d4 / d5 / d6 | d3 / d4 / d5 |
| Victorian set | d23 / d34 / d41 | d10 / d15 / d18 | d13 / d21 / d24 |

First Celestial arrives by luck for 84-86 % of players and by a 50-stamp pick for 14-16 % (shipped: 86-95 % luck, but
12 % of 10-min players had none by day 150). Duplicate-heavy players (no luck at all) get it from the pick: day 15
(2 x 20) and day 32 (10 min/day). That is the hard floor.

Closed form (stamps off), eggs of ONE kind until X % of players have its Celestial by luck: Victorian / Art Deco 17 / 57
/ 113 eggs (50 / 90 / 99 %), Medieval 14 / 45 / 90, Japanese 12 / 38 / 75, Industrial 10 / 32 / 64. Stamp floor: 26
eggs of one theme (1 + 25 duplicates x 2 = 51 stamps). So the pick, not luck, bounds the p90-p99 tail.

### 3.3 Waiting on cradles, coins at the cap, purchases per session

Share of ONLINE time: coins-limited / **waiting on cradles** / other (stock out or nothing wanted). "Waiting on
cradles" = an already-bought egg sits on the shelf for a free cradle, or the player has coins for the egg it wants
but every cradle and the queue are full (same classifier as `eggs8_sim.py`, so the old report's 93-99 % is comparable).

| scenario | shipped: after first 30 min | proposal 0-30 min | 30 min-2 h | 2-5 h | 5-20 h | 20 h+ | **proposal after first 30 min** |
|---|---|---|---|---|---|---|---|
| opening (60 min) | 50 / **50** / 0 | 98 / 0 / 2 | 99 / 0 / 0 | - | - | - | 99 / **0** / 0 |
| 10 min/day | 2 / **98** / 0 | 79 / 18 / 3 | 72 / 26 / 2 | 58 / 38 / 4 | 54 / 43 / 4 | - | 62 / **34** / 4 |
| 2 x 20 min/day | 3 / **96** / 1 | 90 / 7 / 3 | 86 / 13 / 1 | 79 / 19 / 3 | 78 / 16 / 5 | - | 79 / **17** / 5 |
| 60 min/day | 4 / **96** / 0 | 98 / 0 / 2 | 96 / 4 / 1 | 95 / 4 / 1 | 90 / 9 / 2 | 94 / 2 / 4 | 92 / **6** / 2 |
| duplicate-heavy 2 x 20 | 1 / **99** / 0 | 90 / 8 / 3 | 90 / 9 / 1 | 89 / 10 / 1 | 92 / 7 / 1 | 92 / 7 / 1 | 92 / **7** / 1 |
| duplicate-heavy 10 min | 1 / **99** / 0 | 82 / 15 / 3 | 80 / 19 / 2 | 82 / 16 / 2 | 84 / 14 / 2 | 81 / 17 / 2 | 83 / **16** / 2 |

- The 10 min/day player stays the highest (34 %, rising to 43 % after 5 h of play): one day's offline income (60 min of
  income) arrives at the start of a 10-minute session, and part of it waits for the first round of hatches. Under 50 %
  in every phase, but not "well under" late on. The only lever that pushed it lower in the model was a 2 h offline
  cap (18 %), which costs these same players 5 days on their first Celestial: not worth it.
- **Wallet at the cap: 0 % of online time in every scenario, coins lost to the cap 0.0-0.1 %** (shipped 0.2-1.3 %).
- "Not starved": in the opening the player buys **33 eggs in the first hour** (shipped 31), about one every 2 minutes,
  never waits on a cradle, and every purchase is a choice between rows.

Purchases per session (mean): 10 min/day 5 (day 1) / 12 (days 2-7) / 12 (days 8-30) / 13 (day 31+), shipped 4 / 8 / 6 / 6;
2 x 20 min/day 14 / 17 / 16, shipped 12 / 9 / 8; 60 min/day 33 / 37 / 34, shipped 31 / 21 / 14. Median online income
at 1 h / 5 h / 20 h of play (2 x 20): 1.1k / 5.7k / 11k coins/min (shipped 630 / 2.9k / 7.3k).

---

## 4. Levers compared (2,500 players per variant, 10 min/day and 2 x 20 min/day)

| variant | waiting on cradles after 30 min (10/day, 2x20) | coins-limited | 1st Celestial 10/day median / p90 | 1st Celestial 2x20 | Suburban set (2x20 play) | lost to cap |
|---|---|---|---|---|---|---|
| shipped (placeholder rows) | 98 % / 96 % | 2 % / 3 % | d56 / beyond horizon | d22 | 1h45 | 0.5 % |
| **proposal** (5 cradles) | **35 % / 17 %** | 62 % / 79 % | **d11 / d22** | d5 | 2h00 | 0.1 % |
| proposal numbers, cradles as shipped (3rd at L3) | 85 % / 63 % | 14 % / 34 % | d13 / d27 | d5 | 1h59 | 0.1 % |
| proposal numbers, 3rd cradle at L2 only | 85 % / 63 % | 14 % / 34 % | d13 / d27 | d5 | 1h59 | 0.1 % |
| proposal, 4 cradles (no 5th) | 61 % / 33 % | 37 % / 63 % | d11 / d23 | d5 | 2h00 | 0.1 % |
| + shelf warms offline | 34 % / 17 % | 62 % / 79 % | d11 / d22 | d5 | 2h00 | 0.1 % |
| + repeat counts reset daily | 79 % / 68 % | 18 % / 19 % | d8 / d14 | d4 | 2h02 | 6.4 % |
| hatch times x3 | 90 % / 94 % | 9 % / 6 % | d15 / d32 | d6 | 2h12 | 1.9 % |
| offline cap 2 h | 18 % / 10 % | 80 % / 88 % | d16 / d32 | d7 | 2h13 | 0.0 % |
| shipped +100 % Suburban step | 34 % / 16 % | 63 % / 79 % | d11 / d23 | d5 | 2h00 | 0.1 % |

(3rd cradle at Level 2 vs Level 3 only differs in the first ~10 minutes, so both rows read the same after 30 min.)

Decision: **numbers (lever 1) + 3rd cradle at Level 2 (number) + 4th and 5th cradles (code).** Numbers alone fix the
Celestial pace; the extra cradles are what take waiting from 85 % / 63 % to 35 % / 17 %. If the cradle code cannot land
this pass, ship the numbers anyway: waiting is still better than today (85 % vs 98 %) and every Celestial target holds
(d13 / p90 d27). Do not ship the daily reset (it reintroduces "come back today" pressure and makes waiting worse).

---

## 5. Risks

1. **Faster progress overall.** Income at 5 h of play is about 2x shipped, sets 1-4 complete within 2 weeks for a
   2 x 20 player. Content lasts because sets 6-8 sit beyond 30-90 days, but the long tail is now "Celestials and the
   last Mythics", a narrower goal. Watch retention past week 3.
2. **Celestial feels less rare.** 4-7 % per egg and a 50-stamp pick: a 60 min/day player has one by day 7. The first
   Celestial is meant to be a 2-week goal for short players; later Celestials (one per theme) still take months.
3. **10 min/day waiting rises late** (43 % at 5-20 h). Mitigation is UI, not numbers: show "warms while you are away"
   on full cradles so a waiting egg reads as progress.
4. **The model player is not a child.** It buys by value per minute of cost and saves for new rows; a child who only
   buys the cheapest egg fills cradles with Suburban eggs (the cheap rows' 1-2 stock per window limits that). The
   "waiting" share is also sensitive to the buy-ahead rule (keeps at most cradles + 2 eggs in hand).
5. **Five cradles must fit the porch** (Config GRID mode A: cradleGap 7 studs, plot 64 studs wide: 5 x 7 = 35 studs, it
   fits, but BuildWorld and the client prompt ids `cradle1..cradle3` assume three).
6. **Fixed wish rewards (20-40 coins) become meaningless** with income at thousands per minute (vault note "Big
   Numbers": scale fixed rewards with progress). Not changed here; flag for a later pass.
7. Families of the new themes are read from `Buildings.luau` (worker 09); a later family change moves star income a
   little, not the conclusions.

---

## 6. Anything that needs code beyond numbers

| change | modules | size | needed for |
|---|---|---|---|
| 4th and 5th cradles at City Level 4 and 7 | `CityLevel.luau` (`UNLOCKS[4] = "cradle_4"`, `UNLOCKS[7] = "cradle_5"`), `Config.CRADLES_MAX = 5`, `Rules.applyCityUnlocks` (generalise the `< 3` / `slots[3]` lines to any unlocked count from UNLOCKS), `studio/BuildWorld` porch (5 cradle parts per plot), `World.luau` prompts `cradle1..cradle5` and `cradleLockText` per cradle, Inventory / HUD unlock list text | medium | waiting share well under 50 % |
| 3rd cradle at Level 2 | numbers only: `CityLevel.CRADLE3_LEVEL = 2`, `UNLOCKS = { [2] = "cradle_3", ... }`; Maple-Lane backfill then raises XP only to 40 | none | first minutes |
| per-egg `firstHatchSeconds` | already supported by `Eggs.hatchSeconds` | none | |
| `THEME_PICK_COST.Common` | already present | none | |
| Not recommended: shelf warming offline (Rules load catch-up), daily repeat reset (Shop.readCounts + a day field), batch warming (Rules + UI) | - | - | - |

No new remote, no new save field is needed for the recommended set. Old saves: `profile.shop.count` keeps working
(lower steps only make the next price cheaper); `profile.cradles.unlocked` rises through `applyCityUnlocks` on load.

---

## 7. Model assumptions and what is not modelled

Assumptions (all are inputs, not game code):
- Sessions: opening = one 60-min first session; 10 min/day at 19:00; 2 x 20 min/day at 08:00 and 18:00; 60 min/day at
  19:00. Every day is played (a missed day only adds offline income, capped at 4 h, and cradles keep warming; nothing in
  the proposal punishes it, and the model has no streaks).
- Income = `INCOME_PER_MIN[rarity] x (1 + 0.20 x stars)`; stars approximated from the Home / non-Home mix
  (`eggs8_sim.rate_of`), not from the free-placement geometry (`Footprint.neighbors`). An all-Home city earns no stars.
- Offline: 25 % of the rate for at most 4 h per gap. Cradle eggs warm by wall clock (as `Rules` stores `readyAt`);
  shelf eggs do not warm offline (except the lever).
- Plot capacity = land cells (64 / 80 / 96 / 120 / 150); when full, a better building replaces the weakest (one
  building per cell; free placement's 0.95-cell footprints are treated as one per cell).
- Shop: real 300-s windows, the bit-exact `Shop.luau` hash (`tools/shop_sim.py`) for presence and quantity, per-player
  allowance per window, lifetime ladder, rounding to 5. Each player gets a random window offset.
- Player policy = `eggs8_sim.py`'s "sensible climber" (buys a never-bought row as soon as it is in stock and affordable
  or saves for it when <= 10 min away; buys the top in-stock open row when the wallet holds 3x its price; otherwise best
  value per minute of cost; keeps at most cradles + 2 eggs in hand; loads the longest egg at log-off; land when <= 2
  free cells, saving when <= 60 min away). Picks: the rarest missing building of each book, as soon as affordable.
  Buying, loading, hatching and placing take no time. Tutorial: starters placed 15 s and 40 s after join.
- City Level XP mirrors `CityLevel.luau` (first placement, peak, land, theme tiers).

Not modelled: wish coin rewards and wish goals; decor; moving buildings; Neighbor Likes geometry; churn and missed
days; players who never climb (a "cheapest egg only" child); the shelf cap interacting with UI friction; reveal time;
server restarts; any real play data. The "unlucky" p90 / p99 come from the same 5,000-player runs (p99 = the 50th worst
player, so read it as a rough figure; the vault's Wilson-interval advice applies).

---

## 8. Cross-check against the vault (`LihFolk Vault V1/40 Game Math`, read only)

| note | what it says (paraphrased) | what it implies here | status |
|---|---|---|---|
| Probability and Statistics for Designers, section 1 | plan with the 90th and 99th percentile try, not "1 in N"; n = ln(1 - X) / ln(1 - p) | every Celestial rate has its 50 / 90 / 99 % egg count next to it (section 3.2); at the shipped 1 % a 90 % player needs 229 eggs of one kind, which is why the shipped p90 was beyond day 150 | applied |
| same note, section 1 | the fix for a long unlucky tail is a cap (pity), not only a higher base rate, because a higher rate also speeds up the lucky majority | the Celestial pick was cut 120 -> 50 stamps (the cap) AND rates went 1 % -> 4-7 %; the rate rise alone was needed to reach the day 10-14 median, the cap is what makes p99 day 25 instead of "never" | applied, with the trade-off stated (risk 2) |
| same note, section 7 | show the number; visible pity is more honest than hidden pity; never imply a near miss | Shop already returns "about n more eggs" for the cheapest pick (`Shop.view` stamps.pick.eggs); recommend the Book shows the Celestial pick progress too | recommendation |
| same note, section 6 | medians and percentiles, not means, for skewed data | every table reports median / p90 / p99 | applied |
| same note, section 5 | rare rates need large samples; Wilson interval; 3 / n for zero hits | 5,000 players per scenario; p99 is a rough figure (section 7) | applied |
| Big Numbers Precision and Formatting, sections 2 and 5 | integers exact to 2^53; store currency as integers; round once with a stated rule (floor rewards, ceil prices) | WALLET_CAP 999,999 is far below 2^53; prices are integers rounded to 5 by `Shop.price` (nearest, not ceil: harmless, nothing is sold back). Highest reachable price 960,000 | checked |
| same note, section 2 | scale fixed rewards with progress | fixed wish coin rewards (20-40) will feel like nothing at 5-10k coins/min | flagged (risk 6) |
| same note, section 8 | never show a rounded value as affordable when it is not | prices like 960,000 vs a wallet of 959,990 both display "960K": colour Buy from the true comparison | UI note for worker 10 |
| Interpolation Easing and Curves Math, section 1 | every tunable curve is invLerp, clamp, shape, lerp, with its shape named in config; unclamped remaps overflow | the repeat price is a clamped linear ramp: lerp(base, base x (1 + step x stepsMax), clamp(n / stepsMax)); `stepsMax` is the clamp that keeps it under WALLET_CAP | applied |
| Game Math Start Here | reading path for simulator / idle games: Big Numbers, Probability, Interpolation | the three notes above | followed |

Not relevant to this economy and only skimmed: Dot and Cross Products, Rotations and Quaternions, Intersection and
Collision Math (free placement, not economy), Curves in Luau. The notes these link to outside `40 Game Math` (economy
inflation, rarity ladders) were not read: outside the assigned folder.

---

## 9. Ready to apply (copy-paste)

### 9.1 `src/shared/Tuning.luau` (replace the `SHOP`, `SHOP_LADDER` and `THEME_PICK_COST` entries; everything else unchanged)

```lua
	SHOP = { -- free-build pass, worker 11 (docs/ECONOMY_FREEBUILD.md; SIMULATED tuning estimates)
		Suburban = { egg = "suburban", base = 25, chance = 1.00, qty = { 1, 2 }, step = 0.25, stepsMax = 40 },
		Contemporary = { egg = "contemporary", base = 250, chance = 0.85, qty = { 1, 2 }, step = 0.5, stepsMax = 40 },
		Cyberpunk = { egg = "cyberpunk", base = 1500, chance = 0.75, qty = { 1, 2 }, step = 0.5, stepsMax = 40 },
		Victorian = { egg = "victorian", base = 5000, chance = 0.75, qty = { 1, 3 }, step = 0.5, stepsMax = 40 },
		ArtDeco = { egg = "artdeco", base = 20000, chance = 0.55, qty = { 1, 2 }, step = 0.5, stepsMax = 40 },
		Medieval = { egg = "medieval", base = 60000, chance = 0.50, qty = { 1, 2 }, step = 0.5, stepsMax = 30 },
		Japanese = { egg = "japanese", base = 150000, chance = 0.45, qty = { 1, 1 }, step = 0.5, stepsMax = 10 },
		Industrial = { egg = "industrial", base = 300000, chance = 0.40, qty = { 1, 1 }, step = 0.5, stepsMax = 4 },
	},
	SHOP_LADDER = { "Suburban", "Contemporary", "Cyberpunk", "Victorian", "ArtDeco", "Medieval", "Japanese", "Industrial" },
	-- themed blueprint pick costs (stamps of that theme)
	THEME_PICK_COST = { Common = 5, Rare = 10, Legendary = 25, Mythic = 40, Celestial = 50 },
```

Unchanged on purpose: `INCOME_PER_MIN`, `INCOME_STAR_BONUS`, `OFFLINE_INCOME_RATE = 0.25`,
`OFFLINE_INCOME_CAP_SECONDS = 4 * 3600`, `WALLET_CAP`, `SHOP_WINDOW_SECONDS = 300`, `PRICE_ROUND_TO = 5`, `LAND`.

### 9.2 `src/shared/CityLevel.luau` and `src/shared/Config.luau`

```lua
-- CityLevel.luau
local UNLOCKS: { [number]: string } = {
	[2] = "cradle_3", -- the 3rd cradle: Level 2 = both starters placed (numbers only)
	[4] = "cradle_4", -- NEEDS CODE (Rules.applyCityUnlocks, porch, prompts)
	[7] = "cradle_5", -- NEEDS CODE
}
CityLevel.CRADLE3_LEVEL = 2
-- Config.luau
CRADLES_START = 2,
CRADLES_MAX = 5, -- only once the 4th / 5th cradle code lands; keep 3 (and drop [4] / [7] above) until then
```

### 9.3 `src/shared/Eggs.luau`: hatch times and weights (catalogue order, each table sums to 1000)

| egg type | hatchSeconds | firstHatchSeconds | Common (each) | Rare (each) | Legendary (each) | Mythic (each) | Celestial |
|---|---|---|---|---|---|---|---|
| suburban | 120 | 15 | 170 | 63 | 21 | 5 | - |
| contemporary | 180 | 30 | 195 | 95 | 40 | 10 | - |
| cyberpunk | 240 | 45 | 160 | 110 | 60 | 10 | - |
| victorian | 300 | 60 | 215 | 110 | 60 | 40 | 40 |
| artdeco | 360 | 90 | 180 | 120 | 80 | 40 | 40 |
| medieval | 420 | 120 | 145 | 120 | 100 | 50 | 50 |
| japanese | 480 | 150 | 115 | 120 | 115 | 60 | 60 |
| industrial | 600 | 180 | 95 | 120 | 120 | 70 | 70 |

```lua
-- suburban: hatchSeconds = 120, firstHatchSeconds = 15
weights = {
	{ id = "sb_porch_bungalow", weight = 170 }, { id = "sb_cape_cottage", weight = 170 },
	{ id = "sb_maple_ranch", weight = 170 }, { id = "sb_twin_gable", weight = 170 },
	{ id = "sb_foursquare", weight = 63 }, { id = "sb_stone_cottage", weight = 63 },
	{ id = "sb_garden_colonial", weight = 63 }, { id = "sb_dormer_house", weight = 63 },
	{ id = "sb_wraparound", weight = 21 }, { id = "sb_turret_house", weight = 21 },
	{ id = "sb_stonegate_lodge", weight = 21 }, { id = "sb_lantern_estate", weight = 5 },
},
-- contemporary: hatchSeconds = 180, firstHatchSeconds = 30
weights = {
	{ id = "ct_glass_bungalow", weight = 195 }, { id = "ct_cube_house", weight = 195 },
	{ id = "ct_courtyard_home", weight = 195 }, { id = "ct_cantilever_villa", weight = 95 },
	{ id = "ct_skyline_duplex", weight = 95 }, { id = "ct_garden_pavilion", weight = 95 },
	{ id = "ct_terrace_tower", weight = 40 }, { id = "ct_infinity_residence", weight = 40 },
	{ id = "ct_atrium_lofts", weight = 40 }, { id = "ct_skygarden_tower", weight = 10 },
},
-- cyberpunk: hatchSeconds = 240, firstHatchSeconds = 45
weights = {
	{ id = "cy_noodle_bar", weight = 160 }, { id = "cy_capsule_flat", weight = 160 },
	{ id = "cy_arcade_corner", weight = 160 }, { id = "cy_holo_market", weight = 110 },
	{ id = "cy_stack_apartments", weight = 110 }, { id = "cy_neon_garage", weight = 110 },
	{ id = "cy_data_spire", weight = 60 }, { id = "cy_skybridge_block", weight = 60 },
	{ id = "cy_synth_club", weight = 60 }, { id = "cy_arcology_core", weight = 10 },
},
-- victorian: hatchSeconds = 300, firstHatchSeconds = 60
weights = {
	{ id = "vc_painted_cottage", weight = 215 }, { id = "vc_row_house", weight = 215 },
	{ id = "vc_gabled_manor", weight = 110 }, { id = "vc_tea_parlor", weight = 110 },
	{ id = "vc_widow_walk_house", weight = 110 }, { id = "vc_turret_mansion", weight = 60 },
	{ id = "vc_clock_conservatory", weight = 60 }, { id = "vc_raven_tower_house", weight = 40 },
	{ id = "vc_moonlit_manor", weight = 40 }, { id = "vc_star_observatory", weight = 40 },
},
-- artdeco: hatchSeconds = 360, firstHatchSeconds = 90
weights = {
	{ id = "ad_corner_diner", weight = 180 }, { id = "ad_brass_flats", weight = 180 },
	{ id = "ad_cinema_palace", weight = 120 }, { id = "ad_zigzag_apartments", weight = 120 },
	{ id = "ad_sunburst_bank", weight = 120 }, { id = "ad_stepped_tower", weight = 80 },
	{ id = "ad_grand_hotel", weight = 80 }, { id = "ad_sunray_spire", weight = 40 },
	{ id = "ad_golden_terminal", weight = 40 }, { id = "ad_crown_tower", weight = 40 },
},
-- medieval: hatchSeconds = 420, firstHatchSeconds = 120
weights = {
	{ id = "mv_timber_cottage", weight = 145 }, { id = "mv_cobble_bakery", weight = 145 },
	{ id = "mv_blacksmith_forge", weight = 120 }, { id = "mv_market_hall", weight = 120 },
	{ id = "mv_mill_house", weight = 120 }, { id = "mv_guild_tower", weight = 100 },
	{ id = "mv_stone_keep", weight = 100 }, { id = "mv_wizard_spire", weight = 50 },
	{ id = "mv_gatehouse_castle", weight = 50 }, { id = "mv_skyhold_castle", weight = 50 },
},
-- japanese: hatchSeconds = 480, firstHatchSeconds = 150
weights = {
	{ id = "jp_machiya_house", weight = 115 }, { id = "jp_tea_stall", weight = 115 },
	{ id = "jp_bamboo_teahouse", weight = 120 }, { id = "jp_ryokan_inn", weight = 120 },
	{ id = "jp_lantern_shop", weight = 120 }, { id = "jp_garden_villa", weight = 115 },
	{ id = "jp_three_tier_pagoda", weight = 115 }, { id = "jp_blossom_castle", weight = 60 },
	{ id = "jp_lake_pavilion", weight = 60 }, { id = "jp_sky_pagoda", weight = 60 },
},
-- industrial: hatchSeconds = 600, firstHatchSeconds = 180
weights = {
	{ id = "in_brick_workshop", weight = 95 }, { id = "in_loading_dock", weight = 95 },
	{ id = "in_sawtooth_factory", weight = 120 }, { id = "in_water_tower_lofts", weight = 120 },
	{ id = "in_boiler_house", weight = 120 }, { id = "in_gasworks_studio", weight = 120 },
	{ id = "in_concrete_library", weight = 120 }, { id = "in_smokestack_foundry", weight = 70 },
	{ id = "in_crane_yard", weight = 70 }, { id = "in_monolith_powerhouse", weight = 70 },
},
```

---

## 10. Spec expectations that will change

- `src/tests/CatalogSpec.luau`: line ~579 pins suburban `hatch = 300, first = 20` -> 120 / 15; the weight strings
  (~927-937) for suburban and the seven new eggs -> section 9.3; the 200,000-roll count table (~912) for suburban; the
  `THEME_PICK_COST` checks that use the live Tuning (Mythic 40, Celestial 50). The literal test tables (`Tp`, `T2`
  with Mythic 60 / Celestial 120) are fixtures and can stay.
- `src/tests/ShopSpec.luau`: any T_NEW expectation built from the live Tuning (Suburban 25 / step 0.25, qty 1-2; the
  "Suburban price after 4 earlier" = 25 x 2 = 50; stock frequencies in the long-run presence table ~612 change with
  the new chances 1.00 / 0.85 / 0.75 / 0.75 / 0.55 / 0.50 / 0.45 / 0.40). The frozen T_OLD tests do not change.
- `src/tests/CityLevelSpec.luau`: `unlocksBetween(1, 5)` lists cradle_3 AND cradle_4 (was one entry);
  `unlocksBetween(3, 5)` returns cradle_4 (was empty); `CRADLE3_LEVEL` = 2.
- `src/tests/RulesSpec.luau`: "city3: levels 2 and 3 announced once each, cradle_3 once" (cradle now at level 2);
  maple_holder XP raised to `LEVELS[2]` = 40 (the text says 130); cradle unlock counts once 4th / 5th exist.
- `src/tests/SharedSpec.luau`: `CRADLES_START` stays 2; add `CRADLES_MAX` 5 if the code lands.
- `src/tests/EconomySpec.luau`: "the cheapest egg (Suburban, 30)" timeToAfford cases use a literal 30; still valid
  maths, but the comment / label should read 25 (adjacent starters: 63 s instead of 75 s).
- `tools/eggs8_sim.py --check` will report drift against its `SHIPPED_PIN` (it pins the old eight rows); retire it or
  point the "as shipped" checks at `tools/freebuild_sim.py`.
- `docs/ECONOMY_8EGGS.md` section 11 and `QA_Eggs8.opening()` references: first shop egg 1:45 -> 1:32, next egg
  timings shorter.
