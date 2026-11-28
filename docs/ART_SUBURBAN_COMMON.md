# Classic Suburban: the four Commons + the shared kit (worker 5)

Contract: `docs/SUBURBAN_PASS.md` section 2. Modelling briefs: `docs/RESEARCH_REWARDS_CRAFTSMAN.md` section 1, reconciled
(see "Brief reconciliation"). Built HEADLESS with Blender 5.2.2 LTS (`--background --factory-startup`). No Studio, no
uploads, no add-ons.

Files (owned by worker 5):

| File | What |
|---|---|
| `art/blender/hac_suburban_kit.py` | SHARED kit + palette module (kit 1.2), imported read-only by workers 6 and 7 |
| `art/blender/hac_suburban_common_v1.py` (+ `.blend`) | generator for the 4 Commons; scene `hac_suburban_common`, one collection per building |
| `art/export/suburban_v1/hac_suburban_palette.png` | shared palette, 512 x 512, 64 columns x 8 px (39 used) |
| `art/export/suburban_v1/common/rbxmesh/*.mesh` | 16 meshes, v2.00, 36-byte vertices with UVs |
| `art/export/suburban_v1/common/{obj,fbx}/` | rest pose, Roblox axes (-Z forward, Y up), studs |
| `art/export/suburban_v1/common/manifest_common.json` | same schema as `art/export/modern_v1/manifest.json` (+ `part`, `foot`) |
| `art/export/suburban_v1/common/common_v1_build.json`, `common_v1_stats.json` | converter input; per-object tri stats |
| `evidence/2026-11-12/suburban/art_common_lineup*.png` | line-ups (phase 1, final, grey, 0 stars) + close-ups |

## 1. The four Commons

All are family `Home`, rarity Common, 1 x 1 cell, origin at bottom centre, FRONT = Blender +Y (Roblox -Z), on a 7.2 x 7.2
lawn lot with chamfered corners. Every one has a porch or stoop, warm lit windows, a porch lantern, a path, shrubs, and
dressing in stage 2. Size is x / height / z in studs, from the converted meshes.

| id | name | silhouette (the read) | tris (Base / lights / extras / resident) | size | parts |
|---|---|---|---|---|---|
| `sb_porch_bungalow` | Porchlight Bungalow | one broad, low FRONT gable that runs over a deep full-width porch (2.2 deep); 2 tapered white columns on fieldstone piers; shingle gable end with attic window + 2 knee braces; rafter tails under both side eaves; triple window + teal door; sage siding, charcoal roof | **1,226** (868 / 102 / 140 / 116) | 7.20 x 4.95 x 7.20 | 4 |
| `sb_cape_cottage` | Cape Cottage | steep (60 deg) SIDE gable with two gable dormers and a central brick ridge chimney: a triangle with "ears"; centre red door under a pediment hood on brackets, stone stoop; navy shutters; cream siding, slate roof, brick plinth; white picket fence with a gate gap | **1,256** (894 / 82 / 164 / 116) | 7.20 x 6.09 x 7.28 | 4 |
| `sb_maple_ranch` | Maple Ranch | long, low HIP roof bar across the cell + a lower hipped garage wing; big picture window with green shutters; brick wainscot; wooden carriage garage door, concrete driveway; plain-post porch strip; the big round orange maple; warm-grey siding, charcoal roofs | **1,148** (740 / 92 / 200 / 116) | 7.25 x 4.29 x 7.25 | 4 |
| `sb_twin_gable` | Twin Gable Duplex | two mirrored, taller FRONT gables (the "M") with a valley; one shared shed-roof porch on 3 tapered columns on brick piers (middle one on the party line); two doors (red / teal), two step sets, two paths, a dividing hedge, two mailboxes; dusty-blue siding, slate roof, shingle gable ends | **1,278** (830 / 132 / 200 / 116) | 7.20 x 5.70 x 7.20 | 4 |

Objects per building (`docs/THEMES_PASS.md` section 3): `<id>_Base` (house + yard essentials: lot, path, shrubs, tree,
fence), `<id>_stage1_lights` (every lit pane, door light and lantern glass; ONE emissive colour `lit`, flagged
`emissive: true`, `starStage: null`), `<id>_stage2_extras` (flower beds, mailbox, pots), `<id>_stage3_resident` (one
waving resident). No signature, no `Anim` parts.

The Base alone (the 0-star look, `art_common_lineup_0stars.png`) keeps the silhouette, porch, dark glass, trees,
shrubs and fence, so an unstarred Common still looks finished. The lights, flowers and resident add on top.

Heights: 4.29 (ranch) < 4.95 (bungalow) < 5.70 (duplex) < 6.09 (cape). All are well under 8, which leaves headroom for
the Rares (<= 11). Rarity reads by mass: Commons are single or 1.5 storey.

## 2. Brief reconciliation (`RESEARCH_REWARDS_CRAFTSMAN.md` appeared mid-task)

- Bungalow: chimney removed (the brief says drop it). Porch deepened to 2.2 studs, about 30% of the footprint. Added
  2 knee braces under the front gable. Height is 4.95 against the brief's ~5.5, kept low so it stays "the lowest
  gable".
- Cape: the portico's columns were replaced by brackets under a pediment hood ("Capes are plain", stoop not porch).
  Height is 6.09 against ~7.
- Ranch: brick wainscot instead of stone. Shutters added on the picture window. The Craftsman piers and columns were
  replaced by plain posts. A small porch strip is kept, because the contract says every Common has a porch or stoop.
- Duplex: taller gables (h 5.70 against ~7). Knee struts in each gable and rafter tails on the porch. The doors are
  red and teal, not the brief's blue and red: a navy door disappears against dusty-blue siding.
- Not done: the brief's "paint muntins / shingles into the texture". The palette is flat colour columns, so muntins
  are modelled where the budget allows.

## 3. Kit API (`art/blender/hac_suburban_kit.py`) for workers 6 and 7

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hac_suburban_kit as K
K.OPEN_BACKS = True          # optional (kit 1.1): cheaper facade boxes, see below
```

Importing has no side effects. The palette, converter and check functions also run in plain Python.

**Scale.** Author in DESIGN studs for a 7.4 footprint (`FOOT_REF`). `Builder.finish()` multiplies by
`K.scale() = K.FOOT / 7.4`. To rescale, set `K.FOOT` before building: footprint, heights, height limits (`height_limit()`),
render tiles and labels all follow. `LOT = 7.2` is the default lawn plate.

**Envelope constants.** `HEIGHT_LIMIT` (Common 8 / Rare 11 / Legendary 15 / Mythic 19 at FOOT_REF), `BUDGET`
(1300 / 1600 / 2400 / 3200), `MAX_PARTS = 10`.

**Palette.** `PALETTE` (append-only list of `(name, hex, emissive)`), `PIDX`, `EMISSIVE`, `COLS = 64`, `TEX = 512`,
`uv_of(name)` (column centre, v = 0.5), `hex_rgb`, `palette_rows()`, `write_palette(path=PALETTE_PATH)`.

**Core.**
- `Builder(name, pivot)` methods: `box`, `fbox` (facade box: open back when `OPEN_BACKS`), `bounds(x0,x1,y0,y1,z0,z1,mat)`,
  `prism(pts, z0, z1, mat, M, side_mats, top, bottom)`, `prism_x(prof, x0, x1, mat, M, edge_mats, cap)`,
  `prism_y(prof, y0, y1, ...)` (1.2), `ring_solid(A, B, mat, ...)`, `cbox` (chamfered box), `cyl` (frustum, `rot`,
  `top`), `cone` (true apex), `ico(sub=1: 20 tris, 2: 80)`, `sphere`, `tris()`, `finish(coll, mats)`.
- `Parts(bid)`: `std()` returns `(base, lights, extras, resident)`. `add(role, pivot, anim=Part, star=n)` gives
  `<id>_anim_<Part>` objects in the `Anim` group.
- `facade(side, dist, C)` returns `(R, at)`. side is front (+Y) / back / right (+X) / left. `at(u, w, v)` is a point at
  u along the wall, w outward, v up.
- Helpers: `trs`, `rot_xyz`, `oct_pts`, `ngon_pts`, `FRONT`.

**Pieces** (every function takes the Builder first; the `lit` argument is the lights Builder, or None):

| group | functions (key options) |
|---|---|
| walls | `walls(chamfer)`, `plinth(out, cap)`, `belt`, `corner_boards(which=(0..3))` (**stop them ~0.3-0.5 below the wall top or they poke through the eaves**), `lap_siding` (8 tris per strip), `shingle_band(teeth)` (sawtooth panel) |
| roofs | `gable_roof(cx, cy, w, d, z, rise, axis="x" or "y", over, ext, t, roof, fill, trim, soffit)` returns the ridge z (rake caps and fascias are `trim`, so white rake trim costs nothing); `roof_z(ridge, half, z, rise, p)` to seat dormers; `hip_roof` (pyramid if square); `shed_roof(low=front/back/left/right)`; `cross_gable(main, wing)`; `gable_dormer(corners, muntins)`; `shed_dormer(windows)`; `rafter_tails(axis, dirn)`; `knee_brace(strut_only)`; `chimney(band, pot)` |
| porch | `craftsman_porch(x0, x1, y_wall, depth, z_deck, cols, beam_z, pier_h, pier_mat, pier_cap, col_mat, deck, skirt, beam, step_x, n_steps, braces, capitals, col_w, ceiling)` returns the beam top; `pier`, `tapered_column(capital)`, `porch_steps` |
| openings | `window(style="dh"/"single"/"cross"/"picture", muntins, sill, head)`, `window_group(n, style)`, `bay_window`, `door(lights, mullions, knob, head)`, `shutters(rail)`, `garage_door(panels, windows, mat, groove)`, `round_window` |
| round | `round_wall`, `cone_roof(finial)`, `turret(windows=[(angle_deg, v)], shingles)` |
| lights | `wall_lantern`, `post_lantern`, `hanging_lantern` (housing in Base, glass in `lit`) |
| yard | `lot(edge_w)`, `path_strip`, `stepping_stones(chamfer)`, `hedge`, `shrub(sub=1: 20 tris)`, `flower_bed(n)`, `flower_box` (1.2), `topiary_cone` (1.2), `small_tree(second)`, `maple_tree`, `mailbox(simple)`, `picket_fence(n, gap_at, gap_w, rails=1/2)` |
| people | `resident(shirt, hat, apron, wave, detail=False: ~116 tris)` |

**Triangle costs** (measured; open = with `OPEN_BACKS`): box 12 (fbox 10). `window` with defaults (dh, 1 muntin,
sill, head) is 72 (open 60) + 12 lit. "dh_lite" = `window(style="dh", muntins=0, head=False, sill=False)` is 36 (open
30). `style="single", sill=False, head=False` is 24 (open 20). `window_group` n=2 single without head is 48 (open 40) +
2 lit. `door(lights=3, mullions=False, knob=None, head=False)` is 36 (open 30) + 12 lit. `shutters(rail=False)` is 1
board per side, 24 (open 20). Gable roof + fill is 28. Hip roof is 14. Lot is 28. `shrub(sub=1)` 20, default shrub 42.
`small_tree` 116 (96 with `second=False`). Flower head 20. Picket 16. Craftsman porch with 2 columns and piers is
about 170. `resident(detail=False)` 116.

**Materials, build and stats.** `make_materials(img)` (one material per colour, palette texture, Closest, emissive
for `lit` / `lit_warm`), `get_palette_image(path)`, `build_buildings(scene_name, specs, build_fns)` (factory reset,
writes the palette, builds each spec into its own collection, sets `hac_role/group/anim/star/rest_loc`),
`building_stats(info, specs, tag)`.

**Export, convert and check.**
- `export_set(scene, specs, info, export_dir, build_json, generator)` writes OBJ + FBX + the build json. It asserts
  that emissive objects are single-colour and never mixed.
- `convert_set(export_dir, build_json, manifest_name, theme_note)` writes the `.mesh` files and the manifest. Its
  self-checks: tri count, 36-byte vertices, signed volume > 0 (winding), UV columns == colours, budget, parts,
  footprint <= FOOT, height limit, nothing below ground, a Base exists, `stage1_lights` is emissive.
- `check_manifest(export_dir, manifest_name)` re-reads the meshes in plain Python.

Mesh files are named `<object>.mesh` and are unique across the three subfolders, so a flat copy into
`content/HAC/suburban_v1/` matches `mesh_id_prefix`.

**Render.** `new_render_scene(name, res, night)`, `tile`, `place_copy(include={"Base"})` (the 0-star look), `label`,
`ortho_camera`, `persp_camera`, `do_render`, `greyscale_copy`, `render_lineup(entries, path, include, spacing, rz, elev,
res, ortho, zc, grey, night)` (Modern line-up camera; writes `_grey` too), `render_closeups(bids, path, dist)`.

## 4. Palette (`hac_suburban_palette.png`, append-only)

| col | name | sRGB | emissive |
|---|---|---|---|
| 0 | `roof_slate` | #5D7391 | |
| 1 | `roof_slate_dark` | #455672 | |
| 2 | `roof_charcoal` | #51555F | |
| 3 | `roof_charcoal_dark` | #3A3D45 | |
| 4 | `siding_cream` | #F3E4C4 | |
| 5 | `siding_sage` | #AFC49E | |
| 6 | `siding_blue` | #97B1CC | |
| 7 | `siding_grey` | #C2B6A6 | |
| 8 | `shingle_honey` | #D2A877 | |
| 9 | `trim_white` | #FBF8F0 | |
| 10 | `stone_light` | #CFC5B4 | |
| 11 | `stone_dark` | #978B7C | |
| 12 | `brick` | #B9654B | |
| 13 | `porch_wood` | #BE8758 | |
| 14 | `wood_dark` | #7A5238 | |
| 15 | `door_red` | #C9483E | |
| 16 | `door_teal` | #3F8F8B | |
| 17 | `door_navy` | #3A5684 | |
| 18 | `shutter_green` | #50805C | |
| 19 | `shutter_navy` | #3E5276 | |
| 20 | `glass_dark` | #3E5876 | |
| 21 | `glass_light` | #A9D3E7 | |
| 22 | `lawn` | #8DC765 | |
| 23 | `hedge` | #56A24A | |
| 24 | `leaf_dark` | #3D7D39 | |
| 25 | `maple` | #E9783D | |
| 26 | `maple_dark` | #C35B2F | |
| 27 | `flower_pink` | #F592B3 | |
| 28 | `flower_yellow` | #FFD65F | |
| 29 | `flower_lilac` | #B89DEA | |
| 30 | `path_stone` | #D8CDBA | |
| 31 | `concrete` | #C9C3B8 | |
| 32 | `metal` | #4C505B | |
| 33 | `skin` | #FFC9A0 | |
| 34 | `hair` | #6E4428 | |
| 35 | `shirt` | #5C90D8 | |
| 36 | `eye` | #2A2230 | |
| 37 | `lit` | #FFC85E | yes |
| 38 | `lit_warm` | #FFAA4A | yes |

Columns 39-63 are spare (mid grey). New colours are only ever APPENDED: a reorder would break every exported UV.

## 5. Kit change log (published as 1.0, then additive changes only)

| ver | change | effect on existing callers |
|---|---|---|
| 1.0 | first publish: palette, Builder, all pieces, export/convert/check, render helpers | none |
| 1.1 | new optional keyword arguments, all defaulting to the 1.0 behaviour: `door(mullions, knob=None)`, `tapered_column(capital)`, `craftsman_porch(capitals, col_w)`, `stepping_stones(chamfer)`, `shrub(sub)`, `shutters(rail)`, `gable_dormer(corners, muntins)`, `resident(detail)`, `mailbox(simple)`, `picket_fence(rails)`, `knee_brace(strut_only)`. New opt-in `OPEN_BACKS` flag + `Builder.fbox`. `Builder.finish` now skips normal recalculation on fbox faces (only affects geometry made with `OPEN_BACKS = True`). `porch_steps` rewritten: `n` steps now share the rise evenly (1.0 made the lowest step zero height when `n = 1`) | identical, except `porch_steps` geometry |
| 1.2 | `Builder.prism_y`, `flower_box`, `topiary_cone` (worker 6 requests 1, 4, 6). Budget recipes documented above (requests 5 and 8: `shutters(rail=False)` is the one-board shutter; "dh_lite" is a window preset, not a new style) | none |

Worker 6's requests 2 (`sweep_roof`), 3 (`arched_door`) and 7 (`half_timber`) stay as local helpers in their generator
for this pass. They can move into the kit later if worker 7 also needs them.

## 6. Regenerate

```
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_suburban_common_v1.py -- all
python art/blender/hac_suburban_common_v1.py --check
```

`-- lineup` builds and renders the line-up and close-ups only, with no export. A run takes about 6 s. It rewrites the
shared palette PNG with byte-identical content, unless `PALETTE` changed.

## 7. What the lead must check in Studio (not verifiable here)

1. **Facing.** The door side must face the street after World's 180-degree clone turn (front = -Z in the meshes, as for
   Modern).
2. **OPEN_BACKS.** Window, door, shutter and garage-door boxes have no back face (the face against the wall). No hole
   should show, because each one sits on or inside a wall, but check grazing angles past window sills and door frames.
   The removed faces only get lost if Studio renders these meshes double-sided off and a box floats off its wall,
   which none of them do. Measured with the flag off: bungalow 1,294, cape **1,326**, ranch 1,218, duplex **1,362**.
   So turning it off needs about 30 / 70 tris of cuts on the Cape / Duplex (for example drop the back windows).
3. **0 stars.** Only `Base` should show: dark glass, no Neon. `stage1_lights` is emissive with `starStage` null, like
   Modern; see the THEMES_PASS_RESULTS fix for emissive parts.
4. **Palette caching.** `hac_suburban_palette.png` is a new file name, so no stale cache today. If colours are
   appended later, Studio may serve the cached old PNG (the eggs bug). Copy it under a versioned name then.
5. **Neon.** The lit panes are 0.03-stud slabs 0.015 in front of the glass. Check for z-fighting at distance and that
   Neon does not wash out the pale cream / white trim.
6. **Readability at game distance.** The picket fence (0.13 pickets), mailboxes and rafter tails are tertiary detail,
   expected to vanish on a phone at ~40 studs. The silhouettes (front gable / side gable + dormers / long hip / "M")
   are the read.
7. **Collision.** CollisionBox from the bbox, Base height 4.29-6.09.
