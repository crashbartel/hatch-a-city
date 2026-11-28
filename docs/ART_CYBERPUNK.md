# Cyberpunk art v1 (shop egg #3, 10 cy_* buildings)

Assignment 14, contract `docs/FREEBUILD_PASS.md` sections 0, 1 and 4. Generator `art/blender/hac_cyberpunk_v1.py`
(+ `hac_cyberpunk_v1.blend`), background Blender 5.2 only. Same pipeline as the Seaside set: the shared kit
`art/blender/hac_suburban_kit.py` is imported READ-ONLY and re-pointed at runtime (never edited). Nothing was opened in
Studio.

## 1. Files

| File | What |
|---|---|
| `art/blender/hac_cyberpunk_v1.py` / `.blend` | generator (modes `stats`, `lineup [tag]`, `all [tag]`; plain Python `--check`) |
| `art/export/cyberpunk_v1/rbxmesh/*.mesh` | 40 meshes, Roblox .mesh v2.00, 36-byte vertices with UVs (4 per building) |
| `art/export/cyberpunk_v1/hac_cyberpunk_palette.png` | 512 x 512 palette, 8-px columns: suburban 0-38 unchanged + 18 cyberpunk columns 39-56 |
| `art/export/cyberpunk_v1/manifest.json` | format `hac-cyberpunk-v1/1`, same per-object schema as the seaside / suburban manifests |
| `art/export/cyberpunk_v1/{obj,fbx}/`, `cyberpunk_build.json` | OBJ/FBX per building (Roblox axes) + the kit build json |
| `studio/CyberpunkManifest.luau` | generated: `return [==[<manifest json>]==]` |
| `studio/ImportCyberpunk.luau` | import recipe (Seaside recipe shape, asserts `game.PlaceId == 0`) |
| `evidence/2026-11-12/freebuild/art_cyberpunk_*.png` | `phase1*` (spire alone / with sb_foursquare / game view), `v1_*` (first full pass), `final*` (line-up, `_grey`, `_silhouette`, `_0stars`, `_800`, `close_a/b`, `backs`, `plotview`) |

Rebuild: `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_cyberpunk_v1.py -- all`
(build, stats, export, convert + self-check, manifest + Luau, .blend, renders). Re-check only:
`python art/blender/hac_cyberpunk_v1.py --check` (re-reads all 40 .mesh files: face counts, 36-byte vertices, positive
signed volume, UV columns == listed colours, budgets, parts, footprint, height band, lights = `lit_cyan` only, Luau == JSON).

## 2. Copy step + import (lead / Studio writer)

1. Copy into ONE flat folder `<Studio content>/HAC/cyberpunk_v1/`: `art/export/cyberpunk_v1/rbxmesh/*.mesh` (40 files) and
   `art/export/cyberpunk_v1/hac_cyberpunk_palette.png`. `python tools/install_content.py` already does this (it copies
   every `art/export/<set>/**/rbxmesh/*.mesh` + palette PNG into `HAC/<set>/`; read, not run).
2. In the LOCAL place (`place/HatchACity_local.rbxlx`, PlaceId 0), put `studio/ImportCyberpunk.luau` and
   `studio/CyberpunkManifest.luau` as ModuleScripts in `ServerStorage.HAC_Recipes`, then in the command bar (Edit mode):
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportCyberpunk.Source)()(require(R.CyberpunkManifest))`
3. It replaces `ReplicatedStorage.HAC.Assets.Buildings/<id>` for the 10 ids (Root, CollisionBox, Base / stage1_lights /
   stage2_extras / stage3_resident child Models with one `Mesh` part each, `Theme = "cyberpunk"`, `Placeholder = false`).

## 3. The buildings (front = Blender +Y = Roblox -Z, footprint <= 7.4, origin bottom centre)

Names / families / signature from `src/shared/Buildings.luau` (worker 09 had landed them). Accent = share of the Base
surface area (ground paving excluded) painted cyan / magenta / violet / yellow, measured by the generator.

| id | family | rarity | tris / budget | height (band) | accent | hero piece / read |
|---|---|---|---|---|---|---|
| cy_noodle_bar | Shop | Common | 1,276 / 1,300 | 7.72 (5-8) | 24 % | round magenta bowl sign with violet sticks; open counter, stools, lanterns |
| cy_capsule_flat | Home | Common | 1,272 / 1,300 | 7.94 (5-8) | 30 % | magenta blade sign; three offset rounded capsule pods with porthole windows, stair tower |
| cy_arcade_corner | Shop | Common | 1,080 / 1,300 | 7.58 (5-8) | 27 % | violet pixel board on the roof; chamfered corner entrance, claw machine |
| cy_holo_market | Shop | Rare | 1,568 / 1,600 | 8.90 (8.5-10) | 29 % | big magenta holo-board; open hall, three stalls with colourful goods |
| cy_stack_apartments | Home | Rare | 1,564 / 1,600 | 9.87 (8.5-10) | 28 % | magenta balcony pod; four offset stacked blocks, greens on ledges |
| cy_neon_garage | Home | Rare | 1,408 / 1,600 | 9.09 (8.5-10) | 26 % | magenta hover car; roll door, loft, roof deck + pavilion, outside stair |
| cy_data_spire | Home | Legendary | 2,222 / 2,400 | 14.26 (12-14.5) | 28 % | holo-board (cyan disc, yellow bar); stacked blocks, octagonal crown, antenna |
| cy_skybridge_block | Home | Legendary | 2,360 / 2,400 | 13.97 (12-14.5) | 26 % | cyan skybridge between a tall and a short tower |
| cy_synth_club | Shop | Legendary | 1,908 / 2,400 | 12.35 (12-14.5) | 25 % | striped magenta / violet sunset disc; speaker towers, ringed mast |
| cy_arcology_core | Green | Mythic | 3,062 / 3,200 | 18.27 (17-18.5) | 33 % | glowing core band (cyan ring + lit panels); garden terraces, biodome, finned crown, 3-ring antenna |

Every building: 4 parts, no Anim parts, lights = one emissive colour `lit_cyan` (pale cyan windows). The Mythic carries
signature `cyberpunk_mythic` (worker 21's parametric themed effect; manifest `signatureNote` says no Anim parts on purpose).

## 4. Palette and colour rule

`K.PALETTE` = 39 kit colours + `cy_charcoal, cy_navy, cy_steel, cy_pave, cy_pave_light, cy_glass, cy_cyan, cy_cyan_dark,
cy_magenta, cy_magenta_dark, cy_violet, cy_violet_dark, cy_yellow, lit_cyan, lit_pink, lit_violet, cy_indigo, cy_slate`
(`lit_pink` / `lit_violet` are spare, unused). Lead ruling after phase 1: about 70 % dark / 30 % accent. Massing uses four
dark values (indigo darkest, charcoal, navy, slate lightest) so blocks separate in daylight (see `final_grey`). Slabs are
dark with a bright edge strip; accents are strips, sign panels, window frames and antenna rings, plus ONE full-colour hero
piece per building. Board shapes are abstract only (discs, bars, pixel squares): no text, scripts or logos.

## 5. Iteration log (renders looked at)

- phase 1 (spire only): candy-coloured (full magenta / violet slabs, magenta pod, violet cap); the sb_foursquare
  reference first rendered lying down (OBJ import axis rotation reset by `place_copy`; fixed by baking it into the
  mesh); blank podium back (added windows); muddy roof dish. Lead correction: 70/30 dark/accent, one hero piece, blade
  sign to the left, bigger and fewer holo shapes, replace the dish.
- v1 (all ten): spire reworked per the correction (dark slabs + edge strips, dark pod with magenta edge, indigo/violet
  spire, dish replaced by a small magenta-ringed mast, 2 big holo shapes, blade sign moved left). Over budget: noodle bar
  1,312, capsule 1,572, market 1,676, stack 1,772; capsule also 8.04 tall; arcade canopy left the footprint (7.44).
  Trimmed hidden-side windows, wheels and extra rings; shrank the arcade canopy.
- final: Capsule Flat still read as one dark tower with a cage of columns and was 1,332 tris. Front columns removed,
  pods rounder (chamfer 0.8), stronger left/right offset, distinct tones and edge colours: now reads as stacked capsules
  at 1,272.

## 6. Weakest pieces

- Commons and Rares share the "dark box + ribbon windows" vocabulary. In the silhouette render the Noodle Bar, Arcade
  Corner and Garage are near-identical blocks; they differ mostly by their hero piece and colour, not by outline.
- Pixel Arcade Corner: the chamfered corner entrance faces front-right, so at the line-up angle it is mostly hidden;
  the lowest tri count of the set (1,080) and the plainest outline.
- Holo Market: its open-hall read depends on the dark interior; at 0 stars the stalls are small.
- Skybridge Block is close to budget (2,360 / 2,400); its back faces are plain.
- Thin pieces (antenna masts 0.14, rope 0.06, edge strips 0.13 tall) may shimmer or vanish at phone distance.

## 7. Unverified (nothing has been seen in Studio)

- The import recipe was not run (no Luau tooling locally either; it is a token-for-token adaptation of
  `ImportSeaside.luau`). Meshes, palette texture, Neon light parts, CollisionBox and star-stage visibility were never seen
  in Studio. Axis / winding conventions are the kit's (re-checked by `--check`, not visually in Studio).
- How the dark palette reads under the game's real lighting / fog vs the Blender daylight renders.
- How `cyberpunk_mythic` looks on the 18.3-stud Arcology, and the hatch-card miniature of a tall model.
- `tools/install_content.py` was read, not run: its generic `HAC/<set>/` rule should pick up `cyberpunk_v1`.
