# Signature placement moments (T7)

Owner: T7 (Opus worker, claude-opus-5-5), 2026-11-12. Contract: `docs/THEMES_PASS.md` sections 2, 3, 8, 9.
**Files only: nothing here was run in Studio, and no Luau runner exists locally.** The motion maths was ported to Python
and every default checked there. The Luau was checked by reading and by a block-balance script. See "Unverified" at
the end.

| File | Role |
|---|---|
| `tools/signature_to_luau.py` | Merges both themes' `signature_motion.json` (or the built-in defaults), validates, writes the data module |
| `src/client/SignatureData.luau` | GENERATED plain data, keyed by building id |
| `src/client/Signature.luau` | The player: one RenderStepped evaluator, a local clone, queue, observer mode |
| `src/client/Fx.luau` | 8 signature effects + 2 fallbacks; Legendary / Mythic / Celestial hatch rings; `Fx.has` |
| `src/client/Sfx.luau` | `signature_mythic`, `signature_celestial` (+ internal `signature_thump`, `signature_glint`); new rarity chimes |
| `src/client/World.luau` | Event routing (`World.onPlaceReply`), the observer hook, `stage2_extras`, Studio debug hook |
| `src/client/HatchSequence.luau` | Six-rarity mapping table, miniature height cap for tall buildings, `stage2_extras` |

Regenerate the data after T5 / T6 export:

```
python tools/signature_to_luau.py          # validate + write src/client/SignatureData.luau
python tools/signature_to_luau.py --check  # validate only
python tools/signature_to_luau.py --strict # refuse to write if any authored entry is invalid
```

## 1. Integration: what others must do

**T1 / the lead (HACClient): nothing is required.** `World.start` initialises Signature itself through
`World.startSignatures()`. It passes Fx, Sfx, `UI.Motion.reduced` and a Placement "is this model being moved" check. It also
hooks `Placement.onPlaced`, chaining any handler that was set before. If you want the init to be explicit as well, it is
idempotent:

```lua
-- HACClient, next to the other optional inits (optional):
init(optional("Signature"), "Signature", { Fx = Fx, Sfx = Sfx, reducedMotion = reduced })
```

**The event-routing call (T2 / T1).** Today no client code reads `result.events`: Hud works from state diffs, and only
`Placement.confirm` sees the Place reply (`Placement.onPlaced(a, reply)` is called for every successful Place / Move).
World hooks that slot, so the routing works with no edit. **If anyone assigns `Placement.onPlaced` after `World.start`
(for example Hud or the new Inventory), that handler must call:**

```lua
World.onPlaceReply(reply, a)   -- any successful Place reply; reads reply.result.events, plays {kind = "signature"}
```

The safest single line is in `Placement.confirm`, right after `if reply.ok then`:
`World.onPlaceReply(reply, a)`. Duplicate routing is harmless, because each `id@x,z` plays once per session. Move replies
carry no signature event, so they are ignored. If a different code path ever sends `Place` (for example Inventory placing
directly), it needs the same line.

**T3 (server):** `{kind = "signature", id, x, z}` in `result.events` of the `Place` reply, once per save per building id
(contract section 8). The client trusts it completely: no event, no moment.

## 2. Data schema (for T5 / T6 exports)

`art/export/<theme>_v1/signature_motion.json`. The hatch-motion key schema, per building id:

```json
{
  "version": 1,
  "buildings": {
    "ww_goldwind_mill": {
      "focus": "Hub",
      "variants": {
        "full":    { "duration": 2.6, "markers": { "crown": 1.45 },
                     "tracks": { "Sails": [ { "t": 0, "pos": [0,0,0], "rotDeg": [0,0,-300], "scale": [0.25,0.25,0.25],
                                              "fade": 1, "ease": "quad_out" }, "...",
                                            { "t": 1.3, "pos": [0,0,0], "rotDeg": [0,0,0], "scale": [1,1,1], "ease": "linear" } ] } },
        "reduced": { "duration": 0.5, "markers": { "crown": 0.3 }, "tracks": { "Sails": [ "..." ] } }
      }
    }
  }
}
```

- Track names are the Anim part names: `<id>_anim_<PartName>` → `PartName`, or the part's `AnimPart` string attribute.
- `pos` / `rotDeg` / `scale` are **offsets from the rest pose about the part's own pivot** (`PivotOffset`), in the
  building's art axes (Roblox axes as exported: +Y up, front = -Z). Rest = pos 0, rot 0, scale 1. `rotDeg` uses the
  `CFrame.Angles` order, and each channel is interpolated separately (so a -300 → 0 spin works).
- `fade` is 0 (shown) to 1 (hidden). It drives `LocalTransparencyModifier`. `"visible": true/false` is also accepted.
- `glow` (optional, default 1) multiplies `SpecialMesh.VertexColor`. This is how lit windows and lanterns brighten:
  Neon does not glow on textured meshes (EGG_PASS_RESULTS fix 4). It must end at 1.
- `ease` applies to the segment that **starts** at this key. Allowed: `linear`, `constant`, `sine_in/out/inout`,
  `quad_in/out/inout`, `cubic_out`, `back_out`. These are the same maths as HatchSequence and Blender.
- Markers: `crown` (the focal effect fires; Mythic and Celestial) and optional `accent` (the Celestial build-up stage,
  before `crown`). `end` is the duration, and `start` is 0. Building-level `markers` are accepted and merged into each
  variant.
- `focus` (optional) is the Anim part whose rest pivot is the focal point. The default is the top centre of the bounding box.
- Optional role-free layers (the defaults use them): `generic = {keys, span, order}` is one track for every Anim part
  that has no track of its own. Start offsets are spread evenly over `span` seconds, sorted by `order` (`y` bottom→top,
  `-y`, `x` left→right, `-x`, `radial` centre→out, `name`). `model = [keys]` is the whole-model rise used when a model
  has no Anim parts. Authored data without `model` keeps the default one.
- Limits enforced by the generator: full 2.0-3.5 s, reduced ≤ 0.5 s. Every track (and every staggered generic part, for
  1 to 10 parts) is at rest at `end`. Brightening segments (fade down or glow up) last ≥ 0.15 s and are not `constant`.
  When `manifest.json` exists, every track name and `focus` must be an Anim part of that building.
- Invalid or missing authored entries fall back to the default for that id. They are reported, and the run exits 1.
  A missing `reduced` variant is filled from the default.

## 3. Current status, export conventions handled, and the built-in defaults

**Status (last generator run): all eight ids are `authored`** from `art/export/wildwest_v1/signature_motion.json` (T5)
and `art/export/modern_v1/signature_motion.json` (T6). Both validate: every part ends at rest, durations are inside the
limits, and every track name is an Anim part in the theme manifest. `SignatureData.luau`'s header lists the source of
each id. Re-run the generator after any re-export.

Both exports use the hatch-motion v2 convention, which the generator converts:

- `pos` = the absolute pivot in model space (rest = the pivot). It becomes `pos - pieces[part].pivot`. This happens only
  when the last key sits on the pivot, so an offset export is left alone.
- Their markers are named after their own beats. FX_MARKERS (generator) maps the effect markers:

| id | crown (focal effect) | accent (Celestial build-up) | focus (focal point) |
|---|---|---|---|
| ww_goldwind_mill | `spin` 0.95 | - | Hub |
| ww_sunset_depot | `steam` 2.20 | - | SteamCap |
| ww_starfall_lodge | StarLantern first shows, 2.06 | `tier3` 1.35 | StarLantern |
| ww_sunstone_observatory | `glow` 2.20 | `rise` 1.15 | Sunstone |
| md_lantern_lofts | Windows3 first shows, 1.96 | - | bounding-box top |
| md_skylight_market | `awnings` 1.75 | - | bounding-box top |
| md_aurora_tower | Aurora first shows, 2.31 (overrides T6's `crown` 1.85 = the Crown part) | `floor3` 1.20 | Aurora |
| md_garden_spire | Ribbon3 first shows, 2.32 | `terrace4` 1.35 | bounding-box top |

  Reduced variants always use crown = `settle`. An export can override all of this with building-level
  `"fxMarkers": {"crown": "<marker>" | "visible:<Part>" | seconds, "accent": ...}` and `"focus"`.
- Modern parts fade in with `constant` steps, so they pop in. The generator reports these as warnings. The player
  slew-limits the fade-in of light parts (attribute `Emissive` or `StarStage`) to at least 0.15 s, so no light switches
  on in one frame. Opaque pieces may still pop in.
- T5's note "keep stage1_lights hidden until settle": in the clone, every part under a star-stage node stays hidden
  until `settle` (else `crown`) and then fades in over 0.25 s. The real model is untouched.
- T6's lit Anim parts carry attribute `StarStage = 1`. `World.applyStars` now shows or hides them by the star count like
  the stage nodes, and the hatch miniature hides them. The clone mirrors their Transparency, so at 0 stars the windows
  of a freshly placed building stay dark during the moment too.

Defaults are still built in. They are used when a theme JSON is missing, or for an id that is missing or invalid in it.

The defaults do not depend on part names. Every Anim part gets the `generic` track, staggered. A model with no Anim parts
(placeholder art) gets the `model` rise. Reduced (all ids): every part fades in and settles from 97 % to 100 % in 0.3 s,
the crown accent appears at 0.3 s, and the moment ends at 0.5 s.

| id (signature) | rarity | full | generic part motion (order, span) | accent / crown |
|---|---|---|---|---|
| `ww_goldwind_mill` (mill_unfold) | Mythic | 2.6 s | unfold from 25 % while spinning -300° → +12° → 0 about Z (hub axis); y, 0.25 s | - / 1.45 |
| `ww_sunset_depot` (depot_lanterns) | Mythic | 2.6 s | drop in from +0.8 and grow, glow 1 → 1.7 → 1 (lantern lights); x, 1.0 s | - / 1.70 |
| `ww_starfall_lodge` (lodge_stack) | Celestial | 3.3 s | tiers rise from -2.5 with squash / stretch; y, 1.25 s | 1.35 / 2.30 |
| `ww_sunstone_observatory` (observatory_open) | Celestial | 3.2 s | petals swing open from -75° about X, glow 1.5; radial, 0.6 s | 1.25 / 2.15 |
| `md_lantern_lofts` (lofts_lightup) | Mythic | 2.7 s | floors pop up from 10 % height, windows glow 1.8 → 1; y, 1.1 s | - / 1.75 |
| `md_skylight_market` (market_unfold) | Mythic | 2.5 s | panels unfold from 70° about X, awnings roll out (Z scale 0.15 → 1); x, 0.75 s | - / 1.55 |
| `md_aurora_tower` (tower_rise) | Celestial | 3.4 s | sections rise from -3, glow 1.9 → 1; y, 1.35 s | 1.40 / 2.40 |
| `md_garden_spire` (spire_bloom) | Celestial | 3.3 s | terraces fan out (-90° about Y) and grow; y, 1.1 s | 1.30 / 2.30 |

Whole-model rise (`model`): Mythic grows up out of the ground from its bottom centre (0.05 → 1.12 tall → 0.93 → 1) by
1.5 s. Celestial rises more slowly and holds the stretch, reaching rest by 2.35 s. The Python port checks every track ends at rest.

## 4. Beat by beat

Common to all: t = 0 is when the item model is found (≤ 3 s after the reply; usually the same frame). The real building is
hidden and its clone starts folded or hidden. The sound starts so that its top note lands on `crown` (Mythic lead 0.6 s,
Celestial 2.0 s). At `end` the clone is removed and the real building shown. Focal point = the crown (`focus` part or
bounding-box top). No camera move, no shake, no full-screen flash, no input taken.

| Signature | Motion | Accent (Celestial) | Crown effect (the focal point) | Sound | Reduced |
|---|---|---|---|---|---|
| mill_unfold | sails unfold and spin up | - | golden dust puff (opaque contrast layer), 18 gold sparkles, half fan of 9 sun rays behind the hub, gem hexagon (6 tiles) | `signature_mythic` | static gem hexagon (gold), 0.3 s settle |
| depot_lanterns | pieces drop in left to right, each glowing warm | - | 16 warm lantern sparks drifting up, a cream steam puff, gem in lantern amber | `signature_mythic` | static amber gem |
| lodge_stack | tiers rise bottom to top | motes rise into the top tier, a small gold ring of 10 tiles grows | the star lantern ignites: sunburst (8 gold rays + ring of 16), 40 star sparks, 18 lingering twinkles, golden dust, warm light 1.8 | `signature_celestial` | static 8-ray sunburst (gold) |
| observatory_open | dome petals open from the centre out, glowing | a fan of 9 sun rays spreads behind the sunstone + motes | sunburst (sun-orange rays, gold ring), 36 sun sparks, sky-blue twinkles, golden dust, warm light | `signature_celestial` | static sunburst (sun orange) |
| lofts_lightup | floors pop up one by one, windows light row by row | - | 14 confetti squares (teal / coral / sunny), 14 teal sparkles, teal gem | `signature_mythic` | static teal gem |
| market_unfold | glass panels unfold, awnings roll out | - | 12 confetti squares, 12 sunny sparkles, coral gem | `signature_mythic` | static coral gem |
| tower_rise | sections rise floor by floor, windows light | aurora ribbon (12 tiles, green / teal / violet) spirals up from 60 % below the crown | aurora crown: sunburst (teal rays, violet ring), 30 sparkles, 14 twinkles, 12 confetti, cool light 1.6 | `signature_celestial` | static teal sunburst |
| spire_bloom | terraces fan out bottom to top | a leaf / pink ribbon climbs the spire | petals bloom (10 pink / leaf tiles open out), sunburst (sunny rays, pink ring), 34 sparkles, twinkles, soft pink light | `signature_celestial` | static pink sunburst |
| fallbacks `signature_mythic` / `signature_celestial` | (any) | Celestial: rising motes | Mythic: amber gem + 18 sparkles. Celestial: gold sunburst + 40 sparkles + twinkles + light | as rarity | gem / sunburst |

Rarity reads without colour or sound. Mythic has one stage, **no light**, and the **gem hexagon** glyph, about 6.5 studs
wide. Celestial has two stages, one light, and the **8-ray sunburst + ring** glyph, about 8.5 studs wide, with more
particles and more blocks. These are the same shapes as the contract's rarity cues.

Sound (from the four verified sources only: pack Click as the "ping", pack Hover as the "tick", `action_jump_land` as the
"thud"). `signature_mythic` is 5 notes C-E-G-C'-E' at 0 / 0.12 / 0.24 / 0.36 / 0.6 s, plus a soft thump at 0.6. The cue
lasts about 1.1 s. `signature_celestial` is 8 notes rising C-D-E-G-A-C'-D'-G' at 0, 0.3 … 2.0 s, a thump at 2.0, and a
two-note glint at 2.15. The cue lasts about 2.6 s, under the 3 s limit. Missing sources make the cue silent, and nothing
depends on audio. Reduced motion keeps the sound, because sound is not motion. Observers hear it positioned, and only
within 60 studs.

## 5. Budgets

All inside the existing global Fx caps (6 emitters, 250 particles, 2 lights, 80 ring blocks, 150-stud cull).
Priority 1.5: below `hatch_pop` / `rarity_ring` (1), above everything else. E = emitters, P = particles, B = blocks
(rings + confetti), L = lights.

| Effect stage | E | P | B | L |
|---|---|---|---|---|
| mill_unfold crown | 2 | 28 | 15 | 0 |
| depot_lanterns crown | 2 | 24 | 6 | 0 |
| lofts_lightup crown | 1 | 14 | 20 | 0 |
| market_unfold crown | 1 | 12 | 18 | 0 |
| lodge_stack accent / crown | 1 / 3 | 12 / 68 | 10 / 24 | 0 / 1 |
| observatory_open accent / crown | 1 / 3 | 8 / 62 | 9 / 24 | 0 / 1 |
| tower_rise accent / crown | 1 / 2 | 10 / 44 | 12 / 36 | 0 / 1 |
| spire_bloom accent / crown | 1 / 2 | 8 / 48 | 12 / 34 | 0 / 1 |
| fallback mythic / celestial crown | 1 / 2 | 18 / 56 | 6 / 24 | 0 / 1 |
| any reduced | 0 | 0 | 6 (gem) / 8 (sunburst) | 0 |
| observer (crown only, essential layers, half particles) | ≤ 2 | ≤ 20 | ≤ 15 | 0 |

The worst own case is accent and crown overlapping: lodge 4 E / 80 P / 24 B / 1 L, or tower 3 E / 54 P / 48 B / 1 L.
Adding one Rare hatch in flight (2 E / 56 P / 26 B / 1 L) gives 6 E / 136 P / 74 B / 2 L, which is inside every cap.
Beyond that, hatch_pop preempts the signature (lower priority) and the signature preempts everything else. Brightness:
rings fade in over ≥ 0.2 s, lights ramp up over 0.25 s, particles fade in over ≥ 0.15 s, and glow keys ramp over
≥ 0.15 s (enforced by the generator). The largest bright area is the sunburst, about 8.5 studs of separate thin rays.

Per frame: one Signature RenderStepped connection, alive only while something plays or waits. It runs one BulkMoveTo
over the animated clone parts (≤ 10 mesh parts per building), with scale, fade and glow written only when they change.
The Transparency mirror covers ≤ ~15 parts. Fx keeps its own single connection.

## 6. Interruption matrix

The real item model is never moved, resized or recoloured. Only its `LocalTransparencyModifier` changes (hidden while its
clone plays), so "back to exactly as rendered" means destroying the clone and putting each part's own LTM back. Every
exit path checks this afterwards and repairs any mismatch (`debugInfo().stats.repaired`).

| Situation | What happens |
|---|---|
| Normal end | At `end`: clone removed, real model shown. Its Anim parts were never touched, so they are at the rest pose |
| `Signature.skipAll()` / `handle:skip()` / `Signature.skip(model)` | Ends now: clone removed, real shown. If the crown had not fired yet, the reduced accent (static glyph) plays once |
| Server re-renders the plot mid-play (same model, any of `BuildingId / CellX / CellZ / Rot / Key` changes) | Detected the next frame: ends (`rerender`), clone removed, real model shown wherever the server put it |
| Item model destroyed or streamed out mid-play (store, plot reset, sync replaced it) | `Destroying` / Parent check: clone removed, nothing else to restore |
| Error inside a frame step | pcall: ends (`error`), clone removed, real shown, `stats.errors` +1 |
| Second placement during a signature | Placement is never blocked (Signature takes no input), and a normal building does nothing here |
| Two signature buildings back to back | The second queues (its real model hidden so it does not show finished and then rebuild) and plays when the first ends. Third in line, or a queued one waiting > 5 s, snaps: shown finished at once + the reduced accent |
| Picking the playing building up (Move) | `Placement.changed` → `Signature.skip(model)`. While Placement holds the model, Signature leaves its LTM alone (Placement restores it) |
| Player leaves the plot (walks / visits) | The moment plays on (≤ 3.5 s, cheap). Fx is culled past 150 studs and own sound is 2D |
| Own plot reassigned / reset | `Signature.skipAll()`: nothing stays hidden |
| Reduced motion toggled mid-play | The variant chosen at the start stays (same rule as the hatch). Fx reads the setting at each call |
| Reconnect / rejoin / load / moving / store and re-place / re-render | Nothing plays: only the server event starts a moment, and the event exists once per save per id |
| Star-stage pop mid-play | Acts on the real (hidden) model as usual. The clone mirrors each part's Transparency (and static mesh scale) every frame, so lights appear in the clone too |
| Likes bubble after placement | Pinned to the real model's PrimaryPart, which never moves: unaffected |
| Hatch miniature of a themed building | Never plays a signature: the miniature is tagged `HAC_Miniature`, lives outside the plot, and its Anim parts sit at rest (= finished) |
| Fx / Sfx / SignatureData missing | Fx / Sfx: the motion plays silently, without effects. No data: catalog Mythic / Celestial ids get a generic whole-model rise |
| Clone impossible (Archivable locked) | `fx_only`: no motion and the building stays visible; the effect and sound still play |

## 7. Observers (optional server step)

The client side is built and guarded (`World.SIGNATURE_OBSERVERS = true`). It is inactive until the server sends
something. **Replication needed (one line in `PlotService`, owner T2, or in Game, owner the lead):** when the server
emits the signature event, after `PlotService.render` has made the item model, set

```lua
itemModel:SetAttribute("SignatureAt", Workspace:GetServerTimeNow())
```

on that cell's item model (`Items` child with matching `CellX/CellZ/BuildingId`). Attributes replicate with the model,
so no remote and no broadcast are needed. A client that is not the owner, whose character is within 80 studs of that
plot, and that sees a stamp ≤ 3 s old plays the cheap version: the whole-model rise, the crown effect only (essential
layers, half particles, no light, scale 0.8), and the positioned sound only within 60 studs. It is dropped if that
client is already playing something. Old stamps are ignored, so later joins, streaming and re-renders never replay. A
moved building is a new model without the stamp.

## 8. Studio debug hooks (Studio only)

`World.signatureDebugHook()` creates `Players.LocalPlayer.HAC_SignatureDebug` (BindableFunction) when running in Studio:

```lua
local h = game.Players.LocalPlayer.HAC_SignatureDebug
h:Invoke("play", "md_aurora_tower")          -- signaturePlay: preview on a local copy 30 studs in front of the camera
h:Invoke("play", "md_aurora_tower", 3, 4)    -- ... or on the own item at cell 3,4 if it is that building
h:Invoke("event", "md_aurora_tower", 3, 4)   -- the real path, as if the Place reply carried the event
h:Invoke("info")                              -- signatureInfo: Signature.debugInfo() (current, queue, stats, data sources)
h:Invoke("skip")                              -- Signature.skipAll()
h:Invoke("timeScale", 0.25)                   -- slow motion for captures
```

Also `Fx._stats()` (caps) and `Sfx._stats()` as before. HACClient's own `fxStats` hook shows the Fx side too.

## 9. Manual Studio checklist (for the lead / T8)

1. Sync `src/client` (new `Signature`, `SignatureData`). Play. `h:Invoke("info").data` lists 8 ids with their source.
2. `h:Invoke("play", id)` for each of the 8 ids, with placeholder art and with real art once imported. Expect the motion,
   one focal effect at the crown, and the sound top note on the crown burst. Celestial shows a build-up then a crown
   burst; Mythic is clearly smaller (no light, gem not sunburst). Afterwards `info().last.repaired == 0`, and no
   `HAC_Signature_*` is left in `HAC_ClientFX`.
3. Real path: place a Mythic for the first time on a fresh save (T3's event). The moment plays once. Store it and place
   it again, move it, rejoin: nothing plays.
4. Keep placing other buildings during the moment: no input lag, nothing cancelled.
5. Place two signature buildings within 3 s (fixture with both owned): the second waits hidden, then plays. With
   `h:Invoke("event", ...)` three times quickly, the third snaps to finished with the static accent.
6. During a moment: rotate or move the building, store it, reset the plot (`Game.debug` reset), reset the character.
   Each time the clone disappears, the building is whole and visible (or gone), and `info().last.reason` says why.
7. Reduced motion ("Less motion" on): a 0.5 s fade / settle, one static glyph at the crown (gem or sunburst), no
   particles, no light, sound still plays.
8. `Fx._stats()` sampled through a Celestial moment plus a Rare hatch (`fxWatch`): emitters ≤ 6, particles ≤ 250,
   lights ≤ 2, ringBlocks ≤ 80.
9. Hatch a themed Legendary / Mythic / Celestial (forced roll): card at about 2.9 s (rare motion). Legendary shows the
   wider diamond ring, Mythic / Celestial the gold crown ring with taller points. The tall miniature settles at ≤ 5 studs
   high. No signature plays during the hatch.
10. Star stages on themed art: a building with only `stage1_lights`, and one with `stage2_extras`, at 0 / 1 / 2 / 3 stars.
11. Second client (observer, after the optional server step): within 80 studs, a cheap rise + crown effect + sound
    within 60; beyond 80, nothing; joining after the moment, nothing.
12. Performance: MicroProfiler during a Celestial moment; Signature's RenderStepped should be well under a millisecond.

## 10. Unverified

- Nothing was run: no Studio, no Luau runner, no Blender. Compile and type errors in the Luau are possible. The checks
  were reading plus a block / bracket balance script.
- Whether `Model:Clone()` on a server-replicated item model behaves on the client as assumed: same descendants, attributes
  copied, and `LocalTransparencyModifier` not copied (it is set explicitly anyway). Whether `BulkMoveTo` and
  `SpecialMesh.VertexColor` on the clone look right.
- The art axes: the generic motions assume the importer leaves `Root`'s rotation equal to the Blender art axes (as
  `studio/ImportArt.luau` does for the classic art). PlotService's `facePorch` only changes `PivotOffset`, which the
  player ignores. The mill's spin axis (Z) and the hinge axes (X) are guesses until the real Anim parts exist.
- The authored motions were validated only as data (Python port of the evaluator, manifest names). Their look in the
  engine is unknown. The crown, accent and focus mapping (section 3) is my reading of each export's beats. The
  default motions (fallback only now) were never seen either.
- WildWest import recipe (`studio/ImportWildWest.luau`) did not exist yet. I assume it builds `Anim` parts like
  ImportModern: Root identity-rotated, `AnimPart` attribute, `PivotOffset` at the pivot, parts at the model origin.
- How T3 shapes the event: implemented exactly as the contract says (`result.events`, `{kind = "signature", id, x, z}`),
  and also tolerant of `reply.events`.
- Face-on rings (`face`), arcs, the climbing ribbon and the SmoothPlastic confetti were never seen. Their sizes are
  designed numbers, as with the egg pass before its integration fixes.
- The sound cues were not heard. Very high pitches (+19 semitones = PlaybackSpeed 3.0) on the pack Click may sound thin.
- The observer path needs the optional server line, and a second client to test it.
