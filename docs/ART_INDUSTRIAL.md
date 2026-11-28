# Industrial art v1 (10 in_* buildings, shop egg #8)

The generator is `art/blender/hac_industrial_v1.py` (plus `hac_industrial_v1.blend`). It ran in background Blender 5.2 only.
The pipeline is the Seaside set's. The shared kit `art/blender/hac_suburban_kit.py` is imported READ-ONLY and only
re-pointed at runtime; it is never edited. Nothing was opened in Studio.

Style comes from `docs/reference/freebuild/theme_8_industrial.webp` (style only, no real building): red brick, arched
corbel tables, black steel window grids, and a glass box set onto old brick. The mood is converted lofts and maker
spaces. Steam is soft and white, never dark smoke.

Material balance follows the lead's Phase 1 review:
- **Main materials:** red brick, black steel and raw concrete carry every building.
- **Accents:** mustard and teal appear only as small accents (a door, a pipe, a valve wheel, a cap, the crane cab).
- **Lights:** every `stage1_lights` object is recoloured to the kit's deeper amber `lit_warm`, one emissive colour per
  object.

## 1. Files

| File | What |
|---|---|
| `art/blender/hac_industrial_v1.py` / `.blend` | generator. Modes: `stats`, `lineup [tag]`, `close [ids]`, `all`. Plain Python: `--check` |
| `art/export/industrial_v1/rbxmesh/*.mesh` | 40 meshes, Roblox .mesh v2.00, 36-byte vertices with UVs (4 per building) |
| `art/export/industrial_v1/hac_industrial_palette.png` | 512 x 512 palette, 8-px columns. Suburban columns 0-38 are unchanged; 15 industrial columns are 39-53 |
| `art/export/industrial_v1/manifest.json` | format `hac-industrial-v1/1`, same per-object schema as the Seaside / Suburban manifests |
| `art/export/industrial_v1/{obj,fbx}/`, `industrial_build.json` | OBJ/FBX per building (Roblox axes) plus the kit build json |
| `studio/IndustrialManifest.luau` | generated: `return [==[<manifest json>]==]` |
| `studio/ImportIndustrial.luau` | import recipe (asserts `game.PlaceId == 0`) |
| `evidence/2026-11-12/freebuild/art_industrial_*.png` | see section 6 |

To rebuild everything:

`"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_industrial_v1.py -- all`

This builds, checks the envelope and bands, exports, converts, self-checks every mesh, writes the manifest and the
Luau, saves the .blend and renders. To re-check only: `python art/blender/hac_industrial_v1.py --check`.

## 2. Copy step and import (lead, LOCAL file only)

1. Copy the files into ONE flat folder, `<Studio content>/HAC/industrial_v1/`:
   - `art/export/industrial_v1/rbxmesh/*.mesh` (40 files)
   - `art/export/industrial_v1/hac_industrial_palette.png`

   A Studio update deletes this folder. Copy it again afterwards, the same way as the other local art (FREEBUILD_PASS
   section 0).
2. Open `place/HatchACity_local.rbxlx` (PlaceId 0).
3. Put `studio/ImportIndustrial.luau` and `studio/IndustrialManifest.luau` as ModuleScripts in
   `ServerStorage.HAC_Recipes`.
4. In the command bar (Edit mode), run:
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportIndustrial.Source)()(require(R.IndustrialManifest))`
5. The recipe replaces `ReplicatedStorage.HAC.Assets.Buildings/<id>` for the 10 ids, in exactly the
   ImportSuburban / ImportSeaside shape:
   - Root and CollisionBox.
   - Base, stage1_lights, stage2_extras and stage3_resident child Models, each with one `Mesh` part.
   - Attributes: `Theme = "industrial"`, Rarity, Family, Signature, `Placeholder = false`.
6. It refuses to run if `game.PlaceId ~= 0` or if `Assets.Buildings` is missing.

## 3. The buildings (front = Blender +Y = Roblox -Z, footprint <= 7.4, origin bottom centre)

Names, families and signatures are worker 09's, read from `src/shared/Buildings.luau` and copied into the
generator's `BUILDINGS` by hand. The check asserts that the manifest matches `BUILDINGS`; nothing reads the Luau
catalog automatically.

| id | rarity | family | tris / budget | height / max (band) | read |
|---|---|---|---|---|---|
| in_brick_workshop | Common | Shop | 1,070 / 1,300 | 7.49 / 8 (5-8) | gabled brick shop, stepped parapet gable with light coping, 5 corbel arches, big steel shop window, teal door under a black canopy, square chimney with puff |
| in_loading_dock | Common | Green | 1,124 / 1,300 | 6.93 / 8 (5-8) | brick warehouse with a corbel row, concrete dock with bumpers, one roll-up door open (amber glow), black canopy with festoon bulbs, raised beds, teal crate planter, tree |
| in_sawtooth_factory | Rare | Home | 1,474 / 1,600 | 9.89 / 11 (8.5-10) | brick hall, three-tooth sawtooth roof (brick triangle ends, gridded sky glass, one warm tooth), 6 corbel arches, arched lofts, round chimney |
| in_water_tower_lofts | Rare | Home | 1,214 / 1,600 | 9.88 / 11 (8.5-10) | brick loft block with a corbel row, timber water tower on black steel legs, glass and black-steel stair box |
| in_boiler_house | Rare | Home | 1,166 / 1,600 | 9.86 / 11 (8.5-10) | arched brick boiler house, warm roof monitor, round banded chimney on a concrete plinth, grey boiler with mustard pipe and valve wheel |
| in_gasworks_studio | Legendary | Home | 2,388 / 2,400 | 13.61 / 15 (12-14.5) | taller brick gasholder drum with 12 big corbel arches, 6 arched windows (2 at the back), glass drum with black grid and 8 of 24 bays warm, 6-column black frame with braced top tier and mustard caps, brick entrance with stepped corbel gable |
| in_concrete_library | Legendary | Shop | 1,396 / 2,400 | 13.95 / 15 (12-14.5) | brutalist inverted ziggurat (3 cantilevered levels) on V-shaped raking piloti, finned warm window band with a hanging planter trough, deep-set windows, big lit oculus, slab tower with a warm slot, round stair drum, roof garden and tree |
| in_smokestack_foundry | Mythic | Shop | 2,080 / 3,200 | 18.34 / 19 (17-18.5) | brick foundry with corbel rows on three sides, two big warm arched foundry doors, glass box with black grid on the roof, twin round brick chimneys with soft steam |
| in_crane_yard | Mythic | Green | 1,440 / 3,200 | 17.50 / 19 (17-18.5) | brick depot, park with trees, beds, benches and lamps, tall trussed black gantry crane, lattice girder, mustard cab and trolley, beacon, hanging garden basket on the hook |
| in_monolith_powerhouse | Celestial | Home | 2,786 / 4,200 | 23.73 / 27 (21-26) | 10-stud brick hall on a concrete podium, three giant warm arched windows, concrete portal, corbel rows on all sides, slim concrete pylons carrying four 22-stud round brick chimneys with soft steam, two-tier glowing glass crown with black grid and a lit finial |

Every building has 4 parts and no Anim parts. Tier heights rise clearly: Commons about 7, Rares about 9.9,
Legendaries about 13.8, Mythics 17.5-18.3, Celestial 23.7. The bands are those in FREEBUILD_PASS section 4.

## 4. Signatures

`in_smokestack_foundry` and `in_crane_yard` use `industrial_mythic`; `in_monolith_powerhouse` uses
`industrial_celestial`. Worker 21 implements these as one parametric themed effect on the whole model.

FREEBUILD_PASS section 4 says no Anim parts. The converter asserts that none exist, and each manifest entry carries a
`signatureNote`. Their focal tops are:
- **Monolith:** the crown finial between the chimney tops.
- **Foundry:** the chimney puffs.
- **Crane:** the beacon.

## 5. Kit re-pointing (runtime only, kit file untouched)

- `K.PALETTE` = the first 39 kit colours plus `brick_red, brick_deep, brick_light, steel_black, steel_grey, mustard,
  teal, teal_dark, concrete_raw, concrete_dark, glass_sky, steam, copper, plaza, brick_shadow`.
- `PIDX` and `EMISSIVE` are recomputed.
- `PALETTE_FILE`, `PALETTE_PATH`, `EXPORT_ROOT` and `MESH_PREFIX` (`rbxasset://HAC/industrial_v1/`) are set.
- `HEIGHT_LIMIT` and `BUDGET` gain Celestial 27 / 4,200.
- The manifest `format` and `theme` are rewritten after `K.convert_set`.

Re-read validation runs at the end of mode `all` and again in plain Python `--check`. Both passed (40 meshes). It
re-reads every .mesh and checks:
- face count and 36-byte vertices
- positive signed volume (outward winding)
- UV columns equal to the listed colours
- budget, 4 parts, footprint, height limit AND height band
- names, families and signatures equal the generator's `BUILDINGS` list
- stage1_lights is `lit_warm` only
- no stray .mesh files
- the Luau copy equals the JSON

## 6. Iteration log (renders looked at)

**Phase 1** (`art_industrial_phase1*.png`, superseded): gasworks only.
- Teal frame with mustard rings, 8 columns, flat pale-yellow glass bays.
- The lead's review asked for:
  - black steel structure, with mustard and teal as small accents only
  - more brick mass and readable arches
  - sky glass with grouped amber bays
  - 6 columns
  - `PlaceId == 0` recipes

**v1** (`art_industrial_v1*.png`, `art_industrial_v1_close_*.png`): all ten, with every Phase 1 correction applied.
Looking at it I found:
- The gasworks was 12 triangles over budget.
- The library read as a plain grey box.
- The Monolith's fat 12-stud concrete pylons hid the brick hall: it read as a grey tower.

**Final** (`art_industrial_lineup_final*.png`, `art_industrial_close_a/b.png`):
- The gasworks back windows have one bar each (2,388 tris).
- The library's ground hall shrank behind raking V piloti, so the cantilevers read. It also got six cascading
  hanging-planter blobs.
- The Monolith pylons are slim (1.0 wide, to 8.2) and the chimneys start lower and longer, so the brick hall dominates.

Final renders:
- line-up (with `sb_foursquare` for scale at the right): `art_industrial_lineup_final.png`, `_grey`, `_silhouette`,
  `_0stars`, `_800`
- game-camera 5 x 2 plot view: `art_industrial_lineup_final_plotview.png`
- close-ups: `art_industrial_close_a.png`, `art_industrial_close_b.png`

## 7. Weakest pieces

- **Amber lights:** in the renders `lit_warm` still reads fairly yellow, because EEVEE emission brightens it. In Studio
  Neon will be bright as well. If the lead wants a deeper glow, a new darker emissive colour can be appended.
- **Concrete Library:** the only mostly-grey building in a red set. It is deliberate (brutalist), but it stands apart
  in the plot view. Its side and back are plainer than its front.
- **Corbel arches:** they are dark flat shapes, not true recesses. They read at line-up size but flatten at the far
  game camera.
- **Thin parts:** crane cables (0.04), canopy tie rods and the crown's mustard needle may shimmer or vanish at
  distance.
- **Brick Workshop and Loading Dock:** busy small dressing (crates, vise, watering can) that is invisible at game
  distance.

## 8. Unverified (nothing has been seen in Studio)

- The import recipe was not run.
- Never seen in Studio: meshes, the palette texture, Neon lights, CollisionBox, star-stage visibility.
- Axis and winding conventions are the kit's (verified for earlier sets, not re-verified here).
- How the `industrial_mythic` / `industrial_celestial` effects look on these models (worker 21).
- The HatchSequence miniature / preview at 23.7 studs.
- The `in_` rows in `src/shared/Buildings.luau` were read, not changed. Nothing in code reads the art heights except
  `maxHeight`, which they satisfy.
