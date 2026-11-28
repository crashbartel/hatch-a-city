# Classic Suburban: Legendaries + Mythic, merged manifest, import recipe (worker 7)

Owner: assignment 7 (Opus, claude-opus-5-5), 2026-11-12. Contract: `docs/SUBURBAN_PASS.md` section 2 (catalog, art
direction, envelope, budgets, naming, `estate_lights`, file split) and section 5. Briefs: `docs/RESEARCH_REWARDS_CRAFTSMAN.md`
section 1 (read and applied before finalising; see "Research reconciled"). Direction for the Mythic: the user's photo
`docs/reference/suburban_ref_craftsman.png`. Style and quality bar: `evidence/2026-11-12/themes/{modern,wildwest}_lineup_final.png`.

**Files only.** Blender 5.2.2 ran headless (`--background --factory-startup`). No Studio, no uploads, no downloads, no add-ons.

| File | What |
|---|---|
| `art/blender/hac_suburban_high_v1.py` | generator (imports the shared kit `art/blender/hac_suburban_kit.py` read-only) |
| `art/blender/hac_suburban_high_v1.blend` | scene `hac_suburban_high`, one collection per building, actions `<id>.<variant>.<part>` |
| `art/export/suburban_v1/high/` | `obj/`, `fbx/`, `rbxmesh/` (22 `.mesh`), `suburban_high_build.json`, `manifest_high.json`, `signature_motion.json` |
| `art/export/suburban_v1/manifest.json` | MERGED manifest over common + rare + high (12 buildings, 54 meshes) |
| `studio/SuburbanManifest.luau` | `return [==[<merged manifest json>]==]` |
| `studio/ImportSuburban.luau` | Edit-mode import recipe for all 12 `sb_*` models |
| `evidence/2026-11-12/suburban/art_*` | renders (below) |

## Renders (`evidence/2026-11-12/suburban/`)

| File | What |
|---|---|
| `art_high_lineup.png` + `_grey.png` + `_grey_400.png` | phase 1 line-up (last phase 1 iteration) |
| `art_high_lineup_final.png` + `_grey.png` + `_grey_400.png` | final 4-building line-up (Legendary x3, Mythic), all star stages |
| `art_high_closeups.png` | perspective close-ups of the four (front-left, final geometry) |
| `art_high_beauty_sb_lantern_estate.png` | dusk beauty shot (beauty only: stronger emission + 5 warm point lights; not the game look) |
| `art_high_signature_estate_lights.png` | 6 frames of `full`: t 0 / 0.48 / 1.30 / 1.85 / 2.25 / 2.75 (Base + Anim; a part with fade > 0.5 hidden) |
| `art_suburban_lineup_12.png` + `_grey.png` + `_400.png` + `_grey_400.png` | all 12, Common -> Rare -> Legendary -> Mythic left to right, labels name + rarity |

Line-up camera = the Modern line-up camera (ortho, 30 degrees elevation, building turned 32 degrees: the front faces the
viewer, slightly to the right; image right = model -X).

## Per building (numbers read back from the `.mesh` files)

Sizes are Roblox X x Y(up) x Z in studs. Footprint limit 7.4 x 7.4 (`K.FOOT`).

| id | Rarity | Tris / budget | Mesh parts | Size X x H x Z | Height cap |
|---|---|---|---|---|---|
| `sb_wraparound` | Legendary | 2,300 / 2,400 | 4 | 7.35 x 11.46 x 7.29 | 15 |
| `sb_turret_house` | Legendary | 2,386 / 2,400 | 4 | 7.25 x 14.28 x 7.32 | 15 |
| `sb_stonegate_lodge` | Legendary | 2,368 / 2,400 | 4 | 7.33 x 11.42 x 7.30 | 15 |
| `sb_lantern_estate` | Mythic | 3,160 / 3,200 | 10 | 7.26 x 16.08 x 7.27 | 19 |

For context (merged manifest): Commons 4.3-6.1 tall, Rares 8.2-9.6, Legendaries 11.4-14.3, Mythic 16.1.

### sb_wraparound, Wraparound Porch House (WIDE L)
- **Massing:** sage two-storey main body (ridge along X) + a front wing on the model's -X side (image right in the
  line-up) whose broad low gable (shingle-honey infill, knee braces) has a narrower attic gable climbing behind it to
  11.5 (the stacked gables), plus a lit dormer-height attic window and a metal finial. The porch wraps the front and the
  right side under two hip roofs that meet in a valley at the corner (reads as one roof turning the corner), with 7
  tapered columns on stone piers, white top rails, a small entry gable over the steps and a porch swing at the corner.
- **Objects (tris):** Base 1,724, stage1_lights 180 (windows, door lights, wall lantern, post lantern at the path),
  stage2_extras 244 (two hedges, two flower beds, shrub), stage3_resident 152 (resident by the swing).
- Research brief applied: chimney and bay dropped; 6-7 columns; continuous corner roof; grouped double-hung windows.

### sb_turret_house, Turret Corner House (TALL)
- **Massing:** blue two-storey body with a steep charcoal roof (ridge 9.1), a steep front cross gable on the right with
  fish-scale (saw-tooth) shingle bands in honey and slate over a 3-sided bay, and the round 10-sided cream turret at the
  front-left corner rising to 9.4 with two honey shingle bands, trim belts at each floor and a slate cone + finial to
  14.3 (the tallest Legendary, second only to the estate's finial). Small entry porch with turned posts and a spindle
  frieze, hanging lantern, picket fence with a gate gap, post lantern, brick chimney.
- **Objects (tris):** Base 1,846, stage1_lights 204, stage2_extras 184 (rose shrubs, flower bed under the bay),
  stage3_resident 152.
- Kit used: `turret` (+ my extra shingle bands), `bay_window`, `shingle_band`, `picket_fence`, `hanging_lantern`.

### sb_stonegate_lodge, Stonegate Lodge (BROAD stone arch)
- **Massing:** fieldstone ground storey (scattered dark stones), honey-shingle upper storey with dark timber posts and
  belt, a wide charcoal gable with dark rake trim, and two tall fieldstone chimneys at both gable ends (bookends, to 11.4)
  with log purlin ends poking from the rakes. In front: the porte-cochere, a projecting stone arch (opening 2.4 wide x
  3.2 high, keystone) carrying a half-timbered cream gable with a small lit window. Under the arch the wall and ceiling
  are dark timber so the arch reads as a hole at any size; a warm-wood double door with wall lanterns either side.
  Low stone garden walls with two lantern piers frame the drive.
- **Objects (tris):** Base 1,756, stage1_lights 168, stage2_extras 292 (firewood stack, shrubs, flowers on the walls),
  stage3_resident 152 (resident under the arch).

### sb_lantern_estate, Lantern Hill Estate (MYTHIC, signature `estate_lights`)
- **Massing (the photo distilled):** three roof tiers stepping up to a lantern cupola: (1) the low metal porch roof
  (standing seams) over a deep porch on four tapered white columns on tall fieldstone piers; (2) the stone accent wing
  (right in the model, left in the line-up) with navy shutters and its own honey front gable, and the charcoal main hip
  roof; (3) the big jettied attic gable from the photo (honey shingles, saw-tooth band, knee braces, king post, a lit
  double window + a small peak window), then the lantern cupola (dark drum, white posts, glazed lit lantern, slate
  pyramid, gold finial) at 16.1, the highest point of the theme. Landscaped approach inside the footprint: stone
  foundation terrace, broad steps, two stone gate piers with lanterns at the front edge, flagstone path, hedges, three
  flower beds, shrub, and a tall tree behind the left wing.
- **Objects (tris):** Base 760 (yard, foundation, porch deck, steps, gate piers + lantern housings, hedges, beds, tree),
  `_anim_Level1` 1,126, `_anim_Level2` 404, `_anim_Level3` 430, `_anim_PorchLantern` 36, `_anim_Windows1` 132,
  `_anim_Windows2` 72, `_anim_Windows3` 36, `_anim_CupolaLight` 12, stage3_resident 152 (resident on the porch).
  10 mesh parts.
- **Part split decision:** with 8 Anim parts + Base + resident the 10-part cap is used up, so the estate has **no
  `stage1_lights` and no `stage2_extras`**. All its lights are the 5 emissive Anim parts with `StarStage = 1` (World
  shows them from 1 star, like Modern's lit Anim parts); star 2 adds nothing visible on the estate (its yard is
  already in Base). If the lead wants a star-2 reward, merge `Windows3` into `Windows2` and use the freed part for
  `stage2_extras` (cost: the attic windows light with level 2).

## Signature `estate_lights` (Roblox axes: +X right, +Y up, front = -Z; pivots = Anim part `PivotOffset`)

| Part | Pivot (x, y, z) | Emissive / StarStage | full motion |
|---|---|---|---|
| Level1 | (0, 0.9, 0) | no | hidden until 0.10; rises from y 0.35 (scale 0.96/0.62/0.96) with fade-in over 0.15 s, overshoots to y 1.10 (scale 1.02/1.05) at 0.48, dips to 0.86 at 0.62, rest at 0.72 |
| Level2 | (0, 4.3, 0) | no | same shape, from y 3.45 at 0.80, overshoot 4.50 at 1.18, rest at 1.42 |
| Level3 | (0, 7.7, 0) | no | same shape, from y 6.85 at 1.50, overshoot 7.90 at 1.88, rest at 2.12 (carries the cupola body) |
| PorchLantern | (-0.9, 3.55, -1.6) | yes / 1 | fade 1 -> 0 linear 0.62-0.84 (porch lantern + both gate lanterns) |
| Windows1 | (0, 0.9, 0) | yes / 1 | fade 1 -> 0 linear 0.78-1.00 |
| Windows2 | (0, 4.3, 0) | yes / 1 | fade 1 -> 0 linear 1.48-1.70 |
| Windows3 | (0, 7.7, 0) | yes / 1 | fade 1 -> 0 linear 2.18-2.40 |
| CupolaLight | (-0.325, 12.15, 1.75) | yes / 1 | hidden at scale 0.55 until 2.30; fade in + grow to 1.10 by 2.52 (linear), settle to 1.0 at 2.72 |

- Markers `full` (3.0 s): start 0, level1 0.10, level2 0.80, level3 1.50, crown 2.30, settle 2.75, end 3.0.
- `reduced` (0.45 s): shells fade 0.6 -> 0 in place by 0.3; lights fade 1 -> 0 from 0.15 to 0.35 (cupola 0.20 to 0.42);
  markers start/level1-3 0, crown 0.42 (= settle; the tool uses settle for reduced), settle 0.42, end 0.45.
- Every track ends exactly at the rest pose (pos = pivot, rot 0, scale 1, fade 0): asserted at authoring, re-asserted
  on the exported keys, and the exported keys match `fcurve.evaluate` sampled every 0.005 s (worst diff 4.6e-7).
  Every brightening is a ramp of at least 0.15 s, never a constant step. The rest pose is the complete building, so
  the estate never looks unfinished if the motion never plays.
- `art/export/suburban_v1/high/signature_motion.json` uses exactly the Modern schema (`version 2`, `fps`, `buildings.<id>
  .{signature, markerNames, focus, pieces{pivot, object, mesh, emissive, starStage}, variants.{full, reduced}.{duration,
  markers, tracks}}`, keys `{t, pos (absolute pivot), rotDeg, scale, fade, ease}`). No `glow` keys (Modern has none).
- **Validated with the real `tools/signature_to_luau.py`** (scratch script, tool untouched, monkeypatched catalog, the
  high manifest as the part list): 0 errors, 0 warnings, 8 parts converted from absolute pivots to offsets, full 3.0 s
  crown 2.30, reduced 0.45 s crown 0.42.

**What the lead / VFX worker (assignment 10) must add to `tools/signature_to_luau.py` to merge it:**

```python
THEMES["suburban"] = os.path.join(ROOT, "art", "export", "suburban_v1", "high")      # signature_motion.json lives here
CATALOG["sb_lantern_estate"] = ("suburban", "Mythic", "estate_lights")                 # also appends to ORDER_IDS
FX_MARKERS["sb_lantern_estate"] = {"focus": "CupolaLight", "crown": ["crown", "visible:CupolaLight"]}
# defaults(): add a D["sb_lantern_estate"] entry (e.g. a copy of md_lantern_lofts'): load_theme reads
#   base[b]["variants"][name]["model"] for the no-Anim fallback and would KeyError without it.
# manifest_parts() reads <theme_dir>/manifest.json; the high folder has manifest_high.json, so either let it fall back to
#   manifest_high.json or point it at art/export/suburban_v1/manifest.json (merged), else the part-name check is skipped.
```
Crown = the cupola lantern lighting (2.30), focus = CupolaLight. No accent (Mythic). Suggested effect: warm amber
lantern sparks + the Mythic gem in amber (like `depot_lanterns`), cozy, not flashy.

## How the three Legendaries differ (massing, not colour)

| | Primary shape | Unique piece | Height | Reads at 400 px greyscale |
|---|---|---|---|---|
| Wraparound | wide, low L: porch roof skirt on two faces + stacked gables at one corner | porch on two faces, swing | 11.5 | as a broad gabled house with a skirt; weakest of the three at that size |
| Turret | tall narrow body + round tower | the cone spike (tallest Legendary) | 14.3 | yes: the cone is unmistakable |
| Stonegate | broad block between two tall chimney posts | the arch hole + twin chimneys | 11.4 | yes: two vertical posts framing a roof |

Checked on `art_high_lineup_grey_400.png` and `art_suburban_lineup_12_grey_400.png` (about 33 px per building).

## Why the Mythic is the standout with effects off

Tallest in the theme (16.1 vs 14.3), the only three-tier roofline, the only cupola (a lit lantern on top, the
highest light in the set), the only gate piers reaching the front edge, the most warm windows (5 lit parts: three window levels, the porch + two gate lanterns, the cupola), and the photo's materials together (stone wing, honey shingles, slate metal porch roof, white
tapered columns on stone piers). At 0 stars it is still a complete building with dark glass; the lanterns and windows
come on from 1 star.

## Research reconciled (`docs/RESEARCH_REWARDS_CRAFTSMAN.md`, arrived mid-task)

Applied: Wraparound drops chimney + bay, gets 7 columns and one turning porch roof; Turret gets fish-scale bands on
turret and front gable, bay under the gable, turned posts + spindle frieze; Stonegate gets chimneys at both gable ends,
log purlin ends, the arch as a dark hole, lanterns at the arch; Estate: three tiers, cupola highest point, gate piers at
the front edge, most warm windows grouped by level. Every Legendary has a lantern in stage1 and a resident in stage3.
Not applied: Wraparound h 12 (11.5), Stonegate h 12 (11.4), estate 17-18 (16.1: a taller cupola looked spindly);
Stonegate's log-rail balcony (budget); the turret's "accent colour" is slate on honey only.

## REQUEST FOR KIT (local helpers in my file; never edited the kit)

1. `arch_y(W, z0, H, w, zs, zc, y0, y1, mat)`: wall face with a round-headed opening built from convex pieces.
   (A concave ngon cap gets triangulated straight across the opening: the arch rendered solid in my first pass.)
2. `stones(b, side, dist, C, u0, u1, v0, v1, n, seed)`: scattered fieldstone blocks proud of a stone face.
3. `rail(...)` + `column_on_pier(...)`: porch top rail between column centres, pier + tapered column in one call
   (`craftsman_porch` puts the deck in the same builder, which the estate cannot use: deck in Base, columns in Level1).
4. Turret: an option for several alternating shingle bands (`turret(..., shingles=[...])`); I add extra rings myself.
5. Optional: `window(..., lit_colour=...)` / `wall_lantern(..., lit_colour=...)` so a lantern can use `lit_warm`.

## Regenerate

```
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_suburban_high_v1.py -- lineup    # phase 1 line-up only
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_suburban_high_v1.py -- all       # build, motions, export, convert, renders, .blend
python art/blender/hac_suburban_high_v1.py --check     # re-read the 22 high .mesh files (budgets, winding, UV columns)
python art/blender/hac_suburban_high_v1.py --merge     # merged manifest.json + studio/SuburbanManifest.luau (after any subset re-export)
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_suburban_high_v1.py -- lineup12  # 12-building line-up
```
The renders use the shared palette PNG if it matches `K.PALETTE` byte for byte, else a private regenerated copy
(`high/_palette_check.png`, printed as a warning; not the case at the last run). Rescale: set `K.FOOT` (one number).

Self-checks in the pipeline: tri budget, parts <= 10, footprint <= FOOT, height cap, nothing below ground (Blender
stats + kit converter), `.mesh` face count / 36-byte vertices / positive signed volume (winding) / UV columns ==
colours (kit `convert_set`), emissive objects one colour only, motion ends at rest + matches Blender evaluation. The
merge re-checks every mesh of all three subsets on disk, asserts unique mesh names and identical palettes.

## Merged manifest state

`art/export/suburban_v1/manifest.json` (format `hac-suburban-v1/1`): all three subsets present (common 13:13, rare
13:10, high 13:16 file times), 12/12 buildings, 54 meshes, palette identical across subsets, no report lines.
Each building carries `subset`; top-level `order` (Common -> Mythic), `missing` (empty), `copy` (the copy step).
**Re-run `--merge` if worker 5 or 6 re-exports after this.**

## Copy + import (the lead, Studio, Edit mode)

1. Copy (flatten) into `<Studio content>/HAC/suburban_v1/`: `art/export/suburban_v1/common/rbxmesh/*.mesh`,
   `.../rare/rbxmesh/*.mesh`, `.../high/rbxmesh/*.mesh` (54 files) and `art/export/suburban_v1/hac_suburban_palette.png`.
2. Put `studio/ImportSuburban.luau` and `studio/SuburbanManifest.luau` as ModuleScripts in `ServerStorage.HAC_Recipes`.
3. Command bar: `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportSuburban.Source)()(require(R.SuburbanManifest))`
   (any place; it refuses if `ReplicatedStorage.HAC.Assets.Buildings` is missing; replaces only the 12 `sb_*`).
   Options: `{ texture = "rbxasset://HAC/suburban_v1/<renamed>.png" }` if Studio serves a cached older palette,
   `{ only = { "sb_lantern_estate" } }`.

## What the lead must check in Studio

1. Facing: fronts (doors, porches, the arch) face -Z in the model and the porch side after World's 180-degree turn.
2. Palette loads on all 12 (no grey); Neon lit panes do not z-fight with the glass (they sit 0.03 proud).
3. 0 stars: the estate shows dark glass and no lanterns (StarStage parts hidden); 1 star: all its lights on. No
   emissive Anim part glows at 0 stars.
4. `h:Invoke("play", "sb_lantern_estate")` after the tool merge above: levels rise in order, porch + gate lanterns first,
   windows level by level, cupola last; ends identical to the placed building; reduced = 0.45 s fade.
5. Game camera on a phone frame: the three Legendaries distinguishable; the Wraparound vs the Foursquare in particular.
6. CollisionBox of the estate is the full 16-stud box (the cupola is thin); fine for placement, check it does not block
   anything it should not.

## Unverified

- Nothing ran in Studio: the import recipe was checked by reading only (Luau not executed); meshes never loaded in Roblox.
- The motion's look in the engine (scale about a base pivot with `BulkMoveTo`, fade on Neon parts) is unseen.
- `signature_to_luau.py` integration was only simulated (monkeypatched in a scratch script); the tool itself is not changed.
- Line-up heights are the art's; the in-game scale depends on worker 8's cell decision (`K.FOOT`).
- The beauty render's dusk lighting is a showcase, not the in-game look.
