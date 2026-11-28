# Inventory menu, City Level HUD, land confirm, six-tier rarity, phone layout (T1)

Opus worker T1 (claude-opus-5-5), 2026-11-12. Contract: `docs/THEMES_PASS.md` sections 1, 5, 6, 7, 9. FILES ONLY: no
Studio, no Luau runner. Every pixel below is computed from the code, **not measured** (section 9 lists what to eyeball).

Files: `src/client/Hud.luau`, `src/client/UI.luau`, `src/client/State.luau`, `src/client/HACClient.client.luau`, new
`src/client/Inventory.luau`, `tools/icons.txt`, `tools/check_player_text.py`, this file.

## 1. What changed for the player

- **The bottom tray is gone** (paging arrows, tray slots, tray pointers, the decor "Free" slots). One compact
  **Inventory** button (backpack icon + the word) sits at the bottom centre and opens the Inventory menu.
- **The Eggs button and Eggs shelf dialog are gone**: eggs live in the Inventory's Eggs tab (one path). The top-right
  row is Goals + Settings.
- **City Level replaces City Charm** in the HUD: "City Level n" chip + "12/30 to Level 4" over a bar. A level-up shows
  a banner ("City Level 4!", unlock line such as "New cradle! 3 cradles"). No Charm meter, no family ticks, no Maple
  Lane goal line. Neighbor Likes stay local (World's Likes bubble, stars, lit windows; the wallet's "+n/min").
- **Land**: `Hud.confirmLand(offer)` dialog for T2's "Expand" prompt (price AND area gained, wallet, reason, Buy once).
- **Six rarity tiers** drawn from GUI primitives everywhere rarity is shown (reveal card, Book, Inventory, odds).
- **Themed Books** (Wild West, Modern) with per-rarity pick costs from state.

## 2. Inventory button

| | 844 x 390 landscape | 390 x 844 portrait |
|---|---|---|
| Frame (AnchorPoint 0.5, 1) | `UDim2.new(0.5, 0, 1, -8)` | `UDim2.new(0.5, 0, 1, -160)` |
| Drawn (Pack.Button sm, 150 x 55) | x 347..497, y 323..378 (frame to 382) | x 120..270, y 625..680 (frame to 684) |
| Thumbstick zone (bottom-left 190 x 150) | x 0..190, y 240..390: 157 px clear | x 0..190, y 694..844: 10 px clear (above it) |
| Jump zone (bottom-right 170 x 150) | x 674..844: 177 px clear | y 694..844: above it |
| Left buttons (Book/Plot/Visit/Guests) | x 12..272, y 124..201 | x 12..138, y 124..286 |
| Level card + wallet | x 12..362, y 8..112 | same |
| Cradle prompts | in Prompts' avoid list: a prompt moves aside or hides | same |

Hidden while placing / a building is selected (the placement bars take the spot), on someone else's plot (the
reaction bar takes it), and in portrait while a dialog is open (it would show under a tall dialog). Tutorial target
`inventory`. Badge (top-right corner): green **"New"** when something arrived since the menu was last opened, else a
slate number = eggs waiting while a cradle is free.

## 3. Inventory menu (`src/client/Inventory.luau`)

Built through the HUD's modal helpers (one dialog at a time, scrim, close X 59 x 59, Less motion = no pop).
Opening hides world prompts (`Hud.openModal` -> `Prompts.setSuppressed("dialog", true)`). Turning the phone with the
menu open reopens it in the other layout on the same tab.

| | Landscape | Portrait |
|---|---|---|
| Panel | 660 x 340, lifted 21 px (`modalOffset`), title "Inventory" (min 120 px), egg count chip "2/6" in the header | 366 x 640 |
| Body (computed: panel - 40 wide, - 104 high) | ~620 x 236 | ~326 x 536 |
| Tabs | column x 0..116, Pack sm buttons 116 x 55 with icons, gap 8 | row y 0..59: Eggs 92, Buildings 124, Decor 92 (no icons) |
| Chosen tab | cyan + `SetSelected` + white 3 px bar under it | same |
| Area | x 128..620 (492 x 236) | y 67..536 (326 x 469) |
| Theme chips (only when the tab holds >= 2 themes) | row y 0..52, chips 48 tall, min 56 wide, scroll sideways if wider | same |
| Grid (virtualised ScrollingFrame, touch drag) | y 56..236; 2 columns of 238 x 68, gap 8; ~2.4 rows (5-6 rows of entries) visible | 1 column of 318 x 68; ~5.4 rows visible |
| Cradle choice (egg tapped) | title, "Nearest free" 200 x 55 + Back 100 x 55 at y 28; Warm in 1/2/3 150 x 55 at y 92, captions under | "Cradle 1/2/3" 102 x 55 |

Tabs: **Eggs**, **Buildings**, **Decor** (only when the player has unplaced decor). Default tab on open: the tab with
something new, else Eggs if eggs wait, else Buildings. From a cradle's "Add egg" with 2+ eggs: Eggs tab for THAT cradle
(toast "Pick an egg for cradle 2"; tapping an egg warms it there directly).

Row (68 px tall, the whole row is the tap target): icon 44 at (8, 12) (egg / family icon / leaf for decor); count pill
"x3" top-right (always, also "x1"); name 16 px (shrinks to 13, then "..."); line 2: rarity shape 16 + word (eggs:
"Up to Rare", the best rarity the egg can hatch) and theme glyph 16 + word ("Classic" / "Wild West" / "Modern");
line 3: eggs "Hatches in 45 min" (pale yellow, clock), buildings "<Family> building" (Neighbor Likes family),
decor "Decor". Legendary+ rows get a 3.5 px stroke in the rarity colour (the shape + word stay the cue). A green
"New" pill (word, not a dot) over the icon for what arrived since the last open (local, this session).

Sorting: rarity high -> low, then name, then key. Eggs are stacked by egg type + hatch time (the first random egg of
a family hatches faster, so it is its own row). Empty states: "No eggs waiting. Buy one at the Shop!",
"No buildings in storage. Hatch an egg!", "No decor in storage.", filtered: "Nothing from Wild West here yet."

Actions: building / decor row -> menu closes, `Placement.begin({kind, id})` at once (plot in view). Egg row -> cradle
choice: "Nearest free" (one tap; nearest to the character, else lowest index), or Warm in 1 / 2 / 3, each disabled
(slate, no icon) with a caption: "Free", "Busy 3:12" (1 Hz), "Ready: hatch it", lock + "City Level 3" (from
`state.city.unlocks`, else "Locked for now"). Warming goes through `Hud.warm` (LoadCradle, key "warm"); on success the
menu closes and the toast says "Warming in cradle 2: 45 min". The menu also closes when placement starts from anywhere
and when a hatch card opens (Window holds one dialog).

Virtualisation: fixed rows, a pool of row frames; only visible rows + 2 buffer rows each side exist; a scroll binds
only rows that just came into view; a state push rebinds the visible rows only when the list key (ids, counts, New)
changed. CanvasPosition is read both as design px and as drawn px (PhoneScale and Window's open tween scale the frame);
the union of both windows is bound, so no gap can appear. A tap within 0.2 s of a scroll is ignored (drag != tap).

New bookkeeping: `seen[key]` = count when last opened. Lowered when a count falls (placing), raised by the stored
amount when the same id's placed count fell (Store is not "obtained"). While a hatch reply is out nothing updates (the
hatch hold: a building never shows before its card, here or on the badge).

Data (all guarded): `state.inventory = {eggs = shelf list, buildings = {{id, count, theme, family, rarity}},
decor = {{id, count, owned, placed}}}` (T3, read in `Rules.publicState`). Fallback when absent: `state.shelf`,
`state.storage`, `state.decorStorage` or `state.decorOwned` minus placed `state.decor`. Catalog fields read:
`Buildings.byId[id].{name, theme, rarity, family}`, `Eggs.types[t].{theme, family, weights}`, `Decor.byId[id].{name,
theme, rarity}`; missing fields read as Classic / Common.

## 4. City Level HUD and level-up (Hud)

| | Position (both orientations, scale 1) |
|---|---|
| Level card | (12, 8) 232 x 104 |
| Level chip "City Level 3" (Chip sm amber, star) | (12, 8) 176 x 51, target `city_level` |
| Progress line "12/30 to Level 4" / "Top level!" (14 px) | (14, 60) 230 x 18 |
| Bar (green) | (12, 80) 226 x 32 |
| Wallet chip / "+n/min" | (250, 8) 112 x 51 / (250, 60) 112 x 18 (unchanged) |

Reads `state.city = {level, xp, xpThis, xpNext, nextLevel, unlocks = {{level, id, reached}}}` through
`State.cityLevel(s)` (guarded; older shapes `levelXp/nextXp/maxLevel/progress` also accepted; no `city` = level 1,
"Place buildings to grow"). Level rise: one amber ring off the chip (not under Less motion), bar restarts at once.

Level-up banner (`Hud.celebrateLevel(level, unlock, cradleIndex)`): only on a change between two states of the same
session (a rejoin never celebrates). Landscape 296 x 136 at y 66 (x 274..570), portrait 340 x 136 at y 292. Sunburst +
"City Level 4!" (30 px, fit >= 22), "Your town is growing", unlock line: "New cradle! 3 cradles" when `cradles.unlocked`
rose in the same push (plus `World.celebrateCradle` on that cradle, guarded), a server string `city.unlockText` when
present, else "Keep building!". A cradle unlock with no level change shows the banner titled "New cradle!". The whole
banner is one tap target (dismiss); 5 s (Less motion: 2.5 s, no pop, no Fx). Accent: `fx("maple_lane", own Sign)` +
`sfx("maple_lane")`: the contract's existing celebration name, kept because `qa_static` S1 only allows contract names.
**For T7:** if you add a city-level effect, it is one literal at `Hud.luau` `Hud.celebrateLevel` (and the S1 list).

Coach after the tutorial: "City Level 3! Lovely town" (5 s). City goals: kind captions `joy` -> "Likes" (old saves),
`city_level` -> "Level" (star), `place_more` -> "Build", `pair` uses the family icon + word. The empty board now says
"New goal in 29:12. Meanwhile: hatch, place and grow your City Level!" when every slot is empty (the known ~30 min gap
after the tutorial; the refill timing itself is server/Config).

## 5. Land confirm dialog (for T2)

API: `Hud.confirmLand(offer?) -> boolean` (registered at start: `LandView.setConfirmHandler(function(o)
Hud.confirmLand(o) end)`, guarded). `offer` = `LandView.offer()` (`{level?, price?, gain, coins, canBuy, reason?}`);
nil asks `LandView.offer()` itself. No `level` / `reason == "max_level"` -> toast "Your plot is as big as it gets", no
dialog. `Hud.buyLand()` (the Buy button), `Hud.landOpen()`, `Hud.land` (debug state). Never opens by itself.

| | Landscape 440 x 300 | Portrait 340 x 380 |
|---|---|---|
| Title | "More land" (green panel, close X) | same |
| Line 1 (24 px, fit >= 16) | home icon + "+16 cells  (8 x 10)" (gain from the offer, size from `Tuning.LAND` bounds) | same |
| Chips | "Price" coin chip + "You have" coin chip, two columns | same |
| Status line (15 px) | "Buy 16 more cells?" / "Need 120 more coins, about 3 min" / result | same |
| Buttons | Cancel 120 x 55 (left), Buy 140 x 55 green + coin (right), or flat slate "Buy" when short | same |

Buy: one `LandView.buy(nonce)` per tap (nonce generated once per dialog open; LandView itself re-sends once on a lost
reply with the same nonce). While it is out the button reads "Buying" (disabled). Result in the dialog: "Your plot
grew! +16 cells" (+ toast, `wish_claim` sound, button row becomes Close) or the reason (`reply.friendly`, or "Price is
now 450. Tap Buy again"); after a refusal a fresh offer with a fresh nonce is loaded. The wallet / reason follow state
pushes while open.

## 6. Rarity cues (UI.luau)

`UI.RARITY` = Common circle slate, Uncommon diamond cyan, Rare star amber, **Legendary crown violet, Mythic gem
(hexagon) green, Celestial sunburst (8 points + ring) magenta**, each with `rank`. New primitive shapes in
`UI.shape`: `crown`, `gem` (alias `hexagon`), `sunburst`, and theme glyphs `cottage` / `mesa` / `tower`. Compound shapes
draw a dark copy grown by the outline width under the fill, so they read as one outlined silhouette in greyscale.
Helpers: `UI.rarityTag(r, size, "sm"|"md"|"lg")`, `UI.rarityInline(r, size, textSize, prefix?)`,
`UI.themeInline(theme, size, textSize)`, `UI.rarityRank`, `UI.RARITY_ORDER`, `UI.THEME`, `UI.themeKey/themeWord`,
`UI.eggName(eggType, family?)` ("Sprout egg", "Cozy egg", "Market egg", "Wild West egg", "Modern egg"; starters use
their family's egg name), `UI.raiseZ`.

Reveal card escalation (`Hud.REVEAL_STYLE`, all static unless noted):

| Tier | Tag shape / badge | Name | Frame rings (thickness@pad) | Corners | Motion extras (off with Less motion) |
|---|---|---|---|---|---|
| Common | circle 28 / sm | +0 | none | | |
| Uncommon | diamond 28 / sm | +0 | 4@6 | | |
| Rare | star 40 / md | +2 | 5@6 | | 6 rays, shimmer every 4 s |
| Legendary | crown 44 / md | +3 | 5@6, 3@12 | | 8 rays, shimmer 3.4 s |
| Mythic | gem 48 / lg | +4 | 6@6, 3@12 | 4 gem studs | 10 rays, shimmer 3 s |
| Celestial | sunburst 52 / lg | +5 | 6@6, 3@12, 2@17 | 4 sunburst studs | 12 rays, shimmer 2.6 s |

Rays take the tier's colour. Mythic+: the landscape right column moves 6 px right (140 wide) and the portrait card 6 px
down, so the outer ring clears them. Sounds: Legendary+ reuse `flourish_rare` (no higher Sfx in the contract);
`rarity_ring` Fx gets `{rarity}` for Uncommon+. The stamp meter on the card fills the building's book (family, or theme
for themed buildings) with that book's cost.

Book: tabs Home / Green / Shop + one per theme that has buildings in the catalog (scroll when they do not fit). Themed
books list the theme's buildings (rarity low -> high, always named, shape + word + "30 stamps"); the meter targets the
cheapest unowned pick; Pick -> choose -> Confirm says "Need 18 more stamps" when the choice costs more. Costs: from
`state.books[i].picks` (T3), else `Tuning.THEME_PICK_COST`, else `Config.BLUEPRINT_COST`. Request `BlueprintPick
{book, family = book, id}` (+ `theme` for themed). Odds view for themes reads `state.odds[theme]` and scrolls.

## 7. Tutorial and goals

| Step | Coach line | Pointer |
|---|---|---|
| hatch_cottage / hatch_tree | unchanged; "Sprout egg is warming" (was "Oak egg") | `hatch<i>` |
| place_cottage / place_tree | reveal card open: "Tap Place"; placing: "Drag, then tap Place" / "Put it by the house"; placement cancelled: "Open Inventory", then "Tap your Cottage" / "Tap your Oak" | `reveal_place`, `place`, `inventory`, `inv_cozy_cottage` / `inv_oak_tree` |
| earn_coins, buy_egg | unchanged | `wallet`, shop targets |
| warm_egg | "Open Inventory" -> "Tap your egg" -> "Warm it in a cradle" (or the cradle's own "Add egg" prompt) | `inventory`, `inv_egg`, `warm_inv_near` |
| done | "City Level n! Lovely town" (5 s) | none |

After the tutorial, Store on a reveal card shows "It's in your Inventory" with the hand on the Inventory button (4 s).
No decor step, pointer or string remains. Coach line vs the ghost's Free/Taken chip: while placing in landscape the
line moves into the top strip (centred between the wallet chip and the top-right buttons, measured live); in any
orientation, if the ghost chip still overlaps the line (both top-bar-inset readings tested), the line hides and the
pointer keeps guiding (`Hud.coachGhostYield`).

Renamed tutorial targets (QA scripts): `eggs` -> `inventory`; `warm_shelf<i>` -> `warm_inv<i>` (+ `warm_inv_near`);
`tray_<id>` -> `inv_<id>` (first egg row: `inv_egg`); tabs `inv_tab_<tab>`, chips `inv_chip_<theme|all>`; new
`land_buy`, `city_level`. **T8:** `studio/QA_Neighborhood.luau` (STEP "targets", ~line 1601) looks for buttons under a
`Tray` ancestor: use `inventoryInfo` / `openInventory` and the `inv_<id>` rows instead.

## 8. Tap targets (drawn px at scale 1; the 48 px floor)

| Target | Size | >= 48 |
|---|---|---|
| Inventory button | 150 x 55 | yes |
| Inventory tabs | 116 x 55 (L) / 92-124 x 55 (P) | yes |
| Theme chips | >= 56 x 48 | yes |
| Inventory rows | 238 x 68 (L) / 318 x 68 (P) | yes |
| Nearest free / Back / Warm in i | 200 x 55 / 100 x 55 / 150 x 55 (L), 102 x 55 (P) | yes |
| Dialog close X | 59 x 59 | yes |
| Land Buy / Cancel | 140 x 55 / 120 x 55 | yes |
| Level-up banner (dismiss) | 296 x 136 / 340 x 136 | yes |
| Goals / Settings / Book / Plot / Visit / Guests | 59 x 59 (unchanged) | yes |
| Book tabs / cells (pick mode) / Confirm | 92-120 x 55 / 80 x 92-104 / 116 x 55 | yes |
| Level chip, wallet, count pills, New pills, captions | not tappable | n/a |

What scrolls (touch drag): the Inventory grid (vertical), the theme chip row (sideways, when wider than the area), the
Book tabs (landscape vertical / portrait sideways), the Book's themed cells (landscape sideways / portrait vertical),
the Book odds list.

## 9. Studio-only debug hooks (`LocalPlayer.HAC_ClientDebug:Invoke(cmd, a, b)`, inside the IsStudio block)

| cmd | a, b | returns |
|---|---|---|
| `openInventory` | a = tab (`eggs` / `buildings` / `decor`, default auto), b = `{cradle = i}` | true |
| `inventoryInfo` | | `Inventory.debugInfo()`: open, tab, theme, chooser, cradle, entries, cols, cellW, cellH, activeCells, pooled, canvasH, viewH, area, tabs, hasNew, empty text, lastAction, up to 12 bound rows with drawn rects |
| `inventoryPreview` | a = n fake rows (default 60) | true; Buildings tab with n rows "Preview i (preview)" over 6 rarities x 3 themes; tapping only toasts |
| `rarityPreview` | | true; dialog with the six tags at reveal and list sizes |
| `landConfirm` | a = offer table (optional) | true/false; never buys by itself |
| `levelUp` | a = level, b = unlock words | the banner (display only) |
| `info` | | now also `inventory`, `lastReveal {rank, frames, tag}`, `level {chip, goal}`, `city`, `coachGhostYield`, `land`, `lastCelebration` (the old `trayFirst` / `trayN` are gone) |

## 10. For the lead to eyeball (Play, simulated 844 x 390 and 390 x 844 via `preview`, plus a desktop window)

1. HUD: "City Level n" fits the 176 px chip (Pack Chip auto width excludes the icon); "330/420 to Level 11" fits 230 px.
2. Inventory button at bottom centre clears thumbstick / jump in both orientations; badge "New" / egg number readable.
3. `inventoryPreview 60` in both orientations: smooth drag, no blank rows mid-scroll, nothing leaves the panel,
   `inventoryInfo.activeCells` stays ~10-16 while scrolling, rows legible (13 px lines), chips scroll in portrait.
4. Row line 2 at landscape width 238: "Legendary" + "Wild West" both fit (computed ~170 of 174 px). Watch for clipping.
5. Tap a building row: the menu closes and the ghost appears at once; the coach line sits in the top strip in
   landscape and never on the ghost's Free/Taken chip; portrait: the line hides when the chip is under it.
6. Egg row -> cradle choice: busy countdown ticks, locked cradle says "City Level 3"; Nearest free warms and closes.
7. `rarityPreview`: crown / gem / sunburst read as distinct silhouettes at 16 px and in greyscale.
8. Reveal cards for one Legendary / Mythic / Celestial (`reveal` hook with a themed id): rings, corner studs, larger
   tag, name fit ("Sunstone Observatory"), nothing overlaps the right column / portrait family chip; Less motion: no
   rays / shimmer, everything else shown.
9. Book: 5 tabs scroll; Wild West book shows 8 cells with costs; Confirm reads "Need n more stamps" when short.
10. `landConfirm` (or walk to the Expand prompt): +cells, price, wallet, reason when short; Buy once; result line.
11. Level-up banner (`levelUp 4 "New cradle! 3 cradles"`) in both orientations; toasts draw over it.
12. Old saves: no banner on join; Goals board empty-state line.

## 11. Not verified / for other owners

- Nothing ran. Pack internals assumed as in `docs/UI_PACK_REVIEW.md`: Panel body size (computed `h - 104` when the
  pack gives no offset), Chip label width, `Button:SetSelected`, Badge.attachTo overhang, ScrollingFrame CanvasPosition
  under UIScale (handled by binding both readings).
- Theme icons (`backpack`, `theme_*` in `tools/icons.txt`) are local-only images; the glyph/word fallbacks show for
  real players.
- **T3 (Rules.luau `booksView`)**: it ends with `return view` instead of `return out`, so `state.books` would carry the
  `view` FUNCTION (not sendable). The Book falls back to `Tuning.THEME_PICK_COST`, but please fix.
- **ShopPanel (unowned)**: `eggName` capitalises the egg id, so the themed rows would read "Wildwest egg"; use
  `UI.eggName(offer.egg, fam)` (one line) for "Wild West egg". Its footer/toast still say "shelf" ("Egg on the shelf!
  Warm it in a cradle"); suggest "Egg in your Inventory! Warm it in a cradle".
- **T7 (World.luau)**: the locked cradle prompt still says "Maple Lane" (`World.luau` ~582, fallback panel ~659);
  `State.unlockLevel("cradle_3")` gives the level for "City Level 3".
- Signature / LandView are not initialised by HACClient (their owners start them: Placement starts LandView).
