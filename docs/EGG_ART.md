# Egg art v2 (W1)

Six original, city-themed voxel eggs, four stages each, plus hatch pieces, built procedurally in Blender 5.2.2 and
converted to local Roblox `.mesh` v2.00 files. Contract: `docs/EGG_PASS.md`. Style reference (style only):
`docs/reference/egg_style_reference.webp`.

Renders (`evidence/2026-11-12/eggs/`): `lineup_v1.png` + `lineup_v1_grey.png` (Phase 1 lineup, Snug),
`stages_sprout.png`, `stages_cozy.png`, `stages_market.png`, `stages_starters.png` (all three starters, four stages
each), `shell_pieces.png` (cozy: Ready | ShellTop/ShellBottom/Shard1-3 exploded | CrackGlow alone),
`lineup_v2.png` + `lineup_v2_grey.png` (final look). The renders use the exported meshes with the palette texture
sampled through their UVs (Closest filtering), so they also show the UVs land on the right colours.

## How the eggs are built

- Voxel cell 0.2 stud. Body 13 x 13 x 16 cells = 2.6 x 2.6 x 3.2 studs; caps/chimney/finial add up to 0.8 on top.
  Origin = egg bottom centre, front = Blender +Y = Roblox -Z (LookVector), 1 unit = 1 stud.
- Outline: a superellipse egg (radial power 2.8; vertical power 2.6 below the widest point at y 1.3, 1.9 above it),
  sampled on a 0.4-stud **macro lattice** (columns pair up symmetrically around the centre column, layers pair into
  0.4 terraces). Band patterns are sampled on the same lattice, so outline steps and colour edges coincide: chunky
  2-voxel steps and bands, and roughly half the triangles of a plain 0.2 voxelisation. Fine detail (window, sign,
  sprout leaves, crack lines, motifs) stays on the 0.2 grid.
- Meshing: exposed faces only (hidden faces culled), greedy-merged into maximal same-colour rectangles per plane.
  Every face is flat-shaded, CCW outward; the converter asserts positive signed volume for every mesh.
- Colour: ONE palette texture `art/export/eggs_v2/hac_egg_palette.png` (256 x 256, 32 columns x 8 px, one colour per
  full-height column, unused columns grey). Every face's UVs sit at its column centre (u = (col + 0.5) / 32, v = 0.5),
  so the mapping does not depend on V orientation, and each column survives mip levels down to 32 px wide.
- Interior cells are `crack_dark`, so anything carved open (cracks, Peek hole, shell cut) shows a dark inside.

## Palette (sRGB)

| Name | Hex | Used for |
|---|---|---|
| `crack_dark` | `#4A2C2A` | crack lines, egg interior, cut faces |
| `crack_glow` | `#FFA62B` | CrackGlow (emissive / Neon) |
| `ring_glow` | `#FFD84D` | starter Ring (emissive / Neon) |
| `sp_green` | `#4FC25A` | sprout body |
| `sp_light` | `#DDF88A` | sprout chevron band, leaf tips |
| `sp_dark` | `#1F8A55` | sprout bottom, stems |
| `sp_leaf` | `#9BEA4E` | sprout leaves, leaf-tuft motif |
| `cz_cream` | `#FFEBCC` | cozy body, roof-corner eave |
| `cz_brick` | `#E0553F` | cozy roof tiles |
| `cz_brick_dark` | `#A93836` | cozy upper tile row, chimney |
| `cz_window` | `#FFD04D` | cozy window panes |
| `cz_wood` | `#7A4A30` | window frame, chimney cap |
| `mk_coral` | `#FF6B5E` | market awning stripes / top |
| `mk_white` | `#FFF9F0` | market awning stripes, sign dot |
| `mk_sunny` | `#FFC83A` | market body |
| `mk_teal` | `#26B6AE` | market finial + shop sign |
| `st_mint` | `#8EE07C` | starter_sprout body |
| `st_cream` | `#FFF5D8` | starter_sprout band |

## Design notes per egg

| Egg | Colours | Pattern | Cap / motif | Greyscale read |
|---|---|---|---|---|
| `sprout` | sp_green, sp_light, sp_dark + sp_leaf | chevron stair band (2 terraces thick, 4 chevrons), dark bottom | two-leaf sprout on top (dark stem, chunky stepped leaves) | leaves + light zigzag band |
| `cozy` | cz_cream, cz_brick, cz_brick_dark + cz_window/cz_wood | two scalloped roof-tile rows (offset half a scallop) over a cream body | chimney nub on the +X shoulder; 5 x 5 window on the front | dark cap + chimney + window glyph |
| `market` | mk_coral, mk_white, mk_sunny + mk_teal | 12 vertical awning stripes with a scalloped rim that steps out 0.2 stud; coral top | teal finial; teal hanging-sign board on the front | vertical stripes + rim ledge + finial |
| `starter_sprout` | st_mint, st_cream (+ small sp_green leaves) | one big cream band | small two-leaf sprout | ring + broad light band |
| `starter_cozy` | cz_cream, cz_brick | one big scalloped roof band | small chimney nub | ring + dark cap |
| `starter_market` | mk_sunny, mk_coral | one big band of wide coral/sunny stripes | coral finial | ring + striped band |

Starters all carry the `Ring`: a 0.2-wide, 0.4-tall voxel hoop (radius 1.66-1.88, y 1.2-1.6) floating around the
middle, `ring_glow`, emissive.

Stages (same rules for every egg; nothing depends on the rolled building or its rarity):
- `Snug`: plain shell.
- `Crack`: dark, flush, stepped crack lines on the front half: the seam zigzag (rows y 1.7 / 1.9 / 2.1, 30 degree
  steps) plus one stepped branch up and one down; one chipped voxel missing on the front-left shoulder (y 2.2).
- `Peek`: Crack + a hole near the top front (about 2.5 voxels radius, 2 deep, dark inside) with the GENERIC family
  motif poking out: sprout family = leaf tuft, cozy family = roof-tile corner (cream eave, brick rows), market family
  = striped awning corner with a scallop edge. Starters use their family's motif.
- `Ready`: Peek + the seam zigzag carved all the way round and the branches carved (1 voxel deep), slight lean
  (5 degrees towards +X, tipped about the +X foot edge so nothing goes below y 0). `CrackGlow` fills exactly those
  carved channels (shrunk 6 % towards the vertical axis so its face sits just inside the shell), same lean.
- `ShellTop` / `ShellBottom`: the Peek shell without the motif (no carved channels: the cut replaces the seam
  channel), split along the same zigzag seam on the surface (mean y 1.9) and on a flat plane (y 1.8 / 2.0) inside.
  **Not leaned** (the hatch sequence rocks back to upright before the pop). The cut faces are flat `crack_dark`.
- `Shard1..3`: small 2-4 voxel chunks taken out of the top rim just above the seam at 50, 170, 290 degrees (the
  pieces + shards reassemble the shell).

## Objects, triangles, dimensions

Size = Roblox X x Y x Z in studs (from the re-read `.mesh`). Budgets: stage <= 900, ShellTop + ShellBottom <= 900,
egg type <= 5,000 (all asserted by the converter).

| Egg | Snug | Crack | Peek | Ready | ShellTop | ShellBottom | Top+Bottom | Shard1/2/3 | CrackGlow | Ring | Total |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sprout | 392 | 494 | 624 | 796 | 440 | 356 | 796 | 12/20/22 | 282 | - | 3,438 |
| cozy | 386 | 472 | 556 | 738 | 398 | 372 | 770 | 12/12/20 | 282 | - | 3,248 |
| market | 420 | 512 | 642 | 846 | 400 | 406 | 806 | 12/12/22 | 282 | - | 3,554 |
| starter_sprout | 304 | 392 | 524 | 690 | 364 | 322 | 686 | 12/12/20 | 282 | 272 | 3,194 |
| starter_cozy | 272 | 368 | 464 | 656 | 340 | 326 | 666 | 12/12/22 | 282 | 272 | 3,026 |
| starter_market | 336 | 438 | 568 | 754 | 392 | 332 | 724 | 12/12/22 | 282 | 272 | 3,420 |

| Egg | Stage size (X x Y x Z) | Ready size | ShellTop / ShellBottom size |
|---|---|---|---|
| sprout | 2.6 x 4.0 x 2.6 | 2.76 x 4.16 x 2.6 | 2.6 x 2.2 x 2.6 / 2.6 x 2.2 x 2.6 |
| cozy | 2.6 x 3.6 x 2.6 | 2.76 x 3.62 x 2.6 | 2.6 x 1.8 x 2.6 / 2.6 x 2.2 x 2.6 |
| market | 2.6 x 3.6 x 2.8 | 2.76 x 3.67 x 2.8 | 2.6 x 1.8 x 2.6 / 2.6 x 2.2 x 2.8 |
| starter_sprout | 2.6 x 3.8 x 2.6 | 2.76 x 3.93 x 2.6 | 2.6 x 2.0 x 2.6 / 2.6 x 2.2 x 2.6 |
| starter_cozy | 2.6 x 3.4 x 2.6 | 2.76 x 3.42 x 2.6 | 2.6 x 1.6 x 2.6 / 2.6 x 2.2 x 2.6 |
| starter_market | 2.6 x 3.6 x 2.6 | 2.76 x 3.67 x 2.6 | 2.6 x 1.8 x 2.6 / 2.6 x 2.2 x 2.6 |

CrackGlow 2.50 x 1.05 x 2.44 (y 1.53-2.58, leaned); Ring 3.8 x 0.4 x 3.8; shards 0.2-0.4 per side. The shell body is
2.6 x 3.2 everywhere; the extra height is the cap/chimney/finial (body + cap), market Z 2.8 is the rim ledge at the back.

Pivots (Roblox axes, relative to the egg origin): every stage, ShellBottom, CrackGlow, Ring (0, 0, 0); ShellTop
(0, 1.9, 0); shards their bbox centre: Shard1 (1.1, 1.9, -0.8), Shard2 (0.2, 2.0, 1.2), Shard3 (-1.2, 2.0, -0.5)
(identical for all six eggs, which share one shell outline).

### Part counts in Studio (per egg type, all objects incl. hidden stages)

| Egg | textured = true | textured = false (fallback) |
|---|---|---|
| sprout | 10 mesh parts + Root | 34 mesh parts in 10 Models + Root |
| cozy | 10 + Root | 37 + Root |
| market | 10 + Root | 34 + Root |
| starter_sprout | 11 + Root | 36 + Root |
| starter_cozy | 11 + Root | 28 + Root |
| starter_market | 11 + Root | 25 + Root |

Visible at once: textured = one stage part (+ CrackGlow on Ready, + Ring on starters) = 1-3 parts; fallback = 2-6
parts per stage.

## Files

| Path | What |
|---|---|
| `art/blender/hac_eggs_v2.py` | generator (deterministic, no randomness) |
| `art/blender/hac_eggs_v2.blend` | scene `hac_eggs` (one collection per egg, identity transforms) + render scenes made of linked duplicates |
| `art/export/eggs_v2/hac_egg_palette.png` | shared palette texture |
| `art/export/eggs_v2/obj/<egg>.obj/.mtl` | Blender OBJ exports (forward -Z, up Y), the converter's input |
| `art/export/eggs_v2/eggs_v2_build.json` | palette + per object role / pivot / emissive from the generator |
| `art/export/eggs_v2/rbxmesh/<egg>_<Role>.mesh` | 63 textured meshes (36-byte vertices, UVs) |
| `art/export/eggs_v2/rbxmesh_split/<egg>_<Role>__<colour>.mesh` | 194 fallback meshes, one per colour |
| `art/export/eggs_v2/manifest.json` | per egg -> per role `{mesh, tris, verts, bbox, size, pivot, emissive, textured, fallback[{mesh, material, color, emissive, tris}]}` |
| `tools/vox_to_rbxmesh.py` | converter + self-checks (imports `tools/obj_to_rbxmesh.py`) |
| `studio/ImportEggs.luau` | Edit-mode recipe (not run by W1) |
| `studio/EggManifest.luau` | generated: `return [==[<manifest json>]==]` |

## Regenerate

1. Blender (bridge or headless), runs everything and saves `hac_eggs_v2.blend`:
   ```python
   p = r"D:\Vault\Roblox\Hatch a City Dev\art\blender\hac_eggs_v2.py"
   exec(open(p).read(), {'__name__': '__main__', '__file__': p, 'HAC_MODE': 'all'})
   ```
   `HAC_MODE`: `lineup` (Snug + lineup only, `HAC_TAG` names it), `build`, `export`, `render`, `all`.
   Headless: `blender -b --factory-startup --python art/blender/hac_eggs_v2.py` (defaults to `all`).
2. `python tools/vox_to_rbxmesh.py` (writes rbxmesh, rbxmesh_split, manifest.json, studio/EggManifest.luau and
   asserts budgets); `python tools/vox_to_rbxmesh.py --check` re-reads everything listed in the manifest.
3. Copy into Studio's content folder (same folder logic as `docs/ART_PIPELINE.md`; copy again after Studio updates):
   ```powershell
   $exe = Get-ChildItem "$env:LOCALAPPDATA\Roblox\Versions" -Recurse -Filter RobloxStudioBeta.exe | Sort-Object LastWriteTime | Select-Object -Last 1
   $c = Join-Path $exe.DirectoryName "content\HAC"
   New-Item -ItemType Directory -Force "$c\eggs_v2", "$c\eggs_v2_split" | Out-Null
   Copy-Item "art\export\eggs_v2\rbxmesh\*.mesh", "art\export\eggs_v2\hac_egg_palette.png" "$c\eggs_v2" -Force
   Copy-Item "art\export\eggs_v2\rbxmesh_split\*.mesh" "$c\eggs_v2_split" -Force
   ```
4. Studio (Edit mode, place 78764142489156): ModuleScripts `ServerStorage.HAC_Recipes.ImportEggs` and
   `ServerStorage.HAC_Recipes.EggManifest` with the two files' text, then
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportEggs.Source)()(require(R.EggManifest), {textured = true})`.
   It replaces only `Assets.Eggs/<eggType>`; `Assets.EggArt` and `Assets.Egg` stay. `BuildWorld` with assets on
   recreates `Assets`, so run ImportEggs again after it.

## Unverified (no Studio access for W1): what the lead must check

1. **Texture loads from rbxasset.** Does `SpecialMesh.TextureId = "rbxasset://HAC/eggs_v2/hac_egg_palette.png"`
   load from the content folder? If the eggs render in flat `Part.Color` (the first fallback colour) or grey, the
   texture did not load: use `textured = false`.
2. **UV V orientation.** The palette is constant along V, so a flipped V cannot change colours; still confirm the
   eggs show the same colours as `lineup_v2.png`. A wrong U would show swapped colours (that would mean the texture
   is mirrored horizontally, not expected).
3. **Texture filtering / mips.** Columns are 8 px wide; at a distance Roblox may blur neighbouring columns into a
   faint fringe on face edges. If visible, raise `COLS`/`TEX` in the generator (e.g. 16 columns x 16 px).
4. **Pivot offsets.** In textured mode each Part sits at `CFrame.new(0,0,0)` with `PivotOffset = CFrame.new(pivot)`:
   check `Eggs.cozy.ShellTop:GetPivot().Position == (0, 1.9, 0)` and a shard's pivot sits on its chunk. In fallback
   mode the child Models carry `WorldPivot` instead; check the same values with `:GetPivot()`.
5. **Mesh placement.** Like ImportArt, meshes are assumed NOT to be recentred by Studio (vertex offsets are kept);
   check that the stage meshes stand on the Root (bottom at y 0) and ShellTop sits on ShellBottom.
6. **Neon + SpecialMesh texture.** CrackGlow and Ring are Neon parts with the texture; Neon may ignore or wash out
   the texture (their colour then comes from `Part.Color`, which is set to the glow colour, so it should still look
   right). Check that CrackGlow is visible inside the Ready channels and not z-fighting.
7. **Culling.** 1x1x1 parts with up to 4-stud meshes may cull early at screen edges (see `docs/ART_PIPELINE.md`).
8. **T-junctions.** Greedy merging leaves T-junctions on some face edges; at grazing angles single-pixel sparkles may
   show. Not seen in Blender renders.
9. The client does not use `Assets.Eggs` yet (W2/World wiring), and ImportEggs.luau has not been executed by anyone.

## Known weak spots (W1's own critique)

- Lower halves read a bit "cupcake": the macro terraces step in fast under the widest row, so from above the egg
  looks top-heavy; a softer lower profile would cost triangles.
- The starter Ring dominates the 3/4 view and hides most of the lower body; it may want to be thinner or smaller.
- Peek motifs share the family colours, so the cozy roof corner and market awning corner blend into their eggs
  (the dark hole rim and the cream eave help, the sprout leaf tuft reads best).
- The shell cut is a flat dark disc (no hollow dish), fine while the building rises out of it but plain up close.
- Shards are tiny (2-4 voxels); fine for a quick arc-and-fade, not for a hero shot.
- Labels in the renders are Blender text, not part of any asset.
