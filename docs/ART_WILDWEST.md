# Wild West building set v1 (T5)

Eight original, all-ages Wild West buildings for the `wildwest` theme (contract: `docs/THEMES_PASS.md` sections 1-3, 8-9),
built procedurally in Blender 5.2.2 (background mode only) and converted to local Roblox `.mesh` v2.00 files with
UVs into one palette texture, the same route as the v2 eggs (`docs/EGG_ART.md`). Style references
(`docs/reference/theme_ref_3_adobe_a.webp`, `theme_ref_4_adobe_b.webp`) were used for style only: sandstone and adobe,
heavy timber, deep window frames, warm lanterns, stacked towers. No building copies a reference building. No text,
weapons, alcohol signage, brands or interiors (closed shells).

## Renders (`evidence/2026-11-12/themes/`)

| File | What |
|---|---|
| `wildwest_lineup.png` + `_grey` | Phase 1 line-up (before polish), Rare -> Celestial left to right in pairs |
| `wildwest_lineup_final.png` + `_grey` | final line-up, every object incl. all star stages, at rest |
| `wildwest_beauty_<id>.png` | one per Mythic / Celestial (mill, depot, lodge, observatory) |
| `wildwest_signature_<name>.png` | 6-frame contact sheet of the `full` variant, start -> settle (Base + Anim parts; stage1_lights shown only at settle) |

Renders use the Blender objects with the palette texture sampled through their UVs (Closest filtering), i.e. the
same UVs that go into the `.mesh` files. Orthographic, three-quarter view, 30 degrees elevation (sheets 24).

## Kit (`art/blender/hac_wildwest_v1.py`)

1 unit = 1 stud, Z up, front = Blender +Y (= Roblox -Z), origin = bottom centre of the footprint.

| Kit piece | Function | Notes |
|---|---|---|
| adobe mass | `adobe()` | rounded-corner loft, 0.06-0.15 taper, chamfered "pillow" top edge |
| parapet | `parapet()` / `ring_wall()` | hollow rounded ring on roofs; also round rails, garden rings |
| sandstone quoins | `quoins()` | alternating `sand` / `sand_dk` corner blocks; Legendary+ only (rarity cue) |
| vigas | `viga()` / `vigas()` | 5-sided timber poles poking 0.4 out of walls (also radial rings on round towers) |
| deep window | `deep_window()` | dark pane + jambs + sandstone sill + timber lintel (frame depth makes it read recessed); lit pane -> `stage1_lights` |
| round window | `round_window()` | octagonal frame + pane (+ lit pane) |
| plank door | `plank_door()` | plank slab, jambs, lintel, two bars + Z brace |
| clay-tile roofs | `tile_gable()`, `shed_roof()`, cone / pyramid + `wedge()` ribs | barrel-tile ribs in `tile_dk` |
| stacked tiers | `adobe()` + `parapet()` per tier | pueblo tower (static), lodge (animated) |
| lanterns | `wall_lantern()`, `post_lantern()` | iron in Base, glow box in `stage1_lights` |
| dressing | `barrel()`, `crate()`, `pot()`, `saguaro()`, `prickly_pear()`, `flower_bed()`, `ristra()` | surface dressing / stage 2 |
| awning | `awning()` | striped, valance tabs |
| wind-sail | `sail()` | spar + canvas panel + red edge + 3 crossbars + gold tip |
| petal dome | `petal_geo()` | quarter dome shell (turquoise outside, gold edges, sky-blue inside) built closed, rotated open about its rim hinge |
| star | `star_prism()` | fan-triangulated 5-point star |
| resident | `person()` | small waving figure with brim hat / cap / soda cap |

## Palette (`art/export/wildwest_v1/hac_wildwest_palette.png`)

256 x 256, 32 columns x 8 px, one colour per full-height column; every face's UVs sit at its column centre
(u = (col + 0.5) / 32, v = 0.5), so mapping does not depend on V orientation and survives mips to 32 px.

| col | name | hex | col | name | hex |
|---|---|---|---|---|---|
| 0 | adobe | `#E9AF76` | 16 | canvas | `#FFF1DA` |
| 1 | adobe_lt | `#F8D9A8` | 17 | red | `#E14B3B` |
| 2 | adobe_rose | `#E58E6A` | 18 | gold | `#FFC234` |
| 3 | adobe_dk | `#C47F50` | 19 | brass | `#C88B2C` |
| 4 | sand | `#F3CD8C` | 20 | iron | `#4B4553` |
| 5 | sand_dk | `#CF9A5E` | 21 | cactus | `#5EB04B` |
| 6 | tile | `#DC6239` | 22 | cactus_dk | `#3B7F38` |
| 7 | tile_dk | `#A9482C` | 23 | pink | `#FF8EB0` |
| 8 | timber | `#8E5A33` | 24 | mint | `#9FE7C4` |
| 9 | timber_dk | `#5A3720` | 25 | skin | `#FFC9A0` |
| 10 | plank | `#BC844C` | 26 | eye | `#2A2230` |
| 11 | glass | `#2E4B78` | 27 | denim | `#4F7CC9` |
| 12 | turq | `#2BB3A6` | 28 | glow (Neon) | `#FFD35C` |
| 13 | turq_lt | `#8BE2D4` | 29 | star_glow (Neon) | `#FFE97F` |
| 14 | sky | `#4B8EDB` | 30 | sun_glow (Neon) | `#FF9B2E` |
| 15 | navy | `#2C3C82` | 31 | white | `#FFF8EE` |

Value structure (greyscale copy): walls light-mid, tile roofs and timber dark, glass darkest, lit panes / star /
sunstone lightest. Emissive colours are only ever used by emissive objects (asserted).

## Buildings

Sizes are Roblox X x Y(up) x Z in studs from the re-read `.mesh` files; all footprints <= 7.4 x 7.4, centred, nothing
below y = 0 (asserted by the converter).

| id | rarity | family | height (limit) | footprint X x Z | tris (budget) | mesh parts |
|---|---|---|---|---|---|---|
| `ww_adobe_casita` | Rare | Home | 4.42 (11) | 6.25 x 6.10 | 1,484 (1,600) | 4 |
| `ww_general_store` | Rare | Shop | 6.32 (11) | 7.05 x 6.63 | 1,488 (1,600) | 4 |
| `ww_pueblo_tower` | Legendary | Home | 11.08 (15) | 7.27 x 7.00 | 2,304 (2,400) | 4 |
| `ww_soda_parlor` | Legendary | Shop | 10.18 (15) | 7.00 x 6.80 | 2,324 (2,400) | 4 |
| `ww_goldwind_mill` | Mythic | Green | 14.71 (19) | 6.99 x 6.99 | 2,632 (3,200) | 9 |
| `ww_sunset_depot` | Mythic | Shop | 14.77 (19) | 7.25 x 6.80 | 2,368 (3,200) | 10 |
| `ww_starfall_lodge` | Celestial | Home | 22.83 (27) | 7.35 x 7.20 | 3,936 (4,200) | 8 |
| `ww_sunstone_observatory` | Celestial | Green | 19.10 (27) | 7.14 x 7.32 | 3,500 (4,200) | 9 |

### Design notes

- **Adobe Casita** (Rare). Silhouette: one low, soft-cornered adobe box with a raised parapet step over the front and a
  round kiva chimney; a timber portal with a small tile shed roof shelters the door (the one secondary shape). Palette
  adobe / adobe_lt / turq frames / tile. Kit: adobe, parapet, vigas, deep windows, plank door, shed roof, wall lantern.
  Rarity read: modest single volume, lowest in the set.
- **Dusty General Store** (Rare). Silhouette: tall stepped false front (boomtown facade) in sandstone with dark cornice
  boards, a plank-walled body with a tile gable behind, red/canvas striped porch awning on a boardwalk. Sign board carries
  only a gold coin + turquoise diamonds (no text). Kit: tile_gable, awning, deep windows, crates, barrel. Rarity read:
  single volume, flat facade, no trim beyond the cornice.
- **Pueblo Tower** (Legendary). Silhouette: three stepped adobe tiers stacked back-left, two leaning ladders, a timber
  ramada (shade frame) crowning the top tier, a horno oven on the first roof. Palette adobe + adobe_rose middle tier,
  turquoise door/frames. Rarity read: taller and stacked, sandstone quoins, vigas on every tier, expressive roofline.
- **Sarsaparilla Parlor** (Legendary). Silhouette: two storeys under a curvy Mission-style parapet with a pink coping and
  a round window, corner buttresses, and a giant soda-float glass (sarsaparilla, white scoop, cherry, striped straw) as the
  rooftop landmark. Palette adobe_lt + pink + mint, a deliberately sweeter shop colourway. Rarity read: unique roof shape,
  shutters, balcony, two awnings, richer trim.
- **Goldwind Mill** (Mythic, signature `mill_unfold`). Silhouette: tapered round adobe tower with sandstone courses, a
  ribbed conical tile cap with a gold ball finial, and four big canvas sails on a gold hub, standing in a round cactus
  garden with a water trough (Green family). Rarity read: a functional landmark with moving parts, tallest so far.
- **Sunset Depot** (Mythic, signature `depot_lanterns`). Silhouette: a sunset-rose station hall under one long tile roof
  that overhangs the timber platform on posts, a sandstone clock tower with quoins, a pyramid tile roof and a gold sun
  finial, plus an iron steam stack with a brass cap. The clock rests at about 5:50 (sunset). Three lanterns hang from
  the canopy beam. Rarity read: two strong masses (tower + canopy), clock face, moving parts.
- **Starfall Mesa Lodge** (Celestial, signature `lodge_stack`). Silhouette: a two-storey adobe lodge on a layered mesa
  rock with a long timber balcony, then three receding towers (rose / adobe / rose) each with vigas, parapets, a tile
  awning or balcony, the top one crowned with alternating gold merlons, a mast, and a big glowing star inside a gold
  ring. Rarity read: tallest building in the set; crowned and starred silhouette stays special with effects off.
- **Sunstone Observatory** (Celestial, signature `observatory_open`). Silhouette: a tall round sandstone tower on two
  garden terraces, four diagonal buttresses, two rings of vigas, a timber balcony with a gold rail and a brass telescope,
  and a turquoise-and-gold petal dome open like a crown around a glowing faceted sunstone with eight rays. Rarity read:
  crowned, most intricate top, unique dome.

### Objects, triangles, sizes, pivots

Pivots are Roblox model space (studs, relative to the building origin). Static objects use pivot (0, 0, 0).

| building | object | tris | size X x Y x Z | pivot | look |
|---|---|---|---|---|---|
| casita | Base / stage1_lights / stage2_extras / stage3_resident | 880 / 60 / 336 / 208 | 5.93 x 4.42 x 6.10 (Base) | - | textured / Neon `#FFD35C` / textured / textured |
| store | Base / stage1_lights / stage2_extras / stage3_resident | 1004 / 60 / 204 / 220 | 7.00 x 6.32 x 6.62 | - | same |
| pueblo | Base / stage1_lights / stage2_extras / stage3_resident | 1656 / 96 / 344 / 208 | 7.27 x 11.08 x 7.00 | - | same |
| parlor | Base / stage1_lights / stage2_extras / stage3_resident | 1632 / 136 / 356 / 200 | 7.00 x 10.18 x 6.60 | - | same |
| mill | Base / stage1_lights / stage2_extras / stage3_resident | 1540 / 84 / 408 / 208 | 6.99 x 14.71 x 6.99 | - | same |
| mill | anim_Hub | 56 | 0.92 x 0.92 x 0.62 | (0, 11.2, -2.5) | textured |
| mill | anim_Sail1..4 | 84 each | 3.0 x 3.4 x 0.25 | (0, 11.2, -2.5) (hub centre) | textured |
| depot | Base / stage1_lights / stage2_extras / stage3_resident | 1660 / 84 / 264 / 200 | 7.25 x 14.77 x 6.80 | - | same |
| depot | anim_HourHand / anim_MinuteHand | 12 / 12 | 0.17 x 0.51 / 0.67 x 0.44 | (0, 8.55, -0.30) / (0, 8.55, -0.35) (clock centre) | textured |
| depot | anim_Lantern1 / 2 / 3 | 20 each | 0.38 x 0.50 x 0.44 | (-2.1 / 0 / 2.1, 2.67, -2.6) (hook) | Neon `#FFD35C` |
| depot | anim_SteamCap | 76 | 1.12 x 0.68 x 1.12 | (2.35, 7.22, 1.75) (cap base) | textured |
| lodge | Base / stage1_lights / stage2_extras / stage3_resident | 1440 / 236 / 444 / 208 | 7.35 x 5.96 x 7.20 | - | same |
| lodge | anim_Tier1 / Tier2 / Tier3 | 508 / 528 / 532 | 4.78 x 4.00 x 4.94 / 3.48 x 3.95 x 3.79 / 3.46 x 9.98 x 2.46 | (0.25, 5.55, 0.65) / (-0.15, 9.25, 0.95) / (0.05, 12.85, 1.05) (tier bottom centre) | textured |
| lodge | anim_StarLantern | 40 | 2.47 x 2.35 x 0.54 | (0.05, 21.1, 1.05) (star centre) | Neon `#FFE97F` |
| observatory | Base / stage1_lights / stage2_extras / stage3_resident | 2076 / 120 / 664 / 200 | 7.14 x 16.33 x 7.32 | - | same |
| observatory | anim_Petal1 (front) / 2 (right) / 3 (back) / 4 (left) | 80 each | 2.9 x 2.9 x 1.14 | (0, 15.38, -1.91) / (1.91, 15.38, 0) / (0, 15.38, 1.91) / (-1.91, 15.38, 0) (rim hinge) | textured |
| observatory | anim_Sunstone | 120 | 4.08 x 2.35 x 4.08 | (0, 17.75, 0) (gem centre) | Neon `#FF9B2E` |

Part counts in Studio: mesh parts as in the table above (4 / 4 / 4 / 4 / 9 / 10 / 8 / 9) + `Root` + `CollisionBox`.
Visible at 0 stars: Base + Anim parts; stage parts toggle with stars.

## Signature motion (`art/export/wildwest_v1/signature_motion.json`)

Authored as Blender actions `<id>.<variant>.<Part>` in `hac_wildwest_v1.blend` (100 fps, pose markers on every action,
`full` assigned for playback), exported by READING BACK the f-curves and checked against `fcurve.evaluate` (worst
difference 0.000001). Schema = hatch-motion v2: `buildings[id].variants[full|reduced] = {duration, markers,
tracks[Part] = [{t, pos, rotDeg, scale, fade, ease}]}`, plus `pieces[Part].pivot`. `pos` is the part pivot in model
space; `rotDeg` is `CFrame.Angles` about the pivot relative to rest; every track ends at the rest pose (asserted).
Apply: `part.CFrame = model:GetPivot() * CFrame.new(pos) * CFrame.Angles(rot) * part.PivotOffset:Inverse()`;
scale about the pivot = `SpecialMesh.Scale = s`, `SpecialMesh.Offset = pivot * (1 - s)`; clamp `fade` to [0, 1].

| signature | full (s) | markers | what moves (Roblox axes) |
|---|---|---|---|
| `mill_unfold` | 3.0 | start 0, unfold 0.15, spin 0.95, settle 2.75, end 3.0 | Hub pops in (scale 0.01 -> 1, back_out, by 0.4); sails 1-4 unfold one by one (scale 0.01 -> 1 about the hub, back_out, 0.13 s apart) at rotZ -900; at `spin` all five turn rotZ -900 -> 0 (quad_inout, clockwise seen from the front) and stop at rest. Golden-dust FX: at `unfold` / `spin`. |
| `depot_lanterns` | 3.2 | start, clock 0.1, lantern1 1.25, lantern2 1.55, lantern3 1.85, steam 2.2, settle 2.95, end 3.2 | MinuteHand rotZ -720 -> 0 and HourHand -60 -> 0 (quad_inout, 0.1-1.2); each lantern pops in (scale 0.01 -> 1, fade 1 -> 0, back_out 0.28 s) then swings rotX 14 -> -7 -> 0; SteamCap sits low and squashed (y -0.12, scale 1.05/0.7/1.05), hops up 0.75 with a 14 degree tilt at 2.38, squashes on landing, small bounce, rest at 2.92. Steam puff FX at `steam`. |
| `lodge_stack` | 3.1 | start, tier1 0.15, tier2 0.75, tier3 1.35, star 1.95, settle 2.85, end 3.1 | Each tier starts sunk by 0.85 x its height, squashed (0.8/0.5/0.8) and hidden, then rises to rest (back_out 0.55 s) at its marker; StarLantern scale 0.01 -> 1.3 (2.3 s) -> 1 (2.6 s) while spinning rotY -360 -> 0, fade 1 -> 0. |
| `observatory_open` | 3.3 | start, open 0.2, rise 1.15, glow 2.2, settle 3.0, end 3.3 | Petals start closed into a dome (Petal1 rotX +48, Petal2 rotZ +48, Petal3 rotX -48, Petal4 rotZ -48 about their rim hinges) and open to rest (back_out 0.85 s, 0.1 s apart); Sunstone rises from y -2.6 inside the tower (scale 0.4 -> 1, fade 1 -> 0, rotY -180 -> 0, cubic_out, overshoot +0.35 at 1.95), settles at 2.2, glow pulse scale 1.25 at 2.45, rest at 2.75. |

`reduced` (all four, 0.5 s, markers start 0 / settle 0.4 / end 0.5): shell parts appear in place from scale 0.92 with
fade 1 -> 0 (quad_out, 0.4 s); emissive parts (lanterns, star, sunstone) simply switch on at 0.25 s (constant).
`stage1_lights` is static and is NOT part of the motion: keep it hidden until `settle` during a signature, or lit panes
on the rising lodge tiers float in the air (the contact sheets show it that way).

## Files

| Path | What |
|---|---|
| `art/blender/hac_wildwest_v1.py` | generator: kit, buildings, actions + motion export, OBJ/FBX export, renders |
| `art/blender/hac_wildwest_v1.blend` | scene `hac_wildwest` (one collection per building; anim objects with origin at pivot, rotation mode YZX; actions `<id>.<variant>.<Part>`) |
| `art/blender/hac_wildwest_v1_convert.py` | stdlib converter + self-checks (imports `tools/obj_to_rbxmesh.py` read-only) |
| `art/export/wildwest_v1/hac_wildwest_palette.png` | palette texture |
| `art/export/wildwest_v1/obj/<id>.obj/.mtl`, `fbx/<id>.fbx` | per building, all objects at rest (OBJ -Z forward / Y up; FBX -Z forward / Y up, no animation) |
| `art/export/wildwest_v1/rbxmesh/<object>.mesh` | 52 meshes, v2.00, 36-byte vertices with UVs |
| `art/export/wildwest_v1/manifest.json` | per building -> objects `{mesh, role, child, animPart, tris, verts, bbox, size, pivot, emissive, colours, color}` + building tris/parts/bbox |
| `art/export/wildwest_v1/signature_motion.json` | motion data (above) |
| `art/export/wildwest_v1/wildwest_v1_build.json`, `wildwest_v1_build_stats.json` | generator -> converter hand-off, Blender-side stats |
| `studio/WildWestManifest.luau` | generated `return [==[<manifest json>]==]` |
| `studio/ImportWildWest.luau` | Edit-mode recipe `function(manifestJson, opts)`; NOT run |

## Regenerate

```
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_wildwest_v1.py -- all
python art/blender/hac_wildwest_v1_convert.py
```
Modes after `--`: `lineup [tag]` (build + line-up render), `motion`, `export`, `render`, `all`, `sheet [id-substring]`.
`all` builds, asserts the envelope/budgets, authors the actions, writes `signature_motion.json`, exports OBJ/FBX,
renders everything (about 2 minutes) and saves the .blend. The script wipes the open file's data: background only,
never through a live Blender session. `--check` on the converter re-reads the listed meshes.

## Install + import (lead)

1. Copy `art/export/wildwest_v1/rbxmesh/*.mesh` AND `art/export/wildwest_v1/hac_wildwest_palette.png` to
   `<Studio content>\HAC\wildwest_v1\` (same content folder as the eggs, see `docs/ART_PIPELINE.md` step 3; copy again
   after Studio updates).
2. Put `studio/ImportWildWest.luau` and `studio/WildWestManifest.luau` as ModuleScripts in
   `ServerStorage.HAC_Recipes`, then in Edit mode:
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportWildWest.Source)()(require(R.WildWestManifest))`.
   It prints one line per building and replaces only `Assets.Buildings/<id>` for the eight `ww_*` ids.

## Unverified (nothing was loaded in Studio by T5)

The lead must check in Studio:
1. **Texture path**: `rbxasset://HAC/wildwest_v1/hac_wildwest_palette.png` loads on a SpecialMesh `TextureId` and the
   colours match the renders (the egg route proved the method; this folder/file is new).
2. **Facing**: art front is model -Z; the client turns Blender art 180 degrees so fronts face the porch (as for the
   eggs and v1 buildings) - check doors, clock and sails face the street.
3. **Pivots**: select an Anim part, check its pivot gizmo sits at the hub / clock centre / lantern hook / steam-cap base /
   tier bottom / petal hinge / star and gem centre listed above (mesh not recentred, as with `ImportArt`'s
   `MESH_RECENTRED = false`).
4. **Emissive look**: Neon parts with no texture in `#FFD35C` / `#FFE97F` / `#FF9B2E`; check they are not blown out
   at night or flat in daylight (the star and sunstone are big Neon areas).
5. **Star stage name**: the contract names the optional stage `stage2_extras`, but `src/client/World.luau`
   (`STAGE_PARTS`, T7's file) toggles `stage1_lights`, `stage2_flowers`, `stage3_resident`, so `stage2_extras` will
   currently stay visible at 0 stars. One of the two needs to change (World adding `stage2_extras`, or a rename here).
6. **Motion playback**: the Offset formula for scaling about the pivot, the fade clamp, and hiding `stage1_lights`
   until `settle` are T7's to implement; no motion was played in Roblox.
7. **Culling**: as with the v1 art, parts are 1x1x1 while meshes are up to 23 studs tall (lodge Tier3 + star); watch for
   popping at screen edges.
8. **Pivot-relative scale at 0.01**: SpecialMesh scale near zero was not tested; if it flickers, start from 0.05 with
   fade 1 (data change only).

## Self-critique

- Weakest: **Adobe Casita**. It is charming and on-theme but small and quiet next to the store; at phone distance its
  identity rests on the portal roof and chimney. Acceptable for a Rare, but a lead may want a stronger secondary
  (an outdoor horno or a taller parapet step).
- **Pueblo Tower vs Starfall Lodge** share the stacked-adobe language (by contract both stack); they separate by
  offset steps + ladders + ramada (pueblo) versus a centred spire with a crown and star (lodge), but the middle tiers
  look related.
- **Sunstone Observatory**'s lower tower is plain compared with its crown; the radial vigas help but it is still the
  most "lighthouse"-like silhouette in the set.
- Small residents (0.75-0.8 scale) are tiny on a phone; they are stage 3 dressing, not a silhouette element.
