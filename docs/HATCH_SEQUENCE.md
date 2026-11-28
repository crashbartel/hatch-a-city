# Hatch sequence (W2)

Owner: W2 (Opus worker, claude-opus-5-5), 2026-11-12. Contract: `docs/EGG_PASS.md` ("Motion interface", "Sequencer /
FX / SFX / UI call contract"). Nothing here was run in Studio; see "Unverified" at the end.

## Files and pipeline

| File | Role |
|---|---|
| `art/blender/hac_hatch_motion_v2.py` | Generator: proxy boxes, one action per (variant, piece), markers, export, contact sheet |
| `art/blender/hac_hatch_motion_v2.blend` | Source of truth (actions `common.Egg`, `rare.Building`, ...; pose markers on every action; timeline markers + playback = `rare`) |
| `art/export/hatch_motion_v2.json` | Export, read back from the fcurves and checked against `fcurve.evaluate()` (worst diff 0.00005) |
| `tools/motion_to_luau.py` | Validates the JSON (see below) and writes `src/client/HatchMotionData.luau` |
| `src/client/HatchMotionData.luau` | Generated plain data: variants -> markers, hold, tracks -> keys |
| `src/client/HatchSequence.luau` | The sequencer (one shared RenderStepped loop, per-segment easing, no Tweens) |
| `src/client/World.luau` | v2 eggs, host claim/release, observer hatches, Ready pulse, star pops |
| `evidence/2026-11-12/hatch/motion_contact_sheet.png` | Rare variant at every marker plus 4 in-between frames |

Regenerate:

```
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_hatch_motion_v2.py
python tools/motion_to_luau.py
```

`motion_to_luau.py` refuses to write when: a marker is missing or out of order; a card time breaks its limit; a key
uses an unknown easing; **common / uncommon / rare differ anywhere up to the pop** (nothing before the pop may hint at
the roll); the Building or any shell piece is visible before the pop; the rare egg is not at rest at `crack3` or the
building is not settled at 55% and visible at `card`.

Data conventions (Roblox axes, studs, relative to the cradle's EggAnchor = egg bottom centre): `pos` = piece pivot,
`rotDeg` = `CFrame.Angles` order, `scale` about the pivot (Building: absolute, 1 = full size), `fade` 0 shown .. 1 hidden
(driven through `LocalTransparencyModifier`), `ease` = easing of the segment starting at that key (`linear`, `constant`,
`sine_in/out/inout`, `quad_in/out/inout`, `cubic_out`, `back_out`; same maths as Blender). The sequence frame is fixed
at the start: origin on the anchor, -Z toward the camera (horizontal), so "back" is always away from the viewer.

Pivots: Cradle (0, -0.4, 0), Egg (0, 0, 0), ShellTop (0, 1.9, 0), ShellBottom (0, 0, 0), Shard1 (0.95, 1.95, -0.55),
Shard2 (-1, 2, -0.35), Shard3 (0.15, 2.05, 1), Building (0, 0, 0).

## Timeline per variant (seconds)

| Marker | common | uncommon | rare | reduced |
|---|---|---|---|---|
| wake | 0.00 | 0.00 | 0.00 | 0.00 |
| squash | 0.24 | 0.24 | 0.24 | 0.00 |
| crack1 | 0.46 | 0.46 | 0.46 | 0.00 |
| crack2 | 0.70 | 0.70 | 0.70 | 0.00 |
| crack3 (hold point) | 0.96 | 0.96 | 0.96 | 0.00 |
| pop | 1.15 | 1.15 | 1.15 | 0.05 |
| rise | 1.20 | 1.20 | 1.22 | 0.05 |
| land | 1.80 | 2.00 | 2.48 | 0.30 |
| **card** (limit) | **2.10** (2.2) | **2.32** (2.5) | **2.90** (3.2) | **0.35** (0.5) |
| end | 2.45 | 2.70 | 3.35 | 0.50 |

Times are from the tap when the reply is in by 0.96 s; a slower reply adds the hold time (below) before `pop`.
The variant is chosen from `result.rarity` when the reply arrives (`reduced` is chosen at the tap from the motion
setting). Because everything up to the pop is identical for all three rarities, switching variant mid-flight is seamless
and the anticipation itself carries no information about the roll.

## What plays at each marker

| Marker | Motion | Fx (`Fx.play(name, at, opts)`) | Sfx (`Sfx.play(name, opts)`) |
|---|---|---|---|
| wake | cradle art bounce (squash 0.9, rebound), egg hops 0.1 studs | `cradle_wake` at cradle base | `cradle_wake` |
| squash | egg squash 0.9 (volume kept: 1.054 wide), back to rest | - | - |
| crack1 / 2 / 3 | rock ramps -4, +5, -7, +8, -10 deg; egg at rest at crack3. `CrackGlow` transparency drops to 60% / 30% / 0% of its own | `crack_light` at the seam, `{step = 1..3}` | `crack_light` `{step = 1..3}` |
| (hold) | while the reply is out: timeline frozen at crack3, gentle +-3 deg rock (1 s period, 0.3 s ramp in, 0.15 s out) | - | - |
| (1.06) | big anticipation squash 0.8 (1.118 wide), sharp (quad in) | - | - |
| pop | egg stretches (1.1) and the v2 egg body hides; ShellTop flies up, back and aside (tumbles, fades by 1.72); ShellBottom drops into the cradle with a squash, then sinks + fades by 1.70; shards arc out, spin and fade by 1.62. Old eggs (no shell pieces): the whole egg grows to 1.3 and fades out by 1.35 | `hatch_pop` at the seam, `{family, rarity}` | `hatch_pop` `{rarity}` |
| rise | miniature (clone of `Assets.Buildings/<id>`, parented only now) rises from 15% with stretch; uncommon: one full turn; rare: higher, slow hover with a full turn (1.8-2.2 s) | `rarity_ring` at the seam for Uncommon / Rare (Fx folds it into hatch_pop's ring) | `chime_common` / `chime_uncommon` / `flourish_rare` |
| land | drops onto the anchor with a squash (0.62 / 0.46), springs to 0.6 tall, settles at 55% | `building_land` at the building base, `{scale = 0.55}` | `building_land` |
| card | `ctx.onCard(result, info)` -> Hud opens the card (Place / Store usable at once) | - | (the card's own sounds are Hud's) |
| card..end | miniature holds at 55% then fades over the last 0.25 s (temporary local visual only) | - | - |
| end | cleanup, World drops the egg model | - | - |

Reduced variant: wake/squash/cracks are all at 0 and play nothing (no motion; Fx/Sfx for them are not called); the egg
waits still at 0 for the reply; then a 0.25 s cross-fade egg -> 55% building (0.05 - 0.30), card at 0.35, `hatch_pop`
and the rarity chime still play (Fx collapses itself to a glyph or nothing; sound is not motion), no `building_land`.

Observer (another player's plot): starts at pop - 0.12 (no wake, no cracks, no hold, no card), plays the pop with
`hatch_pop` (scale 0.8) and the shell pieces, sound only within 60 studs (positioned `at`), not started beyond 150 studs.
No miniature: the rolled building is not public (the server sends it only to the hatcher). If a result ever becomes
visible to others, pass it as `ctx.result` and the rise plays too.

## Call contract as implemented

```
HatchSequence.init({ Fx = Fx?, Sfx = Sfx?, Hud = Hud? })        -- HACClient calls it (W4)
HatchSequence.setHost({ claim = fn(ctx) -> boolean?, release = fn(ctx, reason, success) })  -- World.start calls it
handle = HatchSequence.play(ctx)                                 -- nil = ignored
  ctx = { cradle, eggModel, eggType?, family?, result?, resultPromise?, reducedMotion?, onCard?, onDone?, onSkip?,
          observer?, anchorCF?, eggOriginCF?, cradleArt? }
  resultPromise: function that yields and returns (true, result) or (false, err)  (or a result table)
handle:skip()  handle:cancel()  handle:resolve(result)  handle:reject(err)  handle:isActive()  handle:variant()
onCard(result, info)  info = { variant, skipped, interrupted, cardAt, elapsed }   -- default: Hud.showReveal(result, info)
onDone(reason, success)  reason = done | cancel | respawn | destroyed | error | timeout | shed
```

Who calls what today: the cradle's Hatch button -> `World.onHatch` -> `Hud.onHatch` (W4) -> `HatchSequence.play` with a
promise, `onCard` -> `Hud.showReveal(result, {source = "sequence", cradle})`; on a refused reply Hud calls
`handle:cancel()` and toasts; if no card came 5 s after a good reply, Hud shows it itself. When HatchSequence is
missing or refuses (`play` returns nil), Hud runs the old built-in motion (`World.playHatch` / `World.cancelHatch`,
unchanged). World is the host: `claim` stops the idle rock, sets `rec.playing` (renderEgg leaves the egg alone while
the server's `EggUid` clear arrives), fills `anchorCF`, `eggOriginCF`, `cradleArt` and an `onSkip` that sets
`Placement.suppressTapUntil` (so the skip tap does not also select the building behind). `release` on success destroys
the egg model and remembers its uid (`rec.hatchedUid`) so a late attribute cannot bring it back; otherwise it re-poses
and re-renders the restored egg (idle rock resumes).

Asset expectations (W1 / ImportEggs): `Assets.Eggs/<eggType>` Model whose children are named (optionally prefixed by
`<egg>_`) `Snug`, `Crack`, `Peek`, `Ready`, `ShellTop`, `ShellBottom`, `Shard1..3`, `CrackGlow`, `Ring`, `Root`; each a
Part or a Model of parts; geometry relative to the egg origin with the model pivot set like EggArt (World places it with
`anchor * template:GetPivot()`). Parts may use SpecialMesh (scaled through `Scale`) or MeshPart / plain parts (scaled
through `Size`). Shards rotate about their own centroid: a `Pivot` Vector3 attribute (egg space) if present, else their
pivot (`PivotOffset` / `WorldPivot`, which `studio/ImportEggs.luau` sets to the manifest centroid) when it is away from the
egg origin, else the proxy pivots above. ImportEggs ships every child except Snug at Transparency 1; World shows the
current stage (Transparency 0), CrackGlow only when Ready, the starter Ring in every stage, and keeps the shell pieces at
Transparency 0 but hidden through `LocalTransparencyModifier = 1` until the sequence fades them in at the pop.
Fallbacks: no `Assets.Eggs` entry for the type -> the family's egg in `Assets.Eggs` -> `EggArt` -> `Egg`.

## Interruption / cancel matrix

| Situation | What happens | Egg afterwards | Card |
|---|---|---|---|
| Tap anywhere (not on a GUI button), >= 0.6 s after the Hatch tap (was 0.35; see EGG_PASS_RESULTS.md), reply in | jump to `card`; skipped markers stay silent; miniature shown settled, then fades out | gone | at once |
| Tap to skip before the reply | remembered; when the reply lands the sequence jumps straight to `card` (no pop sounds) | gone | when the reply lands |
| Request fails / refused | Hud: `handle:cancel()` (also the promise rejects); every piece put back (CFrame, scale, size, LTM, glow), World re-renders Ready + idle rock; Hud toasts the friendly error | restored | none (toast) |
| Slow reply | holds at crack3 with a gentle rock; continues to the pop the frame the reply arrives | - | normal |
| No reply for 20 s (`HOLD_TIMEOUT`) | gives up visually, egg restored; a late good reply still opens the card (Hud fallback) | restored, then cleared by the server | Hud fallback |
| Respawn (CharacterAdded) | every running sequence ends: card at once if the reply is in, else the egg is restored and Hud's fallback shows the card after the reply | gone / restored | yes |
| Egg model or cradle destroyed / streamed out | detected the same frame (Parent check + Destroying); cradle art restored, miniature destroyed | - | at once if the reply is in, else Hud fallback |
| Error inside a frame step | pcall around every step; treated as an interruption (as above) | as above | as above |
| Second tap on the same cradle | the Hatch button is hidden while hatching (`World.hatching`), Hud ignores a second `onHatch`, `play` ignores a second sequence for a cradle, World refuses a claim while the egg is owned | - | one |
| Three cradles at once | three independent sequences (one shared loop); each has its own hold, variant, card; Hud queues the cards | - | three, queued |
| Fourth sequence while three run | own hatch: an observer sequence is dropped (`shed`) to make room; otherwise ignored (Hud falls back to the built-in motion) | - | - |
| Observer (other plot) | pop + shell pieces, no card, quiet past 60 studs, skipped past 150 studs; only if the plot owner is still in the server (a plot reset is not a hatch) | gone | none |
| Reduced motion toggled mid-sequence | the variant chosen at the tap stays; idle rock rules unchanged | - | - |

Never: forced camera movement, camera shake, full-screen flash, input sinking (the skip listener ignores
`gameProcessed` input and only adds a 0.6 s world-tap suppression).

## Reduced motion

- No idle rock (unchanged World rule), no Ready pulse motion (Fx decides; the call still happens).
- Hatch uses the `reduced` variant: egg stays still while the request is out, a 0.25 s cross-fade egg -> 55% building, the
  card at 0.35 s, the miniature fades out by 0.5 s. No cradle bounce, no shell flight, no shards, no rock, no rise.
- `crack_light` / `cradle_wake` / `building_land` are not called; `hatch_pop` and the rarity chime are (Fx reduces itself).
- Star stage pops: the existing tween pop is skipped (unchanged); `star_pop` Fx is still called (Fx reduces itself).

## Other World hooks (W2)

- **Became Ready**: when the own egg's stage changes to Ready while the player is in the server (the stage was already
  known as Snug / Crack / Peek), one `Fx.play("egg_ready_pulse", eggTop, {family})` + `Sfx.play("egg_ready_pulse")`.
  Eggs already Ready on join (or after a cancelled hatch) only idle-rock.
- **Star-stage gain** (any plot): buildings whose `Stars` rose are batched for 0.05 s; at most 3 `star_pop` play, one per
  building (top of its bounding box), nearest to the camera first; one `star_pop` sound if the nearest is within 60 studs.
  The existing add-on fade/grow pop and Likes bubbles are unchanged.

## Manual test checklist (Studio, for the lead)

Setup: sync `src/client` (new modules `HatchSequence`, `HatchMotionData`), run with W3 `Fx`/`Sfx` present; repeat the
starred items with `Fx`/`Sfx` removed (must still work silently) and with only `EggArt` (no `Assets.Eggs`).

1. * Fresh profile: hatch the starter cottage. Expect bounce, squash, 3 rocks with crack lights, big squash, pop, shell
   top flies away from the camera, building rises, lands in the cradle with a squash, card at ~2.1 s. No camera move.
2. Rare egg (force a Rare roll with the Studio test hooks): same until the pop, then a high hover with a turn, card at
   ~2.9 s, rare chime + ring. Compare against a Common: the first 1.15 s must look identical.
3. * Reduced motion on (settings): egg still, cross-fade to the building, card at ~0.35 s, no rock anywhere.
4. Tap the screen at ~0.5 s: card appears immediately (no pop sound), building shown settled then fades. The tap must
   not select a building behind the egg.
5. Network delay (e.g. Studio "Incoming replication lag" 1-2 s): the egg holds at the crack with a gentle rock, then
   continues smoothly when the reply lands. Nothing about the building is visible before the pop.
6. Refused hatch (tap Hatch on a cradle whose egg the server already cleared, or force an error): egg returns to Ready
   with its idle rock, a toast appears, no card, the cradle panel shows Ready + Hatch again.
7. Reset the character during a hatch (before and after the reply): no stuck egg / miniature / cradle pose; card appears
   (immediately, or via Hud's fallback within ~5 s of the reply).
8. Three ready cradles, tap Hatch on all three quickly: three independent sequences, three queued cards, no stuck egg.
9. Double tap Hatch on one cradle: one sequence, one card.
10. Second client watching: the other player's hatch pops (no card, no building, sound only nearby); leaving the server
    mid-egg must NOT pop their eggs.
11. * Leave an egg warming while standing nearby: one soft pulse + sound when it turns Ready; rejoin with a Ready egg:
    no pulse, just the idle rock.
12. * Neighbour bonus that adds stars to several buildings: at most 3 star pops, nearest first, one sound.
13. Old assets: with `Assets.Eggs` absent the EggArt egg squashes, rocks, then grows and fades at the pop; with only the
    placeholder `Egg` the same (parts scaled through Size).
14. Performance: MicroProfiler during 3 simultaneous hatches; `HatchSequence` frame cost should be a few hundred
    microseconds at most (one BulkMoveTo per sequence per frame, scale writes only on change).

## Unverified

Nothing was run in Studio (files only, no Luau runner here). Checked locally: the Blender export against Blender's own
curve evaluation; the JSON by `motion_to_luau.py` (limits, honest suspense, visibility before pop, evaluator hits every
key exactly); a rough block/bracket balance check of the Luau files. Not checked: Luau compile/type errors,
`BulkMoveTo` + `LocalTransparencyModifier` behaviour on SpecialMesh parts, the look of real v2 egg pieces (W1 assets
were checked against `studio/ImportEggs.luau` and the eggs_v2 manifest only, not seen in the engine), the observer trigger order
of attribute replication, Fx/Sfx option names beyond what `Fx.luau` / `Sfx.luau` document.
