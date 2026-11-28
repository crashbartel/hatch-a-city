# Art Deco art v1 (theme `artdeco`, 10 ad_* buildings)

The generator is `art/blender/hac_artdeco_v1.py` (+ `hac_artdeco_v1.blend`). It runs in background Blender 5.2 only and
uses the same pipeline as Seaside. The shared kit `art/blender/hac_suburban_kit.py` is imported READ-ONLY and only
re-pointed at runtime; the kit file is never edited. All work was done on files only; nothing was opened in Studio. Contract:
`docs/FREEBUILD_PASS.md` sections 0, 1, 4 (assignment 16).

## 1. Files

| File | What |
|---|---|
| `art/blender/hac_artdeco_v1.py` / `.blend` | generator: modes `lineup [tag]`, `close [ids]`, `phase1`, `all`; plain Python `--check` |
| `art/export/artdeco_v1/rbxmesh/*.mesh` | 40 meshes, Roblox .mesh v2.00, 36-byte vertices with UVs, 4 per building |
| `art/export/artdeco_v1/hac_artdeco_palette.png` | 512 x 512 palette, 8-px columns: suburban columns 0-38 unchanged + 15 deco columns 39-53 |
| `art/export/artdeco_v1/manifest.json` | format `hac-artdeco-v1/1`, same per-object schema as the Seaside manifest |
| `art/export/artdeco_v1/{obj,fbx}/`, `artdeco_build.json` | OBJ/FBX per building (Roblox axes) + the kit build json |
| `studio/ArtdecoManifest.luau` | generated: `return [==[<manifest json>]==]` |
| `studio/ImportArtdeco.luau` | import recipe (ImportSeaside shape, asserts `game.PlaceId == 0`) |
| `evidence/2026-11-12/freebuild/art_artdeco_*.png` | phase 1 (`phase1`, `_back`, `_scale`, `_game`), iterations `v1`, `v2`, final `lineup_final` (+ `_grey`, `_silhouette`, `_0stars`, `_800`), `plotview`, `close_a/b`, `game_scale` |

Rebuild: `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_artdeco_v1.py -- all`
This runs the build, the stats, the export, the conversion and its self-check, writes the manifest and Luau, saves the
`.blend`, and renders. To re-check only: `python art/blender/hac_artdeco_v1.py --check`. That re-reads all 40 meshes and checks
faces, vertex size, winding, UV columns, budget, height band, footprint, the 4 parts, and that the Luau matches the JSON.

## 2. Copy step + import (lead / Studio writer)

1. Copy into ONE flat folder `<Studio content>/HAC/artdeco_v1/`: `art/export/artdeco_v1/rbxmesh/*.mesh` (40) and
   `art/export/artdeco_v1/hac_artdeco_palette.png`. `python tools/install_content.py` does this, because it copies every
   `art/export/<set>/` folder.
2. Open the LOCAL place `place/HatchACity_local.rbxlx` (PlaceId 0). Put `studio/ImportArtdeco.luau` and
   `studio/ArtdecoManifest.luau` as ModuleScripts in `ServerStorage.HAC_Recipes`, then run in the command bar (Edit mode):
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportArtdeco.Source)()(require(R.ArtdecoManifest))`
3. The recipe replaces `ReplicatedStorage.HAC.Assets.Buildings/<id>` for the 10 ids in exactly the ImportSeaside shape:
   Root, CollisionBox, and Base / stage1_lights / stage2_extras / stage3_resident child Models with one `Mesh` part each.
   It sets `Theme = "artdeco"` and `Placeholder = false`. It refuses to run when PlaceId is not 0 or `Assets.Buildings`
   is missing.

## 3. The buildings (front = Blender +Y = Roblox -Z, footprint 7.2 <= 7.4, origin bottom centre, 4 parts each)

Ids, names, families, rarities and signatures equal the rows in `src/shared/Buildings.luau` (worker 09 had already
landed them, so the families there were used). Sunray Spire is `Home` there, so this set has no Green building.

| id | name | fam | rarity | tris / budget | height (band) | read |
|---|---|---|---|---|---|---|
| ad_corner_diner | Chrome Corner Diner | Shop | Common | 1,252 / 1,300 | 6.70 (5-8) | rounded streamline diner, teal kick base, red speed lines, chrome roof, ribbon windows, red door + porthole, abstract blade sign (discs, diamond, gold ball, amber neon edge), parasol table |
| ad_brass_flats | Brass Flats | Home | Common | 1,068 / 1,300 | 7.05 (5-8) | two-storey flats with a rounded corner, brass bands, ribbon windows + portholes, tall stair window with a stepped gold cap, teal roof-deck canopy, hedges |
| ad_cinema_palace | Cinema Palace | Shop | Rare | 1,248 / 1,600 | 9.85 (8.5-10) | low wide picture house, red cornice, V marquee with amber bulb strips + gold/teal discs, tall blade sign of discs / diamond / chevrons (no text), abstract poster frames, rope posts |
| ad_zigzag_apartments | Zigzag Apartments | Home | Rare | 1,586 / 1,600 | 8.85 (8.5-10) | long three-storey block with rounded ends, ribbon windows, teal bands, gold chevron friezes, gold/teal zigzag parapet, central stair tower |
| ad_sunburst_bank | Sunburst Bank | Shop | Rare | 1,118 / 1,600 | 8.85 (8.5-10) | wide stone temple on three steps, fluted sand pilasters with gold caps, bronze-gridded tall windows, projecting frontispiece with a 9-ray gold sunburst over bronze doors, stepped gold crest |
| ad_stepped_tower | Stepped Tower | Home | Legendary | 2,390 / 2,400 | 14.46 (12-14.5) | three setbacks + side wings on black granite, sand piers, teal cornices, chevron friezes, sunburst portal, gold fan crown with the needle more than 1 stud above the fan tips |
| ad_grand_hotel | Grand Deco Hotel | Home | Legendary | 2,158 / 2,400 | 14.41 (12-14.5) | wide symmetric hotel: streamline wings (rounded corners, ribbons, teal bands, teal pennants), piered centre block, lit revolving-door drum under a long canopy, tower with fan crown + needle |
| ad_sunray_spire | Sunray Spire | Home | Mythic | 1,932 / 3,200 | 18.46 (17-18.5) | streamline podium, slender piered shaft with corner pylons, setback drum, tall radiant spire: four 5-ray sunray fans, four tall gold fins, octagonal gold needle, teal collar + gold orb |
| ad_golden_terminal | Golden Terminal | Shop | Mythic | 1,794 / 3,200 | 17.41 (17-18.5) | grand arched terminal hall: huge sunburst arch window (amber wedges between gold ray mullions), teal barrel roof with gold ribs, fluted pylons with amber lantern tops, beacon tower with ray crown + needle behind |
| ad_crown_tower | Crown Tower | Home | Celestial | 3,178 / 4,200 | 25.26 (21-26) | tallest stepped tower (podium + 3 shafts, corner pylons at every setback), two-tier radiant gold crown of 9 + 5 rays on all four faces, stepped sand / teal / gold crown blocks, gold spire with a big crossed 3D star |

Height bands come from FREEBUILD_PASS section 4 (Celestial 21-26, max 27). In every pair the higher rarity is taller.
The Commons and Rares are low and horizontal (streamline bodies, ribbon windows, banded speed lines). Their Rare heights
come from vertical accents: the blade sign, the stair tower and the bank's frontispiece. Only Legendary and above are
towers.

## 4. Lead corrections applied (Phase 1 review)

1. **Stone dominates.** New `field()`: a dark bronze-black glass sheet (`deco_glass` 3A3330), bronze spandrels, and WIDE
   sand piers (about 56 % of the bay pitch, so the stone is wider than the glass). Amber light (`deco_lit` FFB04A) fills
   about half the bays, as runs of floors chosen deterministically per seed. The rest of the panes stay dark.
2. **Gold pushed to orange-brass.** `deco_gold` is now DE8B1F and `deco_brass` A9692A. Crowns, chevrons and sunbursts
   separate from the amber window light in the line-up.
3. **Crowns grow with rarity.** Legendary: fan + needle (Stepped Tower needle 14.46, fan tips about 13.3). Mythic: tall
   radiant spire / grand arched hall. Celestial: two-tier four-face radiant crown + 3D star. It is unmistakable in
   `art_artdeco_lineup_final_silhouette.png`. The crown is an original flat-ray ziggurat design, with no terraced arches or
   triangle-window crown.
4. Commons and Rares are low and horizontal (see section 3).

## 5. Signatures

Mythic rows use `artdeco_mythic` and the Celestial row uses `artdeco_celestial` (worker 21's parametric themed effect). As in
Seaside, NO Anim parts are exported. The focal point is the bounding-box top: the spire needle, the beacon needle, or the
star. Each manifest entry carries a `signatureNote`.

## 6. Kit re-pointing (runtime only, kit file untouched)

`K.PALETTE` is the first 39 kit colours + `deco_cream, deco_sand, deco_stone, deco_black, deco_teal, deco_teal_dark,
deco_gold, deco_brass, deco_glass, deco_paving, deco_lit (emissive), deco_bronze, deco_chrome, deco_red, deco_mint`.
`PIDX` and `EMISSIVE` are recomputed. These are also set:
- `PALETTE_FILE`, `PALETTE_PATH`, `EXPORT_ROOT`, and `MESH_PREFIX` (`rbxasset://HAC/artdeco_v1/`)
- `OPEN_BACKS = True` (kit 1.1 opt-in: facade boxes drop their hidden back face)
- Celestial 27 / 4,200 in `HEIGHT_LIMIT` / `BUDGET`

Every stage1_lights object is the single emissive colour `deco_lit`.

## 7. Iteration log (renders looked at)

- **phase 1** (approved by the lead): Stepped Tower only. First build was 3,014 tris, 14.91 tall, footprint 7.48. I trimmed
  the pylons, lamps and side friezes and narrowed the wings to reach 2,388 / 14.31 / 7.20. The sb_foursquare reference
  import had rotated objects; I baked the transforms.
- **v1** (all ten, lead corrections applied): the Diner was over budget (1,412). The Stepped Tower was 2,444. The Grand
  Hotel was 14.61 tall (out of band), and its outward flags pushed the footprint to 7.6. Brass Flats had a lit pane floating
  off the rounded corner, because a ribbon's lit run was longer than its pane count. The Terminal's frontispiece hid the
  barrel roof. The Crown Tower's crown and star were small for a Celestial.
- **v2**:
  - The Diner uses 2-segment rounded corners, two speed lines and no vent: 1,252.
  - Stepped Tower: removed the back crown rays and the side frieze bands, and thinned the tier-2 back field: 2,390.
  - Grand Hotel: flags point inwards, shorter needle: 14.41, 7.2.
  - Ribbon lit runs are clamped.
  - The Brass Flats roof deck is teal.
  - Terminal: the frontispiece was lowered to 5.6 with a stepped crest over the arch, so the teal barrel roof shows.
  - Crown Tower: lower rays 2.9, upper rays 2.15, star r 1.2: 25.26.
- **final**: v2 silhouette showed Zigzag Apartments as a tall box. The block was lowered from 7.2 to 5.9 (three compressed
  ribbon floors), with a taller zigzag parapet and a stair tower reaching 8.85. That is horizontal and still inside the
  Rare band.

## 8. Weakest pieces

- **Sunburst Bank:** the plainest silhouette of the Rares (a box with a small crest). Its sunburst only reads from the
  front.
- **Zigzag Apartments:** at 1,586 / 1,600 there is no budget left. The zigzag parapet is thin at phone distance.
- **Brass Flats:** the left parapet block and the rear stair bay feel unresolved from the back.
- **Rays and stars are flat slabs.** They read edge-on from some free-rotation angles (15-degree steps). The Crown Tower
  star is crossed, so it never vanishes.
- **Commons look alike:** both are cream boxes with rounded corners, told apart mainly by colour (red/chrome vs brass).
- The phase-1 renders (`art_artdeco_phase1*.png`) show the pre-correction palette. They were kept as the review record and
  not re-rendered.

## 9. Unverified (nothing has been seen in Studio)

- The import recipe was not run. Meshes, the palette texture, Neon amber lights, the CollisionBox and star-stage
  visibility were never seen in Studio. Axis and winding conventions are the kit's (verified for earlier sets, not
  re-verified here).
- That `artdeco_mythic` / `artdeco_celestial` (worker 21) look right on these heights, and the hatch-card miniature of a
  25-stud tower.
- Thin parts may shimmer at game distance: flag poles 0.05, lamp posts, chevron prisms 0.07 deep, ray slabs 0.12.
- The OPEN_BACKS facade boxes have no back face; this is invisible only while they sit flush on a wall. Free rotation does
  not change that.
