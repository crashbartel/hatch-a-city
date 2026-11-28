# Street notes (the middle street: lamps, median, street signs)

Owner: `studio\BuildStreet.luau` (recipe), `studio\ImportStreet.luau` + `studio\StreetManifest.luau` (the `street_v1`
templates), `src\client\World.luau` (lights by day / night, snow palette). Since M15 Part B (worker ST2, 2026-11-22;
plan `docs\M15_PART_B_PLAN.md` 3.1, 3.2, 4.3; report `docs\m15\ST2_street_lamps_median.md`).

Street facts (grid mode A, `Shared.Grid`): road x -274..274, plot columns -192 / 0 / 192, crossings 8 wide at x -262
(West, street end), -96 (Left), 96 (Right); kerb lamp line z -16.5 / 16.5; median z -3..3 (grass -2.5..2.5), its
segments -274..-266, -258..-100, -92..92, 100..274. +X east, +Z south, ground top y 0, sidewalk top 0.4, median grass
top 0.74 (grassLift 0.04).

## 1. The lamp table (ONE table, `makeLayout` -> `layout.lampRows`)

Every row is a PAIR: `Lamp<row>_N` at (x, -z) and `Lamp<row>_S` at (x, +z); the plaza pair is `PlazaLamp14_N / _S` in
`HAC_World.Plaza`. Pitch = column pitch / 4 = 48: each plot front has four pairs (column -72, -24, +24, +72), both inner
crossings fall exactly midway between two pairs (24 studs each side), the pattern mirrors about x 0.

| Row | x | z | Kind | Spacing to the previous row |
|---|---|---|---|---|
| 1 | -275.5 | 22.5 | EXCEPTION shop entrance (on the shop plaza's outer edge; at 18.5 its lantern hid "In stock now") | |
| 2 | -252 | 16.5 | EXCEPTION West crossing (grid x -264 lies in the band -266..-258; 6 out from the band edge) | 23.5 |
| 3..12 | -216, -168, -120, -72, -24, 24, 72, 120, 168, 216 | 16.5 | regular | 36, then 48 |
| 13 | 264 | 16.5 | regular (plaza entrance, end of the road) | 48 |
| 14 | 313.5 | 15.5 | EXCEPTION Town Board (the two plaza lamps, unchanged) | 49.5 |

- The doubled "cue" posts at the inner crossings are gone; fingerposts stand there (section 3).
- The recipe checks the table on every run (dry run too) and ERRORS if a post has no twin, a spacing is neither 48 nor
  touches a named exception, or two posts are within 12 studs (`result.lampCheck` lists every spacing).
- Each post: `street_v1` `st1_lamp` (Base mesh + `stage1_lights` lantern, Neon, attribute Emissive), a PointLight
  `Light` in the lantern (y 8.0 above the foot, no shadows; range / brightness in `layout.lampLight`), and an
  invisible `<name>_Collider` (the mesh collides with nothing). Light: range 21, brightness 1.8 (`layout.lampLight`,
  tuned on night captures; the plan started at 24 / 1.5).
- Sign lights (`layout.signLight`): each Maple Lane blade post carries two soft lights (z -2 / +2 at the board's centre
  height, range 9, brightness 0.8), each fingerpost one (y 7.4, range 10, brightness 0.7), as invisible Neon parts
  `SignLight<k>` in the piece's `stage1_lights` node, night only like the lamps. At night: 28 + 4 + 4 street lights + 8
  bollards = 44 PointLights; by day none.
- Lights draw pools only at a high graphics quality: on Studio's "Automatic" (a background window) no pool showed.
- Day / night: the client registers every lantern (`World` `SNOW.landLight` -> `registerLights`): the lantern is soft
  by day, full with the night glow at night, and its `Light` is enabled at night only (`relightAll` on the flip). The
  eight gap-park bollards (`studio\BuildLandscape.luau`) are all lit now and switch the same way.

## 2. The median module (`BuildStreet` Props section)

One module per tree; trees on the lamp pitch half a step off the lamp pairs: x -240, -192, -144, -48, 0, 48, 144, 192,
240 (in each section pine `st1_tree_b`, round `st1_tree_a`, pine).

| Piece | Where (from the module's tree x0) |
|---|---|
| tree | x0 |
| hedge (10 long) | x0 - 9 and x0 + 9 (spans 4..14 each side) |
| accent | at the module boundary x0 +- 24 (in line with a lamp pair): round shrub between two modules of a section, topiary ball where a section closes (crossing or street end) |
| flower planter | accent +- 4 (so x0 +- 20 and x0 +- 28), when it fits the segment clear of a nose planter |
| nose planter | at every median end at a crossing or the street end, round tip 0.3 inside the end, pointing at it |
| Maple Lane blade | the median ends next to the Left / Right crossings on the street-centre side (x -92, 92): post at half the blade + 2.646 (cap reach) + 1 from the end (x -82.9 / 82.9), the nose planter in front |

All on the grass (y 0.74), z -2.5..2.5; tree canopy radius <= 2.4, so nothing overhangs a lane. The short segment in
front of the shop plaza (-274..-266) holds one planter. Names: `MedianTree01..`, `MedianHedge..`, `MedianAccent..`,
`MedianPlanter..`, `MedianNose..` in `Street.Props`.

Off the median, re-made from the set in place: `Tree1..3` (sidewalk trees), `Planter1..2` (shop plaza),
`PlazaPlanter3..4`. The four benches stay today's plain benches (the `street_v1` set has none).

## 3. Signs on the street (Shared.SignKit)

- `StreetSign_*` (Left crossing, x -82.9) and `StreetSign2_*` (Right, x 82.9): `st1_blade_post` (no rotation: the blade
  runs along the street), `_Board` a kit board ("street", 2.0 studs, 10.5 x 2.6 x 0.3) centred on the post, lower edge
  8.5 above the post's foot, Front (-Z) reads from the north sidewalk, Back from the south; `_CapE` / `_CapW` maple-leaf
  caps at the board ends.
- `Fingerpost_<Left|Right><N|S>`: `st1_post` at x = crossing -+ 5.4 (away from the street centre), z -+22.3 (outer
  sidewalk edge). Arms are kit boards ("wayfinding", 1.2): "Egg Shop" (west) and "Town Board" (east) with lower edge 7.2
  above the sidewalk (top 8.8, above heads, also over the crossing), "Park" at 5.3 pointing out into the gap park; each
  with ST1's `st1_finger_tip`.
- Shop and plaza words: `label(...)` with a `style` goes through `SignKit.apply`; a label without a style (the two
  counter nameplates) keeps the old face until SK1's package moves them.

## 4. Snow

The festive snow frosts the OLD street parts by name (`Tree%d+_Canopy`, `Planter%d+_Bush`); the `street_v1` meshes are
textured, so `World` `SNOW.street` swaps their Base mesh texture to `hac_street_palette_snow.png` while it snows (only
the top colour columns differ) and back after (HAC_Tex0). The median grass (`MedianGrass_*`) still tints by name.

## 5. Names the game code reads (do not rename)

`Street.Road.Asphalt`, `Street.Median.MedianKerb_*` / `MedianGrass_*` (RoadLanes, snow), `Street.Crossings.*` (RoadLanes:
every part there is a still crossing; keep signs and props OUT of this folder), `Street.Santa.SantaSpawn`,
`Street.Garden.VendorStand_garden` / `GardenStall`, `Shop.VendorStand_<v>`, `Shop.VendorSign_<v>`, `Shop.StockBoard`,
`Shop.ShopSpawn`, `Plaza.Board_Charm` / `Board_Coins` (`Panel`, `TitlePlate`), `Plaza.TownSign`, `Plaza.PlazaSpawn`, the
folders `Road, Lanes, Median, Sidewalks, Crossings, Arrows, Props` (QA_Neighborhood G5).

---

# Before M15 Part B (the N1 blockout notes, kept as history)

The sections below describe the first blockout (street x -150..150). Its Props, PointLight and part-budget rows are
replaced by the sections above (M15 PB ST2); the surfaces, heights and ramps still hold, scaled to the live grid.

## Street and shop blockout notes (owner: N1)

Recipe: `studio/BuildStreet.luau`. Builds `Workspace.HAC_World.Street` (Folder: `Road`, `Lanes`, `Median`, `Sidewalks`,
`Crossings`, `Arrows`, `Props`) and `Workspace.HAC_World.Shop` (Model). Both carry the attribute `HAC_Blockout = true`.
Contract: `docs/NEIGHBORHOOD.md`. Every number is in `LAYOUT` / `PALETTE` at the top of the recipe.

```
loadstring(game.ServerStorage.HAC_Recipes.BuildStreet.Source)()()                    -- build (replaces Street + Shop only)
loadstring(game.ServerStorage.HAC_Recipes.BuildStreet.Source)()({ dryRun = true })   -- plan only, no instances
```

Returns `{ dryRun, parts, groups = {[folder]: n}, streetBounds = {min, max}, shopBounds = {min, max}, crossings = {...},
frontPaths = {...}, pointLights, warnings = {...} }`. `warnings` is the recipe's own check (part AABB vs every plot floor+porch
and the Mayor plot; props also padded by 6 studs, kept off crossings and off each front path plus the sidewalk strip in
front of it). It should be empty.

**Run order:** `BuildWorld.luau` destroys the whole `HAC_World`, so run `BuildStreet` after it. If `HAC_World` is missing,
BuildStreet creates an empty Folder of that name and builds into it.

## Heights (Y of the top surface)

| Surface | Top Y | Notes |
|---|---|---|
| Ground (baseplate / terrain, not built here) | 0 | contract |
| Road | 0.1 | slab 1 thick, Y -0.9 .. 0.1 |
| Markings (dashes, crossing bars, arrow shafts) | 0.13 | 0.1 thick, CanCollide/CanQuery false, no shadow |
| Arrow head bars | 0.15 and 0.17 | stacked 0.02 apart so overlapping bars never z-fight |
| Sidewalk, kerb strip, landings, plaza, east landing | 0.4 | kerb = 0.3 above the road |
| Median kerb / grass | 0.7 / 0.72 | 0.6 above the road; grass inset 0.5, lifted 0.02 |
| Plot porch (assumed, from current BuildWorld) | 1.0 | `LAYOUT.plots.porchTopY`, `LAYOUT.mayor.porchTopY` |

Ramps are WedgeParts with their bottom at Y = 0. Each one reaches the lower surface's top exactly at the lower surface's
edge and keeps sloping down, hidden inside that surface, so there is no lip: kerb ramps 0.4 -> 0.1 over 2 studs (8.5 deg),
front paths 1.0 -> 0.4 over 4 studs (8.5 deg).

## Surface rectangles (walkable, CanCollide true)

x and z are world ranges. "a -> b" = wedge, top Y goes from a to b across the range (the part past the lower surface's edge
is hidden inside it, listed range is the whole wedge).

| Name | x range | z range | top Y |
|---|---|---|---|
| Road/Asphalt | -150 .. 150 | -15 .. 15 | 0.1 |
| Median/MedianKerb_1 | -150 .. -142 | -3 .. 3 | 0.7 |
| Median/MedianKerb_2 | -134 .. -46 | -3 .. 3 | 0.7 |
| Median/MedianKerb_3 | -38 .. 38 | -3 .. 3 | 0.7 |
| Median/MedianKerb_4 | 46 .. 150 | -3 .. 3 | 0.7 |
| Median/MedianGrass_1..4 | each kerb inset 0.5 | -2.5 .. 2.5 | 0.72 |
| Sidewalks/Sidewalk_North_1..4 | -150..-142, -134..-46, -38..38, 46..150 | -23 .. -15.6 | 0.4 |
| Sidewalks/Kerb_North_1..4 | same x ranges | -15.6 .. -15 | 0.4 |
| Sidewalks/Sidewalk_South_1..4 | same x ranges | 15.6 .. 23 | 0.4 |
| Sidewalks/Kerb_South_1..4 | same x ranges | 15 .. 15.6 | 0.4 |
| Sidewalks/EastLanding | 150 .. 158 | -23 .. 23 | 0.4 |
| Sidewalks/FrontPath_Plot1 | -86 .. -82 | -27 .. -20.33 | 1.0 at z -27 -> 0.4 at z -23 |
| Sidewalks/FrontPath_Plot2 | -2 .. 2 | -27 .. -20.33 | 1.0 at z -27 -> 0.4 at z -23 |
| Sidewalks/FrontPath_Plot3 | 82 .. 86 | -27 .. -20.33 | 1.0 at z -27 -> 0.4 at z -23 |
| Sidewalks/FrontPath_Plot4 | -86 .. -82 | 20.33 .. 27 | 1.0 at z 27 -> 0.4 at z 23 |
| Sidewalks/FrontPath_Plot5 | -2 .. 2 | 20.33 .. 27 | 1.0 at z 27 -> 0.4 at z 23 |
| Sidewalks/FrontPath_Plot6 | 82 .. 86 | 20.33 .. 27 | 1.0 at z 27 -> 0.4 at z 23 |
| Sidewalks/FrontPath_Mayor_Flat | 158 .. 165 | -2 .. 2 | 0.4 |
| Sidewalks/FrontPath_Mayor_Ramp | 162.33 .. 169 | -2 .. 2 | 0.4 at x 165 -> 1.0 at x 169 |
| Crossings/CrossingWest_LandingNorth / South | -142 .. -134 | -23 .. -17 / 17 .. 23 | 0.4 |
| Crossings/CrossingWest_RampNorth / South | -142 .. -134 | -17 .. -14.33 / 14.33 .. 17 | 0.4 at |z| 17 -> 0.1 at |z| 15 |
| Crossings/CrossingLeft_Landing* / Ramp* | -46 .. -38 | as above | as above |
| Crossings/CrossingRight_Landing* / Ramp* | 38 .. 46 | as above | as above |
| Shop/Plaza | -157 .. -150 | -23 .. 23 | 0.4 |

Crossing walk line (for reachability): sidewalk 0.4 -> ramp -> road 0.1 through the median gap (road surface, no median
part in x = cx +- 4) -> ramp -> sidewalk. Crossings at x = -138, -42, +42, each 8 wide, 10 bars (1.5 wide, pitch 3,
7.6 long) from z -14.25 to 14.25.

Reachability summary: north sidewalk, south sidewalk, plaza (x -157..-150) and east landing (x 150..158) form one ring at
Y 0.4; the three crossings join north and south; each plot porch joins its sidewalk through its front path; the Mayor
porch joins the east landing through the Mayor path. The road joins everything via the kerb ramps (and a 0.3 kerb elsewhere).
Ground (Y 0) between a sidewalk's outer edge (|z| 23) and a porch end (|z| 27) is not built here (plot Border lip at
|z| 25..27 in the current BuildWorld).

Python mirror used for the overlap / clearance check: kept in the scratchpad, not in the repo (all numbers above; it
found no surface overlaps, no prop inside 6 studs of a plot or the Mayor plot (minimum gap 9.8), nothing on a crossing or
a front-path corridor, no prop-to-prop clashes).

## Arrows and lane markings

- Upper lane (z -15..-3, centre -9): arrows point LEFT (-X). Lower lane (z 3..15, centre 9): arrows point RIGHT (+X).
- 6 per lane at x = -112, -75, -12, 12, 75, 112. Each: shaft 6 x 0.8 + two head bars 3.2 x 0.8 at 45 deg, arrow 7 long.
- Dashed lane-edge lines at z = -14.4 and +14.4 (0.4 wide, dash 4, period 10, from x -148), skipped within 1 stud of a crossing.

## Shop (Model `Shop`, PrimaryPart `Body`)

Body x -179..-157, z -15..15, Y 0..16 (closed shell, no interior, no door that opens). Cornice Y 16..17. Front gable
(two wedges) to Y 21. Sign tower x -166..-160, z -4..4, Y 17..27, red pitched cap to Y 30, warm neon finial ball
(Y ~30.6), blank round disc on its +X face. Storefront on the +X face (x = -157): roller shutter (dark backing + 12 slats,
z -9..9, Y 0.4..8), trim pillars, shutter housing, 8-stripe red/cream awning (Y 10.8 at the wall -> 9.3 at x -153),
blank sign board (z -11..11, Y 11.8..15.2), hanging "Closed" sign (SurfaceGui on the +X face, preset text only) in front of
the shutter. 4 shuttered side windows. No ProximityPrompt, ClickDetector, price, or currency art.

## Props

| Prop | Parts each | Where |
|---|---|---|
| Tree (trunk cylinder, canopy ball 5, top ball 3) | 3 | median x -110, -70, 20, 70, 120; sidewalk (-147, -19), (138, -19), (138, 19) |
| Lamp (base, pole cylinder, warm neon ball) | 3 | kerb side of sidewalks (|z| 16.5) at x -120, -60, 24, 104 (north) and -104, -24, 60, 120 (south); plaza (-153.5, +-19.5) |
| PointLight (Range 18, Brightness 1.2, no shadows) | 0 | 4 lamps: (24, -16.5), (-24, 16.5), both plaza lamps |
| Planter (box, soil, bush, bloom) | 4 | median x -146, -90, 0, 95; plaza by the shop (-154.5, +-12.5) |
| Bench (seat, back, 2 legs) | 4 | (-128, -20.5) and (-128, 20.5), facing the road |
| Street sign "Maple Lane" (post + board, SurfaceGui Front and Back) | 2 | on the median just east of CrossingLeft, post (-35, 0), board x -35.5..-28.5, Y 6.82..8.32 |

Canopies, soil, bushes, blooms and lamp balls are CanCollide/CanQuery/CanTouch false; trunks, poles, bases, planter boxes,
benches and the sign are solid. Sidewalk props next to plots stay on the kerb side (|z| <= 17.2), 9.8+ studs from any porch.

## Part budget (299 of 600)

| Group | Parts |
|---|---|
| Road | 1 |
| Lanes (dashes) | 52 |
| Arrows | 36 |
| Median | 8 |
| Sidewalks (8 paving, 8 kerb, east landing, 6 plot paths, 2 Mayor path) | 25 |
| Crossings (6 landings, 6 ramps, 30 bars) | 42 |
| Props (trees 24, lamps 30, planters 24, benches 8, sign 2) | 88 |
| Shop (incl. plaza) | 47 |
| **Total** | **299** |

Non-part instances: 4 PointLights, 3 SurfaceGuis (each with a TextLabel + UIPadding).

## Palette

| Name | Hex | Use |
|---|---|---|
| road | #4B5162 | asphalt |
| marking | #F4F1E6 | dashes, arrows |
| crossingBar | #FBF8EF | crosswalk bars |
| sidewalk | #D9D2C5 | paving, landings |
| kerb | #B8B2A7 | kerb strips, median kerb |
| ramp | #E9C46A | kerb ramps at crossings |
| frontPath | #E2C496 | plot and Mayor paths |
| plaza | #E9D9BC | shop plaza, east landing |
| medianGrass | #7CC46A | median top |
| shopWall | #FFCFA8 | shop body, gable |
| shopTrim | #8A5A44 | base trim, cornice, pillars, housing |
| shopTower | #3FA7A0 | tower, sign frame |
| shopCap | #E8505B | tower cap |
| awningA / awningB | #E8505B / #FFF6E8 | awning stripes, tower band, disc inner |
| shutter / shutterBack | #AEB6C2 / #6E7684 | shutter slats, side shutters / backing |
| signBoard | #FFFBF0 | blank sign board, tower disc |
| closedSign / closedText | #C8414B / #FFFFFF | hanging Closed sign |
| warm | #FFDD78 | neon lamp balls, finial, PointLight colour |
| pole | #3A3F4B | lamp poles and bases, bench legs, sign post, rods |
| trunk | #7C522E | tree trunks |
| leafA / leafB | #4FB060 / #3E9A55 | canopies (alternating) |
| planterWood / soil / bush / bloom | #A8714A / #6E4A30 / #5DBB63 / #FF7AB0 | planters |
| streetSign / streetSignText | #2E7D5B / #FFF6E0 | Maple Lane sign |
| benchWood | #B07C48 | benches |

## Assumptions the lead / N2 should know

- Plot porch top at Y 1.0 and porch ends at |z| = 27 (top/bottom rows) and x = 169 (Mayor, = 215 - 32 - 14). If N2 changes
  porch height or depth, edit `LAYOUT.plots.porchTopY` / `porchEndZ` / `LAYOUT.mayor`.
- The front path wedges' bottoms sit at Y 0 over the current plot `Border` lip (Y -0.6..0, |z| 25..27): touching, not
  overlapping. They do not enter the floor+porch footprint (edges meet at |z| = 27 / x = 169).
- The road dead-ends at x = -150 against the shop plaza and at x = 150 against the east landing (0.3 kerb, no ramp).

## Not verified (nothing was run)

No Luau runner and no Studio in this phase: the recipe was re-read by hand and its rectangle layout re-computed in a Python
mirror. Eyeball these after the first build:

1. **Arrow directions**: upper lane (north, z < 0) arrows point to -X, lower lane to +X; heads closed at the tip.
2. **Wedge orientation**: kerb ramps and front paths assume a WedgePart's tall face is its local +Z (Back) face (same
   assumption as the roof wedges in BuildWorld). If any ramp is backwards, flip `t` in `ramp()`.
3. **Kerb walkability**: 0.3 kerb along the sidewalks and 0.6 median; check a character walks off/on a sidewalk without
   jumping and crosses via the ramps smoothly; check the front path slope from porch to sidewalk.
4. **Shop readability from x = +150**: tower + finial + awning should read at the far end of the street; check median
   trees (x -110, -70) do not hide it from the lanes.
5. **Prop clearances under the Build view camera**: nothing taller than a lamp (Y ~9) sits within 9.8 studs of a porch;
   confirm the camera never clips a canopy.
6. **SurfaceGui text**: "Closed" on the shop sign's +X face and "Maple Lane" on both faces of the street sign render
   unmirrored and legible (FredokaOne, LightInfluence 0, 50 px/stud).
7. **Z-fighting**: markings are 0.03 above the road; arrow head bars 0.02 / 0.04 above the shaft; shutter slats 0.2 proud
   of the backing; sign board 0.25 proud of its frame.
