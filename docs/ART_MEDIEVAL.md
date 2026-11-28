# Medieval Fantasy art v1 (shop egg #6, theme `medieval`, 10 mv_* buildings incl. 1 Celestial)

Generator `art/blender/hac_medieval_v1.py` (+ `hac_medieval_v1.blend`), background Blender 5.2 only. Contract:
docs/FREEBUILD_PASS.md sections 0, 1, 4. Same pipeline as the Seaside set: the shared kit `art/blender/hac_suburban_kit.py`
is imported READ-ONLY and re-pointed at runtime (never edited). Nothing was opened in Studio.

Style: grounded stone-and-timber storybook-castle architecture (reference photo `theme_6_medieval.webp`, style only):
grey-buff cobble/stone walls with a second, darker stone value for blocks and quoins, jettied timber-framed plaster upper
floors, terracotta and dark slate roofs, a few green copper caps, red/blue banners, warm lit windows. No weapons, no
siege. Clearly not the retired Storybook set (no mushroom / teapot / boot shapes).

## 1. Files

| File | What |
|---|---|
| `art/blender/hac_medieval_v1.py` / `.blend` | generator (modes `all`, `lineup [tag]`, `close [ids]`, `stats`, `phase1`; plain Python `--check`) |
| `art/export/medieval_v1/rbxmesh/*.mesh` | 40 meshes, Roblox .mesh v2.00, 36-byte vertices with UVs (4 per building) |
| `art/export/medieval_v1/hac_medieval_palette.png` | 512 x 512 palette, 8-px columns: suburban columns 0-38 unchanged + 25 medieval columns 39-63 (palette now full) |
| `art/export/medieval_v1/manifest.json` | format `hac-medieval-v1/1`, same per-object schema as the Seaside / Suburban manifests |
| `art/export/medieval_v1/{obj,fbx}/`, `medieval_build.json` | OBJ/FBX per building (Roblox axes) + the kit build json |
| `studio/MedievalManifest.luau` | generated: `return [==[<manifest json>]==]` |
| `studio/ImportMedieval.luau` | import recipe (asserts `game.PlaceId == 0`) |
| `evidence/2026-11-12/freebuild/art_medieval_*.png` | see section 6 |

Rebuild: `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_medieval_v1.py -- all`
(build, stats, export, convert + self-check, manifest + Luau, renders, .blend). Re-check only:
`python art/blender/hac_medieval_v1.py --check`.

## 2. Copy step + import (lead / Studio writer)

1. Copy into ONE flat folder `<Studio content>/HAC/medieval_v1/`: `art/export/medieval_v1/rbxmesh/*.mesh` (40) and
   `art/export/medieval_v1/hac_medieval_palette.png`. `python tools/install_content.py` does exactly this for every
   `art/export/<set>/` folder (then `python tools/sync.py --icons`).
2. In the LOCAL place `place/HatchACity_local.rbxlx` (PlaceId 0), put `studio/ImportMedieval.luau` and
   `studio/MedievalManifest.luau` as ModuleScripts in `ServerStorage.HAC_Recipes`, then in the command bar (Edit mode):
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportMedieval.Source)()(require(R.MedievalManifest))`
3. It replaces `ReplicatedStorage.HAC.Assets.Buildings/<id>` for the 10 ids in the ImportSeaside / ImportArtdeco shape
   (Root, CollisionBox, Base / stage1_lights / stage2_extras / stage3_resident child Models with one `Mesh` part each,
   `Theme = "medieval"`, `Placeholder = false`, Signature on the Mythic / Celestial ids). Refuses to run unless
   `game.PlaceId == 0` and `Assets.Buildings` exists.

## 3. The buildings (front = Blender +Y = Roblox -Z, footprint <= 7.4, origin bottom centre)

Names and families are the catalog's (`src/shared/Buildings.luau`, worker 09).

| id | name | family | rarity | tris / budget | height (band) | read |
|---|---|---|---|---|---|---|
| mv_timber_cottage | Timber Cottage | Home | Common | 1,218 / 1,300 | 6.49 (5-8) | cobble ground floor, jettied timber-framed plaster upper, slate gable + dormer, stone chimney, woodshed lean-to |
| mv_cobble_bakery | Cobblestone Bakery | Shop | Common | 1,168 / 1,300 | 6.74 (5-8) | all-stone cottage, terracotta front gable, striped awning over a loaf counter, round bread oven with glowing mouth + chimney |
| mv_blacksmith_forge | Blacksmith Forge | Shop | Rare | 1,332 / 1,600 | 9.49 (8.5-10) | stone + timber workshop, open timber shed with glowing hearth, tall stone chimney, anvil, horseshoe sign |
| mv_market_hall | Old Market Hall | Shop | Rare | 1,574 / 1,600 | 9.82 (8.5-10) | open see-through stone arcade (3 front arches, 1 per side, 2 back), timber hall above, hip roof, bell cupola, stalls inside |
| mv_mill_house | Waterwheel Mill | Green | Rare | 1,562 / 1,600 | 8.84 (8.5-10) | stone/timber mill, big wooden water wheel on a stream, flume on posts, hoist + sack, footbridge, duck, garden |
| mv_guild_tower | Guild Tower | Home | Legendary | 2,388 / 2,400 | 13.90 (12-14.5) | phase-1 standard: timber guild hall + corner slate turret, tall stone tower, copper pyramid + lucarne, two red banners |
| mv_stone_keep | Stone Keep | Home | Legendary | 2,304 / 2,400 | 13.91 (12-14.5) | squat cool-grey square keep with battlements, two corbelled corner bartizans, big door up steps, blue banner, well |
| mv_wizard_spire | Wizard Spire | Home | Mythic | 2,206 / 3,200 | 18.42 (17-18.5) | slightly leaning three-stage round spire, balcony with telescope, plaster study, tall skewed star-blue hat with gold stars + star finial, blue-roof cottage |
| mv_gatehouse_castle | Gatehouse Castle | Home | Mythic | 2,116 / 3,200 | 17.43 (17-18.5) | twin round towers with tall slate cones, gate block with a see-through arched passage (gates open flat), battlements, copper cap, banners, wall stubs |
| mv_skyhold_castle | Skyhold Castle | Home | Celestial | 3,356 / 4,200 | 24.66 (21-26) | castle on a two-tone rock hill, stairs up, curtain wall + battlements, four towers at four heights and roofs, tall central keep, lit octagonal lantern, star-blue spire, blue star banner + gold star |

All 10 have 4 parts (Base, stage1_lights, stage2_extras, stage3_resident) and NO Anim parts. Mythic signature
`medieval_mythic`, Celestial `medieval_celestial` (worker 21's parametric themed effect plays on the whole model).

## 4. Kit re-pointing (runtime only, kit file untouched)

`K.PALETTE` = first 39 kit colours + `stone_buff(_dark, _light), plaster, timber, terracotta(_dark), slate(_dark),
copper(_dark), banner_red, banner_blue, gold, cobble, cobble_dark, iron, stone_grey(_dark), produce_green, rock(_dark),
water, star_blue(_dark)` (64 columns: the texture is full). `PIDX` / `EMISSIVE`, `PALETTE_FILE`, `PALETTE_PATH`,
`EXPORT_ROOT`, `MESH_PREFIX` (`rbxasset://HAC/medieval_v1/`) are re-set; `HEIGHT_LIMIT` / `BUDGET` gain Celestial 27 /
4,200. Local helpers (not in the kit): `arch_wall` + `spandrel` (see-through round-arched openings; the concave piece
above each arch is built with an explicit fan triangulation because bmesh EAR_CLIP mis-triangulated it), `arch_window`, `arch_door`, `slit_window`, `timber` (half-timber beams), `stone_blocks` (second stone
value), `quoins`, `battlements`, `round_tower`, `corner_turret`, `banner`, `skew_cone`, `star`, `flag`, `well`,
`market_stall`, cheap `tree` / `pine`. The manifest `format` / `theme` are rewritten after `K.convert_set`.

## 5. Mesh re-read validation

`convert()` writes every .mesh with the kit converter, then `check()` re-reads all 40 files: face count, 36-byte
vertices, positive signed volume (outward winding), UV columns == listed colours, budget, 4 parts, footprint <= 7.4,
height <= envelope AND inside the band, all 10 ids present, Luau copy == JSON. Last run: `check OK: 40 meshes, manifest +
Luau in sync` (both inside Blender and with plain `python ... --check`).

## 6. Renders (evidence/2026-11-12/freebuild/)

- Phase 1: `art_medieval_phase1.png` (3 views), `_scale.png` (+`_grey`, next to sb_foursquare), `_game.png`
  (45-stud camera, all stars vs 0 stars), `_dusk.png`. These show the PRE-correction guild tower (rose stone).
- Iterations: `art_medieval_v1*.png`, `art_medieval_v2*.png` (colour, `_grey`, `_silhouette`, `_0stars`, `_1200`).
- Final: `art_medieval_lineup_final.png` + `_grey`, `_silhouette`, `_0stars`, `_1200`; close-ups `art_medieval_close_a.png`
  (Commons + Rares), `_close_b.png` (Legendary-Celestial), `_close_b_dusk.png`; `art_medieval_scale_final.png` (+`_grey`:
  sb_foursquare, cottage, forge, Skyhold); `art_medieval_gate_front.png` (gatehouse head-on, see-through arch).

## 7. Iteration log (renders looked at)

- Phase 1 v1: guild tower 4,814 tris (double budget). Cut to 2,372 (3-segment arches, fewer quoins/corbels, simpler props);
  the back/left tower slit windows floated off the wall (wrong facade centre), fixed.
- Lead corrections: stone changed from rose sandstone to grey-buff with a darker block value (`stone_blocks`, quoins);
  hall back wall got timbers + a window; the market cart was traded away. Banners, copper roof, turret kept.
- Phase 2 v1: forge, mill, gatehouse and Skyhold broke the footprint (cobble court, bridge planks, tower cones, back tower);
  Skyhold boulders dipped below ground; mill over budget (1,802) and only 8.54 tall. Market-hall arches read lopsided
  (thick walls, 4-segment arcs); gatehouse gate leaves were turned across the passage and blocked the see-through; the
  Skyhold rock was barely visible under the walls.
- v2: all inside envelope; mill trimmed to 1,562 and raised to 8.84; thinner 6-segment arcade arches; gates open flat
  against the passage walls; Skyhold hill raised to 3.1 studs in three rock tiers with longer stairs; keep stone made
  cooler (blue-grey) to separate it from the buff guild tower; slate darkened. Grey + silhouette checked: every tier
  steps up, Mythics and the Celestial have unique silhouettes (twin cones, crooked hat, multi-tower keep + spire).
- final: a head-on gate render showed the arch heads were flat/lopsided: `bmesh.ops.triangulate` (EAR_CLIP) had cut
  triangles across the openings of every concave spandrel. Replaced with `spandrel()` (explicit fan, same tri count);
  market-hall arcade, gatehouse and Skyhold gate are now round and see-through (`art_medieval_gate_front.png`).

## 8. Weakest pieces

- Cobblestone Bakery: the oven chimney is a thin pale stick at line-up size; the shop front is small at game distance.
- Old Market Hall: 1,574 / 1,600, no budget left; the arcade interior is dark and the stalls are hard to see from the
  3/4 view.
- Gatehouse Castle: the see-through passage reads head-on (`art_medieval_gate_front.png`); at the 3/4 line-up angle it
  reads as a dark doorway. 2,116 / 3,200 tris: room for more detail.
- Wizard Spire: the "crooked" lean is mild (0.18 offset + skewed hat apex); gold stars on the hat are small.
- Guild Tower: 2,388 / 2,400 with almost no headroom; hall back is still fairly plain.
- Stars and banners are front-facing slabs (edge-on views show slivers).

## 9. Unverified (nothing has been seen in Studio)

- ImportMedieval.luau was not run; meshes, palette texture, Neon lights, CollisionBox and star-stage visibility have not
  been seen in Studio. Axis / winding conventions are the kit's (verified for earlier sets, not re-verified here).
- How `medieval_mythic` / `medieval_celestial` (worker 21) look on these models; HatchSequence / ViewportFrame preview
  framing of the 24.7-stud Skyhold.
- Thin parts (flag poles 0.05, balcony rail 0.08, finials) may shimmer at game distance.
- The palette uses all 64 columns; any further colour needs a new texture layout.
