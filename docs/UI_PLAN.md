# Hatch a City: first-minute UI build spec

Author: Opus worker (claude-opus-5-5), 2026-11-11. For the engineer building `HACClient/Hud`, `Placement` and `World` UI.
Read `docs/UI_PACK_REVIEW.md` first (API, gotchas, what not to install). Vault sources: Responsive UI, Safe Areas and Insets,
HUD Design, Accessibility, Colour-Blind Safe Design, Readable Text and UI Scale, Motion Sensitivity, LihFolk UI Spec.

## 0. Ground rules

### Orientation: landscape is primary
- Primary viewport: **844 x 390 landscape**. The vault's Responsive UI note lists 844 x 390 as the "primary phone target", tests 667 x 375 as the worst case, and its reference project locks landscape. Roblox phones usually play in landscape.
- **The place is currently `StarterGui.ScreenOrientation = Sensor`, which allows portrait.** Recommendation for the orchestrator: set `LandscapeSensor`. Until that is decided, every element below has a portrait (390 x 844) layout too. Choose the layout with `portrait = viewport.Y > viewport.X`, and re-run it on `Camera.ViewportSize` changes.
- Also test 667 x 375 (it fails first) and a notched 844 x 390 in both landscape directions. Studio phone emulation counts as emulation, not as a physical phone.

### Scale (the most important gotcha)
- The pack sizes everything in 1280 x 720 design pixels, and `AutoScale` defaults to that design. That gives 0.54 at 844 x 390 and 0.31 in portrait, so a 55 px button would draw at 30 px or 17 px. **Never use the default.**
- Use the HUD kit's pattern: zero-size **corner/edge anchor frames**, each with `AutoScale.apply(anchor, { design = Vector2.new(844, 390), min = 1, max = 1.6 })`. On phones (either orientation) this gives scale 1, so **every number in this file is a drawn pixel on a phone**. Desktop 1920 x 1080 gives 1.6.
- Pass `autoScale = false` to `Confirm.ask` and `Hud.new` if they are used, and parent them inside our scaled frames.
- Never put a UIScale on a full-screen `Scale(1,1)` frame: it pulls edge content toward the centre.
- Rules (vault): drawn text >= 12 px (body >= 14 px, titles >= 20 px), **tap targets >= 48 px** (pack `sm` button = 55, `sm` icon button = 59, `sm` slot = 68), gaps >= 8 px, 0 overlaps between interactive objects.

### ScreenGuis (all `ResetOnSpawn = false`, `ZIndexBehavior = Sibling`, `SafeAreaCompatibility = None`, `ScreenInsets` set explicitly)
| Gui | ScreenInsets | DisplayOrder | Holds |
|---|---|---|---|
| `HAC_Hud` | `CoreUISafeInsets` | 10 | Joy/goal card, top-right buttons, storage tray, placement bar |
| `HAC_Modal` | `DeviceSafeInsets` | 20 | Wish Board, hatch reveal, welcome back, settings (Window scrim lives here) |
| `HAC_Coach` | `CoreUISafeInsets` | 30 | Coach line and the screen-space pointer |
| `HAC_World` (Folder in PlayerGui) | n/a | n/a | BillboardGuis (cradle timers, Likes bubbles, world pointer), each with `Adornee` set |

- BillboardGuis that hold a button **must be parented under PlayerGui with `Adornee`** (input does not reach a BillboardGui left in Workspace). Billboard sizes are offsets (screen pixels), no AutoScale.
- Assumed safe areas (verify live with `GuiService:GetInsetArea` and `GuiService.TopbarInset`; never hard-code): landscape notched 844 x 390 gives about 750 x 311 Core-UI-safe and 750 x 369 device-safe (47 px side insets, 21 px bottom, top bar about 58 px, unverified). Portrait 390 x 844 gives about 390 x 705 Core-UI-safe.
- Thumb zones, if default touch controls are on: keep HUD buttons out of bottom-left 190 x 150 (thumbstick) and bottom-right 170 x 150 (jump) in landscape. In portrait keep the bottom 150 px clear. During placement, the Placement module should disable character movement so a drag does not also move the player.
- Popups go through one queue: welcome back, then tutorial coach, then hatch reveal. `Window` allows one modal at a time. **`Confirm.ask` closes any open Window**, so do not use it over the Wish Board.

### Shared visual rules
- Font: pack default `FredokaOne`. Text stroke as the pack does (2.5 to 3, `Palette.Line`). White text on dark or vivid faces.
- Pressable = pack gem (lip and bevel). Read-only = `static = true` chip or badge (no hover).
- `Button:Disable()` has **no re-enable**. For on/off buttons (Place, Claim), build both states once and toggle `.Root.Visible`.
- Family identity is always **icon + word + colour**: Home = house + "Home" + `cyan`; Green = leaf + "Green" + `green`; Shop = shopping bag + "Shop" + `pink`.
- **Rarity cue `RarityTag`** = shape (28 x 28) + word (`Badge.new{ variant = "md", static = true }`, text 15) + colour + (sound on reveal). Never colour alone.
  - Common: **circle** = Frame + `UICorner(0.5, 0)`, `slate`.
  - Uncommon: **diamond** = 22 x 22 Frame rotated 45 degrees, `cyan` (optional image `Ranks/diamond-gold-1.png`, CC0).
  - Rare: **star** = two 22 x 22 squares, one rotated 45 degrees (8-point star), `amber` (optional image `Currency and Items/Golden Star 1st 256px.png`, no licence).
  - Shapes are drawn from primitives, so they never depend on an image. All three get a 3 px `Palette.Line` UIStroke.

## 1. Element specs

Sizes are W x H in drawn px at phone scale 1. Anchors are relative to the Gui's safe area. "L" = landscape 844 x 390, "P" = portrait 390 x 844.

### 1.1 Joy meter + Maple Lane goal card (`HAC_Hud`, top-left)
- Pack parts: `Chip.new{ variant = "sm", static = true, family = "amber", icon = star, text = "Joy 4" }` (51 tall, text 16) on top. Under it, a goal row: `Bar.new{ family = "green", width = 150, value = joy/20 }` (32 tall), the text "Maple Lane" (14) over the bar, and to its right "4/20" (14). Then three 24 x 24 family pips (house, leaf, bag).
- A pip whose family has a placed building gets a 14 px **checkmark** overlay at full opacity. A missing family shows the icon at 50% opacity with **no check**, so this never relies on colour.
- When Maple Lane is done, replace the bar with `Badge.new{ text = "Done", variant = "sm", static = true, family = "green" }` plus a checkmark.
- Size: 232 x 104 (chip 51 + gap 6 + goal row 47). Anchor (0,0), offset (12, 8). Same in L and P. Not tappable.
- Joy changes: `Bar:Set(v, not reducedMotion)`. Chip text is rebuilt only on change (the Chip has no setter, so destroy and rebuild it, as `Hud:SetCurrency` does).

### 1.2 Top-right buttons (`HAC_Hud`)
- `IconButton.new{ variant = "sm", family = "amber", icon = scroll }`, labelled "Wishes", and `IconButton.new{ variant = "sm", family = "slate", icon = settings }`, labelled "Settings". Each is 59 x 59 with a 14 px word under it (column 59 x 77). Horizontal gap 12. Anchor (1,0), offset (-12, 8). Total 130 x 77. Same in L and P.
- `Badge.new{ variant = "sm", static = true, family = "red", text = "2" }` attached with `Badge.attachTo(badge, wishes.Root, "tr")` when wishes are claimable. The number is the second channel.

### 1.3 Storage tray (`HAC_Hud`, bottom centre)
- A container holding a horizontal `ScrollingFrame` (`ScrollingDirection = X`, `AutomaticCanvasSize = X`, padding 12, gap 10). Its items are `Slot.new{ size = "sm", clickable = true, onClick = ... }` (68 x 68, icon 50). Buildings come first, then free decor, with an 8 px divider between.
- Under each slot: a short name in 12-14 px (e.g. "Cottage", "Oak", "Bed"). The count is `Badge sm static "x2"` attached at "tr". The `RarityTag` shape alone (16 x 16) sits inside the slot's bottom-left corner.
- Slot icon: the building's family icon until real thumbnails exist (later, a ViewportFrame of the mesh). Decor slot: the word only (no matching FOLK icon).
- L: 360 x 100, anchor (0.5, 1), offset (0, -8). It sits between the thumb zones and shows 4 slots plus scroll.
- P: 366 x 100, anchor (0.5, 1), offset (0, -160), above the thumb zone.
- Collapsed state (storage empty, or the player closes it): one `IconButton sm` with a box icon, labelled "Storage", plus a count badge, at the same anchor. During the tutorial the tray is forced open.
- Tapping a slot enters placement, hides the tray and shows 1.4. Selection is shown with `slot:SetSelected(true)` plus the slot growing (no colour-only cue).

### 1.4 Placement confirm bar (`HAC_Hud`, bottom centre, replaces the tray)
- Order left to right: **Cancel** (`IconButton sm`, `red`, cross icon), **Rotate** (`IconButton sm`, `cyan`, rotate icon), **Store** (`IconButton sm`, `violet`, box icon; shown only when moving a building that is already placed), **Place** (`Button.new{ variant = "sm", family = "green", width = 130, icon = checkmark, text = "Place" }`).
- Each icon button has a 14 px word under it ("Cancel", "Rotate", "Store"). The Place button is 130 x 55, vertically centred on the 59 px icons. Gaps 12.
- Size: 343 x 77 with Store, 274 x 77 without. Same anchor and offset as the tray in L and P.
- Touch flow: the finger drags the ghost, which snaps to cells. **Lifting the finger never places.** The ghost stays and the bar stays. Only the Place tap sends `Request("Place"|"Move", ...)`.
- Invalid cell: show a second, prebuilt disabled Place button (slate, flat) instead of the green one, and show a cross badge on the ghost billboard. Valid cell: a check badge on the ghost. This uses shape and word as well as colour.
- Rotate sends nothing to the server until Place (r is part of the payload). Cancel restores the previous state. Store sends `Store{x, z}`.
- Debounce every action button for 0.3 s (pack buttons do not debounce).

### 1.5 Cradle timer billboard (`HAC_World`, one per cradle)
- `BillboardGui`: `Size = UDim2.fromOffset(170, 110)`, `StudsOffsetWorldSpace = (0, 5, 0)`, `AlwaysOnTop = true`, `MaxDistance = 80`, `Active = true`, `Adornee` = the cradle part, parented in PlayerGui.
- Stage word on top: `Badge md static` (text 15), e.g. the World module's stage name ("Resting", "Wobbly", "Ready").
- **Waiting:** `Chip sm static`, clock icon, text "2:35" (mm:ss, 16 px; the longest wait is 30:00). Write the text only when it changes, once a second.
- **Ready:** `Button.new{ variant = "sm", family = "green", icon = egg, text = "Hatch", width = 130 }` (130 x 55) replaces the chip. It sends `Hatch{cradle}`. Keep the eggUid for the idempotent retry and disable the button until the reply arrives.
- **Empty with eggs on the shelf:** `Button sm`, `amber`, "Add egg", which sends `LoadCradle`. **Empty with no eggs:** hide the billboard.
- Layout: badge 41 + gap 6 + action 55 = 102 tall. The same billboard works in L and P (offset pixels).

### 1.6 Hatch reveal (`HAC_Modal`, centred)
- Open with `Window.open(kit, { scrim = true, closeOnScrim = false, animate = not reducedMotion })`.
- Build `Card.new{ variant = L and "md" or "lg", name = building.name, icon = familyIcon, family = familyColour, price = "Place", priceIcon = checkmark, activated = startPlacement }`. md is 200 x 305 with name 19 px; lg is 250 x 384 with name 24 px.
- `RarityTag` overhangs the card's top-left (`Badge.attachTo(..., "tl")` for the word, shape on its left), e.g. star + "Rare".
- Family: `Chip sm static` with family icon and family word ("Home").
- Blueprint line: `Chip sm static`, "Stamp +2" with the family icon (0 stamps for starter eggs, so hide it then).
- Secondary action: `Button sm`, `slate`, "Store", width 130. Closes the reveal and leaves the building in storage.
- L layout: card on the left, a 16 px gap, then a right column (family chip, stamp chip, Store button, bottom-aligned with the card). Group 362 x 317 including the 12 px badge overhang. It fits the 369 px device-safe height.
- P layout: family chip, then card lg, then a row with the stamp chip and Store. 250 wide, 51 + 12 + 384 + 12 + 55 = 514 tall.
- Motion (normal): the egg crack in the world (World module, at most 0.8 s), then the scrim and card pop (Window, 0.16 s). Rare adds a slow ray spin behind the card (one loop, 8 s per turn) and a chime. At most one flash, never full-screen white.
- Motion (reduced): no crack wobble, no pop, no rays. The card appears at once and the scrim fades in 0.12 s. The rarity sound still plays.
- Long names ("Grand Market Hall") must fit at 19 px in 200 px. Check in Play. If not, set `NameLabel.TextWrapped` and give the label 2 lines. Do not use TextScaled.

### 1.7 Wish Board (`HAC_Modal`, opened by "Wishes")
- `Panel.new{ title = "Wishes", family = "amber", width, height }`. Close is `IconButton sm`, `red`, cross, in `panel.Tools`. The selected family's refill timer is a `Chip sm static` with clock icon, "Next 12:30", also in `panel.Tools`. It is shown only while that family has fewer than 2 wishes.
- **Family tabs:** three `Button.new{ variant = "sm", icon = familyIcon, text = "Home"|"Green"|"Shop" }`. The selected tab uses `selected = true` (cyan) and is the larger one. A `Badge sm static` count sits at "tr" when that family has a claimable wish.
- **Wish row** (`Inset.new{ variant = "br", family = "amber" }`):
  - kind icon 36 (neighbor: the target family icon; decor: leaf; joy: star; visit: friend)
  - wish text 16 px, up to 2 lines, from `Wishes.describe`, at most 40 characters
  - reward: 32 px egg icon with the word "Egg" (14 px)
  - Claim: two prebuilt `Button sm` (130 x 55, text "Claim"). The ready one is `green` with a checkmark icon. The not-ready one is disabled `slate`, flat, with no icon, so the state reads by shape and lip and not by colour. Only one is visible at a time.
  - Claim sends `ClaimWish{family, uid}`. On a "shelf full" error, show the coach line "Shelf is full" for 3 s.
- **Empty slot row:** clock icon plus "New wish in 12:30".
- **L:** Panel 600 x 300 (body about 560 x 196). Tabs are a vertical column, each 120 x 55, gap 8 (181 tall). Rows on the right are 424 x 88 each, gap 8. Row columns from the left: pad 12, icon 36, gap 8, text 176, gap 8, reward 64, gap 8, Claim 110.
- **P:** Panel 366 x 560 (body 326 wide). Tabs are a row of 3, each 100 x 55. Rows are 326 x 130: line 1 is icon + text, line 2 is reward on the left and Claim on the right. Rows are stacked with gap 12 and the timer row goes below.

### 1.8 Likes bubble (`HAC_World`, over a building)
- `BillboardGui`: `Size = UDim2.fromOffset(140, 48)`, `StudsOffsetWorldSpace = (0, 7, 0)`, `AlwaysOnTop = true`, `MaxDistance = 60`, `Active = false`, `Adornee` = the building root.
- Plate: Frame with `Palette.Line` at 0.2 transparency, `UICorner` 12. Not a pack gem: it is read-only and must stay cheap.
- Content: one 28 x 28 icon per liked family. A liked family that is satisfied by a touching neighbour gets a 14 px checkmark overlay; unsatisfied ones are at 50% with no check. Then a star icon 24 with the count "2" (18 px). A Rare/wildcard building shows a star shape plus "All".
- Shown for the ghost and its 4 neighbours during placement, for a building tapped in the world, and for 2 s after its star count changes. Hidden otherwise (clutter and cost).

### 1.9 Tutorial pointer + coach line (`HAC_Coach`)
- Coach line: `Chip sm static` with the info icon, one short imperative, at most 28 characters, text 16. Examples: "Tap Hatch!", "Drag your house", "Tap Place", "Put Oak next door", "Claim the wish".
  - L: anchor (0.5, 0), offset (0, 8), max width 340 (fits between the Joy card and the top-right buttons).
  - P: anchor (0.5, 0), offset (0, 124) (under the top rows), max width 366.
- Pointer for UI targets: 56 x 56 hand icon. Targets are found by the CollectionService tag `HAC_TutorialTarget` plus an attribute with the step id, never by hard-coded positions. Set `Active = false` and `Interactable = false` on the pointer so taps go through to the target. The fingertip touches the target's edge and never covers its centre.
- Pointer for world targets (egg, cradle, cell): a separate BillboardGui with the same icon, so no per-frame code is needed.
- Motion: bob 6 px, 0.6 s, Sine InOut, looping tween. Reduced motion: static. Show only during the active tutorial step.
- Fallback if the image is missing: a 20 x 20 rotated square (arrow tip) plus a 3 px ring.

### 1.10 Welcome-back card (`HAC_Modal`)
- `Panel.new{ title = "Welcome back", family = "cyan" }`, L 360 x 290, P 340 x 300.
- Up to two `Chip sm static` rows: egg icon "Eggs ready 2", scroll icon "New wishes 1". Then `Button sm`, `green`, "Let's go", width 200, which closes it.
- No close X: one button, one choice. Open with `Window.open(..., {closeOnScrim = true})`.
- Shown once per join when there is something to report. It is first in the popup queue.

### 1.11 Settings (`HAC_Modal`)
- `Panel.new{ title = "Settings", family = "slate" }`, L 360 x 230, P 340 x 250. Close X in Tools.
- Row (64 tall): icon 40, word 18 ("Less motion"), `Toggle.new{ family = "cyan", on = reduced, changed = onChanged }` on the right.
- **The Toggle is 82 x 44, below 48.** Put an invisible `TextButton` tap pad of 100 x 56 under it. The pad calls `toggle:Set(not toggle:Get(), not reduced)` and then the same handler, because `Set` is not guaranteed to call `changed`.
- The change is sent with `SetSetting{key = "reducedMotion", value}` and applied locally at once.
- Optional second row: "Sounds" (mutes the pack's Sfx pool and our sounds). Stop at two rows for the first playable.

## 2. Icon picks (copy to `rbxasset://HAC/icons/<file>`)

Pick by need. Every path is relative to `ui_inputs\icons\`. "No licence" means the pack README says that folder came with no licence: fine for this local prototype, **must be checked or replaced before any release**. Only `Ranks` and `Keyboard Keys` are CC0 (RhosGFX).

| Need | File | Folder licence |
|---|---|---|
| House / Home family | `Menu and Controls\Blue House 1st 256px.png` | No licence |
| Shop family | `Menu and Controls\Red Shopping Bag 1st 256px.png` | No licence |
| Green family (leaf) | `Currency and Items\Leaf 1st 256px.png` (alt `Clover 1st 256px.png`) | No licence |
| Egg | `Eggs\Egg 1st 256px.png` (hatch moment: `Eggs\Cracked Egg 1st 256px.png`) | No licence |
| Settings | `Menu and Controls\Settings 1 1st 256px.png` | No licence |
| Checkmark | `Menu and Controls\Checkmark 1st 256px.png` | No licence |
| Cross / cancel / close | `Menu and Controls\X X 1st 256px.png` (**not** `Social X X`, which is a social-network logo) | No licence |
| Store (to tray) | `Currency and Items\Box 1st 256px.png`. Do not use a trash can for Store: storing is not deleting. `Menu and Controls\Trash Can 1st 256px.png` only if a real delete ever exists | No licence |
| Question / help | `Menu and Controls\Question Mark 1st 256px.png` | No licence |
| Info (coach line) | `Menu and Controls\Info 1st 256px.png` | No licence |
| Friend / visit | `Menu and Controls\Friend 1st 256px.png` (alt `Location Pin 1st 256px.png`) | No licence |
| Heart reaction | `Currency and Items\Heart 1st 256px.png` | No licence |
| Wave reaction | `Emojis\No Outline Hugging face 256.png` (open waving hands; there is no wave-hand emoji in the pack) | No licence |
| Cozy / wow reactions | `Emojis\No Outline Smiling face with smiling eyes 256.png`, `Emojis\No Outline Star-struck 256.png` | No licence |
| Wishes (scroll) | `Menu and Controls\Scroll 1st 256px.png` | No licence |
| Rotate | `Menu and Controls\Rebirth 1st 256px.png` (two circular arrows) | No licence |
| Timer | `Currency and Items\Clock 1st 256px.png` | No licence |
| Joy star | `Currency and Items\Golden Star 1st 256px.png` | No licence |
| Tutorial hand | `Menu and Controls\Cursor_Hand_Bold.png` (500 x 500) | No licence |
| Uncommon diamond (optional) | `Ranks\diamond-gold-1.png` | **CC0** |

All files were checked to exist (256 x 256 unless noted).

**Local-image fallback.** `rbxasset://HAC/icons/...` resolves only on the dev machine's Studio content folder. **It will not load for other players, on a real phone, or in a published server.** Real players need uploaded ids, which is a later phase. So every icon goes through one helper, `Icon(name, size)`:
- It returns a Frame with an ImageLabel and, behind it, a fallback: the family/action **word** (12-14 px) or a primitive shape (circle, diamond, star, check made of two rotated bars, cross made of two rotated bars).
- It checks `ImageLabel.IsLoaded` after `ContentProvider:PreloadAsync({image})`, wrapped in `pcall`, plus a 3 s timeout, and hides whichever layer is not needed.
- The pack's own `Shared/Icons` ids (Home, Settings, Close, Confirm, Clock, Star, Heart, Friends) are a second option once they are verified loading in Play (unverified now).

## 3. Reduced motion checklist

Source of truth: `reduced = profile.settings.reducedMotion or GuiService.ReducedMotionEnabled`. Listen to both (`GetPropertyChangedSignal`, `StateChanged`) and fire one `Motion.changed` signal. Idle loops must stop mid-session when it turns on.

- [ ] `Window.open(kit, { animate = not reduced })`. `Window.close()` always plays a 0.14 s shrink; accept it or patch `Window` to skip the tween when reduced.
- [ ] `Bar:Set(v, not reduced)`, `Toggle:Set(on, not reduced)`.
- [ ] Gems built while reduced use `shine = false` (no hover sweep). Hover and press scale are short and user-started: allowed.
- [ ] Hatch reveal: no egg wobble, no crack shake, no card pop, no rays. The card appears at once and the whole reveal takes 0.3 s or less. The sound still plays.
- [ ] Tutorial pointer: static, no bob, no pulse.
- [ ] Cradle and egg idle animations (World) stop. The stage changes instantly.
- [ ] Likes bubble: no pop on a star change. It just appears for 2 s.
- [ ] No camera shake or FOV kick on hatch in either mode. At most 2 flashes per second, never full-screen white.
- [ ] Looping tweens use `RepeatCount = -1`, are owned by their window, and are cancelled on close. No per-frame Lua while the HUD is idle. Timers update at 1 Hz and only write on change.

## 4. Colour-blind checklist

- [ ] Rarity: shape + word on every reveal, tray slot and tooltip. Colours rise in lightness: slate, cyan, amber.
- [ ] Families: icon + word everywhere. Avoid cyan vs green as the only difference: icons differ (house vs leaf).
- [ ] Place (green) vs Cancel (red): different icon (check vs cross), word, and position. Never rely on red/green.
- [ ] Claim ready vs not ready: lip + check icon vs flat with no icon, plus colour.
- [ ] Likes satisfied: checkmark overlay vs 50% faded, plus a star count number.
- [ ] Valid vs invalid ghost cell: check vs cross badge, plus tint.
- [ ] Joy and goal: numbers ("4/20") next to the bar. Family pips use check marks.
- [ ] Do a greyscale capture pass of the reveal, Wish Board and placement bar before sign-off.
- [ ] Text contrast: white with a dark stroke on all faces. Body text 14 px or more, labels 12 px or more, drawn. Test with `PreferredTextSize = Largest` (pack buttons measure text when built, so build after reading the setting).

## 5. Ignore in the pack

Do not install or adapt: `Kits/Shop`, `Kits/Trade`, `Kits/Inventory`, `Kits/Stats`, `Kits/Menu`, `Kits/Preview`, `Kits/Boot`, `Kits/Settings` (we build a 1-row settings panel ourselves), `Promo/*`, `Showcase/*`, `Idle/*` (contains an off-platform Discord link), `Field` (free text input; the game is chat-free), `Item`, `Shared/Stage`, `Shared/Animate`, the whole `ShardUIPack` folder, the HUD kit's default vitals (Health/Stamina/Hunger) and currencies (Coins/Gems), and every price, Robux, coin, gift or trade affordance (`Card`'s price is reused only as an action word).

## 6. Build order suggestion

1. Install the subset at `ReplicatedStorage.HAC.ShardUI` (see the review). Keep `Shared/License`. No LocalScripts.
2. Write `HACClient/UI/Scale` (anchor frames + `AutoScale.apply(... design 844 x 390, min 1, max 1.6)`), `UI/Icon` (image + fallback), `UI/Motion` (reduced-motion signal), and `UI/Rarity` (`RarityTag`).
3. Build the HUD (1.1 to 1.4), then the billboards (1.5, 1.8), then the modals (1.6, 1.7, 1.10, 1.11), then the coach (1.9).
4. Verify in Play at 844 x 390, 667 x 375, 390 x 844 and notched profiles. Check drawn tap targets (48 px or more), text (12 px or more), and overlaps (0). Check `ImageLabel.IsLoaded` on a pack Button to settle whether the pack's hosted images load in this universe.
