# Placement controls (Suburban pass, worker 9)

Owner files: `src/client/Placement.luau` (rewritten), `src/client/Hud.luau` (surgical), `src/client/State.luau`,
`src/client/HACClient.client.luau`, this file. `UI.luau` is unchanged (its `layoutChanged` already fires on every
viewport change, real or simulated). Contract: `docs/SUBURBAN_PASS.md` sections 3-4. FILES ONLY: nothing here has run in
Studio yet (section 11).

**Milestone 15 (2026-11-21): placing happens in the normal third-person camera.** The passages below that described the
forced overhead "Build view" were rewritten by the fix round FX1 to match the code as it stands (`Placement.luau`,
`PlaceAim.luau`, `PlaceFeedback.luau`; reports `docs/m15/W3_third_person_aim.md`, `W5_place_feedback.md`,
`W6_client_snap.md`, `RV5_third_person_review.md`, `FX1_fix_round.md`). Sections 6, 7, 11 and the fit maths of section 13
are history and still describe the Top view correctly; where an older section says "Build view" or "Plot view", read
"Top view".

## 1. What the player gets

- **Clean snap.** The logical cell and rotation change on the input frame; the ghost model eases there with a critically
  damped spring (~60 ms, no overshoot; rotation ~85 ms). At rest its CFrame is rebuilt from cell + r
  (`World.cellCFrame`), so there is no float drift. The pointer must pass 15% of a cell beyond the current cell's edge
  before the cell changes (no flicker on a border). Ghost, plate and stand-in parts are `CanQuery = false`; the pointer
  ray includes only the plot `Floor` and its `Land` strips (else the floor plane maths), so the ghost never crawls.
- **Readable preview.** A footprint plate on the logical cell (exact, never eased) with an outline (`SelectionBox`), one
  `Highlight` on the ghost (real colours kept, fill 0.7), and the pinned mark `GhostMark`:
  VALID = tick + "Fits" + green edge; BLOCKED = cross + the reason + red edge: "Off your plot", "Buy this land first",
  "Keep the road clear", "Too many decorations. Store some first", or the thing in the way by name: "Too close to the
  Cozy Cottage", "Too close to the Bench", "Too close to the Path" (`Footprint.blockerText`; the server's refusal uses
  the same words). The thing in the way is tinted red and the plate carries a rim (`PlaceFeedback`). Never colour alone. Second line on a free cell: "+2 stars here  +4/min" (Neighbor
  Likes change from `Joy.compute`, income change from `Economy.ratePerMinute`; either part is left out when 0). The
  existing Likes bubbles (ghost + compact neighbours) stay. Star-stage add-ons (`*stage<digit>*` nodes) are hidden on
  the ghost and the stand-in.
- **Stable rotation.** 90-degree steps, `r` 0..3 only; the eased angle is renormalised to `r * 90` at rest. The last
  rotation of a placement is reused for the next placement this session (`Placement.lastRotation`); moves keep the
  building's own rotation.
- **Immediate confirmation (optimistic).** Place turns the ghost (same instance, no flicker) into a solid stand-in at
  the cell, plays the settle at once, and gives control back. The server reply then either swaps in the real model
  (the stand-in goes the frame the real model with the same id, cell and `Rot` exists; if that model arrives while the
  settle still runs it is held hidden until the settle ends, so nothing pops) or refuses (the stand-in lifts 1.2 studs
  in 0.15 s and turns back into the ghost at the same cell and rotation, the reason in words on the mark and as a
  toast; nothing was spent).
- **Continuous placing.** If the Inventory still holds that building (or decor), the next ghost appears 0.15 s after
  Place, same rotation, at the aim point (the mouse pointer, or the aim point of touch and gamepad) when that lies on
  the player's land and nothing stands there. When something does (with a mouse it is the piece just placed) the
  ghost starts on the free spot nearest to it that the player can see, and holds it until the player aims again (the
  mouse moves 4 px, or the aim point moves a cell). With the pointer on a control it starts on the suggested free spot
  ahead of and beside the avatar. The HUD, the placing block and the key lines stay up for the 0.15 s in between
  (`Placement.pendingNext`); a view change (T, the view button) in that gap does not stop the next ghost. It ignores
  Place for its first 0.35 s, and the Place button debounces 0.35 s, so a double tap never places twice.
- **Pick up / move / store / cancel.** Tap or click a placed building: an action bar (Move, Rotate, Store, Close) is
  pinned under it (its top edge on the cell's porch-side edge, clamped on screen). Move hides the original locally (it
  is never removed before the server confirms) and runs the same ghost flow; Cancel / X / Backspace / a right click
  without a drag / gamepad B put it back exactly (pose and rotation; Esc is not bound, it opens Roblox's menu). Rotate
  turns it in place by the mode's step (90 in Snap, 15 in Free): ONE server Move with a local stand-in easing the turn
  over 90 ms. In Snap a small piece that stands on its own slots ends on its slots after the turn (a bench moves by an
  eighth of a cell; four turns bring it back); when that pose does not fit, the turn about the centre is tried. Store
  hides it locally at once, no confirmation for any rarity (it is not destructive). One **Undo** slot for 8 s covers
  the last Store, Move or turn ("Undo store" / "Undo move" / "Undo turn"): a real server Place or Move back to the old
  pose ("Can't undo: something is there now" when it is taken). Decor works the same way. Rotate and Store work
  wherever the tray is open; a Move (and any fresh placement) starts up to 20 studs from the land and porch, so also
  from the front path and the pavement; a ghost out is put back with "Go home to build" when the avatar walks more
  than 24 studs from the land.
- **Camera.** Placing happens in the normal third-person camera (milestone 15). Starting a placement does not change
  the camera type and does not stop the avatar: walking and the thumbstick stay, jumping is off while a ghost is out
  (or the next one is on its way). The ghost is re-aimed every frame (`PlaceAim.step`); the aim ray stops at placed
  items, so pointing at a house puts the ghost ON the house (red, named), never on hidden ground behind it. On touch
  and gamepad the camera's subject point rises 3.5 studs while a ghost is out (`Humanoid.CameraOffset`, eased, given
  back when the ghost goes) and the aim point lies right of the screen's middle, so the ghost is never behind the
  avatar or the badge over its head. The overhead view is the opt-in **Top view** (`Placement.plotView`): the My Plot
  button, the Top view / Walk view button, T, and road painting; it eases in and out over 0.25 s (instant under
  reduced motion), freezes the avatar, hides the touch controls, and has the **Done** button. `Placement.session` is
  true only while continuous placing goes on; an empty hand ends it (the last copy placed, a Move, a cancel). In the
  walk view the HUD, jumping, prompts and residents are then back at once with no Done press; in the Top view the HUD
  stays collapsed with Done up until Done or Walk view. A placement cannot start under an open dialog. The tutorial
  has no session and no linger.

**Fix round 2 (FX3, 2026-11-21, `docs/m15/FX3_fix_round_2.md`).**
- **Start off the land (touch, any start).** When the aim point is not on the player's own land (the camera faces the
  street or the cradles) a fresh ghost starts on a free spot of the land whose middle is on screen (the old "fully
  visible" spot first), else on the nearest free spot with the coach line "Turn toward your plot to see it". It holds
  there (pin "start": no "lost", no aim-cell release) until the player aims on purpose: a tap, a ghost drag, a real
  mouse move, or the aim point coming onto the bought land.
- **Snap / Free.** A fresh placement (Inventory row, reveal card) starts in Snap. Free chosen with G or the button holds
  for that building session (the continuous ghosts after it); an off-lattice Move switches to Free for that move only.
- **Selection.** The selected item carries one outline (`HAC_SelectOutline`, a single AlwaysOnTop Highlight in
  `HAC_ClientFX`, warm wash + yellow line), dropped on every way out of the selection (`closeSelectBar`). The income card
  takes the first spot clear of the touch controls, the HUD and control blocks (`UI.keepOutRects`, the Undo bar
  included), the selected building and its Likes bubble. On a phone held upright the HUD's top rows fold away while
  something is selected. While the action bar is open the Undo bar docks at the bottom edge (upright phone: 110 px up,
  above the Jump button), and the bar keeps stepping round that spot after the Undo goes.
- **Top view.** The next continuous ghost starts beside the piece just placed. The Top view / Walk view button decides
  its spot (corner or beside the placing block) once per stay in the Top view, not per re-frame.
- **Desktop key lines** have a dark backdrop the size of their text; the ghost's card never slides under them.

**Fix round 3 (FX4, 2026-11-21, `docs/m15/FX4_fix_round_3.md`).**
- **Start spot "seen" (Q7b N-R1).** A start spot counts as visible only when the ghost's whole footprint box is on
  screen (12 px in) and clear of the control blocks (placing block, key lines, view button, also before they show),
  every HUD piece and the coach chip (`UI.keepOutRects`, the coin readout among them) and Roblox's drawn touch controls
  (thumbstick ring / pad, Jump button), and the avatar does not hide it (`PlaceAim.spotSeen`; `spotClear`, the first
  tier, now includes it). The FX3 "middle on screen" tier is gone: with no such spot the ghost starts on the nearest
  free spot and the coach says "Turn toward your plot to see it" (also when land shows but the spot is not clear).
- **Walk view after the Top view (N-R3).** A ghost on the bought land keeps its pose with the start pin (`start`,
  `back`): never "lost" off screen; the camera's flight back releases nothing; touch / gamepad release it by a tap, a
  ghost drag or the aim point on the land once the camera rests; a mouse only by a real move. When the camera has
  come to rest with the ghost off screen the coach line says "Turn toward your plot to see it" once.
- **Ghost off screen (N-R7, N-R6).** In the walk view, while the ghost's footprint centre (its logical pose) is off
  the screen, Place is greyed and `Placement.confirm` refuses (button, Enter, click, gamepad A; `lastNoPlace`
  "off_screen", the same coach line), and the ghost's card is hidden instead of clamped under the HUD. The check uses
  the pose of the moment (a click first aims the ghost under the pointer, so a click on visible land is never refused).
  The Top view is unaffected.
- **Likes bubbles (N-R4).** A neighbour's compact Likes bubble (`noStack`) that would lie on the ghost's box hides
  (`UI.ghostRect`, `UI.qaGhostHides`). The ghost's own bubble and the card are unchanged.
- **Margin click (N-R5).** Unchanged rule (first click aims, second places); when the first click leaves a fitting ghost
  whose plate lies under a control block, the line "Click again to place" shows.
- **Selection on a phone (N-R2, N-R8).** The HUD's top rows fold while something is selected on any touch screen (FX3:
  upright only), so the income card finds a spot clear of the building in landscape too. A short still tap in the
  thumbstick zone on a building selects it (no ghost out), like a tap anywhere else.

## 2. State machine

```
            begin (Inventory row / reveal Place / undo-refused)          confirm (valid, armed)
  idle ───────────────────────────────────────────▶ ghost ───────────────────────────────▶ [stand-in: confirming]
   ▲  ▲                                            │ ▲  │                                        │        │
   │  │  cancel / Done / walking away / death      │ │  │ (M15: an empty hand ends the session)  │ reply  │ reply
   │  └────────────────────────────────────────────┘ │  ▼                                        │ ok     │ refused
   │                                  idle again, or the resting Top view (Done) ◀──────┐        ▼        ▼
   │  Done / Walk view                           │   ▲     no copies left, or a Move   │   swapping   refused
   └─────────────────────────────────────────────┘   │ continuous: next ghost 0.15 s   │   (wait real   │ lift 0.15 s
                                                     └─────────────────────────────────┘    model)      ▼
   select (tap a building) ─ Move ─▶ moving (= ghost, mode "move")                            │     back to ghost
                           ─ Rotate ─▶ stand-in (rotateOnly Move) ─▶ settled / refused        ▼     (if no other ghost
                           ─ Store ─▶ hidden ─▶ Undo bar 8 s                               settled   was touched)
```

Milestone 15: the Top view (`Placement.plotView`) is a separate flag any of these states can be in. In the walk view
the box "plot view (Done)" does not exist: after the last copy, a Move or a cancel the state is plain idle (HUD back).
With copies left: `pendingNext` for 0.15 s, then the next ghost (`session` = true in between).

- `Placement.active` = the ghost (`mode` "place" | "move"); stand-ins are separate jobs, so a ghost and several
  confirming stand-ins can coexist. A job: `confirming` (request out) -> `swapping` (reply ok, waiting for the real
  model, at most 5 s) -> `settled`; or `confirming` -> `refused`.
- A refused stand-in becomes the ghost again only if no ghost is out or the out ghost is an untouched continuous one;
  otherwise it just disappears (and a moved original shows again): nothing is lost either way.
- A "network" reply (lost reply) waits up to 1.5 s for the state push to show the placement; if it does, it counts as
  success (no double placement, because each placement sends exactly once).
- Pending cells count as "Taken" for new ghosts and suggestions; pending Place stand-ins count in the Likes preview and
  are subtracted from the Inventory count for continuous placing.

## 3. Timings (`Placement.TIMING`)

| Name | Value | Meaning |
|---|---|---|
| `SNAP_OMEGA` | 80 /s | ghost position spring; 5% of a step left after ~59 ms |
| `ROT_OMEGA` | 55 /s | ghost rotation spring; 5% left after ~86 ms |
| `HYSTERESIS` | 0.15 cell | pointer travel past the current cell's edge before switching |
| `CAMERA_EASE` | 0.25 s | Top view in / out |
| `SETTLE` | 0.25 s | stand-in: drop 0.6 studs (first 40%), then a damped uniform squash (-6%) and rebound |
| `LIFT` | 0.15 s | refused stand-in lifts back |
| `NEXT_GHOST` | 0.15 s | continuous placing delay |
| `ARM` | 0.35 s | a continuous ghost ignores Place this long |
| `SWAP_TIMEOUT` | 5 s | stand-in removed even if the real model never shows |
| `LOST_REPLY_WAIT` | 1.5 s | "network" reply: wait for state |
| `UNDO` | 8 s | the one Undo slot (Store / Move / turn in place) |
| `CONTROL_MARGIN` | 48 px | round a control block: pointer MOVES there never move the ghost |
| `CLICK_EDGE` | 8 px | round a control block: a click this close is the control's; further out it aims and places |
| `TAP_SLOP` / `DRAG_SLOP` | 12 / 8 px | tap vs drag |
| `TAP_TIME` | 0.6 s | tap max duration |

Reduced motion (`UI.Motion.reduced`): ghost moves and turns instantly, no settle, no lift, no camera ease, rotate in
place is instant; Fx gets the reduced flag through its own `init`. Sound: Sfx `building_land` at confirm (same frame as
the stand-in appears).

## 4. Input per device

| Device | Move the ghost | Rotate | Place | Cancel | Other |
|---|---|---|---|---|---|
| Phone / tablet (touch) | the ghost sits at the aim point ahead of the avatar (the screen's middle height, 0.43 of it when the phone is upright (FX3, clear of the "City Lv" badge), right of its centre, with the camera raised 3.5 studs) and follows as the player walks and turns; tap the ground to put it there (it stays until the next tap or drag, or until it would leave the screen or the reach); a drag that begins ON the ghost carries it; any other drag turns the camera. FX3: inside Roblox's thumbstick zone a short still tap also puts the ghost on the tapped ground (a still thumbstick touch walks nothing) and a drag that begins on the ghost there carries it (sunk before the thumbstick sees it: no walking, no camera turn); a drag that begins on empty ground there walks, as before | Rotate button | Place button only (finger-up never places) | Cancel button | two fingers (pinch) never move the ghost; the thumbstick stays, the jump button hides while a ghost is out |
| Desktop (mouse + keys) | the ghost follows the pointer every frame, also while walking or turning the camera, never farther than the reach (24 to 60 studs); it stops at what the pointer is on (a house: the ghost goes onto the house, red); arrow keys step once, camera-relative (up = away from the camera); pointer MOVES within 48 px of a control block never move it (no flick toward the buttons) | R; Shift+R reverse; Rotate button | left click on the land (places what the ghost shows; blocked: the reason as a toast); Enter; Place button. RV6 B1 / FX3: a click within 48 px of a control block (also on the key lines there) places only when the ghost already stands where it points (a click ON the shown ghost); a click there that would move the ghost only aims it (`lastNoPlace` "margin_aim") and the next click places: a click never places where no ghost was shown. A click on the coin readout / toast chip is a click on the land behind it; a click ON a control (or within 8 px of its block) is the control's | X, Backspace, right click (without dragging), Cancel button (Esc is not bound) | G = Snap / Free; T = Top view / Walk view (not behind an open dialog) |
| Gamepad (optional) | aim like touch (the screen's aim point); D-pad steps once, camera-relative | R1; L1 reverse | A | B | Y = Snap / Free; no select, move or store without a pointer |

In the Top view the old rules hold: the avatar stands still, one finger anywhere drags the ghost (it keeps its offset
from the finger), the mouse leads it through its move events, arrows step up = -Z.

Bindings are `ContextActionService` actions (`HAC_PlaceRotate`, `HAC_PlaceCancel`, `HAC_PlaceConfirm`,
`HAC_PlaceStep`, `HAC_PlaceMode`, and `HAC_PlaceTouch` for the touch that carries the ghost) bound only while a ghost is
out, at priority High + 10 (the touch binding + 20). Outside placement: tap / click a building
selects it (unchanged rule: < 12 px, < 0.6 s, not over UI, not during a pinch, not within `suppressTapUntil`).

## 5. API (for Hud, Inventory, World, LandView, QA)

Unchanged and still working: `Placement.active` (fields `mode, kind, id, x, z, r, fromX, fromZ, valid`), `selected`,
`changed`, `toast`, `onPlaced(a, reply)` (now called for every successful Place / Move reply, including recovered lost
replies), `blocked`, `plotView`, `suppressTapUntil`, `landLevel()`, `ownBounds()`, `buildView(on)`, `begin(opts)`,
`togglePlotView(on?)`, `moveTo(x, z)`, `rotate()`, `cancel(silent?)`, `confirm()`, `storeActive()`,
`select(x?, z?)`, `start()`, `bar` (`.frame`, `.placeOn`, `.placeOff`, `.store`, `.cancel`, `.rotate`), pin
`GhostMark` in `HAC_Pins` (Hud's coach line reads it), tutorial targets `place`, `move`.

Changed:
- `confirm()` no longer yields and returns at once (the request runs in its own task). It does nothing on a blocked
  cell except a toast with the reason.
- `selectBar` is now a pin next to the building, created on select and destroyed on deselect (nil otherwise). Its
  `.frame` is in `HAC_Pins`, not in the Hud gui. Buttons: Move (target `move`), Rotate, Store, Close.
- `begin(opts)` takes more fields: `x`, `z` (start cell), `r`, `note` (second mark line), `armDelay`. Without `r` a
  place uses `Placement.lastRotation`.
- `moveTo` accepts cells one cell around `Land.maxBounds` (so QA can show "Locked land" / "Off plot").
- `rotate(dir?)`: `-1` turns back; with no ghost but a selection it rotates the selected building in place.
- `plotView` is only the Top view. `session` is true while continuous placing goes on (a placement left copies to
  place) and false again as soon as the hand is empty; nothing "rests" in the walk view.
- `togglePlotView(nil)` toggles the view only; `togglePlotView(false)` with no ghost also ends the session (Done, a
  visit, a reset). `begin` starts nothing away from home ("Go home to build": more than 20 studs from the land and
  porch for a fresh start, 24 while already placing) and nothing under an open dialog.

New: `Placement.done()`, `rotateSelected(dir?)`, `placeAt(id, x, z, r?, kind?)`, `pickUp(x, z)`, `placeStored(rec)`
(Undo), `showUndo(rec)`, `remaining(kind, id)`, `debugInfo()`, `TIMING`, `lastRotation`, `lastStore`, `doneBar`
(target `build_done`), `dragging`, `session`, `pendingNext`, `syncMode()`, `touchNow()`, `keyHintText()`,
`nudgeScreen(sx, sy)`, `layoutViewBar()`, `viewBar` (targets `top_view`, `walk_view`), `heldModel()`. Module `PlaceAim`
(aim source, reach, pins, start rule, home rules, the camera lift, the touch split), module `PlaceFeedback` (rim, blocker
tint), `Shared.PlaceCheck` (the ghost's verdict, the same code the server's rules are checked against), `UI.keepOut` /
`UI.keepOutRects()` (what Likes bubbles and the ghost's card keep clear of). `State.inFlightCount(prefix?)`. `Hud.collectionLine(s, b, result)`,
`Hud.revealRelayouts`, `Hud.land.relayouts`.

Request keys: Place / Move `"place#<seq>"`, Store `"store#<seq>"` (unique per placement; the old shared `"place"`
key made a second placement "busy" while the first was out).

## 6. What Placement calls in other modules (all guarded)

| Call | Owner | Use | Fallback when absent |
|---|---|---|---|
| `World.onPlaceReply(reply, a)` | #10 | after EVERY successful Place / Move reply (signature routing) | pcall; World's own `onPlaced` hook also calls it (duplicates are harmless by design) |
| `World.cellCFrame / plotOrigin / findItem / showLikes / hideLikes / flashAt / setQuiet / ownPlot` | #10 | geometry, Likes bubbles, prompts quiet | (required, existing) |
| `Fx.has(name)` then `Fx.play("place_settle", cellCFrame, {model, rarity, family, kind, footprint, squashed = true})` | #10 | dust ring at confirm | the built-in squash-and-settle always runs on the stand-in (Placement owns that model); `squashed = true` tells Fx not to animate the model itself |
| `Fx.play("place_first_<rarity lower>")`, then `"place_first_<Rarity>"` | #10 | first placement of an id, Common / Uncommon (as common) / Rare / Legendary | nothing (Mythic / Celestial use the signature path in World) |
| `Sfx.play("building_land", {family, rarity})` | #10 | soft landing sound at confirm | nothing |
| `Grid.cellToLocal`, `Grid.HALF`, `Grid.CELL_STUDS` (else `Config.CELL_STUDS`), `Grid.unpackBounds / inBoundsFor` | #8 | snapping, hysteresis, plate size | never a hard-coded 8 or 64 |
| `Grid.renderScale(id, kind)` / `Grid.artScale` / `Config.renderScale` / `Config.ART_SCALE` | #8 | ghost / stand-in art scale | first the scale of an already placed copy of that id on the own plot (`Model:GetScale()`), else 1 |
| `Land.bounds`, `Land.maxBounds`, `Land.camera(level, Tuning, portrait)` | #8 | validity words, clamp, Build view | own bounds; the shipped level-1 offsets |
| `Inventory.sources(state)` | #4 | count left for continuous placing (hatch holds applied) | `state.storage` / `state.decorOwned - placed` |
| `Economy.ratePerMinute` | shared | "+n/min" hint | hint shows stars only |

First placement detection: an event `{kind = "first_place"}` or a `city_xp` event with `first = true` / `firstPlace =
true`. Until the server sends that flag, the client counts a `city_xp` event with `gained >= CityLevel.XP.FIRST_PLACE
[rarity]` on an id not seen placed this session (seeded from the first state). Known miss: a Common re-placed to a new
standing peak in a later session (+10 peak XP looks like +10 first-place XP).

### Requests to other workers
- **#4 (Rules / Inventory):** add `first = true` to the `city_xp` event when the gain includes a first placement (or a
  separate `{kind = "first_place", id, rarity}` event). Optional: `state.collection = {[theme] = {have, total}}` (the
  reveal card already falls back to `Buildings.byTheme` + `state.owned`).
- **#8 (Grid / Land):** publish the render-scale function in `docs/GRID_NOTES.md` under one of the names above (or tell
  me the name); Placement already reads `Grid.CELL_STUDS` / `Grid.HALF` at require time, so a switch must happen
  before modules load. Landscape framing: the confirm bar occupies y 305..382 at 844 x 390 and the level-1 plot reaches
  y 344; a Build view that keeps the porch row above y ~300 would keep the bottom cells clear of the buttons.
- **#10 (Fx):** `place_settle` (dust ring, <= 0.35 s, reduced = none; Placement already squashes the stand-in, `opts.
  squashed = true`) and `place_first_common / rare / legendary`; please answer `Fx.has` for them.
- **#12 (QA tools):** `tools/qa_static.py` FX_NAMES will need `place_settle` and `place_first_*` once anyone calls them
  with a literal; Placement calls them through `pcall(Fx.play, name, ...)` so S1 stays green today.

## 7. Phone rotation while a dialog is open (known gap, fixed)

Repro (themes pass, `see2_land_confirm_rotated_while_open_gap.jpg`): open the land dialog (Expand prompt, or hook
`landConfirm`), turn the phone (or `preview` 844 x 390 -> 390 x 844); the dialog keeps the landscape layout until it is
reopened. Same for an open Plot view: the camera keeps the old framing.

Cause: `buildLand` only made a new kit when the dialog was closed ("never while it is open, so Window never holds a
destroyed kit"), and `Placement`'s `layoutChanged` handler only re-framed while a ghost was out (`Placement.active`).

Fix:
- `Hud.layout(portrait)` (runs on every `UI.layoutChanged`): if the land kit is open and was built for the other
  shape, it builds a new kit, opens it with `Hud.openModal(new, {animate = false})` (Window closes the old one), and
  destroys the old kit 0.4 s later. The offer, "Buying" state and result line live in `Hud.land`, so they carry over.
  `Hud.land.relayouts` counts it.
- The reveal card: same pattern through `buildReveal(entry)` with `entry.relayout = true`: same card, no sound, ring,
  stamp flight or open animation again; the closing old kit does not finish the card (its Visible watcher now checks
  `entry.kit == kit`). `Hud.revealRelayouts` counts it.
- Placement: on `layoutChanged`, while the Top view is open, the camera eases to
  `Land.camera(level, portrait)`; the Done button and Undo bar move to their spot for the shape; the confirm bar is
  moved by `Hud.layout`; the action bar and the ghost mark are pins and follow by themselves.
- Inventory (already handled by Hud: reopens on the same tab) and the Wish Board (already rebuilt) are unchanged.
- Not fixed here (Inventory is #4's): rows scrolled out of view still report `Visible` to instance-path clicks.

## 8. Tap targets (drawn px at phone scale 1; Hud gui inside the safe area)

The single-row rectangles below are from before the block layout of section 13 (kept as history). On the emulated
phone today (HUD px; W3's table, unchanged by FX1): placing block (Cancel, Snap, Rotate, Place) 553..741 x 138..323 in
landscape (749 x 331) and 192..380 x 511..696 in portrait (388 x 704); Top view / Walk view button 611..741 x 8..67 and
250..380 x 8..67 (in the portrait Top view 50..180 x 637..696); Done 611..741 x 264..323 and 250..380 x 637..696. The
touch controls are NOT hidden while placing in the walk view (only the jump button is); they hide in the Top view.

844 x 390 (landscape):

| Target | Size | Rect x | Rect y |
|---|---|---|---|
| Cancel (gem) | 59 x 59 | 286..345 | 305..364 |
| Rotate (gem) | 59 x 59 | 357..416 | 305..364 |
| Place | 130 x 55 | 428..558 | 307..362 |
| (move) Cancel / Rotate / Store / Place | 59 / 59 / 59 / 130 | 250..309 / 321..380 / 392..451 / 463..593 | 305..364 |
| Done | 130 x 55 | 702..832 | 323..378 |
| Undo | 120 x 55 | 446..566 | 239..294 |
| Action bar (Move, Rotate, Store, Close) | 4 x 59 x 59, gap 10 | pinned under the building, kept 4 px inside the screen | |

390 x 844 (portrait):

| Target | Size | Rect x | Rect y |
|---|---|---|---|
| Cancel (gem) | 59 x 59 | 59..118 | 743..802 |
| Rotate (gem) | 59 x 59 | 130..189 | 743..802 |
| Place | 130 x 55 | 201..331 | 745..800 |
| (move) Cancel / Rotate / Store / Place | 59 / 59 / 59 / 130 | 23..82 / 94..153 / 165..224 / 236..366 | 743..802 |
| Done | 130 x 55 | 248..378 | 761..816 |
| Undo | 120 x 55 | 219..339 | 553..608 |
| Inventory (Hud, plot view) | 150 x 55 | 120..270 | 629..684 |

Every target is >= 55 px (>= 48 required). The portrait confirm bar moved from 160 px above the bottom to 24 px (the
touch controls are hidden while building, and the Land.camera portrait frames put the plot at y <= 578).

## 9. Studio debug hooks (`Players.LocalPlayer.HAC_ClientDebug:Invoke(cmd, a, b, c, d)`, Studio only)

| Command | Args | Returns |
|---|---|---|
| `placeInfo` | | `Placement.debugInfo()`: `phase` (idle / ghost / moving / confirming), `ghost` {mode, kind, id, x, z, r, valid, reason, hint, note, armed, visual {x, z, angle, atRest}}, `jobs` [{seq, action, id, x, z, r, state, err, settling, realFound, replyMs, swapMs, undo, rotateOnly}], `requestInFlight`, `requestsOut`, `camera` (normal / leaving / build / plot, `_easing`), `plotView`, `selected`, `selectBar`, `doneVisible`, `undoVisible`, `lastRotation`, `keysBound`, `touchControlsHidden`, `reducedMotion`, `portrait`, `timing` |
| `placeAt` | id, x, z, r | real path (ghost, confirm, stand-in, request); placeInfo |
| `beginPlace` | id, {x, z, r, kind}? | a ghost only; placeInfo |
| `moveTo` | x, z | (existing) |
| `rotate` | 1 or -1 | placeInfo |
| `confirm` | | placeInfo |
| `pickUp` | x, z | the Move ghost for that building; placeInfo |
| `select` | x, z (nil clears) | the action bar; placeInfo |
| `cancelPlace` / `donePlace` | | placeInfo |
| `setViewport` | w, h (nil clears) | the SIMULATED phone frame (same as `preview`), which fires the real relayout path; {portrait, scale, land open, placeInfo} |
| `info` | | now also `land.relayouts`, `revealRelayouts`, `lastRevealCollection`, `portrait` |

Milestone 15 additions: `placeInfo` also carries `session`, `pendingNext`, `lastNoPlace` (why the last Place press,
click or start did nothing: "armed", "no_ghost", "blocked:<code>", "on_control", "edge", "dialog", "not_home"; false
after one that placed), `aim` (= `aim info`) and `card` (`pass`, `overBlocker`, `overAvatar`); `camera` reads "build" /
"plot" only in the Top view. `aim` (sub: `info`, `source`, `screenOf`, `nudge`, `top`, `roundTrip`, `agree`), `snap`
(`invariants`, `near`, `fill`, `clear`), `feedback`, `fx1` (keep-out rects and whether a bubble or the card lies on
one). `placeAt`, `beginPlace`, `pickUp` start nothing away from home or under an open dialog; in the walk view a pose
set by a hook is replaced by the aim point when it is off screen or beyond 1.25 x the reach: recipes that drive poses
by hook call `aim top true` first. With the aim source forced to touch or gamepad the camera rises for about 0.3 s
after a ghost comes out and the ghost waits where the aim point will rest: wait 0.5 s before comparing ghost and aim.

FX4: `lastNoPlace` may read "off_screen" (Place refused, the ghost's centre off screen in the walk view);
`placeInfo.aim.pin` may read "start" after the Walk view; `UI.qaGhostHides` counts Likes bubbles hidden for lying on the
ghost. Bridge note (seen in this round): an `execute_luau` call that spans a camera-type change (e.g. a hook loop
running while the Top view eases back) gets the type put back by the bridge when it ends: the walk view then stays
Scriptable; restart Play to recover.

FX3: `fx3` returns the selection outline (`PlaceFeedback.selectInfo`), the income card (`IncomeCard.debugInfo`: pos,
size, `pass`, `buildingBox`), the Undo bar and view button rects, the view button's Top view spot, `poseMode`, the pin
kind and `zoneTaps`; `placeInfo` also carries `zoneTaps`; `lastNoPlace` may read "margin_aim".

Slow / failed server: the existing server hook `Game.debug.netSim(player, {delay = 2, action = "Place"})`, or
`{failNext = "before" | "after", action = "Place"}` (Studio only).

## 10. Manual test script (Studio play solo; repeat the phone rows with the device emulator or `setViewport`)

1. **Place (desktop):** Inventory -> a building. The camera does not move; the ghost sits beside the avatar (a
   suggestion that holds until the mouse moves) with a plate + "Fits", then follows the pointer. Move the mouse slowly
   across a cell border: the plate/cell flips only ~1.2 studs past the line;
   the model glides (no jumps). Click: the building drops and settles at once; controls back at once; if more copies
   remain, a new ghost appears ~0.15 s later. `placeInfo`: job `confirming` -> `swapping` -> `settled`, `realFound`.
   No visible pop when the real model arrives.
2. **Place (phone):** emulator, landscape and portrait. The camera rises a little; the ghost sits ahead and to the
   right of the avatar, clear of it. Tap the ground: the ghost goes there. Drag the ghost: it follows the finger, the
   camera stays. Drag elsewhere: the camera turns. Lift the finger: nothing is placed. The thumbstick stays, the jump
   button is hidden. Tap Place; after the last copy the HUD and the jump button are back.
3. **Rotate:** R x4 (desktop), Shift+R, the Rotate button, gamepad R1 / L1. Each turn eases ~0.09 s; after 4 turns
   `ghost.visual.angle` is exactly `r * pi / 2` at rest. Place; the next ghost starts at the same rotation.
4. **Blocked spots:** point at a building: the ghost goes onto it, cross + "Too close to the <name>", the building
   tinted red, Place greyed; click / Enter says the same words and sends nothing. A bench onto a bench: "Too close to
   the Bench". A locked land strip: "Buy this land first". Past the plot edge: "Off your plot".
5. **Land edge / rotated plot:** repeat 1 and 4 on a top-row and a bottom-row (180-degree) plot at land levels 1 and 3:
   the card sits above the ghost (walk view); the Top view frames the whole unlocked area.
6. **Double tap:** double tap Place (and click twice fast): exactly one request (`jobs` +1), the second ghost is not
   placed (ARM 0.35 s + debounce).
7. **Slow server:** `netSim {delay = 3, action = "Place"}`. Place: the stand-in stays solid ~3 s, `requestInFlight` 1;
   place a second one meanwhile (continuous); both settle; nothing doubles.
8. **Refused reply:** `netSim {failNext = "before", action = "Place", err = "occupied"}`: the stand-in lifts back into
   the ghost at the same cell and rotation, toast "Spot taken", the mark's second line says it; Inventory count
   unchanged. `failNext = "after"` (applied, reply lost): treated as placed within 1.5 s, no second building.
9. **Pick up / move / cancel:** tap a building -> action bar under it (not on it). Move: the original vanishes, the
   ghost is at its cell. Aim elsewhere, Cancel (and separately X, Backspace, right click, gamepad B): the building is
   back at the same cell and rotation. Also from the pavement in front of the plot. Move again and Place: settle at the new cell, the old one never flashes.
10. **Rotate in place / Store / Undo:** action bar Rotate: the building turns 90 degrees (eased), server Rot follows.
    Store: it disappears, "In your Inventory" + Undo for 8 s; Undo puts it back at the same cell and rotation (a real
    Place: `jobs` shows `undo = true`).
11. **Camera:** place three buildings in a row from the Inventory: the camera type stays Custom throughout and the
    HUD does not flash between them; after the last one the HUD is back with no Done press. T (or the Top view button)
    opens the Top view with the ghost in the hand, T again returns; Done leaves the resting Top view.
12. **Phone rotation with each surface open** (`setViewport 844,390` <-> `390,844`, then a real device): land dialog
    open (also while "Buying"), reveal card open (check stamps meter shows the landed value, no second chime), Inventory
    open, Plot view open, ghost out (confirm bar moves; camera re-frames), action bar open, Undo bar showing. Each one
    re-lays out WHILE OPEN; `info.land.relayouts` / `info.revealRelayouts` count up.
13. **Reduced motion** (Settings: Less motion): ghost snaps and turns instantly; no settle, no lift, no camera ease.
14. **Reveal card:** hatch a Suburban building: the card shows "Classic Suburban n/12" above the stamps; Store / Place
    unchanged; portrait card 604 tall with the line.
15. **Tutorial (fresh profile):** the first two ghosts stand beside the avatar, fully visible, with the line "Point at
    your land, then click to place" ("Tap a spot on your land, then tap Place" on touch); each placement gives control
    back at once (no linger); the coach goes on to the cradles.

## 11. Unverified (files only; nothing ran)

- No Luau runner: syntax was checked by reading and by a bracket / block balance script; types are `--!nonstrict`.
- `GuiService.TouchControlsEnabled` hiding the thumbstick, `ContextActionService` binding of `Escape` (Roblox's menu
  may take it first; Backspace and right click are the backups), `Model:ScaleTo` on every art model during the settle,
  and `SelectionBox` drawing on the plate are untested in this build.
- Swap timing against real replication (the hold-hidden-until-settle path), the signature buildings' interplay with
  the stand-in (the stand-in goes as soon as the real model exists; Signature then hides / rebuilds the real one).
- `Window.open` replacing an open kit (the land and reveal relayouts rely on it closing the old kit); the 0.4 s
  destroy delay assumes the 0.14 s close tween.
- Relative one-finger drag feel on a real phone, the 15% hysteresis at the Build view's distance, the landscape
  overlap of the confirm bar with the porch row (section 6, #8), tap-target rects (computed, not measured), safe-area
  insets on notched phones (the Hud gui uses CoreUISafeInsets; the rects above assume no inset).
- First-placement detection heuristic until #4 adds the flag; `place_settle` / `place_first_*` until #10 ships them.

## 12. Free-build pass: Snap / Free placement (worker 06; contract docs/FREEBUILD_PASS.md section 2)

FILES ONLY: nothing here has run in Studio.

- Logical pose of the ghost: `a.cx, a.cz` (centre in cells, plot-relative) and `a.rot` (degrees). Legacy `a.x = floor(cx)`,
  `a.z = floor(cz)`, `a.r = round(rot / 90) % 4`, `fromX / fromZ` stay in step for old readers (World, Hud).
- `Placement.poseMode` = "snap" (default: whole cells, 90-degree turns) or "free" (1/16-cell nudges, 15-degree turns);
  remembered for the session. Switching to Snap moves the ghost to the centre of the cell under its centre and turns it
  the short way to the nearest 90; switching to Free keeps the pose. Picking up (or a refused stand-in returning as) an
  item whose pose is off the snap lattice switches to Free so it never jumps.
- Validity: `Footprint.check` with the owner's bought bounds, `Land.maxBounds(Tuning)` and the layout (state items +
  pending stand-ins, the moved item left out). Words: "Off your plot" / "Buy this land first" / "Too close to another
  building" (cross shape + word + red); valid = tick + "Free" + green. The plate is the true oriented footprint
  (`Footprint.size` w x d, turned by rot). Server refusals use the same words (`State.friendly`, `reply.result.reason`).
- Requests: Place `{kind, id, cx, cz, rot}`, Move `{fromCx, fromCz, cx, cz, rot}`, Store `{x, z, cx, cz}`. Without
  `Shared.Footprint` Placement warns once, hides the toggle and sends the legacy forms.
- Turning never changes the centre; at rest the eased angle is renormalised to `rot`, so four Snap turns are exact.
- Model lookup by pose: a placed model's pose is read from its pivot (PlotService pivots to the pose CFrame);
  `Placement.findModelAt(cx, cz, id?, rot?)`. `Placement.heldModel()` = the model hidden while it is in the hand.
- State helpers: `State.poseOf(item)`, `State.samePose(item, cx, cz)`, `State.itemAt(cx, cz)`, `State.itemNear(cx, cz,
  maxDist)`, `State.itemsInCell(x, z)`, `State.footprint()`. `State.occupant(x, z)` keeps its meaning (the item on
  that cell's centre first, else the first saved on the cell).

| Input | Move | Rotate | Mode | Place / Cancel |
|---|---|---|---|---|
| Mouse + keys | ghost follows the pointer (not over a control); arrow keys = one step of the mode, camera-relative | R / Shift+R (90 or 15) | G | click, Enter / X, Backspace, right click |
| Touch | the aim point ahead of the avatar, a tap on the ground, or a drag that begins on the ghost (Top view: one-finger drag anywhere, offset kept) | Rotate button | Snap / Free button (caption = current mode) | Place / Cancel buttons |
| Gamepad | the aim point; D-pad = one step of the mode, camera-relative | R1 / L1 | Y | A / B |

Milestone 15 (W6): in Snap a small piece snaps to ITS slots (1/8 .. 1/2 cell per axis from its footprint, swapped by a
quarter turn); buildings and the path keep whole cells. The word on a valid spot is "Fits".

Debug hook additions (`HAC_ClientDebug`): `placeAt(id, cx, cz, rot, mode)` (5th arg "snap" | "free" = pose form; any
other 5th arg keeps the legacy `placeAt(id, x, z, r)`), `setMode(mode)` (no arg toggles), `moveToPose(cx, cz)`,
`pickUpPose(cx, cz)`, `selectPose(cx, cz)`, `beginPlace(id, {cx, cz, rot, mode})`. `placeInfo` adds `poseMode`,
`freeAvailable`, `lastRot`, `gridLinesFaint`, ghost `cx, cz, rot, rot0, fromCx, fromCz, reasonCode, footprint, corners`,
job `cx, cz, rot, fromCx, fromCz`, selected `cx, cz, rot`.

## 13. Free-build pass: phone Build view, camera fit, placing layout (worker 05)

FILES ONLY: nothing here has run in Studio. Python mirror of the maths: `python tools/phone_viewfit.py` (180 cases, all pass).

- **Placing bar = one block, bottom-right of the safe area in every shape** (`Land.placingBar`, laid out by
  `Placement.layoutBar`; Hud.layout calls it). 130 x 229 design px (x UI.scale()): row 1 Cancel / Store, row 2
  Snap-Free / Rotate (right thumb), row 3 Place. Placing and moving use the same block, so a Move never re-frames.
  Done sits in the block's bottom-right corner. Every control >= 59 px drawn (>= 44 required).
- **Free rectangle** = viewport minus the safe insets (Hud root rect: notch, Roblox top bar, home indicator; + 8 px)
  minus the bar block (+ 8 px), one candidate per side of the bar (`Land.freeRects`).
- **Fit** (`Land.fitInRect`, closed form): the camera never yaws and its pitch is fixed per try, so each "corner inside
  edge" condition is linear in the camera position written as a * right + b * up + c * forward. The closest camera is
  the minimum of the pairwise bounds on c; a and b are centred in their feasible ranges. `Land.fitView` tries every free
  rectangle at the mode pitch (56), then 60, 64, and keeps the shallowest pitch whose far-row cells reach 34 px.
- **Follow** (`Land.planView`): when even pitch 64 leaves the far row under 34 px, the largest cols x rows window whose
  cells reach 34 px is framed around the ghost; it is kept while the ghost is inside and not on an edge row / column that
  can still scroll, else re-centred on the ghost (camera eases). Pointer moves are clamped into the window (so the ghost
  is never under the bar or a gesture edge); in fit mode a pointer cell whose centre projects outside the free rectangle
  is ignored. Re-planned on Build view entry, `UI.layoutChanged`, `Camera.ViewportSize`, land purchase and bar-rect
  change. The `Land.camera` tables remain the fallback. `placeInfo.view` = {mode, cellPx, pitch, free, bar, window, quad}.
- **HUD while placing** (`Hud.placingLayout`): every direct child of the Hud root except ConfirmBar / DoneBar / UndoBar /
  PlacingCoin / InventoryBtn / RoadsBtn / ViewBar is hidden and its Visible restored on exit. It collapses while a ghost
  is out (or the next one is on its way) and in the Top view, not after the hand is empty in the walk view. The coach
  text hides in the Top view only (in the walk view the tutorial's placing line shows); the coach / toast line docks in
  the first top slot (centre, right, left) that is clear of the framed land, the view button and the ghost's own card;
  a tiny coin readout (PlacingCoin, top-left) shows only when it covers no land (`Placement.rectClearOfLand`: always
  true in the walk view). The fit / follow clamp of the pointer applies in the Top view only. Likes bubbles and the
  ghost's card keep clear of every control and HUD piece (`UI.keepOut`); the card also keeps clear of the tinted item it
  names and, in the walk view, of the avatar and the badge over its head when another spot near the ghost exists.
- **Level-up banner**: docked top-left over the level card (232 x 60), a slot the coach chip never uses; queued while a
  dialog is open; 2.5 s; a plain Frame while placing (taps reach the cells); slide 0.2 s, none under reduced motion.
- **Likes reach**: faint ring (radius Joy.NEIGHBOR_DIST cells) around the ghost; outlines on the neighbours
  `Joy.preview` lists (green both like, amber one way, slate none). Reduced motion: static ring.

| viewport | L1 | L2 | L3 | L4 | L5 | (block bar; min cell px; notch 44 within 1.3 px) |
|---|---|---|---|---|---|---|
| 844x390 | fit p64 35.4 | follow 8x8 35.4 | follow 8x8 35.4 | follow 10x8 35.4 | follow 10x8 35.4 | |
| 390x844 | fit p64 34.1 | follow 7x10 35.7 | follow 7x11 34.7 | follow 7x11 34.7 | follow 6x14 35.2 | |
| 667x375 | follow 8x7 35.6 | follow 8x7 35.6 | follow 8x7 35.6 | follow 8x7 35.6 | follow 8x7 35.6 | |
| 375x667 | follow 7x8 34.3 | follow 6x10 35.5 | follow 6x10 35.5 | follow 6x10 35.5 | follow 6x10 35.5 | |
| 1024x768 | fit p56 51.5 | fit 45.7 | fit 41.0 | fit 37.2 | fit p60 35.5 | |
| 1920x1080 | fit 85.5 | fit 72.1 | fit 59.8 | fit 59.8 | fit 47.6 | |

Unverified: AbsolutePosition + GetGuiInset as viewport space on notched devices and with the new top bar; Highlight
count with many neighbours; feel of follow-mode edge scrolling on a real phone; the Undo bar (8 s) can still sit over land.
