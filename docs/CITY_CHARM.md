# City Charm rename, reveal card queue, small accents (W4)

Author: Opus worker W4 (claude-opus-5-5), 2026-11-12. Files only: nothing was run in Studio, no saves, no uploads.
Contract: `docs/EGG_PASS.md`. No Luau runner exists locally: the Luau was re-read by hand and passed a rough
block/bracket balance check; everything marked "eyeball" below must be looked at in Studio.

Files changed: `src/client/Hud.luau`, `src/client/UI.luau`, `src/client/HACClient.client.luau`, `src/shared/Wishes.luau`,
`src/tests/SharedSpec.luau`; new `tools/check_player_text.py`, this file. `State.luau` and `Placement.luau` needed no
change (no player-facing "Joy"; Placement only has a comment).

## 1. Player-facing strings changed

Rule: long form **"City Charm"** wherever it fits at phone size; short form **"Charm"** only in the two places where it
cannot fit (the HUD meter chip and the 12 px wish-kind caption), and there always.

| # | Where (after) | Before | After |
|---|---|---|---|
| 1 | `src/client/Hud.luau:260` meter chip, initial text | `"Joy 0"` | `"Charm 0"` (short form: the chip shares its row with the three family ticks) |
| 2 | `src/client/Hud.luau:297` and `:343` meter chip text (count-up and instant paths; was `:220`/`:221`) | `"Joy " .. n` | `"Charm " .. n` |
| 3 | `src/client/Hud.luau:254`, `:284` goal line (was `"Maple Lane"` label + separate `"n/20"` beside the bar) | `"Maple Lane"` + `"4/20"` | `"Maple Lane: 4/20 City Charm"` (14 px; 13 px if the font measures too wide; short `"... Charm"` only if 13 px is still too wide, chosen once at build from `TextService` metrics so it never flips). After Maple Lane: `"Maple Lane"` + Done badge, as before |
| 4 | `src/client/Hud.luau:611` wish-row kind caption (12 px in 58 px) | `"Joy"` | `"Charm"` (short form) |
| 5 | `src/client/Hud.luau:2104` coach line for 5 s after the tutorial | `"Joy 4! Lovely town"` | `"City Charm 4! Lovely town"` (26 chars max, under the 28-char coach limit) |
| 6 | `src/shared/Wishes.luau:454` `Wishes.describe`, kind `joy` (server copies it into state) | `"Reach Joy 9"` | `"Reach City Charm 9"` (20 chars at 999, limit 40) |
| 7 | `src/client/Hud.luau:1977` Maple Lane banner, new line | (none) | `"City Charm 20 + 3 families"` |

Count: **6 string literals renamed** (the 6 checker hits before the change: Hud 192, 220, 221, 488, 1574; Wishes 453),
plus 2 new player strings that use the name (goal line, Maple banner).

Checked and unchanged (no "Joy" in any player text): Likes bubble (World.luau: stars + number only; W2's file),
Blueprint Book, welcome back, settings, toasts, `State.friendly` error words, server (`src/server`: the only literal is
the module name `"Joy"` in `Main.server.luau`'s require list).

`src/tests/SharedSpec.luau` ("wishes describe"): new checks `describe joy wish says City Charm` (exact
`"Reach City Charm 23"`), `describe joy wish has no player-facing Joy`, `describe joy wish keeps icon key` (`wish_joy`),
`describe joy wish <= 40 chars at 999`, and an `INFO joy wish text 20: Reach City Charm 999` line. The existing
`INFO longest wish text` line is unchanged in form (its value may now come from a decor/neighbour text as before).
Test NAMES that say "joy" ("joy 3x3 commons grid = 23", "maple Joy 20 ...") describe the internal quantity and were left.

## 2. Internal "joy" that intentionally stays (allow-list)

Identifiers, state keys, remote payloads and save fields are unchanged: `state.joy` / `s.joy.total` / `s.joy.stars`,
`state.mapleLane.joy`, `src/shared/Joy.luau` (`Joy.compute`, `Joy.mapleLaneMet`, `Joy.familiesPlaced`),
`Config.MAPLE_LANE_JOY`, wish kind `"joy"` and param `params.joy`, wish icon key `"wish_joy"`, `MAX_JOY_STEP`,
`candidates.joy`, `KIND_ICON.joy` / `KIND_WORD.joy` keys, Hud's `el.joy`, `buildJoyCard`, `refreshJoy`, and every
server/test use. The checker skips identifiers and comments by construction and allows these literals:

1. Index keys: `t["joy"]` (a `[` before the literal and `]` after it).
2. Instance/module names: first argument of `WaitForChild`, `FindFirstChild`, `FindFirstAncestor`,
   `FindFirstChildOfClass`, `FindFirstChildWhichIsA`, `GetService`, `GetAttribute`, `SetAttribute`, `require`
   (e.g. `Shared:WaitForChild("Joy")` in Placement/World).
3. Exact internal values: a literal whose whole text is `joy` or `wish_joy` (lowercase keys, never shown).
4. Escape hatch: a line with the comment `-- player-text: ok` (unused today).

## 3. `tools/check_player_text.py`

`python tools/check_player_text.py [repo_root]` lexes every `.luau` under `src/client` and `src/shared` (quoted, long
`[[ ]]`/`[==[ ]==]` and interpolated backtick strings, including the literal parts around `{expr}`; `--` and `--[[ ]]`
comments skipped) and reports a whole-word, case-insensitive `joy` in any literal not allowed above, as
`file:line: "literal"`, exit 1. Clean = exit 0. Self-tested on a scratch file (comment, block comment, index key,
WaitForChild, kind compare, backtick with `{x.joy}` and nested braces, long string, "enjoy"/"joyful", marker line).

Before the change: `FAIL: 6 player-facing 'joy' in 14 files`. After:

```
OK: 0 player-facing 'joy' in 18 files (2084 string literals scanned)
```

(18 files: the scan includes W2/W3's `Fx`, `Sfx`, `HatchSequence`, `HatchMotionData` as they were on disk.)

## 4. Reveal card: `Hud.showReveal(result, opts?)`

`result = {buildingId, family?, rarity?, wasOwned, stampsAdded, ["repeat"]?}` (the server's Hatch result; building
name, family and rarity are read from `Buildings.byId[buildingId]`). `opts = {source?, cradle?, at?}`:
`source = "observer"` shows nothing; `"sequence"` (W2's onCard), `"fallback"`, `"legacy"` or nil show a card;
`cradle` (index) or `at` (CFrame/BasePart) is the world point for the card's Fx.

Layout (drawn px at phone scale 1, ShardUI pieces):

| Part | Landscape 844x390 (group 362 x 326, lifted 16 px) | Portrait 390x844 (group 250 x 580) |
|---|---|---|
| Card (`Card.new`, name + family icon + Place button) | md 200 x 305 at (0, 20); name 19 px (Rare 21) | lg 250 x 384 at (0, 63); name 24 px (Rare 26) |
| Name fit | shrink to one line, min 15 px, wrap only if 15 px still overflows ("Grand Market Hall") | same |
| Rarity tag (shape + word, `UI.rarityTag`) | (-8, 0); Common/Uncommon 28 px shape + sm badge; Rare 40 px star + md badge | (-8, 49); Rare (-8, 53) |
| Family chip (icon + word) | 146 x 51 at (216, 20) | 120 x 51 at (0, 0) |
| "New!" (green) / "Again" (slate) badge md | 146 x 41 at (216, 79) | 120 x 41 at (130, 5) |
| "+1 stamp" / "+2 stamps" chip | 146 x 51 at (216, 128) | 120 x 51 at (0, 459) |
| Mini Blueprint meter ("Home Book" + bar + n/24) | 146 x 54 at (216, 185) | 250 x 54 at (0, 518) |
| "Already hatched" (repeat results) | (216, 242) | (0, 30) |
| Place (primary, card button, green + check) | 168 x 55 (measured before) | lg button, 72 tall |
| Store (slate; only after the tutorial, as before) | 146 x 55 at (216, 270) | 120 x 55 at (130, 459) |
| "+n more" badge (cards waiting) | attached to the card's top-right corner | same |

Rarity styling on the card (every tier keeps shape + word; colour is never the only cue):
- Common: plain card, circle + "Common", `chime_common`.
- Uncommon: accent frame around the card (6 px out: 4 px cyan line inside a 7 px dark line, radius 22) + diamond +
  "Uncommon", `chime_uncommon`.
- Rare: larger tag (40 px star + md "Rare" badge), name 2 px larger, amber frame (5 px), the existing slow amber rays
  behind the card (8 s per turn), and a slow shimmer (a soft white band sweeping the card art in 1.8 s every 4 s,
  clipped above the Place button, takes no input), `flourish_rare`.
- Reduced motion: no rays, no shimmer (also stops if Less motion is switched on while the card is open), no Window pop,
  no stamp flight (meter set at once); the card fades in (a dark veil clears over 0.15 s, taps go through at once).
  Everything above is still shown.

Fx/Sfx on a card: `Sfx.play(chime_common | chime_uncommon | flourish_rare, {rarity, family})` always;
`Fx.play("rarity_ring", EggAnchor + 1.9 studs (shell seam), {rarity, family})` for Uncommon/Rare only when the source
is not `"sequence"` (the sequencer rings the world itself; Fx folds a duplicate ring anyway).

### Queue behaviour
- Every call appends to a queue; one card is open at a time. A card closes with Place, Store, or a scrim tap (scrim only
  after the tutorial, as Store). The next card opens 0.25 s later.
- While the player is placing a building (`Placement.active`), the next card waits; it opens when placement ends
  (`Placement.changed`) or at the 1 Hz check. So Place on card 1 of 3 lets you place, then card 2 appears.
- Never lost: a card that closes another way (close key, another dialog) is noticed by its `Visible` change or by the
  1 Hz watchdog (not open for > 1 s) and the queue moves on; a card that throws while building becomes a toast
  "New Cottage! In storage". The same result table is never queued twice (weak set), so W2's onCard plus the HUD's
  timeout fallback cannot double a card. Two different results for the same building both show.
- "+n more" badge on the card while others wait. `Hud.revealQueued()` = waiting + open.

### Hatch wiring (`onHatch` in Hud; for the lead / W2)
Matched against W2's `HatchSequence.luau` header as it was on disk (play(ctx) -> handle?, resultPromise as a yielding
function, onCard(result, info), handle:cancel()).
- If `src/client/HatchSequence.luau` exists and exposes `play`, `onHatch` calls `HatchSequence.play(ctx)` at the tap
  with `ctx = {cradle = rec.model, eggModel = rec.egg, eggType, family, result = nil, resultPromise, reducedMotion,
  onCard}` (rec = `World.cradleRecord(index)`), and does **not** call `World.playHatch` (W2: do not also start the
  own-plot sequence from `World.playHatch`; observer sequences for other plots are W2's). Then it sends `Hatch`.
- `resultPromise = function() return p:await() end`: yields until the reply, returns `(true, result)` or
  `(false, err)`. `ctx.result` is also filled when the reply arrives.
- `onCard(result, info)` opens the card with `source = "sequence"` (if it passes nil, the reply is used).
- No card 5 s after a good reply: the HUD opens it with `source = "fallback"`. A refused request:
  `handle:cancel()` (pcall), `World.cancelHatch`, toast.
- No module, no cradle record/egg model, `play` returns nil (ignored) or throws: the old built-in path (World motion,
  card at the pop peak, Rare +0.8 s), so a card always comes.
- A second tap on a cradle already hatching is ignored (`World.hatching[index]`).
- `HACClient` inits the optional modules once, before `State/World/Hud.start`, all guarded:
  `Fx.init({reducedMotion})`, `Sfx.init({reducedMotion, volume = 1})`, `HatchSequence.init({Fx, Sfx, Hud})`
  (reducedMotion = `function() return UI.Motion.reduced end`).

## 5. Small accents (guarded, one focal point each)

- **Wish claim**: `Sfx.play("wish_claim")` plus ONE visual focal point. Board stays open (normal play): the claimed
  row's reward egg chip (its screen centre is read before the request, since the row is rebuilt); 6 small amber stars
  burst 44 px out of it and shrink (0.45 s, Modal gui, ZIndex 60); reduced motion: one static star for 0.5 s. Tutorial
  (the claim closes the board): `Fx.play("wish_claim", HumanoidRootPart, {family})`, the point W3 tuned it for
  (Fx itself plays nothing for it under reduced motion).
- **Maple Lane**: bigger banner (landscape 296 x 136 at y 66, x 274..570; portrait 340 x 136 at y 292), lines
  "Maple Lane!" (30 px, fit min 24), "City Charm 20 + 3 families" (16 px, fit min 13), egg icon + "New cradle: 3
  cradles" (17 px), a small cross as the dismiss cue. The whole banner is one tap target that dismisses it; nothing else
  is blocked. Auto-hides after 5 s (reduced motion 2.5 s, no pop). `Fx.play("maple_lane", own plot Sign part)` +
  `Sfx.play("maple_lane")` once per session. Triggered only by the state change that sets `goals.mapleLane`, and a
  session flag means it never repeats (a state that loads already done sets the flag without celebrating).
  Toasts (coach line, now ZIndex 60) draw over the banner.
- **City Charm meter**: when the total rises the number counts up from the old value (0.3 to 0.9 s, Quad out) and one
  soft amber ring grows off the chip and fades (0.5 s). A fall or reduced motion: the number is set at once, no ring.

## 6. Phone readability (reasoned from sizes; not run)

Assumed safe areas from UI_PLAN: landscape notched ~750 x 311 Core-UI-safe / ~750 x 369 device-safe; portrait ~390 x 705.

| Element | Container | Text | Notes |
|---|---|---|---|
| Meter chip "Charm 23" | Chip sm 128 x 51 (was 116) | 16 px | ~8 chars; ticks moved to x 132/166/200 (step 34, was 36), card stays 232 wide |
| Family ticks | 3 x 32 x 40, icons 28, check 16 | - | gap between icons 6 px |
| Goal line "Maple Lane: 20/20 City Charm" | label 230 x 18 at (2, 52) | 14 px (13 px / short form fallback by metrics) | estimate at 0.55 em: ~214 px + stroke at 14 px |
| Goal bar | 226 x 32 at (0, 72) | - | was 150 + a 70 px count |
| Coach line "City Charm 23! Lovely town" | chip auto width (<= 366), holder 340 | 16 px | ~280 px: landscape x ~282..562, clear of the card (ends 244) and the top-right buttons (start 631) |
| Wish kind caption "Charm" | 58 x 16 | 12 px | ~35 px |
| Wish text "Reach City Charm 23" | 142 x 58 (L) / 220 x 50 (P) | 15 px | 2 lines in landscape (3 fit), 1 in portrait |
| Reveal | see section 4 | name 19/24 (+2 Rare), fit >= 15 | landscape group top ~5 px under the device-safe top on a notched phone, bottom ~38 px above the safe bottom |
| Maple banner | 296 x 136 (L) / 340 x 136 (P) | 30 / 16 / 17 px | L: x 274..570 vs left row end 272 and top-right 631; P: y 292..428 vs left 2 x 2 end 286, tray top ~441 |

## 7. Eyeball in Studio (simulated 844x390 and 390x844 via the `preview` hook)

1. Meter chip: does "Charm 23" fit the 128 px Chip without clipping (the pack measures the icon outside its auto width)?
   Do the ticks at 34 px steps still read as three items (also with the word fallbacks "Home/Green/Shop" when icons fail,
   which already overflowed 28 px before)?
2. Goal line: which form/size was chosen (`Hud.el.joy.longForm`, `Hud.el.joy.count.TextSize`); does it clip at 230 px?
3. Reveal "Grand Market Hall" at both orientations (md and lg card; `NameLabel.TextSize` after fit, `TextWrapped`).
   The fit reads the label's `AbsoluteSize` while the dialog is still hidden: if that is 0 it falls back to card width - 24.
4. Rare: star tag size and overlap with the card top; shimmer band stays inside the card art and above Place;
   rays + frame + shimmer together are not too busy; Uncommon cyan frame vs Common plain in greyscale.
5. Portrait: the Rare tag at y 53 must not cover the family chip (ends y 51) or the "New!" badge.
6. Queue: `HAC_ClientDebug:Invoke("reveal", r1)` three times quickly with different tables: one card at a time, "+2 more",
   Store/Place advances, Place waits for placement to end; `info.revealQueued`.
7. Reduced motion: card fades (no pop), everything visible, no rays/shimmer/flight; claim burst replaced by one star.
8. Maple banner position at both orientations, tap-to-dismiss, the coach line toast over it.
9. Wish claim burst position over the reward chip (Modal gui coordinates).
10. `python tools/check_player_text.py` stays clean after W2/W3 merge.

## 8. Not verified

- Nothing ran: no Luau parser or Studio was used. TextService metrics, pack internals (Chip label width, Card
  NameLabel size, Badge.attachTo overhang, Window's Visible handling on close) are assumptions.
- That `World.playHatch` is skipped when the sequencer exists (and nothing else starts an own-plot sequence) must be
  confirmed with W2 at integration.
- W2/W3 modules appeared while this was written; their APIs were read (not run) and matched as described above.
- `Sfx.play` opts carry `family`, which Sfx ignores (harmless).
