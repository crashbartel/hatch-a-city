# Modern building set v1 (T6)

The eight `md_*` buildings of the Modern theme, made procedurally in Blender 5.2.2 (headless) and converted to local
Roblox `.mesh` v2.00 files with UVs into ONE palette texture. Contract: `docs/THEMES_PASS.md` sections 2, 3, 8.
Reference `docs/reference/theme_ref_2_modern.webp` was used for style only (clean volumes, pitched and flat roofs,
rows of lit windows, balconies, small house to tower progression). No building copies it. The set follows the classic
house style (`art/blender/hac_set_v1.py`): chunky, toy-like, warm saturated colours, readable from a high
three-quarter camera. It has no text, no brands and no interiors (closed shells).

Renders (`evidence/2026-11-12/themes/`):

| File | What |
|---|---|
| `modern_lineup.png` + `_grey.png` | phase 1 line-up (re-rendered after the last phase 1 change) |
| `modern_lineup_final.png` + `_grey.png` | final line-up, Rare to Celestial left to right in pairs, all star stages shown |
| `modern_beauty_<id>.png` | one per Mythic/Celestial |
| `modern_signature_<name>.png` | 6 frames from `start` to `settle` of the `full` variant (Base + stage1 + Anim; a part with fade > 0.5 is hidden in the sheet) |

Every render uses the generated meshes with the palette texture sampled through their UVs (Closest filtering).

## Per building

Sizes are Roblox X x Y(up) x Z in studs, read back from the `.mesh` files. Every building is on a 1 x 1 cell (8 x 8)
with footprint <= 7.4 x 7.4.

| id | Rarity | Tris / budget | Mesh parts | Size (X x H x Z) | Height cap |
|---|---|---|---|---|---|
| `md_maple_bungalow` | Rare | 1,260 / 1,600 | 4 | 7.09 x 5.59 x 6.98 | 11 |
| `md_corner_cafe` | Rare | 1,596 / 1,600 | 4 | 6.90 x 8.05 x 6.90 | 11 |
| `md_balcony_row` | Legendary | 2,372 / 2,400 | 4 | 7.26 x 12.75 x 6.90 | 15 |
| `md_pocket_park` | Legendary | 2,140 / 2,400 | 4 | 7.00 x 12.29 x 7.00 | 15 |
| `md_lantern_lofts` | Mythic | 2,860 / 3,200 | 10 | 7.10 x 16.95 x 7.10 | 19 |
| `md_skylight_market` | Mythic | 2,316 / 3,200 | 10 | 7.20 x 13.65 x 7.10 | 19 |
| `md_aurora_tower` | Celestial | 2,780 / 4,200 | 10 | 7.20 x 25.83 x 7.20 | 27 |
| `md_garden_spire` | Celestial | 2,928 / 4,200 | 10 | 7.24 x 26.40 x 7.29 | 27 |

The Mesh parts column counts all objects. Root and CollisionBox are extra plain parts.

### md_maple_bungalow (Rare, Home)
- **Idea:** a low warm-white house with a wide navy pitched roof (ridge along X, eaves front and back). It has a
  timber-clad flat-roofed wing with a corner window, a coral door under a slim porch canopy and a round orange-red
  maple in the yard. It is the smallest, plainest silhouette: one roof, one chimney.
- **Palette:** wall_white `#FFF4E4`, roof_navy `#45597C`, wood `#C98A55`, teal `#4FC1B4` (chimney cap, deck),
  coral `#FF7D68` (door), maple `#F2733A`.
- **Kit:** `cbox` volumes, `gable_x`, `band`, `window`, `door`, `canopy`, round gable window, tree (two-tone ico).
- **Objects (tris):** Base 708, stage1_lights 112 (window bands, gable round window, porch light),
  stage2_extras 288 (hedge, planters, flowers), stage3_resident 152 (waving resident at the door).

### md_corner_cafe (Rare, Shop)
- **Idea:** a two-storey corner cafe. The front-right corner is a round glass drum (lit on both floors) that wraps
  the corner. The ground floor is teal and the upper floor warm white. It has a sunny/white striped awning and a round
  coral sign disc on the roof with a teal cup icon (no text). Bistro tables with parasols sit out front.
- **Palette:** teal, wall_white, sunny `#FFC94D`, coral, glass_dark `#4E6E99`, metal `#4A5062`.
- **Kit:** boxes, rounded glass corner (10-sided cylinder plus radial mullions), floor band and cornice wrapping the
  corner, `parapet`, `awning`, `band`.
- **Objects (tris):** Base 976, stage1_lights 168, stage2_extras 288 (2 tables, parasols, stools, planters),
  stage3_resident 164 (barista in an apron). At 1,596 / 1,600 it has no headroom left.

### md_balcony_row (Legendary, Home)
- **Idea:** three tall narrow townhouses (teal / warm white / peach) with front gables of different heights
  (10.0 / 12.75 / 9.2), which gives a sawtooth skyline. Each has glass-balustrade balconies and french windows on
  alternating floors and its own door colour. The middle house has a round gable window. Rarity reads from height
  (about 1.6 x the Rares), the stepped roofline and the balcony detail.
- **Palette:** teal, wall_white, peach `#FFC6A2`, roofs roof_navy / teal_dark `#2C8F8A` / coral_dark `#D9574B`,
  glass_sky `#9ED8F2` balustrades (coral on the middle house).
- **Kit:** boxes, `gable_y`, `balcony`, `window`, `door`, `canopy`, planter boxes.
- **Objects (tris):** Base 1,600, stage1_lights 324, stage2_extras 296 (balcony planters, bushes),
  stage3_resident 152 (resident on the middle balcony).

### md_pocket_park (Legendary, Green)
- **Idea:** a glazed garden cafe ground floor with a mint upper floor. A lawn roof garden on top carries two round
  trees, a teal pergola with a bench and string lights, planter edges and vines hanging over the facade. A sunny
  pavilion at the back-left has its own roof garden and a tree that tops out at 12.3. Green-family read: the trees and
  vines are the silhouette.
- **Palette:** wall_white, mint `#A9E8CF`, sunny, teal / teal_dark, leaf `#6CC24A` / leaf_light `#A5DE63` /
  leaf_dark `#3F8F3A`, wood.
- **Kit:** `band` (teal_dark mullions), `door`, `canopy`, roof slab + lawn, pavilion `cbox`, `tree`, `bush`,
  pergola from boxes.
- **Objects (tris):** Base 1,476, stage1_lights 332 (bands + pergola string lights), stage2_extras 180 (roof and door
  flowers), stage3_resident 152 (gardener on the roof).

### md_lantern_lofts (Mythic, Home), signature `lofts_lightup`
- **Idea:** a timber ground floor plus three stacked loft modules (teal / coral / sunny), each offset a little like
  playfully stacked blocks. Every module has big cross-mullion loft windows, flower boxes and a wall lantern. The top
  carries a glass "lantern" pavilion with a teal pitched roof and a sunny finial, so the whole building reads as a
  lantern stack.
- **Palette:** wood, teal, coral, sunny, trim `#FFFCF5`, glass_sky, teal_dark roof.
- **Kit:** `cbox` floor modules with slab edges, `window(cross)`, `planter_box`, `parapet`, `gable_x`, lamp posts.
- **Objects (tris):** Base 420 (plinth + ground floor), stage1_lights 84, Floor1 448, Floor2 448, Floor3 716
  (includes the roof pavilion), Windows1 108, Windows2 108, Windows3 120 (includes the lit pavilion),
  stage2_extras 256 (ground only), stage3_resident 152 (ground only).
- **Why Mythic:** a 17-stud stacked mid-rise with a crowning lantern. Its colour blocks change floor by floor.

### md_skylight_market (Mythic, Shop), signature `market_unfold`
- **Idea:** a warm-white market hall with teal pilasters and a coral base band. It has two lit stall openings with
  counters and produce, a tall glass entrance and a clerestory window ring. Two glass gable roofs (four glass panels on
  teal ribs, glazed gable triangles) give an M-shaped front. A teal stair tower at the back-left rises to 13.65 with a
  lit lantern room, a coral pyramid cap and a sunny pennant.
- **Palette:** wall_white, teal / teal_dark, glass_sky, coral, sunny, wood counters.
- **Kit:** boxes, `band`, glazed gable prisms, roof panels built in hinge space, `awning`, `cbox` tower.
- **Objects (tris):** Base 960, stage1_lights 176, RoofPanel1-4 92 / 72 / 72 / 92, Awning1-2 144 each,
  stage2_extras 400 (crates, fruit, planters), stage3_resident 164 (vendor).
- **Why Mythic:** a unique glass roof shape plus the tower. It is shorter than the lofts; the rarity reads from roof
  shape and moving parts rather than height.

### md_aurora_tower (Celestial, Home), signature `tower_rise`
- **Idea:** a slender residential tower in three tapering octagonal sections (teal, mint, lilac). Each section has two
  floors of window bands on four faces, wraparound balcony slabs and a glass balustrade. It stands on a white lobby
  podium with a planted terrace, and on top is a tiara crown of eight pastel fins leaning outward around a white
  spire with a sunny star, ringed by a glowing aurora halo. With effects off it still reads as special: the crown is
  textured geometry, not Fx.
- **Palette:** teal, mint, lilac `#B9A6F0`, flower_pink `#FF8FB1`, sunny, wall_white, trim, aurora glow `#8CF5E0`.
- **Kit:** `cbox` octagon sections (each upper section fits inside the one below so it can telescope), slab and
  balustrade rings, window bands, crown fins (`prism_x` leaned 14 degrees), halo ring.
- **Objects (tris):** Base 696, stage1_lights 84, Section1-3 456 each, Windows1-3 96 each, Crown 200, Aurora 144.
  There is no stage2/stage3: the 10-part cap is used by the signature pieces.

### md_garden_spire (Celestial, Green), signature `spire_bloom`
- **Idea:** a mint eight-sided garden core rising from a round lawn plaza. Four cantilevered lawn terraces spiral
  around it (azimuth 20, 105, 190, 275 degrees), each with a tree or bush, flowers and hanging vines. A warm light
  ribbon winds up the core, and the top is a blooming flower (six coral/pink petals around a sunny bud on a teal
  cone). The silhouette is a spiral of green discs plus a flower crown.
- **Palette:** mint, trim, wood / trim terrace rims, leaf greens, coral, flower_pink, sunny, teal, ribbon glow
  `#FFE27A`.
- **Kit:** `prism` n-gons, terrace slabs, `tree`, `bush`, helix ribbon (14 boxes per turn), petal and leaf prisms.
- **Objects (tris):** Base 668, stage1_lights 252 (core slots + door), Terrace1-4 284 each, Ribbon1-3 168 each,
  stage2_extras 368 (flower beds, benches).

## Objects, pivots, motion

Object names are `<id>_Base`, `<id>_stage1_lights`, `<id>_stage2_extras`, `<id>_stage3_resident` and
`<id>_anim_<Part>`. One `.mesh` per object: `art/export/modern_v1/rbxmesh/<object>.mesh`. Mesh vertices are in
building space, so every Part sits at the model origin. Non-anim objects have pivot (0, 0, 0). Anim pivots are in
Roblox axes (x right, y up, z = back; the front is -Z):

| Building | Part | Pivot | Emissive |
|---|---|---|---|
| lofts | Floor1 / Windows1 | (0.30, 3.65, -0.20) | Windows: lit |
| lofts | Floor2 / Windows2 | (-0.30, 6.80, 0.15) | Windows: lit |
| lofts | Floor3 / Windows3 | (0.20, 9.95, -0.25) | Windows: lit |
| market | RoofPanel1 (outer +X slope) | (3.20, 4.70, 0.30), the hinge on the eave | |
| market | RoofPanel2 / RoofPanel3 (valley slopes) | (0.00, 4.70, 0.30), the valley hinge | |
| market | RoofPanel4 (outer -X slope) | (-3.20, 4.70, 0.30) | |
| market | Awning1 / Awning2 | (-1.65, 2.95, -2.00) / (1.65, 2.95, -2.00), the wall line at the awning top | |
| tower | Section1 / Windows1 | (0, 4.15, 0) | Windows: lit |
| tower | Section2 / Windows2 | (0, 9.55, 0) | Windows: lit |
| tower | Section3 / Windows3 | (0, 14.95, 0) | Windows: lit |
| tower | Crown | (0, 20.35, 0) | |
| tower | Aurora | (0, 22.70, 0) | aurora |
| spire | Terrace1-4 | (0, 5.0 / 9.3 / 13.6 / 17.9, 0), on the core axis | |
| spire | Ribbon1-3 | (0, 1.2 / 8.4 / 15.6, 0), segment bottom on the axis | ribbon |

Panels are numbered from the viewer's left to right as seen from the front (+X to -X). Emissive Anim parts carry
`StarStage = 1`, since they are the building's lights.

`art/export/modern_v1/signature_motion.json` uses the hatch-motion v2 schema keyed by building id:
`buildings[id] = {signature, markerNames, pieces[part] = {pivot, object, mesh, emissive, starStage},
variants.full|reduced = {duration, markers, tracks[part] = [{t, pos, rotDeg, scale, fade, ease}]}}`. FPS is 100.
`pos` is the pivot position, `scale` multiplies about the pivot, and `fade` runs 0 (shown) to 1 (hidden). Every track
starts hidden, low or folded and ends exactly at rest (asserted). The export is read back from the Blender actions
(`<id>.<variant>.<Part>`, with pose markers) and checked against `fcurve.evaluate` (worst difference 1e-6).

| Signature | Full | Keys (full variant, Roblox axes) | Reduced (0.45 s) |
|---|---|---|---|
| `lofts_lightup` | 2.6 s; markers start 0, floor1 0.15, floor2 0.75, floor3 1.35, settle 2.4, end 2.6 | Floor k pops up at its marker from scale (0.9, 0.08, 0.9), quad_out to (1.05, 1.12, 1.05), then (0.98, 0.95, 0.98), rest at +0.52 s. Windows k switch on at marker + 0.55..0.67 (fade 1 to 0, scale 0.94 to 1.03 to 1). Floor3 takes one breath (1.02, 1.04, 1.02) at 2.1 and settles at 2.4 | floors fade 0.6 to 0 in place; windows fade on 0.15 to 0.35 |
| `market_unfold` | 2.7 s; start 0, panel1 0.2, panel2 0.5, panel3 0.8, panel4 1.1, awnings 1.75, settle 2.45, end 2.7 | Each panel starts folded flat (rotDeg z = +48 for panels 1 and 3, -48 for 2 and 4, scale 0.9, hidden), lifts to 7 degrees past rest at +0.38 s, rests at +0.56. Awnings roll out on Z (front depth) from scale z 0.04 to 1.1 and then 1 (1.75 / 1.97 s) | all fade in place; Awning1 is the soft accent (scale 0.92 to 1) |
| `tower_rise` | 3.3 s; start 0, floor1 0.1, floor2 0.65, floor3 1.2, crown 1.85, settle 3.05, end 3.3 | Section k starts one section height lower (inside the wider part below), rises to +0.3 studs over rest (scale 0.98, 1.03, 0.98) in 0.42 s, rests at +0.6. Windows k light at +0.6..0.72. Crown spins in from rotY -90 at scale 0.15 to +10 degrees at scale 1.08 (2.3 s), rests at 2.5. Aurora back_out from scale 0.3 / rotY -120 (2.3 s) to rest at 3.05 | sections fade, windows on, Aurora is the accent |
| `spire_bloom` | 3.1 s; start 0, terrace1 0.15, terrace2 0.55, terrace3 0.95, terrace4 1.35, ribbon 1.55, settle 2.85, end 3.1 | Terrace k starts aligned with Terrace1 (rotY 0 / -85 / -170 / -255), scale 0.3, then fans out to +6 degrees at scale 1.07 in 0.5 s and rests at +0.7. Ribbon k grows up from its bottom (scale y 0.04 to 1.03 to 1) at 1.55 / 1.93 / 2.31 | terraces fade, ribbons switch on |

The Section1 start pose is partly below y = 0 (hidden inside the podium and under the plot floor).

## Palette texture

`art/export/modern_v1/hac_modern_palette.png`: 256 x 256, 32 columns x 8 px, one colour per full-height column
(the same layout as the egg palette). Every face's UVs sit at its column centre `u = (col + 0.5) / 32, v = 0.5`.
The converter asserts that each face lands in its material's column. There are 32 colours (all columns used),
names and hex in `PALETTE` in the generator and in `manifest.json`. `lit`, `aurora` and `ribbon` are emissive;
emissive objects are asserted to be exactly one colour.

## Files

| Path | What |
|---|---|
| `art/blender/hac_modern_v1.py` | generator + kit + motions + export + converter/check (no randomness) |
| `art/blender/hac_modern_v1.blend` | scene `hac_modern`, one collection per building, objects at rest (anim objects located at their pivots), actions `<id>.full/reduced.<Part>` with pose markers; `full` assigned |
| `art/export/modern_v1/obj/<id>.obj/.mtl`, `fbx/<id>.fbx` | rest pose, -Z forward, Y up, studs (the FBX keeps each anim object's pivot as its object origin) |
| `art/export/modern_v1/rbxmesh/*.mesh` | 56 meshes, v2.00, 36-byte vertices with UVs |
| `art/export/modern_v1/modern_v1_build.json` | generator to converter hand-off (palette, roles, pivots) |
| `art/export/modern_v1/manifest.json` | per building: name, family, rarity, signature, tris, parts, bbox, size, objects{mesh, role, group, animPart, tris, verts, bbox, size, pivot, emissive, starStage, color, colours} |
| `art/export/modern_v1/signature_motion.json` | signature motions (see above) |
| `studio/ModernManifest.luau` | generated `return [==[<manifest json>]==]` |
| `studio/ImportModern.luau` | Edit-mode recipe `function(manifestJson, opts)` (not run) |

## Regenerate

1. Headless Blender (never through the MCP bridge: `build()` resets the open file):
   ```
   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_modern_v1.py -- all
   ```
   This builds, authors the motions, exports OBJ + FBX, converts and self-checks the meshes (UV columns, counts,
   winding, budgets, part cap, envelope, height), writes the manifest, `ModernManifest.luau` and
   `signature_motion.json`, renders, and saves the .blend. `-- lineup` builds and renders only the line-up
   (phase 1).
2. Optional independent re-check with plain Python: `python art/blender/hac_modern_v1.py --check`.
3. Copy into Studio's content folder (copy again after every Studio update):
   ```powershell
   $exe = Get-ChildItem "$env:LOCALAPPDATA\Roblox\Versions" -Recurse -Filter RobloxStudioBeta.exe | Sort-Object LastWriteTime | Select-Object -Last 1
   $c = Join-Path $exe.DirectoryName "content\HAC\modern_v1"
   New-Item -ItemType Directory -Force $c | Out-Null
   Copy-Item "art\export\modern_v1\rbxmesh\*.mesh", "art\export\modern_v1\hac_modern_palette.png" $c -Force
   ```
4. Studio (Edit mode, place 78764142489156): ModuleScripts `ServerStorage.HAC_Recipes.ImportModern` and
   `ServerStorage.HAC_Recipes.ModernManifest` with the two files' text, then
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportModern.Source)()(require(R.ModernManifest))`.
   It replaces only `Buildings/<id>` for the eight `md_*` ids. Re-run it after `BuildWorld`.

## Unverified: what the lead must check (nothing was loaded in Studio)

1. **Texture path:** `SpecialMesh.TextureId = rbxasset://HAC/modern_v1/hac_modern_palette.png` loads from the content
   folder. If a part shows flat in `Part.Color` (its first palette colour), the texture did not load.
2. **Colours and UVs:** the buildings look like `modern_lineup_final.png`. A mirrored U would swap colours; V cannot
   matter because the palette is constant along V. Columns are 8 px wide, so check for fringing at distance (as with
   the eggs).
3. **Pivots:** e.g. `Buildings.md_skylight_market.Anim.RoofPanel1:GetPivot().Position == (3.2, 4.7, 0.3)` and
   `md_aurora_tower.Anim.Crown` is at (0, 20.35, 0). Meshes are assumed NOT to be recentred by Studio (as in
   ImportArt/ImportEggs).
4. **Facing:** fronts are -Z in the asset. World turns Blender art 180 degrees at clone time, so the door, awnings and
   cafe corner should face the porch. The motion tracks are in the model's own space (apply them before the turn).
5. **Emissive look:** windows, aurora and ribbon are Neon with no texture. Check they glow without washing out the
   facades (bloom), and that the lit panes (0.03 in front of the dark glass) do not z-fight at distance.
6. **Star stages vs anim lights:** `World.applyStars` looks for `stage2_flowers` (classic name). This set uses the
   contract name `stage2_extras`, so stage 2 will not toggle until T7/World adds that name. Emissive Anim parts
   (Windows*, Aurora, Ribbon*) are outside `stage1_lights` and stay visible at 0 stars unless the client honours their
   `StarStage = 1` attribute.
7. **Signature playback:** `fade` is meant as LocalTransparencyModifier. At rest the lofts, tower and spire are
   mostly Anim parts (the lofts' Base is only the ground floor), so if the client hides Anim parts at the start and
   never plays the motion, those buildings look unfinished.
8. **Culling:** 1x1x1 parts carrying meshes up to 26 studs tall may be culled early at screen edges (see
   `docs/ART_PIPELINE.md`; fix by sizing parts to the mesh bbox and `SpecialMesh.Scale = 1/size`).
9. `ImportModern.luau` has not been executed by anyone.

## Weak spots (T6's own critique)

- **Skylight Market** is the weakest Mythic. Its main mass (hall plus glass roof) is only about 6.6 studs; the tower
  carries the height. From the high camera it reads close to a Legendary in size, so its rarity rests on the unique
  glass roof and the moving parts.
- Lit windows are large flat yellow areas. With every stage on, the set is very yellow and high-key. That is the
  theme's signature, but at 0 stars the facades show dusty-blue glass instead, which is calmer.
- Maple Bungalow is small (5.6 tall). Next to the 8-stud cafe it is the quietest piece, which is right for a Rare
  but low on charm.
- The cafe sits at 1,596 / 1,600 tris, so it has no headroom for more detail.
- The Aurora Tower and Sky Garden Spire share a "column + crown" read at a distance; their colour (lilac bands vs
  green spiral) and crowns (fin tiara vs flower) separate them up close.
- Render labels are Blender text objects, not part of any asset.
