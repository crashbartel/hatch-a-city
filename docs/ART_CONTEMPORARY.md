# Contemporary art v1 (10 ct_* buildings, shop egg #2, shown to players as "Modern")

The generator is `art/blender/hac_contemporary_v1.py` (+ `hac_contemporary_v1.blend`). It runs in background Blender 5.2
only. It uses the Seaside pipeline: the shared kit `art/blender/hac_suburban_kit.py` is imported READ-ONLY and
re-pointed at runtime, never edited. Contract: `docs/FREEBUILD_PASS.md` sections 0, 1 and 4. Ids, names, families,
rarities and the signature come from `src/shared/Buildings.luau` (worker 09), and `--check` asserts them.
Reference `docs/reference/freebuild/theme_2_contemporary.png` was used for style only. The ideas taken from it are
glass, white slabs, and warm-lit sky-garden notches stepping up a tower. No real building is copied.

## 1. Files

| File | What |
|---|---|
| `art/blender/hac_contemporary_v1.py` / `.blend` | generator (modes `lineup [tag]`, `close [ids]`, `all [tag]`; plain Python `--check`) |
| `art/export/contemporary_v1/rbxmesh/*.mesh` | 40 meshes, Roblox .mesh v2.00, 36-byte vertices with UVs (4 per building) |
| `art/export/contemporary_v1/hac_contemporary_palette.png` | 512 x 512 palette in 8-px columns: suburban columns 0-38 unchanged + 14 contemporary columns 39-52 |
| `art/export/contemporary_v1/manifest.json` | format `hac-contemporary-v1/1`, same per-object schema as the Seaside / Suburban manifests |
| `art/export/contemporary_v1/{obj,fbx}/`, `contemporary_build.json` | OBJ/FBX per building (Roblox axes) + the kit build json |
| `studio/ContemporaryManifest.luau` | generated: `return [==[<manifest json>]==]` |
| `studio/ImportContemporary.luau` | import recipe (Seaside shape; asserts `game.PlaceId == 0`) |
| `evidence/2026-11-12/freebuild/art_contemporary_*.png` | see section 5 |

Rebuild everything: `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_contemporary_v1.py -- all`
This builds, prints stats and band checks, exports, converts, self-checks, writes the manifest and Luau, saves the
.blend and renders.
Re-check only: `python art/blender/hac_contemporary_v1.py --check`. It re-reads all 40 .mesh files and checks faces,
vertex size, positive volume (winding), UV columns vs colours, budget, parts, footprint, height cap and band, catalog
family / rarity / signature, and whether the Luau manifest is in sync.

## 2. Copy step + import (lead)

1. Copy into ONE flat folder `<Studio content>/HAC/contemporary_v1/`: `art/export/contemporary_v1/rbxmesh/*.mesh` (40)
   and `art/export/contemporary_v1/hac_contemporary_palette.png`. `tools/install_content.py` has no contemporary
   entry. I did not touch it because it is not in my file list.
2. In the LOCAL place (`place/HatchACity_local.rbxlx`, PlaceId 0), put `studio/ImportContemporary.luau` and
   `studio/ContemporaryManifest.luau` as ModuleScripts in `ServerStorage.HAC_Recipes`. Then run this in the command bar
   (Edit mode):
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportContemporary.Source)()(require(R.ContemporaryManifest))`
3. It replaces `ReplicatedStorage.HAC.Assets.Buildings/<id>` for the 10 ids, in exactly the ImportSeaside shape:
   - Root and CollisionBox.
   - Base / stage1_lights / stage2_extras / stage3_resident child Models, each holding one `Mesh` part.
   - `Theme = "contemporary"`, `Placeholder = false`.
   - Neon for the emissive `lit_amber` parts.

## 3. Look (and how it differs from the retired `modern` md_* set)

- **Glass dominates.** Glass has two tones: light `glass_sky` #9CCBE4, plus deep `glass_teal` #3E8CA4 for full-height
  reflection stripes and the band under each slab. Mullions and trim lines are dark bronze #5A4A3E.
- **White concrete is the brightest value** (#F7F6F2). It is used for slabs, cores, blades and parapets. Every slab has
  a bronze shadow line and a timber soffit underneath.
- **Warm light is a new emissive column `lit_amber` #E8892F.** It is deeper than the suburban `lit` #FFC85E, so it
  renders amber, not yellow. It sits on chosen bays only: lobbies and shop floors fully lit, then one or two rooms per
  floor. The target was 15-20 % of the glass bays, grouped. It is set by hand per building and was not measured.
- **Green roofs, pools and pergolas are the luxury colour blocks.** These include roof pools on Terrace Tower and
  Infinity Residence, the pool under Cantilever Villa, and sky gardens on the Mythic.
- **Flat roofs only.** Volumes are white boxes, cantilevers and blades.
- **How `modern` differs:** that set is chunky and toy-like, with warm saturated walls (teal / peach / coral), gables
  and a striped awning. The contemporary set has no wall colours and no pitched roofs.

## 4. The buildings (front = Blender +Y = Roblox -Z, footprint 7.2 x 7.2, origin bottom centre)

| id | name | family | rarity | tris / budget | height / cap (band) | read |
|---|---|---|---|---|---|---|
| ct_glass_bungalow | Glass Bungalow | Home | Common | 816 / 1,300 | 5.45 / 8 (5-8) | single-storey glass living room + white bedroom block under one wide white roof slab, clerestory, blade wall, timber deck |
| ct_cube_house | Cube House | Home | Common | 728 / 1,300 | 7.45 / 8 (5-8) | two offset white cubes, the upper one cantilevered with a timber soffit, big bronze-framed windows, roof deck + parasol |
| ct_courtyard_home | Courtyard Home | Home | Common | 922 / 1,300 | 5.52 / 8 (5-8) | U-plan around a paved courtyard: white back wing (green roof, pergola), timber wing, glass wing, water channel, courtyard tree |
| ct_cantilever_villa | Cantilever Villa | Home | Rare | 1,032 / 1,600 | 8.75 / 11 (8.5-10) | white upper box cantilevered over a pool, glass + timber ground floor, white blade wall, roof pavilion, roof deck |
| ct_skyline_duplex | Skyline Duplex | Home | Rare | 1,234 / 1,600 | 9.85 / 11 (8.5-10) | two white-framed glass townhouses (3 + 2 floors, staggered), glass-rail balconies, roof garden / pergola deck |
| ct_garden_pavilion | Garden Pavilion | Green | Rare | 1,114 / 1,600 | 9.02 / 11 (8.5-10) | white green-roofed canopy ring on steel columns, big tree rising through the void, glass cafe pod, pool, landmark blade, bollards |
| ct_terrace_tower | Terrace Tower | Home | Legendary | 1,954 / 2,400 | 14.38 / 15 (12-14.5) | double-height lobby, terraces cascading front-right with varied planting, tall white blade wall, concrete core with amber crown, roof pool |
| ct_infinity_residence | Infinity Residence | Home | Legendary | 1,434 / 2,400 | 12.95 / 15 (12-14.5) | stacked shifted white boxes; infinity pool on a cantilever spilling over its right edge; glass top pavilion + sky lounge |
| ct_atrium_lofts | Atrium Gallery Lofts | Shop | Legendary | 1,750 / 2,400 | 14.00 / 15 (12-14.5) | lit shop floor under a white canopy, white loft block with big bronze-framed windows, glass atrium rising to a lantern over the roof |
| ct_skygarden_tower | Skygarden Tower | Green | Mythic | 2,208 / 3,200 | 18.45 / 19 (17-18.5) | slender glass tower in three setbacks on a green podium, two warm-lit sky-garden notches with trees, white spine fin, white crown fins + amber lantern + mast |

- Every building has 4 parts (Base, stage1_lights, stage2_extras, stage3_resident) and no Anim parts.
- The Mythic carries `signature = "contemporary_mythic"` (catalog). Its focal point is the bounding-box top (crown + mast).
- Commons are low flat-roof houses (5.45-7.45). Each tier is taller and denser than the one below. The Mythic is the
  only slender tower and the only building with a crown.

## 5. Renders (`evidence/2026-11-12/freebuild/`)

| File | What |
|---|---|
| `art_contemporary_lineup_final.png` (+ `_grey`, `_silhouette`, `_0stars`, `_800`) | the final 10, Common to Mythic left to right, with the real exported `sb_foursquare` at the far left for scale |
| `art_contemporary_plotview.png` (+ `_800`) | the 10 + sb_foursquare on 8-stud cells from a game-like perspective (~66 studs, 3/4) |
| `art_contemporary_close_a.png`, `_close_b.png` | perspective close-ups (Commons + Cantilever Villa / Skyline Duplex; Garden Pavilion to Mythic) |
| `art_contemporary_phase1*.png` | phase 1 (Terrace Tower alone, next to sb_foursquare, game view, 0 stars) |
| `art_contemporary_v0*`, `_v1*` | phase 1 iterations |
| `art_contemporary_p2v1*` (+ `_close`) | phase 2 first pass, before the self-review fixes |

## 6. Self-review and iterations

- **Phase 1 (v0 to v1 to phase1).**
  - Fixed the scale reference lying on its side: the OBJ importer's rotation is now baked in.
  - Cut the lit coverage.
  - Raised the core.
  - Turned the core's "hut window" into a crown band.
- **Lead corrections, applied to the whole set.**
  - Two glass tones and bronze mullions on all faces, including the backs.
  - New `lit_amber` on grouped bays only.
  - Terrace Tower now has a white blade wall, a double-height lobby, varied terrace dressing (trees, cone trees,
    shrubs, loungers, parasol, bench) and a roof pool.
  - White concrete is now the brightest value.
- **Phase 2 pass 1 (p2v1) to final.**
  - Lights first used the kit's `lit_warm` (#FFAA4A). It still rendered pale yellow, so I appended `lit_amber` #E8892F.
  - Terrace Tower: the full-height bronze reveal read as a dark slab, so I cut it to a thin line. The core cap is now
    steel instead of a dark bronze lid.
  - Skygarden Tower: the bronze strip covering the spine's face hid the white, so I thinned it. I added white crown
    fins, a bigger amber lantern, and more planters and trees in both sky gardens so the Mythic reads at distance.
  - Skyline Duplex was 10.05, above the 10.0 band top, so I lowered its roof tree (now 9.85).
  - Courtyard Home: moved the resident out of the water channel.
- **The converter's own self-check caught one fault.** Courtyard Home's light object was made only of open-backed
  panels, which gave a negative signed volume. All lit panels are now closed boxes.
- **Catalog follow-up.** Worker 09 renamed `ct_infinity_residence` to "Infinity Residence" during this pass. The
  generator follows the catalog. `--check` now asserts family, rarity and signature, and only prints a NOTE if a display
  name drifts.

## 7. Weakest pieces

- **Cube House (7.45)** is the tallest Common and close to "mini tower" at 3/4. It still reads as a two-storey house,
  but a lower upper cube would separate it more from the Rares.
- **Infinity Residence** is the plainest Legendary at 1,434 / 2,400. The spill sheet on the infinity edge is subtle at
  game distance. The pool block on top does read.
- **Atrium Gallery Lofts** has more lit bays than the target (shop floor + atrium + 2 lofts). It reads as a shop, but
  it is the most orange building.
- **Backs and left faces** carry mullions and a few panes but little else. A rotated building shows plainer sides.
- **Trees** are the same three low-poly types everywhere (round, cone, column).

## 8. Unverified

- Nothing was opened in Studio. `ImportContemporary.luau` has not been run.
- The Neon look of `lit_amber` #E8892F in Roblox has not been seen. Neon brightens colours, and in Studio it may read
  more orange than in the EEVEE renders.
- The copy step into `<Studio content>/HAC/contemporary_v1/` has not been done, and `tools/install_content.py` has no
  contemporary entry.
- How the generic / themed `contemporary_mythic` signature effect looks on the Mythic (worker 21) has not been checked.
- The 15-20 % lit share is a design target set per building, not a measured number.
