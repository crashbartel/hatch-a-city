# Effects and sound for the egg pass (W3)

Author: Opus worker W3 (claude-opus-5-5), 2026-11-12. Files: `src/client/Fx.luau`, `src/client/Sfx.luau`, this doc.
Contract: `docs/EGG_PASS.md`. **Files only: nothing here was run in Studio. No Luau runner exists locally; both modules were
checked by reading only.** Every built-in asset path below is "assumed present, verify in Studio".

## API (as built)

```lua
Fx.init({ reducedMotion = function() return UI.Motion.reduced end })
Fx.play(name, at, opts)   -- at: CFrame | BasePart | Model | Attachment | Vector3; opts: { family, rarity, scale, step }
Fx.stopAll()
Fx._stats()               -- { emitters, particles, lights, ringBlocks, active, played, dropped, culled, preempted, errors, caps }

Sfx.init({ reducedMotion = function() return UI.Motion.reduced end, volume = 1 })   -- volume: number or function
Sfx.play(name, opts)      -- opts: { at, step, rarity, volume }
Sfx.setVolume(v)  Sfx.stopAll()  Sfx._stats()   -- stats: { played, silent, loaded = {ids}, failed = {ids} }
```

- Both modules require nothing, never yield, wrap all work in `pcall`, and do nothing in Edit mode or on the server
  (`RunService:IsRunning() and RunService:IsClient()`).
- `at` is the **focal point itself**; Fx adds no offset. Pass: egg top (`egg_ready_pulse`), crack seam (`crack_light`),
  shell seam y = 1.9 above the egg origin (`hatch_pop`, `rarity_ring`), cradle base (`cradle_wake`), building base
  (`building_land`), building top (`star_pop`), character root (`wish_claim`), sign or plot centre (`maple_lane`).
  A destroyed or unparented Instance makes the call a no-op.
- `opts.family` accepts `Home/Green/Shop` or `cozy/sprout/market` (and `starter_*`), any case. `opts.rarity` accepts
  `Common/Uncommon/Rare`, any case. `opts.scale` is clamped to 0.5..1.5 (rings stay <= 9 studs wide at any scale).
- `hatch_pop` with Uncommon/Rare **already draws the rarity ring**. Calling `rarity_ring` as well is safe: a second ring
  of the same rarity within 0.6 s and 3 studs is folded into the first (either call order).
- Sfx without `opts.at` plays 2D (own hatch, UI). With `opts.at` it is positioned, rolls off to 60 studs, and is
  skipped beyond 60 studs from the camera (other players' hatches).
- `Sfx.play("rarity_ring", {rarity = r})` is an alias for `chime_common` / `chime_uncommon` / `flourish_rare`.

Suggested hatch call order (W2): `cradle_wake` at wake; `crack_light {step = 1..3}` at crack1..3 (Fx and Sfx);
`hatch_pop {family, rarity}` + `Sfx hatch_pop` at pop; `building_land` + `Sfx building_land` at land; chime by rarity
at card. Reduced variant: `hatch_pop {rarity}` (gives the static ring glyph for Uncommon/Rare, nothing for Common) and
the chime.

## Look

Toy-like and chunky to match the voxel eggs: particles use **stepped size curves** (grow, hold, snap down twice:
1.0 -> 0.7 -> 0.4 of size) instead of a smooth shrink; rings are made of **neon blocks** (not a filled disc) whose radius
**snaps to the 0.2-stud egg grid** each frame, so they grow in visible steps. One focal point per effect; soft opaque
dust (LightEmission 0) is the darker contrast layer under bright sparkles. All emitters: `LightInfluence = 0`.

Family accents (`main` / `accent`): Home brick (205,96,72) / cream (255,236,200); Green fresh green (104,200,84) /
light leaf (206,246,160); Shop sunny yellow (255,206,64) / coral (255,124,104); no family: amber / warm white.
Rarity ring colours: Uncommon cyan (92,206,236), Rare gold-white (255,238,176) + amber (255,196,64). Colour is never
the only cue (see below).

## Effects

Particles = emit count (estimated alive for `Lifetime.Max`). "E" = pooled emitters used. Times in seconds.

| Effect | Prio | Focal point / shapes | Colours | Particles (E) | Duration | Light | Reduced motion | Sound (Sfx name) |
|---|---|---|---|---|---|---|---|---|
| `egg_ready_pulse` | 4 | 5 slow sparkles rising around the egg top | family accent -> main | 5 (1) | 1.3 | no | nothing (billboard says Ready) | `egg_ready_pulse`: two soft high pings |
| `cradle_wake` | 8 | straw dust puff at cradle base, opaque | straw | 6 (1) | 0.8 | no | nothing | `cradle_wake`: short swoosh, cut at 0.35 s; skipped in reduced |
| `crack_light` | 7 | glints shooting a fixed distance from the seam (high drag) | warm white -> family accent | 3 / 4 / 5 for step 1/2/3 (1) | 0.55 | no | nothing | `crack_light`: one tick per step, rising C-E-G; no step = all three; skipped in reduced |
| `hatch_pop` Common | 1 | small star puff out and up from the seam | family accent -> main | 10 (1) | 0.9 | no | nothing (card shows rarity) | `hatch_pop` pop + `chime_common` (1 note) |
| `hatch_pop` Uncommon | 1 | 16 sparkles + 6 soft puffs + ONE ring of 10 diamond tiles, 1.6 -> 6.4 stud diameter (outer edge ~7.3) | family; ring cyan | 22 (2) + 10 blocks | 1.0 | no | ring of 10 diamonds fades in place (no growth, no spin, no particles) | `hatch_pop` + `chime_uncommon` (2 notes) |
| `hatch_pop` Rare | 1 | 36 big sparkles + 20 lingering twinkles + TWO counter-spinning rings: inner 10 diamonds (5.2 dia), outer crown of 16 alternating tall/short blocks (8.0 dia, edge ~8.7) | gold-white, amber, family | 56 (2) + 26 blocks | 1.45 | 1 warm PointLight, range 10, 0 -> 1.6 in 0.2 s, hold 0.15, -> 0 in 0.5 s | both rings fade in place (no growth, no spin, no particles, no light) | `hatch_pop` + `flourish_rare` (5 notes, 0.6 s + tail) |
| `rarity_ring` | 1 | the same rings as above, on their own (Common: nothing) | as above | 0 + 10 or 26 blocks | 1.0 / 1.4 | no | static fade | `rarity_ring` alias -> chime by rarity |
| `building_land` | 3 | low dust skirt around the base, nearly horizontal | warm dust -> family accent | 10 (1) | 0.8 | no | nothing | `building_land`: soft thud |
| `star_pop` | 5 | 6 amber sparkles rising from the building top | gold-white -> amber | 6 (1) | 1.0 | no | nothing (Likes bubble shows the count) | `star_pop`: one high ping |
| `wish_claim` | 6 | 8 sparkles popping up and falling | amber -> family accent | 8 (1) | 0.9 | no | nothing (Wish Board shows Claimed) | `wish_claim`: two-note ping |
| `maple_lane` | 2 | ring of 14 square amber blocks (3 -> 8.1 dia) + tumbling leaves drifting down over 6x6 studs | maple orange/red, gold, amber | 22 (2) + 14 blocks | 2.2 | no | the square ring fades in place | `maple_lane`: 4-note rising arpeggio |
| `ui_tap` (Sfx only) | | | | | | | | pack Click, 0.25 |

Brightness ramps: particle transparency fades in over `max(0.15 s, ...)` of the shortest lifetime (keypoint at
`0.15 / Lifetime.Min`), rings fade in over 0.18-0.3 s and out over 0.45-0.6 s, the light ramps up over 0.2 s. Nothing
anywhere switches brightness in under 0.15 s.

## Budget

Hard caps in `Fx.luau` (constants at the top):

| Resource | Cap | How counted |
|---|---|---|
| Emitters alive | 6 | pooled emitter slots busy until `now + Lifetime.Max + 0.1` (the pool never grows past 6) |
| Particles alive | 250 | sum of `Emit(n)` counts whose `now + Lifetime.Max` has not passed (conservative: every particle assumed alive for the longest lifetime) |
| PointLights | 2 | pooled, `Shadows = false`, range 10 |
| Ring blocks | 80 | pooled neon Parts, created lazily |
| Distance | 150 studs | effects farther than 150 studs from `CurrentCamera` are skipped (`culled`) |

Worst cases: one Rare hatch = 2 emitters, 56 particles, 1 light, 26 blocks. Three Rare hatches at once (the sequencer's
max of 3) = 6 emitters, 168 particles, 2 lights (the third Rare loses its light), 78 blocks: inside every cap. Anything
more while those run (a `star_pop`, a `building_land`) needs an emitter: its priority is lower, nothing it may preempt
exists, so it is dropped (`dropped` += 1). A single tick of everything else is far below: e.g. `maple_lane` (2 E, 22 p,
14 blocks) + 2 Uncommon hatches (4 E, 44 p, 20 blocks) = 6 E, 66 p.

Over budget, in order: (1) stop running effects of strictly lower priority, least important first, until the new one fits
(`preempted`); (2) drop the light; (3) drop optional layers (Rare twinkles, Uncommon puff, Rare inner ring, Maple gold
leaves); (4) drop the effect. Priority: `hatch_pop` = `rarity_ring` > `maple_lane` > `building_land` > `egg_ready_pulse`
> `star_pop` > `wish_claim` > `crack_light` > `cradle_wake`.

Per frame: one shared `RenderStepped` connection, alive only while an effect runs (disconnected when idle); it moves at
most 80 ring blocks and one or two lights. Emitter properties are written once per burst, never per frame. All
instances live in `Workspace.HAC_Fx` (client-built, never saved); if something destroys that folder the pools are rebuilt
on the next play. `Fx.stopAll()` clears every emitter (`Clear()`), turns lights off, and returns ring blocks to the pool.

Sfx: one Sound per name (2D) and at most one positioned Sound per name, so at most 13 + 13 voices exist; each call
restarts its voice (choke). Cue volume <= 0.5 x master x `opts.volume`.

## Built-in assets relied on (all: assumed present, verify in Studio)

Textures (Fx):
- `rbxasset://textures/particles/sparkles_main.dds` (the default ParticleEmitter texture): all sparkles, leaves.
- `rbxasset://textures/particles/smoke_main.dds`: dust and soft puffs.

If a texture is missing the emitter draws nothing for that layer; rings (plain neon Parts) and the light need no assets,
so Uncommon/Rare still show their rings.

Sounds (Sfx), in candidate order per timbre (first one that loads is used):

| Timbre | Used by | Candidates |
|---|---|---|
| ping | chimes, flourish, `egg_ready_pulse`, `star_pop`, `wish_claim`, `maple_lane` | `rbxasset://sounds/electronicpingshort.wav`, `rbxassetid://105046954738586` (UI pack Click), `rbxasset://sounds/button.wav` |
| tick | `crack_light` | `rbxasset://sounds/clickfast.wav`, `rbxasset://sounds/button.wav`, pack Click |
| pop | `hatch_pop` | `rbxasset://sounds/snap.wav`, `rbxasset://sounds/clickfast.wav`, `rbxasset://sounds/button.wav` |
| thud | `building_land` | `rbxasset://sounds/action_jump_land.mp3`, `rbxasset://sounds/button.wav` |
| rustle | `cradle_wake` | `rbxasset://sounds/swoosh.wav`, `rbxasset://sounds/action_footsteps_plastic.mp3` |
| tap | `ui_tap` | `rbxassetid://105046954738586` (pack Click), `rbxasset://sounds/button.wav`, `rbxasset://sounds/clickfast.wav` |

The UI pack's sound ids come from `docs/UI_PACK_REVIEW.md` (Hover `107511012621133`, Click `105046954738586`); that
review marks their loadability **unverified** (remote fetch failed for every id, including controls, in Edit). The Hover
id is not used (too quiet / not tonal by its 0.08 volume role).

Fallback: on the first play (or `Sfx.init`) each candidate is probed once in a spawned thread
(`ContentProvider:PreloadAsync`, then `IsLoaded` and `TimeLength > 0`, 3 s timeout). A candidate still probing is tried
optimistically; a failed one is skipped; when every candidate of a timbre failed the cue stays silent
(`Sfx._stats().silent`). `Sfx._stats().failed` lists failed ids for QA.

Chime pitches: major pentatonic steps above the source pitch via `PlaybackSpeed` = 2^(semitones/12): 0, 2, 4, 7, 9, 12
-> 1.000, 1.122, 1.260, 1.498, 1.682, 2.000. Common = one note (E), Uncommon = two notes (C, G), Rare = five notes
C-D-E-G-C' at 0, 0.13, 0.26, 0.39, 0.6 s (total < 1.2 s with tail, limit 2.5 s). PlaybackSpeed also changes duration;
the ping is short so the arpeggio stays crisp. Notes of one cue share one voice, so each note cuts the previous tail.

## Rarity without colour and without sound

| Rarity | World effect (shape, count, size, motion) | Card (W4) |
|---|---|---|
| Common | no ring; one small puff (10 sparkles, ~3 studs) | circle + "Common" |
| Uncommon | ONE ring of 10 flat **diamond** tiles, ~7 studs wide | diamond + "Uncommon" |
| Rare | TWO rings: inner diamonds + outer **crown** of 16 alternating tall/short blocks, ~9 studs wide, counter-spinning; the biggest burst (56) and the only light | star + "Rare" |

In greyscale and muted the three remain different by ring count (0 / 1 / 2), ring size, and the crown silhouette. In
reduced motion the same ring glyphs appear statically (0 / 1 / 2 rings). The card always carries shape + word, so the
world effect is never the only cue.

## Flashing and photosensitivity

- No full-screen flash, no screen tint, no camera shake or FOV change anywhere in Fx.
- Largest bright area: the Rare outer ring, <= 9 studs across, made of separate small blocks (not a solid disc), at
  minimum transparency 0.2. At normal camera distance this covers well under a quarter of the screen.
- Ramp rule: every brightness rise takes >= 0.15 s (designed values 0.15-0.3 s); falls take 0.3-0.6 s. With the
  longest effect at 2.2 s and one rise per effect, a single effect produces at most 1 bright transition per second;
  `crack_light` steps are small (3-5 glints) and spaced by the animation (> 0.3 s apart). Max designed luminance change
  rate: full on (light 1.6 / ring at 0.2 transparency) over 0.2 s, one rise per effect, and
  never more than 3 flashes in any 1 s window (WCAG 2.3.1 style), even with three hatches at once (each Rare light rises
  once; the light pool caps simultaneous lights at 2).
- No saturated red large-area effect (Maple Lane reds are small tumbling particles).

## Reduced motion

`Fx.init({reducedMotion = fn})` is read on every play (the HUD's `UI.Motion.reduced`, which already merges the
"Less motion" setting and `GuiService.ReducedMotionEnabled`; if `init` was never called Fx falls back to
`GuiService.ReducedMotionEnabled`). Reduced: Uncommon/Rare rings and the Maple Lane ring fade in place (no growth, no
spin), every other effect plays nothing; no particles, no light. Sfx under reduced motion skips only `cradle_wake` and
`crack_light` (their visuals are not shown in the reduced sequence); the result chime still plays.

## QA checklist (Studio Play, client)

1. Command bar on the client: `local Fx = require(...Fx)`; `Fx.play("hatch_pop", workspace.CurrentCamera.CFrame * CFrame.new(0,0,-15), {rarity="Rare", family="Shop"})`.
   Expect sparkles, two rings (crown + diamonds) <= 9 studs wide, a warm glow rising over ~0.2 s. Repeat for Uncommon (one
   ring of diamonds) and Common (puff only).
2. Check textures load: sparkles and dust visible (if not, the two `rbxasset://textures/particles/*.dds` paths are missing).
3. Spam test: call Rare `hatch_pop` 5 times in one frame, then `star_pop` 10 times. `Fx._stats()` never shows
   `emitters > 6`, `particles > 250`, `lights > 2`, `ringBlocks > 80`; `dropped`/`preempted` rise instead.
4. `Fx.stopAll()` mid-effect: everything disappears at once; `_stats().active == 0`; no errors.
5. Destroyed target: `local p = Instance.new("Part", workspace); p:Destroy(); Fx.play("star_pop", p)` -> no error, nothing.
6. Distance: play at a point 200 studs from the camera -> `culled` += 1, nothing drawn.
7. Leak check: after 60 s of repeated plays, `#workspace.HAC_Fx:GetChildren()` <= 6 emitters + 2 lights + 80 blocks;
   the RenderStepped connection is gone when idle (no per-frame cost when `active == 0`).
8. Reduced motion on ("Less motion"): Rare/Uncommon show static fading rings only; Common, star pop, wish, dust,
   cracks show nothing; no light.
9. Sound: `Sfx.play("flourish_rare")`, `chime_uncommon`, `chime_common`, `crack_light {step=1..3}`, `ui_tap`.
   Listen for 5 / 2 / 1 rising notes and three rising ticks. Then print `Sfx._stats().failed`: any id there is a missing
   built-in or an unloadable pack id; confirm the next candidate plays instead.
10. Positioned sound: `Sfx.play("hatch_pop", {at = somePart})` 30 studs away is quieter; at 70 studs silent.
11. Mute: `Sfx.setVolume(0)` -> silence. Confirm nothing in the hatch flow requires hearing a sound (card shows all).
12. Edit mode: requiring Fx/Sfx and calling `play` in Edit creates nothing in Workspace or SoundService.

## Not verified

- Nothing was run: no Luau runner locally, no Studio use in this workstream. API names were checked by reading.
- Presence of every `rbxasset://` texture and sound above; the UI pack Click id's loadability (unverified in the review).
- How the stepped particle sizes and block rings look at the real camera distance and on a phone.
- `Attachment.WorldPosition` assignment on Terrain attachments for positioned sounds (standard practice; verify).
- Positioned voices live on Attachments under `Workspace.Terrain` (named `HAC_Sfx_<name>`), not inside SoundService:
  a Sound must be in the world to roll off. They still route through the `HAC_Sfx` SoundGroup.
