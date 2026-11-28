# Egg shop notes (E2)

Files: `src/shared/Shop.luau` (pure rules), `src/tests/ShopSpec.luau` (tests), `tools/shop_sim.py` (Python mirror and
simulation). Numbers below come from `python tools/shop_sim.py` (simulation of the hash, not play data). The Python mirror
reads `src/shared/Tuning.luau` directly, so re-run it after any tuning change.

**Status: the Luau has not been run** (no Luau runner here, no Studio for this worker). ShopSpec embeds the Python
numbers (18 raw hashes, 30 lineups, the 10,000-window counts and the price ladder), so the first Studio run of ShopSpec is also
the Luau/Python parity check.

## Interface (for E3 Rules and E4 UI)

| Function | Notes |
|---|---|
| `Shop.windowIndex(now, T)` | `floor(now / 300)`, corrected so `idx*300 <= now < (idx+1)*300` holds exactly |
| `Shop.windowEndsAt(now, T)` | `(idx + 1) * 300`, server time |
| `Shop.families(T)` | every valid family in `T.SHOP`, sorted by base price, then name (Green, Home, Shop). Invalid entries are ignored |
| `Shop.lineup(idx, T)` | `{[family] = {egg, qty}}`; absent families missing; fresh table every call |
| `Shop.price(family, count, T)` | raises on an unknown family (never a free 0) |
| `Shop.priceFor(profile, family, T)` | *added*: the price this profile pays next (reads `shop.count` safely). Use it for `price_changed` |
| `Shop.view(profile, now, T)` | `{window, endsAt, offers}`; every family listed; each offer `{family, egg, price, stock, bought, left, inStock, state}` (`state` is an addition) |
| `Shop.canBuy(profile, family, now, shelfCount, T, Config)` | `(true)` or `(false, err)`; first failure in `Shop.ERRORS` order |
| `Shop.applyPurchase(profile, family, now, T)` | returns the price charged; **raises** `"Shop.applyPurchase refused: <err>"` without touching the profile when anything is wrong |
| `Shop.ERRORS`, `Shop.STATES` | `bad_family, not_in_stock, limit_reached, shelf_full, not_enough_coins` / `in_stock, sold_out, not_this_time` |

Suggested `BuyEgg` order in Rules (E3 owns it; validate first, then mutate, no yields):

1. catchUp (Economy.accrue) has already run, so `coins` is current.
2. `ok, err = Shop.canBuy(profile, p.family, ctx.now, #profile.shelf, Tuning, Config)`; fail with `err`.
3. `if p.price ~= Shop.priceFor(profile, p.family, Tuning) then fail("price_changed")` (nothing charged; the reply carries the
   fresh `shop` view so the panel re-renders). The client price is only a confirmation: the server always charges its own.
4. `price = Shop.applyPurchase(profile, p.family, ctx.now, Tuning)` (cannot raise after step 2 and 3 on the same `now`),
   push `{eggUid = ctx.newUid(), eggType = Tuning.SHOP[family].egg}` onto the shelf, return `grant = true`.

Note for E3: `Rules.isFamily` is hard-coded to the three families. For shop actions validate the family with
`Shop.canBuy` (it reads `Tuning.SHOP`), so themed families next milestone need no Rules change for buying.

Profile shape written by `applyPurchase`: `shop = {window = idx, bought = {[family] = n}, count = {[family] = n}}` with an
entry for every current family (missing or garbage values become 0; entries for families no longer in Tuning are kept as
they are). `coins` decreases by the price; `lifetimeCoins` is never touched.

## Hash design and Luau/Python parity

```
mul32(a, b)   = ((a * bh) mod 2^16) * 2^16 + a * bl   mod 2^32,  where b = bh * 2^16 + bl
fmix32(h)     = h ^= h >> 16; h = mul32(h, 0x85EBCA6B); h ^= h >> 13; h = mul32(h, 0xC2B2AE35); h ^= h >> 16
nameHash(s)   = for each UTF-8 byte: h = (h * 31 + byte) mod 2^32
hash32(i,f,s) = fmix32( fmix32( fmix32(0x2545F491 ^ (i mod 2^32)) ^ nameHash(f) ) ^ s )
presence      = f is the cheapest family  OR  hash32(i, f, 0x68E31DA4) < chance * 2^32
qty           = lo + hash32(i, f, 0xB5297A4D) mod (hi - lo + 1)        (lo >= 1, hi >= lo)
```

Why Luau doubles and Python ints give the same bits:

- Every value is an integer. Inputs to `bit32.bxor` / `bit32.rshift` are always in `[0, 2^32)`: hashes are reduced
  `mod 2^32`, constants are below 2^32, and the index goes through `i mod 2^32` first. Luau's `%` is floored modulo
  (`a - floor(a/b)*b`), like Python's, so a negative index (`-1`) maps to `2^32 - 1` in both (tested). Luau's `bit32` returns
  unsigned results in `[0, 2^32)`, the same as Python's `^` / `>>` on non-negative ints.
- `mul32` never forms the full 64-bit product. With `a < 2^32` and `bh, bl < 2^16`: `a*bh < 2^48`, `a*bl < 2^48`,
  `(a*bh mod 2^16) * 2^16 < 2^32`, so the largest sum is `< 2^48 + 2^32 < 2^49`.
- `nameHash`: `h*31 + 255 < 2^37`.
- **Maximum intermediate value anywhere: below 2^49** (2^53 is the exact-integer limit of a double), so no rounding ever happens.
- `chance * 2^32` is one IEEE multiplication in both languages (same result); comparing it with an integer is exact.
- The price is `base * (1 + step * n)` then `floor(raw / 5 + 0.5) * 5`, the same IEEE operations in the same order in
  both. None of today's ladder values lands on an exact .5 (proved: `30 + 3.6n`, `90 + 10.8n`, `180 + 21.6n` over 5 never
  have fractional part .5 for integer n), so even a 1-ulp difference could not flip a rounding.

Independence checks (200,000 windows): P(Shop in two consecutive windows) = 0.160 (0.4 x 0.4), P(Shop and Home in the same
window) = 0.280 (0.4 x 0.7). Adding a family does not change any other family's stock (each family hashes its own name),
which is tested with a fourth "Starry" family. The shop hash never touches `math.random`, `Random.new` or `ctx.rand`.

## First 20 windows (for comparing with Studio: `Shop.lineup(index, Tuning)`)

`-` = not this time. Index 5981472 is 2026-11-12 00:00:00 UTC (unix 1794441600).

| index | start (unix) | start (UTC) | Green | Home | Shop |
|---|---|---|---|---|---|
| 5981472 | 1794441600 | 00:00 | 3 | - | - |
| 5981473 | 1794441900 | 00:05 | 3 | - | 1 |
| 5981474 | 1794442200 | 00:10 | 2 | 1 | - |
| 5981475 | 1794442500 | 00:15 | 3 | 2 | 1 |
| 5981476 | 1794442800 | 00:20 | 3 | - | - |
| 5981477 | 1794443100 | 00:25 | 2 | - | 1 |
| 5981478 | 1794443400 | 00:30 | 3 | 2 | 1 |
| 5981479 | 1794443700 | 00:35 | 3 | - | - |
| 5981480 | 1794444000 | 00:40 | 3 | 2 | - |
| 5981481 | 1794444300 | 00:45 | 2 | 1 | - |
| 5981482 | 1794444600 | 00:50 | 3 | 2 | 1 |
| 5981483 | 1794444900 | 00:55 | 2 | 1 | 1 |
| 5981484 | 1794445200 | 01:00 | 2 | - | - |
| 5981485 | 1794445500 | 01:05 | 2 | - | 1 |
| 5981486 | 1794445800 | 01:10 | 3 | 1 | - |
| 5981487 | 1794446100 | 01:15 | 3 | - | 1 |
| 5981488 | 1794446400 | 01:20 | 2 | - | - |
| 5981489 | 1794446700 | 01:25 | 3 | 1 | - |
| 5981490 | 1794447000 | 01:30 | 3 | 1 | - |
| 5981491 | 1794447300 | 01:35 | 3 | 2 | 1 |

Windows 0..9 (also in ShopSpec): `2/1/-`, `2/1/1`, `3/1/-`, `2/1/1`, `2/2/1`, `3/1/1`, `2/1/1`, `2/-/-`, `3/2/1`, `3/1/-`.

## Example windows for QA (rare family = Shop / market egg)

| state | index | start (unix) | offset from 5981472 start | lineup |
|---|---|---|---|---|
| rare ABSENT | 5981472 | 1794441600 | +0 s | Green 3, Home -, Shop - |
| rare ABSENT | 5981474 | 1794442200 | +600 s | Green 2, Home 1, Shop - |
| rare PRESENT | 5981473 | 1794441900 | +300 s | Green 3, Home -, Shop 1 |
| rare PRESENT | 5981475 | 1794442500 | +900 s | Green 3, Home 2, Shop 1 |

Home absent: 5981472, 5981473; Home present: 5981474, 5981475. In Studio, use `now = index * 300 + 1` for any of these.

## Presence and supply

| family | chance | observed, 10,000 windows | observed, 1,000,000 windows | mean qty | eggs/h available per player |
|---|---|---|---|---|---|
| Green | 1.00 (+ forced) | 100.00% | 100.000% | 2.50 | 30.0 |
| Home | 0.70 | 69.81% | 69.973% | 1.50 | 12.6 |
| Shop | 0.40 | 39.62% | 40.015% | 1.00 | **4.8** |

Expected Market eggs available per hour per player: 12 windows x 0.40 x 1 = **4.8** (simulated 4.80 over a million windows).
Each player has their own allowance, so one player buying never takes stock from another (no race between players).
Shop absent three windows in a row (15 min): 21.6%; the longest Shop drought in 200,000 windows was 27 windows (2 h 15 min).
Home absent three in a row: 2.7%. Green is never absent.

## Price ladder (lifetime purchases of that family before this one → price)

| n | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15+ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Green (30) | 30 | 35 | 35 | 40 | 45 | 50 | 50 | 55 | 60 | 60 | 65 | 70 | 75 | 75 | 80 | 85 |
| Home (90) | 90 | 100 | 110 | 120 | 135 | 145 | 155 | 165 | 175 | 185 | 200 | 210 | 220 | 230 | 240 | 250 |
| Shop (180) | 180 | 200 | 225 | 245 | 265 | 290 | 310 | 330 | 355 | 375 | 395 | 420 | 440 | 460 | 480 | 505 |

Coins for the first 16 of each: Green 910, Home 2,730, Shop 5,475.

**Flag for Fable (contract wording):** the contract says "price never exceeds 2.8x base". The 2.8x cap holds before
rounding (84 / 252 / 504); rounding to the nearest 5 then gives Green 85 (2.83x) and Shop 505 (2.81x). The code follows
the stated formula exactly (`base x (1 + 0.12 x min(n, 15))`, nearest 5). If the cap must hold after rounding too, the
smallest change is to round the capped step down (Green 80, Shop 500); say so and I will change `Shop.price` and the spec.

## UI states of an offer (E4)

| `state` | condition | words | Buy button |
|---|---|---|---|
| `in_stock` | in this window's lineup and `left > 0` | "n left" | enabled unless `canBuy` fails (shelf full / not enough coins: show that reason) |
| `sold_out` | in the lineup, `left == 0` (this player bought `stock`) | "Sold out" (for you, this window) | disabled, "Back at the next restock" |
| `not_this_time` | not in this window's lineup (`stock == 0`) | "Not today" | disabled |

All three families are always listed. The countdown shows `endsAt - workspace:GetServerTimeNow()`; when it reaches 0 the
client asks for (or receives) fresh state rather than guessing the next lineup. Everything shown is literally true: stock
is per-player and real, the timer is the real rotation, prices only change by the published ladder.

## Abuse analysis

| Attack | What happens |
|---|---|
| Double click / two remotes in one frame | Each BuyEgg is a real purchase. Stopped by the per-player request gate, the client disabling Buy until the reply, and the optional `nonce` (E3). Even if two get through, each one re-runs `canBuy` against the updated profile: the allowance and coins can never go past the limit or below 0. |
| Replay of an old request | Same as above: a replay is a new purchase that must pass `canBuy` now (allowance, coins, shelf); with a remembered `nonce` it returns the first result and charges nothing. |
| Window-edge race (click at 4:59, server handles it at 5:00) | The server uses its own `ctx.now`. If the window rolled, the purchase is judged in the new window (new lineup, allowance 0). If the family is not in the new lineup → `not_in_stock`; nothing charged. The client never decides the window. |
| Price changed between view and buy | The price only moves when this player buys (lifetime count). E3 compares `payload.price` with `Shop.priceFor` → `price_changed`, nothing charged, fresh view sent. The server always charges the server price. |
| Server hop to reset the allowance | `bought` and `window` are saved in the profile, so a new server inside the same window sees the same allowance (tested). Residual risk: a hop between servers whose clocks disagree across a boundary could reset the allowance a window early; the eggs are still paid in full at the ladder price, so this is a few seconds of extra buying, not free value. |
| Clock skew on the client countdown | The client only displays `endsAt` (server time) against `GetServerTimeNow()`; client clock is never sent and never used for stock or price. |
| Forged family / garbage payload | `bad_family` for anything not a valid `Tuning.SHOP` key (nil, numbers, unknown names). |
| Negative or garbage coins in a save | Read as 0 → `not_enough_coins`. `applyPurchase` re-checks and raises before changing anything, so it can never produce negative coins. |
| Garbage `profile.shop` (old saves) | Reads treat it as zero; the first purchase rewrites a clean shape. |
| Predicting future stock | The lineup is deterministic and could be computed ahead from the client. Harmless: it is the same for everyone, the shop is a cozy restock, and nothing is hidden or paid. |

## Unverified

- The Luau has never executed: syntax, strict-mode typing and parity are checked by reading only. Run `ShopSpec` in Studio
  (E6 adds it to `studio/RunTests.luau`); the parity checks will fail loudly if Luau and Python disagree.
- `bit32` behaviour is assumed per the Luau docs (unsigned 32-bit results, inputs reduced mod 2^32); all inputs are already
  in `[0, 2^32)` so no edge of that conversion is relied on.
