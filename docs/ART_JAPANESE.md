# Traditional Japanese art v1 (10 jp_* buildings, shop egg #7, replaces the placeholders)

Assignment 18, docs/FREEBUILD_PASS.md sections 0, 1, 4. These are original designs that take only their style from
`docs/reference/freebuild/theme_7_japanese.png`. They are not based on any real temple or named building, and they
contain no religious symbols and no text. "Pagoda" is used only as an architecture word.
The pipeline copies the Seaside set: `art/blender/hac_seaside_v1.py`, `studio/ImportSeaside.luau` and
`docs/SEASIDE_ART.md`.

## 1. Files

| File | What |
|---|---|
| `art/blender/hac_japanese_v1.py` | Generator. Blender background modes: `lineup [tag]`, `close [ids]`, `plot`, `scale`, `all`. Plain Python: `--check`, `--convert` |
| `art/blender/hac_japanese_v1.blend` | Scene `hac_japanese`, one collection per building. The `sb_foursquare` scale reference is removed before saving |
| `art/export/japanese_v1/obj/`, `fbx/` | One OBJ/MTL and one FBX per building. Roblox axes: -Z forward, Y up, studs |
| `art/export/japanese_v1/rbxmesh/*.mesh` | 40 files (10 x 4 parts). Format v2.00, 36-byte vertices, UVs into the palette |
| `art/export/japanese_v1/hac_japanese_palette.png` | 512 x 512 palette: 39 suburban columns plus 22 japanese columns |
| `art/export/japanese_v1/manifest.json`, `japanese_build.json` | Manifest (format `hac-japanese-v1/1`) and build info |
| `studio/JapaneseManifest.luau` | Generated: the manifest JSON as a ModuleScript. Do not hand-edit |
| `studio/ImportJapanese.luau` | Edit-mode import recipe. Same shape as ImportSeaside |
| `evidence/2026-11-12/freebuild/art_japanese_*.png` | Renders, listed in section 6 |

Rebuild everything:
`"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_japanese_v1.py -- all`
Re-check the meshes without Blender: `python art/blender/hac_japanese_v1.py --check`.

## 2. Copy step + import (lead)

1. Copy into ONE flat folder, `<Studio content>/HAC/japanese_v1/`:
   - `art/export/japanese_v1/rbxmesh/*.mesh` (40 files)
   - `art/export/japanese_v1/hac_japanese_palette.png`

   A Studio update deletes the content folder. To restore the whole folder, run `python tools/install_content.py`.
   Its docstring says it copies every `art/export/<set>/**/rbxmesh/*.mesh` plus palette PNGs into `HAC/<set>/`, so
   it should pick up `japanese_v1` with no change. I read that docstring but did not run the script.
2. Open the LOCAL file `place/HatchACity_local.rbxlx` (PlaceId 0). Put `ImportJapanese` and `JapaneseManifest` in
   `ServerStorage.HAC_Recipes`, then run:
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportJapanese.Source)()(require(R.JapaneseManifest))`
3. The recipe asserts `game.PlaceId == 0`. It replaces only `ReplicatedStorage.HAC.Assets.Buildings/jp_*`.

## 3. The buildings (front = Blender +Y = Roblox -Z, footprint <= 7.4, origin bottom centre)

Names, families and signatures come from worker 09's rows in `src/shared/Buildings.luau`. Those rows had already
landed, so none of these are placeholders.

| id | Name | Family | Rarity | tris / budget | height (band) | Read |
|---|---|---|---|---|---|---|
| jp_machiya_house | Machiya Townhouse | Home | Common | 1148 / 1300 | 6.56 (5-8) | Low two-storey townhouse: wood ground floor with a glowing lattice shop window, pent roof, white upper floor with big shoji, sagging gable |
| jp_tea_stall | Tea Stall | Shop | Common | 878 / 1300 | 5.36 (5-8) | Open stall with indigo curtain strips, tea jars, kettle on the counter, red-cloth bench under a big vermilion parasol |
| jp_bamboo_teahouse | Bamboo Teahouse | Green | Rare | 1592 / 1600 | 9.40 (8.5-10) | Low teahouse on a stone base: veranda, round window, koi pond, bamboo spout, low fence. Most of the height comes from the bamboo grove behind it |
| jp_ryokan_inn | Ryokan Inn | Home | Rare | 1578 / 1600 | 8.71 (8.5-10) | Long two-storey inn: pent roof, gabled entrance porch with two lanterns, upper rail, hip roof with ridge cap, cloud pine |
| jp_lantern_shop | Lantern Shop | Shop | Rare | 1504 / 1600 | 8.91 (8.5-10) | Gable faces the street. Full-width glowing shopfront, row of five hanging lanterns (alternating lit and vermilion), round upper window, standing lantern sign |
| jp_garden_villa | Garden Villa | Home | Legendary | 2026 / 2400 | 12.52 (12-14.5) | White and natural-wood hall with a wide skirt roof, tall curved gable crown with gold ridge ends, pond, vermilion drum bridge, blossom tree |
| jp_three_tier_pagoda | Three-Tier Pagoda | Home | Legendary | 2376 / 2400 | 14.38 (12-14.5) | The set's standard. Vermilion tiers, slate roofs with upturned corners, thick two-tone gold finial |
| jp_blossom_castle | Blossom Castle | Home | Mythic `japanese_mythic` | 2444 / 3200 | 17.46 (17-18.5) | Sloped stone base with a gate, white four-storey keep with a dark lower band, white front gables, gold corner tips and ridge ornaments, cherry trees |
| jp_lake_pavilion | Lake Pavilion | Green | Mythic `japanese_mythic` | 2578 / 3200 | 17.10 (17-18.5) | Whole plot is water. Pavilion on piles: wood-and-shoji ground floor, GOLD upper storeys, dark roofs with gold edges, gold orb crown, drum bridge, pine island |
| jp_sky_pagoda | Sky Pagoda | Home | Celestial `japanese_celestial` | 3714 / 4200 | 25.34 (21-26) | Five vermilion tiers on a two-step podium, gold-edged roofs, glowing lanterns at the lower roof corners, blossom clusters on the storey corners, cloud puffs, 9-ring finial with a glowing jewel |

Shared theme language:
- Curved roofs: `curved_hip` and `curved_gable`. The slope is shallow at the eave and steep at the ridge. Hip corners
  are lifted and carry a turned-up tip block. Roofs have a white edge line and a vermilion or wood underside.
- Palette: dark slate-blue tiles, vermilion and natural wood, white plaster.
- Big warm shoji or lattice windows on every building.
- Garden props: stone lanterns, cherry blossom, bamboo, moss, ponds.

How the tiers are kept apart:
- Commons and Rares are low townhouses, stalls and inns with gables or single hip roofs. None of them has stacked tiers.
- The Legendary villa is a two-storey hall with a gable crown, deliberately not a pagoda.
- The two Mythics:
  - The castle is white, stands on a sloped stone base and has gables.
  - The pavilion is gold, stands over water and has dark roofs.
- The Celestial has five tiers, gold-edged roofs and is 25 studs tall. That is +11 studs over the three-tier pagoda,
  with a different podium, lanterns, blossoms and clouds.

## 4. Signatures

`jp_blossom_castle` and `jp_lake_pavilion` carry `japanese_mythic`; `jp_sky_pagoda` carries `japanese_celestial`.
Worker 21 plays these as one parametric themed whole-model effect. The models export NO Anim parts. Each
manifest entry has a `signatureNote`, and `convert()` asserts that no Anim group exists.

## 5. Kit re-pointing (runtime only, kit file untouched)

`hac_suburban_kit.py` is imported read-only. At runtime the generator changes these kit values:
- `PALETTE`: suburban 0..38, then 22 japanese colours appended.
- `PIDX`, `EMISSIVE`, `PALETTE_FILE`, `PALETTE_PATH`, `EXPORT_ROOT`, `MESH_PREFIX`.
- `HEIGHT_LIMIT` / `BUDGET` gain Celestial 27 / 4200.
- `OPEN_BACKS = True`, so window frames drop their hidden back face.

`hac_suburban_rare_v1.py` is imported read-only, and only for its `b_foursquare` function, which builds the scale
reference in the renders. That reference is never exported.

## 6. Iteration log (renders looked at)

1. **Phase 1** (`art_japanese_phase1*.png`). Pagoda only. First build was 3460 tris and 7.59 wide; cut and moved
   until it fit at 2376.
2. **Lead review** (approved as the set standard). Changes asked for and made:
   - Blossom tree moved to the front-left corner so the doorway is clear.
   - Finial thicker, with two-tone rings.
   - Storeys taller by 0.3, 0.25 and 0.2.
   - Corner lift raised from 0.5 to 0.8 on all roofs, with a steeper tip block.
   - Upper windows enlarged.
3. **it1** (`art_japanese_it1*.png`), all ten. Problems found:
   - The bamboo grove read as lollipops (ico blobs on sticks).
   - The villa crown read as a second pagoda storey.
   - Several footprints were over 7.4 (tree canopies, clouds, roof tips).
   - The ryokan was 282 tris over budget.
   - The castle was 16.96 tall (below its band).
   - Lake pavilion rocks went below ground.
4. **it2** (`art_japanese_it2*.png`, plus close-ups). Fixes:
   - Bamboo leaves are now blades that fan inward.
   - The villa crown is now a tall curved gable with gold ridge ends.
   - Footprints fixed.
   - Ryokan trimmed: simpler grids, fewer posts.
   - Castle storeys raised by 0.1 each.
   - Pavilion rocks lifted above ground.
5. **it3** (close-ups, `art_japanese_close_jp_garden_villa_jp_blossom_castle.png`):
   - The castle read as a slim tower. Storeys widened (2.0 -> 2.3 half), base top widened, three bigger white front
     gables added, and the keep moved forward to stay inside 7.4.
   - The villa upper hall was widened to 1.72.
6. **Final** (`all`): `art_japanese_lineup_final.png` plus `_grey`, `_silhouette`, `_0stars`, `_1200`;
   `art_japanese_plotview.png` (+ `_800`); `art_japanese_close_a.png` / `_b.png`; `art_japanese_scale.png` (next to
   `sb_foursquare`).

Mesh re-read validation: `python art/blender/hac_japanese_v1.py --check` passed.
- It re-read 40 .mesh files and checked face counts, 36-byte vertices, positive volume (winding), UV columns against
  the colours, budgets, parts, height band, footprint and lights present.
- `manifest.json` and `JapaneseManifest.luau` are in sync.

## 7. Weakest pieces

- **Tea Stall** (5.36, close to the bottom of the Common band). At the 3/4 game camera the parasol sits behind the
  stall roof from some angles. A slightly taller pole or a parasol moved further forward would help.
- **Bamboo Teahouse** (1592/1600). It is at budget, and most of its height is thin canes. The silhouette is airy
  rather than massive, so it reads smaller than its 9.4 studs.
- **Three-Tier Pagoda vs Sky Pagoda**. They share a construction family. They are kept apart by the gold roof edges,
  five tiers, lanterns, blossoms, clouds and +11 studs, but at thumbnail size both are still "red pagodas".
- **Garden Villa** is at the low end of its band (12.52). The upper hall is tall for its width.
- **Upper-storey windows** on the castle and the sky pagoda are small at 60 studs. They are lit, but each is a dot.

## 8. Unverified (nothing has been seen in Studio)

- Not imported or rendered in Studio. Mesh loading, palette sampling (`Closest`) and the Neon lights are unverified
  in Roblox.
- `tools/install_content.py` was not run. I only read its docstring, which describes generic per-set copying.
- How worker 21's `japanese_mythic` / `japanese_celestial` effect looks on these models.
- The collision box is the full mesh bounds, so it includes the finial and bamboo, as with Seaside.
