# Plot grid: diagnosis, two switchable options, map check (owner: worker 8)

Worker 8 (claude-opus-5-5), 2026-11-12. Contract: `docs/SUBURBAN_PASS.md` section 4 (grid and placement) and section 5
(ownership). FILES ONLY: nothing was run in Studio or Blender, no Luau was executed or type-checked (no local runner).
Every number below comes from the code, the art manifests (`art/export/*/manifest.json`) and the Python check in the
appendix (output pasted in Appendix A, script in Appendix B).

Files changed: `src/shared/Config.luau`, `src/shared/Grid.luau`, `src/shared/Land.luau`, `src/tests/LandSpec.luau`,
`src/server/PlotService.luau`, `studio/BuildWorld.luau`, `studio/BuildStreet.luau`, `src/client/LandView.luau`, this file.

## 0. The switch

`src/shared/Config.luau`: `local GRID_MODE = "A"` (one line). Modes live in `Config.GRID_MODES`; everything else
(BuildWorld, BuildStreet, PlotService, Land cameras, LandView, LandSpec) reads them through `Grid`:

| | `LEGACY` (shipped world) | `A` (8-stud, tighter feel) | `B` (6-stud) |
|---|---|---|---|
| cell / plot | 8 / 64 | 8 / 64 | 6 / 48 |
| art at render time | as authored | per-model fit: widest reach -> 3.85 (fills a 7.7 square at any rotation), x1.0..1.4, never above its rarity height band; decor x1.0..1.25 | every building + decor x0.75 |
| checker (WCAG ratio ground/tile) | 1.19 | 1.08 (quieter) + thin lines only while placing | 1.08 + lines |
| porch depth / cradle gap / cradle z / Border lip | 14 / 9 / 5 / 2 | 10 / 7 / 4 / 1 | 9 / 6.5 / 4 / 1 |
| plot rows (centre z) / columns (x) | +-73 / -84, 0, 84 | +-69 / -84, 0, 84 | +-60 / -64, 0, 64 |
| street x / crossings x | -150..150 / -138, -42, 42 | same | -120..120 / -108, -32, 32 (compact prop set) |
| Build view | shipped table, FieldOfView 70 | pitch 56; tables for FieldOfView 70 and 55 | same, 0.75 x distances |

Porch ends stay at world |z| 27 in every mode, so every front path still runs 27 -> 23 onto the sidewalk and the plot
centres stay on the street grid (column = front path x). Saved cells and land levels are untouched in every mode (section 5).

## 1. Diagnosis (why the grid "feels too big")

Measured on the shipped world (`LEGACY`) unless stated.

1. **Cell vs avatar.** A cell is 8 studs = 4 avatar widths (avatar ~2 wide, ~5 tall) = 1.6 avatar heights. The start
   plot is 64 x 64 = 4 s of walking at 16 studs/s; the porch strip adds 14 and the front path 4 before the 8-stud sidewalk.
2. **Buildings do not fill their cells.** Widest footprint per asset (manifest bounds): Commons 5.4-6.4 (Cozy Cottage
   5.50 x 6.35, Oak 5.37, Bakery 6.40), Modern / Wild West 6.25-7.35, classic placeholders 3.6-7.0, decor 1.3-7.6.
   Gap between two identical neighbours = 8 - widest: **0.65-2.6 studs for the art (median 1.10 over all 33 buildings,
   max 4.4 for Flower Garden)**, i.e. a 14 % empty band around every building; the smallest real building (Adobe Casita,
   4.42 tall) sits in a cell twice its height. Lamp post 1.3 wide leaves 6.7 studs of empty cell.
3. **Checker contrast.** Ground (126, 204, 96) vs tile (108, 188, 82): WCAG luminance ratio 1.19, every 8 x 8 square
   visible at all times. The checker draws the cell grid on the world even when nobody places anything, so an early plot
   (2-10 buildings) reads as a big board of empty squares (captures `see2_land_before_plotview_844x390.jpg`,
   `see2_land_after_plotview_built_on_new_cell.jpg`, `see4_sig_md_aurora_tower_..._m03_crown_t2.35.jpg`). Locked land
   repeats the same pattern in grey (1.16).
4. **Porch and cradles.** Porch 14 deep x 64 wide holds three 4.6-wide cradles 9 apart (cradle row 23 studs of 64):
   a 896-stud^2 beige strip that is ~94 % empty, then 4 studs of path and the post (`01_top_down.jpg`).
5. **Build view framing is capped by the safe box, not by distance.** The view must show the whole owned area inside the
   HUD-safe box (844 x 390: y 90..350 = 260 px for the plot's depth). L1 landscape: camera 58 studs away, cells 22-51 px
   (far row 22 px); L5 landscape 11-31 px; portrait 390 x 844 is width-bound: L1 27-41 px, L5 19-35 px. A finger needs
   ~40 px, so far rows at L3+ in landscape are below a comfortable tap. Camera height 46 (L1) .. 125 (L5 portrait).
6. **Default third-person camera.** Nothing in the game sets `CameraMaxZoomDistance` / `FieldOfView`: Roblox default
   ~12.5 studs behind the head, FieldOfView 70. At that distance the screen shows ~17.5 studs vertically, so one 8-stud
   cell is ~178 px tall-equivalent on 844 x 390 and the plot is ~3.7 screen heights deep.

**Plainly:** the cell is a 4-avatar-wide square, the art only fills ~80-90 % of it (placeholders and greens ~50-70 %),
and a loud checker paints every empty square. Few buildings on a 64-stud board with 1-2.5-stud gutters between them and
a mostly empty 14-deep porch reads as "big and sparse". The Build view cannot make cells bigger while it must show the
whole owned land (the safe box caps it); it can only make far cells less tiny.

## 2. Option A (keep 8-stud cells, tighter feel) - what changes, numerically

- **Art fit** (`Grid.fitModel`, render time, per model from its bounds; Blender art uses its `CollisionBox` = mesh
  bounds, placeholders their visible parts): the widest reach from the pivot (max of |x|, |z| over the bounds, so every
  90-degree rotation stays inside the cell) becomes 3.85 = 7.7 / 2, factor capped at 1.4 (decor 1.25), never below 1,
  and lowered so the top stays inside the rarity height band (`Buildings.maxHeight`: 11 / 15 / 19 / 27). Results
  (Appendix A section 1): Cozy Cottage x1.13 (7.19 wide, 6.90 tall), Oak x1.40 (7.52 / 10.18), Bakery x1.15, Modern /
  Wild West x1.02-1.12 (Celestials capped by 27: Aurora x1.045, Garden Spire x1.023), placeholders x1.0-1.4; decor path
  x1.01, hedge x1.18, flowerbed / bench / lamp x1.25. **Median gap 1.10 -> 0.55 studs (min 0.30)**. A new Suburban
  model at the 7.4 envelope grows to 7.7 only if its height band allows (a 19-tall Mythic stays 7.4: gap 0.6). Avatar: Cozy Cottage 1.22 -> 1.38 avatar heights.
- **Quieter overlay**: tile (118, 197, 90) on ground (126, 204, 96): ratio 1.19 -> 1.08 (locked 1.16 -> 1.07); open vs
  locked ground stays 1.24 (the locked strip still reads, plus its sign). Thin cell lines (0.14 wide, 45 % transparent,
  colour (92, 160, 72), ratio 1.63) only while a ghost is out: `LandView.setGridLines(true/false)` (worker 9 calls it).
- **Porch strip**: depth 14 -> 10, cradles 9 -> 7 apart at 4 from the floor edge, Border lip 2 -> 1, sign 3 inside the
  porch's street edge, arrival (-4.5, z 45) -> (-3.5, z 41), entrance post at porch edge + 3 (z 45). Rows move from z
  +-73 to +-69 so the porch still ends at |z| 27 and the front paths are unchanged. Post vs the porch camera's line to
  Cradle 3: the line crosses the post's z at x 1.36 (plate starts at 2.4): clear.
- **Build view**: pitch 52-54 -> 56 (a 27-stud tower now hides 2.3 cells behind it instead of 2.6), two tables:
  FieldOfView 70 (what `Land.camera(level, T, portrait)` returns: L1 landscape 23-49 px, about the shipped view, a bit
  more top-down) and FieldOfView 55 (`Land.camera(..., Land.FOV)`: far cells +18 % at L1 landscape (22 -> 26 px), +18 %
  at L5 (11 -> 13), portrait L1 27 -> 31, L5 19 -> 22; near cells smaller, so the board looks more even). The real gain
  for big land is `Land.focusCamera` (frame an 8 x 6 / 7 x 8 window around the ghost): **L5 cells 34-59 px landscape,
  34-48 px portrait** (whole-area L5: 11-31 / 19-35).
- **Default play camera suggestion** (lead's call, not changed here): leave FieldOfView 70 and the 12.5-stud start;
  optionally `StarterPlayer.CameraMaxZoomDistance = 80` so a zoomed-out player never sees the whole map as an empty board.

## 3. Option B (6-stud cells) - what changes, numerically

- `CELL_STUDS = 6`: plot 48 x 48, land L5 60 x 90 (local x -30..30, z -66..24); Floor / Tiles / Land strips / lips /
  porch (9 deep) / cradles (6.5 apart) / sign / spawn / post all re-fitted by BuildWorld from Grid.
- Every building and decor model x0.75 at render time (`Grid.fitModel`), egg miniatures through `Grid.ART_SCALE` (worker
  10). Widest art 5.51 on a 6 cell: **median gap 0.82, min 0.45 studs**; same gap / cell ratio as today (14 %).
- **Avatar vs houses**: cell = 3 avatar widths (was 4); Cozy Cottage 4.57 tall = **0.91 avatar heights (avatars are now
  taller than a cottage)**, Common / Rare heights 3.3-6.0, Celestial cap 20.25; the 5-stud avatar is 1.33x bigger
  relative to every building. Plot walk 3.0 s. At play distance one cell is 134 px tall-equivalent (was 178).
- Map: columns -64 / 0 / 64 (fully expanded neighbours 4.0 apart, as today), rows z +-60, street -120..120 with the
  shop facade at x -127, east plaza 128..162, crossings -108 / -32 / 32, the "compact" prop set (no prop within 6 of a
  floor + porch, none on a crossing or in a front-path corridor). Front paths, sidewalks and road widths unchanged.
- Build view: the whole picture is 0.75 x, so screen sizes equal A's (B L1 landscape FieldOfView 55: camera (0, 50, 35)).
  On screen B looks the same as A in the Build view; the difference is only in play (avatar scale, shorter walks).

## 4. The hooks (published APIs)

| What | Call | Who |
|---|---|---|
| render scale (THE one hook) | server: `PlotService.prepareModel(model, id, isDecor)` (inside `makeModel`; every Items / Decor render, QA fills too). Client ghost, right after its facePorch turn: `Grid.fitModel(ghost, if a.kind == "building" then "building" else "decor", (Buildings.byId[a.id] or {} :: any).maxHeight)` | #9 for the ghost |
| factor only | `Grid.artFactor(model, kind, maxHeight?)`; pure `Grid.fitFactor(reach, top, kind, maxHeight?, art?)` | effects |
| attribute | every rendered model gets `RenderScale` (1 = untouched); multiply stud offsets by it | #10 |
| grid numbers | `Grid.CELL_STUDS, HALF, PLOT_STUDS, PORCH_DEPTH, PATH_LEN, CRADLE_GAP, CRADLE_Z, LIP, ROW_Z, PORCH_END_Z, COLUMNS, STREET_X0/X1, ARRIVAL, ART_SCALE, TALLEST, COLORS, CAMERA, MODE, MODES`; `Grid.studRect(bounds)`; `Grid.cellToLocalAt / localToCellAt(…, cell)` | everyone |
| Build view | `Land.camera(level, T, portrait, fov?)` -> `{offset, target, fov}`; no fov = the FieldOfView 70 camera (old callers stay correct); `Land.FOV` = the mode's preferred (A / B 55, LEGACY 70). `Land.focusCamera(level, T, portrait, cx, cz, fov?)`, `Land.focusWindow(...)` | #9 |
| grid lines while placing | `LandView.setGridLines(true / false)` | #9 |
| shop | `Shop.Pedestal_<ShopKey>` + `Shop.PedestalTag_<ShopKey>` x 8 (attrs `ShopKey`, `Ladder` 1..8, `Family` on Garden / Cottage / Market) | #4 |

`Land.camera` without `fov` is backwards compatible. If worker 9 passes `Land.FOV` it MUST set
`Camera.FieldOfView = c.fov` while the view is open and restore it on exit; a FieldOfView-55 camera shown at 70 still
frames the area but small (A L1 landscape 19-34 px, worse than today).

## 5. Saves: no migration

A save holds plot-local integer cells (`plot.items/decor {id, x, z, r}`) and `land.level`; nothing stores studs, a slot
or a world position (`docs/PLOTS_NOTES.md` section 1). Every mode maps the same integer cell through
`Grid.cellToLocal` (linear) and `Floor.CFrame`; bounds, prices, levels and `Tuning.LAND` are cells and do not change.
LandSpec now proves, for LEGACY, A and B without reloading Config: the round trip `cellToLocalAt <-> localToCellAt` on
every max-bounds cell (centre + four inner corners) at 8 and 6; every land level's stud rectangle; the shipped 8-stud
numbers ((0,0) -> (-28, 0, -28) etc.); 12 saved-cell samples from the fixtures (start corners, bought-land extremes)
valid at the top level, inside the rectangle and distinct; map invariants (porch end 27, neighbours >= 4, cradles on the
porch); the art factors; every camera table at its FieldOfView and at 70; the focus window; and an Instance check of
`Grid.fitModel` (scales about the pivot, sets RenderScale). **No migration is necessary.**

## 6. Shop: eight pedestals (for worker 4)

Shop body widened to z -23..23 (the plaza's width); opening z -17..17, counter z -16..16, 12 awning stripes. Pedestals
`Pedestal_<ShopKey>` (dia 2.4, top Y 3.6, x facade + 1.15) and plates `PedestalTag_<ShopKey>` (3.6 x 1.8 on the counter
front, 0.4 apart) at z +14 Suburban, +10 Garden, +6 Cottage, +2 Market, -2 Storybook, -6 WildWest, -10 Modern, -14
Seaside: ladder order left -> right seen from the plaza (+Z is the viewer's left facing the counter). Attributes
`ShopKey`, `Ladder` (1..8); Garden / Cottage / Market also keep `Family` = Green / Home / Shop. **The old names
`Pedestal_Green / _Home / _Shop` and `PedestalTag_<Family>` are gone, no aliases**: your current `Boards.partsWithPrefix`
already keys every `Pedestal_*` by `ShopKey`, and an alias part would show an egg twice. `ShopCounter` (z 0) and
`ShopSpawn` unchanged; the stock board moved to z 19..22.6 (south of the opening); the two plaza planters moved to
(facade + 1.5, z +-21). Shop parts 46 -> 60.

## 7. Hard-coded literals left in files I do not own (file:line)

| File:line | Literal | Owner | Change to |
|---|---|---|---|
| `src/client/World.luau:32`, `:41`, `:45` | `8 * x0 - 32, 8 * x1 - 24 ...` (landRect) | #10 | `Grid.studRect(b)` (returns x0, x1, z0, z1) |
| `src/client/World.luau:1482`, `:1486` | `h + 18` (porch 14 + path 4) | #10 | `h + Grid.PORCH_DEPTH + Grid.PATH_LEN` |
| `src/client/World.luau:1625` | `h + 14` | #10 | `h + Grid.PORCH_DEPTH` |
| `src/client/World.luau:1706` | beacon at plot-local `z 41` (off the porch in B: porch 24..33) | #10 | `Grid.HALF + Grid.PORCH_DEPTH - 5` (= 41 LEGACY, 37 A, 28 B) |
| `src/client/HatchSequence.luau:91` | `MINI_MAX_HEIGHT = 5` | #10 | `5 * Grid.ART_SCALE` |
| `src/client/Signature.luau:385` + `SignatureData.luau` `pos` keys | stud offsets on the art | #10 | `* (model:GetAttribute("RenderScale") or 1)` (A: 1.02-1.10 on Mythic / Celestial, B: 0.75) |
| `src/client/Placement.luau:422-423` | fallback `(0, 90, 86)` / `(0, 46, 40)`, look `(0, 0, 19)` / `(0, 0, 4)` | #9 | only used without Shared.Land; fine, or `Land.camera` |
| `src/tests/SharedSpec.luau:89` | `eq("config CELL_STUDS", Config.CELL_STUDS, 8)` | #4 | fails in B: `Config.GRID_MODES[Config.GRID_MODE].cell` |
| `studio/QA_Neighborhood.luau:32-35` | `CELL, N = 8, 8`, `HALF = 32`, `PORCH_DEPTH = 14`, `PATH_LEN = 4` | Fable / #12 | `Grid.*` |
| `studio/QA_Neighborhood.luau:38-43` | plot centres x +-84, z +-73 | Fable / #12 | `Grid.COLUMNS`, `Grid.ROW_Z` |
| `studio/QA_Neighborhood.luau:56` | `BUILD_VIEW = (0, 46, 40) / (0, 84, 66)` | Fable / #12 | `Land.camera(level, Tuning, portrait, fov)` |
| `studio/QA_Neighborhood.luau:346`, `:1527`, `:1563` | Floor `64 x 1 x 64`, `* 8 - 32`, `n == 64` | Fable / #12 | `Grid.PLOT_STUDS`, `Grid.studRect`; 64 cells is a cell count (fine) |
| `studio/QA_Themes.luau:2380`, `:2381`, `:2410` | `(x + 0.5) * 8 - 32`, `(l.X + 32) / 8` | Fable / #12 | `Grid.cellToLocal`, `Grid.localToCell` |
| `studio/ImportArt.luau:146`, `ImportModern.luau:115`, `ImportWildWest.luau:130` | Root `7 x 0.2 x 7` (art space) | art owners | fine: scaled with the model at render time |

Cell-count literals (`0..7`, `GRID_SIZE`, 64 cells) in Wishes, Fixtures, Rules, RulesSpec, SharedSpec, CityLevelSpec,
Placement mean cells, not studs, and stay valid in every mode.

## 8. Requests to other workers

- **#9 (Placement / Hud)**: (1) ghost: `Grid.fitModel(...)` exactly as in section 4, once per ghost clone, after your
  PivotOffset turn and before the first PivotTo; (2) Build / Plot view: `local c = Land.camera(level, Tuning, portrait,
  Land.FOV)`, set `cam.FieldOfView = c.fov` and restore the saved FieldOfView on exit (and on `UI.layoutChanged`);
  (3) `LandView.setGridLines(true)` when a ghost appears, `(false)` on cancel / place; (4) optional follow view:
  `Land.focusCamera(level, Tuning, portrait, a.x, a.z, Land.FOV)` re-framed (eased) only when the ghost leaves the inner
  part of `Land.focusWindow(...)`, never on every cell; (5) the floor ray already uses `Grid.localToCell` and
  `World.plotOrigin`, so B needs nothing else there.
- **#4 (shop / catalog)**: eight pedestals as in section 6; SharedSpec:89. No aliases (your Boards keys by `ShopKey`).
- **#10 (World / effects)**: section 7 rows for World, HatchSequence, Signature; star pops and likes bubbles already use
  bounding boxes (fine).
- **#5-#7 (art)**: keep modelling to `FOOT = 7.4` at 8-stud scale: A fits the art at render time (a 7.4-wide model
  becomes 7.7 only if its reach is under 3.85 and its height band allows), B scales by 0.75. No re-export for either.
- **#12 / Fable (QA)**: section 7 QA rows; RunTests already runs LandSpec.

## 9. Recommendation

**Ship A.** It answers the complaint where it lives (gutters, loud checker, empty porch, uneven Build view) with no
change to anything a player owns, keeps every other system's stud numbers (avatar, street, cradles, effects, art
envelopes) as they are, and degrades safely: callers that never learn about FieldOfView or RenderScale still render
correctly. B makes the neighbourhood more compact but turns houses smaller than the avatar (cottage 0.91 avatar heights),
shrinks art detail by 25 % at play distance, and needs worker 10 to scale every effect offset, the hatch miniature and the
beacon; the Build view gains nothing over A (same screen sizes). If A still feels big after the captures, the next lever
is a smaller start area in cells (a game-design change to `Tuning.LAND`, out of scope), not a smaller cell.

### Before / after captures (QA worker)

Same fixture in every mode: `loadFixture(player, "maple_lane")` (3 x 3 block of cottages / oaks / bakery on cells
2..4 x 2..4, a flowerbed and a path), `assignPlot(player, 2)`; neighbours `fillPlot("Plot1", "busy_64")` and
`fillPlot("Plot3", "busy_64")` (every cell built: shows the gutters). Second set on `expanded_city` (land level 3).
Scriptable camera, FieldOfView 70 for V1-V3; frames 844 x 390 and 390 x 844 (Studio Device emulator custom sizes).
Plot-local -> world: Plot2 (top row) world = (lx, 1 + ly, -ROW_Z + lz); Plot5 (bottom, turned) world = (-lx, 1 + ly,
ROW_Z - lz). ROW_Z = 73 LEGACY, 69 A, 60 B.

| View | LEGACY (before) | A | B |
|---|---|---|---|
| V1 porch, normal play distance (12.5 behind the head at 20 deg, at the arrival spot) Plot2 world camera -> look | (-4.5, 10.78, -16.25) -> (-4.5, 6.5, -28) | (-3.5, 10.78, -16.25) -> (-3.5, 6.5, -28) | (-3.25, 10.78, -16.25) -> (-3.25, 6.5, -28) |
| V1 Plot5 | (4.5, 10.78, 16.25) -> (4.5, 6.5, 28) | (3.5, 10.78, 16.25) -> (3.5, 6.5, 28) | (3.25, 10.78, 16.25) -> (3.25, 6.5, 28) |
| V2 front row of the plot (head at plot-local (0, 5.5, HALF - 2)) Plot2 | (0, 10.78, -31.25) -> (0, 6.5, -43) | (0, 10.78, -27.25) -> (0, 6.5, -39) | (0, 10.78, -26.25) -> (0, 6.5, -38) |
| V3 street (opposite sidewalk) Plot2 | (0, 12, 19) -> (0, 1, -73) | (0, 12, 19) -> (0, 1, -69) | (0, 12, 19) -> (0, 1, -60) |
| Plot view L1 (plot-local offset -> target, fov) landscape | (0, 46, 40) -> (0, 0, 4), 70 | (0, 66, 46) -> (0, 0, 1), 55 (also the 70 table (0, 50, 36) -> (0, 0, 3)) | (0, 50, 35) -> (0, 0, 1), 55 |
| Plot view L1 portrait | (0, 90, 86) -> (0, 0, 19), 70 | (0, 122, 102) -> (0, 0, 20), 55 | (0, 90, 79) -> (0, 0, 19), 55 |
| Plot view L3 landscape / portrait | (0, 65, 43) -> (0, 0, -8) / (0, 98, 75) -> (0, 0, 2) | (0, 99, 54) -> (0, 0, -14) / (0, 130, 90) -> (0, 0, 3) | (0, 75, 39) -> (0, 0, -11) / (0, 95, 72) -> (0, 0, 8) |

What they should show: A: buildings visibly closer (0.3-0.8 gutters on the art), the checker barely there, the porch strip
a third shorter, the same street; B: the same as A in the Plot view, but in V1 / V2 the avatar is taller than the
cottages, neighbours closer together (plots 64 apart instead of 84), shorter street.

### What the lead does in Studio (build order)

1. Set `GRID_MODE` in `src/shared/Config.luau`; `tools/sync.py` + loader. **Restart the Studio session (or make sure the
   sync replaced the ModuleScripts)**: `require` in the command bar caches modules, and BuildWorld / BuildStreet now
   `require` `Shared.Grid`.
2. `BuildWorld({assets = false})`: expect `counts.gridMode` = the mode, `cell` 8 / 8 / 6, `rowZ` 73 / 69 / 60,
   `landParts` 294 (all modes), no "[HAC] BuildWorld" warning. Per plot 106 parts (57 + 49 land), six plots 636
   (free-build economy, 2026-11-12: five cradles per porch, 3 parts each; Cradles 1-3 keep x -1 / 0 / +1 gaps, 4 and 5
   at -2 / -3 gaps (left, clear of the entrance post's sight line); was 51 + 49 = 100 / 600 with three cradles).
3. `BuildStreet()`: `warnings` empty, `pedestals` 8, `partsByContainer` Street 250 / Shop 60 / Plaza 33 (LEGACY and A,
   total 343) or Street 238 / Shop 60 / Plaza 33 (B, total 331). Measured 2026-11-12 after the free-build shop (mode A):
   Street 250 / Shop 85 / Plaza 33, total 368, `warnings` empty.
4. `RunTests`: LandSpec (new "grid modes" block), SharedSpec (B fails `:89` until #4 changes it).
5. Play: captures above. Switching modes = repeat 1-5 (no save reset needed).

### Risks

- `Model:ScaleTo` on the 1 x 1 x 1 FileMesh parts: if it does not scale `SpecialMesh.Scale`, `Grid.fitModel` scales
  those meshes by hand (checked by comparing the mesh scale before / after) - not run.
- A's x1.4 cap makes small greens and placeholders much bigger (Oak 7.3 -> 10.2 tall, Flower Garden 1.4x); 0.3-stud
  gutters can make neighbouring roofs read as one mass from the Build view; Celestials are height-capped so they barely
  grow (1.02-1.05).
- Effects that position by stud offsets (Signature tracks, hatch miniature cap) are not scaled until #10 reads
  `RenderScale` / `Grid.ART_SCALE` (small in A, 25 % in B).
- FieldOfView 55 camera without #9 applying `c.fov` would look smaller than today (only if #9 passes `Land.FOV`).
- B: avatar taller than cottages; World beacon off the porch; plotAtCharacter zone; QA scripts with 8 / 64 / 73.

## 10. Not verified (nothing was run)

- No Luau executed or type-checked: Config, Grid, Land, LandSpec, PlotService, LandView, BuildWorld, BuildStreet were
  re-read by hand only (strict-mode warnings possible). LandSpec has not run.
- Model:ScaleTo behaviour on SpecialMesh FileMesh parts; RenderScale replication; the ghost path (worker 9's code).
- Camera numbers come from the Python projection model (FieldOfView, safe boxes); real HUD rectangles, the top-bar inset
  and real phones were not measured. Default-camera views (V1-V3) assume the 12.5-stud / 20-degree default.
- The new shop (46-wide body, 8 pedestals, 12 stripes), the moved planters and the B street were not built or looked at;
  the recipes' own `warnings` check is mirrored in Python only.
- Art bounds for the 12 Suburban buildings: no manifest yet (`art/export/suburban_v1/` is empty); the 7.4 envelope was used.
- The ground under B's / A's land (baseplate) was not checked.

## Appendix A: output (`python gridcheck.py <repo root>`, stdlib only)

```
== 1. art vs cell (footprint = max(w, d); 'gap' = cell - widest rotated footprint, i.e. the empty band between two
      identical neighbours; A: fit so max reach from the pivot = 7.7/2 (any rotation), <= x1.4, height <= rarity band;
      B: every model x0.75 on a 6-stud cell)
asset                          rar       w x d x h now      gap8 |   A f A foot   A h  gapA | B foot   B h  gapB
cozy_cottage                   Common    5.50x6.35x 6.09   1.65 | 1.132   7.19  6.90  0.81 |   4.76  4.57  1.24
oak_tree                       Common    5.37x4.63x 7.27   2.63 | 1.400   7.52 10.18  0.48 |   4.03  5.45  1.97
corner_bakery                  Common    6.10x6.40x 7.60   1.60 | 1.150   7.36  8.74  0.64 |   4.80  5.70  1.20
md_maple_bungalow              Rare      7.09x6.98x 5.59   0.91 | 1.075   7.62  6.01  0.38 |   5.32  4.19  0.68
md_corner_cafe                 Rare      6.90x6.90x 8.05   1.10 | 1.116   7.70  8.98  0.30 |   5.18  6.04  0.82
md_balcony_row                 Legendary 7.26x6.90x12.75   0.74 | 1.061   7.70 13.52  0.30 |   5.45  9.56  0.55
md_pocket_park                 Legendary 7.00x7.00x12.29   1.00 | 1.100   7.70 13.51  0.30 |   5.25  9.21  0.75
md_lantern_lofts               Mythic    7.10x7.10x16.95   0.90 | 1.085   7.70 18.38  0.30 |   5.32 12.71  0.68
md_skylight_market             Mythic    7.20x7.10x13.65   0.80 | 1.069   7.70 14.60  0.30 |   5.40 10.24  0.60
md_aurora_tower                Celestial 7.20x7.20x25.82   0.80 | 1.045   7.53 27.00  0.47 |   5.40 19.37  0.60
md_garden_spire                Celestial 7.24x7.29x26.40   0.71 | 1.023   7.45 27.00  0.55 |   5.46 19.80  0.54
ww_adobe_casita                Rare      6.25x6.10x 4.42   1.75 | 1.069   6.68  4.73  1.32 |   4.68  3.31  1.32
ww_general_store               Rare      7.05x6.62x 6.32   0.95 | 1.085   7.65  6.85  0.35 |   5.29  4.74  0.71
ww_pueblo_tower                Legendary 7.27x7.00x11.08   0.73 | 1.049   7.63 11.62  0.37 |   5.45  8.31  0.55
ww_soda_parlor                 Legendary 7.00x6.80x10.18   1.00 | 1.069   7.49 10.89  0.51 |   5.25  7.64  0.75
ww_goldwind_mill               Mythic    6.99x6.99x14.71   1.01 | 1.101   7.70 16.19  0.30 |   5.25 11.03  0.75
ww_sunset_depot                Mythic    7.25x6.80x14.77   0.75 | 1.062   7.70 15.69  0.30 |   5.44 11.08  0.56
ww_starfall_lodge              Celestial 7.35x7.20x22.83   0.65 | 1.048   7.70 23.92  0.30 |   5.51 17.12  0.49
ww_sunstone_observatory        Celestial 7.14x7.32x19.10   0.68 | 1.052   7.70 20.09  0.30 |   5.49 14.33  0.51
brick_rowhouse                 Common    5.20x5.50x 7.90   2.50 | 1.328   7.30 10.49  0.70 |   4.12  5.93  1.88
blue_townhouse                 Uncommon  5.00x5.30x 8.90   2.70 | 1.236   6.55 11.00  1.45 |   3.98  6.68  2.02
treehouse_flat                 Uncommon  5.60x5.90x 7.40   2.10 | 1.242   7.33  9.19  0.67 |   4.43  5.55  1.57
clocktower_manor               Rare      5.60x5.90x12.70   2.10 | 1.000   5.90 12.70  2.10 |   4.43  9.52  1.57
flower_garden                  Common    3.60x3.60x 4.17   4.40 | 1.400   5.04  5.84  2.96 |   2.70  3.13  3.30
lily_pond                      Uncommon  4.40x4.40x 4.47   3.60 | 1.400   6.16  6.26  1.84 |   3.30  3.35  2.70
topiary_arch                   Uncommon  4.60x4.60x 6.45   3.40 | 1.400   6.44  9.03  1.56 |   3.45  4.84  2.55
rainbow_fountain               Rare      5.00x5.00x 8.90   3.00 | 1.236   6.18 11.00  1.82 |   3.75  6.68  2.25
fruit_stand                    Common    6.40x6.60x 3.90   1.40 | 1.069   7.06  4.17  0.94 |   4.95  2.92  1.05
book_nook                      Uncommon  5.80x6.00x 5.50   2.00 | 1.167   7.00  6.42  1.00 |   4.50  4.12  1.50
ice_cream_parlor               Uncommon  6.40x6.60x 5.10   1.40 | 1.069   7.06  5.45  0.94 |   4.95  3.82  1.05
grand_market_hall              Rare      6.80x7.00x 9.80   1.00 | 1.013   7.09  9.93  0.91 |   5.25  7.35  0.75
(server placeholder box)       Common    6.00x6.00x 5.00   2.00 | 1.283   7.70  6.42  0.30 |   4.50  3.75  1.50
(suburban envelope, contract)  Mythic    7.40x7.40x19.00   0.60 | 1.000   7.40 19.00  0.60 |   5.55 14.25  0.45
decor path                     -         7.60x7.60x 0.15   0.40 | 1.013   7.70  0.15  0.30 |   5.70  0.11  0.30
decor hedge                    -         6.50x2.00x 2.40   1.50 | 1.185   7.70  2.84  0.30 |   4.88  1.80  1.12
decor flowerbed                -         5.00x3.00x 1.70   3.00 | 1.250   6.25  2.12  1.75 |   3.75  1.27  2.25
decor bench                    -         4.00x1.40x 2.80   4.00 | 1.250   5.00  3.50  3.00 |   3.00  2.10  3.00
decor lamp_post                -         1.30x1.30x 6.05   6.70 | 1.250   1.62  7.56  6.38 |   0.98  4.54  5.03
buildings gap now: min 0.60 median 1.10 max 4.40 studs (cell 8; gap/cell median 14%); gap in avatar widths median 0.55
buildings gap A: min 0.30 median 0.55 max 2.96 studs (cell 8; gap/cell median 7%); gap in avatar widths median 0.27
buildings gap B: min 0.45 median 0.82 max 3.30 studs (cell 6; gap/cell median 14%); gap in avatar widths median 0.41
avatar 5 x 2 vs mode now: cell = 4.0 avatar widths, 1.60 avatar heights; Cozy Cottage 6.09 tall = 1.22 avatars; Celestial cap 27.00 tall; plot 64 studs = 4.0 s walk at 16 studs/s
avatar 5 x 2 vs mode A: cell = 4.0 avatar widths, 1.60 avatar heights; Cozy Cottage 6.90 tall = 1.38 avatars; Celestial cap 27.00 tall; plot 64 studs = 4.0 s walk at 16 studs/s
avatar 5 x 2 vs mode B: cell = 3.0 avatar widths, 1.20 avatar heights; Cozy Cottage 4.57 tall = 0.91 avatars; Celestial cap 20.25 tall; plot 48 studs = 3.0 s walk at 16 studs/s
largest contract footprint 7.4 (Suburban envelope): A 7.70 on 8 (gap 0.30); B 5.55 on 6 (gap 0.45)

== 2. map check: every land level x every slot (both row orientations) x both modes
-- mode A: cell 8, plot 64, half 32.0, porch 10, row z +-69.0, porch end |z| 27.0, columns (-84, 0, 84), street x (-150, 150), crossings x (-138, -42.0, 42.0)
P1 (top, entrance +Z): L1 x-116..-52 z-101..-37 near own_frontpath 10.0 | L2 x-116..-52 z-117..-37 near own_frontpath 10.0 | L3 x-116..-52 z-133..-37 near own_frontpath 10.0 | L4 x-124..-44 z-133..-37 near land_max_P2 4.0 | L5 x-124..-44 z-157..-37 near land_max_P2 4.0
P2 (top, entrance +Z): L1 x-32..32 z-101..-37 near own_frontpath 10.0 | L2 x-32..32 z-117..-37 near own_frontpath 10.0 | L3 x-32..32 z-133..-37 near own_frontpath 10.0 | L4 x-40..40 z-133..-37 near land_max_P1 4.0 | L5 x-40..40 z-157..-37 near land_max_P1 4.0
P3 (top, entrance +Z): L1 x52..116 z-101..-37 near own_frontpath 10.0 | L2 x52..116 z-117..-37 near own_frontpath 10.0 | L3 x52..116 z-133..-37 near own_frontpath 10.0 | L4 x44..124 z-133..-37 near land_max_P2 4.0 | L5 x44..124 z-157..-37 near land_max_P2 4.0
P4 (bottom, turned 180): L1 x-116..-52 z37..101 near own_frontpath 10.0 | L2 x-116..-52 z37..117 near own_frontpath 10.0 | L3 x-116..-52 z37..133 near own_frontpath 10.0 | L4 x-124..-44 z37..133 near land_max_P5 4.0 | L5 x-124..-44 z37..157 near land_max_P5 4.0
P5 (bottom, turned 180): L1 x-32..32 z37..101 near own_frontpath 10.0 | L2 x-32..32 z37..117 near own_frontpath 10.0 | L3 x-32..32 z37..133 near own_frontpath 10.0 | L4 x-40..40 z37..133 near land_max_P4 4.0 | L5 x-40..40 z37..157 near land_max_P4 4.0
P6 (bottom, turned 180): L1 x52..116 z37..101 near own_frontpath 10.0 | L2 x52..116 z37..117 near own_frontpath 10.0 | L3 x52..116 z37..133 near own_frontpath 10.0 | L4 x44..124 z37..133 near land_max_P5 4.0 | L5 x44..124 z37..157 near land_max_P5 4.0
   neighbour gaps, fully expanded land (P1|P2, P2|P3, P4|P5, P5|P6): [4.0, 4.0, 4.0, 4.0]; rows apart (porch to porch, through the street): 74.0
   P1 max land: shop 35.7, shop plaza 29.5, lb plaza 203.0, east landing 194.5, sidewalk 14.0
   P2 max land: shop 117.8, shop plaza 110.9, lb plaza 119.7, east landing 110.9, sidewalk 14.0
   P3 max land: shop 201.5, shop plaza 194.5, lb plaza 39.4, east landing 29.5, sidewalk 14.0
   P4 max land: shop 35.7, shop plaza 29.5, lb plaza 203.0, east landing 194.5, sidewalk 14.0
   P5 max land: shop 117.8, shop plaza 110.9, lb plaza 119.7, east landing 110.9, sidewalk 14.0
   P6 max land: shop 201.5, shop plaza 194.5, lb plaza 39.4, east landing 29.5, sidewalk 14.0
   front paths: every path runs porch end (|z| 27.0) -> sidewalk outer edge (|z| 23), x = column +- 2: OK
   props within 6 of a floor+porch / on a crossing / blocking a front path: none
-- mode B: cell 6, plot 48, half 24.0, porch 9, row z +-60.0, porch end |z| 27.0, columns (-64, 0, 64), street x (-120, 120), crossings x (-108, -32.0, 32.0)
P1 (top, entrance +Z): L1 x-88..-40 z-84..-36 near own_frontpath 9.0 | L2 x-88..-40 z-96..-36 near own_frontpath 9.0 | L3 x-88..-40 z-108..-36 near own_frontpath 9.0 | L4 x-94..-34 z-108..-36 near land_max_P2 4.0 | L5 x-94..-34 z-126..-36 near land_max_P2 4.0
P2 (top, entrance +Z): L1 x-24..24 z-84..-36 near own_frontpath 9.0 | L2 x-24..24 z-96..-36 near own_frontpath 9.0 | L3 x-24..24 z-108..-36 near own_frontpath 9.0 | L4 x-30..30 z-108..-36 near land_max_P1 4.0 | L5 x-30..30 z-126..-36 near land_max_P1 4.0
P3 (top, entrance +Z): L1 x40..88 z-84..-36 near own_frontpath 9.0 | L2 x40..88 z-96..-36 near own_frontpath 9.0 | L3 x40..88 z-108..-36 near own_frontpath 9.0 | L4 x34..94 z-108..-36 near land_max_P2 4.0 | L5 x34..94 z-126..-36 near land_max_P2 4.0
P4 (bottom, turned 180): L1 x-88..-40 z36..84 near own_frontpath 9.0 | L2 x-88..-40 z36..96 near own_frontpath 9.0 | L3 x-88..-40 z36..108 near own_frontpath 9.0 | L4 x-94..-34 z36..108 near land_max_P5 4.0 | L5 x-94..-34 z36..126 near land_max_P5 4.0
P5 (bottom, turned 180): L1 x-24..24 z36..84 near own_frontpath 9.0 | L2 x-24..24 z36..96 near own_frontpath 9.0 | L3 x-24..24 z36..108 near own_frontpath 9.0 | L4 x-30..30 z36..108 near land_max_P4 4.0 | L5 x-30..30 z36..126 near land_max_P4 4.0
P6 (bottom, turned 180): L1 x40..88 z36..84 near own_frontpath 9.0 | L2 x40..88 z36..96 near own_frontpath 9.0 | L3 x40..88 z36..108 near own_frontpath 9.0 | L4 x34..94 z36..108 near land_max_P5 4.0 | L5 x34..94 z36..126 near land_max_P5 4.0
   neighbour gaps, fully expanded land (P1|P2, P2|P3, P4|P5, P5|P6): [4.0, 4.0, 4.0, 4.0]; rows apart (porch to porch, through the street): 72.0
   P1 max land: shop 35.3, shop plaza 29.1, lb plaza 163.1, east landing 154.5, sidewalk 13.0
   P2 max land: shop 97.8, shop plaza 90.9, lb plaza 99.8, east landing 90.9, sidewalk 13.0
   P3 max land: shop 161.5, shop plaza 154.5, lb plaza 38.9, east landing 29.1, sidewalk 13.0
   P4 max land: shop 35.3, shop plaza 29.1, lb plaza 163.1, east landing 154.5, sidewalk 13.0
   P5 max land: shop 97.8, shop plaza 90.9, lb plaza 99.8, east landing 90.9, sidewalk 13.0
   P6 max land: shop 161.5, shop plaza 154.5, lb plaza 38.9, east landing 29.1, sidewalk 13.0
   front paths: every path runs porch end (|z| 27.0) -> sidewalk outer edge (|z| 23), x = column +- 2: OK
   props within 6 of a floor+porch / on a crossing / blocking a front path: none
ALL LEVELS FIT IN BOTH MODES: True

== 3. Build / Plot view camera per land level (plot-local offset -> target; FieldOfView; safe boxes 844x390 x24..820 y90..350,
      390x844 x10..380 y150..700); 'cell px' = sqrt(w*h) of the smallest .. largest unlocked cell on screen
now L1: land (0, 46, 40)->(0, 0, 4) fov70 d 58.4 x205..639 y 97..344 cell 22-51px | port (0, 90, 86)->(0, 0, 19) fov70 d112.2 x 10..380 y249..482 cell 27-41px
now L2: land (0, 54, 41)->(0, 0, -2) fov70 d 69.0 x236..608 y 92..350 cell 17-45px | port (0, 94, 81)->(0, 0, 12) fov70 d116.6 x 11..379 y230..515 cell 25-42px
now L3: land (0, 65, 43)->(0, 0, -8) fov70 d 82.6 x268..576 y 90..346 cell 14-38px | port (0, 98, 75)->(0, 0, 2) fov70 d122.2 x 10..380 y225..561 cell 24-43px
now L4: land (0, 65, 43)->(0, 0, -8) fov70 d 82.6 x230..614 y 90..346 cell 14-38px | port (0, 119, 91)->(0, 0, 3) fov70 d148.0 x 11..379 y249..529 cell 21-34px
now L5: land (0, 81, 46)->(0, 0, -18) fov70 d103.2 x268..576 y 91..346 cell 11-31px | port (0, 125, 82)->(0, 0, -10) fov70 d155.2 x 10..380 y234..578 cell 19-35px
A   L1: land (0, 50, 36)->(0, 0, 3) fov70 d 59.9 x219..625 y 92..348 cell 23-49px | port (0, 93, 81)->(0, 0, 18) fov70 d112.3 x 10..380 y244..489 cell 28-42px
A   L2: land (0, 61, 38)->(0, 0, -4) fov70 d 74.1 x256..588 y 93..349 cell 18-41px | port (0, 96, 76)->(0, 0, 12) fov70 d115.4 x 10..380 y220..518 cell 26-43px
A   L3: land (0, 73, 39)->(0, 0, -11) fov70 d 88.5 x283..561 y 92..349 cell 15-35px | port (0, 100, 71)->(0, 0, 3) fov70 d120.9 x 11..379 y211..560 cell 24-43px
A   L4: land (0, 73, 39)->(0, 0, -11) fov70 d 88.5 x248..596 y 92..349 cell 15-35px | port (0, 121, 86)->(0, 0, 4) fov70 d146.2 x 10..380 y238..529 cell 21-34px
A   L5: land (0, 91, 41)->(0, 0, -21) fov70 d110.1 x283..561 y 91..347 cell 12-28px | port (0, 127, 77)->(0, 0, -9) fov70 d153.4 x 10..380 y223..579 cell 20-35px
A   L1: land (0, 66, 46)->(0, 0, 1) fov55 d 79.9 x230..614 y 91..349 cell 26-46px | port (0, 122, 102)->(0, 0, 20) fov55 d147.0 x 10..380 y223..480 cell 31-42px
A   L2: land (0, 83, 49)->(0, 0, -7) fov55 d100.1 x269..575 y 92..350 cell 20-37px | port (0, 126, 96)->(0, 0, 11) fov55 d152.0 x 10..380 y208..523 cell 29-42px
A   L3: land (0, 99, 54)->(0, 0, -14) fov55 d120.1 x295..549 y 91..346 cell 17-31px | port (0, 130, 90)->(0, 0, 3) fov55 d156.4 x 10..380 y189..561 cell 28-43px
A   L4: land (0, 99, 54)->(0, 0, -14) fov55 d120.1 x263..581 y 91..346 cell 17-31px | port (0, 159, 110)->(0, 0, 3) fov55 d191.7 x 10..380 y225..533 cell 24-34px
A   L5: land (0, 124, 58)->(0, 0, -26) fov55 d149.8 x294..550 y 91..348 cell 13-25px | port (0, 164, 103)->(0, 0, -8) fov55 d198.0 x 10..380 y201..575 cell 22-35px
B   L1: land (0, 36, 28)->(0, 0, 3) fov70 d 43.8 x212..632 y 91..346 cell 23-50px | port (0, 67, 65)->(0, 0, 20) fov70 d 80.7 x 11..379 y213..448 cell 28-41px
B   L2: land (0, 46, 28)->(0, 0, -3) fov70 d 55.5 x256..588 y 92..349 cell 18-41px | port (0, 70, 60)->(0, 0, 14) fov70 d 83.8 x 10..380 y196..486 cell 26-42px
B   L3: land (0, 55, 29)->(0, 0, -8) fov70 d 66.3 x284..560 y 91..348 cell 15-34px | port (0, 73, 56)->(0, 0, 7) fov70 d 87.9 x 11..379 y190..530 cell 24-43px
B   L4: land (0, 55, 29)->(0, 0, -8) fov70 d 66.3 x249..595 y 91..348 cell 15-34px | port (0, 89, 67)->(0, 0, 7) fov70 d107.3 x 10..380 y223..509 cell 21-34px
B   L5: land (0, 68, 30)->(0, 0, -16) fov70 d 82.1 x282..562 y 90..350 cell 12-28px | port (0, 93, 61)->(0, 0, -2) fov70 d112.3 x 10..380 y207..555 cell 20-35px
B   L1: land (0, 50, 35)->(0, 0, 1) fov55 d 60.5 x233..611 y 91..345 cell 25-45px | port (0, 90, 79)->(0, 0, 19) fov55 d108.2 x 10..380 y202..454 cell 31-41px
B   L2: land (0, 62, 37)->(0, 0, -5) fov55 d 74.9 x269..575 y 91..348 cell 20-37px | port (0, 92, 76)->(0, 0, 14) fov55 d110.9 x 10..380 y180..486 cell 29-42px
B   L3: land (0, 75, 39)->(0, 0, -11) fov55 d 90.1 x295..549 y 91..349 cell 17-31px | port (0, 95, 72)->(0, 0, 8) fov55 d114.5 x 11..379 y164..524 cell 27-42px
B   L4: land (0, 75, 39)->(0, 0, -11) fov55 d 90.1 x263..581 y 91..349 cell 17-31px | port (0, 117, 86)->(0, 0, 7) fov55 d141.2 x 10..380 y207..509 cell 24-34px
B   L5: land (0, 94, 43)->(0, 0, -20) fov55 d113.2 x295..549 y 92..349 cell 13-25px | port (0, 121, 80)->(0, 0, -2) fov55 d146.2 x 10..380 y186..555 cell 22-35px
(every A/B camera also frames the area at FieldOfView 70 from the same spot: a client that ignores `fov` degrades to smaller, never cut)

-- focus window (Land.focusCamera, for #9's optional follow mode): window cols x rows, worst cell px at the top level
   A landscape: window 8x6 -> camera distance 60, cells 34-59 px (vs whole L5 above)
   A portrait: window 7x8 -> camera distance 130, cells 34-48 px (vs whole L5 above)
   B landscape: window 8x6 -> camera distance 46, cells 33-58 px (vs whole L5 above)
   B portrait: window 7x8 -> camera distance 94, cells 34-47 px (vs whole L5 above)

== 4. a 1x1 Celestial (27 studs at A; 20.25 at B) vs the Build view camera
   A L1 land: camera y 66 (tower top 27.00, clearance 39.0); pitch 56 deg; a tower on front-middle cell (3,7) hides 4 cell centres; shadow depth 2.3 cells
   A L1 port: camera y 122 (tower top 27.00, clearance 95.0); pitch 56 deg; a tower on front-middle cell (3,7) hides 3 cell centres; shadow depth 2.3 cells
   A L5 land: camera y 124 (tower top 27.00, clearance 97.0); pitch 56 deg; a tower on front-middle cell (3,7) hides 1 cell centres; shadow depth 2.3 cells
   A L5 port: camera y 164 (tower top 27.00, clearance 137.0); pitch 56 deg; a tower on front-middle cell (3,7) hides 2 cell centres; shadow depth 2.3 cells
   B L1 land: camera y 50 (tower top 20.25, clearance 29.8); pitch 56 deg; a tower on front-middle cell (3,7) hides 4 cell centres; shadow depth 2.3 cells
   B L1 port: camera y 90 (tower top 20.25, clearance 69.8); pitch 56 deg; a tower on front-middle cell (3,7) hides 3 cell centres; shadow depth 2.2 cells
   B L5 land: camera y 94 (tower top 20.25, clearance 73.8); pitch 56 deg; a tower on front-middle cell (3,7) hides 1 cell centres; shadow depth 2.3 cells
   B L5 port: camera y 121 (tower top 20.25, clearance 100.8); pitch 56 deg; a tower on front-middle cell (3,7) hides 2 cell centres; shadow depth 2.3 cells

== 5. normal play distance (Roblox default follow camera: 12.5 studs from the head, ~20 deg down) in plot-local studs
   now: porch arrival (-4.5, 45.0); V1 'porch' camera (-4.5, 9.78, 56.75) -> head (-4.5, 5.5, 45.0); V2 'in the plot' camera (-4.0, 9.78, 15.75) -> (-4.0, 5.5, 4.0); at 12.5 studs one cell = 178 px tall-equivalent on 844x390, 386 px on 390x844
   A: porch arrival (-3.5, 41.0); V1 'porch' camera (-3.5, 9.78, 52.75) -> head (-3.5, 5.5, 41.0); V2 'in the plot' camera (-4.0, 9.78, 15.75) -> (-4.0, 5.5, 4.0); at 12.5 studs one cell = 178 px tall-equivalent on 844x390, 386 px on 390x844
   B: porch arrival (-3.25, 32.0); V1 'porch' camera (-3.25, 9.78, 43.75) -> head (-3.25, 5.5, 32.0); V2 'in the plot' camera (-3.0, 9.78, 14.75) -> (-3.0, 5.5, 3.0); at 12.5 studs one cell = 134 px tall-equivalent on 844x390, 289 px on 390x844

== 6. checker contrast (WCAG luminance ratio; 1.00 = invisible) and the placing grid lines
   LEGACY: open ground/tile 1.194, locked ground/tile 1.156, open vs locked ground 1.241
   A/B: open ground/tile 1.080, locked ground/tile 1.074, open vs locked ground 1.241
   A/B grid line (92, 160, 72) vs ground 1.63 (drawn only while placing, 0.14 wide, 45% transparent)

-- entrance post vs the porch camera sight line to Cradle 3 (crossing x at the post's z; plate spans x 2.4..7.6)
   now: camera z 56.75, post z 49.0, line crosses x 0.80 (clear if < 2.4)
   A: camera z 52.75, post z 45.0, line crosses x 1.36 (clear if < 2.4)
   B: camera z 43.75, post z 36.0, line crosses x 1.55 (clear if < 2.4)

-- expected part counts (BuildStreet partsByContainer / BuildWorld counts.landParts)
   A: Street 250 (dashes 52), Shop 60 (8 pedestals + 8 plates, 12 awning stripes), Plaza 33, total 343 of 600; per plot 57 + land 49 = 106, six plots 636 (landParts 294; five cradles since the free-build economy); LEGACY = A
   B: Street 238 (dashes 40), Shop 60 (8 pedestals + 8 plates, 12 awning stripes), Plaza 33, total 331 of 600; per plot 57 + land 49 = 106, six plots 636 (landParts 294; five cradles since the free-build economy); LEGACY = A
```

## Appendix B: the script (gridcheck.py)

```python
# Hatch a City: plot-grid check for GRID_MODE "A" (8-stud cells, art fit) and "B" (6-stud cells, art x0.75).
# Mirrors src/shared/Config.luau GRID_MODES, src/shared/Grid.luau (fitFactor), src/shared/Land.luau (camera fit),
# studio/BuildWorld.luau and studio/BuildStreet.luau (worker 8). Stdlib only. Run: python gridcheck.py
import json, math, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
LAND = [(0, (0, 7, 0, 7)), (2500, (0, 7, -2, 7)), (20000, (0, 7, -4, 7)), (80000, (-1, 8, -4, 7)), (250000, (-1, 8, -7, 7))]
N = 8
SIDEWALK_OUTER = 23  # |z| of the sidewalk's outer edge (BuildStreet, both modes)
AVATAR_H, AVATAR_W = 5.0, 2.0

# ---- Config.GRID_MODES (keep in step with src/shared/Config.luau) ----
MODES = {
    "now": dict(cell=8, art="none", porch=14, path=4, gap=9, lip=2, columns=(-84, 0, 84), street=(-150, 150),
                pitchL=math.atan2(46, 36), pitchP=math.atan2(84, 62), fov=70),
    "A": dict(cell=8, art="fit", fit=7.7, maxUp=1.4, decorFit=7.7, decorMaxUp=1.25, porch=10, path=4, gap=7, lip=1,
              columns=(-84, 0, 84), street=(-150, 150), pitchL=math.radians(56), pitchP=math.radians(56), fov=55),
    "B": dict(cell=6, art="scale", scale=0.75, porch=9, path=4, gap=6.5, lip=1,
              columns=(-64, 0, 64), street=(-120, 120), pitchL=math.radians(56), pitchP=math.radians(56), fov=55),
}
for m in MODES.values():
    m["half"] = N * m["cell"] / 2
    m["rowZ"] = SIDEWALK_OUTER + m["path"] + m["porch"] + m["half"]
    m["porchEnd"] = m["rowZ"] - m["half"] - m["porch"]

MAX_H = {"Common": 11, "Uncommon": 11, "Rare": 11, "Legendary": 15, "Mythic": 19, "Celestial": 27}

# ---------------------------------------------------------------- 1. assets (bounds from the manifests + placeholders)
def load_assets():
    out = []
    def mf(path):
        p = os.path.join(ROOT, path)
        return json.load(open(p)) if os.path.exists(p) else None
    split = mf("art/export/rbxmesh_split/manifest.json")
    if split:
        for k in ("cozy_cottage", "oak_tree", "corner_bakery"):
            a = split["assets"][k]
            out.append((k, "blender", "Common", a["bbox_min"], a["bbox_max"]))
    for f in ("art/export/modern_v1/manifest.json", "art/export/wildwest_v1/manifest.json"):
        m = mf(f)
        if m:
            for k, v in m["buildings"].items():
                out.append((k, "blender", v["rarity"], v["bbox"][0], v["bbox"][1]))
    # classic placeholders (studio/BuildWorld.luau home/green/shop builders), approximate visible bounds
    def home(i, w, h, rar, star=False):
        r = (w + 0.6) / 2
        top = h + 2.4 + (2.3 if star else 0)
        out.append((i, "placeholder", rar, [-r, 0, -r], [r, top, max(r, w / 2 + 0.6)]))
    def green(i, th, cr, rar, star=False):
        r = max(cr / 2, 1.7)
        top = th + cr * 0.88 + (2.3 if star else 0)
        out.append((i, "placeholder", rar, [-r, 0, -r], [r, top, r]))
    def shop(i, h, w, rar, star=False):
        r = (w + 0.4) / 2
        out.append((i, "placeholder", rar, [-r, 0, -w / 2], [r, h + 0.5 + (2.3 if star else 0), w / 2 + 0.6]))
    home("brick_rowhouse", 4.6, 5.5, "Common"); home("blue_townhouse", 4.4, 6.5, "Uncommon")
    home("treehouse_flat", 5, 5, "Uncommon"); home("clocktower_manor", 5, 8, "Rare", True)
    green("flower_garden", 1, 3.6, "Common"); green("lily_pond", 0.6, 4.4, "Uncommon")
    green("topiary_arch", 2.4, 4.6, "Uncommon"); green("rainbow_fountain", 2.2, 5, "Rare", True)
    shop("fruit_stand", 3.4, 6, "Common"); shop("book_nook", 5, 5.4, "Uncommon")
    shop("ice_cream_parlor", 4.6, 6, "Uncommon"); shop("grand_market_hall", 7, 6.4, "Rare", True)
    out.append(("(server placeholder box)", "placeholder", "Common", [-3, 0, -3], [3, 5, 3]))
    out.append(("(suburban envelope, contract)", "contract", "Mythic", [-3.7, 0, -3.7], [3.7, 19, 3.7]))
    decor = [("path", [-3.8, 0, -3.8], [3.8, 0.15, 3.8]), ("hedge", [-3.25, 0, -1], [3.25, 2.4, 1]),
             ("flowerbed", [-2.5, 0, -1.5], [2.5, 1.7, 1.5]), ("bench", [-2, 0, -0.7], [2, 2.8, 0.7]),
             ("lamp_post", [-0.65, 0, -0.65], [0.65, 6.05, 0.65])]
    return out, decor

def factor(mode, lo, hi, kind, maxH=None):
    m = MODES[mode]
    if m["art"] == "scale":
        return m["scale"]
    if m["art"] != "fit":
        return 1.0
    reach = max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2]))  # any rotation stays inside the centred square
    fit, up = (m["fit"], m["maxUp"]) if kind == "building" else (m["decorFit"], m["decorMaxUp"])
    f = min((fit / 2) / reach, up) if reach > 0 else 1.0
    f = max(f, 1.0)  # A never shrinks art
    if maxH:
        h = hi[1] - lo[1]
        if h * f > maxH:
            f = max(1.0, maxH / h)
    return f

assets, decor = load_assets()
print("== 1. art vs cell (footprint = max(w, d); 'gap' = cell - widest rotated footprint, i.e. the empty band between two")
print("      identical neighbours; A: fit so max reach from the pivot = 7.7/2 (any rotation), <= x1.4, height <= rarity band;")
print("      B: every model x0.75 on a 6-stud cell)")
print(f"{'asset':30s} {'rar':9s} {'w x d x h now':17s} {'gap8':>5s} | {'A f':>5s} {'A foot':>6s} {'A h':>5s} {'gapA':>5s} | {'B foot':>6s} {'B h':>5s} {'gapB':>5s}")
gaps = {"now": [], "A": [], "B": []}
for (k, src, rar, lo, hi) in assets:
    w, d, h = hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]
    reach = max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2]))
    fa = factor("A", lo, hi, "building", MAX_H[rar])
    fb = factor("B", lo, hi, "building", MAX_H[rar])
    g0 = 8 - max(w, d); ga = 8 - max(w, d) * fa; gb = 6 - max(w, d) * fb
    gaps["now"].append(g0); gaps["A"].append(ga); gaps["B"].append(gb)
    flag = "" if 2 * reach * fa <= 7.7 + 1e-6 or MODES["A"]["art"] != "fit" else " OVER"
    print(f"{k:30s} {rar:9s} {w:4.2f}x{d:4.2f}x{h:5.2f}  {g0:5.2f} | {fa:5.3f} {max(w, d) * fa:6.2f} {h * fa:5.2f} {ga:5.2f} | {max(w, d) * fb:6.2f} {h * fb:5.2f} {gb:5.2f}{flag}")
for (k, lo, hi) in decor:
    w, d, h = hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]
    fa = factor("A", lo, hi, "decor"); fb = factor("B", lo, hi, "decor")
    print(f"{'decor ' + k:30s} {'-':9s} {w:4.2f}x{d:4.2f}x{h:5.2f}  {8 - max(w, d):5.2f} | {fa:5.3f} {max(w, d) * fa:6.2f} {h * fa:5.2f} {8 - max(w, d) * fa:5.2f} | {max(w, d) * fb:6.2f} {h * fb:5.2f} {6 - max(w, d) * fb:5.2f}")
for k in ("now", "A", "B"):
    g = sorted(gaps[k]); cell = MODES[k]["cell"]
    print(f"buildings gap {k}: min {g[0]:.2f} median {g[len(g) // 2]:.2f} max {g[-1]:.2f} studs (cell {cell}; gap/cell median {g[len(g) // 2] / cell:.0%}); "
          f"gap in avatar widths median {g[len(g) // 2] / AVATAR_W:.2f}")
for k in ("now", "A", "B"):
    m = MODES[k]; cell = m["cell"]
    cot = [a for a in assets if a[0] == "cozy_cottage"][0]
    f = factor(k, cot[3], cot[4], "building", 11)
    print(f"avatar 5 x 2 vs mode {k}: cell = {cell / AVATAR_W:.1f} avatar widths, {cell / AVATAR_H:.2f} avatar heights; "
          f"Cozy Cottage {6.09 * f:.2f} tall = {6.09 * f / AVATAR_H:.2f} avatars; Celestial cap {27 * (m.get('scale', 1)):.2f} tall; "
          f"plot {N * cell} studs = {N * cell / 16:.1f} s walk at 16 studs/s")
largest = 7.4
print(f"largest contract footprint 7.4 (Suburban envelope): A {largest * factor('A', [-3.7, 0, -3.7], [3.7, 8, 3.7], 'building', 19):.2f} on 8 "
      f"(gap {8 - largest * factor('A', [-3.7, 0, -3.7], [3.7, 8, 3.7], 'building', 19):.2f}); B {largest * 0.75:.2f} on 6 (gap {6 - largest * 0.75:.2f})")

# ---------------------------------------------------------------- 2. map check
def street_layout(mode):
    m = MODES[mode]
    x0, x1 = m["street"]
    c = m["columns"]
    S = {}
    S["road"] = (x0, x1, -15, 15)
    S["sidewalk_N"] = (x0, x1, -23, -15)
    S["sidewalk_S"] = (x0, x1, 15, 23)
    S["east_landing"] = (x1, x1 + 8, -23, 23)
    front = x0 - 7
    S["shop_body"] = (front - 22 - 0.4, front, -23.4, 23.4)  # cornice included; 8 pedestals live on the counter
    S["shop_counter_pedestals"] = (front, front + 2.3, -16.3, 16.3)
    S["shop_awning"] = (front, front + 4.1, -16.5, 16.5)
    S["shop_plaza"] = (front, x0, -23, 23)
    S["lb_plaza"] = (x1 + 8, x1 + 42, -17, 17)
    cw = (x0 + 12, (c[0] + c[1]) / 2, (c[1] + c[2]) / 2)
    for i, cx in enumerate(cw):
        S[f"crossing_{i}"] = (cx - 4, cx + 4, -23, 23)
    return S, cw

def plot_obs(mode, slot):
    m = MODES[mode]
    out = {}
    H, P = m["half"], m["porch"]
    out["porch"] = (-H, H, H, H + P)
    out["frontpath"] = (-2, 2, H + P, H + P + m["path"])
    out["post"] = (5 - 2.6, 5 + 2.6, H + P + 3 - 1.55, H + P + 3 + 1.55)
    out["border"] = (-H - m["lip"], H + m["lip"], -H - m["lip"], H + P + m["lip"])
    return out

def slots(mode):
    m = MODES[mode]
    s = []
    for row, sign in ((0, -1), (1, 1)):
        for i, cx in enumerate(m["columns"]):
            s.append((row * 3 + i + 1, cx, sign * m["rowZ"], 0 if sign < 0 else 180))
    return s

def local_rect(mode, b):
    m = MODES[mode]; C, H = m["cell"], m["half"]
    return (b[0] * C - H, (b[1] + 1) * C - H, b[2] * C - H, (b[3] + 1) * C - H)

def to_world(slot, lx, lz):
    _, cx, cz, rot = slot
    return (cx + lx, cz + lz) if rot == 0 else (cx - lx, cz - lz)

def world_rect(slot, lr):
    a = to_world(slot, lr[0], lr[2]); b = to_world(slot, lr[1], lr[3])
    return (min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]))

def sep(a, b):
    dx = max(b[0] - a[1], a[0] - b[1]); dz = max(b[2] - a[3], a[2] - b[3])
    if dx < 0 and dz < 0:
        return max(dx, dz)
    return math.hypot(max(dx, 0), max(dz, 0))

def props(mode):
    # sidewalk / median props (x, z, half-size) from BuildStreet LAYOUT for the mode
    if mode == "B":
        trees = [(-88, 0), (-56, 0), (16, 0), (56, 0), (96, 0), (-117, -21.5), (110, -21.5), (110, 21.5)]
        lamps = [(-96, -16.5), (-48, -16.5), (19, -16.5), (83, -16.5), (-83, 16.5), (-19, 16.5), (48, 16.5), (96, 16.5), (-123.5, -19.5), (-123.5, 19.5), (159.5, -15.5), (159.5, 15.5)]
        planters = [(-116, 0), (-72, 0), (0, 0), (76, 0), (-125.5, -21), (-125.5, 21), (131, -15), (131, 15)]
        benches = [(-100, -21.6), (-100, 21.6), (143, -14.5), (143, 14.5)]
    else:
        trees = [(-110, 0), (-70, 0), (20, 0), (70, 0), (120, 0), (-147, -21.5), (138, -21.5), (138, 21.5)]
        lamps = [(-120, -16.5), (-60, -16.5), (24, -16.5), (104, -16.5), (-104, 16.5), (-24, 16.5), (60, 16.5), (120, 16.5), (-153.5, -19.5), (-153.5, 19.5), (189.5, -15.5), (189.5, 15.5)]
        planters = [(-146, 0), (-90, 0), (0, 0), (95, 0), (-155.5, -21), (-155.5, 21), (161, -15), (161, 15)]
        benches = [(-128, -21.6), (-128, 21.6), (173, -14.5), (173, 14.5)]
    out = {}
    for i, (x, z) in enumerate(trees): out[f"tree{i + 1}"] = (x - 2.5, x + 2.5, z - 2.5, z + 2.5)
    for i, (x, z) in enumerate(lamps): out[f"lamp{i + 1}"] = (x - 0.7, x + 0.7, z - 0.7, z + 0.7)
    for i, (x, z) in enumerate(planters): out[f"planter{i + 1}"] = (x - 2, x + 2, z - 2, z + 2)
    for i, (x, z) in enumerate(benches): out[f"bench{i + 1}"] = (x - 2, x + 2, z - 0.8, z + 0.8)
    return out

print("\n== 2. map check: every land level x every slot (both row orientations) x both modes")
ALLOK = True
for mode in ("A", "B"):
    m = MODES[mode]
    S, cw = street_layout(mode)
    SL = slots(mode)
    maxb = LAND[-1][1]
    print(f"-- mode {mode}: cell {m['cell']}, plot {N * m['cell']}, half {m['half']}, porch {m['porch']}, row z +-{m['rowZ']}, "
          f"porch end |z| {m['porchEnd']}, columns {m['columns']}, street x {m['street']}, crossings x {cw}")
    for s in SL:
        res = []
        for lv, (price, b) in enumerate(LAND, 1):
            wr = world_rect(s, local_rect(mode, b))
            cand = dict(S)
            for k, r in props(mode).items(): cand[k] = r
            for o in SL:
                ob = plot_obs(mode, o)
                if o[0] != s[0]:
                    cand[f"land_max_P{o[0]}"] = world_rect(o, local_rect(mode, maxb))
                    for k, r in ob.items(): cand[f"{k}_P{o[0]}"] = world_rect(o, r)
                else:
                    for k in ("frontpath", "post"): cand[f"own_{k}"] = world_rect(o, ob[k])
            bad = []
            near = None
            for k, r in cand.items():
                d = sep(wr, r)
                need = 4 if k.startswith("land_max") else (4 if k.startswith("border") else 1e-9)
                if d < need - 1e-9:
                    bad.append((k, round(d, 2)))
                if near is None or d < near[1]:
                    near = (k, d)
            if bad: ALLOK = False
            res.append(f"L{lv} x{wr[0]:.0f}..{wr[1]:.0f} z{wr[2]:.0f}..{wr[3]:.0f} near {near[0]} {near[1]:.1f}{' FAIL ' + str(bad) if bad else ''}")
        print(f"P{s[0]} ({'top, entrance +Z' if s[3] == 0 else 'bottom, turned 180'}): " + " | ".join(res))
    gaps_n = []
    for a, b2 in ((0, 1), (1, 2), (3, 4), (4, 5)):
        gaps_n.append(round(sep(world_rect(SL[a], local_rect(mode, maxb)), world_rect(SL[b2], local_rect(mode, maxb))), 2))
    rows = round(sep(world_rect(SL[0], local_rect(mode, maxb)), world_rect(SL[3], local_rect(mode, maxb))), 2)
    print(f"   neighbour gaps, fully expanded land (P1|P2, P2|P3, P4|P5, P5|P6): {gaps_n}; rows apart (porch to porch, through the street): {rows}")
    for s in SL:
        wr = world_rect(s, local_rect(mode, maxb))
        print(f"   P{s[0]} max land: shop {sep(wr, S['shop_body']):.1f}, shop plaza {sep(wr, S['shop_plaza']):.1f}, lb plaza {sep(wr, S['lb_plaza']):.1f}, "
              f"east landing {sep(wr, S['east_landing']):.1f}, sidewalk {min(sep(wr, S['sidewalk_N']), sep(wr, S['sidewalk_S'])):.1f}")
    # front path meets the sidewalk exactly at the column, and the crossing midpoints sit between plots
    for s in SL:
        fp = world_rect(s, plot_obs(mode, s)["frontpath"])
        sw = S["sidewalk_N"] if s[2] < 0 else S["sidewalk_S"]
        touch = abs(fp[2] - sw[3]) < 1e-9 or abs(fp[3] - sw[2]) < 1e-9
        assert touch, (mode, s, fp, sw)
    print(f"   front paths: every path runs porch end (|z| {m['porchEnd']}) -> sidewalk outer edge (|z| 23), x = column +- 2: OK")
    # props vs plots (BuildStreet's own check: floor+porch footprint padded by 6) and vs crossings / front paths
    pw = []
    for k, r in props(mode).items():
        for s in SL:
            fp = world_rect(s, (-m["half"], m["half"], -m["half"], m["half"] + m["porch"]))
            if sep(r, fp) < 6: pw.append((k, f"P{s[0]}", round(sep(r, fp), 1)))
            f2 = world_rect(s, plot_obs(mode, s)["frontpath"])
            corridor = (f2[0], f2[1], f2[2], -15) if s[2] < 0 else (f2[0], f2[1], 15, f2[3])  # path + sidewalk in front
            if sep(r, corridor) <= 0: pw.append((k, f"path P{s[0]}"))
        for i in range(3):
            if sep(r, S[f"crossing_{i}"]) < 0: pw.append((k, f"crossing{i}"))
    print(f"   props within 6 of a floor+porch / on a crossing / blocking a front path: {pw or 'none'}")
print("ALL LEVELS FIT IN BOTH MODES:", ALLOK)

# ---------------------------------------------------------------- 3. cameras
VIEWS = {"landscape": dict(W=844, H=390, safe=(24, 820, 90, 350)), "portrait": dict(W=390, H=844, safe=(10, 380, 150, 700))}
def proj(cam, tgt, P, W, H, fov):
    f = [tgt[i] - cam[i] for i in range(3)]; n = math.sqrt(sum(a * a for a in f)); f = [a / n for a in f]
    r = [-f[2], 0, f[0]]; n = math.hypot(r[0], r[2]); r = [a / n for a in r]
    u = [-r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1]]
    d = [P[i] - cam[i] for i in range(3)]
    zf = sum(d[i] * f[i] for i in range(3)); xr = sum(d[i] * r[i] for i in range(3)); yu = sum(d[i] * u[i] for i in range(3))
    t = math.tan(math.radians(fov / 2)); a = W / H
    if zf <= 1: return None
    return (W / 2 * (1 + xr / zf / (t * a)), H / 2 * (1 - yu / zf / t))
def fits(cam, tgt, rect, v, fov):
    s = v["safe"]
    for x in (rect[0], rect[1]):
        for z in (rect[2], rect[3]):
            p = proj(cam, tgt, (x, 0, z), v["W"], v["H"], fov)
            if p is None or not (s[0] <= p[0] <= s[1] and s[2] <= p[1] <= s[3]): return False
    return True
def rnd(v): return math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)
def fit_camera(rect, v, pitch, fov):
    # == Land.fitCamera (Luau): look-at slid by -20..20 studs in 0.5 steps, distance 10..399, integer offsets
    x0, x1, z0, z1 = rect; cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    sp, cp = math.sin(pitch), math.cos(pitch)
    best = None; bestD = 1e9
    for s2 in range(-40, 41):
        tz = cz + s2 / 2
        tgt = (rnd(cx), 0, rnd(tz))
        for dist in range(10, 400):
            if dist >= bestD: break
            cam = (rnd(cx), rnd(dist * sp), rnd(tz + dist * cp))
            if fits(cam, tgt, rect, v, fov):
                bestD = dist; best = (cam, tgt); break
    return best
def screen(cam, tgt, rect, v, fov):
    pts = [proj(cam, tgt, (x, 0, z), v["W"], v["H"], fov) for x in (rect[0], rect[1]) for z in (rect[2], rect[3])]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)
def cellpx(cam, tgt, b, mode, v, fov):
    m = MODES[mode]; C, H = m["cell"], m["half"]; mn, mx = 1e9, 0
    for x in range(b[0], b[1] + 1):
        for z in range(b[2], b[3] + 1):
            x0 = x * C - H; z0 = z * C - H
            p = [proj(cam, tgt, (xx, 0, zz), v["W"], v["H"], fov) for xx in (x0, x0 + C) for zz in (z0, z0 + C)]
            w = min(abs(p[2][0] - p[0][0]), abs(p[3][0] - p[1][0])); h = min(abs(p[1][1] - p[0][1]), abs(p[3][1] - p[2][1]))
            g = math.sqrt(w * h); mn = min(mn, g); mx = max(mx, g)
    return mn, mx
SHIPPED = {1: ((0, 46, 40), (0, 0, 4), (0, 90, 86), (0, 0, 19)), 2: ((0, 54, 41), (0, 0, -2), (0, 94, 81), (0, 0, 12)),
           3: ((0, 65, 43), (0, 0, -8), (0, 98, 75), (0, 0, 2)), 4: ((0, 65, 43), (0, 0, -8), (0, 119, 91), (0, 0, 3)),
           5: ((0, 81, 46), (0, 0, -18), (0, 125, 82), (0, 0, -10))}
print("\n== 3. Build / Plot view camera per land level (plot-local offset -> target; FieldOfView; safe boxes 844x390 x24..820 y90..350,")
print("      390x844 x10..380 y150..700); 'cell px' = sqrt(w*h) of the smallest .. largest unlocked cell on screen")
TABLE = {}
for mode, fovs in (("now", (70,)), ("A", (70, 55)), ("B", (70, 55))):
  m = MODES[mode]
  for want in fovs:
    for lv, (price, b) in enumerate(LAND, 1):
        rect = local_rect(mode if mode != "now" else "A", b) if mode != "B" else local_rect("B", b)
        row = []
        for vname, v in VIEWS.items():
            if mode == "now":
                s = SHIPPED[lv]; cam, tgt = (s[0], s[1]) if vname == "landscape" else (s[2], s[3]); fov = 70
            else:
                fov = want
                cam, tgt = fit_camera(rect, v, m["pitchL"] if vname == "landscape" else m["pitchP"], fov)
                if fov == m["fov"]:
                    TABLE[(mode, lv, vname)] = (cam, tgt, fov)
            sx0, sx1, sy0, sy1 = screen(cam, tgt, rect, v, fov)
            mn, mx = cellpx(cam, tgt, b, "A" if mode == "now" else mode, v, fov)
            dist = math.dist(cam, tgt)
            ok = fits(cam, tgt, rect, v, fov) and fits(cam, tgt, rect, v, 70)
            row.append(f"{vname[:4]} {cam}->{tgt} fov{fov} d{dist:5.1f} x{sx0:3.0f}..{sx1:3.0f} y{sy0:3.0f}..{sy1:3.0f} cell {mn:2.0f}-{mx:2.0f}px{'' if ok else ' NOFIT'}")
        print(f"{mode:3s} L{lv}: " + " | ".join(row))
print("(every A/B camera also frames the area at FieldOfView 70 from the same spot: a client that ignores `fov` degrades to smaller, never cut)")

# focus window (Land.focusCamera): frame at most cols x rows cells around a focus cell, clamped to the owned bounds
WIN = {"landscape": (8, 6), "portrait": (7, 8)}
print("\n-- focus window (Land.focusCamera, for #9's optional follow mode): window cols x rows, worst cell px at the top level")
for mode in ("A", "B"):
    m = MODES[mode]
    for vname, v in VIEWS.items():
        cols, rows = WIN[vname]
        b = (0, cols - 1, 7 - rows + 1, 7)
        rect = local_rect(mode, b)
        cam, tgt = fit_camera(rect, v, m["pitchL"], m["fov"])
        mn, mx = cellpx(cam, tgt, b, mode, v, m["fov"])
        print(f"   {mode} {vname}: window {cols}x{rows} -> camera distance {math.dist(cam, tgt):.0f}, cells {mn:.0f}-{mx:.0f} px (vs whole L5 above)")

# ---------------------------------------------------------------- 4. tall building vs camera
print("\n== 4. a 1x1 Celestial (27 studs at A; 20.25 at B) vs the Build view camera")
for mode in ("A", "B"):
    m = MODES[mode]; C, H = m["cell"], m["half"]
    tall = 27.0 * (m.get("scale", 1.0))
    for lv in (1, 5):
        b = LAND[lv - 1][1]
        for vname in VIEWS:
            cam, tgt, fov = TABLE[(mode, lv, vname)]
            # the tower on the porch-side middle cell (3, 7): ground cells it hides from the camera
            tx, tz = (3 + 0.5) * C - H, (7 + 0.5) * C - H
            hidden = 0
            for x in range(b[0], b[1] + 1):
                for z in range(b[2], b[3] + 1):
                    if (x, z) == (3, 7): continue
                    px, pz = (x + 0.5) * C - H, (z + 0.5) * C - H
                    # segment camera -> cell centre vs the tower box (footprint 0.9 cell, height tall)
                    hit = False
                    for t in [i / 200 for i in range(1, 200)]:
                        X = cam[0] + (px - cam[0]) * t; Y = cam[1] + (0 - cam[1]) * t; Z = cam[2] + (pz - cam[2]) * t
                        if abs(X - tx) <= 0.45 * C and abs(Z - tz) <= 0.45 * C and Y <= tall:
                            hit = True; break
                    hidden += hit
            pitch = math.degrees(math.atan2(cam[1] - tgt[1], cam[2] - tgt[2]))
            print(f"   {mode} L{lv} {vname[:4]}: camera y {cam[1]} (tower top {tall:.2f}, clearance {cam[1] - tall:.1f}); "
                  f"pitch {pitch:.0f} deg; a tower on front-middle cell (3,7) hides {hidden} cell centres; shadow depth {tall / math.tan(math.radians(pitch)) / C:.1f} cells")

# ---------------------------------------------------------------- 5. normal play distance views (QA before/after)
print("\n== 5. normal play distance (Roblox default follow camera: 12.5 studs from the head, ~20 deg down) in plot-local studs")
for mode in ("now", "A", "B"):
    m = MODES[mode]; H, P = m["half"], m["porch"]
    ax, az = -m["gap"] / 2, H + P - 1  # arrival (PlotService.moveToPlot)
    head = (ax, 1 + 4.5, az)
    pitch = math.radians(20)
    cam = (ax, head[1] + 12.5 * math.sin(pitch), az + 12.5 * math.cos(pitch))
    look = head
    mid = ((3.5 + 0.5) * m["cell"] - H - m["cell"] / 2, 1 + 4.5, (4 + 0.5) * m["cell"] - H)
    mcam = (mid[0], mid[1] + 12.5 * math.sin(pitch), mid[2] + 12.5 * math.cos(pitch))
    vis = 2 * 12.5 * math.tan(math.radians(35))
    print(f"   {mode}: porch arrival {(round(ax, 2), round(az, 2))}; V1 'porch' camera {tuple(round(c, 2) for c in cam)} -> head {tuple(round(c, 2) for c in look)}; "
          f"V2 'in the plot' camera {tuple(round(c, 2) for c in mcam)} -> {tuple(round(c, 2) for c in mid)}; at 12.5 studs one cell = "
          f"{m['cell'] / vis * 390:.0f} px tall-equivalent on 844x390, {m['cell'] / vis * 844:.0f} px on 390x844")

# ---------------------------------------------------------------- 6. checker contrast, post sight line, part counts
def lum(c):
    def ch(v):
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])
def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
COL = {"LEGACY": ((126, 204, 96), (108, 188, 82), (158, 170, 146), (146, 158, 134)),
       "A/B": ((126, 204, 96), (118, 197, 90), (158, 170, 146), (152, 164, 140))}
print("\n== 6. checker contrast (WCAG luminance ratio; 1.00 = invisible) and the placing grid lines")
for k, (g, t, lg, lt) in COL.items():
    print(f"   {k}: open ground/tile {ratio(g, t):.3f}, locked ground/tile {ratio(lg, lt):.3f}, open vs locked ground {ratio(g, lg):.3f}")
print(f"   A/B grid line (92, 160, 72) vs ground {ratio((126, 204, 96), (92, 160, 72)):.2f} (drawn only while placing, 0.14 wide, 45% transparent)")
print("\n-- entrance post vs the porch camera sight line to Cradle 3 (crossing x at the post's z; plate spans x 2.4..7.6)")
for mode in ("now", "A", "B"):
    m = MODES[mode]; H, P = m["half"], m["porch"]
    ax, az = -m["gap"] / 2, H + P - 1
    cam = (ax, az + 12.5 * math.cos(math.radians(20)))
    cradle3 = (m["gap"], H + (5 if mode == "now" else 4))
    postz = H + P + 3
    t = (cam[1] - postz) / (cam[1] - cradle3[1])
    print(f"   {mode}: camera z {cam[1]:.2f}, post z {postz}, line crosses x {cam[0] + t * (cradle3[0] - cam[0]):.2f} (clear if < 2.4)")
def dashes(x0, x1, xs):
    n = 0
    for _ in (0, 1):
        x = x0 + 2
        while x + 4 <= x1:
            if not any(x < cx + 4 + 1 and x + 4 > cx - 4 - 1 for cx in xs): n += 1
            x += 10
    return n
print("\n-- expected part counts (BuildStreet partsByContainer / BuildWorld counts.landParts)")
for mode in ("A", "B"):
    m = MODES[mode]; S, cw = street_layout(mode)
    d = dashes(m["street"][0], m["street"][1], cw)
    street = 1 + d + 36 + 8 + 23 + 42 + 88
    shop = 12 + 5 + (8 + 8) + 7 + (12 + 1) + 2 + 4 + 1
    print(f"   {mode}: Street {street} (dashes {d}), Shop {shop} (8 pedestals + 8 plates, 12 awning stripes), Plaza 33, "
          f"total {street + shop + 33} of 600; per plot 57 + land 49 = 106, six plots 636 (landParts 294; five cradles since the free-build economy); LEGACY = A")
```
