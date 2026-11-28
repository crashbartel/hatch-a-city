# Victorian art v1 (10 vc_* buildings, shop egg #4, theme `victorian`)

Generator `art/blender/hac_victorian_v1.py` (+ `hac_victorian_v1.blend`), background Blender 5.2 only. Same pipeline as
the Seaside set: the shared kit `art/blender/hac_suburban_kit.py` is imported READ-ONLY and re-pointed at runtime (never
edited). Contract: `docs/FREEBUILD_PASS.md` sections 0, 1, 4. Nothing was opened in Studio.

## 1. Files

| File | What |
|---|---|
| `art/blender/hac_victorian_v1.py` / `.blend` | generator (modes `stats`, `preview`, `phase1`, `lineup [tag]`, `all [tag]`; plain Python `--check`) |
| `art/export/victorian_v1/rbxmesh/*.mesh` | 40 meshes, Roblox .mesh v2.00, 36-byte vertices with UVs (4 per building) |
| `art/export/victorian_v1/hac_victorian_palette.png` | 512 x 512 palette, 8-px columns: suburban columns 0-38 unchanged + 18 victorian columns 39-56 |
| `art/export/victorian_v1/manifest.json` | format `hac-victorian-v1/1`, same per-object schema as the seaside / suburban manifests |
| `art/export/victorian_v1/{obj,fbx}/`, `victorian_build.json` | OBJ/FBX per building (Roblox axes) + the kit build json |
| `studio/VictorianManifest.luau` | generated: `return [==[<manifest json>]==]` |
| `studio/ImportVictorian.luau` | import recipe (asserts `game.PlaceId == 0`) |
| `evidence/2026-11-12/freebuild/art_victorian_*.png` | see section 6 |

Rebuild: `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_victorian_v1.py -- all final`
Re-check only: `python art/blender/hac_victorian_v1.py --check`.

## 2. Copy step + import (lead)

1. Copy into ONE flat folder `<Studio content>/HAC/victorian_v1/`: `art/export/victorian_v1/rbxmesh/*.mesh` (40 files)
   and `art/export/victorian_v1/hac_victorian_palette.png`. (`python tools/install_content.py` does this only if it
   knows the folder; it was not changed by this worker.)
2. Open the LOCAL place `place/HatchACity_local.rbxlx` (PlaceId 0). Put `studio/ImportVictorian.luau` and
   `studio/VictorianManifest.luau` as ModuleScripts in `ServerStorage.HAC_Recipes`, then in the command bar (Edit mode):
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportVictorian.Source)()(require(R.VictorianManifest))`
3. It replaces `ReplicatedStorage.HAC.Assets.Buildings/<id>` for the 10 ids in the ImportSeaside shape (Root,
   CollisionBox, Base / stage1_lights / stage2_extras / stage3_resident child Models with one `Mesh` part each,
   `Theme = "victorian"`, `Placeholder = false`). It refuses to run unless `game.PlaceId == 0` and
   `Assets.Buildings` exists. Options: `{ only = {...}, texture = "..." }`.

## 3. The buildings (front = Blender +Y = Roblox -Z, footprint <= 7.4, origin bottom centre)

Names / families / signatures match `src/shared/Buildings.luau`.

| id | name | family | rarity | tris / budget | height (band) | read |
|---|---|---|---|---|---|---|
| vc_painted_cottage | Painted Lady Cottage | Home | Common | 1,126 / 1,300 | 7.68 (5-8) | narrow plum cottage, steep slate gable with green panel + cream scallops, full porch, gold finial |
| vc_row_house | Gaslight Row House | Home | Common | 1,238 / 1,300 | 7.79 (5-8) | two attached terraces (plum / green), mansard + dormers, stoops with iron rails, tall gaslight |
| vc_gabled_manor | Gabled Manor | Home | Rare | 1,580 / 1,600 | 9.48 (8.5-10) | twin steep front gables with plum panels, pedimented centre porch, rose beds |
| vc_tea_parlor | Lace Tea Parlor | Shop | Rare | 1,584 / 1,600 | 8.65 (8.5-10) | plum shopfront, big amber display windows, plum/cream striped awning, oriel, mansard, gold teapot sign, bistro tables |
| vc_widow_walk_house | Captain's Walk House | Home | Rare | 1,562 / 1,600 | 9.68 (8.5-10) | mauve Italianate cube, bracketed eave, railed rooftop walk with lit cupola, captain + brass telescope on the walk |
| vc_turret_mansion | Turret Mansion | Home | Legendary | 2,210 / 2,400 | 14.38 (12-14.5) | the approved phase-1 piece: square tower with plum belvedere + bell-cast spire, corner witch-hat turret, wraparound porch |
| vc_clock_conservatory | Clock Conservatory | Green | Legendary | 2,244 / 2,400 | 13.94 (12-14.5) | glass-and-iron hall + octagonal glass rotunda with dome, slim green clock tower with two clock faces, iron belfry, brass dome |
| vc_raven_tower_house | Raven Tower House | Home | Mythic | 2,286 / 3,200 | 17.52 (17-18.5) | gabled house + tall slender banded octagonal tower, lit lookout + iron gallery, steep spire, friendly round raven weathervane (gold beak) |
| vc_moonlit_manor | Moonlit Manor | Home | Mythic | 2,870 / 3,200 | 17.20 (17-18.5) | wide twilight-blue Second-Empire manor, central pavilion with a big round moon window, tall mansard, belvedere, brass dome, gold crescent finial |
| vc_star_observatory | Starglass Observatory | Green | Celestial | 3,106 / 4,200 | 23.09 (21-26) | green mansard mansion with plum corner turrets, tall plum tower, lit drum + gallery, brass observatory dome with slit and telescope, gold star mast (3D star) |

Every building: 4 parts (Base, stage1_lights, stage2_extras, stage3_resident), no Anim parts. Mythic / Celestial
manifest entries carry `signature` (`victorian_mythic` / `victorian_celestial`) and a `signatureNote`.

## 4. Palette + lead corrections applied

- Kit re-pointing as in Seaside: `K.PALETTE` = first 39 kit colours + `vc_green 47795F` (lifted from 3F6E58 per review),
  `vc_green_dark, vc_plum, vc_plum_dark, vc_slate, vc_slate_dark, vc_cream, vc_gold, vc_iron, vc_brick, vc_deck,
  vc_stone, vc_rose, vc_lace, vc_brass, vc_brass_dark, vc_mauve, vc_night`. `PIDX` / `EMISSIVE` recomputed, mesh prefix
  `rbxasset://HAC/victorian_v1/`, Celestial 27 / 4,200 envelope.
- Windows ("warm windows at dusk"): every window has cream cross mullions; panes are a mix of lit, cream lace curtain
  (`vc_lace`, never lit) and dark glass. All lit faces are remapped to the deeper amber `lit_warm` (FFAA4A, an existing
  kit column), so each `stage1_lights` object stays one emissive colour. Render-only: the Blender preview material's
  emission strength is lowered so the amber does not clip to yellow (Studio uses Neon with the palette colour).
- Cresting: chunkier (0.1 rail, broad spear points, alternating gold). Cream frieze under the mansion's plum storey added.

## 5. Iteration log (renders looked at)

- phase 1: mansion approved (4,060 -> 2,374 tris during phase 1; reference foursquare axis fixed; turret glow band
  replaced by windows).
- v1 (`art_victorian_lineup_v1`, `close_*_v1`): 4 pieces over budget (row house 1,654, tea parlor 1,934, captain's
  1,858, gabled 1,680); Moonlit Manor 16.6 tall (under band) and its moon applique / crescent finial read as gold blobs
  (bad crescent polygon); Moonlit and Observatory both read as "plum tower in the middle".
- v2 / final: budgets met by trimming small props (brackets, side windows, extra finials, flower heads); crescent
  rebuilt as a true crescent; Moonlit Manor re-coloured twilight blue and its finial raised (17.2); amber windows
  verified warm in close-ups.

Renders: `art_victorian_lineup_final.png` (+ `_grey`, `_800`, `_silhouette`, `_0stars`), `art_victorian_close_a_final.png`
(Commons + Rares), `art_victorian_close_b_final.png` (Legendary up), `art_victorian_phase1*.png` (phase-1 mansion +
scale pair with `sb_foursquare`; taken before the window / green corrections), `_v1` / `_v2` iterations.

## 6. Weakest pieces

- Painted Lady Cottage: the cream scallop band in the gable reads as a flat slab at close range.
- Lace Tea Parlor and Gaslight Row House share a mansard-box silhouette (the awning and stoops separate them in colour,
  not in silhouette).
- Clock Conservatory: glass is an opaque light-blue texture (no plants visible inside); the clock tower's iron belfry
  is heavy; the right clock face is hidden at the line-up angle.
- Starglass Observatory: the dome "slit" is three dark boxes and reads as blotches; the stars are flat slabs (crossed
  pair on the mast, so it holds up from most angles).
- Captain's Walk House: the telescope and captain on the roof are small at game distance.

## 7. Unverified (nothing has been seen in Studio)

- The import recipe was not run; meshes, palette texture, Neon amber, CollisionBox and star-stage visibility were never
  seen in Studio. Axis / winding follow the kit (verified for earlier sets, re-checked here only by the converter's
  signed-volume test).
- How `lit_warm` Neon looks next to other themes' pale `lit` windows in Studio lighting.
- Thin parts (fence spears 0.06, rails 0.06-0.08, mast 0.12) may shimmer at game distance.
- That worker 21's `victorian_mythic` / `victorian_celestial` effect suits these models (no Anim parts by design).
- Footprints 7.20-7.24 (Clock Conservatory, Moonlit Manor and Observatory overhangs slightly exceed the 7.2 lot plate,
  all <= 7.4).
