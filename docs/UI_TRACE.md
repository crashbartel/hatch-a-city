# UI trace: duplicate words, fallback words, flat coin (assignment 01)

Source screenshots: `docs/reference/freebuild/ui_1_city_goals.png`, `ui_2_goals_settings.png`, `ui_3_hatch_result.webp`,
`ui_4_desktop_hud.webp`. Files only (no Studio run). "pre-fix" line numbers refer to `src/client/UI.luau` before this
pass; all other file:line references are the current files.

## Shared API (use this; workers 02-04 and everyone after)

All in `src/client/UI.luau`. `icon` is always an icon KEY (`"check"`, `"coin"`, `"book"`...), never an image id. A piece
has exactly ONE label, inside it. The icon is optional decoration in front of the word: if it is missing or fails to
load it disappears and the word re-centres; only `coin` and `star` are replaced by a drawn glyph. No component ever
renders a fallback word.

| Function | Use |
|---|---|
| `UI.button{ text, icon?, variant = "sm", family = "cyan", width?, disabled?, selected?, selectedFamily?, shine?, parent?, onClick?, debounce? (s or false), name?, layoutOrder?, position?, target? } -> gem` | Any worded button (HUD shortcut, Claim, Place, Buy...). `gem.Root`, `gem.Label`, `gem:SetSelected(on)`, `gem:Disable()`. `onClick` is debounced (0.3 s default). `target` = tutorial tag. |
| `UI.tab{ ...same as UI.button }` | Alias of `UI.button`; pass `selected = true` for the current tab. One word, no icon needed. |
| `UI.chip{ text, icon?, variant = "sm", family = "slate", color? (default white), width?, onClick? (none = static), parent?, name?, layoutOrder?, position?, target? } -> gem` | Read-only counters / status chips (wallet, timers). |
| `UI.coin(size, props?) -> Frame` | Gold coin: `UI.COIN_IMAGE` (pack Golden Coin when the pack is installed, else `rbxasset://HAC/icons/coin.png`) over a code-drawn coin (dark outline, darker gold rim, gold face, inner ring, stamped diamond, highlight). The drawn coin stays if the image never loads. `UI.icon("coin", n)` is the same. |
| `UI.icon(name, size, props?, onLoaded?) -> Frame` | Standalone icon. Draws a glyph if one exists (`UI.hasGlyph(name)`), else leaves the space empty. `onLoaded(ok)` fires once settled (use it to close up a blank icon's space); the holder gets attribute `IconLoaded`. |
| `UI.pieceWidth(text, withIcon?, variant?, kind? ("button" / "chip")) -> number`, `UI.textWidth(text, px)` | Width the pack gives a button / chip for that text, for row layouts. |
| `UI.guardImage(img, key)` | Only for raw pack pieces you still build yourself; `UI.button` / `UI.chip` call it for you. |
| `UI.iconButtonWithWord` | DEPRECATED. Still builds (square gem + caption) but if the icon fails the caption moves inside the gem. Replace with `UI.button`. |

Glyphs (drawn in code, `UI.shape`): check, cross, star, diamond, hand (pointer), coin, egg / egg_cracked, clock,
home (house), theme_classic, theme_wildwest, theme_modern. Every other key (scroll, settings, friend, heart, book,
backpack, box, info, green, shop, lock, rotate, react_*, arrow_*, pin, trophy) is blank when its image fails.

```lua
-- HUD shortcut: one word inside, no caption, no icon needed
local goals = UI.button({ text = "Goals", family = "amber", parent = f, layoutOrder = 1, name = "Wishes",
	target = "wishes", onClick = function() Hud.openWishes() end })

-- tab: label once
local tab = UI.tab({ text = meta.word, family = meta.color, width = 108, selected = fam == wishFamily,
	parent = holder, name = "Tab_" .. fam, debounce = 0.15, onClick = function() wishFamily = fam end })

-- button with optional decoration: the check hides cleanly if its image is missing
local claimBtn = UI.button({ text = "Claim", icon = "check", family = "green", width = 100, parent = claimBox,
	name = "ClaimOn", target = "claim", onClick = function() task.spawn(claim, fam, wish.uid) end })

-- wallet: always a coin
local wallet = UI.chip({ text = "0", icon = "coin", family = "amber", width = 112, parent = f,
	name = "WalletChip", position = UDim2.fromOffset(238, 0), target = "wallet" })
local c = UI.coin(22) -- standalone coin
```

## Root cause (lead finding: CONFIRMED, with one addition)

1. Every `UI.ICON.*` image is `rbxasset://HAC/icons/<name>.png` (`UI.luau` pre-fix 64-73). That path exists only in the
   running Studio's content folder; a Studio update deletes it (FREEBUILD_PASS section 0), and for real players it never
   exists. So the defects below show whenever the image fails: in Studio after a content wipe, and ALWAYS for players.
2. The fallback for a failed icon was a WORD: `FALLBACK_WORD` (pre-fix 359-364: settings "Set", scroll "Wish", friend
   "Pal", heart "Love", backpack "Bag", home "Home", clock "Time", info "!", egg "Egg", ...) built by `fallbackFor`
   (pre-fix 371-382) as a `UI.label` of the word.
3. `UI.guardImage` (pre-fix 416-433) put that word at the pack icon's position, INSIDE pack Buttons / Chips that already
   carry their own `Label` with the real word. The pack also keeps the left padding it reserved for the icon
   (`Button/Button`: `PaddingLeft = padX + icon + gap`; `Chip/Chip` same, plus a dark `Vignette` image), so the pair
   reads "Home Home" with the second word off-centre.
4. Addition: the HUD shortcut buttons have a duplicate even when icons load: `UI.iconButtonWithWord` (pre-fix 841-854)
   ALWAYS adds a caption under the gem (pre-fix 852). Icon failure only swaps the icon for a second word.
5. Coin: `FALLBACK_SHAPE.coin = "circle"` (pre-fix 366) with colour amber (pre-fix 369): one flat disc, no rim or face.

The pack template itself (`ui_inputs/UIPackPlus.rbxm`, `ShardUI/Button`, `Chip`, `IconButton`, `Card`) never adds a
word: a Button / Chip has exactly one `Label` plus an optional `Icon` ImageLabel; IconButton has no label. (Read from
the module sources inside the binary file, parsed to a scratch folder outside the repo; nothing exported to the repo.)

## Per-defect chains

| Defect (screenshot) | Who supplies text 1 | Who supplies text 2 | When |
|---|---|---|---|
| "Wish" in gem + "Goals" under (ui_2, ui_3, ui_4) | `UI.luau` pre-fix 852 caption `opts.word` <- `Hud.luau:558` `word = "Goals"` | `guardImage` pre-fix 851 -> `fallbackFor("scroll")` -> `FALLBACK_WORD.scroll = "Wish"` | caption always; "Wish" when icon fails |
| "Set" / "Settings" | caption <- `Hud.luau:562` | `FALLBACK_WORD.settings = "Set"` | same |
| "Book" / "Book" | caption <- `Hud.luau:570` | `FALLBACK_WORD.book = "Book"` | same |
| "Home" / "Plot" | caption <- `Hud.luau:573` | `FALLBACK_WORD.home = "Home"` | same |
| "Pal" / "Visit" | caption <- `Hud.luau:579` | `FALLBACK_WORD.friend = "Pal"` | same |
| "Love" / "Guests" | caption <- `Hud.luau:582` | `FALLBACK_WORD.heart = "Love"` | same |
| "Bag Inventory" (ui_3, ui_4) | pack `Button.Label` <- `Hud.luau:603` `text = "Inventory"` | `Hud.luau:607` guardImage -> `FALLBACK_WORD.backpack = "Bag"` | icon fails |
| "HomeHome" / "GreenGreen" / "ShopShop" tabs (ui_1) | pack `Button.Label` <- `Hud.luau:902` `text = meta.word` (`UI.FAMILY`, UI.luau 89-93) | `Hud.luau:907` guardImage(`meta.icon` = home / green / shop) -> FALLBACK_WORD | icon fails |
| "Time" over "New goal soon" (ui_1) | `Hud.luau:948` label | `Hud.luau:945` `UI.icon("clock")` -> `FALLBACK_WORD.clock = "Time"` | icon fails |
| "Home Home +10/min" (ui_3) | pack `Chip.Label` <- `Hud.luau:1401-1402` `famText = fam.word .. " +" .. perMin .. "/min"` | `Hud.luau:1405` guardImage(`fam.icon` = "home") -> "Home" | icon fails (the text "Home +10/min" itself is always; contract wants "+10 coins/min") |
| Big "Home" in the card art (ui_3) | none (pack Card only has an Icon ImageLabel in `Thumb`) | `Hud.luau:1362` `icon = UI.ICON[fam.icon]` + `Hud.luau:1365` guardImage -> "Home" sized to the art | icon fails; with icon loaded it is a flat home PNG, never a 3D preview (always a contract gap) |
| Odd check glyph in "Place" (ui_3) | pack `Button.Label` "Place" | `Hud.luau:1377` guardImage("check") -> check shape | icon fails |
| Flat yellow circle coin (ui_3, ui_4) | `Hud.luau:358` wallet Chip `icon = UI.ICON.coin` | `Hud.luau:361` guardImage -> `FALLBACK_SHAPE.coin = "circle"` | icon fails (always for players) |
| "Egg Ready" chips (ui_4) | `Prompts.luau:242` chip label `text` <- `World.luau:611` `status` ("Ready") | `Prompts.luau:232` `UI.icon("egg", 20)` -> `FALLBACK_WORD.egg = "Egg"` | icon fails. The faded "floating" look is by design: non-focused prompts fade between 16 and 20 studs (`Prompts.luau:50-51`, `setAlpha` 250) |
| "! Walk to your cradles" (ui_4) | pack `Chip.Label` <- `Hud.luau:143` | `Hud.luau:148` guardImage("info") -> "!" | icon fails |

## What the fix does (src/client/UI.luau)

- `FALLBACK_WORD` deleted; `fallbackFor` (435) returns a glyph or nil, never a word. New glyphs in `UI.shape` (348-380):
  coin, egg, clock; home maps to the existing house glyph.
- `UI.guardImage` (508): Button / Chip (has a `Label` sibling): hide the icon and its `Vignette`, reset the label's
  `UIPadding.PaddingLeft` to `PaddingRight` so the word is centred; `coin` / `star` get their glyph in the icon's place
  (`KEEP_BESIDE_LABEL`, 433). Card art (`Thumb`): hide only. IconButton: glyph or empty.
- `UI.icon` (452) draws glyph-or-nothing, uses `UI.imageFor` (83), takes `onLoaded`; `UI.coin` (491); `UI.COIN_IMAGE` (80).
- New `UI.button` (1045), `UI.tab` (1075), `UI.chip` (1079), `UI.pieceWidth` / `UI.textWidth` (964-974); pack-less
  stand-in pieces with the same fields.
- `UI.iconButtonWithWord` (1110) kept for old callers; never two words (word moves inside the gem when the icon fails).

Result with NO call-site edits yet: every duplicate in the screenshots is gone ("Goals", "Settings", "Book", "Plot",
"Visit", "Guests" inside their gems; "Inventory", "Home", "Green", "Shop", "Home +10/min" centred; card art blank;
wallet shows a drawn gold coin; "Ready" chip with an egg glyph; clock glyph by "New goal soon"). The call-site edits
below are for the contract's layout (word inside full-size buttons, no captions, sizes) and polish.

## Every call site with the same risk

Legend: B = pack Button + guardImage, C = pack Chip + guardImage, IB = iconButtonWithWord, K = pack Card icon,
I = standalone `UI.icon`. "Before" = render when the image failed, pre-fix. "Now" = after this pass, no edit needed.

| File:line | Kind | Icon key | Own text | Before | Now | Owner / edit needed |
|---|---|---|---|---|---|---|
| Hud 143-148 | C | info | coach line | "! Walk to..." | text centred | 02/05: optional `UI.chip` |
| Hud 307-309 | IconButton | cross | none | cross glyph | cross glyph | none |
| Hud 346-348 | C | star | "City Level n" | star glyph + text | same | none |
| Hud 358-361 | C | coin | wallet number | flat circle | drawn gold coin | 02: see list |
| Hud 438 | I | coin | "+n" | flat circle | coin | 02: `UI.coin(22)` |
| Hud 558, 562 | IB | scroll, settings | Goals, Settings | "Wish"/"Set" + caption | word inside gem, caption hidden | 02: `UI.button` |
| Hud 570, 573, 579, 582 | IB | book, home, friend, heart | Book, Plot, Visit, Guests | word + caption | word inside gem | 02: `UI.button` |
| Hud 603-607 | B | backpack | Inventory | "Bag Inventory" | "Inventory" centred | 02: `UI.button` |
| Hud 720-722 | C | clock | "Next 30:00" | "Time Next..." | centred | 03 optional |
| Hud 833 | I | coin | "+20 coins" | flat circle | coin | 03: `UI.coin(32)` |
| Hud 850-853 | I + caption | KIND_ICON | KIND_WORD | word + caption ("Wish"/"Wish") | glyph or blank + caption | 03: see list |
| Hud 858-861 | B | check | Claim | check glyph | centred | 03 optional |
| Hud 902-907 | B tab | home/green/shop | Home/Green/Shop | "HomeHome" | centred | 03: `UI.tab` |
| Hud 945-948 | I | clock | "New goal soon" | "Time" | clock glyph | 03: align |
| Hud 1362-1366 | K | home/green/shop | card name | big "Home" | blank art | 04: preview |
| Hud 1376-1377 | B (card) | check | Place | check glyph | centred | 04 optional |
| Hud 1402-1405 | C | home/green/shop | "Home +10/min" | "Home Home +10/min" | centred | 04: text |
| Hud 1421-1424 | C | book | "+1 stamp" | "Book +1 stamp" | centred | 04 optional |
| Hud 1434 | I | book | "<Book> Book" | "Book <Book> Book" | blank 22 px | 04: drop icon |
| Hud 1794 | I | settings | "Less motion" | "Set Less motion" | blank 40 px | 03: drop icon |
| Hud 1944 | I | fam.icon | book cell | "Home"/"Green"/"Shop" | house / blank | unassigned |
| Hud 2019-2025 | B tab | fam icon (family books) | Home/Green/Shop | "HomeHome" | centred | unassigned: `UI.tab` |
| Hud 2061-2081, 2110-2115 | B | check | Confirm, Pick | check glyph | centred | none |
| Hud 2090 | I | book | book title | "Book" | blank | unassigned |
| Hud 2256-2258 | I | coin, egg, scroll | welcome | coin circle, "Egg", "Wish" | coin, egg, blank | unassigned |
| Hud 2324 | I | egg / star | toast | "Egg" / star | egg / star | none |
| Hud 2400 | I | hand | pointer | arrow glyph | same | none |
| Hud 2553, 2559 | I | shop, arrow_right | shop hint | "Shop", ">" | blank | unassigned |
| Hud 2784-2789 | B | home/shop/trophy/friend | Home, Shop, Plaza, Plot n | "Home Home", "Shop Shop", "Top Plaza", "Pal Plot" | centred | unassigned |
| Hud 2823 | I | react icon | guestbook word + count | "Hi Wave", "Love Love it" | blank 44 px + word | unassigned: close up the gap (optional) |
| Hud 2887-2892 | B | react_* / heart | Wave, Cozy!, Wow!, Love it | "Hi Wave", "Cozy Cozy!", ... | centred | unassigned |
| Hud 2896-2901 | B | home | Home | "Home Home" | centred | unassigned |
| Hud 3066 | I | home | land title | "Home" | house | none |
| Hud 3081-3084, 3101-3109 | C, B | coin | land price, Buy | flat circle | coin | none |
| Inventory 79 (themeInline copy) | I | theme icon | theme word | theme glyph or "Green"/"Home"... | glyph or blank | 03 |
| Inventory 538 | I | egg / green / family | card art 44 px | "Egg"/"Green"/"Home"... | egg / house / blank | 03 |
| Inventory 572 | I | clock / family | line 3 | "Time"/"Home" + text | glyph or blank 16 px | 03 |
| Inventory 688-697 | B tab | egg/home/green | Eggs, Buildings, Decor | "Egg Eggs", "Home Buildings", "Green Decor" | centred | 03: `UI.tab` |
| Inventory 741 | I | theme icon | theme chip | glyph / word | glyph / blank | 03 |
| Inventory 781-794 | B | egg | Nearest free | "Egg Nearest free" | centred | 03 optional |
| Inventory 825 | I | lock | "Locked" caption | "Lock Locked" | blank 18 px | 03 |
| Inventory 955-958 | C | egg | "0/n" | "Egg 0/n" | centred | 03 optional |
| UI 582 themeInline | I | theme icon | theme word | glyph or word + word | glyph or blank | none (01) |
| ShopPanel 184 | I | theme icons | over the egg | "Green"/"Home"/"Shop"/"Book" | house / blank | 10 |
| ShopPanel 280-292 | C | coin, clock | wallet, "Next stock" | flat circle, "Time Next stock" | coin, centred | 10 optional |
| ShopPanel 483-490 | I | egg | row art | "Egg" (tint lost) | egg glyph (untinted) | 10: tint `Fallback` too |
| ShopPanel 519 | I | coin | price | flat circle | coin | none |
| ShopPanel 527 | I | clock/cross/box | stock word | "Time"/x/"Box" + word | glyph / blank | 10 |
| ShopPanel 545-548 | B | coin | Buy | flat circle | coin | none |
| Prompts 232-243 | I in chip | egg/clock/lock/shop | status | "Egg Ready" | egg glyph + Ready (lock / shop: 32 px gap) | unassigned: use `onLoaded` to drop the pad |
| Prompts 323-331 | B | egg/shop/lock... | Hatch, Shop, Expand | "Egg Hatch", "Shop Shop" | centred | none |
| LandView 495-497 | via Prompts | lock | Expand | "Lock Expand" | centred | none |
| Boards 501 | I | egg | board rows | "Egg" | egg glyph | none |
| Boards 577 | via Prompts | shop | Shop | "Shop Shop" | centred | none |
| Boards 656 | I | star | You | star | star | none |
| World 651-654 | C | clock | timer | "Time 0:00" | centred | none (fallback billboards only) |
| World 655-671 | B | egg | Hatch | "Egg Hatch" | centred | none |
| World 691, 696 | I | lock, hand | cradle | "Lock", arrow | blank, arrow | none |
| World 1461 | I | family icons | plot needs | "Home"/"Green"/"Shop" | house / blank | 08 |
| World 1557 | I | react icon | emote bubble | "Hi"/"Cozy"/"Wow"/"Love" | EMPTY bubble | 08 / unassigned: see list |
| World 1763 | I | home | "Your plot" | "Home Your plot" | house + text | none |
| Placement 1305-1329, 1856-1864 | IB | hand/rotate/box/cross | Move, Rotate, Store, Close, Cancel | glyph or word + caption | word inside gem | 05 / 06: `UI.button` |
| Placement 1675-1682 | B | rotate | Undo | "Turn Undo" | centred | none |
| Placement 1866-1883 | B | check | Place, Done | check glyph | centred | none |
| HatchSequence (all) | none | - | - | no 2D UI pieces | - | none |

## Call-site edits for the next workers (old -> new)

### Worker 02: desktop HUD + coin (`Hud.luau` HUD cards, shortcut row, inventory button)

1. `Hud.luau:558-560` `local wishes, wcol = UI.iconButtonWithWord({ name = "Wishes", icon = "scroll", word = "Goals", family = "amber", onClick = function() Hud.openWishes() end })` + `wcol.LayoutOrder = 1` + `wcol.Parent = f`
   -> `local wishes = UI.button({ name = "Wishes", text = "Goals", family = "amber", parent = f, layoutOrder = 1, onClick = function() Hud.openWishes() end })`
2. `Hud.luau:562-564` same for Settings -> `local settings = UI.button({ name = "Settings", text = "Settings", family = "slate", parent = f, layoutOrder = 3, onClick = function() Hud.openSettings() end })`
3. `Hud.luau:555` TopRight frame `Size = UDim2.fromOffset(59 * 2 + 12, 77)` -> `UDim2.fromOffset(UI.pieceWidth("Goals") + 12 + UI.pieceWidth("Settings"), 59)`.
4. `Hud.luau:570, 573-575, 579, 582` Book / Plot / Visit / Guests: `UI.iconButtonWithWord({ name = X, icon = k, word = W, family = F, onClick = ... })` -> `UI.button({ name = X, text = W, family = F, parent = left, onClick = ... })`; keep the gems (`book`, `plotBtn`, `visit`, `guest`) and use `.Root` wherever the column was used: `bcol/pcol/vcol/gcol` -> `book.Root/plotBtn.Root/visit.Root/guest.Root` (lines 571, 576-577, 580, 583, 587, 589). `el.plotCol` (587, used at 2936) -> `plotBtn.Root`.
5. `Hud.luau:3239-3245` layout: fixed 67 px pitch `UDim2.fromOffset((i - 1) * 67, 0)` / 2 x 2 `((i - 1) % 2) * 67, ((i - 1) // 2) * 85` -> cumulative x from each `col.Size.X.Offset + 8` (rows 59 + 8 tall); `el.left.Size` (3245) from the sums. Also `Hud.luau:576` `pcol.Position = UDim2.fromOffset(67, 0)` -> remove (layout() places it).
6. `Hud.luau:358-361` wallet: `Pack.Chip.new({ text = "0", icon = UI.ICON.coin, ... })` + guardImage -> `UI.chip({ text = "0", icon = "coin", family = "amber", width = 112, parent = f, name = "WalletChip", position = UDim2.fromOffset(238, 0), target = "wallet" })` (drop 359-362). Gives the pack Golden Coin when it loads, drawn coin otherwise. If 02 adds a local coin PNG in `ui_inputs/icons/`, set `UI.COIN_IMAGE` only via a UI.luau change request to 01/Fable.
7. `Hud.luau:603-607` Inventory: `Pack.Button.new({ text = "Inventory", ..., icon = UI.ICON.backpack, ... })` + guardImage -> `UI.button({ text = "Inventory", family = "cyan", width = INV_W, parent = f, name = "OpenInventory", target = "inventory", onClick = function() Hud.openInventory() end })` (no icon; drop 606-608).
8. `Hud.luau:438` `UI.icon("coin", 22)` -> `UI.coin(22)`; the fade loop 456-460 only fades ImageLabels: also fade `Frame.BackgroundTransparency` (and UIStrokes) of `ic:GetDescendants()` so the drawn coin fades with the number.
9. `Hud.luau:143-148` coach chip (if 02 owns it; else 05): optional -> `UI.chip({ text = text, family = "slate", parent = holder })` without the info icon; it is already clean.

### Worker 03: Goals + Settings panels, Inventory

1. `Hud.luau:902-910` tabs: `Pack.Button.new({ text = meta.word, variant = "sm", family = meta.color, width = ..., icon = UI.ICON[meta.icon], parent = holder, onClick = UI.debounce(fn, 0.15) })` + `tab.Root.Name` + guardImage + `SetSelected`
   -> `local tab = UI.tab({ text = meta.word, family = meta.color, width = <same expr>, selected = fam == wishFamily, parent = holder, name = "Tab_" .. fam, debounce = 0.15, onClick = fn })` (drop 906-910). Badge code 918-923 unchanged (`tab.Root`).
2. `Hud.luau:944-948` empty row: align with the rows (same left edge 0 as wish rows, height 56); `UI.icon("clock", 30)` may stay (clock glyph) or go; label Position x 46 matches the icon.
3. `Hud.luau:824` `return "home", "Pal"` -> `return "home", "Neighbors"`; `Hud.luau:826` `KIND_WORD[wish.kind] or "Wish"` -> `KIND_WORD[wish.kind] or "Goal"` (contract bans "Pal" / "Wish" as fallback words).
4. `Hud.luau:850` kind icon: icons scroll / heart / green have no glyph (blank when the image fails): use `UI.icon(iconName, 36, nil, function(ok) ... end)` or `UI.hasGlyph(iconName)` to centre the caption in the 46 px column when blank.
5. `Hud.luau:833` `UI.icon("coin", 32)` -> `UI.coin(32)` (same result, clearer).
6. `Hud.luau:720-722` timer chip -> `UI.chip({ text = "Next 30:00", icon = "clock", width = 150, parent = panel.Tools, layoutOrder = 1 })` (optional).
7. `Hud.luau:858-863` Claim -> `UI.button({ text = "Claim", icon = "check", family = "green", width = 100, parent = claimBox, name = "ClaimOn", target = "claim", onClick = function() task.spawn(claim, fam, wish.uid) end })` (optional).
8. `Hud.luau:1794-1797` Settings row: drop `UI.icon("settings", 40)` (blank when the image fails); label `Position = UDim2.fromOffset(48, 0), Size = UDim2.new(1, -150, 1, 0)` -> `Position = UDim2.fromOffset(0, 0), Size = UDim2.new(1, -102, 1, 0)`.
9. `Inventory.luau:688-697` tabs: `Pack.Button.new({ text = TAB_WORD[t], ..., icon = if portrait then nil else UI.ICON[TAB_ICON[t]], ... })` -> `UI.tab({ text = TAB_WORD[t], family = if sel then "cyan" else "slate", width = width, selected = sel, parent = holder, onClick = fn })`, no icon (drop the guardImage at 697 and the SetSelected block at 699).
10. `Inventory.luau:538, 572, 741, 825, 79`: standalone icons; `green`, `box`, `lock`, `shop`, `book` are blank on failure. Decide per spot: 825 lock 18 px before "Locked" -> drop icon and set `capX = 0`; 572 -> drop the 16 px icon or move Line3 to x 60 when blank (`onLoaded`).
11. `Inventory.luau:781-794` and `955-958`: optional `UI.button` / `UI.chip` rewrite; already clean.

### Worker 04: hatch result card

1. `Hud.luau:1362` `Pack.Card.new({ ..., icon = UI.ICON[fam.icon], ... })` -> `icon = nil`; mount the Preview.luau ViewportFrame in `card.Thumb` (Size 1,1). Drop `1364-1366` (guardImage on `card.Icon`).
2. `Hud.luau:1401-1405` `famText = fam.word .. " +" .. perMin .. "/min"` with `icon = UI.ICON[fam.icon]` ->
   category chip `UI.chip({ text = fam.word, family = fam.color, width = colW, parent = kit.Inner, name = "FamilyChip", position = UDim2.fromOffset(colX, y) })` (optional per contract) and ONE income line `UI.chip({ text = "+" .. perMin .. " coins/min", icon = "coin", family = "amber", width = colW, ... })` (or a `UI.label`). Keep `Hud.lastReveal.perMin`.
3. `Hud.luau:1377` guardImage on the Place button: fine; to drop the check entirely pass `priceIcon = nil` at 1362 and delete 1377.
4. `Hud.luau:1434-1436` meter: `UI.icon("book", 22)` is blank on failure -> delete it and move the label `Position = UDim2.fromOffset(26, 0), Size = UDim2.new(1, -26, 0, 20)` -> `UDim2.fromOffset(0, 0), UDim2.new(1, 0, 0, 20)`.
5. `Hud.luau:1421-1424` stamp chip: optional `UI.chip({ text = ..., icon = "book", family = "violet", ... })`; already clean.

### Not assigned in section 5 (Fable to route; the duplicate words are already gone)

- `World.luau:1557` emote bubble: react icons have no glyph, so a failed image now shows an EMPTY bubble (before: "Hi"/"Cozy"/"Wow"/"Love"). Edit: `UI.icon(meta.icon, 48, nil, function(ok) if not ok then UI.label(meta.word, 14, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1), TextScaled = true, Parent = plate }) end end)` - the word is the bubble's only label, not a duplicate.
- `Prompts.luau:231-246`: when the chip icon is blank (lock, shop), the 32 px pad stays: pass `onLoaded` and reset `e.chipLabel.Position` / `e.chipW` to the 10 px pad when `ok == false` and the key has no glyph (`UI.hasGlyph`).
- `Hud.luau:2019-2025` book tabs -> `UI.tab`; `2784-2789` Visit list, `2887-2901` reaction + Home buttons -> `UI.button` (optional, already clean).
- `Placement.luau:1305-1329, 1856-1864` (workers 05/06): `UI.iconButtonWithWord` -> `UI.button({ name, text = word, family, parent = frame, layoutOrder, onClick })`; `bar.store / cancel / rotate` (1876) then hold gems, use `.Root`.
- `ShopPanel.luau:483-490` (worker 10): the tint only reaches `egg.Image`; also tint `egg:FindFirstChild("Fallback")` descendants named "Egg".

## Unverified

- Nothing was run (no Studio, no Luau compiler). UI.luau was proof-read and checked with a block / bracket balance
  script; undefined names checked by hand.
- Whether the pack Golden Coin (`rbxassetid://83262596133268`) loads for this universe. The pack's 9-slice frames
  render in the screenshots, so pack asset ids do load; the coin is the same uploader. If not, the drawn coin shows.
- Text fit of the deprecated `iconButtonWithWord` word-inside mode ("Settings" in a 59 px gem scales down to ~10-12 px)
  until worker 02 / 05 move to `UI.button`.
- Glyph proportions (coin, egg, clock) at 16-40 px; Gem hover may still tween the hidden icon (invisible, harmless).
