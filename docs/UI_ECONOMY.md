# UI for the economy pass: compact prompts, coins, egg shop, onboarding (E4)

Opus worker E4 (claude-opus-5-5), 2026-11-12. Contract: `docs/ECONOMY_PASS.md`. Files only: nothing was run in Studio,
so every on-screen number below is computed from the code, **not measured** (section 8 lists what is unverified).

Files: `src/client/Prompts.luau` (new), `src/client/ShopPanel.luau` (new), `src/client/Hud.luau`, `src/client/UI.luau`,
`src/client/State.luau`, `src/client/Placement.luau`, `src/client/HACClient.client.luau`, `tools/icons.txt`.

## 1. The complaint and the fix

"The Hatch and egg buttons look huge when I walk away." The old cradle panels were screen-space pins of a fixed
260 x 130 px, drawn up to 140 studs away and clamped onto the screen edges, so from across the street they were as big
as from the porch and sat on top of everything. They are replaced by **compact world prompts** (`Prompts.luau`):

| Distance from the character | What shows |
|---|---|
| more than 20 studs | nothing |
| 16 to 20 studs | at most a small status chip ("Ready", "Crack 2:31", lock "Maple Lane"), fading out (0.15 s fade; instant with Less motion) |
| up to 16 studs, the NEAREST interactable | its one action button ("Hatch", "Add egg", "Shop") |
| up to 16 studs, any other prompt | its status chip only (never a second button) |

- Nearest choice has 1.5 studs of hysteresis: standing between two cradles 9 studs apart, the button does not flicker.
- Size follows distance, clamped: button 119 x 52 px at 6 studs or closer, 110 x 48 px at 16 studs (HUD scale 1, i.e.
  844 x 390 and 390 x 844), times the HUD phone scale on bigger screens (1.6 max). Never under the 48 px tap target.
- The prompt's bottom edge sits 4 px above a point ABOVE the object (cradles: 4.6 studs over the base, above the egg
  top), so it never covers the egg. It may move left, right or up (at most 140 px) to stay clear of the HUD
  (Charm card, wallet, left buttons, top-right buttons, tray, placement bars, reaction bar, coach line, Maple banner,
  shop guide, and on touch devices the thumbstick 190 x 150 and jump 170 x 150 zones) and inside the Core-UI safe
  area. It never moves down onto its object. With no clear spot it hides. A chip that would touch the button hides.
- Off-screen or behind-camera anchors hide (no edge clamping any more).
- Hidden while placing / Plot view ("build"), while a dialog is open ("dialog"), while a hatch plays ("hatch"),
  and while standing on another player's plot ("visiting").
- Ownership: a prompt with `owner` set shows its action only to that player; anyone else sees at most the status.
- Keyboard: E (gamepad X) activates the focused prompt; a small "E"/"X" cap shows on the button (not on touch).
- Pure world maths (`Camera:WorldToViewportPoint` + distance), so rotated plots need nothing special.

## 2. Prompts API (for E5's World / Boards)

```lua
local Prompts = require(Client.Prompts)
Prompts.register(id, {
  anchor = BasePart | () -> (CFrame | Vector3 | nil),  -- BasePart: 0.5 studs above its top face; function: the point the
                                                      -- prompt's bottom-centre sits on (put it ABOVE the object)
  kind = "cradle" | "shop" | "board" | ...,
  range = number?,                                    -- default 16 (PROMPT_RANGE); the 4-stud fade follows it
  owner = number | () -> number?,                     -- optional UserId; others get no action
  getState = () -> {status: string?, action: string?, icon: string?, enabled: boolean?, timer: number?, target: string?}?,
  onActivate = () -> (),                              -- called in its own thread, 0.4 s debounce
})                                                    -- same id again = replace
Prompts.unregister(id)
Prompts.setSuppressed(reason, on)                     -- any reason on = everything hidden at once
Prompts.setAvoidProvider(fn)                          -- Hud: GuiObjects to keep clear of
Prompts.distance(id) -> number?                       -- live, works while suppressed (ShopPanel walk-away)
Prompts.anchorOf(kind) -> Vector3?                    -- e.g. the shop point for the tutorial arrow
Prompts.lastActivated() -> (id?, kind?)
Prompts.debugInfo() -> {focus, suppressed, scale, safe, config, entries = {{id, kind, dist, shown, interactive,
                        alpha, k, status, action, canAct, drawn = {x,y,w,h}, button = {w,h}}}}
-- pure, no services (QA can assert them):
Prompts.decide(dist, focused, hudScale) -> {visible, interactive, alpha, k, w?, h}
Prompts.pickFocus({{id, dist}}, currentId) -> id?
Prompts.place({x,y,w,h}, avoidRects, safeRect, maxShift?) -> (x, y) | nil
Prompts.CONFIG  -- PROMPT_RANGE 16, FADE_END 20, NEAR 6, HYST 1.5, BUTTON_W/H 126 x 55 (design), K_NEAR 52/55,
                -- K_FAR 48/55, CHIP_H 30, CHIP_K 1 -> 0.85, GAP 4, MAX_SHIFT 140, FADE_SECONDS 0.15, EVAL_SECONDS 0.1
```

getState: `nil` hides the prompt. `action` + `enabled ~= false` makes it interactable. `status` (+ `timer` as m:ss,
+ `icon`, default clock with a timer) is the chip. `target` is the tutorial pointer tag put on the button; for kinds
other than "cradle" it defaults to the kind (the shop button is found as `"shop"`). `icon` is a `UI.ICON` key.

Cost: one RenderStepped connection while anything is registered; states and distances 10 times a second; per frame
only the shown prompts (normally 1-3) are projected and placed.

## 3. Coins

### 3.1 Wallet chip
- Static Chip (amber, coin icon + number) beside the City Charm meter, inside the Charm card so it scales with it:
  card-local x 238..350, y 0..51; screen x 250..362, y 8..59 at scale 1, the same in both orientations. Under it,
  "+n/min" (13 px, x 238..350, y 52..70). Tutorial target `wallet`.
- Numbers: 0..9999 as is, then `12.3K`, `123K`, `1.2M` (`UI.shortNumber`, never rounds up).
- Count-up (0.3-0.8 s) when coins rise; a purchase or Less motion sets the number at once.
- The coach line moved from the top centre to **y 92 in landscape** (centred +64 px, right of the left button row,
  under the top-right buttons), because the top strip now holds the wallet. Portrait unchanged (y 290).

### 3.2 Coin pops
On an income tick (state push where `coins` rose by at most two ticks' worth of `income.perMinute`, not within 2 s of
a goal claim): one "+n" (coin icon + number, 18 px) over each earning building of the own plot, n = the tick's coins
split by `income.perItem` share (min 1); at most 6, nearest the camera first, only within 90 studs; rises 2.2 studs
and fades in 0.95 s. None under Less motion (the wallet still counts). Purchases never pop (coins go down).

### 3.3 "Not enough coins"
Always words: the shop row says "Need 12 more coins, about 1 min" (or "under a minute"; with no income
"Need 12 more coins. Place buildings to earn"), the Buy button is flat slate with no icon. A refused buy also toasts
`State.friendly` ("Not enough coins yet").

## 4. Shop panel (`ShopPanel.luau`)

- Opens only from the shop prompt (`ShopPanel.open(promptId?)`, called by E5's prompt `onActivate`) or the Studio
  hook; never by itself. Closes when the character is more than 20 studs from that prompt's anchor (4 Hz check).
- Built through the HUD's modal helpers (`ShopPanel.setHost`, called in `Hud.start`): pink Panel "Egg Shop", close X.
- Header (landscape) / first body line (portrait): wallet chip (coin + number), timer chip "Next stock 4:12" from
  `shop.endsAt - State.now()` (server time); "New stock soon" at 0 until the push arrives; "New stock!" for 4 s when
  `shop.window` changes while open (rows rebuild themselves).
- Three rows, always, cheapest first (Green, Home, Shop): egg icon + family icon, "Green egg", second line
  "Hatches in 5 min" (from `offer.hatchSeconds` if the server adds it, else `Eggs.types[offer.egg].hatchSeconds`),
  exact price (coin + number), stock cue icon + words: box "2 left" / cross "Sold out" (personal limit) / clock
  "Not today" (family absent this window), and Buy.
- Buy (106 x 55): green with a coin icon when it would succeed; otherwise flat slate "Buy" and the reason on the second
  line: "Not in this stock", "You bought this stock's eggs", "Need n more coins, about m min", "Shelf full: warm an egg
  first" (same order as `Shop.canBuy`). While the request is out: slate "Buying"; nothing else can be bought.
- Request: `BuyEgg{family, price, nonce}` once, key "buy"; a lost reply ("network") re-sends ONCE with the SAME nonce.
  `price_changed`: the row shows "Price is now 35. Tap Buy again" (the state in the reply refreshes the price).
- Success: `wish_claim` sound + 6 small stars out of the Buy button (Less motion: one static star 0.5 s), toast
  "Egg on the shelf! Warm it in a cradle", footer "Green egg on your shelf! Warm it in a cradle" (8 s).
- Footer otherwise: "Eggs go to your shelf. Warm them in a cradle."
- Words checked against the ethics notes: no Robux, no "deal"/"limited"/"hurry", the timer is "Next stock", stock
  numbers and prices are the server's own values.
- Rotating the phone while it is open closes and reopens it in the other layout.

## 5. Onboarding, goals, Visit, welcome back

| Step | Coach line (Tap becomes Click with a mouse) | Pointer |
|---|---|---|
| hatch_cottage / hatch_tree | "Tap Hatch!" (prompt shown) / "Walk to your cradles" (egg ready, prompt not shown) / "Oak egg is warming" | `hatch<i>` (the prompt button) |
| place_cottage / place_tree | "Tap your Cottage" / "Tap your Oak"; while placing "Drag, then tap Place" / "Put it by the house" | tray slot, then `place` |
| earn_coins | "Your town earns coins: 12 / 30" (30 = live Green price) | `wallet` |
| buy_egg | panel open: "Tap Buy"; at the counter: "Tap Shop"; Visit open: "Tap Shop"; else "Walk west to the Shop, or tap Visit" + a "Shop" arrow (over the storefront, or on the screen edge pointing at it; hidden within 20 studs) | `shop_buy_Green` / `shop` / `visit_shop` / `visit` |
| warm_egg | "Tap Eggs", then "Warm it in a cradle" | `eggs`, then `warm_shelf<i>` |
| done | "City Charm n! Lovely town" for 5 s | none |

- No flowerbed step, no decor dependence, tray untouched apart from the two slot pointers.
- City goals (the Wish Board): title "City goals", top-right word "Goals"; reward chip = coin icon + "+20 coins"
  (`wish.reward.coins`); claim toasts "+20 coins!"; the "Shelf full" chip and the `visit` kind UI are gone; the board
  never closes itself (there is no wish tutorial step any more). Coin pops are muted for 2 s after a claim.
- Visit list: Home (only when not on the own plot), **Shop** (`visit_shop`), **Plaza** (`visit_plaza`, trophy icon), then
  players as "Plot n · Name". With no other players: "No neighbours yet. They appear here when they join."
  `Visit{target = "shop" | "plaza" | "home" | userId}`; a refused place target toasts "Can't go there yet. Walk there".
- Reactions: React only (VisitWave and the wave-wish toast removed). Every Mayor reference is gone from my files.
- Welcome back: coin + egg + scroll icons, "+120 coins while you were away" (`away.coins`; "Your town kept growing" when
  0), then "n eggs ready · n new goals". Shown when any of the three is non-zero.
- Egg shelf empty text: "No eggs yet. Buy one at the Shop".

## 6. Phone layouts (drawn px, scale 1)

### 844 x 390 landscape (Core-UI safe area assumed ~750 x 311 on a notched phone, origin under the top bar)
| Element | Position / size |
|---|---|
| Charm card | (12, 8) 232 x 104 (unchanged) |
| Wallet chip / rate | (250, 8) 112 x 51 / (250, 60) 112 x 18 |
| Top-right buttons | right 12, y 8, 201 x 77 (unchanged) |
| Left buttons | (12, 124) 260 x 77 (unchanged) |
| Coach line | top y 92, centred at 50% + 64 px, chip up to 340 wide |
| World prompt button | 119 x 52 (<= 6 studs) .. 110 x 48 (16 studs), above its anchor, nudged off HUD |
| World prompt chip | 30 px tall (text 15) .. 25.5 px (text 12.75), width from text |
| Shop panel | 620 x 320, centred, lifted 25 px (device-safe 369 tall); rows 580 x 58, gap 6; footer 20 |
| Shop row columns | icon 8..48, name/second line 58..254, price 262..354, stock 356..464, Buy 468..574 |
| Visit | 620 wide, 2 columns of 270 x 59 rows |
| Welcome back | 380 x 300 |

### 390 x 844 portrait
| Element | Position / size |
|---|---|
| Wallet chip / rate | (250, 8) 112 x 51 / (250, 60) 112 x 18 (ends x 362 < 378) |
| Coach line | y 290 (unchanged) |
| World prompts | same sizes as landscape; bottom 150 px kept clear on touch |
| Shop panel | 366 x 580; body line 1: wallet (112) left, timer (170) right; rows 326 x 116 (line 1: icon, name, reason/hatch time; line 2: price 8.., stock 104..212, Buy 214..320), gap 8; footer 40 (2 lines) |
| Visit | 330 wide, 1 column of 270 x 59 |
| Welcome back | 340 x 320 |

### Tap targets
| Target | Drawn size at scale 1 | >= 48? |
|---|---|---|
| World prompt button (Hatch / Add egg / Shop) | 119 x 52 near, 110 x 48 at 16 studs | yes (48 is the floor) |
| Shop Buy | 106 x 55 | yes |
| Shop close X | 59 x 59 | yes |
| Visit rows (Home / Shop / Plaza / players) | 270 x 59 | yes |
| City goals Claim | 100 x 55 | yes (unchanged) |
| Wallet chip, coin pops, prompt chips, shop arrow | not tappable | n/a |

## 7. Debug hooks (Studio only, `LocalPlayer.HAC_ClientDebug:Invoke(cmd, a, b)`)

| cmd | a, b | returns |
|---|---|---|
| `promptInfo` | | `Prompts.debugInfo()` (positions, sizes, focus, suppression) |
| `promptDecide` | a = studs, b = `{focused = bool, scale = n}` | the pure decision (assert sizes: e.g. 16 studs focused at scale 1 gives h = 48) |
| `openShop` / `closeShop` | a = prompt id (optional) | true (debug opens never auto-close) |
| `shopInfo` | | rows `{price, left, inStock, reason, words}`, pending, buys, lastErr |
| `visitPreview` | a = n fake rows (default 3) | true; rows read "Plot i · Preview i (preview)" and only toast |
| `coinPops` | a = coins | pops shown now from the real perItem (display only) |
| `wallet` | | `{text, rate, coins, pops}` |
| `info` | | adds `guide` (shop arrow on/off) |

## 8. Manual check list for the lead (Play, both 844 x 390 and 390 x 844, plus a desktop window)

1. Fresh join: the Hatch prompt shows over cradle 1 only, 110-119 px wide; cradle 2 shows a chip "Snug 0:25". Walk
   backwards slowly: at about 16 studs the button turns into a chip, by 20 it is gone. Walk back: it returns. Do the
   same in portrait. Repeat facing away (anchor behind the camera: hidden).
2. Stand between cradle 1 and 2 (both Ready, e.g. `advanceClock`): one Hatch button, no flicker while sidestepping.
3. Rotate the camera so a cradle sits under the top-right buttons / left buttons / tray: the button moves aside or
   hides, never on top of a HUD button. On a touch device: never over the thumbstick or jump zones.
4. Place a building / Plot view / open any dialog / start a hatch: every prompt hides at once and returns after.
5. Visit another player's plot: no prompt from their cradles; your own come back at home.
6. Wallet: "+n/min" right after placing; the number counts up every 5 s with "+n" pops over each building (max 6);
   Settings > Less motion: no pops, number still changes.
7. Tutorial to `buy_egg`: coach "Walk west to the Shop, or tap Visit", the "Shop" arrow points west; Visit > Shop
   teleports; at the counter "Tap Shop"; panel: Green row "Buy" with the pointer, price and "n left" exact.
8. Buy with too few coins (use a debug wallet): the row says how many more and about how long; Buy is flat.
9. Buy twice fast: one egg. Use `netSim` to drop a reply: the panel re-sends once, still one egg.
10. Leave the panel open across a 5-minute boundary: "New stock!" and the rows change. Walk away: it closes.
11. City goals: rewards read "+20 coins"; claim: toast "+20 coins!", no coin pops.
12. Visit list alone in the server: Shop, Plaza and the empty-state line. `visitPreview 4` for long rows.
13. Rejoin after an absence: welcome back shows "+n coins while you were away".
14. From across the street: the "Your plot" tag is below the coach line (E5's D4 fix; with the coach at y 92 in
    landscape the tag sits lower than before, check it still reads).
15. `promptInfo` at 844 x 390: `button.h` between 48 and 52 for any distance up to 16.

Unverified (no Studio run): every pixel above; `Pack.Chip` / `Pack.Button` drawn sizes with the 106/112 widths; the
viewport-to-GUI mapping of the full-screen prompts layer on a notched phone; Pack button text fitting "Add egg" at
126 wide with no icon; whether E5's `coachBottom()` treats the moved coach line as intended.

## 9. For E5 (World / Boards / Game) and E3

Already done in E5's working copy when I checked (World.luau): cradle prompts registered as `cradle1..3` with targets
`hatch<i>` / `warm<i>`, the old panels kept only as a fallback, the D4 tag placement. I removed my own cradle
registration and my D4 code so nothing is done twice. Still needed for my UI:

1. **Boards.luau / storefront**: register the shop prompt, e.g.
   `Prompts.register("shop", {kind = "shop", anchor = <part or function above the counter>, getState = function()
   return {status = "Egg Shop", action = "Shop", icon = "shop", target = "shop"} end, onActivate = function()
   require(Client.ShopPanel).open("shop") end})`. The tutorial looks for target `"shop"` and the guide arrow for
   `Prompts.anchorOf("shop")` (fallback: `Workspace.HAC_World.Shop` bounding box). Boards may register
   `kind = "board"` prompts with a status only (or an action of their own).
2. Keep these World members (Hud calls them): `ownPlot`, `findItem`, `plotAtCharacter`, `cradleRecord` (fields
   `model`, `ready`, `egg`, `cradleArt`), `hatching`, `onHatch` / `onWarm` (Hud sets them), `shortName`, `REACT`,
   `REACT_ORDER`, `emote`, `marker`; optional and guarded: `cameraBehindCharacter`, `celebrateCradle`, `setQuiet`.
3. Placement now suppresses prompts itself (reason "build"); World's "world_quiet" is redundant but harmless.
4. Game: `Visit{target = "shop" | "plaza"}` must move the character (contract; E5's Game already lists them).
5. E3 (Rules, already matching): `coins`, `income.perMinute`, `income.perItem`, `shop = Shop.view`, wish
   `reward.coins`, `away.coins`, the new tutorial steps. Nice to have: `offer.hatchSeconds` (the first random egg of a
   family hatches in 60 s, which `Eggs.types[egg].hatchSeconds` does not know) and a state push at each shop window
   rollover (today the 5 s income tick covers it).
