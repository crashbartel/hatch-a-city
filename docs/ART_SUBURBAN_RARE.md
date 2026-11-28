# Classic Suburban Rares v1 (worker 6)

The four Rare `sb_*` buildings of the Classic Suburban egg. They were made procedurally in Blender 5.2 (background,
`--factory-startup`) on top of the SHARED kit and palette `art/blender/hac_suburban_kit.py` (worker 5, kit 1.1), which
this generator imports read-only. Contract: `docs/SUBURBAN_PASS.md` section 2. Modelling briefs:
`docs/RESEARCH_REWARDS_CRAFTSMAN.md` section 1. Art direction: `docs/reference/suburban_ref_craftsman.png` (layered
pitched roofs, deep porch, tapered columns on stone/brick piers, shingle and stone accents, warm windows, welcoming yard).

Shared rules: 1 unit = 1 stud. Everything is authored in DESIGN studs for a 7.4 footprint, and the kit scales it by
`K.FOOT / 7.4`, so a rescale is one number in the kit. Origin is bottom centre and the FRONT faces Blender +Y (Roblox
-Z). Each building is one lot (lawn plate 7.2 x 7.2, top 0.2) holding Base, stage1_lights, stage2_extras and
stage3_resident. There are no anim parts and no signature.

## Renders (`evidence/2026-11-12/suburban/`)

| File | What |
|---|---|
| `art_rare_lineup.png` + `_grey.png` | Phase 1 line-up: high three-quarter, Modern line-up camera, labels |
| `art_rare_lineup_lightsoff.png`, `art_rare_lineup_front.png` | Phase 1 with stage1 hidden (0-star look), and straight-on fronts at 40 degrees |
| `art_rare_lineup_final.png` + `_grey.png` | Final line-up (all stages) |
| `art_rare_lineup_final_lightsoff.png` | Final, lights off (Base + extras + resident) |
| `art_rare_lineup_final_front.png` | Final, fronts toward the camera (World turns the model to face the porch) |
| `art_rare_lineup_final_dusk.png` | Final at dusk, to check that the warm windows read |

The phase 1 and final images are identical. Phase 1 went through two iterations before export: the first build was
300-730 tris over budget per building, and in the stone cottage the main roof's right rake poked through the steep
wing roof as a white "A".

## Per building

Sizes are Roblox X x H x Z in studs, read back from the `.mesh` files.

| id | Name | Tris / 1,600 | Base / lights / extras / resident | Mesh parts | Size (X x H x Z) |
|---|---|---|---|---|---|
| `sb_foursquare` | Craftsman Foursquare | **1,600** | 1,058 / 156 / 234 / 152 | 4 | 7.20 x 9.57 x 7.24 |
| `sb_stone_cottage` | Stone Chimney Cottage | 1,566 | 802 / 112 / 500 / 152 | 4 | 7.20 x 8.72 x 7.20 |
| `sb_garden_colonial` | Garden Colonial | 1,556 | 1,008 / 140 / 256 / 152 | 4 | 7.20 x 8.69 x 7.22 |
| `sb_dormer_house` | Blue Dormer House | 1,550 | 1,018 / 144 / 236 / 152 | 4 | 7.26 x 8.19 x 7.23 |

All four are taller than the Common cap (8). Together with the silhouette features below, that is the step up from the
Commons. Extra parts are free (4 of 10 used).

### sb_foursquare: Craftsman Foursquare
- **Silhouette:** a tall cube with a low charcoal pyramid hat, deep 0.62 eaves, one centred hipped dormer (the "eye")
  and a tall brick chimney on the right. It is the only pyramid roof in the set.
- **Body:** brick plinth, cream lower storey, honey-shingle upper storey, white belt and frieze board.
- **Porch:** full width, 1.7 deep, on a brick skirt. Three red-brick piers carry tapered white columns. A charcoal shed
  roof, broad two-step stairs and a teal glazed door with a porch lantern. Downstairs there is the door plus one pair of
  windows; upstairs two windows.
- **Extras:** path, flower bed, shrub, small maple (front-left).
- **Resident:** waving on the porch.
- **Deviations:** the brief asks for about h 10; it is 9.57 to the chimney pot. It sits exactly at the budget (1,600),
  so there is no headroom left.

### sb_stone_cottage: Stone Chimney Cottage
- **Silhouette:** a storybook cross-gable with a very steep (about 72 degrees) front gable whose eaves drop to 1.8,
  leaning against ONE fat fieldstone chimney on the front face. The chimney has a wide base, sloped shoulders, a second
  setback and a tall stack to 8.72 with a pot. Lighter fieldstones sit proud of its face.
- **Front gable:** fieldstone below with a darker lintel course. Above it is cream with painted-look half-timber (tie
  beam + 2 studs), an octagonal attic window and a tiny peak window. It has a round-arched plank door with strap
  hinges, a lit light, a lantern and a stone step.
- **Main wing:** sage stucco on a stone plinth, a steep slate-dark roof, a cross window with a window box.
- **Extras:** a two-stone curved flagstone path, a white picket fence with a gate gap, a round tree, a flower bed and
  window boxes.
- **Resident:** waving at the door.
- **Fix during iteration:** the main roof now stops inside the wing roof. A full-length main roof showed its rake trim
  through the wing slope.

### sb_garden_colonial: Garden Colonial
- **Silhouette:** a strictly symmetrical warm-grey two-storey box under a slate side gable with twin brick end
  chimneys. A white glass sunroom breaks the box sideways (flat roof, white rail, 3 posts).
- **Front:** a centre portico with a white pediment on two round columns and a red door under a lit fanlight, flanked
  by two lanterns. There are 2 shuttered windows below and 3 above (navy shutters).
- **Yard:** clipped box hedges either side of the walk are in **Base**, because they are part of its identity and
  should show at 0 stars. Two topiary cones at the walk, flower beds and a small round tree are in extras.
- **Resident:** waving on the portico.

### sb_dormer_house: Blue Dormer House
- **Silhouette:** like the photo. One big charcoal side-gable roof sweeps from the 7.05 ridge down to a 2.55 eave over
  a full-width integral porch. A long shed dormer covers about 70% of the front and has three lit windows.
- **Porch:** a fieldstone knee wall with a step gap and dark cap course, 4 stone piers with stubby white tapered
  columns, a white beam, a red door, a lantern, a picture window with side lights and one small window.
- **Ends:** a three-sided bay window on the right gable end, visible in the three-quarter view. A stone chimney with
  shoulders on the left gable end, and an attic window.
- **Extras:** stepping stones, a hydrangea bed, a small tree front-left.
- **Resident:** waving on the porch.

## Objects, palette, files

- **Objects:** `<id>_Base`, `<id>_stage1_lights` (emissive `lit` only: window panes, door lights, fanlight, lanterns;
  asserted single-colour), `<id>_stage2_extras`, `<id>_stage3_resident`. Every pivot is (0, 0, 0): the vertices are
  in building space.
- **Palette:** the shared `art/export/suburban_v1/hac_suburban_palette.png` (512 x 512, 64 columns x 8 px). This file
  READS it and never writes it. UVs sit at the column centres, and the converter asserts every face's column.
- **Mesh ids:** `rbxasset://HAC/suburban_v1/<object>.mesh` (flat names, unique per object).

| Path | What |
|---|---|
| `art/blender/hac_suburban_rare_v1.py` | generator (no randomness): builds, exports, converts and self-checks, renders, saves |
| `art/blender/hac_suburban_rare_v1.blend` | scene `hac_suburban_rare`, one collection per building |
| `art/export/suburban_v1/rare/obj/<id>.obj/.mtl`, `fbx/<id>.fbx` | -Z forward, Y up, studs |
| `art/export/suburban_v1/rare/rbxmesh/*.mesh` | 16 meshes, v2.00, 36-byte vertices with UVs |
| `art/export/suburban_v1/rare/suburban_rare_build.json` | generator to converter hand-off |
| `art/export/suburban_v1/rare/manifest_rare.json` | Modern manifest schema (`format hac-suburban-v1/1`, `part "rare"`), produced by `K.convert_set` |

Self-checks run on every build through `K.building_stats` and `K.convert_set`:
- tris per building and per object; parts <= 10
- footprint <= FOOT; height <= 11 x scale; nothing below ground
- vertex size 36; face counts re-read from each `.mesh`
- positive signed volume (outward winding) per mesh
- the UV columns used equal the object's colours
- stage1 is emissive-only

`python art/blender/hac_suburban_rare_v1.py --check` repeats the checks in plain Python (`K.check_manifest`). Last run:
16 meshes OK.

## Kit requests (local helpers in the generator, marked "REQUEST FOR KIT")

1. `prism_y(b, prof, y0, y1, mat)`: an (x, z) profile extruded along Y. The kit only has `prism_x`.
2. `sweep_roof(...)`: an asymmetric side gable whose front slope runs much farther down (an integral porch roof),
   with trim on the rakes and fascias. Worker 7's wraparound may want it.
3. `arched_door(...)`: a round-arched Tudor plank door with a stone surround, hinges and a lit light (Stonegate
   would reuse it).
4. `flower_box(...)`: a window box under a sill.
5. `flat_shutters(...)`: budget shutters, one board each. The kit `shutters` costs 2 boxes per side, which mattered
   at 5 shuttered windows.
6. `topiary_cone(...)`: a clipped cone, optionally in a pot.
7. `half_timber(...)`: tie beam + studs clipped under a gable's rake.
8. Budget note for the kit doc: a kit `window` with defaults costs 72 tris (+12 lit), and `window_group` n=2 costs
   108. Rares hit 1,600 quickly with about 10 windows. A cheaper "dh_lite" style (frame + glass + rail, 36) would help
   everyone.

No colours were missing: everything uses the shared palette.

## Regenerate

```
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_suburban_rare_v1.py -- all
python art/blender/hac_suburban_rare_v1.py --check
```

`-- lineup` builds and renders only, without exporting. A kit change, for example to FOOT or the palette, needs a
re-run. The palette PNG must exist first, since worker 5's run writes it.

## What the lead must check in Studio (nothing was loaded in Studio by me)

1. **Texture path:** the palette loads as `rbxasset://HAC/suburban_v1/hac_suburban_palette.png`. Copy all rare
   `.mesh` files plus the palette into the content folder `HAC/suburban_v1/` (flat, like Modern).
2. **Colours:** compare against `art_rare_lineup_final.png`. Watch for 8-px column fringing at distance.
3. **Facing:** fronts are -Z in the asset. The door, porch and portico should face the plot's porch side after World's
   180-degree turn.
4. **Stage names:** these use the contract names (`stage2_extras`). Check that `World.applyStars` toggles that name,
   since Modern noted it looked for `stage2_flowers`.
5. **Neon panes:** lit panes sit 0.03-0.05 in front of the dark glass. Check for z-fighting and wash-out, especially
   the colonial sunroom, which has the largest lit area.
6. **Culling of thin parts:** fence pickets and dormer trim are small. Check them at the game camera.
7. **Grid option B (6-stud cells, 0.75 scale):** the 0.06-0.1 trim pieces become about 0.05. Check that they do not
   shimmer.

## Honest critique

- **Weakest: Blue Dormer House.** From the high front camera, the big sweeping charcoal roof covers about 60% of what
  you see. The porch wall, picture window and door are shadowed under the eave, and the read becomes "big grey roof
  with a strip of windows". That is the brief (and the photo), but it is the least cheerful of the four at a distance
  and the shortest (8.19). With more budget I would add rafter tails along the front eave and a small gabled entry
  bump over the steps to break the roof plane.
- The stone cottage chimney still reads more grey than "fieldstone": stone colour contrast is subtle, and the proud
  stones only show up close.
- The foursquare is exactly at 1,600, so it has no headroom.
- With every stage on, the Colonial's lit sunroom is a large yellow box. It is lovely at dusk but loud at noon.
