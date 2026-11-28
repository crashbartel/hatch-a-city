# Storybook Village art v1 (8 st_* buildings, Blender, local meshes)

Author: art worker (claude-opus-5-5), 2026-11-12. Background Blender 5.2 only. No Studio, no uploads.
Replaces the stand-ins from `studio/BuildPlaceholders.luau`. It uses the same pipeline as the Suburban set, unchanged.

## Files (all new)

| File | Role |
|---|---|
| `art/blender/hac_storybook_v1.py` (+ `.blend`) | Generator. Imports `hac_suburban_kit.py` read-only. |
| `art/export/storybook_v1/rbxmesh/*.mesh` | 32 meshes (8 x Base / stage1_lights / stage2_extras / stage3_resident). Format v2.00, 36-byte vertices, UVs. |
| `art/export/storybook_v1/hac_storybook_palette.png` | 512 x 512 palette. Columns 0-38 are the Suburban palette unchanged; columns 39-61 are the storybook colours. |
| `art/export/storybook_v1/manifest.json` | Format `hac-storybook-v1/1`, same schema as the Suburban manifest. |
| `art/export/storybook_v1/{obj,fbx}/`, `storybook_build.json` | Intermediate files, as in the Suburban export. |
| `studio/ImportStorybook.luau`, `studio/StorybookManifest.luau` | Import recipe and the generated manifest module. |
| `evidence/2026-11-12/suburban/art_storybook_*.png` | Renders. Final files have no suffix; `_v1` / `_v2` are the iterations. |

The kit is never written. At import time, the generator appends its colours to the kit's palette in memory. It also points the kit's
`MESH_PREFIX` / `PALETTE_FILE` at storybook and adds `BUDGET.Celestial = 4200`.

## Rebuild

```
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_storybook_v1.py -- all
python art/blender/hac_storybook_v1.py --check      # plain Python: re-read every .mesh (faces, 36-byte verts, winding, UV columns, budgets)
```

Other modes: `stats` prints the table only. `lineup <tag>` builds and renders without exporting.

## Copy step (lead) and import

1. Copy `art/export/storybook_v1/rbxmesh/*.mesh` (32 files) and `art/export/storybook_v1/hac_storybook_palette.png` into
   `<Studio content>/HAC/storybook_v1/`. Use one flat folder.
2. Put `studio/ImportStorybook.luau` and `studio/StorybookManifest.luau` as ModuleScripts in `ServerStorage.HAC_Recipes`. Then run:
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportStorybook.Source)()(require(R.StorybookManifest))`

The recipe asserts placeId 78764142489156 and refuses to run if `ReplicatedStorage.HAC.Assets.Buildings` is missing. It
rebuilds only `Buildings/<st_id>`, in exactly the ImportSuburban shape:

- Root and CollisionBox.
- The child Models Base, stage1_lights, stage2_extras and stage3_resident.
- Attributes `Theme = "storybook"`, Rarity, Family, Signature, `Placeholder = false`, LocalOnlyMeshes, ArtSource, Tris and Parts.

Because `Placeholder` is now false, a later BuildPlaceholders run keeps this art.

**Catalog follow-up (not my file):** `src/shared/Buildings.luau` still sets the theme default `storybook = "placeholder"`, and
CatalogSpec expects it. Flip both to `"blender"` once the art is verified in Studio.

## Generic signatures (important)

Cuckoo Clock and Hedge Maze use `mythic`; Beanstalk and Starlight Library use `celestial`. In `Signature.entryFor`, the generic
entry has no tracks. The player plays the whole-model rise only when `#anim == 0`. If a model has Anim parts but no
tracks, those parts would stay at rest, so no motion would play. These buildings therefore have **no `_anim_` objects and no
`signature_motion.json`** (the generator asserts this). Their crown piece is built in two layers:

- a gold gem or star in Base, which reads at 0 stars;
- a slightly larger lit shell of the same shape in stage1_lights, which glows at 1 star or more.

## The set (heights in studs; the band is what this set aims for inside the catalog envelope)

| id | rarity | tris / budget | height | band / catalog max | footprint | look |
|---|---|---|---|---|---|---|
| st_toadstool_cottage | Rare | 1586 / 1600 | 9.37 | 8.5-10 / 11 | 7.2 x 7.2 | Cream stem, red spotted cap with an attic window, round door under a plum porch gable, chimney |
| st_teapot_tearoom | Rare | 1496 / 1600 | 8.91 | 8.5-10 / 11 | 7.2 x 7.2 | Blue teapot with pink dots, gold band, lid with a gold knob, spout turned to the front-right, handle, striped awning, cafe parasols |
| st_boot_house | Legendary | 2294 / 2400 | 13.57 | 12-14.5 / 15 | 7.23 x 7.2 | Boot in profile (toe to +X), red laces on the instep, gold buttons, toe portholes, door porch on the toe, plum gable, chimney |
| st_wishing_well | Legendary | 2134 / 2400 | 13.29 | 12-14.5 / 15 | 7.2 x 7.21 | Roofed stone well with crank, bucket and sparkles in the water; thick flowered hedge arch with a hanging wishing star and lanterns |
| st_cuckoo_clock_shop | Mythic | 3064 / 3200 | 17.65 | 17-18 / 19 | 7.2 x 7.28 | Carved wood case, steep plum roof, leaf bargeboard, clock with a lit ring, cuckoo door and bird, balcony, pine-cone weights, gem |
| st_hedge_maze | Mythic | 2218 / 3200 | 17.14 | 17-18 / 19 | 7.2 x 7.2 | Three hedge rings with an entrance arch, five-ball topiary tower on a stone plinth, gold cup and tall gem |
| st_beanstalk_house | Celestial | 3690 / 4200 | 25.85 | 21-26 / 27 | 7.2 x 7.2 | Twin twisting stalks from a mound, leaves, lanterns and fireflies, cloud with a red-roofed cottage, star |
| st_starlight_library | Celestial | 3548 / 4200 | 21.18 | 21-26 / 27 | 7.2 x 7.2 | Eight stacked tilted books with pages showing and lit windows, domed reading room, lit cupola, gold spire and star, rolling ladder |

- Every building has 4 parts. All are inside the 7.4 envelope, with nothing below ground. Front (door) is Blender +Y, which is Roblox -Z.
- Triangle counts are in the Suburban range: Suburban Rares are 1550-1600, Legendaries 2300-2386 and the Mythic is 3160.
- The Celestials are within the range of the other themes (2780-3936 tris, 19-26 studs tall).

## Iteration (renders looked at)

- **v1:** footprint and budget fixes. These cover the teapot (2574 tris, handle and stones out of the cell), the toadstool, the cuckoo
  (its back window was put on the wrong wall plane) and the boot (roof overhang).
- **v2:**
  - Boot: the toe pointed at the camera, so the silhouette read as a house with a ramp. The boot now stands in profile.
  - Wishing well: the arch was a thin, empty "n". It now has thicker pillars, a back hedge wall, topiary balls and a hanging
    wishing star.
  - Teapot: it was under its band and its spout was hidden. It is now taller, and the spout and handle are turned to the front
    diagonal.

## Weakest pieces / known compromises

- The boot reads as a boot from the front and the front-right. Seen from the front-left diagonal (and the rotations that show that
  side), the shaft hides the toe, and it looks like a tall brown tower with laces.
- The wishing well is still mostly an arch with open sky inside. The well itself is small at plot distance.
- The Starlight Library sits at the bottom of the Celestial band (21.2), and its upper half is a thin gold spire.
- The hedge maze's rings are low (0.95). At the game camera they may read as a green square.
- Spots, dots and flowers sit on faceted surfaces, so a few float or sink slightly in close-up.

## Unverified

- Nothing has been seen in Studio. Not checked there: the mesh import, palette sampling, Neon versus texture, CastShadow, how the
  stars and gem shells look as Neon, and scale against an avatar.
- `ImportStorybook.luau` has not been run (no Luau runner here). It is a line-for-line copy of the ImportSuburban pattern.
- The generic signature rise on these models, World.applyStars hiding the crown shells at 0 stars, and the hatch miniature
  height cap for the 25.9-stud beanstalk have not been run.
- The mesh checks were done offline in two places: the kit converter's self-checks, and a separate plain-Python re-read of all
  32 files (face counts, 36-byte vertices, positive volume, UV columns, budgets).
