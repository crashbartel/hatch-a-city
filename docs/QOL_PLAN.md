# Hatch a City: quality-of-life audit and plan

Research and planning only. Nothing in the game, source or place file was changed. Evidence comes from 36 Opus
assignments (29 vault notes, 7 cross-checks) whose full reports are in `docs/qol_audit/`, checked against the
current source and the local copy `place/HatchACity_local.rbxlx` in Studio Play.

Evidence labels: **[S]** reproduced in Studio (injected mouse, local copy) · **[C]** observed in code ·
**[Q]** reported by prior QA · **[H]** hypothesis. "Simulated" means a phone-sized frame inside the Studio window.
Nothing here was tested with a physical mouse, real touch, a real phone, a notch or a gamepad.

## 1. The five highest-impact improvements

### 1. Make placement readable: the reason, the ghost and the finger
- **Player problem.** On the porch-side row a blocked ghost turns red with no explanation; on a busy plot tall
  buildings hide the ghost; on touch the thumb covers both the ghost and its reason card.
- **Change.** Flip the reason card above the ghost near the bottom edge (the existing keep-on-screen option is not
  enough: it only acts while the anchor is on screen, and then lands on the ghost and the Place button). Draw the
  footprint plate and likes ring through buildings. Keep a minimum drag offset so a drag that starts on the ghost
  does not sit under the thumb. Add a small margin around the placing bar for pointer moves (removes the flick).
- **Evidence.** [S] Card clipped from row 7.0, hidden from 7.56 at desktop size; also at 844x390 simulated.
  [S] On a busy plot the footprint centre is hidden on 26 % of free cells, a corner on 54 %, the likes ring half
  hidden on 28 %; about twice as bad in simulated portrait. [S] Flick reproduced 4 of 4 entering the bar from the
  land (3-5 cells for 4-10 frames; saved pose always correct). [C] Drag offset is 0 px when the drag starts on the
  ghost (`Placement.luau` ~3059).
- **Effort.** Small (four small edits in one module).
- **Pass / fail.** For a sweep of every edge cell at 1013x634, 844x390 and 390x844 the reason card's rectangle is
  fully on screen and overlaps neither the ghost plate nor a control; on the busy-plot fixture the footprint outline
  is visible for 100 % of free cells; a per-frame log shows 0 pose changes while the pointer crosses the bar.

### 2. Undo for moving and rotating a building
- **Player problem.** One click commits a move. There is no way back, and in Free move a player cannot restore the
  exact spot by hand. Undo exists for Store only and lasts 4 seconds.
- **Change.** Extend the existing Undo bar to Move and rotate (Undo sends an ordinary server Move back to the old
  pose: it cannot duplicate a building or earn anything) and lengthen the window to 8 seconds.
- **Evidence.** [S] Undo covers Store only, 4.03 s, still works after Done. [C] `Placement.luau` 2330-2378,
  2583-2613; `Rules.luau` 981-988 (Move changes only the pose).
- **Effort.** Small, client only.
- **Pass / fail.** After a Move or a rotate, pressing Undo within 8 s restores the exact previous pose; a profile
  diff across 100 move-undo pairs shows no change to coins, XP, storage or ownership.

### 3. Inventory that remembers where you were
- **Player problem.** Every time the Inventory opens it resets to the Eggs tab, the "All" filter and the top of the
  list, and placing a building closes it. Placing ten different buildings costs 31-41 taps plus a scroll each time.
  The list is one column with about 2.4 rows visible, for up to 129 building types.
- **Change.** Reopen on the last tab, theme chip and scroll position during a session. Add one sort toggle
  ("Rarest / Newest"). After a Blueprint Book pick, open the Inventory at that building. No typed search (it breaks
  the no-free-text rule) and no locks (nothing can be sold or deleted).
- **Evidence.** [C] `Inventory.luau` 1054-1104 resets on open; tap counts derived from code by two workers;
  [C] already working: stable order, scroll kept during updates, stacks, "New" markers, 24-thumbnail cap.
- **Effort.** Small.
- **Pass / fail.** Place three different stored buildings in a row: the second and third take at most 3 taps each
  with no scrolling.

### 4. Honest, specific messages that do not get wiped
- **Player problem.** Refusals say "Not enough coins yet" while the shop row itself says "Need 94 more coins";
  eleven refusal codes fall through to a bare "Try again"; a lost reply says "Try again" although the action worked;
  tapping a greyed Buy or Place gives no feedback; there is one toast slot, so a visitor's wave wipes an error.
- **Change.** One table of refusal words that includes the amount and the next step; reconcile after a lost reply
  instead of reporting failure; a tap on a greyed button shows its reason; give toasts a priority (errors and "new
  building" outrank reactions) and merge bursts of reactions into one line; keep the level-up banner up 5 s.
- **Evidence.** [S] 13 real refusals: none names an amount. [S] A reaction wiped an error toast after 0.22 s, 2 of 2;
  five reactions replaced the toast five times in 2.4 s. [S] Lost reply on claim / warm shows "Try again" although
  it worked. [C] `State.luau` 136-138; `Hud.luau` 252-257.
- **Effort.** Small to medium.
- **Pass / fail.** Each of the 13 refusals shows a message with the missing amount or the next step; an error toast
  survives five simulated reactions; a lost-reply test never shows "Try again" for an action that succeeded.

### 5. Remove the hitch every five seconds
- **Player problem.** Every income tick costs one slow frame all session, worse with the shop open, and dragging a
  ghost over a valid spot is the slowest part of placing. These are the performance problems most likely to be felt
  on a phone, and no graphics menu would fix them.
- **Change.** Stop rebuilding all eight shop rows on each tick (the "Need N coins" text is part of the rebuild key);
  merge the per-building coin pops into one pop with the real amount; cache the "+stars, +coins/min" hint instead of
  recomputing the whole city twice per pointer move.
- **Evidence.** Measured on this PC: [S] 27-29 ms frame on every income tick; 53-57 ms with the shop open (about
  1,212 UI objects rebuilt, 16 3D previews); ghost drag 4.1-5.8 ms where it fits versus 0.3 ms where it does not.
  [S] 749 coin pops in ten minutes, each reading "+1" while the tick pays about 26.
- **Effort.** Small to medium.
- **Pass / fail.** With the shop open on the busy fixture no frame exceeds 20 ms across six income ticks; a drag over
  valid cells costs under 1 ms per move; at most one coin pop per tick, showing the tick's real total.

## 2. Confirmed bugs versus new features

**Confirmed bugs (fix; none needs a new control or setting)**

| Bug | Label | Fix before adding controls or settings? |
|---|---|---|
| Placement reason card off-screen on the porch-side row | [S] | Yes. It hides the only explanation for a refusal. |
| Tall buildings hide the ghost, footprint and likes ring | [S] | Yes. Fix visibility before considering an orbit or top-down view. |
| Ghost flicks when the pointer enters the placing bar | [S] 4 of 4 | No need to block other work: cosmetic, saved pose is always right. Do it in the same edit as the two above. |
| Clicking a building behind a tower selects the tower; a 1 s hold or a shaky press selects nothing | [S] | Yes, with the visibility work (same module). |
| Count / "New" badges swallow taps on Goals and Inventory corners | [S] 2 of 2 | Yes, one-line fix. |
| After one hatch the prompt stays on the empty cradle; other ready eggs need a walk each | [S] | Yes. |
| "Less motion" toggle: double tap can show the wrong state; shows Off when the device already reduces motion | [C] | Yes, before adding any second setting. |
| Egg chooser shows "Busy 0:01" for a cradle that is already ready | [C] | Yes. |
| Likes bubble shows blank slots for two families, and the Place tick disappears, when icons fail (they fail for real players today) | [C] | Yes. |
| Text down to 8-11 px in eight places, below the project's own 12 px floor | [C] | Yes. |
| Visit started from Plot view leaves the camera 90 degrees off; a character reset leaves Build view open | [S] | Yes, small. |
| Walking controls return about 2.5 s before the build camera lets go during the tutorial placement | [S] simulated | Yes, small. |
| Coach gaps: nothing points to the shop while waiting for coins; no "go home and hatch it" line; level-up banner covers the wallet the coach points at; hand points at a button behind the shop window | [S] | Yes. |
| "Not today" / "Today's eggs" for a five-minute stock window | [C] | Yes, wording only. |

**New feature ideas (decide; listed in section 3)**: Undo for move and rotate, Inventory memory and sort toggle,
toast priority, merged coin pops, "How to play" page and one-time hints, Sounds on/off, a confirm for very expensive
eggs, a "fill free cradles" button, an egg-ready cue away from the cradles, hold-to-repeat nudge, gamepad basics,
platform block list, friends-first Visit list.

**Not reproduced:** the hypothesis that Escape leaves a broken invisible overlay [S: not reproduced; Roblox takes
Escape]. Shift+R and Shift Lock: no effect with the switch off; with it on is untested (needs a physical mouse).

## 3. Everything else, grouped

**What already works (checked, do not rebuild)**
- Compact HUD: about 3 % of a 1080p screen; collapses while placing and in Plot view; one word per button [C][Q].
- Land purchase confirmation: cells, price, your coins, Buy / Cancel, stale price refused [C].
- Egg purchases: triple tap buys once, replays never charge twice, the player is told where the egg went [C][Q].
- Inventory: stable order, scroll kept during updates, stacks, "New" markers [C].
- Comfort: no screen flashes, no camera shake, brightness ramps of at least 0.15 s, reduced motion honoured almost
  everywhere, effect caps [C][Q].
- Timers: countdowns, early-tap handling, instant-start animations [C].
- Coming back: one calm welcome card with a correct ready-egg count; offline pay exact [S].
- Server authority: every coin, timer, placement and setting is decided on the server [C].

**Fix First** (the next build, section 4): improvements 1-5 above plus the confirmed bugs in section 2, and
- Hatch flow: after a hatch the prompt moves to the next ready egg; add a small "egg ready" cue on the HUD when away
  from the cradles [S].
- Longer timed messages: Undo 8 s, level-up banner 5 s [C].
- "Not enough" messages name the amount everywhere [S].
- Tell a player who gets no plot what happened (and see approvals: Max Players) [C].

**Next Milestone**
- "How to play" page inside Settings plus one-time hints for Free move, moving, land, the Book and likes (no full
  tutorial skip: a skip would leave a new player with no income) [C]. Medium.
- Sounds on/off row in Settings (the game has effects only, no music; volume is fixed at 1) [C]. Small.
- Read the device's preferred text size automatically instead of adding a "Larger text" setting [C]. Medium.
- One confirm step for eggs above a price threshold (eggs reach 960,000 coins with one tap; land gets a dialog) [C].
- "Fill free cradles" button (cuts 9-15 taps to 2) and hold-to-repeat nudge on arrows / D-pad [C]. Small.
- Blueprint Book: a "Pick ready" cue on the Book button; warn before spending stamps on a building already owned;
  show the stamp count in the confirm [C]. Small.
- Respect Roblox's block list for reactions, the Guests book and Visit; cap reactions per target [C]. Small to
  medium. Do this before any public launch.
- Gamepad basics: B leaves Build view, panels select a button on open and close on B, correct button image on
  prompts, a way to select a placed building and to skip the hatch [C]. Medium. Only if console or gamepad play is
  a target.
- One owner for screen space: a single placement rule for prompts, coach line, land sign, plot marker and ghost
  card, replacing today's pairwise rules that keep producing overlap bugs; one owner for HUD visibility [C].
  Medium to large; schedule when the overlap bugs return.
- Developer-side performance for phones: stop small detail parts casting shadows at import (shadow draw calls -46 %),
  keep far plots out of the scene (shadow triangles -56 %), spread plot building across frames [S measured on this
  PC; phone gain reasoned].
- Start-up timing marks so the first test with hosted art gives real load numbers [C].

**Later**
- Shorten "about 3 hours" style waits or explain the offline 25 % / 4-hour rule on the welcome card [C][H].
- Left / right switch for the placing block, only if a real-phone test shows a need [C].
- Friends first in the Visit list; an Invite button (both need approval) [C].
- Delayed-save test double so rejoin races can be caught in tests [C].
- Idle income for a connected but idle player is uncapped: economy design, wait for live evidence [C].
- Stale docs and dead sound cues [C].

**Skip (would add clutter or does not fit)**
- Graphics presets, render-distance and shadow toggles: no script setting fixes the phone load; the levers are
  developer-side [S][C].
- Four-slider audio mixer, music ducking, voice slider: there is no music or voice [C].
- FOV slider, first-person option, camera shake slider: no first-person play, no shake [C].
- UI scale slider, hide-HUD toggle, compact-mode setting: the HUD is already compact and collapses itself [C][Q].
- Full key rebinding: about eight optional keys, each with an on-screen button [C].
- Mobile button layout editor: one button cluster, no reported problem [C].
- Typed inventory search; item locks; bulk sell: no free text, nothing can be sold [C].
- Purchase receipts and history page: no Robux purchases exist; it would only add a menu [C].
- Server list, ping display, server hop: six-plot interchangeable servers [C].
- Respawn button, death recap, spawn protection, aim assist, hit-stop, damage numbers, coyote time, sprint,
  auto-equip, quick slots, parties: no combat, death or tools [C].
- A full tutorial skip [C].

## 4. Smallest next build: "Comfort build"

Scope: improvements 1-5 and the confirmed bugs. No new menus; Settings stays at one row. No paid systems, no chat,
no free text.

| Task | Opus worker owns | Depends on |
|---|---|---|
| P1 Placement visibility: card flip, draw-through footprint and ring, bar margin, drag offset, tap tolerance and "tap again for the one behind", cached hint | `Placement.luau`, pin helper in `UI.luau` | - |
| P2 Undo for move and rotate, 8 s window; Visit-from-Plot-view camera; character reset closes Build view; tutorial control timing | `Placement.luau` | after P1 (same file) |
| I1 Inventory memory, sort toggle, chooser ready-state fix, Book pick opens the row | `Inventory.luau` | - |
| M1 Refusal words with amounts, lost-reply reconcile, greyed-button feedback | `State.luau`, `ShopPanel.luau` messages | - |
| M2 Toast priority and reaction merge, banner 5 s, merged coin pop, badge tap-through, "Less motion" toggle sync, small-text floor | `Hud.luau` (toasts, banners, coin pops, settings) | after M1 |
| H1 Hatch flow (prompt moves to next ready egg, HUD ready cue), coach gaps, "Not today" wording, no-plot message | `World.luau`, `Prompts.luau`, coach section of `Hud.luau` | after M2 (shares `Hud.luau`) |
| F1 Shop rows stop rebuilding each tick; icon fallbacks for likes bubble and Place tick | `ShopPanel.luau`, `World.luau` bubble, `UI.luau` glyphs | after M1 and P1 |
| QA-A Independent QA: placement and undo, with the pass / fail checks above | reports only | after P1, P2 |
| QA-B Independent QA: inventory, messages, hatch flow, first session, performance re-measure | reports only | after I1, M2, H1, F1 |

Seven build tasks and two QA tasks; one Studio writer at a time for integration, as before. Specs added for: undo
never changes anything but the pose; refusal table has no bare "Try again" for a known code.

**Must be tested on actual hardware (no agent can do these)**
1. Thumb-on-ghost drag on a real phone: footprint and reason card stay visible.
2. Placing block, select tray and Done clear a notch on the right side in landscape; panel close buttons sit below
   the Roblox top bar.
3. Thumbstick and jump button stay hidden through the tutorial placement and return afterwards.
4. Physical mouse: pointer onto the placing bar (flick), Shift+R with Shift Lock switched on, real press times.
5. A busy street on a low-end phone: steady frame time, the income-tick hitch, whether Roblox's automatic quality
   already drops shadows.
6. Gamepad walk-through, if console or gamepad is a target.
The full 28-step script with stopwatch timings is in `docs/qol_audit/N28_audit_checklist.md`; the one-page phone
script is in `docs/qol_audit/X4_phone_building.md`.

**Needs a separate approval (not in the Comfort build)**
- Durable saves. Today progress is kept in server memory only and the player is never told whether a save worked;
  the real data store is limited to the Team Create place and has no session lock [C][S]. This is a ship blocker
  rather than QoL, and turning it on means live data writes.
- Server size. The place allows 12 players for six plots; a seventh player gets no plot and no message [C][S].
  Changing Max Players is an experience setting on the Roblox site.
- Hosting the art. Every mesh, texture and icon is PC-local; real load times, level of detail and several fallback
  findings depend on uploading assets.
- Respecting the block list, friends-first sorting and an Invite button: social surface for a young audience.
- An automatic shadows-off for struggling touch devices.

## 5. Coverage of all 29 notes

| # | Note | Already / Partly / Missing / Poor fit | Decision |
|---|---|---|---|
| 1 | Settings Menu Essentials and Persistence | 4 / 4 / 4 / 5 | Fix the "Less motion" toggle sync; keep Settings to 1-2 rows |
| 2 | Graphics and Performance Toggles | 5 / 4 / 7 / 2 | Skip the menu; developer-side shadow and far-plot work next milestone |
| 3 | Camera Settings | 9 / 1 / 1 / 2 | Fix ghost visibility; skip FOV and shake sliders |
| 4 | Audio Mixer with SoundGroups | 1 / 3 / 3 / 7 | One Sounds on/off row next milestone; skip the mixer |
| 5 | Comfort Toggles | 5 / 3 / 0 / 2 | Nothing first; toggle should mirror the device setting |
| 6 | UI Scale, HUD Hide, Compact Mode | 7 / 4 / 1 / 2 | Already compact; fix overlaps; no setting |
| 7 | Colourblind Palettes, Text Size, Tooltips | 0 / 5 / 6 / 2 | Fix icon fallbacks and the text floor; no tooltips |
| 8 | Notification Queues and Limits | 5 / 6 / 4 / 4 | Toast priority, merged reactions, calmer coin pops |
| 9 | Rebinding Controls | 1 / 2 / 3 / 0 | Skip rebinding; gamepad hints next milestone |
| 10 | Mobile Button Layout Editor | 5 / 3 / 3 / 0 | Skip the editor; real-phone pass first |
| 11 | Controller Support | 4 / 6 / 11 / 2 | Gamepad basics next milestone if targeted |
| 12 | Hold vs Toggle, Quick Slots | 5 / 3 / 4 / 6 | Fill-free-cradles and hold-to-repeat next milestone |
| 13 | Skippable Tutorials and Replayable Tips | 8 / 2 / 7 / 0 | "How to play" page and one-time hints; no full skip |
| 14 | Loading Screen and First-Session Goals | 6 / 6 / 3 / 1 | Fix coach gaps now; timing marks next |
| 15 | Quick Respawn and Spawn Protection | 6 / 1 / 2 / 9 | Poor fit; no-plot message and reset-in-Build-view fixes |
| 16 | AFK Detection and Rewards | 7 / 4 / 1 / 4 | Later; economy design, not QoL |
| 17 | Inventory Sort, Filter, Search, Stack, Lock | 7 / 4 / 2 / 5 | Remember tab / filter / scroll; sort toggle; no search or locks |
| 18 | Confirmation and Undo Patterns | 9 / 5 / 1 / 9 | Undo for move and rotate; land confirm already good |
| 19 | Joining Friends, Parties, Private Servers | 5 / 2 / 4 / 5 | Skip; no-plot message; approvals for anything social |
| 20 | Server Hop, Rejoin, Server Lists | 1 / 4 / 3 / 6 | Skip lists; durable saves need approval |
| 21 | Block and Mute | 5 / 5 / 7 / 6 | Respect the block list before launch |
| 22 | Autosave Indicator, Ping, Error Toasts | 3 / 3 / 2 / 5 | Refusal words now; save status with durable saves |
| 23 | Purchase Receipts and History | 3 / 2 / 0 / 6 | Poor fit; lost-reply reconcile only |
| 24 | Cooldowns, Buffering, Coyote Time | 11 / 3 / 2 / 2 | Small fixes: busy message, chooser ready state |
| 25 | Aim Assist and Generous Hitboxes | 7 / 2 / 1 / 9 | Drag offset and tap tolerance; combat ideas poor fit |
| 26 | Accessibility Cross-Links | 8 / 9 / 2 / 6 | Longer timed messages; automatic text size |
| 27 | Player QoL Start Here (principles) | 13 / 11 / 3 / 1 | One owner for screen space, next milestone |
| 28 | QoL Audit Checklist | 8 pass / 21 fail / 14 n/a / 3 untested | Use its fix order and hardware script |
| 29 | Top 25 QoL Wins by Effort | 4 / 6 / 3 / 12 | Only 8 wins worth doing; top 3 match this plan |

## 6. How the audit ran

36 assignments, all on `claude-opus-5-5`: 29 notes and 7 cross-checks. No retries or extra reviewers were needed,
against a cap of 100. Four cross-checks drove Studio Play on the local copy, one at a time; the other 32 were
read-only against the vault and the source.

Conflicts resolved by the lead:
- Ghost flick: one cross-check could not reproduce it, another reproduced it 4 of 4 with a different approach
  direction. Treated as real and cosmetic.
- Escape: hypothesised to leave a broken overlay, not reproduced. Dropped.
- Settings rows: workers proposed one, two and three rows. Decision: two at most (Less motion, later Sounds); text
  size should follow the device automatically instead of adding a third.
- Undo window: 6 s versus 8 s proposed. Decision: 8 s.
- The reason card's unused keep-on-screen option was proposed as a one-line fix; Studio showed it is not enough.
- Inventory columns, stock window length and top egg prices were mis-stated by three note workers and corrected
  by a cross-check against captures and the tuning file.
