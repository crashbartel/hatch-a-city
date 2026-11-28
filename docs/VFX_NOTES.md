# VFX notes: mesh VFX pack, hatch + placement moments, three new egg shells (worker 10)

Owner: worker 10 (claude-opus-5-5), Suburban pass, 2026-11-12. Contract: `docs/SUBURBAN_PASS.md` sections 1, 3, 5.
**Files only: nothing here was run in Studio, and there is no Luau runner locally.** Blender ran in background mode
(`blender.exe --background --factory-startup --python <script> -- <mode>`). Checks done locally: Blender renders (read
and iterated), the `.mesh` re-reader, a Python port of the Fx mesh maths, the motion validator, the signature validator
and a block / bracket balance script over every changed Luau file. "Unverified" lists what only Studio can tell.

## 1. Files

| File | Role |
|---|---|
| `art/blender/hac_vfx_v1.py` + `.blend` | Mesh VFX pack generator (deterministic): 7 meshes, 7 painted alpha textures, contact sheet |
| `art/export/vfx_v1/rbxmesh/vfx_<name>.mesh` | `.mesh` v2.00, 36-byte vertices, UVs, double-sided, 1 unit = 1 stud |
| `art/export/vfx_v1/tex/vfx_<name>_t1.png` | 256 x 256 RGBA, white / greyscale (tinted by `SpecialMesh.VertexColor`) |
| `art/export/vfx_v1/manifest.json` | Files, tris, sizes, UV layouts, suggested tints and uses |
| `studio/ImportVfx.luau` | Edit-mode recipe: `ReplicatedStorage.HAC.Assets.Vfx/<name>` templates (not run) |
| `src/client/Fx.luau` | Mesh layer (pool, one stepper, budget), new effects, mesh versions, fallbacks, idles, debug |
| `src/client/Sfx.luau` | `place_settle`, `place_first` (+ `_common` / `_rare` / `_legendary`) from the 4 verified sources |
| `src/client/HatchSequence.luau` | Legendary / Mythic variants, rarity ring for every tier, render-scale miniature |
| `tools/motion_to_luau.py` -> `src/client/HatchMotionData.luau` | Derived variants: rare tightened, legendary, mythic |
| `tools/signature_to_luau.py` -> `src/client/SignatureData.luau` | Suburban theme input + `sb_lantern_estate` default |
| `src/client/Signature.luau` | Passes `aboveBase` (crown height above the model bottom) to Fx |
| `src/client/World.luau` | First-placement hook, `HAC_FxDebug` (Studio), Grid-based land rectangle (no hard-coded 8) |
| `art/blender/hac_eggs_v2.py` (+ `.blend`), `tools/vox_to_rbxmesh.py`, `art/export/eggs_v2/**`, `studio/{ImportEggs,EggManifest}.luau` | Eleven eggs, two-band palette `hac_egg_palette_eggs11.png` |
| `evidence/2026-11-12/suburban/vfx_pack_sheet.png` | Contact sheet: the 7 meshes over mid-grey, over dark, and the 7 textures |
| `evidence/2026-11-12/suburban/vfx_eggs_lineup_11.png` (+ `_grey`), `vfx_eggs_new_stages.png`, `vfx_eggs_suburban_pieces.png` | Egg renders |

Regenerate:
```
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_vfx_v1.py -- all
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background art/blender/hac_eggs_v2.blend --factory-startup --python art/blender/hac_eggs_v2.py -- eggs11
python tools/vox_to_rbxmesh.py
python tools/motion_to_luau.py
python tools/signature_to_luau.py
```

## 2. The mesh VFX pack (vault note "Mesh VFX Packs Built in Blender", reference `docs/reference/vfx_ref_mesh_pack.png`)

Same method as the reference: simple meshes whose UVs run along the motion, painted alpha textures made from periodic
fractal noise (seamless round a ring), animated only by scale / transparency / colour. Toy style: faceted silhouettes,
a stepped ring crown, alpha quantised into flat tones on the ring, dust and confetti textures. Warm colours come from
the tint; the textures are greyscale.

| Mesh | Tris (both faces) | Shape, UV, painted texture |
|---|---|---|
| `ring_soft` | 96 | 24-sided flat annulus r 0.55 -> 1, outer lip lifted 0.04. u around, v radial. Bright lip at 80 % radius (the hot leading edge as it expands), soft streaked body, fades to nothing inside |
| `ring_stepped` | 48 | Thin wall ring of 12 flat teeth, tall 0.6 / short 0.36 (a toy crown). u around, v up. Hot base line, vertical streaks, five flat alpha bands fading to the tips |
| `dust_puff` | 128 | Lumpy faceted 8 x 5 puff, diameter ~1. Spherical UV. Holey stepped cloud, alpha <= 0.62, lighter top, shaded underside (the contrast layer, never bright) |
| `sparkle_star` | 64 | Faceted 4-point star + a crossed side copy (reads from any angle). Planar UV. White core, long thin rays, soft bloom |
| `light_beam` | 144 | Open 12-sided column r 1 -> 0.6, height 1. u around, v up. Vertical streaks, hot band near the base, gone at the top |
| `confetti_sheet` | 48 | 12 cards frozen mid-burst in a disc r 1 (one draw call). 4 x 4 atlas: square, dot, star, ribbon |
| `crack_glow_arc` | 80 | Stepped zigzag ribbon round the front half of a radius-1 cylinder, centred on -Z (the camera side of the hatch frame). u along, v across. Hot core line, warm halo, flicker breaks, soft ends |

Pack total 608 tris, 7 textures of 256 x 256 (about 150 KB on disk). The contact sheet was read and iterated twice:
the first dust puff read as a grey rock (alpha too high), the confetti cards were too small; both fixed.

### Copy steps (local only, like the egg and theme art)
1. Copy `art/export/vfx_v1/rbxmesh/*.mesh` and `art/export/vfx_v1/tex/*.png` into `<Studio content>/HAC/vfx_v1/`.
2. Edit mode: `loadstring(R.ImportVfx.Source)()({})` (see the recipe header; `{textured = false}` and
   `{material = "Neon"}` are the variants to try).
3. Play: `HAC_FxDebug:Invoke("stats").meshReady` must be `true`; then `HAC_FxDebug:Invoke("all", "Legendary")`.
A changed texture gets a new name (`_t1` -> `_t2`): Studio serves a stale cached texture under an old path.

## 3. The alpha-texture question (check this FIRST in Studio)

What I know: a `SpecialMesh` with `TextureId` does not use `Part.Color`; `SpecialMesh.VertexColor` multiplies the texture
(that is how the egg crack glow is brightened today, `docs/EGG_PASS_RESULTS.md` fix 4); Neon does not glow through a
texture. Classic accessories used transparent texture pixels on SpecialMesh, so I expect alpha to be respected, but I
could not verify it in this Studio build. Uncertain: (a) whether texture alpha renders transparent or as a cutout on a
SpecialMesh FileMesh; (b) whether a part needs `Transparency > 0` to be blended / sorted (Fx never sets less than 0.05,
so every VFX part is always in the transparent pass); (c) MeshPart is NOT used on purpose: a MeshPart shows its `Color`
through transparent texture pixels.

Fallback, one flag: `Fx.MESH_MODE` (or `HAC_FxDebug:Invoke("mode", ...)`, or `Fx.init{meshMode = ...}`):
- `"alpha"` (default): textured templates.
- `"geometry"`: the SAME meshes with `TextureId` stripped on take; fades only through `Transparency`, tinted through
  `Part.Color` (Fx sets it) x `VertexColor`. The shapes were designed to read without the texture (stepped crown, star
  silhouette, tapered beam, zigzag arc, cards); `ImportVfx` keeps the id in attribute `VfxTexture`, so switching back works.
- `"off"`: every effect plays its old particle / neon-block version (also what happens automatically when any of the 7
  templates is missing).

What to check, in order:
1. `HAC_FxDebug:Invoke("preview", "rarity_ring", "Mythic")` over the grass and over the dark plot: are the beam's top and
   the ring's inside see-through (alpha works), black / white boxes (alpha ignored), or hard-edged (cutout)?
2. Tint: `preview("place_first_legendary")` must be orange-gold, `preview("crack_light")` amber. White means VertexColor
   is not applied; then try `ImportVfx({material = "Neon"})`.
3. Brightness: SmoothPlastic is lit by the sun; if the glows read dull on the shadow side, try Neon (unlit?) or raise
   `glow` (VertexColor > 1 is what bloom picks up).
4. Ground rings: `preview("place_settle")` on a real plot from the Build-view angle: no z-fighting (the ring sits 0.06
   above `at` and its lip is lifted 0.04; if it flickers, raise `offPos` in `MESH_PLANS.place_settle`).
5. Sorting: several rings + a beam at once (`preview("rarity_ring", "Celestial")`) from several angles: popping order is
   expected with stacked transparent parts; if ugly, drop the `ring_soft` halo (it is non-essential).
6. Culling: stand 160 studs away and preview: nothing plays (`_stats().culled` rises).
If 1 fails: `Fx.setMeshMode("geometry")` and re-check 1-5; if the geometry look is not good enough, `"off"`.

## 4. Effects

Focal point = `at`, as before (Fx adds no offsets except the per-layer `offPos` documented here). "M" = mesh parts.
Every brightness rise ramps over >= 0.15 s (enforced in `meshL`, checked by the Python port over all 25 mesh layers).
No camera shake, no full-screen flash, no screen tint anywhere. Tier reads WITHOUT colour or sound: count, size, shape
and height differ per tier (colours are a secondary cue).

| Effect | Focal point (`at`) | Mesh version | Timing | Reduced motion | Budget (M / particles / light) |
|---|---|---|---|---|---|
| `place_settle` | building base (Placement, #9), `opts.footprint` studs | one dust `ring_soft` hugging the footprint, 0.72 -> 1.06 x half footprint | 0.32 s (in 0.15, out 0.17) | nothing | 1 / 0 / 0 |
| `place_first_common` (+ uncommon) | building top (World) | 3 small `sparkle_star`s pop and fan up | 0.7 s (+0.12 stagger) | nothing | 3 / 0 / 0 |
| `place_first_rare` | building top | 4 bigger stars, higher fan + 8 sparks | 0.7 s | nothing | 4 / 8 / 0 |
| `place_first_legendary` (+ Mythic / Celestial without a signature) | building top; base = top - height | `ring_stepped` rises off the base in steps + 5 stars spiralling base -> roof | 0.85 s | one static soft `ring_soft` at the base, 1.2 s | 6 / 0 / 0 |
| `crack_light` step 1-3 | seam CFrame (oriented: arc faces the camera) | `crack_glow_arc` round the seam, brighter (VertexColor 1.6 / 1.9 / 2.2) and taller per step, yawed per step; 2-4 glints | 0.55 s each | nothing (as before) | 1 / 4 / 0 |
| `hatch_pop` | seam | `ring_stepped` grows in steps (radius 1.6 / 2.0 / 2.4 / 2.6 / 2.8 / 2.8, height 0.8 -> 1.5 by tier) + `confetti_sheet` x 1 / 1 / 2 / 2 / 3 / 3 + Legendary+ 4 stars; sparks 8 -> 24; Rare+ warm light (old rule) | 0.55 s ring, 0.9 s confetti | nothing (the accent is rarity_ring's) | Common 2 / 8 / 0 ... Mythic 8 / 20 / 1 |
| `rarity_ring` (now called for every tier) | seam | Common small `ring_soft` (r 2.0); Uncommon wider (2.6); Rare ONE `ring_stepped` crown rising round the miniature (r 3.0); Legendary crown (3.4) + `light_beam` flickering gently twice (period 0.3 s, depth 0.45); Mythic / Celestial biggest crown (3.8) + tall steady beam (9 studs) + ground halo (4.2); Celestial + a second counter-spinning crown | 0.6 - 1.2 s | Rare+ ONE static soft ring, size by tier (2.4 / 2.9 / 3.4 / 3.8), 1.3 s; Common / Uncommon nothing | 1 / 1 / 1 / 2 / 3 / 4 |
| `building_land` | building base (scale 0.55 = cradle size) | 3 `dust_puff`s pop out in steps + a low dust `ring_soft` | 0.6 s | nothing | 4 / 0 / 0 |
| `egg_ready_pulse` | egg top | one soft `ring_soft` rising round the egg's shoulders + 3 sparkles | 1.0 s (in 0.3) | nothing (billboard says Ready) | 1 / 3 / 0 |
| `shop_egg_idle` (via `Fx.idle`) | pedestal top / egg bottom, `opts.rarity` = top rarity | a slow soft ring climbing the egg; Legendary+ a faint still beam | 2.4 s cycle, re-armed | one static soft ring that stays (20 s accent, re-armed) | 1-2 each; nearest 3 within 60 studs |
| `signature_estate_lights` `accent` | crown (CupolaLight); `opts.aboveBase` from Signature | 6 amber `sparkle_star` motes, two per level, drifting up level by level 0.7 s apart (matches worker 7's Level1/2/3 at 0.1 / 0.8 / 1.5 s) | 0.9 s each, ends ~2.5 s | nothing | 6 / 0 / 0 |
| `signature_estate_lights` `crown` | cupola | soft lantern halo (`ring_soft` facing the camera) 0.5 -> 1.7 + 6 warm sparks drifting up. No light (Mythic rule), no flash | 1.4 s (in 0.3) | one static halo, 1.5 s | 1 / 6 / 0 |

Fallbacks (no pack / mode "off"): every old effect is unchanged; new ones have particle / block versions
(`place_settle` dust skirt, `place_first_*` star puff or the block ring scaled up, `shop_egg_idle` three twinkles,
`signature_estate_lights` amber motes + the Mythic gem). `place_first_*` called twice at the same spot within 1 s is
played once (World and Placement may both route it).

### Hatch tier ladder (shape first)

| Tier | Motion (card time) | Pop | Rarity layer |
|---|---|---|---|
| Common | hop into the cradle (2.10 s) | small crown ring, 1 confetti sheet | small soft ring |
| Uncommon (= Common+) | one turn (2.32 s) | bigger ring, 1 sheet | wider soft ring |
| Rare | tightened hover + turn (2.70 s, was 2.90) | ring, 2 sheets, light | ONE stepped crown ring rising |
| Legendary | NEW: straight up, presents with a springy bounce, biggest squash, no spin (2.90 s) | taller ring, 2 sheets, 4 stars, light | crown + beam flickering twice |
| Mythic / Celestial | NEW: two-step toy rise, a full turn at the top, highest hover, heavy land (3.30 s) | tallest ring, 3 sheets, 4 stars, light | biggest crown + tall steady beam + ground halo (Celestial: second crown) |

Everything up to and including the pop is identical for every tier (validator), so nothing hints at the roll before it
(honest suspense, `docs/HATCH_SEQUENCE.md`). Tap-to-skip is unchanged: any tap after the 0.6 s guard jumps to the card
(the guard stops a triple click on Hatch from skipping); a tap before the reply is remembered. The reward is never
delayed: the card for Common stays at 2.10 s (<= 2.2). Research (`docs/RESEARCH_REWARDS_CRAFTSMAN.md`) asks for
~0.4 s Common / ~3 s Legendary / 4-5 s Mythic reveals; ours keep the 1.15 s anticipation (it masks the server round
trip), so I tightened what drags (the Rare hover) rather than lengthening Mythic past 3.3 s. `docs/RESEARCH_EGG_LOOP.md`
did not exist when this was written.

Miniature render scale: `HatchSequence` reads the plot render scale (worker 8) through `Grid.renderScale(id)` /
`Grid.artScale(id)` / `Grid.RENDER_SCALE` / `Grid.ART_SCALE` (relative to `Assets.Buildings`), default 1, and settles the
miniature at 55 % of the building AS RENDERED, still capped at 5 studs tall. Fx's default footprint uses
`Grid.CELL_STUDS` x the same scale x 0.92; World's land rectangle now uses `Grid.CELL_STUDS` / `Grid.HALF`.

## 5. Budget (hard caps in `Fx.luau`)

| Resource | Cap | Notes |
|---|---|---|
| Emitters / particles / lights / ring blocks | 6 / 250 / 2 / 80 | unchanged |
| VFX mesh parts alive | **12** | taken at start (delayed layers included), returned the moment a layer ends |
| Mesh instances kept | 20 | pool; past this an idle instance of another kind is destroyed |
| Idles | nearest 3 within 60 studs | `Fx.idle`; shop shimmer is priority 9 (preempted by anything) |
| Distance | 150 studs | as before |

Worst own cases: Celestial hatch = pop 8 + rarity 4 = 12 meshes (crack arcs still alive at the pop are preempted:
priority 7). Three Celestial hatches at once: optional layers drop, essentials are 2 (pop ring + first sheet) + 2
(crown + beam) = 4 each = 12. Legendary first placement 6; Mythic signature accent 6 + crown 1. Per frame: the same single
RenderStepped (disconnected when idle) writes Scale / Transparency / VertexColor of <= 12 parts and ONE BulkMoveTo.
Priorities: hatch_pop = rarity_ring 1 > signatures 1.5 > maple_lane 2 > place_first 2.5 > building_land 3 >
place_settle 3.5 > egg_ready_pulse 4 > star_pop 5 > wish_claim 6 > crack_light 7 > cradle_wake 8 > shop_egg_idle 9.

`Fx._stats()` adds: `meshes`, `meshPool`, `meshPeak`, `meshMode`, `meshReady`, `idles`, `meshPlays`, `fallbackPlays`,
`caps.meshes`, `caps.meshPool`.

## 6. Integration (what others call)

- **#9 Placement**: `Fx.play("place_settle", baseCFrame, {footprint = studs})` at confirm (optimistic) for every
  place / move; optional `Sfx.play("place_settle")`. Do NOT call `place_first_*` yourself unless you also skip
  `World.onPlaceReply`: World plays it from the reply (a duplicate within 1 s at the same spot is ignored anyway).
  Keep calling `World.onPlaceReply(reply, a)` for every successful Place (it needs `a.id`, `a.x`, `a.z`, `a.mode`).
- **#4 Shop**: `Fx.idle("shop:" .. key, "shop_egg_idle", pedestalTopCFrame or part, {rarity = topRarity, family = ...})`
  when a pedestal shows, `Fx.stopIdle(key)` when it goes. Static under reduced motion (Fx handles it, also mid-session).
- **#4 / lead (server, Rules)**: today's `city_xp` event is `{gained, xp, level}`: no building id, no rarity, no
  first-placement flag. World infers it (section 7) and misses exactly one case. Please add to the Place handler either
  `{kind = "first_place", id = id, rarity = def.rarity, x = x, z = z}` or `first = true, id = id, rarity = ...` on the
  `city_xp` event when `CityLevel.onPlaced` credited a never-placed id. World already consumes both shapes.
- **#7**: `signature_motion.json` was merged (authored, valid): accent = `level1` 0.10 s, crown = `CupolaLight` first
  shows at 2.30 s, focus `CupolaLight`. Re-run `python tools/signature_to_luau.py` after any re-export.
- **#8**: expose the render scale as `Grid.renderScale(id)` (or `artScale` / `RENDER_SCALE` / `ART_SCALE`), relative to
  the `Assets.Buildings` templates. If you bake the scale into the templates instead, return 1.
- **Lead (ImportEggs)**: re-copy `art/export/eggs_v2/rbxmesh/*.mesh` + `hac_egg_palette_eggs11.png` to
  `content/HAC/eggs_v2/` (and `rbxmesh_split` if used) and run ImportEggs WITHOUT the old `opts.texture` override (it now
  warns if an old palette name is passed). The 83 existing textured egg meshes (and all split meshes) are byte-identical; 30 textured + 131 split meshes are new.

## 7. First placement (World)

`World.onPlaceReply(reply, a)`: a `{kind = "first_place"}` event, or a `city_xp` event with `first = true`, or inferred:
a never-placed id earns `CityLevel.XP.FIRST_PLACE[rarity]` (10 / 15 / 25 / 40 / 60 / 100) and a re-place at most
`XP.PEAK` (10), so `gained > 10` (or `gained >= FIRST > 10`) = first. A first Common placed while the plot is below its
old peak earns exactly 10 and is treated as not first (missed, never wrong). Then: the reply's own `signature` event for
that id -> the signature is the moment (nothing extra); else `place_first_<rarity>` at the item's bounding-box top 0.25 s
after the reply (after Placement's settle), once per id per session. Moves, loads, rejoins, re-renders and store /
re-place never reach it (no Place reply, or no first XP).

## 8. Eggs: eleven types

New shells in `art/blender/hac_eggs_v2.py` (same 0.2-stud voxel style, four stages + ShellTop / ShellBottom / 3 shards +
CrackGlow), generic per-theme Peek motifs:

| Egg | Look | Peek motif | Tris (total / largest stage / shell) |
|---|---|---|---|
| `suburban` (first egg bought: the friendliest) | fieldstone footing, warm cream siding, a porch-light window band, slate-blue door with a lit porch dot, white trim under a slate-blue GABLED roof cap (cream gable triangle front and back), brick chimney nub | a little gable with white trim and a porch light | 2,706 / 608 / 584 |
| `storybook` | warm plaster between dark timber corner posts, an eave beam, a steep purple / blue coursed roof climbing to a spire with a lit tip | a timbered gable with a purple roof | 2,254 / 534 / 488 |
| `seaside` | white and aqua stripes, a coral float ring with white segments standing out from the shell, navy footing, a tiny lighthouse cap (lit lantern, navy posts, red roof) | a coral / white float ring | 2,624 / 644 / 564 |

All inside the budgets (stage <= 900, shell <= 900, egg <= 5,000). Palette: the first 32 colours keep their columns and
UVs (band 0, v = 0.5), 17 new colours are a second band (rows 0-63 and 192-255, v = 0.125), so every old egg mesh is
byte-identical. New file name `hac_egg_palette_eggs11.png` (the content changed). Iterations from reading the renders:
suburban roof cap too small (eave lowered to 1.8 / 2.6), storybook too dark (a post sat on the flat front face and a
middle beam: posts moved to the corners, the beam to the eave).

## 9. Debug hooks (Studio only)

`Players.LocalPlayer.HAC_FxDebug:Invoke(...)`: `"preview", name, rarity` (fxPreview: 24 studs in front of the camera;
`{stage = "crown"}` as the 4th argument for signature crowns), `"all", rarity` (every mesh effect 1.2 s apart),
`"freeze", true/false` (time scale 0 / 1 for particles, rings, lights and meshes), `"timeScale", n`, `"mode", m`,
`"stats"`, `"first", id, x, z` (the first-placement path on an own item). `HatchSequence.debug.freezeAt / timeScale` and
`HAC_SignatureDebug` are unchanged and freeze Fx with them.

## 10. Unverified

- Everything in the engine: texture alpha / tint / brightness on SpecialMesh (section 3), the look of every effect at
  game distance and on a phone, z-fighting of ground rings, transparency sorting, Luau compile / type errors.
- `Model:GetBoundingBox` tops for the place_first focal point on real Suburban art (yard pieces widen the footprint).
- That `UI.Motion` / `GuiService.ReducedMotionEnabled` reach Fx through `Fx.init` (HACClient's existing call).
- The derived Legendary / Mythic motions were validated as data only (Python evaluator), never seen.
- The inferred first-placement rule depends on CityLevel's XP table staying as it is.
- The eggs were seen only in Blender renders, not in Studio; `ImportEggs` + `EggManifest` were regenerated, not run.
- Whether `Fx.idle`'s 0.5 s task loop and `Fx.preview` behave in a live client; whether worker 4 calls `Fx.idle`.
